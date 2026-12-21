/* Касание в ритуале сбора, заставка «Логово дракона» (static/ritual-touch.js берёт предмет по заставке).
   На планшете — горы в тумане, огромная низкая луна, на дальней скале спит дракон и дышит дымом. На краю утёса стоит
   свой факел, ещё тёмный: обмотка чуть тлеет цветом места. Касание: искра, факел вспыхивает огнём цвета места, свет
   ложится на утёс, искры уходят вверх; дракон во сне выдыхает облачко дыма — но не просыпается, пока не придут все.
   Звук — тот же, что на телевизоре: огонь занимается, «тлиньк», далёкий гул.
   Фон — во весь экран: ночь с багровым краем у гор, ореол луны шире рамки, две гряды уходят за края рамки, в долинах дымка, из долины поднимаются редкие искры; от касания на утёсе разгорается тёплый отсвет. */
(function () {
  'use strict';
  (window.RitualTouch = window.RitualTouch || {}).dragon = function (k) {
    const {g, seat, count, reduced, hue, HUES, TAU, clamp, ease, out, mix, rgb, frame, units, pct, arrived, glow, invite, shade, silhouette, flame, rng} = k;
    const LIT = 360, HEAD = {x: -64, y: 70}, MOON = {x: 96, y: -96, r: 200}, DRAGON = {x: 200, y: 112};
    const sparks = k.sparksOf(), smoke = [];
    let ember = 0, puff = 0;

    function cliff() { g.beginPath(); g.moveTo(-340, 140); g.lineTo(-180, 150); g.lineTo(-90, 164); g.lineTo(-20, 170); g.lineTo(6, 186); g.lineTo(24, 240); g.lineTo(40, 330); g.lineTo(-340, 330); g.closePath(); }
    // дальняя скала: низкий широкий уступ с плоской вершиной
    function rock() { g.beginPath(); g.moveTo(70, 330); g.lineTo(96, 196); g.lineTo(124, 142); g.lineTo(170, 128); g.lineTo(300, 126); g.lineTo(340, 140); g.lineTo(340, 330); g.closePath(); }
    // спящий дракон лежит вдоль уступа мордой влево: длинная шея, голова на краю, сложенное крыло горбом с шипами,
    // хвост свисает со скалы; `b` — дыхание
    function dragonShape(b) {
      const {x, y} = DRAGON;
      g.beginPath();
      g.moveTo(x - 92, y + 4);                                               // кончик морды
      g.lineTo(x - 70, y - 8); g.lineTo(x - 58, y - 12); g.lineTo(x - 46, y - 24); g.lineTo(x - 50, y - 12);      // рог
      g.quadraticCurveTo(x - 26, y - 14, x - 8, y - 26 * b);                  // шея
      g.lineTo(x + 6, y - 30 * b); g.lineTo(x + 18, y - 70 * b); g.lineTo(x + 30, y - 40 * b); g.lineTo(x + 48, y - 62 * b); g.lineTo(x + 58, y - 36 * b); g.lineTo(x + 76, y - 48 * b); g.lineTo(x + 82, y - 28 * b);      // крыло горбом
      g.quadraticCurveTo(x + 106, y - 20 * b, x + 116, y - 2);              // круп
      g.quadraticCurveTo(x + 132, y + 8, x + 138, y + 40); g.quadraticCurveTo(x + 142, y + 70, x + 124, y + 90); g.lineTo(x + 130, y + 76); g.quadraticCurveTo(x + 132, y + 30, x + 110, y + 14);      // хвост вниз по скале
      g.lineTo(x - 40, y + 14); g.quadraticCurveTo(x - 70, y + 14, x - 92, y + 4); g.closePath();
    }

    // фон во весь экран: небо, ореол луны, гряды гор за краями рамки, дымка, искры из долины, утёсы до низа
    const Bk = k.back, bk = k.bg, skyStars = Bk.stars(51 + seat, 120), vale = Bk.mist(52, 9), VALE = Bk.haze([150, 150, 205], .26);
    const EMBERS = Bk.motes(53, 20, {move: 'rise', speed: .025, sway: .02, size: 1.6, color: [255, 150, 96], alpha: .4, glow: 5, twinkle: .6});
    const FAR = Bk.profile([[-340, 90], [-250, 40], [-170, 84], [-80, 20], [10, 80], [80, 60], [140, 110], [340, 70]], 30, 5);
    const BACK = Bk.profile([[-340, 30], [-200, -10], [-60, 20], [60, -20], [200, 26], [340, 0]], 40, 6);
    const LEDGE = Bk.profile([[-340, 140], [-180, 150], [-90, 164], [-20, 170], [6, 186], [24, 240], [40, 330], [55, 380], [70, 330], [96, 196], [124, 142], [170, 128], [300, 126], [340, 140]], 16, 2);
    function backdrop(now, T) {
      const {w, h} = Bk.size(), f = frame(), y0 = f.y + 110 * f.s;
      const roar = T < 0 ? 0 : ease(T / 600) * (1 - ease((T - 1800) / 2600));
      Bk.fill([[0, '#070510'], [.45, '#190f22'], [.8, '#3a1b2b'], [1, '#5a2a33']], 0, y0);
      skyStars(now, 0, y0 - 140 * f.s, .8);
      const m = Bk.at(MOON.x, MOON.y);
      bk.save(); bk.globalCompositeOperation = 'lighter'; Bk.spot(k.tinted([200, 210, 248]), m.x, m.y, MOON.r * 3 * f.s, .14); bk.restore();
      Bk.ridge(Bk.across(BACK), '#1a1530');
      vale(now, f.y + 60 * f.s, 90 * f.s, VALE, .55);
      Bk.ridge(Bk.across(FAR), '#121a32');
      vale(now, y0 + 10 * f.s, 110 * f.s, VALE, .8);
      bk.save(); bk.globalCompositeOperation = 'lighter'; EMBERS(now, 0, y0 + 40 * f.s, 1 + roar); bk.restore();
      Bk.ridge(Bk.across(LEDGE), '#05070d', 'rgba(170,186,230,.12)');
      if (roar > 0) { bk.save(); bk.globalCompositeOperation = 'lighter'; const p = Bk.at(HEAD.x, HEAD.y); Bk.spot(k.EMBER, p.x, p.y, 280 * f.s, .22 * roar); bk.restore(); }
    }

    function draw(now, T) {
      const f = frame();
      g.save(); g.translate(f.x, f.y); g.scale(f.s, f.s); g.lineJoin = 'round'; g.lineCap = 'round';
      const lit = T < 0 ? 0 : reduced ? ease(T / 300) : ease((T - LIT) / 300) * (1 + .3 * Math.exp(-Math.pow((T - LIT - 300) / 160, 2)));
      shade(0, 40, 440, .5, .8);
      // луна в дымке
      g.save(); g.globalCompositeOperation = 'lighter';
      glow(MOON.x, MOON.y, MOON.r * 1.9, .2, k.tinted([200, 214, 250]));
      const disc = g.createRadialGradient(MOON.x - 40, MOON.y - 50, 20, MOON.x, MOON.y, MOON.r);
      disc.addColorStop(0, 'rgba(226,232,250,.26)'); disc.addColorStop(.8, 'rgba(190,204,240,.18)'); disc.addColorStop(1, 'rgba(190,204,240,.04)');
      g.fillStyle = disc; g.beginPath(); g.arc(MOON.x, MOON.y, MOON.r, 0, TAU); g.fill();
      g.restore();
      // дальние горы
      g.fillStyle = '#121a32'; g.beginPath(); g.moveTo(-340, 330); g.lineTo(-340, 90); g.lineTo(-250, 40); g.lineTo(-170, 84); g.lineTo(-80, 20); g.lineTo(10, 80); g.lineTo(80, 60); g.lineTo(140, 110); g.lineTo(340, 70); g.lineTo(340, 330); g.closePath(); g.fill();
      g.save(); g.globalCompositeOperation = 'lighter'; for (let i = 0; i < 5; i++) glow(-280 + i * 140, 120, 140, .08, k.tinted([150, 170, 220])); g.restore();
      // скала со спящим драконом: дышит, из ноздрей поднимается дым
      silhouette(rock, '#070a14', 'rgba(170,186,230,.24)', 2);
      const breath = reduced ? 1 : 1 + .04 * Math.sin(now / 1800);
      silhouette(() => dragonShape(breath), '#05070e', 'rgba(190,204,240,.36)', 2);
      if (!reduced) {
        if (now - puff > 2200 || (T >= 900 && !smoke.big)) {
          const big = T >= 900 && !smoke.big; if (big) smoke.big = true;
          puff = now; for (let i = 0; i < (big ? 9 : 4); i++) smoke.push({t0: now + i * 80, x: DRAGON.x - 92, y: DRAGON.y, r: big ? 12 : 7, life: big ? 2600 : 2000});
        }
        for (let i = smoke.length - 1; i >= 0; i--) {
          const s = smoke[i], a = (now - s.t0) / s.life;
          if (a >= 1) { smoke.splice(i, 1); continue; }
          if (a < 0) continue;
          g.fillStyle = `rgba(170,182,214,${.16 * (1 - a)})`; g.beginPath(); g.arc(s.x - a * 30, s.y - a * 90, s.r + a * 26, 0, TAU); g.fill();
        }
      }
      // факелы пришедших — дальше по краю утёса
      let j = 0;
      for (let i = 0; i < count; i++) {
        if (i === seat) continue;
        const x = -150 - j * 50, y = 140 + j * 2; j++;
        if (x < -330) break;
        g.strokeStyle = '#05060c'; g.lineWidth = 4; g.beginPath(); g.moveTo(x, y + 6); g.lineTo(x + 2, y - 36); g.stroke();
        if (arrived.has(i)) flame(x + 2, y - 36, 26, now, 1, i, HUES[i % HUES.length]);
      }
      // свет факела на утёсе
      g.save(); g.globalCompositeOperation = 'lighter'; glow(HEAD.x, HEAD.y + 30, 240, .4 * Math.min(1, lit)); g.restore();
      silhouette(cliff, '#05070d', `rgba(170,186,230,${.26 + .3 * Math.min(1, lit)})`, 2);
      // свой факел: древко, обмотка, огонь
      g.strokeStyle = '#05060c'; g.lineWidth = 7; g.beginPath(); g.moveTo(HEAD.x - 6, 170); g.lineTo(HEAD.x, HEAD.y + 8); g.stroke();
      g.strokeStyle = `rgba(190,200,235,${.3 + .3 * Math.min(1, lit)})`; g.lineWidth = 1.4; g.beginPath(); g.moveTo(HEAD.x - 2.5, 170); g.lineTo(HEAD.x + 3.5, HEAD.y + 8); g.stroke();
      silhouette(() => { g.beginPath(); g.ellipse(HEAD.x, HEAD.y + 2, 9, 15, .06, 0, TAU); }, '#0b0a0e', 'rgba(190,200,235,.4)', 1.6);
      g.save(); g.globalCompositeOperation = 'lighter';
      glow(HEAD.x, HEAD.y, 20, T < 0 ? (reduced ? .4 : .28 + .16 * Math.sin(now / 520)) : .3);
      g.restore();
      if (T >= 0 && !reduced && T < LIT + 40 && !sparks.struck) { sparks.struck = true; sparks.burst(HEAD.x, HEAD.y, 10, {speed: 140, life: 420, up: 10, size: 2, tint: [255, 214, 150]}); }
      flame(HEAD.x, HEAD.y - 2, 92, now, Math.min(1.25, lit), seat);
      if (lit > .5 && !reduced && now - ember > 160) { ember = now; sparks.burst(HEAD.x + (Math.random() - .5) * 10, HEAD.y - 40, 1, {speed: 40, life: 1300, up: 70, size: 1.6, dir: -Math.PI / 2, spread: 1}); }
      sparks.draw(now);
      if (T < 0) invite(HEAD.x, HEAD.y, now, 16, 60);
      g.restore();
    }

    return {
      lead: ['Коснитесь своего факела', 'Ваш факел горит'],
      hold: 2100,
      anchor: () => pct({x: HEAD.x, y: HEAD.y + 20}),
      hit(px, py) { const p = units(px, py); return Math.abs(p.x - HEAD.x) < 64 && p.y > HEAD.y - 70 && p.y < 180; },
      backdrop,
      draw,
      // как на телевизоре: огонь занимается, «тлиньк», далёкий гул
      sound(v) {
        const now = v.ctx.currentTime, lit = LIT / 1000;
        v.noise(now, .09, .02, 'lowpass', 340, 160, .7);
        v.noise(now + lit, .7, .036, 'bandpass', 500, 1400, .6, .9); v.tlink(seat, .75, lit + .12); v.boom(lit + .05, .06);
      }
    };
  };
})();
