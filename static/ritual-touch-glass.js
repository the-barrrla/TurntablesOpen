/* Касание в ритуале сбора, заставка «Витраж» (static/ritual-touch.js берёт предмет по заставке).
   На планшете — то же круглое окно, что на телевизоре, пока отряд собирается (RitualGeo.glass, «plain»: стёкла
   нарезаны без знака). Окно тёмное, в нём ночь; стёкла уже пришедших горят своими цветами. Стёкла этого места
   еле теплятся его цветом, у его камня «дышит» свет — коснитесь. Касание: свет встаёт за камнем, стёкла загораются
   одно за другим от камня наружу, звенят, и вниз падает цветной луч с пылинками — как на телевизоре в ту же секунду.
   Цвет места — HUES из static/ritual.js (тот же порядок мест).
   Фон — во весь экран: тёмный собор, по бокам окна столбы нефа, из окна вниз и влево на пол падает бледный лунный свет — после касания он цвета места, — под окном горят свечи, в воздухе пыль. */
(function () {
  'use strict';
  const TAU = Math.PI * 2, R = 300;
  const HUES = [[226, 74, 78], [74, 134, 238], [62, 186, 124], [238, 178, 58], [158, 100, 228], [46, 190, 204], [238, 116, 172], [242, 142, 62]];
  const CHARGE = 260, SPREAD = 3.2, BEAM = 1.96;           // как в сцене телевизора: свет набирается, бежит от камня, луч вниз и влево
  const clamp = v => Math.max(0, Math.min(1, v));
  const ease = v => { v = clamp(v); return v * v * (3 - 2 * v); };
  const mix = (a, b, n) => a + (b - a) * n;
  const rgb = (c, a = 1) => `rgba(${Math.round(c[0])},${Math.round(c[1])},${Math.round(c[2])},${a})`;
  function rng(seed) {
    return () => { seed |= 0; seed = seed + 0x6D2B79F5 | 0; let t = Math.imul(seed ^ seed >>> 15, 1 | seed); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
  }

  window.RitualTouch = window.RitualTouch || {};
  window.RitualTouch.glass = function (env) {
    const {g, box, seat, count, sign, reduced, sprite} = env;
    const made = window.RitualSigns.layout(sign, count), Geo = window.RitualGeo;
    if (!made || !Geo) return null;
    const win = Geo.glass(made, R, .88, true), jewel = win.marks[seat], hue = HUES[seat % HUES.length];
    const cells = win.cells, mine = cells.filter(c => c.owner === seat);
    const part = (() => { let x = 0, y = 0, a = 0; for (const c of mine) { x += c.x * c.area; y += c.y * c.area; a += c.area; } return a ? {x: x / a, y: y / a, r: Math.sqrt(a / Math.PI)} : {x: jewel.x, y: jewel.y, r: 40}; })();
    const farMax = Math.max(1, ...mine.map(c => c.far));
    const GLOW = sprite(hue.join(',')), WHITE = sprite('255,250,236');
    const arrived = new Set();
    const glints = [];
    const dust = Array.from({length: 46}, (_, k) => { const r = rng(91 + k); return {q: r(), w: r() * 2 - 1, v: .012 + r() * .02, p: r() * TAU, size: .7 + r() * 1.3}; });

    // окно в пикселях: центр — середина рамки .touch-sky, радиус — почти половина её ширины
    let c = {x: 0, y: 0}, s = 1, sheets = null, sheetScale = 0;
    function place() {
      const r = box.getBoundingClientRect();
      c = {x: r.left + r.width / 2, y: r.top + r.height / 2}; s = r.width * .48 / R;
    }
    const X = p => c.x + p.x * s, Y = p => c.y + p.y * s;
    function shape(poly, ctx, k = 1, ox = 0, oy = 0) { ctx.beginPath(); poly.forEach((p, i) => i ? ctx.lineTo(ox + p.x * k, oy + p.y * k) : ctx.moveTo(ox + p.x * k, oy + p.y * k)); ctx.closePath(); }

    // Листы окна: тёмные стёкла с ночью, горящие стёкла, свинцовая сетка. Рисуются заново, только когда меняется размер.
    function paint() {
      const dpr = Math.min(devicePixelRatio || 1, 2), k = s * dpr, half = Math.ceil((R + 14) * k), size = half * 2;
      const sheet = () => { const cv = document.createElement('canvas'); cv.width = cv.height = size; const x = cv.getContext('2d'); x.translate(half, half); return {cv, x}; };
      const glassSheet = (color, night) => {
        const {cv, x} = sheet(), rand = rng(977);
        for (const cell of cells) {
          const col = color(cell), r = Math.sqrt(cell.area / Math.PI) * 1.7 * k;
          const gr = x.createRadialGradient((cell.x - r / k * .16) * k, (cell.y - r / k * .2) * k, 0, cell.x * k, cell.y * k, r);
          gr.addColorStop(0, rgb(col.map(v => mix(v, 255, night ? .1 : .24)))); gr.addColorStop(.5, rgb(col)); gr.addColorStop(1, rgb(col.map(v => v * .58)));
          x.fillStyle = gr; shape(cell.poly, x, k); x.fill();
        }
        x.save(); x.beginPath(); x.arc(0, 0, R * k, 0, TAU); x.clip(); x.lineCap = 'round';
        if (night) {                     // за стеклом ночь: луна справа сверху, перед ней — голые ветви
          const moon = x.createRadialGradient(R * .42 * k, -R * .46 * k, 0, R * .42 * k, -R * .46 * k, R * 1.25 * k);
          moon.addColorStop(0, 'rgba(190,210,255,.5)'); moon.addColorStop(.12, 'rgba(150,176,240,.26)'); moon.addColorStop(.45, 'rgba(100,126,200,.08)'); moon.addColorStop(1, 'rgba(0,0,0,0)');
          x.globalCompositeOperation = 'lighter'; x.fillStyle = moon; x.fillRect(-R * k, -R * k, R * 2 * k, R * 2 * k); x.globalCompositeOperation = 'source-over';
          const twig = rng(4242);
          const branch = (bx, by, a, len, w, depth) => {
            const ex = bx + Math.cos(a) * len, ey = by + Math.sin(a) * len, mx = (bx + ex) / 2 + (twig() - .5) * len * .25, my = (by + ey) / 2 + (twig() - .5) * len * .25;
            x.lineWidth = w * k; x.beginPath(); x.moveTo(bx * k, by * k); x.quadraticCurveTo(mx * k, my * k, ex * k, ey * k); x.stroke();
            if (depth <= 0 || len < 14) return;
            const kids = depth > 2 ? 2 : 2 + (twig() < .4 ? 1 : 0);
            for (let n = 0; n < kids; n++) branch(ex, ey, a + (n - (kids - 1) / 2) * (.42 + twig() * .3) + (twig() - .5) * .3, len * (.62 + twig() * .16), w * .62, depth - 1);
          };
          x.strokeStyle = 'rgba(4,5,11,.62)'; x.lineCap = 'round';
          branch(-R * 1.02, R * .78, -1.05, 150, 11, 5);
          branch(R * 1.04, R * .1, -2.45, 120, 9, 5);
          branch(-R * .2, R * 1.05, -1.75, 90, 7, 4);
        }
        for (let n = 0; n < 200; n++) {    // царапины и неровности старого стекла
          const a = rand() * TAU, d = Math.sqrt(rand()) * R, px = Math.cos(a) * d, py = Math.sin(a) * d;
          const dir = (n % 3 ? .9 : -.5) + (rand() - .5) * .5, len = 10 + rand() * 46;
          x.strokeStyle = n % 4 ? `rgba(255,255,255,${(.03 + rand() * .06).toFixed(3)})` : `rgba(0,0,0,${(.04 + rand() * .07).toFixed(3)})`;
          x.lineWidth = (.6 + rand() * 2.2) * k; x.beginPath(); x.moveTo(px * k, py * k); x.lineTo((px + Math.cos(dir) * len) * k, (py + Math.sin(dir) * len) * k); x.stroke();
        }
        const rim = x.createRadialGradient(0, 0, R * .5 * k, 0, 0, R * k);
        rim.addColorStop(0, 'rgba(4,5,12,0)'); rim.addColorStop(1, `rgba(4,5,12,${night ? .6 : .4})`);
        x.fillStyle = rim; x.fillRect(-R * k, -R * k, R * 2 * k, R * 2 * k); x.restore();
        return cv;
      };
      const dark = glassSheet(cell => [92, 116, 178].map(v => v * (.13 + .27 * cell.shade)), true);
      const lit = glassSheet(cell => {
        let col = HUES[cell.owner % HUES.length].map(v => Math.min(255, v * (.66 + .5 * cell.shade)));
        if (cell.tone > .86) col = col.map((v, j) => mix(v, [255, 240, 205][j], .4));
        else if (cell.tone < .16) col = col.map(v => v * .62);
        return col;
      }, false);
      const {cv: lead, x} = sheet();
      x.lineJoin = 'round'; x.lineCap = 'round'; x.strokeStyle = '#04050a'; x.lineWidth = 2.6 * k;
      for (const cell of cells) { shape(cell.poly, x, k); x.stroke(); }
      for (const p of win.marks) {        // оправы камней
        x.fillStyle = '#05060b'; x.beginPath(); x.arc(p.x * k, p.y * k, 12 * k, 0, TAU); x.fill();
        x.fillStyle = '#121624'; x.beginPath(); x.arc(p.x * k, p.y * k, 7.4 * k, 0, TAU); x.fill();
        x.strokeStyle = 'rgba(156,170,210,.3)'; x.lineWidth = .9 * k; x.beginPath(); x.arc(p.x * k, p.y * k, 9.8 * k, 0, TAU); x.stroke();
      }
      x.strokeStyle = '#04050a'; x.lineWidth = 8 * k; x.beginPath(); x.arc(0, 0, R * k, 0, TAU); x.stroke();
      x.strokeStyle = 'rgba(156,170,210,.16)'; x.lineWidth = 1.2 * k; x.beginPath(); x.arc(0, 0, (R + 5) * k, 0, TAU); x.stroke();
      // луч: узкий у окна, шире книзу, гаснет к концу; по краям мягкий
      const beam = document.createElement('canvas'); beam.width = 96; beam.height = 320;
      const bx = beam.getContext('2d'), w0 = part.r * .86, w1 = part.r * .86 + 170;
      for (let yy = 0; yy < 320; yy++) {
        const t = yy / 319, w = mix(w0 / w1, 1, t) * 48, a = Math.pow(1 - t, 1.6) * (t < .04 ? t / .04 : 1);
        const l = bx.createLinearGradient(48 - w, 0, 48 + w, 0);
        l.addColorStop(0, rgb(hue, 0)); l.addColorStop(.5, rgb(hue.map(v => mix(v, 255, .25)), a)); l.addColorStop(1, rgb(hue, 0));
        bx.fillStyle = l; bx.fillRect(48 - w, yy, w * 2, 1);
      }
      sheets = {dark, lit, lead, beam, half, dpr}; sheetScale = s;
    }

    // сколько света пропускает стекло, 0–1
    function bright(cell, now, T) {
      const cloud = reduced ? 1 : .87 + .13 * Math.sin(now / 2600 + cell.x * .013 + cell.y * .009 + cell.shade * 3);
      if (cell.owner !== seat) return arrived.has(cell.owner) ? .9 * cloud : 0;
      if (T < 0) return reduced ? .12 : (.09 + .07 * Math.sin(now / 520 - cell.far / 40)) * (cell.far < 60 ? 1 : .6);     // свои стёкла еле теплятся
      if (reduced) return ease(T / 500);
      let b = ease((T - CHARGE - cell.far * SPREAD) / 560);
      if (b < 1 && cell.far < 48) b = Math.max(b, .3 * ease(T / CHARGE));
      return Math.max(b, .12) * cloud;
    }

    // фон во весь экран: собор — столбы, лунный свет из окна на пол (после касания — цвета места), свечи, пыль
    const Bk = env.back, bk = env.bg, COLD = [168, 184, 228], COLDS = env.tinted(COLD);
    const MOTE = Bk.motes(97, 40, {size: 1.3, color: [214, 218, 240], alpha: .22, sway: .02, speed: .05});
    function backdrop(now, T) {
      place();
      const {w, h} = Bk.size(), rp = R * s, lit = T < 0 ? 0 : reduced ? ease(T / 500) : ease((T - 1200) / 900);
      const flick = T < 0 ? 0 : reduced ? 0 : Math.sin(Math.min(1, T / 1600) * Math.PI) * .5;
      Bk.fill([[0, '#030409'], [.5, '#08090f'], [.82, '#0a0a10'], [1, '#050509']]);
      for (const side of [-1, 1]) for (const d of [1.42, 2.7]) {
        const x = c.x + side * rp * d, half = rp * (d < 2 ? .2 : .26);
        if (x + half < 0 || x - half > w) continue;
        const col = bk.createLinearGradient(x - half, 0, x + half, 0);
        col.addColorStop(0, 'rgba(14,15,24,0)'); col.addColorStop(.25, 'rgba(14,15,24,.9)'); col.addColorStop(.75, 'rgba(14,15,24,.9)'); col.addColorStop(1, 'rgba(14,15,24,0)');
        bk.fillStyle = col; bk.fillRect(x - half, 0, half * 2, h);
        bk.fillStyle = `rgba(150,164,210,${d < 2 ? .07 : .04})`; bk.fillRect(x - side * half * .55, 0, Math.max(1, rp * .012), h);
      }
      const floor = Math.min(h - 8, c.y + rp * 1.6);
      Bk.beam(c.x - rp * .05, c.y + rp * .3, rp * 1.25, c.x - rp * .75, floor, rp * 2.1, COLD, .12 * (1 - lit));
      Bk.beam(c.x - rp * .05, c.y + rp * .3, rp * 1.25, c.x - rp * .75, floor, rp * 2.1, hue, .2 * lit);
      bk.fillStyle = 'rgba(3,3,6,.85)'; bk.fillRect(0, floor, w, h - floor);
      bk.fillStyle = 'rgba(150,160,200,.07)'; bk.fillRect(0, floor, w, 1);
      bk.save(); bk.globalCompositeOperation = 'lighter';
      Bk.spot(COLDS, c.x - rp * .75, floor, rp * 1.3, .2 * (1 - lit), .28); Bk.spot(GLOW, c.x - rp * .75, floor, rp * 1.4, .3 * lit, .28);
      bk.restore();
      for (let i = 0; i < 7; i++) {
        const x = c.x + rp * (-.72 + i * .24), size = rp * (.09 + .05 * ((i * 5) % 3) / 2);
        Bk.candle(x, floor, size, now, i, flick);
      }
      MOTE(now, 0, floor);
    }

    function draw(now, T) {
      place();
      if (!sheets || Math.abs(sheetScale - s) > .001) paint();
      const {dark, lit, lead, beam, half, dpr} = sheets, size = half * 2 / dpr, ox = c.x - half / dpr, oy = c.y - half / dpr;
      // окно стоит в темноте: мягкая тень вокруг рамки
      const sh = g.createRadialGradient(c.x, c.y, R * s * .9, c.x, c.y, R * s * 1.75);
      sh.addColorStop(0, 'rgba(3,4,10,.78)'); sh.addColorStop(1, 'rgba(3,4,10,0)');
      g.fillStyle = sh; g.fillRect(c.x - R * s * 1.8, c.y - R * s * 1.8, R * s * 3.6, R * s * 3.6);
      g.drawImage(dark, ox, oy, size, size);
      // горящие стёкла: каждое — своя доля света
      for (const cell of cells) {
        const a = bright(cell, now, T);
        if (a <= .004) continue;
        g.save(); shape(cell.poly, g, s, c.x, c.y); g.clip(); g.globalAlpha = Math.min(1, a);
        g.drawImage(lit, ox, oy, size, size); g.restore();
        if (cell.owner === seat && T >= 0 && !cell.rang && a > .6) { cell.rang = true; glints.push({x: cell.x, y: cell.y, t0: now}); }
      }
      g.save(); g.globalCompositeOperation = 'lighter';
      // свет сквозь стёкла: мягкое свечение над своей частью окна и над частями пришедших
      const level = T < 0 ? 0 : reduced ? 1 : ease((T - CHARGE) / (farMax * SPREAD + 400));
      if (level > 0) { const r = (part.r + 60) * s * 1.6; g.globalAlpha = .55 * level; g.drawImage(GLOW, X(part) - r, Y(part) - r, r * 2, r * 2); }
      // край своих стёкол светится сквозь свинец — видно, какие стёкла ваши
      if (T < 0) {
        g.globalAlpha = reduced ? .36 : .28 + .18 * Math.sin(now / 520); g.strokeStyle = rgb(hue.map(v => mix(v, 255, .3))); g.lineWidth = 3.2; g.lineJoin = 'round';
        for (const cell of mine) { shape(cell.poly, g, s, c.x, c.y); g.stroke(); }
      }
      g.restore();
      g.drawImage(lead, ox, oy, size, size);
      g.save(); g.globalCompositeOperation = 'lighter';
      // луч вниз и влево, в нём пылинки
      if (level > 0) {
        const a = BEAM, len = 560 * s * 1.9, w1 = (part.r * .86 + 170) * s;
        g.save(); g.translate(X(part), Y(part)); g.rotate(a - Math.PI / 2);
        g.globalAlpha = .5 * level; g.drawImage(beam, -w1, 0, w1 * 2, len);
        for (const d of dust) {
          const q = (d.q + (reduced ? 0 : now / 1000 * d.v)) % 1, w = d.w * mix(part.r * .86, part.r * .86 + 170, q) * s * .8;
          const tw = .5 + .5 * Math.sin(now / 600 + d.p);
          g.globalAlpha = level * (1 - q) * .8 * tw; g.drawImage(WHITE, w - d.size * 3, q * len - d.size * 3, d.size * 6, d.size * 6);
        }
        g.restore();
      }
      // камень места: до касания свет за ним «дышит» и зовёт, после — вспыхивает и горит ровно
      const jx = X(jewel), jy = Y(jewel);
      if (T < 0) {
        const b = reduced ? .6 : .5 + .5 * Math.sin(now / 520), r = 16 + 8 * b;
        g.globalAlpha = .55 + .35 * b; g.drawImage(GLOW, jx - r * 2, jy - r * 2, r * 4, r * 4);
        if (!reduced) for (let k = 0; k < 2; k++) {
          const t = ((now + k * 1150) % 2300) / 2300;
          g.globalAlpha = .55 * (1 - t) * (1 - t); g.strokeStyle = rgb(hue.map(v => mix(v, 255, .35))); g.lineWidth = 1.4;
          g.beginPath(); g.arc(jx, jy, 10 + (1 - Math.pow(1 - t, 3)) * 40, 0, TAU); g.stroke();
        }
      } else {
        const p = reduced ? .4 : T < 220 ? ease(T / 220) : .4 + .6 * (1 - ease((T - 220) / 900)), r = 22 + 70 * p;
        g.globalAlpha = .9; g.drawImage(GLOW, jx - r, jy - r, r * 2, r * 2);
        g.globalAlpha = .5 + .5 * p; g.drawImage(WHITE, jx - r * .45, jy - r * .45, r * .9, r * .9);
      }
      // звон стёкол: на загоревшемся стекле — короткий блик
      for (let k = glints.length - 1; k >= 0; k--) {
        const gl = glints[k], t = (now - gl.t0) / 520;
        if (t >= 1) { glints.splice(k, 1); continue; }
        const r = 9 + 14 * Math.sin(t * Math.PI), x = X(gl), y = Y(gl);
        g.globalAlpha = Math.sin(t * Math.PI) * .9; g.drawImage(WHITE, x - r, y - r, r * 2, r * 2);
        g.strokeStyle = `rgba(255,252,240,${Math.sin(t * Math.PI) * .8})`; g.lineWidth = 1;
        g.beginPath(); g.moveTo(x - r * .9, y); g.lineTo(x + r * .9, y); g.moveTo(x, y - r * .9); g.lineTo(x, y + r * .9); g.stroke();
      }
      g.restore();
    }

    // как на телевизоре: «тлиньк» места, и стёкла звенят одно за другим, пока по ним бежит цвет
    function sound(v) {
      const at = (CHARGE + 40) / 1000;
      v.tlink(seat, 1, at);
      for (let k = 1; k <= 4; k++) v.tlink(seat + k * 2, .2 - k * .03, at + .14 + k * .14, 1);
      v.noise(v.ctx.currentTime + at + .05, 1, .016, 'highpass', 4200, 9000, .6);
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
      lead: ['Коснитесь своих стёкол', 'Ваши стёкла загорелись'],
      mask: false,                                       // окно целиком в рамке, гасить края не нужно
      hold: 2100,
      // кнопка касания — над камнем (в процентах рамки .touch-sky)
      anchor: () => ({left: 50 + jewel.x * .48 / R * 100, top: 50 + jewel.y * .48 / R * 100}),
      // своё стекло можно тронуть в любом месте
      hit(px, py) { place(); const x = (px - c.x) / s, y = (py - c.y) / s; return Math.hypot(x - jewel.x, y - jewel.y) < 26 || mine.some(cell => inside(cell.poly, x, y)); },
      state(d) { (d.players || []).forEach((p, i) => { if (i !== seat && p.joined) arrived.add(i); }); },      // как на телевизоре: горят все вошедшие
      backdrop,
      draw, sound
    };
  };
})();
