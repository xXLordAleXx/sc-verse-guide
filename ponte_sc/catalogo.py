"""Catálogo de missões do patch LIVE, montado a partir dos dados públicos do SCMDB (scmdb.net).

Baixa uma vez por versão do jogo, resume (só o que a aba Missões usa) e guarda em
%LOCALAPPDATA%\\PonteSC\\missoes-<versão>.json. Se a internet falhar, usa o último salvo.
"""
from __future__ import annotations

import gzip
import json
import re
import threading
import time
import urllib.request

from .caminhos import pasta_dados

BASE = "https://scmdb.net/data/"
UA = "SCVerseGuide/2.0 (app local de fã)"
_trava = threading.Lock()
_mem: dict = {"quando": 0.0, "dados": None}


def _baixar(nome: str) -> bytes:
    req = urllib.request.Request(BASE + nome, headers={"User-Agent": UA, "Accept-Encoding": "gzip"})
    with urllib.request.urlopen(req, timeout=120) as r:
        corpo = r.read()
        if r.headers.get("Content-Encoding") == "gzip":
            corpo = gzip.decompress(corpo)
    return corpo


def _limpa(s) -> str:
    s = str(s or "")
    s = re.sub(r"<[^>]+>", "", s).replace("\\n", "\n")
    s = re.sub(r"~mission\([^)]*\)", "…", s)
    s = re.sub(r"\[[A-Za-z_ ]+\]", "…", s)
    return re.sub(r"[ \t]+", " ", s).strip()


def resumir(merged: dict, versao: str) -> dict:
    grupos: dict = {}
    for c in merged.get("contracts", []):
        if c.get("hideInMobiGlas"):
            continue
        titulo = _limpa(c.get("title"))
        if not titulo:
            continue
        chave = (titulo, c.get("missionType") or "")
        g = grupos.get(chave)
        if g is None:
            g = grupos[chave] = {"t": titulo, "tipo": c.get("missionType") or "Outras", "cont": [], "il": False,
                                 "rmin": 0, "rmax": 0, "sis": [], "rep": "", "comp": False, "max": 0,
                                 "tempo": c.get("timeToComplete") or 0, "cat": c.get("category") or "",
                                 "dn": [], "d": _limpa(c.get("description"))[:700], "n": 0, "uma": bool(c.get("onceOnly")),
                                 "buy": c.get("buyIn") or 0}
        g["n"] += 1
        if c.get("contractorName") and c["contractorName"] not in g["cont"]:
            g["cont"].append(c["contractorName"])
        g["il"] = g["il"] or bool(c.get("illegal"))
        g["comp"] = g["comp"] or bool(c.get("canBeShared"))
        g["max"] = max(g["max"], c.get("maxPlayersPerInstance") or 0)
        r = c.get("rewardUEC") or 0
        if r:
            g["rmin"] = r if not g["rmin"] else min(g["rmin"], r)
            g["rmax"] = max(g["rmax"], r)
        for s in c.get("systems") or c.get("availableSystems") or []:
            if s not in g["sis"]:
                g["sis"].append(s)
        ms = c.get("minStanding") or {}
        if ms.get("name") and not g["rep"]:
            g["rep"] = ms["name"]
        dn = c.get("debugName") or ""
        if dn and len(g["dn"]) < 4 and dn not in g["dn"]:
            g["dn"].append(dn)
    lista = sorted(grupos.values(), key=lambda g: (g["tipo"], g["t"]))
    return {"versao": versao, "gerado": time.strftime("%Y-%m-%d %H:%M"), "fonte": "SCMDB (scmdb.net)", "missoes": lista}


def _ultima_live() -> tuple[str, str]:
    versoes = json.loads(_baixar("versions.json"))
    for v in versoes:
        if "-live" in v.get("version", ""):
            return v["version"], v["file"]
    raise RuntimeError("nenhuma versão LIVE no SCMDB")


def _cache_local():
    arqs = sorted(pasta_dados().glob("missoes-*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    for a in arqs:
        try:
            return json.loads(a.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
    return None


def catalogo() -> dict | None:
    """Catálogo atual. Confere versão nova no máximo a cada 6 h."""
    with _trava:
        if _mem["dados"] and time.time() - _mem["quando"] < 6 * 3600:
            return _mem["dados"]
        try:
            versao, arquivo = _ultima_live()
            if not re.fullmatch(r"[\w.\-]+\.json", arquivo):
                raise RuntimeError("nome de arquivo inesperado")
            destino = pasta_dados() / f"missoes-{versao}.json"
            if destino.is_file():
                dados = json.loads(destino.read_text(encoding="utf-8"))
            else:
                dados = resumir(json.loads(_baixar(arquivo)), versao)
                destino.write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")
            _mem.update(quando=time.time(), dados=dados)
        except Exception:  # sem internet ou SCMDB fora: usa o último salvo
            if not _mem["dados"]:
                _mem["dados"] = _cache_local()
            _mem["quando"] = time.time() - 5 * 3600  # tenta de novo em ~1 h
        return _mem["dados"]
