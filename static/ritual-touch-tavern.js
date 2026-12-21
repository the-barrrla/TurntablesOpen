/* Касание в ритуале сбора, заставка «Ночная таверна» (static/ritual-touch.js берёт предмет по заставке).
   На планшете — своё окно таверны зимней ночью: тёмная стена, ставни, на подоконнике снег, падает снег. Стекло
   тёмное, в нём отражается луна, рама чуть светится цветом места. Касание: за стеклом чиркает огниво, окно
   наливается тёплым светом с оттенком цвета места, к окну подходит гость, свет падает на снег — как на телевизоре.
   Звук — тот же: огниво, лампа занимается, колокольчик над дверью, «тлиньк».
   Фон — во весь экран: зимняя ночь, над свесом крыша со снегом и труба с дымком, фасад тянется в стороны, дальше по нему окна — какие-то тёплые, внизу заснеженная улица, всюду падает снег; когда окно загорается, на снег под ним ложится тёплый свет. */
(function () {
  'use strict';
  (window.RitualTouch = window.RitualTouch || {}).tavern = function (k) {
    const {g, seat, reduced, hue, TAU, clamp, ease, out, mix, rgb, frame, units, pct, glow, invite, shade, silhouette, rng} = k;
    const FLINT = [120, 310, 500], CATCH = 560, COME = 950;
    const W = 92, TOP = -58, BOT = 112;                         // половина ширины окна, начало арки, низ
    const rand = rng(331 + seat), snow = Array.from({length: 70}, () => ({x: rand() * 680 - 340, y: rand() * 640 - 320, v: 14 + rand() * 22, w: rand() * TAU, r: .9 + rand() * 1.8}));
    const sparks = k.sparksOf();
    const warm = hue.map((v, i) => mix([255, 204, 138][i], v, .28));

    const opening = (d = 0) => { g.beginPath(); g.moveTo(-W - d, BOT + d); g.lineTo(-W - d, TOP); g.arc(0, TOP, W + d, Math.PI, 0); g.lineTo(W + d, BOT + d); g.closePath(); };
    function wall() {
      g.beginPath(); g.moveTo(-300, -214); g.lineTo(300, -214); g.lineTo(300, 300); g.lineTo(-300, 300); g.closePath();
    }

    // фон во весь экран: небо, крыша и труба, фасад с окнами в стороны, свес со снегом, улица, снегопад
    const Bk = k.back, bk = k.bg, skyStars = Bk.stars(71 + seat, 60), WARM = k.tinted(warm.map(Math.round));
    const FLAKES = Bk.motes(72, 110, {move: 'fall', speed: .045, sway: .02, size: 2.4, color: [228, 234, 250], alpha: .55});
    const opening2 = (x, y, ww, top, bot) => { bk.beginPath(); bk.moveTo(x - ww, y + bot); bk.lineTo(x - ww, y + top); bk.arc(x, y + top, ww, Math.PI, 0); bk.lineTo(x + ww, y + bot); bk.closePath(); };
    function backdrop(now, T) {
      const {w, h} = Bk.size(), f = frame(), t = reduced ? 0 : now / 1000;
      const lamp = T < 0 ? 0 : reduced ? ease(T / 400) : ease((T - CATCH) / 520);
      const eave = Bk.at(0, -236).y, street = Bk.at(0, 300).y;
      Bk.fill([[0, '#02040b'], [1, '#141b33']], 0, eave);
      skyStars(now, 0, eave - 20 * f.s, .55);
      bk.fillStyle = '#07080f'; bk.fillRect(0, eave, w, street - eave);
      bk.fillStyle = '#05060b'; bk.fillRect(0, eave, w, 22 * f.s);
      bk.fillStyle = 'rgba(214,226,246,.42)'; bk.beginPath(); bk.moveTo(0, eave);
      for (let x = 0; x <= w + 12; x += 12) bk.lineTo(x, eave - (4 + Math.sin(x / f.s * .07) * 2) * f.s);
      bk.lineTo(w + 12, eave); bk.closePath(); bk.fill();
      // окна по фасаду: тёмные с отблеском луны или тёплые
      for (const side of [-1, 1]) for (let i = 0; i < 6; i++) {
        const u = side * (440 + i * 300), p = Bk.at(u, 0);
        if (p.x < -100 * f.s || p.x > w + 100 * f.s) break;
        const ww = 66 * f.s, top = -40 * f.s, bot = 112 * f.s, on = (i + (side > 0 ? 1 : 0)) % 2 === 0;
        bk.save(); opening2(p.x, p.y, ww, top, bot); bk.clip();
        if (on) {
          const glowA = .55 + (reduced ? 0 : .05 * Math.sin(t * 3 + i));
          const lg = bk.createRadialGradient(p.x, p.y + 40 * f.s, 4, p.x, p.y + 20 * f.s, 160 * f.s);
          lg.addColorStop(0, `rgba(255,224,160,${glowA})`); lg.addColorStop(1, `rgba(150,74,28,${glowA * .6})`);
          bk.fillStyle = lg;
        } else { const ng = bk.createLinearGradient(p.x - ww, p.y + top - ww, p.x + ww, p.y + bot); ng.addColorStop(0, '#162038'); ng.addColorStop(1, '#060a16'); bk.fillStyle = ng; }
        bk.fillRect(p.x - ww, p.y + top - ww, ww * 2, bot - top + ww); bk.restore();
        bk.strokeStyle = '#04050a'; bk.lineWidth = Math.max(2, 6 * f.s); opening2(p.x, p.y, ww, top, bot); bk.stroke();
        bk.beginPath(); bk.moveTo(p.x, p.y + top - ww); bk.lineTo(p.x, p.y + bot); bk.moveTo(p.x - ww, p.y + 30 * f.s); bk.lineTo(p.x + ww, p.y + 30 * f.s); bk.lineWidth = Math.max(1.5, 4 * f.s); bk.stroke();
        if (on) { bk.save(); bk.globalCompositeOperation = 'lighter'; Bk.spot(k.EMBER, p.x, p.y + 30 * f.s, 190 * f.s, .22); bk.restore(); }
      }
      // улица в снегу
      const s0 = street - 30 * f.s, snow = bk.createLinearGradient(0, s0, 0, h);
      snow.addColorStop(0, 'rgba(26,34,56,0)'); snow.addColorStop(Math.min(.5, 40 * f.s / Math.max(1, h - s0)), 'rgba(26,34,56,.9)'); snow.addColorStop(1, '#0a0e1b');
      bk.fillStyle = snow; bk.fillRect(0, s0, w, h - s0);
      if (lamp > 0) { bk.save(); bk.globalCompositeOperation = 'lighter'; Bk.spot(WARM, f.x, street + 16 * f.s, 380 * f.s, .5 * lamp, .3); Bk.spot(k.EMBER, f.x, street + 10 * f.s, 200 * f.s, .25 * lamp, .3); bk.restore(); }
      FLAKES(now, 0, h);
    }

    function draw(now, T) {
      const f = frame();
      g.save(); g.translate(f.x, f.y); g.scale(f.s, f.s); g.lineJoin = 'round'; g.lineCap = 'round';
      const light = T < 0 ? 0 : reduced ? ease(T / 400) : ease((T - CATCH) / 520) * (T < CATCH + 300 ? .85 + .15 * Math.sin(T / 23) : 1);
      const come = T < 0 ? 0 : reduced ? 1 : ease((T - COME) / 620);
      shade(0, 30, 420, .6, .8);
      // стена и свес крыши со снегом: по краям уходят в ночь
      const side = g.createLinearGradient(-300, 0, 300, 0);
      side.addColorStop(0, 'rgba(7,8,15,0)'); side.addColorStop(.22, 'rgba(7,8,15,1)'); side.addColorStop(.78, 'rgba(7,8,15,1)'); side.addColorStop(1, 'rgba(7,8,15,0)');
      silhouette(wall, side, null);
      const fade = g.createLinearGradient(0, -214, 0, 300); fade.addColorStop(0, 'rgba(3,4,10,0)'); fade.addColorStop(.85, 'rgba(3,4,10,0)'); fade.addColorStop(1, 'rgba(3,4,10,.9)');
      const eave = g.createLinearGradient(-320, 0, 320, 0);
      eave.addColorStop(0, 'rgba(5,6,11,0)'); eave.addColorStop(.18, 'rgba(5,6,11,1)'); eave.addColorStop(.82, 'rgba(5,6,11,1)'); eave.addColorStop(1, 'rgba(5,6,11,0)');
      silhouette(() => { g.beginPath(); g.moveTo(-320, -214); g.lineTo(320, -214); g.lineTo(320, -236); g.lineTo(-320, -236); g.closePath(); }, eave, null);
      const cap = g.createLinearGradient(-320, 0, 320, 0);
      cap.addColorStop(0, 'rgba(214,226,246,0)'); cap.addColorStop(.2, 'rgba(214,226,246,.5)'); cap.addColorStop(.8, 'rgba(214,226,246,.5)'); cap.addColorStop(1, 'rgba(214,226,246,0)');
      g.fillStyle = cap; g.beginPath(); g.moveTo(-320, -236); for (let x = -320; x <= 320; x += 20) g.lineTo(x, -242 - Math.sin(x * .07) * 3); g.lineTo(320, -236); g.closePath(); g.fill();
      // свет из окна на стене
      g.save(); g.globalCompositeOperation = 'lighter';
      glow(0, 10, 330, .55 * light, k.tinted(warm.map(Math.round))); glow(0, 10, 200, .35 * light, k.EMBER);
      g.restore();
      // ставни, раскрытые в стороны
      for (const side of [-1, 1]) {
        silhouette(() => { g.beginPath(); const x0 = side * (W + 14), x1 = side * (W + 14 + 66); g.moveTo(x0, TOP - 40); g.lineTo(x1, TOP - 46); g.lineTo(x1, BOT + 6); g.lineTo(x0, BOT + 2); g.closePath(); }, '#090a12', `rgba(170,186,224,${.22 + .25 * light})`, 2);
        g.strokeStyle = `rgba(170,186,224,${.1 + .12 * light})`; g.lineWidth = 1.6;
        for (const y of [TOP - 6, BOT - 40]) { g.beginPath(); g.moveTo(side * (W + 20), y); g.lineTo(side * (W + 74), y - 4); g.stroke(); }
      }
      // стекло: тёмное с отражением луны — или налитое тёплым светом
      g.save(); opening(); g.clip();
      const night = g.createLinearGradient(-W, TOP - W, W, BOT); night.addColorStop(0, '#1a2440'); night.addColorStop(.5, '#0b1124'); night.addColorStop(1, '#060a16');
      g.fillStyle = night; g.fillRect(-W, TOP - W, W * 2, BOT - TOP + W);
      if (light < 1) { g.globalAlpha = .12 * (1 - light); g.fillStyle = '#c8d6ff'; g.beginPath(); g.moveTo(-W, 20); g.lineTo(-W + 50, TOP - W); g.lineTo(-W + 78, TOP - W); g.lineTo(-W, 70); g.closePath(); g.fill(); g.globalAlpha = 1; }
      if (light > 0) {
        const lamp = g.createRadialGradient(-20, 50, 6, 0, 10, 210);
        lamp.addColorStop(0, rgb([255, 246, 214], light)); lamp.addColorStop(.35, rgb(warm, light)); lamp.addColorStop(1, rgb(warm.map(v => v * .45), light));
        g.fillStyle = lamp; g.fillRect(-W, TOP - W, W * 2, BOT - TOP + W);
      }
      // гость подходит к окну и поднимает кружку: силуэт в профиль против света
      if (come > 0) {
        const y = mix(BOT + 90, 30, come), x = 30, lift = ease((T - COME - 500) / 500) * (reduced ? 0 : 1);
        g.fillStyle = `rgba(22,12,8,${.9 * light})`;
        g.beginPath();                                                      // голова в капюшоне, повёрнута к окну
        g.moveTo(x - 22, y - 30); g.quadraticCurveTo(x - 24, y - 66, x + 2, y - 70); g.quadraticCurveTo(x + 24, y - 68, x + 22, y - 44);
        g.lineTo(x + 28, y - 34); g.lineTo(x + 20, y - 30); g.quadraticCurveTo(x + 18, y - 18, x + 6, y - 16); g.closePath(); g.fill();
        g.beginPath();                                                      // плечи, одно ближе
        g.moveTo(x - 70, y + 80); g.quadraticCurveTo(x - 64, y - 18, x - 10, y - 20); g.quadraticCurveTo(x + 44, y - 16, x + 52, y + 80); g.closePath(); g.fill();
        g.save(); g.translate(x - 54, y + 30 - lift * 40); g.rotate(-.12 - lift * .2);         // кружка в руке
        g.fillRect(-12, -26, 24, 30); g.beginPath(); g.arc(-14, -12, 9, Math.PI / 2, Math.PI * 1.5); g.lineWidth = 5; g.strokeStyle = g.fillStyle; g.stroke();
        g.fillRect(-14, 0, 28, 22);
        g.restore();
      }
      g.restore();
      // огниво за стеклом
      if (T >= 0 && !reduced) FLINT.forEach((t, i) => { if (T >= t && !sparks['f' + i]) { sparks['f' + i] = true; sparks.burst(-26 + i * 8, 70, 7, {speed: 120, life: 360, up: -10, size: 1.6, tint: [255, 214, 150]}); } });
      // рама и переплёт
      g.strokeStyle = '#05060b'; g.lineWidth = 12; opening(); g.stroke();
      g.strokeStyle = `rgba(170,186,224,${.3 + .2 * light})`; g.lineWidth = 1.8; opening(7); g.stroke();
      g.strokeStyle = '#05060b'; g.lineWidth = 7;
      g.beginPath(); g.moveTo(0, TOP - W); g.lineTo(0, BOT); g.moveTo(-W, TOP); g.lineTo(W, TOP); g.moveTo(-W, 28); g.lineTo(W, 28); g.stroke();
      if (T < 0) {
        g.save(); g.globalCompositeOperation = 'lighter';
        g.strokeStyle = rgb(hue.map(v => mix(v, 255, .3)), reduced ? .45 : .26 + .2 * Math.sin(now / 520)); g.lineWidth = 3.4; opening(10); g.stroke();
        g.restore();
      }
      // подоконник со снегом
      silhouette(() => { g.beginPath(); g.moveTo(-W - 24, BOT + 4); g.lineTo(W + 24, BOT + 4); g.lineTo(W + 18, BOT + 20); g.lineTo(-W - 18, BOT + 20); g.closePath(); }, '#05060b', null);
      g.fillStyle = `rgba(${Math.round(mix(214, 255, light))},${Math.round(mix(226, 222, light))},${Math.round(mix(246, 180, light))},.62)`;
      g.beginPath(); g.moveTo(-W - 24, BOT + 4); g.quadraticCurveTo(-30, BOT - 8, 0, BOT - 4); g.quadraticCurveTo(50, BOT - 10, W + 24, BOT + 4); g.closePath(); g.fill();
      // снег у земли и низ стены уходит в темноту
      g.fillStyle = fade; g.fillRect(-300, -214, 600, 514);
      // падающий снег: у окна — тёплый
      for (const s of snow) {
        const y = ((s.y + (reduced ? 0 : now / 1000 * s.v) + 320) % 640) - 320, x = s.x + (reduced ? 0 : Math.sin(now / 1600 + s.w) * 14);
        const near = light * Math.max(0, 1 - Math.hypot(x, y - 20) / 230);
        g.fillStyle = `rgba(${Math.round(mix(220, 255, near))},${Math.round(mix(230, 214, near))},${Math.round(mix(255, 160, near))},${.45 + .45 * near})`;
        g.beginPath(); g.arc(x, y, s.r, 0, TAU); g.fill();
      }
      sparks.draw(now);
      if (T < 0) invite(0, 10, now, 40, 120);
      g.restore();
    }

    return {
      lead: ['Коснитесь своего окна', 'В вашем окне зажёгся свет'],
      hold: 2200,
      anchor: () => pct({x: 0, y: 10}),
      hit(px, py) { const p = units(px, py); return Math.abs(p.x) < W + 20 && p.y > TOP - W - 10 && p.y < BOT + 20; },
      backdrop,
      draw,
      // как на телевизоре: огниво трижды, лампа занимается, колокольчик над дверью, «тлиньк»
      sound(v) {
        const now = v.ctx.currentTime, lit = CATCH / 1000;
        FLINT.forEach(t => v.noise(now + t / 1000, .05, .03, 'bandpass', 3800, 2300, .15, 3));
        v.noise(now + lit, .5, .06, 'lowpass', 280, 1300, .3);
        v.ping(1568, now + lit + .03, .03, 1.2, .5); v.ping(3136, now + lit + .03, .011, .7, .5);
        v.tlink(seat, .9, lit + .16);
      }
    };
  };
})();
