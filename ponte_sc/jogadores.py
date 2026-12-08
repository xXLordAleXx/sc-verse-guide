"""Jogadores: os que aparecem no Game.log e a consulta ao perfil público da RSI.

O que dá e o que não dá:
- O jogo NÃO informa quantos jogadores estão na instância nem quem está perto ou no campo
  de visão. Isso só seria possível lendo a memória ou o tráfego de rede do jogo, o que fere
  os termos de uso e o anti-cheat; o app não faz isso.
- O Game.log cita outros jogadores só em situações específicas (por exemplo, ao entrar no
  canal de tripulação da nave de alguém ou em avisos de crime contra você). Esses nomes
  entram na lista "vistos".
- A consulta lê só a página pública do cidadão e da organização em robertsspaceindustries.com,
  a mesma que qualquer pessoa vê no navegador, sem login.

Guarda a lista e as marcações (suspeito/confiável) em %LOCALAPPDATA%\\PonteSC\\jogadores.json.
"""
from __future__ import annotations

import html
import json
import re
import threading
import time
import urllib.error
import urllib.request

from .caminhos import pasta_dados

RSI = "https://robertsspaceindustries.com"
UA = "Mozilla/5.0 (SCVerseGuide/2.0; app local de fã)"
RE_HANDLE = re.compile(r"^[A-Za-z0-9_-]{2,40}$")
CACHE_S = 24 * 3600
MAX = 150

_trava = threading.Lock()
_dados: dict | None = None


def _arq():
    return pasta_dados() / "jogadores.json"


def _carregar() -> dict:
    global _dados
    if _dados is None:
        try:
            _dados = json.loads(_arq().read_text(encoding="utf-8"))
        except (OSError, ValueError):
            _dados = {}
        _dados.setdefault("vistos", {})
    return _dados


def _salvar():
    try:
        _arq().write_text(json.dumps(_dados, ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass


def handle_valido(h: str) -> bool:
    return bool(RE_HANDLE.match(h or ""))


def visto(handle: str, quando: str, motivo: str, onde: str | None = None):
    """Registra um jogador citado no Game.log (ou consultado)."""
    if not handle_valido(handle):
        return
    with _trava:
        d = _carregar()["vistos"]
        k = handle.lower()
        j = d.get(k) or {"handle": handle, "primeiro": quando, "vezes": 0, "marca": "", "nota": ""}
        if j.get("ultimo") and quando and quando <= j["ultimo"]:
            return  # mesma linha lida de novo (o app relê o Game.log ao abrir)
        j["ultimo"] = quando
        j["motivo"] = motivo
        if onde:
            j["onde"] = onde
        j["vezes"] = j.get("vezes", 0) + 1
        d[k] = j
        if len(d) > MAX:  # descarta os mais antigos sem marcação
            for kk, _ in sorted(((kk, v.get("ultimo") or "") for kk, v in d.items() if not v.get("marca")), key=lambda x: x[1])[: len(d) - MAX]:
                d.pop(kk, None)
        _salvar()


def marcar(handle: str, marca: str | None = None, nota: str | None = None) -> dict:
    with _trava:
        d = _carregar()["vistos"]
        k = handle.lower()
        j = d.get(k) or {"handle": handle, "primeiro": None, "ultimo": None, "vezes": 0, "motivo": "adicionado por você"}
        if marca is not None:
            j["marca"] = marca if marca in ("suspeito", "confiavel") else ""
        if nota is not None:
            j["nota"] = str(nota)[:200]
        d[k] = j
        _salvar()
        return j


def remover(handle: str):
    with _trava:
        _carregar()["vistos"].pop(handle.lower(), None)
        _salvar()


def lista() -> list:
    with _trava:
        v = list(_carregar()["vistos"].values())
        perfis = _carregar().get("perfis", {})
    for j in v:
        p = perfis.get(j["handle"].lower())
        if p and p.get("dados"):
            pd = p["dados"]
            j["org"] = (pd.get("org") or {}).get("sid")
            j["avatar"] = pd.get("avatar")
    return sorted(v, key=lambda j: j.get("ultimo") or "", reverse=True)


# ----------------------------------------------------------------- página pública da RSI
def _baixar(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "en"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read().decode("utf-8", "replace")


def _txt(s: str | None) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", s or ""))).strip()


def _campo(bloco: str, rotulo: str) -> str:
    m = re.search(r'<span class="label">\s*' + re.escape(rotulo) + r'\s*</span>\s*<strong class="value[^"]*">(.*?)</strong>', bloco, re.S)
    return _txt(m.group(1)) if m else ""


def ler_cidadao(pagina: str) -> dict:
    p: dict = {}
    m = re.search(r'<div class="profile left-col">(.*?)<div class="main-org', pagina, re.S)
    perfil = m.group(1) if m else pagina
    if (a := re.search(r'<div class="thumb">\s*<img src="([^"]+)"', perfil)):
        p["avatar"] = a.group(1) if a.group(1).startswith("http") else RSI + a.group(1)
    if (n := re.search(r'<p class="entry">\s*<strong class="value">(.*?)</strong>', perfil, re.S)):
        p["nome"] = _txt(n.group(1))
    p["handle"] = _campo(perfil, "Handle name")
    if (b := re.search(r'<span class="icon">.*?</span>\s*<span class="value">(.*?)</span>', perfil, re.S)):
        p["selo"] = _txt(b.group(1))
    if (r := re.search(r'<p class="entry citizen-record">.*?<strong class="value">(.*?)</strong>', pagina, re.S)):
        p["registro"] = _txt(r.group(1))
    for rot, chave in (("Enlisted", "alistado"), ("Location", "local"), ("Fluency", "idiomas")):
        v = _campo(pagina, rot).replace(" ,", ",")
        if v:
            p[chave] = v
    mo = re.search(r'<div class="main-org right-col visibility-(\w)">(.*?)<span class="deco-separator', pagina, re.S)
    if mo:
        if mo.group(1) != "V":
            p["org"] = {"oculta": True}
        else:
            b = mo.group(2)
            org = {"sid": ""}
            if (s := re.search(r'/orgs/([A-Za-z0-9_-]+)', b)):
                org["sid"] = s.group(1)
            if (nm := re.search(r'<a [^>]*class="value[^"]*"[^>]*>(.*?)</a>', b, re.S)):
                org["nome"] = _txt(nm.group(1))
            org["rank"] = _campo(b, "Organization rank")
            if (lg := re.search(r'<img src="([^"]+)"', b)):
                org["logo"] = lg.group(1) if lg.group(1).startswith("http") else RSI + lg.group(1)
            p["org"] = org
    return p


def ler_org(pagina: str) -> dict:
    o: dict = {}
    if (h := re.search(r"<h1>(.*?)/\s*<span class=\"symbol\">(.*?)</span>", pagina, re.S)):
        o["nome"], o["sid"] = _txt(h.group(1)), _txt(h.group(2))
    if (c := re.search(r'<span class="count">\s*(\d+)', pagina)):
        o["membros"] = int(c.group(1))
    o["tipo"] = _txt((re.search(r'<li class="model">(.*?)</li>', pagina, re.S) or [None, ""])[1])
    o["compromisso"] = _txt((re.search(r'<li class="commitment">(.*?)</li>', pagina, re.S) or [None, ""])[1])
    o["foco"] = [_txt(x) for x in re.findall(r'<li class="(?:primary|secondary) tooltip-wrap">.*?<div class="content">(.*?)</div>', pagina, re.S)]
    return o


def em_cache(handle: str) -> dict | None:
    """Resultado já guardado (achado ou não), sem idade limite e sem ir à RSI."""
    with _trava:
        return _carregar().setdefault("perfis", {}).get((handle or "").lower())


def chave_ocr(k: str):
    """Nome lido na tela (forma canônica) já resolvido antes: handle achado, "" = não existe, None = nunca consultado."""
    with _trava:
        return _carregar().setdefault("ocr", {}).get(k)


def guardar_chave_ocr(k: str, handle: str):
    with _trava:
        o = _carregar().setdefault("ocr", {})
        o[k] = handle
        if len(o) > 5000:
            for kk in list(o)[:500]:
                o.pop(kk, None)
        _salvar()


def _org_cache(sid: str) -> dict | None:
    with _trava:
        o = _carregar().setdefault("orgs", {}).get(sid.upper())
    return o if o and time.time() - o.get("t", 0) < 7 * 86400 else None


def perfil(handle: str, forcar: bool = False, nunca_repetir: bool = False) -> dict:
    """Perfil público (cache de 24 h; com nunca_repetir, o que já foi consultado nunca é consultado de novo).
    Devolve {"ok": bool, "dados"|"erro", "quando"}."""
    if not handle_valido(handle):
        return {"ok": False, "erro": "nome inválido"}
    k = handle.lower()
    with _trava:
        cache = _carregar().setdefault("perfis", {}).get(k)
    if cache and not forcar and (nunca_repetir or time.time() - cache.get("t", 0) < CACHE_S):
        return cache
    try:
        p = ler_cidadao(_baixar(f"{RSI}/citizens/{handle}"))
        if not p.get("handle"):
            raise ValueError("página sem perfil")
        org = p.get("org") or {}
        if org.get("sid"):
            oc = None if forcar else _org_cache(org["sid"])   # mesma org de vários jogadores: 1 consulta por semana
            try:
                if oc is None:
                    oc = {k2: v for k2, v in ler_org(_baixar(f"{RSI}/orgs/{org['sid']}")).items() if v}
                    oc["t"] = time.time()
                    with _trava:
                        _carregar().setdefault("orgs", {})[org["sid"].upper()] = oc
                org.update({k2: v for k2, v in oc.items() if k2 != "t"})
            except Exception:
                pass
        r = {"ok": True, "dados": p, "t": time.time(), "quando": time.strftime("%Y-%m-%d %H:%M")}
    except urllib.error.HTTPError as e:
        r = {"ok": False, "erro": "jogador não encontrado na RSI" if e.code == 404 else f"RSI respondeu {e.code}", "t": time.time()}
    except Exception as e:
        return {"ok": False, "erro": f"sem acesso à RSI agora ({type(e).__name__})"}
    with _trava:
        _carregar()["perfis"][k] = r
        perfis = _dados["perfis"]
        if len(perfis) > 3000:
            for kk in sorted(perfis, key=lambda x: perfis[x].get("t", 0))[:300]:
                perfis.pop(kk, None)
        _salvar()
    return r
