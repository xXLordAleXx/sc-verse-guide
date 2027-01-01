"""Fala o nome do minério que o Scanner identificou, sem ficar repetindo.

Regras: só o nome; precisa de duas leituras seguidas do mesmo número (uma leitura errada não fala);
o mesmo número só volta a ser falado depois de CALADO_S sem ser visto, mas um número diferente do mesmo
minério (outra rocha, grupo maior ou menor) fala de novo; e nunca corta um aviso de perigo.
"""
from __future__ import annotations

import threading
import time

from . import voz

CALADO_S = 120.0        # o mesmo número fica calado até passar este tempo sem ser visto
VOLTA_S = 10.0          # voltar a um número anterior do mesmo minério: só depois disto (leitura que oscila não fala)
FIRME_S = 10.0          # a segunda leitura igual tem de vir dentro deste tempo (o OCR nem sempre acerta quadros seguidos)
FOLGA_S = 3.0           # entre um nome e outro


class FalaMinerio:
    def __init__(self, falar=None):
        self._falar = falar or self.dizer
        self._vistos: dict[int, float] = {}        # número lido -> quando foi visto
        self._dito: dict[str, int] = {}            # minério -> último número falado
        self._ultimo = (0, float("-inf"))
        self._falou = float("-inf")

    def visto(self, qual: str, numero: int, agora: float | None = None) -> bool:
        """Chamado a cada leitura; qual = "id" de ocr.casar(numero). Devolve se falou."""
        agora = time.monotonic() if agora is None else agora
        firme = self._ultimo[0] == numero and agora - self._ultimo[1] <= FIRME_S
        self._ultimo = (numero, agora)
        if qual not in voz.MINERIOS:
            return False
        calado = CALADO_S if self._dito.get(qual) == numero else VOLTA_S
        if agora - self._vistos.get(numero, float("-inf")) < calado:
            self._vistos[numero] = agora
            return False
        if not firme or agora - self._falou < FOLGA_S or voz.mudo() or voz.ocupado():
            return False
        self._vistos[numero] = self._falou = agora
        self._dito[qual] = numero
        self._falar(qual)
        return True

    @staticmethod
    def dizer(qual: str) -> None:
        def montar():            # em segundo plano: a voz do Windows demora na primeira vez
            v = voz.escolhida()
            som = voz.fala(voz.MINERIOS[qual], v)
            try:
                if som:
                    voz.tocar(voz.salvar(f"minerio-{qual}-{v}", som), leve=True)
            except OSError:
                pass
        threading.Thread(target=montar, name="fala-minerio", daemon=True).start()
