/* Касание в ритуале сбора, заставка «Круг призыва» (static/ritual-touch.js берёт предмет по заставке).
   На планшете — свой стоячий камень над вырезанным в полу кругом. Руна на камне — та же, что на свитке и на телевизоре
   (RitualGeo.stoneRune), и чуть тлеет цветом места; доли круга уже пришедших горят их цветами (RitualGeo.stones).
   Касание: сквозь свод падает звезда и бьёт в камень, камень отрывается от пола, руна вспыхивает, и свет бежит к кругу
   и заполняет свою долю колец — как на телевизоре. Звук — тот же: камень шевелится, удар, крошка, «тлиньк».
   Фон — во весь экран: круглый зал под землёй, сверху в проломе свода ночное небо со звёздами, оттуда на круг падает лунный свет, у стен горят жаровни, по полу ползёт туман, сквозь свет падают листья; падающая звезда на миг раздувает свет и огонь. */
(function () {
  'use strict';
  (window.RitualTouch = window.RitualTouch || {}).circle = function (k) {
    const {g, seat, reduced, hue, HUES, TAU, clamp, ease, out, mix, rgb, frame, units, pct, arrived, glow, invite, shade, silhouette} = k;
    const Geo = window.RitualGeo, made = k.made();
    if (!made || !Geo) return null;
    const HIT = 650, RUN = 1150, FILL = 1420, FULL = 2150;
    const CY = 150, RX = 262, RY = 92, FOOT = 34;                 // круг на полу — эллипс; камень стоит за его дальним краем
    const parts = Geo.stones(made), rune = Geo.stoneRune(seat);
    const turn = -Math.PI / 2 - parts[seat].mid;                   // своя доля — у дальнего края, прямо под камнем
    const ring = (r, a) => ({x: Math.cos(a + turn) * RX * r, y: CY + Math.sin(a + turn) * RY * r});
    const crumbs = k.sparksOf(), mist = Array.from({length: 7}, (_, i) => ({x: (i - 3) * 70, p: i * 1.7}));
    const STONE = [[-54, 0], [-60, -64], [-56, -132], [-40, -184], [-12, -206], [22, -200], [46, -168], [58, -104], [56, 0]];

    function stonePath(lift) {
      g.beginPath();
      const pts = STONE.map(([x, y]) => [x, FOOT + y - lift]);
      g.moveTo(pts[0][0], pts[0][1]);
      for (let i = 1; i < pts.length - 1; i++) { const [x, y] = pts[i], [nx, ny] = pts[i + 1]; g.quadraticCurveTo(x, y, (x + nx) / 2, (y + ny) / 2); }
      g.lineTo(pts[pts.length - 1][0], pts[pts.length - 1][1]);
      g.quadraticCurveTo(0, FOOT - lift + 8, pts[0][0], pts[0][1]);
      g.closePath();
    }
    function arc(r, a0, a1, width, color, alpha) {
      g.strokeStyle = color; g.globalAlpha = alpha; g.lineWidth = width; g.beginPath();
      const n = Math.max(2, Math.ceil(Math.abs(a1 - a0) / .04));
      for (let i = 0; i <= n; i++) { const p = ring(r, mix(a0, a1, i / n)); if (i) g.lineTo(p.x, p.y); else g.moveTo(p.x, p.y); }
      g.stroke(); g.globalAlpha = 1;
    }
    function runeStrokes(cx, cy, s) {
      g.beginPath();
      for (const line of rune) line.forEach(([x, y], i) => { if (i) g.lineTo(cx + x * s, cy + y * s); else g.moveTo(cx + x * s, cy + y * s); });
    }

    // фон во весь экран: пролом свода с небом, лунный свет на круг, пол зала, туман, жаровни, листья
    const Bk = k.back, bk = k.bg, skyStars = Bk.stars(61 + seat, 70), floorFog = Bk.mist(62, 9), FOG = Bk.haze([150, 196, 204], .24);
    const LEAVES = Bk.motes(63, 14, {move: 'fall', speed: .035, sway: .05, size: 2, color: [150, 176, 160], alpha: .4});
    const HOLE = Array.from({length: 26}, (_, i) => { const r = k.rng(640 + i); return .8 + r() * .28; });
    const farEdge = u => { const q = u / (RX * 2.6); return CY - RY * 2.3 * Math.sqrt(Math.max(0, 1 - q * q)); };
    function backdrop(now, T) {
      const {w, h} = Bk.size(), f = frame();
      const fall = T < 0 ? 0 : reduced ? ease(T / 500) * (1 - ease((T - 900) / 1600)) : ease((T - HIT + 260) / 260) * (1 - ease((T - HIT) / 2000));
      Bk.fill([[0, '#03050a'], [.45, '#081019'], [.78, '#0d1921'], [1, '#081015']]);
      const hx = f.x, rx = Math.max(w * .3, 250 * f.s), ry = Math.max(h * .13, 110 * f.s);
      const hole = () => { bk.beginPath(); HOLE.forEach((q, i) => { const a = i / HOLE.length * TAU, x = hx + Math.cos(a) * rx * q, y = Math.sin(a) * ry * q; i ? bk.lineTo(x, y) : bk.moveTo(x, y); }); bk.closePath(); };
      bk.save(); hole(); bk.clip();
      const sky = bk.createLinearGradient(0, 0, 0, ry); sky.addColorStop(0, '#050d20'); sky.addColorStop(1, '#0f2a42');
      bk.fillStyle = sky; bk.fillRect(0, 0, w, ry * 1.4); skyStars(now, 0, ry * 1.1, 1);
      bk.restore();
      bk.strokeStyle = 'rgba(150,196,206,.07)'; bk.lineWidth = 6; hole(); bk.stroke();
      bk.strokeStyle = 'rgba(150,196,206,.1)'; bk.lineWidth = 1; hole(); bk.stroke();
      const ring = Bk.at(0, CY);
      Bk.beam(hx, ry * .5, rx * 1.1, ring.x, ring.y, RX * 2.3 * f.s, [160, 206, 214], .13 + .2 * fall);
      Bk.ridge(Bk.across(farEdge), 'rgba(10,20,27,.85)', 'rgba(150,200,210,.08)');
      floorFog(now, ring.y - 10 * f.s, 150 * f.s, FOG, .8 + .4 * fall);
      for (const side of [-1, 1]) {
        const p = Bk.at(side * (RX + 50), CY - RY - 12), s = 16 * f.s;
        bk.strokeStyle = '#05080c'; bk.lineWidth = Math.max(1.5, 3 * f.s); bk.beginPath(); bk.moveTo(p.x - s, p.y + s * 3.4); bk.lineTo(p.x, p.y); bk.lineTo(p.x + s, p.y + s * 3.4); bk.stroke();
        bk.fillStyle = '#05080c'; bk.beginPath(); bk.ellipse(p.x, p.y, s * 1.2, s * .45, 0, 0, Math.PI); bk.fill();
        Bk.candle(p.x, p.y, s * 1.6, now, side + 3, fall * .6, false);
      }
      LEAVES(now, 0, ring.y + 60 * f.s);
    }

    function draw(now, T) {
      const f = frame();
      g.save(); g.translate(f.x, f.y); g.scale(f.s, f.s); g.lineCap = 'round'; g.lineJoin = 'round';
      shade(0, 40, 380, .72, .85);
      // вырезанный круг: два кольца мелом; доли пришедших горят их цветами
      const chalk = 'rgb(214,246,246)';
      arc(1, 0, TAU, 2, chalk, .2); arc(.86, 0, TAU, 1.6, chalk, .14);
      for (let i = 0; i < 24; i++) { const a = i / 24 * TAU, p = ring(.93, a); g.fillStyle = 'rgba(214,246,246,.16)'; g.beginPath(); g.arc(p.x, p.y, 1.6, 0, TAU); g.fill(); }
      parts.forEach((part, i) => {
        if (i === seat || !arrived.has(i)) return;
        const c = HUES[i % HUES.length];
        g.save(); g.globalCompositeOperation = 'lighter';
        arc(.93, part.from, part.to, 10, rgb(c), .2); arc(1, part.from, part.to, 2.4, rgb(c.map(v => mix(v, 255, .3))), .8); arc(.86, part.from, part.to, 2, rgb(c.map(v => mix(v, 255, .3))), .6);
        g.restore();
      });
      const me = parts[seat];
      if (T < 0) arc(.93, me.from, me.to, 3, rgb(hue.map(v => mix(v, 255, .3))), reduced ? .35 : .22 + .16 * Math.sin(now / 520));
      // своя доля: свет сбегает от камня к кругу и заполняет её в обе стороны
      if (T >= 0) {
        const run = reduced ? 1 : ease((T - RUN) / (FILL - RUN)), fill = reduced ? ease(T / 600) : ease((T - FILL) / (FULL - FILL));
        const top = ring(1, me.mid);
        g.save(); g.globalCompositeOperation = 'lighter';
        if (run > 0 && run < 1 && !reduced) { const y = mix(FOOT, top.y, run); glow(0, y, 34, .9); glow(0, y, 12, 1, k.WHITE); }
        if (fill > 0) {
          const a0 = mix(me.mid, me.from, fill), a1 = mix(me.mid, me.to, fill), c = rgb(hue.map(v => mix(v, 255, .35)));
          arc(.93, a0, a1, 14, rgb(hue), .25); arc(1, a0, a1, 2.6, c, .95); arc(.86, a0, a1, 2.2, c, .8);
          if (!reduced && fill < 1) for (const a of [a0, a1]) { const p = ring(.93, a); glow(p.x, p.y, 26, .8); }
        }
        g.restore();
      }
      // дымка по полу
      g.save(); g.globalCompositeOperation = 'lighter';
      for (const m of mist) { const x = m.x + (reduced ? 0 : Math.sin(now / 3100 + m.p) * 26); glow(x, CY + 10 + Math.sin(m.p) * 30, 120, .06, k.tinted([150, 170, 210])); }
      g.restore();
      // камень: до касания иногда вздрагивает, после удара отрывается от пола
      const lift = T < 0 ? 0 : reduced ? 10 : 14 * ease((T - HIT) / 460) + (T > HIT && T < HIT + 160 ? Math.sin((T - HIT) / 160 * Math.PI) * 3 : 0);
      const stir = T < 0 && !reduced ? Math.max(0, Math.sin(now / 900) - .96) * 1.4 * Math.sin(now / 40) : 0;
      g.save(); g.translate(0, FOOT); g.rotate(stir * .02); g.translate(0, -FOOT);
      if (lift > 1) shade(0, FOOT + 4, 70, .55 * Math.min(1, lift / 10), .25);
      silhouette(() => stonePath(lift), '#070810', 'rgba(170,190,230,.34)', 2.4);
      // руна: тлеет цветом места, от удара — вспыхивает
      const cy = FOOT - 104 - lift, burn = T < 0 ? 0 : reduced ? 1 : ease((T - HIT) / 260);
      const dim = T < 0 ? (reduced ? .42 : .3 + .16 * Math.sin(now / 520)) : mix(.3, 1, burn);
      g.save(); g.globalCompositeOperation = 'lighter';
      if (burn > 0) glow(0, cy, 70 + 60 * (1 - ease((T - HIT - 200) / 900)) * (reduced ? 0 : 1), .65 * burn);
      g.strokeStyle = rgb(hue, dim * .5); g.lineWidth = 11; runeStrokes(0, cy, 5); g.stroke();
      g.strokeStyle = rgb(hue.map(v => mix(v, 255, .35 + .4 * burn)), dim); g.lineWidth = 4.2; runeStrokes(0, cy, 5); g.stroke();
      if (burn > 0) { g.strokeStyle = `rgba(255,252,240,${.8 * burn})`; g.lineWidth = 1.6; runeStrokes(0, cy, 5); g.stroke(); }
      g.restore();
      g.restore();
      if (T < 0) invite(0, cy, now, 30, 80);
      // звезда падает сквозь свод и бьёт в камень
      if (T >= 0 && T < HIT + 120 && !reduced) {
        const q = clamp(T / HIT), e = q * q, hx = mix(70, 0, e), hy = mix(-470, FOOT - 200, e);
        g.save(); g.globalCompositeOperation = 'lighter';
        const l = g.createLinearGradient(hx, hy, hx + 30, hy - 160);
        l.addColorStop(0, `rgba(255,250,236,${.9 * (1 - clamp((T - HIT) / 120))})`); l.addColorStop(1, rgb(hue, 0));
        g.strokeStyle = l; g.lineWidth = 3; g.beginPath(); g.moveTo(hx, hy); g.lineTo(hx + 30 * Math.min(1, q * 3), hy - 160 * Math.min(1, q * 3)); g.stroke();
        glow(hx, hy, 34, .9); glow(hx, hy, 12, 1, k.WHITE);
        g.restore();
      }
      if (T >= HIT && !crumbs.fired) {
        crumbs.fired = true;
        crumbs.burst(0, FOOT - 200, 26, {speed: 260, life: 800, up: 20, tint: hue});
        for (let i = 0; i < 14; i++) crumbs.burst(-50 + i * 7.5, FOOT, 1, {speed: 90, life: 600, up: -50, size: 1.4, dir: Math.PI / 2, spread: 2, tint: [140, 150, 180]});
      }
      g.save(); g.globalCompositeOperation = 'lighter';
      if (T >= HIT && T < HIT + 500 && !reduced) glow(0, FOOT - 190, 160, .7 * (1 - (T - HIT) / 500), k.WHITE);
      g.restore();
      crumbs.draw(now);
      g.restore();
    }

    return {
      lead: ['Коснитесь своего камня', 'Ваша руна зажглась'],
      hold: 2300,
      anchor: () => pct({x: 0, y: FOOT - 104}),
      hit(px, py) { const p = units(px, py); return Math.abs(p.x) < 64 && p.y > FOOT - 210 && p.y < FOOT + 10; },
      backdrop,
      draw,
      // как на телевизоре: камень шевелится, падает звезда, удар и крошка, руна звенит; потом звенят кольца
      sound(v) {
        const now = v.ctx.currentTime, hit = HIT / 1000;
        v.noise(now, .7, .05, 'lowpass', 90, 260, .3);
        v.noise(now, hit + .05, .02, 'bandpass', 5200, 1100, .5, 1.3);
        v.boom(hit, .13);
        v.noise(now + hit, .7, .07, 'lowpass', 900, 160, .35);
        for (let i = 0; i < 5; i++) v.noise(now + hit + .12 + i * .09, .05, .02, 'bandpass', 2300 + (i % 3) * 700, 1600, .25, 3);
        v.tlink(seat, .95, hit + .04);
        const fill = FILL / 1000;
        v.noise(now + fill, .9, .016, 'bandpass', 1400, 4600, .5, 1.5);
        for (let i = 1; i <= 3; i++) v.tlink(seat + i * 2, .16, fill + i * .17, 1);
      }
    };
  };
})();
