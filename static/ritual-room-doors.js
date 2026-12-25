/* Комната «Двери в ночи»: у каждого над тихой водой строится своя дверь. Шаги: светлый контур — арка камень за камнем —
   створки — золотая ковка — фонари — свет в щели. Готов — створки открываются в свой мир: море, лес, замок, пустыня…, над
   аркой знак кампании. Бой — в дверь стучат, добыча — у порога блестят монеты, отдых — у фонарей вьются мотыльки. Готовы
   все — свет из дверей поднимается в общий знак. */
(function () {
  'use strict';
  const P = window.RitualPaint, K = window.SceneKit;
  if (!P || !K) return;
  const {TAU, mix, cl, smooth, rng, cv, rgba, tint, add, curve, poly, fog, sky, glow, nebula, stars, star, moon, ridge, pine, grad, reflect, motes} = K;
  const GOLD = [255, 214, 140], BASE = 606, WATER = 622, STONES = 17;
  const line = (...p) => curve(p, false), ring = (x, y, r, a0 = 0, a1 = TAU) => { const p = new Path2D(); p.arc(x, y, r, a0, a1); return p; };
  const join = (...p) => { const o = new Path2D(); p.forEach(q => o.addPath(q)); return o; };

  /* Мир за дверью: кадр 200 × 400, порог внизу (y = 400). h — цвет игрока. */
  const air = (c, h, at = .66) => { const g = c.createLinearGradient(0, 0, 0, 400); g.addColorStop(0, rgba(tint(h, -.72))); g.addColorStop(at * .6, rgba(tint(h, -.22))); g.addColorStop(at, rgba(tint(h, .55))); g.addColorStop(1, '#fff2d0'); c.fillStyle = g; c.fillRect(0, 0, 200, 400); const r = rng(h[0] + h[1]); for (let j = 0; j < 34; j++) star(c, r() * 200, r() * 170, .4 + r() * .9, [255, 250, 235], .8 * r()); };
  const hill = (c, y, amp, seed, col, f = .03) => { const w = K.wave(seed, f); c.fillStyle = col; c.beginPath(); c.moveTo(-5, 410); for (let x = -5; x <= 205; x += 4) c.lineTo(x, y - amp * w(x)); c.lineTo(205, 410); c.fill(); return x => y - amp * w(x); };
  const VIEWS = [
    (c, h) => { air(c, h); glow(c, 100, 250, 90, [255, 240, 200], 1); c.fillStyle = '#fff8e4'; c.beginPath(); c.arc(100, 252, 25, 0, TAU); c.fill(); for (const [x, y, w, a] of [[34, 190, 80, -.3], [164, 176, 86, -.36], [94, 232, 90, -.5]]) { c.fillStyle = rgba(tint(h, a)); c.fill(poly([[x - w, 400], [x - w * .4, y + 74], [x - w * .16, y + 40], [x, y], [x + w * .2, y + 46], [x + w * .5, y + 80], [x + w, 400]])); c.fillStyle = 'rgba(255,255,255,.75)'; c.fill(poly([[x - w * .16, y + 40], [x, y], [x + w * .2, y + 46], [x + w * .06, y + 34], [x - w * .04, y + 48]])); } hill(c, 350, 12, 4, rgba(tint(h, -.68))); },
    (c, h) => { air(c, h, .6); glow(c, 100, 232, 110, [255, 240, 200], .9); c.fillStyle = '#fffaea'; c.beginPath(); c.arc(100, 214, 22, 0, TAU); c.fill(); c.fillStyle = grad(c, 246, 400, rgba(tint(h, -.1)), rgba(tint(h, -.66))); c.fillRect(0, 246, 200, 160); add(c, () => { const r = rng(4); for (let j = 0; j < 60; j++) { const q = r(); c.fillStyle = `rgba(255,244,210,${.75 * r()})`; c.fillRect(100 + (r() - .5) * (16 + 90 * q) - 8, 248 + q * 150, 10 + 16 * q, 1.6); } }); c.fillStyle = rgba(tint(h, -.76)); c.fill(curve([[104, 262, 1], [112, 278], [146, 278], [158, 260, 1]])); c.fill(poly([[129, 262], [129, 194], [154, 254]])); c.fill(poly([[125, 262], [125, 204], [108, 254]])); c.fillRect(126.4, 188, 1.8, 76); },
    (c, h) => { air(c, h); moon(c, 124, 178, 20, [255, 246, 220], .6); hill(c, 292, 14, 9, rgba(tint(h, -.3))); const r = rng(6); for (const [y, a, s, m] of [[318, -.46, 66, 13], [350, -.62, 104, 9]]) { c.fillStyle = rgba(tint(h, a)); for (let j = 0; j < m; j++) pine(c, r() * 210 - 5, y + r() * 18, s * (.7 + r() * .7)); c.fillRect(0, y + 8, 200, 100); } c.fillStyle = rgba(tint(h, -.84)); for (const x of [-4, 204]) pine(c, x, 410, 250); glow(c, 100, 380, 80, [255, 244, 210], .8, 26); },
    (c, h) => { air(c, h); glow(c, 100, 270, 120, [255, 240, 200], .8); hill(c, 332, 16, 14, rgba(tint(h, -.4))); c.fillStyle = rgba(tint(h, -.64)); for (const [x, y, w] of [[62, 220, 15], [100, 168, 19], [138, 206, 14], [80, 262, 40], [124, 262, 40]]) { c.fillRect(x - w, y, w * 2, 180); if (w < 30) c.fill(poly([[x - w - 5, y], [x, y - w * 2.5], [x + w + 5, y]])); } c.fillStyle = '#ffe9a8'; for (const [x, y] of [[62, 240], [100, 194], [100, 224], [138, 228], [82, 282], [118, 284], [100, 270]]) { glow(c, x, y + 4, 13, [255, 210, 120], .9); c.beginPath(); c.roundRect(x - 2.6, y, 5.2, 10, 2.6); c.fill(); } hill(c, 362, 9, 5, rgba(tint(h, -.8))); },
    (c, h) => { air(c, h, .8); for (const [x, y, w, s] of [[56, 170, 40, 1], [146, 128, 30, 2], [118, 262, 56, 3], [30, 300, 26, 4]]) { const r = rng(s); c.fillStyle = rgba(tint(h, -.62)); c.fill(curve([[x - w, y, 1], [x - w * .6, y + w * .5], [x - w * .2, y + w * .8], [x, y + w * 1.35], [x + w * .28, y + w * .7], [x + w * .7, y + w * .44], [x + w, y, 1], [x, y - 5]])); c.fillStyle = rgba(tint(h, .1)); c.fill(curve([[x - w, y, 1], [x, y - 7], [x + w, y, 1], [x, y + 6]])); c.fillStyle = rgba(tint(h, -.5)); for (let j = 0; j < 4; j++) pine(c, x + (r() - .5) * w * 1.3, y - 1, w * (.5 + r() * .5)); if (s === 3) { add(c, () => { c.fillStyle = grad(c, y, 400, 'rgba(255,255,255,.9)', 'rgba(255,255,255,.1)'); c.fillRect(x - 22, y + 2, 7, 150); }); } } fog(c, 370, 60, [255, 250, 235], .8, 3); },
    (c, h) => { const g = c.createLinearGradient(0, 0, 0, 400); g.addColorStop(0, '#050a24'); g.addColorStop(.7, rgba(tint(h, -.45))); g.addColorStop(1, rgba(tint(h, .3))); c.fillStyle = g; c.fillRect(0, 0, 200, 400); const r = rng(9); for (let j = 0; j < 60; j++) star(c, r() * 200, r() * 240, .4 + r() * .9, [255, 255, 255], .8 * r()); add(c, () => { for (let j = 0; j < 3; j++) for (let x = -4; x < 204; x += 3) { const y = 128 + j * 40 + 26 * Math.sin(x * .034 + j * 2), l = 90 + 30 * Math.sin(x * .07 + j), q = c.createLinearGradient(0, y - l, 0, y); q.addColorStop(0, 'rgba(120,255,210,0)'); q.addColorStop(1, `rgba(${j ? '150,255,200' : '190,160,255'},.32)`); c.fillStyle = q; c.fillRect(x, y - l, 3, l); } }); c.fillStyle = 'rgba(232,246,255,.95)'; c.fill(poly([[-5, 400], [-5, 300], [26, 262], [54, 300], [86, 278], [118, 318], [150, 256], [178, 296], [205, 280], [205, 400]])); c.fillStyle = rgba(tint(h, .3), .7); c.fill(poly([[26, 262], [54, 300], [40, 400], [20, 400]])); c.fill(poly([[150, 256], [178, 296], [170, 400], [140, 400]])); },
    (c, h) => { air(c, h); glow(c, 58, 176, 100, [255, 244, 210], 1); c.fillStyle = '#fffbea'; c.beginPath(); c.arc(58, 176, 26, 0, TAU); c.fill(); for (const [x, y, w] of [[128, 196, 78], [60, 262, 46]]) { c.fillStyle = rgba(tint(h, -.24)); c.fill(poly([[x - w, 330], [x, y], [x + w, 330]])); c.fillStyle = rgba(tint(h, -.56)); c.fill(poly([[x, y], [x + w, 330], [x + w * .24, 330]])); } hill(c, 322, 13, 21, rgba(tint(h, -.36))); hill(c, 352, 12, 8, rgba(tint(h, -.6)), .02); },
    (c, h) => { air(c, h); glow(c, 100, 190, 130, tint(h, .5), .8); c.fillStyle = rgba(tint(h, -.74)); c.fill(curve([[72, 410, 1], [88, 330], [90, 250], [78, 210, 1], [98, 236], [104, 206, 1], [110, 240], [126, 212, 1], [112, 256], [114, 330], [132, 410, 1]])); const r = rng(12); for (let j = 0; j < 90; j++) { const a = r() * TAU, d = Math.sqrt(r()), x = 100 + Math.cos(a) * d * 88, y = 158 + Math.sin(a) * d * 66; c.fillStyle = rgba(tint(h, -.6 + r() * .9), .85); c.beginPath(); c.arc(x, y, 7 + r() * 11, 0, TAU); c.fill(); } for (let j = 0; j < 26; j++) glow(c, 20 + r() * 160, 100 + r() * 220, 8, [255, 244, 190], .9); hill(c, 366, 10, 3, rgba(tint(h, -.82))); }
  ];

  /* Ковка на створках: поле 120 × 220 с серединой в центре двери, рисуется линией. */
  const rays = (m, a, b, t0 = 0) => join(...Array.from({length: m}, (_, j) => { const q = t0 + j / m * TAU; return line([Math.cos(q) * a, Math.sin(q) * a], [Math.cos(q) * b, Math.sin(q) * b]); }));
  const IRON = [
    () => join(ring(0, 0, 17), ring(0, 0, 40), rays(16, 21, 36)),
    () => join(...[-42, -22, 0, 22, 42].map(y => line([-46, y], [-32, y - 9], [-16, y], [0, y + 9], [16, y], [32, y - 9], [46, y]))),
    () => join(line([0, 60], [0, -46]), ...[-30, -12, 8, 28].map((y, j) => line([0, y + 16], [-14 - j * 6, y + 6], [-22 - j * 7, y - 8])), ...[-30, -12, 8, 28].map((y, j) => line([0, y + 16], [14 + j * 6, y + 6], [22 + j * 7, y - 8])), ring(0, -52, 5)),
    () => join(ring(0, -6, 38), line(...[[-26, 24], [-26, -14], [-17, -14], [-17, -4], [-6, -4], [-6, -20], [6, -20], [6, -4], [17, -4], [17, -14], [26, -14], [26, 24], [-26, 24]].map(q => [...q, 1])), line([0, -20, 1], [0, -36, 1], [11, -31, 1], [0, -27, 1])),
    () => join(...Array.from({length: 6}, (_, j) => { const a = j / 6 * TAU, x = Math.cos(a) * 26, y = Math.sin(a) * 26; return ring(x, y, 17); }), ring(0, 0, 9)),
    () => join(rays(6, 4, 44, Math.PI / 6), ...Array.from({length: 6}, (_, j) => { const a = Math.PI / 6 + j / 6 * TAU, u = Math.cos(a), v = Math.sin(a); return line([u * 30 - v * 12, v * 30 + u * 12, 1], [u * 19, v * 19, 1], [u * 30 + v * 12, v * 30 - u * 12, 1]); })),
    () => join(ring(-1, 0, 38), line([12, -34], [-14, -26], [-24, 0], [-14, 26], [12, 34]), line([12, -34], [0, -18], [-4, 0], [0, 18], [12, 34]), ring(20, 0, 4)),
    () => join(line([-48, 0], [-22, -24], [0, -30], [22, -24], [48, 0], [22, 24], [0, 30], [-22, 24], [-48, 0]), ring(0, 0, 15), ring(0, 0, 5), rays(12, 34, 46))
  ];

  P.room('doors', {name: 'Двери в ночи', art(n) {
    const pitch = Math.min(244, 1490 / n), k = Math.min(1.12, pitch / 212), rand = rng(7114);
    const xs = Array.from({length: n}, (_, i) => 800 + (i - (n - 1) / 2) * pitch), w = 58, J = 150, TOP = J + 92;      // полуширина проёма, высота прямой части и вся высота
    const arch = (e = 0, y = 0) => { const p = new Path2D(); p.moveTo(-w - e, y); p.lineTo(-w - e, -J); p.quadraticCurveTo(-w - e, -J - 62 - e, 0, -TOP - e * 1.35); p.quadraticCurveTo(w + e, -J - 62 - e, w + e, -J); p.lineTo(w + e, y); p.closePath(); return p; };
    const bez = (e, v) => { const u = 1 - v, A = [-w - e, -J], B = [-w - e, -J - 62 - e], C = [0, -TOP - e * 1.35]; return [u * u * A[0] + 2 * u * v * B[0] + v * v * C[0], u * u * A[1] + 2 * u * v * B[1] + v * v * C[1]]; };
    // камни арки: пять в столбе, три в своде с каждой стороны, замковый — последним
    const T = 21, side = [...Array.from({length: 5}, (_, j) => [[-w, -J * j / 5], [-w - T - (j % 2 ? 0 : 4), -J * j / 5], [-w - T - (j % 2 ? 0 : 4), -J * (j + 1) / 5], [-w, -J * (j + 1) / 5]]),
      ...Array.from({length: 3}, (_, j) => { const a = j * .29, b = (j + 1) * .29, mid = (a + b) / 2; return [bez(0, a), bez(T, a), bez(T, mid), bez(T, b), bez(0, b), bez(0, mid)]; })];
    const stones = []; side.forEach(p => { stones.push(p, p.map(([x, y]) => [-x, y])); }); { const a = bez(0, .87), b = bez(T, .87); stones.push([a, b, [-9, b[1] - 20], [9, b[1] - 20], [-b[0], b[1]], [-a[0], a[1]], [0, -TOP]]); }
    const rock = stones.map(p => ({p: poly(p), y: p.reduce((s, q) => s + q[1], 0) / p.length, x: p.reduce((s, q) => s + q[0], 0) / p.length, v: rand()}));
    const outline = arch(0), outer = arch(T), leafL = new Path2D(); leafL.moveTo(-w, 0); leafL.lineTo(-w, -J); leafL.quadraticCurveTo(-w, -J - 62, 0, -TOP); leafL.lineTo(0, 0); leafL.closePath();
    const doors = xs.map((_, i) => { const h = K.HUES[i % 6], view = cv(320, 640), x = view.getContext('2d'); x.scale(1.6, 1.6); VIEWS[i % 8](x, h); return {view, iron: IRON[i % 8]()}; });
    const hinge = join(...[-24, -J + 14].map(y => line([-w + 1, y], [-w + 16, y - 7], [-w + 32, y], [-w + 42, y - 9], [-w + 36, y - 15], [-w + 30, y - 9])), ...[-24, -J + 14].map(y => line([-w + 32, y], [-w + 42, y + 9], [-w + 36, y + 15], [-w + 30, y + 9])));
    const moths = Array.from({length: 6}, () => ({a: rand() * TAU, r: 12 + rand() * 20, v: 1.1 + rand() * 1.4, d: rand() < .5 ? -1 : 1})), coins = Array.from({length: 12}, () => ({x: rand() * 2 - 1, p: rand() * TAU, y: rand()})), rise = Array.from({length: 30}, () => ({d: rand(), x: rand() * 2 - 1, y: rand(), s: .7 + rand() * .9, b: rand() * 2 - 1}));

    return {
      vig: .42, iconSize: 34 * Math.max(.82, Math.min(1, pitch / 210)),
      seats: xs.map(x => ({x, y: 676, w: pitch - 22})),
      anchor: i => ({x: xs[i], y: BASE - 110 * k}),
      icon: (i, st) => ({x: xs[i], y: BASE - (TOP + 88) * k + 3 * Math.sin(st.t * .7 + i)}),
      back(c) {
        sky(c, [[0, '#04061a'], [.55, '#12204f'], [1, '#41579c']], 630); nebula(c, [100, 120, 230], .55, 17, 800, 230); nebula(c, [150, 90, 210], .28, 23, 330, 190, 1200, 440, -.1); stars(c, 460, 600, 171); moon(c, 1392, 120, 38);
        ridge(c, 604, 96, 7, '#22346f', {f: .0045}); fog(c, 588, 120, [136, 156, 240], .5, 13); ridge(c, 610, 44, 19, '#142253', {f: .007, tree: 20}); fog(c, 606, 66, [140, 160, 240], .42, 5); ridge(c, 0, 0, 1, '#090f2c', {fn: x => 608 - 5 * Math.sin(x * .006)});
      },
      live(c, t, st) {
        const all = st.away(300, 3400); if (all > 0) { glow(c, 800, 90, 640, [255, 214, 160], .55 * all, 340); glow(c, 800, 600, 1000, [255, 210, 170], .4 * all, 160); }
        for (let i = 0; i < n; i++) this.door(c, t, st, i);
        fog(c, 620, 44, [150, 170, 240], .34, 23, st.reduced ? 0 : t, 7); reflect(c, WATER, {t, a: .74, dark: [5, 8, 28], wob: st.reduced ? 0 : 8});
        // дорожки света на воде
        for (let i = 0; i < n; i++) { const o = st.ready(i), a = (.16 * smooth(st.level(i) * 7 - 5) + .5 * o) * st.lit(i); if (a > .01) add(c, () => { const x = xs[i], h = st.hue(i), g = c.createLinearGradient(0, WATER, 0, 880); g.addColorStop(0, rgba(tint(h, .2), a * .17)); g.addColorStop(.4, rgba(h, a * .11)); g.addColorStop(1, rgba(h, 0)); c.fillStyle = g; const u = w * k * mix(.2, .92, o); for (let q = 1.12; q > .3; q -= .07) c.fill(poly([[x - u * q, WATER], [x + u * q, WATER], [x + (u + 54 * k) * q, 880], [x - (u + 54 * k) * q, 880]])); }); }
        const g = c.createLinearGradient(0, WATER, 0, 900); g.addColorStop(0, 'rgba(4,7,24,0)'); g.addColorStop(.3, 'rgba(4,7,24,.4)'); g.addColorStop(1, 'rgba(3,5,18,.72)'); c.fillStyle = g; c.fillRect(0, WATER, 1600, 280);
        motes(c, 24, 7, [255, 230, 180], .5, t, [120, 300, 1360, 320], 8);
      },
      door(c, t, st, i) {
        const lit = st.lit(i); if (lit <= 0) return;
        const x = xs[i], d = doors[i], h = st.hue(i), s = st.level(i) * 7, ready = st.ready(i), open = smooth(ready * 1.05), fight = st.mood(i, 'fight'), loot = st.mood(i, 'loot'), rest = st.mood(i, 'rest'), gain = st.gain(i), step = gain < 0 || gain > 1700 ? 0 : Math.sin(Math.PI * gain / 1700), since = st.since(i), flash = since < 0 || since > 1500 ? 0 : Math.pow(1 - since / 1500, 2), away = st.away(300, 3000);
        const leaf = smooth((s - 2.7) / 1), iron = smooth((s - 3.7) / 1.2), lamp = smooth((s - 4.8) / .8), slit = smooth((s - 5.6) / 1.2), pale = tint(h, .5), knock = st.reduced ? 0 : fight * Math.max(0, Math.sin(st.ms / 210 + i)) ** 6;
        glow(c, x, BASE - 130 * k, (170 + 110 * open + 40 * step) * k, open > .2 ? tint(h, .15) : h, (.14 + .1 * lit + .2 * step + .1 * slit + .36 * open + .3 * away) * lit, (190 + 90 * open) * k);
        c.save(); c.translate(x, BASE + 2); c.scale(k, k); c.lineCap = c.lineJoin = 'round';
        // контур света — чертёж будущей двери
        const plan = lit * (1 - smooth((s - 2.6) / 1)); if (plan > 0) { c.save(); c.setLineDash([4, 9]); c.lineDashOffset = st.reduced ? 0 : -t * 9; c.strokeStyle = rgba(tint(h, .45), .95 * plan); c.lineWidth = 2.2; c.stroke(outline); c.setLineDash([]); c.strokeStyle = rgba(h, .28 * plan); c.lineWidth = 8; c.stroke(outline); c.restore(); }
        if (flash > 0) { glow(c, 0, -110, 170, h, flash); glow(c, 0, -110, 46, [255, 246, 220], flash); }
        // камни арки
        rock.forEach((r, j) => { const q = smooth((s - .5) * STONES / 2.5 - j + .4); if (q <= 0) return; c.save(); c.translate(r.x * .5 * (1 - q), -46 * (1 - q)); c.globalAlpha = q; c.fillStyle = `rgb(${20 + r.v * 13 | 0},${28 + r.v * 15 | 0},${66 + r.v * 22 | 0})`; c.fill(r.p); c.strokeStyle = 'rgba(156,178,250,.52)'; c.lineWidth = 1.1; c.stroke(r.p); if (q < 1) glow(c, r.x, r.y, 34, pale, .9 * Math.sin(Math.PI * q)); c.restore(); });
        if (leaf > 0) {
          c.save(); c.clip(outline);
          if (open > 0) {
            c.globalAlpha = 1; c.drawImage(d.view, -80, -318, 160, 320); glow(c, 0, -34, 90, [255, 244, 214], .55 * open); if (away > 0) { c.fillStyle = `rgba(255,248,226,${.72 * away})`; c.fillRect(-w, -TOP, w * 2, TOP); }
          } else { c.fillStyle = 'rgba(5,8,26,.9)'; c.globalAlpha = leaf; c.fillRect(-w, -TOP, w * 2, TOP); }
          c.restore();
          for (const side of [-1, 1]) {
            c.save(); c.scale(-side, 1); c.translate(-w, 0); c.transform(mix(1, .24, open), .34 * open, 0, 1, 0, 0); c.translate(w, 0); c.globalAlpha = leaf;
            const g = c.createLinearGradient(-w, -TOP, 0, 0); g.addColorStop(0, rgba(tint(h, -.5))); g.addColorStop(1, rgba(tint(h, -.76))); c.fillStyle = g; c.fill(leafL); c.strokeStyle = rgba(tint(h, -.88), .8); c.lineWidth = 1.2; c.save(); c.clip(leafL); for (let j = 1; j < 4; j++) { c.beginPath(); c.moveTo(-w + j * w / 4, 0); c.lineTo(-w + j * w / 4, -TOP); c.stroke(); } c.restore();
            c.strokeStyle = rgba(tint(h, .4), .5); c.lineWidth = 1.2; c.stroke(leafL);
            if (iron > 0) { c.save(); c.clip(leafL); if (side > 0) c.scale(-1, 1); c.setLineDash([300, 300]); c.lineDashOffset = 300 * (1 - iron); c.strokeStyle = rgba(GOLD, .28 * iron); c.lineWidth = 5; c.translate(0, -112); c.stroke(d.iron); c.strokeStyle = `rgba(255,226,160,${.95 * iron})`; c.lineWidth = 1.9; c.stroke(d.iron); c.translate(0, 112); if (side > 0) c.scale(-1, 1); c.stroke(hinge); c.restore(); }
            if (iron > .5) { c.strokeStyle = rgba(GOLD, .95); c.lineWidth = 2.8; c.beginPath(); c.moveTo(-8, -62); c.lineTo(-8, -36 + 4 * knock); c.stroke(); }
            c.restore();
          }
          if (slit > 0 && open < 1) { const a = slit * (1 - open) * (st.reduced ? 1 : .86 + .14 * Math.sin(t * 1.9 + i)); add(c, () => { c.fillStyle = rgba(tint(h, .7), a); c.fillRect(-1.2, -TOP + 6, 2.4, TOP - 6); c.fillRect(-w, -3, w * 2, 3.4); }); glow(c, 0, -90, 26, pale, .85 * a, 130); glow(c, 0, 0, 92, tint(h, .3), .9 * a, 20); }
        }
        if (knock > .02) { glow(c, 0, -100, 90 * knock + 20, [255, 110, 80], .7 * knock); add(c, () => { c.strokeStyle = `rgba(255,150,110,${.8 * knock})`; c.lineWidth = 2; c.beginPath(); c.arc(0, -100, 30 + 46 * (1 - knock), 0, TAU); c.stroke(); }); }
        // фонари на столбах
        if (lamp > 0) for (const e of [-1, 1]) { const X = e * (w + T + 15), Y = -128, sway = st.reduced ? 0 : 1.6 * Math.sin(t * 1.3 + i + e); c.strokeStyle = '#0a1030'; c.lineWidth = 3; c.stroke(line([e * (w + T - 2), Y - 22], [e * (w + T + 8), Y - 28], [X, Y - 22])); glow(c, X + sway, Y, (46 + 10 * Math.sin(t * 5 + i * 2 + e)) * lamp, [255, 186, 96], .95 * lamp); c.save(); c.translate(X + sway, Y); c.globalAlpha = lamp; c.fillStyle = '#ffe6ae'; c.beginPath(); c.roundRect(-5, -10, 10, 19, 4); c.fill(); c.strokeStyle = '#0a1030'; c.lineWidth = 2; c.stroke(); c.fillStyle = '#0a1030'; c.fill(poly([[-8, -10], [0, -20], [8, -10]])); c.fillRect(-7, 9, 14, 3); c.restore(); }
        if (rest > 0 && !st.reduced) for (const m of moths) { const a = m.a + t * m.v; glow(c, m.d * (w + T + 15) + Math.cos(a) * m.r, -128 + Math.sin(a * 1.6) * m.r, 7, [255, 226, 176], rest * (.5 + .5 * Math.sin(t * 7 + m.a))); }
        if (loot > 0) for (const m of coins) { const X = m.x * (w + 12), z = .35 + .65 * Math.abs(Math.sin(t * 1.8 + m.p)); c.fillStyle = `rgba(255,214,120,${loot})`; c.beginPath(); c.ellipse(X, -1 - 5 * m.y, 6, 2.6, 0, 0, TAU); c.fill(); glow(c, X, -3 - 5 * m.y, 15 * z, GOLD, loot * z); }
        c.restore();
        if (ready > 0) st.sign(c, x, BASE - (TOP + 88) * k, 44 * Math.max(.85, Math.min(1, k)), ready * (1 - st.away(200, 1100)));
        if (st.left >= 0 && !st.reduced) for (const r of rise) { const e = cl((st.left - 300 - i * 110 - r.d * 1900) / 1700); if (e <= 0 || e >= 1) continue; const q = smooth(e), u = 1 - q, x0 = x + r.x * w * .8 * k, y0 = BASE - 20 - r.y * J * k, X = u * u * x0 + 2 * u * q * (mix(x, 800, .25) + r.b * 70) + q * q * 800, Y = u * u * y0 + 2 * u * q * 150 + q * q * 74; glow(c, X, Y, 13 * r.s, e > .6 ? GOLD : pale, .9 * Math.sin(Math.PI * Math.min(1, e * 1.1))); glow(c, X, Y, 3.8 * r.s, [255, 250, 230], .9); }
      }
    };
  }});
})();
