/* Касание в ритуале сбора, заставка «Храм в песках» (static/ritual-touch.js берёт предмет по заставке).
   На планшете — свой обелиск посреди ночной пустыни: на тёмном камне столбик древних знаков, наверху остриё. Дальше стоят
   обелиски остальных, у пришедших горят. Касание: у подножия вспыхивает свет, бежит по знакам снизу вверх, и загорается остриё.
   Фон — во весь экран: дюны, Млечный Путь столбом, полоса зари у земли и позёмка из светлых песчинок. */
(function () {
  'use strict';
  (window.RitualTouch = window.RitualTouch || {}).sands = function (k) {
    const {g, seat, count, reduced, hue, HUES, TAU, clamp, ease, out, mix, rgb, frame, units, pct, arrived, glow, invite, rng} = k;
    const START = 160, CLIMB = 1050, TOP = START + CLIMB, FOOT = 236, H = 430, W = 47, TIP = {x: 0, y: FOOT - H - 14}, sparks = k.sparksOf(); let burst = false;
    const others = Array.from({length: count}, (_, i) => i).filter(i => i !== seat), rest = others.map((i, q) => { const left = q % 2 === 0, row = q >> 1; return {i, x: (left ? -1 : 1) * (244 - row * 42), y: 208 - row * 15, h: 196 - row * 36, w: 17 - row * 2.6}; }).reverse();
    const rand = rng(77 + seat * 13), glyphs = Array.from({length: 7}, () => Math.floor(rand() * 6));

    const Bk = k.back, bk = k.bg, skyStars = Bk.stars(121 + seat, 170), milky = rng(122), way = Array.from({length: 320}, () => ({q: milky(), d: milky() + milky() + milky() - 1.5, a: .2 + milky() * .5, r: .4 + milky() * .9})), haze = Bk.haze([255, 176, 140], .3), low = Bk.mist(123, 7);
    const far = Bk.profile([[-330, 178], [-140, 160], [60, 176], [330, 152]], 20, 3), mid = Bk.profile([[-330, 222], [-120, 214], [90, 204], [330, 226]], 20, 6), front = Bk.profile([[-330, 268], [-100, 250], [140, 262], [330, 244]], 24, 9), grains = Array.from({length: 46}, (_, i) => { const r = rng(900 + i); return {x: r(), y: r(), v: .05 + r() * .07, w: 8 + r() * 26}; });
    function backdrop(now, T) {
      const {w, h} = Bk.size(), f = frame(), u = f.s, big = Math.max(w, h), y = f.y + 180 * u, t = reduced ? 0 : now / 1000, lift = T < 0 ? 0 : ease((T - TOP) / 300) * (1 - ease((T - TOP - 900) / 1800));
      Bk.fill([[0, '#050a22'], [.48, '#172659'], [.8, '#604888'], [1, '#e0947c']], 0, y);
      bk.save(); bk.globalCompositeOperation = 'lighter'; for (let i = 0; i < 6; i++) Bk.spot(Bk.haze(i % 2 ? [150, 110, 190] : [90, 104, 214], 1), w * .5 + (i - 2.5) * w * .05, y * (i / 6 + .06), big * .2, .2); Bk.spot(Bk.haze(hue, 1), f.x, f.y + TIP.y * u, big * .5, .3 * lift); bk.restore();
      skyStars(now, 0, y, 1); for (const s of way) { bk.fillStyle = `rgba(226,230,255,${s.a})`; bk.beginPath(); bk.arc(w * .5 + (s.q - .5) * w * .22 + s.d * w * .12, s.q * y, s.r, 0, TAU); bk.fill(); }
      Bk.ridge(Bk.across(far), '#5a3f74', 'rgba(255,196,160,.5)'); low(now, y - 10 * u, 70 * u, haze, .7); Bk.ridge(Bk.across(mid), '#33234f', 'rgba(230,176,170,.4)'); Bk.ridge(Bk.across(front), '#170f2e', 'rgba(220,170,190,.4)');
      bk.save(); bk.globalCompositeOperation = 'lighter'; for (const s of grains) { const x = ((s.x + t * s.v) % 1.1 - .05) * w; bk.fillStyle = 'rgba(255,214,160,.26)'; bk.fillRect(x, y + s.y * (h - y) * .7, s.w * u, 1.3); } bk.restore();
    }

    function glyph(kind, y, z) {
      g.beginPath();
      if (kind === 0) g.arc(0, y, z * .62, 0, TAU);
      else if (kind === 1) { g.moveTo(-z, y + z * .4); g.lineTo(0, y - z * .6); g.lineTo(z, y + z * .4); }
      else if (kind === 2) { g.moveTo(-z, y - z * .55); g.lineTo(z, y - z * .55); g.moveTo(0, y - z * .55); g.lineTo(0, y + z * .75); }
      else if (kind === 3) { g.moveTo(-z, y); g.quadraticCurveTo(-z * .5, y - z, 0, y); g.quadraticCurveTo(z * .5, y + z, z, y); }
      else if (kind === 4) { g.moveTo(-z, y); g.quadraticCurveTo(0, y - z * 1.1, z, y); g.quadraticCurveTo(0, y + z * 1.1, -z, y); g.moveTo(z * .26, y); g.arc(0, y, z * .26, 0, TAU); }
      else { for (const d of [-.5, 0, .5]) { g.moveTo(-z * .8, y + d * z); g.lineTo(z * .8, y + d * z); } }
      g.stroke();
    }
    const body = (x, y, h, w) => { g.beginPath(); g.moveTo(x - w, y); g.lineTo(x - w * .64, y - h + w * 1.3); g.lineTo(x, y - h - w * .3); g.lineTo(x + w * .64, y - h + w * 1.3); g.lineTo(x + w, y); g.closePath(); };
    function draw(now, T) {
      const f = frame(), run = T < 0 ? 0 : reduced ? 1 : ease((T - START) / CLIMB), on = T < 0 ? 0 : reduced ? 1 : ease((T - TOP) / 180), hit = T < 0 || reduced ? 0 : Math.exp(-Math.pow((T - TOP - 130) / 240, 2)), lights = hue.map(v => mix(v, 255, .55));
      g.save(); g.translate(f.x, f.y); g.scale(f.s, f.s); g.lineCap = g.lineJoin = 'round';
      // дальние обелиски
      for (const s of rest) { const here = arrived.has(s.i), col = HUES[s.i % HUES.length]; if (here) { g.save(); g.globalCompositeOperation = 'lighter'; glow(s.x, s.y - s.h, 74, .85, k.tinted(col)); glow(s.x, s.y - s.h * .5, s.h * .6, .22, k.tinted(col)); g.restore(); } body(s.x, s.y, s.h, s.w); g.fillStyle = '#150e2c'; g.fill(); g.strokeStyle = here ? rgb(col.map(v => mix(v, 255, .5)), .8) : 'rgba(210,196,250,.36)'; g.lineWidth = 1.5; g.stroke(); g.strokeStyle = here ? rgb(col.map(v => mix(v, 255, .6))) : 'rgba(210,196,250,.2)'; g.lineWidth = 2; for (let q = 0; q < 5; q++) { const y = s.y - s.h * (.1 + q * .16); g.beginPath(); g.moveTo(s.x - s.w * .4, y); g.lineTo(s.x + s.w * .4, y - (q % 2) * 5); g.stroke(); } if (here) { g.save(); g.globalCompositeOperation = 'lighter'; glow(s.x, s.y - s.h, 13, 1, k.WHITE); g.restore(); } }
      // свет на песке у подножия и сам камень
      g.save(); g.globalCompositeOperation = 'lighter'; g.save(); g.translate(0, FOOT + 4); g.scale(1, .2); glow(0, 0, 240, T < 0 ? .16 : .3 + .5 * run); g.restore(); if (on > 0) glow(0, FOOT - H / 2, 330, .16 * on); g.restore();
      const l = g.createLinearGradient(-W, 0, W, 0); l.addColorStop(0, '#120c28'); l.addColorStop(.62, '#2a1f48'); l.addColorStop(1, '#453362'); body(0, FOOT, H, W); g.fillStyle = l; g.fill(); g.strokeStyle = `rgba(222,206,255,.62)`; g.lineWidth = 2.2; g.stroke();
      g.strokeStyle = 'rgba(222,206,255,.22)'; g.lineWidth = 1.4; g.beginPath(); g.moveTo(-W * .64, FOOT - H + W * 1.3); g.lineTo(W * .64, FOOT - H + W * 1.3); g.stroke();
      glyphs.forEach((kind, i) => { const v = (i + .55) / glyphs.length, y = mix(FOOT - 14, FOOT - H + W * 1.75, v), z = W * mix(.5, .36, v), lit = clamp((run * 1.16 - v) * 7); g.strokeStyle = 'rgba(214,196,250,.34)'; if (T < 0 && i === 0) g.strokeStyle = rgb(lights, reduced ? .6 : .45 + .3 * Math.sin(now / 460)); g.lineWidth = 3.4; glyph(kind, y, z); if (lit > 0) { g.save(); g.globalCompositeOperation = 'lighter'; glow(0, y, 62, .6 * lit); g.strokeStyle = rgb(hue, .5 * lit); g.lineWidth = 9; glyph(kind, y, z); g.restore(); g.strokeStyle = rgb(hue.map(q => mix(q, 255, .75)), lit); g.lineWidth = 3.8; glyph(kind, y, z); } });
      if (!reduced && run > 0 && run < 1) { g.save(); g.globalCompositeOperation = 'lighter'; const y = mix(FOOT - 10, TIP.y, run); glow(0, y, 56, .9); glow(0, y, 16, 1, k.WHITE); g.restore(); }
      // остриё: звезда с лучами
      if (on > 0) { g.save(); g.globalCompositeOperation = 'lighter'; glow(TIP.x, TIP.y + 12, 130 + 160 * hit, .85 * on); glow(TIP.x, TIP.y + 12, 26 + 16 * hit, on, k.WHITE); g.strokeStyle = rgb(lights, .8 * on); g.lineWidth = 2; const r = 60 + 90 * hit; g.beginPath(); g.moveTo(-r, TIP.y + 12); g.lineTo(r, TIP.y + 12); g.moveTo(0, TIP.y + 12 - r * .8); g.lineTo(0, TIP.y + 12 + r * .8); g.stroke(); g.restore(); }
      if (T < 0) burst = false; else if (T >= TOP && !burst) { burst = true; sparks.burst(TIP.x, TIP.y + 12, 36, {speed: 260, up: -30}); }
      sparks.draw(now); if (T < 0) { const y = mix(FOOT - 14, FOOT - H + W * 1.75, .5); invite(0, y, now, 40, 104); } g.restore();
    }
    return {
      lead: ['Коснитесь своего обелиска', 'Ваш обелиск горит'], hold: 2600, anchor: () => pct({x: 0, y: 40}),
      hit(px, py) { const p = units(px, py); return Math.abs(p.x) < 96 && p.y > TIP.y - 20 && p.y < FOOT + 20; }, backdrop, draw,
      // как на телевизоре: песок, знаки поют один за другим, остриё звенит
      sound(v) { const now = v.ctx.currentTime, top = TOP / 1000; v.noise(now, .3, .026, 'bandpass', 2600, 1500, .25, 1.2); [147, 165, 196, 220, 247, 294, 330].forEach((n, q) => v.ping(n * 2, now + START / 1000 + CLIMB / 1000 * (q + .5) / 7.4, .018 + q * .002, .9, .8)); v.boom(top, .09); v.ping(880, now + top, .04, 2.2, .9); v.tlink(seat, .7, top + .06); }
    };
  };
})();
