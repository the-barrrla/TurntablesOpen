/* Заставка «Храм в песках»: ночь в пустыне, дюны под Млечным Путём, между ними — два ряда тёмных обелисков.
   Приход: к обелиску подходит путник с фонарём цвета игрока, свет бежит по знакам на камне снизу вверх, загорается
   остриё. Все в сборе — земля дрожит, и из песка поднимается погребённый храм, на его стене складывается знак.
   Финал: лучи обелисков сходятся на вершине, и ровно за храмом встаёт солнце. Общая часть — static/ritual-paint.js. */
(function () {
  'use strict';
  const P = window.RitualPaint, K = window.SceneKit;
  if (!P) return;
  const {TAU, mix, cl, smooth, rng, rgba, tint, add, poly, fog, sky, glow, nebula, stars, star, grad, traveler, motes, wave} = K;
  const X = 800, LIT = 1150, RISE = 1700, APEX = 150, BASE = 706, HALF = 430, DEEP = 600, SAND = [255, 208, 140];

  P.intro('sands', {name: 'Храм в песках', label: 'Обелиски участников', art(n) {
    const rnd = rng(43 + n), rows = [Math.ceil(n / 2), Math.floor(n / 2)];
    // обелиски двумя рядами: ближние — у краёв, большие; дальние — к середине, меньше
    const stones = Array.from({length: n}, (_, i) => { const left = i % 2 === 0, many = rows[left ? 0 : 1], q = many > 1 ? (i >> 1) / (many - 1) : .35, e = Math.pow(q, .8); return {side: left ? -1 : 1, x: X + (left ? -1 : 1) * mix(566, 300, e), y: mix(806, 700, e), h: mix(330, 168, e), w: mix(25, 14, e), p: rnd() * TAU}; });
    const spots = stones.map(s => ({x: s.x, y: s.y - s.h})), near = stones.map((_, i) => i).sort((a, b) => stones[a].y - stones[b].y);
    const dune = [wave(12, .0042), wave(31, .0036), wave(58, .003)];
    const far = x => 700 - 34 * (.5 + .5 * dune[0](x)) - 26 * Math.exp(-Math.pow((x - X) / 420, 2)), mid = x => 752 - 30 * (.5 + .5 * dune[1](x)) + 26 * Math.exp(-Math.pow((x - X) / 300, 2)), front = x => 846 - 46 * (.5 + .5 * dune[2](x)) + 14 * Math.exp(-Math.pow((x - X) / 420, 2));
    const falls = Array.from({length: 26}, () => ({q: rnd(), side: rnd() < .5 ? -1 : 1, p: rnd(), v: .5 + rnd() * .7, w: 1.2 + rnd() * 3.4}));
    const dust = Array.from({length: 18}, (_, k) => ({x: X + (k / 17 - .5) * 1040 + (rnd() - .5) * 60, r: 90 + rnd() * 120, p: rnd() * TAU, d: rnd()}));
    const up = st => { const v = Math.max(...st.times); return v < 0 ? 0 : st.reduced ? smooth(v / 700) : cl(v / RISE) < 1 ? smooth(v / RISE) : 1; };
    const rumble = st => { if (st.reduced) return 0; const q = Math.max(...st.times) / RISE; return q <= 0 || q >= 1.1 ? 0 : 2.4 * Math.sin(Math.PI * Math.min(1, q / 1.1)) * Math.sin(st.ms / 24); };
    function sand(c, f, top, low, rim, a = 1) { const p = new Path2D(); p.moveTo(-10, 910); for (let x = -10; x <= 1610; x += 10) p.lineTo(x, f(x)); p.lineTo(1610, 910); p.closePath(); c.fillStyle = grad(c, 640, 900, top, low); c.fill(p); if (rim) { c.strokeStyle = rim; c.globalAlpha = a; c.lineWidth = 2; c.stroke(p); c.globalAlpha = 1; } return p; }

    function temple(c, st, q) {
      const y = DEEP * (1 - q), gold = st.gold, dawn = st.beat(4300, 6500), at = (x, h) => [X + x, BASE + y - h], H = BASE - APEX;
      c.save(); c.beginPath(); c.moveTo(-10, -10); c.lineTo(1610, -10); for (let x = 1610; x >= -10; x -= 10) c.lineTo(x, far(x) + 14); c.closePath(); c.clip();
      const steps = 9, edge = k => HALF * (1 - k / steps * .97), pts = []; for (let k = 0; k < steps; k++) { pts.push(at(-edge(k), H * k / steps), at(-edge(k) + 11, H * (k + 1) / steps)); } pts.push(at(-9, H), at(9, H)); for (let k = steps - 1; k >= 0; k--) pts.push(at(edge(k) - 11, H * (k + 1) / steps), at(edge(k), H * k / steps));
      const body = poly(pts), g = c.createLinearGradient(X - HALF, 0, X + HALF, 0); g.addColorStop(0, '#2a2146'); g.addColorStop(.42, '#17122e'); g.addColorStop(.58, '#0d0a20'); g.addColorStop(1, '#1c1538'); c.fillStyle = g; c.fill(body);
      c.save(); c.clip(body); c.strokeStyle = 'rgba(190,176,240,.16)'; c.lineWidth = 1.6; for (let k = 1; k < steps; k++) { c.beginPath(); c.moveTo(...at(-edge(k - 1), H * k / steps)); c.lineTo(...at(edge(k - 1), H * k / steps)); c.stroke(); }
      // лестница к двери и дверь
      c.fillStyle = 'rgba(5,4,16,.5)'; c.fill(poly([at(-34, 0), at(34, 0), at(24, 92), at(-24, 92)])); c.strokeStyle = 'rgba(190,176,240,.2)'; for (let k = 0; k < 8; k++) { c.beginPath(); c.moveTo(...at(-34 + k, k * 11)); c.lineTo(...at(34 - k, k * 11)); c.stroke(); }
      const [dx, dy] = at(0, 92); glow(c, dx, dy - 22, 120, SAND, .75 * q * (.4 + .6 * st.all)); c.fillStyle = `rgba(255,214,150,${.35 + .6 * st.all})`; c.fill(poly([[dx - 13, dy], [dx + 13, dy], [dx + 10, dy - 40], [dx - 10, dy - 40]]));
      c.restore();
      c.strokeStyle = `rgba(${mix(206, 255, dawn) | 0},${mix(194, 214, dawn) | 0},${mix(250, 150, dawn) | 0},${.62 + .3 * dawn})`; c.lineWidth = 2 + dawn * 1.6; c.stroke(body);
      // песок стекает со ступеней, пока храм встаёт
      if (!st.reduced && q > 0) { const k = 1 - smooth((Math.max(...st.times) - RISE) / 1700); if (k > 0) add(c, () => { for (const f of falls) { const h = f.q * .92, [x, y0] = at(f.side * edge(h * steps) * (.2 + .78 * f.p), H * h), l = 60 + 90 * f.v, s = (st.t * f.v + f.p) % 1, lg = c.createLinearGradient(0, y0, 0, y0 + l); lg.addColorStop(0, 'rgba(255,210,146,0)'); lg.addColorStop(s * .8 + .1, `rgba(255,210,146,${.6 * k})`); lg.addColorStop(1, 'rgba(255,210,146,0)'); c.fillStyle = lg; c.fillRect(x, y0, f.w, l); } }); }
      // остриё
      const [ax, ay] = at(0, H + 2); c.fillStyle = '#ffd890'; c.fill(poly([[ax - 11, ay + 4], [ax, ay - 24], [ax + 11, ay + 4]])); glow(c, ax, ay - 10, 60 + 130 * gold, SAND, (.5 + .5 * gold) * q);
      c.restore(); return {ax, ay: ay - 12};
    }

    return {
      sign: {x: X, y: 478, k: .5}, spots, names: P.columns(spots, 652, 250, 660), litAt: LIT, lead: RISE, title: 846, vig: .5,
      back(c) {
        sky(c, [[0, '#050a22'], [.45, '#152457'], [.78, '#5a4584'], [1, '#d48a7a']], 712); stars(c, 520, 620, 17);
        // Млечный Путь столбом над серединой
        nebula(c, [96, 108, 210], .3, 5, 800, 250, 1100, 560, -1.2); nebula(c, [190, 120, 170], .17, 9, 860, 330, 900, 420, -1.2); { const r = rng(88); add(c, () => { for (let k = 0; k < 620; k++) { const q = r(), w = (r() + r() + r() - 1.5) * 150, y = -20 + q * 640, x = 690 + q * 210 + w; c.fillStyle = `rgba(225,228,255,${.2 + r() * .5})`; c.beginPath(); c.arc(x, y, .4 + r() * .9, 0, TAU); c.fill(); } }); }
        glow(c, X, 712, 900, [255, 170, 130], .42, 190);
        // дальние дюны и скалы на краю земли
        c.fillStyle = '#6a4a80'; c.fill(poly([[0, 720], [0, 668], [60, 660], [84, 624], [172, 620], [196, 664], [300, 676], [420, 720]])); c.fill(poly([[1600, 720], [1600, 652], [1540, 648], [1516, 606], [1450, 604], [1432, 640], [1390, 642], [1360, 676], [1220, 720]])); fog(c, 690, 90, [230, 160, 160], .5, 6);
      },
      live(c, t, st) {
        const q = up(st), dawn = st.beat(4200, 6500), o = rumble(st); c.save(); c.translate(o, o * .4);
        if (dawn > 0) {
          // солнце ровно за храмом: диск, лучи, небо теплеет
          const y = mix(560, 250, dawn); glow(c, X, y, 1100, [255, 176, 96], .8 * dawn, 760); add(c, () => { c.save(); c.translate(X, y); c.rotate(st.reduced ? 0 : st.t * .04); for (let k = 0; k < 24; k++) { c.rotate(TAU / 24); const g = c.createLinearGradient(0, 0, 0, -760); g.addColorStop(.2, `rgba(255,214,140,${.26 * dawn})`); g.addColorStop(1, 'rgba(255,214,140,0)'); c.fillStyle = g; c.fill(poly([[-10, 0], [10, 0], [k % 2 ? 46 : 26, -760], [k % 2 ? -46 : -26, -760]])); } c.restore(); });
          const g = c.createRadialGradient(X, y, 20, X, y, 214); g.addColorStop(0, `rgba(255,250,226,${dawn})`); g.addColorStop(.9, `rgba(255,222,150,${dawn})`); g.addColorStop(1, 'rgba(255,200,120,0)'); c.fillStyle = g; c.beginPath(); c.arc(X, y, 214, 0, TAU); c.fill();
        }
        // холмик, под которым спит храм, чуть светится перед подъёмом
        const got = st.on.reduce((m, v) => m + v, 0) / n; glow(c, X, 690, 420, SAND, .1 + .3 * got * (1 - q) + .2 * q, 60);
        let top = null; if (q > 0) top = temple(c, st, q);
        sand(c, far, '#5b3f74', '#2a1c46', 'rgba(255,196,160,.55)');
        if (!st.reduced && q > 0 && Math.max(...st.times) < RISE + 2600) { const k = Math.sin(Math.PI * cl(Math.max(...st.times) / (RISE + 2600))); dust.forEach(d => { const y = far(d.x) - 20 - 90 * k * d.d; c.globalAlpha = .62 * k; c.drawImage(K.mist([214, 168, 156]), d.x - d.r * 1.8 + 30 * Math.sin(t * .8 + d.p), y - d.r * .7, d.r * 3.6, d.r * 1.5); }); c.globalAlpha = 1; }
        sand(c, mid, '#3b2858', '#170f2e', 'rgba(230,176,170,.42)');
        // обелиски — дальние раньше
        for (const i of near) {
          const s = stones[i], h = st.hue(i), k = st.on[i], a = st.ages[i], f = st.flash[i], dim = 1 - .4 * st.left[i], run = a < 0 ? 0 : st.reduced ? k : smooth((a - 420) / (LIT - 420)), y0 = s.y, y1 = s.y - s.h, w = s.w;
          if (k > 0) { glow(c, s.x, y1, 130 + 170 * f, h, (.7 + .3 * f) * k * dim); glow(c, s.x, y0 + 6, 150, h, .5 * k * dim, 26); }
          const body = poly([[s.x - w, y0 + 14], [s.x - w * .66, y1 + w * 1.4], [s.x, y1 - w * .3], [s.x + w * .66, y1 + w * 1.4], [s.x + w, y0 + 14]]), g = c.createLinearGradient(s.x - w, 0, s.x + w, 0); g.addColorStop(0, s.side < 0 ? '#120c28' : '#33264f'); g.addColorStop(1, s.side < 0 ? '#33264f' : '#120c28'); c.fillStyle = g; c.fill(body); c.strokeStyle = 'rgba(214,196,250,.45)'; c.lineWidth = 1.5; c.stroke(body);
          // знаки на камне: свет бежит снизу вверх
          const many = 7, r = rng(i * 13 + 5); c.lineCap = 'round'; for (let m = 0; m < many; m++) { const v = (m + .5) / many, y = mix(y0 - s.h * .06, y1 + w * 2.4, v), z = w * mix(.5, .34, v), lit = cl((run * 1.15 - v) * 7), glyph = () => { c.beginPath(); const q0 = r() * 4 | 0; if (q0 === 0) { c.arc(s.x, y, z * .7, 0, TAU); } else if (q0 === 1) { c.moveTo(s.x - z, y); c.lineTo(s.x, y - z); c.lineTo(s.x + z, y); } else if (q0 === 2) { c.moveTo(s.x - z, y - z * .5); c.lineTo(s.x + z, y - z * .5); c.moveTo(s.x, y - z * .5); c.lineTo(s.x, y + z * .8); } else { c.moveTo(s.x - z, y); c.quadraticCurveTo(s.x - z * .5, y - z, s.x, y); c.quadraticCurveTo(s.x + z * .5, y + z, s.x + z, y); } }; glyph(); c.strokeStyle = lit > 0 ? rgba(tint(h, .55), .3 + .7 * lit) : 'rgba(214,196,250,.2)'; c.lineWidth = Math.max(1.6, w * .13); c.stroke(); if (lit > 0) glow(c, s.x, y, w * 1.7, h, .55 * lit * dim); }
          if (k > 0) star(c, s.x, y1, 4 + 7 * f + w * .06, tint(h, .3), k * dim);
          // путник с фонарём
          if (a >= 0) { const go = st.reduced ? k : smooth(a / 900), z = s.h / 330, x = s.x + s.side * mix(210, 46, go) * z, y = s.y + 16 * z, v = smooth(a / 300); c.save(); c.globalAlpha = v; traveler(c, x, y + (go < 1 && !st.reduced ? Math.abs(Math.sin(a / 110)) * -3 : 0), .86 * z + .12, {col: '#0a0618', staff: 0, flip: s.side > 0, rim: rgba(tint(h, .4), .8)}); const lx = x - s.side * 26 * z, ly = y - 46 * z; glow(c, lx, ly, 80 * z + 20, h, .85); glow(c, lx, y + 2, 90 * z, h, .5, 14); c.fillStyle = rgba(tint(h, .8)); c.beginPath(); c.arc(lx, ly, 4 * z + 1, 0, TAU); c.fill(); c.restore(); }
        }
        // финал: лучи обелисков сходятся на вершине
        const beam = st.beat(2900, 3700) * (1 - .6 * dawn); if (beam > 0 && top) { stones.forEach((s, i) => { const x0 = s.x, y0 = s.y - s.h, e = cl(beam * 1.2), x1 = mix(x0, top.ax, e), y1 = mix(y0, top.ay, e), h = st.hue(i); add(c, () => { for (const [w, al] of [[14, .12], [5, .34], [1.8, .95]]) { c.strokeStyle = rgba(tint(h, .35), al * beam); c.lineWidth = w; c.lineCap = 'round'; c.beginPath(); c.moveTo(x0, y0); c.lineTo(x1, y1); c.stroke(); } }); }); star(c, top.ax, top.ay, 9 * beam, [255, 226, 160], beam); }
        c.restore();
      },
      front(c, t, st) {
        const dawn = st.beat(4200, 6500); sand(c, front, '#1c1236', '#090516', dawn > .02 ? 'rgba(255,206,140,1)' : 'rgba(210,164,190,.5)', dawn > .02 ? .5 + .5 * dawn : 1);
        // рябь ветра на ближней дюне и летящие песчинки
        c.strokeStyle = 'rgba(214,170,196,.1)'; c.lineWidth = 1.4; for (let k = 1; k < 5; k++) { c.beginPath(); for (let x = -10; x <= 1610; x += 20) { const y = front(x) + k * 13 + 3 * Math.sin(x * .02 + k * 2); x < 0 ? c.moveTo(x, y) : c.lineTo(x, y); } c.stroke(); }
        if (!st.reduced) add(c, () => { for (let k = 0; k < 40; k++) { const v = 90 + (k * 53 % 110), x = ((k * 211 + t * v) % 1760) - 80, y = 690 + (k * 97 % 170) + 8 * Math.sin(t * 1.3 + k); c.fillStyle = `rgba(255,214,160,${.12 + (k % 5) * .06})`; c.fillRect(x, y, 10 + k % 4 * 7, 1.3); } });
        motes(c, 24, 21, [255, 214, 160], .5, t, [200, 420, 1200, 380], 12);
      },
      // звук: шаги по песку, камень поёт; все — гул, храм встаёт; финал — аккорд рассвета
      arrive(cue) { for (let k = 0; k < 4; k++) cue(40 + k * 220, v => v.noise(v.ctx.currentTime, .13, .022, 'bandpass', 2600, 1500, .25, 1.2)); cue(420, v => { v.ping(220, v.ctx.currentTime, .016, 1.2, .9); v.ping(330, v.ctx.currentTime + .24, .014, 1.2, .9); }); },
      lit(v) { v.boom(.01, .08); v.ping(440, v.ctx.currentTime, .026, 1.8, .9); },
      whole(cue) { cue(0, v => { const now = v.ctx.currentTime; v.noise(now, 2.4, .085, 'lowpass', 130, 300, .5); v.noise(now + .3, 2.6, .02, 'bandpass', 3200, 1800, .4, .9); v.boom(.1, .12); v.boom(1.6, .16); }); },
      finale(cue) { cue(2900, v => { const now = v.ctx.currentTime; v.noise(now, 1.1, .016, 'bandpass', 700, 3000, .7, 2); }); cue(P.F.trace, v => { const now = v.ctx.currentTime; [294, 370, 440, 587, 740].forEach((f, k) => v.ping(f, now + k * .16, .03, 3, 1)); v.boom(0, .08); }); }
    };
  }});
})();
