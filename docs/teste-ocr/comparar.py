"""Compara jeitos de preparar a imagem com o OCR real do Windows. Uso: comparar.py PASTA_DOS_RECORTES"""
import asyncio, random, re, sys, time
from pathlib import Path
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, ImageOps
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from ponte_sc import ocr

pasta = Path(sys.argv[1])
L = ocr.LeitorAssinatura()
print("disponivel", L.disponivel, L.falta)
random.seed(7)
fs = sorted(p for p in pasta.glob("*.png") if re.search(r"marker|label_far", p.name) and "gone" not in p.name and re.search(r"_\d{4,6}", p.name))


def fundo(w, h, claro):
    im = Image.linear_gradient("L").resize((w, h))
    a, b = ((235, 245, 255), (40, 120, 200)) if claro else ((18, 22, 30), (60, 50, 40))
    im = ImageOps.colorize(im, a, b)
    n = Image.effect_noise((w // 6, h // 6), 60).resize((w, h)).convert("RGB")
    im = Image.blend(im, n, .18)
    d = ImageDraw.Draw(im)
    for _ in range(25):
        x, y = random.randrange(w), random.randrange(h)
        d.polygon([(x + random.randint(-60, 60), y + random.randint(-40, 40)) for _ in range(5)],
                  fill=tuple(random.randrange(20, 256) if claro else random.randrange(0, 120) for _ in "rgb"))
    im = im.filter(ImageFilter.GaussianBlur(1))
    f = ImageFont.truetype("arial.ttf", h // 50)
    d = ImageDraw.Draw(im)
    for i, t in enumerate(("260", "280", "300")):
        d.text((w * (i + .5) / 3, h * .8), t, fill="white", font=f)
    d.text((w * .1, h * .1), "4.7km", fill=(120, 230, 255), font=f)
    return im


def casos():
    largo = Image.open(Path(__file__).with_name("marcador-4k-3200.jpg")).convert("RGB")
    for n in range(6):       # o print real do jogo, com a área deslocada um pouco a cada vez
        x, y = 461 + random.randint(-50, 50), random.randint(0, 50)
        r = largo.crop((x, y, x + 614, y + 907))
        for rot, e in (("4K", 1), ("1440p", 2 / 3), ("1080p", .5)):
            yield f"REAL{n} {rot}", 3200, r.resize((int(614 * e), int(907 * e)), Image.LANCZOS)
    yield "REAL largo 4K", 3200, largo
    for p in fs:
        v = int(re.search(r"_(\d{4,6})", p.name).group(1))
        r = Image.open(p).convert("RGB")
        for rot, (w, h), e in (("1440p", (410, 605), 1), ("4K", (614, 907), 1.5)):
            for claro in (0, 1):
                f = fundo(w, h, claro)
                q = r.resize((int(r.width * e), int(r.height * e)), Image.LANCZOS)
                f.paste(q, ((w - q.width) // 2, int(h * .35)))
                yield f"{p.stem} {rot} {'claro' if claro else 'escuro'}", v, f


def menor(im):
    r, g, b = im.split()
    return ImageChops.darker(ImageChops.darker(r, g), b)


def cresce(g, e): return g.resize((int(g.width * e), int(g.height * e)), Image.BICUBIC)


def local(g, raio): return ImageOps.autocontrast(ImageChops.subtract(g, g.filter(ImageFilter.GaussianBlur(raio))), cutoff=(0, .3))


V = {"atual": L._preparar}
for e in (1, 2, 3):
    V[f"cinza{e}"] = lambda im, e=e: ImageOps.autocontrast(cresce(im.convert("L"), e))
    V[f"branco{e}"] = lambda im, e=e: ImageOps.autocontrast(cresce(menor(im), e))
    V[f"local{e}"] = lambda im, e=e: cresce(local(menor(im), max(6, im.height / 60)), e)
    V[f"localinv{e}"] = lambda im, e=e: ImageOps.invert(cresce(local(menor(im), max(6, im.height / 60)), e))

todos = list(casos())
ok = {k: set() for k in V}; ms = dict.fromkeys(V, 0.0); txt = {}
for k, prep in V.items():
    for nome, v, im in todos:
        t = time.perf_counter(); s = asyncio.run(L._ler(prep(im))); ms[k] += time.perf_counter() - t
        txt[k, nome] = s
        if v in ocr.numeros(s): ok[k].add(nome)
reais = {n for n, _, _ in todos if n.startswith('REAL')}
for k in V: print(f"{len(ok[k] & reais):3}/{len(reais)} reais ", f"{k:10} {len(ok[k]):3}/{len(todos)}  {1000*ms[k]/len(todos):.0f} ms")
import itertools
for a, b in sorted(itertools.combinations(V, 2), key=lambda p: -len(ok[p[0]] | ok[p[1]]))[:8]: print(a, b, len(ok[a] | ok[b]))
for nome, v, _ in todos:
    print("==", nome, v, "|", " ".join(k for k in V if nome in ok[k]) or "NENHUM")
    for k in ("atual", "cinza2", "branco2", "local2", "localinv2"):
        if nome not in ok[k]: print("    ", k, "->", txt[k, nome][:150])
