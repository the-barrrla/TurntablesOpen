/* Ролики отдельных заклинаний и умений. Рисует движок ударов static/fx-strike.js: заклинание рисует свою фигуру (снаряд, луч, столп, струя,
   заряды, метеориты …) и в момент попадания добавляет тихий слой своего вида урона (fx-magic.js). Заклинание без записи играет ролик по виду урона.
   Мотив возвращает миг попадания (с). Те же миги — в записях звука: docs/proposals/sounds-ai/tools/eleven_dmg_mix.py.
   Подключается после fx-magic.js. */
(function () {
  'use strict';
  var FX = window.FX;
  if (!FX || !FX.DMG || !FX.DMG.TYPE) return;
  var DMG = FX.DMG, TUNES = FX.TUNES, S = DMG.sprites, ST = DMG.strike, C = DMG.C, TYPE = DMG.TYPE, MAT = DMG.MAT, M = DMG.math, r = M.r, pick = M.pick, eo = M.eo, ei = M.ei, rgba = M.rgba, tn = FX.tone, noise = FX.noise, nz = FX.nz;
  var SHAKE = ['fx-nudge', 'fx-shake', 'fx-shake-big'], TREMBLE = ['fx-nudge', 'fx-tremble', 'fx-tremble'], DENT = ['fx-nudge', 'fx-dent', 'fx-dent'], PUSH = ['fx-nudge', 'fx-push', 'fx-push'];
  S.arrowG = ['0 0 44 10', '<path d="M6 5H38" stroke="#6b8f2a" stroke-width="1.3"/><polygon points="44,5 36,2 36,8" fill="#a8dc28"/><polygon points="0,0.5 8,4.4 8,5.6 0,9.5 3.5,5" fill="#7bc96f"/><polygon points="4,1.5 12,4.6 12,5.4 4,8.5 7,5" fill="#b6e63a"/>'];
  // свой цвет заклинания → пара «цвет, светлая середина»
  function pal(hex) { var p = M.rgb(hex).split(',').map(function (v) { return Math.round(+v + (255 - v) * .72).toString(16).padStart(2, '0'); }); return [hex, '#' + p.join('')]; }
  function mark(c, x, y, t) { c.glint(x, y, c.u * .42, C.radiant, t, 1.25, 0); c.glint(x, y, c.u * .26, C.radiant, t + .1, 1.1, .78); c.shock(x, y, c.u * .34, {t: t, col: C.radiant, w: c.u * .03, life: .9, ry: 1}); }
  function burst(c, x, y, t, col, k) {                          // заряд лопнул о карточку
    c.bloom(x, y, c.u * c.by(.55, .85, 1.2) * k, col[0], t, .36); c.star(x, y, c.u * c.by(.3, .46, .62) * k, col, t, .17); c.shock(x, y, c.u * c.by(.45, .75, 1.05) * k, {t: t, col: col, w: c.u * .07 * k, life: .4});
    c.sparks(x, y, c.by(6, 14, 22) * k, {t: t, col: col, v: c.u * 4.6 * k, life: .55, g: 220});
  }

  /* ---------- мотивы: (c, s) -> миг попадания; s.col — цвета, s.t0 — вид урона ---------- */
  var MOTIF = {
    comet: function (c, s) {                                    // снаряд: 0,26 с
      var h = c.orb({col: s.col, r: c.u * (s.small ? .1 : .15) * c.by(.8, 1, 1.25), fly: .26, arc: .12, fall: s.t0 === 'fire' ? -60 : 0});
      burst(c, h.x, h.y, h.t, s.col, s.small ? .8 : 1);
      if (s.t0 === 'fire') { c.fire(c.by(3, 6, 9), {t: h.t, x0: h.x - c.u * .45, x1: h.x + c.u * .45, y: Math.min(c.h, h.y + c.u * .3), h: c.u * c.by(.45, .7, .95), life: .85, round: 1}); c.puff(h.x, h.y, 3, {t: h.t + .25, vy: -c.u * .5, size: c.u * .16, rgb: '60,52,48', al: .3}); }
      if (s.mark) mark(c, h.x, h.y, h.t + .08);
      return h.t;
    },
    lob: function (c, s) {                                      // пузырь по дуге: 0,32 с
      var h = c.orb({col: s.col, r: c.u * .15, fly: .32, arc: .75});
      c.bloom(h.x, h.y, c.u * .8, s.col[0], h.t, .3, .8); c.drops(h.x, h.y, c.by(12, 24, 38), {t: h.t, v: c.u * c.by(3, 4, 5), size: c.u * .075, cols: [s.col[0], s.col[1], s.col[0]]}); c.shock(h.x, h.y, c.u * .6, {t: h.t, col: s.col, w: c.u * .05, life: .3});
      return h.t;
    },
    arrowspr: function (c, s) {
      var h = c.shoot({spr: 'arrowG', len: c.u * .95, fly: .26, arc: .28, stick: 1, wob: 1, trail: s.col, tw: c.u * .05});
      c.hole(h.x, h.y, c.u * .05, h.t, 1); burst(c, h.x, h.y, h.t, s.col, .7); c.drops(h.x, h.y, c.by(6, 12, 20), {t: h.t, v: c.u * 3, size: c.u * .06, cols: s.col});
      return h.t;
    },
    puff: function (c, s) {                                     // облачко в лицо: 0,15 с
      c.jet({n: c.by(22, 40, 60), pal: s.col, s: .3, reach: c.u * 5, dur: .34}); c.puff(c.x, c.y, c.by(5, 11, 17), {t: .12, sx: c.u * .4, vx: c.dir * c.u * .8, v: c.u, size: c.u * .22, grow: c.u * .4, rgb: M.rgb(s.col[0]), al: .32, life: 1.1, jit: .25}); c.drops(c.x, c.y, c.by(6, 12, 18), {t: .14, a: c.dir > 0 ? 0 : Math.PI, s: .8, v: c.u * 3.4, size: c.u * .05, cols: s.col}); return .15;
    },
    beam: function (c, s) {                                     // луч: 0,08 с, следующие — через 0,16 с
      var n = s.beams ? c.by(s.beams[0], s.beams[1], s.beams[2]) : 1, i, d = c.dir, last = 0;
      for (i = 0; i < n; i++) {
        var t = i * .16, y = c.y + (i - (n - 1) / 2) * c.u * .3, x = c.x + (n > 1 ? r(-.25, .25) * c.u : 0), x0 = d > 0 ? Math.max(-20, x - c.u * 6) : Math.min(c.w + 20, x + c.u * 6), w = c.u * (s.thin ? .045 : .075) * c.by(.8, 1, 1.3);
        c.beam(x0, y + r(-.25, .25) * c.u, x, y, {t: t, col: s.col, w: w, life: s.dust ? .5 : .38, grow: .08});
        if (s.wild) { c.bolt([[x0, y], [(x0 + x) / 2, y + r(-.2, .2) * c.u], [x, y]], {t: t + .03, col: s.col, w: c.u * .022, life: .34, forks: 2, amp: c.u * .16}); c.puff(x, y, 3, {t: t + .08, size: c.u * .18, rgb: '30,10,46', al: .5, v: c.u}); }
        burst(c, x, y, t + .08, s.col, n > 1 ? .75 : .9); last = t + .08;
        if (s.t0 === 'cold') { c.ice(x, y, d > 0 ? Math.PI : 0, c.u * c.by(.3, .44, .6), {t: t + .1, n: 6, fan: 2.8, life: 1.1}); c.puff(x, y, 4, {t: t + .1, size: c.u * .16, rgb: '205,236,255', al: .3}); }
        if (s.t0 === 'fire') { c.hole(x, y, c.u * .05, t + .08, 1.1, ['#ffd08a', '#a8320a']); c.fire(3, {t: t + .1, x0: x - c.u * .16, x1: x + c.u * .16, y: y + c.u * .12, h: c.u * .42, life: .6, round: 1}); }
      }
      if (s.dust) {                                             // распад: из-под луча карточка сыплется светящейся крошкой
        c.eaten(c.x, c.y, c.u * c.by(.3, .42, .55), s.col, .1, 1.3); c.chips(c.x, c.y, c.by(20, 40, 64), {t: .1, v: c.u * 3, size: c.u * .05, cols: [s.col[0], s.col[1], '#3a4a40'], a: d > 0 ? -.5 : -2.6, s: 1, g: -90, life: 1.3}); c.motes(c.by(10, 22, 34), {t: .2, x: c.x, sx: c.u * .6, y: c.y, sy: c.u * .3, cols: s.col, size: c.u * .03, v: 1.6});
      }
      return last;
    },
    column: function (c, s) {                                   // столп света: 0,10 с
      var w = c.u * (s.wide ? .42 : .22) * c.by(.75, 1, 1.3);
      c.pillar(c.x, w, s.col, {life: s.wide ? 1.05 : .9}); if (s.two) c.pillar(c.x, w * .55, C.radiant, {t: .05, life: 1});
      c.rays(c.x, c.h, c.u * c.by(.8, 1.2, 1.7), s.col, .1, .8, 11); c.shock(c.x, c.h, c.u * c.by(.9, 1.5, 2.1), {t: .1, col: s.col, w: c.u * .08, life: .6, ry: .24});
      c.sparks(c.x, c.h - 4, c.by(8, 16, 26), {t: .1, col: s.col, a: -1.57, s: 1.2, v: c.u * 4.4, life: .7, g: 300}); c.motes(c.by(8, 16, 26), {t: .12, x: c.x, sx: w * 1.6, cols: s.col, size: c.u * .03, v: s.soft ? .6 : 1.6});
      if (s.t0 === 'fire') c.fire(c.by(5, 9, 13), {t: .1, x0: c.x - c.u * .9, x1: c.x + c.u * .9, h: c.u * c.by(.6, .9, 1.3), life: 1.1, round: 1});
      return .1;
    },
    hbolt: function (c, s) {                                    // молния от края до края: 0,02 с
      c.bolt([[-20, c.y + r(-.3, .3) * c.u], [c.w * .33, c.y + r(-.25, .25) * c.u], [c.w * .66, c.y + r(-.25, .25) * c.u], [c.w + 20, c.y + r(-.3, .3) * c.u]], {w: c.u * c.by(.026, .04, .054), life: .42, forks: c.by(3, 6, 9)});
      c.bolt([[-20, c.y], [c.w + 20, c.y]], {t: .16, w: c.u * .02, life: .24, forks: 2}); c.wash('#dff0ff', 0, .18, c.by(.3, .5, .7)); c.bloom(c.x, c.y, c.u * 1.3, C.lightning[0], .02, .34); c.sparks(c.x, c.y, c.by(10, 18, 28), {col: C.lightning, v: c.u * 6}); return .04;
    },
    callbolt: function (c, s) {                                 // молния с неба: 0,02 с
      c.puff(c.x, -c.u * .3, 7, {sx: c.u, size: c.u * .3, rgb: '70,82,110', al: .4, vy: 0, v: 40});
      c.bolt([[c.x + r(-.3, .3) * c.u, -c.u * 1.1], [c.x + r(-.2, .2) * c.u, c.h * .3], [c.x, c.h - 4]], {w: c.u * c.by(.03, .046, .06), life: .4, forks: c.by(2, 4, 6)}); c.wash('#dff0ff', 0, .18, c.by(.3, .55, .75)); c.bloom(c.x, c.h - 4, c.u * c.by(.9, 1.4, 2), C.lightning[0], .02, .4);
      c.shock(c.x, c.h, c.u * c.by(.9, 1.6, 2.2), {t: .03, col: C.lightning, w: c.u * .07, life: .5, ry: .24}); c.sparks(c.x, c.h - 4, c.by(10, 20, 30), {t: .02, col: C.lightning, a: -1.57, s: 1.3, v: c.u * 6}); c.chips(c.x, c.h, c.by(3, 7, 12), {t: .03, v: c.u * 4, size: c.u * .04, cols: MAT.rock}); return .04;
    },
    chain: function (c, s) {                                    // разряд прыгает по карточке: 0,02, 0,20, 0,38 с
      var p = [[.02, .2], [.9, .28], [.14, .8], [.82, .78]], n = c.by(2, 3, 3), i;
      for (i = 0; i < n; i++) { var a = p[i], b = p[i + 1], x = c.X(b[0]), y = b[1] * c.h, t = i * .18; c.bolt([[c.X(a[0]), a[1] * c.h], [x, y]], {t: t, col: s.col, w: c.u * c.by(.03, .045, .06), life: .3, forks: 2}); burst(c, x, y, t + .02, s.col, .55); }
      c.wash(s.col[0], 0, .3, .35, true); return .02;
    },
    touch: function (c, s) {                                    // ладонь: касается на 0,10 с, отпечаток темнеет
      var R = c.u * c.by(.3, .4, .5);
      c.puff(c.x - c.dir * c.u * .5, c.y, 4, {vx: c.dir * c.u * 3, v: 20, size: c.u * .14, rgb: M.rgb(s.col[0]), al: .4, life: .3}); c.palm(c.x, c.y, R, s.col, .06, 1.3, s.t0 === 'lightning' ? '' : s.t0 === 'necrotic' ? '#170a22' : '#2a1008');
      c.bloom(c.x, c.y, c.u * c.by(.5, .8, 1.1), s.col[0], .1, .4); c.shock(c.x, c.y, c.u * .7, {t: .1, col: s.col, w: c.u * .05, life: .4});
      if (s.arc) { for (var i = 0; i < c.by(3, 6, 9); i++) { var a = r(0, 6.28); c.bolt([[c.x, c.y], [c.x + Math.cos(a) * c.u * r(.6, 1.1), c.y + Math.sin(a) * c.u * r(.35, .6)]], {t: .1 + r(0, .35), w: c.u * .02, life: r(.12, .22), col: C.lightning}); } c.sparks(c.x, c.y, c.by(8, 16, 24), {t: .1, col: C.lightning, v: c.u * 5}); }
      if (s.drain) for (var j = 0; j < c.by(8, 18, 28); j++) c.add({x: c.x + r(-.3, .3) * c.u, y: c.y + r(-.3, .3) * c.u, vx: -c.dir * c.u * r(.6, 2.4), vy: -c.u * r(.4, 1.2), wob: 30, k: .2, s: r(3, 6), life: r(.6, 1), wait: .25 + r(0, .5), color: pick(['#e0384a', '#ff8a8a', '#a0142a']), glow: true, add: !c.pale});
      return .12;
    },
    mock: function (c, s) {                                     // насмешка: ноты и знаки прыгают на 0,05, 0,25 и 0,45 с
      var g = ['♪', '!', '?', '♫', '!', '♪', '?!', '♫', '!'], n = c.by(3, 6, 9), i;
      for (i = 0; i < n; i++) c.glyph(g[i], c.w * r(.12, .88), c.h * r(.4, .85), c.u * r(.26, .42), s.col, .05 + (i % 3) * .2 + r(0, .04), .9, {up: .45});
      [0, 1, 2].forEach(function (k) { c.warp(c.x, c.y, c.u * (.4 + k * .16), s.col, .05 + k * .2, .4, 3); }); return .1;
    },
    darts: function (c, s) {                                    // заряды: 0,26 с и дальше каждые 0,12 с
      var n = c.by(1, 3, 5), i, h;
      for (i = 0; i < n; i++) { h = c.orb({t: i * .12, col: s.col, r: c.u * .085, fly: .26, arc: (i % 2 ? -1 : 1) * r(.35, .7), from: (i % 2 ? -.4 : .4), x: c.x + (i - (n - 1) / 2) * c.u * .32, y: c.y + r(-.18, .18) * c.u}); burst(c, h.x, h.y, h.t, s.col, .55); c.hole(h.x, h.y, c.u * .035, h.t, .9, [s.col[1], s.col[0]]); }
      return h.t;
    },
    fan: function (c, s) {                                      // веер из ладоней: 0,05–0,45 с
      c.jet({n: c.by(48, 90, 130), pal: s.col, s: .42, reach: c.u * 6, dur: .42});
      if (s.t0 === 'fire') { c.fire(Math.round(c.w / c.u * 3), {t: .14, h: c.u * c.by(.4, .65, .95), life: 1.05, lean: .5 * c.dir}); c.wash('#ff7a1a', .05, .9, .4, true); } return .16;
    },
    shockwave: function (c, s) {                                // волна сбоку: 0,02 с
      var d = c.dir, i, n = c.by(2, 3, 4), x = d > 0 ? Math.max(-c.u * .3, c.x - c.u * 2.6) : Math.min(c.w + c.u * .3, c.x + c.u * 2.6), a0 = d > 0 ? -1.1 : Math.PI - 1.1;
      for (i = 0; i < n; i++) c.shock(x, c.y, c.u * c.by(2.6, 3.6, 5), {t: i * .08, col: s.col, w: c.u * c.by(.18, .26, .36), life: .55, ry: .8, a0: a0, a1: a0 + 2.2});
      for (i = 0; i < c.by(6, 12, 20); i++) { var y = r(-.1, 1.1) * c.h; c.thrust(x + d * r(0, 1) * c.u, y, x + d * c.u * r(2, 4), y, {t: r(0, .2), w: c.u * .012, hole: 0, gl: .01, dur: .16, col: s.col}); }
      c.puff(c.x, c.h, c.by(5, 10, 16), {t: .05, sx: c.w * .4, vx: d * c.u * 2.4, v: c.u, size: c.u * .2, al: .32}); return .05;
    },
    pillar: function (c, s) {                                   // знак на полу и столп огня снизу: 0,16 с
      c.rune(c.x, c.h - c.u * .1, c.u * c.by(.55, .75, .95), c.u * .2, s.col, 0, 1.1); c.pillar(c.x, c.u * c.by(.2, .3, .4), [s.col[0], '#ffd27a'], {t: .14, up: 1, life: .85, dark: 1});
      c.fire(c.by(5, 8, 12), {t: .16, x0: c.x - c.u * .6, x1: c.x + c.u * .6, h: c.u * c.by(.8, 1.2, 1.6), life: 1, round: 1, pal: [s.col[0], '#ff7a1e', '#ffd27a']}); c.sparks(c.x, c.h, c.by(8, 18, 28), {t: .16, col: [s.col[0], '#ffd27a'], a: -1.57, s: .5, v: c.u * 6, g: 200, life: .8}); return .18;
    },
    ghosthammer: function (c, s) {                              // призрачный взмах без самого оружия: 0,16 с
      var d = c.dir, x = c.x, y = c.y, i;
      for (i = 2; i >= 0; i--) c.slash([x - d * c.u * 1.3, y - c.u * .8, x - d * c.u * .3, y - c.u * 1.1, x, y], {t: .03 + i * .035, w: c.u * (.3 - i * .05), dur: .13, col: s.col, side: d, wound: 0});
      c.dent(x, y, c.u * c.by(.34, .52, .7), .16, 1); burst(c, x, y, .16, s.col, 1.1); c.hex(x, y, c.u * c.by(.6, .9, 1.2), s.col, .16, .5, .3); c.motes(c.by(6, 12, 18), {t: .18, x: x, sx: c.u * .5, y: y, cols: s.col, size: c.u * .03}); return .16;
    },
    orbs: function (c, s) {                                     // духи кружат, удар света — на 0,50 с
      c.orbit(c.by(3, 5, 7), {col: s.col, r: c.u * .07, life: 1.5, v: 1}); c.wash(s.col[0], .1, 1.2, .25, true);
      c.bloom(c.x, c.y, c.u * c.by(.7, 1.1, 1.5), s.col[0], .5, .5); c.rays(c.x, c.y, c.u * c.by(.8, 1.3, 1.8), s.col, .5, .7, 10); c.shock(c.x, c.y, c.u * 1.2, {t: .5, col: s.col, w: c.u * .06, life: .5}); c.sparks(c.x, c.y, c.by(6, 12, 20), {t: .5, col: s.col, v: c.u * 4.4}); return .5;
    },
    explosion: function (c, s) {                                // искра влетает и рвётся: 0,16 с
      var h = c.orb({col: s.col, r: c.u * .08, fly: .16, arc: .2}), i, n = c.by(20, 36, 56), x = h.x, y = h.y, hot = s.t0 === 'fire';
      for (i = 0; i < n; i++) { var a = r(0, 6.28), v = c.u * r(1.4, 5) * c.by(.8, 1, 1.25); c.add({shape: 'flame', x: x, y: y, vx: Math.cos(a) * v, vy: Math.sin(a) * v * .7 - c.u * .3, k: 4.2, s: c.u * r(.2, .42), grow: c.u * .3, life: r(.35, .75), wait: h.t + r(0, .06), c0: s.col[1], color: i % 3 ? s.col[0] : hot ? '#ffb23a' : s.col[1], add: !c.pale, a: .7}); }
      c.wash(s.col[1], h.t, .2, .7); c.wash(s.col[0], h.t, 1.1, .5, true); c.shock(x, y, c.u * c.by(1.6, 2.4, 3.4), {t: h.t, col: s.col, w: c.u * .16, life: .5}); c.star(x, y, c.u * c.by(.6, .85, 1.1), s.col, h.t, .18); c.sparks(x, y, c.by(16, 32, 50), {t: h.t, col: s.col, v: c.u * 8, g: 380, life: .9});
      if (hot) { c.fire(Math.round(c.w / c.u * 3), {t: h.t + .1, h: c.u * c.by(.45, .7, 1), life: 1.1}); c.puff(x, y, c.by(4, 8, 13), {t: h.t + .3, sx: c.w * .25, vy: -c.u * .5, v: c.u * .5, size: c.u * .26, grow: c.u * .4, rgb: '48,42,40', al: .42, life: 1}); } return h.t;
    },
    seams: function (c, s) {                                    // латы раскаляются: чешуя доспеха наливается светом к 0,30 с
      var R = c.u * .24, rows = Math.ceil(c.h / (R * .72)) + 1, cols = Math.ceil(c.w / (R * 1.8)) + 2, hot = [], i, k; for (i = 0; i < rows * cols; i++) hot.push(r(.45, 1));
      c.paint(function (g, t) {
        var a = t > .9 ? 1 - (t - .9) / .55 : 1; c.clipCard(g); g.lineCap = 'round';
        for (k = rows - 1; k >= 0; k--) for (i = 0; i < cols; i++) {
          var x = (i + (k % 2) * .5 - .5) * R * 1.8, y = k * R * .72 - R * .3, d = Math.hypot(x - c.x, y - c.y) / (c.u * 2), h = M.cl(t / .3 - d * .5) * hot[k * cols + i] * a * (.88 + .12 * Math.sin(t * 20 + i * 2 + k));
          if (h <= .02) continue;
          var q = g.createRadialGradient(x, y + R * .5, 0, x, y, R * 1.1); q.addColorStop(0, rgba('#ffcf6a', .5 * h)); q.addColorStop(1, rgba(s.col[0], .16 * h)); g.fillStyle = q; g.beginPath(); g.arc(x, y, R, 0, Math.PI); g.fill();
          [[R * .22, s.col[0], .35], [R * .08, '#ffb84a', .95]].forEach(function (z) { g.strokeStyle = rgba(z[1], z[2] * h); g.lineWidth = z[0]; g.beginPath(); g.arc(x, y, R, .12, Math.PI - .12); g.stroke(); });
        }
      }, {life: 1.45, add: !c.pale});
      c.wash(s.col[0], .1, 1.3, .5, true); c.puff(c.x, c.y, c.by(4, 9, 14), {t: .3, sx: c.w * .4, sy: c.h * .3, vy: -c.u * .7, size: c.u * .16, rgb: '235,230,225', al: .3, jit: .6}); c.sparks(c.x, c.y, c.by(6, 12, 18), {t: .3, col: C.fire, v: c.u * 3, life: .6}); return .3;
    },
    hail: function (c, s) {                                     // град: 0,20–0,80 с
      c.puff(c.x, -c.u * .2, 6, {sx: c.w * .4, size: c.u * .3, rgb: '150,176,205', al: .34, vy: 0, v: 40, life: 1.2});
      c.fall(c.by(9, 18, 30), {r: c.u * .065, col: ['#bfe4f8', '#ffffff'], lean: .3, span: .6, fly: .18}, function (x, y, t) { c.chips(x, y, 4, {t: t, v: c.u * 2.6, size: c.u * .035, cols: MAT.ice}); c.star(x, y, c.u * .16, C.cold, t, .1); }); return .3;
    },
    wave: function (c, s) {                                     // стена холода или огня проходит по карточке: 0,20 с
      c.front(s.col, 0, .5); c.jet({n: c.by(16, 30, 46), pal: s.col, s: .5, reach: c.u * 7, dur: .3, x0: c.dir > 0 ? -10 : c.w + 10});
      if (s.t0 === 'fire') c.fire(Math.round(c.w / c.u * 3.4), {t: .18, h: c.u * c.by(.6, .95, 1.35), life: 1.1, lean: .4 * c.dir}); else { c.rime(5, {t: .2, life: 1.3}); for (var i = 0; i < 5; i++) c.ice(c.X((i + .5) / 5), c.h + 2, -1.57 + .4 * c.dir, c.u * r(.4, .6), {t: .12 + i * .05, n: 5, life: 1.2}); } return .2;
    },
    cloud: function (c, s) {                                    // клубится облако: 0,20 с
      c.puff(c.w / 2, c.h * .7, c.by(12, 22, 34), {sx: c.w * .5, sy: c.h * .4, v: c.u * .5, vx: c.dir * c.u * .5, vy: -10, size: c.u * .36, grow: c.u * .4, rgb: M.rgb(s.col[0]), al: .3, life: 1.45, jit: .35}); c.bubbles(c.by(5, 11, 18), {t: .15, col: s.col, size: c.u * .055, jit: .8}); c.wash(s.col[0], 0, 1.5, .4, true); return .3;
    },
    finger: function (c, s) {                                   // тьма бьёт в одну точку, проступает череп: 0,30 с
      c.puff(c.x, -c.u * .1, 8, {sx: c.u * .3, vy: c.u * 1.6, v: 20, size: c.u * .2, rgb: '20,6,32', al: .7, life: .5}); c.pillar(c.x, c.u * .07, C.necrotic, {t: .16, life: .5, dur: .12}); c.hole(c.x, c.y, c.u * .07, .3, 1.2, ['#e2ccff', '#4a1a70']); burst(c, c.x, c.y, .3, C.necrotic, 1);
      c.shock(c.x, c.y, c.u * 1.5, {t: .3, col: ['#5a2a86', '#c9a0f0'], w: c.u * .14, life: .6}); c.glyph('skull', c.x, c.y, c.u * c.by(.5, .72, .95), C.necrotic, .34, 1.05, {zoom: 1, up: .1}); return .3;
    },
    ringdark: function (c, s) {                                 // кольцо смерти расходится: 0,05 с
      var i; for (i = 0; i < 3; i++) c.shock(c.x, c.y, c.u * c.by(2, 3.2, 4.4), {t: i * .12, col: i % 2 ? C.necrotic : ['#2a0f42', '#7a3fa8'], w: c.u * .3, life: .8}); c.puff(c.x, c.y, c.by(8, 16, 24), {v: c.u * 3.4, size: c.u * .24, rgb: '26,8,40', al: .55, life: .9}); return .1;
    },
    meteors: function (c, s) {                                  // метеориты: 0,26 с и дальше каждые 0,24 с
      var n = c.by(2, 3, 4);
      c.fall(n, {r: c.u * .13, col: C.fire, lean: 1.1, step: .24, fly: .26, tail: 2, fire: 1, xs: [.35, .7, .2, .55], ys: [.62, .5, .7, .56]}, function (x, y, t, i) {
        burst(c, x, y, t, C.fire, 1.15); c.dent(x, y, c.u * .42, t, 1.1); c.cracks(x, y, {t: t, n: 7, len: c.u * .55, glow: '#ff6a1a', life: .9}); c.chips(x, y, 10, {t: t, v: c.u * 5, size: c.u * .05, cols: ['#4a3a34', '#8a5a40', '#ff9a4a']}); c.fire(4, {t: t + .04, x0: x - c.u * .35, x1: x + c.u * .35, y: Math.min(c.h, y + c.u * .25), h: c.u * .6, life: .7, round: 1}); c.puff(x, y, 3, {t: t + .15, vy: -c.u * .5, size: c.u * .22, rgb: '48,42,40', al: .4});
      }); return .26;
    },
    prism: function (c, s) {                                    // семь лучей подряд: каждые 0,04 с
      var cols = ['#ff4a4a', '#ff9a30', '#ffe24a', '#58e070', '#46d8ff', '#5a7aff', '#b45aff'], x0 = c.dir > 0 ? Math.max(-10, c.x - c.u * 3) : Math.min(c.w + 10, c.x + c.u * 3), x1 = c.dir > 0 ? c.w + 30 : -30;
      cols.forEach(function (h, i) { var y = c.h * (-.1 + 1.2 * i / 6), p = pal(h); c.beam(x0, c.y, x1, y, {t: i * .04, col: p, w: c.u * c.by(.035, .05, .065), life: .75, grow: .09}); c.sparks(x0 + (x1 - x0) * .55, c.y + (y - c.y) * .55, c.by(2, 4, 6), {t: i * .04 + .08, col: p, v: c.u * 4}); });
      c.star(x0, c.y, c.u * .6, C.radiant, 0, .4); c.bloom(x0, c.y, c.u, '#ffffff', 0, .5); return .2;
    },
    silence: function (c, s) {                                  // слово силы: краски и звук гаснут, тонкое кольцо сжимается к точке
      c.paint(function (g, t) { var k = t / .5; if (k > 1) return; g.strokeStyle = 'rgba(255,255,255,' + (.8 * k).toFixed(3) + ')'; g.lineWidth = 1.5 + 3 * k; g.beginPath(); g.ellipse(c.x, c.y, c.u * 2.2 * (1 - eo(k)) + 1, c.u * 1.5 * (1 - eo(k)) + 1, 0, 0, 7); g.stroke(); }, {life: .5});
      c.wash('#000000', 0, 1.5, .75, true); c.star(c.x, c.y, c.u * .5, ['#cfd4e6', '#ffffff'], .5, .16); c.shock(c.x, c.y, c.u * 1.6, {t: .5, col: ['#9aa0b4', '#ffffff'], w: c.u * .03, life: .6}); return .5;
    },
    storm: function (c, s) {                                    // гроза: молния, град, капли кислоты
      c.wash('#1a2236', 0, 1.6, .55); MOTIF.callbolt(c, s); c.fall(c.by(6, 11, 16), {t: .3, r: c.u * .055, col: ['#bfe4f8', '#ffffff'], lean: .5, span: .5, fly: .18}, function (x, y, t) { c.chips(x, y, 3, {t: t, v: c.u * 2.4, size: c.u * .03, cols: MAT.ice}); }); c.drips(3, {t: .6, col: C.acid, len: c.h, w: c.u * .03}); return .05;
    },
    shatter: function (c, s) {                                  // звон: карточка трескается и осыпается стеклом: 0,02 с
      var g = ['#eaf5ff', '#ffffff']; c.cracks(c.x, c.y, {n: c.by(7, 10, 14), len: c.u * c.by(.7, 1.1, 1.6), r0: 0, glow: '#cfe6ff', life: .9, dur: .1}); c.shock(c.x, c.y, c.u * c.by(1.2, 2, 2.8), {col: C.thunder, w: c.u * .12, life: .5}); c.shock(c.x, c.y, c.u * 1.4, {t: .1, col: g, w: c.u * .04, life: .5});
      c.star(c.x, c.y, c.u * .6, g, 0, .15); c.chips(c.x, c.y, c.by(16, 32, 50), {v: c.u * 5.4, size: c.u * .06, cols: ['#ffffff', '#d6ecff', '#9ec6ea'], a: -1.57, s: 2.4, life: 1.1, add: !c.pale}); return .05;
    },
    quake: function (c, s) {                                    // земля расходится под карточкой: 0,05 с
      var i; c.vein(0, c.h * .78, c.w, c.h * .7, {col: '#0c0806', w: c.u * .07, life: 1.5}); c.vein(c.w, c.h * .6, 0, c.h * .86, {t: .1, col: '#0c0806', w: c.u * .045, life: 1.4});
      for (i = 0; i < 4; i++) c.chips(c.w * r(.1, .9), c.h, c.by(3, 6, 9), {t: .05 + i * .16, v: c.u * 4, size: c.u * .07, cols: MAT.rock, a: -1.57, s: .6}); c.puff(c.x, c.h, c.by(8, 16, 24), {sx: c.w * .5, v: c.u * .8, vy: -c.u * .4, size: c.u * .24, al: .36, life: 1.2, jit: .5}); c.shock(c.x, c.h, c.u * 3, {col: C.stone, w: c.u * .12, life: .7, ry: .2}); return .1;
    },
    wall: function (c, s) {                                     // стена пламени во всю карточку: 0,08 с
      var p = s.t0 === 'fire' ? null : [s.col[0], s.col[0], s.col[1]], n = Math.round(c.w / c.u * 3.4); c.fire(n, {h: Math.max(c.h * 1.25, c.u * c.by(.8, 1.2, 1.6)), life: 1.35, pal: p}); c.fire(n, {t: .06, h: c.u * c.by(.5, .7, .95), life: 1.3, pal: p}); c.wash(s.col[0], 0, 1.4, .6, true); c.sparks(c.x, c.h, c.by(14, 26, 40), {t: .05, col: [s.col[0], s.col[1]], a: -1.57, s: .9, v: c.u * 5, g: 60, life: 1}); return .2;
    },
    fear: function (c, s) {                                     // видение: в темноте один за другим распахиваются глаза, самые большие — на 0,28 с
      var E = [[-1.5, -.2, .2, .04], [1.35, .22, .18, .1], [-1.05, .34, .14, .16], [1.8, -.24, .15, .2], [.72, -.36, .11, .22], [0, 0, 1, .2]], n = c.by(4, 6, 6);
      c.wash('#05020a', 0, 1.35, .9, true); c.puff(c.x, c.y, 12, {sx: c.u * .9, v: 50, size: c.u * .34, rgb: '10,4,20', al: .7, life: 1.1});
      E.slice(6 - n).forEach(function (e) {
        var big = e[2] === 1, z = c.u * (big ? .46 : e[2]), life = 1.15 - e[3];
        c.paint(function (g, t) {
          var k = t / life, a = k < .55 ? 1 : 1 - (k - .55) / .45, open = eo(t / .09) * (!big && t > .3 && t < .36 ? .1 : 1), q = z * (big ? .7 + .3 * eo(t / .1) + .12 * k : 1);
          g.translate(c.x + e[0] * c.u + (big && t < .3 ? r(-2, 2) : 0), c.y + e[1] * c.u); g.scale(q, q); g.shadowColor = rgba('#ff4ac4', a); g.shadowBlur = big ? 22 : 10;
          [-1, 1].forEach(function (d) {
            g.save(); g.translate(d * .62, 0); g.rotate(d * .3); g.fillStyle = rgba('#ffc4ee', a); g.beginPath(); g.moveTo(-.46 * d, .1); g.quadraticCurveTo(-.05 * d, -.42 * open, .46 * d, -.12); g.quadraticCurveTo(.1 * d, .26 * open, -.46 * d, .1); g.fill();
            g.fillStyle = rgba('#e0208c', .85 * a); g.beginPath(); g.ellipse(-.02 * d, -.03, .15, .17 * open, 0, 0, 7); g.fill(); g.fillStyle = rgba('#12000c', a); g.beginPath(); g.ellipse(-.02 * d, -.03, .035, .15 * open, 0, 0, 7); g.fill(); g.restore();
          });
        }, {wait: e[3], life: life});
      }); return .28;
    },
    wither: function (c, s) {                                   // усыхание: карточка буреет, трескается, сыплется труха
      c.wash('#5a4a1c', 0, 1.5, .6, true); c.cracks(c.x, c.y, {t: .1, n: c.by(6, 9, 13), len: c.u * c.by(.7, 1.1, 1.5), col: '#c9b47a', dur: .4, life: 1.4}); for (var i = 0; i < c.by(14, 28, 44); i++) c.add({shape: 'flake', x: r(0, 1) * c.w, y: r(.1, .8) * c.h, vx: r(-20, 20), vy: r(10, 60), wob: 30, g: 60, s: c.u * r(.03, .06), spinV: r(-6, 6), life: r(.7, 1.2), wait: .2 + r(0, .5), color: pick(['#8a7a3a', '#5e5226', '#b8a45a', '#3a3218'])}); return .15;
    },
    bladefire: function (c, s) {                                // пылающий клинок: 0,10 с
      var L = c.u * c.by(1.4, 1.9, 2.5), a = -.42, dx = Math.cos(a) * L / 2 * c.dir, dy = Math.sin(a) * L / 2, p = [c.x - dx, c.y - dy, c.x - c.dir * c.u * .1, c.y - c.u * .3, c.x + dx, c.y + dy], i;
      c.slash(p, {w: c.u * .26, dur: .15, col: C.fire, side: c.dir, wound: 1.2, hot: '#fff0b0', cold: '#d8430a', ww: c.u * .05}); for (i = 0; i < 5; i++) { var x = p[0] + (p[4] - p[0]) * (i + .5) / 5, y = p[1] + (p[5] - p[1]) * (i + .5) / 5; c.fire(2, {t: .05 + i * .02, x0: x - c.u * .12, x1: x + c.u * .12, y: y, h: c.u * r(.3, .5), life: .8, round: 1}); } c.sparks(c.x, c.y, c.by(8, 16, 26), {t: .1, col: C.fire, a: Math.atan2(dy, dx), s: .5, v: c.u * 6}); return .12;
    },
    smite: function (c, s) {                                    // божественная кара: удар света сверху — 0,12 с
      c.pillar(c.x, c.u * c.by(.2, .32, .46), C.radiant, {life: 1, dur: .12}); burst(c, c.x, c.y, .12, C.radiant, 1.3); c.rays(c.x, c.y, c.u * c.by(1.2, 1.9, 2.7), C.radiant, .12, 1, 14); c.cracks(c.x, c.y, {t: .12, n: c.by(5, 8, 12), len: c.u * c.by(.5, .85, 1.2), r0: c.u * .08, glow: C.radiant[0], life: 1.1}); c.dent(c.x, c.y, c.u * c.by(.36, .56, .76), .12, 1);
      c.shock(c.x, c.h, c.u * c.by(1.2, 2, 2.9), {t: .13, col: C.radiant, w: c.u * .1, life: .6, ry: .24}); c.motes(c.by(10, 20, 32), {t: .15, size: c.u * .034}); if (s.mark) mark(c, c.x, c.y, .3); return .15;
    }
  };

  /* ---------- заклинания: motif — мотив, t — типы урона (первый задаёт цвет), color, настройки ---------- */
  var SPELLS = {
    'fire-bolt': {m: 'comet', t: 'fire'}, 'produce-flame': {m: 'comet', t: 'fire', small: 1}, 'acid-splash': {m: 'lob', t: 'acid'}, 'acid-arrow': {m: 'arrowspr', t: 'acid'},
    'poison-spray': {m: 'puff', t: 'poison'}, 'guiding-bolt': {m: 'comet', t: 'radiant', mark: 1, color: '#ffd764'},
    'eldritch-blast': {m: 'beam', t: 'force', beams: [1, 2, 3], color: '#8f4bff', wild: 1}, 'ray-of-frost': {m: 'beam', t: 'cold', thin: 1}, 'scorching-ray': {m: 'beam', t: 'fire', beams: [1, 2, 3], thin: 1, seq: 1},
    'disintegrate': {m: 'beam', t: 'force', color: '#7dff9a', dust: 1, min: 'normal'},
    'sacred-flame': {m: 'column', t: 'radiant', color: '#ffd764'}, 'sunbeam': {m: 'column', t: 'radiant', wide: 1, color: '#ffe27a', min: 'normal'}, 'moonbeam': {m: 'column', t: 'radiant', color: '#a9c8ff', soft: 1},
    'flame-strike': {m: 'column', t: 'fire+radiant', wide: 1, color: '#ff8a2a', two: 1, min: 'normal'},
    'lightning-bolt': {m: 'hbolt', t: 'lightning'}, 'call-lightning': {m: 'callbolt', t: 'lightning'}, 'chain-lightning': {m: 'chain', t: 'lightning', min: 'normal'},
    'shocking-grasp': {m: 'touch', t: 'lightning', arc: 1}, 'chill-touch': {m: 'touch', t: 'necrotic', layer: 'cold', color: '#cfeaff'}, 'vampiric-touch': {m: 'touch', t: 'necrotic', drain: 1, color: '#b02a4a'},
    'inflict-wounds': {m: 'touch', t: 'necrotic', color: '#7a3fa8'}, 'harm': {m: 'touch', t: 'necrotic', color: '#7a3fa8', min: 'normal'},
    'vicious-mockery': {m: 'mock', t: 'psychic'}, 'magic-missile': {m: 'darts', t: 'force', color: '#c58bff'},
    'burning-hands': {m: 'fan', t: 'fire'}, 'thunderwave': {m: 'shockwave', t: 'thunder'},
    'hellish-rebuke': {m: 'pillar', t: 'fire', color: '#ff3a2a'}, 'spiritual-weapon': {m: 'ghosthammer', t: 'force'}, 'spirit-guardians': {m: 'orbs', t: 'radiant'},
    'fireball': {m: 'explosion', t: 'fire', min: 'normal'}, 'heat-metal': {m: 'seams', t: 'fire'}, 'ice-storm': {m: 'hail', t: 'cold+bludg'},
    'cone-of-cold': {m: 'wave', t: 'cold', color: '#bfeaff', min: 'normal'}, 'fire-storm': {m: 'wave', t: 'fire', min: 'normal'}, 'wall-of-fire': {m: 'wall', t: 'fire'},
    'cloudkill': {m: 'cloud', t: 'poison'}, 'stinking-cloud': {m: 'cloud', t: 'poison', color: '#c8d84a'},
    'finger-of-death': {m: 'finger', t: 'necrotic', min: 'normal'}, 'circle-of-death': {m: 'ringdark', t: 'necrotic', min: 'normal'}, 'blight': {m: 'wither', t: 'necrotic'},
    'meteor-swarm': {m: 'meteors', t: 'fire+bludg', min: 'heavy'}, 'prismatic-spray': {m: 'prism', t: 'radiant', min: 'normal'}, 'power-word-kill': {m: 'silence', t: 'psychic', notype: 1},
    'storm-of-vengeance': {m: 'storm', t: 'lightning+thunder', min: 'normal'}, 'shatter': {m: 'shatter', t: 'thunder'}, 'earthquake': {m: 'quake', t: 'bludg', min: 'normal'},
    'phantasmal-killer': {m: 'fear', t: 'psychic'}, 'weird': {m: 'fear', t: 'psychic', min: 'normal'}, 'flame-blade': {m: 'bladefire', t: 'fire'}, 'branding-smite': {m: 'smite', t: 'radiant', mark: 1}
  };

  // мотив + тихий слой вида урона в миг попадания; host — движение карточки
  var HOSTS = {touch: SHAKE, shockwave: PUSH, ghosthammer: DENT, explosion: ['fx-shake', 'fx-swell', 'fx-swell'], cloud: ['fx-nudge', 'fx-sway', 'fx-sway'], silence: 'fx-none', fear: 'fx-none', storm: 'fx-shake-big', shatter: ['fx-shake', 'fx-shake-big', 'fx-shake-big'],
    quake: ['fx-shake', 'fx-shake-big', 'fx-shake-big'], wall: 'fx-tremble', seams: TREMBLE, orbs: TREMBLE, smite: ['fx-shake', 'fx-shake-big', 'fx-shake-big'], hbolt: ['fx-nudge', 'fx-jitter', 'fx-jitter'], callbolt: ['fx-nudge', 'fx-jitter', 'fx-jitter'], chain: ['fx-nudge', 'fx-jitter', 'fx-jitter'], mock: 'fx-none', wave: PUSH, wither: ['fx-nudge', 'fx-sag', 'fx-sag'], ringdark: ['fx-nudge', 'fx-sag', 'fx-sag']};
  // слой вида урона нужен не всем: где фигура и так вся из своей стихии, он только спорит с ней
  var OWN = {explosion: 1, wall: 1, wave: 1, hbolt: 1, callbolt: 1, chain: 1, cloud: 1, seams: 1, meteors: 1, prism: 1, silence: 1, storm: 1, shatter: 1, quake: 1, fear: 1, smite: 1, column: 1, pillar: 1, fan: 1, mock: 1, bladefire: 1, orbs: 1};
  var DRAIN = '<i class="fxd-drain" style="--d:0s;--dur:1.4s;--g:.9"></i>';
  function build(spec) {
    spec.t0 = (spec.t || '').split('+')[0];
    spec.col = spec.color ? pal(spec.color) : DMG.pal(spec.t0);
    var layers = (spec.layer || spec.t || '').split('+').filter(Boolean);
    return ST({host: HOSTS[spec.m] || SHAKE, sound: spec.sound, min: spec.min, c: spec.col[0], html: spec.m === 'silence' || spec.m === 'wither' || spec.m === 'ringdark' ? function () { return DRAIN; } : null}, function (c) {
      var at = MOTIF[spec.m](c, spec) || 0;
      if (OWN[spec.m] && !spec.layer) return;
      if (TYPE[layers[0]]) c.also(TYPE[layers[0]], at, c.tier === 2 ? 1 : 0);
    });
  }
  Object.keys(SPELLS).forEach(function (id) {
    var spec = SPELLS[id]; spec.sound = 'dmg-sp-' + id;
    DMG.add('s:' + id, build(spec));
  });
  DMG.spells = Object.keys(SPELLS);
  DMG.spellType = function (id) { return SPELLS[id] ? SPELLS[id].t.split('+') : null; };      // типы урона заклинания (для финала)

  // лучевое оружие из «Руководства Мастера» — тем же лучом, что у заклинаний
  DMG.add('w:laser-pistol', build({m: 'beam', t: 'radiant', color: '#ff5a4a', thin: 1, sound: 'dmg-gun-laser'}));
  DMG.add('w:laser-rifle', build({m: 'beam', t: 'radiant', color: '#ff5a4a', sound: 'dmg-gun-laser'}));
  DMG.add('w:antimatter-rifle', build({m: 'beam', t: 'necrotic', color: '#8f6bff', dust: 1, min: 'normal', sound: 'dmg-gun-antimatter'}));

  /* ---------- умения ---------- */
  DMG.add('f:divine-smite', build({m: 'smite', t: 'radiant', sound: 'dmg-sp-divine-smite', min: 'normal'}));
  DMG.add('f:sneak-attack', ST({host: ['fx-shake', 'fx-shake', 'fx-shake-big'], sound: 'dmg-sneak', min: 'normal', c: '#ff2a2a'}, function (c) {      // из темноты: два алых надреза крест-накрест, 0,12 и 0,22 с
    c.wash('#000000', 0, .9, .8, true); c.puff(c.x, c.y, 8, {sx: c.u * .5, v: 50, size: c.u * .28, rgb: '10,8,14', al: .6, life: .8});
    [[-.72, .12], [.72, .22]].forEach(function (z) { var L = c.u * c.by(1.1, 1.5, 2), dx = Math.cos(z[0]) * L / 2 * c.dir, dy = Math.sin(z[0]) * L / 2; c.slash([c.x - dx, c.y - dy, c.x + dy * .2, c.y - dx * .12, c.x + dx, c.y + dy], {t: z[1] - .06, w: c.u * .1, dur: .1, col: ['#ff3a3a', '#ffe2dc'], side: c.dir, wound: 1.3, ww: c.u * .05, hot: '#ffd0c0'}); });
    c.star(c.x, c.y, c.u * .6, ['#ff3030', '#ffe0d8'], .22, .16); c.drops(c.x, c.y, c.by(8, 16, 26), {t: .22, v: c.u * 4, size: c.u * .055}); c.shock(c.x, c.y, c.u * c.by(.6, .9, 1.2), {t: .22, col: ['#ff3030', '#ffd0c8'], w: c.u * .05, life: .4}); c.glint(c.x, c.y, c.u * .7, ['#ff5a4a', '#ffffff'], .22, .3, .78);
  }));
  // дыхание дракона или чудовища: струя цвета вида урона, с 0,22 с — сам вид урона
  var BREATH = {};
  Object.keys(TYPE).concat(['slash']).forEach(function (t) {
    var p = DMG.pal(t);
    BREATH[t] = ST({host: SHAKE, sound: 'dmg-breath-' + (TYPE[t] ? t : 'fire'), c: p[0]}, function (c) { c.jet({n: c.by(34, 60, 90), pal: p, s: .34, reach: c.u * 7, dur: .7}); c.front(p, .06, .5); if (TYPE[t]) c.also(TYPE[t], .22); });
  });
  function breath(d, tier, sh) { var t = (d.hit && d.hit.t && d.hit.t[0]) || 'fire'; return (BREATH[t] || BREATH.fire)(d, tier, sh); }
  DMG.add('w:breath', breath); DMG.add('n:breath', breath);

  /* ---------- звук: запуск заклинания, затем в момент попадания — слой типа урона ---------- */
  function v(tier) { return tier === 'light' ? .55 : tier === 'heavy' ? 1.3 : 1; }
  function crack(a, k) { noise(a, 0, .05, .45 * k, 5000); tn(a, 120, 0, .25, 'sawtooth', .05 * k); }
  var LAUNCH = {
    comet: function (a, t) { nz(a, 0, .3, .12 * v(t), 600, 2200); }, lob: function (a, t) { nz(a, 0, .34, .08 * v(t), 500, 1500); tn(a, 300, 0, .3, 'sine', .04, 700); },
    arrowspr: function (a, t) { tn(a, 260, 0, .06, 'triangle', .1, 200); tn(a, 1700, .05, .2, 'sine', .04, 1200); }, puff: function (a, t) { nz(a, 0, .3, .12 * v(t), 1500, 700); },
    beam: function (a, t) { var k = v(t); tn(a, 220, 0, .45, 'sawtooth', .06 * k, 240); tn(a, 227, 0, .45, 'sawtooth', .05 * k, 246); nz(a, 0, .4, .08 * k, 2000, 3200); },
    column: function (a, t) { nz(a, 0, .4, .14 * v(t), 300, 1400, 'lowpass'); tn(a, 400, 0, .4, 'sine', .04 * v(t), 900); },
    hbolt: crack, callbolt: crack, chain: function (a, t) { crack(a, v(t)); noise(a, .16, .04, .3, 5000); noise(a, .32, .04, .25, 5000); },
    touch: function (a, t) { nz(a, 0, .2, .1 * v(t), 600, 300); tn(a, 300, .1, .15, 'sine', .05 * v(t), 160); }, mock: function (a, t) { tn(a, 880, 0, .12, 'triangle', .06, 700); tn(a, 1100, .1, .12, 'triangle', .05, 900); tn(a, 660, .2, .2, 'triangle', .05, 500); },
    darts: function (a, t) { var n = t === 'light' ? 1 : t === 'normal' ? 3 : 5, i; for (i = 0; i < n; i++) tn(a, 1500, i * .08, .12, 'sine', .05, 500); },
    fan: function (a, t) { nz(a, 0, .4, .2 * v(t), 300, 1500, 'lowpass'); }, shockwave: function (a, t) { tn(a, 70, 0, .4, 'sine', .4 * v(t), 40); nz(a, 0, .3, .15, 400, 150, 'lowpass'); },
    pillar: function (a, t) { tn(a, 130, 0, .8, 'sawtooth', .05 * v(t), 90); nz(a, .1, .5, .2 * v(t), 200, 1500, 'lowpass'); },
    ghosthammer: function (a, t) { tn(a, 600, 0, .4, 'sine', .05, 300); tn(a, 900, 0, .4, 'sine', .03, 450); },
    orbs: function (a, t) { var i; for (i = 0; i < 5; i++) tn(a, 784 + i * 130, i * .22, .6, 'sine', .035); },
    explosion: function (a, t) { var k = v(t); nz(a, 0, .05, .1, 900, 2500); tn(a, 70, .05, .6, 'sine', .55 * k, 35); nz(a, .05, .6, .4 * k, 400, 90, 'lowpass'); },
    seams: function (a, t) { nz(a, 0, .5, .12, 4000, 6000, 'highpass'); tn(a, 200, 0, .4, 'sine', .04, 300); },
    hail: function (a, t) { var i; for (i = 0; i < 10; i++) noise(a, .3 + Math.random() * .6, .03, .1, 3500 + Math.random() * 3000); },
    wave: function (a, t) { nz(a, 0, .5, .16 * v(t), 400, 2500, 'lowpass'); }, cloud: function (a, t) { nz(a, 0, .6, .06, 1200, 700); tn(a, 105, 0, .5, 'sine', .15, 85); },
    finger: function (a, t) { tn(a, 55, .3, .3, 'sine', .5, 35); nz(a, 0, .3, .05, 800, 200); }, ringdark: function (a, t) { tn(a, 62, 0, .8, 'sawtooth', .06, 50); nz(a, 0, .5, .1, 300, 1000); },
    meteors: function (a, t) { var i; for (i = 0; i < 4; i++) { nz(a, i * .24, .38, .12, 400, 1800); tn(a, 60, .38 + i * .24, .5, 'sine', .5, 30); } },
    prism: function (a, t) { var i; for (i = 0; i < 7; i++) tn(a, 523 * Math.pow(1.122, i * 2), i * .04, .5, 'sine', .04); },
    silence: function (a, t) { tn(a, 110, 0, .35, 'sine', .25); },
    storm: function (a, t) { crack(a, 1.2); nz(a, .1, .9, .3, 300, 80, 'lowpass'); }, shatter: function (a, t) { var i; noise(a, 0, .08, .35, 4500); for (i = 0; i < 9; i++) tn(a, 2200 + Math.random() * 3500, Math.random() * .25, .08, 'sine', .04); },
    quake: function (a, t) { tn(a, 45, 0, 1, 'sine', .5, 30); nz(a, 0, .9, .3, 200, 80, 'lowpass'); }, wall: function (a, t) { nz(a, 0, .5, .35, 200, 1600, 'lowpass'); },
    fear: function (a, t) { tn(a, 1200, 0, .4, 'sine', .04, 1250); tn(a, 1270, 0, .4, 'sine', .035, 1310); tn(a, 80, .1, .3, 'sine', .3, 50); },
    wither: function (a, t) { tn(a, 90, 0, .8, 'sawtooth', .04, 70); nz(a, 0, .5, .08, 2500, 1200); }, bladefire: function (a, t) { nz(a, 0, .12, .22, 3000, 900); nz(a, 0, .3, .2, 200, 1600, 'lowpass'); },
    smite: function (a, t) { tn(a, 784, 0, .5, 'sine', .06); tn(a, 1175, .05, .6, 'sine', .05); tn(a, 80, .1, .3, 'sine', .35); nz(a, 0, .2, .1, 6000, 5000); }
  };
  function typeTune(a, spec, t, at) {
    var fn = TUNES['dmg-' + spec.t0];
    if (fn && !spec.notype) setTimeout(function () { try { fn(a, t === 'heavy' ? 'normal' : 'light'); } catch (e) { /* без звука */ } }, Math.max(0, at * 1000));
  }
  var IMP = {comet: .26, lob: .32, arrowspr: .26, puff: .15, beam: .08, column: .1, hbolt: .02, callbolt: .02, chain: .02, touch: .1, mock: .1, darts: .26, fan: .16, shockwave: .05, pillar: .16, ghosthammer: .16, orbs: .5,
    explosion: .16, seams: .3, hail: .3, wave: .2, cloud: .2, finger: .3, ringdark: .1, meteors: .26, prism: .2, silence: 0, storm: .05, shatter: .02, quake: .1, wall: .1, fear: .28, wither: .1, bladefire: .1, smite: .12};
  Object.keys(SPELLS).forEach(function (id) {
    var spec = SPELLS[id];
    TUNES['dmg-sp-' + id] = function (a, t) { (LAUNCH[spec.m] || function () {})(a, t); typeTune(a, spec, t, IMP[spec.m] || 0); };
  });
  /* ---------- свои заклинания Мастера (turntables/own_spells.py): фигура из MOTIF, цвет — свой или вида урона ---------- */
  DMG.addSpell = function (id, s) {
    if (!MOTIF[s.m]) return false;
    var spec = SPELLS[id] = {m: s.m, t: s.t || 'force', color: s.color || '', sound: 'dmg-sp-' + id};
    DMG.add('s:' + id, build(spec));
    TUNES['dmg-sp-' + id] = function (a, t) { (LAUNCH[spec.m] || function () {})(a, t); typeTune(a, spec, t, IMP[spec.m] || 0); };
    return true;
  };
  TUNES['dmg-sp-divine-smite'] = function (a, t) { LAUNCH.smite(a, t); typeTune(a, {t0: 'radiant'}, t, .15); };
  TUNES['dmg-sneak'] = function (a, t) { noise(a, 0, .03, .25, 4500); tn(a, 900, .04, .08, 'triangle', .07, 500); tn(a, 110, .12, .25, 'sine', .35, 55); noise(a, .12, .08, .25, 1200); };
  ['fire', 'cold', 'lightning', 'thunder', 'acid', 'poison', 'necrotic', 'radiant', 'force', 'psychic'].forEach(function (ty) {
    TUNES['dmg-breath-' + ty] = function (a, t) { tn(a, 70, 0, .6, 'sawtooth', .07 * v(t), 50); nz(a, 0, .5, .14 * v(t), 300, 1800, 'lowpass'); setTimeout(function () { try { TUNES['dmg-' + ty](a, t); } catch (e) { /* без звука */ } }, 220); };
  });
})();
