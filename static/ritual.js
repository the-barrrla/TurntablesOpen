/* Shared TV ritual scene. The party gathers player by player in an intro, the intro ends with the campaign
   sign and a flash, a light flies from every player's place in the sign to a waiting room, and the room
   shows the tutorial until everyone is ready. Intros and rooms are independent and registered by id:
   this file holds the conductor, the first intro (the constellation) and the first room (the banners);
   the others live in ritual-intro-*.js and ritual-room-*.js. Identity and arrival history belong to the
   host, never to connectivity. */
(function () {
  'use strict';

  // ---- Timing, ms -------------------------------------------------------------------------------
  const TIMING = {
    charge: 1100,        // light is drawn into the star: slowly, then faster and faster
    settle: 1300,        // after the peak the star shrinks to its steady, larger size
    edgeStart: 1350,     // light runs to the already lit neighbours
    edgeStagger: 330,
    edgeTravel: 650,
    labelLine: 1450,     // thin line from the star outwards
    labelPop: 1800,      // square with the silhouette and the name
    echo: 3900,          // a glint runs along the gathered branch
    arrivalGap: 3200,    // close arrivals wait until the previous entrance has fully played
    finaleDelay: 4300,   // the last name stays readable before the finale
    // The intros other than the constellation lay the sign on after the last arrival: first the last player
    // comes in to the end — light, figure, name, — then the parts follow one another, then the sign is read.
    signHold: 2900, signStagger: 260, signDelay: 6500,      // signDelay: from the last arrival to the finale (the server keeps the same time)
    finale: 10000,
    departing: 5600
  };
  // Finale beats, ms from its start.
  const F = {
    morph: 1500, morphLength: 2600, trace: 4400, traceLength: 1400, title: 5200,
    flash: 6700, flip: 6850, flipLength: 2300, lights: 7300, lightsLength: 1700, banners: 8500
  };

  // An intro whose sign is whole before the finale fills the first seconds of it with partings: the names leave one
  // after another, each turns into a spark that flies into its part of the sign and gilds it. ms from the finale.
  const PART = {from: 400, span: 2250, sink: 620, fly: 1000};

  // The signs and the skies they are gathered from live in ritual-signs.js.
  const Signs = window.RitualSigns;
  const STEP_ICONS = [['мир', 'world'], ['геро', 'hero'], ['сраж', 'fight'], ['бой', 'fight'], ['журнал', 'journal'], ['добыч', 'loot']];
  // Line icons for tutorial steps, drawn like the campaign sign.
  const STEP_SVG = {
    world: '<circle cx="32" cy="32" r="23"/><path d="M32 7 L36.5 27.5 L57 32 L36.5 36.5 L32 57 L27.5 36.5 L7 32 L27.5 27.5 Z"/><circle cx="32" cy="32" r="2.5"/>',
    hero: '<path d="M13 42 C13 23 21 11 32 11 C43 11 51 23 51 42 L51 52 L39 52 L39 38 L25 38 L25 52 L13 52 Z"/><path d="M32 11 L32 38"/><path d="M19 30 L45 30"/>',
    fight: '<path d="M11 11 L42 42"/><path d="M35 48 L48 35"/><path d="M44 44 L53 53"/><path d="M53 11 L22 42"/><path d="M16 35 L29 48"/><path d="M20 44 L11 53"/>',
    journal: '<path d="M52 8 C36 12 23 26 18 46 C31 40 45 27 52 8 Z"/><path d="M18 46 L12 54"/><path d="M27 35 L39 23"/><path d="M8 57 L56 57"/>',
    loot: '<path d="M20 13 L44 13 L55 26 L32 55 L9 26 Z"/><path d="M9 26 L55 26"/><path d="M24 13 L32 26 L40 13"/><path d="M32 26 L32 55"/>',
    dice: '<path d="M20 11 L44 11 Q53 11 53 20 L53 44 Q53 53 44 53 L20 53 Q11 53 11 44 L11 20 Q11 11 20 11 Z"/><circle cx="23" cy="23" r="2.6"/><circle cx="41" cy="23" r="2.6"/><circle cx="32" cy="32" r="2.6"/><circle cx="23" cy="41" r="2.6"/><circle cx="41" cy="41" r="2.6"/>',
    heart: '<path d="M32 54 C12 40 7 28 13 19 C19 11 30 13 32 23 C34 13 45 11 51 19 C57 28 52 40 32 54 Z"/>',
    key: '<circle cx="21" cy="23" r="11"/><path d="M29 31 L54 56"/><path d="M43 45 L50 38"/><path d="M49 51 L55 45"/>',
    rest: '<path d="M32 9 C41 21 47 28 43 38 C41 44 37 47 32 47 C27 47 23 44 21 38 C18 30 25 26 27 18 C29 22 32 21 32 9 Z"/><path d="M11 57 L53 49"/><path d="M11 49 L53 57"/>',
    star: '<path d="M32 8 L38 25 L56 25 L42 36 L47 54 L32 43 L17 54 L22 36 L8 25 L26 25 Z"/>',
    // комната создания героев (static/zero-room.js): лист у Мастера и лист на переделке
    scroll: '<path d="M22 20 L13 20 L13 15 Q13 10 18 10 L46 10 L46 46 Q46 54 38 54 L16 54 Q22 52 22 46 L22 14 Q22 10 18 10"/><path d="M29 22 L39 22"/><path d="M29 31 L39 31"/><circle cx="36" cy="43" r="3.6"/>',
    redo: '<path d="M50 32 A18 18 0 1 1 43 18"/><path d="M45 6 L43 18 L31 17"/>'
  };
  const RX = 500, RY = 330, RADIUS = 265, TAU = Math.PI * 2;
  const SWAY = 7;      // degrees the gathering sky leans to either side
  const TINTS = {
    blue: [160, 196, 255], white: [236, 242, 255], warm: [255, 216, 168], red: [255, 160, 140], gold: [255, 214, 150],
    violet: [150, 110, 230], indigo: [56, 66, 160], teal: [34, 112, 150], ember: [255, 190, 120]
  };

  // One jewel tone per seat: glass, threads, flames and tokens of the other scenes.
  const HUES = [[226, 74, 78], [74, 134, 238], [62, 186, 124], [238, 178, 58], [158, 100, 228], [46, 190, 204], [238, 116, 172], [242, 142, 62]];
  const INTROS = {}, ROOMS = {};

  const clamp01 = n => Math.max(0, Math.min(1, n));
  const ease = n => { n = clamp01(n); return n * n * (3 - 2 * n); };
  const easeInOut = n => { n = clamp01(n); return n < .5 ? 4 * n * n * n : 1 - Math.pow(-2 * n + 2, 3) / 2; };
  const easeOut = n => 1 - Math.pow(1 - clamp01(n), 3);
  const mix = (a, b, n) => a + (b - a) * n;
  function rng(seed) {
    return function () {
      seed |= 0; seed = seed + 0x6D2B79F5 | 0;
      let t = Math.imul(seed ^ seed >>> 15, 1 | seed);
      t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t;
      return ((t ^ t >>> 14) >>> 0) / 4294967296;
    };
  }
  const gauss = rand => (rand() + rand() + rand() - 1.5) * 2;
  function element(tag, cls, parent, text) {
    const el = document.createElement(tag);
    if (cls) el.className = cls;
    if (text !== undefined) el.textContent = text;
    parent.appendChild(el);
    return el;
  }
  function canvas(size, height = size) {
    const c = document.createElement('canvas');
    c.width = size; c.height = height;
    return c;
  }
  function glowSprite(rgb) {
    const c = canvas(128), ctx = c.getContext('2d'), [r, g, b] = rgb;
    const grad = ctx.createRadialGradient(64, 64, 0, 64, 64, 64);
    grad.addColorStop(0, 'rgba(255,255,255,1)');
    grad.addColorStop(.06, `rgba(${r},${g},${b},.85)`);
    grad.addColorStop(.18, `rgba(${r},${g},${b},.32)`);
    grad.addColorStop(.42, `rgba(${r},${g},${b},.09)`);
    grad.addColorStop(1, `rgba(${r},${g},${b},0)`);
    ctx.fillStyle = grad; ctx.fillRect(0, 0, 128, 128);
    return c;
  }
  function softSprite(rgb) {
    const c = canvas(96), ctx = c.getContext('2d'), [r, g, b] = rgb;
    const grad = ctx.createRadialGradient(48, 48, 0, 48, 48, 48);
    grad.addColorStop(0, `rgba(${r},${g},${b},1)`);
    grad.addColorStop(.45, `rgba(${r},${g},${b},.4)`);
    grad.addColorStop(1, `rgba(${r},${g},${b},0)`);
    ctx.fillStyle = grad; ctx.fillRect(0, 0, 96, 96);
    return c;
  }
  function coreSprite() {
    const c = canvas(64), ctx = c.getContext('2d');
    const grad = ctx.createRadialGradient(32, 32, 0, 32, 32, 32);
    grad.addColorStop(0, 'rgba(255,255,255,1)');
    grad.addColorStop(.55, 'rgba(250,252,255,.95)');
    grad.addColorStop(1, 'rgba(235,243,255,0)');
    ctx.fillStyle = grad; ctx.fillRect(0, 0, 64, 64);
    return c;
  }
  function spikeSprite(rgb) {
    const c = canvas(256), ctx = c.getContext('2d'), [r, g, b] = rgb;
    for (const [width, alpha] of [[1, .95], [3, .35], [8, .1]]) {
      for (const vertical of [false, true]) {
        const grad = vertical ? ctx.createLinearGradient(0, 0, 0, 256) : ctx.createLinearGradient(0, 0, 256, 0);
        grad.addColorStop(0, `rgba(${r},${g},${b},0)`);
        grad.addColorStop(.5, `rgba(255,255,255,${alpha})`);
        grad.addColorStop(1, `rgba(${r},${g},${b},0)`);
        ctx.fillStyle = grad;
        if (vertical) ctx.fillRect(128 - width / 2, 0, width, 256); else ctx.fillRect(0, 128 - width / 2, 256, width);
      }
    }
    return c;
  }
  // Tileable wisps of fog (value noise, five octaves), tinted once.
  function noiseSprite(size, rgb, seed) {
    const c = canvas(size), ctx = c.getContext('2d');
    const image = ctx.createImageData && ctx.createImageData(size, size);
    if (!image || !image.data) return c;
    const rand = rng(seed), octaves = [];
    for (let o = 0, cells = 4; o < 5; o++, cells *= 2) {
      const grid = new Float32Array(cells * cells);
      for (let i = 0; i < grid.length; i++) grid[i] = rand();
      octaves.push({cells, grid, amp: Math.pow(.55, o)});
    }
    const total = octaves.reduce((sum, o) => sum + o.amp, 0);
    const smooth = n => n * n * (3 - 2 * n);
    for (let y = 0; y < size; y++) for (let x = 0; x < size; x++) {
      let v = 0;
      for (const o of octaves) {
        const fx = x / size * o.cells, fy = y / size * o.cells;
        const x0 = Math.floor(fx), y0 = Math.floor(fy), tx = smooth(fx - x0), ty = smooth(fy - y0);
        const x1 = (x0 + 1) % o.cells, y1 = (y0 + 1) % o.cells, g = o.grid, n = o.cells;
        const top = mix(g[y0 * n + x0], g[y0 * n + x1], tx), bottom = mix(g[y1 * n + x0], g[y1 * n + x1], tx);
        v += mix(top, bottom, ty) * o.amp;
      }
      v /= total;
      const i = (y * size + x) * 4;
      image.data[i] = rgb[0]; image.data[i + 1] = rgb[1]; image.data[i + 2] = rgb[2];
      image.data[i + 3] = Math.pow(clamp01((v - .38) / .42), 1.5) * 255;
    }
    ctx.putImageData(image, 0, 0);
    return c;
  }

  // A field of smooth noise that tiles, 0…1, `cells` across in the first octave; made once.
  const FIELDS = new Map();
  function noiseField(size, cells, count, seed) {
    const key = [size, cells, count, seed].join(), had = FIELDS.get(key);
    if (had) return had;
    const rand = rng(seed), out = new Float32Array(size * size), smooth = n => n * n * (3 - 2 * n);
    let total = 0;
    for (let o = 0, c = cells; o < count && c <= size; o++, c *= 2) {
      const amp = Math.pow(.52, o), grid = new Float32Array(c * c);
      total += amp;
      for (let i = 0; i < grid.length; i++) grid[i] = rand();
      for (let y = 0; y < size; y++) {
        const fy = y / size * c, y0 = Math.floor(fy), ty = smooth(fy - y0), top = y0 * c, bottom = (y0 + 1) % c * c;
        for (let x = 0; x < size; x++) {
          const fx = x / size * c, x0 = Math.floor(fx), x1 = (x0 + 1) % c, tx = smooth(fx - x0);
          const a = grid[top + x0] + (grid[top + x1] - grid[top + x0]) * tx, b = grid[bottom + x0] + (grid[bottom + x1] - grid[bottom + x0]) * tx;
          out[y * size + x] += (a + (b - a) * ty) * amp;
        }
      }
    }
    for (let i = 0; i < out.length; i++) out[i] /= total;
    FIELDS.set(key, out);
    return out;
  }

  // A carved, forged or grown surface as light falls on it. `height(ctx, w, h)` paints the heights in grey
  // (white is high, transparent — nothing there), `color` is the colour of the material or a painter of it.
  // Every light is {x, y, z} in pixels of the picture ({dir: true} — the direction to it), {tint, reach} and gives
  // a picture of its own, so a scene can let each of them flicker; `ambient` adds an even light to it.
  function relief(o) {
    const {w, h, depth = 3, soft = 1, grain = 0, shine = 0, gloss = 18, cavity = .5, field = null, fieldScale = 1} = o;
    const out = o.lights.map(() => canvas(w, h)), map = canvas(w, h), mc = map.getContext('2d', {willReadFrequently: true});
    o.height(mc, w, h);
    const src = mc.getImageData && mc.getImageData(0, 0, w, h);
    if (!src || !src.data) return out;
    const flat = Array.isArray(o.color) ? o.color : null;
    let paint = null;
    if (!flat) { const c = canvas(w, h), cc = c.getContext('2d', {willReadFrequently: true}); o.color(cc, w, h); paint = cc.getImageData(0, 0, w, h).data; }
    const n = w * h, mask = src.data;
    let z = new Float32Array(n);
    for (let i = 0; i < n; i++) z[i] = mask[i * 4] / 255;
    // Running sums along the rows, then down the columns — a whole row at a time, so that the memory is read in order.
    const blur = (from, r) => {
      const tmp = new Float32Array(n), to = new Float32Array(n), sums = new Float32Array(w), k = 1 / (r * 2 + 1);
      for (let y = 0; y < h; y++) {
        const row = y * w, end = row + w - 1;
        let sum = from[row] * (r + 1);
        for (let x = 1; x <= r; x++) sum += from[Math.min(end, row + x)];
        for (let x = 0; x < w; x++) { const i = row + x; tmp[i] = sum * k; sum += from[x + r + 1 < w ? i + r + 1 : end] - from[x > r ? i - r : row]; }
      }
      for (let y = -r; y <= r; y++) { const row = Math.max(0, Math.min(h - 1, y)) * w; for (let x = 0; x < w; x++) sums[x] += tmp[row + x]; }
      for (let y = 0; y < h; y++) {
        const row = y * w, add = Math.min(h - 1, y + r + 1) * w, sub = Math.max(0, y - r) * w;
        for (let x = 0; x < w; x++) { to[row + x] = sums[x] * k; sums[x] += tmp[add + x] - tmp[sub + x]; }
      }
      return to;
    };
    if (soft) z = blur(blur(z, soft), soft);
    if (grain) {
      const f = field || noiseField(256, 16, 5, 71), size = Math.round(Math.sqrt(f.length)), at = new Int32Array(w), off = new Int32Array(w);
      for (let x = 0; x < w; x++) { at[x] = Math.floor(x * fieldScale) % size; off[x] = (at[x] + 101) % size; }      // two places of the noise at once: its grid must not show
      for (let y = 0, i = 0; y < h; y++) { const v = Math.floor(y * fieldScale), row = v % size * size, low = (v + 53) % size * size; for (let x = 0; x < w; x++, i++) z[i] += (f[row + at[x]] + f[low + off[x]] - 1) * grain * .7; }
    }
    const wide = cavity ? blur(blur(z, 5), 5) : z, pictures = out.map(c => c.getContext('2d').createImageData(w, h)), slope = depth * 10, dip = cavity * 6, {sqrt, pow} = Math;
    const lights = o.lights.map((L, k) => ({x: L.x, y: L.y, z: L.z, dir: !!L.dir, fall: L.dir || !L.reach ? 0 : 2.4 / (L.reach * L.reach), k: L.k || 1, a: L.ambient || 0, t: L.tint || [1, 1, 1], px: pictures[k].data}));
    for (const L of lights) if (L.dir) { const d = sqrt(L.x * L.x + L.y * L.y + L.z * L.z) || 1; L.x /= d; L.y /= d; L.z /= d; }
    for (let y = 0, i = 0; y < h; y++) {
      const up = y ? w : 0, down = y < h - 1 ? w : 0;
      for (let x = 0; x < w; x++, i++) {
        const j = i * 4, a = mask[j + 3];
        if (!a) continue;
        const nx0 = (z[x ? i - 1 : i] - z[x < w - 1 ? i + 1 : i]) * slope, ny0 = (z[i - up] - z[i + down]) * slope, nz = 1 / sqrt(nx0 * nx0 + ny0 * ny0 + 1), nx = nx0 * nz, ny = ny0 * nz;
        let hole = 1 - (wide[i] - z[i]) * dip;
        if (hole < .12) hole = .12; else if (hole > 1.25) hole = 1.25;
        let r, g, b, aa = a;
        if (flat) { r = flat[0]; g = flat[1]; b = flat[2]; } else { r = paint[j]; g = paint[j + 1]; b = paint[j + 2]; aa = a * paint[j + 3] / 255; }
        for (const L of lights) {
          let lx = L.x, ly = L.y, lz = L.z, near = L.k;
          if (!L.dir) {
            lx -= x; ly -= y;
            const dd = lx * lx + ly * ly + lz * lz, inv = 1 / sqrt(dd || 1);
            near /= 1 + dd * L.fall; lx *= inv; ly *= inv; lz *= inv;
          }
          const facing = nx * lx + ny * ly + nz * lz, lit = ((facing > 0 ? facing * near : 0) + L.a) * hole, t = L.t, px = L.px;
          let sp = 0;
          if (shine) { const hz = lz + 1, half = (nx * lx + ny * ly + nz * hz) / sqrt(lx * lx + ly * ly + hz * hz); if (half > 0) sp = pow(half, gloss) * shine * near * 255; }
          px[j] = (r * lit + sp) * t[0]; px[j + 1] = (g * lit + sp) * t[1]; px[j + 2] = (b * lit + sp) * t[2]; px[j + 3] = aa;
        }
      }
    }
    out.forEach((c, k) => c.getContext('2d').putImageData(pictures[k], 0, 0));
    return out;
  }

  // A bank of mist: noise inside a soft long oval, twice as wide as it is high.
  function mistSprite(rgb, seed) {
    const W = 256, H = 128, c = canvas(W, H), ctx = c.getContext('2d');
    const noise = noiseSprite(128, rgb, seed);      // it tiles, so two of them side by side have no seam
    for (let k = 0; k < 2; k++) ctx.drawImage(noise, k * 128, 0);
    ctx.globalCompositeOperation = 'destination-in';
    ctx.setTransform(1, 0, 0, .5, 0, 0);
    const oval = ctx.createRadialGradient(128, 128, 0, 128, 128, 128);
    oval.addColorStop(0, 'rgba(0,0,0,1)'); oval.addColorStop(.5, 'rgba(0,0,0,.62)'); oval.addColorStop(1, 'rgba(0,0,0,0)');
    ctx.fillStyle = oval; ctx.fillRect(0, 0, W, H * 2);
    return c;
  }
  // A shaft of light as a picture: bright at the source, widening and fading on its way, soft at the edges.
  // `narrow` is the width at the source as a share of the width at the far end.
  function beamSprite(color, narrow, seed) {
    const W = 96, H = 192, c = canvas(W, H), ctx = c.getContext('2d'), image = ctx.createImageData && ctx.createImageData(W, H);
    if (!image || !image.data) return c;
    for (let y = 0; y < H; y++) {
      const v = y / (H - 1), half = mix(narrow, 1, v), along = ease(v / .09) * Math.pow(1 - v, 1.15);
      for (let x = 0; x < W; x++) {
        const side = ((x + .5) / W * 2 - 1) / half, across = Math.abs(side), i = (y * W + x) * 4;
        const edge = across >= 1 ? 0 : across < .5 ? 1 : 1 - ease((across - .5) / .5);
        // a few brighter rays inside the shaft
        const rays = .6 + .4 * Math.pow(.5 + .5 * Math.sin(side * 8.2 + seed * 2.4), 2);
        image.data[i] = color[0]; image.data[i + 1] = color[1]; image.data[i + 2] = color[2];
        image.data[i + 3] = Math.round(255 * along * edge * rays);
      }
    }
    ctx.putImageData(image, 0, 0);
    return c;
  }
  // Puffs a shape up for `relief`: from `low` at its edge to `high` at `depth` units inside. `path` begins and draws it.
  function inflate(c, path, depth, low, high, steps = 14) {
    const tone = v => { const g = Math.max(0, Math.min(255, Math.round(v))); return `rgb(${g},${g},${g})`; };
    c.save(); path(c); c.clip(); c.fillStyle = tone(high); c.fill(); c.lineJoin = 'round';
    for (let k = 0; k < steps; k++) { const q = 1 - k / steps; c.strokeStyle = tone(low + (high - low) * Math.sqrt(1 - (1 - q) * (1 - q))); c.lineWidth = depth * 2 * q; c.stroke(); }
    c.restore();
  }
  // A living fire: tongues {x, y, h, w, p, v} of soft puffs that rise, narrow and go out. `at` turns scene units into pixels.
  function blaze(scene, ctx, at, tongues, power = 1, boost = 0, outer = 'ember', inner = 'gold') {
    const t = scene.time, u = scene.unit, reduced = scene.reduced, cool = scene.sprites.glow[outer] || outer, hot = scene.sprites.glow[inner] || inner;
    ctx.save(); ctx.globalCompositeOperation = 'lighter';
    for (const f of tongues) {
      const height = f.h * (reduced ? .8 : .66 + .22 * Math.sin(t / 640 + f.p) + .16 * Math.sin(t / 1730 + f.p * 3) + .3 * boost);
      for (let k = 0; k < 9; k++) {
        const q = reduced ? k / 9 : (k / 9 + t / 1000 * f.v) % 1, bend = reduced ? 0 : (Math.sin(t / 330 - q * 3.6 + f.p) * 15 * q + Math.sin(t / 121 - q * 5 + f.p * 2) * 4 * q) * Math.min(1, f.h / 110);
        const p = at(f.x + bend, f.y - q * height), w = f.w * Math.pow(1 - q, .7) * (.55 + .45 * Math.min(1, q * 5)) * 1.7 * u, h = w * (1.25 + q), life = Math.min(1, q * 6) * Math.pow(1 - q, .8) * power;
        ctx.globalAlpha = .5 * life; ctx.drawImage(cool, p.x - w, p.y - h, w * 2, h * 2);
        if (q < .62) { ctx.globalAlpha = .26 * life * (1 - q / .62); ctx.drawImage(hot, p.x - w * .56, p.y - h * .6, w * 1.12, h * 1.2); }
      }
    }
    ctx.restore();
  }

  // What happens by itself now and then, whoever has come: time is cut into slots of `period` ms, and every
  // slot throws its own dice. Returns how long ago the event of this slot began (negative — not yet) and the
  // dice. It depends on the clock alone, so a reload or a fast-forward never piles events up.
  function beat(t, period, seed = 1) {
    const slot = Math.floor(t / period), rand = rng(seed * 7919 + slot * 104729);
    rand();
    return {slot, ms: t - slot * period - rand() * period * .35, rand};
  }

  // ---- Sound: synthesized in the browser --------------------------------------------------------
  const PENTA = [0, 2, 4, 7, 9, 12, 14, 16];
  // Waiting music: a slow, mysterious synth loop in D minor (Dm9, Bbmaj7, Gm, Asus4), eight seconds a chord.
  const MUSIC = [
    {bass: 38, notes: [50, 57, 60, 64, 65]},
    {bass: 34, notes: [46, 53, 57, 62, 65]},
    {bass: 31, notes: [50, 55, 58, 62, 69]},
    {bass: 33, notes: [52, 57, 62, 64, 69]}
  ];
  const CHORD = 8;
  const midi = n => 440 * Math.pow(2, (n - 69) / 12);
  class Voice {
    constructor(Audio) {
      const c = this.ctx = new Audio();
      this.master = c.createGain(); this.master.gain.value = .8; this.master.connect(c.destination);
      this.verb = c.createConvolver(); this.verb.buffer = this.impulse(2.8);
      const wet = c.createGain(); wet.gain.value = .32;
      this.verb.connect(wet); wet.connect(this.master);
    }
    impulse(seconds) {
      const c = this.ctx, length = Math.round(c.sampleRate * seconds), buffer = c.createBuffer(2, length, c.sampleRate);
      for (let ch = 0; ch < 2; ch++) {
        const data = buffer.getChannelData(ch);
        for (let i = 0; i < length; i++) data[i] = (Math.random() * 2 - 1) * Math.pow(1 - i / length, 2.4);
      }
      return buffer;
    }
    out(node, send) {
      node.connect(this.master);
      if (send) { const g = this.ctx.createGain(); g.gain.value = send; node.connect(g); g.connect(this.verb); }
    }
    ping(freq, when, peak, decay, send = .5, type = 'sine') {
      const c = this.ctx, osc = c.createOscillator(), gain = c.createGain();
      osc.type = type; osc.frequency.value = freq;
      gain.gain.setValueAtTime(.0001, when);
      gain.gain.exponentialRampToValueAtTime(peak, when + .003);
      gain.gain.exponentialRampToValueAtTime(.0001, when + decay);
      osc.connect(gain); this.out(gain, send);
      osc.start(when); osc.stop(when + decay + .05);
    }
    noise(when, duration, peak, type, from, to, send = .4, q = .8) {
      const c = this.ctx, length = Math.max(1, Math.round(c.sampleRate * duration));
      const buffer = c.createBuffer(1, length, c.sampleRate), data = buffer.getChannelData(0);
      for (let i = 0; i < length; i++) data[i] = Math.random() * 2 - 1;
      const src = c.createBufferSource(), filter = c.createBiquadFilter(), gain = c.createGain();
      src.buffer = buffer; filter.type = type; filter.Q.value = q;
      filter.frequency.setValueAtTime(from, when);
      filter.frequency.exponentialRampToValueAtTime(to, when + duration);
      gain.gain.setValueAtTime(.0001, when);
      gain.gain.exponentialRampToValueAtTime(peak, when + duration * .35);
      gain.gain.exponentialRampToValueAtTime(.0001, when + duration);
      src.connect(filter); filter.connect(gain); this.out(gain, send);
      src.start(when); src.stop(when + duration + .02);
    }
    // The high crystal "тлиньк": a tiny grace note, a click, then a glassy ring with a shimmer.
    tlink(note, level = 1, delay = 0, octave = 0) {
      const when = this.ctx.currentTime + delay + .01;
      const f = 1396.9 * Math.pow(2, PENTA[note % PENTA.length] / 12 + octave);
      this.ping(f * .75, when, .045 * level, .09, .3);
      this.noise(when + .038, .014, .03 * level, 'highpass', 6500, 7000, .2);
      this.ping(f, when + .04, .12 * level, 1.8);
      this.ping(f * 1.004, when + .04, .05 * level, 1.35);
      this.ping(f * 2.01, when + .04, .028 * level, .45);
      this.ping(f * 3.03, when + .04, .013 * level, .2);
    }
    pad(freqs, delay, attack, hold, release, peak) {
      const c = this.ctx, when = c.currentTime + delay, filter = c.createBiquadFilter(), gain = c.createGain();
      filter.type = 'lowpass'; filter.Q.value = .6;
      filter.frequency.setValueAtTime(380, when);
      filter.frequency.exponentialRampToValueAtTime(2600, when + attack);
      gain.gain.setValueAtTime(.0001, when);
      gain.gain.exponentialRampToValueAtTime(peak, when + attack);
      gain.gain.setValueAtTime(peak, when + attack + hold);
      gain.gain.exponentialRampToValueAtTime(.0001, when + attack + hold + release);
      filter.connect(gain); this.out(gain, .6);
      for (const f of freqs) for (const detune of [-6, 6]) {
        const osc = c.createOscillator();
        osc.type = 'triangle'; osc.frequency.value = f; osc.detune.value = detune;
        osc.connect(filter); osc.start(when); osc.stop(when + attack + hold + release + .1);
      }
    }
    // The waiting music is scheduled a few seconds ahead and repeats for as long as the party gathers.
    startMusic() {
      if (this.music) return;
      const c = this.ctx, bus = c.createGain(), duck = c.createGain(), filter = c.createBiquadFilter();
      const lfo = c.createOscillator(), depth = c.createGain();
      filter.type = 'lowpass'; filter.frequency.value = 1050; filter.Q.value = .8;
      lfo.frequency.value = .04; depth.gain.value = 480;
      lfo.connect(depth); depth.connect(filter.frequency); lfo.start();
      // level — насколько собрался отряд: с каждым вошедшим гул громче и светлее (см. setMusicLevel)
      const level = c.createGain(), k = this.musicLevel || 0;
      level.gain.value = .45 + .55 * k; filter.frequency.value = 760 + 640 * k;
      filter.connect(duck); duck.connect(level); level.connect(bus); this.out(bus, .75);
      bus.gain.setValueAtTime(.0001, c.currentTime);
      bus.gain.exponentialRampToValueAtTime(1, c.currentTime + 6);
      this.music = {bus, duck, level, filter, lfo, next: 0, index: 0};
      this.musicTimer = setInterval(() => this.scheduleMusic(), 400);
      this.scheduleMusic();
    }
    scheduleMusic() {
      const m = this.music, c = this.ctx;
      if (!m || c.state !== 'running') return;
      if (m.next < c.currentTime) m.next = c.currentTime + .1;
      while (m.next < c.currentTime + 3) {
        this.musicChord(MUSIC[m.index % MUSIC.length], m.next);
        m.next += CHORD; m.index++;
      }
    }
    musicChord(chord, when) {
      const c = this.ctx, m = this.music, attack = 3.2, release = 5;
      const env = c.createGain();
      env.gain.setValueAtTime(.0001, when);
      env.gain.exponentialRampToValueAtTime(1, when + attack);
      env.gain.setValueAtTime(1, when + CHORD - 1);
      env.gain.exponentialRampToValueAtTime(.0001, when + CHORD + release);
      env.connect(m.filter);
      const end = when + CHORD + release + .1;
      const voice = (freq, type, level, detune = 0) => {
        const osc = c.createOscillator(), gain = c.createGain();
        osc.type = type; osc.frequency.value = freq; osc.detune.value = detune; gain.gain.value = level;
        osc.connect(gain); gain.connect(env); osc.start(when); osc.stop(end);
      };
      for (const n of chord.notes) for (const detune of [-9, 9]) voice(midi(n), 'sawtooth', .014, detune);
      voice(midi(chord.bass), 'sine', .11);
      voice(midi(chord.bass + 12), 'triangle', .025);
      // Sparse glassy notes high above the pad, like distant stars answering.
      const tones = chord.notes.map(n => n + 24);
      const count = 2 + Math.floor(Math.random() * 3);
      for (let i = 0; i < count; i++) {
        const at = when + 1 + Math.random() * (CHORD - 2), f = midi(tones[Math.floor(Math.random() * tones.length)]);
        for (const [mult, peak, decay] of [[1, .03, 3.4], [2.01, .007, 1.2]]) {
          const osc = c.createOscillator(), gain = c.createGain();
          osc.frequency.value = f * mult;
          gain.gain.setValueAtTime(.0001, at);
          gain.gain.exponentialRampToValueAtTime(peak, at + .01);
          gain.gain.exponentialRampToValueAtTime(.0001, at + decay);
          osc.connect(gain); gain.connect(m.duck); osc.start(at); osc.stop(at + decay + .05);
        }
      }
    }
    // Доля собравшихся (0–1): музыка ожидания нарастает вместе со сбором.
    setMusicLevel(k) {
      this.musicLevel = Math.max(0, Math.min(1, k));
      const m = this.music;
      if (!m) return;
      const now = this.ctx.currentTime;
      m.level.gain.setTargetAtTime(.45 + .55 * this.musicLevel, now, 1.4);
      m.filter.frequency.setTargetAtTime(760 + 640 * this.musicLevel, now, 2);
    }
    duckMusic() {
      const m = this.music;
      if (!m) return;
      const now = this.ctx.currentTime, g = m.duck.gain;
      g.cancelScheduledValues(now);
      g.setTargetAtTime(.5, now, .12);
      g.setTargetAtTime(1, now + 1.6, .9);
    }
    stopMusic(fade = 3) {
      const m = this.music;
      if (!m) return;
      clearInterval(this.musicTimer);
      this.music = null;
      const now = this.ctx.currentTime, g = m.bus.gain;
      g.cancelScheduledValues(now);
      g.setValueAtTime(Math.max(g.value, .0001), now);
      g.exponentialRampToValueAtTime(.0001, now + fade);
      setTimeout(() => { try { m.lfo.stop(); m.bus.disconnect(); } catch { /* the context is already closed */ } }, (fade + .5) * 1000);
    }
    boom(delay = 0, peak = .2) {
      const c = this.ctx, when = c.currentTime + delay, osc = c.createOscillator(), gain = c.createGain();
      osc.frequency.setValueAtTime(92, when);
      osc.frequency.exponentialRampToValueAtTime(36, when + 1.6);
      gain.gain.setValueAtTime(.0001, when);
      gain.gain.exponentialRampToValueAtTime(peak, when + .02);
      gain.gain.exponentialRampToValueAtTime(.0001, when + 2.2);
      osc.connect(gain); this.out(gain, .2);
      osc.start(when); osc.stop(when + 2.3);
    }
  }

  // ---- The scene ---------------------------------------------------------------------------------
  class RitualScene {
    constructor(root, options) {
      // roomOnly — комната без сбора (создание героев): созвездие не собирается, знак нужен только рисунком,
      // поэтому мест может быть и меньше четырёх.
      const sky = Signs.layout(options.sign, options.roomOnly ? Math.min(8, Math.max(3, options.players.length)) : options.players.length);
      if (!sky) throw new Error('Ритуал рассчитан на 3–8 участников');
      this.introId = INTROS[options.intro] ? options.intro : 'stars';
      this.finaleDelay = this.introId === 'stars' ? TIMING.finaleDelay : TIMING.signDelay;      // ms from the last arrival to the finale
      this.roomId = ROOMS[options.room] ? options.room : 'banners';
      if (new Set(options.players.map(p => p.id)).size !== options.players.length) throw new Error('Повторяющиеся места ритуала');
      this.root = root;
      this.options = options;
      this.steps = Array.isArray(options.steps) && options.steps.length > 1 ? options.steps : null;
      this.players = options.players.map(p => ({...p, joined: false, ready: false, step: this.steps ? this.steps[0] : 'Знакомится с миром'}));
      // Деления шкалы обучения: хозяин присылает долю пройденного — шкала мельче.
      this.segments = options.segments > 0 ? options.segments : this.steps ? this.steps.length - 1 : 4;
      this.sign = sky.sign;
      this.geo = this.buildGeometry(sky);
      this.edges = this.geo.edges;
      this.queue = [];
      this.accepted = new Set();
      this.lit = new Map();
      this.cues = [];
      this.echoes = [];
      this.particles = [];
      this.meteors = [];
      this.phase = 'gathering';
      this.time = 0;
      this.nextArrival = 0;
      this.lastIgnition = -1e9;
      this.phaseStart = 0;
      this.lastFrame = null;
      this.speed = 1;          // the lab can run the scene faster or slower (setSpeed); the TV always runs at 1
      this.speedSet = false;
      this.roll = sky.roll * Math.PI / 180;
      this.rollNow = this.roll;
      this.rollSpeed = 0;
      this.sway = 0;
      this.skyAngle = 0;
      this.skyLevel = 1;
      this.fogLevel = 1;
      this.fogClock = 0;
      this.motionQuery = matchMedia('(prefers-reduced-motion: reduce)');
      this.motionOverride = null;
      this.sound = false;
      this.musicEnabled = options.music !== false;
      const rand = this.rand = rng(7919 + this.players.length);
      this.nextMeteor = 7000 + rand() * 6000;
      this.nextFlare = 4000;
      this.nextNova = 38000 + rand() * 20000;
      this.nextEcho = 0;
      this.twinkles = Array.from({length: 120}, () => {
        const roll = rand();
        return {
          r: Math.sqrt(rand()), a: rand() * TAU, size: .7 + Math.pow(rand(), 3) * 1.4, base: .3 + rand() * .55,
          f1: .4 + rand() * 1.3, f2: .9 + rand() * 1.9, p: rand() * TAU,
          tint: roll < .55 ? 'blue' : roll < .8 ? 'white' : roll < .94 ? 'warm' : 'red', flareAt: -1e9, novaAt: -1e9
        };
      });
      this.fogBlobs = Array.from({length: 7}, (_, i) => ({
        x: rand(), y: rand(), r: .45 + rand() * .55, a: .09 + rand() * .08, sx: .015 + rand() * .025, sy: .012 + rand() * .02,
        p: rand() * TAU, tint: ['indigo', 'violet', 'teal', 'indigo', 'violet', 'teal', 'indigo'][i]
      }));

      const sprites = this.sprites = {glow: {}, soft: {}, core: coreSprite(), spike: spikeSprite(TINTS.blue), spikeGold: spikeSprite(TINTS.gold)};
      for (const [name, rgb] of Object.entries(TINTS)) { sprites.glow[name] = glowSprite(rgb); sprites.soft[name] = softSprite(rgb); }
      sprites.noiseA = noiseSprite(128, [92, 104, 200], 11);
      sprites.noiseB = noiseSprite(128, [56, 132, 176], 23);

      root.replaceChildren();
      root.classList.add('ritual-scene');
      root.dataset.phase = 'gathering';
      root.dataset.intro = this.introId;
      root.dataset.room = this.roomId;
      root.setAttribute('aria-label', INTROS[this.introId].label || 'Сбор участников');
      this.fogCanvas = element('canvas', 'ritual-fog', root);
      this.fogCtx = this.fogCanvas.getContext('2d');
      this.fogPatterns = {
        noiseA: this.fogCtx.createPattern && this.fogCtx.createPattern(sprites.noiseA, 'repeat'),
        noiseB: this.fogCtx.createPattern && this.fogCtx.createPattern(sprites.noiseB, 'repeat')
      };
      this.canvas = element('canvas', 'ritual-sky', root);
      this.ctx = this.canvas.getContext('2d');
      this.introLayer = element('div', 'ritual-intro', root);      // an intro other than the constellation builds here
      this.introLayer.setAttribute('aria-hidden', 'true');
      element('div', 'ritual-vignette', root);
      element('div', 'ritual-hall', root);
      for (const c of [this.fogCanvas, this.canvas]) c.setAttribute('aria-hidden', 'true');
      const labelLayer = element('div', 'ritual-labels', root);
      labelLayer.setAttribute('aria-hidden', 'true');
      this.labels = this.players.map(p => {
        const label = element('div', 'ritual-label', labelLayer);
        const avatar = element('span', 'ritual-avatar', label);
        element('i', 'ritual-avatar-head', avatar);
        element('i', 'ritual-avatar-body', avatar);
        const name = element('span', 'ritual-name', label, p.name);
        return {label, avatar, name, state: 'hidden', w: 0, h: 0};
      });
      this.title = element('div', 'ritual-title', root, options.title || '');
      this.room = ROOMS[this.roomId].create(this);
      this.banners = this.room.root;          // the room under its first name: hosts and checks still use it
      this.bannerNodes = this.room.nodes;
      this.crest = element('div', 'ritual-crest', root);
      this.crest.innerHTML = Signs.emblem(this.sign);
      this.finish = element('div', 'ritual-finish', root, options.finish || 'Отряд собран');
      this.fx = element('canvas', 'ritual-fx', root);
      this.fx.setAttribute('aria-hidden', 'true');
      this.fxCtx = this.fx.getContext('2d');
      element('div', 'ritual-curtain', root);
      this.announce = element('div', 'ritual-announcement', root);
      this.announce.setAttribute('role', 'status');
      this.intro = INTROS[this.introId].create ? INTROS[this.introId].create(this) : null;      // null — the constellation below

      this.resizeObserver = new ResizeObserver(() => this.resize());
      this.resizeObserver.observe(root);
      this.resize();
      this.players.forEach(p => this.updatePlayer(p.id, {}, true));
      this.frame = this.frame.bind(this);
      this.raf = requestAnimationFrame(this.frame);
    }

    // The sky of the gathering and the sign it folds into: `sky` comes from ritual-signs.js.
    buildGeometry(sky) {
      const pts = sky.pts, edges = sky.edges;
      const cx = pts.reduce((s, p) => s + p.x, 0) / pts.length, cy = pts.reduce((s, p) => s + p.y, 0) / pts.length;
      pts.forEach(p => { p.x -= cx; p.y -= cy; });
      const k = RADIUS / Math.max(...pts.map(p => Math.hypot(p.x, p.y)));
      pts.forEach(p => { p.x *= k; p.y *= k; p.z *= k; });
      // How far the sign's line bows away from each straight edge; the edge bends by it while folding.
      for (const e of edges) {
        if (e.extra) continue;
        const last = e.path.length - 1, s0 = e.path[0], s1 = e.path[last];
        e.dev = e.path.map((p, i) => ({x: p.x - mix(s0.x, s1.x, i / last), y: p.y - mix(s0.y, s1.y, i / last)}));
      }
      // The golden line is drawn in short steps of about the same length on every stroke.
      const trace = sky.trace.map(piece => ({...piece, steps: Math.max(6, Math.min(40, Math.ceil((piece.s1 - piece.s0) / 8)))}));
      const rand = rng(31 + pts.length);
      pts.forEach((p, i) => {
        Object.assign(p, {f1: .22 + rand() * .2, f2: .18 + rand() * .2, p1: rand() * TAU, p2: rand() * TAU, tw: rand() * TAU, note: i});
        p.motes = Array.from({length: 16}, () => ({a: rand() * TAU, r: 120 + rand() * 90, sp: .7 + rand() * .8, s: .6 + rand() * .8}));
      });
      // Labels sit on an ellipse, each roughly outward from its star, never crossing their neighbours.
      const n = pts.length, ang = pts.map(p => Math.atan2(p.y / RY, p.x / RX));
      const central = pts.map(p => Math.hypot(p.x, p.y) < RADIUS * .3);
      const placed = ang.filter((_, i) => !central[i]);
      central.forEach((isCentral, i) => {
        if (!isCentral || !placed.length) return;
        placed.sort((a, b) => a - b);
        let best = -1, at = 0;
        placed.forEach((a, j) => {
          const next = j + 1 < placed.length ? placed[j + 1] : placed[0] + TAU;
          if (next - a > best) { best = next - a; at = a + best / 2; }
        });
        ang[i] = at; placed.push(at);
      });
      const gap = TAU / n * .86;
      for (let it = 0; it < 120; it++) {
        const order = ang.map((_, i) => i).sort((a, b) => ang[a] - ang[b]);
        for (let j = 0; j < n; j++) {
          const a = order[j], b = order[(j + 1) % n];
          const d = ang[b] - ang[a] + (j === n - 1 ? TAU : 0);
          if (d < gap) { ang[a] -= (gap - d) / 2; ang[b] += (gap - d) / 2; }
        }
      }
      pts.forEach((p, i) => { p.labelAngle = ang[i]; });
      return {pts, edges, trace, focus: sky.focus};
    }

    resize() {
      this.width = Math.max(1, this.root.clientWidth);
      this.height = Math.max(1, this.root.clientHeight);
      const ratio = this.ratio = Math.min(devicePixelRatio || 1, 2);
      for (const c of [this.canvas, this.fx]) { c.width = Math.round(this.width * ratio); c.height = Math.round(this.height * ratio); }
      this.ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
      this.fxCtx.setTransform(ratio, 0, 0, ratio, 0, 0);
      this.fogCanvas.width = Math.max(32, Math.ceil(this.width / 5));
      this.fogCanvas.height = Math.max(18, Math.ceil(this.height / 5));
      this.unit = this.scale = Math.min(this.width / 1600, this.height / 900);
      this.cx = this.width / 2;
      this.cy = this.height / 2;
      if (this.root.style.setProperty) this.root.style.setProperty('--ru', String(this.unit));
      if (this.intro) this.intro.resize(); else this.buildSky();
      this.room.layout();
      this.measureLabels();
    }

    // The far sky is painted once: a faint milky band and a few thousand dim stars. It slowly turns.
    buildSky() {
      const ratio = this.ratio, size = Math.ceil(Math.hypot(this.width, this.height) * ratio) + 4;
      const c = this.skyCanvas = canvas(size), ctx = c.getContext('2d'), rand = rng(1301);
      this.skySize = size;
      const band = -.52, bx = Math.cos(band), by = Math.sin(band);
      for (let i = 0; i < 34; i++) {
        const along = (rand() - .5) * size * 1.1, off = gauss(rand) * size * .045;
        const r = size * (.04 + rand() * .08);
        ctx.globalAlpha = .035 + rand() * .045;
        ctx.drawImage(this.sprites.soft[i % 3 ? 'indigo' : 'violet'], size / 2 + bx * along - by * off - r, size / 2 + by * along + bx * off - r, r * 2, r * 2);
      }
      const count = Math.round(size * size / ratio / ratio / 1250);
      for (let i = 0; i < count; i++) {
        let x, y;
        if (rand() < .45) {
          const along = (rand() - .5) * size * 1.1, off = gauss(rand) * size * .06;
          x = size / 2 + bx * along - by * off; y = size / 2 + by * along + bx * off;
        } else { x = rand() * size; y = rand() * size; }
        const mag = Math.pow(rand(), 6), tint = rand();
        ctx.globalAlpha = .16 + rand() * .42 + mag * .4;
        ctx.fillStyle = tint < .7 ? '#c9d8ff' : tint < .9 ? '#ffffff' : '#ffe2c4';
        ctx.beginPath(); ctx.arc(x, y, (.3 + mag * 1.2) * ratio, 0, TAU); ctx.fill();
      }
      ctx.globalAlpha = 1;
    }

    measureLabels() {
      for (const l of this.labels) {
        l.w = l.name.offsetWidth || 120 * this.unit;
        l.h = l.name.offsetHeight || 32 * this.unit;
      }
    }

    setReducedMotion(value) { this.motionOverride = value; }

    // Скорость для лаборатории: время сцены и CSS-анимации внутри неё (подписи, знамёна) идут в k раз быстрее.
    setSpeed(k) {
      this.speed = Math.max(.25, Math.min(4, Number(k) || 1));
      this.speedSet = true;
    }

    async setSound(enabled) {
      this.sound = enabled;
      if (!enabled) {
        if (this.voice) await this.voice.ctx.suspend();
        return;
      }
      const Audio = window.AudioContext || window.webkitAudioContext;
      if (!Audio) { this.sound = false; return; }
      if (!this.voice) this.voice = new Voice(Audio);
      this.syncMusic();
      // Browsers keep audio silent until the first gesture; the first click or key press starts it.
      if (this.voice.ctx.state !== 'running' && !this.unlock) {
        this.unlock = () => {
          if (!this.sound || !this.voice) return;
          this.voice.ctx.resume().then(() => { this.voice.scheduleMusic(); this.dropUnlock(); }, () => {});
        };
        for (const type of ['pointerdown', 'keydown', 'touchstart']) window.addEventListener(type, this.unlock, true);
      }
      await this.voice.ctx.resume();
      this.voice.scheduleMusic();
      this.dropUnlock();
    }

    dropUnlock() {
      if (!this.unlock) return;
      for (const type of ['pointerdown', 'keydown', 'touchstart']) window.removeEventListener(type, this.unlock, true);
      this.unlock = null;
    }

    setMusic(enabled) {
      this.musicEnabled = enabled;
      this.syncMusic();
    }

    // Music plays from the first moment until everyone has gathered; the finale has its own sound.
    syncMusic() {
      if (!this.voice) return;
      this.voice.setMusicLevel(this.lit.size / this.players.length);
      if (this.sound && this.musicEnabled && this.phase === 'gathering') this.voice.startMusic();
      else this.voice.stopMusic(this.phase === 'finale' ? 3.5 : 1.2);
    }

    play(fn) {
      if (!this.sound || !this.voice || this.voice.ctx.state !== 'running') return;
      try { fn(this.voice); } catch { /* A failed sound never stops the ceremony. */ }
    }

    cue(at, fn, sound = false) {
      this.cues.push({at, fn, sound});
      this.cues.sort((a, b) => a.at - b.at);
    }

    // Зажигает звезду сразу, без выхода: так сцена восстанавливается после перезагрузки или догоняет хозяина.
    lightInstantly(i) {
      const id = this.players[i].id;
      if (this.lit.has(id)) return;
      this.accepted.add(id);
      this.lit.set(id, -1e5);
      this.players[i].joined = true;
      this.labels[i].state = 'shown';
      this.labels[i].label.classList.add('is-shown', 'is-instant');
      if (this.intro && this.intro.instant) this.intro.instant(i);
    }

    connectLit() {
      for (const e of this.edges) {
        if (e.start === undefined && this.lit.has(this.players[e.a].id) && this.lit.has(this.players[e.b].id)) Object.assign(e, {start: -1e5, from: e.a, to: e.b});
      }
    }

    // Финал с места, на котором он сейчас у хозяина (мс от его начала): телевизор открыли поздно или вкладка спала.
    enterFinale(offset = 0) {
      this.players.forEach((_, i) => this.lightInstantly(i));
      this.connectLit();
      this.queue = [];
      this.finaleOffset = Math.max(0, Math.min(offset, TIMING.finale));
      this.setPhase('finale');
    }

    // Хозяин сообщает своё время финала; сцена подстраивается, только если заметно отстала.
    syncFinale(ms) {
      if (typeof ms !== 'number' || ms < 0 || ms >= TIMING.finale) return;
      if (this.phase === 'gathering') {
        const settled = this.lit.size === this.players.length && !this.queue.length && this.time >= this.lastIgnition + this.finaleDelay - 1800;
        if (settled || ms > 2500) this.enterFinale(ms);
      } else if (this.phase === 'finale') {
        const drift = ms - (this.time - this.phaseStart);
        if (drift > 2000) { this.phaseStart -= drift; for (const c of this.cues) c.at -= drift; }
      }
    }

    // У хозяина уже идёт обучение, а сцена ещё собирается (телевизор открыли после финала) — сразу к знамёнам.
    syncTutorial() {
      if (this.phase !== 'gathering') return;
      this.players.forEach((_, i) => this.lightInstantly(i));
      this.connectLit();
      this.queue = [];
      this.setPhase('tutorial');
    }

    // Комната без сбора: сцена сразу встаёт в комнату, все места заняты.
    openRoom() {
      if (this.phase !== 'gathering') return;
      for (const p of this.players) { p.joined = true; this.accepted.add(p.id); this.lit.set(p.id, -1e5); }
      this.queue = [];
      this.setPhase('tutorial');
    }

    join(id) {
      if (this.phase !== 'gathering' || this.accepted.has(id)) return false;
      const player = this.players.find(p => p.id === id);
      if (!player) return false;
      this.accepted.add(id);
      player.joined = true;
      this.queue.push(id);
      this.options.onChange?.();
      return true;
    }

    updatePlayer(id, changes, silent = false) {
      const i = this.players.findIndex(p => p.id === id);
      if (i < 0) return;
      const player = this.players[i];
      const wasReady = player.ready;
      if (typeof changes.name === 'string') player.name = changes.name;
      if (typeof changes.gender === 'string') player.gender = changes.gender;
      if (typeof changes.step === 'string') player.step = changes.step;
      if (changes.ready === true) player.ready = true;
      const node = this.room.nodes[i];
      this.labels[i].name.textContent = player.name;
      node.name.textContent = player.name;
      if (typeof changes.icon === 'string') player.icon = changes.icon;
      if (typeof changes.mood === 'string') player.mood = changes.mood;
      const lower = String(player.step).toLowerCase();
      const icon = STEP_ICONS.find(([part]) => lower.includes(part));
      const iconName = player.ready ? '' : STEP_SVG[player.icon] ? player.icon : icon ? icon[1] : 'world';
      const iconChanged = node.iconName !== iconName;
      node.iconName = iconName;
      node.mood = player.ready ? '' : player.mood || '';
      node.caption = !player.ready ? player.step : player.gender === 'f' ? 'Готова' : 'Готов';
      let index = this.steps ? this.steps.indexOf(player.step) : -1;
      if (typeof changes.progress === 'number') { player.progress = changes.progress; index = Math.floor(clamp01(changes.progress) * this.segments + 1e-6); }
      if (index >= 0) node.progress = clamp01(index / this.segments);
      node.done = player.ready ? this.segments : Math.round(node.progress * this.segments);
      node.ready = player.ready;
      this.room.render(i, node, player, iconChanged);
      if (player.ready && !wasReady && !silent && this.phase === 'tutorial') {
        this.play(v => { v.tlink(i, .6, 0, -1); v.tlink(i + 2, .5, .14, -1); v.noise(v.ctx.currentTime, .6, .025, 'lowpass', 1400, 500, .3); });
      }
      if (this.labels[i].name.offsetWidth !== undefined) this.measureLabels();
      if (!silent) this.options.onChange?.();
    }

    snapshot() {
      return {players: this.players.map(p => ({...p})), phase: this.phase, title: this.options.title};
    }

    restore(snapshot) {
      // The host supplies a trusted snapshot of this ritual. No entrance is replayed on reload.
      for (const saved of snapshot.players || []) {
        const i = this.players.findIndex(p => p.id === saved.id);
        if (i < 0) continue;
        if (saved.joined) this.lightInstantly(i);
        this.updatePlayer(saved.id, saved, true);
      }
      this.connectLit();
      this.queue = [];
      this.skyLevel = 1 - .68 * this.lit.size / this.players.length;
      // finaleElapsed — мс от начала финала по часам хозяина (отрицательное — финал ещё впереди). Без него сцена,
      // где все уже собрались, как и прежде открывается сразу на знамёнах.
      const ms = snapshot.finaleElapsed, all = this.accepted.size === this.players.length;
      if (all && typeof ms === 'number' && ms < TIMING.finale) {
        if (ms >= 0) this.enterFinale(ms);
        else this.lastIgnition = this.time - ms - this.finaleDelay;
      } else if (all) this.setPhase('tutorial');
      if (snapshot.phase === 'complete') this.setPhase('complete');
      this.options.onChange?.();
    }

    setPhase(phase) {
      const from = this.phase;
      this.phase = phase;
      this.phaseStart = this.time;
      this.root.dataset.phase = phase;
      this.room.root.hidden = !(phase === 'tutorial' || phase === 'departing');
      this.introLayer.hidden = !(phase === 'gathering' || phase === 'finale');
      this.syncMusic();
      if (phase === 'finale') this.startFinale();
      if (phase === 'tutorial') this.room.arrive(from === 'finale');
      if (this.room.phase) this.room.phase(phase, from);
      if (phase === 'departing') {
        this.play(v => {
          v.pad([349.2, 440, 523.3, 698.5], .2, 1.3, 2, 2.6, .03);
          this.players.forEach((_, i) => v.tlink(i, .55, .6 + i * .11));
          v.boom(1.5, .12);
        });
      }
      this.options.onPhase?.(phase);
      this.options.onChange?.();
    }

    startFinale() {
      // t — начало финала на часах сцены; при входе в середину финала (enterFinale) оно уже в прошлом
      const t = this.phaseStart = this.time - (this.finaleOffset || 0);
      this.finaleOffset = 0;
      this.finaleRoll = this.rollNow;
      this.finaleSpeed = this.rollSpeed;
      this.lightsFrom = this.intro ? this.intro.lights() : this.geo.pts.map(p => ({x: this.cx + p.sx * this.unit, y: this.cy + p.sy * this.unit}));
      if (this.intro) this.intro.startFinale(t);
      if (this.intro && this.intro.partings) this.players.forEach((_, i) => this.cue(t + this.intro.leaveAt(i) + PART.sink + PART.fly, () => this.play(v => v.tlink(i, .5)), true));
      this.cue(t + 150, () => this.play(v => v.noise(v.ctx.currentTime, 1.5, .03, 'lowpass', 280, 1400, .5)), true);
      this.cue(t + F.morph - 100, () => this.play(v => v.pad([174.6, 261.6, 349.2, 440, 523.3], 0, 3.2, 2, 3, .035)), true);
      if (!this.intro) this.cue(t + F.morph, () => this.dissolveExtras());
      this.geo.pts.forEach((p, i) => this.cue(t + F.trace + p.frac * F.traceLength, () => this.play(v => v.tlink(i, .7)), true));
      this.cue(t + F.flash, () => this.play(v => {
        [0, 2, 3, 5].forEach(n => v.tlink(n, .85));
        v.noise(v.ctx.currentTime, .9, .06, 'bandpass', 600, 7000, .5, 1.2);
        v.boom(0, .2);
      }), true);
      this.cue(t + F.flip + 150, () => this.play(v => v.noise(v.ctx.currentTime, 1.9, .035, 'lowpass', 4000, 260, .5)), true);
      this.players.forEach((_, i) => {
        const at = t + F.lights + i * 90 + F.lightsLength;
        this.cue(at, () => {
          this.room.land(i);
          if (this.time - at <= 500) this.play(v => v.tlink(i, .4, 0, -1));
        });
      });
      this.cue(t + F.banners, () => this.room.show());
    }

    dissolveExtras() {
      if (this.reduced) return;
      const poses = this.players.map((_, i) => this.pose(i));
      for (const e of this.edges) {
        if (!e.extra || e.start === undefined) continue;
        for (let k = 0; k < 16; k++) {
          const q = this.rand(), a = poses[e.a], b = poses[e.b], ang = this.rand() * TAU, sp = (12 + this.rand() * 30) * this.unit;
          this.particles.push({x: mix(a.x, b.x, q), y: mix(a.y, b.y, q), vx: Math.cos(ang) * sp, vy: Math.sin(ang) * sp - 8 * this.unit,
            born: this.time, life: 1100 + this.rand() * 900, size: (3 + this.rand() * 4) * this.unit, tint: this.rand() < .5 ? 'gold' : 'blue'});
        }
      }
    }

    ignite(id) {
      const t = this.time, i = this.players.findIndex(p => p.id === id);
      this.lit.set(id, t);
      this.lastIgnition = t;
      if (this.voice) this.voice.setMusicLevel(this.lit.size / this.players.length);
      this.nextArrival = t + TIMING.arrivalGap;
      this.announce.textContent = this.players[i].name;
      let order = 0;
      for (const e of this.edges) {
        const other = e.a === i ? e.b : e.b === i ? e.a : -1;
        if (other < 0 || other === i || !this.lit.has(this.players[other].id)) continue;
        Object.assign(e, {start: t + TIMING.edgeStart + order++ * TIMING.edgeStagger, from: i, to: other});
      }
      if (this.intro) { this.intro.arrive(i, t); return; }
      this.cue(t + TIMING.charge, () => this.play(v => { v.duckMusic(); v.tlink(i); }));
      this.cue(t + TIMING.echo, () => this.echoFrom(i));
    }

    edgeReady(e) { return e.start !== undefined && this.time >= e.start + TIMING.edgeTravel; }

    // A glint runs from the star through everything already joined to it.
    echoFrom(start, gentle = false) {
      if (this.phase !== 'gathering' || this.reduced) return;
      const seen = new Set([start]);
      let frontier = [start], depth = 0;
      while (frontier.length) {
        const next = [];
        for (const a of frontier) for (const e of this.edges) {
          if (!this.edgeReady(e)) continue;
          const b = e.a === a ? e.b : e.b === a ? e.a : -1;
          if (b < 0 || seen.has(b)) continue;
          seen.add(b); next.push(b);
          this.echoes.push({from: a, to: b, start: this.time + depth * 620, dur: 620, strength: gentle ? .6 : 1});
        }
        frontier = next; depth++;
      }
    }

    frame(stamp) {
      if (this.destroyed) return;
      let dt = 0;
      // Hidden tabs pause the ceremony, so queued players each retain their full entrance.
      if (this.lastFrame !== null && !document.hidden) dt = Math.min(stamp - this.lastFrame, 80);
      this.lastFrame = stamp;
      this.reduced = this.motionOverride ?? this.motionQuery.matches;
      this.root.classList.toggle('ritual-reduced', this.reduced);
      if (this.speed === 1) { this.time += dt; this.step(dt); }
      else for (let left = dt * this.speed; left > 0; left -= 20) { const d = Math.min(20, left); this.time += d; this.step(d); }
      if (this.speedSet || this.speed !== 1) {
        for (const a of this.root.getAnimations({subtree: true})) if (a.playbackRate !== this.speed) a.playbackRate = this.speed;
        this.speedSet = false;
      }
      this.draw();
      if (this.room.draw && !this.room.root.hidden) this.room.draw();
      this.raf = requestAnimationFrame(this.frame);
    }

    // Перемотка без рисования: лаборатория и проверки пропускают ожидание между событиями.
    fastForward(ms) {
      for (let left = ms; left > 0; left -= 20) { const dt = Math.min(20, left); this.time += dt; this.step(dt); }
    }

    step(dt) {
      const t = this.time, n = this.players.length;
      if (this.phase === 'gathering' && this.queue.length && t >= this.nextArrival) this.ignite(this.queue.shift());
      while (this.cues.length && this.cues[0].at <= t) {
        const c = this.cues.shift();
        if (!(c.sound && t - c.at > 500)) c.fn();
      }
      if (this.phase === 'gathering' && this.lit.size === n && !this.queue.length && t >= this.lastIgnition + this.finaleDelay) this.setPhase('finale');
      if (this.phase === 'finale' && t - this.phaseStart >= TIMING.finale) this.setPhase('tutorial');
      if (this.phase === 'tutorial' && this.players.every(p => p.ready)) this.setPhase('departing');
      if (this.phase === 'departing' && t - this.phaseStart >= TIMING.departing) {
        this.setPhase('complete'); this.options.onComplete?.();
      }

      const ft = this.phase === 'finale' ? t - this.phaseStart : 0, lit = this.lit.size, reduced = this.reduced;
      const motion = reduced ? 0 : 1;
      if (this.phase === 'gathering') {
        // The sky sways around the way the sign will stand, never far from it. The more of the party has arrived,
        // the livelier the sky.
        const pace = motion * (.7 + .1 * lit) / SWAY / 1000;
        this.sway += pace * dt;
        this.rollNow = this.roll + SWAY * Math.PI / 180 * Math.sin(this.sway);
        this.rollSpeed = SWAY * Math.PI / 180 * Math.cos(this.sway) * pace;
      } else if (this.phase === 'finale') {
        const v = this.finaleSpeed, r1 = this.finaleRoll + v * 600;
        if (ft < 1200) this.rollNow = this.finaleRoll + v * ft * (1 - ft / 2400);
        else this.rollNow = r1 + (Math.round(r1 / TAU) * TAU - r1) * easeInOut((ft - 1200) / 3400);
      } else this.rollNow = 0;
      this.skyAngle += motion * .0000045 * dt;
      const settle = this.phase === 'gathering' ? 1 : this.phase === 'finale' ? 1 - easeInOut(ft / 3600) : 0;
      const s = t / 1000;
      this.tumble = settle * motion;
      this.yaw = .3 * Math.sin(s * .21) * this.tumble;
      this.pitch = .22 * Math.sin(s * .15 + 1.3) * this.tumble;
      this.breath = 1 + .04 * Math.sin(s * .5) * this.tumble;
      const skyTarget = this.phase === 'gathering' ? 1 - .68 * lit / n : this.phase === 'finale' ? .1 : 0;
      const fogTarget = this.phase === 'gathering' ? 1 - .35 * lit / n : this.phase === 'finale' ? .55 : .8;
      const k = 1 - Math.exp(-dt / 1400);
      this.skyLevel += (skyTarget - this.skyLevel) * k;
      this.fogLevel += (fogTarget - this.fogLevel) * k;
      this.fogClock += dt * (this.phase === 'finale' ? Math.max(.15, 1 - ft / 2000) : 1) * motion;
      if (this.intro) { if (this.intro.step) this.intro.step(dt); return; }

      if (this.phase !== 'gathering' || reduced) return;
      const quiet = t - this.lastIgnition > 3500 && !this.queue.length;
      if (t > this.nextMeteor) {
        if (quiet) this.spawnMeteor();
        this.nextMeteor = t + 11000 + this.rand() * 14000;
      }
      if (t > this.nextFlare) {
        this.twinkles[Math.floor(this.rand() * this.twinkles.length)].flareAt = t;
        this.nextFlare = t + 3500 + this.rand() * 5000;
      }
      if (t > this.nextNova && t - this.lastIgnition > 5000) {
        const far = this.twinkles.filter(star => star.r > .45);
        far[Math.floor(this.rand() * far.length)].novaAt = t;
        this.nextNova = t + 50000 + this.rand() * 30000;
      }
      if (t > this.nextEcho) {
        const ready = this.players.map((_, i) => i).filter(i => this.edges.some(e => (e.a === i || e.b === i) && this.edgeReady(e)));
        if (ready.length && quiet) this.echoFrom(ready[Math.floor(this.rand() * ready.length)], true);
        this.nextEcho = t + Math.max(6000, 13000 - lit * 700) + this.rand() * 5000;
      }
    }

    spawnMeteor() {
      const side = this.rand() < .5 ? -1 : 1, ang = .28 + this.rand() * .45;
      this.meteors.push({
        x: this.width * (.5 + side * (.12 + this.rand() * .3)), y: this.height * this.rand() * .3,
        dx: side * Math.cos(ang), dy: Math.sin(ang), speed: (900 + this.rand() * 600) * this.unit,
        length: (160 + this.rand() * 120) * this.unit, born: this.time, life: 800 + this.rand() * 400
      });
    }

    nodeMorph(i) {
      if (this.phase === 'gathering') return 0;
      if (this.phase !== 'finale') return 1;
      const ft = this.time - this.phaseStart;
      if (this.reduced) return ft >= 3200 ? 1 : 0;
      return easeInOut((ft - F.morph - this.geo.pts[i].depth * 170) / F.morphLength);
    }

    pose(i) {
      const p = this.geo.pts[i], s = this.time / 1000, m = this.nodeMorph(i), w = (this.tumble || 0) * (1 - m);
      const breath = this.breath || 1;
      let x = p.x * breath + Math.sin(s * p.f1 + p.p1) * 11 * w;
      let y = p.y * breath + Math.cos(s * p.f2 + p.p2) * 9 * w;
      const z = p.z * (1 - m) + Math.sin(s * .21 + p.p1) * 18 * w;
      x = mix(x, p.sx, m); y = mix(y, p.sy, m);
      const c = Math.cos(this.rollNow), sn = Math.sin(this.rollNow);
      const rx = x * c - y * sn, ry = x * sn + y * c;
      const yaw = this.yaw || 0, pitch = this.pitch || 0;
      const x2 = rx * Math.cos(yaw) + z * Math.sin(yaw);
      let z2 = -rx * Math.sin(yaw) + z * Math.cos(yaw);
      const y2 = ry * Math.cos(pitch) - z2 * Math.sin(pitch);
      z2 = ry * Math.sin(pitch) + z2 * Math.cos(pitch);
      const depth = 1100 / (1100 + z2);
      return {x: this.cx + x2 * depth * this.unit, y: this.cy + y2 * depth * this.unit, depth};
    }

    labelAnchor(i) {
      const p = this.geo.pts[i], s = this.time / 1000, a = p.labelAngle + this.rollNow, w = this.tumble || 0;
      const ex = Math.cos(a) * RX, ey = Math.sin(a) * RY, len = Math.hypot(ex, ey) || 1;
      return {
        x: this.cx + (ex + Math.sin(s * .3 + p.p1) * 6 * w) * this.unit,
        y: this.cy + (ey + Math.cos(s * .27 + p.p2) * 5 * w) * this.unit,
        ux: ex / len, uy: ey / len
      };
    }

    star(x, y, core, glow, alpha, tint = 'blue', spike = 0, spikeAlpha = 0, gold = false) {
      const ctx = this.ctx;
      if (glow > .5 && alpha > 0) {
        ctx.globalAlpha = Math.min(1, alpha);
        ctx.drawImage(this.sprites.glow[tint], x - glow, y - glow, glow * 2, glow * 2);
      }
      if (spike > 1 && spikeAlpha > 0) {
        ctx.globalAlpha = Math.min(1, spikeAlpha);
        ctx.drawImage(gold ? this.sprites.spikeGold : this.sprites.spike, x - spike, y - spike, spike * 2, spike * 2);
      }
      if (core > .2 && alpha > 0) {
        ctx.globalAlpha = Math.min(1, alpha);
        ctx.drawImage(this.sprites.core, x - core, y - core, core * 2, core * 2);
      }
    }

    stroke(points, width, color, alpha) {
      if (points.length < 2 || alpha <= 0) return;
      const ctx = this.ctx;
      ctx.globalAlpha = Math.min(1, alpha);
      ctx.strokeStyle = color;
      ctx.lineWidth = width;
      ctx.lineCap = 'round'; ctx.lineJoin = 'round';
      ctx.beginPath();
      ctx.moveTo(points[0].x, points[0].y);
      for (let i = 1; i < points.length; i++) ctx.lineTo(points[i].x, points[i].y);
      ctx.stroke();
    }

    // Points of an edge from `from` towards `to`, bent towards the sign while folding, cut at `progress`.
    edgePath(e, poses, progress) {
      const A = poses[e.a], B = poses[e.b], bend = e.extra ? 0 : Math.min(this.nodeMorph(e.a), this.nodeMorph(e.b));
      let pts;
      if (bend > 0) {
        const last = e.dev.length - 1;
        pts = e.dev.map((d, k) => ({x: mix(A.x, B.x, k / last) + d.x * bend * this.unit, y: mix(A.y, B.y, k / last) + d.y * bend * this.unit}));
      } else pts = [A, B];
      if (e.from === e.b) pts = pts.slice().reverse();
      if (progress >= 1) return pts;
      const total = (pts.length - 1) * progress, whole = Math.floor(total), part = total - whole;
      const cut = pts.slice(0, whole + 1);
      const a = pts[whole], b = pts[Math.min(whole + 1, pts.length - 1)];
      cut.push({x: mix(a.x, b.x, part), y: mix(a.y, b.y, part)});
      return cut;
    }

    // Another intro paints its own layer; the conductor keeps the title, the flash, the lights and the room.
    drawCustom() {
      const phase = this.phase, ft = phase === 'finale' ? this.time - this.phaseStart : 0, reduced = this.reduced;
      const live = phase === 'gathering' || phase === 'finale';
      this.drawFog([]);
      this.fogCanvas.style.opacity = !this.room.hall ? '0' : live ? String(ease((ft - F.banners) / 1400)) : '1';
      this.title.style.opacity = phase === 'finale' ? String(ease((ft - F.title) / 1000) * (1 - ease((ft - F.flash) / 400))) : '0';
      if (live) {
        this.introLayer.style.opacity = phase === 'finale' ? String(1 - ease((ft - F.flip - (reduced ? 0 : 500)) / (reduced ? 900 : 1500))) : '1';
        this.intro.draw(ft);
      } else this.labels.forEach(l => { this.setLabel(l, 'hidden'); l.label.style.opacity = '0'; });
      this.drawFx(ft);
    }

    draw() {
      if (this.intro) return this.drawCustom();
      const ctx = this.ctx, W = this.width, H = this.height, u = this.unit, t = this.time;
      const phase = this.phase, ft = phase === 'finale' ? t - this.phaseStart : 0, reduced = this.reduced;
      const skyVisible = phase === 'gathering' || phase === 'finale';
      const poses = skyVisible ? this.players.map((_, i) => this.pose(i)) : [];
      this.drawFog(poses);
      ctx.globalCompositeOperation = 'source-over';
      ctx.globalAlpha = 1;
      ctx.clearRect(0, 0, W, H);
      // The sky turns over after the flash.
      const flip = phase === 'finale' && !reduced ? easeInOut((ft - F.flip) / F.flipLength) : 0;
      const flipFade = phase === 'finale' ? 1 - ease((ft - F.flip - (reduced ? 0 : 900)) / (reduced ? 900 : 1300)) : 1;
      this.canvas.style.transform = flip > 0 ? `perspective(${Math.round(H * 1.3)}px) translateY(${-flip * 14}%) rotateX(${flip * 82}deg)` : '';
      this.canvas.style.opacity = skyVisible ? String(flipFade) : '0';
      this.title.style.opacity = phase === 'finale' ? String(ease((ft - F.title) / 1000) * (1 - ease((ft - F.flash) / 400))) : '0';
      if (!skyVisible) {
        this.labels.forEach(l => { this.setLabel(l, 'hidden'); l.label.style.opacity = '0'; });
        this.drawFx(ft);
        return;
      }
      ctx.globalCompositeOperation = 'lighter';
      this.drawBackground(t, u, reduced);
      const pulses = new Array(this.players.length).fill(0);

      // Edges: light runs from the newcomer to every lit neighbour and stays as a thin line.
      const dissolve = phase === 'finale' ? 1 - ease((ft - F.morph) / 900) : 1;
      const traced = phase === 'finale' ? ease((ft - F.trace - F.traceLength) / 700) : 0;
      this.edges.forEach((e, index) => {
        if (e.start === undefined || t < e.start) return;
        const q = clamp01((t - e.start) / TIMING.edgeTravel), progress = reduced ? 1 : easeOut(q);
        const shimmer = reduced ? 1 : 1 + .14 * Math.sin(t / 1600 + index * 1.7);
        let alpha = (reduced ? q : 1) * .55 * shimmer * (e.extra ? dissolve : 1 - traced * .6);
        if (alpha <= .002) return;
        const pts = this.edgePath(e, poses, progress);
        this.stroke(pts, 8 * u, 'rgb(120,160,255)', alpha * .24);
        this.stroke(pts, 2.1 * u, 'rgb(214,230,255)', alpha);
        if (q < 1 && !reduced) {
          const head = pts[pts.length - 1];
          this.star(head.x, head.y, 2.2 * u, 26 * u, .9, 'white');
        }
        const after = t - e.start - TIMING.edgeTravel;
        if (after >= 0 && after < 600) pulses[e.to] = Math.max(pulses[e.to], 1 - after / 600);
      });

      // Echoes along the gathered branches.
      this.echoes = this.echoes.filter(echo => {
        const q = (t - echo.start) / echo.dur;
        if (q > 1.5) return false;
        if (q < 0 || phase !== 'gathering') return q < 0 && phase === 'gathering';
        const A = poses[echo.from], B = poses[echo.to];
        if (q <= 1) {
          const head = {x: mix(A.x, B.x, q), y: mix(A.y, B.y, q)}, tail = Math.max(0, q - .28);
          this.stroke([{x: mix(A.x, B.x, tail), y: mix(A.y, B.y, tail)}, head], 2.2 * u, 'rgb(225,236,255)', .5 * echo.strength);
          this.star(head.x, head.y, 1.6 * u, 16 * u, .85 * echo.strength * Math.sin(Math.PI * Math.min(1, q * 1.4 + .1)), 'white');
        } else pulses[echo.to] = Math.max(pulses[echo.to], (1.5 - q) * 2 * .6 * echo.strength);
        return true;
      });

      // Finale: light flows into the fork before folding.
      if (phase === 'finale' && !reduced && ft < 1800) {
        for (const e of this.edges) {
          if (e.extra) continue;
          for (const wave of [150, 700]) {
            const q = (ft - wave) / 800;
            if (q < 0 || q > 1) continue;
            const A = poses[e.b], B = poses[e.a];
            this.star(mix(A.x, B.x, easeInOut(q)), mix(A.y, B.y, easeInOut(q)), 1.5 * u, 14 * u, .8 * Math.sin(Math.PI * q), 'white');
          }
        }
      }

      this.drawStars(poses, pulses, ft);
      this.drawLabels(poses, ft);
      if (phase === 'finale') this.drawSign(ft);
      this.drawParticles();
      ctx.globalCompositeOperation = 'source-over';
      ctx.globalAlpha = 1;
      this.drawFx(ft);
    }

    drawBackground(t, u, reduced) {
      const ctx = this.ctx, W = this.width, H = this.height, level = this.skyLevel;
      const size = this.skySize / this.ratio;
      ctx.globalAlpha = level;
      ctx.save();
      ctx.translate(this.cx, this.cy);
      ctx.rotate(this.skyAngle);
      ctx.drawImage(this.skyCanvas, -size / 2, -size / 2, size, size);
      ctx.restore();
      const half = Math.hypot(W, H) / 2, s = t / 1000;
      for (const star of this.twinkles) {
        const a = star.a + this.skyAngle;
        const x = this.cx + Math.cos(a) * star.r * half, y = this.cy + Math.sin(a) * star.r * half;
        if (x < -40 || y < -40 || x > W + 40 || y > H + 40) continue;
        const tw = reduced ? 1 : .7 + .3 * Math.sin(s * star.f1 + star.p) * Math.sin(s * star.f2 + star.p * 2);
        const flare = reduced ? 0 : Math.max(0, Math.sin(Math.PI * clamp01((t - star.flareAt) / 1800)));
        let alpha = star.base * tw * level * (1 + 1.2 * flare), glow = star.size * 7 * u * (1 + 1.4 * flare);
        this.star(x, y, star.size * .9 * u, glow, alpha, star.tint, flare * 26 * u, flare * .5 * level);
        // A distant star sometimes swells and throws off a faint ring: never as bright as an arrival.
        const nova = t - star.novaAt;
        if (nova >= 0 && nova < 5200) {
          const grow = ease(nova / 1500) * (1 - ease((nova - 1700) / 3500));
          this.star(x, y, 2.4 * u * grow, 30 * u * grow, .75 * grow * Math.max(level, .5), 'ember', 34 * u * grow, .35 * grow);
          const ring = clamp01((nova - 500) / 2600);
          if (ring > 0 && ring < 1) {
            ctx.globalAlpha = .22 * (1 - ring) * (1 - ring);
            ctx.strokeStyle = 'rgb(255,196,150)'; ctx.lineWidth = Math.max(.6, 1.2 * u);
            ctx.beginPath(); ctx.arc(x, y, (6 + 80 * easeOut(ring)) * u, 0, TAU); ctx.stroke();
          }
        }
      }
      this.meteors = this.meteors.filter(m => {
        const age = t - m.born, q = age / m.life;
        if (q >= 1) return false;
        const travel = m.speed * age / 1000, hx = m.x + m.dx * travel, hy = m.y + m.dy * travel;
        const tail = m.length * Math.min(1, q * 3), alpha = Math.pow(Math.sin(Math.PI * q), .7) * .85 * Math.max(level, .45);
        const grad = ctx.createLinearGradient(hx - m.dx * tail, hy - m.dy * tail, hx, hy);
        grad.addColorStop(0, 'rgba(180,210,255,0)');
        grad.addColorStop(1, 'rgba(240,246,255,1)');
        ctx.globalAlpha = alpha; ctx.strokeStyle = grad; ctx.lineWidth = 1.6 * u; ctx.lineCap = 'round';
        ctx.beginPath(); ctx.moveTo(hx - m.dx * tail, hy - m.dy * tail); ctx.lineTo(hx, hy); ctx.stroke();
        this.star(hx, hy, 1.4 * u, 12 * u, alpha, 'white');
        return true;
      });
    }

    drawStars(poses, pulses, ft) {
      const ctx = this.ctx, t = this.time, u = this.unit, reduced = this.reduced, phase = this.phase;
      const unlit = this.players.filter(p => !this.lit.has(p.id));
      const lonely = phase === 'gathering' && unlit.length === 1 && !this.queue.length ? unlit[0].id : null;
      const forkBoost = phase === 'finale' && !reduced ? ease(ft / 1500) * (1 - ease((ft - F.morph) / 1500)) : 0;
      this.players.forEach((player, i) => {
        const p = this.geo.pts[i], pose = poses[i], mag = p.mag, d = pose.depth;
        const born = this.lit.get(player.id), age = born === undefined ? -1 : t - born;
        const tw = reduced ? 1 : .8 + .2 * Math.sin(t / 900 + p.tw) * Math.sin(t / 1370 + p.tw * 2);
        if (age < 0) {
          // Dormant: as dim as the background stars, only the darker sky gives them away.
          this.star(pose.x, pose.y, 1.5 * u * mag * d, 10 * u * mag * d, .5 * tw, 'blue');
          if (player.id === lonely && !reduced) {
            const beat = (t % 4800) / 1600;
            if (beat < 1) {
              ctx.globalAlpha = .16 * (1 - beat) * (1 - beat);
              ctx.strokeStyle = 'rgb(190,215,255)'; ctx.lineWidth = Math.max(.6, u);
              ctx.beginPath(); ctx.arc(pose.x, pose.y, (6 + 38 * easeOut(beat)) * u, 0, TAU); ctx.stroke();
            }
          }
          return;
        }
        if (reduced) {
          const on = ease(age / 600);
          this.star(pose.x, pose.y, mix(1.5, 3.4, on) * u * mag, mix(10, 36, on) * u * mag, mix(.5, 1, on), 'blue', 30 * u * on, .3 * on);
          return;
        }
        if (age < TIMING.charge) {
          // Light is pulled in from the surrounding sky: slowly at first, then faster and faster.
          const k = Math.pow(age / TIMING.charge, 3), fadeIn = ease(age / 250);
          this.star(pose.x, pose.y, (1.5 + 3.5 * k) * u * mag, (10 + 60 * k) * u * mag, .55 + .45 * k, 'blue', k * 90 * u, k * .6);
          for (const m of p.motes) {
            const r = m.r * (1 - k) * u, ang = m.a + 2.6 * k * m.sp;
            const kp = Math.max(0, k - .07), rp = m.r * (1 - kp) * u, angp = m.a + 2.6 * kp * m.sp;
            const x = pose.x + Math.cos(ang) * r, y = pose.y + Math.sin(ang) * r;
            const alpha = (.18 + .82 * k) * fadeIn;
            this.stroke([{x: pose.x + Math.cos(angp) * rp, y: pose.y + Math.sin(angp) * rp}, {x, y}], 1.1 * u, 'rgb(200,222,255)', alpha * .55);
            this.star(x, y, .9 * u * m.s, 6 * u * m.s, alpha, 'white');
          }
          const ring = (190 * (1 - k) + 8) * u, spin = k * 4;
          ctx.globalAlpha = (.06 + .32 * k) * fadeIn;
          ctx.strokeStyle = 'rgb(205,226,255)'; ctx.lineWidth = Math.max(.6, 1.1 * u);
          for (const start of [spin, spin + Math.PI]) { ctx.beginPath(); ctx.arc(pose.x, pose.y, ring, start, start + 1.7); ctx.stroke(); }
          return;
        }
        // Peak and settle: very bright and wide, then it shrinks, staying larger than before.
        const since = age - TIMING.charge, flash = 1 - easeOut(since / TIMING.settle);
        const breathe = 1 + .07 * Math.sin(t / 1300 + p.tw);
        const pulse = pulses[i], trace = phase === 'finale' ? ft - F.trace - p.frac * F.traceLength : -1;
        const traceFlare = trace >= 0 && trace < 900 ? 1 - trace / 900 : 0;
        const hold = phase === 'finale' ? ease((ft - F.trace - F.traceLength) / 1200) : 0;
        const boost = 1 + pulse * .5 + traceFlare * 1.4 + (i === 0 ? forkBoost * .9 : 0) + hold * .5;
        const gold = traceFlare > 0 || hold > 0;
        const tint = gold ? 'gold' : 'blue';
        this.star(pose.x, pose.y, mix(4, 8, flash) * u * mag * d * Math.min(boost, 1.6),
          mix(48 * breathe, 170, Math.pow(flash, 1.4)) * u * mag * d * boost, 1, tint,
          mix(50, 300, flash) * u * mag * (1 + traceFlare * .35 + pulse * .4) * (1 - hold * .45), mix(.38, 1, flash) + traceFlare * .25, gold);
        if (since < 1300) {
          for (const [delay, reach, strength] of [[0, 330, .55], [160, 470, .25]]) {
            const q = clamp01((since - delay) / 1100);
            if (q <= 0 || q >= 1) continue;
            ctx.globalAlpha = strength * (1 - q) * (1 - q);
            ctx.strokeStyle = 'rgb(205,228,255)'; ctx.lineWidth = Math.max(.6, (2.6 * (1 - q) + .5) * u);
            ctx.beginPath(); ctx.arc(pose.x, pose.y, (10 + reach * easeOut(q)) * u, 0, TAU); ctx.stroke();
          }
        }
        if (since < 2200) {
          // A soft wave of light rolls through the fog around the star.
          const q = since / 2200, r = (40 + 560 * easeOut(q)) * u, band = 70 * u;
          const grad = ctx.createRadialGradient(pose.x, pose.y, Math.max(0, r - band), pose.x, pose.y, r + band);
          grad.addColorStop(0, 'rgba(120,160,255,0)');
          grad.addColorStop(.5, `rgba(130,170,255,${.11 * (1 - q)})`);
          grad.addColorStop(1, 'rgba(120,160,255,0)');
          ctx.globalAlpha = 1; ctx.fillStyle = grad;
          ctx.fillRect(pose.x - r - band, pose.y - r - band, (r + band) * 2, (r + band) * 2);
        }
      });
    }

    setLabel(l, state) {
      if (l.state === state) return;
      l.label.classList.remove('is-instant');
      l.label.classList.toggle('is-shown', state === 'shown');
      l.label.classList.toggle('is-leaving', state === 'leaving');
      if (state === 'hidden') l.label.classList.remove('is-shown', 'is-leaving');
      l.state = state;
    }

    // The square with the silhouette sits at `anchor`; the name lies further along (ux, uy), so text never
    // covers the figure the label belongs to.
    placeLabel(i, anchor, opacity) {
      const l = this.labels[i], u = this.unit, half = 26 * u;
      l.label.style.opacity = String(opacity);
      l.label.style.transform = `translate(${anchor.x.toFixed(1)}px, ${anchor.y.toFixed(1)}px)`;
      const gap = 10 * u, hx = l.w / 2, hy = l.h / 2;
      const sx = Math.abs(anchor.ux) > .001 ? (half + gap + hx) / Math.abs(anchor.ux) : Infinity;
      const sy = Math.abs(anchor.uy) > .001 ? (half + gap + hy) / Math.abs(anchor.uy) : Infinity;
      const reach = Math.min(sx, sy);
      l.name.style.transform = `translate(${(anchor.ux * reach - hx).toFixed(1)}px, ${(anchor.uy * reach - hy).toFixed(1)}px)`;
    }

    // Labels of another intro: shown a moment after the arrival, drawn back into the scene when the finale
    // starts. Returns how visible the label is (0–1) so the intro can draw its own line to it.
    customLabel(i, anchor, ft) {
      const l = this.labels[i], born = this.lit.get(this.players[i].id);
      if (born === undefined) { this.setLabel(l, 'hidden'); l.label.style.opacity = '0'; return 0; }
      const age = this.time - born;
      let retract = 0;
      if (this.phase === 'finale') {
        const at = this.intro.leaveAt(i);
        retract = this.reduced ? ease((ft - (this.intro.partings ? at : 300)) / 500) : easeInOut((ft - at) / 750);
        this.setLabel(l, ft >= at ? 'leaving' : 'shown');
      } else if (age >= TIMING.labelPop) this.setLabel(l, 'shown');
      const shown = l.state === 'hidden' ? 0 : 1 - ease(retract * 1.15);
      this.placeLabel(i, anchor, shown);
      return shown * clamp01((age - TIMING.labelLine) / 400);
    }

    drawLabels(poses, ft) {
      const t = this.time, u = this.unit, phase = this.phase, half = 26 * u, reduced = this.reduced;
      this.players.forEach((player, i) => {
        const l = this.labels[i], born = this.lit.get(player.id);
        if (born === undefined) { this.setLabel(l, 'hidden'); l.label.style.opacity = '0'; return; }
        const age = t - born, star = poses[i], anchor = this.labelAnchor(i);
        let progress = reduced ? ease((age - TIMING.labelLine) / 400) : easeOut((age - TIMING.labelLine) / 380), retract = 0;
        if (phase === 'finale') {
          retract = reduced ? ease((ft - 300) / 500) : easeInOut((ft - 250 - i * 70) / 750);
          progress *= 1 - retract;
          this.setLabel(l, ft >= 250 + i * 70 ? 'leaving' : 'shown');
        } else if (age >= TIMING.labelPop) this.setLabel(l, 'shown');
        this.placeLabel(i, anchor, l.state === 'hidden' ? 0 : 1 - ease(retract * 1.15));
        if (progress <= 0 && retract <= 0) return;
        const dx = anchor.x - star.x, dy = anchor.y - star.y, len = Math.hypot(dx, dy) || 1, ux = dx / len, uy = dy / len;
        const start = {x: star.x + ux * 16 * u, y: star.y + uy * 16 * u};
        const stop = (half + 5 * u) / Math.max(Math.abs(ux), Math.abs(uy));
        const end = {x: anchor.x - ux * stop, y: anchor.y - uy * stop};
        const head = {x: mix(start.x, end.x, progress), y: mix(start.y, end.y, progress)};
        if (progress > 0) {
          this.stroke([start, head], Math.max(.7, 1 * u), 'rgb(200,220,255)', .2 * (phase === 'finale' ? 1 - retract * .5 : 1));
          if (progress >= 1) this.star(end.x, end.y, 1.6 * u, 7 * u, .7, 'white');
        }
        if (!reduced && ((phase === 'gathering' && progress > 0 && progress < 1) || (retract > 0 && retract < 1))) this.star(head.x, head.y, 1.8 * u, 16 * u, .9, 'white');
      });
    }

    drawSign(ft) {
      const u = this.unit, reduced = this.reduced;
      const q = reduced ? ease((ft - 3300) / 600) : clamp01((ft - F.trace) / F.traceLength);
      if (q <= 0) return;
      const intensity = 1 + .6 * ease((ft - F.trace - F.traceLength) / (F.flash - F.trace - F.traceLength));
      // Gold runs along every stroke from the end it reached first; on a ring two lights meet halfway.
      for (const piece of this.geo.trace) {
        const fromA = clamp01((q - piece.ta) / piece.tau), fromB = clamp01((q - piece.tb) / piece.tau);
        const spans = fromA + fromB >= 1 ? [[0, 1, 0]] : [[0, fromA, 1], [1 - fromB, 1, -1]];
        for (const [f0, f1, head] of spans) {
          if (f1 - f0 <= 1e-4) continue;
          const pts = [], steps = Math.max(1, Math.ceil(piece.steps * (f1 - f0)));
          for (let k = 0; k <= steps; k++) {
            const p = piece.curve.atS(mix(piece.s0, piece.s1, mix(f0, f1, k / steps)));
            pts.push({x: this.cx + p.x * u, y: this.cy + p.y * u});
          }
          this.stroke(pts, 16 * u, 'rgb(255,190,110)', .1 * intensity);
          this.stroke(pts, 6 * u, 'rgb(255,214,150)', .3 * intensity);
          this.stroke(pts, 2.4 * u, 'rgb(255,247,226)', .95);
          if (head && !reduced) {
            const tip = head > 0 ? pts[pts.length - 1] : pts[0];
            this.star(tip.x, tip.y, 4 * u, 46 * u, 1, 'gold', 60 * u, .7, true);
          }
        }
      }
      // The sign gathers light before the flash.
      const swell = ease((ft - 5900) / (F.flash - 5900));
      if (swell > 0) {
        const f = {x: this.cx + this.geo.focus.x * u, y: this.cy + this.geo.focus.y * u};
        this.star(f.x, f.y, 6 * u * swell, 260 * u * swell, .55 * swell, 'gold', 420 * u * swell, .55 * swell, true);
      }
    }

    drawParticles() {
      const t = this.time;
      this.particles = this.particles.filter(p => {
        const age = t - p.born, q = age / p.life;
        if (q >= 1) return false;
        const s = age / 1000;
        this.star(p.x + p.vx * s, p.y + p.vy * s, p.size * .25, p.size * 2, (1 - q) * .8, p.tint);
        return true;
      });
    }

    drawFog(poses) {
      const f = this.fogCtx, w = this.fogCanvas.width, h = this.fogCanvas.height, c = this.fogClock / 1000;
      const waiting = this.phase === 'tutorial' || this.phase === 'departing';
      // Another intro paints its own backdrop, a room with walls of its own covers the fog entirely.
      if (this.intro ? !this.room.hall || (!waiting && this.phase !== 'finale') : waiting && !this.room.hall) return;
      const level = this.fogLevel, hall = waiting || this.intro ? 1 : 0;
      f.globalCompositeOperation = 'source-over';
      f.globalAlpha = 1;
      f.fillStyle = hall ? '#05060d' : '#03050c';
      f.fillRect(0, 0, w, h);
      f.globalCompositeOperation = 'lighter';
      for (const b of this.fogBlobs) {
        const x = (b.x + Math.sin(c * b.sx + b.p) * .22) * w, y = (b.y + Math.cos(c * b.sy + b.p * 1.3) * .2) * h, r = b.r * h;
        f.globalAlpha = b.a * level;
        f.drawImage(this.sprites.soft[hall && b.tint === 'teal' ? 'ember' : b.tint], x - r, y - r, r * 2, r * 2);
      }
      // Two layers of wisps drift in different directions; a repeating pattern keeps the tiles seamless.
      for (const [name, scale, vx, vy, alpha] of [['noiseA', 1.15, .010, .004, .3], ['noiseB', 1.8, -.006, .007, .22]]) {
        const pattern = this.fogPatterns[name];
        if (!pattern) continue;
        const ts = h * scale, k = ts / 128, ox = ((c * vx * h) % ts + ts) % ts, oy = ((c * vy * h) % ts + ts) % ts;
        f.save();
        f.globalAlpha = alpha * level;
        f.translate(ox - ts, oy - ts);
        f.scale(k, k);
        f.fillStyle = pattern;
        f.fillRect(0, 0, (w + ts * 2) / k, (h + ts * 2) / k);
        f.restore();
      }
      // Every arrival lights up the fog around its star for a moment.
      const k = w / this.width;
      this.players.forEach((p, i) => {
        const born = this.lit.get(p.id);
        if (born === undefined || !poses[i]) return;
        const since = this.time - born - TIMING.charge * .8;
        if (since < 0 || since > 3200) return;
        const glow = Math.sin(Math.PI * Math.min(1, since / 3200 * 1.6 + .02)) * (1 - since / 3200), r = h * .55;
        f.globalAlpha = .55 * glow;
        f.drawImage(this.sprites.soft.blue, poses[i].x * k - r, poses[i].y * k - r, r * 2, r * 2);
      });
      if (hall) {
        f.globalAlpha = .28;
        f.drawImage(this.sprites.soft.ember, w * .5 - h * .9, -h * .7, h * 1.8, h * 1.4);
      }
    }

    drawFx(ft) {
      const ctx = this.fxCtx, W = this.width, H = this.height, u = this.unit, t = this.time, reduced = this.reduced;
      ctx.globalCompositeOperation = 'source-over';
      ctx.globalAlpha = 1;
      ctx.clearRect(0, 0, W, H);
      if (this.phase === 'finale') {
        const since = ft - F.flash;
        if (since >= 0 && since < 1900) {
          const a = since < 220 ? ease(since / 220) : 1 - easeOut((since - 220) / 1680);
          ctx.globalAlpha = a * (reduced ? .5 : .9);
          ctx.fillStyle = '#fff6e6';
          ctx.fillRect(0, 0, W, H);
          if (!reduced) {
            const r = (300 + 1400 * easeOut(since / 900)) * u;
            ctx.globalAlpha = a;
            ctx.globalCompositeOperation = 'lighter';
            const f = this.intro && this.intro.focus ? this.intro.focus() : {x: this.cx + this.geo.focus.x * u, y: this.cy + this.geo.focus.y * u};
            ctx.drawImage(this.sprites.glow.gold, f.x - r, f.y - r, r * 2, r * 2);
            ctx.globalCompositeOperation = 'source-over';
          }
        }
        // The lights of the sign fly down to their places in the waiting room.
        if (!reduced && ft >= F.lights) {
          ctx.globalCompositeOperation = 'lighter';
          this.players.forEach((_, i) => {
            const raw = (ft - F.lights - i * 90) / F.lightsLength, from = this.lightsFrom[i], to = this.room.anchors[i];
            if (raw < 0 || raw > 1.5) return;
            const ctrl = {x: mix(from.x, to.x, .5), y: Math.min(from.y, to.y) - 170 * u};
            const at = q => { const s = easeInOut(q), v = 1 - s; return {x: v * v * from.x + 2 * v * s * ctrl.x + s * s * to.x, y: v * v * from.y + 2 * v * s * ctrl.y + s * s * to.y}; };
            if (raw <= 1) {
              for (let j = 6; j >= 0; j--) {
                const p = at(Math.max(0, raw - j * .025));
                ctx.globalAlpha = (1 - j / 7) * .8;
                const r = (14 - j * 1.5) * u;
                ctx.drawImage(this.sprites.glow.gold, p.x - r, p.y - r, r * 2, r * 2);
              }
            } else {
              const fade = 1 - (raw - 1) / .5, r = 60 * u * fade;
              ctx.globalAlpha = fade * .8;
              ctx.drawImage(this.sprites.glow.blue, to.x - r, to.y - r, r * 2, r * 2);
            }
          });
          ctx.globalCompositeOperation = 'source-over';
        }
      }
      if ((this.phase === 'tutorial' || this.phase === 'departing' || (this.phase === 'finale' && ft > F.banners)) && !reduced && this.room.drawFx) {
        this.room.drawFx(ctx, this.phase === 'finale' ? ease((ft - F.banners) / 1500) : 1);
        ctx.globalCompositeOperation = 'source-over';
      }
    }

    destroy() {
      this.destroyed = true;
      cancelAnimationFrame(this.raf);
      this.resizeObserver.disconnect();
      this.dropUnlock();
      if (this.voice) { clearInterval(this.voice.musicTimer); this.voice.ctx.close(); }
      if (this.intro && this.intro.destroy) this.intro.destroy();
      if (this.room.destroy) this.room.destroy();
      this.root.replaceChildren();
      delete this.root.dataset.phase;
      delete this.root.dataset.intro;
      delete this.root.dataset.room;
      this.root.classList.remove('ritual-scene', 'ritual-reduced');
    }
  }

  // ---- The first room: banners ---------------------------------------------------------------------
  // A room is {root, nodes, anchors, hall, layout(), render(), arrive(), land(), show()}: `anchors` are the
  // places the lights of the finale fly to, `nodes[i].name` is the element with the player's name.
  class BannerRoom {
    constructor(scene) {
      this.scene = scene;
      this.hall = true;        // the fog of the conductor is this room's backdrop
      this.root = element('section', 'ritual-banners', scene.root);
      this.root.setAttribute('aria-label', 'Подготовка участников');
      this.root.hidden = true;
      this.anchors = [];
      const rand = rng(7919 + scene.players.length);
      this.dust = Array.from({length: 54}, () => ({x: gauss(rand) * .16, y: rand(), s: .4 + rand(), v: .006 + rand() * .012, p: rand() * TAU}));
      this.nodes = scene.players.map(p => this.build(p));
    }

    build(p) {
      const scene = this.scene, banner = element('article', 'ritual-banner', this.root);
      const finial = element('div', 'ritual-banner-finial', banner);
      element('div', 'ritual-banner-rod', banner);
      const cloth = element('div', 'ritual-banner-cloth', banner);
      const avatar = element('span', 'ritual-avatar', cloth);
      element('i', 'ritual-avatar-head', avatar);
      element('i', 'ritual-avatar-body', avatar);
      const name = element('h2', 'ritual-banner-name', cloth, p.name);
      const step = element('p', 'ritual-banner-step', cloth, p.step);
      const progress = element('div', 'ritual-banner-progress', cloth);
      progress.setAttribute('aria-hidden', 'true');
      if (scene.options.segments > 0) progress.classList.add('is-fine');
      const segments = Array.from({length: scene.segments}, () => element('i', '', progress));
      // The current tutorial step as a glowing sign under the progress bar.
      const icon = element('div', 'ritual-banner-icon', cloth);
      icon.setAttribute('aria-hidden', 'true');
      const emblem = element('div', 'ritual-banner-emblem', cloth);
      emblem.innerHTML = Signs.emblem(scene.sign);
      element('div', 'ritual-banner-roll', cloth);
      // Настроение знамени: «в бою» — красная мерцающая рамка, на добыче — сыплются монеты, у костра — тёплый свет.
      element('div', 'ritual-banner-mood', cloth).setAttribute('aria-hidden', 'true');
      return {banner, finial, cloth, name, step, icon, segments, progress: 0, landed: false};
    }

    layout() {
      const scene = this.scene, n = scene.players.length, u = scene.unit, gap = 46 * u;
      const width = Math.min(200 * u, (Math.min(scene.width, 1600 * u) * .92 - gap * (n - 1)) / n);
      const left = (scene.width - (width * n + gap * (n - 1))) / 2, top = scene.cy - 300 * u;
      this.clothFull = 520 * u;
      if (this.root.style.setProperty) this.root.style.setProperty('--bw', `${width}px`);
      this.anchors = this.nodes.map((node, i) => {
        node.banner.style.left = `${left + i * (width + gap)}px`;
        node.banner.style.top = `${top}px`;
        node.banner.style.width = `${width}px`;
        this.size(node);
        return {x: left + i * (width + gap) + width / 2, y: top};
      });
    }

    size(node) {
      const share = node.ready ? 1 : .58 + .24 * node.progress;
      node.cloth.style.height = `${Math.round(this.clothFull * share)}px`;
    }

    render(i, node, player, iconChanged) {
      node.step.textContent = node.caption;
      node.banner.dataset.mood = node.mood;
      if (iconChanged) node.icon.innerHTML = node.iconName ? `<svg viewBox="0 0 64 64">${STEP_SVG[node.iconName]}</svg>` : '';
      node.segments.forEach((seg, s) => { seg.className = s < node.done ? 'is-done' : s === node.done ? 'is-current' : ''; });
      node.banner.classList.toggle('is-ready', node.ready);
      if (this.clothFull) this.size(node);
    }

    arrive(fromFinale) {
      this.nodes.forEach((_, i) => this.land(i));
      this.root.classList.toggle('is-arriving', fromFinale);
    }

    land(i) {
      this.nodes[i].landed = true;
      this.nodes[i].finial.classList.add('is-lit');
    }

    show() {
      this.root.hidden = false;
      this.root.classList.add('is-arriving');
    }

    // Dust drifting in the light above the banners.
    drawFx(ctx, fade) {
      const scene = this.scene, t = scene.time, u = scene.unit;
      ctx.globalCompositeOperation = 'lighter';
      for (const d of this.dust) {
        const y = ((d.y - t / 1000 * d.v) % 1 + 1) % 1, x = scene.cx + (d.x + Math.sin(t / 3000 + d.p) * .02) * scene.width;
        const r = d.s * 3 * u, a = Math.sin(Math.PI * y) * (.35 + .25 * Math.sin(t / 900 + d.p)) * fade;
        ctx.globalAlpha = Math.max(0, a);
        ctx.drawImage(scene.sprites.glow.warm, x - r, y * scene.height - r, r * 2, r * 2);
      }
    }
  }

  // ---- What every other intro starts from -----------------------------------------------------------
  // A canvas of its own in the intro layer, the clock of the arrivals, names in two columns beside the
  // picture and the campaign sign traced in gold at the same pace as in the constellation.
  class IntroBase {
    constructor(scene) {
      this.scene = scene;
      this.sprites = scene.sprites;
      if (!this.sprites.mist) this.sprites.mist = mistSprite([150, 172, 224], 31);
      this.canvas = element('canvas', '', scene.introLayer);
      this.ctx = this.canvas.getContext('2d');
      this.signLead = 0;       // ms from an arrival to the first beat of the player's part of the sign (set by the intro)
      this.signCues = [];
      this.partings = false;   // true: in the finale the names leave one by one and gild the sign (see `parting`)
    }

    resize() {
      const s = this.scene;
      this.canvas.width = Math.round(s.width * s.ratio);
      this.canvas.height = Math.round(s.height * s.ratio);
      this.ctx.setTransform(s.ratio, 0, 0, s.ratio, 0, 0);
      this.layout();
    }

    layout() {}
    arrive() {}
    instant() {}
    startFinale() {}

    // Milliseconds since player i arrived; negative while the place is still empty.
    age(i) {
      const born = this.scene.lit.get(this.scene.players[i].id);
      return born === undefined ? -1 : this.scene.time - born;
    }

    // The campaign sign is kept back until the whole party is here: an arrival brings the player's own light,
    // and the parts of the sign are laid on near the end — when the last player has come in to the end, one
    // after another in the order the players came, in the seconds before the finale. When that begins, on the
    // scene clock; Infinity while someone is still missing (a finale started without them shows the sign whole).
    revealAt() {
      const s = this.scene;
      if (s.lit.size < s.players.length) return s.phase === 'gathering' ? Infinity : -1e5;
      return Math.max(...s.lit.values()) + TIMING.signHold;
    }

    // 0 → 1 over `ms` from the reveal: for what hints at the whole sign (an old drawing, faded ink).
    revealed(ms) {
      const at = this.revealAt();
      return at === Infinity ? 0 : clamp01((this.scene.time - at) / ms);
    }

    // When player i's part of the sign begins, on the scene clock: the part is drawn just as it would be after
    // the arrival, only from the reveal on, `signLead` ms being the first beat of it.
    signStart(i) {
      const s = this.scene, born = s.lit.get(s.players[i].id), at = this.revealAt();
      if (born === undefined || at === Infinity) return Infinity;
      const order = s.players.filter((p, j) => { const b = s.lit.get(p.id); return b < born || (b === born && j < i); }).length;
      return Math.max(born, at + order * TIMING.signStagger - this.signLead);
    }

    // Like age(i), but on the clock of player i's part of the sign; negative while it waits.
    signAge(i) {
      const start = this.signStart(i);
      return start === Infinity ? -1 : this.scene.time - start;
    }

    // A sound of player i's part of the sign, `offset` ms after the arrival on the sign's clock; it is cued
    // as soon as the reveal is known (the last arrival cues the sounds of everyone's parts).
    signCue(i, offset, fn) {
      this.signCues.push({i, offset, fn});
      if (this.revealAt() === Infinity) return;
      for (const c of this.signCues.splice(0)) this.scene.cue(this.signStart(c.i) + c.offset, c.fn, true);
    }

    // When the name of player i leaves, ms from the start of the finale.
    leaveAt(i) {
      const n = this.scene.players.length;
      return this.partings ? PART.from + (n > 1 ? PART.span * i / (n - 1) : 0) : 250 + i * 70;
    }

    // Where the parting of player i stands: `left` 0–1 the name is drawn back into the player's place, `fly` 0–1 the
    // spark is on its way to the sign, `land` ms since it got there (negative — not yet), `gold` 0–1 the part is gilded.
    parting(i, ft) {
      if (this.scene.phase !== 'finale') return {left: 0, fly: 0, land: -1, gold: 0};
      const since = ft - this.leaveAt(i), land = since - PART.sink - PART.fly;
      return {left: ease(since / PART.sink), fly: clamp01((since - PART.sink) / PART.fly), land, gold: ease((land + 80) / 750)};
    }

    // The spark of a parting between two points in pixels, at `q` 0–1 of its way: an arc, the player's colour turns to
    // gold. `tint` is {glow, soft, hot, line}; `lift` is how far the arc rises over the straight way, in scene units.
    spark(a, b, q, tint, lift = 70) {
      if (q <= 0 || q >= 1 || this.scene.reduced) return;
      const u = this.scene.unit, sp = this.sprites, at = k => { const e = easeInOut(k), bow = Math.sin(Math.PI * e) * lift * u; return {x: mix(a.x, b.x, e), y: mix(a.y, b.y, e) - bow}; }, head = at(q), from = Math.max(0, q - .3), fade = Math.min(1, q * 8);
      this.ctx.globalCompositeOperation = 'lighter';
      for (let k = 0; k < 16; k++) {
        const m = (k + 1) / 16, run = [at(mix(from, q, k / 16)), at(mix(from, q, m))];
        this.line(run, 8 * u * m, tint.line, .14 * m * fade); this.line(run, 1.6 * u, tint.hot, .8 * m * m * fade);
      }
      this.glow(tint.soft, head.x, head.y, 70 * u, .5 * fade * (1 - q)); this.glow(sp.soft.gold, head.x, head.y, 70 * u, .5 * fade * q);
      this.glow(tint.glow, head.x, head.y, 20 * u, fade * (1 - q)); this.glow(sp.glow.gold, head.x, head.y, 20 * u, fade * q); this.glow(sp.core, head.x, head.y, 4.6 * u, fade);
    }

    // Scene units around the centre of the frame → pixels.
    px(x, y) {
      const s = this.scene;
      return {x: s.cx + x * s.unit, y: s.cy + y * s.unit};
    }

    // An offscreen canvas of the size of the frame, for the parts of the picture that rarely change.
    sheet() {
      const s = this.scene, c = canvas(Math.round(s.width * s.ratio), Math.round(s.height * s.ratio)), ctx = c.getContext('2d');
      ctx.setTransform(s.ratio, 0, 0, s.ratio, 0, 0);
      return {canvas: c, ctx};
    }

    glow(sprite, x, y, r, alpha, ctx = this.ctx) {
      if (alpha <= 0 || r <= .2) return;
      ctx.globalAlpha = Math.min(1, alpha);
      ctx.drawImage(sprite, x - r, y - r, r * 2, r * 2);
    }

    line(points, width, color, alpha, ctx = this.ctx) {
      if (points.length < 2 || alpha <= 0) return;
      ctx.globalAlpha = Math.min(1, alpha);
      ctx.strokeStyle = color;
      ctx.lineWidth = width;
      ctx.lineCap = 'round'; ctx.lineJoin = 'round';
      ctx.beginPath();
      ctx.moveTo(points[0].x, points[0].y);
      for (let i = 1; i < points.length; i++) ctx.lineTo(points[i].x, points[i].y);
      ctx.stroke();
    }

    shape(points, ctx = this.ctx) {
      ctx.beginPath();
      ctx.moveTo(points[0].x, points[0].y);
      for (let i = 1; i < points.length; i++) ctx.lineTo(points[i].x, points[i].y);
      ctx.closePath();
    }

    // Places for the names in two columns: the left and the right half of the picture, top to bottom.
    // `points` are the players' places in the picture (scene units); returns anchors in scene units.
    columns(points, x, top, bottom) {
      const n = points.length, order = points.map((_, i) => i).sort((a, b) => points[a].x - points[b].x || a - b);
      const out = new Array(n);
      for (const [side, list] of [[-1, order.slice(0, Math.floor(n / 2))], [1, order.slice(Math.floor(n / 2))]]) {
        list.sort((a, b) => points[a].y - points[b].y || a - b);
        list.forEach((i, k) => { out[i] = {x: side * x, y: mix(top, bottom, (k + .5) / list.length), ux: side, uy: 0}; });
      }
      return out;
    }

    // Banks of mist that drift across the picture, in on one side and out on the other. Every bank is
    // {x, y, w, h, v, a, p}: where it starts, its half-sizes, units per second, strength, phase.
    banks(list, level = 1, sprite = this.sprites.mist) {
      const s = this.scene, u = s.unit, X = s.width / 2 / u, t = s.reduced ? 0 : s.time / 1000, ctx = this.ctx;
      for (const b of list) {
        const span = (X + b.w) * 2, x = (((b.x + t * b.v) % span) + span) % span - X - b.w, y = b.y + Math.sin(t * .23 + b.p) * b.h * .12;
        const a = b.a * level * (.78 + .22 * Math.sin(t * .37 + b.p * 2));
        if (a <= .003) continue;
        ctx.globalAlpha = Math.min(1, a);
        ctx.drawImage(sprite, s.cx + (x - b.w) * u, s.cy + (y - b.h) * u, b.w * 2 * u, b.h * 2 * u);
      }
      ctx.globalAlpha = 1;
    }

    // An open fire: three tongues one inside another. `k` is its size in pixels per unit, `gold` (0–1) — how
    // far it has turned to the gold of the finale.
    flame(x, y, k, power, sway, gold = 0) {
      const ctx = this.ctx, h = 54 * k * power, w = 12.5 * k * (.7 + .3 * power);
      ctx.globalAlpha = 1;
      for (const [f, color] of [[1, gold > .5 ? 'rgba(255,176,64,.86)' : 'rgba(255,92,24,.86)'], [.68, 'rgba(255,180,60,.92)'], [.38, 'rgba(255,246,210,.97)']]) {
        const hh = h * f, ww = w * f, tip = x + sway * f;
        ctx.fillStyle = color;
        ctx.beginPath();
        ctx.moveTo(x - ww, y);
        ctx.bezierCurveTo(x - ww * 1.3, y - hh * .45, tip - ww * .25, y - hh * .7, tip, y - hh);
        ctx.bezierCurveTo(tip + ww * .25, y - hh * .7, x + ww * 1.3, y - hh * .45, x + ww, y);
        ctx.quadraticCurveTo(x, y + ww * .7, x - ww, y);
        ctx.fill();
      }
    }

    // The name of player i at `anchor` (pixels, with the direction the name lies in) and a thin line that
    // runs from the player's place in the picture to the name.
    label(i, anchor, target, ft) {
      const s = this.scene, u = s.unit, shown = s.customLabel(i, anchor, ft);
      if (shown <= 0) return;
      const dx = anchor.x - target.x, dy = anchor.y - target.y, len = Math.hypot(dx, dy) || 1, ux = dx / len, uy = dy / len;
      const stop = (26 * u + 5 * u) / Math.max(Math.abs(ux), Math.abs(uy));
      const start = {x: target.x + ux * 14 * u, y: target.y + uy * 14 * u}, end = {x: anchor.x - ux * stop, y: anchor.y - uy * stop};
      const head = {x: mix(start.x, end.x, shown), y: mix(start.y, end.y, shown)};
      this.ctx.globalCompositeOperation = 'lighter';
      this.line([start, head], Math.max(.7, u), 'rgb(214,226,255)', .26);
      if (shown < 1 && !s.reduced) this.glow(this.sprites.glow.white, head.x, head.y, 14 * u, .8);
      this.ctx.globalCompositeOperation = 'source-over';
    }

    // The campaign sign drawn in gold along its strokes, from the root outwards. `place` turns a point of
    // the sign into pixels, `k` is the scale of the sign in this picture. On a light ground (`solid`) the
    // gold is metal first and light second: a dark edge, a gold body, a thin glint. Returns how far it has run.
    goldSign(ft, place, k = 1, solid = false) {
      const s = this.scene, u = s.unit * k, reduced = s.reduced, ctx = this.ctx;
      const q = reduced ? ease((ft - 3300) / 600) : clamp01((ft - F.trace) / F.traceLength);
      if (q <= 0) return 0;
      const intensity = 1 + .6 * ease((ft - F.trace - F.traceLength) / (F.flash - F.trace - F.traceLength));
      ctx.globalCompositeOperation = 'lighter';
      for (const piece of s.geo.trace) {
        const fromA = clamp01((q - piece.ta) / piece.tau), fromB = clamp01((q - piece.tb) / piece.tau);
        const spans = fromA + fromB >= 1 ? [[0, 1, 0]] : [[0, fromA, 1], [1 - fromB, 1, -1]];
        for (const [f0, f1, head] of spans) {
          if (f1 - f0 <= 1e-4) continue;
          const pts = [], steps = Math.max(1, Math.ceil(piece.steps * (f1 - f0)));
          for (let n = 0; n <= steps; n++) pts.push(place(piece.curve.atS(mix(piece.s0, piece.s1, mix(f0, f1, n / steps)))));
          if (solid) {
            ctx.globalCompositeOperation = 'source-over';
            this.line(pts, 9 * u, 'rgb(78,44,10)', .88);
            this.line(pts, 5.8 * u, 'rgb(230,166,48)', 1);
            ctx.globalCompositeOperation = 'lighter';
            this.line(pts, 14 * u, 'rgb(255,190,110)', .12 * intensity);
            this.line(pts, 1.7 * u, 'rgb(255,247,226)', .9);
          } else {
            this.line(pts, 16 * u, 'rgb(255,190,110)', .1 * intensity);
            this.line(pts, 6 * u, 'rgb(255,214,150)', .3 * intensity);
            this.line(pts, 2.4 * u, 'rgb(255,247,226)', .95);
          }
          if (head && !reduced) {
            const tip = head > 0 ? pts[pts.length - 1] : pts[0];
            this.glow(this.sprites.glow.gold, tip.x, tip.y, 46 * u, 1);
            this.glow(this.sprites.spikeGold, tip.x, tip.y, 60 * u, .7);
            this.glow(this.sprites.core, tip.x, tip.y, 4 * u, 1);
          }
        }
      }
      // The sign gathers light before the flash.
      const swell = ease((ft - 5900) / (F.flash - 5900));
      if (swell > 0) {
        const f = place(s.geo.focus);
        this.glow(this.sprites.glow.gold, f.x, f.y, 260 * u * swell, .55 * swell);
        this.glow(this.sprites.spikeGold, f.x, f.y, 420 * u * swell, .55 * swell);
      }
      ctx.globalCompositeOperation = 'source-over';
      return q;
    }

    // How strongly the star of player i flares as the gold reaches it (0–1), and how gold it stays after.
    goldAt(i, ft) {
      const since = ft - F.trace - this.scene.geo.pts[i].frac * F.traceLength;
      return {flare: since >= 0 && since < 900 ? 1 - since / 900 : 0, hold: ease((ft - F.trace - F.traceLength) / 1200)};
    }

    destroy() {}
  }

  // ---- What every other room starts from ------------------------------------------------------------
  // A picture of its own on a canvas, painted every frame, and over it the words: the name of every player,
  // what they are doing and the sign of that activity. The conductor reports facts (`render`, `land`, `show`,
  // `phase`); the room shows them eased: `level(i)`, `readiness(i)`, `mood(i, name)`, `lit(i)`.
  class RoomBase {
    constructor(scene, id) {
      this.scene = scene;
      this.sprites = scene.sprites;
      this.hall = false;       // the room paints its own walls: the fog of the conductor stays out
      this.root = element('section', `ritual-room ritual-room-${id}`, scene.root);
      this.root.setAttribute('aria-label', 'Подготовка участников');
      this.root.hidden = true;
      this.canvas = element('canvas', 'ritual-room-canvas', this.root);
      this.canvas.setAttribute('aria-hidden', 'true');
      this.ctx = this.canvas.getContext('2d');
      this.anchors = [];
      this.shownAt = -1e9;     // when the room came up after the finale, on the clock of the scene
      this.leftAt = null;      // when the party started to leave
      this.nodes = scene.players.map((p, i) => this.build(p, i));
    }

    build(p) {
      const card = element('article', 'ritual-seat', this.root);
      const name = element('h2', 'ritual-seat-name', card, p.name);
      const step = element('p', 'ritual-seat-step', card, p.step);
      const icon = element('div', 'ritual-seat-icon', this.root);
      icon.setAttribute('aria-hidden', 'true');
      return {card, name, step, icon, progress: 0, landed: false, landedAt: -1e9, from: 0, to: 0, at: -1e9, readyAt: null, moodName: '', moodPrev: '', moodAt: -1e9};
    }

    layout() {
      const s = this.scene;
      this.canvas.width = Math.round(s.width * s.ratio);
      this.canvas.height = Math.round(s.height * s.ratio);
      this.ctx.setTransform(s.ratio, 0, 0, s.ratio, 0, 0);
      this.arrange();
    }

    arrange() {}
    paint() {}

    // An element over the picture: centred on x, its top at y, `width` wide (pixels).
    put(el, x, y, width) {
      el.style.left = `${x - width / 2}px`;
      el.style.top = `${y}px`;
      el.style.width = `${width}px`;
    }

    render(i, node, player, iconChanged) {
      const t = this.root.hidden ? -1e9 : this.scene.time;      // what happened behind the intro needs no show
      node.step.textContent = node.caption;
      for (const el of [node.card, node.icon]) { el.dataset.mood = node.mood; el.classList.toggle('is-ready', node.ready); }
      if (iconChanged) node.icon.innerHTML = node.iconName ? `<svg viewBox="0 0 64 64">${STEP_SVG[node.iconName]}</svg>` : '';
      if (node.done !== node.to) { node.from = this.level(i); node.to = node.done; node.at = t; }
      if (node.ready && node.readyAt === null) node.readyAt = t;
      if (node.mood !== node.moodName) { node.moodPrev = node.moodName; node.moodName = node.mood; node.moodAt = t; }
    }

    // The divisions of the tutorial the place shows as done (0…segments), a moment behind the fact.
    level(i) {
      const n = this.nodes[i], q = (this.scene.time - n.at) / (this.scene.reduced ? 300 : 1000);
      return q >= 1 ? n.to : mix(n.from, n.to, easeInOut(clamp01(q)));
    }

    // 0–1: how far the place has turned into a ready one.
    readiness(i) {
      const n = this.nodes[i];
      return n.readyAt === null ? 0 : ease((this.scene.time - n.readyAt) / (this.scene.reduced ? 300 : 1500));
    }

    // 0–1: how strongly the place shows the mood `name` («fight», «loot», «rest»).
    mood(i, name) {
      const n = this.nodes[i], q = ease((this.scene.time - n.moodAt) / (this.scene.reduced ? 300 : 800));
      return name === n.moodName ? q : name === n.moodPrev ? 1 - q : 0;
    }

    // Milliseconds since the light of player i landed (huge when it was there from the start), and 0–1 for it.
    landedFor(i) { return this.nodes[i].landed ? this.scene.time - this.nodes[i].landedAt : -1; }
    lit(i) { return ease(this.landedFor(i) / (this.scene.reduced ? 300 : 900)); }
    // Milliseconds since the party started to leave; negative while it waits.
    leaving() { return this.leftAt === null ? -1 : this.scene.time - this.leftAt; }

    // The campaign sign as polylines around (x, y); `size` is its width.
    signPaths(x, y, size) {
      const k = size / 472;
      return this.scene.geo.trace.map(piece => {
        const pts = [];
        for (let n = 0; n <= piece.steps; n++) { const p = piece.curve.atS(mix(piece.s0, piece.s1, n / piece.steps)); pts.push({x: x + p.x * k, y: y + (p.y + 2) * k}); }
        return pts;
      });
    }

    arrive(fromFinale) {
      this.nodes.forEach((_, i) => this.land(i));
      if (!fromFinale) { this.shownAt = -1e9; this.nodes.forEach(node => { node.landedAt = -1e9; }); }
      this.root.classList.toggle('is-arriving', fromFinale);
    }

    land(i) {
      const node = this.nodes[i];
      if (node.landed) return;
      node.landed = true;
      node.landedAt = this.scene.time;
      node.card.classList.add('is-landed');
      node.icon.classList.add('is-landed');
    }

    show() {
      this.root.hidden = false;
      this.root.classList.add('is-arriving');
      this.shownAt = this.scene.time;
    }

    phase(phase) {
      if (phase === 'departing') this.leftAt = this.scene.time;
    }

    draw() {
      const ctx = this.ctx;
      ctx.globalCompositeOperation = 'source-over';
      ctx.globalAlpha = 1;
      this.paint(ctx, this.scene.time);
      ctx.globalCompositeOperation = 'source-over';
      ctx.globalAlpha = 1;
    }
  }
  for (const tool of ['px', 'sheet', 'glow', 'line', 'shape']) RoomBase.prototype[tool] = IntroBase.prototype[tool];

  // ---- Registry ------------------------------------------------------------------------------------
  // An intro is {name, label, create(scene)}; `create` returns {resize(), arrive(i, t), instant(i),
  // startFinale(t), step(dt), draw(ft), lights(), destroy()}. The constellation is built into the conductor.
  // A room is {name, create(scene)}; `create` returns {root, nodes, anchors, hall, layout(), render(), arrive(),
  // land(), show()} and, if it needs them, {draw(), drawFx(), phase(), destroy()}. The banners are built in.
  INTROS.stars = {name: 'Созвездие', label: 'Созвездие участников', create: null};
  ROOMS.banners = {name: 'Знамёна', create: scene => new BannerRoom(scene)};
  RitualScene.registerIntro = (id, def) => { INTROS[id] = def; };
  RitualScene.registerRoom = (id, def) => { ROOMS[id] = def; };
  RitualScene.intros = () => Object.keys(INTROS).map(id => ({id, name: INTROS[id].name}));
  RitualScene.rooms = () => Object.keys(ROOMS).map(id => ({id, name: ROOMS[id].name}));
  // What the other scenes are made of: the same light, noise, easing and icons as the constellation.
  RitualScene.kit = {
    TAU, HUES, TINTS, STEP_SVG, clamp01, ease, easeInOut, easeOut, mix, rng, gauss, element, canvas,
    glowSprite, softSprite, coreSprite, spikeSprite, noiseSprite, mistSprite, beamSprite, noiseField, relief, inflate, beat, blaze, Signs, IntroBase, RoomBase
  };
  RitualScene.beats = {...F};
  RitualScene.timing = {...TIMING};
  RitualScene.signs = Signs;
  // Имена созвездий первого знака по числу участников (для лаборатории).
  RitualScene.skies = Object.fromEntries([3, 4, 5, 6, 7, 8].map(n => [n, Signs.layout(Signs.DEFAULT, n).name]));
  // Фигура сбора для свитков-приглашений: звёзды (уже повёрнутые, как в начале сбора) и рёбра между ними.
  RitualScene.figure = (count, sign) => Signs.figure(count, sign);
  window.RitualScene = RitualScene;
})();
