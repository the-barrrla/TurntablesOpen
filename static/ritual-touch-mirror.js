/* Касание в ритуале сбора, заставка «Разбитое зеркало» (static/ritual-touch.js берёт предмет по заставке).
   На планшете — свой осколок крупно: тусклое стекло висит в воздухе, вокруг — осколки поменьше, у пришедших они светятся их цветами.
   Касание: по стеклу проходит блик, осколок вспыхивает цветом места, и в нём проступает силуэт того, кто пришёл.
   Фон — во весь экран: тёмный зал, вдали пустая овальная рама, под ней чёрная вода с отражением. */
(function () {
  'use strict';
  (window.RitualTouch = window.RitualTouch || {}).mirror = function (k) {
    const {g, seat, count, reduced, hue, HUES, TAU, ease, out, mix, rgb, frame, units, pct, arrived, glow, invite, shade, rng} = k;
    const LIT = 240, SHOW = 520, C = {x: 0, y: 6};
    // свой осколок: неровный многоугольник, у каждого места свой
    const rand = rng(300 + seat * 7), many = 7, shape = Array.from({length: many}, (_, i) => { const a = (i + .2 + rand() * .6) / many * TAU - Math.PI / 2, r = 118 + rand() * 56; return {x: Math.cos(a) * r * .82, y: Math.sin(a) * r * 1.16}; });
    const chips = Array.from({length: 7}, (_, i) => { const a = i / 7 * TAU + .5, r = rng(500 + i), sides = 4 + i % 3; return {a, d: 244 + r() * 30, s: 25 + r() * 15, p: r() * TAU, pts: Array.from({length: sides}, (_, q) => { const b = (q + r() * .5) / sides * TAU; return {x: Math.cos(b), y: Math.sin(b) * 1.25}; })}; });
    const others = Array.from({length: count}, (_, i) => i).filter(i => i !== seat), sparks = k.sparksOf(); let burst = false;

    const Bk = k.back, bk = k.bg, skyStars = Bk.stars(101 + seat, 60), low = Bk.mist(102, 9), LOW = Bk.haze([130, 110, 220], .3), DUST = Bk.motes(103, 28, {speed: .05, size: 1.8, color: [212, 214, 255], alpha: .55, glow: 6, twinkle: .5});
    function backdrop(now, T) {
      const {w, h} = Bk.size(), f = frame(), u = f.s, big = Math.max(w, h), floor = f.y + 262 * u, lift = T < 0 ? 0 : ease((T - LIT) / 300) * (1 - ease((T - 2000) / 2500)), cy = f.y - 4 * u, a = 206 * u, b = 262 * u;
      Bk.fill([[0, '#05050f'], [.65, '#17143f'], [1, '#33286c']], 0, floor);
      bk.save(); bk.globalCompositeOperation = 'lighter'; Bk.spot(Bk.haze([120, 96, 230], 1), f.x, cy, big * .6, .3); Bk.spot(Bk.haze(hue, 1), f.x, f.y, big * .5, .05 + .24 * lift); bk.restore(); skyStars(now, 0, floor, .5);
      for (const s of [-1, 1]) for (const [x, q, o] of [[470, 60, .95], [360, 34, .55]]) { bk.fillStyle = `rgba(8,6,27,${o})`; bk.fillRect(f.x + s * x * u - q * u / 2, 0, q * u, floor); bk.fillRect(f.x + s * x * u - q * u * .75, floor - 22 * u, q * u * 1.5, 22 * u); }
      // пустая рама за осколком
      bk.lineWidth = 26 * u; bk.strokeStyle = '#0a0820'; bk.beginPath(); bk.ellipse(f.x, cy, a, b, 0, 0, TAU); bk.stroke(); for (const d of [-13, 13]) { bk.lineWidth = 1.6; bk.strokeStyle = `rgba(255,214,146,${.42 + .3 * lift})`; bk.beginPath(); bk.ellipse(f.x, cy, a + d * u, b + d * u, 0, 0, TAU); bk.stroke(); }
      const water = bk.createLinearGradient(0, floor, 0, h); water.addColorStop(0, '#15113a'); water.addColorStop(1, '#04040c'); bk.fillStyle = water; bk.fillRect(0, floor, w, h - floor);
      bk.save(); bk.globalCompositeOperation = 'lighter'; Bk.spot(k.tinted(T < 0 ? [140, 130, 240] : hue), f.x, floor + 50 * u, 300 * u, .12 + .4 * lift, .22); bk.restore(); bk.fillStyle = 'rgba(200,196,255,.2)'; bk.fillRect(0, floor, w, 1.2); low(now, floor - 10 * u, 90 * u, LOW, .8); DUST(now, 0, h);
    }

    const path = (pts, s = 1) => { g.beginPath(); pts.forEach((p, i) => i ? g.lineTo(p.x * s, p.y * s) : g.moveTo(p.x * s, p.y * s)); g.closePath(); };
    function glass(pts, s, col, level, phase, t) {
      const r = s, x = Math.sin(phase + t * .4) * r, y = Math.cos(phase + t * .4) * r, l = g.createLinearGradient(-x, -y, x, y), c = (dull, k2) => rgb(dull.map((v, i) => mix(v, col.map(q => k2 > 0 ? mix(q, 255, k2) : q * (1 + k2))[i], level)), mix(.55, .95, level));
      l.addColorStop(0, c([150, 158, 214], .7)); l.addColorStop(.42, c([54, 54, 110], -.12)); l.addColorStop(1, c([30, 28, 74], -.6)); g.fillStyle = l; g.fill();
      g.lineJoin = 'round'; g.lineWidth = 2; g.strokeStyle = `rgba(228,234,255,${.4 + .5 * level})`; g.stroke();
    }
    function draw(now, T) {
      const f = frame(), t = reduced ? 0 : now / 1000, on = T < 0 ? 0 : reduced ? 1 : ease((T - LIT) / 260), show = T < 0 ? 0 : reduced ? 1 : ease((T - SHOW) / 900), hit = T < 0 || reduced ? 0 : Math.exp(-Math.pow((T - LIT - 130) / 230, 2));
      g.save(); g.translate(f.x, f.y); g.scale(f.s, f.s); g.lineCap = 'round'; shade(0, 0, 330, .4, 1);
      // осколки вокруг: пришедшие — цветные, остальные тусклые
      chips.forEach((c, i) => { const who = others[i], here = who !== undefined && arrived.has(who), col = here ? HUES[who % HUES.length] : [120, 126, 190], x = Math.cos(c.a) * c.d + 6 * Math.sin(t * .5 + c.p), y = Math.sin(c.a) * c.d * .98 + 8 * Math.sin(t * .6 + c.p * 2); if (here) { g.save(); g.globalCompositeOperation = 'lighter'; glow(x, y, c.s * 3.2, .6, k.tinted(col)); g.restore(); } g.save(); g.translate(x, y); g.rotate(c.p + .12 * Math.sin(t * .4 + c.p)); path(c.pts, c.s); glass(c.pts, c.s, col, here ? .95 : 0, c.p, t); g.restore(); });
      const by = C.y + (reduced ? 0 : 7 * Math.sin(t * .9)), turn = reduced ? 0 : .04 * Math.sin(t * .6);
      if (on > 0) { g.save(); g.globalCompositeOperation = 'lighter'; glow(C.x, by, 300 + 130 * hit, .5 * on + .4 * hit); g.restore(); }
      g.save(); g.translate(C.x, by); g.rotate(turn); path(shape); glass(shape, 170, hue, T < 0 ? .14 : on, .7, t); g.save(); path(shape); g.clip();
      // тот, кто пришёл: силуэт в плаще с капюшоном
      if (show > 0) { g.save(); g.translate(0, mix(26, 0, show)); g.globalAlpha = show; g.fillStyle = 'rgba(8,6,26,.86)'; g.beginPath(); g.moveTo(-84, 220); g.quadraticCurveTo(-78, 40, -40, 6); g.quadraticCurveTo(-32, -4, -33, -30); g.bezierCurveTo(-36, -74, -10, -94, 4, -98); g.bezierCurveTo(26, -84, 38, -60, 33, -28); g.quadraticCurveTo(34, -4, 44, 8); g.quadraticCurveTo(80, 44, 86, 220); g.closePath(); g.fill(); g.strokeStyle = rgb(hue.map(v => mix(v, 255, .6)), .8); g.lineWidth = 2; g.stroke(); g.fillStyle = 'rgba(0,0,0,.5)'; g.beginPath(); g.ellipse(0, -42, 19, 26, 0, 0, TAU); g.fill(); g.restore(); }
      // блик проходит по стеклу
      const s = T >= 0 && !reduced ? mix(-1.5, 1.7, ease(T / 900)) : reduced ? -.4 : ((t * .16) % 1) * 3.4 - 1.7; g.fillStyle = `rgba(255,255,255,${T >= 0 && T < 900 ? .5 : .14})`; for (const [d, w] of [[0, 34], [52, 10]]) { g.beginPath(); g.moveTo(s * 170 + d + 60, -230); g.lineTo(s * 170 + d + 60 + w, -230); g.lineTo(s * 170 + d - 60 + w, 230); g.lineTo(s * 170 + d - 60, 230); g.fill(); }
      g.restore(); path(shape); g.strokeStyle = on > 0 ? rgb(hue.map(v => mix(v, 255, .7)), .6 + .4 * on) : `rgba(226,232,255,${reduced ? .6 : .5 + .2 * Math.sin(now / 480)})`; g.lineWidth = 3 + 3 * hit; g.stroke(); g.restore();
      if (T < 0) burst = false; else if (T >= LIT && !burst) { burst = true; sparks.burst(C.x, by, 40, {speed: 420, up: 0}); }
      if (T >= LIT && !reduced) { const q = (T - LIT) / 1000; if (q < 1) { g.strokeStyle = rgb(hue.map(v => mix(v, 255, .5)), .6 * (1 - q)); g.lineWidth = 2.4; g.beginPath(); g.arc(C.x, by, 130 + out(q) * 150, 0, TAU); g.stroke(); } }
      sparks.draw(now); if (T < 0) invite(C.x, by, now, 26, 96); g.restore();
    }
    return {
      lead: ['Коснитесь своего осколка', 'Зеркало вас узнало'], hold: 2300, anchor: () => pct(C),
      hit(px, py) { const p = units(px, py); return Math.abs(p.x - C.x) < 150 && Math.abs(p.y - C.y) < 200; }, backdrop, draw,
      // как на телевизоре: стекло звенит и переливается
      sound(v) { const now = v.ctx.currentTime, lit = LIT / 1000; for (let q = 0; q < 6; q++) v.ping(2100 + 330 * ((q * 3 + seat) % 5), now + q * .07, .009 + q * .002, .8, 1); v.boom(lit, .06); v.ping([988, 1109, 1175, 1319, 1480, 1568, 1760, 1976][seat % 8], now + lit, .04, 2.2, 1); v.tlink(seat, .7, lit + .1); }
    };
  };
})();
