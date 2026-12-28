"""Aviso de saída do quantum: conta o tempo até um ponto da rota (ex.: Aaron Halo) e avisa a hora de sair.

Só avisa, com voz, som e texto. Quem sai do quantum é o jogador: os termos de desenvolvedor da CIG
(seção 4) proíbem que a telemetria dispare qualquer ação no jogo. Não ligar isto ao teclado nem ao
TriggerGameAction.

O jogo informa os metros que faltam até o destino (vehicle.state.quantum_travel.remaining_distance_m).
As posições dos lugares dizem em que distância restante cada rota cruza o cinturão.
"""
from __future__ import annotations

import json
import math
import threading
import time
from collections import deque
from pathlib import Path

from . import voz
from .caminhos import ler_config, salvar_config

GM = 1e9                       # 1 Gm = 1 milhão de km
TOLERANCIA_ROTA = 0.05         # salto com tamanho 5% diferente do da rota escolhida = outra rota
CONTAGEM = (10, 3, 2, 1, 0)    # segundos antes do ponto
PADRAO = {"ligado": False, "modo": "rota", "de": "ARC-L1 Wide Forest Station", "para": "CRU-L4 Shallow Fields Station",
          "faixa": 5, "cruzamento": 0, "distancia_gm": 14.3, "antecedencia_s": 0.5, "voz": True, "som": True, "tela": True}

DADOS = json.loads((Path(__file__).parent / "web" / "dados" / "rotas-cinturao.json").read_text(encoding="utf-8"))
PONTOS = {p["nome"]: p["pos"] for p in DADOS["pontos"]}
FAIXAS = {f["n"]: f for f in DADOS["faixas"]}


def cruzamentos(de: str, para: str, faixa: int) -> tuple[float, list[dict]]:
    """(tamanho da rota, trechos dentro da faixa), em Gm que faltam até o destino, na ordem da viagem."""
    o, d, f = PONTOS[de], PONTOS[para], FAIXAS[faixa]
    tam = math.dist(o, d)
    if tam < 0.5:              # mesmo planeta: não passa pelo cinturão
        return tam, []
    u = [(a - b) / tam for a, b in zip(o, d)]      # do destino para a origem
    b = sum(x * y for x, y in zip(d, u))
    cortes = [0.0, tam]
    for r in (f["de"], f["ate"]):
        delta = b * b - (sum(x * x for x in d) - r * r)
        if delta > 0:
            cortes += [x for x in (-b - math.sqrt(delta), -b + math.sqrt(delta)) if 0 < x < tam]
    cortes.sort()
    achados = []
    for x, y in zip(cortes, cortes[1:]):
        meio = (x + y) / 2
        p = [d[i] + u[i] * meio for i in range(3)]
        if y > x and f["de"] <= math.hypot(*p) <= f["ate"] and abs(p[2]) <= DADOS["espessura"] / 2:
            achados.append({"entra": y, "alvo": meio, "sai": x})
    return tam, achados[::-1]


class SaidaQuantum:
    def __init__(self, tele, tocar=voz.tocar):
        self.tele = tele
        self._tocar = tocar
        self._trava = threading.RLock()
        self.cfg = dict(PADRAO)
        try:
            self.cfg.update(self._validar(ler_config().get("saida_quantum") or {}))
        except (ValueError, TypeError, AttributeError):
            pass
        self._sons: dict[str, Path] = {}
        self._geracao = 0
        self.tem_voz: bool | None = None       # None = ainda preparando
        self._zerar()
        self.ultimo: dict | None = None        # como foi a última saída
        self._preparar()

    def iniciar(self) -> None:
        threading.Thread(target=self._laco, name="saida-quantum", daemon=True).start()

    # ------------------------------------------------------------ configuração
    @staticmethod
    def _validar(c: dict) -> dict:
        r = {}
        for k in ("ligado", "voz", "som", "tela"):
            if k in c:
                r[k] = bool(c[k])
        if "modo" in c:
            if c["modo"] not in ("rota", "distancia"):
                raise ValueError("modo")
            r["modo"] = c["modo"]
        for k in ("de", "para"):
            if k in c:
                if c[k] not in PONTOS:
                    raise ValueError("lugar desconhecido")
                r[k] = c[k]
        if "faixa" in c:
            if int(c["faixa"]) not in FAIXAS:
                raise ValueError("faixa")
            r["faixa"] = int(c["faixa"])
        if "cruzamento" in c:
            r["cruzamento"] = max(0, min(3, int(c["cruzamento"])))
        for k, lo, hi in (("distancia_gm", 0.01, 500.0), ("antecedencia_s", 0.0, 5.0)):
            if k in c:
                v = float(c[k])
                if not lo <= v <= hi:             # também recusa NaN
                    raise ValueError(k)
                r[k] = v
        return r

    def configurar(self, c: dict) -> None:
        novo = self._validar(c)
        with self._trava:
            if {"de", "para", "faixa"} & novo.keys():
                novo.setdefault("cruzamento", 0)
            sons = any(novo.get(k, self.cfg[k]) != self.cfg[k] for k in ("voz", "som"))
            alvo = any(novo.get(k, self.cfg[k]) != self.cfg[k]
                       for k in ("ligado", "modo", "de", "para", "faixa", "cruzamento", "distancia_gm"))
            self.cfg.update(novo)
            cfg = ler_config()
            cfg["saida_quantum"] = self.cfg
            salvar_config(cfg)
            if alvo:
                self._zerar()
        if sons:
            self._preparar()

    def _preparar(self) -> None:
        """Monta os sons em segundo plano (a voz do Windows leva alguns segundos na primeira vez)."""
        with self._trava:
            self._geracao += 1
            minha, com_voz, com_som = self._geracao, self.cfg["voz"], self.cfg["som"]

        def montar():
            frases = {"prepare": "Prepare para sair do quantum", "saia": "Saia agora!",
                      "rota": "Rota diferente da escolhida. Sem aviso neste salto."}
            falas = {k: voz.fala(t) for k, t in frases.items()} if com_voz else {}
            curto = voz.bipe(880, 0.12) if com_som else None
            longo = voz.bipe(1320, 0.35) if com_som else None
            partes = {"prepare": (curto, falas.get("prepare")), "tique": (curto,),
                      "saia": (longo, falas.get("saia")), "rota": (falas.get("rota"),)}
            sons = {}
            try:
                for k, ps in partes.items():
                    if any(ps):
                        sons[k] = voz.salvar(f"quantum-{k}-{int(com_voz)}{int(com_som)}", *ps)
            except OSError:
                pass
            with self._trava:
                if minha == self._geracao:
                    self._sons = sons
                    if com_voz:
                        self.tem_voz = all(falas.values())
        threading.Thread(target=montar, name="sons-quantum", daemon=True).start()

    def alvo(self) -> dict | None:
        """Ponto escolhido: metros que faltam até o destino quando a nave deve sair."""
        c = self.cfg
        if c["modo"] == "distancia":
            return {"alvo": c["distancia_gm"], "entra": None, "sai": None, "tamanho": None}
        tam, cr = cruzamentos(c["de"], c["para"], c["faixa"])
        if not cr:
            return None
        return {**cr[min(c["cruzamento"], len(cr) - 1)], "tamanho": tam}

    # ------------------------------------------------------------ durante o salto
    def _zerar(self) -> None:
        self.fase = "espera"          # espera, contando, avisado, rota_diferente, passou
        self.falta_s: float | None = None
        self.restante: float | None = None
        self._amostras: deque = deque(maxlen=40)
        self._dados: set[int] = set()

    def _avisar(self, som: str, titulo: str = "", detalhe: str = "", segundos: float = 2.0) -> None:
        if som in self._sons:
            self._tocar(self._sons[som])
        if titulo and self.cfg["tela"]:
            from .sobreposicao import sobreposicao
            sobreposicao().mostrar(titulo, detalhe, segundos)

    def passo(self, viajando: bool, restante: float | None, quando: float, agora: float) -> None:
        """Um quadro da telemetria. `quando` = hora em que o quadro chegou; `agora` = hora atual."""
        with self._trava:
            alvo = self.alvo() if self.cfg["ligado"] else None
            if alvo is None or not viajando or restante is None:
                if self.fase != "espera":
                    self._fim(alvo)
                return
            ponto = alvo["alvo"] * GM
            if self._amostras and restante > self._amostras[-1][1] + 1e6:   # a distância subiu: outro salto
                self._fim(alvo)
            if not self._amostras:
                tam = alvo["tamanho"]
                if tam and abs(restante / GM - tam) > tam * TOLERANCIA_ROTA:
                    self.fase = "rota_diferente"
                    self._avisar("rota", "Rota diferente da escolhida", "sem aviso neste salto", 4)
                else:
                    self.fase = "contando" if restante > ponto else "passou"
            self.restante = restante
            if not self._amostras or quando > self._amostras[-1][0]:
                self._amostras.append((quando, restante))
            if self.fase != "contando" or len(self._amostras) < 3:
                return
            t1, r1 = self._amostras[-1]
            t0, r0 = next((a for a in self._amostras if t1 - a[0] <= 0.5), self._amostras[0])
            if t1 <= t0 or r0 <= r1:
                return
            vel = (r0 - r1) / (t1 - t0)
            self.falta_s = (r1 - ponto) / vel - (agora - t1) - self.cfg["antecedencia_s"]
            novos = [s for s in CONTAGEM if self.falta_s <= s and s not in self._dados]
            if not novos:
                return
            self._dados.update(novos)
            s = min(novos)                       # se pulou algum, vale só o mais perto
            if s == 0:
                self.fase = "avisado"
                self._avisar("saia", "SAIA AGORA", "saia do quantum", 3)
            elif s == 10:
                self._avisar("prepare", "Prepare para sair", f"{max(1, round(self.falta_s))} segundos", 2)
            else:
                self._avisar("tique", str(s), "sair do quantum", 1)

    def _fim(self, alvo: dict | None) -> None:
        if alvo and self.fase in ("contando", "avisado") and self.restante is not None:
            r = self.restante / GM
            self.ultimo = {"restante_gm": r, "alvo_gm": alvo["alvo"], "avisou": self.fase == "avisado",
                           "dentro": None if alvo["entra"] is None else alvo["sai"] <= r <= alvo["entra"]}
        self._zerar()

    def _laco(self) -> None:
        while True:
            try:
                q, em, _ = self.tele.ultimo()
                qt = (((q or {}).get("vehicle") or {}).get("state") or {}).get("quantum_travel") or {}
                agora = time.time()
                viajando = str(qt.get("state", "")).endswith("TRAVELING") and self.tele.conectado and agora - em < 2
                rem = qt.get("remaining_distance_m")
                self.passo(viajando, float(rem) if rem is not None else None, em, agora)
                time.sleep(0.02 if viajando and self.cfg["ligado"] else 0.2)
            except Exception:                    # um quadro estranho não pode derrubar os avisos
                time.sleep(0.5)

    # ------------------------------------------------------------ página
    def testar(self) -> None:
        def seq():
            self._avisar("prepare", "Prepare para sair", "teste do aviso", 2)
            time.sleep(3)
            for s in (3, 2, 1):
                self._avisar("tique", str(s), "teste do aviso", 1)
                time.sleep(1)
            self._avisar("saia", "SAIA AGORA", "teste do aviso", 3)
        threading.Thread(target=seq, name="teste-quantum", daemon=True).start()

    def estado(self) -> dict:
        with self._trava:
            c = dict(self.cfg)
            cr = cruzamentos(c["de"], c["para"], c["faixa"])[1] if c["modo"] == "rota" else []
            return {"cfg": c, "alvo": self.alvo(), "cruzamentos": cr, "fase": self.fase, "falta_s": self.falta_s,
                    "restante_gm": None if self.restante is None else self.restante / GM,
                    "ultimo": self.ultimo, "tem_voz": self.tem_voz}
