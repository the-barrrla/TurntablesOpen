/* Ролики урона: оружие вблизи, рукопашные приёмы и природное оружие. Рисует движок ударов static/fx-strike.js (кирпичики c.slash, c.thrust, c.dent …).
   Самого оружия на экране нет — видно взмах, удар и след на карточке. Миги ударов (HIT) — общие с записями звука:
   docs/proposals/sounds-ai/tools/eleven_dmg_mix.py; меняете такт здесь — поменяйте и там.
   Подключается после fx-strike.js. Ролик — DMG.strike({host, sound}, function (c) {…}). */
(function () {
  'use strict';
  var FX = window.FX;
  if (!FX || !FX.DMG || !FX.DMG.strike) return;
  var DMG = FX.DMG, S = DMG.strike, C = DMG.C, M = DMG.math, r = M.r, eo = M.eo, ei = M.ei, rgba = M.rgba, cl = M.cl, tn = FX.tone, noise = FX.noise, nz = FX.nz;
  var UP = -Math.PI / 2, BIG = ['fx-shake', 'fx-shake-big', 'fx-shake-big'], DENT = ['fx-nudge', 'fx-dent', 'fx-dent'], PUSH = ['fx-nudge', 'fx-push', 'fx-push'];
  var WOODY = ['#d9b27a', '#a87b48', '#7a5530', '#ecd3a2'], ROCK = ['#c9c4ba', '#98928a', '#6d6862'];
  DMG.MAT = {wood: WOODY, rock: ROCK};

  // дуга через точку: длина, угол, выгиб; сторона — c.dir
  function arc(c, x, y, L, ang, bow) {
    var a = Math.cos(ang) * L / 2 * c.dir, b = Math.sin(ang) * L / 2, nx = -b / L * 2, ny = a / L * 2;
    return [x - a, y - b, x + nx * bow * L * c.dir, y + ny * bow * L * c.dir, x + a, y + b];
  }
  function heading(p) { return Math.atan2(p[5] - p[1], p[4] - p[0]); }

  /* ---------- рубящее: удар на 0,10 с, второй взмах — на 0,30 с ---------- */
  function blade(o) {
    return S({host: ['fx-nudge', 'fx-shake', 'fx-shake-big'], sound: o.snd || 'dmg-blade'}, function (c) {
      var L = c.u * c.by(1.25, 1.8, 2.4) * (o.len || 1), w = c.u * c.by(.1, .15, .2) * (o.wide || 1), n = c.tier === 2 || o.double ? 2 : 1, i;
      for (i = 0; i < n; i++) {
        var t = i * .2, ang = (i ? .62 : -.42) * (o.short ? 1.25 : 1) + r(-.1, .1), p = arc(c, c.x, c.y, i ? L * .85 : L, ang, (o.curve || .16) * (i ? -1 : 1)), h = heading(p);
        c.slash(p, {t: t, w: w, side: (i ? -1 : 1) * c.dir, dur: .15, wound: c.by(.8, 1.15, 1.3), ww: c.u * c.by(.026, .04, .052)});
        c.sparks(c.x, c.y, c.by(5, 9, 14), {t: t + .1, a: h, s: .5, v: c.u * 6, g: 200, life: .4});
        c.drops(c.x + Math.cos(h) * L * .12, c.y + Math.sin(h) * L * .12, c.by(3, 9, 16), {t: t + .1, a: h - .25 * c.dir, s: .55, v: c.u * c.by(2.2, 3.4, 4.4), size: c.u * .05});
        if (c.tier) c.bloom(c.x, c.y, c.u * c.by(.3, .45, .6), '#ffd0c4', t + .09, .28, .7);
      }
      if (o.wide > 1.2 && c.tier) c.shock(c.x, c.y, c.u * c.by(.6, .9, 1.2), {t: .1, col: C.steel, w: c.u * .05, life: .36, ry: .7});
    });
  }
  function chop(o) {
    return S({host: BIG, sound: 'dmg-chop'}, function (c) {
      var k = o.big ? 1.25 : o.small ? .8 : 1, x = c.x, y = c.y, lean = o.diag ? .75 : .28, p = [x - c.dir * c.u * lean, y - c.u * 1.35 * k, x - c.dir * c.u * lean * .15, y - c.u * .5, x + c.dir * c.u * .1, y + c.u * .34 * k];
      c.slash(p, {w: c.u * c.by(.2, .3, .38) * k, side: c.dir, dur: .11, wound: 0});
      if (c.tier) c.dent(x, y, c.u * c.by(.3, .5, .66) * k, .1, 1.1);
      // зарубка: короткая глубокая рана клином
      c.slash([x - c.dir * c.u * .13 * k, y - c.u * .36 * k, x, y, x + c.dir * c.u * .1 * k, y + c.u * .34 * k], {t: .07, w: 1, dur: .05, col: C.blood, wound: 1.25, ww: c.u * c.by(.05, .085, .11) * k, jag: 2.6});
      if (c.tier) c.cracks(x, y + c.u * .1, {t: .1, n: c.by(3, 5, 8), len: c.u * c.by(.35, .55, .85) * k, life: 1.1});
      c.star(x, y, c.u * c.by(.3, .46, .62) * k, C.steel, .1, .18);
      c.chips(x, y, c.by(5, 11, 18), {t: .1, v: c.u * c.by(3, 4.2, 5.4), size: c.u * .045, cols: WOODY});
      c.drops(x, y, c.by(3, 8, 14), {t: .1, a: UP + c.dir * .5, s: 1, v: c.u * 3.4, size: c.u * .05});
      c.puff(x, y + c.u * .2, c.by(2, 4, 7), {t: .1, v: c.u * .9, size: c.u * .14, grow: c.u * .3, al: .24});
    });
  }
  function whip() {                                             // щелчок на 0,12 с
    return S({host: ['fx-nudge', 'fx-shake', 'fx-shake'], sound: 'dmg-whip'}, function (c) {
      var n = c.tier === 2 ? 2 : 1, i;
      for (i = 0; i < n; i++) {
        var t = i * .22, y = c.y + (i ? .24 : 0) * c.u, x1 = c.x + c.dir * c.u * .45, p = [c.x - c.dir * c.u * 1.7, y - c.u * (i ? -.5 : .75), c.x - c.dir * c.u * .1, y + c.u * (i ? -.75 : .7), x1, y - c.u * .08];
        c.slash(p, {t: t, w: c.u * .05, dur: .12, col: ['#e9c9a0', '#ffffff'], side: c.dir * (i ? -1 : 1), wound: 0});
        // рубец: вздутая красная полоса со светлой кромкой
        c.slash([c.x - c.dir * c.u * .85, y - c.u * .02, c.x - c.dir * c.u * .05, y + c.u * .22 * (i ? -1 : 1), x1, y - c.u * .08], {t: t + .08, w: 1, dur: .06, col: C.blood, wound: 1.45, ww: c.u * c.by(.035, .055, .07), jag: .4, hot: '#ffc0b0', cold: '#c22a30'});
        c.star(x1, y - c.u * .08, c.u * c.by(.26, .38, .46), ['#ffe2b8', '#ffffff'], t + .12, .14); c.glint(x1, y - c.u * .08, c.u * .5, C.steel, t + .12, .2);
        c.sparks(x1, y - c.u * .08, c.by(4, 7, 9), {t: t + .12, v: c.u * 4.5, life: .3, g: 100});
        c.drops(x1, y, c.by(1, 4, 7), {t: t + .13, v: c.u * 2.4, size: c.u * .04});
      }
    });
  }

  /* ---------- колющее: укол на 0,09 с, следующие — через 0,13 с ---------- */
  function stab(o) {
    return S({host: ['fx-nudge', 'fx-shake', 'fx-knock'], sound: o.snd || (o.venom ? 'dmg-sting' : 'dmg-stab')}, function (c) {
      var n = c.tier === 0 ? 1 : (o.n || 1) + (c.tier === 2 ? 1 : 0), spot = [[0, 0], [.2, -.2], [-.16, .2], [.26, .16], [-.2, -.14]], i;
      for (i = 0; i < n; i++) {
        var t = i * .13, x = c.x + spot[i][0] * c.u * c.dir, y = c.y + spot[i][1] * c.u, from = r(-.24, .24) - .1, x0 = x - c.dir * c.u * (o.thin ? 2 : 1.6);
        c.thrust(x0, y + from * c.u, x, y, {t: t, w: c.u * (o.thin ? .026 : c.by(.034, .046, .06)), hole: c.u * (o.thin ? .035 : c.by(.04, .062, .08)), gl: c.u * c.by(.3, .42, .55), hold: 1.15});
        c.drops(x, y, c.by(2, 5, 8), {t: t + .09, a: Math.PI * (c.dir > 0 ? 1 : 0) - .35 * c.dir, s: .5, v: c.u * 2.8, size: c.u * .045});
        c.sparks(x, y, c.by(3, 5, 7), {t: t + .09, v: c.u * 3.6, life: .3, g: 160, size: 1.8});
        if (c.tier === 2 && i === 0 && !o.thin) c.shock(x, y, c.u * .6, {t: .09, col: C.steel, w: c.u * .04, life: .3});
      }
      c.drips(c.by(1, 1, 2), {t: .2, x: c.x, sx: c.u * .05, y: c.y, len: Math.min(c.h - c.y, c.u * .4), w: c.u * .02, col: ['#b01a22', '#ff8a7a'], life: 1.2});
      if (o.venom) {
        c.bloom(c.x, c.y, c.u * c.by(.4, .55, .75), C.poison[0], .1, .8, .7);
        c.drops(c.x, c.y, c.by(4, 8, 12), {t: .1, v: c.u * 2.4, size: c.u * .05, cols: ['#8be06a', '#5aa84a', '#c8f79a']});
        c.bubbles(c.by(3, 6, 9), {t: .2, x: c.x, sx: c.u * .28, y: c.y + c.u * .1, size: c.u * .05, col: C.poison});
      }
    });
  }
  function lance(o) {                                           // копьё насквозь: удар на 0,12 с
    return S({host: PUSH, sound: o.snd || 'dmg-lance', min: o.charge ? 'normal' : ''}, function (c) {
      var ys = o.prongs ? [-.2, 0, .2] : [0], x0 = c.x - c.dir * c.u * (o.long || o.charge ? 3 : 2.2), out = c.x + c.dir * c.u * .1, i;
      for (i = 0; i < (o.charge ? 9 : c.by(3, 4, 6)); i++) { var yy = c.y + r(-.5, .5) * c.u, xs = x0 + c.dir * r(0, 1) * c.u; c.thrust(xs, yy, xs + c.dir * c.u * r(.6, 1.2), yy, {t: r(0, .06), w: c.u * .009, hole: 0, gl: 0.01, dur: .1}); }      // ветер разгона
      ys.forEach(function (d, j) {
        var y = c.y + d * c.u, t = j === 1 || ys.length === 1 ? .02 : .045;
        c.thrust(x0, y, out + (j === 1 ? c.dir * c.u * .07 : 0), y, {t: t, w: c.u * (o.prongs ? .042 : c.by(.05, .07, .09)), dur: .1, hole: c.u * (o.prongs ? .05 : c.by(.055, .08, .1)), gl: c.u * c.by(.36, .5, .66), hold: 1.2});
        // выходит с другой стороны веером
        c.drops(out, y, c.by(3, 7, 12) / (o.prongs ? 1.6 : 1), {t: .12, a: c.dir > 0 ? 0 : Math.PI, s: .38, v: c.u * c.by(3.4, 5, 6.4), up: 10, g: 520, size: c.u * .055});
        c.sparks(out, y, c.by(4, 7, 10) / (o.prongs ? 1.6 : 1), {t: .12, a: c.dir > 0 ? 0 : Math.PI, s: .3, v: c.u * 7.5, g: 60, life: .32});
      });
      if (c.tier) { c.shock(out, c.y, c.u * c.by(.5, .75, 1), {t: .12, col: C.steel, w: c.u * .06, life: .4, ry: 1}); c.cracks(out, c.y, {t: .12, n: c.by(3, 5, 7), len: c.u * c.by(.3, .42, .6), life: 1}); }
      if (o.charge) { c.puff(c.x - c.dir * c.u * .6, c.h, c.by(5, 8, 12), {t: .06, sx: c.u * .9, v: c.u, vx: c.dir * c.u * .8, size: c.u * .2, al: .3}); c.star(out, c.y, c.u * .6, C.steel, .12, .18); }
      if (o.prongs) c.drops(out, c.y, 7, {t: .13, v: c.u * 2.6, cols: ['#bfe2ff', '#8ec4f0'], size: c.u * .04});
    });
  }
  function pick() {                                             // клюв сверху: на 0,10 с
    return S({host: ['fx-nudge', 'fx-shake', 'fx-shake-big'], sound: 'dmg-pick'}, function (c) {
      var x = c.x, y = c.y;
      c.thrust(x - c.dir * c.u * .55, y - c.u * 1.5, x, y, {w: c.u * c.by(.06, .08, .1), dur: .1, hole: c.u * c.by(.06, .09, .12), gl: c.u * c.by(.4, .55, .7), hold: 1.3});
      c.cracks(x, y, {t: .1, n: c.by(5, 7, 9), len: c.u * c.by(.4, .62, .9), r0: c.u * .06, life: 1.25});
      c.star(x, y, c.u * c.by(.3, .42, .55), C.steel, .1, .15);
      c.chips(x, y, c.by(6, 12, 20), {t: .1, v: c.u * c.by(3.2, 4.4, 5.6), size: c.u * .045, cols: ROCK});
      c.sparks(x, y, c.by(5, 9, 13), {t: .1, a: UP, s: 1.3, v: c.u * 6, life: .4});
      if (c.tier) c.drops(x, y, c.by(2, 6, 10), {t: .11, v: c.u * 3, size: c.u * .045});
    });
  }
  function flail(o) {                                           // шипастый шар на цепи: 0,16 с, повтор — ещё через 0,22 с
    return S({host: ['fx-nudge', 'fx-shake', 'fx-shake-big'], sound: o.snd || 'dmg-flail'}, function (c) {
      var n = c.by(1, 1, 2) + (o.twice && c.tier ? 1 : 0), i, j;
      for (i = 0; i < n; i++) {
        var t = i * .22, d = c.dir * (i % 2 ? -1 : 1), x = c.x + (i ? d * c.u * .4 : 0), y = c.y + (i ? r(-.12, .12) * c.u : 0), R = c.u * c.by(.24, .3, .36);
        c.slash([x - d * c.u * 1.25, y + c.u * .25, x - d * c.u * .85, y - c.u * 1.5, x, y - R * .3], {t: t, w: c.u * .14, dur: .16, col: C.stone, side: d, wound: 0});
        c.dent(x, y, R * 1.5, t + .16, 1.1);
        for (j = 0; j < 6; j++) { var a = j / 6 * 6.28 + .3; c.hole(x + Math.cos(a) * R * .72, y + Math.sin(a) * R * .55, c.u * .026, t + .16, 1.15); }          // следы шипов по кругу
        c.hole(x, y, c.u * .032, t + .16, 1.15);
        c.star(x, y, c.u * c.by(.36, .5, .6), C.stone, t + .16, .17);
        c.sparks(x, y, c.by(5, 9, 11), {t: t + .16, v: c.u * 5.5, life: .4}); c.drops(x, y, c.by(3, 7, 9), {t: t + .17, v: c.u * 3.2, size: c.u * .05}); c.shock(x, y, c.u * c.by(.5, .7, .85), {t: t + .16, col: C.stone, w: c.u * .06, life: .36});
      }
    });
  }

  /* ---------- дробящее: удар на 0,05 с (сверху — на 0,10 с) ---------- */
  function thump(c, x, y, t, k, o) {                            // общий удар тупым: вмятина, звезда, волна, пыль
    o = o || {};
    var col = o.col || C.stone;
    c.dent(x, y, c.u * c.by(.34, .54, .72) * k, t, 1.15);
    c.star(x, y, c.u * c.by(.32, .5, .68) * k, col, t, .2);
    c.shock(x, y, c.u * c.by(.55, .9, 1.25) * k, {t: t, col: col, w: c.u * .1 * k, life: .42});
    c.puff(x, y + c.u * .12, c.by(3, 6, 9), {t: t, v: c.u * 1.3 * k, size: c.u * .16, grow: c.u * .34, al: .3});
    if (o.chips) c.chips(x, y, c.by(4, 9, 15), {t: t, v: c.u * c.by(3, 4, 5.2) * k, size: c.u * .045, cols: o.chips});
    if (o.sparks) c.sparks(x, y, c.by(5, 10, 15), {t: t, v: c.u * 5.6, col: o.sparks, life: .42});
  }
  function bash(o) {
    return S({host: o.big ? ['fx-dent', 'fx-dent', 'fx-shake-big'] : DENT, sound: o.snd || 'dmg-bash'}, function (c) {
      var k = o.big ? 1.25 : 1, x = c.x, y = c.y;
      c.slash([x - c.dir * c.u * 1.3 * k, y - c.u * .95, x - c.dir * c.u * .3, y - c.u * .8, x, y], {w: c.u * .2 * k, dur: .1, col: C.stone, side: c.dir, wound: 0});
      thump(c, x, y, .1, k, {chips: o.steel ? null : WOODY, sparks: o.steel ? C.steel : null});
      if (c.tier && !o.staff) c.cracks(x, y, {t: .1, n: c.by(3, 4, 7), len: c.u * c.by(.3, .5, .8) * k, r0: c.u * .16, life: 1});
      if (o.staff) { var x2 = x + c.dir * c.u * .5, y2 = y + c.u * .1; c.slash([x2 + c.dir * c.u * 1.1, y - c.u * .8, x2 + c.dir * c.u * .5, y - c.u * .8, x2, y2], {t: .2, w: c.u * .16, dur: .09, col: C.stone, side: -c.dir, wound: 0}); thump(c, x2, y2, .29, .8, {chips: WOODY}); }
    });
  }
  function maul(o) {
    return S({host: ['fx-dent', 'fx-shake-big', 'fx-shake-big'], sound: o.snd || 'dmg-maul'}, function (c) {
      var k = o.small ? .85 : 1.1, x = c.x, y = c.y;
      c.slash([x - c.dir * c.u * .2, y - c.u * 1.7, x - c.dir * c.u * .3, y - c.u * .8, x, y], {w: c.u * .38 * k, dur: .1, col: C.stone, side: c.dir, wound: 0});
      thump(c, x, y, .1, k * 1.15, {chips: ROCK, sparks: C.stone});
      c.cracks(x, y, {t: .1, n: c.by(4, 7, 9), len: c.u * c.by(.5, .9, 1.3) * k, r0: c.u * .12, life: 1.3, w: Math.max(1.5, c.u * .03)});
      c.shock(x, c.h, c.u * c.by(1, 1.7, 2.5) * k, {t: .13, col: C.stone, w: c.u * .09, life: .6, ry: .2});
      c.puff(x, c.h, c.by(5, 10, 16), {t: .12, sx: c.u * .5, v: c.u * 2.4, vy: -8, size: c.u * .2, grow: c.u * .4, al: .32, life: 1.1});
    });
  }
  function fist(c, x, y, t, k, noDent) {
    if (!noDent) c.dent(x, y, c.u * c.by(.26, .42, .56) * k, t, .95);
    c.star(x, y, c.u * c.by(.3, .5, .66) * k, C.fist, t, .2);
    c.shock(x, y, c.u * c.by(.42, .7, .95) * k, {t: t, col: C.fist, w: c.u * .08 * k, life: .34});
    c.sparks(x, y, Math.round(c.by(4, 8, 12) * k), {t: t, v: c.u * 5, col: C.fist, life: .36, g: 260});
  }
  function punch() {
    return S({host: DENT, sound: 'dmg-punch'}, function (c) {
      c.slash([c.x - c.dir * c.u * 1.2, c.y + c.u * .1, c.x - c.dir * c.u * .5, c.y - c.u * .1, c.x, c.y], {w: c.u * .16, dur: .06, col: C.fist, side: c.dir, wound: 0});
      fist(c, c.x, c.y, .05, 1);
      if (c.tier) c.puff(c.x, c.y, c.by(2, 4, 6), {t: .05, v: c.u * 1.2, size: c.u * .13, al: .24});
      if (c.tier === 2) c.cracks(c.x, c.y, {t: .05, n: 5, len: c.u * .5, r0: c.u * .18, life: .9});
    });
  }
  function kick() {                                             // нога снизу вверх: 0,12 с
    return S({host: ['fx-nudge', 'fx-hop', 'fx-hop'], sound: 'dmg-kick'}, function (c) {
      var x = c.x, y = c.y;
      c.slash([x - c.dir * c.u * 1.1, y + c.u * .9, x - c.dir * c.u * .1, y + c.u * .8, x + c.dir * c.u * .15, y - c.u * .15], {w: c.u * c.by(.24, .34, .44), dur: .13, col: C.fist, side: -c.dir, wound: 0});
      fist(c, x + c.dir * c.u * .1, y, .12, 1.1); c.puff(x, y, c.by(3, 5, 8), {t: .12, vy: -c.u * .7, v: c.u, size: c.u * .15, al: .28});
    });
  }
  function headbutt() {
    return S({host: ['fx-dent', 'fx-shake-big', 'fx-shake-big'], sound: 'dmg-headbutt'}, function (c) {
      thump(c, c.x, c.y, .05, 1.1, {}); c.shock(c.x, c.y, c.u * c.by(.7, 1.2, 1.7), {t: .12, col: C.fist, w: c.u * .06, life: .45});
      c.sparks(c.x, c.y, c.by(5, 9, 14), {t: .05, v: c.u * 5, col: C.fist});
      if (c.tier) c.cracks(c.x, c.y, {t: .05, n: c.by(4, 5, 8), len: c.u * c.by(.4, .5, .8), r0: c.u * .2});
    });
  }
  function flurry() {                                           // серия: 0,05 с и дальше каждые 0,09 с
    return S({host: ['fx-nudge', 'fx-tremble', 'fx-tremble'], sound: 'dmg-flurry'}, function (c) {
      var pts = [[-.3, -.1], [.34, -.22], [-.52, .2], [.56, .16], [.02, 0]], n = c.by(1, 3, 5), i;
      for (i = 0; i < n; i++) { var p = i === n - 1 ? pts[4] : pts[i], last = i === n - 1; fist(c, c.x + p[0] * c.u * 1.2, c.y + p[1] * c.u, .05 + i * .09, last ? 1.1 : .62, !last); }
      c.puff(c.x, c.y, c.by(2, 5, 8), {t: .05 + (n - 1) * .09, v: c.u * 1.4, size: c.u * .14, al: .26});
    });
  }
  function shieldBash() {                                       // стена воздуха и металл: 0,08 с
    return S({host: PUSH, sound: 'dmg-shield'}, function (c) {
      var x = c.x, d = c.dir, a0 = d > 0 ? -1.15 : Math.PI - 1.15;
      c.shock(x - d * c.u * 1.5, c.y, c.u * c.by(1.6, 2, 2.5), {t: 0, col: C.steel, w: c.u * c.by(.14, .2, .26), life: .38, ry: .75, a0: a0, a1: a0 + 2.3});
      c.dent(x, c.y, c.u * c.by(.4, .62, .8), .08, 1.05); c.star(x, c.y, c.u * c.by(.36, .54, .7), C.steel, .08, .18); c.glint(x, c.y - c.u * .1, c.u * c.by(.5, .7, .9), C.steel, .1, .34);
      c.sparks(x, c.y, c.by(7, 13, 20), {t: .08, a: d > 0 ? 0 : Math.PI, s: 1.1, v: c.u * 6.4}); c.puff(x, c.h * .8, c.by(3, 6, 9), {t: .09, vx: d * c.u, v: c.u, size: c.u * .16, al: .28});
    });
  }
  function improvised() {                                       // что под руку попало: деревянное, разлетается в щепки, 0,10 с
    return S({host: ['fx-nudge', 'fx-shake', 'fx-shake-big'], sound: 'dmg-improvised'}, function (c) {
      c.slash([c.x - c.dir * c.u * 1.2, c.y - c.u, c.x - c.dir * c.u * .3, c.y - c.u * .8, c.x, c.y], {w: c.u * .26, dur: .1, col: C.wood, side: c.dir, wound: 0});
      thump(c, c.x, c.y, .1, .95, {col: C.wood});
      c.chips(c.x, c.y, c.by(9, 18, 30), {t: .1, v: c.u * c.by(3.6, 5, 6.4), size: c.u * .07, cols: WOODY, life: 1.1});
      c.chips(c.x, c.y, c.by(6, 12, 18), {t: .1, v: c.u * 4.6, size: c.u * .03, cols: WOODY, life: 1.2});
    });
  }
  var JERK = [.1, .42, .74];                                    // захват и питон сжимают рывками: 0,10, 0,42 и 0,74 с
  function grapple() {                                          // схватили за грудки: две руки сжимают карточку, она собирается складками
    return S({host: ['fx-nudge', 'fx-tremble', 'fx-tremble'], sound: 'dmg-squeeze'}, function (c) {
      var jerk = JERK.slice(0, c.by(1, 3, 3)), life = c.by(.75, 1.3, 1.4), R = Math.min(c.h * c.by(.2, .23, .26), c.w * .1), H = R * .5, X = c.x, Y = Math.max(R * 1.75, c.h * .44), N = c.by(5, 6, 8), FO = [], i;
      for (i = 0; i < N; i++) FO.push([i / (N - 1) * 2 - 1, r(.8, 1.15), r(-.16, .16)]);
      function tug(s) { var k = 0; jerk.forEach(function (t, i) { k += eo((s - t) / .1) * [.4, .3, .3][i]; }); return k; }
      c.paint(function (g, s) {                                 // складки расходятся от рук, с каждым рывком дальше
        var k = tug(s), a = s > life - .25 ? cl((life - s) / .25) : 1, G; if (k <= 0) return; c.clipCard(g);
        G = g.createRadialGradient(X, Y, R, X, Y, R * 5); G.addColorStop(0, 'rgba(8,3,2,' + (.55 * a * k * (c.pale ? .5 : 1)).toFixed(3) + ')'); G.addColorStop(1, 'rgba(8,3,2,0)'); g.fillStyle = G; g.fillRect(0, 0, c.w, c.h);
        FO.forEach(function (f) {
          var an = Math.PI / 2 - f[0] * 1.5, x0 = X + f[0] * R * 1.7, y0 = Y + H * (1 - Math.abs(f[0]) * .8), L = c.h * 1.1 * k * f[1] * (.7 + Math.abs(f[0]) * .6), dx = Math.cos(an), dy = Math.sin(an), x1 = x0 + dx * L, y1 = y0 + dy * L, mx = (x0 + x1) / 2 - dy * f[2] * L, my = (y0 + y1) / 2 + dx * f[2] * L;
          [[.34, 0, '6,2,1', (c.pale ? .3 : .75) * a], [.1, -.3, c.pale ? '255,255,255' : '255,214,170', .55 * a]].forEach(function (z) {
            var t = R * z[0], ox = -dy * R * z[1], oy = dx * R * z[1], G = g.createLinearGradient(x0, y0, x1, y1); G.addColorStop(0, 'rgba(' + z[2] + ',' + z[3].toFixed(3) + ')'); G.addColorStop(1, 'rgba(' + z[2] + ',0)'); g.fillStyle = G;
            g.beginPath(); g.moveTo(x0 - dy * t + ox, y0 + dx * t + oy); g.quadraticCurveTo(mx - dy * t * .7 + ox, my + dx * t * .7 + oy, x1, y1); g.quadraticCurveTo(mx + dy * t * .7 + ox, my - dx * t * .7 + oy, x0 + dy * t + ox, y0 - dx * t + oy); g.fill();
          });
        });
      }, {life: life});
      c.paint(function (g, s) {
        var a = Math.min(1, s / .06) * cl((life + .15 - s) / .2), k = tug(s), IN = 1 - cl(s / .1), out = 1 - cl((life + .15 - s) / .2), y = Y - (IN * IN + out * .6) * R * 1.6, sh = k > .9 && s < life - .1 ? Math.sin(s * 90) * R * .03 : 0;
        function hx(d) { return X + d * R * (1.36 - .32 * k + IN * .9 + out * .5) + sh; }
        [-1, 1].forEach(function (d) { g.save(); g.beginPath(); g.rect(-c.w, -c.h * 3, c.w * 3, c.h * 3 + y - H * .7); g.clip(); DMG.forearm(g, hx(d), y - H - R * .2, R, d, a, 3.4); g.restore(); });
        [-1, 1].forEach(function (d) { DMG.gripHand(g, hx(d), y, R * (1 + .06 * IN), H + (IN + out) * R * .2, d, a, d * .12 * k); });
      }, {life: life + .15});
      jerk.forEach(function (t, i) { c.bloom(X, Y, R * 2.6, C.fist[0], t, .24, .45); [-1, 1].forEach(function (d) { c.sparks(X + d * R * 2, Y + H, 3 + i * 2, {t: t, a: d > 0 ? .5 : Math.PI - .5, s: .8, v: c.u * 3.6, col: C.fist, life: .36}); }); c.puff(X, Y + H, c.by(1, 2, 3), {t: t, v: c.u * .9, size: c.u * .12, al: .2}); });
    });
  }
  function squeeze() {                                          // питон обвивает карточку и стягивает кольца теми же рывками
    return S({host: ['fx-nudge', 'fx-tremble', 'fx-tremble'], sound: 'dmg-squeeze'}, function (c) {
      var jerk = JERK.slice(0, c.by(1, 3, 3)), life = c.by(.8, 1.3, 1.4), n = c.by(1, 2, 2), B = Math.min(c.h * c.by(.24, .28, .32), c.w * .12), step = Math.min(B * 2, c.w * .2), x0 = c.w * .33 - step * n * .62, u = c.h * .36;
      function tug(s) { var k = 0; jerk.forEach(function (t, i) { k += eo((s - t) / .1) * [.4, .3, .3][i]; }); return k; }
      c.paint(function (g, s) {                                 // тень под кольцами: карточка вдавлена и собрана складками
        var k = tug(s), a = (s > life - .2 ? cl((life - s) / .2) : 1) * (c.pale ? .5 : 1), i, G, x; c.clipCard(g);
        for (i = 0; i <= n; i++) { x = x0 + step * (i + .25); G = g.createLinearGradient(x - B * 1.9, 0, x + B * 1.9, 0); G.addColorStop(0, 'rgba(6,3,1,0)'); G.addColorStop(.5, 'rgba(6,3,1,' + (.85 * k * a).toFixed(3) + ')'); G.addColorStop(1, 'rgba(6,3,1,0)'); g.fillStyle = G; g.fillRect(x - B * 1.9, 0, B * 3.8, c.h); }
      }, {life: life});
      c.paint(function (g, s) {
        var out = 1 - cl((life + .15 - s) / .2); DMG.python(g, s * 1.5, {x0: x0, step: step, n: n, B: B * (1 + .1 * tug(s)), Y: c.h * .5, u: u, half: c.h * .5, dive: .62, al: 1 - out, amp: c.h * .5 + B * (.3 - .36 * tug(s)) + (1 - eo(s / .16)) * u * .4 + out * u * .4});
      }, {life: life + .15});
      jerk.forEach(function (t, i) { var j; for (j = 0; j < n; j++) c.sparks(x0 + step * (j + .75), c.h * .5, 4 + i * 2, {t: t, v: c.u * 3, col: C.wood, life: .36}); c.puff(c.x, c.h * .8, c.by(1, 3, 4), {t: t, v: c.u, size: c.u * .13, al: .2}); if (c.tier) c.drops(c.x, c.y, c.by(0, 3, 6), {t: t + .04, v: c.u * 2, size: c.u * .045}); });
    });
  }
  function slamGround() {                                       // об землю: карточка падает (fx-drop), касается на 0,38 с
    return S({host: ['fx-nudge', 'fx-drop', 'fx-drop'], sound: 'dmg-slamground'}, function (c) {
      var t = c.tier ? .38 : .06, y = c.h;
      c.shock(c.x, y, c.u * c.by(1, 2, 3), {t: t, col: C.stone, w: c.u * .12, life: .6, ry: .22});
      c.puff(c.x, y, c.by(6, 13, 20), {t: t, sx: c.w * .3, v: c.u * 2.2, vy: -14, size: c.u * .22, grow: c.u * .5, al: .34, life: 1.1});
      c.chips(c.x, y, c.by(5, 12, 20), {t: t, sx: c.w * .2, v: c.u * 4.4, size: c.u * .045, cols: ROCK, a: UP, s: 1.2});
      c.cracks(c.x, y - 2, {t: t, n: c.by(5, 7, 10), len: c.u * c.by(.5, 1, 1.5), flat: .5, life: 1.1}); c.bloom(c.x, y, c.u * c.by(.4, .7, 1), C.stone[0], t, .3, .6);
    });
  }

  /* ---------- природное оружие ---------- */
  function bite() {                                             // челюсти смыкаются на 0,17 с, на карточке остаются следы зубов
    return S({host: ['fx-nudge', 'fx-shake', 'fx-shake-big'], sound: 'dmg-bite'}, function (c) {
      var R = c.u * c.by(.5, .66, .84), n = c.by(5, 7, 7), x = c.x, y = c.y, snap = .17, rows = [], i;
      for (i = 0; i < n; i++) { var u = (i + .5) / n * 2 - 1; rows.push([u, (Math.abs(Math.abs(u) - .43) < .16 ? .62 : .36) * r(.92, 1.1)]); }
      c.paint(function (g, s) {
        var close = ei(s / snap), open = s > snap + .1 ? eo((s - snap - .1) / .22) : 0, a = 1 - open;
        [-1, 1].forEach(function (d) {
          var gap = R * (1.25 * (1 - close) + .55 * open), base = y + d * (gap - R * .12);
          g.globalAlpha = a; g.save(); g.translate(x, 0);
          rows.forEach(function (p) {
            var tx = p[0] * R + (d > 0 ? R / n : 0), w = R / n * .86, L = R * p[1] * 1.25, yb = base + d * R * (.55 - .3 * p[0] * p[0]), q = g.createLinearGradient(tx - w, 0, tx + w, 0);
            q.addColorStop(0, '#b9a67e'); q.addColorStop(.4, '#fffbea'); q.addColorStop(1, '#cdbb92');
            g.fillStyle = q; g.beginPath(); g.moveTo(tx - w, yb); g.quadraticCurveTo(tx - w * .7, yb - d * L * .6, tx + p[0] * w * -.5, yb - d * L); g.quadraticCurveTo(tx + w * .8, yb - d * L * .5, tx + w, yb); g.closePath(); g.fill();
            g.strokeStyle = 'rgba(40,20,14,.65)'; g.lineWidth = 1.1; g.stroke();
          });
          g.restore();
        });
      }, {life: snap + .34});
      rows.forEach(function (p) { [-1, 1].forEach(function (d) { c.hole(x + p[0] * R, y + d * R * (.42 - .22 * p[0] * p[0]), c.u * (p[1] > .5 ? .042 : .026), snap, 1.3); }); });
      c.star(x, y, R * .8, C.blood, snap, .16); c.drops(x, y, c.by(6, 13, 22), {t: snap, v: c.u * c.by(2.6, 3.6, 4.6), size: c.u * .058});
      c.drips(c.by(2, 3, 4), {t: snap + .1, x: x, sx: R * .8, y: y + R * .3, len: Math.max(8, Math.min(c.h - y - R * .3, c.u * .5)), w: c.u * .024, col: ['#b01a22', '#ff8a7a'], life: 1.2});
      c.shock(x, y, c.u * c.by(.5, .8, 1.1), {t: snap, col: C.blood, w: c.u * .05, life: .34});
    });
  }
  function tentacle() {                                         // хлёсткий шлепок на 0,15 с, следы присосок
    return S({host: ['fx-nudge', 'fx-shake', 'fx-shake-big'], sound: 'dmg-tentacle'}, function (c) {
      var x = c.x, y = c.y, d = c.dir, p = [x - d * c.u * 1.8, y + c.u * .5, x - d * c.u * .4, y - c.u * 1.3, x + d * c.u * .5, y + c.u * .1], sk = ['#a86a9c', '#f0c4e2'], i;
      c.slash(p, {w: c.u * c.by(.2, .28, .36), dur: .17, col: sk, side: d, wound: 0});
      c.dent(x, y, c.u * c.by(.3, .46, .6), .15, 1); c.star(x, y, c.u * c.by(.3, .42, .54), sk, .15, .16);
      for (i = 0; i < c.by(4, 6, 8); i++) (function (k, n) {    // круглые следы присосок вдоль шлепка
        var u = k / (n - 1), sx = x + d * (u * 1.3 - .8) * c.u, sy = y + (Math.pow(u - .55, 2) * .9 - .12) * c.u, R = c.u * (.09 - .04 * u);
        c.paint(function (g, s) { var a = 1 - ei(s / 1.3); g.strokeStyle = rgba('#7a2f6a', .95 * a); g.lineWidth = R * .5; g.beginPath(); g.arc(sx, sy, R, 0, 7); g.stroke(); g.strokeStyle = rgba('#f2b8dc', .8 * a); g.lineWidth = R * .16; g.beginPath(); g.arc(sx, sy, R * 1.2, 3.4, 5.6); g.stroke(); }, {wait: .13 + k * .012, life: 1.3});
      })(i, c.by(4, 6, 8));
      c.drops(x, y, c.by(6, 12, 18), {t: .15, v: c.u * 3.4, size: c.u * .05, cols: ['#b9d7d0', '#8fb8b4', '#d8efe8']});
    });
  }

  /* ---------- привязка к оружию и названиям ---------- */
  var BUILD = {blade: blade, chop: chop, whip: whip, stab: stab, lance: lance, pick: pick, flail: flail, bash: bash, maul: maul, punch: punch};
  var WEAPONS = {
    longsword: ['blade', {}], scimitar: ['blade', {curve: .42, snd: 'dmg-scimitar'}], 'double-bladed-scimitar': ['blade', {curve: .42, double: 1, snd: 'dmg-scimitar-2'}], 'flensing-claws': ['blade', {curve: .5, short: 1, double: 1, len: .8, snd: 'dmg-scimitar-2'}],
    greatsword: ['blade', {curve: .13, wide: 1.6, len: 1.25, snd: 'dmg-greatsword'}], glaive: ['blade', {curve: .3, len: 1.35, wide: 1.25, snd: 'dmg-greatsword'}], sickle: ['blade', {curve: .55, short: 1, len: .72, snd: 'dmg-scimitar'}],
    handaxe: ['chop', {small: 1}], battleaxe: ['chop', {}], greataxe: ['chop', {big: 1}], halberd: ['chop', {diag: 1}], whip: ['whip', {}],
    dagger: ['stab', {n: 2, snd: 'dmg-stab-2'}], shortsword: ['stab', {n: 1}], rapier: ['stab', {n: 3, thin: 1, snd: 'dmg-rapier'}],
    spear: ['lance', {}], pike: ['lance', {long: 1}], trident: ['lance', {prongs: 1, snd: 'dmg-tines'}], lance: ['lance', {charge: 1}],
    'war-pick': ['pick', {}], morningstar: ['flail', {}], flail: ['flail', {twice: 1, snd: 'dmg-flail-2'}],
    club: ['bash', {snd: 'dmg-club'}], greatclub: ['bash', {big: 1, snd: 'dmg-club'}], mace: ['bash', {steel: 1}], quarterstaff: ['bash', {staff: 1, snd: 'dmg-staff'}], 'light-hammer': ['bash', {steel: 1}],
    maul: ['maul', {}], warhammer: ['maul', {small: 1}], unarmed: ['punch', {}]
  };
  Object.keys(WEAPONS).forEach(function (id) { DMG.add('w:' + id, BUILD[WEAPONS[id][0]](WEAPONS[id][1])); });
  // без выбранного оружия — по виду урона
  DMG.add('w:slash', blade({})); DMG.add('w:pierce', stab({})); DMG.add('w:bludg', bash({steel: 1}));
  DMG.add('type:slash', blade({})); DMG.add('type:pierce', stab({})); DMG.add('type:bludg', bash({steel: 1}));
  // рукопашные приёмы (подтипы подбираются по тексту действия: fx_hits.py)
  DMG.add('w:punch', punch({})); DMG.add('w:kick', kick()); DMG.add('w:headbutt', headbutt()); DMG.add('w:flurry', flurry());
  DMG.add('w:shield', shieldBash()); DMG.add('w:improvised', improvised()); DMG.add('w:grapple', grapple()); DMG.add('w:slamground', slamGround());
  // природное оружие существ («Когти» остаются прежними когтями)
  DMG.add('n:bite', bite()); DMG.add('n:slam', maul({small: 1, snd: 'dmg-slam'})); DMG.add('n:sting', stab({n: 1, venom: 1})); DMG.add('n:tentacle', tentacle());
  DMG.add('n:squeeze', squeeze()); DMG.add('n:punch', punch({})); DMG.add('n:kick', kick());

  /* ---------- звук ---------- */
  var TUNES = FX.TUNES;
  function v(tier) { return tier === 'light' ? .55 : tier === 'heavy' ? 1.3 : 1; }
  function low(a, tier, f, vol) { if (tier === 'heavy') tn(a, f || 95, 0, .35, 'sine', vol || .4, 40); }
  TUNES['dmg-blade'] = function (a, t) { var k = v(t); nz(a, 0, .12, .22 * k, 3000, 900); noise(a, .08, .03, .12 * k, 5000); tn(a, 180, .06, .1, 'sine', .08 * k, 100); low(a, t); };
  TUNES['dmg-chop'] = function (a, t) { var k = v(t); nz(a, 0, .15, .25 * k, 900, 300); tn(a, 90, .1, .25, 'sine', .4 * k, 45); noise(a, .1, .1, .25 * k, 700); if (t !== 'light') noise(a, .12, .06, .2 * k, 2500); low(a, t); };
  TUNES['dmg-whip'] = function (a, t) { var k = v(t); nz(a, 0, .1, .18 * k, 2500, 6000); noise(a, .1, .03, .45 * k, 6000); if (t === 'heavy') noise(a, .2, .03, .35, 6000); };
  TUNES['dmg-stab'] = function (a, t) { var k = v(t); nz(a, 0, .06, .15 * k, 2200, 1200); tn(a, 520, .04, .06, 'triangle', .07 * k, 260); tn(a, 120, .07, .1, 'sine', .1 * k, 70); if (t === 'heavy') tn(a, 520, .14, .06, 'triangle', .06, 260); low(a, t, 110, .25); };
  TUNES['dmg-sting'] = function (a, t) { var k = v(t); nz(a, 0, .05, .15 * k, 3000, 1800); tn(a, 900, .03, .08, 'triangle', .05 * k, 500); tn(a, 110, .06, .12, 'sine', .08 * k, 70); };
  TUNES['dmg-lance'] = function (a, t) { var k = v(t); nz(a, 0, .18, .2 * k, 1500, 700); tn(a, 100, .15, .18, 'sine', .3 * k, 50); noise(a, .15, .06, .2 * k, 1200); low(a, t); };
  TUNES['dmg-pick'] = function (a, t) { var k = v(t); noise(a, 0, .05, .3 * k, 1800); tn(a, 700, 0, .08, 'square', .05 * k, 400); tn(a, 110, .04, .2, 'sine', .3 * k, 50); low(a, t); };
  TUNES['dmg-flail'] = function (a, t) { var k = v(t), i; for (i = 0; i < 5; i++) noise(a, i * .03, .03, .14 * k, 3000 + i * 500); tn(a, 130, .14, .2, 'sine', .35 * k, 60); if (t !== 'light') tn(a, 130, .3, .2, 'sine', .3 * k, 60); if (t === 'heavy') { tn(a, 130, .46, .2, 'sine', .3, 60); tn(a, 130, .62, .2, 'sine', .3, 60); } };
  TUNES['dmg-bash'] = function (a, t) { var k = v(t); tn(a, 120, 0, .22, 'sine', .5 * k, 50); noise(a, 0, .08, .25 * k, 500); low(a, t); };
  TUNES['dmg-maul'] = function (a, t) { var k = v(t); tn(a, 80, 0, .35, 'sine', .6 * k, 35); noise(a, 0, .1, .35 * k, 400); tn(a, 147, .05, .8, 'sine', .06 * k); tn(a, 405, .05, .45, 'sine', .03 * k); low(a, t, 70, .5); };
  TUNES['dmg-punch'] = function (a, t) { var k = v(t); tn(a, 100, 0, .12, 'sine', .45 * k, 60); noise(a, 0, .06, .2 * k, 800); low(a, t); };
  TUNES['dmg-kick'] = function (a, t) { var k = v(t); nz(a, 0, .1, .15 * k, 1200, 600); tn(a, 100, .08, .12, 'sine', .4 * k, 60); noise(a, .08, .06, .2 * k, 700); low(a, t); };
  TUNES['dmg-headbutt'] = function (a, t) { var k = v(t); tn(a, 70, 0, .25, 'sine', .55 * k, 40); noise(a, .02, .1, .25 * k, 300); noise(a, .05, .05, .2 * k, 1500); low(a, t, 80, .5); };
  TUNES['dmg-flurry'] = function (a, t) { var k = v(t), n = t === 'light' ? 1 : t === 'normal' ? 3 : 5, i; for (i = 0; i < n; i++) { tn(a, 100 + i * 6, i * .07, .1, 'sine', .35 * k, 60); noise(a, i * .07, .05, .16 * k, 800 + i * 100); } };
  TUNES['dmg-shield'] = function (a, t) { var k = v(t); tn(a, 320, 0, .3, 'sine', .12 * k, 240); noise(a, 0, .05, .3 * k, 2000); tn(a, 160, 0, .15, 'sine', .3 * k, 80); low(a, t); };
  TUNES['dmg-improvised'] = function (a, t) { var k = v(t), i; noise(a, 0, .06, .3 * k, 1500); for (i = 0; i < (t === 'light' ? 2 : 5); i++) tn(a, 2000 + Math.random() * 3000, .04 + Math.random() * .2, .08, 'sine', .04 * k); tn(a, 120, 0, .12, 'sine', .25 * k, 70); };
  TUNES['dmg-bite'] = function (a, t) { var k = v(t); noise(a, 0, .02, .3 * k, 3000); noise(a, .09, .02, .3 * k, 3000); nz(a, .12, .12, .15 * k, 800, 300); if (t === 'heavy') noise(a, .2, .04, .25, 2000); };
  TUNES['dmg-tentacle'] = function (a, t) { var k = v(t); nz(a, 0, .12, .2 * k, 700, 300); tn(a, 140, .08, .1, 'sine', .25 * k, 70); noise(a, .1, .05, .15 * k, 600); low(a, t); };
  TUNES['dmg-squeeze'] = function (a, t) { var k = v(t); tn(a, 80, 0, .6, 'sawtooth', .06 * k, 60); tn(a, 85, 0, .6, 'sawtooth', .04 * k, 62); noise(a, .2, .1, .15 * k, 500); if (t === 'heavy') noise(a, .5, .08, .25, 400); };
  TUNES['dmg-slamground'] = function (a, t) { var k = v(t), i; tn(a, 70, .26, .4, 'sine', .6 * k, 35); noise(a, .26, .15, .3 * k, 350); for (i = 0; i < 3; i++) noise(a, .45 + i * .08, .03, .12 * k, 2000 + i * 500); };
  // у этих ударов своя запись (static/fx-picks.js); если файл не загрузился — синтез похожего удара
  [['scimitar', 'blade'], ['greatsword', 'blade'], ['tines', 'lance'], ['club', 'bash'], ['slam', 'maul'], ['claws', 'blade']].forEach(function (x) { TUNES['dmg-' + x[0]] = TUNES['dmg-' + x[1]]; });
  function series(name, times) { return function (a, t) { times.slice(0, t === 'light' ? 1 : 9).forEach(function (at) { setTimeout(function () { try { TUNES[name](a, t); } catch (e) { /* без звука */ } }, at * 1000); }); }; }
  TUNES['dmg-scimitar-2'] = series('dmg-blade', [0, .2]); TUNES['dmg-stab-2'] = series('dmg-stab', [0, .13]); TUNES['dmg-rapier'] = series('dmg-stab', [0, .13, .26]); TUNES['dmg-flail-2'] = TUNES['dmg-flail']; TUNES['dmg-staff'] = series('dmg-bash', [.05, .24]);
})();
