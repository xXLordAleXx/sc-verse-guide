"""Imagem da nave real para o holograma do app (nave em uso ou escolhida nos guias).

As imagens vêm da API pública do FleetYards.net (site de fãs, sem chave). Cada nave é baixada uma
única vez, só quando aparece na tela, e fica em %LOCALAPPDATA%\\PonteSC\\hologramas. Nada disso vem
dentro do instalador. Sem internet ou sem imagem, a página mostra a ilustração do próprio tema.

As naves são propriedade da Cloud Imperium; o app é de fã, gratuito e não oficial.
"""
from __future__ import annotations

import json
import re
import threading
import time
import unicodedata
import urllib.request
from pathlib import Path
from urllib.parse import urlparse

from .caminhos import pasta_dados

API = "https://api.fleetyards.net/v1/models/"
UA = "SCVerseGuide/2.0 (fan app)"
VISTAS = {"angulo": "angledView", "topo": "topView"}
LIMITE = 4 * 1024 * 1024
NOVA_TENTATIVA = 30 * 60     # depois de falhar, espera antes de tentar a mesma nave de novo
# classe do jogo -> [endereço no FleetYards, nome]
NAVES: dict[str, list[str]] = json.loads(
    (Path(__file__).parent / "web" / "dados" / "holograma.json").read_text(encoding="utf-8"))
_trava = threading.Lock()
_falhas: dict[str, float] = {}


def _palavras(s: str) -> set[str]:
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return set(re.findall(r"[a-z0-9]+", s))


def achar(classe: str = "", nome: str = "") -> str | None:
    """Endereço da nave no FleetYards pela classe da telemetria ou pelo nome do guia."""
    c = re.sub(r"[^a-z0-9_]", "", (classe or "").lower())
    if c in NAVES:
        return NAVES[c][0]
    # variante que ainda não está na lista (pintura, versão de NPC): usa o modelo base
    base = [k for k in NAVES if c.startswith(k + "_")]
    if base:
        return NAVES[max(base, key=len)][0]
    alvo = _palavras(nome)
    if alvo:
        # todas as palavras do nome do guia no nome da nave; o nome mais curto é o mais próximo
        l = [v for v in NAVES.values() if alvo <= _palavras(v[1])]
        if not l:  # "MOLE tripulada", "Galaxy [Cargo]": o nome da nave dentro do nome do guia
            l = [v for v in NAVES.values() if _palavras(v[1]) <= alvo]
            return max(l, key=lambda v: len(v[1]))[0] if l else None
        return min(l, key=lambda v: len(v[1]))[0]
    return None


def _baixar(url: str) -> bytes:
    u = urlparse(url)
    if u.scheme != "https" or u.hostname not in ("fleetyards.net", "api.fleetyards.net", "cdn.fleetyards.net"):
        raise ValueError("endereço inesperado")
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=20) as r:
        dados = r.read(LIMITE + 1)
    if len(dados) > LIMITE:
        raise ValueError("arquivo grande demais")
    return dados


def imagem(classe: str = "", nome: str = "", vista: str = "angulo") -> bytes | None:
    """Imagem WebP da nave (do cache ou baixada agora), ou None."""
    slug = achar(classe, nome)
    campo = VISTAS.get(vista)
    if not slug or not campo:
        return None
    arq = pasta_dados() / "hologramas" / f"{slug}-{vista}.webp"
    if arq.is_file():
        return arq.read_bytes()
    with _trava:  # uma nave por vez, e sem baixar duas vezes a mesma
        if arq.is_file():
            return arq.read_bytes()
        if time.time() - _falhas.get(arq.name, 0) < NOVA_TENTATIVA:
            return None
        try:
            midia = json.loads(_baixar(API + slug)).get("media") or {}
            m = midia.get(campo) or {}
            dados = _baixar(m.get("mediumUrl") or m["url"])
            if dados[:4] != b"RIFF" or dados[8:12] != b"WEBP":
                raise ValueError("não é uma imagem WebP")
            arq.parent.mkdir(parents=True, exist_ok=True)
            tmp = arq.with_suffix(".tmp")
            tmp.write_bytes(dados)
            tmp.replace(arq)
            return dados
        except (OSError, ValueError, KeyError, AttributeError):
            _falhas[arq.name] = time.time()
            return None
