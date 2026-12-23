/* Ролики отдельных заклинаний и умений.
   Заклинание рисует свою фигуру (комета, луч, столб, веер, дротики, метеориты …) и в момент попадания добавляет тихий слой своего типа урона
   (fx-magic.js). Заклинания без записи играют ролик по типу урона. Подключается после fx-magic.js. */
(function () {
  'use strict';
  var FX = window.FX;
  if (!FX || !FX.DMG || !FX.DMG.m || !FX.DMG.flight) return;
  var H = FX.h, DMG = FX.DMG, P = DMG.p, M = DMG.m, by = P.by, rnd = H.rnd, tn = FX.tone, noise = FX.noise, nz = FX.nz, TUNES = FX.TUNES, S = DMG.sprites, f2 = M.f2;
  var STEEL = 'var(--fx-steel)', GOLD = 'var(--fx-radiant)';
  function col(t) { return M.COL[t] || STEEL; }
  function pick(a) { return a[Math.floor(Math.random() * a.length)]; }

  /* ---------- рисунки снарядов заклинаний ---------- */
  var TAIL = '<defs><linearGradient id="fxsg"><stop offset="0" style="stop-color:var(--liq);stop-opacity:0"/><stop offset="1" style="stop-color:var(--liq)"/></linearGradient></defs>';
  S.orb = ['0 0 44 14', TAIL + '<polygon points="0,7 36,2.5 36,11.5" fill="url(#fxsg)"/><circle cx="37" cy="7" r="7" style="fill:var(--liq)" opacity=".55"/><circle cx="37" cy="7" r="4.2" fill="#fff"/>'];
  S.glowDart = ['0 0 30 8', TAIL + '<polygon points="0,4 24,1.5 24,6.5" fill="url(#fxsg)"/><circle cx="25" cy="4" r="4" style="fill:var(--liq)" opacity=".6"/><circle cx="25" cy="4" r="2.2" fill="#fff"/>'];
  S.arrowG = ['0 0 44 10', '<path d="M6 5H38" stroke="#6b8f2a" stroke-width="1.3"/><polygon points="44,5 36,2 36,8" style="fill:var(--fx-acid)"/><polygon points="0,0.5 8,4.4 8,5.6 0,9.5 3.5,5" fill="#7bc96f"/><polygon points="4,1.5 12,4.6 12,5.4 4,8.5 7,5" fill="#b6e63a"/>'];
  S.ghostHammer = ['0 0 30 18', '<rect x="1" y="7.5" width="21" height="3" rx="1.5" style="fill:var(--liq)" opacity=".8"/><rect x="19" y="1" width="10" height="16" rx="2" style="fill:var(--liq)" opacity=".85"/><rect x="19" y="1" width="10" height="16" rx="2" fill="none" stroke="#fff" stroke-width=".8" opacity=".85"/>'];
  var HAND = '<svg viewBox="0 0 40 44" aria-hidden="true"><g style="fill:var(--fx-c)"><rect x="7" y="22" width="26" height="18" rx="7"/><rect x="7" y="6" width="5" height="22" rx="2.5"/><rect x="14" y="2" width="5" height="26" rx="2.5"/><rect x="21" y="3" width="5" height="25" rx="2.5"/><rect x="28" y="8" width="5" height="20" rx="2.5"/><rect x="1" y="20" width="5" height="14" rx="2.5" transform="rotate(-20 3 27)"/></g></svg>';
  var FACE = '<svg viewBox="0 0 40 50" aria-hidden="true"><ellipse cx="20" cy="25" rx="16" ry="22" fill="#e8e0f0" opacity=".9"/><ellipse cx="13" cy="20" rx="4.5" ry="7" fill="#12061c"/><ellipse cx="27" cy="20" rx="4.5" ry="7" fill="#12061c"/><ellipse cx="20" cy="38" rx="6" ry="8" fill="#12061c"/></svg>';

  /* ---------- кирпичики ---------- */
  function wrap(inner) { return '<span class="fxd" style="inset:0;' + (Math.random() < .5 ? 'transform:scaleX(-1)' : '') + '">' + inner + '</span>'; }
  function glowLine(path, c, w, t, tot) { return P.stroke(path, {c: c, w: w + 5, t: t, tot: tot || .6}) + P.stroke(path, {c: '#fff', w: Math.max(1.2, w * .45), t: t + .01, tot: tot || .6}); }
  function column(x, w, c, c2, t, up) { return '<i class="fxd-col' + (up ? ' up' : '') + '" style="--x:' + x + '%;--w:' + w + '%;--fx-c:' + c + ';--c2:' + c2 + ';--d:' + f2(t) + 's"></i>'; }
  function fall(n, kind, c, t, size, ys) {
    var h = '', i;
    for (i = 0; i < n; i++) {
      var x = rnd(8, 92), y = ys ? ys[i % ys.length] : rnd(30, 90);
      h += '<i class="fxd-fall ' + kind + '" style="left:' + x.toFixed(1) + '%;--x1:' + x.toFixed(1) + '%;--x0:' + (x - (kind === 'meteor' ? 24 : 0)).toFixed(1) + '%;--y:' + y.toFixed(1) + '%;--d:' + f2(t + i * (kind === 'meteor' ? .24 : .05) + rnd(0, .08)) + 's;--s:' + size + 'px;--fx-c:' + c + '"></i>';
    }
    return h;
  }
  function typeLayer(spec, tier, at, d) {           // тихий слой типа урона в момент попадания
    var ts = (spec.layer || spec.t || '').split('+').filter(Boolean);
    if (!ts.length) return '';
    var fn = DMG.recipe({k: 'm', s: '', t: ts});
    return fn ? fn(d, tier === 'heavy' ? 'normal' : 'light', at).html : '';
  }
  function flightTier(tier) { return tier === 'light' ? 'normal' : tier; }
  function mark(x, y, t) { return '<i class="fxd-mark" style="left:' + x + '%;top:' + y + '%;--d:' + f2(t) + 's">' + H.ICON.star4 + '</i>'; }

  /* ---------- мотивы: (d, tier, sh, spec) -> {html, imp (когда попадает, с), host} ---------- */
  var MOTIF = {
    comet: function (d, tier, sh, s) {
      var c = col(s.t0), hit = DMG.flight({spr: 'orb', w: Math.round((s.small ? 32 : 46) * by(tier, .85, 1, 1.25)), fly: .3, arc: 8, stick: 0, liq: s.color || c}, flightTier(tier), sh), h = hit.html;
      h += P.flash(hit.x, hit.y, by(tier, 44, 70, 104), s.color || c, hit.t, true) + P.ring(hit.x, hit.y, by(tier, 50, 84, 124), s.color || c, hit.t + .03, 2) + P.bits(hit.x, hit.y, by(tier, 4, 8, 12), by(tier, 28, 44, 62), s.color || c, hit.t);
      if (s.mark) h += mark(hit.x, hit.y, hit.t + .1);
      return {html: h, imp: hit.t - sh};
    },
    lob: function (d, tier, sh, s) {        // пузырь кислоты летит дугой и лопается
      var c = col(s.t0), hit = DMG.flight({spr: 'orb', w: 30, fly: .34, arc: 34, stick: 0, liq: c}, flightTier(tier), sh);
      return {html: hit.html + P.flash(hit.x, hit.y, by(tier, 40, 64, 96), c, hit.t, true) + P.bits(hit.x, hit.y, by(tier, 5, 10, 16), by(tier, 28, 44, 62), c, hit.t), imp: hit.t - sh};
    },
    arrowspr: function (d, tier, sh, s) {
      var hit = DMG.flight({spr: 'arrowG', w: 46, fly: .3, arc: 22, stick: 1, wob: .5}, flightTier(tier), sh);
      return {html: hit.html + P.flash(hit.x, hit.y, by(tier, 30, 48, 70), col(s.t0), hit.t, true) + P.bits(hit.x, hit.y, by(tier, 4, 8, 12), 36, col(s.t0), hit.t), imp: hit.t - sh};
    },
    puff: function (d, tier, sh, s) {
      var c = col(s.t0), left = Math.random() < .5, h = '', i;
      for (i = 0; i < by(tier, 2, 4, 6); i++) h += '<i class="fxd-mist" style="left:' + (left ? rnd(-6, 40) : rnd(50, 96)).toFixed(1) + '%;bottom:' + rnd(10, 50).toFixed(0) + '%;--fx-c:' + c + ';--s:' + Math.round(rnd(40, 70)) + 'px;--d:' + f2(sh + i * .07) + 's"></i>';
      return {html: h + P.flash(left ? 20 : 80, 50, 60, c, sh + .05, true), imp: .15};
    },
    beam: function (d, tier, sh, s) {
      var c = s.color || col(s.t0), n = s.beams ? by(tier, s.beams[0], s.beams[1], s.beams[2]) : 1, left = Math.random() < .5, paths = '', h = '', i;
      for (i = 0; i < n; i++) {
        var y0 = 50 + (i - (n - 1) / 2) * (n > 2 ? 22 : 30) + rnd(-4, 4), y1 = y0 + rnd(-8, 8), t = sh + i * (s.seq ? .14 : .07);
        paths += glowLine(left ? 'M-6 ' + y0.toFixed(1) + ' L106 ' + y1.toFixed(1) : 'M106 ' + y0.toFixed(1) + ' L-6 ' + y1.toFixed(1), c, (s.thin ? 2.2 : 4) + by(tier, 0, 1, 2), t, .6);
        h += P.flash(50 + rnd(-10, 10), y0, by(tier, 30, 46, 64), c, t + .08, true) + P.bits(50, y0, by(tier, 2, 4, 6), 30, c, t + .08);
      }
      if (s.dust) h += P.bits(50, 50, by(tier, 12, 22, 34), 52, c, sh + .15);
      return {html: P.svg(paths) + h, imp: .12 + (n - 1) * (s.seq ? .14 : .07)};
    },
    column: function (d, tier, sh, s) {
      var c = s.color || col(s.t0), w = (s.wide ? 34 : 18) * by(tier, .7, 1, 1.25), h = column(50, w, c, s.core || '#fff', sh, false);
      if (s.two) h += column(50, w * .5, GOLD, '#fff', sh + .04, false);
      h += P.flash(50, 60, by(tier, 50, 84, 124), c, sh + .12, true) + P.ring(50, 62, by(tier, 70, 110, 160), c, sh + .14, 2) + P.bits(50, 55, by(tier, 4, 9, 14), by(tier, 30, 46, 64), c, sh + .12, 'fxc-glint');
      return {html: h, imp: .16};
    },
    hbolt: function (d, tier, sh, s) {
      var c = col('lightning'), left = Math.random() < .5, pts = M.zigPts(left ? -4 : 104, 44 + rnd(-8, 8), left ? 104 : -4, 54 + rnd(-8, 8), 9, 3, 7), w = by(tier, 2.6, 3.8, 5.2);
      var paths = glowLine(M.pathOf(pts), c, w, sh, .55), i;
      for (i = 0; i < by(tier, 1, 2, 3); i++) { var b = pts[2 + i * 2]; paths += P.stroke(M.pathOf(M.zigPts(b[0], b[1], b[0] + rnd(-20, 20), b[1] + rnd(-24, 24), 3, 4, 3)), {c: c, w: 2, t: sh + .08, tot: .4}); }
      return {html: '<i class="fxd-strobe" style="--fx-c:' + c + ';--d:' + f2(sh) + 's;--n:' + by(tier, 1, 2, 2) + '"></i>' + P.svg(paths) + P.flash(50, 50, by(tier, 50, 80, 120), '#fff', sh + .1, true), imp: .1};
    },
    callbolt: function (d, tier, sh, s) {
      var c = col('lightning'), x = 50 + rnd(-10, 10), pts = M.zigPts(x + rnd(-6, 6), -6, x, 58, 6, 6, 5);
      return {html: '<i class="fxd-strobe" style="--fx-c:' + c + ';--d:' + f2(sh) + 's;--n:' + by(tier, 1, 2, 2) + '"></i>' + P.svg(glowLine(M.pathOf(pts), c, by(tier, 3, 4.4, 6), sh, .5)) +
        P.flash(x, 60, by(tier, 60, 96, 140), '#fff', sh + .08, true) + P.ring(x, 62, by(tier, 70, 110, 160), c, sh + .1, 2) + P.bits(x, 60, by(tier, 4, 8, 12), 44, c, sh + .08, 'fxc-glint'), imp: .1};
    },
    chain: function (d, tier, sh, s) {
      var c = s.color || col('lightning'), pts = [[8, 30], [88, 24], [20, 74], [82, 78]], n = by(tier, 1, 2, 3), paths = '', h = '', i;
      for (i = 0; i < n; i++) {
        var a = pts[i], b = pts[i + 1], t = sh + i * .16;
        paths += glowLine(M.pathOf(M.zigPts(a[0], a[1], b[0], b[1], 6, 4, 6)), c, by(tier, 2.6, 3.4, 4.4), t, .5);
        h += P.flash(b[0], b[1], 40, '#fff', t + .1, true) + P.bits(b[0], b[1], 4, 26, c, t + .1, 'fxc-glint');
      }
      return {html: '<i class="fxd-strobe" style="--fx-c:' + c + ';--d:' + f2(sh) + 's;--n:1"></i>' + P.svg(paths) + h, imp: .1};
    },
    touch: function (d, tier, sh, s) {
      var c = s.color || col(s.t0), right = Math.random() < .5, h = '<i class="fxd-hand' + (right ? ' r' : '') + '" style="--fx-c:' + c + ';--x0:' + (right ? 112 : -12) + '%;--d:' + f2(sh) + 's">' + HAND + '</i>';
      if (s.arc) { var paths = '', i; for (i = 0; i < by(tier, 3, 5, 8); i++) paths += P.stroke(M.pathOf(M.zigPts(50, 50, 50 + rnd(-36, 36), 50 + rnd(-40, 40), 4, 4, 4)), {c: col('lightning'), w: 1.8, t: sh + .22 + rnd(0, .25), tot: .3}); h += P.svg(paths); }
      h += P.flash(50, 52, by(tier, 40, 64, 96), c, sh + .2, true) + P.bits(50, 52, by(tier, 3, 6, 10), 34, c, sh + .22);
      if (s.drain) h += M.risers(by(tier, 3, 6, 9), 'rgba(220,60,70,.9)', sh + .4, 6, 1.2, 70);
      return {html: h, imp: .24, host: by(tier, 'fx-nudge', 'fx-shake', 'fx-shake-big')};
    },
    mock: function (d, tier, sh, s) {
      var h = '', i, g = ['♪', '!', '?', '♫', '✦'];
      for (i = 0; i < by(tier, 2, 5, 9); i++) h += '<i class="fxd-glyph" style="left:' + rnd(6, 92).toFixed(1) + '%;--s:' + Math.round(rnd(14, 24)) + 'px;--fx-c:' + col('psychic') + ';--d:' + f2(sh + rnd(0, .5)) + 's;--r:' + Math.round(rnd(-30, 30)) + 'deg">' + pick(g) + '</i>';
      return {html: h, imp: .1};
    },
    darts: function (d, tier, sh, s) {
      var c = s.color || col(s.t0), n = by(tier, 1, 3, 5), h = '', last = 0, i;
      for (i = 0; i < n; i++) { var hit = DMG.flight({spr: 'glowDart', w: 32, fly: .26, arc: 10 + (i % 3) * 8, stick: 0, liq: c}, 'normal', sh + i * .08, (i - (n - 1) / 2) * 7); h += hit.html + P.flash(hit.x, hit.y, 30, c, hit.t, true) + P.bits(hit.x, hit.y, 3, 22, c, hit.t); last = hit.t - sh; }
      return {html: h, imp: last};
    },
    fan: function (d, tier, sh, s) {
      var c = s.color || col(s.t0), h = '<i class="fxd-fan" style="--fx-c:' + c + ';--d:' + f2(sh) + 's"></i>', i;
      if (s.t0 === 'fire') for (i = 0; i < by(tier, 3, 6, 10); i++) h += M.flame(rnd(30, 90), rnd(10, 70).toFixed(0) + '%', 18, sh + .15 + i * .03);
      return {html: wrap(h), imp: .2};
    },
    shockwave: function (d, tier, sh, s) {
      var c = col(s.t0), h = '', i;
      for (i = 0; i < by(tier, 2, 3, 4); i++) h += P.ring(0, 50, by(tier, 150, 220, 300) * (1 + i * .3), c, sh + i * .08, 4);
      return {html: wrap(h + P.flash(8, 50, 80, '#dfe6f2', sh, true)), imp: .1, host: by(tier, 'fx-nudge', 'fx-push', 'fx-push')};
    },
    rune: function (cx, cy, rx, ry, c, t) {
      var pts = [0, 1, 2, 3, 4].map(function (k) { var a = (-90 + 72 * k) * Math.PI / 180; return [cx + rx * Math.cos(a), cy + ry * Math.sin(a)]; });
      var star = 'M' + [0, 2, 4, 1, 3, 0].map(function (k) { return pts[k][0].toFixed(1) + ' ' + pts[k][1].toFixed(1); }).join(' L');
      return P.svg(P.stroke('M' + (cx - rx) + ' ' + cy + ' A' + rx + ' ' + ry + ' 0 1 1 ' + (cx + rx) + ' ' + cy + ' A' + rx + ' ' + ry + ' 0 1 1 ' + (cx - rx) + ' ' + cy, {c: c, w: 1.8, t: t, tot: 1.4}) + P.stroke(star, {c: c, w: 1.4, t: t + .08, tot: 1.4}));
    },
    pillar: function (d, tier, sh, s) {
      var c = s.color || col(s.t0), h = MOTIF.rune(50, 80, 28, 14, c, sh) + column(50, by(tier, 18, 26, 36), c, '#ffd27a', sh + .15, true) + P.bits(50, 50, by(tier, 4, 8, 14), 44, c, sh + .2);
      return {html: h, imp: .3};
    },
    ghosthammer: function (d, tier, sh, s) {
      var c = s.color || '#a5b4ff', hit = DMG.flight({spr: 'ghostHammer', w: 46, fly: .32, arc: 24, spin: 200, center: 1, stick: 0, liq: c}, flightTier(tier), sh);
      return {html: hit.html + P.flash(hit.x, hit.y, by(tier, 50, 80, 120), c, hit.t, true) + P.ring(hit.x, hit.y, by(tier, 60, 100, 150), c, hit.t + .02, 3), imp: hit.t - sh, host: by(tier, 'fx-nudge', 'fx-dent', 'fx-dent')};
    },
    orbs: function (d, tier, sh, s) {
      var c = s.color || GOLD, n = by(tier, 3, 5, 8), h = '', i;
      for (i = 0; i < n; i++) h += '<i class="fxd-orb" style="--fx-c:' + c + ';--d:' + f2(sh) + 's;--o:' + (i * 1.6 / n).toFixed(2) + 's"></i>';
      return {html: h + P.flash(50, 50, by(tier, 60, 100, 150), c, sh + .5, true) + P.bits(50, 50, by(tier, 6, 10, 16), 50, c, sh + .5, 'fxc-glint'), imp: .5};       // удар света — пока духи ещё кружат
    },
    explosion: function (d, tier, sh, s) {
      var c = s.color || col('fire'), h = P.flash(50, 50, by(tier, 100, 150, 220), '#fff4d0', sh, true) + P.flash(50, 50, by(tier, 140, 210, 300), c, sh + .02, true) + P.ring(50, 50, by(tier, 140, 220, 320), c, sh + .04, 4) + P.ring(50, 50, by(tier, 90, 150, 220), '#fff4d0', sh + .1, 2) +
        P.bits(50, 50, by(tier, 10, 18, 28), by(tier, 50, 74, 100), c, sh + .03) + P.bits(50, 50, by(tier, 6, 12, 18), by(tier, 40, 60, 84), '#ffd27a', sh + .05, 'fxc-glint');
      return {html: h, imp: .05, host: by(tier, 'fx-shake', 'fx-swell', 'fx-swell')};
    },
    seams: function (d, tier, sh, s) {
      var c = col('fire'), paths = '', i;
      [22, 50, 78].forEach(function (y, k) { paths += glowLine('M0 ' + y + ' L100 ' + y, c, 1.4, sh + k * .06, 1.6); });
      [18, 38, 62, 82].forEach(function (x, k) { paths += glowLine('M' + x + ' 0 L' + x + ' 100', c, 1.2, sh + .1 + k * .05, 1.6); });
      return {html: P.svg(paths) + M.risers(by(tier, 3, 6, 9), 'rgba(235,235,235,.6)', sh + .4, 12, 1.4, 60), imp: .25};
    },
    hail: function (d, tier, sh, s) {
      var n = by(tier, 6, 12, 20), c = s.color || col('cold'), h = fall(n, 'hail', c, sh, 8, null), i;
      for (i = 0; i < Math.min(n, 6); i++) h += P.bits(rnd(10, 90), rnd(40, 90), 3, 18, '#eaf8ff', sh + .38 + i * .07);
      return {html: h, imp: .4};
    },
    wave: function (d, tier, sh, s) {
      var c = s.color || col(s.t0), h = '<i class="fxd-band" style="--fx-c:' + c + ';--d:' + f2(sh) + 's"></i>';
      if (s.t0 === 'fire') h += DMG.flames(by(tier, 4, 8, 12), sh + .2, 50);
      return {html: wrap(h), imp: .25};
    },
    cloud: function (d, tier, sh, s) {
      var c = s.color || col('poison'), h = '', i;
      for (i = 0; i < by(tier, 3, 5, 7); i++) h += '<i class="fxd-mist" style="left:' + rnd(-5, 75).toFixed(1) + '%;bottom:' + rnd(-10, 40).toFixed(0) + '%;--fx-c:' + c + ';--s:' + Math.round(rnd(80, 130)) + 'px;--d:' + f2(sh + i * .1) + 's"></i>';
      return {html: h + M.risers(by(tier, 4, 8, 12), c, sh + .1, 7, 1.3, 55, true), imp: .3, host: by(tier, 'fx-nudge', 'fx-sway', 'fx-sway')};
    },
    finger: function (d, tier, sh, s) {
      return {html: '<i class="fxd-finger" style="--d:' + f2(sh) + 's"></i><span class="fxc-skull" style="--d:' + f2(sh + .35) + 's;animation-delay:' + f2(sh + .35) + 's">' + H.ICON.skull + '</span>' + P.ring(50, 55, by(tier, 60, 96, 140), col('necrotic'), sh + .3, 3), imp: .35};
    },
    ringdark: function (d, tier, sh, s) {
      return {html: P.ring(50, 50, by(tier, 200, 300, 420), col('necrotic'), sh, 6) + P.ring(50, 50, by(tier, 140, 220, 320), '#12061c', sh + .1, 5), imp: .1};
    },
    meteors: function (d, tier, sh, s) {
      var n = by(tier, 2, 3, 4), c = col('fire'), h = fall(n, 'meteor', c, sh, 18, [50, 40, 62, 52]), i, t;
      for (i = 0; i < n; i++) { t = sh + .38 + i * .24; h += P.flash(rnd(30, 70), rnd(40, 66), 90, '#fff4d0', t, true) + P.ring(rnd(30, 70), 56, 130, c, t, 3) + P.svg(P.cracks(rnd(35, 65), 55, 'heavy', t, '#2a1a10')) + P.dust(50, 80, 'heavy', t) + M.risers(2, '#ffb23a', t, 6, 1, 50); }
      return {html: h, imp: .38};
    },
    prism: function (d, tier, sh, s) {
      var cols = ['#ff4040', '#ff9a30', '#ffe040', '#55e070', '#40d8ff', '#4a6bff', '#b04aff'], paths = '', left = Math.random() < .5, n = by(tier, 7, 7, 7);
      cols.forEach(function (c, i) { var y = 8 + i * 14; paths += P.stroke(left ? 'M-4 50 L104 ' + y : 'M104 50 L-4 ' + y, {c: c, w: by(tier, 3, 4.5, 6), t: sh + i * .04, tot: .7}); });
      return {html: P.svg(paths) + P.flash(left ? 4 : 96, 50, by(tier, 60, 96, 140), '#fff', sh, true), imp: .2};
    },
    silence: function (d, tier, sh, s) {
      return {html: M.wash('#9a9a9a', sh, .6, .9, true) + '<i class="fxd-drain" style="--d:' + f2(sh) + 's;--dur:1.1s;--g:1"></i>' + M.edge('#000', sh, 1.2, 34), imp: .2, host: 'fx-none'};
    },
    storm: function (d, tier, sh, s) {
      var h = MOTIF.callbolt(d, tier, sh, s).html + fall(by(tier, 6, 10, 14), 'hail', col('cold'), sh + .35, 8, null) + '<i class="fxd-drip" style="left:30%;--len:70%;--d:' + f2(sh + .7) + 's"></i><i class="fxd-drip" style="left:68%;--len:60%;--d:' + f2(sh + .8) + 's"></i>';
      return {html: h + M.wash('#202838', sh, .4, 1.2, true), imp: .15, host: 'fx-shake-big'};
    },
    shatter: function (d, tier, sh, s) {
      var c = '#eaf5ff';
      return {html: P.svg(P.cracks(50, 50, 'heavy', sh, c)) + P.bits(50, 50, by(tier, 12, 22, 34), by(tier, 50, 74, 100), c, sh, 'fxc-shard') + P.ring(50, 50, by(tier, 90, 140, 200), col('thunder'), sh + .02, 3) + P.ring(50, 50, by(tier, 60, 100, 150), c, sh + .12, 2) + P.flash(50, 50, 60, c, sh, true), imp: .05, host: by(tier, 'fx-shake', 'fx-shake-big', 'fx-shake-big')};
    },
    quake: function (d, tier, sh, s) {
      var pts = M.zigPts(-4, 62, 104, 56, 10, 3, 5);
      return {html: P.svg(glowLine(M.pathOf(pts), '#2a1a10', 2.6, sh, 1.4)) + fall(by(tier, 4, 8, 12), 'hail rubble', '#8a8480', sh + .1, 9, null) + P.dust(50, 62, tier, sh + .05) + P.dust(20, 66, tier, sh + .08) + P.dust(80, 66, tier, sh + .08), imp: .1, host: by(tier, 'fx-shake', 'fx-shake-big', 'fx-shake-big')};
    },
    wall: function (d, tier, sh, s) {
      var h = DMG.flames(by(tier, 12, 20, 28), sh, 50), i;
      for (i = 0; i < 20; i++) h += M.flame(rnd(2, 98), '-4px', Math.round(rnd(24, 40)), sh + rnd(0, .5));
      return {html: M.edge(s.color || col('fire'), sh, 1.6, 26) + M.wash(s.color || col('fire'), sh, .5, 1.2) + h, imp: .2, host: 'fx-tremble'};
    },
    fear: function (d, tier, sh, s) {
      return {html: '<i class="fxd-face" style="--d:' + f2(sh + .1) + 's">' + FACE + '</i>', imp: .15, host: 'fx-none'};
    },
    wither: function (d, tier, sh, s) {
      return {html: M.wash('#6b6a2a', sh, .35, 1.2) + M.risers(by(tier, 4, 8, 12), 'rgba(150,140,60,.85)', sh + .1, 8, 1.4, 60), imp: .1};
    },
    bladefire: function (d, tier, sh, s) {
      var c = col('fire'), left = Math.random() < .5, path = left ? 'M4 86 Q40 40 96 12' : 'M96 86 Q60 40 4 12';
      return {html: P.svg(glowLine(path, c, by(tier, 3, 4.5, 6), sh, .6)) + P.flash(50, 50, by(tier, 40, 64, 96), c, sh + .12, true) + DMG.flames(by(tier, 2, 4, 7), sh + .1, 50), imp: .12};
    },
    smite: function (d, tier, sh, s) {
      var c = GOLD, h = column(50, by(tier, 16, 24, 34), c, '#fff', sh, false) + P.flash(50, 50, by(tier, 60, 100, 150), '#fff7d0', sh + .1, true) + P.ring(50, 50, by(tier, 90, 140, 200), c, sh + .12, 3) + P.svg(P.cracks(50, 50, tier, sh + .12, c)) + P.bits(50, 50, by(tier, 8, 14, 22), by(tier, 40, 60, 84), c, sh + .1, 'fxc-glint');
      if (s.mark) h += mark(50, 50, sh + .2);
      return {html: h, imp: .15, host: by(tier, 'fx-shake', 'fx-shake-big', 'fx-shake-big')};
    }
  };

  /* ---------- заклинания: motif — мотив, t — типы урона (первый задаёт цвет), color, настройки ---------- */
  var SPELLS = {
    'fire-bolt': {m: 'comet', t: 'fire'}, 'produce-flame': {m: 'comet', t: 'fire', small: 1}, 'acid-splash': {m: 'lob', t: 'acid'}, 'acid-arrow': {m: 'arrowspr', t: 'acid'},
    'poison-spray': {m: 'puff', t: 'poison'}, 'guiding-bolt': {m: 'comet', t: 'radiant', mark: 1, color: '#ffe48a'},
    'eldritch-blast': {m: 'beam', t: 'force', beams: [1, 2, 3], color: '#a35cff'}, 'ray-of-frost': {m: 'beam', t: 'cold', thin: 1}, 'scorching-ray': {m: 'beam', t: 'fire', beams: [1, 2, 3], thin: 1, seq: 1},
    'disintegrate': {m: 'beam', t: 'force', color: '#7dff9a', dust: 1, min: 'normal'},
    'sacred-flame': {m: 'column', t: 'radiant', color: '#ffe48a'}, 'sunbeam': {m: 'column', t: 'radiant', wide: 1, color: '#fff3b0', min: 'normal'}, 'moonbeam': {m: 'column', t: 'radiant', color: '#cfe4ff', core: '#fff'},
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

  function build(spec) {
    spec.t0 = (spec.t || '').split('+')[0];
    return function (d, tier, sh) {
      if (spec.min) tier = P.tierMin(tier, spec.min);
      var r = MOTIF[spec.m](d, tier, sh, spec);
      return {html: r.html + (spec.notype ? '' : typeLayer(spec, tier, sh + (r.imp || 0), d)), host: spec.host || r.host || by(tier, 'fx-nudge', 'fx-shake', 'fx-shake-big'), sound: spec.sound};
    };
  }
  Object.keys(SPELLS).forEach(function (id) {
    var spec = SPELLS[id]; spec.sound = 'dmg-sp-' + id;
    DMG.add('s:' + id, build(spec));
  });
  DMG.spells = Object.keys(SPELLS);
  DMG.spellType = function (id) { return SPELLS[id] ? SPELLS[id].t.split('+') : null; };      // типы урона заклинания (для финала)

  // лучевое оружие из «Руководства Мастера» — тем же лучом, что у заклинаний
  DMG.add('w:laser-pistol', build({m: 'beam', t: 'radiant', color: '#ff5a4a', thin: 1, sound: 'dmg-sp-ray-of-frost'}));
  DMG.add('w:laser-rifle', build({m: 'beam', t: 'radiant', color: '#ff5a4a', sound: 'dmg-sp-ray-of-frost'}));
  DMG.add('w:antimatter-rifle', build({m: 'beam', t: 'necrotic', color: '#8f6bff', dust: 1, min: 'normal', sound: 'dmg-sp-disintegrate'}));

  /* ---------- умения ---------- */
  DMG.add('f:divine-smite', build({m: 'smite', t: 'radiant', sound: 'dmg-sp-divine-smite', min: 'normal'}));
  DMG.add('f:sneak-attack', function (d, tier, sh) {
    var ts = (d.hit && d.hit.t && d.hit.t.length) ? d.hit.t : ['pierce'], base = DMG.recipe({k: 'w', s: '', t: ts}), h = M.wash('#000', sh, .45, .7, true) + (base ? base(d, 'normal', sh + .05).html : '');      // затемнение, оружейный удар и алая метка «точно в цель»
    h += P.svg(P.stroke('M34 22 L66 78', {c: '#ff2a2a', w: 4, t: sh + .1, tot: .9}) + P.stroke('M66 22 L34 78', {c: '#ff2a2a', w: 4, t: sh + .16, tot: .9}) + P.stroke('M20 50 L80 50', {c: '#ffffff', w: 2, t: sh + .08, tot: .5})) +
      P.ring(50, 50, 80, '#ff3030', sh + .18, 3) + P.flash(50, 50, 70, '#ff3030', sh + .18, true) + P.blood(50, 50, 'heavy', sh + .18);
    return {html: h, host: 'fx-shake', sound: 'dmg-sneak'};
  });
  function breath(d, tier, sh) {                // дыхание дракона / существа: волна цвета типа смывает карточку, затем слой типа
    var t0 = (d.hit && d.hit.t && d.hit.t[0]) || 'fire', ts = d.hit && d.hit.t && d.hit.t.length ? d.hit.t : [t0], r = MOTIF.fan(d, tier, sh, {t0: t0, color: col(t0)}), fn = DMG.recipe({k: 'm', s: '', t: ts});
    return {html: r.html + '<i class="fxd-band" style="--fx-c:' + col(t0) + ';--d:' + f2(sh + .1) + 's"></i>' + (fn ? fn(d, tier, sh + .25).html : ''), host: by(tier, 'fx-nudge', 'fx-shake', 'fx-shake-big'), sound: 'dmg-breath-' + t0};
  }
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
    rune: function () {}, pillar: function (a, t) { tn(a, 130, 0, .8, 'sawtooth', .05 * v(t), 90); nz(a, .1, .5, .2 * v(t), 200, 1500, 'lowpass'); },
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
  var IMP = {comet: .3, lob: .34, arrowspr: .3, puff: .15, beam: .12, column: .16, hbolt: .1, callbolt: .1, chain: .1, touch: .24, mock: .1, darts: .3, fan: .2, shockwave: .1, pillar: .3, ghosthammer: .32, orbs: .5,
    explosion: .05, seams: .25, hail: .4, wave: .25, cloud: .3, finger: .35, ringdark: .1, meteors: .38, prism: .2, silence: 0, storm: .15, shatter: .05, quake: .1, wall: .2, fear: .15, wither: .1, bladefire: .12, smite: .15};
  Object.keys(SPELLS).forEach(function (id) {
    var spec = SPELLS[id];
    TUNES['dmg-sp-' + id] = function (a, t) { (LAUNCH[spec.m] || function () {})(a, t); typeTune(a, spec, t, IMP[spec.m] || 0); };
  });
  /* ---------- свои заклинания Мастера (turntables/own_spells.py): фигура из MOTIF, цвет — свой или вида урона ---------- */
  DMG.addSpell = function (id, s) {
    if (!MOTIF[s.m] || s.m === 'rune') return false;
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
