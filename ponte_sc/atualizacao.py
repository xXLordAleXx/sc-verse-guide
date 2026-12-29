"""Aviso de atualização: confere no GitHub Releases se saiu versão nova do SC Verse Guide.

A versão instalada vem de um lugar só, o instalador (AppVersao em instalador/SCVerseGuide.iss):
- instalado pelo SCVerseGuide-Setup.exe: o Windows guarda essa versão no registro
  (HKCU\\...\\Uninstall\\{AppId}_is1, DisplayVersion);
- rodando pelo código (iniciar.bat) ou pelo dist\\ do gerar_exe.bat: lê o próprio .iss.
Sem saber a versão instalada, não avisa nada (melhor calar do que avisar errado).

Consulta o GitHub sempre que o app abre e depois a cada 30 minutos (com ETag: quando nada mudou o
GitHub responde 304, que não gasta o limite de consultas). A resposta fica guardada em
%LOCALAPPDATA%\\PonteSC só para quando estiver sem internet: a cópia guardada nunca impede uma
consulta nova (antes ela valia 6 horas e escondia um Release recém-publicado).
Nada é baixado sozinho: o painel só mostra o aviso com o botão para baixar o instalador, que roda
por cima e mantém as configurações.
"""
from __future__ import annotations

import json
import re
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

from .caminhos import pasta_dados

REPO = "xXLordAleXx/sc-verse-guide"
URL = f"https://api.github.com/repos/{REPO}/releases/latest"
PAGINA = f"https://github.com/{REPO}/releases/latest"
ARQUIVO = "SCVerseGuide-Setup.exe"
APP_ID = "{1E300325-BB76-46FE-8DE0-C67767DA850B}_is1"   # o mesmo AppId do instalador
VALIDADE = 30 * 60      # app aberto: confere de novo a cada 30 min
FORCAR_MIN = 60         # botão "procurar agora": no máximo 1 consulta por minuto
UA = "SCVerseGuide (app local de fã; aviso de atualização)"
_RE_ISS = re.compile(r'#define\s+AppVersao\s+"([^"]+)"')
_trava = threading.Lock()
_mem: dict = {"quando": 0.0, "dados": None, "ok": False}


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


def _resumir(j: dict) -> dict | None:
    if not isinstance(j, dict) or j.get("draft") or j.get("prerelease") or not j.get("tag_name"):
        return None
    link = j.get("html_url") or PAGINA
    baixar = next((a.get("browser_download_url") for a in j.get("assets") or []
                   if a.get("name") == ARQUIVO and a.get("browser_download_url")), None)
    return {"versao": str(j["tag_name"]).lstrip("vV"), "nome": j.get("name") or "",
            "publicado": j.get("published_at") or "", "pagina": link, "baixar": baixar or link,
            "notas": str(j.get("body") or "")[:1500]}


def _baixar(etag: str | None) -> tuple[bool, dict | None, str | None]:
    """(mudou, release, etag). mudou=False quando o GitHub responde 304 (igual à cópia guardada)."""
    h = {"User-Agent": UA, "Accept": "application/vnd.github+json"}
    if etag:
        h["If-None-Match"] = etag
    try:
        with urllib.request.urlopen(urllib.request.Request(URL, headers=h), timeout=15) as r:
            j = json.loads(r.read().decode("utf-8"))
            return True, _resumir(j), r.headers.get("ETag")
    except urllib.error.HTTPError as e:
        if e.code == 304:
            return False, None, etag
        raise


def _ultima(forcar: bool = False) -> dict | None:
    """Último Release publicado. Confere no GitHub ao abrir o app e a cada 30 min (ou já, se forcar);
    a cópia em disco só é usada quando a consulta falha (sem internet, limite do GitHub...)."""
    with _trava:
        idade = time.time() - _mem["quando"]
        if _mem["ok"] and idade < (FORCAR_MIN if forcar else VALIDADE):
            return _mem["dados"]
        cache = pasta_dados() / "atualizacao.json"
        guardado: dict = {}
        try:
            g = json.loads(cache.read_text(encoding="utf-8"))
            guardado = g if isinstance(g, dict) else {}
        except (OSError, ValueError):
            pass
        try:
            mudou, rel, etag = _baixar(guardado.get("etag") if guardado.get("release") else None)
            dados = rel if mudou else guardado.get("release")
            try:
                cache.write_text(json.dumps({"conferido": time.time(), "etag": etag, "release": dados},
                                            ensure_ascii=False), encoding="utf-8")
            except OSError:
                pass
            _mem.update(quando=time.time(), dados=dados, ok=True)
        except Exception:
            # Falhou: usa a última resposta e tenta de novo daqui a 5 min (não espera os 30).
            dados = _mem["dados"] or guardado.get("release")
            _mem.update(quando=time.time() - VALIDADE + 300, dados=dados, ok=True)
        return dados


def atualizacao(forcar: bool = False) -> dict:
    """{"instalada", "disponivel": bool, e quando houver: "versao", "baixar", "pagina", "nome", "notas"}."""
    instalada = versao_instalada()
    r = {"instalada": instalada, "disponivel": False}
    rel = _ultima(forcar)
    if rel:
        r["ultima"] = rel.get("versao")
    a, b = numeros(instalada), numeros(rel.get("versao") if rel else None)
    if a and b and b > a:
        r.update(disponivel=True, **{k: rel.get(k) for k in ("versao", "nome", "publicado", "pagina", "baixar", "notas")})
    return r
