/* Комната «Личные созвездия»: ночь над озером, у каждого в небе своё созвездие из восьми звёзд — корона, чаша, лира, корабль,
   ключ, башня, лебедь, змей. Шаг обучения зажигает звезду и дотягивает до неё линию. Готов — фигура замыкается и проступает
   рисунком, как в старом звёздном атласе, над ней знак кампании. Бой — мимо летят метеоры, добыча — со звёзд сыплется
   золото, отдых — вокруг плывут огоньки. Готовы все — созвездия поднимаются и сходятся в знак наверху. */
(function () {
  'use strict';
  const P = window.RitualPaint, K = window.SceneKit;
  if (!P || !K) return;
  const {TAU, mix, cl, smooth, rng, rgba, tint, add, curve, fog, sky, glow, nebula, stars, star, ridge, reflect, motes} = K;
  const LAKE = 640, GOLD = [255, 214, 140];

  // Поле фигуры ±72 × ±90. dots — звёзды в порядке шагов; ties — линии [от, до], линия ждёт свою вторую звезду;
  // last — линии, которые замыкают фигуру у готового. body — рисунок фигуры, ink — его тонкие черты.
  const line = (...p) => curve(p, false), oval = (x, y, rx, ry = rx, a0 = 0, a1 = TAU) => { const p = new Path2D(); p.ellipse(x, y, rx, ry, 0, a0, a1); return p; };
  const flip = p => p.map(([x, y, s]) => [-x, y, s]);
  const FIGURES = [
    {name: 'Корона', dots: [[-60, 58], [-72, -34], [-35, 10], [0, -66], [35, 10], [72, -34], [60, 58], [0, 68]], ties: [[0, 1], [1, 2], [2, 3], [3, 4], [4, 5], [5, 6], [6, 7]], last: [[7, 0]],
      body: () => curve([[-60, 58, 1], [-72, -34, 1], [-35, 10, 1], [0, -66, 1], [35, 10, 1], [72, -34, 1], [60, 58, 1], [30, 66], [0, 68], [-30, 66]]),
      ink: () => [line([-63, 36], [-30, 44], [0, 46], [30, 44], [63, 36]), oval(0, 22, 8, 11), oval(-34, 28, 5, 7), oval(34, 28, 5, 7), oval(0, -76, 6), oval(-74, -43, 5), oval(74, -43, 5)]},
    {name: 'Чаша', dots: [[-54, -76], [-46, -20], [-9, 24], [-34, 82], [34, 82], [9, 24], [46, -20], [54, -76]], ties: [[0, 1], [1, 2], [2, 3], [3, 4], [4, 5], [5, 6], [6, 7]], last: [[7, 0]],
      body: () => curve([[-54, -76, 1], [-54, -44], [-46, -18], [-26, 10], [-8, 24], [-6, 50], [-14, 70], [-34, 82, 1], [34, 82, 1], [14, 70], [6, 50], [8, 24], [26, 10], [46, -18], [54, -44], [54, -76, 1]]),
      ink: () => [oval(0, -76, 54, 9), line([-52, -44], [-24, -34], [0, -31], [24, -34], [52, -44]), oval(0, 38, 11, 6), line([-54, -62], [-74, -58], [-76, -30], [-48, -20]), line([54, -62], [74, -58], [76, -30], [48, -20]), line([0, -22], [-9, -8], [0, 6], [9, -8], [0, -22])]},
    {name: 'Лира', dots: [[-24, 76], [-56, 26], [-34, -26], [-60, -82], [60, -82], [34, -26], [56, 26], [24, 76]], ties: [[0, 1], [1, 2], [2, 3], [3, 4], [4, 5], [5, 6], [6, 7]], last: [[7, 0]],
      body: () => curve([[-24, 76], [-52, 54], [-58, 20], [-42, -8], [-36, -34], [-46, -62], [-66, -84], [-50, -80], [-26, -56], [-22, -28], [-30, 0], [-36, 26], [-26, 46], [0, 54], [26, 46], [36, 26], [30, 0], [22, -28], [26, -56], [50, -80], [66, -84], [46, -62], [36, -34], [42, -8], [58, 20], [52, 54], [24, 76], [0, 82]]),
      ink: () => [line([-46, -60], [0, -56], [46, -60]), line([-15, -56], [-13, 50]), line([-5, -56], [-4, 54]), line([5, -56], [4, 54]), line([15, -56], [13, 50]), oval(0, 66, 7, 5)]},
    {name: 'Корабль', dots: [[-72, 34], [-42, 76], [42, 76], [74, 26], [2, 34], [2, -84], [58, 12], [-50, 14]], ties: [[0, 1], [1, 2], [2, 3], [3, 4], [4, 5], [5, 6], [5, 7]], last: [[4, 0], [6, 4], [7, 4]],
      body: () => { const p = curve([[-74, 32, 1], [-62, 58], [-42, 76], [0, 80], [42, 76], [62, 54], [76, 24, 1], [44, 38], [0, 42], [-40, 38]]); p.addPath(curve([[6, -78, 1], [36, -44], [58, 12, 1], [30, 18], [6, 18, 1]])); p.addPath(curve([[-4, -66, 1], [-34, -30], [-50, 14, 1], [-26, 20], [-4, 18, 1]])); return p; },
      ink: () => [line([1, 42], [1, -92]), line([1, -92], [18, -86], [30, -92], [30, -82], [16, -77], [1, -82]), line([-66, 50], [-30, 58], [0, 60], [36, 57], [68, 42]), line([8, -40], [26, -34], [40, -30]), line([8, -8], [30, -6], [52, -4]), line([-6, -22], [-24, -18], [-40, -8]), oval(-26, 68, 3), oval(0, 70, 3), oval(26, 68, 3)]},
    {name: 'Ключ', dots: [[0, -88], [-36, -54], [0, -20], [36, -54], [0, 36], [0, 86], [34, 82], [30, 44]], ties: [[0, 1], [1, 2], [2, 3], [2, 4], [4, 5], [5, 6], [4, 7]], last: [[3, 0], [7, 6]],
      body: () => { const p = curve([[0, -92], [-30, -84], [-42, -54], [-30, -26], [-7, -17, 1], [-7, 88, 1], [36, 88, 1], [36, 74, 1], [24, 74, 1], [24, 64, 1], [34, 64, 1], [34, 40, 1], [7, 40, 1], [7, -17, 1], [30, -26], [42, -54], [30, -84]]); return p; },
      ink: () => [oval(0, -54, 25, 23), oval(0, -78, 5), oval(-26, -54, 5), oval(26, -54, 5), oval(0, -54, 8), line([-11, -8], [11, -8]), line([-11, 0], [11, 0])]},
    {name: 'Башня', dots: [[-36, 86], [-30, -22], [-48, -48], [-46, -86], [46, -86], [48, -48], [30, -22], [36, 86]], ties: [[0, 1], [1, 2], [2, 3], [3, 4], [4, 5], [5, 6], [6, 7]], last: [[7, 0]],
      body: () => K.poly([[-36, 86], [-30, -22], [-48, -48], [-48, -86], [-30, -86], [-30, -70], [-10, -70], [-10, -86], [10, -86], [10, -70], [30, -70], [30, -86], [48, -86], [48, -48], [30, -22], [36, 86]]),
      ink: () => [line([-46, -48], [46, -48]), line([-30, -22], [30, -22]), curve([[-13, 86, 1], [-13, 58], [0, 42], [13, 58], [13, 86, 1]]), curve([[-6, 22, 1], [-6, 2], [0, -6], [6, 2], [6, 22, 1]]), line([-32, 24], [-18, 24]), line([18, 34], [34, 34]), line([14, 6], [31, 6]), line([-34, 62], [-20, 62]), line([-30, -2], [-16, -2])]},
    {name: 'Лебедь', dots: [[0, -90], [5, -44], [0, 6], [-38, -14], [-74, 32], [38, -14], [74, 32], [0, 84]], ties: [[0, 1], [1, 2], [2, 3], [3, 4], [2, 5], [5, 6], [2, 7]], last: [],
      body: () => curve([[-1, -98, 1], [6, -86], [7, -66], [8, -44], [9, -22], ...[[26, -26], [46, -22], [62, -2], [78, 36, 1], [64, 30, 1], [60, 44, 1], [48, 32, 1], [42, 46, 1], [32, 32, 1], [24, 42, 1], [14, 32]], [10, 52], [22, 80, 1], [0, 90, 1], [-22, 80, 1], [-10, 52], ...flip([[26, -26], [46, -22], [62, -2], [78, 36, 1], [64, 30, 1], [60, 44, 1], [48, 32, 1], [42, 46, 1], [32, 32, 1], [24, 42, 1], [14, 32]]).reverse(), [-7, -22], [-2, -44], [-4, -66], [-7, -84]]),
      ink: () => [line([12, 2], [34, 2], [56, 16]), line([-12, 2], [-34, 2], [-56, 16]), line([12, 16], [30, 16], [44, 26]), line([-12, 16], [-30, 16], [-44, 26]), line([0, 40], [0, 84]), line([-4, 44], [-12, 78]), line([4, 44], [12, 78])]},
    {name: 'Змей', dots: [[52, -62], [22, -88], [-34, -66], [-28, -26], [26, -4], [44, 42], [0, 74], [-62, 58]], ties: [[0, 1], [1, 2], [2, 3], [3, 4], [4, 5], [5, 6], [6, 7]], last: [],
      body: () => curve([[70, -56, 1], [58, -76], [28, -99], [-14, -93], [-47, -68], [-46, -34], [-18, -12], [12, 2], [29, 20], [28, 44], [2, 60], [-34, 62], [-76, 48, 1], [-44, 76], [0, 89], [40, 72], [59, 40], [46, 0], [14, -20], [-16, -36], [-20, -60], [2, -74], [22, -74], [36, -58], [52, -48]]),
      ink: () => [oval(48, -67, 3), line([68, -56], [82, -48], [88, -52]), line([82, -48], [84, -40]), ...[[-33, -76, -24, -62], [-46, -50, -22, -48], [-32, -22, -16, -36], [2, -4, 12, -20], [28, 14, 44, 0], [30, 36, 58, 36], [16, 54, 30, 76], [-12, 63, -8, 87]].map(([a, b, c, d]) => line([a, b], [(a + c) / 2 + 3, (b + d) / 2 + 3], [c, d]))]}
  ];

  P.room('constel', {name: 'Личные созвездия', art(n) {
    const pitch = Math.min(244, 1490 / n), k = Math.min(1.44, pitch / 162), rand = rng(4417);
    const spots = Array.from({length: n}, (_, i) => ({x: 800 + (i - (n - 1) / 2) * pitch, y: 372 + (i % 2 ? 20 : -16)}));
    const figures = spots.map((_, i) => { const f = FIGURES[i % FIGURES.length]; return {...f, shape: f.body(), lines: f.ink()}; });
    const flies = Array.from({length: 7}, () => ({a: rand() * TAU, r: .7 + rand() * .5, h: rand() * 2 - 1, v: .2 + rand() * .3}));
    const dust = Array.from({length: 16}, (_, j) => ({s: j % 8, x: rand() * 2 - 1, d: rand(), v: .28 + rand() * .2}));
    const place = (i, st) => { const q = st.reduced ? 0 : st.away(200 + i * 130, 4100 + i * 130), p = spots[i], u = 1 - q; return {q, x: u * u * p.x + 2 * u * q * mix(p.x, 800, .3) + q * q * 800, y: u * u * p.y + 2 * u * q * (p.y - 230) + q * q * 78, k: k * mix(1, .16, q), a: st.reduced ? 1 - st.away(300, 1200) : (1 - .62 * q) * (1 - smooth((q - .86) / .14))}; };

    return {
      vig: .42, iconSize: 34 * Math.max(.82, Math.min(1, pitch / 210)),
      seats: spots.map(p => ({x: p.x, y: 676, w: pitch - 22})),
      anchor: i => ({x: spots[i].x + figures[i].dots[0][0] * k, y: spots[i].y + figures[i].dots[0][1] * k}),
      icon: (i, st) => ({x: spots[i].x, y: spots[i].y - 100 * k - 32 + 3 * Math.sin(st.t * .7 + i)}),
      back(c) {
        sky(c, [[0, '#04061a'], [.6, '#10184a'], [1, '#33407e']], 648); nebula(c, [100, 100, 230], .55, 10, 760, 270, 1900, 560, -.06); nebula(c, [60, 160, 200], .25, 20, 1200, 200, 1200, 400, .15);
        stars(c, 380, 610, 101, 0, .7); ridge(c, 616, 64, 7, '#19245a', {f: .005}); fog(c, 612, 80, [120, 136, 230], .5, 7); ridge(c, 638, 26, 17, '#0a102e', {f: .006, tree: 16});
      },
      live(c, t, st) {
        const dawn = st.away(300, 3600);
        if (dawn > 0) { glow(c, 800, 90, 620, [255, 206, 140], .5 * dawn, 330); glow(c, 800, 640, 900, [170, 180, 255], .3 * dawn, 120); }
        for (let i = 0; i < n; i++) {
          const f = figures[i], h = st.hue(i), lit = st.lit(i); if (lit <= 0) continue;
          const at = place(i, st), level = st.level(i) * 8, ready = st.ready(i), fight = st.mood(i, 'fight'), loot = st.mood(i, 'loot'), rest = st.mood(i, 'rest'), pale = tint(h, .45), seen = lit * at.a; if (seen <= .01) continue;
          const since = st.since(i), flash = since < 0 || since > 1500 ? 0 : Math.pow(1 - since / 1500, 2), gain = st.gain(i), step = gain < 0 || gain > 1700 ? 0 : Math.sin(Math.PI * gain / 1700);
          glow(c, at.x, at.y, 170 * at.k, h, (.2 + .3 * ready + .14 * step) * seen, 150 * at.k);
          c.save(); c.translate(at.x, at.y); c.scale(at.k, at.k); c.lineCap = c.lineJoin = 'round';
          // рисунок фигуры: у занятого чуть угадывается, у готового проступает
          const art = .05 * cl(level / 8) + ready; c.save(); c.globalCompositeOperation = 'lighter'; c.globalAlpha = seen;
          if (ready > 0) { const g = c.createLinearGradient(0, -95, 0, 95); g.addColorStop(0, rgba(tint(h, .3), .36 * ready)); g.addColorStop(1, rgba(h, .1 * ready)); c.fillStyle = g; c.fill(f.shape); }
          c.strokeStyle = rgba(pale, .62 * cl(art)); c.lineWidth = 1.15; c.stroke(f.shape); c.strokeStyle = rgba(pale, .46 * cl(art)); c.lineWidth = .9; for (const p of f.lines) c.stroke(p); c.restore();
          // линии между звёздами
          add(c, () => {
            for (const [a, b] of [...f.ties, ...f.last]) {
              const q = f.last.some(e => e[0] === a && e[1] === b) ? ready : smooth(level - b); if (q <= 0) continue;
              const [x0, y0] = f.dots[a], [x1, y1] = f.dots[b], x = mix(x0, x1, q), y = mix(y0, y1, q), shake = fight * 1.4 * Math.sin(st.ms / 34 + a);
              for (const [w, col, o] of [[5, h, .3 + .16 * ready], [1.5, pale, .85]]) { c.strokeStyle = rgba(col, o * seen); c.lineWidth = w; c.beginPath(); c.moveTo(x0, y0 + shake); c.lineTo(x, y - shake); c.stroke(); }
              if (q < 1) { glow(c, x, y, 17, pale, seen); glow(c, x, y, 5, [255, 255, 255], seen); }
            }
          });
          // звёзды: горят пройденные, остальные ждут тонкими кружками
          f.dots.forEach(([x, y], j) => {
            const on = Math.max(j ? 0 : .6, cl(level - j)) * seen, tw = st.reduced ? 1 : .86 + .14 * Math.sin(t * 1.5 + j * 1.7 + i), pop = j === 0 ? flash : level - j > 0 && level - j < 1 ? Math.sin(Math.PI * (level - j)) : 0;
            if (on < seen) { c.strokeStyle = rgba([200, 212, 255], .5 * (seen - on)); c.lineWidth = .9; c.beginPath(); c.arc(x, y, 3.6, 0, TAU); c.stroke(); }
            if (on > 0) { glow(c, x, y, 20 + 42 * pop, h, on * (.7 + .3 * pop)); star(c, x, y, (2.5 + .7 * ready + 2 * pop) * on, fight > .4 ? tint([255, 120, 90], .3) : pale, on * tw); }
          });
          if (!st.reduced) {
            if (loot > 0) for (const d of dust) { const e = (t * d.v + d.d) % 1, [x, y] = f.dots[d.s]; if (d.s > level) continue; glow(c, x + d.x * 9 * e, y + 70 * e * e, 5.5, GOLD, loot * Math.sin(Math.PI * e) * seen); }
            if (rest > 0) for (const d of flies) { const a = d.a + t * d.v; glow(c, Math.cos(a) * 82 * d.r, d.h * 74 + 8 * Math.sin(a * 2.3), 8, [255, 214, 160], rest * (.4 + .5 * Math.sin(t * 1.3 + d.a * 5) ** 2) * seen); }
            if (fight > 0) add(c, () => { for (let j = 0; j < 3; j++) { const e = (t * .55 + j * .37 + i * .21) % 1, x = mix(-120, 120, e), y = -70 + j * 44 + x * .34, a = fight * Math.sin(Math.PI * e) * seen, g = c.createLinearGradient(x - 46, y - 16, x, y); g.addColorStop(0, 'rgba(255,140,100,0)'); g.addColorStop(1, `rgba(255,226,196,${a})`); c.strokeStyle = g; c.lineWidth = 1.7; c.beginPath(); c.moveTo(x - 46, y - 16); c.lineTo(x, y); c.stroke(); } });
          }
          c.restore();
          if (ready > 0 && at.q < 1) {
            const out = ready * (1 - cl(at.q * 3)) * (st.reduced ? at.a : 1), p = spots[i]; st.sign(c, p.x, p.y - 100 * k - 30, 40 * Math.max(.85, Math.min(1, pitch / 210)), out);
            c.save(); c.globalAlpha = out * .9; c.fillStyle = '#e6ecff'; c.font = `${Math.round(20 * Math.max(.88, Math.min(1, pitch / 210)))}px Georgia, serif`; c.textAlign = 'center'; if ('letterSpacing' in c) c.letterSpacing = '3px'; c.shadowColor = '#050818'; c.shadowBlur = 8; c.fillText(f.name, p.x + 1.5, p.y + 98 * k + 32); c.restore();
          }
        }
        reflect(c, LAKE, {t, a: .78, dark: [6, 9, 30], wob: st.reduced ? 0 : 9, k: 1.7});
        const dim = c.createLinearGradient(0, LAKE, 0, 900); dim.addColorStop(0, 'rgba(5,8,28,.18)'); dim.addColorStop(.3, 'rgba(5,8,28,.5)'); dim.addColorStop(1, 'rgba(3,5,18,.7)'); c.fillStyle = dim; c.fillRect(0, LAKE, 1600, 900 - LAKE);
        motes(c, 26, 8, [180, 200, 255], .45, t, [100, 420, 1400, 240], 5);
      }
    };
  }});
})();
