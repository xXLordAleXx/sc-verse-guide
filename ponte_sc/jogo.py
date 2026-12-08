"""Encontra o Star Citizen e liga o servidor de telemetria local do próprio jogo.

O jogo traz um servidor gRPC embutido (127.0.0.1 apenas). Para ligá-lo:
  * linhas no user.cfg do canal (LIVE, PTU...)
  * variável de ambiente GRPC_CLIENT_SERVER_ENABLED=true para o usuário do Windows
Depois é preciso fechar o RSI Launcher por completo e abrir o jogo de novo.
"""

from __future__ import annotations

import os
import re
import string
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

PORTA_PADRAO = 50051
VAR_AMBIENTE = "GRPC_CLIENT_SERVER_ENABLED"

CONFIG_NECESSARIA = {
    "grpc.client.server.enabled": "1",
    "grpc.client.server.port": str(PORTA_PADRAO),
    "server.game.telemetry.enabled": "1",
    # necessário só para ENVIAR ações (trem de pouso, VTOL, energia...)
    "server.game.telemetry.trigger.actions.enabled": "1",
}

CANAIS = ("LIVE", "PTU", "EPTU", "TECH-PREVIEW", "HOTFIX")
_LINHA = re.compile(r"^\s*([A-Za-z0-9_.\-]+)\s*=?\s*(.*?)\s*$")
_COMENTARIO = ("--", ";", "#", "//")


@dataclass
class Instalacao:
    canal: str
    pasta: Path          # ...\StarCitizen\LIVE

    @property
    def exe(self) -> Path:
        return self.pasta / "Bin64" / "StarCitizen.exe"

    @property
    def user_cfg(self) -> Path:
        return self.pasta / "user.cfg"


# ------------------------------------------------------------------ detecção

def _raizes_candidatas() -> list[Path]:
    raizes: list[Path] = []
    if sys.platform == "win32":
        letras = [f"{l}:\\" for l in string.ascii_uppercase if Path(f"{l}:\\").exists()]
        sub = [
            r"Program Files\Roberts Space Industries\StarCitizen",
            r"Roberts Space Industries\StarCitizen",
            r"Games\Roberts Space Industries\StarCitizen",
            r"Games\StarCitizen",
            r"StarCitizen",
        ]
        for l in letras:
            for s in sub:
                raizes.append(Path(l) / s)
    return raizes


def _de_processo_em_execucao() -> list[Path]:
    """Se o jogo estiver aberto, pega o caminho direto do processo."""
    try:
        import psutil  # opcional
    except ImportError:
        return []
    achados = []
    for p in psutil.process_iter(["name", "exe"]):
        try:
            if (p.info.get("name") or "").lower() == "starcitizen.exe" and p.info.get("exe"):
                achados.append(Path(p.info["exe"]).parent.parent)  # Bin64 -> canal
        except Exception:
            continue
    return achados


def instalacao_do_exe(exe: str | Path) -> Instalacao | None:
    exe = Path(exe)
    if exe.name.lower() != "starcitizen.exe" or exe.parent.name.lower() != "bin64":
        return None
    pasta = exe.parent.parent
    return Instalacao(pasta.name.upper(), pasta)


def encontrar_instalacoes(exe_manual: str | None = None) -> list[Instalacao]:
    vistos: dict[str, Instalacao] = {}
    if exe_manual:
        i = instalacao_do_exe(exe_manual)
        if i:
            vistos[i.canal] = i
    for pasta in _de_processo_em_execucao():
        i = Instalacao(pasta.name.upper(), pasta)
        vistos.setdefault(i.canal, i)
    for raiz in _raizes_candidatas():
        for canal in CANAIS:
            pasta = raiz / canal
            if (pasta / "Bin64" / "StarCitizen.exe").exists():
                vistos.setdefault(canal, Instalacao(canal, pasta))
    return list(vistos.values())


# ------------------------------------------------------------------ user.cfg

def ler_cfg(caminho: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    if not caminho.exists():
        return out
    for linha in caminho.read_text(encoding="utf-8", errors="ignore").splitlines():
        s = linha.strip()
        if not s or s.startswith(_COMENTARIO):
            continue
        m = _LINHA.match(s)
        if m:
            out[m.group(1).lower()] = m.group(2)
    return out


def porta_de(caminho: Path) -> int:
    try:
        p = int(ler_cfg(caminho).get("grpc.client.server.port", ""))
        return p if 1 <= p <= 65535 else PORTA_PADRAO
    except ValueError:
        return PORTA_PADRAO


_PORTA_LOG = re.compile(rb"GameTelemetryService\]?:?\s*127\.0\.0\.1:(\d{2,5})")


def porta_do_log(pasta_canal: Path) -> int | None:
    """Porta que o jogo realmente abriu, lida do Game.log da sessão atual.
    O jogo pode ignorar grpc.client.server.port e escolher outra (ex.: 2942)."""
    log = pasta_canal / "Game.log"
    try:
        with open(log, "rb") as f:
            dados = f.read()
    except OSError:
        return None
    achados = _PORTA_LOG.findall(dados)
    if not achados:
        return None
    p = int(achados[-1])
    return p if 1 <= p <= 65535 else None


def porta_atual(pasta_canal: Path) -> int:
    return porta_do_log(pasta_canal) or porta_de(pasta_canal / "user.cfg")


def faltando(caminho: Path) -> dict[str, str]:
    atual = ler_cfg(caminho)
    falta = {}
    for k, v in CONFIG_NECESSARIA.items():
        if k == "grpc.client.server.port":
            if k not in atual:      # qualquer porta escolhida pelo jogador serve
                falta[k] = v
        elif atual.get(k) != v:
            falta[k] = v
    return falta


def aplicar_cfg(caminho: Path) -> list[str]:
    """Acrescenta/ajusta só as linhas necessárias. Mantém todo o resto do arquivo.
    Faz backup em user.cfg.bak-ponte na primeira alteração. Retorna as chaves alteradas."""
    mudar = faltando(caminho)
    if not mudar:
        return []
    texto = caminho.read_text(encoding="utf-8", errors="ignore") if caminho.exists() else ""
    if caminho.exists():
        bak = caminho.with_name("user.cfg.bak-ponte")
        if not bak.exists():
            bak.write_text(texto, encoding="utf-8")
    linhas = texto.splitlines()
    feitas: set[str] = set()
    for idx, linha in enumerate(linhas):
        s = linha.strip()
        if not s or s.startswith(_COMENTARIO):
            continue
        m = _LINHA.match(s)
        if m and m.group(1).lower() in mudar:
            k = m.group(1).lower()
            linhas[idx] = f"{k} = {mudar[k]}"
            feitas.add(k)
    for k, v in mudar.items():
        if k not in feitas:
            linhas.append(f"{k} = {v}")
    try:
        caminho.write_text("\n".join(linhas) + "\n", encoding="utf-8")
    except PermissionError as e:
        raise PermissionError(
            f"Sem permissão para gravar {caminho}. Rode este comando uma vez como Administrador, "
            f"ou adicione as linhas manualmente."
        ) from e
    return list(mudar)


# ------------------------------------------------------------------ variável de ambiente

def ambiente_ok() -> bool:
    if os.environ.get(VAR_AMBIENTE, "").lower() == "true":
        return True
    if sys.platform == "win32":
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as k:
                v, _ = winreg.QueryValueEx(k, VAR_AMBIENTE)
                return str(v).lower() == "true"
        except OSError:
            return False
    return False


def ligar_ambiente() -> bool:
    if ambiente_ok():
        return False
    if sys.platform != "win32":
        raise RuntimeError("A variável só pode ser gravada no Windows")
    subprocess.run(["setx", VAR_AMBIENTE, "true"], check=True, capture_output=True,
                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return True
