/* Заставки и комнаты ожидания ритуала сбора из рисунков SceneKit: общая часть. Рисунок (art) знает только свою картину в кадре 1600 × 900,
   всё остальное — здесь: места и огни игроков, части знака кампании, золото финала, полёт имён, подписи.
     RitualPaint.intro(id, {name, label, art})      — регистрация заставки; art(n, scene) возвращает рисунок на n игроков:
       sign   {x, y, k}          где горит знак и какого он размера (у самого знака поле ±236)
       spots  [{x, y, side}]     место каждого игрока в картине; side — с какой стороны от него имя (−1 слева, 1 справа)
       names  [{x, y, side}]     где стоит имя; нет — у самого места
       litAt  мс                 когда после прихода вспыхивает огонь игрока; lead — мс от своего часа до первой линии знака
       title  y                  высота названия кампании в финале
       back(c)                   неподвижная часть, рисуется один раз
       live(c, t, st)            под знаком, каждый кадр; front(c, t, st) — поверх знака
       target(i, st)             где сейчас огонь игрока, если он ходит; shift(st) — насколько сдвинут знак
       arrive(cue, i, sound), whole(cue), finale(cue)      звуки: cue(мс, v => …)
   st: {n, t, ft, finale, reduced, ages, times, on, flash, left, gold, all, hue(i), beat(a, b)} — см. state(). */
(function () {
  'use strict';
  const Scene = window.RitualScene, Geo = window.RitualGeo, K = window.SceneKit;
  if (!Scene || !Geo || !K) return;
  const kit = Scene.kit, {HUES, clamp01, ease, easeInOut, mix} = kit, T = Scene.timing, F = Scene.beats;
  const W = 1600, H = 900, DRAW = 1300;

  // Имена двумя столбцами: левая половина мест — слева, правая — справа, сверху вниз по высоте места.
  function columns(spots, dx = 612, top = 170, bottom = 690) {
    const n = spots.length, order = spots.map((_, i) => i).sort((a, b) => spots[a].x - spots[b].x || a - b), out = new Array(n);
    for (const [side, list] of [[-1, order.slice(0, Math.ceil(n / 2))], [1, order.slice(Math.ceil(n / 2))]]) {
      list.sort((a, b) => spots[a].y - spots[b].y || a - b);
      list.forEach((i, k) => { out[i] = {x: 800 + side * dx, y: mix(top, bottom, (k + .5) / list.length), side}; });
    }
    return out;
  }

  // Кадр картины 1600 × 900, общий для заставок и комнат. Экран 16:9 — рисуем прямо на нём; у́же или шире — на своём холсте,
  // а поля продолжают его крайние цвета.
  const frame = {
    fit(n) {
      const s = this.scene, art = this.art, u = s.unit, exact = Math.abs(s.width - W * u) < 3 && Math.abs(s.height - H * u) < 3, w = Math.round(W * u * s.ratio), h = Math.round(H * u * s.ratio);
      const canvas = (w, h) => Object.assign(document.createElement('canvas'), {width: w, height: h});
      this.board = exact ? null : canvas(w, h); this.mask = null; this.blur = exact ? null : canvas(40, 22);
      if (!exact) {
        const m = this.mask = canvas(w, h), c = m.getContext('2d'), wide = s.width > W * u + 2;
        const g = wide ? c.createLinearGradient(0, 0, w, 0) : c.createLinearGradient(0, 0, 0, h);
        g.addColorStop(0, 'rgba(0,0,0,0)'); g.addColorStop(.09, '#000'); g.addColorStop(.91, '#000'); g.addColorStop(1, 'rgba(0,0,0,0)'); c.fillStyle = g; c.fillRect(0, 0, w, h);
      }
      const sheet = this.back = canvas(w, h), c = sheet.getContext('2d');
      c.setTransform(w / W, 0, 0, h / H, 0, 0); art.back(c, n); K.vig(c, art.vig === undefined ? .5 : art.vig); K.grain(c);
    },
    reset(c) { c.globalAlpha = 1; c.globalCompositeOperation = 'source-over'; },
    picture(st) {
      const s = this.scene, ctx = this.ctx, art = this.art, u = s.unit, w = s.width, h = s.height, c = this.board ? this.board.getContext('2d') : ctx, k = u * s.ratio;
      c.save(); this.reset(c); c.setTransform(k, 0, 0, k, 0, 0); c.drawImage(this.back, 0, 0, W, H); art.live(c, st.t, st); c.restore();
      if (!this.board) return;
      this.reset(ctx); const dim = this.blur, d = dim.getContext('2d'), wide = w > W * u + 2, rim = Math.max(0, wide ? (w - W * u) / 2 : (h - H * u) / 2) + (wide ? W : H) * u * .1;
      d.imageSmoothingQuality = ctx.imageSmoothingQuality = 'high'; d.drawImage(this.board, 0, 0, 40, 22); ctx.fillStyle = '#03030a'; ctx.fillRect(0, 0, w, h);
      for (const end of [0, 1]) if (wide) ctx.drawImage(dim, end * 39, 1, 1, 20, end * (w - rim), 0, rim, h); else ctx.drawImage(dim, 1, end * 21, 38, 1, 0, end * (h - rim), w, rim);
      if (!wide) for (const end of [0, 1]) { const g = ctx.createLinearGradient(0, end * h, 0, end ? h - rim : rim); g.addColorStop(0, 'rgba(3,3,10,.6)'); g.addColorStop(1, 'rgba(3,3,10,0)'); ctx.fillStyle = g; ctx.fillRect(0, end * (h - rim), w, rim); }
      this.lay(c);
    },
    // Картина со своего холста — на экран, края тают в полях.
    lay(c) {
      const u = this.scene.unit, o = this.px(-800, -450);
      c.save(); c.setTransform(1, 0, 0, 1, 0, 0); c.globalAlpha = 1; c.globalCompositeOperation = 'destination-in'; c.drawImage(this.mask, 0, 0); c.restore();
      this.ctx.drawImage(this.board, o.x, o.y, W * u, H * u);
    },
    // То, что рисунок кладёт поверх всего.
    over(st) {
      const s = this.scene, ctx = this.ctx, art = this.art, u = s.unit, k = u * s.ratio; if (!art.front) return;
      if (this.board) { const c = this.board.getContext('2d'); c.save(); this.reset(c); c.setTransform(1, 0, 0, 1, 0, 0); c.clearRect(0, 0, this.board.width, this.board.height); c.setTransform(k, 0, 0, k, 0, 0); art.front(c, st.t, st); c.restore(); this.reset(ctx); this.lay(c); return; }
      const o = this.px(-800, -450); ctx.save(); this.reset(ctx); ctx.translate(o.x, o.y); ctx.scale(u, u); art.front(ctx, st.t, st); ctx.restore();
    }
  };

  class PaintIntro extends kit.IntroBase {
    constructor(scene, art) {
      super(scene);
      const s = scene;
      this.art = art; this.partings = true; this.signLead = art.lead || 0; this.off = {x: 0, y: 0};
      this.onSign = p => ({x: art.sign.x + p.x * art.sign.k, y: art.sign.y + (p.y + 2) * art.sign.k});
      this.stars = s.geo.pts.map(p => this.onSign({x: p.sx, y: p.sy}));
      this.inked = Geo.fragments(s.geo, this.onSign, 5);
      this.tint = s.players.map((_, i) => { const c = HUES[i % HUES.length], rgb = m => `rgb(${c.map(v => Math.round(mix(v, 255, m))).join(',')})`; return {c, glow: kit.glowSprite(c), soft: kit.softSprite(c), line: rgb(.2), hot: rgb(.72)}; });
      this.spots = art.spots; this.names = art.names || art.spots;
      if (art.begin) art.begin(this);
    }

    at(p) { return this.px(p.x - 800, p.y - 450); }
    place(p) { return this.at(this.onSign(p)); }
    moved(p) { const q = this.at(p), u = this.scene.unit; return {x: q.x + this.off.x * u, y: q.y + this.off.y * u}; }
    focus() { return this.moved(this.onSign(this.scene.geo.focus)); }
    lights() { return this.stars.map(p => this.moved(p)); }

    layout() {
      const s = this.scene, art = this.art, u = s.unit;
      this.starsPx = this.stars.map(p => this.at(p));
      this.runs = this.inked.map((list, i) => list.map(run => { const pts = run.map(p => this.at(p)); return {pts, from: Geo.nearest(pts, this.starsPx[i].x, this.starsPx[i].y)}; }));
      this.anchors = this.names.map(p => ({...this.at(p), ux: p.side || 1, uy: 0}));
      s.title.style.top = `calc(50% + var(--ru) * ${(art.title || 822) - 450}px)`;
      s.title.style.textShadow = '0 0 calc(var(--ru) * 6px) rgba(6,6,18,.95), 0 0 calc(var(--ru) * 20px) rgba(6,6,18,.9)';
      this.fit(s.players.length);
    }

    // Что происходит сейчас — всё, что нужно рисунку.
    state(ft) {
      const s = this.scene, art = this.art, n = s.players.length, reduced = s.reduced, finale = s.phase === 'finale', litAt = art.litAt || 900;
      const ages = s.players.map((_, i) => this.age(i)), times = s.players.map((_, i) => this.signAge(i)), away = s.players.map((_, i) => this.parting(i, ft));
      const on = ages.map(a => a < 0 ? 0 : reduced ? ease((a - 500) / 800) : ease((a - litAt) / 220));
      const flash = ages.map(a => reduced || a < litAt ? 0 : Math.pow(1 - clamp01((a - litAt) / T.settle), 2));
      return {n, t: reduced ? 0 : s.time / 1000, ms: s.time, ft, finale, reduced, ages, times, away, on, flash, left: away.map(a => a.left), gold: away.reduce((m, a) => m + a.gold, 0) / n,
        all: ease(Math.max(...times) / 1200), litAt, hue: i => HUES[i % HUES.length], beat: (a, b) => finale ? ease((ft - a) / (b - a)) : 0};
    }

    draw(ft) {
      const s = this.scene, ctx = this.ctx, art = this.art, u = s.unit, st = this.state(ft);
      this.off = art.shift ? art.shift(st) : {x: 0, y: 0};
      this.picture(st);
      ctx.save(); ctx.translate(this.off.x * u, this.off.y * u);
      st.times.forEach((v, i) => { if (v > this.signLead) this.drawPart(i, v - this.signLead, st); });
      if (st.finale) this.goldSign(ft, p => this.place(p), art.sign.k);
      ctx.restore();
      this.over(st);
      const spot = i => this.at(art.target ? art.target(i, st) : this.spots[i]);
      for (let i = 0; i < st.n; i++) this.spark(spot(i), this.moved(this.stars[i]), st.away[i].fly, this.tint[i], 50);
      for (let i = 0; i < st.n; i++) this.label(i, this.anchors[i], spot(i), ft);
      this.reset(ctx);
    }

    // Часть знака: загорается от звезды игрока в обе стороны его цветом, в финале золотеет.
    drawPart(i, time, st) {
      const s = this.scene, u = s.unit, sp = this.sprites, tint = this.tint[i], reduced = s.reduced, away = st.away[i], q = reduced ? 1 : easeInOut(time / DRAW), on = reduced ? ease(time / 800) : ease(time / 300);
      const g = st.finale ? this.goldAt(i, st.ft) : {flare: 0}, star = this.starsPx[i], level = on * (reduced ? .95 : .9 + .1 * Math.sin(s.time / 1100 + i * 2)), flare = Math.max(g.flare, away.land >= 0 ? .8 * Math.pow(1 - clamp01(away.land / 1100), 2) : 0);
      this.ctx.globalCompositeOperation = 'lighter';
      const part = this.runs[i].map(r => { const last = r.pts.length - 1, a = Math.round(mix(r.from, 0, q)), b = Math.round(mix(r.from, last, q)); return {pts: r.pts.slice(a, b + 1), ends: q < 1 ? [a > 0 ? r.pts[a] : null, b < last ? r.pts[b] : null] : []}; });
      for (const [share, wide, near, body, hot] of [[1 - away.gold, tint.soft, tint.glow, tint.line, tint.hot], [away.gold, sp.soft.gold, sp.glow.gold, 'rgb(255,184,88)', 'rgb(255,240,206)']]) {
        const k = level * share; if (k < .01) continue;
        for (const r of part) {
          for (let j = 0; j < r.pts.length; j += 2) { this.glow(near, r.pts[j].x, r.pts[j].y, 20 * u, .1 * k); if (j % 4 === 0) this.glow(wide, r.pts[j].x, r.pts[j].y, 54 * u, .035 * k); }
          this.line(r.pts, 6.4 * u, body, .6 * k); this.line(r.pts, 2.6 * u, hot, .95 * k);
          for (const e of r.ends) if (e) { this.glow(near, e.x, e.y, 26 * u, k); this.glow(sp.core, e.x, e.y, 3.4 * u, k); }
        }
        this.glow(wide, star.x, star.y, 90 * u, .34 * k); this.glow(near, star.x, star.y, 20 * u, .8 * k); this.glow(sp.core, star.x, star.y, 3 * u, k);
      }
      if (flare > 0) { this.glow(sp.glow.gold, star.x, star.y, (60 + 110 * flare) * u, flare); if (!reduced) this.glow(sp.spikeGold, star.x, star.y, (70 + 140 * flare) * u, flare * .8); }
    }

    // ---- Звуки: рисунок называет миг и что звучит -------------------------------------------------------------
    arrive(i, t) {
      const s = this.scene, art = this.art;
      if (art.arrive) art.arrive((ms, fn, soft = true) => s.cue(t + ms, () => s.play(fn), soft), i);
      s.cue(t + (art.litAt || 900), () => s.play(v => { v.duckMusic(); (art.lit || (() => { v.boom(.02, .07); }))(v, i); v.tlink(i, .75, .1); }));
      this.signCue(i, this.signLead, () => s.play(v => v.ping(440 * Math.pow(1.122, [0, 2, 4, 7, 9][i % 5]), v.ctx.currentTime, .028, 2, 1)));
      if (art.whole && i === s.players.length - 1) art.whole((ms, fn) => this.signCue(i, ms - i * T.signStagger, () => s.play(fn)));      // все пришли: дверь, глаза, храм…
    }
    startFinale(t) { const s = this.scene, art = this.art; if (art.finale) art.finale((ms, fn) => s.cue(t + ms, () => s.play(fn), true)); }
    destroy() { const t = this.scene.title.style; t.top = ''; t.textShadow = ''; }
  }

  Object.assign(PaintIntro.prototype, frame);

  /* Комнаты ожидания из рисунков: RitualPaint.room(id, {name, art}); art(n, scene) возвращает рисунок:
       seats  [{x, y, w}]     подпись каждого: середина, верх и ширина; anchor(i) — куда прилетает его огонёк
       icon(i, st)            {x, y} — где сейчас значок занятия; iconSize — его размер
       back(c), live(c, t, st), front(c, t, st)      как у заставок
     st: {n, t, ms, reduced, hue(i), lit(i), level(i) 0…1, since(i) и gain(i) — мс с прилёта огонька и с последнего шага (−1 — давно),
          ready(i), readyFor(i), mood(i, имя), left — мс с начала ухода (−1 — ждём), away(a, b) 0…1, sign(c, x, y, size, a)}. */
  class PaintRoom extends kit.RoomBase {
    constructor(scene, id, art) { super(scene, id); this.art = art; }
    at(p) { return this.px(p.x - 800, p.y - 450); }

    arrange() {
      const art = this.art, u = this.scene.unit, size = (art.iconSize || 34) * u;
      this.fit(this.nodes.length); this.mark = null;
      this.anchors = this.nodes.map((_, i) => this.at(art.anchor(i)));
      this.nodes.forEach((node, i) => { const p = this.at(art.seats[i]); this.put(node.card, p.x, p.y, art.seats[i].w * u); const o = this.at({x: 0, y: 0}); this.put(node.icon, o.x, o.y - size / 2, size); node.where = ''; });
    }

    // Знак кампании вокруг начала координат, шириной 100: чертится один раз.
    signMark() {
      if (!this.mark) { this.mark = new Path2D(); for (const pts of this.signPaths(0, 0, 100)) pts.forEach((p, k) => k ? this.mark.lineTo(p.x, p.y) : this.mark.moveTo(p.x, p.y)); }
      return this.mark;
    }

    state(t) {
      const s = this.scene, reduced = s.reduced, left = this.leaving(), node = i => this.nodes[i], ago = v => reduced || v < 0 || v > 6000 ? -1 : v;
      return {n: this.nodes.length, t: reduced ? 0 : t / 1000, ms: t, reduced, left, hue: i => HUES[i % HUES.length], lit: i => this.lit(i), level: i => this.level(i) / s.segments,
        since: i => ago(this.landedFor(i)), gain: i => node(i).to > node(i).from ? ago(t - node(i).at) : -1, ready: i => this.readiness(i), readyFor: i => node(i).readyAt === null ? -1 : t - node(i).readyAt,
        mood: (i, name) => this.mood(i, name) * (1 - this.readiness(i)), away: (a, b) => left < 0 ? 0 : ease((left - a) / (b - a)),
        sign: (c, x, y, size, a = 1, col = [255, 214, 140]) => {
          if (a <= .01) return; const mark = this.signMark(), q = size / 100;
          K.glow(c, x, y, size * .95, col, .4 * a); c.save(); c.globalCompositeOperation = 'lighter'; c.translate(x, y); c.scale(q, q); c.lineCap = c.lineJoin = 'round';
          c.strokeStyle = K.rgba(col, .45 * a); c.lineWidth = Math.max(9, 4 / q); c.stroke(mark); c.strokeStyle = `rgba(255,246,222,${a})`; c.lineWidth = Math.max(3.6, 1.8 / q); c.stroke(mark); c.restore();
        }};
    }

    paint(ctx, t) {
      const st = this.state(t), u = this.scene.unit;
      this.picture(st); this.over(st); this.reset(ctx);
      this.nodes.forEach((node, i) => { const p = this.art.icon(i, st), where = `translate(${Math.round(p.x * u * 2) / 2}px,${Math.round(p.y * u * 2) / 2}px)`; if (where !== node.where) { node.where = where; node.icon.style.transform = where; } });
    }
  }
  Object.assign(PaintRoom.prototype, frame);

  window.RitualPaint = {
    W, H, F, T, columns, PaintIntro,
    intro(id, {name, label, art}) { Scene.registerIntro(id, {name, label, create: scene => new PaintIntro(scene, art(scene.players.length, scene))}); },
    room(id, {name, art}) { Scene.registerRoom(id, {name, create: scene => new PaintRoom(scene, id, art(scene.players.length, scene))}); }
  };
})();
