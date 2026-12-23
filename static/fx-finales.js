/* Каталог финальных анимаций добивания: оружие, снаряды, природное оружие, типы урона, заклинания,
   умения и окружение. Каждое семейство — функция (c) над контекстом движка fx-finish.js (c.piece, c.cut, c.shards, c.dissolve, c.spray …);
   у сильных степеней «лестница круче» (ladder): вторая волна на «Сильно» и кульминация с дрожью списка на «Разнесён». Подключается после fx-finish.js. */
(function () {
  'use strict';
  var FX = window.FX;
  if (!FX || !FX.finish || !FX.FINALS) return;
  var H = FX.h, F = FX.FINALS, T = FX.TUNES;
  function r(a, b) { return a + Math.random() * (b - a); }
  function S(s) { return H.ms(s * 1000); }
  var DUST = ['rgba(210,205,195,.8)', 'rgba(170,165,155,.8)'], BLOOD = ['#c0262d', '#7a1015'];

  /* ---------- кирпичики ---------- */
  function tween(c, sec, delay, fn) {                  // покадровая анимация 0..1 с учётом скорости лаборатории
    var t0 = null, total = S(sec), wait = S(delay);
    function frame(now) {
      if (t0 === null) t0 = now + wait;
      var p = Math.max(0, Math.min(1, (now - t0) / total));
      fn(p);
      if (p < 1) c.raf.push(requestAnimationFrame(frame));
    }
    c.raf.push(requestAnimationFrame(frame));
  }
  function fall(c, p, o) {                             // кусок слегка сдвигается, затем падает и гаснет
    var hold = o.hold || .18;
    c.anim(p, [{transform: 'none', opacity: 1}, {transform: 'translate(' + o.dx * .1 + 'px,' + (o.dy || 0) * .04 + 'px) rotate(' + (o.rot || 0) * .08 + 'deg)', opacity: 1, offset: hold},
      {transform: 'translate(' + o.dx + 'px,' + o.dy + 'px) rotate(' + (o.rot || 0) + 'deg)', opacity: 0}], {delay: o.delay || 0, dur: o.dur || 2, ease: o.ease || 'cubic-bezier(.45,0,.9,.6)'});
  }
  var LAD = {
    fire: {col: ['#ffd27a', '#ff8a2a'], glow: 1, up: 1, flash: 'rgba(255,140,30,.5)'}, ice: {col: ['#ffffff', '#9fe3ff'], glow: 1, shape: 'flake', flash: 'rgba(190,235,255,.5)'},
    blood: {col: BLOOD, shape: 'rect', flash: 'rgba(210,30,30,.5)'}, dust: {col: DUST, shape: 'rect', flash: 'rgba(255,255,255,.4)'},
    acid: {col: ['#b6e63a', '#7bc96f'], flash: 'rgba(160,220,40,.45)'}, poison: {col: ['#7bc96f', '#b6e63a'], up: 1, flash: 'rgba(120,200,110,.45)'},
    dark: {col: ['#b378e8', '#2a0f3a'], up: 1, flash: 'rgba(90,30,130,.5)'}, light: {col: ['#fff7d0', '#ffe48a'], glow: 1, up: 1, flash: 'rgba(255,240,170,.6)'},
    force: {col: ['#e6d2ff', '#c58bff'], glow: 1, flash: 'rgba(190,140,255,.5)'}, psy: {col: ['#ff7ad9', '#7affff'], glow: 1, flash: 'rgba(255,122,217,.45)'},
    steel: {col: ['#ffffff', '#cfd6df'], glow: 1, flash: 'rgba(255,255,255,.55)'}, bolt: {col: ['#cfe9ff', '#ffffff'], glow: 1, flash: 'rgba(200,230,255,.55)'},
    ash: {col: ['rgba(60,50,45,.8)', 'rgba(110,100,92,.7)'], shape: 'flake', flash: 'rgba(60,50,45,.3)'}
  };
  function ladder(c, kind, x, y) {                     // «круче»: Сильно — вторая волна, Разнесён — кульминация, тряска списка и долгий хвост
    var L = LAD[kind] || LAD.dust, w = c.w, h = c.h;
    x = x == null ? w / 2 : x; y = y == null ? h / 2 : y;
    if (c.tier >= 1) c.spray(x, y, c.by(0, 14, 18), {color: L.col, size: 4, dist: w * .3, gravity: h * .9, dur: 2.2, delay: c.len * .28, spread: w * .3, shape: L.shape || 'round', glow: L.glow, up: L.up});
    if (c.tier >= 2) {
      var t = c.len * .5;
      c.flash(L.flash, .9, t, .9, 12); c.shakeList(4, .6, t);
      c.spray(x, y, 30, {color: L.col, size: 5, dist: w * .5, gravity: h * 1.2, dur: 2.4, delay: t + .1, spread: w * .3, shape: L.shape || 'rect', glow: L.glow, up: L.up});
      c.spray(w / 2, h * .8, 26, {color: L.col, size: 3, dist: 20, gravity: h, dur: 3.2, delay: c.len * .62, spread: w * .45, shape: 'flake', jitter: 2, up: L.up});
    }
  }
  function maskHoles(node, holes) {                    // дыры в строке: радиальные «вырезы» (прожжённые, пробитые, откушенные)
    var m = holes.filter(function (h) { return h[2] > 0.5; }).map(function (h) { return 'radial-gradient(circle at ' + h[0].toFixed(1) + 'px ' + h[1].toFixed(1) + 'px, transparent ' + h[2].toFixed(1) + 'px, #000 ' + (h[2] + 1).toFixed(1) + 'px)'; }).join(',');
    node.style.webkitMaskImage = node.style.maskImage = m || 'none';
    node.style.webkitMaskComposite = 'source-in'; node.style.maskComposite = 'intersect';
  }
  function dissolved(c, p, fire, char, sec, delay, frame) {   // растворение с кромкой, запасной вариант — простое затухание
    var d = c.dissolve(fire, char);
    if (d) { d.apply(p); d.run(sec, delay, frame); } else c.anim(p, [{opacity: 1}, {opacity: 0}], {delay: delay, dur: sec});
    return d;
  }
  function drops(c, color, n, delay, x0, x1) { c.spray(c.w / 2, c.h / 2, n, {color: color, size: 4, dist: 30, gravity: c.h * 1.2, dur: 1.6, delay: delay, spread: (x1 || c.w) * .4, shape: 'round'}); }

  /* ---------- рубящее и колющее ---------- */
  function cutP(o) {                                   // разрез: o.extra — лишние линии, o.color — цвет линии
    return function (c) {
      var k = c.by(1, 2, 3) + (o.extra || 0), lines = [], i, svg = c.svg(), cx = c.w * r(.35, .65);
      for (i = 0; i < k; i++) { var y0 = c.h * .5, dx = c.h * 1.6 + 10, a = r(.35, .6) * (i % 2 ? -1 : 1), x = cx + (i - (k - 1) / 2) * c.h * .5; lines.push([[x - dx, y0 - Math.tan(a) * dx], [x + dx, y0 + Math.tan(a) * dx]]); }     // линии короткие: чуть выходят за строку, не на всю страницу
      c.sound('fin-' + (o.snd || 'cut'));
      lines.forEach(function (ln, j) { c.stroke(svg, 'M' + ln[0][0] + ' ' + ln[0][1] + ' L' + ln[1][0] + ' ' + ln[1][1], o.color || '#fff', c.by(3, 4, 5), j * .14, .12, .5); });
      c.flash('rgba(255,255,255,.55)', .8, 0, .35);
      c.cut(lines).forEach(function (poly, j) {
        var p = c.piece(poly), cc = p._c, g = Math.sign(cc[0] - c.w / 2 || 1);
        if (o.fold && j % 2) c.anim(p, [{transform: 'none', opacity: 1}, {transform: 'perspective(200px) rotateX(' + (cc[1] > c.h / 2 ? 100 : -100) + 'deg)', opacity: 0}], {delay: .3, dur: c.by(1.6, 2, 2.4)});
        else fall(c, p, {dx: g * r(30, 80), dy: r(70, 130), rot: g * r(10, 28), delay: .22 + j * .05, dur: c.by(1.8, 2.1, 2.5)});
      });
      c.spray(c.w / 2, c.h / 2, c.by(8, 14, 22), {color: ['#ffffff', '#cfd6df'], size: 3, dist: c.w * .3, gravity: 50, dur: 1.5, delay: .1, glow: true, spread: c.w * .3});
      c.spray(c.w / 2, c.h / 2, c.by(2, 5, 9), {color: '#c0262d', size: 4, dist: 50, gravity: 70, dur: 1.2, delay: .12});
      ladder(c, 'steel');
    };
  }
  function chop(o) {                                   // раскол: тяжёлая трещина сверху вниз, половины расходятся
    return function (c) {
      var x = c.w * (o.diag ? .5 : r(.4, .6)), svg = c.svg(), top = [x + (o.diag ? 40 : 6), -4], bot = [x - (o.diag ? 40 : 6), c.h + 4], mid = [x + r(-8, 8), c.h / 2];
      c.sound('fin-chop');
      c.stroke(svg, 'M' + top[0] + ' ' + top[1] + ' L' + mid[0] + ' ' + mid[1] + ' L' + bot[0] + ' ' + bot[1], '#ffffff', c.by(4, 5, 7), 0, .14, .5);
      c.flash('rgba(255,255,255,.5)', .8, .05, .35); c.ring(mid[0], mid[1], c.h * 2.2, '#ffffff', .1, .6);
      c.cut([[top, bot]].concat(c.tier === 2 ? [[[x - 80, -4], [x - 110, c.h + 4]]] : [])).forEach(function (poly, j) {
        var p = c.piece(poly), g = Math.sign(p._c[0] - x || 1);
        fall(c, p, {dx: g * r(26, 70), dy: r(80, 140), rot: g * r(12, 32), delay: .3 + j * .04, dur: c.by(1.8, 2.1, 2.5), hold: .25});
      });
      c.spray(mid[0], mid[1], c.by(8, 14, 22), {color: ['rgba(235,220,195,.9)', '#cfd6df'], size: 4, dist: c.w * .25, gravity: 80, dur: 1.4, delay: .12, shape: 'rect'});
      c.spray(mid[0], mid[1], c.by(3, 6, 9), {color: '#c0262d', size: 4, dist: 50, gravity: 80, dur: 1.2, delay: .14});
      ladder(c, 'dust', mid[0], mid[1]);
    };
  }
  function strips(o) {                                 // хлыст: горизонтальные полосы с рубцами сматываются вбок по очереди
    return function (c) {
      var n = c.by(3, 4, 5), lines = [], i, svg = c.svg();
      c.sound('fin-whip');
      for (i = 1; i < n; i++) lines.push([[-10, c.h * i / n], [c.w + 10, c.h * i / n]]);
      for (i = 0; i < n; i++) c.stroke(svg, 'M0 ' + (c.h * (i + .5) / n) + ' C' + c.w * .3 + ' ' + (c.h * (i + .5) / n - 10) + ' ' + c.w * .6 + ' ' + (c.h * (i + .5) / n + 10) + ' ' + c.w + ' ' + (c.h * (i + .5) / n), '#c0262d', 2.2, i * .06, .2, c.len - 1.6);
      c.flash('rgba(200,40,40,.4)', .7, 0, .5);
      c.cut(lines).forEach(function (poly, j) { var p = c.piece(poly), g = j % 2 ? 1 : -1; fall(c, p, {dx: g * (c.w * r(.6, 1)), dy: r(10, 40), rot: g * r(2, 6), delay: .4 + j * .16, dur: c.by(1.4, 1.7, 2), hold: .2, ease: 'cubic-bezier(.6,0,.9,.5)'}); });
      c.spray(c.w / 2, c.h / 2, c.by(6, 12, 20), {color: BLOOD, size: 4, dist: c.w * .35, gravity: 70, dur: 1.2, delay: .1, shape: 'rect'});
      ladder(c, 'blood');
    };
  }
  function pierce(o) {                                 // укол: светящееся отверстие, строка «сдувается» вниз; яд — зелёная капля
    return function (c) {
      var p = c.piece(), x = c.w * r(.35, .65), y = c.h * .5, col = o.venom ? '#7bc96f' : '#ffffff', n = o.n || 1, holes = [];
      c.sound('fin-pierce');
      c.ring(x, y, 40, col, .05, .6); c.flash('rgba(255,255,255,.35)', .7, .02, .3);
      tween(c, .5, .05, function (k) { holes = []; for (var i = 0; i < n; i++) holes.push([x + (i - (n - 1) / 2) * 26, y + (i % 2 ? 6 : -4), 7 * Math.min(1, k * 2)]); maskHoles(p, holes); });
      p.style.transformOrigin = '50% 100%';
      c.anim(p, [{transform: 'none', opacity: 1}, {transform: 'none', opacity: 1, offset: .3}, {transform: 'translateY(' + c.h * .35 + 'px) scaleY(.08)', opacity: 0}], {delay: .3, dur: c.by(1.2, 1.6, 2), ease: 'ease-in'});
      c.spray(x, y, c.by(3, 5, 8), {color: o.venom ? ['#7bc96f', '#b6e63a'] : BLOOD, size: 4, dist: 28, gravity: 60, dur: 1, delay: .08});
      ladder(c, o.venom ? 'poison' : 'blood', x, y);
    };
  }
  function impale(o) {                                 // копьё/стрела/болт пригвоздили: строка уезжает вбок вместе с оружием
    return function (c) {
      var p = c.piece(), svg = c.svg(), y = c.h / 2, len = o.len || c.w * .55, x1 = c.w * .55;
      c.sound('fin-' + (o.snd || 'impale'));
      c.stroke(svg, 'M-6 ' + y + ' L' + x1 + ' ' + y, o.color || '#dfe6ee', o.w || c.by(3, 4, 5), 0, .12, c.len - 1.2);
      if (o.prongs) { c.stroke(svg, 'M-6 ' + (y - 9) + ' L' + (x1 - 12) + ' ' + (y - 9), '#dfe6ee', 2.2, .02, .12, c.len - 1.2); c.stroke(svg, 'M-6 ' + (y + 9) + ' L' + (x1 - 12) + ' ' + (y + 9), '#dfe6ee', 2.2, .02, .12, c.len - 1.2); }
      c.ring(x1, y, 50, '#ffffff', .12, .6); c.flash('rgba(255,255,255,.3)', .6, .08, .3);
      var dist = c.w * (o.far || .5), g = o.dir || 1;
      if (o.burst) {                                   // тяжёлый арбалет: строка пробита насквозь, разлетается на четыре куска
        p.style.visibility = 'hidden';
        c.cut([[[c.w * .5, -4], [c.w * .5, c.h + 4]], [[-4, c.h * .5], [c.w + 4, c.h * .5]]]).forEach(function (poly, j) {
          var q = c.piece(poly); fall(c, q, {dx: (q._c[0] - c.w / 2) * 1.6 + r(-30, 30), dy: r(40, 120), rot: r(-40, 40), delay: .25, dur: c.by(1.8, 2.1, 2.4), hold: .12});
        });
      } else c.anim(p, [{transform: 'none', opacity: 1}, {transform: 'translateX(' + (g * 8) + 'px)', opacity: 1, offset: .12}, {transform: 'translate(' + (g * dist) + 'px,' + (o.sag ? c.h * .8 : 6) + 'px) rotate(' + (g * (o.sag ? 8 : 3)) + 'deg)', opacity: 0}], {delay: .25, dur: c.by(1.8, 2.2, 2.6), ease: 'cubic-bezier(.5,0,.9,.6)'});
      c.spray(x1, y, c.by(4, 8, 14), {color: BLOOD, size: 4, dist: 40, gravity: 60, dur: 1.2, delay: .12});
      c.spray(x1, y, c.by(4, 8, 12), {color: DUST, size: 4, dist: 50, gravity: 40, dur: 1.4, delay: .14, shape: 'rect'});
      ladder(c, 'dust', x1, y);
    };
  }
  function rubble(o) {                                 // трещины от точки удара, строка рассыпается обломками
    return function (c) {
      var x = c.w * .5, y = c.h * .5, svg = c.svg(), i, cols = c.by(5, 6, 7) + (o.more || 0);
      c.sound('fin-' + (o.snd || 'rubble'));
      for (i = 0; i < 6; i++) { var a = i / 6 * Math.PI * 2 + r(-.3, .3), l = r(c.w * .12, c.w * .3); c.stroke(svg, 'M' + x + ' ' + y + ' L' + (x + Math.cos(a) * l * .5) + ' ' + (y + Math.sin(a) * l * .4 + r(-4, 4)) + ' L' + (x + Math.cos(a) * l) + ' ' + (y + Math.sin(a) * l * .6), o.color || '#ffffff', 1.8, i * .02, .2, .5); }
      c.flash('rgba(255,255,255,.4)', .8, 0, .35); c.ring(x, y, c.h * 2.6, '#ffffff', .05, .6);
      c.shards(cols, 2).forEach(function (poly) {
        var p = c.piece(poly), cc = p._c;
        fall(c, p, {dx: (cc[0] - x) * r(.15, .4) + r(-14, 14), dy: r(60, 130), rot: r(-60, 60), delay: .35 + r(0, .2), dur: c.by(1.6, 2, 2.4), hold: .12});
      });
      c.spray(x, y, c.by(8, 14, 22), {color: DUST, size: 4, dist: c.w * .3, gravity: 70, dur: 1.5, delay: .2, shape: 'rect', spread: c.w * .3});
      ladder(c, 'dust', x, y);
    };
  }
  function squash(o) {                                 // смят: плющит, пыль, «пуфф»
    return function (c) {
      var p = c.piece(), big = o.big;
      c.sound('fin-' + (big ? 'smash' : 'squash'));
      p.style.transformOrigin = '50% 100%';
      c.flash('rgba(255,255,255,.4)', .7, .05, .3); c.ring(c.w * .5, c.h, c.w * (big ? .8 : .5), '#ffffff', .12, .7);
      c.anim(p, [{transform: 'none', opacity: 1}, {transform: 'translateY(-4px)', offset: .12}, {transform: 'scale(' + (big ? 1.05 : 1.03) + ',' + (big ? .1 : .16) + ')', offset: .28, opacity: 1}, {transform: 'scale(' + (big ? 1.06 : 1.04) + ',.08)', opacity: 1, offset: .75}, {transform: 'scale(1.04,.05)', opacity: 0}], {dur: c.by(1.5, 2, 2.4), ease: 'cubic-bezier(.3,.7,.5,1)'});
      c.spray(c.w / 2, c.h * .9, c.by(10, 18, 28), {color: DUST, size: 5, dist: c.w * .35, gravity: -10, dur: 1.6, delay: .25, spread: c.w * .4, shape: 'flake'});
      if (big) { var svg = c.svg(); c.stroke(svg, 'M0 ' + c.h * .95 + ' L' + c.w * .3 + ' ' + c.h * .9 + ' L' + c.w * .5 + ' ' + c.h + ' L' + c.w * .8 + ' ' + c.h * .92 + ' L' + c.w + ' ' + c.h * .97, '#ffffff', 2, .2, .2, 1.2); }
      ladder(c, 'dust', c.w / 2, c.h * .9);
    };
  }
  function launch(o) {                                 // выбит за край экрана: вращение, звезда в точке удара
    return function (c) {
      var p = c.piece(), g = o.dir || (Math.random() < .5 ? 1 : -1), up = o.up;
      c.sound('fin-launch');
      c.flash('rgba(255,240,200,.6)', .9, 0, .35); c.ring(c.w * (g > 0 ? .2 : .8), c.h / 2, c.h * 2.4, '#ffffff', 0, .5);
      c.spray(c.w * (g > 0 ? .2 : .8), c.h / 2, c.by(6, 10, 16), {color: ['#ffe48a', '#ffffff'], size: 5, dist: 40, dur: .8, glow: true, shape: 'rect'});
      c.anim(p, [{transform: 'none', opacity: 1}, {transform: 'translate(' + (-g * 10) + 'px,2px) scale(.96)', offset: .08, opacity: 1}, {transform: 'translate(' + (g * c.w * (o.far || 1.3)) + 'px,' + (up ? -c.h * 4 : -c.h * 1.5) + 'px) rotate(' + (g * 720) + 'deg) scale(.5)', opacity: 0}], {delay: .15, dur: c.by(1.4, 1.8, 2.2), ease: 'cubic-bezier(.3,0,.7,1)'});
      c.spray(c.w / 2, c.h / 2, c.by(2, 6, 12), {color: DUST, size: 5, dist: c.w * .3, gravity: 20, dur: 1.4, delay: .3, spread: c.w * .3, shape: 'flake'});
      ladder(c, 'steel');
    };
  }
  function pixels(o) {                                 // квадратики-пиксели рассыпаются (ураган ударов, распад)
    return function (c) {
      var cols = c.by(10, 14, 18), rows = 3, i, j, sw = c.w / cols, sh = c.h / rows, col = o.color || '#ffe48a';
      c.sound('fin-' + (o.snd || 'pixels'));
      c.flash(o.flash || 'rgba(255,240,200,.5)', .8, 0, .4);
      for (j = 0; j < rows; j++) for (i = 0; i < cols; i++) {
        var poly = [[i * sw, j * sh], [(i + 1) * sw, j * sh], [(i + 1) * sw, (j + 1) * sh], [i * sw, (j + 1) * sh]], p = c.piece(poly), order = o.sweep ? (i / cols) : Math.random();
        c.anim(p, [{transform: 'none', opacity: 1}, {transform: 'translate(' + r(10, 60) * (o.wind || 0) + 'px,' + r(-30, 40) + 'px) scale(.3) rotate(' + r(-180, 180) + 'deg)', opacity: 0}], {delay: .25 + order * c.by(.9, 1.6, 2.4), dur: c.by(.8, 1.1, 1.4), ease: 'ease-in'});
      }
      c.spray(c.w / 2, c.h / 2, c.by(10, 22, 36), {color: [col, '#ffffff'], size: 3, dist: c.w * .35, gravity: 20, dur: 1.8, delay: .3, glow: true, spread: c.w * .4, shape: 'rect'});
      ladder(c, o.ladder || 'light');
    };
  }
  function glassBreak(o) {                             // разбит вдребезги (подручные предметы, дребезги): осколки без заморозки
    return function (c) {
      var cols = c.by(6, 7, 8), x = c.w / 2, y = c.h / 2, svg = c.svg(), i;
      c.sound('fin-' + (o.snd || 'glass'));
      for (i = 0; i < 7; i++) { var a = i / 7 * Math.PI * 2 + r(-.3, .3), l = r(c.w * .1, c.w * .3); c.stroke(svg, 'M' + x + ' ' + y + ' L' + (x + Math.cos(a) * l) + ' ' + (y + Math.sin(a) * l * .6), '#eaf5ff', 1.6, i * .015, .2, .4); }
      c.flash('rgba(240,250,255,.5)', .8, 0, .3); c.ring(x, y, c.h * 3, o.ring || '#cfd6df', .03, .6);
      c.shards(cols, 2).forEach(function (poly) { var p = c.piece(poly), cc = p._c; fall(c, p, {dx: (cc[0] - x) * r(.5, 1.1), dy: r(30, 120), rot: r(-120, 120), delay: .25, dur: c.by(1.4, 1.9, 2.4), hold: .08}); });
      c.spray(x, y, c.by(10, 18, 30), {color: ['#ffffff', o.tint || '#eaf5ff'], size: 3, dist: c.w * .4, gravity: 80, dur: 1.8, delay: .25, glow: true, spread: c.w * .3, shape: 'rect'});
      ladder(c, o.ladder || 'ice');
    };
  }
  function bite(o) {                                   // откушено: 2–3 полукруглых «укуса», остаток рушится
    return function (c) {
      var p = c.piece(), holes = [], n = c.by(2, 3, 4), spots = [[c.w * .25, c.h * .35], [c.w * .65, c.h * .6], [c.w * .45, c.h * .3], [c.w * .85, c.h * .4]].slice(0, n);
      c.sound('fin-bite');
      spots.forEach(function (s, i) {
        c.later(.2 + i * .35, function () { c.ring(s[0], s[1], 60, '#ffffff', 0, .4); c.spray(s[0], s[1], 5, {color: BLOOD, size: 4, dist: 30, gravity: 60, dur: 1}); });
        tween(c, .25, .2 + i * .35, function (k) { holes[i] = [s[0], s[1], c.h * .9 * k]; maskHoles(p, holes); });
      });
      c.anim(p, [{transform: 'none', opacity: 1}, {transform: 'none', opacity: 1, offset: .5}, {transform: 'translateY(' + c.h + 'px) rotate(6deg)', opacity: 0}], {dur: c.by(2.2, 2.8, 3.4), ease: 'ease-in'});
      c.flash('rgba(200,40,40,.35)', .6, .2, .5);
      ladder(c, 'blood');
    };
  }
  function squeeze(o) {                                // раздавлен: строка сжимается в тугой комок и лопается
    return function (c) {
      var p = c.piece();
      c.sound('fin-squeeze');
      c.anim(p, [{transform: 'none', opacity: 1}, {transform: 'scale(.7,1.15)', offset: .35, opacity: 1}, {transform: 'scale(.18,1.3)', offset: .75, opacity: 1}, {transform: 'scale(.05,.1)', opacity: 0}], {dur: c.by(1.4, 1.8, 2.2), ease: 'ease-in'});
      c.later(c.by(1.1, 1.4, 1.7), function () { c.flash('rgba(200,30,30,.5)', .8, 0, .4); c.spray(c.w / 2, c.h / 2, c.by(10, 18, 28), {color: BLOOD, size: 5, dist: c.w * .3, gravity: 80, dur: 1.5, shape: 'rect'}); });
      ladder(c, 'blood');
    };
  }
  function dragOff(o) {                                // щупальце утаскивает за край экрана
    return function (c) {
      var p = c.piece(), svg = c.svg(), y = c.h / 2;
      c.sound('fin-drag');
      c.stroke(svg, 'M-10 ' + (y + 14) + ' C' + c.w * .2 + ' ' + (y - 20) + ' ' + c.w * .35 + ' ' + (y + 24) + ' ' + c.w * .5 + ' ' + y, '#8a5a96', c.by(5, 7, 9), 0, .3, c.len - 1.5);
      c.anim(p, [{transform: 'none', opacity: 1}, {transform: 'translateX(-10px)', opacity: 1, offset: .15}, {transform: 'translateX(' + (c.w * 1.3) + 'px) scaleX(1.5) skewX(-20deg)', opacity: 0}], {delay: .3, dur: c.by(1.4, 1.8, 2.2), ease: 'cubic-bezier(.5,0,.9,.6)'});
      c.spray(c.w * .5, y, c.by(6, 10, 16), {color: ['#8a5a96', '#c9a3d8'], size: 4, dist: 40, gravity: 40, dur: 1.2, delay: .3});
      ladder(c, 'dark');
    };
  }
  function starCrack() {                               // праща: звезда трещин от камня, рассыпается треугольниками
    return rubble({more: 0, snd: 'rubble', color: '#e8eef5'});
  }

  /* ---------- типы урона ---------- */
  function ashP(o) {                                   // горит: o.diag — как бумага с угла; o.fire/o.char — цвета кромки
    return function (c) {
      var burn = c.by(1.8, 3.4, 5.2), p = c.piece(), flames = c.node('fxf-flames'), last = 0, fire = o.fire || '#ff9a2a', char = o.char || '#2a1a10';
      c.sound('fin-ash');
      c.flash(o.glow || 'rgba(255,150,40,.5)', .7, 0, .6);
      var d = c.dissolve(fire, char);
      if (d) d.apply(p);
      var ltr = Math.random() < .5;                       // огонь идёт вдоль строки, слева направо или справа налево
      function frame(prog) {
        var front = Math.min(1, prog * 1.25), dir = o.diag ? 'to top left' : (ltr ? 'to right' : 'to left');
        p.style.webkitMaskImage = p.style.maskImage = 'linear-gradient(' + dir + ', transparent ' + Math.max(0, front * 100 - 14) + '%, #000 ' + (front * 100) + '%)';
        if (prog - last > .03 && prog < 1) {
          last = prog;
          var y = c.h * r(.15, .95), xx = o.diag ? c.w * (1 - front) : c.w * (ltr ? front : 1 - front);
          var f = c.node('fxd-flame', 'left:' + xx.toFixed(0) + 'px;top:' + y.toFixed(0) + 'px;bottom:auto;--s:' + Math.round(r(12, 22) * c.by(1, 1.1, 1.2)) + 'px;animation:none;' + (o.fireBg ? 'background:' + o.fireBg : ''), flames);
          c.anim(f, [{opacity: 0, transform: 'translate(-50%,0) scale(.4)'}, {opacity: 1, offset: .25, transform: 'translate(-50%,-6px) scale(1)'}, {opacity: 0, transform: 'translate(-50%,-34px) scale(.5)'}], {dur: .9});
          c.spray(xx, y, 1, {color: [fire, '#ffd27a'], size: 3, dist: 30, gravity: -40, dur: 1.4, glow: true, up: true});
        }
      }
      if (d) d.run(burn, .35, frame); else c.anim(p, [{opacity: 1}, {opacity: 0}], {delay: .35, dur: burn});
      c.later(burn + .3, function () { c.spray(c.w / 2, c.h * .7, c.by(14, 26, 40), {color: LAD.ash.col, size: 4, dist: 26, gravity: c.h * 1.2, dur: c.by(1.4, 2.4, 3.2), spread: c.w * .45, shape: 'flake'}); });
      if (c.tier >= 1) c.spray(c.w / 2, c.h, 10, {color: 'rgba(90,85,80,.45)', size: 16, dist: 20, gravity: -60, dur: 2.6, delay: burn * .6, spread: c.w * .4, up: true});
      if (c.tier >= 2) {
        [burn * .4, burn * .7, burn].forEach(function (t, i) { c.flash(o.glow || 'rgba(255,140,30,.45)', .8, t, .8, 14 + i * 4); });
        c.shakeList(3, .8, burn * .7);
        c.spray(c.w / 2, c.h * .8, 36, {color: [fire, '#ffd27a'], size: 3, dist: 70, gravity: -90, dur: 2.2, delay: burn * .5, glow: true, up: true, spread: c.w * .4, jitter: 1.5});
        c.later(burn + 1.8, function () { c.spray(c.w / 2, c.h * .8, 28, {color: LAD.ash.col, size: 4, dist: 18, gravity: c.h * 1.1, dur: 3.4, spread: c.w * .5, shape: 'flake', jitter: 1.2}); });
      }
    };
  }
  function charred() {                                 // молния: негатив-вспышка, молнии, строка чернеет, сажу сдувает
    return function (c) {
      var p = c.piece(), svg = c.svg(), i, n = c.by(2, 3, 5);
      c.sound('fin-charred');
      c.flash('rgba(210,235,255,.7)', .9, 0, .25);
      for (i = 0; i < n; i++) { var x = c.w * r(.1, .9), pts = 'M' + x + ' -4'; for (var k = 1; k <= 5; k++) pts += ' L' + (x + r(-26, 26)).toFixed(0) + ' ' + (c.h * k / 5 + r(-3, 3)).toFixed(0); c.stroke(svg, pts, i % 2 ? '#cfe9ff' : '#ffffff', 2.4, i * .08, .1, .35); }
      c.anim(p, [{filter: 'none', opacity: 1}, {filter: 'invert(1) hue-rotate(180deg) contrast(1.4)', offset: .06, opacity: 1}, {filter: 'none', offset: .12, opacity: 1}, {filter: 'brightness(.12) contrast(1.2)', offset: .5, opacity: 1}, {filter: 'brightness(.1)', offset: .8, opacity: .9}, {filter: 'brightness(.08)', opacity: 0}], {dur: c.by(1.8, 2.4, 3), ease: 'linear'});
      c.anim(p, [{transform: 'translateX(-1px)'}, {transform: 'translateX(1px)'}], {delay: .15, dur: .05, iter: 10, ease: 'linear'});
      c.spray(c.w / 2, c.h / 2, c.by(10, 18, 30), {color: ['#cfe9ff', '#ffffff'], size: 2.5, dist: c.w * .4, gravity: 10, dur: 1.2, delay: .15, glow: true, spread: c.w * .45, shape: 'rect'});
      c.later(c.by(1.2, 1.6, 2), function () { c.spray(c.w * .2, c.h / 2, c.by(10, 18, 28), {color: ['rgba(30,28,30,.85)', 'rgba(70,66,70,.8)'], size: 5, dist: c.w * .9, gravity: 20, dur: 1.8, spread: c.w * .2, shape: 'flake'}); });
      ladder(c, 'bolt');
    };
  }
  function blast() {                                   // звук: кольцо, строка лопается и разлетается от центра
    return function (c) {
      var x = c.w / 2, y = c.h / 2, n = c.by(3, 4, 5);
      c.sound('fin-blast');
      c.ring(x, y, c.w * 1.1, '#b9c4d8', 0, .8); c.ring(x, y, c.w * .7, '#dfe6f2', .08, .7); c.flash('rgba(220,230,245,.5)', .8, 0, .35);
      c.shards(n, 2).forEach(function (poly) { var p = c.piece(poly), cc = p._c; fall(c, p, {dx: (cc[0] - x) * r(1.6, 3) + r(-20, 20), dy: (cc[1] - y) * 3 + r(-40, 60), rot: r(-120, 120), delay: .12, dur: c.by(1.3, 1.6, 2), hold: .06, ease: 'cubic-bezier(.1,.7,.5,1)'}); });
      c.spray(x, y, c.by(10, 18, 30), {color: DUST, size: 6, dist: c.w * .45, gravity: 30, dur: 1.8, delay: .1, shape: 'flake', spread: c.w * .2});
      ladder(c, 'dust');
    };
  }
  function melt(o) {                                   // кислота: оплавляется сверху вниз, лужа и пар
    return function (c) {
      var p = c.piece(), col = o.color || '#a8d820';
      c.sound('fin-melt');
      var d = c.dissolve(col, '#2c3a08'), life = c.by(1.8, 2.8, 3.8);
      if (d) { d.apply(p); d.run(life, .2); }
      p.style.transformOrigin = '50% 100%';
      c.anim(p, [{transform: 'none', opacity: 1}, {transform: 'scaleY(.5) skewX(-6deg)', opacity: 1, offset: .75}, {transform: 'scaleY(.05) skewX(-10deg)', opacity: 0}], {delay: .2, dur: life, ease: 'ease-in'});
      var pool = c.node('fxf-pool', 'background:radial-gradient(ellipse,' + col + ',transparent 70%);box-shadow:0 0 12px ' + col);
      c.anim(pool, [{opacity: 0, transform: 'scaleX(.1)'}, {opacity: .9, transform: 'scaleX(1)', offset: .5}, {opacity: 0, transform: 'scaleX(1.1)'}], {delay: .4, dur: life + 1});
      drops(c, [col, '#d8ff8a'], c.by(4, 8, 14), .3);
      c.spray(c.w / 2, c.h * .8, c.by(3, 6, 10), {color: 'rgba(235,245,200,.5)', size: 14, dist: 20, gravity: -50, dur: 2, delay: .5, up: true, spread: c.w * .4});
      ladder(c, 'acid');
    };
  }
  function wilt(o) {                                   // яд: желтеет и зеленеет, оседает, пузырьки; облако — густой туман
    return function (c) {
      var p = c.piece(), life = c.by(2, 3, 4);
      c.sound('fin-wilt');
      p.style.transformOrigin = '50% 100%';
      c.anim(p, [{transform: 'none', opacity: 1, filter: 'none'}, {transform: 'translateY(2px) skewY(1deg) scaleY(.92)', opacity: 1, offset: .5, filter: 'hue-rotate(60deg) saturate(.6) brightness(.9)'}, {transform: 'translateY(' + c.h * .25 + 'px) skewY(2deg) scaleY(.35)', opacity: 0, filter: 'hue-rotate(80deg) saturate(.4) brightness(.6)'}], {delay: .1, dur: life, ease: 'ease-in'});
      c.flash('rgba(120,200,110,.4)', .7, 0, .8);
      var n = o.cloud ? c.by(4, 6, 8) : c.by(0, 2, 3);
      for (var i = 0; i < n; i++) { var m = c.node('fxf-mist', 'left:' + r(0, c.w * .7).toFixed(0) + 'px;--fx-c:' + (o.cloudColor || '#7bc96f')); c.anim(m, [{opacity: 0, transform: 'scale(.6)'}, {opacity: .8, offset: .3, transform: 'scale(1)'}, {opacity: 0, transform: 'translateY(-26px) scale(1.4)'}], {delay: i * .12, dur: c.len * .5}); }
      c.spray(c.w / 2, c.h * .8, c.by(5, 9, 14), {color: ['#7bc96f', '#b6e63a'], size: 6, dist: 30, gravity: -30, dur: 1.6, delay: .1, up: true, spread: c.w * .4, shape: 'round'});
      ladder(c, 'poison');
    };
  }
  function wither(o) {                                 // некротика: серея стареет, жилы, края крошатся, дымок души
    return function (c) {
      var p = c.piece(), svg = c.svg(), life = c.by(1.8, 3, 4.2), i;
      c.sound('fin-wither');
      var d = c.dissolve('#b378e8', '#1a0a26');
      if (d) { d.apply(p); d.run(life, 1, null); }
      c.anim(p.firstElementChild || p, [{filter: 'none', opacity: 1}, {filter: 'grayscale(.9) brightness(.65) contrast(1.1)', offset: .35, opacity: 1}, {filter: 'grayscale(1) brightness(.5)', opacity: d ? 1 : 0}], {dur: life + 1, ease: 'ease-in-out'});     // см. «излучение»: серость — у содержимого
      if (!d) c.anim(p, [{opacity: 1}, {opacity: 0}], {delay: 1, dur: life});
      for (i = 0; i < c.by(2, 4, 6); i++) { var cx = i % 2 ? c.w : 0, cy = i < 2 ? 0 : c.h; c.stroke(svg, 'M' + cx + ' ' + cy + ' Q' + (c.w * r(.25, .45)) + ' ' + (c.h * r(.3, .7)) + ' ' + (c.w * r(.45, .55)) + ' ' + (c.h * .5), '#b378e8', 2, i * .1, .8, c.len - 2); }
      c.flash('rgba(70,20,100,.45)', .8, 0, .9, 8);
      c.spray(c.w / 2, c.h / 2, c.by(2, 4, 7), {color: ['rgba(215,195,235,.9)', 'rgba(150,110,190,.8)'], size: 9, dist: 30, gravity: -80, dur: 2.4, delay: 1, up: true, glow: true, spread: c.w * .3});
      if (o.skull) c.later(.3, function () { var s = c.node('fxf-skull'); s.innerHTML = H.ICON.skull; c.anim(s, [{opacity: 0, transform: 'translate(-50%,-50%) scale(.6)'}, {opacity: 1, offset: .3, transform: 'translate(-50%,-50%) scale(1.2)'}, {opacity: 0, transform: 'translate(-50%,-50%) scale(1.5)'}], {dur: 1}); });
      ladder(c, 'dark');
    };
  }
  function radiate(o) {                                // излучение: добела, края исчезают, строка распадается на искры вверх
    return function (c) {
      var p = c.piece(), life = c.by(1.6, 2.6, 3.6), col = o.color || '#ffe48a';
      c.sound('fin-radiate');
      c.flash('rgba(255,250,220,.85)', 1, 0, .6); c.flash(col, .7, .15, 1);
      // цвет меняем у содержимого куска: фильтр растворения висит на самом куске, и анимация filter на нём его бы перебила (строка не таяла)
      c.anim(p.firstElementChild || p, [{filter: 'none'}, {filter: 'brightness(2.6) saturate(.4)', offset: .25}, {filter: 'brightness(4) saturate(0)'}], {dur: life + .4, ease: 'ease-in'});
      dissolved(c, p, '#fff7d0', '#ffe48a', life, .35);
      c.spray(c.w / 2, c.h / 2, c.by(14, 26, 40), {color: [col, '#ffffff'], size: 3, dist: c.w * .4, gravity: -80, dur: 2.2, delay: .4, glow: true, up: true, spread: c.w * .4, jitter: life});
      if (o.rays) { var rr = c.node('fxf-rays', '--fx-c:' + col); c.anim(rr, [{opacity: 0}, {opacity: 1, offset: .2}, {opacity: 0}], {dur: life}); }
      if (o.orbit) for (var i = 0; i < 5; i++) { var ob = c.node('fxf-orb', 'background:radial-gradient(circle,#fff,' + col + ')'); c.anim(ob, [{left: '5%', top: '10%', opacity: 0}, {left: '95%', top: '10%', offset: .25, opacity: 1}, {left: '95%', top: '90%', offset: .5, opacity: 1}, {left: '5%', top: '90%', offset: .75, opacity: .8}, {left: '5%', top: '10%', opacity: 0}], {delay: i * .12, dur: 2, ease: 'linear'}); }       // один круг и плавно гаснут
      if (o.cracks) { var svg = c.svg(), q; for (q = 0; q < 5; q++) { var a = q * 1.256 + r(-.3, .3); c.stroke(svg, 'M' + c.w / 2 + ' ' + c.h / 2 + ' L' + (c.w / 2 + Math.cos(a) * c.w * .35) + ' ' + (c.h / 2 + Math.sin(a) * c.h * .9), col, 2, .1, .2, .8); } }
      ladder(c, 'light');
    };
  }
  function implode() {                                 // сила: схлопнут в точку с кольцом, вспышка
    return function (c) {
      var p = c.piece(), svg = c.svg();
      c.sound('fin-implode');
      c.ring(c.w / 2, c.h / 2, c.w * .9, '#c58bff', 0, .8); c.ring(c.w / 2, c.h / 2, c.w * .5, '#e6d2ff', .15, .6);
      c.anim(p, [{transform: 'none', opacity: 1, filter: 'none'}, {transform: 'scale(1.04,1.2) rotate(-1deg)', offset: .25, opacity: 1, filter: 'brightness(1.3) hue-rotate(40deg)'}, {transform: 'scale(.02,.02) rotate(6deg)', opacity: 1, offset: .85, filter: 'brightness(2) hue-rotate(60deg)'}, {transform: 'scale(0)', opacity: 0}], {dur: c.by(1.4, 1.8, 2.2), ease: 'cubic-bezier(.6,0,.9,.4)'});
      c.later(c.by(1.2, 1.5, 1.9), function () { c.flash('rgba(230,210,255,.9)', 1, 0, .5, 10); c.spray(c.w / 2, c.h / 2, c.by(10, 18, 28), {color: ['#e6d2ff', '#c58bff'], size: 3, dist: c.w * .45, dur: 1.2, glow: true, shape: 'rect'}); });
      c.stroke(svg, 'M' + c.w * .1 + ' ' + c.h / 2 + ' L' + c.w * .9 + ' ' + c.h / 2, '#c58bff', 1.6, .1, .3, .5);
      ladder(c, 'force');
    };
  }
  function crt() {                                     // психика: помехи, затем «выключение кинескопа»
    return function (c) {
      var p = c.piece(), i, strips = [];
      c.sound('fin-crt');
      c.flash('rgba(255,122,217,.35)', .7, 0, .8);
      for (i = 0; i < c.by(4, 6, 8); i++) { var y0 = r(0, c.h * .85), q = c.piece([[0, y0], [c.w, y0], [c.w, y0 + c.h * r(.1, .2)], [0, y0 + c.h * r(.1, .2)]]); c.anim(q, [{transform: 'translateX(0)', opacity: 0}, {transform: 'translateX(' + r(10, 40) * (i % 2 ? 1 : -1) + 'px)', opacity: .9, offset: .3}, {transform: 'translateX(' + r(-30, 30) + 'px)', opacity: .8, offset: .7}, {transform: 'none', opacity: 0}], {delay: r(0, .6), dur: .5, ease: 'steps(4,end)', iter: 2}); }
      c.anim(p, [{transform: 'none', filter: 'none', opacity: 1}, {transform: 'none', filter: 'hue-rotate(40deg) contrast(1.4)', offset: .35, opacity: 1}, {transform: 'scale(1,.02)', filter: 'brightness(3)', offset: .7, opacity: 1}, {transform: 'scale(.01,.02)', filter: 'brightness(4)', offset: .92, opacity: 1}, {transform: 'scale(0)', opacity: 0}], {dur: c.by(1.6, 2.2, 2.8), ease: 'ease-in'});
      c.later(c.by(1.5, 2, 2.6), function () { c.flash('rgba(255,255,255,.7)', 1, 0, .35, 4); });
      ladder(c, 'psy');
    };
  }
  function hush() {                                    // тишина: звук обрывается, строка серая и тихо тает в линию
    return function (c) {
      var p = c.piece();
      c.sound('fin-hush');
      c.flash('rgba(160,160,160,.5)', .8, 0, .6);
      c.anim(p, [{filter: 'none', transform: 'none', opacity: 1}, {filter: 'grayscale(1) brightness(.8)', transform: 'none', offset: .45, opacity: 1}, {filter: 'grayscale(1) brightness(.6)', transform: 'scaleY(.03)', opacity: 0}], {dur: c.by(1.2, 1.6, 2), ease: 'ease-in-out'});
      ladder(c, 'ash');
    };
  }
  function sink(o) {                                   // проваливается вниз (преисподняя, падение, утопление)
    return function (c) {
      var p = c.piece(), col = o.color || '#ff3a2a', i;
      c.sound('fin-sink');
      if (o.flames) { var colm = c.node('fxd-col up', 'left:50%;width:' + c.w * .3 + 'px;height:' + c.h * 2.4 + 'px;--fx-c:' + col + ';--c2:#ffd27a;--d:0s'); colm.style.setProperty('animation', 'fxd-col 1.6s ease-out both'); }
      c.flash('rgba(255,60,30,.35)', .7, 0, .8);
      p.style.transformOrigin = '50% 100%';
      c.anim(p, [{transform: 'none', opacity: 1, clipPath: 'inset(0)'}, {transform: 'translateY(' + c.h * .2 + 'px)', opacity: 1, offset: .35, clipPath: 'inset(0 0 20% 0)'}, {transform: 'translateY(' + c.h * .9 + 'px) scaleY(.4)', opacity: 0, clipPath: 'inset(0 0 90% 0)'}], {delay: .2, dur: c.by(1.6, 2.2, 2.8), ease: 'ease-in'});
      for (i = 0; i < 3; i++) c.ring(c.w / 2, c.h, c.w * (.35 + i * .2), col, .2 + i * .25, .9);
      c.spray(c.w / 2, c.h, c.by(8, 14, 22), {color: [col, '#ffd27a'], size: 4, dist: 60, gravity: -40, dur: 1.5, delay: .2, glow: true, up: true, spread: c.w * .2});
      ladder(c, o.ladder || 'fire', c.w / 2, c.h);
    };
  }
  function explode() {                                 // огненный шар: раздувается, вспышка, пылающие обломки, пепел
    return function (c) {
      var x = c.w / 2, y = c.h / 2, p = c.piece();
      c.tier = 2;                                         // огненный шар остаётся в самой яркой версии
      c.sound('fin-explode');
      c.anim(p, [{transform: 'none', opacity: 1}, {transform: 'scale(1.1,1.4)', offset: .8, opacity: 1, filter: 'brightness(2)'}, {transform: 'scale(1.1,1.4)', opacity: 0, filter: 'brightness(3)'}], {dur: .28, ease: 'ease-in'});
      c.flash('rgba(255,244,208,.95)', 1, .22, .4, 14); c.flash('rgba(255,140,30,.6)', .9, .25, .9, 14);
      c.ring(x, y, c.w * 1.1, '#ff8a2a', .25, .8); c.ring(x, y, c.w * .7, '#fff4d0', .3, .6);
      c.shards(c.by(5, 6, 7), 2).forEach(function (poly) {
        var q = c.piece(poly), cc = q._c; q.style.visibility = 'hidden'; c.later(.25, function () { q.style.visibility = 'visible'; });
        fall(c, q, {dx: (cc[0] - x) * r(1.4, 2.6), dy: (cc[1] - y) * 2 + r(-30, 60), rot: r(-160, 160), delay: .25, dur: c.by(1.4, 1.8, 2.2), hold: .04, ease: 'cubic-bezier(.1,.7,.5,1)'});
        c.anim(q, [{filter: 'brightness(2) sepia(1) hue-rotate(-20deg) saturate(3)'}, {filter: 'brightness(.4) sepia(1)'}], {delay: .25, dur: c.by(1.4, 1.8, 2.2)});
      });
      c.spray(x, y, c.by(14, 24, 36), {color: ['#ffd27a', '#ff8a2a', '#ff5a1a'], size: 5, dist: c.w * .5, gravity: 40, dur: 1.5, delay: .25, glow: true});
      c.later(1.5, function () { c.spray(x, c.h * .8, c.by(14, 24, 36), {color: LAD.ash.col, size: 4, dist: 20, gravity: c.h * 1.1, dur: c.by(1.4, 2.2, 3), spread: c.w * .45, shape: 'flake'}); });
      ladder(c, 'fire');
    };
  }
  function crater() {                                  // метеориты: падают, кратер, строка проваливается и догорает
    return function (c) {
      var p = c.piece(), n = c.by(3, 4, 5), i, svg = c.svg();
      c.sound('fin-crater');
      for (i = 0; i < n; i++) {
        var x = c.w * (.15 + .7 * i / (n - 1 || 1)), t = .1 + i * .3;
        var m = c.node('fxd-fall meteor', 'left:' + x + 'px;--s:20px;animation:none;top:-40px'); c.anim(m, [{top: '-60px', left: (x - 40) + 'px', opacity: 1}, {top: (c.h * .5) + 'px', left: x + 'px', opacity: 1, offset: .96}, {top: (c.h * .5) + 'px', opacity: 0}], {delay: t, dur: .38, ease: 'cubic-bezier(.5,0,1,.7)'});
        c.flash('rgba(255,244,208,.8)', .9, t + .36, .4, 6); c.ring(x, c.h * .5, c.w * .5, '#ff8a2a', t + .38, .8);
        c.stroke(svg, 'M' + x + ' ' + c.h * .5 + ' l' + r(-30, 30) + ' ' + r(8, 22) + ' l' + r(-20, 20) + ' ' + r(4, 12), '#2a1a10', 2, t + .38, .2, 1.4);
        c.spray(x, c.h * .5, c.by(8, 12, 16), {color: ['#ffd27a', '#ff8a2a', '#3a2418'], size: 5, dist: c.w * .3, gravity: 80, dur: 1.5, delay: t + .38, glow: true, shape: 'rect'});
      }
      c.shards(c.by(5, 6, 7), 2).forEach(function (poly) {
        var q = c.piece(poly), cc = q._c, tt = .1 + n * .3; q.style.visibility = 'hidden'; c.later(tt, function () { q.style.visibility = 'visible'; });
        fall(c, q, {dx: (cc[0] - c.w / 2) * r(.3, 1) + r(-20, 20), dy: r(60, 150), rot: r(-90, 90), delay: tt, dur: c.by(1.6, 2, 2.4), hold: .1});
        c.anim(q, [{filter: 'brightness(1.8) sepia(1) hue-rotate(-20deg) saturate(3)'}, {filter: 'brightness(.35) sepia(1)'}], {delay: tt, dur: c.by(1.6, 2, 2.4)});
      });
      c.anim(p, [{opacity: 1}, {opacity: 1, offset: .5}, {opacity: 0}], {dur: .1 + n * .3 + .05});
      c.shakeList(c.by(3, 4, 5), .5, .1 + n * .3);
      ladder(c, 'fire');
    };
  }
  function holes(o) {                                  // прожжён / пробит: раскалённые отверстия растут и соединяются, строка рассыпается
    return function (c) {
      var p = c.piece(), n = o.n ? o.n(c) : c.by(3, 5, 7), hs = [], i, col = o.color || '#ff8a2a', life = c.by(1.2, 1.8, 2.4);
      c.sound('fin-' + (o.snd || 'holes'));
      for (i = 0; i < n; i++) hs.push([c.w * r(.1, .9), c.h * r(.15, .85), 0, r(.6, 1.2)]);
      tween(c, life, .1, function (k) { maskHoles(p, hs.map(function (h) { return [h[0], h[1], h[3] * c.h * 1.2 * k]; })); });
      c.flash(o.glow || 'rgba(255,140,30,.4)', .6, 0, life);
      hs.forEach(function (h, i2) { c.ring(h[0], h[1], 36, col, .1 + i2 * .1, .6); c.spray(h[0], h[1], 4, {color: [col, '#ffffff'], size: 3, dist: 26, dur: .9, delay: .1 + i2 * .1, glow: true}); });
      c.anim(p, [{opacity: 1}, {opacity: 1, offset: .7}, {opacity: 0}], {dur: life + .5});
      c.later(life, function () { c.spray(c.w / 2, c.h / 2, c.by(10, 18, 28), {color: o.dust || LAD.ash.col, size: 4, dist: c.w * .35, gravity: c.h, dur: 1.8, spread: c.w * .4, shape: 'flake'}); });
      if (o.threads) { var svg = c.svg(); hs.forEach(function (h, k) { c.stroke(svg, 'M' + h[0] + ' ' + h[1] + ' q' + r(-20, 20) + ' ' + r(-14, 14) + ' ' + r(-40, 40) + ' ' + r(-20, 20), col, 1.4, .2 + k * .08, .3, .8); }); }
      ladder(c, o.ladder || 'fire');
    };
  }
  function rainbow() {                                 // радужные брызги: семь цветных полос разлетаются по-своему
    return function (c) {
      var cols = ['#ff4040', '#ff9a30', '#ffe040', '#55e070', '#40d8ff', '#4a6bff', '#b04aff'], lines = [], i;
      c.sound('fin-rainbow');
      for (i = 1; i < 7; i++) lines.push([[-10, c.h * i / 7], [c.w + 10, c.h * i / 7]]);
      c.flash('rgba(255,255,255,.6)', .9, 0, .4);
      c.cut(lines).forEach(function (poly, j) {
        var p = c.piece(poly), tint = c.node('fxf-tint', 'background:' + cols[j % 7] + ';clip-path:' + 'polygon(' + poly.map(function (q) { return q[0] + 'px ' + q[1] + 'px'; }).join(',') + ')');
        var g = j % 2 ? 1 : -1;
        c.anim(p, [{transform: 'none', opacity: 1}, {transform: 'translateX(' + g * 8 + 'px)', offset: .15, opacity: 1}, {transform: 'translate(' + g * c.w * r(.5, 1) + 'px,' + r(-30, 50) + 'px)', opacity: 0}], {delay: .2 + j * .08, dur: c.by(1.4, 1.8, 2.2), ease: 'ease-in'});
        c.anim(tint, [{opacity: 0}, {opacity: .6, offset: .2}, {transform: 'translate(' + g * c.w * r(.5, 1) + 'px,' + r(-30, 50) + 'px)', opacity: 0}], {delay: .2 + j * .08, dur: c.by(1.4, 1.8, 2.2), ease: 'ease-in'});
      });
      c.spray(c.w / 2, c.h / 2, c.by(14, 24, 36), {color: cols, size: 4, dist: c.w * .4, gravity: 40, dur: 1.8, delay: .2, glow: true, shape: 'rect', spread: c.w * .3});
      ladder(c, 'light');
    };
  }
  function storm() {                                   // буря возмездия: молнии, град, кислота — обуглена и разбита
    return function (c) {
      charred()(c);
      c.shards(c.by(4, 5, 6), 2).forEach(function (poly) { var q = c.piece(poly); q.style.visibility = 'hidden'; c.later(c.by(1.4, 1.8, 2.2), function () { q.style.visibility = 'visible'; }); q.style.filter = 'brightness(.12)'; fall(c, q, {dx: r(-60, 60), dy: r(60, 120), rot: r(-60, 60), delay: c.by(1.4, 1.8, 2.2), dur: 1.4, hold: .05}); });
      c.spray(c.w / 2, 0, c.by(8, 14, 22), {color: ['#cfeaff', '#ffffff'], size: 5, dist: 10, gravity: c.h * 1.2, dur: 1, delay: .6, spread: c.w * .45, shape: 'round'});
    };
  }

  function bleed() {                                   // кровотечение: строка краснеет, кровь стекает каплями, всё плавно гаснет к концу
    return function (c) {
      var p = c.piece(), i, end = c.len - .8;
      c.sound('fin-bleed');
      c.anim(p, [{filter: 'none', opacity: 1}, {filter: 'sepia(1) saturate(3) hue-rotate(-35deg) brightness(.85)', opacity: 1, offset: .4}, {filter: 'sepia(1) saturate(3) hue-rotate(-35deg) brightness(.55)', opacity: 0}], {dur: end, ease: 'ease-in-out'});
      c.flash('rgba(160,20,25,.4)', .7, 0, 1.4);
      for (i = 0; i < 14; i++) c.spray(r(c.w * .05, c.w * .95), c.h * .25, 1, {color: BLOOD, size: 4, dist: 4, gravity: c.h * 1.4, dur: 1.5, delay: i * (end - 1.5) / 14 + r(0, .2), shape: 'round'});
    };
  }

  /* ---------- семейства: имя анимации для лаборатории (в какой ситуации какая играет) ---------- */
  function fam(name, f) { return function (o) { var fn = f(o); fn.fam = name; fn.opts = o || {}; return fn; }; }
  cutP = fam('cut', cutP); chop = fam('chop', chop); strips = fam('strips', strips); pierce = fam('pierce', pierce); impale = fam('impale', impale); rubble = fam('rubble', rubble);
  squash = fam('squash', squash); launch = fam('launch', launch); pixels = fam('pixels', pixels); glassBreak = fam('glass', glassBreak); bite = fam('bite', bite); squeeze = fam('squeeze', squeeze);
  dragOff = fam('drag', dragOff); ashP = fam('ash', ashP); charred = fam('charred', charred); blast = fam('blast', blast); melt = fam('melt', melt); wilt = fam('wilt', wilt); wither = fam('wither', wither);
  radiate = fam('radiate', radiate); implode = fam('implode', implode); crt = fam('crt', crt); hush = fam('hush', hush); sink = fam('sink', sink); explode = fam('explode', explode); crater = fam('crater', crater);
  holes = fam('holes', holes); rainbow = fam('rainbow', rainbow); storm = fam('storm', storm); bleed = fam('bleed', bleed); starCrack = fam('rubble', starCrack);

  /* ---------- привязка к оружию, снарядам, типам, заклинаниям ---------- */
  var cutBlade = cutP({}), cutBig = cutP({extra: 1});
  var A = {
    // огнестрел: сквозные отверстия; лазер испепеляет, антиматерия стирает
    'w:pistol': pierce({}), 'w:musket': pierce({}), 'w:revolver': pierce({}), 'w:rifle-hunting': pierce({}), 'w:pistol-automatic': pierce({n: 3}), 'w:rifle-automatic': pierce({n: 6}), 'w:shotgun': pierce({n: 7}),
    'w:laser-pistol': ashP({fire: '#ff5a4a', char: '#2a0c0a'}), 'w:laser-rifle': ashP({fire: '#ff5a4a', char: '#2a0c0a'}),
    'w:antimatter-rifle': pixels({color: '#8f6bff', flash: 'rgba(143,107,255,.5)', sweep: 1, wind: 1, snd: 'disintegrate', ladder: 'force'}),
    'w:double-bladed-scimitar': cutBig, 'w:flensing-claws': strips(),
    // рубящее и колющее
    'w:longsword': cutBlade, 'w:scimitar': cutBlade, 'w:glaive': cutBlade, 'w:sickle': cutBlade, 'w:greatsword': cutBig, 'w:slash': cutBlade, 'type:slash': cutBlade,
    'w:handaxe': chop({}), 'w:battleaxe': chop({}), 'w:greataxe': chop({}), 'w:halberd': chop({diag: 1}), 'w:handaxe-thrown': chop({}), 'w:whip': strips(),
    'w:dagger': pierce({}), 'w:shortsword': pierce({}), 'w:rapier': pierce({n: 3}), 'w:pierce': pierce({}), 'type:pierce': pierce({}), 'n:sting': pierce({venom: 1}),
    'w:spear': impale({}), 'w:pike': impale({}), 'w:lance': impale({far: .9, snd: 'impale'}), 'w:trident': impale({prongs: 1}), 'w:javelin': impale({}), 'w:spear-thrown': impale({}), 'w:trident-thrown': impale({prongs: 1}),
    'w:war-pick': rubble({snd: 'rubble'}), 'w:morningstar': rubble({more: 1}), 'w:flail': rubble({more: 1}), 'w:sling': starCrack(),
    'w:dagger-thrown': cutP({fold: 1, snd: 'cut'}),
    // дробящее и рукопашное
    'w:club': squash({}), 'w:greatclub': squash({}), 'w:mace': squash({}), 'w:quarterstaff': squash({}), 'w:light-hammer': squash({}), 'w:light-hammer-thrown': squash({}), 'w:bludg': squash({}), 'type:bludg': squash({}),
    'w:maul': squash({big: 1}), 'w:warhammer': squash({big: 1}), 'n:slam': squash({big: 1}),
    'w:punch': launch({}), 'w:unarmed': launch({}), 'w:headbutt': launch({far: 1}), 'w:kick': launch({up: 1}), 'w:shield': launch({far: 1.1}), 'w:flurry': pixels({}), 'w:improvised': glassBreak({ladder: 'dust', ring: '#a89070', tint: '#c9a66b'}),
    'w:grapple': squeeze(), 'n:squeeze': squeeze(), 'w:slamground': squash({big: 1}), 'n:punch': launch({}), 'n:kick': launch({up: 1}),
    // снаряды
    'w:shortbow': impale({sag: 1, snd: 'pinned', color: '#c9a66b'}), 'w:longbow': impale({far: .6, snd: 'pinned', color: '#8a6a3d', w: 4}),
    'w:crossbow-light': impale({far: .55, snd: 'bolt', color: '#cfd6df'}), 'w:crossbow-hand': pierce({}), 'w:crossbow-heavy': impale({burst: 1, snd: 'bolt', w: 6, color: '#e0e6ee'}),
    'w:dart': pierce({}), 'w:blowgun': pierce({venom: 1}),
    'w:alchemists-fire': ashP({fire: '#ff7a1a', char: '#1a1008'}), 'i:alchemists-fire': ashP({fire: '#ff7a1a', char: '#1a1008'}), 'i:oil': ashP({fire: '#d9a43a', char: '#2a1a08'}), 'i:holy-water': radiate({}), 'w:holy-water': radiate({}), 'i:torch': ashP({}), 'w:torch': ashP({}),
    // природное оружие
    'n:bite': bite(), 'n:tentacle': dragOff(),
    // типы урона
    'type:fire': ashP({}), 'type:cold': F.shatter, 'type:lightning': charred(), 'type:thunder': blast(), 'type:acid': melt({}), 'type:poison': wilt({}), 'type:necrotic': wither({}),
    'type:radiant': radiate({rays: 1}), 'type:force': implode(), 'type:psychic': crt(),
    // заклинания
    's:fireball': explode(), 's:meteor-swarm': crater(), 's:burning-hands': ashP({diag: 1}), 's:fire-bolt': ashP({}), 's:produce-flame': ashP({}), 's:scorching-ray': ashP({}),
    's:flame-strike': ashP({fire: '#ffe48a', char: '#3a2a10', glow: 'rgba(255,230,150,.55)'}), 's:fire-storm': ashP({}), 's:wall-of-fire': ashP({}), 's:heat-metal': ashP({fire: '#ff4a1a', char: '#3a1a10'}), 's:flame-blade': cutP({color: '#ff9a2a', snd: 'cut'}),
    's:hellish-rebuke': ashP({fire: '#ff3a2a', char: '#2a0808', glow: 'rgba(255,50,30,.5)'}), 's:magic-missile': holes({color: '#c58bff', glow: 'rgba(190,140,255,.4)', n: function (c) { return c.by(3, 5, 7); }, ladder: 'force', dust: ['#e6d2ff', '#c58bff']}),
    's:eldritch-blast': holes({color: '#a35cff', glow: 'rgba(160,90,255,.4)', threads: 1, ladder: 'force', dust: ['#a35cff', '#2a0f3a']}),
    's:acid-splash': melt({}), 's:acid-arrow': melt({}), 's:lightning-bolt': charred(), 's:call-lightning': charred(), 's:chain-lightning': charred(), 's:shocking-grasp': charred(), 's:storm-of-vengeance': storm(),
    's:thunderwave': launch({far: 1.6, dir: 1}), 's:shatter': glassBreak({snd: 'glass', ring: '#b9c4d8', ladder: 'dust'}),
    's:ray-of-frost': F.shatter, 's:cone-of-cold': F.shatter, 's:ice-storm': F.shatter,
    's:sacred-flame': radiate({rays: 1}), 's:sunbeam': radiate({rays: 1, color: '#fff3b0'}), 's:guiding-bolt': radiate({}), 's:moonbeam': radiate({rays: 1, color: '#cfe4ff'}), 's:spirit-guardians': radiate({orbit: 1}),
    's:spiritual-weapon': squash({big: 1}), 's:inflict-wounds': wither({}), 's:chill-touch': wither({}), 's:harm': wither({}), 's:circle-of-death': wither({}), 's:blight': wither({}), 's:vampiric-touch': wither({}), 's:finger-of-death': wither({skull: 1}),
    's:disintegrate': pixels({color: '#7dff9a', flash: 'rgba(125,255,154,.5)', sweep: 1, wind: 1, snd: 'disintegrate', ladder: 'acid'}), 's:power-word-kill': hush(),
    's:cloudkill': wilt({cloud: 1}), 's:stinking-cloud': wilt({cloud: 1, cloudColor: '#c8d84a'}), 's:poison-spray': wilt({}), 's:prismatic-spray': rainbow(),
    's:vicious-mockery': crt(), 's:phantasmal-killer': crt(), 's:weird': crt(), 's:earthquake': rubble({more: 2, snd: 'rubble'}), 's:branding-smite': radiate({cracks: 1, rays: 1}),
    // умения и окружение
    'f:divine-smite': radiate({cracks: 1, rays: 1}), 'f:sneak-attack': hush(),
    'e:fall': sink({color: '#a89070', ladder: 'dust'}), 'e:drowning': sink({color: '#58a6ff', ladder: 'ice'}), 'e:trap-spikes': pierce({n: 4}), 'e:trap-dart': pierce({venom: 1}), 'e:trap-boulder': squash({big: 1}),
    'e:trap-fire': ashP({}), 'e:lava': ashP({fire: '#ff4a1a', char: '#1a0a06'}), 'e:cold-exposure': F.shatter, 'e:heat-exposure': ashP({}), 'e:acid-bath': melt({}), 'e:poison-potion': wilt({}), 'e:bleed': bleed()
  };
  Object.keys(A).forEach(function (k) { F[k] = A[k]; });
  // дыхание дракона и существ: по типу урона из удара
  F['w:breath'] = F['n:breath'] = function (c) {
    var t = (c.hit.t && c.hit.t[0]) || 'fire', fn = F['type:' + t] || F['type:fire'];
    var band = c.node('fxf-band'); c.anim(band, [{left: '-50%', opacity: 0}, {opacity: 1, offset: .15}, {left: '110%', opacity: .4}], {dur: .8, ease: 'ease-in'});
    FX.finalRun(c, fn)(c);
  };
  F.shatter.fam = 'shatter'; F.claws.fam = 'claws'; F.cut.fam = 'cut'; F.ash.fam = 'ash';
  FX.FINALS_CATALOG = Object.keys(F).filter(function (k) { return k.indexOf(':') > 0; });
  // семейство -> ключи, где оно играет (лаборатория показывает это под выбором)
  FX.FINAL_FAMILIES = {};
  FX.FINALS_CATALOG.concat(['claws']).forEach(function (k) { var f = F[k].fam || k; (FX.FINAL_FAMILIES[f] = FX.FINAL_FAMILIES[f] || []).push(k); });


  /* ==========================================================================
     Перерисованные семейства (новая версия финалов; прежние сценарии выше остаются для переключателя «Прежняя»).
     FX.FINALS_NEXT[семейство](c, параметры семейства). Свои формы рисуют на общем canvas движка (c.paint, c.add).
     ========================================================================== */
  var N = FX.FINALS_NEXT, NOTE = FX.FINAL_NOTES_NEXT = FX.FINAL_NOTES_NEXT || {};
  function pick(a) { return a[Math.floor(Math.random() * a.length)]; }
  function cl(t) { return Math.max(0, Math.min(1, t)); }
  function eo(t) { t = cl(t); return 1 - Math.pow(1 - t, 3); }
  function ei(t) { t = cl(t); return t * t * t; }
  function eio(t) { t = cl(t); return t < .5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2; }
  function rgbOf(hex, fb) { var m = /^#([\da-f]{2})([\da-f]{2})([\da-f]{2})$/i.exec(hex || ''); return m ? [1, 2, 3].map(function (i) { return parseInt(m[i], 16); }).join(',') : fb; }
  function showAt(c, node, t) { node.style.visibility = 'hidden'; c.later(t, function () { node.style.visibility = 'visible'; }); }
  function hideAt(c, node, t) { c.later(t, function () { node.style.visibility = 'hidden'; }); }
  function puffs(c, x, y, n, o) {                        // пыль стелется по полу в обе стороны
    o = o || {};
    for (var i = 0; i < n; i++) c.add({shape: 'smoke', x: x + r(-10, 10), y: y + r(-4, 3), vx: (i % 2 ? 1 : -1) * r(o.v0 || 120, o.v1 || 380), vy: -r(5, 36), k: 2.4,
      s: r(10, 22) * (o.size || 1), grow: 26, life: r(.9, 1.6), wait: (o.wait || 0) + r(0, o.spread || 0), rgb: o.rgb || '190,178,160', a: o.a || .3});
  }
  function zig(x0, y0, x1, y1, n, amp) {                 // ломаная трещина
    var d = 'M' + x0.toFixed(1) + ' ' + y0.toFixed(1), i;
    for (i = 1; i <= n; i++) { var k = i / n; d += ' L' + (x0 + (x1 - x0) * k + (i < n ? r(-amp, amp) : 0)).toFixed(1) + ' ' + (y0 + (y1 - y0) * k + (i < n ? r(-amp, amp) : 0)).toFixed(1); }
    return d;
  }

  // укол: узкий луч света пробивает строку насквозь, от прокола — трещинки и кровь по ходу удара; после последнего укола строка переламывается, как доска
  function thrust(c, x, y, len, col, wait) {
    var rgb = rgbOf(col, '234,242,255');
    FX.finStreak(c, x - len * 1.5, y, x + 8, y, {w: 9, len: len, dur: .07, fade: .22, wait: wait, col: rgb});
    FX.finStreak(c, x, y, x + len * .5, y, {w: 4, len: len * .4, dur: .07, fade: .16, wait: wait + .07, col: rgb});      // вышел с другой стороны
  }
  N.pierce = function (c, o) {
    var n = o.n || 1, venom = o.venom, col = venom ? '#9be36a' : '#eaf2ff', base = c.piece(), holes = [], pts = [], i, svg = c.svg(), len = Math.max(150, c.w * .3), tint = 'sepia(.5) hue-rotate(50deg) saturate(1.6) brightness(.85)';
    c.sound(venom ? 'fin-sting' : n === 3 ? 'fin-rapier' : n > 3 ? 'fin-spikes' : 'fin-pierce');
    for (i = 0; i < n; i++) pts.push([n === 1 ? c.w * r(.42, .6) : c.w * (.22 + .56 * i / (n - 1)) + r(-10, 10), c.h * (n === 1 ? .5 : r(.32, .68))]);
    c.hitX = pts[0][0];
    if (venom) c.anim(base, [{filter: 'none'}, {filter: tint}], {delay: .3, dur: 1.2});
    pts.forEach(function (pt, i2) {
      var t = .04 + i2 * .2, hit = t + .07, j;
      thrust(c, pt[0], pt[1], len, col, t);
      c.later(hit, function () {
        c.cvRing(pt[0], pt[1], 3, 34, .9, col, 0, .4, 2);
        c.spray(pt[0], pt[1], 6, {color: venom ? ['#7bc96f', '#b6e63a'] : BLOOD, size: 4, dist: 46, gravity: 50, dur: .9, a0: -.6, a1: .6});
        c.spray(pt[0], pt[1], 4, {color: ['#ffffff', col], size: 2.4, dist: 40, dur: .5, glow: true});
      });
      tween(c, .18, hit, function (k) { holes[i2] = [pt[0], pt[1], 5.5 * eo(k)]; maskHoles(base, holes.filter(Boolean)); });
      for (j = 0; j < 5; j++) { var a = j / 5 * Math.PI * 2 + r(-.4, .4), l = r(8, 18); c.stroke(svg, 'M' + pt[0] + ' ' + pt[1] + ' L' + (pt[0] + Math.cos(a) * l).toFixed(1) + ' ' + (pt[1] + Math.sin(a) * l * .7).toFixed(1), col, 1.3, hit + .02, .08, 1.2); }
    });
    var last = pts[pts.length - 1], T = .04 + (n - 1) * .2 + .5;
    hideAt(c, base, T);
    c.cut([[[last[0] + 6, -4], [last[0] - 6, c.h + 4]]]).forEach(function (poly) {
      var q = c.piece(poly), left = q._c[0] < last[0], ang = (left ? 1 : -1) * r(16, 26);
      showAt(c, q, T); maskHoles(q, pts.map(function (pt) { return [pt[0], pt[1], 5.5]; }));
      if (venom) q.style.filter = tint;
      q.style.transformOrigin = (left ? 0 : c.w) + 'px ' + c.h + 'px';
      c.anim(q, [{transform: 'none', opacity: 1, easing: 'cubic-bezier(.2,.8,.4,1)'}, {transform: 'rotate(' + ang * .45 + 'deg)', opacity: 1, offset: .22, easing: 'cubic-bezier(.5,0,.9,.6)'},
        {transform: 'translate(0px,' + r(90, 140).toFixed(0) + 'px) rotate(' + ang * 1.7 + 'deg)', opacity: 0}], {delay: T, dur: 1.8, ease: 'linear'});
    });
    c.spray(last[0], c.h * .6, 8, {color: venom ? ['#7bc96f', '#b6e63a'] : BLOOD, size: 4, dist: 20, gravity: c.h * 1.4, dur: 1.4, delay: T});
    if (venom) for (i = 0; i < 14; i++) c.add({x: r(.1, .9) * c.w, y: c.h * r(.3, .9), vy: -r(20, 60), wob: 16, s: r(3, 6), life: r(.9, 1.5), wait: r(.4, 2.4), color: '#9be36a', glow: true, add: true, a: .8});
    ladder(c, venom ? 'poison' : 'blood', last[0], last[1]);
  };
  NOTE.pierce = 'узкий луч пробивает строку, от прокола трещинки и кровь, строка переламывается, как доска';

  // дробящее: удар сверху проминает строку углом в точке удара, пыль стелется по полу, половины обваливаются
  N.squash = function (c, o) {
    var big = o.big, x = c.w * r(.42, .58), dip = c.h * (big ? 1.1 : .7), base = c.piece(), svg = c.svg(), hit = .1;
    c.sound('fin-' + (big ? 'smash' : 'squash'));
    c.swipe(x, -c.h * 2.4, x, c.h * .45, '#fff3d0', big ? 6 : 4, 0, .08);
    hideAt(c, base, hit);
    c.cut([[[x, -4], [x + r(-6, 6), c.h + 4]]]).forEach(function (poly) {
      var q = c.piece(poly), left = q._c[0] < x, span = left ? x : c.w - x, a = Math.atan2(dip, span) * 180 / Math.PI * (left ? 1 : -1);
      showAt(c, q, hit);
      q.style.transformOrigin = (left ? 0 : c.w) + 'px ' + (c.h / 2) + 'px';
      c.anim(q, [{transform: 'none', opacity: 1, easing: 'cubic-bezier(.2,.9,.3,1)'}, {transform: 'rotate(' + a + 'deg)', opacity: 1, offset: .06}, {transform: 'rotate(' + a * .82 + 'deg)', opacity: 1, offset: .11},
        {transform: 'rotate(' + a + 'deg)', opacity: 1, offset: .38, easing: 'cubic-bezier(.45,0,.9,.6)'},
        {transform: 'translate(' + ((left ? -1 : 1) * r(10, 30)).toFixed(0) + 'px,' + r(110, 160).toFixed(0) + 'px) rotate(' + a * 2.6 + 'deg)', opacity: 0}], {delay: hit, dur: 2.2, ease: 'linear'});
    });
    c.later(hit, function () {
      puffs(c, x, c.h, big ? 18 : 12, {size: big ? 1.3 : 1});
      c.spray(x, c.h * .6, big ? 26 : 16, {color: DUST, size: 4, dist: c.h * 2.2, gravity: 160, dur: 1.2, a0: -2.7, a1: -.45, shape: 'rect'});
      c.cvRing(x, c.h, 6, c.w * (big ? .6 : .4), .18, '#fff3d0', 0, .6, 3);
      if (big) { c.shakeList(5, .5, 0); c.cvRing(x, c.h, 6, c.w * .9, .14, '#e0c89a', .08, .8, 2); }
    });
    c.stroke(svg, zig(x, -2, x + r(-4, 4), c.h + 2, 3, 4), '#fff3d0', 2.4, hit, .1, .6);
    if (big) { c.stroke(svg, zig(x, c.h, x - c.w * .4, c.h + r(-4, 4), 6, 5), '#fff3d0', 1.8, hit, .25, 1); c.stroke(svg, zig(x, c.h, x + c.w * .4, c.h + r(-4, 4), 6, 5), '#fff3d0', 1.8, hit, .25, 1); }
    ladder(c, 'dust', x, c.h * .9);
  };
  NOTE.squash = 'удар сверху проминает строку углом, пыль стелется по полу, половины обваливаются';

  // раздавлен: тиски тремя рывками, строка дрожит, ломается гармошкой к центру и лопается
  N.squeeze = function (c) {
    var base = c.piece(), n = 8, cx = c.w / 2, lines = [], i, T = 1, f = .6, jerk = 'cubic-bezier(.2,.9,.3,1)';
    c.sound('fin-squeeze');
    c.anim(base, [{transform: 'none', easing: jerk}, {transform: 'scale(.9,1.04)', offset: .14}, {transform: 'scale(.88,1.05)', offset: .32, easing: jerk}, {transform: 'scale(.76,1.08)', offset: .46},
      {transform: 'scale(.74,1.09)', offset: .64, easing: jerk}, {transform: 'scale(' + f + ',1.12)', offset: .8}, {transform: 'scale(' + f + ',1.12)'}], {dur: T, ease: 'linear'});
    c.anim(base, [{translate: '-1.5px 0'}, {translate: '1.5px 0'}], {delay: .15, dur: .05, iter: 16, ease: 'linear'});
    [.14, .46, .8].forEach(function (k) { c.later(k * T, function () { c.spray(r(.2, .8) * c.w, c.h * r(.2, .8), 4, {color: DUST, size: 3, dist: 24, gravity: 60, dur: .6, shape: 'rect'}); }); });
    hideAt(c, base, T);
    for (i = 1; i < n; i++) lines.push([[c.w * i / n + r(-8, 8), -4], [c.w * i / n + r(-8, 8), c.h + 4]]);
    c.cut(lines).forEach(function (poly, j) {
      var q = c.piece(poly), off = q._c[0] - cx, sgn = j % 2 ? 1 : -1;
      showAt(c, q, T);
      c.anim(q, [{transform: 'translateX(' + (-off * (1 - f)).toFixed(1) + 'px) scale(' + f + ',1.12)', opacity: 1},
        {transform: 'translateX(' + (-off * .82).toFixed(1) + 'px) perspective(260px) rotateY(' + sgn * 70 + 'deg) scale(.5,1.18)', opacity: 1, offset: .55},
        {transform: 'translateX(' + (-off * .96).toFixed(1) + 'px) perspective(260px) rotateY(' + sgn * 88 + 'deg) scale(.15,.5)', opacity: 0}], {delay: T, dur: .55, ease: 'cubic-bezier(.6,0,.9,.5)'});
    });
    c.later(T + .45, function () {
      c.flash('rgba(200,30,30,.5)', .8, 0, .4);
      c.cvRing(cx, c.h / 2, 4, c.w * .35, .3, '#ff6a5a', 0, .5, 3);
      c.spray(cx, c.h / 2, 30, {color: BLOOD, size: 5, dist: c.w * .3, gravity: 120, dur: 1.4, shape: 'rect'});
      c.spray(cx, c.h / 2, 14, {color: BLOOD, size: 4, dist: c.h * 2, gravity: 200, dur: 1.2});
    });
    ladder(c, 'blood');
  };
  NOTE.squeeze = 'тиски сжимают строку рывками, она ломается гармошкой и лопается';

  // щупальце с присосками выползает слева, обвивает строку и утаскивает её за край
  N.drag = function (c) {
    var base = c.piece(), y = c.h * .55, tx = c.w * r(.5, .64), bx = -110, by = c.h * 1.8, W = c.w, M = 40;
    c.sound('fin-drag');
    c.anim(base, [{transform: 'none', filter: 'none', opacity: 1}, {transform: 'none', offset: .3}, {transform: 'translateX(-6px) skewX(4deg)', offset: .36}, {transform: 'translateX(4px)', offset: .44},
      {transform: 'translateX(0)', offset: .52, easing: 'cubic-bezier(.6,0,.95,.5)'}, {transform: 'translateX(' + (-W * 1.35).toFixed(0) + 'px) skewX(18deg)', filter: 'blur(3px)', opacity: 0}], {dur: 1.6, ease: 'linear'});
    c.paint(function (g, t) {
      var reach = eo(t / .48), curl = eio((t - .48) / .32), dx = t > .83 ? -W * 1.35 * Math.pow(cl((t - .83) / .77), 2.2) : 0, al = t > 1.4 ? Math.max(0, 1 - (t - 1.4) / .35) : 1, pts = [], i;
      if (reach <= 0 || al <= 0) return;
      for (i = 0; i <= M; i++) {
        var u = i / M * reach, px, py;
        if (u <= .78) { var s = u / .78; px = bx + (tx - bx) * s; py = by + (y - by) * Math.pow(s, .6) + Math.sin(s * 6 - t * 9) * 9 * (1 - s) * (1 - curl * .7); }
        else { var cu = (u - .78) / .22, th = cu * Math.PI * 1.7, sx = tx + cu * 50, cx2 = tx + Math.sin(th) * 17, cy2 = y - (1 - Math.cos(th)) * 15; px = sx + (cx2 - sx) * curl; py = y + (cy2 - y) * curl; }
        pts.push([px + dx, py]);
      }
      var L = [], R = [], wid = function (k) { return 15 * (1 - k) + 2.5; };
      pts.forEach(function (p, k) {
        var a = pts[Math.max(0, k - 1)], b = pts[Math.min(pts.length - 1, k + 1)], nx = -(b[1] - a[1]), ny = b[0] - a[0], d = Math.hypot(nx, ny) || 1, w2 = wid(k / M);
        L.push([p[0] + nx / d * w2 / 2, p[1] + ny / d * w2 / 2]); R.push([p[0] - nx / d * w2 / 2, p[1] - ny / d * w2 / 2, nx / d, ny / d, w2]);
      });
      g.globalAlpha = al; g.lineJoin = 'round';
      g.shadowColor = 'rgba(0,0,0,.6)'; g.shadowBlur = 10; g.shadowOffsetY = 4;
      g.fillStyle = '#5e2c6e'; g.strokeStyle = '#2a0e33'; g.lineWidth = 1.6;
      g.beginPath(); L.forEach(function (p, k) { g[k ? 'lineTo' : 'moveTo'](p[0], p[1]); }); R.slice().reverse().forEach(function (p) { g.lineTo(p[0], p[1]); }); g.closePath(); g.fill(); g.stroke();
      g.shadowBlur = 0; g.shadowOffsetY = 0;
      g.strokeStyle = 'rgba(190,130,210,.55)'; g.lineWidth = 2; g.beginPath(); L.forEach(function (p, k) { g[k ? 'lineTo' : 'moveTo'](p[0] * .6 + pts[k][0] * .4, p[1] * .6 + pts[k][1] * .4); }); g.stroke();
      g.fillStyle = '#e6b2da';
      R.forEach(function (p, k) { if (k % 3 || k < 2 || k > pts.length - 3) return; g.beginPath(); g.arc(p[0] - p[2] * 1.5, p[1] - p[3] * 1.5, Math.max(1.2, p[4] * .2), 0, 7); g.fill(); });
    }, {life: 1.8});
    c.later(.5, function () { c.spray(tx, y, 10, {color: ['#5e2c6e', '#b07ac8', '#2a0e33'], size: 4, dist: 30, gravity: 80, dur: .9}); });
    c.later(.85, function () { for (var i = 0; i < 10; i++) c.add({shape: 'smoke', x: r(.2, .9) * W, y: y + r(-6, 6), vx: -r(200, 500), vy: r(-10, 10), k: 2, s: r(10, 18), grow: 20, life: r(.6, 1), rgb: '80,40,100', a: .3}); });
    ladder(c, 'dark');
  };
  NOTE.drag = 'щупальце с присосками выползает, обвивает строку и утаскивает её за край';

  // яд: от точки удара расползаются ядовитые жилы, строка зеленеет и оседает, пузыри и стелющийся туман, края разъедает
  N.wilt = function (c, o) {
    var base = c.piece(), svg = c.svg(), x = c.w * r(.35, .65), y = c.h * .5, cloud = o.cloud, col = o.cloudColor || '#8fe36a', rgb = rgbOf(o.cloudColor, '120,205,110'), i;
    c.sound('fin-wilt');
    for (i = 0; i < 9; i++) {
      var a = i / 9 * Math.PI * 2 + r(-.3, .3), d = 'M' + x.toFixed(0) + ' ' + y.toFixed(0), px = x, py = y, k;
      for (k = 0; k < 4; k++) { px += Math.cos(a + r(-.6, .6)) * c.w * r(.03, .07); py = Math.max(-2, Math.min(c.h + 2, py + Math.sin(a + r(-.6, .6)) * c.h * r(.12, .25))); d += ' L' + px.toFixed(0) + ' ' + py.toFixed(0); }
      c.stroke(svg, d, col, 1.6, .08 + i * .03, .7, 1.1);
    }
    c.anim(base, [{filter: 'none'}, {filter: 'sepia(.6) hue-rotate(50deg) saturate(1.8) brightness(.8)', offset: .45}, {filter: 'sepia(.8) hue-rotate(60deg) saturate(1.4) brightness(.55)'}], {dur: 3.4});
    base.style.transformOrigin = '50% 100%';
    c.anim(base, [{transform: 'none'}, {transform: 'none', offset: .3}, {transform: 'translate(0px,' + (c.h * .15).toFixed(0) + 'px) skewY(1.5deg) scaleY(.82)'}], {delay: .2, dur: 3, ease: 'ease-in'});
    var dd = c.dissolve(col, '#1e3a10');
    if (dd) { dd.apply(base.firstChild); dd.run(1.9, 1.1); } else c.anim(base, [{opacity: 1}, {opacity: 0}], {delay: 1.1, dur: 1.9});
    for (i = 0; i < (cloud ? 26 : 16); i++) c.add({x: r(.05, .95) * c.w, y: c.h * r(.3, 1), vy: -r(20, 60), wob: 16, s: r(3, 6.5), life: r(.9, 1.6), wait: r(.3, 2.6), color: pick([col, '#d8ffb0']), glow: true, add: true, a: .8});
    puffs(c, x, c.h * .9, cloud ? 22 : 10, {v0: 30, v1: 110, size: cloud ? 1.8 : 1.1, rgb: rgb, a: cloud ? .32 : .2, wait: .3, spread: cloud ? 1.6 : 1});
    c.spray(c.w / 2, c.h, 8, {color: [col, '#b6e63a'], size: 4, dist: 10, gravity: c.h * 1.3, dur: 1.4, delay: 1.3, spread: c.w * .35});
    ladder(c, 'poison');
  };
  NOTE.wilt = 'ядовитые жилы расползаются, строка зеленеет и оседает, пузыри и туман, края разъедает';

  // стрела и болт: настоящий снаряд влетает, дрожит в строке и уносит её с собой. Копьё и трезубец не рисуем (оружия в финалах нет) — lunge ниже
  function weaponSvg(kind, L, color, w) {
    var steel = '<linearGradient id="fxfw-s" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ffffff"/><stop offset=".5" stop-color="#cfd6df"/><stop offset="1" stop-color="#7d8794"/></linearGradient>';
    var s = '<svg viewBox="0 0 ' + (L + 4) + ' 40" width="100%" height="100%" overflow="visible"><defs>' + steel + '</defs>', wood = color || '#8a5a2c', th;
    if (kind === 'arrow') {
      s += '<rect x="0" y="18.6" width="' + (L - 16) + '" height="2.8" rx="1.2" fill="' + wood + '"/>' +
        '<path d="M2 19 L22 19 L30 11 L12 11 Z" fill="#c0262d"/><path d="M2 21 L22 21 L30 29 L12 29 Z" fill="#f2ead6"/>' +
        '<path d="M' + (L - 18) + ' 14 L' + L + ' 20 L' + (L - 18) + ' 26 L' + (L - 14) + ' 20 Z" fill="url(#fxfw-s)" stroke="#5a626c" stroke-width=".8"/>';
    } else {
      th = Math.max(3.6, (w || 5) * .9);
      s += '<rect x="0" y="' + (20 - th / 2) + '" width="' + (L - 14) + '" height="' + th + '" rx="1.5" fill="' + (color || '#9aa3ae') + '" stroke="#4a525c" stroke-width=".6"/>' +
        '<path d="M2 ' + (20 - th / 2) + ' L16 ' + (20 - th / 2) + ' L20 13 L8 13 Z" fill="#3a3f46"/><path d="M2 ' + (20 + th / 2) + ' L16 ' + (20 + th / 2) + ' L20 27 L8 27 Z" fill="#3a3f46"/>' +
        '<path d="M' + (L - 16) + ' 13 L' + L + ' 20 L' + (L - 16) + ' 27 Z" fill="url(#fxfw-s)" stroke="#5a626c" stroke-width=".8"/>';
    }
    return s + '</svg>';
  }
  // копьё, пика, трезубец: удар проходит строку насквозь (у трезубца — тремя лучами), в проколах горит свет, строку срывает с места и уносит вбок
  function lunge(c, o) {
    var w = c.w, h = c.h, y = h / 2, x = w * r(.46, .56), base = c.piece(), svg = c.svg(), hit = .12, Q = .45, D = 1.9, dist = w * (o.far || .5), pl = FX.finPale(c), col = pl ? '#5a3010' : '#fff0d0';
    var ys = o.prongs ? [y - h * .29, y, y + h * .29] : [y], R = h * (o.prongs ? .1 : .19), endT = 'translate(' + dist.toFixed(0) + 'px,' + (h * .5).toFixed(0) + 'px) rotate(7deg)';
    c.sound(o.prongs ? 'fin-trident' : 'fin-impale'); c.hitX = x;
    ys.forEach(function (yy, i) {
      var late = i === 1 || ys.length === 1 ? 0 : .02, j;
      FX.finStreak(c, -90, yy, x + 10, yy, {w: h * (o.prongs ? .16 : .3), len: w * .5, dur: hit, fade: .3, wait: late});
      FX.finStreak(c, x, yy, Math.min(w + 60, x + w * .42), yy, {w: h * (o.prongs ? .1 : .18), len: w * .3, dur: .1, fade: .26, wait: hit + late});      // вышел с другой стороны
      for (j = 0; j < 4; j++) { var a = j / 4 * Math.PI * 2 + r(.3, 1.1), l = r(10, 24); c.stroke(svg, zig(x, yy, x + Math.cos(a) * l, yy + Math.sin(a) * l * .6, 3, 2), col, 1.5, hit + .02, .1, 1); }
    });
    tween(c, .1, hit, function (k) { maskHoles(base, ys.map(function (yy) { return [x, yy, R * eo(k)]; })); });
    c.paint(function (g, t) {                             // края проколов горят и остывают
      g.strokeStyle = col; g.lineWidth = 2; g.shadowColor = '#ffb060'; g.shadowBlur = pl ? 0 : 12; g.globalAlpha = Math.max(0, 1 - t / Q);
      ys.forEach(function (yy) { g.beginPath(); g.arc(x, yy, R + 1, 0, 7); g.stroke(); });
    }, {wait: hit, life: Q, add: !pl});
    c.later(hit, function () {
      c.cvRing(x, y, 4, 66, .6, '#ffffff', 0, .5, 2.6);
      c.spray(x, y, 12, {color: BLOOD, size: 4, dist: 60, gravity: 70, dur: 1.1, a0: -.6, a1: .6});
      c.spray(x, y, 10, {color: DUST, size: 3, dist: 60, gravity: 60, dur: 1.1, shape: 'rect', a0: -.9, a1: .9});
      c.shakeList(2, .2, 0);
    });
    c.anim(base, [{transform: 'none', opacity: 1, easing: 'cubic-bezier(.1,.9,.3,1)'}, {transform: 'translateX(12px) rotate(.6deg)', opacity: 1, offset: .04}, {transform: 'translateX(3px) rotate(-.6deg)', opacity: 1, offset: .09}, {transform: 'translateX(6px) rotate(.3deg)', opacity: 1, offset: .13},
      {transform: 'translateX(6px)', opacity: 1, offset: Q / (Q + D), easing: 'cubic-bezier(.5,0,.9,.6)'}, {transform: endT, opacity: 0}], {delay: hit, dur: Q + D, ease: 'linear'});
    ladder(c, 'dust', x, y);
  }
  N.impale = function (c, o) {
    if (o.snd !== 'pinned' && o.snd !== 'bolt') return lunge(c, o);
    var y = c.h / 2, x1 = c.w * r(.5, .6), kind = o.snd === 'pinned' ? 'arrow' : 'bolt', L = kind === 'bolt' ? Math.min(150, c.w * .2) : Math.min(230, c.w * .3);
    var base = c.piece(), hit = .12, Q = .45, D = 1.9, dist = c.w * (o.far || .5), g = o.dir || 1, sag = o.sag, endT = 'translate(' + (g * dist).toFixed(0) + 'px,' + (sag ? c.h * .8 : 6).toFixed(0) + 'px) rotate(' + g * (sag ? 8 : 3) + 'deg)';
    var tot = hit + Q + D;
    c.sound('fin-' + o.snd); c.hitX = x1;
    var wp = c.node('fxf-weapon', 'left:' + (x1 - L).toFixed(0) + 'px;top:' + (y - 20).toFixed(0) + 'px;width:' + (L + 4).toFixed(0) + 'px;height:40px');
    wp.innerHTML = weaponSvg(kind, L, o.color, o.w);
    c.swipe(-60, y, x1 - L * .6, y, '#ffffff', 2, 0, .1);
    c.anim(wp, [{transform: 'translateX(' + (-(x1 + 80)).toFixed(0) + 'px)', opacity: 1, easing: 'cubic-bezier(.5,0,1,.7)'}, {transform: 'none', offset: hit / tot},
      {transform: 'rotate(5deg)', offset: (hit + .05) / tot}, {transform: 'rotate(-3.5deg)', offset: (hit + .12) / tot}, {transform: 'rotate(2.2deg)', offset: (hit + .2) / tot},
      {transform: 'rotate(-1deg)', offset: (hit + .3) / tot}, {transform: 'none', opacity: 1, offset: (hit + Q) / tot, easing: 'cubic-bezier(.5,0,.9,.6)'}, {transform: endT, opacity: 0}], {dur: tot, ease: 'linear'});
    c.later(hit, function () {
      c.cvRing(x1, y, 4, 60, .6, '#ffffff', 0, .5, 2.5);
      c.spray(x1, y, 10, {color: BLOOD, size: 4, dist: 50, gravity: 70, dur: 1.1, a0: -.7, a1: .7});
      c.spray(x1 - L * .3, y, 8, {color: DUST, size: 3, dist: 40, gravity: 60, dur: 1.1, shape: 'rect'});
    });
    if (o.burst) {
      hideAt(c, base, hit);
      c.cut([[[x1, -4], [x1, c.h + 4]], [[-4, c.h * .5], [c.w + 4, c.h * .5]]]).forEach(function (poly) {
        var q = c.piece(poly); showAt(c, q, hit); fall(c, q, {dx: (q._c[0] - x1) * 1.4 + r(-30, 30), dy: r(40, 120), rot: r(-40, 40), delay: hit + .05, dur: 2, hold: .1});
      });
    } else c.anim(base, [{transform: 'none', opacity: 1, easing: 'cubic-bezier(.2,.8,.4,1)'}, {transform: 'translateX(' + g * 8 + 'px)', opacity: 1, offset: .05}, {transform: 'none', opacity: 1, offset: Q / (Q + D), easing: 'cubic-bezier(.5,0,.9,.6)'},
      {transform: endT, opacity: 0}], {delay: hit, dur: Q + D, ease: 'linear'});
    ladder(c, 'dust', x1, y);
  };
  N.pierce.impactAt = .11; N.impale.impactAt = .12;       // вспышка — когда укол или стрела долетели
  NOTE.impale = 'стрела или болт влетает, дрожит в строке и уносит её с собой; копьё и трезубец пробивают строку насквозь, её срывает с места';

  // молния: ветвистые мерцающие разряды сверху, негатив-вспышка, строка обугливается с тлеющими трещинами, сажа осыпается, дым
  function bolt(x0, y0, x1, y1, disp, depth, out) {
    if (!depth) { out.push([x1, y1]); return; }
    var mx = (x0 + x1) / 2 + r(-disp, disp), my = (y0 + y1) / 2 + r(-disp * .3, disp * .3);
    bolt(x0, y0, mx, my, disp / 2, depth - 1, out); bolt(mx, my, x1, y1, disp / 2, depth - 1, out);
  }
  function boltPath(x0, y0, x1, y1, disp) { var out = [[x0, y0]]; bolt(x0, y0, x1, y1, disp, 5, out); return out; }
  N.charred = function (c, o) {
    var base = c.piece(), svg = c.svg(), n = 3, i, bolts = [], top = -150;
    c.sound('fin-' + ((o && o.snd) || 'charred'));
    for (i = 0; i < n; i++) {
      var x = c.w * (.2 + .6 * i / (n - 1)) + r(-40, 40), set = [], v, b;
      for (v = 0; v < 3; v++) {
        var main = boltPath(x + r(-60, 60), top, x + r(-10, 10), c.h * r(.35, .7), 46), br = [];
        for (b = 0; b < 2; b++) { var s0 = main[Math.floor(r(.3, .7) * main.length)]; br.push(boltPath(s0[0], s0[1], s0[0] + r(-80, 80), s0[1] + r(30, 70), 18)); }
        set.push([main].concat(br));
      }
      bolts.push(set);
    }
    c.paint(function (g, t) {
      var on = [1, 1, 0, 1, .5, 1, 0, .8, 0, .5, 0, .3][Math.floor(t / .05)] || 0, v = Math.floor(t / .1) % 3;
      if (!on) return;
      g.globalCompositeOperation = 'lighter'; g.lineJoin = 'round'; g.lineCap = 'round';
      bolts.forEach(function (set) { set[v].forEach(function (pts, bi) {
        [[10, 'rgba(110,170,255,.25)'], [4.5, 'rgba(170,215,255,.6)'], [1.8, '#ffffff']].forEach(function (Lw) {
          g.globalAlpha = on; g.lineWidth = Lw[0] * (bi ? .55 : 1); g.strokeStyle = Lw[1];
          g.beginPath(); pts.forEach(function (q, k) { g[k ? 'lineTo' : 'moveTo'](q[0], q[1]); }); g.stroke();
        });
      }); });
    }, {life: .62, add: true});
    c.flash('rgba(210,235,255,.75)', .9, 0, .25);
    c.anim(base, [{filter: 'none'}, {filter: 'invert(1) hue-rotate(180deg) contrast(1.5)', offset: .03}, {filter: 'none', offset: .06}, {filter: 'invert(1) hue-rotate(180deg)', offset: .09},
      {filter: 'brightness(.22) contrast(1.4) sepia(.4)', offset: .3}, {filter: 'brightness(.18) contrast(1.4) sepia(.4)'}], {dur: 2.8, ease: 'linear'});
    c.anim(base, [{translate: '-1px 0'}, {translate: '1px 0'}], {delay: .1, dur: .05, iter: 10, ease: 'linear'});
    for (i = 0; i < 5; i++) { var ex = c.w * r(.1, .9); c.stroke(svg, zig(ex, c.h * r(0, .3), ex + r(-60, 60), c.h * r(.7, 1), 4, 8), '#ff9a3a', 1.3, .35 + i * .05, .3, 1.1); }
    var dd = c.dissolve('#ff7a2a', '#050505');
    if (dd) { dd.apply(base.firstChild); dd.run(1.6, 1.3); } else c.anim(base, [{opacity: 1}, {opacity: 0}], {delay: 1.3, dur: 1.6});
    c.spray(c.w / 2, c.h / 2, 20, {color: ['#cfe9ff', '#ffffff'], size: 2.5, dist: c.w * .4, gravity: 30, dur: 1, delay: .05, glow: true, spread: c.w * .45});
    for (i = 0; i < 16; i++) c.add({shape: 'smoke', x: r(.1, .9) * c.w, y: c.h * r(.2, .8), vx: r(-10, 10), vy: -r(25, 60), wob: 10, s: r(10, 20), grow: 18, life: r(1.4, 2.2), wait: r(.4, 2.2), rgb: '40,40,46', a: .32});
    c.later(1.3, function () { c.spray(c.w / 2, c.h * .8, 24, {color: ['rgba(30,28,30,.9)', 'rgba(70,66,70,.85)', '#ff8a3a'], size: 4, dist: 24, gravity: c.h * 1.3, dur: 2, spread: c.w * .45, shape: 'flake', jitter: 1}); });
    ladder(c, 'bolt');
  };
  NOTE.charred = 'ветвистые молнии, строка обугливается с тлеющими трещинами, сажа осыпается, дым';
  N.storm = function (c) {
    N.charred(c, {snd: 'storm'});
    c.shards(5, 2).forEach(function (poly) { var q = c.piece(poly); q.style.filter = 'brightness(.18) contrast(1.4) sepia(.4)'; showAt(c, q, 1.7); fall(c, q, {dx: r(-60, 60), dy: r(60, 120), rot: r(-60, 60), delay: 1.7, dur: 1.4, hold: .05}); });
    for (var i = 0; i < 40; i++) c.add({x: r(-.05, 1.05) * c.w, y: -r(20, 160), vy: r(380, 620), vx: r(-40, 40), s: r(2.5, 4.5), life: r(.6, .9), wait: r(.5, 2.2), color: pick(['#e6f4ff', '#ffffff']), glow: true, add: true});
  };
  NOTE.storm = 'ветвистые молнии и град, строка обуглена и разбита';

  // сила: гравитационный колодец — кольца сходятся, осколки строки и искры затягивает по спирали в точку, затем взрыв
  N.implode = function (c) {
    var cx = c.w / 2, cy = c.h / 2, base = c.piece(), T = 1.15, i, glow = 'sepia(.7) hue-rotate(-135deg) saturate(2) brightness(1.3)';     // лиловый в любой теме: просто поворот цвета делал тёплую строку зелёной
    c.sound('fin-implode');
    c.cvRing(cx, cy, c.w * .6, 10, .35, '#c58bff', 0, .9, 3);
    c.cvRing(cx, cy, c.w * .4, 6, .4, '#e6d2ff', .25, .8, 2);
    c.anim(base, [{filter: 'sepia(0) hue-rotate(0deg) saturate(1) brightness(1)'}, {filter: glow}], {dur: .3});
    hideAt(c, base, .3);
    c.shards(7, 2).forEach(function (poly) {
      var q = c.piece(poly), dx = cx - q._c[0], dy = cy - q._c[1], d = Math.hypot(dx, dy) / (c.w / 2), rot = r(-200, 200);
      showAt(c, q, .3); q.style.filter = glow;
      c.anim(q, [{transform: 'none', opacity: 1}, {transform: 'translate(' + (-dx * .06).toFixed(1) + 'px,' + (-dy * .1).toFixed(1) + 'px) rotate(' + (rot * .05).toFixed(0) + 'deg)', opacity: 1, offset: .25},
        {transform: 'translate(' + dx.toFixed(1) + 'px,' + dy.toFixed(1) + 'px) rotate(' + rot.toFixed(0) + 'deg) scale(.05)', opacity: .2}], {delay: .3 + (1 - d) * .1, dur: .8, ease: 'cubic-bezier(.7,0,.95,.55)'});
    });
    for (i = 0; i < 70; i++) (function () {
      var a0 = r(0, Math.PI * 2), R = r(60, Math.min(260, c.w * .45)), spin = r(2, 4) * (Math.random() < .5 ? 1 : -1), dur = r(.6, .95);
      c.add({x: cx + Math.cos(a0) * R, y: cy + Math.sin(a0) * R * .45, s: r(1.4, 2.8), life: dur, wait: r(0, .5), color: pick(['#e6d2ff', '#c58bff', '#ffffff']), glow: true, add: true,
        upd: function (p) { var k = Math.min(1, p.age / dur), rr = R * (1 - ei(k)), a = a0 + spin * k, nx = cx + Math.cos(a) * rr, ny = cy + Math.sin(a) * rr * .45; p.vx = (nx - p.x) * 60; p.vy = (ny - p.y) * 60; p.x = nx; p.y = ny; }});
    })();
    c.later(T, function () {
      c.flash('rgba(230,210,255,.9)', 1, 0, .5, 10);
      c.add({shape: 'flame', x: cx, y: cy, s: c.h * 2.6, life: .55, c0: '#ffffff', color: '#c58bff', add: true, a: 1});
      c.cvRing(cx, cy, 4, c.w * .7, .3, '#e6d2ff', 0, .7, 4);
      c.spray(cx, cy, 30, {color: ['#e6d2ff', '#c58bff', '#ffffff'], size: 3, dist: c.w * .45, dur: 1.2, glow: true});
      c.shakeList(4, .4, 0);
    });
    ladder(c, 'force');
  };
  NOTE.implode = 'гравитационный колодец затягивает осколки и искры по спирали в точку, затем взрыв';

  // тишина: без вспышки и звона — тонкий росчерк поперёк, половины расходятся, сереют и осыпаются тихой пылью
  N.hush = function (c) {
    var base = c.piece(), svg = c.svg(), y = c.h * r(.42, .58), sl = r(-4, 4), T = .55, i, vig = document.createElement('div');
    c.sound('fin-hush');
    vig.className = 'fxf-vig'; vig.style.setProperty('--fx-c', '#8a8a92'); document.body.appendChild(vig); (c.extra = c.extra || []).push(vig);
    c.anim(vig, [{opacity: 0}, {opacity: .8, offset: .25}, {opacity: 0}], {dur: 3.4, ease: 'ease-in-out'});
    c.stroke(svg, 'M-6 ' + (y - sl).toFixed(1) + ' L' + (c.w + 6) + ' ' + (y + sl).toFixed(1), '#e8e8ee', 1, .2, .3, .5);
    hideAt(c, base, T);
    var dd = c.dissolve('#b0b0b8', '#3a3a40');
    c.cut([[[-6, y - sl], [c.w + 6, y + sl]]]).forEach(function (poly) {
      var q = c.piece(poly), up = q._c[1] < y;
      showAt(c, q, T);
      c.anim(q, [{transform: 'none', filter: 'none'}, {transform: 'translate(' + (up ? -8 : 8) + 'px,' + (up ? -2 : 2) + 'px)', filter: 'grayscale(1) brightness(.75)', offset: .3},
        {transform: 'translate(' + (up ? -14 : 14) + 'px,' + (up ? -3 : 5) + 'px)', filter: 'grayscale(1) brightness(.6)'}], {delay: T, dur: 2.6, ease: 'ease-out'});
      if (dd) dd.apply(q.firstChild); else c.anim(q, [{opacity: 1}, {opacity: 0}], {delay: 1.4, dur: 1.8});
    });
    if (dd) dd.run(2, 1.3);
    for (i = 0; i < 40; i++) c.add({shape: 'flake', x: r(.03, .97) * c.w, y: c.h * r(.2, .9), vx: r(-12, 12), vy: r(10, 40), g: 20, wob: 18, s: r(1.2, 2.6), spinV: r(-4, 4), life: r(1.6, 2.6), wait: r(1.3, 3.2), color: pick(['rgba(200,200,206,.8)', 'rgba(140,140,148,.8)'])});
  };
  NOTE.hush = 'без вспышки и звона: тонкий росчерк поперёк, половины сереют и тихо осыпаются пылью';

  // удар кулаком, ногой, щитом: звезда удара и линии во все стороны, строка улетает за край, за ней тянется шлейф двойников
  N.launch = function (c, o) {
    var g = o.dir || (Math.random() < .5 ? 1 : -1), up = o.up, hx = c.w * (g > 0 ? .22 : .78), hy = c.h / 2, D = 1.8, far = o.far || 1.3, i;
    c.sound(o.dir ? 'fin-wave' : 'fin-launch');
    c.paint(function (gg, t) {
      var k = t / .34, s = k < .25 ? eo(k / .25) : 1 - (k - .25) / .75 * .6, a = k < .6 ? 1 : Math.max(0, 1 - (k - .6) / .4), R = c.h * 1.5 * s, j;
      if (a <= 0) return;
      gg.globalAlpha = a; gg.fillStyle = '#fff8dc'; gg.strokeStyle = '#ffcf5a'; gg.lineWidth = 3; gg.shadowColor = '#ffd27a'; gg.shadowBlur = 16;
      gg.beginPath(); for (j = 0; j < 20; j++) { var aa = j / 20 * Math.PI * 2 + .2, rr = j % 2 ? R * .42 : R * (j % 4 ? .82 : 1); gg[j ? 'lineTo' : 'moveTo'](hx + Math.cos(aa) * rr, hy + Math.sin(aa) * rr * .8); }
      gg.closePath(); gg.fill(); gg.stroke();
    }, {life: .36});
    for (i = 0; i < 14; i++) { var a = r(0, Math.PI * 2), v = r(500, 1100); c.add({x: hx, y: hy, vx: Math.cos(a) * v, vy: Math.sin(a) * v * .6, k: 6, life: r(.25, .4), s: r(1.6, 2.6), color: '#ffffff', glow: true, add: true}); }
    var frames = [{transform: 'none', opacity: 1}, {transform: 'translate(' + (-g * 12) + 'px,2px) scale(.95,1.05)', offset: .06, opacity: 1},
      {transform: 'translate(' + (g * c.w * far).toFixed(0) + 'px,' + (up ? -c.h * 5 : -c.h * 1.6).toFixed(0) + 'px) rotate(' + g * 540 + 'deg) scale(.45)', opacity: 0}];
    [.12, .22, .38, 1].forEach(function (op, k) {
      var q = c.piece();
      c.anim(q, frames.map(function (f) { var ff = {}; for (var key in f) ff[key] = f[key]; ff.opacity = f.opacity * op; return ff; }), {delay: .1 + (3 - k) * .035, dur: D, ease: 'cubic-bezier(.25,0,.6,1)'});
    });
    c.later(.14, function () { for (var j = 0; j < 8; j++) { var yy = c.h * r(.1, .9); c.swipe(hx - g * c.w * r(.1, .3), yy, hx + g * c.w * r(.3, .65), yy, '#ffffff', 1.4, r(0, .14), .16); } });      // линии — туда же, куда летит строка
    puffs(c, hx, c.h, 8, {v0: 80, v1: 220, size: .8});
    ladder(c, 'dust');
  };
  NOTE.launch = 'звезда удара и линии, строка улетает за край экрана со шлейфом двойников';

  // укус: верхняя и нижняя челюсти смыкаются на строке, остаются следы зубов и кровь, после третьего укуса остаток падает
  function jaws(c, x, y, R, wait) {
    c.paint(function (g, t) {
      var close = t < .16 ? ei(t / .16) : t < .28 ? 1 : 1 - eo((t - .28) / .22), a = t < .32 ? 1 : Math.max(0, 1 - (t - .32) / .2), gap = R * 1.7 * (1 - close) + R * .12;
      if (a <= 0) return;
      g.globalAlpha = a;
      [-1, 1].forEach(function (dir) {                  // -1 — верхняя челюсть, 1 — нижняя
        var jy = y + dir * gap, i, n = 8;
        g.fillStyle = '#5a1418'; g.beginPath(); g.ellipse(x, jy + dir * R * .2, R * 1.05, R * .3, 0, dir < 0 ? Math.PI : 0, dir < 0 ? Math.PI * 2 : Math.PI); g.fill();
        g.fillStyle = '#f2ead6'; g.strokeStyle = '#8a7a60'; g.lineWidth = 1;
        for (i = 0; i < n; i++) {
          var tx = x - R + 2 * R * (i + .5) / n, hw = R / n * .85, th = R * .55 * (i === 1 || i === n - 2 ? 1.35 : 1) * (1 - Math.abs(tx - x) / R * .4);
          g.beginPath(); g.moveTo(tx - hw, jy); g.lineTo(tx, jy - dir * th); g.lineTo(tx + hw, jy); g.closePath(); g.fill(); g.stroke();
        }
      });
    }, {wait: wait, life: .55});
  }
  N.bite = function (c) {
    var base = c.piece(), holes = [], spots = [[c.w * .3, c.h * .45], [c.w * .62, c.h * .55], [c.w * .46, c.h * .4]], R = c.h * .95, T = .1 + 2 * .42 + .6;
    c.sound('fin-bite');
    spots.forEach(function (s, i) {
      var t = .1 + i * .42, hit = t + .16;
      jaws(c, s[0], s[1], R, t);
      c.later(hit, function () {
        c.spray(s[0], s[1], 10, {color: BLOOD, size: 4, dist: 40, gravity: 90, dur: 1});
        c.spray(s[0], s[1] + R * .3, 6, {color: BLOOD, size: 4, dist: 14, gravity: c.h * 1.4, dur: 1.3});
        c.cvRing(s[0], s[1], 4, R * 1.4, .5, '#ff8a7a', 0, .35, 2);
      });
      c.anim(base, [{translate: '0 0'}, {translate: '0 3px', offset: .3}, {translate: '0 0'}], {delay: hit, dur: .2});
      tween(c, .1, hit, function (k) {
        var hr = R * .78 * k, list = [[s[0], s[1], hr]], q;
        for (q = 0; q < 7; q++) { var aa = q / 7 * Math.PI * 2; list.push([s[0] + Math.cos(aa) * hr, s[1] + Math.sin(aa) * hr * .9, hr * .2]); }
        holes[i] = list; maskHoles(base, [].concat.apply([], holes.filter(Boolean)));
      });
    });
    c.anim(base, [{transform: 'none', opacity: 1}, {transform: 'translate(0px,' + (c.h * 1.2).toFixed(0) + 'px) rotate(5deg)', opacity: 0}], {delay: T, dur: 1.4, ease: 'ease-in'});
    ladder(c, 'blood');
  };
  NOTE.bite = 'смыкаются челюсти, на строке следы зубов и кровь, после третьего укуса остаток падает';

  /* ---------- звук: удар (существующие звуки урона) + хвост по виду разрушения ---------- */
  function L(t) { return t === 'light' ? 3 : t === 'normal' ? 7 : 11; }
  function v(t) { return t === 'light' ? .8 : t === 'normal' ? 1 : 1.25; }
  var TAIL = {
    dust: function (a, t, k) { var i; for (i = 0; i < (t === 'light' ? 6 : t === 'normal' ? 12 : 20); i++) FX.noise(a, .5 + Math.random() * L(t) * .6, .03, .07 * k, 1500 + Math.random() * 1500); },
    ash: function (a, t, k) { FX.nz(a, .6, L(t) * .6, .05 * k, 6000, 4000, 'highpass'); TAIL.dust(a, t, k); },
    glass: function (a, t, k) { var i; for (i = 0; i < (t === 'light' ? 8 : t === 'normal' ? 14 : 22); i++) FX.tone(a, 2200 + Math.random() * 3500, .2 + Math.random() * L(t) * .45, .1, 'sine', .035 * k); },
    drip: function (a, t, k) { var i; for (i = 0; i < (t === 'light' ? 4 : t === 'normal' ? 8 : 14); i++) FX.tone(a, 150, .3 + Math.random() * L(t) * .55, .12, 'sine', .08 * k, 340); FX.nz(a, 0, L(t) * .4, .05 * k, 4500, 6000, 'highpass'); },
    hum: function (a, t, k) { var d = L(t) * .6; FX.tone(a, 82, .1, d, 'sawtooth', .03 * k, 78); FX.tone(a, 87, .1, d, 'sawtooth', .025 * k, 83); FX.nz(a, .2, d, .04 * k, 2500, 2000); },
    bell: function (a, t, k) { FX.tone(a, 1046, .3, L(t) * .35, 'sine', .05 * k); FX.tone(a, 2886, .3, L(t) * .25, 'sine', .02 * k); if (t === 'heavy') FX.tone(a, 523, .3, 3, 'sine', .04); },
    zap: function (a, t, k) { var i; for (i = 0; i < (t === 'light' ? 4 : t === 'normal' ? 9 : 16); i++) FX.noise(a, .3 + Math.random() * L(t) * .5, .02, .1 * k, 4000 + Math.random() * 2000); },
    wind: function (a, t, k) { FX.nz(a, .2, L(t) * .35, .07 * k, 500, 900); },
    boom: function (a, t, k) { FX.tone(a, 60, .1, .7, 'sine', .4 * k, 35); if (t === 'heavy') FX.nz(a, .2, 2.5, .2, 300, 90, 'lowpass'); TAIL.dust(a, t, k); }
  };
  function snd(name, hit, tail) {
    T['fin-' + name] = function (a, t) { var k = v(t); if (T[hit]) T[hit](a, t); (TAIL[tail] || TAIL.dust)(a, t, k); };
  }
  [['chop', 'dmg-chop', 'dust'], ['whip', 'dmg-whip', 'dust'], ['pierce', 'dmg-stab', 'dust'], ['impale', 'dmg-lance', 'dust'], ['pinned', 'dmg-arrow', 'dust'], ['bolt', 'dmg-bolt', 'dust'],
   ['rubble', 'dmg-pick', 'dust'], ['squash', 'dmg-bash', 'dust'], ['smash', 'dmg-maul', 'boom'], ['launch', 'dmg-punch', 'wind'], ['pixels', 'dmg-flurry', 'zap'], ['glass', 'dmg-improvised', 'glass'],
   ['bite', 'dmg-bite', 'drip'], ['squeeze', 'dmg-squeeze', 'drip'], ['drag', 'dmg-tentacle', 'wind'], ['sleep', 'dmg-needle', 'wind'], ['charred', 'dmg-lightning', 'zap'], ['blast', 'dmg-thunder', 'boom'],
   ['melt', 'dmg-acid', 'drip'], ['wilt', 'dmg-poison', 'drip'], ['wither', 'dmg-necrotic', 'hum'], ['radiate', 'dmg-radiant', 'bell'], ['implode', 'dmg-force', 'wind'], ['crt', 'dmg-psychic', 'zap'],
   ['hush', null, 'wind'], ['bleed', 'dmg-env-bleed', 'drip'], ['sink', 'dmg-fall', 'drip'], ['explode', 'dmg-sp-fireball', 'ash'], ['holes', 'dmg-fire', 'ash'], ['rainbow', 'dmg-sp-prismatic-spray', 'bell'], ['disintegrate', 'dmg-force', 'ash']
  ].forEach(function (x) { snd(x[0], x[1], x[2]); });
  // метеориты: свист и удар — в миг падения каждого (fx-finales-2.js, crater: 3–5 штук через 0,3 с), затем строка обваливается
  T['fin-crater'] = function (a, t) {
    var k = v(t), n = t === 'light' ? 3 : t === 'normal' ? 4 : 5, end = .54 + n * .3, i, at;
    for (i = 0; i < n; i++) {
      at = .46 + i * .3;
      FX.nz(a, at - .34, .34, .1 * k, 400, 1800); FX.tone(a, 60, at, .45, 'sine', .42 * k, 30); FX.noise(a, at, .07, .2 * k, 700); FX.noise(a, at + .05, .04, .1 * k, 2600);
    }
    FX.tone(a, 46, end, .9, 'sine', .42 * k, 28); FX.nz(a, end, .9, .22 * k, 320, 90, 'lowpass');
    for (i = 0; i < 10 * n; i++) FX.noise(a, end + Math.random() * L(t) * .35, .03, .06 * k, 1500 + Math.random() * 2500);
  };
  // у этих ударов свои мгновения, поэтому и звук свой (файлы — static/fx-picks.js); без файла звучит синтез похожего финала
  [['rapier', 'pierce'], ['spikes', 'pierce'], ['sting', 'pierce'], ['trident', 'impale'], ['flail', 'rubble'], ['sling', 'rubble'], ['quake', 'smash'], ['wave', 'blast'], ['drown', 'melt'], ['breath', 'launch'], ['storm', 'charred']].forEach(function (x) {
    T['fin-' + x[0]] = function (a, t) { T['fin-' + x[1]](a, t); };
  });
  snd('stool', 'dmg-bash', 'dust');
  T['fin-hush'] = function (a, t) { FX.tone(a, 110, 0, .35, 'sine', .25); };       // звук обрывается и наступает тишина
})();
