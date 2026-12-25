/* Касание в ритуале сбора, заставка «Часовая башня» (static/ritual-touch.js берёт предмет по заставке).
   На планшете — тот же огромный циферблат, видимый изнутри башни: за стеклом ночной город. Лампы по ободу — игроки, свои
   уже горят их цветами. Касание своей лампы: стрелка с разгоном доходит до неё, удар, лампа вспыхивает, луч ложится к середине.
   Фон — во весь экран: тёмный механизм башни, медленные шестерни и свет окна на полу. */
(function () {
  'use strict';
  (window.RitualTouch = window.RitualTouch || {}).clock = function (k) {
    const {g, seat, count, reduced, hue, HUES, TAU, ease, out, mix, rgb, frame, units, pct, arrived, glow, invite, rng} = k;
    const HIT = 620, R = 216, CY = -20, INK = '#070a1c', angleOf = i => -Math.PI / 2 + (i + .5) / count * TAU, spot = i => ({x: Math.cos(angleOf(i)) * R, y: CY + Math.sin(angleOf(i)) * R});
    const ME = spot(seat), sparks = k.sparksOf(), r0 = rng(14), town = Array.from({length: 9}, (_, i) => ({x: -230 + i * 54, w: 40 + r0() * 26, h: 40 + r0() * 62, tower: i === 2 || i === 6, lit: r0() < .7, q: r0()})); let burst = false;

    const Bk = k.back, bk = k.bg, DUST = Bk.motes(91, 30, {speed: .05, size: 1.8, color: [200, 216, 255], alpha: .5, glow: 6, twinkle: .4});
    function cog(x, y, r, teeth, a, fill, rim) {
      bk.save(); bk.translate(x, y); bk.rotate(a); bk.beginPath();
      for (let i = 0; i < teeth; i++) { const s = TAU / teeth, b = i * s; for (const [q, d] of [[0, r], [s * .3, r], [s * .38, r * 1.09], [s * .8, r * 1.09]]) bk.lineTo(Math.cos(b + q) * d, Math.sin(b + q) * d); }
      bk.closePath(); bk.moveTo(r * .62, 0); bk.arc(0, 0, r * .62, 0, TAU, true); bk.fillStyle = fill; bk.fill('evenodd'); bk.strokeStyle = rim; bk.lineWidth = 1.3; bk.stroke();
      bk.strokeStyle = fill; bk.lineWidth = r * .12; for (let i = 0; i < 3; i++) { bk.rotate(Math.PI / 3); bk.beginPath(); bk.moveTo(-r * .66, 0); bk.lineTo(r * .66, 0); bk.stroke(); } bk.fillStyle = fill; bk.beginPath(); bk.arc(0, 0, r * .2, 0, TAU); bk.fill(); bk.restore();
    }
    function backdrop(now, T) {
      const {w, h} = Bk.size(), f = frame(), u = f.s, t = reduced ? 0 : now / 1000, push = T < 0 || reduced ? 0 : 1.1 * ease(T / HIT), big = Math.max(w, h), floor = f.y + 252 * u;
      Bk.fill([[0, '#04050f'], [.7, '#0b1130'], [1, '#080b20']]);
      bk.save(); bk.globalCompositeOperation = 'lighter'; Bk.spot(Bk.haze([110, 140, 250], 1), f.x, f.y + CY * u, big * .62, .34); bk.restore();
      cog(f.x - 330 * u, f.y - 190 * u, 150 * u, 18, t * .06 + push, '#111842', 'rgba(150,176,255,.16)'); cog(f.x + 350 * u, f.y + 60 * u, 176 * u, 20, -t * .05 - push * .9, '#111842', 'rgba(150,176,255,.16)');
      cog(f.x - 350 * u, f.y + 130 * u, 168 * u, 20, -t * .055 - push, INK, 'rgba(150,176,255,.2)'); cog(f.x + 300 * u, f.y - 250 * u, 130 * u, 16, t * .07 + push, INK, 'rgba(150,176,255,.2)');
      // свет циферблата на полу
      bk.fillStyle = '#05071a'; bk.fillRect(0, floor, w, h - floor); bk.save(); bk.globalCompositeOperation = 'lighter'; Bk.spot(Bk.haze([130, 160, 255], 1), f.x, floor + 40 * u, 420 * u, .5, .2); bk.restore(); bk.fillStyle = 'rgba(150,176,255,.22)'; bk.fillRect(0, floor, w, 1.4); DUST(now, 0, h);
    }

    function draw(now, T) {
      const f = frame(), t = reduced ? 0 : now / 1000, go = T < 0 ? 0 : reduced ? 1 : Math.pow(ease(T / HIT), 1.6), on = T < 0 ? 0 : reduced ? 1 : ease((T - HIT) / 160), hit = T < 0 || reduced ? 0 : Math.exp(-Math.max(0, T - HIT) / 260) * (T > HIT ? 1 : 0);
      g.save(); g.translate(f.x + (reduced ? 0 : Math.sin(now / 22) * 3 * hit), f.y); g.scale(f.s, f.s); g.lineCap = 'round'; g.lineJoin = 'round';
      // за стеклом: ночь, луна, крыши
      g.save(); g.beginPath(); g.arc(0, CY, R, 0, TAU); g.clip(); const sky = g.createLinearGradient(0, CY - R, 0, CY + R); sky.addColorStop(0, '#33479c'); sky.addColorStop(.6, '#7288da'); sky.addColorStop(1, '#b8c4f6'); g.fillStyle = sky; g.fillRect(-R, CY - R, R * 2, R * 2);
      g.save(); g.globalCompositeOperation = 'lighter'; glow(-62, CY - 96, 110, .5, k.tinted([200, 214, 255])); g.restore(); g.fillStyle = '#e8edff'; g.beginPath(); g.arc(-62, CY - 96, 30, 0, TAU); g.fill();
      g.fillStyle = '#22306c'; for (const b of town) { const y = CY + R - 20 - b.h, w = b.tower ? 26 : b.w; g.beginPath(); g.rect(b.x, y, w, 200); g.moveTo(b.x - 6, y + 1); g.lineTo(b.x + w / 2, y - (b.tower ? 66 : 26)); g.lineTo(b.x + w + 6, y + 1); g.fill(); } g.fillStyle = '#ffd98c'; for (const b of town) if (b.lit) g.fillRect(b.x + 8 + b.q * 8, CY + R - 4 - b.h * .7, 5, 7);
      const d = g.createRadialGradient(0, CY, 20, 0, CY, R); d.addColorStop(0, 'rgba(8,12,44,.42)'); d.addColorStop(1, 'rgba(8,12,44,.06)'); g.fillStyle = d; g.fillRect(-R, CY - R, R * 2, R * 2); g.restore();
      // обод, деления, цифры с обратной стороны
      g.strokeStyle = INK; g.lineWidth = 22; g.beginPath(); g.arc(0, CY, R + 2, 0, TAU); g.stroke(); g.lineWidth = 5; g.beginPath(); g.arc(0, CY, R - 56, 0, TAU); g.stroke(); g.strokeStyle = 'rgba(170,192,255,.5)'; g.lineWidth = 1.6; g.beginPath(); g.arc(0, CY, R + 13, 0, TAU); g.stroke();
      g.strokeStyle = g.fillStyle = INK; for (let i = 0; i < 60; i++) { const a = i / 60 * TAU; g.lineWidth = i % 5 ? 1.6 : 4; g.beginPath(); g.moveTo(Math.cos(a) * (R - 18), CY + Math.sin(a) * (R - 18)); g.lineTo(Math.cos(a) * (R - 10), CY + Math.sin(a) * (R - 10)); g.stroke(); }
      g.font = '700 30px Georgia, serif'; g.textAlign = 'center'; g.textBaseline = 'middle'; ['XII', 'I', 'II', 'III', 'IV', 'V', 'VI', 'VII', 'VIII', 'IX', 'X', 'XI'].forEach((s, i) => { const a = -i / 12 * TAU - Math.PI / 2; g.save(); g.translate(Math.cos(a) * (R - 38), CY + Math.sin(a) * (R - 38)); g.rotate(a + Math.PI / 2); g.scale(-1, 1); g.fillText(s, 0, 1); g.restore(); });
      // лампы: чужие зажжённые, своя
      for (let i = 0; i < count; i++) {
        const p = spot(i), mine = i === seat, level = mine ? on : arrived.has(i) ? .85 : 0, col = mine ? hue : HUES[i % HUES.length], r = mine ? 21 : 12;
        if (level > 0) { const a = angleOf(i), l = g.createLinearGradient(p.x, p.y, 0, CY); l.addColorStop(0, rgb(col, .7 * level)); l.addColorStop(1, rgb(col, 0)); g.save(); g.globalCompositeOperation = 'lighter'; g.fillStyle = l; g.beginPath(); g.moveTo(p.x - Math.sin(a) * r * .7, p.y + Math.cos(a) * r * .7); g.lineTo(p.x + Math.sin(a) * r * .7, p.y - Math.cos(a) * r * .7); g.lineTo(0, CY); g.fill(); glow(p.x, p.y, r * (4.6 + (mine ? 5 * hit : 0)), .8 * level, k.tinted(col)); g.restore(); }
        g.fillStyle = INK; g.beginPath(); g.arc(p.x, p.y, r + 5, 0, TAU); g.fill(); g.strokeStyle = 'rgba(180,200,255,.6)'; g.lineWidth = 1.6; g.stroke(); g.fillStyle = level > 0 ? rgb(col.map(v => mix(v, 255, .45)), level) : mine ? rgb(hue, reduced ? .4 : .34 + .16 * Math.sin(now / 480)) : 'rgba(60,72,130,.6)'; g.beginPath(); g.arc(p.x, p.y, r, 0, TAU); g.fill(); if (level > 0) { g.fillStyle = `rgba(255,255,255,${.9 * level})`; g.beginPath(); g.arc(p.x, p.y, r * .4, 0, TAU); g.fill(); }
      }
      // стрелки: длинная спешит к своей лампе
      const me = angleOf(seat), from = me - 2.2 - TAU * .5, long = T < 0 ? me - 2.2 + .012 * Math.sin(t * 2) : mix(from + TAU * .5, me, go) + .05 * hit * Math.sin(T / 34);
      for (const [a, l, w] of [[me - 3.6 + go * .3, 104, 9], [long, 168, 7]]) { g.save(); g.translate(0, CY); g.rotate(a); g.fillStyle = '#050818'; g.strokeStyle = 'rgba(196,212,255,.75)'; g.lineWidth = 1.4; g.beginPath(); g.moveTo(-30, -w * .5); g.lineTo(l * .62, -w * .5); g.lineTo(l * .7, -w * 1.8); g.lineTo(l, 0); g.lineTo(l * .7, w * 1.8); g.lineTo(l * .62, w * .5); g.lineTo(-30, w * .5); g.closePath(); g.fill(); g.stroke(); g.restore(); }
      g.fillStyle = '#050818'; g.beginPath(); g.arc(0, CY, 13, 0, TAU); g.fill(); g.stroke();
      if (T < 0) burst = false; else if (T >= HIT && !burst) { burst = true; sparks.burst(ME.x, ME.y, 34, {speed: 280, up: 10}); }
      if (T >= HIT && !reduced) { const q = (T - HIT) / 1000; if (q < 1) for (const m of [1, .6]) { g.strokeStyle = rgb(hue.map(v => mix(v, 255, .5)), .7 * m * (1 - q)); g.lineWidth = 2.6; g.beginPath(); g.arc(ME.x, ME.y, 24 + out(q) * 130 * m, 0, TAU); g.stroke(); } }
      sparks.draw(now); if (T < 0) invite(ME.x, ME.y, now, 28, 72); g.restore();
    }
    return {
      lead: ['Коснитесь своей лампы', 'Ваш час пробил'], hold: 2300, anchor: () => pct(ME),
      hit(px, py) { const p = units(px, py); return Math.hypot(p.x - ME.x, p.y - ME.y) < 70; }, backdrop, draw,
      // как на телевизоре: механизм тикает, удар колокола
      sound(v) { const now = v.ctx.currentTime, hit = HIT / 1000; for (let q = 0; q < 6; q++) v.noise(now + hit * Math.sqrt(q / 6), .025, .02, 'bandpass', 2400 - q * 120, 1700, .3, 6); v.boom(hit, .1); for (const [n, a, d] of [[220, .06, 3], [440, .04, 2.4], [554, .024, 1.9], [659, .02, 1.6], [1109, .01, 1.1]]) v.ping(n, now + hit, a, d, .9); v.tlink(seat, .5, hit + .12); }
    };
  };
})();
