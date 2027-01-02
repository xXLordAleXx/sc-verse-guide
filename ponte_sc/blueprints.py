"""Blueprints (crafting) do patch LIVE e quais o jogador já tem.

Catálogo: montado a partir dos dados públicos do SCMDB (scmdb.net): a receita de cada
blueprint (crafting_blueprints-<versão>.json) e as missões que dão cada uma (blueprintPools
e blueprintRewards do merged-<versão>.json). Listas de prêmio que nenhuma missão usa (evento
XenoThreat, chefes etc.) entram como "outras origens"; as receitas sem origem conhecida também
entram, marcadas, para a busca achar. Baixa uma vez por versão e guarda em
%LOCALAPPDATA%\\PonteSC\\blueprints-v2-<versão>.json. Sem internet, a página usa a cópia
que vem com o app (web/dados/blueprints.json).

Quais o jogador tem: o jogo não guarda essa lista num arquivo local, mas escreve no
Game.log um aviso do HUD a cada blueprint ganha:
    <SHUDEvent_OnNotification> Added notification "Received Blueprint: <nome>: " [..] to queue.
O leitor do Game.log (gamelog.py) chama registrar() ao ver esse aviso, e varrer_logs() lê
uma vez cada log antigo da pasta logbackups do jogo. As 8 blueprints iniciais (todo jogador
tem) entram como "inicial". O jogador também pode marcar/desmarcar à mão no app.
Tudo fica em %LOCALAPPDATA%\\PonteSC\\blueprints-meus.json.
"""
from __future__ import annotations

import json
import re
import threading
import time
from pathlib import Path

from .caminhos import pasta_dados
from .catalogo import _baixar, _limpa

_trava = threading.Lock()
_mem: dict = {"quando": 0.0, "dados": None}

# o texto do aviso muda com o idioma do jogo / tradução instalada
RE_BP = re.compile(r"^\s*(?:Received Blueprint|Blueprint Received|Blueprint recebid[oa]|Planta recebida|"
                   r"Projeto recebido|Plano recibido|Bauplan erhalten|Plan reçu|Progetto ricevuto)\s*:\s*(.+?)\s*:?\s*$", re.I)
# o nome pode ter aspas (Yubarev "Mirage" Pistol): o aviso só acaba em '" [número]'
RE_LINHA_BP = re.compile(r'<SHUDEvent_OnNotification>.*?Added notification "(.*?)" \[\d+\]')
RE_LINHA_ABRE = re.compile(r'<SHUDEvent_OnNotification>.*?Added notification "(.*)$')   # continua na linha seguinte
RE_LINHA_FECHA = re.compile(r'^(?:<[^>]+Z>\s*)?(.*?)" \[\d+\]')
RE_MARCA = re.compile(r"<(\w+)>(.*?)</\1>")     # enfeite de tradução: Demeco LMG <EM4>BP</EM4>
# componente de nave vem com classe/tamanho/grau antes do nome: "Civ/2/D SparkJet"
RE_CLASSE = re.compile(r"^[A-Za-z]{2,12}/\d{1,2}/[A-Z]\s+(?=\S)")
VERSAO_LEITURA = 2      # subir quando a leitura melhorar: os logs antigos são lidos de novo
RE_TS = re.compile(r"^<(\d{4}-\d\d-\d\dT[\d:.]+Z)>")

INICIAIS = ["P4-AR Rifle", "P4-AR Magazine (40 cap)", "S-38 Pistol", "S-38 Magazine (20 cap)",
            "Field Recon Suit Arms", "Field Recon Suit Core", "Field Recon Suit Helmet", "Field Recon Suit Legs"]


def chave(nome: str) -> str:
    """Nome normalizado para comparar o que o log escreve com o catálogo."""
    s = str(nome or "").lower().replace("“", '"').replace("”", '"').replace("’", "'")
    return re.sub(r"\s+", " ", s).strip(" .:")


def nome_do_aviso(texto: str) -> str | None:
    """'Received Blueprint: Aves Helmet' -> 'Aves Helmet' (None se não for aviso de blueprint)."""
    texto = str(texto or "")
    limpo = RE_MARCA.sub(" ", texto)
    if not RE_BP.match(limpo):                       # a marca envolvia o próprio nome ou o título
        limpo = RE_MARCA.sub(r"\2", texto)
    m = RE_BP.match(re.sub(r"\s+", " ", limpo))
    return RE_CLASSE.sub("", m.group(1).strip()) if m else None


# ---------------------------------------------------------------- catálogo
FONTES = {"xenothreat2rewards": "Evento XenoThreat (prêmio por progresso no evento)"}
NOMES_POOL = {"Battaglia": "missões do Battaglia", "BattagliaExclusive": "missões do Battaglia (exclusiva)",
              "RDC_Boss": "chefe das missões RDC", "RedWind": "Red Wind"}


def origem_do_pool(nome: str, fonte: str) -> str:
    """Texto curto de onde vem uma blueprint que não sai de missão do mobiGlas."""
    if fonte in FONTES:
        return FONTES[fonte]
    n = re.sub(r"^BP_(?:MISSION)?REWARDS?_", "", str(nome or ""))
    return "Recompensa especial (fora do mobiGlas): " + NOMES_POOL.get(n, n.replace("_", " "))


def outras_origens(merged: dict, usados: set) -> dict:
    """{guid[:8]: [textos]} das listas de prêmio que nenhuma missão visível usa (eventos, chefes...)."""
    out: dict = {}
    for k, p in (merged.get("blueprintPools") or {}).items():
        if k in usados:
            continue
        txt = origem_do_pool(p.get("name"), p.get("source") or "")
        for x in p.get("blueprints") or []:
            lst = out.setdefault(str(x.get("blueprintRecord", ""))[:8], [])
            if txt not in lst:
                lst.append(txt)
    return out


def missoes_por_blueprint(merged: dict) -> tuple[list, dict, dict]:
    """(lista de missões, {guid[:8]: [[índice da missão, chance %], ...]}, {guid[:8]: [outras origens]})."""
    pools = merged.get("blueprintPools") or {}
    usados: set = set()
    missoes: list = []
    idx: dict = {}
    bpm: dict = {}
    for c in merged.get("contracts", []):
        if not c.get("blueprintRewards") or c.get("hideInMobiGlas"):
            continue
        t = _limpa(c.get("title"))
        if not t:
            continue
        k = (t, c.get("missionType") or "")
        i = idx.get(k)
        if i is None:
            i = idx[k] = len(missoes)
            missoes.append([t, c.get("missionType") or "Outras", [], [], 0, (c.get("minStanding") or {}).get("name") or ""])
        g = missoes[i]
        if c.get("contractorName") and c["contractorName"] not in g[2]:
            g[2].append(c["contractorName"])
        for s in c.get("systems") or c.get("availableSystems") or []:
            if s not in g[3]:
                g[3].append(s)
        g[4] = max(g[4], c.get("rewardUEC") or 0)
        for r in c["blueprintRewards"]:
            usados.add(r.get("blueprintPool"))
            p = pools.get(r.get("blueprintPool")) or {}
            lista = p.get("blueprints") or []
            tot = sum(x.get("weight") or 1 for x in lista) or 1
            chance = r.get("chance")
            chance = 1 if chance is None else chance
            for x in lista:
                pct = round(100 * chance * (x.get("weight") or 1) / tot) or 1
                d = bpm.setdefault(str(x.get("blueprintRecord", ""))[:8], {})
                d[i] = max(d.get(i, 0), pct)
    return (missoes, {g: [[i, p] for i, p in d.items()] for g, d in bpm.items()},
            outras_origens(merged, usados))


def resumir(crafting: dict, missoes: list, bpm: dict, versao: str, outras: dict | None = None) -> dict:
    """Todas as receitas do jogo. "m" = missões que dão, "o" = outras origens (eventos etc.),
    "ini" = todo jogador tem, "x" = sem jeito conhecido de ganhar no patch (só aparece na busca
    ou se o jogador tiver)."""
    iniciais = {chave(n) for n in INICIAIS}
    outras = outras or {}
    bps = []
    for x in crafting.get("blueprints", []):
        g = str(x.get("guid", ""))[:8]
        m = bpm.get(g) or []
        o = outras.get(g) or []
        ini = not m and chave(x.get("productName")) in iniciais
        tier = (x.get("tiers") or [{}])[0]
        b = {"g": g, "n": x.get("productName") or x.get("tag"),
             "k": "/".join(p for p in (x.get("gear"), x.get("type"), x.get("subtype")) if p),
             "f": x.get("manufacturer") or "", "s": tier.get("craftTimeSeconds") or 0,
             "r": [[s.get("name") or "", [[o.get("quantity"), o.get("minQuality") or 0,
                                          o.get("resourceName") or o.get("itemName") or "?",
                                          "i" if o.get("type") == "item" else "r"] for o in s.get("options") or []],
                    [md.get("propertyName") for md in s.get("modifiers") or []]] for s in tier.get("slots") or []],
             "m": m}
        if o:
            b["o"] = o
        if ini:
            b["ini"] = 1
        elif not m and not o:
            b["x"] = 1
        bps.append(b)
    return {"versao": versao, "gerado": time.strftime("%Y-%m-%d %H:%M"), "fonte": "SCMDB (scmdb.net)",
            "total_jogo": len(crafting.get("blueprints", [])), "missoes": missoes, "bps": bps}


def _ultima_live() -> str:
    for v in json.loads(_baixar("versions.json")):
        if "-live" in v.get("version", ""):
            return v["version"]
    raise RuntimeError("nenhuma versão LIVE no SCMDB")


def _cache_local():
    arqs = sorted(pasta_dados().glob("blueprints-*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    for a in sorted(arqs, key=lambda p: not p.name.startswith("blueprints-v2-")):
        if a.name == "blueprints-meus.json":
            continue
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
            versao = _ultima_live()
            if not re.fullmatch(r"[\w.\-]+", versao):
                raise RuntimeError("versão inesperada")
            # v2: inclui eventos e as receitas sem origem (antes só as de missão)
            destino = pasta_dados() / f"blueprints-v2-{versao}.json"
            if destino.is_file():
                dados = json.loads(destino.read_text(encoding="utf-8"))
            else:
                crafting = json.loads(_baixar(f"crafting_blueprints-{versao}.json"))
                missoes, bpm, outras = missoes_por_blueprint(json.loads(_baixar(f"merged-{versao}.json")))
                dados = resumir(crafting, missoes, bpm, versao, outras)
                destino.write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")
            _mem.update(quando=time.time(), dados=dados)
        except Exception:  # sem internet ou SCMDB fora: usa o último salvo
            if not _mem["dados"]:
                _mem["dados"] = _cache_local()
            _mem["quando"] = time.time() - 5 * 3600  # tenta de novo em ~1 h
        return _mem["dados"]


# ---------------------------------------------------------------- as do jogador
_tm = threading.RLock()
_meus: dict | None = None


def _arq() -> Path:
    return pasta_dados() / "blueprints-meus.json"


def _carregar() -> dict:
    global _meus
    if _meus is None:
        try:
            _meus = json.loads(_arq().read_text(encoding="utf-8"))
        except (OSError, ValueError):
            _meus = {}
        for k in ("log", "manual", "lidos"):
            _meus.setdefault(k, {})
        if _meus.get("leitura") != VERSAO_LEITURA:
            _meus["leitura"] = VERSAO_LEITURA
            _meus["lidos"] = {}
            for k, v in list(_meus["log"].items()):       # nomes lidos com a marca ou a classe junto
                nome = nome_do_aviso(f"Received Blueprint: {v.get('n') or k}")
                if nome and chave(nome) != k:
                    del _meus["log"][k]
                    _meus["log"].setdefault(chave(nome), {**v, "n": nome})
    return _meus


def _salvar():
    try:
        _arq().write_text(json.dumps(_meus, ensure_ascii=False, indent=1), encoding="utf-8")
    except OSError:
        pass


def registrar(nome: str, ts: str = "", arquivo: str = "") -> bool:
    """Guarda uma blueprint lida do Game.log. Devolve True se era nova."""
    nome = str(nome or "").strip()[:120]
    if not nome:
        return False
    with _tm:
        d = _carregar()["log"]
        k = chave(nome)
        # a leitura antiga parava na primeira aspa e guardava só "Yubarev"
        cortado = chave(nome.split('"')[0]) if '"' in nome else ""
        if ts and cortado and d.get(cortado, {}).get("h") == ts:
            del d[cortado]
            _salvar()
        if k in d:
            if ts and (not d[k].get("h") or ts < d[k]["h"]):
                d[k]["h"] = ts
                _salvar()
            return False
        d[k] = {"n": nome, "h": ts, "arq": arquivo}
        _salvar()
        return True


def marcar(nome: str, tem) -> dict:
    """Marcação à mão: tem=True (tenho), False (não tenho, mesmo que o log diga) ou None (volta ao automático)."""
    nome = str(nome or "").strip()[:120]
    with _tm:
        man = _carregar()["manual"]
        k = chave(nome)
        if k:
            if tem is None:
                man.pop(k, None)
            else:
                man[k] = {"n": nome, "tem": bool(tem), "h": time.strftime("%Y-%m-%dT%H:%M:%S")}
            _salvar()
    return minhas()


def _ler_arquivo(p: Path) -> int:
    achou, aberto = 0, None
    with open(p, encoding="utf-8", errors="replace") as f:
        for linha in f:
            linha = linha.rstrip("\r\n")
            if aberto:                       # segunda linha do aviso
                (ts, texto), aberto = aberto, None
                if (m := RE_LINHA_FECHA.match(linha)) and (nome := nome_do_aviso(f"{texto} {m.group(1)}")):
                    achou += registrar(nome, ts, p.name)
                    continue
            if "Added notification" not in linha:
                continue
            t = RE_TS.match(linha)
            ts = t.group(1) if t else ""
            if (m := RE_LINHA_BP.search(linha)):
                if (nome := nome_do_aviso(m.group(1))):
                    achou += registrar(nome, ts, p.name)
            elif (m := RE_LINHA_ABRE.search(linha)):
                aberto = (ts, m.group(1))
    return achou


_varredura = {"rodando": False, "arquivos": 0, "achadas": 0, "quando": "", "pasta": "", "erro": ""}


def varrer_logs(pasta_jogo) -> dict:
    """Lê os logs antigos (logbackups/*.log) uma vez cada, mais o Game.log atual."""
    pasta = Path(pasta_jogo)
    _varredura.update(rodando=True, pasta=str(pasta), erro="")
    try:
        arqs = sorted((pasta / "logbackups").glob("*.log"), key=lambda a: a.stat().st_mtime)
        if (pasta / "Game.log").is_file():
            arqs.append(pasta / "Game.log")
        lidos = _carregar()["lidos"]
        n = achou = 0
        for a in arqs:
            st = a.stat()
            marca = f"{st.st_size}:{int(st.st_mtime)}"
            if a.name != "Game.log" and lidos.get(a.name) == marca:
                continue
            try:
                achou += _ler_arquivo(a)
            except OSError:
                continue
            n += 1
            if a.name != "Game.log":
                with _tm:
                    lidos[a.name] = marca
        with _tm:
            _salvar()
        _varredura.update(arquivos=_varredura["arquivos"] + n, achadas=_varredura["achadas"] + achou,
                          quando=time.strftime("%Y-%m-%d %H:%M"))
    except Exception as e:  # noqa: BLE001 — a aba mostra o erro
        _varredura["erro"] = str(e)[:200]
    finally:
        _varredura["rodando"] = False
    return dict(_varredura)


def iniciar_varredura(pasta_jogo) -> None:
    threading.Thread(target=varrer_logs, args=(pasta_jogo,), name="blueprints", daemon=True).start()


def minhas() -> dict:
    with _tm:
        d = _carregar()
        return {"log": [{"n": v.get("n") or k, "h": v.get("h", "")} for k, v in d["log"].items()],
                "manual": [{"n": v.get("n") or k, "tem": v.get("tem", True)} for k, v in d["manual"].items()],
                "iniciais": INICIAIS, "logs_lidos": len(d["lidos"]), "varredura": dict(_varredura)}
