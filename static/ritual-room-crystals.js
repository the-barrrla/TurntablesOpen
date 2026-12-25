/* Комната «Кристаллы»: подземное озеро, у каждого растёт свой камень — друза, обелиск, веер, парящий самоцвет, врата,
   орган, звезда, скрещённые клинья. С шагами он прибавляет граней и разгорается изнутри, вокруг встают осколки. Готов —
   грани раскладывают свет в радугу, над камнем знак кампании. Бой — по граням бегут молнии, добыча — золотые прожилки,
   отдых — мягкое дыхание света. Готовы все — лучи сходятся в общий знак. */
(function () {
  'use strict';
  const P = window.RitualPaint, K = window.SceneKit;
  if (!P || !K) return;
  const {TAU, mix, cl, smooth, rng, rgba, tint, add, curve, poly, fog, sky, glow, nebula, star, ridge, reflect, glints, motes} = K;
  const GOLD = [255, 214, 140], BASE = 606, WATER = 630, SPECTRUM = [[255, 90, 100], [255, 170, 80], [255, 236, 120], [110, 240, 150], [100, 180, 255], [180, 120, 255]];
  const blend = (a, b, v) => a.map((q, j) => mix(q, b[j], v));

  /* Кристалл-призма: основание в (0, 0), растёт вверх. h — цвет, u — второй цвет, on — свет внутри 0…1, a — плотность, v — случайность. */
  function prism(c, len, w, h, u, on, a, v) {
    if (len < 3) return;
    const cap = Math.min(len * .6, w * (1.5 + v * .6)), L = -len + cap, M = -len + cap * .66, N = -len + cap * .8, E = -len + cap * 1.16, tip = [w * (.1 - v * .3), -len], p = -w * .36, q = w * .44;
    const face = (pts, top, low) => { const g = c.createLinearGradient(0, -len, 0, 0); g.addColorStop(0, top); g.addColorStop(1, low); c.fillStyle = g; c.fill(poly(pts)); };
    face([[-w, 0], [-w, L], [p, M], [p, 0]], rgba(tint(blend(h, u, .5), .16 + .2 * on), a), rgba(tint(h, -.62 + .3 * on), a));
    face([[p, 0], [p, M], [q, N], [q, 0]], rgba(tint(blend(h, u, .2), -.02 + .36 * on), a), rgba(tint(h, -.74 + .56 * on), a));
    face([[q, 0], [q, N], [w, E], [w, 0]], rgba(tint(u, -.36 + .22 * on), a), rgba(tint(h, -.86 + .22 * on), a));
    c.fillStyle = rgba(tint(h, .78), a); c.fill(poly([[-w, L], tip, [p, M]])); c.fillStyle = rgba(tint(blend(h, u, .3), .42 + .3 * on), a); c.fill(poly([[p, M], tip, [q, N]])); c.fillStyle = rgba(tint(u, .02), a); c.fill(poly([[q, N], tip, [w, E]]));
    // внутри: преломлённая дальняя грань, трещинка, блик
    c.save(); c.clip(poly([[-w, 0], [-w, L], tip, [w, E], [w, 0]])); c.fillStyle = rgba(tint(u, .5), .2 * a); c.fill(poly([[-w, -len * .2], [w, -len * (.42 + v * .2)], [w, -len * (.54 + v * .2)], [-w, -len * .36]])); c.fillStyle = rgba(tint(h, .8), .16 * a); c.fill(poly([[-w, -len * .62], [w, -len * .5], [w, -len * .46], [-w, -len * .54]]));
    if (on > .02) { const g = c.createLinearGradient(0, 0, 0, -len); g.addColorStop(0, rgba(tint(h, .4), .6 * on * a)); g.addColorStop(.45, rgba(u, .16 * on * a)); g.addColorStop(1, rgba(tint(h, .5), .24 * on * a)); c.globalCompositeOperation = 'lighter'; c.fillStyle = g; c.fillRect(p, -len, q - p, len); } c.restore();
    c.strokeStyle = rgba(tint(h, .85), .75 * a); c.lineWidth = 1.2; c.stroke(poly([[-w, 0], [-w, L], tip, [w, E], [w, 0]])); c.lineWidth = .8; c.beginPath(); c.moveTo(p, 0); c.lineTo(p, M); c.lineTo(...tip); c.moveTo(q, 0); c.lineTo(q, N); c.lineTo(...tip); c.moveTo(-w, L); c.lineTo(p, M); c.lineTo(q, N); c.lineTo(w, E); c.stroke();
    c.fillStyle = `rgba(255,255,255,${.6 * a})`; c.fillRect(-w * .8, L + cap * .2, Math.max(1, w * .1), Math.max(0, (len - cap) * .5));
  }
  /* Самоцвет: восьмигранник с огранкой, центр в (0, 0). turn — поворот, грани переливаются. */
  function gem(c, s, h, u, on, turn) {
    const m = 6, X = j => Math.cos(turn + j / m * TAU) * s * .74, Z = j => Math.sin(turn + j / m * TAU), y = j => Z(j) * s * .17, faces = [];
    for (let j = 0; j < m; j++) { const z = (Z(j) + Z(j + 1)) / 2, l = Math.cos(turn + (j + .5) / m * TAU + 2.3); for (const d of [-1, 1]) faces.push({z, p: [[X(j), y(j)], [X(j + 1), y(j + 1)], [0, d * s * 1.24]], v: .5 + .5 * l + (d < 0 ? .22 : -.16)}); }
    faces.sort((a, b) => a.z - b.z).forEach(f => { const front = f.z > 0; c.fillStyle = rgba(tint(blend(h, u, cl(1 - f.v)), -.5 + f.v * 1.1 + .15 * on), front ? .8 : .95); c.fill(poly(f.p)); c.strokeStyle = rgba(tint(h, .85), front ? .8 : .3); c.lineWidth = 1.1; c.stroke(poly(f.p)); });
    glow(c, 0, 0, s * 1.1, tint(h, .6), .55 * on);
  }

  /* Восемь пород: призмы [x, y, наклон, длина, полуширина] в порядке роста; gem — парящий самоцвет, orb — огонь между камнями. */
  const FORMS = [
    {rods: [[0, 0, .02, 226, 23], [-28, 0, -.28, 170, 18], [30, 0, .3, 176, 18], [-52, 0, -.6, 122, 14], [54, 0, .62, 126, 14], [-13, 0, -.12, 200, 15], [15, 0, .15, 148, 13], [-40, 0, -.44, 88, 10], [42, 0, .47, 92, 10]]},
    {rods: [[0, 0, 0, 250, 34], [36, 0, .13, 116, 16], [-34, 0, -.12, 98, 15], [-54, 0, -.34, 74, 12], [56, 0, .36, 80, 12], [-20, 0, -.05, 138, 13], [20, 0, .07, 156, 13], [-72, 0, -.6, 46, 9], [72, 0, .58, 48, 9]]},
    {rods: [0, -1, 1, -2, 2, -3, 3, -4, 4].map(j => [j * 7, 0, j * .27, 206 - Math.abs(j) * 15 - (j % 2 ? 18 : 0), 15 - Math.abs(j)])},
    {gem: [0, -156, 50], rods: [[0, 0, 0, 58, 15], [-28, 0, -.3, 84, 13], [28, 0, .3, 88, 13], [-52, 0, -.5, 104, 13], [52, 0, .5, 108, 13], [-14, 0, -.14, 52, 10], [16, 0, .16, 50, 10]]},
    {orb: [0, -118], rods: [[-62, 0, .1, 176, 18], [62, 0, -.1, 184, 18], [-44, 0, .24, 218, 14], [44, 0, -.24, 222, 14], [-80, 0, -.12, 108, 13], [80, 0, .12, 112, 13], [-24, 0, .1, 50, 9], [24, 0, -.1, 54, 9]]},
    {rods: [[12, 0, 0, 230, 17], [-12, 0, 0, 188, 16], [36, 0, .02, 176, 16], [-36, 0, -.02, 142, 15], [60, 0, .05, 124, 14], [-60, 0, -.05, 98, 13], [0, 0, 0, 116, 13], [26, 0, 0, 84, 12], [-26, 0, 0, 70, 11]]},
    {star: 1, orb: [0, -140], rods: [[0, 0, 0, 62, 17], [-24, 0, -.3, 44, 12], [24, 0, .3, 46, 12], ...Array.from({length: 11}, (_, j) => [0, -140, (j * 4 % 11) / 11 * TAU + .2, j % 2 ? 62 : 90, j % 2 ? 9 : 11])]},
    {rods: [[-50, 0, .32, 236, 19], [50, 0, -.32, 230, 19], [0, 0, 0, 132, 17], [-70, 0, -.2, 96, 13], [70, 0, .2, 100, 13], [-24, 0, -.1, 92, 12], [24, 0, .1, 96, 12], [-46, 0, -.36, 60, 10], [46, 0, .36, 62, 10]]}
  ];

  P.room('crystals', {name: 'Кристаллы', art(n) {
    const pitch = Math.min(244, 1490 / n), k = Math.min(1.12, pitch / 206), rand = rng(4417);
    const xs = Array.from({length: n}, (_, i) => 800 + (i - (n - 1) / 2) * pitch);
    const stones = xs.map((_, i) => {
      const r = rng(i * 13 + 1), f = FORMS[i % 8], rods = f.rods.map((q, j) => ({x: q[0], y: q[1], a: q[2], len: q[3], w: q[4], j, v: r()}));
      return {f, rods, order: rods.slice().sort((a, b) => b.len - a.len), two: K.HUES[[4, 5, 5, 0, 1, 4][i % 6]], small: Array.from({length: 15}, () => { const x = (r() * 2 - 1) * 96; return {x, a: x / 96 * .7 + (r() - .5) * .4, len: 12 + r() * 26, w: 3.4 + r() * 4, v: r(), at: r()}; }), shards: Array.from({length: 9}, () => ({a: r() * TAU, d: 84 + r() * 30, y: -60 - r() * 150, s: 5 + r() * 7, v: .16 + r() * .16, t: r() * TAU})), p: r() * TAU};
    });
    const bolts = Array.from({length: 24}, () => rand()), dust = Array.from({length: 30}, () => ({d: rand(), s: .7 + rand() * .8, b: rand() * 2 - 1}));

    return {
      vig: .46, iconSize: 34 * Math.max(.82, Math.min(1, pitch / 210)),
      seats: xs.map(x => ({x, y: 676, w: pitch - 22})),
      anchor: i => ({x: xs[i], y: BASE - 100 * k}),
      icon: (i, st) => ({x: xs[i], y: BASE - 296 * k + 3 * Math.sin(st.t * .7 + i)}),
      back(c) {
        sky(c, [[0, '#050b1a'], [.5, '#0f2a49'], [1, '#2f7c96']], WATER); nebula(c, [70, 150, 220], .55, 8, 800, 330, 1800, 620, .1); nebula(c, [150, 90, 220], .34, 19, 360, 260, 1100, 480, -.2); nebula(c, [60, 210, 190], .26, 29, 1290, 350, 1000, 460, .2);
        const r = rng(12), group = (x, y, m, len, h, u, on, a, down) => { for (let j = 0; j < m; j++) { const q = (j - (m - 1) / 2) / m; c.save(); c.translate(x + q * len * .9, y); c.rotate((down ? Math.PI : 0) + (down ? -1 : 1) * q * 1.5 + (r() - .5) * .2); prism(c, len * (1.1 - Math.abs(q) * 1.1) * (.7 + r() * .5), len * (.07 + r() * .05), h, u, on, a, r()); c.restore(); } };
        // дальние исполины в дымке
        c.save(); c.globalAlpha = .5; for (const [x, l, a] of [[90, 420, .1], [250, 300, -.12], [520, 360, .16], [760, 250, -.08], [1010, 330, .12], [1240, 400, -.14], [1470, 460, .06]]) { c.save(); c.translate(x, 620); c.rotate(a); prism(c, l, l * .12, [70, 130, 190], [110, 90, 200], .3, 1, r()); c.restore(); } c.restore(); fog(c, 480, 380, [90, 160, 210], .55, 16);
        // лучи сверху
        add(c, () => { for (const [x, w, d, a] of [[330, 40, 150, .2], [700, 60, 60, .26], [1090, 44, -90, .22], [1360, 30, -170, .16]]) for (const q of [1, .66, .36]) { const g = c.createLinearGradient(0, 0, 0, 640); g.addColorStop(0, `rgba(180,232,255,${a * .55})`); g.addColorStop(1, 'rgba(180,232,255,0)'); c.fillStyle = g; c.fill(poly([[x - w * q, 0], [x + w * q, 0], [x + d + w * 3.2 * q, 640], [x + d - w * 3.2 * q, 640]])); } });
        // свод: камень и висячие друзы
        for (const [col, m, h0, h1] of [['#0b1f38', 18, 50, 150], ['#050f1f', 22, 20, 100]]) { c.fillStyle = col; for (let j = 0; j < m; j++) { const x = r() * 1640 - 20, h = h0 + r() * h1, w = 26 + r() * 40; c.fill(poly([[x - w, -10], [x - w * .3, h * .5], [x, h], [x + w * .34, h * .42], [x + w, -10]])); } }
        for (const [x, l, i] of [[70, 170, 1], [250, 104, 4], [470, 80, 5], [1090, 84, 2], [1320, 118, 4], [1530, 176, 5]]) { glow(c, x, 20, l * 1.5, K.HUES[i], .3); group(x, -8, 7, l, K.HUES[i].map(v => v * .62), K.HUES[[4, 5, 5, 0, 1, 4][i]].map(v => v * .55), .12, 1, true); }
        fog(c, 596, 90, [120, 200, 230], .5, 6); ridge(c, 0, 0, 1, '#06131f', {fn: x => 602 + 6 * Math.sin(x * .013) + 3 * Math.sin(x * .05)});
        for (let j = 0; j < 20; j++) group(j * 84 + r() * 40, 610, 3 + r() * 3 | 0, 14 + r() * 24, [80, 150, 190], [120, 110, 210], .3, .9);
      },
      live(c, t, st) {
        const all = st.away(500, 3000); if (all > 0) glow(c, 800, 84, 620, [230, 236, 255], .6 * all, 330);
        for (let i = 0; i < n; i++) this.rays(c, t, st, i); for (let i = 0; i < n; i++) this.stone(c, t, st, i);
        reflect(c, WATER, {t, a: .8, dark: [4, 13, 26], wob: st.reduced ? 0 : 8}); for (let i = 0; i < n; i++) glints(c, xs[i], 742, 890, 190 * k, tint(st.hue(i), .5), .5 * st.level(i) * st.lit(i) + .3 * st.ready(i), 40 + i, st.reduced ? 0 : t, 34);
        const g = c.createLinearGradient(0, WATER, 0, 900); g.addColorStop(0, 'rgba(3,10,22,0)'); g.addColorStop(.3, 'rgba(3,10,22,.42)'); g.addColorStop(1, 'rgba(2,7,16,.76)'); c.fillStyle = g; c.fillRect(0, WATER, 1600, 280);
        motes(c, 36, 9, [190, 236, 255], .65, t, [60, 180, 1480, 430], 9);
      },
      // радуга за готовым камнем; на уходе — лучи к общему знаку
      rays(c, t, st, i) {
        const o = st.ready(i), x = xs[i], y = BASE - 190 * k, go = st.reduced ? 0 : st.away(300 + i * 90, 1700 + i * 90); if (o <= 0) return;
        add(c, () => {
          SPECTRUM.forEach((col, j) => { const a = -Math.PI / 2 + (j - 2.5) * .15 + .03 * Math.sin(t * .5 + i + j), l = 330 * k * smooth(o), X = x + Math.cos(a) * l, Y = y + Math.sin(a) * l, g = c.createLinearGradient(x, y, X, Y), z = .4 * o * (1 - go) * (.8 + .2 * Math.sin(t * 1.1 + j * 1.7)); g.addColorStop(0, rgba(tint(col, .4), z)); g.addColorStop(1, rgba(col, 0)); c.fillStyle = g; const p = a + Math.PI / 2, w = 25 * k; c.fill(poly([[x, y], [X + Math.cos(p) * w, Y + Math.sin(p) * w], [X - Math.cos(p) * w, Y - Math.sin(p) * w]])); });
          if (go > 0) { const X = mix(x, 800, go), Y = mix(y, 78, go), g = c.createLinearGradient(x, y, X, Y), d = Math.hypot(X - x, Y - y) || 1, nx = -(Y - y) / d, ny = (X - x) / d, h = st.hue(i); g.addColorStop(0, rgba(h, .3)); g.addColorStop(1, rgba(tint(h, .6), .9)); c.fillStyle = g; c.globalAlpha = .34; for (const w of [15, 11, 8, 5.4, 3.4, 1.8]) c.fill(poly([[x + nx * w * .5, y + ny * w * .5], [X + nx * w, Y + ny * w], [X - nx * w, Y - ny * w], [x - nx * w * .5, y - ny * w * .5]])); }
        });
        if (go > 0) { glow(c, mix(x, 800, go), mix(y, 78, go), 60, tint(st.hue(i), .5), go * (1 - .6 * st.away(3000, 4400))); for (const q of dust) { const e = cl((st.left - 900 - i * 90 - q.d * 1600) / 1100); if (e > 0 && e < 1) glow(c, mix(x, 800, e) + q.b * 30 * (1 - e), mix(y, 78, e) + q.b * 16, 9 * q.s, [255, 255, 255], .9 * Math.sin(Math.PI * e)); } }
      },
      stone(c, t, st, i) {
        const lit = st.lit(i), x = xs[i], o = stones[i], h = st.hue(i), u = o.two, s = st.level(i) * 7, ready = st.ready(i), fight = st.mood(i, 'fight'), loot = st.mood(i, 'loot'), rest = st.mood(i, 'rest'), gain = st.gain(i), step = gain < 0 || gain > 1700 ? 0 : Math.sin(Math.PI * gain / 1700), since = st.since(i), flash = since < 0 || since > 1500 ? 0 : Math.pow(1 - since / 1500, 2), all = st.away(300, 2200);
        const breath = st.reduced ? .5 : .5 + .5 * Math.sin(t * mix(1.5, .9, rest) + o.p), on = lit * cl(.16 + .09 * s + .24 * ready + .3 * step + .14 * rest * breath + .3 * all) * (.9 + .1 * breath), count = o.rods.length;
        glow(c, x, BASE - 100 * k, (120 + 14 * s + 50 * ready) * k, h, (.16 + .05 * s + .2 * step) * lit, (150 + 16 * s) * k); glow(c, x, BASE + 2, 170 * k, tint(h, .2), .75 * on, 24); glow(c, x - 40 * k, BASE - 60 * k, 120 * k, u, .3 * on);
        c.save(); c.translate(x, BASE + 6); c.scale(k, k); c.lineCap = c.lineJoin = 'round';
        // осколки кружат: дальние позади камня
        const ring = front => { const a = lit * smooth((s - 3.6) / 1.6); if (a <= 0) return; for (const q of o.shards) { const g = q.a + t * q.v; if (Math.sin(g) > 0 !== front) continue; const X = Math.cos(g) * q.d, Y = q.y + Math.sin(g) * 13 + 5 * Math.sin(t * .8 + q.t); glow(c, X, Y, q.s * 2.8, h, .5 * a); c.save(); c.translate(X, Y); c.rotate(q.t + t * .4); c.globalAlpha = a * (front ? 1 : .6); c.fillStyle = rgba(tint(h, .55)); c.fill(poly([[0, -q.s * 1.5], [q.s * .5, 0], [0, q.s * 1.5], [-q.s * .5, 0]])); c.fillStyle = rgba(tint(u, -.1)); c.fill(poly([[0, -q.s * 1.5], [q.s * .5, 0], [0, q.s * 1.5], [q.s * .08, 0]])); c.restore(); } };
        ring(false);
        const grow = j => Math.max(j === 0 && !o.f.star ? .2 : 0, smooth((s - .1 - j * 5.6 / count) / 1.3)) * lit, pop = j => { const v = (s - .1 - j * 5.6 / count) / 1.3; return v > 0 && v < 1 ? Math.sin(Math.PI * v) : 0; };
        if (o.f.star) glow(c, 0, -140, 100, tint(h, .3), .6 * on * smooth((s - 1) / 2));
        for (const q of o.order) { const g = grow(q.j); if (g <= .01) continue; c.save(); c.translate(q.x, q.y); c.rotate(q.a); prism(c, q.len * g, q.w * (.55 + .45 * g), h, u, on, 1, q.v); const p = pop(q.j); if (p > 0) glow(c, 0, -q.len * g, 30 * p + 6, tint(h, .6), p); if (ready > 0 && q.j < 6) star(c, 0, -q.len, 2.2, tint(h, .5), ready * (st.reduced ? .5 : Math.pow(.5 + .5 * Math.sin(t * 1.6 + q.j * 2.3 + i), 4))); c.restore(); }
        if (o.f.gem) { const [X, Y, z] = o.f.gem, g = Math.max(.24, smooth((s - .6) / 5)) * lit; c.save(); c.translate(X, Y + 6 * Math.sin(t * .9 + i) + 74 * (1 - g)); glow(c, 0, 0, z * 2.1 * g, h, .65 * on); gem(c, z * g, h, u, on, st.reduced ? .5 : t * .35 + i); if (ready > 0) star(c, -z * .2, -z * .5, 3, tint(h, .5), ready * (.5 + .5 * Math.sin(t * 1.7))); c.restore(); }
        if (o.f.orb) { const [X, Y] = o.f.orb, g = smooth((s - 2) / 4) * lit; if (g > 0) { glow(c, X, Y, (58 + 9 * breath) * g, tint(h, .3), .95); glow(c, X, Y, 26 * g, [255, 255, 255], .95); } }
        // поросль у подножия и каменная кромка
        for (const q of o.small) { const g = lit * smooth((s - q.at * 5) / 1.2); if (g <= 0) continue; c.save(); c.translate(q.x, -1); c.rotate(q.a); prism(c, q.len * g, q.w, q.v > .5 ? h : blend(h, u, .6), u, on, 1, q.v); c.restore(); }
        c.fillStyle = '#081827'; c.fill(curve([[-112, 30, 1], [-84, 4], [-52, 1], [-26, -7], [4, -3], [34, -8], [60, 0], [88, 5], [114, 30, 1]])); c.strokeStyle = rgba(tint(h, .3), .55 * on); c.lineWidth = 1.4; c.stroke(curve([[-84, 4], [-52, 1], [-26, -7], [4, -3], [34, -8], [60, 0], [88, 5]], false));
        ring(true); if (flash > 0) { glow(c, 0, -100, 170, h, flash); glow(c, 0, -100, 46, [255, 246, 220], flash); }
        if (loot > 0) add(c, () => { for (const q of o.rods) { const g = grow(q.j); if (g < .3) continue; c.save(); c.translate(q.x, q.y); c.rotate(q.a); const l = q.len * g; c.strokeStyle = `rgba(255,206,100,${loot * (.55 + .45 * Math.sin(t * 2 + q.j))})`; c.lineWidth = 2.2; c.stroke(curve([[-q.w * .1, -4], [q.w * .3, -l * .24], [-q.w * .3, -l * .46], [q.w * .1, -l * .74]], false)); c.restore(); glow(c, q.x + Math.sin(q.a) * l * .5, q.y - Math.cos(q.a) * l * .5, 20, GOLD, .5 * loot); } });
        if (fight > 0 && !st.reduced) { const f = Math.floor(st.ms / 110), live = bolts[(f + i * 5) % 24]; if (live > .35) add(c, () => { const p = Array.from({length: 8}, (_, j) => [(bolts[(f * 3 + j * 7 + i) % 24] - .5) * 74, -j * 31 * Math.max(.3, s / 7) - 6]); for (const [w, a] of [[7, .3], [2, 1]]) { c.strokeStyle = `rgba(255,${w > 3 ? 120 : 226},${w > 3 ? 90 : 200},${a * fight * live})`; c.lineWidth = w; c.beginPath(); p.forEach((q, j) => c[j ? 'lineTo' : 'moveTo'](...q)); c.stroke(); } }); }
        c.restore();
        if (ready > 0) st.sign(c, x, BASE - 296 * k, 44 * Math.max(.85, Math.min(1, k)), ready * (1 - st.away(200, 1100)));
      }
    };
  }});
})();
