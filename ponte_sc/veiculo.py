"""Qual nave ou veículo a pessoa está usando, mesmo quando a telemetria não diz.

A telemetria manda os dados do veículo (vehicle.state) enquanto se controla uma nave. Em veículo
terrestre, e no banco de passageiro, eles podem não vir. Nesses casos o nome sai, nesta ordem:
  1. do nome que veio sem a classe;
  2. do assento em que a pessoa está (actor.state.seat_name);
  3. do último aviso "You have joined channel '<veículo> : <dono>'" do Game.log que ainda não teve
     o aviso de saída. Em nave, só com a pessoa sentada. Em veículo terrestre, vale também antes de
     ela largar o volante, porque a telemetria pode não marcar que ela está sentada.
Nada aqui lê a memória do jogo: só a telemetria oficial e o arquivo de log.
"""
from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path

_DADOS = Path(__file__).parent / "web" / "dados"
# nome que o jogo mostra ("Anvil HM6 Auxilia") -> classe ("ANVL_Auxilia")
_N = json.loads((_DADOS / "nomes-jogo.json").read_text(encoding="utf-8"))
NOMES: dict[str, str] = {**_N["naves"], **_N["terrestres"]}
_TERRESTRES = {c.lower() for c in _N["terrestres"].values()}
_CLASSES = sorted(NOMES.values(), key=len, reverse=True)


def _palavras(s: str) -> frozenset[str]:
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return frozenset(re.findall(r"[a-z0-9]+", s))


_POR_PALAVRAS = [(_palavras(n), c) for n, c in NOMES.items()]
_EXATO = {p: c for p, c in _POR_PALAVRAS}


def classe_do_nome(nome: str) -> str:
    """Classe do jogo para o nome mostrado na tela; vazio se não conhecer."""
    p = _palavras(nome)
    if not p:
        return ""
    if p in _EXATO:
        return _EXATO[p]
    # edição especial ("RSI Meteor PYAM Exec"): o modelo com mais palavras dentro do nome
    l = [(len(q), c) for q, c in _POR_PALAVRAS if len(q) > 1 and q <= p]
    return max(l)[1] if l else ""


def _classe_do_assento(assento: str) -> str:
    a = (assento or "").lower()
    return next((c for c in _CLASSES if a.startswith(c.lower() + "_")), "")


def terrestre(classe: str) -> bool:
    """Veículo de rodas, esteira, moto flutuante ou traje (tudo o que não é nave)."""
    c = (classe or "").lower()
    return c in _TERRESTRES or any(c.startswith(t + "_") for t in _TERRESTRES)


def _locomocao(q: dict) -> str:
    return str(((q.get("actor") or {}).get("state") or {}).get("locomotion") or "")


def sentado(q: dict) -> bool:
    return _locomocao(q).endswith("SEATED")


def identificar(q: dict | None, canais: list | None) -> dict | None:
    """{classe, nome, fonte, terrestre} do que a pessoa está usando, ou None a pé."""
    v = _identificar(q or {}, canais)
    return v and {**v, "terrestre": terrestre(v["classe"])}


def _identificar(q: dict, canais: list | None) -> dict | None:
    vs = (q.get("vehicle") or {}).get("state") or {}
    if vs.get("class_name"):
        return {"classe": vs["class_name"], "nome": vs.get("name") or "", "fonte": "telemetria"}
    if vs.get("name"):
        return {"classe": classe_do_nome(vs["name"]), "nome": vs["name"], "fonte": "telemetria"}
    if sentado(q) and (c := _classe_do_assento(((q.get("actor") or {}).get("state") or {}).get("seat_name") or "")):
        return {"classe": c, "nome": next(n for n, k in NOMES.items() if k == c), "fonte": "assento"}
    if canais:
        u = canais[-1]
        c = classe_do_nome(u["nome"])
        if sentado(q) or (terrestre(c) and not u.get("largou") and not _locomocao(q).endswith("EVA")):
            return {"classe": c, "nome": u["nome"], "fonte": "log"}
    return None
