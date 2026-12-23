/* Финалы добивания: заклинания, чудовища, окружение и дыхание (23.12.2026). Набор приёмов — FX.FINKIT (static/fx-finales-4.js), виды урона — fx-finales-5.js.
     pixels  — шквал: семь ударов светящихся кулаков, миг тишины, строку разрывает изнутри; «Распад» — толстый луч, строку уносит вверх квадратами света;
               винтовка на антиматерии — чёрная сфера с фиолетовой кромкой, строка аннигилирует в неё
     glass   — табурет разлетается досками, строка повисает на одном углу и падает; «Дребезги» — радужный хрусталь замирает в воздухе и звенит об пол
     bite    — три укуса огромной пасти, каждая уносит свой кусок строки
     squeeze — захват: две руки сжимают строку, она синеет, ломается и обмякает; сдавливание чудовищ — питон обвивает её кольцами, пока она не лопнет
     drag    — щупальца из тёмного омута обвивают строку и утаскивают её
     sink    — падение: ветер вверх, тень растёт, удар об пол с короной пыли; утопление — вода накрывает строку, она уходит на дно
     explode — огненный шар: клубящийся лепной взрыв
     crater  — «Метеоритный дождь»: горящие глыбы, лавовые воронки
     holes   — «Волшебная стрела»: три ленты света, раны соединяет созвездие; «Мистический заряд» — трескучие тёмные молнии
     rainbow — «Радужные брызги»: семь лучей, строка становится витражом, каждая полоса уходит по-своему
     bleed   — кровотечение: удары сердца всё реже, строка истекает и бледнеет
     breath  — дыхание чудовищ: вдох, струя своего вида урона, дальше его же финал */
(function () {
  'use strict';
  var FX = window.FX;
  if (!FX || !FX.FINKIT || !FX.FINKIT.hole3) return;
  var K = FX.FINKIT, N = FX.FINALS_NEXT, F = FX.FINALS, DMG = FX.DMG, C = DMG.C, M = DMG.math, r = M.r, pick = M.pick, cl = M.cl, eo = M.eo, ei = M.ei, rgba = M.rgba, TAU = Math.PI * 2;
  var kit = K.kit, parts = K.parts, glaze = K.glaze, glass = K.glass, rims = K.rims, fly = K.fly, fall = K.fall, T3 = K.T3, trail = K.trail, bez = K.bez, line = K.line, seam = K.seam, sheet = K.sheet, facets = K.facets, cells = K.cells, seeds = K.seeds, veins = K.veins,
    many = K.many, dust = K.dust, smoke = K.smoke, tremble = K.tremble, hideAt = K.hideAt, showAt = K.showAt, glow = K.glow, shine = K.shine, columns = K.columns, own = K.own, mix = K.mix, curtain = K.curtain, tween = K.tween, sgn = K.sgn, jolt = K.jolt, comet = K.comet, eio = K.eio,
    pierceMask = K.pierceMask, hole3 = K.hole3, strike = K.strike, STONE = K.STONE, WOOD = K.WOOD, GOLD = K.GOLD, BLOOD = K.BLOOD;
  function px(v) { return v.toFixed(1) + 'px'; }

  /* ---------- шквал, «Распад», антиматерия ---------- */
  var CHI = ['#ffb83a', '#fff6d0'], CHIFIST = ['#7a3a06', '#f09a22', '#ffd970', '#fffbe6'];
  // удар кулаком: прилетает на зрителя, вминает строку, гаснет; на строке остаётся вмятина с четырьмя костяшками, угли в ней разгораются к концу
  function fistHit(c, x, y, R, t, end, tilt, stay) {
    var m = DMG.fistImg(CHIFIST), IN = .07, hold = stay ? end - t : .2, K1 = [[-.7, -.2], [-.235, -.36], [.23, -.32], [.68, -.14]];
    c.dent(x, y, R * 1.15, t, end - t);
    c.paint(function (g, s) {                                 // след: ямки костяшек, светлый нижний край, жар внутри
      var a = Math.min(1, s / .05), left = end - t - s, hot = Math.max(cl(1 - s / .5), cl(1 - left / .7) * (.75 + .25 * Math.sin(s * 40)), .34); g.translate(x, y); g.rotate(tilt); g.scale(R, R);
      K1.forEach(function (k) { var D = g.createRadialGradient(k[0], k[1] - .04, .05, k[0], k[1], .3), b = c.pale ? .4 : 1; D.addColorStop(0, 'rgba(14,5,1,' + (.85 * a * b).toFixed(3) + ')'); D.addColorStop(.62, 'rgba(30,12,3,' + (.6 * a * b).toFixed(3) + ')'); D.addColorStop(1, 'rgba(30,12,3,0)'); g.fillStyle = D; g.beginPath(); g.ellipse(k[0], k[1], .25, .32, 0, 0, 7); g.fill(); glow(g, k[0], k[1] + .03, .42, CHI[0], .8 * hot * a); glow(g, k[0], k[1] + .03, .2, '#fff6d0', hot * a, 1.3); });
    }, {wait: t, life: end - t});
    c.paint(function (g, s) {
      var q = s - IN, z, a, i; g.translate(x, y); g.rotate(tilt);
      if (q < 0) { z = 1 + 1.9 * (1 - Math.pow(s / IN, 1.6)); a = cl(s / IN * 1.4); for (i = 2; i > 0; i--) { g.globalAlpha = a * .22; g.drawImage(m, -R * 1.25 * z * (1 + i * .22), -R * 1.25 * z * (1 + i * .22), R * 2.5 * z * (1 + i * .22), R * 2.5 * z * (1 + i * .22)); } g.globalAlpha = a; g.drawImage(m, -R * 1.25 * z, -R * 1.25 * z, R * 2.5 * z, R * 2.5 * z); return; }
      var p = Math.exp(-q * 20) * .22, out = cl((q - hold) / .22), sh = stay ? cl(1 - (end - t - q) / .5) * u1(q) : 0; a = 1 - out; z = 1 - .16 * out; if (!a) return;
      function u1(v) { return Math.sin(v * 90) * R * .035; }
      glow(g, 0, 0, R * (1.9 + (stay ? .5 * cl(1 - (end - t - q) / .6) : 0)), CHI[0], .5 * a); g.globalAlpha = a; g.drawImage(m, -R * 1.25 * z * (1 + p) + sh, -R * 1.25 * z * (1 - p), R * 2.5 * z * (1 + p), R * 2.5 * z * (1 - p));
    }, {wait: Math.max(0, t - IN), life: IN + hold + (stay ? 0 : .22)});
  }
  N.pixels = function (c, o) {
    kit(c); if (o.snd === 'disintegrate') return o.acc ? annihilate(c, o) : disintegrate(c, o);
    var w = c.w, h = c.h, u = c.u, T = 1.8, times = [.05, .19, .31, .46, .58, .72, .92], xs = [.2, .64, .38, .84, .26, .72, .5], base = c.piece(), P = cells(c, seeds(c, w * .5, many(c, 1.5, 11, 24), 1.15)), i;
    c.sound('fin-pixels'); c.hitX = w * xs[0];
    times.forEach(function (t, k) {
      var last = k === 6, x = w * (c.dir > 0 ? xs[k] : 1 - xs[k]), y = h * (last ? .5 : r(.32, .68)), R = u * (last ? 1.35 : .66 + k * .04);
      fistHit(c, x, y, R, t, T, (k % 2 ? 1 : -1) * (last ? 0 : r(.06, .3)), last); c.star(x, y, R * 1.7, CHI, t, .2); c.bloom(x, y, R * 1.7, CHI[0], t, .34); c.shock(x, y, R * 2.7, {t: t, life: .42, col: CHI, w: u * (last ? .2 : .1), ry: .7}); c.sparks(x, y, last ? 44 : 14, {t: t, v: u * (last ? 18 : 12), col: CHI, g: u * 7}); facets(c, x, y, last ? 22 : 7, {t: t, cols: GOLD, size: u * .1, v: u * 9});
      jolt(c, base, t, (k % 2 ? -1 : 1) * u * (last ? .3 : .14), (k % 3 - 1) * u * .1, .12); c.later(t, function () { c.shakeList(last ? 8 : 2 + k * .4, last ? .34 : .12, 0); });
    });
    // тишина: последний кулак ещё вдавлен, вмятины разгораются, свет собирается внутри — и строку разрывает
    veins(c, P, w * .5, h * .5, 1.05, T + .02, {w: u * .06, col: '#ffc84a', dark: '#a8700e', run: .6, beat: .4}); shine(c, w * .5, h * .5, u * 3.6, CHI, 1.05, T - 1.05, 14, true); for (i = 0; i < 6; i++) c.glint(w * (i + r(.2, .8)) / 6, h * r(.2, .8), u * .8, CHI, 1.1 + i * .1, .34);
    tremble(c, base, T, .4, 1.5); hideAt(c, base, T);
    c.star(w * .5, h * .5, u * 3, CHI, T - .01, .3); c.bloom(w * .5, h * .5, u * 3.4, CHI[0], T - .01, .5); c.shock(w * .5, h * .5, Math.min(w * .7, u * 7), {t: T, life: .6, col: CHI, w: u * .18, ry: .42});
    parts(c, P, T, function (q, m, i, at, p) { var k = (m[0] - w * .5) / w, f = Math.abs(k); glaze(c, q, at, glass(c, c.pale ? '#b8862a' : '#ffe0a0', c.pale ? '#6a4a14' : '#c8842a', 1.2)); rims(c, q, p, c.pale ? '#b3701e' : '#ffc84a', u * .12, at, 1.6); fly(c, q, at, {dx: (k < 0 ? -1 : 1) * u * (1.9 - f * 1.4) * r(.6, 1.3), up: (m[1] < h / 2 ? 1 : .4) * u * (2 - f * 1.6) * r(.6, 1.2), late: f * .12, rot: r(-90, 90), hang: .14}); });
    c.later(T, function () { c.shakeList(7, .4, 0); facets(c, w * .5, h * .5, 50, {sx: w * .3, cols: GOLD, size: u * .13, v: u * 11}); c.sparks(w * .5, h * .5, 40, {v: u * 17, col: CHI, g: u * 5, life: .9}); dust(c, 40, c.pale ? ['#b8862a', '#8a6018'] : ['#ffe08a', '#fff8dc', '#ffc84a']); });
  };
  own(N.pixels, .05);
  // толстый луч наискось сверху: сердцевина, оболочка, бегущие по ней утолщения
  function ray(c, X, Y, col, life, w0, dark) {
    var u = c.u, sx = X + (c.dir > 0 ? -1 : 1) * Math.min(c.w * .5, u * 5), sy = Y - u * 4.2, A = Math.atan2(Y - sy, X - sx), L = Math.hypot(X - sx, Y - sy);
    c.paint(function (g, s) {
      var a = Math.min(1, s / .03) * (s > life - .12 ? cl((life - s) / .12) : 1), l = L * eo(s / .06), j, i; g.translate(sx, sy); g.rotate(A);
      [[2.6, .12, col[0]], [1.5, .3, col[0]], [.9, .85, col[0]], [.42, 1, dark || (c.pale ? mix(col[0], '#000000', .4) : '#ffffff')]].forEach(function (z, k) {
        g.fillStyle = rgba(z[2], z[1] * a); g.beginPath(); for (j = 0; j <= 30; j++) { i = j / 30; g[j ? 'lineTo' : 'moveTo'](l * i, -w0 * z[0] * (.42 + .58 * i) * (1 + .16 * Math.sin(i * 22 - s * 60 + k)) * .5); } for (j = 30; j >= 0; j--) { i = j / 30; g.lineTo(l * i, w0 * z[0] * (.42 + .58 * i) * (1 + .16 * Math.sin(i * 22 - s * 60 + 2 + k)) * .5); } g.closePath(); g.fill();
      });
      for (j = 0; j < 5; j++) { i = (s * 5 + j / 5) % 1; if (i * L < l) glow(g, i * L, 0, w0 * 1.5, col[1], .8 * a); } if (s > .05) { glow(g, L, 0, w0 * 4.4, col[0], a); glow(g, L, 0, w0 * 1.8, '#ffffff', a); }
    }, {life: life, add: !dark && !c.pale});
  }
  // строка рассыпается сеткой светящихся квадратов от точки X к краям; mode: 'up' — уносит вверх, 'in' — втягивает в точку
  function squares(c, base, X, Y, t0, run, col, mode) {
    var w = c.w, h = c.h, u = c.u, far = Math.max(X, w - X), q = Math.max(5, u * .19), nx = Math.ceil(w / q), ny = Math.max(2, Math.ceil(h / q)), Q = [], i, j, pal = c.pale ? [mix(col[0], '#000000', .35), mix(col[0], '#000000', .15), mix(col[0], '#000000', .5)] : [col[0], col[1], mix(col[0], '#ffffff', .5), mix(col[0], '#103020', .3)];
    while (nx * ny > 460) { q *= 1.12; nx = Math.ceil(w / q); ny = Math.max(2, Math.ceil(h / q)); }
    for (i = 0; i < nx; i++) for (j = 0; j < ny; j++) { var x = (i + .5) * w / nx, y = (j + .5) * h / ny, d = Math.abs(x - X) / far; Q.push([x, y, run * d + r(-.03, .1), r(.75, 1.35), r(-1, 1), r(.7, 1.25), pick(pal), r(-5, 5)]); }
    tween(c, run, t0, function (k) { var R = far * k + 1, a = X - R, b = X + R; base.style.webkitMaskImage = base.style.maskImage = 'linear-gradient(to right,#000 ' + px(a - u * .3) + ',transparent ' + px(a) + ',transparent ' + px(b) + ',#000 ' + px(b + u * .3) + ')'; if (k >= 1) base.style.visibility = 'hidden'; });
    c.paint(function (g, s) {
      Q.forEach(function (p) {
        var z = (s - p[2]) / p[3], a, x, y, sz = q * p[5]; if (z < -.12 || z >= 1) return;
        if (z < 0) { g.globalAlpha = .75 * (1 + z / .12); g.fillStyle = col[1]; g.fillRect(p[0] - sz / 2, p[1] - sz / 2, sz, sz); return; }
        if (mode === 'in') { var e = z * z, b = Math.atan2(p[1] - Y, p[0] - X) + c.dir * e * 3.4, R0 = Math.hypot(p[0] - X, p[1] - Y) * (1 - e), up = Math.sin(z * Math.PI) * u * .7 * p[4]; x = X + Math.cos(b) * R0; y = Y + Math.sin(b) * R0 * .62 + up; a = Math.min(1, (1 - z) * 5); sz *= 1 - .75 * z; }
        else { x = p[0] + Math.sin(z * 4 + p[0] / u * 1.3) * u * .5 * z + p[4] * u * .5 * z; y = p[1] - u * (3.2 + p[4]) * Math.pow(z, 1.5); a = 1 - z * z; sz *= 1 - .7 * z; }
        g.save(); g.translate(x, y); g.rotate(p[7] * z); g.globalAlpha = a * .28; g.fillStyle = col[0]; g.fillRect(-sz * 1.1, -sz * 1.1, sz * 2.2, sz * 2.2); g.globalAlpha = a; g.fillStyle = p[6]; g.fillRect(-sz / 2, -sz / 2, sz, sz); g.restore();
      });
      var R = far * cl(s / run), o = s < run ? 1 : Math.max(0, 1 - (s - run) / .3); [-1, 1].forEach(function (k) { var ex = X + k * R; if (ex > -u && ex < w + u) { glow(g, ex, h * .5, u * 1.3, col[0], .85 * o); glow(g, ex, h * .5, u * .5, '#ffffff', .8 * o, 1.6); } });
    }, {wait: t0, life: run + 1.4, add: !c.pale});
  }
  function disintegrate(c, o) {
    var w = c.w, h = c.h, u = c.u, X = c.x, Y = h * .5, col = ['#5aff86', '#eafff0'], base = c.piece(), i;
    c.sound('fin-disintegrate'); c.hitX = X; ray(c, X, Y, col, .4, u * .42); c.star(X, Y, u * 2.3, col, .05, .3); c.bloom(X, Y, u * 3, col[0], .05, .7); c.shock(X, Y, u * 4, {t: .06, life: .5, col: col, w: u * .16, ry: .6}); c.sparks(X, Y, 40, {t: .05, v: u * 17, col: col, g: 0, life: .8}); c.later(.05, function () { c.shakeList(6, .36, 0); });
    glaze(c, base, .05, 'linear-gradient(90deg,' + rgba(col[0], .16) + ',' + rgba(col[1], .8) + ' ' + (X / w * 100).toFixed(0) + '%,' + rgba(col[0], .16) + ')', .25); squares(c, base, X, Y, .3, 1.45, col, 'up');
    c.paint(function (g, s) {                                 // лёгкие пряди праха поднимаются за кромкой
      for (i = 0; i < 12; i++) { var x0 = w * (i + .5) / 12, t = Math.abs(x0 - X) / Math.max(X, w - X) * 1.45, z = (s - t) / 1.1, p = [], j; if (z <= 0 || z >= 1) continue; for (j = 0; j <= 10; j++) { var e = Math.max(0, z - .5 * (1 - j / 10)); p.push([x0 + Math.sin(e * 5 + i * 2) * u * .5, h * .4 - e * u * 3.4]); } trail(g, p, u * .34, col[0], .3 * Math.sin(Math.PI * z)); trail(g, p, u * .09, c.pale ? '#1c7a3a' : col[1], .7 * Math.sin(Math.PI * z)); }
    }, {wait: .3, life: 2.7, add: !c.pale});
    dust(c, 30, c.pale ? ['#1c7a3a'] : col, {t: 1, g: -u * .3});
  }
  function annihilate(c, o) {
    var w = c.w, h = c.h, u = c.u, X = c.x = w * r(.44, .56), Y = h * .5, col = ['#8f6bff', '#efe8ff'], base = c.piece(), END = 2.05, i;
    c.sound('fin-antimatter'); c.hitX = X; ray(c, X, Y, ['#a58aff', '#f0e8ff'], .34, u * .26); c.star(X, Y, u * 2.8, col, .04, .28); c.bloom(X, Y, u * 3.4, col[0], .04, .6); c.shock(X, Y, Math.min(w * .6, u * 6), {t: .06, life: .55, col: col, w: u * .2, ry: .5}); c.sparks(X, Y, 44, {t: .05, v: u * 20, col: col, g: 0, life: .7, k: 2}); c.later(.05, function () { c.shakeList(9, .42, 0); });
    c.paint(function (g, s) { var a = s < .06 ? .7 : .7 * (1 - (s - .06) / .16); c.clipCard(g); g.fillStyle = rgba('#e8e0ff', Math.max(0, a)); g.fillRect(0, 0, w, h); }, {wait: .05, life: .22, add: !c.pale});
    glaze(c, base, .1, 'linear-gradient(90deg,' + rgba(col[0], .2) + ',' + rgba('#2a1470', .85) + ' ' + (X / w * 100).toFixed(0) + '%,' + rgba(col[0], .2) + ')', .3); squares(c, base, X, Y, .3, 1.25, col, 'in');
    for (i = 0; i < 12; i++) { var s0 = i % 2 ? 1 : -1, d = (.12 + i * .03) * w; c.bolt([[X, Y], [X + s0 * d * .5, Y + r(-1, 1) * u * .8], [X + s0 * d, h * r(0, 1)]], {t: .2 + i * .1, life: .18, w: u * .04, amp: u * .4, forks: 2, col: col}); }
    c.paint(function (g, s) { var R = u * (.95 * eo(s / .22) + .1 * Math.sin(s * 9)) * (s > END - .32 - .06 ? Math.max(.02, 1 - ei((s - END + .38) / .32) * 1) : 1); hole3(g, X, Y, R, s, col, Math.min(1, s / .05), c); }, {wait: .06, life: END - .06});
    c.glint(X, Y, u * 3.6, col, END - .04, .6, 0); c.bloom(X, Y, u * 2.2, col[0], END - .04, .6); c.shock(X, Y, u * 4.6, {t: END, life: .8, col: col, w: u * .08, ry: .5}); c.later(END, function () { c.sparks(X, Y, 36, {v: u * 9, col: col, g: 0, life: 1.1, k: 2}); dust(c, 26, c.pale ? ['#4a2ab8'] : col, {x: X, sx: w * .3, g: 0}); });
  }

  /* ---------- табурет, «Дребезги» ---------- */
  var PRISM = ['#ff9ad8', '#8ae4ff', '#b4ffbe', '#ffe88a', '#c8a4ff'];
  N.glass = function (c, o) {
    kit(c); if (o.snd === 'glass') return crystal(c);
    // табурет: доски во все стороны, строка срывается с одного края, качается на другом и падает
    var w = c.w, h = c.h, u = c.u, d = c.dir, HIT = .32, DROP = 1.4, X = w * (d > 0 ? .64 : .36), y = h * .4, q = c.piece(), B = [], i, A = Math.min(17, Math.atan2(u * 2, w * .8) * 57.3) * d, G = h + u * 2.3, col = ['#ffcf8a', '#fff4de'];
    q._crumbed = true; c.sound('fin-stool'); c.hitX = X; comet(c, [X + d * u * 2.2, -u * 1.4, X + d * u * 1.6, -u * 3.4, X, y], HIT - .2, .2, u * .5, ['#e8b878', '#fff2dc']);
    c.star(X, y, u * 2.2, col, HIT, .24); c.bloom(X, y, u * 2.2, col[0], HIT, .4); c.shock(X, y, u * 3.4, {t: HIT, life: .46, col: col, w: u * .16, ry: .65}); c.sparks(X, y, 26, {t: HIT, v: u * 14, col: col, g: u * 12}); facets(c, X, y, 40, {t: HIT, cols: WOOD, long: 3, size: u * .12, v: u * 13, a: -Math.PI / 2, s: 1.6}); c.dent(X, y, u * 1.1, HIT, 1); c.cracks(X, y, {n: 8, len: u * 1.7, t: HIT, life: .34, col: '#ffdca0', glow: '#ffb04a', w: u * .035}); c.later(HIT, function () { c.shakeList(7, .32, 0); });
    for (i = 0; i < 8; i++) { var a = -Math.PI / 2 + (i - 3.5) / 3.5 * 1.35; B.push([Math.cos(a) * u * r(5, 8), Math.sin(a) * u * r(6, 9.5), r(0, 6), r(-9, 9), i < 3 ? u * 1.05 : u * r(.7, 1.25), i < 3 ? u * .34 : u * .15]); }
    c.paint(function (g, s) {                                 // доски и ножки: светлая грань, волокна, тёмный торец
      B.forEach(function (b) { var k = (1 - Math.exp(-s * 1.7)) / 1.7, x = X + b[0] * k, yy = y + b[1] * k + u * 7 * s * s, L = b[4], W1 = b[5], fc = Math.cos(s * b[3] * .7 + b[2]), H1 = W1 * (.35 + .65 * Math.abs(fc)), al = s > 1.1 ? (1.5 - s) / .4 : 1; g.save(); g.translate(x, yy); g.rotate(b[2] + s * b[3]); g.globalAlpha = al; g.fillStyle = WOOD[2]; g.fillRect(-L / 2, -H1 / 2 + W1 * .16, L, H1); var Q = g.createLinearGradient(0, -H1 / 2, 0, H1 / 2); Q.addColorStop(0, WOOD[0]); Q.addColorStop(.3, WOOD[1]); Q.addColorStop(1, mix(WOOD[1], WOOD[2], .6)); g.fillStyle = Q; g.fillRect(-L / 2, -H1 / 2, L, H1); g.strokeStyle = rgba(WOOD[2], .6); g.lineWidth = Math.max(.7, u * .012); g.beginPath(); g.moveTo(-L * .45, -H1 * .08); g.lineTo(L * .3, -H1 * .12); g.moveTo(-L * .2, H1 * .2); g.lineTo(L * .46, H1 * .16); g.stroke(); g.restore(); });
    }, {wait: HIT, life: 1.5});
    q.style.transformOrigin = (d > 0 ? 0 : w) + 'px 0px'; glaze(c, q, HIT, glass(c, c.pale ? '#a8874e' : '#e8c892', c.pale ? '#5c4426' : '#8a6236', .95)); rims(c, q, [[0, 0], [w, 0], [w, h], [0, h]], '#ffb860', u * .07, HIT, 1.3);
    c.anim(q, [{transform: 'translate(0px,0px) rotate(0deg)', offset: 0, easing: 'cubic-bezier(.3,0,.5,1)'}, {transform: 'translate(0px,0px) rotate(' + A * 1.3 + 'deg)', offset: .2, easing: 'ease-in-out'}, {transform: 'translate(0px,0px) rotate(' + A * .74 + 'deg)', offset: .43, easing: 'ease-in-out'}, {transform: 'translate(0px,0px) rotate(' + A * 1.14 + 'deg)', offset: .66, easing: 'ease-in-out'}, {transform: 'translate(0px,0px) rotate(' + A * .94 + 'deg)', offset: .86, easing: 'ease-in-out'}, {transform: 'translate(0px,0px) rotate(' + A * 1.02 + 'deg)', offset: 1}], {delay: HIT, dur: DROP - .24 - HIT, ease: 'linear'});
    [HIT + .3, .92].forEach(function (t) { c.sparks(d > 0 ? 2 : w - 2, 2, 6, {t: t, v: u * 5, col: col, g: u * 10}); c.glint(d > 0 ? 3 : w - 3, 3, u * .7, col, t, .3); });
    c.later(DROP - .24, function () { c.sparks(d > 0 ? 2 : w - 2, 2, 14, {v: u * 8, col: col, g: u * 10}); c.anim(q, [{transform: 'translate(0px,0px) rotate(' + A * 1.02 + 'deg)', easing: 'cubic-bezier(.5,0,1,.6)'}, {transform: 'translate(' + px(-d * u * .2) + ',' + px(G - h) + ') rotate(' + A * .12 + 'deg)'}], {dur: .24, ease: 'linear'}); }); hideAt(c, q, DROP);
    parts(c, columns(c, many(c, .8, 5, 12), .6, .2), DROP, function (q, m, i, at, p) { var o0 = G - h, up = r(.5, 1.5) * u, dx = r(-.8, .8) * u; glaze(c, q, at, glass(c, c.pale ? '#a8874e' : '#e8c892', c.pale ? '#5c4426' : '#8a6236', 1.05), .02); c.anim(q, [{transform: T3(0, o0, 0, 0), opacity: 1, easing: 'cubic-bezier(.1,.7,.4,1)'}, {transform: T3(dx * .5, o0 - up, r(-24, 24), r(-30, 30)), opacity: 1, offset: .3, easing: 'cubic-bezier(.5,0,.9,.6)'}, {transform: T3(dx, o0 + u * .2, r(-70, 70), r(60, 90)), opacity: 1, offset: .68}, {transform: T3(dx * 1.1, o0 + u * .25, r(-70, 70), 80), opacity: 0}], {delay: at, dur: r(1.1, 1.4), ease: 'linear'}); });
    c.later(DROP, function () { c.shakeList(6, .3, 0); c.shock(w * .5, G, w * .56, {life: .6, ry: .1, col: col, w: u * .14}); facets(c, w * .5, G, 40, {sx: w * .45, cols: WOOD, size: u * .12, v: u * 8, a: -Math.PI / 2, s: 1, long: 2}); smoke(c, 12, {sx: w * .45, y: G, rgb: '224,194,150', al: .28}); dust(c, 26, c.pale ? ['#a8874e'] : ['#ffdca0', '#fff4de']); });
  };
  own(N.glass, .32);
  function crystal(c) {
    var w = c.w, h = c.h, u = c.u, X = w * .5, Y = h * .5, T = 1.05, FL = 2.28, G = h + u * 2.7, base = c.piece(), P = cells(c, seeds(c, X, many(c, 1.7, 12, 28), 1.05)), i, col = ['#a8e4ff', '#ffffff'];
    c.sound('fin-glass'); c.hitX = X; c.star(X, Y, u * 1.3, col, .02, .24);
    c.paint(function (g, s) {                                 // звон: дрожащие кольца сходятся к строке всё чаще и тоньше
      var j, i, k; for (j = 0; j < 7; j++) { k = (s * (1.1 + s * .7) + j / 7) % 1; var q = 1 - k, a = Math.sin(Math.PI * k) * Math.min(1, s / .15), cc = PRISM[j % 5]; [[.16, .2], [.04, .95]].forEach(function (b) { g.strokeStyle = rgba(c.pale ? mix(cc, '#203060', .5) : cc, b[1] * a); g.lineWidth = u * b[0] * (1.2 - .6 * k); g.beginPath(); for (i = 0; i <= 72; i++) { var e = i / 72 * TAU, m = 1 + .035 * Math.sin(e * 16 + s * 50) * (1 + s); g[i ? 'lineTo' : 'moveTo'](X + Math.cos(e) * (w * .1 + w * .56 * q) * m, Y + Math.sin(e) * (h * .2 + (h * .3 + u * 1.7) * q) * m); } g.closePath(); g.stroke(); }); }
    }, {life: T, add: !c.pale});
    glaze(c, base, 0, 'linear-gradient(100deg,' + PRISM.concat(PRISM).map(function (z, i) { return rgba(i % 2 ? '#ffffff' : z, i % 2 ? .3 : .55); }).join(',') + ')', .7); tremble(c, base, T, .9, 1.1); veins(c, P, X, Y, .42, T + .02, {w: u * .05, col: '#e8f6ff', dark: '#3f78b0', run: .5, beat: .3}); shine(c, X, Y, u * 3, col, .5, T - .5, 13, true); hideAt(c, base, T);
    c.star(X, Y, u * 3, col, T - .01, .28); c.bloom(X, Y, u * 3.4, col[0], T - .01, .5); PRISM.forEach(function (z, i) { c.shock(X, Y, Math.min(w * .7, u * 7) * (1 - i * .07), {t: T + i * .03, life: .6, col: [z, '#ffffff'], w: u * .09, ry: .44}); });
    parts(c, P, T, function (q, m, i, at, p) {               // осколки вылетают, замирают в воздухе, медленно поворачиваясь, и разом падают на пол
      var k = (m[0] - X) / w, f = Math.abs(k), z = PRISM[i % 5], X1 = (k < 0 ? -1 : 1) * u * (2.2 - f * 1.6) * r(.5, 1.2), Y1 = (m[1] - Y) * r(1, 2.4) - u * r(-.3, 1.5), a = r(-60, 60), b = r(-50, 50), dur = FL - T + .25, z1 = (1.78 - T + r(-.05, .08)) / dur, z2 = Math.min(.97, (FL - T + r(-.05, .1)) / dur);
      glaze(c, q, at, glass(c, c.pale ? mix(z, '#203060', .35) : z, c.pale ? '#4a6a9c' : '#7ac0ff', 1.4), .02); rims(c, q, p, c.pale ? '#3f78b0' : '#ffffff', u * .08, at, 2);
      c.anim(q, [{transform: T3(0, 0, 0, 0), opacity: 1, offset: 0, easing: 'cubic-bezier(.02,.9,.2,1)'}, {transform: T3(X1, Y1, a, b), opacity: 1, offset: .2, easing: 'linear'}, {transform: T3(X1 * 1.12, Y1 - u * .1, a * 1.5, b * 1.9), opacity: 1, offset: z1, easing: 'cubic-bezier(.6,0,1,.7)'}, {transform: T3(X1 * 1.15, G - m[1], a * 2, b * 3), opacity: 1, offset: z2}, {transform: T3(X1 * 1.15, G - m[1], a * 2, b * 3), opacity: 0, offset: Math.min(1, z2 + .02)}, {transform: T3(X1 * 1.15, G - m[1], a * 2, b * 3), opacity: 0, offset: 1}], {delay: at, dur: dur, ease: 'linear'});
      c.glint(m[0] + X1, m[1] + Y1, u * r(.5, 1), [z, '#ffffff'], at + r(.2, .7), .34); facets(c, m[0] + X1 * 1.15, G, 5, {t: at + z2 * dur, cols: ['#ffffff', z, '#7ac0ff'], size: u * .1, v: u * 7, a: -Math.PI / 2, s: 1.1, life: .9});
    });
    c.later(T, function () { c.shakeList(7, .36, 0); facets(c, X, Y, 60, {sx: w * .3, cols: ['#ffffff'].concat(PRISM), size: u * .1, v: u * 13, life: 1.5, long: 1.6}); dust(c, 50, c.pale ? ['#3f78b0', '#8a5ab0'] : PRISM.concat(['#ffffff']), {g: 0}); });
    c.later(FL, function () { c.shakeList(3, .2, 0); c.shock(X, G, w * .5, {life: .6, ry: .1, col: col, w: u * .08}); for (i = 0; i < 7; i++) c.star(w * (i + r(.2, .8)) / 7, G, u * r(.4, .8), [PRISM[i % 5], '#ffffff'], i * .02, .16); });
  }

  /* ---------- пасть ---------- */
  // ряд клыков с десной: up — верхний (зубы вниз), иначе нижний; gap — раствор, S1 — ширина пасти
  function teeth(g, S1, up, c) {
    var n = 7, j, L = [.62, 1, .7, .56, .7, 1, .62], u = c.u, G; g.save(); if (!up) g.scale(1, -1);
    function arch(k) { return -Math.sin(Math.PI * k) * S1 * .13; }
    G = g.createLinearGradient(0, -S1 * .4, 0, S1 * .06); G.addColorStop(0, 'rgba(24,4,10,0)'); G.addColorStop(.4, 'rgba(58,8,20,.82)'); G.addColorStop(.75, '#8a1828'); G.addColorStop(1, '#d8485a'); g.fillStyle = G; g.beginPath(); g.moveTo(-S1 * .54, S1 * .03); for (j = 0; j <= 14; j++) g.lineTo(S1 * (j / 14 - .5), arch(j / 14) + S1 * .035); g.lineTo(S1 * .54, S1 * .03); g.quadraticCurveTo(S1 * .5, -S1 * .36, 0, -S1 * .42); g.quadraticCurveTo(-S1 * .5, -S1 * .36, -S1 * .54, S1 * .03); g.fill();
    g.strokeStyle = 'rgba(255,190,190,.55)'; g.lineWidth = Math.max(1, S1 * .012); g.beginPath(); for (j = 1; j < 14; j++) g[j > 1 ? 'lineTo' : 'moveTo'](S1 * (j / 14 - .5), arch(j / 14) - S1 * .03); g.stroke();
    for (j = 0; j < n; j++) { var x = S1 * ((j + .5) / n - .5), b = S1 * .078, l = S1 * .3 * L[j], y = arch((j + .5) / n), t = x * .16; G = g.createLinearGradient(x - b, 0, x + b, 0); G.addColorStop(0, '#a89468'); G.addColorStop(.3, '#fffbea'); G.addColorStop(.62, '#f0e0b4'); G.addColorStop(1, '#8a744a'); g.fillStyle = G; g.beginPath(); g.moveTo(x - b, y); g.quadraticCurveTo(x - b * .7 - t * .3, y + l * .6, x - t, y + l); g.quadraticCurveTo(x + b * .9 - t * .3, y + l * .55, x + b, y); g.quadraticCurveTo(x, y - b * .5, x - b, y); g.fill(); }
    g.restore();
  }
  N.bite = function (c) {
    kit(c);
    var w = c.w, h = c.h, u = c.u, d = c.dir, times = [.26, .68, 1.1], END = 1.5, cut = [0, .32, .6, .7, 1], zone = [3, 0, 1], E, P = [], i, j, base;
    c.sound('fin-bite'); if (d < 0) { cut = [0, .3, .4, .68, 1]; zone = [0, 3, 2]; } c.hitX = w * (cut[zone[0]] + cut[zone[0] + 1]) / 2;
    E = cut.map(function (k) { if (k === 0 || k === 1) return [[w * k, 0], [w * k, h]]; var p = []; for (j = 0; j <= 6; j++) p.push([w * k + (j % 2 ? 1 : -1) * u * .13 + r(-.03, .03) * u, h * j / 6]); return p; }); for (i = 0; i < 4; i++) P.push(E[i].concat(E[i + 1].slice().reverse()));
    var order = [zone[0], zone[1], zone[2]], left = [0, 1, 2, 3].filter(function (k) { return order.indexOf(k) < 0; })[0], pieces = [];
    parts(c, P, 0, function (q, m, i, at, p) {
      pieces[i] = q; var k = order.indexOf(i), tb = k < 0 ? END : times[k], F = [{transform: T3(0, 0, 0, 0), opacity: 1, offset: 0}], dur = tb + (k < 0 ? 1.5 : .62), sq = Math.min(1, (w * (cut[i + 1] - cut[i]) * .72) / h); times.forEach(function (t, z) { if (t >= tb) return; var s = i < order[z] ? 1 : -1; F.push({transform: T3(0, 0, 0, 0), offset: t / dur}, {transform: T3(s * u * .26, u * .16, s * 5, 0), offset: (t + .05) / dur, easing: 'cubic-bezier(.2,.7,.3,1)'}, {transform: T3(0, u * .05, s * 1.2, 0), offset: (t + .22) / dur}); }); F.push({transform: T3(0, 0, 0, 0), opacity: 1, offset: tb / dur});
      glaze(c, q, k < 0 ? times[0] : Math.max(.01, tb - .02), glass(c, c.pale ? '#b8524a' : '#ffb0a0', c.pale ? '#5e1014' : '#a02a30', 1), .06); rims(c, q, p, c.pale ? '#a3141c' : '#ff5a4a', u * .1, k === 0 ? tb : times[0], 2);
      if (k < 0) F.push({transform: T3(d * u * .1, u * .2, -d * 14, 0), opacity: 1, offset: (tb + .16) / dur, easing: 'cubic-bezier(.5,0,.9,.6)'}, {transform: T3(d * u * .5, u * 3.4, -d * 80, 60), opacity: 0, offset: 1});
      else { q.style.zIndex = 1; F.push({transform: T3(0, u * .1, 0, 0, .94 * sq), opacity: 1, offset: (tb + .06) / dur, easing: 'cubic-bezier(.5,0,.8,.5)'}, {transform: T3(u * .16, -u * .3, 7, 0, .9 * sq), opacity: 1, offset: (tb + .16) / dur}, {transform: T3(-u * .16, -u * .8, -8, 0, .84 * sq), opacity: 1, offset: (tb + .28) / dur}, {transform: T3(0, -u * 3.2, 5, 0, .5 * sq), opacity: 0, offset: 1}); }
      c.anim(q, F, {dur: dur, ease: 'linear'});
    });
    times.forEach(function (t, k) {
      var z = zone[k], x = w * (cut[z] + cut[z + 1]) / 2, S1 = Math.min(w * (cut[z + 1] - cut[z]) * 1.12, u * 3.1), y = h * .5;
      c.paint(function (g, s) {                               // пасть распахнута — захлопнулась — мотает головой и уносит кусок
        var e = s / .2, close = s < .2 ? 1 - Math.pow(e, 3) : 0, a = Math.min(1, s / .08) * (s > .56 ? Math.max(0, 1 - (s - .56) / .26) : 1), up = s < .26 ? 0 : ei((s - .26) / .56) * u * 3.4, sway = s > .24 ? Math.sin((s - .24) * 26) * u * .16 * (1 - cl((s - .5) / .2)) : 0, open = u * (.05 + 1.7 * close); g.globalAlpha = a; g.translate(x + sway, y - up); g.rotate(sway / u * .5);
        glow(g, 0, 0, S1 * .8, '#c81c2a', .5 * a, .7); g.save(); g.translate(0, -open - h * .3); teeth(g, S1, true, c); g.restore(); g.save(); g.translate(0, open + h * .3); teeth(g, S1, false, c); g.restore();
      }, {wait: t - .2, life: .82});
      c.star(x, y, u * 1.6, ['#ff5a4a', '#fff0e8'], t, .2); c.bloom(x, y, u * 2, '#ff3a30', t, .34); c.drops(x, y, 30, {t: t, v: u * 12, size: u * .13}); facets(c, x, y, 20, {t: t, cols: BLOOD, size: u * .12, v: u * 10}); c.sparks(x, y, 12, {t: t, v: u * 12, col: ['#ffb0a0', '#ffffff']}); c.later(t, function () { c.shakeList(5 + k * 2, .26, 0); });
      c.drips(5, {t: t + .15, x: x, sx: S1 * .5, y: h * .5, len: u * 1.4, w: u * .07, life: 1, col: ['#c81c2a', '#ff8a8a']});
    });
    c.later(END, function () { facets(c, w * (cut[left] + cut[left + 1]) / 2, h, 14, {cols: BLOOD, size: u * .1, v: u * 5}); dust(c, 26, c.pale ? ['#a3141c'] : ['#ff8a7a', '#ff4a3a', '#ffe0d8']); });
  };
  own(N.bite, .26);

  /* ---------- удушение ---------- */
  // строка в тисках: перетяжки X сжимаются рывками times до глубины D, края раздуваются; ведёт её до T. Столбцы — трапеции, поэтому силуэт гладкий
  function pinch(c, X, sg, times, D, T, look) {
    var w = c.w, h = c.h, n = Math.min(c.pale || w < 520 ? 14 : 18, Math.max(9, Math.round(w / Math.max(14, sg * .55)))), P = [], i;
    function near(x) { return Math.min(1, X.reduce(function (a, q) { return a + Math.exp(-Math.pow((x - q) / sg, 2)); }, 0)); }
    function F(x, k) { var g = near(x); return k < 0 ? 1 : 1 - D[k] * g + (1 - g) * .07 * (k + 1); }
    function clip(a, b, k) { var v = [F(a, k), F((a + b) / 2, k), F(b, k)], s = Math.max(v[0], v[1], v[2]), y = v.map(function (z) { return h / 2 * (1 - z / s); }); return {s: s, p: K.polyCss([[a, y[0]], [(a + b) / 2, y[1]], [b, y[2]], [b, h - y[2]], [(a + b) / 2, h - y[1]], [a, h - y[0]]])}; }
    for (i = 0; i < n; i++) P.push([[w * i / n, 0], [w * (i + .5) / n, 0], [w * (i + 1) / n, 0], [w * (i + 1) / n, h], [w * (i + .5) / n, h], [w * i / n, h]]);
    parts(c, P, .05, function (q, m, i, at, p) {
      var a = Math.max(0, w * i / n - .6), b = Math.min(w, w * (i + 1) / n + .6), dur = T - .05, prev = clip(a, b, -1), G = [{transform: 'scale(1,1)', clipPath: prev.p, offset: 0}]; q.style.transformOrigin = m[0].toFixed(1) + 'px ' + (h / 2).toFixed(1) + 'px';
      times.forEach(function (t, k) { var z = (t - .05) / dur, e = clip(a, b, k); G.push({transform: 'scale(1,' + prev.s.toFixed(3) + ')', clipPath: prev.p, offset: z, easing: 'cubic-bezier(.1,.8,.3,1)'}, {transform: 'scale(1,' + (e.s * .97).toFixed(3) + ')', clipPath: e.p, offset: z + .05, easing: 'ease-in-out'}, {transform: 'scale(1,' + e.s.toFixed(3) + ')', clipPath: e.p, offset: z + .12}); prev = e; });
      G.push({transform: 'scale(1,' + prev.s.toFixed(3) + ')', clipPath: prev.p, offset: 1}); look(q, m, p, near(m[0])); c.anim(q, G, {delay: at, dur: dur, ease: 'linear'}); tremble(c, q, T, .5, 1); hideAt(c, q, T);
    });
    // половина высоты перетяжки в миг s
    return {near: near, half: function (s) { var v = 1, k; for (k = 0; k < times.length; k++) if (s > times[k]) v += ((1 - D[k]) - v) * eo((s - times[k]) / .09); return h / 2 * v; }, edge: function (x) { return h / 2 * F(x, times.length - 1); }};
  }
  var gripHand = DMG.gripHand, forearm = DMG.forearm;
  // захват: две руки берут строку за горло, трижды сжимают — она синеет — и сворачивают; половины обмякают и падают
  function choke(c) {
    var w = c.w, h = c.h, u = c.u, X = w * .5, Y = h * .5, times = [.14, .46, .8], T = 1.45, R = Math.min(u * .86, w * .13), D = [Math.max(.3, 1 - 1.4 * R / h), Math.max(.52, 1 - R / h), Math.max(.68, 1 - .72 * R / h)], base = c.piece(), col = ['#ff9a5a', '#fff0dc'], air = ['#7a6ad8', '#e4deff'], Z = pinch(c, [X], R * 1.7, times, D, T, function (q, m, p, near) { glaze(c, q, .2, glass(c, c.pale ? '#7a6ad8' : '#8f84f0', c.pale ? '#3a2a78' : '#2c1e66', .3 + .75 * near), 1); });
    c.sound('fin-grapple'); c.hitX = X; hideAt(c, base, .05);
    c.paint(function (g, s) {
      var k = cl(s / .14), out = cl((s - T - .06) / .26), a = Math.min(1, k * 1.6) * (1 - out), H = Math.min(Z.half(s), R * (k < 1 ? .72 : 1)), up = (1 - ei(k)) * u * 2.2 + out * u * .9, pull = s > .14 ? Math.max.apply(null, times.map(function (t) { return s > t ? Math.exp(-(s - t) * 11) : 0; })) : 0, tw = eo((s - T) / .07) * .5 * (s > T ? 1 : 0), sh = s > 1 && s < T ? Math.sin(s * 95) * R * .03 * cl((s - 1) / .3) : 0; if (a <= 0) return;
      [-1, 1].forEach(function (d) { var x = X + d * (R * (1.02 - .05 * pull) + (1 - k) * u * 1.1 + out * u * .7) + sh, y = Y - up; g.save(); g.beginPath(); g.rect(-w, -h * 9, w * 3, h * 9 + Y - H * .8 - up); g.clip(); forearm(g, x + d * R * .1, y - H - R * .2, R, d, a); g.restore(); });
      [-1, 1].forEach(function (d) { var x = X + d * (R * (1.02 - .05 * pull) + (1 - k) * u * 1.1 + out * u * .7) + sh; gripHand(g, x, Y - up, R * (1 + .05 * pull), H + (1 - k) * u * .3 + out * u * .3, d, a, d * tw); });
    }, {life: T + .34});
    times.forEach(function (t, k) {
      c.later(t, function () { c.shakeList(3 + k * 2, .24, 0); }); c.bloom(X, Y, R * (2 + k * .5), k ? air[0] : col[0], t, .3, .6);
      [-1, 1].forEach(function (d) { c.sparks(X + d * R * 2, Y, 5 + k * 3, {t: t, v: u * 9, a: d > 0 ? 0 : Math.PI, s: 1, col: k ? air : col, g: u * 7}); facets(c, X + d * R * 2, Y, 5 + k * 4, {t: t, cols: ['#d8d0ff', '#7a6ad8', '#3a2a78'], size: u * .1, v: u * 8}); });
    });
    var FO = []; [-1, 1].forEach(function (d) { for (var j = 0; j < 5; j++) FO.push([d, j / 4 * 2 - 1, r(.7, 1.3), r(-.12, .12)]); });
    c.paint(function (g, s) {                                 // ткань собирается складками к рукам, с каждым рывком дальше
      var L = 0, H = Z.half(s), a = Math.min(1, s / .1); times.forEach(function (t, k) { L += eo((s - t) / .12) * [.8, .8, 1][k]; }); 
      FO.forEach(function (f) { var x0 = X + f[0] * R * 1.86, y0 = Y + f[1] * H * .74, x1 = x0 + f[0] * u * L * f[2] * .8, y1 = Y + (f[1] + f[3]) * h * .42, mx = (x0 + x1) / 2, my = y0 + (y1 - y0) * .3, t = u * .075; [[1, 'rgba(8,4,26,' + ((c.pale ? .3 : .5) * a).toFixed(3) + ')', 0], [.45, rgba(c.pale ? '#ffffff' : '#a89cf8', .5 * a), -.05]].forEach(function (z) { var q = u * z[2]; g.fillStyle = z[1]; g.beginPath(); g.moveTo(x0, y0 - t * z[0] + q); g.quadraticCurveTo(mx, my - t * z[0] + q, x1, y1 + q); g.quadraticCurveTo(mx, my + t * z[0] + q, x0, y0 + t * z[0] + q); g.fill(); }); });
    }, {wait: times[0], life: T - times[0]});
    // хруст: строку сворачивает посередине, половины повисают и валятся
    c.star(X, Y, u * 2.3, col, T - .01, .22); c.bloom(X, Y, u * 2.4, air[0], T - .01, .44); c.shock(X, Y, Math.min(w * .55, u * 5), {t: T, life: .55, col: air, w: u * .14, ry: .42});
    function side(s) { var A = [], B = [], j, m = 12, x, e; for (j = 0; j <= m; j++) { x = s < 0 ? X * j / m : w - (w - X) * j / m; e = Math.min(h / 2, Z.edge(x)); if (j === m) x -= s * u * .06; A.push([x + (j === m ? r(-.1, .1) * u : 0), Y - e]); B.unshift([x + (j === m ? r(-.1, .1) * u : 0), Y + e]); } A.push([X + s * u * .22, Y - Z.edge(X) * .3], [X - s * u * .05, Y + Z.edge(X) * .2]); return A.concat(B); }
    parts(c, [side(-1), side(1)], T, function (q, m, i, at, p) {
      var s = i ? 1 : -1, W1 = w * .5, a1 = Math.min(26, Math.atan2(u * 1.5, W1) * 57.3); q.style.transformOrigin = (i ? w - W1 * .12 : W1 * .12).toFixed(0) + 'px ' + (h * .3).toFixed(0) + 'px';
      glaze(c, q, at, glass(c, c.pale ? '#8a7cd8' : '#a89cf8', c.pale ? '#3a2a78' : '#3a2a80', 1), .02); rims(c, q, p, air[0], u * .1, at, 1.5);
      c.anim(q, [{transform: T3(0, 0, 0, 0), opacity: 1, easing: 'cubic-bezier(.1,.8,.3,1)'}, {transform: T3(s * u * .22, -u * .12, s * a1 * .3, 0), opacity: 1, offset: .08, easing: 'cubic-bezier(.4,0,.6,1)'}, {transform: T3(s * u * .3, u * .1, -s * a1 * 1.15, 0), opacity: 1, offset: .3, easing: 'ease-in-out'}, {transform: T3(s * u * .3, u * .12, -s * a1 * .85, 0), opacity: 1, offset: .44, easing: 'cubic-bezier(.6,0,.9,.6)'}, {transform: T3(s * u * .6, u * 3.4, -s * a1 * 1.7, 30), opacity: 0}], {delay: at, dur: 1.75, ease: 'linear'});
    });
    c.later(T, function () { c.shakeList(9, .4, 0); facets(c, X, Y, 40, {sx: R, cols: ['#d8d0ff', '#7a6ad8', '#ffd9b0'], size: u * .12, v: u * 12}); c.sparks(X, Y, 22, {v: u * 14, col: col, g: u * 9}); smoke(c, 6, {x: X, sx: u, rgb: '150,140,210', al: .2}); });
    c.paint(function (g, s) {                                 // последний выдох: бледная струйка уходит вверх
      var j, k = s / 1.3, e; for (j = 0; j < 16; j++) { e = k * 1.15 - .34 * (j / 15); if (e <= 0) continue; glow(g, X + Math.sin(e * 6 + 1) * u * .5 * e, Y - e * u * 3, u * (.2 + .42 * e) * (1 - j / 24), j % 3 ? air[0] : '#ffffff', .42 * Math.sin(Math.PI * Math.min(1, k)) * (1 - j / 20), .8); }
    }, {wait: T + .12, life: 1.3, add: !c.pale});
    dust(c, 26, c.pale ? ['#5a4ab8', '#8a7cd8'] : ['#a89cf8', '#e4deff'], {t: T, x: X, sx: w * .3});
  }
  // питон обвивает строку: голова несётся вперёд, за ней навиваются кольца и трижды стягиваются, пока строка не лопнет
  N.squeeze = function (c, o) {
    kit(c); if (o.hands) return choke(c);
    var w = c.w, h = c.h, u = c.u, times = [.3, .6, .92], T = 1.5, base = c.piece(), n = w > u * 7 ? 5 : 3, B = Math.min(u * .92, w * .8 / n / 1.6), step = Math.min(B * 1.85, w * .8 / n), x0 = w * .5 - step * n / 2 - B * .1, X = [], col = ['#ff9a3a', '#fff0cc'], i, Z;
    for (i = 0; i < n; i++) X.push(x0 + step * (i + .25)); c.sound('fin-squeeze'); c.hitX = X[n >> 1]; hideAt(c, base, .05);
    Z = pinch(c, X, B * .6, times, [.2, .38, .54], T, function (q, m, p, near) { glaze(c, q, .25, glass(c, c.pale ? '#b06a2a' : '#ffb880', c.pale ? '#5c2a0e' : '#8a2a14', .3 + .6 * (1 - near)), .9); });
    c.paint(function (g, s) {
      var gone = cl((s - T) / .24), H = Z.half(s); DMG.python(g, s, {x0: x0, step: step, n: n, B: B, Y: h * .5, u: u, half: H, al: 1 - gone, amp: H + B * .26 + (1 - eo((s - .1) / .22)) * u * .55 + eo(gone) * u * 1.3});
    }, {life: T + .24});
    times.forEach(function (t, k) { X.forEach(function (x, q) { var y = h * .5 + (q % 2 ? 1 : -1) * h * .3; c.sparks(x + step * .5, y, 6, {t: t, v: u * 9, col: col}); facets(c, x + step * .5, y, 4 + k * 2, {t: t, cols: ['#ffc890', '#a03a1a', '#5c2a0e'], size: u * .1, v: u * 8}); }); c.later(t, function () { c.shakeList(3 + k * 2, .24, 0); }); });
    c.star(w * .5, h * .5, u * 2.6, col, T - .01, .26); c.bloom(w * .5, h * .5, u * 2.8, col[0], T - .01, .4); c.shock(w * .5, h * .5, Math.min(w * .7, u * 6.5), {t: T, life: .6, col: col, w: u * .16, ry: .4});
    parts(c, cells(c, seeds(c, w * .5, many(c, 1.4, 10, 22), 1.05)), T, function (q, m, i, at, p) { var s = m[0] < w / 2 ? -1 : 1; glaze(c, q, at, glass(c, c.pale ? '#b06a2a' : '#ffc890', c.pale ? '#5c2a0e' : '#c04a1e', 1.15), .02); rims(c, q, p, col[0], u * .1, at, 1.5); fly(c, q, at, {dx: s * u * r(.3, 1.6), up: (m[1] < h / 2 ? 1.5 : .3) * u * r(.6, 1.4), rot: s * r(20, 110), hang: .12}); });
    c.later(T, function () { c.shakeList(8, .4, 0); facets(c, w * .5, h * .5, 44, {sx: w * .4, cols: ['#ffc890', '#c04a1e', '#5c2a0e'], size: u * .13, v: u * 11}); dust(c, 40, c.pale ? ['#a03a1a', '#b06a2a'] : ['#ffc890', '#ff9a3a', '#fff0cc']); });
  };
  own(N.squeeze, .14);

  /* ---------- щупальца из омута ---------- */
  var DEEP = ['#5af0d8', '#d8fff6'];
  function limb(g, pts, W, c, side) {                          // лепное щупальце: тёмный край, тело, светлая спинка, присоски
    var n = pts.length - 1, j, L = [], R = [], u = c.u; if (n < 2) return;
    function edge(k, sh) { var A = [], B = []; for (j = 0; j <= n; j++) { var a = pts[Math.max(0, j - 1)], b = pts[Math.min(n, j + 1)], l = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1, wd = W * k * Math.pow(1 - j / n * .93, .8), nx = -(b[1] - a[1]) / l, ny = (b[0] - a[0]) / l; A.push([pts[j][0] + nx * (wd + sh * W), pts[j][1] + ny * (wd + sh * W)]); B.unshift([pts[j][0] - nx * (wd - sh * W), pts[j][1] - ny * (wd - sh * W)]); } return A.concat(B); }
    function fill(p, st) { g.fillStyle = st; g.beginPath(); p.forEach(function (e, j) { g[j ? 'lineTo' : 'moveTo'](e[0], e[1]); }); g.closePath(); g.fill(); }
    fill(edge(.62, 0), 'rgba(4,16,22,.95)'); fill(edge(.52, 0), '#175a64'); fill(edge(.34, side * .1), '#2b8c90'); fill(edge(.14, side * .24), rgba('#a8fff0', .85));
    for (j = 2; j < n - 1; j++) { var a = pts[j - 1], b = pts[j + 1], l = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1, wd = W * Math.pow(1 - j / n * .93, .8), q = wd * .17; if (q < 1) break; g.fillStyle = '#c8f0dc'; g.beginPath(); g.arc(pts[j][0] + (b[1] - a[1]) / l * wd * .34 * side, pts[j][1] - (b[0] - a[0]) / l * wd * .34 * side, q, 0, 7); g.fill(); g.fillStyle = '#2f6a68'; g.beginPath(); g.arc(pts[j][0] + (b[1] - a[1]) / l * wd * .34 * side, pts[j][1] - (b[0] - a[0]) / l * wd * .34 * side, q * .5, 0, 7); g.fill(); }
  }
  N.drag = function (c) {
    kit(c);
    var w = c.w, h = c.h, u = c.u, GRAB = .5, YANK = .85, END = 1.45, G = h + u * 1.9, base = c.piece(), n = many(c, 1.2, 9, 20), P = columns(c, n, .1, .04), X = [w * .5 - Math.min(w * .3, u * 3.6), w * .5 - Math.min(w * .06, u * .6), w * .5 + Math.min(w * .27, u * 3.2)], RX = Math.min(w * .5, u * 5.2);
    c.sound('fin-drag'); c.hitX = X[1]; hideAt(c, base, GRAB - .02);
    c.paint(function (g, s) {                                 // омут: чёрная гладь со светящейся кромкой, раскрывается и захлопывается
      var k = eo(s / .35) * (s > END ? Math.max(0, 1 - ei((s - END) / .3)) : 1), q = RX * k, a, j; if (q < 1) return; g.save(); g.translate(w * .5, G); g.scale(1, .2); a = g.createRadialGradient(0, 0, 0, 0, 0, q); a.addColorStop(0, 'rgba(2,8,14,.98)'); a.addColorStop(.72, 'rgba(4,18,28,.95)'); a.addColorStop(.9, rgba('#1c8a90', .8)); a.addColorStop(1, rgba('#5af0d8', 0)); g.fillStyle = a; g.beginPath(); g.arc(0, 0, q, 0, 7); g.fill(); g.lineWidth = u * .1; for (j = 0; j < 3; j++) { var z = (s * .9 + j / 3) % 1; g.strokeStyle = rgba(DEEP[0], .7 * (1 - z)); g.beginPath(); g.arc(0, 0, q * (.25 + .72 * z), 0, 7); g.stroke(); } g.restore(); glow(g, w * .5, G, RX * 1.1 * k, DEEP[0], .3, .3);
    }, {life: END + .32});
    c.bubbles(18, {t: .05, jit: 1.2, x: w * .5, sx: RX * .7, y: G, sy: u * .1, col: DEEP, size: u * .1});
    parts(c, P, GRAB - .02, function (q, m, i, at, p) {       // строка прогибается под хваткой, потом складывается и уходит в омут
      var g1 = Math.min(1, X.reduce(function (a, x) { return a + Math.exp(-Math.pow((m[0] - x) / (u * .9), 2)); }, 0)), k = (m[0] - w * .5) / (w * .5), f = Math.abs(k), dur = END - GRAB + .25, z = (YANK - GRAB) / dur, late = f * .2; glaze(c, q, at, glass(c, c.pale ? '#3a7a80' : '#a8ece4', c.pale ? '#0e3a44' : '#1c6a74', 1.1), .1); rims(c, q, p, DEEP[0], u * .09, at, 1.2);
      c.anim(q, [{transform: T3(0, 0, 0, 0), opacity: 1, offset: 0, easing: 'cubic-bezier(.1,.8,.3,1)'}, {transform: T3(0, u * .55 * g1, k * 4, 0), opacity: 1, offset: .1, easing: 'ease-in-out'}, {transform: T3(0, u * .34 * g1 - u * .1, k * -3, 0), opacity: 1, offset: z, easing: 'cubic-bezier(.5,0,.9,.5)'}, {transform: T3(-k * w * .5 * .4, u * (1 - f * .8), -k * 50, 20, .8), opacity: 1, offset: z + (1 - z) * (.42 + late), easing: 'cubic-bezier(.4,0,.9,.7)'}, {transform: T3(-k * (w * .5 - RX * .4), G - m[1], -k * 90, 50, .3), opacity: 1, offset: Math.min(.98, z + (1 - z) * (.8 + late * .8))}, {transform: T3(-k * (w * .5 - RX * .3), G - m[1] + u * .1, -k * 90, 60, .16), opacity: 0, offset: 1}], {delay: at, dur: dur, ease: 'linear'});
    });
    X.forEach(function (x, i) {
      var s0 = i === 1 ? -1 : i ? -1 : 1, t0 = .02 + i * .07, bx = w * .5 + (x - w * .5) * .55;
      c.paint(function (g, s) {
        var grow = eo((s - 0) / (GRAB - t0 - .04)), pull = ei((s + t0 - YANK) / (END - YANK)), grip = eo((s + t0 - GRAB + .06) / .1), yt = -u * .5 + u * .62 * grip + pull * (G + u * .6), pts = [], j, m = 26, rr = u * (.62 - .16 * grip); if (pull >= 1) return;
        g.save(); g.beginPath(); g.rect(-w, -u * 9, w * 3, G + u * 9 + u * .06); g.clip();
        for (j = 0; j <= m; j++) { var z = j / m * grow, q; if (z < .58) { q = z / .58; pts.push([bx + (x - s0 * rr - bx) * q * q * (3 - 2 * q) + Math.sin(q * 6 + s * 6 + i) * u * .16 * (1 - q) * (1 - pull), G + u * .3 + (yt - G - u * .3) * q]); } else { q = (z - .58) / .42; var b = Math.PI + s0 * 0 + q * 4.3, R1 = rr * (1 - .45 * q); pts.push([x + s0 * Math.cos(b) * R1, yt + Math.sin(b) * R1]); } }
        limb(g, pts, u * .62, c, s0); g.restore();
      }, {wait: t0, life: END - t0});
      c.star(x, 0, u * 1.2, DEEP, GRAB + i * .02, .2); c.sparks(x, h * .3, 9, {t: GRAB, v: u * 8, col: DEEP}); c.drops(x, 0, 10, {t: GRAB, v: u * 7, cols: ['#8af0e0', '#2b8c90', '#d8fff6'], size: u * .09});
    });
    c.later(GRAB, function () { c.shakeList(4, .24, 0); }); c.later(YANK, function () { c.shakeList(6, .5, 0); });
    c.later(END - .12, function () { c.shock(w * .5, G, RX * 1.2, {life: .6, ry: .18, col: DEEP, w: u * .16}); c.drops(w * .5, G, 44, {v: u * 13, a: -Math.PI / 2, s: .7, cols: ['#8af0e0', '#2b8c90', '#d8fff6'], size: u * .13}); c.bloom(w * .5, G, u * 2.4, DEEP[0], 0, .5); });
    c.later(END + .3, function () { c.star(w * .5, G, u * 1.2, DEEP, 0, .24); dust(c, 26, c.pale ? ['#0e6a70'] : DEEP, {x: w * .5, sx: RX * .7, g: -u * .4}); });
  };
  own(N.drag, .5);

  /* ---------- падение и утопление ---------- */
  N.sink = function (c, o) {
    kit(c); if (o.ladder === 'ice') return drown(c);
    // падение: строка летит вниз, ветер свистит вверх, под ней растёт тень — удар об пол, корона пыли
    var w = c.w, h = c.h, u = c.u, d = c.dir, LAND = 1.35, G = h + u * 1.7, X = w * .5, q = c.piece(), L = [], i, col = ['#ffd9a0', '#fff6e4'], P = columns(c, many(c, 1, 7, 15), .5, .12);
    q._crumbed = true; c.sound('fin-sink'); c.hitX = X; glaze(c, q, .05, glass(c, c.pale ? '#7a8cb4' : '#c4d6f6', c.pale ? '#3a4a70' : '#4a68b0', .9), .5);
    c.anim(q, [{transform: T3(0, 0, 0, 0), offset: 0, easing: 'cubic-bezier(.5,0,.8,.6)'}, {transform: T3(0, u * .5, -d * 5, 0), offset: .13, easing: 'cubic-bezier(.2,.6,.4,1)'}, {transform: T3(d * u * .2, -u * .5, d * 4, 24), offset: .36, easing: 'ease-in-out'}, {transform: T3(-d * u * .25, -u * 1.0, -d * 4, -20), offset: .6, easing: 'ease-in-out'}, {transform: T3(d * u * .1, -u * 1.4, d * 3, 16), offset: .84, easing: 'cubic-bezier(.6,0,1,.7)'}, {transform: T3(0, G - h, 0, 0), offset: 1}], {dur: LAND, ease: 'linear'}); hideAt(c, q, LAND);
    for (i = 0; i < 60; i++) L.push([r(-.08, 1.08) * w, r(0, 1), r(.7, 1.4), r(.4, 1)]);
    c.paint(function (g, s) {
      var v = .6 + s * 2.2, a = Math.min(1, s / .25) * (s > LAND - .1 ? (LAND - s) / .1 : 1), H1 = h + u * 6.4; L.forEach(function (p) { var z = (p[1] + (s * .6 + s * s * 1.5) * p[2]) % 1, y = h + u * 2.6 - H1 * z, l = u * (.3 + v * .7) * p[3], e = a * Math.sin(Math.PI * z) * .85; trail(g, [[p[0], y + l], [p[0], y + l * .5], [p[0], y]], u * .07, c.pale ? '#5a70a0' : '#d6e6ff', e); });
    }, {life: LAND, add: !c.pale});
    c.paint(function (g, s) { var k = s / LAND, R = w * (.12 + .44 * k * k), G1 = g.createRadialGradient(0, 0, 0, 0, 0, R); g.translate(X, G + u * .3); g.scale(1, .11); G1.addColorStop(0, 'rgba(0,0,0,' + (.75 * k).toFixed(2) + ')'); G1.addColorStop(1, 'rgba(0,0,0,0)'); g.fillStyle = G1; g.beginPath(); g.arc(0, 0, R, 0, 7); g.fill(); }, {life: LAND});
    c.star(X, G, u * 2.6, col, LAND, .26); c.bloom(X, G, u * 3, col[0], LAND, .44); [1, .66].forEach(function (k, j) { c.shock(X, G, Math.min(w * .72, u * 8) * k, {t: LAND + j * .05, life: .7, ry: .14, col: col, w: u * (.16 + j * .1)}); }); c.cracks(X, G, {n: 6, len: Math.min(w * .36, u * 3.6), t: LAND, life: .42, col: '#ffe0b0', glow: '#ffb04a', flat: .3, w: u * .03});
    parts(c, P, LAND, function (q, m, i, at, p) { var k = (m[0] - X) / w, f = Math.abs(k), s = k < 0 ? -1 : 1, o0 = G - h, up = u * (2.6 - f * 3) * r(.7, 1.1); glaze(c, q, at, glass(c, c.pale ? '#a08458' : '#e8d2a4', c.pale ? '#4a3a22' : '#7a6240', 1.15), .02); rims(c, q, p, '#ffc070', u * .1, at, 1.2); c.anim(q, [{transform: T3(0, o0, 0, 0), opacity: 1, easing: 'cubic-bezier(.1,.75,.4,1)'}, {transform: T3(s * u * r(.3, 1.2), o0 - up, s * r(10, 50), r(-40, 40)), opacity: 1, offset: .3, easing: 'cubic-bezier(.5,0,.9,.6)'}, {transform: T3(s * u * r(.6, 1.8), o0 + u * .1, s * r(50, 110), r(50, 80)), opacity: 1, offset: .66}, {transform: T3(s * u * r(.6, 1.8), o0 + u * .15, s * r(50, 110), 80), opacity: 0}], {delay: at + f * .12, dur: r(1.3, 1.7), ease: 'linear'}); });
    c.later(LAND, function () {                               // корона пыли: клубы встают кольцом и оседают
      c.shakeList(11, .5, 0); for (i = 0; i < 18; i++) { var k = i / 17 * 2 - 1; c.puff(X + k * u * 1.4, G, 2, {vx: k * u * 7, v: u * 1.2, vy: -u * (4.4 - 3 * Math.abs(k)), size: u * .34, grow: u * .95, rgb: '232,206,164', al: .2, life: 1.5}); } facets(c, X, G, 60, {sx: w * .3, cols: STONE, size: u * .16, v: u * 13, a: -Math.PI / 2, s: 1.1, glow: '#ffb860'}); c.sparks(X, G, 40, {v: u * 16, a: -Math.PI / 2, s: 1.3, col: col, g: u * 14});
    });
    c.later(LAND + .2, function () { dust(c, 40, c.pale ? ['#a08458', '#6a5636'] : ['#ffe0b0', '#ffc070', '#fff6e4']); facets(c, X, G - u, 24, {sx: w * .35, cols: STONE, size: u * .1, v: u * 4, a: Math.PI / 2, s: 1.2}); });
  };
  own(N.sink, .02);
  function drown(c) {
    var w = c.w, h = c.h, u = c.u, base = c.piece(), P = columns(c, many(c, 1.3, 9, 20), .12, .03), SEA = ['#58b0ff', '#e4f6ff'], B = h + u * 2.5, i, W0 = [];
    c.sound('fin-drown'); c.hitX = w * .5; hideAt(c, base, .08);
    function level(s) { return B - u * .2 - (h + u * 3.5) * eo(s / 1.7) + (s > 2.6 ? 0 : 0); }
    c.paint(function (g, s) {
      var lv = level(s), a = Math.min(1, s / .12) * (s > 3.3 ? 1 - (s - 3.3) / .9 : 1), j, k, z; if (a <= 0) return;
      function wave(k, n, ph) { return Math.sin(k * n + s * 3.4 + ph) * u * .13 + Math.sin(k * n * 2.3 - s * 4.6 + ph) * u * .06; }
      for (z = 0; z < 9; z++) {                              // толща воды: слои один в другом — край мягкий
        var in1 = z * u * .13, G = g.createLinearGradient(0, lv, 0, B); G.addColorStop(0, rgba(mix(SEA[0], '#ffffff', .15), .1 * a)); G.addColorStop(.5, rgba('#1c62b8', .11 * a)); G.addColorStop(1, rgba('#061c44', .17 * a)); g.fillStyle = G; g.beginPath(); g.moveTo(-u * .7 + in1, B - in1 * .5);
        for (j = 0; j <= 40; j++) { k = j / 40; g.lineTo(-u * .7 + in1 + (w + u * 1.4 - in1 * 2) * k, lv + in1 * .7 + wave(k, 16 + (z % 4) * 5, z * 2)); } g.lineTo(w + u * .7 - in1, B - in1 * .5); g.quadraticCurveTo(w * .5, B + u * .4 - in1, -u * .7 + in1, B - in1 * .5); g.fill();
      }
      g.globalCompositeOperation = c.pale ? 'source-over' : 'lighter';
      [[.2, .22], [.055, .95]].forEach(function (q) { g.strokeStyle = rgba(c.pale ? '#1c62b8' : SEA[1], q[1] * a); g.lineWidth = u * q[0]; g.beginPath(); for (j = 0; j <= 48; j++) { k = j / 48; g[j ? 'lineTo' : 'moveTo'](-u * .5 + (w + u) * k, lv + wave(k, 16, 0)); } g.stroke(); });
      for (j = 0; j < 7; j++) { var x = w * (j + .5) / 7 + Math.sin(s * .8 + j * 2) * u * .5, l = Math.min(B - lv, u * 3.6), G2 = g.createLinearGradient(0, lv, 0, lv + l); G2.addColorStop(0, rgba(SEA[1], .2 * a * (.6 + .4 * Math.sin(s * 2 + j * 3)))); G2.addColorStop(1, rgba(SEA[0], 0)); g.fillStyle = G2; g.beginPath(); g.moveTo(x, lv); g.lineTo(x + u * .5, lv); g.lineTo(x + u * 1.3, lv + l); g.lineTo(x - u * .1, lv + l); g.fill(); }      // столбы света
      g.lineWidth = Math.max(1, u * .03); for (j = 0; j < 16; j++) { var y0 = h * .5 + ((j * 37) % 100 / 100 - .5) * (h + u * 2), x0 = (j * 61 % 100) / 100 * w; if (y0 < lv + u * .2) continue; g.strokeStyle = rgba(SEA[1], .4 * a * (.5 + .5 * Math.sin(s * 3 + j))); g.beginPath(); for (k = 0; k <= 8; k++) g[k ? 'lineTo' : 'moveTo'](x0 + k * u * .18, y0 + Math.sin(k * 1.1 + s * 4 + j) * u * .1); g.stroke(); }      // солнечная рябь
    }, {life: 4.2});
    parts(c, P, .08, function (q, m, i, at, p) {              // строка колышется, как сквозь воду, и медленно уходит на дно
      var k = m[0] / w, F = [], j, J = 22, dur = 3.5; glaze(c, q, .5, glass(c, c.pale ? '#4a86c8' : '#d4ecff', c.pale ? '#123a78' : '#4a9af0', 1.3), .7); rims(c, q, p, c.pale ? '#123a78' : '#c8e8ff', u * .05, .6, 3);
      for (j = 0; j <= J; j++) { var z = j / J, s = z * dur, wet = cl((s - .5) / .5), dn = eio((s - 1.7) / 1.8), am = u * .12 * wet; F.push({transform: T3(Math.sin(k * 9 + s * 4) * am * .6, Math.sin(k * 7 + s * 3.4) * am - u * .34 * Math.sin(cl((s - .4) / 1.3) * Math.PI) + u * 1.9 * dn, Math.cos(k * 7 + s * 3.4) * 5 * wet + (k - .5) * 16 * dn, 0, 1 - .1 * dn), opacity: 1 - Math.pow(dn, 2.4), offset: z}); } c.anim(q, F, {delay: at, dur: dur, ease: 'linear'});
    });
    c.bubbles(many(c, 2.4, 18, 44), {t: .5, jit: 1.6, col: SEA, size: u * .13, x: w * .5, sx: w * .46, y: h, sy: u, v: u * 2.2, life: 1.3}); c.drops(w * .5, h + u, 26, {t: .1, v: u * 9, a: -Math.PI / 2, s: 1.3, cols: ['#8ac8ff', '#e4f6ff', '#3f8ae0'], size: u * .12});
    [[1.2, 16, .8], [2.7, 9, .35], [3.2, 3, .12]].forEach(function (z) { c.bubbles(z[1], {t: z[0], jit: .3, col: SEA, size: u * .17, x: w * .5, sx: w * .3 * z[2], y: h + u * .6, sy: u * .4, v: u * 3, life: 1}); c.later(z[0], function () { c.shock(w * .5, level(1.7), u * 3 * z[2] + u, {life: .7, ry: .2, col: SEA, w: u * .06}); }); });
    c.later(3.3, function () { dust(c, 20, c.pale ? ['#1c62b8'] : SEA, {g: -u * .3}); });
  }

  /* ---------- огненный шар ---------- */
  // клубящийся взрыв: каждый клуб — шар с горячей сердцевиной, остывает в красное и в дым
  function flameBall(k) { return K.puffImg('burst' + k, [[0, mix('#ffffff', '#ff9a2a', k), 1], [.26, mix('#fff0a8', '#f0560e', k), .95], [.52, mix('#ff9a1e', '#8a2008', k), .72], [.78, mix('#d8380a', '#38140c', k), .34], [1, '#2a1410', 0]], -.12, -.22); }      // остывает от белого к бурому, десять ступеней
  function burst(c, x, y, R, t, n) {
    var B = [], u = c.u, i; for (i = 0; i < n; i++) { var a = r(0, TAU), q = Math.pow(Math.random(), .55); B.push([Math.cos(a) * q, Math.sin(a) * q * .66, r(.24, .5) * (1.15 - q * .45) * (n < 30 ? 1.4 : 1), r(0, .07), r(.62, 1.2), r(.3, 1)]); } B.sort(function (a, b) { return b[1] - a[1]; });
    c.paint(function (g, s) {
      B.forEach(function (b) {
        var z = (s - b[3]) / b[4]; if (z <= 0 || z >= 1) return; var e = eo(z * 2.1), X = x + b[0] * R * (.2 + .8 * e), Y = y + b[1] * R * (.2 + .8 * e) - b[5] * u * z * 1.5, q = R * b[2] * 1.18 * (.45 + .6 * e), a = z > .5 ? 1 - (z - .5) / .5 : 1, k = Math.round(cl(z * 1.7) * 10) / 10; g.globalAlpha = a; g.drawImage(flameBall(k), X - q, Y - q, q * 2, q * 2);
      });
      var h1 = Math.max(0, 1 - s / .3); glow(g, x, y, R * 1.5, '#ffb040', .9 * h1); glow(g, x, y, R * .8, '#ffffff', h1);
    }, {wait: t, life: 1.3});
  }
  N.explode = function (c) {
    kit(c);
    var w = c.w, h = c.h, u = c.u, d = c.dir, X = c.x, Y = h * .5, T = .44, R = Math.min(w * .42, u * 3.4), pal = ['#c81e0a', '#ff8a1e', '#ffe08a'], base = c.piece(), P = cells(c, seeds(c, X, many(c, 1.5, 11, 24), 1.15)), i;
    c.sound('fin-explode'); c.hitX = X; comet(c, [X - d * Math.min(w * .5, u * 5), -u * 3.2, X - d * u * 1.6, -u * 2.4, X, Y], .1, .24, u * .5, ['#ff8a1e', '#fff0c0']);
    c.paint(function (g, s) { var k = s / .1, q = u * (1.5 - 1.2 * k); glow(g, X, Y, q * 1.6, '#ff8a1e', .9); glow(g, X, Y, q * .6, '#ffffff', 1); }, {wait: .34, life: .1, add: !c.pale});      // свет сжимается в точку перед взрывом
    burst(c, X, Y, R, T, c.by(40, 54, 66)); c.star(X, Y, u * 3.4, [pal[1], '#ffffff'], T, .26); c.shock(X, Y, Math.min(w * .75, u * 8), {t: T, life: .6, col: ['#ffb060', '#fff6e0'], w: u * .3, ry: .44}); c.shock(X, h, Math.min(w * .7, u * 7), {t: T + .05, life: .7, col: ['#ff8a1e', '#ffe08a'], w: u * .16, ry: .14}); hideAt(c, base, T);
    parts(c, P, T, function (q, m, i, at, p) { var k = (m[0] - X) / w, f = Math.abs(k), s = k < 0 ? -1 : 1; glaze(c, q, at, 'linear-gradient(' + (s < 0 ? 270 : 90) + 'deg,' + rgba('#ff9a2a', .9) + ',' + rgba('#3a1408', .95) + ' 70%)', .02); rims(c, q, p, '#ff8a2a', u * .14, at, 2); fly(c, q, at, {dx: s * u * (3.4 - f * 3) * r(.6, 1.2), up: u * (2.4 - f * 2) * r(.3, 1.2), late: f * .1, rot: s * r(60, 240), hang: .06, dur: 1.9}); });
    for (i = 0; i < 9; i++) { var a = -Math.PI / 2 + (i - 4) / 4 * 1.3, L = u * r(2.6, 4.4); comet(c, [X, Y, X + Math.cos(a) * L * .6, Y + Math.sin(a) * L, X + Math.cos(a) * L * 1.2, Y + Math.sin(a) * L * .3], T + .03 + r(0, .08), r(.5, .8), u * .09, ['#ff7a1e', '#ffe6a8']); }
    c.fire(many(c, 1.6, 10, 24), {x0: 0, x1: w, y: h + 2, h: u * 1.3, t: T + .3, life: 1.6, pal: pal, round: true});
    c.later(T, function () { c.shakeList(12, .6, 0); c.sparks(X, Y, 70, {v: u * 22, col: ['#ff9a3a', '#fff0c0'], g: u * 6, life: 1}); facets(c, X, Y, 34, {cols: ['#ffb060', '#7a2a10', '#2a1410'], size: u * .15, v: u * 15, glow: '#ff7a1e'}); dust(c, 50, c.pale ? ['#c81e0a', '#ff8a1e'] : ['#ff8a1e', '#ffe08a', '#ff5a1a'], {t: .4, g: -u}); smoke(c, 14, {t: .5, x: X, sx: R * 1.25, y: 0, rgb: '92,70,62', al: .46, vy: -u * 1.5, size: .6, grow: .95, life: 1.7}); });
  };
  own(N.explode, .44);

  /* ---------- «Метеоритный дождь» ---------- */
  N.crater = function (c) {
    kit(c);
    var w = c.w, h = c.h, u = c.u, d = c.dir, n = c.by(3, 4, 5), FLY = .46, GAP = .3, T = (n - 1) * GAP + FLY + .38, base = c.piece(), P = cells(c, seeds(c, w * .5, many(c, 1.5, 11, 24), 1.1)), LAVA = ['#ff6a1a', '#ffe6a0'], i;
    c.sound('fin-crater');
    for (i = 0; i < n; i++) (function (i) {
      var k = (i + .5) / n, x = w * (d > 0 ? k : 1 - k) + r(-.03, .03) * w, y = h * r(.42, .6), t = i * GAP, HIT = t + FLY, last = i === n - 1, R = u * (last ? .95 : .62), B = [], j, sx = x - d * u * 3.4, sy = -u * 5; if (!i) c.hitX = x; for (j = 0; j < 9; j++) B.push([j / 9 * TAU, r(.8, 1.08)]);
      comet(c, [sx, sy, (sx + x) / 2, (sy + y) / 2, x, y], t, FLY, R * 1.1, ['#ff6a1a', '#ffd070']);
      c.paint(function (g, s) {                               // глыба: гранёный камень, спереди раскалён
        var e = Math.pow(cl(s / FLY), 1.4), X = sx + (x - sx) * e, Y = sy + (y - sy) * e; g.translate(X, Y); g.save(); g.rotate(s * 5); B.forEach(function (b, j) { var q = B[(j + 1) % 9]; g.fillStyle = ['#8a5a3a', '#5e3a26', '#3a2418', '#4a2e1e', '#6e4630'][j % 5]; g.beginPath(); g.moveTo(R * .1, -R * .08); g.lineTo(Math.cos(b[0]) * R * b[1], Math.sin(b[0]) * R * b[1]); g.lineTo(Math.cos(q[0]) * R * q[1], Math.sin(q[0]) * R * q[1]); g.closePath(); g.fill(); g.strokeStyle = rgba('#ff8a2a', .8); g.lineWidth = Math.max(1, R * .05); g.stroke(); }); g.restore(); g.globalCompositeOperation = 'lighter'; glow(g, d * R * .35, R * .5, R * 1.1, '#ff8a1e', .9); glow(g, d * R * .3, R * .5, R * .5, '#fff0b0', .9);
      }, {wait: t, life: FLY});
      c.star(x, y, u * (last ? 3 : 2), LAVA, HIT, .24); c.bloom(x, y, u * (last ? 3 : 2.2), LAVA[0], HIT, .5); c.shock(x, h, u * (last ? 6 : 3.6), {t: HIT, life: .55, ry: .18, col: LAVA, w: u * .16}); facets(c, x, y, last ? 40 : 22, {t: HIT, cols: ['#b07a50', '#5e3a26', '#2a1810'], size: u * .17, v: u * 13, a: -Math.PI / 2, s: 1.1, glow: '#ff7a1e'}); c.sparks(x, y, last ? 50 : 26, {t: HIT, v: u * 17, a: -Math.PI / 2, s: 1.3, col: LAVA, g: u * 12, life: .8});
      jolt(c, base, HIT, 0, u * .2); c.later(HIT, function () { c.shakeList(last ? 11 : 6, .3, 0); burst(c, x, y, u * (last ? 1.8 : 1.15), 0, last ? 34 : 24); });
      c.paint(function (g, s) {                               // воронка с лавой
        var L = T - HIT, q = R * 1.25 * eo(s / .08), beat = .85 + .15 * Math.sin(s * 14 + i); g.translate(x, h * .6); g.scale(1, .5); var G = g.createRadialGradient(0, 0, 0, 0, 0, q); G.addColorStop(0, rgba('#fff0b0', .95 * beat)); G.addColorStop(.3, rgba('#ff9a2a', .95)); G.addColorStop(.62, rgba('#b02408', .95)); G.addColorStop(.8, rgba(c.pale ? '#7a2208' : '#1c0a06', c.pale ? .5 : .95)); G.addColorStop(1, rgba(c.pale ? '#7a2208' : '#1c0a06', 0)); g.fillStyle = G; g.beginPath(); g.arc(0, 0, q, 0, 7); g.fill();
      }, {wait: HIT, life: T - HIT + .02}); if (!i || last) veins(c, P, x, h * .5, HIT + .02, T + .02, {w: u * (last ? .05 : .04), col: '#ff7a1e', dark: '#a82a08', run: .7, beat: .3});
    })(i);
    tremble(c, base, T, .3, 1.6); hideAt(c, base, T);
    parts(c, P, T, function (q, m, i, at, p) { var k = (m[0] - w * .5) / w; glaze(c, q, at, 'linear-gradient(0deg,' + rgba('#ff7a1e', .9) + ',' + rgba('#4a2012', .95) + ' 55%,' + rgba('#8a5a3a', .85) + ')', .02); rims(c, q, p, '#ff8a2a', u * .14, at, 2); if (i % 3) fall(c, q, at, {dx: k * u * 1.4, late: r(0, .22), rot: r(-50, 50), hold: .08}); else fly(c, q, at, {dx: k * u * 3, up: u * r(.6, 1.7), rot: r(-90, 90), hang: .08}); });
    c.later(T, function () { c.shakeList(8, .5, 0); facets(c, w * .5, h * .6, 40, {sx: w * .45, cols: ['#b07a50', '#5e3a26', '#2a1810'], size: u * .14, v: u * 9, a: -Math.PI / 2, s: 1, glow: '#ff7a1e'}); smoke(c, 12, {sx: w * .45, y: h, rgb: '104,78,66', al: .45, vy: -u, life: 2}); dust(c, 50, c.pale ? ['#a82a08', '#ff7a1e'] : ['#ff8a2a', '#ffe6a0', '#ff5a1a'], {g: -u * .6}); }); c.fire(many(c, 1.4, 9, 22), {x0: 0, x1: w, y: h + 2, h: u * 1.2, t: T + .1, life: 1.2, pal: ['#c81e0a', '#ff7a1e', '#ffd070'], round: true});
  };
  own(N.crater, .46);

  /* ---------- «Волшебная стрела» и «Мистический заряд» ---------- */
  N.holes = function (c, o) {
    kit(c);
    var w = c.w, h = c.h, u = c.u, d = c.dir, eld = o.color === '#a35cff', hits = [.3, .44, .58], T = 1.08, col = eld ? ['#8a3cff', '#d8ffb0'] : ['#c07aff', '#fbeeff'], H = [], base = c.piece(), holes = [], i, P;
    c.sound(eld ? 'fin-eldritch' : 'fin-holes'); for (i = 0; i < 3; i++) H.push([w * (.24 + .26 * (d > 0 ? i : 2 - i)) + r(-.03, .03) * w, h * [.36, .66, .4][i]]); c.hitX = H[0][0]; P = cells(c, H.map(function (q) { return [q[0] - u * .5, q[1]]; }).concat(H.map(function (q) { return [q[0] + u * .5, h - q[1]]; })).concat(seeds(c, w * .5, many(c, .9, 6, 14), 1)));
    hits.forEach(function (t, k) {
      var q = H[k], sd = k % 2 ? 1 : -1, S0 = [q[0] - d * Math.min(w * .6, u * 5.4), h * .5 + sd * u * r(.8, 2.6)];
      if (eld) {                                              // трескучий луч: тёмная сердцевина, вокруг неё пляшет ток
        c.beam(S0[0], S0[1], q[0], q[1], {t: t - .1, col: col, w: u * .3, life: .3}); for (i = 0; i < 4; i++) c.bolt([S0, [(S0[0] * 2 + q[0]) / 3, (S0[1] * 2 + q[1]) / 3 + r(-.6, .6) * u], [(S0[0] + q[0] * 2) / 3, (S0[1] + q[1] * 2) / 3 + r(-.6, .6) * u], q], {t: t - .08 + i * .05, life: .2, w: u * (i ? .045 : .1), amp: u * .5, forks: 3, col: i % 2 ? ['#7aff6a', '#f0ffe0'] : col});
        c.paint(function (g, s) { var a = Math.sin(Math.PI * cl(s / .28)); g.lineCap = 'round'; g.strokeStyle = rgba('#12041f', .9 * a); g.lineWidth = u * .13; g.beginPath(); g.moveTo(S0[0], S0[1]); g.lineTo(q[0], q[1]); g.stroke(); }, {wait: t - .08, life: .28});
      } else {                                                // стрела силы: лента света вьётся по дуге, за ней второй виток
        [[1, .26], [-.6, .16]].forEach(function (z, j) { comet(c, [S0[0], S0[1], q[0] - d * u * 1.4, h * .5 + sd * u * 2.6 * z[0], q[0], q[1]], t - .28, .28, u * z[1], j ? ['#ff9af0', '#ffffff'] : col); });
        for (i = 0; i < 4; i++) { var pt = bez([S0[0], S0[1], q[0] - d * u * 1.4, h * .5 + sd * u * 2.6, q[0], q[1]], (i + .5) / 4); dust(c, 4, c.pale ? ['#5a1ca8'] : col, {t: Math.max(0, t - .24 + i * .05), x: pt[0], y: pt[1], sx: u * .5, g: 0}); }
      }
      c.star(q[0], q[1], u * (1.6 + k * .2), col, t, .24); c.bloom(q[0], q[1], u * 2, col[0], t, .4); c.shock(q[0], q[1], u * 2.6, {t: t, life: .42, col: col, w: u * .12, ry: .7}); c.sparks(q[0], q[1], 22, {t: t, v: u * 13, col: col, g: 0}); facets(c, q[0], q[1], 10, {t: t, cols: ['#ffffff', col[0], '#5a2a9a'], size: u * .1, v: u * 9}); jolt(c, base, t, d * u * .14, -sd * u * .08, .12);
      c.later(t, function () { holes.push([q[0], q[1], u * .22]); pierceMask(base, holes); c.shakeList(3 + k, .18, 0); });
      c.paint(function (g, s) { var L = T - t, a = 1, R = u * .3 * (1 + .1 * Math.sin(s * 20)) * eo(s / .08), j; glow(g, q[0], q[1], R * 2.6, col[0], .8); g.strokeStyle = rgba(c.pale ? '#5a1ca8' : col[1], a); g.lineWidth = u * .05; g.beginPath(); for (j = 0; j <= 16; j++) { var b = j / 16 * TAU + s * 1.4, m = R * (j % 2 ? .82 : 1.25); g[j ? 'lineTo' : 'moveTo'](q[0] + Math.cos(b) * m, q[1] + Math.sin(b) * m); } g.closePath(); g.stroke(); }, {wait: t, life: T - t + .02, add: !c.pale});
    });
    // раны соединяются: созвездие или разряды — и строка ломается по нему
    var S3 = [[0, h * .7]].concat(H.slice().sort(function (a, b) { return a[0] - b[0]; })).concat([[w, h * .3]]); for (i = 0; i < 4; i++) { if (eld) [0, .14, .28].forEach(function (z) { c.bolt([S3[i], [(S3[i][0] + S3[i + 1][0]) / 2, h * r(0, 1)], S3[i + 1]], {t: .7 + z + i * .02, life: .16, w: u * .05, amp: u * .4, forks: 2, col: z ? col : ['#7aff6a', '#f0ffe0']}); }); else seam(c, line(S3[i], S3[i + 1], 6), .68 + i * .05, T + .02, {w: u * .06, col: col[0], dark: '#5a1ca8', dur: .16, beat: .2, even: true}); }
    veins(c, P, w * .5, h * .5, .8, T + .02, {w: u * .04, col: col[0], dark: '#5a1ca8', run: .24}); H.forEach(function (q) { c.glint(q[0], q[1], u * 1.3, col, .86, .3); }); tremble(c, base, T, .26, 1.3); hideAt(c, base, T);
    parts(c, P, T, function (q, m, i, at, p) { var k = (m[0] - w * .5) / w; glaze(c, q, at, glass(c, eld ? '#b088ff' : '#e0c0ff', eld ? '#2a0e5a' : '#7a3ae8', 1.2), .02); rims(c, q, p, eld ? (i % 3 ? '#8a3cff' : '#7aff6a') : col[0], u * .11, at, 1.6); fly(c, q, at, {dx: (k * 3 + d * .5) * u * r(.6, 1.2), up: u * r(.1, 1.5), late: Math.abs(k) * .14, rot: r(-80, 80), hang: .16}); });
    H.forEach(function (q) { c.star(q[0], q[1], u * 1.7, col, T - .01, .24); }); c.later(T, function () { c.shakeList(5, .32, 0); facets(c, w * .5, h * .5, 40, {sx: w * .4, cols: ['#ffffff', col[0], '#5a2a9a'], size: u * .12, v: u * 9}); dust(c, 46, c.pale ? ['#5a1ca8', '#8a3cff'] : eld ? ['#b088ff', '#7aff6a', '#8a3cff'] : ['#e0c0ff', '#ffffff', '#ff9af0'], {g: -u * .3}); });
  };
  own(N.holes, .3);

  /* ---------- «Радужные брызги» ---------- */
  var SEVEN = [['#ff3a30', '#ffd0c0'], ['#ff8a1e', '#ffe6c0'], ['#ffd81e', '#fffbd0'], ['#3ae060', '#d8ffe0'], ['#38a8ff', '#dcf2ff'], ['#5a4aff', '#dcd8ff'], ['#c04aff', '#f4dcff']];
  N.rainbow = function (c) {
    kit(c);
    var w = c.w, h = c.h, u = c.u, d = c.dir, T = .5, sx = d > 0 ? -u * .9 : w + u * .9, sy = h * .5, base = c.piece(), P = [], i, X = [], ST = .08, order = d > 0 ? function (k) { return k; } : function (k) { return 6 - k; };
    c.sound('fin-rainbow'); c.hitX = d > 0 ? u * .4 : w - u * .4; for (i = 0; i <= 7; i++) X.push(w * i / 7); hideAt(c, base, T);
    c.star(sx, sy, u * 1.8, ['#ffffff', '#ffffff'], .01, .3); c.bloom(sx, sy, u * 2, '#ffffff', .01, .7);
    c.paint(function (g, s) {                                 // семь лучей веером, каждый — в свою полосу
      var a = Math.min(1, s / .06) * (s > T + .3 ? 1 - (s - T - .3) / .35 : 1), k; for (k = 0; k < 7; k++) { var j = order(k), x = (X[j] + X[j + 1]) / 2, y = h * .5 + (k % 2 ? 1 : -1) * h * .12, L = eo((s - k * .025) / .22), b = Math.atan2(y - sy + (k - 3) * u * .02, x - sx), D = Math.hypot(x - sx, y - sy) * L, arcY = (k - 3) * u * .75, col = SEVEN[k]; if (L <= 0) continue; var pts = [], z; for (z = 0; z <= 14; z++) pts.push(bez([sx, sy, (sx + x) / 2, sy + arcY * 1.5, x, y], z / 14 * L)); pts.reverse(); trail(g, pts.slice().reverse(), u * .5, col[0], .4 * a); trail(g, pts.slice().reverse(), u * .24, col[0], .9 * a); trail(g, pts.slice().reverse(), u * .08, c.pale ? col[0] : '#ffffff', a); glow(g, pts[0][0], pts[0][1], u * 1.1, col[0], .9 * a); }
    }, {life: T + .65, add: !c.pale});
    for (i = 0; i < 7; i++) P.push([[X[i], 0], [X[i + 1], 0], [X[i + 1] + (i < 6 ? u * (i % 2 ? -.2 : .2) : 0), h], [X[i] + (i ? u * (i % 2 ? .2 : -.2) : 0), h]]);
    P.forEach(function (p, i) { if (i) { p[3][0] = P[i - 1][2][0]; } });
    parts(c, P, T, function (q, m, i, at, p) {               // витраж: полосы вспыхивают одна за другой, взлетают вразнобой и рассыпаются
      var k = order(i), col = SEVEN[k], t = at + k * ST, s = k % 2 ? 1 : -1, dur = 2.1, zz = k * ST / (dur + k * ST), D = dur + k * ST; glaze(c, q, at, 'linear-gradient(105deg,' + rgba(col[0], .85) + ',' + rgba(col[1], .75) + ' 46%,' + rgba(col[0], .95) + ' 60%,' + rgba(mix(col[0], '#000000', .3), .85) + ')', .04); rims(c, q, p, col[1], u * .12, at, 2.2);
      c.anim(q, [{transform: T3(0, 0, 0, 0), opacity: 1, offset: 0}, {transform: T3(0, 0, 0, 0), opacity: 1, offset: Math.max(.001, zz), easing: 'cubic-bezier(.05,.85,.3,1)'}, {transform: T3((k - 3) * d * u * .1, s * u * .85, s * r(4, 10), 0, 1.08), opacity: 1, offset: zz + .12, easing: 'ease-in-out'}, {transform: T3((k - 3) * d * u * .16, s * u * 1.0, s * r(-8, 4), 20, 1.05), opacity: 1, offset: zz + .3}, {transform: T3((k - 3) * d * u * .16, s * u * 1.0, 0, 20, 1.05), opacity: 1, offset: Math.min(.99, zz + .34)}, {transform: T3((k - 3) * d * u * .16, s * u * 1.0, 0, 20, 1.05), opacity: 0, offset: Math.min(.995, zz + .345)}, {opacity: 0, transform: T3((k - 3) * d * u * .16, s * u * 1.0, 0, 20, 1.05), offset: 1}], {delay: at, dur: D, ease: 'linear'});
      var pop = t + .345 * D, cx = m[0] + (k - 3) * d * u * .16, cy = m[1] + s * u; c.star(m[0], h * .5, u * 1.3, col, t, .2); c.bloom(m[0], h * .5, u * 1.6, col[0], t, .34);
      c.star(cx, cy, u * 1.7, col, pop, .26); c.bloom(cx, cy, u * 1.9, col[0], pop, .5); facets(c, cx, cy, 26, {t: pop, sx: w / 16, cols: [col[1], col[0], mix(col[0], '#000000', .4)], size: u * .19, long: 1.4, v: u * 9, life: 1.5}); c.sparks(cx, cy, 14, {t: pop, v: u * 12, col: col, g: u * 3, life: .9});
      if (k === 0) c.fire(5, {x0: cx - w / 14, x1: cx + w / 14, y: cy + h * .4, h: u * 1.3, t: t + .1, life: .8, pal: ['#c81e0a', '#ff6a1e', '#ffd070']}); else if (k === 1) c.drips(5, {t: t + .1, x: cx, sx: w / 16, y: cy + h * .3, len: u, w: u * .08, life: .8, col: col}); else if (k === 2) c.bolt([[cx - w / 16, cy], [cx, cy + u * .4], [cx + w / 16, cy]], {t: t + .1, life: .5, w: u * .05, amp: u * .4, forks: 3, col: col}); else if (k === 3) c.bubbles(7, {t: t + .1, x: cx, sx: w / 16, y: cy, sy: h * .3, col: col, size: u * .13}); else if (k === 4) c.ice(cx, cy, s * Math.PI / 2, u * 1.1, {n: 5, fan: 1, t: t + .1, life: pop - t - .1}); else if (k === 5) facets(c, cx, cy, 8, {t: t + .2, cols: STONE, size: u * .12, v: u * 4}); else c.shock(cx, cy, u * 1.7, {t: t + .15, life: .5, col: col, w: u * .1});
    });
    c.later(T, function () { c.shakeList(4, .8, 0); }); for (i = 0; i < 7; i++) c.later(T + .7 + i * .1, (function (i) { return function () { dust(c, 9, [SEVEN[i][0], SEVEN[i][1]], {x: (X[order(i)] + X[order(i) + 1]) / 2, sx: w / 10, g: 0}); }; })(i));
  };
  own(N.rainbow, .02);

  /* ---------- кровотечение ---------- */
  N.bleed = function (c) {
    kit(c);
    var w = c.w, h = c.h, u = c.u, beats = [.15, .85, 1.75, 2.85], END = 3.2, base = c.piece(), col = ['#d8141e', '#ffb0a8'], X = [.3, .56, .76].map(function (k) { return w * (c.dir > 0 ? k : 1 - k); }), G = h + u * 2.3, i;
    c.sound('fin-bleed'); c.hitX = X[1];
    X.forEach(function (x, k) { var L = u * r(.7, 1); seam(c, K.curve([x + L * .5, h * .04, x + u * .1, h * .5, x - L * .5, h * .96], 8), .03 + k * .03, END, {w: u * .2, col: '#e0141e', dark: '#8a0f16', dur: .08, cool: .4, core: '#5a060c'}); });
    curtain(c, {t: .2, life: 3.3, len: h + u * 1.5, col: ['#a00c16', '#ff8a86'], al: .8, n: many(c, .9, 7, 15), y: h * .04});
    c.anim(base, [{filter: 'none', opacity: 1, transform: 'none'}, {filter: 'grayscale(.6) brightness(1.1)', opacity: 1, offset: .5, transform: 'none'}, {filter: 'grayscale(1) brightness(.7)', opacity: 1, offset: .86, transform: 'none'}, {filter: 'grayscale(1) brightness(.3)', opacity: 0, transform: 'translateY(' + px(u * .5) + ')'}], {dur: END + .6, ease: 'linear'});
    beats.forEach(function (t, k) {                          // удар сердца: двойная вспышка, волна по строке, брызги — каждый раз слабее
      var a = 1 - k * .22; [0, .2].forEach(function (z, j) {
        c.paint(function (g, s) { var e = s / .5, al = (e < .2 ? e / .2 : 1 - (e - .2) / .8) * (j ? .32 : .5) * a, q; c.clipCard(g); for (q = 0; q < 3; q++) glow(g, X[q], h * .5, u * (1.4 + 2.6 * eo(e)), '#ff2a30', al * 1.3, .8); g.fillStyle = rgba('#ff3a3a', al * .5); g.fillRect(0, 0, w, h); }, {wait: t + z, life: .5, add: !c.pale});
        c.shock(w * .5, h * .5, Math.min(w * .62, u * 6) * a * (j ? .6 : 1), {t: t + z, life: .6, col: ['#e01c26', '#ff9a94'], w: u * .12, ry: .4}); });
      X.forEach(function (x) { c.drops(x, h * .5, Math.round(13 * a), {t: t, v: u * 9 * a, a: -Math.PI / 2, s: 1.4, size: u * .13}); }); jolt(c, base, t, 0, u * .1 * a, .2); c.later(t, function () { c.shakeList(4 * a, .2, 0); });
    });
    c.paint(function (g, s) {                                 // лужа под строкой растёт, по ней круги от капель
      var R = Math.min(w * .5, u * 6) * (.15 + .85 * eo(s / 2.6)), a = Math.min(1, s / .3) * (s > END - .2 ? Math.max(0, 1 - (s - END + .2) / .9) : 1), Q = g.createRadialGradient(0, 0, 0, 0, 0, R), z; g.translate(w * .5, G); g.scale(1, .13); Q.addColorStop(0, rgba('#a80f18', .9 * a)); Q.addColorStop(.8, rgba('#5a060c', .85 * a)); Q.addColorStop(1, rgba('#5a060c', 0)); g.fillStyle = Q; g.beginPath(); g.arc(0, 0, R, 0, 7); g.fill(); g.lineWidth = u * .12; [.55, 1.35, 2.35].forEach(function (t, k) { z = (s + .4 - t) / .8; if (z > 0 && z < 1) { g.strokeStyle = rgba('#ff8a86', .8 * (1 - z) * a); g.beginPath(); g.arc((k - 1) * R * .4, 0, R * .5 * eo(z), 0, 7); g.stroke(); } }); g.fillStyle = rgba('#ff9a94', .35 * a); g.beginPath(); g.ellipse(-R * .3, -R * .3, R * .34, R * .16, 0, 0, 7); g.fill();
    }, {wait: .4, life: END + .4});
    [.55, 1.35, 2.35].forEach(function (t, k) { c.paint(function (g, s) { var y = h + (G - h) * s * s / .0676, x = w * .5 + (k - 1) * u * 2; g.fillStyle = '#c8141e'; g.beginPath(); g.moveTo(x, y - u * .3); g.quadraticCurveTo(x + u * .14, y, x, y + u * .08); g.quadraticCurveTo(x - u * .14, y, x, y - u * .3); g.fill(); glow(g, x - u * .03, y - u * .02, u * .1, '#ffd0cc', .9); }, {wait: t - .26, life: .26}); c.drops(w * .5 + (k - 1) * u * 2, G, 8, {t: t, v: u * 5, a: -Math.PI / 2, s: .8, size: u * .08}); });
    c.later(END, function () { dust(c, 22, c.pale ? ['#8a0f16'] : ['#ff7a78', '#d8141e', '#ffd0cc'], {g: u * .3}); });
  };
  own(N.bleed, .15);

  /* ---------- дыхание чудовищ ---------- */
  var BRE = {fire: ['#ff7a1a', '#fff0b8', '#c81e0a'], cold: ['#7ad4ff', '#ffffff', '#2f78c8'], acid: ['#a8e01e', '#f4ffb0', '#4a7a0a'], poison: ['#6ac84a', '#e2ffc0', '#2a5a2a'], lightning: ['#5aa8ff', '#ffffff', '#2a4ab8'], thunder: ['#8fb4ff', '#ffffff', '#3a4a8a'],
    necrotic: ['#a05ae8', '#ecd8ff', '#2a0a4a'], radiant: ['#ffd45a', '#fffbe6', '#b8780a'], force: ['#b070ff', '#f4e6ff', '#4a1c9a'], psychic: ['#ff5ad0', '#e0fbff', '#5a1c9a']}, OUT = 1.15;
  function breathe(c) {
    kit(c);
    var t = (c.hit && c.hit.t && c.hit.t[0]) || 'fire', p = BRE[t] || BRE.fire, w = c.w, h = c.h, u = c.u, d = c.dir, IN = .56, GO = .6, sx = d > 0 ? -u * .7 : w + u * .7, sy = h * .5, hold = c.piece(), i, R = [], L = w + u * 1.6, soft = {fire: .5, poison: .8, necrotic: .75, acid: .42}[t], wob = soft || .16, wv = soft ? 5.4 : 7;
    c.sound('fin-breath-' + (BRE[t] ? t : 'fire')); c.len = Math.min(12, c.len + OUT); c.hitX = d > 0 ? u : w - u;
    c.paint(function (g, s) {                                 // вдох: воздух втягивается спиралью, в пасти разгорается свет
      var k = cl(s / IN), j, z; glow(g, sx, sy, u * (1 + 1.4 * k * k), p[0], .9 * k); glow(g, sx, sy, u * .8 * k, p[1], k); for (j = 0; j < 26; j++) { z = (s * 2.1 + j / 26 + (j * .37) % 1) % 1; var a0 = (j * 2.4) % 3 - 1.5, q = [], e; for (e = 0; e <= 5; e++) { var f = Math.max(0, z - .2 * (1 - e / 5)), D = u * 5.4 * (1 - f * f), b = a0 * (1 - f * .4) + f * 1.2; q.push([sx + d * Math.cos(b * .7) * D, sy + Math.sin(b) * D * .5]); } trail(g, q, u * .09, c.pale ? p[2] : p[1], .7 * Math.sin(Math.PI * z) * Math.min(1, s / .1)); }
    }, {life: GO + .02, add: !c.pale});
    c.anim(hold, [{transform: 'translate(0px,0px)'}, {transform: 'translate(' + px(-d * u * .12) + ',0px) skewX(' + d * 5 + 'deg)', offset: .5}, {transform: 'translate(' + px(-d * u * .14) + ',0px) skewX(' + d * 6 + 'deg)', offset: .52, easing: 'cubic-bezier(.1,.8,.3,1)'}, {transform: 'translate(' + px(d * u * .2) + ',0px) skewX(' + -d * 7 + 'deg)', offset: .62}, {transform: 'translate(' + px(d * u * .14) + ',0px) skewX(' + -d * 5 + 'deg)'}], {dur: OUT, ease: 'ease-in-out'}); tremble(c, hold, OUT, OUT - GO, 1.3);
    // струя: слоистый конус — тёмная оболочка, цветное тело, белая сердцевина, по краям завихрения
    for (i = 0; i < 24; i++) R.push([i / 23 * 2 - 1, r(0, 6), r(8, 15), r(.82, 1.08), r(.8, 1.3)]);
    c.paint(function (g, s) {
      var Q = OUT - GO + .24, on = eo(s / .16), off = s > OUT - GO ? 1 - (s - OUT + GO) / .24 : 1, j; g.translate(sx, sy); g.scale(d, 1); function H1(k) { return u * .2 + (h * .5 + u * 1.15 - u * .2) * Math.pow(k, .75); }
      [[1.16, p[2], .5], [.9, p[0], .42], [.56, mix(p[0], p[1], .5), .5], [.26, p[1], .85]].forEach(function (z, m) { R.forEach(function (q, n) { if (n % (m === 3 ? 3 : m === 2 ? 2 : 1)) return; var len = L * q[3] * on, pts = [], e; for (e = 0; e <= 9; e++) { var k = e / 9; pts.push([len * k, q[0] * z[0] * H1(k) + Math.sin(k * wv - s * q[2] * 1.6 + q[1]) * u * wob * k]); } trail(g, pts, H1(.55) * [.34, .26, .2, .15][m] * q[4], z[1], z[2] * off * (m ? 1 : .8)); }); });
      var G = g.createLinearGradient(0, 0, L * on, 0); G.addColorStop(0, rgba(p[1], .85 * off)); G.addColorStop(.5, rgba(p[0], .4 * off)); G.addColorStop(1, rgba(p[0], 0)); g.fillStyle = G; g.beginPath(); g.moveTo(0, -u * .2); g.quadraticCurveTo(L * .4 * on, -H1(.5) * .7, L * on, -H1(1) * .8); g.lineTo(L * on, H1(1) * .8); g.quadraticCurveTo(L * .4 * on, H1(.5) * .7, 0, u * .2); g.fill(); glow(g, 0, 0, u * 2, p[0], off); glow(g, 0, 0, u, p[1], off);
    }, {wait: GO, life: OUT - GO + .24, add: !c.pale});
    c.jet({n: c.by(26, 40, 54), pal: [p[0], p[1]], x0: sx, y0: sy, reach: w * .95, s: .16, dur: .5, t: GO}); c.sparks(sx, sy, 50, {t: GO, v: w * 1.7, a: d > 0 ? 0 : Math.PI, s: .3, col: [p[0], p[1]], g: 0, life: .8, k: 1}); c.star(sx, sy, u * 2, [p[0], p[1]], GO, .24);
    if (t === 'cold') facets(c, sx, sy, 60, {t: GO, jit: .4, a: d > 0 ? 0 : Math.PI, s: .3, cols: ['#ffffff', '#9fdcff', '#3f8fcc'], size: u * .13, v: w * 1.5, long: 1.7, g: u}); if (t === 'lightning') for (i = 0; i < 9; i++) c.bolt([[sx, sy], [w * .5, h * r(-.6, 1.6)], [d > 0 ? w : 0, h * r(-.4, 1.4)]], {t: GO + i * .06, life: .16, w: u * .07, amp: u * .7, forks: 4, col: [p[0], p[1]]}); if (t === 'acid') c.drops(sx, sy, 60, {t: GO, v: w * 1.3, a: d > 0 ? 0 : Math.PI, s: .3, cols: [p[0], p[1], p[2]], size: u * .15}); if (t === 'poison' || t === 'necrotic') c.puff(sx, sy, 24, {t: GO, jit: .4, vx: d * w * 1.1, v: u * 2, size: u * .5, grow: u * 1.2, rgb: M.rgb(p[0]), al: .2, life: .9}); if (t === 'thunder') for (i = 0; i < 5; i++) c.shock(sx + d * w * (.1 + i * .2), sy, u * (1 + i * .3), {t: GO + i * .07, life: .4, ry: 1.3, col: [p[0], p[1]], w: u * .12});
    glaze(c, hold, GO, 'linear-gradient(' + (d > 0 ? 90 : 270) + 'deg,' + rgba(p[1], .8) + ',' + rgba(p[0], .5) + ')', .2); c.later(GO, function () { c.shakeList(4, OUT - GO, 0); }); hideAt(c, hold, OUT); c.later(OUT, function () { FX.finalRun(c, F['type:' + t] || F['type:fire'])(c); });
  }
  own(breathe, OUT);
  ['w:breath', 'n:breath'].forEach(function (key) { if (F[key]) { F[key].fam = key; F[key].opts = {}; N[key] = breathe; } });
})();
