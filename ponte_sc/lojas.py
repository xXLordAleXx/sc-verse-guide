"""Onde comprar e alugar: lojas e preços em aUEC, a partir dos dados públicos do UEX Corp.

Baixa as listas da API do UEX Corp (uexcorp.space) no máximo a cada 12 h, resume só o que o
app usa e guarda em %LOCALAPPDATA%\\PonteSC\\lojas.json. Sem internet, usa o último salvo e,
se nunca baixou, a cópia que vem junto com o app (web/dados/lojas.json).

Os preços são enviados pelos jogadores ao UEX Corp: dados da comunidade, não oficiais.
"""
from __future__ import annotations

import gzip
import json
import threading
import time
import urllib.request

from .caminhos import pasta_dados

API = "https://api.uexcorp.space/2.0/"
UA = "SCVerseGuide/2.0 (app local de fã)"
# categorias de item do UEX que o app mostra (mineração, salvage e combate)
CATEGORIAS = {
    28: "Gadget de mineração",
    29: "Laser de mineração",
    30: "Módulo de mineração",
    31: "Módulo de salvage",
    110: "Raio trator",
    32: "Arma de nave",
    34: "Míssil ou torpedo",
    23: "Gerador de escudo",
    21: "Usina de energia",
    19: "Resfriador",
    22: "Motor quântico",
    83: "Radar",
}
VALIDADE = 12 * 3600
_trava = threading.Lock()
_mem: dict = {"quando": 0.0, "dados": None}


def _baixar(caminho: str):
    req = urllib.request.Request(API + caminho, headers={"User-Agent": UA, "Accept-Encoding": "gzip"})
    with urllib.request.urlopen(req, timeout=60) as r:
        corpo = r.read()
        if r.headers.get("Content-Encoding") == "gzip":
            corpo = gzip.decompress(corpo)
    j = json.loads(corpo)
    if j.get("status") != "ok":
        raise RuntimeError(f"UEX {caminho}: {j.get('status')}")
    return j["data"]


def montar(itens: list, compra: list, aluguel: list, terminais: list, veiculos: list) -> dict:
    """Resume as listas do UEX no formato compacto que a página usa."""
    term = {}
    for t in terminais:
        if not t.get("is_available_live", 1) or t.get("is_player_owned"):
            continue
        local = t.get("city_name") or t.get("space_station_name") or t.get("outpost_name") or t.get("displayname") or ""
        loja = (t.get("name") or "").split(" - ")[0].strip() or t.get("fullname") or ""
        term[t["id"]] = [loja, local, t.get("star_system_name") or "", t.get("planet_name") or "", t.get("moon_name") or ""]

    usados: set = set()
    saida_itens: dict = {}
    for x in itens:
        tid, preco = x.get("id_terminal"), x.get("price_buy") or 0
        if tid not in term or preco <= 0:
            continue
        nome = x.get("item_name") or ""
        it = saida_itens.setdefault(nome, {"cat": CATEGORIAS.get(x.get("id_category"), ""), "p": [], "d": 0})
        it["p"].append([round(preco), tid])
        it["d"] = max(it["d"], x.get("date_modified") or 0)
        usados.add(tid)

    naves: dict = {}
    for lista, chave, campo in ((compra, "c", "price_buy"), (aluguel, "a", "price_rent")):
        for x in lista:
            tid, preco = x.get("id_terminal"), x.get(campo) or 0
            if tid not in term or preco <= 0:
                continue
            n = naves.setdefault(x.get("vehicle_name") or "", {})
            n.setdefault(chave, []).append([round(preco), tid])
            n["d"] = max(n.get("d", 0), x.get("date_modified") or 0)
            usados.add(tid)
    for v in veiculos:
        if v.get("url_store") and not v.get("is_concept"):
            naves.setdefault(v["name"], {})["loja"] = v["url_store"]
            naves[v["name"]]["f"] = v.get("company_name") or ""

    for d in list(saida_itens.values()) + list(naves.values()):
        for k in ("p", "c", "a"):
            if k in d:
                d[k].sort()
        if d.get("d"):
            d["d"] = time.strftime("%Y-%m-%d", time.localtime(d["d"]))

    return {
        "fonte": "UEX Corp (uexcorp.space)",
        "gerado": time.strftime("%Y-%m-%d %H:%M"),
        "terminais": {str(k): v for k, v in term.items() if k in usados},
        "itens": saida_itens,
        "naves": naves,
    }


def baixar_tudo() -> dict:
    itens = []
    for c in CATEGORIAS:
        itens += _baixar(f"items_prices?id_category={c}")
    return montar(itens, _baixar("vehicles_purchases_prices_all"), _baixar("vehicles_rentals_prices_all"),
                  _baixar("terminals"), _baixar("vehicles"))


def lojas() -> dict | None:
    """Catálogo de lojas (cache de 12 h; sem internet usa o último salvo)."""
    arq = pasta_dados() / "lojas.json"
    with _trava:
        if _mem["dados"] and time.time() - _mem["quando"] < VALIDADE:
            return _mem["dados"]
        try:
            if arq.is_file() and time.time() - arq.stat().st_mtime < VALIDADE:
                dados = json.loads(arq.read_text(encoding="utf-8"))
            else:
                dados = baixar_tudo()
                arq.write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")
            _mem.update(quando=time.time(), dados=dados)
        except Exception:  # sem internet ou UEX fora do ar: usa o último salvo
            if not _mem["dados"] and arq.is_file():
                try:
                    _mem["dados"] = json.loads(arq.read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    pass
            _mem["quando"] = time.time() - VALIDADE + 3600  # tenta de novo em ~1 h
        return _mem["dados"]
