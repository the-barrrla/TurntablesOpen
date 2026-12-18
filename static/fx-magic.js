/* Ролики урона по магическому типу: огонь, холод, электричество, звук, кислота, яд, некротика, излучение, сила, психический
  . Тип читается по цвету, форме и движению карточки, даже без звука.
   Подключается после fx-ranged.js (берёт кирпичики из FX.DMG.p и пламя из fx-ranged.css). Все ролики: ключ «type:<тип>». */
(function () {
  'use strict';
  var FX = window.FX;
  if (!FX || !FX.DMG || !FX.DMG.p) return;
  var H = FX.h, DMG = FX.DMG, P = DMG.p, by = P.by, rnd = H.rnd, tn = FX.tone, noise = FX.noise, nz = FX.nz;
  var COL = {fire: 'var(--fx-fire)', cold: 'var(--fx-cold)', lightning: 'var(--fx-lightning)', thunder: 'var(--fx-thunder)', acid: 'var(--fx-acid)', poison: 'var(--fx-poison)',
             necrotic: 'var(--fx-necrotic)', radiant: 'var(--fx-radiant)', force: 'var(--fx-force)', psychic: 'var(--fx-psychic)'};
  function f2(n) { return n.toFixed(2); }

  /* ---------- кирпичики ---------- */
  function wash(c, t, pk, dur, flat) {              // цветная вспышка на всю карточку
    return '<i class="fxd-wash' + (flat ? ' flat' : '') + '" style="--fx-c:' + c + ';--d:' + f2(t) + 's;--pk:' + pk + ';--dur:' + dur + 's"></i>';
  }
  function edge(c, t, dur, size, twice) {            // свечение по краям карточки
    return '<i class="fxd-edge' + (twice ? ' twice' : '') + '" style="--fx-c:' + c + ';--d:' + f2(t) + 's;--dur:' + dur + 's;--sz:' + size + 'px"></i>';
  }
  function risers(n, c, t, size, dur, up, ring) {     // поднимающиеся частицы: искры, пузырьки, дымок
    var h = '';
    for (var i = 0; i < n; i++) h += '<i class="fxd-rise' + (ring ? ' ring' : '') + '" style="left:' + rnd(6, 94).toFixed(1) + '%;--fx-c:' + c + ';--s:' + Math.round(size * rnd(.7, 1.3)) + 'px;--d:' + f2(t + rnd(0, .5)) +
      's;--dur:' + (dur * rnd(.8, 1.2)).toFixed(2) + 's;--up:' + up + 'px;--dx:' + Math.round(rnd(-14, 14)) + 'px"></i>';
    return h;
  }
  function flame(x, bottom, size, t) { return '<i class="fxd-flame" style="left:' + x.toFixed(1) + '%;bottom:' + bottom + ';--s:' + size + 'px;--d:' + f2(t) + 's"></i>'; }
  function zigPts(x0, y0, x1, y1, n, jx, jy) {
    var pts = [[x0, y0]], i;
    for (i = 1; i < n; i++) pts.push([x0 + (x1 - x0) * i / n + rnd(-jx, jx), y0 + (y1 - y0) * i / n + rnd(-jy, jy)]);
    pts.push([x1, y1]);
    return pts;
  }
  function pathOf(pts) { return 'M' + pts.map(function (p) { return p[0].toFixed(1) + ' ' + p[1].toFixed(1); }).join(' L'); }
  function cornerPos(i) { return [[0, 0], [100, 0], [0, 100], [100, 100]][i]; }

  /* ---------- огонь ---------- */
  function fire(d, tier, sh) {
    var C = COL.fire, h = wash(C, sh, by(tier, .4, .65, .9), by(tier, .5, .8, 1.1));
    if (tier === 'heavy') h += wash('#fff6d0', sh, .75, .3, true) + wash('#000', sh + .3, .35, 1.2, true);
    h += edge(C, sh, by(tier, .9, 1.5, 2.1), by(tier, 12, 20, 30));
    var n = by(tier, 4, 10, 16), i;
    for (i = 0; i < n; i++) h += flame(tier === 'light' ? rnd(6, 24) : rnd(5, 95), '-4px', Math.round(by(tier, 12, 18, 26) * rnd(.8, 1.3)), sh + .04 + rnd(0, .3));
    if (tier === 'heavy') for (i = 0; i < 6; i++) h += flame(i % 2 ? rnd(0, 6) : rnd(94, 100), rnd(10, 60).toFixed(0) + '%', 20, sh + .15 + rnd(0, .4));
    h += risers(by(tier, 3, 7, 12), '#ffb23a', sh + .1, 5, 1.1, 70) + (tier !== 'light' ? risers(by(tier, 0, 2, 4), 'rgba(70,70,70,.7)', sh + .4, 16, 1.6, 60) : '');
    return {html: h, host: by(tier, 'fx-nudge', 'fx-tremble', 'fx-tremble'), sound: 'dmg-fire'};
  }

  /* ---------- холод ---------- */
  function cold(d, tier, sh) {
    var C = COL.cold, h = wash(C, sh, by(tier, .3, .45, .6), by(tier, .5, .8, 1)) + edge('#eaf8ff', sh + .05, by(tier, 1.2, 1.8, 2.4), by(tier, 8, 16, 26));
    var corners = tier === 'light' ? [Math.floor(rnd(0, 4))] : [0, 1, 2, 3], names = ['tl', 'tr', 'bl', 'br'];
    corners.forEach(function (c, i) { h += '<i class="fxd-ice ' + names[c] + '" style="--s:' + by(tier, 46, 64, 92) + 'px;--d:' + f2(sh + .05 + i * .06) + 's;--tot:' + by(tier, 1.3, 1.8, 2.4) + 's"></i>'; });
    h += P.bits(50, 50, by(tier, 4, 8, 14), by(tier, 30, 44, 62), '#eaf8ff', sh + .1, 'fxc-glint');
    if (tier === 'heavy') h += P.bits(50, 50, 12, 70, C, sh + 1.1);          // иней трескается, осколки сыплются
    return {html: h, host: by(tier, 'fx-nudge', 'fx-shiver', 'fx-shiver'), sound: 'dmg-cold'};
  }

  /* ---------- электричество ---------- */
  function lightning(d, tier, sh) {
    var C = COL.lightning, w = by(tier, 2.2, 3.4, 4.6), bolts = tier === 'heavy' ? 2 : 1, paths = '', i;
    for (i = 0; i < bolts; i++) {
      var x = rnd(28, 72) + i * 16, pts = zigPts(x, -6, x + rnd(-16, 16), 106, 7, 7, 4), t = sh + .06 + i * .12;
      paths += P.stroke(pathOf(pts), {c: C, w: w + 3, t: t, tot: .5}) + P.stroke(pathOf(pts), {c: '#fff', w: w, t: t, tot: .5});
      if (tier !== 'light') { var b = pts[2 + (i % 2)]; paths += P.stroke(pathOf(zigPts(b[0], b[1], b[0] + rnd(-30, 30), b[1] + rnd(10, 30), 3, 4, 3)), {c: C, w: 2, t: t + .08, tot: .4}); }
    }
    var arcs = by(tier, 2, 5, 8);
    for (i = 0; i < arcs; i++) {
      var side = Math.floor(rnd(0, 4)), a = rnd(6, 80), q = [[a, 2, a + rnd(10, 24), 2], [a, 98, a + rnd(10, 24), 98], [2, a, 2, a + rnd(10, 24)], [98, a, 98, a + rnd(10, 24)]][side];
      paths += P.stroke(pathOf(zigPts(q[0], q[1], q[2], q[3], 4, side < 2 ? 2 : 4, side < 2 ? 5 : 2)), {c: C, w: 1.8, t: sh + rnd(0, .4), tot: .35});
    }
    var h = '<i class="fxd-strobe" style="--fx-c:' + C + ';--d:' + f2(sh) + 's;--n:' + by(tier, 1, 2, 3) + '"></i>' + P.svg(paths) + wash(C, sh, .35, .5);
    h += P.bits(50, 50, by(tier, 3, 6, 10), by(tier, 30, 46, 62), C, sh + .1, 'fxc-glint');
    return {html: '<span class="fxd" style="inset:0">' + h + '</span>', host: by(tier, 'fx-nudge', 'fx-jitter', 'fx-jitter'), sound: 'dmg-lightning'};
  }

  /* ---------- звук ---------- */
  function thunder(d, tier, sh) {
    var C = COL.thunder, h = P.flash(50, 50, by(tier, 50, 80, 120), '#dfe6f2', sh, true), n = by(tier, 1, 2, 3), i, lines = '', k = by(tier, 4, 8, 12);
    for (i = 0; i < n; i++) h += P.ring(50, 50, by(tier, 90, 140, 190) * (1 + i * .35), C, sh + .03 + i * .1, 4) + '<i class="fxd-ghost" style="--fx-c:' + C + ';--d:' + f2(sh + i * .07) + 's"></i>';
    for (i = 0; i < k; i++) { var a = i / k * Math.PI * 2, r0 = 12, r1 = rnd(36, 48); lines += P.stroke('M' + (50 + Math.cos(a) * r0).toFixed(1) + ' ' + (50 + Math.sin(a) * r0 * .6).toFixed(1) + ' L' + (50 + Math.cos(a) * r1).toFixed(1) + ' ' + (50 + Math.sin(a) * r1 * .6).toFixed(1), {c: '#dfe6f2', w: 1.4, t: sh + .02, tot: .5}); }
    h += P.svg(lines) + P.dust(50, 95, tier, sh + .05) + P.dust(5, 50, tier, sh + .05) + P.dust(95, 50, tier, sh + .05);
    return {html: '<span class="fxd" style="inset:0">' + h + '</span>', host: by(tier, 'fx-nudge', 'fx-push', 'fx-shake-big'), sound: 'dmg-thunder'};
  }

  /* ---------- кислота ---------- */
  function acid(d, tier, sh) {
    var C = COL.acid, h = wash(C, sh, by(tier, .25, .35, .45), by(tier, .7, 1, 1.3)) + edge(C, sh, by(tier, 1, 1.6, 2.2), by(tier, 8, 14, 22)), n = by(tier, 2, 5, 8), i;
    for (i = 0; i < n; i++) h += '<i class="fxd-blob" style="left:' + rnd(8, 92).toFixed(1) + '%;top:' + rnd(14, 86).toFixed(1) + '%;--s:' + Math.round(rnd(8, 16) * by(tier, 1, 1.2, 1.5)) + 'px;--d:' + f2(sh + rnd(0, .5)) + 's"></i>';
    for (i = 0; i < by(tier, 2, 4, 7); i++) h += '<i class="fxd-drip" style="left:' + rnd(6, 94).toFixed(1) + '%;--len:' + Math.round(rnd(40, 90)) + '%;--d:' + f2(sh + .1 + rnd(0, .5)) + 's"></i>';
    if (tier === 'heavy') h += risers(4, 'rgba(225,240,190,.7)', sh + .3, 14, 1.5, 50);
    return {html: '<span class="fxd" style="inset:0">' + h + '</span>', host: by(tier, 'fx-nudge', 'fx-tremble', 'fx-tremble'), sound: 'dmg-acid'};
  }

  /* ---------- яд ---------- */
  function poison(d, tier, sh) {
    var C = COL.poison, h = wash(C, sh, by(tier, .25, .35, .45), by(tier, .8, 1.1, 1.4)), n = by(tier, 1, 3, 5), i;
    for (i = 0; i < n; i++) h += '<i class="fxd-mist" style="left:' + rnd(0, 80).toFixed(1) + '%;--fx-c:' + C + ';--s:' + Math.round(rnd(50, 80) * by(tier, .8, 1, 1.2)) + 'px;--d:' + f2(sh + i * .12) + 's"></i>';
    h += risers(by(tier, 4, 9, 14), C, sh + .05, 7, 1.3, 55, true) + P.bits(50, 55, by(tier, 3, 6, 10), by(tier, 24, 36, 50), C, sh + .05);
    if (tier === 'heavy') h += edge(C, sh, 1.6, 26, true);
    return {html: '<span class="fxd" style="inset:0">' + h + '</span>', host: by(tier, 'fx-nudge', 'fx-sway', 'fx-sway'), sound: 'dmg-poison'};
  }

  /* ---------- некротика ---------- */
  function necrotic(d, tier, sh) {
    var C = COL.necrotic, paths = '', i, n = tier === 'light' ? 1 : 4;
    for (i = 0; i < n; i++) {
      var c = cornerPos(tier === 'light' ? Math.floor(rnd(0, 4)) : i), m = [50 + rnd(-6, 6), 50 + rnd(-6, 6)], q = [c[0] + (m[0] - c[0]) * .35 + rnd(-10, 10), c[1] + (m[1] - c[1]) * .35 + rnd(-14, 14)];
      var d1 = 'M' + c[0] + ' ' + c[1] + ' Q' + q[0].toFixed(1) + ' ' + q[1].toFixed(1) + ' ' + m[0].toFixed(1) + ' ' + m[1].toFixed(1);
      paths += P.stroke(d1, {c: '#12061c', w: by(tier, 4, 5.5, 7), t: sh + i * .06, tot: 1.5}) + P.stroke(d1, {c: '#b378e8', w: by(tier, 1.6, 2.4, 3.2), t: sh + i * .06, tot: 1.5});
      if (tier !== 'light') paths += P.stroke('M' + q[0].toFixed(1) + ' ' + q[1].toFixed(1) + ' l' + rnd(-14, 14).toFixed(0) + ' ' + rnd(-18, 18).toFixed(0), {c: '#b378e8', w: 1.5, t: sh + .2 + i * .06, tot: 1.2});
    }
    var h = '<i class="fxd-drain" style="--d:' + f2(sh) + 's;--dur:' + by(tier, .9, 1.4, 2) + 's;--g:' + by(tier, .5, .8, 1) + '"></i>' + edge(C, sh, by(tier, 1, 1.6, 2.2), by(tier, 16, 28, 44)) + P.svg(paths) +
      risers(by(tier, 2, 4, 7), 'rgba(200,160,235,.85)', sh + .2, 7, 1.7, 80);
    return {html: '<span class="fxd" style="inset:0">' + h + '</span>', host: by(tier, 'fx-nudge', 'fx-sag', 'fx-sag'), sound: 'dmg-necrotic'};
  }

  /* ---------- излучение ---------- */
  function radiant(d, tier, sh) {
    var C = COL.radiant, h = wash('#fff7d0', sh, by(tier, .55, .85, 1), by(tier, .6, .8, 1.1), true) + '<i class="fxd-rays" style="--fx-c:' + C + ';--d:' + f2(sh) + 's;--h:' + by(tier, 60, 110, 170) + '%"></i>';
    if (tier === 'heavy') h += wash(C, sh + .25, .6, .9) + P.ring(50, 50, 140, C, sh + .1, 3);
    h += P.bits(50, 40, by(tier, 5, 10, 16), by(tier, 34, 52, 72), C, sh + .05, 'fxc-glint') + P.flash(50, 50, by(tier, 40, 70, 110), C, sh + .03, true);
    return {html: '<span class="fxd" style="inset:0">' + h + '</span>', host: by(tier, 'fx-nudge', 'fx-tremble', 'fx-tremble'), sound: 'dmg-radiant'};
  }

  /* ---------- силовое поле ---------- */
  function force(d, tier, sh) {
    var C = COL.force, h = wash(C, sh, by(tier, .3, .45, .6), .6) + P.flash(50, 50, by(tier, 40, 64, 96), '#f1e4ff', sh, true), n = by(tier, 1, 2, 3), i;
    for (i = 0; i < n; i++) h += '<i class="fxd-sq" style="--fx-c:' + C + ';--d:' + f2(sh + .04 + i * .1) + 's"></i>';
    h += '<i class="fxd-grid" style="--fx-c:' + C + ';--d:' + f2(sh + .02) + 's;--op:' + by(tier, .0, .5, .8) + '"></i>';
    if (tier !== 'light') h += P.svg(P.cracks(50, 50, tier, sh + .06, '#e6d2ff'));
    return {html: '<span class="fxd" style="inset:0">' + h + '</span>', host: by(tier, 'fx-nudge', 'fx-dent', 'fx-dent'), sound: 'dmg-force'};
  }

  /* ---------- психический ---------- */
  function psychic(d, tier, sh) {
    var C = COL.psychic, h = wash(C, sh, by(tier, .2, .3, .45), .8) + '<i class="fxd-scan" style="--d:' + f2(sh) + 's;--dur:' + by(tier, .6, .9, 1.3) + 's"></i>', n = by(tier, 2, 5, 8), i;
    for (i = 0; i < n; i++) h += '<i class="fxd-slice ' + (i % 2 ? 'a' : 'b') + '" style="top:' + rnd(4, 90).toFixed(1) + '%;--h:' + Math.round(rnd(5, 14)) + '%;--dx:' + Math.round(rnd(6, 22) * (i % 2 ? 1 : -1)) + 'px;--d:' + f2(sh + rnd(0, .5)) + 's"></i>';
    h += P.ring(50, 50, by(tier, 60, 90, 130), C, sh + .02, 1.5) + P.ring(50, 50, by(tier, 90, 130, 180), C, sh + .14, 1.5);
    if (tier === 'heavy') h += edge(C, sh, 1.4, 30, true) + '<i class="fxd-noise" style="--d:' + f2(sh + .1) + 's"></i>';
    return {html: '<span class="fxd" style="inset:0">' + h + '</span>', host: 'fx-none', sound: 'dmg-psychic'};
  }

  var R = {fire: fire, cold: cold, lightning: lightning, thunder: thunder, acid: acid, poison: poison, necrotic: necrotic, radiant: radiant, force: force, psychic: psychic};
  Object.keys(R).forEach(function (t) { DMG.add('type:' + t, R[t]); });

  DMG.m = {COL: COL, wash: wash, edge: edge, risers: risers, flame: flame, zigPts: zigPts, pathOf: pathOf, cornerPos: cornerPos, f2: f2};    // для fx-spells.js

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
