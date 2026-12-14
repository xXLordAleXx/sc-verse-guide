"""Pedidos de refino que o jogador anota no Ao vivo, para não esquecer onde deixou o minério.

O jogo não grava no Game.log quando a ordem é criada (nem minério, quantidade ou tempo), só
quando termina:  Added notification "A Refinery Work Order has been Completed at <estação>: "
(ou "2 Refinery Work Orders have been Completed at ...", ou em português "... ordens de serviço
da refinaria foram concluídas em ..."). Então o jogador anota a estação, o que deixou lá e,
se quiser, o tempo do terminal; o app faz a contagem e o aviso do jogo marca como pronto.

Guarda em %LOCALAPPDATA%\\PonteSC\\refino.json.
"""
from __future__ import annotations

import json
import re
import threading
import time
import unicodedata

from .caminhos import pasta_dados

MAX = 200
_trava = threading.Lock()
_dados: dict | None = None

RE_PRONTO = [
    re.compile(r"^(?:an?|(\d+))\s+refinery work orders?\s+(?:has|have)\s+been completed at\s+(.+)$", re.I),
    re.compile(r"^(?:uma|(\d+))\s+orde(?:m|ns)\s+de\s+servi[çc]o\s+da\s+refinaria\s+(?:foi|foram)\s+conclu[íi]das?\s+em\s+(.+)$", re.I),
]


def _arq():
    return pasta_dados() / "refino.json"


def _carregar() -> dict:
    global _dados
    if _dados is None:
        try:
            _dados = json.loads(_arq().read_text(encoding="utf-8"))
            if not isinstance(_dados, dict):
                raise ValueError
        except (OSError, ValueError):
            _dados = {}
        _dados.setdefault("pedidos", [])
        _dados.setdefault("avisos", [])   # avisos do log já usados (para não contar duas vezes)
    return _dados


def _salvar() -> None:
    d = _dados
    d["pedidos"] = d["pedidos"][-MAX:]
    d["avisos"] = d["avisos"][-100:]
    tmp = _arq().with_suffix(".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    tmp.replace(_arq())


def _norm(t: str) -> str:
    t = unicodedata.normalize("NFKD", str(t or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


def _mesma_estacao(a: str, b: str) -> bool:
    a, b = _norm(a), _norm(b)
    if not a or not b:
        return False
    if a in b or b in a:
        return True
    ca, cb = re.match(r"[a-z]{3} l\d", a), re.match(r"[a-z]{3} l\d", b)   # "mic l1 ..." = "mic l1 ..."
    return bool(ca and cb and ca.group(0) == cb.group(0))


def lista() -> dict:
    with _trava:
        return {"pedidos": list(_carregar()["pedidos"]), "agora": time.time()}


def _txt(v, n=80) -> str:
    return str(v or "").strip()[:n]


def alterar(c: dict) -> dict:
    """c = {"novo": {...}} | {"editar": id, ...campos} | {"coletado": id} | {"remover": id} | {"limpar_coletados": true}"""
    with _trava:
        d = _carregar()
        p = d["pedidos"]
        if isinstance(c.get("novo"), dict):
            n = c["novo"]
            if not _txt(n.get("estacao")):
                raise ValueError("escolha a estação")
            criado = float(n.get("criado") or time.time())
            dur = n.get("duracao_min")
            novo_id = max([int(time.time() * 1000)] + [x["id"] + 1 for x in p])
            p.append({"id": novo_id, "estacao": _txt(n.get("estacao")),
                      "minerio": _txt(n.get("minerio"), 120), "criado": criado,
                      "duracao_min": max(0, int(dur)) if dur not in (None, "") else None,
                      "pronto_jogo": None, "coletado": None})
        elif c.get("editar"):
            for x in p:
                if x["id"] == int(c["editar"]):
                    if "estacao" in c and _txt(c["estacao"]):
                        x["estacao"] = _txt(c["estacao"])
                    if "minerio" in c:
                        x["minerio"] = _txt(c["minerio"], 120)
                    if "criado" in c and c["criado"]:
                        x["criado"] = float(c["criado"])
                    if "duracao_min" in c:
                        dur = c["duracao_min"]
                        x["duracao_min"] = max(0, int(dur)) if dur not in (None, "") else None
        elif c.get("coletado"):
            for x in p:
                if x["id"] == int(c["coletado"]):
                    x["coletado"] = None if x.get("coletado") else time.time()
        elif c.get("remover"):
            d["pedidos"] = [x for x in p if x["id"] != int(c["remover"])]
        elif c.get("limpar_coletados"):
            d["pedidos"] = [x for x in p if not x.get("coletado")]
        try:
            _salvar()
        except OSError:
            pass
    return lista()


def aviso_do_log(texto: str, ts: float) -> bool:
    """Chamado pelo leitor do Game.log a cada notificação do HUD. Marca como prontos os pedidos
    mais antigos daquela estação (feitos antes do aviso). Devolve True se o texto era de refino."""
    texto = (texto or "").strip().rstrip(":").strip()
    for r in RE_PRONTO:
        if (m := r.match(texto)):
            break
    else:
        return False
    qtd, estacao = int(m.group(1) or 1), m.group(2).strip()
    chave = f"{round(ts)}|{_norm(texto)}"
    with _trava:
        d = _carregar()
        if chave in d["avisos"]:
            return True
        d["avisos"].append(chave)
        abertos = sorted((x for x in d["pedidos"] if not x.get("pronto_jogo") and not x.get("coletado")
                          and x.get("criado", 0) <= ts and _mesma_estacao(x.get("estacao"), estacao)),
                         key=lambda x: x.get("criado", 0) + (x.get("duracao_min") or 0) * 60)
        for x in abertos[:qtd]:
            x["pronto_jogo"] = ts
        try:
            _salvar()
        except OSError:
            pass
    return True
