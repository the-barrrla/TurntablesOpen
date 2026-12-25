/* Касание в ритуале сбора, заставка «Феникс» (static/ritual-touch.js берёт предмет по заставке).
   На планшете — гнездо с остывшими углями на закате, над ним веером висят перья уже пришедших их цветами. Своё перо лежит
   в пепле, по краю тлеет. Касание: перо вспыхивает, поднимается из гнезда и встаёт на своё место в веере, с него сыплются искры.
   Фон — во весь экран: догоревший закат, дымка в долинах, лес, из гнезда поднимаются искры. */
(function () {
  'use strict';
  (window.RitualTouch = window.RitualTouch || {}).phoenix = function (k) {
    const {g, seat, count, reduced, hue, HUES, TAU, ease, out, mix, rgb, frame, units, pct, arrived, glow, invite, rng} = k;
    const LIT = 160, RISE = 380, RISE_LEN = 1300, NEST = {x: 0, y: 206}, ROOT = {x: 0, y: 130};
    const turnOf = i => -Math.PI / 2 + (count > 1 ? (i / (count - 1) - .5) : 0) * 2.05;      // веер перьев
    const rand = rng(19), twigs = Array.from({length: 46}, () => ({a: rand() * Math.PI, r: 104 + rand() * 40, l: 26 + rand() * 34, t: (rand() - .5) * .9, w: 3 + rand() * 5}));
    const coals = Array.from({length: 15}, () => ({x: (rand() - .5) * 150, y: rand() * 14, r: 4 + rand() * 9, p: rand() * TAU})), sparks = k.sparksOf(); let burst = false, fell = 0;

    const Bk = k.back, bk = k.bg, skyStars = Bk.stars(81 + seat, 80), low = Bk.mist(82, 8), LOW = Bk.haze([230, 120, 86], .3);
    const RISING = Bk.motes(83, 34, {move: 'rise', speed: .07, sway: .02, size: 2, color: [255, 160, 84], alpha: .8, glow: 6, twinkle: .5});
    const far = Bk.profile([[-330, 118], [-120, 84], [80, 124], [330, 92]], 34, 3), near = Bk.profile([[-330, 196], [-150, 222], [0, 214], [170, 226], [330, 190]], 26, 7);
    function backdrop(now, T) {
      const {w, h} = Bk.size(), f = frame(), y = f.y + 170 * f.s, big = Math.max(w, h), lift = T < 0 ? 0 : ease((T - LIT) / 300) * (1 - ease((T - 1900) / 2600));
      Bk.fill([[0, '#0b0613'], [.45, '#321128'], [.8, '#8a3230'], [1, '#e07a40']], 0, y); skyStars(now, 0, h * .4, .8);
      bk.save(); bk.globalCompositeOperation = 'lighter'; Bk.spot(Bk.haze([190, 70, 60], 1), w * .3, h * .3, big * .5, .24); Bk.spot(Bk.haze([255, 140, 70], 1), f.x, f.y + 120 * f.s, big * .5, .22 + .3 * lift, .7); bk.restore();
      Bk.ridge(Bk.across(far), '#5c2130', 'rgba(255,170,120,.24)'); low(now, y - 30 * f.s, 130 * f.s, LOW, .8); Bk.ridge(Bk.across(near), '#13070f', 'rgba(255,150,100,.3)'); RISING(now, h * .1, y + 60 * f.s, 1 + lift);
    }

    // перо от корня вверх: длина l, цвет, накал
    function feather(l, col, a, hot) {
      const w = l * .13, lg = g.createLinearGradient(0, 0, l, 0), c = col.map(v => mix(v, 255, .12 + .4 * hot));
      lg.addColorStop(0, rgb([255, 236, 184], a)); lg.addColorStop(.3, rgb(col.map((v, i) => mix(v, [255, 170, 80][i], .5)), a * .95)); lg.addColorStop(.75, rgb(c, a)); lg.addColorStop(1, rgb(col, a * .25));
      g.fillStyle = lg; g.beginPath(); g.moveTo(0, 0); g.bezierCurveTo(l * .25, -w * 1.3, l * .7, -w * 1.5, l, -w * .3); g.bezierCurveTo(l * .84, w * .9, l * .4, w * 1.2, 0, 0); g.fill();
      g.strokeStyle = rgb([255, 244, 214], a * .85); g.lineWidth = 2.4; g.beginPath(); g.moveTo(-l * .1, l * .012); g.quadraticCurveTo(l * .5, -w * .1, l * .95, -w * .25); g.stroke();
      g.lineWidth = 1; g.globalAlpha = .45 * a; g.beginPath(); for (let i = 1; i < 11; i++) { const x = l * i / 12; g.moveTo(x, -w * .06); g.lineTo(x + l * .07, -w * .95 * Math.sin(Math.PI * (.16 + i / 15))); g.moveTo(x, 0); g.lineTo(x + l * .07, w * .7 * Math.sin(Math.PI * (.16 + i / 14))); } g.stroke(); g.globalAlpha = 1;
      // глазок у конца пера
      g.fillStyle = rgb([255, 226, 150], a * .9); g.beginPath(); g.ellipse(l * .76, -w * .26, l * .055, w * .42, 0, 0, TAU); g.fill(); g.fillStyle = rgb(col.map(v => v * .42), a); g.beginPath(); g.ellipse(l * .765, -w * .26, l * .03, w * .23, 0, 0, TAU); g.fill();
    }
    function draw(now, T) {
      const f = frame(), t = reduced ? 0 : now / 1000, on = T < 0 ? 0 : reduced ? 1 : ease((T - LIT) / 220), q = T < 0 ? 0 : reduced ? 1 : ease((T - RISE) / RISE_LEN);
      g.save(); g.translate(f.x, f.y); g.scale(f.s, f.s); g.lineCap = 'round'; g.lineJoin = 'round';
      // перья пришедших
      for (let i = 0; i < count; i++) if (i !== seat && arrived.has(i)) { const a = turnOf(i) + .02 * Math.sin(t * 1.1 + i), l = 250; g.save(); g.globalCompositeOperation = 'lighter'; glow(ROOT.x + Math.cos(a) * 190, ROOT.y + Math.sin(a) * 190, 110, .3, k.tinted(HUES[i % HUES.length])); g.restore(); g.save(); g.translate(ROOT.x + Math.cos(a) * 46, ROOT.y + Math.sin(a) * 46); g.rotate(a); feather(l, HUES[i % HUES.length], .82, .1); g.restore(); }
      // гнездо: задние сучья, угли
      g.save(); g.globalCompositeOperation = 'lighter'; const br = .8 + .2 * Math.sin(t * 1.4); glow(NEST.x, NEST.y, 190, (.4 + .4 * on) * br, k.EMBER); g.restore();
      g.fillStyle = '#190910'; g.beginPath(); g.ellipse(NEST.x, NEST.y + 6, 132, 34, 0, 0, TAU); g.fill();
      for (const c of coals) { const b = .5 + .5 * Math.sin(t * 1.7 + c.p); g.save(); g.globalCompositeOperation = 'lighter'; glow(NEST.x + c.x, NEST.y + c.y - 4, c.r * 2.6, .5 + .4 * b, k.EMBER); g.restore(); }
      // своё перо: лежит в пепле, потом встаёт в веер
      const a = mix(-.32, turnOf(seat), q), px = mix(-88, ROOT.x + Math.cos(turnOf(seat)) * 46, q), py = mix(NEST.y - 6, ROOT.y + Math.sin(turnOf(seat)) * 46, q) - (reduced ? 0 : 40 * Math.sin(Math.PI * q)), l = mix(206, 268, q), tip = {x: px + Math.cos(a) * l * .62, y: py + Math.sin(a) * l * .62};
      if (on > 0) { g.save(); g.globalCompositeOperation = 'lighter'; const hit = Math.exp(-Math.pow((T - LIT - 120) / 220, 2)); glow(tip.x, tip.y, 150 + (reduced ? 0 : 130 * hit), .6 + (reduced ? 0 : .3 * hit)); g.restore(); }
      g.save(); g.translate(px, py); g.rotate(a + (reduced ? 0 : .02 * Math.sin(t * 1.3))); feather(l, [58, 34, 44].map((v, i) => mix(v, hue[i], T < 0 ? .2 : on)), 1, on * .3); if (on < 1) { g.globalAlpha = 1 - on; g.strokeStyle = rgb(hue.map(v => mix(v, 255, .3)), reduced ? .8 : .55 + .35 * Math.sin(now / 420)); g.lineWidth = 2.4; const w = l * .13; g.beginPath(); g.moveTo(0, 0); g.bezierCurveTo(l * .25, -w * 1.3, l * .7, -w * 1.5, l, -w * .3); g.stroke(); g.globalAlpha = 1; } g.restore();
      // передние сучья закрывают нижнюю часть гнезда
      g.strokeStyle = '#10060c'; for (const s of twigs) { const x = NEST.x - Math.cos(s.a) * s.r, y = NEST.y + 16 + Math.sin(s.a) * 30; g.lineWidth = s.w; g.beginPath(); g.moveTo(x - Math.cos(s.t) * s.l, y - Math.sin(s.t) * s.l); g.lineTo(x + Math.cos(s.t) * s.l, y + Math.sin(s.t) * s.l); g.stroke(); }
      if (T < 0) { burst = false; fell = 0; } else if (T >= LIT && !burst) { burst = true; sparks.burst(tip.x, tip.y, 34, {speed: 240, up: 90, tint: [255, 170, 90]}); sparks.burst(tip.x, tip.y, 16, {speed: 200, up: 60}); }
      if (q > 0 && q < 1 && now - fell > 60) { fell = now; sparks.burst(px, py, 3, {speed: 60, up: -40, life: 800, size: 1.8, tint: [255, 180, 100]}); }
      sparks.draw(now); if (T < 0) invite(tip.x, tip.y, now, 22, 74); g.restore();
    }
    return {
      lead: ['Коснитесь своего пера', 'Ваше перо уже в крыле'], hold: 2300, anchor: () => pct({x: 24, y: NEST.y - 46}),
      hit(px, py) { const p = units(px, py); return Math.abs(p.x - 10) < 150 && p.y > 104 && p.y < 262; }, backdrop, draw,
      // как на телевизоре: вспышка, взмах, мягкий звон
      sound(v) { const now = v.ctx.currentTime, lit = LIT / 1000; v.noise(now, .4, .03, 'bandpass', 500, 1700, .5, 1.1); v.boom(lit, .07); v.noise(now + RISE / 1000, 1.1, .024, 'bandpass', 420, 1500, .6, .9); [392, 494, 587, 784].forEach((n, q) => v.ping(n, now + lit + q * .13, .026, 1.8, .9)); v.tlink(seat, .6, lit + .6); }
    };
  };
})();
