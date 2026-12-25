/* Комната «Воздушные шары»: предрассветная долина, у каждого свой шар на привязи. Шаг обучения — вспышка горелки: шар
   наполняется, сбрасывает мешок с песком и поднимается выше. Готов — верёвка отпущена, на куполе загорается знак кампании.
   Бой — порыв ветра с искрами, добыча — из корзины сыплются монеты, отдых — на шаре зажигают фонарики.
   Готовы все — шары улетают в рассвет. */
(function () {
  'use strict';
  const P = window.RitualPaint, K = window.SceneKit;
  if (!P || !K) return;
  const {TAU, mix, cl, smooth, rng, rgba, tint, add, curve, fog, sky, glow, nebula, stars, ridge, motes} = K;
  const LAND = 646, DARK = '#170f30', GOLD = [255, 214, 140];

  // Купол вокруг 0,0 радиусом 1: низ купола — y 1.32.
  const dome = () => curve([[-.2, 1.32, 1], [-.62, .8], [-1, .04], [-.72, -.72], [0, -1], [.72, -.72], [1, .04], [.62, .8], [.2, 1.32, 1]]);
  // Долька купола между меридианами a и b (−1…1).
  const gore = (a, b) => curve([[a * .2, 1.32, 1], [a * .62, .8], [a, .04], [a * .72, -.72], [0, -1, 1], [b * .72, -.72], [b, .04], [b * .62, .8], [b * .2, 1.32, 1]]);
  const belt = (y, h) => { const w = v => Math.sqrt(Math.max(0, 1 - v * v)) * 1.08, p = []; for (let k = 0; k <= 12; k++) { const x = k / 6 - 1; p.push([x * w(y), y + .13 * (1 - x * x)]); } for (let k = 12; k >= 0; k--) { const x = k / 6 - 1; p.push([x * w(y + h), y + h + .13 * (1 - x * x)]); } return curve(p); };
  const zigzag = (y, h, w = .1) => { const top = [], low = []; for (let k = 0; k <= 12; k++) { const x = k / 6 - 1, up = k % 2 ? -h : 0, b = .13 * (1 - x * x); top.push([x * 1.1, y + b + up]); low.unshift([x * 1.1, y + b + up + w]); } return K.poly([...top, ...low]); };
  const spark4 = (x, y, r) => K.poly(Array.from({length: 8}, (_, k) => { const a = k / 8 * TAU, q = k % 2 ? r * .34 : r; return [x + Math.sin(a) * q, y - Math.cos(a) * q]; }));
  const PATTERNS = [
    () => ({dark: [gore(-.72, -.36), gore(0, .36), gore(.72, 1)], light: []}),
    () => ({dark: [belt(.42, .2)], light: [zigzag(-.42, .2, .1), zigzag(.36, .2, .07)]}),
    () => ({dark: [gore(-1, -.6), gore(.6, 1)], light: [[-.5, -.38, .13], [.5, -.38, .13], [-.66, .16, .1], [.66, .16, .1], [-.34, .62, .1], [.34, .62, .1], [0, -.76, .1]].map(p => spark4(...p))}),
    () => ({dark: [belt(-.62, .16), belt(.3, .3)], light: [belt(-.43, .05), belt(.2, .05), belt(.64, .05)]})
  ];

  P.room('balloons', {name: 'Воздушные шары', art(n) {
    const pitch = Math.min(244, 1490 / n), k0 = Math.min(1, pitch / 226), rand = rng(915), env = dome();
    const xs = Array.from({length: n}, (_, i) => 800 + (i - (n - 1) / 2) * pitch), pattern = xs.map((_, i) => PATTERNS[i % 4]());
    const coins = Array.from({length: 9}, () => ({x: rand() * 2 - 1, d: rand(), v: .34 + rand() * .2, p: rand() * TAU}));
    const gust = Array.from({length: 8}, () => ({y: rand() * 2 - 1, d: rand(), v: .5 + rand() * .4, l: 40 + rand() * 50}));
    const birds = Array.from({length: 9}, (_, k) => ({x: 180 + rand() * 300 + k * 26, y: 150 + rand() * 90, v: 9 + rand() * 4, p: rand() * TAU, s: .7 + rand() * .5}));
    const wind = (i, st) => st.reduced ? 0 : st.mood(i, 'fight');
    function shape(i, st) {
      const q = st.level(i), g = Math.pow(q, .7), R = 92 * k0 * mix(.44, 1, g), kb = k0 * mix(.62, 1, g), t = st.t, w = wind(i, st), fly = st.reduced ? 0 : st.away(200 + i * 130, 4300 + i * 130), up = fly;
      const bob = 5 * Math.sin(t * .6 + i * 1.4) * (.3 + q), low = LAND - 30 * kb, high = 300 - 26 * st.ready(i) + (i % 2 ? 20 : 0), y = mix(low - R * 1.32 - 26 * kb, high, smooth(q * .96 + .04 * q)) + bob; const Y1 = mix(y, 196 + (i % 2 ? 46 : 0) + 34 * Math.abs(i - (n - 1) / 2) / n, up);
      const x = xs[i] + 5 * Math.sin(t * .37 + i * 2) * q + w * (9 + 6 * Math.sin(t * 5.1 + i)) + (800 - xs[i]) * .5 * up, turn = .025 * Math.sin(t * .5 + i) + w * (.09 + .05 * Math.sin(t * 6.3 + i * 2));
      return {q, x, y: Y1, turn, R: R * mix(1, .36, up), kb: kb * mix(1, .36, up), fly};
    }

    return {
      vig: .36, iconSize: 38 * k0,
      seats: xs.map(x => ({x, y: 676, w: pitch - 22})),
      anchor: i => ({x: xs[i], y: LAND - 66 * k0}),
      icon(i, st) { const b = shape(i, st); return {x: b.x, y: b.y - b.R * .02}; },
      back(c) {
        sky(c, [[0, '#0c1036'], [.42, '#403a80'], [.72, '#ab6592'], [1, '#ffba86']], 640); nebula(c, [150, 120, 230], .34, 5, 500, 170); stars(c, 220, 300, 111); glow(c, 1130, 610, 760, [255, 196, 130], .62, 300);
        ridge(c, 560, 150, 4, '#8a5a8c', {f: .006}); fog(c, 556, 120, [255, 196, 176], .5, 4); ridge(c, 612, 96, 14, '#573d70', {f: .007}); fog(c, 610, 100, [236, 164, 178], .5, 14);
        ridge(c, LAND, 14, 23, '#241844', {f: .004, tree: 14}); const g = c.createLinearGradient(0, LAND - 6, 0, 900); g.addColorStop(0, 'rgba(30,20,58,0)'); g.addColorStop(.22, '#1a1236'); g.addColorStop(1, '#090618'); c.fillStyle = g; c.fillRect(0, LAND - 6, 1600, 262);
      },
      live(c, t, st) {
        const dawn = st.away(300, 3800); if (dawn > 0) { glow(c, 1000, 600, 1100, [255, 206, 140], .6 * dawn, 480); glow(c, 800, 80, 420, [255, 220, 160], .4 * dawn, 200); }
        if (!st.reduced) { c.strokeStyle = 'rgba(30,20,58,.75)'; c.lineWidth = 2; c.lineCap = 'round'; for (const b of birds) { const x = (b.x + t * b.v) % 1760 - 80, f = Math.sin(t * 3.4 + b.p) * 4 * b.s; c.beginPath(); c.moveTo(x - 9 * b.s, b.y - f); c.quadraticCurveTo(x - 3 * b.s, b.y - 3 * b.s, x, b.y); c.quadraticCurveTo(x + 3 * b.s, b.y - 3 * b.s, x + 9 * b.s, b.y - f); c.stroke(); } }
        for (let i = 0; i < n; i++) this.balloon(c, t, st, i);
        fog(c, 664, 46, [224, 160, 190], .3, 9, t, 6); fog(c, 830, 130, [150, 110, 180], .34, 19, t, 6);
      },
      balloon(c, t, st, i) {
        const lit = st.lit(i); if (lit <= 0) return;
        const b = shape(i, st), {R, kb} = b, h = st.hue(i), ready = st.ready(i), fight = st.mood(i, 'fight'), loot = st.mood(i, 'loot'), rest = st.mood(i, 'rest'), a = lit * (st.reduced ? 1 - st.away(400, 1500) : 1); if (a <= .01) return;
        const gain = st.gain(i), fire = gain < 0 || gain > 2000 ? 0 : Math.sin(Math.PI * gain / 2000), flick = st.reduced ? .7 : .6 + .25 * Math.sin(t * 9 + i * 3) * Math.sin(t * 5.3 + i), burn = cl(.42 * flick + .75 * fire + .3 * ready + .5 * (b.fly > 0 ? 1 : 0));
        const by = R * 1.32 + 27 * kb, foot = {x: b.x - Math.sin(b.turn) * by, y: b.y + Math.cos(b.turn) * by + 24 * kb}, peg = {x: xs[i] + 30 * kb, y: LAND + 2};
        c.save(); c.globalAlpha = a;
        // привязь: у готового отпущена и падает
        if (ready < 1) { c.strokeStyle = `rgba(26,17,52,${.85 * (1 - ready)})`; c.lineWidth = 2; c.beginPath(); c.moveTo(mix(foot.x, peg.x, ready), mix(foot.y, peg.y, ready)); c.quadraticCurveTo(mix(foot.x, peg.x, .5) + 26 * (1 - fight), mix(foot.y, peg.y, .55) + 10 * ready, peg.x, peg.y); c.stroke(); c.fillStyle = DARK; c.fillRect(peg.x - 2.5, peg.y - 9, 5, 13); }
        glow(c, b.x, b.y, R * 2.5, h, (.26 + .34 * b.q) * a);
        c.translate(b.x, b.y); c.rotate(b.turn);
        // купол
        c.save(); c.scale(R, R); const g = c.createLinearGradient(-1, -1, 1, 1.1); g.addColorStop(0, rgba(tint(h, .46))); g.addColorStop(.42, rgba(tint(h, -.1))); g.addColorStop(1, rgba(tint(h, -.7))); c.fillStyle = g; c.fill(env);
        c.save(); c.clip(env); c.fillStyle = 'rgba(18,9,46,.3)'; for (const p of pattern[i].dark) c.fill(p); c.fillStyle = rgba(tint(h, .72), .72); for (const p of pattern[i].light) c.fill(p);
        c.strokeStyle = 'rgba(18,9,46,.28)'; c.lineWidth = .014; for (const v of [-.72, -.36, 0, .36, .72]) { c.beginPath(); c.moveTo(0, -1); c.bezierCurveTo(v * 1.1, -.8, v * 1.25, .3, v * .2, 1.32); c.stroke(); }
        glow(c, 0, 1.16, 1.5, [255, 206, 120], .95 * burn * a); c.restore();
        c.strokeStyle = rgba(tint(h, .7), .55); c.lineWidth = .018; c.stroke(env); c.restore();
        // медальон: пока игрок занят — значок дела, у готового — знак кампании
        const m = Math.max(21 * k0, R * .36); c.fillStyle = 'rgba(16,9,42,.62)'; c.beginPath(); c.arc(0, 0, m, 0, TAU); c.fill(); c.strokeStyle = rgba(GOLD, .5 + .45 * ready); c.lineWidth = 1.6; c.stroke();
        if (ready > 0) { glow(c, 0, 0, R * 1.2, GOLD, .5 * ready * a); st.sign(c, 0, 0, m * 1.25, ready * a); }
        // стропы, горелка, корзина с дорожным мешком: людей в комнатах создания героев нет
        c.strokeStyle = DARK; c.lineWidth = 1.7; c.beginPath(); for (const d of [-1, 1]) { c.moveTo(d * R * .2, R * 1.32); c.lineTo(d * 15 * kb, by); c.moveTo(d * R * .1, R * 1.32); c.lineTo(d * 7 * kb, by); } c.stroke();
        const fy = by - 11 * kb, fh = (9 + 26 * burn) * kb; glow(c, 0, fy - fh * .5, (26 + 40 * burn) * kb, [255, 180, 90], .9 * a); add(c, () => { c.fillStyle = `rgba(255,226,160,${.9 * a})`; c.fill(curve([[0, fy - fh], [4.5 * kb, fy - fh * .4], [0, fy], [-4.5 * kb, fy - fh * .4]])); });
        c.fillStyle = DARK; c.beginPath(); c.roundRect(-15 * kb, by - 6 * kb, 12 * kb, 10 * kb, 3 * kb); c.roundRect(-17 * kb, by - 10.5 * kb, 16 * kb, 5.4 * kb, 2.7 * kb); c.fill();
        c.beginPath(); c.roundRect(-18 * kb, by, 36 * kb, 25 * kb, [3 * kb, 3 * kb, 8 * kb, 8 * kb]); c.fill(); c.strokeStyle = 'rgba(255,190,120,.5)'; c.lineWidth = 1.2; c.beginPath(); c.moveTo(-18 * kb, by + .6); c.lineTo(18 * kb, by + .6); for (const v of [9, 17]) { c.moveTo(-16 * kb, by + v * kb); c.lineTo(16 * kb, by + v * kb); } c.stroke();
        // мешки с песком: шаг — один долой
        const bags = Math.ceil(4 * (1 - b.q) - .01); for (let j = 0; j < bags; j++) { const d = j % 2 ? 1 : -1; c.fillStyle = '#2c1d4e'; c.beginPath(); c.ellipse(d * (22 + 2 * (j >> 1)) * kb, by + (9 + 9 * (j >> 1)) * kb, 5 * kb, 6.4 * kb, 0, 0, TAU); c.fill(); }
        if (gain >= 0 && gain < 1100 && b.q < 1) { const e = gain / 1100; c.globalAlpha = a * (1 - e); c.fillStyle = '#2c1d4e'; c.beginPath(); c.ellipse(24 * kb, by + 14 * kb + 170 * e * e, 5 * kb, 6.4 * kb, 0, 0, TAU); c.fill(); c.globalAlpha = a; }
        // фонарики отдыха, монеты, порыв ветра
        if (rest > 0) { const y0 = R * .84, sag = R * .34; c.strokeStyle = `rgba(26,17,52,${.8 * rest})`; c.lineWidth = 1.3; c.beginPath(); c.moveTo(-R * .62, y0); c.quadraticCurveTo(0, y0 + sag * 2, R * .62, y0); c.stroke(); for (let j = 0; j < 5; j++) { const v = (j + .5) / 5, x = mix(-R * .62, R * .62, v), y = y0 + sag * 4 * v * (1 - v) + 4, l = rest * (.75 + .25 * Math.sin(t * 2 + j * 1.9)); glow(c, x, y, 21 * kb, [255, 186, 96], .95 * l * a); c.fillStyle = `rgba(255,232,180,${l})`; c.beginPath(); c.arc(x, y, 3 * kb, 0, TAU); c.fill(); } }
        if (loot > 0 && !st.reduced) for (const d of coins) { const e = (t * d.v + d.d) % 1, x = d.x * 26 * kb + d.x * 14 * e, y = by + 8 * kb + 120 * e * e, o = loot * (1 - e) * cl(e * 8); glow(c, x, y, 9 * kb, GOLD, .7 * o * a); c.fillStyle = `rgba(255,226,150,${o})`; c.beginPath(); c.ellipse(x, y, 3.4 * kb * Math.abs(Math.cos(t * 5 + d.p)) + .5, 3.4 * kb, 0, 0, TAU); c.fill(); }
        if (fight > 0 && !st.reduced) add(c, () => { c.lineCap = 'round'; for (const d of gust) { const e = (t * d.v + d.d) % 1, x = mix(-R * 1.7, R * 1.7, e), y = d.y * R * 1.2, o = fight * Math.sin(Math.PI * e), l = c.createLinearGradient(x - d.l, 0, x, 0); l.addColorStop(0, 'rgba(255,190,170,0)'); l.addColorStop(1, `rgba(255,222,206,${.8 * o * a})`); c.strokeStyle = l; c.lineWidth = 1.7; c.beginPath(); c.moveTo(x - d.l, y + 5); c.quadraticCurveTo(x - d.l * .5, y - 7, x, y); c.stroke(); } });
        c.restore();
        const since = st.since(i); if (since >= 0 && since < 1500) glow(c, xs[i], LAND - 66 * k0, 130, h, Math.pow(1 - since / 1500, 2));
      },
      front(c, t) { motes(c, 24, 12, [255, 214, 180], .42, t, [100, 300, 1400, 380], 8); }
    };
  }});
})();
