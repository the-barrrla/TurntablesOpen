/* Касание в ритуале сбора, заставка «Ткацкий стан» (static/ritual-touch.js берёт предмет по заставке).
   На планшете — тот же стан, что на телевизоре: голая основа в раме, полотно поделено на куски по местам (ячейки
   вокруг мест знака, как в сцене). Свой кусок обведён цветом места; куски пришедших уже сотканы их цветами. Касание:
   прилетает челнок с нитью цвета места и ткёт кусок проход за проходом снизу вверх, а в конце в нём проступает розетка —
   в стороне от знака, как на телевизоре. Звук — тот же: челнок в зеве, удар батана, «тлиньк».
   Фон — во весь экран: комната ткачихи в тёплой полутьме, под потолком на жерди качаются мотки пряжи, в углу у свечи тихо вращается прялка, в свете свечи пыль; от касания пламя вздрагивает. */
(function () {
  'use strict';
  (window.RitualTouch = window.RitualTouch || {}).loom = function (k) {
    const {g, seat, count, reduced, hue, HUES, TAU, clamp, ease, out, mix, rgb, frame, units, pct, arrived, glow, invite, shade, silhouette} = k;
    const Geo = window.RitualGeo, made = k.made();
    if (!made || !Geo) return null;
    // полотно в единицах сцены телевизора, уменьшенное до рамки планшета
    const COLS = 96, ROWS = 112, CW = 6, RH = 4.5, CY = -36, SCALE = .9, Z = .88;
    const X0 = -COLS * CW / 2, Y0 = CY - ROWS * RH / 2, WIDE = COLS * CW, TALL = ROWS * RH, YB = Y0 + TALL;
    const onCloth = p => ({x: p.x * SCALE, y: CY + (p.y + 2) * SCALE});
    const at = p => ({x: p.x * Z, y: (p.y - CY) * Z});
    const stars = made.pts.map(p => onCloth({x: p.sx, y: p.sy}));
    const rect = [{x: X0, y: Y0}, {x: X0 + WIDE, y: Y0}, {x: X0 + WIDE, y: YB}, {x: X0, y: YB}];
    const cells = Geo.voronoi(stars, rect);
    const open = (x, y) => Math.abs(x) < WIDE / 2 - 54 && Math.abs(y - CY) < TALL / 2 - 52;
    const marks = Geo.marks(cells.map(poly => Geo.spots(poly, 34, open)), stars, Geo.lines(made, onCloth, 8), 3301 + count);
    const pieces = cells.map(poly => poly.map(at)), me = pieces[seat], rose = at(marks[seat]);
    const box = me.reduce((b, p) => ({x0: Math.min(b.x0, p.x), x1: Math.max(b.x1, p.x), y0: Math.min(b.y0, p.y), y1: Math.max(b.y1, p.y)}), {x0: 1e9, x1: -1e9, y0: 1e9, y1: -1e9});
    const mid = {x: (box.x0 + box.x1) / 2, y: (box.y0 + box.y1) / 2};
    const WEAVE_AT = 320, WEAVE = 1500, PASSES = 9, ROSE = WEAVE_AT + WEAVE;
    const fromLeft = mid.x < 0;
    const L = X0 * Z, R = (X0 + WIDE) * Z, TOPY = (Y0 - CY) * Z, BOTY = (YB - CY) * Z;
    const fluff = k.sparksOf();

    const path = poly => { g.beginPath(); poly.forEach((p, i) => i ? g.lineTo(p.x, p.y) : g.moveTo(p.x, p.y)); g.closePath(); };
    // сотканный кусок: поле цвета места в рядах утка
    function woven(poly, col, level, top = -1e9) {
      g.save(); path(poly); g.clip();
      g.fillStyle = rgb(col.map(v => v * level)); g.fillRect(L, Math.max(TOPY, top), R - L, BOTY - Math.max(TOPY, top));
      g.globalAlpha = .16; g.fillStyle = '#000';
      for (let y = BOTY; y > Math.max(TOPY, top); y -= RH * Z * 2) g.fillRect(L, y - RH * Z, R - L, RH * Z * .5);
      g.restore();
    }
    function rosette(x, y, r, col, a) {
      if (a <= 0) return;
      g.save(); g.globalAlpha = a; g.translate(x, y);
      g.fillStyle = rgb(col.map(v => mix(v, 255, .5)));
      g.beginPath(); for (let n = 0; n < 16; n++) { const t = n / 16 * TAU, rr = n % 2 ? r * .45 : r; if (n) g.lineTo(Math.cos(t) * rr, Math.sin(t) * rr); else g.moveTo(Math.cos(t) * rr, Math.sin(t) * rr); }
      g.closePath(); g.fill();
      g.fillStyle = rgb(col.map(v => v * .6)); g.beginPath(); g.moveTo(0, -r * .4); g.lineTo(r * .4, 0); g.lineTo(0, r * .4); g.lineTo(-r * .4, 0); g.closePath(); g.fill();
      g.restore();
    }

    // фон во весь экран: тёплая полутьма, мотки пряжи на жерди, прялка, свеча на табурете, пыль
    const Bk = k.back, bk = k.bg, DUST = Bk.motes(111, 34, {size: 1.2, color: [255, 214, 160], alpha: .22, speed: .04, sway: .02});
    const YARN = [[150, 70, 54], [70, 92, 130], [150, 120, 60], [86, 110, 74], [120, 80, 120]];
    const HANKS = Array.from({length: 7}, (_, i) => { const r = k.rng(1110 + i); return {x: (i + .5) / 7 + (r() - .5) * .05, len: .6 + r() * .4, wd: .8 + r() * .4, p: r() * TAU, c: YARN[i % 5]}; });
    function backdrop(now, T) {
      const {w, h} = Bk.size(), f = frame(), t = reduced ? 0 : now / 1000, big = Math.max(w, h), unit = Math.min(w, h);
      const bow = T < 0 || reduced ? 0 : Math.sin(Math.min(1, T / 1400) * Math.PI) * .7;
      Bk.fill([[0, '#120b06'], [.45, '#1c120a'], [.8, '#140d07'], [1, '#0a0604']]);
      const cx = w * .1, cy = h * .93, cs = unit * .06;
      bk.save(); bk.globalCompositeOperation = 'lighter'; Bk.spot(k.EMBER, cx, cy - cs, big * .55, .2 + .1 * bow); bk.restore();
      // жердь под потолком и мотки на ней
      const pole = Math.max(6, h * .035);
      bk.strokeStyle = '#070403'; bk.lineWidth = Math.max(3, unit * .012); bk.beginPath(); bk.moveTo(0, pole); bk.lineTo(w, pole); bk.stroke();
      for (const hk of HANKS) {
        const x = hk.x * w, len = unit * .15 * hk.len, wd = unit * .02 * hk.wd, sway = reduced ? 0 : Math.sin(t * .7 + hk.p) * .04;
        bk.save(); bk.translate(x, pole); bk.rotate(sway);
        // моток — тёмный силуэт: на шнурке, перекручен посередине; цвет пряжи едва угадывается, кромка тёплая от свечи
        const half = (y0, y1, ww) => { bk.moveTo(0, y0); bk.bezierCurveTo(ww, y0 + (y1 - y0) * .2, ww, y1 - (y1 - y0) * .2, 0, y1); bk.bezierCurveTo(-ww, y1 - (y1 - y0) * .2, -ww, y0 + (y1 - y0) * .2, 0, y0); };
        const skein = () => { bk.beginPath(); half(len * .12, len * .55, wd * 1.3); half(len * .55, len, wd * 1.5); };
        bk.strokeStyle = '#080503'; bk.lineWidth = 1.4; bk.beginPath(); bk.moveTo(0, 0); bk.lineTo(0, len * .12); bk.stroke();
        bk.fillStyle = rgb(hk.c.map(v => 7 + v * .1)); skein(); bk.fill();
        bk.strokeStyle = 'rgba(255,196,140,.12)'; bk.lineWidth = 1; skein(); bk.stroke();
        bk.restore();
      }
      // прялка в правом нижнем углу: колесо медленно вращается
      const wr = unit * .2, wx = w - wr * .75, wy = h - wr * .62, ang = t * .5;
      bk.strokeStyle = '#070403'; bk.lineWidth = Math.max(2, wr * .06);
      bk.beginPath(); bk.arc(wx, wy, wr, 0, TAU); bk.stroke();
      bk.lineWidth = Math.max(1, wr * .025); bk.beginPath();
      for (let i = 0; i < 10; i++) { const a = ang + i / 10 * TAU; bk.moveTo(wx, wy); bk.lineTo(wx + Math.cos(a) * wr, wy + Math.sin(a) * wr); }
      bk.stroke();
      bk.lineWidth = Math.max(2, wr * .05); bk.beginPath(); bk.moveTo(wx, wy); bk.lineTo(wx - wr * .5, h + 4); bk.moveTo(wx, wy); bk.lineTo(wx + wr * .4, h + 4); bk.stroke();
      bk.strokeStyle = 'rgba(255,190,130,.16)'; bk.lineWidth = Math.max(1, wr * .02); bk.beginPath(); bk.arc(wx, wy, wr + wr * .03, Math.PI * .7, Math.PI * 1.3); bk.stroke();
      // табурет и свеча
      bk.fillStyle = '#070403'; bk.fillRect(cx - cs * 1.4, cy, cs * 2.8, cs * .3); bk.fillRect(cx - cs * 1.1, cy, cs * .25, h - cy + 2); bk.fillRect(cx + cs * .85, cy, cs * .25, h - cy + 2);
      Bk.candle(cx, cy, cs, now, 1, bow);
      bk.save(); bk.globalCompositeOperation = 'lighter'; DUST(now, 0, h); bk.restore();
    }

    function draw(now, T) {
      const f = frame();
      g.save(); g.translate(f.x, f.y); g.scale(f.s, f.s); g.lineJoin = 'round'; g.lineCap = 'round';
      shade(0, 0, 400, .72, .9);
      const done = T < 0 ? 0 : reduced ? ease(T / 500) : clamp((T - WEAVE_AT) / WEAVE);
      const lit = T < 0 ? 0 : reduced ? 1 : ease((T - WEAVE_AT) / 600);
      // свеча где-то сбоку: тёплый свет на полотне
      g.save(); g.globalCompositeOperation = 'lighter'; glow(-120, -80, 380, .1 + .14 * lit, k.EMBER); g.restore();
      // основа: голые нити, по ним пробегает свет
      g.fillStyle = 'rgba(14,16,26,.85)'; g.fillRect(L, TOPY, R - L, BOTY - TOPY);
      const run = reduced ? -1 : ((now / 5200) % 1.6) - .3;
      for (let c = 0; c < COLS; c++) {
        const x = (X0 + (c + .5) * CW) * Z, u = c / COLS, shine = Math.max(0, 1 - Math.abs(u - run) * 7);
        g.strokeStyle = `rgba(222,210,182,${.13 + .22 * shine})`; g.lineWidth = 1; g.beginPath(); g.moveTo(x, TOPY); g.lineTo(x, BOTY); g.stroke();
      }
      // куски: пришедших — сотканы их цветами, остальных — пунктир
      pieces.forEach((poly, i) => {
        if (i === seat) return;
        if (arrived.has(i)) { const c = HUES[i % HUES.length]; woven(poly, c, .55); rosette(at(marks[i]).x, at(marks[i]).y, 9, c.map(v => v * .7), .8); }
        g.setLineDash([6, 7]); g.strokeStyle = 'rgba(222,210,182,.22)'; g.lineWidth = 1.6; path(poly); g.stroke(); g.setLineDash([]);
      });
      // свой кусок ткётся снизу вверх
      if (done > 0) woven(me, hue, .92, mix(box.y1, box.y0, done));
      if (T < 0) {
        g.save(); g.globalCompositeOperation = 'lighter';
        g.strokeStyle = rgb(hue.map(v => mix(v, 255, .3)), reduced ? .5 : .3 + .22 * Math.sin(now / 520)); g.lineWidth = 3.4; path(me); g.stroke();
        g.restore();
      } else { g.strokeStyle = rgb(hue.map(v => mix(v, 255, .4)), .55); g.lineWidth = 1.8; path(me); g.stroke(); }
      // челнок: летит к куску, потом ходит туда-обратно по ряду, за ним — нить
      if (T >= 0 && !reduced && T < ROSE + 260) {
        let x, y;
        if (T < WEAVE_AT) { const q = out(T / WEAVE_AT); x = mix(fromLeft ? -360 : 360, fromLeft ? box.x0 : box.x1, q); y = box.y1 - 4; }
        else {
          const p = Math.min(PASSES, (T - WEAVE_AT) / (WEAVE / PASSES)), pass = Math.floor(p), q = p - pass, dir = (pass % 2 === 0) === fromLeft ? 1 : -1;
          const e = q * q * (3 - 2 * q);
          x = dir > 0 ? mix(box.x0, box.x1, e) : mix(box.x1, box.x0, e); y = mix(box.y1, box.y0, Math.min(1, p / PASSES)) - 4;
          if (pass < PASSES && Math.abs(q - .02) < .02 && !fluff['p' + pass]) { fluff['p' + pass] = true; fluff.burst(dir > 0 ? box.x0 : box.x1, y, 4, {speed: 60, life: 500, up: 6, size: 1.6, tint: hue}); }
        }
        const fade = 1 - clamp((T - ROSE) / 260);
        g.globalAlpha = fade;
        g.strokeStyle = rgb(hue.map(v => mix(v, 255, .3)), .8); g.lineWidth = 1.6; g.beginPath(); g.moveTo(fromLeft ? box.x0 : box.x1, y); g.lineTo(x, y); g.stroke();
        silhouette(() => { g.beginPath(); g.moveTo(x - 30, y); g.quadraticCurveTo(x, y - 11, x + 30, y); g.quadraticCurveTo(x, y + 11, x - 30, y); g.closePath(); }, '#2a1c12', 'rgba(255,220,170,.5)', 1.6);
        g.fillStyle = rgb(hue); g.fillRect(x - 8, y - 2.5, 16, 5);
        g.globalAlpha = 1;
      }
      // розетка проступает, когда кусок соткан
      const r = T < 0 ? 0 : reduced ? clamp((T - 300) / 300) : ease((T - ROSE) / 380);
      if (r > 0) {
        g.save(); g.globalCompositeOperation = 'lighter'; glow(rose.x, rose.y, 50 + 40 * (1 - r), .6 * r); g.restore();
        rosette(rose.x, rose.y, 15 * mix(1.5, 1, r), hue, r);
      } else if (T < 0) { g.strokeStyle = rgb(hue.map(v => mix(v, 255, .4)), .4); g.lineWidth = 1.6; g.beginPath(); g.arc(rose.x, rose.y, 8, 0, TAU); g.stroke(); }
      fluff.draw(now);
      // рама стана: верхний и нижний валы, стойки
      for (const y of [TOPY - 16, BOTY + 16]) silhouette(() => { g.beginPath(); g.rect(L - 26, y - 9, R - L + 52, 18); }, '#0a0807', 'rgba(255,220,170,.22)', 1.6);
      for (const x of [L - 18, R + 18]) silhouette(() => { g.beginPath(); g.rect(x - 8, TOPY - 40, 16, BOTY - TOPY + 80); }, '#0a0807', 'rgba(255,220,170,.18)', 1.6);
      if (T < 0) invite(mid.x, mid.y, now, 20, 70);
      g.restore();
    }

    function inside(poly, x, y) {
      let ok = false;
      for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
        const a = poly[i], b = poly[j];
        if ((a.y > y) !== (b.y > y) && x < (b.x - a.x) * (y - a.y) / (b.y - a.y) + a.x) ok = !ok;
      }
      return ok;
    }

    return {
      lead: ['Коснитесь своего куска полотна', 'Ваша нить вплетена'],
      hold: 2400,
      anchor: () => pct(mid),
      hit(px, py) { const p = units(px, py); return inside(me, p.x, p.y); },
      backdrop,
      draw,
      // как на телевизоре: челнок летит, проход за проходом — шорох в зеве и удар батана; в конце «тлиньк»
      sound(v) {
        const now = v.ctx.currentTime, start = WEAVE_AT / 1000, pass = WEAVE / PASSES / 1000;
        v.noise(now, .4, .02, 'bandpass', 700, 2600, .4, 1.3);
        v.tlink(seat, .95, start);
        for (let i = 0; i < PASSES; i++) {
          v.noise(now + start + i * pass, .16, .014, 'bandpass', i % 2 ? 2600 : 1400, i % 2 ? 1400 : 2600, .2, 1.6);
          v.noise(now + start + i * pass + .15, .05, .04, 'lowpass', 1100, 280, .2);
        }
        v.tlink(seat, .5, ROSE / 1000, 1);
      }
    };
  };
})();
