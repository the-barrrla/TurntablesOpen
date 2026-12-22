/* Перерисованные финалы добивания, вторая десятка семейств (первая — в static/fx-finales.js). Подключается сразу после него.
   Каждый сценарий — FX.FINALS_NEXT[семейство](c, параметры); прежние остаются в fx-finales.js для переключателя «Прежняя» в лаборатории.
     holes   — волшебная стрела, мистический заряд: три заряда по дуге, сквозные дыры с горящим краем, строка ломается по трещинам между ними
     explode — огненный шар: бусина огня влетает, вспыхивает клубящийся огненный шар, куски строки разлетаются и чернеют, остаётся копоть
     blast   — гром: по строке идёт волна, как по натянутой коже, второй раскат рвёт её на полосы и разбрасывает
     crater  — метеориты: падают один за другим с огненными хвостами, пробивают раскалённые воронки, строка проседает и обваливается
     cut     — рубящий: светлый полумесяц клинка вдоль всей строки, миг тлеет шов, верхняя половина съезжает по разрезу и опрокидывается
     ash     — огонь: язык пламени поджигает строку, кромка горения бежит в обе стороны, пепел летит вверх, на полу тлеют угли
     shatter — холод: иней ветвится от точки удара, строка бледнеет и синеет, трескается и разлетается льдом, у пола стелется холодный пар
     radiate — излучение: столп света опускается на строку, свет сочится сквозь трещины, и она светлыми осколками возносится
     wither  — некротика: чёрные жилы, строка сереет, трескается от сухости и осыпается прахом, бледная душа уходит вверх
     melt    — кислота: брызги, строка шипит и прожигается дырами, потом стекает вниз полосами, внизу пузырится лужа
     На светлой теме белое не видно, поэтому там клинок стальной, иней синий, столп света золотой (pale).
   impactAt — когда снаряд долетает: общая вспышка удара движка играет в этот миг, а не в начале. */
(function () {
  'use strict';
  var FX = window.FX;
  if (!FX || !FX.finish || !FX.h || !FX.FINALS_NEXT) return;
  var H = FX.h, N = FX.FINALS_NEXT, NOTE = FX.FINAL_NOTES_NEXT = FX.FINAL_NOTES_NEXT || {};
  var DUST = ['rgba(210,205,195,.8)', 'rgba(170,165,155,.8)'], FIRE = ['#ffd27a', '#ff8a2a', '#ff5a1a'];
  function r(a, b) { return a + Math.random() * (b - a); }
  function S(s) { return H.ms(s * 1000); }
  function cl(t) { return Math.max(0, Math.min(1, t)); }
  function eo(t) { t = cl(t); return 1 - Math.pow(1 - t, 3); }
  function ei(t) { t = cl(t); return t * t * t; }
  function tween(c, sec, delay, fn) {                    // покадрово 0..1 с учётом скорости лаборатории (как в fx-finales.js)
    var t0 = null, total = S(sec), wait = S(delay);
    function frame(now) {
      if (t0 === null) t0 = now + wait;
      var p = Math.max(0, Math.min(1, (now - t0) / total));
      fn(p);
      if (p < 1) c.raf.push(requestAnimationFrame(frame));
    }
    c.raf.push(requestAnimationFrame(frame));
  }
  function maskHoles(node, holes) {                      // сквозные дыры в куске строки
    var m = holes.filter(function (h) { return h[2] > .5; }).map(function (h) { return 'radial-gradient(circle at ' + h[0].toFixed(1) + 'px ' + h[1].toFixed(1) + 'px, transparent ' + h[2].toFixed(1) + 'px, #000 ' + (h[2] + 1).toFixed(1) + 'px)'; }).join(',');
    node.style.webkitMaskImage = node.style.maskImage = m || 'none';
    node.style.webkitMaskComposite = 'source-in'; node.style.maskComposite = 'intersect';
  }
  function showAt(c, node, t) { node.style.visibility = 'hidden'; c.later(t, function () { node.style.visibility = 'visible'; }); }
  function hideAt(c, node, t) { c.later(t, function () { node.style.visibility = 'hidden'; }); }
  function zig(x0, y0, x1, y1, n, amp) {
    var d = 'M' + x0.toFixed(1) + ' ' + y0.toFixed(1), i;
    for (i = 1; i <= n; i++) { var k = i / n; d += ' L' + (x0 + (x1 - x0) * k + (i < n ? r(-amp, amp) : 0)).toFixed(1) + ' ' + (y0 + (y1 - y0) * k + (i < n ? r(-amp, amp) : 0)).toFixed(1); }
    return d;
  }
  function qb(a, b, c2, u) { var v = 1 - u; return [v * v * a[0] + 2 * v * u * b[0] + u * u * c2[0], v * v * a[1] + 2 * v * u * b[1] + u * u * c2[1]]; }
  // светящийся край дыры: вспыхивает при попадании и гаснет к моменту, когда строка ломается
  function rim(c, h, col, hit, until, hot) {
    c.paint(function (g, t) {
      var life = Math.max(.25, until - hit), a = t < .08 ? t / .08 : Math.max(0, 1 - (t - .08) / (life - .08));
      if (a <= 0 || h[2] < 1) return;
      var gr = g.createRadialGradient(h[0], h[1], h[2] * .2, h[0], h[1], h[2] + 2);
      gr.addColorStop(0, 'rgba(0,0,0,0)'); gr.addColorStop(.75, hot ? 'rgba(255,90,20,' + (.35 * a).toFixed(3) + ')' : 'rgba(0,0,0,0)'); gr.addColorStop(1, 'rgba(0,0,0,0)');
      g.fillStyle = gr; g.beginPath(); g.arc(h[0], h[1], h[2] + 2, 0, 7); g.fill();
      g.globalAlpha = a; g.strokeStyle = col; g.shadowColor = col; g.shadowBlur = 10; g.lineWidth = 2.2;
      g.beginPath(); g.arc(h[0], h[1], h[2] + .8, 0, 7); g.stroke();
    }, {wait: hit, life: Math.max(.25, until - hit), add: true});
  }
  // вспышка в точке удара: светится место попадания, а не вся строка (заливка всей строки читается как плашка)
  function bloom(c, x, y, rad, rgb, wait, life) {
    c.paint(function (g, t) {
      var k = t / life, a = k < .15 ? k / .15 : Math.max(0, 1 - (k - .15) / .85), rr = rad * (.6 + .4 * k), gr = g.createRadialGradient(x, y, 0, x, y, rr);
      gr.addColorStop(0, 'rgba(' + rgb + ',' + (.95 * a).toFixed(3) + ')'); gr.addColorStop(.4, 'rgba(' + rgb + ',' + (.45 * a).toFixed(3) + ')'); gr.addColorStop(1, 'rgba(' + rgb + ',0)');
      g.fillStyle = gr; g.beginPath(); g.arc(x, y, rr, 0, 7); g.fill();
    }, {wait: wait, life: life, add: true});
  }
  // кусок между дырами: чуть проседает, затем падает с поворотом
  function drop(c, q, T, j, o) {
    o = o || {};
    var rot = (q._c[0] < c.w / 2 ? -1 : 1) * r(14, 40), f0 = o.char ? 'brightness(.7) sepia(.5)' : 'none', f1 = o.char ? 'brightness(.3) sepia(1)' : 'none';
    c.anim(q, [{transform: 'none', filter: 'none', opacity: 1, easing: 'cubic-bezier(.3,0,.6,1)'},
      {transform: 'translate(0px,' + (o.sag || 5) + 'px) rotate(' + (rot * .12).toFixed(1) + 'deg)', filter: f0, opacity: 1, offset: .22, easing: 'cubic-bezier(.45,0,.9,.6)'},
      {transform: 'translate(' + r(-26, 26).toFixed(0) + 'px,' + r(110, 160).toFixed(0) + 'px) rotate(' + rot.toFixed(1) + 'deg)', filter: f1, opacity: 0}],
      {delay: T + j * .07, dur: o.dur || 1.8, ease: 'linear'});
  }

  /* ---------- волшебная стрела, мистический заряд ---------- */
  N.holes = function (c, o) {
    var col = o.color || '#c58bff', hot = '#f4ecff', n = 3, base = c.piece(), svg = c.svg(), hs = [], i, R = Math.max(5, Math.min(c.h * .34, 12)), fly = .3, gap = .14;
    var T = (n - 1) * gap + fly + .5;
    c.sound('fin-' + (o.snd || 'holes'));
    for (i = 0; i < n; i++) hs.push([c.w * (.25 + .25 * i) + r(-c.w * .05, c.w * .05), c.h * r(.38, .62), 0]);
    hs.forEach(function (h, k) {
      var t0 = k * gap, hit = t0 + fly, s0 = [-30 - r(0, 40), c.h * .5 + (k - 1) * r(60, 110)], e = [h[0], h[1]], m = [(s0[0] + e[0]) * .5, (k % 2 ? 1 : -1) * r(50, 110) + c.h * .5];
      c.paint(function (g, t) {                          // заряд: светящаяся голова и тающий след по дуге
        if (t > fly) return;
        var u = 1 - Math.pow(1 - t / fly, 1.3), j, a, b, hd;
        g.lineCap = 'round';
        for (j = 0; j < 12; j++) {
          a = qb(s0, m, e, Math.max(0, u - .32 * (1 - j / 12))); b = qb(s0, m, e, Math.max(0, u - .32 * (1 - (j + 1) / 12)));
          g.strokeStyle = col; g.globalAlpha = .08 + .07 * j; g.lineWidth = 1 + j * .45;
          g.beginPath(); g.moveTo(a[0], a[1]); g.lineTo(b[0], b[1]); g.stroke();
        }
        hd = qb(s0, m, e, u);
        var gr = g.createRadialGradient(hd[0], hd[1], 0, hd[0], hd[1], 9); gr.addColorStop(0, '#fff'); gr.addColorStop(.35, hot); gr.addColorStop(1, 'rgba(197,139,255,0)');
        g.globalAlpha = 1; g.fillStyle = gr; g.beginPath(); g.arc(hd[0], hd[1], 9, 0, 7); g.fill();
      }, {wait: t0, life: fly + .02, add: true});
      for (i = 1; i < 6; i++) { var pt = qb(s0, m, e, i / 6 * .9); c.add({x: pt[0], y: pt[1], vx: r(-18, 18), vy: r(-18, 18), k: 2, s: r(1.4, 2.6), life: r(.35, .7), wait: t0 + fly * Math.pow(i / 6 * .9, 1 / 1.3) * .9, color: col, glow: true, add: true}); }
      c.later(hit, function () {
        c.cvRing(h[0], h[1], 2, 30, .85, col, 0, .4, 2);
        c.spray(h[0], h[1], 7, {color: [hot, col], size: 2.4, dist: 42, dur: .5, glow: true});
        if (k === n - 1) c.shakeList(3, .3, 0);
      });
      tween(c, .16, hit, function (kk) { h[2] = R * eo(kk); maskHoles(base, hs); });
      rim(c, h, col, hit, T + .05);
    });
    // между дырами бегут трещины, строка ломается по ним
    var xs = [0].concat(hs.map(function (h) { return h[0]; })).concat([c.w]);
    for (i = 0; i < xs.length - 1; i++) {
      var a0 = i === 0 ? [0, c.h * r(.3, .7)] : hs[i - 1], a1 = i === hs.length ? [c.w, c.h * r(.3, .7)] : hs[i];
      c.stroke(svg, zig(a0[0] + (i ? R : 0), a0[1], a1[0] - (i < hs.length ? R : 0), a1[1], 5, c.h * .14), col, 1.3, T - .32 + i * .05, .2, T + .05 - (T - .32 + i * .05) - .2);
    }
    hideAt(c, base, T);
    c.cut(hs.map(function (h) { return [[h[0] + r(-4, 4), -4], [h[0] + r(-4, 4), c.h + 4]]; })).forEach(function (poly, j) {
      var q = c.piece(poly); showAt(c, q, T); maskHoles(q, hs.map(function (h) { return [h[0], h[1], R]; })); drop(c, q, T, j);
    });
    hs.forEach(function (h) {                            // из пустых дыр ещё поднимаются искорки силы
      for (i = 0; i < 4; i++) c.add({x: h[0] + r(-4, 4), y: h[1], vx: r(-14, 14), vy: -r(20, 50), wob: 10, s: r(1.6, 2.8), life: r(1, 1.7), wait: T + r(0, 1.2), color: col, glow: true, add: true, a: .85});
    });
  };
  N.holes.impactAt = .3;

  /* ---------- огненный шар ---------- */
  N.explode = function (c) {
    var x = c.w * r(.42, .58), y = c.h * .5, base = c.piece(), fly = .34, T = fly + .1, R = Math.max(c.h * 2.4, Math.min(c.w * .22, 130)), i;
    var s0 = [x - Math.min(240, c.w * .45), -Math.min(150, c.h * 5)];
    c.sound('fin-explode');
    c.paint(function (g, t) {                            // бусина огня с хвостом
      if (t > fly) return;
      var u = .25 * (t / fly) + .75 * ei(t / fly), hx = s0[0] + (x - s0[0]) * u, hy = s0[1] + (y - s0[1]) * u, j, k1, k2;
      g.lineCap = 'round';
      for (j = 0; j < 10; j++) {
        k1 = Math.max(0, u - .2 * (1 - j / 10)); k2 = Math.max(0, u - .2 * (1 - (j + 1) / 10));
        g.strokeStyle = 'rgba(255,' + (110 + j * 12) + ',40,' + (.06 + j * .07).toFixed(2) + ')'; g.lineWidth = 1.5 + j * .55;
        g.beginPath(); g.moveTo(s0[0] + (x - s0[0]) * k1, s0[1] + (y - s0[1]) * k1); g.lineTo(s0[0] + (x - s0[0]) * k2, s0[1] + (y - s0[1]) * k2); g.stroke();
      }
      var gr = g.createRadialGradient(hx, hy, 0, hx, hy, 10); gr.addColorStop(0, '#fff'); gr.addColorStop(.35, '#ffd27a'); gr.addColorStop(1, 'rgba(255,120,30,0)');
      g.fillStyle = gr; g.beginPath(); g.arc(hx, hy, 10, 0, 7); g.fill();
    }, {life: fly + .02, add: true});
    c.paint(function (g, t) {                            // миг перед взрывом: точка раскаляется
      var k = t / .1, rr = 4 + 10 * k, gr = g.createRadialGradient(x, y, 0, x, y, rr);
      gr.addColorStop(0, '#fff'); gr.addColorStop(.5, 'rgba(255,210,122,.9)'); gr.addColorStop(1, 'rgba(255,120,30,0)');
      g.fillStyle = gr; g.beginPath(); g.arc(x, y, rr, 0, 7); g.fill();
    }, {wait: fly, life: .1, add: true});
    // взрыв: клубы пламени разлетаются и вязнут в воздухе — получается огненный шар, потом он темнеет в дым
    for (i = 0; i < 40; i++) {
      var a = r(0, Math.PI * 2), v = Math.pow(Math.random(), .6) * R * 4.4;
      c.add({shape: 'flame', x: x + r(-4, 4), y: y + r(-3, 3), vx: Math.cos(a) * v, vy: Math.sin(a) * v * .62 - r(0, 60), k: 5.2, wob: 18, s: r(.22, .38) * R, grow: R * .35,
        life: r(.6, 1.05), wait: T + r(0, .06), c0: i % 3 ? '#fff1c0' : '#ffffff', color: i % 4 ? '#ff7a1a' : '#ff4a12', add: true, a: .7});
    }
    c.add({shape: 'flame', x: x, y: y, vy: -20, s: R * .7, grow: R * .4, life: .55, wait: T, c0: '#ffffff', color: '#ffb347', add: true, a: .9});     // раскалённое ядро
    for (i = 0; i < 16; i++) {
      var a2 = r(0, Math.PI * 2), v2 = r(.4, 1) * R * 2.2;
      c.add({shape: 'smoke', x: x + Math.cos(a2) * R * .3, y: y + Math.sin(a2) * R * .2, vx: Math.cos(a2) * v2 * .4, vy: -r(30, 80), k: 1.6, wob: 12, s: r(.25, .45) * R, grow: R * .5,
        life: r(1.6, 2.6), wait: T + .35 + r(0, .3), rgb: i % 2 ? '52,40,36' : '78,64,58', a: .5});
    }
    c.later(T, function () {
      c.cvRing(x, y, 10, R * 2.2, .32, '#ffb060', 0, .6, 3); c.cvRing(x, y, 6, R * 1.3, .32, '#fff0c8', .05, .45, 2);
      c.shakeList(5, .5, 0);
      c.spray(x, y, 26, {color: FIRE, size: 3.5, dist: c.w * .4, gravity: 140, dur: 1.5, glow: true});
    });
    bloom(c, x, y, R * 1.8, '255,236,196', T, .4);
    c.paint(function (g, t) {                            // копоть там, где стоял враг
      var a = Math.min(1, t / .4) * (t > 2.4 ? Math.max(0, 1 - (t - 2.4) / 1.2) : 1), gr = g.createRadialGradient(x, y, 0, x, y, R * 1.1);
      gr.addColorStop(0, 'rgba(18,10,6,' + (.6 * a).toFixed(3) + ')'); gr.addColorStop(1, 'rgba(18,10,6,0)');
      g.fillStyle = gr; g.save(); g.translate(x, y); g.scale(1, Math.min(.55, c.h * 1.2 / R)); g.translate(-x, -y); g.beginPath(); g.arc(x, y, R * 1.1, 0, 7); g.fill(); g.restore();
    }, {wait: T + .15, life: 3.7});
    hideAt(c, base, T);
    c.shards(6, 2).forEach(function (poly) {             // куски строки сдувает от центра, они чернеют и падают
      var q = c.piece(poly), cc = q._c, dx = cc[0] - x, dir = dx < 0 ? -1 : 1, out = dx * r(.9, 1.6) + dir * r(30, 70), up = -r(30, 80) + (cc[1] - y) * 3, rot = dir * r(60, 200);
      showAt(c, q, T);
      c.anim(q, [{transform: 'none', filter: 'brightness(1.15) sepia(.35)', opacity: 1, easing: 'cubic-bezier(.1,.8,.4,1)'},
        {transform: 'translate(' + out.toFixed(0) + 'px,' + up.toFixed(0) + 'px) rotate(' + (rot * .5).toFixed(0) + 'deg)', filter: 'brightness(.45) sepia(.9)', opacity: 1, offset: .3, easing: 'cubic-bezier(.5,0,.9,.6)'},
        {transform: 'translate(' + (out * 1.35).toFixed(0) + 'px,' + (up + r(130, 190)).toFixed(0) + 'px) rotate(' + rot.toFixed(0) + 'deg)', filter: 'brightness(.25) sepia(1)', opacity: 0}],
        {delay: T, dur: 1.7, ease: 'linear'});
      for (i = 0; i < 2; i++) c.add({x: cc[0], y: cc[1], vx: (out / .5) * r(.5, .9), vy: up / .5 * r(.5, .9), k: 2.2, g: 260, s: r(1.6, 2.6), life: r(.6, 1), wait: T, color: FIRE[i], glow: true, add: true});
    });
    c.later(T + 1.1, function () { c.spray(c.w / 2, c.h * .8, 16, {color: ['rgba(60,50,45,.8)', 'rgba(110,100,92,.7)'], size: 4, dist: 20, gravity: c.h * 1.1, dur: 2.4, spread: c.w * .4, shape: 'flake'}); });
  };
  N.explode.impactAt = .44;

  /* ---------- гром ---------- */
  N.blast = function (c) {
    var x = c.w * r(.28, .42), y = c.h / 2, n = Math.max(10, Math.min(20, Math.round(c.w / 30))), sw = c.w / n, strips = [], i, T = 1, v = Math.max(700, c.w * 1.5), A = Math.max(6, c.h * .46), base = c.piece();
    c.sound('fin-blast');
    function waves(at, big) {                            // звуковые дуги ))) расходятся в обе стороны
      c.paint(function (g, t) {
        var s, m, k = t / .7;
        g.lineCap = 'round';
        for (s = -1; s <= 1; s += 2) for (m = 0; m < 3; m++) {
          var tt = t - m * .07; if (tt <= 0) continue;
          var R = c.h * .9 + tt * v * (big ? 1.2 : .9), a = Math.max(0, 1 - tt / .62);
          g.strokeStyle = 'rgba(214,228,255,' + (a * .9).toFixed(3) + ')'; g.lineWidth = (big ? 3 : 2) * a + .5;
          g.beginPath(); g.ellipse(x, y, R, R * .5, 0, (s > 0 ? 0 : Math.PI) - .55, (s > 0 ? 0 : Math.PI) + .55); g.stroke();
        }
        if (k > 1) return;
      }, {wait: at, life: .7, add: true});
      bloom(c, x, y, c.h * (big ? 3 : 2), '214,228,255', at, .3);
      c.cvRing(x, y, 6, c.w * (big ? .9 : .5), .2, '#dce8ff', at, .6, big ? 3 : 2);
    }
    for (i = 0; i < n; i++) {                            // полосы с запасом в полпикселя — без щелей между ними
      var q = c.piece([[i * sw - .5, -3], [(i + 1) * sw + .5, -3], [(i + 1) * sw + .5, c.h + 3], [i * sw - .5, c.h + 3]]);
      q.style.transformOrigin = ((i + .5) * sw).toFixed(1) + 'px ' + (c.h / 2) + 'px'; strips.push(q);
    }
    base.style.visibility = 'hidden';
    waves(0, false);
    // волна бежит от точки удара, как по натянутой коже: удар подбрасывает каждую полосу и гаснет
    tween(c, T, 0, function (k) {
      var t = k * T;
      strips.forEach(function (q) {
        var d = Math.abs(q._c[0] - x), tt = t - d / v, off = 0, rot = 0;
        if (tt > 0) { var e = Math.exp(-tt * 1.3) * (1 - .35 * d / c.w); off = -A * Math.sin(tt * 20) * e; rot = (q._c[0] < x ? -1 : 1) * 6 * Math.cos(tt * 20) * e; }
        q.style.transform = 'translateY(' + off.toFixed(2) + 'px) rotate(' + rot.toFixed(2) + 'deg)';
      });
    });
    c.later(T, function () {                             // второй раскат: полосы разлетаются от точки удара
      waves(0, true); c.shakeList(6, .5, 0);
      strips.forEach(function (q) {
        var d = q._c[0] - x, dir = d < 0 ? -1 : 1, near = 1 - Math.min(1, Math.abs(d) / c.w), dx = dir * (r(40, 110) + near * 80), up = -r(10, 60) * near - r(0, 20), rot = dir * r(40, 160);
        c.anim(q, [{transform: q.style.transform || 'none', opacity: 1, easing: 'cubic-bezier(.1,.8,.4,1)'},
          {transform: 'translate(' + (dx * .7).toFixed(0) + 'px,' + up.toFixed(0) + 'px) rotate(' + (rot * .4).toFixed(0) + 'deg)', opacity: 1, offset: .3, easing: 'cubic-bezier(.5,0,.9,.6)'},
          {transform: 'translate(' + dx.toFixed(0) + 'px,' + (up + r(120, 170)).toFixed(0) + 'px) rotate(' + rot.toFixed(0) + 'deg)', opacity: 0}], {delay: Math.abs(d) / v * .5, dur: 1.5, ease: 'linear'});
      });
      c.spray(x, y, 18, {color: DUST, size: 3.5, dist: c.w * .35, gravity: 90, dur: 1.3, shape: 'rect'});
    });
  };

  /* ---------- метеориты ---------- */
  N.crater = function (c) {
    var n = c.by(3, 4, 5), base = c.piece(), svg = c.svg(), hs = [], i, R = Math.max(6, Math.min(c.h * .5, 17, c.w / (n * 4))), fly = .46, gap = .3, order = [];      // удары — в такт звуку fin-crater
    var T = (n - 1) * gap + fly + .38;
    c.sound('fin-crater');
    for (i = 0; i < n; i++) { hs.push([c.w * (.17 + .66 * i / (n - 1)) + r(-c.w * .04, c.w * .04), c.h * r(.42, .58), 0]); order.push(i); }
    order.sort(function () { return Math.random() - .5; });
    order.forEach(function (idx, k) {
      var h = hs[idx], t0 = k * gap, hit = t0 + fly, s0 = [h[0] + r(120, 190), -Math.min(165, c.h * 6)], L = Math.hypot(h[0] - s0[0], h[1] - s0[1]), ux = (h[0] - s0[0]) / L, uy = (h[1] - s0[1]) / L, m;
      c.paint(function (g, t) {                          // метеор: раскалённая голова, огненный хвост
        if (t > fly) return;
        var u = .35 * (t / fly) + .65 * ei(t / fly), hx = s0[0] + (h[0] - s0[0]) * u, hy = s0[1] + (h[1] - s0[1]) * u, tl = 50 + 90 * u;
        var gr = g.createLinearGradient(hx - ux * tl, hy - uy * tl, hx, hy);
        gr.addColorStop(0, 'rgba(255,80,20,0)'); gr.addColorStop(.65, 'rgba(255,140,50,.7)'); gr.addColorStop(1, '#fff3c8');
        g.lineCap = 'round'; g.strokeStyle = gr; g.lineWidth = 8; g.beginPath(); g.moveTo(hx - ux * tl, hy - uy * tl); g.lineTo(hx, hy); g.stroke();
        g.strokeStyle = 'rgba(255,255,236,.9)'; g.lineWidth = 2.6; g.beginPath(); g.moveTo(hx - ux * tl * .35, hy - uy * tl * .35); g.lineTo(hx, hy); g.stroke();
        var hg = g.createRadialGradient(hx, hy, 0, hx, hy, 13); hg.addColorStop(0, '#fff'); hg.addColorStop(.4, '#ffd27a'); hg.addColorStop(1, 'rgba(255,120,30,0)');
        g.fillStyle = hg; g.beginPath(); g.arc(hx, hy, 13, 0, 7); g.fill();
      }, {wait: t0, life: fly + .02, add: true});
      for (m = 1; m < 6; m++) {                          // дымный след остаётся висеть в воздухе
        var u0 = m / 6, ue = .35 * u0 + .65 * u0 * u0 * u0;
        c.add({shape: 'smoke', x: s0[0] + (h[0] - s0[0]) * ue, y: s0[1] + (h[1] - s0[1]) * ue, vx: r(-8, 8), vy: -r(4, 14), s: r(5, 8), grow: 16, life: r(.8, 1.3), wait: t0 + fly * u0, rgb: '96,82,74', a: .32});
      }
      c.later(hit, function () {
        c.cvRing(h[0], c.h * .5, 4, Math.max(70, c.w * .22), .22, '#ffb060', 0, .55, 3);
        c.spray(h[0], h[1], 14, {color: ['#ffd27a', '#ff8a2a', '#3a2418'], size: 4.5, dist: c.w * .18, gravity: 150, dur: 1.2, a0: -2.9, a1: -.25, glow: true, shape: 'rect'});
        c.shakeList(3, .28, 0);
        for (m = 0; m < 5; m++) c.add({shape: 'smoke', x: h[0] + r(-6, 6), y: h[1], vx: r(-14, 14), vy: -r(25, 60), wob: 10, s: r(7, 12), grow: 22, life: r(1.4, 2.2), wait: r(0, .3), rgb: '70,58,52', a: .38});
      });
      tween(c, .14, hit, function (kk) { h[2] = R * eo(kk); maskHoles(base, hs); });
      bloom(c, h[0], h[1], c.h * 2.2, '255,226,170', hit, .32);
      rim(c, h, '#ff9a3a', hit, T + .1, true);
      for (m = 0; m < 3; m++) {                          // от воронки — тёмные трещины с тлеющим краем
        var a = r(0, Math.PI * 2), l = r(R * 1.6, R * 3.2), x1 = h[0] + Math.cos(a) * l, y1 = Math.max(1, Math.min(c.h - 1, h[1] + Math.sin(a) * l * .5));
        var d = zig(h[0] + Math.cos(a) * R, h[1] + Math.sin(a) * R * .5, x1, y1, 3, 3);
        c.stroke(svg, d, 'rgba(255,140,60,.55)', 3, hit + .02, .14, T - hit - .1); c.stroke(svg, d, '#1c120c', 1.4, hit + .02, .14, T - hit - .1);
      }
    });
    // догорание: в воронках огонь с мига удара; после обвала на месте строки остаётся низкое пламя и дым — гаснет к пятой секунде,
    // столько же трещит огонь в звуке fin-crater
    hs.forEach(function (h, idx) {
      var hit = order.indexOf(idx) * gap + fly, End = 4.6, m;
      for (m = 0; m < 46; m++) {                       // языки пламени: сначала густо, к концу редеют и мельчают
        var w = hit + (End - hit) * Math.pow(Math.random(), 1.4), left = 1 - Math.max(0, w - T) / (End - T);
        c.add({shape: 'flame', x: h[0] + r(-R, R) * 1.2, y: h[1] + r(-2, 5) + (w > T ? c.h * .3 : 0), vx: r(-8, 8), vy: -r(50, 120) * (.5 + left * .5), wob: 16, k: .8, s: r(11, 19) * (.5 + left * .5),
          life: r(.4, .7), wait: w, c0: '#fff4c8', color: FIRE[m % 3], add: true, a: .9 * (.45 + left * .55)});
      }
      for (m = 0; m < 12; m++) c.add({x: h[0] + r(-R, R) * 1.4, y: h[1] + c.h * .3, vx: r(-14, 14), vy: -r(18, 60), k: .6, g: -14, wob: 14, s: r(1.6, 2.8), life: r(.9, 1.6), wait: T + r(.1, End - T - .4), color: FIRE[m % 3], glow: true, add: true});
      for (m = 0; m < 4; m++) c.add({shape: 'smoke', x: h[0] + r(-8, 8), y: h[1], vx: r(-10, 10), vy: -r(20, 45), wob: 10, s: r(8, 13), grow: 20, life: r(1.6, 2.4), wait: T + r(.3, 2.6), rgb: '60,50,46', a: .3});
    });
    hideAt(c, base, T);
    c.cut(hs.map(function (h) { return [[h[0] + r(-4, 4), -4], [h[0] + r(-4, 4), c.h + 4]]; })).forEach(function (poly, j) {
      var q = c.piece(poly); showAt(c, q, T); maskHoles(q, hs.map(function (h) { return [h[0], h[1], R]; })); drop(c, q, T, j, {char: true, sag: 8, dur: 2});
      for (i = 0; i < 3; i++) c.add({x: q._c[0] + r(-20, 20), y: c.h * .6, vx: r(-20, 20), vy: -r(30, 90), k: 1, g: -30, wob: 20, s: r(1.6, 2.6), life: r(.9, 1.5), wait: T + r(.2, 1), color: FIRE[i], glow: true, add: true});
    });
  };
  N.crater.impactAt = .46;

  /* ---------- рубящий: мечи, топоры, глефы — один размашистый удар вдоль всей строки ---------- */
  N.cut = function (c, o) {
    var w = c.w, h = c.h, ltr = Math.random() < .5, y0 = h * r(.66, .78), y1 = h * r(.22, .34), sweep = .2, hold = .45, T = sweep + hold, pl = pale(c), steel = pl ? '60,72,96' : '220,232,255', i;
    var A = ltr ? [-10, y0] : [w + 10, y0], B = ltr ? [w + 10, y1] : [-10, y1], len = Math.hypot(B[0] - A[0], B[1] - A[1]), ux = (B[0] - A[0]) / len, uy = (B[1] - A[1]) / len;
    var M1 = [(A[0] + B[0]) / 2, (A[1] + B[1]) / 2 - Math.min(90, h * 1.9)], M2 = [(A[0] + B[0]) / 2, (A[1] + B[1]) / 2 - Math.min(26, h * .55)];
    var col = o.color || '#e6eeff', base = c.piece();
    c.sound('fin-' + (o.snd || 'cut'));
    c.paint(function (g, t) {                            // полумесяц клинка: яркая голова, хвост тает
      var hp = Math.min(1, t / sweep), uh = 1 - Math.pow(1 - hp, 3), ut = Math.max(0, uh - .5 - Math.max(0, t - sweep) * 2.2), j, N = 18, p;
      if (ut >= uh) return;
      g.beginPath();
      for (j = 0; j <= N; j++) { p = qb(A, M1, B, ut + (uh - ut) * j / N); if (j) g.lineTo(p[0], p[1]); else g.moveTo(p[0], p[1]); }
      for (j = N; j >= 0; j--) { p = qb(A, M2, B, ut + (uh - ut) * j / N); g.lineTo(p[0], p[1]); }
      g.closePath();
      var ht = qb(A, M2, B, uh), tt = qb(A, M1, B, ut), gr = g.createLinearGradient(tt[0], tt[1], ht[0], ht[1]);
      gr.addColorStop(0, 'rgba(' + steel + ',0)'); gr.addColorStop(.75, 'rgba(' + steel + ',.35)'); gr.addColorStop(1, pl ? 'rgba(30,38,54,.85)' : 'rgba(255,255,255,.9)');
      g.globalAlpha = t > sweep ? Math.max(0, 1 - (t - sweep) / .25) : 1; g.fillStyle = gr; g.fill();
    }, {life: sweep + .28, add: !pl});
    c.paint(function (g, t) {                            // шов разреза: белый, потом остывает до красного и гаснет к расколу
      var u = 1 - Math.pow(1 - Math.min(1, t / sweep), 3), k = Math.max(0, t - sweep) / hold, x1 = A[0] + (B[0] - A[0]) * u, yy = A[1] + (B[1] - A[1]) * u;
      g.lineCap = 'round';
      g.strokeStyle = pl ? (k < .5 ? '#20242c' : '#b3262b') : k < .3 ? '#ffffff' : k < .7 ? '#ffd0b0' : '#ff6a4a'; g.globalAlpha = k < .8 ? 1 : Math.max(0, 1 - (k - .8) / .2);
      g.lineWidth = 5; g.globalAlpha *= .3; g.beginPath(); g.moveTo(A[0], A[1]); g.lineTo(x1, yy); g.stroke();
      g.globalAlpha /= .3; g.lineWidth = 1.6; g.stroke();
    }, {life: T + .02, add: !pl});
    for (i = 0; i < 12; i++) {                           // искры срываются с лезвия по ходу удара
      var u = i / 11, px = A[0] + (B[0] - A[0]) * u, py = A[1] + (B[1] - A[1]) * u;
      if (px < 0 || px > w) continue;
      c.add({x: px, y: py, vx: ux * r(120, 320) + r(-60, 60), vy: r(-180, 40), k: 2, g: 700, s: r(1.4, 2.4), life: r(.3, .55), wait: sweep * (1 - Math.pow(1 - u, 1 / 3)) * .9, color: i % 3 ? '#ffffff' : col, glow: true, add: true});
    }
    bloom(c, w / 2, (A[1] + B[1]) / 2, h * 2, '235,242,255', sweep * .6, .35);
    hideAt(c, base, T);
    var polys = c.cut([[A, B]]).sort(function (p, q) { return centroidY(p) - centroidY(q); }), dir = ltr ? 1 : -1;
    polys.forEach(function (poly, j) {
      var q = c.piece(poly); showAt(c, q, T);
      if (j === 0) {                                     // верхняя половина съезжает по линии разреза и опрокидывается
        var s1 = r(50, 80), rot = dir * r(25, 60);
        c.anim(q, [{transform: 'none', opacity: 1, easing: 'cubic-bezier(.5,0,.8,.6)'},
          {transform: 'translate(' + (ux * s1).toFixed(0) + 'px,' + (uy * s1).toFixed(0) + 'px)', opacity: 1, offset: .32, easing: 'cubic-bezier(.4,0,.9,.6)'},
          {transform: 'translate(' + (ux * s1 + dir * r(30, 60)).toFixed(0) + 'px,' + r(120, 170).toFixed(0) + 'px) rotate(' + rot.toFixed(0) + 'deg)', opacity: 0}], {delay: T, dur: 1.7, ease: 'linear'});
      } else {                                           // нижняя вздрагивает и оседает следом
        c.anim(q, [{transform: 'none', opacity: 1, easing: 'cubic-bezier(.3,0,.6,1)'}, {transform: 'translate(0px,3px)', opacity: 1, offset: .3, easing: 'cubic-bezier(.45,0,.9,.6)'},
          {transform: 'translate(' + (-dir * r(10, 30)).toFixed(0) + 'px,' + r(110, 150).toFixed(0) + 'px) rotate(' + (-dir * r(8, 20)).toFixed(0) + 'deg)', opacity: 0}], {delay: T + .18, dur: 1.8, ease: 'linear'});
      }
    });
    for (i = 0; i < 7; i++) {                            // немного крови из шва, когда половины расходятся
      var v = r(.15, .85), bx = A[0] + (B[0] - A[0]) * v;
      if (bx > 0 && bx < w) c.add({x: bx, y: A[1] + (B[1] - A[1]) * v, vx: r(-40, 40), vy: r(-60, 20), g: 800, s: r(2.6, 4), life: r(.6, .9), wait: T + r(0, .3), color: i % 2 ? '#c0262d' : '#8a141a'});
    }
  };
  N.cut.impactAt = .1;
  function pale(c) {                                     // строка на светлом фоне: белый свет и иней там не видны, им нужны тёмные цвета
    for (var n = c.el, m; n && n.nodeType === 1; n = n.parentElement) {
      m = /rgba?\(([\d.]+),\s*([\d.]+),\s*([\d.]+)(?:,\s*([\d.]+))?/.exec(getComputedStyle(n).backgroundColor);
      if (m && (m[4] == null || +m[4] > .5)) return +m[1] * .3 + +m[2] * .59 + +m[3] * .11 > 150;
    }
    return false;
  }
  // След удара. Самого оружия финалы не рисуют — только свет от движения: streak — укол по прямой (острие впереди, хвост тает), arc — взмах дугой.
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
  FX.finPale = pale; FX.finStreak = streak; FX.finArc = arc;      // ими же рисуют удар fx-finales.js и fx-finales-3.js
  function inRow(g, c) { g.beginPath(); g.rect(0, 0, c.w, c.h); g.clip(); }       // рисунок не вылезает за пределы строки
  function centroidY(p) { return p.reduce(function (s, q) { return s + q[1]; }, 0) / p.length; }

  /* ---------- огонь: строка загорается от языка пламени и прогорает в обе стороны ---------- */
  N.ash = function (c, o) {
    var w = c.w, h = c.h, base = c.piece(), x = w * r(.3, .7), fire = o.fire || '#ff9a2a', ign = .45, burn = 2.4, far = Math.max(x, w - x) + 12, R = 0, pl = pale(c), i;
    var jag = [[], []], n = 10;
    c.sound('fin-ash');
    for (i = 0; i <= n; i++) { jag[0].push(r(-4, 4)); jag[1].push(r(-4, 4)); }
    for (i = 0; i < 14; i++) c.add({shape: 'flame', x: x + r(-8, 8), y: h + r(-2, 6), vx: r(-10, 10), vy: -r(60, 140), wob: 18, k: .8, s: r(8, 16), life: r(.3, .5), wait: r(0, ign), c0: '#fff4c8', color: fire, add: true, a: .8});
    bloom(c, x, h * .6, h * 1.6, '255,170,80', ign * .5, ign + .4);
    function front(g, ex, side, t) {                     // кромка горения: бумага впереди темнеет, по самой кромке — раскалённая рваная линия
      var j, pts = [];
      for (j = 0; j <= n; j++) pts.push([ex + side * (jag[side > 0 ? 1 : 0][j] + Math.sin(t * 3 + j * .9) * 1), h * j / n]);
      var gr = g.createLinearGradient(ex, 0, ex + side * 38, 0);
      gr.addColorStop(0, 'rgba(26,12,4,.9)'); gr.addColorStop(.3, 'rgba(96,42,12,.5)'); gr.addColorStop(1, 'rgba(96,42,12,0)');
      g.fillStyle = gr; g.beginPath(); g.moveTo(ex - side * 4, -1);
      pts.forEach(function (p) { g.lineTo(p[0], p[1]); });
      g.lineTo(ex - side * 4, h + 1); g.lineTo(ex + side * 38, h + 1); g.lineTo(ex + side * 38, -1); g.closePath(); g.fill();
      if (!pl) g.globalCompositeOperation = 'lighter';
      g.lineJoin = 'round';
      g.beginPath(); g.moveTo(pts[0][0], pts[0][1]);                     // плавно, без изломов
      for (j = 1; j < pts.length - 1; j++) g.quadraticCurveTo(pts[j][0], pts[j][1], (pts[j][0] + pts[j + 1][0]) / 2, (pts[j][1] + pts[j + 1][1]) / 2);
      g.lineTo(pts[pts.length - 1][0], pts[pts.length - 1][1]);
      g.strokeStyle = '#c8401a'; g.lineWidth = 12; g.globalAlpha = .3; g.stroke();         // широкое тление
      g.strokeStyle = fire; g.lineWidth = 3.5; g.globalAlpha = .85; g.stroke();
      g.strokeStyle = '#ffe2a0'; g.lineWidth = 1.2; g.globalAlpha = .7; g.stroke();
    }
    c.paint(function (g, t) {
      if (R <= 0) return;
      if (x - R > -6) front(g, x - R, -1, t);
      if (x + R < w + 6) front(g, x + R, 1, t);
    }, {wait: ign, life: burn + .05});
    var last = 0;
    tween(c, burn, ign, function (k) {
      R = far * (k < .5 ? 2 * k * k : 1 - Math.pow(-2 * k + 2, 2) / 2) + 2;    // разгорается, потом бежит, у краёв замедляется
      var a = Math.max(0, x - R), b = Math.min(w, x + R);
      base.style.webkitMaskImage = base.style.maskImage = 'linear-gradient(to right, #000 ' + (a - 1).toFixed(1) + 'px, transparent ' + (a + 1).toFixed(1) + 'px, transparent ' + (b - 1).toFixed(1) + 'px, #000 ' + (b + 1).toFixed(1) + 'px)';
      if (k - last < .03) return;
      last = k;
      [-1, 1].forEach(function (s) {
        var ex = x + s * R; if (ex < -4 || ex > w + 4) return;
        c.add({shape: 'flame', x: ex + r(-3, 3), y: h * r(.4, 1), vx: s * r(0, 20), vy: -r(80, 170), wob: 20, k: .7, s: r(14, 24), life: r(.4, .7), c0: '#fff4c8', color: fire, add: true, a: .8});
        c.add({shape: 'flame', x: ex + r(-4, 4), y: h * r(0, .6), vx: s * r(0, 14), vy: -r(60, 120), wob: 18, k: .7, s: r(9, 15), life: r(.3, .5), c0: '#ffe0a0', color: '#ff6a1a', add: true, a: .7});
        if (Math.random() < .6) c.add({x: ex - s * r(2, 10), y: h * r(.1, .9), vx: r(-12, 12), vy: -r(10, 40), s: r(1.6, 2.6), life: r(.5, .9), color: '#ffb347', glow: true, add: true});
        if (Math.random() < .5) c.add({shape: 'flake', x: ex - s * r(4, 16), y: h * r(.2, .8), vx: r(-20, 20), vy: -r(40, 90), g: -30, wob: 22, k: .6, spinV: r(-8, 8), s: r(2.4, 4), life: r(1.2, 2), color: Math.random() < .25 ? '#ff8a3a' : 'rgba(46,36,30,.9)'});
      });
    });
    c.later(ign + burn, function () {                    // на полу тлеют угли, поднимается дымок
      for (i = 0; i < 14; i++) c.add({x: r(.05, .95) * w, y: h * r(.8, 1), vx: r(-6, 6), vy: -r(2, 10), s: r(1.8, 3), life: r(1.2, 2.2), wait: r(0, .4), color: i % 3 ? '#ff8a2a' : '#ffd27a', glow: true, add: true, a: .85});
      for (i = 0; i < 8; i++) c.add({shape: 'smoke', x: r(.15, .85) * w, y: h * .7, vx: r(-10, 10), vy: -r(18, 40), wob: 10, s: r(10, 18), grow: 18, life: r(1.6, 2.4), wait: r(0, .6), rgb: '70,60,56', a: .3});
    });
  };

  /* ---------- холод: иней разбегается по строке, она синеет, трескается и разлетается льдом ---------- */
  N.shatter = function (c) {
    var w = c.w, h = c.h, base = c.piece(), svg = c.svg(), x = w * r(.3, .7), y = h * .5, F = 1.5, T = F + .3, pl = pale(c), frost = pl ? 'rgba(50,130,195,.9)' : 'rgba(240,250,255,.95)', i;
    c.sound('fin-shatter');
    function fern(x0, y0, a, len, depth, t0) {           // ветка инея и её боковые веточки
      var x1 = x0 + Math.cos(a) * len, y1 = Math.max(1, Math.min(h - 1, y0 + Math.sin(a) * len * .7)), dur = .12 + len / 900;
      c.stroke(svg, 'M' + x0.toFixed(1) + ' ' + y0.toFixed(1) + ' L' + x1.toFixed(1) + ' ' + y1.toFixed(1), frost, depth ? .9 : 1.5, t0, dur, Math.max(.05, T - t0 - dur));
      if (depth < 2) for (var k = 1; k <= 2; k++) fern(x0 + (x1 - x0) * k / 3, y0 + (y1 - y0) * k / 3, a + (k % 2 ? 1 : -1) * r(.7, 1.1), len * .42, depth + 1, t0 + dur * k / 3);
    }
    for (i = 0; i < 10; i++) fern(x, y, i / 10 * Math.PI * 2 + r(-.25, .25), Math.min(w * r(.12, .22), Math.abs(Math.cos(i / 10 * Math.PI * 2)) * w * .26 + h * .5), 0, .05 + i * .04);
    for (i = 0; i < 6; i++) { var fx0 = x + (i % 2 ? 1 : -1) * w * r(.18, .42); fern(fx0, h * r(.2, .8), r(0, Math.PI * 2), w * r(.06, .11), 1, .45 + i * .12); }   // дальние пятна инея прихватывает позже
    c.paint(function (g, t) {                            // холодная бледность расходится от точки удара
      var R = w * 1.1 * eo(t / F), a = t < T ? 1 : 0;
      if (!a) return;
      inRow(g, c); g.translate(x, y); g.scale(1, .3);
      var gr = g.createRadialGradient(0, 0, 0, 0, 0, Math.max(1, R));
      gr.addColorStop(0, pl ? 'rgba(130,195,240,.5)' : 'rgba(214,240,255,.42)'); gr.addColorStop(.8, pl ? 'rgba(130,195,240,.32)' : 'rgba(160,214,255,.26)'); gr.addColorStop(1, 'rgba(160,214,255,0)');
      g.fillStyle = gr; g.fillRect(-w * 1.2, -h * 4, w * 2.4, h * 8);
    }, {life: T});
    c.anim(base.firstElementChild || base, [{filter: 'none'}, {filter: 'saturate(.3) brightness(1.2)'}], {dur: F, ease: 'ease-out'});
    for (i = 0; i < 22; i++) { var tw = r(.1, F); c.add({x: x + (Math.random() < .5 ? -1 : 1) * r(0, w * .55) * tw / F, y: h * r(.1, .9), s: r(1.4, 2.4), life: r(.3, .55), wait: tw, color: '#ffffff', glow: true, add: true}); }
    c.anim(base, [{transform: 'none'}, {transform: 'translate(-1px,0)', offset: .25}, {transform: 'translate(1px,0)', offset: .5}, {transform: 'translate(-1px,0)', offset: .75}, {transform: 'none'}], {delay: F - .3, dur: .3, ease: 'linear'});
    for (i = 0; i < 5; i++) {                            // треск: белые трещины от точки удара
      var a = i * 1.25 + r(-.3, .3), tx = x + Math.cos(a) * w * r(.18, .4);
      c.stroke(svg, zig(x, y, tx, Math.max(1, Math.min(h - 1, y + Math.sin(a) * h)), 4, h * .2), pl ? '#2f6fa8' : '#ffffff', 1.4, F - .05 + i * .02, .1, .2);
    }
    hideAt(c, base, T);
    c.later(T, function () {
      bloom(c, x, y, h * 2.4, '220,242,255', 0, .35);
      c.spray(x, y, 22, {color: ['#ffffff', '#bfe9ff'], size: 2.4, dist: w * .35, gravity: 120, dur: 1.2, glow: true});
      c.shakeList(3, .3, 0);
      for (i = 0; i < 26; i++) c.add({shape: 'flake', x: r(.05, .95) * w, y: h * r(.2, .8), vx: r(-30, 30), vy: r(-30, 10), g: 70, wob: 18, k: .8, spinV: r(-10, 10), s: r(1.6, 3), life: r(1.4, 2.4), color: i % 3 ? 'rgba(236,248,255,.95)' : 'rgba(180,225,255,.9)'});
      for (i = 0; i < 8; i++) c.add({shape: 'smoke', x: r(.1, .9) * w, y: h * .95, vx: r(-40, 40), vy: -r(4, 12), k: .5, s: r(12, 20), grow: 20, life: r(2, 2.8), wait: r(.1, .5), rgb: '205,232,255', a: .24});
    });
    c.shards(Math.max(6, Math.round(w / 70)), 2).forEach(function (poly) {
      var q = c.piece(poly), cc = q._c, dir = cc[0] < x ? -1 : 1, near = Math.abs(cc[0] - x) / w;
      showAt(c, q, T); q.firstElementChild.style.filter = 'saturate(.35) brightness(1.25) sepia(.25) hue-rotate(165deg)';
      c.anim(q, [{transform: 'none', opacity: 1, easing: 'cubic-bezier(.1,.8,.4,1)'},
        {transform: 'translate(' + (dir * r(6, 18)).toFixed(0) + 'px,' + (-r(4, 14)).toFixed(0) + 'px) rotate(' + (dir * r(4, 14)).toFixed(0) + 'deg)', opacity: 1, offset: .14, easing: 'cubic-bezier(.45,0,.9,.6)'},
        {transform: 'translate(' + (dir * r(30, 90)).toFixed(0) + 'px,' + r(110, 170).toFixed(0) + 'px) rotate(' + (dir * r(60, 200)).toFixed(0) + 'deg)', opacity: 0}], {delay: T + near * .12, dur: 1.5, ease: 'linear'});
    });
  };

  /* ---------- излучение: столп света опускается на строку, и она светлыми осколками возносится ---------- */
  N.radiate = function (c, o) {
    var w = c.w, h = c.h, base = c.piece(), svg = c.svg(), x = w * r(.35, .65), col = o.color || '#ffe48a', down = .5, T = down + 1.1, top = -170, pl = pale(c), L1 = pl ? '235,170,40' : '255,240,190', L2 = pl ? '230,160,30' : '255,248,224', L3 = pl ? '220,145,20' : '255,255,248',
      glowF = pl ? 'sepia(.9) saturate(2.4) hue-rotate(-8deg) brightness(1.05)' : 'brightness(2.5) saturate(.3) sepia(.3)', i;
    c.sound('fin-radiate');
    c.paint(function (g, t) {                            // столп: три слоя разной ширины, сверху прозрачнее
      var land = Math.min(1, t / down), yb = top + (h - top) * eo(land), a = t < T ? .35 + .65 * land : Math.max(0, 1 - (t - T) / 1.2);
      var wd = (16 + 34 * eo(Math.min(1, t / (down + .4)))) * (t > T ? 1 + (t - T) * .7 : 1), gr, j, N = 28, y0, y1, v;
      gr = g.createLinearGradient(x - wd, 0, x + wd, 0);              // поперёк столпа: края тают, середина горит
      gr.addColorStop(0, 'rgba(' + L1 + ',0)'); gr.addColorStop(.3, 'rgba(' + L1 + ',.3)'); gr.addColorStop(.45, 'rgba(' + L2 + ',.85)');
      gr.addColorStop(.5, 'rgba(' + L3 + ',1)'); gr.addColorStop(.55, 'rgba(' + L2 + ',.85)'); gr.addColorStop(.7, 'rgba(' + L1 + ',.3)'); gr.addColorStop(1, 'rgba(' + L1 + ',0)');
      g.fillStyle = gr;
      for (j = 0; j < N; j++) {                                        // вдоль столпа: сверху прозрачно, у строки ярко
        y0 = top + (yb - top) * j / N; y1 = top + (yb - top) * (j + 1) / N; v = (j + .5) / N;
        g.globalAlpha = a * .75 * Math.min(1, v * 1.6); g.fillRect(x - wd, y0, wd * 2, y1 - y0 + .5);
      }
    }, {life: T + 1.2, add: !pl});
    for (i = 0; i < 18; i++) c.add({x: x + r(-22, 22), y: h * r(.3, 1.2), vx: r(-8, 8), vy: -r(50, 120), wob: 14, s: r(1.6, 2.8), life: r(.8, 1.4), wait: r(.2, T + .4), color: i % 2 ? '#fff6d0' : col, glow: true, add: true, a: .9});
    c.later(down, function () {
      c.cvRing(x, h / 2, 6, Math.max(120, w * .4), .28, '#fff3c4', 0, .7, 2.5);
      c.spray(x, h / 2, 14, {color: ['#ffffff', col], size: 2.6, dist: w * .2, gravity: 40, dur: 1, glow: true});
    });
    bloom(c, x, h / 2, h * 2.6, '255,246,210', down, .6);
    c.anim(base.firstElementChild || base, [{filter: 'none'}, {filter: 'none', offset: down / T}, {filter: pl ? 'sepia(.5) saturate(1.6)' : 'brightness(1.7) saturate(.6) sepia(.25)', offset: (down + .4) / T}, {filter: glowF}], {dur: T, ease: 'linear'});
    for (i = 0; i < 7; i++) {                            // свет просачивается сквозь трещины от места, куда упал столп
      var a = i * .9 + r(-.3, .3), tx = x + Math.cos(a) * w * r(.15, .38);
      c.stroke(svg, zig(x, h / 2, tx, Math.max(1, Math.min(h - 1, h / 2 + Math.sin(a) * h)), 4, h * .18), pl ? '#d08a10' : '#fff6d0', 1.6, down + .1 + i * .04, .22, T - down - .32 - i * .04);
    }
    hideAt(c, base, T);
    c.later(T, function () { c.cvRing(x, h / 2, 10, Math.max(160, w * .6), .3, '#fff8dc', 0, .9, 2); });
    c.shards(Math.max(6, Math.round(w / 80)), 2).forEach(function (poly) {
      var q = c.piece(poly), cc = q._c, d = (cc[0] - x) / w, drift = d * r(30, 60);
      showAt(c, q, T); q.firstElementChild.style.filter = glowF;
      c.anim(q, [{transform: 'none', opacity: 1}, {transform: 'translate(' + drift.toFixed(0) + 'px,' + (-r(26, 50)).toFixed(0) + 'px) scale(.95)', opacity: .85, offset: .45},
        {transform: 'translate(' + (drift * 1.7).toFixed(0) + 'px,' + (-r(80, 130)).toFixed(0) + 'px) scale(.8)', opacity: 0}], {delay: T + Math.abs(d) * .5, dur: 1.5, ease: 'cubic-bezier(.3,0,.5,1)'});
      c.add({x: cc[0], y: cc[1], vx: drift, vy: -r(50, 90), wob: 12, s: r(1.6, 2.6), life: r(1, 1.6), wait: T + Math.abs(d) * .5 + r(0, .5), color: col, glow: true, add: true, a: .9});
    });
  };

  /* ---------- некротика: чёрные жилы, строка сереет и пересыхает, рассыпается прахом, душа уходит вверх ---------- */
  N.wither = function (c, o) {
    var w = c.w, h = c.h, base = c.piece(), svg = c.svg(), x = w * r(.35, .65), y = h * .5, spread = 1.6, T = spread + .45, i;
    c.sound('fin-wither');
    if (o && o.skull) c.later(.3, function () { var s = c.node('fxf-skull'); s.innerHTML = H.ICON.skull; c.anim(s, [{opacity: 0, transform: 'translate(-50%,-50%) scale(.6)'}, {opacity: 1, offset: .3, transform: 'translate(-50%,-50%) scale(1.2)'}, {opacity: 0, transform: 'translate(-50%,-50%) scale(1.5)'}], {dur: 1}); });
    function vein(x0, y0, tx, ty, segs, wd, t0, dur, kids) {   // жила тянется к цели плавными изгибами и пускает отростки
      var d = 'M' + x0.toFixed(0) + ' ' + y0.toFixed(0), px = x0, py = y0, k, nx, ny, len = Math.hypot(tx - x0, ty - y0) || 1, ox = -(ty - y0) / len, oy = (tx - x0) / len;
      for (k = 1; k <= segs; k++) {
        nx = x0 + (tx - x0) * k / segs; ny = y0 + (ty - y0) * k / segs;
        if (k < segs) { var j = r(-1, 1) * len * .08; nx += ox * j; ny += oy * j; }
        nx = Math.max(2, Math.min(w - 2, nx)); ny = Math.max(2, Math.min(h - 2, ny));
        var o = r(-1, 1) * len * .1, qx = (px + nx) / 2 + ox * o, qy = Math.max(1, Math.min(h - 1, (py + ny) / 2 + oy * o));
        d += ' Q' + qx.toFixed(0) + ' ' + qy.toFixed(0) + ' ' + nx.toFixed(0) + ' ' + ny.toFixed(0);
        if (kids && k === Math.ceil(segs / 2)) {
          var ba = Math.atan2(ty - y0, tx - x0) + (Math.random() < .5 ? 1 : -1) * r(.6, 1.1), bl = len * r(.25, .4);
          vein(nx, ny, nx + Math.cos(ba) * bl, Math.max(2, Math.min(h - 2, ny + Math.sin(ba) * bl)), 2, wd * .65, t0 + dur * .5, dur * .45, false);
        }
        px = nx; py = ny;
      }
      var hold = Math.max(.05, T - t0 - dur);
      if (wd > 1) c.stroke(svg, d, 'rgba(150,90,200,.38)', wd * 2.8, t0, dur, hold);
      c.stroke(svg, d, '#14081c', wd, t0, dur, hold);
    }
    for (i = 0; i < 11; i++) {                           // жилы расползаются от места удара по всей строке, как корни
      var side = i % 2 ? 1 : -1, tx = x + side * w * r(.12, .5), ty = h * (i / 10 * .9 + .05) + r(-4, 4);
      vein(x, y, Math.max(2, Math.min(w - 2, tx)), ty, 4, r(1.1, 1.5), i * .05, spread * r(.6, .85), true);
    }
    c.paint(function (g, t) {                            // за жилами строка темнеет
      if (t > T) return;
      var R = w * .9 * eo(t / spread);
      inRow(g, c); g.translate(x, y); g.scale(1, .3);
      var gr = g.createRadialGradient(0, 0, 0, 0, 0, Math.max(1, R));
      gr.addColorStop(0, 'rgba(18,8,24,.55)'); gr.addColorStop(.8, 'rgba(30,14,40,.32)'); gr.addColorStop(1, 'rgba(30,14,40,0)');
      g.fillStyle = gr; g.fillRect(-w * 1.2, -h * 4, w * 2.4, h * 8);
    }, {life: T});
    c.anim(base.firstElementChild || base, [{filter: 'none'}, {filter: 'grayscale(1) brightness(.6) contrast(1.15)'}], {delay: .1, dur: spread, ease: 'ease-in'});
    var polys = c.shards(Math.max(6, Math.round(w / 70)), 2);
    for (i = 0; i < 9; i++) {                            // строка пересыхает: мелкие сухие трещинки
      var cx0 = r(.06, .94) * w, cy0 = h * r(.15, .85), ca = r(0, Math.PI * 2), cl2 = r(14, 30);
      c.stroke(svg, zig(cx0, cy0, cx0 + Math.cos(ca) * cl2, Math.max(1, Math.min(h - 1, cy0 + Math.sin(ca) * cl2 * .6)), 3, 3), 'rgba(12,6,16,.8)', .9, spread * .7 + i * .03, .25, T - spread * .7 - .25 - i * .03);
    }
    hideAt(c, base, T);
    polys.forEach(function (poly) {                      // и осыпается прахом — от места удара к краям
      var q = c.piece(poly), cc = q._c, near = Math.abs(cc[0] - x) / w;
      showAt(c, q, T); q.firstElementChild.style.filter = 'grayscale(1) brightness(.6) contrast(1.15)';
      c.anim(q, [{transform: 'none', opacity: 1, easing: 'cubic-bezier(.3,0,.6,1)'}, {transform: 'translate(0px,2px)', opacity: 1, offset: .15, easing: 'cubic-bezier(.5,0,.9,.6)'},
        {transform: 'translate(' + r(-8, 8).toFixed(0) + 'px,' + r(50, 80).toFixed(0) + 'px) rotate(' + r(-30, 30).toFixed(0) + 'deg) scale(.7)', opacity: 0}], {delay: T + near * .7 + r(0, .12), dur: 1.2, ease: 'linear'});
      for (i = 0; i < 2; i++) c.add({shape: 'rect', x: cc[0] + r(-6, 6), y: cc[1], vx: r(-14, 14), vy: r(-10, 10), g: 240, s: r(1.2, 2.2), spinV: r(-8, 8), life: r(.9, 1.4), wait: T + near * .7 + r(.05, .3), color: i ? 'rgba(80,74,84,.9)' : 'rgba(140,132,140,.85)'});
    });
    bloom(c, x, y, h * 1.1, '190,150,230', T - .25, .5);
    for (i = 0; i < 14; i++) c.add({shape: 'smoke', x: x + r(-4, 4), y: y, vx: r(-6, 6), vy: -r(40, 64), wob: 20, k: .3, s: r(5, 8), grow: 12, life: r(1.6, 2.2), wait: T - .25 + i * .06, rgb: '218,204,238', a: .34});
    c.add({x: x, y: y, vy: -52, wob: 24, k: .2, s: 4, life: 2.1, wait: T - .2, color: '#efe2ff', glow: true, add: true});
  };

  /* ---------- кислота: брызги, строка шипит и прожигается насквозь, потом стекает вниз полосами ---------- */
  N.melt = function (c, o) {
    var w = c.w, h = c.h, col = o.color || '#a8d820', x = w * r(.35, .65), base = c.piece(), M = 1.2, hs = [], i, R = Math.max(6, Math.min(h * .4, 17));
    var n = Math.max(12, Math.min(26, Math.round(w / 34))), sw = w / n, tint = 'sepia(.6) hue-rotate(40deg) saturate(2.2) brightness(.85)';
    c.sound('fin-melt');
    c.spray(x, h * .4, 18, {color: [col, '#d8ff8a'], size: 3.5, dist: w * .16, gravity: 160, dur: 1, a0: -3, a1: -.15});
    c.anim(base.firstElementChild || base, [{filter: 'none'}, {filter: tint}], {dur: M, ease: 'ease-out'});
    for (i = 0; i < 7; i++) hs.push([Math.max(R, Math.min(w - R, x + r(-w * .36, w * .36))), h * r(.3, .7), 0, r(.1, M * .75)]);
    c.paint(function (g, t) {                            // кислотная зелень растекается по строке от места попадания
      var k = eo(t / M), a = t < M ? .38 : Math.max(0, .38 * (1 - (t - M) / .25)), rx = w * .8 * k;
      if (!a || rx < 2) return;
      g.beginPath(); g.rect(0, 0, w, h);
      hs.forEach(function (hh) { if (hh[2] > .5) { g.moveTo(hh[0] + hh[2], hh[1]); g.arc(hh[0], hh[1], hh[2], 0, Math.PI * 2); } });
      g.clip('evenodd'); g.translate(x, h * .45); g.scale(1, .45);
      var gr = g.createRadialGradient(0, 0, 0, 0, 0, rx); gr.addColorStop(0, 'rgba(150,210,30,' + a + ')'); gr.addColorStop(.75, 'rgba(120,180,20,' + (a * .6).toFixed(3) + ')'); gr.addColorStop(1, 'rgba(120,180,20,0)');
      g.fillStyle = gr; g.fillRect(-w * 1.2, -h * 3, w * 2.4, h * 6);
    }, {life: M + .27});
    hs.forEach(function (hh) {                           // прожжённые дыры с кислотной кромкой
      tween(c, .5, hh[3], function (k) { hh[2] = R * eo(k); maskHoles(base, hs); });
      rim(c, hh, col, hh[3], M + .05);
      for (var b = 0; b < 5; b++) c.add({x: hh[0] + r(-R, R), y: hh[1] + r(-R * .6, R * .6), vx: r(-10, 10), vy: -r(10, 30), s: r(1.6, 3.2), grow: 2, life: r(.35, .7), wait: hh[3] + r(0, .5), color: 'rgba(214,255,140,.9)', a: .9});   // пена у края дыры
    });
    for (i = 0; i < 26; i++) c.add({x: r(.05, .95) * w, y: h * r(0, .35), vy: -r(6, 20), s: r(2, 4.5), grow: 3, life: r(.4, .8), wait: r(.15, M + .8), color: 'rgba(214,255,140,.85)', a: .9});
    hideAt(c, base, M);
    for (i = 0; i < n; i++) {                            // строка стекает: полосы оседают и вытягиваются вниз, от места попадания к краям
      var q = c.piece([[i * sw - .5, -3], [(i + 1) * sw + .5, -3], [(i + 1) * sw + .5, h + 3], [i * sw - .5, h + 3]]), cx = (i + .5) * sw, del = M + Math.abs(cx - x) / w * .9 + r(0, .12), dy = h * r(1.3, 2.4);
      q._crumbed = true;                                 // без сухой крошки: тут стекает жидкость
      showAt(c, q, M); maskHoles(q, hs.map(function (hh) { return [hh[0], hh[1], R]; })); q.firstElementChild.style.filter = tint;
      q.style.transformOrigin = cx.toFixed(1) + 'px 0px';
      c.anim(q, [{transform: 'none', opacity: 1}, {transform: 'translateY(' + (dy * .25).toFixed(0) + 'px) scaleY(1.15)', opacity: 1, offset: .4}, {transform: 'translateY(' + dy.toFixed(0) + 'px) scaleY(1.7)', opacity: 0}],
        {delay: del, dur: 1.6, ease: 'cubic-bezier(.5,0,.8,.5)'});
      c.add({x: cx + r(-sw * .3, sw * .3), y: h, vy: 40, g: 600, s: r(3, 4.2), life: r(.5, .8), wait: del + r(.3, .7), color: i % 2 ? col : '#7a9e14'});
    }
    c.paint(function (g, t) {                            // лужа под строкой: растёт, пузырится и подсыхает
      var k = Math.min(1, t / 1.2), a = t < 2.4 ? 1 : Math.max(0, 1 - (t - 2.4) / 1.2), rx = w * .46 * eo(k), gr;
      if (rx < 2) return;
      g.save(); g.translate(x, h + 5); g.scale(1, 6 / rx);
      gr = g.createRadialGradient(0, 0, 0, 0, 0, rx); gr.addColorStop(0, 'rgba(168,216,32,' + (.55 * a).toFixed(3) + ')'); gr.addColorStop(.7, 'rgba(120,170,20,' + (.35 * a).toFixed(3) + ')'); gr.addColorStop(1, 'rgba(120,170,20,0)');
      g.fillStyle = gr; g.beginPath(); g.arc(0, 0, rx, 0, 7); g.fill(); g.restore();
    }, {wait: M + .3, life: 3.6});
    for (i = 0; i < 10; i++) c.add({shape: 'smoke', x: r(.15, .85) * w, y: h * .6, vx: r(-8, 8), vy: -r(20, 45), wob: 12, s: r(8, 14), grow: 16, life: r(1.4, 2.2), wait: M + r(0, 1.4), rgb: '205,240,170', a: .26});
  };

  var NOTES = {
    holes: 'три заряда по дуге пробивают сквозные дыры с горящим краем, строка ломается по трещинам между ними',
    explode: 'бусина огня влетает и вспыхивает клубящимся шаром, куски строки разлетаются и чернеют, остаётся копоть',
    blast: 'по строке бежит волна, как по натянутой коже, второй раскат рвёт её на полосы',
    crater: 'метеориты падают один за другим, от воронок идут тлеющие трещины, строка проседает и обваливается',
    cut: 'полумесяц клинка вдоль всей строки, миг тлеет шов, верхняя половина съезжает по разрезу',
    ash: 'строка загорается в месте удара, кромка горения бежит в обе стороны, пепел вверх, на полу угли',
    shatter: 'иней ветвится от удара, строка бледнеет, трескается и разлетается льдом, у пола холодный пар',
    radiate: 'столп света, свет сочится сквозь трещины, строка светлыми осколками возносится',
    wither: 'чёрные жилы, строка пересыхает и осыпается прахом, бледная душа уходит вверх',
    melt: 'брызги прожигают дыры, строка стекает полосами вниз, внизу пузырится лужа'
  };
  Object.keys(NOTES).forEach(function (k) { NOTE[k] = NOTES[k]; });
})();
