/* Ролики урона по виду: огонь, холод, электричество, звук, кислота, яд, некротика, излучение, силовое поле, психический. Рисует движок ударов
   static/fx-strike.js. Вид читается по цвету, форме и движению карточки, даже без звука. Ключ — «type:<вид>»; те же ролики слабее звучат
   вторым слоем под заклинаниями (fx-spells.js) и ловушками (fx-env.js): c.also(ролик, миг, сила). Подключается после fx-ranged.js. */
(function () {
  'use strict';
  var FX = window.FX;
  if (!FX || !FX.DMG || !FX.DMG.strike) return;
  var DMG = FX.DMG, S = DMG.strike, C = DMG.C, M = DMG.math, r = M.r, tn = FX.tone, noise = FX.noise, nz = FX.nz;
  var ICE = ['#ffffff', '#cdeeff', '#8fd0f2'];
  DMG.MAT.ice = ICE;
  function by(t, a, b, c) { return t === 'light' ? a : t === 'normal' ? b : c; }

  var R = {
    // огонь: вспышка, языки пламени по нижнему краю, копоть и дым
    fire: S({host: ['fx-nudge', 'fx-tremble', 'fx-tremble'], sound: 'dmg-fire', c: C.fire[0]}, function (c) {
      var span = c.by(.34, 1, 1), x0 = span < 1 ? Math.max(0, c.x - c.w * span / 2) : 0, x1 = span < 1 ? Math.min(c.w, c.x + c.w * span / 2) : c.w;
      c.bloom(c.x, c.y, c.u * c.by(.7, 1.2, 1.7), C.fire[0], 0, .45, c.by(.7, .9, 1)); c.wash(C.fire[0], 0, c.by(.7, 1.1, 1.5), c.by(.25, .5, .7), true);
      c.fire(Math.round((x1 - x0) / (c.u * .3)) + 2, {t: .03, x0: x0, x1: x1, h: c.u * c.by(.4, .72, 1.1), life: c.by(.8, 1.2, 1.5)});
      c.sparks(c.x, c.y, c.by(6, 14, 24), {t: .02, col: C.fire, v: c.u * c.by(2.6, 3.8, 5), g: 120, life: .8});
      if (c.tier) c.puff(c.x, c.h * .3, c.by(0, 5, 9), {t: .45, sx: c.w * .35, vy: -c.u * .5, v: 30, size: c.u * .2, grow: c.u * .3, rgb: '56,48,46', al: .34, jit: .5, life: 1});
      if (c.tier === 2) { c.fire(5, {t: .1, x0: 0, x1: c.u * .3, y: c.h * .78, h: c.u * .9, life: 1.2, soft: 1}); c.fire(5, {t: .1, x0: c.w - c.u * .3, x1: c.w, y: c.h * .78, h: c.u * .9, life: 1.2, soft: 1}); c.wash('#1a0a04', .7, .9, .5, true); }
    }),
    // холод: иней ползёт от краёв, из точки удара и углов растут кристаллы, в конце тяжёлого удара лёд лопается
    cold: S({host: ['fx-nudge', 'fx-shiver', 'fx-shiver'], sound: 'dmg-cold', c: C.cold[0]}, function (c) {
      var L = c.u * c.by(.34, .5, .68), life = c.by(1, 1.3, 1.15), y = c.h + 2;
      c.bloom(c.x, c.y, c.u * c.by(.6, .95, 1.3), C.cold[0], 0, .4, .8); c.wash(C.cold[0], 0, life, c.by(.2, .38, .55), true); c.rime(Math.round(c.w / c.u * c.by(1, 2.2, 3)) + 1, {life: life + .2});
      c.ice(c.x, c.y, -Math.PI / 2, L * .9, {t: .02, n: c.by(5, 7, 9), fan: 2.6, life: life});
      if (c.tier) { c.ice(c.u * .1, y, -.85, L, {t: .07, n: 5, life: life}); c.ice(c.w - c.u * .1, y, -2.3, L, {t: .1, n: 5, life: life}); c.ice(c.w * .3, y, -1.5, L * .7, {t: .13, n: 4, life: life}); c.ice(c.w * .72, y, -1.6, L * .75, {t: .15, n: 4, life: life}); }
      if (c.tier === 2) { c.ice(0, -2, .8, L * .9, {t: .1, n: 5, life: life}); c.ice(c.w, -2, 2.35, L * .9, {t: .12, n: 5, life: life}); }
      c.chips(c.x, c.y, c.by(4, 9, 14), {t: .03, v: c.u * 3.6, size: c.u * .045, cols: ICE, a: -1.57, s: 2, g: 500}); c.puff(c.x, c.h, c.by(3, 7, 10), {t: .1, sx: c.w * .4, v: 40, vy: -4, size: c.u * .22, grow: c.u * .25, rgb: '205,236,255', al: .26, life: 1.2, jit: .3});
      c.motes(c.by(3, 8, 12), {t: .1, cols: ICE, size: c.u * .022, v: .4});
      if (c.tier === 2) { c.cracks(c.x, c.y, {t: 1.0, n: 8, len: c.u * .9, glow: '#bfeaff', life: .35}); c.chips(c.x, c.y, 34, {t: 1.1, v: c.u * 5, size: c.u * .07, cols: ICE, a: -1.57, s: 2.4, life: .8}); c.bloom(c.x, c.y, c.u, C.cold[0], 1.08, .25, .7); }
    }),
    // электричество: разряд сквозь карточку, дуги по кромке, искры
    lightning: S({host: ['fx-nudge', 'fx-jitter', 'fx-jitter'], sound: 'dmg-lightning', c: C.lightning[0]}, function (c) {
      var n = c.by(1, 1, 2), i;
      for (i = 0; i < n; i++) {
        var t = i * .2, x = c.x + (i ? c.dir * c.u * .7 : 0);
        c.bolt([[x + r(-.6, .6) * c.u, -c.u * .9], [x, c.y], [x + r(-.5, .5) * c.u, c.h + c.u * .1]], {t: t, w: c.u * c.by(.024, .038, .05), life: c.by(.24, .34, .38), forks: c.by(1, 3, 5)});
        c.bloom(x, c.y, c.u * c.by(.7, 1.1, 1.5), C.lightning[0], t, .3); c.wash('#dff0ff', t, .16, c.by(.2, .42, .6)); c.star(x, c.y, c.u * c.by(.3, .46, .6), C.lightning, t, .13);
        c.sparks(x, c.y, c.by(8, 16, 22), {t: t + .02, col: C.lightning, v: c.u * 6, life: .55});
      }
      for (i = 0; i < c.by(2, 5, 9); i++) { var top = Math.random() < .5, a = r(.05, .8) * c.w; c.bolt([[a, top ? 1 : c.h - 1], [a + c.u * r(.3, .6), top ? 1 : c.h - 1]], {t: r(.08, .75), w: c.u * .014, life: r(.1, .2), amp: c.u * .1}); }
      c.wash(C.lightning[0], .1, .7, c.by(.15, .3, .4), true);
    }),
    // звук: волны давления, контур карточки дребезжит, пыль со всех краёв
    thunder: S({host: ['fx-nudge', 'fx-push', 'fx-shake-big'], sound: 'dmg-thunder', c: C.thunder[0]}, function (c) {
      var n = c.by(2, 3, 4), i, amp = c.by(1.5, 3.5, 6), life = c.by(.5, .75, 1);
      c.dent(c.x, c.y, c.u * c.by(.4, .6, .85), 0, .9); c.bloom(c.x, c.y, c.u * c.by(.5, .8, 1.1), C.thunder[0], 0, .26, .8);
      for (i = 0; i < n; i++) c.shock(c.x, c.y, c.u * c.by(1.1, 1.8, 2.6) * (1 + i * .16), {t: i * .085, col: C.thunder, w: c.u * .16, life: .55, ry: .75});
      c.paint(function (g, s) {                                 // контур двоится и дрожит
        var a = 1 - s / life, i2, q;
        for (i2 = 0; i2 < 3; i2++) { q = Math.sin(s * 95 + i2 * 2.1) * amp * a * (i2 + 1) * .7; g.strokeStyle = rgbaT((.6 - i2 * .15) * a); g.lineWidth = 1.6; g.beginPath(); if (g.roundRect) g.roundRect(q, -q * .6, c.w, c.h, c.rad); else g.rect(q, -q * .6, c.w, c.h); g.stroke(); }
      }, {life: life});
      function rgbaT(a) { return M.rgba(c.pale ? '#5b6a86' : C.thunder[0], a); }
      c.puff(c.x, c.h, c.by(4, 9, 14), {sx: c.w * .45, v: c.u * 1.2, vy: -c.u * .3, size: c.u * .16, al: .3}); c.puff(c.x, 0, c.by(2, 6, 9), {sx: c.w * .45, v: c.u, vy: 10, size: c.u * .12, al: .24});
      c.chips(c.x, c.h, c.by(3, 9, 16), {v: c.u * 3.4, size: c.u * .035, cols: DMG.MAT.rock});
    }),
    // кислота: всплеск, пятна проедают карточку, сверху ползут потёки, шипит пар
    acid: S({host: ['fx-nudge', 'fx-tremble', 'fx-tremble'], sound: 'dmg-acid', c: C.acid[0]}, function (c) {
      var i, n = c.by(2, 4, 7);
      c.bloom(c.x, c.y, c.u * c.by(.5, .8, 1.1), C.acid[0], 0, .35, .7); c.drops(c.x, c.y, c.by(8, 18, 30), {v: c.u * c.by(2.6, 3.6, 4.8), size: c.u * .075, cols: ['#a8dc28', '#d6f56a', '#7fb814'], life: .9});
      c.eaten(c.x, c.y, c.u * c.by(.16, .24, .32), C.acid, 0, c.by(1.1, 1.4, 1.6));
      for (i = 1; i < n; i++) c.eaten(c.x + r(-1, 1) * c.u * 1.1, c.h * r(.2, .85), c.u * r(.07, .16), C.acid, .06 + i * .05, r(.9, 1.3));
      c.drips(c.by(2, 5, 8), {t: .05, col: C.acid, len: c.h * 1.05, w: c.u * .035}); c.bubbles(c.by(4, 9, 15), {t: .1, x: c.x, sx: c.u * .9, y: c.y + c.u * .1, sy: c.u * .25, size: c.u * .05, col: C.acid, v: .8, jit: .8});
      c.puff(c.x, c.y, c.by(2, 5, 9), {t: .15, sx: c.u * .6, vy: -c.u * .55, size: c.u * .16, rgb: '214,240,150', al: .24, jit: .6}); c.wash(C.acid[0], 0, 1.1, c.by(.12, .28, .42), true);
    }),
    // яд: зелёный туман заволакивает, пузыри
    poison: S({host: ['fx-nudge', 'fx-sway', 'fx-sway'], sound: 'dmg-poison', c: C.poison[0]}, function (c) {
      c.puff(c.x, c.y, c.by(6, 14, 22), {sx: c.u * .5, sy: c.u * .2, v: c.u * c.by(1.4, 2.2, 3), vy: -c.u * .15, size: c.u * .26, grow: c.u * .5, rgb: '96,190,70', al: .3, life: 1.25, jit: .2});
      c.puff(c.x, c.h, c.by(3, 8, 12), {t: .12, sx: c.w * .45, v: 40, vy: -c.u * .35, size: c.u * .26, grow: c.u * .35, rgb: '70,150,60', al: .3, life: 1.2, jit: .4});
      c.drops(c.x, c.y, c.by(5, 11, 18), {v: c.u * 2.6, size: c.u * .055, cols: ['#8be06a', '#5aa84a', '#c8f79a']}); c.bubbles(c.by(5, 12, 20), {t: .08, size: c.u * .06, col: C.poison, jit: .8, y: c.h * .75, sy: c.h * .3, x: c.x, sx: c.w * .32});
      c.wash(C.poison[0], 0, 1.4, c.by(.18, .4, .6), true); if (c.tier === 2) c.wash('#2c5a1e', .5, 1, .5, true);
    }),
    // некротика: карточка тускнеет, от краёв ползут чёрные жилы, наверх уходят бледные клочья жизни
    necrotic: S({host: ['fx-nudge', 'fx-sag', 'fx-sag'], sound: 'dmg-necrotic', c: C.necrotic[0], html: function (t, sh) { return '<i class="fxd-drain" style="--d:' + sh.toFixed(2) + 's;--dur:' + by(t, .9, 1.4, 1.65) + 's;--g:' + by(t, .4, .6, .8) + '"></i>'; }}, function (c) {
      var e = [[0, 0], [c.w, 0], [0, c.h], [c.w, c.h], [c.w * .5, 0], [c.w * .5, c.h]].slice(0, c.by(2, 4, 6)), life = c.by(1, 1.4, 1.6);
      c.wash('#2a0f42', 0, life, c.by(.35, .55, .75), true);
      e.forEach(function (p) { [['#0d0416', .034, 0], [C.necrotic[0], .014, .02]].forEach(function (q) { c.vein(p[0], p[1], c.x, c.y, {t: q[2], col: q[0], w: c.u * q[1] * c.by(.8, 1, 1.25), life: life, glow: q[0] !== '#0d0416'}); }); });
      c.puff(c.x, c.y, c.by(4, 9, 14), {sx: c.u * .5, v: c.u * .8, vy: -c.u * .2, size: c.u * .2, grow: c.u * .3, rgb: '34,12,52', al: .5, life: 1.1, jit: .25});
      c.motes(c.by(5, 12, 20), {t: .2, x: c.x, sx: c.u * .7, y: c.y, sy: c.u * .2, cols: ['#e2ccff', '#b78cf0', '#ffffff'], size: c.u * .03, v: 1.5, life: 1.1, jit: .6});
      c.bloom(c.x, c.y, c.u * c.by(.35, .55, .8), C.necrotic[0], .02, .5, .8);
    }),
    // излучение: столп света, лучи, золотая пыльца
    radiant: S({host: ['fx-nudge', 'fx-tremble', 'fx-tremble'], sound: 'dmg-radiant', c: C.radiant[0]}, function (c) {
      c.pillar(c.x, c.u * c.by(.16, .28, .42), C.radiant, {life: c.by(.6, .85, 1.05), dur: .07}); c.bloom(c.x, c.y, c.u * c.by(.8, 1.3, 1.9), C.radiant[0], .06, .6);
      c.rays(c.x, c.y, c.u * c.by(1, 1.7, 2.5), C.radiant, .06, c.by(.6, .9, 1.2), c.by(8, 12, 16)); c.wash('#fff1b8', .05, .5, c.by(.25, .5, .75)); c.star(c.x, c.y, c.u * c.by(.3, .44, .58), C.radiant, .06, .2);
      c.motes(c.by(8, 18, 30), {t: .1, size: c.u * .03, jit: .6}); c.sparks(c.x, c.y, c.by(6, 12, 20), {t: .07, col: C.radiant, v: c.u * 4.4, g: 100, life: .6});
      if (c.tier === 2) c.shock(c.x, c.y, c.u * 1.8, {t: .08, col: C.radiant, w: c.u * .1, life: .6});
    }),
    // силовое поле: невидимый толчок, гранёные волны, трещины светятся изнутри
    force: S({host: ['fx-nudge', 'fx-dent', 'fx-dent'], sound: 'dmg-force', c: C.force[0]}, function (c) {
      var i, n = c.by(2, 3, 4), rot = r(0, 1);
      c.dent(c.x, c.y, c.u * c.by(.36, .56, .76), .02, 1); c.bloom(c.x, c.y, c.u * c.by(.5, .8, 1.1), C.force[0], 0, .36);
      for (i = 0; i < n; i++) c.hex(c.x, c.y, c.u * c.by(.7, 1.15, 1.6) * (1 + i * .22), C.force, .02 + i * .09, .6, rot + i * .16);
      c.cracks(c.x, c.y, {t: .03, n: c.by(5, 8, 11), len: c.u * c.by(.34, .6, .9), glow: C.force[0], life: c.by(.6, .9, 1.1)});
      c.chips(c.x, c.y, c.by(4, 10, 16), {t: .03, v: c.u * 4, size: c.u * .05, cols: ['#f3e8ff', '#c99bff', '#9a5cff'], a: -1.57, s: 2.2, g: 300, add: !c.pale});
    }),
    // психический: карточка не движется, двоится и рябит изнутри
    psychic: S({host: 'fx-none', sound: 'dmg-psychic', c: C.psychic[0]}, function (c) {
      var i, n = c.by(2, 3, 5), life = c.by(.6, .95, 1.25);
      for (i = 0; i < n; i++) c.warp(c.x, c.y, c.u * c.by(.5, .72, .92) * (1 + i * .06), C.psychic, i * .13, .5, 4 + i % 2);
      c.glitch(c.by(6, 14, 24), {cols: ['#ff6ad0', '#5ae6ff', '#ffffff'], span: life});
      c.paint(function (g, s) {                                 // тень карточки сбоит в два цвета
        var a = Math.max(0, 1 - s / life), q = (Math.floor(s / .06) % 3 - 1) * c.u * .05 * (a + .3);
        g.lineWidth = 2; [['#ff6ad0', q], ['#5ae6ff', -q]].forEach(function (z) { g.strokeStyle = M.rgba(z[0], .75 * a); g.beginPath(); if (g.roundRect) g.roundRect(z[1], z[1] * .4, c.w, c.h, c.rad); else g.rect(z[1], z[1] * .4, c.w, c.h); g.stroke(); });
      }, {life: life, add: !c.pale});
      c.bloom(c.x, c.y, c.u * c.by(.5, .8, 1.1), C.psychic[0], 0, .5, .7); c.wash('#7a1f66', 0, life, c.by(.3, .5, .7), true); if (c.tier === 2) c.wash('#7a1f66', .55, .7, .6, true);
    })
  };
  Object.keys(R).forEach(function (t) { DMG.add('type:' + t, R[t]); });
  DMG.TYPE = R;                                                 // для заклинаний и ловушек

  /* ---------- звук ---------- */
  var TUNES = FX.TUNES;
  function v(tier) { return tier === 'light' ? .55 : tier === 'heavy' ? 1.3 : 1; }
  function crackle(a, at, len, n, vol) { for (var i = 0; i < n; i++) noise(a, at + Math.random() * len, .03 + Math.random() * .04, vol * (.5 + Math.random()), 2500 + Math.random() * 2500); }
  TUNES['dmg-fire'] = function (a, t) { var k = v(t); nz(a, 0, .25, .4 * k, 200, 1800, 'lowpass'); crackle(a, .1, .7, by(t, 8, 14, 22), .14 * k); tn(a, 90, 0, .3, 'sine', .25 * k, 60); if (t === 'heavy') tn(a, 70, .02, .4, 'sine', .4, 40); };
  TUNES['dmg-cold'] = function (a, t) { var k = v(t), i; tn(a, 2400, 0, .3, 'sine', .05 * k, 3200); nz(a, 0, .2, .1 * k, 7000, 6000, 'highpass'); for (i = 0; i < by(t, 3, 6, 9); i++) noise(a, .1 + Math.random() * .6, .02, .08 * k, 4000 + Math.random() * 2000); if (t === 'heavy') { noise(a, 1.1, .1, .3, 500); for (i = 0; i < 6; i++) tn(a, 2200 + Math.random() * 3000, 1.1 + Math.random() * .3, .1, 'sine', .04); } };
  TUNES['dmg-lightning'] = function (a, t) { var k = v(t); noise(a, 0, .05, .5 * k, 5000); tn(a, 120, 0, .25, 'sawtooth', .06 * k); tn(a, 124, 0, .25, 'sawtooth', .05 * k); if (t === 'heavy') { nz(a, .1, .8, .3, 300, 80, 'lowpass'); noise(a, .18, .04, .35, 4500); } };
  TUNES['dmg-thunder'] = function (a, t) { var k = v(t); tn(a, 60, 0, .5, 'sine', .5 * k, 35); nz(a, 0, .4, .25 * k, 200, 100, 'lowpass'); if (t === 'heavy') { tn(a, 4000, .3, .3, 'sine', .02, 3800); tn(a, 50, .25, .6, 'sine', .3, 30); } };
  TUNES['dmg-acid'] = function (a, t) { var k = v(t), i; nz(a, 0, .6, .15 * k, 4500, 6000, 'highpass'); for (i = 0; i < by(t, 4, 8, 12); i++) tn(a, 800 + Math.random() * 800, .05 + Math.random() * .6, .02, 'sine', .06 * k); if (t === 'heavy') { tn(a, 200, .2, .15, 'sine', .1, 400); tn(a, 220, .5, .15, 'sine', .1, 420); } };
  TUNES['dmg-poison'] = function (a, t) { var k = v(t); tn(a, 110, 0, .3, 'sine', .2 * k, 90); nz(a, 0, .4, .06 * k, 1500, 900); if (t === 'heavy') tn(a, 105, .45, .3, 'sine', .15, 85); };
  TUNES['dmg-necrotic'] = function (a, t) { var k = v(t), L = by(t, .7, 1, 1.5); tn(a, 82, 0, L, 'sawtooth', .04 * k, 80); tn(a, 87, 0, L, 'sawtooth', .035 * k, 84); nz(a, 0, .4, .15 * k, 300, 1200); nz(a, .2, L * .6, .05 * k, 2500, 2200); };
  TUNES['dmg-radiant'] = function (a, t) { var k = v(t); tn(a, 784, 0, .5, 'sine', .05 * k); tn(a, 988, .08, .5, 'sine', .05 * k); tn(a, 1175, .16, .6, 'sine', .05 * k); nz(a, 0, .2, .08 * k, 6000, 5000); if (t === 'heavy') { tn(a, 1046, .25, 1.6, 'sine', .07); tn(a, 2886, .25, .9, 'sine', .025); tn(a, 523, .25, 1.8, 'sine', .04); } };
  TUNES['dmg-force'] = function (a, t) { var k = v(t); tn(a, 60, 0, .15, 'sine', .4 * k, 40); tn(a, 900, .02, .15, 'sine', .08 * k, 200); if (t !== 'light') tn(a, 70, .12, .2, 'sine', .25 * k, 40); if (t === 'heavy') tn(a, 600, .14, .2, 'sine', .06, 150); };
  TUNES['dmg-psychic'] = function (a, t) { var k = v(t), i; tn(a, 1200, 0, .5, 'sine', .04 * k, 1250); tn(a, 1270, 0, .5, 'sine', .035 * k, 1310); for (i = 0; i < by(t, 3, 6, 10); i++) noise(a, Math.random() * .5, .015, .1 * k, 3000 + Math.random() * 3000); if (t === 'heavy') tn(a, 3000, .3, .5, 'sine', .03, 2900); };
})();
