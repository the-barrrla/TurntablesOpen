/* Комната «Рождение миров»: глубокий космос, у каждого растёт своя планета. Шаги: облако пыли — раскалённый шар — остывшая
   суша — моря и материки — облака и воздух — кольца или луны. Готов — на ночной стороне загораются огни, над миром знак
   кампании. Бой — в планету летят метеоры, добыча — вокруг вьётся золотая пыль, отдых — полярное сияние. Готовы все —
   миры сходятся на орбиты вокруг новой звезды. */
(function () {
  'use strict';
  const P = window.RitualPaint, K = window.SceneKit;
  if (!P || !K) return;
  const {TAU, mix, cl, smooth, rng, cv, rgba, tint, add, curve, mist, sky, glow, nebula, stars, star, motes} = K;
  const GOLD = [255, 214, 140], TW = 512, TH = 128, N = 24, EDGE = 24;

  /* Развёртка планеты: полоса 512 × 128, справа повторено начало. paint(x, put) рисует; put(X, f) кладёт кусок с переносом через край. */
  function strip(paint) {
    const a = cv(TW + EDGE, TH), x = a.getContext('2d');
    paint(x, (X, f) => { for (const d of [-TW, 0, TW]) { x.save(); x.translate(X + d, 0); f(x); x.restore(); } });
    return a;
  }
  const blob = (r, w, h) => { const q = 15; return curve(Array.from({length: q}, (_, j) => { const a = j / q * TAU, z = .7 + r() * .5; return [Math.cos(a) * w * z, Math.sin(a) * h * z]; })); };
  const LAVA = strip((x, put) => {
    const r = rng(61); x.fillStyle = '#3a0c10'; x.fillRect(0, 0, TW + EDGE, TH);
    for (let j = 0; j < 40; j++) { const Y = r() * TH, w = 16 + r() * 34, b = blob(r, w, 8 + r() * 12); put(r() * TW, c => { c.translate(0, Y); c.fillStyle = `rgba(255,${90 + r() * 70 | 0},40,.35)`; c.fill(b); }); }
    x.lineCap = 'round'; for (let j = 0; j < 46; j++) { let X = 0, Y = r() * TH, a = r() * TAU; const p = [[0, Y]]; for (let z = 0; z < 6; z++) { a += (r() - .5) * 1.6; X += Math.cos(a) * 14; Y += Math.sin(a) * 10; p.push([X, Y]); } const l = curve(p, false); put(r() * TW, c => { c.strokeStyle = 'rgba(255,150,60,.6)'; c.lineWidth = 5; c.stroke(l); c.strokeStyle = '#ffe9a8'; c.lineWidth = 1.6; c.stroke(l); }); }
  });

  /* Восемь миров. land(x, put, h, r) — поверхность; rings, moons — что вокруг; air — цвет воздуха, если не свой. */
  const sea = (x, h, a = -.34, b = -.62) => { const g = x.createLinearGradient(0, 0, 0, TH); g.addColorStop(0, rgba(tint(h, b))); g.addColorStop(.5, rgba(tint(h, a))); g.addColorStop(1, rgba(tint(h, b))); x.fillStyle = g; x.fillRect(0, 0, TW + EDGE, TH); };
  const lands = (put, r, m, w, h, col) => { for (let j = 0; j < m; j++) { const Y = 18 + r() * (TH - 36), b = blob(r, w * (.5 + r()), h * (.5 + r())); put(r() * TW, c => { c.translate(0, Y); c.fillStyle = col(j); c.fill(b); }); } };
  const bands = (x, h, r, m) => { for (let j = 0; j < m; j++) { const y = j / m * TH, w = K.wave(j * 7 + 3 + (r() * 90 | 0), TAU / TW); x.fillStyle = rgba(tint(h, [-.5, -.12, .28, -.3, .46, -.42, .1][j % 7]), .9); x.beginPath(); x.moveTo(0, TH); for (let X = 0; X <= TW + EDGE; X += 6) x.lineTo(X, y + 3.4 * Math.sin(X / TW * TAU * 3 + j * 1.9) + 1.6 * Math.sin(X / TW * TAU * 7 + j)); x.lineTo(TW + EDGE, TH); x.fill(); } };
  const cap = (x, col, y = 13) => { for (const d of [0, 1]) { x.fillStyle = col; x.beginPath(); x.moveTo(0, d * TH); for (let X = 0; X <= TW + EDGE; X += 8) x.lineTo(X, d ? TH - y - 4 * Math.sin(X / TW * TAU * 5) : y + 4 * Math.sin(X / TW * TAU * 4 + 1)); x.lineTo(TW + EDGE, d * TH); x.fill(); } };
  const WORLDS = [
    {moons: [[2, .3, 0, .17]], land(x, put, h, r) { sea(x, h); lands(put, r, 12, 42, 22, j => rgba(tint(h, j % 3 ? .3 : .05), .95)); lands(put, r, 10, 16, 8, () => rgba(tint(h, .62), .8)); cap(x, 'rgba(255,255,255,.88)', 9); }},
    {rings: [[1.34, 1.86]], calm: 1, land(x, put, h, r) { bands(x, h, r, 15); }},
    {moons: [[1.75, .5, 1, .13], [2.25, .24, 3.6, .2]], land(x, put, h, r) { sea(x, h, -.56, -.74); lands(put, r, 20, 40, 24, j => rgba(tint(h, j % 2 ? -.08 : .2), .95)); lands(put, r, 26, 12, 7, () => rgba(tint(h, -.4), .7)); cap(x, 'rgba(240,255,246,.9)', 14); }},
    {rings: [[1.4, 1.52], [1.62, 1.84]], land(x, put, h, r) { sea(x, h, -.02, -.34); lands(put, r, 15, 50, 11, j => rgba(tint(h, j % 2 ? .3 : -.32), .8)); for (let j = 0; j < 22; j++) { const Y = 10 + r() * 108, s = 3 + r() * 8; put(r() * TW, c => { c.fillStyle = rgba(tint(h, -.5), .55); c.beginPath(); c.arc(0, Y, s, 0, TAU); c.fill(); c.strokeStyle = rgba(tint(h, .6), .5); c.lineWidth = 1; c.stroke(); }); } }},
    {moons: [[1.9, .36, 2, .22]], air: [200, 180, 255], land(x, put, h, r) { bands(x, h, r, 9); const b = blob(r, 34, 15); put(150, c => { c.translate(0, 78); for (const [s, a] of [[1.35, -.45], [1, .5], [.62, -.1], [.3, .8]]) { c.save(); c.scale(s, s); c.fillStyle = rgba(tint(h, a)); c.fill(b); c.restore(); } }); }},
    {rings: [[1.46, 1.54]], moons: [[2.1, .2, 5, .12]], land(x, put, h, r) { sea(x, tint(h, .5), .1, -.1); lands(put, r, 14, 36, 20, () => 'rgba(255,255,255,.55)'); x.lineCap = 'round'; for (let j = 0; j < 30; j++) { let X = 0, Y = r() * TH, a = r() * TAU; const p = [[0, Y]]; for (let z = 0; z < 5; z++) { a += (r() - .5) * 1.4; X += Math.cos(a) * 15; Y += Math.sin(a) * 10; p.push([X, Y]); } const l = curve(p, false); put(r() * TW, c => { c.strokeStyle = rgba(tint(h, -.3), .7); c.lineWidth = 1.5; c.stroke(l); }); } }},
    {ember: 1, rings: [[1.42, 1.9]], land(x, put, h, r) { sea(x, tint(h, -.66), 0, -.4); lands(put, r, 14, 34, 18, () => rgba(tint(h, -.82), .9)); x.lineCap = 'round'; for (let j = 0; j < 24; j++) { let X = 0, Y = r() * TH, a = r() * TAU; const p = [[0, Y]]; for (let z = 0; z < 5; z++) { a += (r() - .5) * 1.8; X += Math.cos(a) * 14; Y += Math.sin(a) * 9; p.push([X, Y]); } const l = curve(p, false); put(r() * TW, c => { c.strokeStyle = rgba(h, .5); c.lineWidth = 5; c.stroke(l); c.strokeStyle = '#ffe6a0'; c.lineWidth = 1.5; c.stroke(l); }); } }},
    {moons: [[1.7, .3, 0, .12], [2, .3, 2.1, .12], [2.3, .3, 4.2, .12]], land(x, put, h, r) { sea(x, h, .1, -.4); for (let j = 0; j < 60; j++) { const Y = r() * TH, s = 12 + r() * 22, q = Array.from({length: 5}, (_, z) => { const a = z / 5 * TAU + r() * .8; return [Math.cos(a) * s, Y + Math.sin(a) * s * .7]; }), a = [-.4, -.1, .3, .6][j % 4]; put(r() * TW, c => { c.fillStyle = rgba(tint(h, a), .62); c.fill(K.poly(q)); c.strokeStyle = 'rgba(255,255,255,.28)'; c.lineWidth = .8; c.stroke(K.poly(q)); }); } }}
  ];

  P.room('worlds', {name: 'Рождение миров', art(n) {
    const pitch = Math.min(244, 1490 / n), k = Math.min(1.12, pitch / 206), R = 74 * k, rand = rng(5120), S = Math.ceil(R * 2) * 2;
    const spots = Array.from({length: n}, (_, i) => ({x: 800 + (i - (n - 1) / 2) * pitch, y: 396 + (i % 2 ? 22 : -14)}));
    const dust = Array.from({length: 150}, () => ({a: rand() * TAU, r: 1.05 + Math.pow(rand(), .8) * .95, s: .7 + rand() * 1.5, v: .5 + rand() * .7, h: (rand() - .5) * .16, b: rand()}));
    const rocks = Array.from({length: 5}, () => ({d: rand(), v: .5 + rand() * .25, y: rand() * 1.4 - .7})), disc = cv(S, S), shade = cv(S, S), night = cv(S, S);
    { const x = disc.getContext('2d'); x.arc(S / 2, S / 2, S / 2 - 1, 0, TAU); x.fill(); }
    { const x = shade.getContext('2d'), g = x.createRadialGradient(S * .3, S * .28, S * .04, S * .4, S * .4, S * .68); g.addColorStop(0, 'rgba(255,255,255,.34)'); g.addColorStop(.3, 'rgba(255,255,255,.05)'); g.addColorStop(.62, 'rgba(2,3,18,.42)'); g.addColorStop(.86, 'rgba(2,3,18,.88)'); g.addColorStop(1, 'rgba(2,3,18,.96)'); x.fillStyle = g; x.fillRect(0, 0, S, S); }
    { const x = night.getContext('2d'), g = x.createRadialGradient(S * .24, S * .22, S * .3, S * .3, S * .3, S * .8); g.addColorStop(0, 'rgba(0,0,0,0)'); g.addColorStop(.45, 'rgba(0,0,0,.2)'); g.addColorStop(1, '#000'); x.fillStyle = g; x.fillRect(0, 0, S, S); }
    const worlds = spots.map((_, i) => {
      const w = WORLDS[i % 8], h = K.HUES[i % 6], r = rng(i * 31 + 7);
      return {...w, tilt: -.42 + (i * 5 % 8) * .11, turn: r(), spin: .012 + r() * .012, skin: strip((x, put) => w.land(x, put, h, r)), ball: cv(S, S), side: cv(S, S),
        sky: strip((x, put) => { for (let j = 0; j < (w.calm ? 5 : 15); j++) { const X = r() * TW, Y = 12 + r() * 92, a = .35 + r() * .5, W2 = 70 + r() * 110, H2 = 9 + r() * 15; put(X, c => { c.globalAlpha = a; c.drawImage(mist([255, 255, 255], .02), -W2 / 2, Y - H2 / 2, W2, H2); c.drawImage(mist([255, 255, 255], .02), -W2 / 3, Y - H2 / 3, W2 * .7, H2 * .8); }); } }),
        city: strip((x, put) => { for (let j = 0; j < 54; j++) { const X = r() * TW, Y = 18 + r() * 92, m = 3 + r() * 9 | 0, p = Array.from({length: m}, () => [(r() - .5) * 26, (r() - .5) * 13, .6 + r() * 1.1]); put(X, c => { glow(c, 0, Y, 13, [255, 190, 100], .5); c.fillStyle = '#fff0c4'; for (const [a, b, s] of p) { c.beginPath(); c.arc(a, Y + b, s, 0, TAU); c.fill(); } }); } })};
    });
    // Развёртка на шар: полоски, сжатые к краям; границы — целые пиксели, поэтому без швов.
    const wrap = (x, tex, turn, a = 1) => { x.globalAlpha = a; for (let j = 0; j < N; j++) { const a0 = -Math.PI / 2 + Math.PI * j / N, x0 = Math.round(S / 2 + Math.sin(a0) * S / 2), x1 = Math.round(S / 2 + Math.sin(a0 + Math.PI / N) * S / 2); x.drawImage(tex, (((turn + a0 / TAU) % 1) + 1) % 1 * TW, 0, TW / (2 * N), TH, x0, 0, x1 - x0, S); } x.globalAlpha = 1; };

    const place = (i, st) => {
      const p = spots[i], q = st.reduced ? 0 : st.away(300 + i * 90, 3000 + i * 90), a = i / n * TAU + 1.2 + st.t * .34, rx = 250 + 330 * ((i * 3 % n) + .5) / n, ox = 800 + Math.cos(a) * rx, oy = 366 + Math.sin(a) * rx * .3;
      return {q, x: mix(p.x, ox, q), y: mix(p.y, oy, q) - 60 * Math.sin(Math.PI * q), s: mix(1, .5 + .12 * Math.sin(a), q), z: q > .5 ? Math.sin(a) : 0, rx};
    };

    return {
      vig: .42, iconSize: 34 * Math.max(.82, Math.min(1, pitch / 210)),
      seats: spots.map(p => ({x: p.x, y: 676, w: pitch - 22})),
      anchor: i => spots[i],
      icon: (i, st) => ({x: spots[i].x, y: spots[i].y - R - 62 * k + 3 * Math.sin(st.t * .7 + i)}),
      back(c) {
        sky(c, [[0, '#03040f'], [.55, '#0a0f2e'], [1, '#1b1a48']]); nebula(c, [90, 90, 220], .6, 16, 700, 330, 1900, 720, -.12); nebula(c, [200, 90, 160], .32, 26, 1230, 500, 1200, 480, .2); nebula(c, [70, 170, 210], .22, 31, 300, 640, 1100, 460, -.1);
        stars(c, 680, 900, 161); const r = rng(77); for (let j = 0; j < 7; j++) star(c, 60 + r() * 1480, 40 + r() * 780, 1.4 + r(), [[190, 210, 255], [255, 220, 180]][j % 2], .7);
        const g = c.createLinearGradient(0, 610, 0, 900); g.addColorStop(0, 'rgba(3,4,16,0)'); g.addColorStop(1, 'rgba(3,4,16,.66)'); c.fillStyle = g; c.fillRect(0, 610, 1600, 290);
      },
      live(c, t, st) {
        const sun = st.away(700, 3400);
        if (sun > 0) {
          glow(c, 800, 366, 760, [255, 196, 130], .6 * sun, 420); glow(c, 800, 366, 230, [255, 226, 170], .9 * sun);
          add(c, () => { for (let i = 0; i < n; i++) { const p = place(i, st); c.strokeStyle = `rgba(210,220,255,${.2 * sun})`; c.lineWidth = 1.2; c.beginPath(); c.ellipse(800, 366, p.rx, p.rx * .3, 0, 0, TAU); c.stroke(); } });
        }
        const order = spots.map((_, i) => i).sort((a, b) => place(a, st).z - place(b, st).z); let lit = sun <= 0;
        const core = () => { lit = true; star(c, 800, 366, 15 * sun, [255, 224, 160], sun); c.fillStyle = `rgba(255,250,232,${sun})`; c.beginPath(); c.arc(800, 366, 27 * sun, 0, TAU); c.fill(); };
        for (const i of order) { if (!lit && place(i, st).z >= 0) core(); this.world(c, t, st, i); }
        if (!lit) core();
        motes(c, 22, 8, [190, 200, 255], .4, t, [60, 160, 1480, 480], 5);
      },
      ring(c, w, h, a, t, front, ready) {
        add(c, () => { for (const [r0, r1] of w.rings || []) for (let j = 0, m = Math.max(2, Math.round((r1 - r0) * 13)); j < m; j++) { const q = r0 + (r1 - r0) * (j + .5) / m, o = .3 + .6 * Math.abs(Math.sin(j * 2.3 + r0 * 9)); c.strokeStyle = rgba(w.ember ? [255, 170, 90] : tint(h, .3 + .4 * (j % 2)), o * a * (front ? .6 : .36)); c.lineWidth = R * (r1 - r0) / m * .8; c.beginPath(); c.ellipse(0, 0, R * q, R * q * .29, 0, front ? 0 : Math.PI, front ? Math.PI : TAU); c.stroke(); } });
        for (const [d, inc, a0, size] of w.moons || []) { const o = a0 + t * (.5 / d), X = Math.cos(o) * R * d * .84, Y = Math.sin(o) * R * d * .84 * inc; if (Math.sin(o) > 0 !== front) continue; const m = R * size; glow(c, X, Y, m * 3, [214, 224, 255], .5 * a); const g = c.createRadialGradient(X - m * .4, Y - m * .4, 0, X, Y, m * 1.1); g.addColorStop(0, rgba([250, 250, 255], a)); g.addColorStop(.55, rgba([176, 188, 226], a)); g.addColorStop(1, rgba([40, 46, 92], a)); c.fillStyle = g; c.beginPath(); c.arc(X, Y, m, 0, TAU); c.fill(); }
      },
      world(c, t, st, i) {
        const lit = st.lit(i); if (lit <= 0) return;
        const w = worlds[i], h = st.hue(i), at = place(i, st), s = st.level(i) * 7, ready = st.ready(i), fight = st.mood(i, 'fight'), loot = st.mood(i, 'loot'), rest = st.mood(i, 'rest'), gain = st.gain(i), step = gain < 0 || gain > 1700 ? 0 : Math.sin(Math.PI * gain / 1700), since = st.since(i), flash = since < 0 || since > 1500 ? 0 : Math.pow(1 - since / 1500, 2);
        const size = mix(.24, 1, smooth(s / 2.8)), hot = 1 - smooth((s - 2.1) / 1.3), land = smooth((s - 1.9) / 1.3), air = smooth((s - 4) / 1.1), more = smooth((s - 5.1) / 1.2), cloud = 1 - smooth((s - 1.6) / 2.2), r = R * size, pale = tint(h, .5), calm = 1 - at.q, fade = st.reduced ? 1 - st.away(300, 1200) : 1 - st.away(4500, 5500);
        c.save(); c.globalAlpha = fade; c.translate(at.x, at.y); c.scale(at.s, at.s);
        glow(c, 0, 0, R * (2.5 + .7 * ready + .5 * step), hot > .3 ? tint(mix(0, 1, hot) > .5 ? [255, 130, 80] : h, .1) : h, (.3 + .3 * step + .24 * ready) * lit); if (flash > 0) { glow(c, 0, 0, R * 2.6, h, flash); glow(c, 0, 0, R * .8, [255, 246, 220], flash); }
        c.save(); c.rotate(w.tilt);
        // облако пыли: диск, который планета собирает на себя
        const disk = front => { if (cloud <= .01) return; add(c, () => { for (const d of dust) { const a = d.a + t * d.v, y = Math.sin(a); if (y > 0 !== front || d.b > .25 + .75 * lit) continue; const q = R * mix(d.r, .55, .5 * smooth(s / 3)), z = cloud * lit * (.35 + .65 * d.b); c.fillStyle = rgba(d.b > .8 ? [255, 236, 200] : tint(h, .35), z); c.beginPath(); c.arc(Math.cos(a) * q, y * q * .3 + d.h * R, d.s * k, 0, TAU); c.fill(); } }); };
        disk(false); if (more > 0) this.ring(c, w, h, more, t, false);
        // шар: лава → суша → облака, тень, огни городов
        const x = w.ball.getContext('2d'), turn = w.turn + t * w.spin; x.globalCompositeOperation = 'source-over'; x.clearRect(0, 0, S, S); wrap(x, LAVA, turn * .7); if (land > 0) wrap(x, w.skin, turn, land); if (air > 0) wrap(x, w.sky, turn * 1.5 + .2, .85 * air);
        x.globalAlpha = 1 - .72 * hot; x.drawImage(shade, 0, 0); x.globalAlpha = 1;
        if (ready > 0) { const y = w.side.getContext('2d'); y.globalCompositeOperation = 'source-over'; y.clearRect(0, 0, S, S); wrap(y, w.city, turn); y.globalCompositeOperation = 'destination-in'; y.drawImage(night, 0, 0); x.globalCompositeOperation = 'lighter'; x.globalAlpha = ready; x.drawImage(w.side, 0, 0); x.globalAlpha = 1; }
        x.globalCompositeOperation = 'destination-in'; x.drawImage(disc, 0, 0); c.globalAlpha = fade * lit; c.drawImage(w.ball, -r, -r, r * 2, r * 2); c.globalAlpha = fade;
        if (hot > 0) glow(c, 0, 0, r * 1.5, [255, 150, 80], .75 * hot * lit * (st.reduced ? 1 : .88 + .12 * Math.sin(t * 2.2 + i)));
        // воздух: светлая кромка с освещённой стороны
        if (land > 0) add(c, () => { for (const [lw, a] of [[7 * k, .2 * air], [2, .3 * land + .55 * air]]) { const q = -Math.PI * .75 - w.tilt, X = Math.cos(q) * r, Y = Math.sin(q) * r, g = c.createLinearGradient(X, Y, -X * .25, -Y * .25), col = w.air || tint(h, .6); g.addColorStop(0, rgba(col, a * lit)); g.addColorStop(.45, rgba(col, a * lit * .5)); g.addColorStop(1, rgba(col, 0)); c.strokeStyle = g; c.lineWidth = lw; c.beginPath(); c.arc(0, 0, r + 1.5, 0, TAU); c.stroke(); } });
        if (rest > 0) add(c, () => { for (let j = 0; j < 9; j++) { const a = -Math.PI / 2 + (j - 4) * .17, z = 14 + 9 * Math.sin(t * 1.3 + j * .9), X = Math.cos(a) * r, Y = Math.sin(a) * r, g = c.createLinearGradient(X, Y, X * (1 + z / r), Y * (1 + z / r)); g.addColorStop(0, rgba([130, 255, 200], .75 * rest)); g.addColorStop(1, rgba([150, 140, 255], 0)); c.strokeStyle = g; c.lineWidth = r * .17; c.beginPath(); c.moveTo(X, Y); c.lineTo(X * (1 + z / r), Y * (1 + z / r)); c.stroke(); } });
        disk(true); if (more > 0) this.ring(c, w, h, more, t, true);
        if (loot > 0) add(c, () => { for (let j = 0; j < 34; j++) { const a = j / 34 * TAU + t * .9, q = R * (1.18 + .1 * Math.sin(j * 3.7)), z = .4 + .6 * Math.abs(Math.sin(t * 2 + j * 2.1)); c.fillStyle = `rgba(255,220,130,${loot * z})`; c.beginPath(); c.arc(Math.cos(a) * q, Math.sin(a) * q * .42, (1.2 + z) * k, 0, TAU); c.fill(); } });
        c.restore();
        if (fight > 0 && !st.reduced) for (const m of rocks) { const e = (t * m.v + m.d) % 1, X = mix(R * 2.1, r * .72, Math.min(1, e / .72)), Y = mix(-R * 1.9, m.y * r * .5 - r * .2, Math.min(1, e / .72)); if (e < .72) { add(c, () => { const g = c.createLinearGradient(X + 40 * k, Y - 38 * k, X, Y); g.addColorStop(0, 'rgba(255,120,70,0)'); g.addColorStop(1, `rgba(255,226,180,${fight * cl(e * 6)})`); c.strokeStyle = g; c.lineWidth = 2.6; c.lineCap = 'round'; c.beginPath(); c.moveTo(X + 40 * k, Y - 38 * k); c.lineTo(X, Y); c.stroke(); }); glow(c, X, Y, 13 * k, [255, 190, 120], fight); } else { const q = (e - .72) / .28; glow(c, X, Y, (16 + 34 * q) * k, [255, 160, 90], fight * (1 - q)); } }
        c.restore();
        if (ready > 0 && calm > 0) st.sign(c, spots[i].x, spots[i].y - R - 62 * k, 44 * Math.max(.85, Math.min(1, k)), ready * cl(1 - at.q * 4) * fade);
      }
    };
  }});
})();
