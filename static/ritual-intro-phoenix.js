/* Заставка «Феникс»: закат догорел, на холме — гнездо из остывшего пепла, в нём тлеют угли.
   Приход: из гнезда взлетает искра цвета игрока и разворачивается в перья — его часть крыльев. С каждым игроком птица
   виднее. Все в сборе — феникс открывает глаз, между поднятыми крыльями складывается знак. Финал: перья золотеют,
   крылья бьют, поднимается вихрь искр. Общая часть — static/ritual-paint.js. */
(function () {
  'use strict';
  const P = window.RitualPaint, K = window.SceneKit;
  if (!P) return;
  const {TAU, mix, cl, smooth, rng, rgba, tint, curve, fog, sky, glow, nebula, stars, star, ridge, motes} = K;
  const X = 800, Y = 520, S = .8, NEST = {x: 800, y: 796}, LIT = 1000, FEATHERS = 27;
  const out = v => 1 - Math.pow(1 - cl(v), 3), GOLD = [255, 206, 112];

  P.intro('phoenix', {name: 'Феникс', label: 'Перья участников', art(n) {
    const rnd = rng(31 + n);
    // крыло — дуга от плеча к концу; flap поднимает и опускает его. Точка дуги в своих единицах, правое крыло
    const arm = (q, flap) => { const w = 1 - q; return [2 * w * q * 200 + q * q * 500, 2 * w * q * (-236 + flap * 420) + q * q * (-326 + flap * 760)]; };
    // перья обоих крыльев по порядку: левый конец → плечи → правый конец; каждому игроку — свой отрезок
    const feathers = [-1, 1].flatMap(side => Array.from({length: FEATHERS}, (_, k) => { const q = side < 0 ? 1 - k / (FEATHERS - 1) : k / (FEATHERS - 1); return {side, q, j: rnd()}; }));
    feathers.forEach((f, k) => { f.own = Math.min(n - 1, Math.floor(k / feathers.length * n)); });
    const groups = Array.from({length: n}, (_, i) => feathers.filter(f => f.own === i));
    const spots = groups.map(g => { const f = g[g.length >> 1], [x, y] = arm(f.q, 0); return {x: X + S * f.side * (20 + x + 60 * f.q), y: Y + S * (y - 20) + 30}; });
    const embers = Array.from({length: 46}, () => ({x: (rnd() + rnd() - 1) * 120, p: rnd() * TAU, v: 26 + rnd() * 60, s: 1.4 + rnd() * 2.4, h: rnd()}));
    const flapOf = st => (st.reduced ? 0 : .035 * Math.sin(st.t * .9)) + (st.finale && !st.reduced ? .17 * st.beat(2600, 4200) * Math.sin((st.ft - 2600) / 330) : 0);

    function feather(c, l, w, bend, col, a, hot) {
      if (l <= 2 || a <= .01) return;
      const g = c.createLinearGradient(0, 0, l, 0); g.addColorStop(0, rgba([255, 232, 176], a)); g.addColorStop(.3, rgba(mixCol([255, 150, 66], col, .35), a * .9)); g.addColorStop(.72, rgba(tint(col, hot), a)); g.addColorStop(1, rgba(col, 0));
      c.fillStyle = g; c.fill(curve([[0, 0, 1], [l * .4, -w - bend * .2], [l * .8, -w * .8 - bend * .7], [l, -bend, 1], [l * .74, w * .6 - bend * .6], [l * .35, w * .9]]));
      c.strokeStyle = rgba(tint(col, .7), a * .5); c.lineWidth = 1.1; c.stroke(curve([[l * .06, 0], [l * .5, -bend * .35], [l * .92, -bend * .9]], false));
    }
    const mixCol = (a, b, k) => a.map((v, i) => mix(v, b[i], k));

    return {
      sign: {x: X, y: 206, k: .54}, spots, names: P.columns(spots, 640, 392, 742), litAt: LIT, title: 842, vig: .5,
      back(c) {
        sky(c, [[0, '#0a0612'], [.45, '#2b1026'], [.8, '#7c2c30'], [1, '#d0683a']], 742); nebula(c, [190, 72, 66], .3, 13, 760, 330, 1800, 560, .06); stars(c, 240, 480, 81);
        ridge(c, 706, 120, 11, '#5a2030', {f: .005}); fog(c, 706, 130, [230, 120, 84], .5, 10); ridge(c, 770, 70, 18, '#33121f', {f: .007}); fog(c, 772, 90, [220, 110, 80], .34, 20);
        ridge(c, 0, 0, 1, '#12070f', {fn: x => 862 - 66 * Math.exp(-Math.pow((x - X) / 250, 2)) + 8 * Math.sin(x * .013), tree: 0}); const r = rng(6); c.fillStyle = '#12070f'; for (let x = 0; x < 1600; x += 13 + r() * 17) if (Math.abs(x - X) > 270) K.pine(c, x, 868 + 8 * Math.sin(x * .013), 22 + r() * 40);
        // гнездо: сучья и пепел
        c.strokeStyle = '#12070f'; c.lineCap = 'round'; for (let k = 0; k < 64; k++) { const a = Math.PI * r(), q = 104 + r() * 30, x = NEST.x - Math.cos(a) * q, y = NEST.y + 6 + Math.sin(a) * 22; c.lineWidth = 2.5 + r() * 4; c.beginPath(); c.moveTo(x - 34 + r() * 20, y + 10 - r() * 26); c.lineTo(x + 26 + r() * 26, y - 6 + r() * 24); c.stroke(); }
        c.fillStyle = '#1b0a12'; c.beginPath(); c.ellipse(NEST.x, NEST.y + 4, 112, 17, 0, 0, TAU); c.fill();
      },
      live(c, t, st) {
        const got = st.on.reduce((m, v) => m + v, 0) / n, flap = flapOf(st), fire = st.beat(2600, 6400), body = smooth((got - .22) / .55), wake = st.all;
        // угли в гнезде и жар вокруг птицы
        const breathe = .75 + .25 * Math.sin(t * 1.3); glow(c, NEST.x, NEST.y, 210, [255, 110, 50], .62 * breathe, 60); glow(c, NEST.x, NEST.y, 90, [255, 190, 110], .7 * breathe, 22);
        glow(c, X, Y - 40, 800, [255, 116, 50], .05 + .26 * got + .2 * fire, 500); glow(c, X, Y, 340, [255, 170, 90], .3 * got + .14 * fire);
        const dark = c.createRadialGradient(X, 214, 30, X, 214, 250); dark.addColorStop(0, `rgba(20,6,16,${.62 * wake})`); dark.addColorStop(1, 'rgba(20,6,16,0)'); c.fillStyle = dark; c.fillRect(X - 250, -40, 500, 510);
        // крылья: хвостовые перья позади, затем маховые, затем кроющие
        c.save(); c.translate(X, Y); c.scale(S, S); c.globalCompositeOperation = 'lighter';
        c.save(); c.translate(0, 96); for (let k = 0; k < 9; k++) { const i = Math.floor(k / 9 * n), a = st.on[i] * body; if (!a) continue; c.save(); c.rotate(Math.PI / 2 + (k - 4) * .15 + (st.reduced ? 0 : .02 * Math.sin(t * 1.1 + k))); feather(c, (214 + 46 * Math.sin(k * 1.3)) * out((st.ages[i] - LIT) / 900), 12, (k - 4) * -14, mixCol(st.hue(i), GOLD, st.away[i].gold * .8), .5 * a, .1); c.restore(); } c.restore();
        for (const f of feathers) {
          const i = f.own, a = st.on[i]; if (!a) continue;
          const q = st.reduced ? 1 : out((st.ages[i] - LIT - f.j * 260) / 900), [x, y] = arm(f.q, flap), l = (164 + 214 * Math.sin(Math.PI * (.14 + f.q * .66))) * q * (1 + .08 * st.flash[i]), col = mixCol(st.hue(i), GOLD, st.away[i].gold * .85);
          c.save(); c.scale(f.side, 1); c.translate(20 + x, y - 20); c.rotate(mix(1.72, -.4, Math.pow(f.q, 1.2)) + flap * 1.6 + (st.reduced ? 0 : .012 * Math.sin(t * 1.7 + f.q * 9))); feather(c, l, 13, 26, col, (.5 + .4 * st.flash[i]) * a, .12 + .5 * st.flash[i]); c.restore();
        }
        for (const f of feathers) { const i = f.own, a = st.on[i]; if (!a || f.q > .95) continue; const [x, y] = arm(f.q * .95, flap); c.save(); c.scale(f.side, 1); c.translate(20 + x, y - 20); c.rotate(mix(1.7, -.2, f.q) + flap * 1.6); feather(c, (84 + 78 * Math.sin(Math.PI * (.16 + f.q * .6))) * out((st.ages[i] - LIT) / 700), 10, 14, mixCol([255, 190, 104], st.hue(i), .25), .42 * a, .1); c.restore(); }
        // светлая кость крыла — там, где перья уже есть
        c.lineCap = 'round'; for (const f of feathers) { const a = st.on[f.own]; if (!a) continue; const d = 1 / (FEATHERS - 1), [x0, y0] = arm(Math.max(0, f.q - d / 2), flap), [x1, y1] = arm(Math.min(1, f.q + d / 2), flap); c.strokeStyle = `rgba(255,232,184,${.8 * a})`; c.lineWidth = 8 - 5 * f.q; c.beginPath(); c.moveTo(f.side * (20 + x0), y0 - 20); c.lineTo(f.side * (20 + x1), y1 - 20); c.stroke(); }
        c.restore();
        // тело: проступает из жара вместе с перьями
        if (body > 0) {
          c.save(); c.translate(X, Y + (st.reduced ? 0 : -flap * 60)); c.scale(S, S); c.globalAlpha = body;
          const b = c.createLinearGradient(0, -170, 0, 130); b.addColorStop(0, '#fff0c0'); b.addColorStop(.45, '#ffb458'); b.addColorStop(1, '#e8602c'); c.fillStyle = b;
          c.fill(curve([[-42, 22], [-40, -38], [-22, -90], [-17, -128], [2, -152], [25, -144], [58, -124, 1], [25, -119], [21, -90], [40, -38], [42, 22], [24, 86], [0, 122], [-24, 86]]));
          c.strokeStyle = 'rgba(150,50,20,.4)'; c.lineWidth = 2; for (let r0 = 0; r0 < 5; r0++) for (let k = -2; k <= 2; k++) { const x = k * 13 + (r0 % 2 ? 6 : 0), y = -46 + r0 * 27; if (Math.abs(x) > 30 - Math.max(0, y - 30) * .3) continue; c.beginPath(); c.arc(x, y, 8, .2, Math.PI - .2); c.stroke(); }
          c.strokeStyle = '#ffe0a0'; c.lineWidth = 3.2; c.lineCap = 'round'; for (const [p, q] of [[-30, -36], [-14, -52], [6, -48]]) { c.stroke(curve([[-4, -148], [p * .7, -148 + q * .6], [p, -148 + q]], false)); glow(c, p, -148 + q, 14, [255, 210, 130], .8); }
          c.fillStyle = '#6a2210'; c.beginPath(); c.arc(15, -135, 4.4, 0, TAU); c.fill(); if (wake > 0) { glow(c, 15, -135, 30, [255, 250, 220], wake); c.fillStyle = `rgba(255,252,236,${wake})`; c.beginPath(); c.arc(15, -135, 3.4, 0, TAU); c.fill(); }
          c.restore();
        }
        // искра из гнезда к своему месту крыла
        for (let i = 0; i < n; i++) {
          const a = st.ages[i]; if (st.reduced || a < 0 || a > LIT + 500) continue; const h = st.hue(i), q = smooth(a / LIT), to = spots[i], at = v => { const w = 1 - v, bx = mix(NEST.x, to.x, .2), by = to.y - 60; return [w * w * NEST.x + 2 * w * v * bx + v * v * to.x, w * w * NEST.y + 2 * w * v * by + v * v * to.y]; }, k = 1 - smooth((a - LIT) / 500);
          for (let m = 0; m < 22; m++) { const v = q - m * .016; if (v < 0) break; const [x, y] = at(v); glow(c, x, y, 34 - m * 1.2, m % 3 ? h : [255, 210, 140], .75 * (1 - m / 22) * k); } const [x, y] = at(q); star(c, x, y, 5 + 9 * st.flash[i], tint(h, .4), k);
        }
        for (let i = 0; i < n; i++) if (st.flash[i] > 0) glow(c, spots[i].x, spots[i].y, 300, st.hue(i), .8 * st.flash[i]);
      },
      front(c, t, st) {
        const got = st.on.reduce((m, v) => m + v, 0) / n, fire = st.beat(2800, 6200), up = 500 + 260 * fire;
        embers.forEach((e, k) => { if (k / embers.length > .25 + .75 * got) return; const q = st.reduced ? e.h : ((t * e.v / up + e.p) % 1 + 1) % 1, r = (1 + 3.4 * fire * q) * e.x * (1 + q), x = X + r + Math.sin(t * .9 + e.p + q * 6) * 22 * q + (fire ? Math.sin(q * 9 + e.p) * 160 * fire * q : 0), y = NEST.y - q * up; glow(c, x, y, e.s * 7, e.h < .4 ? [255, 210, 130] : [255, 130, 60], (.9 + fire) * (1 - q) * Math.min(1, q * 8)); });
        motes(c, 26, 14, [255, 150, 70], .6, t, [200, 220, 1200, 600], 34);
      },
      // звук: искра, хлопок крыла; все — клич; финал — удары крыльев
      arrive(cue) { cue(60, v => { v.noise(v.ctx.currentTime, .9, .02, 'bandpass', 500, 2600, .5, 1.6); }); cue(LIT + 60, v => { v.noise(v.ctx.currentTime, .5, .028, 'lowpass', 900, 240, .5); }); },
      lit(v) { v.boom(.01, .09); v.ping(294, v.ctx.currentTime, .03, .8, .8); },
      whole(cue) { cue(-300, v => { const now = v.ctx.currentTime; [[880, 0, .035], [1174, .16, .03], [1568, .34, .026]].forEach(([f, d, p]) => v.ping(f, now + d, p, 1.8, 1)); v.noise(now, .8, .02, 'bandpass', 1400, 3000, .8, 3); }); },
      finale(cue) { for (let k = 0; k < 6; k++) cue(2700 + k * 660, v => { v.noise(v.ctx.currentTime, .5, .03 + k * .004, 'lowpass', 700, 180, .5); v.boom(.05, .05); }); cue(P.F.trace, v => { const now = v.ctx.currentTime; [587, 880, 1174].forEach((f, k) => v.ping(f, now + k * .2, .03, 2.6, 1)); }); }
    };
  }});
})();
