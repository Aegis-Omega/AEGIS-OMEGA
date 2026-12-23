// The river Una at night. Sky, water, falls, bank and bloom come unchanged from the owner's
// scene "Una noću". Here the fish is cut into pieces, one per check: a piece joins the fish
// when its check passes and goes out in the water when it fails.
export function createUna(cv, { pieces, still }) {
const gl=cv.getContext('webgl2',{antialias:false,alpha:false,powerPreference:'high-performance'});
if(!gl)return null;
const HDR=!!gl.getExtension('EXT_color_buffer_float');
const small=Math.min(innerWidth,innerHeight)<600;
let quality=1;
function prog(vs,fs){const p=gl.createProgram();for(const[t,s]of[[gl.VERTEX_SHADER,vs],[gl.FRAGMENT_SHADER,fs]]){const o=gl.createShader(t);gl.shaderSource(o,'#version 300 es\nprecision highp float;\n'+s);gl.compileShader(o);if(!gl.getShaderParameter(o,gl.COMPILE_STATUS))console.error(gl.getShaderInfoLog(o));gl.attachShader(p,o)}gl.linkProgram(p);if(!gl.getProgramParameter(p,gl.LINK_STATUS))console.error(gl.getProgramInfoLog(p));const u={};return{p,u:n=>n in u?u[n]:(u[n]=gl.getUniformLocation(p,n)),use(){gl.useProgram(p)}}}
const NOISE=`
float h21(vec2 p){p=fract(p*vec2(123.34,456.21));p+=dot(p,p+45.32);return fract(p.x*p.y);}
float vn(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(h21(i),h21(i+vec2(1,0)),f.x),mix(h21(i+vec2(0,1)),h21(i+1.),f.x),f.y);}
float fbm(vec2 p){float a=.5,s=0.;for(int i=0;i<5;i++){s+=a*vn(p);p=p*2.03+7.1;a*=.5;}return s;}
const vec3 MOON=normalize(vec3(.14,.235,-1.));`;
const QUAD=`out vec2 v;void main(){vec2 p=vec2((gl_VertexID<<1)&2,gl_VertexID&2);v=p;gl_Position=vec4(p*2.-1.,0,1);}`;
/* sky, mountains, forest, tufa falls, water */
const scene=prog(QUAD,NOISE+`
in vec2 v;out vec4 o;
uniform vec3 eye,R,U,F,glow;uniform vec2 tanF;uniform float T;uniform sampler2D refl;uniform vec4 rip[8];
const float WZ=-26.;
vec3 sky(vec3 d){
  float y=max(d.y,0.);
  vec3 c=mix(vec3(.030,.085,.115),vec3(.004,.010,.028),pow(y,.42));
  float m=dot(d,MOON);
  c+=vec3(.10,.19,.21)*pow(max(m,0.),10.)+vec3(.25,.32,.33)*pow(max(m,0.),300.);
  // milky way
  vec3 n=normalize(vec3(.75,.55,.36));float band=exp(-pow(dot(d,n)*4.2,2.));
  vec2 q=vec2(atan(d.x,-d.z),d.y)*3.;
  float cl=fbm(q*2.+fbm(q*3.));
  c+=band*smoothstep(.35,.8,cl)*vec3(.05,.065,.095);
  // stars
  for(int k=0;k<2;k++){vec3 p=d*(k==0?150.:320.);vec3 id=floor(p);
    float h=h21(id.xy+id.z*17.3);
    if(h>.982-band*.012){vec3 j=vec3(h21(id.xz),h21(id.yz),h21(id.yx))*.6+.2;
      float s=smoothstep(.45,0.,length(fract(p)-j));
      float tw=.7+.3*sin(T*(1.+h*3.)+h*80.);
      c+=s*tw*mix(vec3(.6,.75,1.),vec3(1.,.82,.6),h21(id.xy*1.7))*(k==0?1.4:.6)*smoothstep(0.,.12,d.y);}}
  // haze and clouds
  float cw=fbm(vec2(d.x*3./(y+.25)+T*.006,d.y*11.));
  c+=smoothstep(.55,.85,cw)*smoothstep(.5,.08,y)*vec3(.018,.045,.055)*(1.+3.*pow(max(m,0.),6.));
  // moon
  float r=acos(clamp(m,-1.,1.))/.030;
  if(r<1.){vec3 a=normalize(cross(MOON,vec3(0,1,0))),b=cross(a,MOON);vec2 mp=vec2(dot(d,a),dot(d,b))/.030;
    float tex=fbm(mp*2.6+3.);
    vec3 mc=vec3(1.9,1.95,1.8)*(.62+.55*smoothstep(.3,.7,tex))*(.75+.25*sqrt(1.-r*r));
    c=mix(c,mc,smoothstep(1.,.94,r));}
  return c;
}
float ridge(float a,float base,float amp,float f){return base+amp*(fbm(vec2(a*f,f))-.5);}
// everything above the water, seen from ro along rd
vec3 world(vec3 ro,vec3 rd){
  float az=atan(rd.x,-rd.z),el=rd.y/length(rd.xz);
  vec3 c=sky(rd);
  float m1=ridge(az,.155,.17,2.3)-.035*exp(-pow((az-.23)*4.,2.));
  c=mix(c,vec3(.012,.032,.048),smoothstep(m1+.002,m1-.002,el));
  float m2=ridge(az+4.,.095,.11,3.7);
  c=mix(c,vec3(.007,.022,.031),smoothstep(m2+.002,m2-.002,el));
  // fir trees
  float cell=az*85.,fx=fract(cell)-.5,hh=h21(vec2(floor(cell),3.));
  float tree=ridge(az+9.,.062,.06,6.)+(1.-abs(fx)*2.)*(.014+.022*hh);
  c=mix(c,vec3(.003,.011,.014),smoothstep(tree+.0015,tree-.0015,el));
  c+=vec3(.015,.045,.055)*exp(-abs(el-.02)*38.);
  // tufa falls on the plane z=WZ
  float t=(WZ-ro.z)/rd.z;
  if(t>0.){vec3 p=ro+rd*t;float x=p.x;
    float top=3.1+1.5*(fbm(vec2(x*.16,2.))-.5)+.35*vn(vec2(x*1.3,4.));
    top*=smoothstep(27.,13.,abs(x));
    if(p.y<top&&p.y>-.05){
      float warp=fbm(vec2(x*.45,p.y*.5))*1.1;
      float lv=(p.y+warp*.7)/.82,id=floor(lv),fr=fract(lv);
      float gate=smoothstep(.34,.56,fbm(vec2(x*.75+id*5.3,id*1.7)));
      vec3 rock=mix(vec3(.006,.016,.017),vec3(.030,.052,.045),fbm(vec2(x*3.,p.y*6.)))*(.35+.9*fr);
      float streak=vn(vec2(x*11.+vn(vec2(x*3.,p.y*2.))*2.,p.y*2.6+T*3.4));
      float streak2=vn(vec2(x*27.,p.y*5.+T*5.5));
      float water=gate*(.22+.78*smoothstep(.25,.95,streak*.65+streak2*.45))*(.45+.55*fr);
      water+=gate*smoothstep(.86,1.,fr)*.7;
      water=max(water,smoothstep(.55,.0,p.y+.25*vn(vec2(x*4.-T,p.y*5.+T*2.)))*.85*smoothstep(.3,.6,vn(vec2(x*.8,9.))));
      float lit=.55+.75*exp(-pow((x-6.)*.11,2.));
      vec3 wc=mix(vec3(.05,.21,.22),vec3(.55,.76,.74),water)*lit;
      c=mix(rock,wc,clamp(water*1.15,0.,1.));
      c+=vec3(.012,.035,.028)*smoothstep(.55,.8,fbm(vec2(x*2.,p.y*3.)))*(1.-water);
    }
    // bushes at the edges
    float bush=top+(fbm(vec2(x*1.1,7.))-.42)*1.6*smoothstep(.42,.62,fbm(vec2(x*.33,1.)));
    if(p.y<bush&&p.y>top-.25)c=vec3(.003,.012,.012)+vec3(.01,.03,.028)*smoothstep(bush-.18,bush,p.y);
    c+=vec3(.05,.13,.14)*exp(-max(p.y,0.)*1.5)*(.55+.45*fbm(vec2(x*.6-T*.12,p.y*1.5-T*.25)))*smoothstep(24.,9.,abs(x));
  }
  return c;
}
void main(){
  vec2 n=v*2.-1.;
  vec3 rd=normalize(F+R*n.x*tanF.x+U*n.y*tanF.y);
  vec3 col;
  float tw=rd.y<0.?-eye.y/rd.y:-1.;
  vec3 p=eye+rd*tw;
  if(tw>0.&&p.z>WZ){
    vec2 g=vec2(0);
    for(int i=0;i<6;i++){float fi=float(i);float a=fi*2.4+.6;vec2 d=vec2(cos(a)*.6,sin(a));
      float f=.9*pow(1.45,fi);float ph=dot(d,p.xz)*f+T*(1.1+fi*.33)+vn(p.xz*.7+fi)*2.5;
      g+=d*cos(ph)*.022*pow(.83,fi)*exp(-tw*f*.006);}
    float foam=smoothstep(3.5,0.,p.z-WZ);
    g+=(vec2(vn(p.xz*5.+T*2.),vn(p.xz*5.-T*2.3))-.5)*(.02+.25*foam);
    for(int i=0;i<8;i++){float age=T-rip[i].z;if(age<0.||age>5.)continue;
      vec2 q=p.xz-rip[i].xy;float r=length(q);float x=r-age*2.3;
      g+=q/max(r,.001)*sin(x*9.)*exp(-x*x*2.2)*exp(-age*.8)*.17*rip[i].w;}
    vec3 nn=normalize(vec3(-g.x,1.,-g.y));
    vec3 r=reflect(rd,nn);r.y=abs(r.y);
    float fr=.06+.94*pow(1.-max(dot(-rd,nn),0.),4.);
    vec3 deep=vec3(.001,.016,.021)+vec3(0,.018,.017)*vn(p.xz*.25);
    col=mix(deep,world(p,r),clamp(fr+.22,0.,1.));
    col+=texture(refl,v+g*vec2(.45,.9)).rgb*.55;
    float spec=pow(max(dot(r,MOON),0.),900.);
    col+=vec3(1.3,1.4,1.25)*spec+vec3(.10,.17,.17)*pow(max(dot(r,MOON),0.),60.);
    col+=vec3(.12,.24,.24)*foam*foam*smoothstep(.35,.8,fbm(p.xz*2.5+vec2(0,-T*1.6)));
    col+=glow*.05*exp(-dot(p.xz,p.xz)*.07);
  } else col=world(eye,rd);
  float dim=mix(.5,.85,smoothstep(.35,.9,dot(rd,MOON)*dot(rd,MOON)*dot(rd,MOON)));
  o=vec4(col*dim,1);
}`);

/* the fish and the loose lights */
const pts=prog(NOISE+`
layout(location=0)in vec4 a;layout(location=1)in vec4 ac;layout(location=4)in vec3 s;layout(location=5)in float id;
uniform mat4 VP;uniform float T,px,mirror,life,leap,flash;uniform vec2 pc[${pieces}];out vec3 col;
vec3 live(vec3 q){
  float w=smoothstep(2.4,-3.4,q.x);q.z+=sin(q.x*1.35-T*2.6)*.55*w*life;q.y+=(sin(T*1.1)*.16+sin(q.x*.7-T*1.3)*.06)*life;
  float r=mix(-.16,0.,life);if(leap>0.)r+=cos(3.14159*leap)*.62*sin(3.14159*leap);
  q.y-=3.15;q.xy=mat2(cos(r),sin(r),-sin(r),cos(r))*q.xy;q.y+=3.15-.35*(1.-life)+sin(3.14159*leap)*1.7;return q;
}
// before its check has run, a light drifts low over the river
vec3 loose(){return vec3((s.x-.5)*19.+sin(T*.31+s.y*20.)*1.1,.12+s.y*s.y*3.4+sin(T*.6+s.z*20.)*.22,(s.z-.68)*17.+cos(T*.23+s.x*30.));}
void main(){
  vec2 st=pc[int(id+.5)];float t=T-st.x,k=st.y;
  float e=smoothstep(0.,1.,clamp((t-s.x*.45)/.95,0.,1.)),glow=1.,ember=0.;
  vec3 home=live(a.xyz),q;
  if(k<.5){q=loose();glow=.17+.45*pow(max(sin(T*(.5+s.y)+s.x*70.),0.),6.);e=0.;}
  else if(k<1.5)q=mix(loose(),home,e);
  else if(k<2.5){float f=max(t-1.35-s.y*.35,0.);q=mix(loose(),home,e);q.x+=(s.x-.5)*f*.9;q.z+=(s.z-.5)*f*1.4;q.y-=2.3*f*f;ember=smoothstep(1.05,1.5,t);glow=mix(1.,.8,ember)*smoothstep(.0,.5,q.y);q.y=max(q.y,0.);}
  else if(k<3.5){q=home;e=1.;glow=1.+1.3*exp(-t*3.2);}
  else {q=mix(vec3(home.x+(s.x-.5)*2.4,0.,home.z+(s.z-.5)*3.),home,e);glow=.25+.75*e;}
  float sw=sin(3.14159*e);float an=s.y*6.283+T*.8+q.y;
  q+=vec3(cos(an),sin(an*1.3)*.7,sin(an))*sw*(.25+s.z*.8);
  q+=vec3(sin(T*1.7+s.y*40.),cos(T*1.3+s.z*50.),sin(T*1.1+s.x*60.))*.018;
  if(mirror>.5)q.y=-q.y;
  gl_Position=VP*vec4(q,1);
  float spark=pow(.5+.5*sin(T*(1.5+s.y*3.)+s.x*90.),14.),big=s.y>.985?2.6:1.;
  gl_PointSize=clamp(px*(.038+.032*s.z)*big*(1.+spark)/gl_Position.w,1.,40.);
  vec3 c=k<.5?vec3(.55,.85,.80):mix(vec3(.55,.85,.80),ac.rgb,e);
  c=mix(c,vec3(.55,.16,.04),ember);
  col=c*(.34+spark*1.7+sw*.8+flash)*(big>1.?1.5:1.)*glow;
  if(glow<.004)gl_Position=vec4(2,2,2,1);
}`,`in vec3 col;out vec4 o;uniform float gain;
void main(){vec2 p=gl_PointCoord*2.-1.;float d=dot(p,p);if(d>1.)discard;o=vec4(col*gain*(exp(-d*5.)-.0067),1);}`);

/* fireflies and mist */
const amb=prog(`
layout(location=4)in vec3 s;uniform mat4 VP;uniform float T,px,mist;out vec3 col;
void main(){vec3 q;float sz;
  if(mist>.5){float l=fract(T*(.05+s.z*.07)+s.y);q=vec3((s.x-.5)*30.+sin(T*.2+s.y*30.),l*l*2.8+.1,-25.2+s.z*3.);sz=.7+l*2.2;col=vec3(.10,.20,.21)*.16*sin(3.14159*l);}
  else{q=vec3((s.x-.5)*20.+sin(T*.31+s.y*20.)*1.2,.25+s.y*s.y*3.6+sin(T*.7+s.z*20.)*.35,(s.z-.62)*16.+cos(T*.23+s.x*30.));
    float b=pow(max(sin(T*(.8+s.y)+s.x*70.),0.),3.);sz=.09;col=vec3(.9,1.,.35)*b*1.6;}
  gl_Position=VP*vec4(q,1);gl_PointSize=min(px*sz/max(gl_Position.w,.1),500.);}`,
`in vec3 col;out vec4 o;void main(){vec2 p=gl_PointCoord*2.-1.;float d=dot(p,p);if(d>1.)discard;o=vec4(col*(exp(-d*4.)-.018),1);}`);

/* rocks and the stećak, a medieval tombstone of this region */
const mesh=prog(`
layout(location=0)in vec3 p;layout(location=1)in vec3 n;layout(location=2)in float m;uniform mat4 VP;uniform float mirror;out vec3 wp,nn;out float mt;
void main(){wp=p;nn=n;mt=m;vec3 q=p;if(mirror>.5)q.y=-q.y;gl_Position=VP*vec4(q,1);}`,
NOISE+`in vec3 wp,nn;in float mt;out vec4 o;uniform vec3 eye,glow;uniform float gain;
void main(){
  vec3 n=normalize(nn);vec3 V=normalize(eye-wp);
  float g=fbm(wp.xy*6.+wp.z*3.),g2=fbm(wp.zy*17.+wp.x*11.);
  vec3 al=mt>.5?mix(vec3(.16,.19,.18),vec3(.42,.43,.38),g)*(.7+.6*g2):mix(vec3(.012,.035,.025),vec3(.07,.12,.075),g*g2*2.);
  if(mt>1.5){ // carved border, crescent and rosette
    vec2 u=vec2(wp.x+3.9,wp.y-.78);
    float cres=step(length(u-vec2(-.36,0)),.17)*(1.-step(length(u-vec2(-.30,.04)),.15));
    float r=length(u-vec2(.33,0));float a=atan(u.y,u.x-.33);
    float ros=step(r,.19)*step(.3,abs(sin(a*3.)))*step(.04,r)+step(abs(r-.22),.015);
    float border=step(abs(abs(u.y)-.30),.022)*step(abs(u.x),.78)+step(abs(u.y-.30),.06)*step(.55,sin(u.x*38.))*step(abs(u.x),.75);
    al*=1.-.72*clamp(cres+ros+border,0.,1.);}
  al=mix(al,vec3(.04,.11,.06),smoothstep(.55,.75,g)*smoothstep(.3,.9,n.y));
  vec3 L=normalize(vec3(.55,.55,.45));
  vec3 c=al*(vec3(.55,.75,.85)*max(dot(n,L),0.)*1.3+vec3(.05,.10,.13)*(n.y*.5+.8));
  c+=vec3(.20,.40,.44)*pow(1.-max(dot(n,V),0.),3.)*max(dot(n,MOON)+.6,0.)*.55;
  vec3 gd=vec3(0,3,0)-wp;c+=al*glow*max(dot(n,normalize(gd)),0.)*14./(4.+dot(gd,gd));
  o=vec4(c*gain,1);
}`);
const md=[];
function tri(a,b,c,m,sm){const u=b.map((x,i)=>x-a[i]),w=c.map((x,i)=>x-a[i]);let n=[u[1]*w[2]-u[2]*w[1],u[2]*w[0]-u[0]*w[2],u[0]*w[1]-u[1]*w[0]];const l=Math.hypot(...n)||1;n=n.map(x=>x/l);for(const q of[a,b,c])md.push(...q,...n,m)}
const quad=(a,b,c,d,m)=>{tri(a,b,c,m);tri(a,c,d,m)};
function rock(cx,cz,rx,ry,rz,seed){const N=30,K=12,P=(i,j)=>{const a=i/N*6.2832,e=j/K*1.5708-.12,k=1+.14*Math.sin(a*3+seed)+.06*Math.sin(a*7+seed*2+j*.7)+.03*Math.sin(i*5.3+j*3.1+seed);return[cx+Math.cos(a)*Math.cos(e)*rx*k,Math.sin(e)*ry*k,cz+Math.sin(a)*Math.cos(e)*rz*k]};
  for(let i=0;i<N;i++)for(let j=0;j<K;j++){tri(P(i,j),P(i,j+1),P(i+1,j+1),0);tri(P(i,j),P(i+1,j+1),P(i+1,j),0)}}
rock(-3.9,-3.2,2.1,.42,1.4,1);rock(-5.6,-2.4,1,.7,.8,4);rock(5.6,-5,1.5,.6,1,7);rock(6.8,-4.3,.8,.9,.7,2);
(()=>{const cx=-3.9,cz=-3.2,y0=.32,y1=1.14,y2=1.62,w=.82,d=.40,t=.93;
  const V=(sx,y,sz,k)=>[cx+sx*w*k,y,cz+sz*d*k];
  quad(V(-1,y0,1,.96),V(1,y0,1,.96),V(1,y1,1,1.03),V(-1,y1,1,1.03),2);
  quad(V(1,y0,-1,.96),V(-1,y0,-1,.96),V(-1,y1,-1,1.03),V(1,y1,-1,1.03),1);
  quad(V(1,y0,1,.96),V(1,y0,-1,.96),V(1,y1,-1,1.03),V(1,y1,1,1.03),1);
  quad(V(-1,y0,-1,.96),V(-1,y0,1,.96),V(-1,y1,1,1.03),V(-1,y1,-1,1.03),1);
  const rA=[cx-w*t,y2,cz],rB=[cx+w*t,y2,cz];
  quad(V(-1,y1,1,1.03),V(1,y1,1,1.03),rB,rA,1);quad(V(1,y1,-1,1.03),V(-1,y1,-1,1.03),rA,rB,1);
  tri(V(1,y1,1,1.03),V(1,y1,-1,1.03),rB,1);tri(V(-1,y1,-1,1.03),V(-1,y1,1,1.03),rA,1);
})();
const meshN=md.length/7;
const mvao=gl.createVertexArray();gl.bindVertexArray(mvao);
gl.bindBuffer(gl.ARRAY_BUFFER,gl.createBuffer());gl.bufferData(gl.ARRAY_BUFFER,new Float32Array(md),gl.STATIC_DRAW);
[[0,3,0],[1,3,12],[2,1,24]].forEach(([l,n,off])=>{gl.enableVertexAttribArray(l);gl.vertexAttribPointer(l,n,gl.FLOAT,false,28,off)});

/* the fish: drawn in parts, then turned into points */
const CW=512,CH=384,tc=document.createElement('canvas');tc.width=CW;tc.height=CH;
const g=tc.getContext('2d',{willReadFrequently:true});
let seed=7;const rnd=()=>(seed=(seed*16807)%2147483647)/2147483647;
const P=d=>{g.fill(new Path2D(d))};
const S=(d,w)=>{g.lineWidth=w;g.lineCap=g.lineJoin='round';g.stroke(new Path2D(d))};
const E=(x,y,rx,ry,r=0)=>{g.beginPath();g.ellipse(x,y,rx,ry,r,0,7);g.fill()};
const C=(a,b,t)=>a.map((x,i)=>x+(b[i]-x)*Math.min(1,Math.max(0,t)));
const fishBody='M448 188C420 148 340 132 270 140C200 148 140 170 96 188C140 208 195 240 270 246C350 250 425 224 448 188Z';
const parts=[ // mladica
  {d:()=>P(fishBody),c:(x,y)=>{let k=C([.10,.62,.55],[1,.56,.34],(y-168)/34);if(y>212)k=C(k,[.9,.95,.9],(y-212)/20);if(y<212&&y>150&&rnd()<.05)k=[1,.92,.7];return k},th:.75,w:1},
  {d:()=>{P('M108 188C80 170 62 140 36 122C50 160 62 176 70 188C62 202 50 220 34 260C66 240 82 210 108 188Z');P('M240 144C255 108 285 96 312 100C300 118 300 130 305 139Z');P('M180 160C185 140 200 138 212 150Z');P('M200 234C190 262 175 274 160 276C170 256 172 240 178 224Z');P('M330 242C325 270 305 290 285 296C295 275 298 258 300 244Z')},c:()=>[1,.42,.22],th:.07,w:1.2},
  {d:()=>{S('M366 152C348 180 348 208 366 233',4);S('M446 189C425 198 405 200 388 196',3);g.beginPath();g.arc(408,174,9,0,7);g.lineWidth=4;g.stroke()},c:()=>[1,.95,.75],th:.9,w:3,front:true},
 ];
const N=small?30000:60000;
const items=parts.map(p=>{g.clearRect(0,0,CW,CH);g.fillStyle=g.strokeStyle='#fff';p.d();
  const im=g.getImageData(0,0,CW,CH).data,dist=new Float32Array(CW*CH),list=[];
  for(let i=0;i<CW*CH;i++)dist[i]=im[i*4+3]>120?999:0;
  for(let y=1;y<CH-1;y++)for(let x=1;x<CW-1;x++){const i=y*CW+x;if(dist[i])dist[i]=Math.min(dist[i],dist[i-1]+1,dist[i-CW]+1,dist[i-CW-1]+1.41,dist[i-CW+1]+1.41)}
  for(let y=CH-2;y>0;y--)for(let x=CW-2;x>0;x--){const i=y*CW+x;if(dist[i]){dist[i]=Math.min(dist[i],dist[i+1]+1,dist[i+CW]+1,dist[i+CW+1]+1.41,dist[i+CW-1]+1.41);list.push(i)}}
  const edge=list.filter(i=>dist[i]<2.2);
  return{p,dist,list,edge,score:list.length*p.w+edge.length*3}});
const total=items.reduce((n,i)=>n+i.score,0),out=[];
items.forEach((it,k)=>{let n=k===items.length-1?N-out.length:Math.round(N*it.score/total);
  const pe=it.edge.length*3/it.score,p=it.p;
  while(n-->0){const e=rnd()<pe,arr=e?it.edge:it.list,i=arr[(rnd()*arr.length)|0],px=i%CW+rnd()-.5,py=((i/CW)|0)+rnd()-.5;
    const d=Math.min(it.dist[i],40),depth=Math.sqrt(d*(80-d))/64*p.th;
    let z=(rnd()<.5?-1:1)*depth*(rnd()<.75?1:rnd()),col=p.c(px,py);
    if(p.front)z=(rnd()<.5?-1:1)*(p.th*.62+rnd()*.03);
    if(e)col=col.map(c=>c*1.55+.08);
    out.push([(px-256)/62,(192-py)/62+3.15,z,0,...col])}});
/* pieces of about equal size, numbered from tail to head */
const heads=[];for(let gap=.8;heads.length<pieces;gap*=.96)for(let i=0;i<900&&heads.length<pieces;i++){const o=out[(rnd()*N)|0];if(heads.every(h=>Math.hypot(h[0]-o[0],h[1]-o[1])>gap))heads.push([o[0],o[1]])}
heads.sort((p,q)=>p[0]-q[0]);
const pd=new Float32Array(N*7),idd=new Float32Array(N);
out.forEach((o,i)=>{pd.set(o,i*7);let best=9;heads.forEach((h,j)=>{const d=Math.hypot(h[0]-o[0],h[1]-o[1]);if(d<best){best=d;idd[i]=j}})});
const buf=d=>{const b=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,b);gl.bufferData(gl.ARRAY_BUFFER,d,gl.STATIC_DRAW);return b};
const attr=(l,n,stride,off)=>{gl.enableVertexAttribArray(l);gl.vertexAttribPointer(l,n,gl.FLOAT,false,stride,off)};
const pvao=gl.createVertexArray();gl.bindVertexArray(pvao);
buf(pd);attr(0,4,28,0);attr(1,3,28,16);
const sb=buf(new Float32Array(N*3).map(()=>rnd()));attr(4,3,0,0);
buf(idd);attr(5,1,0,0);
const avao=gl.createVertexArray();gl.bindVertexArray(avao);gl.bindBuffer(gl.ARRAY_BUFFER,sb);attr(4,3,0,0);
const evao=gl.createVertexArray();

/* render targets and bloom */
function target(w,h,depth){const t=gl.createTexture();gl.bindTexture(gl.TEXTURE_2D,t);
  gl.texImage2D(gl.TEXTURE_2D,0,HDR?gl.RGBA16F:gl.RGBA8,w,h,0,gl.RGBA,HDR?gl.HALF_FLOAT:gl.UNSIGNED_BYTE,null);
  for(const[k,x]of[['MIN_FILTER','LINEAR'],['MAG_FILTER','LINEAR'],['WRAP_S','CLAMP_TO_EDGE'],['WRAP_T','CLAMP_TO_EDGE']])gl.texParameteri(gl.TEXTURE_2D,gl['TEXTURE_'+k],gl[x]);
  const f=gl.createFramebuffer();gl.bindFramebuffer(gl.FRAMEBUFFER,f);gl.framebufferTexture2D(gl.FRAMEBUFFER,gl.COLOR_ATTACHMENT0,gl.TEXTURE_2D,t,0);
  let r;if(depth){r=gl.createRenderbuffer();gl.bindRenderbuffer(gl.RENDERBUFFER,r);gl.renderbufferStorage(gl.RENDERBUFFER,gl.DEPTH_COMPONENT16,w,h);gl.framebufferRenderbuffer(gl.FRAMEBUFFER,gl.DEPTH_ATTACHMENT,gl.RENDERBUFFER,r)}
  return{t,f,r,w,h}}
let main,rf,mips=[],W=0,H=0;
function resize(){const dpr=Math.min(devicePixelRatio||1,small?1.6:1.5)*quality;const w=Math.round(cv.clientWidth*dpr),h=Math.round(cv.clientHeight*dpr);if(w===W&&h===H||!w||!h)return;W=cv.width=w;H=cv.height=h;
  for(const o of[main,rf,...mips])if(o){gl.deleteTexture(o.t);gl.deleteFramebuffer(o.f);o.r&&gl.deleteRenderbuffer(o.r)}
  main=target(w,h,true);rf=target(w>>1,h>>1,true);mips=[];let a=w>>1,b=h>>1;for(let i=0;i<6&&a>4&&b>4;i++){mips.push(target(a,b));a>>=1;b>>=1}}
const down=prog(QUAD,`in vec2 v;out vec4 o;uniform sampler2D s;uniform vec2 px;uniform float th;
void main(){vec3 c=texture(s,v).rgb*.25;for(int i=0;i<4;i++){vec2 d=vec2(i&1,i>>1)*2.-1.;c+=texture(s,v+d*px).rgb*.1875;}
if(th>0.){float l=max(c.r,max(c.g,c.b));c*=max(l-th,0.)/max(l,1e-4);}o=vec4(min(c,vec3(20)),1);}`);
const up=prog(QUAD,`in vec2 v;out vec4 o;uniform sampler2D s;uniform vec2 px;
void main(){vec3 c=vec3(0);for(int x=-1;x<=1;x++)for(int y=-1;y<=1;y++)c+=texture(s,v+vec2(x,y)*px).rgb*float((2-abs(x))*(2-abs(y)))/16.;o=vec4(c*.82,1);}`);
const comp=prog(QUAD,`in vec2 v;out vec4 o;uniform sampler2D s,bl;uniform float T,fade;
void main(){vec2 q=v-.5;vec2 ca=q*dot(q,q)*.004;
vec3 c=vec3(texture(s,v-ca).r,texture(s,v).g,texture(s,v+ca).b);
c+=texture(bl,v).rgb*.5;
c=(c*(2.51*c+.03))/(c*(2.43*c+.59)+.14);
c=pow(clamp(c,0.,1.),vec3(.4545*1.04));
c*=1.-.5*dot(q,q)*1.3;
c+=(fract(sin(dot(v*913.1+fract(T),vec2(12.9898,78.233)))*43758.5453)-.5)/120.;
o=vec4(c*fade,1);}`);

/* camera */
let yaw=0,pitch=.07,tyaw=0,tpitch=.07,eye,R,U,Fw,tanF,VP;
const sub=(a,b)=>a.map((x,i)=>x-b[i]),dot=(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2];
const norm=a=>{const l=Math.hypot(...a);return a.map(x=>x/l)},cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]];
function camera(t){
  const asp=W/H,ty=Math.tan(.41),dist=Math.max(13.5,3.9/(ty*asp)),y=yaw+(still?0:Math.sin(t*.09)*.07),tg=[0,asp<1?1.1:1.75,0];
  eye=[Math.sin(y)*Math.cos(pitch)*dist,tg[1]+Math.sin(pitch)*dist,Math.cos(y)*Math.cos(pitch)*dist];eye[1]=Math.max(eye[1],.7);
  Fw=norm(sub(tg,eye));R=norm(cross(Fw,[0,1,0]));U=cross(R,Fw);tanF=[ty*asp,ty];
  const n=.1,f=200,a=1/tanF[0],b=1/tanF[1],A=(f+n)/(n-f),B=2*f*n/(n-f),z=Fw.map(x=>-x);
  VP=new Float32Array([a*R[0],b*U[0],A*z[0],-z[0], a*R[1],b*U[1],A*z[1],-z[1], a*R[2],b*U[2],A*z[2],-z[2],
    -a*dot(R,eye),-b*dot(U,eye),-A*dot(z,eye)+B,dot(z,eye)]);
}
const rip=new Float32Array(32).fill(-100);let ri=0;
const ripple=(x,z,s)=>{rip.set([x,z,now,s],ri*4);ri=(ri+1)%8};

/* state: per piece [time of its last event, what happened] */
const state=new Float32Array(pieces*2),falls=[];
let now=0,last=0,start=0,drop=0,raf=0,moving=!still,life=0,tlife=0,leap=0,flash=0,ema=.016,slow=0;
const settled=-100;
function draw(){
  resize();if(!main)return;camera(now);
  const glow=[.5,.8,.6].map(c=>c*(1+flash*2));
  const drawPts=(mirror,h,gain)=>{pts.use();gl.uniformMatrix4fv(pts.u('VP'),false,VP);gl.uniform1f(pts.u('T'),now);gl.uniform1f(pts.u('px'),h/(2*tanF[1]));
    gl.uniform1f(pts.u('life'),life);gl.uniform1f(pts.u('leap'),leap);gl.uniform1f(pts.u('flash'),flash);gl.uniform2fv(pts.u('pc[0]'),state);
    gl.uniform1f(pts.u('mirror'),mirror);gl.uniform1f(pts.u('gain'),gain);gl.bindVertexArray(pvao);gl.drawArrays(gl.POINTS,0,N)};
  const drawMesh=(mirror,gain)=>{mesh.use();gl.uniformMatrix4fv(mesh.u('VP'),false,VP);gl.uniform1f(mesh.u('mirror'),mirror);gl.uniform1f(mesh.u('gain'),gain);
    gl.uniform3fv(mesh.u('eye'),eye);gl.uniform3fv(mesh.u('glow'),glow.map(c=>c*.12));gl.bindVertexArray(mvao);gl.drawArrays(gl.TRIANGLES,0,meshN)};
  /* reflection */
  gl.activeTexture(gl.TEXTURE0);gl.bindTexture(gl.TEXTURE_2D,null);
  gl.bindFramebuffer(gl.FRAMEBUFFER,rf.f);gl.viewport(0,0,rf.w,rf.h);gl.clearColor(0,0,0,1);gl.depthMask(true);gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);
  gl.enable(gl.DEPTH_TEST);gl.disable(gl.BLEND);drawMesh(1,.55);
  gl.depthMask(false);gl.enable(gl.BLEND);gl.blendFunc(gl.ONE,gl.ONE);drawPts(1,rf.h,.4);gl.depthMask(true);
  /* picture */
  gl.bindFramebuffer(gl.FRAMEBUFFER,main.f);gl.viewport(0,0,W,H);gl.disable(gl.BLEND);gl.disable(gl.DEPTH_TEST);gl.clear(gl.DEPTH_BUFFER_BIT);
  scene.use();gl.bindTexture(gl.TEXTURE_2D,rf.t);gl.uniform1i(scene.u('refl'),0);
  gl.uniform3fv(scene.u('eye'),eye);gl.uniform3fv(scene.u('R'),R);gl.uniform3fv(scene.u('U'),U);gl.uniform3fv(scene.u('F'),Fw);gl.uniform2fv(scene.u('tanF'),tanF);
  gl.uniform1f(scene.u('T'),now);gl.uniform4fv(scene.u('rip'),rip);gl.uniform3fv(scene.u('glow'),glow);gl.bindVertexArray(evao);gl.drawArrays(gl.TRIANGLES,0,3);
  gl.enable(gl.DEPTH_TEST);drawMesh(0,1);
  gl.depthMask(false);gl.enable(gl.BLEND);gl.blendFunc(gl.ONE,gl.ONE);
  amb.use();gl.uniformMatrix4fv(amb.u('VP'),false,VP);gl.uniform1f(amb.u('T'),now);gl.uniform1f(amb.u('px'),H/(2*tanF[1]));gl.bindVertexArray(avao);
  gl.uniform1f(amb.u('mist'),1);gl.drawArrays(gl.POINTS,0,500);
  drawPts(0,H,small?.26:.19);
  gl.depthMask(true);gl.disable(gl.DEPTH_TEST);gl.disable(gl.BLEND);gl.bindVertexArray(evao);
  /* bloom */
  down.use();gl.uniform1i(down.u('s'),0);let src=main;
  mips.forEach((m,i)=>{gl.bindFramebuffer(gl.FRAMEBUFFER,m.f);gl.viewport(0,0,m.w,m.h);gl.bindTexture(gl.TEXTURE_2D,src.t);gl.uniform2f(down.u('px'),1/src.w,1/src.h);gl.uniform1f(down.u('th'),i?0:.62);gl.drawArrays(gl.TRIANGLES,0,3);src=m});
  up.use();gl.uniform1i(up.u('s'),0);gl.enable(gl.BLEND);
  for(let i=mips.length-1;i>0;i--){const m=mips[i],d=mips[i-1];gl.bindFramebuffer(gl.FRAMEBUFFER,d.f);gl.viewport(0,0,d.w,d.h);gl.bindTexture(gl.TEXTURE_2D,m.t);gl.uniform2f(up.u('px'),1/m.w,1/m.h);gl.drawArrays(gl.TRIANGLES,0,3)}
  gl.disable(gl.BLEND);
  gl.bindFramebuffer(gl.FRAMEBUFFER,null);gl.viewport(0,0,W,H);comp.use();gl.bindTexture(gl.TEXTURE_2D,main.t);gl.uniform1i(comp.u('s'),0);
  gl.activeTexture(gl.TEXTURE1);gl.bindTexture(gl.TEXTURE_2D,mips[0].t);gl.uniform1i(comp.u('bl'),1);gl.uniform1f(comp.u('T'),now);
  gl.uniform1f(comp.u('fade'),still?1:Math.min(1,.15+(performance.now()-start)/1600));gl.drawArrays(gl.TRIANGLES,0,3);
  gl.bindTexture(gl.TEXTURE_2D,null);gl.activeTexture(gl.TEXTURE0);
}
function advance(dt){
  now+=dt;const k=1-Math.exp(-dt*5);yaw+=(tyaw-yaw)*k;pitch+=(tpitch-pitch)*k;life+=(tlife-life)*(1-Math.exp(-dt*1.6));flash*=Math.exp(-dt*1.5);
  if(leap>0){const was=leap;leap=Math.min(1,leap+dt/2.4);if(was<.5&&leap>=.5)flash=.9;if(leap===1){leap=0;ripple(0,0,1.5)}}
  while(falls.length&&falls[0][0]<now){const f=falls.shift();ripple(f[1],f[2],.8)}
  if((drop-=dt)<0){drop=.7+Math.random()*1.2;ripple((Math.random()-.5)*14,(Math.random()-.6)*12,.22)}
}
function frame(ms){
  raf=0;const real=Math.min((ms-last)/1000,.1),dt=Math.min(real,.05);last=ms;advance(dt);draw();
  /* a slow graphics card gets fewer pixels instead of fewer frames */
  ema+=(real-ema)*.05;if(ema>.03&&++slow>40&&quality>.62){quality*=.8;slow=0;ema=.02}
  if(moving)raf=requestAnimationFrame(frame);
}
const wake=()=>{if(moving&&!raf&&!document.hidden){last=performance.now();raf=requestAnimationFrame(frame)}};
const onHide=()=>{if(document.hidden){cancelAnimationFrame(raf);raf=0}else wake()};
document.addEventListener('visibilitychange',onHide);
/* while the scene stands still, redraw at most once per frame */
const refresh=()=>{if(!moving&&!raf)raf=requestAnimationFrame(()=>{raf=0;draw()})};
const ro=new ResizeObserver(refresh);ro.observe(cv);
start=performance.now();draw();wake();
return {
  /** Shows the result of one check. `again`: this piece already had a result. */
  piece(i,ok,again){
    const before=state[i*2+1],there=before===1||before===3||before===4;
    state[i*2]=still?settled:now;state[i*2+1]=ok?(again?(there?3:4):1):2;
    if(!ok&&!still)falls.push([now+2.45,heads[i][0],0]);
    refresh();
  },
  /** The fish is whole: it leaps, lands and swims. */
  whole(){tlife=1;if(still){life=1;refresh()}else leap=.001},
  reset(){state.fill(0);tlife=life=leap=0;falls.length=0;refresh()},
  look(x,y){tyaw=Math.max(-.75,Math.min(.75,x));tpitch=Math.max(-.05,Math.min(.42,.07+y));if(!moving){yaw=tyaw;pitch=tpitch;refresh()}},
  move(on){moving=on;if(on)wake();else{cancelAnimationFrame(raf);raf=0}},
  destroy(){cancelAnimationFrame(raf);moving=false;ro.disconnect();document.removeEventListener('visibilitychange',onHide)},
};
}
