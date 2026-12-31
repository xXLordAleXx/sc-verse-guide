"""Sons e falas do app no PC: bipes gerados aqui e frases na voz em português do Windows.

As frases viram arquivos .wav uma única vez (pasta de dados), então na hora do aviso o som
sai sem atraso. Sem voz pt-BR instalada no Windows, ficam só os bipes.
"""
from __future__ import annotations

import array
import base64
import hashlib
import math
import subprocess
import sys
import wave
from pathlib import Path

from .caminhos import ler_config, pasta_dados, salvar_config

TAXA = 22050   # Hz, 16 bits, mono (o mesmo formato pedido à voz do Windows)

_PS = r"""
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Speech
$s = New-Object System.Speech.Synthesis.SpeechSynthesizer
$v = $s.GetInstalledVoices() | Where-Object { $_.Enabled -and $_.VoiceInfo.Culture.Name -eq 'pt-BR' } | Select-Object -First 1
if (-not $v) { exit 3 }
$s.SelectVoice($v.VoiceInfo.Name)
$s.Rate = 2
$f = New-Object System.Speech.AudioFormat.SpeechAudioFormatInfo(22050, [System.Speech.AudioFormat.AudioBitsPerSample]::Sixteen, [System.Speech.AudioFormat.AudioChannel]::Mono)
$s.SetOutputToWaveFile('@ARQ@', $f)
$s.Speak('@TXT@')
$s.Dispose()
"""


def _pasta() -> Path:
    p = pasta_dados() / "sons"
    p.mkdir(exist_ok=True)
    return p


def bipe(hz: float, segundos: float, volume: float = 0.45) -> array.array:
    n, borda = int(TAXA * segundos), int(TAXA * 0.008)     # borda suave: sem estalo
    return array.array("h", (int(32767 * volume * min(1, i / borda, (n - i) / borda) * math.sin(2 * math.pi * hz * i / TAXA))
                             for i in range(n)))


def _ler(arq: Path) -> array.array:
    with wave.open(str(arq), "rb") as w:
        if (w.getframerate(), w.getsampwidth(), w.getnchannels()) != (TAXA, 2, 1):
            raise ValueError("formato de som inesperado")
        a = array.array("h", w.readframes(w.getnframes()))
    ini = next((i for i, x in enumerate(a) if abs(x) > 300), 0)   # tira o silêncio do começo
    return a[ini:]


def fala(texto: str) -> array.array | None:
    """Som da frase, ou None quando o Windows não tem voz em português."""
    arq = _pasta() / f"voz-{hashlib.sha1(texto.encode()).hexdigest()[:12]}.wav"
    if not arq.is_file():
        if sys.platform != "win32":
            return None
        tmp = arq.with_suffix(".tmp.wav")
        script = _PS.replace("@ARQ@", str(tmp).replace("'", "''")).replace("@TXT@", texto.replace("'", "''"))
        try:
            r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-EncodedCommand",
                                base64.b64encode(script.encode("utf-16-le")).decode()],
                               capture_output=True, timeout=30, creationflags=0x08000000)
            if r.returncode or not tmp.is_file():
                tmp.unlink(missing_ok=True)
                return None
            tmp.replace(arq)
        except (OSError, subprocess.SubprocessError):
            return None
    try:
        return _ler(arq)
    except (OSError, ValueError, EOFError, wave.Error):
        return None


def salvar(nome: str, *partes) -> Path:
    """Junta bipes e falas num .wav pronto para tocar."""
    som = array.array("h")
    for p in partes:
        if p:
            som.extend(p)
    arq = _pasta() / f"{nome}.wav"
    with wave.open(str(arq), "wb") as w:
        w.setparams((1, 2, TAXA, 0, "NONE", ""))
        w.writeframes(som.tobytes())
    return arq


_mudo: bool | None = None


def mudo() -> bool:
    """Todos os sons do app desligados (Configurações)? Vale para bipes, falas e o som do refino nos aparelhos."""
    global _mudo
    if _mudo is None:
        _mudo = bool(ler_config().get("sons_mudos", False))
    return _mudo


def silenciar(ligar: bool) -> None:
    global _mudo
    _mudo = bool(ligar)
    cfg = ler_config()
    cfg["sons_mudos"] = _mudo
    salvar_config(cfg)
    if _mudo and sys.platform == "win32":
        try:
            import winsound
            winsound.PlaySound(None, 0)            # corta o que estiver tocando
        except (RuntimeError, OSError):
            pass


def tocar(arq: Path) -> None:
    """Toca sem esperar terminar; um som novo corta o anterior."""
    if mudo() or sys.platform != "win32":
        return
    try:
        import winsound
        winsound.PlaySound(str(arq), winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
    except (RuntimeError, OSError):
        pass
