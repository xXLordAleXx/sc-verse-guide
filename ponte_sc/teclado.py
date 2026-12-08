"""Aciona comandos do jogo apertando as teclas que o próprio jogador configurou.

A API do jogo (4.10.x) só manda telemetria; não aceita comandos. Então, como um stream deck
ou o VoiceAttack, o app simula as teclas no PC (SendInput com scancodes), só quando a janela
do Star Citizen está em primeiro plano.

De onde vêm as teclas:
  1. Padrões do jogo: Data/Libs/Config/defaultProfile.xml, lido de dentro do Data.p4k
     (somente leitura; o resultado fica em cache na pasta de dados).
  2. Personalizadas: user/client/0/Profiles/default/actionmaps.xml (as que você mudou no jogo).
"""
from __future__ import annotations

import json
import re
import struct
import sys
import threading
import time
import xml.etree.ElementTree as ET
import zlib
from pathlib import Path

from .caminhos import pasta_dados

NOME_PADRAO = b"data/libs/config/defaultprofile.xml"

# ---------------------------------------------------------------- leitura do Data.p4k (ZIP64)


def _zstd(dados: bytes, tamanho: int) -> bytes:
    try:
        from compression import zstd  # Python 3.14+
        return zstd.decompress(dados)
    except ImportError:
        import zstandard
        return zstandard.ZstdDecompressor().decompress(dados, max_output_size=max(tamanho, 1))


def ler_do_p4k(p4k: Path, nome: bytes = NOME_PADRAO) -> bytes:
    """Lê um arquivo de dentro do Data.p4k sem abrir o resto (procura no diretório central)."""
    with open(p4k, "rb") as f:
        f.seek(0, 2)
        fim = f.tell()
        f.seek(max(0, fim - 65600))
        cauda = f.read()
        i = cauda.rfind(b"PK\x05\x06")
        if i < 0:
            raise ValueError("Data.p4k sem fim de diretório")
        cd_tam, cd_ini = struct.unpack_from("<II", cauda, i + 12)
        j = cauda.rfind(b"PK\x06\x07", 0, i)
        if j >= 0:  # ZIP64
            (z64,) = struct.unpack_from("<Q", cauda, j + 8)
            f.seek(z64)
            reg = f.read(56)
            if reg[:4] != b"PK\x06\x06":
                raise ValueError("registro ZIP64 inválido")
            cd_tam, cd_ini = struct.unpack_from("<QQ", reg, 40)
        # procura o nome no diretório central, em blocos
        bloco, sobra, pos = 32 << 20, len(nome) + 64, cd_ini
        anterior = b""
        while pos < cd_ini + cd_tam:
            f.seek(pos)
            dado = anterior + f.read(min(bloco, cd_ini + cd_tam - pos))
            base = pos - len(anterior)
            busca = dado.lower().replace(b"\\", b"/")   # mesmo tamanho: posições valem para dado
            k = busca.find(nome)
            while k >= 0:
                h = k - 46
                if h >= 0 and dado[h:h + 4] == b"PK\x01\x02":
                    (n_len,) = struct.unpack_from("<H", dado, h + 28)
                    if n_len == len(nome):
                        f.seek(base + h)
                        return _extrair(f, f.read(46 + n_len + 65535 + 65535))
                k = busca.find(nome, k + 1)
            anterior = dado[-sobra:]
            pos += bloco
    raise FileNotFoundError(nome.decode())


def _extrair(f, cab: bytes) -> bytes:
    (metodo,) = struct.unpack_from("<H", cab, 10)
    comp, descomp = struct.unpack_from("<II", cab, 20)
    n_len, x_len, c_len = struct.unpack_from("<HHH", cab, 28)
    (off,) = struct.unpack_from("<I", cab, 42)
    extra = cab[46 + n_len:46 + n_len + x_len]
    p = 0
    while p + 4 <= len(extra):
        eid, tam = struct.unpack_from("<HH", extra, p)
        if eid == 0x0001:
            q = p + 4
            if descomp == 0xFFFFFFFF:
                (descomp,) = struct.unpack_from("<Q", extra, q); q += 8
            if comp == 0xFFFFFFFF:
                (comp,) = struct.unpack_from("<Q", extra, q); q += 8
            if off == 0xFFFFFFFF:
                (off,) = struct.unpack_from("<Q", extra, q); q += 8
        p += 4 + tam
    f.seek(off)
    loc = f.read(30)
    if loc[:4] != b"PK\x03\x04":
        raise ValueError("cabeçalho local inválido")
    ln, lx = struct.unpack_from("<HH", loc, 26)
    f.seek(off + 30 + ln + lx)
    dado = f.read(comp)
    if metodo == 0:
        return dado
    if metodo == 8:
        return zlib.decompress(dado, -15)
    if metodo in (93, 100):
        return _zstd(dado, descomp)
    raise ValueError(f"compressão {metodo} não suportada")


# ---------------------------------------------------------------- XML binário do motor (CryXmlB)


def xml_de(dados: bytes):
    """ElementTree a partir de XML de texto ou do formato binário CryXmlB."""
    if dados[:7] == b"CryXmlB":
        return _cryxml(dados)
    if dados[:3] == b"\xef\xbb\xbf":
        dados = dados[3:]
    return ET.fromstring(dados)


def _cryxml(d: bytes):
    (_tam, n_pos, n_qtd, a_pos, a_qtd, f_pos, f_qtd, s_pos, s_tam) = struct.unpack_from("<9I", d, 8)
    strs = d[s_pos:s_pos + s_tam]

    def txt(o):
        fim = strs.find(b"\0", o)
        return strs[o:fim if fim >= 0 else None].decode("utf-8", "replace")
    attrs = [struct.unpack_from("<II", d, a_pos + 8 * i) for i in range(a_qtd)]
    filhos = list(struct.unpack_from(f"<{f_qtd}i", d, f_pos)) if f_qtd else []
    nos = [struct.unpack_from("<IIHHiii", d, n_pos + 28 * i) for i in range(n_qtd)]
    els = []
    for tag, cont, na, nf, _pai, pa, pf in nos:
        e = ET.Element(txt(tag), {txt(k): txt(v) for k, v in attrs[pa:pa + na]})
        e.text = txt(cont) or None
        els.append((e, nf, pf))
    for e, nf, pf in els:
        for idx in filhos[pf:pf + nf]:
            if 0 <= idx < len(els):
                e.append(els[idx][0])
    return els[0][0]


# ---------------------------------------------------------------- perfis de teclas


def _modo(el) -> dict:
    return {k: el.get(k) for k in ("onPress", "onHold", "onRelease", "multiTap", "holdTriggerDelay",
                                    "pressTriggerThreshold", "releaseTriggerThreshold") if el.get(k) is not None}


def _kb(v: str | None) -> str | None:
    if v is None:
        return None
    v = v.strip()
    if v.startswith("kb1_"):
        v = v[4:]
    elif v.startswith("kb") and "_" in v[:5]:
        v = v.split("_", 1)[1]
    return v.strip()


def ler_padroes(xml: bytes) -> dict:
    """{acao: {"tecla": "lalt+n", "modo": {...}}} a partir do defaultProfile.xml."""
    raiz = xml_de(xml)
    modos = {m.get("name"): _modo(m) for m in raiz.iter("ActivationMode")}
    out = {}
    for am in raiz.iter("actionmap"):
        for a in am.findall("action"):
            nome = a.get("name")
            tecla = a.get("keyboard")
            modo_nome = a.get("activationMode")
            kb = a.find("keyboard")
            if kb is not None:
                tecla = kb.get("input", tecla)
                modo_nome = kb.get("activationMode", modo_nome)
                inp = kb.find("inputdata")
                if inp is not None:
                    tecla = inp.get("input", tecla)
                    modo_nome = inp.get("activationMode", modo_nome)
            modo = dict(modos.get(modo_nome, {}))
            modo.update(_modo(a))
            if nome and nome not in out:
                out[nome] = {"tecla": (tecla or "").strip(), "modo": modo, "mapa": am.get("name"), "modo_nome": modo_nome or ""}
    out["__modos__"] = modos
    return out


def ler_personalizadas(xml: bytes) -> dict:
    """{acao: {"tecla": ..., "modo_nome": ...}} das teclas trocadas pelo jogador (actionmaps.xml)."""
    raiz = xml_de(xml)
    out = {}
    for a in raiz.iter("action"):
        for r in a.findall("rebind"):
            inp = r.get("input") or ""
            if inp.startswith("kb"):
                out[a.get("name")] = {"tecla": _kb(inp) or "", "modo_nome": r.get("activationMode") or "",
                                       "multiTap": r.get("multiTap")}
    return out


# ---------------------------------------------------------------- scancodes (teclado US/ABNT: posição física)

SC = {"escape": 0x01, "1": 0x02, "2": 0x03, "3": 0x04, "4": 0x05, "5": 0x06, "6": 0x07, "7": 0x08, "8": 0x09, "9": 0x0A, "0": 0x0B,
      "minus": 0x0C, "equals": 0x0D, "backspace": 0x0E, "tab": 0x0F, "q": 0x10, "w": 0x11, "e": 0x12, "r": 0x13, "t": 0x14, "y": 0x15,
      "u": 0x16, "i": 0x17, "o": 0x18, "p": 0x19, "lbracket": 0x1A, "rbracket": 0x1B, "enter": 0x1C, "lctrl": 0x1D, "a": 0x1E, "s": 0x1F,
      "d": 0x20, "f": 0x21, "g": 0x22, "h": 0x23, "j": 0x24, "k": 0x25, "l": 0x26, "semicolon": 0x27, "apostrophe": 0x28, "grave": 0x29,
      "lshift": 0x2A, "backslash": 0x2B, "z": 0x2C, "x": 0x2D, "c": 0x2E, "v": 0x2F, "b": 0x30, "n": 0x31, "m": 0x32, "comma": 0x33,
      "period": 0x34, "slash": 0x35, "rshift": 0x36, "np_multiply": 0x37, "lalt": 0x38, "space": 0x39, "capslock": 0x3A,
      "f1": 0x3B, "f2": 0x3C, "f3": 0x3D, "f4": 0x3E, "f5": 0x3F, "f6": 0x40, "f7": 0x41, "f8": 0x42, "f9": 0x43, "f10": 0x44,
      "numlock": 0x45, "scrolllock": 0x46, "np_7": 0x47, "np_8": 0x48, "np_9": 0x49, "np_subtract": 0x4A, "np_4": 0x4B, "np_5": 0x4C,
      "np_6": 0x4D, "np_add": 0x4E, "np_1": 0x4F, "np_2": 0x50, "np_3": 0x51, "np_0": 0x52, "np_period": 0x53, "f11": 0x57, "f12": 0x58}
SC_EXT = {"np_enter": 0x1C, "rctrl": 0x1D, "np_divide": 0x35, "ralt": 0x38, "home": 0x47, "up": 0x48, "pgup": 0x49, "left": 0x4B,
          "right": 0x4D, "end": 0x4F, "down": 0x50, "pgdn": 0x51, "insert": 0x52, "delete": 0x53, "print": 0x37}
APELIDOS = {"esc": "escape", "return": "enter", "pageup": "pgup", "pagedown": "pgdn", "del": "delete", "ins": "insert",
            "leftalt": "lalt", "rightalt": "ralt", "np_lock": "numlock", "lwin": None, "rwin": None}
ROTULO = {"lalt": "Alt esq.", "ralt": "Alt dir.", "lctrl": "Ctrl esq.", "rctrl": "Ctrl dir.", "lshift": "Shift esq.", "rshift": "Shift dir.",
          "space": "Espaço", "enter": "Enter", "escape": "Esc", "backspace": "Backspace", "tab": "Tab", "pgup": "PgUp", "pgdn": "PgDn",
          "up": "↑", "down": "↓", "left": "←", "right": "→", "minus": "-", "equals": "=", "lbracket": "[", "rbracket": "]",
          "np_divide": "Num /", "np_multiply": "Num *", "np_add": "Num +", "np_subtract": "Num -", "np_period": "Num .",
          "np_enter": "Num Enter", "semicolon": ";", "apostrophe": "'", "grave": "`", "comma": ",", "period": ".", "slash": "/", "backslash": "\\"}


def _norm(k: str) -> str | None:
    k = k.strip().lower()
    return APELIDOS.get(k, k)


def teclas_de(texto: str) -> list[str] | None:
    """'lalt+n' -> ['lalt', 'n']; None se vazio, de mouse ou desconhecida."""
    if not texto or not texto.strip():
        return None
    partes = [_norm(p) for p in texto.split("+")]
    if any(p is None or (p not in SC and p not in SC_EXT) for p in partes):
        return None
    return partes


def rotulo(texto: str) -> str:
    ps = teclas_de(texto)
    if not ps:
        return ""
    return " + ".join(ROTULO.get(p, p.upper().replace("NP_", "Num ")) for p in ps)


# ---------------------------------------------------------------- envio (Windows)


def _sendinput():
    import ctypes
    from ctypes import wintypes
    ULONG_PTR = ctypes.c_size_t

    class KEYBDINPUT(ctypes.Structure):
        _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD), ("dwFlags", wintypes.DWORD),
                    ("time", wintypes.DWORD), ("dwExtraInfo", ULONG_PTR)]

    class MOUSEINPUT(ctypes.Structure):
        _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG), ("mouseData", wintypes.DWORD),
                    ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD), ("dwExtraInfo", ULONG_PTR)]

    class _U(ctypes.Union):
        _fields_ = [("ki", KEYBDINPUT), ("mi", MOUSEINPUT)]

    class INPUT(ctypes.Structure):
        _fields_ = [("type", wintypes.DWORD), ("u", _U)]

    user32 = ctypes.WinDLL("user32", use_last_error=True)

    def texto(t: str) -> None:  # digita caracteres (independe do layout do teclado)
        for ch in t:
            for fl in (0x0004, 0x0004 | 0x0002):  # UNICODE, UNICODE|KEYUP
                i = INPUT(type=1, u=_U(ki=KEYBDINPUT(0, ord(ch), fl, 0, 0)))
                user32.SendInput(1, ctypes.byref(i), ctypes.sizeof(INPUT))
            time.sleep(0.02)
    user32._texto = texto

    def tecla(nome: str, solta: bool) -> None:
        ext = nome in SC_EXT
        cod = SC_EXT[nome] if ext else SC[nome]
        fl = 0x0008 | (0x0001 if ext else 0) | (0x0002 if solta else 0)  # SCANCODE | EXTENDED | KEYUP
        i = INPUT(type=1, u=_U(ki=KEYBDINPUT(0, cod, fl, 0, 0)))
        user32.SendInput(1, ctypes.byref(i), ctypes.sizeof(INPUT))
    return tecla, user32


def _jogo_em_frente(user32) -> tuple[bool, int]:
    import ctypes
    from ctypes import wintypes
    hwnd = user32.GetForegroundWindow()
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    try:
        import psutil
        return psutil.Process(pid.value).name().lower() == "starcitizen.exe", hwnd
    except Exception:
        return False, hwnd


def _trazer_jogo(user32) -> bool:
    """Tenta pôr a janela do jogo na frente (o Windows às vezes recusa)."""
    import ctypes
    from ctypes import wintypes
    try:
        import psutil
        pids = {p.pid for p in psutil.process_iter(["name"]) if (p.info.get("name") or "").lower() == "starcitizen.exe"}
    except Exception:
        return False
    achada = []
    CB = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def cb(h, _):
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(h, ctypes.byref(pid))
        if pid.value in pids and user32.IsWindowVisible(h):
            achada.append(h)
            return False
        return True
    user32.EnumWindows(CB(cb), 0)
    if not achada:
        return False
    user32.keybd_event(0x12, 0, 0, 0)       # Alt: libera a troca de foco
    user32.keybd_event(0x12, 0, 2, 0)
    user32.ShowWindow(achada[0], 9)
    user32.SetForegroundWindow(achada[0])
    time.sleep(0.15)
    return _jogo_em_frente(user32)[0]


class Teclado:
    def __init__(self, pasta_jogo: Path | None):
        self.pasta = Path(pasta_jogo) if pasta_jogo else None
        self.padroes: dict = {}
        self.personal: dict = {}
        self.erro = ""
        self._marca = None
        self._trava = threading.Lock()

    # --- carregar
    def _arquivo_perfil(self) -> Path | None:
        return self.pasta / "user" / "client" / "0" / "Profiles" / "default" / "actionmaps.xml" if self.pasta else None

    def carregar(self) -> None:
        if not self.pasta:
            self.erro = "pasta do jogo desconhecida"
            return
        p4k = self.pasta / "Data.p4k"
        perfil = self._arquivo_perfil()
        try:
            marca = (p4k.stat().st_size, int(p4k.stat().st_mtime), perfil.stat().st_mtime if perfil.is_file() else 0)
        except OSError as e:
            self.erro = f"Data.p4k: {e}"
            marca = None
        if marca and marca == self._marca:
            return
        with self._trava:
            if marca:
                cache = pasta_dados() / f"teclas-{marca[0]}-{marca[1]}.json"
                try:
                    if cache.is_file():
                        self.padroes = json.loads(cache.read_text(encoding="utf-8"))
                    else:
                        self.padroes = ler_padroes(ler_do_p4k(p4k))
                        cache.write_text(json.dumps(self.padroes), encoding="utf-8")
                    self.erro = ""
                except Exception as e:
                    self.erro = f"padrões do jogo: {type(e).__name__}: {e}"[:300]
            try:
                self.personal = ler_personalizadas(perfil.read_bytes()) if perfil and perfil.is_file() else {}
            except Exception as e:
                self.personal = {}
                self.erro = (self.erro + f" · actionmaps.xml: {e}")[:300]
            self._marca = marca
            if self.erro:
                try:
                    with open(pasta_dados() / "erro.log", "a", encoding="utf-8") as f:
                        f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} teclas: {self.erro}\n")
                except OSError:
                    pass
            print(f"Teclas do jogo: {len(self.padroes) - 1 if self.padroes else 0} padrão, {len(self.personal)} personalizadas"
                  + (f"  (aviso: {self.erro})" if self.erro else ""))

    # --- consulta
    def ligacao(self, acao: str) -> dict | None:
        self.carregar()
        p = self.padroes.get(acao) or {}
        r = self.personal.get(acao)
        tecla = r["tecla"] if r else p.get("tecla", "")
        modo = dict(p.get("modo") or {})
        if r and r.get("modo_nome"):
            modo = dict((self.padroes.get("__modos__") or {}).get(r["modo_nome"], modo))
        if r and r.get("multiTap"):
            modo["multiTap"] = r["multiTap"]
        if not p and not r:
            return None
        return {"tecla": tecla, "teclas": teclas_de(tecla), "rotulo": rotulo(tecla), "modo": modo,
                "personalizada": bool(r), "modo_nome": (r or {}).get("modo_nome") or p.get("modo_nome", "")}

    def mapa_rotulos(self, acoes) -> dict:
        out = {}
        for a in acoes:
            b = self.ligacao(a.split("@")[0])  # "acao@variante" usa a tecla da ação base
            if b and b["teclas"]:
                seg = _duracao(b["modo"])
                dica = " (segurar)" if seg >= 0.4 else " (2 toques)" if str(b["modo"].get("multiTap", "1")) == "2" else ""
                out[a] = b["rotulo"] + dica
            elif a.startswith("emote_"):
                out[a] = "chat /" + a[6:]
        return out

    # --- enviar
    def acionar(self, acao: str, segurar_ms: int | None = None, trazer: bool = True) -> dict:
        if sys.platform != "win32":
            return {"status": "SEM_TECLADO", "detalhe": "só funciona no Windows"}
        b = self.ligacao(acao)
        if acao.startswith("emote_") and not (b and b["teclas"]):
            return self._emote_chat(acao[6:])
        if b is None:
            return {"status": "DESCONHECIDA", "detalhe": "ação não existe no perfil de teclas do jogo"}
        if not b["teclas"]:
            return {"status": "SEM_TECLA", "detalhe": "essa ação não tem tecla no teclado (configure no jogo: Opções > Teclas)"}
        tecla, user32 = _sendinput()
        frente, _ = _jogo_em_frente(user32)
        if not frente and (not trazer or not _trazer_jogo(user32)):
            return {"status": "JOGO_FORA_DE_FOCO", "detalhe": "deixe a janela do Star Citizen em primeiro plano"}
        dur = segurar_ms / 1000 if segurar_ms else _duracao(b["modo"])
        vezes = 2 if str(b["modo"].get("multiTap", "1")) == "2" else 1
        *mods, principal = b["teclas"]
        for _ in range(vezes):
            for m in mods:
                tecla(m, False)
            time.sleep(0.03)
            tecla(principal, False)
            time.sleep(max(0.05, dur))
            tecla(principal, True)
            time.sleep(0.02)
            for m in reversed(mods):
                tecla(m, True)
            time.sleep(0.06)
        return {"status": "OK", "via": "teclado", "tecla": b["rotulo"], "segurou_s": round(dur, 2)}


def _emote_chat_impl(self, nome: str) -> dict:
    """Emote sem tecla: abre o chat (Enter), digita /nome e envia (Enter)."""
    tecla, user32 = _sendinput()
    if not _jogo_em_frente(user32)[0] and not _trazer_jogo(user32):
        return {"status": "JOGO_FORA_DE_FOCO", "detalhe": "deixe a janela do Star Citizen em primeiro plano"}
    for solta in (False, True):
        tecla("enter", solta); time.sleep(0.05)
    time.sleep(0.35)  # chat abrindo
    user32._texto("/" + nome)
    time.sleep(0.1)
    for solta in (False, True):
        tecla("enter", solta); time.sleep(0.05)
    return {"status": "OK", "via": "teclado", "tecla": f"chat /{nome}", "segurou_s": 0}


Teclado._emote_chat = _emote_chat_impl


def _duracao(modo: dict) -> float:
    """Quanto tempo segurar a tecla para o modo de ativação do jogo disparar."""
    try:
        espera = float(modo.get("holdTriggerDelay") or 0)
    except ValueError:
        espera = 0.0
    if str(modo.get("onHold", "0")) == "1" and espera > 0:
        return espera + 0.15
    try:
        limite = float(modo.get("pressTriggerThreshold") or -1)
    except ValueError:
        limite = -1
    if limite > 0:
        return limite + 0.15
    return 0.06
