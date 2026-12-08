"""Cliente do servidor gRPC local do jogo: lê o fluxo de telemetria e envia ações.

Os tipos de mensagem são montados em tempo de execução a partir das definições
extraídas do exe, então nada aqui depende de um .proto fixo.
"""

from __future__ import annotations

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


class Telemetria:
    def __init__(self, fds, porta, host: str = "127.0.0.1"):
        """porta: número fixo ou função que devolve a porta atual (relida a cada reconexão)."""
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
        self.endereco = f"{host}:{self._porta()}"
        self._canal = grpc.insecure_channel(self.endereco)
        self._trava = threading.Lock()
        self._quadro: dict | None = None
        self._quadro_em = 0.0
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

    def _loop(self) -> None:
        metodo, Req, Resp = self._metodos["TelemetryStream"]
        while not self._parar.is_set():
            novo = f"{self._host}:{self._porta()}"
            if novo != self.endereco:
                self._canal.close()
                self.endereco, self._canal = novo, grpc.insecure_channel(novo)
            try:
                chamada = self._canal.unary_stream(metodo, request_serializer=lambda m: m.SerializeToString(),
                                                   response_deserializer=Resp.FromString)
                janela, n = time.time(), 0
                for msg in chamada(Req()):
                    if self._parar.is_set():
                        break
                    q = _para_dict(msg)
                    evs = [e.get("type") for e in (q.get("events") or {}).get("events", [])
                           if isinstance(e, dict) and e.get("type")]
                    agora = time.time()
                    with self._trava:
                        self._quadro, self._quadro_em = q, agora
                        self._versao += 1
                        self.eventos.extend((agora, str(e)) for e in evs[:20])
                        del self.eventos[:-50]
                    self.conectado, self.erro = True, None
                    self.quadros += 1
                    n += 1
                    if agora - janela >= 2:
                        self.fps, janela, n = n / (agora - janela), agora, 0
            except grpc.RpcError as e:
                self.erro = (e.code().name if hasattr(e, "code") else str(e)) + f" em {self.endereco}"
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
        return _para_dict(f(req, timeout=timeout))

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
            return self._unario("TriggerGameAction", {"action_name": acao, "hold_ms": segurar_ms})
        except grpc.RpcError as e:
            return {"status": "ERRO_CONEXAO", "detalhe": e.code().name if hasattr(e, "code") else str(e)}
