"""SC Verse Guide — servidor local: guias + telemetria ao vivo e ações. Sem conta, sem nuvem.

Rotas (as /api/ exigem ?t=<token> ou cabeçalho X-Token; os arquivos do app não):
  GET  /                 app SC Verse Guide (web/index.html)
  GET  /ao-vivo.html     painel ao vivo da Ponte SC (também usado dentro do app)
  GET  /dados/*.json     dados dos guias (mineração, salvage, notícias...)
  GET  /catalogo/missoes.json  catálogo de missões do patch LIVE (SCMDB, com cache local)
  GET  /catalogo/blueprints.json blueprints do patch LIVE: receita e missões que dão (SCMDB, cache local)
  GET  /api/blueprints     blueprints que o jogador tem (Game.log + logbackups + marcação à mão)
  POST /api/blueprints     {"nome": "...", "tem": true|false|null}  marcação à mão
  GET  /api/jogadores     jogadores citados no Game.log (e POST para marcar suspeito/confiável o jogador e a organização dele)
  GET  /api/rsi?handle=  perfil público na RSI (cidadão + organização, cache de 24 h)
  GET  /catalogo/noticias.json notícias da página inicial (baixa a versão mais nova, 1 vez por hora)
  GET  /catalogo/lojas.json    onde comprar/alugar naves e equipamentos (UEX Corp, cache de 12 h)
  GET  /catalogo/comercio.json preços de compra e venda de mercadorias para rotas de trade (UEX Corp, cache de 1 h)
  GET  /catalogo/atualizacao.json  versão instalada x último Release no GitHub (ao abrir e a cada 30 min; ?forcar=1 confere já)
  GET  /api/estado       último quadro + situação da conexão (JSON)
  GET  /api/fluxo        Server-Sent Events, ~5 quadros/s
  GET  /api/gamelog      sessão lida do Game.log (build, shard, local, quantum, missões)
  GET  /api/acoes        ações aceitas pela versão do jogo + nomes em PT-BR
  GET  /api/holograma  imagem da nave (?classe=…&nome=…&vista=angulo|topo), FleetYards.net com cache local
  GET  /api/scanner    Scanner unificado (mineração + nomes): estado dos dois leitores
  POST /api/scanner    {"ativo", "minerio", "nomes", "leve", "so_jogo", "sobrepor", "sobrepor_s", "testar_aviso"}
  GET  /api/refino     pedidos de refino anotados (POST {"novo"|"editar"|"coletado"|"remover"|"limpar_coletados"})
  GET  /api/saida-quantum  aviso de saída do quantum: opções e contagem (POST muda as opções; {"testar": true})
  GET/POST /api/config   opções da aba Configurações: {"mudo", "fala", "ouvir_fala", "vida", "quantum", "voz", "scanner"}
  POST /api/alerta-vida  {"voz", "som", "tela", "testar"}  aviso de vida caindo rápido (o estado vai em /api/estado)
  POST /api/ferimentos  {"curado": "braco_e" | "tudo"}  tira um ferimento do desenho do corpo
  GET  /api/minerios   histórico de minérios lidos (com o lugar); POST {"remover": t} | {"limpar": true}
  GET  /api/ocr        leitor de assinatura (estado); POST /api/ocr {"ativo", "regiao", "monitor"}
  GET  /api/ocr/tela.jpg | /api/ocr/previa.png   print da tela / do recorte lido
  POST /api/acao         {"acao": "...", "segurar_ms": 0, "confirmar": false}
  GET  /api/voz/comandos lista do que dá para falar, por grupo
  POST /api/voz/testar   ouve todos os microfones por 4 s e diz o volume de cada um
  GET  /api/voz          comandos de voz: opções, modelo e última frase (POST muda; {"baixar": true} baixa a voz)
  POST /api/telemetria   {"senha": "..."}  senha (passphrase) da telemetria do 5.0; "" volta à do user.cfg
"""

from __future__ import annotations

import hmac
import json
import socket
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from .catalogo import catalogo
from . import blueprints
from .lojas import lojas
from .comercio import comercio
from .noticias import noticias
from .atualizacao import atualizacao
from . import jogadores
from .comandos_voz import ComandosVoz
from .encaixes import ACOES as ACOES_ENCAIXES, Encaixes
from . import holograma, veiculo, voz
from .ocr import leitor, leitor_nomes, scanner, testar_sobreposicao
from .saida_quantum import SaidaQuantum
from .vigia import Vigia

WEB = Path(__file__).parent / "web"
CATALOGO = json.loads((WEB / "acoes_ptbr.json").read_text(encoding="utf-8"))
PERIGOSAS = set(CATALOGO["perigosas"])
QUADROS_POR_SEGUNDO = 5
TIPOS = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
         ".css": "text/css; charset=utf-8", ".json": "application/json; charset=utf-8",
         ".svg": "image/svg+xml", ".png": "image/png", ".jpg": "image/jpeg", ".webp": "image/webp",
         ".ico": "image/x-icon", ".webmanifest": "application/manifest+json"}


def arquivo_web(caminho_url: str) -> Path | None:
    """Arquivo estático dentro de web/ (sem escapar da pasta), ou None."""
    rel = caminho_url.lstrip("/") or "index.html"
    try:
        alvo = (WEB / rel).resolve()
        alvo.relative_to(WEB.resolve())
    except (ValueError, OSError):
        return None
    if alvo.suffix.lower() not in TIPOS or not alvo.is_file():
        return None
    return alvo


class Painel:
    def __init__(self, tele, token: str, info: dict, gamelog=None, teclado=None):
        self.tele = tele
        self.teclado = teclado                 # Teclado (ponte_sc.teclado) ou None
        self.gamelog = gamelog                 # GameLog (ponte_sc.gamelog) ou None
        if gamelog is not None:
            leitor_nomes().onde = getattr(gamelog, "_ultimo_lugar", None)
            leitor().onde = leitor_nomes().onde
        try:
            scanner().retomar()                # Scanner volta ligado se estava ligado ao fechar
        except Exception:
            pass
        self.token = token
        self.info = info                       # canal, exe, porta do jogo...
        self._acoes_cache: tuple[float, list[dict]] = (0.0, [])
        self._trava = threading.Lock()
        self._st = {"inicio": None, "uec_inicio": None, "uec": None, "vel_max": 0.0, "g_max": 0.0,
                    "distancia_m": 0.0, "mortes": 0, "derrubado": 0, "renasceu": 0}
        self._st_t = 0.0
        self._st_ev = 0.0
        self.comandos_voz = ComandosVoz(self)   # a pessoa fala uma frase da lista: uma ação por fala
        self.comandos_voz.iniciar()
        self.encaixes = Encaixes(lambda: (((self.tele.ultimo()[0] or {}).get("vehicle") or {}).get("state") or {}).get("class_name") or "")
        self.saida = SaidaQuantum(tele)        # aviso de saída do quantum (só avisa, nunca aperta nada)
        self.saida.iniciar()
        self.vigia = Vigia(tele, gamelog)      # vida caindo rápido, destino do quantum e corpo novo
        self.vigia.iniciar()

    def acoes(self) -> list[dict]:
        with self._trava:
            quando, lista = self._acoes_cache
            if lista and time.time() - quando < 60:
                return lista
        try:
            lista = self.tele.listar_acoes() if self.tele.conectado else []
        except Exception:
            lista = []
        if lista:
            with self._trava:
                nova = not self._acoes_cache[1]
                self._acoes_cache = (time.time(), lista)
            if nova:                           # guarda a lista: mostra quais comandos ainda estão sem nome no catálogo
                try:
                    from .caminhos import pasta_dados
                    (pasta_dados() / "acoes-jogo.json").write_text(json.dumps(lista, ensure_ascii=False, indent=1), encoding="utf-8")
                except OSError:
                    pass
        return lista or self._acoes_cache[1]

    def _estatisticas(self, q: dict, conectado: bool) -> dict:
        """Resumo da sessão (desde que o app viu o jogo): saldo, distância, máximos, mortes."""
        agora = time.time()
        with self._trava:
            st = self._st
            if conectado and q:
                if st["inicio"] is None:
                    st["inicio"] = agora
                uec = ((q.get("actor") or {}).get("state") or {}).get("uec_balance")
                try:
                    uec = int(uec) if uec not in (None, "") else None
                except (TypeError, ValueError):
                    uec = None
                if uec:  # 0 = ainda não carregou
                    if st["uec_inicio"] is None:
                        st["uec_inicio"] = uec
                    st["uec"] = uec
                ins = ((((q.get("vehicle") or {}).get("state") or {}).get("flight") or {}).get("instruments") or {})
                vel = ins.get("speed") or 0.0
                g = (ins.get("g_meter") or {}).get("current") or 0.0
                if isinstance(vel, (int, float)) and 0 <= vel < 1e6:
                    st["vel_max"] = max(st["vel_max"], float(vel))
                    dt = min(agora - self._st_t, 1.0) if self._st_t else 0.0
                    if vel < 20000:  # fora do quantum (lá a velocidade não é útil para somar)
                        st["distancia_m"] += float(vel) * dt
                if isinstance(g, (int, float)) and abs(g) < 100:
                    st["g_max"] = max(st["g_max"], abs(float(g)))
                self._st_t = agora
                if agora - getattr(self, "_amostra_t", 0) > 15 and ((q.get("vehicle") or {}).get("state", {}).get("class_name") or veiculo.sentado(q)):
                    self._amostra_t = agora  # amostra para diagnóstico (ex.: combustível quantum)
                    try:
                        from .caminhos import pasta_dados
                        arq = "quadro-exemplo.json" if (q.get("vehicle") or {}).get("state", {}).get("class_name") else "quadro-sem-veiculo.json"
                        (pasta_dados() / arq).write_text(json.dumps(q, ensure_ascii=False, indent=1), encoding="utf-8")
                    except OSError:
                        pass
            else:
                self._st_t = 0.0
            for t, e in self.tele.eventos:
                if t <= self._st_ev:
                    continue
                if e.endswith("ACTOR_DEAD"):
                    st["mortes"] += 1
                elif e.endswith("ACTOR_DOWNED"):
                    st["derrubado"] += 1
                elif e.endswith("ACTOR_RESPAWN"):
                    st["renasceu"] += 1
            if self.tele.eventos:
                self._st_ev = max(self._st_ev, self.tele.eventos[-1][0])
            r = dict(st)
        r["duracao_s"] = round(agora - r["inicio"]) if r["inicio"] else 0
        r["saldo_sessao"] = (r["uec"] - r["uec_inicio"]) if r["uec"] is not None and r["uec_inicio"] is not None else None
        return r

    def estado(self) -> dict:
        q, em, v = self.tele.ultimo()
        log = self.gamelog.estado() if self.gamelog else None
        return {
            "sessao": self._estatisticas(q or {}, self.tele.conectado),
            "vida": self.vigia.estado(),
            "encaixes": self.encaixes.estado(),
            "mudo": voz.mudo(),
            "voz_ativa": self.comandos_voz.ativo,
            "tela_voz": self.comandos_voz.tela_pedida(),
            "eventos_t": [[round(t), e] for t, e in self.tele.eventos[-10:]],
            "conectado": self.tele.conectado,
            "fps": round(self.tele.fps, 1),
            "erro": self.tele.erro,
            "precisa_senha": bool(getattr(self.tele, "precisa_senha", False)),
            "porta_jogo": getattr(self.tele, "endereco", ""),
            "idade_s": round(time.time() - em, 1) if em else None,
            "versao": v,
            "eventos": [e for _, e in self.tele.eventos[-10:]],
            "info": self.info,
            "quadro": q,
            "log": log,
            "veiculo": veiculo.identificar(q, (log or {}).get("canais")) if self.tele.conectado else None,
        }

    def config(self) -> dict:
        """As opções de ligar e desligar da aba Configurações, por assunto."""
        v, s, sc = self.comandos_voz, self.saida, scanner()
        return {"mudo": voz.mudo(), "fala": voz.escolhida(), "falas": voz.OPCOES, "vida": dict(self.vigia.cfg),
                "quantum": {**{k: s.cfg[k] for k in ("voz", "som", "tela")}, "tem_voz": s.tem_voz},
                "voz": {"som": v.som, "sobrepor": v.sobrepor},
                "scanner": {k: getattr(sc, k) for k in ("minerio", "nomes", "leve", "so_jogo", "sobrepor", "sobrepor_s", "falar")}}

    def configurar(self, c: dict) -> None:
        def so(grupo: str, *chaves) -> dict:
            g = c.get(grupo) or {}
            return {k: g[k] for k in chaves if k in g}
        if "mudo" in c:
            voz.silenciar(bool(c["mudo"]))
        if "fala" in c:
            voz.escolher(str(c["fala"]))
            self.vigia._preparar()
            self.saida._preparar()
        if "fala" in c or c.get("ouvir_fala"):
            voz.ouvir()
        if g := so("vida", "voz", "som", "tela", "testar"):
            self.vigia.configurar(g)
        if g := so("quantum", "voz", "som", "tela"):
            self.saida.configurar(g)
        if g := so("voz", "som", "sobrepor"):
            self.comandos_voz.configurar(g)
        if g := so("scanner", "minerio", "nomes", "leve", "so_jogo", "sobrepor", "sobrepor_s", "falar"):
            scanner().configurar(**g)
        if (c.get("scanner") or {}).get("testar"):
            testar_sobreposicao()

    def acionar(self, nome: str, segurar_ms: int | None, confirmar: bool) -> tuple[int, dict]:
        aceitas = {a.get("action_name") for a in self.acoes()}
        if aceitas and nome not in aceitas:
            _registrar(nome, {"status": "DESCONHECIDA"})
            return 400, {"status": "DESCONHECIDA", "detalhe": "Esta versão do jogo não oferece essa ação."}
        if nome in PERIGOSAS and not confirmar:
            _registrar(nome, {"status": "PRECISA_CONFIRMAR"})
            return 409, {"status": "PRECISA_CONFIRMAR"}
        api = "TriggerGameAction" in getattr(self.tele, "_metodos", {}) and self.tele.conectado
        try:
            if api:
                r = self.tele.acionar(nome, segurar_ms)
                if r.get("status") == "SEM_SUPORTE" and self.teclado is not None:
                    r = self.teclado.acionar(nome, segurar_ms)  # ações desligadas no jogo: aperta as teclas
            elif self.teclado is not None:
                r = self.teclado.acionar(nome, segurar_ms)  # aperta as teclas do perfil do jogador
            else:
                r = {"status": "SEM_SUPORTE"}
        except Exception as e:  # nunca deixar o botão sem resposta
            r = {"status": "ERRO_INTERNO", "detalhe": f"{type(e).__name__}: {e}"[:300]}
        _registrar(nome, r)
        if nome in ACOES_ENCAIXES and r.get("status") == "OK":
            self.encaixes.acionado(nome)           # lê a tela uma vez para saber se travou ou soltou
        return 200, r


def _registrar(nome: str, r) -> None:
    """Guarda as últimas ações e respostas do jogo em acoes.log (para diagnóstico)."""
    try:
        from .caminhos import pasta_dados
        arq = pasta_dados() / "acoes.log"
        linhas = arq.read_text(encoding="utf-8").splitlines()[-199:] if arq.is_file() else []
        linhas.append(f"{time.strftime('%Y-%m-%d %H:%M:%S')}  {nome}  {json.dumps(r, ensure_ascii=False)[:400]}")
        arq.write_text("\n".join(linhas) + "\n", encoding="utf-8")
    except OSError:
        pass


def _handler(painel: Painel):
    class H(BaseHTTPRequestHandler):
        server_version = "SCVerseGuide"

        def log_message(self, *a):  # silencioso
            pass

        def _token_ok(self, qs) -> bool:
            dado = self.headers.get("X-Token") or (qs.get("t") or [""])[0]
            return hmac.compare_digest(dado.encode(), painel.token.encode())

        def _json(self, code: int, obj) -> None:
            corpo = json.dumps(obj, ensure_ascii=False).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(corpo)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(corpo)

        def do_GET(self):
            u = urlparse(self.path)
            qs = parse_qs(u.query)
            if u.path == "/catalogo/missoes.json":
                dados = catalogo()
                if dados is None:
                    return self._json(503, {"erro": "sem internet e sem catálogo salvo"})
                return self._json(200, dados)
            if u.path == "/catalogo/blueprints.json":
                dados = blueprints.catalogo()
                if dados is None:  # a página usa a cópia que vem com o app
                    return self._json(503, {"erro": "sem internet e sem catálogo salvo"})
                return self._json(200, dados)
            if u.path == "/catalogo/noticias.json":
                dados = noticias()
                if dados is None:
                    return self._json(503, {"erro": "sem notícias"})
                return self._json(200, dados)
            if u.path == "/catalogo/atualizacao.json":
                return self._json(200, atualizacao(forcar=qs.get("forcar", [""])[0] == "1"))
            if u.path == "/catalogo/lojas.json":
                dados = lojas()
                if dados is None:  # a página usa a cópia que vem com o app
                    return self._json(503, {"erro": "sem internet e sem lojas salvas"})
                return self._json(200, dados)
            if u.path == "/catalogo/comercio.json":
                dados = comercio()
                if dados is None:
                    return self._json(503, {"erro": "sem internet e sem preços salvos"})
                return self._json(200, dados)
            if not u.path.startswith("/api/"):
                alvo = arquivo_web(u.path)
                if alvo is None:
                    if u.path == "/favicon.ico":
                        self.send_response(204)
                        self.end_headers()
                        return
                    return self._json(404, {"erro": "não encontrado"})
                corpo = alvo.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", TIPOS[alvo.suffix.lower()])
                self.send_header("Content-Length", str(len(corpo)))
                self.send_header("Cache-Control", "no-cache")
                self.end_headers()
                self.wfile.write(corpo)
                return
            if not self._token_ok(qs):
                return self._json(401, {"erro": "token inválido"})
            if u.path == "/api/estado":
                return self._json(200, painel.estado())
            if u.path == "/api/holograma":
                p = lambda k: (qs.get(k) or [""])[0][:80]
                corpo = holograma.imagem(p("classe"), p("nome"), p("vista") or "angulo")
                if corpo is None:  # a página usa a ilustração do tema
                    return self._json(404, {"erro": "sem imagem desta nave"})
                self.send_response(200)
                self.send_header("Content-Type", "image/webp")
                self.send_header("Content-Length", str(len(corpo)))
                self.send_header("Cache-Control", "private, max-age=86400")
                self.end_headers()
                self.wfile.write(corpo)
                return
            if u.path == "/api/gamelog":
                return self._json(200, painel.gamelog.estado() if painel.gamelog else {})
            if u.path == "/api/acoes":
                teclas, erro = {}, ""
                jogo = painel.acoes()
                if painel.teclado is not None:
                    try:
                        nomes = [a for g in CATALOGO["grupos"] for a in g["acoes"]]
                        nomes += [a["action_name"] for a in jogo if a.get("action_name") and a["action_name"] not in nomes]
                        teclas = painel.teclado.mapa_rotulos(nomes)
                        erro = painel.teclado.erro
                    except Exception as e:
                        erro = f"{type(e).__name__}: {e}"[:300]
                return self._json(200, {"jogo": jogo, "catalogo": CATALOGO, "teclas": teclas, "erro_teclas": erro})
            if u.path == "/api/celular":
                link = painel.info.get("celular")
                svg = None
                if link:
                    try:
                        import segno
                        svg = segno.make(link, error="m").svg_inline(scale=6, dark="#0b0f16", light="#ffffff", border=2)
                    except Exception:
                        svg = None
                return self._json(200, {"link": link, "qr_svg": svg})
            if u.path == "/api/jogadores":
                return self._json(200, {"vistos": jogadores.lista(), "orgs": jogadores.orgs_marcadas()})
            if u.path == "/api/blueprints":
                return self._json(200, blueprints.minhas())
            if u.path == "/api/rsi":
                h = (qs.get("handle") or [""])[0].strip()
                if not jogadores.handle_valido(h):
                    return self._json(400, {"ok": False, "erro": "nome inválido"})
                r = jogadores.perfil(h, (qs.get("forcar") or [""])[0] == "1")
                if r.get("ok") and (qs.get("guardar") or [""])[0] == "1":
                    jogadores.visto(r["dados"].get("handle") or h, time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime()), "consultado por você")
                return self._json(200, r)
            if u.path == "/api/refino":
                from . import refino
                return self._json(200, refino.lista())
            if u.path == "/api/saida-quantum":
                return self._json(200, painel.saida.estado())
            if u.path == "/api/config":
                return self._json(200, painel.config())
            if u.path == "/api/minerios":
                from . import achados
                return self._json(200, {"lista": achados.lista()})
            if u.path == "/api/scanner":
                return self._json(200, {"scanner": scanner().estado(), "minerio": leitor().estado(),
                                        "nomes": leitor_nomes().estado()})
            if u.path == "/api/voz":
                return self._json(200, painel.comandos_voz.estado())
            if u.path == "/api/voz/comandos":
                return self._json(200, {"grupos": painel.comandos_voz.lista()})
            if u.path == "/api/ocr":
                return self._json(200, leitor().estado())
            if u.path == "/api/ocr-nomes":
                return self._json(200, leitor_nomes().estado())
            if u.path in ("/api/ocr/tela.jpg", "/api/ocr/previa.png", "/api/ocr-nomes/tela.jpg", "/api/ocr-nomes/previa.png"):
                l = leitor_nomes() if u.path.startswith("/api/ocr-nomes") else leitor()
                if not l.disponivel:
                    return self._json(503, {"erro": "faltam bibliotecas: " + l.falta})
                try:
                    corpo = l.imagem(u.path.endswith("tela.jpg"))
                except Exception as e:
                    return self._json(500, {"erro": f"{type(e).__name__}: {e}"[:300]})
                self.send_response(200)
                self.send_header("Content-Type", "image/jpeg" if u.path.endswith("jpg") else "image/png")
                self.send_header("Content-Length", str(len(corpo)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(corpo)
                return
            if u.path == "/api/fluxo":
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                ultimo_v, ultimo_log, ultima_tela = -1, None, None
                try:
                    while True:
                        e = painel.estado()
                        marca_log = (e["log"] or {}).get("atualizado_em")
                        tela = (e["tela_voz"] or {}).get("n")
                        if e["versao"] != ultimo_v or not e["conectado"] or marca_log != ultimo_log or tela != ultima_tela:
                            ultimo_v, ultimo_log, ultima_tela = e["versao"], marca_log, tela
                            self.wfile.write(b"data: " + json.dumps(e, ensure_ascii=False).encode() + b"\n\n")
                            self.wfile.flush()
                        time.sleep(1 / QUADROS_POR_SEGUNDO)
                except (BrokenPipeError, ConnectionResetError, OSError):
                    return
            self._json(404, {"erro": "não encontrado"})

        def do_POST(self):
            u = urlparse(self.path)
            if u.path == "/api/acao":
                _registrar("(pedido recebido)", {"rota": u.path})
            if not self._token_ok(parse_qs(u.query)):
                _registrar(u.path, {"status": "TOKEN_INVALIDO"})
                return self._json(401, {"erro": "token inválido"})
            if u.path == "/api/minerios":
                from . import achados
                try:
                    n = min(int(self.headers.get("Content-Length") or 0), 4096)
                    c = json.loads(self.rfile.read(n) or b"{}")
                    achados.remover(int(c["remover"]) if c.get("remover") else None, bool(c.get("limpar")))
                except (ValueError, TypeError, AttributeError) as e:
                    return self._json(400, {"erro": f"pedido inválido: {e}"})
                return self._json(200, {"lista": achados.lista()})
            if u.path == "/api/refino":
                from . import refino
                try:
                    n = min(int(self.headers.get("Content-Length") or 0), 4096)
                    c = json.loads(self.rfile.read(n) or b"{}")
                    return self._json(200, refino.alterar(c))
                except (ValueError, TypeError, AttributeError, KeyError) as e:
                    return self._json(400, {"erro": f"pedido inválido: {e}"})
            if u.path == "/api/saida-quantum":
                try:
                    n = min(int(self.headers.get("Content-Length") or 0), 8192)
                    c = json.loads(self.rfile.read(n) or b"{}")
                    painel.saida.configurar(c)
                    if c.get("testar"):
                        painel.saida.testar()
                except (ValueError, TypeError, AttributeError, KeyError) as e:
                    return self._json(400, {"erro": f"pedido inválido: {e}"})
                return self._json(200, painel.saida.estado())
            if u.path == "/api/config":
                try:
                    n = min(int(self.headers.get("Content-Length") or 0), 4096)
                    painel.configurar(json.loads(self.rfile.read(n) or b"{}"))
                except (ValueError, TypeError, AttributeError, KeyError) as e:
                    return self._json(400, {"erro": f"pedido inválido: {e}"})
                return self._json(200, painel.config())
            if u.path in ("/api/alerta-vida", "/api/ferimentos"):
                try:
                    n = min(int(self.headers.get("Content-Length") or 0), 4096)
                    c = json.loads(self.rfile.read(n) or b"{}")
                    if u.path == "/api/alerta-vida":
                        painel.vigia.configurar(c)
                    elif painel.gamelog and c.get("curado"):
                        painel.gamelog.curar(None if c["curado"] == "tudo" else str(c["curado"]))
                except (ValueError, TypeError, AttributeError) as e:
                    return self._json(400, {"erro": f"pedido inválido: {e}"})
                return self._json(200, painel.vigia.estado())
            if u.path == "/api/scanner":
                try:
                    n = min(int(self.headers.get("Content-Length") or 0), 4096)
                    c = json.loads(self.rfile.read(n) or b"{}")
                    scanner().configurar(**{k: c[k] for k in ("ativo", "minerio", "nomes", "leve", "so_jogo",
                                                               "sobrepor", "sobrepor_s", "falar") if k in c})
                    if c.get("testar_aviso"):
                        testar_sobreposicao()
                except (ValueError, TypeError, AttributeError) as e:
                    return self._json(400, {"erro": f"pedido inválido: {e}"})
                return self._json(200, {"scanner": scanner().estado(), "minerio": leitor().estado(),
                                        "nomes": leitor_nomes().estado()})
            if u.path == "/api/voz/testar":
                try:
                    return self._json(200, {"microfones": painel.comandos_voz.testar()})
                except Exception as e:
                    return self._json(500, {"erro": f"{type(e).__name__}: {e}"[:300]})
            if u.path == "/api/voz":
                try:
                    n = min(int(self.headers.get("Content-Length") or 0), 4096)
                    painel.comandos_voz.configurar(json.loads(self.rfile.read(n) or b"{}"))
                except (ValueError, TypeError, AttributeError) as e:
                    return self._json(400, {"erro": str(e)[:300]})
                return self._json(200, painel.comandos_voz.estado())
            if u.path in ("/api/ocr", "/api/ocr-nomes"):
                l = leitor_nomes() if u.path == "/api/ocr-nomes" else leitor()
                try:
                    n = min(int(self.headers.get("Content-Length") or 0), 4096)
                    c = json.loads(self.rfile.read(n) or b"{}")
                    if c.get("ignorar") and u.path == "/api/ocr-nomes":
                        l.ignorar(str(c["ignorar"])[:60])
                    l.configurar(c.get("ativo"), c.get("regiao"), c.get("monitor"))
                except (ValueError, TypeError, AttributeError) as e:
                    return self._json(400, {"erro": f"pedido inválido: {e}"})
                return self._json(200, l.estado())
            if u.path == "/api/jogadores":
                try:
                    n = min(int(self.headers.get("Content-Length") or 0), 4096)
                    c = json.loads(self.rfile.read(n) or b"{}")
                    h = str(c.get("org") or c.get("handle") or "").strip()
                except (ValueError, TypeError, AttributeError):
                    return self._json(400, {"erro": "JSON inválido"})
                if not jogadores.handle_valido(h):
                    return self._json(400, {"erro": "nome inválido"})
                feito = None
                if c.get("org"):
                    feito = jogadores.marcar_org(h, c.get("marca"))
                elif c.get("remover"):
                    jogadores.remover(h)
                else:
                    feito = jogadores.marcar(h, c.get("marca"), c.get("nota"))
                return self._json(200, {"vistos": jogadores.lista(), "orgs": jogadores.orgs_marcadas(), "feito": feito})
            if u.path == "/api/blueprints":
                try:
                    n = min(int(self.headers.get("Content-Length") or 0), 4096)
                    c = json.loads(self.rfile.read(n) or b"{}")
                    nome = str(c.get("nome", "")).strip()
                except (ValueError, TypeError):
                    return self._json(400, {"erro": "JSON inválido"})
                if not nome or len(nome) > 120:
                    return self._json(400, {"erro": "nome inválido"})
                tem = c.get("tem")
                return self._json(200, blueprints.marcar(nome, None if tem is None else bool(tem)))
            if u.path == "/api/telemetria":
                # 5.0+: senha (passphrase) da telemetria colada pelo jogador; "" apaga e volta à do user.cfg
                try:
                    n = min(int(self.headers.get("Content-Length") or 0), 4096)
                    c = json.loads(self.rfile.read(n) or b"{}")
                except (ValueError, TypeError):
                    return self._json(400, {"erro": "JSON inválido"})
                from . import caminhos, jogo
                bruto = str(c.get("senha") or "").strip()
                senha = jogo.senha_valida(bruto)
                if bruto and not senha:
                    return self._json(400, {"erro": "A senha só aceita letras, números e símbolos comuns (até 128)."})
                cfg = caminhos.ler_config()
                if senha:
                    cfg["senha_telemetria"] = senha
                else:
                    cfg.pop("senha_telemetria", None)
                caminhos.salvar_config(cfg)
                return self._json(200, {"ok": True, "salva": bool(senha)})
            if u.path != "/api/acao":
                return self._json(404, {"erro": "não encontrado"})
            try:
                n = min(int(self.headers.get("Content-Length") or 0), 4096)
                corpo = json.loads(self.rfile.read(n) or b"{}")
                nome = str(corpo.get("acao", ""))[:80]
                seg = corpo.get("segurar_ms")
                seg = int(seg) if seg not in (None, "") else None
                if seg is not None:
                    seg = max(0, min(seg, 10000))
            except (ValueError, TypeError):
                return self._json(400, {"erro": "JSON inválido"})
            code, r = painel.acionar(nome, seg, bool(corpo.get("confirmar")))
            self._json(code, r)

    return H


class _Exclusivo(ThreadingHTTPServer):
    """Não divide a porta com outra cópia aberta do app (no Windows o padrão deixaria duas
    cópias na mesma porta, e os cliques iriam parar na cópia velha)."""
    allow_reuse_address = sys.platform != "win32"

    def server_bind(self):
        if sys.platform == "win32" and hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


def servir(painel: Painel, host: str, porta: int) -> ThreadingHTTPServer:
    srv = _Exclusivo((host, porta), _handler(painel))
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, name="painel-web", daemon=True).start()
    return srv
