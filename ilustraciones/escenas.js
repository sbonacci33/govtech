import * as T from 'three'; import {RoundedBoxGeometry} from 'ex/geometries/RoundedBoxGeometry.js';
const W=1600,H=1200, R=new T.WebGLRenderer({antialias:true,alpha:true,preserveDrawingBuffer:true}); R.setSize(W,H); R.shadowMap.enabled=true; R.shadowMap.type=T.PCFSoftShadowMap; document.body.append(R.domElement);
const M=(c,r=.55,m=0)=>new T.MeshStandardMaterial({color:new T.Color(c,c,c),roughness:r,metalness:m,side:T.DoubleSide});
let S;
const add=(g,m,p=[0,0,0],r=[0,0,0],par)=>{const o=new T.Mesh(g,m);o.position.set(...p);o.rotation.set(...r);o.castShadow=o.receiveShadow=true;(par||S).add(o);return o};
const grupo=(p=[0,0,0],r=[0,0,0],par)=>{const g=new T.Group();g.position.set(...p);g.rotation.set(...r);(par||S).add(g);return g};
const caja=(w,h,d,r=.04)=>new RoundedBoxGeometry(w,h,d,4,r), cil=(a,b,h)=>new T.CylinderGeometry(a,b,h,64), esf=r=>new T.SphereGeometry(r,64,48);
const tubo=(pts,r)=>new T.TubeGeometry(new T.CatmullRomCurve3(pts.map(p=>new T.Vector3(...p))),100,r,16);
const torno=pts=>new T.LatheGeometry(pts.map(p=>new T.Vector2(...p)),96);
function lienzo(w,h,f){const c=document.createElement('canvas');c.width=w;c.height=h;const x=c.getContext('2d');f(x,w,h);const t=new T.CanvasTexture(c);t.colorSpace=T.SRGBColorSpace;t.anisotropy=8;return new T.MeshStandardMaterial({map:t,roughness:.8,side:T.DoubleSide})}
function diario(semilla){return lienzo(1000,1300,(x,w,h)=>{x.fillStyle='#f6f6f6';x.fillRect(0,0,w,h);x.fillStyle='#000';x.font='900 150px "Inter Tight",Arial';x.fillText('Síntesis',60,170);x.fillRect(60,205,w-120,14);
 x.fillRect(60,265,w-120,62);x.fillRect(60,350,(w-120)*.66,62);x.fillStyle='#444';x.fillRect(60,460,540,400);x.fillStyle='#bbb';x.beginPath();x.moveTo(60,860);x.lineTo(240,600);x.lineTo(350,740);x.lineTo(450,640);x.lineTo(600,860);x.fill();
 x.fillStyle='#555';for(let c=0;c<3;c++)for(let i=0;i<32;i++){const y=460+i*25;if(c<2&&y<890)continue;x.fillRect(60+c*300,y,i%7==6?150:270,9)}})}
const E={
agenda(){ // pila de diarios atada
 for(let i=0;i<9;i++){const g=grupo([(Math.sin(i*7)*.07),i*.2,(Math.cos(i*5)*.06)],[0,Math.sin(i*3)*.06,0]);add(caja(3,.18,3.7,.08),M(i%2?.82:.7,.9),[0,0,0],[0,0,0],g);for(let k=0;k<3;k++)add(caja(3.02,.012,3.72,.005),M(.25),[0,-.05+k*.05,0],[0,0,0],g)}
 add(new T.PlaneGeometry(2.96,3.66),diario(),[0,1.72,0],[-Math.PI/2,0,.03]);
 const d=grupo([2.5,.0,1.3],[0,-.5,0]);const rollo=add(cil(.42,.42,3.3),diario(),[0,.42,0],[Math.PI/2,0,.4],d);add(new T.TorusGeometry(.44,.05,16,60),M(.05),[0,.42,0],[0,.4,0],d);
 return {c:[3.2,5.2,7],m:[.85,.72,.1],f:40}},
dirigentes(){ // atril con micrófonos, sin nadie
 add(caja(3.6,2.6,1.3,.06),M(.16,.5),[0,.6,0]);add(caja(4,.16,1.9,.05),M(.5,.5),[0,2.0,.05],[.28,0,0]);add(caja(3.1,1.9,.06,.02),M(.3,.6),[0,.65,.66]);
 const mic=(x,z,a,l,tipo)=>{const b=[x,2.05,z];add(cil(.17,.2,.1),M(.1),b);const p=[x+a*l,2.05+l,z+.45];add(tubo([b,[x+a*.2,2.05+l*.55,z-.05],p],.035),M(.35,.3,.6),[0,0,0]);
  const g=grupo(p,[.75,0,-a*.9]);if(tipo==0){add(new T.SphereGeometry(.27,48,32),M(.9,.95),[0,.38,0],[0,0,0],g).scale.y=1.25;add(cil(.14,.1,.5),M(.08),[0,-.02,0],[0,0,0],g)}
  if(tipo==1){add(cil(.13,.11,.65),M(.1,.3),[0,0,0],[0,0,0],g);add(caja(.5,.42,.5,.05),M(.95),[0,.02,0],[0,0,0],g);add(esf(.24),M(.3,.9),[0,.45,0],[0,0,0],g)}
  if(tipo==2){add(new T.CapsuleGeometry(.17,.55,16,32),M(.55,.95),[0,.25,0],[0,0,0],g)}};
 mic(-1.2,-.1,-.25,1.25,0);mic(-.62,.1,-.12,1.65,1);mic(0,-.1,.02,1.3,2);mic(.6,.1,.14,1.75,0);mic(1.2,-.1,.3,1.2,1);
 return {c:[2.6,4.3,8.2],m:[.35,1.95,0],f:36}},
opd(){ // celulares en alto
 const pant=k=>lienzo(500,1000,(x,w,h)=>{x.fillStyle='#fafafa';x.fillRect(0,0,w,h);x.fillStyle='#111';x.fillRect(150,26,200,34);let y=100;for(let i=0;i<6;i++){x.fillStyle=i%3==k%3?'#111':'#999';x.beginPath();x.arc(75,y+42,36,0,7);x.fill();x.fillStyle='#222';x.fillRect(135,y+10,170+((i*67+k*90)%130),20);x.fillStyle='#777';x.fillRect(135,y+46,310-((i*53+k*40)%120),14);x.fillRect(135,y+72,220+((i*31+k*70)%90),14);y+=148}});
 const tel=(p,r,k,s=1)=>{const g=grupo(p,r);g.scale.setScalar(s);add(caja(1.55,3.1,.17,.08),M(.05,.25,.5),[0,0,0],[0,0,0],g);add(new T.PlaneGeometry(1.4,2.94),pant(k),[0,0,.09],[0,0,0],g);return g};
 tel([-2,.2,-1],[-.1,.35,.16],0,.95);tel([2.05,.1,-1.1],[-.1,-.4,-.14],1,.95);const g=tel([0,.55,.3],[-.12,0,.03],2,1.15);
 return {c:[.5,1.2,9],m:[0,.35,0],f:30,piso:-1.55}},
informes(){ // cuaderno, lapicera y mate
 const g=grupo([-.4,0,.2],[0,.28,0]);add(caja(5,.1,3.5,.04),M(.08),[0,.05,0],[0,0,0],g);
 const hoja=k=>lienzo(900,1250,(x,w,h)=>{x.fillStyle='#fbfbfb';x.fillRect(0,0,w,h);x.fillStyle='#111';if(!k){x.fillRect(90,110,620,70);x.fillRect(90,205,430,70);x.fillStyle='#666';for(let i=0;i<20;i++)x.fillRect(90,350+i*40,i%6==5?380:700,13)}else{[.4,.7,.5,1,.8].forEach((v,i)=>{x.fillStyle=i==3?'#000':'#8a8a8a';x.fillRect(100+i*145,600-v*440,105,v*440)});x.fillStyle='#111';x.fillRect(90,606,740,10);x.fillStyle='#666';for(let i=0;i<12;i++)x.fillRect(90,690+i*40,i%5==4?300:700,13)}});
 const pag=(s,k)=>{const q=new T.PlaneGeometry(2.4,3.34,40,1);const a=q.attributes.position;for(let i=0;i<a.count;i++){const u=(a.getX(i)*s+1.2)/2.4;a.setZ(i,.22*Math.sin(Math.PI*Math.min(1,u*1.05))*(1-u*.55)+.02)}q.computeVertexNormals();add(q,hoja(k),[s*1.22,.12,0],[-Math.PI/2,0,0],g);for(let j=0;j<3;j++)add(caja(2.42,.03,3.36,.01),M(.6+.1*j),[s*1.21,.03+j*.03,0],[0,0,0],g)};pag(-1,0);pag(1,1);
 const l=grupo([1.1,.5,1.3],[0,.75,-.04]);add(cil(.085,.085,2.3),M(.06,.25,.3),[0,0,0],[0,0,Math.PI/2],l);add(new T.ConeGeometry(.085,.3,32),M(.8,.3,.6),[-1.3,0,0],[0,0,Math.PI/2],l);add(cil(.095,.095,.5),M(.7,.3,.6),[.9,0,0],[0,0,Math.PI/2],l);
 const m=grupo([2.55,0,-1.3]);add(torno([[0,0],[.45,0],[.72,.25],[.8,.65],[.68,1.05],[.52,1.3],[.5,1.34],[.44,1.3],[.44,1.15],[0,1.15]]),M(.2,.5),[0,0,0],[0,0,0],m);add(new T.TorusGeometry(.5,.07,20,64),M(.85,.25,.7),[0,1.32,0],[Math.PI/2,0,0],m);add(esf(.44),M(.45,1),[0,1.02,0],[0,0,0],m).scale.y=.55;add(tubo([[0,.9,0],[.35,1.7,0],[.62,2.3,0],[.95,2.45,0]],.055),M(.85,.25,.7),[0,0,0],[0,.5,0],m);
 return {c:[1.6,6.4,7],m:[.35,.45,-.1],f:39}},
clima(){ // paraguas y lluvia
 const g=grupo([0,.4,0],[.25,0,-.3]);const n=8;for(let i=0;i<n;i++){const q=new T.SphereGeometry(2.1,24,24,i*2*Math.PI/n,2*Math.PI/n,0,1.25);const a=q.attributes.position;for(let j=0;j<a.count;j++){const x=a.getX(j),z=a.getZ(j),t=Math.atan2(z,x),d=Math.hypot(x,z)/2.1;const e=Math.abs(Math.cos(n/2*t+0));a.setY(j,a.getY(j)*.78+d*d*.28*(1-e))}q.computeVertexNormals();add(q,M(i%2?.1:.92,.6),[0,0,0],[0,0,0],g)}
 add(cil(.05,.05,4),M(.5,.3,.5),[0,-.2,0],[0,0,0],g);add(new T.ConeGeometry(.07,.4,24),M(.1),[0,1.85,0],[0,0,0],g);add(new T.TorusGeometry(.3,.09,16,40,Math.PI),M(.1,.4),[.3,-2.2,0],[0,0,Math.PI],g);
 for(let i=0;i<46;i++){const x=Math.sin(i*12.9)*4.2,y=((i*.618)%1)*5.6-1.6,z=Math.cos(i*7.3)*1.6-1.2;if(Math.hypot(x-.5,y-1)<2.3)continue;add(new T.CapsuleGeometry(.035,.5,6,12),M(.12),[x,y,z],[0,0,-.3])}
 return {c:[0,.6,10.5],m:[.1,.75,0],f:33,piso:-9}},
seguridad(){ // martillo de juez
 const m=grupo([-.9,1.45,.1],[0,1.15,0]);m.rotation.set(0,1.15,0);m.rotation.order='YXZ';m.rotation.x=.16;add(cil(.62,.62,1.5),M(.18,.35),[0,0,0],[0,0,Math.PI/2],m);for(const s of[-1,1]){add(cil(.72,.72,.3),M(.3,.35),[s*.85,0,0],[0,0,Math.PI/2],m);add(cil(.64,.64,.08),M(.9,.3,.5),[s*.62,0,0],[0,0,Math.PI/2],m)}
 add(cil(.13,.18,3.8),M(.24,.35),[.0,-.15,2.0],[Math.PI/2,0,0],m);add(esf(.24),M(.3,.35),[0,-.15,3.9],[0,0,0],m);
 add(cil(1.35,1.5,.34),M(.15,.4),[-.9,.17,.1]);add(cil(1.15,1.2,.14),M(.6,.4),[-.9,.4,.1]);
 return {c:[1.2,4.4,8.4],m:[.45,.85,.6],f:33}},
economia(){ // monedas
 const pila=(x,z,n)=>{for(let i=0;i<n;i++){const p=[x+Math.sin(i*5+x)*.06,.1+i*.2,z+Math.cos(i*3+z)*.06];add(cil(.78,.78,.17),M(i%2?.75:.6,.35,.35),p);add(new T.TorusGeometry(.77,.035,10,64),M(.2),[p[0],p[1],p[2]],[Math.PI/2,0,0])}add(new T.TorusGeometry(.58,.03,10,64),M(.15),[x+Math.sin((n-1)*5+x)*.06,.19+(n-1)*.2,z+Math.cos((n-1)*3+z)*.06],[Math.PI/2,0,0])};
 pila(-2.1,0,4);pila(-.35,-.2,8);pila(1.4,-.3,13);
 const c=grupo([2.5,.8,1.3],[.05,-.5,.12]);add(cil(.8,.8,.17),M(.7,.35,.35),[0,0,0],[Math.PI/2,0,0],c);add(new T.PlaneGeometry(1.1,1.1),(()=>{const m=lienzo(300,300,x=>{x.fillStyle='#000';x.font='900 270px "Inter Tight",Arial';x.textAlign='center';x.fillText('$',150,245)});m.transparent=true;return m})(),[0,0,.1],[0,0,0],c);add(new T.TorusGeometry(.78,.05,10,64),M(.15),[0,0,.06],[0,0,0],c);
 return {c:[1.4,3.7,8.6],m:[.45,1.1,0],f:36}},
servicios(){ // lámpara
 const g=grupo([0,0,0],[.1,0,-.25]);const v=new T.MeshPhysicalMaterial({color:0xffffff,roughness:.05,transparent:true,opacity:.38,side:T.DoubleSide});add(torno([[.5,-1.5],[.56,-1.1],[.8,-.55],[1.25,.1],[1.5,.8],[1.4,1.5],[1,2.05],[.5,2.3],[0,2.36]]),v,[0,0,0],[0,0,0],g).castShadow=false;
 for(let i=0;i<5;i++)add(new T.TorusGeometry(.5,.1,16,64),M(.55,.3,.6),[0,-1.6-i*.17,0],[Math.PI/2+.06,0,0],g);add(cil(.46,.46,.95),M(.35,.3,.6),[0,-1.95,0],[0,0,0],g);add(torno([[0,-.45],[.15,-.45],[.42,0]]),M(.05),[0,-2.4,0],[0,0,0],g);
 add(cil(.05,.05,1.7),M(.1),[-.25,-.65,0],[0,0,.12],g);add(cil(.05,.05,1.7),M(.1),[.25,-.65,0],[0,0,-.12],g);
 const f=[];for(let i=0;i<=60;i++)f.push([-.35+i*.7/60,.25+Math.sin(i/60*Math.PI*9)*.28+.1,Math.cos(i/60*Math.PI*9)*.12]);add(tubo(f,.045),M(.02),[0,0,0],[0,0,0],g);
 for(let i=0;i<11;i++){const a=-.55+i*(Math.PI+1.1)/10;add(new T.CapsuleGeometry(.07,.55,8,16),M(.05),[Math.cos(a)*2.5+.25,Math.sin(a)*2.5+.75,-.4],[0,0,a-Math.PI/2])}
 return {c:[0,.3,11],m:[.1,.35,0],f:33,piso:-9}},
comunidad(){ // libros y manzana
 const libro=(y,w,d,h,t,r)=>{const g=grupo([0,y,0],[0,r,0]);add(caja(w,.07,d,.03),M(t),[0,h-.035,0],[0,0,0],g);add(caja(w,.07,d,.03),M(t),[0,.035,0],[0,0,0],g);add(caja(.09,h,d,.03),M(t),[-w/2+.04,h/2,0],[0,0,0],g);add(caja(w-.18,h-.12,d-.16,.01),M(.93,.95),[.0,h/2,0],[0,0,0],g);for(let k=1;k<5;k++)add(caja(w-.17,.012,d-.15,.004),M(.4),[0,h*k/5,0],[0,0,0],g)};
 libro(0,3.9,2.8,.62,.1,.12);libro(.62,3.5,2.6,.48,.5,-.14);libro(1.1,3.6,2.5,.56,.22,.2);
 const m=grupo([.1,1.66,.1]);add(torno([[0,.18],[.25,.06],[.55,.05],[.85,.4],[.98,.85],[.88,1.28],[.55,1.5],[.25,1.45],[0,1.25]]),M(.4,.25),[0,0,0],[0,0,0],m);add(tubo([[0,1.25,0],[.03,1.6,0],[.16,1.95,0]],.05),M(.05),[0,0,0],[0,0,0],m);const h=add(esf(.42),M(.12,.5),[.52,1.85,0],[0,0,.45],m);h.scale.set(1,.12,.45);
 return {c:[3,4.2,8],m:[0,1.55,0],f:33}},
politica(){ // urna
 add(caja(3,2.7,2.2,.05),M(.88,.7),[0,1.35,0]);add(caja(3.2,.22,2.4,.05),M(.15,.5),[0,2.75,0]);add(caja(1.5,.03,.16,.01),M(0),[0,2.875,0]);
 add(new T.PlaneGeometry(2.4,1.5),lienzo(800,500,(x,w,h)=>{x.fillStyle='#e0e0e0';x.fillRect(0,0,w,h);x.fillStyle='#000';x.font='900 190px "Inter Tight",Arial';x.textAlign='center';x.fillText('VOTO',w/2,h/2+70)}),[0,1.35,1.11]);
 const s=grupo([.0,3.35,0],[0,.0,.1]);add(caja(1.3,1.5,.05,.01),M(.97,.9),[0,0,0],[0,0,0],s);add(tubo([[-.62,.72,.04],[0,.15,.05],[.62,.72,.04]],.018),M(.1),[0,0,0],[0,0,0],s);
 return {c:[3.8,4.6,8],m:[0,1.85,0],f:33}},
};
window.hacer=async n=>{await document.fonts.load('900 100px "Inter Tight"');S=new T.Scene();const v=E[n]();S.add(new T.HemisphereLight(0xffffff,0x555555,1.1));const k=new T.DirectionalLight(0xffffff,3.4);k.position.set(-5,9,6);k.castShadow=true;k.shadow.mapSize.set(4096,4096);Object.assign(k.shadow.camera,{left:-7,right:7,top:7,bottom:-7});k.shadow.radius=6;k.shadow.bias=-.0006;k.shadow.normalBias=.02;S.add(k);const r=new T.DirectionalLight(0xffffff,1);r.position.set(6,3,-4);S.add(r);
 const p=new T.Mesh(new T.PlaneGeometry(60,60),new T.ShadowMaterial({opacity:.75}));p.rotation.x=-Math.PI/2;p.position.y=v.piso??0;p.receiveShadow=true;S.add(p);
 const c=new T.PerspectiveCamera(v.f,W/H,.1,100);c.position.set(...v.c);c.lookAt(...v.m);R.setClearColor(0,0);R.render(S,c);return R.domElement.toDataURL()};
window.nombres=Object.keys(E);window.listo=1;
