/* Живой фон: ещё 17 тихих фонов (по мотивам фонов reactbits.dev; код свой). Подгружается из static/livebg.js,
   только когда выбран один из этих фонов или открыт выбор фона на странице «Оформление».
   Все фоны берут цвета из темы (акцент, второй акцент, текст), рисуются приглушённо и к центру экрана гаснут
   (маска на холсте), чтобы не спорить с содержимым. Откликаются на мышь, касание, палец при прокрутке и саму прокрутку.
   Семь фонов — шейдеры WebGL в пониженном разрешении (поле считать на видеокарте дешевле), десять — обычный холст.
   При «меньше движения» — один неподвижный кадр. Без WebGL шейдерные фоны заменяются «Точками» (решает livebg.js). */
(function () {
  'use strict';
  var TAU = Math.PI * 2;
  // маска холста: к центру фон гаснет; c — «Приглушать центр» (0 — ровно по всему экрану, 1 — центр почти на треть)
  function maskOf(c) { return 'radial-gradient(72% 64% at 50% 46%, rgba(0,0,0,' + (1 - .64 * c).toFixed(2) + ') 0%, rgba(0,0,0,' + (1 - .45 * c).toFixed(2) + ') 45%, #000 100%)'; }
  function clamp(v, a, b) { return v < a ? a : v > b ? b : v; }
  function mix(p, q, k) { return [p[0] + (q[0] - p[0]) * k, p[1] + (q[1] - p[1]) * k, p[2] + (q[2] - p[2]) * k]; }
  function css(c, a) { return 'rgba(' + (c[0] | 0) + ',' + (c[1] | 0) + ',' + (c[2] | 0) + ',' + clamp(a, 0, 1).toFixed(3) + ')'; }
  function lum(c) { return c[0] * .299 + c[1] * .587 + c[2] * .114; }
  function rnd(i) { var x = Math.sin(i * 127.1 + 311.7) * 43758.5453; return x - Math.floor(x); }   // стабильное «случайное» по номеру

  /* Цвета из темы. a — основной оттенок, b — второй, c — «горячий» блик, i — чернила, snow — снег.
     На светлых темах всё темнее (ближе к тексту): светлое на светлом не видно. */
  function palette(rgb) {
    var bg = rgb('--bg'), tx = rgb('--text'), a = rgb('--accent'), b = rgb('--accent2'), wh = [255, 255, 255];
    if (lum(bg) < 140) return {dark: true, a: a, b: b, c: mix(b, wh, .35), i: mix(a, tx, .35), snow: mix(mix(tx, wh, .5), b, .15)};
    return {dark: false, a: mix(a, tx, .3), b: mix(b, tx, .4), c: mix(a, tx, .62), i: mix(a, tx, .5), snow: mix(a, tx, .5)};
  }

  /* ================= WebGL: общий каркас шейдеров ================= */
  var VS = 'attribute vec2 p;void main(){gl_Position=vec4(p,0.,1.);}';
  var HEAD = [
    '#ifdef GL_FRAGMENT_PRECISION_HIGH', 'precision highp float;', '#else', 'precision mediump float;', '#endif',
    // uR — размер «экрана» в CSS-пикселях, uPx — пикселей холста на CSS-пиксель, uM — указатель (y снизу), uOn — он есть (0…1),
    // uV — его скорость, uHold — сколько держат палец/кнопку, uS — прокрутка (−1…1),
    // uTaps — до четырёх последних касаний (x, y, возраст, есть): волны от них живут одновременно и накладываются, как в «Точках»,
    // uO — до четырёх своих настроек фона (ползунки на странице «Оформление»)
    'uniform vec2 uR,uM,uV;uniform float uT,uPx,uK,uD,uOn,uHold,uS;uniform vec4 uTaps[4],uO;uniform vec3 uA,uB,uC,uI;',
    'float h21(vec2 p){p=fract(p*vec2(123.34,456.21));p+=dot(p,p+45.32);return fract(p.x*p.y);}',
    'float vn(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(h21(i),h21(i+vec2(1.,0.)),f.x),mix(h21(i+vec2(0.,1.)),h21(i+1.),f.x),f.y);}',
    'float fbm(vec2 p){float s=0.,a=.5;for(int i=0;i<4;i++){s+=a*vn(p);p=mat2(1.6,1.2,-1.2,1.6)*p;a*=.5;}return s;}',
    'mat2 rot(float a){float c=cos(a),s=sin(a);return mat2(c,s,-s,c);}',
    // кольца от всех живых касаний, сложенные вместе
    'float tapRing(vec2 fc,float sp,float w,float fade){float s=0.;for(int i=0;i<4;i++){vec4 T=uTaps[i];if(T.w>.5){float d=length(fc-T.xy)-T.z*sp;s+=exp(-d*d/w)*exp(-T.z*fade);}}return s;}',
    'vec4 outc(vec3 c,float a){a=clamp(a*uK,0.,1.);return vec4(c*a,a);}', ''
  ].join('\n');
  var UN = ['uR', 'uM', 'uV', 'uT', 'uPx', 'uK', 'uD', 'uOn', 'uHold', 'uS', 'uTaps', 'uO', 'uA', 'uB', 'uC', 'uI'];
  /* Касания: фон помнит до четырёх последних (I.taps, от старого к новому), каждое затухает само.
     Пятое вытесняет самое старое, совсем угасшие (старше TAP_LIFE секунд фона) выбрасываются. */
  var TAP_MAX = 4, TAP_LIFE = 6;
  function liveTaps(I, life) {
    var r = [];
    for (var i = 0; i < I.taps.length; i++) { var q = I.taps[i], a = I.t - q.t; if (a < life) r.push({x: q.x, y: q.y, a: a}); }
    return r;
  }
  function glCtx(c) {
    var o = {alpha: true, premultipliedAlpha: true, antialias: false, depth: false, stencil: false, preserveDrawingBuffer: false, powerPreference: 'low-power'};
    try { return c.getContext('webgl', o) || c.getContext('experimental-webgl', o); } catch (e) { return null; }
  }
  function prog(gl, fs) {
    function sh(type, src) {
      var s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s);
      if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) { if (window.console) console.warn('livebg:', gl.getShaderInfoLog(s)); return null; }
      return s;
    }
    var v = sh(gl.VERTEX_SHADER, VS), f = sh(gl.FRAGMENT_SHADER, HEAD + fs);
    if (!v || !f) return null;
    var p = gl.createProgram(); gl.attachShader(p, v); gl.attachShader(p, f); gl.bindAttribLocation(p, 0, 'p'); gl.linkProgram(p);
    if (!gl.getProgramParameter(p, gl.LINK_STATUS)) return null;
    var u = {}; UN.forEach(function (n) { u[n] = gl.getUniformLocation(p, n); });
    var b = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, b); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
    return {p: p, u: u, b: b};
  }
  function glDraw(gl, pr, I) {
    var u = pr.u, c = I.col, P = I.P, TA = I.tb || (I.tb = new Float32Array(TAP_MAX * 4));
    for (var i = 0; i < TAP_MAX; i++) {
      var q = I.taps[i];
      TA[i * 4] = q ? q.x : 0; TA[i * 4 + 1] = q ? I.H - q.y : 0; TA[i * 4 + 2] = q ? I.t - q.t : 0; TA[i * 4 + 3] = q ? 1 : 0;
    }
    gl.viewport(0, 0, gl.drawingBufferWidth, gl.drawingBufferHeight);
    gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT);
    gl.useProgram(pr.p); gl.bindBuffer(gl.ARRAY_BUFFER, pr.b); gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0);
    gl.uniform2f(u.uR, I.W, I.H); gl.uniform1f(u.uPx, I.px); gl.uniform1f(u.uT, I.t);
    gl.uniform2f(u.uM, P.x, I.H - P.y); gl.uniform2f(u.uV, P.vx, -P.vy); gl.uniform1f(u.uOn, P.on); gl.uniform1f(u.uHold, P.hold);
    gl.uniform1f(u.uS, I.sn); gl.uniform4fv(u.uTaps, TA);
    gl.uniform3f(u.uA, c.a[0] / 255, c.a[1] / 255, c.a[2] / 255); gl.uniform3f(u.uB, c.b[0] / 255, c.b[1] / 255, c.b[2] / 255);
    gl.uniform3f(u.uC, c.c[0] / 255, c.c[1] / 255, c.c[2] / 255); gl.uniform3f(u.uI, c.i[0] / 255, c.i[1] / 255, c.i[2] / 255);
    gl.uniform1f(u.uD, c.dark ? 1 : 0); gl.uniform1f(u.uK, I.k); gl.uniform4f(u.uO, I.ov[0], I.ov[1], I.ov[2], I.ov[3]);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
  }

  /* ================= фоны ================= */
  var DEFS = {};

  /* --- Силовые линии (Flux Lines): светящиеся линии уровня в «магнитной жидкости»; указатель-магнит проявляет и закручивает их --- */
  DEFS.flux = {res: .6, k: 1, lk: .45, tp: [.68, .42],
    opts: [{k: 'lines', n: 'Линий', min: 4, max: 16, step: 1, v: 9}, {k: 'scale', n: 'Масштаб узора', min: .5, max: 2, step: .05, v: 1, f: 'x'},
      {k: 'swirl', n: 'Закрутка', min: 0, max: 2.5, step: .1, v: 1, f: 'x'}], gl: [
    'void main(){',
    ' vec2 fc=gl_FragCoord.xy/uPx;float s=min(uR.x,uR.y);',
    ' vec2 p=(fc-.5*uR)/s*2.4*uO.y, m=(uM-.5*uR)/s*2.4*uO.y;float t=uT*.04;',
    ' vec2 gp=vec2(sin(t*1.9)*1.3,cos(t*1.4)*.8);',                       // «призрачный» магнит бродит сам
    ' float r1=length(p-m),r2=length(p-gp);',
    ' float w1=uOn*1.7*uO.z*exp(-r1*r1*1.3),w2=.9*uO.z*exp(-r2*r2*1.1);',
    ' p=m+rot(w1)*(p-m);p=gp+rot(w2)*(p-gp);',
    ' vec2 q=vec2(fbm(p*.8+vec2(0.,t)),fbm(p*.8+vec2(4.7,1.3)-t));',
    ' float n=fbm(p*.7+q*1.7+vec2(t*.7,-t*.5)+vec2(0.,uS*.25));',
    ' float f=fract(n*uO.x),l=min(f,1.-f)*2.;',
    ' float core=pow(1.-l,16.),halo=pow(1.-l,4.)*.2;',
    ' float rv=.2+.8*clamp(uOn*exp(-r1*r1*.8)+w2*.4+tapRing(fc,380.,2600.,1.2),0.,1.);',
    ' gl_FragColor=outc(mix(uA,uC,core*rv),(core+halo)*rv*.75);',
    '}'].join('\n')};

  /* --- Полутон (Pattern Waves): точки полутона на «шёлке», который колышется; свет идёт за указателем --- */
  DEFS.halftone = {res: 1.25, k: 1, lk: .38, tp: [.3, .4],
    opts: [{k: 'gap', n: 'Шаг точек', min: 6, max: 20, step: 1, v: 10, f: 'px'}, {k: 'dot', n: 'Размер точек', min: .4, max: 1.5, step: .05, v: 1, f: 'x'},
      {k: 'folds', n: 'Складки', min: .4, max: 2, step: .05, v: 1, f: 'x'}], gl: [
    'void main(){',
    ' vec2 fc=gl_FragCoord.xy/uPx;float G=uO.x;',
    ' vec2 cc=(floor(fc/G)+.5)*G,f=fc-cc;float s=min(uR.x,uR.y)/uO.z;vec2 u=cc/s;float t=uT*.3+uS*.4;',
    ' vec2 A=vec2(6.3,3.9),B=vec2(-4.2,8.7),C=vec2(11.,-7.2);',
    ' vec2 gr=.5*cos(dot(A,u)+t)*A+.32*cos(dot(B,u)-t*.8)*B+.14*cos(dot(C,u)+t*1.25)*C;',
    ' vec2 mu=uM/s,dm=u-mu;gr-=dm*exp(-dot(dm,dm)*14.)*uOn*9.;',          // бугорок под указателем
    ' vec2 tg=vec2(0.);for(int i=0;i<4;i++){vec4 T=uTaps[i];if(T.w>.5){vec2 dv=u-T.xy/s;float d=length(dv)+1e-4,R=T.z*.55;tg+=dv/d*sin((d-R)*30.)*exp(-(d-R)*(d-R)*90.)*exp(-T.z*1.1)*6.;}}',
    ' float tl=length(tg);gr+=tl>8.?tg*(8./tl):tg;',                       // волны касаний складываются, но в одном месте не вспыхивают слишком сильно
    ' vec3 n=normalize(vec3(-gr*.16,1.));',
    ' vec2 ld=mix(vec2(cos(t*.21),sin(t*.17))*.8,(mu-u)*1.6,uOn*.6);',      // свет медленно обходит по кругу, у указателя — от него
    ' float lit=max(dot(n,normalize(vec3(ld,.8))),0.);',
    ' float b=smoothstep(.5,1.,lit),r=min(G*.5,G*.5*(.16+.64*b)*uO.y),aa=.75/uPx;',
    ' float dm2=smoothstep(r+aa,r-aa,length(f));',
    ' gl_FragColor=outc(mix(mix(uA,uB,b),uC,b*b*.35),dm2*(.32+.68*b));',
    '}'].join('\n')};

  /* --- Чешуя (Micro Slats): море крошечных пластинок в перспективе, на гребнях вспыхивают блики --- */
  DEFS.slats = {res: 1.25, k: 1, tp: [.62, .78],
    opts: [{k: 'size', n: 'Размер пластинок', min: .5, max: 2, step: .05, v: 1, f: 'x'}, {k: 'glint', n: 'Блики', min: 0, max: 2, step: .05, v: 1, f: 'x'},
      {k: 'sea', n: 'Высота моря', min: .4, max: .85, step: .01, v: .64, f: '%'}], gl: [
    'void main(){',
    ' vec2 fc=gl_FragCoord.xy/uPx;float hz=uR.y*uO.z,py=hz-fc.y;',
    ' if(py<1.){gl_FragColor=vec4(0.);return;}',
    ' float sc=uR.y*.35;vec2 q=vec2((fc.x-.5*uR.x)/py,sc/py);',
    ' vec2 cs=vec2(.04,.012)*uO.x,id=floor(q/cs),q0=(id+.5)*cs,ce=q/cs-id-.5;',
    ' float t=uT*.55+uS*.6;',
    ' float ph=q0.y*7.-t+sin(q0.x*2.3+t*.3)*1.1;',
    ' float sl=cos(ph)*2.4+.6*cos(q0.x*3.1+q0.y*4.3+t*.8);',
    ' float psy=sc/q0.y;vec2 cp=vec2(.5*uR.x+q0.x*psy,hz-psy);',               // где эта пластинка на экране
    ' vec2 dm=cp-uM;sl+=uOn*exp(-dot(dm,dm)/(2.*120.*120.))*3.*sin(t*3.+q0.x*40.+q0.y*30.);',
    ' sl+=min(tapRing(cp,300.,1800.,1.),1.5)*4.;',
    ' float gn=pow(clamp(.5+.5*sin(sl*.9+1.3+q0.x*.4),0.,1.),10.);',
    ' float fx=1./py/cs.x,fz=sc/(py*py)/cs.y,rx=.36,rz=.2;',                   // размер пикселя в долях пластинки — против ряби
    ' float m=smoothstep(rx+fx,rx-fx,abs(ce.x))*smoothstep(rz+fz,rz-fz,abs(ce.y));',
    ' float aa=clamp(max(fx,fz)*2.-.4,0.,1.);m=mix(m,4.*rx*rz,aa);',
    ' float fade=smoothstep(0.,uR.y*.32,py)*(1.-aa*.55);',
    ' float gg=gn*uO.y;gl_FragColor=outc(mix(uA,uC,min(gg,1.)),m*(.1+.9*gg)*fade);',
    '}'].join('\n')};

  /* --- Атлас (Gradient Waves): слои атласных волн уходят к дымке горизонта; свет следует за указателем, от касания волны вздымаются --- */
  DEFS.satin = {res: .5, k: 1, lk: .5, tp: [.7, .7],
    opts: [{k: 'layers', n: 'Слоёв', min: 2, max: 6, step: 1, v: 6}, {k: 'amp', n: 'Высота волн', min: .3, max: 2, step: .05, v: 1, f: 'x'},
      {k: 'sheen', n: 'Блеск', min: .3, max: 2, step: .05, v: 1, f: 'x'}], gl: [
    'void main(){',
    ' vec2 fc=gl_FragCoord.xy/uPx;float t=uT*.18+uS*.5;',
    ' float sw=0.;for(int j=0;j<4;j++){if(uTaps[j].w>.5)sw+=exp(-uTaps[j].z*1.1)*.9;}sw=min(sw,1.3);',
    ' float lx=mix(uR.x*(.5+.32*sin(uT*.07)),uM.x,uOn);',
    ' float v=0.,top=0.;vec3 c=uA;bool hit=false;',
    ' for(int i=0;i<6;i++){',
    '  float fi=float(i);if(fi>=uO.x)break;float dep=1.-fi/uO.x;',
    '  float k=(1.1+fi*.4)*6.2832/uR.x;',
    '  float y=uR.y*(.1+fi*.12)+uR.y*(.04-fi*.004)*uO.y*(1.+sw*dep)*(sin(fc.x*k+t*(1.+fi*.2)+fi*1.7)+.3*sin(fc.x*k*2.3-t*1.3+fi));',
    '  top=y;',
    '  if(!hit&&fc.y<y){hit=true;float dd=y-fc.y;',
    '   float sheen=exp(-dd/(uR.y*.05)),body=exp(-dd/(uR.y*.18))*.16;',
    '   float lt=exp(-pow((fc.x-lx)/(uR.x*.22),2.))*(1.+sw*1.5);',
    '   v=(sheen*(.35+.9*lt)*uO.z+body)*(.3+.7*dep);c=mix(uA,uC,clamp(sheen*lt,0.,1.));}',
    ' }',
    ' if(!hit){v=exp(-(fc.y-top)/(uR.y*.07))*.18;c=uB;}',                       // дымка над последней волной
    ' gl_FragColor=outc(c,v*.45);',
    '}'].join('\n')};

  /* --- Расплав (Molten Metal): вьющиеся жилы с раскалёнными сердцевинами; под указателем греются, от касания вспыхивают --- */
  DEFS.molten = {res: .5, k: 1, lk: .45, tp: [.35, .55],
    opts: [{k: 'scale', n: 'Масштаб узора', min: .5, max: 2, step: .05, v: 1, f: 'x'}, {k: 'width', n: 'Толщина жил', min: .5, max: 2.5, step: .05, v: 1, f: 'x'},
      {k: 'heat', n: 'Жар', min: .3, max: 2, step: .05, v: 1, f: 'x'}], gl: [
    'void main(){',
    ' vec2 fc=gl_FragCoord.xy/uPx;float s=min(uR.x,uR.y);',
    ' vec2 q=(fc-.5*uR)/s*2.*uO.x;float t=uT*.05;',
    ' q+=.35*vec2(sin(q.y*1.9+t*2.1),cos(q.x*1.6-t*1.7));q=rot(t*.3)*q;',
    ' q+=.25*vec2(sin(q.y*3.1-t*1.3),cos(q.x*2.7+t*1.9))+vec2(0.,uS*.2);',
    ' float n1=fbm(q*1.1+vec2(t,-t*.6))-.5,n2=fbm(q*2.1-vec2(t*.8,t*1.1)+3.3)-.5;',
    ' vec2 dm=fc-uM;float hm=uOn*exp(-dot(dm,dm)/(2.*150.*150.));',
    ' float fl=0.;for(int i=0;i<4;i++){vec4 T=uTaps[i];if(T.w>.5){float d=length(fc-T.xy),R=80.+T.z*260.;fl+=exp(-T.z*1.4)*exp(-d*d/(2.*R*R));}}',
    ' float heat=clamp(hm+fl,0.,1.5)*uO.z+max(0.,uO.z-1.)*.4;',
    ' float a1=1.-smoothstep(0.,.035*uO.y*(1.+heat*1.2),abs(n1)),a2=1.-smoothstep(0.,.022*uO.y*(1.+heat),abs(n2));',
    ' float core=pow(a1,3.)+.6*pow(a2,3.),glow=a1*.25+a2*.12;',
    ' vec3 c=mix(uA,uB,clamp(core,0.,1.));c=mix(c,uC,clamp(core*core*(.25+.75*heat),0.,1.));',
    ' gl_FragColor=outc(c,(core*(.55+.45*heat)+glow*(.7+heat))*.8);',
    '}'].join('\n')};

  /* --- Сканер (Scanner): муаровые линии, по ним проходит луч; под указателем — линза, от касания — круг-пинг --- */
  DEFS.scanner = {res: .75, k: 1, tp: [.3, .6],
    opts: [{k: 'freq', n: 'Частота линий', min: .5, max: 2, step: .05, v: 1, f: 'x'}, {k: 'beam', n: 'Луч', min: 0, max: 2, step: .05, v: 1, f: 'x'},
      {k: 'lens', n: 'Линза', min: 0, max: 2, step: .05, v: 1, f: 'x'}], gl: [
    'void main(){',
    ' vec2 fc=gl_FragCoord.xy/uPx;vec2 d=fc-uM;float r=length(d);',
    ' float lens=uOn*uO.z*exp(-r*r/(2.*120.*120.));vec2 sp=fc-d*lens*.35;',
    ' float t=uT;',
    ' float g1=.5+.5*sin(sp.y*.36*uO.x+sin(sp.x*.0035+t*.12)*7.+uS*2.);',
    ' float g2=.5+.5*sin(sp.y*.352*uO.x+sp.x*.009-t*.09);',
    ' float lines=pow(g1,16.)*.8+pow(g2,16.)*.55;',
    ' float sy=uR.y*(1.08-fract(t/13.)*1.16),ab=fc.y-sy;',                   // луч идёт сверху вниз
    ' float trail=ab>0.?exp(-ab/(uR.y*.28)):exp(ab/8.);',
    ' float beam=exp(-ab*ab/18.),ping=min(tapRing(fc,460.,900.,1.3),1.5);',
    ' float vis=.1+.9*clamp(trail*uO.y+ping+lens*.6,0.,1.);',
    ' float crt=.84+.16*sin(fc.y*3.1416);',
    ' gl_FragColor=outc(mix(uA,uC,clamp(trail*lines+beam,0.,1.)),(lines*vis*crt+beam*.18*uO.y+ping*.15)*.6);',
    '}'].join('\n')};

  /* --- Феррожидкость (Ferrofluid): глянцевая магнитная жидкость, по ней катятся волны шипов; указатель поднимает «корону» --- */
  DEFS.ferro = {res: .75, k: 1, tp: [.6, .5],
    opts: [{k: 'size', n: 'Размер шипов', min: .6, max: 1.8, step: .05, v: 1, f: 'x'}, {k: 'height', n: 'Высота шипов', min: .3, max: 2, step: .05, v: 1, f: 'x'},
      {k: 'gloss', n: 'Блеск', min: .3, max: 2, step: .05, v: 1, f: 'x'}], gl: [
    'float hgt(vec2 p){',
    ' float S=24.*uO.x;vec2 r=vec2(1.,1.7320508),h=r*.5;',
    ' vec2 a=mod(p/S,r)-h,b=mod(p/S-h,r)-h,gv=dot(a,a)<dot(b,b)?a:b;',
    ' vec2 c=(p/S-gv)*S;float t=uT*.35+uS*.8;',
    ' float sw=smoothstep(.25,1.,(.5+.5*sin(c.x*.006+c.y*.004-t))*(.5+.5*sin(c.y*.007-t*.6+1.3))*1.6);',
    ' vec2 dm=c-uM;float cr=uOn*exp(-dot(dm,dm)/(2.*130.*130.));',
    ' float amp=clamp(sw*.7+cr*1.2+tapRing(c,300.,2500.,1.2),0.,1.4);',
    ' return pow(max(0.,1.-length(gv)/.55),2.2)*amp*uO.y+.15*sin(p.x*.01+t*.8)*sin(p.y*.012-t*.5);',
    '}',
    'void main(){',
    ' vec2 fc=gl_FragCoord.xy/uPx;',
    ' float h=hgt(fc),hx=hgt(fc+vec2(1.,0.)),hy=hgt(fc+vec2(0.,1.));',
    ' vec3 n=normalize(vec3((h-hx)*18.,(h-hy)*18.,1.));',
    ' float spec=pow(max(dot(reflect(-normalize(vec3(-.45,.55,.7)),n),vec3(0.,0.,1.)),0.),28.);',
    ' float rim=pow(1.-n.z,1.5);',
    ' gl_FragColor=outc(mix(uA,uC,min(1.,spec*uO.z)),(spec*uO.z+rim*.45)*.85);',
    '}'].join('\n')};

  /* --- Снег (Pixel Snow): пиксельные снежинки в три слоя глубины; указатель и палец разметают их, прокрутка сдвигает слои --- */
  function flake(I, y) {
    var l = Math.random() < .5 ? 0 : Math.random() < .65 ? 1 : 2;
    return {x: Math.random() * I.W, y: y, l: l, s: l === 2 ? (Math.random() * 3) | 0 : 0, w: .3 + Math.random() * .6, ph: Math.random() * TAU, vx: 0, vy: 0};
  }
  DEFS.snow = {k: 1, tv: 1.4,
    opts: [{k: 'count', n: 'Снежинок', min: .3, max: 2.5, step: .05, v: 1, f: 'x', re: 1}, {k: 'wind', n: 'Ветер', min: -2, max: 2, step: .1, v: 0},
      {k: 'size', n: 'Размер', min: .5, max: 2, step: .05, v: 1, f: 'x'}],
    init: function (I) { var n = Math.round(clamp(I.W * I.H / 6500 * I.o.count, 12, 850)); I.d.f = []; for (var i = 0; i < n; i++) I.d.f.push(flake(I, Math.random() * I.H)); },
    frame: function (I) {
      var g = I.g, P = I.P, dt = I.dt, f = I.d.f, U = [2, 3, 4].map(function (u) { return Math.max(1, Math.round(u * I.o.size)); }), SP = [12, 20, 32], AL = I.col.dark ? [.2, .34, .5] : [.18, .3, .44];
      var cells = [[], [], []], damp = Math.exp(-dt * 1.8);
      g.clearRect(0, 0, I.W, I.H);
      for (var i = 0; i < f.length; i++) {
        var p = f[i], L = p.l, u = U[L];
        if (P.on > .03) {
          var dx = p.x - P.x, dy = p.y - P.y, d2 = dx * dx + dy * dy, R = 120 + L * 20;
          if (d2 < R * R) {
            var d = Math.sqrt(d2) || 1, q = (1 - d / R) * P.on * dt * (.6 + L * .3);
            p.vx += (dx / d * 260 + P.vx * .25) * q; p.vy += (dy / d * 120 + P.vy * .15) * q;
          }
        }
        p.vx *= damp; p.vy *= damp;
        p.y += (SP[L] + p.vy - I.sv * .05 * (L + 1)) * dt;
        p.x += (Math.sin(I.t * p.w + p.ph) * (4 + L * 3) + p.vx + I.o.wind * (10 + L * 8)) * dt;
        if (p.y > I.H + 10) { p.y = -10; p.x = Math.random() * I.W; } else if (p.y < -14) { p.y = I.H + 8; p.x = Math.random() * I.W; }
        if (p.x < -10) p.x += I.W + 20; else if (p.x > I.W + 10) p.x -= I.W + 20;
        cells[L].push(Math.round(p.x / u) * u, Math.round(p.y / u) * u, p.s);
      }
      for (L = 0; L < 3; L++) {
        var c = cells[L]; u = U[L];
        g.fillStyle = css(I.col.snow, AL[L] * I.k);
        for (var j = 0; j < c.length; j += 3) {
          var X = c[j], Y = c[j + 1], s = c[j + 2];
          g.fillRect(X, Y, u, u);
          if (s === 1) { g.fillRect(X - u, Y, u, u); g.fillRect(X + u, Y, u, u); g.fillRect(X, Y - u, u, u); g.fillRect(X, Y + u, u, u); }
          else if (s === 2) { g.fillRect(X - u, Y - u, u, u); g.fillRect(X + u, Y - u, u, u); g.fillRect(X - u, Y + u, u, u); g.fillRect(X + u, Y + u, u, u); }
        }
      }
    },
    tap: function (I, x, y) {
      I.d.f.forEach(function (p) {
        var dx = p.x - x, dy = p.y - y, d = Math.sqrt(dx * dx + dy * dy) || 1;
        if (d < 170) { var q = (1 - d / 170) * (1 + p.l * .4); p.vx += dx / d * 140 * q; p.vy += dy / d * 90 * q; }
      });
    }};

  /* --- Галактика (Galaxy): медленный полёт сквозь мерцающие звёзды; звёзды расступаются перед указателем, касание — короткий прыжок --- */
  // звезда рождается в «окне» экрана на глубине 1 (координаты — в пикселях на этой глубине), дальше летит к зрителю
  function star(I, z) {
    return {x: (Math.random() - .5) * I.W * 1.15, y: (Math.random() - .5) * I.H * 1.15, z: z, ph: Math.random() * TAU, tw: .6 + Math.random() * 1.6, h: Math.random() < .7 ? 0 : Math.random() < .5 ? 1 : 2, ox: 0, oy: 0};
  }
  DEFS.galaxy = {k: 1, tv: 1.4,
    opts: [{k: 'count', n: 'Звёзд', min: .3, max: 2, step: .05, v: 1, f: 'x', re: 1}, {k: 'twinkle', n: 'Мерцание', min: 0, max: 1, step: .05, v: .35, f: '%'},
      {k: 'size', n: 'Размер звёзд', min: .5, max: 2.5, step: .05, v: 1, f: 'x'}],
    init: function (I) {
      var n = Math.round(clamp(I.W * I.H / 3000 * I.o.count, 30, 960)); I.d.s = [];
      for (var i = 0; i < n; i++) I.d.s.push(star(I, .15 + Math.random() * .85));
      I.d.warp = 0; I.d.rot = 0; I.d.cx = I.W / 2; I.d.cy = I.H / 2;
    },
    frame: function (I) {
      var D = I.d, g = I.g, dt = I.dt, P = I.P, W = I.W, H = I.H;
      D.warp *= Math.exp(-dt * 1.3);
      var sp = .028 + D.warp * .9 + Math.min(.25, Math.abs(I.sv) / 9000);
      D.rot += dt * .012;
      var tx = W / 2 - (P.x - W / 2) * .05 * P.on, ty = H / 2 - (P.y - H / 2) * .05 * P.on, e = Math.min(1, dt * 2);
      D.cx += (tx - D.cx) * e; D.cy += (ty - D.cy) * e;
      g.clearRect(0, 0, W, H);
      var cs = Math.cos(D.rot), sn = Math.sin(D.rot), cols = [I.col.c, I.col.a, I.col.b], base = (I.col.dark ? .95 : .8) * I.k, rel = Math.exp(-dt * .8);
      for (var i = 0; i < D.s.length; i++) {
        var s = D.s[i];
        s.z -= sp * dt;
        if (s.z < .03) { D.s[i] = star(I, 1); continue; }
        var x = s.x * cs - s.y * sn, y = s.x * sn + s.y * cs;
        var sx = D.cx + x / s.z + s.ox, sy = D.cy + y / s.z + s.oy;
        if (P.on > .03) {
          var dx = sx - P.x, dy = sy - P.y, d2 = dx * dx + dy * dy;
          if (d2 < 19600) { var d = Math.sqrt(d2) || 1, q = (1 - d / 140) * P.on * 90 * dt; s.ox += dx / d * q; s.oy += dy / d * q; }
        }
        s.ox *= rel; s.oy *= rel;
        if (sx < -30 || sx > W + 30 || sy < -30 || sy > H + 30) { D.s[i] = star(I, 1); continue; }
        var dep = 1 - s.z, a = (.55 + .45 * Math.pow(dep, 1.2)) * (1 - I.o.twinkle + I.o.twinkle * Math.sin(I.t * s.tw + s.ph)) * base, r = (.55 + dep * 1.8) * I.o.size;
        if (D.warp > .08) {
          var zt = s.z + sp * .35, tx2 = D.cx + x / zt + s.ox, ty2 = D.cy + y / zt + s.oy;
          g.strokeStyle = css(cols[s.h], a); g.lineWidth = r; g.beginPath(); g.moveTo(tx2, ty2); g.lineTo(sx, sy); g.stroke();
        } else {
          g.fillStyle = css(cols[s.h], a);
          // мелкие звёзды — целыми пикселями: дробные размываются сглаживанием в бледное пятнышко
          if (r < 1.2) { var z1 = r < .85 ? 1 : 2; g.fillRect(Math.round(sx), Math.round(sy), z1, z1); } else { g.beginPath(); g.arc(sx, sy, r, 0, TAU); g.fill(); }
        }
      }
    },
    tap: function (I) { I.d.warp = Math.min(1, I.d.warp + .55); }};

  /* --- Частицы (Particles): объёмное облако светящихся точек с линиями-созвездиями; поворачивается к указателю, от касания разлетается --- */
  function glowSprite(c1, c2) {
    var s = document.createElement('canvas'); s.width = s.height = 32;
    var x = s.getContext('2d'), gr = x.createRadialGradient(16, 16, 0, 16, 16, 16);
    gr.addColorStop(0, css(c1, 1)); gr.addColorStop(.25, css(c2, .55)); gr.addColorStop(1, css(c2, 0));
    x.fillStyle = gr; x.fillRect(0, 0, 32, 32); return s;
  }
  DEFS.particles = {k: 1, tv: 1.4,
    opts: [{k: 'count', n: 'Огоньков', min: .3, max: 2, step: .05, v: 1, f: 'x', re: 1}, {k: 'links', n: 'Связи', min: 0, max: 2, step: .05, v: 1, f: 'x'},
      {k: 'size', n: 'Размер', min: .5, max: 2, step: .05, v: 1, f: 'x'}],
    theme: function (I) { I.d.spr = glowSprite(I.col.c, I.col.a); },
    init: function (I) {
      var n = Math.round(clamp(I.W * I.H / 12000 * I.o.count, 15, 260)), p = [];
      for (var i = 0; i < n; i++) {
        var u = Math.random() * 2 - 1, a = Math.random() * TAU, r = Math.cbrt(Math.random()), q = Math.sqrt(1 - u * u);
        var x = q * Math.cos(a) * r, y = u * r, z = q * Math.sin(a) * r;
        p.push({x: x, y: y, z: z, hx: x, hy: y, hz: z, vx: 0, vy: 0, vz: 0, ph: Math.random() * TAU, tw: .5 + Math.random()});
      }
      I.d.p = p; I.d.ax = .35; I.d.ay = 0; I.d.tx = 0; I.d.ty = 0;
      if (!I.d.spr) I.d.spr = glowSprite(I.col.c, I.col.a);
    },
    frame: function (I) {
      var D = I.d, g = I.g, dt = I.dt, P = I.P, W = I.W, H = I.H, p = D.p, n = p.length;
      D.ay += dt * .035 + I.sn * dt * .4;
      var e = Math.min(1, dt * 1.5);
      D.tx += (((P.y / H) - .5) * .5 * P.on - D.tx) * e; D.ty += (((P.x / W) - .5) * .6 * P.on - D.ty) * e;
      var ax = D.ax + D.tx, ay = D.ay + D.ty, ca = Math.cos(ax), sa = Math.sin(ax), cb = Math.cos(ay), sb = Math.sin(ay);
      var R = Math.max(W, H) * .62, sx = new Float32Array(n), sy = new Float32Array(n), dep = new Float32Array(n), sp = Math.exp(-dt * 1.2);
      for (var i = 0; i < n; i++) {
        var q = p[i];
        q.vx += (q.hx - q.x) * dt * .6; q.vy += (q.hy - q.y) * dt * .6; q.vz += (q.hz - q.z) * dt * .6;
        q.vx *= sp; q.vy *= sp; q.vz *= sp; q.x += q.vx * dt; q.y += q.vy * dt; q.z += q.vz * dt;
        var x1 = q.x * cb + q.z * sb, z1 = -q.x * sb + q.z * cb, y1 = q.y * ca - z1 * sa, z2 = q.y * sa + z1 * ca;
        var ps = 2.4 / (2.4 + z2);
        sx[i] = W / 2 + x1 * R * ps; sy[i] = H / 2 + y1 * R * ps; dep[i] = clamp((1 - z2) / 2, 0, 1);
      }
      g.clearRect(0, 0, W, H);
      var B = [[], [], [], []], TH = .34 * I.o.links, kk = I.k * (I.col.dark ? 1 : .9);
      for (i = 0; i < n; i++) for (var j = i + 1; j < n; j++) {
        var dx = p[i].x - p[j].x, dy = p[i].y - p[j].y, dz = p[i].z - p[j].z, d2 = dx * dx + dy * dy + dz * dz;
        if (d2 < TH * TH) { var w = Math.pow(1 - Math.sqrt(d2) / TH, 1.5) * Math.min(dep[i], dep[j]); B[Math.min(3, w * 5 | 0)].push(sx[i], sy[i], sx[j], sy[j]); }
      }
      if (P.on > .05) for (i = 0; i < n; i++) {                                // созвездие тянется к указателю
        var ex = sx[i] - P.x, ey = sy[i] - P.y, dd = ex * ex + ey * ey;
        if (dd < 160 * 160) B[Math.min(3, (1 - Math.sqrt(dd) / 160) * P.on * 4 | 0)].push(sx[i], sy[i], P.x, P.y);
      }
      g.lineWidth = .8;
      for (var b = 0; b < 4; b++) {
        if (!B[b].length) continue;
        g.strokeStyle = css(I.col.i, (b + .6) * .09 * kk); g.beginPath();
        for (var m = 0; m < B[b].length; m += 4) { g.moveTo(B[b][m], B[b][m + 1]); g.lineTo(B[b][m + 2], B[b][m + 3]); }
        g.stroke();
      }
      for (i = 0; i < n; i++) {
        var s = (4 + dep[i] * 12) * I.o.size;
        g.globalAlpha = clamp((.3 + .7 * dep[i]) * (.65 + .35 * Math.sin(I.t * p[i].tw + p[i].ph)) * .9 * kk, 0, 1);
        g.drawImage(D.spr, sx[i] - s / 2, sy[i] - s / 2, s, s);
      }
      g.globalAlpha = 1;
    },
    tap: function (I, x, y) {
      var c = Math.max(I.W, I.H) * .62, ux = (x - I.W / 2) / c, uy = (y - I.H / 2) / c;
      I.d.p.forEach(function (q) { var dx = q.x - ux, dy = q.y - uy, d = Math.sqrt(dx * dx + dy * dy + q.z * q.z) || 1, f = Math.max(0, 1 - d) * .9; q.vx += dx / d * f; q.vy += dy / d * f; q.vz += q.z / d * f; });
    }};

  /* --- Нити (Threads): пучок нитей; к краям распушается, перед указателем расступается, касание пускает волну --- */
  DEFS.threads = {k: 1,
    opts: [{k: 'count', n: 'Нитей', min: 8, max: 48, step: 1, v: 24}, {k: 'amp', n: 'Волна', min: .2, max: 2.5, step: .05, v: 1, f: 'x'},
      {k: 'fray', n: 'Распушение', min: 0, max: 2.5, step: .05, v: 1, f: 'x'}],
    frame: function (I) {
      var g = I.g, P = I.P, W = I.W, H = I.H, t = I.t, n = Math.max(4, Math.round(I.o.count * (I.W < 700 ? .67 : 1))), st = I.W < 700 ? 12 : 9, TL = liveTaps(I, 3);
      g.clearRect(0, 0, W, H); g.lineWidth = I.W < 700 ? .8 : 1;
      function yAt(x, i, o) {
        var u = x / W, e = Math.pow(Math.abs(u - .5) * 2, 1.6);
        return H * (.6 + o * (.16 + .22 * e * I.o.fray)) + H * .05 * I.o.amp * (Math.sin(u * 5.1 + t * .32 + i * .19) * (.5 + .5 * e) + .45 * Math.sin(u * 12.7 - t * .41 + i * .47) * e + .25 * Math.sin(u * 2.3 + t * .17 + i * .05)) + I.sn * 22 * o;
      }
      for (var i = 0; i < n; i++) {
        var o = i / (n - 1) - .5, side = 0, mag = 0;
        if (P.on > .02) {                                  // сторону, куда отвести нить, решаем для всей нити — иначе она рвётся
          var dyp = yAt(P.x, i, o) - P.y; side = dyp >= 0 ? 1 : -1; mag = Math.max(0, 90 - Math.abs(dyp)) * .85 * P.on;
        }
        g.beginPath();
        for (var x = -st; x <= W + st; x += st) {
          var y = yAt(x, i, o);
          if (mag) { var dxp = x - P.x; y += side * mag * Math.exp(-dxp * dxp / 24200); }
          if (TL.length) {                                   // волны от всех живых касаний складываются
            var wv = 0;
            for (var m = 0; m < TL.length; m++) { var dd = Math.abs(x - TL[m].x) - TL[m].a * 420; wv += 26 * Math.exp(-TL[m].a * 1.3) * Math.exp(-dd * dd / 16200) * Math.sin(dd * .045 + i * .3); }
            y += clamp(wv, -40, 40);
          }
          if (x === -st) g.moveTo(x, y); else g.lineTo(x, y);
        }
        g.strokeStyle = css(mix(I.col.a, I.col.b, i / n), (.14 + .3 * (1 - Math.abs(o) * 1.6)) * I.k);
        g.stroke();
      }
    }};

  /* --- Волокна (Ghost Fibers): ленты из тонких светящихся волокон закручиваются и плывут; дальние — тусклее и мягче --- */
  var RIB = [
    {y: .24, a: .07, k: .55, w: .09, tw: 1.6, ts: .13, wd: .07, ph: 0},
    {y: .56, a: .09, k: .4, w: -.07, tw: 2.2, ts: -.1, wd: .09, ph: 2.2},
    {y: .83, a: .06, k: .7, w: .06, tw: 1.3, ts: .16, wd: .06, ph: 4.1}
  ];
  DEFS.fibers = {k: 1,
    opts: [{k: 'count', n: 'Волокон в ленте', min: 4, max: 28, step: 1, v: 14}, {k: 'twist', n: 'Закрутка', min: .3, max: 2.5, step: .05, v: 1, f: 'x'},
      {k: 'width', n: 'Ширина лент', min: .5, max: 2.5, step: .05, v: 1, f: 'x'}],
    frame: function (I) {
      var g = I.g, P = I.P, W = I.W, H = I.H, t = I.t, NF = Math.max(3, Math.round(I.o.count * (W < 700 ? .65 : 1))), st = W < 700 ? 16 : 13, TL = liveTaps(I, 4);
      g.clearRect(0, 0, W, H);
      g.globalCompositeOperation = I.col.dark ? 'lighter' : 'source-over';
      var N = Math.ceil((W + 2 * st) / st) + 1, YC = new Float32Array(N), TH = new Float32Array(N), WD = new Float32Array(N);
      for (var r = 0; r < RIB.length; r++) {
        var R = RIB[r];
        var ycOf = function (x) { var u = x / W; return H * (R.y + R.a * Math.sin(u * TAU * R.k + t * R.w + R.ph) + R.a * .4 * Math.sin(u * TAU * R.k * 2.1 - t * R.w * 1.6 + R.ph * 2)); };
        var side = 0, mag = 0;
        if (P.on > .02) { var dyp = ycOf(P.x) - P.y; side = dyp >= 0 ? 1 : -1; mag = Math.max(0, 110 - Math.abs(dyp)) * .7; }
        for (var s = 0; s < N; s++) {
          var x = -st + s * st, u = x / W, yc = ycOf(x);
          var th = u * TAU * R.tw * .5 * I.o.twist + t * R.ts + R.ph + I.sn * .5, inf = 0;
          if (P.on > .02) { var dxp = x - P.x; inf = Math.exp(-dxp * dxp / 28800) * P.on; yc += side * mag * inf; }
          if (TL.length) {
            var tw = 0;
            for (var m = 0; m < TL.length; m++) { var dk = x - TL[m].x; tw += 2.2 * Math.exp(-TL[m].a * 1.1) * Math.exp(-dk * dk / 64800); }
            th += Math.min(tw, 3.3);
          }
          YC[s] = yc; TH[s] = th; WD[s] = H * R.wd * I.o.width * (1 + 1.2 * inf);
        }
        for (var j = 0; j < NF; j++) {
          var o = j / (NF - 1) - .5;
          for (var s0 = 0; s0 < N - 1; s0 += 6) {
            var s1 = Math.min(N - 1, s0 + 6), mid = (s0 + s1) >> 1, dep = o * Math.sin(TH[mid]);
            g.lineWidth = .7 + (.5 - dep) * .9;
            g.strokeStyle = css(mix(I.col.a, I.col.c, .5 + dep), (.09 + .26 * (dep + .5)) * I.k);
            g.beginPath();
            for (s = s0; s <= s1; s++) {
              var yy = YC[s] + o * WD[s] * Math.cos(TH[s]) + Math.sin(s * .7 + j * 1.7 + t * .5) * 1.2;
              if (s === s0) g.moveTo(-st + s * st, yy); else g.lineTo(-st + s * st, yy);
            }
            g.stroke();
          }
        }
      }
      g.globalCompositeOperation = 'source-over';
    }};

  /* --- Осколки (Aero Shards): ленты толстых стеклянных осколков текут на разной глубине среди меток-крестиков; грани ловят свет --- */
  var SH = [
    {y: .22, sc: .65, al: .55, sp: 14, a: .05, k: 1.1, ph: 0},
    {y: .52, sc: .85, al: .75, sp: 20, a: .07, k: .8, ph: 2},
    {y: .8, sc: 1.1, al: 1, sp: 28, a: .06, k: 1.3, ph: 4}
  ];
  DEFS.shards = {k: 1,
    opts: [{k: 'density', n: 'Плотность', min: .5, max: 2, step: .05, v: 1, f: 'x'}, {k: 'size', n: 'Размер осколков', min: .6, max: 1.8, step: .05, v: 1, f: 'x'},
      {k: 'glint', n: 'Блеск граней', min: .3, max: 2, step: .05, v: 1, f: 'x'}],
    frame: function (I) {
      var g = I.g, P = I.P, W = I.W, H = I.H, t = I.t, TL = liveTaps(I, 3), k = I.k * (I.col.dark ? 1 : .85);
      g.clearRect(0, 0, W, H);
      // метки-крестики
      g.lineWidth = 1; g.strokeStyle = css(I.col.i, .1 * k); g.beginPath();
      var near = [];
      for (var mx = 60; mx < W; mx += 140) for (var my = 50; my < H; my += 140) {
        var jx = mx + (rnd(mx * 7 + my) - .5) * 60, jy = my + (rnd(mx + my * 3) - .5) * 60;
        if (P.on > .05 && Math.abs(jx - P.x) < 160 && Math.abs(jy - P.y) < 160) { near.push(jx, jy); continue; }
        g.moveTo(jx - 3, jy); g.lineTo(jx + 3, jy); g.moveTo(jx, jy - 3); g.lineTo(jx, jy + 3);
      }
      g.stroke();
      if (near.length) {
        g.strokeStyle = css(I.col.c, .35 * k * P.on); g.beginPath();
        for (var q = 0; q < near.length; q += 2) { g.moveTo(near[q] - 4, near[q + 1]); g.lineTo(near[q] + 4, near[q + 1]); g.moveTo(near[q], near[q + 1] - 4); g.lineTo(near[q], near[q + 1] + 4); }
        g.stroke();
      }
      var lp = P.on > .05 ? (P.x / W) * Math.PI * 1.5 : t * .1;
      for (var r = 0; r < SH.length; r++) {
        var R = SH[r], s = 15 * R.sc / I.o.density, sz = 15 * R.sc * I.o.size, Tt = t * R.sp * (1 + Math.abs(I.sn) * 2), k0 = Math.floor((-3 * s - Tt) / s), k1 = Math.ceil((W + 3 * s - Tt) / s);
        var edges = [[], [], [], []];
        g.beginPath();
        for (var kk = k0; kk <= k1; kk++) {
          var x = kk * s + Tt, u = x / W, id = kk + r * 1000, r1 = rnd(id), r2 = rnd(id + .5), r3 = rnd(id + .25);
          var f1 = u * TAU * R.k + t * .12 + R.ph, f2 = u * TAU * R.k * 2.7 - t * .2 + R.ph;
          var yc = H * (R.y + R.a * Math.sin(f1) + R.a * .35 * Math.sin(f2)) + (r2 - .5) * s * 1.2;
          var sl = H * (R.a * Math.cos(f1) * TAU * R.k + R.a * .35 * Math.cos(f2) * TAU * R.k * 2.7) / W;
          if (P.on > .02) { var dxp = x - P.x, dy = yc - P.y; yc += (dy >= 0 ? 1 : -1) * Math.max(0, 110 - Math.abs(dy)) * Math.exp(-dxp * dxp / 28800) * P.on; }
          if (TL.length) {
            var tf = 0;
            for (var m = 0; m < TL.length; m++) { var dt2 = x - TL[m].x, dt3 = yc - TL[m].y; tf += Math.exp(-TL[m].a * 1.6) * Math.exp(-(dt2 * dt2 + dt3 * dt3) / 40000); }
            yc += (r3 - .5) * 90 * Math.min(tf, 1.5);
          }
          var th = u * TAU * .9 + t * .25 + R.ph + r1 * .6, wd = sz * (.35 + r1 * .5) * Math.cos(th), ln = sz * (1.5 + r3 * 1.3);
          var tl = Math.sqrt(1 + sl * sl), tx = 1 / tl, ty = sl / tl, nx = -ty, ny = tx, tw = (r2 - .5) * .5;
          tx = tx - ny * tw; ty = ty + nx * tw;                                   // осколок чуть повёрнут к ленте
          var ax = x - tx * ln / 2, ay = yc - ty * ln / 2, bx = x + tx * ln / 2, by = yc + ty * ln / 2;
          var s1x = x + tx * ln * .12 + nx * wd, s1y = yc + ty * ln * .12 + ny * wd, s2x = x - tx * ln * .18 - nx * wd * .45, s2y = yc - ty * ln * .18 - ny * wd * .45;
          g.moveTo(ax, ay); g.lineTo(s1x, s1y); g.lineTo(bx, by); g.lineTo(s2x, s2y); g.closePath();
          var spec = Math.min(.99, Math.pow(Math.abs(Math.sin(th + lp)), 6) * I.o.glint);
          edges[Math.min(3, spec * 4 | 0)].push(ax, ay, s1x, s1y, bx, by);
        }
        g.globalCompositeOperation = I.col.dark ? 'lighter' : 'source-over';
        g.fillStyle = css(I.col.a, .07 * R.al * k); g.fill();
        g.lineWidth = .8 * R.sc; g.lineJoin = 'round';
        for (var b = 0; b < 4; b++) {
          var E = edges[b]; if (!E.length) continue;
          g.strokeStyle = css(b > 1 ? I.col.c : I.col.a, (.14 + b * .15) * R.al * k); g.beginPath();
          for (var m = 0; m < E.length; m += 6) { g.moveTo(E[m], E[m + 1]); g.lineTo(E[m + 2], E[m + 3]); g.lineTo(E[m + 4], E[m + 5]); }
          g.stroke();
        }
        g.globalCompositeOperation = 'source-over';
      }
    }};

  /* --- Тоннель (Light Tunnel): закрученный тоннель из световодов, кометы света уходят в глубину; центр тянется к указателю --- */
  function comet(z) { return {a: Math.random() * TAU, z: z, sp: .7 + Math.random() * .6, ln: Math.random(), rr: .85 + Math.random() * .3, h: Math.random() < .6 ? 0 : 1}; }
  DEFS.tunnel = {k: 1,
    opts: [{k: 'count', n: 'Комет', min: .3, max: 2, step: .05, v: 1, f: 'x', re: 1}, {k: 'swirl', n: 'Закрутка', min: 0, max: 3, step: .05, v: 1, f: 'x'},
      {k: 'tail', n: 'Хвосты', min: .4, max: 3, step: .05, v: 1, f: 'x'}],
    init: function (I) {
      var n = Math.round((I.W < 700 ? 36 : 64) * I.o.count); I.d.c = [];
      for (var i = 0; i < n; i++) I.d.c.push(comet(.08 + Math.random() * .92));
      I.d.cx = I.W / 2; I.d.cy = I.H / 2; I.d.warp = 0; I.d.rot = 0;
    },
    frame: function (I) {
      var D = I.d, g = I.g, dt = I.dt, P = I.P, W = I.W, H = I.H, k = I.k * (I.col.dark ? 1 : .85);
      D.warp *= Math.exp(-dt * 1.1);
      var sp = .055 * (1 + D.warp * 6 + Math.min(2, Math.abs(I.sv) / 1500));
      D.rot += dt * (.06 * I.o.swirl + D.warp * .3);
      var e = Math.min(1, dt * 1.5);
      D.cx += (W / 2 + (P.x - W / 2) * .3 * P.on - D.cx) * e; D.cy += (H / 2 + (P.y - H / 2) * .3 * P.on - D.cy) * e;
      var hyp = Math.hypot(W, H), Rb = hyp * .06;
      g.clearRect(0, 0, W, H);
      g.lineWidth = 1; g.strokeStyle = css(I.col.i, .035 * k); g.beginPath();     // стенки тоннеля — тонкие лучи
      for (var j = 0; j < 28; j++) {
        var an = j / 28 * TAU + D.rot * .5, c = Math.cos(an), s = Math.sin(an);
        g.moveTo(D.cx + c * Rb * 1.6, D.cy + s * Rb * 1.6); g.lineTo(D.cx + c * hyp, D.cy + s * hyp);
      }
      g.stroke();
      var B = {};
      for (var i = 0; i < D.c.length; i++) {
        var C = D.c[i];
        C.z -= sp * C.sp * dt;
        if (C.z < .06) { D.c[i] = comet(1); continue; }
        var z2 = C.z + (.05 + C.ln * .05) * I.o.tail + D.warp * .25, tw = .6 * I.o.swirl;
        var a1 = C.a + D.rot + (1 - C.z) * tw, a2 = C.a + D.rot + (1 - z2) * tw, r1 = Rb * C.rr / C.z, r2 = Rb * C.rr / z2;
        var al = Math.pow(1 - C.z, 1.3) * Math.min(1, (1 - C.z) * 5) * .8 * k, lw = .5 + (1 - C.z) * 1.6;
        var key = C.h + '|' + Math.min(4, al * 10 | 0) + '|' + Math.round(lw * 2);
        (B[key] || (B[key] = [])).push(D.cx + Math.cos(a2) * r2, D.cy + Math.sin(a2) * r2, D.cx + Math.cos(a1) * r1, D.cy + Math.sin(a1) * r1);
      }
      Object.keys(B).forEach(function (key) {
        var pr = key.split('|'), L = B[key];
        g.strokeStyle = css(pr[0] === '0' ? I.col.c : I.col.a, (+pr[1] + .5) / 10); g.lineWidth = pr[2] / 2; g.lineCap = 'round'; g.beginPath();
        for (var m = 0; m < L.length; m += 4) { g.moveTo(L[m], L[m + 1]); g.lineTo(L[m + 2], L[m + 3]); }
        g.stroke();
      });
      g.lineCap = 'butt';
    },
    tap: function (I) { I.d.warp = Math.min(1.2, I.d.warp + .6); }};

  /* --- Светопад (Lightfall): полосы света падают по изогнутому тоннелю, огибают указатель; если держать палец — растягиваются в след --- */
  function streakSprite(c, hot) {
    var s = document.createElement('canvas'); s.width = 4; s.height = 64;
    var x = s.getContext('2d'), gr = x.createLinearGradient(0, 0, 0, 64);
    gr.addColorStop(0, css(c, 0)); gr.addColorStop(.75, css(c, .55)); gr.addColorStop(.96, css(hot, 1)); gr.addColorStop(1, css(hot, 0));
    x.fillStyle = gr; x.fillRect(0, 0, 4, 64); return s;
  }
  function streak(y) { return {u: (Math.random() * 2 - 1), y: y, sp: .07 + Math.random() * .09, ln: .06 + Math.random() * .14, w: .6 + Math.random(), h: Math.random() < .65 ? 0 : 1}; }
  DEFS.lightfall = {k: 1, tv: 1.4,
    opts: [{k: 'count', n: 'Полос', min: .3, max: 2, step: .05, v: 1, f: 'x', re: 1}, {k: 'length', n: 'Длина полос', min: .4, max: 2.5, step: .05, v: 1, f: 'x'},
      {k: 'bend', n: 'Изгиб', min: 0, max: 1, step: .02, v: .28, f: '%'}],
    theme: function (I) { I.d.spr = [streakSprite(I.col.a, I.col.c), streakSprite(I.col.b, I.col.c)]; },
    init: function (I) {
      var n = Math.round((I.W < 700 ? 44 : 80) * I.o.count); I.d.s = []; I.d.st = 1;
      for (var i = 0; i < n; i++) I.d.s.push(streak(Math.random() * 1.2 - .1));
      if (!I.d.spr) DEFS.lightfall.theme(I);
    },
    frame: function (I) {
      var D = I.d, g = I.g, dt = I.dt, P = I.P, W = I.W, H = I.H, px = I.px, k = I.k * (I.col.dark ? 1 : .8);
      var tgt = P.down && P.hold > .15 ? 1 + Math.min(3, (P.hold - .15) * 3) : 1;
      D.st += (tgt - D.st) * Math.min(1, dt * 3);
      var mult = 1 + (D.st - 1) * .8 + Math.min(1.5, Math.abs(I.sn) * 1.5);
      g.clearRect(0, 0, W, H);
      function X0(u, yy) { return W / 2 + u * W * .5 * (1 + I.o.bend * Math.pow(yy * 2 - 1, 2)); }   // тоннель изогнут: к верху и низу шире
      function X(u, yy, side, mag) {
        var x = X0(u, yy);
        if (mag) { var dy = yy * H - P.y; x += side * mag * Math.exp(-dy * dy / 64800); }
        return x;
      }
      for (var i = 0; i < D.s.length; i++) {
        var s = D.s[i];
        s.y += s.sp * mult * dt;
        var ln = s.ln * D.st * I.o.length;
        if (s.y - ln > 1.05) { D.s[i] = streak(-.05); continue; }
        var side = 0, mag = 0;
        if (P.on > .02) { var dxp = X0(s.u, P.y / H) - P.x; side = dxp >= 0 ? 1 : -1; mag = Math.max(0, 150 - Math.abs(dxp)) * P.on * .9; }
        var y2 = s.y - ln, hx = X(s.u, s.y, side, mag), hy = s.y * H, tx = X(s.u, y2, side, mag), ty = y2 * H;
        var dx = hx - tx, dy = hy - ty, L = Math.sqrt(dx * dx + dy * dy); if (L < 1) continue;
        var c = dy / L, sn = -dx / L;                                                  // поворот: ось спрайта (вниз) — вдоль полосы
        g.setTransform(px * c, px * sn, -px * sn, px * c, px * tx, px * ty);
        g.globalAlpha = clamp((.35 + .65 * (1 - Math.abs(s.u))) * k, 0, 1);
        g.drawImage(D.spr[s.h], -s.w / 2, 0, s.w, L);
      }
      g.setTransform(px, 0, 0, px, 0, 0); g.globalAlpha = 1;
    }};

  /* --- Эфир (Liquid Ether): светящаяся жидкость (свой расчёт течения на сетке); указатель и палец закручивают её, цвет — от скорости --- */
  DEFS.ether = {k: 1, lk: .6, fps: 30, warm: 50,
    opts: [{k: 'trail', n: 'Следы', min: 0, max: 1, step: .05, v: .5, f: '%'}, {k: 'force', n: 'Сила руки', min: .3, max: 3, step: .05, v: 1, f: 'x'},
      {k: 'auto', n: 'Самотёк', min: 0, max: 2, step: .05, v: 1, f: 'x'}],
    init: function (I) {
      var CS = I.thumb ? 7 : I.W < 700 ? 14 : 11, NX = Math.ceil(I.W / CS) + 2, NY = Math.ceil(I.H / CS) + 2, N = NX * NY, D = I.d;
      D.CS = CS; D.NX = NX; D.NY = NY;
      ['u', 'v', 'u2', 'v2', 'd', 'd2', 'p', 'dv'].forEach(function (k) { D[k] = new Float32Array(N); });
      D.cv = document.createElement('canvas'); D.cv.width = NX; D.cv.height = NY; D.cx = D.cv.getContext('2d'); D.img = D.cx.createImageData(NX, NY);
      D.mid = document.createElement('canvas'); D.mid.width = NX * 3; D.mid.height = NY * 3; D.mx = D.mid.getContext('2d');
    },
    frame: function (I) {
      var D = I.d, NX = D.NX, NY = D.NY, CS = D.CS, dt = Math.min(I.dt, .05), u = D.u, v = D.v, d = D.d, P = I.P, t = I.t;
      if (!I.still) {
        // медленное вихревое течение по всему экрану (функция тока из трёх волн) — жидкость живёт сама
        var au = I.o.auto, k1 = TAU / NX * 1.3, k2 = TAU / NY * 1.1, k3 = TAU / NX * .7, bl = Math.min(1, dt * .9);
        for (var j0 = 0; j0 < NY; j0++) for (var i0 = 0; i0 < NX; i0++) {
          var a1 = i0 * k1 + j0 * k2 * .6 + t * .07, a2 = j0 * k2 - i0 * k3 * .8 - t * .05, a3 = (i0 * .7 + j0) * k3 + t * .04;
          var tu = 9 * (k2 * .6 * Math.cos(a1) + k2 * Math.cos(a2) + k3 * Math.cos(a3)) * NY / TAU;
          var tv = -9 * (k1 * Math.cos(a1) - k3 * .8 * Math.cos(a2) + k3 * .7 * Math.cos(a3)) * NX / TAU * .6;
          var id0 = j0 * NX + i0; u[id0] += (tu * au - u[id0]) * bl * .25 * Math.min(1, au); v[id0] += (tv * au - v[id0]) * bl * .25 * Math.min(1, au);
        }
        for (var s = 0; s < 3; s++) {                                                 // капельницы светящейся «краски»
          var ph = s * 2.1, ox = .5 + .36 * Math.cos(t * (.05 + s * .013) + ph), oy = .5 + .32 * Math.sin(t * (.07 + s * .011) + ph * 1.3);
          if (au > 0) splat(D, ox * NX, oy * NY, 0, 0, 3.2 * dt * au, 1.4, 0);
        }
        if (P.on > .05) {
          var spd = Math.sqrt(P.vx * P.vx + P.vy * P.vy);
          if (spd > 8) splat(D, P.x / CS + 1, P.y / CS + 1, clamp(P.vx / CS * I.o.force, -120, 120) * Math.min(1, P.on), clamp(P.vy / CS * I.o.force, -120, 120) * Math.min(1, P.on), Math.min(.5, spd / 1500) * P.on * Math.min(2, I.o.force), 2.2, .5);
        }
        if (Math.abs(I.sv) > 20) for (var c = 0; c < u.length; c++) v[c] -= I.sv / CS * .015 * dt;
        advect(D, u, v, D.u2, u, dt); advect(D, u, v, D.v2, v, dt); u.set(D.u2); v.set(D.v2);
        project(D);
        advect(D, u, v, D.d2, d, dt);
        var dec = Math.exp(-dt * (.5 - .48 * I.o.trail)), vd = Math.exp(-dt * .2);
        for (c = 0; c < d.length; c++) { d[c] = D.d2[c] * dec; u[c] *= vd; v[c] *= vd; }
      }
      // картинка: плотность — яркость, скорость — цвет
      var px = D.img.data, A = I.col.a, Bc = I.col.b, Cc = I.col.c, kk = I.k * (I.col.dark ? .75 : .6) * 255;
      for (var j = 0; j < NY; j++) for (var i = 0; i < NX; i++) {
        var id = j * NX + i, o = id * 4, den = Math.min(1, d[id]), sp = Math.min(1, Math.sqrt(u[id] * u[id] + v[id] * v[id]) / 14);
        var m1 = Math.min(1, sp * 1.6), m2 = Math.max(0, sp * 1.6 - .8);
        px[o] = A[0] + (Bc[0] - A[0]) * m1 + (Cc[0] - Bc[0]) * m2;
        px[o + 1] = A[1] + (Bc[1] - A[1]) * m1 + (Cc[1] - Bc[1]) * m2;
        px[o + 2] = A[2] + (Bc[2] - A[2]) * m1 + (Cc[2] - Bc[2]) * m2;
        px[o + 3] = den * kk;
      }
      D.cx.putImageData(D.img, 0, 0);
      var g = I.g; g.clearRect(0, 0, I.W, I.H);
      D.mx.clearRect(0, 0, D.mid.width, D.mid.height); D.mx.imageSmoothingEnabled = true; D.mx.drawImage(D.cv, 0, 0, D.mid.width, D.mid.height);
      g.imageSmoothingEnabled = true; g.imageSmoothingQuality = 'high';
      g.drawImage(D.mid, -CS * 1.5, -CS * 1.5, NX * CS, NY * CS);
    },
    tap: function (I, x, y) {
      var D = I.d, cx = x / D.CS + 1, cy = y / D.CS + 1;
      for (var a = 0; a < 8; a++) { var an = a / 8 * TAU; splat(D, cx + Math.cos(an) * 2, cy + Math.sin(an) * 2, Math.cos(an) * 28 * I.o.force, Math.sin(an) * 28 * I.o.force, .5, 2); }
    }};
  function wrapI(D, i, j) { i = (i % D.NX + D.NX) % D.NX; j = (j % D.NY + D.NY) % D.NY; return j * D.NX + i; }
  // blend > 0 — подтянуть скорость жидкости к (fx, fy) (весло, указатель); иначе — толчок (касание)
  function splat(D, cx, cy, fx, fy, dye, r, blend) {
    var r2 = r * r, R = Math.ceil(r * 2);
    for (var j = -R; j <= R; j++) for (var i = -R; i <= R; i++) {
      var w = Math.exp(-(i * i + j * j) / r2); if (w < .02) continue;
      var id = wrapI(D, Math.round(cx) + i, Math.round(cy) + j);
      if (blend) { D.u[id] += (fx - D.u[id]) * w * blend; D.v[id] += (fy - D.v[id]) * w * blend; } else { D.u[id] += fx * w; D.v[id] += fy * w; }
      D.d[id] = Math.min(1.6, D.d[id] + dye * w);
    }
  }
  function sample(D, f, x, y) {
    var i0 = Math.floor(x), j0 = Math.floor(y), fx = x - i0, fy = y - j0;
    return (f[wrapI(D, i0, j0)] * (1 - fx) + f[wrapI(D, i0 + 1, j0)] * fx) * (1 - fy) + (f[wrapI(D, i0, j0 + 1)] * (1 - fx) + f[wrapI(D, i0 + 1, j0 + 1)] * fx) * fy;
  }
  function advect(D, u, v, out, f, dt) {
    var NX = D.NX, NY = D.NY;
    for (var j = 0; j < NY; j++) for (var i = 0; i < NX; i++) { var id = j * NX + i; out[id] = sample(D, f, i - u[id] * dt, j - v[id] * dt); }
  }
  function project(D) {
    var NX = D.NX, NY = D.NY, u = D.u, v = D.v, p = D.p, dv = D.dv, i, j, id, l, r, t, b;
    for (j = 0; j < NY; j++) for (i = 0; i < NX; i++) {
      id = j * NX + i; l = j * NX + (i ? i - 1 : NX - 1); r = j * NX + (i < NX - 1 ? i + 1 : 0);
      t = (j ? j - 1 : NY - 1) * NX + i; b = (j < NY - 1 ? j + 1 : 0) * NX + i;
      dv[id] = -.5 * (u[r] - u[l] + v[b] - v[t]); p[id] = 0;
    }
    for (var k = 0; k < 14; k++) for (j = 0; j < NY; j++) for (i = 0; i < NX; i++) {
      id = j * NX + i; l = j * NX + (i ? i - 1 : NX - 1); r = j * NX + (i < NX - 1 ? i + 1 : 0);
      t = (j ? j - 1 : NY - 1) * NX + i; b = (j < NY - 1 ? j + 1 : 0) * NX + i;
      p[id] = (dv[id] + p[l] + p[r] + p[t] + p[b]) / 4;
    }
    for (j = 0; j < NY; j++) for (i = 0; i < NX; i++) {
      id = j * NX + i; l = j * NX + (i ? i - 1 : NX - 1); r = j * NX + (i < NX - 1 ? i + 1 : 0);
      t = (j ? j - 1 : NY - 1) * NX + i; b = (j < NY - 1 ? j + 1 : 0) * NX + i;
      u[id] -= .5 * (p[r] - p[l]); v[id] -= .5 * (p[b] - p[t]);
    }
  }

  /* --- Письмена (Letter Glitch): тихое поле рун и букв; знаки изредка меняются и вспыхивают цветом, у указателя — чаще, касание «рвёт» строки --- */
  var GFONT = '"Segoe UI Historic","Noto Sans Runic","Noto Sans Symbols",ui-monospace,Consolas,monospace', GLY = null;
  function glyphSet() {
    if (GLY) return GLY;
    var runes = 'ᚠᚢᚦᚨᚱᚲᚷᚹᚺᚾᛁᛃᛇᛈᛉᛊᛏᛒᛖᛗᛚᛜᛞᛟ', extra = 'ΔΘΛΞΣΦΨΩ∴⁘';
    var ok = false;
    try {                                                    // есть ли на устройстве шрифт с рунами (иначе вместо них — пустые квадраты)
      var c = document.createElement('canvas'); c.width = c.height = 24; var x = c.getContext('2d', {willReadFrequently: true});
      x.font = '18px ' + GFONT; x.textBaseline = 'middle'; x.fillStyle = '#000';
      var img = function (s) { x.clearRect(0, 0, 24, 24); x.fillText(s, 3, 12); var d = x.getImageData(0, 0, 24, 24).data, h = 0; for (var i = 3; i < d.length; i += 4) h = (h * 31 + d[i]) | 0; return h; };
      var a = img('ᚠ'), b = img('ᛟ'), tofu1 = img('￿'), tofu2 = img('͸');
      ok = a !== tofu1 && a !== tofu2 && b !== tofu1 && a !== 0 && a !== b;
    } catch (e) { ok = false; }
    GLY = (ok ? runes + runes + extra : 'ΑΒΓΔΘΛΞΠΣΦΨΩЖЯЮЩѢѲѴ0123456789∴§').split('');
    return GLY;
  }
  DEFS.glyphs = {k: 1, fps: 20,
    opts: [{k: 'size', n: 'Размер знаков', min: 11, max: 24, step: 1, v: 15, f: 'px', re: 1}, {k: 'flicker', n: 'Мерцание', min: 0, max: 3, step: .05, v: 1, f: 'x'},
      {k: 'color', n: 'Цветные вспышки', min: 0, max: 3, step: .05, v: 1, f: 'x'}],
    init: function (I) {
      var D = I.d, fs = Math.round(I.o.size * (I.W < 700 ? .93 : 1)), G = glyphSet();
      D.fs = fs; D.cw = Math.round(fs * .95); D.chh = Math.round(fs * 1.4);
      D.cols = Math.ceil(I.W / D.cw); D.rows = Math.ceil(I.H / D.chh);
      var N = D.cols * D.rows; D.ch = new Uint8Array(N); D.hot = new Float32Array(N); D.tone = new Uint8Array(N); D.inHot = new Uint8Array(N); D.hl = [];
      for (var i = 0; i < N; i++) D.ch[i] = Math.random() * G.length | 0;
      D.full = true;
    },
    frame: function (I) {
      var D = I.d, g = I.g, G = glyphSet(), N = D.cols * D.rows, dt = I.dt, P = I.P;
      g.font = D.fs + 'px ' + GFONT; g.textAlign = 'center'; g.textBaseline = 'alphabetic';
      var base = (I.col.dark ? .1 : .12) * I.k, cols = [I.col.i, I.col.a, I.col.b];
      function cell(i) {
        var x = (i % D.cols) * D.cw, y = ((i / D.cols) | 0) * D.chh, h = D.hot[i];
        g.clearRect(x, y, D.cw, D.chh);
        g.fillStyle = h > 0 ? css(mix(I.col.i, cols[D.tone[i]], Math.min(1, h * 1.4)), base + h * .45 * I.k) : css(I.col.i, base);
        g.fillText(G[D.ch[i]], x + D.cw / 2, y + D.chh * .76);
      }
      function heat(i, h, tone) { D.hot[i] = Math.max(D.hot[i], h); D.tone[i] = tone; if (!D.inHot[i]) { D.inHot[i] = 1; D.hl.push(i); } }
      if (D.full) { g.clearRect(0, 0, I.W, I.H); for (var i = 0; i < N; i++) cell(i); D.full = false; }
      if (I.still) return;
      var m = I.o.flicker > 0 ? Math.max(1, N * .0035 * dt * 20 * I.o.flicker | 0) : 0;
      for (var q = 0; q < m; q++) {
        var r = Math.random() * N | 0; D.ch[r] = Math.random() * G.length | 0;
        if (Math.random() < .08 * I.o.color) heat(r, .9, 1 + (Math.random() * 2 | 0)); else if (!D.inHot[r]) cell(r);
      }
      if (P.on > .1) {
        var c0 = P.x / D.cw | 0, r0 = P.y / D.chh | 0;
        for (var rr = r0 - 3; rr <= r0 + 3; rr++) for (var cc = c0 - 5; cc <= c0 + 5; cc++) {
          if (rr < 0 || cc < 0 || rr >= D.rows || cc >= D.cols) continue;
          var dd = Math.hypot((cc - c0) / 5, (rr - r0) / 3); if (dd > 1 || Math.random() > .16 * P.on) continue;
          var id = rr * D.cols + cc; D.ch[id] = Math.random() * G.length | 0; heat(id, .7 * P.on * (1 - dd * .6), 1);
        }
      }
      for (var h = D.hl.length - 1; h >= 0; h--) {
        var k = D.hl[h]; D.hot[k] -= dt * .9;
        if (D.hot[k] <= 0) { D.hot[k] = 0; D.inHot[k] = 0; D.hl[h] = D.hl[D.hl.length - 1]; D.hl.pop(); }
        cell(k);
      }
    },
    tap: function (I, x, y) {
      var D = I.d; if (!D.cols) return;
      var c0 = x / D.cw | 0, r0 = y / D.chh | 0;
      for (var rr = r0 - 2; rr <= r0 + 2; rr++) {
        if (rr < 0 || rr >= D.rows) continue;
        var sh = (Math.random() < .5 ? -1 : 1) * (2 + Math.random() * 6 | 0), row = D.ch.slice(rr * D.cols, (rr + 1) * D.cols);
        for (var cc = Math.max(0, c0 - 24); cc < Math.min(D.cols, c0 + 24); cc++) {
          var id = rr * D.cols + cc; D.ch[id] = row[((cc + sh) % D.cols + D.cols) % D.cols];
          D.hot[id] = Math.max(D.hot[id], .85 * (1 - Math.abs(rr - r0) / 3) * (1 - Math.abs(cc - c0) / 26)); D.tone[id] = rr === r0 ? 2 : 1;
          if (!D.inHot[id]) { D.inHot[id] = 1; D.hl.push(id); }
        }
      }
    }};

  /* ================= настройки (ползунки на странице «Оформление») ================= */
  // общие для всех фонов; свои — в DEFS[id].opts. f — как показывать значение: x — «×1,2», % — проценты, px — пиксели.
  // re — после изменения фон пересобирается (меняется число частиц).
  var COMMON = [
    {k: 'speed', n: 'Скорость', min: .2, max: 2, step: .05, v: 1, f: 'x'},
    {k: 'bright', n: 'Яркость', min: .3, max: 2, step: .05, v: 1, f: 'x'},
    {k: 'react', n: 'Отклик на мышь и касания', min: 0, max: 2, step: .1, v: 1, f: 'x'},
    {k: 'center', n: 'Приглушать центр', min: 0, max: 1, step: .05, v: 1, f: '%'}
  ];
  function schemaOf(def) { return (def.opts || []).concat(COMMON); }
  function readOpts(def, id, env) {
    var saved = (env && env.opts && env.opts(id)) || {}, o = {};
    schemaOf(def).forEach(function (s) { var v = parseFloat(saved[s.k]); o[s.k] = isFinite(v) ? clamp(v, s.min, s.max) : s.v; });
    return o;
  }
  function applyOpts(I, env) {
    I.o = readOpts(I.def, I.id, env);
    I.ov = [0, 0, 0, 0]; (I.def.opts || []).forEach(function (s, i) { if (i < 4) I.ov[i] = I.o[s.k]; });
  }

  /* ================= экземпляры ================= */
  function blank(def, id) {
    var I = {id: id, def: def, W: 1, H: 1, px: 1, t: 0, dt: 0, sv: 0, sn: 0, k: 1, col: null, still: false, d: {}, last: 0,
      P: {x: -1, y: -1, on: 0, pr: 0, vx: 0, vy: 0, down: false, hold: 0}, taps: []};
    applyOpts(I, null);
    return I;
  }
  // на светлых темах тёмный узор на светлом бросается в глаза сильнее, чем светлый на тёмном, — приглушаем (lk)
  function lightK(I) { return I.col.dark ? 1 : (I.def.lk || (I.def.gl ? .6 : 1)); }
  function kOf(I, env) { return (I.def.k || 1) * env.k() * (env.phone() ? .65 : 1) * lightK(I) * I.o.bright; }
  function sizeMain(I) {
    var def = I.def, dpr = window.devicePixelRatio || 1, ph = I.env.phone(), oW = I.W, oH = I.H;
    I.W = innerWidth; I.H = innerHeight;
    I.px = def.gl ? Math.min(dpr, def.res || .5) * (ph ? .85 : 1) : Math.min(dpr, ph ? 1.5 : 2);
    I.cv.width = Math.max(1, Math.round(I.W * I.px)); I.cv.height = Math.max(1, Math.round(I.H * I.px));
    if (I.g) I.g.setTransform(I.px, 0, 0, I.px, 0, 0);
    // на телефоне при прокрутке прячется строка адреса и высота «прыгает» — из-за этого фон не пересобираем
    if (I.ready && def.init && (Math.abs(oW - I.W) > 2 || Math.abs(oH - I.H) > 160 || def === DEFS.glyphs)) def.init(I);
    I.d.full = true;
  }
  function stepMain(I, now) {
    var env = I.env, E = env.P, P = I.P, still = env.reduced(), dt = I.last ? Math.min(.1, (now - I.last) / 1000) : 1 / 30;
    I.last = now; I.still = still; I.dt = still ? 0 : dt * I.o.speed;
    if (!still) {
      I.t += I.dt;
      while (I.taps.length && I.t - I.taps[0].t > TAP_LIFE) I.taps.shift();   // угасшие касания больше не считаем
      var on = E.x >= 0 && performance.now() < E.until ? 1 : 0;
      if (on) {
        if (P.pr < .02 || (!E.mouse && Math.abs(E.x - P.x) + Math.abs(E.y - P.y) > 150)) { P.x = E.x; P.y = E.y; P.vx = P.vy = 0; }
        var vx = clamp((E.x - P.x) / dt, -3000, 3000), vy = clamp((E.y - P.y) / dt, -3000, 3000);
        P.vx += (vx - P.vx) * .35; P.vy += (vy - P.vy) * .35; P.x = E.x; P.y = E.y;
      } else { P.vx *= .9; P.vy *= .9; }
      P.pr += (on - P.pr) * Math.min(1, dt * (on ? 5 : 1.6)); P.on = P.pr * I.o.react;   // «Отклик»: 0 — фон не замечает руку
      P.down = E.down; P.hold = E.down ? (performance.now() - E.downAt) / 1000 : 0;
      var sv = E.scroll / dt; E.scroll = 0; I.sv += (sv - I.sv) * .25; I.sn = clamp(I.sv / 1800, -1, 1);
    } else { P.on = P.pr = 0; I.sv = I.sn = 0; }
    if (I.lost) return;
    if (I.gl) glDraw(I.gl, I.pr, I); else I.def.frame(I);
  }
  function mount(id, env) {
    var def = DEFS[id]; if (!def) return null;
    var cv = document.createElement('canvas'); cv.className = 'lb-canvas lb-more'; cv.setAttribute('aria-hidden', 'true');
    cv.style.cssText = 'position:fixed;inset:0;width:100%;height:100%;z-index:-1;pointer-events:none';
    var I = blank(def, id); I.env = env; I.cv = cv;
    function mask() { var m = maskOf(I.o.center); cv.style.webkitMaskImage = m; cv.style.maskImage = m; }
    applyOpts(I, env); mask();
    if (def.gl) {
      I.gl = glCtx(cv); if (!I.gl) return null;
      I.pr = prog(I.gl, def.gl); if (!I.pr) return null;
      cv.addEventListener('webglcontextlost', function (e) { e.preventDefault(); I.lost = true; });
      cv.addEventListener('webglcontextrestored', function () { I.pr = prog(I.gl, def.gl); I.lost = !I.pr; });
    } else I.g = cv.getContext('2d');
    document.body.insertBefore(cv, document.body.firstChild);
    I.t = 30 + Math.random() * 30;                                     // начинаем «на ходу», а не с одинакового кадра
    function theme() { I.col = palette(env.rgb); I.k = kOf(I, env); if (def.theme) def.theme(I); I.d.full = true; }
    sizeMain(I); theme(); if (def.init) def.init(I); I.ready = true;
    if (def.warm && env.reduced()) {                  // «меньше движения»: жидкости нужно сначала растечься, иначе неподвижный кадр пуст
      I.dt = 1 / 30; for (var w = 0; w < def.warm; w++) { I.t += I.dt; def.frame(I); }
    }
    return {
      id: id, fps: def.fps || 30,
      resize: function () { sizeMain(I); },
      theme: theme,
      frame: function (now) { stepMain(I, now); },
      tap: function (x, y) {
        if (!I.o.react) return;
        I.taps.push({x: x, y: y, t: I.t}); if (I.taps.length > TAP_MAX) I.taps.shift();   // новое касание не сбрасывает прежние
        if (def.tap) def.tap(I, x, y);
      },
      // ползунок сдвинули: перечитать настройки; если поменялось число частиц — пересобрать фон
      setOpts: function () {
        var old = I.o; applyOpts(I, env); mask(); I.k = kOf(I, env);
        if (def.init && !def.gl && (def.opts || []).some(function (s) { return s.re && old[s.k] !== I.o[s.k]; })) { def.init(I); I.d.full = true; }
      },
      destroy: function () {
        cv.remove();
        if (I.gl) { var ext = I.gl.getExtension('WEBGL_lose_context'); if (ext) ext.loseContext(); }
      }
    };
  }

  /* Образец для плитки выбора: один кадр «экрана» вдвое больше плитки, без маски и чуть ярче — чтобы было видно, что это. */
  var tglC = null, tgl = null, tProg = {};
  function thumb(c, id, env) {
    var def = DEFS[id]; if (!def) return;
    var r = c.getBoundingClientRect(); if (!r.width) return;
    var dpr = Math.min(window.devicePixelRatio || 1, 2), VSc = def.tv || 2.2;
    c.width = Math.round(r.width * dpr); c.height = Math.round(r.height * dpr);
    var ctx = c.getContext('2d'); ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.clearRect(0, 0, c.width, c.height);
    var I = blank(def, id); I.thumb = true; I.W = r.width * VSc; I.H = r.height * VSc; I.px = dpr / VSc; applyOpts(I, env);
    I.col = palette(env.rgb); I.k = (def.k || 1) * 1.5 * lightK(I) * I.o.bright; I.t = def.thumbT || 34; I.dt = 1 / 30;
    if (def.tp) { I.P.x = I.W * def.tp[0]; I.P.y = I.H * def.tp[1]; I.P.on = I.o.react; }
    if (def.gl) {
      if (!tgl) { tglC = document.createElement('canvas'); tgl = glCtx(tglC); }
      if (!tgl) return;
      tglC.width = c.width; tglC.height = c.height;
      var pr = tProg[id] || (tProg[id] = prog(tgl, def.gl)); if (!pr) return;
      glDraw(tgl, pr, I); ctx.drawImage(tglC, 0, 0);
      return;
    }
    I.g = ctx; ctx.setTransform(I.px, 0, 0, I.px, 0, 0);
    if (def.theme) def.theme(I);
    if (def.init) def.init(I);
    if (def.tap && id !== 'galaxy' && id !== 'tunnel') { I.taps = [{x: I.W * .5, y: I.H * .5, t: I.t - .4}]; }
    var n = def.warm || 1;
    for (var i = 0; i < n; i++) { if (i) I.t += 1 / 30; def.frame(I); }
    ctx.setTransform(1, 0, 0, 1, 0, 0);
  }

  // описание ползунков для страницы «Оформление»: свои настройки фона, затем общие
  function schema(id) { var def = DEFS[id]; return def ? schemaOf(def).map(function (s) { return {k: s.k, n: s.n, min: s.min, max: s.max, step: s.step, v: s.v, f: s.f || ''}; }) : []; }

  window.LiveBGMore = {mount: mount, thumb: thumb, schema: schema, has: function (id) { return !!DEFS[id]; }};
})();
