/* Заставка «Звездочёт»: ночь, обсерватория на холме, над ней — кольца небесной сферы, пока пустые и тёмные.
   Приход: из телескопа к кольцу бежит луч, кольцо проступает золотом, на нём загорается планета цвета игрока и занимает
   своё место. Все в сборе — в середине сферы складывается знак. Финал: кольца раскрываются навстречу залу, планеты
   идут по кругу всё быстрее, небо светлеет. Рисунок — на SceneKit, общая часть — static/ritual-paint.js. */
(function () {
  'use strict';
  const P = window.RitualPaint, K = window.SceneKit;
  if (!P) return;
  const {TAU, mix, cl, smooth, rng, rgba, tint, add, fog, sky, glow, nebula, stars, star, ridge, pine, traveler, motes} = K;
  const X = 800, Y = 352, TILT = -.16, RAY = 260, RING = 520, LIT = 1150;
  const SCOPE = {x: 372, y: 640};                                             // конец трубы телескопа
  const out = v => 1 - Math.pow(1 - cl(v), 3);

  P.intro('orrery', {name: 'Звездочёт', label: 'Планеты участников', art(n) {
    const rnd = rng(77 + n), step = n > 1 ? 300 / (n - 1) : 0;
    // кольца изнутри наружу; игроки — через одного слева и справа, чтобы имена не толпились
    const place = Array.from({length: n}, (_, i) => {
      const left = i % 2 === 0, row = i >> 1, many = left ? Math.ceil(n / 2) : Math.floor(n / 2), q = many > 1 ? row / (many - 1) : .5;
      return {rx: 266 + step * ((i * 3 + (n % 3 ? 0 : i / 3 | 0)) % n), home: left ? Math.PI + mix(.95, -.8, q) : mix(-.95, .8, q), p: rnd() * TAU, r: 17 + rnd() * 9};
    });
    const orbit = (rx, a, open) => { const x = Math.cos(a) * rx, y = Math.sin(a) * rx * open; return {x: X + x * Math.cos(TILT) - y * Math.sin(TILT), y: Y + x * Math.sin(TILT) + y * Math.cos(TILT), near: Math.sin(a) > 0}; };
    const OPEN = .4, spots = place.map(p => orbit(p.rx, p.home, OPEN));
    const open = st => mix(OPEN, .64, st.beat(3300, 6600)), spin = st => st.finale && !st.reduced ? 2.6 * Math.pow(cl((st.ft - 2900) / 3800), 2.2) : 0;
    const angle = (i, st) => { const p = place[i], q = st.reduced ? 1 : out((st.ages[i] - LIT + 250) / 1700); return p.home - 1.15 * (1 - q) + (st.reduced ? 0 : .07 * Math.sin(st.t * .32 + p.p) * q) + spin(st) * TAU * .36 * (1 + 90 / p.rx); };
    const at = (i, st) => orbit(place[i].rx, angle(i, st), open(st));
    const twinkle = Array.from({length: 26}, () => ({x: rnd() * 1600, y: rnd() * 560, s: 1.2 + rnd() * 1.6, p: rnd() * TAU, v: .5 + rnd() * 1.4}));

    // половина кольца: дальняя (half = 0) — за знаком, ближняя — перед ним
    function ring(c, i, st, half) {
      const p = place[i], o = open(st), born = st.ages[i], q = born < 0 ? 0 : st.reduced ? st.on[i] : smooth((born - RING) / 900), k = half ? 1 : .55, from = half ? 0 : Math.PI, ry = p.rx * o;
      c.save(); c.translate(X, Y); c.rotate(TILT); c.lineCap = 'round';
      c.strokeStyle = `rgba(176,190,255,${.2 * k})`; c.lineWidth = 1.2; c.beginPath(); c.ellipse(0, 0, p.rx, ry, 0, from, from + Math.PI); c.stroke();
      if (q > 0) {
        // золото разбегается по кольцу от места игрока
        const run = Math.PI * q, a0 = Math.max(from, p.home - run), a1 = Math.min(from + Math.PI, p.home + run), b0 = Math.max(from, p.home + TAU - run), b1 = Math.min(from + Math.PI, p.home + TAU + run), h = st.hue(i);
        for (const [u, v] of [[a0, a1], [b0, b1]]) if (v > u) {
          for (const [w, a, col] of [[10, .13, h], [2.8, .92, [246, 190, 104]], [1, .7, [255, 240, 206]]]) { c.strokeStyle = rgba(col, a * k * (1 + .4 * st.gold)); c.lineWidth = w; c.beginPath(); c.ellipse(0, 0, p.rx, ry, 0, u, v); c.stroke(); }
          c.strokeStyle = `rgba(246,190,104,${.36 * k})`; c.lineWidth = 1; c.beginPath(); c.ellipse(0, 0, p.rx + 9, ry + 9 * o + 2, 0, u, v); c.stroke();
          c.strokeStyle = `rgba(250,204,126,${.8 * k})`; c.lineWidth = 1.3; c.beginPath();
          for (let m = 0; m < 72; m++) { const a = m / 72 * TAU; if (a < u || a > v) if (a + TAU < u || a + TAU > v) continue; const w = m % 6 ? 5 : 12; c.moveTo(Math.cos(a) * p.rx, Math.sin(a) * ry); c.lineTo(Math.cos(a) * (p.rx + w), Math.sin(a) * (ry + w * o)); } c.stroke();
        }
      }
      c.restore();
    }
    function planet(c, i, st) {
      const k = st.on[i]; if (k <= 0) return;
      const p = at(i, st), h = st.hue(i), f = st.flash[i], dim = 1 - .45 * st.left[i], r = place[i].r * (p.near ? 1.12 : .9) * (.4 + .6 * k) * (1 + .5 * f);
      // след по кольцу
      if (!st.reduced) add(c, () => { const a = angle(i, st), rate = st.ages[i] < LIT + 1700 ? 1 - out((st.ages[i] - LIT) / 1700) : Math.min(1, spin(st) * 1.6), len = .12 + .7 * rate; for (let m = 0; m < 14; m++) { const q = orbit(place[i].rx, a - len * m / 14, open(st)); glow(c, q.x, q.y, r * (1.5 - m * .07), h, .3 * (1 - m / 14) * k * dim); } });
      glow(c, p.x, p.y, r * (5.6 + 5 * f), h, (.75 + .25 * f) * k * dim);
      const g = c.createRadialGradient(p.x - r * .4, p.y - r * .42, 1, p.x, p.y, r); g.addColorStop(0, rgba(tint(h, .85))); g.addColorStop(.45, rgba(tint(h, .12))); g.addColorStop(1, rgba(tint(h, -.62))); c.fillStyle = g; c.beginPath(); c.arc(p.x, p.y, r, 0, TAU); c.fill();
      if (i % 3 === 1) { c.strokeStyle = rgba(tint(h, .6), .8); c.lineWidth = 2.4; c.beginPath(); c.ellipse(p.x, p.y, r * 1.8, r * .5, -.4, -.35, Math.PI + .35); c.stroke(); }       // у каждой третьей — своё кольцо
      if (i % 3 === 2) { const m = st.t * .9 + i, x = p.x + Math.cos(m) * r * 1.9, y = p.y + Math.sin(m) * r * .7; glow(c, x, y, 14, [230, 236, 255], .7 * k); c.fillStyle = '#eef1ff'; c.beginPath(); c.arc(x, y, 3.2, 0, TAU); c.fill(); }      // или спутник
      if (f > 0) star(c, p.x, p.y, 5 + 9 * f, tint(h, .5), f);
    }

    return {
      sign: {x: X, y: Y, k: .6}, spots, names: P.columns(spots, 622, 118, 640), litAt: LIT, title: 818, vig: .45,
      back(c) {
        sky(c, [[0, '#040718'], [.55, '#0e1a48'], [.86, '#33447f'], [1, '#5a5f94']], 790); nebula(c, [84, 88, 206], .3, 11, 820, 320, 1900, 640); nebula(c, [60, 150, 200], .2, 21, 1240, 240, 1100, 420, .2); stars(c, 460, 760, 71);
        ridge(c, 752, 90, 9, '#1c2860', {f: .0046}); fog(c, 748, 120, [120, 140, 230], .55, 9);
        const hill = x => 846 - 128 * Math.exp(-Math.pow((x - 330) / 230, 2)) - 40 * Math.exp(-Math.pow((x - 1330) / 300, 2)); ridge(c, 0, 0, 1, '#060a1e', {fn: hill});
        c.fillStyle = '#060a1e'; const r = rng(4); for (let x = 560; x < 1600; x += 15 + r() * 16) pine(c, x, hill(x) + 5, 20 + r() * 30); for (let x = 0; x < 190; x += 14 + r() * 12) pine(c, x, hill(x) + 5, 24 + r() * 26);
        // обсерватория: купол со щелью, труба, тёплая дверь
        glow(c, 320, 690, 260, [120, 140, 230], .3);
        c.fillStyle = '#060a1e'; c.beginPath(); c.arc(320, 690, 60, Math.PI, 0); c.fill(); c.fillRect(260, 688, 120, 60); c.fillRect(250, 684, 140, 9); c.save(); c.translate(322, 664); c.rotate(-.94); c.fillRect(-14, -10, 92, 20); c.fillRect(70, -13, 16, 26); c.restore();
        c.strokeStyle = 'rgba(170,186,255,.55)'; c.lineWidth = 1.6; c.beginPath(); c.arc(320, 690, 60, Math.PI * 1.04, Math.PI * 1.6); c.stroke();
        c.fillStyle = '#ffd48a'; c.beginPath(); c.roundRect(312, 706, 17, 30, 8); c.fill(); glow(c, 320, 722, 90, [255, 180, 90], .85); traveler(c, 236, 736, .5, {col: '#060a1e', staff: 0, rim: 'rgba(255,200,130,.5)'});
      },
      live(c, t, st) {
        add(c, () => twinkle.forEach(s => { const a = .5 + .5 * Math.sin(t * s.v + s.p); c.globalAlpha = 1; glow(c, s.x, s.y, 13 * s.s, [190, 210, 255], .55 * a); c.fillStyle = `rgba(230,238,255,${a})`; c.beginPath(); c.arc(s.x, s.y, s.s, 0, TAU); c.fill(); }));
        const got = st.on.reduce((m, v) => m + v, 0) / n, dawn = st.beat(3600, 6600);
        glow(c, X, Y, 700, [110, 130, 240], .12 + .16 * got + .12 * dawn);
        const dark = c.createRadialGradient(X, Y, 40, X, Y, 330); dark.addColorStop(0, `rgba(5,8,30,${.3 + .5 * st.all})`); dark.addColorStop(.6, `rgba(5,8,30,${.2 + .34 * st.all})`); dark.addColorStop(1, 'rgba(5,8,30,0)'); c.fillStyle = dark; c.fillRect(X - 330, Y - 330, 660, 660);
        glow(c, X, Y, 120 + 60 * got, [255, 206, 136], (.12 + .4 * got) * (1 - st.all) + .16 * st.gold);
        if (dawn > 0) glow(c, X, 800, 1100, [255, 180, 120], .5 * dawn, 230);
        // луч телескопа: бежит к месту на кольце и гаснет, когда там вспыхнула планета
        for (let i = 0; i < n; i++) {
          const a = st.ages[i]; if (st.reduced || a < 0 || a > LIT + 700) continue;
          const q = smooth((a - RAY) / (LIT - RAY)), k = 1 - smooth((a - LIT) / 700), h = st.hue(i), from = SCOPE, x = mix(from.x, spots[i].x, q), y = mix(from.y, spots[i].y, q);
          add(c, () => { glow(c, from.x, from.y, 90, h, .9 * k * smooth(a / 260)); if (q > 0) for (const [w, al] of [[16, .1], [5, .3], [1.8, .9]]) { const g = c.createLinearGradient(from.x, from.y, x, y); g.addColorStop(0, rgba(tint(h, .3), al * .25 * k)); g.addColorStop(1, rgba(tint(h, .5), al * k)); c.strokeStyle = g; c.lineWidth = w; c.lineCap = 'round'; c.beginPath(); c.moveTo(from.x, from.y); c.lineTo(x, y); c.stroke(); } glow(c, x, y, 46, h, k * q); });
        }
        for (let i = 0; i < n; i++) { ring(c, i, st, 0); if (!at(i, st).near) planet(c, i, st); }
      },
      front(c, t, st) { for (let i = 0; i < n; i++) ring(c, i, st, 1); for (let i = 0; i < n; i++) if (at(i, st).near) planet(c, i, st); motes(c, 22, 6, [200, 214, 255], .5, t, [220, 60, 1160, 620], 5); },
      target: (i, st) => at(i, st),
      // звук: щелчок механизма, луч, «тлиньк» планеты; все в сборе — кольца поют; финал — часы сферы разгоняются
      arrive(cue) {
        cue(60, v => { const now = v.ctx.currentTime; for (let k = 0; k < 4; k++) v.noise(now + k * .07, .025, .02, 'bandpass', 2600, 1900, .3, 3); });
        cue(RAY, v => { v.noise(v.ctx.currentTime, .9, .014, 'bandpass', 700, 3200, .7, 2.4); v.ping(392, v.ctx.currentTime + .1, .012, 1.2, 1); });
      },
      lit(v, i) { v.boom(.02, .06); v.ping([523, 587, 659, 784, 880, 988, 1047, 1175][i % 8], v.ctx.currentTime, .03, 2.2, 1); },
      whole(cue) { cue(-250, v => { const now = v.ctx.currentTime; for (const [f, d] of [[262, 0], [392, .12], [523, .24], [784, .36]]) v.ping(f, now + d, .03, 3, 1); }); },
      finale(cue) {
        cue(2900, v => { const now = v.ctx.currentTime; let d = 0; for (let k = 0; k < 22; k++) { v.noise(now + d, .02, .012 + k * .0006, 'bandpass', 2400, 1800, .3, 3); d += .26 * Math.pow(.9, k) + .03; } });
        cue(P.F.trace, v => { const now = v.ctx.currentTime; [523, 659, 784, 1047].forEach((f, k) => v.ping(f, now + k * .16, .03, 2.8, 1)); });
      }
    };
  }});
})();
