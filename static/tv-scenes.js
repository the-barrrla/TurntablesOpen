/* Сюжетная заставка телевизора. Показывается позади экрана перерыва (.brk-tv, static/break.js) и заставки
   простоя (#tv-idle, static/tv.js). Два набора: восемь сюжетов на холсте (static/scene-kit.js и scenes-savers.js) — по одному или
   все по очереди, случайно, — и три прежние ночные сцены, летом и зимой; при выборе «Костёр» файл ничего не делает.
   Прежние сцены: силуэты — SVG, живые слои (звёзды, дым, светлячки, туман, снег) — на холсте. Оформление — tv-scenes.css.
     TVScenes.set(mode)      — 'mix' (сменяются) | id сюжета | 'scenes' | 'winter' | '' или 'fire' (костёр); приходит с пульта вместе со стилем экрана
     TVScenes.want(who, on)  — кому сейчас нужен фон: 'brk' (перерыв) или 'idle' (простой)
   «Меньше движения» (настройка устройства или класс .fx-reduced): одна неподвижная сцена. */
(function () {
  'use strict';
  var doc = document, NS = 'http://www.w3.org/2000/svg';
  var HOLD = 24, FADE = 4, FPS = 30;          // сцена держится 24 с, растворение 4 с; холст рисуется не чаще 30 раз в секунду
  var MARKUP = "      <section class=\"tvs-scene s-knight\"><div class=\"tvs-cam\"><canvas class=\"back\" width=\"1280\" height=\"720\"></canvas><svg viewBox=\"0 0 1920 1080\" preserveAspectRatio=\"xMidYMid slice\" aria-hidden=\"true\"><defs><linearGradient id=\"tvs-kw\" x1=\"0\" y1=\"0\" x2=\"0\" y2=\"1\"><stop offset=\"0\" style=\"stop-color:var(--water1)\"/><stop offset=\"1\" style=\"stop-color:var(--water2)\"/></linearGradient></defs><path class=\"f-far\" d=\"M0 640 L170 560 L300 612 L470 520 L640 602 L820 540 L1000 612 L1200 566 L1420 620 L1920 560 V720 H0Z\"/><rect x=\"0\" y=\"660\" width=\"1920\" height=\"300\" fill=\"url(#tvs-kw)\"/><g class=\"shim\" data-shim=\"0,680,1920,250,46\"></g><path class=\"f-mid\" d=\"M1300 720 L1400 590 L1470 520 L1540 450 L1600 430 L1700 400 L1920 380 V760 H1300Z\"/><g data-pines=\"0,1320,668,34,84,26\" class=\"f-sil\"></g><g class=\"f-sil\"><path d=\"M1560 450 V330 h18 v-16 h14 v16 h18 v-16 h14 v16 h18 V450Z\"/><path d=\"M1650 420 V230 h70 V420Z\"/><path d=\"M1640 232 L1685 130 L1730 232Z\"/><path d=\"M1740 410 V290 h52 V410Z\"/><path d=\"M1732 292 L1766 216 L1800 292Z\"/><path d=\"M1810 400 V330 h18 v-14 h14 v14 h18 v-14 h14 v14 h18 V400Z\"/></g><g class=\"wins\"><rect class=\"win\" x=\"1676\" y=\"270\" width=\"12\" height=\"22\"/><rect class=\"win b\" x=\"1760\" y=\"320\" width=\"10\" height=\"18\"/><rect class=\"win c\" x=\"1590\" y=\"372\" width=\"10\" height=\"16\"/></g><path class=\"rim\" stroke-width=\"2.5\" opacity=\".55\" d=\"M1640 232 L1685 130 M1732 292 L1766 216 M1650 232 V420 M1560 330 V450\"/><path class=\"f-snow winter-only\" d=\"M1640 232 L1685 130 L1700 164 L1668 232Z M1732 292 L1766 216 L1778 244 L1754 292Z\" opacity=\".9\"/><path class=\"f-ground\" d=\"M0 800 C220 760 460 810 660 870 C840 925 930 1010 990 1080 H0Z\"/><path class=\"rim\" stroke-width=\"3\" opacity=\".5\" d=\"M0 800 C220 760 460 810 660 870 C840 925 930 1010 990 1080\"/><path class=\"snowline winter-only\" stroke-width=\"14\" d=\"M0 804 C220 764 460 814 660 874 C840 929 930 1014 990 1084\"/><g transform=\"translate(330 640) scale(1.45)\"><path class=\"f-sil\" d=\"M-78 230 C-92 140 -70 60 -44 26 L44 26 C70 60 92 140 84 230 Z\"/><ellipse class=\"f-sil\" cx=\"-56\" cy=\"38\" rx=\"40\" ry=\"29\"/><ellipse class=\"f-sil\" cx=\"56\" cy=\"38\" rx=\"40\" ry=\"29\"/><path class=\"f-sil\" d=\"M-26 -8 H26 L34 30 H-34Z\"/><path class=\"f-sil\" d=\"M-35 2 C-40 -52 -22 -82 0 -82 C22 -82 40 -52 35 2 Z\"/><path class=\"rim\" stroke-width=\"3\" d=\"M6 -80 C24 -74 36 -48 34 -6 M30 22 C62 10 92 22 95 44 M70 70 C82 120 86 170 84 226\"/><path class=\"rim\" stroke-width=\"2\" opacity=\".5\" d=\"M-2 -82 V-30 M-90 46 C-92 26 -72 10 -40 14\"/><path class=\"snowline winter-only\" stroke-width=\"7\" d=\"M-84 22 C-66 8 -40 8 -24 16 M24 16 C44 6 76 12 90 28 M-22 -72 C-8 -86 12 -86 24 -72\"/><path class=\"s-sil\" stroke-width=\"11\" d=\"M150 70 V250\"/><path class=\"s-sil\" stroke-width=\"12\" d=\"M118 112 H182\"/><circle class=\"f-sil\" cx=\"150\" cy=\"62\" r=\"10\"/><path class=\"rim\" stroke-width=\"2.5\" d=\"M154 120 V236 M124 107 H180\"/></g></svg><canvas class=\"front\" width=\"1280\" height=\"720\"></canvas></div></section><section class=\"tvs-scene s-village\"><div class=\"tvs-cam\"><canvas class=\"back\" width=\"1280\" height=\"720\"></canvas><svg viewBox=\"0 0 1920 1080\" preserveAspectRatio=\"xMidYMid slice\" aria-hidden=\"true\"><defs><radialGradient id=\"tvs-vg\"><stop offset=\"0\" style=\"stop-color:var(--mooncol);stop-opacity:.55\"/><stop offset=\".45\" style=\"stop-color:var(--mooncol);stop-opacity:.16\"/><stop offset=\"1\" style=\"stop-color:var(--mooncol);stop-opacity:0\"/></radialGradient><radialGradient id=\"tvs-vm\" cx=\".38\" cy=\".36\"><stop offset=\"0\" style=\"stop-color:var(--mooncol)\"/><stop offset=\"1\" style=\"stop-color:var(--rimc)\"/></radialGradient></defs><circle class=\"halo\" cx=\"1540\" cy=\"250\" r=\"420\" fill=\"url(#tvs-vg)\"/><circle cx=\"1540\" cy=\"250\" r=\"150\" fill=\"url(#tvs-vm)\"/><g class=\"f-mid\" opacity=\".22\"><circle cx=\"1490\" cy=\"210\" r=\"30\"/><circle cx=\"1590\" cy=\"300\" r=\"42\"/><circle cx=\"1600\" cy=\"190\" r=\"18\"/><circle cx=\"1500\" cy=\"320\" r=\"16\"/><circle cx=\"1450\" cy=\"270\" r=\"10\"/></g><path class=\"f-far\" d=\"M0 720 C200 640 420 700 640 660 C860 620 1050 700 1280 650 C1500 600 1700 680 1920 630 V860 H0Z\"/><g id=\"tvs-vfar\"></g><path class=\"f-ground\" d=\"M0 820 C300 770 700 805 960 795 C1300 782 1600 765 1920 805 V1080 H0Z\"/><path class=\"f-road\" opacity=\".85\" d=\"M820 1080 C880 980 1060 900 985 842 C955 818 990 800 1000 795 H1046 C1060 804 1026 818 1066 850 C1190 940 1150 1010 1210 1080Z\"/><g id=\"tvs-vhouses\"></g><path class=\"rim\" stroke-width=\"3\" opacity=\".35\" d=\"M0 820 C300 770 700 805 960 795 C1300 782 1600 765 1920 805\"/><path class=\"snowline winter-only\" stroke-width=\"10\" opacity=\".9\" d=\"M0 822 C300 772 700 807 960 797 C1300 784 1600 767 1920 807\"/><g class=\"s-sil\"><path stroke-width=\"48\" d=\"M130 1090 C150 920 205 810 190 650\"/><path stroke-width=\"22\" d=\"M186 770 C120 706 92 644 38 604\"/><path stroke-width=\"18\" d=\"M190 690 C252 628 302 604 362 544\"/><path stroke-width=\"15\" d=\"M188 660 C170 588 182 524 140 462\"/><path stroke-width=\"9\" d=\"M300 602 C322 562 312 532 334 498\"/><path stroke-width=\"9\" d=\"M92 646 C60 612 72 574 40 540\"/><path stroke-width=\"8\" d=\"M170 524 C202 484 192 452 224 420\"/><path stroke-width=\"6\" d=\"M150 480 C120 450 124 420 100 396\"/></g><path class=\"rim\" stroke-width=\"3\" opacity=\".5\" d=\"M212 660 C214 720 196 800 176 880 M196 690 C252 628 302 604 362 544\"/><path class=\"snowline winter-only\" stroke-width=\"7\" d=\"M186 762 C120 698 92 636 38 596 M194 682 C252 620 302 596 362 536\"/></svg><canvas class=\"front\" width=\"1280\" height=\"720\"></canvas></div></section><section class=\"tvs-scene s-ferry\"><div class=\"tvs-cam\"><canvas class=\"back\" width=\"1280\" height=\"720\"></canvas><svg viewBox=\"0 0 1920 1080\" preserveAspectRatio=\"xMidYMid slice\" aria-hidden=\"true\"><defs><linearGradient id=\"tvs-fw\" x1=\"0\" y1=\"0\" x2=\"0\" y2=\"1\"><stop offset=\"0\" style=\"stop-color:var(--water1)\"/><stop offset=\"1\" style=\"stop-color:var(--water2)\"/></linearGradient><radialGradient id=\"tvs-fm\"><stop offset=\"0\" style=\"stop-color:var(--mooncol);stop-opacity:.6\"/><stop offset=\".3\" style=\"stop-color:var(--mooncol);stop-opacity:.2\"/><stop offset=\"1\" style=\"stop-color:var(--mooncol);stop-opacity:0\"/></radialGradient><radialGradient id=\"tvs-fl\"><stop offset=\"0\" style=\"stop-color:var(--lantern2);stop-opacity:.95\"/><stop offset=\".18\" style=\"stop-color:var(--lantern);stop-opacity:.7\"/><stop offset=\".5\" style=\"stop-color:var(--lantern);stop-opacity:.24\"/><stop offset=\"1\" style=\"stop-color:var(--lantern);stop-opacity:0\"/></radialGradient></defs><circle cx=\"400\" cy=\"230\" r=\"330\" fill=\"url(#tvs-fm)\"/><circle cx=\"400\" cy=\"230\" r=\"84\" style=\"fill:var(--mooncol)\" opacity=\".8\"/><g id=\"tvs-fruins\"></g><rect x=\"0\" y=\"600\" width=\"1920\" height=\"480\" fill=\"url(#tvs-fw)\"/><g class=\"shim\" data-shim=\"0,620,1920,430,60\"></g><g class=\"f-snow winter-only\" opacity=\".75\"><ellipse cx=\"300\" cy=\"760\" rx=\"150\" ry=\"14\"/><ellipse cx=\"760\" cy=\"900\" rx=\"200\" ry=\"18\"/><ellipse cx=\"1640\" cy=\"720\" rx=\"120\" ry=\"11\"/><ellipse cx=\"180\" cy=\"1000\" rx=\"170\" ry=\"16\"/></g><ellipse class=\"refl\" cx=\"1602\" cy=\"975\" rx=\"16\" ry=\"90\" style=\"fill:var(--lantern)\"/><g class=\"bob\"><g transform=\"translate(250 -30)\"><path class=\"f-sil\" d=\"M960 842 C1080 900 1420 902 1560 806 C1585 790 1600 768 1592 750 C1620 770 1610 810 1580 836 C1450 946 1100 950 990 880 Z\"/><path class=\"rim\" stroke-width=\"3\" opacity=\".6\" d=\"M960 842 C1080 900 1420 902 1560 806 C1585 790 1600 768 1592 750\"/><path class=\"f-sil\" d=\"M1230 548 C1192 552 1180 600 1186 634 C1152 700 1140 800 1146 872 L1316 872 C1316 790 1296 692 1272 634 C1278 596 1268 550 1230 548Z\"/><path class=\"rim\" stroke-width=\"3\" opacity=\".8\" d=\"M1240 550 C1268 556 1276 598 1272 634 C1296 692 1314 780 1316 860\"/><path class=\"snowline winter-only\" stroke-width=\"6\" d=\"M1206 556 C1222 546 1246 546 1260 560\"/><path class=\"s-sil\" stroke-width=\"10\" d=\"M1396 872 L1402 566 C1402 520 1366 504 1346 520 C1330 534 1336 558 1352 560\"/><path class=\"s-sil\" stroke-width=\"3\" d=\"M1352 560 V584\"/><circle class=\"halo\" cx=\"1352\" cy=\"606\" r=\"260\" fill=\"url(#tvs-fl)\"/><rect class=\"f-sil\" x=\"1338\" y=\"582\" width=\"28\" height=\"6\" rx=\"2\"/><rect class=\"f-sil\" x=\"1338\" y=\"626\" width=\"28\" height=\"6\" rx=\"2\"/><rect x=\"1342\" y=\"588\" width=\"20\" height=\"38\" rx=\"6\" style=\"fill:var(--lantern2);filter:drop-shadow(0 0 10px var(--lantern))\"/><path class=\"s-sil\" stroke-width=\"2.5\" d=\"M1342 588 V626 M1362 588 V626\"/></g></g></svg><canvas class=\"front\" width=\"1280\" height=\"720\"></canvas></div></section>";

  var mode = '', wants = {}, host = null, scenes = [], emitters = [], built = false, active = false;
  var seed = 7; function rnd() { seed = (seed * 16807) % 2147483647; return (seed - 1) / 2147483646; }
  function R(a, b) { return a + rnd() * (b - a); }
  function el(tag, attrs, parent) { var e = doc.createElementNS(NS, tag); for (var k in attrs) e.setAttribute(k, attrs[k]); if (parent) parent.appendChild(e); return e; }
  var sysRM = window.matchMedia ? matchMedia('(prefers-reduced-motion: reduce)') : {matches: false};
  function reduced() { return sysRM.matches || doc.documentElement.classList.contains('fx-reduced'); }

  /* ---------- достраиваем повторяющиеся части сцен ---------- */
  function house(g, x, w, h, roof, base, far) {                               // дом: стена, крыша, труба, окна, снег, гирлянда
    el('rect', {x: x, y: base - h, width: w, height: h, 'class': far ? 'f-far' : 'f-wall'}, g);
    var ax = x + w / 2, ay = base - h - roof, ov = w * .12;
    if (!far) { var cx = x + w * .22, cy = base - h - roof * .5; el('rect', {x: cx, y: cy - 26, width: 16, height: 50, 'class': 'f-sil'}, g); emitters.push([cx + 8, cy - 30]); }
    el('path', {d: 'M' + (x - ov) + ' ' + (base - h) + 'L' + ax + ' ' + ay + 'L' + (x + w + ov) + ' ' + (base - h) + 'Z', 'class': far ? 'f-mid' : 'f-sil'}, g);
    el('path', {d: 'M' + ax + ' ' + ay + 'L' + (x + w + ov) + ' ' + (base - h), 'class': 'rim', 'stroke-width': far ? 2 : 3, opacity: .6}, g);
    el('path', {d: 'M' + (x - ov) + ' ' + (base - h - 3) + 'L' + ax + ' ' + (ay - 2) + 'L' + (x + w + ov) + ' ' + (base - h - 3), 'class': 'snowline winter-only', 'stroke-width': far ? 5 : 9}, g);
    var wg = el('g', {'class': 'wins'}, g), n = far ? 1 : Math.max(1, Math.round(w / 60)), cls = ['', ' b', ' c'];
    for (var i = 0; i < n; i++) { var ww = far ? 10 : 18, wx = x + w * (i + 1) / (n + 1) - ww / 2; el('rect', {x: wx, y: base - h * .62, width: ww, height: far ? 14 : 24, rx: 2, 'class': 'win' + cls[Math.floor(R(0, 3))]}, wg); }
    if (!far) { var gl = el('g', {'class': 'garland winter-only'}, g); for (var k = 0; k <= 6; k++) el('circle', {cx: x + w * k / 6, cy: base - h + 8 + Math.sin(k / 6 * Math.PI) * 8, r: 4}, gl); }
  }
  function arch(fr, x, w, h, cls) {                                           // арка руин
    var c = w * .2, r = (w - 2 * c) / 2, sy = 600 - h * .5;
    el('path', {d: 'M' + x + ' 604V' + (600 - h) + 'L' + (x + w * .3) + ' ' + (600 - h - 14) + 'L' + (x + w * .55) + ' ' + (600 - h + 10) + 'L' + (x + w) + ' ' + (600 - h - 6) + 'V604H' + (x + w - c) + 'V' + sy + 'A' + r + ' ' + r + ' 0 0 0 ' + (x + c) + ' ' + sy + 'V604Z', 'class': cls}, fr);
    el('path', {d: 'M' + (x + w) + ' ' + (600 - h - 6) + 'V600', 'class': 'rim', 'stroke-width': 2.5, opacity: .35}, fr);
  }
  function makeHost(id) {
    var h = doc.getElementById(id);
    if (!h) { h = doc.createElement('div'); h.id = id; h.hidden = true; h.setAttribute('aria-hidden', 'true'); doc.body.appendChild(h); }
    h.className = 'tvs'; return h;
  }
  function construct() {
    host = makeHost('tv-scenes');
    host.innerHTML = MARKUP + '<div class="tvs-veil"></div>';
    seed = 7;
    host.querySelectorAll('[data-pines]').forEach(function (g) {                // ёлки вдоль берега
      var p = g.dataset.pines.split(',').map(Number), d = '', x = p[0];
      while (x < p[1]) { var h = R(p[3], p[4]), w = p[5] * R(.8, 1.3); d += 'M' + x + ' ' + (p[2] + 6) + 'L' + (x + w / 2) + ' ' + (p[2] - h) + 'L' + (x + w) + ' ' + (p[2] + 6) + 'Z'; x += w * .72; }
      el('path', {d: d}, g);
    });
    host.querySelectorAll('[data-shim]').forEach(function (g) {                 // блики на воде
      var p = g.dataset.shim.split(',').map(Number);
      for (var i = 0; i < p[4]; i++) { var y = R(0, 1), w = 30 + y * 130 * R(.5, 1);
        el('rect', {x: p[0] + R(0, p[2] - w), y: p[1] + y * p[3], width: w, height: 2 + y * 3, rx: 2, style: 'animation-delay:-' + R(0, 4).toFixed(2) + 's;animation-duration:' + R(3, 6).toFixed(2) + 's'}, g); }
    });
    var vfar = doc.getElementById('tvs-vfar'), vh = doc.getElementById('tvs-vhouses');
    [[820, 90, 56, 70], [930, 78, 50, 62], [1180, 86, 54, 66], [1600, 96, 60, 74], [1730, 80, 50, 60]].forEach(function (a) { house(vfar, a[0], a[1], a[2], a[3], 790, true); });
    el('rect', {x: 388, y: 500, width: 92, height: 310, 'class': 'f-wall'}, vh); el('path', {d: 'M374 502 L434 380 L494 502Z', 'class': 'f-sil'}, vh);   // башня слева
    el('path', {d: 'M434 380 L494 502 M480 502 V800', 'class': 'rim', 'stroke-width': 3, opacity: .55}, vh);
    el('path', {d: 'M374 499 L434 377 L494 499', 'class': 'snowline winter-only', 'stroke-width': 9}, vh);
    var tw = el('g', {'class': 'wins'}, vh); el('rect', {x: 424, y: 560, width: 18, height: 30, rx: 9, 'class': 'win b'}, tw); el('rect', {x: 424, y: 680, width: 18, height: 30, rx: 9, 'class': 'win c'}, tw);
    [[560, 150, 112, 120], [730, 124, 92, 100], [1090, 172, 122, 140], [1292, 132, 96, 110], [1452, 112, 82, 92]].forEach(function (a) { house(vh, a[0], a[1], a[2], a[3], 800, false); });
    var fr = doc.getElementById('tvs-fruins');
    arch(fr, 140, 230, 250, 'f-far'); arch(fr, 470, 150, 180, 'f-far'); arch(fr, 1420, 150, 170, 'f-far'); arch(fr, 1700, 200, 230, 'f-far');
    arch(fr, 640, 270, 340, 'f-mid'); arch(fr, 1100, 210, 270, 'f-mid');
    el('path', {d: 'M960 604V470l14 -10 16 8v136Z M1040 604V520l18 6 12 -8v86Z M60 604V500l20 -8 14 10v102Z', 'class': 'f-mid'}, fr);
    scenes = [].slice.call(host.querySelectorAll('.tvs-scene')).map(function (node, i) {
      return {node: node, ctx: {back: node.querySelector('canvas.back').getContext('2d'), front: node.querySelector('canvas.front').getContext('2d')}, fx: [], plan: PLAN[i], hideAt: 0};
    });
    built = true;
  }

  /* ---------- живые слои на холсте: звёзды, полосы, дым, светлячки, туман, снег ---------- */
  var K = 1280 / 1920;
  function css(node, name) { return getComputedStyle(node).getPropertyValue(name).trim(); }
  function sprite(color) {                                                   // мягкое светящееся пятно нужного цвета
    var c = doc.createElement('canvas'); c.width = c.height = 64; var x = c.getContext('2d');
    x.fillStyle = color; x.fillRect(0, 0, 64, 64); x.globalCompositeOperation = 'destination-in';
    var g = x.createRadialGradient(32, 32, 0, 32, 32, 32); g.addColorStop(0, 'rgba(0,0,0,1)'); g.addColorStop(.35, 'rgba(0,0,0,.45)'); g.addColorStop(1, 'rgba(0,0,0,0)');
    x.fillStyle = g; x.fillRect(0, 0, 64, 64); return c;
  }
  function blob(ctx, sp, x, y, r, a) { if (a <= 0) return; ctx.globalAlpha = Math.min(1, a); ctx.drawImage(sp, x - r, y - r, r * 2, r * 2); }
  var MAKE = {
    stars: function (o) { var a = []; for (var i = 0; i < o.n; i++) a.push({x: R(0, 1920), y: R(0, o.ymax), r: R(.8, 2.2), p: R(0, 6.3), s: R(.4, 1.6)}); return a; },
    streaks: function (o) { var a = []; for (var i = 0; i < o.n; i++) a.push({x: R(-200, 2100), y: R(-60, o.ymax), l: R(30, 120), v: R(14, 46), w: R(1, 2.6), a: R(.35, .95)}); return a; },
    comets: function () { return [{t: 3}]; },
    smoke: function () { return []; },
    flies: function (o) { var a = []; for (var i = 0; i < o.n; i++) a.push({x: R(o.x0, o.x1), y: R(o.y0, o.y1), p: R(0, 6.3), s: R(.3, .9), r: R(5, 10)}); return a; },
    mist: function (o) { var a = []; for (var i = 0; i < o.n; i++) a.push({x: R(-300, 1900), y: o.y + R(-60, 90), r: R(220, 420), v: R(5, 14), a: R(.05, .11)}); return a; },
    snow: function (o) { var a = []; for (var i = 0; i < o.n; i++) a.push({x: R(0, 1920), y: R(0, 1080), r: R(1.5, 4.5), v: R(28, 80), p: R(0, 6.3)}); return a; }
  };
  var STEP = {
    stars: function (f, ctx, t) { ctx.fillStyle = f.col; f.parts.forEach(function (s) { ctx.globalAlpha = .45 + .45 * Math.sin(t * s.s + s.p); ctx.beginPath(); ctx.arc(s.x, s.y, s.r, 0, 6.3); ctx.fill(); }); },
    streaks: function (f, ctx, t, dt) { ctx.strokeStyle = f.col; ctx.lineCap = 'round';
      f.parts.forEach(function (s) { s.x -= s.v * dt; s.y += s.v * .32 * dt; if (s.x < -220 || s.y > f.o.ymax + 30) { s.x = R(400, 2200); s.y = R(-80, f.o.ymax * .6); }
        var fade = Math.min(1, Math.max(0, (f.o.ymax + 20 - s.y) / 90));
        ctx.lineWidth = s.w; ctx.globalAlpha = s.a * .35 * fade; ctx.beginPath(); ctx.moveTo(s.x, s.y); ctx.lineTo(s.x + s.l, s.y - s.l * .32); ctx.stroke();
        ctx.globalAlpha = s.a * fade; ctx.beginPath(); ctx.moveTo(s.x, s.y); ctx.lineTo(s.x + s.l * .3, s.y - s.l * .096); ctx.stroke(); }); },
    comets: function (f, ctx, t, dt) { var c = f.parts[0]; c.t -= dt;
      if (c.t <= 0 && !c.on) { c.on = 1; c.x = R(200, 1300); c.y = R(40, 260); c.life = 0; }
      if (c.on) { c.life += dt; c.x -= 330 * dt; c.y += 120 * dt; var a = Math.sin(Math.min(1, c.life / 2.2) * Math.PI);
        ctx.strokeStyle = f.col; ctx.lineCap = 'round'; ctx.lineWidth = 5; ctx.globalAlpha = a * .8; ctx.beginPath(); ctx.moveTo(c.x, c.y); ctx.lineTo(c.x + 150, c.y - 55); ctx.stroke();
        ctx.lineWidth = 12; ctx.globalAlpha = a * .25; ctx.beginPath(); ctx.moveTo(c.x, c.y); ctx.lineTo(c.x + 260, c.y - 95); ctx.stroke();
        if (c.life > 2.2) { c.on = 0; c.t = R(5, 10); } } },
    smoke: function (f, ctx, t, dt) { f.acc = (f.acc || 0) + dt;
      while (f.acc > .28) { f.acc -= .28; var e = emitters[Math.floor(R(0, emitters.length))]; f.parts.push({x: e[0], y: e[1], r: 9, life: 0, d: R(-6, 14)}); }
      f.parts = f.parts.filter(function (p) { p.life += dt; p.y -= 20 * dt; p.x += (p.d + Math.sin(t * .5 + p.y * .02) * 5) * dt; p.r += 7 * dt; return p.life < 9; });
      f.parts.forEach(function (p) { blob(ctx, f.sp, p.x, p.y, p.r, .34 * Math.sin(p.life / 9 * Math.PI)); }); },
    flies: function (f, ctx, t) { f.parts.forEach(function (p) { var x = p.x + Math.sin(t * p.s + p.p) * 46, y = p.y + Math.cos(t * p.s * .8 + p.p * 2) * 26;
      blob(ctx, f.sp, x, y, p.r * 2.4, .25 + .75 * Math.max(0, Math.sin(t * p.s * 2.2 + p.p))); }); },
    mist: function (f, ctx, t, dt) { f.parts.forEach(function (p) { p.x += p.v * dt; if (p.x - p.r > 1920) p.x = -p.r; ctx.globalAlpha = p.a; ctx.drawImage(f.sp, p.x - p.r, p.y - p.r * .3, p.r * 2, p.r * .6); }); },
    snow: function (f, ctx, t, dt) { ctx.fillStyle = f.col; f.parts.forEach(function (p) { p.y += p.v * dt; p.x += Math.sin(t * .6 + p.p) * 14 * dt - 8 * dt; if (p.y > 1090) { p.y = -10; p.x = R(0, 1960); }
      ctx.globalAlpha = .35 + p.r / 7; ctx.beginPath(); ctx.arc(p.x, p.y, p.r, 0, 6.3); ctx.fill(); }); }
  };
  var PLAN = [   // что живёт в какой сцене: [слой, эффект, настройки, переменная цвета, когда: '' всегда, 's' лето, 'w' зима]
    [['back', 'stars', {n: 150, ymax: 640}, '--star', ''], ['back', 'streaks', {n: 110, ymax: 640}, '--star', ''], ['front', 'flies', {n: 12, x0: 40, x1: 900, y0: 800, y1: 1040}, '--tvs-hot', 's'], ['front', 'snow', {n: 170}, '--snow', 'w']],
    [['back', 'stars', {n: 170, ymax: 700}, '--star', ''], ['back', 'comets', {}, '--rimc', ''], ['front', 'smoke', {}, '--smoke', ''], ['front', 'flies', {n: 22, x0: 60, x1: 1860, y0: 820, y1: 1050}, '--tvs-hot2', 's'], ['front', 'snow', {n: 180}, '--snow', 'w']],
    [['back', 'stars', {n: 90, ymax: 520}, '--star', ''], ['front', 'mist', {n: 8, y: 610}, '--mist', ''], ['front', 'flies', {n: 12, x0: 100, x1: 1800, y0: 640, y1: 1000}, '--lantern', 's'], ['front', 'snow', {n: 160}, '--snow', 'w']]
  ];
  var nullCtx = {beginPath: function () {}, arc: function () {}, fill: function () {}, moveTo: function () {}, lineTo: function () {}, stroke: function () {}, drawImage: function () {}};
  function draw(s, t, dt, dry) {
    if (!dry) ['back', 'front'].forEach(function (l) { var c = s.ctx[l]; c.setTransform(1, 0, 0, 1, 0, 0); c.clearRect(0, 0, 1280, 720); c.setTransform(K, 0, 0, K, 0, 0); });
    s.fx.forEach(function (f) { STEP[f.type](f, dry ? nullCtx : s.ctx[f.layer], t, dt); });
  }
  function buildFx() {                                                       // пересобрать живые слои (при смене лето/зима)
    var winter = host.classList.contains('winter'); seed = 11;
    scenes.forEach(function (s) {
      s.fx = s.plan.filter(function (p) { return !p[4] || (p[4] === 'w') === winter; }).map(function (p) {
        var col = css(s.node, p[3]) || css(host, p[3]); return {layer: p[0], type: p[1], o: p[2], col: col, sp: sprite(col), parts: MAKE[p[1]](p[2])}; });
      for (var k = 0; k < 150; k++) draw(s, k * .1, .1, true);                  // прогреть: дым уже поднялся, снег уже идёт
      draw(s, 15, 0);
    });
  }
  var last = 0, clock = 15, raf = 0, cur = -1, timer = 0;
  function frame(now) {
    raf = requestAnimationFrame(frame);
    if (now - last < 1000 / FPS - 2) return;
    var dt = Math.min(.1, (now - last) / 1000 || 0); last = now; clock += dt;
    scenes.forEach(function (s, i) { if (i === cur || now < s.hideAt) draw(s, clock, dt); });
  }

  /* ---------- смена сцен: новая проявляется поверх прежней ---------- */
  function show(i, still) {
    var prev = scenes[cur], s = scenes[i];
    scenes.forEach(function (x) { x.node.classList.remove('prev'); });
    if (prev && prev !== s) { prev.node.classList.remove('on'); prev.node.classList.add('prev'); prev.hideAt = performance.now() + FADE * 1000 + 200;
      setTimeout(function () { if (scenes[cur] !== prev) prev.node.classList.remove('prev'); }, FADE * 1000 + 100); }
    s.node.classList.remove('push'); s.node.style.setProperty('--push', (HOLD + FADE * 2) + 's'); void s.node.offsetWidth;   // наезд камеры начинается заново, пока сцена ещё не видна
    s.node.classList.add('on'); if (!still) s.node.classList.add('push');
    cur = i;
  }
  function next() { clearTimeout(timer); if (!active || reduced()) return; show((cur + 1) % scenes.length); timer = setTimeout(next, HOLD * 1000); }
  function run() {                                                           // запустить или остановить по текущему состоянию
    cancelAnimationFrame(raf); clearTimeout(timer);
    if (!active) return;
    host.classList.toggle('rm', reduced());
    if (reduced()) { scenes.forEach(function (s) { s.node.classList.remove('on', 'prev', 'push'); }); cur = -1; show(0, true); buildFx(); return; }
    if (cur < 0) show(0);
    last = 0; raf = requestAnimationFrame(frame); timer = setTimeout(next, HOLD * 1000);
  }

  /* ---------- сюжеты на холсте ---------- */
  var ART = ['whale', 'drake', 'castle', 'caravan', 'deep', 'isles', 'gate', 'eye'], ART_HOLD = 60, ART_FADE = 4;      // сюжет идёт минуту
  var art = null, artNow = '', artMode = '', artT = 0, artHide = 0, bag = [];
  function isArt(m) { return !!window.SceneKit && (m === 'mix' || ART.indexOf(m) >= 0); }
  function draw1() {                                                         // мешочек: пока не прошли все восемь, ни один не повторится
    if (!bag.length) { bag = ART.slice(); for (var i = bag.length - 1; i > 0; i--) { var j = Math.floor(Math.random() * (i + 1)), x = bag[i]; bag[i] = bag[j]; bag[j] = x; } if (bag[bag.length - 1] === artNow) bag.unshift(bag.pop()); }
    return bag.pop();
  }
  function artShow(id, first) { artNow = id; art.play(id, {fade: ART_FADE, from: Math.random() * 40, fadeIn: first}); }
  function artTurn() { clearTimeout(artT); artT = setTimeout(function () { if (artMode === 'mix' && !reduced()) artShow(draw1()); artTurn(); }, ART_HOLD * 1000); }
  function artSync(m, who) {                                                 // m — '' или что показывать
    var box = doc.getElementById('tv-art');
    if (m) {
      if (!art) { box = makeHost('tv-art'); box.innerHTML = '<div class="tvs-cams"></div><div class="tvs-veil"></div>'; art = new SceneKit.Player(box.firstChild); }
      clearTimeout(artHide); box.classList.remove('out'); box.hidden = false;
      box.classList.toggle('for-brk', who === 'brk'); box.classList.toggle('for-idle', who === 'idle');
      if (artMode !== m) { var first = !artMode; artMode = m; if (m !== artNow || first) artShow(m === 'mix' ? draw1() : m, first); artTurn(); }
    } else if (artMode) {
      artMode = ''; clearTimeout(artT); box.classList.add('out');
      artHide = setTimeout(function () { box.hidden = true; box.classList.remove('out'); art.clear(); }, 900);
    }
    doc.documentElement.classList.toggle('tvs-art', !!m);
  }

  var hideT = 0;
  function sync() {
    var who = wants.brk ? 'brk' : wants.idle ? 'idle' : '', on = !!(mode && who), drawn = on && isArt(mode);
    artSync(drawn ? mode : '', who);
    doc.documentElement.classList.toggle('tvs-on', on);
    doc.documentElement.classList.toggle('tvs-brk', on && who === 'brk');
    if (drawn) on = false;                                                    // прежние сцены в это время не нужны
    if (on) {
      if (!built) construct();
      clearTimeout(hideT); host.classList.remove('out');
      var winter = mode === 'winter', seasonChanged = host.classList.contains('winter') !== winter;
      host.classList.toggle('winter', winter);
      host.classList.toggle('for-brk', who === 'brk'); host.classList.toggle('for-idle', who === 'idle');
      if (!active || seasonChanged) { active = true; host.hidden = false; buildFx(); run(); }
    } else if (active) {
      active = false; run();
      host.classList.add('out');
      hideT = setTimeout(function () { host.hidden = true; host.classList.remove('out'); }, 900);
    }
  }
  if (sysRM.addEventListener) sysRM.addEventListener('change', function () { if (active) run(); });

  window.TVScenes = {
    set: function (m) { m = (m === 'scenes' || m === 'winter' || isArt(m)) ? m : ''; if (m !== mode) { mode = m; sync(); } },
    want: function (who, on) { on = !!on; if (!!wants[who] !== on) { wants[who] = on; sync(); } },
    state: function () { return {mode: mode, active: active || !!artMode, scene: artMode ? artNow : cur, reduced: reduced()}; }
  };
})();
