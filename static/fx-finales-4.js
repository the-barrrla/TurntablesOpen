/* Финалы добивания, перерисованные вслед за когтями, скимитаром и дробовиком (23.12.2026): набор приёмов FX.FINKIT и оружие.
   Подключается после fx-finales-3.js; виды урона — fx-finales-5.js, заклинания, окружение и дыхание — fx-finales-6.js.
   Кирпичики обычных ударов (static/fx-strike.js, DMG.k) здесь те же: kit(c) добавляет их финалу, поэтому удар и добивание говорят на одном языке.
   Как устроена сцена: крупная лепная форма удара — рана светится на строке — миг тишины — строку рвёт на куски цветного стекла с горячими
   краями, они взлетают, висят и падают — в воздухе цветная пыль. Оружие не рисуем (выбор Мастера 21.12.2026), снаряды видно.
     cut     — клинок: огромный полумесяц вдоль строки, верх съезжает по шву; двуручный — наискось надвое; метательный кинжал — строка
               переворачивается страницами; пылающий клинок — шов горит, куски тлеют
     chop    — топоры: клин света врубается сверху, трещина бежит по волокну, полено разлетается щепой (алебарда — наискось)
     strips  — кнут: три петли света со звездой на конце, строка распускается лентами
     pierce  — кинжал: сквозная рана, свет из неё, строка переламывается; рапира — три укола, связанные нитями; шипы — клинки света снизу;
               жало — жилы яда; пистолет, мушкет, очередь — три разных выстрела
     impale  — копьё: строку нанизывает и уносит; трезубец — четыре полосы; стрела — строка повисает на ней, как вывеска; длинный лук — рвёт вдоль;
               болты — строку вышибает на куски
     rubble  — кирка, кистень, праща, «Землетрясение»: каменные глыбы со светящимися трещинами
     squash  — дробящее: воздух бьёт столбом, строка плющится; тяжёлое — воронка с горящими трещинами
     launch  — кулак, ногой, головой, щитом, «Волна грома»: строка сгибается от удара и улетает — каждый раз по-своему
     claws   — одна лапа: четыре длинных изогнутых разреза, строка расползается лентами */
(function () {
  'use strict';
  var FX = window.FX;
  if (!FX || !FX.finish || !FX.h || !FX.FINALS_NEXT || !FX.FINALS || !FX.DMG || !FX.DMG.k) return;
  var H = FX.h, N = FX.FINALS_NEXT, DMG = FX.DMG, DK = DMG.k, C = DMG.C, M = DMG.math, r = M.r, pick = M.pick, cl = M.cl, eo = M.eo, ei = M.ei, rgba = M.rgba, TAU = Math.PI * 2;
  var STONE = ['#efe2c6', '#b8a684', '#6f624e'], WOOD = ['#f0d2a0', '#b98a58', '#6e4c2c'], STEEL = ['#ffffff', '#cfdcf2', '#7f94bd'], GOLD = ['#fff6dc', '#ffce7a', '#b97a2a'], BLOOD = ['#d8323a', '#a01820', '#6a0d14'];
  function S(s) { return H.ms(s * 1000); }
  function sgn() { return Math.random() < .5 ? -1 : 1; }
  function eio(t) { t = cl(t); return t < .5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2; }
  function showAt(c, n, t) { if (t <= 0) return; n.style.visibility = 'hidden'; c.later(t, function () { n.style.visibility = 'visible'; }); }
  function many(c, k, lo, hi) { return Math.max(lo || 3, Math.min(hi || 8, Math.round(c.w / c.h * (k || .55)))); }      // длинная строка — больше кусков
  function hideAt(c, n, t) { c.later(t, function () { n.style.visibility = 'hidden'; }); }
  function polyCss(p) { return 'polygon(' + p.map(function (q) { return q[0].toFixed(1) + 'px ' + q[1].toFixed(1) + 'px'; }).join(',') + ')'; }
  function tween(c, sec, delay, fn) {
    var t0 = null, total = S(sec), wait = S(delay);
    function frame(now) { if (t0 === null) t0 = now + wait; var p = cl((now - t0) / total); if (now >= t0) fn(p); if (p < 1) c.raf.push(requestAnimationFrame(frame)); }
    c.raf.push(requestAnimationFrame(frame));
  }

  /* ---------- набор приёмов ---------- */
  // финал получает кирпичики обычных ударов; мера u — от высоты строки, но не больше пятой части ширины (на телефоне строка высокая и узкая)
  // капли: лепная слеза летит острым хвостом назад, у неё тёмный край и блик; вблизи и на телевизоре это жидкость, а не лепестки
  function drops(x, y, n, o) {
    o = o || {}; var c = this, u = c.u, k = 1.6, g0 = o.g == null ? u * 12 : o.g, cols = o.cols || ['#c0262d', '#a01820', '#e04038'], P = [], i, a, v, end = 0;
    for (i = 0; i < n; i++) { a = o.a == null ? r(0, TAU) : o.a + r(-1, 1) * (o.s == null ? .6 : o.s); v = (o.v || u * 5) * r(.3, 1); var q = [x + r(-1, 1) * (o.sx || u * .05), y + r(-1, 1) * u * .05, Math.cos(a) * v, Math.sin(a) * v - u * .6, r(0, o.jit || .03), (o.life || .85) * r(.6, 1.2), Math.max(1.6, (o.size || u * .1) * r(.4, 1) * .62), pick(cols)]; q.push(mix(q[7], '#000000', .5), mix(q[7], '#ffffff', .7)); P.push(q); end = Math.max(end, q[4] + q[5]); }
    c.paint(function (g, s) {
      P.forEach(function (p) {
        var t = s - p[4], z = t / p[5], e, d, vx, vy, R, L; if (t <= 0 || z >= 1) return; d = Math.exp(-k * t); e = (1 - d) / k; vx = p[2] * d; vy = p[3] * d + g0 * e; R = p[6]; L = R * (1.5 + Math.min(2.6, Math.hypot(vx, vy) / u * .22));
        g.save(); g.translate(p[0] + p[2] * e, p[1] + p[3] * e + g0 / k * (t - e)); g.rotate(Math.atan2(vy, vx)); g.globalAlpha = z > .7 ? (1 - z) / .3 : 1;
        [[1, p[8], 0], [.78, p[7], R * .08]].forEach(function (b) { var q = R * b[0]; g.fillStyle = b[1]; g.beginPath(); g.moveTo(-L * b[0], 0); g.bezierCurveTo(-q * .5, -q * .25, -q * .3, -q, q * .2 + b[2], -q); g.bezierCurveTo(q * 1.25, -q, q * 1.25, q, q * .2 + b[2], q); g.bezierCurveTo(-q * .3, q, -q * .5, q * .25, -L * b[0], 0); g.fill(); });
        g.fillStyle = p[9]; g.globalAlpha *= .85; g.beginPath(); g.ellipse(R * .3, -R * .34, R * .32, R * .16, 0, 0, 7); g.fill(); g.restore();
      });
    }, {wait: o.t || 0, life: end});
  }
  function motes(n, o) { o = o || {}; dust(this, n, o.cols || C.radiant, {t: o.t, x: o.x, sx: o.sx || 20, y: o.y, jit: o.jit, g: -this.u * .9 * (o.v || 1)}); }      // пылинки плывут вверх
  function kit(c) {
    if (c.kitted) return c;
    Object.keys(DK).forEach(function (n) { if (n !== 'add' && c[n] === undefined) c[n] = DK[n]; });
    c.sparks = sparks; c.drops = drops; c.motes = motes; c.kitted = true; c.t0 = 0; c.rad = 0; c.pale = FX.finPale(c); c.u = Math.min(c.h * 1.2, c.w * .2); c.dir = sgn(); c.x = c.w * r(.42, .58); c.y = c.h * .5;
    return c;
  }
  // куски строки: заготавливаются по одному, пока идёт удар (слабый телефон не замирает на первом кадре), видны с мига at
  function parts(c, polys, at, fn) {
    var born = performance.now(), step = Math.min(.03, Math.max(0, at - .22) / polys.length);
    polys.forEach(function (p, i) {
      function go() { var left = Math.max(0, at - (performance.now() - born) / S(1)), q = c.piece(p); q._crumbed = true; q._poly = p; showAt(c, q, left); fn(q, q._c, i, left, p); }
      if (at > .3) c.later(.1 + i * step, go); else go();
    });
  }
  // мягкое пятно света: рисунок один на цвет, ставится сколько угодно раз — края без колец и ступенек
  var DOTS = {};
  function dot(col) {
    if (DOTS[col]) return DOTS[col];
    var v = document.createElement('canvas'), g, q; v.width = v.height = 64; g = v.getContext('2d'); q = g.createRadialGradient(32, 32, 0, 32, 32, 32);
    [[0, 1], [.12, .8], [.3, .42], [.55, .14], [.8, .03], [1, 0]].forEach(function (z) { q.addColorStop(z[0], rgba(col, z[1])); }); g.fillStyle = q; g.fillRect(0, 0, 64, 64);
    return (DOTS[col] = v);
  }
  function glow(g, x, y, R, col, al, ry) { if (!(al > 0) || !(R > 0)) return; var was = g.globalAlpha; ry = R * (ry || 1); g.globalAlpha = Math.min(1, al); g.drawImage(dot(col), x - R, y - ry, R * 2, ry * 2); g.globalAlpha = was; }
  // свет из раны: клинья расходятся и тают к концу, медленно поворачиваются; rise — разгорается до самой развязки
  function shine(c, x, y, R, col, t, life, n, rise) {
    var L = [], i; n = n || 11; for (i = 0; i < n; i++) L.push([i / n * TAU + r(-.22, .22), r(.4, 1), r(.03, .08), r(-.16, .22)]);
    c.paint(function (g, s) {
      var k = s / life, a = Math.min(1, k * 5) * (rise ? 1 : 1 - k) * (c.pale ? .55 : 1), z = rise ? .3 + .7 * k * k : .7 + .3 * eo(k * 2);
      L.forEach(function (p) {
        var b = p[0] + s * p[3], l = R * p[1] * z * (.92 + .08 * Math.sin(s * 22 + p[0] * 9)), G = g.createLinearGradient(x, y, x + Math.cos(b) * l, y + Math.sin(b) * l);
        G.addColorStop(0, rgba(c.pale ? col[0] : col[1], .85 * a)); G.addColorStop(.35, rgba(col[0], .38 * a)); G.addColorStop(1, rgba(col[0], 0)); g.fillStyle = G;
        g.beginPath(); g.moveTo(x, y); g.lineTo(x + Math.cos(b - p[2]) * l, y + Math.sin(b - p[2]) * l); g.lineTo(x + Math.cos(b + p[2]) * l, y + Math.sin(b + p[2]) * l); g.closePath(); g.fill();
      });
      glow(g, x, y, R * .6 * z, col[0], .7 * a);
    }, {wait: t, life: life, add: !c.pale});
  }
  // цветное стекло поверх куска: у строки таблицы нет своего фона, без него в воздухе летят одни буквы
  function glaze(c, q, at, css, dur) {
    var d = document.createElement('div'), p = q._poly, x = 0, y = 0, W = '100%', H1 = '100%';
    if (p) { var xs = p.map(function (z) { return z[0]; }), ys = p.map(function (z) { return z[1]; }); x = Math.min.apply(null, xs).toFixed(1) + 'px'; y = Math.min.apply(null, ys).toFixed(1) + 'px'; W = (Math.max.apply(null, xs) - parseFloat(x)).toFixed(1) + 'px'; H1 = (Math.max.apply(null, ys) - parseFloat(y)).toFixed(1) + 'px'; }
    d.style.cssText = 'position:absolute;left:' + x + ';top:' + y + ';width:' + W + ';height:' + H1 + ';opacity:0;background:' + css; q.appendChild(d); c.anim(d, [{opacity: 0}, {opacity: 1}], {delay: at, dur: dur || .12}); return q;
  }
  function glass(c, a, b, k) {                       // стекло двух цветов под случайным углом, поперёк — блик; k — плотность
    k = (k || 1) * (c.pale ? .8 : 1);
    var g1 = (r(80, 130) + (Math.random() < .5 ? 180 : 0)).toFixed(0), z = r(18, 58);
    return 'linear-gradient(' + r(100, 126).toFixed(0) + 'deg,transparent ' + (z - 12).toFixed(0) + '%,' + rgba('#ffffff', .34 * k) + ' ' + z.toFixed(0) + '%,' + rgba('#ffffff', .08 * k) + ' ' + (z + 3).toFixed(0) + '%,transparent ' + (z + 22).toFixed(0) + '%),' +
      'linear-gradient(' + g1 + 'deg,' + rgba(a, .6 * k) + ',' + rgba(b, .44 * k) + ' 58%,' + rgba(a, .46 * k) + ')';
  }
  // горячие края куска: по линиям разлома (не по кромке самой строки) идёт полоса света и остывает в полёте
  function rims(c, q, poly, col, th, at, life) {
    var i, w = c.w, h = c.h, box = null;
    function edge(a, b) { return (a[0] < 1 && b[0] < 1) || (a[0] > w - 1 && b[0] > w - 1) || (a[1] < 1 && b[1] < 1) || (a[1] > h - 1 && b[1] > h - 1); }
    for (i = 0; i < poly.length; i++) {
      var a = poly[i], b = poly[(i + 1) % poly.length], L = Math.hypot(b[0] - a[0], b[1] - a[1]);
      if (L < 3 || edge(a, b)) continue;
      if (!box) { box = document.createElement('div'); box.style.cssText = 'position:absolute;inset:0;opacity:0'; q.appendChild(box); }
      var d = document.createElement('div');
      d.style.cssText = 'position:absolute;left:' + a[0].toFixed(1) + 'px;top:' + (a[1] - th).toFixed(1) + 'px;width:' + L.toFixed(1) + 'px;height:' + (th * 2).toFixed(1) + 'px;transform-origin:0 50%;transform:rotate(' + Math.atan2(b[1] - a[1], b[0] - a[0]).toFixed(3) +
        'rad);background:linear-gradient(' + rgba(col, 0) + ',' + rgba(col, .55) + ' 34%,' + (c.pale ? col : '#fff') + ' 50%,' + rgba(col, .55) + ' 66%,' + rgba(col, 0) + ')';
      box.appendChild(d);
    }
    if (box) c.anim(box, [{opacity: 0}, {opacity: 1, offset: .04}, {opacity: .85, offset: .4}, {opacity: 0}], {delay: at, dur: life || 1.1, ease: 'linear'});
    return q;
  }
  function T3(x, y, a, b, s) { return 'translate(' + x.toFixed(1) + 'px,' + y.toFixed(1) + 'px) perspective(420px) rotate(' + a.toFixed(1) + 'deg) rotateX(' + b.toFixed(0) + 'deg) scale(' + (s == null ? 1 : s) + ')'; }
  // полёт куска: рывок — висит в воздухе — падает, переворачиваясь; o: dx, up, rot, flip, drop, late, dur, rise (доля на взлёт), hang
  function fly(c, q, at, o) {
    var dx = o.dx || 0, up = o.up || 0, rot = o.rot == null ? r(18, 46) * (dx < 0 ? -1 : 1) : o.rot, flip = o.flip == null ? r(110, 300) * sgn() : o.flip, drop = o.drop == null ? c.u * r(2.6, 3.7) : o.drop, a = o.rise || .2, b = a + (o.hang == null ? .22 : o.hang);
    c.anim(q, [{transform: T3(0, 0, 0, 0), opacity: 1, easing: 'cubic-bezier(.08,.85,.3,1)'}, {transform: T3(dx * .86, -up, rot * .3, flip * .1), opacity: 1, offset: a, easing: 'linear'},
      {transform: T3(dx, -up + c.u * .06, rot * .42, flip * .17), opacity: 1, offset: b, easing: 'cubic-bezier(.5,0,.85,.55)'}, {transform: T3(dx * 1.2 + r(-.3, .3) * c.u, drop, rot, flip, o.s1), opacity: 0}],
    {delay: at + (o.late || 0), dur: o.dur || r(1.9, 2.3), ease: 'linear'});
    return q;
  }
  // тонущий кусок: проседает, срывается и тяжело падает, без взлёта
  function fall(c, q, at, o) {
    o = o || {};
    var dx = o.dx || 0, rot = o.rot == null ? r(8, 26) * (dx < 0 ? -1 : 1) : o.rot;
    c.anim(q, [{transform: T3(0, 0, 0, 0), opacity: 1, easing: 'cubic-bezier(.3,0,.6,1)'}, {transform: T3(dx * .15, c.u * .08, rot * .12, 0), opacity: 1, offset: o.hold || .16, easing: 'cubic-bezier(.55,0,.9,.6)'}, {transform: T3(dx, o.drop || c.u * r(2.4, 3.3), rot, o.flip || 0), opacity: 0}],
      {delay: at + (o.late || 0), dur: o.dur || r(1.4, 1.8), ease: 'linear'});
    return q;
  }
  // лента света: от прозрачного хвоста к яркой голове
  function trail(g, pts, w, col, al) {
    var n = pts.length - 1, a = pts[0], b = pts[n], up = [], dn = [], G, i;
    if (n < 1 || Math.hypot(b[0] - a[0], b[1] - a[1]) < 1) return;
    G = g.createLinearGradient(a[0], a[1], b[0], b[1]); G.addColorStop(0, rgba(col, 0)); G.addColorStop(1, rgba(col, al));
    for (i = 0; i <= n; i++) { var q = pts[Math.min(n, i + 1)], z = pts[Math.max(0, i - 1)], dx = q[0] - z[0], dy = q[1] - z[1], l = Math.hypot(dx, dy) || 1, m = w / 2 * Math.pow(i / n, .8) * Math.min(1, (1 - i / n) * 7); up.push([pts[i][0] - dy / l * m, pts[i][1] + dx / l * m]); dn.unshift([pts[i][0] + dy / l * m, pts[i][1] - dx / l * m]); }
    g.fillStyle = G; g.beginPath(); up.concat(dn).forEach(function (p, j) { g[j ? 'lineTo' : 'moveTo'](p[0], p[1]); }); g.closePath(); g.fill();
  }
  function bez(p, u) { var v = 1 - u; return [v * v * p[0] + 2 * v * u * p[2] + u * u * p[4], v * v * p[1] + 2 * v * u * p[3] + u * u * p[5]]; }
  function curve(p, n) { var o = [], i; for (i = 0; i <= n; i++) o.push(bez(p, i / n)); return o; }
  function line(a, b, n, jag) { var o = [], i, L = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1, nx = -(b[1] - a[1]) / L, ny = (b[0] - a[0]) / L; for (i = 0; i <= n; i++) { var k = i / n, j = i && i < n ? r(-1, 1) * (jag || 0) : 0; o.push([a[0] + (b[0] - a[0]) * k + nx * j, a[1] + (b[1] - a[1]) * k + ny * j]); } return o; }
  // шов: раскалённая рана вдоль любой линии — прочерчивается, остывает до своего цвета, перед развязкой пульсирует и вспыхивает
  // o: w — толщина, col, dark (светлая тема), dur, cool, beat, core — цвет середины, even — ровная толщина
  function seam(c, pts, t0, end, o) {
    var n = pts.length - 1, life = end - t0, col = c.pale ? o.dark || o.col : o.col, dur = o.dur || .1, rough = pts.map(function () { return r(.8, 1.2); }), nr = pts.map(function (p, i) { var a = pts[Math.max(0, i - 1)], b = pts[Math.min(n, i + 1)], l = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1; return [-(b[1] - a[1]) / l, (b[0] - a[0]) / l]; });
    c.paint(function (g, t) {
      var e = n * eo(t / dur), hot = Math.max(0, 1 - t / (o.cool || .4)), left = life - t, beat = o.beat && left < o.beat ? .74 + .26 * Math.sin((o.beat - left) * 34) : 1, wd = o.w * (.55 + .7 * hot) * (o.beat && left < .1 ? 1 + (1 - left / .1) * 1.6 : 1), last = Math.ceil(e), P = [];
      if (e <= .01) return;
      for (var i = 0; i <= last; i++) { if (i <= e) P.push([pts[i][0], pts[i][1], i]); else { var f = e - (i - 1); P.push([pts[i - 1][0] + (pts[i][0] - pts[i - 1][0]) * f, pts[i - 1][1] + (pts[i][1] - pts[i - 1][1]) * f, i]); } }
      function leaf(k) {
        g.beginPath();
        P.forEach(function (p, j) { var q = p[2] / n, m = wd * k * (k < 2.5 ? rough[p[2]] : 1) * (o.even ? Math.min(1, q * 8, (1 - q) * 8 + .1) : Math.pow(Math.sin(Math.PI * cl(.04 + .92 * q)), .7)) / 2; if (e < n && j === P.length - 1) m = 0; p[3] = m; g[j ? 'lineTo' : 'moveTo'](p[0] + nr[p[2]][0] * m, p[1] + nr[p[2]][1] * m); });
        for (var j = P.length - 1; j >= 0; j--) g.lineTo(P[j][0] - nr[P[j][2]][0] * P[j][3], P[j][1] - nr[P[j][2]][1] * P[j][3]);
        g.closePath(); g.fill();
      }
      g.fillStyle = col; [[11, .05], [8, .07], [5.6, .1], [3.8, .16], [2.5, .3], [1.5, .95]].forEach(function (z) { g.globalAlpha = z[1] * beat; leaf(z[0]); });
      g.fillStyle = c.pale ? o.pit || '#2a0c0c' : o.core || '#fffaf0'; g.globalAlpha = (.5 + .5 * hot) * beat; leaf(.7);
    }, {wait: t0, life: life, add: !c.pale});
  }
  // свет вырывается из шва: сияние вдоль линии и веер тонких лучей в обе стороны
  function sheet(c, pts, t, life, col, R) {
    var n = pts.length - 1, len = 0, L = [], i, rays = [], st = []; for (i = 0; i < n; i++) { L.push(Math.hypot(pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1])); len += L[i]; }
    for (i = 0; i < Math.min(54, Math.max(16, Math.round(len / R * 7))); i++) { var at = r(0, len), j = 0; while (j < n - 1 && at > L[j]) at -= L[j++]; var A = pts[j], B = pts[j + 1], q = at / (L[j] || 1), a = Math.atan2(B[1] - A[1], B[0] - A[0]) + (i % 2 ? 1 : -1) * Math.PI / 2 + r(-.42, .42); rays.push([A[0] + (B[0] - A[0]) * q, A[1] + (B[1] - A[1]) * q, Math.cos(a), Math.sin(a), r(.3, 1.2), r(.02, .085)]); }
    var gap = Math.max(R * .42, len / 60), at0 = 0; pts.forEach(function (p, j) { if (j === n) return; while (at0 <= L[j]) { var q = at0 / (L[j] || 1); st.push([p[0] + (pts[j + 1][0] - p[0]) * q, p[1] + (pts[j + 1][1] - p[1]) * q]); at0 += gap; } at0 -= L[j]; });
    c.paint(function (g, s) {
      var k = s / life, a = Math.pow(1 - k, 1.6) * (c.pale ? .6 : 1), q = R * (.45 + .55 * eo(k * 1.6)); g.lineJoin = 'round'; st.forEach(function (p) { glow(g, p[0], p[1], q * 1.25, col[0], .42 * a); });
      [[.16, .3], [.07, .9]].forEach(function (z, i) { g.strokeStyle = rgba(i && !c.pale ? col[1] : col[0], z[1] * a); g.lineWidth = q * z[0]; g.beginPath(); pts.forEach(function (p, j) { g[j ? 'lineTo' : 'moveTo'](p[0], p[1]); }); g.stroke(); });
      rays.forEach(function (p) { var l = q * p[4], w = R * p[5] * (1 - k * .6), X = p[0] + p[2] * l, Y = p[1] + p[3] * l, G = g.createLinearGradient(p[0], p[1], X, Y); G.addColorStop(0, rgba(c.pale ? col[0] : col[1], .8 * a)); G.addColorStop(.35, rgba(col[0], .4 * a)); G.addColorStop(1, rgba(col[0], 0)); g.fillStyle = G; g.beginPath(); g.moveTo(p[0] - p[3] * w, p[1] + p[2] * w); g.lineTo(X, Y); g.lineTo(p[0] + p[3] * w, p[1] - p[2] * w); g.closePath(); g.fill(); });
    }, {wait: t, life: life, add: !c.pale});
  }
  // искры: тонкие штрихи по ходу полёта, чем быстрее — тем длиннее; o: v, a, s, g, col, life, size, t, k
  function sparks(x, y, n, o) {
    o = o || {}; var c = this, P = [], i, max = 0, col = o.col || C.steel, dark = c.pale ? '#5a4a3a' : null, K = o.k || 3.4, G = o.g == null ? c.u * 9 : o.g;
    for (i = 0; i < n; i++) { var a = o.a == null ? r(0, TAU) : o.a + r(-1, 1) * (o.s == null ? .5 : o.s), v = (o.v || c.u * 8) * r(.25, 1.15), life = (o.life || .6) * r(.6, 1.25); max = Math.max(max, life); P.push([x + r(-1, 1) * (o.sx || 0), y + r(-1, 1) * (o.sy || 0), Math.cos(a) * v, Math.sin(a) * v, life, (o.size || c.u * .032) * r(.6, 1.25)]); }
    c.paint(function (g, t) {
      P.forEach(function (p, i) {
        var k = t / p[4]; if (k >= 1) return;
        var e = Math.exp(-K * t), X = p[0] + p[2] * (1 - e) / K, Y = p[1] + p[3] * (1 - e) / K + G * t * t / 2, vx = p[2] * e, vy = p[3] * e + G * t, sp = Math.hypot(vx, vy) || 1, l = Math.max(p[5] * 1.6, Math.min(c.u * 1.1, sp * .05)) * (1 - k * .4), w = p[5] * (1 - k * k) * .5, ux = vx / sp, uy = vy / sp;
        function dash(m, z) { g.beginPath(); g.moveTo(X - ux * l * z, Y - uy * l * z); g.lineTo(X - uy * w * m, Y + ux * w * m); g.lineTo(X + ux * w * m * 1.6, Y + uy * w * m * 1.6); g.lineTo(X + uy * w * m, Y - ux * w * m); g.closePath(); g.fill(); }
        g.fillStyle = col[0]; g.globalAlpha = .3 * (1 - k * k); dash(3, 1.1); g.fillStyle = dark || (i % 3 ? col[1] : col[0]); g.globalAlpha = 1 - k * k * k; dash(1.1, .9);
      });
    }, {wait: o.t || 0, life: max, add: !c.pale});
  }
  // гранёные обломки: неровные многоугольники из светлой и тёмной грани кувыркаются в воздухе; long — щепа
  // o: cols [свет, середина, тень], size, v, a, s (разброс угла), g, life, t, long, glow — подсветка краёв, sx, sy — откуда
  function facets(c, x, y, n, o) {
    var P = [], i, j, cols = o.cols || STONE, max = 0, t = o.t || 0;
    for (i = 0; i < n; i++) {
      var a = o.a == null ? r(0, TAU) : o.a + r(-1, 1) * (o.s == null ? .6 : o.s), v = (o.v || c.u * 7) * r(.35, 1), m = 4 + Math.floor(r(0, 2.4)), pts = [], sz = (o.size || c.u * .12) * r(.45, 1.15), life = (o.life || 1.3) * r(.7, 1.15);
      for (j = 0; j < m; j++) { var q = (j + r(-.28, .28)) / m * TAU, R = sz * r(.6, 1); pts.push([Math.cos(q) * R * (o.long || 1), Math.sin(q) * R / (o.long ? 1.7 : 1)]); }
      P.push({x: x + r(-1, 1) * (o.sx || 0), y: y + r(-1, 1) * (o.sy || 0), vx: Math.cos(a) * v, vy: Math.sin(a) * v - (o.up || 0), k: o.k || 1.6, p: pts, sp: r(-9, 9), a0: r(0, 6), tp: r(4, 12), t0: r(0, o.jit || 0), life: life, c: i % 3 === 0 ? 1 : 0}); max = Math.max(max, life + (o.jit || 0));
    }
    c.paint(function (g, s) {
      P.forEach(function (p) {
        var t = s - p.t0, k = t / p.life, e, X, Y, f, al;
        if (t <= 0 || k >= 1) return;
        e = (1 - Math.exp(-p.k * t)) / p.k; X = p.x + p.vx * e; Y = p.y + p.vy * e + (o.g == null ? c.u * 14 : o.g) * t * t / 2; f = Math.cos(p.a0 + t * p.tp); al = k > .7 ? (1 - k) / .3 : 1;
        g.save(); g.translate(X, Y); g.rotate(p.a0 + t * p.sp); g.scale(1, .35 + .65 * Math.abs(f)); g.globalAlpha = al * (o.al || 1);
        function shape(from, to) { g.beginPath(); g.moveTo(0, 0); for (var z = from; z <= to; z++) { var q = p.p[z % p.p.length]; g.lineTo(q[0], q[1]); } g.closePath(); g.fill(); }
        var half = Math.ceil(p.p.length / 2);
        if (o.glow) { g.fillStyle = o.glow; g.globalAlpha = al * .35 * Math.max(0, 1 - t / (o.cool || .7)); g.save(); g.scale(1.5, 1.5); shape(0, p.p.length); g.restore(); g.globalAlpha = al * (o.al || 1); }
        g.fillStyle = cols[f > 0 ? 1 : 2]; shape(0, half); g.fillStyle = cols[f > 0 ? p.c : 1]; shape(half, p.p.length);
        g.restore();
      });
    }, {wait: t, life: max, add: !!o.add && !c.pale});
  }
  // клетки разлома вокруг семян (диаграмма Вороного): куски, трещины и светящиеся края строятся по одним и тем же линиям
  function cells(c, seeds) {
    function clip(poly, m, n) { var o = [], i; for (i = 0; i < poly.length; i++) { var p = poly[i], q = poly[(i + 1) % poly.length], a = (p[0] - m[0]) * n[0] + (p[1] - m[1]) * n[1], b = (q[0] - m[0]) * n[0] + (q[1] - m[1]) * n[1]; if (a <= 0) o.push(p); if ((a < 0 && b > 0) || (a > 0 && b < 0)) { var t = a / (a - b); o.push([p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t]); } } return o; }
    return seeds.map(function (s, i) { var poly = c.rect(); seeds.forEach(function (z, j) { if (i !== j && poly.length > 2) poly = clip(poly, [(s[0] + z[0]) / 2, (s[1] + z[1]) / 2], [z[0] - s[0], z[1] - s[1]]); }); return poly; }).filter(function (p) { return p.length > 2; });
  }
  // семена: гуще у точки удара, к краям строки куски крупнее
  function seeds(c, x, n, dense) {
    var o = [], i, k, w = c.w, h = c.h, narrow = w < 520; if (narrow) n = Math.round(n * .7);
    for (i = 0; i < n; i++) { k = (i + .5) / n * 2 - 1; k = (k < 0 ? -1 : 1) * Math.pow(Math.abs(k), dense || 1.5); o.push([Math.max(4, Math.min(w - 4, x + k * (k < 0 ? x : w - x) + r(-.02, .02) * w)), h * (i % 2 ? r(.62, .95) : r(.05, .38))]); }
    return o;
  }
  // трещины по линиям разлома: бегут от точки удара, светятся изнутри, перед развязкой пульсируют
  function veins(c, polys, x, y, t0, end, o) {
    var seen = {}, E = [], w = c.w, h = c.h, life = end - t0, run = o.run || .3, far = 1, col = c.pale ? o.dark || o.col : o.col;
    function key(p) { return p[0].toFixed(0) + ',' + p[1].toFixed(0); }
    polys.forEach(function (p) { p.forEach(function (a, i) { var b = p[(i + 1) % p.length], z = [key(a), key(b)].sort().join('|');
      if (seen[z] || (a[0] < 1 && b[0] < 1) || (a[0] > w - 1 && b[0] > w - 1) || (a[1] < 1 && b[1] < 1) || (a[1] > h - 1 && b[1] > h - 1)) return;
      seen[z] = 1; var da = Math.abs(a[0] - x) + Math.abs(a[1] - y), db = Math.abs(b[0] - x) + Math.abs(b[1] - y); var A = da < db ? a : b, B = da < db ? b : a, L = Math.hypot(B[0] - A[0], B[1] - A[1]) || 1, m = Math.max(2, Math.round(L / (c.u * .27))), nx = -(B[1] - A[1]) / L, ny = (B[0] - A[0]) / L, P = [A], T2 = [], j, q; far = Math.max(far, da, db);
      for (j = 1; j < m; j++) { q = r(.012, .055) * c.u * (j % 2 ? 1 : -1); P.push([A[0] + (B[0] - A[0]) * j / m + nx * q, A[1] + (B[1] - A[1]) * j / m + ny * q]); if (Math.random() < .2) { var sd = sgn(), le = r(.12, .34) * c.u; T2.push([P[j], [P[j][0] + nx * sd * le + (B[0] - A[0]) / L * le * .7, P[j][1] + ny * sd * le + (B[1] - A[1]) / L * le * .7], j / m]); } }
      P.push(B); E.push([P, T2, Math.min(da, db), Math.max(da, db)]); }); });
    c.paint(function (g, t) {
      var left = life - t, beat = o.beat && left < o.beat ? .7 + .3 * Math.sin((o.beat - left) * 34) : 1, hot = Math.max(0, 1 - t / (o.cool || .6)), front = far * (o.even ? cl(t / run) : eo(t / run)) * 1.02, wd = o.w * (.75 + .5 * hot) * (o.beat && left < .1 ? 1 + (1 - left / .1) * 1.5 : 1);
      g.lineCap = 'round'; g.lineJoin = 'miter';
      [[5, .14, col], [2.2, .36, col], [.95, .95, col], [.45, .6 + .4 * hot, c.pale ? '#24160c' : '#fffdf4']].forEach(function (z) {
        g.strokeStyle = z[2]; g.globalAlpha = z[1] * beat; g.lineWidth = Math.max(.8, wd * z[0]); g.beginPath();
        E.forEach(function (e) { if (front <= e[2]) return; var k = cl((front - e[2]) / Math.max(1, e[3] - e[2])); var P = e[0], q = k * (P.length - 1), j; g.moveTo(P[0][0], P[0][1]); for (j = 1; j <= q; j++) g.lineTo(P[j][0], P[j][1]); if (j < P.length) g.lineTo(P[j - 1][0] + (P[j][0] - P[j - 1][0]) * (q - j + 1), P[j - 1][1] + (P[j][1] - P[j - 1][1]) * (q - j + 1)); });
        g.stroke(); g.lineWidth = Math.max(.6, wd * z[0] * .5); g.beginPath(); E.forEach(function (e) { var k = cl((front - e[2]) / Math.max(1, e[3] - e[2])); if (front > e[2]) e[1].forEach(function (b) { var l = cl((k - b[2]) * 4); if (l > 0) { g.moveTo(b[0][0], b[0][1]); g.lineTo(b[0][0] + (b[1][0] - b[0][0]) * l, b[0][1] + (b[1][1] - b[0][1]) * l); } }); }); g.stroke();
      });
    }, {wait: t0, life: life, add: !c.pale});
  }
  // клинок света: растёт из точки под углом, стоит и тает
  function blade(c, x, y, ang, L, wd, col, t, life, o) {
    o = o || {};
    c.paint(function (g, s) {
      var up = eo(s / (o.dur || .08)), dn = s > life - (o.out || .25) ? cl((life - s) / (o.out || .25)) : 1, l = L * up * (o.keep ? 1 : .6 + .4 * dn), a = dn, z, G;
      g.translate(x, y); g.rotate(ang);
      for (z = 0; z < 3; z++) { var q = [[2.6, .22], [1.25, .7], [.5, 1]][z], b = wd * q[0] * (.5 + .5 * dn), cc = z === 2 ? (c.pale ? '#3a4a6a' : '#ffffff') : col[0]; G = g.createLinearGradient(0, 0, l, 0); G.addColorStop(0, rgba(cc, o.soft ? 0 : q[1] * a)); if (o.soft) G.addColorStop(.3, rgba(cc, q[1] * .75 * a)); G.addColorStop(.6, rgba(cc, q[1] * .8 * a)); G.addColorStop(1, rgba(cc, 0)); g.fillStyle = G; g.beginPath(); g.moveTo(0, -b / 2); g.quadraticCurveTo(l * .55, -b * .42, l, 0); g.quadraticCurveTo(l * .55, b * .42, 0, b / 2); g.closePath(); g.fill(); }
    }, {wait: t, life: life, add: !c.pale});
  }
  // кольцо дыма: бублик расплывается и плывёт
  function smokeRing(c, x, y, R, o) {
    var n = 26, i, life = o.life || 1.4, B = []; for (i = 0; i < n; i++) B.push([i / n * TAU, r(.8, 1.2), r(0, 6)]);
    c.paint(function (g, s) {
      var k = s / life, q = R * (.35 + .9 * eo(k * 1.1)), a = (o.a || .4) * Math.min(1, k * 9) * Math.pow(1 - k, 1.2), px = x + (o.vx || 0) * eo(k), py = y - (o.up || 0) * k;
      B.forEach(function (b) { var X = px + Math.cos(b[0] + k * .5) * q * (o.sx || 1), Y = py + Math.sin(b[0] + k * .5) * q * (o.sy || .8), z = R * (.16 + .34 * k) * b[1], G = g.createRadialGradient(X, Y, 0, X, Y, z); G.addColorStop(0, 'rgba(' + o.rgb + ',' + a.toFixed(3) + ')'); G.addColorStop(1, 'rgba(' + o.rgb + ',0)'); g.fillStyle = G; g.beginPath(); g.arc(X, Y, z, 0, 7); g.fill(); });
    }, {wait: o.t || 0, life: life});
  }
  // клуб дыма или огня картинкой: один раз нарисован, дальше только ставится на место; stops — [где, цвет, плотность], hx, hy — откуда светит
  var PUFF = {};
  function puffImg(key, stops, hx, hy) {
    var m = PUFF[key], g, G; if (m) return m; m = PUFF[key] = document.createElement('canvas'); m.width = m.height = 128; g = m.getContext('2d'); if (!g) return m;
    G = g.createRadialGradient(64 + 64 * hx, 64 + 64 * hy, 0, 64, 64, 64); stops.forEach(function (q) { G.addColorStop(q[0], rgba(q[1], q[2])); }); g.fillStyle = G; g.beginPath(); g.arc(64, 64, 64, 0, 7); g.fill(); return m;
  }
  // светлячок: мягкий шарик света с ярким зерном; картинка одна на цвет, поэтому сотня пылинок рисуется легко и на телевизоре остаётся круглой
  var MOTE = {};
  function mote(col, pale) {
    var k = col + (pale ? 1 : 0), m = MOTE[k], g, G; if (m) return m; m = MOTE[k] = document.createElement('canvas'); m.width = m.height = 64; g = m.getContext('2d'); if (!g) return m;
    G = g.createRadialGradient(32, 32, 0, 32, 32, 32); G.addColorStop(0, rgba(pale ? col : '#ffffff', 1)); G.addColorStop(.14, rgba(pale ? col : mix(col, '#ffffff', .6), .95)); G.addColorStop(.3, rgba(col, .5)); G.addColorStop(.6, rgba(col, .14)); G.addColorStop(1, rgba(col, 0)); g.fillStyle = G; g.fillRect(0, 0, 64, 64); return m;
  }
  // цветная пыль остаётся в воздухе после развязки
  function dust(c, n, cols, o) {
    o = o || {}; var P = [], i, u = c.u, g0 = o.g == null ? u * .8 : o.g, end = 0;
    for (i = 0; i < n; i++) { var q = [o.x == null ? r(.03, .97) * c.w : o.x + r(-1, 1) * (o.sx || u), o.y == null ? c.h * r(-.1, 1.1) : o.y + r(-.3, .3) * u, (o.vx || 0) + r(-1, 1) * u * 1.2, -r(.3, 2.6) * u, r(0, o.jit == null ? .3 : o.jit), r(1.1, 2.3), u * r(.07, .17), mote(pick(cols), c.pale), r(0, 7), i % 5 === 0]; P.push(q); end = Math.max(end, q[4] + q[5]); }
    c.paint(function (g, s) {
      P.forEach(function (p) {
        var t = s - p[4], k = t / p[5], e, x, y, a, z; if (t <= 0 || k >= 1) return; e = (1 - Math.exp(-1.2 * t)) / 1.2; x = p[0] + p[2] * e + Math.sin(t * 2.4 + p[8]) * u * .14; y = p[1] + p[3] * e + g0 * t * t * .3;
        a = Math.min(1, t / .12) * (1 - k * k) * (.72 + .28 * Math.sin(t * 9 + p[8])); z = Math.max(3, p[6] * (1 - .35 * k)); g.globalAlpha = a; g.drawImage(p[7], x - z, y - z, z * 2, z * 2);
        if (p[9]) { z *= 1.9 * (.6 + .4 * Math.sin(t * 7 + p[8])); g.drawImage(p[7], x - z, y - z * .13, z * 2, z * .26); g.drawImage(p[7], x - z * .13, y - z, z * .26, z * 2); }      // каждая пятая искрится крестиком
      });
    }, {wait: o.t || 0, life: end, add: !c.pale});
  }
  function columns(c, n, lean, jag) {                  // столбцы с неровными общими краями
    var w = c.w, h = c.h, E = [], i, k, out = [];
    for (i = 0; i <= n; i++) { var x = w * i / n + (i && i < n ? r(-.2, .2) * w / n : 0), s = i && i < n ? r(-1, 1) * (lean == null ? .35 : lean) * h : 0, e = []; for (k = 0; k <= 4; k++) e.push([Math.max(0, Math.min(w, x + s * (k / 4 - .5) + (i && i < n && k && k < 4 ? r(-1, 1) * (jag == null ? .08 : jag) * h : 0))), h * k / 4]); E.push(e); }
    for (i = 0; i < n; i++) out.push(E[i].concat(E[i + 1].slice().reverse())); return out;
  }
  function own(f, at) { f.impactAt = at; f.rings = false; f.own = true; }                      // удар рисует сама сцена: движок добавляет только рамку, толчок и свет экрана
  function mix(a, b, k) { var p = M.rgb(a).split(','), q = M.rgb(b).split(','); return '#' + p.map(function (v, i) { return ('0' + Math.round(+v + (q[i] - v) * k).toString(16)).slice(-2); }).join(''); }
  // густая жидкость стекает завесой: ровная кромка сверху, потёки разной длины, по нижнему краю — блик; o: len, t, life, col [цвет, свет], n, y
  function curtain(c, o) {
    var n = o.n || many(c, 1.1, 7, 18), D = [], i, m = Math.max(40, Math.round(c.w / 7)); for (i = 0; i < n; i++) D.push([(i + r(.15, .85)) / n * c.w, r(.3, 1), c.w / n * r(.2, .42), r(0, .3)]);
    c.paint(function (g, s) {
      var k = s / o.life, a = (k > .75 ? (1 - k) / .25 : 1) * (o.al || .92), top = o.y || 0, P = [], j, G = g.createLinearGradient(0, top, 0, top + o.len * 1.1), rise = cl(s / .22) * .16;
      for (j = 0; j <= m; j++) { var x = c.w * j / m, y = rise; D.forEach(function (d) { var q = (x - d[0]) / d[2]; if (q > -2.4 && q < 2.4) y += d[1] * Math.pow(cl((s - d[3]) / (o.life * .72)), 1.4) * Math.exp(-q * q * 2.2); }); P.push([x, top + Math.min(1.1, y) * o.len]); }
      G.addColorStop(0, rgba(o.col[0], .5 * a)); G.addColorStop(.5, rgba(o.col[0], .85 * a)); G.addColorStop(1, rgba(o.col[0], a)); g.fillStyle = G; g.beginPath(); g.moveTo(0, top); P.forEach(function (p) { g.lineTo(p[0], p[1]); }); g.lineTo(c.w, top); g.closePath(); g.fill();
      g.lineJoin = 'round'; [[.09, .3], [.035, .85]].forEach(function (z) { g.strokeStyle = rgba(o.col[1], z[1] * a); g.lineWidth = Math.max(1, c.u * z[0]); g.beginPath(); P.forEach(function (p, j) { g[j ? 'lineTo' : 'moveTo'](p[0] - c.u * .03, p[1] - c.u * .06); }); g.stroke(); });
    }, {wait: o.t || 0, life: o.life});
  }
  // дым; копоть на светлой теме реже: иначе чёрное пятно закрывает полсписка
  function smoke(c, n, o) { var soot = c.pale && String(o.rgb).split(',').reduce(function (a, v) { return a + +v; }, 0) < 320; c.puff(o.x == null ? c.w * .5 : o.x, o.y == null ? c.h * .7 : o.y, n, {sx: o.sx || c.w * .3, sy: o.sy || c.h * .3, vx: o.vx, vy: o.vy == null ? -c.u * .4 : o.vy, v: o.v || c.u * 1.4, size: (o.size || .45) * 1.35 * c.u, grow: (o.grow || .8) * 1.5 * c.u, life: o.life || 1.4, rgb: o.rgb, al: (o.al || .3) * (soot ? .36 : c.pale ? 1 : .62), t: o.t, jit: o.jit || .2}); }
  function jolt(c, n, t, x, y, dur) { c.anim(n, [{translate: '0 0'}, {translate: x + 'px ' + y + 'px', offset: .22}, {translate: -x * .4 + 'px ' + -y * .4 + 'px', offset: .55}, {translate: '0 0'}], {delay: t, dur: dur || .26}); }
  function tremble(c, n, T, sec, amp) { c.anim(n, [{translate: -amp + 'px 0'}, {translate: amp + 'px 0'}], {delay: T - sec, dur: .05, iter: Math.round(sec / .05), ease: 'linear'}); }      // дрожит всё время до развязки
  // дырки в куске строки: точки [x, y, r]
  function pierceMask(n, pts) {
    n.style.webkitMaskImage = n.style.maskImage = pts.map(function (p) { return 'radial-gradient(circle at ' + p[0].toFixed(1) + 'px ' + p[1].toFixed(1) + 'px, transparent ' + p[2].toFixed(1) + 'px, #000 ' + (p[2] + 1).toFixed(1) + 'px)'; }).join(',') || 'none';
    n.style.webkitMaskComposite = 'source-in'; n.style.maskComposite = 'intersect';
  }
  FX.FINKIT = {kit: kit, puffImg: puffImg, parts: parts, glaze: glaze, glass: glass, rims: rims, fly: fly, fall: fall, T3: T3, trail: trail, bez: bez, curve: curve, line: line, seam: seam, sheet: sheet, facets: facets, cells: cells, seeds: seeds, veins: veins, blade: blade,
    glow: glow, shine: shine, slam: slam, comet: comet, curtain: curtain, mix: mix, columns: columns, own: own, smokeRing: smokeRing, sparks: sparks, many: many, lengthwise: lengthwise, dust: dust, smoke: smoke, jolt: jolt, tremble: tremble, pierceMask: pierceMask, showAt: showAt, hideAt: hideAt, polyCss: polyCss, tween: tween, eio: eio, sgn: sgn, S: S, STONE: STONE, WOOD: WOOD, STEEL: STEEL, GOLD: GOLD, BLOOD: BLOOD};

  /* ---------- клинки ---------- */
  // строка, разрезанная вдоль линии Y(x): nt кусков сверху, nb снизу
  function lengthwise(c, Y, nt, nb) {
    var w = c.w, h = c.h, out = [];
    function row(n, top) {
      var xs = [0], i, j, sl = [0]; for (i = 1; i < n; i++) { xs.push(w * i / n + r(-.06, .06) * w); sl.push(r(-.5, .5) * h); } xs.push(w); sl.push(0);
      for (i = 0; i < n; i++) { var p = [[xs[i] + sl[i], top ? 0 : h], [xs[i + 1] + sl[i + 1], top ? 0 : h]]; for (j = 6; j >= 0; j--) { var x = xs[i] + (xs[i + 1] - xs[i]) * j / 6; p.push([x, Y(x)]); } p.top = top; out.push(p); }
    }
    row(nt, true); row(nb, false); return out;
  }
  N.cut = function (c, o) {
    kit(c);
    if (o.fold) return pages(c);
    if (o.extra) return cleave(c);
    var w = c.w, h = c.h, u = c.u, d = c.dir, T = .96, hot = !!o.color, col = hot ? C.fire : C.steel, dark = hot ? '#b3400a' : '#46587e', base = c.piece(), pts = [], i;
    function Y(x) { var k = d > 0 ? x / w : 1 - x / w; return h * (.76 - .5 * k) - Math.sin(k * Math.PI) * h * .1; }
    for (i = 0; i <= 18; i++) pts.push([w * (d > 0 ? i : 18 - i) / 18, Y(w * (d > 0 ? i : 18 - i) / 18)]);
    c.sound('fin-cut'); c.hitX = w * .5;
    // взмах: полумесяц через всю строку, за ним — шов
    var A = [d > 0 ? -u * .9 : w + u * .9, h * .5 + u * 1.15], B = [d > 0 ? w + u * 1.1 : -u * 1.1, h * .5 - u * .95];
    c.slash([A[0], A[1], w * .5, 2 * Y(w / 2) - (A[1] + B[1]) / 2, B[0], B[1]], {w: u * .62, dur: .19, col: hot ? ['#ff8a2a', '#fff0c0'] : col, wound: 0, side: -d});
    seam(c, pts, .05, T + .02, {w: u * .085, col: hot ? '#ff7a1a' : '#a9c4ff', dark: dark, dur: .14, beat: .34, cool: .5});
    c.bloom(w * .5, Y(w * .5), u * 1.5, col[0], .08, .32); c.sparks(w * .5, h * .5, 26, {t: .09, v: u * 15, a: d > 0 ? -.35 : Math.PI + .35, s: .9, g: u * 12, col: col});
    for (i = 1; i < 6; i++) c.sparks(w * i / 6, Y(w * i / 6), 5, {t: .04 + .12 * (d > 0 ? i / 6 : 1 - i / 6), v: u * 7, a: -Math.PI / 2, s: 1, g: u * 12, col: col, life: .45});
    c.drops(w * .5, h * .5, 10, {t: .1, v: u * 6, a: d > 0 ? -.6 : -2.5, s: .7, size: u * .09});
    jolt(c, base, .1, d * u * .16, -u * .05);
    if (hot) { c.fire(15, {y: h * .62, h: u * 1.05, t: .12, life: T + .25, round: false, soft: true}); smoke(c, 6, {t: .4, rgb: '70,58,52', al: .3, y: 0}); }
    tremble(c, base, T, .25, 1); hideAt(c, base, T);
    // верх съезжает по шву и взлетает, низ тяжело опадает
    parts(c, lengthwise(c, Y, many(c, .55), many(c, .42)), T, function (q, m, i, at, p) {
      var k = d > 0 ? m[0] / w : 1 - m[0] / w;
      glaze(c, q, at, hot ? glass(c, '#ff9a3c', '#7a2408', 1.15) : glass(c, c.pale ? '#7288b4' : '#dbe7ff', c.pale ? '#4a5c84' : '#5f84d8', 1));
      rims(c, q, p, hot ? '#ff8a2a' : c.pale ? '#5a6f9c' : '#bcd2ff', u * .1, at, hot ? 1.8 : 1.1);
      if (p.top) fly(c, q, at, {dx: d * u * r(.5, 1.3), up: u * (.45 + .75 * k) * r(.8, 1.15), late: k * .13, rot: d * r(8, 30)});
      else fall(c, q, at, {dx: -d * u * r(.1, .5), late: .05 + k * .12, rot: -d * r(4, 16)});
    });
    sheet(c, pts, T - .02, .5, hot ? C.fire : ['#a9c4ff', '#ffffff'], u * 1.7);
    c.later(T, function () {
      c.shakeList(4, .28, 0);
      for (i = 0; i < 9; i++) c.sparks(w * (i + .5) / 9, Y(w * (i + .5) / 9), 4, {v: u * 9, a: -Math.PI / 2, s: 1.2, g: u * 9, col: col, life: .8});
      dust(c, 36, hot ? ['#ffb347', '#ff7a1a', '#ffe0a0'] : c.pale ? ['#6f86b4', '#93a6cc'] : ['#dbe7ff', '#a9c4ff', '#ffffff'], {vx: d * u * .8, g: hot ? -u * .5 : null});
      facets(c, w * .5, h * .5, 16, {sx: w * .42, sy: h * .1, cols: hot ? ['#ffcf8a', '#c2561a', '#4a1a08'] : STEEL, size: u * .085, v: u * 5, a: -Math.PI / 2, s: 1.3});
    });
  };
  // двуручный меч: один страшный удар наискось, строку разносит от раны в обе стороны тяжёлыми плитами
  function cleave(c) {
    var w = c.w, h = c.h, u = c.u, d = c.dir, X = c.x = w * r(.44, .56), T = .96, lean = Math.min(h * 1.5, w * .16), base = c.piece(), i;
    function ln(x, k) { return [[x + d * lean * k, -2], [x - d * lean * k, h + 2]]; }
    var main = ln(X, .5), pts = line([X + d * lean * .62, -h * .12], [X - d * lean * .62, h * 1.12], 10);
    c.sound('fin-cleave'); c.hitX = X;
    c.slash([X + d * u * 3.3, -u * 2.5, X + d * u * 1.5, -u * .2, X - d * u * 2.1, h + u * 1.9], {w: u * 1.05, dur: .17, col: C.steel, wound: 0, side: d});
    seam(c, pts, .08, T + .02, {w: u * .2, col: '#a9c4ff', dark: '#3e5078', dur: .07, beat: .36, cool: .5});
    c.star(X, h * .5, u * 2.1, C.steel, .09, .24); c.bloom(X, h * .5, u * 2, '#cfe0ff', .08, .36);
    c.sparks(X - d * lean * .5, h, 34, {t: .12, v: u * 17, a: -Math.PI / 2 - d * .5, s: .95, g: u * 16}); c.shock(X - d * lean * .5, h, Math.min(w * .42, u * 5), {t: .12, life: .5, ry: .2, col: C.steel, w: u * .16});
    facets(c, X, h * .8, 16, {t: .12, cols: STONE, size: u * .13, v: u * 9, a: -Math.PI / 2, s: 1.1, up: u});
    c.drops(X, h * .5, 16, {t: .1, v: u * 7, a: Math.PI / 2 + d * .8, s: .8, size: u * .1});
    c.later(.1, function () { c.shakeList(6, .3, 0); }); jolt(c, base, .1, -d * u * .12, u * .16);
    tremble(c, base, T, .3, 1.2); hideAt(c, base, T);
    var L = [main]; [-1, 1].forEach(function (s) { var room = s < 0 ? X : w - X; [.16, .42, .72].slice(0, w < 520 ? 2 : 3).forEach(function (q) { L.push(ln(X + s * room * q * r(.9, 1.1), .5 * (1 - q * .7))); }); });
    parts(c, c.cut(L), T, function (q, m, i, at, p) {
      var s = m[0] < X ? -1 : 1, far = Math.abs(m[0] - X) / (s < 0 ? X : w - X);
      glaze(c, q, at, glass(c, c.pale ? '#7288b4' : '#e2ebff', c.pale ? '#3e5078' : '#4f74cc', 1.05)); rims(c, q, p, c.pale ? '#5a6f9c' : '#bcd2ff', u * .13, at, 1.1);
      fly(c, q, at, {dx: s * u * (1.5 - far * .5) * r(.85, 1.2), up: u * (1.35 - far * 1.1) * r(.85, 1.15), late: far * .16, rot: s * r(20, 60) * (1.2 - far), hang: .16});
    });
    sheet(c, pts, T - .02, .55, ['#a9c4ff', '#ffffff'], u * 3.2);
    c.later(T, function () { c.shakeList(7, .4, 0); c.sparks(X, h * .5, 40, {v: u * 15, g: u * 9, life: .8}); facets(c, X, h * .5, 26, {cols: STEEL, size: u * .11, v: u * 9, sy: h * .3}); dust(c, 34, c.pale ? ['#6f86b4', '#93a6cc'] : ['#dbe7ff', '#a9c4ff', '#ffffff']); });
  }
  // метательный кинжал: вертящийся блик проносится вдоль строки, верхние половинки одна за другой переворачиваются, как страницы
  function pages(c) {
    var w = c.w, h = c.h, u = c.u, d = c.dir, T = .96, base = c.piece(), sw = .2, n = many(c, .6, 4, 9), i, y = h * .52;
    function X(t) { return d > 0 ? -u + (w + u * 2) * t / sw : w + u - (w + u * 2) * t / sw; }
    c.sound('fin-fan'); c.hitX = w * .5;
    c.paint(function (g, t) {
      var x = X(t), p = [], j, k;
      for (j = 0; j <= 10; j++) p.push([X(Math.max(0, t - .09 * (1 - j / 10))), y + Math.sin((t - .09 * (1 - j / 10)) * 60) * u * .07]);
      trail(g, p, u * .5, C.steel[0], .5); trail(g, p, u * .16, C.steel[1], .95);
      g.translate(x, y); g.rotate(t * 62 * d);
      for (k = 0; k < 2; k++) { g.rotate(Math.PI); [[1, rgba(C.steel[0], .5), .26], [.92, c.pale ? '#4d5f82' : '#ffffff', .12]].forEach(function (z) { g.fillStyle = z[1]; g.beginPath(); g.moveTo(0, -u * z[2]); g.quadraticCurveTo(u * .5 * z[0], -u * z[2] * .7, u * 1.05 * z[0], 0); g.quadraticCurveTo(u * .5 * z[0], u * z[2] * .25, 0, u * z[2] * .3); g.closePath(); g.fill(); }); }
      var G = g.createRadialGradient(0, 0, 0, 0, 0, u * .8); G.addColorStop(0, rgba('#ffffff', .9)); G.addColorStop(.3, rgba(C.steel[0], .4)); G.addColorStop(1, rgba(C.steel[0], 0)); g.fillStyle = G; g.beginPath(); g.arc(0, 0, u * .8, 0, 7); g.fill();
    }, {life: sw + .02, add: !c.pale});
    seam(c, line([d > 0 ? 0 : w, y], [d > 0 ? w : 0, y], 14), .02, T + .4, {w: u * .07, col: '#a9c4ff', dark: '#46587e', dur: sw, beat: .4, even: true});
    for (i = 0; i < 8; i++) c.sparks(w * (i + .5) / 8, y, 5, {t: sw * (d > 0 ? i + .5 : 7.5 - i) / 8, v: u * 8, a: d > 0 ? -.4 : Math.PI + .4, s: .8, g: u * 9, life: .5});
    hideAt(c, base, T);
    var P = []; for (i = 0; i < n; i++) { var a = w * i / n, b = w * (i + 1) / n; P.push([[a, 0], [b, 0], [b, y], [a, y]], [[a, y], [b, y], [b, h], [a, h]]); }
    parts(c, P, T, function (q, m, i, at, p) {
      var k = (d > 0 ? m[0] / w : 1 - m[0] / w), top = i % 2 === 0, z = at + k * .34;
      if (top) {                                             // страница: поворот вокруг шва, потом её срывает
        glaze(c, q, z, glass(c, c.pale ? '#7288b4' : '#eef3ff', c.pale ? '#46587e' : '#6f92e0', 1.05)); rims(c, q, p, c.pale ? '#5a6f9c' : '#bcd2ff', u * .08, z, 1.3); q.style.transformOrigin = m[0].toFixed(0) + 'px ' + y.toFixed(0) + 'px';
        c.anim(q, [{transform: 'translate(0px,0px) perspective(260px) rotateX(0deg)', opacity: 1, easing: 'cubic-bezier(.2,.7,.4,1)'}, {transform: 'translate(' + (d * u * .2).toFixed(0) + 'px,' + (-u * r(.8, 1.5)).toFixed(0) + 'px) perspective(260px) rotateX(-28deg) rotate(' + r(-12, 12).toFixed(0) + 'deg)', opacity: 1, offset: .16, easing: 'ease-in-out'}, {transform: 'translate(' + (d * u * .4).toFixed(0) + 'px,' + (-u * r(.8, 1.7)).toFixed(0) + 'px) perspective(260px) rotateX(-172deg) rotate(' + r(-20, 20).toFixed(0) + 'deg)', opacity: 1, offset: .4, easing: 'cubic-bezier(.4,0,.85,.6)'},
          {transform: 'translate(' + (d * u * r(.2, .7)).toFixed(0) + 'px,' + (u * r(2.4, 3.3)).toFixed(0) + 'px) perspective(300px) rotateX(-420deg) rotate(' + r(-26, 26).toFixed(0) + 'deg)', opacity: 0}], {delay: z, dur: 1.7, ease: 'linear'});
      } else { glaze(c, q, z + .2, glass(c, c.pale ? '#7288b4' : '#dbe7ff', c.pale ? '#4a5c84' : '#5f84d8', .9)); fall(c, q, z, {dx: -d * u * r(0, .4), late: .28, rot: -d * r(4, 18)}); }
    });
    c.later(T + .3, function () { dust(c, 28, c.pale ? ['#6f86b4', '#93a6cc'] : ['#dbe7ff', '#a9c4ff', '#ffffff'], {vx: d * u}); });
  }
  own(N.cut, .1);

  /* ---------- топоры ---------- */
  N.chop = function (c, o) {
    kit(c);
    var w = c.w, h = c.h, u = c.u, d = c.dir, X = c.x, diag = !!o.diag, HIT = .2, T = .95, nw = u * (diag ? .42 : .34), lean = diag ? d * Math.min(h * 1.1, w * .13) : d * h * .12, base = c.piece(), i, col = ['#ffb45a', '#fff0d0'];
    var tip = [X - lean * .1, h * .56], top = X + lean;
    c.sound('fin-chop'); c.hitX = X;
    // клин света падает сверху и врубается
    c.slash(diag ? [X + d * u * 4.4, -u * 2.3, X + d * u * 2.2, -u * 2, tip[0], tip[1]] : [X + d * u * 2.2, -u * 1.9, X + d * u * .9, -u * 2.9, tip[0], tip[1]], {t: .04, dur: .17, w: u * .85, col: ['#ffd9a0', '#ffffff'], wound: 0, side: -d});
    c.star(top, 0, u * 1.5, col, HIT, .2); c.bloom(tip[0], tip[1], u * 1.7, col[0], HIT, .34);
    facets(c, top, h * .2, 24, {t: HIT, cols: WOOD, size: u * .13, long: 2.1, v: u * 11, a: -Math.PI / 2, s: 1.15, glow: '#ff9a3c'}); c.sparks(top, h * .2, 16, {t: HIT, v: u * 13, a: -Math.PI / 2, s: 1.1, g: u * 14, col: col});
    c.later(HIT, function () { base.style.clipPath = polyCss([[0, 0], [top - nw, 0], tip, [top + nw, 0], [w, 0], [w, h], [0, h]]); c.shakeList(5, .28, 0); });
    jolt(c, base, HIT, 0, u * .2, .32);
    seam(c, [[top - nw, -1], [(top - nw + tip[0]) / 2, tip[1] / 2], tip], HIT, T + .02, {w: u * .1, col: '#ff9a3c', dark: '#a0480e', dur: .04, beat: .2, even: true, cool: .6});
    seam(c, [[top + nw, -1], [(top + nw + tip[0]) / 2, tip[1] / 2], tip], HIT, T + .02, {w: u * .1, col: '#ff9a3c', dark: '#a0480e', dur: .04, beat: .2, even: true, cool: .6});
    // по волокну бежит трещина — в обе стороны до самых концов
    function grain(s) { var p = [tip.slice()], n = 9, k, y = tip[1]; for (k = 1; k <= n; k++) { y = Math.max(h * .3, Math.min(h * .72, y + r(-.14, .14) * h)); p.push([tip[0] + (s < 0 ? -tip[0] : w - tip[0]) * k / n, y]); } return p; }
    var gl = grain(-1), gr = grain(1);
    [gl, gr].forEach(function (p) { seam(c, p, .5, T + .02, {w: u * .085, col: '#ffa84a', dark: '#a0480e', dur: .34, beat: .3, even: true, cool: .5}); });
    for (i = 0; i < 6; i++) facets(c, i % 2 ? gr[3 + i % 5][0] : gl[3 + i % 5][0], h * .5, 3, {t: .52 + i * .05, cols: WOOD, size: u * .08, long: 2.2, v: u * 4, a: -Math.PI / 2, s: .7});
    tremble(c, base, T, .4, 1); hideAt(c, base, T);
    // полено разлетается: верхние доски подбрасывает, нижние валятся
    var P = [];
    [[gl, -1], [gr, 1]].forEach(function (z) {
      var p = z[0], s = z[1], cutAt = w < 520 ? 5 : r(4, 6) | 0, sk = r(-.4, .4) * h, e = s < 0 ? 0 : w;
      var a = p.slice(0, cutAt + 1), b = p.slice(cutAt);
      P.push({p: [[top + s * nw, 0], [p[cutAt][0] + sk, 0]].concat(a.slice().reverse()), s: s, up: 1, f: .2}, {p: [[p[cutAt][0] + sk, 0], [e, 0]].concat(b.slice().reverse()), s: s, up: 1, f: .8});
      P.push({p: a.concat([[p[cutAt][0] - sk, h], [tip[0], h]]), s: s, up: 0, f: .2}, {p: b.concat([[e, h], [p[cutAt][0] - sk, h]]), s: s, up: 0, f: .8});
    });
    parts(c, P.map(function (q) { return q.p; }), T, function (q, m, i, at, p) {
      var z = P[i];
      glaze(c, q, at, glass(c, c.pale ? '#a8743c' : '#e8b878', c.pale ? '#5e3a18' : '#8a5428', 1.1)); rims(c, q, p, c.pale ? '#c2701e' : '#ffb45a', u * .11, at, 1.3);
      if (z.up) fly(c, q, at, {dx: z.s * u * (1.5 - z.f * .7), up: u * (1.25 - z.f * .6), rot: z.s * r(14, 44), late: z.f * .1, hang: .16}); else fall(c, q, at, {dx: z.s * u * (1.2 - z.f * .5), rot: z.s * r(6, 22), late: z.f * .12});
    });
    sheet(c, gl.slice().reverse().concat(gr.slice(1)), T - .02, .4, ['#ffa84a', '#fff0d0'], u * 1.3);
    c.later(T, function () { c.shakeList(4, .3, 0); facets(c, X, h * .5, 34, {cols: WOOD, size: u * .15, long: 2.6, v: u * 10, a: -Math.PI / 2, s: 1.5, sx: u, glow: '#ff9a3c'}); smoke(c, 8, {rgb: '196,166,126', al: .28, x: X, sx: u * 2}); dust(c, 26, c.pale ? ['#a8743c', '#7a4c20'] : ['#ffd08a', '#e8a85a', '#fff0d0']); });
  };
  own(N.chop, .2);

  /* ---------- кнут ---------- */
  N.strips = function (c) {
    kit(c);
    var w = c.w, h = c.h, u = c.u, T = 1.28, hits = [.15, .49, .83], base = c.piece(), L = [], i, col = ['#ff9a72', '#fff0e2'];
    c.sound('fin-whip');
    hits.forEach(function (t0, k) {
      var s = k % 2 ? -1 : 1, X = w * [.26, .72, .5][k], tip = [X - s * u * .5, h * .9], from = [X + s * u * 6.5, -u * 1.7], fly2 = .13;
      if (!k) c.hitX = X;
      // петля света змеится к строке и щёлкает на конце
      c.paint(function (g, t) {
        var p = [], q = eo(t / fly2), back = cl((t - fly2) / .22), j, n = 26, a = 1 - back;
        for (j = 0; j <= n; j++) { var z = back * .75 + (q - back * .75) * j / n, m = 1 - z, x = from[0] + (tip[0] - from[0]) * z, y = from[1] + (tip[1] - from[1]) * Math.pow(z, 1.7) + Math.sin(z * 7.4 + 1 - t * 9) * u * .75 * m * Math.min(1, z * 4); p.push([x, y]); }
        trail(g, p, u * .5, col[0], .3 * a); trail(g, p, u * .2, col[0], .85 * a); trail(g, p, u * .08, c.pale ? '#8a2a14' : '#ffffff', a);
      }, {wait: t0 - fly2 * .92, life: fly2 + .22, add: !c.pale});
      c.star(tip[0], tip[1], u * 1.5, col, t0, .2); c.shock(tip[0], tip[1], u * 1.5, {t: t0, life: .34, col: ['#ffb49a', '#ffffff'], w: u * .1, ry: .7}); c.bloom(tip[0], tip[1], u * 1.1, '#ff9a72', t0, .3);
      c.sparks(tip[0], tip[1], 16, {t: t0, v: u * 13, g: u * 10, col: col, life: .45}); c.drops(X, h * .5, 8, {t: t0, v: u * 5, a: -Math.PI / 2 - s * .5, s: .8, size: u * .08});
      // рубец: дуга через всю высоту строки
      var bow = s * u * .5, A = [X + s * h * .7, -h * .08], B = [X - s * h * .7, h * 1.08];
      seam(c, curve([A[0], A[1], X + bow, h * .5, B[0], B[1]], 12), t0, T + .02, {w: u * .15, col: '#ff4a34', dark: '#a3141c', dur: .06, beat: .3, cool: .4}); L.push([[X + bow * .5 + s * h * .7, -h * .08], [X + bow * .5 - s * h * .7, h * 1.08]]);
      jolt(c, base, t0, -s * u * .16, u * .06, .2); c.later(t0, function () { c.shakeList(3, .16, 0); });
    });
    tremble(c, base, T, .22, 1.2); hideAt(c, base, T);
    // ленты: каждую полосу рвёт ещё и вдоль, они закручиваются и медленно опадают
    var P = []; c.cut(L.concat([[[-5, h * .5], [w + 5, h * .5]]])).forEach(function (p) { P.push(p); });
    parts(c, P, T, function (q, m, i, at, p) {
      var s = m[0] < w / 2 ? -1 : 1, up = m[1] < h / 2, a = r(24, 50) * s, z = u * r(.5, 1.1);
      glaze(c, q, at, glass(c, c.pale ? '#b8423a' : '#ff8a70', c.pale ? '#6a1418' : '#9a2028', 1)); rims(c, q, p, c.pale ? '#a3141c' : '#ff6a4a', u * .1, at, 1.2);
      c.anim(q, [{transform: 'translate(0px,0px) perspective(420px) rotate(0deg) skewX(0deg) rotateX(0deg)', opacity: 1, easing: 'cubic-bezier(.1,.8,.3,1)'}, {transform: 'translate(' + (s * z * .6).toFixed(0) + 'px,' + (up ? -u * r(.6, 1.2) : u * .1).toFixed(0) + 'px) perspective(420px) rotate(' + (a * .4).toFixed(0) + 'deg) skewX(' + (s * 16) + 'deg) rotateX(50deg)', opacity: 1, offset: .24, easing: 'ease-in-out'},
        {transform: 'translate(' + (-s * z * .5).toFixed(0) + 'px,' + (up ? u * .4 : u * 1.1).toFixed(0) + 'px) perspective(420px) rotate(' + (-a * .5).toFixed(0) + 'deg) skewX(' + (-s * 24) + 'deg) rotateX(170deg)', opacity: 1, offset: .56, easing: 'ease-in-out'},
        {transform: 'translate(' + (s * z).toFixed(0) + 'px,' + (u * r(2.6, 3.4)).toFixed(0) + 'px) perspective(420px) rotate(' + a.toFixed(0) + 'deg) skewX(' + (s * 30) + 'deg) rotateX(330deg)', opacity: 0}], {delay: at + Math.abs(m[0] / w - .5) * .16, dur: r(2.1, 2.5), ease: 'linear'});
    });
    c.later(T, function () { L.forEach(function (l) { c.sparks((l[0][0] + l[1][0]) / 2, h * .5, 10, {v: u * 9, g: u * 8, col: col, life: .7}); }); dust(c, 26, c.pale ? ['#b8423a', '#7a1015'] : ['#ff8a70', '#ffd9c8', '#d8323a']); c.drops(w * .5, h * .6, 14, {v: u * 5, a: Math.PI / 2, s: 1.4, size: u * .09}); });
  };
  own(N.strips, .15);

  /* ---------- колющее ---------- */
  N.pierce = function (c, o) {
    kit(c);
    if (o.snd === 'gun') return pistol(c, o); if (o.snd === 'gun-big') return musket(c, o); if (o.snd === 'gun-burst') return burst(c, o);
    if (o.venom) return sting(c, o); if (o.n === 3) return rapier(c, o); if (o.n === 4) return spikes(c, o);
    // кинжал, короткий меч: клинок света бьёт сверху наискось, уходит в строку, проворачивается и выдёргивается — из раны брызжет; дротик и ручной арбалет (shot) прилетают сбоку и остаются внутри
    var w = c.w, h = c.h, u = c.u, d = c.dir, X = c.x, y = c.y, HIT = .11, OUT = .34, T = .95, base = c.piece(), i, RED = ['#ff4a48', '#ffd8d0'], ax = -d * .56, ay = -.83;
    c.sound(o.shot ? 'fin-dart' : 'fin-pierce'); c.hitX = X;
    if (o.shot) {
      c.thrust(X - d * u * 5.5, y - u * .5, X, y, {dur: .09, t: HIT - .09, w: u * .2, hole: 0, gl: u * 1.5}); c.star(X, y, u * 1.25, C.steel, HIT, .22); c.sparks(X, y, 22, {t: HIT, v: u * 14, a: d > 0 ? 0 : Math.PI, s: .6, g: u * 10}); c.drops(X, y, 16, {t: HIT, v: u * 8, a: d > 0 ? -.2 : Math.PI + .2, s: .6, size: u * .1});
    } else {
      c.paint(function (g, s) {                               // клинок света: остриё идёт к ране, скрывается в ней, потом клинок выходит обратно уже красным
        var t = s + .01, L = u * 3.1, deep = u * 1.7, p = t < HIT ? u * 3 * (1 - Math.pow(t / HIT, 1.7)) : t < HIT + .05 ? -deep * (t - HIT) / .05 : t < OUT ? -deep - u * .05 * Math.sin((t - HIT) * 60) * (1 - (t - HIT) / (OUT - HIT)) : -deep + (deep + u * 2.4) * Math.pow(cl((t - OUT) / .15), 1.5),
          al = Math.min(1, t / .04) * (t > OUT + .07 ? cl((OUT + .19 - t) / .12) : 1), tw = t > HIT + .06 && t < OUT ? .55 + .45 * Math.abs(Math.cos((t - HIT - .06) / (OUT - HIT - .06) * Math.PI)) : 1, W = u * .15 * tw, wet = t > OUT, z, G;
        g.translate(X, y); g.rotate(Math.atan2(ay, ax)); var q0 = Math.max(p, 0), q1 = p + L; if (q1 < u * .1) return;
        for (z = 0; z < 5; z++) {                             // от широкого ореола к раскалённой кромке; у раны кромка гаснет плавно
          var q = [[4.2, .1], [2.5, .18], [1.5, .4], [1, 1], [.3, 1]][z], b = W * q[0], cc = z === 4 ? '#ffffff' : z === 3 ? (c.pale ? '#54678f' : '#c4d4fa') : c.pale ? '#7288b4' : '#a9c4ff', n = 22, up = [], lo = []; G = g.createLinearGradient(q0, 0, q1, 0);
          for (i = 0; i <= 8; i++) { var e = i / 8, x = q0 + (q1 - q0) * e, m = x - p, rd = wet ? cl((deep - m) / (u * .5)) : 0, o1 = (p < 0 ? Math.min(1, e * 8 + .25) : 1) * (1 - Math.pow(e, 2.2)); G.addColorStop(e, rgba(z < 4 ? mix(cc, RED[0], rd) : mix(cc, RED[1], rd), q[1] * al * o1)); }
          for (i = 0; i <= n; i++) { var x2 = q0 + (q1 - q0) * i / n, m2 = Math.max(0, x2 - p), hw = b * Math.min(1, Math.pow(m2 / (L * .32), .7)) * (z < 3 ? Math.sin(Math.PI * Math.min(1, .5 + .5 * (1 - i / n))) : 1); up.push([x2, -hw]); lo.unshift([x2, hw]); }
          g.fillStyle = G; g.beginPath(); up.concat(lo).forEach(function (v, j) { g[j ? 'lineTo' : 'moveTo'](v[0], v[1]); }); g.fill();
        }
        if (p < 0) glow(g, 0, 0, u * .5, wet ? RED[0] : c.pale ? '#7288b4' : '#dfe9ff', .9 * al);
      }, {life: OUT + .2, add: !c.pale});
      c.star(X, y, u * .75, C.steel, HIT, .14); c.dent(X, y, u * .55, HIT, .5); c.drops(X, y, 7, {t: HIT + .02, v: u * 5, a: Math.PI / 2, s: 1.2, size: u * .09}); c.bloom(X, y, u * 1.1, RED[0], OUT, .4);
      c.drops(X, y, 26, {t: OUT + .02, v: u * 11, a: Math.atan2(ay, ax), s: .42, size: u * .12}); jolt(c, base, OUT, -d * u * .08, -u * .14, .22); c.later(OUT, function () { c.shakeList(2, .14, 0); });
    }
    // рана — узкая щель, в ней свет
    c.later(HIT, function () { pierceMask(base, [[X, y, u * .1]]); c.shakeList(3, .2, 0); }); jolt(c, base, HIT, d * u * .18, o.shot ? 0 : u * .12);
    c.paint(function (g, t) {
      var L = T - HIT, k = t / L, hot = Math.max(0, 1 - t / .3), a = Math.min(1, t / .05), H1 = h * (.34 + .12 * k), W1 = u * (.07 + .05 * hot + .09 * Math.pow(k, 4)), z;
      for (z = 0; z < 4; z++) { var q = [[4, .16], [2.2, .4], [1.2, .95], [.5, 1]][z]; g.globalAlpha = q[1] * a; g.fillStyle = z === 3 ? (c.pale ? '#2a3550' : '#ffffff') : o.shot ? (c.pale ? '#54678f' : '#bcd2ff') : c.pale ? '#b8242a' : '#ff5a54'; g.beginPath(); g.moveTo(X, y - H1 * (1 + z * -.06) * (z ? 1 : 1.3)); g.quadraticCurveTo(X + W1 * q[0] * .4, y, X, y + H1 * (z ? 1 : 1.3)); g.quadraticCurveTo(X - W1 * q[0] * .4, y, X, y - H1 * (z ? 1 : 1.3)); g.fill(); }
    }, {wait: HIT, life: T - HIT, add: !c.pale});
    if (o.shot) shine(c, X, y, u * 3, ['#a9c4ff', '#ffffff'], .3, T - .3, 11, true); else [-1, 1].forEach(function (s) { seam(c, [[X, y + s * h * .1], [X + s * u * .07, y + s * h * .24], [X - s * u * .04, y + s * h * .38], [X, y + s * h * .5]], .56, T + .02, {w: u * .07, col: '#ff6a60', dark: '#a01c22', dur: .3, beat: .2}); });
    tremble(c, base, T, .3, 1); hideAt(c, base, T);
    // перелом: обе половины складываются вверх вокруг раны, повисают и рушатся, у раны — мелкие осколки
    var j1 = u * .34, P = [[[0, 0], [X - j1 * r(.5, 1), 0], [X - j1 * .1, h * .3], [X - j1 * r(.4, .8), h * .62], [X - j1 * .2, h], [0, h]], [[w, 0], [X + j1 * r(.5, 1), 0], [X + j1 * .1, h * .34], [X + j1 * r(.4, .8), h * .66], [X + j1 * .2, h], [w, h]]];
    P.push([[X - j1, 0], [X, 0], [X, y]], [[X + j1, 0], [X, 0], [X, y]], [[X - j1 * .8, h], [X, h], [X, y]], [[X + j1 * .8, h], [X, h], [X, y]]);
    parts(c, P, T, function (q, m, i, at, p) {
      if (i > 1) { glaze(c, q, at, glass(c, c.pale ? '#7288b4' : '#ffffff', c.pale ? '#46587e' : '#9db6ec', 1.3)); fly(c, q, at, {dx: (i % 2 ? 1 : -1) * u * r(.4, 1.3), up: u * r(.9, 1.7), rot: r(-160, 160)}); return; }
      var s = i ? 1 : -1; q.style.transformOrigin = X.toFixed(0) + 'px ' + h.toFixed(0) + 'px';
      glaze(c, q, at, 'linear-gradient(' + (s < 0 ? 270 : 90) + 'deg,' + rgba('#ffffff', .4) + ',transparent 26%),' + glass(c, c.pale ? '#7288b4' : '#dbe7ff', c.pale ? '#46587e' : '#5f84d8', .85)); rims(c, q, p, c.pale ? '#5a6f9c' : '#bcd2ff', u * .14, at, 1.2);
      var R = Math.min(26, Math.atan2(u * 2, w * .5) * 57.3) * s;
      c.anim(q, [{transform: 'translate(0px,0px) rotate(0deg)', opacity: 1, easing: 'cubic-bezier(.1,.8,.3,1)'}, {transform: 'translate(' + (s * u * .22).toFixed(0) + 'px,' + (u * .28).toFixed(0) + 'px) rotate(' + (-R * .8).toFixed(1) + 'deg)', opacity: 1, offset: .2, easing: 'linear'}, {transform: 'translate(' + (s * u * .26).toFixed(0) + 'px,' + (u * .32).toFixed(0) + 'px) rotate(' + (-R).toFixed(1) + 'deg)', opacity: 1, offset: .38, easing: 'cubic-bezier(.5,0,.9,.55)'},
        {transform: 'translate(' + (s * u * .8).toFixed(0) + 'px,' + (u * 3.4).toFixed(0) + 'px) rotate(' + (-R * 1.6).toFixed(1) + 'deg)', opacity: 0}], {delay: at, dur: 2, ease: 'linear'});
    });
    c.star(X, y, u * (o.shot ? 2.4 : 1.4), C.steel, T - .02, .26); c.bloom(X, y, u * 2.6, '#dfe9ff', T - .02, .42);
    c.later(T, function () { c.shakeList(4, .3, 0); c.sparks(X, y, 34, {v: u * 13, g: u * 8, life: .8}); facets(c, X, y, 20, {cols: STEEL, size: u * .1, v: u * 8}); dust(c, 26, c.pale ? ['#6f86b4', '#93a6cc'] : ['#dbe7ff', '#a9c4ff', '#ffffff'], {x: X, sx: w * .3}); });
  };
  // рапира: три укола, каждый оставляет звезду, звёзды связывает нить света — по ней строка и расходится
  function rapier(c) {
    var w = c.w, h = c.h, u = c.u, d = c.dir, T = 1.12, base = c.piece(), hits = [.11, .31, .51], P = [[.2, .3], [.5, .72], [.8, .28]].map(function (p) { return [w * (d > 0 ? p[0] : 1 - p[0]), h * p[1]]; }), col = ['#b9ccff', '#ffffff'], i, holes = [];
    c.sound('fin-rapier'); c.hitX = P[0][0];
    P.forEach(function (p, k) {
      var t = hits[k];
      c.thrust(p[0] - d * u * 4.6, p[1] - u * (1.5 - k * .5), p[0], p[1], {dur: .08, t: t - .08, w: u * .12, hole: 0, gl: u * 1.1}); c.star(p[0], p[1], u * .9, col, t, .2); c.sparks(p[0], p[1], 12, {t: t, v: u * 11, a: d > 0 ? 0 : Math.PI, s: .7, g: u * 8, life: .5});
      c.later(t, function () { holes.push([p[0], p[1], u * .055]); pierceMask(base, holes); }); jolt(c, base, t, d * u * .1, (k - 1) * u * .06, .16); c.drops(p[0], p[1], 5, {t: t, v: u * 5, size: u * .07});
      c.paint(function (g, s) {                               // звезда остаётся гореть на месте укола
        var L = T - t, a = Math.min(1, s / .06), R = u * (.34 + .05 * Math.sin(s * 9 + k)) * (1 + .8 * Math.max(0, (s - L + .2) / .2)), z, G = g.createRadialGradient(p[0], p[1], 0, p[0], p[1], R * 1.6); G.addColorStop(0, rgba(col[0], .75 * a)); G.addColorStop(1, rgba(col[0], 0)); g.fillStyle = G; g.beginPath(); g.arc(p[0], p[1], R * 1.6, 0, 7); g.fill();
        g.translate(p[0], p[1]); g.fillStyle = c.pale ? rgba('#3e5078', a) : rgba('#ffffff', a); for (z = 0; z < 4; z++) { g.rotate(Math.PI / 2); g.beginPath(); g.moveTo(-R * .1, 0); g.lineTo(0, -R * (z % 2 ? 1.25 : .8)); g.lineTo(R * .1, 0); g.fill(); }
      }, {wait: t, life: T - t, add: !c.pale});
    });
    var A = [d > 0 ? 0 : w, h * .62], Z = [d > 0 ? w : 0, h * .6], chain = [A].concat(P, [Z]), pts = []; for (i = 0; i < 4; i++) line(chain[i], chain[i + 1], 5).forEach(function (p, j) { if (j || !i) pts.push(p); });
    seam(c, pts, .6, T + .02, {w: u * .06, col: '#a9c4ff', dark: '#46587e', dur: .34, beat: .2, even: true, cool: .5});
    hideAt(c, base, T);
    function Y(x) { for (var k = 0; k < 4; k++) { var a = chain[k], b = chain[k + 1], lo = Math.min(a[0], b[0]), hi = Math.max(a[0], b[0]); if (x >= lo && x <= hi) return a[1] + (b[1] - a[1]) * (x - a[0]) / (b[0] - a[0]); } return h * .5; }
    var xs = [0].concat(P.map(function (p) { return p[0]; }).sort(function (a, b) { return a - b; }), [w]), Q = [];
    for (i = 0; i < 4; i++) { var a = xs[i], b = xs[i + 1], m = (a + b) / 2; Q.push([[a, 0], [m, 0], [m, Y(m)], [a, Y(a)]], [[m, 0], [b, 0], [b, Y(b)], [m, Y(m)]], [[a, Y(a)], [m, Y(m)], [m, h], [a, h]], [[m, Y(m)], [b, Y(b)], [b, h], [m, h]]); }
    parts(c, Q, T, function (q, m, i, at, p) {                 // куски расходятся легко, как лепестки
      var up = m[1] < Y(m[0]) , k = d > 0 ? m[0] / w : 1 - m[0] / w;
      glaze(c, q, at, glass(c, c.pale ? '#7288b4' : '#e6eeff', c.pale ? '#5a4a84' : '#a48fe0', 1)); rims(c, q, p, c.pale ? '#5a6f9c' : '#c4d4ff', u * .08, at, 1.2);
      fly(c, q, at, {dx: r(-.6, .6) * u + d * u * .3, up: up ? u * r(.5, 1.2) : -u * r(.1, .5), late: k * .16, rot: r(-30, 30), flip: r(160, 380) * sgn(), hang: .26, dur: r(2.2, 2.6)});
    });
    sheet(c, pts, T - .02, .5, ['#a9c4ff', '#ffffff'], u * 1.2);
    c.later(T, function () { P.forEach(function (p) { c.sparks(p[0], p[1], 12, {v: u * 9, g: u * 5, life: .8}); c.shock(p[0], p[1], u * 1.6, {life: .5, col: ['#a9c4ff', '#ffffff'], w: u * .07}); }); dust(c, 34, c.pale ? ['#6f86b4', '#8a7ab8'] : ['#dbe7ff', '#c9b8ff', '#ffffff']); });
  }
  // шипы: из пола сквозь строку один за другим вырастают клинки света, последний толчок подбрасывает её
  function spikes(c) {
    var w = c.w, h = c.h, u = c.u, T = 1.14, hits = [.11, .31, .51, .71], X = [.16, .62, .38, .85].map(function (k) { return w * (k + r(-.02, .02)); }), base = c.piece(), holes = [], i, col = ['#c4d2ea', '#ffffff'];
    c.sound('fin-spikes'); c.hitX = X[0];
    X.forEach(function (x, k) {
      var t = hits[k];
      [[0, 1], [-u * .34, .62], [u * .34, .7]].forEach(function (z, j) { blade(c, x + z[0], h + u * .5, -Math.PI / 2 + z[0] / u * .24, (h + u * 2) * z[1], u * .24 * (j ? .7 : 1), col, t + j * .012, T - t + .12, {keep: true, dur: .09, out: .12, soft: true}); });
      c.star(x, h * .1, u * 1, col, t + .02, .18); facets(c, x, h, 9, {t: t, cols: STONE, size: u * .12, v: u * 8, a: -Math.PI / 2, s: .8}); c.sparks(x, h * .2, 10, {t: t + .02, v: u * 12, a: -Math.PI / 2, s: .5, g: u * 14}); smoke(c, 3, {t: t, x: x, y: h, sx: u * .4, sy: 3, rgb: '190,178,160', al: .3});
      c.drops(x, h * .3, 7, {t: t + .02, v: u * 7, a: -Math.PI / 2, s: .5, size: u * .08});
      c.later(t + .02, function () { holes.push([x, h * .5, u * .13]); pierceMask(base, holes); c.shakeList(3, .14, 0); }); jolt(c, base, t, 0, -u * .2, .2);
    });
    var L = X.map(function (x) { var s = r(-.5, .5) * h; return [[x + s, -2], [x - s, h + 2]]; }).concat([[[-5, h * r(.4, .6)], [w + 5, h * r(.4, .6)]]]), P = c.cut(L);
    veins(c, P, X[1], h, .72, T + .02, {w: u * .05, col: '#a9c4ff', dark: '#46587e', run: .34, beat: .2});
    hideAt(c, base, T);
    parts(c, P, T, function (q, m, i, at, p) {
      glaze(c, q, at, glass(c, c.pale ? '#7288b4' : '#dbe7ff', c.pale ? '#4a4a58' : '#6a7cb0', 1)); rims(c, q, p, c.pale ? '#5a6f9c' : '#bcd2ff', u * .09, at, 1.1);
      fly(c, q, at, {dx: r(-.7, .7) * u, up: u * r(1, 2.1), rot: r(-60, 60), late: r(0, .06), hang: .14, rise: .24});
    });
    X.forEach(function (x) { blade(c, x, h + u * .4, -Math.PI / 2, h + u * 3.2, u * .34, col, T - .03, .4, {dur: .09, out: .28, soft: true}); });
    c.later(T, function () { c.shakeList(7, .36, 0); facets(c, w * .5, h, 34, {sx: w * .42, cols: STONE, size: u * .14, v: u * 9, a: -Math.PI / 2, s: .7}); smoke(c, 10, {y: h, rgb: '200,184,160', al: .16, sx: w * .42}); dust(c, 22, c.pale ? ['#6f86b4', '#93a6cc'] : ['#dbe7ff', '#ffffff']); });
  }
  // жало, отравленный дротик: тонкий укол, от него по строке ползут жилы яда, она вздувается, буреет и оплывает
  function sting(c) {
    var w = c.w, h = c.h, u = c.u, d = c.dir, X = c.x, y = h * .46, HIT = .11, T = 1.5, base = c.piece(), i, col = C.poison, ven = ['#8ee06a', '#e6ffc8'];
    c.sound('fin-sting'); c.hitX = X;
    c.thrust(X - d * u * 3.6, y - u * 2.6, X, y, {dur: .09, t: HIT - .09, w: u * .11, col: ven, hole: 0, gl: u * 1.2}); c.star(X, y, u * .95, ven, HIT, .2); c.bloom(X, y, u * 1.3, '#7bd957', HIT, .4); c.drops(X, y, 14, {t: HIT, v: u * 7, cols: ['#8ee06a', '#4f9a3a', '#c8ff9a'], size: u * .09});
    c.later(HIT, function () { pierceMask(base, [[X, y, u * .06]]); }); jolt(c, base, HIT, d * u * .12, u * .06, .2);
    // жилы: от укола до самых краёв строки
    var W = Math.max(X, w - X); for (i = 0; i < 9; i++) { var s = i % 2 ? 1 : -1, reach = (s > 0 ? w - X : X) * r(.55, 1.02); c.vein(X, y, X + s * reach, h * r(.05, .95), {t: .16 + i * .035, life: T - .16 - i * .035 + .1, col: c.pale ? '#2f7a24' : pick(['#7bd957', '#a4f07a']), w: u * .055, glow: true}); }
    c.paint(function (g, t) {                                // яд расходится пятном изнутри и бьётся, как пульс
      var k = eo(t / 1.1), q = W * k + u * .3, a = (.34 + .12 * Math.sin(t * 13)) * Math.min(1, t / .2), G = g.createRadialGradient(X, y, 0, X, y, q); G.addColorStop(0, rgba(c.pale ? '#4f9a3a' : '#5fc43e', a)); G.addColorStop(.8, rgba('#3a7a2a', a * .8)); G.addColorStop(1, rgba('#3a7a2a', 0)); c.clipCard(g); g.fillStyle = G; g.fillRect(0, 0, w, h);
    }, {wait: .16, life: T - .16});
    c.anim(base, [{filter: 'none'}, {filter: 'sepia(.7) hue-rotate(50deg) saturate(1.8) brightness(.9)'}], {delay: .3, dur: 1.1}); c.bubbles(20, {t: .5, col: ven, size: u * .13, life: 1.1, jit: .9});
    tremble(c, base, T, .3, 1); hideAt(c, base, T);
    var P = c.cut(line([0, 0], [w, 0], w < 520 ? 5 : 9).slice(1, -1).map(function (p) { var s = r(-.4, .4) * h; return [[p[0] + s, -2], [p[0] - s, h + 2]]; }));
    parts(c, P, T, function (q, m, i, at, p) {                 // оплывает книзу, от укола к краям
      var k = Math.abs(m[0] - X) / W; q.style.transformOrigin = m[0].toFixed(0) + 'px 0px'; q.style.filter = 'sepia(.7) hue-rotate(50deg) saturate(1.8) brightness(.9)'; glaze(c, q, at, glass(c, c.pale ? '#4f9a3a' : '#8ee06a', '#2c5a1e', 1.1)); rims(c, q, p, '#8ee06a', u * .08, at, 1.4);
      c.anim(q, [{transform: 'translate(0px,0px) scale(1,1) skewX(0deg)', opacity: 1, easing: 'cubic-bezier(.4,0,.6,1)'}, {transform: 'translate(0px,' + (u * .1).toFixed(0) + 'px) scale(.92,1.5) skewX(' + r(-8, 8).toFixed(0) + 'deg)', opacity: 1, offset: .35, easing: 'cubic-bezier(.5,0,.8,.5)'}, {transform: 'translate(' + r(-8, 8).toFixed(0) + 'px,' + (u * r(1.8, 2.8)).toFixed(0) + 'px) scale(.6,1.9) skewX(' + r(-16, 16).toFixed(0) + 'deg)', opacity: 0}], {delay: at + k * .4, dur: r(1.5, 1.9), ease: 'linear'});
    });
    c.drips(w < 520 ? 7 : 13, {t: T - .1, y: h * .7, len: u * 2.4, w: u * .09, life: 1.7, col: c.pale ? ['#3f8a2c', '#a8e08a'] : ['#6cc84a', '#e6ffc8']});
    smoke(c, 10, {t: T, rgb: '110,190,80', al: .3, sx: w * .4, size: .6}); dust(c, 26, c.pale ? ['#4f9a3a', '#7ab860'] : ['#a4f07a', '#e6ffc8', '#7bd957'], {t: T});
  }
  /* ---------- огнестрел ---------- */
  function muzzle(c, y, R, t, col) {                          // вспышка выстрела у левого края
    var x = Math.max(-c.u * .5, c.hitX - c.u * 7), n = 9, S1 = [], i; for (i = 0; i < n; i++) S1.push([(i / (n - 1) * 2 - 1) * .95, r(.5, 1)]); S1[4][1] = 1.7;
    c.paint(function (g, s) {
      var k = s / .16, a = Math.pow(1 - k, 1.2), q = R * (.5 + .5 * eo(k * 2)); g.translate(x, y);
      var G = g.createRadialGradient(0, 0, 0, 0, 0, q * 1.7); G.addColorStop(0, rgba('#ffffff', a)); G.addColorStop(.25, rgba(col[1], .9 * a)); G.addColorStop(.6, rgba(col[0], .4 * a)); G.addColorStop(1, rgba(col[0], 0)); g.fillStyle = G;
      S1.forEach(function (p) { g.save(); g.rotate(p[0]); g.beginPath(); g.moveTo(0, -q * .12); g.quadraticCurveTo(q * p[1] * .5, -q * .16, q * p[1] * 1.5, 0); g.quadraticCurveTo(q * p[1] * .5, q * .16, 0, q * .12); g.fill(); g.restore(); }); glow(g, q * .15, 0, q * 1.7, col[0], .8 * a); glow(g, q * .1, 0, q * .8, '#ffffff', a);
    }, {wait: t, life: .16, add: !c.pale});
    c.puff(x + R * .6, y, 5, {t: t + .04, vx: c.u * 3, v: c.u, size: c.u * .3, grow: c.u * .7, rgb: '206,186,158', al: .2, life: 1});
    return x;
  }
  function tracer(c, x0, y0, x1, y1, t, dur, wd, col) { c.paint(function (g, s) { var k = s / dur, a = k > 1 ? 1 - (k - 1) / 1.6 : 1, h = Math.min(1, k), b = Math.max(0, h - .55 - Math.max(0, k - 1) * .3), p = [[x0 + (x1 - x0) * b, y0 + (y1 - y0) * b], [x0 + (x1 - x0) * (b + h) / 2, y0 + (y1 - y0) * (b + h) / 2], [x0 + (x1 - x0) * h, y0 + (y1 - y0) * h]]; trail(g, p, wd * 3, col[0], .5 * a); trail(g, p, wd, c.pale ? '#8a4a10' : col[1], a); }, {wait: t, life: dur * 2.6, add: !c.pale}); }
  var SHOT = ['#ffb45a', '#fff2cc'];
  // пистолет: пуля пробивает строку, паутина трещин, обломки летят с той стороны, строка рассыпается от дырки
  function pistol(c) {
    var w = c.w, h = c.h, u = c.u, X = c.x, y = c.y, HIT = .06, T = .78, base = c.piece(), P = cells(c, seeds(c, X, 17, 1.8)); c.dir = 1;
    c.sound('fin-gun'); c.hitX = X;
    var x0 = muzzle(c, y, u * 1.1, .04, SHOT); tracer(c, x0, y, X, y, .04, .03, u * .09, SHOT); tracer(c, X, y, X + u * 4.5, y - u * .25, HIT, .06, u * .06, SHOT);
    c.star(X, y, u * 1.35, SHOT, HIT, .2); c.bloom(X, y, u * 1.3, SHOT[0], HIT, .34); c.hole(X, y, u * .13, HIT, T - HIT + .1, ['#ffb45a', '#7a3a10']); veins(c, P, X, y, HIT, T + .02, {w: u * .055, col: '#ffb45a', dark: '#8a4a10', run: .2, beat: .22});
    facets(c, X, y, 26, {t: HIT, cols: STONE, size: u * .12, v: u * 15, a: -.12, s: .5, glow: '#ff9a3c'}); c.sparks(X, y, 26, {t: HIT, v: u * 19, a: -.05, s: .42, g: u * 9, col: SHOT}); c.drops(X, y, 14, {t: HIT, v: u * 11, a: -.1, s: .45, size: u * .1}); c.puff(X + u * .3, y, 6, {t: HIT, vx: u * 5, v: u * 1.6, size: u * .3, grow: u * .8, al: .34, life: 1});
    c.later(HIT, function () { pierceMask(base, [[X, y, u * .12]]); c.shakeList(4, .22, 0); }); jolt(c, base, HIT, u * .22, 0, .3); hideAt(c, base, T);
    parts(c, P, T, function (q, m, i, at, p) {
      var k = (m[0] - X) / w, f = Math.abs(k); glaze(c, q, at, glass(c, c.pale ? '#a8874e' : '#ffe2ae', c.pale ? '#5c4426' : '#9a7444', 1)); rims(c, q, p, c.pale ? '#b3701e' : '#ffb45a', u * .09, at, 1.1);
      fly(c, q, at, {dx: u * (.7 + k * 1.6) * r(.7, 1.3), up: u * (1.25 - f * 1.8) * r(.7, 1.2) + (m[1] < h / 2 ? u * .25 : -u * .2), late: f * .34, rot: r(-70, 70)});
    });
    c.later(T, function () { c.shakeList(3, .24, 0); facets(c, X, y, 18, {cols: STONE, size: u * .1, v: u * 7}); smoke(c, 7, {x: X, sx: u * 2, rgb: '204,178,140', al: .18}); dust(c, 22, c.pale ? ['#a8874e', '#7a5a30'] : ['#ffd08a', '#fff0d0'], {vx: u}); });
  }
  // мушкет и винтовка: тяжёлая пуля вырывает середину, кольцо дыма, обе половины отбрасывает кувырком
  function musket(c) {
    var w = c.w, h = c.h, u = c.u, X = c.x, y = c.y, HIT = .06, base = c.piece(), g1 = u * .75, i; c.dir = 1;
    c.sound('fin-gun-big'); c.hitX = X;
    var x0 = muzzle(c, y, u * 1.9, .04, SHOT); tracer(c, x0, y, X, y, .04, .03, u * .2, SHOT); tracer(c, X, y, X + u * 7, y - u * .3, HIT, .07, u * .15, SHOT); smokeRing(c, x0 + u * .8, y, u * 1.3, {t: .1, rgb: '222,200,168', sx: .45, sy: 1, vx: u * 2.4, life: 1.5, a: .2});
    c.star(X, y, u * 2.3, SHOT, HIT, .24); c.bloom(X, y, u * 2.4, SHOT[0], HIT, .4); smokeRing(c, X + u * .6, y, u * 1.5, {t: HIT + .03, rgb: '226,196,150', sx: .4, sy: 1, vx: u * 3.2, life: 1, a: .3});
    facets(c, X, y, 40, {t: HIT, cols: STONE, size: u * .17, v: u * 19, a: -.08, s: .55, glow: '#ff9a3c'}); c.sparks(X, y, 36, {t: HIT, v: u * 24, a: -.05, s: .5, g: u * 9, col: SHOT, life: .7}); c.drops(X, y, 22, {t: HIT, v: u * 13, a: -.1, s: .5, size: u * .13}); c.later(HIT, function () { c.shakeList(9, .42, 0); });
    hideAt(c, base, HIT);
    function jag(x, s) { var o = [], k, n = 7; for (k = 0; k <= n; k++) o.push([x + s * u * ((k % 2 ? r(.12, .34) : r(-.16, .02)) - Math.sin(k / n * Math.PI) * .14), h * k / n]); return o; }
    var JL = jag(X - g1 * .55, 1), JR = jag(X + g1 * .55, -1), P = [[[0, 0]].concat(JL, [[0, h]]), [[w, 0]].concat(JR, [[w, h]])], n = w < 520 ? 3 : 5; for (i = 0; i < n; i++) { var a = X - g1 * .5 + g1 * i / n, b = X - g1 * .5 + g1 * (i + 1) / n, m = h * r(.35, .65); P.push([[a, 0], [b, 0], [b, m], [a, m]], [[a, m], [b, m], [b, h], [a, h]]); }
    parts(c, P, HIT, function (q, m, i, at, p) {
      if (i > 1) { glaze(c, q, at, glass(c, c.pale ? '#a8743c' : '#ffd9a0', '#8a3a20', 1.3)); c.anim(q, [{transform: T3(0, 0, 0, 0), opacity: 1, easing: 'cubic-bezier(.1,.7,.45,1)'}, {transform: T3(u * r(3, 6.5), -u * r(-.2, 1.9), r(-300, 300), 90, .9), opacity: 1, offset: .45, easing: 'cubic-bezier(.4,0,.85,.55)'}, {transform: T3(u * r(4.5, 8), u * r(1.8, 3), r(-500, 500), 260, .7), opacity: 0}], {delay: at, dur: r(1, 1.5), ease: 'linear'}); return; }
      var s = i ? 1 : -1, W1 = i ? w - X : X; q.style.transformOrigin = (i ? X + W1 * .5 : X * .5).toFixed(0) + 'px ' + (h * .5).toFixed(0) + 'px'; glaze(c, q, at, 'linear-gradient(' + (s < 0 ? 270 : 90) + 'deg,' + rgba(c.pale ? '#8a5a26' : '#ffcf8a', .8) + ',transparent 34%),' + glass(c, c.pale ? '#a8743c' : '#d8a468', c.pale ? '#5e3a18' : '#7a4c26', .85)); rims(c, q, p, '#ff9a3c', u * .13, at, 1.5);
      var t1 = s * Math.min(18, Math.atan2(u * 1.7, W1) * 57.3);
      c.anim(q, [{transform: T3(0, 0, 0, 0), opacity: 1, easing: 'cubic-bezier(.06,.85,.3,1)'}, {transform: T3(i ? u * 1.1 : -u * .45, -u * .55, t1 * .8, s * 14), opacity: 1, offset: .2, easing: 'linear'}, {transform: T3(i ? u * 1.3 : -u * .55, -u * .55, t1, s * 24), opacity: 1, offset: .44, easing: 'cubic-bezier(.5,0,.85,.55)'}, {transform: T3(i ? u * 2 : -u, u * 3.3, t1 * 2.1, s * 70), opacity: 0}], {delay: at, dur: 2.2, ease: 'linear'});
    });
    smoke(c, 12, {t: HIT, x: X, sx: u * 1.4, vx: u * 1.6, rgb: '190,160,124', al: .16, size: .6, life: 1.6}); dust(c, 30, c.pale ? ['#a8743c', '#7a4c20'] : ['#ffb45a', '#ffd9a0', '#ff8a3a'], {t: .3, x: X, sx: w * .3, vx: u});
  }
  // очередь: шесть пробоин строчкой вдоль строки — по этой перфорации её и рвёт. Пробоина — через 0,02 с после вспышки: выстрел слышно и видно разом
  function burst(c, o) {
    var w = c.w, h = c.h, u = c.u, n = o.n || 6, gap = o.gap || .1, T = 1, base = c.piece(), pts = [], holes = [], i; c.dir = 1;
    c.sound('fin-gun-burst');
    for (i = 0; i < n; i++) pts.push([w * (.13 + .74 * i / (n - 1)) + r(-.01, .01) * w, h * (.5 + (i % 2 ? .1 : -.1) + r(-.06, .06))]);
    c.hitX = pts[0][0];
    pts.forEach(function (p, k) {
      var t = .04 + k * gap, x0 = Math.max(-u * .5, p[0] - u * 6), hx = c.hitX; c.hitX = p[0]; muzzle(c, h * .5, u * (k % 2 ? .75 : .95), t, SHOT); c.hitX = hx; tracer(c, x0, h * .5, p[0], p[1], t, .03, u * .08, SHOT); tracer(c, p[0], p[1], p[0] + u * 3.4, p[1] + r(-.4, .4) * u, t + .02, .05, u * .05, SHOT);
      c.star(p[0], p[1], u * .95, SHOT, t + .02, .15); c.hole(p[0], p[1], u * .1, t + .02, T - t, ['#ffb45a', '#7a3a10']); facets(c, p[0], p[1], 7, {t: t + .02, cols: STONE, size: u * .1, v: u * 11, a: -.3, s: .7, glow: '#ff9a3c'}); c.sparks(p[0], p[1], 9, {t: t + .02, v: u * 15, a: -.1, s: .5, g: u * 9, col: SHOT, life: .5}); c.drops(p[0], p[1], 4, {t: t + .02, v: u * 8, a: -.2, s: .5, size: u * .08});
      c.later(t + .02, function () { holes.push([p[0], p[1], u * .09]); pierceMask(base, holes); c.shakeList(3, .1, 0); }); jolt(c, base, t + .02, u * .09, (k % 2 ? 1 : -1) * u * .05, .1);
    });
    var chain = [[0, h * .5]].concat(pts, [[w, h * .46]]);
    function Y(x) { for (var k = 0; k < chain.length - 1; k++) if (x <= chain[k + 1][0]) return chain[k][1] + (chain[k + 1][1] - chain[k][1]) * (x - chain[k][0]) / (chain[k + 1][0] - chain[k][0]); return h * .46; }
    var sp = []; for (i = 0; i <= 28; i++) sp.push([w * i / 28, Y(w * i / 28) + (i % 28 ? r(-.05, .05) * h : 0)]);
    seam(c, sp, .68, T + .02, {w: u * .07, col: '#ff9a3c', dark: '#8a4a10', dur: .26, beat: .18, even: true}); hideAt(c, base, T);
    parts(c, lengthwise(c, Y, many(c, .55), many(c, .45)), T, function (q, m, i, at, p) {
      var k = m[0] / w; pierceMask(q, holes.length ? holes : pts.map(function (z) { return [z[0], z[1], u * .09]; })); glaze(c, q, at, glass(c, c.pale ? '#a8874e' : '#ffdca0', c.pale ? '#5c4426' : '#94663a', 1.05)); rims(c, q, p, '#ff9a3c', u * .09, at, 1.4);
      fly(c, q, at, {dx: u * r(.1, .9), up: p.top ? u * r(.7, 1.5) : -u * r(.05, .4), late: k * .22, rot: p.top ? r(-34, 34) : r(-14, 14)});
    });
    sheet(c, sp, T - .02, .36, SHOT, u * 1.1); c.later(T, function () { c.shakeList(4, .26, 0); facets(c, w * .5, h * .5, 28, {sx: w * .42, cols: STONE, size: u * .1, v: u * 7, a: -Math.PI / 2, s: 1.4}); smoke(c, 10, {sx: w * .4, rgb: '196,170,136', al: .16}); dust(c, 26, c.pale ? ['#a8743c', '#7a4c20'] : ['#ffb45a', '#ffd9a0'], {vx: u * .6}); });
  }
  own(N.pierce, .11); Object.keys(FX.FINALS).forEach(function (k) { var o = FX.FINALS[k].opts; if (o && /^gun(-big|-burst)?$/.test(o.snd || '')) o.hitAt = .06; });      // пуля быстрее клинка

  /* ---------- копья, стрелы, болты ---------- */
  // летящий снаряд: рисунок из обычных ударов, крупно, со следом; сам лук или арбалет не рисуем
  function dart(c, name, x0, y0, x1, y1, t, dur, len, stay, o) {
    o = o || {}; var a = Math.atan2(y1 - y0, x1 - x0), left = Math.abs(a) > Math.PI / 2;
    c.paint(function (g, s) {
      var k = s / dur, h = Math.min(1, k), b = Math.max(0, h - .5), x = x0 + (x1 - x0) * h, y = y0 + (y1 - y0) * h, al = s > dur + stay - .25 ? cl((dur + stay - s) / .25) : 1, wob = k > 1 && !o.still ? Math.exp(-(s - dur) * 6) * Math.sin((s - dur) * 58) * .12 : 0;
      if (k < 1.7) { var f = k > 1 ? 1 - (k - 1) / .7 : 1, p = [[x0 + (x1 - x0) * b, y0 + (y1 - y0) * b], [(x0 + (x1 - x0) * b + x) / 2, (y0 + (y1 - y0) * b + y) / 2], [x, y]]; trail(g, p, len * .3, (o.col || C.steel)[0], .45 * f); trail(g, p, len * .08, (o.col || C.steel)[1], .8 * f); }
      g.translate(x, y); g.rotate(a + wob); if (left) g.scale(1, -1); g.shadowColor = 'rgba(0,0,0,.5)'; g.shadowBlur = 5; g.translate(len * (o.deep || .1), 0); DMG.drawSprite(g, name, len, false, null, al);
    }, {wait: t, life: dur + stay});
  }
  N.impale = function (c, o) {
    kit(c);
    if (o.snd === 'pinned') return o.far ? longbow(c, o) : signboard(c, o);
    if (o.snd === 'bolt') return bolt(c, o);
    // копьё (света) проходит вдоль всей строки и нанизывает её; трезубец — три луча, строка расходится на полосы
    var w = c.w, h = c.h, u = c.u, d = c.dir, HIT = .12, T = .6, tri = !!o.prongs, ys = tri ? [.2, .5, .8] : [.5], base = c.piece(), i, far = d > 0 ? w : 0, near = d > 0 ? 0 : w, col = tri ? ['#9fd8ff', '#ffffff'] : ['#cfdcf2', '#ffffff'], heavy = o.far ? 1.35 : 1;
    c.sound(tri ? 'fin-trident' : 'fin-impale'); c.hitX = near + d * u * .5;
    ys.forEach(function (k, j) {
      var y = h * k, t0 = HIT - .1 + (tri ? Math.abs(j - 1) * .02 : 0), W = u * (tri ? .2 : .42) * heavy;
      c.paint(function (g, t) {                              // древко света: наконечник-комета, за ним тающий стержень
        var L = w + u * 6, q = eo(t / .17) * L, b = t < .5 ? 0 : (t - .5) / .4, x0 = near - d * u * 3, X = x0 + d * q, a = 1 - cl((t - .55) / .35), G, z;
        g.save(); g.translate(X, y); g.scale(d, 1);
        glow(g, -u * .7, 0, W * 3.2, col[0], .5 * a, .6);
        for (z = 1; z < 3; z++) { var s = [0, [1, .6], [.36, 1]][z], hh = W * s[0] * (t < .2 ? 1 : Math.max(.22, 1 - (t - .2) * 2.4)), cc = z === 2 ? (c.pale ? '#4d5f82' : col[1]) : col[0], len = q * (1 - b * .8); G = g.createLinearGradient(-len, 0, 0, 0); G.addColorStop(0, rgba(cc, 0)); G.addColorStop(.5, rgba(cc, s[1] * .5 * a)); G.addColorStop(1, rgba(cc, s[1] * a)); g.fillStyle = G; g.beginPath(); g.moveTo(-len, 0); g.lineTo(-u * 1.1, -hh * .34); g.lineTo(-u * .8, -hh * .72); g.quadraticCurveTo(-u * .3, -hh * .3, u * .25, 0); g.quadraticCurveTo(-u * .3, hh * .3, -u * .8, hh * .72); g.lineTo(-u * 1.1, hh * .34); g.closePath(); g.fill(); }
        g.restore();
      }, {wait: t0, life: .92, add: !c.pale});
      if (!tri || j === 1) [.12, .4, .7, .96].forEach(function (f, n) { var x = near + d * w * f; c.paint(function (g, s) { var k2 = s / .42, a = Math.pow(1 - k2, 1.4), R = u * (.5 + 1.5 * eo(k2)) * (1 + n * .12) * heavy; g.translate(x + d * u * .5 * eo(k2), y); g.scale(.26, 1); [[.34, .2], [.13, .6], [.04, .9]].forEach(function (z) { g.strokeStyle = z[0] < .1 ? (c.pale ? rgba('#4d5f82', a) : rgba('#ffffff', z[1] * a)) : rgba(col[0], z[1] * a); g.lineWidth = u * z[0]; g.beginPath(); g.ellipse(0, 0, R, R, 0, 0, 7); g.stroke(); }); }, {wait: HIT - .02 + n * .03, life: .42, add: !c.pale}); });
      seam(c, line([near, y], [far, y], 14), HIT, T + .02, {w: u * (tri ? .07 : .11), col: '#a9c4ff', dark: '#46587e', dur: .1, beat: .2, even: true});
    });
    c.star(near + d * u * .4, h * .5, u * 1.6 * heavy, col, HIT, .22); c.sparks(near + d * u * .4, h * .5, 24, {t: HIT, v: u * 13, a: d > 0 ? Math.PI : 0, s: 1, g: u * 9}); c.sparks(far, h * .5, 26, {t: HIT + .06, v: u * 17, a: d > 0 ? 0 : Math.PI, s: .5, g: u * 8}); c.drops(far, h * .5, 14, {t: HIT + .06, v: u * 9, a: d > 0 ? 0 : Math.PI, s: .6, size: u * .1});
    c.later(HIT, function () { c.shakeList(5, .28, 0); }); jolt(c, base, HIT, d * u * .3, 0, .34); tremble(c, base, T, .2, 1); hideAt(c, base, T);
    var P = tri ? [] : c.cut(line([0, 0], [w, 0], many(c, .6, 4, 9)).slice(1, -1).map(function (p) { var s = r(-.3, .3) * h; return [[p[0] + s, -2], [p[0] - s, h + 2]]; }));
    if (tri) { var yy = [0].concat(ys.map(function (k) { return h * k; }), [h]); for (i = 0; i < 4; i++) { var br = [0, w * r(.38, .5), w]; P.push([[0, yy[i]], [br[1], yy[i]], [br[1], yy[i + 1]], [0, yy[i + 1]]], [[br[1], yy[i]], [w, yy[i]], [w, yy[i + 1]], [br[1], yy[i + 1]]]); } }
    parts(c, P, T, function (q, m, i, at, p) {
      var k = d > 0 ? m[0] / w : 1 - m[0] / w;
      glaze(c, q, at, glass(c, c.pale ? '#7288b4' : tri ? '#c8ecff' : '#e2ebff', c.pale ? '#46587e' : tri ? '#4f8ab8' : '#5a7ccc', 1.05)); rims(c, q, p, c.pale ? '#5a6f9c' : '#bcd2ff', u * .1, at, 1.1);
      if (tri) { var up = 1 - m[1] / h * 2; fly(c, q, at, {dx: d * u * r(1, 2), up: up * u * 1.5 + u * .2, rot: -d * up * r(12, 26), late: k * .06, flip: up * 160}); }
      else {                                                 // нанизанные куски скользят вслед за копьём, сбиваются к его концу и слетают
        var sl = (far - m[0]) * r(.2, .34) + d * u * .5, tip = r(-26, 26);
        c.anim(q, [{transform: T3(0, 0, 0, 0), opacity: 1, easing: 'cubic-bezier(.1,.75,.3,1)'}, {transform: T3(sl, -u * r(.05, .3), tip * .6, 20), opacity: 1, offset: .24, easing: 'linear'}, {transform: T3(sl * 1.1, -u * r(0, .25), tip, 34), opacity: 1, offset: .42, easing: 'cubic-bezier(.5,0,.85,.55)'}, {transform: T3(sl * 1.25 + d * u * .4, u * r(2.6, 3.6), tip * 3.2, r(140, 320)), opacity: 0}], {delay: at + (1 - k) * .1, dur: r(1.9, 2.2), ease: 'linear'});
      }
    });
    c.later(T, function () { c.shakeList(4, .28, 0); facets(c, w * .5, h * .5, 26, {sx: w * .4, cols: STEEL, size: u * .1, v: u * 9, a: d > 0 ? -.5 : Math.PI + .5, s: .8}); dust(c, 34, c.pale ? ['#6f86b4', '#93a6cc'] : tri ? ['#c8ecff', '#8fd0ff', '#ffffff'] : ['#dbe7ff', '#a9c4ff', '#ffffff'], {vx: d * u * 1.6}); });
  };
  // короткий лук: стрела пригвождает строку, она виснет на ней, как вывеска на гвозде, качается и срывается
  function signboard(c, o) {
    var w = c.w, h = c.h, u = c.u, d = c.dir, X = d > 0 ? w * .2 : w * .8, y = h * .34, HIT = .12, base = c.piece(), len = u * 2.4, col = ['#ffd9a0', '#fff4dc'], a0 = d * Math.min(13, Math.atan2(u * 2.2, w * .7) * 57.3), i;
    c.sound('fin-pinned'); c.hitX = X;
    dart(c, 'arrow', X - d * u * 6, y - u * 2.1, X, y, HIT - .1, .1, len, 2.1, {col: col}); c.star(X, y, u * 1.4, col, HIT, .22); c.bloom(X, y, u * 1.3, '#ffcf8a', HIT, .36); c.sparks(X, y, 20, {t: HIT, v: u * 12, a: d > 0 ? Math.PI - .4 : .4, s: 1, g: u * 11, col: col}); facets(c, X, y, 12, {t: HIT, cols: WOOD, size: u * .1, long: 2, v: u * 8, a: -Math.PI / 2, s: 1.2}); c.drops(X, y, 8, {t: HIT, v: u * 6, size: u * .09});
    c.shock(X, y, u * 2, {t: HIT, life: .42, col: col, w: u * .09}); c.later(HIT, function () { c.shakeList(4, .24, 0); });
    base.style.transformOrigin = X.toFixed(0) + 'px ' + y.toFixed(0) + 'px'; glaze(c, base, .3, glass(c, c.pale ? '#a8743c' : '#e8c08a', c.pale ? '#6e4c2c' : '#9a6c3c', .8), .5);
    // отцепился один край — строка повисает и качается всё тише
    var f = [{transform: 'rotate(0deg)', opacity: 1, offset: 0}, {transform: 'rotate(' + (-a0 * .12) + 'deg)', opacity: 1, offset: .04, easing: 'cubic-bezier(.4,0,.7,.5)'}], k, tot = 2.1; [1.5, .62, 1.2, .8, 1.06].forEach(function (z, j) { f.push({transform: 'rotate(' + (a0 * z).toFixed(1) + 'deg)', opacity: 1, offset: .2 + j * .15, easing: 'ease-in-out'}); }); f.push({transform: 'rotate(' + a0 + 'deg)', opacity: 1, offset: 1});
    c.anim(base, f, {delay: HIT, dur: tot - .3, ease: 'linear'});
    var T = HIT + tot - .3; hideAt(c, base, T);
    // срывается со стрелы и ломается надвое в падении
    var P = c.cut([[[w * .5 + h * .4, -2], [w * .5 - h * .3, h + 2]]]);
    parts(c, P, T, function (q, m, i, at, p) { q.style.transformOrigin = X.toFixed(0) + 'px ' + y.toFixed(0) + 'px'; glaze(c, q, 0, glass(c, c.pale ? '#a8743c' : '#e8c08a', c.pale ? '#6e4c2c' : '#9a6c3c', .9), .01); rims(c, q, p, c.pale ? '#c2701e' : '#ffcf8a', u * .1, at + .2, 1);
      var near = Math.abs(m[0] - X) < w * .4; c.anim(q, [{transform: 'translate(0px,0px) rotate(' + a0 + 'deg)', opacity: 1, easing: 'cubic-bezier(.5,0,.8,.5)'}, {transform: 'translate(0px,' + (u * .7).toFixed(0) + 'px) rotate(' + (a0 * (near ? .8 : 1.3)).toFixed(1) + 'deg)', opacity: 1, offset: .35, easing: 'linear'}, {transform: 'translate(' + (near ? -d : d) * u * .5 + 'px,' + (u * 3.2).toFixed(0) + 'px) rotate(' + (a0 * (near ? -1 : 2.4)).toFixed(1) + 'deg)', opacity: 0}], {delay: at, dur: 1.15, ease: 'linear'}); });
    for (i = 0; i < 5; i++) facets(c, X, y + h * .3, 2, {t: .4 + i * .33, cols: WOOD, size: u * .07, long: 2, v: u, a: Math.PI / 2, s: .7}); dust(c, 20, c.pale ? ['#a8743c', '#7a4c20'] : ['#ffd9a0', '#fff4dc'], {t: T});
  }
  // длинный лук: стрела проносится сквозь всю строку и распарывает её вдоль; половинки закручивает вслед за ней
  function longbow(c) {
    var w = c.w, h = c.h, u = c.u, d = c.dir, HIT = .12, T = .62, base = c.piece(), near = d > 0 ? 0 : w, far = d > 0 ? w : 0, y = h * .5, col = ['#e8c88a', '#fff8e4'], pts = [], i;
    c.sound('fin-longbow'); c.hitX = near + d * u * .4;
    dart(c, 'arrowL', near - d * u * 5, y, far + d * u * 5, y, .02, .22, u * 2.7, .02, {col: col, still: true, deep: 0});
    for (i = 0; i <= 20; i++) pts.push([near + (far - near) * i / 20, y + (i % 20 ? r(-.05, .05) * h : 0)]); seam(c, pts, HIT - .02, T + .02, {w: u * .1, col: '#ffcf7a', dark: '#8a5a1e', dur: .13, beat: .26, even: true});
    c.star(near + d * u * .3, y, u * 1.4, col, HIT, .2); c.star(far, y, u * 1.7, col, HIT + .08, .22); for (i = 0; i < 5; i++) { (function (i) { var x = near + (far - near) * (i + .5) / 5; c.paint(function (g, s) { var k = s / .5, a = Math.pow(1 - k, 1.4), R = u * (.3 + 1.1 * eo(k)); g.translate(x + d * u * eo(k) * .8, y); g.scale(.3, 1); [[.2, .25], [.05, .85]].forEach(function (z) { g.strokeStyle = z[0] < .1 && !c.pale ? rgba('#ffffff', z[1] * a) : rgba(c.pale ? '#8a5a1e' : col[0], z[1] * a); g.lineWidth = u * z[0]; g.beginPath(); g.arc(0, 0, R, 0, 7); g.stroke(); }); }, {wait: .06 + i * .026, life: .5, add: !c.pale}); })(i); }
    c.sparks(far, y, 26, {t: HIT + .06, v: u * 17, a: d > 0 ? 0 : Math.PI, s: .5, g: u * 8, col: col}); facets(c, far, y, 14, {t: HIT + .06, cols: WOOD, size: u * .11, long: 2.2, v: u * 11, a: d > 0 ? 0 : Math.PI, s: .7}); c.drops(far, y, 10, {t: HIT + .06, v: u * 9, a: d > 0 ? 0 : Math.PI, s: .5, size: u * .09});
    c.later(HIT, function () { c.shakeList(4, .24, 0); }); jolt(c, base, HIT, d * u * .26, 0, .32); hideAt(c, base, T);
    var n = many(c, .6, 4, 9), P = []; for (i = 0; i < n; i++) { var a = w * i / n, b = w * (i + 1) / n; P.push([[a, 0], [b, 0], [b, y], [a, y]], [[a, y], [b, y], [b, h], [a, h]]); }
    parts(c, P, T, function (q, m, i, at, p) {                 // отгибаются от разреза волной, как края разорванной бумаги
      var top = m[1] < y, k = d > 0 ? m[0] / w : 1 - m[0] / w, s = top ? -1 : 1, z = at + k * .2; q.style.transformOrigin = m[0].toFixed(0) + 'px ' + (top ? 0 : h) + 'px'; glaze(c, q, z, 'linear-gradient(' + (top ? 0 : 180) + 'deg,' + rgba(c.pale ? '#a8743c' : '#fff0cc', .7) + ',' + rgba(c.pale ? '#7a4c20' : '#c08a48', .24) + ')'); rims(c, q, p, c.pale ? '#c2701e' : '#ffcf7a', u * .09, z, 1.2);
      function X4(x, yy, rx, rz) { return 'translate(' + x.toFixed(0) + 'px,' + yy.toFixed(0) + 'px) perspective(260px) rotateX(' + rx + 'deg) rotate(' + rz.toFixed(0) + 'deg)'; }
      c.anim(q, [{transform: X4(0, 0, 0, 0), opacity: 1, easing: 'cubic-bezier(.1,.8,.3,1)'}, {transform: X4(d * u * .3, s * u * r(.6, .95), s * 20, d * r(-4, 8)), opacity: 1, offset: .22, easing: 'linear'}, {transform: X4(d * u * .6, s * u * r(1, 1.5), s * 36, d * r(-8, 16)), opacity: 1, offset: .4, easing: 'cubic-bezier(.5,0,.85,.55)'}, {transform: X4(d * u * r(1, 2), u * r(2.4, 3.4), s * 330, d * r(20, 60)), opacity: 0}], {delay: z, dur: r(1.8, 2.1), ease: 'linear'});
    });
    sheet(c, pts, T - .02, .4, ['#ffcf7a', '#fff8e4'], u * 1.1); c.later(T, function () { dust(c, 34, c.pale ? ['#a8743c', '#7a4c20'] : ['#ffd9a0', '#ffcf7a', '#fff8e4'], {vx: d * u * 2}); });
  }
  // арбалетный болт: короткий тяжёлый удар в середину, строку вышибает назад; тяжёлый арбалет — разносит вокруг ударного кольца
  function bolt(c, o) {
    var w = c.w, h = c.h, u = c.u, d = c.dir, X = c.x, y = c.y, HIT = .12, big = !!o.burst, z = big ? 1.5 : 1, base = c.piece(), col = ['#c9d6ee', '#ffffff'], P = cells(c, seeds(c, X, big ? 17 : 11, big ? 1.4 : 1.2)), hold = big ? .06 : .16, T = HIT + hold;
    c.sound('fin-bolt'); c.hitX = X;
    dart(c, big ? 'boltV' : 'bolt', X - d * u * 6, y - u * .5, X, y, HIT - .08, .08, u * 1.5 * z, hold, {col: col}); dart(c, big ? 'boltV' : 'bolt', X, y, X + d * u * 8, y - u * .5, T, .22, u * 1.5 * z, .02, {col: col, still: true});
    c.star(X, y, u * 1.7 * z, col, HIT, .24); c.bloom(X, y, u * 1.7 * z, '#dfe9ff', HIT, .36); veins(c, P, X, y, HIT, T + .02, {w: u * .08, col: '#bcd2ff', dark: '#46587e', run: .07});
    c.paint(function (g, s) { var k = s / .5, a = Math.pow(1 - k, 1.3), R = u * (.4 + 2.5 * eo(k)) * z; g.translate(X + d * u * .4 * eo(k), y); g.scale(.34, 1); [[.5, .16], [.2, .55], [.05, .95]].forEach(function (q) { g.strokeStyle = q[0] < .1 ? (c.pale ? rgba('#46587e', a) : rgba('#ffffff', q[1] * a)) : rgba(col[0], q[1] * a); g.lineWidth = u * q[0] * (1 - k * .5); g.beginPath(); g.arc(0, 0, R, 0, 7); g.stroke(); }); }, {wait: HIT, life: .5, add: !c.pale});
    c.sparks(X, y, 34, {t: HIT, v: u * 17 * z, a: d > 0 ? 0 : Math.PI, s: .7, g: u * 9}); facets(c, X, y, big ? 40 : 22, {t: HIT, cols: STEEL, size: u * .12 * z, v: u * 14 * z, a: d > 0 ? -.1 : Math.PI + .1, s: .8}); c.drops(X, y, 14, {t: HIT, v: u * 10, a: d > 0 ? -.2 : Math.PI + .2, s: .6, size: u * .1});
    c.later(HIT, function () { c.shakeList(big ? 9 : 6, .36, 0); }); jolt(c, base, HIT, d * u * .3, 0, .2); hideAt(c, base, T);
    parts(c, P, T, function (q, m, i, at, p) {
      var k = (m[0] - X) / w, f = Math.abs(k); glaze(c, q, at, glass(c, c.pale ? '#7288b4' : '#dfe8fa', c.pale ? '#3e4a66' : '#5c74b4', 1.1)); rims(c, q, p, c.pale ? '#5a6f9c' : '#bcd2ff', u * .11, at, 1.1);
      if (big) fly(c, q, at, {dx: (k < 0 ? -1 : 1) * u * (1.9 - f * 2) * r(.7, 1.2) + d * u * .8, up: u * (1.9 - f * 2.6) * r(.7, 1.15) + (m[1] < y ? u * .4 : -u * .2), late: f * .12, rot: r(-120, 120), hang: .16}); else fly(c, q, at, {dx: d * u * (2 - f * 1.2) * r(.7, 1.2), up: u * (.9 - f) * r(.6, 1.2) + (m[1] < y ? u * .3 : -u * .1), late: f * .22, rot: d * r(20, 70)});
    });
    if (big) smoke(c, 10, {t: T, x: X, sx: u * 2, rgb: '150,170,214', al: .16}); dust(c, 26, c.pale ? ['#6f86b4', '#93a6cc'] : ['#dbe7ff', '#a9c4ff', '#ffffff'], {t: T, vx: d * u * 1.4});
  }
  own(N.impale, .12);

  /* ---------- камень: кирка, кистень, праща, землетрясение ---------- */
  var AMB = ['#ffb03a', '#fff2cc'], ROCK = ['#f4e3bc', '#b39a6c', '#5e4c34'];
  function rock(c, q, p, at, k) { glaze(c, q, at, glass(c, c.pale ? '#a08458' : '#d8bd8a', c.pale ? '#4a3a22' : '#6e5636', k || 1.15)); rims(c, q, p, c.pale ? '#b3701e' : '#ffb03a', c.u * .11, at, 1.5); }
  // удар тяжёлой гири: круг коротких глубоких ран, в них — жар
  function pricks(c, x, y, R, n, t, end, col) {
    var P = [], i, a0 = r(0, 6); for (i = 0; i < n; i++) P.push([a0 + i / n * TAU + r(-.15, .15), r(.72, 1.05), r(.26, .4)]);
    c.paint(function (g, s) {
      var L = end - t, up = eo(s / .06), hot = Math.max(0, 1 - s / .4), left = L - s, beat = left < .3 ? .75 + .25 * Math.sin(left * 40) : 1;
      glow(g, x, y, R * 1.5, col[0], (.35 + .5 * hot) * beat, .8);
      P.forEach(function (p) {
        var X = x + Math.cos(p[0]) * R * .62 * p[1] * up, Y = y + Math.sin(p[0]) * R * .5 * p[1] * up;
        [[1.7, .3, col[0]], [1, .95, col[0]], [.5, 1, c.pale ? '#3a1a08' : col[1]]].forEach(function (z) { var l = R * p[2] * z[0] * .8, b = R * .1 * z[0]; g.save(); g.translate(X, Y); g.rotate(p[0]); g.globalAlpha = z[1] * beat; g.fillStyle = z[2]; g.beginPath(); g.moveTo(-l * .5, 0); g.quadraticCurveTo(0, -b * 1.6, l, 0); g.quadraticCurveTo(0, b * 1.6, -l * .5, 0); g.fill(); g.restore(); });
      });
    }, {wait: t, life: end - t, add: !c.pale});
  }
  // комета по дуге: след удара сверху, без самого оружия
  function comet(c, p, t, dur, R, col) {
    c.paint(function (g, s) {
      var u0 = Math.pow(cl(s / dur), 1.4), a = s > dur ? 1 - (s - dur) / .16 : 1, q = [], j, b = Math.max(0, u0 - .55 + Math.max(0, s - dur) * 2), e; for (j = 0; j <= 14; j++) q.push(bez(p, b + (u0 - b) * j / 14));
      trail(g, q, R * 2.4, col[0], .4 * a); trail(g, q, R * 1.2, col[0], .8 * a); trail(g, q, R * .5, c.pale ? '#7a4a14' : '#ffffff', a); e = bez(p, u0); glow(g, e[0], e[1], R * 2.2, col[0], .9 * a); glow(g, e[0], e[1], R, '#ffffff', a);
    }, {wait: t, life: dur + .16, add: !c.pale});
  }
  N.rubble = function (c, o) {
    kit(c);
    if (o.more === 2) return quake(c); if (o.more) return flail(c); if (!o.snd) return sling(c);
    // кирка: остриё света сверху, по камню бежит жила, вспыхивает руда — и порода отваливается глыбами
    var w = c.w, h = c.h, u = c.u, d = c.dir, X = c.x, y = h * .5, HIT = .22, T = .82, base = c.piece(), P = cells(c, seeds(c, X, many(c, 1.1, 8, 18), 1.25)), i;
    c.sound('fin-rubble'); c.hitX = X;
    c.slash([X + d * u * 2.6, -u * 1.5, X + d * u * 1.5, -u * 3.1, X, y], {t: .05, dur: .17, w: u * .42, col: ['#ffe0a0', '#ffffff'], wound: 0, side: -d}); c.thrust(X + d * u * .5, -u * 2.4, X, y, {t: HIT - .06, dur: .06, w: u * .16, col: AMB, hole: 0, gl: u * 1.7});
    c.star(X, y, u * 1.5, AMB, HIT, .22); c.bloom(X, y, u * 1.7, AMB[0], HIT, .36); c.sparks(X, y, 34, {t: HIT, v: u * 16, a: -Math.PI / 2, s: 1.1, g: u * 14, col: AMB}); facets(c, X, y, 26, {t: HIT, cols: ROCK, size: u * .15, v: u * 11, a: -Math.PI / 2, s: 1, glow: '#ffb03a'}); c.shock(X, h, u * 3, {t: HIT, life: .5, ry: .22, col: AMB, w: u * .13});
    c.later(HIT, function () { c.shakeList(6, .28, 0); }); jolt(c, base, HIT, 0, u * .16);
    veins(c, P, X, y, HIT, T + .02, {w: u * .085, col: '#ffb03a', dark: '#9a5a10', run: .36, beat: .3}); shine(c, X, y, u * 2.4, AMB, .4, T - .4, 9, true);
    for (i = 0; i < 9; i++) c.glint(w * (i + r(.2, .8)) / 9, h * r(.2, .8), u * r(.4, .75), AMB, r(.36, T - .12), .3);
    tremble(c, base, T, .28, 1.4); hideAt(c, base, T);
    parts(c, P, T, function (q, m, i, at, p) {
      var k = (m[0] - X) / w, f = Math.abs(k); rock(c, q, p, at);
      if (m[1] < h * .5 || f < .16) fly(c, q, at, {dx: (k < 0 ? -1 : 1) * u * (1.3 - f) * r(.5, 1.2), up: u * (1.5 - f * 1.7) * r(.7, 1.2), late: f * .22, rot: r(-50, 50), flip: r(40, 130) * sgn(), hang: .14}); else fall(c, q, at, {dx: r(-.3, .3) * u, late: .04 + f * .3, rot: r(-26, 26)});
    });
    c.star(X, y, u * 1.8, AMB, T - .02, .22);
    c.later(T, function () { c.shakeList(6, .4, 0); facets(c, w * .5, h * .5, 40, {sx: w * .42, cols: ROCK, size: u * .13, v: u * 7, a: -Math.PI / 2, s: 1.4, jit: .2}); smoke(c, 10, {sx: w * .4, y: h, rgb: '214,184,132', al: .2}); dust(c, 40, c.pale ? ['#b3701e', '#8a6a30'] : ['#ffd98a', '#ffb03a', '#fff2cc']); });
  };
  own(N.rubble, .22);
  // кистень и моргенштерн: два удара по дуге, каждый оставляет круг пробоин; после второго строка рушится от него в обе стороны
  function flail(c) {
    var w = c.w, h = c.h, u = c.u, d = c.dir, T = 1.55, hits = [.35, .95], X = [w * (d > 0 ? .3 : .7), w * (d > 0 ? .7 : .3)], ys = [h * .45, h * .55], base = c.piece(), P = cells(c, seeds(c, X[1], many(c, 1.1, 8, 18), 1.2)), col = ['#ff9a3a', '#fff0d0'];
    c.sound('fin-flail'); c.hitX = X[0];
    hits.forEach(function (t, k) {
      var x = X[k], y = ys[k], s = k ? -d : d, big = 1 + k * .3;
      comet(c, [x - s * u * 1.4, -u * 1.7, x - s * u * 4.6, -u * 3.4, x, y], t - .26, .26, u * .36 * big, col);
      c.star(x, y, u * 1.7 * big, col, t, .24); c.bloom(x, y, u * 1.8 * big, col[0], t, .36); c.dent(x, y, u * .9 * big, t, 1.2); pricks(c, x, y, u * .85 * big, 7, t, T, col); c.shock(x, y, u * 2.6 * big, {t: t, life: .46, col: col, w: u * .14, ry: .6});
      facets(c, x, y, 20 + k * 10, {t: t, cols: ROCK, size: u * .14 * big, v: u * 11 * big, glow: '#ff9a3a'}); c.sparks(x, y, 24, {t: t, v: u * 15 * big, g: u * 12, col: col}); c.drops(x, y, 9, {t: t, v: u * 7, size: u * .1});
      veins(c, P, x, y, t, k ? T + .02 : .97, {w: u * (k ? .085 : .05), col: '#ff9a3a', dark: '#9a4a10', run: .3, beat: k ? .34 : 0}); c.later(t, function () { c.shakeList(5 + k * 3, .3, 0); });
    });
    var a = Math.min(4, Math.atan2(u * .5, w * .4) * 57.3), H2 = hits[1] + .02; base.style.transformOrigin = '50% 50%';
    c.anim(base, [{transform: 'rotate(0deg)', offset: 0}, {transform: 'rotate(0deg)', offset: .37}, {transform: 'translateY(' + (u * .12).toFixed(1) + 'px) rotate(' + -d * a + 'deg)', offset: .41, easing: 'cubic-bezier(.3,0,.3,1)'}, {transform: 'rotate(' + -d * a * .7 + 'deg)', offset: .98}, {transform: 'translateY(' + (u * .2).toFixed(1) + 'px) rotate(' + d * a * .9 + 'deg)', offset: 1}], {dur: H2, ease: 'linear'});
    c.later(H2, function () { c.anim(base, [{transform: 'translateY(' + (u * .2).toFixed(1) + 'px) rotate(' + d * a * .9 + 'deg)'}, {transform: 'translateY(0px) rotate(' + d * a * .4 + 'deg)'}], {dur: T - H2, ease: 'cubic-bezier(.2,.8,.3,1)'}); });
    tremble(c, base, T, .3, 1.4); hideAt(c, base, T);
    parts(c, P, T, function (q, m, i, at, p) { var f = Math.abs(m[0] - X[1]) / w, s = m[0] < X[1] ? -1 : 1; rock(c, q, p, at, 1.1); if (f < .2) fly(c, q, at, {dx: s * u * r(.3, 1), up: u * r(.7, 1.5), late: f * .3, rot: r(-60, 60), hang: .12}); else fall(c, q, at, {dx: s * u * r(-.1, .3), late: f * .42, rot: s * r(6, 34), hold: .12}); });
    c.later(T, function () { c.shakeList(6, .44, 0); facets(c, w * .5, h * .6, 36, {sx: w * .42, cols: ROCK, size: u * .13, v: u * 6, a: -Math.PI / 2, s: 1.4, jit: .3}); smoke(c, 10, {sx: w * .4, y: h, rgb: '214,180,132', al: .2}); dust(c, 34, c.pale ? ['#a35a1e', '#8a6a30'] : ['#ffc27a', '#ff9a3a', '#fff0d0']); });
  }
  // праща: камень влетает, от него расходятся кольца трещин, как по льду; середину выбивает прямо на зрителя
  function sling(c) {
    var w = c.w, h = c.h, u = c.u, X = c.x, y = c.y, HIT = .22, T = .85, base = c.piece(), P = cells(c, seeds(c, X, many(c, 1.2, 9, 20), 1.7)), col = ['#d8e0ec', '#ffffff'], i, j, z, rg = [];
    c.sound('fin-sling'); c.hitX = X;
    c.shoot({spr: 'stone', len: u * .62, fly: .2, spin: 1.4, t: HIT - .2, x: X, y: y, arc: .5, tw: u * .2, trail: ['#ffe2b0', '#ffffff']});
    c.star(X, y, u * 1.5, col, HIT, .22); c.bloom(X, y, u * 1.5, '#ffe2b0', HIT, .34); facets(c, X, y, 26, {t: HIT, cols: ROCK, size: u * .13, v: u * 12, glow: '#ffd08a'}); c.sparks(X, y, 24, {t: HIT, v: u * 14, g: u * 11, col: ['#ffe2b0', '#ffffff']});
    c.later(HIT, function () { c.shakeList(4, .24, 0); }); jolt(c, base, HIT, c.dir * u * .14, 0);
    for (i = 0; i < 3; i++) { z = []; for (j = 0; j < 22; j++) z.push(r(.9, 1.1)); rg.push(z); }
    c.paint(function (g, s) {                                 // кольца трещин
      var left = T - HIT - s, beat = left < .3 ? .7 + .3 * Math.sin(left * 38) : 1; g.save(); g.beginPath(); g.rect(-2, 0, w + 4, h); g.clip();
      rg.forEach(function (z, k) {
        if (s < k * .05) return; var q = u * (.5 + k * .75) * eo((s - k * .05) / .16);
        [[5, .16], [2, .5], [.8, 1]].forEach(function (b, n) { g.strokeStyle = n === 2 ? (c.pale ? '#4a3a22' : '#ffffff') : c.pale ? '#8a6a30' : '#ffd9a0'; g.globalAlpha = b[1] * beat * (1 - k * .2); g.lineWidth = u * .035 * b[0]; g.beginPath(); for (var j = 0; j <= 22; j++) { var a = j / 22 * TAU; g[j ? 'lineTo' : 'moveTo'](X + Math.cos(a) * q * z[j % 22], y + Math.sin(a) * q * z[j % 22] * .82); } g.stroke(); });
      }); g.restore();
    }, {wait: HIT, life: T - HIT, add: !c.pale});
    veins(c, P, X, y, HIT, T + .02, {w: u * .055, col: '#ffd08a', dark: '#8a6a30', run: .3, beat: .3}); shine(c, X, y, u * 2.2, ['#ffd9a0', '#ffffff'], .42, T - .42, 10, true); tremble(c, base, T, .26, 1.2); hideAt(c, base, T);
    parts(c, P, T, function (q, m, i, at, p) {
      var k = (m[0] - X) / w, f = Math.abs(k); rock(c, q, p, at, 1.05);
      if (f < .13) c.anim(q, [{transform: T3(0, 0, 0, 0, 1), opacity: 1, easing: 'cubic-bezier(.1,.7,.4,1)'}, {transform: T3(k * w * 1.4 + r(-.3, .3) * u, -u * r(.2, 1.3), r(-70, 70), r(-40, 40), r(1.7, 2.5)), opacity: 1, offset: .42, easing: 'cubic-bezier(.5,0,.9,.6)'}, {transform: T3(k * w * 2, u * r(2.4, 3.6), r(-160, 160), 120, 2.8), opacity: 0}], {delay: at, dur: r(1.4, 1.8), ease: 'linear'});
      else fly(c, q, at, {dx: (k < 0 ? -1 : 1) * u * (1.4 - f) * r(.5, 1.1), up: u * (.9 - f) * r(.5, 1.3), late: f * .26, rot: r(-60, 60)});
    });
    c.star(X, y, u * 1.9, ['#ffd9a0', '#ffffff'], T - .02, .22); c.later(T, function () { c.shakeList(4, .3, 0); facets(c, X, y, 28, {cols: ROCK, size: u * .12, v: u * 9}); dust(c, 30, c.pale ? ['#a8874e', '#6a5a44'] : ['#ffe2b0', '#ffffff', '#d8c49a']); });
  }
  // «Землетрясение»: строка идёт волной на раскалённых трещинах, снизу бьёт свет, плиты подбрасывает всё выше — и они рушатся одна за другой
  function quake(c) {
    var w = c.w, h = c.h, u = c.u, d = c.dir, T = 1.3, n = many(c, .8, 5, 13), P = columns(c, n, .7, .12), base = c.piece(), i, hot = ['#ff8a2a', '#ffe2a0'];
    c.sound('fin-quake'); c.hitX = w * .5; hideAt(c, base, .05); c.later(0, function () { c.shakeList(3, 1.3, 0); });
    c.paint(function (g, s) {                                 // свет из недр под строкой
      var a = cl(s / .5) * (s > T ? 1 - (s - T) / .5 : 1), j, m = 9; for (j = 0; j < m; j++) glow(g, w * (j + .5) / m, h + u * .1, u * (.9 + .35 * Math.sin(s * 11 + j * 2.1)), hot[0], (.55 + .25 * Math.sin(s * 17 + j)) * a, .55);
    }, {life: T + .5, add: !c.pale});
    for (i = 0; i < 6; i++) { var x = w * (i + r(.2, .8)) / 6, t = .1 + i * .19; facets(c, x, h, 9, {t: t, cols: ROCK, size: u * .15, v: u * (6 + i), a: -Math.PI / 2, s: .7, glow: '#ff8a2a'}); c.sparks(x, h, 10, {t: t, v: u * (9 + i), a: -Math.PI / 2, s: .5, col: hot, g: u * 13}); smoke(c, 2, {t: t, x: x, y: h, sx: u * .7, rgb: '214,170,120', al: .18}); }
    parts(c, P, .05, function (q, m, i, at, p) {
      var k = d > 0 ? m[0] / w : 1 - m[0] / w, ph = k * TAU * 1.3, F = [], j, N1 = 13, end = T + k * .34, dur = end + 1.5, dx = r(-.5, .5) * u;
      glaze(c, q, at, 'linear-gradient(0deg,' + rgba(hot[0], c.pale ? .5 : .75) + ',transparent 46%),' + glass(c, c.pale ? '#a08458' : '#d8bd8a', c.pale ? '#4a3a22' : '#6e5636', 1), .3); rims(c, q, p, c.pale ? '#c2560e' : '#ff8a2a', u * .13, at, end + .9);
      for (j = 0; j <= N1; j++) { var z = j / N1, am = u * (.1 + .62 * z * z); F.push({transform: T3(0, -Math.max(-.25, Math.sin(ph - z * 17)) * am, Math.cos(ph - z * 17) * (2 + 8 * z), 0), opacity: 1, offset: z * end / dur, easing: 'ease-in-out'}); }
      F.push({transform: T3(dx * .3, -u * r(.7, 1.3), r(-10, 10), 10), opacity: 1, offset: (end + .22) / dur, easing: 'cubic-bezier(.5,0,.9,.6)'}, {transform: T3(dx, u * r(2.8, 3.8), r(-44, 44), r(30, 90)), opacity: 0, offset: 1}); c.anim(q, F, {delay: at, dur: dur, ease: 'linear'});
    });
    c.later(T, function () { c.shakeList(9, .7, 0); for (i = 0; i < 9; i++) facets(c, w * (i + .5) / 9, h * .8, 7, {t: i * .035, cols: ROCK, size: u * .19, v: u * 10, a: -Math.PI / 2, s: .8, glow: '#ff8a2a'}); c.sparks(w * .5, h, 50, {sx: w * .45, v: u * 14, a: -Math.PI / 2, s: .5, col: hot, life: .9}); smoke(c, 14, {sx: w * .46, y: h, rgb: '222,176,124', al: .24, size: .7, grow: 1.2, life: 1.9}); dust(c, 44, c.pale ? ['#c2560e', '#8a6a30'] : ['#ffb45a', '#ff8a2a', '#ffe2a0']); });
    c.later(2.1, function () { [-1, 1].forEach(function (s) { smokeRing(c, w * .5 + s * w * .16, h + u * .9, u * 1.6, {rgb: '222,184,136', sx: 2.2, sy: .3, vx: s * u * 3, life: 1.6, a: .16}); }); });
  }

  /* ---------- дробящее ---------- */
  var AIR = ['#ffdf9a', '#ffffff'];
  // столб сжатого воздуха падает на строку: кольца одно за другим, внизу — сноп света
  function slam(c, X, R, t, dur, col) {
    c.paint(function (g, s) {
      var k = ei(cl(s / dur)), a = s > dur ? 1 - (s - dur) / .22 : 1, y1 = -c.u * 3.4 + (c.u * 3.4 + c.h * .5) * k, y0 = Math.max(-c.u * 3.8, y1 - c.u * 3.6 * a), G = g.createLinearGradient(0, y0, 0, y1), j;
      G.addColorStop(0, rgba(col[0], 0)); G.addColorStop(.7, rgba(col[0], .4 * a)); G.addColorStop(1, rgba(c.pale ? col[0] : col[1], .95 * a)); g.fillStyle = G; g.beginPath(); g.moveTo(X - R * .55, y0); g.bezierCurveTo(X - R * .5, (y0 + y1) / 2, X - R * .7, y1 - R * .2, X - R, y1); g.lineTo(X + R, y1); g.bezierCurveTo(X + R * .7, y1 - R * .2, X + R * .5, (y0 + y1) / 2, X + R * .55, y0); g.closePath(); g.fill();
      for (j = 0; j < 3; j++) { var q = R * (.75 + j * .12), Y = y1 - c.u * (.3 + j * .75); if (Y < y0) continue; g.strokeStyle = rgba(c.pale ? col[0] : '#ffffff', (.8 - j * .22) * a); g.lineWidth = c.u * .05; g.beginPath(); g.ellipse(X, Y, q, q * .24, 0, 0, 7); g.stroke(); }
      glow(g, X, y1, R * 1.5, col[0], .8 * a, .4);
    }, {wait: t, life: dur + .22, add: !c.pale});
  }
  N.squash = function (c, o) {
    kit(c);
    if (o.big) return pit(c, o);
    // дубина, булава, посох: строку сминает в блин, пыль веером по полу; через миг сжатое распрямляется — плиты подпрыгивают и рушатся
    var w = c.w, h = c.h, u = c.u, X = c.x, HIT = .1, T = .94, base = c.piece(), P = columns(c, many(c, .75, 5, 11), .5, .1), i;
    c.sound('fin-squash'); c.hitX = X;
    slam(c, X, Math.min(u * 1.7, w * .3), 0, HIT, AIR); c.star(X, h * .7, u * 2, AIR, HIT, .24); c.bloom(X, h * .8, u * 2.2, AIR[0], HIT, .38);
    [[4.6, .55, .13], [3, .42, .2]].forEach(function (z, j) { c.shock(X, h, Math.min(w * .62, u * z[0] * 1.3), {t: HIT + j * .05, life: z[1], ry: .16, col: AIR, w: u * z[2]}); });
    [-1, 1].forEach(function (s) { c.puff(X + s * u, h, 9, {t: HIT, vx: s * u * 9, v: u * 3, vy: -u * .5, sx: u * .5, size: u * .3, grow: u * .8, rgb: '226,204,164', al: .2, life: .9}); c.sparks(X, h * .9, 18, {t: HIT, v: u * 20, a: s > 0 ? -.12 : Math.PI + .12, s: .22, g: u * 6, col: AIR}); facets(c, X + s * u * .5, h, 12, {t: HIT, cols: ROCK, size: u * .12, v: u * 12, a: s > 0 ? -.4 : Math.PI + .4, s: .4}); });
    c.later(HIT, function () { c.shakeList(7, .32, 0); });
    base.style.transformOrigin = X.toFixed(0) + 'px ' + h + 'px'; glaze(c, base, HIT, 'linear-gradient(0deg,' + rgba(c.pale ? '#a8874e' : '#ffe2a8', .9) + ',' + rgba('#b08a4c', .5) + ')', .05);
    c.anim(base, [{transform: 'scale(1,1)', offset: 0}, {transform: 'scale(1,1)', offset: .1}, {transform: 'scale(1.05,.1)', offset: .15, easing: 'cubic-bezier(.2,.8,.3,1)'}, {transform: 'scale(1.03,.2)', offset: .24, easing: 'ease-in-out'}, {transform: 'scale(1.035,.13)', offset: .4}, {transform: 'scale(1.03,.16)', offset: .8, easing: 'cubic-bezier(.5,0,1,.5)'}, {transform: 'scale(1.045,.07)', offset: 1}], {dur: T, ease: 'linear'});
    seam(c, line([0, h * .93], [w, h * .93], 20), HIT, T + .02, {w: u * .13, col: '#ffcf7a', dark: '#a0702a', dur: .06, cool: .5, beat: .34, even: true}); tremble(c, base, T, .3, 1.6); hideAt(c, base, T);
    parts(c, P, T, function (q, m, i, at, p) {
      var k = (m[0] - X) / w, f = Math.abs(k), up = u * (1.9 - f * 1.5) * r(.8, 1.15), dx = (k < 0 ? -1 : 1) * u * r(.2, .7), rot = (k < 0 ? -1 : 1) * r(4, 22); q.style.transformOrigin = m[0].toFixed(0) + 'px ' + h + 'px'; rock(c, q, p, at, 1.15);
      function X5(x, y, a, sy) { return 'translate(' + x.toFixed(0) + 'px,' + y.toFixed(0) + 'px) rotate(' + a.toFixed(0) + 'deg) scale(' + (1 / Math.sqrt(sy)).toFixed(2) + ',' + sy.toFixed(2) + ')'; }
      c.anim(q, [{transform: 'translate(0px,0px) rotate(0deg) scale(1.03,.08)', opacity: 1, easing: 'cubic-bezier(.1,.7,.4,1)'}, {transform: X5(dx * .6, -up, rot * .5, 1.35), opacity: 1, offset: .17, easing: 'ease-out'}, {transform: X5(dx * .8, -up * 1.08, rot * .8, .94), opacity: 1, offset: .3, easing: 'cubic-bezier(.5,0,.9,.6)'}, {transform: X5(dx * 1.4, u * r(2.6, 3.6), rot * 2.4, 1), opacity: 0}], {delay: at + f * .2, dur: r(1.7, 2), ease: 'linear'});
    });
    c.later(T, function () { c.shakeList(6, .4, 0); for (i = 0; i < 7; i++) { c.sparks(w * (i + .5) / 7, h, 6, {v: u * 12, a: -Math.PI / 2, s: .4, col: AIR, g: u * 13}); facets(c, w * (i + .5) / 7, h, 5, {cols: ROCK, size: u * .13, v: u * 9, a: -Math.PI / 2, s: .6}); } smoke(c, 9, {sx: w * .42, y: h, rgb: '226,204,164', al: .2}); dust(c, 34, c.pale ? ['#a8874e', '#7a6034'] : ['#ffe2a8', '#ffcf7a', '#ffffff']); });
  };
  own(N.squash, .1);
  // молот, кувалда, валун: удар проминает строку воронкой, по ней текут горячие трещины, края вздымает и роняет; hue — удар духовным оружием
  function pit(c, o) {
    var w = c.w, h = c.h, u = c.u, X = c.x, HIT = .1, T = .48, n = many(c, 1, 7, 15), P = columns(c, n, .25, .06), base = c.piece(), hot = o.hue || ['#ff9a3a', '#fff0c8'], R = Math.min(u * 2.6, w * .34), deep = u * 1.15, FOG = o.hue ? '190,176,236' : '226,196,150';
    c.sound('fin-smash'); c.hitX = X;
    if (o.rock) {                                           // валун: гранёная глыба валится сверху и разлетается об строку
      var B = [], i; for (i = 0; i < 9; i++) B.push([i / 9 * TAU, r(.82, 1.05)]);
      c.paint(function (g, s) { var k = ei(s / HIT), y = -u * 4.6 + (u * 4.6 + h * .1) * k, q = u * 1.25; g.translate(X - u * 1.6 * (1 - k), y); g.rotate(k * 1.4); B.forEach(function (b, j) { var e = B[(j + 1) % 9]; g.fillStyle = ROCK[[0, 1, 1, 2, 2, 2, 1, 1, 0][j]]; g.beginPath(); g.moveTo(-q * .1, -q * .12); g.lineTo(Math.cos(b[0]) * q * b[1], Math.sin(b[0]) * q * b[1]); g.lineTo(Math.cos(e[0]) * q * e[1], Math.sin(e[0]) * q * e[1]); g.closePath(); g.fill(); }); }, {life: HIT + .02});
      comet(c, [X - u * 1.6, -u * 4.8, X - u * .8, -u * 2.2, X, h * .4], 0, HIT, u * .8, ['#e8d2a4', '#ffffff']);
    } else slam(c, X, Math.min(u * 2.1, w * .34), 0, HIT, hot);
    c.star(X, h * .6, u * 2.8, hot, HIT, .28); c.bloom(X, h * .7, u * 3, hot[0], HIT, .46); [[1, .6, .2], [.62, .46, .3]].forEach(function (z, j) { c.shock(X, h * .9, Math.min(w * .7, u * 7) * z[0], {t: HIT + j * .06, life: z[1], ry: .2, col: hot, w: u * z[2]}); });
    facets(c, X, h * .7, 46, {t: HIT, cols: o.hue ? ['#ffffff', hot[0], '#6a5aa0'] : ROCK, size: u * .19, v: u * 15, a: -Math.PI / 2, s: 1.2, glow: hot[0]}); c.sparks(X, h * .7, 50, {t: HIT, v: u * 20, a: -Math.PI / 2, s: 1.3, col: hot, g: u * 13, life: .8}); [-1, 1].forEach(function (s) { c.puff(X + s * u, h, 8, {t: HIT, vx: s * u * 11, v: u * 3, vy: -u, size: u * .4, grow: u, rgb: FOG, al: .22, life: 1.1}); });
    c.later(HIT, function () { c.shakeList(12, .5, 0); }); hideAt(c, base, HIT);
    c.paint(function (g, s) { var a = s < T - HIT ? 1 : 1 - (s - T + HIT) / .3; glow(g, X, h * .7 + deep * .8, R * 1.2, hot[0], .8 * a, .5); glow(g, X, h * .7 + deep * .8, R * .5, hot[1], .7 * a, .5); }, {wait: HIT, life: T - HIT + .3, add: !c.pale});
    parts(c, P, HIT, function (q, m, i, at, p) {
      var k = (m[0] - X) / R, g1 = Math.exp(-k * k * 1.1), dy = deep * g1 - u * .22 * Math.exp(-Math.pow(Math.abs(k) - 1.5, 2) * 3), sl = Math.atan(-2.2 * k * deep / R * g1) * 57.3, f = Math.abs(m[0] - X) / w, s = m[0] < X ? -1 : 1;
      glaze(c, q, at, o.hue ? glass(c, hot[1], hot[0], 1.1) : glass(c, c.pale ? '#a08458' : '#d8bd8a', c.pale ? '#4a3a22' : '#6e5636', 1.15)); rims(c, q, p, c.pale ? '#c2560e' : hot[0], u * .13, at, 1.5);
      c.anim(q, [{transform: T3(0, 0, 0, 0), opacity: 1, offset: 0, easing: 'cubic-bezier(.05,.9,.3,1)'}, {transform: T3(-k * g1 * u * .2, dy * 1.12, sl, 0), opacity: 1, offset: .05, easing: 'ease-in-out'}, {transform: T3(-k * g1 * u * .2, dy, sl * .9, 0), opacity: 1, offset: .16 + f * .06, easing: 'cubic-bezier(.1,.7,.4,1)'},
        {transform: T3(s * u * (1.3 - f) * r(.6, 1.2), -u * (2 * g1 + .5) * r(.7, 1.1), s * r(14, 50), r(20, 60)), opacity: 1, offset: .36 + f * .05, easing: 'cubic-bezier(.5,0,.85,.55)'}, {transform: T3(s * u * (2 - f), u * r(2.6, 3.7), s * r(60, 150), r(110, 240)), opacity: 0, offset: 1}], {delay: at, dur: r(2.2, 2.5), ease: 'linear'});
    });
    c.later(T, function () { c.shakeList(6, .4, 0); facets(c, X, h, 34, {sx: R, cols: ROCK, size: u * .15, v: u * 11, a: -Math.PI / 2, s: .9}); c.sparks(X, h, 26, {sx: R, v: u * 13, a: -Math.PI / 2, s: .7, col: hot, life: .9}); smoke(c, 12, {x: X, sx: R * 1.3, y: h, rgb: FOG, al: .22, size: .7, grow: 1.1}); dust(c, 40, c.pale ? ['#c2560e', '#7a6034'] : [hot[0], hot[1], '#ffd08a']); });
  }

  /* ---------- кулак, нога, голова, щит, волна ---------- */
  var FIST = ['#ffc84a', '#fff8dc'];
  function gold(c, q, at, k) { glaze(c, q, at, glass(c, c.pale ? '#b8862a' : '#ffdc8a', c.pale ? '#6a4a14' : '#b07a2a', k || 1.05), .06); }
  // строка улетает вдаль и там вспыхивает звёздочкой
  function twinkle(c, x, y, t) { var u = c.u; c.star(x, y, u * .9, FIST, t, .24); c.glint(x, y, u * 2.1, FIST, t, .5, 0); c.bloom(x, y, u * 1.1, FIST[0], t, .5); }
  function speed(c, x, y, tx, ty, t, n, col) {                 // струи воздуха вслед улетающей строке
    var L = [], i, dx = tx - x, dy = ty - y; for (i = 0; i < n; i++) L.push([r(-1, 1), r(0, .22), r(.5, 1)]);
    c.paint(function (g, s) { L.forEach(function (l) { var q = cl((s - l[1]) / .42), b = Math.max(0, q - .4 * l[2]), sp = c.w * .3 * l[0], a = Math.sin(Math.PI * q); if (q <= 0 || q >= 1) return; function P(z) { return [x + sp * (1 - z) + dx * z, y + dy * z + Math.abs(l[0]) * c.u * .2]; } trail(g, [P(b), P((b + q) / 2), P(q)], c.u * .13 * l[2] * (1.2 - q), c.pale ? '#b8862a' : col, .9 * a); }); }, {wait: t, life: .7, add: !c.pale});
  }
  N.launch = function (c, o) {
    kit(c);
    if (o.dir) return gust(c); if (o.up) return kick(c); if (o.far === 1.1) return shield(c); if (o.far) return butt(c);
    // кулак: строка складывается вокруг удара, уносится вдаль и гаснет звёздочкой
    var w = c.w, h = c.h, u = c.u, d = c.dir, X = c.x = w * .5, y = h * .5, GO = .16, FAR = 1.02, tx = d * Math.min(w * .22, u * 4.4), ty = -u * 2.4, P = c.cut([[[X, -2], [X, h + 2]]]);
    c.sound('fin-launch'); c.hitX = X;
    c.star(X, y, u * 2.4, FIST, 0, .26); c.star(X, y, u * 1.4, FIST, .05, .24); c.bloom(X, y, u * 2.4, FIST[0], 0, .42); c.shock(X, y, u * 3.4, {t: .01, life: .46, col: FIST, w: u * .2, ry: .75}); c.sparks(X, y, 34, {t: .01, v: u * 17, g: u * 9, col: FIST}); facets(c, X, y, 14, {t: .01, cols: GOLD, size: u * .11, v: u * 11}); c.later(.02, function () { c.shakeList(7, .3, 0); });
    parts(c, P, 0, function (q, m, i, at, p) {
      var s = m[0] < X ? -1 : 1; q.style.transformOrigin = X.toFixed(0) + 'px ' + y.toFixed(0) + 'px'; glaze(c, q, 0, 'linear-gradient(' + (s < 0 ? 270 : 90) + 'deg,' + rgba(c.pale ? '#c98a1e' : '#fff0c0', .8) + ',transparent 34%),' + glass(c, c.pale ? '#b8862a' : '#ffdc8a', c.pale ? '#6a4a14' : '#b07a2a', 1), .05);
      function X6(x, yy, z, ry, a) { return 'perspective(' + (w * .8).toFixed(0) + 'px) translate(' + x.toFixed(0) + 'px,' + yy.toFixed(0) + 'px) scale(' + z + ') rotate(' + a.toFixed(0) + 'deg) rotateY(' + (s * ry).toFixed(0) + 'deg)'; }
      c.anim(q, [{transform: X6(0, 0, 1, 0, 0), opacity: 1, offset: 0, easing: 'cubic-bezier(.05,.9,.3,1)'}, {transform: X6(0, 0, .96, 44, 0), opacity: 1, offset: .13, easing: 'cubic-bezier(.4,0,.8,.5)'}, {transform: X6(tx * .35, ty * .42, .5, 62, d * 10), opacity: 1, offset: .5, easing: 'cubic-bezier(.2,.4,.5,1)'}, {transform: X6(tx, ty, .05, 70, d * 34), opacity: 1, offset: .97}, {transform: X6(tx, ty, .02, 70, d * 40), opacity: 0, offset: 1}], {dur: FAR, ease: 'linear'});
    });
    speed(c, X, y, X + tx, y + ty, GO, 18, '#ffe08a'); twinkle(c, X + tx, y + ty, FAR - .03); c.later(FAR, function () { dust(c, 22, c.pale ? ['#b8862a', '#8a6018'] : ['#ffe08a', '#ffffff', '#ffc84a'], {x: X + tx, sx: u * 1.6}); }); dust(c, 20, c.pale ? ['#b8862a'] : ['#ffe08a', '#fff8dc'], {t: .2});
  };
  own(N.launch, .02);
  // нога: подсекает снизу, строка взмывает кувырком и пропадает в вышине
  function kick(c) {
    var w = c.w, h = c.h, u = c.u, d = c.dir, X = c.x, q = c.piece(), up = -u * 4.6, k, F = [], n = 9;
    c.sound('fin-kick'); c.hitX = X;
    c.slash([X - d * u * 2.6, h + u * 1.6, X + d * u * .6, h + u * 2.1, X + d * u * 1.5, -u * 2.2], {w: u * .9, dur: .15, col: FIST, wound: 0, side: d}); c.star(X, h, u * 2.1, FIST, .02, .26); c.bloom(X, h, u * 2.2, FIST[0], .02, .4); c.sparks(X, h, 34, {t: .02, v: u * 18, a: -Math.PI / 2, s: .7, col: FIST, g: u * 12}); c.shock(X, h, u * 3, {t: .02, life: .46, ry: .3, col: FIST, w: u * .18}); facets(c, X, h, 16, {t: .02, cols: GOLD, size: u * .12, v: u * 12, a: -Math.PI / 2, s: .7}); c.later(.02, function () { c.shakeList(6, .28, 0); });
    gold(c, q, .02, 1.1);
    for (k = 0; k <= n; k++) { var z = k / n, e = 1 - Math.pow(1 - z, 1.8); F.push({transform: 'translate(' + (d * u * 1.4 * e).toFixed(0) + 'px,' + (up * e).toFixed(0) + 'px) perspective(500px) rotateX(' + (z * 900).toFixed(0) + 'deg) rotate(' + (d * -13 * Math.min(1, z * 4) * (1 - z)).toFixed(0) + 'deg) scale(' + (1 - .93 * Math.pow(z, 1.3)).toFixed(3) + ')', opacity: k === n ? 0 : 1, offset: z}); }
    c.anim(q, F, {delay: .02, dur: 1.15, ease: 'linear'}); speed(c, w * .5, h * .5, w * .5 + d * u * 1.4, h * .5 + up, .12, 20, '#ffe08a'); for (k = 0; k < 4; k++) c.shock(X + d * u * .25 * k, -u * .7 * k, u * (1.9 - k * .35), {t: .1 + k * .07, life: .45, ry: .24, col: FIST, w: u * .08}); twinkle(c, w * .5 + d * u * 1.4, h * .5 + up, 1.12); dust(c, 26, c.pale ? ['#b8862a', '#8a6018'] : ['#ffe08a', '#fff8dc'], {t: .2});
  }
  // головой: искры из глаз — две звезды, звёздочки по кругу, строка сминается гармошкой, шатается и валится на спину
  function butt(c) {
    var w = c.w, h = c.h, u = c.u, d = c.dir, X = d > 0 ? w * .14 : w * .86, P = columns(c, many(c, .7, 5, 10), .1, .05), base = c.piece();
    c.sound('fin-headbutt'); c.hitX = X;
    c.star(X, h * .5, u * 2.5, FIST, 0, .3); c.star(X, h * .5, u * 1.6, ['#ff7a5a', '#fff0e0'], .06, .26); c.bloom(X, h * .5, u * 2.4, FIST[0], 0, .42); c.later(.02, function () { c.shakeList(7, .32, 0); }); hideAt(c, base, .02);
    c.paint(function (g, s) {
      var j, i, a = Math.min(1, s / .1, (1.35 - s) / .3);
      for (j = 0; j < 6; j++) { var b = j / 6 * TAU + s * 5, x = X + d * u * .8 + Math.cos(b) * u * 1.7, y = -u * .75 + Math.sin(b) * u * .42, z = u * (.2 + .1 * Math.sin(b)); glow(g, x, y, z * 2.6, FIST[0], .7 * a); g.fillStyle = c.pale ? rgba('#b8862a', a) : rgba('#fffbe6', a); g.beginPath(); for (i = 0; i < 10; i++) { var e = i / 10 * TAU + s * 3, m = i % 2 ? z * .42 : z; g[i ? 'lineTo' : 'moveTo'](x + Math.cos(e) * m, y + Math.sin(e) * m); } g.fill(); }
    }, {wait: .12, life: 1.35, add: !c.pale});
    c.sparks(X, h * .5, 30, {t: .01, v: u * 18, a: d > 0 ? 0 : Math.PI, s: .8, col: FIST, g: u * 9}); facets(c, X, h * .5, 16, {t: .01, cols: GOLD, size: u * .12, v: u * 12, a: d > 0 ? -.3 : Math.PI + .3, s: .8}); c.shock(X, h * .5, u * 3.4, {t: .01, life: .5, col: FIST, w: u * .18, ry: .8});
    parts(c, P, .02, function (q, m, i, at, p) {
      var k = d > 0 ? m[0] / w : 1 - m[0] / w, sq = d * (1 - k) * w * .26, z = i % 2 ? 1 : -1; gold(c, q, at); rims(c, q, p, c.pale ? '#c98a1e' : '#ffd05a', u * .09, at, 1.4);
      c.anim(q, [{transform: T3(0, 0, 0, 0), opacity: 1, offset: 0, easing: 'cubic-bezier(.05,.9,.3,1)'}, {transform: T3(sq, z * u * .14, z * 13, 0), opacity: 1, offset: .08 + k * .05, easing: 'ease-in-out'}, {transform: T3(sq * .7 + d * u * .3, z * u * .06 - u * .1, z * 5, 0), opacity: 1, offset: .24, easing: 'ease-in-out'}, {transform: T3(sq * .85 + d * u * .7, -u * .16, z * 9 + d * 5, 0), opacity: 1, offset: .4 + k * .05, easing: 'cubic-bezier(.5,0,.9,.6)'}, {transform: T3(sq + d * u * r(1, 2.2), u * r(2.6, 3.4), d * r(30, 80), r(40, 120)), opacity: 0, offset: 1}], {delay: at, dur: 2.2, ease: 'linear'});
    });
    dust(c, 30, c.pale ? ['#b8862a', '#8a6018'] : ['#ffe08a', '#fff8dc', '#ffc84a'], {t: .3, vx: d * u});
  }
  // щит: стена света с кромкой, как у щита, сносит строку; столбцы сминает о неё и вышибает за край
  function shield(c) {
    var w = c.w, h = c.h, u = c.u, d = c.dir, P = columns(c, many(c, .75, 5, 11), .3, .08), base = c.piece(), col = ['#8fb8ff', '#ffffff'], run = .34;
    c.sound('fin-bash'); c.hitX = d > 0 ? u : w - u; hideAt(c, base, .02);
    c.paint(function (g, s) {
      var x = (d > 0 ? 0 : w) + d * (-u * 1.2 + (w + u * 2.4) * (1 - Math.pow(1 - cl(s / run), 1.7))), a = s > run ? 1 - (s - run) / .3 : 1, H1 = h * .5 + u * 1.1, j; g.translate(x, h * .5); g.scale(d, 1);
      [[1.5, .16], [1.12, .34], [1, .5]].forEach(function (z, i) { var G = g.createLinearGradient(-u * 1.8, 0, u * .5, 0); G.addColorStop(0, rgba(col[0], 0)); G.addColorStop(1, rgba(i === 2 && !c.pale ? '#dfeaff' : col[0], z[1] * a)); g.fillStyle = G; g.beginPath(); g.moveTo(-u * 1.8, -H1 * z[0] * .8); g.quadraticCurveTo(u * .2, -H1 * z[0], u * .5 * z[0], 0); g.quadraticCurveTo(u * .2, H1 * z[0], -u * 1.8, H1 * z[0] * .8); g.closePath(); g.fill(); });
      [[.3, .3], [.12, .8], [.045, 1]].forEach(function (z, i) { g.strokeStyle = rgba(i === 2 ? (c.pale ? '#2f4a7e' : '#ffffff') : col[0], z[1] * a); g.lineWidth = u * z[0]; g.beginPath(); g.moveTo(-u * .5, -H1); g.quadraticCurveTo(u * .95, 0, -u * .5, H1); g.stroke(); }); for (j = -1; j < 2; j++) glow(g, u * .2 - Math.abs(j) * u * .4, j * H1 * .6, u * .5, '#ffffff', .8 * a);
    }, {life: run + .3, add: !c.pale});
    c.star(c.hitX, h * .5, u * 2, col, .02, .24); c.later(.02, function () { c.shakeList(7, .34, 0); });
    parts(c, P, .02, function (q, m, i, at, p) {
      var k = d > 0 ? m[0] / w : 1 - m[0] / w, t = run * (1 - Math.pow(1 - cl((k * w + u * 1.2) / (w + u * 2.4)), 1 / 1.7)), up = r(-.3, 1.6), dur = 1.9, push = d * ((1 - k) * w * .42 + u * r(.8, 2.4)); glaze(c, q, at, glass(c, c.pale ? '#6a86bc' : '#cfe0ff', c.pale ? '#33456c' : '#4f7ce0', 1.1)); rims(c, q, p, c.pale ? '#46619a' : '#9fc4ff', u * .1, at + t, 1.2);
      c.anim(q, [{transform: T3(0, 0, 0, 0), opacity: 1, offset: 0}, {transform: T3(0, 0, 0, 0), opacity: 1, offset: Math.max(.01, t / dur), easing: 'cubic-bezier(.08,.8,.35,1)'}, {transform: T3(push * .8, -u * up * .8, d * r(-30, 60), r(-40, 60)), opacity: 1, offset: t / dur + .2, easing: 'linear'}, {transform: T3(push * .95, -u * up * .85, d * r(20, 80), r(-60, 90)), opacity: 1, offset: t / dur + .34, easing: 'cubic-bezier(.5,0,.85,.55)'}, {transform: T3(push * 1.2, u * r(2.6, 3.6), d * r(90, 240), r(150, 320)), opacity: 0, offset: 1}], {delay: at, dur: dur, ease: 'linear'});
      c.sparks(m[0], h * .5, 5, {t: at + t, v: u * 14, a: d > 0 ? -.2 : Math.PI + .2, s: .8, col: col, g: u * 9});
    });
    facets(c, w * .5, h * .5, 34, {t: .16, sx: w * .4, cols: STEEL, size: u * .11, v: u * 11, a: d > 0 ? -.4 : Math.PI + .4, s: .7, jit: .16}); dust(c, 36, c.pale ? ['#46619a', '#6a86bc'] : ['#cfe0ff', '#8fb8ff', '#ffffff'], {t: .2, vx: d * u * 2});
  }
  // «Волна грома»: валы сжатого воздуха один за другим сметают строку, столбцы отрывает и уносит
  function gust(c) {
    var w = c.w, h = c.h, u = c.u, d = c.dir, P = columns(c, many(c, .95, 6, 14), .5, .1), base = c.piece(), col = ['#8fc0ff', '#ffffff'], run = .5, i;
    c.sound('fin-wave'); c.hitX = d > 0 ? u * .5 : w - u * .5; hideAt(c, base, .02); c.later(.02, function () { c.shakeList(8, .5, 0); });
    for (i = 0; i < 5; i++) (function (i) {
      var R0 = u * (1.7 - i * .12), z = [], j; for (j = 0; j < 12; j++) z.push(r(-.05, .05));
      c.paint(function (g, s) {
        var k = s / (run + .16), x = (d > 0 ? 0 : w) + d * (-u + (w + u * 3) * (1 - Math.pow(1 - k, 1.6))), a = Math.min(1, s / .05) * (k > .75 ? (1 - k) / .25 : 1) * (1 - i * .15), H1 = (h * .5 + R0) * (.8 + .35 * k), W1 = u * (.9 - i * .1); g.translate(x, h * .5); g.scale(d, 1);
        function arc() { g.beginPath(); for (var j = 0; j <= 11; j++) { var b = j / 11 * 2 - 1; g[j ? 'lineTo' : 'moveTo'](-b * b * W1 * 1.6 + z[j] * u, b * H1); } }
        var G = g.createLinearGradient(-u * 1.8, 0, u * .1, 0); G.addColorStop(0, rgba(col[0], 0)); G.addColorStop(1, rgba(col[0], .3 * a)); g.fillStyle = G; arc(); g.lineTo(-u * 2.6, H1 * .7); g.lineTo(-u * 2.6, -H1 * .7); g.closePath(); g.fill(); g.lineJoin = 'round';
        [[.34, .2, col[0]], [.14, .6, col[0]], [.045, 1, c.pale ? '#2f5a9e' : '#ffffff']].forEach(function (q) { g.strokeStyle = rgba(q[2], q[1] * a); g.lineWidth = u * q[0] * (1 - i * .1); arc(); g.stroke(); });
      }, {wait: .01 + i * .085, life: run + .16, add: !c.pale});
    })(i);
    c.bloom(c.hitX, h * .5, u * 2.4, col[0], .01, .4);
    parts(c, P, .02, function (q, m, i, at, p) {
      var k = d > 0 ? m[0] / w : 1 - m[0] / w, t = run * (1 - Math.pow(1 - k * .82, 1 / 1.6)) + .02, dur = 2, fx = d * (u * r(2.4, 4.6) + (1 - k) * w * .3), up = u * r(-.4, 2.2); glaze(c, q, at, glass(c, c.pale ? '#6a92c8' : '#cfe4ff', c.pale ? '#2f4a7e' : '#4a86e8', 1.1)); rims(c, q, p, c.pale ? '#3f68ac' : '#9fd0ff', u * .1, at + t, 1.2);
      c.anim(q, [{transform: T3(0, 0, 0, 0), opacity: 1, offset: 0}, {transform: T3(-d * u * .06, 0, -d * 3, 0), opacity: 1, offset: t / dur, easing: 'cubic-bezier(.1,.7,.4,1)'}, {transform: T3(fx * .62, -up * .8, d * r(30, 90), r(-90, 90)), opacity: 1, offset: t / dur + .2, easing: 'linear'}, {transform: T3(fx * .8, -up, d * r(80, 160), r(-160, 160)), opacity: 1, offset: t / dur + .34, easing: 'cubic-bezier(.4,0,.85,.55)'}, {transform: T3(fx, u * r(1.8, 3.4), d * r(180, 360), r(-300, 300), .8), opacity: 0, offset: 1}], {delay: at, dur: dur, ease: 'linear'});
    });
    for (i = 0; i < 7; i++) { var x = w * (d > 0 ? i + .5 : 6.5 - i) / 7, t = .05 + i * .05; facets(c, x, h * .6, 5, {t: t, cols: STEEL, size: u * .11, v: u * 12, a: d > 0 ? -.4 : Math.PI + .4, s: .6}); c.sparks(x, h * .5, 6, {t: t, v: u * 17, a: d > 0 ? -.1 : Math.PI + .1, s: .5, col: col, g: u * 7}); } dust(c, 40, c.pale ? ['#3f68ac', '#6a92c8'] : ['#cfe4ff', '#8fc0ff', '#ffffff'], {t: .16, vx: d * u * 3});
  }

  /* ---------- когтистая лапа ---------- */
  // четыре длинных изогнутых разреза одним движением, между ними строка виснет лентами и расползается
  N.claws = function (c) {
    kit(c);
    var w = c.w, h = c.h, u = c.u, d = c.dir, T = .3, X = w * .5, gap = Math.min(w * .15, u * 1.25), lean = Math.min(h * 1.5, w * .14), base = c.piece(), K = [], i, col = ['#ff5a3a', '#fff0e2'];
    c.sound('fin-claws'); c.hitX = X;
    for (i = 0; i < 4; i++) (function (i) {
      var x = X + (i - 1.5) * gap, bow = d * u * .5, t = .03 + i * .022, A = [x + d * lean * .6, -u * .15], B = [x - d * lean * .6, h + u * .15], e = [A[0] + d * u * 1.3, A[1] - u * 1.3, x + bow * 1.6, h * .5, B[0] - d * u * 1.1, B[1] + u * 1.1];
      c.slash(e, {t: t, dur: .11, w: u * .32, col: ['#ffb49a', '#ffffff'], wound: 0, side: d}); K.push(curve([A[0], A[1], x + bow, h * .5, B[0], B[1]], 10)); seam(c, K[i], t + .03, T + .3, {w: u * .24, col: '#ff3a24', dark: '#a3141c', dur: .06, cool: .3, core: '#fff2e4'});
      c.sparks(B[0], B[1], 9, {t: t + .08, v: u * 14, a: Math.PI / 2 + d * .5, s: .5, col: col, g: u * 9}); c.drops(x, h * .6, 8, {t: t + .06, v: u * 7, a: Math.PI / 2 + d * .5, s: .8, size: u * .11});
    })(i);
    c.bloom(X, h * .5, u * 2.2, '#ff6a4a', .06, .36); c.later(.06, function () { c.shakeList(6, .28, 0); }); jolt(c, base, .06, -d * u * .16, u * .1); hideAt(c, base, T);
    var E = [[[0, 0], [0, h]]].concat(K.map(function (k) { return k.map(function (p) { return [Math.max(0, Math.min(w, p[0])), Math.max(0, Math.min(h, p[1]))]; }); }), [[[w, 0], [w, h]]]), P = []; for (i = 0; i < 5; i++) P.push(E[i].concat(E[i + 1].slice().reverse()));
    parts(c, P, T, function (q, m, i, at, p) {
      var s = i < 2 ? -1 : i > 2 ? 1 : sgn(); glaze(c, q, at, glass(c, c.pale ? '#b8423a' : '#ff9a84', c.pale ? '#5e1014' : '#a01c26', 1.1)); rims(c, q, p, c.pale ? '#a3141c' : '#ff5a3a', u * .13, at, 1.5);
      if (i > 0 && i < 4) c.anim(q, [{transform: 'translate(0px,0px) perspective(300px) rotate(0deg) rotateY(0deg)', opacity: 1, easing: 'cubic-bezier(.1,.8,.3,1)'}, {transform: 'translate(' + (s * u * .3).toFixed(0) + 'px,' + (u * .3).toFixed(0) + 'px) perspective(300px) rotate(' + (s * 7) + 'deg) rotateY(' + (s * 52) + 'deg)', opacity: 1, offset: .26, easing: 'ease-in-out'}, {transform: 'translate(' + (-s * u * .1).toFixed(0) + 'px,' + (u * .6).toFixed(0) + 'px) perspective(300px) rotate(' + (-s * 12) + 'deg) rotateY(' + (-s * 40) + 'deg)', opacity: 1, offset: .5, easing: 'cubic-bezier(.5,0,.85,.6)'}, {transform: 'translate(' + (s * u * .5).toFixed(0) + 'px,' + (u * r(2.6, 3.4)).toFixed(0) + 'px) perspective(300px) rotate(' + (s * 40) + 'deg) rotateY(' + (s * 160) + 'deg)', opacity: 0}], {delay: at + i * .05, dur: r(1.8, 2.2), ease: 'linear'});
      else {                                                 // крайние куски виснут на своём углу и срываются
        var a = Math.min(24, Math.atan2(u * 1.8, w * .36) * 57.3) * s; q.style.transformOrigin = (s < 0 ? 0 : w) + 'px 0px';
        c.anim(q, [{transform: 'translate(0px,0px) rotate(0deg)', opacity: 1, easing: 'cubic-bezier(.4,0,.6,1)'}, {transform: 'translate(' + (s * u * .1).toFixed(0) + 'px,0px) rotate(' + -a + 'deg)', opacity: 1, offset: .24, easing: 'ease-in-out'}, {transform: 'translate(' + (s * u * .1).toFixed(0) + 'px,' + (u * .05).toFixed(0) + 'px) rotate(' + -a * .76 + 'deg)', opacity: 1, offset: .44, easing: 'cubic-bezier(.5,0,.9,.6)'}, {transform: 'translate(' + (s * u * .3).toFixed(0) + 'px,' + (u * 3.2).toFixed(0) + 'px) rotate(' + -a * 2 + 'deg)', opacity: 0}], {delay: at + .06, dur: 2.1, ease: 'linear'});
      }
    });
    c.later(T, function () { K.forEach(function (k) { sheet(c, k, 0, .3, col, u * .8); c.sparks(k[5][0], k[5][1], 8, {v: u * 9, col: col, g: u * 9}); }); facets(c, X, h * .5, 18, {sx: gap * 2, cols: BLOOD, size: u * .11, v: u * 7}); c.drops(X, h * .7, 18, {v: u * 5, a: Math.PI / 2, s: 1.2, size: u * .11}); dust(c, 30, c.pale ? ['#b8423a', '#7a1015'] : ['#ff8a70', '#ff3a24', '#ffd9c8'], {x: X, sx: gap * 3}); });
  };
  own(N.claws, .06);
})();
