/* Касание в ритуале сбора, заставка «Светящийся лес» (static/ritual-touch.js берёт предмет по заставке).
   На планшете — ночной лес в тумане: чёрный ствол старого дерева, трава, в траве спит своя стайка светлячков — еле
   мигает цветом места. Стайки пришедших уже кружат вдали их цветами. Касание: из-за деревьев прилетает огонёк цвета
   места, падает в траву и будит стайку; светлячки один за другим поднимаются и танцуют над своим местом — как на
   телевизоре. Звук — тот же: шорох, аккорд пробуждения, «тлиньк».
   Фон — во весь экран: ночной лес в лунной дымке, стволы в тумане в три ряда, над травой стелется туман, трава до краёв экрана, в ней мерцают светлячки; от касания светлячки вокруг разгораются. */
(function () {
  'use strict';
  (window.RitualTouch = window.RitualTouch || {}).forest = function (k) {
    const {g, seat, count, reduced, hue, HUES, TAU, clamp, ease, out, mix, rgb, frame, units, pct, arrived, glow, invite, shade, silhouette, rng} = k;
    const WAKE = 880, NEST = {x: 30, y: 236}, DANCE = {x: 30, y: 70};
    const rand = rng(911 + seat);
    const flock = Array.from({length: 15}, (_, i) => ({gx: NEST.x + (rand() - .5) * 220, gy: NEST.y + (rand() - .5) * 40, p: rand() * TAU, q: rand() * TAU, sx: .6 + rand() * .7, sy: .7 + rand() * .8, rx: 60 + rand() * 90, ry: 30 + rand() * 60, d: i * 45, blink: rand() * TAU}));
    const FAR = [[-170, -120], [180, -170], [-40, -230], [210, -40], [-200, 20], [120, -250], [-120, -260]];
    const others = [];
    for (let i = 0, j = 0; i < count; i++) if (i !== seat) others.push({i, x: FAR[j % FAR.length][0], y: FAR[j++ % FAR.length][1]});
    const blades = Array.from({length: 120}, () => ({x: rand() * 700 - 350, h: 30 + rand() * 70, b: (rand() - .5) * 30, w: 3 + rand() * 4}));
    const fly = q => ({x: mix(330, NEST.x, q) + Math.sin(q * 5) * 40 * (1 - q), y: mix(-150, NEST.y, q * q) - Math.sin(q * Math.PI) * 60});

    function trunk() {
      g.beginPath();
      g.moveTo(-340, -330); g.lineTo(-236, -330); g.quadraticCurveTo(-230, -150, -244, 40); g.quadraticCurveTo(-240, 180, -190, 280);
      g.quadraticCurveTo(-150, 300, -110, 330); g.lineTo(-340, 330); g.closePath();
    }
    function grass(now) {
      g.beginPath(); g.moveTo(-350, 330);
      for (const b of blades) { const sway = reduced ? 0 : Math.sin(now / 1500 + b.x * .02) * 5; g.lineTo(b.x - b.w, 300); g.quadraticCurveTo(b.x + b.b * .5, 300 - b.h * .6, b.x + b.b + sway, 300 - b.h); g.quadraticCurveTo(b.x + b.b * .3, 300 - b.h * .5, b.x + b.w, 300); }
      g.lineTo(350, 330); g.closePath();
    }
    function bug(x, y, r, a, spr) { glow(x, y, r * 9, .8 * a, spr); glow(x, y, r * 2.2, a, k.WHITE); }

    // фон во весь экран: лунная дымка, стволы в три ряда, туман, трава до краёв, светлячки
    const Bk = k.back, bk = k.bg, fogs = Bk.mist(91, 10), FOG = Bk.haze([150, 180, 214], .24), MOONLIT = Bk.haze([120, 176, 196], .5);
    const FLIES = Bk.motes(92, 36, {size: 1.8, color: [206, 244, 150], alpha: .7, glow: 7, twinkle: .9, speed: .06, sway: .025});
    const TRUNKS = [[0, 9], [1, 6], [2, 4]].flatMap(([z, n]) => Array.from({length: n}, (_, i) => {
      const r = k.rng(930 + z * 40 + i), x = z < 2 ? (i + .2 + r() * .6) / n : (i % 2 ? .86 + r() * .16 : r() * .14 - .02);
      return {x, z, w: .4 + r() * r() * 1.6};
    }));
    const BLADES = Array.from({length: 150}, (_, i) => { const r = k.rng(960 + i); return {x: r(), h: .5 + r(), b: r() - .5}; }).sort((a, b) => a.x - b.x);
    const TONES = ['rgba(22,48,58,.5)', 'rgba(10,24,32,.78)', 'rgba(3,9,13,.95)'];
    function backdrop(now, T) {
      const {w, h} = Bk.size(), f = frame(), t = reduced ? 0 : now / 1000, big = Math.max(w, h), ground = Bk.at(0, 296).y;
      const wake = T < 0 ? 0 : reduced ? .5 : ease(T / 600) * (1 - ease((T - 2400) / 2600));
      Bk.fill([[0, '#02070b'], [.42, '#06171f'], [.7, '#0b2a33'], [.9, '#06141a'], [1, '#020608']]);
      bk.save(); bk.globalCompositeOperation = 'lighter'; Bk.spot(MOONLIT, f.x, f.y - 60 * f.s, big * .6, .55, .8); bk.restore();
      for (let z = 0; z < 3; z++) {
        const l = bk.createLinearGradient(0, 0, 0, ground); l.addColorStop(0, 'rgba(0,0,0,0)'); l.addColorStop(.3, TONES[z]); l.addColorStop(1, TONES[z]);
        bk.fillStyle = l;
        for (const tr of TRUNKS) if (tr.z === z) { const ww = [7, 16, 46][z] * tr.w * Math.max(.6, f.s * 1.6); bk.fillRect(tr.x * w - ww / 2, 0, ww, ground + 4); }
        if (z < 2) fogs(now, Bk.at(0, z ? 150 : 90).y, (z ? 130 : 100) * f.s, FOG, z ? .8 : .5);
      }
      bk.fillStyle = '#04070b'; bk.beginPath(); bk.moveTo(-4, h + 2); bk.lineTo(-4, ground);
      const tall = Math.max(.6, f.s * 1.4);
      for (const b of BLADES) {
        const x = b.x * w, hh = (14 + 22 * b.h) * tall, sway = reduced ? 0 : Math.sin(t * .7 + b.x * 30) * 3 * tall;
        bk.lineTo(x - 3 * tall, ground); bk.quadraticCurveTo(x + b.b * hh * .15, ground - hh * .6, x + b.b * hh * .4 + sway, ground - hh);
        bk.quadraticCurveTo(x + b.b * hh * .1, ground - hh * .5, x + 3 * tall, ground);
      }
      bk.lineTo(w + 4, ground); bk.lineTo(w + 4, h + 2); bk.closePath(); bk.fill();
      bk.save(); bk.globalCompositeOperation = 'lighter'; FLIES(now, ground - 220 * f.s, h, 1 + 1.5 * wake); bk.restore();
    }

    function draw(now, T) {
      const f = frame();
      g.save(); g.translate(f.x, f.y); g.scale(f.s, f.s); g.lineJoin = 'round';
      shade(0, 60, 420, .55, .8);
      // туман в лунном свете
      g.save(); g.globalCompositeOperation = 'lighter';
      for (let i = 0; i < 7; i++) glow(-300 + i * 100 + (reduced ? 0 : Math.sin(now / 5000 + i) * 30), 150 + Math.sin(i * 2.3) * 40, 150, .07, k.tinted([150, 176, 220]));
      g.restore();
      // дальние деревья — светлее, в дымке
      const haze = g.createLinearGradient(0, -330, 0, 300); haze.addColorStop(0, 'rgba(16,24,44,0)'); haze.addColorStop(.35, 'rgba(16,24,44,.75)'); haze.addColorStop(1, 'rgba(16,24,44,.75)');
      for (const [x, w] of [[120, 14], [230, 10], [-40, 9], [300, 18]]) { g.fillStyle = haze; g.fillRect(x - w / 2, -330, w, 640); }
      // стайки пришедших кружат вдали
      g.save(); g.globalCompositeOperation = 'lighter';
      for (const o of others) {
        if (!arrived.has(o.i)) continue;
        const spr = k.tinted(HUES[o.i % HUES.length]);
        for (let j = 0; j < 6; j++) { const t = now / 1000, x = o.x + Math.sin(t * .8 + j * 1.3 + o.i) * 40, y = o.y + Math.sin(t * 1.1 + j * 2.1) * 22; bug(x, y, 2, .5 + .4 * Math.sin(t * 3 + j), spr); }
      }
      g.restore();
      const bark = g.createLinearGradient(0, -330, 0, 0); bark.addColorStop(0, 'rgba(4,6,11,0)'); bark.addColorStop(.6, 'rgba(4,6,11,1)');
      const edge = g.createLinearGradient(0, -330, 0, 0); edge.addColorStop(0, 'rgba(150,170,214,0)'); edge.addColorStop(.6, 'rgba(150,170,214,.28)');
      silhouette(trunk, bark, edge, 2);
      // своя стайка: до касания спит в траве, после — поднимается и танцует
      const woke = T >= 0;
      g.save(); g.globalCompositeOperation = 'lighter';
      if (woke && T >= WAKE && !reduced) { const w = (T - WAKE) / 700; if (w < 1) glow(NEST.x, NEST.y, 60 + 160 * out(w), .6 * (1 - w)); }
      for (const b of flock) {
        const blink = .5 + .5 * Math.sin(now / 420 + b.blink);
        if (!woke || (!reduced && T < WAKE)) { bug(b.gx, b.gy, 1.8, .26 + .26 * blink); continue; }
        const rise = reduced ? 1 : ease((T - WAKE - b.d) / 700), t = now / 1000;
        const dx = DANCE.x + Math.sin(t * b.sx + b.p) * b.rx, dy = DANCE.y + Math.sin(t * b.sy + b.q) * b.ry + Math.sin(t * 2.3 + b.p) * 6;
        bug(mix(b.gx, dx, rise), mix(b.gy, dy, rise), 3.4, .65 + .35 * blink);
      }
      g.restore();
      if (T < 0) invite(NEST.x, NEST.y - 6, now, 24, 100, .45);
      // трава поверх спящих
      silhouette(() => grass(now), '#04070b', null);
      // огонёк прилетает из-за деревьев и падает в траву
      if (T >= 0 && T < WAKE + 80 && !reduced) {
        const q = clamp(T / WAKE);
        g.save(); g.globalCompositeOperation = 'lighter';
        for (let j = 8; j >= 0; j--) { const p = fly(Math.max(0, q - j * .02)); glow(p.x, p.y, 16 - j * 1.4, (1 - j / 9) * .8); }
        const p = fly(q); glow(p.x, p.y, 8, 1, k.WHITE);
        g.restore();
      }
      g.restore();
    }

    return {
      lead: ['Коснитесь своих светлячков', 'Ваши светлячки проснулись'],
      hold: 2300,
      anchor: () => pct({x: NEST.x, y: NEST.y - 16}),
      hit(px, py) { const p = units(px, py); return Math.abs(p.x - NEST.x) < 150 && p.y > NEST.y - 80 && p.y < 310; },
      backdrop,
      draw,
      // как на телевизоре: шорох полёта, стайка просыпается аккордом, «тлиньк»
      sound(v) {
        const now = v.ctx.currentTime, wake = WAKE / 1000, root = 261.6 * Math.pow(1.122, seat % 4);
        v.noise(now + .15, .9, .01, 'bandpass', 1400, 4200, .6, 2);
        [1, 1.25, 1.5, 2].forEach((m, j) => v.ping(root * m, now + wake + j * .1, .03, 1.4, .9, 'sine'));
        v.noise(now + wake, .5, .012, 'bandpass', 600, 1800, .6, 1);
        v.tlink(seat, .6, wake + .42);
      }
    };
  };
})();
