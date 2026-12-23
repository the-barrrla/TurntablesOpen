/* Финалы добивания строки боя, образцовая тройка (18–22.12.2026). Подключается сразу после каталога static/fx-finales.js.
   Каждый сценарий — FX.FINALS_NEXT[семейство](c, параметры); прежние остаются в каталоге для переключателя «Прежняя» в лаборатории.
   Самого оружия финалы не рисуют — только удар и что он делает со строкой (выбор Мастера 21.12.2026); снаряды видно.
     flense  — разделочные когти: две лапы крест-накрест, решётка раскалённых разрезов пульсирует и рвётся в стороны алыми лепестками
     twin    — двухклинковый скимитар: вихрь из серебряного и золотого полумесяцев катится по строке, куски подхватывает и кружит
     buckshot — дробовик: один выстрел, весь сноп разом, середину вырывает, рваные края тлеют и падают
   Остальные семейства: оружие — fx-finales-4.js, виды урона — fx-finales-5.js, заклинания, чудовища, окружение и дыхание — fx-finales-6.js.
   impactAt — когда удар долетает: общая вспышка движка играет в этот миг, а не в начале. */
(function () {
  'use strict';
  var FX = window.FX;
  if (!FX || !FX.finish || !FX.h || !FX.FINALS_NEXT || !FX.FINALS) return;
  var H = FX.h, N = FX.FINALS_NEXT;
  var BLOOD = ['#c0262d', '#7a1015'];
  function r(a, b) { return a + Math.random() * (b - a); }
  function S(s) { return H.ms(s * 1000); }
  function cl(t) { return Math.max(0, Math.min(1, t)); }
  function eo(t) { t = cl(t); return 1 - Math.pow(1 - t, 3); }
  function pick(a) { return a[Math.floor(Math.random() * a.length)]; }
  function showAt(c, node, t) { node.style.visibility = 'hidden'; c.later(t, function () { node.style.visibility = 'visible'; }); }
  function hideAt(c, node, t) { c.later(t, function () { node.style.visibility = 'hidden'; }); }
  function bloom(c, x, y, rad, rgb, wait, life) {
    c.paint(function (g, t) {
      var k = t / life, a = k < .15 ? k / .15 : Math.max(0, 1 - (k - .15) / .85), rr = rad * (.6 + .4 * k), gr = g.createRadialGradient(x, y, 0, x, y, rr);
      gr.addColorStop(0, 'rgba(' + rgb + ',' + (.95 * a).toFixed(3) + ')'); gr.addColorStop(.4, 'rgba(' + rgb + ',' + (.45 * a).toFixed(3) + ')'); gr.addColorStop(1, 'rgba(' + rgb + ',0)');
      g.fillStyle = gr; g.beginPath(); g.arc(x, y, rr, 0, 7); g.fill();
    }, {wait: wait, life: life, add: true});
  }
  function puffs(c, x, y, n, o) {
    o = o || {};
    for (var i = 0; i < n; i++) c.add({shape: 'smoke', x: x + r(-10, 10), y: y + r(-4, 3), vx: (i % 2 ? 1 : -1) * r(o.v0 || 120, o.v1 || 380), vy: -r(5, 36), k: 2.4,
      s: r(10, 22) * (o.size || 1), grow: 26, life: r(.9, 1.6), wait: (o.wait || 0) + r(0, o.spread || 0), rgb: o.rgb || '190,178,160', a: o.a || .3});
  }
  function chips(c, x, y, n, cols, o) {                 // щепа и крошка: вращающиеся обломки с тяжестью
    o = o || {};
    for (var i = 0; i < n; i++) {
      var a = (o.a0 != null ? r(o.a0, o.a1) : r(-Math.PI, 0)), v = r(o.v0 || 160, o.v1 || 460);
      c.add({shape: 'rect', x: x + r(-4, 4), y: y + r(-3, 3), vx: Math.cos(a) * v, vy: Math.sin(a) * v, k: 1.4, g: o.g || 900, s: r(o.s0 || 1.4, o.s1 || 3.2),
        spinV: r(-18, 18), life: r(.7, 1.3), wait: o.wait || 0, color: pick(cols), add: !!o.glow});
    }
  }
  function polyCss(poly) { return 'polygon(' + poly.map(function (p) { return p[0].toFixed(1) + 'px ' + p[1].toFixed(1) + 'px'; }).join(',') + ')'; }

  function pale(c) {                                     // строка на светлом фоне: белый свет и иней там не видны, им нужны тёмные цвета
    for (var n = c.el, m; n && n.nodeType === 1; n = n.parentElement) {
      m = /rgba?\(([\d.]+),\s*([\d.]+),\s*([\d.]+)(?:,\s*([\d.]+))?/.exec(getComputedStyle(n).backgroundColor);
      if (m && (m[4] == null || +m[4] > .5)) return +m[1] * .3 + +m[2] * .59 + +m[3] * .11 > 150;
    }
    return false;
  }
  FX.finPale = pale;                                     // ею же пользуются fx-finales-4.js … -6.js
  function qb(a, b, c2, u) { var v = 1 - u; return [v * v * a[0] + 2 * v * u * b[0] + u * u * c2[0], v * v * a[1] + 2 * v * u * b[1] + u * u * c2[1]]; }
  // o: w — ширина клина, len — длина, dur — за сколько долетает, fade — за сколько гаснет, wait — когда начать, col — цвет «r,g,b» на тёмном фоне
  function streak(c, x0, y0, x1, y1, o) {
    var pl = pale(c), D = Math.hypot(x1 - x0, y1 - y0) || 1, an = Math.atan2(y1 - y0, x1 - x0), dur = o.dur || .08, fade = o.fade || .2, len = Math.min(D, o.len || D);
    var wd = (o.w || 4) * (c.z > 1 ? 1 + (c.z - 1) * .4 : 1), body = pl ? '96,110,140' : o.col || '220,232,255', tip = pl ? '64,76,104' : '255,255,255';
    c.paint(function (g, t) {
      var k = Math.min(1, t / dur), u = D * k * (.35 + .65 * k), f = Math.max(0, (t - dur) / fade), L = Math.min(u, len) * (1 - f * f * .7), a = (1 - f) * (1 - f * .4);
      if (L < 2 || a <= 0) return;
      g.translate(x0 + (x1 - x0) * u / D, y0 + (y1 - y0) * u / D); g.rotate(an);
      [[2.1, .28], [1, 1]].forEach(function (q) {
        var hw = wd * .5 * q[0] * (1 - f * .5), d = Math.min(L * .4, wd * 7), gr = g.createLinearGradient(-L, 0, 0, 0);
        gr.addColorStop(0, 'rgba(' + body + ',0)'); gr.addColorStop(.55, 'rgba(' + body + ',' + (.4 * a * q[1]).toFixed(3) + ')'); gr.addColorStop(1, 'rgba(' + tip + ',' + (.96 * a * q[1]).toFixed(3) + ')');
        g.fillStyle = gr; g.beginPath(); g.moveTo(-L, 0); g.quadraticCurveTo(-d, -hw * 2, 0, 0); g.quadraticCurveTo(-d, hw * 2, -L, 0); g.closePath(); g.fill();
      });
    }, {wait: o.wait || 0, life: dur + fade, add: !pl});
  }
  // взмах: полумесяц между двумя дугами A → B (M1 — внешняя, M2 — внутренняя), как у рубящего финала: голова яркая, хвост догоняет и тает
  function arc(c, A, M1, M2, B, o) {
    var pl = pale(c), dur = o.dur || .2, fade = o.fade || .26, body = pl ? '70,84,112' : o.col || '220,232,255', tip = pl ? '26,32,46' : '255,255,255';
    c.paint(function (g, t) {
      var k = Math.min(1, t / dur), uh = k * (.3 + .7 * k), ut = Math.max(0, uh - .75) + Math.max(0, (t - dur) / fade) * .75, n = 22, j, p, a = t > dur ? Math.max(0, 1 - (t - dur) / fade) : 1, ht, tt, gr;
      if (ut >= uh || a <= 0) return;
      g.beginPath();
      function edge(j, M, N2) {                            // у головы полумесяц сходится в остриё, к хвосту истончается
        var q = j / n, wd = Math.min(1, q * 1.5) * (q > .5 ? 1 - Math.pow((q - .5) / .5, 1.7) : 1), u = ut + (uh - ut) * q, e = qb(A, M, B, u), z = qb(A, N2, B, u), k2 = .5 + .5 * wd;
        return [e[0] * k2 + z[0] * (1 - k2), e[1] * k2 + z[1] * (1 - k2)];
      }
      for (j = 0; j <= n; j++) { p = edge(j, M1, M2); g[j ? 'lineTo' : 'moveTo'](p[0], p[1]); }
      for (j = n; j >= 0; j--) { p = edge(j, M2, M1); g.lineTo(p[0], p[1]); }
      g.closePath(); ht = qb(A, M2, B, uh); tt = qb(A, M1, B, ut); gr = g.createLinearGradient(tt[0], tt[1], ht[0], ht[1]);
      gr.addColorStop(0, 'rgba(' + body + ',0)'); gr.addColorStop(.6, 'rgba(' + body + ',.3)'); gr.addColorStop(1, 'rgba(' + tip + ',.92)');
      g.globalAlpha = a; g.fillStyle = gr; g.shadowColor = 'rgba(' + body + ',.8)'; g.shadowBlur = pl ? 0 : 14; g.fill();
    }, {wait: o.wait || 0, life: dur + fade, add: !pl});
  }

  /* ---------- разделочные когти, двухклинковый скимитар, дробовик ---------- */
  // светящийся разрез: лист света от a к b, раскалён добела и остывает до своего цвета; o.w — толщина, o.beat — перед развязкой пульсирует
  function gash(c, a, b, t0, end, o) {
    var pl = FX.finPale(c), dx = b[0] - a[0], dy = b[1] - a[1], L = Math.hypot(dx, dy) || 1, nx = -dy / L, ny = dx / L, life = end - t0, col = pl ? o.dark || o.col : o.col;
    c.paint(function (g, t) {
      var u = eo(t / .09), hot = Math.max(0, 1 - t / .34), left = life - t, beat = o.beat && left < o.beat ? .72 + .28 * Math.sin((o.beat - left) * 34) : 1;
      var wd = o.w * (.25 + .75 * u) * (.5 + .7 * hot) * (o.beat && left < .1 ? 1 + (1 - left / .1) * 1.4 : 1), ex = a[0] + dx * u, ey = a[1] + dy * u, mx = a[0] + dx * u * .55, my = a[1] + dy * u * .55;
      function leaf(k) { g.beginPath(); g.moveTo(a[0], a[1]); g.quadraticCurveTo(mx + nx * wd * k, my + ny * wd * k, ex, ey); g.quadraticCurveTo(mx - nx * wd * k, my - ny * wd * k, a[0], a[1]); g.fill(); }
      g.fillStyle = col; g.globalAlpha = .22 * beat; leaf(3); g.globalAlpha = .5 * beat; leaf(1.7); g.globalAlpha = .95 * beat; leaf(1);
      g.fillStyle = pl ? '#2a0c0c' : '#fff6ec'; g.globalAlpha = (.35 + .6 * hot) * beat; leaf(.5);
    }, {wait: t0, life: life, add: !pl});
  }
  // цветное стекло поверх куска: у строки в таблице нет своего фона, и без него в воздухе летят одни буквы
  function glaze(c, q, at, css) { var d = document.createElement('div'); d.style.cssText = 'position:absolute;inset:0;background:' + css; q.appendChild(d); c.anim(d, [{opacity: 0}, {opacity: 1}], {delay: at, dur: .18}); return q; }
  // осколок строки: рывок от центра, миг висит в воздухе, потом падает, переворачиваясь, как лепесток
  function petal(c, poly, at, o) {
    var q = c.piece(poly), d = o.dir, spin = r(18, 46) * d, flip = r(120, 320) * (Math.random() < .5 ? -1 : 1);
    showAt(c, q, at);
    c.anim(q, [{transform: 'translate(0px,0px) perspective(420px) rotate(0deg) rotateX(0deg)', opacity: 1, easing: 'cubic-bezier(.08,.85,.3,1)'},
      {transform: 'translate(' + o.dx.toFixed(0) + 'px,' + o.dy.toFixed(0) + 'px) perspective(420px) rotate(' + (spin * .3).toFixed(0) + 'deg) rotateX(' + (flip * .1).toFixed(0) + 'deg)', opacity: 1, offset: .2, easing: 'linear'},
      {transform: 'translate(' + (o.dx * 1.14).toFixed(0) + 'px,' + (o.dy + 3).toFixed(0) + 'px) perspective(420px) rotate(' + (spin * .42).toFixed(0) + 'deg) rotateX(' + (flip * .17).toFixed(0) + 'deg)', opacity: 1, offset: .42, easing: 'cubic-bezier(.5,0,.85,.55)'},
      {transform: 'translate(' + (o.dx * 1.35 + r(-18, 18)).toFixed(0) + 'px,' + (o.dy + r(120, 175)).toFixed(0) + 'px) perspective(420px) rotate(' + spin.toFixed(0) + 'deg) rotateX(' + flip.toFixed(0) + 'deg)', opacity: 0}], {delay: at + (o.late || 0), dur: o.dur || 2.1, ease: 'linear'});
    return q;
  }

  // Мера u — от высоты строки, но не больше пятой части ширины: на телефоне строка боя высокая и узкая
  // Разделочные когти: левая лапа, правая лапа — на строке решётка раскалённых разрезов; миг она пульсирует и рвётся в стороны алыми лепестками
  N.flense = function (c) {
    var w = c.w, h = c.h, pl = FX.finPale(c), X = w * r(.42, .58), G = Math.min(w * .11, h * 2.1), Sl = Math.min(w * .17, h * 1.9), base = c.piece(), lines = [], T = .98, u = Math.min(h * (c.z > 1 ? 1.2 : 1), w * .2), i;
    var col = '#ff4a34', hands = [[.1, 1], [.4, -1]], K = w < 520 ? 3 : 4;                       // на узкой строке — по три когтя: меньше осколков, крупнее решётка
    if (K === 3) G *= 1.35;
    c.sound('fin-flense'); c.hitX = X;
    hands.forEach(function (hd) {
      var t0 = hd[0], s = hd[1], k;
      for (k = 0; k < K; k++) (function (k) {
        var m = X + (k - (K - 1) / 2) * G, a = [m + s * Sl, -h * .1], b = [m - s * Sl, h * 1.1], dx = b[0] - a[0], dy = b[1] - a[1], L = Math.hypot(dx, dy), nx = -s * dy / L * -1, late = k * .022;
        var P = [a[0] - dx * .42, a[1] - dy * .9 - u * .5], Q = [b[0] + dx * .3, b[1] + dy * .75], mx = (P[0] + Q[0]) / 2, my = (P[1] + Q[1]) / 2;
        // коготь: полумесяц света через всю строку, за ним второй — тонкий алый
        arc(c, P, [mx + nx * u * .4, my - u * 1.5], [mx + nx * u * .3, my - u * 1.02], Q, {dur: .15, fade: .2, wait: t0 - .08 + late, col: '255,120,92'});
        arc(c, P, [mx, my - u * 1.12], [mx, my - u * .98], Q, {dur: .13, fade: .14, wait: t0 - .08 + late, col: '255,236,222'});
        lines.push([a, b]);
        gash(c, a, b, t0 + late, T + .02, {w: u * .085, col: col, dark: '#b3171c', beat: .36});
        c.later(t0 + late, function () {
          for (var j = 0; j < 5; j++) { var v = r(260, 720), q = r(.1, .9); c.add({x: a[0] + dx * q, y: a[1] + dy * q, vx: dx / L * v + r(-60, 60), vy: dy / L * v - r(0, 160), k: 3.2, g: 620, s: r(1.6, 2.8), life: r(.3, .6), color: j % 2 ? '#ffe2c8' : '#ff7a52', glow: true, add: true}); }
        });
      })(k);
      c.later(t0 + .03, function () {
        c.spray(X, h * .5, 10, {color: BLOOD, size: 4, dist: u * 1.6, gravity: 90, dur: 1, spread: G * 1.5, a0: s > 0 ? 2 : -.4, a1: s > 0 ? 3.5 : 1.1});
        c.shakeList(3, .16, 0);
      });
      c.anim(base, [{translate: '0 0'}, {translate: -s * 7 + 'px 3px', offset: .25}, {translate: s * 2 + 'px -1px', offset: .6}, {translate: '0 0'}], {delay: t0, dur: .22});
      bloom(c, X, h * .5, u * 1.7, '255,120,90', t0 + .02, .3);
    });
    // решётка дрожит всё сильнее — и строку рвёт в стороны
    c.anim(base, [{translate: '-1px 0'}, {translate: '1px 0'}], {delay: T - .3, dur: .05, iter: 6, ease: 'linear'});
    hideAt(c, base, T);
    var born = performance.now();
    // осколков много: готовим по одному, пока ложатся разрезы, — иначе слабый телефон замирает на первом же кадре
    c.cut(lines).forEach(function (poly, n) { c.later(.16 + n * .03, function () {
      var at = T - (performance.now() - born) / S(1), pc = poly.reduce(function (s, p) { return [s[0] + p[0] / poly.length, s[1] + p[1] / poly.length]; }, [0, 0]), off = pc[0] - X, d = off < 0 ? -1 : 1, far = Math.min(1, Math.abs(off) / (G * 2.4)), edge = far >= 1;
      glaze(c, petal(c, poly, at, {dir: d, dx: edge ? d * h * .5 : off * .55 + d * r(8, 26), dy: edge ? -r(2, 6) : (pc[1] - h / 2) * 1.5 - r(4, h * .5) * (1 - far * .6), late: edge ? .06 : 0, dur: r(1.9, 2.3)}), at, 'linear-gradient(' + (d > 0 ? 100 : 260) + 'deg, ' + (pl ? 'rgba(190,40,36,' + (edge ? .1 : r(.28, .5)).toFixed(2) + '), rgba(120,16,22,' : 'rgba(255,' + (90 + r(0, 50)).toFixed(0) + ',70,' + (edge ? .1 : r(.34, .58)).toFixed(2) + '), rgba(120,14,22,') + (edge ? .05 : .42) + '))');
    }); });
    c.later(T, function () {
      c.shakeList(5, .34, 0); c.cvRing(X, h * .5, 8, Math.min(w * .42, u * 6), .24, '#ffb9a0', 0, .55, 3); c.cvRing(X, h * .5, 4, u * 2.6, .4, col, .04, .5, 2.4);
      lines.forEach(function (ln, j) {                    // свет вырывается из каждого разреза
        for (var n = 0; n < 5; n++) { var q = r(.12, .88), x = ln[0][0] + (ln[1][0] - ln[0][0]) * q, y = ln[0][1] + (ln[1][1] - ln[0][1]) * q, a = Math.atan2((y - h / 2) * 2.4, x - X) + r(-.5, .5), v = r(180, 620); c.add({x: x, y: y, vx: Math.cos(a) * v, vy: Math.sin(a) * v * .7 - 60, k: 2.8, g: 420, s: r(1.6, 3), life: r(.45, .95), color: (j + n) % 3 ? '#ff7a52' : '#fff0dc', glow: true, add: true}); }
      });
      c.spray(X, h * .5, 26, {color: BLOOD, size: 4.6, dist: w * .2, gravity: 150, dur: 1.4, spread: G * 1.6});
      for (i = 0; i < 26; i++) c.add({shape: 'flake', x: X + r(-1, 1) * G * 2.2, y: h * r(0, 1), vx: r(-190, 190), vy: -r(30, 190), k: 1.5, g: 95, wob: 34, spinV: r(-7, 7), s: r(3, 6.4), life: r(1.7, 3), wait: r(0, .14), color: pick(['#d8282c', '#a3141c', '#ff5a44', '#7a1015'])});      // алые лепестки
    });
    bloom(c, X, h * .5, u * 3.4, '255,150,110', T - .02, .42);
  };
  N.flense.impactAt = .1; N.flense.rings = false;

  // Двухклинковый скимитар: вихрь из двух полумесяцев, серебряного и золотого, катится по строке и режет её через каждые пол-оборота; куски подхватывает и кружит
  N.twin = function (c) {
    var w = c.w, h = c.h, pl = FX.finPale(c), dir = Math.random() < .5 ? 1 : -1, u = Math.min(h * (c.z > 1 ? 1.2 : 1), w * .2), R = Math.min(w * .19, Math.max(u * 1.25, Math.min(u * 2, w * .1))), n = 5, D = .665, i;      // пять разрезов, по одному на звук fin-twin
    var from = dir > 0 ? -R * .55 : w + R * .55, way = (w + R * 1.1) * dir, base = c.piece(), cy = h * .5, T = D + .36, cuts = [];
    var SIL = pl ? '66,80,108' : '214,230,255', GOLD = pl ? '150,92,14' : '255,206,112', tipS = pl ? '24,30,44' : '255,255,255', tipG = pl ? '94,52,4' : '255,246,214';
    function cx(t) { return from + way * cl(t / D); }
    function th(t) { return dir * (t / D * (n + .5) * Math.PI) - Math.PI * .5; }
    c.sound('fin-twin'); c.hitX = dir > 0 ? w * .08 : w * .92;
    function blade(phase, body, tip, wide) {
      var M = 30, back = D / (n + .5) * .86;
      c.paint(function (g, t) {
        var a = t > D ? Math.max(0, 1 - (t - D) / .16) : Math.min(1, t / .05), t1 = Math.min(t, D), O = [], I = [], j, hd, tl, gr;
        if (a <= 0) return;
        for (j = 0; j <= M; j++) {                          // хвост клинка: где он был последние пол-оборота; к острию сходится, к хвосту тает
          var q = j / M, tt = t1 - back * (1 - q), A = th(tt) + phase, x = cx(tt), wd = wide * Math.pow(Math.sin(Math.PI * Math.pow(q, 1.7)), .8) * (.35 + .65 * q);
          O.push([x + Math.cos(A) * R, cy + Math.sin(A) * R]); I.push([x + Math.cos(A) * (R - wd), cy + Math.sin(A) * (R - wd)]);
        }
        hd = O[M]; tl = O[Math.round(M * .3)];
        function shape() { g.beginPath(); O.forEach(function (p, k) { g[k ? 'lineTo' : 'moveTo'](p[0], p[1]); }); I.slice().reverse().forEach(function (p) { g.lineTo(p[0], p[1]); }); g.closePath(); }
        gr = g.createLinearGradient(tl[0], tl[1], hd[0], hd[1]); gr.addColorStop(0, 'rgba(' + body + ',.05)'); gr.addColorStop(.55, 'rgba(' + body + ',.55)'); gr.addColorStop(1, 'rgba(' + tip + ',1)');
        g.globalAlpha = a; g.fillStyle = gr; g.shadowColor = 'rgb(' + body + ')'; g.shadowBlur = pl ? 0 : 22; shape(); g.fill();
        g.shadowBlur = 0; g.lineCap = 'round'; g.strokeStyle = 'rgba(' + tip + ',.9)'; g.lineWidth = Math.max(1.4, u * .03); g.globalAlpha = a * .9; g.beginPath();
        for (j = Math.round(M * .45); j <= M; j++) g[j > Math.round(M * .45) ? 'lineTo' : 'moveTo'](O[j][0], O[j][1]);
        g.stroke();
        if (!pl) { gr = g.createRadialGradient(hd[0], hd[1], 0, hd[0], hd[1], u * .34); gr.addColorStop(0, 'rgba(' + tip + ',.95)'); gr.addColorStop(.3, 'rgba(' + body + ',.5)'); gr.addColorStop(1, 'rgba(' + body + ',0)'); g.globalAlpha = a; g.fillStyle = gr; g.beginPath(); g.arc(hd[0], hd[1], u * .34, 0, 7); g.fill(); }
      }, {life: D + .18, add: !pl});
    }
    c.paint(function (g, t) {                               // воздух внутри вихря чуть светится
      var a = (t > D ? Math.max(0, 1 - (t - D) / .16) : Math.min(1, t / .08)) * (pl ? .1 : .2), x = cx(Math.min(t, D)), gr = g.createRadialGradient(x, cy, R * .25, x, cy, R * 1.05);
      gr.addColorStop(0, 'rgba(' + SIL + ',0)'); gr.addColorStop(.8, 'rgba(' + SIL + ',' + a.toFixed(3) + ')'); gr.addColorStop(1, 'rgba(' + SIL + ',0)');
      g.fillStyle = gr; g.beginPath(); g.arc(x, cy, R * 1.05, 0, 7); g.fill();
    }, {life: D + .18, add: !pl});
    blade(0, SIL, tipS, u * .36); blade(Math.PI, GOLD, tipG, u * .36);
    for (i = 0; i < n; i++) (function (i) {                 // каждые пол-оборота клинок проходит сквозь строку
      var t0 = D * (i + .5) / (n + .5), x = Math.max(w * .04, Math.min(w * .96, cx(t0) + dir * R * .72)), sl = (i % 2 ? -1 : 1) * Math.min(h, w * .16) * r(.75, 1.05), gold = i % 2 === 1, a = [x - sl * .5, -h * .12], b = [x + sl * .5, h * 1.12];
      cuts.push({t: t0, x: x, ln: [a, b]});
      gash(c, i % 2 ? a : b, i % 2 ? b : a, t0, T + i * .03 + .02, {w: u * .075, col: gold ? '#ffc65a' : '#a9c8ff', dark: gold ? '#a05a06' : '#33507e', beat: .2});
      c.later(t0, function () {
        bloom(c, x, cy, u * 1.1, gold ? '255,214,130' : '220,234,255', 0, .24);
        for (var j = 0; j < 11; j++) { var an = r(-Math.PI, 0) + (gold ? 0 : r(-.2, .2)), v = r(240, 760); c.add({x: x + r(-4, 4), y: cy + r(-h * .4, h * .4), vx: Math.cos(an) * v * .6 + dir * 160, vy: Math.sin(an) * v * .8, k: 2.6, g: 760, s: r(1.6, 2.8), life: r(.3, .65), color: gold ? pick(['#ffd98a', '#fff4d0']) : pick(['#dfeaff', '#ffffff']), glow: true, add: true}); }
        c.spray(x, cy, 3, {color: BLOOD, size: 3.6, dist: 50, gravity: 90, dur: .9});
      });
      c.anim(base, [{translate: '0 0'}, {translate: dir * 3 + 'px ' + (i % 2 ? 3 : -3) + 'px', offset: .3}, {translate: '0 0'}], {delay: t0, dur: .11});
    })(i);
    c.later(D * .9, function () { c.shakeList(3, .22, 0); });
    // тишина, по разрезам пробегает свет — и куски один за другим подхватывает вихрь: через один взлетают и кружатся, остальные опадают
    hideAt(c, base, T);
    c.cut(cuts.map(function (q) { return q.ln; })).map(function (p) { return {p: p, x: p.reduce(function (s, q) { return s + q[0]; }, 0) / p.length}; }).sort(function (a, b) { return (a.x - b.x) * dir; }).forEach(function (o, j) {
      var q = c.piece(o.p), up = j % 2 === 0, at = T + j * .045, turn = dir * r(300, 420), lift = u * r(.85, 1.35), dx = dir * r(14, 44);
      showAt(c, q, T);
      glaze(c, q, at, up ? (pl ? 'linear-gradient(115deg, rgba(190,130,30,.34), rgba(150,92,14,.16))' : 'linear-gradient(115deg, rgba(255,214,130,.46), rgba(190,124,34,.16))') : pl ? 'linear-gradient(115deg, rgba(90,110,150,.32), rgba(60,76,110,.14))' : 'linear-gradient(115deg, rgba(206,224,255,.36), rgba(90,120,180,.12))');
      if (up) {
        c.anim(q, [{transform: 'translate(0px,0px) rotate(0deg)', opacity: 1, easing: 'cubic-bezier(.12,.7,.35,1)'}, {transform: 'translate(' + dx.toFixed(0) + 'px,' + (-lift).toFixed(0) + 'px) rotate(' + (turn * .34).toFixed(0) + 'deg)', opacity: 1, offset: .38, easing: 'cubic-bezier(.45,0,.8,.55)'},
          {transform: 'translate(' + (dx * 2.1).toFixed(0) + 'px,' + r(120, 170).toFixed(0) + 'px) rotate(' + turn.toFixed(0) + 'deg)', opacity: 0}], {delay: at, dur: 2.1, ease: 'linear'});
      } else c.anim(q, [{transform: 'translate(0px,0px) rotate(0deg)', opacity: 1, easing: 'cubic-bezier(.4,0,.8,.5)'}, {transform: 'translate(' + (-dx * .3).toFixed(0) + 'px,10px) rotate(' + (-dir * 5) + 'deg)', opacity: 1, offset: .3, easing: 'cubic-bezier(.45,0,.9,.6)'},
          {transform: 'translate(' + (-dx).toFixed(0) + 'px,' + r(125, 165).toFixed(0) + 'px) rotate(' + (-dir * r(20, 44)).toFixed(0) + 'deg)', opacity: 0}], {delay: at + .05, dur: 1.8, ease: 'linear'});
    });
    c.later(T, function () {
      for (i = 0; i < 34; i++) {                            // золотая и серебряная пыль закручивается вслед за вихрем
        var x0 = r(.03, .97) * w, a0 = r(0, 6.3);
        c.add({x: x0, y: cy + r(-h * .5, h * .5), vx: dir * r(20, 130), vy: -r(30, 150), k: 1.1, g: 36, wob: 44, ph: a0, s: r(1.8, 3.2), life: r(1.2, 2.4), wait: Math.abs((dir > 0 ? 0 : w) - x0) / w * .3, color: i % 2 ? '#ffd27a' : '#cfe0ff', glow: true, add: true, a: .9});
      }
    });
  };
  N.twin.impactAt = .06; N.twin.rings = false;

  // Дробовик: один выстрел. Весь сноп влетает разом, середину строки вырывает в тот же миг, края дымятся и падают
  N.buckshot = function (c, o) {
    var w = c.w, h = c.h, pl = FX.finPale(c), HIT = .07, X = w * r(.44, .56), y = h * .5, u = Math.min(h * (c.z > 1 ? 1.2 : 1), w * .2), rx = Math.min(w * .2, u * 2.3), hs = [], i, base = c.piece(), T = .98;
    c.sound('fin-' + (o.snd || 'gun-shot')); c.hitX = X;
    var src = [Math.max(-60, X - Math.max(w * .5, u * 6)), y];
    c.paint(function (g, t) {                               // вспышка выстрела и конус дроби — один короткий миг
      var k = t / HIT, a = t < HIT ? .5 + .5 * k : Math.max(0, 1 - (t - HIT) / .16), x1 = src[0] + (X + rx * .5 - src[0]) * Math.min(1, k), sp = u * .9 * Math.min(1, k), gr = g.createLinearGradient(src[0], 0, x1, 0);
      gr.addColorStop(0, 'rgba(255,240,205,' + (.85 * a).toFixed(3) + ')'); gr.addColorStop(.35, 'rgba(255,190,104,' + (.4 * a).toFixed(3) + ')'); gr.addColorStop(1, 'rgba(255,140,50,0)');
      g.fillStyle = gr; g.beginPath(); g.moveTo(src[0], y - u * .05); g.lineTo(x1, y - sp); g.lineTo(x1, y + sp); g.lineTo(src[0], y + u * .05); g.closePath(); g.fill();
      gr = g.createRadialGradient(src[0], y, 0, src[0], y, u * 1.5); gr.addColorStop(0, 'rgba(255,248,224,' + (.95 * a).toFixed(3) + ')'); gr.addColorStop(.35, 'rgba(255,190,100,' + (.5 * a).toFixed(3) + ')'); gr.addColorStop(1, 'rgba(255,150,60,0)');
      g.fillStyle = gr; g.beginPath(); g.arc(src[0], y, u * 1.5, 0, 7); g.fill();
    }, {life: HIT + .17, add: !pl});
    for (i = 0; i < 20; i++) {                              // дробь: все летят одновременно, часть уходит мимо строки
      var a = r(-1, 1), tx = X + rx * r(-.8, .8), ty = y + a * u * .95, miss = Math.abs(ty - y) > h * .5;
      streak(c, src[0] + r(0, 24), y + r(-3, 3), miss ? tx + rx * 1.6 : tx, miss ? y + a * u * 1.7 : ty, {w: u * r(.05, .085), len: u * r(1.6, 2.6), dur: HIT, fade: .1, col: '255,214,150'});
      if (!miss) hs.push([tx, ty, u * r(.05, .1)]);
    }
    for (i = 0; i < 9; i++) hs.push([X + rx * r(-.95, .95), h * r(.08, .92), u * r(.05, .09)]);
    function pock(node, x0, x1) {                           // дырочки от дроби: только те, что попали в этот кусок
      node.style.webkitMaskImage = node.style.maskImage = hs.filter(function (q) { return q[0] + q[2] > x0 && q[0] - q[2] < x1; }).map(function (q) { return 'radial-gradient(circle at ' + q[0].toFixed(1) + 'px ' + q[1].toFixed(1) + 'px, transparent ' + q[2].toFixed(1) + 'px, #000 ' + (q[2] + 1).toFixed(1) + 'px)'; }).join(',') || 'none';
      node.style.webkitMaskComposite = 'source-in'; node.style.maskComposite = 'intersect';
    }
    hideAt(c, base, HIT);
    // рваный пролом посередине: края зубчатые, у каждого зубца своя глубина
    function jag(x, s) { var p = [[x + s * r(-.1, .2) * u, 0]], yy = 0, k = 1; while (yy < h * .86) { yy += h * r(.06, .2) * (Math.random() < .3 ? .4 : 1); if (Math.random() < .72) k = -k; p.push([x + s * ((k > 0 ? r(0, .34) * r(.4, 1) : r(-.2, .04)) + Math.sin(yy / h * Math.PI) * -.2) * u, Math.min(h * .97, yy)]); } p.push([x + s * r(-.1, .2) * u, h]); return p; }
    var LJ = jag(X - rx * .62, 1), RJ = jag(X + rx * .62, -1);
    var planks = [[[[0, 0]].concat(LJ, [[0, h]]), -1], [[[w, 0]].concat(RJ, [[w, h]]), 1]];
    planks.forEach(function (pk) {
      var q = c.piece(), side = pk[1], hold = T - HIT, D2 = 1.7, tot = hold + D2;
      q.style.clipPath = polyCss(pk[0]); q._c = [side < 0 ? X * .5 : (X + w) / 2, y]; q.style.transformOrigin = (side < 0 ? 0 : w) + 'px ' + h + 'px';
      showAt(c, q, HIT); if (side < 0) pock(q, 0, X - rx * .3); else pock(q, X + rx * .3, w); glaze(c, q, HIT, 'linear-gradient(' + (side < 0 ? 90 : 270) + 'deg, transparent ' + (side < 0 ? (X - rx * 2) / w * 100 : (w - X - rx * 2) / w * 100).toFixed(0) + '%, ' + (pl ? 'rgba(90,50,20,.28)' : 'rgba(255,170,90,.2)') + ' ' + (side < 0 ? (X - rx * .6) / w * 100 : (w - X - rx * .6) / w * 100).toFixed(0) + '%)');
      // от удара край отбрасывает и подгибает, он держится, потом обваливается
      c.anim(q, [{transform: 'translate(0px,0px) rotate(0deg)', opacity: 1, easing: 'cubic-bezier(.05,.9,.3,1)'}, {transform: 'translate(' + (side > 0 ? 16 : 5) + 'px,0px) rotate(' + side * -1.6 + 'deg)', opacity: 1, offset: .05, easing: 'cubic-bezier(.3,0,.5,1)'},
        {transform: 'translate(' + (side > 0 ? 9 : 2) + 'px,0px) rotate(' + side * -.7 + 'deg)', opacity: 1, offset: .14}, {transform: 'translate(' + (side > 0 ? 9 : 2) + 'px,0px) rotate(' + side * -.9 + 'deg)', opacity: 1, offset: hold / tot, easing: 'cubic-bezier(.5,0,.9,.55)'},
        {transform: 'translate(' + side * r(6, 20) + 'px,' + r(95, 135).toFixed(0) + 'px) rotate(' + (side * -r(13, 21)).toFixed(0) + 'deg)', opacity: 0}], {delay: HIT, dur: tot, ease: 'linear'});
    });
    // вырванная середина: клочья уносит туда, куда летела дробь
    var bits = [], cols = w < 520 ? 4 : 6, x0 = X - rx * .62, x1 = X + rx * .62;
    for (i = 0; i < cols; i++) { var l = x0 + (x1 - x0) * i / cols, rr = x0 + (x1 - x0) * (i + 1) / cols, ym = h * r(.35, .65), sk = r(-8, 8); bits.push([[l, 0], [rr, 0], [rr + sk, ym], [l - sk, ym + r(-5, 5)]], [[l - sk, ym], [rr + sk, ym], [rr, h], [l, h]]); }
    bits.forEach(function (poly, j) {
      var q = c.piece(poly), up = j % 2 === 0 ? -1 : 1, fl = u * r(1.6, 5), rise = up < 0 ? -u * r(.5, 1.7) : u * r(.1, .8), rot = r(160, 620) * (Math.random() < .5 ? -1 : 1);
      showAt(c, q, HIT); pock(q, Math.min(poly[0][0], poly[3][0]), Math.max(poly[1][0], poly[2][0])); glaze(c, q, HIT, pick(pl ? ['rgba(120,84,48,.5)', 'rgba(150,40,34,.45)', 'rgba(90,64,40,.5)'] : ['rgba(226,184,128,.42)', 'rgba(200,62,48,.42)', 'rgba(160,126,86,.42)']));
      c.anim(q, [{transform: 'translate(0px,0px) rotate(0deg) scale(1)', opacity: 1, easing: 'cubic-bezier(.1,.7,.45,1)'}, {transform: 'translate(' + (fl * .78).toFixed(0) + 'px,' + rise.toFixed(0) + 'px) rotate(' + (rot * .6).toFixed(0) + 'deg) scale(.92)', opacity: 1, offset: .42, easing: 'cubic-bezier(.4,0,.85,.55)'},
        {transform: 'translate(' + fl.toFixed(0) + 'px,' + (rise + r(110, 170)).toFixed(0) + 'px) rotate(' + rot.toFixed(0) + 'deg) scale(.8)', opacity: 0}], {delay: HIT, dur: r(1, 1.5), ease: 'linear'});
    });
    bloom(c, X, y, u * 2.6, '255,214,150', HIT - .01, .3);
    c.later(HIT, function () {
      c.shakeList(7, .4, 0); c.cvRing(X, y, 10, Math.min(w * .45, u * 5), .3, '#ffe2b0', 0, .42, 4);
      chips(c, X, y, 46, ['#ffe9c4', '#c9b79a', '#8d7b62', '#5c4d3c'], {a0: -.95, a1: .75, v0: 260, v1: 1150, s0: 1.8, s1: 4.6, g: 1000});
      for (i = 0; i < 26; i++) { var an = r(-.8, .6), v = r(400, 1300); c.add({x: X + r(-rx, rx) * .5, y: y + r(-h, h) * .4, vx: Math.cos(an) * v, vy: Math.sin(an) * v, k: 3, g: 560, s: r(1.8, 3.2), life: r(.3, .7), color: pick(['#fff3d6', '#ffc46a', '#ff9a3c']), glow: true, add: true}); }
      c.spray(X, y, 22, {color: BLOOD, size: 5, dist: u * 3.4, gravity: 150, dur: 1.2, spread: rx * .4, a0: -.9, a1: .7});
      for (i = 0; i < 12; i++) c.add({shape: 'smoke', x: X + r(-rx, rx) * .6, y: y + r(-h, h) * .3, vx: r(60, 420), vy: -r(10, 90), k: 2.2, s: r(12, 24), grow: 34, life: r(.9, 1.7), rgb: i % 3 ? '196,186,170' : '120,110,100', a: .34});
    });
    // края пролома тлеют, из дырочек тянется дымок
    [LJ, RJ].forEach(function (p, side) {
      var glow = p.map(function () { return r(.05, 1); }), wide = p.map(function () { return r(.7, 1.5); });      // край тлеет пятнами: где-то ярко, где-то уже погас
      c.paint(function (g, t) {
        var k = Math.max(0, 1 - t / (T - HIT)), j; g.lineCap = 'round'; g.translate(side ? 9 : 2, 0);
        for (j = 1; j < p.length; j++) {
          var a = Math.max(0, k * (.35 + .65 * glow[j]) - (1 - glow[j]) * t * .9) * (.85 + .15 * Math.sin(t * 17 + j * 2.1));
          if (a <= .02) continue;
          [[7, .22, '#ff6a12'], [1.9, .9, pl ? '#b3400a' : '#ffb768']].forEach(function (q) { g.strokeStyle = q[2]; g.lineWidth = q[0] * wide[j]; g.globalAlpha = q[1] * a; g.beginPath(); g.moveTo(p[j - 1][0], p[j - 1][1]); g.lineTo(p[j][0], p[j][1]); g.stroke(); });
        }
      }, {wait: HIT + .05, life: T - HIT - .05, add: !pl});
      for (i = 0; i < 6; i++) c.add({shape: 'smoke', x: p[i % p.length][0], y: p[i % p.length][1], vx: r(-8, 14), vy: -r(26, 56), wob: 12, s: r(6, 11), grow: 15, life: r(1, 1.7), wait: HIT + r(.1, .8), rgb: '170,160,148', a: .26});
      for (i = 0; i < 9; i++) { var e = p[Math.floor(r(0, p.length))]; c.add({x: e[0], y: e[1], vx: r(-10, 22), vy: -r(14, 60), g: -20, wob: 14, s: r(1.5, 2.6), life: r(.7, 1.4), wait: HIT + r(.1, .9), color: pick(['#ffb347', '#ff7a1a']), glow: true, add: true}); }
    });
    c.later(T + .1, function () { puffs(c, X, h * 1.1, 7, {size: .8, a: .2}); });
  };
  N.buckshot.impactAt = .07; N.buckshot.rings = false;
})();
