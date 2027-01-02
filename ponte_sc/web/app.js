/* SC Verse Guide — guias por assunto + painel ao vivo da Ponte SC.
   Os dados dos guias ficam em dados/*.json: atualizar um patch é só editar esses arquivos. */
(() => {
const TABS=[
 {id:"inicio",n:"Início",c:"#5ad1d6"},
 {id:"aovivo",n:"Ao vivo",c:"#5fcf8f"},
 {id:"naves",n:"Naves",c:"#e2b85c"},
 {id:"mineracao",n:"Mineração",c:"#c77ddb"},
 {id:"salvage",n:"Salvage",c:"#e0805a"},
 {id:"combate",n:"Combate",c:"#ef6b6b"},
 {id:"transporte",n:"Transporte",c:"#5fcf8f"},
 {id:"missoes",n:"Missões",c:"#6fa8f0"},
 {id:"blueprints",n:"Blueprints",c:"#3d8bff"},
 {id:"configuracoes",n:"Configurações",c:"#5ad1d6"}];
const REF="STAR-WG2Y-KGMD";

// ---------- token da Ponte (link ?t=...) guardado para os próximos acessos
const Q=new URLSearchParams(location.search);
let T=Q.get("t")||"";
try{ if(T) localStorage.setItem("vg-token",T); else T=localStorage.getItem("vg-token")||"" }catch(e){}

const D={}; // dados carregados
const esc=s=>String(s??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"})[c]);
const fmt=n=>n==null?"—":n.toLocaleString("pt-BR");
const ls=(k,v)=>{try{if(v===undefined)return localStorage.getItem(k);localStorage.setItem(k,v)}catch(e){}};
// ship, svShip e cbShip: última nave de mineração, salvage e combate usada no jogo ou aberta na aba Naves
let ship=ls("vg-ship")||"prospector", svShip=ls("vg-sv")||"vulture", cbShip=ls("vg-cb")||"gladius", cbModo="Todos", cbSub="armas", trShip=ls("vg-tr")||"c2-hercules", trSub="mapa", trSort=[2,-1], fpSub="loadouts", msSub="todas";
let CAT=null, catErro="", msF={q:"",tipo:"",sis:"",leg:"",cx:false};
let UPD=null; // aviso de versão nova (catalogo/atualizacao.json)
let nvShip=ls("vg-nv")||"titan", nvGrupo="", nvModo="", nvDet="", nvBusca="", nvCat=ls("vg-nvcat")||"", newsCat="Tudo", sortK=2, sortD=-1, mSub="minerios", svSub="materiais";

// ---------- estado ao vivo (Ponte SC)
const LIVE={servidor:null,token_ok:false,conectado:false,nave:"",classe:"",detectada:null,uec:null};

function scene(id,c){
  let s=id.length*977+13;const r=()=>(s=s*16807%2147483647)/2147483647;
  let g=`<svg viewBox="0 0 1200 520" preserveAspectRatio="xMidYMid slice"><defs><radialGradient id="rk" cx="35%" cy="30%"><stop offset="0" stop-color="${c}" stop-opacity=".55"/><stop offset="1" stop-color="#0c1117" stop-opacity=".9"/></radialGradient></defs>`;
  for(let i=0;i<90;i++)g+=`<circle cx="${r()*1200}" cy="${r()*520}" r="${r()*1.4+.3}" fill="#cfe" opacity="${r()*.7+.2}"/>`;
  if(id==="mineracao"){for(let i=0;i<14;i++){const x=r()*1200,y=r()*420+40,R=r()*46+10;let d="";for(let k=0;k<9;k++){const a=k/9*6.283,q=R*(.75+r()*.35);d+=(k?"L":"M")+(x+Math.cos(a)*q).toFixed(1)+" "+(y+Math.sin(a)*q).toFixed(1)}g+=`<path d="${d}Z" fill="url(#rk)" stroke="${c}" stroke-opacity=".35"/>`}
   g+=`<path d="M1200 90 L760 300" stroke="${c}" stroke-width="3" opacity=".5"/><circle cx="760" cy="300" r="10" fill="${c}" opacity=".6"/>`}
  else if(id==="blueprints"){g+=`<defs><pattern id="bpg" width="24" height="24" patternUnits="userSpaceOnUse"><path d="M24 0H0V24" fill="none" stroke="${c}" stroke-opacity=".13"/></pattern><pattern id="bpG" width="120" height="120" patternUnits="userSpaceOnUse"><path d="M120 0H0V120" fill="none" stroke="${c}" stroke-opacity=".28"/></pattern></defs><rect width="1200" height="520" fill="url(#bpg)"/><rect width="1200" height="520" fill="url(#bpG)"/>`;
   const cx=930,cy=250,dente=(n,R,r)=>{let d="";for(let k=0;k<n*2;k++){const a=k/(n*2)*6.283,q=k%2?r:R;d+=(k?"L":"M")+(cx+Math.cos(a)*q).toFixed(1)+" "+(cy+Math.sin(a)*q).toFixed(1)}return d+"Z"};
   g+=`<g fill="none" stroke="${c}" stroke-opacity=".55" stroke-width="1.5"><path d="${dente(16,150,128)}"/><circle cx="${cx}" cy="${cy}" r="70"/><circle cx="${cx}" cy="${cy}" r="26"/><path d="M${cx-190} ${cy}H${cx+190}M${cx} ${cy-190}V${cy+190}" stroke-dasharray="14 6 3 6" stroke-opacity=".4"/><path d="M${cx-150} ${cy+200}H${cx+150}M${cx-150} ${cy+192}v16M${cx+150} ${cy+192}v16" stroke-opacity=".45"/><rect x="120" y="330" width="380" height="120" stroke-opacity=".35"/><path d="M120 370H500M300 330V450" stroke-opacity=".25"/></g>`}
  else{for(let i=0;i<5;i++){const x=r()*1200,y=r()*420+50;g+=`<path d="M${x-60} ${y} L${x+40} ${y-14} L${x+70} ${y} L${x+40} ${y+14}Z" fill="${c}" opacity=".25"/>`}}
  return g+"</svg>"}

// ---------- mineração
const M=()=>D.mineracao;
const groupOf=n=>M().grupos.find(g=>g.o.includes(n));
const fitsDe=sh=>sh.f==="S1"?M().fits_s1:sh.f;
const A=()=>D.assin;
const nomePT=n=>(A().pt&&A().pt[n])||n;
// ---------- onde comprar / alugar (dados da comunidade: UEX Corp)
let LJ=null,LJre=null,LJk={};
const NAO_VENDE={deluge:"Não é vendido em loja: sai como recompensa da cadeia de missões do Recco Battaglia, em Levski (Nyx).",overrun:"Não é vendido em loja: sai como recompensa da cadeia de missões do Recco Battaglia, em Levski (Nyx).",clearcut:"Não é vendido em loja: sai como recompensa da cadeia de missões do Recco Battaglia, em Levski (Nyx).",pitman:"Vem instalado de fábrica na Golem e não é vendido separado. Para comprar, compre a Golem.",hart:"Não é vendido em loja: só por crafting (feito para a Salvation).",comer:"Não é vendido em loja: só por crafting (feito para a Salvation)."};
const ljCurto=n=>n.replace(/ (Mining Laser|Scraper Module|Tractor Module|Tractor Beam|Module|Repeater|Cannon|Gatling|Scattergun|Missile|Torpedo|Bomb)$/,"");
const ljNorm=s=>s.toLowerCase().replace(/[-\s]+/g," ").trim();
function ljIndexar(){LJk={};const grupos={};
  const add=(k,v)=>{k=ljNorm(k);if(k&&!LJk[k])LJk[k]=v};
  Object.keys(LJ.itens).forEach(n=>{add(n,{t:"item",n});add(ljCurto(n),{t:"item",n});
    // "Deadbolt" ou "Thunderbolt" sem o número: junta as variantes num grupo
    const base=ljCurto(n).replace(/\s+(I{1,3}|IV|V|VI{0,3}|IX|X{1,2}I{0,3})$/,"");if(base!==ljCurto(n))(grupos[ljNorm(base)]=grupos[ljNorm(base)]||{n:base,l:[]}).l.push(n)});
  Object.entries(grupos).forEach(([k,g])=>{if(!LJk[k])LJk[k]=g.l.length>1?{t:"grupo",n:g.n,l:g.l.sort()}:{t:"item",n:g.l[0]}});
  Object.keys(LJ.naves).forEach(n=>add(n,{t:"nave",n}));
  Object.keys(NAO_VENDE).forEach(k=>add(k,{t:"nv",n:k}));
  const alts=Object.keys(LJk).sort((a,b)=>b.length-a.length).map(k=>k.split(" ").map(p=>p.replace(/[.*+?^${}()|[\]\\]/g,"\\$&")).join("[-\\s]+"));
  LJre=new RegExp(`(^|[^\\wÀ-ÿ-])(${alts.join("|")})(?![\\wÀ-ÿ-])`,"gi")}
// texto com os itens e naves conhecidos viram botões "onde comprar"
function lk(s){s=String(s??"");if(!LJre)return esc(s);let out="",i=0;LJre.lastIndex=0;let m;
  while((m=LJre.exec(s))){const ini=m.index+m[1].length,txt=m[2],e=LJk[ljNorm(txt)];
    if(!e||!/^[A-Z0-9\'"]/.test(txt))continue; // só nomes com maiúscula (evita palavras comuns, como "comer")
    out+=esc(s.slice(i,ini))+`<button class="lj" data-lj="${esc(ljNorm(txt))}" title="Onde comprar ou alugar">${esc(txt)}</button>`;i=ini+txt.length}
  return out+esc(s.slice(i))}
function ljBotao(n){if(!LJ)return "";const alvo=String(n).toLowerCase();let melhor="";
  Object.keys(LJ.naves).forEach(k=>{const kk=k.toLowerCase();if(k.length>melhor.length&&(alvo===kk||new RegExp(`(^|[^\\w])${kk.replace(/[.*+?^${}()|[\]\\]/g,"\\$&")}(?![\\w])`).test(alvo)))melhor=k});
  return melhor?`<button class="ljnave" data-ljn="${esc(melhor)}">🛒 Onde comprar ou alugar: ${esc(melhor)}</button>`:""}
function ljPrimeiro(s){if(!LJre)return null;LJre.lastIndex=0;const m=LJre.exec(String(s));return m?ljNorm(m[2]):null}
// onde o jogador está, pelo nome que o Game.log dá ao local (ex.: Stanton1_Lorville, RR_CRU_LEO, Nyx_Levski)
const LJplan={HUR:"Hurston",CRU:"Crusader",ARC:"ArcCorp",MIC:"MicroTech",P1:"Pyro I",P2:"Monox",P3:"Bloom",P4:"Pyro IV",P5:"Pyro V",P6:"Terminus"};
function ondeEstou(cod){if(!cod)return null;const c=String(cod);let sis="",plan="",lugar="";let m;
  if((m=c.match(/^RR_JP_(Stanton|Pyro|Nyx)/i))){sis=m[1];lugar="Gateway"}
  else if((m=c.match(/^RR_([A-Z]+\d?)_/))){plan=LJplan[m[1]]||"";sis=/^P\d/.test(m[1])?"Pyro":"Stanton";lugar=c.split("_").slice(2).join(" ")}
  else if((m=c.match(/^(Stanton|Pyro|Nyx)(\d)?[a-z]?_(.+)$/i))){sis=m[1];plan=m[2]&&sis.toLowerCase()==="stanton"?["","Hurston","Crusader","ArcCorp","MicroTech"][+m[2]]:"";lugar=m[3].split("_")[0]}
  else lugar=c;
  return {sis,plan,lugar:lugar.replace(/([a-z])([A-Z])/g,"$1 $2"),cod:c}}
function ljPerto(t,o){if(!o)return 0;const sem=x=>String(x||"").toLowerCase().replace(/[^a-z0-9]/g,"");
  if(o.lugar&&o.lugar.length>2&&sem(t[1]).includes(sem(o.lugar)))return 3;
  if(o.plan&&sem(t[3])===sem(o.plan))return 2;
  if(o.sis&&sem(t[2])===sem(o.sis))return 1;return 0}
let ljSis="",ljTudo=false;
function ljLista(rows,rotulo,o){if(!rows||!rows.length)return "";
  const T2=LJ.terminais,lim=ljTudo?999:8;
  let L=rows.map(([p,tid])=>({p,t:T2[tid],s:ljPerto(T2[tid]||[],o)})).filter(x=>x.t&&(!ljSis||ljSis==="*"||x.t[2]===ljSis));
  // mesma loja e local aparecem uma vez só (menor preço)
  const vistos=new Set();L=L.filter(x=>{const k=x.t[0]+"|"+x.t[1];if(vistos.has(k))return false;vistos.add(k);return true});
  L.sort((a,b)=>b.s-a.s||a.p-b.p);const tot=L.length;if(!tot)return `<h4>${rotulo}</h4><p class="note">Nenhuma loja registrada neste sistema.</p>`;
  const menor=Math.min(...L.map(x=>x.p));
  return `<h4>${rotulo}</h4><ul class="ljlista">${L.slice(0,lim).map(x=>`<li><b class="ljp${x.p===menor?" menor":""}">${fmt(x.p)} <small>aUEC</small></b><div>${esc(x.t[0])} · ${esc(x.t[1])}<small>${esc([x.t[4],x.t[3],x.t[2]].filter(Boolean).join(" · "))}</small></div>${x.s>=2?`<span class="ljperto">${x.s===3?"aqui":"perto"}</span>`:x.s===1?`<span class="ljperto sis">mesmo sistema</span>`:""}</li>`).join("")}</ul>${tot>lim?`<button class="ljmais" data-ljmais="1">Ver todas as ${tot} lojas</button>`:""}`}
let ljAberto="";
function ljAbrir(k){ljAberto=k;const e=typeof k==="object"?k:LJk[k],md=document.getElementById("ljmodal"),cx=document.getElementById("ljcorpo");if(!e||!md)return;
  const o=ondeEstou(LIVE.local);
  if(ljSis===""&&o&&o.sis)ljSis=o.sis[0].toUpperCase()+o.sis.slice(1).toLowerCase();
  let h="";
  if(e.t==="nv"){h=`<h3>${esc(e.n[0].toUpperCase()+e.n.slice(1))}</h3><p>${esc(NAO_VENDE[e.n])}</p>`}
  else if(e.t==="grupo"){h=`<h3>${esc(e.n)}</h3><p class="note">Existe em ${e.l.length} versões (tamanhos). Escolha uma:</p><div class="ljvars">${e.l.map(n=>`<button class="ljnave" data-lj="${esc(ljNorm(n))}">${esc(ljCurto(n))}</button>`).join("")}</div>`}
  else{const d=e.t==="item"?LJ.itens[e.n]:LJ.naves[e.n],temLoja=e.t==="item"?d.p&&d.p.length:(d.c||d.a);
    const sis=["Stanton","Pyro","Nyx"].filter(s=>Object.values(e.t==="item"?[d.p]:[d.c,d.a]).flat().filter(Boolean).some(([,t])=>(LJ.terminais[t]||[])[2]===s));
    h=`<h3>${esc(e.t==="item"?ljCurto(e.n):e.n)}</h3><p class="note">${esc(e.t==="item"?(d.cat||"Item")+" · "+e.n:(d.f?d.f+" · ":"")+"nave ou veículo")}</p>`;
    if(o)h+=`<p class="ljaqui">📍 Você está em <b>${esc(o.lugar||o.cod)}</b>${o.plan||o.sis?` (${esc([o.plan,o.sis].filter(Boolean).join(", "))})`:""}. Lojas mais perto aparecem primeiro.</p>`;
    if(temLoja&&sis.length>1)h+=`<div class="seg ljseg">${[["","Todos"],...sis.map(s=>[s,s])].map(([v,n])=>`<button data-ljsis="${v||"todos"}" aria-pressed="${(ljSis==="*"?"":ljSis)===v}">${n}</button>`).join("")}</div>`;
    if(e.t==="item")h+=temLoja?ljLista(d.p,"Onde comprar",o):`<p>Nenhuma loja registrada no UEX Corp para este item agora.</p>`;
    else{h+=d.c?ljLista(d.c,"Comprar com aUEC no jogo",o):`<p><b>Não é vendida por aUEC</b> nas lojas do jogo, segundo o UEX Corp.</p>`;
      h+=d.a?ljLista(d.a,"Alugar (preço de 1 dia)",o):`<p class="note">Sem aluguel registrado.</p>`;
      if(d.loja)h+=`<p class="note">Também existe na <a href="${esc(d.loja)}" target="_blank" rel="noopener">loja oficial da RSI</a> (dinheiro real, opcional${d.c?"; dá para comprar no jogo com aUEC":""}). Novo jogador? Use o código de indicação <b>${REF}</b> ao criar a conta e ganhe bônus.</p>`}
    h+=`<p class="note ljfonte">Dados da comunidade · <a href="https://uexcorp.space" target="_blank" rel="noopener">UEX Corp</a> · atualizado em ${esc((d.d||LJ.gerado||"").split(" ")[0].split("-").reverse().join("/"))}. Os preços mudam: confira no terminal.</p>`}
  cx.innerHTML=h;md.hidden=false}
async function ljCarregar(){for(const u of["catalogo/lojas.json","dados/lojas.json"]){try{const r=await fetch(u,{cache:"no-cache"});if(r.ok){const j=await r.json();if(j&&j.itens){LJ=j;ljIndexar();if(["naves","mineracao","salvage","combate","transporte"].includes(atual))render();return}}}catch(e){}}}
document.addEventListener("click",e=>{const b=e.target.closest("[data-lj],[data-ljn],[data-ljsis],[data-ljmais],#ljfechar,#ljmodal");if(!b)return;
  if(b.dataset.ljmais){ljTudo=true;ljAbrir(ljAberto);return}
  if(b.dataset.ljn){e.stopPropagation();ljSis="";ljTudo=false;ljAbrir({t:"nave",n:b.dataset.ljn});return}
  if(b.dataset.lj){e.stopPropagation();ljSis="";ljTudo=false;ljAbrir(b.dataset.lj);return}
  if(b.dataset.ljsis){const v=b.dataset.ljsis;ljSis=v==="todos"?"*":v;ljAbrir(ljAberto);return}
  if(b.id==="ljfechar"||e.target.id==="ljmodal")document.getElementById("ljmodal").hidden=true},true);
document.addEventListener("keydown",e=>{if(e.key==="Escape"){const m=document.getElementById("ljmodal");if(m)m.hidden=true}});
function fitRows(r,link){const f=link?lk:esc;return `<ul class="kit">${r.map(x=>`<li><span>${esc(x[0])}</span><div>${f(x[1])}${x[2]?`<em>${f(x[2])}</em>`:""}</div></li>`).join("")}</ul>`}
function detectNote(lista,id){const d=LIVE.detectada;return d&&lista.some(x=>x.id===id&&x.classe&&x.classe.some(c=>LIVE.classe.includes(c)))?`<span class="detect">● Nave detectada no jogo: ${esc(LIVE.nave)}</span>`:""}
// uma nave pode servir em mais de uma categoria (funcoes): cada uma mostra só o fit dela
const nvCats=x=>[x.cat,...Object.keys(x.funcoes||{}).filter(c=>c!==x.cat)];
const nvVeic=x=>!!(D.naves.categorias.find(c=>c.id===x)||{}).v; // categoria de veículo terrestre ou moto: sem fit
const nvCatDe=x=>nvCats(x).includes(nvCat)?nvCat:x.cat;
const nvIrCat=c=>{nvCat=c||"";ls("vg-nvcat",nvCat)};
// abre a aba Naves já na nave certa: a última usada naquele assunto ou a primeira que serve
const naveDe=(tipo,id)=>D.naves.naves.find(x=>((x.ref||{})[tipo]||[]).includes(id));
function abrirNave(tipo,ficarNaAtual,alvo){
  const N=D.naves.naves,a=N.find(x=>x.id===nvShip);
  if(!(ficarNaAtual&&a&&((a.ref||{})[tipo]||[]).length)){const id={mineracao:ship,salvage:svShip,combate:cbShip}[tipo],n=naveDe(tipo,id)||N.find(x=>((x.ref||{})[tipo]||[]).length);if(n){nvShip=n.id;nvModo=tipo==="mineracao"?id:"";ls("vg-nv",nvShip)}}
  nvIrCat(tipo==="combate"?"":tipo);
  nvBusca="";if(location.hash==="#naves")render();else location.hash="naves";
  setTimeout(()=>{const el=document.getElementById(alvo||"nvdet");if(el){el.scrollIntoView({behavior:"smooth",block:"start"});if(alvo)el.classList.add("flash")}},80)}
function goFit(ore){const g=groupOf(ore);nvGrupo=g?g.id:"comuns";abrirNave("mineracao",true,"nvgrupo")}
const irNaves=(tipo,txt)=>`<p class="nvir"><button class="go" data-nvir="${tipo}">${txt}</button></p>`;
function oreTable(){
  const LV=M().niveis,rows=[...M().minerios].sort((a,b)=>((a[sortK]??-1)>(b[sortK]??-1)?1:-1)*sortD);
  const h=[["Minério",0],["Preço aUEC/SCU",2],["Instabilidade",3],["Resistência",4],["Grupo",9],["Assinatura",1]];
  return `<div class="scroll"><table class="stack"><thead><tr>${h.map(x=>`<th data-k="${x[1]}">${x[0]}${sortK===x[1]?(sortD>0?" ▲":" ▼"):""}</th>`).join("")}</tr></thead><tbody>
  ${rows.map(o=>`<tr><td data-l="Minério"><b>${esc(o[0])}</b></td><td class="n" data-l="Preço">${fmt(o[2])}</td><td data-l="Instabilidade"><span class="lv l${o[3]}">${LV[o[3]]}</span></td><td data-l="Resistência"><span class="lv l${o[4]}">${LV[o[4]]}</span></td><td data-l="Grupo"><button class="go" data-ore="${esc(o[0])}">${esc((groupOf(o[0])||{n:""}).n.split(" · ")[0])}</button></td><td class="n" data-l="Assinatura">${fmt(o[1])}</td></tr>`).join("")}</tbody></table></div>
  <p class="note">Preço-base de servidor (SCMINER); o valor real oscila, confira no UEX Corp ou no terminal. Toque no cabeçalho para ordenar e no grupo para ver o fit da sua nave, na aba Naves.</p>`}
function simpleTable(head,rows,numCols=[],lkCols=[]){
  return `<div class="scroll"><table class="stack"><thead><tr>${head.map(h=>`<th>${h}</th>`).join("")}</tr></thead><tbody>${rows.map(r=>`<tr>${r.map((c,j)=>`<td data-l="${esc(head[j])}"${numCols.includes(j)?' class="n"':""}>${lkCols.includes(j)?lk(c):esc(c)}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`}
function mining(){
  const subs=[["minerios","Minérios"],["equip","Módulos e gadgets"],["locais","Locais"],["refino","Refino"]];
  return `<div class="hero"><div><h1>Mineração</h1><p>Minérios, módulos, locais e refino. Os fits de cada nave de mineração ficam na aba Naves. Para identificar o minério pelo número do ping, ligue o Scanner no Ao vivo: o nome aparece na tela do jogo e fica guardado na aba Minérios.</p>
  <div class="note">Sugestões da comunidade · patch ${esc(M().patch)} · revisado em ${esc(M().revisado)}</div>${irNaves("mineracao","Ver os fits de mineração na aba Naves")}</div>
  </div>
  <div class="seg" role="group" aria-label="Assunto">${subs.map(s=>`<button data-sub="${s[0]}" aria-pressed="${mSub===s[0]}">${s[1]}</button>`).join("")}</div>
  <section ${mSub!=="minerios"?"hidden":""}><h2>Minérios</h2>
   <div class="panel alert" style="margin-bottom:14px"><h3>Quantainium é volátil</h3>Detona cerca de 15 min depois de minerado. Defina a refinaria antes de fraturar e ejete a carga se o timer apertar. Ouratite e Savrilium são difíceis de quebrar, mas não decaem.</div>
   ${oreTable()}</section>
  <section ${mSub!=="equip"?"hidden":""}><div class="grid2"><div><h2>Gadgets</h2>${simpleTable(["Gadget","Efeito","Quando usar"],M().gadgets,[],[0])}<p class="note">Um gadget por rocha. Sabir contra resistência, BoreMax contra instabilidade.</p></div>
   <div><h2>Módulos</h2>${simpleTable(["Módulo","Tipo","Efeito"],M().modulos,[],[0])}<p class="note">Deluge, Overrun e Clearcut saem da cadeia do Recco Battaglia, em Levski.</p></div></div></section>
  <section ${mSub!=="locais"?"hidden":""}><h2>Locais</h2>${simpleTable(["Sistema","Local","Destaque"],M().locais)}<p class="note">Spawns mudam a cada patch: escaneie e deixe a rocha decidir.</p></section>
  <section ${mSub!=="refino"?"hidden":""}><h2>Refino</h2>${simpleTable(["Método","Rendimento","Tempo/un.","Custo-base","Uso"],M().refino,[1,2,3])}
   <p class="note">Cada refinaria tem bônus ou penalidade por minério, somado ao do método. Confira a cotação no terminal antes de confirmar. Material refinado fica na estação: volte com espaço de carga.</p></section>`}

// ---------- salvage
function salvage(){
  const S=D.salvage;
  const subs=[["materiais","Materiais e refino"],["modulos","Módulos"],["rotina","Rotina e regras"],["venda","Onde vender"]];
  return `<div class="hero"><div><h1>Salvage</h1><p>Materiais, módulos, rotina e o que precisa ou não de refinaria. Os fits de cada nave de salvage ficam na aba Naves.</p>
  <div class="note">Patch ${esc(S.patch)} · revisado em ${esc(S.revisado)} · Star Citizen Wiki e guia oficial da RSI</div>${irNaves("salvage","Ver os fits de salvage na aba Naves")}</div>
  <div class="panel"><h3 style="font-size:18px;color:var(--acc)">Resumo em 3 linhas</h3><ul class="kit" style="margin-top:8px"><li><span>RMC</span><div>Raspagem do casco<em>Vende direto, sem refino</em></div></li><li><span>Estrutural</span><div>Rubble, Pieces ou Salvage, conforme a nave<em>Precisa de refinaria e vira Construction Materials</em></div></li><li><span>Componentes</span><div>Tire com tractor antes de fraturar<em>Venda onde o item é vendido</em></div></li></ul></div></div>
  <div class="seg" role="group" aria-label="Assunto">${subs.map(s=>`<button data-ssub="${s[0]}" aria-pressed="${svSub===s[0]}">${s[1]}</button>`).join("")}</div>
  <section ${svSub!=="materiais"?"hidden":""}><h2>Materiais e refino</h2>${simpleTable(["Material","De onde vem","Refinar?","Observação","Valor"],S.materiais)}
   <p class="note">Quanto maior a nave, menos denso o material estrutural e maior o rendimento após o refino (Rubble &lt; Pieces &lt; Salvage), em troca de mais tempo na refinaria. Preços de servidor; confira no terminal ou no UEX Corp.</p></section>
  <section ${svSub!=="modulos"?"hidden":""}><h2>Módulos de raspagem</h2>${simpleTable(["Módulo","Raio","Aproveitamento","Perfil","Onde"],S.modulos,[],[0])}
   <p class="note">Todos são S1 e encaixam nas cabeças S2. O ReadyGrip ocupa um slot e funciona como tractor. Na Hyūn cada cabeça tem dois encaixes e o segundo vem vazio.</p></section>
  <section ${svSub!=="rotina"?"hidden":""}><h2>Rotina e regras</h2><div class="panel">${fitRows(S.rotina)}</div>
   <div class="panel alert" style="margin-top:14px"><h3>Fraturar é destruir</h3>Fraturar uma nave segue as mesmas regras de destruí-la com armas: mata quem estiver dentro e pode render CrimeStat. Só é seguro em nave sem dono, de missão, já destruída, de alvo com CrimeStat 3+ ou fora do alcance do comm array.</div></section>
  <section ${svSub!=="venda"?"hidden":""}><h2>Onde vender e refinar</h2>${simpleTable(["O quê","Onde","Valor / dica"],S.venda)}
   <p class="note">Ferros-velhos e Grim HEX pagam menos, mas não têm segurança: úteis para quem carrega carga ilegal ou tem CrimeStat.</p></section>`}

// ---------- combate
const corFit=t=>t==="PvP"?"var(--bad)":t==="PvE"?"var(--good)":"var(--hud)";
const fitCard=f=>`<article class="panel ship"><span class="lv" style="background:color-mix(in srgb,${corFit(f.t)} 22%,transparent);color:${corFit(f.t)}">${esc(f.t)}</span>${f.derivado?` <span class="lv" style="background:color-mix(in srgb,var(--warn) 22%,transparent);color:var(--warn)">Sugestão SC Verse Guide</span>`:""}${/^4\./.test(f.v||"")?` <span class="lv" style="background:color-mix(in srgb,var(--warn) 22%,transparent);color:var(--warn)" title="O 5.0 mudou dano, escudos e blindagem. Confira no Erkul.">Antes do 5.0</span>`:""}<h3 style="margin-top:8px">${esc(f.nome)}</h3><div class="meta">${f.derivado?`montado por analogia com: ${esc(f.base)}`:`build da comunidade · por ${esc(f.autor)} · salvo no ${esc(f.v)}`}</div>
     ${fitRows([["Armas",f.armas],...(f.misseis?[["Mísseis",f.misseis]]:[]),["Componentes",f.comp,"escudo · usina · resfriador · radar · quantum · motor de salto"]],1)}<p class="note">${esc(f.nota)}</p></article>`;
function combate(){
  const C=D.combate,subs=[["armas","Armas do meta"],["dicas","Dicas PvP e PvE"]];
  return `<div class="hero"><div><h1>Combate</h1><p>As armas que mais aparecem nos builds e dicas para PvP e PvE. Os fits de cada nave ficam na aba Naves.</p>
  <div class="note">Sugestões da comunidade · patch ${esc(C.patch)} · revisado em ${esc(C.revisado)} · ${esc(C.fonte)}</div>${irNaves("combate","Ver os fits de combate na aba Naves")}</div>
  <div class="panel"><h3 style="font-size:18px;color:var(--acc)">Resumo do meta</h3><ul class="kit" style="margin-top:8px">${C.dicas.slice(0,3).map(x=>`<li><span>${esc(x[0])}</span><div>${esc(x[1])}</div></li>`).join("")}</ul></div></div>
  <div class="seg" role="group" aria-label="Assunto">${subs.map(s=>`<button data-csub="${s[0]}" aria-pressed="${cbSub===s[0]}">${s[1]}</button>`).join("")}</div>
  <section ${cbSub!=="armas"?"hidden":""}><h2>Armas do meta</h2>${simpleTable(["Arma","Tipo","Tamanho","Por que aparece nos builds"],C.armas,[],[0])}
   <p class="note">Lista tirada dos builds mais votados do patch no Erkul. Stats e lojas: SPViewer e UEX Corp.</p></section>
  <section ${cbSub!=="dicas"?"hidden":""}><h2>Dicas PvP e PvE</h2><div class="panel">${fitRows(C.dicas)}</div></section>`}

// ---------- naves (história, para que serve e fits, tudo numa página por nave)
// os fits de combate, mineração e salvage ficam no arquivo de cada assunto e naves.json aponta para eles (ref)
function navesFits(sh){
  const cat=nvCatDe(sh),cats=nvCats(sh),varias=cats.length>1,fn=sh.funcoes||{},nomeCat=c=>(D.naves.categorias.find(x=>x.id===c)||{}).n||c;
  const serve=c=>!varias||cat===c||!cats.includes(c); // mineração, salvage e mapa de carga só na categoria deles
  const catDoFit=f=>cats.find(c=>((fn[c]||{}).fits||[]).includes(f.t))||sh.cat;
  const r=sh.ref||{};let h="";const irma=sh.de&&D.naves.naves.find(x=>x.id===sh.de);
  const daNave=x=>((x.ref||{}).combate||[]).flatMap(id=>(D.combate.naves.find(c=>c.id===id)||{fits:[]}).fits).concat(x.fits||[]);
  const todos=daNave(irma||sh),cb=varias?todos.filter(f=>catDoFit(f)===cat):todos,filtra=cb.some(f=>f.t==="PvP")&&cb.some(f=>f.t==="PvE"),luta=filtra?cbModo:"Todos",ver=cb.filter(f=>luta==="Todos"||f.t.includes(luta));
  const varios=cb.length&&((r.mineracao||[]).length||(r.salvage||[]).length);
  const dica=varias&&(fn[cat]||{}).dica?`<div class="tip" style="margin:0 0 12px">${esc(fn[cat].dica)}</div>`:"";
  const htCb=!cb.length?"":`${varios?`<h3 class="nvsub">Armas e componentes</h3>`:""}${irma?`<p class="note">Ainda não há build 5.0 só dela. Estes fits são da ${esc(irma.n)}, que tem o mesmo casco: confira no Erkul se cada peça encaixa.</p>`:""}
   ${!filtra?"":`<div class="tier" role="group" aria-label="Tipo de luta">${["Todos","PvP","PvE"].map(m=>`<button data-cmodo="${m}" aria-pressed="${cbModo===m}">${m}</button>`).join("")}</div>`}
   <div class="ships">${ver.map(fitCard).join("")}</div>
   <p class="note">Monte e confira no <a href="https://www.erkul.games/browse" target="_blank" rel="noopener">Erkul</a> antes de comprar: energia, preço e onde vender cada peça.${cb.some(f=>/^4\./.test(f.v||""))?` Fits marcados "Antes do 5.0" foram salvos no 4.10 e o 5.0 mudou dano, escudos e blindagem.`:""}${cb.some(f=>f.derivado)?" "+esc(D.combate.nota_derivados||""):""}</p>`;
  const mn=(serve("mineracao")?r.mineracao||[]:[]).map(id=>M().naves.find(x=>x.id===id)).filter(Boolean);
  if(mn.length){
    const mo=mn.find(x=>x.id===nvModo)||mn[0],F=fitsDe(mo),G=M().grupos,g=G.find(x=>x.id===nvGrupo)||G[0],f=F[g.id];
    h+=`${mo.tip?`<div class="tip" style="margin:0 0 12px">${esc(mo.tip)}</div>`:""}${mn.length>1?`<div class="tier" role="group" aria-label="Tripulação">${mn.map(x=>`<button data-nvmodo="${x.id}" aria-pressed="${x.id===mo.id}">${esc(x.n)}</button>`).join("")}</div>`:""}
    ${mo.kit?`<article class="panel ship gen" style="margin-bottom:14px"><h3>Montagem versátil</h3><div class="meta">Para sair sem alvo definido. Indo atrás de um tipo de minério, escolha abaixo.</div>${fitRows(mo.kit,1)}${mo.kitNote?`<p class="note">${esc(mo.kitNote)}</p>`:""}</article>`:""}
    <div class="tier" id="nvgrupo" role="group" aria-label="Tipo de minério">${G.map(x=>`<button data-nvgrupo="${x.id}" aria-pressed="${x.id===g.id}">${esc(x.n.split(" · ")[0])}</button>`).join("")}</div>
    <article class="panel ship${f&&f.na?" na":""}"><h3>${esc(g.n)}</h3><div class="meta">${esc(g.d)}</div><div class="chips">${g.o.map(o=>`<span>${esc(nomePT(o))}</span>`).join("")}</div>${f&&f.na?`<p class="nope">${esc(f.na)}</p>`:fitRows(f,1)}</article>`}
  const sv=(serve("salvage")?r.salvage||[]:[]).map(id=>D.salvage.naves.find(x=>x.id===id)).filter(Boolean);
  h+=sv.map(x=>`${mn.length?`<h3 class="nvsub">Salvage</h3>`:""}<div class="ships"><article class="panel ship gen"><h3>Fit de salvage</h3><div class="meta">Módulos S1 de raspagem</div>${fitRows(x.fit,1)}${x.tip?`<div class="tip">${esc(x.tip)}</div>`:""}${x.fonte?`<p class="nvfonte">Fonte: <a href="${esc(x.fonte[1])}" target="_blank" rel="noopener">${esc(x.fonte[0])}</a></p>`:""}</article><article class="panel ship"><h3>O que ela rende</h3>${fitRows(x.info.filter(i=>i[0]!=="Preço"))}</article></div><p class="note">${esc(x.nota||"O rendimento depende mais do aproveitamento do módulo do que da área: Cinch e Hart não perdem nada.")}</p>`).join("");
  h+=htCb;
  if(r.transporte&&serve("carga"))h+=`<button class="go nvmapa" data-tship="${esc(r.transporte)}" data-nvmapa="1">Ver o mapa de carga desta nave</button>`;
  const outra=varias&&todos.length?cats.find(c=>c!==cat&&todos.some(f=>catDoFit(f)===c)):"";
  if(outra&&!cb.length&&!mn.length&&!sv.length)return `${dica}<div class="panel"><p style="margin:0">Para esta função as armas e os componentes não mudam. O fit dela está em <button class="lj" data-nvfun="${outra}">${esc(nomeCat(outra))}</button>.</p></div>${h}`;
  return dica+(cb.length||mn.length||sv.length?h:`<div class="panel"><p style="margin:0">Ainda não há build do 5.0 para ela no Erkul. Enquanto isso, veja as <a href="#combate">armas do meta</a> e escolha pelo tamanho dos encaixes da ficha.</p></div>${h}`)}
const semAcento=t=>String(t).normalize("NFD").replace(/[\u0300-\u036f]/g,"").toLowerCase().replace(/[^a-z0-9]+/g," ").trim();
function navesLista(){
  const N=D.naves,sh=N.naves.find(x=>x.id===nvShip)||N.naves[0],q=semAcento(nvBusca);
  const L=q?N.naves.filter(x=>q.split(" ").every(p=>semAcento(x.n+" "+x.f).includes(p))):N.naves.filter(x=>nvCats(x).includes(nvCatDe(sh))),c=N.categorias.find(x=>x.id===nvCatDe(sh));
  return `<p class="meta" role="status">${q?(L.length?`${L.length} ${L.length===1?"encontrado":"encontrados"}`:"Nada com esse nome. Tente só uma parte dele."):`${esc(c.n)}: ${esc(c.d)}`}</p>
  <div class="tier picker" role="group" aria-label="${!q&&nvVeic(c.id)?"Veículos":"Naves"}">${L.map(x=>`<button data-nvship="${x.id}" aria-pressed="${x.id===sh.id}">${esc(x.n)}</button>`).join("")}</div>`}
function naves(){
  const N=D.naves,sh=N.naves.find(x=>x.id===nvShip)||N.naves[0];
  const pr=LJ&&sh.loja&&LJ.naves[sh.loja],menor=l=>l&&l.length?Math.min(...l.map(x=>x[0])):null,compra=pr&&menor(pr.c),alug=pr&&menor(pr.a);
  const ficha=[...sh.ficha,...(compra?[["Compra a partir de",fmt(compra)+" aUEC"]]:[]),...(alug?[["Aluguel de 1 dia a partir de",fmt(alug)+" aUEC"]]:[])];
  return `<div class="livehead"><h1>Naves</h1><p>São ${N.naves.filter(x=>!nvCats(x).some(nvVeic)).length} naves e ${N.naves.filter(x=>nvCats(x).some(nvVeic)).length} veículos terrestres e motos. Escolha pelo que você quer fazer, ou busque pelo nome, e veja para que cada um serve. As naves têm também história e fits.</p></div>
  <div class="mf nvbusca"><input type="search" data-nvbusca="1" value="${esc(nvBusca)}" placeholder="Buscar nave, veículo ou fabricante" aria-label="Buscar nave, veículo ou fabricante"></div>
  <div class="catgrid nvcats" role="group" aria-label="Categoria">${N.categorias.map(c=>{const n=N.naves.filter(x=>nvCats(x).includes(c.id)).length;return n?`<button class="catbtn" data-nvcat="${c.id}" aria-pressed="${c.id===nvCatDe(sh)}"><b>${esc(c.n)}</b><small>${n} ${c.v?"veículos":"naves"}</small></button>`:""}).join("")}</div>
  <div id="nvlista">${navesLista()}</div>
  ${LIVE.nave&&nvDet===sh.id?`<span class="detect">● ${sh.serve?"Veículo detectado":"Nave detectada"} no jogo: ${esc(LIVE.nave)}</span>`:""}
  <article id="nvdet">
  <div class="panel nvtopo${sh.img?" comfoto":""}"><div class="nvtit"><small>${esc(sh.f)}</small><h2>${esc(sh.n)}</h2><p>${esc(sh.frase)}</p>${sh.loja?ljBotao(sh.loja):""}</div>
   ${sh.img?`<img src="${esc(sh.img)}" alt="${esc(sh.n)}" loading="lazy">`:""}
   <dl class="nvficha">${ficha.map(x=>`<div><dt>${esc(x[0])}</dt><dd>${esc(x[1])}</dd></div>`).join("")}</dl></div>
  ${sh.serve?`<section><h2>Para que serve</h2><div class="panel"><ul class="nvserve">${sh.serve.map(x=>`<li>${esc(x)}</li>`).join("")}</ul><p class="nvfonte">Fonte: ${sh.fontes.map(x=>`<a href="${esc(x[1])}" target="_blank" rel="noopener">${esc(x[0])}</a>`).join(" · ")}</p></div></section></article>`:`<div class="nvduas"><section><h2>No que ela se encaixa</h2><div class="panel"><ul class="nvusos">${[...sh.usos].sort((a,b)=>b[1]-a[1]).map(u=>`<li class="u${u[1]}"><b>${esc(u[0])}</b><span class="nvnota"><i aria-hidden="true">${[1,2,3].map(k=>`<em class="${k<=u[1]?"on":""}"></em>`).join("")}</i>${esc(N.notas[u[1]])}</span><p>${esc(u[2])}</p></li>`).join("")}</ul>
   <p class="nvsim"><b>Ideal para:</b> ${esc(sh.ideal)}</p><p class="nvnao"><b>Escolha outra se:</b> ${esc(sh.evite)}</p></div></section>
  <section><h2>História</h2><div class="panel nvhist">${sh.historia.map(p=>`<p>${esc(p)}</p>`).join("")}<p class="nvfonte">Fonte: ${sh.fontes.map(x=>`<a href="${esc(x[1])}" target="_blank" rel="noopener">${esc(x[0])}</a>`).join(" · ")}</p></div></section></div>
  <section id="nvfits"><h2>${nvVeic(nvCatDe(sh))?"Função":"Fits sugeridos"}</h2>${nvCats(sh).length>1?`<div class="seg nvfun" role="group" aria-label="Função">${nvCats(sh).map(c=>`<button data-nvfun="${c}" aria-pressed="${c===nvCatDe(sh)}">${esc((N.categorias.find(x=>x.id===c)||{}).n)}</button>`).join("")}</div>`:""}${nvVeic(nvCatDe(sh))?`<div class="panel"><p style="margin:0">O fit de mineração está na categoria <button class="lj" data-nvfun="${sh.cat}">${esc((N.categorias.find(x=>x.id===sh.cat)||{}).n)}</button>.</p></div>`:navesFits(sh)}</section></article>`}
  <p class="note">Patch ${esc(N.patch)} · revisado em ${esc(N.revisado)}. As notas de uso são avaliação do SC Verse Guide. ${esc(N.fonte)}</p>`}

// ---------- transporte (mapa de carga)

// ---------- empacotamento: quantas caixas de cada tamanho cabem (maiores primeiro)
const CX=[[32,2,2,8],[24,2,2,6],[16,2,2,4],[8,2,2,2],[4,2,1,2],[2,1,1,2],[1,1,1,1]]; // scu, largura, altura, comprimento
function empacotar(g){const out=[];
  const pack=(x,z,y,w,l,h)=>{if(w<=0||l<=0||h<=0)return;
    for(const[s,bw,bh,bl]of CX){if(s>g[5]||bh>h)continue;
      const op=[[bw,bl],[bl,bw]].filter(o=>o[0]<=w&&o[1]<=l);if(!op.length)continue;
      const[ow,ol]=op.sort((a,b)=>Math.floor(w/b[0])*Math.floor(l/b[1])-Math.floor(w/a[0])*Math.floor(l/a[1]))[0];
      const nx=Math.floor(w/ow),nz=Math.floor(l/ol),ny=Math.floor(h/bh);
      for(let i=0;i<nx;i++)for(let k=0;k<nz;k++)for(let j=0;j<ny;j++)out.push({x:x+i*ow,z:z+k*ol,y:y+j*bh,w:ow,l:ol,h:bh,s});
      pack(x+nx*ow,z,y,w-nx*ow,l,h);pack(x,z+nz*ol,y,nx*ow,l-nz*ol,h);pack(x,z,y+ny*bh,nx*ow,nz*ol,h-ny*bh);return}};
  pack(g[0],g[1],g[6]>0?100:0,g[2],g[3],g[4]);return out}
function resumoCaixas(bx){const c={};bx.forEach(b=>c[b.s]=(c[b.s]||0)+1);return Object.keys(c).map(Number).sort((a,b)=>b-a).map(s=>`${c[s]} × ${s} SCU`).join(" + ")}
const CORCX={32:"#e8b04a",24:"#ef8f5a",16:"#c77ddb",8:"#6fa8f0",4:"#5ad1d6",2:"#9bd57a",1:"#8a96a3"};
function vista3d(sh){const bx=sh.grids.flatMap(g=>empacotar(g).map(b=>({...b,y:b.y>=100?b.y-100+Math.max(...sh.grids.filter(q=>!q[6]).map(q=>q[4]),0):b.y})));
  if(!bx.length)return"";const u=16,cos=Math.cos(Math.PI/6),sin=.5;
  const P=(x,y,z)=>[(x-z)*cos*u,(x+z)*sin*u-y*u];
  let X0=1e9,Y0=1e9,X1=-1e9,Y1=-1e9;bx.forEach(b=>[[b.x,b.y,b.z],[b.x+b.w,b.y+b.h,b.z+b.l],[b.x+b.w,b.y,b.z],[b.x,b.y,b.z+b.l],[b.x,b.y+b.h,b.z]].forEach(q=>{const[a,c]=P(...q);X0=Math.min(X0,a);X1=Math.max(X1,a);Y0=Math.min(Y0,c);Y1=Math.max(Y1,c)}));
  bx.sort((a,b)=>(a.x+a.z+a.y)-(b.x+b.z+b.y)||a.y-b.y);
  const poly=(pts,f,o)=>`<polygon points="${pts.map(q=>P(...q).map(n=>n.toFixed(1)).join(",")).join(" ")}" fill="${f}" fill-opacity="${o}" stroke="#0b1016" stroke-width="1"/>`;
  let svg=`<svg class="cargo3d" viewBox="${X0-8} ${Y0-8} ${X1-X0+16} ${Y1-Y0+16}" role="img" aria-label="Vista 3D das caixas na ${esc(sh.n)}">`;
  bx.forEach(b=>{const c=CORCX[b.s],x=b.x,y=b.y,z=b.z,X=x+b.w,Y=y+b.h,Z=z+b.l;
    svg+=`<g><title>Caixa de ${b.s} SCU</title>`+poly([[x,Y,z],[X,Y,z],[X,Y,Z],[x,Y,Z]],c,.95)+poly([[X,y,z],[X,Y,z],[X,Y,Z],[X,y,Z]],c,.7)+poly([[x,y,Z],[X,y,Z],[X,Y,Z],[x,Y,Z]],c,.5)+`</g>`});
  return svg+`</svg>`}
function mapaCarga(sh,c){
  const G=sh.grids;let X0=1e9,Z0=1e9,X1=-1e9,Z1=-1e9;
  G.forEach(g=>{X0=Math.min(X0,g[0]);Z0=Math.min(Z0,g[1]);X1=Math.max(X1,g[0]+g[2]);Z1=Math.max(Z1,g[1]+g[3])});
  const W=X1-X0,L=Z1-Z0,pad=.6,u=24;
  let svg=`<svg class="cargo" viewBox="${-pad*u} ${-pad*u} ${(W+2*pad)*u} ${(L+2*pad)*u}" role="img" aria-label="Mapa de carga da ${esc(sh.n)}, visto de cima">`;
  svg+=`<defs><pattern id="cel" width="${u}" height="${u}" patternUnits="userSpaceOnUse"><path d="M${u} 0H0V${u}" fill="none" stroke="${c}" stroke-opacity=".35" stroke-width="1"/></pattern></defs>`;
  const hmax=Math.max(...G.map(g=>g[4]));
  G.forEach(g=>{const x=(g[0]-X0)*u,y=(g[1]-Z0)*u,w=g[2]*u,l=g[3]*u,op=.18+.5*(g[4]/hmax);
    const cima=g[6]>0;
    svg+=`<g><title>${cima?"Grid no andar de cima: ":""}${g[2]}×${g[3]} de base, ${g[4]} de altura = ${g[2]*g[3]*g[4]} SCU · maior caixa ${g[5]} SCU · cabe ${resumoCaixas(empacotar(g))}</title>`+(cima?`<rect x="${x+3}" y="${y+3}" width="${w-6}" height="${l-6}" rx="3" fill="none" stroke="var(--warn)" stroke-width="2" stroke-dasharray="6 4"/>`:`<rect x="${x}" y="${y}" width="${w}" height="${l}" rx="3" fill="${c}" fill-opacity="${op}" stroke="${c}" stroke-width="2"/><rect x="${x}" y="${y}" width="${w}" height="${l}" fill="url(#cel)"/>`);
    if(!cima)empacotar(g).filter(b=>b.y===0).forEach(b=>{svg+=`<rect x="${(b.x-X0)*u+2}" y="${(b.z-Z0)*u+2}" width="${b.w*u-4}" height="${b.l*u-4}" rx="2" fill="${CORCX[b.s]}" fill-opacity=".28" stroke="${CORCX[b.s]}" stroke-width="1.5"/>`;if(b.w*b.l>=4)svg+=`<text x="${(b.x-X0+b.w/2)*u}" y="${(b.z-Z0+b.l/2)*u}" text-anchor="middle" dominant-baseline="middle" class="ct cs">${b.s}</text>`});
    svg+=`</g>`});
  return svg+`</svg>`}
// ---------- transporte: missões de carga (hauling) e trade com o saldo do jogador
let TRD=null, trdErro="", trF={saldo:ls("vg-saldo")||"",manual:ls("vg-saldo-man")==="1",pct:+(ls("vg-pct")||80),scu:"",sis:"",risco:"alto",ord:"hora",ilegal:false,modo:ls("vg-trmodo")||"lucro",onde:""};
async function trdCarregar(forcar){
  if(TRD||trdErro==="carregando"||(trdErro&&!forcar))return;
  if(location.protocol==="file:"){trdErro="abra o SC Verse Guide pelo atalho: os preços vêm do app";return}
  trdErro="carregando";
  try{const r=await fetch("catalogo/comercio.json",{cache:"no-cache"});
    if(!r.ok)throw new Error(r.status===503?"sem internet e ainda sem preços salvos":"o app não respondeu ("+r.status+")");
    const j=await r.json();if(!j||!Array.isArray(j.precos))throw new Error("resposta inesperada");TRD=j;trdErro=""}
  catch(e){trdErro=String(e.message||e)}
  if(atual==="transporte"&&trSub==="trade")render()}
const RISCO=["baixo","medio","alto"],RISCO_N={baixo:"baixo",medio:"médio",alto:"alto"},RISCO_C={baixo:"var(--ok,#5fcf8f)",medio:"var(--warn)",alto:"var(--bad)"};
const riscoTag=r=>`<span class="lv" style="background:color-mix(in srgb,${RISCO_C[r]} 22%,transparent);color:${RISCO_C[r]}">risco ${RISCO_N[r]}</span>`;
function trdTerminalRisco(t){const m=[];let r="baixo";
  if(t[2]==="Pyro"){r="alto";m.push("Pyro: sem polícia da UEE")}
  else if(t[2]==="Nyx"){r="alto";m.push("Nyx: sistema sem lei")}
  else if(t[1]==="posto"){r="medio";m.push("posto na superfície, longe da segurança")}
  if(t[8]){r="alto";m.push("terminal sem perguntas (fora da lei)")}
  return {r,m}}
const rmax=(a,b)=>RISCO.indexOf(a)>=RISCO.indexOf(b)?a:b;
function trdSaldo(){return trF.manual||LIVE.uec==null?(+String(trF.saldo).replace(/\D/g,"")||0):LIVE.uec}
function trdScu(){const sh=D.transporte.naves.find(x=>x.id===trShip);return +trF.scu||(sh?sh.scu:0)}
function trdRotas(opt){opt=opt||{};
  const P=D.transporte.trade,tm=P.tempo_min,TR=TRD.terminais,ME=TRD.mercadorias,agora=Date.now()/1000;
  const saldo=trdSaldo(),verba=Math.floor(saldo*trF.pct/100),cap=trdScu();if(!verba||!cap)return [];
  const por={};TRD.precos.forEach(p=>{if(agora-p[6]>7*86400)return;(por[p[0]]=por[p[0]]||{c:[],v:[]});if(p[2]>0)por[p[0]].c.push(p);if(p[4]>0)por[p[0]].v.push(p)});
  const out=[];
  for(const mid in por){const me=ME[mid]||["?",0];if(me[1]&&!trF.ilegal)continue;
    const {c,v}=por[mid];
    for(const a of c){const ta=TR[a[1]];if(!ta)continue;if(trF.sis&&!opt.perto&&ta[2]!==trF.sis)continue;
      const px=opt.perto?trdPerto(ta,opt.perto):0;if(opt.perto&&px<2)continue;
      for(const b of v){if(b[1]===a[1]||b[4]<=a[2])continue;if(opt.ate&&b[1]!==opt.ate)continue;const tb=TR[b[1]];if(!tb)continue;if(trF.sis&&!opt.ate&&tb[2]!==trF.sis)continue;
        let scu=Math.min(cap,Math.floor(verba/a[2]));if(a[3]>0)scu=Math.min(scu,a[3]);if(b[5]>0)scu=Math.min(scu,b[5]);
        if(scu<1)continue;
        const lucro=Math.round(scu*(b[4]-a[2])),inv=Math.round(scu*a[2]);
        const mesmoSis=ta[2]===tb[2],mesmoPl=mesmoSis&&ta[3]&&ta[3]===tb[3];
        let voo=mesmoPl?tm.mesmo_planeta:mesmoSis?tm.mesmo_sistema:tm.outro_sistema;
        if(ta[2]==="Pyro"||tb[2]==="Pyro")voo+=tm.pyro_extra;
        const carga=Math.min(tm.carga_max,tm.carga_base+scu*tm.carga_por_scu)*2;
        const min=Math.round(voo+carga+(opt.perto&&px<3?tm.ate_origem:0));
        const ra=trdTerminalRisco(ta),rb=trdTerminalRisco(tb);let r=rmax(ra.r,rb.r);const mot=[...new Set([...ra.m,...rb.m])];
        if(!mesmoSis){r="alto";mot.push("troca de sistema pelo gateway")}
        if(me[1]){r=rmax(r,"medio");mot.push("carga ilegal: scan dá CrimeStat")}
        if(RISCO.indexOf(r)>RISCO.indexOf(trF.risco))continue;
        const pp=P.perda[r],esperado=Math.round(lucro*(1-pp)-pp*inv);
        out.push({mid,nome:me[0],il:me[1],a,b,ta,tb,px,scu,lucro,inv,min,hora:Math.round(lucro*60/min),esp:esperado,esph:Math.round(esperado*60/min),r,mot,pp,velho:Math.max(agora-a[6],agora-b[6])})}}}
  const k={hora:"esph",viagem:"lucro",risco:"esph"}[trF.ord]||"esph";
  out.sort((x,y)=>trF.ord==="risco"?(RISCO.indexOf(x.r)-RISCO.indexOf(y.r))||(y.esph-x.esph):(y[k]-x[k]));
  // uma rota por mercadoria/origem para a lista não repetir a mesma compra
  const vis=new Set();return out.filter(x=>{const ch=x.mid+"|"+x.a[1];if(vis.has(ch))return false;vis.add(ch);return true}).slice(0,opt.lim||15)}
const trdLugar=t=>`${esc(t[0])}<small>${esc([t[4]||t[3],t[2]].filter(Boolean).join(" · "))}</small>`;
const haTempo=s=>s<3600?"há menos de 1 h":s<86400?"há "+Math.round(s/3600)+" h":"há "+Math.round(s/86400)+" dia"+(s>=172800?"s":"");
// onde o jogador está: lido do Game.log ou escolhido na lista
function trdOnde(){if(trF.onde){const t=Object.values(TRD.terminais).find(x=>x[0].toLowerCase()===trF.onde.trim().toLowerCase());if(t)return {sis:t[2],plan:t[3],lugar:t[0],manual:1}}
  const o=ondeEstou(LIVE.local);return o&&(o.lugar||o.plan)?o:null}
function trdPerto(t,o){const sem=x=>String(x||"").toLowerCase().replace(/[^a-z0-9]/g,"");
  if(o.lugar&&o.lugar.length>2&&(sem(t[0]).includes(sem(o.lugar))||sem(o.lugar).includes(sem(t[0]))))return 3;
  if(o.plan&&(sem(t[3])===sem(o.plan)||sem(t[4])===sem(o.plan)))return 2;
  if(o.sis&&sem(t[2])===sem(o.sis))return 1;return 0}
function trdTabela(R){return `<div class="scroll"><table class="stack"><thead><tr><th>Mercadoria</th><th>Compra em</th><th>Vende em</th><th>SCU</th><th>Investe</th><th>Lucro</th><th>Tempo</th><th>Lucro/h</th><th>Risco</th></tr></thead><tbody>
   ${R.map(x=>`<tr><td data-l="Mercadoria"><b>${esc(x.nome)}</b>${x.il?' <span class="lv" style="color:var(--bad)">ilegal</span>':""}</td>
   <td data-l="Compra em">${trdLugar(x.ta)}<small>${fmt(x.a[2])} aUEC/SCU</small>${x.px===3?'<span class="ljperto">aqui</span>':x.px===2?'<span class="ljperto">perto</span>':""}</td><td data-l="Vende em">${trdLugar(x.tb)}<small>${fmt(x.b[4])} aUEC/SCU</small></td>
   <td class="n" data-l="SCU">${fmt(x.scu)}</td><td class="n" data-l="Investe">${fmt(x.inv)}</td><td class="n" data-l="Lucro"><b>${fmt(x.lucro)}</b></td><td class="n" data-l="Tempo">~${x.min} min</td>
   <td class="n" data-l="Lucro/h">${fmt(x.hora)}<small>com risco: ${fmt(x.esph)}</small></td><td data-l="Risco">${riscoTag(x.r)}<small>${esc(x.mot.join("; ")||"Stanton, terminais com segurança")}</small><small>preço ${haTempo(x.velho)}</small></td></tr>`).join("")}</tbody></table></div>`}
function trdProj(titulo,sub,lucro,inv,min,esph,pp,r){const vph=60/min;
  return `<div class="panel"><h3>${titulo}</h3><p class="meta">${sub} ${riscoTag(r)}</p>
   <div class="status"><div><small>Lucro ${inv[1]||"por viagem"}</small><b>${fmt(lucro)}</b><small>investe ${fmt(inv[0])} aUEC</small></div>
   <div><small>Lucro por hora</small><b>${fmt(Math.round(lucro*60/min))}</b><small>~${min} min ${inv[1]?"somando as duas pernas":"("+vph.toFixed(1).replace(".",",")+" por hora)"}</small></div>
   <div><small>Descontando o risco</small><b>${fmt(esph)}/h</b><small>chance estimada de perder a carga: ${Math.round(pp*100)}% por viagem</small></div>
   <div><small>Em 3 horas</small><b>${fmt(esph*3)}</b><small>se nada mudar nos preços; perder uma carga custa ${fmt(inv[0])}</small></div></div></div>`}
function trdResultado(){
  if(!TRD)return trdErro&&trdErro!=="carregando"?`<div class="panel alert"><h3>Sem preços de comércio</h3><p>${esc(trdErro)}.</p><button class="go" data-trdretry="1">Tentar de novo</button></div>`:`<p class="meta">Carregando preços do UEX Corp…</p>`;
  const saldo=trdSaldo(),cap=trdScu();
  if(!saldo)return `<div class="panel"><p>Informe seu saldo em aUEC (ou entre no jogo com o SC Verse Guide aberto, que ele lê sozinho).</p></div>`;
  if(!cap)return `<div class="panel"><p>Escolha a nave ou informe quantos SCU ela leva.</p></div>`;
  const rodape=`<p class="note">Preços do <a href="https://uexcorp.space/trade" target="_blank" rel="noopener">UEX Corp</a>, atualizados ${esc(TRD.gerado)}. SCU limitado pelo seu saldo, pela nave, pelo estoque da origem e pela procura do destino. Tempo, risco e projeção são estimativas do SC Verse Guide: confira o preço no terminal antes de comprar.</p>`;
  const G=trdRotas(),o=trdOnde();
  const geral=()=>{if(!G.length)return `<div class="panel"><p>Nenhuma rota com lucro para esse saldo, nave e filtros. Tente outro sistema ou aceite um risco maior.</p></div>`;
    const m=G[0];return trdProj("Melhor lucro, de qualquer lugar",`${esc(m.nome)}: ${esc(m.ta[0])} → ${esc(m.tb[0])}`,m.lucro,[m.inv],m.min,m.esph,m.pp,m.r)+`<h3 style="margin-top:22px">Rotas de maior lucro</h3>`+trdTabela(G)};
  if(trF.modo==="lucro")return geral()+rodape;
  if(!o)return `<div class="panel alert"><p>Ainda não sei onde você está. Entre no jogo com o SC Verse Guide aberto ou escolha o lugar em "Estou em". Enquanto isso, as rotas de melhor lucro:</p></div>`+geral()+rodape;
  const A=trdRotas({perto:o});
  const daqui=()=>A.length?trdProj("Melhor rota saindo daqui",`${esc(A[0].nome)}: ${esc(A[0].ta[0])} → ${esc(A[0].tb[0])}`,A[0].lucro,[A[0].inv],A[0].min,A[0].esph,A[0].pp,A[0].r)+`<h3 style="margin-top:22px">Rotas saindo daqui</h3>`+trdTabela(A)
    :`<div class="panel"><p>Nenhuma compra com lucro aqui perto (${esc(o.lugar||o.plan)}) para esse saldo e filtros.</p></div>`;
  if(trF.modo==="aqui")return daqui()+rodape;
  // combinado: leva carga daqui até a origem de uma rota de bom lucro e segue nela
  let best=null;
  for(const r2 of G.slice(0,12)){if(trdPerto(r2.ta,o)===3)continue;
    const L1=trdRotas({perto:o,ate:r2.a[1],lim:1});const r1=L1[0];if(!r1)continue;
    const min=r1.min+r2.min,esp=r1.esp+r2.esp,c={r1,r2,min,lucro:r1.lucro+r2.lucro,esph:Math.round(esp*60/min)};
    if(!best||c.esph>best.esph)best=c}
  if(!best)return `<div class="panel"><p>Daqui não dá para levar carga com lucro até o início das melhores rotas agora. Separei as duas outras opções: rotas saindo daqui e a de melhor lucro.</p></div>`+daqui()+`<h2 style="margin-top:28px">Melhor lucro geral</h2>`+geral()+rodape;
  const {r1,r2}=best,rr=rmax(r1.r,r2.r),pp=1-(1-r1.pp)*(1-r2.pp);
  return trdProj("Daqui até a melhor rota",`1) ${esc(r1.nome)}: ${esc(r1.ta[0])} → ${esc(r1.tb[0])} · 2) ${esc(r2.nome)}: ${esc(r2.ta[0])} → ${esc(r2.tb[0])}`,best.lucro,[Math.max(r1.inv,r2.inv),"nas duas pernas"],best.min,best.esph,pp,rr)
   +`<p class="meta">Em vez de ir vazio até ${esc(r2.ta[0])}, você leva ${esc(r1.nome)} daqui e já chega lá com dinheiro no bolso. Depois, repita a perna 2 ou escolha outra rota a partir de lá.</p><h3 style="margin-top:22px">As duas pernas</h3>`+trdTabela([r1,r2])
   +`<h3 style="margin-top:22px">Outras rotas saindo daqui</h3>`+(A.length?trdTabela(A.slice(0,5)):`<p class="meta">Nenhuma.</p>`)+rodape}
function trdPainel(){
  const P=D.transporte.trade,T=D.transporte,sh=T.naves.find(x=>x.id===trShip)||T.naves[0],lido=LIVE.uec!=null&&!trF.manual;
  const sel=(k,ops)=>`<select data-trf="${k}">${ops.map(o=>`<option value="${esc(o[0])}" ${String(trF[k])===String(o[0])?"selected":""}>${esc(o[1])}</option>`).join("")}</select>`;
  return `<h2>Trade com o seu saldo</h2><p class="meta">Compre barato, venda caro. O SC Verse Guide cruza os preços do momento com o seu saldo e a sua nave e mostra as rotas que mais rendem por hora, já pesando o risco de cada lugar.</p>
  <div class="seg" role="group" aria-label="Tipo de sugestão" style="margin:10px 0 6px">${[["lucro","Melhor lucro"],["aqui","Saindo daqui"],["combo","Daqui até a melhor rota"]].map(m=>`<button data-trmodo="${m[0]}" aria-pressed="${trF.modo===m[0]}">${m[1]}</button>`).join("")}</div>
  <div class="mfiltros">
   ${trF.modo!=="lucro"?`<label class="mf"><span>Estou em${!trF.onde&&LIVE.local?" · lido do jogo":""}</span><input type="text" list="trdlugares" data-trf="onde" value="${esc(trF.onde)}" placeholder="${esc((ondeEstou(LIVE.local)||{}).lugar||"escolha o lugar")}"><datalist id="trdlugares">${TRD?[...new Set(Object.values(TRD.terminais).map(t=>t[0]))].sort().map(n=>`<option value="${esc(n)}">`).join(""):""}</datalist></label>`:""}
   <label class="mf"><span>Seu saldo (aUEC)${lido?" · lido do jogo":""}</span><input type="text" inputmode="numeric" data-trf="saldo" value="${esc(lido?fmt(LIVE.uec):trF.saldo)}"></label>
   ${trF.manual&&LIVE.uec!=null?`<button class="go" data-trdjogo="1">Usar o saldo do jogo (${fmt(LIVE.uec)})</button>`:""}
   <label class="mf"><span>Investir até</span>${sel("pct",[[50,"50% do saldo"],[80,"80% do saldo"],[100,"todo o saldo"]])}</label>
   <label class="mf"><span>Nave</span><select data-trship="1">${T.naves.map(n=>`<option value="${esc(n.id)}" ${n.id===sh.id?"selected":""}>${esc(n.n)} (${fmt(n.scu)} SCU)</option>`).join("")}</select></label>
   <label class="mf"><span>Ou SCU</span><input type="text" inputmode="numeric" data-trf="scu" value="${esc(trF.scu)}" placeholder="${fmt(sh.scu)}" size="6"></label>
   <label class="mf"><span>Sistema</span>${sel("sis",[["","Todos"],["Stanton","Stanton"],["Pyro","Pyro"],["Nyx","Nyx"]])}</label>
   <label class="mf"><span>Risco aceito</span>${sel("risco",[["baixo","só baixo"],["medio","até médio"],["alto","qualquer"]])}</label>
   <label class="mf"><span>Ordenar por</span>${sel("ord",[["hora","lucro por hora (com risco)"],["viagem","lucro por viagem"],["risco","menor risco"]])}</label>
   <label class="mf chk"><input type="checkbox" data-trf="ilegal" ${trF.ilegal?"checked":""}> incluir carga ilegal</label></div>
  <div id="trdres">${trdResultado()}</div>
  <h2 style="margin-top:28px">Dicas de segurança e rota</h2><div class="panel">${fitRows(P.dicas)}</div>
  <p class="note">${esc(P.fonte)}</p>`}
function trdHauling(){
  const H=D.transporte.hauling,sv=`<span class="lv" style="background:color-mix(in srgb,var(--warn) 22%,transparent);color:var(--warn)">Sugestão da comunidade</span>`;
  let vivo="";
  if(CAT){const L=CAT.missoes.filter(m=>m._c.grupo==="Transporte"),G={};
    L.forEach(m=>(m.cont.length?m.cont:["(sem empresa no contrato)"]).forEach(c=>{const g=G[c]=G[c]||{n:0,sis:new Set(),min:1e12,max:0};g.n++;m.sis.forEach(s=>g.sis.add(s));if(m.rmin)g.min=Math.min(g.min,m.rmin);g.max=Math.max(g.max,m.rmax||m.rmin||0)}));
    const rows=Object.entries(G).sort((a,b)=>b[1].n-a[1].n).map(([c,g])=>[c,[...g.sis].join(", ")||"—",String(g.n),g.max?uec(g.min<1e12?g.min:g.max,g.max):"—"]);
    vivo=rows.length?`<h3 style="margin-top:22px">Quem oferece no patch atual</h3><p class="meta">Contado no catálogo de missões do jogo (SCMDB).</p>${simpleTable(["Empresa","Sistemas","Contratos","Pagamento"],rows,[2])}`:""}
  else vivo=`<p class="meta" style="margin-top:14px">${catErro&&catErro!=="carregando"?"Catálogo de missões indisponível: "+esc(catErro)+". ":""}${catErro==="carregando"?"Carregando o catálogo de missões do patch…":`<button class="go" data-trcat="1">Ver quantos contratos cada empresa tem neste patch</button>`}</p>`;
  return `<h2>Missões de carga (hauling)</h2><p class="meta">Contratos de transporte: a empresa paga um valor fixo para você levar a carga dela. Não precisa comprar nada, então é o jeito mais seguro de começar.</p>
  <button class="go" data-trmis="1">Ver todos os contratos de transporte na aba Missões</button>
  <div class="ships" style="margin-top:14px">${H.empresas.map(e=>`<article class="panel ship">${sv}<h3 style="margin-top:8px">${esc(e.n)}</h3><div class="meta">${esc(e.sis)}</div><p>${esc(e.o)}</p></article>`).join("")}</div>
  ${vivo}
  <div class="grid2" style="margin-top:22px"><div><h3>Reputação (por empresa)</h3>${simpleTable(["Nível","Rank","Libera"],H.ranks)}</div>
  <div><h3>Distâncias</h3>${simpleTable(["Tipo","O que é"],H.distancias)}</div></div>
  <h3 style="margin-top:22px">Tamanhos de contrato</h3>${simpleTable(["Tamanho","Carga total","Maior caixa","Naves que dão conta"],H.tamanhos)}
  <h3 style="margin-top:22px">Dicas</h3><div class="panel">${fitRows(H.dicas)}</div>
  <p class="note">${esc(H.fonte)}. Os ranks e tamanhos podem mudar a cada patch.</p>`}
function transporte(){
  const T=D.transporte,c="#5fcf8f",sh=T.naves.find(x=>x.id===trShip)||T.naves[0];
  const subs=[["mapa","Mapa de carga"],["comparar","Comparar naves"],["missoes","Missões de carga"],["trade","Trade"],["dicas","Caixas e dicas"]];
  if(trSub==="trade")trdCarregar();if(trSub==="missoes")carregarCatalogo();
  const ng=sh.grids.length,cam=[...new Set(sh.grids.map(g=>g[4]))].sort((a,b)=>a-b).join(", ");
  const rows=T.naves.map(n=>[n.n,n.f,n.scu,n.maior,n.grids.length]).concat((T.pequenas||[]).map(r=>[r[0],r[1],r[2],r[3],"—"])).sort((a,b)=>(a[trSort[0]]>b[trSort[0]]?1:-1)*trSort[1]);
  const h=[["Nave",0],["Fabricante",1],["SCU",2],["Maior caixa",3],["Grids",4]];
  return `<div class="hero"><div><h1>Transporte</h1><p>O mapa de carga de cada nave visto de cima: quantos SCU cabem, em quantos grids e qual a maior caixa que entra.</p>
  <div class="note">Patch ${esc(T.patch)} · revisado em ${esc(T.revisado)} · ${esc(T.fonte)}</div></div>
  <div class="panel"><h3 style="font-size:18px;color:var(--acc)">${esc(sh.n)}</h3>${ljBotao(sh.n)}<div class="status"><div><small>Capacidade</small><b>${fmt(sh.scu)} SCU</b></div><div><small>Maior caixa</small><b>${sh.maior} SCU</b></div><div><small>Grids</small><b>${ng}</b><small>altura: ${cam} ${cam==="1"?"camada":"camadas"}</small></div></div></div></div>
  <div class="seg" role="group" aria-label="Assunto">${subs.map(s=>`<button data-tsub="${s[0]}" aria-pressed="${trSub===s[0]}">${s[1]}</button>`).join("")}</div>
  <section ${trSub!=="mapa"?"hidden":""}><h2>Mapa de carga</h2>${detectNote(T.naves,sh.id)}
   ${T.categorias.map(k=>{const ns=T.naves.filter(n=>n.cat===k.id);return ns.length?`<div class="meta" style="margin:10px 0 6px">${esc(k.n)}</div><div class="tier picker" role="group" aria-label="${esc(k.n)}">${ns.map(x=>`<button data-tship="${x.id}" aria-pressed="${x.id===sh.id}">${esc(x.n)}</button>`).join("")}</div>`:""}).join("")}
   <div class="panel caixasres"><small>Carregando só com as maiores caixas possíveis</small><b>${resumoCaixas(sh.grids.flatMap(empacotar))}</b><small>${sh.grids.length>1?"somando os "+sh.grids.length+" grids":"num grid só"} · ${fmt(sh.grids.reduce((a,g)=>a+empacotar(g).reduce((t,b)=>t+b.s,0),0))} de ${fmt(sh.scu)} SCU</small></div>
   <div class="cargoviews"><div class="panel cargobox"><h3>Vista de cima</h3><div class="meta">Frente da nave para cima. Cada quadradinho é 1 SCU de base; as caixas mostram a camada de baixo${sh.grids.some(g=>g[6]>0)?"; tracejado amarelo é um grid no andar de cima":""}. Toque num grid para ver medidas e o que cabe.</div>${mapaCarga(sh,c)}</div>
   <div class="panel cargobox"><h3>Vista 3D</h3><div class="meta">Todas as caixas empilhadas, inclusive as camadas de cima.</div>${vista3d(sh)}</div></div>
   <div class="cxleg">${CX.map(x=>x[0]).filter(s=>s<=sh.maior).map(s=>`<span><i style="background:${CORCX[s]}"></i>${s} SCU</span>`).join("")}</div>
   <p class="note">Posição dos grids aproximada; medidas, capacidade e caixa máxima são as oficiais. A combinação de caixas é calculada pelo SC Verse Guide (maiores primeiro). Para ver o grid dentro do modelo 3D da nave, use o <a href="https://sc-cargo.space" target="_blank" rel="noopener">Cargo Grid Viewer da comunidade</a>.</p>
   <h2 style="margin-top:28px">Naves pequenas</h2><p class="meta">Menos de 24 SCU: só a capacidade máxima e a maior caixa que entra.</p>
   ${simpleTable(["Nave","Fabricante","Capacidade","Maior caixa"],(T.pequenas||[]).map(r=>[r[0],r[1],r[2]+" SCU",r[3]+" SCU"]),[2,3])}</section>
  <section ${trSub!=="comparar"?"hidden":""}><h2>Comparar naves</h2>
   <div class="scroll"><table class="stack"><thead><tr>${h.map(x=>`<th data-tk="${x[1]}">${x[0]}${trSort[0]===x[1]?(trSort[1]>0?" ▲":" ▼"):""}</th>`).join("")}</tr></thead><tbody>
   ${rows.map(r=>`<tr><td data-l="Nave">${(()=>{const n=T.naves.find(n=>n.n===r[0]&&n.f===r[1]);return n?`<button class="go" data-tship="${esc(n.id)}" data-tver="1">${esc(r[0])}</button>`:esc(r[0])})()}</td><td data-l="Fabricante">${esc(r[1])}</td><td class="n" data-l="SCU">${fmt(r[2])}</td><td class="n" data-l="Maior caixa">${r[3]} SCU</td><td class="n" data-l="Grids">${r[4]}</td></tr>`).join("")}</tbody></table></div>
   <p class="note">Toque no cabeçalho para ordenar e no nome para ver o mapa (naves com menos de 24 SCU não têm mapa).</p></section>
  <section ${trSub!=="missoes"?"hidden":""}>${trSub==="missoes"?trdHauling():""}</section>
  <section ${trSub!=="trade"?"hidden":""}>${trSub==="trade"?trdPainel():""}</section>
  <section ${trSub!=="dicas"?"hidden":""}><div class="grid2"><div><h2>Tamanhos de caixa</h2>${simpleTable(["Caixa","Largura × altura × comprimento"],T.caixas)}<p class="note">Medidas em SCU (1 SCU = cubo de 1,25 m).</p></div>
   <div><h2>Dicas</h2><div class="panel">${fitRows(T.dicas)}</div><p class="note">Rotas e risco: veja a parte Trade. Mapa 3D de cada nave: <a href="https://sc-cargo.space" target="_blank" rel="noopener">Cargo Grid Viewer</a>.</p></div></div></section>`}

// ---------- FPS
function fps(){
  const F=D.fps,subs=[["loadouts","Loadouts"],["armas","Armas"],["armaduras","Armaduras e médico"],["dicas","Dicas"]];
  const sv=`<span class="lv" style="background:color-mix(in srgb,var(--warn) 22%,transparent);color:var(--warn)">Sugestão SC Verse Guide</span>`;
  return `<div class="hero"><div><h1>FPS</h1><p>Armas, armaduras e o kit certo para cada tipo de missão a pé.</p>
  <div class="note">Sugestões da comunidade · patch ${esc(F.patch)} · revisado em ${esc(F.revisado)} · ${esc(F.fonte)}</div></div>
  <div class="panel"><h3 style="font-size:18px;color:var(--acc)">Melhor DPS por classe</h3><ul class="kit" style="margin-top:8px">${F.armas.slice(0,6).map(x=>`<li><span>${esc(x[0])}</span><div>${esc(x[1])}</div></li>`).join("")}</ul></div></div>
  <div class="seg" role="group" aria-label="Assunto">${subs.map(s=>`<button data-fsub="${s[0]}" aria-pressed="${fpSub===s[0]}">${s[1]}</button>`).join("")}</div>
  <section ${fpSub!=="loadouts"?"hidden":""}><h2>Loadouts por missão</h2><div class="ships">${F.loadouts.map(l=>`<article class="panel ship">${sv}<h3 style="margin-top:8px">${esc(l.n)}</h3><div class="meta">Armadura: ${esc(l.t)}</div>${fitRows(l.kit)}<p class="note">${esc(l.nota)}</p></article>`).join("")}</div>
   <p class="note">Montados a partir das armas de maior DPS de cada classe no patch. Troque por o que você já tem: a classe da arma importa mais que o modelo.</p></section>
  <section ${fpSub!=="armas"?"hidden":""}><h2>Armas por classe</h2>${simpleTable(["Classe","Arma","Destaque","Quando usar"],F.armas)}
   <p class="note">Números de dano, cadência, pente e alcance: <a href="https://citizen-starter-guide.com" target="_blank" rel="noopener">calculadora do Citizen Starter Guide</a>. Lojas: <a href="https://uexcorp.space" target="_blank" rel="noopener">UEX Corp</a> e <a href="https://www.spviewer.eu" target="_blank" rel="noopener">SPViewer</a>.</p></section>
  <section ${fpSub!=="armaduras"?"hidden":""}><div class="grid2"><div><h2>Classes de armadura</h2>${simpleTable(["Classe","Vantagem","Atenção"],F.armaduras)}</div>
   <div><h2>Itens médicos</h2>${simpleTable(["Item","Uso"],F.medicos)}</div></div></section>
  <section ${fpSub!=="dicas"?"hidden":""}><h2>Dicas</h2><div class="panel">${fitRows(F.dicas)}</div></section>`}

// ---------- catálogo de todas as missões (dados do SCMDB servidos pelo app)
const NIVEIS=[[/VeryHard|_VH_|_VH$|_VHRT|_SRT/,"muito difícil"],[/_ERT/,"extremo"],[/Hard|_H_|_H$|_HRT/,"difícil"],[/Medium|_M_|_M$|_MRT/,"médio"],[/VeryEasy|_VE_|_VE$|_VLRT/,"muito fácil"],[/Easy|_E_|_E$|_LRT/,"fácil"]];
function classificar(m){const MT=D.mtipos,dn=m.dn.join(" ");
  let r=MT.regras.find(x=>(x._re||(x._re=new RegExp(x.re))).test(dn));
  if(!r&&MT.fallback[m.tipo])r=MT.regras.find(x=>x.id===MT.fallback[m.tipo]);
  const nv=(NIVEIS.find(n=>n[0].test(dn))||[])[1]||"";
  return {r,nv,grupo:MT.tipos[m.tipo]||m.tipo}}
async function carregarCatalogo(forcar){
  if(CAT||catErro==="carregando"||(catErro&&!forcar))return;catErro="carregando";
  try{const r=await fetch("catalogo/missoes.json",{cache:"no-cache"});
    if(!r.ok)throw new Error(r.status===503?"sem internet e ainda sem catálogo salvo":"o app não respondeu ("+r.status+")");
    const c=await r.json();c.missoes.forEach(m=>m._c=classificar(m));c.missoes.sort((a,b)=>a._c.grupo.localeCompare(b._c.grupo)||a.t.localeCompare(b.t));CAT=c;catErro=""}
  catch(e){catErro=location.protocol==="file:"?"abra o SC Verse Guide pelo atalho (o catálogo vem do app)":String(e.message||e)}
  if((atual==="missoes"&&msSub==="todas")||(atual==="transporte"&&trSub==="missoes"))render()}
const ytq=(q,f)=>"https://www.youtube.com/results?search_query="+encodeURIComponent(q)+"&sp="+(f||"EgIIBQ%3D%3D");
const uec=(a,b)=>!a&&!b?"sem pagamento em aUEC":a===b||!b?fmt(a)+" aUEC":fmt(a)+" a "+fmt(b)+" aUEC";
function filtrados(){const q=msF.q.trim().toLowerCase();
  return CAT.missoes.filter(m=>(!msF.tipo||m._c.grupo===msF.tipo)&&(!msF.sis||m.sis.includes(msF.sis))&&(!msF.leg||(msF.leg==="il")===m.il)&&(!msF.cx||(m._c.r&&m._c.r.complexa))
    &&(!q||(m.t+" "+m.cont.join(" ")+" "+(m._c.r?m._c.r.n:"")+" "+m._c.grupo).toLowerCase().includes(q)||(misK(q)&&misK(m.t).includes(misK(q)))))}
function itemMissao(m){const c=m._c,r=c.r||{n:"Outras",o:"Leia o contrato no mobiGlas para os detalhes.",kit:"—",dif:"varia"};
  const tag=(t,cor)=>`<span class="lv" style="background:color-mix(in srgb,${cor} 22%,transparent);color:${cor}">${esc(t)}</span>`;
  const bps=bpDaMissao(m);
  return `<details class="panel mi"><summary><b>${esc(m.t)}</b> ${tag(c.grupo,"var(--acc)")}${m.il?tag("ilegal","var(--bad)"):""}${r.complexa?tag("tem guia","var(--warn)"):""}${bps.length?tag("dá blueprint","#3d8bff"):""}<span class="mimeta">${esc(m.cont.join(" / "))} · ${uec(m.rmin,m.rmax)}</span></summary>
  <div class="mibody"><p><b>${esc(r.n)}.</b> ${esc(r.o)}</p>
  ${fitRows([["Nível",c.nv||r.dif],["Leve",r.kit],["Sistemas",m.sis.join(", ")||"—"],["Reputação mínima",m.rep||"nenhuma"],["Grupo",m.comp?"pode compartilhar"+(m.max>1?" (até "+m.max+" jogadores)":""):"só você"],["Prazo",m.tempo?m.tempo+" min":"sem prazo"]].concat(m.buy?[["Entrada",fmt(m.buy)+" aUEC"]]:[]).concat(m.uma?[["Repetir","só uma vez"]]:[]))}
  ${bps.length?`<div class="mibp"><b>Blueprints:</b> ao concluir, ganha ${bps.length>1?"1 sorteada entre "+bps.length:"esta"}: ${bps.slice(0,8).map(x=>`<span class="${bpTem(x)?"bptemtxt":""}">${esc(x.n)}${bpTem(x)?" ✓":""}</span>`).join(", ")}${bps.length>8?` e mais ${bps.length-8}`:""}. <button class="go" data-bpver="${esc(m.t.replace(/…/g," ").replace(/\s+/g," ").trim())}">ver na aba Blueprints</button></div>`:""}
  <p class="milinks">${r.guia?`<a href="${esc(r.guia.u)}" target="_blank" rel="noopener">📖 ${esc(r.guia.n)}</a>`:""}${r.video?`<a href="${ytq(r.video)}" target="_blank" rel="noopener">▶ Vídeos recentes sobre isso</a>`:""}<a href="${ytq("star citizen \""+m.t.replace(/…/g,"").trim()+"\"")}" target="_blank" rel="noopener">▶ Vídeos desta missão</a></p>
  ${m.d?`<details class="midesc"><summary>Texto do contrato no jogo (inglês)</summary><p>${esc(m.d)}</p></details>`:""}</div></details>`}
function listaMissoes(){const L=filtrados();
  return `<p class="meta">${L.length} de ${CAT.missoes.length} missões</p>${L.slice(0,msMax).map(itemMissao).join("")}${L.length>msMax?`<button class="go" data-mmais="1">Mostrar mais ${Math.min(100,L.length-msMax)}</button>`:""}`}
let msMax=100;
function catalogoHTML(){
  if(!CAT){carregarCatalogo();return catErro&&catErro!=="carregando"?`<div class="panel alert"><h3>Não consegui carregar o catálogo</h3>${esc(catErro)}. As outras partes da aba funcionam normalmente.<p><button class="go" data-catretry="1">Tentar de novo</button></p></div>`:`<p class="meta">Carregando o catálogo de missões do patch…</p>`}
  const grupos=[...new Set(CAT.missoes.map(m=>m._c.grupo))].sort(),sis=[...new Set(CAT.missoes.flatMap(m=>m.sis))].sort();
  const sel=(k,rot,ops)=>`<label class="mf"><span>${rot}</span><select data-mf="${k}"><option value="">Todos</option>${ops.map(o=>`<option value="${esc(o[0])}" ${msF[k]===o[0]?"selected":""}>${esc(o[1])}</option>`).join("")}</select></label>`;
  return `<h2>Todas as missões</h2><p class="meta">Cada contrato do patch ${esc(CAT.versao)} com o que esperar dele. Toque numa missão para abrir. As marcadas "tem guia" são as mais complexas e trazem guia ou vídeo. Fonte: ${esc(CAT.fonte)}, atualizado sozinho a cada patch.</p>
  <div class="mfiltros"><label class="mf grow"><span>Buscar</span><input type="search" data-mf="q" value="${esc(msF.q)}" placeholder="nome, facção ou tipo"></label>
  ${sel("tipo","Tipo",grupos.map(g=>[g,g]))}${sel("sis","Sistema",sis.map(x=>[x,x]))}${sel("leg","Legalidade",[["le","legal"],["il","ilegal"]])}
  <label class="mf chk"><input type="checkbox" data-mf="cx" ${msF.cx?"checked":""}> só as complexas</label></div>
  <div id="mlist">${listaMissoes()}</div>`}

// ---------- Missões
function missoes(){
  const M2=D.missoes,subs=[["todas","Todas as missões"],["agora","O que há de novo"],["carreiras","Carreiras e facções"],["fontes","Guias e fontes"],["videos","Vídeos recentes"]];
  const yt=q=>"https://www.youtube.com/results?search_query="+encodeURIComponent(q)+"&sp=EgIIBA%3D%3D";
  const cor=t=>t==="Oficial"?"var(--hud)":t==="Guia"?"var(--warn)":"var(--good)";
  return `<div class="hero"><div><h1>Missões</h1><p>O que vale fazer agora: novidades do patch, facções, guias e vídeos só do patch atual.</p>
  <div class="note">Patch ${esc(M2.patch)} (${esc(M2.build)}) · revisado em ${esc(M2.revisado)} · ${esc(M2.fonte)}</div></div>
  <div class="panel"><h3 style="font-size:18px;color:var(--acc)">Evento ativo</h3><p style="margin:6px 0 0"><b>${esc(M2.evento.n)}</b></p><p class="meta">${esc(M2.evento.p)}</p></div></div>
  <div class="seg" role="group" aria-label="Assunto">${subs.map(s=>`<button data-msub="${s[0]}" aria-pressed="${msSub===s[0]}">${s[1]}</button>`).join("")}</div>
  <section ${msSub!=="todas"?"hidden":""}>${catalogoHTML()}</section>
  <section ${msSub!=="agora"?"hidden":""}><h2>Missões novas por patch</h2><div class="panel"><div class="status">${M2.novas.n.map(x=>`<div><small>Patch ${esc(x[0])}</small><b>${x[1]}</b><small>missões novas</small></div>`).join("")}</div></div>
   <h2 style="margin-top:24px">Destaque do ${esc(M2.patch)}</h2><div class="panel"><p class="meta">${esc(M2.novas.destaque)}</p><ul>${M2.novas.l.map(x=>`<li>${esc(x)}</li>`).join("")}</ul></div>
   <p class="note">Recompensa e requisitos de cada uma no <a href="https://scmdb.net" target="_blank" rel="noopener">SCMDB</a>. Fits para essas missões: aba <a href="#naves">Naves</a>.</p></section>
  <section ${msSub!=="carreiras"?"hidden":""}><h2>Carreiras e facções</h2>${simpleTable(["Carreira","Quem contrata","Dica"],M2.carreiras)}
   <h2 style="margin-top:24px">Dicas</h2><div class="panel">${fitRows(M2.dicas)}</div></section>
  <section ${msSub!=="fontes"?"hidden":""}><h2>Guias e fontes</h2><div class="ships">${M2.fontes.map(f=>`<article class="panel ship"><span class="lv" style="background:color-mix(in srgb,${cor(f.tipo)} 22%,transparent);color:${cor(f.tipo)}">${esc(f.tipo)}</span><h3 style="margin-top:8px"><a href="${esc(f.u)}" target="_blank" rel="noopener">${esc(f.n)}</a></h3><p class="meta">${esc(f.d)}</p></article>`).join("")}</div></section>
  <section ${msSub!=="videos"?"hidden":""}><h2>Vídeos recentes</h2><p class="meta">Cada link abre o YouTube filtrado para vídeos publicados este mês, para não cair em conteúdo de patch antigo.</p>
   <div class="ships">${M2.videos.map(v=>`<article class="panel ship"><h3><a href="${yt(v[1])}" target="_blank" rel="noopener">▶ ${esc(v[0])}</a></h3><p class="meta">Busca: ${esc(v[1])}</p></article>`).join("")}</div></section>`}

// ---------- Blueprints (crafting): catálogo do patch + quais o jogador já tem (lidas do Game.log pelo app no PC)
let BP=null,bpErro="",BPME=null,bpSub="lista",bpMax=60,bpF={q:"",cat:"",mat:"",st:"",sis:""};
const bpK=s=>String(s??"").toLowerCase().replace(/[“”]/g,'"').replace(/’/g,"'").replace(/\s+/g," ").replace(/^[\s.:]+|[\s.:]+$/g,"");
const misK=s=>String(s??"").replace(/\[[A-Za-z_ ]+\]/g," ").replace(/…/g," ").toLowerCase().replace(/[^a-z0-9]+/g," ").trim();
const misT=s=>String(s??"").replace(/\[[A-Za-z_ ]+\]/g,"…");
const BP_MAT={Aluminum:"Alumínio",Copper:"Cobre",Gold:"Ouro",Iron:"Ferro",Quartz:"Quartzo",Silicon:"Silício",Tin:"Estanho",Titanium:"Titânio",Tungsten:"Tungstênio",Corundum:"Corindo",Beryl:"Berilo","Pressurized Ice":"Gelo pressurizado","Yormandi Eye":"Olho de Yormandi","Saldynium (Ore)":"Saldynium (minério)"};
const BP_MIN={Aluminum:"Aluminium","Pressurized Ice":"Ice"}; // nome na aba Mineração
const BP_MOD={"Integrity":"integridade","Impact Force":"força de impacto","Power Pips":"pips de energia","Min Temp":"temp. mínima","Max Temp":"temp. máxima","Damage Mitigation":"proteção","Coolant Rating":"resfriamento","Max. Shield Strength":"força do escudo","Recoil Smoothness":"suavidade do recuo","Recoil Handling":"controle do recuo","Recoil Kick":"coice","Fire Rate":"cadência","Min. Assist Distance":"assistência mín.","Max. Assist Distance":"assistência máx.","Quantum Speed":"velocidade quântica","Quantum Fuel Burn":"consumo quântico","Radius":"raio","Speed":"velocidade","Efficiency":"eficiência","Radiation Dissipation":"dissipação de radiação"};
const BP_GRP={weapons:"Armas",ammo:"Munição",armour:"Armaduras e trajes",cooler:"Resfriadores",powerplant:"Geradores",shield:"Escudos",quantumdrive:"Motores quânticos",radar:"Radares",mininglaser:"Lasers de mineração",miningmodule:"Módulos de mineração",orepod:"Pods de minério",salvage:"Salvage",refuelling:"Reabastecimento"};
const BP_SUB={pistol:"pistola",rifle:"fuzil",smg:"submetralhadora",shotgun:"escopeta",sniper:"precisão",lmg:"metralhadora",ballistic:"balística",electron:"elétrica",laser:"laser",plasma:"plasma",distortion:"distorção",neutron:"nêutron",tachyon:"táquion",combat:"combate",engineer:"engenheiro",hunter:"caçador",stealth:"furtiva",flightsuit:"traje de voo",explorer:"explorador",environment:"ambiente",miner:"minerador",cosmonaut:"cosmonauta",salvager:"salvage",undersuit:"undersuit",radiation:"radiação",active:"ativo",passive:"passivo",nozzle:"bico",small:"pequeno",medium:"médio",large:"grande"};
function bpCat(k){const p=k.split("/");if(p[0]==="missionitems")return["Itens de missão",""];
  const g=(p[0]==="vehiclegear"?"Nave · ":"FPS · ")+(BP_GRP[p[1]]||p[1]||"outros");
  const s=p[2]?(/^size(\d)$/.test(p[2])?"tamanho "+p[2].slice(4):(BP_SUB[p[2]]||p[2])):"";return[g,s]}
const bpMat=n=>BP_MAT[n]||n;
const bpQtd=(q,t)=>t==="i"?"× "+fmt(q):(q<1?q.toLocaleString("pt-BR",{maximumFractionDigits:3}):fmt(q))+" SCU";
async function bpCarregar(){if(BP||bpErro==="carregando")return;bpErro="carregando";
  for(const u of location.protocol==="file:"?["dados/blueprints.json"]:["catalogo/blueprints.json","dados/blueprints.json"]){
    try{const r=await fetch(u,{cache:"no-cache"});if(!r.ok)continue;const j=await r.json();if(!j||!Array.isArray(j.bps))continue;
      j.idx={};j.porMis={};j.bps.forEach((b,i)=>{j.idx[bpK(b.n)]=b;b._c=bpCat(b.k);b._mat=[...new Set(b.r.flatMap(s=>s[1].map(o=>o[2])))];
        b.m.sort((a,c)=>c[1]-a[1]);b.m.forEach(([mi])=>{const k=misK(j.missoes[mi][0]);(j.porMis[k]=j.porMis[k]||[]).push(b)})});
      j.bps.sort((a,c)=>(a._c[0]==='Itens de missão')-(c._c[0]==='Itens de missão')||a._c[0].localeCompare(c._c[0])||a.n.localeCompare(c.n));
      BP=j;bpErro="";break}catch(e){}}
  if(!BP)bpErro="não encontrei os dados das blueprints";
  if(atual==="blueprints"||atual==="missoes")render()}
const bpServidor=()=>LIVE.servidor===true&&LIVE.token_ok&&!!T;
const bpManLocal=()=>{try{return JSON.parse(ls("vg-bp-man")||"{}")}catch(e){return{}}};
async function bpMeu(){if(!bpServidor())return;try{const r=await fetch("api/blueprints?t="+encodeURIComponent(T),{cache:"no-store"});if(r.ok){const j=await r.json();const mud=JSON.stringify(j)!==JSON.stringify(BPME);BPME=j;if(mud&&atual==="blueprints")bpAtualizar()}}catch(e){}}
async function bpMarcar(nome,tem){
  if(bpServidor()){try{const r=await fetch("api/blueprints?t="+encodeURIComponent(T),{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({nome,tem})});if(r.ok)BPME=await r.json()}catch(e){}}
  else{const m=bpManLocal();if(tem===null)delete m[bpK(nome)];else m[bpK(nome)]={n:nome,tem};ls("vg-bp-man",JSON.stringify(m))}
  bpAtualizar()}
// de onde vem: "log" (lida do jogo), "ini" (todo jogador tem), "mao" (marcada à mão) ou "" (não tem)
function bpTem(b){const k=bpK(b.n);
  const man=bpServidor()&&BPME?Object.fromEntries((BPME.manual||[]).map(x=>[bpK(x.n),x])):bpManLocal();
  if(man[k])return man[k].tem?"mao":"";
  if(BPME&&(BPME.log||[]).some(x=>bpK(x.n)===k))return"log";
  return b.ini?"ini":""}
// conta no total: as que dá para conseguir (missão, evento, inicial) + as sem origem que o jogador já tem
const bpConta=b=>!b.x||!!bpTem(b);
function bpFiltrar(){const q=bpF.q.trim().toLowerCase();
  return BP.bps.filter(b=>{if(b.x&&!q&&!bpTem(b))return false;if(bpF.cat&&b._c[0]!==bpF.cat)return false;if(bpF.mat&&!b._mat.includes(bpF.mat))return false;
    if(bpF.sis&&!b.m.some(([i])=>BP.missoes[i][3].includes(bpF.sis)))return false;
    const t=bpTem(b);if(bpF.st==="tem"&&!t)return false;if(bpF.st==="falta"&&t)return false;
    if(q){const txt=(b.n+" "+b.f+" "+b._c.join(" ")+" "+b._mat.map(m=>m+" "+bpMat(m)).join(" ")+" "+b.m.map(([i])=>BP.missoes[i][0]+" "+BP.missoes[i][2].join(" ")).join(" ")+" "+(b.o||[]).join(" ")).toLowerCase();if(!txt.includes(q)&&!(misK(q)&&b.m.some(([i])=>misK(BP.missoes[i][0]).includes(misK(q)))))return false}
    return true})}
function bpOrigem(t){return t==="log"?"lida do jogo":t==="ini"?"todo jogador começa com ela":t==="mao"?"marcada por você":""}
function bpCard(b){const t=bpTem(b),qtdM=b.m.length;
  const mats=b.r.map(s=>s[1].map(o=>`${esc(bpMat(o[2]))} ${bpQtd(o[0],o[3])}`).join(" ou ")).join(" · ");
  const linhaMat=s=>s[1].map(o=>{const min=BP_MIN[o[2]]||o[2],mina=o[3]==="r"&&typeof groupOf==="function"&&D.mineracao&&groupOf(min);
    return `<tr><td data-l="Parte">${esc(s[0])}</td><td data-l="Material"><b>${esc(bpMat(o[2]))}</b>${bpMat(o[2])!==o[2]?` <small class="bpen">${esc(o[2])}</small>`:""}${o[3]==="i"?` <small class="bpen">item coletado</small>`:""}${mina?` <button class="go bpmina" data-bpore="${esc(min)}">onde minerar</button>`:""}</td><td class="n" data-l="Quantidade">${bpQtd(o[0],o[3])}</td><td data-l="Qualidade mín.">${o[1]>1?"≥ "+fmt(o[1]):"qualquer"}</td><td data-l="A qualidade melhora">${s[2].length?esc(s[2].map(x=>BP_MOD[x]||x).join(", ")):"—"}</td></tr>`}).join("");
  const mis=b.m.map(([i,p])=>{const m=BP.missoes[i];return `<li><div><b>${esc(misT(m[0]))}</b><small>${esc(m[2].join(" / "))} · ${esc(m[3].join(", ")||"—")}${m[5]?" · reputação: "+esc(m[5]):""}${m[4]?" · "+fmt(m[4])+" aUEC":""}</small></div><span class="bpch" title="Chance desta blueprint quando a missão sorteia o prêmio">${p>=100?"garantida":"~"+p+"%"}</span><button class="go" data-bpmis="${esc(misT(m[0]))}">ver missão</button></li>`}).join("");
  return `<details class="panel mi bpc${t?" tem":""}" data-bpn="${esc(b.n)}"><summary><button class="bpico" data-bpchk="1" role="checkbox" aria-checked="${!!t}" title="${t?"Tenho (toque para desmarcar)":"Toque para marcar que já tenho"}" aria-label="${t?"Desmarcar":"Marcar"} ${esc(b.n)} como já tenho">${t?"✓":""}</button><b>${esc(b.n)}</b>
   <span class="lv bpcat">${esc(b._c[0])}${b._c[1]?" · "+esc(b._c[1]):""}</span>${t?`<span class="lv bptem">${t==="ini"?"inicial":"você tem"}</span>`:""}
${b.x?`<span class="lv bpsem" title="Nenhuma missão ou evento do patch dá esta blueprint">sem como ganhar no patch</span>`:b.o&&!qtdM?`<span class="lv bpev">evento / especial</span>`:""}
   <span class="mimeta">${b.f&&b.f!=="Unknown"?esc(b.f)+" · ":""}${mats}${qtdM?` · ${qtdM} ${qtdM>1?"missões":"missão"}`:""}</span></summary>
   <div class="mibody">
   <div class="scroll"><table class="stack bptab"><thead><tr><th>Parte</th><th>Material</th><th>Quantidade</th><th>Qualidade mín.</th><th>A qualidade melhora</th></tr></thead><tbody>${b.r.map(linhaMat).join("")}</tbody></table></div>
   <p class="meta">Tempo de fabricação: ${b.s>=60?Math.floor(b.s/60)+" min"+(b.s%60?" "+b.s%60+" s":""):b.s+" s"}. Material de qualidade maior deixa o item final melhor nos atributos da última coluna.</p>
   ${b.o?`<h4>Outras origens</h4><ul class="bpmis">${b.o.map(o=>`<li><div><b>${esc(o)}</b></div></li>`).join("")}</ul><p class="note">Não sai de missão comum do mobiGlas: vem de evento ou recompensa especial, que só aparece quando o evento está ativo.</p>`:""}
   ${b.x?`<h4>Sem como ganhar no patch</h4><p class="note">O jogo tem a receita, mas nenhuma missão ou evento do patch ${esc(String(BP.versao).split("-")[0])} dá esta blueprint. Se você já tem (de um evento antigo, por exemplo), toque no quadradinho ao lado do nome.</p>`:""}
   ${b.ini||qtdM?`<h4>${b.ini?"Todo jogador já começa com esta blueprint":"Missões que dão esta blueprint"}</h4>`:""}${qtdM?`<ul class="bpmis">${mis}</ul><p class="note">A missão sorteia uma blueprint de uma lista; "garantida" quer dizer que esta é a única da lista. Para conseguir uma específica, repita a missão.</p>`:""}
   <p class="bpacoes">${bpBotoes(b,t)}</p>
   </div></details>`}
function bpBotoes(b,t){
  return t?`<span class="bporig">✓ ${esc(bpOrigem(t))}</span><small class="bpdica">Toque no quadradinho ao lado do nome para desmarcar.</small>`:`<small class="bpdica">Já tem esta? Toque no quadradinho ao lado do nome.</small>`}
// quadradinho: marca "já tenho" ou desmarca; o automático (Game.log / inicial) vale quando não há marcação à mão
function bpAlternar(nome){const b=BP&&BP.idx[bpK(nome)];if(!b)return;
  const t=bpTem(b),auto=(BPME&&(BPME.log||[]).some(x=>bpK(x.n)===bpK(b.n)))||!!b.ini;
  bpMarcar(b.n,t?(auto?false:null):(auto?null:true))}
function bpTemManualNao(b){const k=bpK(b.n);const man=bpServidor()&&BPME?Object.fromEntries((BPME.manual||[]).map(x=>[bpK(x.n),x])):bpManLocal();return man[k]&&!man[k].tem}
function bpLista(){const L=bpFiltrar(),tot=BP.bps.filter(bpConta).length,sem=BP.bps.length-tot;
  return `<p class="meta">${L.length} de ${tot} blueprints${sem&&!bpF.q.trim()?` · mais ${fmt(sem)} receitas sem como ganhar no patch aparecem quando você busca pelo nome`:""}</p>${L.slice(0,bpMax).map(bpCard).join("")}${L.length>bpMax?`<button class="go" data-bpmais="1">Mostrar mais ${Math.min(60,L.length-bpMax)}</button>`:""}`}
function bpStatus(){const n=BP.bps.filter(bpTem).length,tot=BP.bps.filter(bpConta).length;
  let leitura;
  const fora=bpServidor()&&BPME?(BPME.log||[]).filter(x=>!BP.idx[bpK(x.n)]).map(x=>x.n):[];
  if(bpServidor()&&BPME){const v=BPME.varredura||{};leitura=`<b class="ok">● Lendo do jogo.</b> ${fmt((BPME.log||[]).length)} blueprint${(BPME.log||[]).length===1?"":"s"} encontrada${(BPME.log||[]).length===1?"":"s"} no Game.log${BPME.logs_lidos?` e em ${fmt(BPME.logs_lidos)} logs antigos`:""}.${v.rodando?" Lendo os logs antigos agora…":""}${v.erro?` <span class="err">Erro: ${esc(v.erro)}</span>`:""}`}
  else if(LIVE.servidor===true)leitura=`Abra pelo link com a senha local (<code>?t=...</code>) para ver as que o jogo registrou.`;
  else leitura=`Para ler as suas blueprints do jogo, abra o SC Verse Guide no PC. Por enquanto as marcações ficam só neste aparelho.`;
  return `<div class="panel bpstat"><div class="status"><div><small>Disponíveis no ${esc(String(BP.versao).split("-")[0])}</small><b>${fmt(tot)}</b><small>dá para conseguir</small></div><div class="bpstem"><small>Você tem</small><b>${fmt(n)}</b><small>${tot?Math.round(n*100/tot):0}%</small></div><div><small>Faltam</small><b>${fmt(tot-n)}</b><small>para completar</small></div></div>
   <div class="bpbar"><i style="width:${tot?n*100/tot:0}%"></i></div><p class="meta" style="margin:10px 0 0">${leitura}</p>${fora.length?`<p class="meta" style="margin:6px 0 0">O jogo também registrou ${fora.length>1?"estas, que não estão":"esta, que não está"} na lista do patch: <b>${esc(fora.join(", "))}</b>.</p>`:""}</div>`}
function bpMateriais(){const c={};BP.bps.forEach(b=>{if(!bpConta(b))return;const t=bpTem(b);b.r.forEach(s=>s[1].forEach(o=>{const x=c[o[2]]=c[o[2]]||{n:o[2],t:o[3],bps:new Set(),falta:new Set(),qmax:0};x.bps.add(b.n);if(!t)x.falta.add(b.n);x.qmax=Math.max(x.qmax,o[1])}))});
  const L=Object.values(c).sort((a,b)=>b.bps.size-a.bps.size);
  return `<h2>Materiais</h2><p class="meta">Quantas blueprints usam cada material. Toque em "filtrar" para ver só as que usam ele.</p>
  <div class="scroll"><table class="stack"><thead><tr><th>Material</th><th>Tipo</th><th>Blueprints</th><th>Das que faltam</th><th>Maior qualidade pedida</th><th></th></tr></thead><tbody>
  ${L.map(x=>{const min=BP_MIN[x.n]||x.n,mina=x.t==="r"&&D.mineracao&&groupOf(min);return `<tr><td data-l="Material"><b>${esc(bpMat(x.n))}</b>${bpMat(x.n)!==x.n?` <small class="bpen">${esc(x.n)}</small>`:""}</td><td data-l="Tipo">${x.t==="i"?"item coletado":"minério refinado"}</td><td class="n" data-l="Blueprints">${x.bps.size}</td><td class="n" data-l="Das que faltam">${x.falta.size}</td><td class="n" data-l="Qualidade">${x.qmax>1?"≥ "+fmt(x.qmax):"qualquer"}</td><td>${mina?`<button class="go" data-bpore="${esc(min)}">onde minerar</button> `:""}<button class="go" data-bpfmat="${esc(x.n)}">filtrar</button></td></tr>`}).join("")}</tbody></table></div>`}
function bpComo(){return `<h2>Como o app sabe quais você tem</h2><div class="panel"><ul>
  <li>O jogo não guarda a lista de blueprints num arquivo do seu PC. Mas cada vez que você ganha uma, ele escreve no <b>Game.log</b> o aviso <code>Received Blueprint: nome</code>. É o mesmo aviso que aparece no canto da tela.</li>
  <li>Com o SC Verse Guide aberto no PC, o app lê esse aviso na hora e também passa <b>uma vez</b> pelos logs antigos da pasta <code>logbackups</code> do jogo. Tudo fica salvo no seu PC (<code>%LOCALAPPDATA%\\PonteSC\\blueprints-meus.json</code>).</li>
  <li>Blueprints ganhas antes dos logs antigos serem apagados (o jogo e o launcher limpam essa pasta às vezes) não aparecem. Para essas, abra a blueprint e toque em <b>marcar que tenho</b>.</li>
  <li>As 8 blueprints iniciais (fuzil P4-AR, pistola S-38, os carregadores e o traje Field Recon) todo jogador já tem.</li>
  <li>Nada disso lê a memória do jogo nem mexe no anti-cheat: é só leitura do arquivo de texto que o próprio jogo grava.</li></ul></div>
  <h2 style="margin-top:22px">Como fabricar</h2><div class="panel"><ul>
  <li>Cada blueprint lista as <b>partes</b> e o material de cada uma. Minério vem refinado (SCU); gemas e partes de criatura são itens coletados.</li>
  <li>A <b>qualidade mínima</b> é obrigatória. Acima dela, quanto melhor o material, melhor o item nos atributos da coluna "A qualidade melhora".</li>
  <li>A lista mostra as blueprints que dá para conseguir no patch atual: por missão, por evento (como o XenoThreat) ou recompensa especial, e as iniciais. O jogo tem ${fmt(BP.total_jogo||0)} receitas no total; as que não têm como ganhar no patch só aparecem quando você busca pelo nome, ou se você já tiver.</li></ul>
  <p class="note">Fonte: ${esc(BP.fonte)}, versão ${esc(BP.versao)}. O app no PC baixa a versão nova sozinho quando o patch muda.</p></div>`}
function blueprints(){
  if(!BP){bpCarregar();return `<div class="bpwrap"><div class="hero"><div><h1>Blueprints</h1></div></div>${bpErro&&bpErro!=="carregando"?`<div class="panel alert">Não consegui carregar: ${esc(bpErro)}.</div>`:`<p class="meta">Carregando as blueprints do patch…</p>`}</div>`}
  const subs=[["lista","Todas as blueprints"],["materiais","Por material"],["como","Como funciona"]];
  const vis=BP.bps.filter(bpConta),cats=[...new Set(vis.map(b=>b._c[0]))].sort(),mats=[...new Set(vis.flatMap(b=>b._mat))].sort((a,b)=>bpMat(a).localeCompare(bpMat(b))),sis=[...new Set(BP.missoes.flatMap(m=>m[3]))].sort();
  const sel=(k,rot,ops,todos)=>`<label class="mf"><span>${rot}</span><select data-bpf="${k}"><option value="">${todos||"Todos"}</option>${ops.map(o=>`<option value="${esc(o[0])}" ${bpF[k]===o[0]?"selected":""}>${esc(o[1])}</option>`).join("")}</select></label>`;
  return `<div class="bpwrap"><div class="hero"><div><h1>Blueprints</h1><p>Todas as blueprints que dá para conseguir no patch, com os materiais de cada uma e as missões ou eventos que dão. As que você já tem ficam em verde.</p>
  <div class="note">Patch ${esc(String(BP.versao).split("-")[0])} · ${esc(BP.fonte)} · atualizado em ${esc(BP.gerado)}</div></div>${bpStatus()}</div>
  <div class="seg" role="group" aria-label="Assunto">${subs.map(s=>`<button data-bpsub="${s[0]}" aria-pressed="${bpSub===s[0]}">${s[1]}</button>`).join("")}</div>
  <section ${bpSub!=="lista"?"hidden":""}><div class="mfiltros"><label class="mf grow"><span>Buscar</span><input type="search" data-bpf="q" value="${esc(bpF.q)}" placeholder="nome, material, missão ou facção"></label>
   ${sel("st","Situação",[["tem","só as que tenho"],["falta","só as que faltam"]],"Todas")}${sel("cat","Categoria",cats.map(c=>[c,c]),"Todas")}${sel("mat","Material",mats.map(m=>[m,bpMat(m)]))}${sel("sis","Sistema da missão",sis.map(s=>[s,s]))}</div>
   <div id="bplist">${bpLista()}</div></section>
  <section ${bpSub!=="materiais"?"hidden":""}>${bpSub==="materiais"?bpMateriais():""}</section>
  <section ${bpSub!=="como"?"hidden":""}>${bpComo()}</section></div>`}
// atualiza só o que muda, sem fechar as blueprints abertas
function bpAtualizar(){if(atual!=="blueprints"||!BP)return;
  if(bpSub!=="lista"){render();return}
  const abertas=[...document.querySelectorAll("#bplist details[open]")].map(d=>d.dataset.bpn);
  const st=document.querySelector(".bpwrap .bpstat");if(st)st.outerHTML=bpStatus();
  const l=document.getElementById("bplist");if(l){l.innerHTML=bpLista();l.querySelectorAll("details").forEach(d=>{if(abertas.includes(d.dataset.bpn))d.open=true})}}
// aba Missões: quais blueprints cada missão dá
function bpDaMissao(m){if(!BP)return[];return BP.porMis[misK(m.t)]||[]}

// ---------- aviso de atualização (o app no PC confere o GitHub Releases; sem ele não aparece)
function updHTML(){const u=UPD;if(!u||!u.disponivel||ls("vg-upd-ok")===u.versao)return"";
  return `<div class="upd" role="status"><span class="upd-i" aria-hidden="true">⬆</span><p><b>Atualização disponível: versão ${esc(u.versao)}</b><small>Você está na ${esc(u.instalada)}. O instalador roda por cima e mantém suas configurações. · <a href="${esc(u.pagina)}" target="_blank" rel="noopener">O que mudou</a></small></p>
  <a class="upd-b" href="${esc(u.baixar)}" target="_blank" rel="noopener">Baixar</a><button class="upd-x" id="updok" title="Esconder até a próxima versão" aria-label="Esconder aviso">✕</button></div>`}
// versão instalada no topo; um toque confere o GitHub na hora
function updChip(txt){const b=document.getElementById("verapp");if(!b||!UPD||!UPD.instalada)return;b.hidden=false;
  b.classList.toggle("nova",!!UPD.disponivel);b.textContent=txt||("v"+UPD.instalada+(UPD.disponivel?" · nova "+UPD.versao:""))}
function updCarregar(forcar){if(location.protocol==="file:")return Promise.resolve();
  return fetch("catalogo/atualizacao.json"+(forcar?"?forcar=1":""),{cache:"no-cache"}).then(r=>r.ok?r.json():null).then(j=>{if(!j)return;const antes=JSON.stringify(UPD);UPD=j;updChip();if(atual==="inicio"&&antes!==JSON.stringify(UPD))render()}).catch(()=>{})}

// ---------- início (notícias)
function home(){
  const N=D.noticias,CATC=N.cores;
  const cats=["Tudo",...Object.keys(CATC).filter(c=>N.noticias.some(n=>n.cat===c))];
  const list=N.noticias.filter(n=>newsCat==="Tudo"||n.cat===newsCat).sort((a,b)=>String(b.date).localeCompare(String(a.date)));
  const d=s=>{const[y,m,dd]=String(s).split("-");return dd&&m?`${dd}/${m}`:esc(s)};
  return updHTML()+`<div class="hero"><div><h1>O que está acontecendo no verso</h1><p>Resumo das notícias, patches e discussões da comunidade, sem enrolação.</p><div class="note">Atualizado em ${esc(N.atualizado)} · fontes oficiais e comunidade</div></div>
  <div class="panel"><h3 style="font-size:18px;color:var(--hud)">Status do jogo</h3><div class="status">${N.status.map(x=>`<div><small>${esc(x[0])}</small><b>${esc(x[1])}</b><small>${esc(x[2])}</small></div>`).join("")}</div></div></div>
  <div class="panel ref"><div><h3>Novo no Star Citizen?</h3><p>Crie a conta com o código de indicação e ganhe <b>50.000 UEC</b> de bônus ao comprar um pacote do jogo. Se esquecer, dá para adicionar o código até 24 h depois de criar a conta.</p></div>
  <div class="refbox"><code id="refc">${REF}</code><button class="go" id="copyref">Copiar</button><a class="cta" href="https://robertsspaceindustries.com/enlist?referral=${REF}" target="_blank" rel="noopener">Criar conta com o código</a></div></div>
  <div class="seg" role="group" aria-label="Categoria">${cats.map(c=>`<button data-cat="${esc(c)}" aria-pressed="${c===newsCat}">${esc(c)}</button>`).join("")}</div>
  <div class="news">${list.length?list.map(n=>`<article class="panel item"><time>${d(n.date)}</time><div><span class="cat" style="background:color-mix(in srgb,${CATC[n.cat]||"#888"} 22%,transparent);color:${CATC[n.cat]||"#ccc"}">${esc(n.cat)}</span><h3>${esc(n.title)}</h3><p>${esc(n.summary)}</p><a href="${esc(n.url)}" target="_blank" rel="noopener">${esc(n.source)}</a></div></article>`).join(""):`<p class="note">Sem notícias nesta categoria.</p>`}</div>`}

// ---------- tela pedida por comando de voz ("abrir naves"): vem em /api/estado, uma vez por pedido
let vozN=null, vozAba="";
function vozTela(v){
  if(!v||v.n===vozN)return;
  vozN=v.n;if(v.ha>6)return; // pedido antigo (página aberta depois)
  const[id,aba]=v.tela.split(":");
  if(id==="aovivo"){if(atual==="aovivo")return;vozAba=aba||""} // já no Ao vivo: o próprio painel troca de aba
  if(id!==atual)location.hash=id}

// ---------- configurações: tudo que se liga e desliga, num lugar só (valores em /api/config; tema e som do refino ficam no aparelho)
let CFG=null;
const cfgVal=k=>k==="sons"?!CFG.mudo:k==="refino"?ls("vg-ref-som")!=="0":k.split(".").reduce((o,p)=>o[p],CFG);
const cfgL=(k,n,d)=>`<label class="cfgl${k==="sons"?" todos":""}"><span><b>${n}</b>${d?`<small>${d}</small>`:""}</span><input type="checkbox" role="switch" data-cfg="${k}"></label>`;
const CFG_SONS=["vida.som","vida.voz","quantum.som","quantum.voz","voz.som","scanner.falar","refino"];
function configuracoes(){
  const ap=`<section class="panel"><h3>Aparência</h3><p>Vale só para este aparelho.</p>${window.VG?VG.aparencia():""}</section>`;
  const topo=`<h1 style="font-size:clamp(32px,4.5vw,50px)">Configurações</h1>`;
  if(!CFG)return topo+`<div class="cfggr">${ap}<section class="panel"><h3>Sons e avisos</h3><p>${LIVE.servidor===false||!T?"Abra o app pelo PC, ou pelo link do celular, para mudar os sons e os avisos.":"Carregando…"}</p></section></div>`;
  return topo+`<div class="cfggr">
  <section class="panel"><h3>Sons</h3>${cfgL("sons","Todos os sons","Desligado, nada toca no PC nem nos celulares e tablets. Os textos continuam.")}
   <div class="cfgas">Voz dos avisos</div>
   <label class="cfgl"><span><b>Quem fala</b></span><select data-cfgfala>${CFG.falas.map(f=>`<option value="${esc(f.id)}">${esc(f.nome)}</option>`).join("")}</select></label>
   <p>Vozes geradas por computador. Ao trocar, uma amostra toca no PC.</p>
   <div class="refbox" style="margin-top:4px"><button class="go" data-cfgouvir>Ouvir no PC</button></div>
   <div class="cfgas">Vida caindo</div>${cfgL("vida.som","Bipe")}${cfgL("vida.voz","Voz")}
   <div class="cfgas">Hora de sair do quantum</div>${cfgL("quantum.som","Bipes")}${cfgL("quantum.voz","Voz")}
   <div class="cfgas">Minério identificado</div>${cfgL("scanner.falar","Voz","Com o Scanner ligado, fala só o nome. Fala toda vez que identifica um minério; com a mira parada no mesmo, fala uma vez só.")}
   <div class="cfgas">Comandos de voz</div>${cfgL("voz.som","Bipe na resposta")}
   <div class="cfgas">Refino pronto</div>${cfgL("refino","Som e vibração","Vale só para este aparelho.")}
   <p id="cfgvoz" hidden>O Windows deste PC não tem voz em português, então só os bipes tocam. Escolha outra voz acima, em "Quem fala".</p></section>
  <section class="panel"><h3>Texto na tela do jogo</h3><p>Aparece por cima do jogo no PC. Precisa do jogo em "Janela sem bordas".</p>
   ${cfgL("vida.tela","Vida caindo")}${cfgL("quantum.tela","Hora de sair do quantum")}${cfgL("voz.sobrepor","Resposta dos comandos de voz")}${cfgL("scanner.sobrepor","Nome do minério, ao lado da mira")}
   <label class="cfgl"><span><b>Tempo do nome do minério na tela</b><small>Conta depois que o número some. Enquanto ele aparece, o nome fica.</small></span><select data-cfgseg>${[2,3,5,8,10,15].map(n=>`<option value="${n}">${n} s</option>`).join("")}</select></label>
   <div class="refbox" style="margin-top:12px"><button class="go" data-cfgteste="vida">Testar vida caindo</button><button class="go" data-cfgteste="scanner">Testar nome do minério</button></div></section>
  <section class="panel"><h3>Leitura do Scanner</h3><p>O que o Scanner lê quando está ligado. Para ligar o Scanner, a voz ou o aviso do quantum, use a tela de cada um no Ao vivo.</p>
   ${cfgL("scanner.minerio","Número da mineração")}${cfgL("scanner.nomes","Nomes de jogadores")}${cfgL("scanner.so_jogo","Só com o jogo na frente")}${cfgL("scanner.leve","Modo leve","Pesa menos no PC: faz uma leitura por vez.")}</section>
  ${ap}</div>`}
function cfgPintar(){if(!CFG)return;
  document.querySelectorAll("[data-cfg]").forEach(x=>{x.checked=!!cfgVal(x.dataset.cfg);x.disabled=CFG.mudo&&CFG_SONS.includes(x.dataset.cfg)});
  const s=document.querySelector("[data-cfgseg]");if(s&&s!==document.activeElement)s.value=CFG.scanner.sobrepor_s;
  const f=document.querySelector("[data-cfgfala]");if(f){if(f!==document.activeElement)f.value=CFG.fala;f.disabled=CFG.mudo;document.querySelector("[data-cfgouvir]").disabled=CFG.mudo}
  const v=document.getElementById("cfgvoz");if(v)v.hidden=CFG.quantum.tem_voz!==false}
async function cfgPedir(c){
  const r=await fetch("api/config",{method:c?"POST":"GET",cache:"no-store",headers:{"X-Token":T,"Content-Type":"application/json"},body:c&&JSON.stringify(c)});
  if(!r.ok)throw 0;return r.json()}
let cfgN=0; // uma leitura antiga não pode desfazer o toque que veio depois dela
async function cfgLer(){cfgPintar();const n=cfgN;
  try{const j=await cfgPedir();if(n!==cfgN)return;const novo=!CFG;CFG=j;if(atual==="configuracoes"){if(novo)render();else cfgPintar()}}catch(e){}}
async function cfgMudar(c){const n=++cfgN;
  try{const j=await cfgPedir(c);if(n===cfgN)CFG=j}catch(e){}
  cfgPintar()} // sem resposta do app: a chave volta para onde estava
document.addEventListener("change",e=>{const x=e.target;
  if(x.matches("[data-cfgseg]")){x.blur();cfgMudar({scanner:{sobrepor_s:+x.value}});return}
  if(x.matches("[data-cfgfala]")){x.blur();cfgMudar({fala:x.value});return}
  const k=x.dataset.cfg;if(!k)return;
  if(k==="refino"){ls("vg-ref-som",x.checked?"1":"0");return}
  if(k==="sons"){cfgMudar({mudo:!x.checked});return}
  const[g,o]=k.split(".");cfgMudar({[g]:{[o]:x.checked}})});
document.addEventListener("click",e=>{if(e.target.closest("[data-cfgouvir]"))cfgMudar({ouvir_fala:true});
  const b=e.target.closest("[data-cfgteste]");if(b)cfgMudar({[b.dataset.cfgteste]:{testar:true}})});

// ---------- ao vivo (painel da Ponte SC)
function aovivo(){
  const aba=vozAba;vozAba="";
  const head=`<div class="livehead"><h1>Ao vivo</h1><p>Sua nave, seu personagem e os comandos do jogo, pela telemetria oficial do Star Citizen.</p></div>`;
  if(LIVE.servidor===false)return head+`<div class="soon"><div class="panel"><h3 style="font-size:18px;color:var(--hud)">Abra o SC Verse Guide no PC</h3><ul><li>A parte ao vivo precisa do SC Verse Guide rodando no seu PC (SCVerseGuide.exe ou iniciar.bat).</li><li>No celular, use o link que aparece no terminal (mesma rede Wi-Fi).</li><li>As outras abas funcionam sem o jogo aberto.</li></ul></div></div>`;
  if(LIVE.servidor&&!T)return head+`<div class="panel alert" style="margin-top:14px"><h3>Falta a senha local</h3>Abra pelo link mostrado no terminal (termina em <code>?t=...</code>). Depois da primeira vez o app lembra sozinho.</div>`;
  return head+`<iframe class="liveframe" allow="fullscreen" allowfullscreen title="Painel ao vivo" src="ao-vivo.html?embed=1${aba?"&aba="+aba:""}&t=${encodeURIComponent(T)}"></iframe>`}

function soon(id){const s=D.embreve[id];
  return `<div class="soon"><div><h1 style="font-size:clamp(32px,4.5vw,50px)">${esc(s.h)}</h1><p style="color:var(--mute)">${esc(s.p)}</p><div class="note">Em construção · próxima etapa</div></div>
  <div class="panel"><h3 style="font-size:18px;color:var(--hud)">O que vai ter aqui</h3><ul>${s.l.map(x=>`<li>${esc(x)}</li>`).join("")}</ul></div></div>`}

// nave escolhida em cada aba de guia, para o holograma (temas.js)
const naveDaAba=id=>{const p={mineracao:[()=>M().naves,ship],salvage:[()=>D.salvage.naves,svShip],combate:[()=>D.combate.naves,cbShip],transporte:[()=>D.transporte.naves,trShip],
    naves:typeof nvShip==="undefined"?null:[()=>D.naves.naves,nvShip]}[id];
  return p?p[0]().find(x=>x.id===p[1])||null:null};
let atual="";
function render(){
  const id=TABS.some(t=>t.id===location.hash.slice(1))?location.hash.slice(1):"inicio";
  const t=TABS.find(x=>x.id===id);document.documentElement.style.setProperty("--acc",t.c);
  document.getElementById("tabs").innerHTML=TABS.map(x=>`<a href="#${x.id}" style="--c:${x.c}" ${x.id===id?'aria-current="page"':""}><i aria-hidden="true"></i>${x.n}</a>`).join("");
  {const nav=document.getElementById("tabs"),sel=nav.querySelector("[aria-current]");if(sel&&nav.scrollWidth>nav.clientWidth)nav.scrollLeft=sel.offsetLeft-nav.offsetLeft-(nav.clientWidth-sel.offsetWidth)/2}
  if(id!==atual)document.getElementById("scene").innerHTML=scene(id,t.c);
  atual=id;
  const V={inicio:home,aovivo,naves,mineracao:mining,salvage,combate,transporte,fps,missoes,blueprints,configuracoes};
  document.getElementById("view").innerHTML=V[id]?V[id]():soon(id);
  if(window.VG)VG.guia(id,naveDaAba(id));
  if(id==="blueprints")bpMeu();
  if(id==="configuracoes")cfgLer()}

// ---------- telemetria: indicador no topo e nave detectada
let CEL=null;
async function celular(){
  const m=document.getElementById("celmodal");m.hidden=false;
  if(!CEL){try{const r=await fetch("api/celular?t="+encodeURIComponent(T),{cache:"no-store"});CEL=await r.json()}catch(e){CEL={}}}
  document.getElementById("celqr").innerHTML=CEL.qr_svg||(CEL.link?"":"<p class='note'>O app foi aberto só para este PC (sem rede).</p>");
  document.getElementById("cellink").value=CEL.link||"";
  document.getElementById("celcopiar").textContent="Copiar"}
document.addEventListener("click",e=>{
  if(e.target.closest("#celbtn")){celular();return}
  if(e.target.closest("#celfechar")||e.target.id==="celmodal"){document.getElementById("celmodal").hidden=true;return}
  if(e.target.closest("#celcopiar")){const i=document.getElementById("cellink"),b=e.target.closest("#celcopiar");
    const ok=()=>{b.textContent="Copiado!"},falha=()=>{i.select();document.execCommand("copy");b.textContent="Copiado!"};
    try{navigator.clipboard.writeText(i.value).then(ok,falha)}catch(err){falha()}}});
document.addEventListener("keydown",e=>{if(e.key==="Escape")document.getElementById("celmodal").hidden=true});
function pill(){
  const cb=document.getElementById("celbtn");if(cb)cb.hidden=!(LIVE.servidor===true&&LIVE.token_ok&&T&&["127.0.0.1","localhost"].includes(location.hostname));
  const a=document.getElementById("live"),tx=document.getElementById("livetxt");
  a.hidden=LIVE.servidor!==true;
  a.classList.toggle("on",LIVE.conectado);
  tx.textContent=!T?"abra pelo link com ?t=":!LIVE.token_ok?"senha local inválida":LIVE.conectado?(LIVE.nave?"ao vivo · "+LIVE.nave:"ao vivo · a pé"):"jogo desconectado"}
function detectar(classe){
  const c=String(classe||"").toLowerCase();if(c===LIVE.classe)return;
  LIVE.classe=c;LIVE.nave=c?LIVE.nomeJogo||c.split("_").slice(1).join(" ").replace(/\b\w/g,m=>m.toUpperCase()):"";
  if(!c){LIVE.detectada=null;return}
  // a chave mais longa vence (freelancer_max antes de freelancer)
  const acha=L=>{let r=null,t=0;L.forEach(x=>(x.classe||[]).forEach(k=>{if(c.includes(k)&&k.length>t){r=x;t=k.length}}));return r};
  const m=acha(M().naves),s=acha(D.salvage.naves),k=acha(D.combate.naves),tr=acha(D.transporte.naves);
  LIVE.detectada=m||s||k||tr||null; // usada pelo mapa de carga
  if(m){ship=m.id}if(s){svShip=s.id}if(k){cbShip=k.id}if(tr){trShip=tr.id}
  const nv=acha(D.naves.naves);
  nvDet=nv?nv.id:"";if(nv){nvShip=nv.id;nvModo="";nvIrCat("")}
  if((nv&&atual==="naves"&&!nvBusca)||(tr&&atual==="transporte"))render()}
async function sondar(){
  if(location.protocol==="file:"){LIVE.servidor=false;return}
  try{
    const r=await fetch("api/estado?t="+encodeURIComponent(T),{cache:"no-store"});
    if(r.status===404){LIVE.servidor=false}
    else{
      const prev=LIVE.servidor;LIVE.servidor=true;LIVE.token_ok=r.ok;
      if(r.ok){const e=await r.json();LIVE.conectado=!!e.conectado;LIVE.voz=!!e.voz_ativa;vozTela(e.tela_voz);LIVE.local=(((e.log||{}).local)||{}).nome||(((e.log||{}).local)||{}).id||"";
        const cls=(e.veiculo||{}).classe||"";LIVE.nomeJogo=(e.veiculo||{}).terrestre?e.veiculo.nome:"";
        const u=Number((((e.quadro||{}).actor||{}).state||{}).uec_balance);const uAntes=LIVE.uec;LIVE.uec=e.conectado&&u>0?u:null;
        if(uAntes!==LIVE.uec&&atual==="transporte"&&trSub==="trade"&&!trF.manual){const el=document.querySelector('[data-trf="saldo"]');if(el&&document.activeElement!==el)render()}
        detectar(e.conectado?cls:"")}
      if(prev!==true&&atual==="aovivo")render();
      if(atual==="configuracoes")cfgLer();
      if(prev!==true&&atual==="blueprints")bpMeu().then(()=>render())}
  }catch(e){const prev=LIVE.servidor;LIVE.servidor=false;if(prev!==false&&atual==="aovivo")render()}
  pill()}

// ---------- eventos
document.addEventListener("click",e=>{
  const b=e.target.closest("button,th");if(!b)return;
  if(b.dataset.sub){mSub=b.dataset.sub;render();return}
  if(b.dataset.ssub){svSub=b.dataset.ssub;render();return}
  if(b.dataset.tsub){trSub=b.dataset.tsub;render();return}
  if(b.dataset.trmis){msSub="todas";msF={q:"",tipo:"Transporte",sis:"",leg:"",cx:false};msMax=100;location.hash="missoes";return}
  if(b.dataset.trcat){carregarCatalogo(true);render();return}
  if(b.dataset.trdretry){trdErro="";trdCarregar(true);render();return}
  if(b.dataset.trmodo){trF.modo=b.dataset.trmodo;ls("vg-trmodo",trF.modo);render();return}
  if(b.dataset.trdjogo){trF.manual=false;ls("vg-saldo-man","0");render();return}
  if(b.dataset.nvcat){const n=D.naves.naves.find(x=>x.cat===b.dataset.nvcat);nvIrCat(b.dataset.nvcat);if(n){nvShip=n.id;nvModo="";ls("vg-nv",nvShip)}nvBusca="";render();return}
  if(b.dataset.nvfun){nvIrCat(b.dataset.nvfun);render();return}
  if(b.dataset.nvship){const at=D.naves.naves.find(x=>x.id===nvShip);nvIrCat(nvBusca||!at?"":nvCatDe(at)); // continua na categoria que está na tela
    nvShip=b.dataset.nvship;nvModo="";nvBusca="";ls("vg-nv",nvShip);
    const q=(D.naves.naves.find(x=>x.id===nvShip)||{}).ref||{};
    if(q.mineracao){ship=q.mineracao[0];ls("vg-ship",ship)}if(q.salvage){svShip=q.salvage[0];ls("vg-sv",svShip)}if(q.combate){cbShip=q.combate[0];ls("vg-cb",cbShip)}
    render();const d=document.getElementById("nvdet"); // no celular a ficha fica abaixo da tela: leva até ela
    if(d.getBoundingClientRect().top>innerHeight*.7)d.scrollIntoView({behavior:"smooth",block:"start"});return}
  if(b.dataset.nvir){abrirNave(b.dataset.nvir);return}
  if(b.dataset.nvgrupo){nvGrupo=b.dataset.nvgrupo;render();return}
  if(b.dataset.nvmodo){nvModo=b.dataset.nvmodo;render();return}
  if(b.dataset.nvmapa){trShip=b.dataset.tship;ls("vg-tr",trShip);trSub="mapa";location.hash="transporte";return}
  if(b.dataset.tship){trShip=b.dataset.tship;ls("vg-tr",trShip);if(b.dataset.tver)trSub="mapa";render();return}
  if(b.tagName==="TH"&&b.dataset.tk){const k=+b.dataset.tk;trSort=[k,trSort[0]===k?-trSort[1]:(k<2?1:-1)];render();return}
  if(b.dataset.fsub){fpSub=b.dataset.fsub;render();return}
  if(b.dataset.msub){msSub=b.dataset.msub;render();return}
  if(b.dataset.bpsub){bpSub=b.dataset.bpsub;render();return}
  if(b.dataset.bpmais){bpMax+=60;bpAtualizar();return}
  if(b.dataset.bpchk){e.preventDefault();const d=b.closest("[data-bpn]");if(d)bpAlternar(d.dataset.bpn);return}
  if(b.dataset.bpsim||b.dataset.bpnao||b.dataset.bpauto){const d=b.closest("[data-bpn]");if(d)bpMarcar(d.dataset.bpn,b.dataset.bpsim?true:b.dataset.bpnao?false:null);return}
  if(b.dataset.bpmis){msSub="todas";msF={q:b.dataset.bpmis.replace(/…/g," ").replace(/\s+/g," ").trim(),tipo:"",sis:"",leg:"",cx:false};msMax=100;location.hash="missoes";return}
  if(b.dataset.bpver){bpSub="lista";bpF={q:b.dataset.bpver,cat:"",mat:"",st:"",sis:""};bpMax=60;location.hash="blueprints";return}
  if(b.dataset.bpfmat){bpSub="lista";bpF={q:"",cat:"",mat:b.dataset.bpfmat,st:"",sis:""};bpMax=60;render();return}
  if(b.dataset.bpore){const o=b.dataset.bpore;goFit(o);return}
  if(b.dataset.mmais){msMax+=100;document.getElementById("mlist").innerHTML=listaMissoes();return}
  if(b.dataset.csub){cbSub=b.dataset.csub;render();return}
  if(b.dataset.cmodo){cbModo=b.dataset.cmodo;render();return}
  if(b.dataset.ore){goFit(b.dataset.ore);return}
  if(b.dataset.catretry){carregarCatalogo(true);render();return}
  if(b.id==="verapp"){if(UPD&&UPD.disponivel){location.hash="#inicio";try{localStorage.removeItem("vg-upd-ok")}catch(err){}render();return}
    updChip("conferindo…");updCarregar(true).then(()=>{if(UPD&&!UPD.disponivel){updChip("v"+UPD.instalada+" · em dia");setTimeout(()=>updChip(),4000)}});return}
  if(b.id==="updok"){if(UPD)ls("vg-upd-ok",UPD.versao);render();return}
  if(b.id==="copyref"){try{navigator.clipboard.writeText(REF).then(()=>{b.textContent="Copiado"},()=>{b.textContent="Selecione e copie"})}catch(err){b.textContent="Selecione e copie"}return}
  if(b.dataset.cat){newsCat=b.dataset.cat;render();return}
  if(b.tagName==="TH"&&b.dataset.k&&b.dataset.k!=="9"){const k=+b.dataset.k;sortD=sortK===k?-sortD:(k===0?1:-1);sortK=k;render()}});
document.addEventListener("input",e=>{
  const tk=e.target.dataset&&e.target.dataset.trf;
  if(tk){const v=e.target.type==="checkbox"?e.target.checked:e.target.value;
    if(tk==="saldo"){trF.saldo=v;trF.manual=true;ls("vg-saldo",v);ls("vg-saldo-man","1")}else if(tk==="pct"){trF.pct=+v;ls("vg-pct",v)}else trF[tk]=v;
    const r=document.getElementById("trdres");if(r)r.innerHTML=trdResultado();if(e.target.tagName==="SELECT")render();return}
  if(e.target.dataset&&e.target.dataset.nvbusca){nvBusca=e.target.value;document.getElementById("nvlista").innerHTML=navesLista();return}
  if(e.target.dataset&&e.target.dataset.trship){trShip=e.target.value;ls("vg-tr",trShip);trF.scu="";render();return}
  const bk=e.target.dataset&&e.target.dataset.bpf;if(bk&&BP){bpF[bk]=e.target.value;bpMax=60;document.getElementById("bplist").innerHTML=bpLista();return}
  const k=e.target.dataset&&e.target.dataset.mf;if(k&&CAT){msF[k]=e.target.type==="checkbox"?e.target.checked:e.target.value;msMax=100;document.getElementById("mlist").innerHTML=listaMissoes()}});
window.addEventListener("hashchange",()=>{document.body.classList.remove("acoes-cheia");render()});
// tela cheia da aba Ações (pedido vindo do painel ao vivo): no iPhone amplia o quadro dentro da página
window.addEventListener("message",e=>{if(e.origin===location.origin&&e.data&&e.data.vg==="telacheia")document.body.classList.toggle("acoes-cheia",!!e.data.on)});

// ---------- início
const carregar0=n=>fetch("dados/"+n+".json",{cache:"no-cache"}).then(r=>{if(!r.ok)throw new Error(n);return r.json()});
// notícias: o app no PC baixa a versão mais nova da internet; sem ele (ou sem internet) usa a cópia que veio junto
const carregar=n=>n!=="noticias"||location.protocol==="file:"?carregar0(n):fetch("catalogo/noticias.json",{cache:"no-cache"}).then(r=>{if(!r.ok)throw 0;return r.json()}).then(j=>{if(!j||!Array.isArray(j.noticias))throw 0;return j}).catch(()=>carregar0(n));
Promise.all(["mineracao","salvage","noticias","em-breve","combate","transporte","fps","missoes","missoes-tipos","assinaturas","naves"].map(carregar)).then(([m,s,n,eb,cb,tr,fp,ms,mt,as,nv])=>{D.naves=nv;
  D.assin=as;D.mineracao=m;D.salvage=s;D.noticias=n;D.embreve=eb;D.combate=cb;D.transporte=tr;D.fps=fp;D.missoes=ms;D.mtipos=mt;
  document.getElementById("patch").textContent=m.patch;
  render();sondar();setInterval(sondar,3000);setInterval(()=>{if(LIVE.voz)sondar()},1000);ljCarregar();bpCarregar();setInterval(()=>{if(atual==="blueprints")bpMeu()},8000);updCarregar();setInterval(()=>updCarregar(),30*60e3);
}).catch(err=>{document.getElementById("view").innerHTML=`<div class="panel alert"><h3>Não consegui carregar os dados do guia</h3>Arquivo: ${esc(err.message)}. Abra o SC Verse Guide pelo atalho (ele serve os arquivos) em vez de abrir o index.html direto.</div>`});
})();
