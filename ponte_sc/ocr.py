"""Leitor de assinatura de mineração por OCR (inspirado no OCRX, de PetitCastor, licença MIT).

Só tira print de um pedaço da tela e passa pelo OCR que já vem no Windows
(Windows.Media.Ocr). Não lê nem mexe na memória do jogo.

Dependências opcionais (sem elas o app funciona e a busca manual continua):
  mss, Pillow, winrt-Windows.Media.Ocr (+ Graphics.Imaging, Storage.Streams, Foundation, Globalization)
"""
from __future__ import annotations

import asyncio
import io
import json
import re
import sys
import threading
import time
from pathlib import Path

from .caminhos import ler_config, salvar_config
from .fala_minerio import FalaMinerio

WEB = Path(__file__).resolve().parent / "web"
INTERVALO = 0.7               # segundos entre leituras
VALIDADE = 20                 # segundos que a última assinatura continua na tela
# % da tela (vale para qualquer resolução): faixa vertical no meio, do centro para cima,
# onde o número da assinatura costuma aparecer
REGIAO_PADRAO = {"x": 42.0, "y": 10.0, "w": 16.0, "h": 42.0}
_PADRAO_ANTIGO = {"x": 30.0, "y": 25.0, "w": 40.0, "h": 45.0}
NUM = re.compile(r"(?<![\d.,])(\d{1,3}[.,\s]?\d{3})(?![\d])")
# o mesmo número com erros comuns do OCR: espaço depois da vírgula e zero lido como letra (3, 2OO)
NUM_TORTO = re.compile(r"(?<![\w.,])(\d{1,3}) ?[.,] ?([\dOoQ]{3})(?![\dOoQ])")
MAX_PIXELS = 5_000_000        # teto da imagem ampliada, para áreas grandes não pesarem


def _bases() -> list[tuple[int, int, int]]:
    """(base, min, max) de assinaturas.json: rochas, gemas, salvage e destroços."""
    try:
        d = json.loads((WEB / "dados" / "assinaturas.json").read_text(encoding="utf-8"))
        out = [(g["base"], d[t]["min"], d[t]["max"]) for t in ("nave", "roc", "mao", "salvage") if t in d
               for g in d[t]["grupos"]]
        return out + [(x["v"], 1, 1) for x in d.get("destrocos", [])]
    except (OSError, ValueError, KeyError):
        return []


def casar(v: int) -> list[dict]:
    """O que a assinatura pode ser: [{"tipo": nave|roc|mao|salvage|destroco, "id", "nome", "qtd"}]."""
    try:
        d = json.loads((WEB / "dados" / "assinaturas.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    pt, out = d.get("pt") or {}, []
    for t in ("nave", "roc", "mao", "salvage"):
        c = d.get(t)
        if not c:
            continue
        for g in c.get("grupos", []):
            if v % g["base"] == 0 and c["min"] <= v // g["base"] <= c["max"]:
                nome = {"nave": " / ".join(pt.get(m, m) for m in g["minerios"][:2]), "salvage": "Salvage",
                        "roc": "Gema de ROC", "mao": "Gema de mão"}[t]
                out.append({"tipo": t, "id": g["minerios"][0] if t == "nave" else t, "nome": nome, "qtd": v // g["base"]})
    out += [{"tipo": "destroco", "id": "destroco", "nome": x["nome"], "qtd": 1} for x in d.get("destrocos", []) if x.get("v") == v]
    return out


def resumo(v: int) -> list[str]:
    """Texto curto de cada possibilidade, em português: ['Quantainium ×2', ...]."""
    out = []
    for c in casar(v):
        if c["tipo"] == "salvage":
            out.append(f'Salvage: {c["qtd"]} peça' + ("s" if c["qtd"] > 1 else ""))
        elif c["tipo"] == "destroco":
            out.append(c["nome"])
        else:
            out.append(f'{c["nome"]} ×{c["qtd"]}')
    return out


def numeros(texto: str) -> list[int]:
    out = []
    for m in NUM.finditer(texto):
        v = int(re.sub(r"\D", "", m.group(1)))
        if 1000 <= v <= 199999 and v not in out:
            out.append(v)
    for m in NUM_TORTO.finditer(texto):
        v = int(m.group(1) + re.sub(r"\D", "0", m.group(2)))
        if 1000 <= v <= 199999 and v not in out:
            out.append(v)
    # o ícone de local da etiqueta às vezes vira um 9 colado no número: 93,200 = 3,200. A leitura sem o 9 vem
    # primeiro: uma assinatura real acima de 90 mil pediria mais de 20 gemas juntas
    for m in re.finditer(r"(?<![\w.,])9(\d{1,2})[.,](\d{3})(?!\d)", texto):
        v = int(m.group(1) + m.group(2))
        if v >= 1000 and v not in out:
            out.insert(0, v)
    return out


def janela_em_frente() -> dict | None:
    """Parte útil da janela em primeiro plano (sem a barra de título), em pixels da tela."""
    if sys.platform != "win32":
        return None
    try:
        import ctypes
        from ctypes import wintypes
        u, r, p = ctypes.windll.user32, wintypes.RECT(), wintypes.POINT(0, 0)
        h = u.GetForegroundWindow()
        if u.GetClientRect(h, ctypes.byref(r)) and u.ClientToScreen(h, ctypes.byref(p)) and r.right > 300:
            return {"left": p.x, "top": p.y, "width": r.right, "height": r.bottom}
    except Exception:
        pass
    return None


class LeitorAssinatura:
    CHAVE = "ocr"                 # onde a região fica salva no config.json
    PADRAO = REGIAO_PADRAO
    INTERVALO = INTERVALO

    def __init__(self):
        cfg = ler_config().get(self.CHAVE) or {}
        salva = cfg.get("regiao") or {}
        if salva == _PADRAO_ANTIGO:   # quem nunca mexeu na área ganha o novo padrão
            salva = {}
        self.regiao = {**self.PADRAO, **salva}
        self.monitor = int(cfg.get("monitor") or 1)
        self.erro = ""
        self.texto = ""
        self.lidos: list[int] = []
        self.valor: int | None = None
        self.quando = 0.0
        self.leituras = 0
        self._fala = FalaMinerio()
        self._vez = False             # qual é a segunda tentativa desta leitura
        self._bases = _bases()
        self._trava = threading.Lock()
        self._motor = None
        self.disponivel, self.falta = self._checar()

    # ---------- dependências
    @staticmethod
    def _checar() -> tuple[bool, str]:
        falta = []
        for mod, pacote in (("mss", "mss"), ("PIL", "Pillow"),
                            ("winrt.windows.media.ocr", "winrt-Windows.Media.Ocr"),
                            ("winrt.windows.graphics.imaging", "winrt-Windows.Graphics.Imaging"),
                            ("winrt.windows.storage.streams", "winrt-Windows.Storage.Streams")):
            try:
                __import__(mod)
            except Exception:
                falta.append(pacote)
        return (not falta, ", ".join(falta))

    # ---------- configuração
    def configurar(self, ativo=None, regiao=None, monitor=None) -> None:
        with self._trava:
            if regiao:
                r = {k: max(0.0, min(100.0, float(regiao.get(k, self.regiao[k])))) for k in "xywh"}
                r["w"] = max(2.0, min(r["w"], 100 - r["x"]))
                r["h"] = max(2.0, min(r["h"], 100 - r["y"]))
                self.regiao = r
            if monitor is not None:
                self.monitor = max(1, int(monitor))
            cfg = ler_config()
            cfg[self.CHAVE] = {"regiao": self.regiao, "monitor": self.monitor}
            salvar_config(cfg)
        if ativo is not None:   # um só interruptor: liga/desliga o Scanner (mineração + nomes)
            parte = "minerio" if self.CHAVE == LeitorAssinatura.CHAVE else "nomes"
            scanner().configurar(ativo=bool(ativo), **({parte: True} if ativo else {}))

    @property
    def ativo(self) -> bool:
        """Lendo agora = Scanner ligado e esta parte (mineração ou nomes) marcada."""
        sc = scanner()
        return sc.ativo and sc.parte(self.CHAVE)

    def estado(self) -> dict:
        valido = self.valor is not None and time.time() - self.quando < VALIDADE
        return {"disponivel": self.disponivel, "falta": self.falta, "ativo": self.ativo, "erro": self.erro,
                "regiao": self.regiao, "monitor": self.monitor, "texto": self.texto[-200:], "lidos": self.lidos,
                "valor": self.valor if valido else None, "idade": round(time.time() - self.quando, 1) if valido else None,
                "leituras": self.leituras}

    # ---------- captura
    def _tela(self, sct) -> dict:
        """Onde o jogo está: a janela dele, se está na frente; senão, o monitor escolhido nos ajustes."""
        mons = sct.monitors
        return (jogo_em_frente() and janela_em_frente()) or (mons[self.monitor] if self.monitor < len(mons) else mons[1])

    def _caixa(self, sct) -> dict:
        m = self._tela(sct)
        r = self.regiao
        return {"left": m["left"] + int(m["width"] * r["x"] / 100), "top": m["top"] + int(m["height"] * r["y"] / 100),
                "width": max(8, int(m["width"] * r["w"] / 100)), "height": max(8, int(m["height"] * r["h"] / 100))}

    def _print(self, inteira=False):
        import mss
        from PIL import Image
        with mss.mss() as sct:
            s = sct.grab(self._tela(sct) if inteira else self._caixa(sct))
            return Image.frombytes("RGB", s.size, s.rgb)

    def imagem(self, inteira: bool) -> bytes:
        """JPEG da tela inteira (para escolher a área) ou PNG do recorte (prévia)."""
        img = self._print(inteira)
        buf = io.BytesIO()
        if inteira:
            img.thumbnail((1280, 1280))
            img.save(buf, "JPEG", quality=70)
        else:
            img.save(buf, "PNG")
        return buf.getvalue()

    # ---------- OCR do Windows
    def _preparar(self, img):
        from PIL import ImageOps
        g = ImageOps.grayscale(img)
        esc = 3 if g.height < 200 else 2 if g.height < 500 else 1
        if esc > 1:
            g = g.resize((g.width * esc, g.height * esc))
        return ImageOps.autocontrast(g)

    async def _ler(self, img) -> str:
        from winrt.windows.graphics.imaging import BitmapPixelFormat, SoftwareBitmap
        from winrt.windows.media.ocr import OcrEngine
        from winrt.windows.storage.streams import DataWriter
        if self._motor is None:
            self._motor = OcrEngine.try_create_from_user_profile_languages()
            if self._motor is None:
                from winrt.windows.globalization import Language
                self._motor = OcrEngine.try_create_from_language(Language("en-US"))
            if self._motor is None:
                raise RuntimeError("Windows sem idioma de OCR instalado (Configurações > Hora e idioma > Idioma)")
        try:
            lim = int(OcrEngine.max_image_dimension)
        except Exception:
            lim = 2600
        if max(img.size) > lim:
            img = img.copy()
            img.thumbnail((lim, lim))
        rgba = img.convert("RGBA")
        r, g, b, a = rgba.split()
        from PIL import Image
        bgra = Image.merge("RGBA", (b, g, r, a)).tobytes()
        w = DataWriter()
        w.write_bytes(bgra)
        bmp = SoftwareBitmap.create_copy_from_buffer(w.detach_buffer(), BitmapPixelFormat.BGRA8, rgba.width, rgba.height)
        res = await self._motor.recognize_async(bmp)
        linhas, palavras = [], []
        for l in res.lines:
            ws = [w.bounding_rect for w in l.words]
            palavras.append([(w.text, w.bounding_rect.x, w.bounding_rect.y, w.bounding_rect.width, w.bounding_rect.height)
                             for w in l.words])
            if ws:
                x0, y0 = min(r.x for r in ws), min(r.y for r in ws)
                x1, y1 = max(r.x + r.width for r in ws), max(r.y + r.height for r in ws)
                linhas.append((l.text, x0, y0, x1 - x0, y1 - y0))
        self.linhas = linhas      # texto e caixa de cada linha (para saber o que está embaixo de quê)
        self.palavras = palavras  # [[(palavra, x, y, w, h)] por linha]
        return " | ".join(l.text for l in res.lines)

    @staticmethod
    def _realcar(img, jeito: str):
        """O número é branco sobre uma etiqueta da cor do HUD, às vezes com céu claro atrás. Em cinza comum os
        três ficam parecidos. "branco" usa o menor valor entre R, G e B: só o que é branco continua claro."""
        from PIL import Image, ImageChops, ImageOps
        if jeito.startswith("branco"):
            r, g, b = img.convert("RGB").split()
            c = ImageChops.darker(ImageChops.darker(r, g), b)
        else:
            c = ImageOps.grayscale(img)
        esc = max(1.0, min(int(jeito[-1]), (MAX_PIXELS / (c.width * c.height)) ** .5))
        return ImageOps.autocontrast(c.resize((int(c.width * esc), int(c.height * esc)), Image.BICUBIC))

    def ler_imagem(self, img, leve: bool = False) -> str:
        """Lê o branco; se não achar um número de minério, tenta mais um jeito, que muda a cada vez."""
        txt = asyncio.run(self._ler(self._realcar(img, "branco2")))
        if leve or self._escolher(numeros(txt)) is not None:
            return txt
        self._vez = not self._vez
        return txt + " || " + asyncio.run(self._ler(self._realcar(img, "cinza3" if self._vez else "branco3")))

    def ler_uma(self) -> str:
        return self.ler_imagem(self._print(), scanner().leve)

    def _escolher(self, nums: list[int]) -> int | None:
        for v in nums:
            for base, mn, mx in self._bases:
                if v % base == 0 and mn <= v // base <= mx:
                    return v
        return None

    def _processar(self, txt: str) -> None:
        self.lidos = numeros(txt)
        v = self._escolher(self.lidos)
        if v is not None:
            agora = time.time()
            # aviso na tela do jogo: valor novo, ou o mesmo depois de 5 s sem ver (olhou outra rocha e voltou)
            novo = v != self.valor or agora - self.quando > 5
            self.valor, self.quando = v, agora
            self._avisar(v, manter=not novo)     # fica na tela enquanto o número é visto, e mais sobrepor_s depois
            if novo:
                self._guardar(v)
            self._falar(v)

    def _guardar(self, v: int) -> None:
        """Histórico de minérios por lugar (aba Scanner › Minérios escaneados)."""
        try:
            from . import achados
            onde = self.onde() if getattr(self, "onde", None) else None
            achados.registrar(v, casar(v), onde)
        except Exception:
            pass

    def _falar(self, v: int) -> None:
        # só fala quando há uma possibilidade só; as gemas repetem os números do salvage, então ficam só na tela
        if scanner().falar and len(c := casar(v)) == 1:
            self._fala.visto(c[0]["id"], v)

    def _avisar(self, v: int, manter: bool = False) -> None:
        sc = scanner()
        if not sc.sobrepor:
            return
        r = resumo(v)
        if r:
            from .sobreposicao import sobreposicao
            # sem o número da assinatura no aviso: o próprio leitor não pode reler o aviso como rocha
            sobreposicao().mostrar(r[0], " ou ".join(r[1:3]) and "ou " + " ou ".join(r[1:3]), sc.sobrepor_s, self.monitor, manter)

    def passo(self) -> None:
        """Uma leitura (chamada pelo laço do Scanner)."""
        try:
            txt = self.ler_uma()
            self.texto, self.erro = txt, ""
            self.leituras += 1
            self._processar(txt)
        except Exception as e:
            self.erro = f"{type(e).__name__}: {e}"[:300]


_LEITOR: LeitorAssinatura | None = None


def leitor() -> LeitorAssinatura:
    global _LEITOR
    if _LEITOR is None:
        _LEITOR = LeitorAssinatura()
    return _LEITOR


# ---------------------------------------------------------------- nomes de jogadores na tela
# Palavras do HUD que não são nomes (a RSI confirma o resto: nome que não existe lá é descartado)
PALAVRAS_HUD = {w.lower() for w in """HOSTILE FRIENDLY NEUTRAL PARTY TARGET TARGETED LOCKED DISTANCE SPEED SCU CRIMESTAT
ARMISTICE MONITORED SPACE PRESS HOLD INTERACT ENTER EXIT USE OPEN CLOSE LOOT CARRY STORE EQUIP PILOT SEAT
ALLY ENEMY UNKNOWN CONTACT CONTACTS SHIELD SHIELDS HULL POWER WEAPONS QUANTUM SCAN SCANNING PING RANGE
OXYGEN HEALTH AMMO RELOAD MOBIGLAS HELMET FUEL BOOST CRUISE NAV SCM MASTER MODE TURRET TURRETS GUN GUNS
LIGHT LIGHTS ESP CPLD DECPLD H-FUEL Q-FUEL HFUEL QFUEL DECOY NOISE GIMBAL GROUP OUTPUT OFFLINE BATTERY
LOCK VTOL GEAR GSAF VEL VELLIM COOLER COOLERS RADAR MISSILE MISSILES TORPEDO READY MOVE LATERAL VIEW
MINING SALVAGE COMMS ATC HANGAR STATION DERELICT WRECK BEACON MARKER WAYPOINT CARGO""".split()}
RE_NOME = re.compile(r"^[A-Za-z0-9_-]{3,60}$")
# identificador de nave vazia (ex.: GJ-2792-UM) e de torreta/objeto (ex.: AAT-34); o OCR às vezes troca O/0 e I/1
RE_ID_NAVE = re.compile(r"^[A-Z0-9]{2,3}-[0-9OIL]{2,5}(-[A-Z0-9]{1,3})?$", re.I)
RE_DIST = re.compile(r"^\d{1,5}(?:[.,]\d{1,3})?(?:km|krn|kn|rn|m|mi)$", re.I)   # 4.7km, 850m (o OCR às vezes lê "krn")
_PONTA = ".,:;'\"()*·•[]{}<>|!?"


def _limpo(t: str) -> str:
    return t.strip(_PONTA + " ")


def eh_distancia(t: str) -> bool:
    return bool(RE_DIST.match(re.sub(r"\s+", "", t or "")))


RE_ROMANO = re.compile(r"^[IVXLivxl]{1,5}$")


def nome_valido(tok: str | None) -> bool:
    """Formato de handle da RSI: 3 a 60 letras/números/_/-, com pelo menos uma letra.
    Fora: palavras do HUD, IDs de nave, distâncias, números com unidade, algarismos romanos
    (Pyro IV) e siglas de 3 letras maiúsculas (ORG, QED, NPC...)."""
    return bool(tok and RE_NOME.match(tok) and re.search(r"[A-Za-z]", tok)
                and tok.lower() not in PALAVRAS_HUD and not RE_ID_NAVE.match(tok)
                and not eh_distancia(tok) and not re.fullmatch(r"[\d.,%]+[a-zA-Z]{0,3}", tok)
                and not RE_ROMANO.match(tok) and not re.fullmatch(r"[A-Z]{3}", tok)
                and not re.fullmatch(r"(.)\1+", tok))


def chave(t: str) -> str:
    """Forma 'canônica' para comparar leituras do OCR (ignora O/0, I/L/1, _ e espaço)."""
    t = re.sub(r"[\s_.\-]+", "", t.upper())
    return t.replace("O", "0").replace("I", "1").replace("L", "1").replace("|", "1")


# ---------------------------------------------------------------- o que nunca é jogador
# Textos fixos da tela (UNKNOWN...), planetas, luas, estações, cidades, lojas. Vem de
# web/dados/exclusoes-ocr.json + lugares de web/dados/lojas.json + o que você marcou como
# "não é jogador" (config.json "ocr_ignorar"). A comparação usa chave(): ignora O/0, I/L/1, _ e espaço.
_EXC: dict | None = None


def _kx(t: str) -> str:
    """chave() + confusões típicas do OCR em letras (VV->W, RN->M), só para comparar com as exclusões."""
    return chave(t).replace("VV", "W").replace("RN", "M")


def _exclusoes() -> dict:
    global _EXC
    if _EXC is not None:
        return _EXC
    pal: dict[str, str] = {}     # chave de UMA palavra -> motivo
    frase: dict[str, str] = {}   # chave do nome inteiro (várias palavras juntas) -> motivo

    def add(texto, motivo):
        texto = str(texto or "").strip()
        if len(re.sub(r"[^A-Za-z0-9]", "", texto)) < 3:
            return
        frase.setdefault(_kx(texto), motivo)
        for w in re.split(r"[\s_\-&']+", texto):
            if len(w) >= 3 and not w.isdigit():
                pal.setdefault(_kx(w), motivo)
    for w in PALAVRAS_HUD:
        add(w, "texto do HUD")
    try:
        d = json.loads((WEB / "dados" / "exclusoes-ocr.json").read_text(encoding="utf-8"))
        for w in d.get("hud", []):
            add(w, "texto do HUD")
        for w in d.get("locais", []):
            add(w, "nome de lugar")
    except (OSError, ValueError):
        pass
    try:
        d = json.loads((WEB / "dados" / "lojas.json").read_text(encoding="utf-8"))
        for campos in (d.get("terminais") or {}).values():
            for c in campos[1:]:        # cidade, sistema, planeta, lua
                add(c, "nome de lugar")
            if campos:                   # nome da loja: só o nome inteiro
                k = _kx(campos[0])
                if len(k) >= 4:
                    frase.setdefault(k, "nome de loja")
    except (OSError, ValueError, AttributeError):
        pass
    for k in ler_config().get("ocr_ignorar") or []:
        frase[_kx(str(k))] = "você marcou: não é jogador"
    _EXC = {"pal": pal, "frase": frase, "longas": [k for k in pal if len(k) >= 6]}
    return _EXC


def ignorar(texto: str) -> None:
    """Marca um texto lido como 'não é jogador' para sempre (guardado no config.json)."""
    global _EXC
    k = chave(texto)
    if len(k) < 3:
        return
    cfg = ler_config()
    lst = [x for x in (cfg.get("ocr_ignorar") or []) if x != k]
    lst.append(k)
    cfg["ocr_ignorar"] = lst[-500:]
    salvar_config(cfg)
    _EXC = None


def _quase(a: str, b: str) -> bool:
    """Diferença de no máximo 1 letra (erro comum do OCR: UNKNOVVN, DAYMAP...)."""
    if abs(len(a) - len(b)) > 1 or a == b:
        return a == b
    if len(a) > len(b):
        a, b = b, a
    i = j = dif = 0
    while i < len(a) and j < len(b):
        if a[i] != b[j]:
            dif += 1
            if dif > 1:
                return False
            if len(a) == len(b):
                i += 1
            j += 1
        else:
            i += 1
            j += 1
    return dif + (len(b) - j) + (len(a) - i) <= 1


def excluido(partes: list[str]) -> str | None:
    """Motivo para NÃO tratar as palavras lidas como nome de jogador (ou None)."""
    e = _exclusoes()
    k = _kx("".join(partes))
    if k in e["frase"]:
        return e["frase"][k]
    for p in partes:
        kp = _kx(p)
        if kp in e["pal"]:
            return e["pal"][kp]
        if len(kp) >= 6:
            for x in e["longas"]:
                if _quase(kp, x):
                    return e["pal"][x] + " (parecido)"
    return None


def variantes(partes: list[str]) -> list[str]:
    """Grafias possíveis de um nome lido pelo OCR. O jogo usa _ e - nos nomes; o OCR costuma trocar
    _ por espaço, O por 0 e I/l por 1. A primeira é a leitura literal."""
    if len(partes) == 1:
        bases = [partes[0]]
    else:
        bases = ["_".join(partes), "".join(partes), "-".join(partes)]
    out: list[str] = []

    def add(v):
        if v not in out and nome_valido(v):
            out.append(v)
    for b in bases:
        add(b)
    for b in bases:
        # 0 no meio de letras vira O (NEK01103 -> NEKO1103); O colado em número vira 0
        add(re.sub(r"(?<=[A-Za-z])0(?=[0-9]|$)", "O", b))
        add(re.sub(r"(?<=[A-Za-z])0", "O", b))
        add(re.sub(r"(?<=[0-9])[Oo]|[Oo](?=[0-9])", "0", b))
        add(re.sub(r"(?<=[0-9])[Il|]|[Il|](?=[0-9])", "1", b))
        add(re.sub(r"(?<=[A-Za-z])1(?=[A-Za-z])", "I", b))
    return out[:6]


def _juntar_caixas(ws):
    x0 = min(w[1] for w in ws); y0 = min(w[2] for w in ws)
    x1 = max(w[1] + w[3] for w in ws); y1 = max(w[2] + w[4] for w in ws)
    return x0, y0, x1 - x0, y1 - y0


def _distancias(palavras: list) -> list:
    """Caixas das distâncias (ex.: '4.7km', '4.7 km', '850m') em qualquer lugar da tela."""
    out = []
    for ws in palavras:
        for i in range(len(ws)):
            for n in (1, 2):
                grupo = ws[i:i + n]
                if len(grupo) == n and eh_distancia("".join(_limpo(w[0]) for w in grupo)):
                    out.append(_juntar_caixas(grupo))
    return out


def _de_linhas(linhas: list) -> list:
    """Compatibilidade: quando só há linhas (sem palavras), trata cada linha como uma palavra por token."""
    pal = []
    for t, x, y, w, h in linhas:
        toks = [k for k in re.split(r"\s+", t) if k]
        if not toks:
            continue
        lw = w / max(1, len(t))
        pos, ws = 0, []
        for k in toks:
            p = t.find(k, pos)
            ws.append((k, x + p * lw, y, len(k) * lw, h))
            pos = p + len(k)
        pal.append(ws)
    return pal


def candidatos(palavras: list, descartes: list | None = None) -> list[tuple[str, list[str]]]:
    """Nome de jogador = 1 a 3 palavras coladas (o OCR às vezes separa COWS_GEPARD em 'COWS GEPARD')
    com a distância logo embaixo (ex.: 2.3km), como a etiqueta que o jogo põe sobre jogadores.
    palavras: [[(texto, x, y, w, h)] por linha]. Devolve [(rótulo lido, [grafias a tentar])]."""
    dists = _distancias(palavras)
    out, vistos = [], set()
    for ws in palavras:
        ws = [(_limpo(w[0]),) + tuple(w[1:]) for w in ws]
        ws = [w for w in ws if w[0]]
        usados = set()
        for i in range(len(ws)):
            for n in (3, 2, 1):            # prefere o grupo maior que ainda forma nome
                grupo = ws[i:i + n]
                if len(grupo) < n or any(j in usados for j in range(i, i + n)):
                    continue
                if n > 1 and any(grupo[k + 1][1] - (grupo[k][1] + grupo[k][3]) > grupo[k][4] * 1.2 for k in range(n - 1)):
                    continue               # palavras longe uma da outra: não é o mesmo nome
                partes = [g[0] for g in grupo]
                if any(p.lower() in PALAVRAS_HUD or eh_distancia(p) for p in partes):
                    continue
                vs = variantes(partes)
                if not vs:
                    continue
                motivo = excluido(partes)
                if motivo:
                    if descartes is not None and n == 1:
                        descartes.append({"texto": " ".join(partes), "motivo": motivo})
                    if _kx("".join(partes)) in _exclusoes()["frase"]:
                        usados.update(range(i, i + n))   # o nome inteiro é conhecido: não testa pedaços
                        break
                    continue
                x, y, w, h = _juntar_caixas(grupo)
                cx = x + w / 2
                tem = any(y + h * 0.4 < y2 < y + h * 3.2 and abs((x2 + w2 / 2) - cx) < max(w, w2) * 0.8
                          for x2, y2, w2, h2 in dists)
                rot = " ".join(partes)
                if not tem:
                    if descartes is not None and n == 1 and len(ws) == 1:
                        descartes.append({"texto": rot, "motivo": "sem distância embaixo"})
                    continue
                k = chave(vs[0])
                if k not in vistos:
                    vistos.add(k)
                    out.append((rot, vs))
                usados.update(range(i, i + n))
                break
    return out


class LeitorNomes(LeitorAssinatura):
    """Lê nomes de jogadores perto da mira e confirma cada um na página pública da RSI."""
    CHAVE = "ocr_nomes"
    PADRAO = {"x": 30.0, "y": 20.0, "w": 40.0, "h": 45.0}   # em volta e acima da mira
    INTERVALO = 1.0
    CONSULTAS_POR_MIN = 6

    def __init__(self):
        super().__init__()
        self.onde = None             # função que diz o lugar atual (do Game.log)
        self.ultimo: dict | None = None   # {"handle", "quando"}
        self.recentes: list[dict] = []
        self._antes: set[str] = set()
        self._fila: list[tuple[str, list[str]]] = []
        self._consultas: list[float] = []
        self._vistos_agora: dict[str, str] = {}   # chave do nome -> handle ("" = não existe)
        self.descartes: list[dict] = []
        self.palavras: list = []
        self._limpar_vistos()

    def _limpar_vistos(self) -> None:
        """Tira da lista de vistos o que o OCR registrou antes e hoje sabemos que não é jogador
        (UNKNOWN, planetas, luas...)."""
        try:
            from . import jogadores
            for j in jogadores.lista():
                if str(j.get("motivo", "")).startswith("lido na tela") and not j.get("marca") \
                        and excluido([j["handle"]]):
                    jogadores.remover(j["handle"])
        except Exception:
            pass

    def ignorar(self, texto: str) -> None:
        """Botão 'não é jogador': nunca mais trata esse texto como nome e tira das listas."""
        from . import jogadores
        ignorar(texto)
        k = chave(texto)
        self.recentes = [x for x in self.recentes if chave(x["handle"]) != k]
        if self.ultimo and chave(self.ultimo["handle"]) == k:
            self.ultimo = None
        self._fila = [x for x in self._fila if chave(x[1][0]) != k]
        try:
            j = next((x for x in jogadores.lista() if chave(x["handle"]) == k), None)
            if j and not j.get("marca"):
                jogadores.remover(j["handle"])
        except Exception:
            pass

    def estado(self) -> dict:
        e = super().estado()
        e.update({"ultimo": self.ultimo, "recentes": self.recentes[:8], "candidatos": self.lidos,
                  "fila": [r for r, _ in self._fila], "descartes": self.descartes[:12],
                  "linhas_ocr": [" ".join(w[0] for w in ws) for ws in self.palavras][:25]})
        for k in ("valor", "idade"):
            e.pop(k, None)
        return e

    # nomes de jogador costumam ser ciano/azul claro sobre casco cinza: lê também uma versão que
    # realça o ciano (G+B-R), além da cinza normal (que pega os vermelhos/brancos)
    def _escala(self, im):
        lim = 2400
        esc = max(1.0, min(3.0, lim / max(im.width, im.height)))
        return im.resize((int(im.width * esc), int(im.height * esc))) if esc > 1.01 else im

    def ler_uma(self) -> str:
        from PIL import Image, ImageChops, ImageOps
        img = self._print().convert("RGB")
        cinza = ImageOps.autocontrast(self._escala(ImageOps.grayscale(img)))
        r, g, b = img.split()
        gb = ImageChops.add(g, b, scale=2.0)
        ciano = ImageOps.autocontrast(self._escala(ImageChops.subtract(gb, r, scale=1.0, offset=0)), cutoff=1)
        txt1 = asyncio.run(self._ler(cinza))
        p1, l1 = self.palavras, self.linhas
        txt2 = asyncio.run(self._ler(ciano))
        self.palavras, self.linhas = p1 + self.palavras, l1 + self.linhas
        return txt1 + " || " + txt2

    def _descartar(self, texto, motivo):
        self.descartes = [d for d in self.descartes if d["texto"] != texto][:11]
        self.descartes.insert(0, {"texto": texto, "motivo": motivo, "quando": time.strftime("%H:%M:%S")})

    def _processar(self, txt: str) -> None:
        from . import jogadores
        desc: list = []
        pal = getattr(self, "palavras", None) or _de_linhas(getattr(self, "linhas", []))
        agora = candidatos(pal, desc)
        for d in desc[:3]:
            if len(d["texto"]) >= 4 and nome_valido(d["texto"]):
                self._descartar(d["texto"], d["motivo"])
        self.lidos = [r for r, _ in agora]
        # só vale se apareceu em duas leituras seguidas (evita erro de OCR de um quadro)
        chaves = {chave(vs[0]) for _, vs in agora}
        firmes = [(r, vs) for r, vs in agora if chave(vs[0]) in self._antes]
        self._antes = chaves
        for r, vs in firmes:
            k = chave(vs[0])
            ja = self._vistos_agora.get(k)       # já resolvido nesta sessão: não consulta de novo
            if ja is None:
                ja = jogadores.chave_ocr(k)      # ...nem em sessões anteriores (guardado no jogadores.json)
            if ja is not None:
                self._vistos_agora[k] = ja
                if ja:
                    self._registrar(ja, jogadores.em_cache(ja) or {"ok": True})
                continue
            if all(chave(x[1][0]) != k for x in self._fila):
                self._fila.append((r, vs))
        # consulta a RSI sem exagero: cada grafia só uma vez na vida (resultado fica guardado)
        self._consultas = [t for t in self._consultas if time.time() - t < 60]
        while self._fila:
            rot, vs = self._fila[0]
            achou, tentou = None, []
            while vs:
                c = vs[0]
                guardado = jogadores.em_cache(c)
                if guardado is None and len(self._consultas) >= self.CONSULTAS_POR_MIN:
                    break                        # acabou a cota deste minuto
                vs.pop(0)
                tentou.append(c)
                if guardado is None:
                    self._consultas.append(time.time())
                r = guardado or jogadores.perfil(c, nunca_repetir=True)
                if r.get("ok") or "não encontrado" not in (r.get("erro") or ""):
                    achou = (c, r)
                    break
            if vs and not achou:
                break                            # continua as outras grafias no próximo minuto
            self._fila.pop(0)
            k = chave(tentou[0] if tentou else rot)
            self._vistos_agora[k] = ""
            if not achou:
                jogadores.guardar_chave_ocr(k, "")
                self._descartar(rot, "não existe na RSI (tentou: " + ", ".join(tentou) + ")")
                continue   # texto do HUD ou NPC
            c, r = achou
            h = (r.get("dados") or {}).get("handle") or c
            self._vistos_agora[k] = h
            if r.get("ok"):
                jogadores.guardar_chave_ocr(k, h)
            self._registrar(h, r)

    def _registrar(self, h, r):
        """Põe o jogador em 'vistos' (sem consultar nada). O mesmo nome entra no máximo a cada 5 min."""
        from . import jogadores
        if any(x["handle"].lower() == h.lower() and time.time() - x.get("_t", 0) < 300 for x in self.recentes):
            return
        quando = time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime())
        onde = None
        try:
            onde = self.onde() if self.onde else None
        except Exception:
            pass
        jogadores.visto(h, quando, "lido na tela (OCR)" + ("" if r.get("ok") else " · sem confirmar na RSI"), onde)
        self.ultimo = {"handle": h, "quando": quando, "confirmado": bool(r.get("ok")), "_t": time.time()}
        self.recentes = [x for x in self.recentes if x["handle"].lower() != h.lower()]
        self.recentes.insert(0, self.ultimo)


_NOMES: LeitorNomes | None = None


def leitor_nomes() -> LeitorNomes:
    global _NOMES
    if _NOMES is None:
        _NOMES = LeitorNomes()
    return _NOMES


# ---------------------------------------------------------------- Scanner: um só interruptor
def jogo_em_frente() -> bool:
    """True se a janela em primeiro plano é o StarCitizen.exe (fora do Windows: sempre True)."""
    import sys
    if sys.platform != "win32":
        return True
    try:
        import ctypes
        from ctypes import wintypes
        u = ctypes.windll.user32
        pid = wintypes.DWORD()
        u.GetWindowThreadProcessId(u.GetForegroundWindow(), ctypes.byref(pid))
        if pid.value == _FRENTE[0]:
            return _FRENTE[1]
        import psutil
        r = psutil.Process(pid.value).name().lower() == "starcitizen.exe"
        _FRENTE[:] = [pid.value, r]
        return r
    except Exception:
        return True


_FRENTE: list = [0, False]


class Scanner:
    """Liga uma vez e fica lendo as duas coisas no mesmo laço: número do scanner de mineração e
    nomes de jogadores. Um só thread, uma leitura de cada por volta. Lembra se estava ligado
    e volta ligado quando o app abre de novo.

    Custo: cada volta = 1 ou 2 OCR pequenos (mineração; só 1 no modo leve) + 2 OCR (nomes: cinza e ciano). O OCR do
    Windows leva poucas dezenas de ms em recortes desse tamanho, então fica ~5-10% de um núcleo.
    Para pesar menos: 'leve' alterna (uma volta mineração, a outra nomes) e 'so_jogo' pausa
    tudo quando o jogo não está na frente."""
    CHAVE = "scanner"
    INTERVALO = 0.8
    INTERVALO_LEVE = 0.6     # no modo leve cada parte lê a cada 2 voltas (~1,2 s)

    def __init__(self):
        c = ler_config().get(self.CHAVE) or {}
        self.minerio = bool(c.get("minerio", True))
        self.nomes = bool(c.get("nomes", True))
        self.leve = bool(c.get("leve", False))
        self.so_jogo = bool(c.get("so_jogo", True))
        self.sobrepor = bool(c.get("sobrepor", True))          # nome do minério ao lado da mira
        # segundos do aviso depois que o número some. Quem vem de versão antiga ("sobrepor_s") passa a pelo menos 8
        self.sobrepor_s = float(c.get("aviso_s") or max(8.0, float(c.get("sobrepor_s") or 0)))
        self.falar = bool(c.get("falar", True))                # voz com o nome do minério
        self.lembrar = bool(c.get("ligado", False))
        self.ativo = False
        self.pausado = ""
        self.voltas = 0
        self.ms = 0            # duração da última volta (ms)
        self._thread: threading.Thread | None = None
        self._trava = threading.Lock()

    def parte(self, chave_leitor: str) -> bool:
        return self.minerio if chave_leitor == LeitorAssinatura.CHAVE else self.nomes

    def disponivel(self) -> tuple[bool, str]:
        return LeitorAssinatura._checar()

    def configurar(self, ativo=None, minerio=None, nomes=None, leve=None, so_jogo=None,
                   sobrepor=None, sobrepor_s=None, falar=None) -> None:
        with self._trava:
            for k, v in (("minerio", minerio), ("nomes", nomes), ("leve", leve), ("so_jogo", so_jogo),
                         ("sobrepor", sobrepor), ("falar", falar)):
                if v is not None:
                    setattr(self, k, bool(v))
            if sobrepor_s is not None:
                self.sobrepor_s = max(1.0, min(15.0, float(sobrepor_s)))
            if ativo is not None:
                self.ativo = bool(ativo) and leitor().disponivel
                self.lembrar = self.ativo
            cfg = ler_config()
            cfg[self.CHAVE] = {"ligado": self.lembrar, "minerio": self.minerio, "nomes": self.nomes,
                               "leve": self.leve, "so_jogo": self.so_jogo, "sobrepor": self.sobrepor,
                               "aviso_s": self.sobrepor_s, "falar": self.falar}
            salvar_config(cfg)
            if self.ativo and not (self._thread and self._thread.is_alive()):
                self._thread = threading.Thread(target=self._laco, name="scanner", daemon=True)
                self._thread.start()

    def retomar(self) -> None:
        """Ao abrir o app: volta ligado se estava ligado quando fechou."""
        if self.lembrar and not self.ativo:
            self.configurar(ativo=True)

    def estado(self) -> dict:
        ok, falta = leitor().disponivel, leitor().falta
        return {"disponivel": ok, "falta": falta, "ativo": self.ativo, "minerio": self.minerio,
                "nomes": self.nomes, "leve": self.leve, "so_jogo": self.so_jogo, "pausado": self.pausado,
                "sobrepor": self.sobrepor, "sobrepor_s": self.sobrepor_s, "falar": self.falar, "sobrepor_erro": _erro_sob(),
                "voltas": self.voltas, "ms": self.ms}

    def _laco(self) -> None:
        mn, nm = leitor(), leitor_nomes()
        while self.ativo:
            t0 = time.time()
            if self.so_jogo and not jogo_em_frente():
                self.pausado = "esperando o jogo ficar na frente"
                time.sleep(1.0)
                continue
            self.pausado = ""
            self.voltas += 1
            vez = self.voltas % 2
            if self.minerio and (not self.leve or vez == 0 or not self.nomes):
                mn.passo()
            if not self.ativo:
                break
            if self.nomes and (not self.leve or vez == 1 or not self.minerio):
                nm.passo()
            if not (self.minerio or self.nomes):
                self.pausado = "nada marcado para ler"
            self.ms = int((time.time() - t0) * 1000)
            alvo = self.INTERVALO_LEVE if self.leve else self.INTERVALO
            time.sleep(max(0.1, alvo - (time.time() - t0)))


def _erro_sob() -> str:
    try:
        from .sobreposicao import sobreposicao
        return sobreposicao().erro
    except Exception as e:
        return str(e)


def testar_sobreposicao() -> None:
    from .sobreposicao import sobreposicao
    sc = scanner()
    sobreposicao().mostrar("Quantainium ×2", "teste do aviso · some em %g s" % sc.sobrepor_s, sc.sobrepor_s, leitor().monitor)
    if sc.falar:
        FalaMinerio.dizer("Quantainium")


_SCANNER: Scanner | None = None


def scanner() -> Scanner:
    global _SCANNER
    if _SCANNER is None:
        _SCANNER = Scanner()
    return _SCANNER
