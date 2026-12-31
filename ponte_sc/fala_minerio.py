"""Fala o nome do minério que o Scanner identificou, sem ficar repetindo.

Regras: só o nome; precisa de duas leituras seguidas iguais (uma leitura errada não fala); o mesmo minério
só volta a ser falado depois de CALADO_S sem ser visto; e nunca corta um aviso de perigo.
"""
from __future__ import annotations

import threading
import time

from . import voz

CALADO_S = 120.0        # o mesmo nome fica calado até passar este tempo sem ver o minério
FIRME_S = 4.0           # a segunda leitura igual tem de vir dentro deste tempo
FOLGA_S = 3.0           # entre um nome e outro


class FalaMinerio:
    def __init__(self, falar=None):
        self._falar = falar or self.dizer
        self._vistos: dict[str, float] = {}
        self._ultimo = ("", float("-inf"))
        self._falou = float("-inf")

    def visto(self, qual: str, agora: float | None = None) -> bool:
        """Chamado a cada leitura; qual = "id" de ocr.casar. Devolve se falou."""
        agora = time.monotonic() if agora is None else agora
        firme = self._ultimo[0] == qual and agora - self._ultimo[1] <= FIRME_S
        self._ultimo = (qual, agora)
        if qual not in voz.MINERIOS:
            return False
        if agora - self._vistos.get(qual, float("-inf")) < CALADO_S:
            self._vistos[qual] = agora
            return False
        if not firme or agora - self._falou < FOLGA_S or voz.mudo() or voz.ocupado():
            return False
        self._vistos[qual] = self._falou = agora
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
