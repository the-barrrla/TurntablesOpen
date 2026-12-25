/* Заставка «Разбитое зеркало»: тёмный зал над чёрной водой, посреди него — пустая рама. Осколки висят в воздухе, тусклые.
   Приход: осколок игрока вспыхивает его цветом, в нём проступает силуэт. Все в сборе — осколки один за другим
   встают в раму, и на каждом — своя часть знака. Финал: трещины заливает золотом, по стеклу проходит блик.
   Осколки — настоящие куски этого зеркала: стекло делится между игроками так же, как знак. Общая часть — static/ritual-paint.js. */
(function () {
  'use strict';
  const P = window.RitualPaint, K = window.SceneKit, Geo = window.RitualGeo;
  if (!P) return;
  const {TAU, mix, cl, smooth, rng, rgba, tint, add, fog, sky, glow, nebula, stars, star, traveler, reflect, motes} = K;
  const X = 800, Y = 384, A = 196, B = 300, SIGN = {x: X, y: Y, k: .63}, LIT = 800, FLY = 1000, FLOOR = 726;

  P.intro('mirror', {name: 'Разбитое зеркало', label: 'Осколки участников', art(n, scene) {
    const rnd = rng(57 + n), pts = scene.geo.pts.map(p => ({x: SIGN.x + p.sx * SIGN.k, y: SIGN.y + (p.sy + 2) * SIGN.k}));
    const bound = Array.from({length: 64}, (_, k) => { const a = k / 64 * TAU; return {x: X + Math.cos(a) * A, y: Y + Math.sin(a) * B}; });
    // куски зеркала: возле звезды каждого игрока ещё по паре точек, стекло колется по ним; кусок — того, чья звезда ближе
    const sites = pts.map((p, i) => ({...p, own: i})), wide = Math.max(2, Math.round(17 / n));
    for (let i = 0; i < n; i++) for (let k = 0, tries = 0; k < wide && tries < 60; tries++) { const a = rnd() * TAU, d = 62 + rnd() * 130, x = pts[i].x + Math.cos(a) * d, y = pts[i].y + Math.sin(a) * d * 1.25; if (Math.pow((x - X) / A, 2) + Math.pow((y - Y) / B, 2) > .94 || sites.some(q => Math.hypot(q.x - x, q.y - y) < 58)) continue; sites.push({x, y, own: Geo.nearest(pts, x, y)}); k++; }
    const cells = Geo.voronoi(sites, bound).map((poly, k) => ({poly, own: sites[k].own, mid: Geo.centroid(poly)})).filter(c => c.poly.length > 2);
    const mine = pts.map((_, i) => cells.filter(c => c.own === i)), mid = mine.map(list => { const all = list.reduce((m, c) => m + c.mid.area, 0) || 1; return {x: list.reduce((m, c) => m + c.mid.x * c.mid.area, 0) / all, y: list.reduce((m, c) => m + c.mid.y * c.mid.area, 0) / all}; });
    const order = mid.map((_, i) => i).sort((a, b) => mid[a].x - mid[b].x || a - b), half = Math.ceil(n / 2);
    const shards = mid.map((m, i) => {
      const left = order.indexOf(i) < half, list = (left ? order.slice(0, half) : order.slice(half)).slice().sort((a, b) => mid[a].y - mid[b].y), k = list.indexOf(i), q = (k + .5) / list.length, big = Math.max(...mine[i].flatMap(c => c.poly.map(p => Math.hypot(p.x - m.x, p.y - m.y))));
      return {bits: mine[i].map(c => ({dx: c.mid.x - m.x, dy: c.mid.y - m.y, shape: c.poly.map(p => ({x: p.x - c.mid.x, y: p.y - c.mid.y})), turn: (rnd() - .5) * .5, k: rnd(), r: Math.max(...c.poly.map(p => Math.hypot(p.x - c.mid.x, p.y - c.mid.y)))})),
        mid: m, x: X + (left ? -1 : 1) * (330 + 84 * ((k + (left ? 0 : 1)) % 2)), y: mix(140, 632, q), turn: (rnd() - .5) * .9, s: Math.min(1, 104 / big), p: rnd() * TAU, big};
    });
    // осколки не задевают раму: каждая горсть отодвинута от неё на свою ширину
    for (const s of shards) { const side = Math.sign(s.x - X), cs = Math.cos(s.turn), sn = Math.sin(s.turn), reach = Math.max(...s.bits.flatMap(b => b.shape.map(q => { const x = b.dx * 1.24 + q.x, y = b.dy * 1.24 + q.y; return -side * (x * cs - y * sn) * s.s; }))); s.x = X + side * Math.max(Math.abs(s.x - X), A + 62 + reach); }
    const joined = (i, st) => st.reduced ? st.all : smooth(st.times[i] / FLY);
    const pose = (i, st) => { const s = shards[i], q = joined(i, st), w = 1 - q; return {x: mix(s.x + (st.reduced ? 0 : 7 * Math.sin(st.t * .5 + s.p)), s.mid.x, q), y: mix(s.y + (st.reduced ? 0 : 10 * Math.sin(st.t * .62 + s.p * 2)), s.mid.y, q) - 60 * Math.sin(Math.PI * q), a: (s.turn + (st.reduced ? 0 : .09 * Math.sin(st.t * .43 + s.p))) * w * w, s: mix(s.s, 1, q), q}; };
    const path = (c, bit) => { c.beginPath(); bit.shape.forEach((p, k) => k ? c.lineTo(p.x, p.y) : c.moveTo(p.x, p.y)); c.closePath(); };
    const oval = (c, k = 0) => { c.beginPath(); c.ellipse(X, Y, A + k, B + k, 0, 0, TAU); };
    const spots = shards.map(s => ({x: s.x, y: s.y}));

    function shard(c, i, st) {
      const s = shards[i], p = pose(i, st), h = st.hue(i), on = st.on[i], f = st.flash[i], land = st.reduced || st.times[i] < FLY ? 0 : Math.pow(1 - cl((st.times[i] - FLY) / 700), 2), loose = 1 - p.q, gold = st.away[i].gold;
      if (on > 0) glow(c, p.x, p.y, 170 + 110 * f, h, (.5 * mix(.35, 1, loose) + .5 * f + .5 * land) * on);
      c.save(); c.translate(p.x, p.y); c.rotate(p.a); c.scale(p.s, p.s);
      for (const bit of s.bits) {
        c.save(); c.translate(bit.dx * (1 + .24 * loose), bit.dy * (1 + .24 * loose)); c.rotate(bit.turn * loose); path(c, bit);
        // стекло: в воздухе — цвета игрока, в раме — серебро с его отсветом; грани ловят свет по-разному
        const r = bit.r, a = bit.k * 1.4 - .7 + (st.reduced ? 0 : .5 * Math.sin(st.t * .35 + bit.k * 9)), x = Math.sin(a) * r, y = Math.cos(a) * r, g = c.createLinearGradient(-x, -y, x, y), silver = [[196, 204, 255], [70, 74, 140], [22, 22, 62]], mine = [tint(h, .72), tint(h, -.14), tint(h, -.66)], q = on * mix(.3, 1, loose), col = k => silver[k].map((v, m) => mix(v, mine[k][m], q)), lit = .4 + .6 * bit.k;
        g.addColorStop(0, rgba(col(0), mix(.42, .92, on) * mix(.62 * lit, 1, loose))); g.addColorStop(.42, rgba(col(1), .8)); g.addColorStop(1, rgba(col(2), .86)); c.fillStyle = g; c.fill();
        c.lineJoin = 'round'; c.strokeStyle = gold > 0 ? rgba([mix(226, 255, gold), mix(232, 208, gold), mix(255, 130, gold)], .9) : `rgba(226,232,255,${.32 + .5 * on})`; c.lineWidth = (1.5 + 1.5 * gold + 3 * land) / p.s; c.stroke();
        if (gold > 0) add(c, () => { c.strokeStyle = rgba([255, 190, 90], .26 * gold); c.lineWidth = 9; c.stroke(); });
        c.restore();
      }
      // отражение того, кто пришёл: видно только в самих осколках
      if (on > 0 && loose > 0) { c.save(); c.beginPath(); for (const bit of s.bits) { const o = 1 + .24 * loose, cs = Math.cos(bit.turn * loose), sn = Math.sin(bit.turn * loose); bit.shape.forEach((q, k) => { const x = bit.dx * o + q.x * cs - q.y * sn, y = bit.dy * o + q.x * sn + q.y * cs; k ? c.lineTo(x, y) : c.moveTo(x, y); }); c.closePath(); } c.clip(); traveler(c, 0, s.big * .8, s.big / 70, {col: `rgba(8,6,26,${.72 * on * loose})`, staff: 0, rim: rgba(tint(h, .7), .7 * on * loose)}); c.restore(); }
      c.restore();
    }

    return {
      sign: SIGN, spots, names: P.columns(spots, 628, 128, 640), litAt: LIT, lead: FLY, title: 822, vig: .5,
      back(c) {
        sky(c, [[0, '#04040f'], [.65, '#131138'], [1, '#2c2262']], FLOOR); nebula(c, [110, 80, 200], .4, 3, X, 350, 1800, 620, .05); stars(c, 170, 620, 8); fog(c, 640, 220, [120, 100, 210], .4, 8);
        // колонны зала в дымке
        for (const [x, w, a] of [[70, 74, .9], [1530, 74, .9], [236, 46, .5], [1364, 46, .5]]) { c.fillStyle = `rgba(9,7,30,${a})`; c.fillRect(x - w / 2, 0, w, FLOOR); c.fillRect(x - w * .72, FLOOR - 26, w * 1.44, 26); c.fillRect(x - w * .72, 0, w * 1.44, 40); c.fillStyle = `rgba(190,180,255,${.22 * a})`; c.fillRect(x + (x < X ? w / 2 - 2 : -w / 2), 40, 2, FLOOR - 66); }
      },
      live(c, t, st) {
        const got = st.on.reduce((m, v) => m + v, 0) / n, dawn = st.beat(3600, 6500);
        glow(c, X, Y, 620, [150, 140, 255], .2 + .22 * got + .14 * dawn); if (dawn > 0) glow(c, X, Y, 700, [255, 200, 120], .34 * dawn);
        // глубина рамы: темнота, в ней звёзды
        c.save(); oval(c); c.clip(); const g = c.createLinearGradient(X - A, Y - B, X + A, Y + B); g.addColorStop(0, '#15153e'); g.addColorStop(.5, '#06071c'); g.addColorStop(1, '#1c173f'); c.fillStyle = g; c.fillRect(X - A, Y - B, A * 2, B * 2); stars(c, 260, 700, 5, t); fog(c, Y + 160, 220, [130, 120, 230], .4, 4, t); c.restore();
        // пока зеркало пусто, на месте осколков — тонкие линии трещин
        c.save(); c.strokeStyle = 'rgba(190,196,255,.2)'; c.lineWidth = 1.2; shards.forEach((s, i) => { if (joined(i, st) >= 1) return; for (const bit of s.bits) { c.save(); c.translate(s.mid.x + bit.dx, s.mid.y + bit.dy); path(c, bit); c.stroke(); c.restore(); } }); c.restore();
        for (let i = 0; i < n; i++) if (joined(i, st) >= 1) shard(c, i, st);
        // рама: чёрный овал с золотой нитью, бусины, цветок наверху и ножки
        c.strokeStyle = '#0a0820'; c.lineWidth = 34; oval(c, 15); c.stroke(); c.strokeStyle = `rgba(255,214,146,${.62 + .3 * dawn})`; c.lineWidth = 2.6; oval(c, 0); c.stroke(); c.lineWidth = 1.7; oval(c, 31); c.stroke();
        for (let k = 0; k < 36; k++) { const q = k / 36 * TAU; c.fillStyle = `rgba(255,214,146,${.6 + .3 * dawn})`; c.beginPath(); c.arc(X + Math.cos(q) * (A + 15), Y + Math.sin(q) * (B + 15), k % 9 ? 2.2 : 6, 0, TAU); c.fill(); }
        c.fillStyle = '#0a0820'; for (const d of [-1, 1]) { c.beginPath(); c.moveTo(X + d * 60, Y + B + 20); c.quadraticCurveTo(X + d * 150, Y + B + 26, X + d * 176, FLOOR + 6); c.lineTo(X + d * 150, FLOOR + 6); c.quadraticCurveTo(X + d * 120, Y + B + 40, X + d * 30, Y + B + 32); c.closePath(); c.fill(); } c.fillRect(X - 70, Y + B + 14, 140, 18);
        c.strokeStyle = 'rgba(255,214,146,.7)'; c.lineWidth = 2.2; for (const d of [-1, 1]) { c.beginPath(); c.moveTo(X, Y - B - 30); c.bezierCurveTo(X + d * 16, Y - B - 66, X + d * 58, Y - B - 58, X + d * 48, Y - B - 34); c.bezierCurveTo(X + d * 42, Y - B - 24, X + d * 28, Y - B - 34, X + d * 36, Y - B - 42); c.stroke(); } star(c, X, Y - B - 40, 5, [255, 220, 160], .6 + .4 * got);
        for (let i = 0; i < n; i++) if (joined(i, st) < 1) shard(c, i, st);
        reflect(c, FLOOR, {t, a: .5, dark: [7, 6, 24], wob: 8}); if (st.gold > 0) glow(c, X, FLOOR + 40, 420, [255, 206, 130], .6 * st.gold, 50);
      },
      front(c, t, st) {
        // блик по целому стеклу
        const q = cl((st.ft - 3500) / 1500); if (st.finale && !st.reduced && q > 0 && q < 1) { c.save(); oval(c); c.clip(); add(c, () => { const x = mix(X - A - 260, X + A + 160, q), g = c.createLinearGradient(x - 90, 0, x + 90, 0); g.addColorStop(0, 'rgba(255,240,206,0)'); g.addColorStop(.5, 'rgba(255,236,200,.42)'); g.addColorStop(1, 'rgba(255,240,206,0)'); c.fillStyle = g; c.beginPath(); c.moveTo(x - 90, Y - B); c.lineTo(x + 160, Y - B); c.lineTo(x + 40, Y + B); c.lineTo(x - 210, Y + B); c.closePath(); c.fill(); }); c.restore(); }
        motes(c, 34, 9, [210, 214, 255], .55, t, [180, 90, 1240, 620], 6);
      },
      target: (i, st) => pose(i, st),
      // звук: осколок звенит; встаёт в раму — «дзынь»; финал — звон по кругу
      arrive(cue, i) { cue(120, v => { const now = v.ctx.currentTime; for (let k = 0; k < 5; k++) v.ping(2100 + 330 * ((k * 3 + i) % 5), now + k * .11, .008 + k * .002, .7, 1); }); },
      lit(v, i) { v.boom(.02, .05); v.ping([988, 1109, 1175, 1319, 1480, 1568, 1760, 1976][i % 8], v.ctx.currentTime, .024, 1.8, 1); },
      whole(cue) { for (let i = 0; i < n; i++) cue(FLY + i * P.T.signStagger, v => { const now = v.ctx.currentTime; v.ping(1976 + i * 110, now, .026, .9, .9); v.ping(2637 + i * 90, now + .03, .014, .6, .9); v.noise(now, .05, .02, 'highpass', 5000, 6500, .5); }); },
      finale(cue) { cue(3500, v => { const now = v.ctx.currentTime; for (let k = 0; k < 9; k++) v.ping(1047 * Math.pow(2, [0, 4, 7, 12, 16, 19, 24, 28, 31][k] / 12), now + k * .13, .018, 2.4, 1); }); }
    };
  }});
})();
