/* Касание в ритуале сбора, заставка «Корабль» (static/ritual-touch.js берёт предмет по заставке).
   На планшете — тихая ночь на море перед рассветом: чёрный корабль перед огромной луной, парус свёрнут, от реи к свае
   в воде идёт швартов. Огни пришедших уже висят на канате их цветами. Внизу у сваи покачивается своя лодочка с тёмным
   фонарём. Касание: фонарь вспыхивает цветом места, огонь поднимается по канату на своё место и остаётся там, а в воде —
   его отражение. Звук — тот же, что на телевизоре: вёсла, вспышка, «тлиньк», скрип каната.
   Фон — во весь экран: предрассветное небо со звёздами, ореол луны шире рамки, у горизонта дымка и чуть брезжит заря, справа вдали беззвучно вспыхивает гроза, море с бликами — до самого низа. */
(function () {
  'use strict';
  (window.RitualTouch = window.RitualTouch || {}).ship = function (k) {
    const {g, seat, count, reduced, hue, HUES, TAU, clamp, ease, out, mix, rgb, frame, units, pct, arrived, glow, invite, shade, silhouette, rng} = k;
    const LIT = 220, CLIMB = 420, CLIMB_LEN = 1300, SEA = 128;
    const YARD = {x: -150, y: -214}, POST = {x: 232, y: 104}, SAG = 70, BOAT = {x: 172, y: 204}, MOON = {x: -96, y: -110, r: 170};
    const rope = q => ({x: mix(YARD.x, POST.x, q), y: mix(YARD.y, POST.y, q) + Math.sin(q * Math.PI) * SAG});
    const spot = i => .22 + .6 * (count > 1 ? i / (count - 1) : .5);      // огни по канату: первый — у реи
    const rand = rng(41 + seat), glints = Array.from({length: 36}, () => ({x: rand() * 680 - 340, y: SEA + 6 + rand() * 190, w: 6 + rand() * 26, p: rand() * TAU}));

    function hull() { g.beginPath(); g.moveTo(-340, 70); g.lineTo(-110, 70); g.quadraticCurveTo(-96, 96, -130, 128); g.lineTo(-340, 128); g.closePath(); }
    function lamp(x, y, col, level, r = 1) {
      if (level <= 0) return;
      g.save(); g.globalCompositeOperation = 'lighter';
      glow(x, y, 54 * r, .6 * level, k.tinted(col)); glow(x, y, 9 * r, Math.min(1, level), k.WHITE);
      // отражение в воде под огнём
      const l = g.createLinearGradient(0, SEA + 4, 0, SEA + 150); l.addColorStop(0, rgb(col.map(v => mix(v, 255, .3)), .32 * level)); l.addColorStop(1, rgb(col, 0));
      g.fillStyle = l; for (let i = 0; i < 7; i++) { const w = 14 * r - i * 1.2 + (reduced ? 0 : Math.sin(Date.now() / 300 + i + x) * 3); g.fillRect(x - w / 2, SEA + 6 + i * 20, w, 5); }
      g.restore();
    }

    // фон во весь экран: небо до горизонта, ореол луны, дымка, гроза вдали, море до низа
    const Bk = k.back, bk = k.bg, skyStars = Bk.stars(41 + seat, 130), hazes = Bk.mist(42, 8), HAZE = Bk.haze([150, 140, 190], .26);
    const sparkle = Array.from({length: 90}, (_, i) => { const r = rng(400 + i); return {x: r(), y: r(), w: 6 + r() * 22, p: r() * TAU}; });
    function backdrop(now, T) {
      const {w, h} = Bk.size(), f = frame(), t = reduced ? 0 : now / 1000, y0 = f.y + SEA * f.s, big = Math.max(w, h);
      const shine = T < 0 ? 0 : ease(T / 600) * (1 - ease((T - 2000) / 2600));
      Bk.fill([[0, '#040615'], [.5, '#0e1533'], [.84, '#23284d'], [1, '#3e3658']], 0, y0);
      skyStars(now, 0, y0 - 50 * f.s, .85);
      const m = Bk.at(MOON.x, MOON.y);
      bk.save(); bk.globalCompositeOperation = 'lighter';
      Bk.spot(k.tinted([200, 212, 250]), m.x, m.y, MOON.r * 3.2 * f.s, .16);
      Bk.spot(k.tinted([200, 140, 150]), w * .5, y0, big * .7, .12 + .08 * shine, .25);
      const storm = reduced ? 0 : Math.pow(Math.max(0, Math.sin(t * 2.3) * Math.sin(t * .29 + 1)), 14);
      if (storm > .01) Bk.spot(k.tinted([180, 190, 255]), w * .9, y0 - 14 * f.s, big * .28, .4 * storm, .5);
      bk.restore();
      const sea = bk.createLinearGradient(0, y0, 0, h);
      sea.addColorStop(0, '#141c38'); sea.addColorStop(.4, '#0a1024'); sea.addColorStop(1, '#03050b');
      bk.fillStyle = sea; bk.fillRect(0, y0, w, h - y0);
      bk.save(); bk.globalCompositeOperation = 'lighter';
      for (const s of sparkle) {
        const y = y0 + Math.pow(s.y, 1.6) * (h - y0), x = s.x * w + (reduced ? 0 : Math.sin(t * .6 + s.p) * 10 * f.s);
        const near = Math.max(0, 1 - Math.abs(x - m.x) / (220 * f.s)), a = (.03 + .16 * near) * (.5 + .5 * Math.sin(t * 2 + s.p)) * (1 + shine);
        bk.fillStyle = `rgba(210,222,255,${a})`; bk.fillRect(x - s.w * f.s / 2, y, s.w * f.s * (.6 + s.y), Math.max(1, 1.4 * f.s));
      }
      bk.restore();
      hazes(now, y0 - 4 * f.s, 70 * f.s, HAZE, .8);
    }

    function draw(now, T) {
      const f = frame();
      g.save(); g.translate(f.x, f.y); g.scale(f.s, f.s); g.lineJoin = 'round'; g.lineCap = 'round';
      const flare = T < 0 ? 0 : reduced ? 1 : ease((T - LIT) / 200) * (1 + .4 * Math.exp(-Math.pow((T - LIT - 200) / 150, 2)));
      const q = T < 0 ? 0 : reduced ? 1 : ease((T - CLIMB) / CLIMB_LEN), bob = reduced ? 0 : Math.sin(now / 1000) * 4;
      shade(0, 40, 440, .5, .8);
      // луна и дымка над морем
      g.save(); g.globalCompositeOperation = 'lighter';
      glow(MOON.x, MOON.y, MOON.r * 2, .18, k.tinted([210, 220, 250]));
      const disc = g.createRadialGradient(MOON.x - 30, MOON.y - 40, 10, MOON.x, MOON.y, MOON.r);
      disc.addColorStop(0, 'rgba(232,236,250,.3)'); disc.addColorStop(1, 'rgba(200,210,240,.06)');
      g.fillStyle = disc; g.beginPath(); g.arc(MOON.x, MOON.y, MOON.r, 0, TAU); g.fill();
      if (!reduced && Math.sin(now / 2300) > .985) glow(280, SEA - 30, 140, .12, k.tinted([190, 200, 255]));      // далёкая гроза
      g.restore();
      // море: темнеет книзу, лунная дорожка и блики
      const sea = g.createLinearGradient(0, SEA, 0, 330); sea.addColorStop(0, 'rgba(18,28,52,.95)'); sea.addColorStop(1, 'rgba(4,7,15,0)');
      g.fillStyle = sea; g.fillRect(-340, SEA, 680, 210);
      g.save(); g.globalCompositeOperation = 'lighter';
      for (const s of glints) { const near = Math.max(0, 1 - Math.abs(s.x - MOON.x) / 160); g.fillStyle = `rgba(210,222,255,${(.04 + .2 * near) * (.5 + .5 * Math.sin(now / 500 + s.p))})`; g.fillRect(s.x + (reduced ? 0 : Math.sin(now / 1500 + s.p) * 8), s.y, s.w, 1.6); }
      g.restore();
      // корабль: корпус, мачта, рея со свёрнутым парусом
      silhouette(hull, '#04060c', 'rgba(170,186,230,.3)', 2);
      g.strokeStyle = '#04060c'; g.lineWidth = 8; g.beginPath(); g.moveTo(-236, 72); g.lineTo(-236, -300); g.moveTo(-330, YARD.y); g.lineTo(YARD.x, YARD.y); g.stroke();
      g.strokeStyle = 'rgba(170,186,230,.28)'; g.lineWidth = 1.4; g.beginPath(); g.moveTo(-232, 72); g.lineTo(-232, -300); g.stroke();
      silhouette(() => { g.beginPath(); g.moveTo(-326, YARD.y + 2); for (let x = -326; x <= YARD.x - 6; x += 16) g.quadraticCurveTo(x + 8, YARD.y + 22, x + 16, YARD.y + 4); g.lineTo(YARD.x - 6, YARD.y + 2); g.closePath(); }, '#06080f', 'rgba(170,186,230,.24)', 1.6);
      for (let i = 0; i < 3; i++) { g.fillStyle = 'rgba(255,214,150,.4)'; g.fillRect(-310 + i * 40, 92, 10, 8); }          // окна кормы
      // швартов и свая
      g.strokeStyle = 'rgba(30,34,48,1)'; g.lineWidth = 3; g.beginPath(); for (let i = 0; i <= 40; i++) { const p = rope(i / 40); if (i) g.lineTo(p.x, p.y); else g.moveTo(p.x, p.y); } g.stroke();
      g.strokeStyle = 'rgba(170,186,230,.3)'; g.lineWidth = 1; g.stroke();
      silhouette(() => { g.beginPath(); g.rect(POST.x - 7, POST.y - 6, 14, SEA - POST.y + 40); }, '#05070d', 'rgba(170,186,230,.3)', 1.6);
      // огни пришедших на канате
      for (let i = 0; i < count; i++) if (i !== seat && arrived.has(i)) { const p = rope(spot(i)); lamp(p.x, p.y + 10, HUES[i % HUES.length], .9, .8); }
      // своя лодочка с фонарём
      const bx = BOAT.x, by = BOAT.y + bob;
      silhouette(() => { g.beginPath(); g.moveTo(bx - 56, by); g.quadraticCurveTo(bx, by + 22, bx + 50, by - 4); g.lineTo(bx + 42, by + 8); g.quadraticCurveTo(bx, by + 26, bx - 46, by + 10); g.closePath(); }, '#04060c', 'rgba(170,186,230,.34)', 2);
      g.strokeStyle = '#04060c'; g.lineWidth = 3; g.beginPath(); g.moveTo(bx - 20, by + 2); g.lineTo(bx - 20, by - 30); g.stroke();
      const dim = T < 0 ? (reduced ? .45 : .3 + .18 * Math.sin(now / 520)) : 0;
      if (T < 0) { g.save(); g.globalCompositeOperation = 'lighter'; glow(bx - 20, by - 34, 22, dim); glow(bx - 20, by - 34, 5, dim, k.WHITE); g.restore(); }
      // огонь: вспыхивает в лодке, поднимается к свае и по канату на своё место
      if (T >= 0) {
        let p;
        const end = rope(spot(seat)), post = {x: POST.x, y: POST.y - 4};
        if (q <= 0) p = {x: bx - 20, y: by - 34};
        else if (q < .22) { const e = q / .22; p = {x: mix(bx - 20, post.x, e), y: mix(by - 34, post.y, e) - Math.sin(e * Math.PI) * 30}; }
        else { const e = (q - .22) / .78, r = mix(1, spot(seat), e); p = rope(r); p.y += 10; }
        if (q >= 1) p = {x: end.x, y: end.y + 10};
        if (!reduced && q > 0 && q < 1) { g.save(); g.globalCompositeOperation = 'lighter'; for (let j = 1; j < 7; j++) glow(p.x + j * 5, p.y + j * 3, 12 - j, .5 * (1 - j / 7)); g.restore(); }
        lamp(p.x, p.y, hue, Math.min(1.3, flare), q >= 1 ? 1.05 : 1);
        if (q >= 1 && !reduced) { const w = (T - CLIMB - CLIMB_LEN) / 800; if (w > 0 && w < 1) { g.strokeStyle = rgb(hue.map(v => mix(v, 255, .4)), .6 * (1 - w)); g.lineWidth = 2; g.beginPath(); g.arc(p.x, p.y, 12 + out(w) * 50, 0, TAU); g.stroke(); } }
      }
      if (T < 0) invite(bx - 20, by - 34, now, 14, 60);
      g.restore();
    }

    return {
      lead: ['Коснитесь своего огня', 'Ваш огонь уже на канате'],
      hold: 2300,
      anchor: () => pct({x: BOAT.x - 10, y: BOAT.y - 20}),
      hit(px, py) { const p = units(px, py); return Math.abs(p.x - BOAT.x) < 76 && p.y > BOAT.y - 80 && p.y < BOAT.y + 40; },
      backdrop,
      draw,
      // как на телевизоре: вёсла, вспышка огня, «тлиньк», канат скрипит, пока огонь поднимается
      sound(v) {
        const now = v.ctx.currentTime, lit = LIT / 1000;
        v.noise(now, .34, .018, 'bandpass', 420, 900, .5, 1.4);
        v.boom(lit + .02, .07); v.ping(196, now + lit, .03, .5, .7); v.ping(1318, now + lit + .05, .012, .9, .9); v.tlink(seat, .75, lit + .1);
        v.noise(now + CLIMB / 1000 + .3, .6, .011, 'bandpass', 260, 420, .6, 6);
      }
    };
  };
})();
