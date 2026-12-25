/* Заставка «Часовая башня»: мы внутри башни, за огромным стеклянным циферблатом — лунная ночь и крыши города.
   Приход: стрелка идёт к часу игрока, шестерни проворачиваются, у цифры загорается лампа его цвета, а на полу перед
   циферблатом появляется ещё один силуэт. Все в сборе — стрелки сходятся на двенадцати, на стекле складывается знак.
   Финал: бьют часы, шестерни разгоняются, за стеклом светает. Общая часть — static/ritual-paint.js. */
(function () {
  'use strict';
  const P = window.RitualPaint, K = window.SceneKit;
  if (!P) return;
  const {TAU, mix, cl, smooth, rng, rgba, tint, add, poly, fog, sky, glow, star, moon, roofs, windows, traveler, motes, memo} = K;
  const X = 800, Y = 408, R = 288, LIT = 950, INK = '#070a1c';

  function gear(c, x, y, r, teeth, a, col, edge = 0) {
    c.save(); c.translate(x, y); c.rotate(a); c.fillStyle = col; c.beginPath();
    for (let k = 0; k < teeth; k++) { const q = k / teeth * TAU, w = TAU / teeth; c.arc(0, 0, r, q, q + w * .46); c.arc(0, 0, r * (1 - 1.7 / teeth), q + w * .56, q + w * .92); }
    c.closePath(); c.moveTo(r * .62, 0); c.arc(0, 0, r * .62, 0, TAU, true); c.fill();
    if (edge) { c.strokeStyle = `rgba(150,176,255,${edge})`; c.lineWidth = 1.5; c.stroke(); }
    c.lineWidth = r * .1; c.strokeStyle = col; for (let k = 0; k < 6; k++) { const q = k / 6 * TAU; c.beginPath(); c.moveTo(0, 0); c.lineTo(Math.cos(q) * r * .7, Math.sin(q) * r * .7); c.stroke(); } c.beginPath(); c.arc(0, 0, r * .19, 0, TAU); c.fill(); c.restore();
  }

  P.intro('clock', {name: 'Часовая башня', label: 'Часы участников', art(n) {
    const rnd = rng(19 + n), rows = [Math.ceil(n / 2), Math.floor(n / 2)];
    // час игрока: слева и справа от двенадцати, шестёрку и двенадцать не занимаем
    const hour = Array.from({length: n}, (_, i) => { const left = i % 2 === 0, many = rows[left ? 0 : 1], q = many > 1 ? (i >> 1) / (many - 1) : .5, h = many > 1 ? mix(1.4, 4.6, q) : 3; return (left ? -h : h) / 12 * TAU - Math.PI / 2; });
    const spots = hour.map(a => ({x: X + Math.cos(a) * (R + 8), y: Y + Math.sin(a) * (R + 8)}));
    const crowd = Array.from({length: n}, (_, i) => { const q = n > 1 ? i / (n - 1) - .5 : 0; return {x: X + q * Math.min(560, 96 * n) + (rnd() - .5) * 18, s: .82 + rnd() * .24, flip: rnd() < .5, staff: rnd() < .4 ? 1 : 0, y: 846 + rnd() * 8}; });
    // минутная стрелка: идёт к часу того, кто пришёл последним; когда все в сборе — на двенадцать
    const near = (a, b) => { while (b - a > Math.PI) b -= TAU; while (b - a < -Math.PI) b += TAU; return b; };
    function hand(st) {
      const came = st.ages.map((a, i) => [a, i]).filter(v => v[0] >= 0).sort((a, b) => b[0] - a[0]); let a = Math.PI * .62;
      for (const [age, i] of came) a = mix(a, near(a, hour[i]), st.reduced ? st.on[i] : back(cl(age / LIT)));
      const up = st.reduced ? st.all : back(cl(Math.max(...st.times) / 1300)); return mix(a, near(a, -Math.PI / 2), Math.max(...st.times) > 0 ? up : 0);
    }
    const back = v => { const e = smooth(v); return e + Math.sin(cl((v - .75) / .25) * Math.PI * 2) * .02; };
    // шестерни едут рывком на каждый приход и разгоняются в финале
    const turned = st => st.reduced ? 0 : st.t * .05 + st.ages.reduce((m, a) => m + (a < 0 ? 0 : back(cl(a / LIT))), 0) * .5 + (st.finale ? 5 * Math.pow(cl((st.ft - 2400) / 4300), 2.4) : 0);
    const city = c => { sky(c, [[0, '#24357a'], [.6, '#6f8ae0'], [1, '#b7c6ff']], 700); moon(c, 696, 268, 60, [250, 252, 255], .5); fog(c, 470, 260, [200, 214, 255], .5, 5); };

    return {
      sign: {x: X, y: Y, k: .65}, spots, names: P.columns(spots, 560, 130, 660), litAt: LIT, title: 52, vig: .5,
      back(c) {
        sky(c, [[0, '#04050f'], [1, '#0c1230']]); glow(c, X, Y, 860, [120, 150, 255], .5);
        // пол, лучи из окна на пол
        c.save(); c.globalCompositeOperation = 'lighter'; const f = c.createLinearGradient(0, 520, 0, 900); f.addColorStop(0, 'rgba(130,160,255,.12)'); f.addColorStop(1, 'rgba(130,160,255,0)'); c.fillStyle = f; c.fill(poly([[560, 560], [1040, 560], [1380, 900], [220, 900]])); c.restore();
        c.fillStyle = '#05071a'; c.fillRect(0, 800, 1600, 110); glow(c, X, 836, 560, [130, 160, 255], .6, 52);
      },
      live(c, t, st) {
        const g = turned(st), dawn = st.beat(3400, 6500), b = st.all, all = Math.max(...st.times);
        for (const [x, y, r, k, v] of [[344, 250, 168, 20, .8], [1282, 560, 190, 22, -.7]]) gear(c, x, y, r, k, g * v, '#121943', .1);
        for (const [x, y, r, k, v] of [[226, 560, 208, 24, -.66], [1336, 206, 150, 18, .9], [1512, 384, 130, 16, -1.04], [84, 262, 122, 15, 1.1]]) gear(c, x, y, r, k, g * v, INK, .16);
        // за стеклом: ночь, крыши, рассвет
        c.save(); c.beginPath(); c.arc(X, Y, R, 0, TAU); c.clip(); c.drawImage(memo('ritual-clock-city', city), 0, 0, 1600, 900);
        if (dawn > 0) { const q = c.createLinearGradient(0, Y - R, 0, Y + R); q.addColorStop(0, `rgba(96,84,160,${.7 * dawn})`); q.addColorStop(.6, `rgba(232,142,128,${.8 * dawn})`); q.addColorStop(.92, `rgba(255,204,124,${.95 * dawn})`); c.fillStyle = q; c.fillRect(X - R, Y - R, R * 2, R * 2); }
        fog(c, 500, 200, [214, 224, 255], .4, 15, t, 5);
        const roof = memo('ritual-clock-roofs', q => { const w = roofs(q, 690, 9, '#2c3c7c', 30, 92); windows(q, w.filter(p => p[0] > 500 && p[0] < 1100)); }); c.drawImage(roof, 0, 0, 1600, 900);
        // середина стекла темнеет под знак
        const d = c.createRadialGradient(X, Y, 120, X, Y, 214); d.addColorStop(0, `rgba(7,11,40,${.3 + .52 * b})`); d.addColorStop(.86, `rgba(7,11,40,${.3 + .52 * b})`); d.addColorStop(1, 'rgba(7,11,40,0)'); c.fillStyle = d; c.fillRect(X - R, Y - R, R * 2, R * 2);
        c.restore();
        // циферблат изнутри: цифры видны с обратной стороны
        c.strokeStyle = '#080b1e'; c.lineWidth = 24; c.beginPath(); c.arc(X, Y, R + 8, 0, TAU); c.stroke(); c.lineWidth = 7; c.beginPath(); c.arc(X, Y, R - 72, 0, TAU); c.stroke(); c.lineWidth = 4; c.beginPath(); c.arc(X, Y, R - 14, 0, TAU); c.stroke();
        c.strokeStyle = 'rgba(170,192,255,.5)'; c.lineWidth = 1.6; c.beginPath(); c.arc(X, Y, R + 20, 0, TAU); c.stroke();
        c.fillStyle = c.strokeStyle = '#080b1e'; for (let k = 0; k < 60; k++) { const a = k / 60 * TAU; c.lineWidth = k % 5 ? 2 : 5; c.beginPath(); c.moveTo(X + Math.cos(a) * (R - 14), Y + Math.sin(a) * (R - 14)); c.lineTo(X + Math.cos(a) * (R - 2), Y + Math.sin(a) * (R - 2)); c.stroke(); }
        c.font = '700 42px Georgia, serif'; c.textAlign = 'center'; c.textBaseline = 'middle'; ['XII', 'I', 'II', 'III', 'IV', 'V', 'VI', 'VII', 'VIII', 'IX', 'X', 'XI'].forEach((s, k) => { const a = -k / 12 * TAU - Math.PI / 2; c.save(); c.translate(X + Math.cos(a) * (R - 43), Y + Math.sin(a) * (R - 43)); c.rotate(a + Math.PI / 2); c.scale(-1, 1); c.fillText(s, 0, 2); c.restore(); });
        // лампы часов: луч к середине, вспышка
        for (let i = 0; i < n; i++) {
          const k = st.on[i], p = spots[i]; c.fillStyle = '#080b1e'; c.beginPath(); c.arc(p.x, p.y, 15, 0, TAU); c.fill(); c.strokeStyle = 'rgba(170,192,255,.55)'; c.lineWidth = 1.5; c.stroke(); if (!k) continue;
          const h = st.hue(i), f = st.flash[i], dim = 1 - .5 * st.left[i];
          add(c, () => { const q = c.createLinearGradient(p.x, p.y, X, Y); q.addColorStop(0, rgba(h, .6 * k * dim)); q.addColorStop(.72, rgba(h, .1 * k * dim)); q.addColorStop(1, rgba(h, 0)); c.fillStyle = q; const a = hour[i], w = 10; c.fill(poly([[p.x - Math.sin(a) * w, p.y + Math.cos(a) * w], [p.x + Math.sin(a) * w, p.y - Math.cos(a) * w], [X, Y]])); });
          glow(c, p.x, p.y, 120 + 150 * f, h, .7 * k * dim + .3 * f); c.fillStyle = rgba(tint(h, .4), k); c.beginPath(); c.arc(p.x, p.y, 11, 0, TAU); c.fill(); star(c, p.x, p.y, 5.5 + 6 * f, tint(h, .3), k * dim);
        }
        // стрелки: кованые, под знаком становятся прозрачнее
        const a = hand(st), fade = 1 - .74 * smooth((all - 1300) / 700); c.save(); c.globalAlpha = fade; c.translate(X, Y); c.fillStyle = '#050818'; c.strokeStyle = 'rgba(190,208,255,.7)'; c.lineWidth = 1.4;
        for (const [q, l, w] of [[mix(a * .083 + 2.2, -Math.PI / 2, b), 150, 12], [a, 236, 9]]) { c.save(); c.rotate(q); const s = poly([[-38, -w * .5], [l * .62, -w * .5], [l * .7, -w * 1.7], [l, 0], [l * .7, w * 1.7], [l * .62, w * .5], [-38, w * .5]]); c.fill(s); c.stroke(s); c.restore(); }
        c.beginPath(); c.arc(0, 0, 15, 0, TAU); c.fill(); c.stroke(); c.restore();
        // балки и пол
        c.fillStyle = INK; c.fillRect(0, 730, 1600, 20); c.fillRect(120, 0, 26, 820); c.fillRect(1454, 0, 26, 820); c.fillStyle = 'rgba(150,176,255,.18)'; c.fillRect(0, 730, 1600, 1.6);
        if (dawn > 0) glow(c, X, 838, 700, [255, 190, 120], .7 * dawn, 60);
      },
      front(c, t, st) {
        fog(c, 806, 100, [110, 134, 230], .3, 7, t); motes(c, 34, 3, [200, 216, 255], .5, t, [420, 460, 760, 380], -8);
        // отряд перед циферблатом: подходит из темноты
        crowd.forEach((p, i) => { const q = st.reduced ? st.on[i] : smooth(st.ages[i] / 1500); if (st.ages[i] < 0 || q <= 0) return; c.save(); c.globalAlpha = smooth(q * 1.6); const y = p.y + 34 * (1 - q); c.fillStyle = `rgba(2,3,10,${.5 * q})`; c.fill(poly([[p.x - 18, y - 2], [p.x + 20, y - 2], [p.x + 46 + (p.x - X) * .2, 905], [p.x - 44 + (p.x - X) * .2, 905]])); traveler(c, p.x, y, p.s, {col: '#03040c', staff: p.staff, flip: p.flip, rim: rgba(tint(st.hue(i), .35), .75)}); c.restore(); });
      },
      // звук: щелчки хода, лампа; все — колокол; финал — бой часов
      arrive(cue) { cue(30, v => { const now = v.ctx.currentTime; for (let k = 0; k < 7; k++) { v.noise(now + k * .12, .018, .03, 'bandpass', k % 2 ? 1700 : 2300, 1400, .25, 4); } }); cue(LIT - 40, v => { v.noise(v.ctx.currentTime, .06, .06, 'bandpass', 420, 180, .4, 2); }); },
      lit(v) { v.boom(.01, .05); v.ping(784, v.ctx.currentTime, .022, 1.4, .8); },
      whole(cue) { cue(300, v => bell(v, 1)); },
      finale(cue) { for (let k = 0; k < 4; k++) cue(2500 + k * 950, v => bell(v, .8 + k * .12)); cue(2400, v => { const now = v.ctx.currentTime; let d = 0; for (let k = 0; k < 26; k++) { v.noise(now + d, .016, .018, 'bandpass', k % 2 ? 1700 : 2300, 1400, .25, 4); d += .05 + .22 * Math.pow(.88, k); } }); }
    };
    function bell(v, k) { const now = v.ctx.currentTime; for (const [f, p, d] of [[196, .06, 3.4], [392, .035, 2.8], [466, .022, 2.2], [588, .018, 1.8], [784, .012, 1.4]]) v.ping(f, now, p * k, d, 1); v.boom(0, .05 * k); }
  }});
})();
