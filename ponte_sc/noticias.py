"""Notícias da página inicial atualizadas pela internet.

O app já vem com uma cópia (web/dados/noticias.json). Ao abrir, ele tenta baixar a versão
mais nova de um arquivo público (URL abaixo); se conseguir, guarda em %LOCALAPPDATA%\\PonteSC
e usa a mais recente das duas. Sem internet, fica com a última que tiver.
"""
from __future__ import annotations

import json
import threading
import time
import urllib.request
from pathlib import Path

from .caminhos import pasta_dados

URL = "https://raw.githubusercontent.com/xXLordAleXx/sc-verse-guide-dados/main/noticias.json"
UA = "SCVerseGuide/2.1 (app local de fã)"
VALIDADE = 3600          # baixa de novo no máximo 1 vez por hora
EMBUTIDA = Path(__file__).resolve().parent / "web" / "dados" / "noticias.json"
_trava = threading.Lock()
_mem: dict = {"quando": 0.0, "dados": None}


def _data(d: dict | None) -> tuple:
    try:
        dia, mes, ano = (int(x) for x in str(d.get("atualizado", "")).split("/"))
        return (ano, mes, dia)
    except Exception:
        return (0, 0, 0)


def _ler(p: Path) -> dict | None:
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) and isinstance(d.get("noticias"), list) else None
    except (OSError, ValueError):
        return None


def _baixar() -> dict | None:
    req = urllib.request.Request(URL, headers={"User-Agent": UA, "Cache-Control": "no-cache"})
    with urllib.request.urlopen(req, timeout=15) as r:
        d = json.loads(r.read().decode("utf-8"))
    return d if isinstance(d, dict) and isinstance(d.get("noticias"), list) else None


def noticias() -> dict | None:
    """A versão mais nova entre: baixada agora, guardada no PC e a que veio com o app."""
    with _trava:
        if _mem["dados"] is not None and time.time() - _mem["quando"] < VALIDADE:
            return _mem["dados"]
        cache = pasta_dados() / "noticias.json"
        online = None
        try:
            online = _baixar()
            if online:
                cache.write_text(json.dumps(online, ensure_ascii=False), encoding="utf-8")
        except Exception:
            pass
        opcoes = [x for x in (online, _ler(cache), _ler(EMBUTIDA)) if x]
        melhor = max(opcoes, key=_data) if opcoes else None
        _mem.update(quando=time.time(), dados=melhor)
        return melhor
