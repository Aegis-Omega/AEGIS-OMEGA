/* AEGIS-Ω · light engine of the Holon layer. Classic script, no dependencies, WebGL2.
 *
 *   AegisLight.holon(el)            the Ω in its field of relationships
 *   AegisLight.loom(el, {bands})    a cloth whose bands are your real counts: [{share:0.6,color:'#f2be67'}, …]
 *   AegisLight.filament(el)         the horizontal light strand
 *
 * Every call returns { setMotion(bool), pulse(), select(index|-1), destroy() }, or null without WebGL2:
 * keep a static fallback inside `el`. Motion is off under prefers-reduced-motion.
 * The picture never proves a status. Print the status as words next to it.
 */
(function () {
  'use strict';
  var L = window.AegisLight = { auto: true };
  var QUAD = 'out vec2 v;void main(){vec2 p=vec2((gl_VertexID<<1)&2,gl_VertexID&2);v=p;gl_Position=vec4(p*2.-1.,0,1);}';
  var NOISE = 'float h21(vec2 p){p=fract(p*vec2(123.34,456.21));p+=dot(p,p+45.32);return fract(p.x*p.y);}float vn(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(h21(i),h21(i+vec2(1,0)),f.x),mix(h21(i+vec2(0,1)),h21(i+1.),f.x),f.y);}\n';
  var STUDIO = 'float bx(vec3 r,vec3 c,vec2 s,float e){c=normalize(c);vec3 u=normalize(cross(vec3(0,1,.01),c)),w=cross(c,u);float d=dot(r,c);if(d<=0.)return 0.;vec3 q=r/d;vec2 a=abs(vec2(dot(q,u),dot(q,w)))-s;return smoothstep(e,-e,max(a.x,a.y));}' +
    'vec3 studio(vec3 r){vec3 c=mix(vec3(.010,.006,.009),vec3(.050,.040,.046),smoothstep(-.7,1.,r.y));c+=bx(r,vec3(-.8,.55,.6),vec2(.26,.7),.08)*vec3(3.2,2.8,2.5);c+=bx(r,vec3(.95,.1,.35),vec2(.08,1.),.05)*vec3(1.2,2.1,2.4);c+=bx(r,vec3(-.2,-.85,.4),vec2(.8,.12),.12)*vec3(2.2,.42,.5);return c;}\n';
  function hex(h) { return [1,3,5].map(function (i) { return Math.pow(parseInt(h.substr(i,2),16)/255, 2.2); }); }
  var C = { cream:hex('#ede9e1'), peach:hex('#f0c1b1'), coral:hex('#e7757b'), crimson:hex('#ce4c5f'), ember:hex('#f3666e'), ice:hex('#9cc3cf'), teal:hex('#639095'), garnet:hex('#3f1c27'), void:hex('#05090b') };
  function mix(a, b, t) { return a.map(function (x, i) { return x+(b[i]-x)*t; }); }
  function ramp(stops, t) { var n = stops.length-1, x = Math.max(0, Math.min(.9999, t))*n, i = Math.floor(x); return mix(stops[i], stops[i+1], x-i); }
  function rng(s) { return function () { return (s = s*16807%2147483647)/2147483647; }; }

  function engine(host, scene, opt) {
    var cv = document.createElement('canvas'); cv.setAttribute('aria-hidden', 'true');
    cv.style.cssText = 'position:absolute;inset:0;width:100%;height:100%;display:block;touch-action:pan-y;cursor:grab';
    var gl = cv.getContext('webgl2', { antialias:false, alpha:false, powerPreference:'high-performance' });
    if (!gl) return null;
    host.appendChild(cv);
    var hdr = !!gl.getExtension('EXT_color_buffer_float'), reduce = matchMedia('(prefers-reduced-motion: reduce)');
    function prog(vs, fs) {
      var p = gl.createProgram(), u = {};
      [[gl.VERTEX_SHADER, vs],[gl.FRAGMENT_SHADER, fs]].forEach(function (a) { var s = gl.createShader(a[0]); gl.shaderSource(s, '#version 300 es\nprecision highp float;\n'+a[1]); gl.compileShader(s); if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) console.error('AegisLight', gl.getShaderInfoLog(s)); gl.attachShader(p, s); });
      gl.linkProgram(p); return { p:p, u:function (n) { return n in u ? u[n] : (u[n] = gl.getUniformLocation(p, n)); } };
    }
    var U = 'uniform mat4 VP;uniform mat3 V,G1,G2,GM;uniform vec3 eye;uniform vec2 res;uniform float T,pulse,ppx,side;uniform vec3 ptr;uniform vec4 band;uniform vec3 bandC;\n';
    var lineP = prog(U+NOISE+scene.pos+[
      'layout(location=0)in vec3 a;layout(location=1)in vec3 b;layout(location=2)in vec4 ca;layout(location=3)in vec4 cb;layout(location=4)in vec2 w;out vec4 col;out float e,hw,ds;',
      'void main(){vec3 A=pos(a,w.y),B=pos(b,w.y);vec4 p=VP*vec4(A,1),q=VP*vec4(B,1);int i=gl_VertexID;float en=(i==1||i==2||i==4)?1.:0.;float sd=(i==0||i==1||i==3)?-1.:1.;if(i==3)en=0.,sd=1.;if(i==4)en=1.,sd=-1.;if(i==5)en=1.,sd=1.;if(i==2)en=0.,sd=1.;if(i==1)en=1.,sd=-1.;',
      'vec2 s0=p.xy/p.w*res,s1=q.xy/q.w*res;vec2 d=s1-s0;float l=length(d);d=l>1e-4?d/l:vec2(1,0);vec4 c=mix(p,q,en);float W=w.x*ppx/c.w;float m=max(W,1.15);hw=m*.5;e=sd*(hw+1.);',
      'c.xy+=vec2(-d.y,d.x)*e*2./res*c.w;gl_Position=c;vec3 Q=mix(A,B,en);ds=distance(eye,Q)-length(eye);col=mix(ca,cb,en);col.a*=min(1.,W/m);col=shade(col,mix(a,b,en),Q,w.y);}'].join(''),
      'in vec4 col;in float e,hw,ds;out vec4 o;uniform float side;void main(){if(ds*side<0.)discard;o=vec4(col.rgb*col.a*smoothstep(hw+.9,hw-.6,abs(e)),1);}');
    var dotP = prog(U+NOISE+scene.pos+'layout(location=0)in vec3 a;layout(location=1)in vec3 b;layout(location=2)in vec4 ca;out vec4 col;out float soft,ds;void main(){vec3 q=pos(a,b.y);if(b.z>0.)q+=.12*vec3(sin(T*.4+b.z*40.),cos(T*.33+b.z*70.),sin(T*.27+b.z*90.));gl_Position=VP*vec4(q,1);float s=b.x*ppx/gl_Position.w;gl_PointSize=clamp(s,1.6,90.);col=ca;col.a*=min(1.,s/1.6);if(b.z>0.)col.a*=.35+.65*pow(.5+.5*sin(T*(.6+b.z)+b.z*99.),3.);col=shade(col,a,q,b.y);soft=b.z>0.?1.:0.;ds=distance(eye,q)-length(eye);}',
      'in vec4 col;in float soft,ds;out vec4 o;uniform float side;void main(){if(ds*side<0.)discard;vec2 p=gl_PointCoord*2.-1.;float d=dot(p,p);if(d>1.)discard;o=vec4(col.rgb*col.a*(soft>.5?exp(-d*4.)-.018:smoothstep(1.,.72,d)),1);}');
    var skyP = prog(QUAD, NOISE+'in vec2 v;out vec4 o;uniform float asp,T;uniform vec3 base;void main(){vec2 q=(v-.5)*vec2(asp,1.);vec3 c=base;'+scene.sky+'o=vec4(c,1);}');
    var down = prog(QUAD, 'in vec2 v;out vec4 o;uniform sampler2D s;uniform vec2 px;uniform float th;void main(){vec3 c=texture(s,v).rgb*.25;for(int i=0;i<4;i++){vec2 d=vec2(i&1,i>>1)*2.-1.;c+=texture(s,v+d*px).rgb*.1875;}if(th>0.){float l=max(c.r,max(c.g,c.b));c*=max(l-th,0.)/max(l,1e-4);}o=vec4(min(c,vec3(16)),1);}');
    var up = prog(QUAD, 'in vec2 v;out vec4 o;uniform sampler2D s;uniform vec2 px;void main(){vec3 c=vec3(0);for(int x=-1;x<=1;x++)for(int y=-1;y<=1;y++)c+=texture(s,v+vec2(x,y)*px).rgb*float((2-abs(x))*(2-abs(y)))/16.;o=vec4(c*.84,1);}');
    var comp = prog(QUAD, 'in vec2 v;out vec4 o;uniform sampler2D s,b;uniform float k;void main(){vec3 c=texture(s,v).rgb+texture(b,v).rgb*k;c=(c*(2.51*c+.03))/(c*(2.43*c+.59)+.14);c=pow(clamp(c,0.,1.),vec3(.4545));c+=(fract(sin(dot(v*917.3,vec2(12.9898,78.233)))*43758.5453)-.5)/140.;o=vec4(c,1);}');
    function buf(data, layout, stride, inst) { var v = gl.createVertexArray(); gl.bindVertexArray(v); gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, data instanceof Float32Array ? data : new Float32Array(data), gl.STATIC_DRAW); layout.forEach(function (l) { gl.enableVertexAttribArray(l[0]); gl.vertexAttribPointer(l[0], l[1], gl.FLOAT, false, stride, l[2]); if (inst) gl.vertexAttribDivisor(l[0], 1); }); return v; }
    var lines = [], dots = [];
    scene.build({
      curve: function (n, f, width, group) { var p = f(0); for (var i = 1; i <= n; i++) { var q = f(i/n); if (p[2] > 0 || q[2] > 0) lines.push(p[0][0],p[0][1],p[0][2], q[0][0],q[0][1],q[0][2], p[1][0],p[1][1],p[1][2],p[2], q[1][0],q[1][1],q[1][2],q[2], width, group); p = q; } },
      dot: function (p, size, c, a, group, tw) { dots.push(p[0],p[1],p[2], size, group, tw||0, c[0],c[1],c[2],a); }
    });
    var lineV = buf(lines, [[0,3,0],[1,3,12],[2,4,24],[3,4,40],[4,2,56]], 64, true), lineN = lines.length/16;
    var dotV = buf(dots, [[0,3,0],[1,3,12],[2,4,24]], 40), dotN = dots.length/10, none = gl.createVertexArray();
    var ctx = { gl:gl, prog:prog, buf:buf, U:U, none:none }, extra = scene.init ? scene.init(ctx) : null;

    var W = 0, H = 0, ms, msd, msf, A, B, mips = [];
    function target(w, h) { var t = gl.createTexture(), f = gl.createFramebuffer(); gl.bindTexture(gl.TEXTURE_2D, t); gl.texImage2D(gl.TEXTURE_2D, 0, hdr?gl.RGBA16F:gl.RGBA8, w, h, 0, gl.RGBA, hdr?gl.HALF_FLOAT:gl.UNSIGNED_BYTE, null); [[gl.TEXTURE_MIN_FILTER,gl.LINEAR],[gl.TEXTURE_MAG_FILTER,gl.LINEAR],[gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE],[gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE]].forEach(function (x) { gl.texParameteri(gl.TEXTURE_2D, x[0], x[1]); }); gl.bindFramebuffer(gl.FRAMEBUFFER, f); gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, t, 0); return { t:t, f:f, w:w, h:h }; }
    function resize() {
      var d = Math.min(devicePixelRatio||1, 2), w = Math.round(cv.clientWidth*d), h = Math.round(cv.clientHeight*d); if (w*h > 2.6e6) { var k = Math.sqrt(2.6e6/(w*h)); w = Math.round(w*k); h = Math.round(h*k); }
      if (!w || !h || (w === W && h === H)) return;
      [A,B].concat(mips).forEach(function (o) { if (o) { gl.deleteTexture(o.t); gl.deleteFramebuffer(o.f); } }); if (ms) { gl.deleteRenderbuffer(ms); gl.deleteRenderbuffer(msd); gl.deleteFramebuffer(msf); }
      W = cv.width = w; H = cv.height = h; var fmt = hdr?gl.RGBA16F:gl.RGBA8, sm = gl.getInternalformatParameter(gl.RENDERBUFFER, fmt, gl.SAMPLES), n = Math.min(4, sm && sm[0] || 0);
      ms = gl.createRenderbuffer(); gl.bindRenderbuffer(gl.RENDERBUFFER, ms); gl.renderbufferStorageMultisample(gl.RENDERBUFFER, n, fmt, w, h);
      msd = gl.createRenderbuffer(); gl.bindRenderbuffer(gl.RENDERBUFFER, msd); gl.renderbufferStorageMultisample(gl.RENDERBUFFER, n, gl.DEPTH_COMPONENT24, w, h);
      msf = gl.createFramebuffer(); gl.bindFramebuffer(gl.FRAMEBUFFER, msf); gl.framebufferRenderbuffer(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.RENDERBUFFER, ms); gl.framebufferRenderbuffer(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.RENDERBUFFER, msd);
      A = target(w, h); B = target(w, h); mips = []; for (var a = w>>1, b = h>>1, i = 0; i < 6 && a > 4 && b > 4; i++, a >>= 1, b >>= 1) mips.push(target(a, b));
    }
    function mul(a, b) { var o = []; for (var c = 0; c < 3; c++) for (var r = 0; r < 3; r++) o[c*3+r] = a[r]*b[c*3]+a[3+r]*b[c*3+1]+a[6+r]*b[c*3+2]; return o; }
    function rot(y, x, z) { var a = Math.cos(y), b = Math.sin(y), c = Math.cos(x), d = Math.sin(x), e = Math.cos(z||0), f = Math.sin(z||0); return mul(mul([1,0,0,0,c,d,0,-d,c],[a,0,-b,0,1,0,b,0,a]),[e,f,0,-f,e,0,0,0,1]); }
    var yaw = scene.yaw||0, pitch = scene.pitch||0, ty = yaw, tp = pitch, y0 = yaw, p0 = pitch, T = scene.t0||0, pulseT = 9, motion = !reduce.matches && opt.motion !== false, sel = -1, selA = 0, bandV = [0,0,0,0], bandC = [0,0,0], pt = [0,0,0], ptA = 0, raf = 0, last = 0, seen = true, dead = false, drag = null, moved = 0;

    function draw() {
      resize(); if (!A) return;
      var asp = W/H, tf = .36, dist = Math.max(scene.fitH/tf, scene.fitW/(tf*asp)), eye = [0,0,dist], n = .1, f = 80, a = (f+n)/(n-f), b = 2*f*n/(n-f);
      var VP = [1/(tf*asp),0,0,0, 0,1/tf,0,0, 0,0,a,-1, 0,0,-dist*a+b,dist], V = rot(yaw, pitch), GM = rot(yaw*.42, pitch*.42), G1 = mul(V, rot(T*.05, 0, T*.035)), G2 = mul(V, rot(-T*.07, T*.02, 0));
      function use(p) { gl.useProgram(p.p); gl.uniformMatrix4fv(p.u('VP'), false, VP); gl.uniformMatrix3fv(p.u('V'), false, V); gl.uniformMatrix3fv(p.u('G1'), false, G1); gl.uniformMatrix3fv(p.u('G2'), false, G2); gl.uniformMatrix3fv(p.u('GM'), false, GM); gl.uniform3fv(p.u('eye'), eye); gl.uniform2f(p.u('res'), W, H); gl.uniform1f(p.u('T'), T); gl.uniform1f(p.u('pulse'), pulseT); gl.uniform1f(p.u('ppx'), H/(2*tf)); gl.uniform3f(p.u('ptr'), pt[0], pt[1], ptA); gl.uniform4f(p.u('band'), bandV[0], bandV[1], selA, 0); gl.uniform3fv(p.u('bandC'), bandC); return p; }
      function full() { gl.bindVertexArray(none); gl.drawArrays(gl.TRIANGLES, 0, 3); }
      function light(side) { gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE); gl.depthMask(false); var p = use(lineP); gl.uniform1f(p.u('side'), side); gl.bindVertexArray(lineV); gl.drawArraysInstanced(gl.TRIANGLES, 0, 6, lineN); p = use(dotP); gl.uniform1f(p.u('side'), side); gl.bindVertexArray(dotV); gl.drawArrays(gl.POINTS, 0, dotN); gl.depthMask(true); gl.disable(gl.BLEND); }
      gl.activeTexture(gl.TEXTURE0); gl.viewport(0,0,W,H); gl.bindFramebuffer(gl.FRAMEBUFFER, msf); gl.depthMask(true); gl.clear(gl.DEPTH_BUFFER_BIT); gl.disable(gl.DEPTH_TEST); gl.disable(gl.BLEND);
      var p = use(skyP); gl.uniform1f(p.u('asp'), asp); gl.uniform3fv(p.u('base'), C.void); full();
      gl.enable(gl.DEPTH_TEST);
      if (extra && extra.solid) extra.solid(use);
      light(extra && extra.glass ? 1 : 0); gl.disable(gl.DEPTH_TEST);
      gl.bindFramebuffer(gl.READ_FRAMEBUFFER, msf); gl.bindFramebuffer(gl.DRAW_FRAMEBUFFER, A.f); gl.blitFramebuffer(0,0,W,H,0,0,W,H,gl.COLOR_BUFFER_BIT,gl.NEAREST);
      var src = A;
      if (extra && extra.glass) {
        gl.bindFramebuffer(gl.FRAMEBUFFER, B.f); p = use(extra.glass); gl.bindTexture(gl.TEXTURE_2D, A.t); gl.uniform1i(p.u('s'),0); gl.uniform2f(p.u('tf'), tf*asp, tf); full();
        /* the mark sits in front of the lens, so it goes through the multisampled buffer again */
        gl.bindFramebuffer(gl.READ_FRAMEBUFFER, B.f); gl.bindFramebuffer(gl.FRAMEBUFFER, msf); gl.disable(gl.DEPTH_TEST); p = use(extra.copy); gl.bindTexture(gl.TEXTURE_2D, B.t); gl.uniform1i(p.u('s'),0); full();
        gl.clear(gl.DEPTH_BUFFER_BIT); gl.enable(gl.DEPTH_TEST); extra.front(use); light(-1); gl.disable(gl.DEPTH_TEST);
        gl.bindFramebuffer(gl.READ_FRAMEBUFFER, msf); gl.bindFramebuffer(gl.DRAW_FRAMEBUFFER, A.f); gl.blitFramebuffer(0,0,W,H,0,0,W,H,gl.COLOR_BUFFER_BIT,gl.NEAREST);
      }
      p = use(down); var from = src; mips.forEach(function (m, i) { gl.bindFramebuffer(gl.FRAMEBUFFER, m.f); gl.viewport(0,0,m.w,m.h); gl.bindTexture(gl.TEXTURE_2D, from.t); gl.uniform1i(p.u('s'),0); gl.uniform2f(p.u('px'),1/from.w,1/from.h); gl.uniform1f(p.u('th'), i?0:scene.th); full(); from = m; });
      p = use(up); gl.uniform1i(p.u('s'),0); gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE);
      for (var i = mips.length-1; i > 0; i--) { gl.bindFramebuffer(gl.FRAMEBUFFER, mips[i-1].f); gl.viewport(0,0,mips[i-1].w,mips[i-1].h); gl.bindTexture(gl.TEXTURE_2D, mips[i].t); gl.uniform2f(p.u('px'),1/mips[i].w,1/mips[i].h); full(); }
      gl.disable(gl.BLEND); gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.viewport(0,0,W,H); p = use(comp); gl.uniform1f(p.u('k'), scene.bloom); gl.bindTexture(gl.TEXTURE_2D, src.t); gl.uniform1i(p.u('s'),0); gl.activeTexture(gl.TEXTURE1); gl.bindTexture(gl.TEXTURE_2D, mips[0].t); gl.uniform1i(p.u('b'),1); full(); gl.activeTexture(gl.TEXTURE0);
    }
    function step(dt) {
      var busy = motion, q = 1-Math.exp(-dt*7);
      if (motion) T += dt;
      if (!drag && motion) { ty += (y0+Math.sin(T*.16)*.20-ty)*(1-Math.exp(-dt*.5)); tp += (p0+Math.sin(T*.11)*.05-tp)*(1-Math.exp(-dt*.5)); }
      if (Math.abs(ty-yaw)+Math.abs(tp-pitch) > .0006) { yaw += (ty-yaw)*q; pitch += (tp-pitch)*q; busy = true; }
      if (pulseT < 4) { pulseT += dt; busy = true; }
      var g = sel < 0 ? 0 : 1; if (Math.abs(g-selA) > .003) { selA += (g-selA)*q; busy = true; } else selA = g;
      var h = drag && scene.poke ? 1 : 0; if (Math.abs(h-ptA) > .003) { ptA += (h-ptA)*q; busy = true; } else ptA = h;
      return busy;
    }
    function tick(ms) { raf = 0; if (dead) return; var dt = last ? Math.min((ms-last)/1000, .05) : .016; last = ms; var b = step(dt); draw(); if (b && seen) raf = requestAnimationFrame(tick); else last = 0; }
    function wake() { if (!raf && !dead && L.auto) raf = requestAnimationFrame(tick); }
    function at(e) { var r = cv.getBoundingClientRect(), tf = .36, asp = r.width/r.height, d = Math.max(scene.fitH/tf, scene.fitW/(tf*asp)); pt[0] = ((e.clientX-r.left)/r.width*2-1)*tf*asp*d; pt[1] = (1-(e.clientY-r.top)/r.height*2)*tf*d; }
    cv.addEventListener('pointerdown', function (e) { drag = [e.clientX, e.clientY]; moved = 0; at(e); cv.setPointerCapture(e.pointerId); cv.style.cursor = 'grabbing'; wake(); });
    cv.addEventListener('pointermove', function (e) { if (!drag) return; var dx = e.clientX-drag[0], dy = e.clientY-drag[1]; moved += Math.abs(dx)+Math.abs(dy); var k = scene.turn||.007; ty = Math.max(y0-(scene.lim||9), Math.min(y0+(scene.lim||9), ty+dx*k)); tp = Math.max(p0-.8, Math.min(p0+.8, tp+dy*k*.7)); drag = [e.clientX, e.clientY]; at(e); if (reduce.matches) { yaw = ty; pitch = tp; } wake(); });
    ['pointerup','pointercancel'].forEach(function (n) { cv.addEventListener(n, function () { if (n === 'pointerup' && moved < 8 && !reduce.matches) pulseT = 0; drag = null; cv.style.cursor = 'grab'; wake(); }); });
    var ro = new ResizeObserver(function () { if (L.auto) { draw(); } }); ro.observe(host);
    var io = new IntersectionObserver(function (e) { seen = e[e.length-1].isIntersecting; if (seen) wake(); }); io.observe(host);
    function onR() { if (reduce.matches) motion = false; wake(); } reduce.addEventListener('change', onR);
    if (L.auto) { draw(); wake(); }
    return {
      canvas: cv,
      setMotion: function (v) { motion = !!v && !reduce.matches; wake(); return motion; },
      pulse: function () { if (!reduce.matches) pulseT = 0; wake(); },
      select: function (i) { var b = scene.bands && scene.bands[i]; sel = b ? i : -1; if (b) { bandV = [b.from, b.to]; bandC = hex(b.color); } if (reduce.matches) selA = b ? 1 : 0; wake(); },
      frame: function (t, o) { o = o||{}; T = t; pulseT = o.pulse === undefined ? 9 : o.pulse; if (o.yaw !== undefined) yaw = ty = o.yaw; if (o.pitch !== undefined) pitch = tp = o.pitch; selA = sel < 0 ? 0 : 1; draw(); },
      destroy: function () { dead = true; cancelAnimationFrame(raf); ro.disconnect(); io.disconnect(); reduce.removeEventListener('change', onR); var x = gl.getExtension('WEBGL_lose_context'); if (x) x.loseContext(); cv.remove(); }
    };
  }

  /* ───────────── Holon ───────────── */
  L.holon = function (host, opt) {
    var PI = Math.PI, R = rng(23);
    return engine(host, {
      fitH: 3.42, fitW: 3.42, yaw: -.34, pitch: .16, th: .50, bloom: .34, t0: 3,
      pos: 'vec3 pos(vec3 p,float g){return g<.5?mat3(1)*(V*p*.35+GM*p*.65):g<1.5?G1*p:G2*p;}vec4 shade(vec4 c,vec3 a,vec3 q,float g){float r=length(a);c.a*=1.+5.*exp(-pow((r-pulse*2.4)*2.2,2.))*step(pulse,3.9);c.a*=mix(1.25,.42,smoothstep(-2.6,2.6,length(eye)-distance(eye,q)<0.?1.8:-1.8));return c;}\n',
      sky: 'float r=length(q);c+=vec3(.052,.010,.016)*exp(-r*r*13.)+vec3(.013,.0025,.0042)*exp(-r*r*3.6);c+=vec3(.001,.004,.005)*exp(-dot(q-vec2(-.6,-.4),q-vec2(-.6,-.4))*4.);c*=1.-.35*smoothstep(.4,1.,r);',
      build: function (k) {
        // strings: inner ring to outer field, a hyperboloid of relationships
        for (var i = 0; i < 118; i++) (function (i) {
          var a = i/118*2*PI, tw = 1.72+.16*Math.sin(a*3), r1 = 1.95+R()*.92, z0 = .34*Math.sin(a*2), z1 = (R()-.5)*1.9, strong = R() > .88, cold = Math.cos(a-5.4) > .60, hot = cold ? C.teal : ramp([C.crimson, C.coral, C.peach], R()), al = strong ? .95 : .20+R()*.42;
          var p0 = [Math.cos(a)*1.02, Math.sin(a)*1.02, z0], p1 = [Math.cos(a+tw*.62)*r1, Math.sin(a+tw*.62)*r1, z1];
          k.curve(10, function (t) { return [mix(p0, p1, t), hot, al*(strong ? 1 : Math.pow(1-t*.72, 1.2))]; }, strong ? .016 : .0085, 1);
        })(i);
        for (i = 0; i < 46; i++) (function (i) { var a = i/46*2*PI, p0 = [Math.cos(a)*1.42, Math.sin(a)*1.42, .3*Math.sin(a*3)], p1 = [Math.cos(a+2.35)*1.42, Math.sin(a+2.35)*1.42, .3*Math.sin(a*3+1.6)]; k.curve(6, function (t) { return [mix(p0, p1, t), C.crimson, .17]; }, .008, 1); })(i);
        function orbit(rx, ry, tz, tx, tyy, st, al, w) { k.curve(180, function (t) { var a = t*2*PI, x = Math.cos(a)*rx, y = Math.sin(a)*ry, z = 0, c, s, u; c = Math.cos(tz); s = Math.sin(tz); u = x*c-y*s; y = x*s+y*c; x = u; c = Math.cos(tx); s = Math.sin(tx); u = y*c-z*s; z = y*s+z*c; y = u; c = Math.cos(tyy); s = Math.sin(tyy); u = x*c+z*s; z = -x*s+z*c; x = u; return [[x,y,z], ramp(st, .5+.5*Math.cos(a+tz)), al]; }, w, 2); }
        orbit(2.94, 1.86, .86, .30, .18, [C.crimson, C.coral, C.peach], .95, .017);
        orbit(2.96, 1.72, -.95, -.34, .20, [C.coral, C.crimson, C.coral], .85, .015);
        orbit(2.98, 1.60, .98, .10, -.42, [C.teal, C.ice, C.teal], .95, .016);
        orbit(2.62, 2.30, .25, .85, .30, [C.peach, C.coral, C.crimson], .55, .012);
        orbit(1.42, 1.42, 0, .22, -.1, [C.coral, C.crimson, C.coral], .75, .013);
        // outer constitution: two arcs and a dashed boundary
        k.curve(200, function (t) { var a = PI*1.055-t*PI*1.17; return [[Math.cos(a)*3.12, Math.sin(a)*3.12, 0], ramp([C.peach, C.coral, C.coral, C.peach, C.ice, C.crimson, C.peach], t), 1.45]; }, .042, 0);
        k.curve(150, function (t) { var a = PI*1.17+t*PI*.655; return [[Math.cos(a)*3.0, Math.sin(a)*3.0, .12], ramp([C.crimson, C.coral, C.ice, C.crimson, C.crimson, C.ice], t), .98]; }, .115, 0);
        for (i = 0; i < 96; i++) (function (i) { k.curve(1, function (t) { var a = (i+t*.42)/96*2*PI; return [[Math.cos(a)*2.90, Math.sin(a)*2.90, 0], C.coral, .55]; }, .011, 0); })(i);
        [[2.05,3.14,C.coral,.12,0],[-1.02,3.34,C.ember,.095,0],[.72,2.72,C.ice,.12,2],[.02,2.86,C.ice,.10,2],[4.05,3.30,C.coral,.05,0],[5.35,3.28,C.coral,.055,0],[2.3,2.4,C.ice,.05,2],[4.4,2.6,C.peach,.05,1],[1.3,2.5,C.coral,.045,1]].forEach(function (d) { k.dot([Math.cos(d[0]+1.6)*d[1], Math.sin(d[0]+1.6)*d[1], .1], d[3], d[2], 1.1, d[4]); });
        for (i = 0; i < 620; i++) { var u = R()*2-1, a = R()*2*PI, r = 1.2+2.6*Math.pow(R(), .7), s = Math.sqrt(1-u*u); k.dot([Math.cos(a)*s*r, Math.sin(a)*s*r, u*r], .016+.03*Math.pow(R(), 5), R() > .74 ? C.ice : ramp([C.crimson, C.coral, C.peach], R()), .9, 1, .01+R()); }
      },
      init: function (x) {
        /* the Ω mark: same numbers as assets/Znak/aegis-omega-ivory.svg */
        var gl = x.gl, S = 1/279.6, md = [], cx = 625, cy = 623;
        function P(a, b) { return [(a-cx)*S, (cy-b)*S]; }
        function tube(pts, r, id) {
          var K = 14, rings = [], n = pts.length;
          function ring(c, t, rad, off) { var nx = -t[1], ny = t[0], o = []; for (var j = 0; j <= K; j++) { var a = j/K*2*PI, cs = Math.cos(a), sn = Math.sin(a), nn = [nx*cs, ny*cs, sn]; o.push([c[0]+t[0]*off+nn[0]*rad, c[1]+t[1]*off+nn[1]*rad, nn[2]*rad, nn[0]*rad/r+t[0]*off/r, nn[1]*rad/r+t[1]*off/r, nn[2]*rad/r]); } rings.push(o); }
          for (var i = 0; i < n; i++) {
            var a = pts[Math.max(0, i-1)], b = pts[Math.min(n-1, i+1)], l = Math.hypot(b[0]-a[0], b[1]-a[1]), t = [(b[0]-a[0])/l, (b[1]-a[1])/l], q;
            if (i === 0) for (q = 0; q < 6; q++) { var e = PI/2*(1-q/6); ring(pts[0], t, Math.cos(e)*r, -Math.sin(e)*r); }
            ring(pts[i], t, r, 0);
            if (i === n-1) for (q = 1; q <= 6; q++) { e = PI/2*q/6; ring(pts[i], t, Math.cos(e)*r, Math.sin(e)*r); }
          }
          for (i = 0; i < rings.length-1; i++) for (var j = 0; j < K; j++) [[i,j],[i+1,j],[i+1,j+1],[i,j],[i+1,j+1],[i,j+1]].forEach(function (v) { md.push.apply(md, rings[v[0]][v[1]].concat(id)); });
        }
        function bend(a, b, c) { var o = [a], i, k = .16; function lp(p, q, t) { return [p[0]+(q[0]-p[0])*t, p[1]+(q[1]-p[1])*t]; } var s = lp(b, a, k), e = lp(b, c, k*.8); for (i = 0; i <= 8; i++) { var t = i/8, u = lp(s, b, t), w = lp(b, e, t); o.push(lp(u, w, t)); } o.push(c); return o; }
        var arc = [], a0 = Math.atan2(-273, -60), a1 = Math.atan2(-273, 60); a0 += 2*PI; for (var i = 0; i <= 96; i++) { var a = a0+(a1-a0)*i/96; arc.push([Math.cos(a), Math.sin(a)]); }
        var w = 12.25*S; tube(arc, w, 0); tube([P(626,309), P(626,430), P(626,545)], w, 0); tube(bend(P(441,739.5), P(535,739.5), P(557,890)), w, 0); tube(bend(P(812,739.5), P(719,739.5), P(696,890)), w, 0); tube([P(457,896), P(625,896), P(795,896)], w, 0); tube([P(626,287), P(626,298), P(626,308)], w*1.12, 1);
        var v = x.buf(md, [[0,3,0],[1,3,12],[2,1,24]], 28), n = md.length/7;
        var mk = x.prog(x.U+'layout(location=0)in vec3 p;layout(location=1)in vec3 n;layout(location=2)in float id;out vec3 wp,nn;out float I;void main(){wp=GM*p;nn=GM*n;I=id;gl_Position=VP*vec4(wp,1);}',
          NOISE+STUDIO+'uniform vec3 eye;uniform float pulse;in vec3 wp,nn;in float I;out vec4 o;void main(){vec3 n=normalize(nn),V=normalize(eye-wp);vec3 al=I>.5?vec3(.90,.115,.150):vec3(.86,.80,.71);float k=max(dot(n,normalize(vec3(-.5,.7,.8))),0.),f=pow(1.-max(dot(n,V),0.),4.);vec3 c=al*(.13+k*.78)+al*vec3(.9,.16,.2)*max(-n.y,0.)*.30;if(I>.5){c=vec3(.66,.105,.115)*(.45+.60*k);c+=vec3(1.1,.14,.17)*2.*exp(-pulse*2.);}else c+=studio(reflect(-V,n))*(.045+.5*f)+vec3(.6,.55,.5)*exp(-pulse*3.);o=vec4(c,1);}');
        var glass = x.prog(QUAD, NOISE+STUDIO+['in vec2 v;out vec4 o;uniform sampler2D s;uniform vec3 eye;uniform vec2 tf;uniform float T,pulse;const float RAD=.955;',
          'void main(){vec2 n2=v*2.-1.;vec3 rd=normalize(vec3(n2*tf,-1.));float b=dot(eye,rd),h=b*b-dot(eye,eye)+RAD*RAD;vec3 base=texture(s,v).rgb;if(h<=0.){o=vec4(base,1);return;}',
          'vec3 n=normalize(eye+rd*(-b-sqrt(h)));float nv=max(dot(n,-rd),0.),e=1.-nv;vec2 off=n.xy*(.55-.38*nv)*.62/(tf*length(eye));',
          'vec3 c=vec3(texture(s,v-off*.94).r,texture(s,v-off).g,texture(s,v-off*1.07).b);',
          'c=c*mix(vec3(.62,.20,.24),vec3(.95,.55,.58),e)+vec3(.060,.0075,.0145)*(1.15-e*.8)+vec3(.5,.07,.10)*exp(-pulse*2.6);',
          'vec3 ib=normalize(eye+rd*(-b+sqrt(h)));c+=studio(reflect(rd,n))*(.006+.8*pow(e,4.2));c+=vec3(.55,.12,.15)*pow(e,6.)*.5;',
          'o=vec4(mix(base,c,smoothstep(0.,.03,h)),1);}'].join(''));
        var copy = x.prog(QUAD, 'in vec2 v;out vec4 o;uniform sampler2D s;void main(){o=texture(s,v);}');
        return { glass:glass, copy:copy, front:function (use) { use(mk); gl.bindVertexArray(v); gl.drawArrays(gl.TRIANGLES, 0, n); } };
      }
    }, opt||{});
  };

  /* ───────────── Loom ───────────── */
  L.loom = function (host, opt) {
    opt = opt||{}; var acc = 0, bands = (opt.bands||[{ share:1, color:'#e7757b' }]).map(function (b) { var o = { from:acc*2-1, to:(acc+b.share)*2-1, color:b.color }; acc += b.share; return o; });
    var fold = 'float fold(vec2 p){return .34*sin(p.x*2.5+T*.42+p.y*.55)+.17*sin(p.x*4.3-T*.31-p.y*1.7+1.2)+.12*sin(p.y*3.4+T*.36+p.x*1.1);}float inb(float y){return band.z*smoothstep(-.03,.03,y-band.x)*smoothstep(.03,-.03,y-band.y);}' +
      'vec3 raw(vec3 p){float h=fold(p.xy);vec3 q=vec3(p.x*1.92+p.y*.20,-p.y*1.98+.30*sin(p.x*2.7+.7+T*.2)*(1.-.25*p.y)+h*.16,h+p.z);q.z+=inb(p.y)*.42;float r=length(q.xy-ptr.xy);q.z-=ptr.z*.75*exp(-r*r*1.6);q.z+=.38*sin((r-pulse*3.)*5.)*exp(-pow(r-pulse*3.,2.)*1.6)*exp(-pulse*.9);return q;}';
    return engine(host, {
      bands: bands, fitH: 2.62, fitW: 2.45, yaw: -.20, pitch: .10, lim: .7, turn: .003, poke: true, th: .55, bloom: .30, t0: 2,
      pos: fold+'vec3 pos(vec3 p,float g){return V*raw(p);}' +
        'float cold(vec2 p){return smoothstep(.35,1.55,p.x*.85+p.y*.95);}' +
        'vec4 shade(vec4 c,vec3 a,vec3 q,float g){float k=cold(a.xy);c.rgb=mix(c.rgb,vec3(.33,.57,.66),k*(g>1.5?.55:.85));float b=inb(a.y);c.rgb=mix(c.rgb,bandC*1.1+.04,b*.85);c.a*=mix(1.,.38,band.z*(1.-b))*(1.+b*.35);c.a*=.55+.75*smoothstep(-.5,.5,fold(a.xy));return c;}\n',
      sky: 'vec2 g=abs(fract(q*9.)-.5);c+=vec3(.05,.03,.034)*smoothstep(.488,.5,max(g.x,g.y))*.35*smoothstep(.8,.2,length(q))*.35;c+=vec3(.020,.003,.005)*exp(-dot(q*vec2(1.,1.1),q)*5.5);',
      build: function (k) {
        var i;
        for (i = 0; i <= 84; i++) (function (v, m) { k.curve(72, function (t) { return [[t*2-1, v, .004], m ? C.cream : C.coral, m ? .72 : .24]; }, m ? .015 : .008, m ? 2 : 1); })(i/84*2-1, i%7 === 0);
        for (i = 0; i <= 46; i++) (function (u) { k.curve(72, function (t) { return [[u, t*2-1, .004], C.coral, .17]; }, .007, 1); })(i/46*2-1);
        k.curve(120, function (t) { return [[-.14+.26*Math.sin(t*3.1)+t*.12, t*2-1, .02], ramp([C.cream, C.coral, C.peach], t), 1.5]; }, .026, 2);
        [[0,0],[0,1],[1,0],[1,1]].forEach(function (e) { k.curve(90, function (t) { var s = t*2-1, f = e[1]*2-1; return [e[0] ? [f, s, .006] : [s, f, .006], C.ember, 1.25]; }, .017, 1); });
      },
      init: function (x) {
        var gl = x.gl, d = [], N = 64; for (var j = 0; j < N; j++) for (var i = 0; i < N; i++) [[0,0],[1,0],[1,1],[0,0],[1,1],[0,1]].forEach(function (c) { d.push((i+c[0])/N*2-1, (j+c[1])/N*2-1); });
        var v = x.buf(d, [[0,2,0]], 8), n = d.length/2;
        var p = x.prog(x.U+NOISE+fold+'layout(location=0)in vec2 a;out vec3 wp;out vec2 uv;out float b;void main(){uv=a;b=inb(a.y);wp=V*raw(vec3(a,0.));gl_Position=VP*vec4(wp,1);}',
          'uniform vec3 eye,bandC;uniform vec4 band;in vec3 wp;in vec2 uv;in float b;out vec4 o;void main(){vec3 n=normalize(cross(dFdx(wp),dFdy(wp)));if(n.z<0.)n=-n;vec3 V=normalize(eye-wp);float k=max(dot(n,normalize(vec3(-.55,.55,.62))),0.),s=pow(max(dot(reflect(-V,n),normalize(vec3(.5,.35,.8))),0.),14.);float cold=smoothstep(.35,1.55,uv.x*.85+uv.y*.95);' +
          'vec3 silk=mix(vec3(.215,.012,.024),vec3(.006,.022,.030),cold);vec3 c=silk*(.05+1.25*pow(k,3.4))+mix(vec3(.62,.070,.090),vec3(.08,.18,.22),cold)*s*.55;c=mix(c,bandC*(.05+.38*pow(k,1.6)+.4*s),b*.8);c*=mix(1.,.45,band.z*(1.-b));o=vec4(c,1);}');
        return { solid:function (use) { use(p); gl.bindVertexArray(v); gl.enable(gl.POLYGON_OFFSET_FILL); gl.polygonOffset(1.5,3); gl.drawArrays(gl.TRIANGLES, 0, n); gl.disable(gl.POLYGON_OFFSET_FILL); } };
      }
    }, opt);
  };

  /* ───────────── Filament ───────────── */
  L.filament = function (host, opt) {
    // strand: amplitude, frequency, phase, offset
    var ST = [[.78,1.02,-.35,.05],[.40,1.55,.55,-.05],[1.02,1.18,-.62,.22],[.62,1.42,-1.55,-.12],[.95,.78,-.20,.02],[.44,1.12,-1.05,.16],[.52,1.75,-.05,-.18],[.86,.92,.35,-.30]];
    return engine(host, {
      fitH: 1.42, fitW: 1.7, yaw: 0, pitch: 0, lim: .5, turn: .002, poke: true, th: .5, bloom: .46, t0: 1,
      pos: 'const vec4 S[8]=vec4[8]('+ST.map(function (s) { return 'vec4('+s.map(function (n) { return n.toFixed(3); }).join(',')+')'; }).join(',')+');' +
        'float strand(float x,int i){x=x*.60-.25;vec4 s=S[i];float b=sin(T*.23+float(i)*1.7);return s.x*(1.+.07*b)*sin(x*s.y+s.z+.10*sin(T*.31+float(i)*2.3))+s.w+.03*sin(x*3.+T*.5+float(i));}' +
        'vec3 raw(vec3 p){int i=int(p.y+.5);float x=p.x,y=strand(x,i);if(p.z>0.){int j=int(p.z+.5);float f=fract(p.y+.5);y=strand(x,j);}float d=x-ptr.x,e=y-ptr.y;y+=ptr.z*.28*exp(-d*d*5.)*(e>0.?1.:-1.)*exp(-e*e*2.);return vec3(x,y,.5*sin(x*.8+float(i)*1.3));}' +
        'vec3 pos(vec3 p,float g){return V*raw(p);}vec4 shade(vec4 c,vec3 a,vec3 q,float g){float w=a.x+4.6-pulse*3.6;c.a*=1.+3.5*exp(-w*w*4.);c.rgb+=c.rgb*exp(-w*w*8.);return c;}\n',
      sky: 'c+=vec3(.016,.002,.0035)*exp(-dot((q-vec2(asp*.16,.02))*vec2(.9,1.8),(q-vec2(asp*.16,.02)))*2.4);',
      build: function (k) {
        function s(i, col, al, w, x0, x1) { k.curve(360, function (t) { var x = -6+t*15, g = Math.max(0, Math.min(1, (x-x0)/3)); return [[x, i, 0], ramp(col, t), al*g*g*(3-2*g)*(.55+.45*t)]; }, w, i); }
        s(0, [C.crimson, C.coral, C.peach, C.cream, C.coral], 2.3, .017, -3.6); s(0, [C.crimson, C.ember, C.crimson], .16, .055, -3);
        s(1, [C.teal, C.ice, C.coral, C.crimson], .85, .0085, -3.4); s(2, [C.crimson, C.coral, C.crimson], .75, .009, -2.6); s(3, [C.teal, C.teal, C.crimson], .55, .007, -3.0);
        s(4, [C.crimson, C.coral, C.coral], .55, .007, -4.2); s(5, [C.crimson, C.coral, C.crimson], .95, .010, -2.2); s(6, [C.teal, C.ice, C.teal], .60, .007, -4.6); s(7, [C.teal, C.teal, C.crimson], .35, .006, -3.0);
        var R = rng(5); for (var i = 0; i < 260; i++) k.dot([-3+R()*8, [0,0,0,2,5][Math.floor(R()*5)], 0], .010+.022*Math.pow(R(), 4), R() > .8 ? C.ice : C.peach, .9, 0, .01+R());
      },
      init: function (x) {
        var gl = x.gl, d = [], N = 180; [[0,2,.9],[0,5,.8],[0,4,.6]].forEach(function (p) { for (var i = 0; i < N; i++) [[0,0],[1,0],[1,1],[0,0],[1,1],[0,1]].forEach(function (c) { d.push(-6+15*(i+c[0])/N, c[1] ? p[1] : p[0], c[1], p[2]); }); });
        var v = x.buf(d, [[0,4,0]], 16), n = d.length/4, scenePos = this.pos;
        var p = x.prog(x.U+NOISE+scenePos+'layout(location=0)in vec4 a;out float f,g,X;void main(){f=a.z;g=a.w;X=a.x;vec3 q=V*raw(vec3(a.x,a.y,0.));gl_Position=VP*vec4(q,1);}', 'in float f,g,X;out vec4 o;void main(){float h=clamp(f,0.,1.);float a=pow(1.-h,2.6)*.8+pow(h,7.)*.22;o=vec4(mix(vec3(.30,.020,.034),vec3(.17,.010,.022),f)*a*g*smoothstep(-3.4,1.2,X)*.50,1);}');
        return { solid:function (use) { gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE); gl.depthMask(false); use(p); gl.bindVertexArray(v); gl.drawArrays(gl.TRIANGLES, 0, n); gl.depthMask(true); gl.disable(gl.BLEND); } };
      }
    }, opt||{});
  };
})();
