/* Tela cheia do app inteiro, para tablet e celular: some a barra do navegador, as guias e as margens.
   O endereço do PC na rede é http, então instalar pela tela inicial não tira a barra do Chrome (ele só
   abre sem barra em https); o pedido de tela cheia funciona em http, mas exige um toque da pessoa. */
(() => {
const D=document,B=D.body,$=id=>D.getElementById(id),botao=$("tcbtn"),menu=$("tcmenu");
const toque=matchMedia("(pointer:coarse)").matches; // no PC não fica lembrado
const guardar=v=>{try{localStorage.setItem("vg-cheia",v)}catch(e){}};
const lembrado=()=>{try{return localStorage.getItem("vg-cheia")==="1"}catch(e){return false}};
let ligada=false,falta=false; // falta: visual já aplicado, esperando um toque para pedir a tela ao navegador
const quadro=()=>D.querySelector(".liveframe");
function abrirMenu(on){B.classList.toggle("tcaberto",on);menu.textContent=on?"✕ Fechar":"☰ Menu";menu.setAttribute("aria-expanded",on)}
function visual(on){ligada=on;B.classList.toggle("tc",on);abrirMenu(false);
  botao.innerHTML=on?"✕<span> Sair da tela cheia</span>":"⛶<span> Tela cheia</span>";botao.setAttribute("aria-label",on?"Sair da tela cheia":"Tela cheia");
  const q=quadro();if(q)q.contentWindow.postMessage({vg:"compacta",on},location.origin)}
async function pedir(){falta=false;
  // iPhone não tem essa função: fica só com o visual limpo
  if(!D.fullscreenEnabled||D.fullscreenElement)return;
  try{await D.documentElement.requestFullscreen({navigationUI:"hide"})}catch(e){}}
function entrar(){visual(true);if(toque)guardar("1");pedir()}
function sair(){falta=false;visual(false);guardar("0");if(D.fullscreenElement)D.exitFullscreen().catch(()=>{})}
botao.addEventListener("click",()=>ligada?sair():entrar());
menu.addEventListener("click",()=>abrirMenu(!B.classList.contains("tcaberto")));
$("tcfundo").addEventListener("click",()=>abrirMenu(false));
addEventListener("hashchange",()=>abrirMenu(false));
$("tabs").addEventListener("click",e=>{if(e.target.closest("a"))abrirMenu(false)});
D.addEventListener("keydown",e=>{if(e.key==="Escape")abrirMenu(false)});
D.addEventListener("click",e=>{if(falta&&!e.target.closest("#tcbtn"))pedir()},true);
// toque dentro do painel ao vivo, que é outro documento
addEventListener("message",e=>{if(e.origin===location.origin&&e.data&&e.data.vg==="toque"&&falta)pedir()});
D.addEventListener("fullscreenchange",()=>{if(D.fullscreenElement||!ligada)return;
  if(D.hidden)falta=true; // trocou de app ou apagou a tela: volta no próximo toque
  else sair()}); // saiu pelo gesto do Android ou pelo Esc
// altura do cabeçalho, para o painel ao vivo ocupar exatamente o resto (na lateral ele não tira altura)
const topo=D.querySelector(".top");
new ResizeObserver(()=>D.documentElement.style.setProperty("--topo",(getComputedStyle(topo).position==="fixed"?0:topo.offsetHeight)+"px")).observe(topo);
if(toque&&lembrado()){visual(true);falta=true}
})();
