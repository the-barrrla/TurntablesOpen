/* Ролики урона: всё, что летит — стрелы, болты, дротики, камни, пули, метательное оружие и склянки. Рисует движок ударов static/fx-strike.js:
   снаряд летит по дуге со следом, вонзается и дрожит либо разбивается; лёгкий удар — задел и улетел.
   Подключается после fx-melee.js. Время полёта (fly) — оно же миг удара в записи звука. */
(function () {
  'use strict';
  var FX = window.FX;
  if (!FX || !FX.DMG || !FX.DMG.strike) return;
  var DMG = FX.DMG, S = DMG.sprites, ST = DMG.strike, C = DMG.C, MAT = DMG.MAT, r = DMG.math.r, tn = FX.tone, noise = FX.noise, nz = FX.nz;

  /* ---------- рисунки снарядов: направлены вправо, остриё — правый край ---------- */
  Object.assign(S, {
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
  });
  // len — длина в размерах удара (c.u), fly — полёт (с), arc — высота дуги, spin — обороты, stick — остаётся в цели, wob — дрожит, more/gap — сколько ещё и через сколько
  var F = {
    shortbow: {spr: 'arrow', len: .85, fly: .26, arc: .3, stick: 1, wob: 1, sound: 'dmg-arrow'},
    longbow: {spr: 'arrowL', len: 1.1, fly: .24, arc: .14, stick: 1, wob: 1.3, second: 1, sound: 'dmg-arrow-long'},
    'crossbow-light': {spr: 'bolt', len: .52, fly: .16, stick: 1, wob: .2, dust: 1, crack: 3, sound: 'dmg-bolt'},
    'crossbow-hand': {spr: 'boltH', len: .36, fly: .16, stick: 1, wob: .2, small: 1, sound: 'dmg-bolt-hand'},
    'crossbow-heavy': {spr: 'boltV', len: .66, fly: .14, stick: 1, dust: 1, crack: 6, ring: 1, sound: 'dmg-bolt-heavy'},
    // огнестрел: пуля — светящийся росчерк, долетает за 0,02 с — попадание видно вместе с выстрелом; more — сколько ещё пуль догоняет (очередь, дробь)
    pistol: {gun: 1, fly: .02, small: 1, sound: 'dmg-gun'}, musket: {gun: 1.4, fly: .02, ring: 1, crack: 6, sound: 'dmg-gun-big'},
    'pistol-automatic': {gun: 1, fly: .02, small: 1, more: 2, gap: .09, sound: 'dmg-gun-burst'}, revolver: {gun: 1.15, fly: .02, sound: 'dmg-gun'},
    'rifle-hunting': {gun: 1.5, fly: .02, ring: 1, crack: 6, sound: 'dmg-gun-big'}, 'rifle-automatic': {gun: 1.1, fly: .02, more: 2, gap: .09, sound: 'dmg-gun-burst'},
    shotgun: {gun: .8, fly: .02, more: 6, gap: 0, spread: .42, ring: 1, sound: 'dmg-gun-shot'},
    dart: {spr: 'dart', len: .5, fly: .26, arc: .3, stick: 1, wob: .8, small: 1, sound: 'dmg-dart'},
    blowgun: {spr: 'needle', len: .4, fly: .16, stick: 1, small: 1, venom: 1, sound: 'dmg-needle'},
    sling: {spr: 'stone', len: .17, fly: .2, arc: .3, spin: 1, dent: .7, crack: 6, stone: 1, sound: 'dmg-sling'},
    javelin: {spr: 'javelin', len: 1.45, fly: .3, arc: .45, stick: 1, wob: 1, ring: 1, crack: 3, sound: 'dmg-javelin'},
    'spear-thrown': {spr: 'spear', len: 1.3, fly: .3, arc: .4, stick: 1, wob: .9, ring: 1, sound: 'dmg-javelin'},
    'trident-thrown': {spr: 'trident', len: 1.15, fly: .3, arc: .34, stick: 1, wob: .9, prongs: 1, splash: 1, sound: 'dmg-trident'},
    'dagger-thrown': {spr: 'dagger', len: .55, fly: .28, arc: .2, spin: 2, stick: 1, wob: .7, sound: 'dmg-dagger'},
    'handaxe-thrown': {spr: 'axe', len: .6, fly: .32, arc: .3, spin: 1.5, stick: 1, wob: .5, chop: 1, crack: 5, sound: 'dmg-axe-thrown'},
    'light-hammer-thrown': {spr: 'hammer', len: .56, fly: .32, arc: .3, spin: 1.5, dent: 1, crack: 4, ring: 1, sound: 'dmg-hammer-thrown'},
    'alchemists-fire': {spr: 'flask', len: .26, fly: .34, arc: .55, spin: 1.5, flask: 'fire', liq: '#ff8a2a', sound: 'dmg-flask-fire'},
    oil: {spr: 'flask', len: .26, fly: .34, arc: .55, spin: 1.5, flask: 'oil', liq: '#d9a43a', sound: 'dmg-flask-oil'},
    'holy-water': {spr: 'flask', len: .26, fly: .34, arc: .55, spin: 1.5, flask: 'holy', liq: '#bfe3ff', sound: 'dmg-flask-holy'},
    torch: {spr: 'torch', len: .62, fly: .32, arc: .3, spin: 1.5, flask: 'torch', sound: 'dmg-torch'}
  };
  var GLASS = ['#ffffff', '#d8ecf6', '#a9cfe0'], GUN = ['#ffc25a', '#fff6d8'];

  function pierced(c, f, h) {                                   // попадание остриём, камнем, обухом
    var k = f.small ? .7 : 1, back = h.a > 1 ? 0 : Math.PI;
    if (!f.dent) c.hole(h.x, h.y, c.u * .05 * k, h.t, 1.05);
    if (f.prongs) [-1, 1].forEach(function (d) { c.hole(h.x - c.dir * c.u * .03, h.y + d * c.u * .12, c.u * .04, h.t, 1.05); });
    c.glint(h.x, h.y, c.u * c.by(.26, .4, .54) * k, C.steel, h.t, .2);
    c.drops(h.x, h.y, c.by(2, 7, 13) * k, {t: h.t, a: back, s: .8, v: c.u * c.by(2, 3, 4) * k, size: c.u * .05});
    c.sparks(h.x, h.y, c.by(3, 6, 10) * k, {t: h.t, v: c.u * 4 * k, life: .3, g: 200, size: 1.9});
    if (f.dent) { c.dent(h.x, h.y, c.u * c.by(.26, .42, .56) * f.dent, h.t, 1.1); c.star(h.x, h.y, c.u * c.by(.26, .42, .54) * f.dent, C.stone, h.t); }
    if (f.crack) c.cracks(h.x, h.y, {t: h.t, n: c.by(3, f.crack, f.crack + 3), len: c.u * c.by(.25, .45, .7), r0: c.u * (f.dent ? .12 : .05), life: 1.1});
    if (f.dust || f.stone) { c.puff(h.x, h.y, c.by(2, 4, 6), {t: h.t, v: c.u * .9, size: c.u * .12, al: .26}); c.chips(h.x, h.y, c.by(3, 7, 12), {t: h.t, v: c.u * 3.6, size: c.u * .04, cols: MAT.rock}); }
    if (f.ring && c.tier) c.shock(h.x, h.y, c.u * c.by(.5, .75, 1.1), {t: h.t, col: C.steel, w: c.u * .06, life: .36});
    if (f.chop) { c.slash([h.x - c.dir * c.u * .1, h.y - c.u * .3, h.x, h.y, h.x + c.dir * c.u * .06, h.y + c.u * .28], {t: h.t - .04, w: 1, dur: .04, wound: 1.1, ww: c.u * .07, jag: 2.2}); c.chips(h.x, h.y, c.by(3, 8, 13), {t: h.t, v: c.u * 3.6, size: c.u * .045, cols: MAT.wood}); }
    if (f.venom) { c.bloom(h.x, h.y, c.u * .4, C.poison[0], h.t, .7, .7); c.bubbles(c.by(3, 5, 8), {t: h.t + .05, x: h.x, sx: c.u * .2, y: h.y, size: c.u * .045, col: C.poison}); c.drops(h.x, h.y, c.by(2, 5, 8), {t: h.t, v: c.u * 2, cols: ['#8be06a', '#c8f79a'], size: c.u * .04}); }
    if (f.splash) c.drops(h.x, h.y, c.by(4, 8, 12), {t: h.t, v: c.u * 3, cols: ['#bfe2ff', '#8ec4f0', '#ffffff'], size: c.u * .045});
  }
  function broken(c, f, h) {                                    // склянка лопнула, содержимое разлилось
    var k = c.by(.7, 1, 1.35);
    if (f.flask !== 'torch') { c.chips(h.x, h.y, c.by(6, 11, 17), {t: h.t, v: c.u * 4.4, size: c.u * .045, cols: GLASS, add: !c.pale, a: -1.57, s: 1.8}); c.glint(h.x, h.y, c.u * .5 * k, C.cold, h.t, .2); }
    if (f.flask === 'fire') {
      c.bloom(h.x, h.y, c.u * 1.1 * k, C.fire[0], h.t, .5); c.wash('#ff7a1a', h.t, 1.1, .3, true); c.sparks(h.x, h.y, c.by(6, 12, 20), {t: h.t, col: C.fire, v: c.u * 4.4, life: .7, g: 300});
      c.fire(c.by(4, 7, 10), {t: h.t, x0: h.x - c.u * .5 * k, x1: h.x + c.u * .5 * k, y: Math.min(c.h, h.y + c.u * .28), h: c.u * .75 * k, life: 1.1, round: 1}); c.fire(c.by(6, 11, 17), {t: h.t + .12, x0: h.x - c.u * 1.2 * k, x1: h.x + c.u * 1.2 * k, h: c.u * .42 * k, life: 1.15, round: 1});
      c.puff(h.x, h.y - c.u * .3, c.by(2, 4, 7), {t: h.t + .3, vy: -c.u * .5, size: c.u * .2, rgb: '60,52,48', al: .3, jit: .5});
    } else if (f.flask === 'oil') {
      c.drops(h.x, h.y, c.by(10, 20, 32), {t: h.t, v: c.u * 3.4, cols: ['#d9a43a', '#a8761e', '#f0cd7c'], size: c.u * .075}); c.dent(h.x, h.y, c.u * .5 * k, h.t, 1.2);
      c.drips(c.by(3, 5, 8), {t: h.t + .05, x: h.x, sx: c.u * .6 * k, y: h.y, len: Math.max(10, c.h - h.y), w: c.u * .04, col: ['#c08a24', '#ffe6a8'], life: 1.3}); c.bloom(h.x, h.y, c.u * .7 * k, '#d9a43a', h.t, .4, .7);
    } else if (f.flask === 'holy') {
      c.bloom(h.x, h.y, c.u * 1.1 * k, C.radiant[0], h.t, .7); c.drops(h.x, h.y, c.by(8, 15, 24), {t: h.t, v: c.u * 3.4, cols: ['#dff2ff', '#ffffff', '#ffe9a0'], size: c.u * .055}); c.shock(h.x, h.y, c.u * .9 * k, {t: h.t, col: C.radiant, w: c.u * .05, life: .5});
      c.motes(c.by(8, 16, 26), {t: h.t + .05, x: h.x, sx: c.u * .7, y: h.y, sy: c.u * .2, size: c.u * .03}); c.puff(h.x, h.y, c.by(2, 4, 6), {t: h.t + .1, vy: -c.u * .5, size: c.u * .16, rgb: '255,246,214', al: .26, jit: .4});
    } else {
      c.star(h.x, h.y, c.u * .5 * k, C.fire, h.t, .16); c.sparks(h.x, h.y, c.by(10, 20, 32), {t: h.t, col: C.fire, v: c.u * 4.6, life: .8, g: 420}); c.dent(h.x, h.y, c.u * .34 * k, h.t, 1);
      c.fire(c.by(3, 4, 6), {t: h.t, x0: h.x - c.u * .26 * k, x1: h.x + c.u * .26 * k, y: h.y + c.u * .18, h: c.u * .55 * k, life: .8, round: 1}); c.puff(h.x, h.y, 3, {t: h.t + .2, vy: -c.u * .5, size: c.u * .16, rgb: '70,62,58', al: .28});
    }
  }
  function shot(c, f, t, dy, first) {                           // пуля: росчерк, пробоина, искры и дымок
    var y = c.y + dy * c.u, x = c.x + r(-.12, .12) * c.u * (f.more ? 1.6 : 1), x0 = c.dir > 0 ? Math.max(-20, x - c.u * 5) : Math.min(c.w + 20, x + c.u * 5), k = f.gun, back = c.dir > 0 ? Math.PI : 0;
    if (c.tier === 0 && first) { c.beam(x0, y, c.dir > 0 ? c.w + 20 : -20, y - c.u * .1, {t: t, col: GUN, w: c.u * .02 * k, life: .14, grow: .05}); c.slash([x - c.u * .25, y, x, y - c.u * .02, x + c.u * .25, y - c.u * .04], {t: t, w: 1, dur: .03, wound: .8, ww: c.u * .03}); c.sparks(x, y, 5, {t: t + .04, col: GUN, v: c.u * 4, life: .3}); return; }
    c.beam(x0, y - r(-.06, .06) * c.u, x, y, {t: t, col: GUN, w: c.u * .026 * k, life: .15, grow: .05});
    c.hole(x, y, c.u * .042 * k, t + f.fly, 1.15, ['#ffd08a', '#3a2a22']); c.star(x, y, c.u * c.by(.2, .32, .44) * k, GUN, t + f.fly, .13);
    c.sparks(x, y, c.by(4, 8, 12) * k, {t: t + f.fly, a: back, s: 1, col: GUN, v: c.u * 6, life: .4}); c.drops(x, y, c.by(1, 4, 8), {t: t + f.fly, v: c.u * 3, size: c.u * .042});
    c.puff(x, y, c.by(1, 2, 3), {t: t + f.fly, vy: -c.u * .3, v: 20, size: c.u * .1, rgb: '200,196,190', al: .26});
  }

  function make(f) {
    var host = f.flask ? ['fx-nudge', 'fx-shake', 'fx-shake-big'] : f.ring ? ['fx-shake', 'fx-push', 'fx-push'] : f.dent ? ['fx-nudge', 'fx-dent', 'fx-dent'] : ['fx-nudge', 'fx-shake', f.small ? 'fx-shake' : 'fx-shake-big'];
    return ST({host: host, sound: f.sound}, function (c) {
      var i, h;
      if (f.gun) {
        for (i = 0; i <= (f.more || 0); i++) shot(c, f, i * (f.gap || 0), f.more ? r(-1, 1) * (f.spread || .2) : 0, !i);
        if (f.ring && c.tier) c.shock(c.x, c.y, c.u * c.by(.5, .8, 1.2), {t: f.fly, col: C.stone, w: c.u * .06, life: .36});
        if (f.crack && c.tier) c.cracks(c.x, c.y, {t: f.fly, n: f.crack, len: c.u * c.by(.3, .45, .7), r0: c.u * .06});
        return;
      }
      function fire(t, dy) {
        var graze = c.tier === 0 && !f.flask, y = c.y + (graze ? c.u * .26 * (Math.random() < .5 ? -1 : 1) : dy * c.u);
        h = c.shoot({spr: f.spr, len: c.u * f.len, fly: f.fly, arc: f.arc, spin: f.spin, stick: f.stick, wob: f.wob, t: t, y: y, x: c.x + (dy ? r(-.3, .3) * c.u : 0), liq: f.liq, graze: graze,
          trail: f.flask === 'fire' || f.flask === 'torch' ? C.fire : f.flask === 'holy' ? C.radiant : C.steel, tw: c.u * (f.len > 1 ? .045 : .03)});
        if (f.flask === 'torch') for (i = 0; i < 12; i++) c.add({x: c.x - c.dir * c.u * (1.6 - i * .14), y: h.y - c.u * .2 * Math.sin(i / 12 * 3), vx: r(-20, 20), vy: r(-10, 40), k: 1, g: 120, s: r(2, 3.4), life: r(.3, .7), wait: f.fly * i / 12, color: '#ffb24a', glow: true, add: true});
        (f.flask ? broken : pierced)(c, f, h);
        if (graze) c.slash([h.x - c.dir * c.u * .3, h.y, h.x, h.y - c.u * .02, h.x + c.dir * c.u * .34, h.y + c.u * .03], {t: h.t - .02, w: 1, dur: .04, wound: .9, ww: c.u * .035});
      }
      fire(0, 0);
      if (c.tier === 2 && f.second) fire(.15, .24);             // длинный лук: догоняющая вторая стрела
    });
  }
  Object.keys(F).forEach(function (id) { DMG.add('w:' + id, make(F[id])); });
  ['alchemists-fire', 'oil', 'holy-water', 'torch'].forEach(function (id) { DMG.add('i:' + id, make(F[id])); });
  DMG.thrown = Object.keys(F);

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
  // выстрелы звучат записями ElevenLabs (fx-picks.js); здесь — запасной синтез, если файл не загрузился
  // выстрел: сухой хлопок, низкий толчок и короткий раскат; пуля долетает почти сразу
  function shot2(a, at, k) { noise(a, at, .035, .5 * k, 1800); tn(a, 150, at, .14, 'sine', .45 * k, 45); nz(a, at + .02, .28, .2 * k, 1400, 180, 'lowpass'); }
  TUNES['dmg-gun'] = function (a, t) { shot2(a, 0, .8 * v(t)); };
  TUNES['dmg-gun-big'] = function (a, t) { var k = v(t); shot2(a, 0, k); tn(a, 70, .02, .35, 'sine', .4 * k, 32); nz(a, .06, .6, .12 * k, 700, 90, 'lowpass'); };
  TUNES['dmg-gun-burst'] = function (a, t) { for (var i = 0; i < 3; i++) shot2(a, i * .09, .7 * v(t)); };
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
  TUNES['dmg-gun-shot'] = function (a, t) { TUNES['dmg-gun-big'](a, t); for (var i = 0; i < 6; i++) noise(a, .06 + Math.random() * .1, .02, .1 * v(t), 2200); };
  TUNES['dmg-gun-laser'] = function (a, t) { var k = v(t); tn(a, 1400, 0, .18, 'sawtooth', .07 * k, 220); tn(a, 120, .02, .16, 'sine', .3 * k, 55); nz(a, .08, .3, .05 * k, 5000, 2500); };
  TUNES['dmg-gun-antimatter'] = function (a, t) { var k = v(t); tn(a, 90, 0, .5, 'sine', .4 * k, 34); tn(a, 420, .02, .4, 'triangle', .06 * k, 90); nz(a, .1, .6, .1 * k, 1800, 200); };
})();
