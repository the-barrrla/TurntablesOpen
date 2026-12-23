/* Ролики урона от окружения и ловушек: падение, шипы, дротик, валун, огненные струи, лава, утопление, мороз, жара, кислотная ванна, яд, кровотечение.
   Ключи «e:<id>»; выбираются в форме действия («Окружение») или в простой форме урона. Рисует движок ударов static/fx-strike.js.
   Подключается после fx-spells.js. */
(function () {
  'use strict';
  var FX = window.FX;
  if (!FX || !FX.DMG || !FX.DMG.TYPE) return;
  var DMG = FX.DMG, S = DMG.strike, C = DMG.C, TYPE = DMG.TYPE, MAT = DMG.MAT, M = DMG.math, r = M.r, eo = M.eo, ei = M.ei, rgba = M.rgba, tn = FX.tone, noise = FX.noise, nz = FX.nz, TUNES = FX.TUNES;
  var TREMBLE = ['fx-nudge', 'fx-tremble', 'fx-tremble'], SWAY = ['fx-nudge', 'fx-sway', 'fx-sway'];

  // жидкость поднимается снизу и колышется: лава, кислота, вода; o: col [цвет, свет], h — доля высоты, life, crust — корка поверх
  function pool(c, o) {
    var p = r(0, 6), k = c.u * .05;
    c.paint(function (g, s) {
      var up = eo(s / .35), a = s > o.life - .45 ? (o.life - s) / .45 : 1, y = c.h * (1 - o.h * up), i, x, q = g.createLinearGradient(0, y, 0, c.h);
      function edge(d) { for (i = 0; i <= 24; i++) { x = c.w * i / 24; g[i ? 'lineTo' : 'moveTo'](x, y + d + Math.sin(x / c.u * 3.4 + s * 4.5 + p) * k + Math.sin(x / c.u * 7 - s * 6) * k * .5); } }
      c.clipCard(g); q.addColorStop(0, rgba(o.col[1], .9 * a)); q.addColorStop(.14, rgba(o.col[0], (o.top || .85) * a)); q.addColorStop(1, rgba(o.deep || o.col[0], (o.al || .8) * a));
      g.fillStyle = q; g.beginPath(); edge(0); g.lineTo(c.w, c.h); g.lineTo(0, c.h); g.closePath(); g.fill();
      g.strokeStyle = rgba(o.col[1], a); g.lineWidth = c.u * .035; g.beginPath(); edge(0); g.stroke();
      if (o.crust) { g.fillStyle = rgba('#2a0c06', .8 * a); for (i = 0; i < 9; i++) { x = c.w * (i + .5) / 9 + Math.sin(i * 7) * 12; g.beginPath(); g.ellipse(x, y + c.u * (.13 + .09 * (i % 3)) + Math.sin(s * 4 + i) * 2, c.u * (.09 + .04 * (i % 2)), c.u * .03, 0, 0, 7); g.fill(); } }
    }, {life: o.life});
  }
  function spike(c, x, H, w, t) {                                // шип из пола
    c.paint(function (g, s) {
      var h = s < .06 ? eo(s / .06) * 1.12 : 1.12 - .12 * M.cl((s - .06) / .08), dn = s > .75 ? ei((s - .75) / .3) : 0, y = c.h + 3, L = H * h * (1 - dn), q = g.createLinearGradient(x - w, 0, x + w, 0);
      q.addColorStop(0, '#59616d'); q.addColorStop(.42, '#f4f8fd'); q.addColorStop(.55, '#aab4c2'); q.addColorStop(1, '#4a525e'); g.fillStyle = q; g.beginPath(); g.moveTo(x - w, y); g.lineTo(x, y - L); g.lineTo(x + w, y); g.closePath(); g.fill();
      g.fillStyle = 'rgba(176,26,34,' + (.9 * (1 - dn)).toFixed(3) + ')'; g.beginPath(); g.moveTo(x - w * .3, y - L * .7); g.lineTo(x, y - L); g.lineTo(x + w * .3, y - L * .7); g.closePath(); if (s > .05) g.fill();
    }, {wait: t, life: 1.05});
  }

  var ENV = {
    // падение: карточка летит вниз (fx-drop) и бьётся о землю на 0,38 с
    fall: S({host: ['fx-nudge', 'fx-drop', 'fx-drop'], sound: 'dmg-fall'}, function (c) {
      var t = c.tier ? .38 : .08, i;
      for (i = 0; i < c.by(4, 12, 18); i++) { var x = r(0, 1) * c.w, y = r(.2, 1) * c.h; c.thrust(x, y, x, y - c.u * r(.4, .9), {t: r(0, Math.max(.02, t - .14)), w: c.u * .011, hole: 0, gl: .01, dur: .12}); }      // воздух свистит мимо
      c.shock(c.x, c.h, c.u * c.by(1.2, 2.3, 3.4), {t: t, col: C.stone, w: c.u * .14, life: .65, ry: .22}); c.cracks(c.x, c.h - 3, {t: t, n: c.by(6, 9, 13), len: c.u * c.by(.6, 1.1, 1.7), flat: .55, life: 1.15});
      c.puff(c.x, c.h, c.by(7, 15, 24), {t: t, sx: c.w * .34, v: c.u * 2.6, vy: -16, size: c.u * .24, grow: c.u * .5, al: .36, life: 1.1}); c.chips(c.x, c.h, c.by(6, 15, 26), {t: t, v: c.u * 5, size: c.u * .05, cols: MAT.rock, a: -1.57, s: 1.2});
      c.star(c.x, c.h - 4, c.u * c.by(.4, .65, .9), C.stone, t, .16); if (c.tier) c.drops(c.x, c.h - c.u * .2, c.by(0, 6, 12), {t: t + .02, v: c.u * 3, size: c.u * .05});
    }),
    // шипы: выстреливают по очереди, 0,04–0,30 с
    'trap-spikes': S({host: ['fx-nudge', 'fx-shake', 'fx-knock'], sound: 'dmg-spikes'}, function (c) {
      var n = c.by(3, 5, 7), i, H = Math.max(c.h * .75, c.u * c.by(.55, .8, 1.05));
      for (i = 0; i < n; i++) { var x = c.w * (.12 + .76 * (i + .5) / n) + r(-6, 6), h = H * r(.75, 1.1), t = c.dir > 0 ? i * .05 : (n - 1 - i) * .05; spike(c, x, h, c.u * .075, t); c.drops(x, c.h - h, c.by(2, 4, 6), {t: t + .05, a: -1.57, s: .7, v: c.u * 3.2, size: c.u * .05}); c.sparks(x, c.h, 3, {t: t, a: -1.57, s: .7, v: c.u * 4, life: .3}); c.puff(x, c.h, 1, {t: t, size: c.u * .12, al: .3}); }
    }),
    'trap-dart': S({host: ['fx-nudge', 'fx-shake', 'fx-shake'], sound: 'dmg-trap-dart'}, function (c) {
      c.also(DMG.recipe({k: 'w', s: 'dart', t: []}), 0); c.bloom(c.x, c.y, c.u * c.by(.35, .55, .75), C.poison[0], .27, .9, .8);
      c.bubbles(c.by(4, 8, 12), {t: .3, x: c.x, sx: c.u * .28, y: c.y, size: c.u * .05, col: C.poison}); c.puff(c.x, c.y, c.by(2, 4, 6), {t: .28, size: c.u * .16, rgb: '96,190,70', al: .34, vy: -c.u * .2});
    }),
    // валун прокатывается по карточке: наезжает на 0,24 с
    'trap-boulder': S({host: ['fx-push', 'fx-push', 'fx-shake-big'], sound: 'dmg-boulder'}, function (c) {
      var R = c.u * c.by(.36, .5, .66), d = c.dir, x0 = d > 0 ? Math.max(-R * 1.4, c.x - c.u * 3) : Math.min(c.w + R * 1.4, c.x + c.u * 3), v = (c.x - x0) / .24, spots = [], i; for (i = 0; i < 9; i++) spots.push([r(-.6, .6), r(-.6, .6), r(.1, .24)]);
      c.paint(function (g, s) {
        var x = x0 + v * s, y = c.h - R * .82 + Math.sin(s * 30) * 2, q = g.createRadialGradient(x - R * .35, y - R * .4, R * .1, x, y, R); if (d > 0 ? x > c.w + R * 2 : x < -R * 2) return;
        g.fillStyle = 'rgba(0,0,0,.4)'; g.beginPath(); g.ellipse(x, c.h - 2, R * .95, R * .16, 0, 0, 7); g.fill();
        q.addColorStop(0, '#cfc7ba'); q.addColorStop(.5, '#8a8175'); q.addColorStop(1, '#3a342d'); g.fillStyle = q; g.beginPath(); g.arc(x, y, R, 0, 7); g.fill();
        g.save(); g.beginPath(); g.arc(x, y, R, 0, 7); g.clip(); g.translate(x, y); g.rotate(s * v / R); g.fillStyle = 'rgba(40,34,28,.5)'; spots.forEach(function (p) { g.beginPath(); g.ellipse(p[0] * R, p[1] * R, p[2] * R, p[2] * R * .6, p[0] * 3, 0, 7); g.fill(); }); g.restore();
      }, {life: Math.min(1.1, (c.w + c.u * 3) / Math.abs(v))});
      c.dent(c.x, c.y, c.u * c.by(.4, .62, .85), .24, 1.1); c.star(c.x, c.y, c.u * c.by(.4, .6, .8), C.stone, .24, .16); c.cracks(c.x, c.h * .8, {t: .24, n: c.by(5, 8, 12), len: c.u * c.by(.5, .8, 1.2), flat: .6}); c.chips(c.x, c.h, c.by(6, 14, 24), {t: .24, v: c.u * 5, size: c.u * .06, cols: MAT.rock});
      for (i = 0; i < 6; i++) c.puff(x0 + v * i * .08, c.h, 2, {t: i * .08, size: c.u * .2, v: c.u * .6, al: .36});
    }),
    // струи огня из стены: 0,02 с, вторая и третья — следом
    'trap-fire': S({host: TREMBLE, sound: 'dmg-trap-fire', c: C.fire[0]}, function (c) {
      var n = c.by(1, 2, 3), i; for (i = 0; i < n; i++) c.jet({t: i * .1, n: c.by(20, 30, 38), pal: C.fire, s: .16, reach: c.u * 6, y0: c.h * (i + .7) / (n + .4), dur: .55, x0: c.dir > 0 ? Math.max(-6, c.x - c.u * 3.4) : Math.min(c.w + 6, c.x + c.u * 3.4)}); c.also(TYPE.fire, .16, c.tier === 2 ? 1 : 0);
    }),
    lava: S({host: TREMBLE, sound: 'dmg-env-lava', c: '#ff5a1a'}, function (c) {
      var life = c.by(1.2, 1.5, 1.65); pool(c, {col: ['#ff4a12', '#ffd27a'], deep: '#a81a04', h: c.by(.36, .55, .8), life: life, al: .7, top: .8, crust: 1}); c.fire(Math.round(c.w / c.u * 2.4), {t: .2, y: c.h * (1 - c.by(.36, .55, .8)) + 6, h: c.u * c.by(.25, .42, .6), life: life - .3});
      c.sparks(c.x, c.h * .5, c.by(8, 18, 30), {t: .15, col: C.fire, a: -1.57, s: .9, v: c.u * 3.6, life: .9, g: 260}); c.bubbles(c.by(3, 7, 11), {t: .3, col: ['#ff7a1a', '#ffe9a8'], size: c.u * .07, y: c.h * .6, sy: c.h * .2, x: c.x, sx: c.w * .4, v: .4}); c.wash('#ff5a1a', 0, life, .5, true); c.puff(c.x, c.h * .3, c.by(2, 5, 8), {t: .4, sx: c.w * .4, vy: -c.u * .5, size: c.u * .2, rgb: '56,40,36', al: .34, jit: .5});
    }),
    // утопление: вода смыкается над карточкой, пузыри уходят вверх
    drowning: S({host: SWAY, sound: 'dmg-env-drown', c: '#58a6ff'}, function (c) {
      var life = c.by(1.3, 1.55, 1.65); pool(c, {col: ['#2f7fd0', '#d6f0ff'], deep: '#0c2f6a', h: c.by(.6, 1.02, 1.1), life: life, al: .34, top: .46}); c.bubbles(c.by(9, 20, 32), {t: .15, col: ['#8fc8ff', '#ffffff'], size: c.u * .07, v: 1.7, jit: .9, y: c.h * .85, sy: c.h * .15, x: c.x, sx: c.w * .4}); c.drops(c.x, c.h * .4, c.by(6, 12, 18), {v: c.u * 3, a: -1.57, s: 1.1, size: c.u * .05, cols: ['#d6f0ff', '#7cc0f0', '#ffffff']}); c.wash('#1a4a94', .1, life - .1, .4, true);
    }),
    // мороз: вьюга метёт поперёк, иней ползёт по карточке
    'cold-exposure': S({host: ['fx-nudge', 'fx-shiver-long', 'fx-shiver-long'], sound: 'dmg-env-cold', c: C.cold[0]}, function (c) {
      var i, d = c.dir; c.wash('#cfeaff', 0, 1.6, c.by(.3, .5, .7), true); c.rime(Math.round(c.w / c.u * c.by(1.4, 2.6, 3.6)) + 2, {life: 1.6});
      for (i = 0; i < c.by(24, 48, 80); i++) c.add({shape: 'flake', x: d > 0 ? r(-60, c.w * .7) : r(c.w * .3, c.w + 60), y: r(-.2, 1) * c.h, vx: d * c.u * r(2.4, 5.4), vy: c.u * r(0, .7), wob: 40, s: c.u * r(.022, .05), spinV: r(-8, 8), life: r(.5, 1), wait: r(0, .75), color: c.pale ? '#6fb2e0' : pick3()});
      c.puff(d > 0 ? 0 : c.w, c.y, c.by(5, 10, 15), {sy: c.h * .4, vx: d * c.u * 4.4, v: 60, size: c.u * .3, grow: c.u * .3, rgb: '214,238,255', al: .24, jit: .8, life: .9}); function pick3() { return M.pick(['#ffffff', '#e2f4ff', '#bfe4fa']); }
      if (c.tier) { c.ice(2, c.h, -.9, c.u * c.by(.3, .45, .65), {t: .3, n: 5, life: 1.2}); c.ice(c.w - 2, c.h, -2.2, c.u * c.by(.3, .45, .65), {t: .4, n: 5, life: 1.2}); }
    }),
    // жара: воздух плывёт, карточка выцветает, поднимается марево
    'heat-exposure': S({host: SWAY, sound: 'dmg-env-heat', c: C.fire[0]}, function (c) {
      c.wash('#ffb04a', 0, 1.65, c.by(.35, .55, .75), true); c.bloom(c.w * .5, -c.u * .1, c.w * .5, '#ffd27a', 0, 1.5, c.by(.35, .5, .65));
      c.paint(function (g, s) { var a = Math.sin(Math.PI * s / 1.6) * .5, i, y, x; c.clipCard(g); g.lineWidth = c.u * .05; for (i = 0; i < 7; i++) { y = c.h * (1.15 - ((s * .55 + i / 7) % 1) * 1.3); g.strokeStyle = rgba('#fff0c8', a * (.4 + .3 * (i % 2))); g.beginPath(); for (x = 0; x <= c.w; x += 8) g[x ? 'lineTo' : 'moveTo'](x, y + Math.sin(x / c.u * 5 + s * 7 + i) * c.u * .06); g.stroke(); } }, {life: 1.6, add: !c.pale});
      c.puff(c.x, c.h, c.by(4, 8, 12), {sx: c.w * .45, vy: -c.u * .7, size: c.u * .22, rgb: '255,226,170', al: .22, jit: .8, life: 1.1}); c.motes(c.by(5, 10, 16), {cols: ['#ffd27a', '#ff9a3a'], size: c.u * .024, jit: .9});
    }),
    'acid-bath': S({host: TREMBLE, sound: 'dmg-env-acid', c: C.acid[0]}, function (c) {
      var i, life = c.by(1.2, 1.5, 1.65); pool(c, {col: C.acid, deep: '#4a7a08', h: c.by(.36, .56, .82), life: life, al: .62, top: .8}); c.bubbles(c.by(8, 18, 30), {t: .15, col: C.acid, size: c.u * .065, jit: .9, y: c.h * .7, sy: c.h * .25, x: c.x, sx: c.w * .42}); c.puff(c.x, c.h * .4, c.by(5, 10, 16), {t: .2, sx: c.w * .4, vy: -c.u * .6, size: c.u * .2, rgb: '214,240,150', al: .28, jit: .8});
      for (i = 0; i < c.by(2, 4, 6); i++) c.eaten(r(.08, .92) * c.w, c.h * r(.3, .8), c.u * r(.1, .2), C.acid, .15 + i * .1, 1.1); c.drops(c.x, c.h * .5, c.by(6, 12, 20), {v: c.u * 3, a: -1.57, s: 1, size: c.u * .055, cols: C.acid});
    }),
    'poison-potion': S({host: SWAY, sound: 'dmg-env-poison', c: C.poison[0]}, function (c) {      // яд изнутри: зелень проступает толчками
      [0, .5].forEach(function (t) { c.wash('#4a9a3a', t, .75, c.by(.4, .65, .85), true); c.bloom(c.x, c.y, c.u * c.by(.6, .9, 1.2), C.poison[0], t, .6, .7); }); c.vein(0, c.h * .2, c.x, c.y, {t: .1, col: '#2f6a24', w: c.u * .025, life: 1.4}); c.vein(c.w, c.h * .8, c.x, c.y, {t: .16, col: '#2f6a24', w: c.u * .025, life: 1.4}); c.bubbles(c.by(7, 14, 22), {col: C.poison, size: c.u * .055, jit: .9}); c.puff(c.x, c.y, c.by(3, 6, 9), {size: c.u * .22, sx: c.u * .5, rgb: '96,190,70', al: .3, vy: -c.u * .3, jit: .5});
    }),
    // кровотечение: капли бегут по карточке, в такт сердцу — 0,05 и 0,60 с
    bleed: S({host: ['fx-nudge', 'fx-nudge', 'fx-sway'], sound: 'dmg-env-bleed', c: C.blood[0]}, function (c) {
      [.02, .6].forEach(function (t, i) { c.wash('#8a0f18', t, .6, c.by(.3, .5, .7) * (i ? .8 : 1), true); }); c.drips(c.by(4, 8, 13), {t: .04, col: ['#b01a22', '#ff8a7a'], len: c.h * 1.05, w: c.u * .034, life: 1.5}); c.drops(c.x, c.y, c.by(4, 8, 13), {t: .02, v: c.u * 2.2, size: c.u * .06}); c.drops(c.x, c.y, c.by(2, 5, 9), {t: .6, v: c.u * 1.8, size: c.u * .055});
    })
  };
  Object.keys(ENV).forEach(function (id) { DMG.add('e:' + id, ENV[id]); });
  DMG.env = Object.keys(ENV);

  /* ---------- звук ---------- */
  function v(tier) { return tier === 'light' ? .55 : tier === 'heavy' ? 1.3 : 1; }
  TUNES['dmg-fall'] = function (a, t) { var k = v(t), i; tn(a, 70, .3, .4, 'sine', .6 * k, 35); noise(a, .3, .15, .3 * k, 350); for (i = 0; i < 3; i++) noise(a, .5 + i * .08, .03, .1 * k, 2000 + i * 600); nz(a, 0, .3, .06 * k, 800, 300); };
  TUNES['dmg-spikes'] = function (a, t) { var k = v(t), n = t === 'light' ? 3 : t === 'normal' ? 5 : 8, i; for (i = 0; i < n; i++) { noise(a, i * .02, .03, .2 * k, 2200 + i * 150); tn(a, 520, i * .02, .05, 'triangle', .04 * k, 260); } tn(a, 110, .1, .12, 'sine', .15 * k, 70); };
  TUNES['dmg-trap-dart'] = function (a, t) { var k = v(t); if (TUNES['dmg-dart']) TUNES['dmg-dart'](a, t); tn(a, 130, .33, .15, 'sine', .1 * k, 220); };
  TUNES['dmg-boulder'] = function (a, t) { var k = v(t); nz(a, 0, .5, .3 * k, 150, 350, 'lowpass'); tn(a, 55, 0, .5, 'sawtooth', .05 * k, 70); tn(a, 60, .22, .45, 'sine', .55 * k, 30); noise(a, .22, .12, .3 * k, 350); };
  TUNES['dmg-env-lava'] = function (a, t) { var k = v(t), i; for (i = 0; i < 6; i++) tn(a, 90 + Math.random() * 60, i * .18 + Math.random() * .1, .18, 'sine', .15 * k, 200); nz(a, 0, .6, .25 * k, 200, 900, 'lowpass'); };
  TUNES['dmg-env-drown'] = function (a, t) { var k = v(t), i; nz(a, 0, 1, .2 * k, 500, 300, 'lowpass'); for (i = 0; i < 5; i++) tn(a, 150, i * .2 + Math.random() * .1, .14, 'sine', .12 * k, 340); };
  TUNES['dmg-env-cold'] = function (a, t) { var k = v(t); nz(a, 0, 1.2, .08 * k, 500, 900); if (TUNES['dmg-cold']) TUNES['dmg-cold'](a, 'light'); };
  TUNES['dmg-env-heat'] = function (a, t) { var k = v(t); nz(a, 0, 1.4, .1 * k, 4000, 6000, 'highpass'); tn(a, 90, 0, .8, 'sine', .08 * k, 70); };
  TUNES['dmg-env-bleed'] = function (a, t) { var k = v(t), i; for (i = 0; i < (t === 'light' ? 2 : t === 'normal' ? 4 : 7); i++) tn(a, 900 - i * 40, .1 + i * .13, .06, 'sine', .05 * k, 500); tn(a, 80, 0, .3, 'sine', .15 * k, 60); };
  // своя запись есть у каждой ловушки; без файла — синтез похожего вида урона
  [['trap-fire', 'fire'], ['env-acid', 'acid'], ['env-poison', 'poison']].forEach(function (x) { TUNES['dmg-' + x[0]] = function (a, tier) { TUNES['dmg-' + x[1]](a, tier); }; });
})();
