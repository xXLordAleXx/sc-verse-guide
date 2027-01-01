"""Aviso na tela do jogo: mostra o minério lido pelo Scanner ao lado da mira por alguns segundos.

Janela transparente do Windows, sempre por cima, que não recebe clique nem foco (o jogo continua
com o mouse e o teclado). Só aparece com o jogo em "Janela sem bordas" ou "Janela"; em
tela cheia exclusiva o Windows não deixa nada aparecer por cima.
Não lê nem mexe no jogo: é só uma janela do próprio app.
"""
from __future__ import annotations

import queue
import sys
import threading
import time

CHAVE_COR = "#010101"     # cor que vira "transparente" (fundo da janela)
COR = "#5fe3ff"           # ciano holográfico do app
COR_2 = "#cfefff"


class Sobreposicao:
    def __init__(self):
        self._fila: queue.Queue = queue.Queue()
        self._thread: threading.Thread | None = None
        self.erro = ""
        self.disponivel = sys.platform == "win32"

    def mostrar(self, titulo: str, detalhe: str = "", segundos: float = 4.0, monitor: int = 1,
                manter: bool = False) -> None:
        """manter=True: o mesmo aviso continua valendo (renova o tempo, sem passar por cima de outro aviso)."""
        if not self.disponivel:
            return
        if not (self._thread and self._thread.is_alive()):
            self._thread = threading.Thread(target=self._rodar, name="sobreposicao", daemon=True)
            self._thread.start()
        self._fila.put((titulo, detalhe, float(segundos), int(monitor), manter))

    @staticmethod
    def _decidir(st: dict, titulo: str, manter: bool, agora: float) -> str:
        """"desenhar", "renovar" (já está na tela) ou "ignorar" (outro aviso ainda está na tela)."""
        if not manter or st["alpha"] <= 0:
            return "desenhar"
        if st["titulo"] == titulo:
            return "renovar"
        return "ignorar" if agora <= st["ate"] else "desenhar"

    # ------------------------------------------------------------ janela (thread própria do Tk)
    @staticmethod
    def _monitor(n: int) -> dict:
        try:
            from .ocr import janela_em_frente, jogo_em_frente
            j = jogo_em_frente() and janela_em_frente()      # com o jogo na frente, o aviso vai para a tela dele
            if j:
                return j
            import mss
            with mss.mss() as s:
                m = s.monitors
                return dict(m[n] if 0 < n < len(m) else m[1])
        except Exception:
            return {}

    def _rodar(self) -> None:
        try:
            import ctypes
            try:
                ctypes.windll.shcore.SetProcessDpiAwareness(2)   # pixels reais (igual ao mss)
            except Exception:
                pass
            import tkinter as tk
            root = tk.Tk()
            root.withdraw()
            root.overrideredirect(True)
            root.configure(bg=CHAVE_COR)
            root.attributes("-topmost", True)
            root.attributes("-transparentcolor", CHAVE_COR)
            root.attributes("-alpha", 0.0)
            cv = tk.Canvas(root, bg=CHAVE_COR, highlightthickness=0, bd=0)
            cv.pack(fill="both", expand=True)
            root.update_idletasks()
            # não recebe clique nem foco, e não aparece na barra de tarefas
            u = ctypes.windll.user32
            hwnd = u.GetParent(root.winfo_id()) or root.winfo_id()
            GWL_EXSTYLE = -20
            ex = u.GetWindowLongW(hwnd, GWL_EXSTYLE)
            u.SetWindowLongW(hwnd, GWL_EXSTYLE, ex | 0x80000 | 0x20 | 0x08000000 | 0x80)  # LAYERED|TRANSPARENT|NOACTIVATE|TOOLWINDOW
            root.deiconify()
            st = {"ate": 0.0, "alpha": 0.0, "titulo": ""}

            def desenhar(titulo, detalhe, mon):
                m = self._monitor(mon) or {"left": 0, "top": 0, "width": root.winfo_screenwidth(),
                                           "height": root.winfo_screenheight()}
                px = max(16, int(m["height"] / 52))          # ~28 px em 1440p: discreto
                w, h = int(px * 22), int(px * 3.2)
                cx, cy = m["left"] + m["width"] // 2, m["top"] + m["height"] // 2
                x, y = cx + int(m["width"] * 0.025), cy - int(px * 1.1)   # logo à direita da mira
                root.geometry(f"{w}x{h}+{x}+{y}")
                cv.delete("all")
                f1, f2 = ("Segoe UI Semibold", -px), ("Segoe UI", -int(px * 0.62))
                for texto, fonte, cor, ty in ((titulo, f1, COR, 0), (detalhe, f2, COR_2, int(px * 1.45))):
                    if not texto:
                        continue
                    for dx, dy in ((-2, 0), (2, 0), (0, -2), (0, 2), (2, 2)):   # contorno escuro: lê sobre qualquer fundo
                        cv.create_text(4 + dx, 2 + ty + dy, text=texto, font=fonte, fill="#000000", anchor="nw")
                    cv.create_text(4, 2 + ty, text=texto, font=fonte, fill=cor, anchor="nw")
                root.attributes("-topmost", True)

            def tique():
                try:
                    while True:
                        titulo, detalhe, seg, mon, manter = self._fila.get_nowait()
                        faz = self._decidir(st, titulo, manter, time.time())
                        if faz == "ignorar":
                            continue
                        if faz == "desenhar":
                            desenhar(titulo, detalhe, mon)
                            st["titulo"] = titulo
                        st["ate"] = time.time() + seg
                        st["alpha"] = 0.95
                        root.attributes("-alpha", st["alpha"])
                except queue.Empty:
                    pass
                if st["alpha"] > 0 and time.time() > st["ate"]:      # apaga devagar (~0,6 s)
                    st["alpha"] = max(0.0, st["alpha"] - 0.08)
                    root.attributes("-alpha", st["alpha"])
                    if st["alpha"] == 0:
                        cv.delete("all")
                root.after(50, tique)

            root.after(50, tique)
            root.mainloop()
        except Exception as e:
            self.erro = f"{type(e).__name__}: {e}"[:300]


_SOB: Sobreposicao | None = None


def sobreposicao() -> Sobreposicao:
    global _SOB
    if _SOB is None:
        _SOB = Sobreposicao()
    return _SOB
