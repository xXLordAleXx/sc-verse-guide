"""Gera dados.js do mapa 3D.  uso: montar.py starmap_positions.json starmap.json textos.json saida.js
Fontes: scunpacked-data (posicoes e textos do jogo) e textos.json (historia em pt-BR)."""
import json, math, re, sys
pos, sm, tx, out = sys.argv[1:5]
E = json.load(open(pos))['entities']; S = {e['UUID']: e for e in json.load(open(sm))}
T = json.load(open(tx)); by = {e['uuid']: e for e in E}
FIX = {'Alumium': 'Alumínio', 'Aluminum': 'Alumínio', 'Aluminium': 'Alumínio', 'Tarantite': 'Taranite', 'Savrillium': 'Savrilium',
       'Gold': 'Ouro', 'Ice': 'Gelo', 'Copper': 'Cobre', 'Iron': 'Ferro', 'Quartz': 'Quartzo', 'Silicon': 'Silício', 'Tin': 'Estanho',
       'Titanium': 'Titânio', 'Tungsten': 'Tungstênio', 'Corundum': 'Corindo'}
SERV = [('Refinery', 'Refinaria'), ('Hospital', 'Hospital'), ('Clinic', 'Clínica'), ('Commodity', 'Compra e venda de carga'),
        ('Buy Vehicles', 'Venda de naves'), ('Buy and Rent', 'Venda e aluguel de naves'), ('Rent Vehicles', 'Aluguel de naves'), ('Buy Ship Items', 'Peças de nave'), ('Buy Armor', 'Armaduras'),
        ('Buy Weapons', 'Armas'), ('Buy Clothing', 'Roupas'), ('Food', 'Comida'), ('Vehicle Services', 'Reparo e abastecimento')]
TAM = ['S', 'M', 'L', 'XL']
SEC = [('n', 'Ship Mineables'), ('v', 'Ground Vehicle Mineables'), ('m', 'Hand Mineables'), ('h', 'Harvestables'), ('b', 'Creatures')]

def achar(uuid):
    d = (S.get(uuid, {}).get('Description') or '').replace('\\n', '\n'); r = {}
    for k, nome in SEC:
        m = re.search(r'Potential %s:?[ \t]*\n(.*?)(?=\n\s*Potential |\n\s*\n|\Z)' % nome, d, re.S)
        if not m: continue
        L = []
        for l in m[1].split('\n'):
            l = l.strip()
            if not l: continue
            cave = bool(re.search(r'cave', l, re.I)); l = re.sub(r'\s*\(.*?\)', '', l).strip()
            l = FIX.get(l, l); L.append(l + (' (cavernas)' if cave else ''))
        r[k] = list(dict.fromkeys(L))
    return r
def serv(uuid):
    a = {x['Name'] for x in S.get(uuid, {}).get('Amenities') or []}
    return [pt for en, pt in SERV if any(x.startswith(en) for x in a)]

def vagas(uuid):  # tamanhos de cada tipo de vaga: [["Hangar", "L"], ["Pista de pouso", "S e M"], ...]
    a = {x['Name'] for x in S.get(uuid, {}).get('Amenities') or []}; v = []
    for en, pt in (('Hangar ', 'Hangar'), ('Landing Pad ', 'Pista de pouso')):
        t = [z for z in TAM if en + z in a]
        if t: v.append([pt, ' e '.join(t)])
    return v + [[pt, ''] for en, pt in (('Docking', 'Doca'), ('Garage', 'Garagem')) if en in a]
saida = []; ids = {}
def add(e, k, pai=None, **x):
    o = {'id': re.sub(r'[^a-z0-9]+', '-', (e['system'][:3] + ' ' + e['name']).lower()).strip('-'), 's': e['system'], 'n': e['name'], 'k': k}
    base = o['id']; i = 2
    while o['id'] in ids: o['id'] = f'{base}-{i}'; i += 1
    ids[o['id']] = 1
    if pai: o['de'] = pai
    o['p'] = [round(e[c] / 1e9, 7) for c in 'xyz']
    o.update({a: b for a, b in x.items() if b}); saida.append(o); return o

obs = lambda e: round((S[e['uuid']].get('QuantumTravel') or {}).get('ObstructionRadius', 0) / 1e9, 6)
corpo = {}
for sis in ('stanton', 'pyro', 'nyx'):
    est = next(e for e in E if e['type'] == 'Star' and e['system'] == sis)
    corpo[est['uuid']] = add(est, 'estrela', r=round(S[est['uuid']]['Size'] / 1000), t=T[sis])['id']
for e in [e for e in E if e['type'] == 'Planet'] + [e for e in E if e['type'] == 'Moon']:
    pa = by.get(e['parent_uuid']); lua = bool(pa and pa['type'] == 'Planet')
    corpo[e['uuid']] = add(e, 'lua' if lua else 'planeta', corpo[pa['uuid']] if lua else None, r=round(S[e['uuid']]['Size'] / 1000), t=T[e['name']], a=achar(e['uuid']), o=obs(e))['id']
vistos = set()
for e in E:
    n, t, pa = e['name'], e['type'], by.get(e['parent_uuid'])
    if e['hidden'] or t in ('Star', 'Planet', 'Moon', 'unknown', 'LagrangePoint', 'JumpPoint', 'Asteroid') or 'UNINIT' in n or n.startswith(('Comm Array', '@')) or 'RSI Event' in n: continue
    pai = corpo.get(e['parent_uuid']) if pa and pa['type'] in ('Planet', 'Moon') else None
    if pai:
        d = math.dist([e[c] for c in 'xyz'], [pa[c] for c in 'xyz']) / S[pa['uuid']]['Size']
        if (n, pai) in vistos and t not in ('Manmade',): continue
        vistos.add((n, pai))
        k = 'cidade' if t == 'LandingZone' else 'estacao' if t.startswith('Manmade') and d > 1.01 else 'lugar'
        if d < .9 or d > 60: print('fora', n, d); continue
        add(e, k, pai, d=round(d, 3), sv=serv(e['uuid']), vg=vagas(e['uuid']))
    elif t == 'Asteroid_ValidQT': add(e, 'aglomerado')
    elif t.startswith('Manmade'):
        k = 'portal' if n.endswith('Gateway') else 'estacao'
        add(e, k, sv=serv(e['uuid']), vg=vagas(e['uuid']))
    else: print('ignorado', e['system'], t, n)
for o in saida:
    if o['n'] == 'Levski': o['t'] = T['Delamar']
ap = lambda i, n, r, ang, km: saida.append({'id': i, 's': 'nyx', 'n': n, 'k': 'planeta', 'p': [round(r * math.cos(ang), 3), round(r * math.sin(ang), 3), 0], 'r': km, 't': T[n], 'aprox': 1})
ap('nyx-nyx-ii', 'Nyx II', 27, 2.2, 1000); ap('nyx-nyx-iii', 'Nyx III', 58, 4.0, 5000)
FX = [(19.67,19.71,1),(19.82,19.91,24),(19.91,20.00,35),(20.07,20.18,23),(20.23,20.41,100),(20.41,20.54,33),(20.54,20.88,36),(20.88,21.05,26),(21.05,21.13,25),(21.13,21.30,33)]
cint = [{'id': 'halo', 's': 'stanton', 'n': 'Aaron Halo', 'k': 'cinturao', 'r0': 19.67, 'r1': 21.30, 'fx': FX, 't': T['halo'], 'a': {'n': ['Beryl', 'Agricium', 'Aslarite', 'Titânio', 'Quantainium']}, 'sem': 1},
        {'id': 'glaciem', 's': 'nyx', 'n': 'Glaciem Ring', 'k': 'cinturao', 'r0': 14.4, 'r1': 15.6, 'c': 15.0, 't': T['glaciem'], 'a': {'n': ['Torite', 'Ferro', 'Gelo', 'Bexalite', 'Lindinium', 'Savrilium']}},
        {'id': 'keeger', 's': 'nyx', 'n': 'Keeger Belt', 'k': 'cinturao', 'r0': 46.8, 'r1': 49.2, 'c': 48.0, 't': T['keeger'], 'a': {'n': ['Torite', 'Alumínio', 'Lindinium', 'Savrilium', 'Corindo']}},
        {'id': 'akiro', 's': 'pyro', 'n': 'Akiro Cluster', 'k': 'campo', 'p': [-1.534, 8.431, 0], 't': T['akiro'], 'sem': 1}]
open(out, 'w').write('window.MAPA=' + json.dumps(saida + cint, ensure_ascii=False, separators=(',', ':')).replace('},{"id"', '},\n{"id"') + ';\n')
import collections; print(collections.Counter((o['s'], o['k']) for o in saida)); print(len(open(out).read()))
