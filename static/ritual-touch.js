// Ритуал сбора, игрок с аккаунтом: касание своего предмета из заставки сбора. Небо то же, что на экране ожидания
// (static/ritual-player.js): северное сияние, мерцающие звёзды, падающая звезда. На нём — предмет игрока. У заставки
// «Созвездие» это звёзды знака на столько мест, сколько за столом, и его звезда: тёплая, с лучами и «дышащими» кольцами;
// чужие тусклые; линий знака нет, чтобы знак не угадали до финала. Касание: звезда вспыхивает, расходятся кольца и
// искры, волна от неё на миг согревает чужие звёзды. У остальных заставок свой предмет — window.RitualTouch[заставка]
// из static/ritual-touch-<заставка>.js: стёкла витража, обрывок карты, камень круга и так далее. Ему передаётся общий
// набор (kit): цвет места, рамка рисунка, огонь, искры, кольца, звуки как на телевизоре. У предмета может быть и свой
// фон (mode.backdrop) — место его заставки во весь экран: тогда неба нет, а при уходе к экрану ожидания фон тает в
// небо, которое там ждёт. Экран ожидания открывается,
// когда отыграет касание; отметка уходит на сервер сразу (action=touch). Пока ждём касания, страница следит за сбором: Мастер мог впустить игрока вручную,
// вернуть сбор к началу или закончить его.
// Для репетиции в лаборатории (animation-lab/ritual-tablet.html) у #touch есть ещё два признака; сервер их не ставит:
// data-stay — после касания экран остаётся (не уходит к экрану ожидания), data-done — игрок уже коснулся: предмет сразу в
// состоянии «после касания». В обоих случаях экран и дальше следит, кто ещё вошёл.
(() => {
  const box = document.getElementById('touch');
  if (!box) return;
  const body = document.body, form = box.querySelector('.touch-sky'), star = form.querySelector('.touch-star');
  const lead = box.querySelector('.touch-lead');
  const count = +box.dataset.count, mine = +box.dataset.star;
  const reduced = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const stay = box.dataset.stay === '1', done = box.dataset.done === '1';
  let hush = done;      // уже коснувшийся: разовые искры касания не вспыхивают заново при открытии экрана
  try { if (box.dataset.signDef) RitualSigns.add(JSON.parse(box.dataset.signDef)); } catch { /* останется первый знак */ }
  const signId = RitualSigns.has(box.dataset.sign) ? box.dataset.sign : RitualSigns.DEFAULT;

  const canvas = document.createElement('canvas');
  canvas.className = 'touch-canvas';
  canvas.setAttribute('aria-hidden', 'true');
  body.insertBefore(canvas, body.firstChild);
  const g = canvas.getContext('2d');
  const AB = document.createElement('canvas'), ag = AB.getContext('2d');   // сияние в 1/8 разрешения: растянутое, само размывается
  // предмет заставки рисуется на своём слое (ig): потом у слоя мягко гаснут верх и низ — земля и скалы не обрываются линией
  const layer = document.createElement('canvas'), ig = layer.getContext('2d');
  const back = document.createElement('canvas'), bg = back.getContext('2d');     // свой фон заставки, во весь экран
  const rnd = Math.random, TAU = Math.PI * 2;
  const clamp = v => Math.max(0, Math.min(1, v));
  const ease = v => { v = clamp(v); return v * v * (3 - 2 * v); };
  const out = v => 1 - Math.pow(1 - clamp(v), 3);
  let width, height;
  function resize() {
    width = innerWidth; height = innerHeight;
    const s = Math.min(devicePixelRatio || 1, 2);
    canvas.width = width * s; canvas.height = height * s; g.setTransform(s, 0, 0, s, 0, 0);
    layer.width = back.width = canvas.width; layer.height = back.height = canvas.height;
    AB.width = Math.max(40, Math.ceil(width / 8)); AB.height = Math.max(30, Math.ceil(height / 8));
  }
  resize(); addEventListener('resize', resize);

  function sprite(rgb) {
    const c = document.createElement('canvas'); c.width = c.height = 64;
    const x = c.getContext('2d'), r = x.createRadialGradient(32, 32, 0, 32, 32, 32);
    r.addColorStop(0, 'rgba(255,255,255,1)'); r.addColorStop(.1, 'rgba(' + rgb + ',.85)');
    r.addColorStop(.32, 'rgba(' + rgb + ',.22)'); r.addColorStop(1, 'rgba(' + rgb + ',0)');
    x.fillStyle = r; x.fillRect(0, 0, 64, 64); return c;
  }
  const TINTS = ['235,240,255', '190,214,255', '255,226,188'], GLOW = TINTS.map(sprite);
  const GOLD = '255,214,140', WARM = sprite(GOLD), PALE = sprite('205,218,250');

  // ---- Общий набор для предметов заставок -------------------------------------------------------------
  // Цвет места — тот же, что на телевизоре (HUES в static/ritual.js, по порядку мест).
  const HUES = [[226, 74, 78], [74, 134, 238], [62, 186, 124], [238, 178, 58], [158, 100, 228], [46, 190, 204], [238, 116, 172], [242, 142, 62]];
  const hue = HUES[mine % HUES.length], mix = (a, b, n) => a + (b - a) * n;
  const rgb = (c, a = 1) => `rgba(${Math.round(c[0])},${Math.round(c[1])},${Math.round(c[2])},${a})`;
  function rng(seed) {
    return () => { seed |= 0; seed = seed + 0x6D2B79F5 | 0; let t = Math.imul(seed ^ seed >>> 15, 1 | seed); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
  }
  // Рамка рисунка: середина формы .touch-sky, 600 единиц — её ширина. Предметы рисуются в этих единицах.
  function frame() { const r = form.getBoundingClientRect(); return {x: r.left + r.width / 2, y: r.top + r.height / 2, s: r.width / 600}; }
  const units = (px, py) => { const f = frame(); return {x: (px - f.x) / f.s, y: (py - f.y) / f.s}; };
  const pct = p => ({left: 50 + p.x / 6, top: 50 + p.y / 6});
  const arrived = new Set();      // места, чьи игроки уже вошли (по /ritual/state)
  const tints = new Map();
  const tinted = c => { const k = c.join(','); if (!tints.has(k)) tints.set(k, sprite(k)); return tints.get(k); };
  const SOFT = tinted(hue), WHITE = sprite('255,250,236'), EMBER = sprite('255,168,82');
  // Пятно света: спрайт растягивается до радиуса `r`.
  function glow(x, y, r, a, spr = SOFT) { if (a <= 0 || r <= 0) return; ig.globalAlpha = Math.min(1, a); ig.drawImage(spr, x - r, y - r, r * 2, r * 2); ig.globalAlpha = 1; }
  // Кольца-приглашения «коснись меня» цвета места; при reduced motion — одно неподвижное кольцо.
  function invite(x, y, now, r0 = 12, r1 = 52, sy = 1) {
    ig.save(); ig.lineWidth = 2.6; ig.strokeStyle = rgb(hue.map(v => mix(v, 255, .4)));
    if (reduced) { ig.globalAlpha = .45; ig.beginPath(); ig.ellipse(x, y, (r0 + r1) / 2, (r0 + r1) / 2 * sy, 0, 0, TAU); ig.stroke(); ig.restore(); return; }
    for (let k = 0; k < 2; k++) {
      const c = ((now + k * 1150) % 2300) / 2300, r = r0 + out(c) * (r1 - r0);
      ig.globalAlpha = .6 * (1 - c) * (1 - c); ig.beginPath(); ig.ellipse(x, y, r, r * sy, 0, 0, TAU); ig.stroke();
    }
    ig.restore();
  }
  // Пламя: несколько языков-капель, снаружи цвет места, внутри тёплое, в сердце белое. `size` — высота, `level` 0–1.
  function flame(x, y, size, now, level, seed = 0, tint = hue) {
    if (level <= 0) return;
    const h = size * level, w = h * .42;
    ig.save(); ig.globalCompositeOperation = 'lighter';
    glow(x, y - h * .35, h * 1.7, .5 * level, tinted(tint));
    glow(x, y - h * .3, h * .9, .45 * level, EMBER);
    const layers = [[1, tint.map(v => mix(v, 255, .12)), .8], [.72, [255, 186, 96], .8], [.46, [255, 236, 190], .9], [.24, [255, 255, 245], 1]];
    for (const [k, col, a] of layers) {
      const sway = reduced ? 0 : Math.sin(now / 130 + seed + k * 4) * w * .22 * k + Math.sin(now / 71 + seed * 2) * w * .08;
      const hh = h * k * (reduced ? 1 : .9 + .12 * Math.sin(now / 97 + seed + k * 7)), ww = w * (.4 + .6 * k);
      const l = ig.createLinearGradient(0, y, 0, y - hh);
      l.addColorStop(0, rgb(col, a)); l.addColorStop(.7, rgb(col, a * .7)); l.addColorStop(1, rgb(col, 0));
      ig.fillStyle = l; ig.beginPath(); ig.moveTo(x - ww, y);
      ig.bezierCurveTo(x - ww, y - hh * .45, x + sway - ww * .2, y - hh * .7, x + sway, y - hh);
      ig.bezierCurveTo(x + sway + ww * .2, y - hh * .7, x + ww, y - hh * .45, x + ww, y);
      ig.quadraticCurveTo(x, y + ww * .5, x - ww, y); ig.fill();
    }
    ig.restore();
  }
  // Искры: облачко точек, которые разлетаются, тормозят, всплывают на `up` и гаснут. Координаты — единицы рисунка.
  function sparksOf() {
    const list = [];
    return {
      burst(x, y, n, {speed = 220, life = 900, up = 40, size = 2.4, spread = TAU, dir = 0, tint = null} = {}) {
        if (reduced || hush) return;
        const t0 = performance.now(), spr = tint ? tinted(tint) : SOFT;
        for (let k = 0; k < n; k++) {
          const a = dir + (rnd() - .5) * spread, v = speed * (.3 + rnd() * .9);
          list.push({x, y, vx: Math.cos(a) * v, vy: Math.sin(a) * v, up, t0: t0 + rnd() * 90, life: life * (.6 + rnd() * .7), r: size * (.6 + rnd() * .9), spr});
        }
      },
      draw(now) {
        ig.save(); ig.globalCompositeOperation = 'lighter';
        for (let k = list.length - 1; k >= 0; k--) {
          const s = list[k], a = (now - s.t0) / s.life;
          if (a >= 1) { list.splice(k, 1); continue; }
          if (a < 0) continue;
          s.vx *= .95; s.vy = s.vy * .95 - s.up / 60; s.x += s.vx / 60; s.y += s.vy / 60;
          const o = (1 - a) * (a < .1 ? a / .1 : 1);
          glow(s.x, s.y, s.r * 6, o, s.spr);
          ig.globalAlpha = o; ig.fillStyle = '#fff6e0'; ig.beginPath(); ig.arc(s.x, s.y, s.r * .7, 0, TAU); ig.fill(); ig.globalAlpha = 1;
        }
        ig.restore();
      }
    };
  }
  // Тёмный силуэт с тонкой холодной кромкой света — так нарисованы все сцены сбора.
  function silhouette(path, fill = '#06070d', rim = 'rgba(156,172,214,.32)', width = 2.2) {
    ig.fillStyle = fill; path(); ig.fill();
    if (rim) { ig.strokeStyle = rim; ig.lineWidth = width; ig.lineJoin = 'round'; path(); ig.stroke(); }
  }
  // Мягкая тень под предметом, чтобы силуэт читался на сиянии.
  function shade(x, y, r, a = .7, sy = 1) {
    ig.save(); ig.translate(x, y); ig.scale(1, sy);
    const l = ig.createRadialGradient(0, 0, r * .2, 0, 0, r);
    l.addColorStop(0, `rgba(3,4,10,${a})`); l.addColorStop(1, 'rgba(3,4,10,0)');
    ig.fillStyle = l; ig.fillRect(-r, -r, r * 2, r * 2); ig.restore();
  }

  // ---- Набор для своих фонов (mode.backdrop): рисуют на bg в пикселях экрана, во весь экран ----------------------
  // Простые вещи, как в сценах сбора: заливка, пятна света, лучи, звёзды, туман, силуэты по всей ширине, частицы,
  // огоньки свечей. Точку рисунка предмета (единицы рамки) переводит в пиксели at() — так фон продолжает предмет.
  const hazes = new Map();
  function haze(c, a = .5) {          // мягкое пятно без светлой середины: туман, дым, дымка
    const key = c.join(',') + '/' + a;
    if (!hazes.has(key)) {
      const cv = document.createElement('canvas'); cv.width = cv.height = 64;
      const x = cv.getContext('2d'), r = x.createRadialGradient(32, 32, 0, 32, 32, 32);
      r.addColorStop(0, rgb(c, a)); r.addColorStop(.55, rgb(c, a * .42)); r.addColorStop(1, rgb(c, 0));
      x.fillStyle = r; x.fillRect(0, 0, 64, 64); hazes.set(key, cv);
    }
    return hazes.get(key);
  }
  const backKit = {
    haze,
    size: () => ({w: width, h: height}),
    at(u, v) { const f = frame(); return {x: f.x + u * f.s, y: f.y + v * f.s}; },
    // профиль гряды по точкам рисунка [[u, v], …] (единицы рамки, u по возрастанию); за крайними точками гряда
    // продолжается мягкой волной высотой amp — не обрывается у края рамки
    profile(pts, amp = 24, seed = 0) {
      const first = pts[0], last = pts[pts.length - 1], z = Math.sin(seed) * .6 + Math.sin(seed * 2.3) * .4;
      const wave = d => amp * (Math.sin(d * .011 + seed) * .6 + Math.sin(d * .029 + seed * 2.3) * .4 - z);
      return u => {
        if (u <= first[0]) return first[1] + wave(first[0] - u);
        if (u >= last[0]) return last[1] + wave(u - last[0]);
        let i = 1; while (pts[i][0] < u) i++;
        const [x0, y0] = pts[i - 1], [x1, y1] = pts[i];
        return y0 + (y1 - y0) * (u - x0) / Math.max(1e-6, x1 - x0);
      };
    },
    // верхний край силуэта в пикселях экрана по профилю в единицах рамки — для ridge()
    across(vAt) { const f = frame(); return x => f.y + vAt((x - f.x) / f.s) * f.s; },
    // вертикальная заливка во весь экран: stops — [[доля, цвет], …] от y0 до y1
    fill(stops, y0 = 0, y1 = height) {
      const l = bg.createLinearGradient(0, y0, 0, Math.max(y0 + 1, y1)); for (const [at, c] of stops) l.addColorStop(at, c);
      bg.fillStyle = l; bg.fillRect(0, 0, width, height);
    },
    // пятно света или тени; sy — сплющить по высоте
    spot(spr, x, y, r, a, sy = 1) { if (a <= 0 || r <= 0) return; bg.globalAlpha = Math.min(1, a); bg.drawImage(spr, x - r, y - r * sy, r * 2, r * 2 * sy); bg.globalAlpha = 1; },
    // поток света сверху вниз: от (x0, y0) шириной w0 до (x1, y1) шириной w1; края мягкие — несколько слоёв
    beam(x0, y0, w0, x1, y1, w1, c, a) {
      if (a <= 0) return;
      bg.save(); bg.globalCompositeOperation = 'lighter';
      for (const k of [1, .72, .46, .24]) {
        const l = bg.createLinearGradient(0, y0, 0, y1); l.addColorStop(0, rgb(c, a * .3)); l.addColorStop(1, rgb(c, 0));
        bg.fillStyle = l; bg.beginPath(); bg.moveTo(x0 - w0 * k / 2, y0); bg.lineTo(x0 + w0 * k / 2, y0);
        bg.lineTo(x1 + w1 * k / 2, y1); bg.lineTo(x1 - w1 * k / 2, y1); bg.closePath(); bg.fill();
      }
      bg.restore();
    },
    // звёзды: n штук; рисуются в полосе [top, bottom] пикселей и мерцают
    stars(seed, n) {
      const r = rng(seed), list = Array.from({length: n}, () => ({x: r(), y: r(), s: .35 + r() * r() * 1.3, a: .25 + r() * .6, sp: .4 + r() * 1.8, p: r() * TAU}));
      return (now, top, bottom, a = 1) => {
        for (const st of list) {
          const tw = reduced ? .8 : .55 + .45 * Math.sin(now / 1000 * st.sp + st.p);
          bg.fillStyle = `rgba(226,232,255,${st.a * tw * a})`; bg.beginPath(); bg.arc(st.x * width, mix(top, bottom, st.y), st.s, 0, TAU); bg.fill();
        }
      };
    },
    // туман: клубы вдоль линии y высотой h пикселей, медленно плывут в стороны
    mist(seed, n) {
      const r = rng(seed), list = Array.from({length: n}, () => ({x: r() * 1.6 - .3, dy: r() - .5, w: .22 + r() * .28, v: (r() < .5 ? -1 : 1) * (.004 + r() * .007), p: r() * TAU}));
      return (now, y, h, spr, a = 1) => {
        const t = reduced ? 0 : now / 1000, big = Math.max(width, height);
        bg.globalAlpha = Math.min(1, a);
        for (const m of list) {
          const x = (((m.x + t * m.v + .3) % 1.6) + 1.6) % 1.6 - .3, w = m.w * big;
          bg.drawImage(spr, x * width - w, y + m.dy * h * .6 + Math.sin(t * .2 + m.p) * h * .12 - h / 2, w * 2, h);
        }
        bg.globalAlpha = 1;
      };
    },
    // силуэт по всей ширине: yAt(x) — верхний край в пикселях, залит до низа экрана; rim — тонкая кромка света
    ridge(yAt, fill, rim = null, step = 6) {
      bg.fillStyle = fill; bg.beginPath(); bg.moveTo(-2, height + 2);
      for (let x = -2; x <= width + step; x += step) bg.lineTo(x, yAt(x));
      bg.lineTo(width + step, height + 2); bg.closePath(); bg.fill();
      if (!rim) return;
      bg.strokeStyle = rim; bg.lineWidth = 1.3; bg.lineJoin = 'round'; bg.beginPath();
      for (let x = -2; x <= width + step; x += step) { if (x === -2) bg.moveTo(x, yAt(x)); else bg.lineTo(x, yAt(x)); }
      bg.stroke();
    },
    // частицы во весь экран: move — 'fall' (снег), 'rise' (пепел, пар), 'drift' (пыль, светлячки); glow — ореол
    motes(seed, n, {move = 'drift', speed = .04, sway = .012, size = 1.4, color = [226, 232, 255], alpha = .5, glow: gr = 0, twinkle = 0} = {}) {
      const r = rng(seed), list = Array.from({length: n}, () => ({x: r(), y: r(), z: .45 + r() * .55, p: r() * TAU, q: r()}));
      const spr = gr ? tinted(color) : null;
      return (now, top = 0, bottom = height, boost = 1) => {
        const t = reduced ? 0 : now / 1000;
        for (const m of list) {
          let u = m.x + Math.sin(t * (.5 + m.q * .5) + m.p) * sway, v = m.y;
          if (move === 'fall') v = (m.y + t * speed * m.z * boost) % 1;
          else if (move === 'rise') v = 1 - (m.y + t * speed * m.z * boost) % 1;
          else { u += Math.sin(t * speed * 2.1 + m.p * 2) * sway * 2; v = m.y + Math.sin(t * speed * 1.7 + m.p) * sway * 3; }
          const edge = move === 'drift' ? 1 : clamp(Math.min(v, 1 - v) * 6);
          const tw = twinkle && !reduced ? 1 - twinkle + twinkle * (.5 + .5 * Math.sin(t * (1.5 + m.q * 2.5) + m.p * 5)) : 1;
          const a = Math.min(1, alpha * m.z * edge * tw * Math.min(1.6, boost)), x = (((u % 1) + 1) % 1) * width, y = mix(top, bottom, v), sz = size * m.z;
          if (a <= .01) continue;
          if (spr) backKit.spot(spr, x, y, sz * gr, a * .7);
          bg.fillStyle = rgb(color, a); bg.beginPath(); bg.arc(x, y, sz * .6, 0, TAU); bg.fill();
        }
      };
    },
    // луна: светлый диск с мягким ореолом
    moon(x, y, r, a = 1) {
      backKit.spot(tinted([200, 214, 250]), x, y, r * 3.4, .2 * a);
      const d = bg.createRadialGradient(x - r * .3, y - r * .35, r * .1, x, y, r);
      d.addColorStop(0, `rgba(246,248,255,${.95 * a})`); d.addColorStop(.75, `rgba(222,230,252,${.85 * a})`); d.addColorStop(1, `rgba(190,204,240,${.6 * a})`);
      bg.fillStyle = d; bg.beginPath(); bg.arc(x, y, r, 0, TAU); bg.fill();
    },
    // огонёк: на огарке высотой s (body) или сам по себе — в жаровне; lift 0–1 — вспышка
    candle(x, y, s, now, seed = 0, lift = 0, body = true) {
      const t = reduced ? 0 : now / 1000, fl = reduced ? 1 : .86 + .14 * Math.sin(t * 9 + seed * 7) * Math.sin(t * 3.3 + seed);
      const top = body ? y - s : y;
      if (body) { bg.fillStyle = '#120e0d'; bg.fillRect(x - s * .16, top, s * .32, s); bg.fillStyle = 'rgba(255,214,160,.22)'; bg.fillRect(x - s * .16, top, s * .32, Math.max(1, s * .06)); }
      bg.save(); bg.globalCompositeOperation = 'lighter';
      backKit.spot(EMBER, x, top - s * .2, s * (2.6 + lift * 2) * fl, .5 * fl + .3 * lift);
      const fh = s * .46 * fl * (1 + lift * .5), w = s * .1, sway = reduced ? 0 : Math.sin(t * 5 + seed) * s * .05;
      const l = bg.createLinearGradient(0, top, 0, top - fh);
      l.addColorStop(0, 'rgba(255,170,90,.95)'); l.addColorStop(.5, 'rgba(255,232,180,.95)'); l.addColorStop(1, 'rgba(255,240,210,0)');
      bg.fillStyle = l; bg.beginPath(); bg.moveTo(x - w, top - fh * .1);
      bg.quadraticCurveTo(x - w * 1.1, top - fh * .6, x + sway, top - fh); bg.quadraticCurveTo(x + w * 1.1, top - fh * .6, x + w, top - fh * .1);
      bg.quadraticCurveTo(x, top + w * .6, x - w, top - fh * .1); bg.fill();
      bg.restore();
    },
    // северное сияние того же неба, что у созвездия, — на своём фоне и слабее
    aurora(now, a = 1) { drawAurora(now, bg, a); }
  };

  // Звуки как на телевизоре: тот же «тлиньк», шорохи и удары (Voice в static/ritual.js), с тем же эхом.
  const PENTA = [0, 2, 4, 7, 9, 12, 14, 16];
  function voice() {
    const c = window.ritualAudio || (window.ritualAudio = new AudioContext());
    if (c.touchVoice) return c.touchVoice;
    const master = c.createGain(); master.gain.value = .8; master.connect(c.destination);
    const verb = c.createConvolver(), length = Math.round(c.sampleRate * 2.8), buffer = c.createBuffer(2, length, c.sampleRate);
    for (let ch = 0; ch < 2; ch++) { const d = buffer.getChannelData(ch); for (let i = 0; i < length; i++) d[i] = (Math.random() * 2 - 1) * Math.pow(1 - i / length, 2.4); }
    verb.buffer = buffer; const wet = c.createGain(); wet.gain.value = .32; verb.connect(wet); wet.connect(master);
    const send = (node, k) => { node.connect(master); if (k) { const s = c.createGain(); s.gain.value = k; node.connect(s); s.connect(verb); } };
    const v = {
      ctx: c,
      ping(freq, when, peak, decay, k = .5, type = 'sine') {
        const osc = c.createOscillator(), gain = c.createGain(); osc.type = type; osc.frequency.value = freq;
        gain.gain.setValueAtTime(.0001, when); gain.gain.exponentialRampToValueAtTime(peak, when + .003); gain.gain.exponentialRampToValueAtTime(.0001, when + decay);
        osc.connect(gain); send(gain, k); osc.start(when); osc.stop(when + decay + .05);
      },
      noise(when, duration, peak, type, from, to, k = .4, q = .8) {
        const n = Math.max(1, Math.round(c.sampleRate * duration)), b = c.createBuffer(1, n, c.sampleRate), d = b.getChannelData(0);
        for (let i = 0; i < n; i++) d[i] = Math.random() * 2 - 1;
        const src = c.createBufferSource(), filter = c.createBiquadFilter(), gain = c.createGain();
        src.buffer = b; filter.type = type; filter.Q.value = q;
        filter.frequency.setValueAtTime(from, when); filter.frequency.exponentialRampToValueAtTime(to, when + duration);
        gain.gain.setValueAtTime(.0001, when); gain.gain.exponentialRampToValueAtTime(peak, when + duration * .35); gain.gain.exponentialRampToValueAtTime(.0001, when + duration);
        src.connect(filter); filter.connect(gain); send(gain, k); src.start(when); src.stop(when + duration + .02);
      },
      tlink(note, level = 1, delay = 0, octave = 0) {
        const when = c.currentTime + delay + .01, f = 1396.9 * Math.pow(2, PENTA[note % PENTA.length] / 12 + octave);
        v.ping(f * .75, when, .045 * level, .09, .3); v.noise(when + .038, .014, .03 * level, 'highpass', 6500, 7000, .2);
        v.ping(f, when + .04, .12 * level, 1.8); v.ping(f * 1.004, when + .04, .05 * level, 1.35);
        v.ping(f * 2.01, when + .04, .028 * level, .45); v.ping(f * 3.03, when + .04, .013 * level, .2);
      },
      pad(freqs, delay, attack, hold, release, peak) {
        const when = c.currentTime + delay, filter = c.createBiquadFilter(), gain = c.createGain();
        filter.type = 'lowpass'; filter.Q.value = .6;
        filter.frequency.setValueAtTime(380, when); filter.frequency.exponentialRampToValueAtTime(2600, when + attack);
        gain.gain.setValueAtTime(.0001, when); gain.gain.exponentialRampToValueAtTime(peak, when + attack);
        gain.gain.setValueAtTime(peak, when + attack + hold); gain.gain.exponentialRampToValueAtTime(.0001, when + attack + hold + release);
        filter.connect(gain); send(gain, .6);
        for (const f of freqs) for (const detune of [-6, 6]) {
          const osc = c.createOscillator(); osc.type = 'triangle'; osc.frequency.value = f; osc.detune.value = detune;
          osc.connect(filter); osc.start(when); osc.stop(when + attack + hold + release + .1);
        }
      },
      boom(delay = 0, peak = .2) {
        const when = c.currentTime + delay, osc = c.createOscillator(), gain = c.createGain();
        osc.frequency.setValueAtTime(92, when); osc.frequency.exponentialRampToValueAtTime(36, when + 1.6);
        gain.gain.setValueAtTime(.0001, when); gain.gain.exponentialRampToValueAtTime(peak, when + .02); gain.gain.exponentialRampToValueAtTime(.0001, when + 2.2);
        osc.connect(gain); send(gain, .2); osc.start(when); osc.stop(when + 2.3);
      }
    };
    return c.touchVoice = v;
  }

  // свой предмет заставки — иначе созвездие знака
  const item = (window.RitualTouch || {})[box.dataset.intro];
  const kit = {g: ig, bg, back: backKit, view: () => ({w: width, h: height}), box: form, seat: mine, count, sign: signId, reduced, sprite, tinted, TAU, HUES, hue, clamp, ease, out, mix, rgb, rng, rnd,
    frame, units, pct, arrived, glow, invite, flame, sparksOf, silhouette, shade, SOFT, WHITE, EMBER, made: () => RitualSigns.layout(signId, count)};
  let mode = null;
  try { mode = item ? item(kit) : null; } catch (err) { console.error(err); mode = null; }
  const sky = mode ? null : RitualSigns.figure(count, signId);
  if (mode) {
    lead.textContent = mode.lead[0];
    const at = mode.anchor();
    star.style.left = at.left + '%'; star.style.top = at.top + '%';
    // свой предмет можно тронуть в любом месте, не только у кнопки
    form.addEventListener('click', e => {
      if (e.target === star || sent || !mode.hit(e.clientX, e.clientY)) return;
      if (form.requestSubmit) form.requestSubmit(star); else star.click();
    });
  }

  /* фон: звёзды, пыль Млечного Пути, падающая звезда — как на экране ожидания */
  const stars = Array.from({length: Math.round(130 + Math.min(innerWidth * innerHeight / 9000, 150))}, () => {
    const big = rnd() < .1;
    return {x: rnd(), y: rnd(), r: big ? .9 + rnd() * 1.1 : .3 + rnd() * .75, a: big ? .75 + rnd() * .25 : .22 + rnd() * .5,
      sp: .0005 + rnd() * .0024, ph: rnd() * 6.3, t: rnd() < .22 ? 2 : rnd() < .45 ? 1 : 0, big};
  });
  const dust = Array.from({length: 480}, () => {
    const x = rnd(), spread = (rnd() + rnd() + rnd() - 1.5) * .16;
    return [x, .70 - x * .51 + spread, rnd() * .85 + .15, rnd() * .35 + .08];
  });
  let shoot = null, shootAt = performance.now() + 4000;
  function drawSky(now) {
    for (const [x, y, r, a] of dust) { g.fillStyle = 'rgba(163,185,229,' + a * .75 + ')'; g.fillRect(x * width, y * height, r, r); }
    for (const s of stars) {
      const tw = reduced ? .8 : .5 + .5 * Math.sin(now * s.sp + s.ph), x = s.x * width, y = s.y * height;
      if (s.big) { const R = s.r * 6 * (.75 + .45 * tw); g.globalAlpha = s.a * (.45 + .55 * tw); g.drawImage(GLOW[s.t], x - R, y - R, R * 2, R * 2); g.globalAlpha = 1; }
      else { g.fillStyle = 'rgba(' + TINTS[s.t] + ',' + s.a * (.35 + .65 * tw) + ')'; g.beginPath(); g.arc(x, y, s.r, 0, TAU); g.fill(); }
    }
    if (reduced) return;
    if (!shoot && now > shootAt) { const a = .3 + rnd() * .35, dir = rnd() < .5; shoot = {x: width * (dir ? .1 + rnd() * .5 : .4 + rnd() * .5), y: height * rnd() * .3, a: dir ? a : Math.PI - a, t0: now, len: 90 + rnd() * 120}; }
    if (shoot) {
      const k = (now - shoot.t0) / 950;
      if (k >= 1) { shoot = null; shootAt = now + 7000 + rnd() * 9000; return; }
      const d = k * Math.min(width, 900) * .45, hx = shoot.x + Math.cos(shoot.a) * d, hy = shoot.y + Math.sin(shoot.a) * d;
      const tl = shoot.len * Math.min(1, k * 3), tx = hx - Math.cos(shoot.a) * tl, ty = hy - Math.sin(shoot.a) * tl, o = Math.sin(k * Math.PI);
      const l = g.createLinearGradient(hx, hy, tx, ty); l.addColorStop(0, 'rgba(255,250,235,' + o + ')'); l.addColorStop(1, 'rgba(160,200,255,0)');
      g.strokeStyle = l; g.lineWidth = 1.7; g.lineCap = 'round'; g.beginPath(); g.moveTo(hx, hy); g.lineTo(tx, ty); g.stroke();
    }
  }

  /* северное сияние: светящиеся ленты-занавесы с ярким нижним краем; от касания вспыхивают и вытягиваются */
  const BANDS = [                       // те же ленты, что на экране ожидания: переход к нему без скачка
    {rgb: [64, 236, 186], y: .26, amp: .05, h: .24, k: 1.4, sp: .00012, ph: 0, str: .78},
    {rgb: [78, 168, 255], y: .37, amp: .06, h: .3, k: 1.9, sp: -.00009, ph: 2.1, str: .66},
    {rgb: [150, 104, 255], y: .47, amp: .07, h: .26, k: 1.15, sp: .00007, ph: 4.2, str: .55},
    {rgb: [70, 226, 160], y: .16, amp: .035, h: .15, k: 2.6, sp: .00016, ph: 1.3, str: .4}
  ];
  BANDS.forEach(b => {
    const c = document.createElement('canvas'); c.width = 1; c.height = 64;
    const x = c.getContext('2d'), l = x.createLinearGradient(0, 0, 0, 64), rgb = b.rgb.join(',');
    l.addColorStop(0, 'rgba(' + rgb + ',0)'); l.addColorStop(.45, 'rgba(' + rgb + ',.12)'); l.addColorStop(.7, 'rgba(' + rgb + ',.5)');
    l.addColorStop(.8, 'rgba(' + rgb + ',.95)'); l.addColorStop(.84, 'rgba(225,255,245,.8)'); l.addColorStop(.9, 'rgba(' + rgb + ',.35)'); l.addColorStop(1, 'rgba(' + rgb + ',0)');
    x.fillStyle = l; x.fillRect(0, 0, 1, 64); b.spr = c;
  });
  let surge = 0;
  function drawAurora(now, ctx = g, alpha = 1) {
    const W = AB.width, H = AB.height, t = reduced ? 0 : now;
    ag.clearRect(0, 0, W, H); ag.globalCompositeOperation = 'lighter';
    for (const b of BANDS) {
      const wv = 1 + surge * .9;
      for (let x = 0; x < W; x++) {
        const u = x / W;
        const yc = (b.y + b.amp * wv * Math.sin(u * TAU * b.k + t * b.sp * 6 + b.ph) + b.amp * .45 * Math.sin(u * TAU * b.k * 2.3 - t * b.sp * 9 + b.ph)) * H;
        const hh = b.h * H * (1 + surge * .6) * (.75 + .25 * Math.sin(u * 9 + t * .0004 + b.ph));
        const streak = .18 + .82 * Math.pow(.5 + .5 * Math.sin(u * 47 + t * .0011 * (b.sp > 0 ? 1 : -1) + b.ph * 3), 2);
        ag.globalAlpha = Math.min(1, b.str * streak * (.5 + .55 * surge));
        ag.drawImage(b.spr, x, yc - hh * .85, 1.4, hh);
      }
    }
    ag.globalCompositeOperation = 'source-over'; ag.globalAlpha = 1;
    ctx.save(); ctx.globalCompositeOperation = 'lighter'; ctx.globalAlpha = alpha; ctx.imageSmoothingEnabled = true; ctx.imageSmoothingQuality = 'high';
    ctx.drawImage(AB, 0, 0, width, height); ctx.restore();
  }

  /* созвездие знака: звёзды в рамке формы .touch-sky (рисунок −300…300) */
  const pts = [], lit = [];
  if (sky) {
    const k = 235 / Math.max(...sky.stars.map(s => Math.hypot(s.x, s.y)), 1);
    sky.stars.forEach((s, i) => { pts.push({x: s.x * k, y: s.y * k, mag: s.mag, ph: i * 1.7}); lit.push(0); });
    star.style.left = (pts[mine].x + 300) / 6 + '%';
    star.style.top = (pts[mine].y + 300) / 6 + '%';
  }
  let fig = {x: 0, y: 0, s: 1};
  function place() { fig = frame(); }
  const px = p => fig.x + p.x * fig.s, py = p => fig.y + p.y * fig.s;

  // яркая звезда: мягкое свечение, тонкие лучи-дифракции, яркое ядро (как звёзды-ноты на экране ожидания)
  function bright(x, y, now, p) {
    const tw = reduced ? .5 : .5 + .5 * Math.sin(now * .0019), R = 26 + 8 * tw + p * 120;
    g.globalAlpha = .95; g.drawImage(WARM, x - R, y - R, R * 2, R * 2); g.globalAlpha = 1;
    const L = 20 + 9 * tw + p * 120, w = 1.3 + p * 1.4;
    g.save(); g.translate(x, y); g.rotate(reduced ? 0 : Math.sin(now * .00035) * .09 + p * .5);
    for (let k = 0; k < 8; k++) {
      const len = k % 2 ? L * .42 : L;
      const l = g.createLinearGradient(0, 0, 0, -len);
      l.addColorStop(0, 'rgba(255,253,240,.95)'); l.addColorStop(.35, 'rgba(' + GOLD + ',.5)'); l.addColorStop(1, 'rgba(' + GOLD + ',0)');
      g.fillStyle = l; g.beginPath(); g.moveTo(-w, 0); g.lineTo(0, -len); g.lineTo(w, 0); g.closePath(); g.fill();
      g.rotate(Math.PI / 4);
    }
    g.restore();
    g.fillStyle = '#fffdf2'; g.beginPath(); g.arc(x, y, 2.4 + tw * .5 + p * 3.5, 0, TAU); g.fill();
  }

  let touched = 0, fade = 0;
  const sparks = [];
  function drawFigure(now) {
    if (!sky) return;
    place();
    const T = touched ? now - touched : -1;
    g.save(); g.globalCompositeOperation = 'lighter'; g.lineCap = 'round';
    // Линий знака нет: по ним знак угадали бы до финала. После касания волна от своей звезды на миг согревает чужие.
    const me = pts[mine], x = px(me), y = py(me);
    if (T >= 0 && !reduced) {
      const front = 18 + out(T / 1500) * Math.min(width, height) * .55, fade = 1 - clamp(T / 1500);
      pts.forEach((p, i) => { if (i !== mine) { const d = Math.hypot(px(p) - x, py(p) - y); lit[i] = Math.max(lit[i] * .96, fade * Math.exp(-Math.pow((front - d) / 34, 2))); } });
    }
    // чужие звёзды — тусклые, холодные; задетые волной на миг теплеют
    pts.forEach((p, i) => {
      if (i === mine) return;
      const x = px(p), y = py(p), tw = reduced ? .7 : .5 + .5 * Math.sin(now * .0016 + p.ph), l = lit[i];
      const R = 10 + 5 * p.mag + 3 * tw + l * 14;
      g.globalAlpha = .55 + .25 * tw; g.drawImage(PALE, x - R, y - R, R * 2, R * 2);
      if (l > 0) { g.globalAlpha = l; g.drawImage(WARM, x - R * 1.4, y - R * 1.4, R * 2.8, R * 2.8); }
      g.globalAlpha = 1; g.fillStyle = 'rgba(240,244,255,' + (.7 + .3 * tw) + ')'; g.beginPath(); g.arc(x, y, 1.3 + .6 * p.mag + l * 1.2, 0, TAU); g.fill();
    });
    // своя звезда
    if (T < 0 && !reduced) for (let k = 0; k < 2; k++) {         // кольца-приглашения: «коснись меня»
      const c = ((now + k * 1150) % 2300) / 2300;
      g.strokeStyle = 'rgba(' + GOLD + ',' + .5 * (1 - c) * (1 - c) + ')'; g.lineWidth = 1.4;
      g.beginPath(); g.arc(x, y, 14 + out(c) * 46, 0, TAU); g.stroke();
    }
    let p = 0;
    if (T >= 0) p = reduced ? .7 : T < 160 ? out(T / 160) : .55 + .45 * (1 - ease((T - 160) / 1300));
    // ударные кольца от вспышки
    if (T >= 0 && !reduced) [[0, 2.2, .7], [110, 1.4, .5], [240, 1, .35]].forEach(([d, w, a]) => {
      const k = (T - d) / 1500; if (k <= 0 || k >= 1) return;
      g.strokeStyle = 'rgba(' + GOLD + ',' + a * (1 - k) + ')'; g.lineWidth = w;
      g.beginPath(); g.arc(x, y, 18 + out(k) * Math.min(width, height) * .55, 0, TAU); g.stroke();
    });
    bright(x, y, now, p);
    // искры: разлетаются, тормозят, медленно поднимаются и гаснут
    for (let k = sparks.length - 1; k >= 0; k--) {
      const s = sparks[k], a = (now - s.t0) / s.life;
      if (a >= 1) { sparks.splice(k, 1); continue; }
      if (a < 0) continue;
      const dt = 1 / 60; s.vx *= .955; s.vy = s.vy * .955 - 12 * dt; s.x += s.vx * dt; s.y += s.vy * dt;
      const o = (1 - a) * (a < .08 ? a / .08 : 1), R = s.r * (1 - a * .5);
      g.globalAlpha = o; g.drawImage(WARM, s.x - R * 4, s.y - R * 4, R * 8, R * 8);
      g.fillStyle = '#fff6d8'; g.beginPath(); g.arc(s.x, s.y, R * .6, 0, TAU); g.fill(); g.globalAlpha = 1;
    }
    g.restore();
  }

  function drawItem(now) {
    const k = canvas.width / width;
    ig.setTransform(1, 0, 0, 1, 0, 0); ig.clearRect(0, 0, layer.width, layer.height); ig.setTransform(k, 0, 0, k, 0, 0);
    ig.save(); mode.draw(now, touched ? now - touched : -1); ig.restore();
    if (mode.mask !== false) {
      // края рисунка тают: сверху и снизу, а на широком экране и по бокам — земля и вода не обрываются линией
      const f = frame(), down = ig.createLinearGradient(0, f.y - 340 * f.s, 0, f.y + 340 * f.s), side = ig.createLinearGradient(f.x - 340 * f.s, 0, f.x + 340 * f.s, 0);
      down.addColorStop(0, 'rgba(0,0,0,0)'); down.addColorStop(.08, '#000'); down.addColorStop(.84, '#000'); down.addColorStop(1, 'rgba(0,0,0,0)');
      side.addColorStop(0, 'rgba(0,0,0,0)'); side.addColorStop(.12, '#000'); side.addColorStop(.88, '#000'); side.addColorStop(1, 'rgba(0,0,0,0)');
      ig.save(); ig.globalCompositeOperation = 'destination-in';
      ig.fillStyle = down; ig.fillRect(0, 0, width, height); ig.fillStyle = side; ig.fillRect(0, 0, width, height);
      ig.restore();
    }
    g.drawImage(layer, 0, 0, width, height);
  }

  // свой фон заставки: рисуется на своём холсте и кладётся целиком — при уходе он тает, под ним уже небо
  function drawBack(now) {
    const k = canvas.width / width;
    bg.setTransform(1, 0, 0, 1, 0, 0); bg.clearRect(0, 0, back.width, back.height); bg.setTransform(k, 0, 0, k, 0, 0);
    bg.save(); mode.backdrop(now, touched ? now - touched : -1, surge); bg.restore();
    g.globalAlpha = 1 - fade; g.drawImage(back, 0, 0, width, height); g.globalAlpha = 1;
  }

  function draw(now) {
    g.clearRect(0, 0, width, height);
    surge *= .98;
    const own = mode && mode.backdrop;
    if (!own || fade > 0) { drawAurora(now); drawSky(now); }
    if (own) drawBack(now);
    g.globalAlpha = 1 - fade;
    if (mode) drawItem(now);
    else drawFigure(now);
    g.globalAlpha = 1;
    hush = false;
    requestAnimationFrame(draw);
  }
  requestAnimationFrame(draw);

  // звук прихода — тот же, что на экране ожидания; там он после касания уже не повторится
  function arrive() {
    try { sessionStorage.setItem('ritual-arrival-' + body.dataset.run + '-' + body.dataset.user, '1'); } catch { /* без памяти вкладки */ }
    if (body.dataset.quiet === '1') return;
    try {
      const audio = window.ritualAudio || (window.ritualAudio = new AudioContext());
      if (mode && mode.sound) { audio.resume().then(() => mode.sound(voice())).catch(() => {}); return; }
      audio.resume().then(() => [[440, 0, .35], [660, .11, .65], [990, .24, .65]].forEach(([hz, delay, duration]) => {
        const osc = audio.createOscillator(), gain = audio.createGain(), t = audio.currentTime + delay;
        osc.frequency.value = hz; gain.gain.setValueAtTime(.001, t);
        gain.gain.exponentialRampToValueAtTime(.208, t + .025); gain.gain.exponentialRampToValueAtTime(.001, t + duration);
        osc.connect(gain).connect(audio.destination); osc.start(t); osc.stop(t + duration);
      })).catch(() => {});
    } catch { /* без звука */ }
  }

  let sent = false;
  if (done) {      // экран уже коснувшегося: касание давно отыграло, предмет в покое после него
    sent = true; star.disabled = true; touched = performance.now() - 1e5;
    lead.textContent = mode ? mode.lead[1] : 'Ваша звезда зажглась';
  }
  form.addEventListener('submit', e => {
    e.preventDefault();
    if (sent) return;
    sent = true; star.disabled = true;
    touched = performance.now(); surge = 1.4;
    if (sky && !reduced) {
      place();
      const x = px(pts[mine]), y = py(pts[mine]);
      for (let k = 0; k < 64; k++) {
        const a = rnd() * TAU, v = 70 + rnd() * rnd() * 380;
        sparks.push({x, y, vx: Math.cos(a) * v, vy: Math.sin(a) * v, r: .9 + rnd() * 1.6, t0: touched + rnd() * 120, life: 900 + rnd() * 900});
      }
    }
    try { if (navigator.vibrate) navigator.vibrate([14, 70, 26]); } catch { /* без отклика */ }
    arrive();
    lead.classList.add('swap');
    setTimeout(() => { lead.textContent = mode ? mode.lead[1] : 'Ваша звезда зажглась'; lead.classList.remove('swap'); }, reduced ? 0 : 260);
    // отметка уходит сразу; экран ожидания открывается, когда отыграет вспышка
    const reply = fetch(location.href, {method: 'POST', body: new FormData(form)}).then(r => r.ok ? r.url : '/ritual', () => null);
    const shown = new Promise(done => setTimeout(done, reduced ? 700 : mode && mode.hold || 1650));
    Promise.all([reply, shown]).then(([url]) => {
      if (stay) return;
      if (url === null) { HTMLFormElement.prototype.submit.call(form); return; }   // сеть подвела — обычная отправка формы
      body.classList.add('touch-leave');
      const t0 = performance.now(), step = now => { fade = clamp((now - t0) / 420); if (fade < 1) requestAnimationFrame(step); };
      requestAnimationFrame(step);
      setTimeout(() => location.replace(url), 440);
    });
  });

  async function poll() {
    if (sent && !stay && !done) return;
    try {
      const r = await fetch('/ritual/state');
      if (r.redirected && new URL(r.url).pathname === '/login') { location.replace('/login'); return; }
      const d = r.ok ? await r.json() : null;
      if (d && (d.phase === 'done' || d.phase === 'draft')) { location.replace(d.go || '/'); return; }
      if (d && d.players) d.players.forEach((p, i) => { if (i !== mine && p.joined) arrived.add(i); });
      if (d && mode && mode.state) mode.state(d);
      const me = d && d.players && d.players[mine];
      // Мастер впустил вручную — дальше обычный экран ожидания
      if (!stay && me && me.joined && me.stage !== 'absent') { location.reload(); return; }
    } catch { /* сеть пропала — попробуем ещё */ }
    setTimeout(poll, 2500);
  }
  setTimeout(poll, 200);
})();
