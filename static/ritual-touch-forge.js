/* Касание в ритуале сбора, заставка «Кузница» (static/ritual-touch.js берёт предмет по заставке).
   На планшете — свой тигель на цепях в тёмном зале под горой; от него вниз идёт жёлоб к закрытой форме, под формой
   дышат угли. Фон — сам зал во весь экран, как на телевизоре: тьма, к полу тёплый отсвет, по краям вдали в дымке два
   огненных водопада, от пола поднимаются пепел и искры, ползёт тёмный дым. Край тигля чуть калится цветом места. Касание: тигель
   раскаляется, наклоняется, и металл цвета места бежит по жёлобу в форму, у входа брызжут искры, швы формы светятся —
   как на телевизоре, а в зале раздуваются угли. Звук — тот же: огонь берёт тигель, скрип наклона, струя, удар, «тлиньк». */
(function () {
  'use strict';
  (window.RitualTouch = window.RitualTouch || {}).forge = function (k) {
    const {g, seat, reduced, hue, TAU, clamp, ease, out, mix, rgb, frame, units, pct, glow, invite, shade, silhouette, rng} = k;
    const HEAT = 650, TIP = 650, TIP_LEN = 320, POUR = 940, POUR_LEN = 900, IN = POUR + POUR_LEN;
    const PIVOT = {x: -96, y: -168};                     // ось тигля — между цепями
    const GUTTER = [{x: -20, y: -112}, {x: 168, y: 104}], SPRUE = {x: 168, y: 118}, MOULD = {x: 60, y: 118, w: 220, h: 92};
    const hot = hue.map(v => mix(v, 255, .25)), sparks = k.sparksOf(), rand = rng(7 + seat);

    // ---- фон: зал под горой ----
    const bg = k.bg, EMBER = k.EMBER, HOT = k.sprite('255,150,70');
    const SMOKE = (() => {        // тёмный клуб дыма: мягкое пятно без светлой середины
      const c = document.createElement('canvas'); c.width = c.height = 64;
      const x = c.getContext('2d'), r = x.createRadialGradient(32, 32, 0, 32, 32, 32);
      r.addColorStop(0, 'rgba(34,16,20,.55)'); r.addColorStop(.6, 'rgba(26,12,18,.22)'); r.addColorStop(1, 'rgba(20,10,16,0)');
      x.fillStyle = r; x.fillRect(0, 0, 64, 64); return c;
    })();
    const ash = Array.from({length: 64}, () => ({x: rand(), y: rand(), v: .02 + rand() * .05, s: .6 + rand() * 1.5, p: rand() * TAU, hot: rand() < .4}));
    const puffs = Array.from({length: 6}, () => ({x: rand() * 1.4, y: .28 + rand() * .5, r: .3 + rand() * .3, v: (rand() < .5 ? -1 : 1) * (.004 + rand() * .006), p: rand() * TAU}));
    const FALLS = [{u: .09, ph: 0}, {u: .91, ph: 2.4}];
    const spot = (spr, x, y, r, a) => { if (a <= 0) return; bg.globalAlpha = Math.min(1, a); bg.drawImage(spr, x - r, y - r, r * 2, r * 2); bg.globalAlpha = 1; };
    function backdrop(now, T) {
      const {w, h} = k.view(), t = reduced ? 0 : now / 1000, big = Math.max(w, h);
      const flare = T < 0 ? 0 : ease(T / 500) * (1 - ease((T - 1400) / 2400));      // касание раздувает угли
      // тьма зала: наверху холодная, к полу тёплая; сверху чуть брезжит холодный свет
      const base = bg.createLinearGradient(0, 0, 0, h);
      base.addColorStop(0, '#04040b'); base.addColorStop(.46, '#0b0812'); base.addColorStop(.8, '#1c0c13'); base.addColorStop(1, '#3a160f');
      bg.fillStyle = base; bg.fillRect(0, 0, w, h);
      const cold = bg.createRadialGradient(w * .5, -h * .1, 0, w * .5, -h * .1, big * .7);
      cold.addColorStop(0, 'rgba(116,110,190,.13)'); cold.addColorStop(1, 'rgba(116,110,190,0)');
      bg.fillStyle = cold; bg.fillRect(0, 0, w, h);
      bg.save(); bg.globalCompositeOperation = 'lighter';
      // огненные водопады вдали: тонкая струя, вокруг марево, по струе бегут сгустки, у подножия отсвет
      for (const f of FALLS) {
        const x = w * f.u, y0 = -h * .06, y1 = h * .9, ww = Math.max(16, w * .045), breath = .5 + .5 * Math.sin(t * 1.3 + f.ph);
        const halo = bg.createLinearGradient(x - ww * 2.5, 0, x + ww * 2.5, 0);
        halo.addColorStop(0, 'rgba(255,110,44,0)'); halo.addColorStop(.5, `rgba(255,110,44,${.08 + .03 * breath})`); halo.addColorStop(1, 'rgba(255,110,44,0)');
        bg.fillStyle = halo; bg.fillRect(x - ww * 2.5, y0, ww * 5, y1 - y0);
        const core = bg.createLinearGradient(0, y0, 0, y1);
        core.addColorStop(0, 'rgba(255,120,52,.08)'); core.addColorStop(.3, 'rgba(255,124,54,.26)'); core.addColorStop(1, 'rgba(255,164,84,.46)');
        bg.fillStyle = core; bg.fillRect(x - 1.5, y0, 3, y1 - y0);
        for (let i = 0; i < 6; i++) {
          const q = (t * .14 + i / 6 + f.ph) % 1, y = mix(y0, y1, q);
          bg.globalAlpha = .3 * Math.sin(q * Math.PI); bg.drawImage(EMBER, x - 5, y - 24, 10, 48);
        }
        bg.globalAlpha = 1;
        spot(EMBER, x, y1, w * .2, .18 + .05 * breath);
      }
      // угли где-то внизу: отсвет на весь пол, дышит; от касания вспыхивает
      spot(EMBER, w * .5, h * 1.04, big * .6, .3 + .05 * Math.sin(t * .8) + .32 * flare);
      bg.restore();
      // дым: тёмные клубы медленно ползут — водопады уходят в дымку
      for (const p of puffs) {
        const x = (((p.x + t * p.v) % 1.6) + 1.6) % 1.6 - .3, r = p.r * big * .5;
        bg.drawImage(SMOKE, x * w - r, p.y * h + Math.sin(t * .25 + p.p) * h * .015 - r * .55, r * 2, r * 1.1);
      }
      // пол: тёмная земля, по краю тонкий отсвет углей
      const floor = () => { bg.beginPath(); bg.moveTo(0, h * .93); bg.quadraticCurveTo(w * .3, h * .9, w * .55, h * .925); bg.quadraticCurveTo(w * .8, h * .95, w, h * .915); bg.lineTo(w, h); bg.lineTo(0, h); bg.closePath(); };
      bg.fillStyle = '#07050a'; floor(); bg.fill();
      bg.strokeStyle = `rgba(255,140,70,${.16 + .2 * flare})`; bg.lineWidth = 1.4; floor(); bg.stroke();
      // пепел и искры поднимаются от пола, покачиваясь; ярче и быстрее, когда угли раздуты
      bg.save(); bg.globalCompositeOperation = 'lighter';
      for (const a of ash) {
        const q = (a.y + t * a.v * (1 + flare * 1.6)) % 1, y = h * (.96 - q * .9), x = (a.x + Math.sin(t * .6 + a.p) * .012) * w;
        const life = Math.sin(q * Math.PI), tw = reduced ? .8 : .6 + .4 * Math.sin(t * 3 + a.p * 3);
        if (a.hot) spot(HOT, x, y, a.s * 5, (.35 + .4 * flare) * life * tw);
        bg.fillStyle = a.hot ? `rgba(255,196,130,${.75 * life * tw})` : `rgba(190,150,140,${.32 * life})`;
        bg.fillRect(x, y, a.s, a.s);
      }
      bg.restore();
    }

    function crucible() { g.beginPath(); g.moveTo(-62, -8); g.lineTo(62, -8); g.lineTo(70, -16); g.lineTo(84, -18); g.lineTo(66, 0); g.lineTo(44, 78); g.quadraticCurveTo(0, 96, -44, 78); g.closePath(); }
    function mould() {
      const {x, y, w, h} = MOULD;
      g.beginPath(); g.moveTo(x, y); g.lineTo(x + w, y); g.lineTo(x + w, y + h); g.lineTo(x, y + h); g.closePath();
    }
    // жёлоб: открытый жёлоб-корыто на двух подпорках
    function gutter() { g.beginPath(); g.moveTo(GUTTER[0].x - 14, GUTTER[0].y - 14); g.lineTo(GUTTER[1].x + 14, GUTTER[1].y - 12); g.lineTo(GUTTER[1].x + 6, GUTTER[1].y + 12); g.lineTo(GUTTER[0].x - 20, GUTTER[0].y + 10); g.closePath(); }
    function props() { for (const q of [.3, .72]) { const x = mix(GUTTER[0].x, GUTTER[1].x, q), y = mix(GUTTER[0].y, GUTTER[1].y, q); g.beginPath(); g.moveTo(x - 4, y + 8); g.lineTo(x - 10, y + 150 - q * 120); g.lineTo(x + 2, y + 150 - q * 120); g.lineTo(x + 6, y + 8); g.closePath(); g.fill(); } }

    function draw(now, T) {
      const f = frame();
      g.save(); g.translate(f.x, f.y); g.scale(f.s, f.s); g.lineJoin = 'round'; g.lineCap = 'round';
      const heat = T < 0 ? 0 : reduced ? ease(T / 400) : ease(T / HEAT);
      const tip = T < 0 ? 0 : reduced ? 0 : ease((T - TIP) / TIP_LEN) * (T > IN + 200 ? 1 - ease((T - IN - 200) / 500) : 1);
      const pour = T < 0 ? 0 : reduced ? 1 : clamp((T - POUR) / POUR_LEN);
      const full = T < 0 ? 0 : reduced ? ease((T - 200) / 400) : ease((T - IN + 100) / 500);
      shade(0, 0, 430, .7, .9);
      // угли под формой
      g.save(); g.globalCompositeOperation = 'lighter';
      glow(MOULD.x + MOULD.w / 2, MOULD.y + MOULD.h + 10, 170, reduced ? .45 : .35 + .12 * Math.sin(now / 800), k.EMBER);
      g.restore();
      // форма: закрытая, со швом; наполняясь, светится по швам цветом места
      silhouette(mould, '#07080d', 'rgba(255,190,140,.22)', 2);
      g.fillStyle = '#0b0c12'; for (const x of [MOULD.x + 40, MOULD.x + MOULD.w - 52]) g.fillRect(x, MOULD.y - 6, 12, MOULD.h + 12);      // железные скобы
      g.save(); g.globalCompositeOperation = 'lighter';
      if (full > 0) {
        g.strokeStyle = rgb(hot, .8 * full); g.lineWidth = 2.6;
        g.beginPath(); g.moveTo(MOULD.x + 8, MOULD.y + MOULD.h / 2); g.lineTo(MOULD.x + MOULD.w - 8, MOULD.y + MOULD.h / 2); g.stroke();
        glow(SPRUE.x, SPRUE.y, 60, .7 * full);
      }
      g.restore();
      g.strokeStyle = 'rgba(0,0,0,.7)'; g.lineWidth = 2; g.beginPath(); g.moveTo(MOULD.x + 8, MOULD.y + MOULD.h / 2); g.lineTo(MOULD.x + MOULD.w - 8, MOULD.y + MOULD.h / 2); g.stroke();
      silhouette(() => { g.beginPath(); g.ellipse(SPRUE.x, SPRUE.y - 2, 14, 5, 0, 0, TAU); }, '#020205', 'rgba(255,190,140,.3)', 1.6);
      // жёлоб
      g.fillStyle = '#06070c'; props();
      silhouette(gutter, '#08090f', 'rgba(255,190,140,.26)', 2);
      g.strokeStyle = 'rgba(0,0,0,.85)'; g.lineWidth = 6; g.beginPath(); g.moveTo(GUTTER[0].x - 8, GUTTER[0].y - 4); g.lineTo(GUTTER[1].x + 6, GUTTER[1].y - 2); g.stroke();
      // металл бежит по жёлобу в форму
      if (pour > 0 && !reduced) {
        const lip = rotated({x: 84, y: -18}, tip), drop = clamp(pour / .25), along = clamp((pour - .25) / .55);
        g.save(); g.globalCompositeOperation = 'lighter';
        g.strokeStyle = rgb(hue, .5); g.lineWidth = 12; g.beginPath(); g.moveTo(lip.x, lip.y); g.quadraticCurveTo(lip.x + 30, lip.y, mix(lip.x, GUTTER[0].x + 10, drop), mix(lip.y, GUTTER[0].y + 6, drop * drop)); g.stroke();
        g.strokeStyle = rgb(hot, .95); g.lineWidth = 4; g.stroke();
        if (along > 0) {
          const ex = mix(GUTTER[0].x, GUTTER[1].x, along), ey = mix(GUTTER[0].y, GUTTER[1].y, along);
          g.strokeStyle = rgb(hue, .55); g.lineWidth = 10; g.beginPath(); g.moveTo(GUTTER[0].x, GUTTER[0].y); g.lineTo(ex, ey); g.stroke();
          g.strokeStyle = rgb(hot, .95); g.lineWidth = 3.4; g.stroke();
          glow(ex, ey, 26, .9); glow(ex, ey, 8, 1, k.WHITE);
        }
        if (pour > .8 && pour < 1) { g.strokeStyle = rgb(hot, .9); g.lineWidth = 5; g.beginPath(); g.moveTo(GUTTER[1].x, GUTTER[1].y); g.lineTo(SPRUE.x, SPRUE.y); g.stroke(); }
        g.restore();
        if (pour > .8 && !sparks.inside) { sparks.inside = true; sparks.burst(SPRUE.x, SPRUE.y - 4, 26, {speed: 240, life: 700, up: -60, dir: -Math.PI / 2, spread: 2.2, tint: hot}); }
      }
      // цепи и тигель: калится, наклоняется
      g.strokeStyle = 'rgba(150,140,140,.5)'; g.lineWidth = 2.4;
      const left = rotated({x: -60, y: -8}, tip), right = rotated({x: 60, y: -8}, tip);
      g.beginPath(); g.moveTo(PIVOT.x - 4, -330); g.lineTo(PIVOT.x, PIVOT.y - 40); g.lineTo(left.x, left.y); g.moveTo(PIVOT.x, PIVOT.y - 40); g.lineTo(right.x, right.y); g.stroke();
      g.save(); g.translate(PIVOT.x, PIVOT.y + 40); g.rotate(tip * .62);
      g.save(); g.globalCompositeOperation = 'lighter'; glow(0, 30, 90 + 80 * heat, .25 + .45 * heat); g.restore();
      const body = g.createLinearGradient(0, -8, 0, 90);
      body.addColorStop(0, rgb([10, 10, 14].map((v, i) => mix(v, mix(255, hue[i], .3), heat))));
      body.addColorStop(1, rgb([7, 7, 10].map((v, i) => mix(v, hue[i] * .55, heat))));
      silhouette(crucible, body, rgb(hot, T < 0 ? (reduced ? .5 : .3 + .22 * Math.sin(now / 520)) : .4 + .5 * heat), 2.4);
      g.save(); g.globalCompositeOperation = 'lighter';
      g.fillStyle = rgb(hot, T < 0 ? .25 : .5 + .5 * heat); g.beginPath(); g.ellipse(0, -8, 60, 6, 0, 0, TAU); g.fill();
      g.restore();
      g.restore();
      if (T >= 0 && T < HEAT && !reduced && Math.random() < .2) sparks.burst(PIVOT.x + (Math.random() - .5) * 100, PIVOT.y + 30, 1, {speed: 60, life: 600, up: 50, size: 1.6, tint: hot});
      sparks.draw(now);
      if (T < 0) invite(PIVOT.x, PIVOT.y + 74, now, 30, 96);
      g.restore();
    }
    // точка тигля после наклона на `tip` (тигель поворачивается вокруг середины своего края)
    function rotated(p, tip) {
      const a = tip * .62, c = Math.cos(a), s = Math.sin(a);
      return {x: PIVOT.x + p.x * c - p.y * s, y: PIVOT.y + 40 + p.x * s + p.y * c};
    }

    return {
      lead: ['Коснитесь своего тигля', 'Ваш металл уже в форме'],
      hold: 2400,
      anchor: () => pct({x: PIVOT.x, y: PIVOT.y + 74}),
      hit(px, py) { const p = units(px, py); return Math.abs(p.x - PIVOT.x) < 96 && p.y > PIVOT.y + 10 && p.y < PIVOT.y + 150; },
      draw,
      backdrop,
      // как на телевизоре: огонь берёт тигель, скрип наклона, струя металла, гул, «тлиньк»
      sound(v) {
        const now = v.ctx.currentTime, tip = TIP / 1000, pour = POUR / 1000;
        v.noise(now + .1, .8, .02, 'lowpass', 240, 700, .4);
        v.noise(now + tip, .12, .03, 'bandpass', 900, 500, .4, 5); v.ping(330, now + tip + .02, .012, .5, .5);
        v.noise(now + pour, 1.2, .034, 'bandpass', 420, 1500, .5, 1.2); v.noise(now + pour + .6, .7, .016, 'highpass', 3600, 2400, .6);
        v.boom(pour + .7, .1); v.ping(146.8, now + pour + .76, .05, 2, .8); v.tlink(seat, .75, pour + .8);
      }
    };
  };
})();
