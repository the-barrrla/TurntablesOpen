/* Касание в ритуале сбора, заставка «Врата подземелья» (static/ritual-touch.js берёт предмет по заставке).
   На планшете — арка врат в холодном луче, на арке замки по местам: пришедших — открыты и горят их цветами, свой —
   заперт, скважина чуть тлеет цветом места. Внизу — свой герой в капюшоне с тёмным фонарём. Касание: фонарь
   загорается цветом места, искра летит от него к арке и открывает свой замок — как на телевизоре. Звук — тот же:
   искра, поворот замка, гул камня, «тлиньк».
   Фон — во весь экран: пещера под горой, холодный луч рамки продолжается до самого верха и до пола, по краям в темноте скалы и тонкие водопады, уходящие в туман, с потолка капает, изредка через свет пролетает летучая мышь; когда искра открывает замок, туман у врат окрашивается цветом места. */
(function () {
  'use strict';
  (window.RitualTouch = window.RitualTouch || {}).gate = function (k) {
    const {g, seat, count, reduced, hue, HUES, TAU, clamp, ease, out, mix, rgb, frame, units, pct, arrived, glow, invite, shade, silhouette, rng} = k;
    const LIT = 380, SEND = 520, OPEN = 1180;
    const CX = 0, CY = -30, RO = 250, RI = 176, RM = (RO + RI) / 2;
    const n = Math.max(1, count), span = Math.min(2.2, .5 * n);
    const lockAt = i => { const a = -Math.PI / 2 + (n > 1 ? (i / (n - 1) - .5) * span : 0); return {x: CX + Math.cos(a) * RM, y: CY + Math.sin(a) * RM, a}; };
    const mine = lockAt(seat), LAMP = {x: 46, y: 226}, rand = rng(13 + seat);
    const motes = Array.from({length: 30}, () => ({x: rand() * 260 - 200, y: rand() * 600 - 300, v: 6 + rand() * 10, p: rand() * TAU}));
    const sparks = k.sparksOf();
    const sendPath = q => ({x: mix(mix(LAMP.x, 140, q), mix(140, mine.x, q), q), y: mix(mix(LAMP.y - 14, -40, q), mix(-40, mine.y, q), q)});

    function arch() {
      g.beginPath();
      g.moveTo(CX - RO, 320); g.lineTo(CX - RO, CY); g.arc(CX, CY, RO, Math.PI, 0); g.lineTo(CX + RO, 320);
      g.lineTo(CX + RI, 320); g.lineTo(CX + RI, CY); g.arc(CX, CY, RI, 0, Math.PI, true); g.lineTo(CX - RI, 320); g.closePath();
    }
    function leaves() { g.beginPath(); g.moveTo(CX - RI, 320); g.lineTo(CX - RI, CY); g.arc(CX, CY, RI, Math.PI, 0); g.lineTo(CX + RI, 320); g.closePath(); }
    // замок на арке: круглая накладка, дужка, скважина; `open` 0–1
    function lock(p, col, open, wait) {
      g.save(); g.translate(p.x, p.y); g.rotate(p.a + Math.PI / 2);
      const lifted = open * 9, swing = open * .7;
      g.save(); g.translate(9, -14 - lifted); g.rotate(swing); g.translate(-9, 14 + lifted);
      g.strokeStyle = open > 0 ? rgb(col.map(v => mix(v, 255, .3)), .9) : 'rgba(150,164,200,.55)'; g.lineWidth = 4;
      g.beginPath(); g.moveTo(-9, -12 - lifted); g.lineTo(-9, -20 - lifted); g.arc(0, -20 - lifted, 9, Math.PI, 0); g.lineTo(9, -12 - lifted); g.stroke();
      g.restore();
      silhouette(() => { g.beginPath(); g.arc(0, 0, 17, 0, TAU); }, '#090a12', open > 0 ? rgb(col.map(v => mix(v, 255, .3)), .8) : 'rgba(156,172,214,.4)', 2);
      g.save(); g.globalCompositeOperation = 'lighter';
      const a = open > 0 ? .6 + .4 * open : wait;
      if (a > 0) glow(0, 0, 20 + 26 * open, .7 * a, k.tinted(col));
      g.fillStyle = rgb(col.map(v => mix(v, 255, .3 + .4 * open)), Math.min(1, a + .2));
      g.beginPath(); g.arc(0, -3, 3.6, 0, TAU); g.fill(); g.fillRect(-1.6, -2, 3.2, 9);
      g.restore();
      g.restore();
    }
    // герой в капюшоне, вполоборота, рука с фонарём
    function hero() {
      g.beginPath();
      g.moveTo(-58, 312); g.quadraticCurveTo(-50, 230, -34, 176); g.quadraticCurveTo(-30, 136, -6, 128);
      g.quadraticCurveTo(20, 124, 26, 150); g.quadraticCurveTo(30, 168, 22, 184); g.quadraticCurveTo(36, 196, 40, 212);
      g.lineTo(32, 216); g.quadraticCurveTo(38, 262, 52, 312); g.closePath();
    }

    // фон во весь экран: луч до верха и до пола, скалы по краям, водопады в туман, капель, летучая мышь
    const Bk = k.back, bk = k.bg, floorFog = Bk.mist(121, 10), FOG = Bk.haze([140, 160, 210], .24), HUE = k.tinted(hue), COLDS = k.tinted([150, 176, 230]);
    const DRIPS = Bk.motes(122, 10, {move: 'fall', speed: .4, sway: 0, size: 1.4, color: [190, 210, 250], alpha: .45});
    const rayX = v => -145 + (v + 330) * .2692, rayW = v => Math.max(20, 110 + (v + 330) * .1077);
    const FLOOR = Bk.profile([[-340, 292], [340, 292]], 8, 1);
    function backdrop(now, T) {
      const {w, h} = Bk.size(), f = frame(), t = reduced ? 0 : now / 1000;
      const lit = T < 0 ? 0 : reduced ? ease(T / 300) : ease((T - LIT) / 260);
      Bk.fill([[0, '#0e1628'], [.5, '#0a101f'], [1, '#05080f']]);
      const v0 = -f.y / f.s, v1 = (h - f.y) / f.s, top = Bk.at(rayX(v0), v0), bot = Bk.at(rayX(v1), v1);
      Bk.beam(top.x, 0, rayW(v0) * f.s, bot.x, h, rayW(v1) * f.s, [150, 176, 230], .12);
      bk.save(); bk.globalCompositeOperation = 'lighter'; Bk.spot(COLDS, top.x, 0, 200 * f.s, .22); bk.restore();
      const foot = Bk.at(0, 282).y;
      for (const [fx, ph] of [[.06, 0], [.94, 1.7]]) {
        const x = fx * w; if (Math.abs(x - f.x) < 250 * f.s) continue;
        const line = bk.createLinearGradient(0, 0, 0, foot);
        line.addColorStop(0, 'rgba(170,190,235,0)'); line.addColorStop(.3, 'rgba(170,190,235,.14)'); line.addColorStop(1, 'rgba(170,190,235,.28)');
        bk.fillStyle = line; bk.fillRect(x - 1, 0, 2, foot);
        bk.save(); bk.globalCompositeOperation = 'lighter';
        for (let i = 0; i < 4; i++) { const q = reduced ? i / 4 : (t * .25 + i / 4 + ph) % 1; bk.globalAlpha = .25 * Math.sin(q * Math.PI); bk.drawImage(COLDS, x - 4, mix(0, foot, q) - 18, 8, 36); }
        bk.globalAlpha = 1; Bk.spot(COLDS, x, foot, 90 * f.s, .25); bk.restore();
      }
      for (const side of [-1, 1]) {
        bk.beginPath(); bk.moveTo(side < 0 ? -2 : w + 2, -2);
        for (let y = -2; y <= h + 12; y += 12) { const v = (y - f.y) / f.s, u = side * (420 + 50 * Math.sin(v * .008 + side) + 26 * Math.sin(v * .023)); bk.lineTo(f.x + u * f.s, y); }
        bk.lineTo(side < 0 ? -2 : w + 2, h + 12); bk.closePath();
        bk.fillStyle = '#04060b'; bk.fill(); bk.strokeStyle = 'rgba(150,176,230,.1)'; bk.lineWidth = 1.2; bk.stroke();
      }
      Bk.ridge(Bk.across(FLOOR), '#04060b', 'rgba(150,176,230,.08)');
      floorFog(now, foot, 120 * f.s, FOG, .8);
      if (lit > 0) { bk.save(); bk.globalCompositeOperation = 'lighter'; const p = Bk.at(0, 260); Bk.spot(HUE, p.x, p.y, 320 * f.s, .2 * lit, .45); bk.restore(); }
      DRIPS(now, 0, foot);
      if (!reduced) {
        const q = (t % 13) / 3.2;
        if (q < 1) {
          const x = mix(-.08, 1.08, q) * w, y = h * (.2 + .05 * Math.sin(q * 9)), s = Math.max(5, 9 * f.s), flap = Math.sin(t * 22);
          bk.fillStyle = '#020306'; bk.beginPath(); bk.moveTo(x - s * 1.6, y - s * .5 * flap);
          bk.quadraticCurveTo(x - s * .7, y - s * .1, x - s * .2, y + s * .25); bk.lineTo(x, y - s * .2); bk.lineTo(x + s * .2, y + s * .25);
          bk.quadraticCurveTo(x + s * .7, y - s * .1, x + s * 1.6, y - s * .5 * flap); bk.quadraticCurveTo(x + s * .6, y + s * .5, x, y + s * .45);
          bk.quadraticCurveTo(x - s * .6, y + s * .5, x - s * 1.6, y - s * .5 * flap); bk.fill();
        }
      }
    }

    function draw(now, T) {
      const f = frame();
      g.save(); g.translate(f.x, f.y); g.scale(f.s, f.s); g.lineJoin = 'round'; g.lineCap = 'round';
      const lit = T < 0 ? 0 : reduced ? ease(T / 300) : ease((T - LIT) / 260) * (1 + .3 * Math.exp(-Math.pow((T - LIT - 260) / 140, 2)));
      const open = T < 0 ? 0 : reduced ? ease((T - 200) / 400) : ease((T - OPEN) / 380);
      shade(0, 30, 430, .7, .9);
      // холодный луч сверху и пылинки в нём
      g.save(); g.globalCompositeOperation = 'lighter';
      const ray = g.createLinearGradient(-160, -320, 40, 320);
      ray.addColorStop(0, 'rgba(150,176,230,.16)'); ray.addColorStop(1, 'rgba(150,176,230,0)');
      g.fillStyle = ray; g.beginPath(); g.moveTo(-200, -330); g.lineTo(-90, -330); g.lineTo(120, 320); g.lineTo(-60, 320); g.closePath(); g.fill();
      for (const m of motes) { const y = ((m.y - (reduced ? 0 : now / 1000 * m.v) + 300) % 600 + 600) % 600 - 300, x = m.x + (y + 300) * .34 + Math.sin(now / 1400 + m.p) * 6; g.fillStyle = `rgba(200,214,255,${.25 + .2 * Math.sin(now / 700 + m.p)})`; g.fillRect(x, y, 1.6, 1.6); }
      g.restore();
      // створки — совсем тёмные; арка — силуэт с холодной кромкой
      silhouette(leaves, '#030409', null);
      g.strokeStyle = 'rgba(120,134,176,.16)'; g.lineWidth = 2; g.beginPath(); g.moveTo(CX, CY - RI); g.lineTo(CX, 320); g.stroke();
      silhouette(arch, '#080a12', 'rgba(156,172,214,.34)', 2.2);
      // замки: пришедших — открыты, свой — ждёт
      for (let i = 0; i < n; i++) {
        if (i === seat) continue;
        lock(lockAt(i), HUES[i % HUES.length], arrived.has(i) ? 1 : 0, 0);
      }
      lock(mine, hue, open, T < 0 ? (reduced ? .4 : .25 + .2 * Math.sin(now / 520)) : .3);
      if (open > 0 && !reduced) {
        const w = (T - OPEN) / 900;
        if (w > 0 && w < 1) {
          g.save(); g.globalCompositeOperation = 'lighter';
          glow(mine.x, mine.y, 120 * out(w), .7 * (1 - w)); g.strokeStyle = rgb(hue.map(v => mix(v, 255, .4)), .6 * (1 - w)); g.lineWidth = 2.4;
          g.beginPath(); g.arc(mine.x, mine.y, 20 + out(w) * 70, 0, TAU); g.stroke();
          g.restore();
        }
      }
      if (T >= OPEN && !sparks.opened) { sparks.opened = true; sparks.burst(mine.x, mine.y, 22, {speed: 200, life: 800, up: -20, tint: hue}); }
      // герой и фонарь
      g.save(); g.globalCompositeOperation = 'lighter'; glow(LAMP.x, LAMP.y, 200, .45 * Math.min(1, lit)); g.restore();
      silhouette(hero, '#05060c', `rgba(170,186,230,${.3 + .3 * Math.min(1, lit)})`, 2);
      g.strokeStyle = '#05060c'; g.lineWidth = 3; g.beginPath(); g.moveTo(36, 212); g.lineTo(LAMP.x, LAMP.y - 18); g.stroke();
      silhouette(() => { g.beginPath(); g.rect(LAMP.x - 10, LAMP.y - 16, 20, 26); }, 'rgba(10,12,20,.6)', 'rgba(190,200,235,.6)', 2);
      g.save(); g.globalCompositeOperation = 'lighter';
      const ember = T < 0 ? (reduced ? .35 : .22 + .14 * Math.sin(now / 520)) : Math.max(.3, Math.min(1.3, lit));
      glow(LAMP.x, LAMP.y - 3, 22 + 40 * Math.min(1, lit), .8 * ember); glow(LAMP.x, LAMP.y - 3, 8 + 4 * lit, Math.min(1, ember + .2), k.WHITE);
      g.restore();
      // искра от фонаря к арке
      if (T >= SEND && T < OPEN + 60 && !reduced) {
        const q = clamp((T - SEND) / (OPEN - SEND)), e = q < .5 ? 2 * q * q : 1 - Math.pow(-2 * q + 2, 2) / 2;
        g.save(); g.globalCompositeOperation = 'lighter';
        for (let j = 6; j >= 0; j--) { const p = sendPath(Math.max(0, e - j * .025)); glow(p.x, p.y, 16 - j * 1.5, (1 - j / 7) * .8); }
        const p = sendPath(e); glow(p.x, p.y, 8, 1, k.WHITE);
        g.restore();
      }
      sparks.draw(now);
      if (T < 0) invite(LAMP.x, LAMP.y - 3, now, 14, 56);
      g.restore();
    }

    return {
      lead: ['Коснитесь своего фонаря', 'Ваш замок открыт'],
      hold: 2300,
      anchor: () => pct({x: 30, y: 210}),
      hit(px, py) { const p = units(px, py); return (Math.abs(p.x - 10) < 70 && p.y > 120 && p.y < 310) || Math.hypot(p.x - mine.x, p.y - mine.y) < 40; },
      backdrop,
      draw,
      // как на телевизоре: искра уходит к арке, замок поворачивается, гул камня, «тлиньк»
      sound(v) {
        const now = v.ctx.currentTime, open = OPEN / 1000;
        v.noise(now + LIT / 1000, .3, .02, 'lowpass', 300, 900, .3);
        v.noise(now + SEND / 1000, .6, .014, 'bandpass', 900, 3600, .5, 1.4);
        for (let i = 0; i < 4; i++) v.noise(now + open + i * .07, .04, .036, 'bandpass', 1700 - i * 180, 900, .3, 4);
        v.boom(open + .3, .14); v.ping(146.8, now + open + .3, .06, 1.6, .7); v.tlink(seat, .75, open + .34);
      }
    };
  };
})();
