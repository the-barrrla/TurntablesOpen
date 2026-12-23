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
      c.sound(o.snd ? 'fin-' + o.snd : 'fin-pierce');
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
      c.sound(o.snd ? 'fin-' + o.snd : 'fin-ash');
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
  function hush(o) {                                   // тишина: звук обрывается, строка серая и тихо тает в линию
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

  // своих прежних сценариев у них не было: новые рисует fx-finales-3.js, «Прежняя» в лаборатории показывает то, что играло раньше
  var flense = fam('flense', strips), twin = fam('twin', cutP), buckshot = fam('buckshot', pierce);

  /* ---------- привязка к оружию, снарядам, типам, заклинаниям ---------- */
  var cutBlade = cutP({}), cutBig = cutP({extra: 1});
  var A = {
    // огнестрел: сквозные отверстия; лазер испепеляет, антиматерия стирает
    'w:pistol': pierce({snd: 'gun', acc: ['#ffb45a', '#fff0d0']}), 'w:revolver': pierce({snd: 'gun', acc: ['#ffb45a', '#fff0d0']}), 'w:musket': pierce({snd: 'gun-big', acc: ['#ffb45a', '#fff0d0']}), 'w:rifle-hunting': pierce({snd: 'gun-big', acc: ['#ffb45a', '#fff0d0']}),
    'w:pistol-automatic': pierce({n: 6, gap: .1, snd: 'gun-burst', acc: ['#ffb45a', '#fff0d0']}), 'w:rifle-automatic': pierce({n: 6, gap: .1, snd: 'gun-burst', acc: ['#ffb45a', '#fff0d0']}), 'w:shotgun': buckshot({n: 7, gap: .02, snd: 'gun-shot'}),
    'w:laser-pistol': ashP({fire: '#ff5a4a', char: '#2a0c0a', snd: 'laser', acc: ['#ff4a3a', '#ffe0d8']}), 'w:laser-rifle': ashP({fire: '#ff5a4a', char: '#2a0c0a', snd: 'laser', acc: ['#ff4a3a', '#ffe0d8']}),
    'w:antimatter-rifle': pixels({color: '#8f6bff', acc: ['#a58aff', '#f0e8ff'], flash: 'rgba(143,107,255,.5)', sweep: 1, wind: 1, snd: 'disintegrate', ladder: 'force'}),
    'w:double-bladed-scimitar': twin({extra: 1}), 'w:flensing-claws': flense(),
    // рубящее и колющее
    'w:longsword': cutBlade, 'w:scimitar': cutBlade, 'w:glaive': cutBlade, 'w:sickle': cutBlade, 'w:greatsword': cutBig, 'w:slash': cutBlade, 'type:slash': cutBlade,
    'w:handaxe': chop({}), 'w:battleaxe': chop({}), 'w:greataxe': chop({}), 'w:halberd': chop({diag: 1}), 'w:handaxe-thrown': chop({}), 'w:whip': strips(),
    'w:dagger': pierce({}), 'w:shortsword': pierce({}), 'w:rapier': pierce({n: 3}), 'w:pierce': pierce({}), 'type:pierce': pierce({}), 'n:sting': pierce({venom: 1, acc: ['#8ae05a', '#eaffd0']}),
    'w:spear': impale({}), 'w:pike': impale({}), 'w:lance': impale({far: .9, snd: 'impale'}), 'w:trident': impale({prongs: 1}), 'w:javelin': impale({}), 'w:spear-thrown': impale({}), 'w:trident-thrown': impale({prongs: 1}),
    'w:war-pick': rubble({snd: 'rubble'}), 'w:morningstar': rubble({more: 1}), 'w:flail': rubble({more: 1}), 'w:sling': starCrack(),
    'w:dagger-thrown': cutP({fold: 1, snd: 'cut'}),
    // дробящее и рукопашное
    'w:club': squash({}), 'w:greatclub': squash({}), 'w:mace': squash({}), 'w:quarterstaff': squash({}), 'w:light-hammer': squash({}), 'w:light-hammer-thrown': squash({}), 'w:bludg': squash({}), 'type:bludg': squash({}),
    'w:maul': squash({big: 1}), 'w:warhammer': squash({big: 1}), 'n:slam': squash({big: 1}),
    'w:punch': launch({}), 'w:unarmed': launch({}), 'w:headbutt': launch({far: 1}), 'w:kick': launch({up: 1}), 'w:shield': launch({far: 1.1}), 'w:flurry': pixels({}), 'w:improvised': glassBreak({ladder: 'dust', ring: '#a89070', tint: '#c9a66b'}),
    'w:grapple': squeeze({hands: 1}), 'n:squeeze': squeeze(), 'w:slamground': squash({big: 1}), 'n:punch': launch({}), 'n:kick': launch({up: 1}),
    // снаряды
    'w:shortbow': impale({sag: 1, snd: 'pinned', color: '#c9a66b'}), 'w:longbow': impale({far: .6, snd: 'pinned', color: '#8a6a3d', w: 4}),
    'w:crossbow-light': impale({far: .55, snd: 'bolt', color: '#cfd6df'}), 'w:crossbow-hand': pierce({shot: 1, snd: 'dart'}), 'w:crossbow-heavy': impale({burst: 1, snd: 'bolt', w: 6, color: '#e0e6ee'}),
    'w:dart': pierce({shot: 1, snd: 'dart'}), 'w:blowgun': pierce({venom: 1, acc: ['#8ae05a', '#eaffd0']}),
    'w:alchemists-fire': ashP({fire: '#ff7a1a', char: '#1a1008'}), 'i:alchemists-fire': ashP({fire: '#ff7a1a', char: '#1a1008'}), 'i:oil': ashP({fire: '#d9a43a', char: '#2a1a08'}), 'i:holy-water': radiate({}), 'w:holy-water': radiate({}), 'i:torch': ashP({}), 'w:torch': ashP({}),
    // природное оружие
    'n:bite': bite(), 'n:tentacle': dragOff(),
    // типы урона
    'type:fire': ashP({}), 'type:cold': F.shatter, 'type:lightning': charred(), 'type:thunder': blast(), 'type:acid': melt({}), 'type:poison': wilt({}), 'type:necrotic': wither({}),
    'type:radiant': radiate({rays: 1}), 'type:force': implode(), 'type:psychic': crt(),
    // заклинания
    's:fireball': explode(), 's:meteor-swarm': crater(), 's:burning-hands': ashP({diag: 1}), 's:fire-bolt': ashP({}), 's:produce-flame': ashP({}), 's:scorching-ray': ashP({}),
    's:flame-strike': ashP({fire: '#ffe48a', char: '#3a2a10', glow: 'rgba(255,230,150,.55)'}), 's:fire-storm': ashP({}), 's:wall-of-fire': ashP({}), 's:heat-metal': ashP({fire: '#ff4a1a', char: '#3a1a10'}), 's:flame-blade': cutP({color: '#ff9a2a', snd: 'cut', acc: ['#ff8a2a', '#fff0c0']}),
    's:hellish-rebuke': ashP({fire: '#ff3a2a', char: '#2a0808', glow: 'rgba(255,50,30,.5)'}), 's:magic-missile': holes({color: '#c58bff', glow: 'rgba(190,140,255,.4)', n: function (c) { return c.by(3, 5, 7); }, ladder: 'force', dust: ['#e6d2ff', '#c58bff']}),
    's:eldritch-blast': holes({color: '#a35cff', glow: 'rgba(160,90,255,.4)', threads: 1, ladder: 'force', dust: ['#a35cff', '#2a0f3a']}),
    's:acid-splash': melt({}), 's:acid-arrow': melt({}), 's:lightning-bolt': charred(), 's:call-lightning': charred(), 's:chain-lightning': charred(), 's:shocking-grasp': charred(), 's:storm-of-vengeance': storm(),
    's:thunderwave': launch({far: 1.6, dir: 1}), 's:shatter': glassBreak({snd: 'glass', ring: '#b9c4d8', ladder: 'dust'}),
    's:ray-of-frost': F.shatter, 's:cone-of-cold': F.shatter, 's:ice-storm': F.shatter,
    's:sacred-flame': radiate({rays: 1}), 's:sunbeam': radiate({rays: 1, color: '#fff3b0'}), 's:guiding-bolt': radiate({}), 's:moonbeam': radiate({rays: 1, color: '#cfe4ff', acc: ['#b8d4ff', '#ffffff']}), 's:spirit-guardians': radiate({orbit: 1}),
    's:spiritual-weapon': squash({big: 1, hue: ['#b89aff', '#fff4d0'], acc: ['#b89aff', '#fff4d0']}), 's:inflict-wounds': wither({}), 's:chill-touch': wither({}), 's:harm': wither({}), 's:circle-of-death': wither({}), 's:blight': wither({}), 's:vampiric-touch': wither({}), 's:finger-of-death': wither({skull: 1}),
    's:disintegrate': pixels({color: '#7dff9a', flash: 'rgba(125,255,154,.5)', sweep: 1, wind: 1, snd: 'disintegrate', ladder: 'acid'}), 's:power-word-kill': hush(),
    's:cloudkill': wilt({cloud: 1}), 's:stinking-cloud': wilt({cloud: 1, cloudColor: '#c8d84a'}), 's:poison-spray': wilt({}), 's:prismatic-spray': rainbow(),
    's:vicious-mockery': crt(), 's:phantasmal-killer': crt(), 's:weird': crt(), 's:earthquake': rubble({more: 2, snd: 'rubble'}), 's:branding-smite': radiate({cracks: 1, rays: 1}),
    // умения и окружение
    'f:divine-smite': radiate({cracks: 1, rays: 1}), 'f:sneak-attack': hush({sneak: 1}),
    'e:fall': sink({color: '#a89070', ladder: 'dust'}), 'e:drowning': sink({color: '#58a6ff', ladder: 'ice'}), 'e:trap-spikes': pierce({n: 4}), 'e:trap-dart': pierce({venom: 1, acc: ['#8ae05a', '#eaffd0']}), 'e:trap-boulder': squash({big: 1, rock: 1}),
    'e:trap-fire': ashP({}), 'e:lava': ashP({fire: '#ff4a1a', char: '#1a0a06', lava: 1}), 'e:cold-exposure': F.shatter, 'e:heat-exposure': ashP({}), 'e:acid-bath': melt({}), 'e:poison-potion': wilt({}), 'e:bleed': bleed()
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
   ['bite', 'dmg-bite', 'drip'], ['squeeze', 'dmg-squeeze', 'drip'], ['grapple', 'dmg-squeeze', 'drip'], ['dart', 'dmg-dart', 'dust'], ['drag', 'dmg-tentacle', 'wind'], ['sleep', 'dmg-needle', 'wind'], ['charred', 'dmg-lightning', 'zap'], ['blast', 'dmg-thunder', 'boom'],
   ['melt', 'dmg-acid', 'drip'], ['wilt', 'dmg-poison', 'drip'], ['wither', 'dmg-necrotic', 'hum'], ['radiate', 'dmg-radiant', 'bell'], ['implode', 'dmg-force', 'wind'], ['crt', 'dmg-psychic', 'zap'],
   ['hush', null, 'wind'], ['bleed', 'dmg-env-bleed', 'drip'], ['sink', 'dmg-fall', 'drip'], ['explode', 'dmg-sp-fireball', 'ash'], ['holes', 'dmg-fire', 'ash'], ['rainbow', 'dmg-sp-prismatic-spray', 'bell'], ['disintegrate', 'dmg-force', 'ash']
  ].forEach(function (x) { snd(x[0], x[1], x[2]); });
  // метеориты: свист и удар — в миг падения каждого (fx-finales-6.js, crater: 3–5 штук через 0,3 с), затем строка обваливается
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
  [['gun', 'dmg-gun', 'dust'], ['gun-big', 'dmg-gun-big', 'dust'], ['gun-burst', 'dmg-gun-burst', 'dust'], ['gun-shot', 'dmg-gun-shot', 'dust'], ['laser', 'dmg-gun-laser', 'ash']].forEach(function (x) { snd(x[0], x[1], x[2]); });
  T['fin-hush'] = function (a, t) { FX.tone(a, 110, 0, .35, 'sine', .25); };       // звук обрывается и наступает тишина
})();
