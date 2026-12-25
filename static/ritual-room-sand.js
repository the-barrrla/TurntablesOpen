/* Комната «Песок из света»: зал с зеркальным полом, у каждого песочные часы, в них вместо песка — свет. Шаг обучения
   пересыпает его вниз. Готов — упала последняя крупинка, над часами встаёт знак кампании. Бой — в часах вихрь,
   добыча — в песке золотые монеты, отдых — вокруг часов вьются светлячки. Готовы все — песок уходит вверх, в общий знак. */
(function () {
  'use strict';
  const P = window.RitualPaint, K = window.SceneKit;
  if (!P || !K) return;
  const {TAU, mix, cl, smooth, rng, rgba, tint, add, curve, fog, sky, glow, nebula, stars, ridge, grad, reflect, motes} = K;
  const FLOOR = 596, Y = 392, GOLD = [255, 214, 140];

  P.room('sand', {name: 'Песок из света', art(n) {
    const pitch = Math.min(244, 1490 / n), k = Math.min(1.16, pitch / 190), w = 60 * k, H = 138 * k, rand = rng(3302);
    const xs = Array.from({length: n}, (_, i) => 800 + (i - (n - 1) / 2) * pitch);
    const half = [[-1, -1], [-.99, -.62], [-.56, -.24], [-.085, -.03], [-.085, .03], [-.56, .24], [-.99, .62], [-1, 1]];
    const glass = curve([...half.map(([x, y], j) => [x * w, y * H, j === 0 || j === 7 ? 1 : 0]), ...half.slice().reverse().map(([x, y], j) => [-x * w, y * H, j === 0 || j === 7 ? 1 : 0])]);
    // полуширина стекла на высоте v (−1…1)
    const wide = v => { const a = Math.abs(v), t = [[.03, .085], [.24, .56], [.62, .99], [1, 1]]; if (a <= .03) return .085; for (let j = 1; j < t.length; j++) if (a <= t[j][0]) return mix(t[j - 1][1], t[j][1], smooth((a - t[j - 1][0]) / (t[j][0] - t[j - 1][0]))); return 1; };
    const grains = Array.from({length: 60}, () => ({x: rand() * 2 - 1, y: rand(), s: .8 + rand() * 1.3, p: rand() * TAU, v: 1 + rand() * 2.4}));
    const fall = Array.from({length: 15}, () => ({x: rand() * 2 - 1, d: rand(), v: 1.1 + rand() * .7}));
    const coins = Array.from({length: 8}, () => ({x: rand() * 1.5 - .75, y: rand(), p: rand() * TAU, a: rand() * 1.2 - .6}));
    const whirl = Array.from({length: 30}, () => ({a: rand() * TAU, y: rand(), v: 2.6 + rand() * 2.4, s: .8 + rand()}));
    const flies = Array.from({length: 7}, () => ({a: rand() * TAU, h: rand() * 2 - 1, v: .24 + rand() * .3}));
    const rise = Array.from({length: 34}, () => ({d: rand(), x: rand() * 2 - 1, s: .7 + rand() * .9, b: rand() * 2 - 1}));
    const veils = Array.from({length: 7}, (_, j) => ({x: 90 + j * 237 + (rand() - .5) * 70, w: 5 + rand() * 9, a: .25 + rand() * .3, p: rand() * TAU, v: 150 + rand() * 90}));

    return {
      vig: .48, iconSize: 34 * Math.max(.82, Math.min(1, pitch / 210)),
      seats: xs.map(x => ({x, y: 676, w: pitch - 22})),
      anchor: i => ({x: xs[i], y: Y - H * .4}),
      icon: (i, st) => ({x: xs[i], y: Y - H - 58 * Math.min(1, k) + 3 * Math.sin(st.t * .7 + i)}),
      back(c) {
        sky(c, [[0, '#07060f'], [.6, '#231634'], [1, '#5a3352']], FLOOR); nebula(c, [170, 100, 150], .34, 6, 800, 240); stars(c, 240, 400, 121);
        ridge(c, 520, 60, 41, '#3a2242', {f: .0032}); fog(c, 520, 150, [200, 130, 160], .4, 6); ridge(c, 566, 40, 17, '#26162f', {f: .0045}); fog(c, 572, 70, [210, 140, 160], .34, 16);
        c.fillStyle = grad(c, FLOOR, 900, '#1d1128', '#07040d'); c.fillRect(0, FLOOR, 1600, 304); glow(c, 800, FLOOR, 980, [255, 180, 150], .34, 22);
        // тонкие струи света с потолка: неподвижная часть
        add(c, () => { for (const v of veils) { const g = c.createLinearGradient(0, 0, 0, FLOOR); g.addColorStop(0, 'rgba(255,214,170,0)'); g.addColorStop(.5, `rgba(255,206,166,${.16 * v.a})`); g.addColorStop(1, `rgba(255,214,176,${.34 * v.a})`); c.fillStyle = g; c.fillRect(v.x - v.w / 2, 0, v.w, FLOOR); } }); for (const v of veils) glow(c, v.x, FLOOR, 60, [255, 206, 160], .5 * v.a, 9);
      },
      live(c, t, st) {
        const away = st.away(300, 3400); if (away > 0) glow(c, 800, 90, 560, [255, 210, 150], .55 * away, 320);
        if (!st.reduced) add(c, () => { for (const v of veils) for (let j = 0; j < 7; j++) { const y = (t * v.v + j * 97 + v.p * 90) % 640; if (y > FLOOR) continue; c.fillStyle = `rgba(255,232,200,${.5 * v.a * smooth(y / 260)})`; c.fillRect(v.x + (j % 3 - 1) * v.w * .3 - .8, y, 1.6, 7); } });
        for (let i = 0; i < n; i++) this.hourglass(c, t, st, i);
        reflect(c, FLOOR, {t, a: .5, dark: [12, 7, 20], wob: st.reduced ? 0 : 4});
        const g = c.createLinearGradient(0, FLOOR, 0, 900); g.addColorStop(0, 'rgba(10,6,18,.1)'); g.addColorStop(.3, 'rgba(10,6,18,.55)'); g.addColorStop(1, 'rgba(6,3,12,.8)'); c.fillStyle = g; c.fillRect(0, FLOOR, 1600, 304);
        motes(c, 26, 5, [255, 210, 170], .5, t, [100, 200, 1400, 460], 6);
      },
      hourglass(c, t, st, i) {
        const lit = st.lit(i), x = xs[i], h = st.hue(i), q = st.level(i), ready = st.ready(i), fight = st.mood(i, 'fight'), loot = st.mood(i, 'loot'), rest = st.mood(i, 'rest'), gain = st.gain(i), pour = gain < 0 || gain > 1900 ? 0 : Math.sin(Math.PI * gain / 1900);
        const drain = st.reduced ? 0 : st.away(700 + i * 120, 3000 + i * 120), pale = tint(h, .5), body = q * (1 - drain), shake = st.reduced ? 0 : fight * 1.6 * Math.sin(st.ms / 31 + i), since = st.since(i), flash = since < 0 || since > 1500 ? 0 : Math.pow(1 - since / 1500, 2);
        glow(c, x, Y + H * .4, 215 * k, h, (.12 + .4 * body + .2 * pour + .2 * ready * (1 - drain)) * lit);
        c.save(); c.translate(x + shake, Y); c.fillStyle = 'rgba(190,200,255,.07)'; c.fill(glass);
        c.save(); c.clip(glass);
        if (lit > 0) {
          // верх: сколько осталось; низ: сколько пройдено
          const left = (1 - q) * lit, topY = -H * (.06 + .8 * Math.pow(left, .72)), lowY = H * (1 - .84 * Math.pow(body, .72)), sand = c.createLinearGradient(0, -H, 0, H); sand.addColorStop(0, rgba(tint(h, .12))); sand.addColorStop(.5, rgba(tint(h, .3))); sand.addColorStop(1, rgba(tint(h, .6))); c.fillStyle = sand; c.globalAlpha = lit;
          if (left > .004) { const s = 7 * k * cl(left * 5), rim = [[-w, topY - s * .4, 1], [-w * .5, topY - s * .2], [0, topY + s], [w * .5, topY - s * .2], [w, topY - s * .4, 1]]; const g = c.createLinearGradient(0, topY, 0, 0); g.addColorStop(0, rgba(tint(h, -.18))); g.addColorStop(.55, rgba(tint(h, .06))); g.addColorStop(1, rgba(tint(h, .62))); c.fillStyle = g; c.fill(curve([...rim, [w, 0, 1], [-w, 0, 1]])); c.fillStyle = sand; glow(c, 0, -H * .1, (62 + 30 * pour) * k, pale, .8 * lit, (74 + 30 * pour) * k); add(c, () => { c.strokeStyle = rgba(tint(h, .7), .7 * lit); c.lineWidth = 1.8; c.stroke(curve(rim, false)); }); }
          if (body > .004) { const s = 26 * k * cl(body * 5) * (1 - .3 * body); c.fill(curve([[-w, H, 1], [-w, lowY + s, 1], [-w * .4, lowY + s * .5], [0, lowY - s * .3], [w * .4, lowY + s * .5], [w, lowY + s, 1], [w, H, 1]])); glow(c, 0, lowY + 14, (74 + 40 * pour) * k, pale, .75 * lit); }
          // струя
          if (left > .004 && ready < 1) { const a = lit * (.34 + .66 * pour + .3 * fight) * (1 - .5 * rest); add(c, () => { const g = c.createLinearGradient(0, -6, 0, lowY); g.addColorStop(0, rgba(pale, a)); g.addColorStop(1, rgba(pale, .35 * a)); c.fillStyle = g; c.fillRect(-(1 + 1.6 * pour), -8, 2 + 3.2 * pour, lowY + 8); }); if (!st.reduced) for (const f of fall) { const e = (t * f.v + f.d) % 1; c.fillStyle = `rgba(255,255,255,${.85 * a})`; c.fillRect(f.x * (2 + 5 * e * pour), lowY * e * e, 1.7, 2.6); } }
          // крупинки горят
          for (const g of grains) { const inTop = g.y < left * .5, yy = inTop ? mix(topY + 8, -H * .06, g.y / Math.max(.01, left * .5)) : mix(lowY + 12, H, g.y); if (inTop ? left < .03 : body < .03) continue; const a = (st.reduced ? .6 : .3 + .7 * Math.sin(t * g.v + g.p) ** 2) * lit; c.fillStyle = `rgba(255,255,255,${.75 * a})`; c.fillRect(g.x * wide(yy / H) * w * .94, yy, g.s, g.s); }
          if (loot > 0 && body > .05) for (const d of coins) { const y = mix(lowY + 20, H - 7, d.y), xx = d.x * wide(y / H) * w; c.save(); c.translate(xx, y); c.rotate(d.a); glow(c, 0, 0, 13 * k, GOLD, .8 * loot); c.fillStyle = `rgba(255,216,120,${loot})`; c.beginPath(); c.ellipse(0, 0, 6.4 * k, 3.8 * k, 0, 0, TAU); c.fill(); c.strokeStyle = `rgba(150,90,24,${.7 * loot})`; c.lineWidth = 1; c.stroke(); c.restore(); }
          if (fight > 0 && !st.reduced) for (const d of whirl) { const y = mix(-H * .9, -H * .16, d.y), a = d.a + t * d.v, r = wide(y / H) * w * .84, z = .5 + .5 * Math.sin(a); glow(c, Math.cos(a) * r, y + 5 * Math.sin(a), 6 * d.s * k, tint([255, 120, 90], .3), fight * (.3 + .7 * z)); }
        }
        c.restore();
        // стекло и оправа
        c.strokeStyle = 'rgba(232,236,255,.62)'; c.lineWidth = 1.7; c.stroke(glass); c.strokeStyle = 'rgba(255,255,255,.5)'; c.lineWidth = 2.8 * k; c.lineCap = 'round'; c.stroke(curve([[-w + 9 * k, -H + 16 * k], [-w + 10 * k, -H * .64], [-w * .62, -H * .34]], false)); c.stroke(curve([[w - 9 * k, H * .56], [w - 8 * k, H * .72], [w - 9 * k, H * .86]], false));
        c.fillStyle = '#0c0818'; const lineOf = a => { c.strokeStyle = `rgba(255,214,150,${a})`; };
        for (const d of [-1, 1]) {
          c.beginPath(); c.roundRect(-w - 15 * k, d * (H + 10 * k) - 9 * k, w * 2 + 30 * k, 18 * k, 6 * k); c.fill(); lineOf(.45 + .4 * ready); c.lineWidth = 1.5; c.stroke(); c.beginPath(); c.roundRect(-w * .62, d * (H + 23 * k) - 5 * k, w * 1.24, 10 * k, 5 * k); c.fill(); c.stroke();
          const px = d * (w + 8 * k); c.fillRect(px - 2.6 * k, -H, 5.2 * k, H * 2); lineOf(.4); c.lineWidth = 1; c.beginPath(); c.moveTo(px - 2.6 * k, -H); c.lineTo(px - 2.6 * k, H); c.stroke(); c.beginPath(); c.arc(px, 0, 5.6 * k, 0, TAU); c.fill(); lineOf(.7); c.stroke();
        }
        if (rest > 0 && !st.reduced) for (const d of flies) { const a = d.a + t * d.v * 2, z = Math.sin(a); glow(c, Math.cos(a) * (w + 30 * k), d.h * H * .8 + 9 * Math.sin(a * 1.7), 9 * k, [255, 214, 150], rest * (.35 + .65 * Math.sin(t * 1.6 + d.a * 4) ** 2) * (.55 + .45 * z)); }
        c.restore();
        if (flash > 0) { glow(c, x, Y - H * .4, 150 * k, h, flash); glow(c, x, Y - H * .4, 40 * k, [255, 246, 220], flash); }
        // знак кампании над готовыми часами: из часов к нему поднимается свет
        if (ready > 0) {
          const a = ready * (1 - st.away(200, 1100)), y = Y - H - 58 * Math.min(1, k); st.sign(c, x, y, 46 * Math.max(.85, Math.min(1, k)), a);
          if (!st.reduced && st.left < 0) for (let j = 0; j < 9; j++) { const e = (t * .16 + j / 9 + i * .13) % 1; glow(c, x + Math.sin(e * 5 + j * 2) * w * .5 * (1 - e * .6), mix(Y + H * .1, y + 8, e), 7 * k, pale, a * .8 * Math.sin(Math.PI * e)); }
        }
        // уход: песок поднимается в общий знак
        if (st.left >= 0 && !st.reduced) for (const r of rise) { const e = cl((st.left - 500 - i * 120 - r.d * 1700) / 1700); if (e <= 0 || e >= 1) continue; const s = smooth(e), u = 1 - s, cx = mix(x, 800, .25) + r.b * 60, x0 = x + r.x * w * .5, y0 = Y + H * .5; const X = u * u * x0 + 2 * u * s * cx + s * s * 800, YY = u * u * y0 + 2 * u * s * 150 + s * s * 74; glow(c, X, YY, 12 * r.s, e > .6 ? GOLD : pale, .9 * Math.sin(Math.PI * Math.min(1, e * 1.1))); glow(c, X, YY, 3.6 * r.s, [255, 250, 230], .9); }
      }
    };
  }});
})();
