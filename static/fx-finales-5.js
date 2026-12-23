/* Финалы добивания: виды урона (23.12.2026). Набор приёмов — FX.FINKIT (static/fx-finales-4.js), оружие там же, заклинания и окружение — fx-finales-6.js.
     ash      — огонь: занимается от одной точки, строка горит кромкой, горящие клочья уносит вверх; лазер режет плавящимся швом;
                «Удар пламени» — столб золотого огня; лава — строка тонет в жару
     shatter  — холод: из строки растут гранёные кристаллы, она леденеет и взрывается
     charred  — молния: два разряда с неба, по строке ветвится узор, она рассыпается углём
     storm    — «Буря возмездия»: туча над строкой, молнии, ливень и град
     blast    — гром: строка дрожит, как струна, и второй раскат её рвёт
     melt     — кислота: стекает завесой, проедает дыры, строка оплывает
     wilt     — яд: пузыри и споры, строка обвисает, как лист; облачный — катится ядовитый туман
     wither   — некротика: жизнь уходит тёмными жилами, душу строки вытягивает вверх, остаётся прах; «Палец смерти» — дымный череп
     radiate  — свет: столп, знак и лучи из трещин, строка становится светом и перьями; лунный — серебром; кара — удар сверху; стражи — кружат
     implode  — сила: две стены силового поля сходятся и сминают строку гармошкой, пока она не схлопнется
     crt      — психика: мерцающие зигзаги, цветные двойники, строка сжимается в точку
     hush     — «Слово силы: смерть» и скрытая атака: цвет уходит, кольцо затмения, тихий прах */
(function () {
  'use strict';
  var FX = window.FX;
  if (!FX || !FX.FINKIT || !FX.DMG || !FX.DMG.k) return;
  var K = FX.FINKIT, N = FX.FINALS_NEXT, DMG = FX.DMG, C = DMG.C, M = DMG.math, r = M.r, pick = M.pick, cl = M.cl, eo = M.eo, ei = M.ei, rgba = M.rgba, TAU = Math.PI * 2;
  var kit = K.kit, parts = K.parts, glaze = K.glaze, glass = K.glass, rims = K.rims, fly = K.fly, fall = K.fall, T3 = K.T3, trail = K.trail, line = K.line, seam = K.seam, sheet = K.sheet, facets = K.facets, cells = K.cells, seeds = K.seeds, veins = K.veins,
    many = K.many, dust = K.dust, smoke = K.smoke, tremble = K.tremble, hideAt = K.hideAt, showAt = K.showAt, glow = K.glow, shine = K.shine, columns = K.columns, own = K.own, mix = K.mix, curtain = K.curtain, tween = K.tween, sgn = K.sgn, jolt = K.jolt, lengthwise = K.lengthwise;
  function px(v) { return v.toFixed(1) + 'px'; }

  /* ---------- огонь ---------- */
  function flames(o) { var f = o.fire || '#ff8a1e'; return [mix(f, '#b01400', .45), f, mix(f, '#fff2b0', .72)]; }
  N.ash = function (c, o) {
    kit(c);
    if (o.snd === 'laser') return laser(c, o);
    var w = c.w, h = c.h, u = c.u, d = c.dir, pal = flames(o), X = o.diag ? (d > 0 ? 0 : w) : c.x, IGN = .3, BURN = o.diag ? 1.1 : 1.45, far = Math.max(X, w - X) || 1, base = c.piece(), char = o.char || '#1a0e08', n = many(c, .7, 5, 12), i, lava = !!o.lava;
    var P = cells(c, seeds(c, w * .5, many(c, 1.7, 11, 26), 1));
    function at0(x) { return IGN + Math.abs(x - X) / far * BURN; }
    c.sound(lava ? 'fin-lava' : o.glow && o.fire === '#ffe48a' ? 'fin-pillar' : 'fin-ash'); c.hitX = Math.max(u * .4, Math.min(w - u * .4, X));
    if (o.glow) { K.slam(c, X, u * 1.5, 0, .1, [pal[1], '#ffffff']); c.pillar(X, u * 1.2, [pal[1], '#ffffff'], {t: .04, life: 1.1, over: 5}); c.shock(X, h, u * 5, {t: .1, life: .6, ry: .2, col: [pal[1], '#ffffff'], w: u * .2}); }
    if (o.diag) c.jet({n: c.by(22, 34, 46), pal: [pal[1], pal[2]], x0: d > 0 ? -u * .6 : w + u * .6, y0: h * .5, reach: w * .95, s: .2, dur: .8});
    c.star(X, h * .6, u * 1.5, [pal[1], '#fff6d8'], .02, .26); c.bloom(X, h * .6, u * 2.6, pal[1], .02, .7); c.fire(8, {x0: X - u * 1.1, x1: X + u * 1.1, y: h + 2, h: u * 2.5, t: .02, life: 1, pal: pal, round: true}); c.sparks(X, h * .6, 24, {t: .02, v: u * 13, a: -Math.PI / 2, s: 1.1, g: -u * 2, col: [pal[1], pal[2]], life: .9});
    c.later(.02, function () { c.shakeList(3, .24, 0); });
    // кромка огня ползёт в обе стороны
    for (i = 0; i < n; i++) { var x = w * (i + .5) / n, W = w / n; c.fire(5, {x0: x - W * .8, x1: x + W * .8, y: h + 2, h: u * r(1.5, 2.2), t: Math.max(.05, at0(x) - .26), life: r(.95, 1.25), pal: pal, sp: 1.4}); }
    c.paint(function (g, s) {
      var R = far * cl((s - IGN + .1) / BURN), a = Math.min(1, s / .3) * (s > IGN + BURN ? 1 - (s - IGN - BURN) / .4 : 1); [-1, 1].forEach(function (k) { var ex = X + k * R; if (ex < -u || ex > w + u) return; glow(g, ex, h * .55, u * 1.5, pal[1], .8 * a); glow(g, ex, h * .6, u * .6, pal[2], .9 * a); });
      for (var j = 0; j < 7; j++) { var gx = w * (j + .5) / 7, k2 = cl((s - at0(gx)) / .3); glow(g, gx, h * 1.05, u * 1.3, pal[0], .5 * k2 * a * (.8 + .2 * Math.sin(s * 15 + j)), .6); }
    }, {life: IGN + BURN + .4, add: !c.pale});
    hideAt(c, base, .06);
    parts(c, P, .06, function (q, m, i, at, p) {
      var t = Math.max(.12, at0(m[0]) + r(-.05, .09)), dur = t + r(1.5, 2.1), z = t / dur, sw = r(-1, 1), a = r(20, 60) * sgn();
      glaze(c, q, t - .22, 'linear-gradient(0deg,' + rgba(char, .95) + ',' + rgba(mix(char, pal[0], .4), .9) + ')', .26); rims(c, q, p, pal[1], u * .13, t - .34, 1.9);
      if (lava) c.anim(q, [{transform: T3(0, 0, 0, 0), opacity: 1, offset: 0}, {transform: T3(0, 0, 0, 0), opacity: 1, offset: z, easing: 'cubic-bezier(.4,0,.7,.6)'}, {transform: T3(sw * u * .1, u * .5, sw * 9, 0), opacity: 1, offset: z + (1 - z) * .5}, {transform: T3(sw * u * .2, u * 1.2, sw * 18, 30, .8), opacity: 0, offset: 1}], {delay: at, dur: dur, ease: 'linear'});
      else c.anim(q, [{transform: T3(0, 0, 0, 0), opacity: 1, offset: 0}, {transform: T3(0, 0, 0, 0), opacity: 1, offset: z, easing: 'cubic-bezier(.3,0,.5,1)'}, {transform: T3(sw * u * .25, -u * .35, a * .3, 46, .95), opacity: 1, offset: z + (1 - z) * .2, easing: 'ease-in-out'}, {transform: T3(-sw * u * .5, -u * r(1.1, 1.8), a, 130, .7), opacity: .95, offset: z + (1 - z) * .6, easing: 'ease-in'}, {transform: T3(sw * u * .7, -u * r(2.4, 3.6), a * 2.4, 260, .22), opacity: 0, offset: 1}], {delay: at, dur: dur, ease: 'linear'});
    });
    for (i = 0; i < 26; i++) { var fx = r(.03, .97) * w; c.add({shape: 'flake', x: fx, y: h * r(0, .8), vx: r(-20, 20), vy: -u * r(1, 2.4), g: -u * .5, wob: u * .4, k: .6, spinV: r(-8, 8), s: u * r(.05, .09), life: r(1.2, 2), wait: at0(fx) + r(0, .4), color: Math.random() < .4 ? pal[1] : 'rgba(46,36,30,.9)'}); }
    if (lava) { c.bubbles(18, {t: .3, col: [pal[1], pal[2]], size: u * .16, y: h * 1.1, sy: u * .2, x: w * .5, sx: w * .5, life: 1.2, jit: 1.6}); facets(c, w * .5, h, 24, {t: .4, jit: 1.2, sx: w * .45, cols: [pal[2], pal[1], pal[0]], size: u * .1, v: u * 7, a: -Math.PI / 2, s: .5, add: true}); }
    c.later(IGN + BURN, function () { dust(c, 40, c.pale ? [pal[0], pal[1]] : [pal[1], pal[2], '#ff6a1a'], {g: -u * 1.2}); smoke(c, 9, {sx: w * .42, y: h * .5, rgb: '70,56,50', al: .4, vy: -u * .8, life: 2}); });
  };
  own(N.ash, .02);
  // лазер: тонкий луч сверху ведёт по строке, за ним остаётся жидкий шов; он капает, вспыхивает, и верх съезжает по расплаву
  function laser(c, o) {
    var w = c.w, h = c.h, u = c.u, d = c.dir, T = 1.02, RUN = .36, base = c.piece(), hot = ['#ff3a2a', '#ffd9a0'], pts = [], i, sx = d > 0 ? -u * 1.2 : w + u * 1.2;
    function Y(x) { return h * (.42 + .2 * (d > 0 ? x / w : 1 - x / w)); }
    for (i = 0; i <= 20; i++) { var q0 = w * (d > 0 ? i : 20 - i) / 20; pts.push([q0, Y(q0)]); }
    c.sound('fin-laser'); c.hitX = d > 0 ? u * .3 : w - u * .3;
    c.paint(function (g, s) {
      var k = cl((s - .02) / RUN), a = s > RUN + .02 ? 1 - (s - RUN - .02) / .1 : 1, x = d > 0 ? w * k : w - w * k, y = Y(x), z = (Math.sin(s * 140) * .12 + 1); g.lineCap = 'round';
      [[.5, .1, hot[0]], [.24, .3, hot[0]], [.11, .9, hot[0]], [.045, 1, c.pale ? '#7a0c08' : '#ffffff']].forEach(function (b) { g.strokeStyle = rgba(b[2], b[1] * a); g.lineWidth = u * b[0] * z; g.beginPath(); g.moveTo(sx, -u * 3.6); g.lineTo(x, y); g.stroke(); });
      glow(g, x, y, u * 1.3 * z, hot[0], a); glow(g, x, y, u * .5, '#ffffff', a);
    }, {life: RUN + .12, add: !c.pale});
    for (i = 0; i < 12; i++) { var k = (i + .5) / 12, x = d > 0 ? w * k : w - w * k; c.sparks(x, Y(x), 7, {t: .02 + RUN * k, v: u * 13, a: d > 0 ? -2.2 : -.9, s: .7, g: u * 14, col: ['#ff7a3a', '#fff0c0'], life: .7}); }
    seam(c, pts, .02, T + .5, {w: u * .17, col: '#ff4a1e', dark: '#a81c08', dur: RUN, cool: .9, beat: .3, even: true, core: '#fff0c0'}); c.drips(many(c, 1.1, 7, 18), {t: .3, y: h * .5, len: u * 1.8, w: u * .085, life: 1.5, col: ['#ff5a1e', '#ffe0a0']});
    c.fire(many(c, 2, 12, 30), {y: h * .52, h: u * 1.2, t: .4, life: T + .1, pal: ['#d01c0c', '#ff5a1e', '#ffd08a'], soft: true, sp: .6}); tremble(c, base, T, .25, 1); hideAt(c, base, T);
    parts(c, lengthwise(c, Y, many(c, .4, 3, 6), many(c, .34, 2, 5)), T, function (q, m, i, at, p) {
      var k = d > 0 ? m[0] / w : 1 - m[0] / w; glaze(c, q, at, 'linear-gradient(' + (p.top ? 0 : 180) + 'deg,' + rgba('#ff5a1e', .85) + ',transparent 40%),' + glass(c, c.pale ? '#a0483a' : '#8a4a44', '#2a100e', 1.2)); rims(c, q, p, '#ff5a1e', u * .13, at, 2);
      if (p.top) c.anim(q, [{transform: T3(0, 0, 0, 0), opacity: 1, easing: 'cubic-bezier(.4,0,.6,1)'}, {transform: T3(d * u * (1.1 + k * .4), u * (.3 + k * .1), d * 3, 0), opacity: 1, offset: .32, easing: 'cubic-bezier(.4,0,.9,.6)'}, {transform: T3(d * u * r(1.8, 2.6), u * r(2.6, 3.6), d * r(16, 50), r(20, 90)), opacity: 0}], {delay: at + (1 - k) * .12, dur: r(1.6, 1.9), ease: 'linear'}); else fall(c, q, at, {dx: -d * u * r(.1, .4), late: .32 + k * .14});
    });
    c.later(T, function () { c.shakeList(3, .24, 0); for (i = 0; i < 9; i++) c.sparks(w * (i + .5) / 9, Y(w * (i + .5) / 9), 5, {v: u * 8, a: -Math.PI / 2, s: 1.2, col: ['#ff7a3a', '#fff0c0'], g: u * 12}); dust(c, 30, ['#ff5a1e', '#ffb060', '#ff3a2a'], {g: -u * .8}); smoke(c, 8, {sx: w * .4, y: h * .3, rgb: '96,60,54', al: .36, vy: -u}); });
  }

  /* ---------- холод ---------- */
  var ICE = ['#a8e4ff', '#ffffff'], CRYS = ['#ffffff', '#9fdcff', '#3f8fcc'];
  N.shatter = function (c) {
    kit(c);
    var w = c.w, h = c.h, u = c.u, X = c.x, T = 1.8, base = c.piece(), far = Math.max(X, w - X), n = many(c, 1.1, 8, 20), i, P = cells(c, seeds(c, X, many(c, 1.5, 11, 24), 1.15));
    c.sound('fin-shatter'); c.hitX = X;
    c.bloom(X, h * .5, u * 2, ICE[0], .02, .5); c.star(X, h * .5, u * 1.3, ICE, .02, .24); c.rime(many(c, 1.6, 10, 26), {t: .06, life: T});
    c.paint(function (g, s) {                                 // лёд наступает от точки к краям, внутри — глубина и блики
      var R = far * eo(s / 1.1) + u * .2, a = Math.min(1, s / .15), G = g.createLinearGradient(X - R, 0, X + R, 0), j; c.clipCard(g);
      G.addColorStop(0, rgba('#5ab4ec', 0)); G.addColorStop(.12, rgba('#d8f4ff', .85 * a)); G.addColorStop(.3, rgba('#6fc0f0', .5 * a)); G.addColorStop(.5, rgba('#a8e4ff', .42 * a)); G.addColorStop(.7, rgba('#6fc0f0', .5 * a)); G.addColorStop(.88, rgba('#d8f4ff', .85 * a)); G.addColorStop(1, rgba('#5ab4ec', 0)); g.fillStyle = G; g.fillRect(X - R, 0, R * 2, h);
      for (j = 0; j < 7; j++) { var bx = w * (j + .3) / 7, al = .4 * cl((R - Math.abs(bx - X)) / u) * (.7 + .3 * Math.sin(s * 3 + j)); if (al <= 0) continue; g.fillStyle = rgba('#ffffff', al); g.beginPath(); g.moveTo(bx, 0); g.lineTo(bx + u * .22, 0); g.lineTo(bx - h * .3 + u * .22, h); g.lineTo(bx - h * .3, h); g.closePath(); g.fill(); }
    }, {wait: .02, life: T - .02});
    // кристаллы: сперва мелкие по кромкам, потом большие друзы у точки удара
    for (i = 0; i < n; i++) { var x = w * (i + r(.2, .8)) / n, up = i % 2, t = .16 + Math.abs(x - X) / far * .95; c.ice(x, up ? h * .12 : h * .9, (up ? -1 : 1) * Math.PI / 2 + r(-.3, .3), u * r(.6, 1.25), {n: 3 + i % 3, fan: .8, t: t, life: T - t + .02}); c.sparks(x, up ? 0 : h, 4, {t: t + .08, v: u * 6, a: (up ? -1 : 1) * Math.PI / 2, s: .8, col: ICE, g: u * 5}); }
    [[0, -1, 2.6, .5], [-.7, 1, 1.9, .8], [.8, -1, 2, .95], [.35, 1, 2.2, 1.15]].forEach(function (z) { var x = X + z[0] * u * 1.6; c.ice(x, z[1] < 0 ? h * .3 : h * .7, z[1] * Math.PI / 2 + r(-.16, .16), u * z[2] * .86, {n: 7, fan: 1, t: z[3], life: T - z[3] + .02}); c.glint(x, h * .5 + z[1] * u * z[2] * .7, u * 1.1, ICE, z[3] + .14, .4); c.later(z[3], function () { c.shakeList(2, .12, 0); }); });
    veins(c, P, X, h * .5, 1.36, T + .02, {w: u * .06, col: '#e8f8ff', dark: '#2f78b0', run: .34, beat: .3}); tremble(c, base, T, .4, 1.3); hideAt(c, base, T);
    c.star(X, h * .5, u * 3, ICE, T - .02, .28); c.bloom(X, h * .5, u * 3.4, ICE[0], T - .02, .5); c.shock(X, h * .5, Math.min(w * .7, u * 7), {t: T, life: .6, col: ICE, w: u * .2, ry: .45});
    parts(c, P, T, function (q, m, i, at, p) {
      var k = (m[0] - X) / w, f = Math.abs(k); glaze(c, q, at, glass(c, '#c8f0ff', c.pale ? '#2f78b0' : '#3f9ae0', 1.35)); rims(c, q, p, c.pale ? '#2f78b0' : '#d8f4ff', u * .1, at, 1.6);
      fly(c, q, at, {dx: (k < 0 ? -1 : 1) * u * (2 - f * 1.4) * r(.6, 1.3), up: (m[1] < h / 2 ? 1 : .35) * u * (1.8 - f * 1.4) * r(.6, 1.2), late: f * .14, rot: r(-120, 120), hang: .18});
    });
    c.later(T, function () { c.shakeList(8, .4, 0); for (i = 0; i < 9; i++) facets(c, w * (i + .5) / 9, h * .5, 9, {t: Math.abs(i - 4) * .02, cols: CRYS, size: u * .19, long: 1.6, v: u * 12, sy: h * .4, life: 1.6}); c.sparks(X, h * .5, 40, {v: u * 16, col: ICE, g: u * 6, life: .9}); c.puff(w * .5, h * .5, 10, {sx: w * .4, size: u * .6, grow: u * 1.4, rgb: '190,230,255', al: .16, life: 1.7}); dust(c, 50, c.pale ? ['#2f78b0', '#7fb8e0'] : ['#ffffff', '#a8e4ff', '#d8f4ff']); });
  };
  own(N.shatter, .02);

  /* ---------- молния ---------- */
  var BLT = ['#6fb8ff', '#ffffff'];
  // узор Лихтенберга: ветви от точки разряда расползаются по строке
  function lichtenberg(c, x, y) {
    var out = [], u = c.u, h = c.h, w = c.w;
    function grow(x, y, dir, a, L, d, t) {
      var pts = [[x, y]], k, m = Math.max(3, Math.round(L / (u * .2)));
      for (k = 0; k < m; k++) {
        a = a * .7 + r(-.75, .75); x += Math.cos(a) * dir * L / m; y += Math.sin(a) * L / m * .6; if (y < h * .04 || y > h * .96) { a = -a * .8; y = y < h * .5 ? h * .08 - y : h * 1.92 - y; } pts.push([x, y]);
        if (d < 3 && k < m - 1 && out.length < 90 && Math.random() < .5 - d * .1) grow(x, y, dir, a + sgn() * r(.7, 1.35), L * r(.14, .34), d + 1, t + (d ? .06 : .3 * k / m));
      }
      out.push({p: pts, d: d, t: t});
    }
    [-1, 1].forEach(function (s) { for (var i = 0; i < 3; i++) grow(x, y + r(-.2, .2) * h, s, r(-.5, .5), (s < 0 ? x : w - x) * [1, .7, .45][i], 0, 0); }); return out;
  }
  // порча: гладкие чёрно-фиолетовые жилы вползают от краёв к середине строки, набухают и пульсируют
  function blight(c, t0, end, col) {
    var B = [], u = c.u, w = c.w, h = c.h, n = many(c, .3, 3, 6), i;
    [0, 1].forEach(function (s) {
      for (i = 0; i < n; i++) (function (i) {
        var P = [], j, y0 = h * (i + .5) / n, L = w * r(.36, .54), f = r(0, 6), am = h * r(.1, .24), X; for (j = 0; j <= 26; j++) { var z = j / 26; X = s ? w - L * z : L * z; P.push([X, Math.max(h * .05, Math.min(h * .95, y0 + (h * .5 - y0) * z * .7 + Math.sin(z * 7 + f) * am * (.3 + z)))]); } B.push({p: P, w: r(.8, 1.3), t: i * .07});
        for (j = 5; j < 23; j += 3) { var q = P[j], sd = sgn(), T2 = [], e, l = u * r(.4, .9) * (1 - j / 30); for (e = 0; e <= 8; e++) { var k = e / 8; T2.push([q[0] + (s ? -1 : 1) * l * k * .9, Math.max(1, Math.min(h - 1, q[1] + sd * l * .55 * Math.sin(k * 1.9)))]); } B.push({p: T2, w: .5, t: i * .07 + .7 * j / 26}); }
      })(i);
    });
    c.paint(function (g, s) {
      var L = end - t0, beat = 1 + .16 * Math.sin(s * 11), left = L - s, a = left < .15 ? left / .15 : 1; c.clipCard(g);
      [[.3, col[0], .35], [.17, col[0], .9], [.1, c.pale ? '#1c0a30' : '#14041f', 1]].forEach(function (z, k) {
        g.fillStyle = rgba(z[1], z[2] * a); B.forEach(function (b) { var e = cl((s - b.t) / (b.w < .6 ? .3 : .85)), n = b.p.length - 1, m = Math.max(0, Math.round(n * e)), j, W = u * z[0] * b.w * beat, up = [], dn = []; if (m < 1) return; for (j = 0; j <= m; j++) { var o = b.p[Math.max(0, j - 1)], q = b.p[Math.min(n, j + 1)], l = Math.hypot(q[0] - o[0], q[1] - o[1]) || 1, v = W * .5 * (1 - Math.pow(j / m, 1.6)) + .4; up.push([b.p[j][0] - (q[1] - o[1]) / l * v, b.p[j][1] + (q[0] - o[0]) / l * v]); dn.unshift([b.p[j][0] + (q[1] - o[1]) / l * v, b.p[j][1] - (q[0] - o[0]) / l * v]); } g.beginPath(); up.concat(dn).forEach(function (p, j) { g[j ? 'lineTo' : 'moveTo'](p[0], p[1]); }); g.closePath(); g.fill(); });
      });
      B.forEach(function (b, i) { if (b.w < .6 || (s * 1.1 + i * .23) % 1 > .9) return; var z = (s * 1.1 + i * .23) % 1, e = cl((s - b.t) / .85); if (z > e) return; var q = b.p[Math.round(z * 26)]; glow(g, q[0], q[1], u * .3, col[1], .9 * a); });   // по жилам уходит жизнь
    }, {wait: t0, life: end - t0});
  }
  function drawFern(c, F, t0, end, W, hot) {
    var ember = ['#ff8a3a', '#ffd08a', '#b3400a', '#2f5fae'];
    c.paint(function (g, s) {
      var L = end - t0, k = s / L, left = L - s, beat = (left < .3 ? .7 + .3 * Math.sin(left * 44) : 1) * (Math.random() < .12 ? .6 : 1), col = c.pale ? mix(ember[3], ember[2], cl(k * 1.6 - .5)) : mix(hot[0], ember[0], cl(k * 1.6 - .6)); g.lineCap = 'round'; g.lineJoin = 'round';
      [[4.6, .13, col], [2, .45, col], [.7, 1, c.pale ? '#1c3a70' : mix('#ffffff', ember[1], cl(k * 1.6 - .6))]].forEach(function (z) {
        g.strokeStyle = z[2]; g.globalAlpha = z[1] * beat; F.forEach(function (b) { var e = cl((s - b.t) / .2) * (b.p.length - 1), j; if (e <= 0) return; g.lineWidth = Math.max(.7, W * z[0] * [1, .62, .42, .3][b.d]); g.beginPath(); for (j = 0; j <= e; j++) g[j ? 'lineTo' : 'moveTo'](b.p[j][0], b.p[j][1]); g.stroke(); });
      });
    }, {wait: t0, life: end - t0, add: !c.pale});
  }
  function strike(c, x, y, t, k) {                            // разряд с неба: ствол, вспышка, искры
    var u = c.u, top = [x + r(-1.4, 1.4) * u, -u * 4.4]; c.bolt([top, [x + r(-.8, .8) * u, -u * 2.2], [x + r(-.3, .3) * u, -u * .7], [x, y]], {t: t, life: .42, w: u * .085 * k, amp: u * .5, forks: 5, col: BLT}); c.star(x, y, u * 1.9 * k, BLT, t, .22); c.bloom(x, y, u * 2.3 * k, BLT[0], t, .36);
    c.sparks(x, y, 30, {t: t, v: u * 16 * k, a: -Math.PI / 2, s: 1.4, col: BLT, g: u * 15}); c.shock(x, c.h, u * 3.4 * k, {t: t, life: .42, ry: .2, col: BLT, w: u * .12}); c.later(t, function () { c.shakeList(6 * k, .26, 0); });
    c.paint(function (g, s) { var a = Math.floor(s / .04) % 2 ? .1 : .5; c.clipCard(g); g.fillStyle = rgba(c.pale ? '#8fb8f0' : '#dcefff', a * (1 - s / .22)); g.fillRect(0, 0, c.w, c.h); }, {wait: t, life: .22, add: !c.pale});
  }
  N.charred = function (c) {
    kit(c);
    var w = c.w, h = c.h, u = c.u, T = 1.3, X = [w * r(.28, .42), w * r(.6, .74)], base = c.piece(), P = cells(c, seeds(c, w * .5, many(c, 1.6, 11, 26), 1)), i;
    if (c.dir < 0) X.reverse(); c.sound('fin-charred'); c.hitX = X[0];
    strike(c, X[0], h * .4, .01, 1); strike(c, X[1], h * .5, .42, 1.3); drawFern(c, lichtenberg(c, X[0], h * .45), .03, T + .05, u * .05, BLT); drawFern(c, lichtenberg(c, X[1], h * .5), .44, T + .05, u * .062, BLT);
    for (i = 0; i < 8; i++) { var x = r(.05, .8) * w; c.bolt([[x, h * r(0, 1)], [x + u * r(.6, 1.1), h * r(-.3, 1.3)], [x + u * r(1.4, 2.4), h * r(0, 1)]], {t: .1 + i * .145, life: .16, w: u * .035, amp: u * .3, col: BLT}); }
    c.anim(base, [{filter: 'none'}, {filter: 'brightness(1)', offset: .35}, {filter: 'brightness(.35) saturate(.3)'}], {dur: T - .1}); tremble(c, base, T, .5, 1.5); hideAt(c, base, T);
    glaze(c, base, .5, 'linear-gradient(90deg,' + rgba('#0c0a10', .3) + ',' + rgba('#0c0a10', .85) + ' 40%,' + rgba('#141018', .85) + ' 60%,' + rgba('#0c0a10', .3) + ')', .7);
    parts(c, P, T, function (q, m, i, at, p) {               // уголь: чёрные куски, по излому — ещё гуляет ток, потом жар
      var f = Math.min(Math.abs(m[0] - X[0]), Math.abs(m[0] - X[1])) / w; glaze(c, q, at, 'linear-gradient(' + r(90, 180).toFixed(0) + 'deg,' + rgba('#3a3642', .95) + ',' + rgba('#0e0c12', .97) + ' 60%,' + rgba('#26222e', .95) + ')', .02); rims(c, q, p, i % 2 ? '#ff8a3a' : '#6fb8ff', u * .1, at, 1.6);
      fall(c, q, at, {dx: r(-.5, .5) * u, late: f * .9 + r(0, .12), rot: r(-60, 60), flip: r(40, 180), hold: .1});
    });
    c.later(T, function () { c.shakeList(4, .3, 0); facets(c, w * .5, h * .6, 46, {sx: w * .45, jit: .4, cols: ['#5a5464', '#26222c', '#0e0c12'], size: u * .13, v: u * 5, a: -Math.PI / 2, s: 1.4, glow: '#ff8a3a'}); for (i = 0; i < 6; i++) c.bolt([[w * r(0, .9), h * .5], [w * r(.1, 1), h * r(-.6, 1.6)]], {t: i * .05, life: .16, w: u * .03, amp: u * .4, col: BLT}); smoke(c, 9, {sx: w * .42, y: h * .5, rgb: '96,100,124', al: .3, vy: -u * .8, life: 1.9}); dust(c, 40, c.pale ? ['#2f5fae', '#b3400a'] : ['#8fd0ff', '#ffffff', '#ff9a4a']); });
  };
  own(N.charred, .01);
  // «Буря возмездия»: над строкой собирается туча, из неё бьют молнии, хлещет ливень и град — строку разбивает и смывает
  N.storm = function (c) {
    kit(c);
    var w = c.w, h = c.h, u = c.u, T = 1.7, bolts = [[.01, .3], [.32, .68], [.98, .46]], base = c.piece(), P = cells(c, seeds(c, w * .5, many(c, 1.3, 9, 20), 1)), B = [], i, rain = [], cy = -u * 1.9, CW = Math.min(w * (w < 520 ? .74 : .56), u * 7);
    c.sound('fin-storm'); c.hitX = w * bolts[0][1];
    for (i = 0; i < 58; i++) { var f = (i + r(0, 1)) / 58 * 2 - 1; B.push([w * .5 + f * CW, cy + r(-.75, .6) * u * (1 - f * f * .6), u * r(.42, 1.15) * (1 - f * f * .35), r(0, 6), r(0, 1)]); } B.sort(function (a, b) { return a[1] - b[1]; });
    function cloud(q, lit) {                                  // клуб тучи: освещён сверху, снизу тёмный; четыре оттенка, на вспышке — светлый двойник
      q = Math.round(q * 3) / 3; var warm = lit ? '#e6f2ff' : c.pale ? '#7a86a6' : '#66749c', hi = mix(warm, '#ffffff', .1 + .16 * q), lo = mix(warm, c.pale ? '#2c3650' : '#0c1222', .5 + .2 * q);
      return K.puffImg('cloud' + lit + (c.pale ? 1 : 0) + q.toFixed(1), [[0, hi, .92], [.4, mix(hi, lo, .55), .82], [.72, lo, .46], [1, lo, 0]], -.22, -.38);
    }
    c.paint(function (g, s) {                                 // туча: подсвечена снизу разрядами
      var a = Math.min(1, s / .16) * (s > 2.2 ? 1 - (s - 2.2) / .8 : 1), fl = 0; bolts.forEach(function (b) { var z = s - b[0]; if (z > 0 && z < .3) fl = Math.max(fl, 1 - z / .3); });
      B.forEach(function (b) { var R = b[2], x = b[0] + Math.sin(s * 1.6 + b[3]) * u * .12 - R, y = b[1] + Math.cos(s * 1.3 + b[3]) * u * .07 - R; g.globalAlpha = a; g.drawImage(cloud(b[4], 0), x, y, R * 2, R * 2); if (fl > .02) { g.globalAlpha = a * fl; g.drawImage(cloud(b[4], 1), x, y, R * 2, R * 2); } });
    }, {life: 3});
    bolts.forEach(function (b, k) { strike(c, w * b[1], h * .45, b[0], k === 1 ? 1.2 : 1); }); drawFern(c, lichtenberg(c, w * .3, h * .5), .03, T, u * .04, BLT); drawFern(c, lichtenberg(c, w * .68, h * .5), .34, T, u * .045, BLT);
    for (i = 0; i < 90; i++) rain.push([r(-.05, 1.08) * w, r(0, 1), r(.7, 1.3)]);
    c.paint(function (g, s) { var a = Math.min(1, s / .3) * (s > 2 ? 1 - (s - 2) / .5 : 1), H1 = h + u * 3.6; g.strokeStyle = c.pale ? rgba('#3f68a0', .5 * a) : rgba('#b8d8ff', .5 * a); g.lineWidth = Math.max(1, u * .022); g.beginPath(); rain.forEach(function (p) { var z = (p[1] + s * 3.2 * p[2]) % 1, y = -u * 1.5 + H1 * z, x = p[0] - z * u * .8; g.moveTo(x, y); g.lineTo(x - u * .1, y + u * .42 * p[2]); }); g.stroke(); }, {wait: .1, life: 2.4, add: !c.pale});
    c.fall(many(c, 1.7, 14, 28), {t: .5, span: 1.05, fly: .18, r: u * .13, col: ['#cfe8ff', '#ffffff'], lean: .5, tail: 2, ys: [.2, .5, .8]}, function (x, y, t) { c.star(x, y, u * .5, ICE, t, .12); facets(c, x, y, 4, {t: t, cols: CRYS, size: u * .09, v: u * 7, a: -Math.PI / 2, s: 1.1}); c.dent(x, y, u * .3, t, .8); });
    tremble(c, base, T, 1.1, 1.3); veins(c, P, w * .5, h * .5, 1.1, T + .02, {w: u * .05, col: '#a8d4ff', dark: '#2f5fae', run: .5, beat: .25}); hideAt(c, base, T);
    parts(c, P, T, function (q, m, i, at, p) { glaze(c, q, at, glass(c, c.pale ? '#6a86ac' : '#a8c8f0', c.pale ? '#26406a' : '#2f4f8a', 1.2)); rims(c, q, p, '#8fc8ff', u * .09, at, 1.2); fall(c, q, at, {dx: -u * r(.3, 1.2), late: r(0, .34), rot: -r(10, 60), flip: r(0, 120), hold: .1}); });
    c.later(T, function () { c.shakeList(5, .36, 0); facets(c, w * .5, h * .5, 40, {sx: w * .45, jit: .3, cols: CRYS, size: u * .12, v: u * 7, a: -Math.PI / 2, s: 1.2}); dust(c, 26, c.pale ? ['#3f68a0'] : ['#b8d8ff', '#ffffff']); });
  };
  own(N.storm, .01);

  /* ---------- гром ---------- */
  var THU = ['#8fb4ff', '#ffffff'];
  N.blast = function (c) {
    kit(c);
    var w = c.w, h = c.h, u = c.u, X = c.x = w * .5, T = 1, n = many(c, 1.7, 12, 26), P = columns(c, n, .12, .05), base = c.piece(), i;
    c.sound('fin-blast'); c.hitX = X; hideAt(c, base, .03);
    function wave(t, k, R) {                                   // видимая звуковая волна: дрожащие кольца одно за другим
      for (var j = 0; j < 4; j++) (function (j) { var p = r(0, 6); c.paint(function (g, s) {
        var z = s / .8, q = R * (1 - Math.pow(1 - z, 2.2)), a = Math.pow(1 - z, 1.3) * (1 - j * .18), i; g.lineJoin = 'round';
        [[.42 * k, .13, THU[0]], [.17 * k, .45, THU[0]], [.045 * k, 1, c.pale ? '#2f4a8a' : '#ffffff']].forEach(function (b) { g.strokeStyle = rgba(b[2], b[1] * a); g.lineWidth = u * b[0]; g.beginPath(); for (i = 0; i <= 64; i++) { var e = i / 64 * TAU, m = q * (1 + .025 * Math.sin(e * 11 + s * 34 + p)); g[i ? 'lineTo' : 'moveTo'](X + Math.cos(e) * m, h * .5 + Math.sin(e) * m * .52); } g.closePath(); g.stroke(); });
      }, {wait: t + j * .085, life: .8, add: !c.pale}); })(j);
      c.star(X, h * .5, u * 1.9 * k, THU, t, .24); c.bloom(X, h * .5, u * 2.5 * k, THU[0], t, .42); c.sparks(X, h * .5, 30, {t: t, v: u * 17 * k, col: THU, g: u * 5}); c.later(t, function () { c.shakeList(6 * k, .4 * k, 0); });
    }
    wave(.01, 1, Math.min(w * .6, u * 6)); wave(T, 1.4, Math.min(w * .8, u * 8.5));
    c.paint(function (g, s) {                                 // струна дрожит: след колебаний светом
      var a = Math.min(1, s / .08) * (.5 + .5 * s / T), j, k; [2, 1, 0].forEach(function (z) { g.strokeStyle = rgba(z || c.pale ? THU[0] : '#ffffff', [.9, .35, .16][z] * a); g.lineWidth = u * [.045, .1, .2][z]; g.beginPath(); for (j = 0; j <= 48; j++) { k = j / 48; g[j ? 'lineTo' : 'moveTo'](w * k, h * .5 + amp(k, s - z * .012) * (z % 2 ? -1 : 1)); } g.stroke(); });
    }, {wait: .02, life: T - .02, add: !c.pale});
    function amp(k, t) { return Math.sin(k * Math.PI * 3) * Math.cos(t * 44) * u * (.42 * Math.exp(-t * 3) + .1 + .42 * Math.pow(Math.max(0, t) / T, 3)); }
    parts(c, P, .03, function (q, m, i, at, p) {
      var k = m[0] / w, F = [], j, J = 26, dur = T + 1.9, s = k < .5 ? -1 : 1, f = Math.abs(k - .5) * 2; glaze(c, q, at, glass(c, c.pale ? '#6a86c0' : '#c4d6ff', c.pale ? '#2f4a8a' : '#4a6ee0', 1), .2); rims(c, q, p, c.pale ? '#46619a' : '#a9c8ff', u * .09, T, 1.2);
      for (j = 0; j <= J; j++) { var t = T * j / J, y = amp(k, t), y2 = amp(Math.min(1, k + .02), t); F.push({transform: T3(0, y, Math.atan2(y2 - y, w * .02) * 40, 0), opacity: 1, offset: t / dur}); }
      F.push({transform: T3(s * u * r(1, 2.6), -u * (1.7 - f) * r(.4, 1.3), s * r(20, 90), r(-60, 60)), opacity: 1, offset: (T + .26) / dur, easing: 'linear'}, {transform: T3(s * u * r(1.4, 3), -u * (1.6 - f) * r(.3, 1.1), s * r(60, 130), r(-90, 90)), opacity: 1, offset: (T + .5) / dur, easing: 'cubic-bezier(.5,0,.85,.55)'}, {transform: T3(s * u * r(2, 4), u * r(2.6, 3.8), s * r(150, 320), r(100, 300)), opacity: 0, offset: 1});
      F[J].easing = 'cubic-bezier(.05,.85,.3,1)'; c.anim(q, F, {delay: at, dur: dur, ease: 'linear'});
    });
    c.later(T, function () { for (i = 0; i < 9; i++) facets(c, w * (i + .5) / 9, h * .5, 5, {t: Math.abs(i - 4) * .03, cols: ['#ffffff', '#a9c0ff', '#5a74c0'], size: u * .13, v: u * 13}); dust(c, 40, c.pale ? ['#46619a', '#2f4a8a'] : ['#c4d6ff', '#8fb4ff', '#ffffff']); });
  };
  own(N.blast, .01);

  /* ---------- кислота ---------- */
  var ACI = ['#a8e01e', '#f4ffb0'];
  N.melt = function (c) {
    kit(c);
    var w = c.w, h = c.h, u = c.u, X = c.x, T = 1.3, base = c.piece(), n = many(c, .5, 4, 9), P = columns(c, many(c, 1.1, 8, 18), .2, .12), i, pit = [], dk = c.pale ? '#5a7a0a' : ACI[0];
    c.sound('fin-melt'); c.hitX = X;
    for (i = 0; i < 3; i++) c.paint((function (i) { var x0 = X + (i - 1) * u * 1.3, R = u * (.42 - Math.abs(i - 1) * .1); return function (g, s) { var k = ei(s / .1), y = -u * 3 + (u * 3 + h * .3) * k; trail(g, [[x0, y - u * 1.6], [x0, y - u * .8], [x0, y]], R * 1.6, ACI[0], .7); glow(g, x0, y, R * 1.7, ACI[0], .9); g.fillStyle = dk; g.beginPath(); g.ellipse(x0, y, R * .7, R, 0, 0, 7); g.fill(); g.fillStyle = rgba('#ffffff', .85); g.beginPath(); g.ellipse(x0 - R * .25, y - R * .35, R * .14, R * .26, .5, 0, 7); g.fill(); }; })(i), {wait: i * .03, life: .1});
    c.star(X, h * .3, u * 1.6, ACI, .1, .22); c.bloom(X, h * .3, u * 2.2, ACI[0], .1, .5); c.drops(X, 0, 40, {t: .1, v: u * 13, a: -Math.PI / 2, s: 1.2, cols: [ACI[0], '#d4f04a', '#7ab010'], size: u * .15}); c.later(.1, function () { c.shakeList(3, .22, 0); });
    curtain(c, {t: .1, life: 2.1, len: h + u * 1.9, col: [c.pale ? '#7a9a12' : '#93c814', '#f8ffc8'], al: .82});
    for (i = 0; i < n; i++) { var x = w * (i + r(.25, .75)) / n, y = h * r(.3, .7), t = .3 + Math.abs(x - X) / w * .7; pit.push([x, y]); c.eaten(x, y, u * r(.36, .6), ACI, t, T - t + .3); c.puff(x, 0, 2, {t: t + .1, vy: -u * 1.6, size: u * .3, grow: u * .8, rgb: '190,220,90', al: .16, life: 1.2}); }
    c.bubbles(many(c, 1.6, 12, 28), {t: .2, jit: 1.5, col: ACI, size: u * .13}); hideAt(c, base, .12); c.motes(18, {t: .3, cols: ACI, jit: 1.6, size: u * .06, v: 1.5});
    parts(c, P, .12, function (q, m, i, at, p) {              // строка оплывает: столбцы тянутся вниз, как воск, и обрываются
      var k = Math.abs(m[0] - X) / w, t = .5 + k * .7 + r(0, .25), dur = T + 1.5 + r(0, .4), sx = r(-12, 12); q.style.transformOrigin = m[0].toFixed(0) + 'px 0px'; q.style.filter = 'sepia(.6) hue-rotate(32deg) saturate(2)';
      glaze(c, q, .3 + k * .5, 'linear-gradient(0deg,' + rgba(ACI[0], .85) + ',' + rgba('#5a8a10', .5) + ' 60%,' + rgba('#d4f04a', .6) + ')', .5); rims(c, q, p, ACI[0], u * .08, t, 1.8);
      c.anim(q, [{transform: 'translate(0px,0px) scale(1,1) skewX(0deg)', opacity: 1, offset: 0}, {transform: 'translate(0px,0px) scale(1,1) skewX(0deg)', opacity: 1, offset: t / dur, easing: 'cubic-bezier(.6,0,.8,.6)'}, {transform: 'translate(0px,' + px(u * .12) + ') scale(.9,' + r(1.5, 2.1).toFixed(2) + ') skewX(' + (sx * .4).toFixed(0) + 'deg)', opacity: 1, offset: t / dur + (1 - t / dur) * .45, easing: 'cubic-bezier(.4,0,.9,.6)'}, {transform: 'translate(' + px(sx * .4) + ',' + px(u * r(2, 3)) + ') scale(.5,' + r(2.2, 3).toFixed(2) + ') skewX(' + sx.toFixed(0) + 'deg)', opacity: 0, offset: 1}], {delay: at, dur: dur, ease: 'linear'});
    });
    c.later(T, function () { c.drips(many(c, 1.2, 8, 20), {y: h * .8, len: u * 2.6, w: u * .11, life: 1.5, col: [c.pale ? '#7a9a12' : '#a8e01e', '#f8ffc8']}); c.shock(w * .5, h + u * 1.8, w * .5, {t: .5, life: .8, ry: .1, col: ACI, w: u * .14}); smoke(c, 10, {sx: w * .42, y: h, rgb: '180,210,90', al: .26, vy: -u, life: 1.9}); dust(c, 34, c.pale ? ['#7a9a12', '#5a7a0a'] : [ACI[0], ACI[1], '#d4f04a']); });
  };
  own(N.melt, .1);

  /* ---------- яд ---------- */
  var TOX = ['#7bd957', '#e2ffc0'];
  N.wilt = function (c, o) {
    kit(c);
    var w = c.w, h = c.h, u = c.u, X = c.x, d = c.dir, T = 1.55, cloud = !!o.cloud, tc = o.cloudColor || '#8fd040', col = cloud ? [tc, mix(tc, '#ffffff', .7)] : TOX, base = c.piece(), P = columns(c, many(c, 1, 7, 16), .4, .16), i, B = [];
    c.sound('fin-wilt'); c.hitX = cloud ? (d > 0 ? u * .5 : w - u * .5) : X;
    if (cloud) {                                             // туман катится по полу клубами с двумя тонами
      for (i = 0; i < 54; i++) { var f = i / 54; B.push([f, r(-.5, 1.5), r(.7, 1.6), r(0, 6), r(0, .2)]); }
      c.paint(function (g, s) {
        var a = Math.min(1, s / .3) * (s > 2.3 ? 1 - (s - 2.3) / .9 : 1), run = eo(s / 1.1);
        B.forEach(function (b, j) { var x0 = b[0] * (w + u) * run, x = d > 0 ? -u * .8 + x0 : w + u * .8 - x0, y = h * b[1] + Math.sin(s * 1.7 + b[3]) * u * .22 - u * .3 * s * b[4] * 3, R = u * b[2] * (.7 + .3 * run) * (1 + .1 * Math.sin(s * 2.2 + b[3])), dkc = mix(tc, '#16240a', .62), G = g.createRadialGradient(x - R * .2, y - R * .35, R * .05, x, y, R); G.addColorStop(0, rgba(mix(tc, '#ffffff', .3), .34 * a)); G.addColorStop(.45, rgba(j % 2 ? tc : dkc, .26 * a)); G.addColorStop(1, rgba(dkc, 0)); g.fillStyle = G; g.beginPath(); g.arc(x, y, R, 0, 7); g.fill(); });
      }, {wait: .02, life: 3.2});
    } else { c.star(X, h * .5, u * 1.4, TOX, .1, .22); c.bloom(X, h * .5, u * 2, TOX[0], .1, .5); c.drops(X, h * .5, 24, {t: .1, v: u * 9, cols: ['#8ee06a', '#4f9a3a', '#c8ff9a'], size: u * .12}); }
    c.paint(function (g, s) {                                 // отрава пульсирует внутри строки
      var R = Math.max(X, w - X) * eo(s / 1.1) + u * .3, a = (.42 + .14 * Math.sin(s * 12)) * Math.min(1, s / .25), G = g.createRadialGradient(X, h * .5, 0, X, h * .5, R); G.addColorStop(0, rgba(col[0], a)); G.addColorStop(.7, rgba(mix(col[0], '#2a1040', .55), a)); G.addColorStop(1, rgba('#2a1040', 0)); c.clipCard(g); g.fillStyle = G; g.fillRect(0, 0, w, h);
    }, {wait: .1, life: T - .1});
    // волдыри: вздуваются, лопаются спорами
    for (i = 0; i < many(c, .9, 6, 14); i++) (function (i) {
      var x = r(.04, .96) * w, y = h * r(.15, .85), R = u * r(.26, .52), t = .2 + r(0, .8), L = r(.42, .62);
      c.paint(function (g, s) { var k = s / L, q = R * (k < .85 ? eo(k * 1.2) * (1 + .06 * Math.sin(s * 26)) : 1 + (k - .85) * 3), a = k > .85 ? (1 - k) / .15 : 1, G = g.createRadialGradient(x - q * .35, y - q * .4, q * .05, x, y, q); G.addColorStop(0, rgba('#ffffff', .95 * a)); G.addColorStop(.18, rgba(col[1], .85 * a)); G.addColorStop(.6, rgba(col[0], .7 * a)); G.addColorStop(.9, rgba(mix(col[0], '#1c3a10', .6), .85 * a)); G.addColorStop(1, rgba(col[0], .2 * a)); g.fillStyle = G; g.beginPath(); g.arc(x, y, q, 0, 7); g.fill(); }, {wait: t, life: L});
      c.drops(x, y, 7, {t: t + L * .86, v: u * 6, cols: [col[0], col[1]], size: u * .08, life: .6}); c.motes(5, {t: t + L * .86, x: x, y: y, sx: R, cols: col, size: u * .07, jit: .1, v: 1.6});
    })(i);
    hideAt(c, base, .12);
    parts(c, P, .12, function (q, m, i, at, p) {              // обвисает, как завядший лист, темнеет и осыпается
      var k = (m[0] - w / 2) / (w / 2), f = Math.abs(k), dur = 3.3, sag = u * .75 * (1 - k * k), z = (T + f * .3 + r(0, .1)) / dur; q.style.filter = 'sepia(.7) hue-rotate(48deg) saturate(1.7) brightness(.85)';
      glaze(c, q, .2 + f * .3, 'linear-gradient(' + (170 + k * 40).toFixed(0) + 'deg,' + rgba(mix(col[0], '#ffffff', .15), .75) + ',' + rgba('#3a1c50', .8) + ')', 1); rims(c, q, p, col[0], u * .08, T - .3, 1.4);
      c.anim(q, [{transform: T3(0, 0, 0, 0), opacity: 1, offset: 0, easing: 'ease-in-out'}, {transform: T3(0, -u * .1 * (1 - f), k * -3, 0), opacity: 1, offset: .16, easing: 'ease-in-out'}, {transform: T3(0, sag, k * -16, 20), opacity: 1, offset: z, easing: 'cubic-bezier(.4,0,.7,.6)'}, {transform: T3(r(-.8, .8) * u, sag + u * r(1, 1.6), r(-60, 60), 150, .8), opacity: .9, offset: z + (1 - z) * .55, easing: 'ease-in-out'}, {transform: T3(r(-1.3, 1.3) * u, sag + u * r(2, 3), r(-120, 120), 300, .4), opacity: 0, offset: 1}], {delay: at, dur: dur, ease: 'linear'});
    });
    c.later(T, function () { dust(c, 60, c.pale ? ['#4f9a3a', '#6a3a8a'] : [col[0], col[1], '#b07ae0'], {g: -u * .2}); smoke(c, 10, {sx: w * .42, y: h, rgb: M.rgb(mix(col[0], '#4a6a30', .4)), al: .3, life: 2}); });
  };
  own(N.wilt, .1);

  /* ---------- некротика ---------- */
  var NEC = ['#a05ae8', '#ecd8ff'];
  // дымный череп: свет сверху, пустые глазницы с огнём, челюсть раскрывается
  function skull(g, x, y, S1, open, al, c) {
    var G, dark = c.pale ? '#2a1440' : '#0c0614'; g.save(); g.translate(x, y); g.scale(S1, S1); glow(g, 0, 0, 1.7, '#8a3ae0', .8 * al);
    function shape(f) { g.beginPath(); f(); g.closePath(); g.fill(); }
    G = g.createLinearGradient(0, -.95, 0, 1.1); G.addColorStop(0, rgba('#f4e8ff', .95 * al)); G.addColorStop(.45, rgba('#b48ae8', .85 * al)); G.addColorStop(1, rgba('#4a1c80', .55 * al)); g.fillStyle = G;
    g.save(); g.translate(0, open * .34); shape(function () { g.moveTo(-.36, .5); g.lineTo(.36, .5); g.quadraticCurveTo(.36, .86, .16, .96); g.lineTo(-.16, .96); g.quadraticCurveTo(-.36, .86, -.36, .5); }); g.restore();
    shape(function () { g.moveTo(-.64, -.12); g.bezierCurveTo(-.76, -1.06, .76, -1.06, .64, -.12); g.quadraticCurveTo(.64, .16, .42, .3); g.lineTo(.36, .56); g.lineTo(-.36, .56); g.lineTo(-.42, .3); g.quadraticCurveTo(-.64, .16, -.64, -.12); });
    g.fillStyle = rgba(dark, .95 * al); [-1, 1].forEach(function (s) { g.save(); g.translate(s * .29, -.04); g.rotate(s * .2); g.beginPath(); g.ellipse(0, 0, .2, .235, 0, 0, 7); g.fill(); g.restore(); glow(g, s * .28, -.02, .2, '#e0b0ff', al); }); g.fillStyle = rgba(dark, .95 * al);
    shape(function () { g.moveTo(0, .1); g.lineTo(.1, .3); g.lineTo(0, .26); g.lineTo(-.1, .3); }); g.strokeStyle = rgba(dark, .8 * al); g.lineWidth = .025; g.beginPath(); for (var i = -3; i <= 3; i++) { g.moveTo(i * .095, .4); g.lineTo(i * .095, .56); g.moveTo(i * .095, .52 + open * .34); g.lineTo(i * .095, .64 + open * .34); } g.stroke(); g.restore();
  }
  N.wither = function (c, o) {
    kit(c);
    var w = c.w, h = c.h, u = c.u, T = 2.05, base = c.piece(), n = many(c, 1.7, 12, 26), i, death = !!o.skull, Q = columns(c, n, .1, .06), HY = -u * 2.2;
    c.sound(death ? 'fin-skull' : 'fin-wither'); c.hitX = c.x; c.bloom(c.x, h * .5, u * 2.4, NEC[0], .05, .6); c.star(c.x, h * .5, u * 1.3, NEC, .05, .24);
    c.paint(function (g, s) {                                 // тень сгущается к строке и пульсирует
      var a = Math.min(1, s / .4) * (s > T ? 1 - (s - T) / .6 : 1), G = g.createRadialGradient(w / 2, h / 2, 0, w / 2, h / 2, w * .62); g.save(); g.translate(0, h * .5); g.scale(1, Math.min(1, (h + u * 2.4) / (w * .62))); g.translate(0, -h * .5); G.addColorStop(0, rgba('#1a0630', (c.pale ? .35 : .6) * a)); G.addColorStop(.6, rgba('#2a0a4a', (c.pale ? .2 : .36) * a)); G.addColorStop(1, rgba('#1a0630', 0)); g.fillStyle = G; g.fillRect(-w * .2, h / 2 - w * .7, w * 1.4, w * 1.4); g.restore();
    }, {life: T + .6});
    // тёмные жилы сходятся от краёв к сердцу строки
    blight(c, .08, T + .02, NEC);
    c.bloom(w / 2, h * .5, u * 1.7, NEC[0], 1.1, .9);
    c.anim(base, [{filter: 'none'}, {filter: 'grayscale(1) brightness(.75) contrast(1.1)', offset: .55}, {filter: 'grayscale(1) brightness(.4)'}], {delay: .1, dur: T - .2}); glaze(c, base, .2, 'linear-gradient(180deg,' + rgba('#8a7a9a', .45) + ',' + rgba('#1c1028', .8) + ')', 1.4); tremble(c, base, T, .6, 1); hideAt(c, base, T);
    // душа: светлая копия строки отделяется и тянется вверх волной
    parts(c, Q, .7, function (q, m, i, at) {
      var k = (m[0] - w / 2) / (w / 2), f = Math.abs(k), dur = 1.7, sq = death ? .94 : .6, X1 = -k * w * .5 * sq, F = [], j; glaze(c, q, at, 'linear-gradient(0deg,' + rgba('#7a2ae0', .1) + ',' + rgba('#b070ff', .75) + ' 45%,' + rgba('#f4e8ff', .95) + ')', .3); q.style.mixBlendMode = c.pale ? '' : 'screen'; q.style.webkitMaskImage = q.style.maskImage = 'linear-gradient(0deg,transparent,#000 30%,#000 55%,transparent)';
      for (j = 0; j <= 8; j++) { var z = j / 8, e = z * z * (3 - 2 * z); F.push({transform: 'translate(' + px(X1 * e * e + Math.sin(z * 7 + k * 2) * u * .16) + ',' + px((HY + u * .3) * e - (1 - f) * u * .5 * Math.sin(z * Math.PI)) + ') scale(' + Math.max(.05, 1.02 - sq * e * e).toFixed(3) + ',' + (1 + Math.sin(z * Math.PI) * 1.1 - .55 * e).toFixed(2) + ')', opacity: z === 0 ? 0 : z === 1 ? 0 : +(Math.min(.85, z * 5) * (1 - f * f * f * .9)).toFixed(2), offset: z}); }
      c.anim(q, F, {delay: at, dur: dur, ease: 'linear'});
    });
    c.paint(function (g, s) {                                 // дымные струи вслед за душой
      var a = Math.sin(Math.PI * cl(s / 1.7)), j, q; for (j = 0; j < 9; j++) { var x0 = w * (.08 + .84 * j / 8), p = []; for (q = 0; q <= 12; q++) { var z = q / 12, e = z * z; p.push([x0 + (w / 2 - x0) * e * (death ? .95 : .7) + Math.sin(z * 6 + s * 4 + j) * u * .24 * (1 - z), h * .5 + HY * z * 1.1]); } trail(g, p.reverse(), u * .3, NEC[0], .28 * a); trail(g, p, u * .09, c.pale ? '#4a1c80' : NEC[1], .55 * a); } glow(g, w / 2, HY * .95 + h * .5, u * 1.3, NEC[0], .7 * a);
    }, {wait: .75, life: 1.7, add: !c.pale});
    if (death) c.paint(function (g, s) { var k = cl(s / .5), a = Math.min(1, s / .4) * (s > 1.95 ? 1 - (s - 1.95) / .5 : 1), bite = s > 1.78 ? Math.max(0, 1 - (s - 1.78) / .08) : eo(cl((s - .4) / .5)); skull(g, w / 2 + Math.sin(s * 2.2) * u * .08, HY + h * .1 - u * .2, u * (1.25 + .3 * eo(k)) * (1 + .03 * Math.sin(s * 9)), bite, a, c); }, {wait: .32, life: 2.45});
    c.star(w / 2, HY + h * .5, u * 1.6, NEC, T + .05, .3); c.bloom(w / 2, HY + h * .5, u * 2.4, NEC[0], T + .05, .6); c.shock(w / 2, HY + h * .5, u * 3, {t: T + .05, life: .6, col: NEC, w: u * .12});
    // пустая оболочка осыпается прахом
    parts(c, cells(c, seeds(c, w * .5, many(c, 1.9, 13, 28), 1)), T, function (q, m, i, at, p) { q.style.filter = 'grayscale(1) brightness(.5)'; glaze(c, q, at, 'linear-gradient(' + r(0, 180).toFixed(0) + 'deg,' + rgba('#6a5a7a', .9) + ',' + rgba('#1c1424', .95) + ')', .02); rims(c, q, p, '#a05ae8', u * .07, at, .9); fall(c, q, at, {dx: r(-.3, .3) * u, late: Math.abs(m[0] / w - .5) * .5 + r(0, .1), rot: r(-50, 50), flip: r(0, 140), drop: u * r(1.6, 2.6), dur: r(1.1, 1.5)}); });
    c.later(T, function () { c.shakeList(3, .3, 0); for (i = 0; i < 70; i++) c.add({x: r(0, 1) * w, y: h * r(0, 1), vx: r(-1, 1) * u * .5, vy: r(-.2, 1) * u, k: .8, g: u * 2.2, wob: u * .2, s: u * r(.03, .07), life: r(1, 2), wait: r(0, .5), color: pick(['rgba(150,136,166,.9)', 'rgba(90,76,106,.9)', 'rgba(60,48,74,.9)'])}); dust(c, 26, c.pale ? ['#4a1c80', '#8a3ae0'] : ['#c890ff', '#ecd8ff', '#8a3ae0'], {g: -u * .8}); });
  };
  own(N.wither, .05);

  /* ---------- свет ---------- */
  function feathers(c, n, t, col) {                            // перья света: покачиваются в воздухе и тают
    var P = [], i, u = c.u; for (i = 0; i < n; i++) P.push([r(.04, .96) * c.w, r(-1.6, .4) * u, r(.3, .55) * u, r(0, 6), r(1.4, 2.4), r(.3, .9) * u, r(0, .5), sgn()]);
    c.paint(function (g, s) {
      P.forEach(function (p) {
        var z = (s - p[6]) / p[4]; if (z <= 0 || z >= 1) return; var x = p[0] + Math.sin(z * 5 + p[3]) * u * .5, y = p[1] + p[5] * z * 2 - u * .8 * (1 - z), L = p[2], a = Math.sin(Math.PI * Math.min(1, z * 1.1)); g.save(); g.translate(x, y); g.rotate(Math.cos(z * 5 + p[3]) * .8 + p[7] * .5); glow(g, 0, 0, L * 1.1, col[0], .5 * a);
        g.fillStyle = rgba(c.pale ? col[0] : col[1], .92 * a); g.beginPath(); g.moveTo(-L, 0); g.bezierCurveTo(-L * .5, -L * .36, L * .5, -L * .34, L, -L * .04); g.bezierCurveTo(L * .5, L * .16, -L * .3, L * .2, -L, 0); g.fill(); g.strokeStyle = rgba(c.pale ? '#6a4a10' : col[0], .8 * a); g.lineWidth = Math.max(.8, L * .035); g.beginPath(); g.moveTo(-L * 1.25, L * .04); g.quadraticCurveTo(0, -L * .06, L * .94, -L * .04); g.moveTo(-L * .1, -L * .02); g.lineTo(L * .12, -L * .2); g.moveTo(L * .2, -L * .03); g.lineTo(L * .4, -L * .18); g.stroke(); g.restore();
      });
    }, {wait: t, life: 2.9});
  }
  function halo(c, x, y, R, col, t, life) {                    // солнечный знак: два кольца с зубцами, вращаются навстречу
    c.paint(function (g, s) {
      var k = eo(s / .35), a = s > life - .4 ? (life - s) / .4 : Math.min(1, s / .1), j; g.translate(x, y); g.scale(1, .34); glow(g, 0, 0, R * 1.7 * k, col[0], .55 * a);
      [[1, .05, 1], [.78, .03, .8], [.4, .025, .7]].forEach(function (z) { [[3.4, .22, col[0]], [1, 1, c.pale ? col[0] : col[1]]].forEach(function (b) { g.strokeStyle = rgba(b[2], b[1] * z[2] * a); g.lineWidth = R * z[1] * b[0]; g.beginPath(); g.arc(0, 0, R * z[0] * k, -1.57, -1.57 + TAU * Math.min(1, s / .4)); g.stroke(); }); });
      g.fillStyle = rgba(c.pale ? col[0] : col[1], .9 * a); for (j = 0; j < 16; j++) { g.save(); g.rotate(j / 16 * TAU + s * .6); g.beginPath(); g.moveTo(R * .82 * k, -R * .035); g.lineTo(R * (j % 2 ? 1.22 : 1.5) * k, 0); g.lineTo(R * .82 * k, R * .035); g.fill(); g.restore(); } for (j = 0; j < 8; j++) { g.save(); g.rotate(j / 8 * TAU - s * .9); g.beginPath(); g.moveTo(R * .44 * k, -R * .05); g.lineTo(R * .72 * k, 0); g.lineTo(R * .44 * k, R * .05); g.fill(); g.restore(); }
    }, {wait: t, life: life, add: !c.pale});
  }
  N.radiate = function (c, o) {
    kit(c);
    var w = c.w, h = c.h, u = c.u, T = 1.6, moon = o.color === '#cfe4ff', col = moon ? ['#a8c8ff', '#ffffff'] : c.pale ? ['#c98a10', '#fff4c8'] : ['#ffd45a', '#fffbe6'], X = c.x = w * .5, base = c.piece(), P = cells(c, seeds(c, X, many(c, 1.5, 11, 24), 1.1)), i, dk = moon ? '#4a6aa8' : '#a06a08', smite = !!o.cracks, ring = !!o.orbit;
    c.sound(smite ? 'fin-smite' : moon ? 'fin-moon' : ring ? 'fin-spirits' : 'fin-radiate'); c.hitX = X;
    // свет приходит: столп, удар сверху, лунный луч или хоровод стражей
    if (smite) { c.slash([X + c.dir * u * 3, -u * 3, X + c.dir * u * .6, -u * 3.4, X - c.dir * u * .4, h + u * .5], {w: u * 1.1, dur: .14, col: col, wound: 0, side: -c.dir}); c.star(X, h * .5, u * 2.9, col, .06, .3); c.shock(X, h, u * 6, {t: .08, life: .6, ry: .2, col: col, w: u * .22}); c.sparks(X, h * .5, 50, {t: .06, v: u * 18, a: -Math.PI / 2, s: 1.4, col: col}); c.later(.06, function () { c.shakeList(9, .36, 0); }); }
    else if (ring) { c.star(X, h * .5, u * 1.6, col, 0, .26); c.orbit(7, {t: 0, life: T, r: u * .34, col: col, v: 1.1}); c.shock(X, h * .5, w * .56, {t: 0, life: .7, ry: Math.min(.4, (h + u) / w), col: col, w: u * .14}); for (i = 0; i < 6; i++) { var ox = w * r(.1, .9), ot = .24 + i * .2; c.star(ox, i % 2 ? 0 : h, u * 1, col, ot, .2); c.sparks(ox, i % 2 ? 0 : h, 9, {t: ot, v: u * 9, col: col}); } }
    else { c.star(X, h * .5, u * 1.9, col, 0, .28); c.sparks(X, h, 26, {t: .02, v: u * 13, a: -Math.PI / 2, s: 1.3, col: col}); }
    if (!ring) c.paint(function (g, s) {                      // столп: мягкие лучи внутри, пылинки в свете
      var a = Math.min(1, s / .06) * (s > T ? 1 - (s - T) / .5 : 1), W = (moon ? u * 1.5 : u * 1.3) * (1 + .5 * cl((s - .5) / .9)) * (1 + .03 * Math.sin(s * 30)), top = -u * 4.2, j;
      for (j = 0; j < 4; j++) { var q = W * [1.6, 1, .6, .22][j], cc = j > 1 && !c.pale ? col[1] : col[0], al = [.16, .3, .42, .85][j] * a, G = g.createLinearGradient(X - q, 0, X + q, 0); G.addColorStop(0, rgba(cc, 0)); G.addColorStop(.5, rgba(cc, al)); G.addColorStop(1, rgba(cc, 0)); g.fillStyle = G; g.beginPath(); g.moveTo(X - q * .55, top); g.lineTo(X + q * .55, top); g.lineTo(X + q, h + u * .2); g.lineTo(X - q, h + u * .2); g.closePath(); g.fill(); }
      glow(g, X, h, W * 2.6, col[0], .8 * a, .3);
    }, {life: T + .5, add: !c.pale});
    if (moon) c.paint(function (g, s) { var a = Math.min(1, s / .4) * (s > T ? 1 - (s - T) / .6 : 1), y = -u * 2.7, R = u * 1.05; glow(g, X, y, R * 2.4, col[0], .8 * a); g.fillStyle = rgba(c.pale ? '#7a94c4' : '#f4f8ff', a); g.beginPath(); g.arc(X, y, R, -2.2, 1.0 + 1.2); g.bezierCurveTo(X - R * .2, y + R * .3, X - R * .1, y - R * .5, X + R * Math.cos(-2.2), y + R * Math.sin(-2.2)); g.fill(); }, {life: T + .6}); else halo(c, X, -u * 1.25, u * 1.7, col, smite ? .16 : .3, T);
    c.later(.5, function () { c.shakeList(2, .3, 0); }); c.bloom(X, h * .5, u * 2.6, col[0], .5, .6);
    veins(c, P, X, h * .5, smite ? .08 : .5, T + .04, {w: u * (smite ? .1 : .075), col: col[0], dark: dk, run: smite ? .4 : .8, beat: .5}); shine(c, X, h * .5, u * 4.6, col, .5, T - .5, 15, true);
    c.anim(base, [{filter: 'none'}, {filter: moon ? 'brightness(1.5) saturate(.6)' : 'brightness(1.5) sepia(.5)'}], {delay: .4, dur: 1}); glaze(c, base, .5, 'linear-gradient(90deg,' + rgba(col[0], .12) + ',' + rgba(col[1], .72) + ' 50%,' + rgba(col[0], .12) + ')', 1); hideAt(c, base, T);
    for (i = 0; i < 6; i++) sheet(c, [[w * (i + .2) / 6, h * r(.2, .8)], [w * (i + .8) / 6, h * r(.2, .8)]], .7 + i * .13, .5, col, u * 1);
    parts(c, P, T, function (q, m, i, at, p) {               // строка становится светом: куски плавно всплывают и тают
      var k = (m[0] - X) / w, f = Math.abs(k); glaze(c, q, at, glass(c, col[1], moon ? '#7aa4ff' : c.pale ? '#e0a020' : '#ffb82a', 1.5), .02); rims(c, q, p, col[0], u * .13, at, 2);
      c.anim(q, [{transform: T3(0, 0, 0, 0), opacity: 1, easing: 'cubic-bezier(.1,.7,.3,1)'}, {transform: T3(k * u * 1.6, -u * r(.3, .9), r(-14, 14), r(10, 40)), opacity: 1, offset: .3, easing: 'ease-in-out'}, {transform: T3(k * u * 2.6, -u * r(1.4, 2.6), r(-40, 40), r(60, 160), .7), opacity: .8, offset: .7, easing: 'ease-in'}, {transform: T3(k * u * 3, -u * r(2.6, 4), r(-70, 70), r(140, 260), .2), opacity: 0}], {delay: at + f * .3, dur: r(1.7, 2.2), ease: 'linear'});
    });
    c.star(X, h * .5, u * 3.2, col, T - .02, .34); c.bloom(X, h * .5, u * 4, col[0], T - .02, .8); c.shock(X, h * .5, Math.min(w * .7, u * 7), {t: T, life: .8, ry: .4, col: col, w: u * .14}); feathers(c, c.by(7, 10, 14), T, col);
    c.later(T, function () { c.shakeList(4, .3, 0); dust(c, 60, c.pale ? ['#c98a10', dk] : [col[0], col[1], '#ffffff'], {g: -u * 1.1}); });
  };
  own(N.radiate, .02);

  /* ---------- сила ---------- */
  var FOR = ['#b070ff', '#f4e6ff'];
  // чёрная сфера с раскалённым кольцом: тёмная середина, кольцо проходит сзади и спереди
  function hole3(g, x, y, R, s, col, a, c) {
    var j; glow(g, x, y, R * 3.4, col[0], .6 * a); function disc(from, to, al) { [[.5, .16], [.22, .5], [.07, 1]].forEach(function (z, i) { for (j = 0; j < 3; j++) { var q = R * (1.5 + j * .42); g.strokeStyle = rgba(i === 2 && !c.pale ? col[1] : col[0], z[1] * al * a * (1 - j * .24)); g.lineWidth = R * z[0] * (1 - j * .2); g.beginPath(); g.ellipse(x, y, q, q * .3, -.16, from, to); g.stroke(); } }); }
    g.globalCompositeOperation = c.pale ? 'source-over' : 'lighter'; disc(Math.PI, TAU, .8); g.globalCompositeOperation = 'source-over'; var G = g.createRadialGradient(x, y, R * .3, x, y, R * 1.12); G.addColorStop(0, rgba('#06020e', a)); G.addColorStop(.84, rgba('#0a0416', a)); G.addColorStop(.93, rgba(col[1], .95 * a)); G.addColorStop(1, rgba(col[0], 0)); g.fillStyle = G; g.beginPath(); g.arc(x, y, R * 1.12, 0, 7); g.fill();
    g.globalCompositeOperation = c.pale ? 'source-over' : 'lighter'; disc(0, Math.PI, 1); for (j = 0; j < 5; j++) { var b = s * 7 + j / 5 * TAU, q = R * (1.5 + (j % 3) * .42); glow(g, x + Math.cos(b) * q, y + Math.sin(b) * q * .3 - Math.cos(b) * q * .16, R * .3, '#ffffff', .8 * a); } g.globalCompositeOperation = 'source-over';
  }
  // силовое поле: две стены чистой силы сходятся с боков, три толчка складывают строку гармошкой, последний схлопывает её в черту
  N.implode = function (c) {
    kit(c);
    var w = c.w, h = c.h, u = c.u, X = w * .5, Y = h * .5, T = 1.15, beats = [.24, .52, .8], K1 = [.76, .5, .27], base = c.piece(), n = Math.max(8, Math.min(18, Math.round(w / Math.max(20, u * .8)))), W = w / n, P = [], HX = [], i, j, HR = u * .24, SW = u * 1.5, SH = Math.min(h * .5 + u * .95, h * 1.6);
    c.sound('fin-implode'); c.hitX = X; hideAt(c, base, .05);
    function at0(s) { var k = 1, q; for (q = 0; q < 3; q++) if (s > beats[q]) k += (K1[q] - k) * eo((s - beats[q]) / .15); if (s > T) k *= 1 - cl((s - T) / .07) * .97; return k; }
    for (i = 0; i < n; i++) P.push([[i * W, 0], [(i + 1) * W, 0], [(i + 1) * W, h], [i * W, h]]);
    parts(c, P, .05, function (q, m, i, at, p) {               // складки: соседние полосы наклонены навстречу, стыки не расходятся
      var G = [], D = T + .07 - .05, t, k, d, e = i % 2; q.style.transformOrigin = px(i * W) + ' ' + px(Y);
      for (t = 0; t <= 42; t++) { k = at0(.05 + D * t / 42); d = Math.min(h * .62, W * .62 * Math.sqrt(1 - k * k)) * Math.min(1, k * 5); G.push({transform: 'matrix(' + k.toFixed(4) + ',' + ((e ? -1 : 1) * d / W).toFixed(4) + ',0,1,' + (X - w * k / 2 + i * W * k - i * W).toFixed(2) + ',' + ((e ? 1 : -1) * d / 2).toFixed(2) + ')'}); }
      glaze(c, q, .22, e ? 'linear-gradient(90deg,' + rgba(c.pale ? '#5a2aa0' : '#1c0a3a', .75) + ',' + rgba(c.pale ? '#a07ae0' : '#5a2ab0', .5) + ')' : 'linear-gradient(90deg,' + rgba('#ffffff', c.pale ? .5 : .42) + ',' + rgba('#b57bff', .4) + ')', .5); c.anim(q, G, {delay: at, dur: D, ease: 'linear'}); hideAt(c, q, T + .07);
    });
    for (i = -1; i * HR * 1.5 < SW + HR; i++) for (j = -Math.ceil(SH / HR / 1.732) - 1; j * HR * 1.732 < SH + HR; j++) HX.push([i * HR * 1.5, (j + (i & 1) * .5) * HR * 1.732]);
    c.paint(function (g, s) {
      var k = at0(s), inn = eo(s / .16), out = cl((s - T) / .22), a = inn * (1 - out), hit = 0, last = 9, q; for (q = 0; q < 3; q++) if (s > beats[q]) last = s - beats[q]; if (s > T) last = s - T; hit = Math.exp(-last * 7);
      [-1, 1].forEach(function (d) {
        var x = X + d * (w * k / 2 + u * .04 + (1 - inn) * u * 1.6 - out * u * .1), G; g.save(); g.translate(x, Y); g.scale(d, 1);
        g.beginPath(); g.moveTo(0, -SH); g.quadraticCurveTo(-u * .1, 0, 0, SH); g.lineTo(SW, SH * .82); g.quadraticCurveTo(SW * .94, 0, SW, -SH * .82); g.closePath(); g.save(); g.clip();
        G = g.createLinearGradient(0, 0, SW, 0); G.addColorStop(0, rgba(FOR[0], (.62 + .3 * hit) * a)); G.addColorStop(.35, rgba(FOR[0], .26 * a)); G.addColorStop(1, rgba(FOR[0], 0)); g.fillStyle = G; g.fillRect(-u, -SH, SW + u, SH * 2); g.lineWidth = Math.max(1, u * .03);
        HX.forEach(function (e) {                             // соты: от удара по ним бежит волна
          var r0 = Math.hypot(e[0], e[1]), wv = Math.exp(-Math.pow((r0 - last * u * 7) / (u * .5), 2)), al = (.34 * (1 - e[0] / SW) + .95 * wv * (1 - e[0] / SW)) * a, z; if (al < .02) return;
          g.beginPath(); for (z = 0; z < 6; z++) g[z ? 'lineTo' : 'moveTo'](e[0] + Math.cos(z * Math.PI / 3) * HR * .93, e[1] + Math.sin(z * Math.PI / 3) * HR * .93); g.closePath(); if (wv > .25) { g.fillStyle = rgba(FOR[1], .34 * wv * a); g.fill(); } g.strokeStyle = rgba(c.pale ? '#6a2ac0' : wv > .4 ? '#ffffff' : FOR[1], al); g.stroke();
        });
        g.restore(); g.lineCap = 'round'; [[.34, FOR[0], .5], [.13, FOR[1], .9], [.05, '#ffffff', 1]].forEach(function (z) { g.strokeStyle = rgba(c.pale && z[0] < .1 ? '#ffffff' : z[1], z[2] * a); g.lineWidth = u * z[0] * (1 + hit * .6); g.beginPath(); g.moveTo(0, -SH); g.quadraticCurveTo(-u * .1, 0, 0, SH); g.stroke(); }); g.restore();
      });
    }, {life: T + .22});
    beats.forEach(function (t, q) {
      c.later(t, function () { c.shakeList(3 + q * 2, .22, 0); });
      [-1, 1].forEach(function (d) { var x = X + d * w * (q ? K1[q - 1] : 1) / 2; c.bloom(x, Y, u * 1.7, FOR[0], t, .3); c.sparks(x, Y, 9 + q * 3, {t: t + .03, a: d > 0 ? Math.PI : 0, s: 1, v: u * 9, col: FOR, g: 0, life: .4}); facets(c, x, Y, 5 + q * 3, {t: t + .05, cols: ['#f3e8ff', '#b57bff', '#5a2ab0'], size: u * .1, v: u * 8}); });
    });
    c.star(X, Y, u * 2.8, FOR, T + .04, .28); c.bloom(X, Y, u * 3, FOR[0], T + .03, .5); c.slash([X, Y - u * 2, X, Y, X, Y + u * 2], {t: T, w: u * .24, dur: .07, col: FOR, wound: 0});
    [2.2, 3.6, 5.2].forEach(function (k, q) { c.hex(X, Y, Math.min(w * .6, u * k), FOR, T + .05 + q * .06, .5, q * .2); }); c.shock(X, Y, Math.min(w * .7, u * 6.5), {t: T + .06, life: .6, col: FOR, w: u * .16, ry: .5});
    c.later(T + .05, function () { c.shakeList(9, .4, 0); facets(c, X, Y, 60, {sx: u * .3, cols: ['#ffffff', '#d8b8ff', '#8a4ae0', '#3a1470'], size: u * .15, v: u * 15}); c.sparks(X, Y, 44, {v: u * 18, col: FOR, g: 0, life: .9, k: 2.6}); dust(c, 40, c.pale ? ['#6a2ac0', '#3a1470'] : [FOR[0], FOR[1], '#ffffff'], {x: X, sx: w * .3, g: 0}); });
  };
  own(N.implode, .02);

  /* ---------- психика ---------- */
  var PSY = ['#ff5ad0', '#5af0ff'];
  // мерцающая дуга мигрени: зубчатая лента из цветных отрезков растёт и дрожит
  function aura(c, x, y, R, t, life, a0) {
    c.paint(function (g, s) {
      var k = s / life, q = R * (.35 + .65 * eo(k)), a = Math.sin(Math.PI * Math.min(1, k * 1.08)), n = 26, i, z, span = 4.2, P; g.lineCap = 'butt'; g.lineJoin = 'miter';
      for (z = 0; z < 3; z++) { P = []; for (i = 0; i <= n; i++) { var b = a0 + span * i / n, m = q * (1 - z * .17) + (i % 2 ? 1 : -1) * R * .062; P.push([x + Math.cos(b) * m, y + Math.sin(b) * m * .66]); }
        for (i = 0; i < n; i++) { var f = Math.floor(s * 16), e = Math.sin(Math.PI * (i + .5) / n), cc = [c.pale ? '#8a1c70' : '#ffffff', PSY[0], PSY[1], c.pale ? '#1c1430' : '#ffe86a'][(i + z + f) % 4]; g.strokeStyle = rgba(cc, a * e * (1 - z * .2)); g.lineWidth = c.u * (.13 - z * .025); g.beginPath(); g.moveTo(P[i][0], P[i][1]); g.lineTo(P[i + 1][0], P[i + 1][1]); g.stroke(); } }
      glow(g, x, y, q * .9, PSY[0], .16 * a, .66);
    }, {wait: t, life: life, add: !c.pale});
  }
  N.crt = function (c) {
    kit(c);
    var w = c.w, h = c.h, u = c.u, beats = [.1, .55, .95, 1.25, 1.45, 1.6], T = 1.7, POP = 2.3, X = w * .5, base = c.piece(), G2 = [], i, ghosts = [['sepia(1) hue-rotate(255deg) saturate(6) brightness(1.2)', PSY[0], -1], ['sepia(1) hue-rotate(130deg) saturate(6) brightness(1.2)', PSY[1], 1]];
    c.sound('fin-crt'); c.hitX = X;
    // двойники строки: розовый и голубой отрываются всё дальше на каждый удар
    ghosts.forEach(function (z) { var q = c.piece(); q._crumbed = true; q.style.filter = z[0]; q.style.mixBlendMode = c.pale ? 'multiply' : 'screen'; glaze(c, q, .05, 'linear-gradient(90deg,' + rgba(z[1], .1) + ',' + rgba(z[1], .5) + ',' + rgba(z[1], .1) + ')'); G2.push(q); var F = [{transform: 'translate(0px,0px) scale(1,1)', opacity: .9, offset: 0}]; beats.forEach(function (b, k) { var am = z[2] * u * (.14 + k * .13); F.push({transform: 'translate(' + px(am * .1) + ',0px) scale(1,1)', opacity: .9, offset: b / T}, {transform: 'translate(' + px(am) + ',' + px(-am * (k % 2 ? .55 : -.5)) + ') scale(' + (1 + .02 * k) + ',' + (k % 3 === 2 ? -1 : 1.08) + ')', opacity: .95, offset: (b + .05) / T, easing: 'cubic-bezier(.2,.6,.3,1)'}); }); F.push({transform: 'translate(0px,0px) scale(1,1)', opacity: 1, offset: 1}); c.anim(q, F, {dur: T, ease: 'linear'}); hideAt(c, q, T); });
    beats.forEach(function (t, k) {
      var x = w * [.5, .26, .74, .4, .62, .5][k], R = u * (1.7 + k * .28); aura(c, x, h * .5, R, t, .75 - k * .05, r(0, 6)); if (k % 2) aura(c, w - x, h * .5, R * .8, t + .05, .6, r(0, 6)); c.bloom(x, h * .5, u * 1.5, PSY[k % 2], t, .3, .8); c.glitch(4 + k, {t: t, span: .16, cols: PSY}); c.later(t, function () { c.shakeList(2 + k, .14, 0); });
    });
    c.anim(base, beats.reduce(function (F, b, k) { F.push({transform: 'skewX(0deg)', filter: 'none', offset: b / T}, {transform: 'skewX(' + (k % 2 ? 7 : -7) + 'deg)', filter: 'hue-rotate(' + (k * 60 + 40) + 'deg) saturate(3)', offset: (b + .04) / T}); return F; }, [{transform: 'skewX(0deg)', filter: 'none', offset: 0}]).concat([{transform: 'skewX(0deg)', filter: 'none', offset: 1}]), {dur: T, ease: 'linear'}); hideAt(c, base, T);
    // сознание гаснет: строка сжимается в светящуюся линию, линия — в точку, точка лопается
    [[0, PSY[0], -1], [1, PSY[1], 1], [2, null, 0]].forEach(function (z) { var q = c.piece(); q._crumbed = true; showAt(c, q, T); if (z[1]) { q.style.filter = ghosts[z[0]][0]; q.style.mixBlendMode = c.pale ? 'multiply' : 'screen'; } glaze(c, q, T, 'linear-gradient(90deg,transparent,' + rgba(c.pale ? '#8a1c70' : '#ffffff', .9) + ' 50%,transparent)', .16); c.anim(q, [{transform: 'translate(0px,' + px(z[2] * u * .1) + ') scale(1,1)', opacity: 1, easing: 'cubic-bezier(.5,0,.2,1)'}, {transform: 'translate(0px,' + px(z[2] * u * .1) + ') scale(1.12,.05)', opacity: 1, offset: .3, easing: 'cubic-bezier(.7,0,.6,1)'}, {transform: 'translate(0px,0px) scale(.02,.04)', opacity: 1}], {delay: T, dur: POP - T, ease: 'linear'}); hideAt(c, q, POP); });
    c.paint(function (g, s) { var L = POP - T, k = s / L, W = w * .56 * (k < .3 ? 1 : 1 - Math.pow((k - .3) / .7, 1.6)), a = cl(k / .25), j; for (j = 0; j < 3; j++) { var b = [.36, .13, .045][j] * u, cc = [PSY[0], PSY[1], c.pale ? '#8a1c70' : '#ffffff'][j], G = g.createLinearGradient(X - W, 0, X + W, 0); G.addColorStop(0, rgba(cc, 0)); G.addColorStop(.5, rgba(cc, [.4, .8, 1][j] * a)); G.addColorStop(1, rgba(cc, 0)); g.fillStyle = G; g.beginPath(); g.moveTo(X - W, h * .5); g.quadraticCurveTo(X, h * .5 - b * 1.6, X + W, h * .5); g.quadraticCurveTo(X, h * .5 + b * 1.6, X - W, h * .5); g.fill(); } glow(g, X, h * .5, u * (.5 + k * .7), '#ffffff', a); glow(g, X, h * .5, u * (1.4 + k), PSY[0], .7 * a); }, {wait: T, life: POP - T, add: !c.pale});
    c.star(X, h * .5, u * 2.4, [PSY[0], '#ffffff'], POP, .3); c.star(X, h * .5, u * 1.6, [PSY[1], '#ffffff'], POP + .04, .28); c.bloom(X, h * .5, u * 3, PSY[0], POP, .5); c.shock(X, h * .5, u * 5, {t: POP, life: .6, ry: .6, col: [PSY[0], '#ffffff'], w: u * .14}); c.shock(X, h * .5, u * 3.8, {t: POP + .06, life: .6, ry: .6, col: [PSY[1], '#ffffff'], w: u * .12});
    c.later(POP, function () { c.shakeList(5, .3, 0); facets(c, X, h * .5, 50, {cols: ['#ffffff', PSY[0], '#7a1c9a'], size: u * .11, v: u * 14, g: u * 5, life: 1.5}); facets(c, X, h * .5, 40, {cols: ['#ffffff', PSY[1], '#1c5a9a'], size: u * .1, v: u * 12, g: u * 5, life: 1.5}); dust(c, 40, [PSY[0], PSY[1], '#ffffff'], {x: X, sx: w * .3, g: 0}); });
  };
  own(N.crt, .1);

  /* ---------- тишина ---------- */
  // «Слово силы: смерть» и скрытая атака: цвет уходит, кольцо затмения смыкается, строка молча становится прахом; sneak — сперва тонкий росчерк из темноты
  N.hush = function (c, o) {
    kit(c);
    var w = c.w, h = c.h, u = c.u, X = w * .5, T = 1.4, base = c.piece(), i, ds = c.dissolve('#ffffff', '#3a3a48'), sneak = !!o.sneak, d = c.dir;
    c.sound(sneak ? 'fin-sneak' : 'fin-hush'); c.hitX = X;
    c.paint(function (g, s) {                                 // темнота сходится к строке; сама строка остаётся видна
      g.beginPath(); g.rect(-w, -h - u * 6, w * 3, h * 3 + u * 12); g.rect(0, 0, w, h); g.clip('evenodd');
      var a = Math.min(1, s / .5) * (s > T + .5 ? 1 - (s - T - .5) / .9 : 1) * (c.pale ? .55 : .86), Q = w * .72, G = g.createRadialGradient(0, 0, 0, 0, 0, Q); G.addColorStop(0, rgba('#04040a', a)); G.addColorStop(.55, rgba('#04040a', .8 * a)); G.addColorStop(1, rgba('#04040a', 0)); g.translate(X, h * .5); g.scale(1, Math.min(1, (h * .5 + u * 2.4) / Q)); g.fillStyle = G; g.beginPath(); g.arc(0, 0, Q, 0, 7); g.fill();
    }, {life: T + 1.4});
    base.style.zIndex = 1; c.anim(base, [{filter: 'grayscale(0) brightness(1)'}, {filter: 'grayscale(1) brightness(1.5)'}], {dur: .5}); glaze(c, base, .2, 'linear-gradient(90deg,' + rgba('#20202c', .2) + ',' + rgba('#d8daf0', .3) + ' 50%,' + rgba('#20202c', .2) + ')', .9);
    if (sneak) { c.slash([X + d * w * .42, -u * .5, X, h * .5 - u * .3, X - d * w * .42, h + u * .4], {t: .1, dur: .1, w: u * .22, col: ['#c8d0e4', '#ffffff'], wound: 0, side: -d}); seam(c, line([X + d * w * .36, -u * .05], [X - d * w * .36, h + u * .05], 12), .16, T, {w: u * .08, col: '#d8322e', dark: '#8a1418', dur: .06, cool: .6}); c.drops(X, h * .5, 12, {t: .2, v: u * 5, a: Math.PI / 2, s: 1, size: u * .09}); }
    // затмение: тонкое кольцо света с короной сжимается до волоска
    c.paint(function (g, s) {
      var k = s / (T - .15), z = eo(cl(k * 1.1)), Rx = Math.min(w * .62, u * 8) * (1 - z) + u * 1.05 * z, Ry = (h * .5 + u * 1.9) * (1 - z) + u * 1.05 * z, a = Math.min(1, s / .25) * (k > .9 ? (1 - k) / .1 : 1), j; g.translate(X, h * .5 - u * .0);
      [[.5, .07], [.24, .16], [.09, .5], [.028, 1]].forEach(function (b, i) { g.strokeStyle = rgba(i === 3 ? '#ffffff' : '#c8ccec', b[1] * a); g.lineWidth = u * b[0]; g.beginPath(); g.ellipse(0, 0, Rx, Ry, 0, 0, 7); g.stroke(); });
      for (j = 0; j < 40; j++) { var b = j / 40 * TAU + s * .15, l = u * (.18 + .3 * Math.abs(Math.sin(j * 7.3 + s * 2))) * a; g.strokeStyle = rgba('#dfe2ff', .4 * a); g.lineWidth = u * .02; g.beginPath(); g.moveTo(Math.cos(b) * Rx, Math.sin(b) * Ry); g.lineTo(Math.cos(b) * (Rx + l), Math.sin(b) * (Ry + l)); g.stroke(); } glow(g, Math.cos(-.9) * Rx, Math.sin(-.9) * Ry, u * .8, '#ffffff', .95 * a);
    }, {wait: .12, life: T - .15, add: true});
    seam(c, line([0, h * .5], [w, h * .5], 26, h * .1), .85, T + .1, {w: u * .035, col: '#e8ebff', dark: '#3a3a48', dur: .4, even: true, beat: .3}); c.glint(X, h * .5, u * 2.6, ['#dfe2ff', '#ffffff'], T - .14, .4, 0);
    if (ds) { var gone = c.piece(); gone._crumbed = true; gone.firstChild.style.filter = 'grayscale(1) brightness(1.5)'; glaze(c, gone, 0, 'linear-gradient(90deg,' + rgba('#20202c', .2) + ',' + rgba('#d8daf0', .3) + ' 50%,' + rgba('#20202c', .2) + ')', .01); ds.apply(gone); ds.run(1.25, T); showAt(c, gone, T); hideAt(c, gone, T + 1.3); hideAt(c, base, T); } else c.anim(base, [{opacity: 1}, {opacity: 0}], {delay: T, dur: .9});
    for (i = 0; i < 130; i++) c.add({x: r(0, 1) * w, y: h * r(0, 1), vx: r(-1, 1) * u * .3, vy: r(-.4, .2) * u, k: .5, g: u * r(.5, 1.6), wob: u * .25, s: Math.max(1.4, u * r(.02, .055)), life: r(1.2, 2.4), wait: T + r(0, .9), color: pick(['#f0f0fa', '#b8b8c8', '#7a7a8c']), glow: i % 4 === 0, a: .9});
  };
  own(N.hush, .2);

  FX.FINKIT.hole3 = hole3; FX.FINKIT.flames = flames; FX.FINKIT.strike = strike;
})();
