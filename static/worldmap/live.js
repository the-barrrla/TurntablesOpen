/* Живая карта на телевизоре (templates/_tv_body.html, «Карта»): волны у берегов и в открытом море, облака с тенями, дым вулканов.
   Рисует видеокарта поверх готовой картинки: сама карта не меняется. Где вода и что закрыто туманом, говорит маленькая картинка
   /map/<id>/alive.png (turntables/map_extra.py): красный — насколько далеко от берега, зелёный — открыто игрокам.
   Нет WebGL, включён спокойный режим или «меньше движения» — карта просто стоит. Слабый телевизор рисует мельче, а совсем слабый — не рисует. */
(() => {
  'use strict';
  /* краски: волна (цвет и сила), облако, тень, край рамки карты в её единицах, клетка (пиксельный стиль) */
  const LOOK = {
    color: ['#eafcff', 0.6, '#ffffff', 0.62], parchment: ['#6b4420', 0.42, '#fff3d6', 0.55], simple: ['#ffffff', 0.75, '#ffffff', 0.7], atlas: ['#ffffff', 0.8, '#ffffff', 0.62],
    political: ['#ffffff', 0.8, '#ffffff', 0.62], relief: ['#ffffff', 0.42, '#ffffff', 0.72], topo: ['#2f6f9c', 0.4, '#ffffff', 0.62], dark: ['#d8ae66', 0.4, '#5b5a66', 0.55],
    old: ['#4e5c66', 0.45, '#fff8e6', 0.55], sketch: ['#4a5a78', 0.42, '#ffffff', 0.7], hex: ['#ffffff', 0.5, '#ffffff', 0.62], pixel: ['#ffffff', 0.7, '#ffffff', 0.72], under: ['#7fd6c8', 0.4, '#3a3444', 0.5],
  };
  const FLAT = { atlas: 1, political: 1, relief: 1, topo: 1 };              // здесь горы показаны сверху, а не рисунком
  const PALE = { parchment: 1, simple: 1, old: 1, sketch: 1, atlas: 1, political: 1, topo: 1 }; // на светлой карте дым темнее
  const EDGE = { pixel: 0, simple: 0, relief: 0 };
  const VERT = 'attribute vec2 a; varying vec2 p; void main(){ p = vec2(a.x * .5 + .5, .5 - a.y * .5) * vec2(1600., 1000.); gl_Position = vec4(a, 0., 1.); }';
  const FRAG = `precision highp float;
    varying vec2 p; uniform sampler2D m; uniform float t, edge, px, wa, ca, sk; uniform vec3 wc, cc; uniform vec3 v[6]; uniform int vn;
    float h(vec2 q){ q = fract(q * vec2(.1031, .1030)); q += dot(q, q.yx + 33.33); return fract((q.x + q.y) * q.x * 7.13); }
    float n(vec2 q){ vec2 i = floor(q), f = fract(q); f = f * f * (3. - 2. * f); return mix(mix(h(i), h(i + vec2(1., 0.)), f.x), mix(h(i + vec2(0., 1.)), h(i + vec2(1., 1.)), f.x), f.y); }
    float fbm(vec2 q){ float s = 0., k = .5; for (int i = 0; i < 4; i++) { s += k * n(q); q = q * 2.03 + 17.; k *= .5; } return s; }
    float cloud(vec2 q){ float f = fbm(q * vec2(.0046, .0062) + vec2(-t * .011, t * .0025)); return smoothstep(.57, .76, f + .16 * (n(q * .0021 + 4. - t * .004) - .5)); }
    void over(inout vec4 c, vec3 k, float a){ a = clamp(a, 0., 1.); c = vec4(k * a, a) + c * (1. - a); }
    void main(){
      vec2 q = px > 0. ? (floor(p / px) + .5) * px : p;
      vec4 s = texture2D(m, q / vec2(1600., 1000.));
      float d = s.r * 60., open = s.g, a = 0.;
      vec4 c = vec4(0.);
      /* у берега: гребни идут к суше и рассыпаются кусками */
      if (d > 3.) {
        float run = d / 15. + t * .11 + n(q * .012) * .9, crest = fract(run), id = floor(run);
        float line = smoothstep(.0, .07, crest) * (1. - smoothstep(.09, .2, crest));
        float bit = smoothstep(.42, .62, n(q * .021 + id * 9.7 + t * .02));
        a = line * bit * smoothstep(3., 8., d) * (1. - smoothstep(34., 56., d));
        /* в открытом море: короткие волны, каждая живёт свои секунды */
        vec2 g = q / vec2(64., 34.); g.x += mod(floor(g.y), 2.) * .5; vec2 i = floor(g), f = (fract(g) - .5) * vec2(64., 34.);
        float r = h(i + 3.1), life = fract(t * (.055 + .04 * r) + r * 7.), up = sin(life * 3.1416);
        f -= vec2(r - .5, h(i + 8.3) - .5) * vec2(26., 14.); f.x -= life * 7.;
        float y = f.y - 2.2 * cos(f.x * .42), w = 1. - smoothstep(7., 12., abs(f.x));
        a = max(a, step(.52, h(i + 5.7)) * up * w * (1. - smoothstep(.7, 1.9, abs(y))) * smoothstep(40., 54., d) * .9);
      }
      over(c, wc, a * wa * open);
      /* дым над вулканами */
      for (int k = 0; k < 6; k++) { if (k >= vn) break;
        vec2 e = q - v[k].xy; float z = v[k].z; if (abs(e.x - 40.) > 130. || e.y > 24. || e.y < -190.) continue; e /= z;
        for (int j = 0; j < 7; j++) {
          float l = fract(t * .075 + float(j) / 7. + float(k) * .37), rr = 6. + l * 26.;
          vec2 o = e - vec2(l * l * 52. + sin(l * 9. + float(j)) * 4., -l * 112.);
          float b = 1. - smoothstep(rr * .35, rr, length(o) + (n(q * .09 + float(j) * 5.) - .5) * rr * .8);
          over(c, vec3(1., .98, .96) * (sk + l * .28), b * .8 * smoothstep(0., .1, l) * (1. - smoothstep(.55, 1., l)));
        } }
      /* облака и их тени */
      float sh = cloud(q + vec2(-22., -30.)), cl = cloud(q);
      over(c, vec3(.03, .05, .09), sh * .22 * (1. - cl));
      over(c, cc, cl * ca * (.55 + .45 * fbm(q * .012 + 40.)));
      vec2 b = min(p, vec2(1600., 1000.) - p); float inn = edge > 0. ? max(smoothstep(edge, edge + 3., min(b.x, b.y)), 1. - open) : 1.;
      gl_FragColor = c * inn;
    }`;
  const reduced = () => matchMedia('(prefers-reduced-motion: reduce)').matches || document.documentElement.classList.contains('fx-reduced') || (window.Calm && Calm.on());
  const rgb = s => [1, 3, 5].map(i => parseInt(s.slice(i, i + 2), 16) / 255);
  let cv = null, gl = null, U = {}, key = '', raf = 0, last = 0, wide = 1280, slow = 0, seen = 0, dead = false, ready = false;

  function boot() {
    cv = document.createElement('canvas');
    cv.className = 'tvm-live'; cv.setAttribute('aria-hidden', 'true');
    gl = cv.getContext('webgl', { alpha: true, premultipliedAlpha: true, antialias: false, powerPreference: 'low-power' });
    if (!gl) return (dead = true);
    const pr = gl.createProgram();
    for (const [k, src] of [[gl.VERTEX_SHADER, VERT], [gl.FRAGMENT_SHADER, FRAG]]) { const s = gl.createShader(k); gl.shaderSource(s, src); gl.compileShader(s); gl.attachShader(pr, s); }
    gl.linkProgram(pr);
    if (!gl.getProgramParameter(pr, gl.LINK_STATUS)) return (dead = true);
    gl.useProgram(pr);
    gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
    gl.enableVertexAttribArray(gl.getAttribLocation(pr, 'a'));
    gl.vertexAttribPointer(gl.getAttribLocation(pr, 'a'), 2, gl.FLOAT, false, 0, 0);
    for (const k of ['t', 'sk', 'edge', 'px', 'wa', 'ca', 'wc', 'cc', 'v', 'vn']) U[k] = gl.getUniformLocation(pr, k);
    cv.addEventListener('webglcontextlost', () => { dead = true; cv.remove(); });
  }
  async function load(d) {
    key = d.src; ready = false;
    const im = new Image();
    im.src = d.src;
    try { await im.decode(); } catch (_) { return; }
    if (key !== d.src) return;
    const L = LOOK[d.style] || LOOK.color;
    gl.bindTexture(gl.TEXTURE_2D, gl.createTexture());
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, im);
    for (const [k, w] of [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_2D, k, w);
    gl.uniform3fv(U.wc, rgb(L[0])); gl.uniform1f(U.wa, L[1]); gl.uniform3fv(U.cc, rgb(L[2])); gl.uniform1f(U.ca, L[3]);
    gl.uniform1f(U.sk, PALE[d.style] ? 0.32 : 0.62); gl.uniform1f(U.edge, d.style in EDGE ? EDGE[d.style] : 26); gl.uniform1f(U.px, d.style === 'pixel' ? 5 : 0);
    const v = new Float32Array(18);
    d.volc.slice(0, 6).forEach((q, i) => v.set([q[0] * 1600, q[1] * 1000 - (FLAT[d.style] ? 0 : q[2] * 0.9), Math.min(1.5, Math.max(0.7, q[2] / 50))], i * 3)); // дым идёт из кратера: на рисованной горе он выше места, на карте сверху — в середине
    gl.uniform3fv(U.v, v); gl.uniform1i(U.vn, Math.min(6, d.volc.length));
    ready = true;
  }
  function frame(now) {
    raf = requestAnimationFrame(frame);
    if (!ready || now - last < 30 || document.hidden || !cv.isConnected) return;
    /* кадры идут через силу: сперва рисуем мельче, потом отпускаем телевизор совсем */
    const gap = now - last;
    last = now;
    if (gap > 70 && gap < 1000) slow++;
    if (++seen >= 90) {
      if (slow > 45) { if (wide <= 640) { dead = true; cv.remove(); return cancelAnimationFrame(raf); } wide = wide / 2; }
      seen = slow = 0;
    }
    const w = Math.min(wide, Math.max(320, Math.round(cv.clientWidth * devicePixelRatio))), h = Math.round(w * 0.625);
    if (cv.width !== w || cv.height !== h) { cv.width = w; cv.height = h; gl.viewport(0, 0, w, h); }
    gl.uniform1f(U.t, (now / 1000) % 7200);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
  }
  function mount() {
    const box = document.querySelector('.tv-map-box[data-live]');
    if (!box || dead || reduced() || document.body.classList.contains('tv-brk')) {
      cancelAnimationFrame(raf); raf = 0;
      if (cv) cv.remove();
      return;
    }
    if (!cv) boot();
    if (dead) return;
    const d = JSON.parse(box.dataset.live);
    box.querySelector('img').after(cv);                                      // разметку экрана меняют целиком — холст переезжает в новую, волны не вздрагивают
    if (key !== d.src) load(d);
    if (!raf) raf = requestAnimationFrame(frame);
  }
  window.WorldLive = { mount, state: () => ({ dead, ready, wide, on: !!raf }) };
  document.addEventListener('live:refreshed', mount);
  matchMedia('(prefers-reduced-motion: reduce)').addEventListener('change', mount);
  setInterval(mount, 3000);                                                  // спокойный режим и перерыв включаются без перерисовки экрана
  mount();
})();
