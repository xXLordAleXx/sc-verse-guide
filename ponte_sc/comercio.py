"""Comércio (trade): preços de compra e venda de mercadorias em cada terminal, do UEX Corp.

Baixa da API pública do UEX Corp (uexcorp.space) no máximo a cada 1 h (o próprio UEX atualiza
de hora em hora), resume só o que a aba Transporte usa para montar rotas e guarda em
%LOCALAPPDATA%\\PonteSC\\comercio.json. Sem internet, usa o último salvo.

Os preços são enviados pelos jogadores ao UEX Corp: dados da comunidade, não oficiais.
"""
from __future__ import annotations

import json
import threading
import time

from .caminhos import pasta_dados
from .lojas import _baixar

VALIDADE = 3600
_trava = threading.Lock()
_mem: dict = {"quando": 0.0, "dados": None}


def _local(t: dict) -> tuple[str, str]:
    """Nome do lugar e tipo: estação, cidade ou posto (outpost)."""
    if t.get("space_station_name"):
        return t["space_station_name"], "estacao"
    if t.get("city_name"):
        return t["city_name"], "cidade"
    if t.get("outpost_name"):
        return t["outpost_name"], "posto"
    return t.get("displayname") or t.get("name") or "", "outro"


def montar(precos: list, terminais: list, mercadorias: list) -> dict:
    """Resume as listas do UEX no formato compacto que a página usa.

    terminais: id -> [lugar, tipo do lugar, sistema, planeta, lua, órbita, facção, maior caixa,
                      sem perguntas (NQA, 0/1), tem doca de carga (0/1)]
    mercadorias: id -> [nome, ilegal (0/1)]
    precos: [id mercadoria, id terminal, compra aUEC/SCU, estoque SCU, venda aUEC/SCU,
             procura SCU, atualizado (timestamp)]
    """
    term = {}
    for t in terminais:
        if t.get("type") not in ("commodity", "commodity_raw"):
            continue
        if not t.get("is_available_live", 1) or t.get("is_player_owned"):
            continue
        lugar, tipo = _local(t)
        term[t["id"]] = [lugar, tipo, t.get("star_system_name") or "", t.get("planet_name") or "",
                         t.get("moon_name") or "", t.get("orbit_name") or "", t.get("faction_name") or "",
                         t.get("max_container_size") or 0, 1 if t.get("is_nqa") else 0,
                         1 if (t.get("has_loading_dock") or t.get("is_auto_load")) else 0]
    merc = {}
    for m in mercadorias:
        if m.get("is_available_live", 1) == 0:
            continue
        merc[m["id"]] = [m.get("name") or "", 1 if m.get("is_illegal") else 0]

    saida, usados_t, usados_m = [], set(), set()
    for p in precos:
        tid, mid = p.get("id_terminal"), p.get("id_commodity")
        if tid not in term:
            continue
        if mid not in merc:
            merc[mid] = [p.get("commodity_name") or "", 0]
        pc = round(p.get("price_buy") or 0, 2)
        pv = round(p.get("price_sell") or 0, 2)
        if pc <= 0 and pv <= 0:
            continue
        est = round(p.get("scu_buy") or p.get("scu_buy_avg") or 0)
        pro = round(p.get("scu_sell") or p.get("scu_sell_avg") or 0)
        saida.append([mid, tid, pc, est, pv, pro, p.get("date_modified") or p.get("date_added") or 0])
        usados_t.add(tid)
        usados_m.add(mid)

    return {
        "fonte": "UEX Corp (uexcorp.space)",
        "gerado": time.strftime("%Y-%m-%d %H:%M"),
        "gerado_ts": int(time.time()),
        "terminais": {str(k): v for k, v in term.items() if k in usados_t},
        "mercadorias": {str(k): v for k, v in merc.items() if k in usados_m},
        "precos": saida,
    }


def baixar_tudo() -> dict:
    return montar(_baixar("commodities_prices_all"), _baixar("terminals"), _baixar("commodities"))


def comercio() -> dict | None:
    """Preços de comércio (cache de 1 h; sem internet usa o último salvo)."""
    arq = pasta_dados() / "comercio.json"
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
            _mem["quando"] = time.time() - VALIDADE + 600  # tenta de novo em ~10 min
        return _mem["dados"]
