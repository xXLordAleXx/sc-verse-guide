/* Temas do app e holograma da nave. Carregado no <head> do guia (index.html) e do painel (ao-vivo.html).
   Só o CSS, a fonte e a arte do tema escolhido são baixados; os outros ficam no disco sem pesar. */
(() => {
const TEMAS={
 holograma:{n:"Holograma",d:"Azul frio, traço fino, nave projetada",cor:"#03070b",am:["#03070b","#9adcff","#ffb648"],f:"Saira:wght@400;500;600&family=Saira+Condensed:wght@500;600"},
 estaleiro:{n:"Estaleiro",d:"Grafite e laranja, letras grandes, blocos retos",cor:"#141512",am:["#1c1d1a","#ff7a2b","#eeeadd"],f:"Big+Shoulders+Display:wght@600;700;800&family=IBM+Plex+Sans:wght@400;500;600"},
 orbita:{n:"Órbita",d:"Tons quentes, planeta ao fundo, painéis de vidro",cor:"#070610",am:["#1a1024","#ffc676","#7fe3b4"],f:"Sora:wght@400;500;600;700"}};
const PADRAO="holograma",R=document.documentElement;
const ls=(k,v)=>{try{if(v===undefined)return localStorage.getItem(k);localStorage.setItem(k,v)}catch(e){return null}};
const esc=s=>String(s??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"})[c]);
let tema=TEMAS[ls("vg-tema")]?ls("vg-tema"):PADRAO;
const holoLigado=()=>ls("vg-holo")!=="0";
R.dataset.tema=tema;

// ---------- CSS e fonte do tema
const href=t=>`temas/${t}.css`;
const fonte=t=>`https://fonts.googleapis.com/css2?family=${TEMAS[t].f}&display=swap`;
// escrito direto no documento para a página já nascer no tema certo, sem piscar
document.write(`<link rel="stylesheet" href="temas/comum.css"><link rel="stylesheet" id="temacss" href="${href(tema)}">`);
const lf=document.createElement("link");lf.rel="stylesheet";lf.href=fonte(tema);document.head.appendChild(lf);
function corDaBarra(){const m=document.querySelector('meta[name="theme-color"]');if(m)m.content=TEMAS[tema].cor}
function aplicar(t){if(!TEMAS[t]||t===tema)return;
  const velho=document.getElementById("temacss"),novo=document.createElement("link");novo.rel="stylesheet";novo.href=href(t);
  // só troca quando o CSS novo chegou, para a tela não ficar sem estilo
  novo.onload=()=>{tema=t;R.dataset.tema=t;velho.remove();novo.id="temacss";corDaBarra();figuras.forEach(mostrar)};
  novo.onerror=()=>novo.remove();
  velho.after(novo);lf.href=fonte(t)}

// ---------- holograma: recolore a imagem da nave no estilo do tema
const token=()=>new URLSearchParams(location.search).get("t")||ls("vg-token")||"";
const vista=()=>tema==="estaleiro"?"topo":"angulo";
const prontas=new Map(); // chave -> Promise<canvas|null>
const carregarImg=src=>new Promise((ok,nao)=>{const i=new Image();i.onload=()=>ok(i);i.onerror=nao;i.src=src});
const hex=h=>[1,3,5].map(i=>parseInt(h.slice(i,i+2),16));
// sombra, meio, luz e contorno de cada tema, e quanto a nave é translúcida
const TINTA={holograma:{s:hex("#0a2b3d"),l:hex("#8fd4f5"),b:hex("#d9f3ff"),a:.5},
 estaleiro:{s:hex("#3b3d36"),l:hex("#d8d4c6"),b:hex("#fffaf0"),a:1},
 orbita:{s:hex("#2b1b2c"),l:hex("#ffe3c2"),b:hex("#fff3df"),a:1}};
function pintar(img,t){
  const k=Math.min(1,1000/img.naturalWidth),w=Math.round(img.naturalWidth*k),h=Math.round(img.naturalHeight*k);
  const c=document.createElement("canvas");c.width=w;c.height=h;const g=c.getContext("2d",{willReadFrequently:true});g.drawImage(img,0,0,w,h);
  const D=g.getImageData(0,0,w,h),p=D.data,n=w*h,A=new Float32Array(n),L=new Float32Array(n);
  // se a imagem vier com fundo chapado em vez de transparente, o fundo é a cor do canto
  const chapado=p[3]>200,f0=p[0],f1=p[1],f2=p[2];
  let x0=w,y0=h,x1=0,y1=0;const hist=new Uint32Array(256);let tot=0;
  for(let i=0,q=0;i<n;i++,q+=4){
    let a=p[q+3]/255;if(chapado)a=Math.max(0,Math.min(1,(Math.hypot(p[q]-f0,p[q+1]-f1,p[q+2]-f2)-10)/24));
    const l=.3*p[q]+.59*p[q+1]+.11*p[q+2];A[i]=a;L[i]=l;
    if(a>.5){hist[l|0]++;tot++}
    if(a>.1){const x=i%w,y=(i/w)|0;if(x<x0)x0=x;if(x>x1)x1=x;if(y<y0)y0=y;if(y>y1)y1=y}}
  if(!tot)return null;
  // estica o contraste: nave escura e nave clara ficam legíveis do mesmo jeito
  let lo=0,hi=255,s=0;for(let i=0;i<256;i++){s+=hist[i];if(s<tot*.02)lo=i;if(s<tot*.98)hi=i}const fx=Math.max(24,hi-lo);
  for(let i=0;i<n;i++)L[i]=Math.max(0,Math.min(1,(L[i]-lo)/fx))*A[i];
  const T=TINTA[t],holo=t==="holograma";
  for(let y=0;y<h;y++)for(let x=0;x<w;x++){const i=y*w+x,q=i*4,a=A[i];
    if(a<.02){p[q+3]=0;continue}
    let e=0;if(x&&y&&x<w-1&&y<h-1){const gx=L[i+1]-L[i-1]+(A[i+1]-A[i-1])*.8,gy=L[i+w]-L[i-w]+(A[i+w]-A[i-w])*.8;e=Math.min(1,Math.hypot(gx,gy)*(holo?1.9:1))}
    const l=Math.pow(L[i],.8),b=holo?e:t==="estaleiro"?e*.55:e*.2;
    for(let j=0;j<3;j++){const v=T.s[j]+(T.l[j]-T.s[j])*l;p[q+j]=v+(T.b[j]-v)*b}
    let al=T.a<1?Math.min(1,T.a+.3*l+.6*e):1;if(holo&&y%4===0)al*=.72; // linhas de varredura
    p[q+3]=255*a*al}
  g.putImageData(D,0,0);
  // corta a sobra em volta
  const m=8;x0=Math.max(0,x0-m);y0=Math.max(0,y0-m);x1=Math.min(w-1,x1+m);y1=Math.min(h-1,y1+m);
  const o=document.createElement("canvas");o.width=x1-x0+1;o.height=y1-y0+1;o.getContext("2d").drawImage(c,-x0,-y0);return o}
function nave(d){
  const k=[tema,d.classe||"",d.nome||""].join("|");
  if(!prontas.has(k)){const t=tema,q=new URLSearchParams({classe:d.classe||"",nome:d.nome||"",vista:vista(),t:token()});
    const pr=carregarImg("api/holograma?"+q).then(i=>pintar(i,t)).catch(()=>null);prontas.set(k,pr);
    pr.then(c=>{if(!c)setTimeout(()=>prontas.delete(k),60e3)})} // falhou (sem internet): tenta de novo depois
  return prontas.get(k)}
const ARTE={holograma:"holograma-nave",estaleiro:"estaleiro-topo",orbita:"orbita-nave"};
const figuras=new Set();
async function mostrar(f){
  const d=f.vg,vez=f.vez=(f.vez||0)+1,cx=f.querySelector(".vgimg"),leg=f.querySelector("figcaption small");
  const tem=holoLigado()&&(d.classe||d.nome);
  f.classList.toggle("carregando",!!tem);
  const c=tem?await nave(d):null;if(vez!==f.vez)return; // já mudou de nave ou de tema
  f.classList.remove("carregando");f.classList.toggle("ilustra",!c);
  let el;if(c){el=document.createElement("canvas");el.width=c.width;el.height=c.height;el.getContext("2d").drawImage(c,0,0);el.setAttribute("role","img");el.setAttribute("aria-label","Imagem da nave "+(d.nome||""))}
  else{el=new Image();el.src=`temas/arte/${ARTE[tema]}.webp`;el.alt=""}
  cx.replaceChildren(el);
  leg.textContent=c?(d.sub||"Imagem: FleetYards.net"):d.classe||d.nome?"Ilustração do tema, não é esta nave":""}
function criar(d){const f=document.createElement("figure");f.className="vgfig";
  f.innerHTML=`<div class="vgimg"></div><figcaption><b></b><small></small></figcaption>`;f.vg={};figuras.add(f);trocar(f,d);return f}
function trocar(f,d){const a=f.vg;if(f.vez&&a.classe===d.classe&&a.nome===d.nome)return;
  f.vg=d;f.querySelector("figcaption b").textContent=d.nome||d.vazio||"";mostrar(f)}

// ---------- palco do Ao vivo: a nave que a telemetria informa
let palco=null,classeAtual=null,ultima=null;
function montarPalco(){const p=document.getElementById("painel");if(!p||palco)return;
  const s=document.createElement("section");s.className="holo largo vgpalco";s.innerHTML=`<h2>Sua nave <small></small></h2>`;
  palco=criar({classe:"",nome:"",vazio:"Entre em uma nave"});s.appendChild(palco);p.insertBefore(s,p.children[1]||null)}
function noPalco(classe,nome,fab){if(!palco||classe===classeAtual)return;classeAtual=classe;
  const sm=palco.parentNode.querySelector("h2 small");
  if(classe){ultima={classe,nome:String(nome).replace(/(^|\s)\S/g,m=>m.toUpperCase())};trocar(palco,ultima);sm.textContent=fab||""}
  else{sm.textContent=ultima?"a última que você usou":"";if(!ultima)trocar(palco,{classe:"",nome:"",vazio:"Entre em uma nave"})}
  palco.classList.toggle("parada",!classe)}

// ---------- guias: a nave escolhida na aba (chamado por app.js depois de desenhar a aba)
function noGuia(aba,n){R.dataset.aba=aba;
  figuras.forEach(f=>{if(!f.isConnected&&f!==palco)figuras.delete(f)});
  if(!n||!n.n)return;
  const v=document.getElementById("view"),tit=v.querySelector(".nvtit");
  // aba Naves: embaixo do nome, ao lado da foto; lá a classe do jogo é exata
  if(aba==="naves"){if(tit)tit.append(criar({classe:(n.classe||[])[0]||"",nome:n.n}));return}
  const onde=aba==="transporte"?v.querySelector(".hero .panel h3"):[...v.querySelectorAll("section:not([hidden]) .picker")].pop();
  if(onde)onde.after(criar({nome:n.n}))}

// ---------- janela Aparência
function janela(){let m=document.getElementById("cfgmodal");
  if(!m){m=document.createElement("div");m.className="celmodal";m.id="cfgmodal";m.setAttribute("role","dialog");m.setAttribute("aria-modal","true");m.setAttribute("aria-labelledby","cfgtit");document.body.appendChild(m);
    m.addEventListener("click",e=>{if(e.target===m||e.target.closest(".celfechar")){m.hidden=true;document.getElementById("cfgbtn").focus();return}
      const b=e.target.closest("[data-tema-op]");if(b){ls("vg-tema",b.dataset.temaOp);aplicar(b.dataset.temaOp);m.querySelectorAll("[data-tema-op]").forEach(x=>x.setAttribute("aria-pressed",x===b))}});
    m.addEventListener("change",e=>{if(e.target.id==="cfgholo"){ls("vg-holo",e.target.checked?"1":"0");figuras.forEach(mostrar)}});
    document.addEventListener("keydown",e=>{if(e.key==="Escape")m.hidden=true})}
  m.innerHTML=`<div class="celcaixa cfgcaixa"><button class="celfechar" aria-label="Fechar">✕</button><h3 id="cfgtit">Aparência</h3><p>Escolha o visual do app. A troca é na hora e fica guardada neste aparelho.</p>
  <div class="cfgtemas" role="group" aria-label="Tema">${Object.entries(TEMAS).map(([k,t])=>`<button data-tema-op="${k}" aria-pressed="${k===(TEMAS[ls("vg-tema")]?ls("vg-tema"):tema)}"><i aria-hidden="true" style="background:${t.am[0]}"><u style="background:${t.am[1]}"></u><u style="background:${t.am[2]}"></u></i><span><b>${esc(t.n)}</b><small>${esc(t.d)}</small></span></button>`).join("")}</div>
  <label class="cfgchk"><input type="checkbox" id="cfgholo" ${holoLigado()?"checked":""}><span><b>Mostrar a nave de verdade</b><small>Baixa a imagem de cada nave uma vez do FleetYards.net, um site de fãs, e guarda no PC. Desligado, o app usa a ilustração do tema.</small></span></label></div>`;
  m.hidden=false;m.querySelector("[aria-pressed=true]").focus()}

// a troca feita no guia chega no painel ao vivo (outro documento) por aqui
window.addEventListener("storage",e=>{if(e.key==="vg-tema"&&e.newValue)aplicar(e.newValue);if(e.key==="vg-holo")figuras.forEach(mostrar)});
document.addEventListener("DOMContentLoaded",()=>{corDaBarra();montarPalco();const b=document.getElementById("cfgbtn");if(b)b.addEventListener("click",janela)});
window.VG={palco:noPalco,guia:noGuia,figura:criar};
})();
