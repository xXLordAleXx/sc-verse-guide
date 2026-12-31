"""Vigia da telemetria: avisa quando a vida cai rápido e completa o que o Game.log não diz sozinho.

- Vida: o jogo manda a saúde várias vezes por segundo, mas não diz que há sangramento. Uma queda grande em poucos
  segundos vira "dano crítico"; uma queda pequena e contínua vira "vida baixando" (o caso do sangramento).
- Quantum: o log do 5.0 grava só o número do destino; o nome vem daqui.
- Vida cheia de novo: ferimento reduz a vida máxima, então a vida de volta ao total renova o desenho do corpo.
- Morte ou corpo novo: os ferimentos anotados pelo log deixam de valer.

Só avisa, com voz, som e texto. Os termos da CIG proíbem que a telemetria dispare qualquer ação no jogo.
"""
from __future__ import annotations

import threading
import time
from collections import deque
from pathlib import Path

from . import voz
from .caminhos import ler_config, salvar_config

PADRAO = {"voz": True, "som": True, "tela": True}
BAIXA = 0.25            # abaixo disso a vida está muito baixa, caindo ou não
PANCADA, PANCADA_S = 0.20, 3.0        # perdeu 20% em 3 s
VARIOS = 0.25           # ou 25% em 10 s: vários tiros, não um sangramento
GOTEJO, GOTEJO_S, GOTEJO_N = 0.03, 10.0, 3   # perdeu 3% em 10 s, em pelo menos 3 quedas seguidas
SEGURA_S = 6.0          # o alerta fica este tempo depois da última queda
REPETE_S = 15.0         # não repete a voz antes disso, a não ser que piore
GRAVIDADE = {"": 0, "gotejo": 1, "pancada": 2, "baixa": 3, "caido": 4}
TEXTO = {"gotejo": ("Vida baixando", "Pode ser sangramento: use um medpen"),
         "pancada": ("Dano crítico detectado", "Proteja-se e trate o ferimento"),
         "baixa": ("Vida muito baixa", "Cure-se agora ou peça socorro"),
         "caido": ("Você caiu", "Peça socorro à party ou por um beacon médico")}
FALA = {"gotejo": "Atenção. Sua vida está baixando.", "pancada": "Dano crítico detectado.",
        "baixa": "Vida muito baixa. Cure-se agora.", "caido": "Você caiu. Peça socorro."}


def _fracao(g) -> float | None:
    try:
        m = float(g["max"])
        return max(0.0, min(1.0, float(g["current"]) / m)) if m > 0 else None
    except (KeyError, TypeError, ValueError):
        return None


class Vida:
    """Só a conta: recebe a vida (0 a 1) e a hora, devolve a situação."""

    def __init__(self):
        self._am: deque = deque(maxlen=400)       # só entra quando o valor muda
        self._ate = 0.0
        self.tipo = ""
        self.zera_s: float | None = None
        self._vivo = False

    def limpar(self) -> None:
        self.__init__()

    def caindo(self, agora: float) -> bool:
        """Perdeu vida há pouco?"""
        return len(self._am) > 1 and agora - self._am[-1][0] < SEGURA_S / 2

    def passo(self, vida: float, agora: float) -> str:
        if self._am and vida > self._am[-1][1] + 0.005:
            self._am.clear()                      # curou: começa a contar de novo
            self._ate = 0.0
        if not self._am or vida < self._am[-1][1] - 0.0005:
            self._am.append((agora, vida))
        while len(self._am) > 1 and agora - self._am[1][0] > GOTEJO_S:
            self._am.popleft()
        self.zera_s = None
        if vida <= 0.001:
            self.tipo = "caido" if self._vivo else ""     # no menu e antes de nascer a vida também vem zerada
            return self.tipo
        self._vivo = True
        # valor que valia no começo de cada janela: a última amostra antes dela
        def antes(s):
            v = self._am[0][1]
            for t, x in self._am:
                if agora - t >= s:
                    v = x
            return v
        novo, quedas = "", len(self._am) - 1
        if antes(PANCADA_S) - vida >= PANCADA or self._am[0][1] - vida >= VARIOS and self.caindo(agora):
            novo = "pancada"
        elif quedas >= GOTEJO_N and self._am[0][1] - vida >= GOTEJO and self.caindo(agora):
            novo = "gotejo"
        if vida < BAIXA:
            novo = "baixa"
        if novo:
            if novo != self.tipo and GRAVIDADE[novo] < GRAVIDADE[self.tipo] and agora < self._ate:
                novo = self.tipo                  # não baixa o tom enquanto o alerta mais grave vale
            else:
                self._ate = agora + SEGURA_S
            self.tipo = novo
        elif agora >= self._ate:
            self.tipo = ""
        if self.tipo and quedas >= GOTEJO_N and self.caindo(agora):
            t0, v0 = self._am[0]
            if agora - t0 >= 1 and v0 > vida:
                self.zera_s = vida / ((v0 - vida) / (agora - t0))
        return self.tipo


class Recuperacao:
    """Percebe quando a vida de quem está ferido volta ao total e fica lá."""

    CHEIA, ABAIXO, FIRME_S = 0.995, 0.985, 3.0

    def __init__(self, cheio: float = 0.0):
        self.cheio = cheio            # vida máxima de quando não havia ferimento
        self.zerar()

    def zerar(self) -> None:
        self.baixou = self.limite_caiu = False
        self._desde: float | None = None

    def passo(self, atual: float, maximo: float, ferido: bool, agora: float) -> str:
        """"" ou, uma vez por recuperação, "cheia" / "limite" (a vida máxima tinha caído e voltou)."""
        if not ferido:
            self.cheio = maximo
            self.zerar()
            return ""
        if not self.cheio:                # só viu a pessoa já ferida: não sabe quanto é a vida inteira
            return ""
        self.cheio = max(self.cheio, maximo)
        v = atual / self.cheio
        self.limite_caiu = self.limite_caiu or maximo < self.cheio * self.ABAIXO
        if v < self.ABAIXO:
            self.baixou, self._desde = True, None
        elif v >= self.CHEIA and self.baixou:
            self._desde = self._desde or agora
            if agora - self._desde >= self.FIRME_S:
                r = "limite" if self.limite_caiu else "cheia"
                self.zerar()
                return r
        return ""


class Vigia:
    def __init__(self, tele, gamelog=None, tocar=voz.tocar):
        self.tele, self.gamelog, self._tocar = tele, gamelog, tocar
        self.vida = Vida()
        self.cfg = dict(PADRAO)
        c = ler_config().get("alerta_vida")
        if isinstance(c, dict):
            self.cfg.update({k: bool(c[k]) for k in PADRAO if k in c})
        self._ev = time.time()
        self._falado = ("", 0.0)
        self._sons: dict[str, Path] = {}
        self._geracao = 0
        self._teste = 0.0
        self.rec = Recuperacao(float(ler_config().get("vida_maxima") or 0))
        self._subiu = (0.0, 0.0)                # (vida, hora da última alta)
        self._caido: float | None = None        # a vida que tinha quando o jogo disse que a pessoa caiu
        self._preparar()

    def iniciar(self) -> None:
        threading.Thread(target=self._laco, name="vigia", daemon=True).start()

    def configurar(self, c: dict) -> None:
        novo = {k: bool(c[k]) for k in PADRAO if k in c}
        if novo:
            self.cfg.update(novo)
            cfg = ler_config()
            cfg["alerta_vida"] = self.cfg
            salvar_config(cfg)
            self._preparar()
        if c.get("testar"):
            self._teste = time.time() + 5
            self._avisar("pancada")

    def _preparar(self) -> None:
        self._geracao += 1
        minha, com_voz, com_som = self._geracao, self.cfg["voz"], self.cfg["som"]
        qual = voz.escolhida()

        def montar():
            sons = {}
            try:
                bipe = voz.bipe(660, 0.14) + voz.bipe(990, 0.18) if com_som else None
                for k, t in FALA.items():
                    partes = (bipe, voz.fala(t, qual) if com_voz else None)
                    if any(partes):
                        sons[k] = voz.salvar(f"vida-{k}-{qual}-{int(com_voz)}{int(com_som)}", *partes)
            except OSError:
                pass
            if minha == self._geracao:
                self._sons = sons
        threading.Thread(target=montar, name="sons-vida", daemon=True).start()

    def _avisar(self, tipo: str) -> None:
        if tipo in self._sons:
            self._tocar(self._sons[tipo])
        if self.cfg["tela"]:
            from .sobreposicao import sobreposicao
            sobreposicao().mostrar(*TEXTO[tipo], 3.0)

    def passo(self, q: dict | None, agora: float) -> None:
        """Um quadro da telemetria (None = sem dados do jogo agora)."""
        novos = [(t, e) for t, e in list(self.tele.eventos) if t > self._ev]
        if novos:
            self._ev = novos[-1][0]
            if any(e.endswith(("ACTOR_DEAD", "ACTOR_RESPAWN")) for _, e in novos):
                self.vida.limpar()
                self.rec.zerar()
                self._caido = None
                if self.gamelog is not None:
                    self.gamelog.morreu()
            elif any(e.endswith("ACTOR_DOWNED") for _, e in novos):
                self._caido = 0.0
        ator = (q or {}).get("actor") or {}
        g = (ator.get("vitals") or {}).get("health")
        v = _fracao(g)
        if v is None:
            self.vida.limpar()
        else:
            self._recuperar(g, v, agora)
            tipo = self.vida.passo(v, agora)
            if self._caido is not None:
                self._caido = self._caido or v
                if v > self._caido + 0.05:
                    self._caido = None             # alguém levantou a pessoa
                else:
                    tipo = self.vida.tipo = "caido"
            ant, quando = self._falado
            if tipo and (GRAVIDADE[tipo] > GRAVIDADE[ant] or agora - quando >= REPETE_S and tipo != "caido"
                         and self.vida.caindo(agora)):
                self._falado = (tipo, agora)
                self._avisar(tipo)
            elif not tipo and agora - quando >= SEGURA_S:
                self._falado = ("", quando)
        qt = (((q or {}).get("vehicle") or {}).get("state") or {}).get("quantum_travel") or {}
        dest = (qt.get("destination") or {}).get("display_name")
        if dest and self.gamelog is not None:
            self.gamelog.destino_quantum(dest, agora)

    def _recuperar(self, g: dict, v: float, agora: float) -> None:
        if v > self._subiu[0] + 0.002:
            self._subiu = (v, agora if self._subiu[1] else 0.001)   # a primeira leitura não é uma alta
        elif v < self._subiu[0]:
            self._subiu = (v, self._subiu[1] or 0.001)
        if self.gamelog is None or v <= 0.001:
            return
        antes = self.rec.cheio
        r = self.rec.passo(float(g["current"]), float(g["max"]), self.gamelog.ferido(), agora)
        if self.rec.cheio != antes:
            cfg = ler_config()
            cfg["vida_maxima"] = self.rec.cheio
            salvar_config(cfg)
        if r:
            self.gamelog.vida_cheia(r == "limite")

    def _laco(self) -> None:
        while True:
            try:
                q, em, _ = self.tele.ultimo()
                agora = time.time()
                self.passo(q if q and self.tele.conectado and agora - em < 3 else None, agora)
            except Exception:                     # um quadro estranho não pode derrubar os avisos
                pass
            time.sleep(0.2)

    def estado(self) -> dict:
        tipo = "pancada" if time.time() < self._teste else self.vida.tipo
        titulo, texto = TEXTO.get(tipo, ("", ""))
        if tipo == "gotejo" and self.gamelog is not None and self.gamelog.sangrando(time.time()):
            titulo, texto = "Sangramento", "Use MedPen (Hemozal) para estancar"
        return {"tipo": tipo, "titulo": titulo, "texto": texto, "subindo": time.time() - self._subiu[1] < 4,
                "zera_s": self.vida.zera_s, "cfg": dict(self.cfg)}
