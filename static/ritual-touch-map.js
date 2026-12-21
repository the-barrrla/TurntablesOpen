/* Касание в ритуале сбора, заставка «Разорванная карта» (static/ritual-touch.js берёт предмет по заставке).
   На планшете — та же карта, что на телевизоре (RitualGeo.torn): обрывки по местам, разрывы между ними. Свой обрывок
   парит над столом в лунном свете, его край светится цветом места; чужие — пунктиром, а уже принесённые лежат с
   печатью. Касание: обрывок взлетает и шлёпается на стол, бумага теплеет от свечи, на неё ложится восковая печать
   цвета места — в стороне от знака, как на телевизоре. Звук — тот же: шорох листа, шлепок, «тлиньк».
   Фон — во весь экран: стол в тёмной комнате, из окна на него ложится косой лунный свет с тенью переплёта, по углам горят две свечи, вокруг одной кружит мотылёк, в лунном свете пыль; от касания свечи разгораются ярче. */
(function () {
  'use strict';
  (window.RitualTouch = window.RitualTouch || {}).map = function (k) {
    const {g, seat, count, reduced, hue, HUES, TAU, clamp, ease, out, mix, rgb, frame, units, pct, arrived, glow, invite, shade} = k;
    const Geo = window.RitualGeo, made = k.made();
    if (!made || !Geo) return null;
    const HW = 318, HH = 246, Z = .8, LIFT = 380, SLAP = 520, SEAL = 980;
    const torn = Geo.torn(made, HW, HH, .9);
    const open = (x, y) => Math.abs(x) < HW - 50 && Math.abs(y) < HH - 50 && Math.hypot(x - HW + 86, y - HH + 84) > 74;
    const marks = Geo.marks(torn.pieces.map(piece => Geo.spots(piece.poly, 34, open)), torn.stars, torn.lines, 4211 + count);
    const at = p => ({x: p.x * Z, y: p.y * Z});
    const pieces = torn.pieces.map(pc => ({poly: pc.poly.map(at), c: at(pc)}));
    const me = pieces[seat], place = at(torn.stars[seat]), stamp = at(marks[seat]);
    const dust = k.sparksOf();
    const PAPER = [[241, 227, 191], [227, 208, 161], [198, 170, 116]];
    const night = c => [c[0] * .11 + 14, c[1] * .12 + 18, c[2] * .15 + 32];

    function path(poly, dx = 0, dy = 0, s = 1, c = {x: 0, y: 0}) {
      g.beginPath();
      poly.forEach((p, i) => { const x = c.x + (p.x - c.x) * s + dx, y = c.y + (p.y - c.y) * s + dy; if (i) g.lineTo(x, y); else g.moveTo(x, y); });
      g.closePath();
    }
    // бумага: в лунном свете — сизая, у свечи — тёплая
    function paper(piece, warm, dx, dy, s) {
      const c = piece.c, l = g.createRadialGradient(c.x - 40 + dx, c.y - 30 + dy, 10, c.x + dx, c.y + dy, 190 * s);
      PAPER.forEach((col, i) => l.addColorStop(i / 2, rgb(col.map((v, j) => mix(night(col)[j], v, warm)))));
      g.fillStyle = l; path(piece.poly, dx, dy, s, c); g.fill();
    }
    // восковая печать сверху, цвета места
    function seal(x, y, r, col, a = 1) {
      if (a <= 0) return;
      g.save(); g.globalAlpha = a; g.translate(x, y); g.beginPath();
      for (let n = 0; n <= 36; n++) { const t = n / 36 * TAU, rr = r * (1 + Math.sin(t * 5 + col[0]) * .06 + Math.sin(t * 9 + col[1]) * .04); if (n) g.lineTo(Math.cos(t) * rr, Math.sin(t) * rr); else g.moveTo(Math.cos(t) * rr, Math.sin(t) * rr); }
      g.closePath();
      const wax = g.createRadialGradient(-r * .28, -r * .33, r * .1, 0, 0, r * 1.1);
      wax.addColorStop(0, rgb(col.map(v => mix(v, 255, .45)))); wax.addColorStop(.45, rgb(col.map(v => v * .86))); wax.addColorStop(1, rgb(col.map(v => v * .42)));
      g.fillStyle = wax; g.fill();
      g.strokeStyle = rgb(col.map(v => v * .36), .85); g.lineWidth = r * .08; g.beginPath(); g.arc(0, 0, r * .66, 0, TAU); g.stroke();
      g.fillStyle = rgb(col.map(v => v * .34), .92); g.beginPath();
      for (let n = 0; n < 8; n++) { const t = n / 8 * TAU - Math.PI / 2, rr = n % 2 ? r * .13 : r * .4; if (n) g.lineTo(Math.cos(t) * rr, Math.sin(t) * rr); else g.moveTo(Math.cos(t) * rr, Math.sin(t) * rr); }
      g.closePath(); g.fill();
      g.fillStyle = 'rgba(255,255,255,.4)'; g.beginPath(); g.ellipse(-r * .36, -r * .5, r * .22, r * .1, -.6, 0, TAU); g.fill();
      g.restore();
    }

    // фон во весь экран: стол в темноте, косой лунный свет с переплётом, свечи по углам, мотылёк, пыль
    const Bk = k.back, bk = k.bg, MOTES = Bk.motes(57, 30, {size: 1.2, color: [200, 210, 240], alpha: .18, speed: .04, sway: .02});
    const CANDLES = [{u: -330, v: 262, p: 0}, {u: 336, v: -250, p: 2.1}];
    function backdrop(now, T) {
      const {w, h} = Bk.size(), f = frame(), t = reduced ? 0 : now / 1000, big = Math.max(w, h);
      const warm = T < 0 ? 0 : reduced ? ease(T / 400) : ease((T - SLAP + 80) / 650);
      Bk.fill([[0, '#110a08'], [.5, '#1a110c'], [1, '#0f0806']]);
      const a = .05 + (reduced ? 0 : .015 * Math.sin(t * .23));
      bk.save(); bk.globalCompositeOperation = 'lighter'; bk.translate(f.x, f.y); bk.scale(f.s, f.s); bk.transform(1, 0, -.42, 1, 0, 0);
      const win = bk.createLinearGradient(-420, -420, 200, 300); win.addColorStop(0, `rgba(150,170,232,${a * 1.4})`); win.addColorStop(1, 'rgba(150,170,232,0)');
      bk.fillStyle = win;
      for (const [x, y] of [[-470, -420], [-250, -420], [-470, -160], [-250, -160]]) bk.fillRect(x, y, 206, 246);
      bk.restore();
      const v = bk.createRadialGradient(f.x, f.y, big * .2, f.x, f.y, big * .75);
      v.addColorStop(0, 'rgba(0,0,0,0)'); v.addColorStop(1, 'rgba(0,0,0,.55)');
      bk.fillStyle = v; bk.fillRect(0, 0, w, h);
      const spotAt = c => { const p = Bk.at(c.u, c.v); return {x: Math.min(.9 * w, Math.max(.1 * w, p.x)), y: Math.min(.92 * h, Math.max(.08 * h, p.y))}; };
      for (const c of CANDLES) { const p = spotAt(c); bk.fillStyle = 'rgba(226,206,164,.16)'; bk.beginPath(); bk.arc(p.x, p.y + 4 * f.s, 20 * f.s, 0, TAU); bk.fill(); }
      bk.save(); bk.globalCompositeOperation = 'lighter';
      for (const c of CANDLES) {
        const p = spotAt(c), fl = reduced ? 1 : .9 + .1 * Math.sin(t * 8 + c.p) * Math.sin(t * 2.9 + c.p * 3);
        Bk.spot(k.EMBER, p.x, p.y, 300 * f.s * fl * (1 + .25 * warm), .28 + .12 * warm);
        Bk.spot(k.EMBER, p.x, p.y, 56 * f.s * fl, .6);
        Bk.spot(k.WHITE, p.x, p.y, 11 * f.s * fl, .9);
      }
      bk.restore();
      // мотылёк кружит у нижней свечи
      const c0 = spotAt(CANDLES[0]), ang = t * 2.4, rr = 46 * f.s * (1 + .25 * Math.sin(t * 1.3));
      const mx = c0.x + Math.cos(ang) * rr, my = c0.y + Math.sin(ang) * rr * .7, wing = (3 + 3 * Math.abs(Math.sin(t * 30))) * Math.max(.7, f.s * 1.4);
      bk.fillStyle = 'rgba(30,20,14,.85)'; bk.beginPath(); bk.ellipse(mx - wing * .6, my, wing, wing * .55, -.4, 0, TAU); bk.ellipse(mx + wing * .6, my, wing, wing * .55, .4, 0, TAU); bk.fill();
      MOTES(now, 0, h);
    }

    function draw(now, T) {
      const f = frame();
      g.save(); g.translate(f.x, f.y); g.scale(f.s, f.s);
      shade(0, 0, 360, .75, .8);
      // свечной свет на столе после касания
      const warm = T < 0 ? 0 : reduced ? ease(T / 400) : ease((T - SLAP + 80) / 650);
      g.save(); g.globalCompositeOperation = 'lighter'; glow(me.c.x, me.c.y, 330, .4 * warm, k.EMBER); g.restore();
      // чужие обрывки: ещё не принесённые — пунктир, принесённые — бумага с печатью
      pieces.forEach((pc, i) => {
        if (i === seat) return;
        if (arrived.has(i)) {
          paper(pc, .1 + .25 * warm, 0, 0, 1);
          g.strokeStyle = 'rgba(255,240,210,.16)'; g.lineWidth = 1.6; path(pc.poly); g.stroke();
          const m = at(marks[i]); seal(m.x, m.y, 15, HUES[i % HUES.length], .9);
        } else {
          g.setLineDash([7, 7]); g.strokeStyle = 'rgba(214,200,170,.26)'; g.lineWidth = 1.8; path(pc.poly); g.stroke(); g.setLineDash([]);
        }
      });
      // свой обрывок: парит, на касание взлетает и шлёпается на стол
      let dy = 0, s = 1;
      if (T < 0) { dy = reduced ? -8 : -10 - 4 * Math.sin(now / 700); s = 1.03; }
      else if (!reduced) {
        if (T < LIFT) { const q = out(T / LIFT); dy = mix(-10, -36, q); s = mix(1.03, 1.08, q); }
        else if (T < SLAP) { const q = clamp((T - LIFT) / (SLAP - LIFT)); dy = mix(-36, 0, q * q); s = mix(1.08, 1, q * q); }
        else { const q = (T - SLAP) / 260; dy = q < 1 ? -Math.sin(q * Math.PI) * 3 * (1 - q) : 0; }
      }
      if (dy < -1) shade(me.c.x, me.c.y + 22, 170 * s, .5 * Math.min(1, -dy / 20), .75);
      paper(me, Math.max(T < 0 ? .1 : .14, warm), 0, dy, s);
      g.lineJoin = 'round';
      if (T < 0) {         // край своего обрывка светится цветом места
        g.save(); g.globalCompositeOperation = 'lighter';
        g.strokeStyle = rgb(hue.map(v => mix(v, 255, .3)), reduced ? .5 : .32 + .22 * Math.sin(now / 520)); g.lineWidth = 3.6; path(me.poly, 0, dy, s, me.c); g.stroke();
        g.restore();
      }
      g.strokeStyle = `rgba(255,240,210,${.2 + .35 * warm})`; g.lineWidth = 1.6; path(me.poly, 0, dy, s, me.c); g.stroke();
      // место на карте — колечко цвета места
      const px = me.c.x + (place.x - me.c.x) * s, py = me.c.y + (place.y - me.c.y) * s + dy;
      g.save(); g.globalCompositeOperation = 'lighter';
      const ring = T < 0 ? (reduced ? .6 : .5 + .4 * Math.sin(now / 520)) : .6 + .4 * ease((T - SEAL) / 400);
      glow(px, py, 26 + 14 * ring, .5 * ring);
      g.restore();
      g.strokeStyle = rgb(T < 0 ? hue.map(v => mix(v, 255, .35)) : hue.map(v => v * mix(1, .55, warm)), .9); g.lineWidth = 2.4;
      g.beginPath(); g.arc(px, py, 8, 0, TAU); g.stroke();
      if (T < 0) invite(px, py, now, 10, 46);
      // шлепок: пыль из-под листа
      if (T >= SLAP && !me.slapped) { me.slapped = true; for (const p of me.poly) if (Math.random() < .14) dust.burst(p.x, p.y, 1, {speed: 60, life: 650, up: 6, size: 1.3, tint: [120, 108, 90]}); }
      dust.draw(now);
      // печать: падает сверху и вдавливается, от неё — кольцо
      if (T >= 0) {
        const q = reduced ? clamp((T - 200) / 300) : clamp((T - SEAL) / 220);
        if (q > 0) {
          const sx = me.c.x + (stamp.x - me.c.x) * s, sy = me.c.y + (stamp.y - me.c.y) * s + dy;
          seal(sx, sy, 22 * mix(1.7, 1, out(q)), hue, q);
          if (!reduced && q >= 1) {
            const w = (T - SEAL - 220) / 700;
            if (w > 0 && w < 1) { g.strokeStyle = rgb(hue.map(v => mix(v, 255, .4)), .6 * (1 - w)); g.lineWidth = 2.4; g.beginPath(); g.arc(sx, sy, 24 + out(w) * 60, 0, TAU); g.stroke(); }
          }
        }
      }
      g.restore();
    }

    function inside(poly, x, y) {
      let ok = false;
      for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
        const a = poly[i], b = poly[j];
        if ((a.y > y) !== (b.y > y) && x < (b.x - a.x) * (y - a.y) / (b.y - a.y) + a.x) ok = !ok;
      }
      return ok;
    }

    return {
      lead: ['Коснитесь своего обрывка', 'Ваш обрывок лёг на стол'],
      hold: 2000,
      anchor: () => pct(place),
      hit(px, py) { const p = units(px, py); return inside(me.poly, p.x, p.y + 10); },
      backdrop,
      draw,
      // как на телевизоре: лист в воздухе, шлепок о стол и «тлиньк»
      sound(v) {
        const now = v.ctx.currentTime, slap = SLAP / 1000;
        v.noise(now, .6, .03, 'bandpass', 500, 1900, .3, .7);
        v.noise(now + slap, .1, .13, 'lowpass', 700, 220, .12);
        v.noise(now + slap + .01, .32, .03, 'highpass', 2400, 5200, .35);
        v.tlink(seat, .9, slap + .17);
      }
    };
  };
})();
