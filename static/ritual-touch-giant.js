/* Касание в ритуале сбора, заставка «Каменный страж» (static/ritual-touch.js берёт предмет по заставке).
   На планшете — ладонь спящего великана: замшелая глыба с вырезанной руной, той же, что на телевизоре и на свитке
   (RitualGeo.stoneRune). Вокруг неё мелко — руны остальных, у пришедших горят. Касание: камень вздрагивает, руна наливается цветом
   места, сыплются камешки, а вдалеке великан на миг приоткрывает глаза.
   Фон — во весь экран: туманные горы, над ними голова и плечи спящего стража, на которых растёт лес. */
(function () {
  'use strict';
  (window.RitualTouch = window.RitualTouch || {}).giant = function (k) {
    const {g, seat, count, reduced, hue, HUES, TAU, ease, out, mix, rgb, frame, units, pct, arrived, glow, invite, shade, silhouette, rng} = k;
    const Geo = window.RitualGeo;
    if (!Geo) return null;
    const LIT = 300, RUN = 760, C = {x: 0, y: 96}, rune = Geo.stoneRune(seat), sparks = k.sparksOf(), rand = rng(210 + seat); let burst = false;
    const ROCK = [[-196, 262], [-214, 150], [-186, 30], [-120, -44], [-24, -72], [84, -62], [166, -6], [212, 96], [206, 200], [178, 262]];
    const pebbles = Array.from({length: 26}, () => ({x: (rand() - .5) * 330, y: -40 + rand() * 90, vx: (rand() - .5) * 90, d: rand() * 420, s: 2 + rand() * 5}));
    const others = Array.from({length: count}, (_, i) => i).filter(i => i !== seat), small = others.map((i, q) => { const a = Math.PI * (1.08 + .84 * (others.length > 1 ? q / (others.length - 1) : .5)); return {i, x: Math.cos(a) * 164, y: 122 + Math.sin(a) * 142}; });

    const Bk = k.back, bk = k.bg, skyStars = Bk.stars(111 + seat, 110), low = Bk.mist(112, 9), high = Bk.mist(113, 7), LOW = Bk.haze([140, 206, 200], .34), DUST = Bk.motes(114, 26, {speed: .05, size: 2, color: [190, 255, 230], alpha: .6, glow: 7, twinkle: .5});
    const far = Bk.profile([[-330, 30], [-100, -6], [140, 34], [330, 0]], 36, 4), near = Bk.profile([[-330, 206], [-120, 226], [120, 230], [330, 200]], 24, 8), BODY = [[-360, 200], [-300, 40], [-236, -70], [-150, -118], [-92, -140], [-84, -190], [-62, -246], [-20, -268], [26, -266], [66, -244], [86, -188], [94, -140], [154, -116], [240, -66], [302, 44], [360, 200]];
    const trees = Array.from({length: 46}, () => { const q = rand() * (BODY.length - 1), i = Math.floor(q), a = BODY[i], b = BODY[i + 1]; return i < 2 || i > 12 ? null : {x: mix(a[0], b[0], q - i), y: mix(a[1], b[1], q - i) + 4, h: 12 + rand() * 20}; }).filter(Boolean);
    function backdrop(now, T) {
      const {w, h} = Bk.size(), f = frame(), u = f.s, big = Math.max(w, h), breathe = reduced ? 0 : 2.4 * Math.sin(now / 1900), wake = T < 0 ? 0 : reduced ? .6 : ease((T - 700) / 500) * (1 - ease((T - 2100) / 700));
      Bk.fill([[0, '#040c16'], [.5, '#103848'], [.85, '#3f7f86'], [1, '#94bca8']], 0, f.y + 190 * u); skyStars(now, 0, f.y, .9);
      bk.save(); bk.globalCompositeOperation = 'lighter'; Bk.spot(Bk.haze([90, 190, 190], 1), f.x, f.y - 150 * u, big * .5, .32); bk.restore();
      Bk.ridge(Bk.across(far), '#235361', 'rgba(170,230,220,.16)'); low(now, f.y + 60 * u, 150 * u, LOW, .7);
      // спящий страж за глыбой
      bk.save(); bk.translate(f.x, f.y + breathe * u); bk.scale(u, u); bk.beginPath(); bk.moveTo(BODY[0][0], 420); bk.lineTo(...BODY[0]); for (let i = 1; i < BODY.length - 1; i++) { const [x, y] = BODY[i], [nx, ny] = BODY[i + 1]; bk.quadraticCurveTo(x, y, (x + nx) / 2, (y + ny) / 2); } bk.lineTo(...BODY[BODY.length - 1]); bk.lineTo(360, 420); bk.closePath();
      const l = bk.createLinearGradient(0, -270, 0, 260); l.addColorStop(0, '#16404b'); l.addColorStop(1, '#061319'); bk.fillStyle = l; bk.fill(); bk.strokeStyle = 'rgba(180,240,230,.4)'; bk.lineWidth = 2; bk.stroke();
      bk.fillStyle = '#071a21'; for (const p of trees) { bk.beginPath(); for (let q = 0; q < 3; q++) { const y = p.y - p.h * q * .27, s = p.h * (.26 - q * .06); bk.moveTo(p.x - s, y); bk.lineTo(p.x, y - p.h * .46); bk.lineTo(p.x + s, y); } bk.fill(); }
      bk.strokeStyle = 'rgba(180,240,230,.36)'; bk.lineWidth = 1.8; bk.beginPath(); bk.moveTo(-72, -206); bk.quadraticCurveTo(-30, -194, -6, -202); bk.quadraticCurveTo(-14, -166, 0, -162); bk.quadraticCurveTo(14, -166, 6, -202); bk.quadraticCurveTo(30, -194, 72, -206); bk.moveTo(-42, -146); bk.quadraticCurveTo(0, -152, 42, -146); bk.stroke();
      for (const s of [-1, 1]) { bk.strokeStyle = 'rgba(2,8,12,.9)'; bk.lineWidth = 4; bk.beginPath(); bk.moveTo(s * 20, -181); bk.quadraticCurveTo(s * 34, -177, s * 50, -184); bk.stroke(); if (wake > 0) { bk.save(); bk.globalCompositeOperation = 'lighter'; Bk.spot(k.tinted([255, 224, 146]), s * 35, -181, 62, .9 * wake); bk.restore(); bk.fillStyle = `rgba(255,244,204,${wake})`; bk.beginPath(); bk.ellipse(s * 35, -181, 15, 4.6 * wake, s * -.12, 0, TAU); bk.fill(); } }
      bk.restore(); high(now, f.y + 130 * u, 190 * u, LOW, .9); Bk.ridge(Bk.across(near), '#051017', 'rgba(150,220,210,.2)'); DUST(now, h * .2, h);
    }

    const strokes = (line, x, y, s) => { g.beginPath(); for (const run of line) run.forEach(([a, b], i) => i ? g.lineTo(x + a * s, y + b * s) : g.moveTo(x + a * s, y + b * s)); g.stroke(); };
    function rock() { g.beginPath(); g.moveTo(...ROCK[0]); for (let i = 1; i < ROCK.length - 1; i++) { const [x, y] = ROCK[i], [nx, ny] = ROCK[i + 1]; g.quadraticCurveTo(x, y, (x + nx) / 2, (y + ny) / 2); } g.lineTo(...ROCK[ROCK.length - 1]); g.closePath(); }
    function draw(now, T) {
      const f = frame(), on = T < 0 ? 0 : reduced ? 1 : ease((T - LIT) / RUN), hit = T < 0 || reduced ? 0 : Math.exp(-Math.pow((T - LIT - 420) / 330, 2)), shake = T < 0 || reduced ? 0 : 3 * Math.exp(-T / 460) * Math.sin(T / 24);
      g.save(); g.translate(f.x, f.y); g.scale(f.s, f.s); g.lineCap = g.lineJoin = 'round'; g.translate(shake, 0); shade(0, 150, 320, .6, .7);
      const edge = g.createLinearGradient(0, 60, 0, 250); edge.addColorStop(0, 'rgba(190,244,234,.5)'); edge.addColorStop(1, 'rgba(190,244,234,0)'); const deep = g.createLinearGradient(0, 40, 0, 250); deep.addColorStop(0, '#0a1e27'); deep.addColorStop(1, '#051017'); silhouette(rock, deep, edge, 2.6);
      g.save(); rock(); g.clip(); const l = g.createRadialGradient(-40, -60, 20, 0, 60, 330); l.addColorStop(0, 'rgba(120,196,190,.4)'); l.addColorStop(1, 'rgba(3,10,14,.6)'); g.fillStyle = l; g.fillRect(-230, -90, 460, 380); const foot = g.createLinearGradient(0, 150, 0, 256); foot.addColorStop(0, 'rgba(5,16,23,0)'); foot.addColorStop(1, 'rgba(5,16,23,1)');
      if (on > 0) { g.globalCompositeOperation = 'lighter'; glow(C.x, C.y, 260, .5 * on + .35 * hit); g.globalCompositeOperation = 'source-over'; }
      g.strokeStyle = 'rgba(170,236,226,.16)'; g.lineWidth = 2; g.beginPath(); g.moveTo(-190, 40); g.quadraticCurveTo(-120, 70, -128, 140); g.lineTo(-150, 260); g.moveTo(150, -10); g.quadraticCurveTo(120, 50, 142, 120); g.lineTo(130, 262); g.stroke(); g.fillStyle = foot; g.fillRect(-230, 150, 460, 120);
      g.restore();
      // мох по верхнему краю
      g.fillStyle = '#12382f'; for (let x = -128; x < 160; x += 11) { const y = -66 + Math.pow((x + 4) / 150, 2) * 56 + 4, s = 6 + (x * 7 % 5 + 5) % 5; g.beginPath(); g.ellipse(x, y, s * 1.5, s * .8, x / 300, 0, TAU); g.fill(); }
      // руны остальных
      for (const p of small) { const here = arrived.has(p.i), col = HUES[p.i % HUES.length], line = Geo.stoneRune(p.i); if (here) { g.save(); g.globalCompositeOperation = 'lighter'; glow(p.x, p.y, 48, .7, k.tinted(col)); g.restore(); } g.strokeStyle = here ? rgb(col.map(v => mix(v, 255, .45))) : 'rgba(170,236,226,.24)'; g.lineWidth = here ? 3.4 : 2; strokes(line, p.x, p.y, 1.7); }
      // своя: вырезана, потом наливается светом
      g.strokeStyle = 'rgba(1,6,9,.95)'; g.lineWidth = 19; strokes(rune, C.x, C.y, 8.6); g.strokeStyle = rgb(hue.map(v => mix(v, 255, .2)), T < 0 ? (reduced ? .34 : .26 + .14 * Math.sin(now / 520)) : .4); g.lineWidth = 3; strokes(rune, C.x, C.y, 8.6);
      if (on > 0) { g.save(); g.globalCompositeOperation = 'lighter'; g.strokeStyle = rgb(hue, .4 * on); g.lineWidth = 26; strokes(rune, C.x, C.y, 8.6); g.strokeStyle = rgb(hue.map(v => mix(v, 255, .3)), on); g.lineWidth = 12; strokes(rune, C.x, C.y, 8.6); g.restore(); g.strokeStyle = rgb(hue.map(v => mix(v, 255, .85)), on); g.lineWidth = 5; strokes(rune, C.x, C.y, 8.6); }
      if (T >= 0 && !reduced) { g.fillStyle = '#0b222b'; for (const p of pebbles) { const a = (T - 120 - p.d) / 1000; if (a < 0 || a > 1.3) continue; g.beginPath(); g.arc(p.x + p.vx * a, p.y + 330 * a * a, p.s, 0, TAU); g.fill(); } }
      if (T < 0) burst = false; else if (T >= LIT + 300 && !burst) { burst = true; sparks.burst(C.x, C.y, 30, {speed: 260, up: 60}); }
      if (T >= LIT + 300 && !reduced) { const q = (T - LIT - 300) / 1000; if (q < 1) { g.strokeStyle = rgb(hue.map(v => mix(v, 255, .5)), .6 * (1 - q)); g.lineWidth = 2.6; g.beginPath(); g.arc(C.x, C.y, 80 + out(q) * 150, 0, TAU); g.stroke(); } }
      sparks.draw(now); if (T < 0) invite(C.x, C.y, now, 60, 122); g.restore();
    }
    return {
      lead: ['Коснитесь своей руны', 'Страж вас услышал'], hold: 2400, anchor: () => pct(C),
      hit(px, py) { const p = units(px, py); return Math.abs(p.x) < 200 && p.y > -70 && p.y < 262; }, backdrop, draw,
      // как на телевизоре: камень скрежещет, крошка сыплется, руна гудит
      sound(v) { const now = v.ctx.currentTime, lit = LIT / 1000; v.noise(now, .8, .06, 'lowpass', 240, 90, .5); for (let q = 0; q < 7; q++) v.noise(now + .12 + q * .11, .04, .014, 'bandpass', 1500 + q * 160, 900, .4, 3); v.boom(lit, .12); v.ping(147, now + lit + .1, .06, 2, .7); v.ping(294, now + lit + .12, .026, 1.7, .8); v.tlink(seat, .5, lit + .42); }
    };
  };
})();
