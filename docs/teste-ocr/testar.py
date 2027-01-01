"""Testa a leitura do minério com o OCR real do Windows, num print do jogo (5.0, 4K, 3,200 sobre a etiqueta do HUD).

Uso: python docs/teste-ocr/testar.py [pasta com outros recortes, nome terminando em _NUMERO.png]
O OCR muda de resposta com pequenas diferenças na imagem; por isso a área é deslocada e reduzida (4K, 1440p, 1080p).
"""
import random
import re
import sys
import time
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from ponte_sc import ocr

assert ocr.numeros("9 3,200 | 90º") == [3200]
assert ocr.numeros("92,000")[0] == 2000 and 3200 in ocr.numeros("3, 2OO")
assert ocr.numeros("100.000000 s. | 4.7km | STRONG") == []

L = ocr.LeitorAssinatura()
assert L.disponivel, L.falta
random.seed(7)
largo = Image.open(Path(__file__).with_name("marcador-4k-3200.jpg")).convert("RGB")
casos = [("área larga", 3200, largo)]
for n in range(10):
    x, y = 461 + random.randint(-60, 60), random.randint(0, 60)
    r = largo.crop((x, y, x + 614, y + 907))
    casos += [(f"{rot} {n}", 3200, r.resize((int(614 * e), int(907 * e)), Image.LANCZOS))
              for rot, e in (("4K", 1), ("1440p", 2 / 3), ("1080p", .5))]
extras = []
for p in sorted(Path(sys.argv[1]).glob("*.png")) if len(sys.argv) > 1 else []:
    v = re.search(r"(?:marker|label_far)\D*_(\d{4,6})", p.name)
    if not v or "gone" in p.name:
        continue
    im = Image.open(p).convert("RGB")
    for rot, (w, h), e in (("1440p", (410, 605), 1), ("4K", (614, 907), 1.5)):
        for cor in ((15, 20, 28), (150, 190, 225)):
            f, q = Image.new("RGB", (w, h), cor), im.resize((int(im.width * e), int(im.height * e)), Image.LANCZOS)
            f.paste(q, ((w - q.width) // 2, h // 3))
            extras.append((f"{p.stem} {rot} {cor[0]}", int(v.group(1)), f))


def rodar(nome, lista, ler):
    bons = errados = 0
    t = time.perf_counter()
    for rot, v, im in lista:
        txt = ler(im)
        lido = L._escolher(ocr.numeros(txt))
        bons += lido == v
        errados += lido not in (v, None)
        if lido != v and nome != "antes":
            print("   ", rot, v, "->", lido, "|", txt[:120])
    print(f"{nome}: {bons}/{len(lista)} certos, {errados} com outro minério, {1000 * (time.perf_counter() - t) / len(lista):.0f} ms")
    return bons


import asyncio
for titulo, lista in (("PRINT DO JOGO", casos), ("OUTROS RECORTES", extras)):
    if lista:
        print(titulo)
        rodar("antes", lista, lambda im: asyncio.run(L._ler(L._preparar(im))))
        bons = rodar("agora", lista, L.ler_imagem)
        rodar("agora, segunda leitura seguida", lista, L.ler_imagem)
        rodar("agora, modo leve", lista, lambda im: L.ler_imagem(im, leve=True))
        if lista is casos and bons < len(casos):
            sys.exit("leitura pior que a esperada no print do jogo")
