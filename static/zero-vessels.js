/* Нулевая сессия на телевизоре: куда игроки бросают записки (настройка кампании, turntables/session_zero.py → VESSELS).
   Чаша нарисована в самой сцене (static/zero-scene.js), остальное — здесь, рисованными картинами на static/scene-kit.js:
     mimic  — сундук ловит записку языком и жуёт, потом выплёвывает все на стол;
     well   — записка падает в колодец звездой, звёзды кружат в луче над водой;
     fire   — записка сгорает, её искры висят над костром, на столе искры складываются в слова (слой Sparks);
     ravens — ворон прилетает с запиской в клюве и садится на ветку.
   Картина знает только счёт: сколько записок брошено. Ни слов, ни авторов у неё нет.
   Сцена зовёт: drop, take, reset — счёт; mix — перемешать; spit — записка вылетела; table — стол поверх картины. */
(function () {
  'use strict';
  const K = window.SceneKit;
  if (!K) return;
  const {W, H, TAU, S, mix, cl, smooth, rng, rgba, tint, add, curve, poly, fog, sky, glow, nebula, stars, star, moon, ridge, grad, motes} = K;
  const now = () => performance.now(), far = -1e7, GOLD = [255, 214, 140];
  const bez = (a, b, d, p) => { const u = 1 - p; return [u * u * a[0] + 2 * u * p * b[0] + p * p * d[0], u * u * a[1] + 2 * u * p * b[1] + p * p * d[1]]; };

  /* сложенная записка с печатью */
  function paper(c, x, y, s, a, k = 1) {
    if (k <= 0 || s <= 0) return;
    glow(c, x, y, 64 * s, [255, 226, 170], .5 * k);
    c.save(); c.translate(x, y); c.rotate(a); c.scale(s, s); c.globalAlpha = k;
    c.fillStyle = '#f4e6c6'; c.fillRect(-23, -15, 46, 30); c.fillStyle = 'rgba(150,106,66,.22)'; c.fill(poly([[-23, 15], [0, -1], [23, 15]]));
    c.strokeStyle = 'rgba(120,80,50,.6)'; c.lineWidth = 1.3; c.beginPath(); c.moveTo(-23, -15); c.lineTo(0, 3); c.lineTo(23, -15); c.moveTo(-23, 15); c.lineTo(-6, -1); c.moveTo(23, 15); c.lineTo(6, -1); c.stroke();
    c.fillStyle = '#a4303a'; c.beginPath(); c.arc(0, 2, 4.8, 0, TAU); c.fill(); c.restore();
  }
  /* записки в воздухе и сколько прошло с последнего события; без движения всё уже на месте */
  const flying = (d, ms) => d.notes.map((n, i) => ({n, i, p: (now() - n.at) / ms})).filter(x => x.p >= 0 && x.p < 1);
  const lastLanded = (d, ms) => Math.min(1e6, ...d.notes.map(n => now() - n.at - ms).filter(v => v >= 0));
  const lastSpit = d => Math.min(1e6, ...d.spits.map(v => now() - v).filter(v => v >= 0));
  const landed = (d, ms) => d.notes.filter(n => now() - n.at >= ms).length;
  const mixing = d => d.phase === 'mix' ? cl((now() - d.at) / d.ms) : 0;

  /** Столб света с мягкими краями: несколько узких клиньев друг в друге. */
  function shaft(c, y0, w0, y1, w1, col, a, x = 800) {
    add(c, () => { for (let k = 0; k < 9; k++) { const q = 1 - k * .085, g = c.createLinearGradient(0, y0, 0, y1); g.addColorStop(0, rgba(col, a / 6)); g.addColorStop(1, rgba(col, 0)); c.fillStyle = g; c.fill(poly([[x - w0 * q, y0], [x + w0 * q, y0], [x + w1 * q, y1], [x - w1 * q, y1]])); } });
  }

  const V = {};

  /* ---------- мимик ---------- */
  V.mimic = {fly: 1500, land: .93, mouth: () => [800, 560], scale: .3,
    drop: (n, i) => { const x = 800 + (rng(n.seed)() - .5) * 760; return {from: [x, -60], over: [mix(x, 800, .62), 318]}; }};
  S('zero-mimic', {at: 5, vig: .55,
    back(c) {
      sky(c, [[0, '#06050c'], [.55, '#1a1130'], [1, '#33203f']], 720); fog(c, 400, 480, [96, 70, 150], .34, 9);
      c.fillStyle = '#0c0816'; for (const x of [150, 1450]) { c.fillRect(x - 62, 0, 124, 740); c.fillRect(x - 88, 684, 176, 60); c.fillRect(x - 80, 196, 160, 26); }
      c.lineWidth = 64; c.strokeStyle = '#0c0816'; c.beginPath(); c.arc(800, 700, 748, Math.PI * 1.1, Math.PI * 1.9); c.stroke();
      shaft(c, -10, 130, 800, 460, [184, 172, 255], .42);
      c.fillStyle = grad(c, 716, H, '#23163a', '#07040e'); c.fillRect(0, 722, W, 180); glow(c, 800, 752, 620, [170, 150, 255], .42, 56);
      // горы монет вдоль стен: силуэты с тёплой кромкой
      const r = rng(21);
      for (const [x, w, h] of [[250, 330, 150], [70, 260, 210], [1350, 330, 150], [1530, 260, 210], [470, 170, 52], [1130, 170, 52]]) {
        const p = curve([[x - w, 746, 1], [x - w * .6, 746 - h * .34], [x - w * .2, 746 - h * .92], [x + w * .1, 746 - h], [x + w * .5, 746 - h * .46], [x + w, 746, 1]]);
        c.fillStyle = grad(c, 746 - h, 750, '#9a6630', '#2a1622'); c.fill(p); c.strokeStyle = 'rgba(255,214,140,.55)'; c.lineWidth = 2; c.stroke(curve([[x - w, 746], [x - w * .6, 746 - h * .34], [x - w * .2, 746 - h * .92], [x + w * .1, 746 - h], [x + w * .5, 746 - h * .46], [x + w, 746]], false));
        for (let k = 0; k < 70; k++) { const u = r() * 2 - 1, X = x + u * w * .72, Y = 744 - r() * h * (1 - Math.abs(u)) * .9; c.fillStyle = `rgba(255,${190 + r() * 40 | 0},110,${.2 + r() * .55})`; c.beginPath(); c.ellipse(X, Y, 6.4, 2.6, r() - .5, 0, TAU); c.fill(); if (k % 17 === 0) star(c, X, Y - 2, 3.4, [255, 232, 170], .8); }
      }
    },
    live(c, t, d) {
      const FLY = V.mimic.fly, fl = flying(d, FLY), age = lastLanded(d, FLY * .93), m = mixing(d), spit = lastSpit(d), table = d.phase === 'table';
      const flight = fl.filter(x => x.p < .93), chew = age < 1150 ? Math.exp(-age / 900) : 0;
      let open = table ? .06 : .36 + .05 * Math.sin(t * 1.3), happy = 0, shake = 0, hop = 0;
      if (chew > 0) { open = .16 * Math.abs(Math.sin(age / 1150 * Math.PI * 3)); happy = cl((1150 - age) / 250); }
      if (flight.length) { open = Math.max(open, ...flight.map(x => smooth(x.p / .32) * (1 - smooth((x.p - .84) / .09)))); happy = 0; }
      if (m > 0 && spit > 900) { shake = 7 * Math.sin(now() / 21) * Math.sin(Math.PI * m); hop = -24 * Math.abs(Math.sin(m * Math.PI * 5)) * (1 - m * .3); open = .07 + .2 * Math.abs(Math.sin(now() / 74)) * Math.sin(Math.PI * m) + .8 * smooth((m - .86) / .14); }
      if (spit < 420) open = 1 - .22 * Math.sin(spit / 420 * Math.PI);
      const x = 800 + shake, y = 746 + hop, B = y - 168, lift = 14 + 150 * open, hot = Math.max(m, spit < 900 ? 1 : 0), breath = table ? 0 : 2.4 * Math.sin(t * 1.3);
      c.fillStyle = `rgba(0,0,0,${.6 + hop * .008})`; c.beginPath(); c.ellipse(800, 752, 320 + hop, 30, 0, 0, TAU); c.fill();
      // пасть
      c.fillStyle = '#14060f'; c.fill(poly([[x - 246, B], [x + 246, B], [x + 232, B - lift + 6], [x - 232, B - lift + 6]]));
      glow(c, x, B - lift * .4, 270, [255, 84, 116], .3 + .4 * open, 40 + lift * .5); if (hot > 0) glow(c, x, B - lift * .4, 420, [255, 214, 140], .85 * hot, 60 + lift);
      // крышка
      c.save(); c.translate(x, B - lift); c.rotate(.012 * Math.sin(t * .9) + .02 * Math.sin(now() / 40) * (m > 0 ? 1 : 0)); c.scale(1, 1 - .1 * open + .012 * breath * .3);
      c.fillStyle = grad(c, -128, 22, '#85507a', '#3c203c'); c.fill(curve([[-256, 22, 1], [-250, -50], [-190, -112], [0, -132], [190, -112], [250, -50], [256, 22, 1]]));
      c.strokeStyle = 'rgba(30,12,30,.55)'; c.lineWidth = 2; for (const Y of [-88, -46, -8]) { const w = 250 - Math.max(0, -Y - 50) * 1.35; c.beginPath(); c.moveTo(-w, Y); c.quadraticCurveTo(0, Y - 13, w, Y); c.stroke(); }
      c.strokeStyle = 'rgba(214,196,255,.6)'; c.lineWidth = 2.4; c.stroke(curve([[-250, -46], [-190, -111], [0, -131], [190, -111], [250, -46]], false));
      const gold = grad(c, -120, 24, '#f0c47c', '#94602e'); c.fillStyle = gold; c.fillRect(-258, 9, 516, 15); for (const X of [-150, 150]) c.fill(curve([[X - 16, 14, 1], [X - 15, -60], [X - 13, -118, 1], [X + 13, -120, 1], [X + 15, -60], [X + 16, 14, 1]]));
      c.fillStyle = 'rgba(70,36,24,.55)'; for (const X of [-150, 150]) for (const Y of [-88, -34, 0]) { c.beginPath(); c.arc(X, Y, 3.2, 0, TAU); c.fill(); }
      c.fillStyle = '#fff1da'; for (let k = 0; k < 13; k++) { const X = -228 + k * 38, h = (34 + k * 29 % 22) * mix(.55, 1, open); c.fill(curve([[X - 15, 23, 1], [X - 5, 23 + h * .6], [X, 23 + h, 1], [X + 7, 23 + h * .5], [X + 15, 23, 1]])); }
      // глаза следят за запиской
      const aim = flight.length ? flight[flight.length - 1] : null, way = aim && V.mimic.drop(aim.n), look = way ? [cl((mix(way.from[0], way.over[0], aim.p) - 400) / 800) * 2 - 1, -1 + 1.3 * aim.p] : table ? [Math.sin(t * .4), -.7] : [Math.sin(t * .7), .2 * Math.sin(t * .5)];
      const blink = Math.sin(t * .9) > .975 ? .1 : 1, lid = table ? .5 : 1;
      for (const s of [-1, 1]) {
        const X = s * 74; glow(c, X, -54, 96, [255, 210, 90], .75 * (table ? .7 : 1));
        if (happy > .4) { c.strokeStyle = '#ffe69a'; c.lineWidth = 8; c.lineCap = 'round'; c.beginPath(); c.arc(X, -40, 26, Math.PI * 1.14, Math.PI * 1.86); c.stroke(); continue; }
        c.fillStyle = '#ffe69a'; c.beginPath(); c.ellipse(X, -54, 33, 27 * blink * lid * (aim ? 1.14 : 1), 0, 0, TAU); c.fill();
        if (m > .05 && m < .86) { c.strokeStyle = '#1c0a14'; c.lineWidth = 3.4; c.beginPath(); for (let k = 0; k <= 26; k++) { const a = k * .5 + now() / 90 * s, q = k * .8; c[k ? 'lineTo' : 'moveTo'](X + Math.cos(a) * q, -54 + Math.sin(a) * q * .84); } c.stroke(); }
        else { c.fillStyle = '#1c0a14'; c.beginPath(); c.ellipse(X + 15 * look[0], -54 + 9 * look[1], aim ? 11 : 8, 19 * blink * lid, 0, 0, TAU); c.fill(); c.fillStyle = 'rgba(255,255,255,.9)'; c.beginPath(); c.arc(X + 15 * look[0] - 5, -61 + 9 * look[1], 3.4 * blink, 0, TAU); c.fill(); }
      }
      c.restore();
      // язык тянется за запиской и утаскивает её в пасть
      const mouth = [x, B - 26]; let caught = null;
      for (const f of fl) {
        const {from, over} = V.mimic.drop(f.n), p = f.p, spin = (rng(f.n.seed + 3)() - .5) * 5;
        const fall = smooth(cl(p / .62)), air = bez(from, [mix(from[0], over[0], .4), over[1] - 120], over, fall), reach = smooth((p - .5) / .15), pull = smooth((p - .68) / .25);
        const at = [mix(air[0], mouth[0], pull), mix(air[1], mouth[1], pull) - 60 * Math.sin(Math.PI * pull)];
        if (reach > 0 && p < .96) { const tip = [mix(mouth[0], at[0], reach), mix(mouth[1], at[1], reach)]; caught = {tip, bend: 60 * Math.sin(reach * Math.PI) + 26 * (1 - pull)}; }
        f.draw = () => paper(c, at[0], at[1], mix(1.35, .5, pull), spin * (1 - fall) + .2 * Math.sin(p * 20) * (1 - pull), 1 - smooth((p - .9) / .05));
      }
      if (caught) {
        const {tip, bend} = caught, mid = [(mouth[0] + tip[0]) / 2 + bend, (mouth[1] + tip[1]) / 2]; c.lineCap = 'round';
        for (const [w, col] of [[50, '#8e2745'], [42, '#e2576f'], [12, 'rgba(255,190,196,.5)']]) { c.strokeStyle = col; c.lineWidth = w; c.beginPath(); c.moveTo(mouth[0], mouth[1] + 30); c.quadraticCurveTo(mid[0], mid[1], tip[0], tip[1] + 14); c.stroke(); }
      }
      fl.forEach(f => f.draw());
      // записки, которые достали назад
      d.gone.forEach(g => { const p = (now() - g.out) / 900; if (p > 0 && p < 1) paper(c, 800 + 90 * p, 540 - 640 * p * (1.3 - .3 * p), 1.2, p * 5, 1 - smooth((p - .8) / .2)); });
      // уголки съеденных записок торчат между зубами
      const eaten = d.phase === 'wait' ? landed(d, FLY * .93) : 0, slots = [-186, 128, -92, 190, 52, -140, 92, -46];
      for (let k = 0; k < Math.min(8, eaten); k++) { const X = x + slots[k]; c.save(); c.translate(X, B - 8); c.rotate((k % 3 - 1) * .3); c.fillStyle = '#f4e6c6'; c.fill(poly([[-17, 12], [-10, -21], [13, -17], [18, 12]])); c.strokeStyle = 'rgba(120,80,50,.5)'; c.lineWidth = 1.2; c.beginPath(); c.moveTo(-10, -21); c.lineTo(2, -4); c.lineTo(13, -17); c.stroke(); c.restore(); }
      // нижняя половина сундука
      c.fillStyle = grad(c, B, y, '#6b3d60', '#2a162b'); c.fill(poly([[x - 250, B], [x + 250, B], [x + 236, y], [x - 236, y]])); c.strokeStyle = 'rgba(30,12,30,.5)'; c.lineWidth = 2; for (const Y of [54, 108]) { c.beginPath(); c.moveTo(x - 246 + Y * .08, B + Y); c.lineTo(x + 246 - Y * .08, B + Y); c.stroke(); }
      c.fillStyle = grad(c, B - 10, y, '#f0c47c', '#7c4c26'); c.fillRect(x - 253, B - 6, 506, 14); for (const X of [-160, 160]) c.fillRect(x + X - 14, B, 28, y - B); c.fillRect(x - 238, y - 14, 476, 14);
      c.fillStyle = '#fff1da'; for (let k = -5; k <= 5; k++) { const X = x + k * 43, h = 27 + Math.abs(k) * 17 % 18; c.fill(curve([[X - 15, B - 4, 1], [X - 5, B - 4 - h * .6], [X, B - 4 - h, 1], [X + 6, B - 4 - h * .5], [X + 15, B - 4, 1]])); }
      c.fillStyle = '#d9a860'; c.beginPath(); c.roundRect(x - 27, B + 14, 54, 58, 8); c.fill(); c.strokeStyle = 'rgba(80,40,24,.6)'; c.stroke(); c.fillStyle = '#1c0a14'; c.beginPath(); c.arc(x, B + 36, 9, 0, TAU); c.fill(); c.fill(poly([[x - 5, B + 38], [x + 5, B + 38], [x + 8, B + 60], [x - 8, B + 60]]));
      // язык свешивается, пока сундук ждёт
      const hang = table || m > 0 || flight.length ? 0 : smooth((Math.min(age, 9e3) - 1500) / 900);
      if (hang > 0) { const l = 10 * Math.sin(t * 1.6), q = v => mix(B - 14, v, hang); c.fillStyle = grad(c, B - 20, y + 40, '#b33a56', '#ff8292'); c.fill(curve([[x + 58, B - 14, 1], [x + 64, q(B + 76)], [x + 86 + l, q(B + 140)], [x + 128 + l, q(B + 168)], [x + 172 + l, q(B + 150)], [x + 170 + l, q(B + 116)], [x + 156, q(B + 62)], [x + 160, B - 14, 1]])); c.strokeStyle = 'rgba(120,20,50,.45)'; c.lineWidth = 2.6; c.stroke(curve([[x + 108, B - 6], [x + 112, q(B + 70)], [x + 134 + l, q(B + 134)]], false)); }
      // клочки бумаги после укуса
      if (age < 1100 && d.notes.length) { const r = rng(d.notes.length * 7), p = age / 1100; for (let k = 0; k < 12; k++) { const a = -Math.PI * (.12 + r() * .76), v = 130 + r() * 190; c.save(); c.translate(x + Math.cos(a) * v * p * 1.5, B - 20 + Math.sin(a) * v * p + 260 * p * p); c.rotate(r() * 6 + p * 8); c.globalAlpha = 1 - p; c.fillStyle = '#f4e6c6'; c.fillRect(-5, -3.4, 10, 7); c.restore(); } }
      if (spit < 700) { const p = spit / 700; add(c, () => { for (let k = 0; k < 9; k++) { const a = -Math.PI * (.12 + k / 8 * .76), g = c.createRadialGradient(x, B - 40, 30, x, B - 40, 470); g.addColorStop(0, 'rgba(255,220,150,0)'); g.addColorStop(.3, `rgba(255,220,150,${.3 * (1 - p)})`); g.addColorStop(1, 'rgba(255,220,150,0)'); c.fillStyle = g; c.fill(poly([[x, B - 40], [x + Math.cos(a - .07) * 480, B - 40 + Math.sin(a - .07) * 480], [x + Math.cos(a + .07) * 480, B - 40 + Math.sin(a + .07) * 480]])); } }); }
      motes(c, 26, 3, [206, 196, 255], .5, t, [400, 80, 800, 620], -6);
    }});

  /* ---------- колодец звёзд ---------- */
  V.well = {fly: 1700, land: .9, mouth: () => [800, 566], scale: .24,
    drop: n => { const r = rng(n.seed), s = r() < .5 ? -1 : 1, x = 800 + s * (520 + r() * 260); return {from: [x, -50], mid: [800 + s * (330 + r() * 120), 520 - r() * 120], to: [800 + s * 30 * r(), 574]}; }};
  S('zero-well', {at: 5, vig: .5,
    back(c) {
      sky(c, [[0, '#040718'], [.6, '#0f1c48'], [1, '#2f4c80']], 660); nebula(c, [90, 110, 230], .42, 7, 800, 230); nebula(c, [70, 170, 210], .24, 17, 1180, 260, 1100, 380, .2); stars(c, 400, 600, 131); ridge(c, 604, 90, 5, '#1a2d5e', {f: .005, tree: 26}); fog(c, 604, 140, [120, 150, 230], .55, 8);
      // стволы и ветви по краям
      c.fillStyle = c.strokeStyle = '#060b20'; const r = rng(3);
      for (const [x, w] of [[90, 60], [236, 38], [1386, 40], [1520, 66]]) { c.fill(curve([[x - w * .8, 900, 1], [x - w * .42, 640], [x - w * .34, 0, 1], [x + w * .34, 0, 1], [x + w * .42, 640], [x + w * .8, 900, 1]])); for (let k = 0; k < 6; k++) { const y = 40 + r() * 330, q = x < 800 ? 1 : -1; c.lineWidth = 5; c.beginPath(); c.moveTo(x, y + 40); c.quadraticCurveTo(x + q * 60, y + 10, x + q * (90 + r() * 90), y - 20 + r() * 60); c.stroke(); } }
      ridge(c, 0, 0, 1, '#070d26', {fn: x => 706 - 14 * Math.sin(x * .005)}); c.strokeStyle = '#0c1536'; c.lineWidth = 2.4; for (let k = 0; k < 150; k++) { const x = r() * W, y = 712 + r() * 26 - 14 * Math.sin(x * .005), h = 9 + r() * 18; c.beginPath(); c.moveTo(x, y); c.quadraticCurveTo(x + 2, y - h * .6, x + (r() - .5) * 14, y - h); c.stroke(); }
    },
    live(c, t, d) {
      const FLY = V.well.fly, x = 800, y = 570, m = mixing(d), spit = lastSpit(d), age = lastLanded(d, FLY * .9), n = landed(d, FLY * .9), splash = age < 1400 ? 1 - age / 1400 : 0, table = d.phase === 'table';
      const power = Math.min(1.5, .5 + .07 * n + .5 * splash * splash + 1 * m + (spit < 800 ? 1 - spit / 800 : 0));
      shaft(c, y, 176, 20, 350 + 130 * m, [150, 190, 255], .56 * power);
      // каменный сруб
      c.fillStyle = grad(c, y - 10, 760, '#2a3870', '#0a0f28'); c.beginPath(); c.moveTo(x - 214, y); c.lineTo(x - 214, 712); c.ellipse(x, 712, 214, 44, 0, Math.PI, 0, true); c.lineTo(x + 214, y); c.fill();
      c.strokeStyle = 'rgba(150,178,255,.24)'; c.lineWidth = 2; for (let k = 0; k < 4; k++) { const Y = y + 24 + k * 36; c.beginPath(); c.ellipse(x, Y, 214, 44, 0, .04, Math.PI - .04); c.stroke(); for (let q = 0; q < 8; q++) { const a = (q + (k % 2 ? .5 : 1)) / 8 * Math.PI, X = x + Math.cos(a) * 214, Z = Y + Math.sin(a) * 44; c.beginPath(); c.moveTo(X, Z); c.lineTo(X, Z + (k < 3 ? 36 : 14)); c.stroke(); } }
      // ворот с крышей, ведро
      c.fillStyle = '#0b1130'; c.fillRect(x - 226, 352, 16, 228); c.fillRect(x + 210, 352, 16, 228); c.fill(poly([[x - 272, 368], [x - 196, 302], [x + 196, 302], [x + 272, 368]])); c.strokeStyle = 'rgba(176,200,255,.55)'; c.lineWidth = 2; c.beginPath(); c.moveTo(x - 272, 368); c.lineTo(x - 196, 302); c.lineTo(x + 196, 302); c.lineTo(x + 272, 368); c.stroke(); c.strokeStyle = 'rgba(150,178,255,.2)'; for (let k = 1; k < 9; k++) { c.beginPath(); c.moveTo(x - 196 + k * 43.5, 302); c.lineTo(x - 272 + k * 60.4, 368); c.stroke(); }
      c.fillRect(x - 210, 404, 420, 11); c.strokeStyle = 'rgba(176,200,255,.4)'; c.beginPath(); c.moveTo(x - 210, 404); c.lineTo(x + 210, 404); c.stroke();
      // вода: небо внутри
      c.fillStyle = '#2c3b78'; c.beginPath(); c.ellipse(x, y, 238, 54, 0, 0, TAU); c.fill(); c.save(); c.beginPath(); c.ellipse(x, y, 200, 41, 0, 0, TAU); c.clip(); c.fillStyle = '#050a24'; c.fillRect(x - 220, y - 60, 440, 120); nebula(c, [120, 150, 255], 1, 3, x, y + 6, 520, 130, m * 3);
      const r = rng(5); for (let k = 0; k < 90; k++) { const a = r() * TAU + m * m * 9 * (1 + r()), q = Math.sqrt(r()); star(c, x + Math.cos(a) * q * 194, y + Math.sin(a) * q * 38, .8 + r() * 1.5, [214, 228, 255], .5 + .5 * Math.sin(t * 2 + k)); }
      if (splash > 0) for (let k = 0; k < 3; k++) { const q = cl(age / 1400 - k * .14); if (q <= 0) continue; c.strokeStyle = `rgba(226,238,255,${.9 * (1 - q)})`; c.lineWidth = 3 * (1 - q) + .6; c.beginPath(); c.ellipse(x, y + 4, 200 * q, 41 * q, 0, 0, TAU); c.stroke(); }
      glow(c, x, y, 260, [170, 200, 255], .5 * power, 60); c.restore();
      c.strokeStyle = 'rgba(206,222,255,.85)'; c.lineWidth = 2.4; c.beginPath(); c.ellipse(x, y, 200, 41, 0, 0, TAU); c.stroke(); glow(c, x, y - 10, 340, [150, 180, 255], .5 * power, 110);
      // записки-звёзды кружат в луче
      if (!table) d.notes.forEach((note, i) => {
        const a = now() - note.at - FLY * .9; if (a < 0) return;
        const up = smooth((a - 250) / 1300), many = d.notes.length, w = i / many * TAU + t * .5 + m * m * 14, rad = mix(1, .55 + .5 * Math.sin(t * .7 + i), .3) * (130 + 40 * m) * up, Y = mix(y, 474 - 30 * m + 26 * Math.sin(t * .8 + i * 1.9) - 90 * m * Math.sin(i * 2.4 + m * 9) + Math.sin(w) * 24, up), k = (.8 + .2 * Math.sin(t * 2.2 + i)) * (1 - smooth((m - .92) / .08));
        glow(c, x + Math.cos(w) * rad, Y, 58, [196, 214, 255], .9 * k); star(c, x + Math.cos(w) * rad, Y, 5.6, i % 2 ? [255, 236, 200] : [226, 236, 255], k);
      });
      if (m > 0) { const q = rng(9); for (let k = 0; k < 90; k++) { const a = q() * TAU + m * (8 + 7 * q()), h = (q() + m * 1.3) % 1, R = (60 + 150 * h) * smooth(m * 3); star(c, x + Math.cos(a) * R, y - h * 400 + Math.sin(a) * R * .2, .9 + q() * 2, [214, 228, 255], Math.sin(Math.PI * h) * smooth(m * 4)); } }
      // полёт: лист загорается и падает звездой
      for (const f of flying(d, FLY)) {
        const {from, mid, to} = V.well.drop(f.n), p = Math.min(1, Math.pow(f.p / .9, 1.5)), [X, Y] = bez(from, mid, to, p), burn = smooth((p - .3) / .3), k = f.p < .9 ? 1 : 0;
        add(c, () => { for (let q = 1; q < 70; q++) { const b = Math.max(0, p - q * .0045), [u, v] = bez(from, mid, to, b); c.fillStyle = `rgba(190,212,255,${.17 * k * burn * (1 - q / 70)})`; c.beginPath(); c.arc(u, v, 8.5 * (1 - q / 74), 0, TAU); c.fill(); } });
        paper(c, X, Y, 1.25 * (1 - .4 * burn), p * 5, (1 - burn) * k); glow(c, X, Y, 90, [200, 218, 255], burn * k); star(c, X, Y, 7 * burn, [240, 246, 255], k);
      }
      if (splash > 0) { const q = rng(n * 5 + 1), e = age / 1400; for (let k = 0; k < 16; k++) { const a = -Math.PI * (.16 + q() * .68), v = 110 + q() * 190; star(c, x + Math.cos(a) * v * e * 1.3, y - 4 + Math.sin(a) * v * e * 1.5 + 230 * e * e, 1.5 + 2 * q(), [214, 228, 255], 1 - e); } }
      d.gone.forEach(g => { const p = (now() - g.out) / 900; if (p > 0 && p < 1) { glow(c, 800 + 160 * p, 480 - 620 * p, 70, [200, 218, 255], 1 - p); star(c, 800 + 160 * p, 480 - 620 * p, 6, [240, 246, 255], 1 - p); } });
      motes(c, 34, 8, [190, 210, 255], .8, t, [600, 240, 400, 330], 34);
    }});

  /* ---------- костёр ---------- */
  const hang = (i, n) => { const a = (i - (n - 1) / 2) * Math.min(.42, 2.3 / n); return [800 + Math.sin(a) * 470, 610 - Math.cos(a) * 262]; };
  V.fire = {fly: 1400, land: .86, mouth: (i, n) => hang(i, n), scale: .6, ghost: true,
    drop: n => { const r = rng(n.seed), x = 800 + (r() - .5) * 900; return {from: [x, -50], mid: [mix(x, 800, .3), 300], to: [800 + (r() - .5) * 60, 676]}; }};
  S('zero-fire', {at: 5, vig: .55,
    back(c) { sky(c, [[0, '#05060f'], [.6, '#161536'], [1, '#38254f']], 680); nebula(c, [120, 80, 180], .38, 8, 800, 220); stars(c, 340, 560, 141); ridge(c, 640, 90, 5, '#1d1738', {f: .005, tree: 34}); fog(c, 650, 120, [120, 80, 140], .45, 8); ridge(c, 0, 0, 1, '#0b0818', {fn: x => 712 - 10 * Math.sin(x * .006)}); },
    live(c, t, d) {
      const FLY = V.fire.fly, x = 800, y = 726, m = mixing(d), age = lastLanded(d, FLY * .86), n = landed(d, FLY * .86), flare = age < 1100 ? Math.pow(1 - age / 1100, 2) : 0, table = d.phase === 'table', dim = table ? smooth((now() - d.at) / 1500) : 0;
      const f = (1 - .5 * dim) * (1 + .06 * Math.sin(t * 8) + .035 * Math.min(8, n)) * (1 + .75 * flare + .95 * Math.sin(Math.PI * cl(m * 1.05)));
      glow(c, x, y - 60, 640 * Math.min(1.5, f), [255, 120, 50], .55, 420); glow(c, x, y + 12, 560, [255, 150, 70], .62, 60);
      c.strokeStyle = 'rgba(140,110,130,.5)'; c.fillStyle = '#140c1a'; for (let k = 0; k < 11; k++) { const a = k / 11 * TAU, X = x + Math.cos(a) * 176, Y = y + 20 + Math.sin(a) * 22; c.beginPath(); c.ellipse(X, Y, 25, 15, 0, 0, TAU); c.fill(); }
      c.strokeStyle = '#0c0612'; c.lineCap = 'round'; c.lineWidth = 25; for (const [a, b, e, g] of [[-110, 18, 70, -26], [110, 18, -70, -26], [-60, 28, 100, 4], [60, 30, -96, 2]]) { c.beginPath(); c.moveTo(x + a, y + b); c.lineTo(x + e, y + g); c.stroke(); }
      const flame = (w, h, n, ph, top, low, a) => {        // языки одной фигурой: острые верхушки, мягкие впадины
        const L = [[x - w * .5, y + 8], [x - w, y - h * .16]], tips = [];
        for (let k = 0; k < n; k++) { const u = n > 1 ? k / (n - 1) * 2 - 1 : 0, hk = h * (1 - .62 * Math.pow(Math.abs(u), 1.3)) * (.84 + .16 * Math.sin(t * (5.2 + k % 3) + k * 2.3 + ph)); tips.push([x + u * w * .72 + w * .16 * Math.sin(t * 3.4 + k * 1.7 + ph) * (hk / h), y - hk, 1]); }
        tips.forEach((q, k) => { if (k) { const o = tips[k - 1]; L.push([(o[0] + q[0]) / 2 + 3 * Math.sin(t * 5 + k), y - Math.min(y - o[1], y - q[1]) * (.58 + .06 * Math.sin(t * 6 + k))]); } L.push(q); });
        L.push([x + w, y - h * .16], [x + w * .5, y + 8]); const g = c.createLinearGradient(0, y + 6, 0, y - h); g.addColorStop(0, `rgba(${low},${a})`); g.addColorStop(.45, `rgba(${low},${a * .85})`); g.addColorStop(1, `rgba(${top},${a * .25})`); c.fillStyle = g; c.fill(curve(L));
      };
      c.save(); c.globalAlpha = 1 - .45 * dim; glow(c, x, y - 70 * f, 210 * f, [255, 120, 44], .9, 250 * f);
      flame(104, 250 * f, 5, 0, '214,40,20', '255,92,30', .92); flame(80, 200 * f, 4, 2, '255,110,34', '255,150,48', .95); flame(56, 144 * f, 3, 4, '255,176,70', '255,208,104', .96); flame(32, 86 * f, 3, 1, '255,226,150', '255,246,214', .98);
      for (let k = 0; k < 4; k++) { const q = (t * .8 + k / 4) % 1, s = 13 * (1 - q) * f; c.fillStyle = `rgba(255,${150 - 80 * q | 0},50,${.8 * (1 - q)})`; const X = x + 46 * Math.sin(k * 2.4 + t * 2) * (.4 + q), Y = y - (190 + 130 * q) * f; c.fill(curve([[X, Y - s * 2, 1], [X + s * .7, Y], [X, Y + s], [X - s * .7, Y]])); }
      c.restore();
      // искры сгоревших записок: слово есть, прочесть нельзя
      if (!table) d.notes.forEach((note, i) => {
        const a = now() - note.at - FLY * .86; if (a < 0) return;
        const up = smooth(a / 1300), out = 1 - smooth((m - .93) / .07), [hx, hy] = hang(i, d.notes.length), turn = m * m * 9, r = rng(note.seed + 11), cx = mix(x, hx, up) + Math.sin(turn + i) * 60 * m, cy = mix(y - 90, hy, up) + 7 * Math.sin(t * .8 + i * 1.7);
        glow(c, cx, cy, 128, [255, 140, 60], .5 * up * out, 58);
        add(c, () => { for (let k = 0; k < 64; k++) { const w = r() * TAU, z = Math.sqrt(r()), u = Math.cos(w) * z * 1.1, v = Math.sin(w) * z * 1.25, q = mix(.25, 1, up), X = cx + (u * 62 + 8 * Math.sin(t * 1.4 + w)) * q, Y = cy + (v * 15 + 6 * Math.sin(t * 1.9 + w * 2) + 9 * Math.sin(u * 5 + t)) * q; c.fillStyle = k % 3 ? `rgba(255,190,104,${(.45 + .55 * Math.sin(t * 3 + w)) * out})` : `rgba(255,244,212,${out})`; const s = 1.6 + r() * 1.9; c.fillRect(X - s / 2, Y - s / 2, s, s); } });
      });
      // записка летит в огонь и вспыхивает
      for (const g of flying(d, FLY)) { const {from, mid, to} = V.fire.drop(g.n), p = Math.min(1, Math.pow(g.p / .86, 1.35)), [X, Y] = bez(from, mid, to, p), b = smooth((p - .72) / .28); glow(c, X, Y, 90, [255, 170, 80], b); paper(c, X, Y, 1.3 * (1 - .5 * b), p * 4.4, g.p < .86 ? 1 - b * .8 : 0); }
      if (flare > 0) { const r = rng(n * 3 + 2), e = age / 1100; add(c, () => { for (let k = 0; k < 44; k++) { const a = -Math.PI * (.2 + r() * .6), v = 160 + r() * 420, s = 1.6 + r() * 2.6; c.fillStyle = `rgba(255,${170 + r() * 70 | 0},90,${1 - e})`; c.fillRect(x + Math.cos(a) * v * e * .8, y - 90 + Math.sin(a) * v * e, s, s); } }); }
      d.gone.forEach(g => { const p = (now() - g.out) / 900; if (p > 0 && p < 1) paper(c, 800 + 120 * p, 520 - 640 * p, 1.2, p * 5, 1 - smooth((p - .8) / .2)); });
      motes(c, 90, 6, [255, 160, 70], .95, t, [470, 270, 660, 430], 70 + 160 * m);
    }});

  /* ---------- вороны ---------- */
  const ORDER = [3, 5, 1, 6, 2, 4, 0, 7];
  const branch = x => 604 - 14 * Math.sin((x - 200) * .0031) + (x > 1300 ? (1300 - x) * .06 : 0);
  function perch(i, total) {                       // место на ветке: с середины к краям, вразнобой
    const n = Math.max(2, total), list = ORDER.filter(k => k < n).concat([...Array(Math.max(0, n - 8)).keys()].map(k => k + 8)), at = list[i % list.length], step = Math.min(196, 1120 / n), f = at <= (n - 1) / 2 ? 1 : -1, s = Math.min(1.12, step / 152), x = 800 + (at - (n - 1) / 2) * step - f * 52 * s;      // стаи смотрят к середине, между ними — место для записок
    return {x, y: branch(x) - 4, s, f};
  }
  function eye(c) { glow(c, 47, -84, 20, [255, 206, 110], .9); c.fillStyle = '#ffe0a0'; c.beginPath(); c.arc(47, -84, 3.4, 0, TAU); c.fill(); }
  function raven(c, {x, y, s, f}, t, k, note) {
    const bob = Math.sin(t * .9 + k * 2), peek = Math.sin(t * .6 + k * 1.7) > .8 ? .12 : 0;
    c.save(); c.translate(x, y - 24 * s); c.scale(s * f, s); c.rotate(.03 * bob); c.fillStyle = '#05070f';
    c.fill(curve([[-70, 26, 1], [-40, -6], [-14, -44], [10, -70], [24, -92], [46, -98], [60, -86], [92, -76, 1], [62, -68], [54, -46], [42, -14], [18, 6], [-14, 12], [-44, 26], [-92, 52, 1], [-84, 34, 1]]));
    c.strokeStyle = 'rgba(186,204,255,.62)'; c.lineWidth = 2; c.stroke(curve([[-70, 26], [-40, -6], [-14, -44], [10, -70], [24, -92], [46, -98], [60, -86]], false)); c.strokeStyle = 'rgba(150,170,240,.3)'; for (let q = 0; q < 3; q++) c.stroke(curve([[8 - q * 6, -44 + q * 12], [-20 - q * 6, -12 + q * 9], [-56 - q * 5, 20 + q * 7]], false));
    c.strokeStyle = '#05070f'; c.lineWidth = 4; c.beginPath(); c.moveTo(8, 6); c.lineTo(6, 26); c.moveTo(20, 4); c.lineTo(22, 26); c.stroke(); eye(c); c.restore();
    if (note) paper(c, x + f * 104 * s, y - (24 + 68) * s + 2.5 * bob, .98 * s, f * (.16 + peek), note);
  }
  function flyer(c, x, y, s, f, beat, note, tip = 0) {      // beat −1…1: крылья вверху или внизу
    c.save(); c.translate(x, y); c.scale(s * f, s); c.rotate(tip);
    const wing = (dx, h, col) => { const b = dx ? Math.max(-1, Math.min(1, beat * .8 + .34)) : beat, u = h * b; c.fillStyle = col; c.fill(curve([[28 + dx, -8, 1], [34 + dx, -u * .45], [6 + dx, -u, 1], [-10 + dx, -u * .84], [-24 + dx, -u * .92, 1], [-32 + dx, -u * .72], [-48 + dx, -u * .74, 1], [-50 + dx, -u * .5], [-66 + dx, -u * .46, 1], [-50 + dx, -u * .2], [-36 + dx, -2, 1]])); };
    wing(18, 118, '#0d1226'); c.fillStyle = '#05070f'; c.fill(curve([[62, -20], [78, -14], [104, -5, 1], [76, -2], [52, 12], [10, 20], [-42, 12], [-112, 24, 1], [-104, 8], [-112, -8, 1], [-50, -8], [6, -18], [40, -24]])); wing(0, 138, '#05070f');
    c.strokeStyle = 'rgba(186,204,255,.5)'; c.lineWidth = 1.8; c.stroke(curve([[-50, -8], [6, -18], [40, -24], [62, -20], [78, -14]], false)); glow(c, 66, -11, 18, [255, 206, 110], .9); c.fillStyle = '#ffe0a0'; c.beginPath(); c.arc(66, -11, 3.2, 0, TAU); c.fill(); c.restore();
    if (note) paper(c, x + f * 112 * s, y + 10 * s, .98 * s, f * .2 + .12 * beat, note);
  }
  const circle = (i, n, e) => { const a = i / n * TAU + e * 5.4 - 1.2; return {x: 800 + Math.cos(a) * (430 - 110 * e), y: 420 + Math.sin(a) * (118 - 30 * e), dir: -Math.sin(a) >= 0 ? 1 : -1, deep: Math.sin(a)}; };
  V.ravens = {fly: 2100, land: .92, scale: .5, mouth: (i, n) => { const q = circle(i, n, 1); return [q.x + q.dir * 70, q.y + 10]; }};
  S('zero-ravens', {at: 5, vig: .5,
    back(c) {
      sky(c, [[0, '#070a1c'], [.5, '#1d2756'], [1, '#6470aa']]); nebula(c, [120, 120, 220], .32, 9, 600, 260); stars(c, 300, 560, 151); moon(c, 800, 462, 204, [226, 232, 255], .85, 15); fog(c, 680, 300, [150, 164, 230], .5, 10); ridge(c, 770, 80, 8, '#232d60', {f: .005, tree: 30}); fog(c, 776, 120, [130, 146, 220], .5, 11); const g = c.createLinearGradient(0, 740, 0, 900); g.addColorStop(0, 'rgba(8,11,30,0)'); g.addColorStop(1, 'rgba(5,7,20,.95)'); c.fillStyle = g; c.fillRect(0, 740, W, 160);
      // ветка через весь экран
      c.fillStyle = '#05070f'; const top = [], low = []; for (let x = 170; x <= 1640; x += 70) { const w = 5 + (x - 170) / 1470 * 25; top.push([x, branch(x) - w * .4]); low.unshift([x, branch(x) + w]); } c.fill(curve([[130, branch(170) + 14, 1], ...top, [1660, 560, 1], [1660, 650, 1], ...low]));
      const br = p => c.fill(curve(p)); br([[1230, 612, 1], [1060, 684], [840, 716], [620, 706], [520, 728, 1], [640, 718], [850, 732], [1080, 704], [1290, 620, 1]]); br([[1500, 590, 1], [1410, 450], [1350, 340], [1316, 226, 1], [1368, 332], [1444, 440], [1560, 590, 1]]); br([[420, 604, 1], [330, 640], [250, 700], [200, 720, 1], [262, 690], [330, 622], [400, 596, 1]]); br([[1390, 420, 1], [1300, 372], [1240, 360, 1], [1306, 362], [1400, 400, 1]]);
    },
    live(c, t, d) {
      const FLY = V.ravens.fly, m = mixing(d), table = d.phase === 'table', total = Math.max(d.total, d.notes.length), n = d.notes.length;
      c.fillStyle = '#080b1c'; const r = rng(7); for (let k = 0; k < 30; k++) { const x = 210 + r() * 1230, a = r() * 1.2 - .6; c.save(); c.translate(x, branch(x) + 10); c.rotate(a + .1 * Math.sin(t + k)); c.beginPath(); c.ellipse(0, 14, 5, 14, 0, 0, TAU); c.fill(); c.restore(); }
      const home = table ? cl((now() - d.at) / 1500) : 1;
      if (table) { for (let i = 0; i < d.left; i++) { const p = perch(i, total); if (home >= 1) raven(c, p, t, i, 0); else { const q = circle(i, d.left, 1), e = smooth(home); flyer(c, mix(q.x, p.x, e), mix(q.y, p.y - 40, e), p.s * .9, p.x > q.x ? 1 : -1, Math.sin(t * 15 + i), 0); } } }
      else d.notes.map((note, i) => {
        const p = perch(i, total), e = (now() - note.at) / FLY, side = p.f > 0 ? -1 : 1;
        if (m > 0) { const up = smooth(m * 3.4 - i * .06), q = circle(i, n, m), X = mix(p.x, q.x, up), Y = mix(p.y - 40, q.y, up); return {z: q.deep * up, f: () => flyer(c, X, Y, p.s * mix(.95, .82 + .16 * q.deep, up), up < .5 ? p.f : q.dir, Math.sin(t * 13 + i * 1.3), 1 - smooth((m - .95) / .05), -.1 * (1 - up))}; }
        if (e >= 1) return {z: 2, f: () => raven(c, p, t, i, 1)};
        if (e < 0) return {z: 2, f: () => {}};
        const q = 1 - Math.pow(1 - e, 1.7), [X, Y] = bez([800 + side * 1010, 200 + note.seed % 130], [p.x + side * 260, 330], [p.x, p.y - 38], q), brake = smooth((e - .78) / .2);
        return {z: 3, f: () => flyer(c, X, Y, p.s, -side, mix(Math.sin(t * 11 + i), .8 + .2 * Math.sin(t * 24), brake), 1, -.34 * brake * (1 - smooth((e - .95) / .05)) + .05)};
      }).sort((a, b) => a.z - b.z).forEach(q => q.f());
      // улетел с запиской назад
      d.gone.forEach(g => { const e = (now() - g.out) / 1500; if (e < 0 || e > 1) return; const p = perch(g.i, total), s = p.x < 800 ? -1 : 1; flyer(c, p.x + s * 900 * e * e, p.y - 40 - 420 * e, p.s, s, Math.sin(t * 13), 1, -.2); });
      // перья после посадки
      const age = lastLanded(d, FLY * .95); if (age < 2600 && n && !table && !m) { const p = perch(n - 1, total), q = rng(n * 9), e = age / 2600; for (let k = 0; k < 5; k++) { c.save(); c.translate(p.x + (q() - .5) * 150 + 26 * Math.sin(e * 7 + k * 2), p.y - 60 + (60 + q() * 120) * e); c.rotate(Math.sin(e * 6 + k) * .9); c.globalAlpha = 1 - e; c.fillStyle = '#0b1024'; c.beginPath(); c.ellipse(0, 0, 13, 3.4, 0, 0, TAU); c.fill(); c.strokeStyle = 'rgba(186,204,255,.5)'; c.lineWidth = 1; c.beginPath(); c.moveTo(-13, 0); c.lineTo(13, 0); c.stroke(); c.restore(); } }
      motes(c, 18, 4, [206, 216, 255], .3, t, [200, 520, 1200, 260], 6);
    }});

  /* ---------- искры, которые складываются в слова (костёр) ---------- */
  class Sparks {
    constructor(host) {
      this.host = host; this.el = document.createElement('canvas'); this.el.className = 'zs-sparks'; this.el.setAttribute('aria-hidden', 'true');
      host.append(this.el); this.c = this.el.getContext('2d'); this.items = new Map(); this.raf = 0; this.tick = this.tick.bind(this);
    }
    fit() { const w = this.host.clientWidth || 1, h = this.host.clientHeight || 1, k = Math.min(1, 1600 / w); if (this.w !== w || this.h !== h) { this.w = w; this.h = h; this.k = k; this.el.width = Math.round(w * k); this.el.height = Math.round(h * k); } }
    /** Искры записки летят из from в to за ms и ждут там словом, которого ещё не прочесть. */
    fly(slip, from, to, ms, size) { this.items.set(slip, {from, to, at: now(), ms: Math.max(1, ms), size, pts: null, open: 0, gone: 0, r: Array.from({length: 240}, (_, k) => { const r = rng(k * 131 + Math.round(to[0])); const w = r() * TAU, z = Math.sqrt(r()); return [Math.cos(w) * z * 1.05, Math.sin(w) * z * 1.3, w, r()]; })}); this.run(); }
    /** Записка открылась: искры собираются в буквы. Точки берутся у самого слова на экране. */
    open(slip) {
      const it = this.items.get(slip), word = slip.el.querySelector('.zs-word'); if (!it || !word) return;
      const cs = getComputedStyle(word), px = parseFloat(cs.fontSize) || 30, w = Math.max(40, Math.ceil(it.size[0])), h = Math.max(20, Math.ceil(it.size[1])), b = K.cv(w, h), q = b.getContext('2d', {willReadFrequently: true}), lines = Array.from(word.children).map(el => el.textContent), r = rng(slip.pos * 17 + 5), pts = [];
      q.textAlign = 'center'; q.textBaseline = 'middle'; q.fillStyle = '#fff'; lines.forEach((s, i) => { q.font = `${i ? 'italic 400' : cs.fontWeight} ${i ? px * .62 : px}px ${cs.fontFamily}`; q.fillText(s, w / 2, h / 2 + (lines.length > 1 ? (i ? px * .52 : -px * .3) : 0)); });
      const data = q.getImageData(0, 0, w, h).data; for (let k = 0; k < 40000 && pts.length < it.r.length; k++) { const X = r() * w | 0, Y = r() * h | 0; if (data[(Y * w + X) * 4 + 3] > 130) pts.push([X - w / 2, Y - h / 2]); }
      it.pts = pts; it.open = now(); it.turn = slip.r || 0; this.run();
    }
    leave(slip) { const it = this.items.get(slip); if (it && !it.gone) { it.gone = now(); this.run(); } }
    clear() { this.items.clear(); }
    run() { if (!this.raf) this.raf = requestAnimationFrame(this.tick); }
    tick() {
      this.raf = 0; this.fit(); const c = this.c, t = now(); c.setTransform(this.k, 0, 0, this.k, 0, 0); c.clearRect(0, 0, this.w, this.h); c.globalCompositeOperation = 'lighter';
      for (const [slip, it] of this.items) {
        if (!slip.el.isConnected) { this.items.delete(slip); continue; }
        const f = smooth((t - it.at) / it.ms), X = mix(it.from[0], it.to[0], f), Y = mix(it.from[1], it.to[1], f) - Math.sin(Math.PI * f) * it.size[1] * .5, o = it.pts ? smooth((t - it.open) / 950) : 0, calm = it.pts ? cl((t - it.open - 1500) / 1400) : 0, out = it.gone ? cl((t - it.gone) / 700) : 0, ca = Math.cos((it.turn || 0) * Math.PI / 180), sa = Math.sin((it.turn || 0) * Math.PI / 180), red = slip.clash;
        if (out >= 1) { this.items.delete(slip); continue; }
        const many = Math.round(mix(it.r.length, 64, calm)), sw = it.size[0] * .3, sh = it.size[1] * .16;
        for (let k = 0; k < many; k++) {
          const [u, v, w, z] = it.r[k], q = it.pts && it.pts.length ? it.pts[k % it.pts.length] : [0, 0], late = cl(o * 1.35 - z * .35), wx = q[0] * ca - q[1] * sa, wy = q[0] * sa + q[1] * ca;
          const x = X + mix(u * sw + 10 * Math.sin(t / 700 + w), wx, late) + out * u * 90, y = Y + mix(v * sh + 9 * Math.sin(t / 520 + w * 2), wy, late) - out * 120 * z, s = (1.3 + z * 1.9) * (1 - out), a = (.4 + .6 * Math.sin(t / 330 + w * 3) ** 2) * (1 - out);
          c.fillStyle = red ? `rgba(255,120,96,${a})` : k % 3 ? `rgba(255,190,104,${a})` : `rgba(255,244,212,${a})`; c.fillRect(x - s / 2, y - s / 2, s, s);
        }
      }
      if (this.items.size) this.run();
    }
    destroy() { cancelAnimationFrame(this.raf); this.items.clear(); this.el.remove(); }
  }

  /* ---------- картина на экране ---------- */
  class Vessel {
    constructor(id, root, calm) {
      this.id = id; this.v = V[id]; this.root = root; this.calm = calm; this.seed = 1;
      this.d = {notes: [], gone: [], spits: [], total: 0, left: 0, phase: 'wait', at: 0, ms: 1};
      this.host = document.createElement('div'); this.host.className = 'zs-art'; this.host.setAttribute('aria-hidden', 'true');
      this.veil = document.createElement('i'); this.veil.className = 'zs-veil'; root.prepend(this.host, this.veil);
      this.player = new K.Player(this.host, {fps: 40}); this.layer = this.player.play('zero-' + id, {data: this.d, fade: 0});
      this.sparks = this.v.ghost && !calm ? new Sparks(root) : null;
    }
    /** Точка картины (кадр 1600 × 900, обрезан по экрану) → точка сцены. */
    px([x, y]) { const w = this.root.clientWidth || 1, h = this.root.clientHeight || 1, k = Math.max(w / W, h / H); return {x: w / 2 + (x - W / 2) * k, y: h / 2 + (y - H / 2) * k}; }
    mouth(i, n) { return this.px(this.v.mouth(i, n)); }
    still() { if (this.calm || K.reduced()) this.player.draw(this.layer); }       // без движения картину обновляет событие
    total(n) { if (this.d.total !== n) { this.d.total = n; this.still(); } }
    drop(quiet) { this.d.notes.push({at: quiet || this.calm ? far : now(), seed: 31 * this.seed++}); this.d.gone = this.d.gone.filter(g => now() - g.out < 3000); this.still(); return this.v.fly * this.v.land; }
    take() { const n = this.d.notes.pop(); if (n) this.d.gone.push({out: this.calm ? far : now(), i: this.d.notes.length}); this.still(); }
    reset(n) { this.d.notes = []; this.d.spits = []; for (let i = 0; i < n; i++) this.d.notes.push({at: far, seed: 31 * this.seed++}); this.still(); }
    mix(ms) { Object.assign(this.d, {phase: 'mix', at: now(), ms}); }
    spit() { this.d.spits.push(now()); }
    table(on) { Object.assign(this.d, {phase: on ? 'table' : 'wait', at: this.calm ? far : now(), left: on ? this.d.notes.length : 0}); if (!on) this.d.notes = []; this.still(); }
    destroy() { this.player.clear(); if (this.sparks) this.sparks.destroy(); this.host.remove(); this.veil.remove(); }
  }

  window.ZeroVessels = {has: id => !!V[id], ids: Object.keys(V), make: (id, root, calm) => V[id] ? new Vessel(id, root, calm) : null};
})();
