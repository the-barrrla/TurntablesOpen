/* Погода кампании на телевизоре (turntables/sky.py, /tv/state → sky): дождь, снег, туман или песок.
   На экране «Отряд» — сцена позади карточек, на карте мира — только капли, снег и дымка поверх рисунка. На поле погоду рисует
   сам static/vtt-weather.js, здесь её нет. Рисует и бережёт телевизор SceneKit.Player; «меньше движения» — неподвижный кадр,
   «Тихая сессия» и заставки перерыва — без погоды. Набросок — docs/proposals/tv-ideas/art-weather.js. */
(function () {
  'use strict';
  var K = window.SceneKit; if (!K) return;
  var W = K.W, H = K.H, KIND = {rain: 'rain', storm: 'rain', snow: 'snow', blizzard: 'snow', fog: 'mist', sand: 'sand'};
  var INK = {rain: [180, 210, 255], snow: [240, 246, 255], mist: [178, 202, 206], sand: [224, 190, 132]};
  var DARK = {rain: [70, 96, 140], snow: [120, 146, 190], mist: [130, 150, 156], sand: [160, 118, 62]};      // на светлой теме

  function ink(d, k, a) { return K.rgba((d.light ? DARK : INK)[k], a); }
  function rain(c, t, d) {
    var r = K.rng(4), n = [0, 130, 300, 420][d.p] || 300, lean = d.wind ? 26 : 9, i, z, x, y, q;
    c.lineCap = 'round';
    for (i = 0; i < n; i++) {
      z = .3 + r() * .7; x = (r() * 1900 - t * (d.wind ? 420 : 60) * z) % 1900; x = (x + 1900) % 1900 - 100; y = (r() * 1000 + t * 1400 * z) % 1000 - 60;
      c.strokeStyle = ink(d, 'rain', .08 + .3 * z * z); c.lineWidth = .8 + z * 1.1; c.beginPath(); c.moveTo(x, y); c.lineTo(x - lean * z, y + 52 * z); c.stroke();
    }
    if (!d.over) for (i = 0; i < 46; i++) {                              // круги на воде у нижнего края
      x = r() * W; y = 850 + r() * 46; q = (r() + t * 1.6) % 1; c.strokeStyle = ink(d, 'rain', .5 * (1 - q)); c.lineWidth = 1.2; c.beginPath(); c.ellipse(x, y, 4 + q * 22, 1 + q * 5, 0, 0, K.TAU); c.stroke();
    }
    K.fog(c, 890, 90, d.light ? DARK.rain : [130, 160, 210], d.over ? .22 : .4, 6, t);
  }
  function snow(c, t, d) {
    var r = K.rng(6), n = [0, 150, 330, 460][d.p] || 330, push = d.wind ? 150 : 0, i, z, x, y;
    for (i = 0; i < n; i++) {
      z = r(); x = (r() * 1700 + 30 * Math.sin(t * .6 + i) - t * push * (.4 + z)) % 1700; x = (x + 1700) % 1700 - 40; y = (r() * 960 + t * (26 + 60 * z) * (d.wind ? 2 : 1)) % 960 - 30;
      c.fillStyle = ink(d, 'snow', .25 + .65 * z); c.beginPath(); c.arc(x, y, .9 + z * z * (d.p > 1 ? 4.4 : 3.2), 0, K.TAU); c.fill();
    }
    K.fog(c, 850, 60, d.light ? DARK.snow : [220, 232, 255], d.over ? .25 : .5, 9, t);
  }
  function mist(c, t, d) {
    K.fog(c, 610, 260, (d.light ? DARK : INK).mist, d.over ? .34 : .5, 5, t, 12); K.fog(c, 780, 300, (d.light ? DARK : INK).mist, d.over ? .4 : .58, 12, t, 14); K.fog(c, 260, 300, (d.light ? DARK : INK).mist, d.over ? .2 : .32, 22, t, 9);
  }
  function sand(c, t, d) {
    var r = K.rng(8), i, z, x, y;
    K.fog(c, 480, 620, (d.light ? DARK : INK).sand, d.over ? .3 : .42, 7, t * 9, 12); K.fog(c, 840, 220, (d.light ? DARK : INK).sand, .4, 15, t * 14, 9);
    c.lineCap = 'round';
    for (i = 0; i < 240; i++) {
      z = .3 + r() * .7; x = 1700 - (r() * 1800 + t * 900 * z) % 1800; y = r() * H + 10 * Math.sin(t + i); c.strokeStyle = ink(d, 'sand', .1 + .35 * z * z); c.lineWidth = .8 + z; c.beginPath(); c.moveTo(x, y); c.lineTo(x + 34 * z, y - 3 * z); c.stroke();
    }
  }
  var LIVE = {rain: rain, snow: snow, mist: mist, sand: sand};
  var BACK = {                                                            // подложка — один раз, под карточками на тёмных темах
    rain: function (c) { K.sky(c, [[0, 'rgba(20,34,58,.86)'], [.6, 'rgba(14,24,42,.7)'], [1, 'rgba(8,12,22,.9)']]); K.nebula(c, [90, 120, 170], .5, 3, 500, 40, 1700, 420); K.nebula(c, [120, 150, 200], .34, 8, 1250, 70, 1200, 340); },
    snow: function (c) { K.sky(c, [[0, 'rgba(30,48,82,.86)'], [.6, 'rgba(24,36,64,.72)'], [1, 'rgba(50,68,104,.86)']]); K.nebula(c, [140, 170, 230], .4, 5, 700, 60, 1800, 420); K.ridge(c, 868, 26, 4, 'rgba(226,236,255,.9)', {f: .004}); },
    mist: function (c) { K.sky(c, [[0, 'rgba(30,42,52,.86)'], [1, 'rgba(58,78,86,.8)']]); K.ridge(c, 620, 120, 5, 'rgba(24,38,46,.75)', {f: .005, tree: 40}); K.ridge(c, 780, 80, 15, 'rgba(14,24,30,.85)', {f: .006, tree: 60}); },
    sand: function (c) { K.sky(c, [[0, 'rgba(74,50,28,.86)'], [.6, 'rgba(96,66,36,.72)'], [1, 'rgba(48,32,18,.9)']]); K.ridge(c, 800, 90, 3, 'rgba(40,26,14,.8)', {f: .003}); }
  };
  Object.keys(LIVE).forEach(function (k) {
    K.S('weather-' + k, {at: 7, vig: 0, noGrain: 1, back: BACK[k], live: function (c, t, d) { LIVE[k](c, t, d); }});
    K.S('weather-' + k + '-over', {at: 7, vig: 0, noGrain: 1, live: function (c, t, d) { LIVE[k](c, t, d); }});
  });

  var host = null, player = null, shown = '';
  window.TVWeather = {
    update: function (sky, page) {
      var k = sky && KIND[sky.k], over = page === 'map' && !!document.querySelector('.tv-map'), field = !!document.querySelector('.tv-field');
      var light = getComputedStyle(document.documentElement).colorScheme.indexOf('light') === 0;
      if (!k || field || !(page === 'party' || over) || (window.Calm && Calm.on()) || document.body.classList.contains('tv-brk')) k = '';
      var key = k ? [k, sky.p, sky.wind ? 1 : 0, over ? 1 : 0, light ? 1 : 0].join(':') : '';
      if (key === shown) return;
      shown = key;
      if (!key) { if (player) player.stop(2); return; }
      if (!host) { host = document.createElement('div'); host.className = 'tv-weather'; host.setAttribute('aria-hidden', 'true'); document.body.appendChild(host); player = new K.Player(host); }
      host.classList.toggle('over', over);
      player.play('weather-' + k + (over || light ? '-over' : ''), {fade: 2.4, fadeIn: true, data: {p: sky.p || 2, wind: sky.wind, over: over, light: light}});
    }
  };
})();
