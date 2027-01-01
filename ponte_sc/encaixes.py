"""Encaixes (ports) da nave: travados ou soltos?

A telemetria não informa. Mas, com eles soltos, o jogo deixa escrito em vermelho no meio da tela
"Ship Ports Unlocked". Então, logo depois de um comando de encaixes, o app lê o meio da tela
(uma leitura e, se não achar o aviso, mais uma) e para. Não depende do Scanner ligado.

Algumas naves não mostram o aviso. Por isso "não achei" só vale como travado quando o comando foi o de
travar ou quando este app já viu o aviso nesta mesma nave. Sem certeza, o estado fica None.
"""
from __future__ import annotations

import asyncio
import re
import sys
import threading
import time
from difflib import SequenceMatcher

from .ocr import LeitorAssinatura, jogo_em_frente, leitor

ACOES = {"v_toggle_all_portlocks", "v_lock_all_ports", "v_unlock_all_ports"}
ESPERAS = (1.2, 1.0)                                   # segundos antes de cada leitura
MEIO = {"x": 20.0, "y": 10.0, "w": 60.0, "h": 70.0}    # % da janela do jogo


def tem_aviso(texto: str) -> bool:
    """"SHIP PORTS UNLOCKED" no texto lido, aceitando uma ou outra letra trocada pelo OCR."""
    for linha in texto.upper().split("|"):
        ps = re.findall(r"[A-Z0-9]+", linha)
        # o tamanho mínimo separa UNLOCKED de LOCKED
        parece = lambda alvo, minimo: any(len(p) >= minimo and SequenceMatcher(None, p, alvo).ratio() >= 0.8 for p in ps)
        if parece("PORTS", 4) and parece("UNLOCKED", 7):
            return True
    return False


def _janela() -> dict | None:
    """Posição da janela em primeiro plano (o jogo), para ler o monitor certo."""
    if sys.platform != "win32":
        return None
    try:
        import ctypes
        from ctypes import wintypes
        u, r = ctypes.windll.user32, wintypes.RECT()
        if u.GetWindowRect(u.GetForegroundWindow(), ctypes.byref(r)) and r.right - r.left > 300:
            return {"left": r.left, "top": r.top, "width": r.right - r.left, "height": r.bottom - r.top}
    except Exception:
        pass
    return None


class Leitura(LeitorAssinatura):
    """Um print do meio do jogo, lido duas vezes: só o vermelho (o aviso) e em cinza."""

    def _caixa(self, sct) -> dict:
        mons, n = sct.monitors, leitor().monitor
        m = _janela() or (mons[n] if n < len(mons) else mons[1])
        return {"left": m["left"] + int(m["width"] * MEIO["x"] / 100), "top": m["top"] + int(m["height"] * MEIO["y"] / 100),
                "width": int(m["width"] * MEIO["w"] / 100), "height": int(m["height"] * MEIO["h"] / 100)}

    @staticmethod
    def so_vermelho(img):
        from PIL import ImageChops
        r, g, b = img.convert("RGB").split()
        return ImageChops.subtract(r, ImageChops.lighter(g, b)).convert("RGB")

    def aviso(self) -> bool:
        img = self._print()
        return any(tem_aviso(asyncio.run(self._ler(self._preparar(x)))) for x in (self.so_vermelho(img), img))


class Encaixes:
    def __init__(self, nave):
        self.nave = nave                 # função: classe da nave em uso ("" = nenhuma)
        self._valor: str | None = None   # "travado", "solto", "lendo" ou None (não sei)
        self._nave = ""
        self._mostra: set[str] = set()   # naves em que o aviso já apareceu
        self._vez = 0
        self._trava = threading.Lock()
        self._leitura: Leitura | None = None

    def estado(self) -> str | None:
        return self._valor if self._valor and self.nave() == self._nave else None

    def acionado(self, acao: str) -> None:
        """Chamado depois de um comando de encaixes aceito pelo jogo."""
        nave = self.nave()
        with self._trava:
            self._vez += 1
            vez, self._nave = self._vez, nave
            self._valor = "lendo" if nave and leitor().disponivel else None
        if self._valor:
            threading.Thread(target=self._ver, args=(vez, acao, nave), name="encaixes", daemon=True).start()

    def _ver(self, vez: int, acao: str, nave: str) -> None:
        valor = None
        try:
            self._leitura = self._leitura or Leitura()
            for espera in ESPERAS:
                time.sleep(espera)
                if vez != self._vez:     # outro comando veio depois: quem responde é a leitura dele
                    return
                if not jogo_em_frente():
                    valor = None
                    break
                if self._leitura.aviso():
                    self._mostra.add(nave)
                    valor = "solto"
                    break
                valor = "travado" if acao == "v_lock_all_ports" or nave in self._mostra else None
        except Exception:
            valor = None
        with self._trava:
            if vez == self._vez:
                self._valor = valor
