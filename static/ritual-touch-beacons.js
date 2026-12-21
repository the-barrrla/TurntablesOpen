/* Касание в ритуале сбора, заставка «Сигнальные огни» (static/ritual-touch.js берёт предмет по заставке).
   На планшете — своя вершина: дальние хребты в дымке, на ближнем пике сторожевая башня с жаровней, над ней в небе
   ждёт тусклая точка — своё место. Пока не коснулись, дозорный высекает редкие искры цвета места. Касание: огниво,
   огонь занимается, поток искр поднимается к своей точке и зажигает там звезду — как на телевизоре. Звук — тот же:
   огниво, огонь, рог с вершины, «тлиньк», шорох искр.
   Фон — во весь экран: ночь над хребтами, северное сияние и звёзды, изредка падает звезда, три гряды уходят за края рамки, в долинах туман; от касания сияние вспыхивает, а зажжённая жаровня бросает тёплый отсвет на склоны. */
(function () {
  'use strict';
  (window.RitualTouch = window.RitualTouch || {}).beacons = function (k) {
    const {g, seat, reduced, hue, TAU, clamp, ease, out, mix, rgb, frame, units, pct, glow, invite, shade, silhouette, flame, rng} = k;
    const FLINT = [120, 310, 500], FIRE = 520, FLY = 820, FLY_LEN = 760, STAR = FLY + FLY_LEN;
    const BOWL = {x: 0, y: -44}, SKY = {x: 118, y: -262};
    const rand = rng(77 + seat), sparks = k.sparksOf();
    const stream = Array.from({length: 22}, (_, i) => ({d: i * 26, j: (rand() - .5) * 26, p: rand() * TAU, r: 1.6 + rand() * 1.6}));
    const range = (base, amp, seed) => { const r = rng(seed); const pts = []; for (let x = -340; x <= 340; x += 34) pts.push([x, base - amp * (.4 + r() * .6) * (1 - Math.abs(x) / 520)]); return pts; };
    const far = range(150, 120, 5), mid = range(210, 110, 9);
    let strike = 0;
    const curve = q => ({x: mix(mix(BOWL.x, 10, q), mix(10, SKY.x, q), q), y: mix(mix(BOWL.y - 30, -220, q), mix(-220, SKY.y, q), q)});

    function hills(pts, fill) { g.fillStyle = fill; g.beginPath(); g.moveTo(-340, 320); for (const [x, y] of pts) g.lineTo(x, y); g.lineTo(340, 320); g.closePath(); g.fill(); }
    function peak() { g.beginPath(); g.moveTo(-340, 320); g.lineTo(-200, 196); g.lineTo(-92, 118); g.lineTo(-30, 64); g.lineTo(24, 60); g.lineTo(84, 104); g.lineTo(190, 170); g.lineTo(340, 260); g.lineTo(340, 320); g.closePath(); }
    function tower() { g.beginPath(); g.moveTo(-30, 66); g.lineTo(-19, -26); g.lineTo(-30, -30); g.lineTo(30, -30); g.lineTo(19, -26); g.lineTo(30, 66); g.closePath(); }
    function bowl() { g.beginPath(); g.moveTo(-30, BOWL.y); g.quadraticCurveTo(0, BOWL.y + 24, 30, BOWL.y); g.closePath(); }

    // фон во весь экран: сияние и звёзды, падучая, гряды за краями рамки, туман в долинах, отсвет жаровни
    const Bk = k.back, bk = k.bg, skyStars = Bk.stars(81 + seat, 160), vale = Bk.mist(82, 10), VALE = Bk.haze([150, 168, 214], .24);
    const FAR = Bk.profile(far, 30, 4), MID = Bk.profile(mid, 26, 9);
    const PEAK = Bk.profile([[-640, 430], [-340, 320], [-200, 196], [-92, 118], [-30, 64], [24, 60], [84, 104], [190, 170], [340, 260], [640, 380]], 0, 0);
    function backdrop(now, T) {
      const {w, h} = Bk.size(), f = frame(), t = reduced ? 0 : now / 1000, y0 = Bk.at(0, 150).y;
      const lit = T < 0 ? 0 : reduced ? ease(T / 400) : ease((T - FIRE) / 380);
      const surge = T < 0 ? 0 : ease(T / 500) * (1 - ease((T - 1600) / 2600));
      Bk.fill([[0, '#02040c'], [.55, '#09112e'], [1, '#1b2654']], 0, y0);
      Bk.aurora(now, .45 + .5 * surge);
      skyStars(now, 0, y0, .9);
      if (!reduced) {
        const n = Math.floor(t / 7.5), q = (t / 7.5) % 1;
        if (q < .12) {
          const r = k.rng(900 + n), e = q / .12, len = 90 * f.s + w * .05, a = Math.sin(e * Math.PI);
          const hx = (.15 + r() * .6) * w + e * len, hy = (.05 + r() * .22) * h + e * len * .35;
          const l = bk.createLinearGradient(hx - len * .5, hy - len * .175, hx, hy);
          l.addColorStop(0, 'rgba(230,236,255,0)'); l.addColorStop(1, `rgba(230,236,255,${.75 * a})`);
          bk.strokeStyle = l; bk.lineWidth = 1.4; bk.beginPath(); bk.moveTo(hx - len * .5, hy - len * .175); bk.lineTo(hx, hy); bk.stroke();
        }
      }
      Bk.ridge(Bk.across(FAR), '#18223f');
      vale(now, Bk.at(0, 150).y, 100 * f.s, VALE, .6);
      Bk.ridge(Bk.across(MID), '#0e1630');
      vale(now, Bk.at(0, 205).y, 120 * f.s, VALE, .8);
      Bk.ridge(Bk.across(PEAK), '#060a15', `rgba(170,190,235,${.16 + .2 * lit})`);
      if (lit > 0) { bk.save(); bk.globalCompositeOperation = 'lighter'; const b = Bk.at(BOWL.x, BOWL.y); Bk.spot(k.EMBER, b.x, b.y, 360 * f.s, .2 * lit); bk.restore(); }
    }

    function draw(now, T) {
      const f = frame();
      g.save(); g.translate(f.x, f.y); g.scale(f.s, f.s); g.lineJoin = 'round';
      const fire = T < 0 ? 0 : reduced ? ease(T / 400) : ease((T - FIRE) / 380) * (1 + .25 * Math.exp(-Math.pow((T - FIRE - 380) / 160, 2)));
      const star = T < 0 ? 0 : reduced ? ease((T - 200) / 400) : ease((T - STAR) / 260);
      shade(0, 120, 430, .55, .7);
      // своё место в небе: тусклая точка, после касания — звезда
      g.save(); g.globalCompositeOperation = 'lighter';
      const wait = T < 0 ? (reduced ? .5 : .4 + .3 * Math.sin(now / 520)) : .5;
      glow(SKY.x, SKY.y, 16 + 10 * wait, .35 * wait * (1 - star));
      if (star > 0) {
        const tw = reduced ? 1 : .85 + .15 * Math.sin(now / 300), flash = reduced ? 0 : Math.exp(-Math.pow((T - STAR - 120) / 220, 2));
        glow(SKY.x, SKY.y, (50 + 90 * flash) * tw, .8 * star); glow(SKY.x, SKY.y, 16 * tw, star, k.WHITE);
        g.strokeStyle = rgb(hue.map(v => mix(v, 255, .5)), .7 * star); g.lineWidth = 1.8;
        const L = (30 + 50 * flash) * tw;
        g.beginPath(); g.moveTo(SKY.x - L, SKY.y); g.lineTo(SKY.x + L, SKY.y); g.moveTo(SKY.x, SKY.y - L); g.lineTo(SKY.x, SKY.y + L); g.stroke();
        if (!reduced) { const w = (T - STAR) / 900; if (w > 0 && w < 1) { g.strokeStyle = rgb(hue.map(v => mix(v, 255, .4)), .6 * (1 - w)); g.beginPath(); g.arc(SKY.x, SKY.y, 14 + out(w) * 70, 0, TAU); g.stroke(); } }
      } else { g.fillStyle = `rgba(230,236,255,${.5 * wait})`; g.beginPath(); g.arc(SKY.x, SKY.y, 2.2, 0, TAU); g.fill(); }
      g.restore();
      // хребты в дымке, дальние светлее
      hills(far, '#18223f'); hills(mid, '#0e1630');
      g.save(); g.globalCompositeOperation = 'lighter'; glow(-120, 190, 220, .07, k.tinted([150, 170, 220])); glow(160, 214, 200, .06, k.tinted([150, 170, 220])); g.restore();
      // свет огня на пике и башне
      g.save(); g.globalCompositeOperation = 'lighter'; glow(BOWL.x, BOWL.y, 260, .35 * Math.min(1, fire)); g.restore();
      silhouette(peak, '#060a15', `rgba(170,190,235,${.22 + .22 * Math.min(1, fire)})`, 2);
      silhouette(tower, '#05070e', `rgba(170,190,235,${.26 + .3 * Math.min(1, fire)})`, 2);
      g.fillStyle = 'rgba(0,0,0,.6)'; g.fillRect(-3, 6, 6, 18);        // бойница
      // жаровня: угли цвета места тлеют; дозорный иногда высекает искру
      silhouette(bowl, '#04050a', `rgba(190,200,235,${.3 + .3 * Math.min(1, fire)})`, 2);
      g.save(); g.globalCompositeOperation = 'lighter';
      glow(BOWL.x, BOWL.y + 2, 26, T < 0 ? (reduced ? .3 : .22 + .12 * Math.sin(now / 520)) : .3, k.tinted(hue));
      g.restore();
      if (T < 0 && !reduced && now - strike > 2600) { strike = now; sparks.burst(BOWL.x + 6, BOWL.y - 4, 6, {speed: 110, life: 420, up: 10, size: 1.8, tint: hue}); }
      if (T >= 0 && !reduced) FLINT.forEach((t, i) => { if (T >= t && !sparks['f' + i]) { sparks['f' + i] = true; sparks.burst(BOWL.x + 6, BOWL.y - 4, 9, {speed: 150, life: 420, up: 10, size: 2, tint: [255, 214, 150]}); } });
      flame(BOWL.x, BOWL.y + 2, 96, now, Math.min(1.2, fire), seat);
      // поток искр поднимается к своему месту в небе
      if (T >= FLY && !reduced) {
        g.save(); g.globalCompositeOperation = 'lighter';
        for (const s of stream) {
          const q = (T - FLY - s.d) / FLY_LEN;
          if (q <= 0 || q >= 1.08) continue;
          const p = curve(Math.min(1, q)), o = q > 1 ? 1 - (q - 1) / .08 : Math.min(1, q * 4);
          const x = p.x + Math.sin(q * 9 + s.p) * s.j * (1 - q), y = p.y;
          glow(x, y, s.r * 7, .8 * o); glow(x, y, s.r * 2, o, k.WHITE);
        }
        g.restore();
      }
      sparks.draw(now);
      if (T < 0) invite(BOWL.x, BOWL.y - 10, now, 18, 64);
      g.restore();
    }

    return {
      lead: ['Коснитесь своего огня', 'Ваш огонь зажжён'],
      hold: 2300,
      anchor: () => pct({x: 0, y: -40}),
      hit(px, py) { const p = units(px, py); return Math.abs(p.x) < 64 && p.y > -130 && p.y < 70; },
      backdrop,
      draw,
      // как на телевизоре: огниво, огонь занимается, рог отвечает с вершины, «тлиньк», искры уходят вверх
      sound(v) {
        const now = v.ctx.currentTime, fire = FIRE / 1000;
        FLINT.forEach(t => v.noise(now + t / 1000, .05, .03, 'bandpass', 3600, 2200, .15, 3));
        v.noise(now + fire, .9, .08, 'lowpass', 220, 1500, .35);
        v.boom(fire, .05);
        v.pad([196, 293.7], fire + .12, .25, .45, 1.1, .02);
        v.tlink(seat, .9, fire + .1);
        v.noise(now + FLY / 1000, .9, .016, 'bandpass', 1600, 5200, .4, 1.3);
      }
    };
  };
})();
