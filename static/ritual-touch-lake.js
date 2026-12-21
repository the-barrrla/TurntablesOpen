/* Касание в ритуале сбора, заставка «Озеро перевозчика» (static/ritual-touch.js берёт предмет по заставке).
   На планшете — чёрное озеро под лесистыми холмами: лунная дорожка, туман у дальнего берега, вдали перевозчик с
   фонарём, а ближе всех — свой бумажный кораблик со свечой, ещё тёмный. Кораблики пришедших уже светятся их цветами.
   Касание: искра срывается с фонаря перевозчика, низко скользит над водой и зажигает свечу в своём кораблике; бумага
   светится изнутри, по воде расходятся круги — как на телевизоре. Звук — тот же: шорох полёта, всплеск, капли, «тлиньк».
   Фон — во весь экран: ночное небо со звёздами и луной, дальний берег и туман уходят за края рамки, ниже — вода с лунной дорожкой до самого низа; от касания вода на миг светлеет. */
(function () {
  'use strict';
  (window.RitualTouch = window.RitualTouch || {}).lake = function (k) {
    const {g, seat, count, reduced, hue, HUES, TAU, clamp, ease, out, mix, rgb, frame, units, pct, arrived, glow, invite, shade, silhouette, flame, rng} = k;
    const GLIDE = 160, LIT = 1180, SHORE = 36;
    const BOAT = {x: 30, y: 178}, FERRY = {x: -222, y: 30}, LANTERN = {x: -190, y: 6};
    const SPOTS = [[-120, 98], [176, 88], [-30, 74], [230, 136], [-210, 132], [96, 70], [-160, 70]];
    const others = [];
    for (let i = 0, j = 0; i < count; i++) if (i !== seat) others.push({i, x: SPOTS[j % SPOTS.length][0], y: SPOTS[j++ % SPOTS.length][1]});
    const rand = rng(51 + seat), ripples = Array.from({length: 26}, () => ({x: rand() * 640 - 320, y: SHORE + 14 + rand() * 260, w: 14 + rand() * 40, p: rand() * TAU, v: .4 + rand() * .8}));
    const glidePath = q => ({x: mix(LANTERN.x, BOAT.x, q), y: mix(LANTERN.y, BOAT.y - 20, q) - Math.sin(q * Math.PI) * 26 + Math.sin(q * 14) * 3});

    // бумажный кораблик: корпус и треугольный парус, `s` — размер; бумага светится цветом, когда горит свеча
    function boat(x, y, s, col, lit, tilt) {
      g.save(); g.translate(x, y); g.rotate(tilt); g.scale(s, s);
      const night = [74, 84, 112], paper = night.map((v, i) => mix(v, mix(255, col[i], .45), lit));
      const hull = () => { g.beginPath(); g.moveTo(-62, -4); g.lineTo(62, -4); g.lineTo(40, 20); g.lineTo(-40, 20); g.closePath(); };
      const sail = () => { g.beginPath(); g.moveTo(-34, -4); g.lineTo(2, -52); g.lineTo(34, -4); g.closePath(); };
      silhouette(sail, rgb(paper.map(v => v * .86)), `rgba(210,220,250,${.35 + .3 * lit})`, 2);
      silhouette(hull, rgb(paper), `rgba(210,220,250,${.35 + .3 * lit})`, 2);
      g.strokeStyle = `rgba(20,24,40,${.35 - .2 * lit})`; g.lineWidth = 1.4; g.beginPath(); g.moveTo(2, -52); g.lineTo(2, -4); g.moveTo(-40, 20); g.lineTo(-20, -4); g.moveTo(40, 20); g.lineTo(20, -4); g.stroke();
      g.restore();
    }

    // фон во весь экран: небо со звёздами и луной над дорожкой, дальний берег тянется за края, вода до низа
    const Bk = k.back, bk = k.bg, skyStars = Bk.stars(31 + seat, 150), fogs = Bk.mist(32, 9), FOG = Bk.haze([150, 172, 214], .3);
    const shoreAt = u => SHORE - 30 - Math.sin(u * .012) * 22 - Math.sin(u * .05) * 6 - (Math.sin(u * .9) > .6 ? 8 : 0);
    const farAt = u => SHORE - 66 - Math.sin(u * .006 + 1.3) * 34 - Math.sin(u * .021) * 12;
    function backdrop(now, T) {
      const {w, h} = Bk.size(), f = frame(), t = reduced ? 0 : now / 1000, y0 = f.y + SHORE * f.s;
      const shine = T < 0 ? 0 : ease(T / 700) * (1 - ease((T - 2200) / 2600));
      Bk.fill([[0, '#03050e'], [.55, '#0a1430'], [.9, '#1b3053'], [1, '#2b4568']], 0, y0);
      skyStars(now, 0, y0 - 60 * f.s, .9);
      const moon = Bk.at(150, -190); Bk.moon(moon.x, moon.y, 28 * f.s, .9);
      Bk.ridge(Bk.across(farAt), '#0a1324');
      fogs(now, f.y + (SHORE - 50) * f.s, 80 * f.s, FOG, .45);
      Bk.ridge(Bk.across(shoreAt), '#050911');
      const water = bk.createLinearGradient(0, y0, 0, h);
      water.addColorStop(0, '#16223f'); water.addColorStop(.35, '#0b1326'); water.addColorStop(1, '#03050b');
      bk.fillStyle = water; bk.fillRect(0, y0, w, h - y0);
      // лунная дорожка: под луной дробится и ширится к низу
      bk.save(); bk.globalCompositeOperation = 'lighter';
      for (let y = y0 + 8 * f.s, i = 0; y < h; y += Math.max(5, (10 + i * .9) * f.s), i++) {
        const q = (y - y0) / Math.max(1, h - y0), ww = (26 + i * 6) * f.s * (1 + (reduced ? 0 : .3 * Math.sin(t * 1.6 + i)));
        const x = moon.x + (reduced ? 0 : Math.sin(t * 1.1 + i * 2.1) * 8 * f.s);
        bk.fillStyle = `rgba(200,214,255,${(.16 * (1 - q) + .02) * (.6 + .4 * Math.sin(t * 2.4 + i * 1.7)) * (1 + shine)})`;
        bk.fillRect(x - ww / 2, y, ww, Math.max(1, 1.6 * f.s));
      }
      bk.restore();
      fogs(now, y0 - 6 * f.s, 110 * f.s, FOG, .7 + .3 * shine);
    }

    function draw(now, T) {
      const f = frame();
      g.save(); g.translate(f.x, f.y); g.scale(f.s, f.s); g.lineJoin = 'round'; g.lineCap = 'round';
      const lit = T < 0 ? 0 : reduced ? ease(T / 400) : ease((T - LIT) / 300);
      const bob = reduced ? 0 : Math.sin(now / 900) * 3, tilt = reduced ? 0 : Math.sin(now / 1300) * .04;
      shade(0, 120, 420, .6, .7);
      // вода: тёмная гладь, к берегу светлее; лунная дорожка дробится
      const water = g.createLinearGradient(0, SHORE, 0, 320); water.addColorStop(0, 'rgba(22,32,58,.95)'); water.addColorStop(1, 'rgba(4,7,15,0)');
      g.fillStyle = water; g.fillRect(-340, SHORE, 680, 290);
      g.save(); g.globalCompositeOperation = 'lighter';
      for (let i = 0; i < 16; i++) {
        const y = SHORE + 10 + i * 15, w = 30 + i * 5 + (reduced ? 0 : Math.sin(now / 600 + i) * 10), x = 150 + (reduced ? 0 : Math.sin(now / 900 + i * 2.1) * 8);
        g.fillStyle = `rgba(200,214,255,${(.18 - i * .009) * (.6 + .4 * Math.sin(now / 400 + i * 1.7))})`; g.fillRect(x - w / 2, y, w, 2);
      }
      for (const r of ripples) { const a = .05 + .05 * Math.sin(now / 1000 * r.v + r.p); g.fillStyle = `rgba(170,190,235,${a})`; g.fillRect(r.x + (reduced ? 0 : Math.sin(now / 1700 + r.p) * 10), r.y, r.w, 1.4); }
      g.restore();
      // дальний берег: холмы с лесом и туман
      silhouette(() => { g.beginPath(); g.moveTo(-340, SHORE + 2); for (let x = -340; x <= 340; x += 10) g.lineTo(x, SHORE - 30 - Math.sin(x * .012) * 22 - Math.sin(x * .05) * 6 - (Math.sin(x * .9) > .6 ? 8 : 0)); g.lineTo(340, SHORE + 2); g.closePath(); }, '#050911', null);
      g.save(); g.globalCompositeOperation = 'lighter'; for (let i = 0; i < 6; i++) glow(-280 + i * 112 + (reduced ? 0 : Math.sin(now / 4000 + i) * 20), SHORE - 4, 110, .07, k.tinted([160, 180, 220])); g.restore();
      // перевозчик с фонарём
      silhouette(() => { g.beginPath(); g.moveTo(FERRY.x - 50, FERRY.y); g.quadraticCurveTo(FERRY.x, FERRY.y + 14, FERRY.x + 40, FERRY.y - 6); g.lineTo(FERRY.x + 30, FERRY.y + 6); g.lineTo(FERRY.x - 40, FERRY.y + 8); g.closePath(); }, '#04060c', null);
      silhouette(() => { g.beginPath(); g.moveTo(FERRY.x - 14, FERRY.y); g.lineTo(FERRY.x - 10, FERRY.y - 40); g.arc(FERRY.x - 8, FERRY.y - 46, 6, Math.PI, 0); g.lineTo(FERRY.x - 2, FERRY.y); g.closePath(); }, '#04060c', null);
      g.strokeStyle = '#04060c'; g.lineWidth = 2; g.beginPath(); g.moveTo(FERRY.x - 24, FERRY.y - 70); g.lineTo(FERRY.x + 6, FERRY.y + 30); g.moveTo(FERRY.x + 34, FERRY.y - 4); g.lineTo(LANTERN.x, LANTERN.y + 4); g.stroke();
      g.save(); g.globalCompositeOperation = 'lighter';
      glow(LANTERN.x, LANTERN.y, 40, .7, k.tinted([255, 222, 170])); glow(LANTERN.x, LANTERN.y, 7, 1, k.WHITE);
      g.fillStyle = 'rgba(255,222,170,.18)'; g.fillRect(LANTERN.x - 2, SHORE + 2, 4, 40);
      g.restore();
      // кораблики пришедших — дальше и меньше
      for (const o of others) {
        const c = HUES[o.i % HUES.length], on = arrived.has(o.i) ? 1 : 0, b = reduced ? 0 : Math.sin(now / 1000 + o.i) * 2;
        if (on) { g.save(); g.globalCompositeOperation = 'lighter'; glow(o.x, o.y - 8 + b, 40, .5, k.tinted(c)); g.fillStyle = rgb(c, .2); g.fillRect(o.x - 2, o.y + 8, 4, 36); g.restore(); }
        boat(o.x, o.y + b, .42, c, on * .8, 0);
        if (on) flame(o.x, o.y - 8 + b, 12, now, 1, o.i, c);
      }
      // свой кораблик: отражение, свет внутри, свеча
      const bx = BOAT.x, by = BOAT.y + bob;
      g.save(); g.globalCompositeOperation = 'lighter';
      if (lit > 0) {
        glow(bx, by - 14, 140, .55 * lit);
        const refl = g.createLinearGradient(0, by + 22, 0, by + 140); refl.addColorStop(0, rgb(hue.map(v => mix(v, 255, .3)), .4 * lit)); refl.addColorStop(1, rgb(hue, 0));
        g.fillStyle = refl; for (let i = 0; i < 6; i++) { const w = 22 - i * 2.4 + (reduced ? 0 : Math.sin(now / 300 + i) * 4); g.fillRect(bx - w / 2, by + 24 + i * 18, w, 6); }
      }
      g.restore();
      boat(bx, by, 1, hue, lit, tilt);
      g.fillStyle = 'rgba(230,226,210,.7)'; g.fillRect(bx - 2.5, by - 22, 5, 16);
      if (T < 0) { g.save(); g.globalCompositeOperation = 'lighter'; glow(bx, by - 24, 18, reduced ? .4 : .25 + .2 * Math.sin(now / 520)); g.restore(); }
      flame(bx, by - 22, 34, now, lit, seat);
      // круги по воде: приглашение — до касания, от зажжённой свечи — после
      if (T < 0) invite(bx, by + 22, now, 30, 110, .28);
      else if (!reduced) for (let i = 0; i < 3; i++) {
        const w = (T - LIT - i * 260) / 1300;
        if (w <= 0 || w >= 1) continue;
        g.strokeStyle = rgb(hue.map(v => mix(v, 255, .4)), .5 * (1 - w)); g.lineWidth = 2;
        g.beginPath(); g.ellipse(bx, by + 22, 40 + out(w) * 140, (40 + out(w) * 140) * .26, 0, 0, TAU); g.stroke();
      }
      // искра с фонаря скользит над водой, под ней — отражение
      if (T >= GLIDE && T < LIT + 60 && !reduced) {
        const q = clamp((T - GLIDE) / (LIT - GLIDE)), e = q * q * (3 - 2 * q);
        g.save(); g.globalCompositeOperation = 'lighter';
        for (let j = 7; j >= 0; j--) { const p = glidePath(Math.max(0, e - j * .02)); glow(p.x, p.y, 15 - j * 1.4, (1 - j / 8) * .75, k.tinted([255, 222, 170])); }
        const p = glidePath(e); glow(p.x, p.y, 7, 1, k.WHITE);
        g.fillStyle = 'rgba(255,222,170,.25)'; g.fillRect(p.x - 3, Math.max(p.y + 24, SHORE + 6), 6, 14);
        g.restore();
      }
      g.restore();
    }

    return {
      lead: ['Коснитесь своего кораблика', 'Огонёк в вашем кораблике горит'],
      hold: 2300,
      anchor: () => pct({x: BOAT.x, y: BOAT.y - 10}),
      hit(px, py) { const p = units(px, py); return Math.abs(p.x - BOAT.x) < 80 && p.y > BOAT.y - 70 && p.y < BOAT.y + 40; },
      backdrop,
      draw,
      // как на телевизоре: искра летит над водой, свеча вспыхивает, капли, «тлиньк»
      sound(v) {
        const now = v.ctx.currentTime, lit = LIT / 1000;
        v.noise(now + GLIDE / 1000, 1, .012, 'bandpass', 1100, 3000, .6, 1.6);
        v.boom(lit, .07);
        v.ping(196, now + lit, .05, 2.4, .9); v.ping(392, now + lit + .02, .03, 1.8, .9, 'sine');
        for (let i = 0; i < 3; i++) v.ping(880 * Math.pow(1.26, i), now + lit + .1 + i * .09, .012, .5, .9, 'sine');
        v.tlink(seat, .7, lit + .3);
      }
    };
  };
})();
