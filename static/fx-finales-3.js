/* Перерисованные финалы добивания, третья десятка (первые две — static/fx-finales.js и static/fx-finales-2.js). Подключается после fx-finales-2.js.
   FX.FINALS_NEXT[семейство](c, параметры); прежние сценарии остаются в fx-finales.js для переключателя «Прежняя» в лаборатории.
     Самого оружия финалы не рисуют — только удар и что он делает со строкой (выбор Мастера 21.12.2026); снаряды видно.
     chop    — топоры: тяжёлый клин света сверху оставляет зарубку, миг тишины, строка раскалывается по волокну, как полено (алебарда — наискось)
     strips  — кнут: три щелчка наискось с рубцами, на третьем строка распадается по рубцам на ленты, они закручиваются и опадают
     rubble  — кирка: сквозной пробой, трещины кругами, строка оседает грудой камня; моргенштерн и кистень — два удара с россыпью пробоин;
               праща — камень; «Землетрясение» — строка лопается на глыбы, они ходят волной, последний толчок подбрасывает их и рушит
     pixels  — шквал ударов: серия быстрых ударов, последний отбрасывает строку; «Распад» — короткий зелёный луч, строка обращается в светящуюся пыль
     glass   — подручное оружие: в строку летит табурет, разлетается щепками, строка заваливается набок;
               «Дребезги» — звенящая нота, строка дрожит, как бокал, и лопается крупными осколками, они звенят об пол
     crt     — психический урон: строка двоится толчками, как от головной боли, всё чаще, гаснет с краёв и сжимается в точку, остаётся тающий отпечаток
     rainbow — «Призматические брызги»: семь лучей веером, каждая полоса строки гибнет своим цветом и уроном
     sink    — падение: строка срывается и летит вниз всё быстрее, снизу глухой удар и пыль; утопление: вода поднимается, пузыри, гладь смыкается
     bleed   — кровотечение: строка бледнеет, проступают капли, стекают дорожками, сердцебиение редеет и гаснет
     дыхание — короткий вдох (тень и свет сзади), поток конусом цвета урона, затем финал своего вида урона */
(function () {
  'use strict';
  var FX = window.FX;
  if (!FX || !FX.finish || !FX.h || !FX.FINALS_NEXT || !FX.FINALS) return;
  var H = FX.h, N = FX.FINALS_NEXT, F = FX.FINALS;
  var BLOOD = ['#c0262d', '#7a1015'], DUST = ['rgba(210,205,195,.85)', 'rgba(160,152,140,.85)', 'rgba(110,104,96,.85)'], WOOD = ['#8a6238', '#c49a62', '#5e4126'];
  function r(a, b) { return a + Math.random() * (b - a); }
  function S(s) { return H.ms(s * 1000); }
  function cl(t) { return Math.max(0, Math.min(1, t)); }
  function eo(t) { t = cl(t); return 1 - Math.pow(1 - t, 3); }
  function ei(t) { t = cl(t); return t * t * t; }
  function pick(a) { return a[Math.floor(Math.random() * a.length)]; }
  function tween(c, sec, delay, fn) {
    var t0 = null, total = S(sec), wait = S(delay);
    function frame(now) {
      if (t0 === null) t0 = now + wait;
      var p = Math.max(0, Math.min(1, (now - t0) / total));
      fn(p);
      if (p < 1) c.raf.push(requestAnimationFrame(frame));
    }
    c.raf.push(requestAnimationFrame(frame));
  }
  function showAt(c, node, t) { node.style.visibility = 'hidden'; c.later(t, function () { node.style.visibility = 'visible'; }); }
  function hideAt(c, node, t) { c.later(t, function () { node.style.visibility = 'hidden'; }); }
  function zig(x0, y0, x1, y1, n, amp) {
    var d = 'M' + x0.toFixed(1) + ' ' + y0.toFixed(1), i;
    for (i = 1; i <= n; i++) { var k = i / n; d += ' L' + (x0 + (x1 - x0) * k + (i < n ? r(-amp, amp) : 0)).toFixed(1) + ' ' + (y0 + (y1 - y0) * k + (i < n ? r(-amp, amp) : 0)).toFixed(1); }
    return d;
  }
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

  /* ---------- топоры ---------- */
  N.chop = function (c, o) {
    var w = c.w, h = c.h, diag = !!o.diag, x = w * r(.44, .56), lean = diag ? h * 1.1 : r(-3, 3), base = c.piece(), pl = FX.finPale(c), hit = .2, T = .95, nw = h * (diag ? .5 : .34);
    function ax(k) { return [x + lean - 2 * lean * k, h * k]; }                    // точка на линии удара: 0 — верх строки, 1 — низ
    var top = ax(0), tip = ax(.58), bot = ax(1), glow = pl ? '#8a3a10' : '#ffd9a8';
    var L = [[0, 0], [top[0] - nw, 0], tip, bot, [0, h]], R = [[top[0] + nw, 0], [w, 0], [w, h], bot, tip];
    c.sound('fin-chop');
    // тяжёлый взмах сверху дугой: врубается в строку и оставляет в ней зарубку
    c.hitX = tip[0];
    if (diag) FX.finArc(c, [tip[0] + h * 7.5, -h * .9], [tip[0] + h * 4.6, -h * 4], [tip[0] + h * 4.3, -h * 2.5], tip, {dur: hit, fade: .34, col: '255,226,186'});
    else FX.finArc(c, [tip[0] + h * 3.6, -h * 1.9], [tip[0] + h * .5, -h * 5], [tip[0] + h * 1, -h * 3.2], tip, {dur: hit, fade: .34, col: '255,226,186'});
    c.later(hit, function () {
      base.style.clipPath = polyCss([[0, 0], [top[0] - nw, 0], tip, [top[0] + nw, 0], [w, 0], [w, h], [0, h]]);
      c.cvRing(x, h * .3, 3, h * 2.4, .45, '#ffe9c8', 0, .45, 2.5);
      chips(c, top[0], h * .3, 20, WOOD.concat(DUST), {v0: 160, v1: 460});
      c.spray(x, h * .45, 4, {color: BLOOD, size: 4, dist: 36, gravity: 60, dur: 1});
      c.shakeList(3, .25, 0);
    });
    bloom(c, top[0], 0, h * 1.6, '255,226,186', hit, .3);
    c.anim(base, [{translate: '0 0'}, {translate: '0 6px', offset: .2}, {translate: '0 -2px', offset: .55}, {translate: '0 0'}], {delay: hit, dur: .3});
    c.paint(function (g, t) {                             // края зарубки горят и остывают
      g.globalAlpha = Math.max(0, 1 - t / (T - hit + .1)); g.strokeStyle = glow; g.lineWidth = 2; g.lineJoin = 'round'; g.shadowColor = '#ff9a40'; g.shadowBlur = pl ? 0 : 10;
      g.beginPath(); g.moveTo(top[0] - nw, 0); g.lineTo(tip[0], tip[1]); g.lineTo(top[0] + nw, 0); g.stroke();
    }, {wait: hit, life: T - hit, add: !pl});
    // миг тишины, потом от зарубки вниз по волокну бежит трещина
    var seam = [], si;
    for (si = 0; si <= 6; si++) seam.push([tip[0] + (bot[0] - tip[0]) * si / 6 + (si && si < 6 ? r(-3, 3) : 0), tip[1] + (bot[1] - tip[1]) * si / 6]);
    c.paint(function (g, t) {                             // шов светится, как свежий скол дерева
      var k = eo(t / .38), a = t > T - .5 ? Math.max(0, 1 - (t - T + .5) / .3) : 1, n = 6 * k, j;
      g.strokeStyle = glow; g.lineWidth = 2; g.shadowColor = '#ff9a40'; g.shadowBlur = pl ? 0 : 10; g.globalAlpha = a; g.lineJoin = 'round';
      g.beginPath(); g.moveTo(seam[0][0], seam[0][1]);
      for (j = 1; j <= Math.floor(n); j++) g.lineTo(seam[j][0], seam[j][1]);
      if (n % 1 && seam[Math.ceil(n)]) { var a0 = seam[Math.floor(n)], a1 = seam[Math.ceil(n)], f = n % 1; g.lineTo(a0[0] + (a1[0] - a0[0]) * f, a0[1] + (a1[1] - a0[1]) * f); }
      g.stroke();
    }, {wait: .5, life: T - .5 + .3, add: !pl});
    hideAt(c, base, T);
    [L, R].forEach(function (poly, k) {
      var q = c.piece(poly), side = k ? 1 : -1;
      showAt(c, q, T); q.style.transformOrigin = k ? w + 'px ' + h + 'px' : '0px ' + h + 'px';
      c.anim(q, [{transform: 'none', opacity: 1, easing: 'cubic-bezier(.4,0,.7,.4)'},
        {transform: 'translateX(' + side * 6 + 'px) rotate(' + side * 8 + 'deg)', opacity: 1, offset: .35, easing: 'cubic-bezier(.5,0,.9,.6)'},
        {transform: 'translate(' + side * r(30, 60) + 'px,' + r(70, 110) + 'px) rotate(' + side * r(35, 55) + 'deg)', opacity: 0}], {delay: T, dur: 1.7, ease: 'linear'});
    });
    c.later(T, function () { chips(c, x, h * .5, 14, WOOD, {v0: 60, v1: 240, s1: 2.8}); puffs(c, x, h, 4, {size: .7, a: .22}); });
  };

  /* ---------- кнут ---------- */
  N.strips = function (c) {
    var n = 3, svg = c.svg(), base = c.piece(), slant = c.h * .9, xs = [c.w * .3, c.w * .52, c.w * .74], gap = .34, T = .15 + (n - 1) * gap + .45;
    c.sound('fin-whip');
    xs.forEach(function (x, k) {
      var t0 = .15 + k * gap, a = [x + slant, -2], b = [x - slant, c.h + 2];
      // щелчок: тонкая вспышка наискось и искры там, где хлестнуло
      FX.finArc(c, [a[0] + c.h * 5.5, a[1] - c.h * 1.2], [a[0] + c.h * 1.2, a[1] - c.h * 2.1], [a[0] + c.h * 1.2, a[1] - c.h * 1.75], b, {dur: .1, fade: .18, wait: t0 - .1, col: '255,196,170'});
      if (!k) c.hitX = b[0] + 6;
      c.later(t0, function () {
        c.cvRing(b[0] + 6, b[1] - 4, 2, 30, .9, '#ffe0d0', 0, .3, 2.4); c.spray(x, c.h * .5, 5, {color: BLOOD, size: 3, dist: 34, gravity: 60, dur: .9});
        for (var s = 0; s < 8; s++) { var an = r(0, Math.PI * 2), v = r(220, 520); c.add({x: b[0] + 6, y: b[1] - 4, vx: Math.cos(an) * v, vy: Math.sin(an) * v * .7, k: 5, life: r(.18, .34), s: r(1.4, 2.2), color: '#fff0e0', glow: true, add: true}); }
      });
      c.anim(base, [{translate: '0 0'}, {translate: (k % 2 ? 4 : -4) + 'px 2px', offset: .25}, {translate: '0 0'}], {delay: t0, dur: .16});
      bloom(c, b[0] + 6, b[1] - 6, 22, '255,230,210', t0, .25);
      c.stroke(svg, 'M' + a[0] + ' ' + a[1] + ' L' + b[0] + ' ' + b[1], '#ff7a6a', 2.6, t0, .07, T - t0 + .05);   // рубец
    });
    c.later(.15 + (n - 1) * gap, function () { c.shakeList(2, .2, 0); });
    hideAt(c, base, T);
    c.cut(xs.map(function (x) { return [[x + slant, -4], [x - slant, c.h + 4]]; })).forEach(function (poly, j) {
      var q = c.piece(poly), d = j % 2 ? 1 : -1, sw = r(14, 28);
      showAt(c, q, T);
      // лента закручивается и опадает, покачиваясь
      c.anim(q, [{transform: 'none', opacity: 1},
        {transform: 'translate(' + d * 4 + 'px,6px) rotate(' + d * 10 + 'deg) skewX(' + d * 12 + 'deg)', opacity: 1, offset: .2},
        {transform: 'translate(' + -d * sw + 'px,40px) rotate(' + -d * 24 + 'deg) skewX(' + -d * 20 + 'deg) scaleY(.7)', opacity: .9, offset: .55},
        {transform: 'translate(' + d * sw + 'px,110px) rotate(' + d * 70 + 'deg) skewX(' + d * 30 + 'deg) scaleY(.35)', opacity: 0}], {delay: T + j * .1, dur: 2, ease: 'ease-in'});
    });
  };

  /* ---------- кирка, кистень, праща, «Землетрясение» ---------- */
  function crumble(c, x, y, at, o) {                    // строка оседает грудой: куски ближе к удару падают первыми
    o = o || {};
    c.shards(o.cols || 7, 2).forEach(function (poly) {
      var q = c.piece(poly), cc = q._c, dist = Math.abs(cc[0] - x) / c.w, wait = at + dist * .5 + r(0, .08);
      showAt(c, q, at);
      c.anim(q, [{transform: 'none', opacity: 1, easing: 'cubic-bezier(.5,0,.9,.5)'}, {transform: 'translateY(3px)', opacity: 1, offset: .15, easing: 'cubic-bezier(.5,0,1,.6)'},
        {transform: 'translate(' + ((cc[0] - x) * .12 + r(-8, 8)).toFixed(0) + 'px,' + r(c.h * .8, c.h * 1.6).toFixed(0) + 'px) rotate(' + r(-35, 35).toFixed(0) + 'deg) scale(.85)', opacity: 0}], {delay: wait, dur: 1.2, ease: 'linear'});
    });
    for (var i = 0; i < 18; i++) c.add({shape: 'rect', x: c.w * r(.1, .9), y: c.h * r(.4, 1), vx: r(-30, 30), vy: r(-40, 20), g: 700, k: 1, s: r(1.6, 3.4), spinV: r(-8, 8), life: r(1, 1.6), wait: at + r(.1, .7), color: pick(DUST)});
    puffs(c, x, c.h, 8, {wait: at + .2, spread: .5, a: .3});
  }
  function crackStar(c, svg, x, y, wait, col) {
    var i, rings = [c.h * .5, c.h * 1.1];
    for (i = 0; i < 7; i++) { var a = i / 7 * Math.PI * 2 + r(-.25, .25), l = r(c.w * .1, c.w * .26); c.stroke(svg, zig(x, y, x + Math.cos(a) * l, y + Math.sin(a) * Math.min(l * .55, c.h * .8), 4, 3), col, 1.6, wait + i * .02, .22, 1.2); }
    rings.forEach(function (rr, k) {
      var d = '', j, m = 10;
      for (j = 0; j <= m; j++) { var a2 = j / m * Math.PI * 2, rx = rr * 1.8 * r(.85, 1.15), ry = rr * .55 * r(.85, 1.15); d += (j ? ' L' : 'M') + (x + Math.cos(a2) * rx).toFixed(1) + ' ' + (y + Math.sin(a2) * ry).toFixed(1); }
      c.stroke(svg, d, col, 1.2, wait + .18 + k * .16, .3, 1);
    });
  }
  function holesIn(node, pts) {                         // сквозные пробоины в строке
    var m = pts.map(function (p) { return 'radial-gradient(circle at ' + p[0].toFixed(1) + 'px ' + p[1].toFixed(1) + 'px, transparent ' + p[2].toFixed(1) + 'px, #000 ' + (p[2] + 1).toFixed(1) + 'px)'; }).join(',');
    node.style.webkitMaskImage = node.style.maskImage = m; node.style.webkitMaskComposite = 'source-in'; node.style.maskComposite = 'intersect';
  }
  // «Землетрясение»: по строке бегут трещины, глыбы ходят волной всё сильнее, последний толчок подбрасывает их, и они осыпаются
  function quake(c) {
    var w = c.w, h = c.h, base = c.piece(), svg = c.svg(), pl = FX.finPale(c), T = 1.3, n = 8, tot = T + 1.5, m = 30, lines = [], i, col = pl ? 'rgba(70,44,24,.9)' : '#ffdca0';
    c.sound('fin-quake');
    for (i = 1; i < n; i++) { var x = w * i / n + r(-w * .025, w * .025), s = r(-.5, .5) * h; lines.push([[x + s, -4], [x - s, h + 4]]); }
    lines.forEach(function (ln, k) { c.stroke(svg, zig(ln[0][0], 0, ln[1][0], h, 4, 3), col, 1.8, .04 + k * .06, .12, .3); });
    [-1, 1].forEach(function (d) { c.stroke(svg, zig(w * .5, h, d < 0 ? -6 : w + 6, h + r(-3, 3), 14, 4), col, 1.6, .1, .7, .9); });      // трещина по земле в обе стороны
    base.style.visibility = 'hidden';
    c.cut(lines).sort(function (p, q) { return p[0][0] - q[0][0]; }).forEach(function (poly, j) {
      var q = c.piece(poly), f = [], cx = q._c[0] / w, up = h * r(.7, 1.6), side = r(-26, 26), rot = r(-30, 30), k;
      for (k = 0; k <= m; k++) {                          // волна идёт слева направо и нарастает
        var tt = T * k / m, A = h * (.05 + .4 * Math.pow(tt / T, 1.4)), ph = tt * Math.PI * 2 * 2.3 - cx * 5.2;
        f.push({transform: 'translate(' + (Math.cos(ph * 1.7 + j) * A * .16).toFixed(1) + 'px,' + (Math.sin(ph) * A * (k ? 1 : 0)).toFixed(1) + 'px) rotate(' + (Math.cos(ph) * A * .22 * (k ? 1 : 0)).toFixed(2) + 'deg)', opacity: 1, offset: tt / tot, easing: 'linear'});
      }
      f[m].easing = 'cubic-bezier(.15,.8,.4,1)';
      f.push({transform: 'translate(' + side * .4 + 'px,' + -up + 'px) rotate(' + rot * .4 + 'deg)', opacity: 1, offset: (T + .24) / tot, easing: 'cubic-bezier(.55,0,.9,.55)'});
      f.push({transform: 'translate(' + side + 'px,' + r(h * 2.2, h * 3.2) + 'px) rotate(' + rot * 1.6 + 'deg)', opacity: 0, offset: (T + .24 + r(.75, 1.05)) / tot});
      f.push({transform: 'translate(' + side + 'px,' + h * 3.2 + 'px)', opacity: 0});
      c.anim(q, f, {dur: tot, ease: 'linear'});
    });
    c.shakeList(3, T, 0); c.later(T, function () { c.shakeList(6, .5, 0); });
    for (i = 0; i < 34; i++) c.add({shape: 'rect', x: w * r(.03, .97), y: h, vx: r(-40, 40), vy: -r(90, 240) * (.5 + i / 34), g: 760, k: .6, s: r(1.8, 3.8), spinV: r(-12, 12), life: r(.6, 1), wait: i / 34 * T, color: pick(DUST)});      // камешки скачут по земле
    for (i = 0; i < 7; i++) puffs(c, w * r(.05, .95), h, 2, {wait: i / 7 * T, v0: 40, v1: 160, size: .8, a: .26});
    c.later(T, function () {
      c.cvRing(w * .5, h, 6, w * .62, .16, '#ffe9c0', 0, .6, 3);
      chips(c, w * .28, h * .6, 16, DUST, {v0: 180, v1: 520}); chips(c, w * .72, h * .6, 16, DUST, {v0: 180, v1: 520});
      puffs(c, w * .3, h * 1.1, 9, {size: 1.2}); puffs(c, w * .7, h * 1.1, 9, {size: 1.2});
    });
    puffs(c, w * .5, h * 2, 10, {wait: T + .75, spread: .4, size: 1.1, a: .24});      // обломки легли — облако пыли
  }
  N.rubble = function (c, o) {
    if (o.more === 2) return quake(c);
    var base = c.piece(), svg = c.svg(), y = c.h * .5, x = c.w * r(.42, .58), pl = FX.finPale(c), col = pl ? 'rgba(30,24,20,.9)' : '#ffe9c0';
    if (o.color || (o.more == null && !o.snd)) {          // праща (у неё нет своих параметров): камень прилетает и пробивает
      c.sound('fin-sling'); c.hitX = x;
      c.paint(function (g, t) { var u = t / .22, px = -40 + (x + 40) * u, py = y - 30 * Math.sin(u * Math.PI) * .6;
        if (u > 1) return; g.fillStyle = '#9a9488'; g.beginPath(); g.arc(px, py, 4.5, 0, 7); g.fill(); }, {life: .23});
      c.later(.22, function () { c.cvRing(x, y, 2, 40, .6, '#fff3d0', 0, .4, 2); chips(c, x, y, 10, DUST); c.shakeList(2, .2, 0); });
      crackStar(c, svg, x, y, .22, col); hideAt(c, base, .85); crumble(c, x, y, .85, {cols: 6});
      return;
    }
    // кирка бьёт один раз и пробивает строку насквозь; моргенштерн и кистень — дважды, от шипов остаётся россыпь пробоин
    var twice = o.more === 1, hits = twice ? [[x - c.w * .16, .35], [x + c.w * .12, .95]] : [[x, .22]], last = hits[hits.length - 1][1], open = [];
    c.sound(twice ? 'fin-flail' : 'fin-rubble');
    hits.forEach(function (hh, k) {
      var d = k ? 1 : -1, H1 = c.h, X = hh[0], i, a;
      if (!k) c.hitX = X;
      if (twice) FX.finArc(c, [X + d * H1 * 6, -H1 * .6], [X + d * H1 * 3, -H1 * 4.8], [X + d * H1 * 2.8, -H1 * 3.3], [X, y], {dur: .26, fade: .28, wait: hh[1] - .26, col: '255,232,190'});
      else FX.finArc(c, [X + H1 * 3, -H1 * 2.2], [X + H1 * .5, -H1 * 4.2], [X + H1 * .8, -H1 * 3.1], [X, y], {dur: .2, fade: .26, wait: hh[1] - .2, col: '255,232,190'});
      c.later(hh[1], function () {
        if (twice) for (i = 0; i < 7; i++) { a = i / 6 * Math.PI * 2; open.push([hh[0] + (i < 6 ? Math.cos(a) * c.h * .62 : 0), y + (i < 6 ? Math.sin(a) * c.h * .28 : 0), i < 6 ? 2.6 : 4]); }
        else open.push([hh[0], y, c.h * .16]);
        holesIn(base, open);
        c.cvRing(hh[0], y, 3, c.h * (twice ? 2.6 : 2), .45, '#fff3d0', 0, .45, twice ? 3.5 : 2.5); chips(c, hh[0], y, twice ? 18 : 14, DUST, {v1: twice ? 540 : 460}); c.shakeList(k ? 5 : 3, .25, 0);
      });
      c.anim(base, [{translate: '0 0'}, {translate: -d * (twice ? 5 : 2) + 'px ' + (twice ? 6 : 4) + 'px', offset: .2}, {translate: d * 2 + 'px -1px', offset: .55}, {translate: '0 0'}], {delay: hh[1], dur: .28});
      crackStar(c, svg, hh[0], y, hh[1], col);
      bloom(c, hh[0], y, twice ? 40 : 28, '255,243,208', hh[1], .32);
    });
    hideAt(c, base, last + .6); crumble(c, hits[0][0], y, last + .6);
  };

  /* ---------- шквал ударов и «Распад» ---------- */
  N.pixels = function (c, o) {
    var base = c.piece(), i;
    if (o.snd === 'disintegrate') {
      c.sound('fin-disintegrate');
      var x = c.w * r(.38, .5), y = c.h * .5, src = [x - c.w * .6, -c.h * 4], R = Math.hypot(Math.max(x, c.w - x), c.h) + 6, fade = 1.9, t1 = .3, beam = .44, cur = 0;
      c.paint(function (g, t) {                          // луч бьёт коротко: вспыхнул и погас, дальше строка рассыпается сама
        var a = t < .05 ? t / .05 : t > t1 ? Math.max(0, 1 - (t - t1) / (beam - t1)) : 1;
        g.globalCompositeOperation = 'lighter'; g.lineCap = 'round';
        [[7, .18], [3, .5], [1.2, 1]].forEach(function (w) { g.globalAlpha = a * w[1]; g.strokeStyle = w[1] === 1 ? '#eaffef' : '#7dff9a'; g.lineWidth = w[0]; g.shadowColor = '#7dff9a'; g.shadowBlur = 12;
          g.beginPath(); g.moveTo(src[0], src[1]); g.lineTo(x, y); g.stroke(); });
      }, {life: beam, add: true});
      bloom(c, x, y, 34, '125,255,154', .04, .6);
      tween(c, fade, t1, function (k) {
        cur = R * (k < 1 ? Math.pow(k, .8) : 1.05);
        var m = 'radial-gradient(circle at ' + x.toFixed(1) + 'px ' + y.toFixed(1) + 'px, transparent ' + cur.toFixed(1) + 'px, #000 ' + (cur + 3).toFixed(1) + 'px)';
        base.style.webkitMaskImage = base.style.maskImage = m;
      });
      c.paint(function (g, t) {                          // светящаяся кромка распада
        var k = cl((t) / fade), rr = R * Math.pow(k, .8); if (k >= 1 || rr < 1) return;
        g.globalCompositeOperation = 'lighter'; g.save(); g.beginPath(); g.rect(-2, -2, c.w + 4, c.h + 4); g.clip();
        g.strokeStyle = '#9fffc0'; g.lineWidth = 2; g.shadowColor = '#7dff9a'; g.shadowBlur = 10; g.globalAlpha = .9;
        g.beginPath(); g.arc(x, y, rr + 1.5, 0, 7); g.stroke(); g.restore();
      }, {wait: t1, life: fade, add: true});
      for (i = 0; i < 90; i++) (function (i) {          // пыль срывается с кромки и уходит по ветру
        var tt = t1 + fade * Math.pow(i / 90, 1.1), rr = R * Math.pow(i / 90, .8), a = r(0, Math.PI * 2), px = x + Math.cos(a) * rr, py = y + Math.sin(a) * rr;
        if (px < 0 || px > c.w || py < 0 || py > c.h) { px = Math.max(2, Math.min(c.w - 2, px)); py = Math.max(2, Math.min(c.h - 2, py)); }
        c.add({x: px, y: py, vx: r(30, 110), vy: -r(10, 60), wob: 18, k: .8, s: r(1.2, 2.6), life: r(1, 1.8), wait: tt, color: pick(['#7dff9a', '#c8ffd6', '#eaffef']), glow: true, add: true, a: .9});
      })(i);
      return;
    }
    // шквал: шесть быстрых ударов, строка вминается, последний отбрасывает её
    c.sound('fin-pixels');
    // такт ударов постоянный — под него сведён звук (fin-pixels: удары на 0,05, 0,19, 0,31, 0,46, 0,58, 0,72 и 0,92 с)
    var hits = [], T = .92, f = [{transform: 'none', offset: 0}];
    [.05, .19, .31, .46, .58, .72].forEach(function (t, j) { hits.push([c.w * (j % 2 ? r(.52, .85) : r(.15, .48)), c.h * r(.3, .7), t]); });
    hits.push([c.w * .5, c.h * .5, T]);
    hits.forEach(function (hh, k) {
      var last = k === hits.length - 1, sz = last ? 34 : 18;
      c.later(hh[2], function () {
        c.cvRing(hh[0], hh[1], 2, sz * 1.4, .7, '#ffe9a0', 0, .3, last ? 3 : 2);
        for (var s = 0; s < (last ? 12 : 6); s++) { var a = r(0, Math.PI * 2), v = r(200, 500); c.add({x: hh[0], y: hh[1], vx: Math.cos(a) * v, vy: Math.sin(a) * v * .6, k: 5, life: r(.2, .4), s: r(1.4, 2.4), color: '#fff3c0', glow: true, add: true}); }
        if (last) c.shakeList(4, .3, 0);
      });
      c.paint(function (g, tt) {                         // звёздочка удара кулака
        var k2 = tt / .22, a = 1 - k2, rr = sz * (.4 + .6 * eo(k2));
        g.globalCompositeOperation = 'lighter'; g.globalAlpha = a; g.strokeStyle = '#fff3c0'; g.lineWidth = 2; g.lineCap = 'round';
        for (var s = 0; s < 8; s++) { var sa = s / 8 * Math.PI * 2 + .2; g.beginPath(); g.moveTo(hh[0] + Math.cos(sa) * rr * .35, hh[1] + Math.sin(sa) * rr * .35 * .6); g.lineTo(hh[0] + Math.cos(sa) * rr, hh[1] + Math.sin(sa) * rr * .6); g.stroke(); }
      }, {wait: hh[2], life: .22, add: true});
      if (!last) { var dx = (hh[0] < c.w / 2 ? 1 : -1) * r(2, 5); f.push({transform: 'translate(' + dx + 'px,' + r(-2, 3).toFixed(1) + 'px) scale(.985,.95)', offset: hh[2] / (T + 1.6)}, {transform: 'none', offset: (hh[2] + .06) / (T + 1.6)}); }
    });
    f.push({transform: 'translate(-6px,0) scale(.97,.9)', offset: T / (T + 1.6)});
    f.push({transform: 'translate(' + c.w * .12 + 'px,-' + c.h * .5 + 'px) rotate(6deg) scale(.95)', offset: (T + .35) / (T + 1.6), opacity: 1});
    f.push({transform: 'translate(' + c.w * .2 + 'px,' + c.h * 2.2 + 'px) rotate(22deg) scale(.85)', opacity: 0});
    f.forEach(function (k) { if (k.opacity == null) k.opacity = 1; });
    c.anim(base, f, {dur: T + 1.6, ease: 'linear'});
    c.later(T + .9, function () { puffs(c, c.w * .6, c.h * 1.4, 6, {a: .25}); });
  };

  /* ---------- подручное оружие и «Дребезги» ---------- */
  N.glass = function (c, o) {
    var base = c.piece(), x = c.w * r(.42, .58), y = c.h * .5, i;
    if (o.snd === 'glass') {                              // «Дребезги»: звенящая нота, строка дрожит, как бокал, и лопается
      c.sound('fin-glass');
      var T = 1.05;
      for (i = 0; i < 5; i++) c.cvRing(x, y, 4, c.h * (1.4 + i * .5), .5, i % 2 ? '#cfe6ff' : '#ffffff', i * .2, .6, 1.6);
      var f = [], n = 40;
      for (i = 0; i <= n; i++) { var k = i / n, amp = 3.5 * k * k; f.push({transform: 'translate(' + (i % 2 ? amp : -amp).toFixed(2) + 'px,0) scale(' + (1 + .012 * k * (i % 2 ? 1 : -1)).toFixed(3) + ')', filter: 'brightness(' + (1 + k * .5).toFixed(2) + ')'}); }
      c.anim(base, f, {dur: T, ease: 'linear'});
      c.paint(function (g, t) {                          // звуковая волна бежит по строке
        var k = (t % .35) / .35, px = c.w * k; g.globalCompositeOperation = 'lighter';
        var gr = g.createLinearGradient(px - 40, 0, px + 40, 0); gr.addColorStop(0, 'rgba(207,230,255,0)'); gr.addColorStop(.5, 'rgba(230,244,255,' + (.35 * (t / T)).toFixed(2) + ')'); gr.addColorStop(1, 'rgba(207,230,255,0)');
        g.fillStyle = gr; g.fillRect(px - 40, 0, 80, c.h);
      }, {life: T, add: true});
      hideAt(c, base, T);
      c.later(T, function () { c.cvRing(x, y, 4, c.w * .6, .25, '#ffffff', 0, .5, 3); bloom(c, x, y, c.h * 2, '235,245,255', 0, .35); c.shakeList(2, .2, 0); });
      c.shards(5, 1).forEach(function (poly) {
        var q = c.piece(poly), cc = q._c, dx = (cc[0] - x) * r(.25, .6), up = r(20, 60), land = c.h * r(1.8, 2.6), rot = r(-80, 80), dur = 1.5;
        showAt(c, q, T); q.style.filter = 'brightness(1.25) saturate(.7)';
        c.anim(q, [{transform: 'none', opacity: 1}, {transform: 'translate(' + (dx * .5).toFixed(0) + 'px,-' + up.toFixed(0) + 'px) rotate(' + (rot * .4).toFixed(0) + 'deg)', opacity: 1, offset: .3, easing: 'cubic-bezier(.4,0,1,.6)'},
          {transform: 'translate(' + dx.toFixed(0) + 'px,' + land.toFixed(0) + 'px) rotate(' + rot.toFixed(0) + 'deg)', opacity: 1, offset: .82}, {transform: 'translate(' + dx.toFixed(0) + 'px,' + land.toFixed(0) + 'px) rotate(' + rot.toFixed(0) + 'deg)', opacity: 0}], {delay: T, dur: dur, ease: 'linear'});
        c.later(T + dur * .82, function () {             // осколок звенит об пол: искорка и крошка
          bloom(c, cc[0] + dx, cc[1] + land, 10, '235,245,255', 0, .25);
          for (var s = 0; s < 4; s++) c.add({x: cc[0] + dx, y: cc[1] + land, vx: r(-80, 80), vy: -r(60, 160), g: 600, k: 1, s: r(1, 2), life: r(.3, .6), color: '#eaf5ff', glow: true, add: true});
        });
      });
      return;
    }
    // подручное: летит табурет, разлетается щепками, строка заваливается набок
    c.sound('fin-stool');
    c.hitX = x;
    var fly = .32, s0 = [x - Math.min(c.w * .45, 320), -c.h * 1.2], u0 = c.h / 34;
    c.paint(function (g, t) {
      var u = t / fly; if (u > 1) return;
      var px = s0[0] + (x - s0[0]) * u, py = s0[1] + (y - s0[1]) * u - Math.sin(u * Math.PI) * c.h * .8;
      g.save(); g.translate(px, py); g.rotate(-1.2 + u * 4.2); g.scale(u0, u0);
      g.fillStyle = '#8a6238'; g.fillRect(-17, -12, 34, 7);                                   // сиденье
      g.fillStyle = '#c49a62'; g.fillRect(-17, -12, 34, 2);
      g.fillStyle = '#5e4126'; g.fillRect(-14, -5, 5, 18); g.fillRect(9, -5, 5, 18); g.fillRect(-12, 5, 24, 3);   // ножки и перекладина
      g.restore();
      g.globalAlpha = .35 * (1 - u); g.strokeStyle = '#c49a62'; g.lineWidth = 2;               // след полёта
      g.beginPath(); g.moveTo(s0[0], s0[1]); g.quadraticCurveTo((s0[0] + px) / 2, Math.min(s0[1], py) - c.h * .5, px, py); g.stroke();
    }, {life: fly + .01});
    c.later(fly, function () {
      c.cvRing(x, y, 3, c.h * 2.2, .5, '#ffe9c8', 0, .45, 2.5);
      chips(c, x, y, 22, WOOD, {a0: -Math.PI, a1: .3, v0: 120, v1: 520, s0: 1.6, s1: 4});
      c.shakeList(3, .25, 0);
    });
    base.style.transformOrigin = c.w + 'px ' + c.h + 'px';
    c.anim(base, [{transform: 'none', opacity: 1}, {transform: 'none', opacity: 1, offset: fly / 2.2},
      {transform: 'translateX(5px) rotate(-3deg)', opacity: 1, offset: (fly + .12) / 2.2, easing: 'cubic-bezier(.5,0,.9,.5)'},
      {transform: 'translate(10px,6px) rotate(-14deg)', opacity: 1, offset: (fly + .7) / 2.2, easing: 'cubic-bezier(.6,0,1,.6)'},
      {transform: 'translate(20px,' + c.h * 2 + 'px) rotate(-38deg)', opacity: 0}], {dur: 2.2, ease: 'linear'});
    c.later(fly + 1.1, function () { puffs(c, c.w * .7, c.h * 1.6, 6, {a: .24}); });
  };

  /* ---------- психический урон ---------- */
  N.crt = function (c) {
    var w = c.w, h = c.h, base = c.piece(), ghosts = [c.piece(), c.piece()], pl = FX.finPale(c), fx = w * r(.45, .55), fy = h * .5, T = 1.7, beats = [.1, .55, .95, 1.25, 1.45, 1.6], i;
    c.sound('fin-crt');
    // пульс головной боли: с каждым толчком, всё чаще и сильнее, двойники строки отскакивают в стороны
    ghosts.forEach(function (gq, k) {
      var d = k ? 1 : -1, f = [{transform: 'none', opacity: 0, offset: 0}];
      gq.style.mixBlendMode = pl ? 'multiply' : 'screen'; gq.style.filter = k ? 'hue-rotate(150deg) saturate(2.4) brightness(1.3)' : 'hue-rotate(-60deg) saturate(2.4) brightness(1.3)';
      beats.forEach(function (b, j) {
        var a = 6 + j * 3.2, v = j % 2 ? 1 : -1;
        f.push({transform: 'translate(' + d * 1.5 + 'px,0px)', opacity: j ? .3 : 0, offset: b / T, easing: 'cubic-bezier(.1,.9,.3,1)'});
        f.push({transform: 'translate(' + (d * a).toFixed(1) + 'px,' + (d * v * (1 + j * .5)).toFixed(1) + 'px) skewX(' + (d * v * (3 + j)).toFixed(1) + 'deg)', opacity: .9, offset: (b + .045) / T, easing: 'cubic-bezier(.3,0,.5,1)'});
      });
      f.push({transform: 'translate(' + d * 4 + 'px,0px)', opacity: .5});
      c.anim(gq, f, {dur: T, ease: 'linear'});
      c.anim(gq, [{opacity: .5}, {opacity: 0}], {delay: T, dur: .2});
    });
    var bf = [{transform: 'none', filter: 'brightness(1) blur(0px)', offset: 0}];
    beats.forEach(function (b, j) {
      bf.push({transform: 'none', filter: 'brightness(' + (1 - j * .07).toFixed(2) + ') blur(' + (j * .12).toFixed(2) + 'px)', offset: b / T});
      bf.push({transform: 'scale(' + (1 + .006 * (j + 1)).toFixed(3) + ',' + (1 + .05 * (j + 1)).toFixed(3) + ') skewX(' + (j % 2 ? 1 : -1) * (1 + j) + 'deg)', filter: 'brightness(1.7) blur(' + (.3 + j * .15).toFixed(2) + 'px)', offset: (b + .045) / T});
    });
    bf.push({transform: 'none', filter: 'brightness(.7) blur(.8px)'});
    c.anim(base, bf, {dur: T, ease: 'linear'});
    beats.forEach(function (b, j) { c.cvRing(fx, fy, 6, w * (.1 + j * .035), h * .9 / (w * (.1 + j * .035)), j % 2 ? '#7affff' : '#ff7ad9', b, .42, 2.2); bloom(c, fx, fy, h * (.7 + j * .16), j % 2 ? '122,255,255' : '255,122,217', b, .26); });
    // зрение сужается: с обоих концов строка тонет в темноте, видна только середина
    function narrow(node, k) {
      var l = fx * .42 * k, rt = w - (w - fx) * .42 * k, e = w * .07, m = 'linear-gradient(90deg, transparent ' + (l - e).toFixed(0) + 'px, #000 ' + (l + e).toFixed(0) + 'px, #000 ' + (rt - e).toFixed(0) + 'px, transparent ' + (rt + e).toFixed(0) + 'px)';
      node.style.webkitMaskImage = node.style.maskImage = k > 0 ? m : 'none';
    }
    tween(c, T, 0, function (k) { var u = Math.pow(k, 1.3); narrow(base, u); narrow(ghosts[0], u); narrow(ghosts[1], u); });
    // отпечаток силуэта остаётся и тает дымкой
    var imp = c.piece(); showAt(c, imp, T); narrow(imp, .8); imp.style.filter = 'grayscale(1) brightness(1.7) blur(.6px)';
    c.anim(imp, [{opacity: 0, transform: 'none'}, {opacity: .35, offset: .1}, {opacity: 0, transform: 'translateY(-' + h * .5 + 'px) scale(1.04)', filter: 'grayscale(1) brightness(1.7) blur(4px)'}], {delay: T, dur: 2});
    // строка сжимается в точку
    var col = c.piece(); showAt(c, col, T); hideAt(c, base, T); narrow(col, 1);
    col.style.transformOrigin = fx + 'px ' + fy + 'px';
    c.anim(col, [{transform: 'none', opacity: 1, filter: 'saturate(.4)'}, {transform: 'scale(.3,.6)', opacity: 1, offset: .45, filter: 'saturate(.2) brightness(1.4)'}, {transform: 'scale(.01)', opacity: 0, filter: 'brightness(3)'}], {delay: T, dur: .65, ease: 'cubic-bezier(.6,0,.9,.4)'});
    c.later(T + .62, function () { bloom(c, fx, fy, 44, '255,122,217', 0, .5); c.cvRing(fx, fy, 2, 34, 1, '#7affff', 0, .45, 2); c.spray(fx, fy, 10, {color: ['#ff7ad9', '#7affff', '#ffffff'], size: 2.6, dist: 60, dur: .7, glow: true}); });
    for (i = 0; i < 8; i++) c.add({shape: 'smoke', x: w * r(.2, .8), y: h * r(.3, .7), vx: r(-10, 10), vy: -r(14, 34), grow: 16, s: r(12, 20), life: r(1.4, 2), wait: T + .2 + i * .1, rgb: '200,190,220', a: .18, k: .4});
  };

  /* ---------- «Призматические брызги» ---------- */
  N.rainbow = function (c) {
    var cols = ['#ff4040', '#ff9a30', '#ffe040', '#55e070', '#40a8ff', '#5a4aff', '#b04aff'], n = 7, src = [-c.w * .25, c.h * .5], i, lines = [], T = .5;
    c.sound('fin-rainbow');
    for (i = 1; i < n; i++) lines.push([[-10, c.h * i / n], [c.w + 10, c.h * i / n]]);
    var base = c.piece(); hideAt(c, base, T);
    // веер лучей из одной точки, каждый в свою полосу
    c.paint(function (g, t) {
      var a = t < .1 ? t / .1 : t < T + .25 ? 1 : Math.max(0, 1 - (t - T - .25) / .3);
      g.globalCompositeOperation = 'lighter'; g.lineCap = 'round';
      for (var j = 0; j < n; j++) {
        var ty = c.h * (j + .5) / n, len = cl((t - j * .03) / .25);
        g.globalAlpha = a * .8; g.strokeStyle = cols[j]; g.lineWidth = c.h / n * .9; g.shadowColor = cols[j]; g.shadowBlur = 10;
        g.beginPath(); g.moveTo(src[0], src[1]); g.lineTo(src[0] + (c.w * r(.6, .62) - src[0]) * len, src[1] + (ty - src[1]) * len); g.stroke();
      }
    }, {life: T + .6, add: true});
    bloom(c, 0, src[1], c.h * 1.4, '255,255,255', 0, .5);
    c.cut(lines).forEach(function (poly, j) {
      var q = c.piece(poly), cc = q._c, d0 = T + j * .08, tint = c.node('fxf-tint', 'background:' + cols[j] + ';clip-path:' + polyCss(poly) + ';opacity:0');
      showAt(c, q, T);
      c.anim(tint, [{opacity: 0}, {opacity: .55, offset: .15}, {opacity: 0}], {delay: d0 - .1, dur: .8});
      var A = [
        function () {                                     // красная — сгорает
          c.anim(q, [{filter: 'none', opacity: 1}, {filter: 'sepia(1) saturate(3) brightness(1.4)', opacity: 1, offset: .3}, {filter: 'brightness(.2) sepia(1)', opacity: 0, transform: 'translateY(-6px)'}], {delay: d0, dur: 1.4});
          for (var s = 0; s < 14; s++) c.add({shape: 'flame', x: c.w * r(.05, .95), y: cc[1], vx: r(-10, 10), vy: -r(40, 90), s: r(6, 12), life: r(.4, .8), wait: d0 + r(0, .7), c0: '#fff4c8', color: '#ff6a2a', add: true, a: .7});
        },
        function () {                                     // оранжевая — стекает кислотой
          q.style.transformOrigin = '50% 0'; c.anim(q, [{transform: 'none', filter: 'none', opacity: 1}, {transform: 'scaleY(2.2) translateY(6px)', filter: 'sepia(1) hue-rotate(20deg) saturate(2)', opacity: .8, offset: .55}, {transform: 'scaleY(4) translateY(14px)', opacity: 0}], {delay: d0, dur: 1.5, ease: 'ease-in'});
          for (var s = 0; s < 10; s++) c.add({x: c.w * r(.05, .95), y: cc[1] + 3, vy: r(10, 40), g: 400, s: r(2, 3.4), life: r(.6, 1), wait: d0 + r(.2, .9), color: '#ffa030'});
        },
        function () {                                     // жёлтая — трещит молнией и чернеет
          var bolt = []; for (var s = 0; s <= 14; s++) bolt.push([c.w * s / 14, cc[1] + r(-3, 3)]);
          c.paint(function (g, t) { if (t > .45 || (t * 20 | 0) % 2) return; g.globalCompositeOperation = 'lighter'; g.strokeStyle = '#fff7b0'; g.lineWidth = 1.6; g.shadowColor = '#ffe040'; g.shadowBlur = 10;
            g.beginPath(); bolt.forEach(function (p, k) { g[k ? 'lineTo' : 'moveTo'](p[0], p[1] + r(-1.5, 1.5)); }); g.stroke(); }, {wait: d0, life: .45, add: true});
          c.anim(q, [{filter: 'brightness(2.4)', opacity: 1}, {filter: 'brightness(.25)', opacity: 1, offset: .4}, {filter: 'brightness(.15)', opacity: 0, transform: 'translateY(30px) rotate(3deg)'}], {delay: d0, dur: 1.5, ease: 'ease-in'});
        },
        function () {                                     // зелёная — увядает ядом
          c.anim(q, [{filter: 'none', opacity: 1, transform: 'none'}, {filter: 'sepia(1) hue-rotate(50deg) saturate(2) brightness(.8)', opacity: 1, offset: .4, transform: 'skewX(6deg)'}, {filter: 'sepia(1) hue-rotate(50deg) brightness(.4)', opacity: 0, transform: 'translateY(16px) skewX(14deg) scaleY(.5)'}], {delay: d0, dur: 1.6});
          for (var s = 0; s < 5; s++) c.add({shape: 'smoke', x: c.w * r(.1, .9), y: cc[1], vx: r(-10, 10), vy: -r(10, 26), grow: 14, s: r(8, 14), life: r(1, 1.5), wait: d0 + r(0, .5), rgb: '110,200,100', a: .25, k: .5});
        },
        function () {                                     // синяя — леденеет и раскалывается
          c.anim(q, [{filter: 'none', opacity: 1}, {filter: 'saturate(.3) brightness(1.5) hue-rotate(180deg)', opacity: 1, offset: .35}, {filter: 'saturate(.3) brightness(1.5) hue-rotate(180deg)', opacity: 0, transform: 'translateY(26px)'}], {delay: d0, dur: 1.4, ease: 'ease-in'});
          c.later(d0 + .5, function () { for (var s = 0; s < 10; s++) c.add({shape: 'flake', x: c.w * r(.05, .95), y: cc[1], vx: r(-40, 40), vy: -r(10, 60), g: 300, s: r(2, 3.5), spinV: r(-10, 10), life: r(.8, 1.2), color: '#cfeeff', glow: true, add: true}); });
        },
        function () {                                     // синевато-фиолетовая — каменеет и осыпается
          c.anim(q, [{filter: 'none', opacity: 1}, {filter: 'grayscale(1) contrast(1.3) brightness(.85)', opacity: 1, offset: .35}, {filter: 'grayscale(1) brightness(.85)', opacity: 1, offset: .6}, {filter: 'grayscale(1)', opacity: 0, transform: 'translateY(20px)'}], {delay: d0, dur: 1.8});
          c.later(d0 + 1, function () { for (var s = 0; s < 14; s++) c.add({shape: 'rect', x: c.w * r(.05, .95), y: cc[1], vx: r(-20, 20), vy: r(-30, 10), g: 700, s: r(1.4, 2.8), spinV: r(-8, 8), life: r(.7, 1.1), color: pick(DUST)}); });
        },
        function () {                                     // фиолетовая — уходит в другой план
          q.style.transformOrigin = '50% 50%';
          c.anim(q, [{transform: 'none', filter: 'none', opacity: 1}, {transform: 'scaleX(1.02)', filter: 'hue-rotate(260deg) brightness(1.6)', opacity: 1, offset: .3}, {transform: 'scaleX(.01) scaleY(.4)', filter: 'brightness(3)', opacity: 0}], {delay: d0, dur: 1.1, ease: 'cubic-bezier(.7,0,.9,.4)'});
          c.later(d0 + 1, function () { bloom(c, c.w / 2, cc[1], 18, '220,160,255', 0, .4); for (var s = 0; s < 8; s++) c.add({x: c.w / 2, y: cc[1], vx: r(-90, 90), vy: r(-90, 90), k: 3, s: r(1.4, 2.4), life: r(.4, .8), color: '#e6c8ff', glow: true, add: true}); });
        }
      ];
      A[j % 7]();
    });
  };

  /* ---------- падение и утопление ---------- */
  N.sink = function (c, o) {
    var base = c.piece(), i;
    if (o.ladder === 'ice') {                             // утопление
      c.sound('fin-drown');
      var rise = 1.9, sink = 2.4, bubbles = [];
      c.anim(base, [{transform: 'none', filter: 'none', opacity: 1}, {transform: 'translateY(3px)', filter: 'hue-rotate(170deg) saturate(.6) brightness(.85)', opacity: .9, offset: .55},
        {transform: 'translateY(' + c.h * .7 + 'px) scale(.96)', filter: 'hue-rotate(190deg) saturate(.4) brightness(.5) blur(1.5px)', opacity: 0}], {delay: .2, dur: sink, ease: 'ease-in'});
      c.paint(function (g, t) {                          // вода поднимается по строке, гладь качается, потом смыкается и светлеет
        var lv = c.h * (1 - eo(cl(t / rise)) * 1.08), fade = t > 3 ? cl((t - 3) / .8) : 0, k;
        var wg = g.createLinearGradient(0, lv, 0, c.h + 6); wg.addColorStop(0, 'rgba(80,140,200,' + (.42 * (1 - fade)).toFixed(3) + ')'); wg.addColorStop(1, 'rgba(14,40,80,' + (.78 * (1 - fade)).toFixed(3) + ')');
        g.fillStyle = wg; g.beginPath(); g.moveTo(-6, c.h + 6);
        for (k = 0; k <= 24; k++) { var px = -6 + (c.w + 12) * k / 24; g.lineTo(px, lv + Math.sin(k * .8 + t * 6) * 2.2 * (1 - cl((t - rise) / 1.2))); }
        g.lineTo(c.w + 6, c.h + 6); g.closePath(); g.fill();
        g.strokeStyle = 'rgba(190,225,255,' + (.7 * (1 - fade)).toFixed(3) + ')'; g.lineWidth = 1.4; g.beginPath();
        for (k = 0; k <= 24; k++) { var px2 = -6 + (c.w + 12) * k / 24; g[k ? 'lineTo' : 'moveTo'](px2, lv + Math.sin(k * .8 + t * 6) * 2.2 * (1 - cl((t - rise) / 1.2))); }
        g.stroke();
      }, {life: 3.8});
      for (i = 0; i < 26; i++) c.add({x: c.w * r(.05, .95), y: c.h * r(.6, 1), vy: -r(20, 50), wob: 14, k: .3, s: r(2, 4.5), life: r(.6, 1.2), wait: r(.2, 2.4), color: 'rgba(200,232,255,.85)', a: .8});
      c.later(2.7, function () { c.cvRing(c.w * .5, -1, 2, 30, .25, '#cfe6ff', 0, .6, 1.5); });
      c.later(3.2, function () { c.cvRing(c.w * .55, -1, 1, 10, .5, '#ffffff', 0, .3, 1.2); });   // последний пузырь
      return;
    }
    // падение: край строки проседает, она срывается и летит в глубину всё быстрее до самого удара о дно
    c.sound('fin-sink');
    var w = c.w, h = c.h, edge = .34, land = 1.35, deep = h * 2.7, m = 18, f = [{transform: 'none', opacity: 1, offset: 0, easing: 'cubic-bezier(.4,0,.8,.6)'}], k;
    base.style.transformOrigin = '50% 50%';
    f.push({transform: 'translateY(' + (h * .1).toFixed(1) + 'px) rotate(1.6deg)', opacity: 1, offset: edge / land, easing: 'linear'});
    for (k = 1; k <= m; k++) { var u = k / m, p = Math.pow(u, 2.1); f.push({transform: 'translateY(' + (h * .1 + (deep - h * .1) * p).toFixed(1) + 'px) scale(' + (1 - .86 * p).toFixed(3) + ') rotate(' + (1.6 + 9 * p).toFixed(2) + 'deg)', opacity: k < m ? 1 : .9, offset: (edge + (land - edge) * u) / land, easing: 'linear'}); }
    c.anim(base, f, {dur: land, ease: 'linear'}); hideAt(c, base, land);
    for (i = 0; i < 14; i++) c.add({x: w * r(.06, .94), y: h * r(.8, 1), vx: r(-16, 16), vy: r(20, 90), g: 700, s: r(1.6, 3), life: r(.5, .9), wait: r(0, edge), color: pick(DUST), shape: 'rect', spinV: r(-10, 10)});      // край крошится под строкой
    var wind = [], pw = FX.finPale(c) ? '80,92,116' : '214,228,255';
    for (i = 0; i < 46; i++) wind.push([w * (.5 + r(-.47, .47)), r(edge * .8, land - .12), r(h * 1.3, h * 2.8), r(.5, 1)]);
    c.paint(function (g, t) {                             // ветер навстречу: тонкие штрихи несутся вверх, чем ниже, тем быстрее
      wind.forEach(function (q) {
        var k = (t - q[1]) / (.34 - .16 * t / land); if (k <= 0 || k >= 1) return;
        var len = h * (.5 + 1.1 * t / land) * q[3], yy = q[2] - k * h * 3.6, xx = w * .5 + (q[0] - w * .5) * (1 - .25 * t / land), gr = g.createLinearGradient(0, yy, 0, yy + len);
        gr.addColorStop(0, 'rgba(' + pw + ',' + (.9 * Math.sin(k * Math.PI)).toFixed(3) + ')'); gr.addColorStop(1, 'rgba(' + pw + ',0)');
        g.fillStyle = gr; g.fillRect(xx, yy, 2, len);
      });
    }, {life: land + .1});
    c.later(land, function () {
      c.shakeList(4, .35, 0); puffs(c, w * .5, deep + h * .2, 16, {size: .9, a: .34, v0: 90, v1: 330}); c.cvRing(w * .5, deep + h * .2, 4, w * .3, .18, '#ffe9c8', 0, .55, 2.6);
      chips(c, w * .5, deep + h * .1, 16, DUST, {v0: 90, v1: 330}); bloom(c, w * .5, deep, h * 1.3, '255,233,200', 0, .28);
    });
  };

  /* ---------- кровотечение ---------- */
  N.bleed = function (c) {
    var base = c.piece(), beats = [.15, .85, 1.75, 2.85], end = 3.2, drops = [], i;
    c.sound('fin-bleed');
    c.anim(base, [{filter: 'none', opacity: 1, transform: 'none'}, {filter: 'grayscale(.5) brightness(1.15)', opacity: 1, offset: .55}, {filter: 'grayscale(.8) brightness(.8)', opacity: 1, offset: .88, transform: 'none'},
      {filter: 'grayscale(1) brightness(.4)', opacity: 0, transform: 'translateY(6px)'}], {dur: end + .6, ease: 'ease-in'});
    for (i = 0; i < 9; i++) drops.push([c.w * r(.06, .94), c.h * r(.15, .55), r(.2, 1.6), r(c.h * .4, c.h * 1.1), r(2.4, 3.8)]);
    c.paint(function (g, t) {                            // тёмные капли проступают и вытягиваются в дорожки
      var fade = t > end ? cl((t - end) / .6) : 0;
      drops.forEach(function (d) {
        var k = cl((t - d[2]) / 1.4); if (k <= 0) return;
        var grow = eo(cl(k / .25)), len = d[3] * ei(cl((k - .2) / .8)), w = d[4];
        g.globalAlpha = .9 * (1 - fade); g.fillStyle = '#5e0a10';
        g.beginPath(); g.moveTo(d[0] - w * .5 * grow, d[1]); g.quadraticCurveTo(d[0] - w * .35, d[1] + len * .6, d[0] - w * .25, d[1] + len); g.arc(d[0], d[1] + len, w * .45 * grow + .3, Math.PI, 0, true);
        g.quadraticCurveTo(d[0] + w * .35, d[1] + len * .6, d[0] + w * .5 * grow, d[1]); g.arc(d[0], d[1], w * .5 * grow, 0, Math.PI, true); g.fill();
      });
    }, {life: end + .7});
    beats.forEach(function (bt, k) {                     // сердцебиение — свет по строке — реже и слабее
      var a = 1 - k * .22;
      c.paint(function (g, t) {
        var kk = t / .5, al = (kk < .2 ? kk / .2 : 1 - (kk - .2) / .8) * .28 * a;
        g.globalCompositeOperation = 'lighter'; g.fillStyle = 'rgba(255,120,110,' + Math.max(0, al).toFixed(3) + ')'; g.fillRect(0, 0, c.w, c.h);
      }, {wait: bt, life: .5, add: true});
      c.paint(function (g, t) {
        var kk = t / .5, al = (kk < .2 ? kk / .2 : 1 - (kk - .2) / .8) * .2 * a;
        g.globalCompositeOperation = 'lighter'; g.fillStyle = 'rgba(255,120,110,' + Math.max(0, al).toFixed(3) + ')'; g.fillRect(0, 0, c.w, c.h);
      }, {wait: bt + .22, life: .5, add: true});
    });
    drops.forEach(function (d) { for (var s = 0; s < 2; s++) c.add({x: d[0], y: c.h, vy: r(10, 40), g: 500, s: r(2, 3), life: r(.5, .8), wait: d[2] + 1.2 + s * .5, color: pick(BLOOD)}); });
  };

  /* ---------- дыхание чудовищ ---------- */
  var BREATH = {fire: ['255,138,42', '#ff8a2a', '#ffd27a', 'flame'], cold: ['159,227,255', '#bfeaff', '#ffffff', 'flake'], acid: ['182,230,58', '#b6e63a', '#eaffb0', 'drop'],
    poison: ['123,201,111', '#7bc96f', '#c8f0a0', 'smoke'], lightning: ['127,200,255', '#9fd6ff', '#ffffff', 'bolt'], thunder: ['207,224,255', '#cfe0ff', '#ffffff', 'smoke'],
    necrotic: ['179,120,232', '#b378e8', '#e6d2ff', 'smoke'], radiant: ['255,228,138', '#ffe48a', '#fffbe0', 'flame'], force: ['197,139,255', '#c58bff', '#f0e2ff', 'drop']};
  var IN = .6, OUT = 1.15;
  function breathNext(c) {
      var t = (c.hit && c.hit.t && c.hit.t[0]) || 'fire', P = BREATH[t] || BREATH.fire, src = [-14, c.h * .5], hold = c.piece(), i;
      c.sound('fin-breath');
      c.len = Math.min(12, c.len + OUT);                 // вдох и поток идут до финала своего вида урона
      // вдох: сзади густеет тень, потом в пасти разгорается свет, воздух втягивается
      c.paint(function (g, tt) {
        var k = cl(tt / IN) * (tt > IN + .1 ? Math.max(0, 1 - (tt - IN - .1) / .4) : 1), R = Math.min(c.w * .5, 260), gr = g.createRadialGradient(src[0], src[1], 0, src[0], src[1], R);
        gr.addColorStop(0, 'rgba(0,0,0,' + (.6 * k).toFixed(2) + ')'); gr.addColorStop(1, 'rgba(0,0,0,0)');
        g.fillStyle = gr; g.fillRect(src[0] - R, src[1] - R, R * 2, R * 2);
      }, {life: IN + .5});
      bloom(c, src[0] + 10, src[1], 46, P[0], IN * .5, IN + .4);
      for (i = 0; i < 18; i++) c.add({x: 0, y: 0, s: r(1.4, 2.6), life: IN * .9, wait: r(0, IN * .3), color: P[2], glow: true, add: true, a: .8,
        upd: (function (sx, sy) { return function (p) { var k = ei(p.age / p.life); p.x = sx + (src[0] + 6 - sx) * k; p.y = sy + (src[1] - sy) * k; }; })(src[0] + r(60, Math.min(c.w * .5, 300)), src[1] + r(-c.h * 1.5, c.h * 1.5))});
      // поток конусом накрывает строку
      for (i = 0; i < 90; i++) {
        var a = r(-.09, .09), v = c.w * r(1.2, 1.9), when = IN + r(0, OUT - IN + .25), sz = c.h / 34;
        if (P[3] === 'flame') c.add({shape: 'flame', x: src[0], y: src[1], vx: Math.cos(a) * v, vy: Math.sin(a) * v, k: .6, s: r(10, 20) * sz, grow: 18 * sz, life: r(.6, .85), wait: when, c0: '#fff4c8', color: P[1], add: true, a: .75});
        else if (P[3] === 'smoke') c.add({shape: 'smoke', x: src[0], y: src[1], vx: Math.cos(a) * v, vy: Math.sin(a) * v, k: .6, s: r(8, 16) * sz, grow: 26 * sz, life: r(.7, 1), wait: when, rgb: P[0], a: .38});
        else c.add({shape: P[3] === 'flake' ? 'flake' : 'round', x: src[0], y: src[1] + r(-3, 3), vx: Math.cos(a) * v, vy: Math.sin(a) * v, k: .6, s: r(2, 4), spinV: r(-10, 10), life: r(.6, .85), wait: when, color: pick([P[1], P[2]]), glow: P[3] !== 'drop', add: P[3] !== 'drop'});
      }
      if (P[3] === 'bolt') c.paint(function (g, tt) {
        if ((tt * 18 | 0) % 2) return; g.globalCompositeOperation = 'lighter'; g.strokeStyle = '#eaf6ff'; g.lineWidth = 1.6; g.shadowColor = P[1]; g.shadowBlur = 12;
        for (var b = 0; b < 3; b++) { var x0 = src[0], y0 = src[1]; g.beginPath(); g.moveTo(x0, y0); for (var s = 1; s <= 8; s++) { x0 += (c.w * .9 - src[0]) / 8; y0 = src[1] + r(-c.h * 1.2, c.h * 1.2) * s / 8; g.lineTo(x0, y0); } g.stroke(); }
      }, {wait: IN, life: OUT - IN + .2, add: true});
      c.later(IN + .2, function () { c.shakeList(2, OUT - IN, 0); });
      hideAt(c, hold, OUT);
      c.later(OUT, function () { FX.finalRun(c, F['type:' + t] || F['type:fire'])(c); });
  }
  breathNext.impactAt = OUT;
  ['w:breath', 'n:breath'].forEach(function (key) { if (F[key]) { F[key].fam = key; F[key].opts = {}; N[key] = breathNext; } });
  N.chop.impactAt = .2; N.strips.impactAt = .15; N.rubble.impactAt = .22; N.pixels.impactAt = .05; N.glass.impactAt = .32; N.rainbow.impactAt = .3;

  /* ---------- подписи для лаборатории ---------- */
  var NOTE = FX.FINAL_NOTES_NEXT = FX.FINAL_NOTES_NEXT || {};
  NOTE.chop = 'Тяжёлый удар сверху оставляет зарубку, миг тишины, строка раскалывается по волокну и половинки валятся в стороны (алебарда — наискось).';
  NOTE.strips = 'Три щелчка кнута наискось с рубцами, на третьем строка распадается на ленты, они закручиваются и опадают.';
  NOTE.rubble = 'Кирка — пробой и трещины кругами, строка оседает грудой; кистень и моргенштерн — два удара с россыпью пробоин; праща — камень; «Землетрясение» — строка лопается на глыбы, они ходят волной и рушатся.';
  NOTE.pixels = 'Шквал — серия ударов, последний отбрасывает строку; «Распад» — короткий зелёный луч, строка обращается в светящуюся пыль.';
  NOTE.glass = 'Подручное — в строку летит табурет, она заваливается набок; «Дребезги» — строка дрожит, как бокал, и лопается осколками.';
  NOTE.crt = 'Строка двоится толчками, всё чаще, гаснет с краёв и сжимается в точку, остаётся тающий отпечаток.';
  NOTE.rainbow = 'Семь лучей веером: каждая полоса гибнет своим цветом и уроном.';
  NOTE.sink = 'Падение — строка летит вниз всё быстрее, снизу глухой удар; утопление — вода поднимается, гладь смыкается.';
  NOTE.bleed = 'Строка бледнеет, капли стекают дорожками, сердцебиение редеет и гаснет.';
})();
