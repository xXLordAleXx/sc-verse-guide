"""Comandos de voz: a pessoa fala uma frase da lista e o app faz UMA ação (no jogo ou no próprio app).

Dois modos, cada um com seu liga/desliga:
  segurar  o microfone só abre enquanto a tecla escolhida está apertada; a frase vale ao soltar. Opção "pronto":
           o microfone fica aberto, guardando só o último meio segundo na memória, para não cortar o começo.
  palavra  o microfone fica aberto e só vale a frase que começa pela palavra de ativação ("verse ...").

Os nomes dos botões da aba Ações também são comandos. Os perigosos (ejetar, autodestruição...) só agem
quando ditos duas vezes, como os dois toques do botão.

Regras que este arquivo respeita (Developer Terms da CIG, seção 4): todo comando parte da fala da
pessoa; uma fala = uma ação, sem sequência, repetição nem gatilho pela telemetria.

Privacidade: o reconhecimento (Vosk) roda neste PC. O áudio passa pela memória e é descartado: nunca é
gravado nem enviado. A internet só é usada para baixar o modelo do idioma, uma vez.

Tudo opcional: vosk e sounddevice. Sem eles o app roda e só a voz fica desligada.
"""
from __future__ import annotations

import hashlib
import json
import queue
import random
import re
import shutil
import sys
import threading
import time
import urllib.request
import zipfile
from array import array
from collections import deque
from functools import lru_cache
from itertools import product
from pathlib import Path

from . import voz
from .caminhos import ler_config, pasta_dados, salvar_config

DADOS = json.loads((Path(__file__).parent / "web" / "dados" / "comandos-voz.json").read_text(encoding="utf-8"))
BOTOES = json.loads((Path(__file__).parent / "web" / "acoes_ptbr.json").read_text(encoding="utf-8"))
PERIGOSAS = set(BOTOES["perigosas"])
IDIOMA = "pt-BR"
TAXA = 16000
CONF_COMANDO = 0.55        # confiança mínima de cada palavra do comando (0 a 1)
CONF_PALAVRA = 0.8         # com o microfone sempre aberto exige mais: a palavra de ativação...
CONF_DEPOIS = 0.7          # ...e o comando dito depois dela
CONF_PERIGO = 0.8          # ejetar, autodestruição...: além de dita duas vezes, precisa sair clara
CONF_PARTE = 0.7           # frase ouvida sem uma das palavras (ver completar)
FOLGA_SOM = 0.25           # sigla ouvida "pelo som" divide a confiança entre as grafias parecidas: compensa
ESPERA_REPETIR = 8.0       # segundos para dizer de novo o comando perigoso
ESPERA_COMANDO = 5.0       # segundos para dizer o comando depois da palavra sozinha
CAUDA = 0.35               # segundos ouvidos depois de soltar a tecla (não corta o fim da fala)
MAX_SEGURAR = 10.0
ANTES = 0.5                # "microfone sempre pronto": segundos de som guardados de antes de apertar a tecla
ATRASO_RUIM = 0.12         # microfone que demora mais que isto para abrir corta o começo da fala
DESC = "[unk]"             # o que o Vosk devolve para som fora da lista

# teclas que dá para escolher: KeyboardEvent.code -> (código do Windows, nome, nome no Star Citizen)
TECLAS = {"ControlRight": (0xA3, "Ctrl direito", "rctrl"), "ShiftRight": (0xA1, "Shift direito", "rshift"),
          "ScrollLock": (0x91, "Scroll Lock", "scrolllock"),
          "Insert": (0x2D, "Insert", "insert"), "Home": (0x24, "Home", "home"), "End": (0x23, "End", "end"),
          "PageUp": (0x21, "Page Up", "pgup"), "PageDown": (0x22, "Page Down", "pgdn"),
          "NumpadMultiply": (0x6A, "Num *", "np_multiply"), "NumpadAdd": (0x6B, "Num +", "np_add"),
          "NumpadSubtract": (0x6D, "Num -", "np_subtract"), "NumpadDecimal": (0x6E, "Num ,", "np_period"),
          "NumpadDivide": (0x6F, "Num /", "np_divide"),
          "Mouse4": (0x05, "Mouse 4 (lateral)", "mouse4"), "Mouse5": (0x06, "Mouse 5 (lateral)", "mouse5"),
          **{f"F{n}": (0x6F + n, f"F{n}", f"f{n}") for n in range(1, 25)},
          **{f"Numpad{n}": (0x60 + n, f"Num {n}", f"np_{n}") for n in range(10)}}
# tecla sugerida = a primeira que o jogo não usa. Ctrl e Shift direitos ficam de fora: programas de ditado
# costumam tomar essas teclas, e aí o Windows nem mostra ao app que elas foram apertadas.
SUGERIDAS = ("Insert", "ScrollLock", "End", "Home", "PageDown", "PageUp", "F9", "F10", "NumpadDecimal", "NumpadMultiply")
DE_DITADO = ("ControlRight", "ShiftRight")
SEM_SOM = 1.0              # microfone aberto que fica este tempo sem mandar nada travou: fecha e abre de novo
ESPERA_MIC = 3.0           # recém-aberto pode demorar mais: fone Bluetooth leva uns 2 s para começar
MUDO_AVISA = 8.0           # microfone aberto sem nenhum som por este tempo: a tela avisa
TESTE_MIC = 4.0            # "testar microfones": segundos ouvindo todos ao mesmo tempo
NIVEL_MUDO = 2             # pico de volume (0 a 100) abaixo disto = o microfone não captou nada


def frase_do_botao(nome: str, idioma: str = IDIOMA) -> str:
    """O nome escrito no botão da aba Ações, do jeito que se fala ("Limite de velocidade +" -> "aumentar limite...").
    "" = botão sem frase própria (versões "segurar", "passo" e "liga/desliga", que repetem outro botão)."""
    leitura = DADOS["idiomas"][idioma]["leitura"]
    if re.search(leitura["pular"], nome):
        return ""
    t = re.sub(r"\(.*?\)", " ", nome.lower()).strip()
    for sinal, verbo in leitura["sinais"].items():
        if t.endswith(sinal):
            t = f"{verbo} {t[:-len(sinal)]}"
    t = re.sub(r"[-/:]", " ", t.replace("p/", "para"))
    return " ".join(leitura["trocas"].get(p, p) for p in t.split())


@lru_cache(maxsize=4)
def lista(idioma: str = IDIOMA) -> list[dict]:
    """Grupos de comandos: os escritos à mão mais o nome de cada botão da aba Ações. É a lista que a tela mostra."""
    dados = DADOS["idiomas"][idioma]
    grupos = [{"nome": g["nome"], "comandos": [{**c, "frases": list(c["frases"])} for c in g["comandos"]]} for g in dados["grupos"]]
    por_acao = {c["acao"]: c for g in grupos for c in g["comandos"] if "acao" in c}
    usadas = {f for g in grupos for c in g["comandos"] for f in c["frases"]}
    novos = []
    for g in BOTOES["grupos"]:
        novo = {"nome": g["nome"], "comandos": []}
        for acao, nome in {**g["acoes"], **g.get("novas", {})}.items():
            f = dados["botoes"].get(acao)
            f = frase_do_botao(nome, idioma) if f is None else f
            if f and f not in usadas:
                usadas.add(f)
                if acao in por_acao:
                    por_acao[acao]["frases"].insert(0, f)
                else:
                    novo["comandos"].append({"acao": acao, "nome": nome, "frases": [f]})
        igual = next((x for x in grupos if x["nome"] == novo["nome"]), None)
        if igual:
            igual["comandos"] += novo["comandos"]
        elif novo["comandos"]:
            novos.append(novo)
    grupos[-1:-1] = novos                      # as telas do app ficam no fim
    for g in grupos:
        for c in g["comandos"]:
            c["perigo"] = c.get("acao") in PERIGOSAS
    return grupos


@lru_cache(maxsize=4)
def comandos(idioma: str = IDIOMA) -> dict[str, dict]:
    """o que o reconhecedor ouve -> {comando, "frase": como aparece na lista, "dobro": dita duas vezes}.
    Siglas e palavras que o modelo não conhece entram pelo som ("vtol" é ouvido como "vetor")."""
    sons, r = DADOS["idiomas"][idioma]["sons"], {}
    for g in lista(idioma):
        for c in g["comandos"]:
            for f in c["frases"]:
                for ps in product(*(sons.get(p, [p]) for p in f.split())):
                    ouvida = " ".join(ps)
                    r.setdefault(ouvida, {**c, "frase": f, "dobro": False})
                    if c["perigo"]:
                        r.setdefault(f"{ouvida} {ouvida}", {**c, "frase": f, "dobro": True})
    return r


@lru_cache(maxsize=4)
def _palavras_de_som(idioma: str = IDIOMA) -> frozenset[str]:
    return frozenset(w for v in DADOS["idiomas"][idioma]["sons"].values() for f in v for w in f.split())


def completar(texto: str, idioma: str = IDIOMA) -> str:
    """O modelo às vezes perde uma palavra curta ("safe ligar" por "g safe ligar"). Se o que sobrou só cabe em um
    comando, devolve a frase inteira; se cabe em mais de um, ou em um perigoso, devolve ""."""
    ps, achadas = texto.split(), {}
    for f, c in comandos(idioma).items():
        fs = f.split()
        resto = iter(fs)
        if len(fs) > len(ps) and (len(ps) > 1 or len(fs[0]) < 3) and all(p in resto for p in ps):   # mesmas palavras, na mesma ordem
            achadas.setdefault(c.get("acao") or c["tela"], []).append((len([w for w in fs if len(w) > 3 or len(fs) == 2]) - len(ps), f, c))
    if len(achadas) != 1:
        return ""
    falta, frase, c = min(next(iter(achadas.values())), key=lambda x: x[0])
    return "" if c["perigo"] or falta > 1 else frase


# ------------------------------------------------------------------ modelo do idioma

class Modelo:
    """Baixa o modelo de voz uma vez (confere o SHA-256) e guarda em %LOCALAPPDATA%\\PonteSC\\voz."""

    def __init__(self, idioma: str = IDIOMA):
        self.info = DADOS["idiomas"][idioma]["modelo"]
        self.baixando = False
        self.pct = 0
        self.erro = ""
        self._trava = threading.Lock()

    @property
    def pasta(self) -> Path:
        return pasta_dados() / "voz" / self.info["nome"]

    @property
    def pronto(self) -> bool:
        return (self.pasta / "final.mdl").is_file()

    def baixar(self, ao_terminar=None) -> None:
        with self._trava:
            if self.baixando or self.pronto:
                return
            self.baixando, self.pct, self.erro = True, 0, ""
        threading.Thread(target=self._baixar, args=(ao_terminar,), name="modelo-voz", daemon=True).start()

    def _baixar(self, ao_terminar) -> None:
        raiz = self.pasta.parent
        zip_, tmp = raiz / "modelo.zip.parte", raiz / "extraindo"
        try:
            raiz.mkdir(parents=True, exist_ok=True)
            for i, url in enumerate(self.info["urls"]):
                try:
                    self._pegar(url, zip_)
                    break
                except (OSError, ValueError):
                    if i == len(self.info["urls"]) - 1:
                        raise
            shutil.rmtree(tmp, ignore_errors=True)
            with zipfile.ZipFile(zip_) as z:
                z.extractall(tmp)
            shutil.rmtree(self.pasta, ignore_errors=True)
            (tmp / self.info["nome"]).rename(self.pasta)
        except Exception as e:
            self.erro = f"Não consegui baixar a voz: {e}"[:300]
        finally:
            zip_.unlink(missing_ok=True)
            shutil.rmtree(tmp, ignore_errors=True)
            self.baixando = False
        if self.pronto and ao_terminar:
            ao_terminar()

    def _pegar(self, url: str, destino: Path) -> None:
        h, lidos = hashlib.sha256(), 0
        req = urllib.request.Request(url, headers={"User-Agent": "SCVerseGuide"})
        with urllib.request.urlopen(req, timeout=30) as r, open(destino, "wb") as f:
            total = int(r.headers.get("Content-Length") or 0) or self.info["mb"] * 1_000_000
            while bloco := r.read(1 << 16):
                f.write(bloco)
                h.update(bloco)
                lidos += len(bloco)
                self.pct = min(99, lidos * 100 // total)
        if h.hexdigest() != self.info["sha256"]:
            raise ValueError("o arquivo veio diferente do esperado")


def _caminho_curto(p: Path) -> str:
    """O Vosk não abre pasta com acento no Windows (ex.: usuário "João"): usa o nome curto 8.3."""
    s = str(p)
    if sys.platform == "win32" and not s.isascii():
        import ctypes
        buf = ctypes.create_unicode_buffer(600)
        if ctypes.windll.kernel32.GetShortPathNameW(s, buf, 600):
            return buf.value
    return s


# ------------------------------------------------------------------ reconhecimento (sem microfone: dá para testar)

_sorte = random.Random(3)
# 0,3 s de chiado baixinho posto antes da fala: sem uma pausa no começo o Vosk perde a primeira palavra
PAUSA = array("h", (int(_sorte.gauss(0, 60)) for _ in range(TAXA * 3 // 10))).tobytes()


class Ouvinte:
    """Transforma áudio (PCM 16 bits mono) em frase da lista. Um para cada modo."""

    def __init__(self, modelo, frases, palavra: str = "", taxa: int = TAXA):
        import vosk
        self.frases = {f for f in frases if all(modelo.vosk_model_find_word(p) >= 0 for p in f.split())}
        self.palavra = palavra
        gram = sorted(self.frases)
        if palavra:
            gram = [palavra] + [f"{palavra} {f}" for f in gram] + gram
        self.rec = vosk.KaldiRecognizer(modelo, taxa, json.dumps(gram + [DESC], ensure_ascii=False))
        self.rec.SetWords(True)
        self._ditas: list[dict] = []
        self._comecou = False
        self.armado_ate = 0.0

    def limpar(self) -> None:
        self.rec.Reset()
        self._ditas = []
        self._comecou = False
        self.armado_ate = 0.0

    @staticmethod
    def _limpas(ditas: list[dict]) -> list[dict]:
        """Tira os ruídos das pontas."""
        ps = list(ditas)
        while ps and ps[0]["word"] == DESC:
            ps.pop(0)
        while ps and ps[-1]["word"] == DESC:
            ps.pop()
        return ps

    @staticmethod
    def _texto(ps: list[dict]) -> tuple[str, float]:
        """(texto, confiança da pior palavra)"""
        return " ".join(p["word"] for p in ps), min((min(1.0, p["conf"] + (FOLGA_SOM if p["word"] in _palavras_de_som() else 0)) for p in ps), default=0.0)

    # --- modo segurar: junta tudo e decide no fim
    def ouvir(self, pcm: bytes) -> None:
        if not self._comecou:
            self._comecou = True
            self.rec.AcceptWaveform(PAUSA)
        if self.rec.AcceptWaveform(pcm):
            self._ditas += json.loads(self.rec.Result()).get("result", [])

    def fechar(self) -> tuple[str, float, bool]:
        """(texto, confiança, valeu)"""
        self._ditas += json.loads(self.rec.FinalResult()).get("result", [])
        texto, conf = self._texto(self._limpas(self._ditas))
        self.limpar()
        if texto and texto not in self.frases and conf >= CONF_PARTE and (inteira := completar(texto)):
            texto = inteira
        return texto, conf, texto in self.frases and conf >= CONF_COMANDO

    # --- modo palavra: decide a cada pausa na fala
    def ouvir_palavra(self, pcm: bytes, agora: float) -> tuple[str, str, float] | None:
        """None, ("comando", frase, conf), ("armado", "", conf) ou ("nao_entendi", texto, conf)."""
        if not self.rec.AcceptWaveform(pcm):
            return None
        ps = self._limpas(json.loads(self.rec.Result()).get("result", []))
        if not ps:
            return None
        chamou = ps[0]["word"] == self.palavra and ps[0]["conf"] >= CONF_PALAVRA
        if not chamou and agora >= self.armado_ate:
            return None
        texto, conf = self._texto(ps[1:] if chamou else ps)
        if not texto:                          # disse só a palavra: o comando vem na próxima fala
            self.armado_ate = agora + ESPERA_COMANDO
            return "armado", "", ps[0]["conf"]
        self.armado_ate = 0.0
        if texto in self.frases and conf >= CONF_DEPOIS:
            return "comando", texto, conf
        return "nao_entendi", texto, conf


# ------------------------------------------------------------------ microfone + teclas + execução

RESPOSTAS = {"OK": "feito", "DESCONHECIDA": "esta versão do jogo não oferece essa ação",
             "SEM_TECLA": "essa ação não tem tecla no seu perfil do jogo",
             "JOGO_FORA_DE_FOCO": "deixe o jogo na frente", "RATE_LIMITED": "rápido demais, espere um instante",
             "FILTERED": "o jogo bloqueou agora (menu ou cena)", "SEM_SUPORTE": "ligue Game Telemetry Actions no jogo",
             "SEM_TECLADO": "só funciona no Windows"}


def _nivel(b: bytes) -> int:
    """Volume de um pedaço de áudio, de 0 a 100."""
    return min(100, max(map(abs, array("h", b)[::8]), default=0) * 100 // 20000)


_APARELHOS = threading.Lock()  # a tela lista os microfones enquanto a escuta pode estar relendo a lista


def _reler_aparelhos() -> None:
    """Relê a lista de aparelhos e qual é o padrão do Windows. Só com o microfone fechado."""
    import sounddevice as sd
    with _APARELHOS:
        sd._terminate()
        sd._initialize()


class ComandosVoz:
    CHAVE = "comandos_voz"
    lista = staticmethod(lista)

    def __init__(self, painel):
        self.painel = painel
        self.modelo = Modelo()
        self.disponivel, self.falta = self._checar()
        c = ler_config().get(self.CHAVE) or {}
        idioma = DADOS["idiomas"][IDIOMA]
        self.segurar = bool(c.get("segurar", False))
        self.palavra_ligada = bool(c.get("palavra_ligada", False))
        self.palavra = c.get("palavra") if c.get("palavra") in idioma["palavras"] else idioma["palavras"][0]
        # "" = ainda não escolhida: usa a sugerida. O Ctrl direito era o padrão da 1ª versão de teste e não serviu
        velha = "tecla_v" not in c and c.get("tecla") == "ControlRight"
        self.tecla = c.get("tecla") if c.get("tecla") in TECLAS and not velha else ""
        self.microfone = str(c.get("microfone") or "")       # "" = o padrão do Windows
        self.pronto = bool(c.get("pronto", False))           # microfone aberto também com a tecla solta
        self.atraso = 0.0             # segundos que o microfone levou para abrir na última fala
        self._antes: deque = deque(maxlen=int(ANTES * 20))
        self.som = bool(c.get("som", True))
        self.sobrepor = bool(c.get("sobrepor", True))
        self.erro = ""
        self.ouvindo = ""             # "", "tecla", "palavra" ou "armado"
        self.pico = 0                 # maior volume da última fala
        self.nivel = 0                # volume do microfone (0 a 100), só para a tela
        self.ultimo: dict | None = None
        self.tela: dict | None = None # última tela pedida por voz: {"tela", "n", "quando"}
        self._vosk = None
        self._mudou = threading.Event()
        self._thread: threading.Thread | None = None
        self._trava = threading.Lock()
        self._fila: queue.Queue = queue.Queue(maxsize=200)
        self._corrente = None
        self._ouviu = 0.0             # quando chegou o último pedaço de som
        self._limite = ESPERA_MIC     # segundos sem som até recomeçar; dobra a cada tentativa que não dá em nada
        self._som_em = 0.0            # última vez que o volume passou do silêncio
        self._avisou_mudo = False
        self._zerado = 0.0            # segundos seguidos de som totalmente zerado (microfone desligado ou preso)
        self.sumiu = False            # o microfone escolhido não está ligado: usando o padrão do Windows
        self._testando = threading.Event()
        self._uso = threading.Lock()  # quem está com o microfone: a escuta ou o teste
        self._vk = 0
        self._armado = ("", 0.0)      # comando perigoso dito uma vez: (ação, até quando vale a repetição)

    @staticmethod
    def _checar() -> tuple[bool, str]:
        if sys.platform != "win32":
            return False, "Windows"
        falta = []
        for mod in ("vosk", "sounddevice"):
            try:
                __import__(mod)
            except Exception:
                falta.append(mod)
        return not falta, ", ".join(falta)

    @property
    def ativo(self) -> bool:
        return self.disponivel and self.modelo.pronto and (self.segurar or self.palavra_ligada)

    # ---------- configuração
    def configurar(self, c: dict) -> None:
        idioma = DADOS["idiomas"][IDIOMA]
        if "tecla" in c and c["tecla"] not in TECLAS:
            raise ValueError("Essa tecla não dá. Use Insert, Home, End, Page Up, Page Down, F1 a F24, o teclado numérico ou os botões laterais do mouse.")
        if "palavra" in c and c["palavra"] not in idioma["palavras"]:
            raise ValueError("palavra desconhecida")
        with self._trava:
            for k in ("segurar", "palavra_ligada", "pronto", "som", "sobrepor"):
                if k in c:
                    setattr(self, k, bool(c[k]))
            for k in ("tecla", "palavra"):
                if k in c:
                    setattr(self, k, c[k])
            if "microfone" in c:
                self.microfone = str(c["microfone"] or "")[:200]
            cfg = ler_config()
            cfg[self.CHAVE] = {"tecla_v": 2, **{k: getattr(self, k) for k in
                               ("segurar", "palavra_ligada", "pronto", "palavra", "tecla", "microfone", "som", "sobrepor")}}
            salvar_config(cfg)
        if c.get("baixar") and self.disponivel:
            self.modelo.baixar(self.iniciar)
        self._mudou.set()
        self.iniciar()

    def iniciar(self) -> None:
        """Liga a escuta se algum modo estiver ligado (também ao abrir o app)."""
        with self._trava:
            if self.ativo and not (self._thread and self._thread.is_alive()):
                self._thread = threading.Thread(target=self._rodar, name="comandos-voz", daemon=True)
                self._thread.start()

    def _tecla(self) -> str:
        """A tecla escolhida pela pessoa ou, sem escolha, a primeira sugerida que o jogo não usa."""
        return self.tecla or next((t for t in SUGERIDAS if not self._conflito(t)), SUGERIDAS[0])

    def _conflito(self, tecla: str) -> int:
        """Quantas ações do jogo usam a tecla (perfil do jogador; 0 se não deu para ler)."""
        t = self.painel.teclado
        if t is None:
            return 0
        nome, n = TECLAS[tecla][2], 0
        for a in set(t.padroes) | set(t.personal):
            if not a.startswith("__"):
                tecla = (t.personal.get(a) or t.padroes.get(a) or {}).get("tecla") or ""
                n += nome in tecla.lower().split("+")
        return n

    def testar(self) -> list[dict]:
        """A pessoa fala e o app mede todos os microfones juntos: [{nome, nivel, erro}], o mais forte primeiro."""
        if not self.disponivel or self._testando.is_set():
            return []
        self._testando.set()
        self._mudou.set()                     # a escuta larga o microfone
        try:
            if not self._uso.acquire(timeout=MAX_SEGURAR + 2):
                return []
            try:
                return self._medir()
            finally:
                self._uso.release()
        finally:
            self._testando.clear()

    @staticmethod
    def _medir() -> list[dict]:
        import sounddevice as sd
        _reler_aparelhos()
        api, todos, abertos = sd.default.hostapi, {}, []
        for i, d in enumerate(sd.query_devices()):
            if d["max_input_channels"] < 1 or d["hostapi"] != api or d["name"] in todos:
                continue
            r = todos[d["name"]] = {"nome": d["name"], "nivel": 0, "erro": ""}

            def chegou(dados, quadros, tempo, situacao, r=r):
                r["nivel"] = max(r["nivel"], _nivel(bytes(dados)))
            try:
                c = sd.RawInputStream(samplerate=TAXA, blocksize=TAXA // 20, device=i, channels=1, dtype="int16", callback=chegou)
                abertos.append(c)
                c.start()
            except Exception as e:
                r["erro"] = f"{type(e).__name__}: {e}"[:160]
        time.sleep(TESTE_MIC)
        for c in abertos:
            try:
                c.close()
            except Exception:
                pass
        return sorted(todos.values(), key=lambda r: -r["nivel"])

    def _microfones(self) -> list[str]:
        try:
            import sounddevice as sd
            with _APARELHOS:
                api = sd.default.hostapi
                return [d["name"] for d in sd.query_devices() if d["max_input_channels"] > 0 and d["hostapi"] == api]
        except Exception:
            return []

    def estado(self) -> dict:
        idioma = DADOS["idiomas"][IDIOMA]
        m, tecla = self.modelo, self._tecla()
        return {"disponivel": self.disponivel, "falta": self.falta, "idioma": IDIOMA, "ativo": self.ativo,
                "modelo": {"pronto": m.pronto, "baixando": m.baixando, "pct": m.pct, "erro": m.erro, "mb": m.info["mb"]},
                "segurar": self.segurar, "palavra_ligada": self.palavra_ligada, "palavra": self.palavra,
                "palavras": idioma["palavras"], "tecla": tecla, "tecla_nome": TECLAS[tecla][1],
                "tecla_ditado": tecla in DE_DITADO,
                "tecla_conflito": self._conflito(tecla), "microfone": self.microfone,
                "microfones": self._microfones() if self.disponivel else [], "som": self.som, "sobrepor": self.sobrepor,
                "ouvindo": self.ouvindo, "nivel": self.nivel, "erro": self.erro, "ultimo": self.ultimo,
                "pronto": self.pronto, "atraso": round(self.atraso, 2), "corta": self.atraso > ATRASO_RUIM,
                "repetir": time.time() < self._armado[1], "sumiu": self.sumiu,
                "mudo": self._corrente is not None and time.time() - self._som_em > MUDO_AVISA}

    def tela_pedida(self) -> dict | None:
        """Vai em /api/estado: a página troca de aba quando o número muda (e o pedido é recente)."""
        t = self.tela
        return {"tela": t["tela"], "n": t["n"], "ha": round(time.time() - t["quando"], 1)} if t else None

    # ---------- escuta
    def _apertada(self) -> bool:
        import ctypes
        return bool(ctypes.windll.user32.GetAsyncKeyState(self._vk) & 0x8000)

    def _abrir_mic(self) -> None:
        import sounddevice as sd
        if self._corrente is not None:
            return
        self._esvaziar()

        def chegou(dados, quadros, tempo, situacao):
            try:
                self._fila.put_nowait(bytes(dados))
            except queue.Full:
                pass
        mic = None
        if self.microfone:
            mic = next((i for i, d in enumerate(sd.query_devices()) if d["name"] == self.microfone
                        and d["max_input_channels"] > 0 and d["hostapi"] == sd.default.hostapi), None)
        self.sumiu = bool(self.microfone) and mic is None
        c = sd.RawInputStream(samplerate=TAXA, blocksize=TAXA // 20, device=mic, channels=1, dtype="int16", callback=chegou)
        try:
            c.start()
        except Exception:
            c.close()
            raise
        self._corrente, self._ouviu, self._zerado = c, time.time(), 0.0
        self._limite, self._som_em = ESPERA_MIC, time.time()

    def _reabrir_mic(self) -> None:
        """O Windows às vezes deixa o microfone aberto e calado (outro programa pegou, fone trocou de modo): recomeça."""
        som_em = self._som_em                 # o silêncio continua contando
        self._fechar_mic()
        _reler_aparelhos()
        self._abrir_mic()
        self._som_em = som_em

    def _fechar_mic(self) -> None:
        c, self._corrente, self.nivel, self.ouvindo = self._corrente, None, 0, ""
        if c is not None:
            try:
                c.close()
            except Exception:
                pass
        self._esvaziar()

    def _ver_mudo(self) -> None:
        """Modo da palavra: sem tecla, a pessoa não teria como saber que o som não chega. Avisa uma vez."""
        if not self._avisou_mudo and (self._zerado > MUDO_AVISA or self._limite > ESPERA_MIC):
            self._avisou_mudo = True
            self._registrar("", 0.0, False, "Microfone mudo", "não chega som: toque em Testar microfones, na aba Voz")
        elif self._zerado == 0 and self._limite == SEM_SOM:
            self._avisou_mudo = False

    def _esvaziar(self) -> None:
        while not self._fila.empty():
            try:
                self._fila.get_nowait()
            except queue.Empty:
                break

    def _bloco(self) -> bytes | None:
        """Próximo pedaço de áudio (50 ms), ou None se ainda não chegou."""
        try:
            b = self._fila.get(timeout=0.02)
        except queue.Empty:
            if self._corrente is not None and not self._corrente.active:
                raise OSError("o microfone parou")
            if self._corrente is not None and time.time() - self._ouviu > self._limite:
                espera = ESPERA_MIC if self._limite == SEM_SOM else min(30.0, self._limite * 2)
                self._reabrir_mic()
                self._limite = espera
            return None
        self._ouviu, self._limite = time.time(), SEM_SOM
        self._zerado = 0.0 if any(b) else self._zerado + len(b) / 2 / TAXA
        self.nivel = _nivel(b)
        if self.nivel >= NIVEL_MUDO:
            self._som_em = self._ouviu
        self.pico = max(self.pico, self.nivel)
        return b

    def _rodar(self) -> None:
        while self.ativo:
            if self._testando.is_set():
                time.sleep(0.05)
                continue
            try:
                with self._uso:
                    self._escutar()
                self.erro = ""
            except Exception as e:            # microfone tirado, ocupado, sem permissão...: tenta de novo
                self._fechar_mic()
                self.erro = f"Microfone: {type(e).__name__}: {e}"[:300]
                try:                          # relê a lista de aparelhos (microfone recolocado)
                    _reler_aparelhos()
                except Exception:
                    pass
                self._mudou.wait(3)
        self._fechar_mic()

    def _escutar(self) -> None:
        import vosk
        self._mudou.clear()
        if self._vosk is None:
            vosk.SetLogLevel(-1)
            self._vosk = vosk.Model(_caminho_curto(self.modelo.pasta))
        frases = comandos()
        por_tecla = Ouvinte(self._vosk, frases) if self.segurar else None
        por_palavra = Ouvinte(self._vosk, frases, self.palavra) if self.palavra_ligada else None
        if por_tecla is not None:
            if not self.tecla and self.painel.teclado is not None:
                try:
                    self.painel.teclado.carregar()   # as teclas do jogo, para sugerir uma livre
                except Exception:
                    pass
            self._vk = TECLAS[self._tecla()][0]
        self._fechar_mic()
        self._antes.clear()
        solta_antes = False                   # só vale apertar depois de ver a tecla solta
        while self.ativo and not self._mudou.is_set():
            if por_tecla is not None:
                ap = self._apertada()
                if ap and solta_antes:
                    self._segurando(por_tecla, manter=por_palavra is not None or self.pronto)
                    if por_palavra is not None:
                        por_palavra.limpar()
                    solta_antes = False
                    continue
                solta_antes = not ap
            if por_palavra is None:
                if self.pronto:
                    self._abrir_mic()
                    self.erro = ""
                    if b := self._bloco():
                        self._antes.append(b)
                else:
                    time.sleep(0.02)
                continue
            self._abrir_mic()
            self.erro = ""
            agora = time.time()
            self.ouvindo = "armado" if agora < por_palavra.armado_ate else "palavra"
            b = self._bloco()
            self._ver_mudo()
            r = por_palavra.ouvir_palavra(b, agora) if b else None
            if r:
                tipo, texto, conf = r
                if tipo == "comando":
                    self._executar(texto, conf)
                    por_palavra.armado_ate = self._armado[1]     # a repetição vale sem dizer a palavra de novo
                elif tipo == "armado":
                    self._avisar("Pode falar…", "", 1200)
                else:
                    self._nao_entendi(texto, conf)
        self._fechar_mic()

    def _segurando(self, ouv: Ouvinte, manter: bool) -> None:
        """Do aperto da tecla até soltar: abre o microfone, ouve e decide."""
        ouv.limpar()
        if self._corrente is not None and (self._zerado > 2 or self._limite > ESPERA_MIC):
            self._reabrir_mic()               # aberto, mas só silêncio total: tenta um microfone novo antes de ouvir
        inicio, ja_aberto = time.time(), self._corrente is not None
        self._abrir_mic()
        self.erro, self.pico = "", 0
        for b in self._antes:
            ouv.ouvir(b)
        self._antes.clear()
        chegou = False
        fim, limite = 0.0, time.time() + MAX_SEGURAR
        while True:
            agora = time.time()
            if not fim and (not self._apertada() or agora > limite):
                fim = agora + CAUDA
            if fim and agora > fim:
                break
            b = self._bloco()
            if b:
                if not chegou:                # só diz "Ouvindo" quando o som começa mesmo a chegar
                    chegou, self.ouvindo = True, "tecla"
                    self.atraso = 0.0 if ja_aberto else max(0.0, time.time() - inicio - 0.05)
                    if self.sobrepor:
                        self._aviso_tela("Ouvindo…", "solte a tecla quando terminar")
                ouv.ouvir(b)
        if not manter:
            self._fechar_mic()                # fecha antes de agir: o microfone só fica aberto com a tecla
        texto, conf, valeu = ouv.fechar()
        self.ouvindo = ""
        if valeu:
            self._executar(texto, conf)
        elif self.pico < NIVEL_MUDO:
            self._registrar("", 0.0, False, "Microfone mudo",
                            "vi a tecla, mas não chegou som: toque em Testar microfones, na aba Voz")
        else:
            self._nao_entendi(texto, conf)

    # ---------- resposta
    def _executar(self, frase: str, conf: float) -> None:
        cmd = comandos()[frase]
        armado, self._armado = self._armado, ("", 0.0)           # qualquer outro comando cancela o perigoso
        if cmd["perigo"] and not (conf >= CONF_PERIGO and (cmd["dobro"] or (armado[0] == cmd["acao"] and time.time() < armado[1]))):
            if conf >= CONF_PERIGO:
                self._armado = (cmd["acao"], time.time() + ESPERA_REPETIR)
                self._registrar(cmd["frase"], conf, False, f"Repita: {cmd['frase']}", "comando perigoso: só age se você disser de novo")
            else:
                self._registrar(cmd["frase"], conf, False, "Não entendi bem", f"ouvi: {cmd['frase']}. Comando perigoso precisa sair claro")
            return
        threading.Thread(target=self._fazer, args=(cmd, cmd["frase"], conf), name="voz-acao", daemon=True).start()

    def _fazer(self, cmd: dict, frase: str, conf: float) -> None:
        if "tela" in cmd:
            self.tela = {"tela": cmd["tela"], "n": (self.tela or {}).get("n", 0) + 1, "quando": time.time()}
            st, det = "OK", "aberto no app"
        else:
            _, r = self.painel.acionar(cmd["acao"], None, cmd["perigo"])
            st = str(r.get("status") or "").replace("TRIGGER_GAME_ACTION_STATUS_", "")
            det = RESPOSTAS.get(st) or str(r.get("detalhe") or st)
        self._registrar(frase, conf, st == "OK", cmd["nome"], det)

    def _nao_entendi(self, texto: str, conf: float) -> None:
        texto = texto.replace(DESC, "…")
        self._registrar(texto, conf, False, "Não entendi", f"ouvi: {texto}" if texto else "não ouvi nenhum comando da lista")

    def _registrar(self, texto: str, conf: float, ok: bool, titulo: str, detalhe: str) -> None:
        self.ultimo = {"texto": texto, "conf": round(conf, 2), "ok": ok, "titulo": titulo, "detalhe": detalhe,
                       "quando": time.time()}
        self._avisar(titulo, detalhe, 1000 if ok else 350)

    def _aviso_tela(self, titulo: str, detalhe: str) -> None:
        try:
            from .ocr import leitor
            from .sobreposicao import sobreposicao
            sobreposicao().mostrar(titulo, detalhe, 2.5, leitor().monitor)
        except Exception:
            pass

    def _avisar(self, titulo: str, detalhe: str, tom: int) -> None:
        if self.sobrepor:
            self._aviso_tela(titulo, detalhe)
        if self.som and not voz.mudo() and sys.platform == "win32":
            def bipe():
                try:
                    import winsound
                    winsound.Beep(tom, 90)
                except Exception:
                    pass
            threading.Thread(target=bipe, daemon=True).start()
