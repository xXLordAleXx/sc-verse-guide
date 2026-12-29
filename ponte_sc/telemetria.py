"""Cliente do servidor gRPC local do jogo: lê o fluxo de telemetria e envia ações.

Os tipos de mensagem são montados em tempo de execução a partir das definições
extraídas do exe, então nada aqui depende de um .proto fixo.

5.0+: toda chamada leva a senha (passphrase) no metadado "authorization: Bearer <senha>".
Sem senha ou com senha errada o jogo responde UNAUTHENTICATED.
"""

from __future__ import annotations

import re
import threading
import time

import grpc
from google.protobuf import descriptor_pool, json_format, message_factory

from .protos import SERVICO


def _para_dict(msg) -> dict:
    try:
        return json_format.MessageToDict(msg, always_print_fields_with_no_presence=True,
                                         preserving_proto_field_name=True)
    except TypeError:  # protobuf antigo
        return json_format.MessageToDict(msg, including_default_value_fields=True,
                                         preserving_proto_field_name=True)


AVISO_SENHA = ("Senha da telemetria errada ou faltando. No jogo: Opções > Comms, FOIP, VR & Head Tracking > "
               "Game Telemetry Passphrase. Copie e cole no app (Ao vivo).")
AVISO_DESLIGADA = ("O jogo ainda não tem senha da telemetria. No jogo: Opções > Comms, FOIP, VR & Head Tracking > "
                   "Game Telemetry = Sim.")


def _resposta_do_jogo(e) -> bool:
    """UNAVAILABLE vindo do próprio jogo (sem senha ainda), não de conexão recusada."""
    try:
        d = e.details() or ""
    except Exception:
        return False
    return bool(d) and not re.search(r"connect|address|refused|socket|unreachable|timeout|closed", d, re.I)


def _portas(v) -> list[int]:
    v = v() if callable(v) else v
    if isinstance(v, (list, tuple)):
        return [int(p) for p in v if p] or [2942]
    return [int(v)]


class SemTelemetria:
    """Ocupa o lugar da Telemetria quando não há jogo (ou o exe não traz o serviço): os guias abrem mesmo assim."""
    conectado = False
    precisa_senha = False
    fps = 0.0
    endereco = ""

    def __init__(self, motivo: str):
        self.erro = motivo
        self.servicos: list[str] = []
        self.eventos: list[tuple[float, str]] = []
        self._metodos: dict = {}

    def iniciar(self) -> None:
        pass

    parar = iniciar

    def ultimo(self) -> tuple[None, float, int]:
        return None, 0.0, 0

    def listar_acoes(self) -> list[dict]:
        return []

    def acionar(self, acao: str, segurar_ms: int | None = None) -> dict:
        return {"status": "SEM_SUPORTE"}


class Telemetria:
    def __init__(self, fds, porta, host: str = "127.0.0.1", senha=None):
        """porta: número, lista de portas ou função que devolve um dos dois (relida a cada reconexão).
        senha: texto ou função que devolve a senha atual (None = sem senha, como no 4.x)."""
        pool = descriptor_pool.DescriptorPool()
        for f in fds.file:
            try:
                pool.Add(f)
            except Exception:  # arquivo de outro serviço com dependência que não veio junto
                pass
        self._metodos = {}
        self.servicos = []
        nomes = [f"{f.package}.{sv.name}" for f in fds.file for sv in f.service]
        for nome in sorted(nomes, key=lambda n: n != SERVICO):  # telemetria primeiro
            try:
                serv = pool.FindServiceByName(nome)
            except KeyError:
                continue
            self.servicos.append(nome + ": " + ", ".join(m.name for m in serv.methods))
            for m in serv.methods:
                self._metodos.setdefault(m.name, (
                    f"/{nome}/{m.name}",
                    message_factory.GetMessageClass(m.input_type),
                    message_factory.GetMessageClass(m.output_type),
                ))
        self._host = host
        self._porta = porta if callable(porta) else (lambda: porta)
        self._senha = senha if callable(senha) else (lambda: senha)
        self._tentativa = 0                  # índice da porta da vez na lista de candidatas
        self.precisa_senha = False
        self.endereco = f"{host}:{_portas(self._porta)[0]}"
        self._canal = grpc.insecure_channel(self.endereco)
        self._trava = threading.Lock()
        self._quadro: dict | None = None
        self._quadro_em = 0.0
        self._contrato: tuple = (None, None)   # (revisão, detalhes) do contrato rastreado
        self._versao = 0                    # sobe a cada quadro novo
        self.eventos: list[tuple[float, str]] = []
        self.conectado = False
        self.quadros = 0
        self.fps = 0.0
        self.erro: str | None = None
        self._parar = threading.Event()
        self._fio = threading.Thread(target=self._loop, name="telemetria", daemon=True)

    # ------------------------------------------------------------ leitura
    def iniciar(self) -> None:
        self._fio.start()

    def parar(self) -> None:
        self._parar.set()
        self._canal.close()

    def ultimo(self) -> tuple[dict | None, float, int]:
        with self._trava:
            return self._quadro, self._quadro_em, self._versao

    def _completar_contrato(self, q: dict) -> None:
        """O jogo manda os detalhes do contrato uma vez por mudança; os quadros seguintes trazem só a revisão."""
        c = ((q.get("actor") or {}).get("state") or {}).get("tracked_contract")
        if not c:
            return
        if c.get("details"):
            self._contrato = (c.get("revision"), c["details"])
        elif c.get("revision") == self._contrato[0] and self._contrato[1]:
            c["details"] = self._contrato[1]

    def _meta(self):
        s = self._senha()
        return (("authorization", f"Bearer {s}"),) if s else None

    def _loop(self) -> None:
        metodo, Req, Resp = self._metodos["TelemetryStream"]
        while not self._parar.is_set():
            ps = _portas(self._porta)
            novo = f"{self._host}:{ps[self._tentativa % len(ps)]}"
            if novo != self.endereco:
                self._canal.close()
                self.endereco, self._canal = novo, grpc.insecure_channel(novo)
            try:
                chamada = self._canal.unary_stream(metodo, request_serializer=lambda m: m.SerializeToString(),
                                                   response_deserializer=Resp.FromString)
                janela, n = time.time(), 0
                for msg in chamada(Req(), metadata=self._meta()):
                    if self._parar.is_set():
                        break
                    q = _para_dict(msg)
                    self._completar_contrato(q)
                    evs = [e.get("type") for e in (q.get("events") or {}).get("events", [])
                           if isinstance(e, dict) and e.get("type")]
                    agora = time.time()
                    with self._trava:
                        self._quadro, self._quadro_em = q, agora
                        self._versao += 1
                        self.eventos.extend((agora, str(e)) for e in evs[:20])
                        del self.eventos[:-50]
                    self.conectado, self.erro, self.precisa_senha = True, None, False
                    self.quadros += 1
                    n += 1
                    if agora - janela >= 2:
                        self.fps, janela, n = n / (agora - janela), agora, 0
            except grpc.RpcError as e:
                cod = e.code().name if hasattr(e, "code") else str(e)
                if cod == "UNAUTHENTICATED":
                    self.precisa_senha, self.erro = True, AVISO_SENHA
                elif cod == "UNAVAILABLE" and _resposta_do_jogo(e):
                    self.precisa_senha, self.erro = True, AVISO_DESLIGADA
                else:
                    self.erro = cod + f" em {self.endereco}"
                    if cod in ("UNAVAILABLE", "UNIMPLEMENTED"):
                        self._tentativa += 1          # porta errada: tenta a próxima candidata
            except Exception as e:
                self.erro = str(e)[:200]
            finally:
                self.conectado, self.fps = False, 0.0
            self._parar.wait(3)

    # ------------------------------------------------------------ ações
    def _unario(self, nome: str, campos: dict | None = None, timeout: float = 3.0) -> dict:
        metodo, Req, Resp = self._metodos[nome]
        req = Req()
        for k, v in (campos or {}).items():
            if k in Req.DESCRIPTOR.fields_by_name and v is not None:
                setattr(req, k, v)
        f = self._canal.unary_unary(metodo, request_serializer=lambda m: m.SerializeToString(),
                                    response_deserializer=Resp.FromString)
        return _para_dict(f(req, timeout=timeout, metadata=self._meta()))

    def listar_acoes(self) -> list[dict]:
        """[{action_name, category, holdable}, ...] da versão do jogo em execução."""
        if "ListTriggerableActions" not in self._metodos:
            return []
        r = self._unario("ListTriggerableActions")
        for v in r.values():                 # o campo repetido, seja qual for o nome
            if isinstance(v, list):
                return [a for a in v if isinstance(a, dict)]
        return []

    def acionar(self, acao: str, segurar_ms: int | None = None) -> dict:
        if "TriggerGameAction" not in self._metodos:
            return {"status": "SEM_SUPORTE"}
        try:
            r = self._unario("TriggerGameAction", {"action_name": acao, "hold_ms": segurar_ms})
        except grpc.RpcError as e:
            cod = e.code().name if hasattr(e, "code") else str(e)
            if cod in ("UNIMPLEMENTED", "PERMISSION_DENIED", "FAILED_PRECONDITION"):
                return {"status": "SEM_SUPORTE", "detalhe": cod}  # ações desligadas no jogo: usa as teclas
            return {"status": "ERRO_CONEXAO", "detalhe": cod}
        st = str(r.get("status", "")).replace("TRIGGER_GAME_ACTION_STATUS_", "")
        if st:
            r["status"] = st                   # 5.0: OK, UNKNOWN_ACTION, MAP_INACTIVE, RATE_LIMITED...
        return r
