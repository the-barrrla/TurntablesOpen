/* Ролики урона от окружения и ловушек: падение, шипы, дротик, валун, огненные струи, лава,
   утопление, мороз, жара, кислотная ванна, яд, кровотечение. Ключи «e:<id>»; выбираются в форме действия («Окружение») или в простой форме урона.
   Подключается после fx-spells.js. */
(function () {
  'use strict';
  var FX = window.FX;
  if (!FX || !FX.DMG || !FX.DMG.m) return;
  var H = FX.h, DMG = FX.DMG, P = DMG.p, M = DMG.m, by = P.by, rnd = H.rnd, tn = FX.tone, noise = FX.noise, nz = FX.nz, TUNES = FX.TUNES, f2 = M.f2;
  var STEEL = 'var(--fx-steel)';

  function typeHtml(types, tier, at, d) {           // слой типа урона (из fx-magic.js / fx-melee.js)
    var fn = DMG.recipe({k: 'm', s: '', t: types});
    return fn ? fn(d, tier, at).html : '';
  }
  function pool(c, h, t, dur) { return '<i class="fxd-pool" style="--fx-c:' + c + ';--h:' + h + '%;--d:' + f2(t) + 's;--dur:' + dur + 's"></i>'; }
  function spikes(n, t) {
    var h = '', i;
    for (i = 0; i < n; i++) h += '<i class="fxd-spike" style="left:' + (8 + (84 * (i + .5) / n) + rnd(-3, 3)).toFixed(1) + '%;--s:' + Math.round(rnd(18, 30)) + 'px;--d:' + f2(t + rnd(0, .12)) + 's"></i>';
    return h;
  }

  var ENV = {
    fall: function (d, tier, sh) {
      var h = P.ring(50, 96, by(tier, 120, 200, 300), STEEL, sh + .3, 4) + P.dust(50, 94, tier, sh + .3) + P.dust(20, 94, tier, sh + .32) + P.dust(80, 94, tier, sh + .32) +
        P.flash(50, 92, by(tier, 50, 90, 140), 'rgba(240,235,225,.9)', sh + .3, true) + P.svg(P.cracks(50, 96, by(tier, 'normal', 'normal', 'heavy'), sh + .3));
      return {html: h, host: by(tier, 'fx-nudge', 'fx-drop', 'fx-drop'), sound: 'dmg-fall'};
    },
    'trap-spikes': function (d, tier, sh) {
      return {html: spikes(by(tier, 3, 5, 8), sh) + P.blood(50, 70, tier, sh + .1) + P.flash(50, 75, by(tier, 40, 70, 100), 'rgba(240,235,225,.8)', sh + .08, true), host: by(tier, 'fx-nudge', 'fx-shake', 'fx-knock'), sound: 'dmg-spikes'};
    },
    'trap-dart': function (d, tier, sh) {
      var base = DMG.recipe({k: 'w', s: 'dart', t: []})(d, tier, sh);
      return {html: base.html + P.bits(50, 50, by(tier, 3, 6, 10), 34, 'var(--fx-poison)', sh + .3) + M.risers(by(tier, 1, 3, 5), 'var(--fx-poison)', sh + .35, 6, 1.1, 40, true), host: base.host, sound: 'dmg-trap-dart'};
    },
    'trap-boulder': function (d, tier, sh) {
      var h = '<i class="fxd-boulder" style="--s:' + by(tier, 46, 64, 90) + 'px;--d:' + f2(sh) + 's"></i>' + P.dust(50, 80, tier, sh + .22) + P.dust(20, 80, tier, sh + .12) + P.dust(80, 80, tier, sh + .3) +
        P.flash(50, 55, by(tier, 60, 100, 150), 'rgba(240,235,225,.9)', sh + .22, true) + P.ring(50, 55, by(tier, 90, 150, 220), STEEL, sh + .24, 4);
      return {html: h, host: by(tier, 'fx-push', 'fx-push', 'fx-shake-big'), sound: 'dmg-boulder'};
    },
    'trap-fire': function (d, tier, sh) {
      var h = '', n = by(tier, 2, 3, 5), i;
      for (i = 0; i < n; i++) h += '<i class="fxd-col up" style="--x:' + (18 + 64 * (i + .5) / n).toFixed(0) + '%;--w:' + by(tier, 10, 14, 18) + '%;--fx-c:' + M.COL.fire + ';--c2:#ffd27a;--d:' + f2(sh + i * .06) + 's"></i>';
      return {html: h + typeHtml(['fire'], tier === 'heavy' ? 'normal' : 'light', sh + .1, d), host: by(tier, 'fx-nudge', 'fx-tremble', 'fx-tremble'), sound: 'dmg-fire'};
    },
    lava: function (d, tier, sh) {
      var h = pool('#ff4a1a', by(tier, 40, 60, 90), sh, by(tier, 1.2, 1.6, 2)) + M.risers(by(tier, 3, 6, 10), '#ffb23a', sh + .1, 9, 1.2, 40, true) + M.risers(by(tier, 2, 4, 6), '#ffd27a', sh + .2, 5, 1, 60);
      return {html: h + typeHtml(['fire'], tier === 'heavy' ? 'normal' : 'light', sh + .1, d), host: by(tier, 'fx-nudge', 'fx-tremble', 'fx-tremble'), sound: 'dmg-env-lava'};
    },
    drowning: function (d, tier, sh) {
      var c = '#58a6ff';
      return {html: M.wash(c, sh, by(tier, .25, .4, .55), by(tier, 1.2, 1.8, 2.4)) + M.edge(c, sh, by(tier, 1.4, 2, 2.6), by(tier, 20, 34, 50)) + M.risers(by(tier, 6, 12, 20), 'rgba(200,230,255,.9)', sh, 8, 1.5, 70, true), host: by(tier, 'fx-nudge', 'fx-sway', 'fx-sway'), sound: 'dmg-env-drown'};
    },
    'cold-exposure': function (d, tier, sh) {
      return {html: typeHtml(['cold'], tier === 'light' ? 'light' : 'normal', sh, d) + M.wash('#cfeaff', sh, .25, 1.6), host: by(tier, 'fx-nudge', 'fx-shiver-long', 'fx-shiver-long'), sound: 'dmg-env-cold'};
    },
    'heat-exposure': function (d, tier, sh) {
      return {html: M.wash(M.COL.fire, sh, by(tier, .2, .3, .4), 1.8) + M.edge(M.COL.fire, sh, 1.8, by(tier, 10, 16, 24)) + M.risers(by(tier, 4, 8, 12), 'rgba(255,235,190,.55)', sh, 14, 1.6, 60) + '<i class="fxd-scan" style="--d:' + f2(sh) + 's;--dur:1.6s"></i>', host: by(tier, 'fx-nudge', 'fx-sway', 'fx-sway'), sound: 'dmg-env-heat'};
    },
    'acid-bath': function (d, tier, sh) {
      return {html: pool('#a8d820', by(tier, 40, 60, 90), sh, by(tier, 1.2, 1.6, 2)) + M.risers(by(tier, 4, 8, 12), 'rgba(225,245,150,.85)', sh + .1, 8, 1.2, 50, true) + typeHtml(['acid'], tier === 'heavy' ? 'normal' : 'light', sh + .1, d), host: by(tier, 'fx-nudge', 'fx-tremble', 'fx-tremble'), sound: 'dmg-acid'};
    },
    'poison-potion': function (d, tier, sh) {
      return {html: typeHtml(['poison'], tier === 'light' ? 'light' : 'normal', sh, d) + M.edge('var(--fx-poison)', sh, 2, by(tier, 12, 20, 30), true), host: by(tier, 'fx-nudge', 'fx-sway', 'fx-sway'), sound: 'dmg-poison'};
    },
    bleed: function (d, tier, sh) {
      var h = '', i;
      for (i = 0; i < by(tier, 3, 6, 10); i++) h += '<i class="fxd-drip red" style="left:' + rnd(6, 94).toFixed(1) + '%;--len:' + Math.round(rnd(40, 90)) + '%;--d:' + f2(sh + i * .1 + rnd(0, .1)) + 's"></i>';
      return {html: h + M.wash('#c0262d', sh, by(tier, .15, .25, .35), 1.4) + P.bits(50, 20, by(tier, 2, 4, 7), 24, 'var(--fx-blood)', sh + .1), host: by(tier, 'fx-nudge', 'fx-nudge', 'fx-sway'), sound: 'dmg-env-bleed'};
    }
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
})();
