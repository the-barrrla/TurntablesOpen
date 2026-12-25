/* «Предмет сломан» — короткая сцена телевизора поверх static/fx.js (turntables/breakables.py шлёт tv-smash только о том, что видели все).
   Силуэт в дымке, два удара пускают по нему свет трещин, третий разбивает. Данные: {name, word, mat: семья материала, icon}.
   Стили — static/breakables.css, звуки — stage-smash-* в static/fx-picks.js: удар в записи стоит на миге HIT. */
(function () {
  'use strict';
  var FX = window.FX; if (!FX || !FX.SCENES || !FX.h) return;
  var esc = FX.h.esc, HIT = 1.5, SPRITE = '';
  var TONE = {wood: ['#4a2f1a', '#8a5a30', '#e0a865'], stone: ['#3c3d44', '#72747f', '#c4c7d2'], metal: ['#2c3440', '#5d6b7c', '#b9cbe0'], glass: ['#1c4a5e', '#4f9ab5', '#d6f5ff'], cloth: ['#4c3a22', '#8d7347', '#dcc48f']};
  function sprite() { if (!SPRITE) { var u = document.querySelector('svg use[href*="icons.svg"]'); SPRITE = u ? u.getAttribute('href').split('#')[0] : '/static/icons.svg'; } return SPRITE; }
  function rect(x, y, w, h, r, c) { return '<rect x="' + x + '" y="' + y + '" width="' + w + '" height="' + h + '" rx="' + r + '" fill="' + c + '"/>'; }
  function each(n, f) { var s = ''; for (var i = 0; i < n; i++) s += f(i); return s; }
  function art(d, c) {
    var i = d.icon, wide = 'stroke-linecap="round" fill="none"';
    if (i === 'u-door') return '<path d="M-95 170V-90Q-95 -170 0 -170T95 -90V170Z" fill="' + c[1] + '"/>' + each(4, function (k) { return rect(-59 + k * 38, -170 + (k === 0 || k === 3 ? 34 : 8), 4, 336, 0, c[0]); }) +
      rect(-95, -88, 150, 20, 4, c[0]) + rect(-95, 84, 150, 20, 4, c[0]) + '<circle cx="62" cy="14" r="15" fill="none" stroke="' + c[2] + '" stroke-width="8"/>';
    if (i === 'u-chest') return '<path d="M-150 -20Q-150 -120 -70 -120H70Q150 -120 150 -20Z" fill="' + c[1] + '"/>' + rect(-150, -12, 300, 140, 8, c[1]) + rect(-150, -24, 300, 14, 0, c[0]) + rect(-104, -118, 20, 246, 0, c[0]) + rect(84, -118, 20, 246, 0, c[0]) + rect(-26, -44, 52, 62, 8, c[2]) + rect(-5, -22, 10, 24, 5, c[0]);
    if (i === 'u-window') return rect(-120, -170, 240, 340, 10, c[0]) + each(6, function (k) { return rect(-104 + (k % 2) * 108, -154 + (k >> 1) * 106, 100, 98, 2, k % 3 ? c[1] : c[2]); });
    if (i === 'u-grate') return each(6, function (k) { return rect(-133 + k * 50, -170, 16, 340, 4, c[1]); }) + rect(-150, -110, 300, 16, 4, c[2]) + rect(-150, 90, 300, 16, 4, c[2]);
    if (i === 'u-wall' || i === 'u-tower') return rect(-170, -150, 340, 300, 4, c[0]) + each(5, function (r) { return each(r % 2 ? 4 : 3, function (k) {
      var w = r % 2 && (k === 0 || k === 3) ? 52 : 108, x = r % 2 ? [-166, -108, 6, 114][k] : -166 + k * 113; return rect(x, -146 + r * 59, w, 54, 5, (k + r) % 3 ? c[1] : c[0]) + rect(x, -146 + r * 59, w, 5, 2, c[2]); }); });
    if (i === 'u-swirl') return each(17, function (k) { return '<path d="M-26 ' + (-168 + k * 21) + 'Q0 ' + (-176 + k * 21) + ' 26 ' + (-190 + k * 21) + '" stroke="' + (k % 2 ? c[1] : c[2]) + '" stroke-width="17" ' + wide + '/>'; });
    if (i === 'u-chain') return each(5, function (k) { return k % 2 ? rect(-7, -180 + k * 72, 14, 76, 7, c[2]) : '<rect x="-28" y="' + (-186 + k * 72) + '" width="56" height="88" rx="28" fill="none" stroke="' + c[1] + '" stroke-width="15"/>'; });
    if (i === 'u-user') return rect(-92, 128, 184, 42, 4, c[0]) + rect(-70, 100, 140, 30, 4, c[1]) + '<path d="M-78 100Q-84 -8 -46 -38Q-20 -56 0 -56T46 -38Q84 -8 78 100Z" fill="' + c[1] + '"/><path d="M-30 -50Q0 40 34 100H10Q-24 30 -46 -38Z" fill="' + c[0] + '"/><circle cx="0" cy="-102" r="46" fill="' + c[2] + '"/>' + rect(-20, -70, 40, 24, 0, c[2]);
    return '<g color="' + c[2] + '"><use href="' + sprite() + '#' + esc(i || 'u-chest') + '" x="-160" y="-160" width="320" height="320"/></g>';
  }
  function shards(cloth) {             // осколки: лучи от места удара и одно кольцо; ткань рвётся надвое
    if (cloth) return [{p: '-300,-300 300,-300 300,-40 0,10 -300,-20', x: 14, y: -90, r: -7, cx: 0, cy: -100}, {p: '-300,-20 0,10 300,-40 300,300 -300,300', x: -24, y: 330, r: 16, cx: 0, cy: 100}];
    var N = 9, out = [], a = [], q = [];
    for (var i = 0; i < N; i++) { a.push((i + Math.sin(i * 5.3) * .28) / N * Math.PI * 2); q.push(62 + 26 * Math.sin(i * 3.7)); }
    function pt(k, r) { return [Math.cos(a[k % N]) * r, Math.sin(a[k % N]) * r]; }
    for (i = 0; i < N; i++) {
      var j = (i + 1) % N, A = pt(i, q[i]), B = pt(j, q[j]), C = pt(j, 420), D = pt(i, 420), m = Math.atan2(A[1] + B[1], A[0] + B[0]);
      out.push({p: '0,0 ' + A + ' ' + B, cx: (A[0] + B[0]) / 3, cy: (A[1] + B[1]) / 3, x: Math.cos(m) * 210, y: Math.sin(m) * 130 + 330, r: 120 * (i % 2 ? 1 : -1)});
      out.push({p: A + ' ' + B + ' ' + C + ' ' + D, cx: Math.cos(m) * 130, cy: Math.sin(m) * 130, x: Math.cos(m) * 260, y: Math.sin(m) * 120 + 300, r: 60 * (i % 2 ? -1 : 1)});
    }
    return out;
  }
  FX.SCENES.smash = {dur: 4400, build: function (d) {
    var mat = TONE[d.mat] ? d.mat : 'wood', c = TONE[mat], cloth = mat === 'cloth', S = shards(cloth);
    var body = art(d, c), rnd = FX.h.rnd;
    var svg = '<svg class="bks-art" viewBox="-300 -230 600 460" aria-hidden="true"><defs>' + S.map(function (s, i) { return '<clipPath id="bks-c' + i + '"><polygon points="' + s.p + '"/></clipPath>'; }).join('') + '<g id="bks-b">' + body + '</g></defs>' +
      '<g class="bks-in"><use class="bks-whole" href="#bks-b"/>' + S.map(function (s, i) {
        return '<g class="bks-sh" style="--x:' + s.x.toFixed(0) + 'px;--y:' + s.y.toFixed(0) + 'px;--r:' + s.r + 'deg;transform-origin:' + s.cx.toFixed(0) + 'px ' + s.cy.toFixed(0) + 'px"><g clip-path="url(#bks-c' + i + ')"><use href="#bks-b"/></g></g>'; }).join('') +
      (cloth ? '<path class="bks-cr b" pathLength="1" d="M-46 -4L-14 8L10 2L46 -8"/>' : '<path class="bks-cr" pathLength="1" d="M0 0L-34 -38L-28 -80L-66 -122M0 0L40 -26L62 -70"/><path class="bks-cr b" pathLength="1" d="M0 0L-44 34L-40 88L-74 126M0 0L30 44L22 96L52 140M0 0L52 6L84 34"/>') + '</g></svg>';
    var dust = cloth ? '' : FX.h.times(26, function () { return '<i class="bks-dust" style="--dx:' + rnd(-34, 34).toFixed(1) + 'vw;--dy:' + rnd(-20, 24).toFixed(1) + 'vh;--s:' + rnd(.5, 1.8).toFixed(2) + 'vw;--d:' + rnd(0, .16).toFixed(2) + 's"></i>'; });
    return {cls: 'fxs-smash m-' + mat, style: '--hit:' + HIT + 's;--lit:' + c[2], sound: 'stage-smash-' + mat,
      html: '<div class="fxs-bg"></div><div class="fxs-center">' + '<div class="bks-stage">' + svg + dust + '<i class="bks-flash"></i></div><div class="fxs-title">' + esc(d.name || '') + '</div><div class="fxs-sub">' + esc(d.word || '') + '</div></div>'};
  }};
})();
