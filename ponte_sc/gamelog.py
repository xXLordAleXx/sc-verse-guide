"""
gamelog.py — módulo da Ponte SC que lê o Game.log do Star Citizen em tempo real.

Mostra as informações principais do r_displayinfo que o log registra (build, versão,
branch, shard, região, IP do servidor, handle) e mais: local atual, nave, quantum,
missões, notificações do HUD, pedidos de seguro e compras.

Uso:
    py gamelog.py                     -> painel no terminal, ao vivo
    py gamelog.py --http 8765         -> painel + JSON em http://127.0.0.1:8765/estado
    py gamelog.py --json estado.json  -> grava o estado num arquivo a cada mudança
    py gamelog.py --uma-vez           -> lê o log inteiro, mostra e sai
    py gamelog.py --log "D:\\...\\Game.log"   -> outro caminho

Integração direta na Ponte SC:
    from gamelog import GameLog
    gl = GameLog(caminho)
    gl.iniciar_thread()   # lê em segundo plano
    gl.estado()           # dict com tudo

Só usa a biblioteca padrão do Python. Padrões de linha baseados na documentação
de PetitCastor/ocrx-plugins (MIT) — https://github.com/PetitCastor/ocrx-plugins
Observação: desde a 4.6 o jogo não grava mais mortes de pessoas (Actor Death). Naves destruídas ele grava (avisos.py).
"""

from __future__ import annotations

import argparse
import copy
import json
import os
import re
import sys
import threading
import time
from collections import deque
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

try:
    from . import jogadores as _jog
except ImportError:  # gamelog.py rodando sozinho
    _jog = None
try:
    from . import blueprints as _bp
except ImportError:
    _bp = None
try:
    from . import refino as _ref
except ImportError:
    _ref = None
try:
    from .party import Party
except ImportError:
    try:
        from party import Party
    except ImportError:
        Party = None

try:
    from .veiculo import classe_do_nome
except ImportError:                     # gamelog.py rodando sozinho
    def classe_do_nome(nome): return ""
try:
    from .avisos import Avisos
except ImportError:
    try:
        from avisos import Avisos
    except ImportError:
        Avisos = None

CAMINHO_PADRAO = r"C:\Program Files\Roberts Space Industries\StarCitizen\LIVE\Game.log"
PASTA_DADOS = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "PonteSC"
ARQ_LOCAIS = PASTA_DADOS / "locais.json"
ARQ_TRILHA = PASTA_DADOS / "trilha.json"   # onde o jogador esteve (guardado entre sessões)
MAX_TRILHA = 200

# ---------------------------------------------------------------- padrões
RE_LINHA = re.compile(r"^<(?P<ts>\d{4}-\d\d-\d\dT[\d:.]+Z)>\s*(?:\[(?P<sev>\w+)\]\s*)?(?:<(?P<tag>[^>]+)>)?\s*(?P<resto>.*)$")

RE_BUILD = re.compile(r'BackupNameAttachment="\s*Build\((\d+)\)')
RE_CABECALHO = re.compile(r"^(FileVersion|ProductVersion|Branch|Changelist|Host CPU|Executable|Built on)\s*:?\s*(.+)$")
RE_HANDLE = re.compile(r"Handle\[([^\]]+)\]")
RE_AUTENTICADO = re.compile(r"Fully authenticated : handle\[([^\]]+)\]")
RE_SO_NUMERO = re.compile(r"(?:PartyMemberMarker_)?\d+$")      # destino que não é um nome de lugar
RE_PERSONAGEM = re.compile(r"Character: .*\bgeid (\d+) .*\bname (\S+)")
RE_JOIN = re.compile(r"address\[([^\]]*)\]\s*port\[(\d*)\]\s*shard\[([^\]]*)\]")
RE_LOC_MUDANCA = re.compile(r"\bLocation \[(\d+)\] -> \[(\d+)\]")
RE_LOC_NOME = re.compile(r"requested inventory for Location\[([^\]]+)\]")
RE_NAVE = re.compile(r"\b([A-Z]{3,6}(?:_[A-Za-z0-9]+)+)_(\d{10,})\b")
RE_QT_DESTINO = re.compile(r"selected point (\S+) as their destination")
RE_MISSAO_FIM = re.compile(r"MissionId\[([^\]]+)\].*?CompletionType\[([^\]]*)\](?:.*?Reason\[([^\]]*)\])?")
RE_NOTIF = re.compile(r'Added notification "(?:(.*?)" \[\d+\]|([^"]*)")')     # o texto pode ter aspas: Yubarev "Mirage" Pistol
RE_NOTIF_ABRE = re.compile(r'Added notification "((?:[^"]|"(?! \[\d+\]| to queue))*)$')      # aviso de duas linhas: título aqui...
RE_NOTIF_FECHA = re.compile(r'^(.*?):?\s*" \[\d+\]')               # ...e o texto na linha seguinte
RE_SAIDA = re.compile(r"cause=(\d+),?\s*reason=([^,]+?)(?:,\s*exitCode=(-?\d+))?\s*(?:\[|$)")
RE_CANAL_NAVE = re.compile(r"joined (?:the )?channel '(.+?)\s*:\s*([A-Za-z0-9_-]{2,40})'")
RE_CANAL_SAIU = re.compile(r"left (?:the )?channel '(.+?)\s*:\s*([A-Za-z0-9_-]{2,40})'")
RE_CRIME_CONTRA = re.compile(r"^([A-Za-z0-9_-]{2,40}) (?:has )?committed (.+?) against you", re.I)
RE_COMPRA = re.compile(r"shopName\[([^\]]*)\].*?client_price\[([\d.]+)\].*?itemName\[([^\]]*)\].*?quantity\[(\d+)\]")

REGIOES = {
    "use": "EUA Leste", "usw": "EUA Oeste", "euw": "Europa", "euc": "Europa",
    "eun": "Europa", "apse": "Ásia/Oceania", "apne": "Ásia", "sae": "América do Sul",
}

TRADUCAO_MISSAO = {"Complete": "Concluída", "Abandon": "Abandonada", "Fail": "Falhou", "Deactivate": "Encerrada"}


def _agora() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _nome_nave(token: str) -> str:
    """'ANVL_Asgard' -> 'ANVL Asgard'."""
    return token.replace("_", " ")


def _regiao(shard: str) -> tuple[str, str]:
    partes = shard.split("_")
    if len(partes) < 2:
        return "", ""
    cod = partes[1]
    pref = re.fullmatch(r"([a-z]+)\d+[a-z]?", cod)
    if not pref:
        return "", ""
    return cod, REGIOES.get(pref.group(1), "")


def _estado_vazio() -> dict:
    return {
        "arquivo": "",
        "atualizado_em": None,
        "sessao": {"inicio": None, "build": None, "versao": None, "branch": None,
                   "changelist": None, "cpu": None, "compilado_em": None, "linhas": 0},
        "conta": {"handle": None},
        "servidor": {"shard": None, "regiao": None, "regiao_nome": None, "ip": None,
                     "porta": None, "conectado_em": None, "trocas_servidor": 0},
        "local": {"id": None, "nome": None, "desde": None},
        "nave": {"atual": None, "id": None, "ultima": None},
        "canais": [],         # naves e veículos em que a pessoa está a bordo, o mais recente no fim
        "quantum": {"em_viagem": False, "destino": None, "inicio": None,
                    "ultimo_destino": None, "ultimo_salto_s": None, "saltos": 0},
        "missoes": [],        # últimas encerradas
        "notificacoes": [],   # últimas do HUD
        "seguro": {"pedidos": 0, "ultimo": None},
        "compras": [],
        "saida": None,
    }


def _ts_seg(ts: str) -> float:
    return datetime.strptime(ts, "%Y-%m-%dT%H:%M:%S.%fZ").replace(tzinfo=timezone.utc).timestamp()


# ---------------------------------------------------------------- leitor
class GameLog:
    def __init__(self, caminho: str = CAMINHO_PADRAO, ao_mudar=None):
        self.caminho = Path(caminho)
        self.ao_mudar = ao_mudar
        self._trava = threading.Lock()
        self._e = _estado_vazio()
        self._e["arquivo"] = str(self.caminho)
        self._missoes = deque(maxlen=15)
        self._notifs = deque(maxlen=10)
        self._compras = deque(maxlen=10)
        self._locais = self._carregar_locais()
        self._qt_nome = ("", 0.0)       # destino do salto pela telemetria (o log do 5.0 só tem o número)
        self._trilha, self._trilha_chaves = self._carregar_trilha()
        self._trilha_suja = False
        self._party = Party() if Party else None
        self._avisos = Avisos() if Avisos else None
        self._aviso_aberto = None       # (hora, título) de um aviso que continua na linha seguinte
        self._parar = threading.Event()

    # --- trilha: locais, saltos quantum, onde deixou a nave e compras (para voltar depois)
    def _carregar_trilha(self):
        try:
            lista = [x for x in json.loads(ARQ_TRILHA.read_text(encoding="utf-8"))
                     if not RE_SO_NUMERO.match(str(x.get("cod")))][-MAX_TRILHA:]   # até a 2.8.0 o número do destino entrava aqui
        except Exception:
            lista = []
        return deque(lista, maxlen=MAX_TRILHA), {(x.get("h"), x.get("tipo"), x.get("cod")) for x in lista}

    def _ultimo_lugar(self):
        for x in reversed(self._trilha):
            if x.get("tipo") in ("local", "quantum") and x.get("cod"):
                return x["cod"]
        return self._e["local"]["nome"]

    def _marcar(self, ts, tipo, cod, txt=None):
        if not cod:
            return
        chave = (ts, tipo, cod)
        if chave in self._trilha_chaves:
            return
        if tipo == "local" and self._trilha and self._trilha[-1].get("tipo") == "local" and self._trilha[-1].get("cod") == cod:
            return  # mesmo lugar de novo
        self._trilha_chaves.add(chave)
        self._trilha.append({"h": ts, "tipo": tipo, "cod": cod, "txt": txt, "shard": self._e["servidor"]["shard"]})
        self._trilha_suja = True

    def _salvar_trilha(self):
        if not self._trilha_suja:
            return
        try:
            PASTA_DADOS.mkdir(parents=True, exist_ok=True)
            ARQ_TRILHA.write_text(json.dumps(list(self._trilha), ensure_ascii=False), encoding="utf-8")
            self._trilha_suja = False
        except OSError:
            pass

    # --- o que só a telemetria sabe (chamado pelo vigia.py)
    def destino_quantum(self, nome: str, agora: float):
        self._qt_nome = (nome, agora)
        q = self._e["quantum"]
        if q["em_viagem"]:
            q["destino"] = nome

    def morreu(self):
        with self._trava:
            if self._avisos:
                self._avisos.morreu()

    def ferido(self) -> bool:
        with self._trava:
            return bool(self._avisos and self._avisos._fer)

    def sangrando(self, agora: float) -> bool:
        return bool(self._avisos and self._avisos.sangrando(agora))

    def vida_cheia(self, limite_voltou: bool):
        with self._trava:
            if self._avisos:
                self._avisos.vida_cheia(limite_voltou)

    def curar(self, parte: str | None):
        with self._trava:
            if self._avisos:
                self._avisos.curar([parte] if parte else None)

    # --- a bordo de quê: o jogo avisa ao entrar e ao sair do canal de cada nave ou veículo
    def _canal(self, ts, texto) -> bool:
        entrou = RE_CANAL_NAVE.search(texto)
        m = entrou or RE_CANAL_SAIU.search(texto)
        if not m:
            return False
        nome, dono = m.group(1).strip(), m.group(2)
        l = [c for c in self._e["canais"] if (c["nome"], c["dono"]) != (nome, dono)]
        if entrou:
            l.append({"nome": nome, "dono": dono, "hora": ts})
        self._e["canais"] = l[-10:]
        return True

    # --- outros jogadores citados nos avisos do HUD (o jogo não lista quem está perto)
    def _jogadores(self, ts, texto):
        if _jog is None:
            return
        eu = (self._e["conta"]["handle"] or "").lower()
        onde = self._ultimo_lugar()
        if (m := RE_CANAL_NAVE.search(texto)) and m.group(2).lower() != eu:
            _jog.visto(m.group(2), ts, f"você entrou na tripulação da {m.group(1).strip()} desse jogador", onde)
        elif (m := RE_CRIME_CONTRA.search(texto)) and m.group(1).lower() != eu:
            _jog.visto(m.group(1), ts, f"cometeu crime contra você: {m.group(2)}", onde)

    # --- nomes de locais (id numérico -> nome), guardados entre sessões
    def _carregar_locais(self) -> dict:
        try:
            return json.loads(ARQ_LOCAIS.read_text(encoding="utf-8"))
        except Exception:
            return {}

    def _salvar_locais(self):
        try:
            PASTA_DADOS.mkdir(parents=True, exist_ok=True)
            ARQ_LOCAIS.write_text(json.dumps(self._locais, ensure_ascii=False, indent=1), encoding="utf-8")
        except Exception:
            pass

    def estado(self) -> dict:
        with self._trava:
            e = copy.deepcopy(self._e)
            party = self._party.estado() if self._party else None
            avisos = self._avisos.estado() if self._avisos else None
        e["missoes"] = list(self._missoes)[::-1]
        e["notificacoes"] = list(self._notifs)[::-1]
        e["compras"] = list(self._compras)[::-1]
        e["trilha"] = list(self._trilha)[::-1][:60]
        e["party"] = party
        e["avisos"] = avisos
        return e

    def _nova_sessao(self):
        self._e = _estado_vazio()
        self._e["arquivo"] = str(self.caminho)
        self._missoes.clear(); self._notifs.clear(); self._compras.clear()
        self._party = Party() if Party else None
        self._avisos = Avisos() if Avisos else None
        self._aviso_aberto = None

    def _blueprint(self, ts: str, texto: str) -> bool:
        """Blueprint ganha (aviso "Received Blueprint: <nome>"): guarda e põe na lista de avisos."""
        nome = _bp.nome_do_aviso(texto) if _bp is not None else None
        if not nome:
            return False
        _bp.registrar(nome, ts, self.caminho.name)
        if self._avisos:
            self._avisos.aviso(ts, f"Received Blueprint: {nome}")
        return True

    # --- interpreta uma linha; devolve True se mudou algo
    def processar(self, linha: str) -> bool:
        linha = linha.rstrip("\r\n")
        m = RE_LINHA.match(linha)
        if not m:
            if self._aviso_aberto and (f := RE_NOTIF_FECHA.match(linha)):   # segunda linha sem a hora
                aberto, self._aviso_aberto = self._aviso_aberto, None
                return self._blueprint(aberto[0], f"{aberto[1]} {f.group(1)}")
            return False
        ts, tag, resto = m["ts"], (m["tag"] or ""), m["resto"]
        e = self._e
        e["sessao"]["linhas"] += 1

        if self._aviso_aberto:          # segunda linha do aviso
            aberto, self._aviso_aberto = self._aviso_aberto, None
            if not tag and (f := RE_NOTIF_FECHA.match(resto)):
                if self._blueprint(aberto[0], f"{aberto[1]} {f.group(1)}"):
                    return True
                if self._party and self._party.aviso(aberto[1], f.group(1), aberto[0], e["conta"]["handle"]):
                    return True
                return bool(self._avisos and self._avisos.aviso(aberto[0], aberto[1], f.group(1), resto))

        # cabeçalho (linhas sem tag)
        if not tag:
            if (b := RE_BUILD.search(linha)):
                self._nova_sessao(); e = self._e
                e["sessao"]["build"] = b.group(1)
                e["sessao"]["linhas"] = 1
                return True
            if resto.startswith("Log started on"):
                e["sessao"]["inicio"] = ts
                return True
            if (c := RE_CABECALHO.match(resto)):
                chave, val = c.group(1), c.group(2).strip()
                alvo = {"FileVersion": "versao", "ProductVersion": "versao", "Branch": "branch",
                        "Changelist": "changelist", "Host CPU": "cpu", "Built on": "compilado_em"}.get(chave)
                if alvo and not e["sessao"][alvo]:
                    e["sessao"][alvo] = val
                    return True
            return False

        if tag == "Legacy login response" and (h := RE_HANDLE.search(resto)):
            e["conta"]["handle"] = h.group(1)
            return True

        # em alguns logs do 5.0 a linha acima não vem; esta aparece em todos
        if tag == "CLoginSession" and (h := RE_AUTENTICADO.search(resto)):
            e["conta"]["handle"] = h.group(1)
            return True

        if tag == "AccountLoginCharacterStatus_Character" and (c := RE_PERSONAGEM.search(resto)):
            e["conta"]["handle"] = e["conta"]["handle"] or c.group(2)
            if self._avisos:
                self._avisos.geid = c.group(1)
            return True

        if self._avisos and tag == "Vehicle Destroyed":
            x = self._avisos.destruida(ts, resto, e["conta"]["handle"])
            if x and x["minha"] and x["jogador"] and not x["eu"] and _jog is not None:
                _jog.visto(x["quem"], ts, f"destruiu sua {x['nave']} ({x['motivo']})", self._ultimo_lugar())
            return bool(x)

        if self._avisos and tag == "AttachmentReceived":
            return self._avisos.remedio(ts, resto, e["conta"]["handle"])

        if self._avisos and tag == "MED BED HEAL":
            return self._avisos.cama(resto, ts)

        if self._avisos and tag == "[ActorState] Dead" and e["conta"]["handle"] and f"Actor '{e['conta']['handle']}'" in resto:
            return self._avisos.morreu(ts)

        if tag == "Join PU" and (j := RE_JOIN.search(resto)):
            ip, porta, shard = j.groups()
            s = e["servidor"]
            if ip and ip != "0.0.0.0":
                s["ip"], s["porta"] = ip, porta
            if shard:
                s["shard"] = shard
                s["regiao"], s["regiao_nome"] = _regiao(shard)
            s["conectado_em"] = ts
            e["canais"] = []
            return True

        if tag == "Change Server End":
            e["servidor"]["trocas_servidor"] += 1
            return True

        if tag == "Update Inventory Location" and (l := RE_LOC_MUDANCA.search(resto)):
            novo = l.group(2)
            if novo != e["local"]["id"]:
                e["local"] = {"id": novo, "nome": self._locais.get(novo), "desde": ts}
                self._marcar(ts, "local", e["local"]["nome"])
                return True
            return False

        if tag == "RequestLocationInventory" and (n := RE_LOC_NOME.search(resto)):
            nome = n.group(1)
            lid = e["local"]["id"]
            if lid and lid not in self._locais:
                self._locais[lid] = nome
                self._salvar_locais()
            if e["local"]["nome"] != nome:
                e["local"]["nome"] = nome
                self._marcar(ts, "local", nome)
                e["local"]["desde"] = e["local"]["desde"] or ts
                return True
            return False

        if tag == "Vehicle Control Flow" and (v := RE_NAVE.search(resto)):
            nome = _nome_nave(v.group(1))
            if "releasing" in resto or "ClearDriver" in resto:
                for c in e["canais"]:       # largou o volante, mesmo que siga perto do veículo
                    k = classe_do_nome(c["nome"]).lower()
                    if k and v.group(1).lower().startswith(k):
                        c["largou"] = True
                if e["nave"]["atual"]:
                    self._marcar(ts, "nave", self._ultimo_lugar(), nome)
                e["nave"]["ultima"] = nome
                e["nave"]["atual"], e["nave"]["id"] = None, None
            else:
                e["nave"]["atual"], e["nave"]["id"] = nome, v.group(2)
            return True

        if tag.startswith("Player Selected Quantum Target"):
            q = e["quantum"]
            d = RE_QT_DESTINO.search(resto)
            q["em_viagem"], q["destino"], q["inicio"] = True, (d.group(1) if d and not RE_SO_NUMERO.match(d.group(1)) else None), ts
            if (v := RE_NAVE.search(resto)):
                e["nave"]["atual"], e["nave"]["id"] = _nome_nave(v.group(1)), v.group(2)
            return True

        if tag.startswith("Quantum Drive Arrived"):
            q = e["quantum"]
            if q["inicio"]:
                try:
                    q["ultimo_salto_s"] = round(_ts_seg(ts) - _ts_seg(q["inicio"]), 1)
                except ValueError:
                    pass
            if not q["destino"] and 0 <= _ts_seg(ts) - self._qt_nome[1] < 20:   # o log pode chegar antes do vigia
                q["destino"] = self._qt_nome[0]
            q["ultimo_destino"] = q["destino"]
            self._marcar(ts, "quantum", q["destino"])
            q["em_viagem"], q["destino"], q["inicio"] = False, None, None
            q["saltos"] += 1
            return True

        if tag == "EndMission" and (mm := RE_MISSAO_FIM.search(resto)):
            mid, tipo, motivo = mm.groups()
            self._missoes.append({"hora": ts, "id": mid, "resultado": TRADUCAO_MISSAO.get(tipo, tipo),
                                  "titulo": self._avisos.titulo_missao(mid) if self._avisos else None,
                                  "motivo": motivo})
            return True

        if tag == "SHUDEvent_OnNotification" and (ab := RE_NOTIF_ABRE.search(resto)):
            self._aviso_aberto = (ts, ab.group(1))
            self._jogadores(ts, ab.group(1))
            return self._canal(ts, ab.group(1))   # no 5.0 o aviso de canal vem em duas linhas

        if tag == "SHUDEvent_OnNotification" and (nt := RE_NOTIF.search(resto)):
            texto = (nt.group(1) or nt.group(2) or "").strip().rstrip(":").strip()
            self._jogadores(ts, texto)
            self._canal(ts, texto)
            if self._blueprint(ts, texto):
                self._notifs.append({"hora": ts, "texto": texto})
                return True
            if _ref is not None:
                try:
                    _ref.aviso_do_log(texto, _ts_seg(ts))     # "Refinery Work Order has been Completed at ..."
                except (ValueError, OSError):
                    pass
            if self._avisos:
                self._avisos.aviso(ts, texto, linha=resto)
            if texto:
                self._notifs.append({"hora": ts, "texto": texto})
                return True
            return False

        if tag == "Claim request sent" or "New Insurance Claim Request" in resto:   # 5.0 / antes
            e["seguro"]["pedidos"] += 1
            e["seguro"]["ultimo"] = ts
            return True

        if tag.endswith(("::SendShopBuyRequest", "::SendStandardItemBuyRequest")) and (c := RE_COMPRA.search(resto)):
            loja, preco, item, qtd = c.groups()
            self._compras.append({"hora": ts, "loja": loja, "item": item, "qtd": int(qtd),
                                  "preco": float(preco)})
            self._marcar(ts, "compra", self._ultimo_lugar() or loja, f"{qtd}× {item} ({loja})")
            return True

        if tag == "SystemQuit" and (s := RE_SAIDA.search(resto)):
            e["saida"] = {"hora": ts, "causa": s.group(1), "motivo": s.group(2).strip(),
                          "codigo": s.group(3)}
            if self._party:
                self._party.encerrar(ts)
            return True

        return False

    # --- acompanha o arquivo
    def _avisar(self):
        self._e["atualizado_em"] = _agora()
        self._salvar_trilha()
        if self.ao_mudar:
            try:
                self.ao_mudar(self)
            except Exception:
                pass

    def ler_tudo(self):
        """Lê o arquivo inteiro uma vez (sem acompanhar)."""
        with open(self.caminho, encoding="utf-8", errors="replace") as f:
            with self._trava:
                for linha in f:
                    self.processar(linha)
        self._avisar()

    def acompanhar(self, intervalo: float = 0.5):
        """Loop bloqueante: lê do início e segue o arquivo. Reinicia quando o jogo abre de novo."""
        pos, sobra, ident = 0, "", None
        while not self._parar.is_set():
            try:
                st = self.caminho.stat()
            except FileNotFoundError:
                time.sleep(2); continue
            novo_ident = (st.st_ctime_ns if os.name == "nt" else st.st_ino)
            if st.st_size < pos or (ident is not None and novo_ident != ident):
                pos, sobra = 0, ""          # jogo reiniciou: log novo
                with self._trava:
                    self._nova_sessao()
            ident = novo_ident
            if st.st_size > pos:
                try:
                    with open(self.caminho, "rb") as f:
                        f.seek(pos)
                        dados = f.read()
                        pos = f.tell()
                except PermissionError:
                    time.sleep(intervalo); continue
                texto = sobra + dados.decode("utf-8", errors="replace")
                linhas = texto.split("\n")
                sobra = linhas.pop()        # pedaço sem \n fica para a próxima
                mudou = False
                with self._trava:
                    for ln in linhas:
                        mudou |= self.processar(ln)
                if mudou:
                    self._avisar()
            time.sleep(intervalo)

    def iniciar_thread(self, intervalo: float = 0.5) -> threading.Thread:
        t = threading.Thread(target=self.acompanhar, args=(intervalo,), daemon=True, name="gamelog")
        t.start()
        return t

    def parar(self):
        self._parar.set()


# ---------------------------------------------------------------- saída
def _hora_local(ts: str | None) -> str:
    if not ts:
        return "—"
    try:
        return datetime.fromtimestamp(_ts_seg(ts)).strftime("%H:%M:%S")
    except ValueError:
        return ts


def painel_texto(e: dict) -> str:
    v = lambda x: x if x not in (None, "") else "—"
    s, c, sv, l, n, q = e["sessao"], e["conta"], e["servidor"], e["local"], e["nave"], e["quantum"]
    reg = f'{v(sv["regiao"])} ({sv["regiao_nome"]})' if sv["regiao_nome"] else v(sv["regiao"])
    ip = f'{sv["ip"]}:{sv["porta"]}' if sv["ip"] else "—"
    if q["em_viagem"]:
        qt = f'EM VIAGEM -> {v(q["destino"])} (desde {_hora_local(q["inicio"])})'
    else:
        qt = f'parado · último: {v(q["ultimo_destino"])} em {v(q["ultimo_salto_s"])} s · saltos: {q["saltos"]}'
    lin = [
        "══════════ PONTE SC · Game.log ══════════",
        f'Build       {v(s["build"])}    Versão {v(s["versao"])}',
        f'Branch      {v(s["branch"])}    Changelist {v(s["changelist"])}',
        f'Sessão      início {_hora_local(s["inicio"])}    linhas {s["linhas"]}',
        f'Handle      {v(c["handle"])}',
        f'Shard       {v(sv["shard"])}',
        f'Região      {reg}    Servidor {ip}    trocas {sv["trocas_servidor"]}',
        f'Local       {v(l["nome"])}  [{v(l["id"])}]  desde {_hora_local(l["desde"])}',
        f'Nave        {v(n["atual"])}    (última: {v(n["ultima"])})',
        f'Quantum     {qt}',
        f'Seguro      pedidos na sessão: {e["seguro"]["pedidos"]}',
    ]
    if e["missoes"]:
        lin.append("── Missões encerradas")
        lin += [f'  {_hora_local(m["hora"])}  {m["resultado"]:<11} {v(m["motivo"])}' for m in e["missoes"][:5]]
    if e["notificacoes"]:
        lin.append("── HUD")
        lin += [f'  {_hora_local(x["hora"])}  {x["texto"][:70]}' for x in e["notificacoes"][:5]]
    if e["compras"]:
        lin.append("── Compras")
        lin += [f'  {_hora_local(x["hora"])}  {x["qtd"]}x {x["item"]} @ {x["preco"]:,.0f} aUEC ({x["loja"]})' for x in e["compras"][:5]]
    if e["saida"]:
        lin.append(f'Saída       {e["saida"]["motivo"]} (cause={e["saida"]["causa"]})')
    lin.append(f'atualizado {datetime.now().strftime("%H:%M:%S")}')
    return "\n".join(lin)


def servir_http(gl: GameLog, porta: int):
    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path.rstrip("/") not in ("", "/estado"):
                self.send_response(404); self.end_headers(); return
            corpo = json.dumps(gl.estado(), ensure_ascii=False).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Content-Length", str(len(corpo)))
            self.end_headers()
            self.wfile.write(corpo)

        def log_message(self, *a):
            pass

    srv = ThreadingHTTPServer(("127.0.0.1", porta), H)
    threading.Thread(target=srv.serve_forever, daemon=True, name="gamelog-http").start()
    return srv


def main(argv=None):
    ap = argparse.ArgumentParser(description="Lê o Game.log do Star Citizen (Ponte SC).")
    ap.add_argument("--log", default=CAMINHO_PADRAO, help="caminho do Game.log")
    ap.add_argument("--http", type=int, metavar="PORTA", help="servir o estado em JSON nesta porta")
    ap.add_argument("--json", metavar="ARQUIVO", help="gravar o estado neste arquivo a cada mudança")
    ap.add_argument("--uma-vez", action="store_true", help="ler o log inteiro, mostrar e sair")
    ap.add_argument("--sem-painel", action="store_true", help="não desenhar o painel no terminal")
    a = ap.parse_args(argv)

    if os.name == "nt":
        os.system("")  # liga cores/ANSI no terminal do Windows
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    def ao_mudar(gl: GameLog):
        if a.json:
            tmp = a.json + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(gl.estado(), f, ensure_ascii=False, indent=1)
            os.replace(tmp, a.json)

    gl = GameLog(a.log, ao_mudar=ao_mudar)

    if a.uma_vez:
        if not gl.caminho.exists():
            sys.exit(f"Game.log não encontrado: {gl.caminho}")
        gl.ler_tudo()
        print(painel_texto(gl.estado()))
        return

    if a.http:
        servir_http(gl, a.http)
        print(f"JSON em http://127.0.0.1:{a.http}/estado")
    gl.iniciar_thread()
    try:
        while True:
            if not a.sem_painel:
                sys.stdout.write("\x1b[H\x1b[2J" + painel_texto(gl.estado()) + "\n(Ctrl+C para sair)\n")
                sys.stdout.flush()
            time.sleep(1)
    except KeyboardInterrupt:
        gl.parar()


if __name__ == "__main__":
    main()
