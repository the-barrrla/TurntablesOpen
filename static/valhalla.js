/* Сцена «Воины Валгаллы» (turntables/boon_band.py): трубит рог, за туманом встаёт золотой свет, и из него тремя волнами выходят
   воины — ровно столько, сколько выпало. У хозяина дара (mine) своя: они крупнее и ближе, и под названием сказано, что ходит ими он.
   Миги волн общие со звуком: static/sounds/valhalla.mp3, docs/proposals/sounds-ai/tools/eleven_band.py. */
(function () {
  'use strict';
  var FX = window.FX; if (!FX || !FX.SCENES || !FX.h) return;
  var H = FX.h, WAVES = [1.3, 2, 2.7];
  function esc(s) { return String(s === null || s === undefined ? '' : s).replace(/[&<>"']/g, function (m) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[m]; }); }
  // три фигуры: шлем с наносником и меховой ворот, длинные волосы и борода, крылатый шлем. b — тело, r — золотой край света
  var CAPE = 'M54 40H76C84 50 104 52 112 66C118 80 120 104 122 128L128 200H2L8 128C10 104 12 80 18 66C26 52 46 50 54 40Z', FUR = 'M52 40H78C86 46 92 47 98 50L104 49L107 55L114 57L114 64L120 70L118 78C121 96 121 112 122 130L126 200H4L8 130C9 112 9 96 12 78L10 70L16 64L16 57L23 55L26 49L32 50C38 47 44 46 52 40Z',
    HELM = 'M51 24C51 12 57 5 65 5C73 5 79 12 79 24L78 32C77 40 71 46 65 48C59 46 53 40 52 32Z', DOME = 'M51 25C51 12 57 5 65 5C73 5 79 12 79 25M51 25H79M65 25V35';
  var MEN = [
    [CAPE + HELM + 'M26 62L32 50L39 55L46 44L54 50L65 42L76 50L84 44L91 55L98 50L104 62L65 76Z', DOME + 'M8 128C10 104 12 80 18 66L26 58L32 50L39 55L46 44M122 128C120 104 118 80 112 66L104 58L98 50L91 55L84 44'],
    [FUR + 'M50 22C50 10 57 5 65 5C73 5 80 10 80 22L84 50L74 46L69 62L65 72L61 62L56 46L46 50Z', 'M46 50L50 22C50 10 57 5 65 5C73 5 80 10 80 22L84 50M52 23C58 20 72 20 78 23M61 60L65 72L69 60M8 130C9 112 9 96 12 78L10 70L16 64L16 57L23 55L26 49L32 50M122 130C121 112 121 96 118 78L120 70L114 64L114 57L107 55L104 49L98 50'],
    [CAPE + HELM + 'M52 26C40 24 32 14 31 -2C36 5 41 5 43 7C45 11 50 12 54 14ZM78 26C90 24 98 14 99 -2C94 5 89 5 87 7C85 11 80 12 76 14Z', DOME + 'M52 26C40 24 32 14 31 -2C36 5 41 5 43 7C45 11 50 12 54 14M78 26C90 24 98 14 99 -2C94 5 89 5 87 7C85 11 80 12 76 14M8 128C10 104 12 80 18 66C26 52 40 52 50 44M122 128C120 104 118 80 112 66C104 52 90 52 80 44']
  ];
  function man(i, look) {
    var m = MEN[i % 3];
    return '<svg viewBox="0 -6 130 206" aria-hidden="true"><g' + (i % 2 ? ' transform="matrix(-1 0 0 1 130 0)"' : '') + '><path class="b" d="' + m[0] + '"/><path class="r" d="' + m[1] + '"/><circle class="s" cx="33" cy="122" r="27"/><circle class="s" cx="33" cy="122" r="6.5"/><path class="r" d="M33 95V115.5M33 128.5V149M6 122H26.5M39.5 122H60"/></g>' +
      (look ? '<g class="e"><ellipse cx="59.5" cy="30.5" rx="2.6" ry="1.4"/><ellipse cx="70.5" cy="30.5" rx="2.6" ry="1.4"/></g>' : '') + '</svg>';
  }
  /* строй в два ряда: задние стоят в просветах передних. Числа — места от середины, в шагах */
  var ROWS = {1: [[0], []], 2: [[-.5, .5], []], 3: [[0, -1, 1], []], 4: [[-.5, .5, -1.5, 1.5], []], 5: [[0, -1, 1], [-.5, .5]], 6: [[-.5, .5, -1.5, 1.5], [-1, 1]], 7: [[0, -1, 1], [-.5, .5, -1.5, 1.5]],
    8: [[-.5, .5, -1.5, 1.5], [-1, 1, -2, 2]], 9: [[0, -1, 1, -2, 2], [-.5, .5, -1.5, 1.5]], 10: [[-.5, .5, -1.5, 1.5, -2.5, 2.5], [-1, 1, -2, 2]]};
  function line(n) {
    var r = ROWS[n], wide = Math.max.apply(null, r[0].concat(r[1])), u = Math.min(23, 41 / Math.max(wide, 1)), out = [];
    r.forEach(function (row, back) { row.forEach(function (x) { var o = Math.abs(x); out.push({x: 50 + x * u, y: (back ? 17 : 0) + o * 2.4, h: (back ? 74 : 82) - o * 3, z: (back ? 8 : 18) - Math.round(o * 2)}); }); });
    out.forEach(function (p, k) { p.at = WAVES[k < Math.ceil(n * .28) ? 0 : k < Math.ceil(n * .62) ? 1 : 2] + (k % 3) * .1; });
    return out;
  }
  FX.SCENES.valhalla = {dur: 6800, sound: 'valhalla', build: function (d) {
    var n = Math.max(1, Math.min(10, +d.n || 7)), mine = !!d.mine, men = '';
    line(n).forEach(function (p, k) { men += '<span class="vh-man" style="--x:' + p.x.toFixed(1) + '%;--y:' + p.y.toFixed(1) + '%;--h:' + p.h.toFixed(1) + '%;--z:' + p.z + ';--at:' + p.at.toFixed(2) + 's">' + man(k, mine) + '</span>'; });
    var fog = [[14, 34, .5, 9, 6], [0, 34, .5, 19, -8], [-10, 34, .7, 25, 10]].map(function (f) { return '<i class="vh-fog" style="--b:' + f[0] + '%;--h:' + f[1] + '%;--o:' + f[2] + ';--z:' + f[3] + ';--w:' + f[4] + '%"></i>'; }).join('');
    return {cls: 'fxs-valhalla' + (mine ? ' is-mine' : ''), html: '<div class="vh-light"></div>' + H.times(9, function (i) { return '<i class="vh-ray" style="--a:' + (i * 15 - 60) + 'deg;--d:' + (i % 4 * .22).toFixed(2) + 's"></i>'; }) +
      '<div class="vh-host">' + men + fog + '</div>' +
      H.times(26, function () { return '<i class="fx-p vh-spark" style="left:' + H.rnd(6, 94).toFixed(1) + '%;top:' + H.rnd(35, 88).toFixed(1) + '%;--s:' + H.rnd(.14, .4).toFixed(2) + 'em;--dy:-' + H.rnd(4, 12).toFixed(1) + 'em;--d:' + H.rnd(.6, 3.2).toFixed(2) + 's"></i>'; }) +
      '<div class="fxs-center vh-words"><div class="vh-who">' + (mine ? 'Ваш зов услышан' : esc(d.who || '')) + '</div><div class="fxs-title">Воины Валгаллы</div><div class="fxs-sub">Пришли на зов: ' + n + (mine ? '. <span>Ходите ими вы</span>' : '') + '</div></div>'};
  }};
})();
