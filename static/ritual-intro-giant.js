/* Заставка «Каменный страж»: туман в горах, самая близкая гора похожа на спящего великана: на плечах у него растёт лес.
   Приход: на камне проступает и загорается руна игрока, вниз сыплются камешки. Все в сборе — страж открывает глаза,
   на груди складывается знак. Финал: он выпрямляется, с плеч летят птицы и туман, за спиной светает.
   Общая часть — static/ritual-paint.js. */
(function () {
  'use strict';
  const P = window.RitualPaint, K = window.SceneKit, Geo = window.RitualGeo;
  if (!P) return;
  const {TAU, mix, cl, smooth, rng, rgba, tint, add, curve, fog, sky, glow, nebula, stars, ridge, pine, grad, motes} = K;
  const LIT = 950, X = 800;
  // левая половина стража от макушки до земли; правая — отражение, чуть неровное
  const HALF = [[772, 116, 1], [722, 138], [676, 156, 1], [656, 206], [648, 280], [604, 312], [520, 336], [446, 384], [396, 470], [356, 580], [326, 690], [262, 960, 1]];
  const RIGHT = HALF.map(([x, y, c], k) => [1600 - x + [6, 8, -4, 0, 4, -8, 6, 10, 0, 6, 0, 0][k], y + [6, -6, 4, 0, 6, -4, 8, -6, 6, 0, 4, 0][k], c]);
  const BODY = [...HALF.slice().reverse(), ...RIGHT];
  const SPOTS = {2: [[566, 410], [1034, 410]], 3: [[566, 410], [1034, 410], [450, 560]], 4: [[566, 410], [1034, 410], [446, 566], [1154, 566]], 5: [[566, 398], [1034, 398], [482, 506], [1118, 506], [424, 640]],
    6: [[566, 398], [1034, 398], [482, 506], [1118, 506], [424, 640], [1176, 640]], 7: [[588, 384], [1012, 384], [492, 456], [1108, 456], [452, 560], [1148, 560], [400, 672]], 8: [[588, 384], [1012, 384], [492, 456], [1108, 456], [452, 560], [1148, 560], [400, 672], [1200, 672]]};

  P.intro('giant', {name: 'Каменный страж', label: 'Руны участников', art(n) {
    const rnd = rng(23 + n), spots = (SPOTS[n] || SPOTS[8]).slice(0, n).map(([x, y]) => ({x, y}));
    while (spots.length < n) spots.push({x: 800 + (spots.length % 2 ? 380 : -380), y: 600});
    const trees = []; for (const [x0, x1, f] of [[416, 648, x => 398 - (x - 416) * .37], [952, 1184, x => 314 + (x - 952) * .36], [690, 906, x => 124 + Math.abs(x - 798) * .2]]) for (let x = x0; x < x1; x += 8 + rnd() * 9) trees.push([x, f(x) + 8, 15 + rnd() * 27, rnd() * TAU]);
    const birds = Array.from({length: 13}, () => ({x: (rnd() < .5 ? -1 : 1) * (190 + rnd() * 170), d: rnd() * 700, vx: 60 + rnd() * 120, vy: 90 + rnd() * 110, p: rnd() * TAU, s: 6 + rnd() * 6}));
    const pebbles = Array.from({length: n * 9}, (_, k) => ({i: k % n, dx: (rnd() - .5) * 60, vx: (rnd() - .5) * 60, d: rnd() * 380, s: 1.6 + rnd() * 3}));
    const rise = st => st.finale ? (st.reduced ? 26 : 46) * smooth((st.ft - 2700) / 2600) : 0;
    const shake = st => { if (st.reduced) return 0; const a = Math.max(0, ...st.ages.map(v => v < 0 ? 0 : v < 300 ? 0 : Math.exp(-(v - 300) / 420) * 1.6)), f = st.finale && st.ft > 2700 && st.ft < 5600 ? 2.2 * Math.sin(Math.PI * (st.ft - 2700) / 2900) : 0; return (a + f) * Math.sin(st.ms / 26); };
    const shift = st => ({x: shake(st), y: (st.reduced ? 0 : 3 * Math.sin(st.t * .5)) - rise(st)});
    const lines = [[[560, 830], [548, 660], [572, 520], [640, 440]], [[1040, 830], [1054, 660], [1028, 520], [960, 440]], [[600, 700], [690, 742], [800, 752], [910, 742], [1000, 700]], [[640, 440], [720, 366], [800, 352], [880, 366], [960, 440]], [[430, 480], [470, 600], [452, 800]], [[1170, 480], [1130, 600], [1148, 800]], [[694, 300], [744, 322], [800, 326], [856, 322], [906, 300]]];
    const brow = [[[664, 206], [726, 222], [786, 214], [800, 236], [814, 214], [874, 222], [936, 206]], [[800, 236], [784, 272], [800, 284], [816, 272], [800, 236]], [[716, 304], [760, 296], [800, 302], [840, 296], [884, 304]]];

    return {
      sign: {x: X, y: 560, k: .6}, spots, names: P.columns(spots, 634, 190, 680), litAt: LIT, title: 846, vig: .5, shift,
      back(c) {
        sky(c, [[0, '#040c16'], [.5, '#0e3242'], [.85, '#3c7c84'], [1, '#94bca8']], 700); nebula(c, [60, 150, 166], .27, 4, 760, 210); stars(c, 320, 470, 91);
        ridge(c, 560, 190, 45, '#2f6874', {f: .0042}); fog(c, 560, 150, [160, 216, 210], .5, 15); ridge(c, 640, 120, 5, '#1f4c59', {f: .005}); fog(c, 640, 150, [150, 210, 206], .5, 5);
      },
      live(c, t, st) {
        const o = shift(st), dawn = st.beat(3400, 6500), wake = st.reduced ? st.all : smooth((Math.max(...st.times) - 120) / 900), got = st.on.reduce((m, v) => m + v, 0) / n;
        glow(c, X, 300, 640, [120, 220, 210], .28 + .1 * got); if (dawn > 0) { glow(c, X, 420, 1000, [255, 214, 150], .62 * dawn, 620); glow(c, X, 210, 420, [255, 240, 200], .5 * dawn); }
        c.save(); c.translate(o.x, o.y);
        const body = curve(BODY); c.fillStyle = grad(c, 120, 780, '#14353f', '#050f16'); c.fill(body);
        c.save(); c.clip(body);
        // объём: свет сверху и по краю, тень под подбородком, трещины-складки
        glow(c, X, 90, 320, [190, 250, 240], .26, 80); glow(c, 480, 350, 260, [150, 226, 220], .2, 120); glow(c, 1120, 350, 260, [150, 226, 220], .2, 120);
        const sh = c.createRadialGradient(X, 350, 20, X, 350, 230); sh.addColorStop(0, 'rgba(3,10,16,.7)'); sh.addColorStop(1, 'rgba(3,10,16,0)'); c.fillStyle = sh; c.save(); c.translate(0, 200); c.scale(1, .42); c.fillRect(500, 100, 600, 500); c.restore();
        const chest = c.createRadialGradient(X, 560, 60, X, 560, 240); chest.addColorStop(0, `rgba(3,9,14,${.35 + .4 * wake})`); chest.addColorStop(1, 'rgba(3,9,14,0)'); c.fillStyle = chest; c.fillRect(540, 320, 520, 500);
        c.strokeStyle = 'rgba(160,230,220,.2)'; c.lineWidth = 2.2; for (const l of lines) c.stroke(curve(l, false)); c.strokeStyle = 'rgba(170,240,230,.42)'; c.lineWidth = 2.6; for (const l of brow) c.stroke(curve(l, false));
        c.restore();
        c.strokeStyle = `rgba(${mix(180, 255, dawn) | 0},${mix(240, 226, dawn) | 0},${mix(230, 176, dawn) | 0},${.55 + .35 * dawn})`; c.lineWidth = 2.2 + 1.4 * dawn; c.stroke(curve([...HALF.slice(0, 11).reverse(), ...RIGHT.slice(0, 11)], false));
        c.fillStyle = '#071820'; for (const [x, y, h, p] of trees) { const lean = st.reduced ? 0 : (.02 * Math.sin(t * .8 + p) + o.x * .03); c.save(); c.translate(x, y); c.rotate(lean); pine(c, 0, 0, h); c.restore(); }
        // глаза: спит — тёмные щели, проснулся — свет
        for (const s of [-1, 1]) {
          const x = X + s * 66, y = 246; c.strokeStyle = 'rgba(2,8,12,.9)'; c.lineWidth = 5; c.lineCap = 'round'; c.beginPath(); c.moveTo(x - 25, y - s * 3); c.quadraticCurveTo(x, y + 5, x + 25, y + s * 3); c.stroke();
          if (wake > 0) { glow(c, x, y, 110, [255, 224, 146], .95 * wake); glow(c, x, y, 34, [255, 246, 214], wake); c.fillStyle = '#fff4cc'; c.beginPath(); c.ellipse(x, y, 25, 8.5 * wake, s * -.12, 0, TAU); c.fill(); }
        }
        // руны
        for (let i = 0; i < n; i++) {
          const p = spots[i], h = st.hue(i), k = st.on[i], f = st.flash[i], draw = c2 => { c2.beginPath(); for (const run of Geo.stoneRune(i)) run.forEach(([x, y], q) => q ? c2.lineTo(x * 3.3, y * 3.3) : c2.moveTo(x * 3.3, y * 3.3)); c2.stroke(); };
          c.save(); c.translate(p.x, p.y); c.lineCap = c.lineJoin = 'round'; c.strokeStyle = 'rgba(2,8,12,.8)'; c.lineWidth = 7; draw(c); c.strokeStyle = 'rgba(170,236,226,.42)'; c.lineWidth = 1.8; draw(c);
          if (k > 0) { const dim = 1 - .5 * st.left[i]; glow(c, 0, 0, 100 + 170 * f, h, (.85 + .15 * f) * k * dim); add(c, () => { c.strokeStyle = rgba(h, .35 * k); c.lineWidth = 15; draw(c); c.strokeStyle = rgba(tint(h, .3), k); c.lineWidth = 7.5; draw(c); }); c.strokeStyle = rgba(tint(h, .82), k); c.lineWidth = 3.2; draw(c); }
          c.restore();
        }
        c.restore();
        c.fillStyle = '#040c12'; c.fillRect(0, 862, 1600, 38);      // земля под лесом: по ней картина продолжается на высоком экране
      },
      front(c, t, st) {
        const up = rise(st) / 46;
        // камешки с плеч и птицы в финале
        if (!st.reduced) {
          c.fillStyle = '#0a2029'; for (const p of pebbles) { const a = st.ages[p.i] - 320 - p.d; if (a < 0 || a > 1500) continue; const s = a / 1000, q = spots[p.i], y = q.y + 24 + 260 * s * s; if (y > 800) continue; c.beginPath(); c.arc(q.x + p.dx + p.vx * s, y, p.s, 0, TAU); c.fill(); }
          if (st.finale && st.ft > 2800) { c.strokeStyle = '#04141b'; c.lineWidth = 2.6; c.lineCap = 'round'; for (const b of birds) { const a = (st.ft - 2800 - b.d) / 1000; if (a < 0) continue; const side = Math.sign(b.x), x = X + b.x + side * b.vx * a, y = 350 - Math.abs(b.x) * .1 - b.vy * a + 14 * Math.sin(a * 3 + b.p), w = b.s * (.35 + .65 * Math.abs(Math.sin(a * 9 + b.p))); c.beginPath(); c.moveTo(x - b.s * 1.5, y - w); c.quadraticCurveTo(x - 2, y - w * .2, x, y); c.quadraticCurveTo(x + 2, y - w * .2, x + b.s * 1.5, y - w); c.stroke(); } }
        }
        fog(c, 770 - 30 * up, 170 + 60 * up, [140, 206, 200], .66, 15, t, 9); ridge(c, 856, 56, 31, '#040c12', {f: .006, tree: 40}); fog(c, 866, 80, [90, 160, 160], .3, 25, t);
        motes(c, 30, 5, [190, 255, 230], .6, t, [260, 420, 1080, 380], 10);
      },
      target: (i, st) => { const o = shift(st); return {x: spots[i].x + o.x, y: spots[i].y + o.y}; },
      // звук: камень скрежещет, сыплются камешки, руна гудит; все — низкий вздох; финал — гора встаёт
      arrive(cue) { cue(260, v => { const now = v.ctx.currentTime; v.noise(now, .7, .05, 'lowpass', 220, 90, .5); for (let k = 0; k < 6; k++) v.noise(now + .22 + k * .13, .04, .014, 'bandpass', 1500 + k * 170, 900, .4, 3); }); },
      lit(v) { v.boom(0, .1); v.ping(147, v.ctx.currentTime, .05, 1.6, .7); v.ping(294, v.ctx.currentTime + .02, .02, 1.4, .8); },
      whole(cue) { cue(60, v => { const now = v.ctx.currentTime; v.noise(now, 1.6, .05, 'lowpass', 160, 420, .7); v.boom(.1, .12); v.ping(98, now + .2, .06, 2.6, .8); }); },
      finale(cue) { cue(2700, v => { const now = v.ctx.currentTime; v.noise(now, 2.8, .07, 'lowpass', 120, 320, .6); v.boom(.1, .12); v.boom(1.2, .12); for (let k = 0; k < 12; k++) v.noise(now + .3 + k * .2, .05, .014, 'bandpass', 1300 + (k * 377 % 900), 900, .4, 3); }); cue(P.F.trace, v => { const now = v.ctx.currentTime; [294, 440, 587].forEach((f, k) => v.ping(f, now + k * .18, .035, 3, 1)); }); }
    };
  }});
})();
