"""Comandos de voz: a pessoa fala uma frase da lista e o app faz UMA ação (no jogo ou no próprio app).

Dois modos, cada um com seu liga/desliga:
  segurar  o microfone só abre enquanto a tecla escolhida está apertada; a frase vale ao soltar.
  palavra  o microfone fica aberto e só vale a frase que começa pela palavra de ativação ("verse ...").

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
import shutil
import sys
import threading
import time
import urllib.request
import zipfile
from array import array
from pathlib import Path

from . import voz
from .caminhos import ler_config, pasta_dados, salvar_config

DADOS = json.loads((Path(__file__).parent / "web" / "dados" / "comandos-voz.json").read_text(encoding="utf-8"))
IDIOMA = "pt-BR"
TAXA = 16000
CONF_COMANDO = 0.5         # confiança mínima de cada palavra do comando (0 a 1)
CONF_PALAVRA = 0.8         # com o microfone sempre aberto exige mais: a palavra de ativação...
CONF_DEPOIS = 0.7          # ...e o comando dito depois dela
ESPERA_COMANDO = 5.0       # segundos para dizer o comando depois da palavra sozinha
CAUDA = 0.35               # segundos ouvidos depois de soltar a tecla (não corta o fim da fala)
MAX_SEGURAR = 10.0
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
NIVEL_MUDO = 2             # pico de volume (0 a 100) abaixo disto = o microfone não captou nada


def comandos(idioma: str = IDIOMA) -> dict[str, dict]:
    """frase -> comando"""
    return {f: c for g in DADOS["idiomas"][idioma]["grupos"] for c in g["comandos"] for f in c["frases"]}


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
        self.armado_ate = 0.0

    def limpar(self) -> None:
        self.rec.Reset()
        self._ditas = []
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
        return " ".join(p["word"] for p in ps), min((p["conf"] for p in ps), default=0.0)

    # --- modo segurar: junta tudo e decide no fim
    def ouvir(self, pcm: bytes) -> None:
        if self.rec.AcceptWaveform(pcm):
            self._ditas += json.loads(self.rec.Result()).get("result", [])

    def fechar(self) -> tuple[str, float, bool]:
        """(texto, confiança, valeu)"""
        self._ditas += json.loads(self.rec.FinalResult()).get("result", [])
        texto, conf = self._texto(self._limpas(self._ditas))
        self.limpar()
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


class ComandosVoz:
    CHAVE = "comandos_voz"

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
        self._vk = 0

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
            for k in ("segurar", "palavra_ligada", "som", "sobrepor"):
                if k in c:
                    setattr(self, k, bool(c[k]))
            for k in ("tecla", "palavra"):
                if k in c:
                    setattr(self, k, c[k])
            if "microfone" in c:
                self.microfone = str(c["microfone"] or "")[:200]
            cfg = ler_config()
            cfg[self.CHAVE] = {"tecla_v": 2, **{k: getattr(self, k) for k in
                               ("segurar", "palavra_ligada", "palavra", "tecla", "microfone", "som", "sobrepor")}}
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

    def _microfones(self) -> list[str]:
        try:
            import sounddevice as sd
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
                "ouvindo": self.ouvindo, "nivel": self.nivel, "erro": self.erro, "ultimo": self.ultimo}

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
        c = sd.RawInputStream(samplerate=TAXA, blocksize=TAXA // 20, device=mic, channels=1, dtype="int16", callback=chegou)
        c.start()
        self._corrente = c

    def _fechar_mic(self) -> None:
        c, self._corrente, self.nivel, self.ouvindo = self._corrente, None, 0, ""
        if c is not None:
            try:
                c.close()
            except Exception:
                pass
        self._esvaziar()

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
            return None
        self.nivel = min(100, max(map(abs, array("h", b)[::8]), default=0) * 100 // 20000)
        self.pico = max(self.pico, self.nivel)
        return b

    def _rodar(self) -> None:
        while self.ativo:
            try:
                self._escutar()
                self.erro = ""
            except Exception as e:            # microfone tirado, ocupado, sem permissão...: tenta de novo
                self._fechar_mic()
                self.erro = f"Microfone: {type(e).__name__}: {e}"[:300]
                try:                          # relê a lista de aparelhos (microfone recolocado)
                    import sounddevice as sd
                    sd._terminate()
                    sd._initialize()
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
        solta_antes = False                   # só vale apertar depois de ver a tecla solta
        while self.ativo and not self._mudou.is_set():
            if por_tecla is not None:
                ap = self._apertada()
                if ap and solta_antes:
                    self._segurando(por_tecla, manter=por_palavra is not None)
                    if por_palavra is not None:
                        por_palavra.limpar()
                    solta_antes = False
                    continue
                solta_antes = not ap
            if por_palavra is None:
                time.sleep(0.02)
                continue
            self._abrir_mic()
            self.erro = ""
            agora = time.time()
            self.ouvindo = "armado" if agora < por_palavra.armado_ate else "palavra"
            b = self._bloco()
            r = por_palavra.ouvir_palavra(b, agora) if b else None
            if r:
                tipo, texto, conf = r
                if tipo == "comando":
                    self._executar(texto, conf)
                elif tipo == "armado":
                    self._avisar("Pode falar…", "", 1200)
                else:
                    self._nao_entendi(texto, conf)
        self._fechar_mic()

    def _segurando(self, ouv: Ouvinte, manter: bool) -> None:
        """Do aperto da tecla até soltar: abre o microfone, ouve e decide."""
        ouv.limpar()
        self._abrir_mic()
        self.erro, self.pico = "", 0
        self.ouvindo = "tecla"
        if self.sobrepor:
            self._aviso_tela("Ouvindo…", "solte a tecla quando terminar")
        fim, limite = 0.0, time.time() + MAX_SEGURAR
        while True:
            agora = time.time()
            if not fim and (not self._apertada() or agora > limite):
                fim = agora + CAUDA
            if fim and agora > fim:
                break
            b = self._bloco()
            if b:
                ouv.ouvir(b)
        if not manter:
            self._fechar_mic()                # fecha antes de agir: o microfone só fica aberto com a tecla
        texto, conf, valeu = ouv.fechar()
        self.ouvindo = ""
        if valeu:
            self._executar(texto, conf)
        elif self.pico < NIVEL_MUDO:
            self._registrar("", 0.0, False, "Microfone mudo", "vi a tecla, mas não chegou som: escolha outro microfone na aba Voz")
        else:
            self._nao_entendi(texto, conf)

    # ---------- resposta
    def _executar(self, frase: str, conf: float) -> None:
        cmd = comandos()[frase]
        threading.Thread(target=self._fazer, args=(cmd, frase, conf), name="voz-acao", daemon=True).start()

    def _fazer(self, cmd: dict, frase: str, conf: float) -> None:
        if "tela" in cmd:
            self.tela = {"tela": cmd["tela"], "n": (self.tela or {}).get("n", 0) + 1, "quando": time.time()}
            st, det = "OK", "aberto no app"
        else:
            _, r = self.painel.acionar(cmd["acao"], None, False)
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
