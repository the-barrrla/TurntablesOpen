/* Двенадцать стилей нарисованной карты. У стиля два куска: px — цвет одной точки (вода, суша, свет и тень),
   over — рисунки поверх (горы, деревья, города, подписи, рамка); у гексов и пикселей вместо них custom — всё сразу.
   ink — краски рисунков: ink линия, lit и shade свет и тень горы, plot поля, deep дно каньона, riv имя реки, edge граница. Рисунки и сетки — static/worldmap/draw.js. Цвета карты от темы сайта не зависят. */
(() => {
  'use strict';
  const { MW, MH, CELL, GW, GH, clamp, mix, ss, hash, rng, plaque } = MAP,
    { STYLES } = MAPS;
  const {
    TAU,
    H,
    P,
    pol,
    river,
    road,
    mountain,
    hill,
    tree,
    tuft,
    place,
    text,
    arc,
    labels,
    landNames,
    spots,
    compass,
    scale,
    serpent,
    ship,
    ribbon,
    frame,
    ordered,
    under,
    ford,
    mixc,
    mixw,
    mul,
    lut,
  } = MAPS.tools;
  const DOTS = {
    city: '#d3423a',
    village: '#d3423a',
    port: '#2f7fb8',
    castle: '#2f5f93',
    tower: '#2f5f93',
    temple: '#c08a1e',
    ruins: '#7a4fa8',
    dungeon: '#7a4fa8',
    danger: '#a3261c',
    treasure: '#c08a1e',
  };
  const OLDC = [
    [226, 128, 112],
    [222, 184, 74],
    [120, 168, 108],
    [116, 152, 190],
    [184, 130, 176],
  ];

  /* 1. Пергамент: тушь по старой бумаге */
  STYLES.parchment = {
    name: 'Пергамент',
    z: 26,
    warp: 14,
    pal: H(['#e4d2a4', '#e2cb93', '#e9cd8c', '#c9c596', '#ddd6bd', '#ece6d6', '#cdb898', '#b6a497']),
    px(o) {
      const st = 0.5 + 0.5 * o.a2,
        ed = Math.min(o.x, o.y, MW - o.x, MH - o.y),
        sea = o.h < 0;
      if (sea) {
        o.r = 211;
        o.g = 194;
        o.b = 154;
        const d = -o.sd;
        mixc(o, 158, 150, 122, 0.42 * Math.exp(-d / 26));
        for (const [k, a] of [
          [9, 0.6],
          [19, 0.42],
          [31, 0.27],
          [45, 0.15],
        ]) {
          const q = Math.abs(d + o.a * 2 - k);
          if (q < 1.3) mixc(o, 84, 62, 40, a * (1.3 - q));
        }
      } else {
        o.r = o.br;
        o.g = o.bg;
        o.b = o.bb;
        mixc(o, 140, 100, 56, 0.36 * Math.exp(-o.sd / 13));
        mul(o, 1 + (clamp(o.sh, 0.4, 1.5) - 1) * 0.13);
        mixw(o, 146, 140, 88, clamp(o.f) * 0.3);
      }
      mul(o, 0.93 + st * 0.11 + o.e * 0.028);
      if (o.a2 > 0.32) mul(o, 1 - (o.a2 - 0.32) * 0.3);
      mixc(o, 96, 60, 28, 0.5 * Math.exp(-(ed + o.a * 26) / 26) * (ed < 120 ? 1 : 0));
      const q = Math.abs(o.cd);
      if (q < 2.2) mixc(o, 58, 36, 20, clamp(2 - q + o.a * 0.5) * 0.95);
    },
    ink: {
      deep: '#6d4c30',
      plot: ['#e6cd86', '#c9c08a', '#d8b878'],
      riv: '#5a4a36',
      halo: 'rgba(236,222,184,.86)',
      edge: '#a3452c',
      ink: '#432a17',
      lit: '#eadbb4',
      shade: 'rgba(120,84,48,.36)',
      hill: '#e2cfa0',
      hatch: 1,
      lw: 1.7,
      smoke: '#6d4a2c',
      lava: '#a5472a',
      snow: '#f7f0dd',
      wall: '#f0e3c0',
      roof: '#a4583a',
      flag: '#a33a28',
      tree: H(['#c5bf86', '#b5b27e', '#bcb87a', '#b99']).map(x => [`rgb(${x})`]),
      tsh: 'rgba(84,62,34,.28)',
      tuft: 'rgba(80,52,28,.75)',
    },
    over(v, c, w) {
      const K = v.K;
      w.rivers.forEach(r => river(c, r, v.wet('#8d8a6c'), 0.8, '#5a3d22'));
      w.roads.forEach(r => road(c, r, '#7a3b22', 2, [7, 5]));
      v.tufts(46).forEach(t => (t.b === 0 && t.r > 0.45) || tuft(c, t, K));
      ordered(v, c, K, 1, { towns: 1 });
      const f = 'Kurale,Georgia,serif',
        h = 'rgba(236,222,184,.86)';
      labels(v, c, {
        city: { font: `700 23px ${f}`, fill: '#3a1f10', halo: h, z: 11 },
        town: { font: `19px ${f}`, fill: '#43281a', halo: h, z: 9 },
        sea: { font: `italic 33px ${f}`, fill: '#6b5233' },
        land: { font: `22px ${f}`, fill: '#6b3a1e', halo: h },
        mount: { font: `25px ${f}`, fill: '#5b2d18', halo: h, hw: 6 },
        wood: { font: `22px ${f}`, fill: '#4d4a20', halo: h },
      });
      if (!v.show.decor) return;
      const S = spots(v),
        O = { ink: '#4a2e1a', a: '#ecdcb2', b: '#7b4a2b', font: `700 20px ${f}`, lw: 1.3 };
      frame(c, O);
      c.font = `700 34px ${f}`;
      const tw = c.measureText(plaque(w)).width + 56,
        a =
          plaque(w) &&
          S(tw + 44, 72, [
            [1350, 80],
            [230, 90],
            [740, 910],
          ]);
      if (a) {
        ribbon(c, a[0], a[1], tw, 54, { ink: '#4a2e1a', a: '#eddfb8', b: '#c9a874' });
        text(c, plaque(w), a[0], a[1] + 1, { font: `700 34px ${f}`, fill: '#4a2413' });
      }
      const k = S(190, 190, [
        [1470, 860],
        [130, 860],
        [130, 500],
      ]);
      if (k) compass(c, k[0], k[1], 72, O);
      const e = S(230, 40, [
        [1400, 940],
        [800, 950],
        [200, 950],
      ]);
      if (e) scale(c, v, e[0], e[1] + 6, { ...O, font: `16px ${f}` });
      const m = S(150, 90, [
        [90, 480],
        [1500, 300],
        [800, 900],
      ]);
      if (m) serpent(c, m[0], m[1] + 26, 1.25, { ink: '#553720', fill: '#d9c493', lw: 1.6 });
      const p = S(110, 100, [
        [560, 900],
        [1500, 640],
        [100, 200],
      ]);
      if (p) ship(c, p[0], p[1] + 28, 1.25, { ink: '#4a2e1a', fill: '#a87a4a', sail: '#f0e3c0', lw: 1.5 });
    },
  };
  /* 2. Цветное фэнтези: как карта в начале книги, раскрашенная */
  STYLES.color = {
    name: 'Цветное фэнтези',
    z: 34,
    warp: 16,
    pal: H(['#93b45c', '#c3bb67', '#e6cb83', '#7f9a62', '#b3b59b', '#eef3f5', '#a58f79', '#7b667d']),
    px(o) {
      if (o.h < 0) {
        const d = -o.sd;
        o.r = mix(118, 38, ss(0, 150, d));
        o.g = mix(186, 98, ss(0, 150, d));
        o.b = mix(190, 128, ss(0, 170, d));
        mul(o, 1 + o.a2 * 0.1 + o.e * 0.025);
        for (const [k, a] of [
          [8, 0.55],
          [18, 0.34],
          [30, 0.2],
        ]) {
          const q = Math.abs(d + o.a * 3 - k);
          if (q < 1.7) mixc(o, 232, 246, 240, (a * (1.7 - q)) / 1.7);
        }
      } else {
        o.r = o.br;
        o.g = o.bg;
        o.b = o.bb;
        mul(o, 1 + o.a * 0.13 + o.a2 * 0.07 + o.e * 0.05);
        if (o.f > 0.05) mixw(o, 74, 112, 58, clamp(o.f * 1.1) * 0.62);
        const m = ss(0.2, 0.55, o.h);
        mixc(o, 158, 146, 122, m * 0.7);
        mul(o, 1 + (clamp(o.sh, 0.45, 1.5) - 1) * 0.34);
        mixc(o, 238, 220, 164, 0.75 * Math.exp(-o.sd / 7));
      }
      const q = Math.abs(o.cd);
      if (q < 2.3) mixc(o, 46, 42, 36, clamp(2.1 - q) * 0.9);
    },
    ink: {
      deep: '#4d3c33',
      plot: ['#e3c765', '#a9bd5c', '#cfa852'],
      riv: '#1f4f5f',
      halo: 'rgba(255,248,226,.9)',
      edge: '#a3322a',
      ink: '#33291f',
      lit: '#c9bba0',
      shade: 'rgba(66,54,58,.55)',
      hill: '#b3b27c',
      hatch: 0,
      lw: 1.7,
      snow: '#fbfdff',
      lava: '#ff7a2b',
      smoke: 'rgba(70,62,62,.55)',
      wall: '#f3e8cf',
      roof: '#c0533a',
      flag: '#e0a526',
      tree: [['#5f8f3c', '#6f9d42', '#547f37'], ['#3c6b4a', '#457754', '#33603f'], ['#3f8f4b', '#53a34f', '#2f7d45'], ['#77685a']],
      tsh: 'rgba(20,34,18,.3)',
      tuft: 'rgba(60,54,32,.6)',
    },
    over(v, c, w) {
      const K = v.K;
      w.rivers.forEach(r => river(c, r, v.wet('#5fb0bf'), 1, '#2f5f6b'));
      w.roads.forEach(r => road(c, r, '#ecd9a8', 2.6, 0, '#6b5233'));
      v.tufts(40).forEach(t => (t.b === 0 && t.r > 0.35) || tuft(c, t, K));
      ordered(v, c, K, 1, { towns: 1, step: 12, tk: 1.05 });
      const f = 'Alegreya,Georgia,serif',
        h = 'rgba(255,248,226,.9)';
      labels(v, c, {
        city: { font: `700 25px ${f}`, fill: '#2b1b12', halo: h, hw: 6, z: 12 },
        town: { font: `700 20px ${f}`, fill: '#2f2118', halo: h, z: 10 },
        sea: { font: `italic 700 36px ${f}`, fill: '#e6f6f2', halo: 'rgba(20,66,86,.5)', hw: 4 },
        land: { font: `italic 700 24px ${f}`, fill: '#5a3417', halo: h },
        mount: { font: `700 27px ${f}`, fill: '#3b2a22', halo: h, hw: 6 },
        wood: { font: `italic 700 24px ${f}`, fill: '#23431f', halo: h },
      });
      if (!v.show.decor) return;
      const S = spots(v);
      c.strokeStyle = '#2b2119';
      c.lineWidth = 16;
      c.strokeRect(8, 8, MW - 16, MH - 16);
      c.strokeStyle = '#d6ad5b';
      c.lineWidth = 3;
      c.strokeRect(13, 13, MW - 26, MH - 26);
      c.lineWidth = 1;
      c.strokeRect(20, 20, MW - 40, MH - 40);
      const k = S(190, 190, [
        [1470, 860],
        [130, 860],
        [130, 500],
      ]);
      if (k) compass(c, k[0], k[1], 72, { ink: '#22333a', a: '#fbeec9', b: '#c0533a', font: `700 21px ${f}`, halo: 'rgba(230,244,240,.55)' });
      c.font = `700 31px ${f}`;
      const tw = c.measureText(plaque(w)).width + 60,
        a =
          plaque(w) &&
          S(tw + 44, 74, [
            [1350, 80],
            [230, 90],
            [740, 910],
          ]);
      if (a) {
        ribbon(c, a[0], a[1], tw, 56, { ink: '#33251a', a: '#fbf0cf', b: '#c0533a' });
        text(c, plaque(w), a[0], a[1] + 1, { font: `700 31px ${f}`, fill: '#3b1d12' });
      }
      const e = S(230, 40, [
        [1400, 940],
        [800, 950],
        [200, 950],
      ]);
      if (e) scale(c, v, e[0], e[1] + 6, { ink: '#1c3037', a: '#fbf0cf', b: '#c0533a', font: `700 17px ${f}`, halo: 'rgba(225,240,238,.7)' });
      const p = S(110, 100, [
        [560, 900],
        [1500, 640],
        [100, 200],
      ]);
      if (p) ship(c, p[0], p[1] + 28, 1.3, { ink: '#2a1f18', fill: '#8a5a34', sail: '#fdf6e2', lw: 1.6 });
      const m = S(150, 90, [
        [90, 480],
        [1500, 300],
      ]);
      if (m) serpent(c, m[0], m[1] + 26, 1.25, { ink: '#17343c', fill: '#4f9a86', lw: 1.7 });
    },
  };
  /* 3. Простой: ровные цвета, крупные знаки */
  STYLES.simple = {
    name: 'Простой',
    ink: {
      ink: '#6d6152',
      lw: 1.2,
      wall: '#fff',
      roof: '#e0914a',
      deep: '#8b7966',
      plot: ['#e9d879', '#cfe08e', '#dcc27a'],
      riv: '#3f86ad',
      halo: 'rgba(255,255,255,.9)',
      edge: '#c0504a',
    },
    z: 1,
    warp: 7,
    hard: 1,
    pal: H(['#b9d889', '#dbd98c', '#f0dc9c', '#9dbf95', '#d3d9c9', '#f6f9fa', '#cdbba8', '#b8a3c0']),
    px(o) {
      if (o.h < 0) {
        const d = -o.sd;
        o.r = 156;
        o.g = 206;
        o.b = 228;
        if (d < 13) {
          o.r = 190;
          o.g = 225;
          o.b = 240;
        }
      } else {
        o.r = o.br;
        o.g = o.bg;
        o.b = o.bb;
        if (o.f > 0.34) mixw(o, 112, 168, 98, 0.72);
        if (o.h > 0.22) mixc(o, 214, 200, 172, o.h > 0.42 ? 0.85 : 0.5);
      }
      const q = Math.abs(o.cd);
      if (q < 2) mixc(o, 255, 255, 255, clamp(2 - q));
    },
    over(v, c, w) {
      w.rivers.forEach(r => river(c, r, v.wet('#8cc6e2'), 1.15));
      (w.roads.forEach(r => road(c, r, '#ffffff', 4.4, 0)), w.roads.forEach(r => road(c, r, '#e0914a', 2.4, 0)));
      under(v, c);
      const L = [...v.peaks(36).filter(m => m.big && v.inb(m.x, m.y)), ...v.trees(27)].sort((a, b) => a.y - b.y);
      for (const m of L)
        if (m.big) {
          const s = m.s * 0.9;
          c.fillStyle = '#a8957f';
          P(
            c,
            [
              [m.x - s * 0.62, m.y],
              [m.x, m.y - s],
              [m.x + s * 0.62, m.y],
            ],
            1,
          );
          c.fill();
          c.fillStyle = '#8b7966';
          P(
            c,
            [
              [m.x, m.y - s],
              [m.x + s * 0.62, m.y],
              [m.x + s * 0.1, m.y],
            ],
            1,
          );
          c.fill();
          c.fillStyle = m.vol ? '#f0683c' : '#fff';
          P(
            c,
            [
              [m.x - s * 0.2, m.y - s * 0.68],
              [m.x, m.y - s],
              [m.x + s * 0.2, m.y - s * 0.68],
              [m.x + s * 0.06, m.y - s * 0.76],
              [m.x - s * 0.05, m.y - s * 0.64],
            ],
            1,
          );
          c.fill();
        } else if (m.k === 1) {
          c.fillStyle = '#3f8658';
          P(
            c,
            [
              [m.x - 8, m.y + 3],
              [m.x, m.y - 19],
              [m.x + 8, m.y + 3],
            ],
            1,
          );
          c.fill();
        } else if (m.k === 3) {
          c.strokeStyle = '#7d7065';
          c.lineWidth = 2.4;
          c.beginPath();
          c.moveTo(m.x, m.y + 3);
          c.lineTo(m.x, m.y - 14);
          c.moveTo(m.x, m.y - 5);
          c.lineTo(m.x + 6, m.y - 11);
          c.moveTo(m.x, m.y - 7);
          c.lineTo(m.x - 6, m.y - 13);
          c.stroke();
        } else {
          c.fillStyle = '#7a6244';
          c.fillRect(m.x - 1.4, m.y - 4, 2.8, 8);
          c.fillStyle = m.k === 2 ? '#2f9a5f' : '#5ba04f';
          c.beginPath();
          c.arc(m.x, m.y - 9, 8.6, 0, TAU);
          c.fill();
        }
      v.towns.forEach(p => {
        const big = p.cap || p.k === 'city';
        c.fillStyle = '#fff';
        c.beginPath();
        c.arc(p.x, p.y, big ? 12 : 9, 0, TAU);
        c.fill();
        c.fillStyle = DOTS[p.k] || '#5c6b74';
        c.beginPath();
        c.arc(p.x, p.y, big ? 9 : 6, 0, TAU);
        c.fill();
        if (big) {
          c.fillStyle = '#fff';
          c.beginPath();
          c.arc(p.x, p.y, 3.4, 0, TAU);
          c.fill();
        }
      });
      const f = 'Nunito,Arial,sans-serif',
        h = 'rgba(255,255,255,.92)';
      labels(v, c, {
        dot: 1,
        city: { font: `800 23px ${f}`, fill: '#20303a', halo: h, z: 12 },
        town: { font: `700 18px ${f}`, fill: '#20303a', halo: h, z: 10 },
        sea: { font: `800 29px ${f}`, fill: '#4b93b8' },
        land: { font: `800 20px ${f}`, fill: '#8a6c3a', halo: h },
        mount: { font: `800 21px ${f}`, fill: '#5d4c3c', halo: h },
        wood: { font: `800 20px ${f}`, fill: '#2f6b3b', halo: h },
      });
      if (!v.show.decor) return;
      const S = spots(v),
        e = S(230, 44, [
          [1400, 940],
          [200, 950],
        ]);
      if (e) scale(c, v, e[0], e[1] + 6, { ink: '#2b5f7a', a: '#fff', b: '#2b5f7a', font: `700 16px ${f}` });
    },
  };
  /* 4. Атлас: физическая карта с высотами и глубинами */
  const LAND = lut([
      [0, [152, 196, 130]],
      [0.07, [178, 211, 143]],
      [0.14, [213, 224, 160]],
      [0.22, [240, 230, 172]],
      [0.32, [236, 208, 142]],
      [0.45, [218, 172, 106]],
      [0.6, [189, 130, 78]],
      [0.78, [152, 98, 66]],
      [0.95, [196, 172, 160]],
      [1.1, [246, 243, 242]],
    ]),
    DEEP = lut([
      [-0.9, [96, 160, 203]],
      [-0.5, [128, 184, 217]],
      [-0.28, [158, 204, 228]],
      [-0.12, [188, 222, 238]],
      [0, [214, 236, 244]],
    ]);
  STYLES.atlas = {
    name: 'Атлас: физическая',
    ink: {
      ink: '#4a3424',
      lw: 1,
      wall: '#fff',
      roof: '#a8402c',
      deep: '#7d4f33',
      plot: ['#e6e2a2', '#d2dc98', '#ddd08c'],
      riv: '#1e6799',
      halo: 'rgba(255,255,255,.72)',
      edge: '#a3324a',
    },
    z: 46,
    warp: 8,
    px(o) {
      if (o.h < 0) {
        DEEP(o, (Math.round(clamp(o.h * 1.15, -0.9, 0) * 9) / 9) * 0.55 + o.h * 0.52);
      } else {
        LAND(o, o.h);
        mul(o, 1 + (clamp(o.sh, 0.35, 1.42) - 1) * 0.62);
      }
      const q = Math.abs(o.cd);
      if (q < 1.5) mixc(o, 40, 108, 158, clamp(1.5 - q));
    },
    over(v, c, w) {
      c.strokeStyle = 'rgba(46,104,146,.42)';
      c.lineWidth = 1;
      for (let k = 1; k < 8; k++) {
        c.beginPath();
        c.moveTo(k * 200, 0);
        c.lineTo(k * 200, MH);
        c.stroke();
      }
      for (let k = 1; k < 5; k++) {
        c.beginPath();
        c.moveTo(0, k * 200);
        c.lineTo(MW, k * 200);
        c.stroke();
      }
      w.rivers.forEach(r => river(c, r, v.wet('#2b7bb4'), 0.62));
      w.roads.forEach(r => road(c, r, '#a8402c', 1.5, 0));
      under(v, c);
      const f = '"PT Serif",Georgia,serif',
        g = '"PT Sans",Arial,sans-serif',
        h = 'rgba(255,255,255,.72)';
      v.peaks(44)
        .filter(m => m.h > 0.72 && !m.vol)
        .sort((a, b) => b.h - a.h)
        .slice(0, 9)
        .forEach(m => {
          c.fillStyle = '#3a2417';
          P(
            c,
            [
              [m.x - 5, m.y + 3],
              [m.x, m.y - 6],
              [m.x + 5, m.y + 3],
            ],
            1,
          );
          c.fill();
          text(c, String(Math.round(m.h * 480) * 10), m.x + 8, m.y - 1, { font: `14px ${g}`, fill: '#2a1a10', halo: h, hw: 3, al: 'left' });
        });
      v.towns.forEach(p => {
        c.lineWidth = 1.8;
        c.strokeStyle = '#221a14';
        c.fillStyle = '#fff';
        if (p.k === 'ruins') {
          c.fillStyle = '#221a14';
          for (const [a, b] of [
            [-4, 3],
            [4, 3],
            [0, -4],
          ]) {
            c.beginPath();
            c.arc(p.x + a, p.y + b, 2, 0, TAU);
            c.fill();
          }
          return;
        }
        c.beginPath();
        c.arc(p.x, p.y, p.cap ? 7 : 4.4, 0, TAU);
        c.fill();
        c.stroke();
        if (p.cap) {
          c.fillStyle = '#b4281e';
          c.beginPath();
          c.arc(p.x, p.y, 3.6, 0, TAU);
          c.fill();
        }
      });
      labels(v, c, {
        dot: 1,
        up: 1,
        city: { font: `700 19px ${g}`, fill: '#16120f', halo: h, hw: 4, z: 10 },
        town: { font: `17px ${g}`, fill: '#1d1814', halo: h, hw: 4, z: 9 },
        sea: { font: `italic 32px ${f}`, fill: '#1e6799' },
        land: { font: `italic 19px ${f}`, fill: '#5b3a18', halo: h, hw: 3 },
        mount: { font: `italic 24px ${f}`, fill: '#3b2010', halo: h, hw: 3 },
        wood: { font: `italic 19px ${f}`, fill: '#2d5426', halo: h, hw: 3 },
      });
      if (!v.show.decor) return;
      c.fillStyle = '#fff';
      for (const q of [
        [0, 0, MW, 26],
        [0, MH - 26, MW, 26],
        [0, 0, 26, MH],
        [MW - 26, 0, 26, MH],
      ])
        c.fillRect(...q);
      c.strokeStyle = '#1f3d52';
      c.lineWidth = 1.6;
      c.strokeRect(26, 26, MW - 52, MH - 52);
      c.lineWidth = 1;
      c.strokeRect(3, 3, MW - 6, MH - 6);
      for (let k = 1; k < 8; k++) for (const y of [14, MH - 13]) text(c, `${10 + k * 4}° в. д.`, k * 200, y, { font: `14px ${g}`, fill: '#1f3d52' });
      for (let k = 1; k < 5; k++)
        for (const x of [14, MW - 13]) {
          c.save();
          c.translate(x, k * 200);
          c.rotate(-Math.PI / 2);
          text(c, `${64 - k * 4}° с. ш.`, 0, 0, { font: `14px ${g}`, fill: '#1f3d52' });
          c.restore();
        }
      const S = spots(v),
        e = S(300, 118, [
          [1400, 900],
          [190, 920],
          [190, 90],
        ]);
      if (e) {
        const [x, y] = e;
        c.fillStyle = 'rgba(255,255,255,.93)';
        const q = v.w.look.grid ? 132 : 118;                  // строка о гексе — ещё одна
        c.fillRect(x - 150, y - 59, 300, q);
        c.strokeStyle = '#1f3d52';
        c.strokeRect(x - 150, y - 59, 300, q);
        const R = [
          [-0.7, '5000'],
          [-0.35, '2500'],
          [-0.12, '500'],
          [0.02, '0'],
          [0.11, '500'],
          [0.22, '1000'],
          [0.38, '2000'],
          [0.58, '3000'],
          [0.76, '4000'],
          [1.05, ''],
        ];
        const o = {};
        R.forEach(([h, s], i) => {
          h < 0 ? DEEP(o, h) : LAND(o, h);
          c.fillStyle = `rgb(${o.r | 0},${o.g | 0},${o.b | 0})`;
          c.fillRect(x - 138 + i * 27.6, y - 32, 27.6, 16);
          if (s) text(c, s, x - 138 + (i + 1) * 27.6, y - 6, { font: `11.5px ${g}`, fill: '#1f3d52' });
        });
        c.strokeRect(x - 138, y - 32, 276, 16);
        text(c, 'Глубины и высоты, футы', x - 138, y - 45, { font: `700 13px ${g}`, fill: '#1f3d52', al: 'left' });
        scale(c, v, x - 12, y + 40, { ink: '#1f3d52', a: '#fff', b: '#1f3d52', font: `12px ${g}` });
      }
    },
  };
  /* 5. Политическая: страны от столиц, граница по горам и рекам */
  const REALM = H(['#f3c98b', '#b9d59a', '#e8a9a0', '#a9c6df', '#d5b9dc', '#efe39a', '#a8d8cc', '#dcc3a4']);
  const soft = (c, t) => H([c])[0].map(q => q + (255 - q) * t);
  const realmAt = (o, x, y) => {
    const K = o.v.rk;
    let a = -1,
      b = -1,
      k = 0;
    for (let i = 0; i < K.length; i++) {
      const q = o.v.bil(K[i], x, y);
      if (q > a) {
        b = a;
        a = q;
        k = i;
      } else if (q > b) b = q;
    }
    o.k = k;
    o.bd = a - Math.max(0, b);
    o.ka = a;
  };
  const paint = (v, own, auto) =>
    v.rc && v.rcs === v.rm ? v.rc : ((v.rcs = v.rm), (v.rc = v.rm.lands.map((l, k) => (v.rm.mine && /^#[0-9a-f]{6}$/i.test(l.c) ? own(l.c) : auto[k % auto.length]))));
  STYLES.political = {
    name: 'Атлас: политическая',
    ink: {
      ink: '#5b4a40',
      lw: 1,
      wall: '#fff',
      roof: '#8f4a3c',
      deep: '#a48f78',
      plot: ['#efe6bc', '#e4dcaa', '#e9dfae'],
      riv: '#3577a0',
      halo: 'rgba(255,255,255,.8)',
      edge: '#a31f2b',
    },
    z: 30,
    warp: 8,
    realms: 1,
    px(o) {
      if (o.h < 0) {
        o.r = 201;
        o.g = 226;
        o.b = 238;
        const d = -o.sd;
        if (d < 10) mixc(o, 158, 202, 226, 0.75 * (1 - d / 10));
      } else {
        if (o.v.rk.length) {
          realmAt(o, o.x + o.a * 9, o.y + o.a2 * 9);
          const p = o.ka < 0.3 ? [240, 228, 196] : paint(o.v, c => soft(c, 0.46), REALM)[o.k];
          o.r = p[0];
          o.g = p[1];
          o.b = p[2];
          if (o.bd < 0.3) mul(o, 0.84 + (0.16 * o.bd) / 0.3);
          if (o.bd < 0.075) mixc(o, 158, 40, 48, clamp(1.4 - o.bd / 0.06));
        } else {
          o.r = 240;
          o.g = 228;
          o.b = 196;
        }
        mul(o, 1 + (clamp(o.sh, 0.5, 1.3) - 1) * 0.26);
      }
      const q = Math.abs(o.cd);
      if (q < 1.5) mixc(o, 52, 112, 150, clamp(1.5 - q));
    },
    over(v, c, w) {
      w.rivers.forEach(r => river(c, r, v.wet('#5a9fc6'), 0.55));
      w.roads.forEach(r => road(c, r, '#fff', 3.6));
      w.roads.forEach(r => road(c, r, '#8f4a3c', 1.5));
      under(v, c);
      const f = '"PT Sans",Arial,sans-serif',
        h = 'rgba(255,255,255,.8)';
      v.towns.forEach(p => {
        c.fillStyle = p.cap ? '#a31f2b' : '#231f1c';
        if (p.cap) {
          P(
            c,
            Array.from({ length: 10 }, (_, k) => [p.x + Math.sin((k * TAU) / 10) * (k % 2 ? 4 : 9.5), p.y - Math.cos((k * TAU) / 10) * (k % 2 ? 4 : 9.5)]),
            1,
          );
          c.fill();
          c.strokeStyle = '#fff';
          c.lineWidth = 1;
          c.stroke();
        } else {
          c.beginPath();
          c.arc(p.x, p.y, 4.2, 0, TAU);
          c.fill();
          c.strokeStyle = '#fff';
          c.lineWidth = 1.4;
          c.stroke();
        }
      });
      const bx = labels(v, c, {
        dot: 1,
        city: { font: `700 21px ${f}`, fill: '#16120f', halo: h, z: 11 },
        town: { font: `16px ${f}`, fill: '#1d1814', halo: h, hw: 4, z: 9 },
        sea: { font: `italic 32px "PT Serif",serif`, fill: '#3577a0' },
        land: null,
        mount: null,
        wood: null,
      });
      landNames(v, c, { font: `700 23px ${f}`, fill: 'rgba(70,34,24,.82)', halo: 'rgba(255,255,255,.5)', hw: 4 }, bx);
      if (!v.show.decor) return;
      c.strokeStyle = '#fff';
      c.lineWidth = 26;
      c.strokeRect(13, 13, MW - 26, MH - 26);
      c.strokeStyle = '#2c4b5e';
      c.lineWidth = 1.5;
      c.strokeRect(26, 26, MW - 52, MH - 52);
      const S = spots(v),
        e = S(230, 44, [
          [1400, 940],
          [200, 950],
        ]);
      if (e) scale(c, v, e[0], e[1] + 6, { ink: '#2c4b5e', a: '#fff', b: '#2c4b5e', font: `14px ${f}` });
    },
  };
  /* 6. Вид с высоты */
  STYLES.relief = {
    name: 'С высоты',
    net: ['#fff6dc', 'rgba(10,18,22,.72)'],
    ink: {
      ink: '#3a2f24',
      lw: 1,
      wall: '#d9c79c',
      roof: '#a8624a',
      deep: '#2c211b',
      plot: ['#b7a65a', '#8a9a4a', '#a88f52'],
      riv: '#d6eef4',
      halo: 'rgba(10,18,22,.72)',
      edge: '#ffd98a',
    },
    z: 62,
    warp: 20,
    pal: H(['#6f8245', '#9a9355', '#d2b27a', '#55633f', '#8b8769', '#e9eef2', '#6e6055', '#3f3542']),
    px(o) {
      if (o.h < 0) {
        const d = -o.sd,
          t = ss(0, 120, d + o.a * 16);
        o.r = mix(66, 12, t);
        o.g = mix(142, 42, t);
        o.b = mix(150, 78, t);
        if (d < 26) mixc(o, 128, 196, 184, 0.55 * (1 - d / 26));
        mul(o, 1 + o.a2 * 0.1 + o.e * 0.02);
      } else {
        o.r = o.br;
        o.g = o.bg;
        o.b = o.bb;
        mul(o, 1 + o.a * 0.2 + o.a2 * 0.12 + o.e * 0.1);
        if (o.f > 0.04) {
          const q = clamp((o.f + o.a * 0.3) * 1.5 - 0.1);
          mixw(o, 42 + o.e * 16, 66 + o.e * 20, 34 + o.e * 10, q * 0.92);
        }
        const m = ss(0.24, 0.5, o.h + o.a * 0.06);
        mixc(o, 122, 108, 92, m * 0.8);
        mixc(o, 246, 249, 252, ss(0.66, 0.78, o.h + o.a * 0.12));
        mul(o, 1 + (clamp(o.sh, 0.2, 1.7) - 1) * 0.9);
        mixc(o, 216, 200, 152, 0.8 * Math.exp(-o.sd / 3.6));
      }
      if (o.h > -0.012 && o.h < 0.004) mixc(o, 236, 246, 240, 0.5);
    },
    over(v, c, w) {
      w.rivers.forEach(r => river(c, r, v.wet('#2f6f86'), 0.85, 'rgba(30,48,30,.5)'));
      w.roads.forEach(r => road(c, r, '#d9c79c', 1.8, 0, 'rgba(40,30,18,.45)'));
      under(v, c);
      w.volcs.forEach(q => {
        if (w.h(q.x + q.r * 0.3, q.y) < 0.3) return;
        const g = c.createRadialGradient(q.x, q.y, 1, q.x, q.y, 15);
        g.addColorStop(0, '#ffd27a');
        g.addColorStop(0.4, '#f0591f');
        g.addColorStop(1, 'rgba(120,20,0,0)');
        c.fillStyle = g;
        c.beginPath();
        c.arc(q.x, q.y, 15, 0, TAU);
        c.fill();
      });
      v.towns.forEach(p => {
        if (p.k === 'city' || p.k === 'port' || p.k === 'village' || p.k === 'castle') {
          const r = rng(p.id + 40),
            n = p.k === 'village' ? 9 : 34,
            R = p.k === 'village' ? 10 : 20;
          for (let k = 0; k < n; k++) {
            const a = r() * TAU,
              d = Math.sqrt(r()) * R;
            c.fillStyle = ['#c9a98b', '#a8624a', '#d8c6a8', '#8d7a68'][(r() * 4) | 0];
            c.fillRect(p.x + Math.cos(a) * d, p.y + Math.sin(a) * d * 0.8, 3.4, 2.8);
          }
        } else {
          c.fillStyle = '#e9ddc4';
          c.beginPath();
          c.arc(p.x, p.y, 4, 0, TAU);
          c.fill();
        }
      });
      const f = '"Alegreya Sans",Arial,sans-serif',
        h = 'rgba(10,18,22,.72)';
      labels(v, c, {
        k: 0.8,
        city: { font: `700 25px ${f}`, fill: '#fff', halo: h, z: 12 },
        town: { font: `500 20px ${f}`, fill: '#fff', halo: h, hw: 4, z: 10 },
        sea: { font: `italic 500 32px ${f}`, fill: 'rgba(206,234,240,.85)' },
        land: { font: `italic 500 22px ${f}`, fill: '#fff4d6', halo: h, hw: 4 },
        mount: { font: `italic 500 24px ${f}`, fill: '#fff', halo: h, hw: 4 },
        wood: { font: `italic 500 22px ${f}`, fill: '#e2f3cf', halo: h, hw: 4 },
      });
    },
  };
  /* 7. Топографическая: горизонтали */
  STYLES.topo = {
    name: 'Топографическая',
    ink: {
      ink: '#25201c',
      lw: 1,
      wall: '#fff',
      roof: '#f2a23c',
      deep: '#b8895a',
      plot: ['#fdf3c4', '#eef4cc', '#f8ecb4'],
      riv: '#2c7fb0',
      halo: 'rgba(253,250,240,.9)',
      edge: '#a3306a',
    },
    z: 30,
    warp: 8,
    px(o) {
      if (o.h < 0) {
        o.r = 196;
        o.g = 226;
        o.b = 240;
        const s = 0.11,
          q = Math.abs(((-o.h / s) % 1) - 0.5);
        if (o.h < -0.05 && ((0.5 - q) * s) / (o.gm + 1e-4) < 0.7) mixc(o, 120, 178, 210, 0.6);
      } else {
        o.r = 253;
        o.g = 250;
        o.b = 240;
        if (o.f > 0.3) {
          o.r = 200;
          o.g = 226;
          o.b = 178;
        }
        const s = 0.05,
          u = o.h / s,
          k = Math.round(u),
          d = (Math.abs(u - k) * s) / (o.gm + 1e-4),
          big = k % 4 === 0,
          t = big ? 1.35 : 0.7;
        if (k > 0 && d < t + 0.6) mixc(o, 176, 112, 62, clamp(t + 0.6 - d) * (big ? 0.95 : 0.7));
        mul(o, 1 + (clamp(o.sh, 0.5, 1.2) - 1) * 0.1);
      }
      const q = Math.abs(o.cd);
      if (q < 1.7) mixc(o, 30, 110, 165, clamp(1.7 - q));
    },
    over(v, c, w) {
      c.strokeStyle = 'rgba(80,96,160,.36)';
      c.lineWidth = 0.9;
      for (let k = 1; k < 16; k++) {
        P(c, [
          [k * 100, 0],
          [k * 100, MH],
        ]);
        c.stroke();
      }
      for (let k = 1; k < 10; k++) {
        P(c, [
          [0, k * 100],
          [MW, k * 100],
        ]);
        c.stroke();
      }
      const f = '"PT Sans",Arial,sans-serif',
        h = 'rgba(253,250,240,.9)';
      v.tufts(24).forEach(t => {
        if (t.b === 3) {
          c.strokeStyle = '#3f8fc0';
          c.lineWidth = 1.2;
          P(c, [
            [t.x - 9, t.y],
            [t.x + 9, t.y],
          ]);
          c.stroke();
          P(c, [
            [t.x - 4, t.y + 5],
            [t.x + 13, t.y + 5],
          ]);
          c.stroke();
        } else if (t.b === 2) {
          c.fillStyle = '#b8895a';
          for (let k = 0; k < 4; k++) c.fillRect(t.x + hash(k, t.x, 1) * 20, t.y + hash(k, t.y, 2) * 16, 1.6, 1.6);
        }
      });
      v.trees(38).forEach(t => {
        c.strokeStyle = '#4c8a48';
        c.lineWidth = 1.2;
        if (t.k === 1) {
          P(
            c,
            [
              [t.x - 4, t.y + 4],
              [t.x, t.y - 6],
              [t.x + 4, t.y + 4],
            ],
            1,
          );
          c.stroke();
        } else {
          c.beginPath();
          c.arc(t.x, t.y, 4, 0, TAU);
          c.stroke();
        }
      });
      w.rivers.forEach(r => river(c, r, v.wet('#3f97c8'), 0.7));
      w.roads.forEach(r => road(c, r, '#f2a23c', 2.8, 0, '#33291f'));
      under(v, c);
      v.peaks(44)
        .filter(m => m.h > 0.5 && !m.vol)
        .sort((a, b) => b.h - a.h)
        .slice(0, 14)
        .forEach(m => {
          c.fillStyle = '#5a341a';
          c.beginPath();
          c.arc(m.x, m.y, 2.6, 0, TAU);
          c.fill();
          text(c, String(Math.round(m.h * 480) * 10), m.x + 6, m.y, { font: `13px ${f}`, fill: '#5a341a', halo: h, hw: 3, al: 'left' });
        });
      v.towns.forEach(p => {
        c.fillStyle = '#25201c';
        c.strokeStyle = '#25201c';
        c.lineWidth = 1.8;
        const big = p.cap;
        if (p.k === 'city' || p.k === 'port' || p.k === 'village') {
          const r = rng(p.id),
            n = big ? 12 : 5;
          for (let k = 0; k < n; k++) c.fillRect(p.x - (big ? 16 : 9) + (k % 4) * (big ? 9 : 7), p.y - 8 + ((k / 4) | 0) * 7, 5 + r() * 2, 4);
        } else if (p.k === 'castle' || p.k === 'tower') {
          c.strokeRect(p.x - 6, p.y - 6, 12, 12);
          c.fillRect(p.x - 2.5, p.y - 2.5, 5, 5);
        } else if (p.k === 'temple') {
          c.strokeRect(p.x - 5, p.y - 3, 10, 8);
          P(c, [
            [p.x, p.y - 12],
            [p.x, p.y - 3],
          ]);
          c.stroke();
          P(c, [
            [p.x - 3.5, p.y - 9],
            [p.x + 3.5, p.y - 9],
          ]);
          c.stroke();
        } else {
          P(c, [
            [p.x - 6, p.y - 6],
            [p.x + 6, p.y + 6],
          ]);
          c.stroke();
          P(c, [
            [p.x + 6, p.y - 6],
            [p.x - 6, p.y + 6],
          ]);
          c.stroke();
        }
      });
      labels(v, c, {
        k: 0.6,
        city: { font: `700 21px ${f}`, fill: '#1a1613', halo: h, z: 11 },
        town: { font: `17px ${f}`, fill: '#1a1613', halo: h, z: 9 },
        sea: { font: `italic 29px "PT Serif",serif`, fill: '#2c7fb0' },
        land: { font: `italic 18px "PT Serif",serif`, fill: '#4b3a26', halo: h, hw: 4 },
        mount: { font: `italic 22px "PT Serif",serif`, fill: '#7a441f', halo: h, hw: 4 },
        wood: { font: `italic 18px "PT Serif",serif`, fill: '#2f6a30', halo: h, hw: 4 },
      });
      if (!v.show.decor) return;
      c.fillStyle = '#fff';
      for (const q of [
        [0, 0, MW, 24],
        [0, MH - 24, MW, 24],
        [0, 0, 24, MH],
        [MW - 24, 0, 24, MH],
      ])
        c.fillRect(...q);
      c.strokeStyle = '#25201c';
      c.lineWidth = 2;
      c.strokeRect(24, 24, MW - 48, MH - 48);
      for (let k = 1; k < 16; k++)
        for (const y of [13, MH - 11]) text(c, String.fromCharCode(1039 + k + (k > 9 ? 1 : 0)), k * 100 - 50, y, { font: `700 14px ${f}`, fill: '#3f4a86' });
      for (let k = 1; k <= 10; k++) for (const x of [12, MW - 12]) text(c, String(k), x, k * 100 - 50, { font: `700 14px ${f}`, fill: '#3f4a86' });
    },
  };
  /* 8. Тёмная: золото по чёрному */
  STYLES.dark = {
    name: 'Тёмное фэнтези',
    z: 30,
    warp: 14,
    pal: H(['#2b2a28', '#322e26', '#3a3124', '#22302a', '#30343a', '#4a5058', '#332724', '#35202c']),
    px(o) {
      if (o.h < 0) {
        const d = -o.sd;
        o.r = 11;
        o.g = 13;
        o.b = 19;
        mul(o, 1 + o.a2 * 0.5);
        mixc(o, 128, 92, 44, 0.34 * Math.exp(-d / 15));
        for (const [k, a] of [
          [13, 0.3],
          [27, 0.18],
          [43, 0.1],
        ]) {
          const q = Math.abs(d + o.a * 4 - k);
          if (q < 1.2) mixc(o, 196, 152, 82, a * (1.2 - q));
        }
      } else {
        o.r = o.br;
        o.g = o.bg;
        o.b = o.bb;
        mul(o, 0.92 + o.a * 0.3 + o.a2 * 0.16 + o.e * 0.09);
        mul(o, 1 + (clamp(o.sh, 0.4, 1.8) - 1) * 0.7);
        if (o.f > 0.05) mixc(o, 20, 26, 22, clamp(o.f) * 0.6);
        mul(o, 0.62 + 0.38 * ss(0, 34, o.sd));
      }
      const q = Math.abs(o.cd);
      if (q < 1.9) mixc(o, 214, 170, 96, clamp(1.9 - q) * 0.95);
      const ed = Math.min(o.x, o.y, MW - o.x, MH - o.y);
      if (ed < 160) mul(o, 0.45 + 0.55 * ss(0, 160, ed));
    },
    ink: {
      deep: '#050507',
      plot: ['#3a3222', '#2c3020', '#40331f'],
      riv: '#8aa6b4',
      halo: 'rgba(8,8,11,.9)',
      edge: '#c0453a',
      ink: '#c79f5f',
      lit: '#24221f',
      shade: 'rgba(6,6,9,.72)',
      hill: '#262421',
      hatch: 1,
      lw: 1.4,
      snow: 'rgba(222,214,196,.8)',
      lava: '#ff5a2a',
      smoke: 'rgba(170,140,110,.5)',
      wall: '#1b1917',
      roof: '#7d2a22',
      flag: '#a3352a',
      tree: [['#1d2620', '#222c24'], ['#19231f', '#1e2a25'], ['#1b2b22'], ['#222']],
      tsh: 'rgba(0,0,0,.4)',
      tuft: 'rgba(170,136,84,.45)',
    },
    over(v, c, w) {
      const K = v.K;
      w.rivers.forEach(r => river(c, r, v.wet('#4a6473'), 0.8, 'rgba(8,8,12,.8)'));
      w.roads.forEach(r => road(c, r, '#a3352a', 1.9, [8, 6]));
      under(v, c);
      v.tufts(50).forEach(t => t.b === 0 || tuft(c, t, K));
      const T = { ...K, ink: '#6f6a52' };
      const L = [...v.peaks().filter(m => v.inb(m.x, m.y)), ...v.trees(13), ...v.towns.map(p => ({ ...p, town: 1 }))].sort((a, b) => a.y - b.y);
      for (const g of L) g.town ? place(c, g, { ...K, ink: '#e6c07c' }, 1.05) : g.t ? tree(c, g, T) : g.big ? mountain(c, g, K) : hill(c, g, K);
      const f = '"Cormorant SC",Georgia,serif',
        h = 'rgba(8,8,11,.9)';
      labels(v, c, {
        city: { font: `700 27px ${f}`, fill: '#f4d694', halo: h, hw: 6, z: 12 },
        town: { font: `600 21px ${f}`, fill: '#e2c690', halo: h, z: 10 },
        sea: { font: `600 35px ${f}`, fill: 'rgba(170,140,90,.8)' },
        land: { font: `600 23px ${f}`, fill: '#d08a6c', halo: h },
        mount: { font: `700 27px ${f}`, fill: '#e9dcc0', halo: h, hw: 6 },
        wood: { font: `600 23px ${f}`, fill: '#a9b892', halo: h },
      });
      if (!v.show.decor) return;
      c.strokeStyle = '#8a6a38';
      c.lineWidth = 2;
      c.strokeRect(15, 15, MW - 30, MH - 30);
      c.lineWidth = 0.8;
      c.strokeRect(22, 22, MW - 44, MH - 44);
      for (const [x, y] of [
        [22, 22],
        [MW - 22, 22],
        [22, MH - 22],
        [MW - 22, MH - 22],
      ]) {
        c.fillStyle = '#0c0d12';
        P(
          c,
          [
            [x - 13, y],
            [x, y - 13],
            [x + 13, y],
            [x, y + 13],
          ],
          1,
        );
        c.fill();
        c.lineWidth = 1.6;
        c.stroke();
      }
      const S = spots(v);
      c.font = `700 40px ${f}`;
      const tw = c.measureText(plaque(w)).width,
        a =
          plaque(w) &&
          S(tw + 40, 76, [
            [1350, 80],
            [230, 90],
            [740, 910],
          ]);
      if (a) {
        text(c, plaque(w), a[0], a[1], { font: `700 40px ${f}`, fill: '#e9c582', halo: h, hw: 8 });
        c.strokeStyle = '#a3352a';
        c.lineWidth = 1.6;
        P(c, [
          [a[0] - tw / 2, a[1] + 27],
          [a[0] - 9, a[1] + 27],
        ]);
        c.stroke();
        P(c, [
          [a[0] + 9, a[1] + 27],
          [a[0] + tw / 2, a[1] + 27],
        ]);
        c.stroke();
        c.fillStyle = '#a3352a';
        P(
          c,
          [
            [a[0] - 5, a[1] + 27],
            [a[0], a[1] + 22],
            [a[0] + 5, a[1] + 27],
            [a[0], a[1] + 32],
          ],
          1,
        );
        c.fill();
      }
      const k = S(190, 190, [
        [1470, 860],
        [130, 860],
        [130, 500],
      ]);
      if (k) compass(c, k[0], k[1], 72, { ink: '#b48c4e', a: '#17161a', b: '#8f2f26', font: `700 21px ${f}`, lw: 1.1 });
      const m = S(150, 90, [
        [90, 480],
        [1500, 300],
        [800, 900],
      ]);
      if (m) serpent(c, m[0], m[1] + 26, 1.35, { ink: '#a98249', fill: '#14151b', lw: 1.4 });
      const e = S(230, 40, [
        [1400, 940],
        [800, 950],
      ]);
      if (e) scale(c, v, e[0], e[1] + 6, { ink: '#b48c4e', a: '#17161a', b: '#b48c4e', font: `600 17px ${f}` });
    },
  };
  /* 9. Старинная морская: линии ветров, раскрашенные границы */
  STYLES.old = {
    name: 'Старинная морская',
    z: 26,
    warp: 9,
    realms: 1,
    px(o) {
      const sea = o.h < 0;
      o.r = 240;
      o.g = 229;
      o.b = 202;
      if (sea) {
        const d = -o.sd;
        o.r = 233;
        o.g = 224;
        o.b = 200;
        if (d < 30 + o.a * 10) {
          const q = (o.y + o.a2 * 1.4) % 3.6;
          if (q < 1.15) mixc(o, 78, 92, 102, 0.62 * (1 - d / 40));
        }
      } else if (o.v.rk.length && (realmAt(o, o.x + o.a * 9, o.y + o.a2 * 9), o.ka > 0.3)) {
        const p = paint(o.v, c => soft(c, 0.2), OLDC)[o.k],
          e = Math.min(1, Math.exp(-o.sd / 11) + Math.exp(-o.bd * 7) * 0.95);
        mixc(o, p[0], p[1], p[2], 0.12 + 0.6 * e);
        if (o.bd < 0.05 && (o.x + o.y) % 9 < 5) mixc(o, 90, 50, 36, 0.75);
        mixw(o, 122, 144, 86, clamp(o.f) * 0.26);
      }
      mul(o, 0.97 + o.a2 * 0.05 + o.e * 0.022);
      const ed = Math.min(o.x, o.y, MW - o.x, MH - o.y);
      mixc(o, 160, 120, 70, 0.4 * Math.exp(-(ed + o.a * 20) / 34));
      const q = Math.abs(o.cd);
      if (q < 1.7) mixc(o, 52, 40, 32, clamp(1.8 - q));
    },
    ink: {
      deep: '#8d6f50',
      plot: ['#ead9a0', '#d3d5a0', '#e2c890'],
      riv: '#3f5a66',
      halo: 'rgba(243,233,207,.88)',
      edge: '#a3452c',
      ink: '#46352a',
      lit: '#efe2be',
      shade: 'rgba(110,120,70,.5)',
      hill: '#e6dcae',
      hatch: 1,
      lw: 1.25,
      smoke: '#7a6250',
      lava: '#c4553a',
      wall: '#f6edd4',
      roof: '#c4553a',
      flag: '#c4553a',
      tree: [['#a9b873'], ['#94a868'], ['#9fb56a'], ['#998']],
      tsh: 'rgba(70,84,40,.35)',
      tuft: 'rgba(70,52,38,.6)',
    },
    over(v, c, w) {
      const K = v.K,
        S = spots(v),
        k = S(200, 200, [
          [330, 560],
          [1480, 620],
          [130, 860],
          [1470, 860],
        ]) || [MW / 2, MH / 2],
        k2 = S(120, 120, [
          [1450, 200],
          [120, 120],
        ]) || [MW - 200, 140];
      c.lineWidth = 0.9;
      for (const [q, n] of [
        [k, 32],
        [k2, 16],
      ])
        for (let i = 0; i < n; i++) {
          const a = (i * TAU) / n;
          c.strokeStyle = i % 4 === 0 ? 'rgba(60,46,36,.42)' : i % 2 ? 'rgba(170,64,48,.3)' : 'rgba(58,110,74,.34)';
          P(c, [
            [q[0], q[1]],
            [q[0] + Math.cos(a) * 2200, q[1] + Math.sin(a) * 2200],
          ]);
          c.stroke();
        }
      w.rivers.forEach(r => river(c, r, v.wet('#8fa6a6'), 0.7, '#5b4a3c'));
      w.roads.forEach(r => road(c, r, '#6b4a38', 1.2, [2, 5]));
      ordered(v, c, K, 1, { towns: 1, step: 17, tk: 0.85, pk: 32 });
      const f = '"Old Standard TT",Georgia,serif',
        h = 'rgba(243,233,207,.88)';
      labels(v, c, {
        k: 0.85,
        city: { font: `700 24px ${f}`, fill: '#8c2a1e', halo: h, z: 11 },
        town: { font: `italic 20px ${f}`, fill: '#33251c', halo: h, z: 9 },
        sea: { font: `italic 40px ${f}`, fill: '#4b3b30' },
        land: { font: `italic 24px ${f}`, fill: '#5a3a28', halo: h },
        mount: { font: `italic 26px ${f}`, fill: '#46352a', halo: h },
        wood: { font: `italic 23px ${f}`, fill: '#4b5a2e', halo: h },
      });
      if (!v.show.decor) return;
      compass(c, k[0], k[1], 78, { ink: '#46352a', a: '#f6edd4', b: '#b8432f', font: `700 21px ${f}` });
      compass(c, k2[0], k2[1], 40, { ink: '#46352a', a: '#f6edd4', b: '#4c7f5c', few: 1 });
      frame(c, { ink: '#46352a' });
      c.font = `700 32px ${f}`;
      const tw = c.measureText(plaque(w)).width + 70,
        a =
          plaque(w) &&
          S(tw + 14, 86, [
            [1350, 86],
            [230, 90],
            [740, 910],
          ]);
      if (a) {
        c.fillStyle = '#f3e7c6';
        c.strokeStyle = '#46352a';
        c.lineWidth = 1.6;
        c.beginPath();
        c.ellipse(a[0], a[1], tw / 2 + 4, 42, 0, 0, TAU);
        c.fill();
        c.stroke();
        c.lineWidth = 0.8;
        c.beginPath();
        c.ellipse(a[0], a[1], tw / 2 - 3, 36, 0, 0, TAU);
        c.stroke();
        text(c, plaque(w), a[0], a[1], { font: `700 30px ${f}`, fill: '#8c2a1e' });
      }
      const p = S(110, 100, [
        [560, 900],
        [1500, 640],
        [100, 200],
      ]);
      if (p) ship(c, p[0], p[1] + 28, 1.35, { ink: '#46352a', fill: '#b98b55', sail: '#fbf4de', lw: 1.3 });
      const m = S(150, 90, [
        [90, 480],
        [1500, 300],
        [800, 900],
      ]);
      if (m) serpent(c, m[0], m[1] + 26, 1.25, { ink: '#46352a', fill: '#cfd3ae', lw: 1.3 });
      const e = S(230, 40, [
        [1400, 940],
        [800, 950],
      ]);
      if (e) scale(c, v, e[0], e[1] + 6, { ink: '#46352a', a: '#f6edd4', b: '#b8432f', font: `16px ${f}` });
    },
  };
  /* 10. Набросок карандашом: карта, которую рисует сам герой */
  STYLES.sketch = {
    name: 'Набросок героя',
    ink: {
      ink: '#454854',
      lw: 1.7,
      wall: '#f3f0e4',
      roof: '#b4483c',
      deep: 'rgba(69,72,84,.35)',
      plot: ['rgba(214,190,110,.4)', 'rgba(150,180,110,.35)', 'rgba(244,241,230,.5)'],
      riv: '#3f64a0',
      halo: 'rgba(244,241,230,.9)',
      edge: '#b4483c',
      hill: '#f3f0e4',
      lit: '#f3f0e4',
      shade: 'rgba(69,72,84,.16)',
      snow: 0,
      tree: [['#dfe8cf'], ['#cfe0cc'], ['#d6e8cc'], ['#454854']],
      flag: '#b4483c',
    },
    z: 20,
    warp: 5,
    px(o) {
      o.r = 244;
      o.g = 241;
      o.b = 230;
      mul(o, 1 + o.e * 0.012 + o.a2 * 0.018);
      const g = 26,
        u = o.x % g,
        v = o.y % g;
      if (u < 1.1 || v < 1.1) mixc(o, 150, 178, 206, 0.5);
      if (o.h < 0) {
        const d = -o.sd + o.a * 9;
        if (d < 24 && (o.x + o.y * 1.1 + o.a * 9) % 7 < 1.7) mixc(o, 74, 108, 160, 0.62 * (1 - d / 30));
      }
      const q = Math.abs(o.cd + o.e * 0.7);
      if (q < 2.2) mixc(o, 58, 60, 72, clamp(2.1 - q) * (0.72 + o.e * 0.4));
    },
    over(v, c, w) {
      const pen = '#454854',
        J = (x, k) => (hash(x * 10, k, 3) - 0.5) * 5;
      w.rivers.forEach(r => {
        river(c, r, v.wet('#5278b4'), 0.5);
      });
      w.roads.forEach(r => road(c, r, '#b4483c', 2.4, [2, 8]));
      under(v, c);
      c.strokeStyle = pen;
      const L = [...v.peaks(44).filter(m => v.inb(m.x, m.y) && (m.big || m.r % 2)), ...v.trees(25)].sort((a, b) => a.y - b.y);
      for (const m of L) {
        c.lineWidth = 1.7;
        c.strokeStyle = pen;
        c.fillStyle = '#f3f0e4';
        if (m.t) {
          c.beginPath();
          c.moveTo(m.x, m.y + 3);
          c.lineTo(m.x + J(m.x, 1) * 0.3, m.y - 6);
          c.stroke();
          c.strokeStyle = '#4f7a4c';
          c.beginPath();
          if (m.k === 1) {
            c.moveTo(m.x - 7, m.y - 3);
            c.lineTo(m.x + J(m.x, 2) * 0.4, m.y - 19);
            c.lineTo(m.x + 7, m.y - 3);
            c.lineTo(m.x - 6, m.y - 4);
          } else if (m.k === 3) {
            c.moveTo(m.x, m.y - 4);
            c.lineTo(m.x - 5, m.y - 12);
            c.moveTo(m.x, m.y - 5);
            c.lineTo(m.x + 6, m.y - 12);
          } else c.ellipse(m.x, m.y - 12, 6.5 + J(m.x, 4) * 0.3, 7, m.r, 0.2, TAU + 0.5);
          c.fill();
          c.stroke();
        } else {
          const s = m.s * (m.big ? 1 : 0.8),
            a = J(m.x, 5);
          c.lineWidth = m.big ? 2.2 : 1.6;
          c.beginPath();
          if (m.big) {
            c.moveTo(m.x - s * 0.6 + a, m.y + a * 0.5);
            c.lineTo(m.x + a, m.y - s * 0.92);
            c.lineTo(m.x + s * 0.62, m.y - a * 0.4);
          } else {
            c.moveTo(m.x - s, m.y);
            c.quadraticCurveTo(m.x, m.y - s * 1.5, m.x + s, m.y + a * 0.3);
          }
          c.fill();
          c.stroke();
          if (m.big) {
            c.lineWidth = 1.1;
            c.beginPath();
            for (let k = 1; k < 6; k++) {
              const t = k / 6;
              c.moveTo(m.x + a + s * 0.6 * t - 1, m.y - s * 0.92 * (1 - t) + 2);
              c.lineTo(m.x + a + s * 0.6 * t - s * 0.17, m.y - s * 0.92 * (1 - t) + s * 0.2);
            }
            c.stroke();
          }
          if (m.vol) {
            c.strokeStyle = '#c4472f';
            c.lineWidth = 2;
            c.beginPath();
            c.moveTo(m.x, m.y - s);
            c.lineTo(m.x - 8, m.y - s - 14);
            c.moveTo(m.x + 2, m.y - s);
            c.lineTo(m.x + 3, m.y - s - 19);
            c.moveTo(m.x + 4, m.y - s);
            c.lineTo(m.x + 14, m.y - s - 12);
            c.stroke();
          }
        }
      }
      v.towns.forEach(p => {
        c.lineWidth = 2.6;
        c.strokeStyle = '#b4483c';
        if ('dungeon ruins danger treasure'.includes(p.k)) {
          c.beginPath();
          c.moveTo(p.x - 8, p.y - 8);
          c.lineTo(p.x + 8, p.y + 7);
          c.moveTo(p.x + 8, p.y - 9);
          c.lineTo(p.x - 7, p.y + 8);
          c.stroke();
          return;
        }
        c.fillStyle = '#f3f0e4';
        c.strokeStyle = pen;
        c.lineWidth = 2;
        c.beginPath();
        c.rect(p.x - 8, p.y - 7, 16, 12);
        c.fill();
        c.stroke();
        P(c, [
          [p.x - 11, p.y - 6],
          [p.x + 1, p.y - 17],
          [p.x + 11, p.y - 7],
        ]);
        c.fill();
        c.stroke();
        if (p.cap) {
          c.strokeStyle = '#b4483c';
          c.beginPath();
          c.ellipse(p.x, p.y - 5, 22, 19, 0.2, 0.3, TAU + 0.6);
          c.stroke();
        }
      });
      const f = 'Caveat,"Comic Sans MS",cursive',
        h = 'rgba(244,241,230,.9)';
      labels(v, c, {
        k: 0.8,
        city: { font: `700 32px ${f}`, fill: '#2d3040', halo: h, z: 12 },
        town: { font: `700 26px ${f}`, fill: '#3a3d4c', halo: h, z: 11 },
        sea: { font: `700 39px ${f}`, fill: '#4a70ad' },
        land: { font: `700 28px ${f}`, fill: '#8a5a32', halo: h },
        mount: { font: `700 31px ${f}`, fill: '#454854', halo: h },
        wood: { font: `700 28px ${f}`, fill: '#3f6b3d', halo: h },
      });
      if (!v.show.decor) return;
      const S = spots(v),
        n = S(250, 60, [
          [1400, 900],
          [200, 900],
          [800, 900],
        ]);
      if (n) {
        c.save();
        c.translate(n[0], n[1]);
        c.rotate(-0.05);
        text(c, 'тут были мы!', 20, 0, { font: `700 34px ${f}`, fill: '#b4483c' });
        c.strokeStyle = '#b4483c';
        c.lineWidth = 2.4;
        c.beginPath();
        c.moveTo(-66, 0);
        c.quadraticCurveTo(-96, -4, -108, -24);
        c.moveTo(-108, -24);
        c.lineTo(-112, -12);
        c.moveTo(-108, -24);
        c.lineTo(-97, -19);
        c.stroke();
        c.restore();
      }
      const k = S(120, 130, [
        [1470, 860],
        [130, 860],
        [130, 500],
      ]);
      if (k) {
        c.strokeStyle = pen;
        c.lineWidth = 2.2;
        c.beginPath();
        c.moveTo(k[0], k[1] + 34);
        c.lineTo(k[0] + 1, k[1] - 30);
        c.moveTo(k[0] - 9, k[1] - 17);
        c.lineTo(k[0] + 1, k[1] - 31);
        c.lineTo(k[0] + 11, k[1] - 16);
        c.moveTo(k[0] - 30, k[1] + 2);
        c.lineTo(k[0] + 31, k[1]);
        c.stroke();
        text(c, 'С', k[0], k[1] - 46, { font: `700 32px ${f}`, fill: pen });
      }
    },
  };
  /* 11. Гексы: старая школа, каждый шаг на счету */
  const HX = 25,
    HC = H(['#a9cb7b', '#d6cf82', '#edd293', '#86a37c', '#c4c8b8', '#f1f5f7', '#b7a08b', '#93779a']);
  STYLES.hex = {
    name: 'Гексы',
    ink: {
      ink: '#2c2a22',
      lw: 1.5,
      wall: '#fffaf0',
      roof: '#c0452f',
      deep: '#5b4a3a',
      plot: ['#ead27a', '#bcd07c', '#dfc068'],
      riv: '#1f5f86',
      halo: 'rgba(255,250,232,.94)',
      edge: '#a3261c',
    },
    hexes(v) {
      const w = v.w,
        L = [],
        dx = HX * 1.5,
        dy = HX * Math.sqrt(3);
      for (let q = 0; q * dx < MW + HX; q++)
        for (let r = 0; r * dy < MH + dy; r++) {
          const x = q * dx,
            y = r * dy + (q % 2 ? dy / 2 : 0);
          let h = 0,
            f = 0,
            n = 0;
          const B = {},
            K = {};
          for (let a = -1; a <= 1; a++)
            for (let b = -1; b <= 1; b++) {
              const X = clamp(x + a * 11, 0, MW - 1),
                Y = clamp(y + b * 11, 0, MH - 1);
              h += w.h(X, Y);
              f += w.at(w.F, X, Y);
              const t = w.at(w.B, X, Y),
                k = w.at(w.K, X, Y);
              B[t] = (B[t] || 0) + 1;
              K[k] = (K[k] || 0) + 1;
              n++;
            }
          const top = o => +Object.keys(o).sort((a, b) => o[b] - o[a])[0];
          L.push({ x, y, q, r, h: h / n, f: f / n, b: top(B), k: top(K) });
        }
      return L;
    },
    custom(v, c) {
      const w = v.w;
      c.save();
      c.fillStyle = '#6fa9c4';
      c.fillRect(0, 0, MW, MH);
      c.lineJoin = 'round';
      const L = this.hexes(v),
        hx = (x, y, r) =>
          P(
            c,
            Array.from({ length: 6 }, (_, k) => [x + Math.cos((k * TAU) / 6) * r, y + Math.sin((k * TAU) / 6) * r]),
            1,
          ),
        K = {
          ink: '#2c2a22',
          lit: '#d8c8a6',
          shade: '#8a7760',
          hill: '#c8b27c',
          lw: 1.5,
          snow: '#fff',
          lava: '#f0592a',
          hatch: 0,
          tree: [['#5b9447'], ['#3a7352'], ['#2f8a4c'], ['#6b6053']],
        };
      for (const g of L) {
        const sea = g.h < 0,
          p = sea ? (g.h < -0.3 ? [88, 146, 178] : [126, 180, 204]) : g.h > 0.36 ? [201, 184, 154] : g.h > 0.19 ? [206, 192, 138] : HC[g.b];
        const m = 1 + (hash(g.q, g.r, 2) - 0.5) * 0.05;
        const sn = v.season === 'winter' && !sea ? 0.7 : 0;
        c.fillStyle = `rgb(${p.map((q, i) => ((q + ([240, 245, 250][i] - q) * sn) * m) | 0)})`;
        if (!sn && !sea && g.f > 0.35 && g.h < 0.36) c.fillStyle = ['#8fbb6b', '#7fa983', '#74b272', '#a49a88'][g.k];
        hx(g.x, g.y, HX);
        c.fill();
        c.strokeStyle = sea ? 'rgba(40,84,108,.34)' : 'rgba(48,44,30,.5)';
        c.lineWidth = 1.1;
        c.stroke();
      }
      c.lineCap = 'round';
      w.rivers.forEach(r => river(c, r, v.wet('#4f95ba'), 1.05));
      w.roads.forEach(r => road(c, r, '#8a4a2a', 2.6, [8, 5]));
      under(v, c);
      const near = g => v.towns.some(p => Math.hypot(p.x - g.x, p.y - g.y) < HX * 0.9);
      for (const g of L) {
        if (g.h < 0 || near(g)) continue;
        const { x, y } = g;
        if (g.h > 0.36) mountain(c, { x, y: y + 11, s: g.h > 0.62 ? 29 : 23, h: g.h > 0.62 ? 0.9 : 0.5, r: g.q * 31 + g.r }, K);
        else if (g.f > 0.35)
          for (const [a, b] of [
            [-9, -1],
            [7, -3],
            [-1, 11],
          ])
            tree(c, { x: x + a, y: y + b, k: g.k, r: 0.5 }, K, 1.05);
        else if (g.h > 0.19) {
          hill(c, { x: x - 6, y: y + 6, s: 11, r: 1 }, K);
          hill(c, { x: x + 7, y: y + 9, s: 10, r: 2 }, K);
        } else if (g.b === 3 || g.b === 2 || g.b === 6 || g.b === 7) {
          tuft(c, { x: x - 6, y: y - 1, b: g.b, r: 0 }, { ...K, lw: 2.2 });
          tuft(c, { x: x + 6, y: y + 9, b: g.b, r: 0 }, { ...K, lw: 2.2 });
        }
      }
      v.towns.forEach(p => {
        const g = L.reduce((a, b) => (Math.hypot(b.x - p.x, b.y - p.y) < Math.hypot(a.x - p.x, a.y - p.y) ? b : a));
        c.lineWidth = 3.4;
        c.strokeStyle = '#a3261c';
        hx(g.x, g.y, HX - 1.5);
        c.fillStyle = 'rgba(255,248,224,.85)';
        c.fill();
        c.stroke();
        place(c, { ...p, x: g.x, y: g.y + 8 }, { ink: '#2c2a22', lw: 1.5, wall: '#fffaf0', roof: '#c0452f', flag: '#c0452f' }, 0.92);
      });
      const f = 'Alegreya Sans,Arial,sans-serif';
      c.font = `700 9.5px ${f}`;
      c.textAlign = 'center';
      c.fillStyle = 'rgba(30,30,24,.62)';
      for (const g of L) if (g.h > 0 && !near(g)) c.fillText(String(g.q).padStart(2, '0') + String(g.r).padStart(2, '0'), g.x, g.y - HX * 0.62);
      const h = 'rgba(255,250,232,.94)';
      labels(v, c, {
        k: 1.05,
        city: { font: `700 24px ${f}`, fill: '#231f1a', halo: h, hw: 6, z: 12 },
        town: { font: `700 19px ${f}`, fill: '#231f1a', halo: h, z: 10 },
        sea: { font: `italic 700 33px ${f}`, fill: '#eaf6fb' },
        land: { font: `700 21px ${f}`, fill: '#7a4a1c', halo: h },
        mount: { font: `700 24px ${f}`, fill: '#4a3425', halo: h },
        wood: { font: `700 21px ${f}`, fill: '#24502a', halo: h },
      });
      if (v.show.decor) {
        const z = spots(v),
          e = z(300, 60, [
            [1400, 940],
            [200, 950],
          ]);
        if (e) {
          c.fillStyle = 'rgba(255,250,232,.92)';
          c.fillRect(e[0] - 145, e[1] - 28, 290, 56);
          hx(e[0] - 114, e[1], 20);
          c.fillStyle = '#a9cb7b';
          c.fill();
          c.strokeStyle = '#2c2a22';
          c.lineWidth = 1.6;
          c.stroke();
          text(c, `1 гекс = ${Math.round(((HX * Math.sqrt(3)) / MW) * w.miles)} миль`, e[0] + 18, e[1] + 1, { font: `700 22px ${f}`, fill: '#231f1a' });
        }
      }
      c.restore();
    },
  };
  /* 12. Пиксельная */
  const PX = 4,
    spr = (s, pal) => {
      const r = s.trim().split(/\s+/);
      const cv = document.createElement('canvas');
      cv.width = r[0].length;
      cv.height = r.length;
      const c = cv.getContext('2d');
      r.forEach((l, y) =>
        [...l].forEach((q, x) => {
          if (pal[q]) {
            c.fillStyle = pal[q];
            c.fillRect(x, y, 1, 1);
          }
        }),
      );
      return cv;
    };
  let SP = null;
  const sprites = () =>
    (SP ||= {
      t: [
        spr('..aaa.. .abbba. abbbbca abbbcca .abcca. ..ada.. ...d...', { a: '#1f4a2c', b: '#4f9a45', c: '#36763a', d: '#5a3d28' }),
        spr('...a... ..aba.. ..abc.. .abbca. .abcca. abbccca ...d...', { a: '#143a33', b: '#2f7a5a', c: '#205c48', d: '#4a3324' }),
        spr('.bb.bb. bcbbbcb b.cac.b ...a... ...a... ..aa... .......', { a: '#6b4a2c', b: '#37a34a', c: '#1f7a3c' }),
        spr('a..a..a .a.a.a. ..aaa.. ...a... ...a... ...a... .......', { a: '#5b4c46' }),
      ],
      m: spr(
        '........aa........ .......abba....... ......abwwba...... ......wwwwca...... .....abwwbcca..... .....abbbbcca..... ....abbbcbccca.... ...abbbbbcccca.... ...abbbcbbcccca... ..abbbbbbccccca... ..abbbbcbbccccca.. .abbbbbbbcccccca.. .abbbcbbbbccccccca abbbbbbbbccccccca.',
        { a: '#3a3038', b: '#b09a86', c: '#6f5e60', w: '#f6fbff' },
      ),
      h: spr('...aaaa... ..abbbba.. .abbbbcca. abbbbbccca', { a: '#5c6a36', b: '#b4b860', c: '#8a9348' }),
      v: spr(
        '.......rorr....... ......arooa....... ......aroora...... .....abbrbca...... .....abbbrcca..... ....abbbbccca..... ....abbrbcccca.... ...abbbbrccccca... ..abbbbbbcccccca.. .abbbbbbbccccccca. abbbbbbbbbccccccca',
        { a: '#2a2026', b: '#7a625c', c: '#4c3c40', r: '#ff5a2a', o: '#ffc64a' },
      ),
      c: spr('.....r........ ....rrr...r... ....www..rrr.. .rr.wkw..www.. rrrrwwwrrwkw.. .wwwwwwwwwwww. .wkwwkkwwkwkw. .wwwwkkwwwwww.', {
        r: '#d8452f',
        w: '#f3e6c8',
        k: '#4a2f2a',
      }),
      l: spr('..rr...... .rrrr.rr.. .wwwwrrrr. .wkw.wwww. .www.wkkw.', { r: '#d8452f', w: '#f3e6c8', k: '#4a2f2a' }),
      f: spr('w.w....w.w wwwrrr.www wkw.r..wkw wwwwwwwwww wwwwkkwwww wwwwkkwwww', { r: '#3f7fd8', w: '#c9cbd6', k: '#3a3a4a' }),
      x: spr('.wwwww. wkkwkkw wkkwkkw wwwkwww .wwwww. .wkwkw.', { w: '#f4f0e6', k: '#2a2430' }),
      y: spr('..r.. .rrr. .www. .wkw. .www. .wkw. .www.', { r: '#7a4fd0', w: '#d8d2dc', k: '#3a3446' }),
    });
  STYLES.pixel = {
    name: 'Пиксельная',
    net: ['#fff6dc', '#241c2c'],
    ink: {
      ink: '#2a2026',
      lw: 2,
      wall: '#f3e6c8',
      roof: '#d8452f',
      deep: '#2a2026',
      plot: ['#d8b04a'],
      riv: '#c9f0fb',
      halo: '#241c2c',
      edge: '#d8452f',
      hill: '#b4b860',
      lit: '#b09a86',
      shade: '#6f5e60',
      flag: '#3f7fd8',
    },
    custom(v, c) {
      const w = v.w,
        HC4 = (x, y) => v.hc[clamp(y, 0, GH - 1) * GW + clamp(x, 0, GW - 1)],
        W = MW / PX,
        Q = MH / PX,
        cv = (v.pc = Object.assign(document.createElement('canvas'), { width: W, height: Q })),
        g = cv.getContext('2d'),
        im = g.createImageData(W, Q),
        d = im.data,
        BA = [0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5],
        PB = [
          ['#7cc552', '#6ab546'],
          ['#d0c454', '#c0b248'],
          ['#f4d882', '#e8c66c'],
          ['#5f9a5c', '#4c8450'],
          ['#b4c0a4', '#a2b094'],
          ['#ffffff', '#e2eef8'],
          ['#a8887a', '#94766c'],
          ['#8a5f9a', '#744c86'],
        ].map(H),
        SEA = H(['#7fd8ea', '#4fb2dc', '#3a8fcb', '#2c70b2']);
      for (let y = 0; y < Q; y++)
        for (let x = 0; x < W; x++) {
          const X = x * PX + 2,
            Y = y * PX + 2,
            h = HC4(x, y),
            k = (y * W + x) * 4,
            di = BA[(y % 4) * 4 + (x % 4)] / 16;
          let p;
          if (h < 0) {
            const q = -v.bil(v.sd, X, Y);
            p = SEA[q < 7 ? 0 : clamp(Math.floor(q / 38 + di * 0.8), 1, 3)];
            if (q > 14 && hash((x / 5) | 0, y, 5) > 0.982) p = [150, 214, 238];
          } else {
            const b = PB[w.at(w.B, X, Y)],
              n = MAP.fbm(X / 42, Y / 42, 3, 201);
            p = b[n * 0.9 + 0.35 > di ? 0 : 1];
            if (v.season === 'winter' && di < 0.8) p = [236, 243, 250];
            else if (v.season === 'autumn' && di < 0.3 && w.at(w.B, X, Y) < 2) p = [214, 150, 66];
            if (h > 0.24) p = di < ss(0.2, 0.44, h) ? [184, 164, 128] : p;
            if (HC4(x, y + 1) < 0 || HC4(x + 1, y) < 0 || HC4(x - 1, y) < 0 || HC4(x, y - 1) < 0) p = [240, 218, 150];
          }
          d[k] = p[0];
          d[k + 1] = p[1];
          d[k + 2] = p[2];
          d[k + 3] = 255;
        }
      g.putImageData(im, 0, 0);
      const dots = (r, col, s, gap) => {
        if (!r.p) return;
        g.fillStyle = col;
        let k = 0;
        for (let i = 0; i < r.p.length - 1; i++) {
          const [a, b] = r.p[i],
            [e, f] = r.p[i + 1],
            n = Math.ceil(Math.hypot(e - a, f - b) / PX);
          for (let q = 0; q < n; q++, k++) if (!gap || k % 4 < gap) g.fillRect(Math.round(mix(a, e, q / n) / PX), Math.round(mix(b, f, q / n) / PX), s, s);
        }
      };
      w.rivers.forEach(r => dots(r, '#3f9fd8', r.w > 3.4 ? 2 : 1));
      w.roads.forEach(r => dots(r, '#a8703c', 1, 3));
      v.box = null;
      const Z = sprites(),
        L = [...v.peaks(40), ...v.trees(19)].sort((a, b) => a.y - b.y);
      for (const m of L) {
        const s = m.t ? Z.t[m.k] : m.vol ? Z.v : m.big ? Z.m : Z.h;
        g.drawImage(s, Math.round(m.x / PX - s.width / 2), Math.round(m.y / PX - s.height + 1));
      }
      v.towns.forEach(p => {
        const s = { city: Z.c, port: Z.c, village: Z.l, castle: Z.f, tower: Z.y, temple: Z.f, ruins: Z.x, dungeon: Z.x, danger: Z.x, camp: Z.l }[p.k] || Z.y;
        g.drawImage(s, Math.round(p.x / PX - s.width / 2), Math.round(p.y / PX - s.height + 3));
      });
      v.plots().forEach(q => {
        g.fillStyle = q.c > 0.5 ? '#d8b04a' : '#9a7a3e';
        g.fillRect((q.x / PX - 1) | 0, (q.y / PX - 1) | 0, 4, 2);
      });
      w.cuts.forEach(q => dots(q, '#3a2a2c', 2));
      c.imageSmoothingEnabled = false;
      c.drawImage(cv, 0, 0, MW, MH);
      c.imageSmoothingEnabled = true;
      c.save();
      MAP.crossings(w).forEach(q => ford(c, q, v.K));
      const f = '"Tiny5",monospace',
        h = '#241c2c';
      labels(v, c, {
        flat: 1,
        k: 1,
        city: { font: `32px ${f}`, fill: '#ffe27a', halo: h, hw: 7, z: 11 },
        town: { font: `24px ${f}`, fill: '#ffffff', halo: h, hw: 6, z: 9 },
        sea: { font: `40px ${f}`, fill: '#c9f0fb', halo: '#24538a', hw: 6 },
        land: { font: `24px ${f}`, fill: '#ffc48a', halo: h, hw: 6 },
        mount: { font: `32px ${f}`, fill: '#ffffff', halo: h, hw: 6 },
        wood: { font: `24px ${f}`, fill: '#c2f59a', halo: h, hw: 6 },
      });
      c.restore();
    },
  };
})();
