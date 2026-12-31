"""Aviso de saída do quantum: conta o tempo até um ponto que o jogo não marca e avisa a hora de sair.

Só avisa, com voz, som e texto. Quem sai do quantum é o jogador: os termos de desenvolvedor da CIG
(seção 4) proíbem que a telemetria dispare qualquer ação no jogo. Não ligar isto ao teclado nem ao
TriggerGameAction.

O jogo informa os metros que faltam até o destino (vehicle.state.quantum_travel.remaining_distance_m).
O mapa 3D (web/mapa3d) escolhe a rota e manda as posições: de onde sair, para onde mirar e o ponto. Um ponto
fora das retas entre destinos do jogo pede dois saltos; a posição real em que a pessoa saiu do primeiro
(destino + distância que faltava) corrige a conta do segundo.
"""
from __future__ import annotations

import math
import threading
import time
from collections import deque
from pathlib import Path

from . import voz
from .caminhos import ler_config, salvar_config

GM = 1e9                       # 1 Gm = 1 milhão de km
TOLERANCIA_ROTA = 0.05         # salto com tamanho 5% diferente do da rota escolhida = outra rota
FOLGA_ROTA = 0.3               # ... ou 0,3 Gm, para saltos curtos
PERTO_DO_PONTO = 1.0           # saiu a menos de 1 Gm do combinado: vale como etapa feita
CONTAGEM = (10, 3, 2, 1, 0)    # segundos antes do ponto
PADRAO = {"ligado": False, "modo": "ponto", "ponto": None, "distancia_gm": 14.3, "antecedencia_s": 0.5,
          "voz": True, "som": True, "tela": True, "vel_gm_s": None}


def na_rota(a, b, x) -> dict:
    """Ponto da reta a -> b mais perto de x: quanto falta até b ali, por quanto passa longe e o tamanho da rota (Gm)."""
    tam = math.dist(a, b)
    if tam < 1e-3:
        return {"alvo": 0.0, "erro": math.dist(b, x), "tamanho": tam}
    u = [(p - q) / tam for p, q in zip(a, b)]              # do destino para a origem
    falta = min(tam, max(0.0, sum((x[i] - b[i]) * u[i] for i in range(3))))
    return {"alvo": falta, "erro": math.dist([b[i] + u[i] * falta for i in range(3)], x), "tamanho": tam}


class SaidaQuantum:
    def __init__(self, tele, tocar=voz.tocar):
        self.tele = tele
        self._tocar = tocar
        self._trava = threading.RLock()
        self.cfg = dict(PADRAO)
        try:
            self.cfg.update(self._validar(ler_config().get("saida_quantum") or {}))
        except (ValueError, TypeError, AttributeError, KeyError):
            pass
        self._sons: dict[str, Path] = {}
        self._geracao = 0
        self.etapa = 0                         # salto atual da rota até o ponto
        self.aqui: list[float] | None = None   # onde a pessoa saiu do último salto (Gm)
        self.concluido = False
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
            if c["modo"] not in ("ponto", "distancia"):
                raise ValueError("modo")
            r["modo"] = c["modo"]
        if "ponto" in c:
            r["ponto"] = SaidaQuantum._ler_ponto(c["ponto"])
        for k, lo, hi in (("distancia_gm", 0.01, 500.0), ("antecedencia_s", 0.0, 5.0), ("vel_gm_s", 0.0, 5.0)):
            if c.get(k) is not None:
                v = float(c[k])
                if not lo <= v <= hi:             # também recusa NaN
                    raise ValueError(k)
                r[k] = v
        return r

    @staticmethod
    def _ler_ponto(p: dict | None) -> dict | None:
        """{"nome", "alvo": [x,y,z], "etapas": [{"de", "para", "a": [x,y,z], "b": [x,y,z]}, ...]}, em Gm."""
        if p is None:
            return None

        def pos(v):
            v = [float(n) for n in v]
            if len(v) != 3 or not all(abs(n) <= 500 for n in v):     # também recusa NaN
                raise ValueError("posição")
            return v
        etapas = [{"de": str(e["de"])[:80], "para": str(e["para"])[:80], "a": pos(e["a"]), "b": pos(e["b"])}
                  for e in p["etapas"]]
        if not 1 <= len(etapas) <= 2:
            raise ValueError("etapas")
        return {"nome": str(p.get("nome", ""))[:80], "alvo": pos(p["alvo"]), "etapas": etapas}

    def configurar(self, c: dict) -> None:
        novo = self._validar(c)
        with self._trava:
            sons = any(novo.get(k, self.cfg[k]) != self.cfg[k] for k in ("voz", "som"))
            alvo = any(novo.get(k, self.cfg[k]) != self.cfg[k]
                       for k in ("ligado", "modo", "distancia_gm")) or "ponto" in novo
            self.cfg.update(novo)
            self._salvar()
            if "ponto" in novo:
                self.etapa, self.aqui, self.concluido = 0, None, False
            if alvo:
                self._zerar()
        if sons:
            self._preparar()

    def _salvar(self) -> None:
        cfg = ler_config()
        cfg["saida_quantum"] = self.cfg
        salvar_config(cfg)

    def _preparar(self) -> None:
        """Monta os sons em segundo plano (a voz do Windows leva alguns segundos na primeira vez)."""
        qual = voz.escolhida()
        with self._trava:
            self._geracao += 1
            minha, com_voz, com_som = self._geracao, self.cfg["voz"], self.cfg["som"]

        def montar():
            frases = {"prepare": "Prepare para sair do quantum", "saia": "Saia agora!",
                      "rota": "Rota diferente da escolhida. Sem aviso neste salto.",
                      "etapa": "Primeiro salto feito. Agora mire no próximo destino e salte de novo."}
            falas = {k: voz.fala(t, qual) for k, t in frases.items()} if com_voz else {}
            curto = voz.bipe(880, 0.12) if com_som else None
            longo = voz.bipe(1320, 0.35) if com_som else None
            partes = {"prepare": (curto, falas.get("prepare")), "tique": (curto,),
                      "saia": (longo, falas.get("saia")), "rota": (falas.get("rota"),),
                      "etapa": (falas.get("etapa"),)}
            sons = {}
            try:
                for k, ps in partes.items():
                    if any(ps):
                        sons[k] = voz.salvar(f"quantum-{k}-{qual}-{int(com_voz)}{int(com_som)}", *ps)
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
            return {"alvo": c["distancia_gm"], "erro": None, "tamanho": None}
        p = c["ponto"]
        if not p or self.concluido:
            return None
        et = p["etapas"]
        x = et[self.etapa + 1]["a"] if self.etapa + 1 < len(et) else p["alvo"]
        return na_rota(self.aqui or et[self.etapa]["a"], et[self.etapa]["b"], x)

    # ------------------------------------------------------------ durante o salto
    def _zerar(self) -> None:
        self.fase = "espera"          # espera, contando, avisado, rota_diferente, passou
        self.falta_s: float | None = None
        self.restante: float | None = None
        self._amostras: deque = deque(maxlen=40)
        self._dados: set[int] = set()
        self._vel_max = 0.0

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
                if tam and abs(restante / GM - tam) > max(FOLGA_ROTA, tam * TOLERANCIA_ROTA):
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
            self._vel_max = max(self._vel_max, vel)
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
        c, feita = self.cfg, False
        if alvo and self.fase in ("contando", "avisado") and self.restante is not None:
            r = self.restante / GM
            self.ultimo = {"restante_gm": r, "alvo_gm": alvo["alvo"], "avisou": self.fase == "avisado", "distancia_gm": None}
            if c["modo"] == "ponto":
                et = c["ponto"]["etapas"][self.etapa]
                a, b, tam = self.aqui or et["a"], et["b"], alvo["tamanho"]
                self.aqui = [b[i] + (a[i] - b[i]) * r / tam for i in range(3)]
                self.ultimo["distancia_gm"] = math.dist(self.aqui, c["ponto"]["alvo"])
                if abs(r - alvo["alvo"]) <= PERTO_DO_PONTO:      # senão a pessoa parou no caminho: a etapa continua
                    feita = True
                    if self.etapa + 1 < len(c["ponto"]["etapas"]):
                        self.etapa += 1
                    else:
                        self.concluido = True
            if 0.005 < self._vel_max / GM < 5:
                c["vel_gm_s"] = round(self._vel_max / GM, 4)
                try:
                    self._salvar()
                except OSError:
                    pass
        self._zerar()
        if feita and not self.concluido:
            self._avisar("etapa", "Mire em " + c["ponto"]["etapas"][self.etapa]["para"], "e salte de novo", 6)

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
            return {"cfg": dict(self.cfg), "alvo": self.alvo(), "etapa": self.etapa, "aqui": self.aqui,
                    "concluido": self.concluido, "fase": self.fase, "falta_s": self.falta_s,
                    "restante_gm": None if self.restante is None else self.restante / GM,
                    "ultimo": self.ultimo, "tem_voz": self.tem_voz}
