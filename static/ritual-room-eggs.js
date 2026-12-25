/* Комната «Драконьи яйца»: тёплая пещера, у каждого в гнезде лежит яйцо своей породы. Шаги: загорается узор на скорлупе —
   внутри разгорается свет и видно спящего дракончика — ползут трещины. Готов — скорлупа раскрылась, дракончик расправил
   крылья, над ним знак кампании. Бой — яйцо трясётся и сыплет искрами, добыча — в гнезде блестит золото, отдых — вокруг
   тихие светлячки. Готовы все — дракончики взлетают к общему знаку. */
(function () {
  'use strict';
  const P = window.RitualPaint, K = window.SceneKit;
  if (!P || !K) return;
  const {TAU, mix, cl, smooth, rng, rgba, tint, add, curve, poly, fog, sky, glow, nebula, ridge, grad, reflect, motes} = K;
  const GOLD = [255, 214, 140], BASE = 606, FLOOR = 632, R = 66, line = (...p) => curve(p, false);
  const EGG = curve([[0, -112], [R * .72, -62], [R, 18], [R * .74, 74], [0, 94], [-R * .74, 74], [-R, 18], [-R * .72, -62]]);
  const RIM = [-78, -54, -36, -14, 6, 26, 46, 62, 78].map((x, j) => [x, j % 2 ? 6 : -22]);                      // зубчатый край, по которому раскроется скорлупа
  const lower = (() => { const p = new Path2D(); p.moveTo(-90, 120); RIM.forEach(q => p.lineTo(...q)); p.lineTo(90, 120); p.closePath(); return p; })(), upper = (() => { const p = new Path2D(); p.moveTo(-90, -130); RIM.forEach(q => p.lineTo(...q)); p.lineTo(90, -130); p.closePath(); return p; })();

  /* Восемь узоров скорлупы: line — линии, dots — пятна [x, y, r]. */
  const PATTERNS = [
    r => { const p = new Path2D(); for (let y = -100, j = 0; y < 100; y += 19, j++) for (let x = -80 + (j % 2) * 13; x < 90; x += 26) { p.moveTo(x - 13, y); p.quadraticCurveTo(x - 12, y + 18, x, y + 21); p.quadraticCurveTo(x + 12, y + 18, x + 13, y); } return {line: p}; },
    r => { const p = new Path2D(); for (let j = 0; j < 7; j++) { const y = -84 + j * 27; p.moveTo(-80, y); for (let x = -80; x <= 80; x += 5) p.lineTo(x, y + 16 * Math.cos(x / 52) + 5 * Math.sin(x / 9)); } return {line: p}; },
    r => ({dots: Array.from({length: 30}, () => [(r() * 2 - 1) * 64, r() * 190 - 104, 3 + r() * 9])}),
    r => { const p = new Path2D(); for (const [X, Y, s] of [[-18, -22, 34], [30, 34, 24], [-30, 58, 18], [24, -62, 17]]) for (let a = 0; a < 15; a += .25) p[a ? 'lineTo' : 'moveTo'](X + Math.cos(a) * s * a / 15, Y + Math.sin(a) * s * a / 15); return {line: p}; },
    r => { const p = new Path2D(); for (let j = 0; j < 9; j++) { p.moveTo(0, -112); p.bezierCurveTo((j - 4) * 22, -70, (j - 4) * 27, 40, (j - 4) * 7, 96); } return {line: p, dots: Array.from({length: 7}, (_, j) => [(j - 3) * 19, 8 + 9 * Math.cos(j - 3), 4])}; },
    r => { const p = new Path2D(); for (let j = 0; j < 16; j++) { const x = (r() * 2 - 1) * 56, y = r() * 180 - 96, s = 7 + r() * 10; for (let q = 0; q < 3; q++) { const a = q / 3 * Math.PI; p.moveTo(x - Math.cos(a) * s, y - Math.sin(a) * s); p.lineTo(x + Math.cos(a) * s, y + Math.sin(a) * s); } } return {line: p}; },
    r => { const p = new Path2D(); for (let j = 0; j < 15; j++) { let x = (r() * 2 - 1) * 58, y = -100 + r() * 60, a = 1.2 + r() * .8; p.moveTo(x, y); for (let q = 0; q < 6; q++) { a += (r() - .5) * 1.3; x += Math.cos(a) * 15; y += Math.sin(a) * 18; p.lineTo(x, y); } } return {line: p}; },
    r => { const p = new Path2D(); for (let j = -7; j < 8; j++) { p.moveTo(-90, j * 24); p.lineTo(90, j * 24 + 70); p.moveTo(-90, j * 24 + 70); p.lineTo(90, j * 24); } return {line: p}; }
  ];
  /* Рожки: четыре породы. Рисуются для правой стороны, левая — зеркально. */
  const flip = pts => pts.map(([x, ...r]) => [-x, ...r]).reverse();      // зеркально, с тем же обходом: иначе перекрытия станут дырками
  const HORNS = [[curve, [[8, -40, 1], [20, -60], [36, -68, 1], [24, -34, 1]]], [poly, [[6, -42], [16, -78], [22, -36]]], [curve, [[10, -42, 1], [30, -58], [42, -40], [32, -26, 1], [32, -40], [22, -34, 1]]], [poly, [[14, -40], [30, -62], [28, -42], [46, -46], [32, -30], [44, -20], [24, -16]]]].map(([f, p]) => ({one: f(p), two: f(flip(p))}));
  const WRAP = [[14, -6, 1], [34, -30], [48, -34, 1], [54, 4], [42, 44], [24, 66, 1], [18, 30]], FOLDLINE = line([18, 2], [36, -22], [46, -26], [44, 10], [28, 50]);
  const BODY = curve([[-25, 60], [-19, 14], [-27, -14], [-19, -40], [0, -48], [19, -40], [27, -14], [19, 14], [25, 60]]), WING = curve([[12, 14, 1], [44, -36], [98, -64, 1], [88, -30, 1], [104, -8, 1], [74, 4, 1], [70, 28, 1], [44, 24, 1], [22, 38, 1]]), BONES = [line([14, 14], [46, -34], [96, -62]), line([46, -34], [102, -8]), line([44, -30], [69, 26])];
  // силуэт спящего: тело, рожки и сложенные крылья одним контуром
  const ASLEEP = HORNS.map(h => { const p = new Path2D(); [BODY, h.one, h.two, curve(WRAP), curve(flip(WRAP))].forEach(q => p.addPath(q)); return p; });

  P.room('eggs', {name: 'Драконьи яйца', art(n) {
    const pitch = Math.min(244, 1490 / n), k = Math.min(1.14, pitch / 206), rand = rng(9071), Y = BASE - 88 * k;
    const xs = Array.from({length: n}, (_, i) => 800 + (i - (n - 1) / 2) * pitch);
    const eggs = xs.map((_, i) => {
      const r = rng(i * 17 + 3), cracks = [];
      // главная трещина идёт из середины по будущему краю, от неё — ветки
      cracks.push({p: poly2(RIM.slice(4)), at: 0, l: 130}, {p: poly2(RIM.slice(0, 5).reverse()), at: .12, l: 130});
      for (let j = 0; j < 8; j++) { const q = RIM[1 + j % 7], up = j % 2 ? 1 : -1; let [x, y] = q, a = up * (Math.PI / 2) + (r() - .5); const p = [[x, y]]; for (let z = 0; z < 4; z++) { a += (r() - .5) * 1.5; x += Math.cos(a) * 14; y += Math.sin(a) * 16; p.push([x, y]); } cracks.push({p: poly2(p), at: .22 + j * .07, l: 92}); }
      const twigs = Array.from({length: 34}, () => { const x = (r() * 2 - 1) * 92, d = Math.abs(x) / 92; return {p: line([x - 30 - r() * 14, 84 - d * 16 - r() * 16], [x, 98 - d * 8 + r() * 6], [x + 30 + r() * 14, 82 - d * 16 - r() * 16]), w: 3 + r() * 3.6, back: r() < .35, v: r()}; });
      return {pattern: PATTERNS[i % 8](r), horn: HORNS[i % 4].one, breed: i % 4, cracks, twigs, gold: Array.from({length: 11}, () => [(r() * 2 - 1) * 78, 76 + r() * 14, r() * TAU]), chips: Array.from({length: 7}, (_, j) => ({x: -50 + j * 17, v: -.6 + j * .2 + (r() - .5) * .3, u: 1.5 + r() * .9, s: 9 + r() * 11, w: (r() - .5) * 9})), p: r() * TAU};
    });
    function poly2(p) { const o = new Path2D(); p.forEach((q, j) => o[j ? 'lineTo' : 'moveTo'](q[0], q[1])); return o; }
    const sparks = Array.from({length: 12}, () => ({a: -Math.PI * (.15 + rand() * .7), d: rand(), v: .9 + rand() * .8, r: 60 + rand() * 70})), flies = Array.from({length: 6}, () => ({a: rand() * TAU, h: rand(), v: .3 + rand() * .3}));

    return {
      vig: .46, iconSize: 34 * Math.max(.82, Math.min(1, pitch / 210)),
      seats: xs.map(x => ({x, y: 676, w: pitch - 22})),
      anchor: i => ({x: xs[i], y: Y - 20 * k}),
      icon: (i, st) => ({x: xs[i], y: Y - 176 * k + 3 * Math.sin(st.t * .7 + i)}),
      back(c) {
        sky(c, [[0, '#0a0509'], [.5, '#2c121f'], [1, '#8a3a36']], FLOOR); nebula(c, [220, 90, 70], .4, 6, 800, 380, 1700, 560, 0);
        // даль пещеры: провал со светом лавы, за ним своды
        glow(c, 800, 560, 760, [255, 130, 70], .55, 210); ridge(c, 560, 70, 7, '#4a1c26', {f: .006}); fog(c, 540, 130, [255, 130, 90], .4, 14); ridge(c, 590, 46, 23, '#2c1019', {f: .008}); fog(c, 588, 60, [255, 120, 80], .3, 4);
        const r = rng(9), spikes = (col, m, h0, h1, w0) => { c.fillStyle = col; for (let j = 0; j < m; j++) { const x = r() * 1640 - 20, h = h0 + r() * h1, w = w0 + r() * w0; c.fill(curve([[x - w, -10, 1], [x - w * .34, h * .45], [x, h, 1], [x + w * .34, h * .45], [x + w, -10, 1]])); } };
        spikes('#35151f', 20, 60, 190, 26); fog(c, 150, 190, [200, 80, 80], .22, 31); spikes('#190a11', 22, 30, 130, 26);
        for (const d of [0, 1]) { c.fillStyle = '#12070c'; c.fill(curve([[d ? 1610 : -10, -10, 1], [d ? 1470 : 130, -10, 1], [d ? 1536 : 64, 200], [d ? 1562 : 38, 420], [d ? 1500 : 100, 620, 1], [d ? 1610 : -10, 640, 1]])); }
        ridge(c, 0, 0, 1, '#170a10', {fn: x => 604 + 6 * Math.sin(x * .012)});
      },
      live(c, t, st) {
        const all = st.away(300, 3400); if (all > 0) glow(c, 800, 100, 640, [255, 190, 120], .6 * all, 340);
        glow(c, 800, 566, 520, [255, 140, 70], .12 + (st.reduced ? 0 : .05 * Math.sin(t * .8)), 120);
        for (let i = 0; i < n; i++) this.egg(c, t, st, i);
        reflect(c, FLOOR, {t, a: .44, dark: [18, 7, 11], wob: st.reduced ? 0 : 5});
        const g = c.createLinearGradient(0, FLOOR, 0, 900); g.addColorStop(0, 'rgba(14,5,9,.1)'); g.addColorStop(.28, 'rgba(14,5,9,.55)'); g.addColorStop(1, 'rgba(8,3,6,.84)'); c.fillStyle = g; c.fillRect(0, FLOOR, 1600, 270);
        motes(c, 40, 5, [255, 150, 80], .7, t, [60, 240, 1480, 400], 26);
        if (st.left >= 0 && !st.reduced) for (let i = 0; i < n; i++) this.flight(c, st, i);
      },
      // дракончик сидит: крылья wing 0…1, h — цвет
      dragon(c, h, horn, wing, blink, a) {
        c.save(); c.globalAlpha *= a;
        for (const d of [-1, 1]) { c.save(); c.scale(d * mix(.3, 1, wing), mix(.62, 1, wing)); c.rotate(.5 * (1 - wing)); const g = c.createLinearGradient(10, 10, 100, -50); g.addColorStop(0, rgba(tint(h, -.66))); g.addColorStop(1, rgba(tint(h, -.12))); c.fillStyle = g; c.fill(WING); c.strokeStyle = rgba(tint(h, .45), .85); c.lineWidth = 1.6; c.stroke(WING); c.strokeStyle = rgba(tint(h, -.7), .8); c.lineWidth = 2.4; BONES.forEach(b => c.stroke(b)); c.restore(); }
        for (const d of [-1, 1]) { c.save(); c.scale(d, 1); c.fillStyle = rgba(tint(h, .55)); c.fill(horn); c.restore(); }
        const g = c.createLinearGradient(-26, -48, 22, 50); g.addColorStop(0, rgba(tint(h, .12))); g.addColorStop(.5, rgba(tint(h, -.42))); g.addColorStop(1, rgba(tint(h, -.66))); c.fillStyle = g; c.fill(BODY); c.strokeStyle = rgba(tint(h, .55), .8); c.lineWidth = 1.4; c.stroke(BODY);
        c.fillStyle = rgba(tint(h, -.2)); c.beginPath(); c.ellipse(0, -9, 12.5, 8.6, 0, 0, TAU); c.fill(); c.fillStyle = rgba(tint(h, -.8)); for (const d of [-1, 1]) { c.beginPath(); c.ellipse(d * 4.4, -13, 1.7, .9, d * .5, 0, TAU); c.fill(); }
        c.strokeStyle = rgba(tint(h, -.8)); c.lineWidth = 1.5; c.lineCap = 'round'; c.stroke(line([-10, -8], [-5, -4], [0, -3], [5, -4], [10, -8]));
        for (const d of [-1, 1]) { glow(c, d * 12.5, -25, 17, [255, 224, 140], .85); c.save(); c.translate(d * 12.5, -25); c.scale(1, blink); c.fillStyle = '#fff2c0'; c.beginPath(); c.ellipse(0, 0, 6.6, 7.4, 0, 0, TAU); c.fill(); c.fillStyle = '#21080c'; c.beginPath(); c.ellipse(-d * .8, .6, 2.6, 5.4, 0, 0, TAU); c.fill(); c.fillStyle = '#fff'; c.beginPath(); c.arc(-1.6, -2.8, 1.5, 0, TAU); c.fill(); c.restore(); }
        c.restore();
      },
      // силуэт внутри скорлупы: крылья сложены, wake — насколько проснулся
      asleep(c, h, breed, see, wake, hot, z) {
        c.save(); c.translate(0, 14); c.scale(z, z); const g = c.createLinearGradient(0, -70, 0, 66); g.addColorStop(0, rgba(tint(h, -.84), see)); g.addColorStop(.7, rgba(tint(h, -.8), see)); g.addColorStop(1, rgba(tint(h, -.7), .3 * see)); c.fillStyle = g;
        c.fill(ASLEEP[breed]);
        c.strokeStyle = rgba(hot, .5 * see); c.lineWidth = 1.5; for (const d of [-1, 1]) { c.save(); c.scale(d, 1); c.stroke(FOLDLINE); c.restore(); }
        for (const d of [-1, 1]) { c.strokeStyle = rgba(hot, see * (1 - wake)); c.lineWidth = 2.4; c.stroke(line([d * 7, -23], [d * 12, -19.5], [d * 18, -23])); if (wake > 0) { glow(c, d * 12.5, -23, 20, [255, 224, 140], wake * see); c.fillStyle = `rgba(255,240,190,${wake * see})`; c.beginPath(); c.ellipse(d * 12.5, -23, 5.4, 6 * wake, 0, 0, TAU); c.fill(); } }
        c.restore();
      },
      egg(c, t, st, i) {
        const lit = st.lit(i), x = xs[i], e = eggs[i], h = st.hue(i), s = st.level(i) * 7, ready = st.ready(i), fight = st.mood(i, 'fight'), loot = st.mood(i, 'loot'), rest = st.mood(i, 'rest'), gain = st.gain(i), step = gain < 0 || gain > 1700 ? 0 : Math.sin(Math.PI * gain / 1700), since = st.since(i), flash = since < 0 || since > 1500 ? 0 : Math.pow(1 - since / 1500, 2);
        const inner = smooth((s - 1.5) / 3), crack = smooth((s - 3) / 3.7), open = smooth(cl(ready * 1.25 - .1)), gone = st.reduced ? 0 : cl((st.left - 500 - i * 110) / 260), beat = st.reduced ? .5 : Math.pow(.5 + .5 * Math.sin(t * mix(2.4, 1.4, rest) + e.p), 3), pale = tint(h, .5), hot = tint(h, .72);
        glow(c, x, Y, (130 + 60 * inner + 80 * open) * k, open > .1 ? tint(h, .2) : h, (.12 + .3 * inner * (.8 + .2 * beat) + .24 * step + .3 * open) * lit);
        c.save(); c.translate(x, Y); c.scale(k, k); c.lineCap = c.lineJoin = 'round';
        const nest = back => { for (const w of e.twigs) if (w.back === back) { c.strokeStyle = back ? '#1c0c11' : '#0e0609'; c.lineWidth = w.w; c.save(); if (back) c.translate(0, -13); c.stroke(w.p); if (!back && w.v > .4) { c.translate(0, -w.w * .4); c.strokeStyle = rgba(mix(0, 1, inner) > .3 ? tint(h, .1) : [255, 150, 110], (.2 + .3 * inner) * w.v); c.lineWidth = 1; c.stroke(w.p); } c.restore(); } };
        nest(true);
        if (flash > 0) { glow(c, 0, 0, 170, h, flash); glow(c, 0, 0, 46, [255, 246, 220], flash); }
        const rock = st.reduced ? 0 : (fight * .05 * Math.sin(st.ms / 47 + i) + .035 * step * Math.sin(st.ms / 60) + .012 * crack * Math.sin(t * 3 + e.p)) * (1 - open); c.translate(0, 92); c.rotate(rock); c.translate(0, -92);
        const shell = () => {
          const g = c.createRadialGradient(-24, -46, 6, 0, 0, 132); g.addColorStop(0, rgba(tint(h, .34 * lit))); g.addColorStop(.36, rgba(tint(h, -.42))); g.addColorStop(1, rgba(tint(h, -.86))); c.fillStyle = g; c.fill(EGG); c.save(); c.clip(EGG);
          const pat = lit * (.16 + .5 * smooth((s - .3) / 1.4)); c.strokeStyle = rgba(tint(h, .35), pat); c.fillStyle = rgba(tint(h, .35), pat * .8); c.lineWidth = 2; if (e.pattern.line) c.stroke(e.pattern.line); if (e.pattern.dots) for (const [X, Q, r] of e.pattern.dots) { c.beginPath(); c.ellipse(X, Q, r, r * 1.15, 0, 0, TAU); c.fill(); }
          if (inner > 0) {
            glow(c, 0, 10, 108, hot, inner * (.62 + .2 * beat) * (1 - .3 * open));
            // дракончик на просвет: сперва спит, перед вылуплением открывает глаза
            const see = inner * (1 - open) * .8; if (see > 0) this.asleep(c, h, e.breed, see, smooth((s - 5) / 1.4), hot, 1 + .02 * beat);
          }
          c.restore(); c.strokeStyle = rgba(tint(h, .6), .3 + .4 * lit); c.lineWidth = 1.6; c.stroke(EGG); c.strokeStyle = `rgba(255,255,255,${.24 + .2 * lit})`; c.lineWidth = 4; c.stroke(line([-44, -30], [-36, -62], [-18, -86]));
        };
        const lines = a => { if (crack <= 0 || a <= 0) return; c.save(); c.clip(EGG); for (const q of e.cracks) { const v = smooth((crack - q.at) / .34); if (v <= 0) continue; c.setLineDash([q.l, q.l]); c.lineDashOffset = q.l * (1 - v); c.strokeStyle = rgba(h, .45 * a); c.lineWidth = 8; c.stroke(q.p); c.strokeStyle = rgba(hot, a); c.lineWidth = 2.6; c.stroke(q.p); } c.restore(); };
        if (open <= 0) { shell(); lines(lit * (.8 + .2 * beat)); }
        else {
          // столб света, задний край скорлупы, дракончик, передний край
          add(c, () => { const a = open * .2 * (1 - .5 * st.away(400, 2400)), g = c.createLinearGradient(0, 0, 0, -330); g.addColorStop(0, rgba(tint(h, .5), a)); g.addColorStop(1, rgba(h, 0)); c.fillStyle = g; for (let q = 1.06; q > .2; q -= .14) c.fill(poly([[-44 * q, 0], [44 * q, 0], [104 * q, -330], [-104 * q, -330]])); });
          c.save(); c.clip(EGG); c.fillStyle = rgba(tint(h, -.8)); c.fillRect(-R, -22, R * 2, 40); glow(c, 0, 6, 74, hot, .9 * open); c.restore();
          if (gone < 1) { const up = smooth(cl(open * 1.4 - .4)), bob = st.reduced ? 0 : 3 * Math.sin(t * 1.5 + e.p); c.save(); c.translate(0, mix(26, -34, up) + bob - 30 * gone); const q = (t * .23 + i * .31) % 1; this.dragon(c, h, e.horn, up * (.93 + (st.reduced ? 0 : .07 * Math.sin(t * 2.1 + i))), !st.reduced && q > .97 ? .12 : 1, (1 - gone) * cl(open * 2)); c.restore(); }
          c.save(); c.clip(lower); shell(); lines(1); c.restore(); add(c, () => { c.save(); c.clip(EGG); c.strokeStyle = rgba(hot, .85 * open); c.lineWidth = 2.4; c.stroke(poly2(RIM)); c.restore(); });
          // верх скорлупы разлетается; без движения — просто исчезает
          if (open < 1) { c.save(); c.globalAlpha = 1 - open; if (!st.reduced) { c.translate(26 * open, -88 * open); c.rotate(.5 * open); } c.clip(upper); shell(); lines(1); c.restore(); }
          const fly = st.readyFor(i); if (!st.reduced && fly >= 0 && fly < 1700) for (const q of e.chips) { const u = fly / 1000, X = q.x + q.v * 130 * u, Z = -30 - q.u * 170 * u + 260 * u * u; if (Z > 96) continue; c.save(); c.translate(X, Z); c.rotate(q.w * u); c.fillStyle = rgba(tint(h, -.2), cl(1.7 - u)); c.fill(poly([[-q.s, -q.s * .5], [q.s * .5, -q.s * .7], [q.s, q.s * .4], [-q.s * .2, q.s * .8]])); c.strokeStyle = rgba(hot, cl(1.7 - u)); c.lineWidth = 1.4; c.stroke(); c.restore(); }
        }
        c.setTransform(c.getTransform()); nest(false);
        if (loot > 0) for (const [X, Q, a] of e.gold) { const z = .35 + .65 * Math.abs(Math.sin(t * 1.7 + a)); c.fillStyle = `rgba(255,212,116,${loot})`; c.beginPath(); c.ellipse(X, Q, 7, 3.4, Math.sin(a) * .5, 0, TAU); c.fill(); c.strokeStyle = `rgba(140,80,20,${.8 * loot})`; c.lineWidth = 1; c.stroke(); glow(c, X, Q - 2, 17 * z, GOLD, loot * z); }
        if (fight > 0 && !st.reduced) for (const q of sparks) { const u = (t * q.v + q.d) % 1, X = Math.cos(q.a) * q.r * (.5 + u), Z = Math.sin(q.a) * q.r * (.5 + u) + 60 * u * u; glow(c, X, Z, 8 * (1 - u) + 2, [255, 150, 80], fight); c.fillStyle = `rgba(255,236,190,${fight * (1 - u)})`; c.fillRect(X - 1.2, Z - 1.2, 2.4, 2.4); }
        if (rest > 0) for (const q of flies) { const a = q.a + t * q.v; glow(c, Math.cos(a) * 96, 60 - q.h * 160 + 8 * Math.sin(a * 2), 9, [255, 220, 150], rest * (.35 + .65 * Math.sin(t * 1.5 + q.a * 3) ** 2)); }
        c.restore();
        if (ready > 0) st.sign(c, x, Y - 176 * k, 42 * Math.max(.85, Math.min(1, k)), ready * (1 - st.away(200, 1100)));
      },
      // взлёт: дуга к общему знаку, взмахи крыльев
      flight(c, st, i) {
        const e = cl((st.left - 560 - i * 110) / 2500); if (e <= 0 || e >= 1) return;
        const h = st.hue(i), at = v => { const u = 1 - v, x = xs[i], side = x < 800 ? 1 : -1, X1 = x + side * 40, X2 = 800 + side * 330; return [u * u * u * x + 3 * u * u * v * X1 + 3 * u * v * v * X2 + v * v * v * 800, u * u * u * (Y - 40 * k) + 3 * u * u * v * 250 + 3 * u * v * v * 60 + v * v * v * 96]; };
        const v = smooth(e * .96 + .02), [x, y] = at(v), [x2, y2] = at(Math.min(1, v + .02)), turn = Math.atan2(y2 - y, x2 - x) + Math.PI / 2, a = cl(e * 7) * cl((1 - e) * 6), z = k * mix(.95, .42, v), flap = Math.sin(st.ms / 92 + i * 1.7);
        for (let j = 1; j < 9; j++) { const [X, Q] = at(Math.max(0, v - j * .014)); glow(c, X, Q, (20 - j * 1.6) * z + 3, h, .4 * a * (1 - j / 9)); }
        glow(c, x, y, 120 * z, tint(h, .3), .7 * a); c.save(); c.globalAlpha = a; c.translate(x, y); c.rotate(turn * .8); c.scale(z, z);
        for (const d of [-1, 1]) { c.save(); c.scale(d, 1); c.rotate(-.34 * flap); c.scale(.86 + .14 * Math.abs(flap), 1); const g = c.createLinearGradient(0, 0, 100, -30); g.addColorStop(0, rgba(tint(h, -.4))); g.addColorStop(1, rgba(tint(h, .25))); c.fillStyle = g; c.fill(WING); c.strokeStyle = rgba(tint(h, .7)); c.lineWidth = 2; c.stroke(WING); c.restore(); }
        c.fillStyle = rgba(tint(h, -.1)); c.fill(curve([[0, -58, 1], [12, -40], [10, -20], [17, 10], [7, 44], [3, 74], [-10, 104, 1], [-6, 72], [-9, 44], [-17, 10], [-10, -20], [-12, -40]])); c.strokeStyle = rgba(tint(h, .7), .8); c.lineWidth = 1.4; c.stroke(BODYLINE); c.restore();
      }
    };
  }});
  const BODYLINE = line([0, -40], [2, 0], [0, 44], [-6, 90]);
})();
