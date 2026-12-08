from __future__ import annotations

import json
import os
import secrets
import sys
from pathlib import Path


def pasta_dados() -> Path:
    if sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
    else:
        base = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
    p = base / "PonteSC"
    p.mkdir(parents=True, exist_ok=True)
    return p


def _arquivo_config() -> Path:
    return pasta_dados() / "config.json"


def ler_config() -> dict:
    try:
        return json.loads(_arquivo_config().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def salvar_config(cfg: dict) -> None:
    _arquivo_config().write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")


def token() -> str:
    """Senha local que protege o envio de ações (celular na rede usa no link)."""
    cfg = ler_config()
    if not cfg.get("token"):
        cfg["token"] = secrets.token_urlsafe(9)
        salvar_config(cfg)
    return cfg["token"]
