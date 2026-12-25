/* Касание в ритуале сбора, заставка «Звездочёт» (static/ritual-touch.js берёт предмет по заставке).
   На планшете — небесная сфера над обсерваторией: кольца, на них — планеты уже пришедших их цветами. Своя планета тёмная.
   Касание: из телескопа бьёт луч, планета вспыхивает цветом места, и от неё в обе стороны по кольцу бежит золото.
   Фон — во весь экран: ночное небо с цветной дымкой, внизу холмы с лесом и купол обсерватории с тёплым окном. */
(function () {
  'use strict';
  (window.RitualTouch = window.RitualTouch || {}).orrery = function (k) {
    const {g, seat, count, reduced, hue, HUES, TAU, ease, out, mix, rgb, frame, units, pct, arrived, glow, invite, shade, rng} = k;
    const RAY = 120, LIT = 420, RUN = 560, RUN_LEN = 1300, OPEN = .46, TILT = -.2, CY = -70, SCOPE = {x: -176, y: 208}, GOLD = [246, 192, 108];
    const others = Array.from({length: count}, (_, i) => i).filter(i => i !== seat);
    const radius = i => i === seat ? 250 : 92 + (others.length > 1 ? 116 * others.indexOf(i) / (others.length - 1) : 60);      // своё кольцо — внешнее
    const orbit = (r, a) => { const x = Math.cos(a) * r, y = Math.sin(a) * r * OPEN; return {x: x * Math.cos(TILT) - y * Math.sin(TILT), y: CY + x * Math.sin(TILT) + y * Math.cos(TILT)}; };
    const HOME = .62, ME = orbit(250, HOME), sparks = k.sparksOf(); let burst = false;

    const Bk = k.back, bk = k.bg, skyStars = Bk.stars(71 + seat, 190), low = Bk.mist(72, 8), LOW = Bk.haze([120, 150, 220], .26);
    const hill = Bk.profile([[-330, 250], [-250, 226], [-190, 214], [-120, 224], [0, 258], [160, 276], [330, 262]], 22, 2), far = Bk.profile([[-330, 214], [-100, 196], [120, 218], [330, 190]], 30, 5);
    function backdrop(now, T) {
      const {w, h} = Bk.size(), f = frame(), big = Math.max(w, h), lift = T < 0 ? 0 : ease((T - LIT) / 500) * (1 - ease((T - 2200) / 2600)), y = f.y + 230 * f.s;
      Bk.fill([[0, '#040718'], [.5, '#0c1742'], [.82, '#24336c'], [1, '#4a4f8c']], 0, y);
      bk.save(); bk.globalCompositeOperation = 'lighter';
      Bk.spot(Bk.haze([90, 80, 210], 1), w * .2, h * .24, big * .5, .3); Bk.spot(Bk.haze([50, 120, 190], 1), w * .86, h * .36, big * .46, .24); Bk.spot(Bk.haze(hue, 1), f.x, f.y + CY * f.s, big * .5, .04 + .16 * lift);
      bk.restore();
      skyStars(now, 0, y, 1);
      Bk.ridge(Bk.across(far), '#141d48', 'rgba(150,170,240,.14)'); low(now, y - 20 * f.s, 110 * f.s, LOW, .8);
      Bk.ridge(Bk.across(hill), '#060a1e', 'rgba(150,170,240,.2)');
    }

    function ring(r, a0, a1, width, color, alpha) { g.strokeStyle = color; g.globalAlpha = alpha; g.lineWidth = width; g.beginPath(); g.ellipse(0, CY, r, r * OPEN, 0, a0, a1); g.stroke(); g.globalAlpha = 1; }
    function planet(p, r, col, level) {
      if (level > 0) { g.save(); g.globalCompositeOperation = 'lighter'; glow(p.x, p.y, r * 5, .75 * level, k.tinted(col)); g.restore(); }
      const d = g.createRadialGradient(p.x - r * .4, p.y - r * .4, r * .1, p.x, p.y, r), a = col.map(v => mix(v, 255, .7)), b = col.map(v => v * .32);
      d.addColorStop(0, rgb([96, 104, 150].map((v, i) => mix(v, a[i], level)))); d.addColorStop(.5, rgb([40, 46, 88].map((v, i) => mix(v, col[i], level)))); d.addColorStop(1, rgb([14, 17, 42].map((v, i) => mix(v, b[i], level))));
      g.fillStyle = d; g.beginPath(); g.arc(p.x, p.y, r, 0, TAU); g.fill(); g.strokeStyle = 'rgba(190,204,255,.45)'; g.lineWidth = 1.4; g.stroke();
    }
    function draw(now, T) {
      const f = frame(), t = reduced ? 0 : now / 1000;
      g.save(); g.translate(f.x, f.y); g.scale(f.s, f.s); g.lineCap = 'round'; g.lineJoin = 'round'; shade(0, CY, 330, .45, .7);
      const on = T < 0 ? 0 : reduced ? 1 : ease((T - LIT) / 220), run = T < 0 ? 0 : reduced ? Math.PI : Math.PI * ease((T - RUN) / RUN_LEN);
      g.save(); g.translate(0, CY); g.rotate(TILT); g.translate(0, -CY);
      for (const i of others) { const here = arrived.has(i); ring(radius(i), 0, TAU, here ? 2.2 : 1.2, here ? rgb(GOLD) : 'rgb(170,186,250)', here ? .8 : .24); if (here) ring(radius(i), 0, TAU, 8, rgb(HUES[i % HUES.length]), .12); }
      ring(250, 0, TAU, 1.4, 'rgb(170,186,250)', T < 0 && !reduced ? .3 + .1 * Math.sin(now / 520) : .3);
      if (run > 0) { ring(250, HOME - run, HOME + run, 12, rgb(hue), .16); ring(250, HOME - run, HOME + run, 3, rgb(GOLD), .95); ring(250, HOME - run, HOME + run, 1.2, 'rgb(255,242,212)', .8); g.strokeStyle = rgb(GOLD, .8); g.lineWidth = 1.4; g.beginPath(); for (let m = 0; m < 60; m++) { const a = HOME - Math.PI + m / 60 * TAU; if (Math.abs(a - HOME) > run) continue; const w = m % 5 ? 6 : 13; g.moveTo(Math.cos(a) * 250, CY + Math.sin(a) * 250 * OPEN); g.lineTo(Math.cos(a) * (250 + w), CY + Math.sin(a) * (250 + w) * OPEN); } g.stroke(); }
      g.restore();
      // солнце в середине и планеты пришедших
      g.save(); g.globalCompositeOperation = 'lighter'; glow(0, CY, 120, .5, k.EMBER); glow(0, CY, 30, .9, k.WHITE); g.restore();
      for (const i of others) if (arrived.has(i)) planet(orbit(radius(i), HOME + 1 + (i * .618 % 1) * 4.2 + .1 * Math.sin(t * .4 + i)), 10 + i % 3 * 2, HUES[i % HUES.length], 1);
      // обсерватория: купол с щелью и труба телескопа к своей планете
      const dx = ME.x - SCOPE.x, dy = ME.y - SCOPE.y, a = Math.atan2(dy, dx);
      if (T >= 0 && !reduced) { const q = ease((T - RAY) / (LIT - RAY)), fade = 1 - ease((T - 1500) / 900); if (q > 0 && fade > 0) { g.save(); g.globalCompositeOperation = 'lighter'; for (const [w, o] of [[16, .12], [6, .34], [2, .95]]) { g.strokeStyle = rgb(hue.map(v => mix(v, 255, .4)), o * fade); g.lineWidth = w; g.beginPath(); g.moveTo(SCOPE.x + Math.cos(a) * 62, SCOPE.y + Math.sin(a) * 62); g.lineTo(mix(SCOPE.x, ME.x, q), mix(SCOPE.y, ME.y, q)); g.stroke(); } g.restore(); } }
      g.save(); g.translate(SCOPE.x, SCOPE.y); g.fillStyle = '#050818'; g.strokeStyle = 'rgba(170,190,255,.5)'; g.lineWidth = 1.8;
      g.save(); g.rotate(a); g.beginPath(); g.rect(-10, -9, 48, 18); g.rect(38, -12, 26, 24); g.fill(); g.stroke(); g.restore();
      g.beginPath(); g.moveTo(-56, 52); g.lineTo(-56, 14); g.arc(0, 14, 56, Math.PI, 0); g.lineTo(56, 52); g.closePath(); g.fill(); g.stroke();
      g.strokeStyle = 'rgba(170,190,255,.28)'; g.beginPath(); g.moveTo(-60, 15); g.lineTo(60, 15); g.stroke();
      g.save(); g.globalCompositeOperation = 'lighter'; glow(0, 38, 46, .6, k.EMBER); g.restore(); g.fillStyle = '#ffd890'; g.beginPath(); g.moveTo(-6, 50); g.lineTo(-6, 36); g.arc(0, 36, 6, Math.PI, 0); g.lineTo(6, 50); g.fill(); g.restore();
      // своя планета
      const hit = T < 0 ? 0 : Math.exp(-Math.pow((T - LIT - 120) / 200, 2)); planet(ME, 27 * (1 + (reduced ? 0 : .2 * hit)), hue, T < 0 ? .16 : on);
      g.strokeStyle = on > 0 ? rgb(hue.map(v => mix(v, 255, .6)), .5 + .4 * on) : 'rgba(180,196,255,.4)'; g.lineWidth = 2.6; g.beginPath(); g.ellipse(ME.x, ME.y, 44, 11, -.35, -.45, Math.PI + .45); g.stroke();
      if (hit > .01 && !reduced) { g.save(); g.globalCompositeOperation = 'lighter'; glow(ME.x, ME.y, 210, .8 * hit); g.restore(); }
      if (T >= LIT && !burst) { burst = true; sparks.burst(ME.x, ME.y, 30, {speed: 260, up: 10}); } if (T < 0) burst = false;
      if (T >= LIT && !reduced) { const q = (T - LIT) / 900; if (q < 1) { g.strokeStyle = rgb(hue.map(v => mix(v, 255, .5)), .7 * (1 - q)); g.lineWidth = 2.4; g.beginPath(); g.arc(ME.x, ME.y, 27 + out(q) * 90, 0, TAU); g.stroke(); } }
      sparks.draw(now); if (T < 0) invite(ME.x, ME.y, now, 34, 84); g.restore();
    }
    void rng;
    return {
      lead: ['Коснитесь своей планеты', 'Ваша планета уже на кольце'], hold: 2300, anchor: () => pct(ME),
      hit(px, py) { const p = units(px, py); return Math.hypot(p.x - ME.x, p.y - ME.y) < 78; }, backdrop, draw,
      // как на телевизоре: механизм щёлкает, планета звенит, кольцо поёт
      sound(v) { const now = v.ctx.currentTime, lit = LIT / 1000; for (let q = 0; q < 4; q++) v.noise(now + q * .08, .03, .014, 'bandpass', 2300, 1700, .3, 5); v.boom(lit, .05); v.tlink(seat, .8, lit); [523, 784, 1047].forEach((n, q) => v.ping(n, now + lit + .14 + q * .16, .02, 1.8, .9)); }
    };
  };
})();
