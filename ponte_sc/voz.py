"""Sons e falas do app no PC: bipes gerados aqui e frases gravadas em web/vozes (ou na voz do Windows).

As vozes do app já vêm gravadas: vozes.json lista cada voz e o texto de cada frase. Mudou ou criou uma
frase? Grave de novo; enquanto a gravação falta, ela sai na voz do Windows. A do Windows vira arquivo
.wav uma única vez (pasta de dados), então na hora do aviso o som sai sem atraso.
"""
from __future__ import annotations

import array
import base64
import hashlib
import json
import math
import subprocess
import sys
import threading
import time
import wave
from pathlib import Path

from .caminhos import ler_config, pasta_dados, salvar_config

TAXA = 22050   # Hz, 16 bits, mono (o mesmo formato pedido à voz do Windows)

VOZES = Path(__file__).parent / "web" / "vozes"
_LISTA = json.loads((VOZES / "vozes.json").read_text(encoding="utf-8"))
MINERIOS = _LISTA["minerios"]         # nome do minério nos dados -> como se fala
_CHAVE = {**{t: k for k, t in _LISTA["frases"].items()}, **{t: f"minerio-{k}" for k, t in MINERIOS.items()}}
WINDOWS = "windows"
OPCOES = [*_LISTA["vozes"], {"id": WINDOWS, "nome": "Voz do Windows"}]
PADRAO = OPCOES[0]["id"]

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


def escolhida() -> str:
    """Voz escolhida em Configurações."""
    v = ler_config().get("voz_fala")
    return v if any(v == o["id"] for o in OPCOES) else PADRAO


def escolher(qual: str) -> None:
    if not any(qual == o["id"] for o in OPCOES):
        raise ValueError("voz")
    cfg = ler_config()
    cfg["voz_fala"] = qual
    salvar_config(cfg)


def fala(texto: str, qual: str = "") -> array.array | None:
    """Som da frase na voz pedida, ou None quando só resta a voz do Windows e ela não fala português."""
    qual = qual or escolhida()
    if qual != WINDOWS and texto in _CHAVE:
        try:
            return _ler(VOZES / qual / f"{_CHAVE[texto]}.wav")
        except (OSError, ValueError, EOFError, wave.Error):
            pass
    return _fala_windows(texto)


def _fala_windows(texto: str) -> array.array | None:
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


_ate = 0.0


def ocupado() -> bool:
    """Um aviso (não um nome de minério) ainda está tocando?"""
    return time.monotonic() < _ate


def tocar(arq: Path, leve: bool = False) -> None:
    """Toca sem esperar terminar; um som novo corta o anterior. Som leve não corta um aviso."""
    global _ate
    if mudo() or leve and ocupado():
        return
    if not leve:
        try:
            with wave.open(str(arq), "rb") as w:
                _ate = time.monotonic() + w.getnframes() / w.getframerate()
        except (OSError, EOFError, wave.Error):
            pass
    if sys.platform != "win32":
        return
    try:
        import winsound
        winsound.PlaySound(str(arq), winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
    except (RuntimeError, OSError):
        pass


_ouvir_n = 0


def ouvir() -> None:
    """Amostra da voz escolhida, no PC (em segundo plano: a do Windows demora na primeira vez)."""
    global _ouvir_n
    _ouvir_n += 1
    minha, qual = _ouvir_n, escolhida()

    def montar():
        partes = [fala(_LISTA["frases"][k], qual) for k in ("prepare", "critico")]
        try:
            if all(partes) and minha == _ouvir_n:
                tocar(salvar(f"amostra-{qual}", partes[0], array.array("h", bytes(TAXA)), partes[1]))
        except OSError:                    # a mesma amostra ainda está tocando
            pass
    threading.Thread(target=montar, name="amostra-voz", daemon=True).start()
