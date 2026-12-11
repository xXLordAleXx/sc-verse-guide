"""Histórico dos minérios lidos pelo Scanner, com o lugar onde foram vistos (do Game.log).

Guarda em %LOCALAPPDATA%\\PonteSC\\minerios.json. A mesma rocha lida várias vezes seguidas
conta uma vez só (mesmo número no mesmo lugar em menos de 3 minutos).
As médias por região são calculadas na tela (ao-vivo.html).
"""
from __future__ import annotations

import json
import threading
import time

from .caminhos import pasta_dados

MAX = 3000
REPETIDA_S = 180
_trava = threading.Lock()
_dados: list | None = None


def _arq():
    return pasta_dados() / "minerios.json"


def _carregar() -> list:
    global _dados
    if _dados is None:
        try:
            _dados = json.loads(_arq().read_text(encoding="utf-8"))
            if not isinstance(_dados, list):
                _dados = []
        except (OSError, ValueError):
            _dados = []
    return _dados


def _salvar() -> None:
    tmp = _arq().with_suffix(".tmp")
    tmp.write_text(json.dumps(_dados[-MAX:], ensure_ascii=False), encoding="utf-8")
    tmp.replace(_arq())


def registrar(v: int, casos: list[dict], onde: str | None) -> None:
    """casos = ocr.casar(v): [{"tipo", "nome", "qtd"}], o primeiro é o mais provável."""
    if not casos:
        return
    agora = time.time()
    with _trava:
        d = _carregar()
        for x in reversed(d[-30:]):
            if agora - x.get("t", 0) > REPETIDA_S:
                break
            if x.get("v") == v and x.get("onde") == onde:
                return
        c = casos[0]
        d.append({"t": round(agora), "quando": time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime(agora)),
                  "v": v, "tipo": c["tipo"], "nome": c["nome"], "qtd": c["qtd"], "onde": onde,
                  "outros": [f'{o["nome"]} ×{o["qtd"]}' for o in casos[1:3]]})
        del d[:-MAX]
        try:
            _salvar()
        except OSError:
            pass


def lista() -> list:
    with _trava:
        return list(_carregar())


def remover(t: int | None = None, tudo: bool = False) -> None:
    global _dados
    with _trava:
        d = _carregar()
        _dados = [] if tudo else [x for x in d if x.get("t") != t]
        try:
            _salvar()
        except OSError:
            pass
