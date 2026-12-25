"""Gera o Guia de Mineração em PDF a partir dos dados do app.

Uso: python docs/guia-mineracao/gerar_pdf.py [saida.pdf]

Preços, fits, módulos, gadgets, locais e refino vêm de
ponte_sc/web/dados/mineracao.json, a mesma fonte da aba Mineração.
Quando o JSON mudar, rode de novo para o PDF acompanhar.
"""
import json
import sys
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (KeepTogether, PageBreak, Paragraph, SimpleDocTemplate,
                                Spacer, Table, TableStyle)

RAIZ = Path(__file__).resolve().parents[2]
DADOS = json.loads((RAIZ / "ponte_sc/web/dados/mineracao.json").read_text(encoding="utf-8"))
SAIDA = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name("guia_mineracao_star_citizen.pdf")

PATCH = "Alpha 5.0 (LIVE 5.0.0)"
CONFERIDO = "25/12/2026"

# ---------- fontes e estilos ----------
for nome, arq in (("DV", "DejaVuSans.ttf"), ("DV-B", "DejaVuSans-Bold.ttf")):
    for pasta in ("/usr/share/fonts/truetype/dejavu", "C:/Windows/Fonts"):
        if Path(pasta, arq).exists():
            pdfmetrics.registerFont(TTFont(nome, str(Path(pasta, arq))))
            break
    else:
        raise SystemExit(f"Fonte {arq} não encontrada")
pdfmetrics.registerFontFamily("DV", normal="DV", bold="DV-B", italic="DV", boldItalic="DV-B")

AZUL = colors.HexColor("#0f1b2d")
LARANJA = colors.HexColor("#e8821e")
VERDE = colors.HexColor("#1f7a4a")
VERMELHO = colors.HexColor("#b03a2e")
CINZA = colors.HexColor("#5b6472")
LINHA = colors.HexColor("#c9ced6")
ZEBRA = colors.HexColor("#f3f5f8")

S = {
    "titulo": ParagraphStyle("titulo", fontName="DV-B", fontSize=26, leading=32, alignment=TA_CENTER, textColor=AZUL),
    "sub": ParagraphStyle("sub", fontName="DV", fontSize=11.5, leading=16, alignment=TA_CENTER, textColor=LARANJA),
    "h1": ParagraphStyle("h1", fontName="DV-B", fontSize=15, leading=20, textColor=AZUL, spaceBefore=14, spaceAfter=6),
    "h2": ParagraphStyle("h2", fontName="DV-B", fontSize=11.5, leading=15, textColor=LARANJA, spaceBefore=10, spaceAfter=4),
    "p": ParagraphStyle("p", fontName="DV", fontSize=9.2, leading=13.2, spaceAfter=5),
    "pc": ParagraphStyle("pc", fontName="DV", fontSize=8.2, leading=11, textColor=CINZA, alignment=TA_CENTER),
    "cel": ParagraphStyle("cel", fontName="DV", fontSize=8, leading=10.4),
    "celb": ParagraphStyle("celb", fontName="DV-B", fontSize=8, leading=10.4),
    "cab": ParagraphStyle("cab", fontName="DV-B", fontSize=8, leading=10.4, textColor=colors.white),
    "box": ParagraphStyle("box", fontName="DV", fontSize=8.6, leading=12, textColor=colors.white),
    "boxt": ParagraphStyle("boxt", fontName="DV-B", fontSize=9.2, leading=12.5, textColor=colors.white),
    "li": ParagraphStyle("li", fontName="DV", fontSize=9.2, leading=13, leftIndent=12, bulletIndent=2, spaceAfter=2),
}
S["h1"].keepWithNext = S["h2"].keepWithNext = 1
LARG = A4[0] - 3.6 * cm


def p(txt, st="p"):
    return Paragraph(txt, S[st])


def lista(itens):
    return [Paragraph(t, S["li"], bulletText="•") for t in itens]


def tabela(cab, linhas, larguras, negrito_1a=True):
    dados = [[Paragraph(c, S["cab"]) for c in cab]]
    for ln in linhas:
        dados.append([Paragraph(str(c), S["celb"] if (i == 0 and negrito_1a) else S["cel"]) for i, c in enumerate(ln)])
    t = Table(dados, colWidths=[LARG * w for w in larguras], repeatRows=1)
    est = [
        ("BACKGROUND", (0, 0), (-1, 0), AZUL),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("GRID", (0, 0), (-1, -1), 0.4, LINHA),
        ("TOPPADDING", (0, 0), (-1, -1), 3.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
    ]
    for i in range(2, len(dados), 2):
        est.append(("BACKGROUND", (0, i), (-1, i), ZEBRA))
    t.setStyle(TableStyle(est))
    return t


def caixa(titulo, texto, cor=AZUL):
    corpo = [p(titulo, "boxt"), Spacer(1, 2)]
    for par in texto if isinstance(texto, list) else [texto]:
        corpo.append(p(par, "box"))
    t = Table([[corpo]], colWidths=[LARG])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), cor),
        ("LEFTPADDING", (0, 0), (-1, -1), 9), ("RIGHTPADDING", (0, 0), (-1, -1), 9),
        ("TOPPADDING", (0, 0), (-1, -1), 7), ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
    ]))
    return KeepTogether([Spacer(1, 4), t, Spacer(1, 6)])


def milhar(n):
    return f"{n:,}".replace(",", ".")


NIV = DADOS["niveis"]
MIN = DADOS["minerios"]
GRUPOS = DADOS["grupos"]
GNOME = {g["id"]: g["n"] for g in GRUPOS}
NAVES = {n["id"]: n for n in DADOS["naves"]}


def fit_tabela(fits, rotulos=("Peça", "Escolha", "Por quê")):
    """fits: dict grupo -> lista de linhas ou {'na': texto}."""
    linhas = []
    for g in GRUPOS:
        f = fits.get(g["id"])
        if f is None:
            continue
        if isinstance(f, dict):
            linhas.append([g["n"], f["na"], ""])
            continue
        for i, (a, b, c) in enumerate(f):
            linhas.append([g["n"] if i == 0 else "", f"<b>{a}</b>: {b}", c])
    return tabela(["Tipo de rocha", "Equipamento", "Por quê"], linhas, [0.22, 0.43, 0.35], negrito_1a=True)


def rodape(canvas, doc):
    canvas.saveState()
    canvas.setFont("DV", 7.5)
    canvas.setFillColor(CINZA)
    canvas.drawString(1.8 * cm, 1.1 * cm, f"Guia de Mineração · Star Citizen {PATCH} · conferido em {CONFERIDO}")
    canvas.drawRightString(A4[0] - 1.8 * cm, 1.1 * cm, f"{doc.page}")
    canvas.restoreState()


# ---------- conteúdo ----------
H = []
H += [Spacer(1, 5 * cm), p("Guia de Mineração", "titulo"), Spacer(1, 6),
      p(f"Naves jogáveis, fits por tipo de rocha — Star Citizen {PATCH}", "sub"), Spacer(1, 18)]
lin = Table([[""]], colWidths=[LARG * 0.8], rowHeights=[2])
lin.setStyle(TableStyle([("LINEABOVE", (0, 0), (-1, -1), 1.2, LARANJA)]))
H += [lin, Spacer(1, 16),
      p("Equipamentos, cabeças de laser, módulos, gadgets, minérios, preços, locais e refino, organizados por nave "
        "e por tipo de rocha. A MOLE traz uma configuração solo (uma estação para cada tipo de rocha) e uma "
        "configuração para tripulação completa."),
      Spacer(1, 30),
      p(f"Atualizado para o patch {PATCH}, conferido em {CONFERIDO}. Os dados são os mesmos da aba "
        "Mineração do SC Verse Guide.", "pc"),
      PageBreak()]

H += [p("O que mudou no 5.0 para a mineração", "h1"),
      p("O 5.0 não mexeu em cabeças de laser, módulos nem gadgets: os fits deste guia continuam valendo. As mudanças "
        "estão nos locais, nos preços e em correções:"),
      *lista([
          "<b>Nyx I renasceu.</b> O planeta foi terraformado e os depósitos de superfície foram refeitos com a nova "
          "tecnologia de planetas: as rochas ficam em campos de pedra (não debaixo de árvores, nem perto de áreas "
          "industriais) e agora há muito mais depósitos pequenos, que somam mais lucro.",
          "<b>Veículo de solo (ROC):</b> Glacosite e Feynmaline em Nyx I. <b>Mineração de mão:</b> Aphorite, Dolivine, "
          "Hadanite, Janalite e Sadaryx em Nyx I.",
          "<b>Mineração de solo corrigida:</b> a energia agora enche no ritmo certo (antes a rocha estourava quase na hora), "
          "e as rochas de mão somem e soltam os cristais como deveriam.",
          "<b>Scanner:</b> nós mineráveis e outros alvos de coleta voltaram a mostrar marcador dentro do alcance do scanner.",
          "<b>Golem:</b> a cabeça de mineração voltou a ser a versão própria da nave.",
          "<b>Atalhos:</b> os modos de operador (mineração, salvage, scanner etc.) agora ativam ao soltar a tecla, não ao "
          "apertar, o que evita trocar de modo várias vezes sem querer.",
          "<b>Preços:</b> o preço-base de vários minérios mudou (tabela da seção 3.3). Quantainium caiu de 200.000 para "
          "160.000 aUEC/SCU; Lindinium subiu de 24.000 para 51.000; Beryl, de 4.700 para 20.000; Savrilium e Aslarite "
          "agora têm preço.",
      ]),
      caixa("Relatos de jogadores (21 a 23/12)",
            "No fórum oficial do hotfix do 5.0, vários jogadores relatam que às vezes o ping não mostra os sinais "
            "\"Unknown\" (no espaço e em Nyx I). A CIG ainda não listou correção para isso. Se acontecer, trocar de "
            "servidor costuma resolver.", VERMELHO)]

H += [p("1. Como usar este guia", "h1"),
      p("Este guia cobre as naves e veículos de mineração jogáveis: Greycat ROC, Drake Golem, MISC Prospector, "
        "Gatac Hyūn e ARGO MOLE. Em vez de um perfil fixo por nave, cada uma traz o equipamento indicado para cada "
        "tipo de rocha (seção 8): escaneie, veja em qual grupo a rocha cai e monte ou troque para o fit daquele grupo."),
      caixa("Naves de mineração que ainda NÃO estão jogáveis",
            "RSI Arrastra e RSI Orion continuam só como conceito (vendidas com nave emprestada). As notas do 5.0 não "
            "trazem nenhuma das duas, por isso não entram neste guia.")]

H += [p("2. Panorama das naves de mineração jogáveis", "h1"),
      tabela(["Nave", "Fabricante", "Escala", "Tripulantes", "Laser"], [
          ["Greycat ROC", "Greycat Industrial", "Veículo de solo", "1", "Braço fixo, sem troca de cabeça"],
          ["Drake Golem", "Drake Interplanetary", "Nave pequena", "1", "Pitman S1 de fábrica (2 slots de módulo), não trocável"],
          ["MISC Prospector", "MISC", "Nave pequena", "1", "S1 trocável"],
          ["Gatac Hyūn", "Gatac", "Nave pequena", "1", "S1 trocável + salvage, 4 pods fixos de 8 SCU"],
          ["ARGO MOLE", "Argo Astronautics", "Nave média", "1 a 4", "3 torretas S2, cada uma trocável"],
      ], [0.16, 0.18, 0.14, 0.13, 0.39]),
      Spacer(1, 4),
      p("Do mais barato ao mais produtivo: mineração de mão (multi-tool) → ROC → Golem → Prospector ou Hyūn → MOLE.")]

H += [p("3. Como funciona o loop de mineração", "h1"),
      p("A mineração em nave tem quatro etapas: <b>prospecção</b> (escanear o depósito), <b>fratura</b> (levar a "
        "energia da rocha até a zona verde sem passar para o vermelho), <b>extração</b> (coletar os fragmentos) e, quase "
        "sempre, <b>refino</b> antes de vender."),
      p("O scanner mostra a composição do depósito a cerca de 3,5 km, e estreitando o feixe dá para identificar alvos a "
        "até cerca de 15 km. Três valores decidem se vale minerar:"),
      tabela(["Valor", "O que indica", "Regra prática"], [
          ["Composição", "Quanto da rocha é material útil e quanto é inerte", "Evite rochas com mais de ~30% de inerte"],
          ["Resistência", "Quão difícil é levar a energia até a zona verde", "Escolha o fit pelo grupo da rocha (seção 7)"],
          ["Instabilidade", "Quanto a energia oscila durante a carga", "Alta = gadget de estabilidade ou pule a rocha"],
      ], [0.2, 0.45, 0.35]),
      caixa("A qualidade do minério importa",
            "Desde o 4.10 a qualidade do minério acompanha a mercadoria até a venda. Prefira depósitos de qualidade "
            "alta (campo \"Quality\" no scanner) em vez de só volume, principalmente se o destino for crafting.", VERDE),
      caixa("Fluxo de escaneamento eficiente",
            "1) Escaneamento amplo de longe → 2) ache um grupo de rochas → 3) estreite o ângulo (cerca de 2°) para "
            "confirmar → 4) aproxime-se → 5) escaneie, quebre e escaneie de novo os fragmentos antes de extrair, para "
            "não gastar carga com pedaços de pouco valor.")]

H += [p("3.1 — O número que aparece no ping", "h2"),
      p("No modo de escaneamento (V), ao dar ping (TAB), sinais ainda não identificados aparecem como \"Unknown\" com um "
        "número. Esse número é sempre um múltiplo inteiro do valor-base de assinatura de um minério (tabela 3.2). Ele "
        "separa rapidamente sucata de rocha:"),
      tabela(["Padrão", "Exemplo", "Costuma ser", "O que fazer"], [
          ["Redondo", "2000, 4000, 8000, 10000", "Destroços e sucata (salvage)", "Ignore se o objetivo é minério"],
          ["Quebrado", "1700, 3440, 5700, 8750", "Asteroide ou depósito mineral", "Aproxime-se (~2 km) e escaneie"],
      ], [0.15, 0.27, 0.29, 0.29])]

linhas_sig = []
for nome, sig, *_ in MIN:
    mx = 2 if sig < 3300 else 3 if sig < 3500 else 4 if sig < 3700 else 5 if sig < 4000 else 6
    linhas_sig.append([nome] + [milhar(sig * k) if k <= mx else "—" for k in range(1, 7)])
H += [p("3.2 — Valor do ping por minério", "h2"),
      p("Divida o número do ping pelo valor-base de cada linha: se der inteiro (1, 2, 3...), esse é o minério provável. "
        "Quanto maior o múltiplo, mais rochas daquele minério no sinal."),
      tabela(["Minério", "×1", "×2", "×3", "×4", "×5", "×6"], linhas_sig, [0.22] + [0.13] * 6),
      caixa("Fonte",
            "Assinaturas conferidas no SCMINER (scminer.rocks) e na star-citizen.wiki. Não mudaram no 5.0. A CIG não "
            "publica esses valores; são dados extraídos do jogo pela comunidade.")]

linhas_pr = [[n, milhar(pr), NIV[i], NIV[r]] for n, _, pr, i, r in sorted(MIN, key=lambda m: -m[2])]
H += [p("3.3 — Preço, instabilidade e resistência por minério", "h2"),
      p("Preço-base de servidor no 5.0 (aUEC por SCU de minério refinado, SCMINER). Depois de identificar o minério pelo "
        "ping, já dá para saber se vale o desvio e o risco."),
      tabela(["Minério", "Preço-base (aUEC/SCU)", "Instabilidade", "Resistência"], linhas_pr, [0.28, 0.26, 0.23, 0.23]),
      Spacer(1, 4),
      p("O preço real varia por terminal: confira no terminal de venda ou no UEX Corp. <b>Só o Quantainium é volátil</b>: "
        "detona cerca de 15 minutos depois de minerado se não for refinado ou descarregado a tempo. Os outros minérios de "
        "instabilidade alta ou extrema são difíceis de fraturar, mas não decaem depois de extraídos.")]

H += [PageBreak(), p("4. Cabeças de laser", "h1"),
      p("O equilíbrio é sempre o mesmo: poder (vencer resistência), tamanho da janela ótima (facilidade de controle) e "
        "velocidade de extração."),
      tabela(["Linha", "Perfil", "Melhor uso"], [
          ["Helix (I e II)", "Poder bruto máximo (Helix I é o S1 mais forte)", "Rochas duras e extremas"],
          ["Hofstede (S1 e S2)", "Janela larga, equilibrada", "Uso geral: resolve a maioria das rochas"],
          ["Arbor (MH2)", "Janela larga e tolerante, instabilidade menor", "Rochas instáveis e extração com calma"],
          ["Lancet (MH1)", "Controle", "Alternativa ao Helix quando a rocha estoura"],
          ["Pitman", "S1 de fábrica do Golem, não trocável", "Exclusiva do Golem"],
      ], [0.2, 0.42, 0.38]),
      caixa("Cabeças craftadas",
            "Cabeças craftadas somam poder extra. Para craftar, priorize Siderox e Cobre (bônus de poder) em vez de "
            "Ferro (só durabilidade). O Siderox sai principalmente das Breaker Stations de Nyx. A reputação com a "
            "Shubin Interstellar libera os blueprints, incluindo o do Helix.")]

H += [p("5. Módulos", "h1"),
      p("Módulos passivos ficam sempre ativos; módulos ativos têm usos limitados e são acionados na hora da fratura. "
        "Módulos S1 (como Focus III e Rieger-C3) encaixam normalmente em cabeças S2."),
      tabela(["Módulo", "Tipo", "Efeito"], DADOS["modulos"], [0.2, 0.15, 0.65]),
      caixa("Onde comprar", NAVES["mole"]["kitNote"])]

H += [p("6. Gadgets", "h1"),
      p("O gadget é posicionado sobre o depósito e muda os atributos da rocha. Depois da quebra, recolha para reusar."),
      tabela(["Gadget", "Efeito", "Quando usar"], DADOS["gadgets"], [0.17, 0.5, 0.33]),
      caixa("Regra de ouro: um gadget por rocha",
            "Mais de um gadget no mesmo depósito arrisca uma explosão catastrófica. Minerando sozinho é ainda pior: "
            "não há ninguém para socorrer.", VERMELHO)]

H += [PageBreak(), p("7. Equipamento por nave e por tipo de rocha", "h1"),
      p("Os grupos de rocha estão na seção 8. A linha marcada com ★ na MOLE solo é a estação principal para aquele "
        "grupo; as outras são alternativas.")]

roc = NAVES["roc"]
H += [p("7.1 — Greycat ROC (veículo de solo)", "h2"), p(roc["tip"] + " " + roc["m"] + "."),
      tabela(["Item", "Escolha", "Detalhe"], roc["f"]["comuns"], [0.18, 0.42, 0.40])]

gol = NAVES["golem"]
H += [p("7.2 — Drake Golem (Pitman S1 fixa)", "h2"),
      p("A Pitman não é trocável, mas tem 2 slots de módulo e aceita gadgets. No 5.0 a cabeça voltou a ser a versão "
        "própria do Golem. O pod MC4 tem 20 SCU via blueprint. O Golem rende bem em rochas de resistência baixa e média; "
        "trate como especialista ágil, não como \"faz tudo\"."),
      fit_tabela(gol["f"])]

H += [p("7.3 — MISC Prospector e Gatac Hyūn (laser S1 trocável)", "h2"),
      p("A Prospector é a referência da mineração solo. A Hyūn usa o mesmo laser S1, então os fits são os mesmos; se a "
        "mineração não render, ela troca para salvage (tecla M). Como só há um laser, o fit precisa servir à sessão toda: "
        "na dúvida, use a Hofstede S1."),
      fit_tabela(DADOS["fits_s1"])]

mole = NAVES["mole"]
H += [p("7.4 — ARGO MOLE solo (3 torretas S2)", "h2"),
      p("Mesmo sozinho, equipe as três torretas uma vez e troque de assento conforme a rocha, em vez de ficar preso a "
        "um perfil só. Kit base das três estações:"),
      tabela(["Estação", "Cabeça · módulos", "Papel"], mole["kit"], [0.15, 0.45, 0.40]),
      Spacer(1, 4), p("Qual estação usar em cada tipo de rocha:"),
      fit_tabela(mole["f"])]

crew = NAVES["molecrew"]
H += [p("7.5 — ARGO MOLE tripulada", "h2"),
      p("Com tripulação, cada estação tem um operador fixo:"),
      tabela(["Papel", "Função"], [
          ["Piloto", "Escaneia de longe, posiciona a nave e acompanha o quadro geral"],
          ["Laser principal", "Controla a janela de fratura na rocha principal"],
          ["Laser de apoio", "Soma poder com cautela, sincronizado com o principal"],
          ["Utilitário", "Posiciona gadgets, escaneia fragmentos e faz a extração"],
      ], [0.25, 0.75]),
      Spacer(1, 4),
      fit_tabela(crew["f"]),
      caixa("Mais poder não corrige falta de coordenação",
            "Na MOLE tripulada, mais poder de laser não resolve falta de sincronia entre os operadores: só faz a fratura "
            "mal coordenada explodir mais rápido. Combinem sinais antes de acelerar a carga.", VERMELHO)]

H += [PageBreak(), p("8. Tipos de rocha: o que vale minerar", "h1"),
      tabela(["Grupo", "Minérios", "Como é"], [[g["n"], ", ".join(g["o"]), g["d"]] for g in GRUPOS], [0.24, 0.46, 0.30]),
      caixa("Alerta Quantainium",
            "É o único minério que decai depois de extraído. Defina a refinaria antes de fraturar, deixe o painel de "
            "volatilidade sempre à vista e não hesite em ejetar a carga se o tempo apertar. Desde o 4.10.3 há um alerta "
            "sonoro quando a carga fica instável.", VERMELHO)]

H += [p("9. Melhores locais para minerar", "h1"),
      tabela(["Sistema", "Local", "Destaque"], DADOS["locais"], [0.12, 0.28, 0.60]),
      Spacer(1, 4),
      p("Os spawns mudam a cada patch: escaneie sempre e deixe a rocha real decidir, em vez de confiar num ponto "
        "\"garantido\" de patches anteriores.")]

H += [p("10. Refino e venda", "h1"),
      p("Minério de nave passa pela refinaria antes de virar lucro. Nos terminais do refinery deck você escolhe a nave, "
        "as cargas e o método, recebe a cotação de rendimento, custo e tempo, confirma e depois busca o material "
        "refinado, que não aparece sozinho na nave. Gemas de mão e do ROC são vendidas direto, sem refino."),
      KeepTogether([p("10.1 — Métodos de refino", "h2"),
                    tabela(["Método", "Rendimento", "Tempo por unidade", "Custo-base (aUEC)", "Observação"],
                           DADOS["refino"], [0.27, 0.13, 0.17, 0.18, 0.25])]),
      caixa("Qual método escolher",
            "Sem pressa (e sem Quantainium no porão), Dinyx Solventation tem o melhor custo para 95% de rendimento, mas é "
            "o mais lento. Para lotes grandes ou quando o tempo importa, Ferron Exchange é o equilíbrio padrão: mesmo "
            "rendimento, bem mais rápido, custo intermediário."),
      p("10.2 — Refinarias", "h2"),
      p("Cada refinaria aplica um bônus ou penalidade de rendimento por minério, somado ao do método. Confira o "
        "modificador no terminal antes de um lote grande, porque muda de patch para patch."),
      tabela(["Sistema", "Estações com refinaria"], [
          ["Stanton (ArcCorp)", "ARC-L1, ARC-L2, ARC-L4"],
          ["Stanton (Crusader)", "CRU-L1"],
          ["Stanton (Hurston)", "HUR-L1, HUR-L2"],
          ["Stanton (microTech)", "MIC-L1, MIC-L2, MIC-L5"],
          ["Stanton (gateways)", "Pyro Gateway, Nyx Gateway, Terra Gateway"],
          ["Nyx", "Levski (a Refinery Shop de Levski vende Rieger-C3 e Surge)"],
          ["Pyro", "Ruin Station, Checkmate Station, Orbituary, Nyx Gateway, Stanton Gateway"],
      ], [0.25, 0.75]),
      Spacer(1, 4),
      *lista([
          "O material refinado não teleporta: planeje a viagem de volta com espaço de carga.",
          "Para crafting, refine pensando em rendimento e qualidade, não em velocidade.",
          "Some o modificador da estação ao rendimento do método antes de escolher onde refinar.",
      ])]

H += [KeepTogether([p("11. Checklist rápido de cada sessão", "h1"), *lista([
          "Escaneie de longe, estreite o feixe e só se aproxime de grupos que valem a pena.",
          "Confira composição, resistência, instabilidade e qualidade antes de investir tempo na rocha.",
          "Descubra o grupo da rocha (seção 8) e use o fit daquele grupo (seção 7).",
          "Use apenas UM gadget por depósito.",
          "Depois de quebrar, escaneie os fragmentos antes de extrair.",
          "Quantainium: refinaria definida antes de fraturar e olho no tempo de volatilidade.",
          "Nyx I no 5.0: muitos depósitos pequenos em campos de pedra; bom para ROC e mineração de mão.",
          "Construa reputação com a Shubin Interstellar para liberar blueprints de cabeças melhores.",
          "Pyro é rico em minério e em risco: vá com plano de fuga.",
          "MOLE tripulada: combinem sinais antes de acelerar a carga.",
      ]),
      Spacer(1, 6),
      p(f"Guia gerado para o patch {PATCH}, conferido em {CONFERIDO} contra as notas do 5.0, o hotfix de 23/12 "
        "(CL 13486822), o SCMINER e os dados da aba Mineração do SC Verse Guide.", "pc")])]

doc = SimpleDocTemplate(str(SAIDA), pagesize=A4, leftMargin=1.8 * cm, rightMargin=1.8 * cm,
                        topMargin=1.6 * cm, bottomMargin=1.8 * cm,
                        title=f"Guia de Mineração - Naves Jogáveis - Star Citizen {PATCH}",
                        author="SC Verse Guide", subject="Mineração em Star Citizen")
doc.build(H, onFirstPage=lambda c, d: None, onLaterPages=rodape)
print(SAIDA)
