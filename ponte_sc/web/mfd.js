/* Modo MFD: uma ou duas telas de cabine por cima do Ao vivo (aba MFD do ao-vivo.html).
   Usa o mesmo fluxo e as mesmas funções do painel ($, get, num, frac, fmt, esc, estadoAcoes, alvo, comandar...).
   A troca automática só muda o que aparece na tela; nenhum comando sai sem um toque da pessoa. */
const MFD = (() => {
const PAG = {voo:'Voo',escudo:'Escudo',energia:'Energia',armas:'Armas',quantum:'Quantum',alertas:'Alertas'};
// páginas de cada situação: a primeira vale quando há uma tela só
const SIT = {voo:['voo','escudo'],combate:['escudo','armas'],quantum:['quantum','energia'],pouso:['voo','alertas']};
const NSIT = {voo:'em voo',combate:'em combate',quantum:'em quantum',pouso:'pouso'};
// tecla da borda: [rótulo, ações do jogo em ordem de preferência]
const B = {trem:['Trem de pouso','v_toggle_landing_system'],vtol:['VTOL','v_vtol_toggle'],luz:['Luzes','v_lights'],portas:['Portas','v_toggle_all_doors'],
  acop:['Acoplado','v_ifcs_vector_decoupling_toggle'],gsafe:['G-Safe','v_ifcs_toggle_gforce_safety'],esp:['ESP','v_ifcs_toggle_esp'],prox:['Assist. prox.','v_ifcs_proximity_assist_toggle'],
  reator:['Energia geral','v_power_toggle'],escudos:['Escudos','v_power_toggle_shields'],prop:['Propulsores','v_power_toggle_thrusters'],armas:['Armas','v_power_toggle_weapons'],
  gimbal:['Gimbal travado','v_weapon_gimbals_state_toggle'],alterna:['Tiro alternado','v_weapon_staggered_fire_toggle'],
  modo:['Modo NAV/SCM','v_master_mode_cycle'],nav:['Modo NAV','v_master_mode_set_nav','v_master_mode_cycle'],
  mvoo:['Modo voo','v_set_flight_mode'],marm:['Modo armas','v_set_guns_mode'],mscan:['Modo scan','v_set_scan_mode'],mq:['Modo quantum','v_set_quantum_mode'],
  ping:['Ping do radar','v_invoke_ping'],mapa:['Mapa estelar','v_starmap'],atc:['Pedir pouso','v_atc_request'],salto:['Quantum','v_toggle_qdrive_engagement']};
const TEC = {voo:[['trem','vtol','luz','portas'],['acop','gsafe','esp','prox']],escudo:[['escudos','modo',0,0],['gsafe','luz','ping',0]],energia:[['reator','escudos',0,0],['prop','armas',0,0]],
  armas:[['armas','marm','mvoo',0],['gimbal','alterna','mscan','ping']],quantum:[['mq','salto','mapa',0],['mvoo','nav','atc',0]],alertas:[['reator','luz',0,0],['escudos','prop',0,0]]};
const AV = [['pwr','Energia'],['wpn','Armas'],['thr','Propulsores'],['shld','Escudos'],['cool','Resfriamento'],['qdrv','Quantum'],['radr','Radar'],['prox','Proximidade'],['hit','Impacto'],['misl','Míssil']];
const ler = (k,p) => { try{ return localStorage.getItem('vg-mfd-'+k) ?? p; }catch(e){ return p; } };
const guardar = (k,v) => { try{ localStorage.setItem('vg-mfd-'+k, v); }catch(e){} };

const cx = $('mfd');
let aberto = false, E = {}, est = {}, pags = [...SIT.voo], sit = null, cand = null, candT = 0, combT = 0;
let auto = ler('auto','1') === '1', nTelas = ler('telas','2') === '1' ? 1 : 2, brilho = Math.min(1, Math.max(.4, Number(ler('brilho','1')) || 1));
let msg = '', msgT = 0, voltar = false;

const nave = () => { const v = E.conectado && get(E,'quadro.vehicle.state'); return v && v.class_name ? v : null; };
// ---------- situação da nave, para a troca automática
const aceso = v => /MINOR|MAJOR/.test(String(v||''));
function atacado(v){ const a = v.annunciators || {}; return aceso(a.misl) ? 'Míssil chegando' : aceso(a.hit) ? 'Nave atingida' : ''; }
function situacao(v){
  const fs = get(v,'flight.state') || {}, op = String(get(E,'quadro.actor.state.operator_mode')||'');
  if (atacado(v)) return 'combate';
  if (/ALIGNING|TRAVELING/.test(String(get(v,'quantum_travel.state')||''))) return 'quantum';
  if (/DEPLOY(ED|ING)$/.test(String(fs.gear||'')) || fs.is_landed && !/GROUND|GRAVLEV|BOAT/.test(String(v.type||''))) return 'pouso';
  if (/COMBAT|MISSILE|TURRET/.test(op)) return 'combate';
  return 'voo';
}
function trocarSozinho(){
  const v = nave(); if (!v){ sit = cand = null; return; }
  const k = situacao(v), agora = Date.now(), ataque = !!atacado(v);
  if (k === 'combate') combT = agora;
  if (k !== cand){ cand = k; candT = agora; }
  if (k === sit) return;
  // míssil troca na hora; o resto precisa durar 1 s, e o combate só termina depois de 8 s calmos
  if (sit !== null && !ataque && (agora - candT < 1000 || sit === 'combate' && agora - combT < 8000)) return;
  sit = k;
  if (!auto) return;
  pags = [...SIT[k]]; if (!ataque) dizer('Página automática: ' + NSIT[k]); else msg = ''; if (aberto) montar();
}
// quem entrou, saiu ou virou líder aparece por 4 s na linha de baixo
let pyVisto = null;
function avisarParty(){
  const x = (get(E,'log.party.eventos') || [])[0], k = x ? x.hora + x.tipo + x.nome : '';
  if (pyVisto !== null && k !== pyVisto && x && pyRecente(x.hora)) dizer('Party: ' + pyTexto(x));
  pyVisto = k;
}
function dizer(t){ msg = t; msgT = Date.now(); }

// ---------- desenhos (quadro de 400 x 400)
const T_ = (x,y,s,c='',a='middle',z='') => `<text x="${x}" y="${y}" class="${c}" text-anchor="${a}" style="${z}">${s}</text>`;
const canto = (d,b,r,v) => v === null ? '' : T_(d?396:4,b?374:20,r,'p',d?'end':'start') + T_(d?396:4,b?397:44,v,'',d?'end':'start','font-size:23px;font-weight:600');
const lim = v => Math.max(0, Math.min(1, v));
const cor = v => v < .25 ? 'var(--er)' : v < .5 ? 'var(--wa)' : 'var(--holo)';
const arco = (r,a,b) => { const p = g => { const q=(g-90)*Math.PI/180; return (200+r*Math.cos(q)).toFixed(1)+' '+(200+r*Math.sin(q)).toFixed(1); }; return `M${p(a)}A${r} ${r} 0 ${b-a>180?1:0} 1 ${p(b)}`; };
const fundo = (c,n) => `color-mix(in srgb,${c} ${n}%,var(--bg))`;
const SILHUETA = `<g stroke="var(--holo)" stroke-width="2" stroke-linejoin="round"><path d="M200 116l9 30 5 36 52 40 6 26-46-8-8 22 12 16-20-3-10 9-10-9-20 3 12-16-8-22-46 8 6-26 52-40 5-36z" fill="${fundo('var(--holo)',16)}"/><path d="M200 146l6 20-2 20h-8l-2-20z" fill="var(--holo)" fill-opacity=".55" stroke="none"/><path d="M200 196v68M186 190l-36 34M214 190l36 34" fill="none" stroke-opacity=".45"/><path d="M189 270h7M204 270h7" stroke-width="5"/></g>`;
const barra_ = (x,y,w,r,v) => v === null ? T_(x,y-7,r,'p','start') + T_(x+w,y-7,'–','p','end') : T_(x,y-7,r,'p','start') + T_(x+w,y-7,fmt(lim(v)*100)+'%','','end','font-size:17px') + `<rect x="${x}" y="${y}" width="${w}" height="8" fill="var(--holo)" opacity=".18"/><rect x="${x}" y="${y}" width="${w*lim(v)}" height="8" fill="${cor(v)}"/>`;
const vazio = (a,b='') => T_(200,196,a,'','middle','font-size:24px;font-weight:600') + T_(200,224,b,'p');
const pctM = v => { const n = num(v); return n === null || isNaN(n) ? null : fmt(lim(n)*100)+'%'; };
const cortar = (s,n) => { s = String(s); return esc(s.length > n ? s.slice(0,n-1)+'…' : s); };
const modoNave = v => ({NAVIGATION:'NAV',SCM:'SCM',STEALTH:'Furtivo'})[String(get(v,'master_mode.mode')||'').replace('VEHICLE_MASTER_MODE_','')] || null;
const contra = t => { const l = (get(E,'quadro.weapons.countermeasures')||[]).filter(c => String(c.type||'').endsWith(t)); return l.length ? l.reduce((s,c)=>s+(num(c.amount)||0),0) : null; };
const D = {
  voo(v){
    const i = get(v,'flight.instruments') || {}, r = num(i.heading) ?? 0, al = num(i.altitude), ra = num(i.radar_altitude), saltando = /TRAVELING/.test(String(get(v,'quantum_travel.state')||''));
    const vel = num(i.speed), altura = al !== null && al > 0 && al < FLT_MAX ? al : null, g = i.g_meter ? num(i.g_meter.current ?? i.g_meter) : null, b = i.boost || {};
    let s = ''; for (let a=0;a<360;a+=15){ const n = {0:'N',90:'L',180:'S',270:'O'}[a], q = a%45; s += `<g transform="rotate(${a} 200 200)"><path d="M200 48v${q?9:15}" stroke="var(--holo)" stroke-width="${q?1.5:3}"/>${q?'':T_(200,82,n||a,n?'':'p')}</g>`; }
    return `<circle cx="200" cy="200" r="152" fill="none" stroke="var(--holo)" stroke-width="2"/><g transform="rotate(${-r} 200 200)">${s}</g><path d="M200 50l-9-17h18z" fill="var(--tx)"/>`
      + T_(200,24,fmt(r)+'°','','middle','font-size:22px;font-weight:600') + T_(200,205,saltando?'Salto':fmt(vel),'','middle',`font-size:${saltando?48:vel>=10000?50:vel>=1000?62:78}px;font-weight:600`) + T_(200,140,'velocidade, m/s','p')
      + barra_(134,242,132,'Hidrogênio',frac(i.hydrogen_fuel)) + barra_(134,277,132,b.engaged?'Boost ativo':'Boost',b.reserves === undefined ? null : frac(b.reserves))
      + canto(0,0,'Altitude',altura === null ? 'espaço' : altura >= 10000 ? fmt(altura/1000,1)+' km' : fmt(altura)+' m') + canto(1,0,'Carga G',g === null ? null : fmt(g,1)+' g')
      + (ra !== null && ra > 0 && ra < 1000 ? canto(0,1,'Até o chão',fmt(ra)+' m') : canto(0,1,'Vertical',i.vertical_speed_indicator === undefined ? null : fmt(num(i.vertical_speed_indicator),1)+' m/s')) + canto(1,1,'Modo',modoNave(v));
  },
  escudo(v){
    const f = (get(v,'shields.faces')||[]).map(x => lim(num(x)||0)), nivel = num(get(v,'shields.level'));
    // o jogo manda 1 face (bolha), 2 (frente e trás) ou 4 (frente, trás, esquerda, direita)
    const lados = f.length >= 4 ? [[f[0],-41,41,200,92],[f[1],139,221,200,324],[f[2],229,311,101,206],[f[3],49,131,299,206]]
      : f.length >= 2 ? [[f[0],-86,86,200,92],[f[1],94,266,200,324]] : f.length === 1 || nivel !== null ? [[f.length ? f[0] : lim(nivel),-179.9,179.9,200,92]] : [];
    const on = get(v,'power.shield_generators') !== false;
    return lados.map(([x,a,b,tx,ty]) => `<path d="${arco(148,a,b)}" fill="none" stroke="${x&&on?cor(x):'var(--mu)'}" stroke-width="${x&&on?6+14*x:4}" stroke-opacity="${x&&on?.35+.65*x:.35}"/>` + T_(tx,ty,fmt(x*100)+'%','','middle',`font-size:25px;font-weight:600;fill:${x&&on ? x<.5?cor(x):'var(--tx)' : 'var(--mu)'}`)).join('') + SILHUETA
      + (lados.length ? T_(200,24,'Frente','p') + T_(200,388,on?'Trás':'Trás · escudos desligados','p') : T_(200,40,'esta nave não informa escudo','p'))
      + canto(0,0,'Escudo total',pctM(nivel)) + canto(1,0,'Casco',pctM(v.health)) + canto(0,1,'Iscas',contra('DECOY')) + canto(1,1,'Ruído',contra('NOISE'));
  },
  energia(v){
    const p = v.power; if (!p) return vazio('Sem dados de energia','esta nave não informa os sistemas');
    const n = [['Motores','engines','prop'],['Armas','weapons','armas'],['Resfriamento','coolers'],['Suporte vital','life_support'],['Ger. escudo','shield_generators','escudos'],['Emis. escudo','shield_emitters'],['Sensores','sensors'],['Gravidade','gravity_generators']];
    const toque = k => k && acaoDe(k) ? `data-b="${k}" role="button"` : '';
    return n.map(([r,c,k],i) => { const on = !!p[c], d = i>3, y = 50+i%4*100, x = d?270:4, co = on?'var(--ok)':'var(--mu)', t = toque(k);
      return `<path d="M200 200H${d?250:150}V${y}H${d?270:130}" fill="none" stroke="${co}" stroke-width="${on?4:2}" ${on?'':'stroke-dasharray="5 6"'}/><g ${t}><rect x="${x}" y="${y-29}" width="126" height="58" rx="4" fill="${on?fundo('var(--ok)',14):'var(--bg)'}" stroke="${co}" stroke-width="${t?3:1.5}"/>${T_(x+63,y-3,r,'','middle','font-size:17px')}${T_(x+63,y+18,on?'ligado':'desligado','p','middle',on?'fill:var(--ok)':'')}</g>`; }).join('')
      + `<g ${toque('reator')}><circle cx="200" cy="200" r="42" fill="${p.powerplants?'var(--ok)':'var(--bg)'}" stroke="${p.powerplants?'var(--ok)':'var(--mu)'}" stroke-width="3"/>${T_(200,206,'Reator','','middle',`font-size:19px;font-weight:600;fill:${p.powerplants?'var(--sobre)':'var(--mu)'}`)}</g>`;
  },
  armas(v){
    const w = get(E,'quadro.weapons') || {}, l = w.weapons || [], m = l.length > 7 ? 6 : 7;
    const op = String(get(E,'quadro.actor.state.operator_mode')||'').replace('ACTOR_OPERATOR_MODE_','');
    if (!l.length && contra('DECOY') === null) return vazio('Sem armas nesta posição','sente-se onde se controla as armas');
    return canto(0,0,'Grupo',w.preset_name ? cortar(w.preset_name,18) : '–') + canto(1,0,'Modo',({FLIGHT:'Voo',COMBAT:'Armas',TURRET:'Torreta',MISSILE:'Míssil',SCANNING:'Scan',MINING:'Mineração',QUANTUM_NAVIGATION:'Quantum',REFUEL:'Reabastecer',SALVAGE:'Salvage'})[op] || null)
      + l.slice(0,m).map((x,i) => { const y = 94+i*33, e = x.is_powered === false ? ['desligada','var(--mu)'] : x.ready_to_fire ? ['pronta','var(--ok)'] : ['carregando','var(--wa)'];
        return `<path d="M22 ${y+10}h356" stroke="var(--mu)" stroke-opacity=".3"/>` + T_(22,y,cortar(nomeArma(x.name),27),'','start',`font-size:17px;${x.contained_in_preset?'':'opacity:.65'}`) + T_(378,y,e[0],'p','end','fill:'+e[1]); }).join('')
      + (l.length > m ? T_(22,94+m*33,`e mais ${l.length-m}`,'p','start') : '')
      + [['Iscas',contra('DECOY'),4],['Ruído',contra('NOISE'),206]].map(([r,x,px]) => x === null ? '' : `<rect x="${px}" y="334" width="190" height="60" rx="4" fill="${fundo('var(--holo)',12)}"/>${T_(px+14,370,r,'p','start')}${T_(px+176,376,x,'','end','font-size:34px;font-weight:600')}`).join('');
  },
  quantum(v){
    const q = v.quantum_travel; if (!q) return vazio('Sem motor quantum','esta nave não informa salto');
    const s = String(q.state||'').replace('QUANTUM_TRAVEL_STATE_',''), via = s === 'TRAVELING', ali = s === 'ALIGNING', falta = num(q.remaining_distance_m), eta = num(q.eta_seconds);
    // na viagem o anel mostra o quanto já andou desde a primeira distância vista
    if (via && falta !== null){ if (!(D.total >= falta)) D.total = falta; } else D.total = 0;
    const f = ali ? lim(num(q.calibration_ratio)||0) : via && falta !== null && D.total ? lim(1-falta/D.total) : 0;
    const dest = q.destination && (q.destination.display_name || q.destination.id), q2 = num(get(v,'flight.instruments.quantum_fuel'));
    return `<circle cx="200" cy="190" r="140" fill="none" stroke="var(--holo)" stroke-opacity=".18" stroke-width="14"/>${f>.004?`<path transform="translate(0 -10)" d="${arco(140,0,Math.min(359.5,f*360))}" fill="none" stroke="${via?'var(--holo)':'var(--wa)'}" stroke-width="14"/>`:''}`
      + T_(200,128,via?'Viajando para':ali?'Alinhando com':'Motor quantum','p') + T_(200,156,dest?cortar(dest,17):'Sem destino','','middle','font-size:23px;font-weight:600')
      + T_(200,218,via?(falta===null?'–':fmt(falta/1e9,falta<1e10?2:1)):ali?fmt(f*100)+'%':({OFF:'Desligado',COOLDOWN:'Esfriando',IDLE:'Pronto'})[s]||'–','','middle',`font-size:${via||ali?56:40}px;font-weight:600`)
      + T_(200,246,via?'milhões de km':ali?'calibração':s==='IDLE'?'escolha o destino no jogo':'','p')
      + (via && eta !== null ? T_(200,284,`${Math.floor(eta/60)} min ${String(Math.floor(eta%60)).padStart(2,'0')} s`,'','middle','font-size:24px;font-weight:600') : ali ? T_(200,284,`carga ${fmt(lim(num(q.spool_ratio)||0)*100)}%`,'p') : '')
      + (qtViu && q2 !== null ? barra_(50,376,300,'Combustível quantum',lim(q2)) : '');
  },
  alertas(v){
    const an = v.annunciators; if (!an) return vazio('Sem painel de avisos','esta nave não informa os avisos');
    return AV.map(([k,r],i) => { const s = String(an[k]||''), a = /MAJOR/.test(s)?2:/MINOR/.test(s)?1:/NOMINAL/.test(s)?0:-1, x = 4+i%2*200, y = 4+(i/2|0)*79, c = a===2?'var(--er)':a===1?'var(--wa)':a?'var(--mu)':'var(--ok)';
      return `<rect x="${x+1}" y="${y+1}" width="190" height="70" rx="4" fill="${a>0?c:fundo(c,10)}" stroke="${c}" stroke-width="2"/>` + T_(x+96,y+33,r,'','middle',`font-size:21px;font-weight:600;${a>0?'fill:#1a0d03':''}`) + T_(x+96,y+56,a===2?'perigo':a===1?'atenção':a?/OFF/.test(s)?'desligado':'sem dado':'normal','p','middle',`fill:${a>0?'#1a0d03':c}`); }).join('');
  }
};
// ---------- telas e teclas
const acaoDe = k => alvo((est[B[k][1]]||{}).manda, ...B[k].slice(1));
const largo = () => cx.clientWidth >= 900;
function montar(){
  const n = largo() ? nTelas : 1, bt = (d,t,on) => `<button ${d} ${on===undefined?'':`class="${on?'on':''}" aria-pressed="${on}"`}><span class="cap">${t}</span></button>`;
  const lado = (l,c) => `<div class="lado ${c}">${l.map(k => k ? `<button data-b="${k}"><span class="cap"></span><span class="r">${B[k][0]}<small></small></span></button>` : '<i><span class="cap"></span></i>').join('')}</div>`;
  cx.innerHTML = `<div class="telas">${Array.from({length:n},(_,i) => `<section class="mfd" data-i="${i}" aria-label="Tela ${i+1}"><div class="m"><div class="vid"></div>
    <div class="topo">${Object.entries(PAG).map(([k,r]) => `<button data-p="${k}" aria-pressed="${k===pags[i]}"><span class="cap"></span><b>${r}</b></button>`).join('')}</div>
    ${lado(TEC[pags[i]][0],'e')}<div class="cen"><svg viewBox="0 0 400 400" aria-label="Página ${PAG[pags[i]]}"></svg></div>${lado(TEC[pags[i]][1],'d')}
    <div class="msgl"></div><div class="pe">${bt('data-auto="1" title="Trocar de página sozinho conforme a situação"',auto?'Auto: sim':'Auto: não',auto)}${bt('data-l="-1" aria-label="Diminuir brilho"','Brilho −')}${bt('data-l="1" aria-label="Aumentar brilho"','Brilho +')}${largo()?bt('data-n="1"',n===2?'Uma tela':'Duas telas'):''}${bt('data-sair="1"','Sair')}</div></div></section>`).join('')}</div>`;
  pintar();
}
// líder da party na linha de baixo, junto do nome da nave ou do aviso de ataque
const lider = () => { const p = get(E,'log.party'); return p && p.ativa && p.lider ? ' · ★ Líder: ' + (p.lider.eu ? 'você' : p.lider.nome) : ''; };
function pintar(){
  if (!aberto) return;
  const v = nave(), at = v ? atacado(v) : '', an = v && v.annunciators || {}, grave = AV.some(([k]) => /MAJOR/.test(String(an[k]||'')));
  const fs = get(E,'log.avisos.ferimentos')||{}, temFer = !!Object.keys(fs).length, veic = !v && E.conectado && E.veiculo || null, fer = !v && (!veic || temFer) && E.conectado && (temFer || nivelVida!==null) ? fs : null, vd = E.vida && E.vida.tipo ? textoVida(E.vida) : '';
  const quem = v ? (v.name && v.name !== v.class_name ? v.name : nomeNave(v.class_name)) : veic ? veic.nome : '';
  cx.querySelectorAll('.mfd').forEach(m => {
    const p = pags[m.dataset.i];
    pintarHtml(m.querySelector('svg'), v ? D[p](v) : fer ? corpoSvg(fer,'x="0" y="52" width="400" height="345"','m'+m.dataset.i) + T_(200,34,temFer?'Ferimentos':'Sem ferimentos','','middle','font-size:24px;font-weight:600') : !E.conectado ? vazio('Aguardando o jogo','abra o Star Citizen no PC') : veic ? vazio(veic.nome,'o jogo não envia os números deste veículo') : vazio('Fora dos controles','sente-se no comando de uma nave'));
    if (fer) nivelCorpo(m);
    for (const x of m.querySelectorAll('.cen,.msgl,.topo')) x.style.opacity = brilho;
    m.querySelectorAll('.lado [data-b]').forEach(b => {
      const a = acaoDe(b.dataset.b), e = v && est[B[b.dataset.b][1]] || {}, arm = !!a && armado(a), s = b.querySelector('small'), t = arm ? 'toque de novo' : !a && E.conectado ? 'sem comando' : e.txt || '';
      b.disabled = !a; b.classList.toggle('on', e.on === true && !e.t); b.classList.toggle('tr', !!e.t); b.classList.toggle('arm', arm);
      if (s.textContent !== t) s.textContent = t;
    });
    m.querySelector('[data-p=alertas]').classList.toggle('al', grave && p !== 'alertas');
    const g = m.querySelector('.msgl'), t = vd || (Date.now()-msgT < 4000 && msg ? msg : (at || quem) + lider());
    if (g.textContent !== t) g.textContent = t; g.classList.toggle('g', !!vd || !!at && t.startsWith(at));
  });
}
async function pedirTela(){ voltar = false; try{ await document.documentElement.requestFullscreen({navigationUI:'hide'}); marcarCheia(true); }catch(e){} }
cx.addEventListener('click', async ev => {
  if (voltar) pedirTela();
  const b = ev.target.closest('button,[data-b]'); if (!b || b.disabled) return;
  const d = b.dataset, i = Number(b.closest('.mfd').dataset.i);
  if (d.p){ pags[i] = d.p; montar(); cx.querySelector(`.mfd[data-i="${i}"] [data-p=${d.p}]`).focus({preventScroll:true}); }
  else if (d.b){ const a = acaoDe(d.b); if (!a) return; const r = await comandar(a); dizer(B[d.b][0] + ': ' + r.texto); pintar(); }
  else if (d.auto){ auto = !auto; guardar('auto', auto?'1':'0'); if (auto && sit) pags = [...SIT[sit]]; dizer(auto ? 'As páginas trocam sozinhas' : 'As páginas só trocam no toque'); montar(); }
  else if (d.l){ brilho = Math.min(1, Math.max(.4, brilho + .15*Number(d.l))); guardar('brilho', brilho); pintar(); }
  else if (d.n){ nTelas = 3-nTelas; guardar('telas', nTelas); montar(); }
  else if (d.sair) document.querySelector('#abas button[data-aba=painel]').click();
});
let eraLargo = null;
new ResizeObserver(() => { if (aberto && largo() !== eraLargo){ eraLargo = largo(); montar(); } }).observe(cx);
return {
  abrir(){ aberto = true; eraLargo = largo(); montar(); if (!cheia) telaCheia(); },
  fechar(){ aberto = false; voltar = false; cx.innerHTML = ''; },
  receber(e){ E = e; est = estadoAcoes(e.quadro || {});
    const d = est.v_ifcs_vector_decoupling_toggle; if (d) est.v_ifcs_vector_decoupling_toggle = {on:!d.on, txt:d.on?'não':'sim'};  // a tecla daqui diz "Acoplado"
    avisarParty(); trocarSozinho(); pintar(); },
  // o navegador saiu da tela cheia: se só apagou a tela ou trocou de app, volta no próximo toque
  saiuDaTela(){ if (!aberto) return; if (document.hidden){ voltar = true; marcarCheia(true); } else document.querySelector('#abas button[data-aba=painel]').click(); }
};
})();
