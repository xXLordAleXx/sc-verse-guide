"""Avisos do jogo (Game.log) separados por assunto: ferimentos, naves destruídas, contratos, crimes, prêmios, hangar...

O jogo grava no log cada aviso que mostra no canto da tela (HUD), em inglês ou na tradução da comunidade. Alguns
ocupam duas linhas (título e texto). Aqui cada um ganha um tipo; as dicas de tutorial são reconhecidas e ficam de fora.

Ferimentos: o jogo só diz quando um ferimento aparece ("Minor Injury Detected - Left arm - Tier 3 Treatment
Required") e quando a cama médica trata cada parte (<MED BED HEAL>). Morrer troca o corpo. O que foi tratado de outro
jeito a pessoa marca à mão. A vida também diz algo (vigia.py): ferimento reduz a
vida máxima, então quando ela volta ao total o ferimento leve sarou. O moderado e o grave o jogo só dá por tratados na
cama médica, e remédio alivia por um tempo: eles ficam como "aliviado". Como o app relê o log inteiro ao abrir, a hora em que cada parte ficou boa fica guardada
em %LOCALAPPDATA%\\PonteSC\\ferimentos.json.
"""
from __future__ import annotations

import json
import re
import unicodedata
from collections import deque
from datetime import datetime, timezone

try:
    from .caminhos import pasta_dados
except ImportError:                      # gamelog.py rodando sozinho
    pasta_dados = None

PARTES = {"cabeca": ("head", "cabeca"), "torso": ("torso",), "braco_e": ("left arm", "braco esquerdo"),
          "braco_d": ("right arm", "braco direito"), "perna_e": ("left leg", "perna esquerda"),
          "perna_d": ("right leg", "perna direita")}
_PARTE = {n: k for k, ns in PARTES.items() for n in ns}
_CAMA = {"head": "cabeca", "torso": "torso", "leftArm": "braco_e", "rightArm": "braco_d", "leftLeg": "perna_e",
         "rightLeg": "perna_d"}
# medicamento na mão (o log diz quando a pessoa pega, não quando aplica); nomes do jogo
REMEDIO = {"healing": "MedPen (Hemozal)", "painkiller": "OpioPen (Roxaphen)", "adrenaline": "AdrenaPen (Demexatrine)",
           "steroid": "CorticoPen (Sterogen)", "steroids": "CorticoPen (Sterogen)", "overdoseRevival": "DetoxPen (Resurgera)",
           "radiation": "DeconPen (Canoiodide)", "gopill": "BoostPen (Modamphetamine)", "tpn": "VitalityPen"}
RE_REMEDIO = re.compile(r"Player\[([^\]]+)\] Attachment\[[^,]*, (?:crlf_consumable_(\w+?)_\d+|(crlf_medgun_01)\w*), \d+\].*"
                        r"Port\[weapon_attach_hand_")
FOLGA_MORTE_S = 5     # os ferimentos do corpo que morreu ainda chegam logo depois da morte

RE_FERIDO = re.compile(r"^(?:\w+ injury detected|lesao \w+ detectada) - (.+?) - (?:tier (\d) treatment required"
                       r"|tratamento nivel (\d) necessario)$")
RE_CAMA = re.compile(r"Perform surgery event Success.*?(head: \w+ .*)")
RE_CONTRATO = re.compile(r"^(?:contract (accepted|complete|failed|shared|withdrawn)|contrato (aceito|concluido|falhou|"
                         r"fracassado|compartilhado|retirado)) ?: *", re.I)
RE_OBJETIVO = re.compile(r"^(?:(new) objective|objective (complete|withdrawn|failed)|(novo) objetivo|objetivo (concluido|"
                         r"retirado|falhou)) ?: *", re.I)
RE_AUEC = re.compile(r"^(?:awarded|premio|recebeu|voce recebeu|concedido)\D{0,12}([\d.,]*\d) auec")
RE_CRIME = re.compile(r"^(?:crime committed|crime cometido) ?: *", re.I)
RE_CONTRA = re.compile(r"^(?:against|contra) +", re.I)
RE_FILA = re.compile(r"(?:your place|sua posicao|seu lugar)\D*(\d+)")
RE_JURIS = re.compile(r"^(?:entered (.+) jurisdiction|entrando na jurisdi[çc][ãa]o ?: *(.+))$", re.I)
RE_CANAL = re.compile(r"^(?:you have (joined|left)(?: the)? channel|voce (se juntou ao|saiu do) canal) '?(.+?)(?: : [^:]*)?'?\.?$")
RE_TAG = re.compile(r"<EM\d>(.*?)</EM\d>")
RE_MISSAO = re.compile(r"MissionId: \[([0-9a-f-]{36})\]")
RE_NICK = re.compile(r"^[A-Za-z0-9_-]{2,40}$")
RE_DESTRUIDA = re.compile(r"Vehicle '[^']*' \[(\d+)\] class '([^']*)' \(owner player \[(\d+)\].*?reason \[(\w+)\] "
                          r"level \[\d\] -> \[(\d)\].*?killer '([^']*)' \[(\d+)\]")

CONTRATO = {"accepted": "aceito", "complete": "concluido", "failed": "falhou", "shared": "compartilhado",
            "withdrawn": "retirado", "fracassado": "falhou"}
CONTRATO_TXT = {"aceito": "Contrato aceito", "concluido": "Contrato concluído", "falhou": "Contrato falhou",
                "compartilhado": "Contrato compartilhado", "retirado": "Contrato retirado"}
OBJETIVO_TXT = {"new": "Novo objetivo", "novo": "Novo objetivo", "complete": "Objetivo concluído",
                "concluido": "Objetivo concluído", "withdrawn": "Objetivo retirado", "retirado": "Objetivo retirado",
                "failed": "Objetivo falhou", "falhou": "Objetivo falhou"}
CRIMES = {"armistice violation": "Violação do armistício", "homicide": "Homicídio",
          "negligent homicide": "Homicídio culposo", "grievous bodily harm": "Lesão corporal grave",
          "destruction of vehicle": "Destruição de veículo"}
MOTIVO = {"Combat": "combate", "Collision": "colisão", "SelfDestruct": "autodestruição",
          "ShipItemCritical": "falha de um componente", "GameRules": "removida pelo jogo"}
# começo do aviso (sem acento, minúsculas) -> tipo e texto; o texto None mantém o do jogo
FIXOS = (
    ("crimestat rating increased", "crime", "Seu CrimeStat subiu"),
    ("standby, local emergency services", "saude", "Serviços de emergência a caminho"),
    ("aguarde, os servicos de emergencia", "saude", "Serviços de emergência a caminho"),
    ("hangar request completed", "hangar", "Hangar liberado"),
    ("solicitacao de hangar concluida", "hangar", "Hangar liberado"),
    ("transaction complete", "dinheiro", "Compra ou venda concluída"),
    ("transacao concluida", "dinheiro", "Compra ou venda concluída"),
    ("restricted area", "zona", "Área restrita: sua nave pode ser apreendida"),
    ("leaving restricted area", "zona", "Saiu da área restrita"),
    ("saindo da area restrita", "zona", "Saiu da área restrita"),
    ("entering armistice zone", "zona", "Zona de armistício: combate proibido"),
    ("entrando na zona armisticio", "zona", "Zona de armistício: combate proibido"),
    ("leaving armistice zone", "zona", "Saiu da zona de armistício"),
    ("saindo da zona de armisticio", "zona", "Saiu da zona de armistício"),
    ("entered monitored space", "zona", "Espaço monitorado: crimes são registrados"),
    ("exited monitored space", "zona", "Saiu do espaço monitorado"),
    ("entering private property", "zona", "Propriedade privada"),
    ("entrando em territorio privado", "zona", "Propriedade privada"),
    ("leaving private property", "zona", "Saiu da propriedade privada"),
    ("saindo da propriedade privada", "zona", "Saiu da propriedade privada"),
    ("quantum travel: your destination is obstructed", "quantum", "Destino do quantum obstruído: vá antes a outro ponto"),
    ("a refinery work order", "refino", None),
)


def sem_acento(s: str) -> str:
    """Minúsculas e sem acento, com o mesmo tamanho do original (dá para cortar um pela posição do outro)."""
    return "".join(unicodedata.normalize("NFD", c)[0] for c in s).lower()


def _seg(ts: str) -> float:
    try:
        return datetime.fromisoformat(ts.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return 0.0


def _titulo(s: str) -> str:
    """Tira as marcas do pacote de tradução ("<EM4>[300 Rep] [BP]*</EM4>") e os campos que o jogo não preencheu."""
    return re.sub(r"\s+", " ", re.sub(r"~mission\(\w+\)", "…", RE_TAG.sub("", s))).strip(" :")


def nome_nave(classe: str) -> str:
    c = re.sub(r"_\d{6,}$", "", classe)
    return re.sub(r"_(?:PU|AI|Unmanned)(?:_.*)?$", "", c).replace("_", " ").strip()


def _npc(classe: str) -> bool:
    return bool(re.search(r"_(?:PU|AI|Unmanned)(?:_|$)", classe))


def _quem(nome: str, ident: str) -> tuple[str, bool]:
    """(nome para mostrar, é jogador?) de quem destruiu a nave."""
    if ident == "0" or nome in ("", "none", "unknown"):
        return "", False
    if not nome.endswith("_" + ident):               # entidade do jogo leva o id no nome; jogador não
        return (nome, True) if RE_NICK.match(nome) else ("", False)
    if "Debris" in nome:
        return "destroços", False
    if re.match(r"(?:PU_|NPC)", nome):
        return "NPC", False
    if "PDC" in nome or "Turret" in nome:
        return "torre automática", False
    n = nome_nave(nome)
    return (n + (" (NPC)" if _npc(nome) else ""), False) if re.match(r"[A-Z]{3,4} ", n) else ("", False)


class Avisos:
    def __init__(self, arquivo=None):
        self._arq = arquivo or (pasta_dados() / "ferimentos.json" if pasta_dados else None)
        self._feed: deque = deque(maxlen=60)
        self._naves: deque = deque(maxlen=30)
        self._naves_ids: set[str] = set()
        self._fer: dict[str, dict] = {}
        self._titulos: dict[str, str] = {}
        self._vistos: set = set()            # (missão, aviso): ao voltar ao servidor o jogo repete todos
        self._ultimos: dict[str, dict] = {}  # ferimentos que chegaram na mesma hora
        self._morte = 0.0
        self._remedio: dict | None = None
        self._paralisia: dict[str, str] = {}   # "bracos" ou "pernas" -> hora do aviso
        self._sangra = ""                      # hora do último aviso de sangramento
        self.geid = ""
        self.auec = 0
        self.crimes = 0
        self.abates = 0
        self.perdas = 0
        self._bom: dict[str, str] = {}        # parte -> hora em que ficou boa
        try:
            d = json.loads(self._arq.read_text(encoding="utf-8")) if self._arq else {}
            self._bom = {k: v for k, v in d.items() if k in PARTES and isinstance(v, str)}
        except (OSError, ValueError, AttributeError):
            pass

    # ------------------------------------------------------------ ferimentos
    def _guardar(self) -> None:
        if self._arq:
            try:
                self._arq.write_text(json.dumps(self._bom), encoding="utf-8")
            except OSError:
                pass

    def curar(self, partes=None, ts: str | None = None) -> bool:
        """A parte ficou boa (cama médica, corpo novo ou a pessoa marcou). Sem partes: todas."""
        ts = ts or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"
        antes = dict(self._bom)
        for membro in ("bracos", "pernas"):
            if not partes or any(p.startswith(membro[:-1]) for p in partes):
                self._paralisia.pop(membro, None)
        for p in partes or PARTES:
            if p in PARTES:
                if ts > self._bom.get(p, ""):
                    self._bom[p] = ts
                if p in self._fer and self._fer[p]["hora"] <= ts:
                    del self._fer[p]
        if self._bom != antes:
            self._guardar()
        return True

    def morreu(self, ts: str | None = None) -> bool:
        ts = ts or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"
        self._morte = max(self._morte, _seg(ts))
        self._remedio, self._sangra = None, ""
        return self.curar(None, ts)

    def cama(self, resto: str, ts: str) -> bool:
        m = RE_CAMA.search(resto)
        if not m:
            return False
        partes = [_CAMA[k] for k, v in re.findall(r"(\w+): (true|false)", m.group(1)) if v == "true" and k in _CAMA]
        if not partes:
            return False
        self._por(ts, "saude", "Ferimento tratado na cama médica")
        return self.curar(partes, ts)

    def _ferido(self, ts: str, parte: str, nivel: int) -> bool:
        if self._ultimos.get("hora") != ts:
            self._ultimos = {"hora": ts, "partes": set()}
        if nivel == 1:
            self._ultimos["partes"].add(parte)
        if len(self._ultimos["partes"]) == len(PARTES):   # o corpo inteiro grave no mesmo instante: a pessoa morreu
            return self.morreu(ts)
        if ts <= self._bom.get(parte, "") or 0 <= _seg(ts) - self._morte <= FOLGA_MORTE_S:
            return False
        atual = self._fer.get(parte)
        if atual is None or nivel <= atual["nivel"]:   # nível 1 é o mais grave
            self._fer[parte] = {"nivel": nivel, "hora": ts}
        return True

    def vida_cheia(self, limite_voltou: bool) -> None:
        """A vida voltou ao total. limite_voltou: o app viu a vida máxima cair com o ferimento e agora voltar."""
        if limite_voltou:
            self.curar(None)
            return
        self.curar([p for p, x in self._fer.items() if x["nivel"] == 3] or ["-"])
        for x in self._fer.values():
            x["aliviado"] = True
        self._paralisia.clear()

    def remedio(self, ts: str, resto: str, eu: str | None) -> bool:
        m = RE_REMEDIO.search(resto)
        if not m or eu and m.group(1).lower() != eu.lower():
            return False
        nome = "ParaMed" if m.group(3) else REMEDIO.get(m.group(2))
        if nome:
            self._remedio = {"nome": nome, "hora": ts}
        return bool(nome)

    def sangrando(self, agora: float) -> bool:
        return bool(self._sangra) and 0 <= agora - _seg(self._sangra) < 120

    # ------------------------------------------------------------ avisos do HUD
    def _por(self, ts: str, tipo: str, txt: str) -> bool:
        for u in list(self._feed)[-6:]:
            if u["txt"] == txt and _seg(ts) - _seg(u["hora"]) < 3:
                return False                             # o jogo repete o mesmo aviso
        self._feed.append({"hora": ts, "tipo": tipo, "txt": txt})
        return True

    def aviso(self, ts: str, texto: str, segunda: str = "", linha: str = "") -> bool:
        """Um aviso do HUD (e a segunda linha, quando há). Devolve True se entrou na lista."""
        texto, segunda = texto.strip().rstrip(":").strip(), segunda.strip().rstrip(":").strip()
        k = sem_acento(texto)
        if not k:
            return False
        if k.startswith("partial paralysis"):
            membro = "pernas" if "legs" in k else "bracos"
            self._paralisia[membro] = ts
            for p, x in self._fer.items():
                if p.startswith(membro[:-1]):
                    x.pop("aliviado", None)          # o efeito do remédio passou
            return True
        if k.startswith("bleeding: you are bleeding"):
            self._sangra = ts
            return self._por(ts, "saude", "Você está sangrando: use MedPen (Hemozal)")
        if (m := RE_FERIDO.match(k)):
            parte = _PARTE.get(m.group(1).strip())
            return bool(parte) and self._ferido(ts, parte, min(3, max(1, int(m.group(2) or m.group(3)))))
        i = RE_MISSAO.search(linha)
        if i and set(i.group(1)) - set("0-"):
            if (i.group(1), k) in self._vistos:
                return False
            self._vistos.add((i.group(1), k))
        if (m := RE_CONTRATO.match(k)):
            r = (m.group(1) or m.group(2)).lower()
            r, nome = CONTRATO.get(r, r), _titulo(texto[m.end():])
            if i and "…" not in nome:
                self._titulos[i.group(1)] = nome
            return self._por(ts, "contrato", f"{CONTRATO_TXT[r]}: {nome}")
        if (m := RE_OBJETIVO.match(k)):
            r = next(g for g in m.groups() if g).lower()
            return self._por(ts, "contrato", f"{OBJETIVO_TXT[r]}: {_titulo(texto[m.end():])}")
        if (m := RE_AUEC.match(k)):
            v = int(re.sub(r"\D", "", m.group(1)))
            self.auec += v
            return self._por(ts, "dinheiro", f"Prêmio de {v:,} aUEC".replace(",", "."))
        if re.match(r"you've earned", k):
            premio = re.sub(r"^(\d+) rewards?$", r"\1 itens", texto.partition(":")[2].strip(), flags=re.I)
            onde = re.sub(r"^access them (?:at|in|from) (?:the )?", "", segunda, flags=re.I).rstrip(".")
            return self._por(ts, "dinheiro", f"Prêmio recebido: {premio}" + (f" (retire em {onde})" if onde else ""))
        if (m := RE_CANAL.match(k)):
            entrou = m.group(1) == "joined" or (m.group(2) or "").startswith("se")
            return self._por(ts, "nave", ("Entrou na nave: " if entrou else "Saiu da nave: ") + texto[m.start(3):m.end(3)])
        if "quantum travel" in k and ("calibration" in k or "calibracao" in k):
            quem = re.search(r" (?:By|por) (\S+)$", texto)
            return self._por(ts, "quantum", ("Quantum calibrado" if "complete" in k or "conclu" in k else
                                             "Calibrando o quantum") + (f" ({quem.group(1)})" if quem else ""))
        if k.startswith("received blueprint"):
            return self._por(ts, "blueprint", "Blueprint recebido: " + texto.partition(":")[2].strip())
        if (m := RE_CRIME.match(k)):
            self.crimes += 1
            nome = texto[m.end():].strip()
            alvo = RE_CONTRA.sub("", segunda)
            return self._por(ts, "crime", "Você cometeu um crime: " + CRIMES.get(nome.lower(), nome.capitalize())
                             + (f", contra {alvo}" if RE_NICK.match(alvo) else ""))
        if k.startswith(("joined hangar queue", "entrou na fila do hangar")):
            m = RE_FILA.search(sem_acento(segunda))
            return self._por(ts, "hangar", "Na fila do hangar" + (f": posição {m.group(1)}" if m else ""))
        if (m := RE_JURIS.match(texto)):
            j = (m.group(1) or m.group(2)).strip()
            return self._por(ts, "zona", "Região sem lei" if sem_acento(j) in ("ungoverned", "sem governo") else f"Jurisdição: {j}")
        for ini, tipo, txt in FIXOS:
            if k.startswith(ini):
                return self._por(ts, tipo, txt or _titulo(texto))
        if segunda or len(texto) > 90 or re.match(r"^[^:]{3,60}: .{25,}", texto):
            return False                                 # dica de tutorial, ou aviso de duas linhas de outro assunto
        nome = _titulo(texto)
        if nome in self._titulos.values():
            return False                                 # só o título: o contrato acabou, e isso já vem do EndMission
        return self._por(ts, "outro", nome)

    def titulo_missao(self, mid: str) -> str | None:
        return self._titulos.get(mid)

    # ------------------------------------------------------------ naves destruídas
    def destruida(self, ts: str, resto: str, eu: str | None) -> dict | None:
        m = RE_DESTRUIDA.search(resto)
        if not m or m.group(5) != "2" or m.group(1) in self._naves_ids:
            return None
        ident, classe, dono, motivo, _, matador, mid = m.groups()
        quem, jogador = _quem(matador, mid)
        eu_fiz = bool(jogador and (mid == self.geid or eu and quem.lower() == eu.lower()))
        minha = bool(self.geid and dono == self.geid)
        x = {"hora": ts, "nave": nome_nave(classe), "npc": _npc(classe), "minha": minha, "quem": quem,
             "jogador": jogador, "eu": eu_fiz, "motivo": MOTIVO.get(motivo, motivo), "combate": motivo == "Combat"}
        self._naves_ids.add(ident)
        self._naves.append(x)
        self.abates += eu_fiz and not minha and motivo == "Combat"
        self.perdas += minha
        return x

    def estado(self) -> dict:
        return {"ferimentos": {k: dict(v) for k, v in self._fer.items()}, "remedio": self._remedio,
                "paralisia": dict(self._paralisia), "feed": list(self._feed)[::-1],
                "naves": list(self._naves)[::-1], "abates": self.abates, "perdas": self.perdas,
                "auec": self.auec, "crimes": self.crimes}
