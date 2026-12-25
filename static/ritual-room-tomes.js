/* Комната «Книги судеб»: ночная библиотека, перед каждым парит своя книга. Шаги: переплёт — страницы — золотая рамка —
   знак на обложке — уголки — застёжка с печатью. Готов — книга раскрылась, из неё встаёт картинка из света: замок, корабль,
   дерево…, над ней знак кампании. Бой — книга рвётся из рук и сыплет искрами, добыча — золотая пыль, отдых — ровный тёплый
   свет. Готовы все — страницы улетают в общий знак. */
(function () {
  'use strict';
  const P = window.RitualPaint, K = window.SceneKit;
  if (!P || !K) return;
  const {TAU, mix, cl, smooth, rng, rgba, tint, add, curve, poly, fog, sky, glow, nebula, stars, star, moon, grad, reflect, motes} = K;
  const GOLD = [255, 214, 140], FLOOR = 628, W2 = 64, H2 = 90, line = (...p) => curve(p, false), hard = (...p) => curve(p.map(q => [q[0], q[1], 1]), false);
  const ring = (x, y, r, a = 0, b = TAU) => { const p = new Path2D(); p.arc(x, y, r, a, b); return p; }, join = (...p) => { const o = new Path2D(); p.forEach(q => o.addPath(q)); return o; };
  const rays = (m, a, b, t0 = 0) => join(...Array.from({length: m}, (_, j) => { const q = t0 + j / m * TAU; return hard([Math.cos(q) * a, Math.sin(q) * a], [Math.cos(q) * b, Math.sin(q) * b]); }));

  /* Знаки на обложке: линии в круге радиуса 30. */
  const EMBLEMS = [
    join(ring(0, 0, 11), rays(12, 16, 27)),
    join(ring(0, 0, 25, .75, TAU - .75), line([18, -17], [3, -9], [-3, 0], [3, 9], [18, 17]), ring(17, 0, 2.4)),
    join(line([0, 28], [0, -4]), line([0, 8], [-11, -2], [-15, -14]), line([0, 2], [11, -7], [14, -18]), ring(-15, -17, 7), ring(14, -21, 7), ring(0, -13, 9), line([-13, 28], [0, 23], [13, 28])),
    join(hard([-24, 14], [-26, -12], [-12, 2], [0, -20], [12, 2], [26, -12], [24, 14], [-24, 14]), hard([-23, 21], [23, 21]), ring(0, -24, 2.6)),
    join(ring(0, -14, 11), ring(0, -14, 4), hard([0, -3], [0, 28]), hard([0, 27], [12, 27], [12, 20]), hard([0, 17], [9, 17])),
    join(line([-28, 0], [-14, -13], [0, -17], [14, -13], [28, 0], [14, 13], [0, 17], [-14, 13], [-28, 0]), ring(0, 0, 9), ring(0, 0, 3)),
    join(line([0, -28], [12, -12], [17, 6], [10, 22], [0, 27], [-10, 22], [-17, 6], [-9, -8], [-7, 3], [0, -28]), line([0, 25], [-7, 15], [0, 3], [7, 15], [0, 25])),
    join(hard(...Array.from({length: 11}, (_, j) => { const a = -Math.PI / 2 + j / 10 * TAU, r = j % 2 ? 11 : 27; return [Math.cos(a) * r, Math.sin(a) * r]; })), ring(0, 0, 5))
  ];
  /* Картинки из света над раскрытой книгой: стоят на y = 0, высотой около 100. */
  const tower = (x, w, h) => join(poly([[x - w, 0], [x - w, -h], [x + w, -h], [x + w, 0]]), poly([[x - w - 4, -h], [x, -h - w * 2.3], [x + w + 4, -h]]));
  const VISIONS = [
    join(tower(0, 11, 62), tower(-27, 8, 42), tower(27, 8, 48), poly([[-44, 0], [-44, -24], [44, -24], [44, 0]]), poly([[0, -87], [0, -100], [15, -95]])),
    join(curve([[-46, -18, 1], [-30, 0], [30, 0], [50, -24, 1], [0, -16]]), curve([[-4, -22, 1], [-4, -92, 1], [-34, -56], [-36, -24, 1]]), curve([[2, -22, 1], [2, -84, 1], [34, -54], [38, -26, 1]])),
    join(curve([[-14, 0, 1], [-6, -22], [-5, -44, 1], [5, -44, 1], [6, -22], [14, 0, 1]]), ...[[0, -76, 24], [-24, -58, 18], [24, -60, 19], [-13, -86, 15], [15, -90, 14]].map(([x, y, r]) => ring(x, y, r))),
    join(poly([[-58, 0], [-24, -62], [-8, -36], [14, -96], [34, -46], [42, -56], [62, 0]])),
    join(curve([[-2, -24, 1], [10, -40], [6, -60], [16, -78], [34, -80, 1], [24, -68], [20, -50], [22, -30], [10, -10], [-16, -6], [-46, -2, 1], [-22, -16]]), curve([[4, -44, 1], [-14, -84], [-54, -98, 1], [-44, -72, 1], [-56, -56, 1], [-32, -50, 1], [-26, -30, 1]])),
    join(poly([[-12, 0], [-7, -72], [7, -72], [12, 0]]), poly([[-10, -74], [10, -74], [8, -88], [-8, -88]]), poly([[-11, -88], [0, -102], [11, -88]]), curve([[-46, 0, 1], [-24, -12], [0, -8], [28, -13], [48, 0, 1]])),
    join(poly([[-56, 0], [-56, -7], [56, -7], [56, 0]]), ...[-40, -20, 0, 20, 40].map(x => poly([[x - 5, -8], [x - 4, -56], [x + 4, -56], [x + 5, -8]])), poly([[-50, -57], [50, -57], [50, -65], [-50, -65]]), poly([[-54, -66], [0, -92], [54, -66]])),
    join(curve([[-54, -34], [-34, -56], [0, -62], [30, -50], [50, -60], [66, -84, 1], [62, -56], [74, -42, 1], [52, -44], [30, -26], [-6, -18], [-40, -20]]), curve([[-8, -24, 1], [2, 0, 1], [16, -24, 1]]))
  ];
  const SHEET = curve([[-15, -11, 1], [0, -15], [15, -9, 1], [14, 11, 1], [0, 6], [-15, 10, 1]]);

  P.room('tomes', {name: 'Книги судеб', art(n) {
    const pitch = Math.min(244, 1490 / n), k = Math.min(1.12, pitch / 208), rand = rng(8123), Y = 424;
    const xs = Array.from({length: n}, (_, i) => 800 + (i - (n - 1) / 2) * pitch);
    const pages = Array.from({length: 7}, (_, j) => ({d: j / 7 + rand() * .06, x: rand() * 2 - 1, r: rand() * TAU, v: .11 + rand() * .04, s: .6 + rand() * .5})), gone = Array.from({length: 16}, () => ({d: rand(), b: rand() * 2 - 1, r: rand() * TAU, s: .6 + rand() * .6}));
    const sparks = Array.from({length: 10}, () => ({a: rand() * TAU, d: rand(), v: .9 + rand() * .8})), gold = Array.from({length: 22}, () => ({a: rand() * TAU, r: .8 + rand() * .5, v: .4 + rand() * .5, y: rand() * 2 - 1}));

    return {
      vig: .46, iconSize: 34 * Math.max(.82, Math.min(1, pitch / 210)),
      seats: xs.map(x => ({x, y: 676, w: pitch - 22})),
      anchor: i => ({x: xs[i], y: Y}),
      icon: (i, st) => ({x: xs[i], y: Y - 142 * k + 3 * Math.sin(st.t * .7 + i)}),
      back(c) {
        sky(c, [[0, '#0a0b1e'], [.6, '#1b1a40'], [1, '#33285c']], FLOOR); const r = rng(33);
        // три высоких окна с ночным небом
        const arch = (x, w, top) => { const p = new Path2D(); p.moveTo(x - w, 566); p.lineTo(x - w, top + w); p.quadraticCurveTo(x - w, top + w * .3, x, top); p.quadraticCurveTo(x + w, top + w * .3, x + w, top + w); p.lineTo(x + w, 566); p.closePath(); return p; };
        const wins = [[330, 116, 74], [800, 150, 26], [1270, 116, 74]];
        c.save(); { const all = join(...wins.map(q => arch(...q))); c.clip(all); sky(c, [[0, '#070d30'], [.6, '#1c2b6c'], [1, '#54488f']], 570); nebula(c, [90, 110, 220], .2, 9, 800, 230); stars(c, 520, 560, 191); moon(c, 868, 168, 36, [226, 234, 255], .5); fog(c, 520, 110, [150, 140, 220], .34, 5); K.ridge(c, 560, 60, 12, '#161a48', {f: .008}); } c.restore();
        for (const [x, w, top] of wins) { glow(c, x, 330, w * 2.4, [110, 120, 230], .16, 420); c.strokeStyle = '#0c0b20'; c.lineWidth = 13; c.stroke(arch(x, w, top)); c.lineWidth = 5; c.beginPath(); for (const d of [-.34, .34]) { c.moveTo(x + d * w, top + w * .3); c.lineTo(x + d * w, 566); } for (let y = top + w * 1.05; y < 560; y += 92) { c.moveTo(x - w, y); c.lineTo(x + w, y); } c.stroke(); c.strokeStyle = 'rgba(190,190,255,.35)'; c.lineWidth = 1.6; c.stroke(arch(x, w - 7, top + 8)); }
        // шкафы между окнами: силуэты с корешками и редкими огоньками
        for (const [x0, x1, top] of [[-10, 186, 120], [474, 622, 150], [978, 1126, 150], [1414, 1610, 120]]) { c.fillStyle = '#0b0a1c'; c.fillRect(x0, top, x1 - x0, 520); c.fillRect(x0 - 8, top - 12, x1 - x0 + 16, 14); for (let y = top + 54; y < 620; y += 62) { for (let x = x0 + 8; x < x1 - 12;) { const w = 6 + r() * 9, h = 32 + r() * 16; if (r() < .9) { c.fillStyle = rgba([60 + r() * 40, 46 + r() * 28, 92 + r() * 50], .55 + r() * .3); c.fillRect(x, y - h, w, h); if (r() < .4) { c.fillStyle = 'rgba(255,214,140,.35)'; c.fillRect(x + 1, y - h + 7, w - 2, 1.6); } } x += w + 1.6; } c.fillStyle = '#17142f'; c.fillRect(x0 + 4, y, x1 - x0 - 8, 5); } }
        for (const [x, y] of [[92, 164], [548, 194], [1052, 194], [1508, 164], [30, 412], [1570, 412]]) { glow(c, x, y - 8, 66, [255, 184, 100], .75); c.fillStyle = '#ffe9b8'; c.fill(curve([[x, y - 18], [x + 3, y - 9], [x, y - 4], [x - 3, y - 9]])); c.fillStyle = '#e8d6b4'; c.fillRect(x - 3, y - 4, 6, 14); }
        // лунный свет из окон
        add(c, () => { for (const [x, w] of wins) { const g = c.createLinearGradient(0, 150, 0, 640); g.addColorStop(0, 'rgba(150,160,255,0)'); g.addColorStop(.6, 'rgba(150,160,255,.05)'); g.addColorStop(1, 'rgba(150,160,255,0)'); c.fillStyle = g; for (let q = 1; q > .3; q -= .14) c.fill(poly([[x - w * q, 100], [x + w * q, 100], [x + w * q + (800 - x) * .16 + 60, 640], [x - w * q + (800 - x) * .16 - 60, 640]])); } });
        c.fillStyle = grad(c, 566, 640, 'rgba(12,11,30,.55)', 'rgba(12,11,30,.9)'); c.fillRect(0, 566, 1600, 80); fog(c, 604, 80, [150, 130, 220], .4, 17);
      },
      live(c, t, st) {
        const all = st.away(300, 3400); if (all > 0) glow(c, 800, 90, 640, [255, 220, 160], .55 * all, 340);
        for (let i = 0; i < n; i++) this.book(c, t, st, i);
        reflect(c, FLOOR, {t, a: .5, dark: [9, 7, 24], wob: st.reduced ? 0 : 3});
        const g = c.createLinearGradient(0, FLOOR, 0, 900); g.addColorStop(0, 'rgba(8,6,20,.1)'); g.addColorStop(.28, 'rgba(8,6,20,.5)'); g.addColorStop(1, 'rgba(5,4,14,.82)'); c.fillStyle = g; c.fillRect(0, FLOOR, 1600, 280);
        for (let i = 0; i < n; i++) glow(c, xs[i], FLOOR + 6, 130 * k, st.hue(i), (.2 + .4 * st.ready(i)) * st.lit(i), 17);
        motes(c, 34, 3, [255, 226, 170], .6, t, [80, 140, 1440, 470], 8);
      },
      cover(c, h, s, lit, i, t) {
        const thick = 5 + 20 * smooth((s - .8) / 1.3), fill = smooth((s + .35) / .9), frame = smooth((s - 1.9) / 1), mark = smooth((s - 2.9) / 1.1), corner = smooth((s - 4) / .8), clasp = smooth((s - 5) / .9), g = 'rgba(255,222,156,.95)';
        if (fill < 1) { c.setLineDash([4, 8]); c.lineDashOffset = -t * 8; c.strokeStyle = rgba(tint(h, .5), (1 - fill) * lit); c.lineWidth = 2; c.beginPath(); c.roundRect(-W2, -H2, W2 * 2, H2 * 2, 7); c.stroke(); c.setLineDash([]); }
        c.save(); c.globalAlpha *= mix(.34, 1, fill) * lit;
        // задняя крышка и обрез страниц
        c.fillStyle = rgba(tint(h, -.78)); c.beginPath(); c.roundRect(-W2 + 5, -H2 + 7, W2 * 2 + thick - 3, H2 * 2 - 3, 6); c.fill(); c.fillStyle = grad(c, -H2, H2, '#f6e6c0', '#c7a878'); c.beginPath(); c.roundRect(-W2 + 6, -H2 + 5, W2 * 2 + thick - 9, H2 * 2 - 8, 3); c.fill(); c.strokeStyle = 'rgba(120,84,56,.5)'; c.lineWidth = .9; c.beginPath(); for (let v = 3; v < thick - 3; v += 3) { c.moveTo(W2 + v, -H2 + 8); c.lineTo(W2 + v, H2 - 6); } c.stroke();
        const q = c.createLinearGradient(-W2, -H2, W2, H2); q.addColorStop(0, rgba(tint(h, .02))); q.addColorStop(.5, rgba(tint(h, -.42))); q.addColorStop(1, rgba(tint(h, -.68))); c.fillStyle = q; c.beginPath(); c.roundRect(-W2, -H2, W2 * 2, H2 * 2, 7); c.fill(); c.strokeStyle = rgba(tint(h, .5), .75); c.lineWidth = 1.6; c.stroke();
        c.fillStyle = 'rgba(4,2,16,.34)'; c.fillRect(-W2 + 1, -H2 + 2, 15, H2 * 2 - 4); c.fillStyle = 'rgba(255,255,255,.16)'; c.fillRect(-W2 + 16, -H2 + 2, 1.4, H2 * 2 - 4);
        c.lineCap = c.lineJoin = 'round'; c.strokeStyle = g;
        if (frame > 0) { c.setLineDash([560, 560]); c.lineDashOffset = 560 * (1 - frame); c.lineWidth = 1.9; c.beginPath(); c.roundRect(-W2 + 24, -H2 + 11, W2 * 2 - 35, H2 * 2 - 22, 5); c.stroke(); c.lineWidth = .9; c.beginPath(); c.roundRect(-W2 + 29, -H2 + 16, W2 * 2 - 45, H2 * 2 - 32, 3); c.stroke(); for (const y of [-H2 + 22, -H2 + 40, 0, H2 - 40, H2 - 22]) { c.beginPath(); c.moveTo(-W2 + 2, y); c.lineTo(-W2 + 14, y); c.stroke(); } c.setLineDash([]); }
        if (mark > 0) { c.save(); c.translate(6, 0); glow(c, 0, 0, 58, GOLD, .5 * mark); c.setLineDash([200, 200]); c.lineDashOffset = 200 * (1 - mark); c.strokeStyle = `rgba(255,214,130,${.3 * mark})`; c.lineWidth = 5; c.stroke(EMBLEMS[i % 8]); c.strokeStyle = g; c.lineWidth = 2; c.stroke(EMBLEMS[i % 8]); c.setLineDash([]); c.restore(); }
        if (corner > 0) { c.fillStyle = g; for (const [a, b] of [[-1, -1], [1, -1], [1, 1], [-1, 1]]) { c.save(); c.translate(a < 0 ? -W2 + 16 : W2, b * H2); c.scale(-a * corner, -b * corner); c.fill(curve([[-1, -1, 1], [30, -1, 1], [20, 9], [12, 12, 1], [9, 20], [-1, 30, 1]])); c.fillStyle = rgba(tint(h, -.5)); c.beginPath(); c.arc(7, 7, 2.6, 0, TAU); c.fill(); c.fillStyle = g; c.restore(); } }
        if (clasp > 0) { c.save(); c.translate(26 * (1 - clasp), 0); c.globalAlpha *= clasp; c.fillStyle = '#d9a95a'; c.beginPath(); c.roundRect(W2 - 24, -10, 30 + thick, 20, 5); c.fill(); c.strokeStyle = 'rgba(80,40,10,.6)'; c.lineWidth = 1; c.stroke(); glow(c, W2 - 14, 0, 34, h, .9); c.fillStyle = rgba(tint(h, .1)); c.beginPath(); c.arc(W2 - 14, 0, 8.5, 0, TAU); c.fill(); c.strokeStyle = '#fff0c8'; c.lineWidth = 1.5; c.stroke(); c.fillStyle = 'rgba(255,255,255,.85)'; c.beginPath(); c.arc(W2 - 17, -3, 2, 0, TAU); c.fill(); c.restore(); }
        c.restore();
      },
      // раскрытая книга: o — разворот 0…1
      spread(c, h, o) {
        const w = o; c.save(); c.scale(mix(.55, 1, w), 1); c.fillStyle = rgba(tint(h, -.42)); c.fill(curve([[-104, 18, 1], [-54, 13], [0, 34, 1], [54, 13], [104, 18, 1], [100, 58, 1], [52, 54], [0, 74, 1], [-52, 54], [-100, 58, 1]])); c.strokeStyle = 'rgba(255,218,150,.8)'; c.lineWidth = 1.6; c.stroke(curve([[-104, 18, 1], [-54, 13], [0, 34, 1], [54, 13], [104, 18, 1], [100, 58, 1], [52, 54], [0, 74, 1], [-52, 54], [-100, 58, 1]]));
        for (const d of [-1, 1]) { for (let j = 0; j < 5; j++) { c.fillStyle = ['#cdae7e', '#dcc296', '#ead6ae', '#f5e7c6', '#fff8e4'][j]; c.fill(curve([[0, 56 - j * 4, 1], [d * 44, 33 - j * 6], [d * 97, 43 - j * 6, 1], [d * (94 - j * 3), 13 - j * 7, 1], [d * 42, -2 - j * 6], [0, 16 - j * 4, 1]])); } const g = c.createLinearGradient(0, 0, d * 60, 0); g.addColorStop(0, 'rgba(120,70,40,.5)'); g.addColorStop(.4, 'rgba(120,70,40,0)'); c.fillStyle = g; c.fill(curve([[0, 40, 1], [d * 44, 9], [d * 97, 19, 1], [d * 82, -15, 1], [d * 42, -26], [0, 0, 1]])); c.strokeStyle = 'rgba(120,80,60,.45)'; c.lineWidth = 1.3; for (let j = 0; j < 4; j++) c.stroke(line([d * 15, 4 + j * 8], [d * 42, -15 + j * 8], [d * 78, -8 + j * 7])); }
        c.restore();
      },
      book(c, t, st, i) {
        const lit = st.lit(i); if (lit <= 0) return;
        const x = xs[i], h = st.hue(i), s = st.level(i) * 7, ready = st.ready(i), fight = st.mood(i, 'fight'), loot = st.mood(i, 'loot'), rest = st.mood(i, 'rest'), gain = st.gain(i), step = gain < 0 || gain > 1700 ? 0 : Math.sin(Math.PI * gain / 1700), since = st.since(i), flash = since < 0 || since > 1500 ? 0 : Math.pow(1 - since / 1500, 2), still = st.reduced ? 0 : 1, go = st.away(300, 2600);
        const turn = smooth(cl(ready / .45)), open = smooth(cl((ready - .4) / .6)), y = Y + still * (7 * Math.sin(t * .7 + i * 1.3) * (1 - .5 * rest) + fight * 2.4 * Math.sin(st.ms / 43 + i)), pale = tint(h, .5);
        glow(c, x, y, (150 + 80 * open) * k, open > .1 ? tint(h, .25) : h, (.16 + .035 * s + .24 * step + .2 * open + .14 * rest) * lit, (170 + 60 * open) * k);
        c.save(); c.translate(x, y); c.scale(k, k); if (flash > 0) { glow(c, 0, 0, 170, h, flash); glow(c, 0, 0, 46, [255, 246, 220], flash); }
        if (open <= 0) { c.save(); c.rotate(still * (.04 * Math.sin(t * .5 + i) + fight * .05 * Math.sin(st.ms / 57))); c.scale(mix(1, .5, turn), 1); this.cover(c, h, s, lit, i, st.reduced ? 0 : t); c.restore(); if (turn > 0) glow(c, 0, 0, 130, [255, 236, 190], turn); }
        else {
          c.save(); c.translate(0, 44); this.spread(c, h, open); c.restore();
          const a = open * (1 - .85 * go);
          add(c, () => { const g = c.createLinearGradient(0, 50, 0, -190); g.addColorStop(0, rgba([255, 216, 150], .13 * open)); g.addColorStop(.5, rgba(tint(h, .1), .07 * open)); g.addColorStop(1, rgba(h, 0)); c.fillStyle = g; for (let q = 1.06; q > .2; q -= .12) c.fill(poly([[-52 * q, 50], [52 * q, 50], [112 * q, -190], [-112 * q, -190]])); });
          glow(c, 0, 40, 92, [255, 226, 170], .6 * open * (1 - .3 * go), 26);
          // картинка из света
          c.save(); c.translate(0, 26 + 3 * still * Math.sin(t * .9 + i)); const z = mix(.5, 1.04, smooth(open)); c.scale(z, z); glow(c, 0, -50, 92, h, .45 * a); const g = c.createLinearGradient(0, -100, 0, 4); g.addColorStop(0, rgba(tint(h, .84), a)); g.addColorStop(.7, rgba(tint(h, .45), .92 * a)); g.addColorStop(1, rgba(tint(h, .2), .2 * a)); c.fillStyle = g; c.fill(VISIONS[i % 8]); c.restore();
          if (still && st.left < 0) for (const q of pages) { const e = (t * q.v + q.d) % 1, X = q.x * 34 + Math.sin(e * 5 + q.r) * 46, Q = 26 - e * 205, b = Math.sin(Math.PI * e) * open; c.save(); c.translate(X, Q); c.rotate(q.r + e * 3); c.scale(q.s * Math.cos(e * 7 + q.r), q.s); c.fillStyle = `rgba(255,244,216,${.85 * b})`; c.fill(SHEET); c.restore(); }
        }
        if (loot > 0) add(c, () => { for (const q of gold) { const a = q.a + t * q.v, z = .4 + .6 * Math.abs(Math.sin(t * 2.2 + q.a * 5)); c.fillStyle = `rgba(255,216,124,${loot * z})`; c.beginPath(); c.arc(Math.cos(a) * 92 * q.r, q.y * 84 + 12 * Math.sin(a), 1.4 + 1.3 * z, 0, TAU); c.fill(); } }); if (loot > 0) glow(c, 0, 0, 120, GOLD, .3 * loot);
        if (fight > 0 && still) for (const q of sparks) { const e = (t * q.v + q.d) % 1, d = 60 + 70 * e; glow(c, Math.cos(q.a) * d, Math.sin(q.a) * d * 1.15, 9 * (1 - e) + 2, [255, 150, 90], fight * (1 - e)); }
        c.restore();
        if (ready > 0) st.sign(c, x, y - 142 * k, 42 * Math.max(.85, Math.min(1, k)), ready * (1 - st.away(200, 1100)));
        // уход: страницы летят к общему знаку
        if (st.left >= 0 && still) for (const q of gone) { const e = cl((st.left - 350 - i * 100 - q.d * 1700) / 1800); if (e <= 0 || e >= 1) continue; const v = smooth(e), u = 1 - v, X = u * u * x + 2 * u * v * (mix(x, 800, .2) + q.b * 90) + v * v * 800, Q = u * u * (y + 30) + 2 * u * v * 170 + v * v * 78, z = q.s * mix(1, .4, v), b = cl(e * 8) * cl((1 - e) * 7); glow(c, X, Q, 24 * z, e > .6 ? GOLD : pale, .7 * b); c.save(); c.translate(X, Q); c.rotate(q.r + e * 5); c.scale(z * Math.cos(e * 9 + q.r), z); c.fillStyle = `rgba(255,246,222,${b})`; c.fill(SHEET); c.restore(); }
      }
    };
  }});
})();
