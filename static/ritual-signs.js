/* Signs of the gathering ritual: the library of campaign signs and the geometry that lets any of them
   be gathered from stars. Data and maths only, no DOM: the TV scene, the invitation scrolls and the
   Master's picker all read from here.

   A sign is a set of strokes (SVG paths: M, L, C, Q, Z, absolute). Strokes meet only at their ends:
   where lines join, split the stroke, or let the script cut them with `cut: true`. `stars` lists the
   favourite places of the stars as groups, the most important first; a group (a mirrored pair, say) is
   taken whole or not at all, and the stars that are left spread over the longest free stretches. `root`
   is where the golden line starts. */
(function () {
  'use strict';

  const TAU = Math.PI * 2;
  const BOX = {cx: 0, cy: -2, hw: 236, hh: 222};      // every sign is fitted into this box of the scene
  const RADIUS = 265;                                 // the gathering figure is as wide as in the scene
  const SNAP = 5;                                     // points closer than this are one vertex

  const clamp01 = n => Math.max(0, Math.min(1, n));
  const mix = (a, b, n) => a + (b - a) * n;
  const round = n => Math.round(n * 10) / 10;
  function rng(seed) {
    return function () {
      seed |= 0; seed = seed + 0x6D2B79F5 | 0;
      let t = Math.imul(seed ^ seed >>> 15, 1 | seed);
      t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t;
      return ((t ^ t >>> 14) >>> 0) / 4294967296;
    };
  }
  function hash(text) {
    let h = 2166136261;
    for (let i = 0; i < text.length; i++) { h ^= text.charCodeAt(i); h = Math.imul(h, 16777619); }
    return h >>> 0;
  }

  // ---- Drawing helpers for the library -----------------------------------------------------------
  // A full circle as four arcs; `from` is the angle of its first point (degrees, clockwise, 0 = right).
  function ring(cx, cy, r, from) {
    const k = .5522847 * r;
    let d = '';
    for (let i = 0; i <= 4; i++) {
      const a = (from + i * 90) * Math.PI / 180, cos = Math.cos(a), sin = Math.sin(a);
      const x = cx + r * cos, y = cy + r * sin;
      if (!i) { d = `M${round(x)} ${round(y)}`; continue; }
      const b = (from + (i - 1) * 90) * Math.PI / 180, px = cx + r * Math.cos(b), py = cy + r * Math.sin(b);
      d += ` C${round(px - k * Math.sin(b))} ${round(py + k * Math.cos(b))} ${round(x + k * sin)} ${round(y - k * cos)} ${round(x)} ${round(y)}`;
    }
    return d;
  }
  function ray(angle, r0, r1) {
    const a = angle * Math.PI / 180, cos = Math.cos(a), sin = Math.sin(a);
    return `M${round(r0 * cos)} ${round(r0 * sin)} L${round(r1 * cos)} ${round(r1 * sin)}`;
  }
  function spiral(turns, r0, r1) {
    const steps = Math.round(turns * 28);
    let d = '';
    for (let i = 0; i <= steps; i++) {
      const q = i / steps, a = q * turns * TAU - Math.PI / 2, r = mix(r0, r1, q);
      d += `${i ? ' L' : 'M'}${round(r * Math.cos(a))} ${round(r * Math.sin(a))}`;
    }
    return d;
  }
  const PENTA = [0, 1, 2, 3, 4].map(i => { const a = (i * 72 - 90) * Math.PI / 180; return [round(100 * Math.cos(a)), round(100 * Math.sin(a))]; });
  const line = (a, b) => `M${a[0]} ${a[1]} L${b[0]} ${b[1]}`;

  // ---- The library ---------------------------------------------------------------------------------
  // The first sign is drawn in scene units and keeps its five hand-made skies: node 0 is the fork,
  // `chains` are the stars of each stroke from the fork outwards, `extra` edges live only in the sky.
  const DEFS = [
    {id: 'fork', name: 'Овен', root: [0, -20],
      strokes: ['M0 -20 C-28 -115 -110 -220 -236 -224', 'M0 -20 C28 -115 110 -220 236 -224', 'M0 -20 L0 220'],
      skies: {
        4: {name: 'Комета',
          nodes: [[0, 20, 0, 1.25], [-125, -140, 45, 1], [135, -105, -50, .95], [-60, 300, 30, 1.1]],
          chains: [[1], [2], [3]], extra: [[1, 2]]},
        5: {name: 'Журавль',
          nodes: [[0, 0, 0, 1.2], [-280, -110, 60, 1.05], [150, -205, -40, .9], [45, 125, -20, .85], [165, 215, 30, 1.1]],
          chains: [[1], [2], [3, 4]], extra: []},
        6: {name: 'Ковш',
          nodes: [[0, 0, 0, 1], [-150, -85, 30, 1.1], [-295, -70, 60, 1.05], [160, -55, -30, 1.15], [200, 120, -50, 1], [15, 140, -10, .95]],
          chains: [[1, 2], [3, 4], [5]], extra: [[4, 5]]},
        7: {name: 'Лира',
          nodes: [[0, 0, 0, .95], [-110, -95, 40, .9], [-25, -240, 20, 1.45], [140, -30, -30, 1], [175, 160, -40, 1.05], [10, 175, 10, 1], [-110, 290, 40, .85]],
          chains: [[1, 2], [3, 4], [5, 6]], extra: [[0, 2], [4, 5]]},
        8: {name: 'Лебедь',
          nodes: [[0, 0, 0, 1.3], [-150, -35, 50, 1], [-290, 30, 80, .95], [145, -65, -40, 1.05], [280, -20, -70, .9], [25, 105, 10, .9], [55, 205, 20, .85], [100, 305, 30, 1.2]],
          chains: [[1, 2], [3, 4], [5, 6, 7]], extra: []}
      }},
    // The rest of the zodiac. Their lines touch and cross halfway, so the script cuts them (`cut`).
    {id: 'taurus', name: 'Телец', cut: true, root: [0, -22],
      strokes: [ring(0, 34, 56, -90), 'M0 -22 C-36 -24 -56 -52 -68 -94', 'M0 -22 C36 -24 56 -52 68 -94'],
      stars: [[[0, -22]], [[-68, -94], [68, -94]], [[0, 90]], [[-56, 34], [56, 34]]]},
    {id: 'gemini', name: 'Близнецы', cut: true, root: [-34, -84], focus: [0, 0],
      strokes: ['M-78 -100 C-40 -76 40 -76 78 -100', 'M-78 100 C-40 76 40 76 78 100', 'M-34 -84 L-34 84', 'M34 -84 L34 84'],
      stars: [[[-34, -84], [34, -84]], [[-34, 84], [34, 84]], [[-78, -100], [78, -100]], [[-78, 100], [78, 100]]]},
    {id: 'cancer', name: 'Рак', cut: true, root: [-88, -26], focus: [0, 0],
      strokes: [ring(-62, -26, 26, 180), 'M-88 -26 C-88 -84 24 -104 94 -52', ring(62, 26, 26, 0), 'M88 26 C88 84 -24 104 -94 52'],
      stars: [[[-88, -26], [88, 26]], [[94, -52], [-94, 52]], [[-36, -26], [36, 26]]]},
    {id: 'leo', name: 'Лев', cut: true, root: [-34, 30], focus: [0, 0],
      strokes: [ring(-58, 30, 24, 0), 'M-34 30 C-34 2 -62 -20 -62 -50 C-62 -82 -36 -100 -4 -100 C30 -100 54 -80 54 -48 C54 -8 16 30 16 66 C16 88 30 100 48 100 C64 100 76 92 80 76'],
      stars: [[[-34, 30]], [[80, 76]], [[-4, -100]], [[-82, 30]], [[54, -48]], [[16, 66]], [[-62, -50]]]},
    {id: 'virgo', name: 'Дева', cut: true, root: [20, -34], focus: [-4, 0],
      strokes: ['M-96 -88 C-82 -88 -74 -78 -74 -62 L-74 70', 'M-74 -54 C-74 -76 -62 -88 -50 -88 C-36 -88 -27 -78 -27 -62 L-27 70',
        'M-27 -54 C-27 -76 -15 -88 -3 -88 C11 -88 20 -78 20 -62 L20 50 C20 78 38 96 66 100', 'M20 -34 C34 -62 78 -62 78 -24 C78 20 36 62 -10 98'],
      stars: [[[20, -34]], [[-96, -88]], [[66, 100]], [[78, -24]], [[-27, -54]], [[-74, 70]], [[-27, 70]], [[-74, -54]]]},
    {id: 'libra', name: 'Весы', cut: true, root: [0, -72], focus: [0, 0],
      strokes: ['M-94 34 L-34 34 C-78 2 -62 -72 0 -72 C62 -72 78 2 34 34 L94 34', 'M-94 72 L94 72'],
      stars: [[[0, -72]], [[-94, 72], [94, 72]], [[-94, 34], [94, 34]], [[-34, 34], [34, 34]], [[0, 72]]]},
    {id: 'scorpio', name: 'Скорпион', cut: true, root: [20, -62], focus: [-4, 0],
      strokes: ['M-96 -88 C-82 -88 -74 -78 -74 -62 L-74 70', 'M-74 -54 C-74 -76 -62 -88 -50 -88 C-36 -88 -27 -78 -27 -62 L-27 70',
        'M-27 -54 C-27 -76 -15 -88 -3 -88 C11 -88 20 -78 20 -62 L20 54 C20 82 34 94 52 94 C72 94 84 80 84 50', 'M64 70 L84 48 L104 70'],
      stars: [[[20, -62]], [[84, 49]], [[-96, -88]], [[-74, 70]], [[-27, -54]], [[-27, 70]], [[20, 54]], [[-74, -54]]]},
    {id: 'sagittarius', name: 'Стрелец', cut: true, root: [88, -88], focus: [0, 0],
      strokes: ['M-88 88 L88 -88', 'M18 -88 L88 -88 L88 -18', 'M-66 -8 L8 66'],
      stars: [[[88, -88]], [[-88, 88]], [[18, -88], [88, -18]], [[-29, 29]], [[-66, -8], [8, 66]]]},
    {id: 'capricorn', name: 'Козерог', cut: true, root: [26, 40], focus: [0, 0],
      strokes: ['M-96 -88 C-76 -90 -66 -76 -62 -54 L-46 44', 'M-46 44 L-34 -40 C-29 -72 -16 -88 -2 -88 C18 -88 26 -72 26 -46 L26 48 C26 80 8 100 -24 100', ring(56, 40, 30, 180)],
      stars: [[[26, 40]], [[-96, -88]], [[-46, 44]], [[86, 40]], [[-24, 100]], [[-2, -88]], [[56, 70]]]},
    {id: 'aquarius', name: 'Водолей', cut: true, root: [-96, -16], focus: [0, 0],
      strokes: ['M-96 -16 L-58 -58 L-19 -16 L19 -58 L58 -16 L96 -58', 'M-96 58 L-58 16 L-19 58 L19 16 L58 58 L96 16'],
      stars: [[[-96, -16], [96, 16]], [[96, -58], [-96, 58]], [[-19, -16], [19, 16]], [[19, -58], [-19, 58]]]},
    {id: 'pisces', name: 'Рыбы', cut: true, root: [-30, 0], focus: [0, 0],
      strokes: ['M-72 -98 C-16 -54 -16 54 -72 98', 'M72 -98 C16 -54 16 54 72 98', 'M-92 0 L92 0'],
      stars: [[[-30, 0], [30, 0]], [[-72, -98], [72, -98]], [[-72, 98], [72, 98]], [[-92, 0], [92, 0]]]},
    {id: 'arrow', name: 'Стрела', root: [0, -100],
      strokes: ['M0 -100 L0 62', 'M0 -100 L-46 -44', 'M0 -100 L46 -44', 'M0 62 L-34 100', 'M0 62 L34 100'],
      stars: [[[0, -100]], [[0, 62]], [[-46, -44], [46, -44]], [[-34, 100], [34, 100]]]},
    {id: 'sword', name: 'Меч', root: [0, 40],
      strokes: ['M0 40 L0 -100', 'M0 40 C-16 40 -34 38 -46 26', 'M0 40 C16 40 34 38 46 26', 'M0 40 L0 100'],
      stars: [[[0, 40]], [[0, -100]], [[-46, 26], [46, 26]], [[0, 100]]]},
    {id: 'trident', name: 'Трезубец', root: [0, -6],
      strokes: ['M0 100 L0 -6', 'M0 -6 L0 -100', 'M0 -6 C-54 -6 -62 -40 -62 -92', 'M0 -6 C54 -6 62 -40 62 -92'],
      stars: [[[0, -6]], [[0, -100]], [[-62, -92], [62, -92]], [[0, 100]]]},
    {id: 'tree', name: 'Древо', root: [0, -8],
      strokes: ['M0 100 L0 42', 'M0 42 L0 -8', 'M0 -8 L0 -100', 'M0 -8 C-12 -46 -40 -76 -72 -86', 'M0 -8 C12 -46 40 -76 72 -86',
        'M0 42 C-26 34 -56 12 -82 -22', 'M0 42 C26 34 56 12 82 -22'],
      stars: [[[0, -8]], [[0, -100]], [[-72, -86], [72, -86]], [[0, 42]], [[-82, -22], [82, -22]], [[0, 100]]]},
    {id: 'anchor', name: 'Якорь', root: [0, 92],
      strokes: [ring(0, -84, 16, 90), 'M0 -68 L0 -40', 'M0 -40 L0 92', 'M0 -40 L-44 -40', 'M0 -40 L44 -40',
        'M0 92 C-40 92 -72 66 -74 26', 'M0 92 C40 92 72 66 74 26'],
      stars: [[[0, 92]], [[-74, 26], [74, 26]], [[0, -40]], [[-44, -40], [44, -40]], [[0, -68]]]},
    {id: 'key', name: 'Ключ', root: [0, -28],
      strokes: [ring(0, -62, 34, 90), 'M0 -28 L0 68', 'M0 68 L0 100', 'M0 68 L30 68', 'M0 100 L38 100'],
      stars: [[[0, -28]], [[0, -96]], [[0, 100]], [[38, 100]], [[30, 68]], [[0, 68]]]},
    {id: 'chalice', name: 'Чаша', root: [0, 5],
      strokes: ['M-62 -80 L62 -80', 'M-62 -80 C-62 -22 -32 5 0 5', 'M62 -80 C62 -22 32 5 0 5', 'M0 5 L0 80', 'M0 80 L-46 80', 'M0 80 L46 80'],
      stars: [[[0, 5]], [[-62, -80], [62, -80]], [[0, 80]], [[-46, 80], [46, 80]]]},
    {id: 'crown', name: 'Корона', root: [0, -72], focus: [0, 0],
      strokes: ['M-80 48 L-92 -45', 'M-92 -45 L-46 10', 'M-46 10 L0 -72', 'M0 -72 L46 10', 'M46 10 L92 -45', 'M92 -45 L80 48', 'M-80 48 L80 48'],
      stars: [[[0, -72]], [[-92, -45], [92, -45]], [[-80, 48], [80, 48]], [[-46, 10], [46, 10]], [[0, 48]]]},
    {id: 'shield', name: 'Щит', root: [0, 100], focus: [0, -10],
      strokes: ['M-72 -80 L0 -80', 'M0 -80 L72 -80', 'M-72 -80 C-72 10 -50 62 0 100', 'M72 -80 C72 10 50 62 0 100', 'M0 -80 L0 100'],
      stars: [[[0, 100]], [[-72, -80], [72, -80]], [[0, -80]]]},
    {id: 'gate', name: 'Врата', root: [0, -84], focus: [0, 20],
      strokes: ['M-60 100 L-60 -24', 'M60 100 L60 -24', 'M-60 -24 C-60 -104 60 -104 60 -24', 'M-60 100 L60 100'],
      stars: [[[0, -84]], [[-60, -24], [60, -24]], [[-60, 100], [60, 100]], [[0, 100]]]},
    {id: 'hourglass', name: 'Часы', root: [0, 0],
      strokes: ['M-60 -95 L60 -95', 'M-60 95 L60 95', 'M-60 -95 C-60 -50 -10 -28 0 0', 'M60 -95 C60 -50 10 -28 0 0',
        'M0 0 C-10 28 -60 50 -60 95', 'M0 0 C10 28 60 50 60 95'],
      stars: [[[0, 0]], [[-60, -95], [60, -95]], [[-60, 95], [60, 95]], [[0, 95]], [[0, -95]]]},
    {id: 'moon', name: 'Полумесяц', root: [30, -92], focus: [-40, 0],
      strokes: ['M30 -92 C-30 -100 -96 -60 -96 0 C-96 60 -30 100 30 92', 'M30 -92 C-8 -62 -30 -32 -30 0 C-30 32 -8 62 30 92'],
      stars: [[[30, -92], [30, 92]]]},
    {id: 'sun', name: 'Солнце', root: [0, -46], focus: [0, 0],
      strokes: [ring(0, 0, 46, -90)].concat([0, 1, 2, 3, 4, 5, 6, 7].map(i => ray(i * 45 - 90, 64, 100))),
      stars: [[[0, -46]]]},
    {id: 'star', name: 'Звезда', root: PENTA[0], focus: [0, 0],
      strokes: [line(PENTA[0], PENTA[2]), line(PENTA[2], PENTA[4]), line(PENTA[4], PENTA[1]), line(PENTA[1], PENTA[3]), line(PENTA[3], PENTA[0])],
      stars: [[PENTA[0]], [PENTA[2], PENTA[3]], [PENTA[1], PENTA[4]]]},
    {id: 'compass', name: 'Роза ветров', root: [0, 0],
      strokes: ['M0 0 L0 -100', 'M0 0 L100 0', 'M0 0 L0 100', 'M0 0 L-100 0'].concat([45, 135, 225, 315].map(a => ray(a, 26, 56))),
      stars: [[[0, 0]], [[0, -100]], [[-100, 0], [100, 0]], [[0, 100]]]},
    {id: 'eye', name: 'Око', root: [-100, 0], focus: [0, 0],
      strokes: ['M-100 0 C-50 -62 50 -62 100 0', 'M-100 0 C-50 62 50 62 100 0', ring(0, 0, 24, -90)],
      stars: [[[-100, 0], [100, 0]], [[0, -46.5], [0, 46.5]]]},
    {id: 'flame', name: 'Пламя', root: [0, 100], focus: [0, 20],
      strokes: ['M0 100 C-62 100 -84 40 -52 -14 C-34 -44 -6 -62 6 -100', 'M6 -100 C22 -56 78 -22 70 38 C64 78 38 100 0 100',
        'M0 100 C-30 96 -36 62 -6 30', 'M-6 30 C30 52 30 92 0 100'],
      stars: [[[0, 100]], [[6, -100]], [[-6, 30]]]},
    {id: 'lightning', name: 'Молния', root: [28, -100], focus: [-8, -4],
      strokes: ['M28 -100 L-38 -4', 'M-38 -4 L22 -4', 'M22 -4 L-30 100'],
      stars: [[[28, -100]], [[-38, -4]], [[22, -4]], [[-30, 100]]]},
    {id: 'serpent', name: 'Змей', root: [58, -84], focus: [0, 0],
      strokes: ['M58 -84 C10 -118 -70 -84 -52 -34 C-36 8 50 0 56 48 C60 86 0 110 -56 84'],
      stars: [[[58, -84]], [[-56, 84]]]},
    {id: 'spiral', name: 'Спираль', root: [0, -6], focus: [0, 0],
      strokes: [spiral(2.25, 6, 100)],
      stars: [[[0, -6]]]},
    {id: 'knot', name: 'Узел', root: [0, 0],
      strokes: ['M0 0 C-30 -52 -100 -52 -100 0', 'M-100 0 C-100 52 -30 52 0 0', 'M0 0 C30 -52 100 -52 100 0', 'M100 0 C100 52 30 52 0 0'],
      stars: [[[0, 0]], [[-100, 0], [100, 0]], [[-61.2, -39], [61.2, -39]], [[-61.2, 39], [61.2, 39]]]}
  ];

  // ---- Curves ---------------------------------------------------------------------------------------
  function parsePath(d) {
    const tokens = d.match(/[MLCQZ]|-?\d*\.?\d+(?:e-?\d+)?/gi) || [], segs = [];
    let i = 0, cmd = '', cur = null, start = null;
    const point = () => {
      if (i + 1 >= tokens.length) throw new Error('Неполный путь знака');
      return [Number(tokens[i++]), Number(tokens[i++])];
    };
    while (i < tokens.length) {
      if (/[MLCQZ]/i.test(tokens[i])) cmd = tokens[i++].toUpperCase();
      if (cmd === 'M') { cur = start = point(); cmd = 'L'; }
      else if (cmd === 'L') { const p = point(); segs.push({line: true, p: [cur, p]}); cur = p; }
      else if (cmd === 'C') { const c1 = point(), c2 = point(), p = point(); segs.push({p: [cur, c1, c2, p]}); cur = p; }
      else if (cmd === 'Q') {
        const c = point(), p = point();
        segs.push({p: [cur, [cur[0] + (c[0] - cur[0]) * 2 / 3, cur[1] + (c[1] - cur[1]) * 2 / 3], [p[0] + (c[0] - p[0]) * 2 / 3, p[1] + (c[1] - p[1]) * 2 / 3], p]});
        cur = p;
      } else if (cmd === 'Z') {
        if (cur[0] !== start[0] || cur[1] !== start[1]) segs.push({line: true, p: [cur, start]});
        cur = start; cmd = '';
      } else throw new Error('Непонятный путь знака');
    }
    return segs;
  }
  function segPoint(seg, t) {
    const p = seg.p;
    if (seg.line) return {x: mix(p[0][0], p[1][0], t), y: mix(p[0][1], p[1][1], t)};
    const u = 1 - t;
    return {
      x: u * u * u * p[0][0] + 3 * u * u * t * p[1][0] + 3 * u * t * t * p[2][0] + t * t * t * p[3][0],
      y: u * u * u * p[0][1] + 3 * u * u * t * p[1][1] + 3 * u * t * t * p[2][1] + t * t * t * p[3][1]
    };
  }
  // A stroke sampled by arc length, so stars and the tracing light move evenly along it. The outline of a picture may
  // hold hundreds of short curves: with `fine` off a curve gets as many samples as its length deserves.
  function sampleStroke(segs, fine = true) {
    const samples = [];
    let length = 0, prev = null;
    segs.forEach((seg, n) => {
      const reach = seg.line || fine ? 0 : seg.p.reduce((sum, p, i) => (i ? sum + Math.hypot(p[0] - seg.p[i - 1][0], p[1] - seg.p[i - 1][1]) : 0), 0);
      const steps = seg.line ? 1 : fine ? 96 : Math.max(4, Math.min(96, Math.ceil(reach / 3)));
      for (let i = n ? 1 : 0; i <= steps; i++) {
        const p = segPoint(seg, i / steps);
        if (prev) length += Math.hypot(p.x - prev.x, p.y - prev.y);
        samples.push({x: p.x, y: p.y, s: length});
        prev = p;
      }
    });
    const atS = target => {
      target = Math.max(0, Math.min(length, target));
      let lo = 0, hi = samples.length - 1;
      while (hi - lo > 1) { const mid = (lo + hi) >> 1; if (samples[mid].s < target) lo = mid; else hi = mid; }
      const a = samples[lo], b = samples[hi], k = b.s > a.s ? (target - a.s) / (b.s - a.s) : 0;
      return {x: mix(a.x, b.x, k), y: mix(a.y, b.y, k)};
    };
    return {
      samples, length, atS,
      at: fraction => atS(clamp01(fraction) * length),
      // Every point of the stroke between two arc positions, ends included.
      span(s0, s1) {
        const pts = [atS(s0)];
        for (const q of samples) if (q.s > s0 + 1e-6 && q.s < s1 - 1e-6) pts.push({x: q.x, y: q.y});
        pts.push(atS(s1));
        return pts;
      },
      // The nearest point of the stroke within [s0, s1]: its arc position and how far it is.
      nearest(x, y, s0, s1) {
        let best = {s: s0, d: Infinity};
        for (let i = 1; i < samples.length; i++) {
          const a = samples[i - 1], b = samples[i];
          if (b.s < s0 || a.s > s1 || b.s <= a.s) continue;
          const dx = b.x - a.x, dy = b.y - a.y;
          const t = clamp01(((x - a.x) * dx + (y - a.y) * dy) / (dx * dx + dy * dy));
          const s = Math.max(s0, Math.min(s1, mix(a.s, b.s, t))), p = atS(s), d = Math.hypot(p.x - x, p.y - y);
          if (d < best.d) best = {s, d};
        }
        return best;
      }
    };
  }
  // Arc positions of the corners of a stroke: where its direction breaks between two segments.
  function corners(segs) {
    const out = [], way = (a, b) => [b[0] - a[0], b[1] - a[1]], far = v => Math.hypot(v[0], v[1]);
    let length = 0;
    segs.forEach((seg, i) => {
      length += sampleStroke([seg]).length;
      if (i + 1 === segs.length) return;
      const p = seg.p, q = segs[i + 1].p, end = p[p.length - 1];
      const from = way(p.slice(0, -1).reverse().find(a => far(way(a, end)) > .01) || p[0], end);
      const to = way(q[0], q.slice(1).find(b => far(way(q[0], b)) > .01) || q[q.length - 1]);
      if ((from[0] * to[0] + from[1] * to[1]) / (far(from) * far(to) || 1) < .87) out.push(length);
    });
    return out;
  }
  // A polyline cut into `count` equal steps of its own length.
  function resample(points, count) {
    const marks = [0];
    for (let i = 1; i < points.length; i++) marks.push(marks[i - 1] + Math.hypot(points[i].x - points[i - 1].x, points[i].y - points[i - 1].y));
    const total = marks[marks.length - 1], out = [];
    let j = 1;
    for (let k = 0; k <= count; k++) {
      const target = total * k / count;
      while (j < points.length - 1 && marks[j] < target) j++;
      const a = points[j - 1], b = points[j], span = marks[j] - marks[j - 1], q = span > 0 ? (target - marks[j - 1]) / span : 0;
      out.push({x: mix(a.x, b.x, q), y: mix(a.y, b.y, q)});
    }
    return out;
  }
  const pathSteps = length => Math.max(10, Math.min(32, Math.ceil(length / 16)));

  // ---- A sign made ready: fitted into the box, sampled, with its strokes joined at vertices ---------
  function compile(def) {
    const raw = def.strokes.map(parsePath);
    let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
    for (const segs of raw) for (const q of sampleStroke(segs, !def.drawn).samples) {
      x0 = Math.min(x0, q.x); x1 = Math.max(x1, q.x); y0 = Math.min(y0, q.y); y1 = Math.max(y1, q.y);
    }
    const k = Math.min(BOX.hw / Math.max((x1 - x0) / 2, 1), BOX.hh / Math.max((y1 - y0) / 2, 1));
    const mx = (x0 + x1) / 2, my = (y0 + y1) / 2;
    const fit = ([x, y]) => [(x - mx) * k + BOX.cx, (y - my) * k + BOX.cy];
    const vertices = [], cut = def.drawn || def.cut, snap = cut ? SNAP * 2 : SNAP;
    const vertex = (x, y) => {
      let i = vertices.findIndex(v => Math.hypot(v.x - x, v.y - y) < snap);
      if (i < 0) { vertices.push({x, y, degree: 0}); i = vertices.length - 1; }
      vertices[i].degree++;
      return i;
    };
    const strokes = raw.map(segs => {
      const fitted = segs.map(seg => ({line: seg.line, p: seg.p.map(fit)}));
      const curve = sampleStroke(fitted, !def.drawn), first = curve.samples[0], last = curve.samples[curve.samples.length - 1];
      let d = `M${round(fitted[0].p[0][0])} ${round(fitted[0].p[0][1])}`;
      for (const seg of fitted) d += (seg.line ? 'L' : 'C') + seg.p.slice(1).map(p => `${round(p[0])} ${round(p[1])}`).join(' ');
      return {curve, d, corners: cut ? corners(fitted) : []};
    });
    // A sign of the library is mostly split by hand; a drawn one is cut at its corners and wherever its lines touch or cross.
    const cuts = cut ? findCuts(strokes) : strokes.map(() => []);
    const pieces = [];
    strokes.forEach((s, i) => {
      const marks = [0].concat(cuts[i].sort((a, b) => a - b), s.curve.length);
      for (let j = 1; j < marks.length; j++) {
        const from = s.curve.atS(marks[j - 1]), to = s.curve.atS(marks[j]);
        pieces.push({stroke: i, s0: marks[j - 1], s1: marks[j], a: vertex(from.x, from.y), b: vertex(to.x, to.y)});
      }
    });
    const point = p => { const [x, y] = fit(p); return {x, y}; };
    let root = def.root && point(def.root);
    if (!root) {      // no root given: the busiest junction, or else where the first stroke begins
      const busiest = vertices.reduce((best, v) => v.degree > best.degree ? v : best, vertices[0]);
      root = {x: busiest.x, y: busiest.y};
    }
    const junction = vertices.find(v => Math.hypot(v.x - root.x, v.y - root.y) < SNAP);
    const focus = def.focus ? point(def.focus) : junction && junction.degree >= 3 ? {x: root.x, y: root.y} : {x: BOX.cx, y: BOX.cy};
    return {
      id: def.id, name: def.name, strokes, pieces, vertices, root, focus, skies: def.skies || null,
      stars: def.stars ? def.stars.map(group => group.map(point)) : null
    };
  }

  // Where a drawn sign is cut: its corners, the ends and corners that rest on another line, the crossings.
  function findCuts(strokes) {
    const NEAR = 9, cuts = strokes.map(() => []);
    const cut = (i, s) => {
      if (s < NEAR || s > strokes[i].curve.length - NEAR || cuts[i].some(c => Math.abs(c - s) < NEAR)) return;
      cuts[i].push(s);
    };
    const coarse = strokes.map(({curve}) => {
      const n = Math.max(1, Math.min(160, Math.ceil(curve.length / 8)));
      return Array.from({length: n + 1}, (_, k) => ({...curve.atS(curve.length * k / n), s: curve.length * k / n}));
    });
    const boxes = strokes.map(({curve}) => curve.samples.reduce((b, q) => [Math.min(b[0], q.x), Math.min(b[1], q.y), Math.max(b[2], q.x), Math.max(b[3], q.y)],
      [Infinity, Infinity, -Infinity, -Infinity]));
    strokes.forEach(({corners}, i) => corners.forEach(s => cut(i, s)));
    strokes.forEach(({curve, corners}, i) => {
      for (const joint of [0, ...corners, curve.length].map(curve.atS)) strokes.forEach((other, j) => {
        const b = boxes[j];
        if (j === i || joint.x < b[0] - NEAR || joint.x > b[2] + NEAR || joint.y < b[1] - NEAR || joint.y > b[3] + NEAR) return;
        const q = other.curve.nearest(joint.x, joint.y, 0, other.curve.length);
        if (q.d < NEAR) cut(j, q.s);
      });
    });
    for (let i = 0; i < strokes.length; i++) for (let j = i + 1; j < strokes.length; j++) {
      const p = boxes[i], q = boxes[j];
      if (p[0] > q[2] || q[0] > p[2] || p[1] > q[3] || q[1] > p[3]) continue;
      for (let a = 1; a < coarse[i].length; a++) for (let b = 1; b < coarse[j].length; b++) {
        const A = coarse[i][a - 1], B = coarse[i][a], C = coarse[j][b - 1], D = coarse[j][b];
        const rx = B.x - A.x, ry = B.y - A.y, qx = D.x - C.x, qy = D.y - C.y, den = rx * qy - ry * qx;
        if (Math.abs(den) < 1e-9) continue;
        const t = ((C.x - A.x) * qy - (C.y - A.y) * qx) / den, u = ((C.x - A.x) * ry - (C.y - A.y) * rx) / den;
        if (t < 0 || t > 1 || u < 0 || u > 1) continue;
        cut(i, mix(A.s, B.s, t)); cut(j, mix(C.s, D.s, u));
      }
    }
    return cuts;
  }

  // How a sky lies against its sign: `turn` (degrees) brings the stars as close as can be to their places in the
  // sign, `off` is what is left then, 0 — the very sign, 1 — nothing in common. The sky always stands the way the
  // sign does; only its shape is loose, so the figure is guessed at but never lies on its side.
  function likeness(pts, sky = pts) {
    const n = pts.length, mean = (list, key) => list.reduce((s, p) => s + p[key], 0) / n;
    const cx = mean(sky, 'x'), cy = mean(sky, 'y'), sx = mean(pts, 'sx'), sy = mean(pts, 'sy');
    let dot = 0, cross = 0, own = 0, its = 0;
    pts.forEach((p, i) => {
      const x = sky[i].x - cx, y = sky[i].y - cy, u = p.sx - sx, v = p.sy - sy;
      dot += x * u + y * v; cross += x * v - y * u; own += x * x + y * y; its += u * u + v * v;
    });
    return {turn: Math.round(Math.atan2(cross, dot) * 180 / Math.PI), off: Math.sqrt(Math.max(0, 1 - (dot * dot + cross * cross) / (own * its || 1)))};
  }

  // ---- The hand-made skies of the first sign -------------------------------------------------------
  function explicit(sign, sky) {
    const pts = sky.nodes.map(([x, y, z, mag]) => ({x, y, z, mag}));
    const fork = sign.strokes[0].curve.at(0);
    Object.assign(pts[0], {sx: fork.x, sy: fork.y, depth: 0, frac: 0});
    const edges = [];
    sky.chains.forEach((chain, n) => {
      const curve = sign.strokes[n].curve;
      let prev = 0, from = 0;
      chain.forEach((id, j) => {
        const frac = (j + 1) / chain.length, at = curve.at(frac), length = (frac - from) * curve.length;
        Object.assign(pts[id], {sx: at.x, sy: at.y, depth: j + 1, frac});
        edges.push({a: prev, b: id, extra: false, path: resample(curve.span(from * curve.length, frac * curve.length), pathSteps(length))});
        prev = id; from = frac;
      });
    });
    sky.extra.forEach(([a, b]) => edges.push({a, b, extra: true}));
    const trace = sign.strokes.map(s => ({curve: s.curve, s0: 0, s1: s.curve.length, ta: 0, tb: 1, tau: 1}));
    return {name: sky.name, roll: likeness(pts).turn, pts, edges, trace, focus: sign.focus};
  }

  // ---- Any other sign: where the stars stand, how they are joined, when the gold reaches them ------
  function arrange(sign, n) {
    const V = sign.vertices.map(v => ({x: v.x, y: v.y, star: false}));
    const pieces = sign.pieces.map(p => ({...p}));
    const curveOf = p => sign.strokes[p.stroke].curve;
    const split = (index, s) => {
      const p = pieces[index], at = curveOf(p).atS(s);
      V.push({x: at.x, y: at.y, star: false});
      const v = V.length - 1;
      pieces.splice(index, 1, {stroke: p.stroke, s0: p.s0, s1: s, a: p.a, b: v}, {stroke: p.stroke, s0: s, s1: p.s1, a: v, b: p.b});
      return v;
    };
    // A point of the sign as a vertex: one that is already there, or a new one that splits its stroke.
    const vertexAt = (x, y) => {
      const near = V.findIndex(v => Math.hypot(v.x - x, v.y - y) < SNAP);
      if (near >= 0) return near;
      let hit = null;
      pieces.forEach((p, index) => {
        const q = curveOf(p).nearest(x, y, p.s0, p.s1);
        if (!hit || q.d < hit.d) hit = {index, s: q.s, d: q.d};
      });
      return split(hit.index, hit.s);
    };
    const root = vertexAt(sign.root.x, sign.root.y);
    let left = n;
    const take = group => {
      if (group.length > left) return;
      for (const v of group) if (!V[v].star) { V[v].star = true; left--; }
    };
    if (sign.stars) {
      for (const group of sign.stars) if (group.length <= left) take(group.map(p => vertexAt(p.x, p.y)));
    } else {
      // No favourite places (a sign drawn by hand): the root, then each time the vertex farthest from the stars
      // already placed, junctions and loose ends before plain corners. So the stars mark the outline of the sign
      // and never crowd in one place.
      const degree = V.map(() => 0);
      pieces.forEach(p => { degree[p.a]++; degree[p.b]++; });
      const weight = V.map((_, v) => degree[v] >= 3 ? 1.25 : degree[v] === 1 ? 1.1 : 1);
      const chosen = [root];
      take([root]);
      while (left > 0) {
        let pick = -1, far = 0;
        V.forEach((p, v) => {
          const gap = Math.min(...chosen.map(c => Math.hypot(V[c].x - p.x, V[c].y - p.y)));
          if (gap > 40 && gap * weight[v] > far * 1.001) { far = gap * weight[v]; pick = v; }
        });
        if (pick < 0) break;
        chosen.push(pick);
        take([pick]);
      }
    }
    // The stars that are left go to the longest free stretches; of two equal ones, to the one nearer the axis.
    const more = pieces.map(() => 0);
    for (; left > 0; left--) {
      let pick = 0, gap = -1, off = Infinity;
      pieces.forEach((p, i) => {
        const g = (p.s1 - p.s0) / (more[i] + 1), o = Math.abs(curveOf(p).atS((p.s0 + p.s1) / 2).x - BOX.cx);
        if (g > gap * 1.01 || (g > gap * .99 && o < off - .5)) { pick = i; gap = g; off = o; }
      });
      more[pick]++;
    }
    for (let i = pieces.length - 1; i >= 0; i--) {
      const p = pieces[i], step = (p.s1 - p.s0) / (more[i] + 1);
      for (let j = more[i]; j >= 1; j--) V[split(i, p.s0 + step * j)].star = true;
    }

    // When the gold reaches every vertex: it spreads from the root along the sign at an even pace.
    const links = V.map(() => []);
    pieces.forEach((p, i) => {
      links[p.a].push({piece: i, to: p.b, forward: true});
      links[p.b].push({piece: i, to: p.a, forward: false});
    });
    const length = p => p.s1 - p.s0;
    const spread = from => {
      const dist = new Map([[from, 0]]), open = [from];
      while (open.length) {
        open.sort((a, b) => dist.get(a) - dist.get(b));
        const v = open.shift();
        for (const link of links[v]) {
          const d = dist.get(v) + length(pieces[link.piece]);
          if (!dist.has(link.to) || d < dist.get(link.to) - 1e-9) { dist.set(link.to, d); if (!open.includes(link.to)) open.push(link.to); }
        }
      }
      return dist;
    };
    const reach = dist => Math.max(...pieces.filter(p => dist.has(p.a)).map(p => (dist.get(p.a) + dist.get(p.b) + length(p)) / 2));
    const time = V.map(() => -1), pace = pieces.map(() => 1);
    const main = spread(root), total = reach(main);
    main.forEach((d, v) => { time[v] = d; });
    // Parts that do not touch the main figure are drawn a little later and end with it.
    for (;;) {
      const rest = V.map((_, v) => v).filter(v => time[v] < 0);
      if (!rest.length) break;
      const from = rest.reduce((best, v) => Math.hypot(V[v].x - V[root].x, V[v].y - V[root].y) < Math.hypot(V[best].x - V[root].x, V[best].y - V[root].y) ? v : best);
      const dist = spread(from), own = reach(dist), start = total * .3, k = start + own > total ? (total - start) / own : 1;
      dist.forEach((d, v) => { time[v] = start + d * k; });
      pieces.forEach((p, i) => { if (dist.has(p.a)) pace[i] = k; });
    }
    const trace = pieces.map((p, i) => ({
      curve: curveOf(p), s0: p.s0, s1: p.s1, ta: time[p.a] / total, tb: time[p.b] / total, tau: Math.max(length(p) * pace[i] / total, 1e-6)
    }));

    // Stars in the order the gold reaches them; two stars are joined when the sign leads from one
    // to the other without meeting a third.
    const order = V.map((_, v) => v).filter(v => V[v].star).sort((a, b) => time[a] - time[b] || a - b);
    const seat = new Map(order.map((v, i) => [v, i]));
    const pts = order.map(v => ({sx: V[v].x, sy: V[v].y, frac: time[v] / total, depth: 3 * time[v] / total}));
    const found = new Map();
    for (const v of order) {
      // The shortest way along the sign from this star to every next one; the way ends at the first star it meets.
      const ways = new Map([[v, {chain: [], length: 0}]]), open = [v];
      while (open.length) {
        open.sort((a, b) => ways.get(a).length - ways.get(b).length);
        const at = open.shift(), way = ways.get(at);
        if (at !== v && V[at].star) {
          const a = seat.get(v), b = seat.get(at), key = Math.min(a, b) + ':' + Math.max(a, b);
          if (!found.has(key) || found.get(key).length > way.length + 1e-6) found.set(key, {from: a, to: b, ...way});
          continue;
        }
        for (const link of links[at]) {
          const far = way.length + length(pieces[link.piece]);
          if (ways.has(link.to) && ways.get(link.to).length <= far + 1e-6) continue;
          ways.set(link.to, {chain: way.chain.concat(link), length: far});
          if (!open.includes(link.to)) open.push(link.to);
        }
      }
    }
    // Where many lines cross every star would reach every other; a long way is left out while two shorter ones replace it.
    for (const [key, e] of [...found].sort((p, q) => q[1].length - p[1].length)) {
      if (found.size <= pts.length + 1) break;
      const near = (a, b) => { const way = found.get(Math.min(a, b) + ':' + Math.max(a, b)); return way && way !== e && way.length <= e.length + 1e-6; };
      if (pts.some((_, c) => c !== e.from && c !== e.to && near(e.from, c) && near(c, e.to))) found.delete(key);
    }
    const edges = [...found.values()].map(e => {
      let line = [];
      for (const link of e.chain) {
        const p = pieces[link.piece], part = curveOf(p).span(p.s0, p.s1);
        if (!link.forward) part.reverse();
        line = line.concat(line.length ? part.slice(1) : part);
      }
      let path = resample(line, pathSteps(e.length)), a = e.from, b = e.to;
      if (a > b) { [a, b] = [b, a]; path.reverse(); }
      // Lines that meet almost in one point share a vertex a hair away from their own ends: the edge still ends on its stars.
      path[0] = {x: pts[a].sx, y: pts[a].sy};
      path[path.length - 1] = {x: pts[b].sx, y: pts[b].sy};
      return {a, b, extra: false, path};
    }).sort((p, q) => p.a - q.a || p.b - q.b);
    return {pts, edges, trace};
  }

  // The gathering figure: the stars of the sign carried a little away by a slow wave, so the sky only hints at
  // the sign. The same sign and party size always give the same sky.
  function scatter(sign, n, pts, edges) {
    const side = (p, q, r) => Math.sign((q.x - p.x) * (r.y - p.y) - (q.y - p.y) * (r.x - p.x));
    const cross = (A, B, C, D) => side(A, B, C) !== side(A, B, D) && side(C, D, A) !== side(C, D, B);
    // One throw of the stars; a throw is judged by crossed lines, flatness, stars lying on a line and by how far
    // the sky has strayed from the sign.
    const cast = rand => {
      const sx = .9 + rand() * .35, sy = .9 + rand() * .35, shear = (rand() - .5) * .4;
      const waves = [0, 1, 2].map(() => {
        const a = rand() * TAU, len = 420 + rand() * 480;
        return {kx: Math.cos(a) * TAU / len, ky: Math.sin(a) * TAU / len, phase: rand() * TAU, ax: (rand() - .5) * 170, ay: (rand() - .5) * 170};
      });
      const sky = pts.map(p => {
        let x = (p.sx - BOX.cx) * sx + (p.sy - BOX.cy) * shear, y = (p.sy - BOX.cy) * sy;
        for (const w of waves) { const v = Math.sin(p.sx * w.kx + p.sy * w.ky + w.phase); x += v * w.ax; y += v * w.ay; }
        return {x: x + (rand() - .5) * 50, y: y + (rand() - .5) * 50};
      });
      const normalize = () => {
        const cx = sky.reduce((s, p) => s + p.x, 0) / n, cy = sky.reduce((s, p) => s + p.y, 0) / n;
        const k = RADIUS / Math.max(1, ...sky.map(p => Math.hypot(p.x - cx, p.y - cy)));
        for (const p of sky) { p.x = (p.x - cx) * k; p.y = (p.y - cy) * k; }
      };
      normalize();
      // Stars never sit on top of each other.
      for (let it = 0; it < 80; it++) {
        let moved = false;
        for (let i = 0; i < n; i++) for (let j = i + 1; j < n; j++) {
          let dx = sky[j].x - sky[i].x, dy = sky[j].y - sky[i].y, d = Math.hypot(dx, dy);
          if (d >= 112) continue;
          if (d < 1e-3) { const a = rand() * TAU; dx = Math.cos(a); dy = Math.sin(a); d = 1; }
          const push = (114 - d) / 2;
          sky[i].x -= dx / d * push; sky[i].y -= dy / d * push; sky[j].x += dx / d * push; sky[j].y += dy / d * push;
          moved = true;
        }
        if (!moved) break;
        normalize();
      }
      let score = 0;
      edges.forEach((e, i) => {
        for (let j = i + 1; j < edges.length; j++) {
          const f = edges[j];
          if (e.a !== f.a && e.a !== f.b && e.b !== f.a && e.b !== f.b && cross(sky[e.a], sky[e.b], sky[f.a], sky[f.b])) score += 10;
        }
        sky.forEach((p, k) => {
          if (k === e.a || k === e.b) return;
          const A = sky[e.a], dx = sky[e.b].x - A.x, dy = sky[e.b].y - A.y;
          const t = clamp01(((p.x - A.x) * dx + (p.y - A.y) * dy) / (dx * dx + dy * dy || 1));
          if (Math.hypot(p.x - A.x - dx * t, p.y - A.y - dy * t) < 48) score += 3;
        });
      });
      const xx = sky.reduce((s, p) => s + p.x * p.x, 0), yy = sky.reduce((s, p) => s + p.y * p.y, 0), xy = sky.reduce((s, p) => s + p.x * p.y, 0);
      const spread = Math.sqrt(Math.max(0, (xx - yy) * (xx - yy) / 4 + xy * xy)), wide = (xx + yy) / 2 + spread, thin = (xx + yy) / 2 - spread;
      score += Math.max(0, .55 - Math.sqrt(Math.max(0, thin) / Math.max(1, wide))) * 40;
      score += Math.max(0, likeness(pts, sky).off - .3) * 40;
      return {sky, score};
    };
    const seed = hash(sign.id) + n * 7919;
    let best = null;
    for (let attempt = 0; attempt < 24 && !(best && best.score < .5); attempt++) {
      const made = cast(rng(seed + attempt * 104729));
      if (!best || made.score < best.score) best = made;
    }
    const rand = rng(seed ^ 0x5bd1e995);
    pts.forEach((p, i) => {
      p.x = round(best.sky[i].x); p.y = round(best.sky[i].y);
      p.z = round((rand() - .5) * 140); p.mag = round(.85 + rand() * .3);
    });
    pts[0].mag = round(1.2 + rand() * .1);

    // Stars of separate parts are tied by threads that exist only in the sky.
    const group = pts.map((_, i) => i), top = i => { while (group[i] !== i) i = group[i]; return i; };
    const joined = (a, b) => edges.some(e => (e.a === a && e.b === b) || (e.a === b && e.b === a));
    const gapOf = (a, b) => Math.hypot(pts[a].x - pts[b].x, pts[a].y - pts[b].y);
    edges.forEach(e => { group[top(e.a)] = top(e.b); });
    for (;;) {
      let best = null;
      for (let i = 0; i < n; i++) for (let j = i + 1; j < n; j++) {
        if (top(i) !== top(j) && (!best || gapOf(i, j) < best.d)) best = {a: i, b: j, d: gapOf(i, j)};
      }
      if (!best) break;
      edges.push({a: best.a, b: best.b, extra: true});
      group[top(best.a)] = top(best.b);
    }
    // Sometimes one more thread joins two close stars, as in a hand-drawn sky.
    const crosses = (a, b, e) => e.a !== a && e.a !== b && e.b !== a && e.b !== b && cross(pts[a], pts[b], pts[e.a], pts[e.b]);
    if (n >= 5 && rand() < .6) {
      const usual = edges.reduce((s, e) => s + gapOf(e.a, e.b), 0) / Math.max(1, edges.length);
      let best = null;
      for (let i = 0; i < n; i++) for (let j = i + 1; j < n; j++) {
        const d = gapOf(i, j);
        if (joined(i, j) || d > usual * 1.15 || (best && d >= best.d) || edges.some(e => crosses(i, j, e))) continue;
        best = {a: i, b: j, d};
      }
      if (best) edges.push({a: best.a, b: best.b, extra: true});
    }
    return likeness(pts).turn;
  }

  // ---- Public ------------------------------------------------------------------------------------------
  const DEFAULT = DEFS[0].id;
  const compiled = new Map(), layouts = new Map();
  function get(id) {
    const def = DEFS.find(d => d.id === id) || DEFS[0];
    if (!compiled.has(def.id)) compiled.set(def.id, compile(def));
    return compiled.get(def.id);
  }
  // Everything the scene needs to gather the sign from `count` stars; null when the party is not 3–8.
  function layout(id, count) {
    const sign = get(id), key = sign.id + ':' + count;
    if (!Number.isInteger(count) || count < 3 || count > 8) return null;
    if (!layouts.has(key)) {
      let made;
      if (sign.skies && sign.skies[count]) made = explicit(sign, sign.skies[count]);
      else {
        made = arrange(sign, count);
        made.roll = scatter(sign, count, made.pts, made.edges);
        made.name = sign.name;
        made.focus = sign.focus;
      }
      layouts.set(key, made);
    }
    const made = layouts.get(key);
    return {
      sign: sign.id, name: made.name, roll: made.roll, focus: {...made.focus}, trace: made.trace,
      pts: made.pts.map(p => ({...p})), edges: made.edges.map(e => ({...e}))
    };
  }
  // The gathering figure for the invitation scrolls: stars turned as at the start of the ritual, and edges.
  function figure(count, id) {
    const made = layout(id, count);
    if (!made) return null;
    const a = made.roll * Math.PI / 180, cos = Math.cos(a), sin = Math.sin(a);
    const cx = made.pts.reduce((s, p) => s + p.x, 0) / count, cy = made.pts.reduce((s, p) => s + p.y, 0) / count;
    return {
      name: made.name,
      stars: made.pts.map(p => ({x: (p.x - cx) * cos - (p.y - cy) * sin, y: (p.x - cx) * sin + (p.y - cy) * cos, mag: p.mag})),
      edges: made.edges.map(e => [e.a, e.b])
    };
  }
  // The sign as data: its lines and the places of the first four stars, [x, y, r], in the box of emblem().
  // The site draws campaign signs from it without this library (turntables/campaign_sign.py).
  function mark(id) {
    const sign = get(id), stars = layout(id, 4).pts;
    return {paths: sign.strokes.map(s => s.d), dots: stars.map((p, i) => [round(p.sx), round(p.sy), i ? 13 : 17])};
  }
  // The sign as a picture.
  function emblem(id) {
    const made = mark(id);
    return '<svg viewBox="-262 -252 524 500" aria-hidden="true" focusable="false">' +
      made.paths.map(d => `<path pathLength="1" d="${d}"/>`).join('') +
      made.dots.map(([x, y, r]) => `<circle cx="${x}" cy="${y}" r="${r}"/>`).join('') + '</svg>';
  }

  // The lines of a sign for the editor: fitted into the box of the scene, the centre of the figure at 0,0. A sign the
  // Master drew comes back exactly as it was drawn.
  function lines(id) {
    const def = DEFS.find(d => d.id === id);
    return !def ? [] : def.drawn ? def.strokes.slice() : get(id).strokes.map(s => s.d);
  }

  // The sample beside the sign tiles: the gathering sky (stars and edges) and the sign with its stars,
  // as SVG markup for viewBox="-300 -300 600 600". Classes rs-edge, rs-thread, rs-star and rs-line are styled by the page.
  function sketch(count, id) {
    const sky = figure(count, id);
    if (!sky) return null;
    const made = layout(id, count), k = 265 / Math.max(...sky.stars.map(s => Math.hypot(s.x, s.y)));
    let skyMarkup = '', signMarkup = '';
    for (const e of made.edges) {
      const a = sky.stars[e.a], b = sky.stars[e.b];
      skyMarkup += `<line class="rs-edge${e.extra ? ' rs-thread' : ''}" x1="${a.x * k}" y1="${a.y * k}" x2="${b.x * k}" y2="${b.y * k}"/>`;
    }
    for (const s of sky.stars) skyMarkup += `<circle class="rs-star" cx="${s.x * k}" cy="${s.y * k}" r="${11 * s.mag}"/>`;
    for (const t of made.trace) {
      const pts = [], steps = Math.max(2, Math.min(40, Math.ceil((t.s1 - t.s0) / 10)));
      for (let i = 0; i <= steps; i++) { const p = t.curve.atS(t.s0 + (t.s1 - t.s0) * i / steps); pts.push(p.x.toFixed(1) + ' ' + p.y.toFixed(1)); }
      signMarkup += `<polyline class="rs-line" points="${pts.join(' ')}"/>`;
    }
    for (const p of made.pts) signMarkup += `<circle class="rs-star" cx="${p.sx}" cy="${p.sy}" r="13"/>`;
    return {name: sky.name, sky: skyMarkup, sign: signMarkup};
  }

  // A sign drawn by the Master: {id, name, strokes}. `hidden` keeps an unfinished drawing out of the list.
  function forget(id) {
    compiled.delete(id);
    for (const key of [...layouts.keys()]) if (key.startsWith(id + ':')) layouts.delete(key);
  }
  function add(def) {
    if (!def || typeof def.id !== 'string' || def.id === DEFAULT || !Array.isArray(def.strokes) || !def.strokes.length) return false;
    const made = {id: def.id, name: String(def.name || 'Свой знак'), strokes: def.strokes.map(String), drawn: true, hidden: !!def.hidden};
    compile(made);      // a drawing that cannot be read is refused here, before it replaces anything
    const at = DEFS.findIndex(d => d.id === def.id);
    if (at >= 0 && !DEFS[at].drawn) return false;
    if (at >= 0) DEFS[at] = made; else DEFS.push(made);
    forget(def.id);
    return true;
  }
  function remove(id) {
    const at = DEFS.findIndex(d => d.id === id && d.drawn);
    if (at >= 0) { DEFS.splice(at, 1); forget(id); }
  }

  window.RitualSigns = {
    DEFAULT, add, remove,
    get list() { return DEFS.filter(d => !d.hidden).map(d => ({id: d.id, name: d.name, drawn: !!d.drawn})); },
    has: id => DEFS.some(d => d.id === id),
    name: id => get(id).name,
    layout, figure, mark, emblem, sketch, lines, segments: parsePath
  };
})();
