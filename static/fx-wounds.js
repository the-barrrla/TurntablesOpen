/* Сцены ран на весь экран (turntables/wounds.py), поверх библиотеки static/fx.js:
   shock — «Массивный урон»: что случилось с героем после проваленного спасброска. Только на телевизоре (tv-shock).
   wound — «Длительная травма» (turntables/injuries.py): герой получил рану. Тоже только на телевизоре (tv-wound).
   FX.woundFigure(место, вид) — тёмный силуэт с горящей раной: его же показывают окно и лист героя. Вид — удар без раны:
   stun — звёзды кружат над головой, daze — двоится в глазах, bound — руки стянуты.
   Оформление — static/wounds.css. */
(function () {
  'use strict';
  var FX = window.FX;
  if (!FX || !FX.SCENES || !FX.h) return;
  var H = FX.h, esc = H.esc, uid = 0;
  var SPOT = {head: [109, 42], face: [104, 54], arm: [36, 196], leg: [80, 330], ribs: [80, 128], belly: [104, 184]};
  var BODY = '<path d="M100 14c15 0 24 12 24 28 0 13-6 24-14 29v11c10 3 24 5 33 11 11 7 15 20 17 38l9 78c1 9-3 15-9 15-5 0-8-4-9-10l-13-62-3 56c5 20 5 44 3 66l-6 58 3 64c0 9-7 12-17 12-7 0-10-4-10-11l-5-88-3-54-3 54-5 88c0 7-3 11-10 11-10 0-17-3-17-12l3-64-6-58c-2-22-2-46 3-66l-3-56-13 62c-1 6-4 10-9 10-6 0-10-6-9-15l9-78c2-18 6-31 17-38 9-6 23-8 33-11V71c-8-5-14-16-14-29 0-16 9-28 24-28Z"/>';
  var STAR = 'M0-9 2.6-2.8 9.3-2.4 4.1 1.8 5.8 8.3 0 4.7-5.8 8.3-4.1 1.8-9.3-2.4-2.6-2.8Z';
  // звёзды идут по кругу над головой: дальняя половина круга — за головой, мельче и тусклее
  function stars() {
    var still = window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches, out = ['', ''], n = 5;
    for (var i = 0; i < n; i++) {
      var pts = [], op = [], far = [], sc = [];
      for (var k = 0; k <= 16; k++) {
        var t = (i / n + k / 16) * Math.PI * 2, x = 100 + Math.cos(t) * 47, y = 16 + Math.sin(t) * 13, near = (Math.sin(t) + 1) / 2;
        pts.push(x.toFixed(1) + ' ' + y.toFixed(1)); op.push(near > .42 ? 1 : 0); far.push(near > .42 ? 0 : .6); sc.push((.62 + near * .55).toFixed(2));
      }
      [far, op].forEach(function (vis, side) {
        var an = function (tag, attr, v) { return still ? '' : '<' + tag + ' attributeName="' + attr + '"' + (tag === 'animateTransform' ? ' type="' + (attr === 'transform' ? 'translate' : attr) + '"' : '') + ' values="' + v.join(';') + '" dur="3.2s" repeatCount="indefinite"/>'; };
        out[side] += '<g opacity="' + vis[0] + '" transform="translate(' + pts[0] + ')">' + an('animate', 'opacity', vis) + an('animateTransform', 'transform', pts) +
          '<g transform="scale(' + sc[0] + ')">' + (still ? '' : '<animateTransform attributeName="transform" type="scale" values="' + sc.join(';') + '" dur="3.2s" repeatCount="indefinite"/>') + '<path d="' + STAR + '"/></g></g>';
      });
    }
    return out.map(function (g) { return '<g class="wd-stars">' + g + '</g>'; });
  }
  FX.woundFigure = function (at, mood) {
    var p = SPOT[at] || SPOT.ribs, id = 'wdf' + (++uid), back = '', front = '';
    var c = mood ? ['#fff3cf', '#ffcf6b', '#d99a2b'] : ['#ffd9a8', '#ff6a4a', '#c0262d'];
    if (mood === 'stun') { var st = stars(); back = st[0]; front = st[1]; }
    if (mood === 'daze') back = '<g class="wd-ghost">' + BODY + '</g><g class="wd-ghost two">' + BODY + '</g>';
    if (mood === 'bound') {
      [150, 176, 202].forEach(function (y, i) {
        back += '<path class="wd-band" style="--i:' + i + '" pathLength="1" d="M34 ' + y + 'C44 ' + (y - 15) + ' 156 ' + (y - 15) + ' 166 ' + y + '"/>';
        front += '<path class="wd-band near" style="--i:' + i + '" pathLength="1" d="M34 ' + y + 'C44 ' + (y + 19) + ' 156 ' + (y + 19) + ' 166 ' + y + '"/>';
      });
    }
    return '<svg class="wd-fig' + (mood ? ' wd-m-' + mood : '') + '" viewBox="0 0 200 420" aria-hidden="true"><defs>' +
      '<radialGradient id="' + id + '"><stop offset="0" stop-color="' + c[0] + '"/><stop offset=".22" stop-color="' + c[1] + '"/><stop offset=".6" stop-color="' + c[2] + '" stop-opacity=".45"/><stop offset="1" stop-color="' + c[2] + '" stop-opacity="0"/></radialGradient>' +
      '<linearGradient id="' + id + 'b" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#5d4a35"/><stop offset=".55" stop-color="#33281c"/><stop offset="1" stop-color="#33281c" stop-opacity=".12"/></linearGradient>' +
      '<clipPath id="' + id + 'c">' + BODY + '</clipPath></defs>' + back + '<g fill="url(#' + id + 'b)">' + BODY + '</g>' +
      '<g clip-path="url(#' + id + 'c)"><circle class="wd-hot" cx="' + p[0] + '" cy="' + p[1] + '" r="54" fill="url(#' + id + ')"/></g>' + front + (mood ? '</svg>' :
      '<path class="wd-crack" pathLength="1" d="M' + (p[0] - 13) + ' ' + (p[1] - 11) + 'l9 7-3 8 11 3-2 9 9 5" fill="none" stroke="#fff1d6" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/></svg>');
  };
  function sparks(n) {
    return H.times(n, function () {
      return '<i class="fx-p fx-ember" style="left:' + H.rnd(8, 62).toFixed(1) + '%;top:' + H.rnd(46, 96).toFixed(1) + '%;--dx:' + H.px(H.rnd(-60, 60)) + ';--dy:' + H.px(-H.rnd(160, 380)) +
        ';--s:' + H.px(H.rnd(3, 6)) + ';--d:' + H.rnd(1.1, 2.4).toFixed(2) + 's;--dur:' + H.rnd(1.6, 2.6).toFixed(2) + 's"></i>';
    });
  }
  function scene(o) {
    return {cls: 'fxs-wound' + (o.gold ? ' gold' : ''), html: '<div class="wd-glow"></div>' + sparks(16) + '<div class="wd-boom">' +
      '<div class="wd-boom-fig">' + FX.woundFigure(o.at, o.mood) + '</div>' +
      '<div class="wd-boom-t"><span>' + esc(o.kicker) + '</span><b>' + esc(o.title) + '</b><em>' + esc(o.who) + '</em><p>' + esc(o.text) + '</p></div></div>'};
  }
  FX.woundScene = scene;

  var SHOCK = {
    zero: {title: 'Хиты падают до 0', text: 'Удар забрал последние силы.', at: 'ribs'},
    stable: {title: '0 хитов, стабилен', text: 'Без сознания, но дышит ровно.', at: 'ribs'},
    stun: {title: 'Ошеломлён', text: 'До конца своего следующего хода.', at: 'head', mood: 'stun', gold: 1},
    daze: {title: 'Нет реакций и помеха', text: 'Помеха на атаки и проверки. До конца своего следующего хода.', at: 'face', mood: 'daze', gold: 1},
    noreact: {title: 'Нет реакций', text: 'До конца своего следующего хода.', at: 'ribs', mood: 'bound', gold: 1}};
  // хиты упали до 0 — тяжёлый удар и низкая медь; золотые исходы — удар и кружащая челеста. Удар в записях — на 1,3 с, когда вспыхивает рана
  FX.SCENES.shock = {dur: 5200, read: true, sound: 'shock', build: function (d) {
    var o = SHOCK[d.kind] || SHOCK.noreact, r = scene(Object.assign({kicker: 'Массивный урон', who: d.who || ''}, o));
    r.sound = o.gold ? 'shock-daze' : 'shock';
    return r;
  }};
  var WOUND = {
    'inj-eye': {title: 'Потеря глаза', text: 'Половина мира погасла.', at: 'head'},
    'inj-arm': {title: 'Потеря руки', text: 'Двуручное оружие больше не поднять.', at: 'arm'},
    'inj-leg': {title: 'Потеря ноги', text: 'Дальше только с костылём.', at: 'leg'},
    'inj-limp': {title: 'Хромота', text: 'Каждый шаг теперь отдаётся болью.', at: 'leg'},
    'inj-internal': {title: 'Внутренняя травма', text: 'Боль внутри может остановить в любой миг.', at: 'belly'},
    'inj-ribs': {title: 'Сломанные рёбра', text: 'Каждый вдох через боль.', at: 'ribs'},
    'inj-scar': {title: 'Ужасный шрам', text: 'Это лицо теперь запомнят.', at: 'face'},
    'inj-fester': {title: 'Гноящаяся рана', text: 'Рана не заживает, силы уходят с каждым днём.', at: 'belly'}};
  FX.SCENES.wound = {dur: 5600, read: true, sound: 'wound', build: function (d) {
    return scene(Object.assign({kicker: 'Длительная травма', who: d.who || ''}, WOUND[d.kind] || WOUND['inj-scar']));
  }};
  FX.TUNES.wound = FX.TUNES['shock-daze'] = function (a) { knock(a); };
  // запасной звук, если файл не загрузился: тяжёлый удар и два глухих такта сердца
  FX.TUNES.shock = function (a) { knock(a); };
  function knock(a) {
    FX.noise(a, 0, .2, .4, 420); FX.tone(a, 92, 0, .5, 'sine', .42, 36);
    [.75, 1.0].forEach(function (t) { FX.tone(a, 58, t, .22, 'sine', .3, 40); });
    FX.tone(a, 196, .3, 1.6, 'triangle', .05, 147);
  }
})();
