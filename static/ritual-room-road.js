/* Room «Дорога отряда»: a hand-drawn map on a table by candlelight. A road winds from a village to a camp
   under the campaign banner; every division of the tutorial is a milestone on it. Each player is a wax
   seal of their colour with their initial: it lands in the village with the light of the finale and walks
   the road as the player learns. Beside the map lie the names: the seal, the name, what the player does.
   The stretch the whole party has walked turns gold; ready seals gather at the camp and feed its fire. */
(function () {
  'use strict';
  const Scene = window.RitualScene, kit = Scene.kit;
  const {TAU, HUES, clamp01, ease, easeOut, mix, rng} = kit;
  const MAP = {x0: -545, x1: 545, y0: -345, y1: 262};
  const ROAD = [[-440, 165], [-345, 105], [-245, 160], [-130, 118], [-58, 20], [-148, -78], [-62, -176], [68, -150], [150, -44], [258, 28], [366, -30], [398, -148], [440, -228]];
  const FIRE = {x: 474, y: -270}, POLE = {x: 418, y: -262}, BRIDGE = .8;
  const INK = '58,40,22', R = 17, OY = 14;      // the map lies a little below the middle: the sign of the conductor hangs above it
  const CANDLE = {x: 522, y: 354};
  const rgb = (c, k = 1) => `rgb(${c.map(v => Math.round(Math.max(0, Math.min(255, v * k)))).join(',')})`;

  // A smooth line through the points (Catmull–Rom), `steps` pieces between neighbours.
  function smooth(pts, steps = 14) {
    const out = [], at = i => pts[Math.max(0, Math.min(pts.length - 1, i))];
    for (let i = 0; i < pts.length - 1; i++) {
      const a = at(i - 1), b = at(i), c = at(i + 1), d = at(i + 2);
      for (let s = 0; s < steps; s++) {
        const t = s / steps, t2 = t * t, t3 = t2 * t;
        out.push({
          x: .5 * (2 * b[0] + (c[0] - a[0]) * t + (2 * a[0] - 5 * b[0] + 4 * c[0] - d[0]) * t2 + (3 * b[0] - a[0] - 3 * c[0] + d[0]) * t3),
          y: .5 * (2 * b[1] + (c[1] - a[1]) * t + (2 * a[1] - 5 * b[1] + 4 * c[1] - d[1]) * t2 + (3 * b[1] - a[1] - 3 * c[1] + d[1]) * t3)
        });
      }
    }
    out.push({x: pts[pts.length - 1][0], y: pts[pts.length - 1][1]});
    return out;
  }
  function measure(line) {
    const len = [0];
    for (let i = 1; i < line.length; i++) len.push(len[i - 1] + Math.hypot(line[i].x - line[i - 1].x, line[i].y - line[i - 1].y));
    return len;
  }
  // The point of the line at share f of its length and the direction of the line there.
  function along(line, len, f) {
    const s = clamp01(f) * len[len.length - 1];
    let i = 1;
    while (i < len.length - 1 && len[i] < s) i++;
    const a = line[i - 1], b = line[i], q = (s - len[i - 1]) / (len[i] - len[i - 1] || 1), d = Math.hypot(b.x - a.x, b.y - a.y) || 1;
    return {x: mix(a.x, b.x, q), y: mix(a.y, b.y, q), tx: (b.x - a.x) / d, ty: (b.y - a.y) / d};
  }
  // The stretch of the line between shares f0 and f1.
  function stretch(line, len, f0, f1) {
    const out = [along(line, len, f0)], s0 = f0 * len[len.length - 1], s1 = f1 * len[len.length - 1];
    for (let i = 1; i < line.length - 1; i++) if (len[i] > s0 && len[i] < s1) out.push(line[i]);
    out.push(along(line, len, f1));
    return out;
  }

  class RoadRoom extends kit.RoomBase {
    constructor(scene) {
      super(scene, 'road');
      const rand = rng(2203 + scene.players.length);
      this.road = smooth(ROAD);
      this.len = measure(this.road);
      this.tint = scene.players.map((_, i) => kit.glowSprite(HUES[i % HUES.length]));
      this.motes = Array.from({length: 22}, () => ({x: (rand() * 2 - 1) * 760, y: (rand() * 2 - 1) * 420, p: rand() * TAU, s: .6 + rand()}));
      this.lastT = null;
    }

    arrange() {
      const s = this.scene, n = s.players.length, u = s.unit, left = Math.ceil(n / 2);
      this.back = this.paintBack();
      // The names: two columns beside the map, a seal at the outer end of every line.
      this.legend = s.players.map((_, i) => {
        const side = i < left ? -1 : 1, m = side < 0 ? left : n - left, k = side < 0 ? i : i - left;
        return {side, x: side * 770, y: (k - (m - 1) / 2) * 140 - 34};
      });
      this.nodes.forEach((node, i) => {
        const l = this.legend[i], card = this.px(l.side * 649, l.y - 27), icon = this.px(l.side * 730, l.y + 4);
        node.card.classList.toggle('is-right', l.side > 0);
        this.put(node.card, card.x, card.y, 186 * u);
        this.put(node.icon, icon.x, icon.y, 24 * u);
        node.side = node.fore = undefined;
      });
      const spots = this.formation(s.players.map(() => 0), true);
      this.anchors = spots.map(spot => { const p = this.spot(0, spot); return this.px(p.x, p.y + OY); });
    }

    // Where every seal stands across the road: seals that share a milestone go side by side, in two ranks if many.
    formation(levels, all = false) {
      const order = levels.map((_, i) => i).filter(i => all || this.nodes[i].landed).sort((a, b) => levels[a] - levels[b] || a - b), out = levels.map(() => null);
      for (let from = 0; from < order.length;) {
        let to = from + 1;
        while (to < order.length && levels[order[to]] - levels[order[to - 1]] < .45) to++;
        const group = order.slice(from, to).sort((a, b) => a - b), c = group.length, cols = c <= 4 ? c : Math.ceil(c / 2);
        group.forEach((i, k) => {
          const row = Math.floor(k / cols), inRow = row === 0 ? cols : c - cols;
          out[i] = {side: (k % cols - (inRow - 1) / 2) * 30, fore: c <= 4 ? 0 : row ? -17 : 17};
        });
        from = to;
      }
      return out;
    }

    spot(level, place) {
      const p = along(this.road, this.len, level / this.scene.segments);
      return {x: p.x - p.ty * place.side + p.tx * place.fore, y: p.y + p.tx * place.side + p.ty * place.fore};
    }

    // ---- Painted once -------------------------------------------------------------------------------
    paintBack() {
      const s = this.scene, u = s.unit, sheet = this.sheet(), ctx = sheet.ctx, rand = rng(6151), k = u * s.ratio;
      const X = s.width / 2 / u + 2, Y = s.height / 2 / u + 2, road = this.road, len = this.len, N = s.segments;
      ctx.save();
      ctx.translate(s.cx, s.cy); ctx.scale(u, u);
      ctx.lineJoin = 'round'; ctx.lineCap = 'round';
      // The table: long dark boards.
      ctx.fillStyle = '#120b06'; ctx.fillRect(-X, -Y, X * 2, Y * 2);
      for (let y = -Y - rand() * 60; y < Y;) {
        const h = 84 + rand() * 52, tone = 30 + rand() * 12, board = ctx.createLinearGradient(0, y, 0, y + h);
        board.addColorStop(0, rgb([tone * 1.2, tone * .78, tone * .46])); board.addColorStop(1, rgb([tone * .94, tone * .6, tone * .34]));
        ctx.fillStyle = board; ctx.fillRect(-X, y, X * 2, h - 2.4);
        ctx.strokeStyle = 'rgba(0,0,0,.2)'; ctx.lineWidth = .9;
        for (let j = 0; j < 9; j++) {
          const gy = y + 5 + rand() * (h - 12), gx = -X + rand() * X * 2, w = 120 + rand() * 360;
          ctx.beginPath(); ctx.moveTo(gx, gy); ctx.quadraticCurveTo(gx + w / 2, gy + (rand() - .5) * 8, gx + w, gy + (rand() - .5) * 4); ctx.stroke();
        }
        y += h;
      }
      // Things of the one who keeps the map, seen from above: an inkwell and a quill, a stick of sealing wax,
      // a candle in a brass dish, a few coins and a die.
      const shadowed = draw => { ctx.save(); ctx.shadowColor = 'rgba(0,0,0,.62)'; ctx.shadowBlur = 12 * k; ctx.shadowOffsetX = 4 * k; ctx.shadowOffsetY = 6 * k; draw(); ctx.restore(); };
      const disc = (x, y, r, stops) => { const g = ctx.createRadialGradient(x - r * .3, y - r * .3, r * .1, x, y, r); stops.forEach(([at, c]) => g.addColorStop(at, c)); ctx.fillStyle = g; ctx.beginPath(); ctx.arc(x, y, r, 0, TAU); ctx.fill(); };
      shadowed(() => disc(-566, 352, 27, [[0, '#56616c'], [.7, '#1c2228'], [1, '#0a0d10']]));
      ctx.fillStyle = '#04060a'; ctx.beginPath(); ctx.arc(-566, 352, 13.5, 0, TAU); ctx.fill();
      ctx.strokeStyle = 'rgba(190,210,230,.4)'; ctx.lineWidth = 1.6; ctx.beginPath(); ctx.arc(-566, 352, 16, Math.PI * 1.05, Math.PI * 1.7); ctx.stroke();
      ctx.fillStyle = 'rgba(120,150,190,.3)'; ctx.beginPath(); ctx.ellipse(-570, 348, 5, 2.4, -.6, 0, TAU); ctx.fill();
      const q0 = {x: -520, y: 398}, q1 = {x: -366, y: 320}, qd = Math.hypot(q1.x - q0.x, q1.y - q0.y), qx = (q1.x - q0.x) / qd, qy = (q1.y - q0.y) / qd;
      const vane = side => Array.from({length: 17}, (_, j) => { const f = .22 + .78 * j / 16, w = Math.sin(Math.PI * Math.pow(j / 16, .62)) * (side > 0 ? 16 : 11) * side; return {x: q0.x + qx * qd * f - qy * w, y: q0.y + qy * qd * f + qx * w}; });
      shadowed(() => { ctx.fillStyle = '#d6cfba'; this.shape([...vane(1), ...vane(-1).reverse()], ctx); ctx.fill(); });
      ctx.strokeStyle = 'rgba(86,78,60,.5)'; ctx.lineWidth = .8; ctx.beginPath();
      for (const side of [1, -1]) vane(side).forEach((a, j) => { const f = .22 + .78 * j / 16 - .06; ctx.moveTo(q0.x + qx * qd * f, q0.y + qy * qd * f); ctx.lineTo(a.x, a.y); });
      ctx.stroke();
      this.line([q0, q1], 2.4, '#f1ead6', 1, ctx); this.line([q0, {x: q0.x + qx * 11, y: q0.y + qy * 11}], 2.6, '#21160c', 1, ctx);
      shadowed(() => this.line([{x: -712, y: 396}, {x: -630, y: 372}], 16, 'rgb(142,30,28)', 1, ctx));
      this.line([{x: -710, y: 391}, {x: -634, y: 369}], 3.4, 'rgb(236,120,104)', .5, ctx);
      ctx.globalAlpha = 1;
      disc(-622, 370, 10, [[0, '#c04038'], [1, '#6c1614']]);
      shadowed(() => disc(CANDLE.x, CANDLE.y, 38, [[0, '#e2bd62'], [.62, '#a67a2a'], [1, '#553a10']]));
      disc(CANDLE.x, CANDLE.y, 29, [[0, '#8a6420'], [1, '#3c2808']]);
      ctx.strokeStyle = 'rgba(255,232,170,.5)'; ctx.lineWidth = 1.3; ctx.beginPath(); ctx.arc(CANDLE.x, CANDLE.y, 36.5, Math.PI * 1.02, Math.PI * 1.62); ctx.stroke();
      disc(CANDLE.x, CANDLE.y, 15, [[0, '#fff6dc'], [.7, '#e6d6ae'], [1, '#b49e72']]);
      ctx.fillStyle = '#e9dcb8'; ctx.beginPath(); ctx.ellipse(CANDLE.x + 13, CANDLE.y + 9, 8, 5, .6, 0, TAU); ctx.fill();
      ctx.fillStyle = '#24160a'; ctx.beginPath(); ctx.arc(CANDLE.x, CANDLE.y, 2, 0, TAU); ctx.fill();
      for (const [x, y] of [[388, 378], [412, 360], [370, 352]]) {
        shadowed(() => disc(x, y, 11.5, [[0, '#ffe08a'], [.6, '#d9a53a'], [1, '#7c5612']]));
        ctx.strokeStyle = 'rgba(96,62,10,.6)'; ctx.lineWidth = 1.1; ctx.beginPath(); ctx.arc(x, y, 7.6, 0, TAU); ctx.stroke();
        ctx.strokeStyle = 'rgba(255,246,206,.6)'; ctx.lineWidth = 1; ctx.beginPath(); ctx.arc(x, y, 10.4, Math.PI * 1.05, Math.PI * 1.6); ctx.stroke();
      }
      ctx.save();
      ctx.translate(446, 396); ctx.rotate(.32);
      shadowed(() => { ctx.fillStyle = '#eadfc4'; ctx.beginPath(); ctx.moveTo(-9, -12); ctx.lineTo(9, -12); ctx.quadraticCurveTo(12, -12, 12, -9); ctx.lineTo(12, 9); ctx.quadraticCurveTo(12, 12, 9, 12); ctx.lineTo(-9, 12); ctx.quadraticCurveTo(-12, 12, -12, 9); ctx.lineTo(-12, -9); ctx.quadraticCurveTo(-12, -12, -9, -12); ctx.fill(); });
      ctx.fillStyle = '#2a1c10';
      for (const [x, y] of [[-6, -6], [6, -6], [0, 0], [-6, 6], [6, 6]]) { ctx.beginPath(); ctx.arc(x, y, 2, 0, TAU); ctx.fill(); }
      ctx.restore();
      // The parchment: a deckled edge, a shadow on the boards.
      ctx.translate(0, OY);
      const edge = [], step = 24;
      const walk = (x0, y0, x1, y1) => { const m = Math.round(Math.hypot(x1 - x0, y1 - y0) / step); for (let j = 0; j < m; j++) edge.push({x: mix(x0, x1, j / m) + (rand() - .5) * 5, y: mix(y0, y1, j / m) + (rand() - .5) * 5}); };
      walk(MAP.x0 + 8, MAP.y0, MAP.x1 - 8, MAP.y0); walk(MAP.x1, MAP.y0 + 8, MAP.x1, MAP.y1 - 8); walk(MAP.x1 - 8, MAP.y1, MAP.x0 + 8, MAP.y1); walk(MAP.x0, MAP.y1 - 8, MAP.x0, MAP.y0 + 8);
      const paper = ctx.createRadialGradient(-60, -70, 60, 0, 0, 720);
      paper.addColorStop(0, '#dcc898'); paper.addColorStop(.6, '#cdb680'); paper.addColorStop(1, '#ab9060');
      ctx.save();
      ctx.shadowColor = 'rgba(0,0,0,.7)'; ctx.shadowBlur = 34 * k; ctx.shadowOffsetY = 12 * k; ctx.shadowOffsetX = 5 * k;
      ctx.fillStyle = paper; this.shape(edge, ctx); ctx.fill();
      ctx.restore();
      ctx.save();
      this.shape(edge, ctx); ctx.clip();
      for (let j = 0; j < 46; j++) {       // age: blotches, fibres, the rings of a cup
        const x = mix(MAP.x0, MAP.x1, rand()), y = mix(MAP.y0, MAP.y1, rand()), r = 30 + rand() * 110, spot = ctx.createRadialGradient(x, y, 0, x, y, r);
        const c = rand() < .7 ? '120,86,36' : '255,244,214';
        spot.addColorStop(0, `rgba(${c},${(.05 + rand() * .07).toFixed(3)})`); spot.addColorStop(1, `rgba(${c},0)`);
        ctx.fillStyle = spot; ctx.fillRect(x - r, y - r, r * 2, r * 2);
      }
      ctx.strokeStyle = 'rgba(96,70,30,.1)'; ctx.lineWidth = .8;
      ctx.beginPath();
      for (let j = 0; j < 620; j++) { const x = mix(MAP.x0, MAP.x1, rand()), y = mix(MAP.y0, MAP.y1, rand()), a = rand() * TAU, l = 3 + rand() * 9; ctx.moveTo(x, y); ctx.lineTo(x + Math.cos(a) * l, y + Math.sin(a) * l); }
      ctx.stroke();
      for (const [x, y, r] of [[-70, 206, 38], [334, -292, 30]]) {
        ctx.strokeStyle = 'rgba(110,74,28,.13)'; ctx.lineWidth = 4.5; ctx.beginPath(); ctx.arc(x, y, r, .4, TAU - .5); ctx.stroke();
        ctx.strokeStyle = 'rgba(110,74,28,.07)'; ctx.lineWidth = 1.4; ctx.beginPath(); ctx.arc(x + 3, y + 2, r - 5, 0, TAU); ctx.stroke();
      }
      for (const [x0, y0, x1, y1] of [[-182, MAP.y0, -182, MAP.y1], [182, MAP.y0, 182, MAP.y1], [MAP.x0, -44, MAP.x1, -44]]) {      // folds
        ctx.strokeStyle = 'rgba(70,48,18,.16)'; ctx.lineWidth = 1.6; ctx.beginPath(); ctx.moveTo(x0, y0); ctx.lineTo(x1, y1); ctx.stroke();
        ctx.strokeStyle = 'rgba(255,246,220,.2)'; ctx.lineWidth = 1.3; ctx.beginPath(); ctx.moveTo(x0 + 2, y0 + 2); ctx.lineTo(x1 + 2, y1 + 2); ctx.stroke();
      }
      for (const [w, a] of [[46, .08], [24, .1], [9, .14]]) { ctx.strokeStyle = `rgba(86,56,20,${a})`; ctx.lineWidth = w; this.shape(edge, ctx); ctx.stroke(); }
      ctx.restore();
      const ink = (a = .82) => `rgba(${INK},${a})`;
      ctx.strokeStyle = ink(.6); ctx.lineWidth = 2.2; ctx.strokeRect(MAP.x0 + 20, MAP.y0 + 20, MAP.x1 - MAP.x0 - 40, MAP.y1 - MAP.y0 - 40);
      ctx.lineWidth = .9; ctx.strokeRect(MAP.x0 + 26, MAP.y0 + 26, MAP.x1 - MAP.x0 - 52, MAP.y1 - MAP.y0 - 52);

      // The land, in ink with a little colour: a river and its bridge, mountains, woods, a lake, a ruin.
      const bridge = along(road, len, BRIDGE);
      const river = smooth([[bridge.x - 66, MAP.y0 - 6], [bridge.x - 78, bridge.y - 250], [bridge.x - 22, bridge.y - 140], [bridge.x, bridge.y], [bridge.x - 28, bridge.y + 84], [bridge.x + 34, bridge.y + 168], [bridge.x + 4, MAP.y1 + 6]], 12);
      ctx.save(); this.shape(edge, ctx); ctx.clip();
      this.line(river, 15, 'rgb(96,140,150)', .34, ctx);
      ctx.globalAlpha = 1;
      for (const off of [-8, 8]) {
        ctx.strokeStyle = ink(.7); ctx.lineWidth = 1.5; ctx.beginPath();
        river.forEach((p, j) => { const q = river[Math.min(river.length - 1, j + 1)], o = river[Math.max(0, j - 1)], d = Math.hypot(q.x - o.x, q.y - o.y) || 1, x = p.x - (q.y - o.y) / d * off, y = p.y + (q.x - o.x) / d * off; if (j) ctx.lineTo(x, y); else ctx.moveTo(x, y); });
        ctx.stroke();
      }
      ctx.restore();
      const peak = (x, y, sz) => {
        ctx.fillStyle = 'rgba(214,196,150,.9)'; ctx.beginPath(); ctx.moveTo(x - sz, y); ctx.lineTo(x - sz * .12, y - sz * 1.12); ctx.lineTo(x + sz * .08, y - sz * .96); ctx.lineTo(x + sz, y); ctx.closePath(); ctx.fill();
        ctx.fillStyle = 'rgba(96,74,44,.3)'; ctx.beginPath(); ctx.moveTo(x - sz * .12, y - sz * 1.12); ctx.lineTo(x + sz * .08, y - sz * .96); ctx.lineTo(x + sz, y); ctx.lineTo(x + sz * .2, y); ctx.lineTo(x + sz * .02, y - sz * .5); ctx.closePath(); ctx.fill();
        ctx.strokeStyle = ink(); ctx.lineWidth = 1.8; ctx.beginPath(); ctx.moveTo(x - sz, y); ctx.lineTo(x - sz * .12, y - sz * 1.12); ctx.lineTo(x + sz * .08, y - sz * .96); ctx.lineTo(x + sz, y); ctx.stroke();
        ctx.lineWidth = 1; ctx.beginPath();
        for (let j = 0; j < 4; j++) { ctx.moveTo(x + sz * (.14 + j * .17), y - sz * (.78 - j * .19)); ctx.lineTo(x + sz * (.08 + j * .2), y - sz * (.5 - j * .15)); }
        ctx.moveTo(x - sz * .36, y - sz * .72); ctx.lineTo(x - sz * .2, y - sz * .62); ctx.lineTo(x - sz * .1, y - sz * .76);
        ctx.stroke();
      };
      const fir = (x, y, sz) => {
        ctx.fillStyle = 'rgba(84,104,56,.62)'; ctx.strokeStyle = ink(.78); ctx.lineWidth = 1.2;
        ctx.beginPath(); ctx.moveTo(x, y - sz * 1.9); ctx.lineTo(x + sz * .62, y - sz * .3); ctx.lineTo(x - sz * .62, y - sz * .3); ctx.closePath(); ctx.fill(); ctx.stroke();
        ctx.beginPath(); ctx.moveTo(x, y - sz * .3); ctx.lineTo(x, y + sz * .1); ctx.stroke();
      };
      const house = (x, y, sz, roof = 'rgba(150,70,44,.7)') => {
        ctx.fillStyle = 'rgba(226,210,168,.95)'; ctx.strokeStyle = ink(); ctx.lineWidth = 1.4;
        ctx.fillRect(x - sz, y - sz * .9, sz * 2, sz * .9); ctx.strokeRect(x - sz, y - sz * .9, sz * 2, sz * .9);
        ctx.fillStyle = roof; ctx.beginPath(); ctx.moveTo(x - sz * 1.25, y - sz * .9); ctx.lineTo(x, y - sz * 1.9); ctx.lineTo(x + sz * 1.25, y - sz * .9); ctx.closePath(); ctx.fill(); ctx.stroke();
        ctx.fillStyle = ink(.7); ctx.fillRect(x - sz * .22, y - sz * .56, sz * .44, sz * .56);
      };
      [[-452, -218, 44], [-386, -236, 56], [-322, -214, 40], [-418, -186, 34], [-262, -238, 30], [466, 62, 42], [498, 116, 34], [440, 108, 30], [506, 2, 30], [150, -262, 34], [196, -250, 26]]
        .sort((a, b) => a[1] - b[1]).forEach(p => peak(...p));
      const woods = [];
      for (const [cx, cy, rx, ry, count] of [[-262, 2, 74, 50, 26], [96, 186, 96, 40, 28], [-420, -60, 44, 40, 12], [300, -236, 50, 34, 10]]) {
        for (let j = 0; j < count; j++) { const a = rand() * TAU, r = Math.sqrt(rand()); woods.push([cx + Math.cos(a) * rx * r, cy + Math.sin(a) * ry * r, 8 + rand() * 4]); }
      }
      woods.sort((a, b) => a[1] - b[1]).forEach(p => fir(...p));
      // small hills and tufts of grass where the land is empty
      const taken = [[-360, -230, 130], [470, 60, 96], [170, -262, 64], [-262, 2, 96], [96, 186, 116], [-420, -60, 62], [300, -236, 68], [-430, 40, 70], [-22, -280, 62], [480, -250, 96], [452, 196, 64], [-460, 220, 96]];
      const free = (x, y) => taken.every(([cx, cy, r]) => Math.hypot(x - cx, y - cy) > r) && road.every(p => Math.hypot(x - p.x, y - p.y) > 28) && river.every(p => Math.hypot(x - p.x, y - p.y) > 26);
      for (let j = 0, made = 0; j < 500 && made < 36; j++) {
        const x = mix(MAP.x0 + 46, MAP.x1 - 46, rand()), y = mix(MAP.y0 + 46, MAP.y1 - 40, rand());
        if (!free(x, y)) continue;
        made++; taken.push([x, y, 36]);
        ctx.strokeStyle = ink(.56); ctx.lineWidth = 1.1; ctx.beginPath();
        if (made % 3 === 0) { ctx.moveTo(x - 15, y); ctx.quadraticCurveTo(x - 2, y - 15, x + 15, y); ctx.moveTo(x + 4, y - 5); ctx.lineTo(x + 9, y - 1); ctx.moveTo(x - 1, y - 6); ctx.lineTo(x + 3, y - 1); }
        else { ctx.moveTo(x - 4, y); ctx.lineTo(x - 6, y - 6); ctx.moveTo(x, y); ctx.lineTo(x, y - 8); ctx.moveTo(x + 4, y); ctx.lineTo(x + 6, y - 6); }
        ctx.stroke();
      }
      // a lake with its ripples
      ctx.fillStyle = 'rgba(96,140,150,.36)'; ctx.strokeStyle = ink(.75); ctx.lineWidth = 1.5;
      ctx.beginPath(); ctx.ellipse(-430, 40, 52, 26, -.2, 0, TAU); ctx.fill(); ctx.stroke();
      ctx.lineWidth = 1; ctx.beginPath();
      for (const [x, y, w] of [[-446, 34, 18], [-420, 44, 22], [-438, 52, 12]]) { ctx.moveTo(x, y); ctx.quadraticCurveTo(x + w / 2, y - 4, x + w, y); }
      ctx.stroke();
      // a ruined tower on a hill
      ctx.strokeStyle = ink(.7); ctx.lineWidth = 1.3; ctx.beginPath(); ctx.moveTo(-66, -246); ctx.quadraticCurveTo(-22, -276, 24, -246); ctx.stroke();
      ctx.fillStyle = 'rgba(206,190,150,.95)'; ctx.strokeStyle = ink(); ctx.lineWidth = 1.5;
      ctx.beginPath(); ctx.moveTo(-34, -258); ctx.lineTo(-34, -306); ctx.lineTo(-27, -306); ctx.lineTo(-27, -298); ctx.lineTo(-19, -298); ctx.lineTo(-19, -310); ctx.lineTo(-11, -302); ctx.lineTo(-6, -288); ctx.lineTo(-6, -258); ctx.closePath(); ctx.fill(); ctx.stroke();
      ctx.fillStyle = ink(.75); ctx.fillRect(-23, -284, 5, 9);

      // The road: a dotted line with a milestone for every division; the village it starts in.
      this.line(road, 13, 'rgb(150,116,62)', .2, ctx);
      ctx.globalAlpha = 1;
      if (ctx.setLineDash) ctx.setLineDash([9, 8]);
      this.line(road, 3.2, ink(.86), 1, ctx);
      if (ctx.setLineDash) ctx.setLineDash([]);
      // the bridge over the river
      ctx.save();
      ctx.translate(bridge.x, bridge.y); ctx.rotate(Math.atan2(bridge.ty, bridge.tx));
      ctx.fillStyle = 'rgba(206,186,140,1)'; ctx.fillRect(-17, -7, 34, 14);
      ctx.strokeStyle = ink(); ctx.lineWidth = 1.7;
      ctx.beginPath(); ctx.moveTo(-21, -10); ctx.lineTo(-17, -7); ctx.lineTo(17, -7); ctx.lineTo(21, -10); ctx.moveTo(-21, 10); ctx.lineTo(-17, 7); ctx.lineTo(17, 7); ctx.lineTo(21, 10); ctx.stroke();
      ctx.lineWidth = .9; ctx.beginPath(); for (let x = -12; x <= 12; x += 6) { ctx.moveTo(x, -7); ctx.lineTo(x, 7); } ctx.stroke();
      ctx.restore();
      [[-500, 196, 12], [-478, 232, 11, 'rgba(96,110,140,.7)'], [-438, 238, 13], [-520, 236, 10, 'rgba(120,92,50,.7)'], [-398, 222, 10]].forEach(h => house(...h));
      for (let j = 0; j <= N; j++) {
        const p = along(road, len, j / N), big = j === 0 || j === N, r = big ? 10 : 7;
        ctx.fillStyle = '#e6d4a6'; ctx.strokeStyle = ink(); ctx.lineWidth = big ? 2.4 : 2;
        ctx.beginPath(); ctx.arc(p.x, p.y, r, 0, TAU); ctx.fill(); ctx.stroke();
        ctx.fillStyle = ink(.85); ctx.beginPath(); ctx.arc(p.x, p.y, big ? 3.4 : 2.2, 0, TAU); ctx.fill();
      }
      // The camp at the end of the road: tents, the logs of a fire, a pole for the banner.
      const tent = (x, y, sz, cloth) => {
        ctx.fillStyle = cloth; ctx.strokeStyle = ink(); ctx.lineWidth = 1.6;
        ctx.beginPath(); ctx.moveTo(x - sz, y); ctx.lineTo(x, y - sz * 1.25); ctx.lineTo(x + sz, y); ctx.closePath(); ctx.fill(); ctx.stroke();
        ctx.fillStyle = ink(.75); ctx.beginPath(); ctx.moveTo(x - sz * .26, y); ctx.lineTo(x, y - sz * .74); ctx.lineTo(x + sz * .26, y); ctx.closePath(); ctx.fill();
        ctx.beginPath(); ctx.moveTo(x, y - sz * 1.25); ctx.lineTo(x, y - sz * 1.5); ctx.stroke();
      };
      tent(512, -274, 22, 'rgba(204,170,110,.95)'); tent(500, -218, 18, 'rgba(176,150,104,.95)');
      ctx.strokeStyle = ink(); ctx.lineWidth = 3.4;
      ctx.beginPath(); ctx.moveTo(FIRE.x - 11, FIRE.y + 5); ctx.lineTo(FIRE.x + 11, FIRE.y - 1); ctx.moveTo(FIRE.x - 10, FIRE.y - 2); ctx.lineTo(FIRE.x + 10, FIRE.y + 6); ctx.stroke();
      ctx.lineWidth = 1.1; ctx.beginPath(); ctx.ellipse(FIRE.x, FIRE.y + 3, 17, 8, 0, 0, TAU); ctx.stroke();
      ctx.lineWidth = 2.6; ctx.beginPath(); ctx.moveTo(POLE.x, POLE.y); ctx.lineTo(POLE.x, POLE.y - 62); ctx.stroke();
      ctx.fillStyle = ink(.85); ctx.beginPath(); ctx.arc(POLE.x, POLE.y - 64, 3, 0, TAU); ctx.fill();
      ctx.fillStyle = 'rgba(124,44,40,.92)'; ctx.strokeStyle = ink(); ctx.lineWidth = 1.5;
      ctx.beginPath(); ctx.moveTo(POLE.x + 1.3, POLE.y - 60); ctx.lineTo(POLE.x + 50, POLE.y - 60); ctx.lineTo(POLE.x + 41, POLE.y - 41); ctx.lineTo(POLE.x + 50, POLE.y - 22); ctx.lineTo(POLE.x + 1.3, POLE.y - 22); ctx.closePath(); ctx.fill(); ctx.stroke();
      for (const run of this.signPaths(POLE.x + 22, POLE.y - 41, 26)) this.line(run, 2.6, 'rgb(236,214,160)', .9, ctx);
      ctx.globalAlpha = 1;
      // A compass rose in the corner.
      const cx = 452, cy = 196;
      ctx.strokeStyle = ink(.8); ctx.lineWidth = 1.2; ctx.beginPath(); ctx.arc(cx, cy, 30, 0, TAU); ctx.stroke();
      ctx.lineWidth = .8; ctx.beginPath(); ctx.arc(cx, cy, 34, 0, TAU); ctx.stroke();
      for (let j = 0; j < 8; j++) {
        const a = j * TAU / 8 - Math.PI / 2, l = j % 2 ? 20 : 42, w = j % 2 ? 4 : 6.5;
        ctx.fillStyle = j % 2 ? ink(.55) : j === 0 ? 'rgba(124,44,40,.9)' : ink(.85);
        ctx.beginPath(); ctx.moveTo(cx + Math.cos(a) * l, cy + Math.sin(a) * l); ctx.lineTo(cx + Math.cos(a + Math.PI / 2) * w, cy + Math.sin(a + Math.PI / 2) * w); ctx.lineTo(cx + Math.cos(a - Math.PI / 2) * w, cy + Math.sin(a - Math.PI / 2) * w); ctx.closePath(); ctx.fill();
      }
      ctx.fillStyle = '#e6d4a6'; ctx.beginPath(); ctx.arc(cx, cy, 3, 0, TAU); ctx.fill();
      ctx.restore();
      // Candlelight: bright over the map, dark at the edges of the table.
      const far = Math.hypot(s.width, s.height) / 2, dim = ctx.createRadialGradient(s.cx, s.cy - 40 * u, far * .3, s.cx, s.cy, far);
      dim.addColorStop(0, 'rgba(6,3,0,0)'); dim.addColorStop(.55, 'rgba(6,3,0,.32)'); dim.addColorStop(1, 'rgba(6,3,0,.84)');
      ctx.fillStyle = dim; ctx.fillRect(0, 0, s.width, s.height);
      return sheet;
    }

    // A wax seal of player i: the colour of the seat, the initial pressed into it.
    seal(ctx, x, y, r, i, alpha, lift = 0, gold = 0) {
      if (alpha <= 0) return;
      const c = HUES[i % HUES.length], name = String(this.scene.players[i].name || '').trim();
      ctx.globalAlpha = .42 * alpha; ctx.fillStyle = 'rgb(30,18,6)';
      ctx.beginPath(); ctx.ellipse(x + 2.5 + lift * .25, y + 4 + lift, r * (1.04 - lift * .012), r * (.92 - lift * .012), 0, 0, TAU); ctx.fill();
      ctx.globalAlpha = alpha;
      const wax = ctx.createRadialGradient(x - r * .35, y - r * .4, r * .1, x, y, r * 1.05);
      wax.addColorStop(0, rgb(c, 1.18)); wax.addColorStop(.6, rgb(c, .86)); wax.addColorStop(1, rgb(c, .5));
      ctx.fillStyle = wax;
      ctx.beginPath();
      for (let j = 0; j <= 36; j++) { const a = j / 36 * TAU, rr = r * (1 + .045 * Math.sin(a * 5 + i * 1.7) + .025 * Math.sin(a * 9 + i)); if (j) ctx.lineTo(x + Math.cos(a) * rr, y + Math.sin(a) * rr); else ctx.moveTo(x + rr, y); }
      ctx.closePath(); ctx.fill();
      ctx.strokeStyle = 'rgba(0,0,0,.4)'; ctx.lineWidth = r * .08; ctx.stroke();
      ctx.strokeStyle = 'rgba(0,0,0,.24)'; ctx.lineWidth = r * .09; ctx.beginPath(); ctx.arc(x, y, r * .74, 0, TAU); ctx.stroke();
      ctx.strokeStyle = 'rgba(255,255,255,.34)'; ctx.lineWidth = r * .07; ctx.beginPath(); ctx.arc(x, y, r * .74, Math.PI * 1.05, Math.PI * 1.6); ctx.stroke();
      ctx.font = `${Math.round(r * 1.02 * 100) / 100}px Georgia, 'Times New Roman', serif`; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
      const letter = name ? name.charAt(0).toUpperCase() : '';
      ctx.fillStyle = 'rgba(0,0,0,.4)'; ctx.fillText(letter, x + r * .04, y + r * .1);
      ctx.fillStyle = 'rgb(255,244,220)'; ctx.fillText(letter, x, y + r * .05);
      if (gold > 0) {
        ctx.globalAlpha = alpha * gold;
        ctx.strokeStyle = 'rgb(86,52,12)'; ctx.lineWidth = r * .26; ctx.beginPath(); ctx.arc(x, y, r * 1.2, 0, TAU); ctx.stroke();
        ctx.strokeStyle = 'rgb(240,196,92)'; ctx.lineWidth = r * .16; ctx.beginPath(); ctx.arc(x, y, r * 1.2, 0, TAU); ctx.stroke();
      }
      ctx.globalAlpha = 1;
    }

    flame(ctx, x, y, size, sway) {
      const sp = this.sprites;
      ctx.globalCompositeOperation = 'lighter';
      this.glow(sp.soft.ember, x, y - size * .4, size * 5, .5);
      this.glow(sp.glow.warm, x, y - size * .5, size * 1.9, .85);
      ctx.globalAlpha = 1; ctx.fillStyle = 'rgb(255,170,70)';
      ctx.beginPath(); ctx.moveTo(x - size * .5, y); ctx.quadraticCurveTo(x - size * .62 + sway, y - size * .8, x + sway * 1.6, y - size * 1.7); ctx.quadraticCurveTo(x + size * .62 + sway, y - size * .8, x + size * .5, y); ctx.quadraticCurveTo(x, y + size * .3, x - size * .5, y); ctx.fill();
      ctx.fillStyle = 'rgb(255,236,170)';
      ctx.beginPath(); ctx.moveTo(x - size * .24, y); ctx.quadraticCurveTo(x - size * .3 + sway * .6, y - size * .5, x + sway, y - size * 1.02); ctx.quadraticCurveTo(x + size * .3 + sway * .6, y - size * .5, x + size * .24, y); ctx.fill();
      ctx.globalCompositeOperation = 'source-over';
    }

    paint(ctx, t) {
      const s = this.scene, u = s.unit, sp = this.sprites, reduced = s.reduced, n = s.players.length, N = s.segments, road = this.road, len = this.len;
      const left = this.leaving(), dt = this.lastT === null ? 1e6 : Math.max(0, Math.min(100, t - this.lastT)), near = reduced ? 1 : 1 - Math.exp(-dt / 220);
      const flick = k => reduced ? 0 : Math.sin(t / 97 + k * 2.3) * .5 + Math.sin(t / 233 + k) * .5;
      this.lastT = t;
      ctx.drawImage(this.back.canvas, 0, 0, s.width, s.height);
      ctx.save();
      ctx.translate(s.cx, s.cy + OY * u); ctx.scale(u, u);
      const levels = s.players.map((_, i) => this.level(i)), places = this.formation(levels), ready = s.players.map((_, i) => this.readiness(i));
      const share = ready.reduce((sum, v) => sum + v, 0) / n, landed = levels.filter((_, i) => this.nodes[i].landed);
      // The stretch the whole party has walked is gold.
      const walked = landed.length ? Math.min(...landed) / N : 0;
      if (walked > .002) {
        const done = stretch(road, len, 0, walked);
        this.line(done, 7, 'rgb(92,56,12)', .8); this.line(done, 4.4, 'rgb(232,176,64)', 1);
        ctx.globalCompositeOperation = 'lighter';
        this.line(done, 12, 'rgb(255,190,110)', .16); this.line(done, 1.3, 'rgb(255,246,220)', .8);
        ctx.globalCompositeOperation = 'source-over';
        ctx.globalAlpha = 1;
        for (let j = 0; j <= N && j / N <= walked + 1e-6; j++) {
          const p = along(road, len, j / N), r = j === 0 || j === N ? 10 : 7;
          ctx.fillStyle = 'rgb(240,196,92)'; ctx.strokeStyle = 'rgb(92,56,12)'; ctx.lineWidth = 2;
          ctx.beginPath(); ctx.arc(p.x, p.y, r, 0, TAU); ctx.fill(); ctx.stroke();
        }
      }
      // The banner of the camp turns gold as the party gets ready; its fire is fed by every ready player.
      if (share > 0) {
        ctx.globalCompositeOperation = 'lighter';
        this.glow(sp.glow.gold, POLE.x + 24, POLE.y - 41, 50 + 20 * share, .5 * share);
        ctx.globalCompositeOperation = 'source-over';
        for (const run of this.signPaths(POLE.x + 22, POLE.y - 41, 26)) this.line(run, 2.8, 'rgb(255,214,120)', share);
        ctx.globalAlpha = 1;
      }
      const blaze = left < 0 ? 0 : ease(left / 1500);
      if (share > 0 || blaze > 0) this.flame(ctx, FIRE.x, FIRE.y + 2, 8 + 13 * share + 6 * blaze + flick(3) * 1.2, flick(5) * 1.6);

      // The seals on the road, the far ones first.
      const tokens = [];
      for (let i = 0; i < n; i++) {
        const node = this.nodes[i], place = places[i];
        if (!place) continue;
        node.side = node.side === undefined ? place.side : node.side + (place.side - node.side) * near;
        node.fore = node.fore === undefined ? place.fore : node.fore + (place.fore - node.fore) * near;
        const p = this.spot(levels[i], node), hop = reduced ? 0 : Math.abs(Math.sin(Math.PI * levels[i])) * 12;
        const cheer = left >= 0 && !reduced ? Math.max(0, Math.sin((left - 500 - i * 120) / 170)) * 7 * (left > 500 + i * 120 && left < 3600 ? 1 : 0) : 0;
        tokens.push({i, x: p.x, y: p.y, lift: hop + cheer});
      }
      tokens.sort((a, b) => a.y - b.y);
      for (const k of tokens) {
        const i = k.i, on = this.lit(i), since = this.landedFor(i), stamp = reduced || since > 500 ? 1 : .6 + .4 * easeOut(since / 500) + .25 * Math.sin(Math.PI * clamp01(since / 500));
        const fight = this.mood(i, 'fight'), loot = this.mood(i, 'loot'), rest = this.mood(i, 'rest'), y = k.y - k.lift;
        if (rest > 0) this.flame(ctx, k.x + R + 9, k.y + 6, 5.5 * rest + flick(i) * .6, flick(i + 2));
        this.seal(ctx, k.x, y, R * stamp, i, on, k.lift, ready[i]);
        ctx.globalCompositeOperation = 'lighter';
        if (ready[i] > 0) this.glow(sp.glow.gold, k.x, y, R * (2.4 + .3 * flick(i + 7) * .3), .34 * ready[i]);
        if (fight > 0) {
          const pulse = reduced ? .5 : .5 + .5 * Math.sin(t / 210 + i), clash = reduced ? 0 : Math.pow(Math.max(0, Math.sin(t / 560 + i * 1.3)), 20);
          this.glow(sp.glow.red, k.x, y, R * (2.3 + .5 * pulse), (.5 + .3 * pulse) * fight);
          this.glow(sp.spike, k.x + R * .8, y - R * .8, 30 * clash, clash * fight);
          this.glow(sp.core, k.x + R * .8, y - R * .8, 3 * clash, clash * fight);
        }
        if (loot > 0) for (let g = 0; g < 3; g++) {
          const q = reduced ? .5 : ((t / 1500 + g / 3 + i * .21) % 1 + 1) % 1, gx = k.x + (g - 1) * R * .8, gy = y - R * (1.1 + q * 1.1);
          this.glow(sp.spikeGold, gx, gy, 20 * Math.sin(Math.PI * q), Math.sin(Math.PI * q) * loot);
          this.glow(sp.glow.gold, gx, gy, 9, Math.sin(Math.PI * q) * loot);
        }
        if (since >= 0 && since < 1400 && !reduced) {
          const f = 1 - easeOut(since / 1400);
          this.glow(sp.glow.white, k.x, y, R * (1.4 + 4 * f), f);
          this.glow(this.tint[i], k.x, y, R * (2 + 5 * f), f);
        }
        ctx.globalCompositeOperation = 'source-over';
      }
      // The names beside the map: the same seals, larger.
      for (let i = 0; i < n; i++) {
        const l = this.legend[i], on = this.lit(i);
        this.seal(ctx, l.x, l.y - OY, 21, i, on, 0, ready[i]);
        if (on > 0 && ready[i] > 0) { ctx.globalCompositeOperation = 'lighter'; this.glow(sp.glow.gold, l.x, l.y - OY, 54, .3 * ready[i]); ctx.globalCompositeOperation = 'source-over'; }
      }
      ctx.globalCompositeOperation = 'lighter';
      // Leaving: a spark runs the whole road to the camp, the banner flares.
      if (left >= 0 && !reduced) {
        const q = (left - 200) / 2000;
        if (q > 0 && q < 1) {
          for (let j = 0; j < 9; j++) { const p = along(road, len, Math.max(0, easeOut(q) - j * .012)); this.glow(sp.glow.gold, p.x, p.y, 26 - j * 2, (1 - j / 9) * .9); }
          const head = along(road, len, easeOut(q));
          this.glow(sp.spikeGold, head.x, head.y, 70, .8); this.glow(sp.core, head.x, head.y, 5, 1);
        }
        this.glow(sp.glow.gold, POLE.x + 24, POLE.y - 41, 150 * blaze, .6 * blaze);
        this.glow(sp.spikeGold, POLE.x + 24, POLE.y - 41, 220 * blaze, .5 * blaze);
      }
      // Candles beyond the edges of the map, dust in their light.
      const cx = CANDLE.x, cy = CANDLE.y - OY, f = flick(1);
      this.glow(sp.soft.ember, -640, -470, 700, .14 + .02 * flick(0));
      this.glow(sp.soft.ember, cx, cy, 330 + 12 * f, .3 + .03 * f);
      this.glow(sp.glow.warm, cx + f, cy, 34 + 2 * f, .95);
      this.glow(sp.glow.white, cx + f * .8, cy - 1, 11, .9);
      this.glow(sp.core, cx + f * .6, cy - 1, 4.2, 1);
      for (const m of this.motes) this.glow(sp.glow.warm, m.x + (reduced ? 0 : Math.sin(t / 2900 + m.p) * 24), m.y + (reduced ? 0 : Math.cos(t / 3700 + m.p) * 18), m.s * 2.6, reduced ? .12 : .08 + .1 * Math.sin(t / 1500 + m.p));
      ctx.restore();
    }
  }

  Scene.registerRoom('road', {name: 'Дорога отряда', create: scene => new RoadRoom(scene)});
})();
