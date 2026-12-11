"""Aviso de atualização: confere no GitHub Releases se saiu versão nova do SC Verse Guide.

A versão instalada vem de um lugar só, o instalador (AppVersao em instalador/SCVerseGuide.iss):
- instalado pelo SCVerseGuide-Setup.exe: o Windows guarda essa versão no registro
  (HKCU\\...\\Uninstall\\{AppId}_is1, DisplayVersion);
- rodando pelo código (iniciar.bat) ou pelo dist\\ do gerar_exe.bat: lê o próprio .iss.
Sem saber a versão instalada, não avisa nada (melhor calar do que avisar errado).

Consulta o GitHub no máximo a cada 6 horas e guarda a resposta em %LOCALAPPDATA%\\PonteSC.
Sem internet, usa a última resposta guardada. Nada é baixado sozinho: o painel só mostra o aviso
com o botão para baixar o instalador, que roda por cima e mantém as configurações.
"""
from __future__ import annotations

import json
import re
import sys
import threading
import time
import urllib.request
from pathlib import Path

from .caminhos import pasta_dados

REPO = "xXLordAleXx/sc-verse-guide"
URL = f"https://api.github.com/repos/{REPO}/releases/latest"
PAGINA = f"https://github.com/{REPO}/releases/latest"
ARQUIVO = "SCVerseGuide-Setup.exe"
APP_ID = "{1E300325-BB76-46FE-8DE0-C67767DA850B}_is1"   # o mesmo AppId do instalador
VALIDADE = 6 * 3600
UA = "SCVerseGuide (app local de fã; aviso de atualização)"
_RE_ISS = re.compile(r'#define\s+AppVersao\s+"([^"]+)"')
_trava = threading.Lock()
_mem: dict = {"quando": 0.0, "dados": None}


def numeros(v: str | None) -> tuple[int, ...] | None:
    """'v2.10.1' -> (2, 10, 1). None se não parecer uma versão."""
    m = re.match(r"^\s*v?(\d+(?:\.\d+)*)", str(v or ""))
    if not m:
        return None
    t = [int(x) for x in m.group(1).split(".")]
    while len(t) > 1 and t[-1] == 0:   # 2.2 == 2.2.0
        t.pop()
    return tuple(t)


def _versao_iss() -> str | None:
    base = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent
    for pasta in (base.parent, base, base.parent.parent):
        iss = pasta / "instalador" / "SCVerseGuide.iss"
        try:
            m = _RE_ISS.search(iss.read_text(encoding="utf-8", errors="replace"))
        except OSError:
            continue
        if m:
            return m.group(1)
    return None


def _versao_registro() -> str | None:
    if sys.platform != "win32":
        return None
    try:
        import winreg
        chave = r"Software\Microsoft\Windows\CurrentVersion\Uninstall" + "\\" + APP_ID
        for raiz in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
            try:
                with winreg.OpenKey(raiz, chave) as k:
                    v, _ = winreg.QueryValueEx(k, "DisplayVersion")
                    try:
                        local, _ = winreg.QueryValueEx(k, "InstallLocation")
                    except OSError:
                        local = ""
            except OSError:
                continue
            # Só vale se este exe é o instalado (um exe solto em outra pasta não é essa versão).
            if getattr(sys, "frozen", False) and local:
                if Path(local).resolve() != Path(sys.executable).resolve().parent:
                    return None
            return str(v)
    except Exception:
        return None
    return None


def versao_instalada() -> str | None:
    if getattr(sys, "frozen", False):
        return _versao_registro() or _versao_iss()
    return _versao_iss() or _versao_registro()


def _baixar() -> dict | None:
    req = urllib.request.Request(URL, headers={"User-Agent": UA, "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=15) as r:
        j = json.loads(r.read().decode("utf-8"))
    if not isinstance(j, dict) or j.get("draft") or j.get("prerelease") or not j.get("tag_name"):
        return None
    link = j.get("html_url") or PAGINA
    baixar = next((a.get("browser_download_url") for a in j.get("assets") or []
                   if a.get("name") == ARQUIVO and a.get("browser_download_url")), None)
    return {"versao": str(j["tag_name"]).lstrip("vV"), "nome": j.get("name") or "",
            "publicado": j.get("published_at") or "", "pagina": link, "baixar": baixar or link,
            "notas": str(j.get("body") or "")[:1500]}


def _ultima() -> dict | None:
    """Último Release publicado: da memória, do GitHub ou da cópia guardada no PC."""
    with _trava:
        if _mem["dados"] is not None and time.time() - _mem["quando"] < VALIDADE:
            return _mem["dados"]
        cache = pasta_dados() / "atualizacao.json"
        guardado = None
        try:
            guardado = json.loads(cache.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            pass
        if isinstance(guardado, dict) and time.time() - float(guardado.get("conferido", 0)) < VALIDADE:
            dados = guardado.get("release")
        else:
            try:
                dados = _baixar()
                cache.write_text(json.dumps({"conferido": time.time(), "release": dados}, ensure_ascii=False),
                                 encoding="utf-8")
            except Exception:
                dados = guardado.get("release") if isinstance(guardado, dict) else None
        _mem.update(quando=time.time(), dados=dados)
        return dados


def atualizacao() -> dict:
    """{"instalada", "disponivel": bool, e quando houver: "versao", "baixar", "pagina", "nome", "notas"}."""
    instalada = versao_instalada()
    r = {"instalada": instalada, "disponivel": False}
    rel = _ultima()
    if rel:
        r["ultima"] = rel.get("versao")
    a, b = numeros(instalada), numeros(rel.get("versao") if rel else None)
    if a and b and b > a:
        r.update(disponivel=True, **{k: rel.get(k) for k in ("versao", "nome", "publicado", "pagina", "baixar", "notas")})
    return r
