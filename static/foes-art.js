/* Облики врагов для сцены «Появление врага» (static/scenes-foe.js): силуэты, которые рисует код. Кому какой облик — turntables/foe_looks.py.
   FOES[имя] = {low, size, draw(g, t, o)}: g.layer(рисунок, даль) — слой с кромкой света, g.line — тонкие светлые линии, g.glow — свечение,
   g.eye(x, y, радиус, наклон, {col, wide, round}) — глаз; o — уточнения облика (рога, головы, крылья…), их список — в foe_looks.py. */
(function () {
'use strict';
const K = window.SceneKit, Q = window.FoeKit; if (!K || !Q) return;
const {TAU, mix, smooth, rng, rgba, tint, curve, poly, mist, glow} = K, {FOES, half, both, limb, fringe, dot, claws, batwing, bones} = Q;
const F = (id, draw, more) => { FOES[id] = Object.assign({draw}, more); };
const at = (c, x, y, s, f, r = 0) => { c.save(); c.translate(x, y); if (r) c.rotate(r); c.scale(s, s); f(c); c.restore(); };
const fire = (g, x, y, w, h, t, seed, a = 1) => { const L = g.P.light, warm = L[0] > 200 && L[2] < 110, C1 = warm ? [255, 206, 110] : tint(L, .55), C2 = warm ? [255, 110, 40] : L; const r = rng(seed); for (let k = 0; k < 9; k++) { const q = (t * (.7 + r() * .5) + r()) % 1, X = x + (r() - .5) * w * (1 - q * .6) + 8 * Math.sin(t * 3 + k); g.glow(X, y - q * h, w * .34 * (1 - q * .7), q < .4 ? C1 : C2, a * .6 * Math.sin(Math.PI * Math.min(1, q + .12)), w * .5 * (1 - q * .5)); } };

/* ---------- головы анфас: правая половина сверху вниз, середина между глазами в (0, 0) ---------- */
const HEAD = {
  wolf: {p: [[0, -52], [20, -60], [38, -130, 1], [62, -62], [72, -24], [94, 14, 1], [66, 22], [74, 50, 1], [44, 48], [27, 78], [18, 98], [0, 104]], e: [27, -6, 8, .42], n: 92},
  cat: {p: [[0, -62], [26, -68], [50, -112], [74, -102], [80, -54], [92, -12], [82, 32], [50, 62], [30, 88], [0, 96]], e: [34, -10, 9, .36], n: 78},
  bear: {p: [[0, -74], [36, -78], [54, -110], [86, -102], [90, -62], [104, -14], [94, 36], [54, 60], [44, 96], [0, 106]], e: [32, -14, 7, .2], n: 86},
  boar: {p: [[0, -92], [22, -112, 1], [34, -84], [58, -120, 1], [70, -66], [84, -24], [74, 34], [46, 62], [44, 102], [0, 110]], e: [40, -20, 7, .5], n: 96},
  bull: {p: [[0, -72], [44, -70], [60, -52], [112, -46, 1], [70, -20], [58, 34], [46, 78], [48, 112], [26, 128], [0, 130]], e: [44, -8, 8, .5], n: 116},
  stag: {p: [[0, -66], [26, -66], [40, -54], [98, -70, 1], [52, -26], [44, 24], [28, 74], [24, 100], [0, 108]], e: [36, -12, 7, .4], n: 98},
  horse: {p: [[0, -92], [20, -94], [32, -142, 1], [46, -84], [52, -34], [40, 40], [32, 100], [38, 132], [20, 150], [0, 152]], e: [40, -26, 8, .5], n: 138},
  rat: {p: [[0, -50], [26, -52], [52, -100], [92, -94], [96, -50], [60, -28], [52, 14], [30, 56], [12, 92], [0, 98]], e: [30, -10, 7, .3], n: 92},
  goat: {p: [[0, -66], [34, -66], [48, -46], [96, -34, 1], [52, -14], [40, 40], [26, 84], [14, 130, 1], [0, 112]], e: [34, -10, 7, .4], n: 92},
  croc: {p: [[0, -44], [34, -62], [54, -54], [62, -28], [74, 6], [62, 56], [40, 96], [28, 116], [0, 122]], e: [40, -42, 9, .3], n: 112},
  toad: {p: [[0, -62], [34, -70], [52, -112], [92, -108], [104, -62], [150, -14], [168, 34], [104, 74], [0, 88]], e: [72, -82, 13, .1], n: 0},
  ape: {p: [[0, -92], [48, -84], [76, -44], [90, 0], [82, 48], [46, 82], [0, 92]], e: [28, -14, 7, .2], n: 0},
  dragon: {p: [[0, -58], [22, -66], [46, -48], [104, -66, 1], [70, -22], [112, -4, 1], [62, 14], [42, 52], [34, 92], [22, 112], [0, 118]], e: [34, -14, 9, .5], n: 104},
  lizard: {p: [[0, -50], [30, -58], [56, -40], [66, -4], [52, 40], [34, 78], [0, 92]], e: [40, -24, 9, .4], n: 80}
};
const head = (c, id) => c.fill(half(HEAD[id].p));
function face(g, id, x, y, s, o = {}) {               // глаза и ноздри головы, стоящей в (x, y)
  const h = HEAD[id], [ex, ey, r, a] = h.e; g.eye(x - ex * s, y + ey * s, r * Math.min(1.5, Math.max(.8, s)), a, o); g.eye(x + ex * s, y + ey * s, r * Math.min(1.5, Math.max(.8, s)), -a, o);
}
const horns = {                                       // рога справа; второй — зеркально
  ram: c => limb(c, [[40, -56], [84, -104], [140, -78], [148, -14], [106, 14], [92, -18]], 34, 4),
  bull: c => limb(c, [[48, -58], [112, -78], [166, -104], [184, -176]], 34, 0),
  up: c => limb(c, [[34, -58], [66, -116], [58, -178], [92, -236]], 28, 0),
  back: c => { limb(c, [[34, -52], [78, -110], [126, -150], [190, -162]], 24, 0); limb(c, [[50, -34], [98, -62], [142, -70]], 16, 0); },
  one: c => limb(c, [[0, -58], [0, -190]], 18, 0),
  antler: c => { limb(c, [[26, -58], [52, -120], [118, -166], [138, -250]], 15, 2); limb(c, [[52, -120], [34, -176], [44, -220]], 10, 0); limb(c, [[96, -152], [154, -170], [196, -158]], 10, 0); limb(c, [[132, -206], [174, -226], [206, -260]], 9, 0); limb(c, [[84, -146], [82, -202], [100, -236]], 9, 0); },
  tusk: c => limb(c, [[32, 72], [66, 74], [76, 30]], 14, 0), fang: c => limb(c, [[20, 66], [26, 118]], 13, 0), ivory: c => limb(c, [[46, 58], [82, 150], [150, 176], [206, 120]], 26, 2), none: () => {}
};

/* ---------- зверь, который смотрит на вас ---------- */
const HOOF = {bull: 1, stag: 1, horse: 1, goat: 1}, FUR = {wolf: 1, bear: 1, boar: 1, rat: 1, goat: 1};
/* туловище спереди: хищник крадётся — лопатки выше головы, лапа впереди; копытное стоит на тонких ногах */
function trunk(c, id, w, h, t, o, back) {
  const hoof = HOOF[id], fur = o.shag != null ? o.shag : FUR[id], st = 4 * Math.sin(t * 1.3);
  if (back) { c.fill(half([[0, -h * 1.02], [w * .4, -h * .98], [w * .66, -h * .72], [w * .6, -h * .4], [0, -h * .34]])); both(c, () => { limb(c, hoof ? [[w * .36, -h * .5], [w * .5, -h * .3], [w * .4, -h * .16], [w * .46, 0]] : [[w * .4, -h * .5], [w * .66, -h * .34], [w * .46, -h * .16], [w * .6, 0]], 0, 0, {w: u => hoof ? w * (.34 - .24 * u) : w * (.46 - .26 * u)}); });
    if (o.spikes) for (let k = -4; k < 5; k++) c.fill(poly([[k * w * .13 - w * .07, -h * (.98 - Math.abs(k) * .03)], [k * w * .16, -h * (1.26 - Math.abs(k) * .05)], [k * w * .13 + w * .07, -h * (.98 - Math.abs(k) * .03)]])); return; }
  if (hoof) { c.fill(half([[0, -h * 1.02], [w * .34, -h * 1.02], [w * .62, -h * .84], [w * .62, -h * .56], [w * .4, -h * .38], [0, -h * .33]])); both(c, k => { const L = k > 0 && id !== 'bull' ? h * .07 : 0; limb(c, [[w * .42, -h * .58], [w * .5, -h * .3 - L * .4], [w * .44, -L]], 0, 0, {w: u => w * (.36 - .25 * u) + w * .035 * Math.sin(u * 9)}); c.fill(poly([[w * .32, 5 - L], [w * .37, -h * .06 - L], [w * .51, -h * .06 - L], [w * .57, 5 - L]])); }); }
  else { c.fill(half([[0, -h * .84], [w * .26, -h * .92], [w * .56, -h * 1.08 - st], [w * .84, -h * .94 - st], [w * .92, -h * .62], [w * .6, -h * .34], [0, -h * .26]])); both(c, k => { const f = k > 0 ? w * .06 : -w * .02, y = k > 0 ? 12 : 0; limb(c, [[w * .66, -h * .78 - st], [w * .94, -h * .46], [w * .7 - f, -h * .2], [w * .74 - f, y]], 0, 0, {w: u => w * (.58 - .36 * u) + w * .05 * Math.sin(u * 8)}); limb(c, [[w * .74 - f, y - 8], [w * .74 - f, y]], w * .32, w * .34); claws(c, w * .74 - f, y - 12, w * .2, 1, 4); }); }
  if (fur) both(c, k => { fringe(c, [[w * .1, -h * .96], [w * .56, -h * 1.08 - st], [w * .86, -h * .94 - st], [w * .96, -h * .6]], h * .13, 15, {side: 1, lean: .9, seed: 5}); fringe(c, [[w * 1.02, -h * .54], [w * .92, -h * .34], [w * .82, -h * .2]], h * .08, 7, {side: 1, lean: .9}); fringe(c, [[0, -h * .3], [w * .3, -h * .34], [w * .56, -h * .42]], h * .14, 7, {side: -1, lean: .1}); });
}
const FM = (x, y, w, h) => [[x - w * .62, y - h * .84, w * .34, .34], [x + w * .62, y - h * .84, w * .34, .34], [x, y - h * .5, w * .4, .2], [x - w * .76, y - h * .3, w * .2, .22, h * .16], [x + w * .76, y - h * .3, w * .2, .22, h * .16]];
F('beast', (g, t, o) => {
  const id = o.head || 'wolf', b = Math.sin(t * 1.3) * 5, w = o.w || 200, h = o.h || (HOOF[id] ? 420 : 370), hs = o.hs || 1.5, hy = -h * (o.hy || (HOOF[id] ? .92 : .7)) + b, manes = o.mane, PK = [[-450, .56], [-292, .44], [310, .48], [470, .6]];
  if (o.pack) { g.layer(c => PK.forEach(([x, s]) => at(c, x, 0, s, q => { trunk(q, id, w, h, t + x, o, 1); trunk(q, id, w, h, t + x, o); at(q, 0, hy, hs, () => head(q, id)); })), .7, .9); PK.forEach(([x, s]) => { const e = HEAD[id].e; g.eye(x - e[0] * hs * s, (hy + e[1] * hs) * s, 5, e[3], {p: x}); g.eye(x + e[0] * hs * s, (hy + e[1] * hs) * s, 5, -e[3], {p: x}); }); g.mist(-60, 130, .4, 9); }
  if (o.tail) g.layer(c => { if (o.tail === 'up') { limb(c, [[60, -h * .6], [w * 1.2, -h * .8], [w * 1.7, -h * 1.3], [w * 1.2 + 14 * Math.sin(t), -h * 1.56]], 44, 12); if (o.sting) c.fill(poly([[w * 1.24 + 14 * Math.sin(t), -h * 1.6], [w * .86 + 14 * Math.sin(t), -h * 1.52], [w * 1.2 + 14 * Math.sin(t), -h * 1.46]])); if (o.sting) dot(c, w * 1.2 + 14 * Math.sin(t), -h * 1.55, 26); } else limb(c, [[90, -h * .4], [w * 1.2, -h * .3], [w * 1.8, -40], [w * 2.3, -100 + 14 * Math.sin(t)]], id === 'rat' ? 22 : 60, 4); }, .4);
  if (o.wings) g.layer(c => both(c, () => { c.save(); c.translate(0, -h * .28 + 60); if (o.wings === 'bat') batwing(c, .96, Math.sin(t) * 20); else feathers(c, .96, Math.sin(t) * 14); c.restore(); }), .45, 1, [[-300, -h - 60, 200, .18], [300, -h - 60, 200, .18]]);
  if (id === 'elephant') {
    g.layer(c => { c.fill(half([[0, -h * 1.1], [w * .7, -h * 1.04], [w * .98, -h * .7], [w * .92, -h * .4], [0, -h * .34]])); both(c, () => { limb(c, [[w * .6, -h * .6], [w * .66, 0]], w * .5, w * .42); if (o.shag) fringe(c, [[w * .7, -h], [w * 1, -h * .7], [w * .94, -h * .3]], 40, 9, {side: 1, lean: .9}); }); }, .2, 1, FM(0, 0, w, h)); g.layer(c => at(c, 0, hy, hs, q => both(q, () => { if (!o.shag) q.fill(curve([[40, -84], [120, -130], [176, -80], [172, 20], [120, 96], [56, 60]])); else dot(q, 88, -30, 34, 44); })), .24, 1, [[-140 * hs, hy - 30, 60, .2], [140 * hs, hy - 30, 60, .2]]);
    g.layer(c => at(c, 0, hy, hs, q => { q.fill(half([[0, o.shag ? -168 : -124], [50, -110], [80, -56], [76, 10], [50, 66], [0, 84]])); limb(q, [[0, 40], [4, 110], [-6, 190], [26, 232], [54, 216]], 74, 22); both(q, () => horns.ivory(q)); }), 0, 1, [[0, hy - 100, 60, .34], [0, hy + 140, 36, .24, 110]]); g.line(c => at(c, 0, hy, hs, () => { for (let k = 0; k < 8; k++) { c.beginPath(); c.moveTo(-30 + k * 2, 60 + k * 16); c.quadraticCurveTo(0, 70 + k * 16, 32 - k * 2, 60 + k * 16); c.stroke(); } }), .24, 2.4); g.eye(-54 * hs, hy - 16, 10, .3); g.eye(54 * hs, hy - 16, 10, -.3); return; }
  g.layer(c => trunk(c, id, w, h, t, o, 1), .42, 1); g.layer(c => trunk(c, id, w, h, t, o), .1, 1, FM(0, 0, w, h));
  if (o.flame) { fire(g, 0, -h * .98, w * 1.5, 230, t, 4, .9); fire(g, -w * .76, -26, 150, 90, t, 7, .7); fire(g, w * .76, -26, 150, 90, t, 8, .7); }
  if (o.heads !== 2) g.layer(c => { limb(c, [[0, -h * .66], [0, hy + 20]], w * .62, 60 * hs); if (FUR[id]) both(c, s => fringe(c, [[50 * hs, hy - 40], [84 * hs, hy + 30], [56 * hs, hy + 96 * hs], [0, hy + 130 * hs]], 40, 10, {side: 1, lean: .8, seed: 6})); if (id === 'horse') fringe(c, [[-24 * hs, hy - 130], [0, hy - 150], [24 * hs, hy - 130]], 60, 5, {side: 1, lean: 0}); }, .06, .9);
  if (manes) g.layer(c => at(c, 0, hy + 10, hs, q => { q.beginPath(); q.ellipse(0, 6, 112, 118, 0, 0, TAU); q.fill(); for (const [R, L, n, z] of [[104, 52, 26, 3], [84, 46, 22, 7]]) { const ring = Array.from({length: 13}, (_, k) => [Math.cos(k / 12 * TAU - 1.57) * R, 6 + Math.sin(k / 12 * TAU - 1.57) * R * 1.05]); fringe(q, ring, L, n, {side: 1, lean: .5 + .1 * Math.sin(t * 1.6), seed: z}); } }), .05, 1, [[-100, hy - 90, 60, .24], [100, hy - 90, 60, .24]]);
  const H = (c, q) => { both(q, () => { (horns[o.horns] || horns.none)(q); if (o.tusks) horns[o.tusks](q); }); if (o.horn1) horns.one(q); if (o.crown) for (let k = -2; k < 3; k++) q.fill(poly([[k * 16 - 9, -56 + Math.abs(k) * 5], [k * 20, -110 + Math.abs(k) * 12], [k * 16 + 9, -56 + Math.abs(k) * 5]])); head(q, id); }, one = (x, y, r, k) => { g.layer(c => at(c, x, y, k, q => H(c, q), r), 0, 1, [[x, y - 52 * k, 34 * k, .32], [x - 40 * k, y + 16 * k, 22 * k, .22], [x + 40 * k, y + 16 * k, 22 * k, .22], [x, y + 60 * k, 20 * k, .24]]);
    const n = HEAD[id].n; g.line(c => at(c, x, y, k, () => { c.beginPath(); if (n) { c.moveTo(-15, n - 14); c.quadraticCurveTo(0, n - 24, 15, n - 14); c.moveTo(-7, n - 70); c.quadraticCurveTo(-13, n - 46, -11, n - 24); c.moveTo(7, n - 70); c.quadraticCurveTo(13, n - 46, 11, n - 24); c.moveTo(0, n - 6); c.lineTo(0, n + 3); } const e = HEAD[id].e; c.moveTo(-e[0] - 20, e[1] - 20); c.quadraticCurveTo(-e[0], e[1] - 20, -e[0] + 16, e[1] - 2); c.moveTo(e[0] + 20, e[1] - 20); c.quadraticCurveTo(e[0], e[1] - 20, e[0] - 16, e[1] - 2); c.stroke(); }), .34, 2.4); };
  const n = o.heads || 1, L = n === 1 ? [[0, hy, 0, hs]] : n === 2 ? [[-120, hy, -.12, hs * .9], [120, hy, .12, hs * .9]] : [[-190, hy + 6, -.2, hs * .84], [190, hy + 6, .2, hs * .84], [0, hy - 26, 0, hs]]; L.forEach(q => one(...q)); L.forEach(([x, y, r, k]) => face(g, id, x, y, k));
  if (o.breath) { const q = (t % 3) / 3; for (const s of [-1, 1]) g.raw((c, a) => { c.globalAlpha = .5 * a * (1 - q); c.drawImage(mist(g.P.light.map(v => v * .5 + 120)), s * (24 + q * 100) - 80, hy + HEAD[id].n * hs - 50 + q * 24, 160, 100); }); }
});
/* крыло с перьями: справа, ряды маховых */
function feathers(c, s = 1, f = 0) {
  c.save(); c.scale(s, s); const y = v => v - f, row = (n, x0, y0, x1, y1, L0, L1, a0, a1, w) => { for (let k = 0; k < n; k++) { const u = k / (n - 1), x = mix(x0, x1, u), Y = mix(y0, y1, u) - 60 * Math.sin(u * Math.PI) - f * u, a = mix(a0, a1, Math.pow(u, .8)), l = mix(L0, L1, Math.pow(u, .9)); c.save(); c.translate(x, Y); c.rotate(a); c.fill(curve([[-w * .4, 0, 1], [-w * .56, l * .5], [-w * .2, l * .86], [w * .1, l, 1], [w * .5, l * .8], [w * .6, l * .4], [w * .4, 0, 1]])); c.restore(); } };
  c.fill(curve([[24, -240, 1], [90, -380], [210, y(-470)], [330, y(-500)], [388, y(-470)], [330, y(-400)], [230, -330], [130, -220], [60, -120, 1]]));
  row(15, 60, -200, 372, y(-476) + f, 150, 330, .06, -1.36, 50); row(12, 60, -250, 340, y(-470) + f, 90, 180, 0, -1.2, 44); c.restore();
}

/* ---------- драконы ---------- */
F('dragon', (g, t, o) => {
  const f = Math.sin(t * 1.1) * 26, b = Math.sin(t * .9) * 6, hs = o.young ? 1.5 : 1.3, hx = 4 + b;
  g.layer(c => both(c, () => batwing(c, 1.06, f)), .5, 1, [[-330, -380, 260, .16], [330, -380, 260, .16]]); g.line(c => both(c, () => bones(c, 1.06, f)), .2, 4);
  // хвост, гребень и задние бёдра
  g.layer(c => { limb(c, [[60, -60], [240, -14], [410, -50], [520, -160], [486, -236]], 84, 6); fringe(c, [[120, -76], [260, -52], [400, -86], [500, -170]], 26, 11, {side: 1, lean: .8}); c.fill(poly([[484, -226], [446, -286], [512, -262], [524, -204]])); both(c, () => { c.fill(curve([[60, -250], [170, -230], [232, -150], [214, -40], [230, 4, 1], [110, 4, 1], [60, -80]])); claws(c, 206, -20, 40, 1, 3); }); }, .26, .8, [[-170, -170, 90, .2], [170, -170, 90, .2]]);
  // шея, грудь и передние лапы — одним телом
  g.layer(c => { limb(c, [[0, -120], [-46, -270], [40, -350], [hx, -440]], 0, 0, {w: u => mix(190, 84, Math.pow(u, .7))}); c.fill(half([[0, -300], [70, -290], [124, -236], [116, -130], [70, -60], [0, -40]]));
    both(c, s => { limb(c, [[84, -226], [158, -180], [146, -90], [150, -10]], 0, 0, {w: u => mix(108, 50, u) + 12 * Math.sin(u * 6)}); claws(c, 150, -26, 54, 1, 4); fringe(c, [[196, -186], [176, -110], [172, -60]], 18, 4, {side: 1, lean: .6}); });
    fringe(c, [[-92, -200], [-84, -290], [-24, -350], [-34, -420]], 34, 9, {side: -1, lean: -.7}); }, .06, 1, [[-10, -230, 90, .34, 120], [-150, -186, 60, .26], [150, -186, 60, .26], [20, -350, 60, .22]]);
  g.line(c => { for (let k = 0; k < 13; k++) { const u = k / 13, y = -70 - k * 24, x = [0, -4, -10, -18, -24, -26, -20, -8, 6, 18, 22, 18, 12][k], w = mix(58, 34, u); c.beginPath(); c.moveTo(x - w, y - 6); c.quadraticCurveTo(x, y + 18, x + w, y - 6); c.stroke(); } }, .26, 3);
  g.glow(hx, -330, 120 + 26 * Math.sin(t * 2), g.P.light, .3);
  g.layer(c => at(c, hx, -462, hs, q => { both(q, s => { horns[o.horns || 'back'](q); fringe(q, [[58, -40], [82, 0], [54, 44]], 30, 5, {side: 1, lean: .9}); }); if (o.crest) for (const x of [-26, 0, 26]) q.fill(poly([[x - 14, -50], [x, -126 + Math.abs(x)], [x + 14, -50]])); head(q, 'dragon'); both(q, () => { limb(q, [[20, 100], [23, 128]], 11, 0); limb(q, [[34, 74], [40, 98]], 9, 0); }); }), 0, 1, [[hx, -500, 46, .3], [hx, -386, 34, .34], [hx - 50, -440, 30, .2], [hx + 50, -440, 30, .2]]);
  g.line(c => at(c, hx, -462, hs, () => { both(c, () => { c.beginPath(); c.moveTo(6, -44); c.quadraticCurveTo(26, -30, 58, -34); c.moveTo(8, -6); c.quadraticCurveTo(16, 50, 14, 86); c.moveTo(12, 102); c.quadraticCurveTo(18, 92, 22, 96); c.moveTo(40, 60); c.quadraticCurveTo(24, 78, 20, 100); c.stroke(); }); }), .36, 2.2);
  if (o.skull) g.line(c => { for (let k = 0; k < 7; k++) { c.beginPath(); c.ellipse(0, -90 - k * 28, 104 - k * 8, 16, 0, 0, Math.PI); c.stroke(); } }, .6, 7);
  face(g, 'dragon', hx, -462, hs); g.mist(-20, 120, .3, 5);
});
F('hydra', (g, t, o) => {
  const n = o.heads || 5, L = [[620, 300, -120, .95], [990, 320, 130, 1], [700, 400, -60, 1.16], [910, 420, 66, 1.2], [806, 350, 10, 1.5], [560, 210, -150, .8], [1050, 220, 150, .8]].slice(0, n).map(v => [v[0] - 800, v[1] * 1.14, v[2] * 1.15, v[3]]), eyes = [];
  g.layer(c => c.fill(curve([[-390, 20, 1], [-290, -80], [-120, -150], [20, -166], [170, -146], [310, -76], [400, 20, 1]])), .24);
  L.forEach(([x, h, lean, s], k) => { const sw = 16 * Math.sin(t * .8 + k * 1.7), X = x + lean + sw, Y = -h - 30 + 7 * Math.sin(t * .9 + k), dir = lean < 0 ? -1 : 1;
    g.layer(c => { limb(c, [[x * .7, -20], [x - lean * .5, -h * .42], [X + lean * .2, -h * .72], [X, Y + 6]], 112 * s, 44 * s);
      c.save(); c.translate(X, Y); c.scale(s * dir, s); c.rotate(.1 + .05 * Math.sin(t + k)); c.fill(curve([[-34, 14], [-30, -20], [-6, -34], [22, -28], [58, -12], [94, -4, 1], [90, 8, 1], [50, 10], [28, 12, 1], [56, 26], [84, 32, 1], [60, 44], [20, 40], [-10, 34]])); for (const [p, q, u, v] of [[-22, -20, -62, -44], [-14, -26, -44, -62], [-26, -8, -66, -18]]) c.fill(poly([[p - 5, q + 9], [u, v], [p + 9, q - 3]])); for (const z of [44, 58, 72]) { c.fill(poly([[z, 6], [z + 3, 17], [z + 7, 6]])); } c.restore(); }, .3 - k * .06);
    g.glow(X + dir * 40 * s, Y + 18 * s, 60 * s, g.P.light, .5); eyes.push([X + dir * 22 * s, Y - 13 * s, 7 * s, dir * .3, {p: k}]); });
  eyes.forEach(e => g.eye(...e));
});
F('serpent', (g, t, o) => {
  const s = 14 * Math.sin(t * .9);
  g.layer(c => { limb(c, [[-330, -34], [-120, -80], [140, -40], [330, -70], [430, -20]], 96, 20); }, .5);
  g.layer(c => { c.beginPath(); c.ellipse(0, -46, 300, 58, 0, 0, TAU); c.fill(); }, .3); g.layer(c => { c.beginPath(); c.ellipse(-20, -96, 226, 54, 0, 0, TAU); c.fill(); }, .18);
  g.layer(c => { limb(c, [[70, -70], [150, -170], [-40, -260], [s, -400]], 150, 92); if (o.hood !== 0) at(c, s, -408, 1.1, q => q.fill(half([[0, -70], [56, -66], [126, -10], [140, 70], [92, 160], [30, 214], [0, 220]]))); });
  if (o.hood !== 0) g.line(c => at(c, s, -408, 1.1, () => { for (let k = 0; k < 8; k++) { c.beginPath(); c.moveTo(-34, 60 + k * 18); c.quadraticCurveTo(0, 74 + k * 18, 34, 60 + k * 18); c.stroke(); } both(c, () => { c.beginPath(); c.ellipse(82, 58, 17, 30, .2, 0, TAU); c.stroke(); }); }), .32, 2.4);
  if (o.arms) g.layer(c => both(c, () => { limb(c, [[60, -300], [170, -280], [210, -190], [270, -240]], 44, 24); claws(c, 276, -254, -36, 1, 4); }), .1);
  g.layer(c => at(c, s, -430, 1.12, q => { if (o.crown) both(q, () => { limb(q, [[18, -50], [42, -92], [30, -124]], 16, 0); limb(q, [[40, -36], [80, -64], [92, -98]], 14, 0); }); q.fill(half([[0, -54], [40, -48], [62, -6], [50, 38], [26, 66], [0, 72]])); both(q, () => limb(q, [[16, 56], [18, 92]], 9, 0)); limb(q, [[0, 68], [3 * Math.sin(t * 9), 104], [-10, 126]], 5, 1); limb(q, [[0, 100], [12, 126]], 4, 1); }));
  face(g, 'lizard', s, -430, 1.12);
});
/* ---------- чудища ---------- */
F('beholder', (g, t, o) => {
  const y = -330 + 14 * Math.sin(t * .9), R = 176, st = [];
  for (let k = 0; k < 10; k++) { const a = -Math.PI * (.08 + k * .0935), sw = .12 * Math.sin(t * .9 + k * 1.3), L = 118 + 46 * Math.sin(k * 2.4); st.push([[Math.cos(a) * R * .86, y + Math.sin(a) * R * .86], [Math.cos(a + sw) * (R + L * .5) + 14 * Math.sin(k), y + Math.sin(a + sw) * (R + L * .5)], [Math.cos(a + sw * 1.8) * (R + L), y + Math.sin(a + sw * 1.8) * (R + L)]]); }
  if (!o.gas) g.layer(c => st.forEach(p => { limb(c, p, 34, 18); dot(c, p[2][0], p[2][1], 22); }), .16); else g.layer(c => st.forEach(p => limb(c, p, 20, 3)), .16);
  if (o.tentacles) g.layer(c => { for (let k = 0; k < 7; k++) { const x = -120 + k * 40; limb(c, [[x, y + 120], [x + 14 * Math.sin(t + k), y + 210], [x * 1.3 + 22 * Math.sin(t * 1.2 + k), y + 300]], 30, 4); } }, .2);
  g.layer(c => { c.beginPath(); for (let k = 0; k <= 60; k++) { const a = k / 60 * TAU, r = R + 5 * Math.sin(a * 9) + 3 * Math.sin(a * 17); c.lineTo(Math.cos(a) * r, y + Math.sin(a) * r); } c.fill(); });
  g.raw(c => { c.fillStyle = 'rgba(0,0,0,.92)'; c.fill(curve([[-126, y + 58, 1], [-60, y + 90], [0, y + 98], [60, y + 90], [126, y + 58, 1], [84, y + 128], [0, y + 150], [-84, y + 128]])); c.fillStyle = rgba(tint(g.P.light, .45), .8); for (let k = 0; k < 13; k++) { const x = -106 + k * 17.6, u = 1 - Math.pow(x / 126, 2), a = y + 60 + 38 * u, b = y + 74 + 70 * u; c.fill(poly([[x - 7, a - 2], [x, a + 22 + (k % 3) * 4], [x + 7, a - 2]])); if (k % 2) c.fill(poly([[x - 6, b], [x, b - 20], [x + 6, b]])); } });
  g.eye(0, y - 34, 66, 0, {round: 0}); st.forEach((p, k) => g.eye(p[2][0], p[2][1], 9, 0, {wide: 1, round: 1, p: k}));
});
F('kraken', (g, t, o) => {
  const arm = (x, h, l, w, k) => c => { const s = Math.sin(t * .8 + k), P = [[x, 20], [x + l * .3 + 14 * s, -h * .4], [x + l + 26 * s, -h * .8], [x + l * 1.5 + 40 * s, -h * 1.02], [x + l * 1.2 + 60 * s + l * .3, -h * .86]]; limb(c, P, w, 5); const at = Q.spine(P); for (let q = 2; q < 14; q++) { const p = at(q / 16); dot(c, p[0] - Math.sign(l) * w * .5 * (1 - q / 17), p[1] + 4, w * .13 * (1 - q / 20)); } };
  g.layer(c => { arm(-430, 330, -60, 60, 1)(c); arm(430, 350, 70, 62, 2)(c); arm(-250, 500, -80, 74, 3)(c); arm(270, 480, 90, 74, 4)(c); }, .5);
  if (o.head !== 0) { g.layer(c => c.fill(half([[0, -390], [90, -360], [150, -260], [150, -150], [190, -60], [230, 30, 1], [0, 30]])), .14); g.line(c => both(c, () => { for (let k = 0; k < 4; k++) { c.beginPath(); c.moveTo(20 + k * 24, -340 + k * 22); c.quadraticCurveTo(50 + k * 26, -250, 40 + k * 30, -170); c.stroke(); } }), .16, 3); }
  g.layer(c => { arm(-330, 250, -90, 70, 5)(c); arm(340, 260, 80, 70, 6)(c); arm(-130, 210, -110, 80, 7)(c); arm(150, 220, 120, 80, 8)(c); });
  if (o.head !== 0) { g.eye(-86, -170, 20, .4); g.eye(86, -170, 20, -.4); } else g.eye(0, -120, 26, 0, {wide: 1});
}, {low: 16});
F('worm', (g, t, o) => {
  const s = 12 * Math.sin(t * .8), P = [[190, 30], [250, -160], [150, -330], [-20 + s, -400]];
  g.layer(c => { limb(c, [[-420, 30], [-380, -70], [-290, -90], [-220, 30]], 90, 90); limb(c, [[380, 30], [420, -60], [500, -60], [540, 30]], 60, 60); }, .5);
  g.layer(c => { limb(c, P, 230, 200); const a = Q.spine(P); for (let k = 1; k < 13; k++) { const p = a(k / 14); c.fill(poly([[p[0] + 90, p[1] - 30], [p[0] + 148 - k * 3, p[1] - 44], [p[0] + 88, p[1] + 14]])); } }, .1);
  g.line(c => { const a = Q.spine(P); for (let k = 1; k < 15; k++) { const p = a(k / 15.5), q = a(k / 15.5 + .03), r = Math.atan2(q[1] - p[1], q[0] - p[0]) + Math.PI / 2; c.beginPath(); c.ellipse(p[0], p[1], 108, 26, r, 0, Math.PI); c.stroke(); } }, .2, 4);
  g.layer(c => { c.save(); c.translate(-46 + s, -404); c.rotate(-.24); for (let k = 0; k < 4; k++) { const a = k * TAU / 4 + .7 + .06 * Math.sin(t * 1.6); c.save(); c.rotate(a); c.fill(curve([[30, -56, 1], [120, -66], [196, -10, 1], [120, 54], [30, 56, 1]])); c.restore(); } dot(c, 0, 0, 128, 122); c.restore(); });
  g.raw(c => { c.save(); c.translate(-46 + s, -404); c.rotate(-.24); const q = c.createRadialGradient(0, 0, 8, 0, 0, 104); q.addColorStop(0, rgba(tint(g.P.light, .2), .95)); q.addColorStop(.5, rgba(g.P.light.map(v => v * .45), 1)); q.addColorStop(1, 'rgba(0,0,0,1)'); c.fillStyle = q; dot(c, 0, 0, 102, 96); for (const [r, n, l] of [[100, 26, 34], [66, 18, 24], [38, 12, 15]]) for (let k = 0; k < n; k++) { const a = k / n * TAU + r + t * .1; c.fillStyle = rgba(tint(g.P.light, .7), .85); c.fill(poly([[Math.cos(a - .07) * r, Math.sin(a - .07) * r * .94], [Math.cos(a) * (r - l), Math.sin(a) * (r - l) * .94], [Math.cos(a + .07) * r, Math.sin(a + .07) * r * .94]])); } c.restore(); });
  g.glow(-46 + s, -404, 190, g.P.light, .5); if (o.eyes) { g.eye(-140 + s, -520, 9, .3); g.eye(20 + s, -540, 9, -.3); } else g.eye(-46 + s, -404, 11, 0, {wide: 1, pupil: 0});
  g.layer(c => { const r = rng(4); for (let k = 0; k < 22; k++) { const x = -20 + (r() - .5) * 620, h = 20 + r() * 60; c.fill(poly([[x - 26, 20], [x - 10, -h], [x + 14, -h * .7], [x + 30, 20]])); } });
}, {low: 6});
F('spider', (g, t, o) => {
  const b = 5 * Math.sin(t * 1.4), leg = (k, s) => { const T = [[150, -470, 330, -300, 420, 0], [170, -400, 420, -240, 540, 0], [130, -330, 330, -180, 360, 20], [90, -260, 210, -120, 200, 30]][k], q = 7 * Math.sin(t * 1.3 + k * 2 + s); return [[56, -240 + b], [T[0], T[1] + q], [T[2], T[3] + q * .5], [T[4], T[5]]]; };
  g.line(c => { for (let k = 0; k < 13; k++) { const a = k / 13 * TAU; c.beginPath(); c.moveTo(0, -330); c.lineTo(Math.cos(a) * 900, -330 + Math.sin(a) * 900); c.stroke(); } for (let r = 90; r < 760; r += 62) { c.beginPath(); for (let k = 0; k <= 13; k++) { const a = k / 13 * TAU, x = Math.cos(a) * r, y = -330 + Math.sin(a) * r, m = (k - .5) / 13 * TAU; if (!k) c.moveTo(x, y); else c.quadraticCurveTo(Math.cos(m) * r * .88, -330 + Math.sin(m) * r * .88, x, y); } c.stroke(); } }, .2, 1.6);
  g.layer(c => dot(c, 0, -330 + b, 178, 160), .3); g.line(c => { c.beginPath(); c.moveTo(-26, -440 + b); c.lineTo(26, -380 + b); c.lineTo(-26, -380 + b); c.lineTo(26, -440 + b); c.closePath(); c.stroke(); }, .4, 4);
  g.layer(c => both(c, s => { for (let k = 0; k < 4; k++) limb(c, leg(k, s), 34, 5); }), .08);
  g.layer(c => { dot(c, 0, -230 + b, 104, 88); both(c, () => { limb(c, [[34, -170 + b], [58, -110 + b], [22, -58 + b]], 38, 0); limb(c, [[66, -190 + b], [120, -120 + b], [104, -60 + b]], 20, 6); }); if (o.rider) { c.fill(half([[0, -520 + b], [30, -508 + b], [34, -462 + b], [62, -430 + b], [74, -330 + b], [60, -240 + b], [0, -230 + b]])); both(c, () => { limb(c, [[56, -420 + b], [120, -370 + b], [130, -300 + b]], 28, 14); c.fill(poly([[24, -490 + b], [70, -512 + b], [32, -466 + b]])); }); } });
  for (const [x, y, r] of [[22, -262, 12], [54, -246, 9], [18, -224, 7], [48, -216, 6]]) { g.eye(-x, y + b, r, 0, {wide: 1, p: 0}); g.eye(x, y + b, r, 0, {wide: 1, p: 0}); } if (o.rider) { g.eye(-13, -480 + b, 5, .3); g.eye(13, -480 + b, 5, -.3); }
});
F('scorp', (g, t, o) => {                              // скорпион, краб, жук, чуул
  const b = 5 * Math.sin(t * 1.5), s = 10 * Math.sin(t * .9);
  if (o.tail !== 0) g.layer(c => { limb(c, [[0, -150], [60, -330], [30 + s, -500], [-90 + s, -520], [-110 + s, -430]], 84, 46); limb(c, [[-110 + s, -440], [-128 + s, -390], [-96 + s, -340]], 40, 0); }, .4);
  g.layer(c => both(c, k => { for (let q = 0; q < 4; q++) { const z = 6 * Math.sin(t * 1.6 + q + k); limb(c, [[80, -110], [220 + q * 40, -210 + q * 40 + z], [330 + q * 36, -110 + q * 30], [370 + q * 20, 10]], 26, 5); } }), .3);
  g.layer(c => { if (o.shell) c.fill(half([[0, -300], [110, -286], [220, -220], [266, -130], [210, -50], [0, -20]])); else c.fill(half([[0, -210], [90, -200], [160, -140], [150, -60], [70, -10], [0, -6]])); });
  if (o.shell) g.line(c => { for (let k = 1; k < 4; k++) { c.beginPath(); c.ellipse(0, -60, 240 - k * 50, 226 - k * 46, 0, Math.PI, TAU); c.stroke(); } }, .2, 4);
  g.layer(c => both(c, k => { const z = 14 * Math.sin(t * 1.1 + k); limb(c, [[90, -110], [230, -140], [300, -240 + z]], 52, 40); c.save(); c.translate(306, -262 + z); c.rotate(.1 + .06 * Math.sin(t * 2 + k)); c.fill(curve([[-46, 30], [-66, -40], [-30, -120], [16, -160, 1], [2, -88], [14, -52, 1], [44, -90], [66, -138, 1], [76, -54], [44, 20], [0, 48]])); c.restore(); }));
  g.layer(c => both(c, () => limb(c, [[20, -40 + b], [40, -6 + b], [12, 26 + b]], 22, 0)));
  for (const [x, y, r] of o.shell ? [[46, -170, 10]] : [[18, -146, 9], [48, -134, 6]]) { g.eye(-x, y, r, 0, {wide: 1}); g.eye(x, y, r, 0, {wide: 1}); }
});
F('mantis', (g, t, o) => {                             // бурый увалень, крюкастый ужас, три-крин: серпы вместо рук
  const b = 6 * Math.sin(t), HY = -442 + b;
  if (o.wings) g.layer(c => both(c, () => { for (const a of [-.5, -.15, .2]) { c.save(); c.translate(60, -340); c.rotate(a + .08 * Math.sin(t * 9)); c.beginPath(); c.ellipse(190, -20, 190, 44, 0, 0, TAU); c.fill(); c.restore(); } }), .8);
  g.layer(c => { limb(c, [[0, -340], [0, HY + 10]], 130, 90); c.fill(half([[0, -410 + b], [76, -412 + b], [150, -372 + b], [172, -300], [126, -210], [142, -140], [80, -84], [0, -70]]));
    both(c, k => { const z = 16 * Math.sin(t * .9 + k); limb(c, [[70, -130], [160, -150], [138, -60], [176, 0]], 0, 0, {w: u => 88 - 56 * u + 16 * Math.sin(u * 9)}); claws(c, 176, -14, 44, 1, 3); fringe(c, [[172, -168], [176, -110], [156, -50]], 26, 4, {side: 1, lean: .5});
      limb(c, [[130, -350 + b], [262, -330], [330, -470 + z]], 0, 0, {w: u => 84 - 34 * u + 18 * Math.sin(u * 9)}); c.fill(curve([[300, -480 + z], [344, -512 + z], [410, -450 + z], [428, -330 + z], [372, -170 + z, 1], [384, -300 + z], [352, -400 + z]])); for (let q = 0; q < 5; q++) c.fill(poly([[366 - q * 1, -400 + z + q * 34], [336 + q * 4, -376 + z + q * 36], [376 - q * 1, -372 + z + q * 34]])); fringe(c, [[180, -356 + b], [270, -350], [350, -500 + z]], 26, 6, {side: 1, lean: .5});
      if (o.arms4) { limb(c, [[120, -250], [236, -200], [270, -110 + z]], 34, 14); claws(c, 270, -120 + z, 34, 1, 3); } fringe(c, [[80, -412 + b], [160, -372 + b], [180, -290]], 38, 5, {side: 1, lean: .3}); }); }, .06, 1, [[-70, -330, 76, .32, 56], [70, -330, 76, .32, 56], [0, -230, 100, .22], [-280, -350, 50, .22], [280, -350, 50, .22]]);
  g.line(c => { for (let k = 0; k < 7; k++) { const w = [130, 120, 104, 92, 90, 84, 62][k]; c.beginPath(); c.moveTo(-w, -330 + k * 34); c.quadraticCurveTo(0, -296 + k * 34, w, -330 + k * 34); c.stroke(); } }, .24, 4);
  g.layer(c => at(c, 0, HY, 1.3, q => { q.fill(half([[0, -50], [34, -56], [70, -48], [98, -14, 1], [72, 16], [40, 34], [22, 58], [0, 62]])); both(q, () => { limb(q, [[26, 30], [66, 60], [48, 96], [14, 108]], 26, 0); limb(q, [[20, -50], [52, -120], [130, -150]], 8, 2); }); if (o.beak) q.fill(half([[0, 0], [30, 6], [20, 66], [0, 132, 1]])); }), 0, 1, [[0, HY - 40, 46, .3], [0, HY + 40, 30, .2]]);
  for (const [x, y, r] of [[42, -454, 15], [82, -450, 8], [20, -424, 6]]) { g.eye(-x, y + b, r, .3, {pupil: r > 9 ? 1 : 0}); g.eye(x, y + b, r, -.3, {pupil: r > 9 ? 1 : 0}); }
});
/* ---------- великаны и громилы ---------- */
F('giant', (g, t, o) => {
  const b = 5 * Math.sin(t * .8), two = o.heads === 2;
  const H1 = q => {
    if (o.hair) both(q, s => { limb(q, [[20, -60], [66, -30], [72, 50], [96 + 5 * Math.sin(t), 130]], 60, 10); fringe(q, [[40, -72], [84, -20], [92, 70]], 22, 6, {side: 1, lean: .9}); });
    q.fill(half([[0, -80], [34, -76], [56, -46], [58, -14], [68, 0], [60, 34], [44, 64], [26, 84], [0, 90]])); q.fill(half([[0, -30], [30, -34], [62, -24], [58, -8], [0, -10]]));
    if (o.beard) { q.fill(half([[0, 16], [58, 8], [74, 60], [54, 130], [26, 186], [0, 206, 1]])); both(q, s => fringe(q, [[66, 20], [74, 74], [50, 140], [16, 192]], 24, 8, {side: 1, lean: .9})); }
    if (o.horns) both(q, () => horns[o.horns](q)); if (o.crown) for (let k = -2; k < 3; k++) q.fill(poly([[k * 22 - 14, -62 + Math.abs(k) * 7], [k * 25, -122 + Math.abs(k) * 14], [k * 22 + 14, -62 + Math.abs(k) * 7]]));
    if (o.helm) { q.fill(half([[0, -112], [46, -94], [70, -34], [70, -10], [14, -14], [10, 26], [0, 30]])); both(q, () => limb(q, [[56, -52], [112, -74], [130, -140]], 28, 0)); } };
  const HY = -500 + b;
  g.layer(c => { limb(c, [[0, -360], [0, HY + 20]], 150, 120);
    c.fill(half([[0, -450 + b], [70, -444 + b], [168, -420 + b], [252, -374 + b], [262, -300], [214, -210], [196, -110], [226, 30, 1], [0, 30]]));
    both(c, k => { const z = 6 * Math.sin(t * .8 + k); if (o.raise && k > 0) { limb(c, [[210, -360 + b], [350, -400], [400, -560 + z]], 0, 0, {w: u => 128 - 44 * u + 22 * Math.sin(u * 7)}); at(c, 404, -580 + z, 1, q => { dot(q, 0, 0, 56, 50); limb(q, [[-60, 40], [70, -110]], 34, 60); }); } else { limb(c, [[214, -352 + b], [322, -260], [296, -120], [312, 10 + z]], 0, 0, {w: u => 136 - 48 * u + 20 * Math.sin(u * 7)}); at(c, 312, 14 + z, 1, q => { dot(q, 0, 0, 52, 46); }); } if (o.fur) { fringe(c, [[70, -450 + b], [180, -424 + b], [286, -340 + b]], 46, 10, {side: 1, lean: .7}); fringe(c, [[370, -270], [346, -150], [352, -40]], 24, 7, {side: 1, lean: .8}); } });
    if (o.belt !== 0) both(c, () => fringe(c, [[0, -60], [90, -64], [196, -84]], 60, 6, {side: -1, lean: 0})); }, .1, 1, [[-96, -340, 110, .3, 74], [96, -340, 110, .3, 74], [-262, -330, 74, .34], [262, -330, 74, .34], [0, -210, 120, .16], [-306, -170, 50, .24, 90], [306, -170, 50, .24, 90], [0, -430, 80, .14]]);
  g.line(c => { both(c, () => { c.beginPath(); c.moveTo(16, -420); c.quadraticCurveTo(80, -402, 150, -414); c.moveTo(12, -286); c.quadraticCurveTo(100, -258, 176, -320); c.stroke(); }); }, .13, 6);
  const heads = two ? [[-92, HY - 8, -.16], [92, HY - 8, .16]] : [[0, HY - 20, 0]];
  heads.forEach(([x, y, r]) => { g.layer(c => at(c, x, y, two ? 1 : 1.2, H1, r), 0, 1, [[x, y - 44, 44, .32], [x - 34, y + 20, 26, .22], [x + 34, y + 20, 26, .22], [x, y + 34, 24, .2]]);
    const s = two ? 1 : 1.2; g.line(c => at(c, x, y, s, () => { c.beginPath(); c.moveTo(-9, 4); c.lineTo(-13, 26); c.lineTo(0, 32); c.lineTo(13, 26); c.lineTo(9, 4); c.moveTo(-26, 54); c.quadraticCurveTo(0, 46, 26, 54); c.stroke(); }, r), .34, 2.6);
    if (o.one) g.eye(x, y - 8, 20, 0, {round: 1}); else { g.eye(x - 25 * s, y - 2, 9, .3, {p: x}); g.eye(x + 25 * s, y - 2, 9, -.3, {p: x}); } });
  if (o.flame) fire(g, 0, HY - 80, 210, 200, t, 5, 1); if (o.storm) for (let k = 0; k < 2; k++) if ((t * 1.3 + k * .5) % 1 < .16) g.line(c => { const r = rng(((t * 1.3 + k * .5) | 0) * 7 + k); let x = (k ? 1 : -1) * (380 + r() * 120), y = -640; c.beginPath(); c.moveTo(x, y); while (y < -20) { x += (r() - .5) * 90; y += 40 + r() * 40; c.lineTo(x, y); } c.stroke(); }, .9, 4);
  g.mist(-150, 150, .5, 9); g.layer(c => { const r = rng(6); for (let k = 0; k < 40; k++) { const x = -780 + k * 39 + r() * 26; K.pine(c, x, 40, 40 + r() * 92); } c.fillRect(-800, 30, 1600, 60); }, 0, .16);
}, {low: 4});
F('troll', (g, t, o) => {                              // тролль, огр, йети, оборотень: o.head — звериная голова
  const b = 6 * Math.sin(t), hd = o.head || (o.ape ? 'ape' : null), HY = -384 + b, furry = o.shag || o.ape || hd;
  g.layer(c => { limb(c, [[0, -320], [0, HY + 20]], 170, 110); c.fill(half([[0, -424 + b], [84, -428 + b], [176, -392 + b], [204, -320], [178, -210], [150, -140], [0, -110]]));
    both(c, k => { const z = 9 * Math.sin(t * .9 + k * 2); limb(c, [[70, -170], [128, -100], [100, 0]], 0, 0, {w: u => 128 - 62 * u + 12 * Math.sin(u * 7)}); claws(c, 104, -16, 40, 1, 4);
      limb(c, [[164, -356 + b], [286, -270], [262, -150], [306 + z, -40]], 0, 0, {w: u => 118 - 58 * u + 24 * Math.sin(u * 8)}); claws(c, 308 + z, -52, o.ape ? 44 : 66, 1, 5);
      if (furry) { fringe(c, [[40, -430 + b], [150, -412 + b], [250, -330 + b], [330, -230]], 44, 13, {side: 1, lean: .8, seed: 4}); fringe(c, [[320, -210], [300, -130], [330 + z, -60]], 30, 6, {side: 1, lean: .9}); fringe(c, [[196, -250], [170, -170], [176, -110], [134, -40]], 24, 8, {side: 1, lean: .8}); }
      else { for (const [x, y, r] of [[196, -400 + b, 20], [240, -352 + b, 15], [286, -262, 13]]) dot(c, x, y, r); } });
    if (!furry && o.belt !== 0) both(c, () => fringe(c, [[0, -112], [80, -118], [160, -150]], 56, 6, {side: -1, lean: .1})); }, .06, 1, [[-86, -330, 86, .3, 62], [86, -330, 86, .3, 62], [-206, -330, 58, .34], [206, -330, 58, .34], [0, -230, 90, .2], [-272, -190, 40, .24, 70], [272, -190, 40, .24, 70]]);
  g.line(c => both(c, () => { c.beginPath(); c.moveTo(8, -276); c.quadraticCurveTo(80, -246, 150, -296); c.moveTo(150, -240); c.quadraticCurveTo(110, -214, 96, -190); c.stroke(); }), .14, 5);
  if (o.fat) g.layer(c => dot(c, 0, -216, 158, 128), 0, .3, [[0, -250, 110, .28]]);
  const hs = hd ? 1.3 : o.fat ? 1.36 : 1.24;
  g.layer(c => at(c, 0, HY, hs, q => { if (hd) { head(q, hd); both(q, s => fringe(q, [[HEAD[hd].p[Math.min(6, HEAD[hd].p.length - 3)][0] - 10, 0], [60, 50], [34, 86]], 30, 6, {side: 1, lean: .9})); } else { q.fill(half([[0, -78], [36, -74], [56, -42], [122, -70, 1], [82, -10], [66, 6], [64, 42], [36, 76], [0, 82]])); limb(q, [[0, -14], [10, 26], [4, 56]], 20, 30); if (o.hair) for (let k = -4; k < 5; k++) limb(q, [[k * 10, -58], [k * 19, -112], [k * 34 + 6 * Math.sin(t + k), -138 + Math.abs(k) * 12]], 18, 0); } both(q, () => { if (o.tusks !== 0 && !hd) limb(q, [[28, 60], [44, 46], [40, 12]], 14, 0); }); if (o.horns) both(q, () => horns[o.horns](q)); }), 0, 1, [[0, HY - 56, 46, .3], [-46, HY + 20, 28, .24], [46, HY + 20, 28, .24], [4, HY + 54, 20, .3]]);
  if (hd) face(g, hd, 0, HY, hs); else { g.line(c => at(c, 0, HY, hs, () => { c.beginPath(); c.moveTo(-42, 62); c.quadraticCurveTo(0, 48, 42, 62); c.moveTo(-48, -28); c.quadraticCurveTo(-28, -34, -10, -18); c.moveTo(48, -28); c.quadraticCurveTo(28, -34, 10, -18); c.stroke(); }), .4, 3); g.eye(-34, HY - 12, 10, .35); g.eye(34, HY - 12, 10, -.35); }
});
/* ---------- исчадия ---------- */
F('demon', (g, t, o) => {
  const b = 5 * Math.sin(t * .9), hd = o.head, HY = -462 + b;
  if (o.wings !== 0) { g.layer(c => both(c, () => batwing(c, 1.02, Math.sin(t) * 22)), .5, 1, [[-330, -370, 250, .16], [330, -370, 250, .16]]); g.line(c => both(c, () => bones(c, 1.02, Math.sin(t) * 22)), .2, 4); }
  if (o.tail !== 0) g.layer(c => { limb(c, [[40, -120], [170, -30], [290, -70], [330, -190], [300, -250]], 42, 7); c.fill(poly([[296, -240], [282, -312], [336, -262], [312, -232]])); }, .3, .8);
  g.layer(c => { limb(c, [[0, -360], [0, HY + 20]], 120, 96); c.fill(half([[0, -430 + b], [70, -428 + b], [150, -404 + b], [196, -352 + b], [176, -270], [112, -190], [108, -130], [0, -110]]));
    both(c, k => { const z = 10 * Math.sin(t + k); if (o.hoof) { limb(c, [[66, -160], [130, -96], [84, -40], [104, 0]], 0, 0, {w: u => 118 - 82 * u + 14 * Math.sin(u * 6)}); c.fill(poly([[70, 6], [88, -30], [122, -30], [138, 6]])); fringe(c, [[180, -130], [150, -60], [128, -30]], 26, 5, {side: 1, lean: .8}); } else { limb(c, [[62, -150], [112, -90], [92, 0]], 0, 0, {w: u => 112 - 62 * u + 12 * Math.sin(u * 7)}); claws(c, 92, -14, 38, 1, 4); }
      limb(c, [[156, -360 + b], [268, -300], [250, -190 + z * .4], [322, -120 + z]], 0, 0, {w: u => 100 - 62 * u + 20 * Math.sin(u * 8)}); claws(c, 324, -128 + z, 62, 1, 5); fringe(c, [[60, -430 + b], [150, -410 + b], [220, -350 + b]], 34, 5, {side: 1, lean: .6}); }); }, .06, 1, [[-78, -346, 78, .4, 56], [78, -346, 78, .4, 56], [-186, -340, 56, .36], [186, -340, 56, .36], [0, -250, 60, .22, 90], [-266, -240, 40, .26, 60], [266, -240, 40, .26, 60], [-100, -90, 46, .2, 70], [100, -90, 46, .2, 70]]);
  g.line(c => both(c, () => { c.beginPath(); c.moveTo(6, -304); c.quadraticCurveTo(70, -276, 134, -328); c.moveTo(8, -262); c.quadraticCurveTo(34, -254, 56, -262); c.moveTo(8, -226); c.quadraticCurveTo(32, -218, 52, -226); c.moveTo(8, -190); c.quadraticCurveTo(28, -182, 46, -190); c.stroke(); }), .2, 4);
  if (o.fat) g.layer(c => dot(c, 0, -210, 176, 150), 0, .4, [[0, -240, 120, .3]]);
  g.layer(c => at(c, 0, HY - 10, 1.3, q => { both(q, () => horns[o.horns || 'ram'](q)); if (hd) head(q, hd); else { q.fill(half([[0, -60], [32, -60], [52, -34], [84, -44, 1], [56, -2], [52, 28], [34, 52], [22, 76], [0, 88, 1]])); both(q, () => limb(q, [[20, 60], [23, 82]], 9, 0)); } }), 0, 1, [[0, HY - 58, 44, .3], [-36, HY + 14, 26, .24], [36, HY + 14, 26, .24], [0, HY + 60, 26, .2]]);
  if (hd) face(g, hd, 0, HY - 10, 1.3); else { g.eye(-28, HY - 18, 10, .5); g.eye(28, HY - 18, 10, -.5); g.line(c => at(c, 0, HY - 10, 1.3, () => { c.beginPath(); c.moveTo(-8, 4); c.lineTo(-10, 20); c.moveTo(8, 4); c.lineTo(10, 20); c.moveTo(-34, 32); for (let k = -5; k <= 5; k++) c.lineTo(k * 6, 40 + (k % 2 ? 9 : 0) - Math.abs(k) * 1.6); c.stroke(); }), .5, 2.6); }
  if (o.flame) { fire(g, 0, HY - 60, 200, 250, t, 5); fire(g, -330, -120, 90, 150, t, 6, .8); fire(g, 330, -120, 90, 150, t, 9, .8); fire(g, -190, -400, 120, 130, t, 7, .5); fire(g, 190, -400, 120, 130, t, 8, .5); }
});
F('imp', (g, t, o) => {
  const y = -96 + 16 * Math.sin(t * 1.6), f = Math.sin(t * 7) * 40;
  g.layer(c => both(c, () => { c.save(); c.translate(0, y); batwing(c, .84, f); c.restore(); }), .45, 1, [[-250, y - 300, 190, .16], [250, y - 300, 190, .16]]); g.line(c => both(c, () => { c.save(); c.translate(0, y); bones(c, .84, f); c.restore(); }), .2, 4);
  g.layer(c => { c.save(); c.translate(0, y); limb(c, [[14, -80], [70, 40], [170, 60], [230, -30], [214, -90]], 26, 5); c.fill(poly([[212, -80], [200, -146], [250, -104], [226, -78]]));
    c.fill(half([[0, -250], [56, -246], [92, -214], [70, -150], [52, -110], [66, -70], [0, -56]])); both(c, k => { limb(c, [[42, -100], [92, -50], [52, -6], [70, 40]], 0, 0, {w: u => 62 - 42 * u + 8 * Math.sin(u * 8)}); claws(c, 70, 34, 30, 1, 3); limb(c, [[74, -222], [146, -170], [124, -110], [160, -70 + 8 * Math.sin(t * 2 + k)]], 0, 0, {w: u => 46 - 26 * u + 8 * Math.sin(u * 8)}); claws(c, 160, -76 + 8 * Math.sin(t * 2 + k), 38, 1, 4); }); c.restore(); }, .08, 1, [[0, y - 190, 60, .3], [0, y - 100, 44, .2]]);
  g.layer(c => at(c, 0, y - 300, 1.4, q => { both(q, () => { q.fill(poly([[40, -16], [104, -44], [168, -84], [110, 4], [50, 34]])); limb(q, [[22, -46], [48, -88], [36, -132], [52, -160]], 20, 0); }); q.fill(half([[0, -58], [36, -54], [56, -22], [52, 14], [32, 40], [14, 74], [0, 84, 1]])); }), 0, 1, [[0, y - 350, 40, .32], [-46, y - 280, 24, .26], [46, y - 280, 24, .26]]);
  g.eye(-32, y - 310, 14, .4); g.eye(32, y - 310, 14, -.4); g.line(c => { c.beginPath(); c.moveTo(-46, y - 262); for (let k = -5; k <= 5; k++) c.lineTo(k * 8.6, y - 246 + (k % 2 ? 10 : 0) - Math.abs(k) * 2.4); c.stroke(); }, .7, 3);
});
/* ---------- нежить ---------- */
F('lich', (g, t, o) => {
  const b = 6 * Math.sin(t * .8), HY = -462 + b;
  g.line(c => { c.save(); c.translate(0, -420); c.rotate(t * .12); for (const r of [286, 246]) { c.beginPath(); c.arc(0, 0, r, 0, TAU); c.stroke(); } for (let k = 0; k < 12; k++) { c.rotate(TAU / 12); c.beginPath(); c.arc(0, -266, 7, 0, TAU); c.moveTo(-26, -266); c.lineTo(-13, -258); c.lineTo(-24, -252); c.moveTo(26, -266); c.lineTo(13, -272); c.stroke(); } c.beginPath(); for (let k = 0; k <= 7; k++) { const a = k * 3 / 7 * TAU; c.lineTo(Math.cos(a) * 246, Math.sin(a) * 246); } c.stroke(); c.restore(); }, .34, 3);
  const w = 8 * Math.sin(t * .9), tail = []; for (let k = 0; k < 13; k++) { const x = 250 - k * 41.6; tail.push([x + 5 * Math.sin(t + k), (k % 2 ? -34 : 14) + 7 * Math.sin(t * 1.3 + k * 2), k % 2 ? 0 : 1]); }
  g.layer(c => { limb(c, [[0, -380], [0, HY + 30]], 70, 44); c.fill(curve([[0, -430 + b], [60, -428 + b], [128, -396 + b], [142, -320], [112, -230], [150, -110], ...tail, [-150, -110], [-112, -230], [-142, -320], [-128, -396 + b], [-60, -428 + b]]));
    both(c, k => { const z = 14 * Math.sin(t * .9 + k * 2); limb(c, [[100, -372 + b], [204, -350], [276, -452 + z]], 0, 0, {w: u => 76 + 22 * u}); c.fill(curve([[210, -390 + z * .5], [300, -470 + z], [346, -420 + z], [352, -300 + z + w], [336, -190 + z, 1], [306, -250 + z + w], [280, -176 + z, 1], [250, -260 + z], [216, -230, 1], [190, -310]])); limb(c, [[286, -460 + z], [296, -510 + z]], 26, 22); for (let q = 0; q < 5; q++) limb(c, [[288 + q * 5, -508 + z], [268 + q * 15, -548 + z - Math.sin(q * .8) * 14], [256 + q * 24, -590 + z - Math.sin(q * .8) * 10]], 11, 2);
      c.fill(poly([[40, -430 + b], [96, -500 + b], [128, -396 + b]])); fringe(c, [[70, -432 + b], [140, -396 + b], [156, -340]], 40, 5, {side: 1, lean: .3}); }); }, .06, 1, [[-70, -372, 60, .26, 40], [70, -372, 60, .26, 40], [-290, -390, 50, .22, 70], [290, -390, 50, .22, 70]]);
  g.line(c => both(c, s => { for (const [x0, x1, x2] of [[14, 20, 26], [44, 52, 82], [80, 84, 140], [104, 112, 200]]) { c.beginPath(); c.moveTo(x0, -330); c.quadraticCurveTo(x1, -190, x2 + 4 * Math.sin(t + x0 + s), -20); c.stroke(); } for (const x of [236, 270, 312]) { c.beginPath(); c.moveTo(x, -400); c.lineTo(x - 4, -270); c.stroke(); } }), .16, 5);
  g.line(c => { c.beginPath(); c.moveTo(-54, -424 + b); c.lineTo(0, -330); c.lineTo(54, -424 + b); c.moveTo(0, -330); c.lineTo(0, -40); c.stroke(); dot(c, 0, -322, 9, 13); }, .4, 3);
  g.layer(c => at(c, 0, HY - 6, 1.3, q => { if (o.crown !== 0) { q.fill(half([[0, -58], [50, -52], [58, -26], [0, -30]])); for (let k = -3; k < 4; k++) q.fill(poly([[k * 17 - 10, -46 + Math.abs(k) * 4], [k * 22, -130 + Math.abs(k) * 18], [k * 17 + 10, -46 + Math.abs(k) * 4]])); } if (o.hood) q.fill(half([[0, -112], [50, -84], [82, -16], [86, 60], [60, 96], [0, 104]])); q.fill(half([[0, -62], [38, -56], [56, -26], [54, 0], [46, 16], [30, 24], [28, 54], [16, 66], [0, 68]])); }), 0, 1, [[0, HY - 66, 40, .3], [-46, HY + 14, 20, .3], [46, HY + 14, 20, .3], [0, HY + 66, 20, .24]]);
  g.raw((c, a) => { c.fillStyle = `rgba(0,0,0,${.9 * a})`; at(c, 0, HY - 6, 1.3, q => { both(q, () => q.fill(curve([[10, -14], [26, -22], [42, -12], [38, 4], [20, 6]]))); q.fill(poly([[-7, 26], [0, 10], [7, 26], [0, 22]])); }); });
  g.line(c => at(c, 0, HY - 6, 1.3, () => { for (let k = -4; k < 5; k++) { c.beginPath(); c.moveTo(k * 5.4, 36); c.lineTo(k * 5, 54); c.stroke(); } c.beginPath(); c.moveTo(-26, 45); c.lineTo(26, 45); c.stroke(); }), .5, 2.2);
  for (const [x, k] of [[-300, 0], [300, 1]]) { const z = 14 * Math.sin(t * .9 + k * 2), y = -640 + z; g.glow(x, y, 150 + 14 * Math.sin(t * 5 + k), g.P.light, .8); g.glow(x, y, 40, tint(g.P.light, .7), 1); }
  g.eye(-33, HY - 16, 7, 0, {wide: 1, pupil: 0}); g.eye(33, HY - 16, 7, 0, {wide: 1, pupil: 0, p: 0});
});
F('horde', (g, t, o) => {
  const r = rng(o.bones ? 9 : 4); let E = [];
  const one = (c, x, y, s, k, v) => { const l = .1 * Math.sin(t * .9 + k * 1.7) + v[0], a = 7 * Math.sin(t * 1.4 + k), hx = v[1], tilt = v[2]; at(c, x, y, s, q => {
    if (o.bones) { limb(q, [[0, -196], [6, -140], [2, -92]], 11, 11); for (let z = 0; z < 6; z++) for (const d of [-1, 1]) limb(q, [[2 * d, -186 + z * 14], [d * (34 - z * 2.4), -184 + z * 15], [d * (24 - z * 2), -170 + z * 15]], 7, 5, {n: 8}); limb(q, [[-40, -192], [0, -200], [40, -192]], 10, 10); limb(q, [[40, -192], [58, -140], [96 + v[3] * 20, -150 + a]], 10, 7); limb(q, [[-40, -192], [-58, -136], [-50, -76 + a]], 10, 7); claws(q, 98 + v[3] * 20, -152 + a, 20, 1, 4); limb(q, [[-24, -92], [0, -82], [24, -92]], 17, 17); for (const d of [-1, 1]) { limb(q, [[d * 16, -84], [d * 24, -42], [d * 18, 4]], 13, 8); limb(q, [[d * 18, 2], [d * 18 + 18, 6]], 9, 6); }
      at(q, hx, -232, 1, z => { z.fill(half([[0, -32], [20, -29], [28, -8], [22, 6], [14, 12], [14, 24], [0, 26]])); }, tilt); }
    else { q.fill(curve([[-46, -186], [-20, -204], [18, -204], [44, -188], [46, -130], [34, -78], [48, 6, 1], [16, 6, 1], [4, -56], [-14, 6, 1], [-46, 6, 1], [-34, -80], [-48, -130]])); limb(q, [[38, -180], [80, -156 + a], [122 + v[3] * 20, -170 + a * 2]], 28, 13); claws(q, 124 + v[3] * 20, -176 + a * 2, 24, 1, 4); limb(q, [[-38, -178], [-70, -124], [-58, -66 + a]], 28, 13); claws(q, -58, -72 + a, 22, -1, 4); fringe(q, [[-44, -92], [0, -84], [44, -92]], 34, 6, {side: -1, lean: .1, seed: k + 2}); fringe(q, [[46, -164], [100, -148 + a]], 26, 4, {side: -1, lean: .2, seed: k + 5}); limb(q, [[0, -200], [hx, -226]], 26, 24);
      at(q, hx, -238, 1, z => { z.fill(curve([[-24, -10], [-18, -32], [4, -38], [24, -26], [27, 0], [18, 14], [20, 28], [2, 34], [-12, 26], [-18, 10]])); fringe(z, [[-24, -14], [-10, -36], [18, -34]], 15, 6, {side: 1, lean: -.5, seed: k + 3}); }, tilt); } }, l); return [l, hx, tilt]; };
  [[8, .84, -30, .7], [7, 1.12, -8, .32], [5, 1.42, 16, 0]].forEach(([n, s, y, far], i) => { const X = Array.from({length: n}, (_, k) => [-600 + (k + .5) * 1200 / n + (r() - .5) * 80, y + (r() - .5) * 16, s * (.86 + r() * .26), k + i * 9, [(r() - .5) * .22, (r() - .5) * 26, (r() - .5) * .7, r()]]); if (i === 2) X.splice(2, 1, [0, 18, o.lead ? 2 : 1.7, 40, [.02, 6, .12, .6]]);
    E = E.filter(e => !X.some(([x, yy, q, k, v]) => { const l = .1 * Math.sin(t * .9 + k * 1.7) + v[0], u = (yy - e[1]) / q, z = (e[0] - x) / q - u * Math.sin(l); return u < 200 && Math.abs(z) < 58 || Math.hypot(z - v[1], u - 236) < 40 || u > 130 && u < 205 && Math.abs(z) < 130; }));
    g.layer(c => X.forEach(v => one(c, ...v)), far, i === 0 ? .6 : 1); X.forEach(([x, yy, q, k, v]) => { const l = .1 * Math.sin(t * .9 + k * 1.7) + v[0], hy = o.bones ? -240 : -242, ex = x + (v[1] * Math.cos(l) - hy * Math.sin(l)) * q, ey = yy + (v[1] * Math.sin(l) + hy * Math.cos(l)) * q, w = 10.5 * q; for (const d of [-1, 1]) E.push([ex + d * w * Math.cos(l + v[2]), ey + d * w * Math.sin(l + v[2]), (o.bones ? 3 : 2.6) * q, d * -.2, {wide: 1, pupil: 0, p: k}]); }); if (i < 2) g.mist(-80, 170, .5, 7 + i); });
  E.forEach(e => g.eye(...e));
});
F('ghost', (g, t, o) => {
  const b = 16 * Math.sin(t * .8), n = 11;
  if (o.many) g.layer(c => { for (const [x, y, s] of [[-400, -80, .5], [-250, -200, .4], [290, -190, .42], [430, -70, .54]]) at(c, x, y + 12 * Math.sin(t + x), s, q => q.fill(half([[0, -470], [60, -440], [110, -320], [130, -180], [120, -60, 1], [80, -100], [50, -20, 1], [20, -80], [0, -30, 1]]))); }, 1.2);
  const tail = Array.from({length: n}, (_, k) => { const x = 200 - k * 400 / (n - 1); return [x + 16 * Math.sin(t * 1.3 + k), (k % 2 ? -110 : 10) + 24 * Math.sin(t * 1.7 + k * 1.3), k % 2 ? 0 : 1]; });
  g.layer(c => c.fill(curve([[0, -540 + b], [58, -520 + b], [84, -440 + b], [150, -380 + b], [180, -240], [214, -110], ...tail, [-214, -110], [-180, -240], [-150, -380 + b], [-84, -440 + b], [-58, -520 + b]])), .34);
  g.layer(c => both(c, k => { const z = 20 * Math.sin(t * .9 + k * 2); limb(c, [[110, -390 + b], [220, -400], [330, -330 + z]], 58, 40); for (let q = 0; q < 5; q++) limb(c, [[240 + q * 20, -390 + q * 8 + z * .5], [236 + q * 18, -320 + z], [226 + q * 14 + 8 * Math.sin(t * 2 + q), -230 + z - q * 6]], 26, 0); for (let q = 0; q < 4; q++) limb(c, [[332, -336 + z], [366, -340 + z + q * 14], [392, -316 + z + q * 24]], 11, 2); }), .24);
  g.raw((c, a) => { c.globalAlpha = a; const q = c.createRadialGradient(0, -455 + b, 6, 0, -455 + b, 70); q.addColorStop(0, 'rgba(0,0,0,.95)'); q.addColorStop(.7, 'rgba(0,0,0,.8)'); q.addColorStop(1, 'rgba(0,0,0,0)'); c.fillStyle = q; dot(c, 0, -455 + b, 54, 72); c.fillStyle = '#000'; dot(c, 0, -420 + b, 12 + 3 * Math.sin(t), 26 + 6 * Math.sin(t * .7)); });
  g.glow(0, -260, 330, g.P.light, .22); g.eye(-20, -474 + b, 9, .3, {pupil: 0}); g.eye(20, -474 + b, 9, -.3, {pupil: 0});
});
F('vampire', (g, t, o) => {
  const b = 4 * Math.sin(t * .9), w = 16 * Math.sin(t * .8), HY = -484 + b;
  g.layer(c => { const r = rng(3); for (let k = 0; k < 24; k++) { const q = t * (.2 + r() * .2) + r() * 9, R = 260 + r() * 380, x = Math.cos(q) * R, y = -450 + Math.sin(q * 1.7) * 190, s = 10 + r() * 16, f = Math.sin(t * 13 + k) * s * .7; c.fill(curve([[x, y - 3, 1], [x - s, y - f, 1], [x - s * 2.1, y + f * .4, 1], [x - s * 1.1, y + 5], [x, y + 9, 1], [x + s * 1.1, y + 5], [x + s * 2.1, y + f * .4, 1], [x + s, y - f, 1]])); } }, .3);
  g.layer(c => both(c, k => { c.fill(curve([[0, -430 + b, 1], [90, -420 + b], [210, -430 + b], [350, -470 + w, 1], [372, -330 + w], [330, -190 + w], [356, -70 + w, 1], [280, -110 + w], [250, 4, 1], [190, -40], [140, 14, 1], [60, -10], [0, 14, 1]])); limb(c, [[330, -462 + w], [356, -478 + w]], 26, 20); claws(c, 352, -470 + w, 40, 1, 5); }), .16, 1, [[-230, -330, 120, .22], [230, -330, 120, .22]]); g.line(c => both(c, () => { for (const [x, y] of [[372, -330], [340, -200], [270, -100], [180, -40]]) { c.beginPath(); c.moveTo(80, -410 + b); c.quadraticCurveTo(x * .7, y - 90 + w * .5, x - 14, y + w); c.stroke(); } }), .2, 4);
  g.layer(c => { limb(c, [[0, -400], [0, HY + 30]], 50, 44); c.fill(half([[0, -424 + b], [60, -420 + b], [98, -388 + b], [82, -290], [60, -230], [72, -110], [64, 6, 1], [10, 6, 1], [4, -120], [0, -120]])); both(c, () => { c.fill(curve([[14, -420 + b, 1], [50, -470 + b], [106, -540 + b, 1], [112, -440 + b], [80, -380 + b, 1]])); }); if (o.lady) c.fill(half([[0, -240], [58, -236], [90, -120], [150, 12, 1], [60, -4], [0, 10]])); }, .02, 1, [[-40, -350, 50, .3], [40, -350, 50, .3], [0, -200, 40, .2, 90]]);
  g.line(c => { both(c, () => { c.beginPath(); c.moveTo(50, -410 + b); c.lineTo(10, -320); c.lineTo(30, -230); c.stroke(); }); c.beginPath(); c.arc(0, -372 + b, 9, 0, TAU); c.moveTo(-26, -390 + b); c.lineTo(0, -380 + b); c.lineTo(26, -390 + b); for (let k = 0; k < 4; k++) { c.moveTo(3, -300 + k * 24); c.arc(0, -300 + k * 24, 3, 0, TAU); } c.stroke(); }, .5, 3);
  g.layer(c => at(c, 0, HY, 1.3, q => { q.fill(half([[0, -52], [28, -52], [42, -26], [40, 4], [28, 32], [12, 56], [0, 60]])); both(q, k => { q.fill(poly([[36, -12], [64, -40], [40, 14]])); if (o.lady) limb(q, [[26, -40], [54, 10], [50, 80], [66 + 3 * Math.sin(t + k), 140]], 36, 4); }); }), 0, 1, [[-34, HY + 16, 18, .3], [34, HY + 16, 18, .3], [0, HY + 60, 18, .24]]); g.line(c => at(c, 0, HY, 1.3, () => { c.beginPath(); c.moveTo(-34, -20); c.quadraticCurveTo(-18, -38, 0, -18); c.quadraticCurveTo(18, -38, 34, -20); c.moveTo(-14, 30); c.quadraticCurveTo(0, 36, 14, 30); c.moveTo(-9, 32); c.lineTo(-7, 42); c.lineTo(-5, 33); c.moveTo(9, 32); c.lineTo(7, 42); c.lineTo(5, 33); c.moveTo(-4, 8); c.lineTo(-6, 18); c.moveTo(4, 8); c.lineTo(6, 18); c.stroke(); }), .7, 2.2); g.eye(-22, HY - 8, 9, .32); g.eye(22, HY - 8, 9, -.32);
});
F('mummy', (g, t, o) => {
  const a = 8 * Math.sin(t * .9), HY = -476, wrap = (c, x, y, l, k) => limb(c, [[x, y], [x + 34 + 10 * Math.sin(t * 1.4 + k), y + l * .5], [x + 14 + 24 * Math.sin(t * 1.4 + k + 1), y + l]], 13, 5);
  g.layer(c => { limb(c, [[0, -400], [0, HY + 20]], 74, 66); c.fill(half([[0, -420], [60, -414], [126, -382], [130, -300], [92, -200], [98, -140], [0, -120]])); both(c, k => { limb(c, [[54, -150], [74, -70], [62, 0]], 0, 0, {w: u => 92 - 40 * u + 6 * Math.sin(u * 14)}); limb(c, [[60, 0], [88, 6]], 26, 18); limb(c, [[112, -366], [186, -290 + a * k], [k > 0 ? 270 : 180, k > 0 ? -330 + a : -180 - a]], 0, 0, {w: u => 66 - 28 * u + 5 * Math.sin(u * 16)}); const X = k > 0 ? 272 : 180, Y = k > 0 ? -334 + a : -190 - a; claws(c, X, Y, 44, 1, 5); wrap(c, X - 34, Y + 10, 170, k); wrap(c, X - 80, Y + 40, 130, k + 2); wrap(c, 90, -190, 120, k + 4); }); }, .06, 1, [[-50, -340, 70, .3], [50, -340, 70, .3], [0, -210, 60, .2]]);
  g.line(c => { const r = rng(8); for (let k = 0; k < 22; k++) { const y = -408 + k * 19, w = y < -200 ? 108 - Math.abs(y + 330) * .16 : 90; c.beginPath(); c.moveTo(-w + r() * 10, y + (r() - .5) * 30); c.quadraticCurveTo(0, y + 14, w - r() * 10, y + (r() - .5) * 30); c.stroke(); } }, .22, 3.4);
  g.layer(c => { if (o.king) { c.fill(half([[0, -580], [70, -566], [112, -490], [140, -350, 1], [60, -340, 1], [50, -420], [0, -420]])); c.fill(curve([[-12, -566, 1], [-18, -610], [0, -640], [18, -610], [12, -566, 1]])); } at(c, 0, HY - 10, 1.3, q => q.fill(half([[0, -60], [36, -54], [50, -18], [44, 24], [24, 54], [0, 60]]))); if (o.king) limb(c, [[0, -400], [0, -330]], 24, 14); wrap(c, 40, HY + 20, 150, 7); }, 0, 1, [[0, HY - 60, 46, .34], [0, HY + 40, 30, .26]]);
  if (o.king) g.line(c => both(c, () => { for (let k = 0; k < 8; k++) { c.beginPath(); c.moveTo(70 + k * 5, -540 + k * 24); c.lineTo(100 + k * 5, -536 + k * 24); c.stroke(); } }), .6, 4); g.line(c => { for (const [y, d] of [[-524, 10], [-506, -8], [-452, 9], [-436, -10], [-420, 6]]) { c.beginPath(); c.moveTo(-60, y + d); c.quadraticCurveTo(0, y + 10, 60, y - d); c.stroke(); } }, .4, 3.4);
  g.raw((c, k) => { c.fillStyle = `rgba(0,0,0,${.9 * k})`; c.fill(curve([[-56, HY - 24], [0, HY - 14], [56, HY - 24], [54, HY + 2], [0, HY + 8], [-54, HY + 2]])); }); g.eye(-26, HY - 8, 9, .2, {pupil: 0}); g.eye(26, HY - 8, 9, -.2, {pupil: 0}); g.mist(-40, 160, .4, 6);
});
F('skull', (g, t, o) => {                               // пылающий череп, демилич
  const y = -340 + 16 * Math.sin(t * .9), j = 10 + 8 * Math.sin(t * 1.1); if (o.flame !== 0) { fire(g, 0, y - 60, 300, 300, t, 3); fire(g, -90, y - 40, 190, 230, t, 4); fire(g, 90, y - 40, 190, 230, t, 5); }
  g.layer(c => c.fill(half([[0, y + 90 + j], [70, y + 84 + j], [96, y + 56 + j, 1], [88, y + 150 + j], [40, y + 184 + j], [0, y + 188 + j]])), .1);
  g.layer(c => { c.fill(half([[0, y - 200], [96, y - 184], [168, y - 100], [172, y - 10], [128, y + 44], [112, y + 100], [60, y + 112], [0, y + 114]])); });
  g.raw((c, a) => { c.globalAlpha = a; c.fillStyle = 'rgba(0,0,0,.94)'; both(c, () => c.fill(curve([[26, y - 40], [80, y - 62], [124, y - 30], [104, y + 26], [50, y + 30]]))); c.fill(poly([[-22, y + 62], [0, y + 18], [22, y + 62], [0, y + 52]])); });
  g.line(c => { for (let k = -5; k < 6; k++) { c.beginPath(); c.moveTo(k * 17, y + 84); c.lineTo(k * 17, y + 112); c.moveTo(k * 15, y + 92 + j); c.lineTo(k * 15, y + 116 + j); c.stroke(); } c.beginPath(); c.moveTo(40, y - 190); c.lineTo(62, y - 130); c.lineTo(44, y - 100); c.stroke(); }, .55, 3);
  if (o.gems) for (let k = -2; k < 3; k++) g.glow(k * 36, y + 96, 22, [255, 120, 160], .8);
  g.eye(-74, y - 14, 19, .2, {wide: 1, pupil: 0}); g.eye(74, y - 14, 19, -.2, {wide: 1, pupil: 0});
});
Object.assign(Q, {HEAD, head, face, horns, feathers, fire, put: at, F});
})();
