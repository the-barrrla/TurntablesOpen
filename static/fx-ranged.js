/* Ролики урона: всё, что летит — стрелы, болты, дротики, камни, метательное оружие и склянки.
   У каждого снаряда свой рисунок, траектория, скорость, вращение, поведение после попадания и звук.
   Подключается после fx-melee.js (берёт его кирпичики из FX.DMG.p). */
(function () {
  'use strict';
  var FX = window.FX;
  if (!FX || !FX.DMG || !FX.DMG.p) return;
  var H = FX.h, DMG = FX.DMG, P = DMG.p, T = P.T, by = P.by, rnd = H.rnd, tn = FX.tone, noise = FX.noise, nz = FX.nz;
  var STEEL = 'var(--fx-steel)';

  /* ---------- рисунки снарядов: направлены вправо, остриё — правый край ---------- */
  var S = {
    arrow: ['0 0 44 10', '<path d="M6 5H38" stroke="#c9a66b" stroke-width="1.3"/><polygon points="44,5 36,2 36,8" fill="#dfe6ee"/><polygon points="0,0.5 8,4.4 8,5.6 0,9.5 3.5,5" fill="#d9483b"/><polygon points="4,1.5 12,4.6 12,5.4 4,8.5 7,5" fill="#f2e6c9"/>'],
    arrowL: ['0 0 60 10', '<path d="M8 5H52" stroke="#8a6a3d" stroke-width="1.5"/><polygon points="60,5 50,1.8 50,8.2" fill="#cfd6df"/><polygon points="0,0.5 10,4.3 10,5.7 0,9.5 4.5,5" fill="#2b2b2b"/><polygon points="5,1.5 15,4.5 15,5.5 5,8.5 9,5" fill="#4a4a4a"/>'],
    bolt: ['0 0 28 10', '<rect x="2" y="3.6" width="20" height="2.8" rx="1" fill="#7a5a36"/><polygon points="28,5 21,1.6 21,8.4" fill="#cfd6df"/><polygon points="0,2 4,3.6 4,6.4 0,8 1.5,5" fill="#8b8f96"/>'],
    boltH: ['0 0 20 6', '<rect x="1" y="2.2" width="14" height="1.6" rx=".8" fill="#6f5232"/><polygon points="20,3 14,1 14,5" fill="#cfd6df"/><polygon points="0,.8 3,2.2 3,3.8 0,5.2 1,3" fill="#8b8f96"/>'],
    boltV: ['0 0 36 14', '<rect x="2" y="4.8" width="26" height="4.4" rx="1.4" fill="#6a4c2c"/><polygon points="36,7 27,2 27,12" fill="#e0e6ee"/><polygon points="0,2.4 5,4.8 5,9.2 0,11.6 2,7" fill="#8b8f96"/>'],
    dart: ['0 0 28 10', '<path d="M6 5H22" stroke="#b88c4a" stroke-width="1.4"/><polygon points="28,5 21,3.2 21,6.8" fill="#dfe6ee"/><polygon points="0,.6 8,5 0,9.4" fill="#e0453a"/><polygon points="3,2 10,5 3,8" fill="#f2c94c"/>'],
    needle: ['0 0 24 4', '<path d="M3 2H21" stroke="#cfd6df" stroke-width=".9"/><polygon points="24,2 20.5,.9 20.5,3.1" fill="#cfd6df"/><polygon points="0,.2 4.4,2 0,3.8" fill="#7bc96f"/>'],
    stone: ['0 0 10 10', '<circle cx="5" cy="5" r="4.3" fill="#8f9399"/><circle cx="3.8" cy="3.8" r="1.5" fill="#c8ccd2" opacity=".8"/>'],
    javelin: ['0 0 74 8', '<path d="M0 4H58" stroke="#c9a66b" stroke-width="1.7"/><polygon points="74,4 60,1 55,4 60,7" fill="#dfe6ee"/>'],
    spear: ['0 0 66 8', '<path d="M0 4H52" stroke="#b08850" stroke-width="2"/><polygon points="66,4 52,.8 47,4 52,7.2" fill="#e3e9f0"/><polygon points="49,2.2 53,4 49,5.8" fill="#9aa3ad"/>'],
    trident: ['0 0 58 14', '<path d="M2 7H46" stroke="#b08850" stroke-width="1.8"/><path d="M46 7L51 2.2M46 7L51 11.8M46 7H54" stroke="#dfe6ee" stroke-width="1.7" fill="none"/><polygon points="58,7 53,5.2 53,8.8" fill="#dfe6ee"/><polygon points="56,.6 51,3 55.4,4.4" fill="#dfe6ee"/><polygon points="56,13.4 51,11 55.4,9.6" fill="#dfe6ee"/>'],
    dagger: ['0 0 30 10', '<polygon points="30,5 12,2.4 12,7.6" fill="#e6ecf3"/><rect x="10" y="1" width="2.4" height="8" fill="#b9923f"/><rect x="2.5" y="3.9" width="7.5" height="2.2" fill="#5a3b24"/><circle cx="1.8" cy="5" r="1.6" fill="#b9923f"/>'],
    axe: ['0 0 30 18', '<rect x="1" y="8" width="21" height="2.2" rx="1" fill="#7a5a36"/><polygon points="19,2 29,0 29,18 19,16 23.5,9" fill="#cfd6df"/>'],
    hammer: ['0 0 28 16', '<rect x="1" y="7" width="20" height="2.2" rx="1" fill="#7a5a36"/><rect x="19" y="1" width="9" height="14" rx="1.6" fill="#9aa3ad"/><rect x="19" y="1" width="2" height="14" fill="#c8ccd2"/>'],
    flask: ['0 0 12 16', '<path d="M4 1h4v3l3 5v5.5a1 1 0 0 1-1 1H2a1 1 0 0 1-1-1V9l3-5z" fill="var(--liq)" stroke="#e8eef5" stroke-width=".8"/><rect x="3.6" y="0" width="4.8" height="2" fill="#b08850"/>'],
    bullet: ['0 0 46 6', '<polygon points="0,3 36,1.4 36,4.6" fill="#ffd98a" opacity=".55"/><rect x="34" y="1" width="10" height="4" rx="2" fill="#ffe9b8"/>'],
    torch: ['0 0 32 10', '<rect x="0" y="4" width="20" height="2.4" rx="1" fill="#7a5a36"/><ellipse cx="26" cy="5" rx="6" ry="4" fill="#ffb23a"/><ellipse cx="27" cy="5" rx="3.4" ry="2.2" fill="#fff3b0"/>']
  };
  // fly — время полёта (с), arc — высота дуги (% высоты карточки), spin — оборотов в градусах, hold — сколько снаряд остаётся в цели,
  // wob — дрожание, stick — остаётся в цели, origin — вокруг чего вращается (хвост у стрелы — остриё, у кувыркающихся — центр)
  var C = {
    shortbow: {spr: 'arrow', w: 46, fly: .30, arc: 26, stick: 1, wob: .55, sound: 'dmg-arrow'},
    longbow: {spr: 'arrowL', w: 62, fly: .24, arc: 12, stick: 1, wob: .8, second: 1, sound: 'dmg-arrow-long'},
    'crossbow-light': {spr: 'bolt', w: 30, fly: .14, arc: 0, stick: 1, wob: 0, dust: 1, sound: 'dmg-bolt'},
    'crossbow-hand': {spr: 'boltH', w: 20, fly: .12, arc: 0, stick: 1, wob: 0, small: 1, sound: 'dmg-bolt-hand'},
    'crossbow-heavy': {spr: 'boltV', w: 38, fly: .10, arc: 0, stick: 1, wob: 0, dust: 1, ring: 1, knock: 1, sound: 'dmg-bolt-heavy'},
    // огнестрел: пуля со светящимся следом; more — сколько ещё пуль догоняет (очередь, дробь)
    pistol: {spr: 'bullet', w: 40, fly: .08, arc: 0, stick: 0, dust: 1, small: 1, sound: 'dmg-gun'},
    musket: {spr: 'bullet', w: 50, fly: .08, arc: 0, stick: 0, dust: 1, ring: 1, knock: 1, sound: 'dmg-gun-big'},
    'pistol-automatic': {spr: 'bullet', w: 40, fly: .08, arc: 0, stick: 0, small: 1, more: 1, gap: .09, sound: 'dmg-gun'},
    revolver: {spr: 'bullet', w: 44, fly: .08, arc: 0, stick: 0, dust: 1, sound: 'dmg-gun'},
    'rifle-hunting': {spr: 'bullet', w: 56, fly: .07, arc: 0, stick: 0, dust: 1, ring: 1, knock: 1, sound: 'dmg-gun-big'},
    'rifle-automatic': {spr: 'bullet', w: 46, fly: .07, arc: 0, stick: 0, more: 2, gap: .09, sound: 'dmg-gun-burst'},
    shotgun: {spr: 'bullet', w: 28, fly: .08, arc: 0, stick: 0, more: 3, gap: .015, knock: 1, sound: 'dmg-gun-big'},
    dart: {spr: 'dart', w: 30, fly: .26, arc: 22, stick: 1, wob: .4, sound: 'dmg-dart'},
    blowgun: {spr: 'needle', w: 24, fly: .12, arc: 0, stick: 1, wob: 0, small: 1, venom: 1, sound: 'dmg-needle'},
    sling: {spr: 'stone', w: 10, fly: .20, arc: 28, stick: 0, crack: 1, sound: 'dmg-sling'},
    javelin: {spr: 'javelin', w: 76, fly: .34, arc: 38, stick: 1, wob: .7, sound: 'dmg-javelin'},
    'spear-thrown': {spr: 'spear', w: 68, fly: .30, arc: 34, stick: 1, wob: .6, sound: 'dmg-javelin'},
    'trident-thrown': {spr: 'trident', w: 60, fly: .30, arc: 30, stick: 1, wob: .6, splash: 1, sound: 'dmg-trident'},
    'dagger-thrown': {spr: 'dagger', w: 34, fly: .26, arc: 20, spin: 720, center: 1, stick: 1, wob: .35, sound: 'dmg-dagger'},
    'handaxe-thrown': {spr: 'axe', w: 32, fly: .28, arc: 24, spin: 540, center: 1, stick: 1, wob: .3, chop: 1, sound: 'dmg-axe-thrown'},
    'light-hammer-thrown': {spr: 'hammer', w: 30, fly: .28, arc: 24, spin: 540, center: 1, stick: 0, dent: 1, sound: 'dmg-hammer-thrown'},
    'alchemists-fire': {spr: 'flask', w: 16, fly: .34, arc: 44, spin: 540, center: 1, stick: 0, flask: 'fire', liq: '#ff8a2a', sound: 'dmg-flask-fire'},
    oil: {spr: 'flask', w: 16, fly: .34, arc: 44, spin: 540, center: 1, stick: 0, flask: 'oil', liq: '#d9a43a', sound: 'dmg-flask-oil'},
    'holy-water': {spr: 'flask', w: 16, fly: .34, arc: 44, spin: 540, center: 1, stick: 0, flask: 'holy', liq: '#bfe3ff', sound: 'dmg-flask-holy'},
    torch: {spr: 'torch', w: 38, fly: .30, arc: 24, spin: 540, center: 1, stick: 0, torch: 1, sound: 'dmg-torch'}
  };
  function deg(r) { return (r * 180 / Math.PI).toFixed(1); }

  // один выстрел: летящий спрайт + возвращает момент попадания и точку
  function flight(c, tier, sh, dy) {
    var left = Math.random() < .5, graze = tier === 'light' && !c.flask, hit = {};
    var iy = graze ? (Math.random() < .5 ? 14 : 86) : 50 + rnd(-9, 9) + (dy || 0), ix = 50 + rnd(-12, 12);
    var x0 = left ? -16 : 116, x1 = graze ? (left ? 124 : -24) : ix;
    var y0 = c.arc ? iy - 14 - rnd(0, 10) : iy + rnd(-8, 8), y1 = graze ? iy + (iy < 50 ? -6 : 6) : iy;
    var yp = c.arc ? Math.min(y0, y1) - c.arc : (y0 + y1) / 2;
    var f = c.fly * (graze ? 1.25 : 1), dx = (x1 - x0) * 3, a0, a1;
    if (c.spin) { a0 = rnd(0, 360); a1 = a0 + c.spin * (left ? 1 : -1); }
    else if (c.arc) { a0 = Math.atan2(2 * (yp - y0), dx); a1 = Math.atan2(2 * (y1 - yp), dx); a0 = deg(a0); a1 = deg(a1); }
    else { a0 = a1 = deg(Math.atan2(y1 - y0, dx)); }
    var p = graze ? (ix - x0) / (x1 - x0) : 1, life = c.stick && !graze ? f + (c.wob || .3) + .55 : f * (graze ? 1.04 : 1);
    var spr = S[c.spr], ar = c.ar || (function () { var v = spr[0].split(' '); return v[3] / v[2]; })();
    hit.html = '<span class="fxp' + (c.stick && !graze ? ' stick' : ' gone') + (c.center ? ' mid' : '') + '" style="--x0:' + x0 + '%;--x1:' + x1.toFixed(1) + '%;--y0:' + y0.toFixed(1) + '%;--yp:' + yp.toFixed(1) +
      '%;--y1:' + y1.toFixed(1) + '%;--a0:' + a0 + 'deg;--a1:' + a1 + 'deg;--f:' + f.toFixed(2) + 's;--d:' + sh.toFixed(2) + 's;--life:' + life.toFixed(2) + 's;--w:' + c.w + 'px;--ar:' + ar.toFixed(3) +
      ';--wob:' + (c.wob || .01) + 's;' + (c.liq ? '--liq:' + c.liq : '') + '"><span class="fxp-s"><svg viewBox="' + spr[0] + '" preserveAspectRatio="none" aria-hidden="true">' + spr[1] + '</svg></span></span>';
    hit.t = sh + f * p; hit.x = ix; hit.y = iy; hit.graze = graze;
    return hit;
  }
  function flames(n, t, x) {
    var h = '';
    for (var i = 0; i < n; i++) h += '<i class="fxd-flame" style="left:' + (x + rnd(-22, 22)).toFixed(1) + '%;--s:' + Math.round(rnd(12, 22)) + 'px;--d:' + (t + rnd(0, .35)).toFixed(2) + 's"></i>';
    return h;
  }

  // последствия попадания
  function impact(c, tier, hit) {
    var h = '', x = hit.x, y = hit.y, t = hit.t, tt = hit.graze ? 'light' : tier;
    if (c.flask || c.torch) {
      var shards = P.bits(x, y, by(tt, 3, 6, 9), by(tt, 26, 40, 56), 'rgba(235,245,255,.95)', t);
      if (c.flask === 'fire') h += P.flash(x, y, by(tt, 60, 100, 150), 'var(--fx-fire)', t, true) + flames(by(tt, 3, 6, 10), t, x) + P.bits(x, y, by(tt, 4, 8, 12), by(tt, 30, 46, 66), 'var(--fx-fire)', t) + shards;
      else if (c.flask === 'oil') h += P.flash(x, y, by(tt, 46, 76, 110), 'rgba(217,164,58,.9)', t, true) + P.bits(x, y, by(tt, 5, 9, 14), by(tt, 26, 40, 56), 'rgba(217,164,58,.95)', t) + P.ring(x, y, by(tt, 40, 70, 100), 'rgba(217,164,58,.9)', t + .04, 3) + shards;
      else if (c.flask === 'holy') h += P.flash(x, y, by(tt, 60, 100, 150), 'var(--fx-radiant)', t, true) + P.bits(x, y, by(tt, 5, 9, 14), by(tt, 32, 50, 70), 'var(--fx-radiant)', t, 'fxc-glint') + P.ring(x, y, by(tt, 50, 84, 120), 'var(--fx-radiant)', t + .04, 2) + shards;
      else h += P.flash(x, y, by(tt, 28, 44, 64), 'var(--fx-fire)', t, true) + P.bits(x, y, by(tt, 4, 8, 12), by(tt, 30, 46, 64), 'var(--fx-fire)', t) + flames(by(tt, 1, 3, 5), t, x);
      return h;
    }
    h += P.flash(x, y, by(tt, 16, 26, 40), STEEL, t) + P.blood(x, y, tt, t);
    if (c.dust) h += P.dust(x, y, tt, t);
    if (c.ring && !hit.graze) h += P.ring(x, y, by(tier, 50, 80, 120), STEEL, t + .02, 3) + P.svg(P.cracks(x, y, tier, t));
    if (c.crack && !hit.graze) h += P.ring(x, y, by(tier, 36, 56, 80), STEEL, t, 2) + P.svg(P.cracks(x, y, tier === 'light' ? 'normal' : tier, t, STEEL));
    if (c.chop && !hit.graze) h += P.svg(P.cracks(x, y, 'normal', t));
    if (c.dent && !hit.graze) h += P.flash(x, y, by(tier, 40, 64, 90), 'rgba(240,235,225,.9)', t, true) + P.ring(x, y, by(tier, 50, 84, 120), STEEL, t + .02, 3);
    if (c.venom) h += P.bits(x, y, by(tt, 3, 5, 8), by(tt, 24, 34, 46), 'var(--fx-poison)', t);
    if (c.splash) h += P.bits(x, y, by(tt, 3, 6, 9), by(tt, 30, 44, 60), 'rgba(170,210,255,.9)', t);
    return h;
  }

  function make(c) {
    return function (d, tier, sh) {
      var shots = [flight(c, tier, sh)];
      if (tier === 'heavy' && c.second) shots.push(flight(c, tier, sh + .14, rnd(-12, 12)));       // длинный лук: догоняющая вторая стрела
      for (var i = 0; i < (c.more || 0); i++) shots.push(flight(c, tier === 'heavy' ? 'normal' : tier, sh + c.gap * (i + 1), rnd(-20, 20)));
      var h = '<span class="fxd" style="inset:0">' + shots.map(function (s) { return s.html + impact(c, tier, s); }).join('') + '</span>';
      var hostName = c.flask || c.torch ? by(tier, 'fx-nudge', 'fx-shake', 'fx-shake-big') : c.knock ? by(tier, 'fx-shake', 'fx-push', 'fx-push') :
        c.dent || c.crack ? by(tier, 'fx-nudge', 'fx-dent', 'fx-dent') : by(tier, 'fx-nudge', 'fx-shake', c.small ? 'fx-shake' : 'fx-shake-big');
      return {html: h, host: hostName, sound: c.sound};
    };
  }
  Object.keys(C).forEach(function (id) { DMG.add('w:' + id, make(C[id])); });
  ['alchemists-fire', 'oil', 'holy-water', 'torch'].forEach(function (id) { DMG.add('i:' + id, make(C[id])); });
  DMG.thrown = Object.keys(C);
  DMG.flight = flight; DMG.sprites = S; DMG.flames = flames;      // для заклинательных снарядов (fx-spells.js)

  /* ---------- звук: момент попадания совпадает с временем полёта снаряда ---------- */
  var TUNES = FX.TUNES;
  function v(tier) { return tier === 'light' ? .55 : tier === 'heavy' ? 1.3 : 1; }
  function quiver(a, at, f, vol, dur) { tn(a, f, at, dur || .4, 'sine', vol); tn(a, f * 1.015, at, dur || .4, 'sine', vol); }
  function glass(a, at, k) { for (var i = 0; i < 6; i++) tn(a, 2400 + Math.random() * 3200, at + Math.random() * .12, .08, 'sine', .035 * k); noise(a, at, .06, .22 * k, 4000); }
  TUNES['dmg-arrow'] = function (a, t) { var k = v(t); tn(a, 260, 0, .06, 'triangle', .1 * k, 200); tn(a, 1800, .05, .2, 'sine', .04 * k, 1300); tn(a, 150, .30, .09, 'square', .08 * k, 90); quiver(a, .31, 330, .03 * k, .35); if (t === 'heavy') noise(a, .3, .08, .2, 900); };
  TUNES['dmg-arrow-long'] = function (a, t) { var k = v(t); tn(a, 200, 0, .1, 'triangle', .13 * k, 150); tn(a, 1600, .06, .2, 'sine', .04 * k, 1100); tn(a, 130, .24, .12, 'square', .09 * k, 80); quiver(a, .25, 290, .035 * k, .5); if (t === 'heavy') { tn(a, 130, .38, .1, 'square', .08, 80); quiver(a, .39, 300, .03, .45); } };
  TUNES['dmg-bolt'] = function (a, t) { var k = v(t); noise(a, 0, .03, .35 * k, 3500); nz(a, .02, .08, .1 * k, 3000, 1500); tn(a, 110, .14, .12, 'sine', .25 * k, 60); noise(a, .14, .05, .15 * k, 1000); };
  TUNES['dmg-bolt-hand'] = function (a, t) { var k = v(t); noise(a, 0, .03, .15 * k, 4200); tn(a, 130, .12, .06, 'sine', .12 * k, 80); noise(a, .12, .03, .08 * k, 2500); };
  TUNES['dmg-bolt-heavy'] = function (a, t) { var k = v(t); noise(a, 0, .05, .4 * k, 2500); tn(a, 85, .1, .22, 'sine', .5 * k, 40); noise(a, .1, .08, .3 * k, 700); if (t === 'heavy') tn(a, 60, .12, .4, 'sine', .4, 35); };
  // выстрел: сухой хлопок, низкий толчок и короткий раскат; пуля долетает почти сразу
  function shot(a, at, k) { noise(a, at, .035, .5 * k, 1800); tn(a, 150, at, .14, 'sine', .45 * k, 45); nz(a, at + .02, .28, .2 * k, 1400, 180, 'lowpass'); }
  TUNES['dmg-gun'] = function (a, t) { shot(a, 0, .8 * v(t)); };
  TUNES['dmg-gun-big'] = function (a, t) { var k = v(t); shot(a, 0, k); tn(a, 70, .02, .35, 'sine', .4 * k, 32); nz(a, .06, .6, .12 * k, 700, 90, 'lowpass'); };
  TUNES['dmg-gun-burst'] = function (a, t) { for (var i = 0; i < 3; i++) shot(a, i * .09, .7 * v(t)); };
  TUNES['dmg-dart'] = function (a, t) { var k = v(t); nz(a, 0, .12, .1 * k, 2200, 1500); noise(a, .26, .03, .12 * k, 3000); tn(a, 200, .26, .06, 'sine', .1 * k, 120); quiver(a, .27, 520, .02 * k, .25); };
  TUNES['dmg-needle'] = function (a, t) { var k = v(t); nz(a, 0, .06, .1 * k, 1200, 900); noise(a, .12, .02, .1 * k, 4000); };
  TUNES['dmg-sling'] = function (a, t) { var k = v(t); tn(a, 300, 0, .14, 'sine', .06 * k, 500); tn(a, 340, .1, .12, 'sine', .06 * k, 700); tn(a, 130, .2, .1, 'sine', .3 * k, 70); noise(a, .2, .04, .2 * k, 1500); if (t === 'heavy') noise(a, .22, .05, .2, 2800); };
  TUNES['dmg-javelin'] = function (a, t) { var k = v(t); nz(a, 0, .3, .14 * k, 1000, 500); tn(a, 100, .32, .15, 'sine', .35 * k, 50); quiver(a, .34, 210, .03 * k, .5); if (t === 'heavy') tn(a, 70, .33, .3, 'sine', .35, 40); };
  TUNES['dmg-trident'] = function (a, t) { var k = v(t); nz(a, 0, .28, .13 * k, 1000, 500); tn(a, 100, .3, .15, 'sine', .3 * k, 50); nz(a, .3, .15, .1 * k, 3000, 1500); quiver(a, .32, 240, .03 * k, .45); };
  TUNES['dmg-dagger'] = function (a, t) { var k = v(t), i; for (i = 0; i < 5; i++) noise(a, i * .05, .015, .08 * k, 4000); noise(a, .26, .03, .2 * k, 3000); tn(a, 150, .26, .08, 'sine', .15 * k, 90); quiver(a, .27, 560, .02 * k, .25); };
  TUNES['dmg-axe-thrown'] = function (a, t) { var k = v(t); nz(a, 0, .25, .12 * k, 400, 250); tn(a, 95, .28, .2, 'sine', .4 * k, 50); noise(a, .28, .08, .2 * k, 800); if (t !== 'light') noise(a, .3, .05, .15, 2500); };
  TUNES['dmg-hammer-thrown'] = function (a, t) { var k = v(t); nz(a, 0, .25, .12 * k, 400, 250); tn(a, 110, .28, .2, 'sine', .45 * k, 55); noise(a, .28, .08, .25 * k, 500); };
  TUNES['dmg-flask-fire'] = function (a, t) { var k = v(t), i; nz(a, 0, .3, .08 * k, 900, 500); glass(a, .34, k); nz(a, .34, .3, .3 * k, 200, 1800, 'lowpass'); for (i = 0; i < 10; i++) noise(a, .4 + Math.random() * .6, .03, .1 * k, 2500 + Math.random() * 2500); };
  TUNES['dmg-flask-oil'] = function (a, t) { var k = v(t); nz(a, 0, .3, .08 * k, 900, 500); glass(a, .34, k); nz(a, .34, .2, .2 * k, 700, 300); tn(a, 140, .36, .12, 'sine', .15 * k, 80); };
  TUNES['dmg-flask-holy'] = function (a, t) { var k = v(t); nz(a, 0, .3, .08 * k, 900, 500); glass(a, .34, k); tn(a, 1046, .36, 1, 'sine', .06 * k); tn(a, 1568, .36, .8, 'sine', .03 * k); nz(a, .34, .25, .1 * k, 6000, 4000); };
  TUNES['dmg-torch'] = function (a, t) { var k = v(t); nz(a, 0, .28, .12 * k, 500, 300); tn(a, 120, .3, .1, 'sine', .25 * k, 70); nz(a, .3, .2, .15 * k, 300, 1500, 'lowpass'); noise(a, .32, .04, .12 * k, 3500); };
})();
