// Aparência de cada corpo: cores inspiradas no jogo, geradas por código (nenhuma imagem do jogo é usada).
// c: três cores do terreno; mar: nível do mar (0 = sem mar) e cm sua cor; polo: latitude da capa de gelo; gas/cid: gigante gasoso / cidade
window.CORPOS = {
  Hurston:{c:['#6b5a3c','#9a7b4a','#4d5238'],mar:.36,cm:'#2f4a4d',polo:.93,ar:'#d8b277',esc:2.4},
  Arial:{c:['#7a4630','#b0703f','#d6a066'],ar:'#e08a4a',esc:3},
  Aberdeen:{c:['#8a7a2e','#c2a83c','#e2d27a'],ar:'#e3cf5a',esc:2.6},
  Magda:{c:['#7d6a58','#a68d72','#c9b79b'],esc:3.4},
  Ita:{c:['#5d6470','#8d95a1','#c8ced6'],esc:3},
  Crusader:{gas:1,c:['#e9a98b','#f6d9c0','#b9789a'],ar:'#ffc9b0',esc:1},
  Cellin:{c:['#6e6b66','#96928a','#c4c0b6'],esc:4},
  Daymar:{c:['#8c5a34','#c08a55','#e0b581'],ar:'#d99b62',esc:2.8},
  Yela:{c:['#7f9bb0','#bcd2df','#eef6fa'],polo:.8,esc:2.6},
  ArcCorp:{cid:1,c:['#4a4038','#7a6552','#a88b6a'],ar:'#f0b070',esc:3},
  Lyria:{c:['#6f7f86','#a7b4b6','#dfe6e4'],esc:3.2},
  Wala:{c:['#56585a','#84786c','#9fb0a4'],esc:3.8},
  microTech:{c:['#4f5c50','#8b9a94','#f1f6fa'],mar:.42,cm:'#2b5f7d',polo:.45,ar:'#a9dcff',esc:2.2},
  Calliope:{c:['#8295a3','#c0ced8','#ffffff'],ar:'#cfe6f5',esc:2.8},
  Clio:{c:['#8a9aa2','#cfd9dc','#ffffff'],mar:.5,cm:'#3f9486',polo:.8,ar:'#f0b6d8',esc:2.4},
  Euterpe:{c:['#6f8fa3','#a8cadb','#eef9ff'],mar:.48,cm:'#8fc1d8',polo:.7,esc:3},
  'Pyro I':{c:['#1b1614','#3a2a24','#7c3218'],ar:'#ff7a3c',esc:3},
  Monox:{c:['#8a4a22','#c47a34','#e5ad5c'],ar:'#f0a050',esc:2.2},
  Bloom:{c:['#5f6f6c','#9fb0aa','#eef3ee'],mar:.34,cm:'#33545c',polo:.62,ar:'#bfe0e0',esc:2.4},
  'Pyro IV':{c:['#6b3b2c','#96604a','#c49a80'],esc:2.6,ar:'#c98a6a'},
  'Pyro V':{gas:1,c:['#93a23c','#d9d36a','#4f7a45'],ar:'#d7e07a',esc:1.4},
  Ignis:{c:['#7a5a38','#b08a56','#d9bf8c'],esc:3.6},
  Vatra:{c:['#2b2a35','#4a4658','#7a7288'],mar:.4,cm:'#15131d',ar:'#8878a8',esc:2.4},
  Adir:{c:['#4a4a50','#76747a','#a5a2a6'],esc:4.2},
  Fairo:{c:['#6a5a50','#9a8a78','#cfc4b0'],mar:.5,cm:'#8c1f22',polo:.85,ar:'#e08a80',esc:2.4},
  Fuego:{c:['#2a2618','#a08a24','#e0c83c'],esc:3},
  Vuur:{c:['#2f3a34','#55685a','#8fb09a'],ar:'#8fc0a4',esc:3},
  Terminus:{c:['#8a7050','#b8a07a','#e8e0cc'],polo:.7,esc:2.6,ar:'#d8c8a0'},
  'Nyx I':{c:['#4a6a3a','#7f8a58','#c9c4a4'],mar:.47,cm:'#1f6070',polo:.82,ar:'#a4e0d8',esc:2.2},
  'Nyx II':{gas:1,c:['#b8a060','#e0d090','#8a8048'],ar:'#e8dc90',esc:.7},
  'Nyx III':{gas:1,c:['#6fa8c8','#b4dcec','#4878a8'],ar:'#b0e4ff',esc:1},
};
window.VERT = `varying vec3 vO;varying vec3 vN;varying vec3 vP;void main(){vO=normalize(position);vN=normalize(mat3(modelMatrix)*normal);vec4 w=modelMatrix*vec4(position,1.);vP=w.xyz;gl_Position=projectionMatrix*viewMatrix*w;}`;
const RUIDO = `
float ha(vec3 p){p=fract(p*.3183099+.1);p*=17.;return fract(p.x*p.y*p.z*(p.x+p.y+p.z));}
float no(vec3 x){vec3 i=floor(x),f=fract(x);f=f*f*(3.-2.*f);
return mix(mix(mix(ha(i),ha(i+vec3(1,0,0)),f.x),mix(ha(i+vec3(0,1,0)),ha(i+vec3(1,1,0)),f.x),f.y),mix(mix(ha(i+vec3(0,0,1)),ha(i+vec3(1,0,1)),f.x),mix(ha(i+vec3(0,1,1)),ha(i+vec3(1,1,1)),f.x),f.y),f.z);}
float fb(vec3 p){float s=0.,a=.5;for(int i=0;i<5;i++){s+=a*no(p);p=p*2.03+vec3(1.7,9.2,3.1);a*=.5;}return s;}`;
window.FRAG = `precision highp float;varying vec3 vO;varying vec3 vN;varying vec3 vP;
uniform vec3 c1,c2,c3,cm,car,acc,fundo;uniform float mar,polo,gas,cid,esc,modo,sem,temar,sel;` + RUIDO + `
void main(){
 vec3 n=normalize(vO),N=normalize(vN),L=normalize(-vP),V=normalize(cameraPosition-vP);
 vec3 q=n*esc+sem;float h,bump=0.;vec3 col;float brilho=0.,luzes=0.;
 if(gas>.5){float w=fb(n*vec3(2.2,5.,2.2)+sem);h=.5+.5*sin((n.y*4.*esc+w*1.3)*3.1416);col=mix(c1,c2,h);
  col=mix(col,c3,.7*smoothstep(.45,.75,fb(vec3(n.x*2.,n.y*9.*esc,n.z*2.)+w*1.5+sem)));h=h*.4+w*.5;}
 else{vec3 wq=q+.8*fb(q*1.3);h=fb(wq);float h2=fb(wq+L*.045);bump=(h2-h)*5.;
  float hh=smoothstep(.28,.68,h);
  col=mix(c1,c2,smoothstep(.15,.6,hh));col=mix(col,c3,smoothstep(.62,.95,hh));
  col*=.82+.36*no(q*14.);
  if(mar>0.&&h<mar){float d=(mar-h)/mar;col=mix(cm*1.25,cm*.6,smoothstep(0.,.3,d));bump*=.1;brilho=1.;}
  if(polo>0.){float g=smoothstep(polo-.05,polo+.08,abs(n.y)+(h-.5)*.7);col=mix(col,vec3(.93,.96,1.),g);brilho*=1.-g;}
  if(cid>.5){vec3 g=floor(n*46.);float b=ha(g);col*=.65+.6*b;luzes=step(.45,b)*smoothstep(.35,.6,fb(q*2.))*(.5+.5*no(n*160.));}
 }
 float d=dot(N,L),luz=smoothstep(-.12,.9,d+bump*.35*step(0.,d+.2));float fr=pow(1.-max(dot(N,V),0.),2.6);
 vec3 r;
 if(modo<.5){ // holograma
  float k=h*14.,li=1.-smoothstep(0.,1.6,abs(fract(k)-.5)/max(fwidth(k),.001));
  float ex=.5+.5*sin(gl_FragCoord.y*1.6);
  r=fundo*.7+acc*(.10+.26*luz)*(.55+.6*h)+col*.22*(.4+luz)+acc*li*.38+acc*fr*.95;r*=.86+.14*ex;
 }else if(modo<1.5){ // estaleiro
  float g=dot(col,vec3(.3,.59,.11));float s=floor(clamp(luz*(.55+g),0.,1.)*4.+.5)/4.;
  vec3 b=mix(vec3(.15,.155,.14),vec3(.86,.84,.77),s);r=mix(b,b*col*1.9,.55);
  float la=asin(clamp(n.y,-1.,1.))*5.73,lo=atan(n.z,n.x)*5.73*.5;
  float gr=max(1.-smoothstep(0.,1.3,abs(fract(la*.5)-.5)/max(fwidth(la*.5),.001)),1.-smoothstep(0.,1.3,abs(fract(lo)-.5)/max(min(fwidth(lo),.2),.001)));
  r=mix(r,vec3(.08),gr*.28);r=mix(r,acc,smoothstep(.55,.9,fr));
 }else{ // orbita
  vec3 H=normalize(L+V);float sp=brilho*pow(max(dot(N,H),0.),60.)*step(0.,d);
  r=col*(vec3(.07,.065,.10)+luz*vec3(1.18,1.08,.98))+sp*vec3(.9,.8,.65);
  r+=vec3(1.,.72,.38)*luzes*(1.-smoothstep(-.15,.25,d))*.95;
  r+=car*temar*fr*(.12+.9*smoothstep(-.25,.6,d));
 }
 r+=acc*fr*sel*.35;
 gl_FragColor=vec4(r,1.);}`;
window.FRAG_AR = `precision highp float;varying vec3 vN;varying vec3 vP;varying vec3 vO;uniform vec3 car,acc;uniform float modo;
void main(){vec3 V=normalize(cameraPosition-vP),L=normalize(-vP),N=normalize(vN);float a=pow(clamp(-dot(N,V)*2.2,0.,1.),2.);
float s=smoothstep(-.35,.7,dot(N,L));vec3 c=modo<.5?acc:car;gl_FragColor=vec4(c,(modo<.5?.35:.75*s)*a*(modo>.5&&modo<1.5?0.:1.));}`;
window.FRAG_SOL = `precision highp float;varying vec3 vO;varying vec3 vN;varying vec3 vP;uniform vec3 cor,acc,fundo;uniform float modo,t;` + RUIDO + `
void main(){vec3 n=normalize(vO),V=normalize(cameraPosition-vP);float f=fb(n*5.+t*.05),g=fb(n*11.-t*.08);float e=max(dot(normalize(vN),V),0.);
vec3 r;if(modo<.5){r=mix(acc*.35,vec3(1.),smoothstep(.35,.7,f))*(.55+.45*sin(gl_FragCoord.y*1.6))+acc*pow(1.-e,2.);}
else if(modo<1.5){r=mix(acc,vec3(.95,.92,.84),step(.5,f));}
else{r=mix(cor*.75,mix(cor,vec3(1.),.75),smoothstep(.3,.65,f*.6+g*.4));r*=.75+.5*e;}
gl_FragColor=vec4(r,1.);}`;
