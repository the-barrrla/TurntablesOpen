/* Касание в ритуале сбора, заставка «Котёл алхимика» (static/ritual-touch.js берёт предмет по заставке).
   На планшете — холм ночью, сосны в тумане, котёл на последних углях: чёрный силуэт, внутри свет. Над ним с ветки
   свисает своя склянка — пустая, с бликом цвета места. Над котлом уже вьётся дым цветов пришедших. Касание: склянка
   наполняется цветом места, капля падает в котёл, свет вспыхивает, и поднимается завеса цветного дыма — как на
   телевизоре. Звук — тот же: звон стекла, всплеск, бульканье, «тлиньк».
   Фон — во весь экран: ночное небо со звёздами, сосны в тумане тянутся за края рамки, котёл стоит на вершине холма, внизу стелется туман, от углей на земле тёплый отсвет; когда капля падает в котёл, отсвет на миг окрашивается цветом места. */
(function () {
  'use strict';
  (window.RitualTouch = window.RitualTouch || {}).cauldron = function (k) {
    const {g, seat, count, reduced, hue, HUES, TAU, clamp, ease, out, mix, rgb, frame, units, pct, arrived, glow, invite, shade, silhouette} = k;
    const FILL = 620, DROP = 660, LAND = 1060;
    const VIAL = {x: -14, y: -118, r: 30}, POT = {x: 0, y: 160}, SURFACE = POT.y - 6;
    const sparks = k.sparksOf();

    function branch() {
      g.beginPath(); g.moveTo(-340, -258); g.quadraticCurveTo(-150, -282, 40, -236); g.quadraticCurveTo(120, -218, 200, -232);
      g.lineTo(204, -226); g.quadraticCurveTo(120, -208, 40, -224); g.quadraticCurveTo(-150, -264, -340, -236); g.closePath();
    }
    function twigs() {
      g.beginPath(); g.moveTo(-180, -266); g.quadraticCurveTo(-200, -300, -230, -312); g.moveTo(90, -224); g.quadraticCurveTo(120, -260, 150, -270); g.moveTo(-60, -252); g.quadraticCurveTo(-50, -290, -20, -306);
    }
    function flask() { g.beginPath(); g.arc(VIAL.x, VIAL.y, VIAL.r, -Math.PI / 2 + .42, -Math.PI / 2 - .42 + TAU); g.lineTo(VIAL.x - 9, VIAL.y - VIAL.r - 26); g.lineTo(VIAL.x + 9, VIAL.y - VIAL.r - 26); g.closePath(); }
    function pot() {
      g.beginPath(); g.moveTo(-118, POT.y - 8); g.quadraticCurveTo(-160, POT.y + 46, -96, POT.y + 104); g.lineTo(96, POT.y + 104); g.quadraticCurveTo(160, POT.y + 46, 118, POT.y - 8); g.closePath();
    }
    // завеса дыма: несколько волнистых лент, поднимаются и колышутся
    function veil(col, level, t, seed) {
      if (level <= 0) return;
      const spr = k.tinted(col.map(v => Math.round(mix(v, 255, .15))));
      g.save(); g.globalCompositeOperation = 'lighter';
      for (let j = 0; j < 4; j++) {
        const top = mix(SURFACE, -300, level);
        for (let y = SURFACE; y > top; y -= 14) {
          const h = (SURFACE - y) / 450, x = Math.sin(y * .018 + t * .9 + j * 1.7 + seed) * (14 + h * 70) + (j - 1.5) * 18 * h;
          const a = .16 * (1 - h) * Math.min(1, (y - top) / 60);
          glow(x, y, 26 + h * 50, a, spr);
        }
      }
      g.restore();
    }

    // фон во весь экран: небо, дальние холмы, сосны в тумане за краями рамки, вершина холма, отсвет углей
    const Bk = k.back, bk = k.bg, skyStars = Bk.stars(101 + seat, 120), fogs = Bk.mist(102, 10), FOG = Bk.haze([150, 176, 220], .24), HUE = k.tinted(hue);
    const PINES = Array.from({length: 22}, (_, i) => { const r = k.rng(1030 + i), side = i % 2 ? 1 : -1; return {u: side * (300 + r() * 620), h: 150 + r() * 170, w: 46 + r() * 40, z: i % 3 ? 1 : 0}; });
    const HILLS = u => 196 + 30 * Math.sin(u * .004 + 1) + 14 * Math.sin(u * .013), HILL = u => 298 + Math.pow(u / 600, 2) * 130;
    function pine(x, base, hh, ww) {
      bk.beginPath(); bk.moveTo(x, base - hh);
      for (let i = 1; i <= 5; i++) { bk.lineTo(x + ww * i / 5, base - hh + hh * i / 5.5); bk.lineTo(x + ww * i / 12, base - hh + hh * i / 5.5); }
      bk.lineTo(x + ww * .08, base); bk.lineTo(x - ww * .08, base);
      for (let i = 5; i >= 1; i--) { bk.lineTo(x - ww * i / 12, base - hh + hh * i / 5.5); bk.lineTo(x - ww * i / 5, base - hh + hh * i / 5.5); }
      bk.closePath(); bk.fill();
    }
    function backdrop(now, T) {
      const {w, h} = Bk.size(), f = frame(), t = reduced ? 0 : now / 1000, y0 = Bk.at(0, 220).y;
      const splash = T < LAND ? 0 : reduced ? .6 : ease((T - LAND) / 200) * (1 - ease((T - LAND - 200) / 1800));
      Bk.fill([[0, '#03040d'], [.55, '#070b20'], [1, '#10203f']], 0, y0);
      skyStars(now, 0, y0 - 80 * f.s, .85);
      Bk.ridge(Bk.across(HILLS), '#0a1226');
      for (const z of [0, 1]) {
        bk.fillStyle = z ? 'rgba(12,20,36,.85)' : 'rgba(18,28,48,.6)';
        for (const p of PINES) if (p.z === z) { const base = Bk.at(p.u, z ? HILL(p.u) + 6 : 240); const sc = f.s * (z ? 1 : .7); pine(base.x, base.y, p.h * sc, p.w * sc); }
        fogs(now, Bk.at(0, z ? 250 : 210).y, (z ? 120 : 90) * f.s, FOG, z ? .8 : .6);
      }
      Bk.ridge(Bk.across(HILL), '#04060c', 'rgba(150,170,214,.14)');
      bk.save(); bk.globalCompositeOperation = 'lighter';
      const e = Bk.at(POT.x, POT.y + 136), fl = reduced ? 1 : .85 + .15 * Math.sin(t * 1.4);
      Bk.spot(k.EMBER, e.x, e.y, 300 * f.s, .2 * fl, .45);
      if (splash > 0) Bk.spot(HUE, e.x, e.y - 60 * f.s, 380 * f.s, .3 * splash, .6);
      bk.restore();
    }

    function draw(now, T) {
      const f = frame();
      g.save(); g.translate(f.x, f.y); g.scale(f.s, f.s); g.lineJoin = 'round'; g.lineCap = 'round';
      const t = reduced ? 0 : now / 1000;
      const fill = T < 0 ? 0 : reduced ? ease(T / 400) : ease(T / FILL);
      const landed = T < 0 ? 0 : reduced ? 1 : ease((T - LAND) / 300);
      const smoke = T < 0 ? 0 : reduced ? .8 : ease((T - LAND) / 1300) * .9;
      shade(0, 40, 430, .6, .85);
      // сосны в тумане
      for (const [x, h, w] of [[-250, 260, 70], [250, 300, 80], [190, 200, 50], [-190, 210, 56]]) {
        g.fillStyle = 'rgba(12,20,36,.8)'; g.beginPath(); g.moveTo(x, 300 - h); for (let i = 1; i <= 5; i++) { g.lineTo(x + w * i / 5, 300 - h + h * i / 5.5); g.lineTo(x + w * i / 12, 300 - h + h * i / 5.5); } for (let i = 5; i >= 1; i--) { g.lineTo(x - w * i / 12, 300 - h + h * i / 5.5); g.lineTo(x - w * i / 5, 300 - h + h * i / 5.5); } g.closePath(); g.fill();
      }
      g.save(); g.globalCompositeOperation = 'lighter'; for (let i = 0; i < 5; i++) glow(-260 + i * 130, 210, 140, .07, k.tinted([150, 176, 220])); g.restore();
      // дым пришедших
      for (let i = 0; i < count; i++) if (i !== seat && arrived.has(i)) veil(HUES[i % HUES.length], .75, t, i * 2.3);
      // угли и свет из котла
      g.save(); g.globalCompositeOperation = 'lighter';
      glow(POT.x, POT.y + 110, 150, reduced ? .4 : .3 + .1 * Math.sin(now / 700), k.EMBER);
      glow(POT.x, SURFACE, 150, .22 + .5 * landed * (1 - .5 * ease((T - LAND - 300) / 900)), landed > 0 ? k.SOFT : k.EMBER);
      g.restore();
      silhouette(pot, '#04050a', 'rgba(170,186,230,.3)', 2.2);
      g.save(); g.globalCompositeOperation = 'lighter';
      const surf = landed > 0 ? hue.map(v => mix(v, 255, .3)) : [255, 170, 100];
      g.fillStyle = rgb(surf, .28 + .4 * landed); g.beginPath(); g.ellipse(POT.x, SURFACE, 112, 14, 0, 0, TAU); g.fill();
      g.restore();
      silhouette(() => { g.beginPath(); g.ellipse(POT.x, POT.y - 8, 122, 16, 0, 0, TAU); g.ellipse(POT.x, POT.y - 8, 110, 12, 0, 0, TAU); }, '#05060b', 'rgba(170,186,230,.3)', 2);
      for (const x of [-80, 80]) silhouette(() => { g.beginPath(); g.moveTo(x - 6, POT.y + 100); g.lineTo(x * 1.25, POT.y + 140); g.lineTo(x * 1.25 + (x > 0 ? 8 : -8), POT.y + 140); g.lineTo(x + 6, POT.y + 100); g.closePath(); }, '#04050a', null);
      // всплеск: кольцо света по поверхности
      if (T >= LAND && !reduced) {
        const w = (T - LAND) / 800;
        if (w < 1) { g.strokeStyle = rgb(hue.map(v => mix(v, 255, .4)), .7 * (1 - w)); g.lineWidth = 2.4; g.beginPath(); g.ellipse(POT.x, SURFACE, 10 + out(w) * 100, (10 + out(w) * 100) * .13, 0, 0, TAU); g.stroke(); }
        if (!sparks.splash) { sparks.splash = true; sparks.burst(POT.x, SURFACE, 18, {speed: 200, life: 700, up: -60, dir: -Math.PI / 2, spread: 1.6, tint: hue}); }
      }
      veil(hue, smoke, t, seat * 2.3);
      // ветка и склянка на нитке
      silhouette(branch, '#04060b', 'rgba(150,170,214,.26)', 2);
      g.strokeStyle = '#04060b'; g.lineWidth = 5; twigs(); g.stroke();
      const sway = reduced ? 0 : Math.sin(now / 1700) * .05 + (T >= DROP && T < DROP + 500 ? Math.sin((T - DROP) / 80) * .04 * (1 - (T - DROP) / 500) : 0);
      g.save(); g.translate(VIAL.x, -236); g.rotate(sway); g.translate(-VIAL.x, 236);
      g.strokeStyle = 'rgba(190,200,230,.5)'; g.lineWidth = 1.4; g.beginPath(); g.moveTo(VIAL.x, -236); g.lineTo(VIAL.x, VIAL.y - VIAL.r - 30); g.stroke();
      // жидкость поднимается со дна
      g.save(); flask(); g.clip();
      g.fillStyle = 'rgba(14,18,30,.75)'; g.fillRect(VIAL.x - 40, VIAL.y - 70, 80, 110);
      if (fill > 0) {
        const lv = mix(VIAL.y + VIAL.r, VIAL.y - VIAL.r * .55, fill), l = g.createLinearGradient(0, lv, 0, VIAL.y + VIAL.r);
        l.addColorStop(0, rgb(hue.map(v => mix(v, 255, .45)))); l.addColorStop(1, rgb(hue.map(v => v * .7)));
        g.fillStyle = l; g.fillRect(VIAL.x - 40, lv, 80, VIAL.y + VIAL.r - lv);
      }
      g.restore();
      g.save(); g.globalCompositeOperation = 'lighter'; if (fill > 0) glow(VIAL.x, VIAL.y + 6, 70, .55 * fill); g.restore();
      g.strokeStyle = 'rgba(210,222,255,.62)'; g.lineWidth = 2.2; flask(); g.stroke();
      g.fillStyle = '#3a2a1c'; g.fillRect(VIAL.x - 10, VIAL.y - VIAL.r - 34, 20, 10);
      g.save(); g.globalCompositeOperation = 'lighter';
      g.strokeStyle = rgb(hue.map(v => mix(v, 255, .5)), T < 0 ? (reduced ? .6 : .4 + .3 * Math.sin(now / 520)) : .5); g.lineWidth = 3;
      g.beginPath(); g.arc(VIAL.x, VIAL.y, VIAL.r - 7, -2.6, -1.9); g.stroke();
      g.restore();
      g.restore();
      // капля падает из склянки в котёл
      if (T >= DROP && T < LAND && !reduced) {
        const q = clamp((T - DROP) / (LAND - DROP)), y = mix(VIAL.y + VIAL.r, SURFACE, q * q);
        g.save(); g.globalCompositeOperation = 'lighter'; glow(VIAL.x * (1 - q), y, 22, .9); glow(VIAL.x * (1 - q), y, 6, 1, k.WHITE); g.restore();
      }
      sparks.draw(now);
      if (T < 0) invite(VIAL.x, VIAL.y, now, 34, 84);
      g.restore();
    }

    return {
      lead: ['Коснитесь своей склянки', 'Ваша склянка в котле'],
      hold: 2400,
      anchor: () => pct(VIAL),
      hit(px, py) { const p = units(px, py); return Math.hypot(p.x - VIAL.x, p.y - VIAL.y) < 56; },
      backdrop,
      draw,
      // как на телевизоре: звон стекла, капля падает, всплеск и бульканье, «тлиньк»
      sound(v) {
        const now = v.ctx.currentTime, land = LAND / 1000;
        v.ping(1320, now + .08, .014, .7, .8); v.ping(1760, now + .24, .01, .7, .8);
        v.boom(land, .07); v.noise(now + land, .7, .02, 'lowpass', 800, 220, .7);
        for (let i = 0; i < 3; i++) v.ping(220 * Math.pow(1.19, i + seat % 3), now + land + .12 + i * .12, .016, .22, .7);
        v.tlink(seat, .75, land + .18);
      }
    };
  };
})();
