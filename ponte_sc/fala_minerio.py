"""Fala o nome do minério toda vez que o Scanner o identifica.

Regras: só o nome, já na primeira leitura, junto com o aviso na tela. Enquanto o mesmo número continua na
mira, fala uma vez só; número diferente, ou o mesmo depois de SUMIU_S sem aparecer, fala de novo.
Nunca corta um aviso de perigo.
"""
from __future__ import annotations

import threading
import time

from . import voz

SUMIU_S = 5.0           # sem ver o número por este tempo, a próxima leitura conta como outra (igual ao aviso na tela)
FOLGA_S = 2.0           # entre um nome e outro, para um não cortar o outro


class FalaMinerio:
    def __init__(self, falar=None):
        self._falar = falar or self.dizer
        self._vistos: dict[int, float] = {}        # número já falado -> quando foi visto pela última vez
        self._falou = float("-inf")

    def visto(self, qual: str, numero: int, agora: float | None = None) -> bool:
        """Chamado a cada leitura; qual = "id" de ocr.casar(numero). Devolve se falou."""
        agora = time.monotonic() if agora is None else agora
        if qual not in voz.MINERIOS:
            return False
        if agora - self._vistos.get(numero, float("-inf")) <= SUMIU_S:
            self._vistos[numero] = agora
            return False
        if agora - self._falou < FOLGA_S or voz.mudo() or voz.ocupado():
            return False                           # fica para a próxima leitura
        self._vistos[numero] = self._falou = agora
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
