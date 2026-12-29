"""SC Verse Guide (motor Ponte SC) — guias de Star Citizen + telemetria ao vivo do jogo.

  python -m ponte_sc configurar        liga a telemetria no user.cfg + variável de ambiente
  python -m ponte_sc                   inicia o SC Verse Guide (abra o link no PC ou no celular)
  python -m ponte_sc acao NOME         envia uma ação (para Ulanzi/stream deck/atalhos)
  python -m ponte_sc atalhos           cria um .bat por ação (para o Ulanzi D200)
  python -m ponte_sc log               só o leitor do Game.log, no terminal
  python -m ponte_sc protos ARQ        grava as definições para usar com grpcurl
"""

from __future__ import annotations

import argparse
import json
import socket
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

from . import caminhos, jogo

PORTA_WEB = 8765
CONGELADO = getattr(sys, "frozen", False)          # rodando como SCVerseGuide.exe (PyInstaller)


def _cmd_base() -> list[str]:
    """Como chamar este programa de novo (exe ou python -m)."""
    return [sys.executable] if CONGELADO else [sys.executable, "-m", "ponte_sc"]


def _elevar(argumentos: list[str]) -> bool:
    """Roda este programa de novo como administrador (UAC). Retorna se o Windows aceitou."""
    if sys.platform != "win32":
        return False
    import ctypes
    import subprocess
    base = _cmd_base()
    params = subprocess.list2cmdline(base[1:] + argumentos)
    rc = ctypes.windll.shell32.ShellExecuteW(None, "runas", base[0], params, None, 0)
    return rc > 32


def _ja_rodando(porta: int) -> bool:
    """Se o painel já estiver aberto, só abre o navegador nele."""
    try:
        url = f"http://127.0.0.1:{porta}/api/estado?t={caminhos.token()}"
        with urllib.request.urlopen(url, timeout=1) as r:
            return r.status == 200
    except Exception:
        return False


def _autoconfigurar(i: jogo.Instalacao) -> bool:
    """Liga a telemetria sozinho no primeiro uso. Retorna True se mudou algo (reiniciar o jogo)."""
    mudou = False
    if jogo.faltando(i.user_cfg):
        try:
            mudou = bool(jogo.aplicar_cfg(i.user_cfg))
            print(f"Configurei {i.user_cfg}")
        except PermissionError:
            print("O jogo está em uma pasta protegida. O Windows vai pedir permissão de administrador")
            print("só para gravar o user.cfg...")
            if _elevar(["--exe", str(i.exe), "configurar", "--so-cfg"]):
                for _ in range(60):
                    time.sleep(1)
                    if not jogo.faltando(i.user_cfg):
                        mudou = True
                        print(f"Configurei {i.user_cfg}")
                        break
                else:
                    print("Não consegui gravar o user.cfg. Veja o LEIAME para fazer à mão.")
            else:
                print("Permissão negada. Veja o LEIAME para adicionar as linhas à mão.")
    else:
        try:                                  # só os extras (ping e FPS): sem pedir permissão de administrador
            jogo.aplicar_cfg(i.user_cfg)
        except OSError:
            pass
    if not jogo.ambiente_ok():
        try:
            jogo.ligar_ambiente()
            mudou = True
            print("Variável GRPC_CLIENT_SERVER_ENABLED gravada.")
        except Exception as e:
            print(f"Não consegui gravar a variável de ambiente: {e}")
    return mudou


def _procurar(args) -> jogo.Instalacao | None:
    """Instalação do jogo a usar (guardada para a próxima vez), ou None se não achar nenhuma."""
    cfg = caminhos.ler_config()
    exe = args.exe or cfg.get("exe")
    if exe and not Path(exe).is_file():      # jogo movido ou desinstalado: procura de novo
        exe = None
    inst = jogo.encontrar_instalacoes(exe)
    if not inst:
        return None
    canal = (args.canal or cfg.get("canal") or "LIVE").upper()
    escolhida = next((i for i in inst if i.canal == canal), inst[0])
    cfg.update({"exe": str(escolhida.exe), "canal": escolhida.canal})
    caminhos.salvar_config(cfg)
    return escolhida


def _escolher(args) -> jogo.Instalacao:
    i = _procurar(args)
    if i is None:
        sys.exit("Star Citizen não encontrado. Use --exe \"C:\\...\\StarCitizen\\LIVE\\Bin64\\StarCitizen.exe\"")
    return i


SEM_JOGO = ("Não achei o Star Citizen neste PC. Os guias funcionam normalmente. Para usar o Ao vivo: abra o jogo, "
            "feche a janela preta do SC Verse Guide e abra o app de novo.")
SEM_TELEMETRIA = ("Não consegui ler a telemetria desta instalação do Star Citizen. Os guias e a leitura do Game.log "
                  "funcionam. Confira se o jogo está atualizado e abra o app de novo.")


def _ip_lan() -> str:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except OSError:
        return "127.0.0.1"


def cmd_configurar(args) -> None:
    inst = jogo.encontrar_instalacoes(args.exe)
    if not inst:
        sys.exit("Star Citizen não encontrado. Use --exe com o caminho do StarCitizen.exe")
    if args.so_cfg:              # chamado já elevado pelo autoconfigurar: só o arquivo
        for i in inst:
            try:
                jogo.aplicar_cfg(i.user_cfg)
            except PermissionError:
                pass
        return
    for i in inst:
        try:
            mud = jogo.aplicar_cfg(i.user_cfg)
            print(f"[{i.canal}] {i.user_cfg}: " + (f"adicionado {', '.join(mud)}" if mud else "já estava ok"))
        except PermissionError as e:
            print(f"[{i.canal}] {e}")
    try:
        print("Variável GRPC_CLIENT_SERVER_ENABLED: " + ("gravada" if jogo.ligar_ambiente() else "já estava ok"))
    except Exception as e:
        print(f"Variável de ambiente: {e}")
    print("\nAgora feche o RSI Launcher por completo (ícone da bandeja -> Quit) e abra o jogo de novo.")


def cmd_iniciar(args) -> None:
    from .telemetria import SemTelemetria

    if _ja_rodando(args.porta):
        print("O SC Verse Guide já está aberto; abrindo no navegador.")
        import webbrowser
        webbrowser.open(f"http://127.0.0.1:{args.porta}/?t={caminhos.token()}")
        return
    i = _procurar(args)
    if i is None:                            # sem o jogo: abre só os guias
        print(SEM_JOGO)
        _servir_app(args, SemTelemetria(SEM_JOGO), {"aviso": SEM_JOGO})
        return
    print(f"Star Citizen {i.canal}: {i.pasta}")
    if _autoconfigurar(i):
        print("\n*** Primeira configuração feita. Se o jogo estiver aberto, feche o jogo E o RSI Launcher")
        print("*** (ícone da bandeja -> Quit) e abra de novo. Na dúvida, reinicie o PC. ***\n")
    print(f"Lendo definições da API de {i.exe} ...")
    if args.porta_jogo:
        fonte_porta = lambda: args.porta_jogo
    else:
        fonte_porta = lambda: jogo.portas_candidatas(i.pasta)
    porta_jogo = jogo.porta_atual(i.pasta) if not args.porta_jogo else args.porta_jogo
    print(f"Porta do jogo: {porta_jogo}" + (" (lida do Game.log)" if jogo.porta_do_log(i.pasta) and not args.porta_jogo else ""))
    senha = lambda: jogo.senha_atual(i.pasta, caminhos.ler_config().get("senha_telemetria"))
    if not senha():
        print("Senha da telemetria (5.0) não encontrada: cole no app, aba Ao vivo, se a conexão pedir.")
    aviso = None
    try:
        from . import protos
        from .telemetria import Telemetria
        tele = Telemetria(protos.carregar(i.exe), fonte_porta, senha=senha)
    except Exception:                        # exe sem a telemetria, ilegível...: segue sem ela
        _anotar_erro()
        aviso = SEM_TELEMETRIA
        tele = SemTelemetria(aviso)
        print(aviso)
    try:
        (caminhos.pasta_dados() / "servicos.txt").write_text("\n".join(tele.servicos) + "\n", encoding="utf-8")
    except OSError:
        pass
    if aviso is None and "TriggerGameAction" not in tele._metodos:
        print("Aba Ações: os botões apertam as teclas do seu perfil do jogo (deixe o jogo em primeiro plano).")
    tele.iniciar()
    from .gamelog import GameLog
    gl = GameLog(i.pasta / "Game.log")
    gl.iniciar_thread()
    from . import blueprints
    blueprints.iniciar_varredura(i.pasta)   # blueprints ganhas nos logs antigos (logbackups)
    print(f"Lendo {i.pasta / 'Game.log'} (sessão, shard, local, quantum, missões)")
    _servir_app(args, tele, {"canal": i.canal, "exe": str(i.exe), "porta_jogo": porta_jogo, "aviso": aviso}, gl, i.pasta)


def _servir_app(args, tele, info: dict, gl=None, pasta: Path | None = None) -> None:
    """Sobe a página local, abre o navegador e fica rodando até Ctrl+C."""
    from . import servidor
    tok = caminhos.token()
    host = "127.0.0.1" if args.so_local else "0.0.0.0"
    from .teclado import Teclado
    tec = Teclado(pasta)
    threading.Thread(target=tec.carregar, name="teclas", daemon=True).start()  # lê o Data.p4k uma vez (cache)
    link_cel = None if args.so_local else f"http://{_ip_lan()}:{args.porta}/?t={tok}"
    painel = servidor.Painel(tele, tok, {**info, "celular": link_cel}, gamelog=gl, teclado=tec)
    try:
        servidor.servir(painel, host, args.porta)
    except OSError:
        print(f"\nERRO: a porta {args.porta} já está em uso, provavelmente por outra cópia do SC Verse Guide"
              " (ou da antiga Ponte SC) que ficou aberta.\nFeche as outras janelas do app ou, no Gerenciador de Tarefas,"
              " finalize 'python', 'SCVerseGuide', 'VerseGuia' ou 'PonteSC'. Depois abra de novo.")
        input("\nAperte Enter para sair.")
        return
    print(f"\nSC Verse Guide no PC:      http://127.0.0.1:{args.porta}/?t={tok}")
    if link_cel:
        print(f"SC Verse Guide no celular: {link_cel}   (mesma rede Wi-Fi)")
        if sys.platform == "win32":
            try:
                import subprocess
                subprocess.run(["clip"], input=link_cel.encode("ascii"), check=False, creationflags=0x08000000)
                print("  -> o link do celular já foi copiado: é só colar (Ctrl+V) no WhatsApp, e-mail etc.")
            except Exception:
                pass
        print("  -> no app, o botão 'No celular' (no topo) mostra um QR code para apontar a câmera.")
    print("Ctrl+C para sair.\n")
    if not args.sem_navegador:
        import webbrowser
        webbrowser.open(f"http://127.0.0.1:{args.porta}/?t={tok}")
    try:
        ultimo = None
        while True:
            if info.get("aviso"):
                s = "guias abertos, sem os dados ao vivo do jogo (o motivo está acima)"
            elif tele.conectado:
                s = "conectado ao jogo"
            elif tele.precisa_senha:
                s = "o jogo pediu a senha da telemetria: " + (tele.erro or "")
            elif "UNAVAILABLE" in (tele.erro or "") or not tele.erro:
                s = "aguardando o jogo: abra o Star Citizen e entre no universo (os guias já funcionam)"
            else:
                s = f"aguardando o jogo ({tele.erro})"
            if s != ultimo:
                print(time.strftime("%H:%M:%S"), s)
                ultimo = s
            time.sleep(1)
    except KeyboardInterrupt:
        tele.parar()


def _acao_direta(nome: str, segurar: int | None) -> dict:
    """Sem painel aberto: fala direto com o jogo usando as definições em cache."""
    from . import protos
    from .telemetria import Telemetria
    cfg = caminhos.ler_config()
    if not cfg.get("exe"):
        return {"status": "SEM_CONFIG", "detalhe": "Rode o painel uma vez para registrar o jogo."}
    exe = Path(cfg["exe"])
    pasta = exe.parent.parent
    t = Telemetria(protos.carregar(exe), jogo.porta_atual(pasta),
                   senha=jogo.senha_atual(pasta, cfg.get("senha_telemetria")))
    try:
        r = t.acionar(nome, segurar)
    finally:
        t.parar()
    if r.get("status") in ("SEM_SUPORTE", "ERRO_CONEXAO"):  # sem API de comandos: aperta as teclas
        from .teclado import Teclado
        r = Teclado(exe.parent.parent).acionar(nome, segurar)
    return r


def cmd_acao(args) -> None:
    corpo = json.dumps({"acao": args.nome, "segurar_ms": args.segurar, "confirmar": args.confirmar}).encode()
    req = urllib.request.Request(f"http://127.0.0.1:{args.porta}/api/acao", data=corpo, method="POST",
                                 headers={"Content-Type": "application/json", "X-Token": caminhos.token()})
    try:
        with urllib.request.urlopen(req, timeout=4) as r:
            res = json.loads(r.read())
    except urllib.error.HTTPError as e:
        res = json.loads(e.read() or b"{}")
    except (urllib.error.URLError, OSError):
        res = _acao_direta(args.nome, args.segurar)
    print(res.get("status", res))


def cmd_atalhos(args) -> None:
    from .servidor import CATALOGO, PERIGOSAS
    pasta = Path(args.pasta or (Path.cwd() / "atalhos_ulanzi"))
    pasta.mkdir(parents=True, exist_ok=True)
    raiz = Path(__file__).resolve().parent.parent
    py = Path(sys.executable)
    pyw = py.with_name("pythonw.exe") if py.with_name("pythonw.exe").exists() else py
    exe_acao = py.with_name("PonteSC-acao.exe") if CONGELADO else None
    n = 0
    for g in CATALOGO["grupos"]:
        sub = pasta / g["nome"].replace("/", "-")
        sub.mkdir(exist_ok=True)
        for acao, rotulo in g["acoes"].items():
            if acao in PERIGOSAS:
                continue  # nada de autodestruição num botão solto
            nomearq = "".join(c for c in rotulo if c.isalnum() or c in " -_").strip() or acao
            if exe_acao:
                linha = f'start "" "{exe_acao}" {acao}'
            else:
                linha = f'cd /d "{raiz}"\r\nstart "" /b "{pyw}" -m ponte_sc acao {acao}'
            (sub / f"{nomearq}.bat").write_text(f"@echo off\r\n{linha}\r\n", encoding="utf-8")
            n += 1
    print(f"{n} atalhos criados em {pasta}")
    if exe_acao:
        print(f"\nNo Ulanzi Studio, prefira a ação 'Abrir' apontando direto para:\n  {exe_acao}\n"
              "com o nome da ação como argumento (ex.: v_toggle_landing_system). Nenhuma janela aparece.")
        return
    print(f"\nNo Ulanzi Studio, prefira a ação 'Abrir' apontando direto para:\n  {pyw}\n"
          f"com argumentos:  -m ponte_sc acao <nome>   e pasta de trabalho: {raiz}\n"
          "(assim nenhuma janela pisca).")


def cmd_log(args) -> None:
    from . import gamelog
    i = _escolher(args)
    extra = ["--uma-vez"] if args.uma_vez else []
    gamelog.main(["--log", str(i.pasta / "Game.log")] + extra)
    if CONGELADO and args.uma_vez:
        input("\nEnter para fechar...")


def cmd_protos(args) -> None:
    from . import protos
    i = _escolher(args)
    Path(args.arquivo).write_bytes(protos.carregar(i.exe).SerializeToString())
    print(f"Gravado {args.arquivo} — use: grpcurl -plaintext -protoset {args.arquivo} -H \"authorization: Bearer <senha>\" 127.0.0.1:2942 list")


def _anotar_erro() -> None:
    """Grava no erro.log os detalhes técnicos do erro que está sendo tratado."""
    import traceback
    try:
        with open(caminhos.pasta_dados() / "erro.log", "a", encoding="utf-8") as f:
            f.write(traceback.format_exc())
    except OSError:
        pass


def _registrar_falhas() -> None:
    """Grava erros (inclusive travamentos nativos) em %LOCALAPPDATA%\\PonteSC\\erro.log."""
    import faulthandler
    import traceback
    try:
        arq = open(caminhos.pasta_dados() / "erro.log", "a", encoding="utf-8", buffering=1)
    except OSError:
        return
    arq.write(f"\n=== {time.strftime('%Y-%m-%d %H:%M:%S')} início (python {sys.version.split()[0]}) ===\n")
    faulthandler.enable(file=arq, all_threads=True)

    def gancho(tipo, valor, tb):
        arq.write("".join(traceback.format_exception(tipo, valor, tb)))
        sys.__excepthook__(tipo, valor, tb)
    sys.excepthook = gancho
    threading.excepthook = lambda a: arq.write(f"[thread {a.thread.name if a.thread else '?'}] " + "".join(
        traceback.format_exception(a.exc_type, a.exc_value, a.exc_traceback)))
    import atexit
    atexit.register(lambda: arq.write(f"=== {time.strftime('%H:%M:%S')} fim ===\n"))


def main(argv: list[str] | None = None) -> None:
    _registrar_falhas()
    p = argparse.ArgumentParser(prog="ponte_sc", description="SC Verse Guide: guias de Star Citizen + telemetria ao vivo")
    p.add_argument("--exe", help="caminho do StarCitizen.exe (se não for encontrado sozinho)")
    p.add_argument("--canal", help="LIVE, PTU, ... (padrão LIVE)")
    p.add_argument("--porta", type=int, default=PORTA_WEB, help="porta do painel web")
    p.add_argument("--porta-jogo", type=int, help="força a porta do servidor do jogo (padrão: lida do Game.log)")
    p.add_argument("--so-local", action="store_true", help="não abrir para a rede (sem celular)")
    p.add_argument("--sem-navegador", action="store_true", help="não abrir o navegador")
    sub = p.add_subparsers(dest="cmd")
    c = sub.add_parser("configurar")
    c.add_argument("--so-cfg", action="store_true", help=argparse.SUPPRESS)
    a = sub.add_parser("acao")
    a.add_argument("nome")
    a.add_argument("--segurar", type=int, help="ms (só para v_invoke_ping)")
    a.add_argument("--confirmar", action="store_true", help="exigido p/ ejetar/autodestruição")
    at = sub.add_parser("atalhos")
    at.add_argument("--pasta")
    lg = sub.add_parser("log")
    lg.add_argument("--uma-vez", action="store_true", help="lê o Game.log inteiro, mostra e sai")
    pr = sub.add_parser("protos")
    pr.add_argument("arquivo")
    args = p.parse_args(argv)
    {"configurar": cmd_configurar, "acao": cmd_acao, "atalhos": cmd_atalhos,
     "protos": cmd_protos, "log": cmd_log}.get(args.cmd, cmd_iniciar)(args)


def main_exe() -> None:
    """Ponto de entrada do SCVerseGuide.exe: não fecha a janela sem mostrar o erro."""
    try:
        main()
    except SystemExit as e:
        if e.code not in (None, 0):
            print(e.code if isinstance(e.code, str) else f"Saiu com código {e.code}")
            input("\nEnter para fechar...")
        raise
    except Exception as e:
        _anotar_erro()
        print(f"\nO SC Verse Guide encontrou um erro e precisa fechar: {e}")
        print("Mande um print desta janela e o arquivo erro.log, que fica em:")
        print(r"  %LOCALAPPDATA%\PonteSC\erro.log")
        input("\nEnter para fechar...")
        raise SystemExit(1)


def main_acao() -> None:
    """Ponto de entrada do PonteSC-acao.exe (sem janela): PonteSC-acao.exe NOME [--segurar ms]."""
    main(["acao"] + sys.argv[1:])


if __name__ == "__main__":
    main()
