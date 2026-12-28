{
const $ = s => document.querySelector(s), esc = s => String(s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const D = window.MAPA, ID = new Map(D.map(o => [o.id, o])), T = window.THREE;
const SIS = {stanton:'Stanton', pyro:'Pyro', nyx:'Nyx'}, COR_SOL = {stanton:'#ffd9a0', pyro:'#ff8a48', nyx:'#d8e6ff'};
const VIS = {holograma:'Holograma', estaleiro:'Estaleiro', orbita:'Órbita'}, MODO = {holograma:0, estaleiro:1, orbita:2};
const calmo = matchMedia('(prefers-reduced-motion:reduce)'), estreito = matchMedia('(max-width:760px)');
const guardar = (k, v) => { try { localStorage.setItem('mapa3d-' + k, JSON.stringify(v)); } catch (e) {} };
const lembrar = (k, d) => { try { return JSON.parse(localStorage.getItem('mapa3d-' + k)) ?? d; } catch (e) { return d; } };
const semAcento = s => s.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
const num = (v, c = 1) => v.toLocaleString('pt-BR', {minimumFractionDigits:c, maximumFractionDigits:c});
const soma = p => Math.hypot(...p), dist = (a, b) => Math.hypot(a[0]-b[0], a[1]-b[1], a[2]-b[2]);
const TIPO = {estrela:'Estrela', planeta:'Planeta', lua:'Lua', estacao:'Estação', portal:'Portal de salto', cidade:'Cidade', lugar:'Lugar na superfície', aglomerado:'Aglomerado de asteroides', cinturao:'Cinturão de asteroides', campo:'Aglomerado de asteroides'};
// Dentro do app (aba Ao vivo > Mapa) a página do painel entrega a posição, a trilha e o aviso de saída do salto
const PONTE = (() => { try { return parent !== window && parent.mapaPonte || null; } catch (e) { return null; } })();
const TEMA_APP = () => { try { return localStorage.getItem('vg-tema') || 'holograma'; } catch (e) { return 'holograma'; } };
const PINOS = ['#ff5d73', '#4fd1ff', '#ffd24a', '#b58cff'];

let sis = 'stanton', sel = null, visual = lembrar('visual', 'orbita'), achados = new Set(), aba = null, marcando = false;
let cam = Object.assign({estacao:1, portal:1, cinturao:1, aglomerado:1, lugar:1, orbitas:1, nomes:1}, lembrar('camadas', {}));
let marcas = lembrar('marcas', []), corPino = PINOS[0], rota = {a:'sta-arc-l1-wide-forest-station', b:'sta-cru-l4-shallow-fields-station'}, voo = null;
if (PONTE) { visual = TEMA_APP(); document.body.classList.add('noapp'); }
if (!VIS[visual]) visual = 'orbita';
let faixa = 5, guia = null, saida = null, vivo = {}, aquiIds = [], estive = new Map();

/* ---------- cena ---------- */
let R;
try { R = new T.WebGLRenderer({canvas:$('#tela'), antialias:true, alpha:true, powerPreference:'high-performance'}); }
catch (e) { $('#aviso').textContent = 'Este navegador não conseguiu abrir gráficos 3D (WebGL).'; throw e; }
R.setClearColor(0, 0); R.setPixelRatio(Math.min(devicePixelRatio || 1, 2));
const C = new T.PerspectiveCamera(45, 1, .01, 3000), cena = new T.Scene();
const V3 = p => new T.Vector3(p[0], p[2], -p[1]);
const vis = {alvo:new T.Vector3(), d:95, th:.6, ph:.95}, meta = {alvo:new T.Vector3(), d:95, th:.6, ph:.95}, desvio = {x:0, y:0};
let itens = [], porId = new Map(), grupo = null, mats = [], solMat = [], estilos = [], sujo = 3, desenhoRota = null;
const css = v => getComputedStyle(document.body).getPropertyValue(v).trim();
const uni = {acc:{value:new T.Color()}, fundo:{value:new T.Color()}, modo:{value:2}, t:{value:0}};
const raio = km => .35 * Math.pow(km / 1000, .4);
const esfera = new T.SphereGeometry(1, 96, 64);
const linha = (pts, papel, op) => { const m = new T.LineBasicMaterial({transparent:true, opacity:op, depthWrite:false}); estilos.push([m, papel]); return new T.Line(new T.BufferGeometry().setFromPoints(pts), m); };
const circulo = (r, papel, op) => linha(Array.from({length:257}, (_, i) => new T.Vector3(Math.cos(i/128*Math.PI)*r, 0, Math.sin(i/128*Math.PI)*r)), papel, op);
const brilhoTex = (() => { const c = document.createElement('canvas'); c.width = c.height = 128; const x = c.getContext('2d'), g = x.createRadialGradient(64,64,0,64,64,64); g.addColorStop(0,'rgba(255,255,255,1)'); g.addColorStop(.22,'rgba(255,255,255,.42)'); g.addColorStop(.5,'rgba(255,255,255,.1)'); g.addColorStop(1,'rgba(255,255,255,0)'); x.fillStyle = g; x.fillRect(0,0,128,128); return new T.CanvasTexture(c); })();
const pontoTex = (() => { const c = document.createElement('canvas'); c.width = c.height = 32; const x = c.getContext('2d'), g = x.createRadialGradient(16,16,0,16,16,16); g.addColorStop(0,'#fff'); g.addColorStop(.45,'rgba(255,255,255,.85)'); g.addColorStop(1,'rgba(255,255,255,0)'); x.fillStyle = g; x.fillRect(0,0,32,32); return new T.CanvasTexture(c); })();
const sorte = s => () => (s = (s * 16807) % 2147483647) / 2147483647;

{ // céu
  const r = sorte(7), p = [];
  for (let i = 0; i < 2600; i++) { const u = r()*2-1, a = r()*6.2832, k = Math.sqrt(1-u*u); p.push(k*Math.cos(a)*1500, u*1500, k*Math.sin(a)*1500); }
  const g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute(p, 3));
  const m = new T.PointsMaterial({size:1.5, sizeAttenuation:false, transparent:true, opacity:.55, depthWrite:false}); cena.ceu = new T.Points(g, m); cena.add(cena.ceu);
}
function corpo(o, r) {
  const c = CORPOS[o.n] || {c:['#777','#999','#bbb'], esc:3}, u = Object.assign({}, uni);
  const cor = h => ({value:new T.Color(h)});
  Object.assign(u, {c1:cor(c.c[0]), c2:cor(c.c[1]), c3:cor(c.c[2]), cm:cor(c.cm || '#000'), car:cor(c.ar || '#8898a8'), temar:{value:c.ar ? 1 : 0}, mar:{value:c.mar || 0}, polo:{value:c.polo || 0}, gas:{value:c.gas || 0}, cid:{value:c.cid || 0}, esc:{value:c.esc}, sem:{value:(o.n.length * 7.3 + o.n.charCodeAt(1)) % 50}, sel:{value:0}});
  const m = new T.Mesh(esfera, new T.ShaderMaterial({uniforms:u, vertexShader:VERT, fragmentShader:FRAG, extensions:{derivatives:true}}));
  m.scale.setScalar(r); if (o.n === 'Wala') m.scale.set(r*1.1, r*.94, r*.94);
  if (c.ar) { const a = new T.Mesh(esfera, new T.ShaderMaterial({uniforms:u, vertexShader:VERT, fragmentShader:FRAG_AR, side:T.BackSide, transparent:true, blending:T.AdditiveBlending, depthWrite:false})); a.scale.setScalar(1.09); m.add(a); }
  return m;
}
function pedras(n, faz, tam, papel, op, semente) { // pontos + pedras sólidas para quando chega perto
  const r = sorte(semente), p = [], g = new T.BufferGeometry(); for (let i = 0; i < n; i++) p.push(...faz(r));
  g.setAttribute('position', new T.Float32BufferAttribute(p, 3));
  const m = new T.PointsMaterial({size:tam*1.9, map:pontoTex, transparent:true, opacity:op, depthWrite:false}); m.onBeforeCompile = s => { s.vertexShader = s.vertexShader.replace('#include <logdepthbuf_vertex>', 'gl_PointSize = min(gl_PointSize, ' + (5*R.getPixelRatio()).toFixed(1) + ');\n#include <logdepthbuf_vertex>'); };
  estilos.push([m, papel]);
  const pts = new T.Points(g, m); grupo.add(pts); return pts;
}
function rochas(n, faz, tam, semente) {
  const r = sorte(semente), m = new T.MeshPhongMaterial({flatShading:true, shininess:4}); estilos.push([m, 'rocha']);
  const I = new T.InstancedMesh(new T.IcosahedronGeometry(1, 0), m, n), o = new T.Object3D();
  for (let i = 0; i < n; i++) { o.position.set(...faz(r)); o.rotation.set(r()*6, r()*6, r()*6); const s = tam*(.35+r()*r()*1.6); o.scale.set(s, s*(.6+r()*.5), s*(.7+r()*.5)); o.updateMatrix(); I.setMatrixAt(i, o.matrix); }
  I.frustumCulled = false; grupo.add(I); return I;
}
function item(o, pos, r = 0, extra = {}) { const i = Object.assign({o, pos, r}, extra); itens.push(i); porId.set(o.id, i); return i; }

function montar() {
  if (grupo) { cena.remove(grupo); grupo.traverse(x => { if (x.geometry && x.geometry !== esfera) x.geometry.dispose(); if (x.material) x.material.dispose(); }); }
  grupo = new T.Group(); cena.add(grupo); itens = []; porId = new Map(); estilos = []; solMat = []; desenhoRota = null; $('#nomes').textContent = '';
  const S = D.filter(o => o.s === sis), org = grupo.orbitas = new T.Group(); grupo.add(org);
  // estrela
  const e = S.find(o => o.k === 'estrela'), sm = new T.ShaderMaterial({uniforms:Object.assign({cor:{value:new T.Color(COR_SOL[sis])}}, uni), vertexShader:VERT, fragmentShader:FRAG_SOL});
  const sol = new T.Mesh(esfera, sm); sol.scale.setScalar(1.6); grupo.add(sol);
  const halo = new T.Sprite(new T.SpriteMaterial({map:brilhoTex, blending:T.AdditiveBlending, depthWrite:false, transparent:true})); halo.scale.setScalar(15); grupo.add(halo); grupo.halo = halo;
  grupo.add(new T.PointLight(0xffffff, 1.3), new T.AmbientLight(0xffffff, .5)); item(e, new T.Vector3(), 1.6, {mesh:sol});
  // planetas
  for (const o of S.filter(o => o.k === 'planeta')) {
    const r = raio(o.r), pos = V3(o.p), m = corpo(o, r); m.position.copy(pos); grupo.add(m); item(o, pos, r, {mesh:m, r0:r, e0:m.scale.clone()});
    const c = circulo(soma(o.p), 'orbita', o.aprox ? .22 : .5); org.add(c);
    const luas = S.filter(l => l.de === o.id && l.k === 'lua').sort((a, b) => dist(a.p, o.p) - dist(b.p, o.p));
    luas.forEach((l, i) => {
      const dir = V3(l.p).sub(pos).normalize(), rd = r + .32 + i * Math.min(.34, .2 + r * .16), rl = raio(l.r) * .42, lp = pos.clone().addScaledVector(dir, rd);
      const lm = corpo(l, rl); lm.position.copy(lp); grupo.add(lm); item(l, lp, rl, {mesh:lm, lua:1});
      const lc = circulo(rd, 'orbita', .32); lc.position.copy(pos); org.add(lc); porId.get(l.id).orb = lc;
    });
  }
  // o que fica em volta ou em cima de um corpo
  for (const o of S.filter(o => o.de && o.k !== 'lua')) {
    const p = porId.get(o.de), dir = V3(o.p).sub(V3(p.o.p)).normalize(), sup = o.k !== 'estacao';
    item(o, p.pos.clone().addScaledVector(dir, p.r * (sup ? 1.006 : Math.max(1.16, o.d))), 0, {pai:p, dir, sup});
  }
  // soltos no espaço
  for (const o of S.filter(o => !o.de && ['estacao','portal','aglomerado','campo'].includes(o.k))) {
    const pos = V3(o.p); item(o, pos);
    if (Math.abs(pos.y) > 1) org.add(linha([pos, new T.Vector3(pos.x, 0, pos.z)], 'orbita', .6));
    if (o.k === 'campo') { const f = r => { const a = r()*6.28, b = Math.pow(r(), .6)*.55, h = (r()-.5)*.3; return [pos.x+Math.cos(a)*b, h, pos.z+Math.sin(a)*b]; }; pedras(500, f, .025, 'pedra', .8, 5); rochas(160, f, .012, 9); }
  }
  // cinturões
  grupo.cintos = [];
  
  for (const o of S.filter(o => o.k === 'cinturao')) {
    const tot = o.fx ? o.fx.reduce((s, f) => s + (f[1]-f[0])*f[2], 0) : 0;
    const rr = r => { if (!o.fx) { const g = (r()+r()+r())/3; return o.r0+(o.r1-o.r0)*g; } let x = r()*tot; for (const f of o.fx) { x -= (f[1]-f[0])*f[2]; if (x <= 0) return f[0]+(f[1]-f[0])*r(); } return o.r1; };
    const f = r => { const a = r()*6.2832, k = rr(r); return [Math.cos(a)*k, (r()+r()-1)*.22, Math.sin(a)*k]; };
    const n = o.id === 'keeger' ? 16000 : 12000;
    grupo.cintos.push(pedras(n, f, .07, 'pedra', .75, 11), rochas(1500, f, .028, 23));
    for (const k of [o.r0, o.r1]) { const c = circulo(k, 'cinto', .45); grupo.add(c); grupo.cintos.push(c); }
    const a = {halo:-2.35, glaciem:.5, keeger:1.0}[o.id]; item(o, new T.Vector3(Math.cos(a)*(o.r0+o.r1)/2, 0, Math.sin(a)*(o.r0+o.r1)/2));
  }
  const y = porId.get('sta-yela');
  if (y) pedras(1600, r => { const a = r()*6.2832, k = y.r*(1.55+r()*.95); return [y.pos.x+Math.cos(a)*k, y.pos.y+(r()-.5)*.006, y.pos.z+Math.sin(a)*k]; }, .006, 'pedra', .9, 31);
  // marcas da pessoa
  marcas.filter(m => m.s === sis).forEach(porMarca);
  // etiquetas
  itens.forEach(etiqueta);
  pintar(); tracarRota(); camadas(); sujo = 3;
}
function porMarca(m) {
  let pos, extra = {};
  if (m.de && porId.get(m.de)) { const p = porId.get(m.de); if (m.dir) { extra = {pai:p, dir:new T.Vector3(...m.dir), sup:1}; pos = p.pos.clone().addScaledVector(extra.dir, p.r*1.006); } else pos = p.pos.clone(); }
  else pos = new T.Vector3(...(m.pos || [0,0,0]));
  return item({id:m.id, s:m.s, n:m.nome, k:'marca', cor:m.cor}, pos, 0, extra);
}
const PRIO = {planeta:9, estrela:8, marca:8.5, cinturao:8.2, campo:6.5, portal:7, cidade:6.4, lua:6, estacao:5, lugar:2, aglomerado:1};
function etiqueta(i) {
  const b = document.createElement('button'); b.type = 'button'; b.className = 'n ' + i.o.k; b.dataset.id = i.o.id; b.setAttribute('aria-label', i.o.n + ', ' + (TIPO[i.o.k] || 'Marca'));
  const s = document.createElement('span'); s.textContent = i.o.n.replace(/ Station$/, ''); b.append(s); if (i.o.cor) b.style.setProperty('--c', i.o.cor);
  b.hidden = true; i.el = b; i.w = i.o.n.length * 7.4 + 26; i.pr = /Wikelo/.test(i.o.n) ? .5 : PRIO[i.o.k] || 1; $('#nomes').append(b);
}
function pintar() { // cores do visual escolhido
  document.body.dataset.visual = visual; const m = MODO[visual], acc = css('--acc'), ink = css('--ink');
  uni.modo.value = m; uni.acc.value.set(acc); uni.fundo.value.set(css('--bg'));
  const P = {orbita:[acc, m === 2 ? '#a89cb8' : acc][1], cinto:css('--good'), pedra:[acc, '#c9c3b0', '#d8bfa0'][m], rocha:['#5f9fc0', '#a7a292', '#a68a72'][m], rota:acc};
  for (const [x, p] of estilos) { x.color.set(P[p] || p); if (p === 'pedra') x.blending = m === 1 ? T.NormalBlending : T.AdditiveBlending; x.needsUpdate = true; }
  cena.ceu.material.color.set(m === 1 ? '#8a877a' : ink); cena.ceu.material.opacity = [.35, .22, .7][m];
  if (grupo) { grupo.halo.material.color.set([acc, acc, COR_SOL[sis]][m]); grupo.halo.material.opacity = [.5, .12, .95][m]; }
  sujo = 3;
}
function camadas() { grupo.orbitas.visible = !!cam.orbitas; grupo.cintos.forEach(x => x.visible = !!cam.cinturao); sujo = 3; }

/* ---------- câmera ---------- */
const limites = () => { const i = porId.get(sel), n = i && meta.alvo.distanceTo(i.pos) < .01 ? (i.r ? i.r*1.5 : .12) : .3; return [Math.max(.08, n), 240]; };
function zoom(f) { const [a, b] = limites(); meta.d = Math.min(b, Math.max(a, meta.d*f)); if (meta.d > 75) meta.alvo.lerp(new T.Vector3(), .35); sujo = 3; }
function voar(i) {
  meta.alvo.copy(i.pos); const k = i.o.k;
  meta.d = i.r ? (k === 'estrela' ? 9 : k === 'lua' ? i.r*5.2 : i.r0*5) : i.sup ? i.pai.r*3.2 : i.pai ? i.pai.r*4 : k === 'cinturao' ? 3.4 : k === 'campo' ? 2 : 5;
  const giro = v => Math.atan2(v.x, v.z), perto = a => { let d = a - meta.th; d -= Math.round(d/6.2832)*6.2832; meta.th += d; };
  if (i.sup) { meta.alvo.copy(i.pai.pos); perto(giro(i.dir)); meta.ph = Math.min(2.6, Math.max(.4, Math.acos(i.dir.y))); }
  else if (k === 'planeta' || k === 'lua') { perto(giro(i.pos.clone().negate()) + .65); meta.ph = 1.25; }
  else if (k === 'cinturao') { perto(giro(i.pos) + .5); meta.ph = 1.2; }
  if (calmo.matches) { vis.alvo.copy(meta.alvo); vis.d = meta.d; vis.th = meta.th; vis.ph = meta.ph; }
  sujo = 3;
}
function inicio() { sel = null; achados.clear(); fechar(); meta.alvo.set(0, 0, 0); meta.d = {stanton:112, pyro:170, nyx:150}[sis] * (innerWidth < innerHeight ? 1.75 : 1); meta.ph = .92; marcarSel(); }
let W = 1, H = 1;
function medir() { W = $('#palco').clientWidth; H = $('#palco').clientHeight; R.setSize(W, H, false); C.aspect = W/H; sujo = 3; }
new ResizeObserver(medir).observe($('#palco'));

/* ---------- desenho ---------- */
const v = new T.Vector3(), w = new T.Vector3(); let ant = 0, q = 0;
const corpos = () => itens.filter(i => i.mesh && i.mesh.visible);
function tapado(i, bs) { // algum planeta na frente?
  w.copy(i.pos).sub(C.position); const L = w.length(); w.divideScalar(L);
  for (const b of bs) { if (b === i) continue; v.copy(b.pos).sub(C.position); const t = v.dot(w); if (t <= 0 || t >= L - b.r*.25) continue; const d2 = v.lengthSq() - t*t, rr = b.r*.985; if (d2 < rr*rr) return true; }
  return false;
}
function nomes() {
  const foco = sel && porId.get(sel), pai = foco ? (foco.pai || foco) : null, ocup = [], lista = [], bs = corpos();
  const lar = $('#nomes');
  for (const i of itens) {
    const k = i.o.k; let ok = true; const eu = i.o.id === sel || i.o.id === aquiIds[0] || (achados.has(i.o.id) && (!i.lua || C.position.distanceTo(i.pos) < 28));
    if (!eu) {
      if (cam[k] === 0) ok = false;
      else if (k === 'cidade' && !cam.lugar) ok = false;
      else if (k === 'lugar' || k === 'cidade') ok = i.pai === pai && C.position.distanceTo(i.pai.pos) < i.pai.r*9;
      else if (k === 'lua') ok = C.position.distanceTo(i.pos) < 26;
      else if (/Wikelo/.test(i.o.n)) ok = C.position.distanceTo(i.pos) < 40;
      else if (i.pai && k === 'estacao') ok = C.position.distanceTo(i.pos) < i.pai.r*16;
      else if (k === 'aglomerado') ok = C.position.distanceTo(i.pos) < 60;
    }
    if (ok) { v.copy(i.pos).project(C); if (v.z > 1 || Math.abs(v.x) > 1.05 || Math.abs(v.y) > 1.05) ok = false; else { i.x = (v.x+1)/2*W; i.y = (1-v.y)/2*H; } }
    if (ok && !i.mesh) { if (i.sup) { w.copy(C.position).sub(i.pos); if (w.dot(i.dir) < 0) ok = false; } if (ok && tapado(i, bs)) ok = false; }
    else if (ok && tapado(i, bs)) ok = false;
    if (!ok) { if (!i.el.hidden) i.el.hidden = true; continue; }
    lista.push(i); i.p2 = i.pr + (eu ? 20 : 0);
  }
  lista.sort((a, b) => b.p2 - a.p2);
  for (const i of lista) {
    let x = i.x - 10.5, y = i.y - 10.5, h = 21, w2 = i.w;
    if (i.mesh) { const dd = C.position.distanceTo(i.pos), rp = i.r/dd*H/(2*Math.tan(C.fov*Math.PI/360)); w2 = i.o.n.length*9; x = i.x - w2/2; y = i.y + rp + 6; if (rp > H*.42) { i.el.hidden = true; continue; } }
    const livre = !ocup.some(o => x < o[2] && x+w2 > o[0] && y < o[3] && y+h > o[1]);
    const mudo = !(i.o.id === sel || (achados.has(i.o.id) && livre)) && (!cam.nomes || !livre);
    if (mudo && i.mesh) { i.el.hidden = true; continue; }
    if (mudo && ocup.some(o => i.x > o[0]-3 && i.x < o[2]+3 && i.y > o[1]-3 && i.y < o[3]+3)) { i.el.hidden = true; continue; }
    ocup.push(mudo ? [x+4, y+4, x+17, y+17] : [x, y, x+w2, y+h]);
    i.el.hidden = false; i.el.classList.toggle('mudo', mudo); i.el.style.transform = `translate(${x.toFixed(1)}px,${y.toFixed(1)}px)`;
  }
}
function quadro(t, forcar) {
  const dt = Math.max(0, Math.min(.05, (t-ant)/1000 || .016)); ant = t; q++;
  const k = calmo.matches ? 1 : 1-Math.exp(-dt*5.5);
  const an = vis.alvo.distanceTo(meta.alvo)/vis.d + Math.abs(Math.log(vis.d/meta.d)) + Math.abs(vis.th-meta.th) + Math.abs(vis.ph-meta.ph);
  vis.alvo.lerp(meta.alvo, k); vis.d *= Math.pow(meta.d/vis.d, k); vis.th += (meta.th-vis.th)*k; vis.ph += (meta.ph-vis.ph)*k;
  const ab = !$('#painel').hidden, dx = ab && !estreito.matches ? 197 : 0, dy = ab && estreito.matches ? H*.27 : 0;
  desvio.x += (dx-desvio.x)*k; desvio.y += (dy-desvio.y)*k;
  if (voo) passo(dt);
  if (an > .0008 || Math.abs(dx-desvio.x)+Math.abs(dy-desvio.y) > .5 || voo) sujo = 3;
  if (!forcar && sujo <= 0 && (calmo.matches || q % 4)) return;
  const mexeu = sujo > 0; sujo--;
  uni.t.value = calmo.matches ? 0 : t/1000;
  C.position.set(vis.alvo.x + vis.d*Math.sin(vis.ph)*Math.sin(vis.th), vis.alvo.y + vis.d*Math.cos(vis.ph), vis.alvo.z + vis.d*Math.sin(vis.ph)*Math.cos(vis.th));
  C.lookAt(vis.alvo); C.near = Math.max(.005, vis.d*.01); C.setViewOffset(W, H, desvio.x, desvio.y, W, H); C.updateMatrixWorld(); cena.ceu.position.copy(C.position);
  // de longe, os planetas crescem para continuar visíveis; as luas somem
  for (const i of itens) if (i.mesh) { const d = C.position.distanceTo(i.pos);
    if (i.r0) { i.r = Math.max(i.r0, Math.min(i.r0*7, d*.0125*Math.sqrt(i.r0/.35))); i.mesh.scale.copy(i.e0).multiplyScalar(i.r/i.r0); }
    else if (i.lua) i.mesh.visible = i.orb.visible = d < 28; }
  R.render(cena, C); if (mexeu || forcar) nomes();
}
const roda = t => { quadro(t); if (!window.PARADO) requestAnimationFrame(roda); };

/* ---------- rota ---------- */
const FAIXA = o => o.fx ? o.fx[faixa-1] : null;
function cruza(A, B, r) { const dx = B[0]-A[0], dy = B[1]-A[1], a = dx*dx+dy*dy, b = 2*(A[0]*dx+A[1]*dy), c = A[0]*A[0]+A[1]*A[1]-r*r, d = b*b-4*a*c; if (d <= 0) return []; const s = Math.sqrt(d); return [(-b-s)/2/a, (-b+s)/2/a]; }
function trechos(A, B, r0, r1) { // pedaços da rota (0 a 1) com distância da estrela entre r0 e r1
  const c = [0, 1, ...cruza(A, B, r0), ...cruza(A, B, r1)].filter(t => t >= 0 && t <= 1).sort((a, b) => a-b), o = [];
  for (let i = 1; i < c.length; i++) { const m = (c[i]+c[i-1])/2, r = Math.hypot(A[0]+(B[0]-A[0])*m, A[1]+(B[1]-A[1])*m); if (c[i]-c[i-1] > 1e-6 && r > r0 && r < r1) o.push([c[i-1], c[i]]); }
  return o;
}
const destinos = s => D.filter(o => o.s === s && !o.aprox && (o.k === 'planeta' || o.k === 'lua' || o.k === 'portal' || (o.k === 'estacao' && !/Wikelo|Transit Point/.test(o.n)))).sort((a, b) => a.n.localeCompare(b.n));
// corpos que atrapalham a reta de a até b (o jogo não salta através deles); ids = lugares de saída e chegada
function bloqueios(a, b, s, ids) {
  const tot = dist(a, b), d = b.map((x, i) => x-a[i]);
  return D.filter(o => o.s === s && (o.k === 'estrela' || o.o) && !ids.includes(o.id) && !ids.includes(o.de)).filter(o => {
    const t = o.p.reduce((s, x, i) => s+(x-a[i])*d[i], 0)/(tot*tot); if (t <= 0 || t >= 1) return false;
    return dist(o.p, a.map((x, i) => x+d[i]*t)) < (o.k === 'estrela' ? o.r/1e6 : o.o); });
}
function calc(a, b) {
  const A = ID.get(a), B = ID.get(b); if (!A || !B || a === b || A.s !== B.s) return null;
  const tot = dist(A.p, B.p), cr = [];
  for (const o of D.filter(o => o.s === A.s && o.k === 'cinturao')) {
    const plano = t => Math.abs(A.p[2]+(B.p[2]-A.p[2])*t) < .015, f = FAIXA(o);
    const tr = f ? trechos(A.p, B.p, f[0], f[1]) : cruza(A.p, B.p, o.c).filter(t => t > 0 && t < 1).map(t => [t, t]);
    tr.filter(x => plano((x[0]+x[1])/2)).forEach(x => cr.push({o, t0:x[0], t1:x[1]}));
  }
  const bloq = bloqueios(A.p, B.p, A.s, [a, b, A.de, B.de]);
  return {A, B, tot, cr, bloq};
}

/* ---------- ponto de salto: como chegar num ponto que o jogo não marca ----------
   O jogo só deixa mirar em destinos dele. Um salto resolve quando o ponto cai na reta entre dois destinos.
   Fora disso, dois saltos: sai do primeiro no lugar P em que a reta de P até outro destino C passa pelo ponto. */
const ERRO_SAIDA = .1; // quanto uma pessoa costuma errar na hora de sair do primeiro salto, em Gm
function passa(a, b, x) { const tam = dist(a, b), t = Math.min(1, Math.max(0, x.reduce((s, v, i) => s+(v-a[i])*(b[i]-a[i]), 0)/(tam*tam))); return {tam, falta:tam*(1-t), erro:dist(x, a.map((v, i) => v+(b[i]-v)*t))}; }
function comoChegar(x, s, de) { // de: null (qualquer lugar), id de um lugar ou [x,y,z] de onde a pessoa está
  const N = destinos(s), solto = Array.isArray(de), org = solto ? [{id:null, n:'onde você está', p:de}] : de ? N.filter(o => o.id === de) : N, um = [], dois = [];
  const etapa = (A, B, a, falta) => ({de:A.n, para:B.n, ida:A.id, idb:B.id, a, b:B.p, falta, perc:dist(a, B.p)-falta});
  for (const A of org) for (const B of N) {
    if (A === B) continue; const q = passa(A.p, B.p, x), min = solto ? .02 : .3;
    if (q.tam < min) continue;
    if (q.falta > .02 && q.tam-q.falta > min) um.push({etapas:[etapa(A, B, A.p, q.falta)], erro:q.erro, nota:q.erro+.002*(q.tam-q.falta)});
    if (Math.abs(A.p[2]) > .05 || Math.abs(B.p[2]) > .05) continue;
    const ux = B.p[0]-A.p[0], uy = B.p[1]-A.p[1];
    for (const C of N) {
      if (C === A || C === B || Math.abs(C.p[2]) > .05) continue;
      const vx = x[0]-C.p[0], vy = x[1]-C.p[1], det = ux*vy-uy*vx, xc = Math.hypot(vx, vy); if (Math.abs(det) < 1e-6 || xc < .02) continue;
      const wx = C.p[0]-A.p[0], wy = C.p[1]-A.p[1], t = (wx*vy-wy*vx)/det, k = (wx*uy-wy*ux)/det; // A + t(B-A) = C + k(X-C)
      if (k <= 1 || t <= 0 || t >= 1) continue;
      const pc = k*xc, px = pc-xc, ap = t*q.tam; if (px < .15 || ap < min || q.tam-ap < .1) continue;
      const sen = Math.abs(det)/(q.tam*xc), erro = ERRO_SAIDA*sen*xc/pc, P = A.p.map((v, i) => v+(B.p[i]-v)*t);
      dois.push({erro, nota:erro+.012+.002*(ap+px), A, B, C, P, fb:q.tam-ap, xc});
    }
  }
  const livre = (a, b, ids) => !bloqueios(a, b, s, ids).length, pares = o => D.filter(d => d.id === o.id || d.id === o.de).map(d => d.id);
  const pega = (l, ok, n) => { const r = [], ja = new Set(); for (const c of l.sort((a, b) => a.nota-b.nota).slice(0, 4000)) { if (r.length >= n) break; const e = c.etapas ? c.etapas[0].ida : c.A.id; if (!solto && ja.has(e)) continue; if (ok(c)) { r.push(c); ja.add(e); } } return r; };
  const L1 = pega(um, c => { const e = c.etapas[0]; return livre(e.a, e.b, [...pares({id:e.ida, de:(ID.get(e.ida)||{}).de}), ...pares(ID.get(e.idb))]); }, 2);
  const L2 = pega(dois, c => livre(c.A.p, c.B.p, [...pares(c.A), ...pares(c.B)]) && livre(c.P, c.C.p, pares(c.C)), 3).map(c => ({erro:Math.max(c.erro, passa(c.P, c.C.p, x).erro), nota:c.nota, etapas:[etapa(c.A, c.B, c.A.p, c.fb), etapa({n:'onde você parou', id:null}, c.C, c.P, c.xc)]}));
  const bons = L1.filter(c => c.erro < .1 || !L2.length); return [...bons, ...L2].sort((a, b) => a.nota-b.nota).slice(0, 3);
}
function rumo(a, x, s) { // destino do jogo mais perto da direção do ponto, e quantos graus virar a partir dele
  const u = x.map((v, i) => v-a[i]), L = Math.hypot(...u); let m = null;
  for (const o of destinos(s)) { const w = o.p.map((v, i) => v-a[i]), l = Math.hypot(...w); if (l < .001) continue; const g = Math.acos(Math.min(1, Math.max(-1, w.reduce((t, v, i) => t+v*u[i], 0)/l/L)))*57.2958; if (!m || g < m.g) m = {o, g, esq:w[0]*u[1]-w[1]*u[0] > 0}; }
  return m;
}
const longe = gm => gm >= 1 ? num(gm, 2)+' milhões de km' : gm*1e6 >= 10000 ? num(gm*1000, 0)+' mil km' : num(gm*1e6, 0)+' km';
const tempo = s => s < 90 ? num(s, 0)+' s' : s < 5400 ? num(s/60, 0)+' min' : s < 172800 ? num(s/3600, 0)+' horas' : num(s/86400, 0)+' dias';
const posMarca = m => m.pos ? [m.pos[0], -m.pos[2], 0] : null;
function tracarRota() {
  if (desenhoRota) { grupo.remove(desenhoRota); desenhoRota = null; } sujo = 3;
  if (voo ? voo.plano : aba === 'guia') { if (guia && guia.m.s === sis) tracarGuia(); return; }
  const x = aba === 'rota' || voo ? calc(rota.a, rota.b) : null; if (!x || x.A.s !== sis) return;
  const g = desenhoRota = new T.Group(), a = porId.get(rota.a).pos, b = porId.get(rota.b).pos, em = t => a.clone().lerp(b, t), dir = b.clone().sub(a);
  const tubo = (t0, t1, cor, r) => { const L = Math.max(.02, dir.length()*(t1-t0)), m = new T.Mesh(new T.CylinderGeometry(r, r, L, 8), new T.MeshBasicMaterial({color:cor})); m.position.copy(em((t0+t1)/2)); m.quaternion.setFromUnitVectors(new T.Vector3(0,1,0), dir.clone().normalize()); g.add(m); };
  tubo(0, 1, css('--acc'), .035); x.cr.forEach(c => tubo(c.t0, c.t1, css('--good'), .13));
  const nave = new T.Mesh(new T.ConeGeometry(.22, .7, 12), new T.MeshBasicMaterial({color:'#fff'})); nave.quaternion.setFromUnitVectors(new T.Vector3(0,1,0), dir.clone().normalize()); nave.position.copy(a); g.add(nave); g.nave = nave; g.em = em; grupo.add(g);
}
function tubo(g, a, b, cor, r) { const d = b.clone().sub(a), L = d.length(); if (L < 1e-4) return; const m = new T.Mesh(new T.CylinderGeometry(r, r, L, 8), new T.MeshBasicMaterial({color:cor})); m.position.copy(a).addScaledVector(d, .5); m.quaternion.setFromUnitVectors(new T.Vector3(0,1,0), d.normalize()); g.add(m); }
const saidaDe = e => e.a.map((v, i) => e.b[i]+(v-e.b[i])*e.falta/dist(e.a, e.b));
function tracarGuia() {
  const g = desenhoRota = new T.Group(), esc3 = Math.max(.35, Math.min(1, vis.d/60)); grupo.add(g);
  if (guia.plano) for (const e of guia.plano.etapas) { const p = V3(saidaDe(e)); tubo(g, V3(e.a), p, css('--acc'), .045*esc3); tubo(g, p, V3(e.b), css('--mute'), .014*esc3); const b = new T.Mesh(new T.SphereGeometry(.13*esc3, 16, 12), new T.MeshBasicMaterial({color:css('--good')})); b.position.copy(p); g.add(b); }
  const nave = g.nave = new T.Mesh(new T.ConeGeometry(.2*esc3, .65*esc3, 12), new T.MeshBasicMaterial({color:'#fff'})); g.add(nave); nave.visible = false;
  const e0 = guia.plano && guia.plano.etapas[0], a = guia.aqui || (e0 && e0.a); if (a) { nave.visible = true; nave.position.copy(V3(a)); if (e0) apontar(e0); }
}
function apontar(e) { desenhoRota.nave.quaternion.setFromUnitVectors(new T.Vector3(0,1,0), V3(e.b).sub(V3(e.a)).normalize()); }
function hud(cima, meio, baixo, dentro) { const e = $('#voo'); e.hidden = false; e.classList.toggle('dentro', !!dentro); const h = `${esc(cima)}<strong>${esc(meio)}</strong>${esc(baixo)}`; if (e.dataset.h !== h) { e.dataset.h = h; e.innerHTML = h; } }
function passoGuia(dt) {
  const L = voo.plano.etapas, e = L[voo.i], pr = `Simulação, salto ${voo.i+1} de ${L.length}`;
  if (voo.pausa > 0) { voo.pausa -= dt; if (voo.pausa <= 0) { voo.i++; voo.t = 0; if (voo.i >= L.length) { voo = null; $('#voo').hidden = true; tracarRota(); } else apontar(L[voo.i]); } return; }
  voo.t = Math.min(1, voo.t+dt/7); const falta = e.falta+e.perc*(1-voo.t); if (desenhoRota && desenhoRota.nave) { desenhoRota.nave.visible = true; desenhoRota.nave.position.copy(V3(e.a.map((v, i) => e.b[i]+(v-e.b[i])*falta/(e.falta+e.perc)))); }
  if (voo.t >= 1) { voo.pausa = 2.6; hud(pr, 'Saia do salto agora', voo.i+1 < L.length ? 'Depois mire em '+L[voo.i+1].para : 'Você chegou perto de '+guia.m.nome, 1); }
  else hud(pr+', indo para '+e.para, 'Faltam '+num(falta, 2)+' Gm', 'Sair quando faltarem '+num(e.falta, 2)+' Gm');
}
function passo(dt) {
  if (voo.plano) return passoGuia(dt);
  voo.t = Math.min(1, voo.t + dt/voo.dur); const x = voo.x, falta = x.tot*(1-voo.t), c = x.cr.find(c => voo.t >= c.t0-.004 && voo.t <= c.t1+.004), pr = x.cr.find(c => c.t0 > voo.t);
  if (desenhoRota) desenhoRota.nave.position.copy(desenhoRota.em(voo.t)); const e = $('#voo'); e.classList.toggle('dentro', !!c);
  e.innerHTML = `Simulação, indo para ${esc(x.B.n)}<strong>${c ? 'Saia do salto agora' : 'Faltam ' + num(falta, 2) + ' Gm'}</strong>${c ? 'Você está no ' + esc(c.o.n) + ', faltando ' + num(falta, 2) + ' Gm' : pr ? esc(pr.o.n) + ' quando faltarem ' + num(x.tot*(1-pr.t0), 2) + ' Gm' : 'Sem cinturão pela frente'}`;
  if (voo.t >= 1) { voo = null; setTimeout(() => { if (!voo) e.hidden = true; }, 1500); if (aba === 'rota') abrirRota(); }
}

/* ---------- painel ---------- */
const P = $('#painel');
function mostrar(html, nome) { aba = nome; P.innerHTML = `<button type="button" class="fechar" data-f="fechar" aria-label="Fechar">×</button>` + html; P.hidden = false; P.scrollTop = 0; document.body.classList.add('aberto'); botoes(); tracarRota(); sujo = 3; }
function fechar() { P.hidden = true; aba = null; document.body.classList.remove('aberto'); botoes(); tracarRota(); }
const fichas = (l, b) => `<ul class="fichas">${l.map(x => b ? `<li style="padding:0;border:0"><button type="button" data-busca="${esc(x)}">${esc(x)}</button></li>` : `<li>${esc(x)}</li>`).join('')}</ul>`;
const linhas = l => `<ul class="lista">${l.map(o => `<li><button type="button" class="ir" data-ir="${esc(o.id)}">${esc(o.n)}<small>${esc(sub(o))}</small></button></li>`).join('')}</ul>`;
function tipoLugar(n) {
  const t = [[/Shubin|Mining|HDMS|Benson|Humboldt|Deakins|Kudre|ArcCorp Mining|Rayari/, 'Mineração ou pesquisa'], [/Aid Shelter|Emergency/, 'Abrigo de emergência'], [/Security Post|SecurityCenter/, 'Posto de segurança'], [/Klescher/, 'Prisão'], [/PAF|OLP/, 'Instalação de laser orbital'], [/Hydroponics|Farm|Harvest/, 'Fazenda'], [/Distribution|DC |Logistics|Depot|Cargo/, 'Centro de distribuição'], [/Scrap|Salvage|Breaker|Waste/, 'Sucata'], [/Jumptown|Drug|Paradise|Stash/, 'Esconderijo'], [/Cave/, 'Caverna']].find(x => x[0].test(n)); return t ? t[1] : 'Lugar na superfície';
}
const sub = o => (o.k === 'lugar' ? tipoLugar(o.n) : TIPO[o.k] || 'Marca') + (o.de ? ', ' + ID.get(o.de).n : ', sistema ' + SIS[o.s]);
// o que cada lugar compra e vende: preços que os jogadores mandam para o UEX Corp (no app, atualizados de hora em hora)
let comercio = null, erroComercio = false;
const nomeUex = t => semAcento(t).replace(/\(.*?\)/g, '').replace(/green imperial housing exchange/, 'grim hex').replace(/ (research outpost|station)$/, m => m.includes('research') ? ' research' : '').replace(/[^a-z0-9]/g, '');
(window.COMERCIO ? Promise.resolve(window.COMERCIO) : fetch('/catalogo/comercio.json').then(r => { if (!r.ok) throw 0; return r.json(); })).then(d => {
  comercio = {quando:d.gerado, por:new Map()};
  const T2 = new Map(Object.entries(d.terminais).map(([k, v]) => [+k, v]));
  for (const p of d.precos) { const t = T2.get(p[1]), m = d.mercadorias[p[0]]; if (!t || !m) continue; const k = t[2].toLowerCase()+'|'+nomeUex(t[0]); if (!comercio.por.has(k)) comercio.por.set(k, {caixa:0, it:new Map()}); const c = comercio.por.get(k); c.caixa = Math.max(c.caixa, t[7]);
    const a = c.it.get(m[0]) || {n:m[0], ilegal:m[1], compra:0, estoque:0, venda:0, procura:0, em:0}; if (p[2] && (!a.compra || p[2] < a.compra)) { a.compra = p[2]; a.estoque = p[3]; } if (p[4] > a.venda) { a.venda = p[4]; a.procura = p[5]; } a.em = Math.max(a.em, p[6]); c.it.set(m[0], a); }
}).catch(() => { erroComercio = true; }).then(() => { if (aba === 'ficha' && sel && !$('#painel').scrollTop && ID.has(sel) && !['planeta', 'lua', 'estrela'].includes(ID.get(sel).k)) ficha(sel); });
function cargas(o) {
  const tem = (o.sv || []).includes('Compra e venda de carga'), c = comercio && comercio.por.get(o.s+'|'+nomeUex(o.n)); if (!tem && !c) return '';
  if (!c) return `<h3>Compra e venda de carga</h3><p>${comercio ? 'O lugar tem terminal de carga, mas nenhum jogador registrou preços daqui no UEX. Por isso não sei dizer o que ele compra e vende.' : erroComercio ? 'Não consegui baixar os preços do UEX agora. Confira a internet.' : 'Carregando os preços…'}</p>`;
  const L = [...c.it.values()], lin = (l, p, q, r) => `<table class="precos"><thead><tr><th>Mercadoria</th><th>Por SCU</th><th>${r}</th></tr></thead><tbody>${l.map(a => `<tr><td>${esc(a.n)}${a.ilegal ? ' <small>ilegal</small>' : ''}</td><td>${num(a[p], 0)}</td><td>${a[q] ? num(a[q], 0) : '–'}</td></tr>`).join('')}</tbody></table>`;
  const parte = (tit, l, p, q, r) => !l.length ? '' : `<h3>${tit} (${l.length})</h3>${lin(l.slice(0, 8), p, q, r)}${l.length > 8 ? `<details><summary>Ver mais ${l.length-8}</summary>${lin(l.slice(8), p, q, r)}</details>` : ''}`;
  const em = Math.max(...L.map(a => a.em));
  return parte('Você compra aqui', L.filter(a => a.compra).sort((a, b) => a.n.localeCompare(b.n)), 'compra', 'estoque', 'Estoque') + parte('Você vende aqui', L.filter(a => a.venda).sort((a, b) => b.venda-a.venda), 'venda', 'procura', 'Procura')
    + `<p class="sub">Preços em aUEC, estoque e procura em SCU.${c.caixa ? ` Maior caixa: ${c.caixa} SCU.` : ''} Enviados por jogadores ao UEX Corp; o mais novo é de ${new Date(em*1000).toLocaleDateString('pt-BR')}. No jogo mudam o tempo todo.</p>`;
}
function ficha(id) {
  const o = ID.get(id); if (!o) return fichaMarca(id); const t = o.t || {}, a = o.a || {}, G = {n:'Minério para nave', v:'Minério para ROC', m:'Minério de mão', h:'Colheita', b:'Criaturas'};
  let h = `<h2>${esc(o.n)}</h2><p class="sub">${esc(o.k === 'lugar' ? sub(o) : (t.t || TIPO[o.k]) + (o.de && !t.t ? ', ' + ID.get(o.de).n : ''))}</p>`;
  if (o.sem) h += `<span class="selo">Sem marcação no mapa do jogo</span>`;
  if (o.aprox) h += `<span class="selo">Posição aproximada</span>`;
  h += (t.p || []).map(x => `<p>${esc(x)}</p>`).join('');
  if (t.c) h += `<p class="curioso"><strong>Curiosidade.</strong> ${esc(t.c)}</p>`;
  if (o.k === 'portal') { const d = Object.keys(SIS).find(s => o.n.toLowerCase().startsWith(s)); h += d ? `<p>Ponto de salto para o sistema ${SIS[d]}.</p><div class="acoes"><button type="button" class="forte" data-sis="${d}">Ver ${SIS[d]}</button></div>` : `<p>O sistema Terra ainda não existe no jogo.</p>`; }
  const dl = []; if (t.temp) dl.push(['Temperatura', t.temp]); if (t.ar) dl.push(['Ar', t.ar]); if (o.r) dl.push(['Raio', num(o.r, 0) + ' km']);
  if (o.p && o.k !== 'estrela' && !o.aprox) dl.push(o.de && o.k === 'lua' ? ['Até ' + ID.get(o.de).n, num(dist(o.p, ID.get(o.de).p)*1e6, 0) + ' km'] : o.de ? null : ['Até a estrela', num(soma(o.p)) + ' milhões de km']);
  if (o.k === 'cinturao') dl.push(['Até a estrela', o.fx ? num(o.r0, 2) + ' a ' + num(o.r1, 2) + ' milhões de km' : 'cerca de ' + num(o.c, 0) + ' milhões de km']);
  if (dl.length) h += `<dl>${dl.filter(Boolean).map(x => `<dt>${esc(x[0])}</dt><dd>${esc(x[1])}</dd>`).join('')}</dl>`;
  if (o.fx) h += `<h3>Faixas do cinturão</h3><p class="grupo">Da mais perto da estrela para a mais longe. A barra é a densidade de asteroides.</p><div class="faixas">${o.fx.map((f, i) => `<span>Faixa ${i+1}</span><span><b style="display:block;width:${Math.max(2, f[2])}%"></b></span><span>${f[2]}%</span>`).join('')}</div>`;
  const dentro = o.c ? D.filter(x => x.s === o.s && x.k === 'estacao' && Math.abs(soma(x.p)-o.c) < .1) : [];
  if (dentro.length) h += `<h3>Dá para saltar direto para</h3><p class="grupo">Estes pontos ficam dentro do cinturão.</p>${linhas(dentro)}`;
  else if (o.k === 'cinturao') h += `<div class="acoes"><button type="button" class="forte" data-cinto="${o.id}">Traçar rota que passa aqui</button></div>`;
  if (o.k === 'cinturao') h += `<div class="acoes"><button type="button" data-pontoem="${o.id}">Criar ponto de salto aqui</button></div>`;
  const ac = Object.keys(G).filter(k => a[k]); if (ac.length) h += `<h3>O que se encontra</h3>` + ac.map(k => `<p class="grupo">${G[k]}</p>${fichas(a[k], 1)}`).join('');
  if (o.vg) h += `<h3>Onde estacionar</h3><dl>${o.vg.map(v => `<dt>${v[0]}</dt><dd>${v[1] ? 'tamanho '+v[1] : 'tem'}</dd>`).join('')}</dl>`;
  if (o.sv) h += `<h3>Serviços</h3>${fichas(o.sv)}`;
  h += cargas(o);
  const lu = D.filter(x => x.de === id && x.k === 'lua'), lg = D.filter(x => x.de === id && x.k !== 'lua').sort((x, y) => (PRIO[y.k]-PRIO[x.k]) || x.n.localeCompare(y.n));
  if (lu.length) h += `<h3>Luas</h3>${linhas(lu)}`; if (lg.length) h += `<h3>Lugares (${lg.length})</h3>${linhas(lg)}`;
  if (o.k === 'estrela') h += `<h3>Planetas</h3>${linhas(D.filter(x => x.s === o.s && x.k === 'planeta').sort((x, y) => soma(x.p)-soma(y.p)))}`;
  if (o.de) h += `<div class="acoes"><button type="button" data-ir="${o.de}">Voltar para ${esc(ID.get(o.de).n)}</button></div>`;
  h += `<div class="acoes">${destinos(o.s).includes(o) ? `<button type="button" data-de="${o.id}">Rota saindo daqui</button><button type="button" data-ate="${o.id}">Rota até aqui</button>` : ''}<button type="button" data-pino="${o.id}">Marcar</button></div>`;
  mostrar(h, 'ficha');
}
function fichaMarca(id) {
  const m = marcas.find(m => m.id === id); if (!m) return;
  mostrar(`<h2>Sua marca</h2><p class="sub">Sistema ${SIS[m.s]}</p><label for="nomeMarca">Nome</label><input type="text" id="nomeMarca" maxlength="40" value="${esc(m.nome)}"><label>Cor</label><div class="cores">${PINOS.map((c, i) => `<button type="button" style="--c:${c}" data-cor="${c}" aria-label="Cor ${i+1}" aria-pressed="${c === m.cor}"></button>`).join('')}</div>${posMarca(m) ? `<div class="acoes"><button type="button" class="forte" data-guia="${m.id}">Como chegar aqui</button></div>` : `<p>Esta marca fica em ${esc((ID.get(m.de)||{n:''}).n)}. Salte direto para lá e voe até o ponto.</p>`}<div class="acoes"><button type="button" data-apagar="${m.id}">Apagar marca</button></div><p class="sub">As marcas ficam guardadas neste aparelho. Elas aparecem aqui, não dentro do jogo.</p>`, 'marca');
  $('#nomeMarca').oninput = e => { m.nome = e.target.value.trim() || 'Minha marca'; guardar('marcas', marcas); const i = porId.get(id); if (i) { i.o.n = m.nome; i.el.firstChild.textContent = m.nome; i.w = m.nome.length*7.4+26; } sujo = 3; };
}
function abrirGuia(id, de) {
  const m = marcas.find(m => m.id === id), x = m && posMarca(m); if (!x) return;
  if (!guia || guia.m !== m) guia = {m, x, de:null, aqui:null, i:0};
  if (de !== undefined) { guia.de = de; guia.aqui = null; }
  guia.op = comoChegar(x, m.s, guia.aqui || guia.de); guia.plano = guia.op[0] || null; mostrarGuia(); verGuia();
}
function verGuia() { const p = [guia.x, ...(guia.aqui ? [guia.aqui] : []), ...(guia.plano ? guia.plano.etapas.flatMap(e => [e.a, saidaDe(e)]) : [])].map(V3), c = new T.Box3().setFromPoints(p); c.getCenter(meta.alvo); meta.d = Math.max(3, c.getSize(new T.Vector3()).length()*(estreito.matches ? 2.4 : 1.6)); meta.ph = .7; sujo = 3; }
function corrigir(aqui) { guia.aqui = aqui; guia.op = comoChegar(guia.x, guia.m.s, aqui); guia.plano = guia.op[0] || null; mostrarGuia(); verGuia(); }
const VOO_MS = 1000; // velocidade de voo usada nas contas de trecho sem salto (m/s)
function mostrarGuia() {
  const {m, x, plano, op, aqui} = guia, L = destinos(m.s), vel = saida && saida.cfg.vel_gm_s, armado = PONTE && saida && saida.cfg.ligado && saida.cfg.ponto && saida.cfg.ponto.nome === m.nome && !saida.concluido;
  let h = `<h2>${esc(m.nome)}</h2><p class="sub">Ponto de salto, sistema ${SIS[m.s]}, a ${num(soma(x))} milhões de km da estrela</p>`;
  if (aqui) {
    const D0 = dist(aqui, x), r = rumo(aqui, x, m.s), s = D0*1e9/VOO_MS;
    const salto = s > 3600 && plano && plano.erro < D0*.7; if (!salto) guia.plano = null;
    h += `<h3>Você está a ${longe(D0)} do ponto</h3>`;
    if (salto) h += `<p>Voando a ${num(VOO_MS, 0)} m/s levaria ${tempo(s)}. Vale mais outro salto:</p>`;
    else h += `<p>Mire em <strong>${esc(r.o.n)}</strong>${r.g >= .5 ? `, vire ${num(r.g, 0)}° para a <strong>${r.esq ? 'esquerda' : 'direita'}</strong>` : ''} e voe a ${num(VOO_MS, 0)} m/s por <strong>${tempo(s)}</strong>.</p>${r.g >= .5 ? '<p class="sub">Esquerda e direita valem com a nave nivelada com o plano do sistema, como no mapa visto de cima.</p>' : ''}${s > 3600 ? '<p>É longe, mas nenhum salto daqui passa mais perto do que você já está.</p>' : ''}`;
  } else h += `<label for="guiaDe">Saindo de</label><select id="guiaDe"><option value="">O melhor lugar</option>${L.map(o => `<option value="${o.id}"${o.id === guia.de ? ' selected' : ''}>${esc(o.n)}</option>`).join('')}</select>`;
  const pl = guia.plano;
  if (pl) {
    h += `<ol class="passos">${pl.etapas.map((e, i) => `<li><p>${e.ida ? `Saia de <strong>${esc(e.de)}</strong>, mire` : i ? 'Sem sair do lugar, mire' : 'De onde você está, mire'} em <strong>${esc(e.para)}</strong> e salte.</p><p class="grupo">Saia do salto quando faltarem</p><p class="grande">${num(e.falta, 2)} Gm</p><p class="sub">Depois de ${num(e.perc, 2)} Gm de viagem${vel && e.perc/vel > 5 ? `, cerca de ${tempo(e.perc/vel)} na velocidade do seu último salto` : ''}.</p></li>`).join('')}</ol>`;
    h += `<p>${pl.etapas.length > 1 ? `Este ponto não fica na reta entre dois destinos do jogo, por isso são dois saltos. Errando ${longe(ERRO_SAIDA)} na primeira saída, você passa a ${longe(pl.erro)} do ponto.` : `Esta rota passa a ${longe(pl.erro)} do ponto.`}</p><div class="acoes">${PONTE ? `<button type="button" class="${armado ? '' : 'forte'}" data-f="avisar">${armado ? 'Aviso ligado nesta rota' : 'Avisar a hora de sair'}</button>` : ''}<button type="button" class="${PONTE ? '' : 'forte'}" data-f="simularGuia">Simular a viagem</button></div>`;
    if (op.length > 1) h += `<h3>Outras rotas</h3><ul class="lista">${op.map((c, i) => c === pl ? '' : `<li><button type="button" class="ir" data-op="${i}">${esc(c.etapas[0].ida ? c.etapas[0].de+' para '+c.etapas[0].para : 'Rumo a '+c.etapas[0].para)}<small>${c.etapas.length === 1 ? '1 salto' : '2 saltos'}, passa a ${longe(c.erro)}</small></button></li>`).join('')}</ul>`;
    h += `<h3>Saiu fora do ponto?</h3><p>Diga quanto faltava quando o salto terminou e eu refaço a conta de onde você parou.${PONTE ? ' Com o aviso ligado, o app preenche isso sozinho.' : ''}</p>${pl.etapas.length > 1 ? `<label for="qualSalto">Qual salto</label><select id="qualSalto"><option value="0">Primeiro, para ${esc(pl.etapas[0].para)}</option><option value="1">Segundo, para ${esc(pl.etapas[1].para)}</option></select>` : ''}<label for="faltou">Quanto faltava (Gm)</label><input type="text" inputmode="decimal" id="faltou" placeholder="Ex.: ${num(pl.etapas[0].falta-.15 > 0 ? pl.etapas[0].falta-.15 : pl.etapas[0].falta, 2)}"><div class="acoes"><button type="button" data-f="corrigir">Corrigir a rota</button></div>`;
  } else if (!aqui) h += '<p>Não achei rota daí até este ponto. Escolha outro lugar de saída.</p>';
  h += `<div class="acoes">${aqui ? '<button type="button" data-f="recomecar">Começar de novo</button>' : ''}<button type="button" data-ir="${m.id}">Nome e cor da marca</button></div><p class="sub">Contas feitas com as posições do 5.0; confira a distância na tela da nave. Quem sai do salto é você.</p>`;
  mostrar(h, 'guia'); const s = $('#guiaDe'); if (s) s.onchange = () => { pararVoo(); abrirGuia(m.id, s.value || null); };
}
function pararVoo() { voo = null; $('#voo').hidden = true; }
function avisar(nome, alvo, etapas) { PONTE.avisar({ligado:true, modo:'ponto', ponto:{nome, alvo, etapas:etapas.map(e => ({de:e.de, para:e.para, a:e.a, b:e.b}))}}); }
function abrirRota() {
  const L = destinos(sis); if (!L.some(o => o.id === rota.a)) rota.a = L[0].id; if (!L.some(o => o.id === rota.b)) rota.b = L[1].id;
  const x = calc(rota.a, rota.b), op = s => L.map(o => `<option value="${o.id}"${o.id === s ? ' selected' : ''}>${esc(o.n)}</option>`).join('');
  let h = `<h2>Rota</h2><p class="sub">Veja onde o salto cruza um cinturão e em que distância sair.</p><label for="rotaA">Saída</label><select id="rotaA">${op(rota.a)}</select><label for="rotaB">Destino</label><select id="rotaB">${op(rota.b)}</select>${D.some(o => o.fx && o.s === sis) ? `<label for="rotaF">Faixa do Aaron Halo</label><select id="rotaF">${D.find(o => o.fx).fx.map((f, i) => `<option value="${i+1}"${i+1 === faixa ? ' selected' : ''}>Faixa ${i+1}, densidade ${f[2]}%</option>`).join('')}</select>` : ''}<div class="acoes"><button type="button" data-f="inverter">Inverter</button>${x ? '<button type="button" class="forte" data-f="simular">Simular a viagem</button>' : ''}</div>`;
  if (!x) h += '<p>Escolha dois lugares diferentes.</p>'; else {
    h += `<div class="trilho">${x.cr.map(c => `<i style="left:${c.t0*100}%;width:${(c.t1-c.t0)*100}%"></i>`).join('')}</div><div class="pontas"><span>${esc(x.A.n)}</span><span>${esc(x.B.n)}</span></div><dl><dt>Distância</dt><dd>${num(x.tot, 2)} Gm (milhões de km)</dd></dl>`;
    if (x.bloq.length) h += `<p><strong>${esc(x.bloq.map(o => o.n).join(' e '))} fica no caminho.</strong> O jogo não deixa saltar direto; faça uma parada antes.</p>`;
    h += x.cr.map(c => { const f = FAIXA(c.o), d0 = x.tot*(1-c.t0), d1 = x.tot*(1-c.t1); return `<h3>${esc(c.o.n)}${f ? ', faixa '+faixa : ''}</h3><p class="grupo">Saia do salto quando faltarem</p><p class="grande">${num((d0+d1)/2, 2)} Gm</p><p>${f ? `A faixa vai de ${num(d0, 2)} a ${num(d1, 2)} Gm.` : 'É o centro do cinturão. A largura exata ainda não foi confirmada.'}</p>${PONTE ? `<div class="acoes"><button type="button" class="forte" data-avisar="${x.cr.indexOf(c)}">Avisar a hora de sair</button></div>` : ''}`; }).join('') || (D.some(o => o.s === sis && o.k === 'cinturao') ? '<p>Esta rota não cruza nenhum cinturão.</p>' : '');
    if (x.cr.length) h += `<p class="sub">Conta feita com as posições do 5.0. Confira a distância na tela da nave. Quem sai do salto é você: as regras da CIG não permitem que o app pare a nave usando a telemetria.</p>`;
  }
  const c = D.find(o => o.fx && o.s === sis);
  if (c) { const m = L.filter(o => o.k === 'estacao' && !o.de).map(o => { const y = calc(rota.a, o.id); if (!y || y.bloq.length || !y.cr.length) return null; const z = y.cr[0]; return {o, larg:(z.t1-z.t0)*y.tot, d:y.tot*(1-(z.t0+z.t1)/2)}; }).filter(Boolean).sort((a, b) => b.larg-a.larg).slice(0, 5);
    if (m.length) h += `<h3>Melhores destinos saindo de ${esc(ID.get(rota.a).n)}</h3><p class="grupo">Os que dão mais tempo para sair na faixa ${faixa}.</p><ul class="lista">${m.map(y => `<li><button type="button" class="ir" data-ate="${y.o.id}">${esc(y.o.n)}<small>Sair com ${num(y.d, 2)} Gm, faixa de ${num(y.larg*1000, 0)} mil km</small></button></li>`).join('')}</ul>`; }
  mostrar(h, 'rota'); sel = null; marcarSel(); const rf = $('#rotaF'); if (rf) rf.onchange = () => { faixa = +rf.value; pararVoo(); abrirRota(); };
  $('#rotaA').onchange = e => { rota.a = e.target.value; voo = null; $('#voo').hidden = true; abrirRota(); verRota(); }; $('#rotaB').onchange = e => { rota.b = e.target.value; voo = null; $('#voo').hidden = true; abrirRota(); verRota(); };
}
function verRota() { const a = porId.get(rota.a), b = porId.get(rota.b); if (!a || !b) return; meta.alvo.copy(a.pos).lerp(b.pos, .5); meta.d = Math.max(4, a.pos.distanceTo(b.pos)*(estreito.matches ? 2.6 : 1.5)); meta.ph = .75; sujo = 3; }
function buscar(txt = '') {
  sel = null;
  mostrar(`<h2>Buscar</h2><label for="campoBusca">Lugar ou minério</label><input type="search" id="campoBusca" placeholder="Ex.: Daymar, Quantainium" autocomplete="off" value="${esc(txt)}"><div id="achou"></div>`, 'busca');
  const c = $('#campoBusca'), faz = () => {
    const q = semAcento(c.value.trim()); achados.clear(); const out = $('#achou');
    if (q.length < 2) { out.innerHTML = `<h3>Minérios procurados</h3>${fichas(['Quantainium','Stileron','Savrilium','Ouratite','Bexalite','Ouro','Hadanite','Janalite','Glacosite','Feynmaline'], 1)}`; marcarSel(); return; }
    const mi = D.filter(o => o.a && Object.values(o.a).some(l => l.some(x => semAcento(x).startsWith(q)))), lg = D.filter(o => semAcento(o.n).includes(q)).sort((a, b) => (PRIO[b.k]||0)-(PRIO[a.k]||0)).slice(0, 40);
    mi.forEach(o => { achados.add(o.id); if (o.de) achados.add(o.de); }); if (!mi.length) lg.slice(0, 12).forEach(o => achados.add(o.id));
    out.innerHTML = (mi.length ? `<h3>Onde se encontra</h3>${linhas(mi)}` : '') + (lg.length ? `<h3>Lugares</h3>${linhas(lg)}` : '') || '<p>Nada com esse nome. Tente parte do nome, em inglês como no jogo.</p>';
    if (mi.length) { const s = D.some(o => o.s === sis && achados.has(o.id)); if (s && meta.d < 60) { meta.alvo.set(0,0,0); meta.d = 112; } }
    marcarSel();
  };
  c.oninput = faz; faz(); if (!estreito.matches) c.focus();
}
function abrirMarcas() {
  mostrar(`<h2>Pontos</h2><p>Marque um lugar que o jogo não deixa selecionar, como um canto do cinturão ou um ponto de encontro. O mapa mostra como chegar lá.</p><label>Cor do próximo ponto</label><div class="cores">${PINOS.map((c, i) => `<button type="button" style="--c:${c}" data-cor="${c}" aria-label="Cor ${i+1}" aria-pressed="${c === corPino}"></button>`).join('')}</div><div class="acoes"><button type="button" class="forte" data-f="marcar">Criar ponto no mapa</button></div>${marcas.length ? linhas(marcas.map(m => ({id:m.id, n:m.nome, k:'marca', s:m.s})).sort((a, b) => (b.s === sis)-(a.s === sis))) : '<p class="sub">Nenhum ponto ainda.</p>'}<p class="sub">Os pontos ficam guardados neste aparelho e não aparecem dentro do jogo.</p>`, 'marcas');
}
function ajustes() {
  const L = {estacao:'Estações', portal:'Portais de salto', cinturao:'Cinturões de asteroides', aglomerado:'Aglomerados de Pyro', lugar:'Cidades e lugares na superfície', orbitas:'Órbitas', nomes:'Nomes'};
  mostrar(`<h2>Camadas</h2>${Object.entries(L).map(([k, n]) => `<label class="liga"><input type="checkbox" data-cam="${k}"${cam[k] ? ' checked' : ''}>${n}</label>`).join('')}<h3>De onde vem</h3><p class="sub">Posições e recursos: arquivos do jogo 5.0, extraídos pelo projeto scunpacked da Star Citizen Wiki. História: Star Citizen Wiki e textos do jogo, resumidos em português. Faixas do Aaron Halo: SCMINER. Preços: UEX Corp. Os planetas são desenhos próprios, não imagens do jogo.</p><p class="sub">Projeto de fã, não oficial, sem ligação com a Cloud Imperium Games.</p>`, 'camadas');
}
const BOT = {busca:['Buscar', () => buscar()], rota:['Rota', () => { abrirRota(); verRota(); }], marcas:['Pontos', abrirMarcas], camadas:['Camadas', ajustes]};
function botoes() {
  $('#sistemas').innerHTML = Object.entries(SIS).map(([k, n]) => `<button type="button" data-sis="${k}" aria-pressed="${k === sis}">${n}</button>`).join('');
  $('#visuais').innerHTML = Object.entries(VIS).map(([k, n]) => `<button type="button" data-vis="${k}" aria-pressed="${k === visual}">${n}</button>`).join('');
  $('#ferramentas').innerHTML = Object.entries(BOT).map(([k, b]) => `<button type="button" data-aba="${k}" aria-pressed="${k === aba}">${b[0]}</button>`).join('');
}
$('#zoom').innerHTML = '<button type="button" data-f="menos" aria-label="Afastar">−</button><button type="button" data-f="mais" aria-label="Aproximar">+</button><button type="button" data-f="inicio">Sistema inteiro</button>';

/* ---------- ações ---------- */
function marcarSel() { for (const i of itens) { i.el.classList.toggle('aqui', aquiIds.includes(i.o.id)); i.el.firstChild.dataset.v = (estive.get(i.o.id) || ''); i.el.classList.toggle('sel', i.o.id === sel); i.el.classList.toggle('achou', achados.has(i.o.id)); if (i.mesh && i.mesh.material.uniforms.sel) i.mesh.material.uniforms.sel.value = i.o.id === sel || achados.has(i.o.id) ? 1 : 0; } sujo = 3; }
function trocar(s) { if (s === sis && grupo) return; sis = s; sel = null; achados.clear(); voo = null; $('#voo').hidden = true; montar(); inicio(); vis.d = meta.d*1.5; vis.alvo.set(0,0,0); botoes(); }
function ir(id) {
  const o = ID.get(id) || marcas.find(m => m.id === id); if (!o) return; if (o.s !== sis) trocar(o.s);
  sel = id; achados.clear(); voar(porId.get(id)); ficha(id); marcarSel(); if (ID.has(id)) { try { history.replaceState(null, '', '#' + id); } catch (e) {} }
}
function novaMarca(m) { m = Object.assign({id:'marca-' + Date.now().toString(36), s:sis, cor:corPino}, m); marcas.push(m); guardar('marcas', marcas); const i = porMarca(m); etiqueta(i); marcando = false; $('#palco').classList.remove('marcando'); $('#aviso').textContent = ''; sel = m.id; marcarSel(); fichaMarca(m.id); if (posMarca(m)) abrirGuia(m.id, null); }
const F = {
  fechar() { fechar(); achados.clear(); sel = null; marcarSel(); }, mais() { zoom(.6); }, menos() { zoom(1.65); }, inicio,
  inverter() { [rota.a, rota.b] = [rota.b, rota.a]; voo = null; $('#voo').hidden = true; abrirRota(); },
  avisar() { avisar(guia.m.nome, guia.x, guia.plano.etapas); },
  simularGuia() { voo = {plano:guia.plano, i:0, t:0, pausa:0}; if (estreito.matches) fechar(); tracarRota(); verGuia(); },
  recomecar() { pararVoo(); if (PONTE && saida && saida.cfg.ponto && saida.cfg.ponto.nome === guia.m.nome) PONTE.avisar({ponto:saida.cfg.ponto}); abrirGuia(guia.m.id, guia.de); },
  corrigir() { const q = $('#qualSalto'), e = guia.plano.etapas[q ? +q.value : 0], v = parseFloat($('#faltou').value.replace(/\.(?=\d{3}\b)/g, '').replace(',', '.')), tam = e.falta+e.perc; if (!(v >= 0 && v <= tam)) { $('#aviso').textContent = 'Digite um número entre 0 e '+num(tam, 2)+'.'; setTimeout(() => { if (!marcando) $('#aviso').textContent = ''; }, 4000); return; } pararVoo(); corrigir(e.a.map((p, i) => e.b[i]+(p-e.b[i])*v/tam)); },
  simular() { const x = calc(rota.a, rota.b); voo = {x, t:0, dur:16}; $('#voo').hidden = false; if (estreito.matches) fechar(); verRota(); },
  marcar() { marcando = true; fechar(); $('#palco').classList.add('marcando'); $('#aviso').textContent = 'Toque no mapa onde quer o ponto. Aproxime antes para acertar melhor.'; },
};
document.addEventListener('click', e => {
  const b = e.target.closest('button'); if (!b) return; const d = b.dataset;
  if (b.classList.contains('n')) { if (e.detail === 0) ir(d.id); return; }
  if (d.f) F[d.f](); else if (d.sis) trocar(d.sis); else if (d.vis) { visual = d.vis; guardar('visual', visual); pintar(); botoes(); tracarRota(); }
  else if (d.aba) { if (aba === d.aba) F.fechar(); else BOT[d.aba][1](); } else if (d.ir) ir(d.ir); else if (d.busca) buscar(d.busca.replace(/ \(cavernas\)/, ''));
  else if (d.de) { rota.a = d.de; if (rota.b === d.de || ID.get(rota.b).s !== sis) rota.b = destinos(sis).find(o => o.id !== d.de).id; abrirRota(); verRota(); }
  else if (d.ate) { rota.b = d.ate; if (rota.a === d.ate || ID.get(rota.a).s !== sis) rota.a = destinos(sis).find(o => o.id !== d.ate).id; voo = null; $('#voo').hidden = true; abrirRota(); verRota(); }
  else if (d.cinto) { rota = {a:'sta-arc-l1-wide-forest-station', b:'sta-cru-l4-shallow-fields-station'}; abrirRota(); verRota(); }
  else if (d.guia) { sel = d.guia; marcarSel(); abrirGuia(d.guia); }
  else if (d.op) { pararVoo(); guia.plano = guia.op[+d.op]; mostrarGuia(); verGuia(); }
  else if (d.avisar) { const x = calc(rota.a, rota.b), c = x.cr[+d.avisar], t = (c.t0+c.t1)/2, p = x.A.p.map((v, i) => v+(x.B.p[i]-v)*t); avisar(c.o.n+(c.o.fx ? ', faixa '+faixa : ''), p, [{de:x.A.n, para:x.B.n, a:x.A.p, b:x.B.p}]); }
  else if (d.pontoem) { const p = porId.get(d.pontoem).pos; novaMarca({nome:'Ponto no '+ID.get(d.pontoem).n, pos:[p.x, 0, p.z]}); }
  else if (d.pino) { const o = ID.get(d.pino), i = porId.get(d.pino); novaMarca(i.sup ? {nome:o.n, de:o.de, dir:i.dir.toArray()} : {nome:o.n, de:o.id}); }
  else if (d.cor) { if (aba === 'marca') { const m = marcas.find(m => m.id === sel), i = porId.get(sel); m.cor = d.cor; i.o.cor = d.cor; i.el.style.setProperty('--c', d.cor); guardar('marcas', marcas); fichaMarca(sel); } else { corPino = d.cor; abrirMarcas(); } }
  else if (d.apagar) { marcas = marcas.filter(m => m.id !== d.apagar); guardar('marcas', marcas); const i = porId.get(d.apagar); if (i) { i.el.remove(); itens = itens.filter(x => x !== i); porId.delete(d.apagar); } sel = null; abrirMarcas(); sujo = 3; }
});
document.addEventListener('change', e => { const k = e.target.dataset.cam; if (k) { cam[k] = e.target.checked ? 1 : 0; guardar('camadas', cam); camadas(); } });

const palco = $('#palco'), dedos = new Map(), raioT = new T.Raycaster(); let inicioToque = null, pinca = 0;
function raioEm(x, y) { const b = palco.getBoundingClientRect(); raioT.setFromCamera(new T.Vector2((x-b.left)/W*2-1, 1-(y-b.top)/H*2), C); }
function tocar(e) {
  raioEm(e.clientX, e.clientY); const ms = corpos(), h = raioT.intersectObjects(ms.map(i => i.mesh), false)[0], i = h && ms.find(i => i.mesh === h.object), chao = new T.Vector3(), tem = raioT.ray.intersectPlane(new T.Plane(new T.Vector3(0,1,0), 0), chao);
  const et = e.target.closest && e.target.closest('.n');
  if (marcando) {
    if (i) return novaMarca({nome:'Minha marca', de:i.o.id, dir:h.point.clone().sub(i.pos).normalize().toArray()});
    if (tem && chao.length() < 120) return novaMarca({nome:'Ponto '+(marcas.filter(m => m.pos).length+1), pos:chao.toArray()}); return;
  }
  if (et) return ir(et.dataset.id); if (i) return ir(i.o.id);
  if (tem && cam.cinturao) { const r = chao.length(), c = D.find(o => o.s === sis && o.k === 'cinturao' && r > o.r0-.4 && r < o.r1+.4); if (c && vis.d > 6) { const it = porId.get(c.id); it.pos.copy(chao); return ir(c.id); } }
}
palco.addEventListener('pointerdown', e => { palco.setPointerCapture(e.pointerId); dedos.set(e.pointerId, [e.clientX, e.clientY]); inicioToque = dedos.size === 1 ? {x:e.clientX, y:e.clientY, alvo:e.target, b:e.button} : null; pinca = 0; });
palco.addEventListener('pointermove', e => {
  const a = dedos.get(e.pointerId); if (!a) return; const dx = e.clientX-a[0], dy = e.clientY-a[1]; dedos.set(e.pointerId, [e.clientX, e.clientY]);
  if (inicioToque && Math.hypot(e.clientX-inicioToque.x, e.clientY-inicioToque.y) > 6) inicioToque.moveu = 1;
  const pan = (x, y) => { const f = vis.d*.0011; const dir = new T.Vector3().setFromMatrixColumn(C.matrixWorld, 0), cima = new T.Vector3().setFromMatrixColumn(C.matrixWorld, 1); meta.alvo.addScaledVector(dir, -x*f).addScaledVector(cima, y*f); if (meta.alvo.length() > 90) meta.alvo.setLength(90); };
  if (dedos.size === 2) { const [p, r] = [...dedos.values()], d = Math.hypot(p[0]-r[0], p[1]-r[1]); if (pinca) zoom(pinca/d); pinca = d; pan(dx/2, dy/2); }
  else if (dedos.size === 1 && (!inicioToque || inicioToque.moveu)) { if (e.buttons === 2 || e.shiftKey) pan(dx, dy); else { meta.th -= dx*.0055; meta.ph = Math.min(3.0, Math.max(.08, meta.ph - dy*.0055)); } }
  sujo = 3;
});
const solta = e => { const t = inicioToque; dedos.delete(e.pointerId); pinca = 0; if (e.type === 'pointerup' && t && !t.moveu && t.b === 0) tocar({clientX:e.clientX, clientY:e.clientY, target:t.alvo}); inicioToque = null; };
palco.addEventListener('pointerup', solta); palco.addEventListener('pointercancel', solta); palco.addEventListener('contextmenu', e => e.preventDefault());
palco.addEventListener('wheel', e => { e.preventDefault(); zoom(Math.exp(Math.max(-240, Math.min(240, e.deltaY*(e.deltaMode ? 30 : 1)))*.0016)); }, {passive:false});
palco.addEventListener('keydown', e => { const k = {ArrowLeft:() => meta.th -= .15, ArrowRight:() => meta.th += .15, ArrowUp:() => meta.ph = Math.max(.08, meta.ph-.1), ArrowDown:() => meta.ph = Math.min(3, meta.ph+.1), '+':() => zoom(.75), '=':() => zoom(.75), '-':() => zoom(1.33), Home:inicio}[e.key]; if (k) { e.preventDefault(); k(); sujo = 3; } });
document.addEventListener('keydown', e => { if (e.key === 'Escape') { if (marcando) { marcando = false; palco.classList.remove('marcando'); $('#aviso').textContent = ''; } else if (!P.hidden) F.fechar(); } });

/* ---------- dentro do app: onde estou, por onde passei e o salto ao vivo ---------- */
function acharLugar(L) { // {sis, lua, nome, no: nome do planeta ou portal} vindo do Game.log -> id do mapa
  if (!L || !L.sis) return null; const s = L.sis.toLowerCase(), limpo = t => semAcento(String(t || '').replace(/\(.*?\)/g, '').replace(/ · .*/, '')).replace(/[^a-z0-9]/g, ''), S = D.filter(o => o.s === s && o.k !== 'cinturao');
  const n = limpo(L.nome), igual = q => q && S.find(o => limpo(o.n) === q), portal = /^Portal para (\w+)/.exec(L.no || L.nome || '');
  const o = portal ? S.find(o => o.n === portal[1]+' Gateway') : igual(n) || (n.length > 3 && S.find(o => limpo(o.n).startsWith(n))) || igual(limpo(L.lua)) || igual(limpo(L.no)); return o ? o.id : null;
}
let sisAuto = false, chave = '', aquiAnt = '';
function receber(d) {
  Object.assign(vivo, d);
  if (d.local !== undefined || d.trilha) {
    const id = acharLugar(vivo.local); aquiIds = []; for (let o = ID.get(id); o; o = ID.get(o.de)) aquiIds.push(o.id);
    estive = new Map(); for (const t of (vivo.trilha || [])) { const i = acharLugar(t.L); for (let o = ID.get(i); o; o = ID.get(o.de)) { const a = estive.get(o.id) || ''; if (!a.includes(t.icone)) estive.set(o.id, a+t.icone); } }
    const k = aquiIds.join()+[...estive].join(); if (k !== chave) { chave = k; if (!sisAuto && id && !sel && !guia) { sisAuto = true; trocar(ID.get(id).s); } marcarSel(); }
  }
  if (d.saida) {
    const ant = saida; saida = d.saida; const p = saida.cfg.modo === 'ponto' && saida.cfg.ponto, a = JSON.stringify(saida.aqui);
    if (ant && (ant.cfg.ligado !== saida.cfg.ligado || JSON.stringify(ant.cfg.ponto) !== JSON.stringify(p || saida.cfg.ponto)) && aba === 'guia' && document.activeElement.tagName !== 'INPUT') mostrarGuia();
    if (a !== aquiAnt) { aquiAnt = a; const m = p && saida.aqui && marcas.find(m => m.nome === p.nome && posMarca(m)); if (m) { if (m.s !== sis) trocar(m.s); if (!guia || guia.m !== m) guia = {m, x:posMarca(m), de:null};
      if (saida.concluido) corrigir(saida.aqui); // terminou a rota: quanto falta e como chegar mais perto
      else { const e = p.etapas[saida.etapa], q = passa(saida.aqui, e.b, guia.x); guia.aqui = saida.aqui; guia.plano = {erro:q.erro, etapas:[{de:'onde você parou', para:e.para, ida:null, a:saida.aqui, b:e.b, falta:q.falta, perc:q.tam-q.falta}]}; guia.op = [guia.plano]; mostrarGuia(); verGuia(); } } }
    if (!voo) aoVivo(p);
  }
}
function aoVivo(p) {
  const q = vivo.salto, ligado = saida && saida.cfg.ligado, f = saida && saida.fase;
  if (ligado && f === 'avisado') hud(p ? p.nome : 'Distância escolhida', 'Saia do salto agora', 'Faltam '+num(saida.restante_gm, 2)+' Gm até o destino', 1);
  else if (ligado && f === 'contando' && saida.falta_s !== null) hud(p ? `${p.nome}, salto ${saida.etapa+1} de ${p.etapas.length}` : 'Distância escolhida', 'Sair em '+num(Math.max(0, saida.falta_s), saida.falta_s < 10 ? 1 : 0)+' s', 'Faltam '+num(saida.restante_gm, 2)+' Gm; sair com '+num(saida.alvo.alvo, 2)+' Gm');
  else if (q) hud('Em salto'+(q.destino ? ' para '+q.destino : ''), 'Faltam '+num(q.falta_gm, 2)+' Gm', f === 'rota_diferente' ? 'Não é a rota do aviso' : q.eta ? 'Chega em '+tempo(q.eta) : '');
  else $('#voo').hidden = true;
  if (p && desenhoRota && desenhoRota.nave && guia && guia.m.nome === p.nome && saida.restante_gm != null) { const e = p.etapas[saida.etapa], a = saida.aqui || e.a, t = saida.restante_gm/dist(a, e.b); desenhoRota.nave.visible = true; desenhoRota.nave.position.copy(V3(e.b.map((v, i) => v+(a[i]-v)*t))); sujo = 3; }
}
if (PONTE) {
  addEventListener('storage', e => { if (e.key === 'vg-tema' && VIS[e.newValue]) { visual = e.newValue; pintar(); tracarRota(); } });
  window.mapaApp = {receber, ir:L => { const i = acharLugar(L); if (i) ir(i); }, tema:() => { visual = TEMA_APP(); pintar(); }};
}

/* ---------- começo ---------- */
medir(); const h0 = location.hash.slice(1), o0 = ID.get(h0); sis = o0 ? o0.s : SIS[h0] ? h0 : 'stanton';
montar(); inicio(); vis.d = calmo.matches ? meta.d : meta.d*1.5; botoes(); $('#aviso').textContent = ''; if (o0) ir(h0);
addEventListener('hashchange', () => { const h = location.hash.slice(1); if (SIS[h]) trocar(h); else if (ID.has(h) && h !== sel) ir(h); });
window.mapaTeste = {comoChegar, rumo, receber, quadro, ir, vis, meta, itens:() => itens, calc, parar:n => { Object.assign(vis, {d:meta.d, th:meta.th, ph:meta.ph}); vis.alvo.copy(meta.alvo); for (let i = 0; i < (n || 1); i++) quadro(performance.now()+i*50, true); }};
requestAnimationFrame(roda);
if (PONTE) PONTE.pronto();
}
