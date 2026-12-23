/* Движок обычных ударов по карточке (23.12.2026): рисует на canvas частицами финалов добивания (static/fx-finish.js, FX.FinCtx) и своими кирпичиками.
   Ролик — DMG.strike({host, sound, min}, function (c, d) {…}): c.w, c.h — карточка в пикселях, c.u — размер удара (низкая строка боя на
   телевизоре получает эффект выше самой строки), c.tier — 0 царапина, 1 обычный, 2 тяжёлый, c.by(а, б, в) — значение по силе удара,
   c.dir — с какой стороны бьют (каждый раз случайно), c.x, c.y — точка удара, c.pale — светлая тема (белое на ней не видно).
   Время — секунды от начала ролика; задержку щита (временные хиты) добавляет сам движок.
   При «уменьшении движения» canvas не нужен: остаётся короткая вспышка цвета удара (.fxk-still в fx-strike.css).
   Подключается после fx-damage.js, до fx-melee.js; fx-finish.js нужен только к моменту показа. */
(function () {
  'use strict';
  var FX = window.FX;
  if (!FX || !FX.DMG) return;
  var H = FX.h, DMG = FX.DMG, doc = document, K = DMG.k = {}, TAU = Math.PI * 2;
  function r(a, b) { return a + Math.random() * (b - a); }
  function pick(a) { return a[Math.floor(Math.random() * a.length)]; }
  function cl(t) { return Math.max(0, Math.min(1, t)); }
  function eo(t) { t = cl(t); return 1 - Math.pow(1 - t, 3); }
  function ei(t) { t = cl(t); return t * t * t; }
  function rgb(hex) { var n = parseInt(hex.slice(1), 16); return (n >> 16) + ',' + (n >> 8 & 255) + ',' + (n & 255); }
  function deep(hex) { var p = rgb(hex).split(',').map(function (v) { return Math.round(v * .62).toString(16).padStart(2, '0'); }); return '#' + p.join(''); }      // тот же цвет, темнее
  function mix(a, b, k) { var p = rgb(a).split(','), q = rgb(b).split(','); return '#' + p.map(function (v, i) { return ('0' + Math.round(+v + (q[i] - v) * k).toString(16)).slice(-2); }).join(''); }
  function rgba(hex, a) { return 'rgba(' + rgb(hex) + ',' + Math.max(0, a).toFixed(3) + ')'; }
  DMG.math = {r: r, pick: pick, cl: cl, eo: eo, ei: ei, rgb: rgb, rgba: rgba};
  // цвета ударов: основной и светлая середина
  var C = DMG.C = {
    steel: ['#cfdcf2', '#ffffff'], blood: ['#c0262d', '#ff6a5a'], stone: ['#c9b99a', '#fff3d0'], wood: ['#b98a58', '#f0d9b0'], fist: ['#ffcf8a', '#fff6e0'],
    fire: ['#ff7a1a', '#ffe9a8'], cold: ['#8fdcff', '#f2fbff'], lightning: ['#7fc4ff', '#ffffff'], thunder: ['#b9c8e6', '#f4f8ff'], acid: ['#a8dc28', '#f0ffb0'],
    poison: ['#6cc05c', '#d4ffb8'], necrotic: ['#9a5ad0', '#ead8ff'], radiant: ['#ffd764', '#fffbe6'], force: ['#b57bff', '#f3e8ff'], psychic: ['#ff6ad0', '#ffe2f7']
  };
  DMG.pal = function (t) { return C[{slash: 'steel', pierce: 'steel', bludg: 'stone'}[t] || t] || C.steel; };

  /* ---------- запуск ---------- */
  var PROTO = null, T = {light: 0, normal: 1, heavy: 2};
  function proto() {
    if (!PROTO) { PROTO = Object.create(FX.FinCtx.prototype); Object.keys(K).forEach(function (k) { PROTO[k] = K[k]; }); }
    return PROTO;
  }
  function isPale() { try { return getComputedStyle(doc.documentElement).colorScheme === 'light'; } catch (e) { return false; } }
  function start(layer, d, tier, at, draw) {
    if (!FX.FinCtx || !layer.offsetWidth || H.reduced()) return null;
    var c = Object.create(proto()), h;
    c.box = c.el = layer; c.root = layer; c.hit = d.hit || {}; c.tier = tier; c.d = d;
    c.w = layer.offsetWidth; c.h = h = layer.offsetHeight; c.z = 1; c.next = true; c.timers = []; c.anims = []; c.raf = [];
var z = FX.finZoom(layer); c.pad = {l: 70 * z, r: 70 * z, t: 80 * z, b: 90 * z};
    c.u = Math.min(c.w * .55, Math.max(44 * z, Math.min(150 * z, c.w > h * 6 ? h * 1.45 : h)));      // длинная низкая строка боя — удар крупнее самой строки
    c.t0 = at || 0; c.pale = isPale(); c.dir = Math.random() < .5 ? -1 : 1;
    c.x = c.w * (c.dir > 0 ? r(.42, .56) : r(.44, .58)); c.y = h * r(.44, .58);
    c.rad = parseFloat(getComputedStyle(layer).borderTopLeftRadius) || 0;
    layer.classList.add('fxk');
    draw(c, d);
    return function () { c.timers.forEach(clearTimeout); c.raf.forEach(cancelAnimationFrame); if (c._cvRaf) cancelAnimationFrame(c._cvRaf); };
  }
  function lvl(tier, min) { return min && T[tier] < T[min] ? min : tier; }
  // o: host — движение карточки по силе удара (одно на все или три), sound, min — слабее не бывает, c — цвет вспышки при «уменьшении движения»
  DMG.strike = function (o, draw) {
    function make(d, tier, sh) {
      tier = lvl(tier, o.min);
      var ho = o.host || ['fx-nudge', 'fx-shake', 'fx-shake-big'];
      return {html: '<span class="fxd fxk-still" style="inset:0;--fx-c:' + (o.c || C.steel[0]) + '"></span>' + (o.html ? o.html(tier, sh || 0) : ''), host: typeof ho === 'string' ? ho : ho[T[tier]], sound: o.sound,
        run: function (layer) { return start(layer, d || {}, T[tier], sh, draw); }};
    }
    make.draw = draw; make.o = o;
    return make;
  };
  // дорисовать другой ролик внутри своего: слой вида урона под заклинанием, второй вид урона в одном ударе
  K.also = function (rec, at, tier) {
    var fn = rec && rec.draw, was = [this.t0, this.tier];
    if (!fn) return;
    this.t0 += at || 0; if (tier != null) this.tier = Math.min(this.tier, tier);
    fn(this, this.d);
    this.t0 = was[0]; this.tier = was[1];
  };

  /* ---------- кирпичики: частицы ---------- */
  K.add = function (p) { p.wait = (p.wait || 0) + this.t0; return FX.FinCtx.prototype.add.call(this, p); };
  K.X = function (k) { return this.dir > 0 ? k * this.w : this.w - k * this.w; };           // доля ширины с учётом стороны удара
  // искры: светящиеся росчерки; o: v скорость, a угол, s разброс угла, g тяжесть, col, size, life
  K.sparks = function (x, y, n, o) {
    o = o || {};
    var i, a, v, col = o.col || C.steel;
    for (i = 0; i < n; i++) {
      a = o.a == null ? r(0, TAU) : o.a + r(-1, 1) * (o.s == null ? .5 : o.s); v = (o.v || 420) * r(.35, 1);
      this.add({x: x, y: y, vx: Math.cos(a) * v, vy: Math.sin(a) * v, k: o.k || 3.6, g: o.g == null ? 520 : o.g, life: (o.life || .6) * r(.6, 1.2), s: (o.size || Math.max(2.2, this.u * .018)) * r(.7, 1.3), color: i % 3 ? col[1] : col[0], glow: true, add: !this.pale, wait: o.t || 0});
    }
  };
  // капли крови, кислоты, воды: вытягиваются в полёте и падают
  K.drops = function (x, y, n, o) {
    o = o || {};
    var i, a, v, cols = o.cols || ['#c0262d', '#a01820', '#e04038'];
    for (i = 0; i < n; i++) {
      a = o.a == null ? r(0, TAU) : o.a + r(-1, 1) * (o.s == null ? .6 : o.s); v = (o.v || 300) * r(.3, 1);
      this.add({x: x + r(-3, 3), y: y + r(-3, 3), vx: Math.cos(a) * v, vy: Math.sin(a) * v - (o.up || 40), k: 1.6, g: o.g == null ? 780 : o.g, life: (o.life || .85) * r(.6, 1.2), s: (o.size || 6) * r(.5, 1.2), color: pick(cols), wait: (o.t || 0) + r(0, o.jit || .03)});
    }
  };
  // обломки: щепки, камешки, осколки
  K.chips = function (x, y, n, o) {
    o = o || {};
    var i, a, v, cols = o.cols || ['#d8c7a4', '#a08b68', '#7a6a50'];
    for (i = 0; i < n; i++) {
      a = o.a == null ? r(-Math.PI, 0) : o.a + r(-1, 1) * (o.s == null ? .9 : o.s); v = (o.v || 330) * r(.35, 1);
      this.add({shape: 'rect', x: x + r(-6, 6), y: y + r(-4, 4), vx: Math.cos(a) * v, vy: Math.sin(a) * v, k: 1.1, g: o.g == null ? 900 : o.g, s: (o.size || 4) * r(.35, .95), spin: r(0, 6), spinV: r(-18, 18), life: (o.life || .9) * r(.7, 1.2), color: pick(cols), wait: o.t || 0, add: !!o.add});
    }
  };
  // пыль, дым, пар, туман
  K.puff = function (x, y, n, o) {
    o = o || {};
    for (var i = 0; i < n; i++) this.add({shape: 'smoke', x: x + r(-1, 1) * (o.sx || 10), y: y + r(-1, 1) * (o.sy || 5), vx: (o.vx || 0) + r(-1, 1) * (o.v || 60), vy: (o.vy == null ? -18 : o.vy) + r(-12, 12), k: 1.8, s: (o.size || 16) * r(.6, 1.2), grow: o.grow || 26,
      life: (o.life || .9) * r(.7, 1.2), wait: (o.t || 0) + r(0, o.jit || .05), rgb: o.rgb || '196,182,160', a: o.al || .3});
  };
  // светящиеся пылинки: медленно плывут вверх
  K.motes = function (n, o) {
    o = o || {};
    for (var i = 0; i < n; i++) this.add({x: o.x != null ? o.x + r(-1, 1) * (o.sx || 20) : r(.04, .96) * this.w, y: o.y != null ? o.y + r(-1, 1) * (o.sy || 10) : r(.2, 1) * this.h, vx: r(-10, 10), vy: -r(24, 70) * (o.v || 1), wob: 16, k: .3, s: (o.size || this.u * .024) * r(.6, 1.3),
      life: (o.life || 1.1) * r(.7, 1.25), wait: (o.t || 0) + r(0, o.jit == null ? .5 : o.jit), color: pick(o.cols || [C.radiant[0], C.radiant[1]]), glow: true, add: !this.pale});
  };
  // языки пламени вдоль отрезка: каждый дышит и клонится, над ними искры
  K.fire = function (n, o) {
    o = o || {};
    var c = this, x0 = o.x0 == null ? 0 : o.x0, x1 = o.x1 == null ? c.w : o.x1, y = o.y == null ? c.h + 2 : o.y, H = o.h || c.u * .7, life = o.life || 1.1, k = Math.max(3, n), tg = [], i, pal = o.pal || ['#ff4a12', '#ff8a1e', '#ffe27a'], wait = o.t || 0;
    for (i = 0; i < k; i++) { var f = (i + r(.1, .9)) / k, mid = o.round ? Math.sqrt(Math.max(.05, 1 - Math.pow(f * 2 - 1, 2))) : 1; tg.push({x: x0 + (x1 - x0) * f, y: o.round ? y - (1 - mid) * H * .3 : y, h: H * r(.5, 1.1) * mid, w: Math.max(H * .15, (x1 - x0) / k * .95) * r(.7, 1.15), p: r(0, 6), v: r(9, 15), d: r(0, .16), e: r(0, .3), l: r(-.25, .25) + (o.lean || 0)}); }
    c.paint(function (g, s) {
      [[1, pal[0], .42], [.74, pal[1], .6], [.42, pal[2], .85]].forEach(function (z) {
        tg.forEach(function (q) {
          var up = eo((s - q.d) / .16), dn = cl((life - q.e - s) / .3), h = q.h * z[0] * up * (.35 + .65 * dn) * (.78 + .22 * Math.sin(s * q.v + q.p)), w = q.w * z[0] * (.6 + .4 * dn), sway = (Math.sin(s * q.v * .7 + q.p * 2) * .22 + q.l) * h, a = z[2] * Math.min(1, dn * 1.6) * up;
          if (h < 2 || a <= 0) return;
          var G = g.createLinearGradient(0, q.y, 0, q.y - h);
          if (o.round || o.soft) { G.addColorStop(0, rgba(z[1], 0)); G.addColorStop(.38, rgba(z[1], a)); } else G.addColorStop(0, rgba(z[1], a));      // горит посреди карточки — основание тает
          G.addColorStop(.6, rgba(z[1], a * .75)); G.addColorStop(1, rgba(z[1], 0));
          g.fillStyle = G; g.beginPath(); g.moveTo(q.x - w, q.y); g.bezierCurveTo(q.x - w * 1.15, q.y - h * .35, q.x - w * .1 + sway * .3, q.y - h * .55, q.x + sway, q.y - h); g.bezierCurveTo(q.x + w * .5 + sway * .4, q.y - h * .55, q.x + w * 1.2, q.y - h * .3, q.x + w, q.y); g.closePath(); g.fill();
        });
      });
    }, {wait: wait, life: life, add: !c.pale});
    for (i = 0; i < k * (o.sp == null ? .9 : o.sp); i++) c.add({x: r(x0, x1), y: y - r(0, H * .4), vx: r(-20, 20), vy: -H * r(1.1, 2.6), wob: 30, k: 1.1, s: c.u * r(.013, .026), life: r(.4, .9), wait: wait + r(.05, life * .8), color: o.sc ? pick(o.sc) : pick(['#ffd27a', '#ff9a3a']), glow: true, add: !c.pale});
  };

  /* ---------- кирпичики: рисунки ---------- */
  K.clipCard = function (g) {                     // заливки — только внутри карточки, со скруглением
    g.beginPath();
    if (g.roundRect) g.roundRect(0, 0, this.w, this.h, this.rad); else g.rect(0, 0, this.w, this.h);
    g.clip();
  };
  // вспышка света в точке
  K.bloom = function (x, y, rad, col, t, life, al) {
    var self = this, cc = rgb(col); al = al || 1; life = life || .4;
    this.paint(function (g, s) {
      var k = s / life, a = (k < .12 ? k / .12 : Math.pow(1 - (k - .12) / .88, 1.6)) * al * (self.pale ? .75 : 1), R = rad * (.65 + .35 * eo(k * 2)), q = g.createRadialGradient(x, y, 0, x, y, R);
      q.addColorStop(0, 'rgba(255,255,255,' + (.9 * a).toFixed(3) + ')'); q.addColorStop(.22, 'rgba(' + cc + ',' + (.75 * a).toFixed(3) + ')'); q.addColorStop(.55, 'rgba(' + cc + ',' + (.24 * a).toFixed(3) + ')'); q.addColorStop(1, 'rgba(' + cc + ',0)');
      g.fillStyle = q; g.beginPath(); g.arc(x, y, R, 0, 7); g.fill();
    }, {wait: t || 0, life: life, add: !this.pale});
  };
  // цвет заливает карточку изнутри и сходит; o: al — сила, edge — свечение от краёв, а не от точки
  K.wash = function (col, t, life, al, edge) {
    var c = this, cc = rgb(col);
    this.paint(function (g, s) {
      var k = s / life, a = (k < .12 ? k / .12 : 1 - (k - .12) / .88) * al, q, e = Math.min(c.h * .55, c.u * .5);
      c.clipCard(g);
      if (!edge) { q = g.createRadialGradient(c.x, c.y, 0, c.x, c.y, c.w * .7); q.addColorStop(0, 'rgba(' + cc + ',' + a.toFixed(3) + ')'); q.addColorStop(1, 'rgba(' + cc + ',' + (a * .25).toFixed(3) + ')'); g.fillStyle = q; g.fillRect(0, 0, c.w, c.h); return; }
      [[0, 0, 0, e, 0, 0, c.w, e], [0, c.h, 0, c.h - e, 0, c.h - e, c.w, e], [0, 0, e, 0, 0, 0, e, c.h], [c.w, 0, c.w - e, 0, c.w - e, 0, e, c.h]].forEach(function (b) {
        q = g.createLinearGradient(b[0], b[1], b[2], b[3]); q.addColorStop(0, 'rgba(' + cc + ',' + a.toFixed(3) + ')'); q.addColorStop(1, 'rgba(' + cc + ',0)'); g.fillStyle = q; g.fillRect(b[4], b[5], b[6], b[7]);
      });
    }, {wait: t || 0, life: life});
  };
  // звезда удара: рваные лучи на мгновение
  K.star = function (x, y, rad, col, t, life) {
    var n = 9 + Math.floor(r(0, 5)), a0 = r(0, 6), rays = [], i, c = this; life = life || .18;
    for (i = 0; i < n * 2; i++) rays.push([a0 + i / n / 2 * TAU + r(-.13, .13), i % 2 ? r(.13, .22) : r(.34, 1)]);
    this.paint(function (g, s) {
      var k = s / life, R = rad * (.45 + .55 * eo(k * 2.2)), a = Math.min(1, (1 - k) * 1.8);
      function shape(m) { g.beginPath(); rays.forEach(function (p, j) { var q = R * p[1] * m; g[j ? 'lineTo' : 'moveTo'](x + Math.cos(p[0]) * q, y + Math.sin(p[0]) * q); }); g.closePath(); g.fill(); }
      var q = g.createRadialGradient(x, y, 0, x, y, R * 1.2);
      q.addColorStop(0, 'rgba(255,255,255,' + a.toFixed(3) + ')'); q.addColorStop(.3, rgba(c.pale ? col[0] : col[1], a)); q.addColorStop(.6, rgba(col[0], .6 * a)); q.addColorStop(1, rgba(col[0], 0));
      g.fillStyle = q; shape(1.2); g.fillStyle = 'rgba(255,255,255,' + (.9 * a).toFixed(3) + ')'; shape(.42);
    }, {wait: t || 0, life: life, add: !this.pale});
  };
  // четырёхлучевой блик: укол, грань клинка
  K.glint = function (x, y, rad, col, t, life, ang) {
    life = life || .3; ang = ang == null ? r(-.3, .3) : ang;
    this.paint(function (g, s) {
      var k = s / life, R = rad * (k < .25 ? k / .25 : 1 - (k - .25) * .5), a = 1 - ei(k), i;
      g.translate(x, y); g.rotate(ang);
      for (i = 0; i < 4; i++) { g.rotate(Math.PI / 2); var L = R * (i % 2 ? 1 : .55); g.fillStyle = rgba(col[0], .7 * a); g.beginPath(); g.moveTo(-R * .09, 0); g.lineTo(0, -L); g.lineTo(R * .09, 0); g.fill(); g.fillStyle = 'rgba(255,255,255,' + a.toFixed(3) + ')'; g.beginPath(); g.moveTo(-R * .04, 0); g.lineTo(0, -L * .8); g.lineTo(R * .04, 0); g.fill(); }
    }, {wait: t || 0, life: life, add: !this.pale});
  };
  function ribbon(g, pts, w, col, al) {
    var n = pts.length - 1, a = pts[0], b = pts[n], up = [], dn = [], G, i;
    if (Math.hypot(b[0] - a[0], b[1] - a[1]) < 1) return;
    G = g.createLinearGradient(a[0], a[1], b[0], b[1]); G.addColorStop(0, rgba(col, 0)); G.addColorStop(1, rgba(col, al));
    for (i = 0; i <= n; i++) { var q = pts[Math.min(n, i + 1)], z = pts[Math.max(0, i - 1)], dx = q[0] - z[0], dy = q[1] - z[1], l = Math.hypot(dx, dy) || 1, m = w / 2 * i / n; up.push([pts[i][0] - dy / l * m, pts[i][1] + dx / l * m]); dn.unshift([pts[i][0] + dy / l * m, pts[i][1] - dx / l * m]); }
    g.fillStyle = G; g.beginPath(); up.concat(dn).forEach(function (p, j) { g[j ? 'lineTo' : 'moveTo'](p[0], p[1]); }); g.closePath(); g.fill();
  }
  function path(at, u0, u1, n) { var o = [], i; for (i = 0; i <= n; i++) o.push(at(Math.max(0, u0 + (u1 - u0) * i / n))); return o; }
  function along(p, u) { var v = 1 - u; return [v * v * p[0] + 2 * v * u * p[2] + u * u * p[4], v * v * p[1] + 2 * v * u * p[3] + u * u * p[5]]; }
  // серп клинка: p — кривая [x0,y0, cx,cy, x1,y1]; клинок пролетает по ней, за ним остаётся рана, она остывает от белого к красному
  // o: w — толщина серпа, t, dur, col, wound (0 — без раны), hot — цвет раны в начале
  K.slash = function (p, o) {
    var c = this, col = o.col || C.steel, w = o.w || c.u * .16, dur = o.dur || .16, N = 26, nx = p[5] - p[1], ny = -(p[4] - p[0]), nl = Math.hypot(nx, ny) || 1, side = o.side || 1, life = dur + .26, i, jag = [];
    nx = nx / nl * side; ny = ny / nl * side;
    c.paint(function (g, s) {
      var head = eo(s / dur), tail = Math.max(0, eo((s - dur * .45) / (dur * 1.5))), a = Math.min(1, (life - s) / .2), j, u, q, m;
      if (tail >= head) return;
      function crescent(k, rgbs, al) {                                  // хвост прозрачный, к голове ярче
        var A = along(p, tail), B = along(p, head), G = g.createLinearGradient(A[0], A[1], B[0], B[1]), out = [], inn = [];
        G.addColorStop(0, 'rgba(' + rgbs + ',0)'); G.addColorStop(.5, 'rgba(' + rgbs + ',' + (al * a * .32).toFixed(3) + ')'); G.addColorStop(1, 'rgba(' + rgbs + ',' + (al * a).toFixed(3) + ')');
        for (j = 0; j <= N; j++) { u = tail + (head - tail) * j / N; q = along(p, u); m = Math.pow(Math.sin(Math.PI * Math.min(1, .04 + .93 * j / N)), .7) * Math.min(1, u * 5) * w * k; out.push(q); inn.unshift([q[0] + nx * m, q[1] + ny * m]); }
        g.beginPath(); out.concat(inn).forEach(function (z, i2) { g[i2 ? 'lineTo' : 'moveTo'](z[0], z[1]); }); g.closePath(); g.fillStyle = G; g.fill();
      }
      crescent(1.7, rgb(col[0]), .28); crescent(1, rgb(col[0]), .7); crescent(.5, c.pale ? '93,111,146' : '255,255,255', 1);
      g.lineCap = 'round'; g.strokeStyle = c.pale ? rgba('#4d5f82', .8 * a) : 'rgba(255,255,255,' + a.toFixed(3) + ')'; g.lineWidth = Math.max(1, w * .07);         // режущая кромка
      g.beginPath(); for (j = Math.floor(N * .4); j <= N; j++) { q = along(p, tail + (head - tail) * j / N); g[j === Math.floor(N * .4) ? 'moveTo' : 'lineTo'](q[0], q[1]); } g.stroke();
    }, {wait: o.t || 0, life: life, add: !c.pale});
    if (o.wound === 0) return;
    for (i = 0; i <= 16; i++) jag.push(r(-1, 1) * (o.jag == null ? 1.3 : o.jag));
    var hold = o.wound || 1.1, hot = o.hot || '#fff0dc', cold = o.cold || '#b01a22', ww = o.ww || Math.max(2, c.u * .045);
    c.paint(function (g, s) {
      var grow = cl(s / dur), k = s / hold, a = 1 - ei(k), heat = Math.max(0, 1 - s / .35), j, q;
      function gash(k, style) {
        var n = Math.max(2, Math.round(16 * grow)), up = [], dn = [];
        for (j = 0; j <= n; j++) { q = along(p, .06 + .88 * j / 16); var m = ww * k * (.12 + .88 * Math.pow(Math.sin(Math.PI * cl(j / 16)), .75)) * (1 + jag[(j * 5) % 17] * .16) / 2; up.push([q[0] + nx * (jag[j] + m), q[1] + ny * (jag[j] + m)]); dn.unshift([q[0] + nx * (jag[j] - m), q[1] + ny * (jag[j] - m)]); }
        g.beginPath(); up.concat(dn).forEach(function (z, i2) { g[i2 ? 'lineTo' : 'moveTo'](z[0], z[1]); }); g.closePath(); g.fillStyle = style; g.fill();
      }
      gash(2.1, rgba('#1a0406', .5 * a)); gash(1.15, rgba(cold, .95 * a)); gash(.5, rgba('#5e060c', .8 * a));
      if (heat > 0) { gash(1.3, rgba('#ff7a5a', .8 * heat)); gash(.7, rgba(hot, heat)); }
    }, {wait: (o.t || 0) + dur * .25, life: hold});
  };
  // выпад: узкий луч от края до точки, прокол с красным краем
  K.thrust = function (x0, y0, x1, y1, o) {
    var c = this, w = o.w || c.u * .05, dur = o.dur || .09, col = o.col || C.steel, life = dur + .2, a = Math.atan2(y1 - y0, x1 - x0), L = Math.hypot(x1 - x0, y1 - y0), R = o.hole == null ? c.u * .055 : o.hole;
    c.paint(function (g, s) {
      var h = eo(s / dur), t = eo((s - dur * .5) / (dur * 1.7)), al = Math.min(1, (life - s) / .15);
      if (t >= h) return;
      g.translate(x0, y0); g.rotate(a);
      [[2.8, col[0], .3], [1.3, col[0], .75], [.55, c.pale ? '#4d5f82' : '#ffffff', 1]].forEach(function (q) {
        var A = L * t, B = L * h, G = g.createLinearGradient(A, 0, B, 0);
        G.addColorStop(0, rgba(q[1], 0)); G.addColorStop(.55, rgba(q[1], .35 * q[2] * al)); G.addColorStop(1, rgba(q[1], q[2] * al));
        g.fillStyle = G; g.beginPath(); g.moveTo(A, 0); g.quadraticCurveTo(A + (B - A) * .75, -w * q[0], B, 0); g.quadraticCurveTo(A + (B - A) * .75, w * q[0], A, 0); g.fill();
      });
    }, {wait: o.t || 0, life: life, add: !c.pale});
    if (R > 0) c.hole(x1, y1, R, (o.t || 0) + dur, o.hold || 1);
    c.glint(x1, y1, (o.gl || c.u * .42), col, (o.t || 0) + dur * .9, .26, a);
  };
  // пробоина: тёмная середина, горячий край остывает
  K.hole = function (x, y, R, t, life, rim) {
    rim = rim || ['#ff8a6a', '#8f1219'];
    this.paint(function (g, s) {
      var k = s / life, a = 1 - ei(k), q = R * eo(s / .06), h = Math.max(0, 1 - s / .3);
      g.fillStyle = 'rgba(14,4,5,' + (.85 * a).toFixed(3) + ')'; g.beginPath(); g.arc(x, y, q, 0, 7); g.fill();
      g.lineWidth = Math.max(1.4, R * .34); g.strokeStyle = rgba(rim[1], a); g.stroke();
      if (h > 0) { g.strokeStyle = rgba(rim[0], h); g.lineWidth = Math.max(1, R * .22); g.stroke(); }
    }, {wait: t, life: life});
  };
  // вмятина: карточка продавлена, тень гуще к середине
  K.dent = function (x, y, R, t, life) {
    var soft = this.pale ? .5 : 1;
    this.paint(function (g, s) {
      var k = s / life, a = (1 - ei(k)) * Math.min(1, s / .03) * soft, q = R * (.8 + .2 * eo(s / .12)), gr = g.createRadialGradient(x, y - q * .1, q * .1, x, y, q);
      g.save(); g.translate(x, y); g.scale(1, .72); g.translate(-x, -y);
      gr.addColorStop(0, 'rgba(0,0,0,' + (.62 * a).toFixed(3) + ')'); gr.addColorStop(.7, 'rgba(0,0,0,' + (.36 * a).toFixed(3) + ')'); gr.addColorStop(1, 'rgba(0,0,0,0)');
      g.fillStyle = gr; g.beginPath(); g.arc(x, y, q, 0, 7); g.fill();
      g.restore();
    }, {wait: t || 0, life: life || 1});
  };
  // трещины от точки: ломаные с ветками, тёмный шов и светлая грань; o: n, len, t, life, col, glow — светятся изнутри
  K.cracks = function (x, y, o) {
    var c = this, n = o.n || 6, len = o.len || c.u * .7, t = o.t || 0, life = o.life || 1.1, col = o.col || '#efe3c8', br = [], i, a0 = r(0, 6), flat = o.flat == null ? .7 : o.flat, w = o.w || Math.max(1.3, c.u * .024);
    function walk(px, py, a, L, d) {
      var pts = [[px, py]], k = 0, m = Math.max(3, Math.round(L / (c.u * .13)));
      for (k = 0; k < m; k++) { a += r(-.36, .36); px += Math.cos(a) * L / m; py += Math.sin(a) * L / m * flat; pts.push([px, py]); if (d < 1 && k > 0 && k < m - 1 && Math.random() < .3) walk(px, py, a + pick([-1, 1]) * r(.5, 1), L * r(.25, .45), d + 1); }
      br.push([pts, d]);
    }
    for (i = 0; i < n; i++) walk(x + Math.cos(a0 + i / n * TAU) * (o.r0 || 0), y + Math.sin(a0 + i / n * TAU) * (o.r0 || 0) * flat, a0 + i / n * TAU + r(-.25, .25), len * r(.55, 1.1), 0);
    c.paint(function (g, s) {
      var a = 1 - ei(s / life), grow = eo(s / (o.dur || .12));
      g.lineCap = 'round'; g.lineJoin = 'round';
      function lines(dx, dy, style, k) { g.strokeStyle = style; br.forEach(function (b) { var m = b[0].length - 1, e = m * (b[1] ? cl(grow * 1.6 - .6) : grow), j; if (e <= 0) return; g.lineWidth = w * k * (b[1] ? .6 : 1); g.beginPath(); for (j = 0; j <= e; j++) g[j ? 'lineTo' : 'moveTo'](b[0][j][0] + dx, b[0][j][1] + dy); g.stroke(); }); }
      if (o.glow) { lines(0, 0, rgba(o.glow, .16 * a), 5); lines(0, 0, rgba(o.glow, .3 * a), 2.6); lines(0, 0, rgba(o.glow, .9 * a), 1.2); lines(0, 0, 'rgba(255,255,255,' + (.9 * a).toFixed(3) + ')', .5); }
      else { lines(.8, 1.1, rgba(col, .75 * a), 1.1); lines(0, 0, 'rgba(12,8,6,' + ((c.pale ? .7 : .9) * a).toFixed(3) + ')', c.pale ? 1 : 1.25); }
    }, {wait: t, life: life, add: !!o.glow && !c.pale});
  };
  // молния: ломаная каждые 45 мс меняет форму; pts — опорные точки, o: w, t, life, col, forks
  K.bolt = function (pts, o) {
    var c = this, col = o.col || C.lightning, w = o.w || c.u * .035, life = o.life || .34, amp = o.amp || c.u * .13, cur = null, at = -1;
    function rough(a, b, d) { if (!d) return [b]; var m = [(a[0] + b[0]) / 2 + r(-1, 1) * amp * d * .28, (a[1] + b[1]) / 2 + r(-1, 1) * amp * d * .28]; return rough(a, m, d - 1).concat(rough(m, b, d - 1)); }
    function make() {
      var main = [pts[0]], i, out = [], k;
      for (i = 0; i < pts.length - 1; i++) main = main.concat(rough(pts[i], pts[i + 1], 4));
      out.push([main, 1]);
      for (i = 0; i < (o.forks || 0); i++) { k = main[Math.floor(r(.2, .85) * main.length)]; out.push([[k].concat(rough(k, [k[0] + r(-1, 1) * c.u * .6, k[1] + r(-.2, 1) * c.u * .5], 3)), .45]); }
      return out;
    }
    c.paint(function (g, s) {
      var fr = Math.floor(s / .045), a = s < life * .55 ? (fr % 3 === 2 ? .45 : 1) : Math.max(0, 1 - (s - life * .55) / (life * .45));
      if (fr !== at) { cur = make(); at = fr; }
      g.lineCap = 'round'; g.lineJoin = 'round';
      [[8, rgba(col[0], .07 * a)], [5, rgba(col[0], .12 * a)], [2.6, rgba(col[0], .4 * a)], [1.5, rgba(col[0], .7 * a)], [.9, c.pale ? rgba('#2f5fae', a) : 'rgba(255,255,255,' + a.toFixed(3) + ')']].forEach(function (q) { g.strokeStyle = q[1]; cur.forEach(function (b) { g.lineWidth = w * q[0] * b[1]; g.beginPath(); b[0].forEach(function (p, j) { g[j ? 'lineTo' : 'moveTo'](p[0], p[1]); }); g.stroke(); }); });
    }, {wait: o.t || 0, life: life, add: !c.pale});
  };
  // луч: вспыхивает на всю длину, дрожит и сужается
  K.beam = function (x0, y0, x1, y1, o) {
    var c = this, col = o.col, w = o.w || c.u * .09, life = o.life || .42, grow = o.grow || .07;
    c.paint(function (g, s) {
      var h = eo(s / grow), k = s < life * .4 ? 1 : Math.max(0, 1 - (s - life * .4) / (life * .6)), ww = w * (k * .85 + .15 * Math.sin(s * 90) * k), X = x0 + (x1 - x0) * h, Y = y0 + (y1 - y0) * h;
      g.lineCap = 'round';
      [[4.2, .13], [2.4, .32], [1.35, .85]].forEach(function (q) { g.strokeStyle = rgba(col[0], q[1] * k); g.lineWidth = ww * q[0]; g.beginPath(); g.moveTo(x0, y0); g.lineTo(X, Y); g.stroke(); });
      g.strokeStyle = c.pale ? rgba(col[1], k) : 'rgba(255,255,255,' + (.95 * k).toFixed(3) + ')'; g.lineWidth = ww * .6; g.beginPath(); g.moveTo(x0, y0); g.lineTo(X, Y); g.stroke();
    }, {wait: o.t || 0, life: life, add: !c.pale});
  };
  // столп: опускается сверху (up — бьёт снизу), внизу — пятно света
  K.pillar = function (x, w, col, o) {
    o = o || {};
    var c = this, life = o.life || .85, over = c.u * (o.over || 1), top = -over, bot = c.h + (o.up ? 0 : 4), H0 = bot - top, dur = o.dur || .1, dark = o.dark;
    c.paint(function (g, s) {
      var h = o.up ? eo(s / (dur * 1.6)) : ei(s / dur) || 0, k = s < life * .45 ? 1 : Math.max(0, 1 - (s - life * .45) / (life * .55)), W = w * (.75 + .25 * k) * (1 + .04 * Math.sin(s * 60)), q, y0 = o.up ? bot - H0 * h : top, y1 = o.up ? bot : top + H0 * Math.min(1, h), m;
      if (s >= dur) { if (!o.up) y1 = bot; }
      q = g.createLinearGradient(x - W, 0, x + W, 0);
      q.addColorStop(0, rgba(col[0], 0)); q.addColorStop(.3, rgba(col[0], .5 * k)); q.addColorStop(.5, dark ? rgba(col[1], .9 * k) : 'rgba(255,255,255,' + (.92 * k).toFixed(3) + ')'); q.addColorStop(.7, rgba(col[0], .5 * k)); q.addColorStop(1, rgba(col[0], 0));
      g.fillStyle = q; g.fillRect(x - W, y0, W * 2, Math.max(0, y1 - y0));
      m = g.globalCompositeOperation; g.globalCompositeOperation = 'destination-in';                       // у верхнего края столп тает
      g.globalCompositeOperation = m;
    }, {wait: o.t || 0, life: life, add: !c.pale});
    c.paint(function (g, s) {
      var k = cl(s / .08) * Math.max(0, 1 - s / (life * 1.1)), q;
      g.translate(x, bot - 2); g.scale(1, .22);
      q = g.createRadialGradient(0, 0, 0, 0, 0, w * 3.2); q.addColorStop(0, 'rgba(255,255,255,' + (.85 * k).toFixed(3) + ')'); q.addColorStop(.35, rgba(col[0], .6 * k)); q.addColorStop(1, rgba(col[0], 0));
      g.fillStyle = q; g.beginPath(); g.arc(0, 0, w * 3.2, 0, 7); g.fill();
    }, {wait: (o.t || 0) + (o.up ? 0 : dur), life: life * 1.1, add: !c.pale});
  };
  // кристаллы льда: растут из кромки гранёными шипами; at — [x, y, угол], n — сколько в пучке
  K.ice = function (x, y, ang, len, o) {
    o = o || {};
    var n = o.n || 5, sp = [], i, life = o.life || 1.3, self = this;
    for (i = 0; i < n; i++) { var f = (i - (n - 1) / 2) / Math.max(1, (n - 1) / 2); sp.push([ang + f * (o.fan || .9) + r(-.12, .12), len * (1 - Math.abs(f) * .5) * r(.75, 1.1), len * r(.1, .17), r(0, .07)]); }
    this.paint(function (g, s) {
      var a = s > life - .3 ? (life - s) / .3 : 1;
      sp.forEach(function (p) {
        var h = eo((s - p[3]) / .16), L = p[1] * h, w = p[2] * Math.min(1, h * 1.3), q;
        if (h <= 0) return;
        g.save(); g.translate(x, y); g.rotate(p[0]);
        q = g.createLinearGradient(0, 0, L, 0); q.addColorStop(0, 'rgba(190,232,255,' + (.55 * a).toFixed(3) + ')'); q.addColorStop(1, 'rgba(255,255,255,' + (.98 * a).toFixed(3) + ')');
        g.fillStyle = q; g.beginPath(); g.moveTo(0, -w); g.lineTo(L * .72, -w * .8); g.lineTo(L, 0); g.lineTo(0, 0); g.closePath(); g.fill();
        g.fillStyle = 'rgba(96,178,232,' + ((self.pale ? .9 : .62) * a).toFixed(3) + ')'; g.beginPath(); g.moveTo(0, 0); g.lineTo(L, 0); g.lineTo(L * .72, w * .8); g.lineTo(0, w); g.closePath(); g.fill();
        g.strokeStyle = 'rgba(255,255,255,' + (.85 * a).toFixed(3) + ')'; g.lineWidth = 1; g.beginPath(); g.moveTo(0, 0); g.lineTo(L, 0); g.stroke();
        g.restore();
      });
    }, {wait: o.t || 0, life: life});
  };
  // иней ползёт по карточке: ветвистые иголки от кромки
  K.rime = function (n, o) {
    var c = this, lines = [], i, life = o.life || 1.5;
    function twig(x, y, a, L, d) { var x1 = x + Math.cos(a) * L, y1 = y + Math.sin(a) * L, k; lines.push([x, y, x1, y1, d]); if (d < 2) for (k = 1; k < 4; k++) { var px = x + (x1 - x) * k / 4, py = y + (y1 - y) * k / 4; twig(px, py, a + 1.05, L * .34, d + 1); twig(px, py, a - 1.05, L * .34, d + 1); } }
    for (i = 0; i < n; i++) { var top = i % 2, x = c.w * (i + r(.2, .8)) / n; twig(x, top ? 0 : c.h, (top ? 1 : -1) * r(1.1, 2.05), Math.min(c.h * .75, c.u * .5) * r(.6, 1), 0); }
    c.paint(function (g, s) {
      var a = s > life * .6 ? 1 - (s - life * .6) / (life * .4) : 1;
      c.clipCard(g); g.lineCap = 'round';
      lines.forEach(function (l) { var h = cl((s - l[4] * .09) / .2); if (h <= 0) return; g.strokeStyle = (c.pale ? 'rgba(70,140,200,' : 'rgba(222,244,255,') + ((.85 - l[4] * .2) * a).toFixed(3) + ')'; g.lineWidth = 1.7 - l[4] * .45; g.beginPath(); g.moveTo(l[0], l[1]); g.lineTo(l[0] + (l[2] - l[0]) * h, l[1] + (l[3] - l[1]) * h); g.stroke(); });
    }, {wait: o.t || 0, life: life});
  };
  // волна давления: дуга с толщиной и бликом, катится от точки
  K.shock = function (x, y, R, o) {
    var life = o.life || .5, col = o.col || C.thunder, w = o.w || this.u * .09, c = this, ry = o.ry || .8, a0 = o.a0 == null ? 0 : o.a0, a1 = o.a1 == null ? TAU : o.a1;
    this.paint(function (g, s) {
      var k = s / life, q = R * eo(k), a = Math.pow(1 - k, 1.3), W = w * (1 - k * .5);
      g.lineCap = 'butt';
      [[2.2, .12, -.5], [.8, .4, 0], [.24, .8, .3]].forEach(function (z) { g.strokeStyle = z[0] < .5 ? (c.pale ? rgba(deep(col[0]), a) : 'rgba(255,255,255,' + (z[1] * a).toFixed(3) + ')') : rgba(col[0], z[1] * a); g.lineWidth = W * z[0]; g.beginPath(); g.ellipse(x, y, Math.max(1, q + W * z[2]), Math.max(1, (q + W * z[2]) * ry), 0, a0, a1); g.stroke(); });
    }, {wait: o.t || 0, life: life, add: !c.pale});
  };
  // пузыри: поднимаются, лопаются
  K.bubbles = function (n, o) {
    o = o || {};
    var c = this, i, col = o.col || C.poison;
    for (i = 0; i < n; i++) (function () {
      var x = o.x != null ? o.x + r(-1, 1) * (o.sx || 20) : r(.05, .95) * c.w, y = o.y != null ? o.y + r(-1, 1) * (o.sy || 8) : c.h * r(.6, 1), R = (o.size || c.u * .06) * r(.5, 1.3), v = r(24, 70) * (o.v || 1), ph = r(0, 6), life = r(.5, .95) * (o.life || 1);
      c.paint(function (g, s) {
        var k = s / life, px = x + Math.sin(s * 6 + ph) * 4, py = y - v * s, pop = k > .86, q = R * Math.min(1, .3 + k * 2) * (pop ? 1 + (k - .86) * 5 : 1), a = pop ? (1 - k) / .14 : 1;
        g.fillStyle = rgba(col[0], (pop ? .1 : .3) * a); g.strokeStyle = rgba(c.pale ? col[0] : col[1], .9 * a); g.lineWidth = 1.4; g.beginPath(); g.arc(px, py, q, 0, 7); g.fill(); g.stroke();
        if (!pop) { g.fillStyle = 'rgba(255,255,255,' + (.8 * a).toFixed(3) + ')'; g.beginPath(); g.arc(px - q * .35, py - q * .35, q * .2, 0, 7); g.fill(); }
      }, {wait: (o.t || 0) + r(0, o.jit == null ? .5 : o.jit), life: life});
    })();
  };
  // потёки: густая жидкость ползёт от верхней кромки, капля на конце
  K.drips = function (n, o) {
    var c = this, i;
    for (i = 0; i < n; i++) (function () {
      var x = o.x != null ? o.x + r(-1, 1) * o.sx : c.w * (i + r(.15, .85)) / n, y0 = o.y == null ? 0 : o.y, L = (o.len || c.h) * r(.45, 1), w = (o.w || c.u * .04) * r(.7, 1.3), life = (o.life || 1.3) * r(.85, 1.1);
      c.paint(function (g, s) {
        var h = Math.pow(cl(s / (life * .75)), 1.4), a = s > life * .7 ? 1 - (s - life * .7) / (life * .3) : 1, y = y0 + L * h, q = g.createLinearGradient(0, y0, 0, y);
        q.addColorStop(0, rgba(o.col[0], .2 * a)); q.addColorStop(1, rgba(o.col[0], .95 * a));
        g.fillStyle = q; g.beginPath(); g.moveTo(x - w * .4, y0); g.lineTo(x - w * .5, y - w); g.arc(x, y - w * .2, w, Math.PI, 0, true); g.lineTo(x + w * .4, y0); g.closePath(); g.fill();
        g.fillStyle = rgba(o.col[1], .75 * a); g.beginPath(); g.arc(x - w * .3, y - w * .45, w * .26, 0, 7); g.fill();
      }, {wait: (o.t || 0) + r(0, .3), life: life});
    })();
  };

  /* ---------- кирпичики для магии ---------- */
  // лучи света из точки: медленно поворачиваются
  K.rays = function (x, y, R, col, t, life, n) {
    var a0 = r(0, 6), L = [], i; n = n || 12;
    for (i = 0; i < n; i++) L.push([a0 + i / n * TAU + r(-.12, .12), r(.5, 1), r(.03, .075)]);
    this.paint(function (g, s) {
      var k = s / life, a = (k < .15 ? k / .15 : 1 - (k - .15) / .85), q = g.createRadialGradient(x, y, 0, x, y, R);
      q.addColorStop(0, rgba(col[1], .75 * a)); q.addColorStop(.5, rgba(col[0], .32 * a)); q.addColorStop(1, rgba(col[0], 0)); g.fillStyle = q;
      L.forEach(function (p) { var b = p[0] + s * .25; g.beginPath(); g.moveTo(x, y); g.lineTo(x + Math.cos(b - p[2]) * R * p[1], y + Math.sin(b - p[2]) * R * p[1]); g.lineTo(x + Math.cos(b + p[2]) * R * p[1], y + Math.sin(b + p[2]) * R * p[1]); g.closePath(); g.fill(); });
    }, {wait: t || 0, life: life, add: !this.pale});
  };
  // силовое поле: расходящийся шестиугольник с двойной гранью
  K.hex = function (x, y, R, col, t, life, rot) {
    var c = this; rot = rot || 0;
    this.paint(function (g, s) {
      var k = s / life, a = Math.pow(1 - k, 1.2), q = R * eo(k), i;
      function poly(m) { g.beginPath(); for (i = 0; i <= 6; i++) { var b = rot + i / 6 * TAU; g[i ? 'lineTo' : 'moveTo'](x + Math.cos(b) * q * m, y + Math.sin(b) * q * m * .8); } g.closePath(); }
      poly(1); g.fillStyle = rgba(col[0], .14 * a); g.fill(); g.lineJoin = 'round';
      g.strokeStyle = rgba(col[0], .35 * a); g.lineWidth = c.u * .09 * (1 - k * .5); g.stroke(); g.strokeStyle = c.pale ? rgba(col[0], a) : rgba(col[1], .95 * a); g.lineWidth = Math.max(1.4, c.u * .022); g.stroke(); poly(.8); g.strokeStyle = rgba(col[0], .5 * a); g.lineWidth = 1.2; g.stroke();
    }, {wait: t || 0, life: life, add: !c.pale});
  };
  // дрожащие кольца внутри головы: контур плывёт
  K.warp = function (x, y, R, col, t, life, waves) {
    var c = this, p = r(0, 6); waves = waves || 5;
    this.paint(function (g, s) {
      var k = s / life, a = Math.sin(Math.PI * Math.min(1, k * 1.05)), q = R * (.25 + .75 * eo(k)), i;
      [[-2, '#5ae6ff', .55], [2, col[0], .8], [0, col[1], .75]].forEach(function (z) {
        g.strokeStyle = rgba(z[1], z[2] * a); g.lineWidth = Math.max(1.4, c.u * .02); g.beginPath();
        for (i = 0; i <= 60; i++) { var b = i / 60 * TAU, m = q * (1 + .13 * Math.sin(b * waves + s * 13 + p) + .05 * Math.sin(b * (waves + 3) - s * 19)); g[i ? 'lineTo' : 'moveTo'](x + z[0] + Math.cos(b) * m, y + Math.sin(b) * m * .72); }
        g.stroke();
      });
    }, {wait: t || 0, life: life, add: !c.pale});
  };
  // помехи: полосы строки сдвигаются в стороны
  K.glitch = function (n, o) {
    var c = this, i;
    for (i = 0; i < n; i++) (function () {
      var y = r(.02, .92) * c.h, h = r(.03, .11) * c.h + 1, dx = r(-1, 1) * c.u * .2, col = pick(o.cols), at = r(0, o.span || .5);
      c.paint(function (g, s) { var a = Math.floor(s / .05) % 2 ? .35 : .85; c.clipCard(g); var q = g.createLinearGradient(0, 0, c.w, 0); q.addColorStop(0, rgba(col, 0)); q.addColorStop(.5, rgba(col, .5 * a)); q.addColorStop(1, rgba(col, 0)); g.fillStyle = q; g.fillRect(dx * (1 + s * 6), y, c.w, h); }, {wait: (o.t || 0) + at, life: r(.1, .22), add: !c.pale});
    })();
  };
  // проеденные пятна: растут, край шипит цветом
  K.eaten = function (x, y, R, col, t, life) {
    var c = this, n = 14, m = [], i; for (i = 0; i < n; i++) m.push(r(.68, 1.12));
    this.paint(function (g, s) {
      var k = s / life, a = 1 - ei(k), q = R * (.35 + .65 * eo(s / (life * .6)));
      function blob(z) { g.beginPath(); for (i = 0; i <= n; i++) { var b = (i % n) / n * TAU, d = q * z * m[i % n] * (1 + .05 * Math.sin(s * 14 + i * 2)); if (!i) g.moveTo(x + Math.cos(b) * d, y + Math.sin(b) * d * .8); else { var e = (i - .5) / n * TAU, f = q * z * 1.02; g.quadraticCurveTo(x + Math.cos(e) * f, y + Math.sin(e) * f * .8, x + Math.cos(b) * d, y + Math.sin(b) * d * .8); } } g.closePath(); }
g.shadowColor = rgba(col[0], a); g.shadowBlur = R * .5; blob(1); g.fillStyle = rgba(col[0], .9 * a); g.fill(); g.shadowBlur = 0;
      var z = g.createRadialGradient(x, y, 0, x, y, q); z.addColorStop(0, 'rgba(10,12,4,' + (.92 * a).toFixed(3) + ')'); z.addColorStop(.72, 'rgba(18,20,6,' + (.88 * a).toFixed(3) + ')'); z.addColorStop(1, rgba(col[0], 0)); blob(.96); g.fillStyle = z; g.fill();
    }, {wait: t || 0, life: life});
  };
  // струя из-за края: огонь, лёд, яд, свет — клубы летят конусом
  K.jet = function (o) {
    var c = this, n = o.n, d = c.dir, x0 = o.x0 == null ? (d > 0 ? Math.max(-10, c.x - c.u * 3.4) : Math.min(c.w + 10, c.x + c.u * 3.4)) : o.x0, y0 = o.y0 == null ? c.y : o.y0, reach = Math.abs(o.reach || (c.u * 5)), i;
    for (i = 0; i < n; i++) {
      var a = r(-1, 1) * (o.s || .22), v = reach / .5 * r(.55, 1.1), k = r(.6, 1.3);
      c.add({shape: 'flame', x: x0, y: y0 + r(-4, 4), vx: d * Math.cos(a) * v, vy: Math.sin(a) * v, k: 1.7, s: c.u * .1 * k, grow: c.u * .42 * k, life: r(.4, .62), wait: (o.t || 0) + i / n * (o.dur || .4), c0: o.pal[1], color: o.pal[0], add: !c.pale, a: .34});
    }
    var tg = [], life = (o.dur || .4) + .3, m = c.by(6, 9, 12), dark = deep(o.pal[0]);
    for (i = 0; i < m; i++) tg.push([(i / (m - 1) * 2 - 1) * (o.s || .22) * 1.1 + r(-.05, .05), r(.62, 1), r(0, 6), r(12, 20), r(0, .08)]);
    c.paint(function (g, s) {                       // тело струи: языки веером из одной точки
      var on = eo(s / .16), off = cl((life - s) / .3);
      g.translate(x0, y0); if (d < 0) g.scale(-1, 1);
      [[1, dark, .22], [.78, o.pal[0], .12], [.4, o.pal[1], .07]].forEach(function (z) {
        tg.forEach(function (q) {
          var L = reach * .82 * q[1] * z[0] * on * (.85 + .15 * Math.sin(s * q[3] + q[2])) * (.5 + .5 * off), w = L * .075 + 2, k = Math.sin(s * q[3] * .8 + q[2]) * w * .7, G = g.createLinearGradient(0, 0, L, 0);
          G.addColorStop(0, rgba(z[1], z[2] * off)); G.addColorStop(.6, rgba(z[1], z[2] * .7 * off)); G.addColorStop(1, rgba(z[1], 0));
          g.save(); g.rotate(q[0]); g.fillStyle = G; g.beginPath(); g.moveTo(0, -1.5); g.bezierCurveTo(L * .4, -w * .7, L * .75, -w * 1.2 + k, L, k); g.bezierCurveTo(L * .75, w * 1.2 + k, L * .4, w * .7, 0, 1.5); g.closePath(); g.fill(); g.restore();
        });
      });
    }, {wait: o.t || 0, life: life, add: !c.pale});
    c.sparks(x0, y0, Math.round(n * .2), {t: (o.t || 0) + .05, a: d > 0 ? 0 : Math.PI, s: o.s || .22, v: reach * 2, k: 1.6, g: 40, life: .7, col: o.pal, size: 2.4});
  };
  // отпечаток ладони: пальцы и ладонь проступают светом, потом темнеют
  K.palm = function (x, y, R, col, t, life, dark) {
    var c = this, d = c.dir, pts = [[0, .34, .34, .33, 0], [-.3, -.26, .085, .29, -.24], [-.105, -.42, .092, .36, -.07], [.105, -.42, .092, .36, .07], [.295, -.27, .08, .28, .24], [.46, .22, .09, .27, .95]];
    this.paint(function (g, s) {
      var k = s / life, a = s < .09 ? s / .09 : 1 - ei((s - .09) / (life - .09)), z = s < .12 ? 1.35 - .35 * eo(s / .12) : 1, heat = Math.max(0, 1 - s / .4);
      g.translate(x, y); g.rotate(.12 * d); g.scale(d * z * R, z * R);
      pts.forEach(function (p, i) {
        g.save(); g.translate(p[0], p[1]); g.rotate(p[4]);
        [[1.45, rgba(col[0], .35 * a)], [1, dark ? rgba(dark, .85 * a) : rgba(col[0], .8 * a)], [.62, rgba(col[1], (dark ? .25 : .7) * a * (.4 + .6 * heat))]].forEach(function (q) { g.fillStyle = q[1]; g.beginPath(); g.ellipse(0, 0, p[2] * (i ? 1 + (q[0] - 1) * 1.6 : q[0]), p[3] * (1 + (q[0] - 1) * .5), 0, 0, 7); g.fill(); });
        g.restore();
      });
    }, {wait: t || 0, life: life, add: !dark && !c.pale});
  };
  // лепной кулак, как его видит тот, в кого бьют: четыре пальца костяшками вверх, поперёк — большой. pal: тёмный край, тело, свет, блик.
  // Картинка одна на палитру; половина её стороны — 1,25 радиуса кулака
  var FIST = {};
  DMG.fistImg = function (pal) {
    var key = pal.join(), m = FIST[key], g, G; if (m) return m; m = FIST[key] = doc.createElement('canvas'); m.width = m.height = 320; g = m.getContext('2d'); if (!g) return m;
    g.translate(160, 160); g.scale(128, 128); g.lineJoin = 'round';
    function box(x, y, w, h, q) { g.beginPath(); if (g.roundRect) g.roundRect(x, y, w, h, q); else g.rect(x, y, w, h); }
    g.fillStyle = pal[0]; box(-.97, -.5, 1.9, 1.08, .42); g.fill();
    [[-.7, -.6, .84], [-.235, -.76, 1.04], [.23, -.72, 1], [.68, -.54, .8]].forEach(function (f, i) {
      var wd = i === 3 ? .4 : .45, x = f[0] - wd / 2;
      g.fillStyle = pal[0]; box(x - .035, f[1] - .035, wd + .07, f[2] + .07, .2); g.fill();
      G = g.createLinearGradient(0, f[1], 0, f[1] + f[2]); G.addColorStop(0, pal[2]); G.addColorStop(.34, pal[1]); G.addColorStop(.52, pal[2]); G.addColorStop(1, pal[0]); g.fillStyle = G; box(x, f[1], wd, f[2], .18); g.fill();
      G = g.createLinearGradient(x, 0, x + wd, 0); G.addColorStop(0, rgba(pal[0], .55)); G.addColorStop(.3, rgba(pal[0], 0)); G.addColorStop(.7, rgba(pal[0], 0)); G.addColorStop(1, rgba(pal[0], .7)); g.fillStyle = G; box(x, f[1], wd, f[2], .18); g.fill();
      G = g.createRadialGradient(f[0] - .03, f[1] + .14, 0, f[0] - .03, f[1] + .14, .22); G.addColorStop(0, pal[3]); G.addColorStop(.45, rgba(pal[3], .5)); G.addColorStop(1, rgba(pal[3], 0)); g.fillStyle = G; g.beginPath(); g.ellipse(f[0] - .02, f[1] + .14, .19, .15, 0, 0, 7); g.fill();
      g.strokeStyle = rgba(pal[0], .75); g.lineWidth = .035; g.beginPath(); g.moveTo(x + .06, f[1] + .4); g.quadraticCurveTo(f[0], f[1] + .46, x + wd - .06, f[1] + .4); g.stroke();
    });
    g.save(); g.translate(-.14, .33); g.rotate(.14);                // большой палец поверх остальных, с ногтем
    g.fillStyle = pal[0]; box(-.74, -.2, 1.36, .43, .21); g.fill(); G = g.createLinearGradient(0, -.17, 0, .2); G.addColorStop(0, pal[3]); G.addColorStop(.22, pal[2]); G.addColorStop(.6, pal[1]); G.addColorStop(1, pal[0]); g.fillStyle = G; box(-.7, -.165, 1.28, .36, .18); g.fill();
    g.strokeStyle = rgba(pal[0], .6); g.lineWidth = .03; g.beginPath(); g.moveTo(-.06, -.12); g.quadraticCurveTo(-.01, .02, -.06, .14); g.stroke(); g.fillStyle = rgba(pal[3], .75); box(.27, -.1, .24, .19, .09); g.fill(); g.restore();
    return m;
  };
  /* ---------- руки и питон: ими рисуют и удар, и добивание ---------- */
  var BRONZE = ['#2a130a', '#a8602e', '#eeb67a', '#fff2d8'];
  // кисть, сжавшая строку: четыре пальца поверх неё, большой прижимает их снизу со стороны другой руки. H — половина высоты перетяжки, side — левая −1, правая 1
  DMG.gripHand = function (g, x, y, R, H, side, al, twist) {
    var i, top = -H - R * .34, len = 2 * H + R * .5, G; g.save(); g.globalAlpha = al; g.translate(x, y); g.rotate(twist || 0); g.scale(side, 1);
    function cap(x0, y0, wd, l, q) { g.beginPath(); if (g.roundRect) g.roundRect(x0, y0, wd, l, q); else g.rect(x0, y0, wd, l); }
    G = g.createLinearGradient(0, top - R * .3, 0, top + R * .5); G.addColorStop(0, BRONZE[1]); G.addColorStop(1, BRONZE[0]); g.fillStyle = BRONZE[0]; cap(-R * .95, top - R * .34, R * 1.9, R * .9, R * .36); g.fill(); g.fillStyle = G; cap(-R * .9, top - R * .3, R * 1.8, R * .82, R * .33); g.fill();
    for (i = 0; i < 4; i++) {
      var wd = R * (i === 3 ? .4 : .46), x0 = R * (-.94 + i * .475), t = top + R * [.1, 0, .03, .14][i], l = len * [.95, 1.04, 1, .86][i], q = wd * .46;
      g.fillStyle = BRONZE[0]; cap(x0 - R * .035, t - R * .035, wd + R * .07, l + R * .07, q); g.fill();
      G = g.createLinearGradient(0, t, 0, t + l); G.addColorStop(0, BRONZE[2]); G.addColorStop(.3, BRONZE[1]); G.addColorStop(.46, BRONZE[2]); G.addColorStop(.72, BRONZE[1]); G.addColorStop(.86, BRONZE[2]); G.addColorStop(1, BRONZE[1]); g.fillStyle = G; cap(x0, t, wd, l, q); g.fill();
      G = g.createLinearGradient(x0, 0, x0 + wd, 0); G.addColorStop(0, rgba(BRONZE[0], .6)); G.addColorStop(.3, rgba(BRONZE[3], .16)); G.addColorStop(.65, rgba(BRONZE[0], 0)); G.addColorStop(1, rgba(BRONZE[0], .75)); g.fillStyle = G; cap(x0, t, wd, l, q); g.fill();
      G = g.createRadialGradient(x0 + wd * .45, t + q * .7, 0, x0 + wd * .45, t + q * .7, wd * .5); G.addColorStop(0, rgba(BRONZE[3], .8)); G.addColorStop(1, rgba(BRONZE[3], 0)); g.fillStyle = G; cap(x0, t, wd, l, q); g.fill();
      g.strokeStyle = rgba(BRONZE[0], .7); g.lineWidth = Math.max(1, R * .035); [.36, .7].forEach(function (z) { g.beginPath(); g.moveTo(x0 + wd * .14, t + l * z); g.quadraticCurveTo(x0 + wd * .5, t + l * z + R * .06, x0 + wd * .86, t + l * z); g.stroke(); });
      g.fillStyle = rgba(BRONZE[3], .55); cap(x0 + wd * .24, t + l - q * 1.05, wd * .52, q * .72, q * .34); g.fill();
    }
    g.translate(-R * .98, H - R * .02); g.rotate(.2 - .1 * cl(H / R - .6)); g.fillStyle = BRONZE[0]; cap(-R * .1, -R * .24, R * 1.22, R * .48, R * .24); g.fill();
    G = g.createLinearGradient(0, -R * .2, 0, R * .2); G.addColorStop(0, BRONZE[3]); G.addColorStop(.2, BRONZE[2]); G.addColorStop(.62, BRONZE[1]); G.addColorStop(1, BRONZE[0]); g.fillStyle = G; cap(-R * .06, -R * .2, R * 1.14, R * .4, R * .2); g.fill();
    g.strokeStyle = rgba(BRONZE[0], .6); g.beginPath(); g.moveTo(R * .5, -R * .15); g.quadraticCurveTo(R * .55, 0, R * .5, R * .15); g.stroke(); g.fillStyle = rgba(BRONZE[3], .6); cap(R * .78, -R * .1, R * .24, R * .2, R * .09); g.fill(); g.restore();
  };
  // предплечье уходит вверх и в сторону, в темноту
  DMG.forearm = function (g, x, y, R, side, al, long) {
    var L = R * (long || 4.4), G; g.save(); g.globalAlpha = al; g.translate(x, y); g.rotate(side * .62); g.fillStyle = G = g.createLinearGradient(0, 0, 0, -L); G.addColorStop(0, BRONZE[0]); G.addColorStop(.35, rgba('#5a2c14', .95)); G.addColorStop(1, rgba('#5a2c14', 0));
    g.beginPath(); g.moveTo(-R * .74, 0); g.bezierCurveTo(-R * .66, -L * .2, -R * 1.02, -L * .42, -R * 1.05, -L); g.lineTo(R * 1.05, -L); g.bezierCurveTo(R * 1.02, -L * .42, R * .66, -L * .2, R * .74, 0); g.closePath(); g.fill();
    [-.62, -.44, -.2].forEach(function (k, i) { G = g.createLinearGradient(0, 0, 0, -L); G.addColorStop(0, rgba(BRONZE[2], 0)); G.addColorStop(.22, rgba(BRONZE[2], [.5, .32, .16][i])); G.addColorStop(.85, rgba(BRONZE[2], 0)); g.fillStyle = G; g.beginPath(); g.moveTo(R * k, 0); g.bezierCurveTo(R * (k - .02), -L * .2, R * (k - .34), -L * .42, R * (k - .3), -L); g.lineTo(R * (k + .05), -L); g.bezierCurveTo(R * (k - .02), -L * .42, R * (k + .24), -L * .2, R * (k + .14), 0); g.fill(); }); g.restore();
  };
  var PYTHON = ['#130d06', '#4c4020', '#94803c', '#efe0a0', '#26170a'];
  DMG.serpent = function (g, pts, wd, al, back) {                       // лепное тело вдоль точек; wd(j) — толщина
    var n = pts.length - 1, j; if (n < 1) return;
    function edge(k, sh) { var A = [], B = []; for (j = 0; j <= n; j++) { var a = pts[Math.max(0, j - 1)], b = pts[Math.min(n, j + 1)], l = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1, q = wd(j) / 2, nx = -(b[1] - a[1]) / l, ny = (b[0] - a[0]) / l, s = sh * q * (nx * -.5 + ny * -.85); A.push([pts[j][0] + nx * (q * k + s), pts[j][1] + ny * (q * k + s)]); B.unshift([pts[j][0] - nx * (q * k - s), pts[j][1] - ny * (q * k - s)]); } return A.concat(B); }
    function fill(p, st) { g.fillStyle = st; g.beginPath(); p.forEach(function (e, j) { g[j ? 'lineTo' : 'moveTo'](e[0], e[1]); }); g.closePath(); g.fill(); }
    g.globalAlpha = al; fill(edge(1.12, 0), PYTHON[0]); fill(edge(1, 0), back ? PYTHON[4] : PYTHON[1]); if (back) return; fill(edge(.72, .16), mix(PYTHON[1], PYTHON[2], .5)); fill(edge(.44, .3), PYTHON[2]);
    for (j = 1; j < n; j++) {                                 // чешуя: поперечные дужки, на каждой пятой — тёмный ромб в светлой кайме
      var a = pts[j - 1], b = pts[j + 1], an = Math.atan2(b[1] - a[1], b[0] - a[0]), q = wd(j) / 2; g.save(); g.translate(pts[j][0], pts[j][1]); g.rotate(an); g.strokeStyle = 'rgba(19,13,6,.34)'; g.lineWidth = Math.max(.7, q * .05); g.beginPath(); g.moveTo(-q * .12, -q); g.quadraticCurveTo(q * .22, 0, -q * .12, q); g.stroke();
      if (pts[j][2] % 5 === 0) { [[1, PYTHON[3], .8], [.74, PYTHON[4], .95], [.3, '#b8862e', .9]].forEach(function (z) { g.fillStyle = rgba(z[1], z[2]); g.beginPath(); g.moveTo(-q * .5 * z[0], 0); g.quadraticCurveTo(-q * .1, -q * .14, 0, -q * .68 * z[0]); g.quadraticCurveTo(q * .1, -q * .14, q * .5 * z[0], 0); g.quadraticCurveTo(q * .1, q * .14, 0, q * .68 * z[0]); g.quadraticCurveTo(-q * .1, q * .14, -q * .5 * z[0], 0); g.fill(); }); } g.restore();
    }
    g.globalAlpha = al * .75; fill(edge(.09, .62), PYTHON[3]); g.globalAlpha = 1;
  };
  DMG.serpentHead = function (g, x, y, a, B, al, s) {
    var G; g.save(); g.translate(x, y); g.rotate(a); if (Math.cos(a) < 0) g.scale(1, -1); g.scale(B, B); g.globalAlpha = al; function sh(k) { g.beginPath(); g.moveTo(-.55, -.44 * k); g.bezierCurveTo(-.2, -.5 * k, -.1, -.72 * k, .22, -.62 * k); g.bezierCurveTo(.6, -.5 * k, .82, -.34 * k, .9 + .06 * (k - 1), 0); g.bezierCurveTo(.82, .34 * k, .6, .5 * k, .22, .62 * k); g.bezierCurveTo(-.1, .72 * k, -.2, .5 * k, -.55, .44 * k); g.closePath(); }
    if (Math.sin(s * 17) > -.2) { g.strokeStyle = '#d8263a'; g.lineWidth = .06; g.lineCap = 'round'; g.beginPath(); g.moveTo(.85, 0); g.lineTo(1.18, .02 * Math.sin(s * 50)); g.lineTo(1.4, -.12); g.moveTo(1.18, .02 * Math.sin(s * 50)); g.lineTo(1.4, .13); g.stroke(); }
    g.fillStyle = PYTHON[0]; sh(1.1); g.fill(); G = g.createLinearGradient(0, -.6, 0, .6); G.addColorStop(0, PYTHON[3]); G.addColorStop(.28, PYTHON[2]); G.addColorStop(.7, PYTHON[1]); G.addColorStop(1, PYTHON[4]); g.fillStyle = G; sh(1); g.fill();
    g.fillStyle = rgba(PYTHON[4], .85); g.beginPath(); g.moveTo(-.55, 0); g.bezierCurveTo(-.2, -.34, .2, -.3, .62, 0); g.bezierCurveTo(.2, .3, -.2, .34, -.55, 0); g.fill();
    [-1, 1].forEach(function (d) { g.fillStyle = PYTHON[0]; g.beginPath(); g.ellipse(.28, d * .4, .17, .13, d * -.3, 0, 7); g.fill(); g.fillStyle = '#ffc83a'; g.beginPath(); g.ellipse(.28, d * .4, .12, .09, d * -.3, 0, 7); g.fill(); g.fillStyle = '#120800'; g.beginPath(); g.ellipse(.29, d * .4, .03, .085, 0, 0, 7); g.fill(); g.beginPath(); g.arc(.74, d * .13, .035, 0, 7); g.fill(); }); g.restore();
  };
  // питон в работе: хвост, витки вокруг строки или карточки и голова. o: x0, step, n витков, B толщина, Y середина, u размер хвоста и шеи, amp размах витка, half половина высоты добычи (за ней тело не видно), dive — голова ныряет внутрь карточки
  DMG.python = function (g, s, o) {
    var M1 = 40, tail = 20, neck = 20, total = o.n * M1, all = tail + total + neck, u = o.u, B = o.B, Y = o.Y, amp = o.amp, P = [], shown = Math.floor(all * (1 - Math.pow(1 - cl(s / .34), 1.7))), j, k, e, pulse = Math.sin(s * 9) * .04, S = DMG.serpent;
    if (shown < 2 || !(o.al > 0)) return;
    for (j = 0; j <= all; j++) {
      if (j < tail) { k = 1 - j / tail; P.push([o.x0 - k * k * u * 1.5 - k * u * .7, Y - amp + Math.sin(k * 2.6 + s * 2) * u * .4, j, 1]); }
      else if (j <= tail + total) { k = (j - tail) / M1 * TAU; P.push([o.x0 + o.step * k / TAU, Y - amp * Math.cos(k), j, Math.sin(k + .001) > 0 ? 1 : 0]); }
      else { k = (j - tail - total) / neck; P.push(o.dive ? [o.x0 + o.step * o.n + u * (.5 * k + 1.1 * k * k) * o.dive, Y - amp + u * 1.25 * Math.sin(k * 1.7) + Math.sin(s * 3) * u * .05 * k, j, 1] : [o.x0 + o.step * o.n + u * (1.25 * Math.sin(k * 1.9)), Y - amp - u * (.95 * k * k) + Math.sin(s * 3) * u * .05 * k, j, 1]); }
    }
    function wd(v) { return B * Math.min(1, .12 + v / tail * .9) * (v > tail + total ? 1 - .22 * (v - tail - total) / neck : 1) * (1 + pulse * Math.sin(v * .3 - s * 16)); }
    function run(front) { var a = 0, b; while (a <= shown) { if (P[a][3] !== front) { a++; continue; } b = a; while (b < shown && P[b + 1][3] === front) b++; (function (q0, q1) { S(g, P.slice(q0, q1 + 1), function (v) { return wd(v + q0); }, o.al, !front); })(Math.max(0, a - 1), Math.min(shown, b + 1)); a = b + 1; } }
    g.save(); g.beginPath(); g.rect(-9999, -9999, 19999, 9999 + Y - o.half + 1); g.rect(-9999, Y + o.half - 1, 19999, 9999); g.clip(); run(0); g.restore(); run(1);
    e = P[shown]; k = P[Math.max(0, shown - 3)]; if (e[3]) DMG.serpentHead(g, e[0], e[1], Math.atan2(e[1] - k[1], e[0] - k[0]) + (shown === all ? (o.dive ? .1 : .5) + .1 * Math.sin(s * 4) : 0), B * .92, o.al, s);
  };
  // знак на полу: круг со звездой прочерчивается
  K.rune = function (x, y, rx, ry, col, t, life) {
    var c = this, p = [0, 2, 4, 1, 3, 0].map(function (k) { var a = -Math.PI / 2 + TAU / 5 * k; return [x + rx * .96 * Math.cos(a), y + ry * .96 * Math.sin(a)]; });
    this.paint(function (g, s) {
      var h = cl(s / .22), a = s > life - .35 ? (life - s) / .35 : 1, i;
      [[c.u * .06, .3], [Math.max(1.3, c.u * .018), 1]].forEach(function (q) {
        g.strokeStyle = rgba(q[1] === 1 && !c.pale ? col[1] : col[0], q[1] * a); g.lineWidth = q[0]; g.beginPath(); g.ellipse(x, y, rx, ry, 0, -1.57, -1.57 + TAU * h); g.stroke();
        g.beginPath(); for (i = 0; i <= 5 * h; i++) g[i ? 'lineTo' : 'moveTo'](p[i][0], p[i][1]); g.stroke();
      });
    }, {wait: t || 0, life: life, add: !c.pale});
  };
  // падает сверху: градина, метеорит, камень; hit(x, y, t) — что в миг падения
  K.fall = function (n, o, hit) {
    var c = this, i;
    for (i = 0; i < n; i++) (function (i) {
      var x = o.xs ? o.xs[i % o.xs.length] * c.w : r(.05, .95) * c.w, y = o.ys ? o.ys[i % o.ys.length] * c.h : r(.45, .98) * c.h, lean = (o.lean || 0) * c.u * -c.dir, t = (o.t || 0) + (o.step ? i * o.step : r(0, o.span || .5)), fly = o.fly || .2, y0 = Math.min(-c.u * .6, y - c.u * 1.6), R = o.r * r(.75, 1.2), x0 = x + lean;
      c.paint(function (g, s) {
        var u = ei(s / fly) * .6 + .4 * cl(s / fly), v = Math.max(0, u - .32), px = x0 + (x - x0) * u, py = y0 + (y - y0) * u;
        ribbon(g, [[x0 + (x - x0) * v, y0 + (y - y0) * v], [px, py]].reduce(function (a, b) { return a.length ? [a[0], [(a[0][0] + b[0]) / 2, (a[0][1] + b[1]) / 2], b] : [b]; }, []), R * (o.tail || 1.6), o.col[0], o.fire ? .5 : .8);
        if (o.fire) ribbon(g, [[x0 + (x - x0) * (v * .5 + u * .5), y0 + (y - y0) * (v * .5 + u * .5)], [(x0 + (x - x0) * (v * .25 + u * .75)), y0 + (y - y0) * (v * .25 + u * .75)], [px, py]], R * 1.5, o.col[1], .8);
        if (o.fire) { var q = g.createRadialGradient(px, py, 0, px, py, R * 1.7); q.addColorStop(0, '#fff'); q.addColorStop(.4, rgba(o.col[1], 1)); q.addColorStop(.65, rgba(o.col[0], .8)); q.addColorStop(1, rgba(o.col[0], 0)); g.fillStyle = q; g.beginPath(); g.arc(px, py, R * 1.7, 0, 7); g.fill(); }
        else { g.fillStyle = o.col[0]; g.beginPath(); g.arc(px, py, R, 0, 7); g.fill(); g.fillStyle = o.col[1]; g.beginPath(); g.arc(px - R * .3, py - R * .3, R * .5, 0, 7); g.fill(); }
      }, {wait: t, life: fly, add: !!o.fire && !c.pale});
      if (hit) hit(x, y, t + fly, i);
    })(i);
  };
  // огоньки летят по кругу вокруг карточки
  K.orbit = function (n, o) {
    var c = this, i;
    for (i = 0; i < n; i++) (function (i) {
      function at(s) { var a = (i / n + s * (o.v || .9) * c.dir) * TAU; return [c.w / 2 + Math.cos(a) * c.w * .5, c.h / 2 + Math.sin(a) * c.h * .62]; }
      c.paint(function (g, s) {
        var a = Math.min(1, s / .12, (o.life - s) / .25), p = at(s), R = o.r, q = [], j;
        for (j = 0; j <= 10; j++) q.push(at(s - .16 * (1 - j / 10)));
        ribbon(g, q, R * 1.7, o.col[0], .7 * a); j = g.createRadialGradient(p[0], p[1], 0, p[0], p[1], R * 1.8); j.addColorStop(0, 'rgba(255,255,255,' + a.toFixed(3) + ')'); j.addColorStop(.35, rgba(o.col[1], a)); j.addColorStop(1, rgba(o.col[0], 0)); g.fillStyle = j; g.beginPath(); g.arc(p[0], p[1], R * 1.8, 0, 7); g.fill();
      }, {wait: o.t || 0, life: o.life, add: !c.pale});
    })(i);
  };
  // надпись-значок: нота, череп, восклицательный знак
  K.glyph = function (ch, x, y, size, col, t, life, o) {
    o = o || {}; var c = this, rot = r(-.35, .35);
    this.paint(function (g, s) {
      var k = s / life, a = k < .15 ? k / .15 : 1 - ei((k - .15) / .85), z = o.zoom ? .6 + .7 * eo(k * 1.6) : (k < .2 ? 1.5 - 2.5 * k : 1);
      g.translate(x, y - (o.up || 0) * c.u * eo(k)); g.rotate(rot * (o.zoom ? 0 : 1) + (o.zoom ? 0 : Math.sin(s * 11) * .12)); g.scale(z, z); g.font = 'bold ' + size.toFixed(0) + 'px "Segoe UI Symbol", serif'; g.textAlign = 'center'; g.textBaseline = 'middle';
      g.shadowColor = col[0]; g.shadowBlur = 14; g.fillStyle = c.pale ? rgba(col[0], a) : rgba(col[1], a);
      if (H.ICON[ch]) { var v = /viewBox="([^"]+)"/.exec(H.ICON[ch])[1].split(' '), q = size / v[3]; g.scale(q, q); g.translate(-v[2] / 2, -v[3] / 2); H.ICON[ch].replace(/\sd="([^"]+)"/g, function (m, d) { g.fill(new Path2D(d), 'evenodd'); }); } else g.fillText(ch, 0, 0);
    }, {wait: t || 0, life: life});
  };
  // волна проходит по всей карточке слева направо (или наоборот)
  K.front = function (col, t, dur) {
    var c = this, d = c.dir;
    this.paint(function (g, s) {
      var k = cl(s / dur), W = c.w * .5 + c.u, x = d > 0 ? -W + (c.w + W * 1.4) * k : c.w + W - (c.w + W * 1.4) * k, a = 1 - Math.max(0, k - .7) / .3, q;
      c.clipCard(g); g.transform(1, 0, -.35 * d, 1, .35 * d * c.h / 2, 0);
      q = g.createLinearGradient(x, 0, x + d * W, 0); q.addColorStop(0, rgba(col[0], 0)); q.addColorStop(.7, rgba(col[0], .6 * a)); q.addColorStop(.93, rgba(col[1], .95 * a)); q.addColorStop(1, rgba(col[1], 0)); g.fillStyle = q; g.fillRect(Math.min(x, x + d * W), -c.h, W, c.h * 3);
    }, {wait: t || 0, life: dur, add: !c.pale});
  };

  // жила: извилистая линия ползёт от края к точке, с отростками
  K.vein = function (x0, y0, x1, y1, o) {
    var c = this, n = 14, all = [], life = o.life, i, j, px, py, main = [], amp = c.u * .09;
    for (i = 0; i <= n; i++) { px = x0 + (x1 - x0) * i / n * .86; py = y0 + (y1 - y0) * i / n * .86; main.push([px + Math.sin(i * .9 + x0) * amp + r(-2, 2), py + Math.cos(i * 1.1 + y0) * amp * .7 + r(-2, 2)]); }
    all.push([main, 0, 1]);
    for (j = 3; j < n - 1; j += 3) { var b = [main[j]], a = Math.atan2(y1 - y0, x1 - x0) + (j % 2 ? 1 : -1) * r(.5, 1.1), q = main[j]; for (i = 0; i < 4; i++) { a += r(-.4, .4); q = [q[0] + Math.cos(a) * c.u * .09, q[1] + Math.sin(a) * c.u * .07]; b.push(q); } all.push([b, j / n, .55]); }
    c.paint(function (g, s) {
      var h = cl(s / .34), al = s > life * .6 ? 1 - (s - life * .6) / (life * .4) : 1;
      g.lineCap = 'round'; g.lineJoin = 'round';
      all.forEach(function (z) { var k = cl((h - z[1]) / (1 - z[1] * .5)), m = z[0].length - 1, e = Math.floor(m * k); if (e < 1) return; (o.glow ? [[3.4, .25], [1, .95]] : [[1, .9]]).forEach(function (w) { g.strokeStyle = rgba(o.col, w[1] * al); g.lineWidth = o.w * z[2] * w[0]; g.beginPath(); for (var d = 0; d <= e; d++) g[d ? 'lineTo' : 'moveTo'](z[0][d][0], z[0][d][1]); g.stroke(); }); });
    }, {wait: o.t || 0, life: life, add: !!o.glow && !c.pale});
  };

  /* ---------- снаряды: рисунки те же, что раньше (стрела, болт, копьё, склянка), полёт — настоящий, со следом ---------- */
  var SPR = DMG.sprites = {}, cache = {};
  function str(s, k, d) { var m = new RegExp('(?:^|\\s)' + k + '="([^"]*)"').exec(s); return m ? m[1] : d; }
  function num(s, k, d) { var v = str(s, k, null); return v === null ? d : parseFloat(v); }
  function parse(name) {                          // маленький разбор SVG-рисунка в список фигур для canvas
    if (cache[name]) return cache[name];
    var s = SPR[name], b = s[0].split(' '), out = {w: +b[2], h: +b[3], it: []}, re = /<(path|polygon|rect|circle|ellipse)\s([^>]*?)\/?>/g, m;
    while ((m = re.exec(s[1]))) {
      var a = m[2], p = new Path2D(), x;
      if (m[1] === 'path') p = new Path2D(str(a, 'd', ''));
      else if (m[1] === 'polygon') p = new Path2D('M' + str(a, 'points', '').trim().split(/\s+/).join(' L') + ' Z');
      else if (m[1] === 'rect') { x = [num(a, 'x', 0), num(a, 'y', 0), num(a, 'width', 0), num(a, 'height', 0)]; if (p.roundRect) p.roundRect(x[0], x[1], x[2], x[3], num(a, 'rx', 0)); else p.rect(x[0], x[1], x[2], x[3]); }
      else p.ellipse(num(a, 'cx', 0), num(a, 'cy', 0), num(a, m[1] === 'circle' ? 'r' : 'rx', 1), num(a, m[1] === 'circle' ? 'r' : 'ry', 1), 0, 0, 7);
      out.it.push({p: p, fill: str(a, 'fill', m[1] === 'path' && /stroke=/.test(a) ? 'none' : ''), stroke: str(a, 'stroke', ''), sw: num(a, 'stroke-width', 1), o: num(a, 'opacity', 1)});
    }
    return (cache[name] = out);
  }
  function drawSprite(g, name, len, mid, liq, al) {        // остриё (правый край) — в начале координат, у кувыркающихся — середина
    var s = parse(name), k = len / s.w;
    g.scale(k, k); g.translate(mid ? -s.w / 2 : -s.w, -s.h / 2);
    s.it.forEach(function (f) {
      g.globalAlpha = al * f.o;
      if (f.fill && f.fill !== 'none') { g.fillStyle = f.fill.indexOf('var(') === 0 ? liq || '#fff' : f.fill; g.fill(f.p); }
      if (f.stroke && f.stroke !== 'none') { g.strokeStyle = f.stroke.indexOf('var(') === 0 ? liq || '#fff' : f.stroke; g.lineWidth = f.sw; g.stroke(f.p); }
    });
  }
  // полёт: o — spr, len, fly (с), arc (доля u), spin (обороты), stick, wob, t, x, y, trail [цвет, свет], tw — толщина следа, graze — задел и улетел
  // возвращает {t, x, y} — когда и куда попал
  K.shoot = function (o) {
    var c = this, L = o.dir || c.dir, fly = o.fly || .24, x = o.x == null ? c.x : o.x, y = o.y == null ? c.y : o.y, len = o.len || c.u * .8, t = o.t || 0, gx = L > 0 ? 1 : -1;
    var x0 = L > 0 ? -len * .3 - 20 : c.w + len * .3 + 20, far = Math.abs(x - x0), lim = c.u * 6; if (far > lim) x0 = x - gx * lim;          // на широкой строке снаряд виден с середины пути, а не летит полэкрана
    var y0 = y - (o.arc || 0) * c.u * .35 + r(-.12, .12) * c.u, mx = (x0 + x) / 2, my = Math.min(y0, y) - (o.arc || 0) * c.u, ex = L > 0 ? c.w + len : -len, a0 = r(0, 6), stay = o.stick && !o.graze ? .95 : 0, tr = o.trail || C.steel, w = o.tw || c.u * .035;
    function at(u) { if (u <= 1 || !o.graze) { var q = along([x0, y0, mx, my, x, y], Math.min(1, u)); return q; } return [x + (ex - x) * (u - 1), y + c.u * .1 * (u - 1)]; }
    var end = o.graze ? fly * 1.7 : fly + stay;
    c.paint(function (g, s) {
      var u = s / fly, p = at(u), q = at(Math.max(0, u - .04)), a = Math.atan2(p[1] - q[1], p[0] - q[0]), fade = stay && s > fly + stay - .25 ? (fly + stay - s) / .25 : 1;
      if (u < 1 || o.graze) {
        ribbon(g, path(at, u - .4, u, 10), w * 2.6, tr[0], .3); ribbon(g, path(at, u - .3, u, 10), w, tr[1], .65);
      } else {
        if (!stay) return;
        q = at(.92); p = [x, y]; a = Math.atan2(y - q[1], x - q[0]) + (o.wob || 0) * Math.exp(-(s - fly) * 7) * Math.sin((s - fly) * 62) * .16;
      }
      g.translate(p[0] + (stay && u >= 1 ? gx * len * .1 : 0), p[1]); g.rotate(o.spin ? (u < 1 || o.graze ? a0 + o.spin * TAU * (u - 1) * gx : a) : a);
      g.shadowColor = 'rgba(0,0,0,.5)'; g.shadowBlur = 4;
      if (!o.spin && gx < 0) g.scale(1, -1);
      drawSprite(g, o.spr, len, o.spin && (u < 1 || o.graze), o.liq, fade);
    }, {wait: t, life: end});
    return {t: t + fly, x: x, y: y, a: gx > 0 ? 0 : Math.PI};
  };
  // светящийся заряд: ядро и тающий хвост по дуге
  K.orb = function (o) {
    var c = this, L = o.dir || c.dir, fly = o.fly || .26, x = o.x == null ? c.x : o.x, y = o.y == null ? c.y : o.y, R = o.r || c.u * .12, col = o.col, gx = L > 0 ? 1 : -1, x0 = L > 0 ? -30 : c.w + 30, t = o.t || 0, i;
    if (Math.abs(x - x0) > c.u * 6) x0 = x - gx * c.u * 6;
    var y0 = y + (o.from == null ? r(-.3, .3) : o.from) * c.u, p = [x0, y0, (x0 + x) / 2, (y0 + y) / 2 - (o.arc || 0) * c.u, x, y];
    c.paint(function (g, s) {
      var u = Math.pow(cl(s / fly), 1.25), a, q;
      function pos(z) { return along(p, z); }
      ribbon(g, path(pos, u - .5, u, 12), R * 2, col[0], .5); ribbon(g, path(pos, u - .34, u, 12), R, col[1], .85);
      a = along(p, u); q = g.createRadialGradient(a[0], a[1], 0, a[0], a[1], R * 2); q.addColorStop(0, '#fff'); q.addColorStop(.28, rgba(col[1], 1)); q.addColorStop(.5, rgba(col[0], .7)); q.addColorStop(1, rgba(col[0], 0));
      g.fillStyle = q; g.beginPath(); g.arc(a[0], a[1], R * 2, 0, 7); g.fill();
    }, {wait: t, life: fly + .01, add: !c.pale});
    for (i = 0; i < 10; i++) { var u = r(.1, .95), z = along(p, u); c.add({x: z[0], y: z[1], vx: r(-26, 26), vy: r(-26, 26), k: 2, g: o.fall || 0, s: r(1.6, 3.2), life: r(.3, .6), wait: t + fly * Math.pow(u, .8), color: pick(col), glow: true, add: !c.pale}); }
    return {t: t + fly, x: x, y: y};
  };
  DMG.drawSprite = drawSprite;
})();
