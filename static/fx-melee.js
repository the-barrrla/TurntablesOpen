/* Ролики урона: оружие вблизи, рукопашные атаки и природное оружие.
   Подключается после fx-damage.js. Каждый ролик — функция (d, tier, delay) -> {html, host, sound}, см. FX.DMG.add. */
(function () {
  'use strict';
  var FX = window.FX;
  if (!FX || !FX.DMG) return;
  var H = FX.h, DMG = FX.DMG, tn = FX.tone, noise = FX.noise, nz = FX.nz;
  var T = {light: 0, normal: 1, heavy: 2};
  function by(tier, a, b, c) { return [a, b, c][T[tier]]; }
  var STEEL = 'var(--fx-steel)', BLOOD = 'var(--fx-blood)';

  /* ---------- кирпичики разметки (координаты — проценты карточки) ---------- */
  function wrap(inner) {                            // сторона удара каждый раз случайная
    return '<span class="fxd" style="inset:0;' + (Math.random() < .5 ? 'transform:scaleX(-1)' : '') + '">' + inner + '</span>';
  }
  function svg(inner) { return '<svg class="fxd-svg" viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">' + inner + '</svg>'; }
  // штрих, который «прочерчивается» и гаснет; o: c цвет, w толщина, t задержка, tot длительность
  function stroke(d, o) {
    o = o || {};
    return '<path class="fxd-st" d="' + d + '" pathLength="1" vector-effect="non-scaling-stroke" style="--fx-c:' + (o.c || STEEL) + ';--w:' + (o.w || 3) +
      'px;--d:' + (o.t || 0).toFixed(2) + 's;--tot:' + (o.tot || .7) + 's"/>';
  }
  function flash(x, y, size, color, t, soft) {      // вспышка в точке удара
    return '<i class="fxd-flash' + (soft ? ' soft' : '') + '" style="left:' + x + '%;top:' + y + '%;--s:' + size + 'px;--fx-c:' + color + ';--d:' + t.toFixed(2) + 's"></i>';
  }
  function ring(x, y, size, color, t, thick) {
    return '<i class="fxd-ring" style="left:' + x + '%;top:' + y + '%;--s:' + size + 'px;--fx-c:' + color + ';--d:' + t.toFixed(2) + 's;--b:' + (thick || 2) + 'px"></i>';
  }
  function bits(x, y, n, dist, color, t, cls) {      // осколки, капли, пыль, искры
    return '<span style="left:' + x + '%;top:' + y + '%">' + H.burst('fx-p ' + (cls || 'fxc-shard'), n, dist, '--fx-c:' + color + ';--d:' + t.toFixed(2) + 's;') + '</span>';
  }
  function blood(x, y, tier, t) { return bits(x, y, by(tier, 3, 6, 10), by(tier, 28, 40, 56), BLOOD, t); }
  function dust(x, y, tier, t) { return bits(x, y, by(tier, 3, 6, 10), by(tier, 24, 36, 52), 'rgba(220,205,185,.85)', t); }
  function cracks(x, y, tier, t, color) {            // ветвистые трещины от точки удара
    var all = ['M' + x + ' ' + y + ' L' + (x - 22) + ' ' + (y - 14) + ' L' + (x - 30) + ' ' + (y - 32), 'M' + x + ' ' + y + ' L' + (x + 24) + ' ' + (y + 12) + ' L' + (x + 34) + ' ' + (y + 34),
      'M' + x + ' ' + y + ' L' + (x - 4) + ' ' + (y + 26) + ' L' + (x - 12) + ' ' + (y + 42), 'M' + x + ' ' + y + ' L' + (x + 18) + ' ' + (y - 22) + ' L' + (x + 26) + ' ' + (y - 40)];
    return all.slice(0, by(tier, 1, 3, 4)).map(function (d, i) { return stroke(d, {c: color || STEEL, w: 1.6, t: t + i * .04, tot: 1.1}); }).join('');
  }
  function tierMin(tier, min) { return T[tier] < T[min] ? min : tier; }
  function host(tier, a, b, c) { return by(tier, a, b, c); }

  /* ---------- рубящее ---------- */
  function blade(o) {
    return function (d, tier, sh) {
      var c = o.curve == null ? .3 : o.curve, w = (o.wide ? 2 : 0) + by(tier, 2.5, 4, 6);
      var main = o.short ? 'M18 74 Q' + (46 - 18 * c) + ' ' + (58 + 10 * c) + ' 82 24' : 'M4 86 Q' + (50 - 18 * c) + ' ' + (50 + 18 * c) + ' 96 12';
      var h = svg(stroke(main, {w: w, t: sh}) + (tier !== 'light' ? stroke(main, {w: 1.5, t: sh + .08, c: BLOOD, tot: .9}) : '') +
        (tier === 'heavy' || o.double ? stroke('M12 12 Q' + (50 + 14 * c) + ' ' + (52 + 10 * c) + ' 90 88', {w: w - 1, t: sh + .12}) : ''));
      h += flash(50, 50, by(tier, 30, 48, 70), STEEL, sh + .12) + blood(50, 50, tier, sh + .12);
      if (tier === 'heavy') h += ring(50, 50, 80, STEEL, sh + .14, 2);
      return {html: wrap(h), host: host(tier, 'fx-nudge', 'fx-shake', 'fx-shake-big'), sound: 'dmg-blade'};
    };
  }
  function chop(o) {
    return function (d, tier, sh) {
      var big = o.big ? 2 : o.small ? -1 : 0, w = by(tier, 4, 6, 8) + big;
      var line = o.diag ? 'M88 2 Q60 40 14 96' : 'M64 2 Q52 40 42 98';
      var h = svg(stroke(line, {w: w, t: sh, tot: .55}) + (tier === 'heavy' ? stroke('M70 4 Q58 42 48 98', {w: w - 2, t: sh + .18, tot: .55}) : '') +
        (tier !== 'light' ? cracks(50, 52, tier, sh + .14) : ''));
      h += flash(50, 52, by(tier, 36, 60, 90) + big * 6, STEEL, sh + .12) + bits(50, 52, by(tier, 3, 7, 12), by(tier, 28, 44, 64), 'rgba(235,220,195,.9)', sh + .12) + blood(50, 52, tier, sh + .12);
      return {html: wrap(h), host: host(tier, 'fx-shake', 'fx-shake-big', 'fx-shake-big'), sound: 'dmg-chop'};
    };
  }
  function whip() {
    return function (d, tier, sh) {
      var a = 'M2 30 C30 -14 40 84 68 40 S98 64 100 56', h = svg(stroke(a, {w: by(tier, 1.6, 2.4, 3.2), t: sh, tot: .45, c: 'var(--fx-steel)'}) +
        stroke(a, {w: by(tier, 2, 3, 4), t: sh + .12, tot: 1.4, c: BLOOD}) + (tier === 'heavy' ? stroke('M0 70 C28 100 44 6 74 58 S98 30 100 36', {w: 3, t: sh + .22, tot: 1.4, c: BLOOD}) : ''));
      h += flash(68, 40, by(tier, 22, 34, 50), STEEL, sh + .14) + blood(68, 40, tier, sh + .14);
      return {html: wrap(h), host: host(tier, 'fx-nudge', 'fx-shake', 'fx-shake-big'), sound: 'dmg-whip'};
    };
  }

  /* ---------- колющее ---------- */
  function stab(o) {
    return function (d, tier, sh) {
      var n = tier === 'light' ? 1 : (o.n || 1) + (tier === 'heavy' ? 1 : 0), ys = [50, 41, 59, 46, 54].slice(0, n), h = '', paths = '';
      ys.forEach(function (y, i) { paths += stroke('M0 ' + y + ' L' + (i ? 44 : 50) + ' ' + y, {w: o.thin ? 2 : by(tier, 2.6, 3.6, 5), t: sh + i * .1, tot: .45}); h += flash(i ? 46 : 52, y, by(tier, 16, 24, 34), STEEL, sh + .1 + i * .1) + bits(i ? 46 : 52, y, 2 + T[tier], 26, BLOOD, sh + .1 + i * .1); });
      h = svg(paths) + h + ring(52, 50, by(tier, 30, 44, 64), STEEL, sh + .12, 1.5);
      if (o.venom) h += bits(52, 50, by(tier, 3, 5, 8), by(tier, 24, 34, 46), 'var(--fx-poison)', sh + .14);
      return {html: wrap(h), host: host(tier, 'fx-nudge', 'fx-shake', 'fx-knock'), sound: o.venom ? 'dmg-sting' : 'dmg-stab'};
    };
  }
  function lance(o) {
    return function (d, tier, sh) {
      tier = o.charge ? tierMin(tier, 'normal') : tier;
      var tip = o.long ? 74 : 62, paths = '', h = '';
      if (o.prongs) [42, 50, 58].forEach(function (y, i) { paths += stroke('M0 ' + y + ' L' + (tip - (i === 1 ? 0 : 6)) + ' ' + y, {w: by(tier, 2.4, 3.2, 4.4), t: sh, tot: .6}); });
      else paths += stroke('M0 50 L' + tip + ' 50', {w: by(tier, 3, 4.5, 6), t: sh, tot: .7}) + stroke('M' + (tip - 12) + ' 44 L' + tip + ' 50 L' + (tip - 12) + ' 56', {w: 2.4, t: sh + .1, tot: .7});
      if (o.charge) [32, 41, 59, 68].forEach(function (y, i) { paths += stroke('M0 ' + y + ' L' + (30 + i * 4) + ' ' + y, {w: 1.2, t: sh - .02 + i * .02, tot: .4, c: 'rgba(255,255,255,.7)'}); });
      h += flash(tip, 50, by(tier, 24, 40, 60), STEEL, sh + .14) + blood(tip, 50, tier, sh + .14) + ring(tip, 50, by(tier, 36, 56, 84), STEEL, sh + .16, 2);
      if (o.charge) h += dust(30, 90, tier, sh + .1);
      return {html: wrap(svg(paths) + h), host: host(tier, 'fx-nudge', 'fx-push', 'fx-push'), sound: 'dmg-lance'};
    };
  }
  function pick() {
    return function (d, tier, sh) {
      var h = svg(stroke('M58 0 L50 46', {w: by(tier, 3.5, 5, 7), t: sh, tot: .5}) + cracks(50, 50, tier === 'light' ? 'normal' : tier, sh + .12, STEEL));
      h += flash(50, 50, by(tier, 24, 40, 60), STEEL, sh + .1) + bits(50, 50, by(tier, 4, 8, 14), by(tier, 28, 44, 64), 'rgba(200,200,205,.9)', sh + .1) + blood(50, 50, tier, sh + .12);
      return {html: wrap(h), host: host(tier, 'fx-nudge', 'fx-shake', 'fx-shake-big'), sound: 'dmg-pick'};
    };
  }
  function flail(o) {
    return function (d, tier, sh) {
      var pts = [[50, 50], [30, 62], [70, 36], [42, 28]].slice(0, by(tier, 1, 2, 4)), h = svg(stroke('M6 14 Q46 -16 ' + pts[0][0] + ' ' + pts[0][1], {w: by(tier, 3, 4, 5), t: sh, tot: .6}));
      pts.forEach(function (p, i) { h += flash(p[0], p[1], by(tier, 26, 38, 52), STEEL, sh + .16 + i * .16) + ring(p[0], p[1], 40, STEEL, sh + .18 + i * .16, 2) + blood(p[0], p[1], 'light', sh + .16 + i * .16); });
      return {html: wrap(h), host: host(tier, 'fx-nudge', 'fx-shake', 'fx-shake-big'), sound: 'dmg-flail'};
    };
  }

  /* ---------- дробящее и рукопашное ---------- */
  function bash(o) {
    return function (d, tier, sh) {
      var big = o.big ? 1 : 0, size = by(tier, 40, 70, 110) + big * 20, h = flash(50, 50, size, 'rgba(240,235,225,.9)', sh + .02, true) + ring(50, 50, size * 1.4, STEEL, sh + .04, 3) +
        dust(50, 52, tier, sh + .04) + (o.staff ? ring(50, 50, 40, STEEL, sh + .26, 2) : '');
      if (tier === 'heavy') h += ring(50, 50, size * 2, STEEL, sh + .14, 2) + blood(50, 50, 'light', sh + .06);
      return {html: wrap(h), host: host(tier, 'fx-nudge', 'fx-dent', 'fx-dent'), sound: 'dmg-bash'};
    };
  }
  function maul(o) {
    return function (d, tier, sh) {
      var s = by(tier, 56, 96, 150) * (o.small ? .85 : 1), h = flash(50, 52, s, 'rgba(240,235,225,.95)', sh + .02, true) + ring(50, 52, s * 1.6, STEEL, sh + .04, 4) + ring(50, 52, s * 2.4, STEEL, sh + .16, 2) +
        dust(50, 90, tier, sh + .04) + bits(50, 52, by(tier, 4, 9, 14), by(tier, 34, 54, 76), 'rgba(200,200,205,.9)', sh + .05);
      if (tier !== 'light') h += svg(cracks(50, 52, tier, sh + .06));
      return {html: wrap(h), host: host(tier, 'fx-dent', 'fx-shake-big', 'fx-shake-big'), sound: 'dmg-maul'};
    };
  }
  function punch(o) {
    return function (d, tier, sh) {
      var h = flash(50, 50, by(tier, 34, 56, 82), 'rgba(255,240,210,.95)', sh + .02, true) + ring(50, 50, by(tier, 44, 70, 100), STEEL, sh + .04, 3) +
        bits(50, 50, by(tier, 3, 6, 10), by(tier, 30, 46, 64), 'var(--accent2)', sh + .04, 'fxc-glint');
      return {html: wrap(h), host: host(tier, 'fx-nudge', 'fx-dent', 'fx-dent'), sound: 'dmg-punch'};
    };
  }
  function kick() {
    return function (d, tier, sh) {
      var h = svg(stroke('M6 98 Q34 60 94 22', {w: by(tier, 8, 12, 16), t: sh, tot: .5, c: 'rgba(255,240,210,.55)'})) +
        flash(66, 40, by(tier, 34, 56, 82), 'rgba(255,240,210,.95)', sh + .12, true) + ring(66, 40, by(tier, 44, 70, 100), STEEL, sh + .14, 3) + dust(66, 40, tier, sh + .14);
      return {html: wrap(h), host: host(tier, 'fx-nudge', 'fx-hop', 'fx-hop'), sound: 'dmg-kick'};
    };
  }
  function headbutt() {
    return function (d, tier, sh) {
      var h = flash(50, 50, by(tier, 46, 76, 110), 'rgba(255,240,210,.95)', sh + .02, true) + ring(50, 50, by(tier, 60, 96, 140), STEEL, sh + .04, 4) + dust(50, 60, tier, sh + .04) + bits(50, 50, by(tier, 3, 6, 10), by(tier, 30, 46, 64), 'var(--accent2)', sh + .04, 'fxc-glint');
      return {html: wrap(h), host: host(tier, 'fx-dent', 'fx-shake-big', 'fx-shake-big'), sound: 'dmg-headbutt'};
    };
  }
  function flurry() {
    return function (d, tier, sh) {
      var pts = [[40, 46], [62, 38], [34, 66], [66, 62], [50, 50]].slice(0, by(tier, 1, 3, 5)), h = '';
      pts.forEach(function (p, i) { h += flash(p[0], p[1], 36, 'rgba(255,240,210,.95)', sh + i * .07, true) + ring(p[0], p[1], 48, STEEL, sh + .02 + i * .07, 2) + bits(p[0], p[1], 3, 22, 'var(--accent2)', sh + i * .07, 'fxc-glint'); });
      return {html: wrap(h), host: host(tier, 'fx-nudge', 'fx-tremble', 'fx-tremble'), sound: 'dmg-flurry'};
    };
  }
  function shieldBash() {
    return function (d, tier, sh) {
      var h = '<i class="fxd-bar" style="--s:' + by(tier, 46, 64, 84) + '%;--d:' + sh.toFixed(2) + 's"></i>' + flash(50, 50, by(tier, 40, 64, 90), 'rgba(235,240,250,.95)', sh + .06, true) + ring(50, 50, by(tier, 50, 80, 110), STEEL, sh + .08, 3);
      return {html: wrap(h), host: host(tier, 'fx-nudge', 'fx-push', 'fx-push'), sound: 'dmg-shield'};
    };
  }
  function improvised() {
    return function (d, tier, sh) {
      var h = flash(50, 50, by(tier, 34, 56, 80), 'rgba(255,240,210,.9)', sh + .02, true) + bits(50, 50, by(tier, 5, 10, 16), by(tier, 34, 52, 74), 'rgba(235,240,245,.95)', sh + .02) + bits(50, 50, by(tier, 3, 6, 10), by(tier, 28, 44, 62), 'rgba(160,110,70,.95)', sh + .04);
      return {html: wrap(h), host: host(tier, 'fx-nudge', 'fx-shake', 'fx-shake-big'), sound: 'dmg-improvised'};
    };
  }
  function squeeze() {
    return function (d, tier, sh) {
      return {html: '<span class="fxd-squeeze t' + T[tier] + '" style="inset:0;--d:' + sh.toFixed(2) + 's"></span>' + bits(50, 50, by(tier, 0, 3, 6), 30, BLOOD, sh + .5), host: host(tier, '', 'fx-sway', 'fx-sway'), sound: 'dmg-squeeze'};
    };
  }
  function slamGround() {
    return function (d, tier, sh) {
      var h = ring(50, 96, by(tier, 80, 130, 190), STEEL, sh + .26, 3) + dust(50, 94, tier, sh + .26) + (tier !== 'light' ? flash(50, 80, by(tier, 40, 60, 90), 'rgba(240,235,225,.9)', sh + .26, true) : '');
      return {html: wrap(h), host: host(tier, 'fx-nudge', 'fx-drop', 'fx-drop'), sound: 'dmg-slamground'};
    };
  }

  /* ---------- природное оружие ---------- */
  function jaws(tier) {
    var n = by(tier, 5, 7, 9), h = by(tier, 12, 18, 26), pts = '0,0 100,0 100,' + (h * .45).toFixed(1);
    for (var k = 0; k < n; k++) pts += ' ' + (100 - (k + .5) * 100 / n).toFixed(1) + ',' + h + ' ' + (100 - (k + 1) * 100 / n).toFixed(1) + ',' + (h * .45).toFixed(1);
    return '<svg viewBox="0 0 100 ' + h + '" preserveAspectRatio="none" aria-hidden="true"><polygon points="' + pts + '"/></svg>';
  }
  function bite() {
    return function (d, tier, sh) {
      var j = jaws(tier), h = '<span class="fxd-jaw top" style="--d:' + sh.toFixed(2) + 's;--h:' + by(tier, 16, 22, 28) + '%">' + j + '</span><span class="fxd-jaw bottom" style="--d:' + sh.toFixed(2) + 's;--h:' + by(tier, 16, 22, 28) + '%">' + j + '</span>' +
        flash(40, 50, 26, BLOOD, sh + .2) + flash(60, 50, 26, BLOOD, sh + .22) + blood(50, 50, tier, sh + .2);
      return {html: '<span class="fxd" style="inset:0">' + h + '</span>', host: host(tier, 'fx-nudge', 'fx-shake', 'fx-shake-big'), sound: 'dmg-bite'};
    };
  }
  function tentacle() {
    return function (d, tier, sh) {
      var a = 'M0 76 C26 90 36 10 62 34 S96 30 100 44', h = svg(stroke(a, {w: by(tier, 5, 8, 11), t: sh, tot: .7, c: '#8a5a96'}) + stroke(a, {w: by(tier, 2, 3, 4), t: sh + .04, tot: .7, c: 'rgba(255,255,255,.55)'})) +
        flash(62, 34, by(tier, 36, 56, 80), 'rgba(200,170,215,.9)', sh + .18, true) + ring(62, 34, by(tier, 44, 70, 100), '#8a5a96', sh + .2, 3);
      return {html: wrap(h), host: host(tier, 'fx-nudge', 'fx-shake', 'fx-shake-big'), sound: 'dmg-tentacle'};
    };
  }

  /* ---------- привязка к оружию и названиям ---------- */
  var BUILD = {blade: blade, chop: chop, whip: whip, stab: stab, lance: lance, pick: pick, flail: flail, bash: bash, maul: maul, punch: punch};
  var WEAPONS = {
    longsword: ['blade', {curve: .3}], scimitar: ['blade', {curve: .9}], 'double-bladed-scimitar': ['blade', {curve: .9, double: 1}], 'flensing-claws': ['blade', {curve: 1.3, short: 1, double: 1}], greatsword: ['blade', {curve: .2, wide: 1, double: 1}], glaive: ['blade', {curve: .5}], sickle: ['blade', {curve: 1.3, short: 1}],
    handaxe: ['chop', {small: 1}], battleaxe: ['chop', {}], greataxe: ['chop', {big: 1}], halberd: ['chop', {diag: 1}], whip: ['whip', {}],
    dagger: ['stab', {n: 2}], shortsword: ['stab', {n: 1}], rapier: ['stab', {n: 3, thin: 1}],
    spear: ['lance', {}], pike: ['lance', {long: 1}], trident: ['lance', {prongs: 1}], lance: ['lance', {charge: 1}],
    'war-pick': ['pick', {}], morningstar: ['flail', {}], flail: ['flail', {}],
    club: ['bash', {}], greatclub: ['bash', {big: 1}], mace: ['bash', {}], quarterstaff: ['bash', {staff: 1}], 'light-hammer': ['bash', {}],
    maul: ['maul', {}], warhammer: ['maul', {small: 1}], unarmed: ['punch', {}]
  };
  Object.keys(WEAPONS).forEach(function (id) { DMG.add('w:' + id, BUILD[WEAPONS[id][0]](WEAPONS[id][1])); });
  // без выбранного оружия — по виду урона
  DMG.add('w:slash', blade({})); DMG.add('w:pierce', stab({})); DMG.add('w:bludg', bash({}));
  DMG.add('type:slash', blade({})); DMG.add('type:pierce', stab({})); DMG.add('type:bludg', bash({}));
  // рукопашные приёмы (подтипы подбираются по тексту действия: fx_hits.py)
  DMG.add('w:punch', punch({})); DMG.add('w:kick', kick()); DMG.add('w:headbutt', headbutt()); DMG.add('w:flurry', flurry());
  DMG.add('w:shield', shieldBash()); DMG.add('w:improvised', improvised()); DMG.add('w:grapple', squeeze()); DMG.add('w:slamground', slamGround());
  // природное оружие существ («Когти» остаются прежними когтями)
  DMG.add('n:bite', bite()); DMG.add('n:slam', maul({})); DMG.add('n:sting', stab({n: 1, venom: 1})); DMG.add('n:tentacle', tentacle());
  DMG.add('n:squeeze', squeeze()); DMG.add('n:punch', punch({})); DMG.add('n:kick', kick());

  // кирпичики разметки — для других файлов с роликами (fx-ranged.js и далее)
  DMG.p = {T: T, by: by, wrap: wrap, svg: svg, stroke: stroke, flash: flash, ring: ring, bits: bits, blood: blood, dust: dust, cracks: cracks, tierMin: tierMin};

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
})();
