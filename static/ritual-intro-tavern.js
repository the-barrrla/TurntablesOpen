/* Intro «Ночная таверна»: the front of a tavern on a winter night. Over the door hangs a big bare board for the
   campaign sign. Every player has a window. The street lives before anyone has come: snow falls, the lanterns
   swing in the wind, people pass behind the little window of the door, somebody carries a candle past the dark
   panes, the cat on the barrel moves its tail, now and then a traveller with a lantern goes by. An arrival: a light is struck behind the glass, the window fills
   with warm light and a figure comes up to it. When the whole party is here, a spark of each player's colour
   flies from their window to the board and paints their part of the sign, one after another. The finale:
   the guests raise their tankards, the door swings open and warm light floods the street, the sign on the
   board turns to gold. */
(function () {
  'use strict';
  const Scene = window.RitualScene, Geo = window.RitualGeo, kit = Scene.kit;
  const {TAU, HUES, clamp01, ease, easeInOut, easeOut, mix, rng, canvas, beat} = kit;
  const T = Scene.timing, F = Scene.beats, partial = Geo.partial;
  const SCALE = .68, BY = -104, BW = 184, BH = 174;       // the sign on the board; the board: its centre and half-size
  const WW = 59, WH = 75, LEAF = 34;                       // half a window; the width of a shutter
  const EAVE = -330, RIDGE = -402, MID = 0, PLINTH = 266, GROUND = 330, EDGE = 745, BAR = -299;
  const DW = 80, DTOP = 100;                               // half the door; its top
  const LAMPS = [[-134, 172], [134, 172]], CHIMNEY = {x: 480, y: RIDGE - 66}, CAT = {x: -674, y: GROUND - 65};
  const FLY_AT = 1350, FLY_LEN = 760, PAINT_AT = 2100, PAINT_LEN = 950, BAKE = 3900;       // ms from the arrival
  const PAINT = 'rgb(236,226,200)', IRON = '#101116';
  const onBoard = p => ({x: p.x * SCALE, y: BY + (p.y + 2) * SCALE});

  function round(ctx, x, y, w, h, r) {
    r = Math.max(0, Math.min(r, w / 2, h / 2));
    ctx.beginPath();
    ctx.moveTo(x + r, y);
    ctx.arcTo(x + w, y, x + w, y + h, r);
    ctx.arcTo(x + w, y + h, x, y + h, r);
    ctx.arcTo(x, y + h, x, y, r);
    ctx.arcTo(x, y, x + w, y, r);
    ctx.closePath();
  }

  // An opening with a round top: `hw` is half its width, `d` makes it bigger on every side.
  function arch(ctx, x, top, hw, bottom, d = 0) {
    const w = hw + d, spring = top + hw;
    ctx.beginPath();
    ctx.moveTo(x - w, bottom + d);
    ctx.lineTo(x - w, spring);
    ctx.arc(x, spring, w, Math.PI, TAU);
    ctx.lineTo(x + w, bottom + d);
    ctx.closePath();
  }

  // Snow that lies on something flat: a lumpy white cushion from x to x + w, its foot at y.
  function cap(ctx, x, y, w, h, rand) {
    const count = Math.max(2, Math.round(w / 13)), tops = Array.from({length: count + 1}, (_, k) => k % count ? h * (.62 + rand() * .5) : h * .18);
    const body = ctx.createLinearGradient(0, y - h, 0, y + 1);
    body.addColorStop(0, '#b9c6e6'); body.addColorStop(.5, '#8593ba'); body.addColorStop(1, '#535f86');
    ctx.fillStyle = body; ctx.beginPath(); ctx.moveTo(x, y + 1.5);
    for (let k = 0; k <= count; k++) {
      const px = x + w * k / count;
      if (k) ctx.quadraticCurveTo(px - w / count * .5, y - Math.max(tops[k - 1], tops[k]) * 1.08, px, y - tops[k]); else ctx.lineTo(px, y - tops[k]);
    }
    ctx.lineTo(x + w, y + 1.5); ctx.closePath(); ctx.fill();
  }

  // Somebody who goes by in the snow, facing right, feet at (0, 0); `step` — the phase of the walk.
  function traveller(ctx, step, sway) {
    ctx.strokeStyle = ctx.fillStyle = '#06070d'; ctx.lineCap = 'round'; ctx.lineJoin = 'round'; ctx.lineWidth = 9;
    for (const ph of [step, step + Math.PI]) { const x = Math.sin(ph) * 19; ctx.beginPath(); ctx.moveTo(0, -62); ctx.quadraticCurveTo(x * .3 + 5, -32, x, -4 - Math.max(0, Math.cos(ph)) * 8); ctx.lineTo(x + 8, -3 - Math.max(0, Math.cos(ph)) * 8); ctx.stroke(); }
    ctx.beginPath(); ctx.moveTo(-3, -142);                                     // the cloak
    ctx.bezierCurveTo(17, -138, 18, -98, 21, -34); ctx.quadraticCurveTo(4, -26, -12, -30); ctx.quadraticCurveTo(-24, -28, -33 - sway * 7, -36); ctx.bezierCurveTo(-25, -76, -24, -128, -3, -142); ctx.fill();
    ctx.beginPath(); ctx.ellipse(-19, -104, 12, 20, .16, 0, TAU); ctx.fill();    // a bag on the back
    ctx.beginPath(); ctx.moveTo(-13, -132); ctx.quadraticCurveTo(-20, -158, -23 - sway * 3, -166); ctx.quadraticCurveTo(4, -172, 15, -152); ctx.quadraticCurveTo(17, -138, 6, -131); ctx.closePath(); ctx.fill();      // the hood
    ctx.lineWidth = 7.5; ctx.beginPath(); ctx.moveTo(6, -117); ctx.lineTo(33, -101); ctx.stroke();
    ctx.strokeStyle = 'rgba(255,186,106,.55)'; ctx.lineWidth = 1.7;              // the lantern on the edge of the cloak
    ctx.beginPath(); ctx.moveTo(15, -152); ctx.quadraticCurveTo(17, -138, 12, -130); ctx.moveTo(15, -126); ctx.bezierCurveTo(18, -98, 19, -70, 21, -36); ctx.stroke();
  }
  function dog(ctx, step) {
    ctx.strokeStyle = ctx.fillStyle = '#06070d'; ctx.lineCap = 'round'; ctx.lineWidth = 4.6;
    for (const [x, ph] of [[-18, 0], [-13, Math.PI], [14, Math.PI * .5], [18, Math.PI * 1.5]]) { const f = Math.sin(step * 1.7 + ph) * 9; ctx.beginPath(); ctx.moveTo(x, -22); ctx.lineTo(x + f * .4 + 2, -11); ctx.lineTo(x + f, -2); ctx.stroke(); }
    ctx.beginPath(); ctx.ellipse(0, -28, 25, 9.5, -.05, 0, TAU); ctx.fill();
    ctx.beginPath(); ctx.ellipse(29, -42, 9.5, 8, .2, 0, TAU); ctx.fill();
    ctx.lineWidth = 11; ctx.beginPath(); ctx.moveTo(17, -31); ctx.lineTo(27, -40); ctx.stroke();
    ctx.lineWidth = 6; ctx.beginPath(); ctx.moveTo(33, -40); ctx.lineTo(43, -38); ctx.stroke();
    ctx.beginPath(); ctx.moveTo(23, -46); ctx.lineTo(21, -57); ctx.lineTo(31, -48); ctx.fill();
    ctx.lineWidth = 4; ctx.beginPath(); ctx.moveTo(-23, -32); ctx.quadraticCurveTo(-37, -38, -37 + Math.sin(step * 2.6) * 5, -51); ctx.stroke();
  }

  // The bars of a window.
  function bars(ctx, x, y) {
    ctx.strokeStyle = '#17100c'; ctx.lineWidth = 4.6; ctx.lineCap = 'butt';
    ctx.beginPath();
    ctx.moveTo(x, y - WH); ctx.lineTo(x, y + WH);
    ctx.moveTo(x - WW, y - WH + WW); ctx.lineTo(x + WW, y - WH + WW);
    ctx.moveTo(x - WW, y + 30); ctx.lineTo(x + WW, y + 30);
    ctx.stroke();
  }

  // Who stands at the window: a dark figure on the sill `base`; `raise` (0–1) lifts a tankard on `side`.
  function figure(ctx, kind, x, base, side, raise) {
    ctx.fillStyle = ctx.strokeStyle = '#1a0d06';
    ctx.beginPath();                                        // shoulders
    ctx.moveTo(x - 48, base + 6);
    ctx.bezierCurveTo(x - 48, base - 30, x - 30, base - 42, x - 10, base - 46);
    ctx.lineTo(x + 10, base - 46);
    ctx.bezierCurveTo(x + 30, base - 42, x + 48, base - 30, x + 48, base + 6);
    ctx.closePath(); ctx.fill();
    ctx.fillRect(x - 7, base - 56, 14, 14);                 // neck
    ctx.beginPath(); ctx.arc(x, base - 68, 17, 0, TAU); ctx.fill();
    ctx.beginPath();
    if (kind === 0) {             // a hood
      ctx.moveTo(x - 27, base - 40); ctx.quadraticCurveTo(x - 31, base - 90, x - 2, base - 99); ctx.quadraticCurveTo(x + 29, base - 91, x + 27, base - 40);
    } else if (kind === 1) {      // a hat with a feather
      ctx.ellipse(x, base - 80, 31, 5.5, 0, 0, TAU);
      ctx.rect(x - 16, base - 98, 32, 18);
      ctx.moveTo(x + 12, base - 96); ctx.quadraticCurveTo(x + 42, base - 120, x + 24, base - 133); ctx.quadraticCurveTo(x + 29, base - 112, x + 4, base - 97);
    } else if (kind === 2) {      // a pointed hat
      ctx.ellipse(x, base - 80, 33, 5.5, 0, 0, TAU);
      ctx.moveTo(x - 19, base - 80); ctx.quadraticCurveTo(x - 6, base - 112, x + 10, base - 136); ctx.quadraticCurveTo(x + 22, base - 131, x + 27, base - 123);
      ctx.quadraticCurveTo(x + 15, base - 121, x + 19, base - 80);
    } else if (kind === 3) {      // a horned helm
      ctx.arc(x, base - 70, 19.5, Math.PI, TAU);
      ctx.moveTo(x - 17, base - 78); ctx.quadraticCurveTo(x - 37, base - 84, x - 31, base - 107); ctx.quadraticCurveTo(x - 25, base - 90, x - 12, base - 86);
      ctx.moveTo(x + 17, base - 78); ctx.quadraticCurveTo(x + 37, base - 84, x + 31, base - 107); ctx.quadraticCurveTo(x + 25, base - 90, x + 12, base - 86);
    } else {                      // pointed ears, hair tied in a knot
      ctx.moveTo(x - 15, base - 73); ctx.lineTo(x - 31, base - 86); ctx.lineTo(x - 13, base - 62);
      ctx.moveTo(x + 15, base - 73); ctx.lineTo(x + 31, base - 86); ctx.lineTo(x + 13, base - 62);
      ctx.moveTo(x + 9, base - 90); ctx.arc(x, base - 90, 9, 0, TAU);
    }
    ctx.fill();
    if (raise > 0) {
      const hx = x + side * 40, hy = base + 8 - raise * 94;       // the hand
      ctx.lineWidth = 11; ctx.lineCap = 'round';
      ctx.beginPath(); ctx.moveTo(x + side * 34, base - 22); ctx.lineTo(hx, hy + 14); ctx.stroke();
      ctx.fillRect(hx - 9, hy - 14, 18, 25);
      ctx.lineWidth = 3.4;
      ctx.beginPath(); ctx.arc(hx + side * 10, hy - 2, 6.5, 0, TAU); ctx.stroke();
    }
  }

  class TavernIntro extends kit.IntroBase {
    constructor(scene) {
      super(scene);
      const n = scene.players.length, rand = rng(4421 + n), front = Geo.tavern(scene.geo);
      this.win = front.windows;
      this.shut = front.shut;
      this.inked = Geo.fragments(scene.geo, onBoard, 6);
      this.kind = scene.players.map((_, i) => (i * 3 + 1) % 5);
      this.tint = scene.players.map((_, i) => {
        const hue = HUES[i % HUES.length];
        return {glow: kit.glowSprite(hue), color: `rgb(${hue.join(',')})`, drape: `rgb(${hue.map(v => Math.round(v * .42 + 14)).join(',')})`};
      });
      // The spark flies from the window to where the brush starts: the player's place in the sign.
      this.arc = this.win.map((w, i) => {
        const to = onBoard({x: scene.geo.pts[i].sx, y: scene.geo.pts[i].sy});
        return {to, bend: (w.x < 0 ? 1 : -1) * (70 + rand() * 50)};
      });
      this.motes = Array.from({length: 30}, () => ({x: (rand() * 2 - 1) * 520, y: -260 + rand() * 640, v: 5 + rand() * 9, p: rand() * TAU, size: .7 + rand() * 1.1}));
      const own = rng(5077), flakes = (count, v, size) => Array.from({length: count}, () => ({x: own(), y: own(), v: v * (.8 + own() * .5), p: own() * TAU, w: 9 + own() * 16, size: size * (.7 + own() * .6)}));
      this.snow = {far: flakes(110, 26, 1.2), mid: flakes(60, 46, 2), near: flakes(18, 84, 9)};
      this.mist = Array.from({length: 7}, (_, k) => ({x: own() * 2400, y: 356 + own() * 70, w: 320 + own() * 260, h: 46 + own() * 30, v: (k % 3 ? 1 : -1) * (9 + own() * 12), a: .2 + own() * .16, p: own() * TAU}));
      this.baked = this.win.map(() => false);
      this.signLead = FLY_AT;
    }

    place(p) { const m = onBoard(p); return this.px(m.x, m.y); }
    focus() { return this.place(this.scene.geo.focus); }
    lights() { return this.at.map(p => ({x: p.x, y: p.y})); }

    layout() {
      const s = this.scene, ctx = this.ctx;
      this.o = this.px(0, 0);
      this.at = this.win.map(w => this.px(w.x, w.y));
      this.anchors = this.win.map(w => ({...this.px(w.x, w.y + WH + 48), ux: 0, uy: 1}));      // the name hangs under the window
      s.title.style.top = 'calc(50% + var(--ru) * 364px)';      // the name of the campaign lies on the street, in the light of the door
      s.title.style.textShadow = '0 0 calc(var(--ru) * 4px) rgba(26,10,2,.95), 0 0 calc(var(--ru) * 14px) rgba(26,10,2,.9), 0 0 calc(var(--ru) * 30px) rgba(26,10,2,.85)';
      this.warm = this.win.map(w => {
        const g = ctx.createRadialGradient(w.x, w.y - 12, 6, w.x, w.y, 118);
        g.addColorStop(0, '#ffe4a4'); g.addColorStop(.5, '#f2a34c'); g.addColorStop(1, '#93481b');
        return g;
      });
      this.back = this.paintBack();
      this.leaf = this.paintLeaf();
      this.inside = this.paintInside();
      this.paint = {edge: this.boardSheet(), body: this.boardSheet()};
      this.baked = this.win.map(() => false);
    }

    // A sheet of the size of the board, drawn in scene units.
    boardSheet() {
      const s = this.scene, k = s.unit * s.ratio, c = canvas(Math.max(2, Math.ceil(BW * 2 * k)), Math.max(2, Math.ceil(BH * 2 * k))), ctx = c.getContext('2d');
      ctx.setTransform(k, 0, 0, k, BW * k, (BH - BY) * k);
      return {canvas: c, ctx};
    }

    // A sheet of the size of the doorway, drawn in scene units and cut to its arch.
    doorSheet() {
      const s = this.scene, k = s.unit * s.ratio, c = canvas(Math.max(2, Math.ceil(DW * 2 * k)), Math.max(2, Math.ceil((GROUND - DTOP) * k))), ctx = c.getContext('2d');
      ctx.setTransform(k, 0, 0, k, DW * k, -DTOP * k);
      arch(ctx, 0, DTOP, DW, GROUND); ctx.clip();
      return {canvas: c, ctx};
    }

    // ---- Painted once -------------------------------------------------------------------------------
    paintBack() {
      const s = this.scene, u = s.unit, sheet = this.sheet(), ctx = sheet.ctx, rand = rng(7103);
      const X = s.width / 2 / u + 2, Y = s.height / 2 / u + 2;
      ctx.save();
      ctx.translate(s.cx, s.cy); ctx.scale(u, u);
      ctx.lineJoin = 'round';

      // The night sky and the moon.
      const sky = ctx.createLinearGradient(0, -Y, 0, GROUND);
      sky.addColorStop(0, '#03050d'); sky.addColorStop(1, '#18203c');
      ctx.fillStyle = sky; ctx.fillRect(-X, -Y, X * 2, Y + GROUND);
      const high = Y + RIDGE + 60;
      for (let k = 0, count = Math.round(X * high / 900); k < count; k++) {
        ctx.fillStyle = `rgba(214,226,255,${(.25 + rand() * .65).toFixed(2)})`;
        ctx.beginPath(); ctx.arc((rand() * 2 - 1) * X, -Y + rand() * high, .6 + rand() * 1.1, 0, TAU); ctx.fill();
      }
      const moon = {x: X * .56, y: Y > 600 ? -Y * .66 : -Y - 110}, halo = ctx.createRadialGradient(moon.x, moon.y, 20, moon.x, moon.y, 330);
      halo.addColorStop(0, 'rgba(160,184,255,.3)'); halo.addColorStop(1, 'rgba(160,184,255,0)');
      ctx.fillStyle = halo; ctx.fillRect(moon.x - 330, moon.y - 330, 660, 660);
      ctx.fillStyle = '#e3e9f8'; ctx.beginPath(); ctx.arc(moon.x, moon.y, 44, 0, TAU); ctx.fill();
      ctx.fillStyle = 'rgba(150,166,204,.45)';
      for (const [dx, dy, r] of [[-14, -10, 9], [12, 6, 12], [-6, 18, 6], [20, -18, 5]]) { ctx.beginPath(); ctx.arc(moon.x + dx, moon.y + dy, r, 0, TAU); ctx.fill(); }

      // The houses next door.
      for (const side of [-1, 1]) {
        for (let x = EDGE + 26, k = 0; x < X + 40; k++) {
          const w = 210 + rand() * 90, eave = -70 - rand() * 150, peak = eave - 70 - rand() * 60;
          ctx.fillStyle = k % 2 ? '#090c18' : '#0b0f1d';
          ctx.beginPath(); ctx.moveTo(side * x, GROUND); ctx.lineTo(side * x, eave); ctx.lineTo(side * (x + w / 2), peak); ctx.lineTo(side * (x + w), eave); ctx.lineTo(side * (x + w), GROUND); ctx.closePath(); ctx.fill();
          ctx.strokeStyle = 'rgba(150,176,236,.2)'; ctx.lineWidth = 1.6;       // the moon on the roofs
          ctx.beginPath(); ctx.moveTo(side * x, eave); ctx.lineTo(side * (x + w / 2), peak); ctx.lineTo(side * (x + w), eave); ctx.stroke();
          for (let j = 0; j < 2; j++) {
            const wx = x + 40 + rand() * (w - 100), wy = eave + 40 + rand() * 120, glow = .14 + rand() * .2;
            if (rand() < .6) { ctx.fillStyle = `rgba(255,186,96,${glow.toFixed(2)})`; ctx.fillRect(side * wx - 10, wy, 20, 28); }
          }
          x += w + 4;
        }
      }

      // The chimney and the roof.
      ctx.fillStyle = '#2a2027'; ctx.fillRect(CHIMNEY.x - 28, CHIMNEY.y, 56, 84);
      ctx.strokeStyle = 'rgba(0,0,0,.4)'; ctx.lineWidth = 1.2;
      for (let y = CHIMNEY.y + 11, row = 0; y < CHIMNEY.y + 84; y += 11, row++) {
        ctx.beginPath(); ctx.moveTo(CHIMNEY.x - 28, y); ctx.lineTo(CHIMNEY.x + 28, y);
        for (let x = CHIMNEY.x - 28 + (row % 2 ? 9 : 18); x < CHIMNEY.x + 28; x += 18) { ctx.moveTo(x, y - 11); ctx.lineTo(x, y); }
        ctx.stroke();
      }
      ctx.fillStyle = '#17171f'; ctx.fillRect(CHIMNEY.x - 34, CHIMNEY.y - 8, 68, 9);
      ctx.fillStyle = 'rgba(170,190,240,.22)'; ctx.fillRect(CHIMNEY.x - 28, CHIMNEY.y, 2.4, 70);
      const roof = ctx.createLinearGradient(0, RIDGE, 0, EAVE);
      roof.addColorStop(0, '#232c47'); roof.addColorStop(1, '#0f1220');
      ctx.fillStyle = roof;
      ctx.beginPath(); ctx.moveTo(-EDGE - 34, EAVE + 10); ctx.lineTo(-EDGE - 12, RIDGE); ctx.lineTo(EDGE + 12, RIDGE); ctx.lineTo(EDGE + 34, EAVE + 10); ctx.closePath(); ctx.fill();
      ctx.save(); ctx.clip();
      for (let row = 0, y = RIDGE + 13; y < EAVE + 24; row++, y += 13) {
        for (let x = -EDGE - 40 + (row % 2) * 11; x < EDGE + 40; x += 22) {
          ctx.strokeStyle = 'rgba(0,0,0,.42)'; ctx.lineWidth = 1.5;
          ctx.beginPath(); ctx.arc(x + 11, y - 13, 12.5, .25, Math.PI - .25); ctx.stroke();
          if (rand() < .2) { ctx.fillStyle = `rgba(150,172,228,${(.03 + rand() * .06).toFixed(3)})`; ctx.beginPath(); ctx.arc(x + 11, y - 13, 12.5, .25, Math.PI - .25); ctx.fill(); }
        }
      }
      ctx.restore();
      ctx.strokeStyle = 'rgba(160,184,240,.42)'; ctx.lineWidth = 2;
      ctx.beginPath(); ctx.moveTo(-EDGE - 12, RIDGE); ctx.lineTo(EDGE + 12, RIDGE); ctx.stroke();

      // The upper storey: plaster in a timber frame.
      const plaster = ctx.createLinearGradient(0, EAVE, 0, MID);
      plaster.addColorStop(0, '#292733'); plaster.addColorStop(.3, '#403d4c'); plaster.addColorStop(1, '#383542');
      ctx.fillStyle = plaster; ctx.fillRect(-EDGE, EAVE, EDGE * 2, MID - EAVE);
      for (let k = 0; k < 1500; k++) {
        ctx.fillStyle = k % 2 ? `rgba(0,0,0,${(.03 + rand() * .07).toFixed(3)})` : `rgba(210,214,240,${(.015 + rand() * .03).toFixed(3)})`;
        ctx.beginPath(); ctx.arc((rand() * 2 - 1) * EDGE, EAVE + rand() * (MID - EAVE), .6 + rand() * 2.2, 0, TAU); ctx.fill();
      }
      for (let k = 0; k < 46; k++) {            // rain has left its streaks
        const x = (rand() * 2 - 1) * EDGE, len = 30 + rand() * 110;
        const streak = ctx.createLinearGradient(0, EAVE + 16, 0, EAVE + 16 + len);
        streak.addColorStop(0, 'rgba(0,0,0,.16)'); streak.addColorStop(1, 'rgba(0,0,0,0)');
        ctx.fillStyle = streak; ctx.fillRect(x, EAVE + 16, 2 + rand() * 5, len);
      }

      // The lower storey: stone.
      ctx.fillStyle = '#15161d'; ctx.fillRect(-EDGE, MID, EDGE * 2, GROUND - MID);
      for (let y = MID + 4; y < GROUND; y += 33) {
        const low = y >= PLINTH ? .76 : 1;
        for (let x = -EDGE - rand() * 50; x < EDGE;) {
          const w = 48 + rand() * 54, tone = (44 + rand() * 20) * low, x0 = Math.max(-EDGE, x), x1 = Math.min(EDGE, x + w - 3), h = Math.min(30, GROUND - y - 1);
          if (x1 > x0 + 4) {
            ctx.fillStyle = `rgb(${Math.round(tone * .94)},${Math.round(tone * .98)},${Math.round(tone * 1.22)})`;
            round(ctx, x0, y, x1 - x0, h, 3); ctx.fill();
            ctx.fillStyle = 'rgba(190,204,240,.07)'; ctx.fillRect(x0 + 2, y + 1, x1 - x0 - 4, 2);
            ctx.fillStyle = 'rgba(0,0,0,.2)'; ctx.fillRect(x0 + 2, y + h - 4, x1 - x0 - 4, 3);
          }
          x += w;
        }
      }
      ctx.fillStyle = 'rgba(200,214,250,.1)'; ctx.fillRect(-EDGE, PLINTH + 3, EDGE * 2, 1.6);

      const beam = (x, y, w, h) => {
        const along = w > h;
        ctx.fillStyle = '#1d1511'; ctx.fillRect(x, y, w, h);
        ctx.fillStyle = 'rgba(255,214,170,.07)'; ctx.fillRect(x, y, along ? w : 1.6, along ? 1.6 : h);
        ctx.fillStyle = 'rgba(0,0,0,.36)'; ctx.fillRect(along ? x : x + w - 2, along ? y + h - 2 : y, along ? w : 2, along ? 2 : h);
        ctx.strokeStyle = 'rgba(0,0,0,.3)'; ctx.lineWidth = .8;
        for (let k = 0, count = Math.round(Math.max(w, h) / 42); k < count; k++) {
          const a = rand(), b = 3 + rand() * (Math.min(w, h) - 6), len = 30 + rand() * 50;
          ctx.beginPath();
          if (along) { ctx.moveTo(x + a * w, y + b); ctx.lineTo(Math.min(x + w, x + a * w + len), y + b + rand() - .5); } else { ctx.moveTo(x + b, y + a * h); ctx.lineTo(x + b + rand() - .5, Math.min(y + h, y + a * h + len)); }
          ctx.stroke();
        }
      };
      for (const x of [-EDGE, EDGE - 18]) beam(x, EAVE + 18, 18, MID - EAVE - 34);
      for (const x of [-477, 463, -226, 212]) beam(x, EAVE + 18, 14, MID - EAVE - 34);
      beam(-EDGE, EAVE, EDGE * 2, 18);
      beam(-EDGE, MID - 16, EDGE * 2, 18);
      for (let x = -EDGE + 28; x < EDGE - 20; x += 62) {      // the ends of the floor joists
        ctx.fillStyle = '#100a07'; ctx.fillRect(x, MID - 13, 11, 11);
        ctx.fillStyle = 'rgba(255,214,170,.09)'; ctx.fillRect(x, MID - 13, 11, 1.4);
      }
      const shade = ctx.createLinearGradient(0, EAVE + 18, 0, EAVE + 70);       // the eave throws a shadow
      shade.addColorStop(0, 'rgba(0,0,0,.45)'); shade.addColorStop(1, 'rgba(0,0,0,0)');
      ctx.fillStyle = shade; ctx.fillRect(-EDGE, EAVE + 18, EDGE * 2, 52);

      for (const w of this.win) this.paintWindow(ctx, w.x, w.y, false);
      for (const w of this.shut) this.paintWindow(ctx, w.x, w.y, true);

      // The board: an iron bar under the eave, two chains, planks in an iron rim.
      ctx.strokeStyle = IRON; ctx.lineCap = 'round';
      ctx.lineWidth = 7; ctx.beginPath(); ctx.moveTo(-222, BAR); ctx.lineTo(222, BAR); ctx.stroke();
      for (const side of [-1, 1]) {
        ctx.lineWidth = 5; ctx.beginPath(); ctx.moveTo(side * 168, EAVE + 16); ctx.lineTo(side * 168, BAR); ctx.stroke();
        ctx.lineWidth = 4.4;
        ctx.beginPath(); ctx.arc(side * 222, BAR + 11, 11, -Math.PI / 2, side > 0 ? Math.PI * .75 : Math.PI * .25, side < 0); ctx.stroke();
        ctx.beginPath(); ctx.moveTo(side * 150, BAR); ctx.quadraticCurveTo(side * 186, BAR + 30, side * 204, BAR + 6); ctx.stroke();
        ctx.lineWidth = 2.6;
        for (let k = 0; k < 2; k++) { ctx.beginPath(); ctx.ellipse(side * 122, BAR + 6 + k * 9, k % 2 ? 2 : 3.6, 5.6, 0, 0, TAU); ctx.stroke(); }
      }
      ctx.fillStyle = IRON; ctx.beginPath(); ctx.moveTo(0, BAR - 13); ctx.lineTo(7, BAR - 3); ctx.lineTo(0, BAR + 5); ctx.lineTo(-7, BAR - 3); ctx.closePath(); ctx.fill();
      ctx.fillStyle = 'rgba(0,0,0,.42)'; round(ctx, -BW + 10, BY - BH + 16, BW * 2, BH * 2, 30); ctx.fill();
      const wood = ctx.createLinearGradient(0, BY - BH, 0, BY + BH);
      wood.addColorStop(0, '#452d19'); wood.addColorStop(1, '#2b1a0e');
      ctx.fillStyle = wood; round(ctx, -BW, BY - BH, BW * 2, BH * 2, 30); ctx.fill();
      ctx.save(); ctx.clip();
      for (let k = 0, pw = BW * 2 / 7; k < 7; k++) {
        const x0 = -BW + k * pw;
        ctx.fillStyle = k % 2 ? `rgba(255,214,160,${(.02 + rand() * .05).toFixed(3)})` : `rgba(0,0,0,${(.04 + rand() * .08).toFixed(3)})`;
        ctx.fillRect(x0, BY - BH, pw, BH * 2);
        ctx.fillStyle = 'rgba(0,0,0,.42)'; ctx.fillRect(x0 - 1, BY - BH, 2, BH * 2);
        ctx.fillStyle = 'rgba(255,220,170,.05)'; ctx.fillRect(x0 + 1, BY - BH, 1, BH * 2);
        ctx.strokeStyle = 'rgba(0,0,0,.22)'; ctx.lineWidth = .9;
        for (let j = 0; j < 7; j++) {
          const gx = x0 + 4 + rand() * (pw - 8), gy = BY - BH + rand() * BH * 2, len = 40 + rand() * 110;
          ctx.beginPath(); ctx.moveTo(gx, gy); ctx.quadraticCurveTo(gx + (rand() - .5) * 6, gy + len / 2, gx + (rand() - .5) * 3, gy + len); ctx.stroke();
        }
      }
      ctx.restore();
      ctx.globalAlpha = 1;
      ctx.strokeStyle = '#121318'; ctx.lineWidth = 9; round(ctx, -BW + 2, BY - BH + 2, BW * 2 - 4, BH * 2 - 4, 28); ctx.stroke();
      ctx.strokeStyle = 'rgba(170,186,230,.2)'; ctx.lineWidth = 1.4; round(ctx, -BW - 2, BY - BH - 2, BW * 2 + 4, BH * 2 + 4, 32); ctx.stroke();
      const rivet = (x, y) => {
        ctx.fillStyle = '#2c2f3a'; ctx.beginPath(); ctx.arc(x, y, 2.9, 0, TAU); ctx.fill();
        ctx.fillStyle = 'rgba(200,214,250,.4)'; ctx.beginPath(); ctx.arc(x - .8, y - .8, 1, 0, TAU); ctx.fill();
      };
      for (let k = 0; k < 7; k++) for (const y of [BY - BH + 2, BY + BH - 2]) rivet(-BW + 40 + k * (BW * 2 - 80) / 6, y);
      for (let k = 0; k < 6; k++) for (const x of [-BW + 2, BW - 2]) rivet(x, BY - BH + 42 + k * (BH * 2 - 84) / 5);

      // The doorway: stones around it, darkness inside until the door opens.
      const spring = DTOP + DW;
      ctx.fillStyle = '#3c3d4b'; arch(ctx, 0, DTOP, DW, GROUND, 24); ctx.fill();
      ctx.strokeStyle = 'rgba(0,0,0,.5)'; ctx.lineWidth = 1.6; ctx.lineCap = 'butt';
      ctx.beginPath();
      for (let k = 0; k <= 9; k++) { const a = Math.PI + k / 9 * Math.PI; ctx.moveTo(Math.cos(a) * DW, spring + Math.sin(a) * DW); ctx.lineTo(Math.cos(a) * (DW + 24), spring + Math.sin(a) * (DW + 24)); }
      for (let y = spring + 32; y < GROUND; y += 36) for (const side of [-1, 1]) { ctx.moveTo(side * DW, y); ctx.lineTo(side * (DW + 24), y); }
      ctx.stroke();
      ctx.fillStyle = '#4a4b5b'; ctx.beginPath(); ctx.moveTo(-13, DTOP + 1); ctx.lineTo(-17, DTOP - 30); ctx.lineTo(17, DTOP - 30); ctx.lineTo(13, DTOP + 1); ctx.closePath(); ctx.fill(); ctx.stroke();
      ctx.strokeStyle = 'rgba(200,214,250,.13)'; ctx.lineWidth = 1.4; arch(ctx, 0, DTOP, DW, GROUND, 24); ctx.stroke();
      ctx.fillStyle = '#070403'; arch(ctx, 0, DTOP, DW, GROUND); ctx.fill();

      // Iron arms for two lanterns by the door; the lanterns themselves swing and are drawn live.
      for (const [x, y] of LAMPS) {
        const side = Math.sign(x);
        ctx.strokeStyle = IRON; ctx.lineCap = 'round'; ctx.lineWidth = 4;
        ctx.beginPath(); ctx.moveTo(x - side * 24, y - 62); ctx.lineTo(x + side * 5, y - 62); ctx.stroke();
        ctx.lineWidth = 2.6; ctx.beginPath(); ctx.moveTo(x - side * 24, y - 42); ctx.quadraticCurveTo(x - side * 6, y - 44, x - side * 3, y - 60); ctx.stroke();
      }

      // A barrel with a cat on it, a crate and a keg.
      const bx = CAT.x - 2, by = GROUND - 1, staves = ctx.createLinearGradient(bx - 30, 0, bx + 30, 0);
      staves.addColorStop(0, '#20140a'); staves.addColorStop(.45, '#472e15'); staves.addColorStop(1, '#1d1208');
      ctx.fillStyle = staves;
      ctx.beginPath(); ctx.moveTo(bx - 24, by); ctx.quadraticCurveTo(bx - 34, by - 32, bx - 24, by - 64); ctx.lineTo(bx + 24, by - 64); ctx.quadraticCurveTo(bx + 34, by - 32, bx + 24, by); ctx.closePath(); ctx.fill();
      ctx.strokeStyle = 'rgba(0,0,0,.4)'; ctx.lineWidth = 1.2;
      for (const dx of [-14, -5, 5, 14]) { ctx.beginPath(); ctx.moveTo(bx + dx, by); ctx.quadraticCurveTo(bx + dx * 1.3, by - 32, bx + dx, by - 64); ctx.stroke(); }
      ctx.strokeStyle = '#15161b'; ctx.lineWidth = 4.4;
      for (const [dy, hw] of [[-11, 27], [-32, 29], [-53, 27]]) { ctx.beginPath(); ctx.moveTo(bx - hw, by + dy); ctx.quadraticCurveTo(bx, by + dy + 5, bx + hw, by + dy); ctx.stroke(); }
      ctx.fillStyle = '#2b1c0d'; ctx.beginPath(); ctx.ellipse(bx, by - 64, 24, 5.5, 0, 0, TAU); ctx.fill();
      ctx.fillStyle = ctx.strokeStyle = '#08080d';
      ctx.beginPath(); ctx.ellipse(CAT.x, CAT.y - 14, 11, 15, 0, 0, TAU); ctx.fill();
      ctx.beginPath(); ctx.arc(CAT.x, CAT.y - 34, 8.4, 0, TAU); ctx.fill();
      ctx.beginPath(); ctx.moveTo(CAT.x - 8, CAT.y - 37); ctx.lineTo(CAT.x - 7, CAT.y - 48); ctx.lineTo(CAT.x - 1, CAT.y - 41); ctx.moveTo(CAT.x + 8, CAT.y - 37); ctx.lineTo(CAT.x + 7, CAT.y - 48); ctx.lineTo(CAT.x + 1, CAT.y - 41); ctx.fill();
      const cx = 684, cy = GROUND - 1;
      ctx.fillStyle = '#2d1f11'; ctx.fillRect(cx - 30, cy - 54, 60, 54);
      ctx.strokeStyle = '#150d06'; ctx.lineWidth = 4; ctx.lineCap = 'butt'; ctx.strokeRect(cx - 28, cy - 52, 56, 50);
      ctx.beginPath(); ctx.moveTo(cx - 28, cy - 52); ctx.lineTo(cx + 28, cy - 2); ctx.stroke();
      ctx.fillStyle = 'rgba(255,214,170,.07)'; ctx.fillRect(cx - 30, cy - 54, 60, 1.6);
      ctx.fillStyle = '#33210f'; round(ctx, cx - 20, cy - 84, 40, 30, 8); ctx.fill();
      ctx.strokeStyle = '#15161b'; ctx.lineWidth = 3;
      for (const dx of [-11, 11]) { ctx.beginPath(); ctx.moveTo(cx + dx, cy - 84); ctx.lineTo(cx + dx, cy - 54); ctx.stroke(); }

      // The street: cobbles, two steps to the door.
      ctx.fillStyle = 'rgba(0,0,0,.45)'; ctx.fillRect(-EDGE, GROUND - 4, EDGE * 2, 4);
      const street = ctx.createLinearGradient(0, GROUND, 0, GROUND + 420);
      street.addColorStop(0, '#1b1c27'); street.addColorStop(1, '#090a10');
      ctx.fillStyle = street; ctx.fillRect(-X, GROUND, X * 2, Y - GROUND + 2);
      for (let y = GROUND + 3; y < Y;) {
        const h = 14 + (y - GROUND) * .07, w = h * 1.9, fade = Math.max(.34, 1 - (y - GROUND) / 700);
        for (let x = -X - rand() * w; x < X; x += w) {
          const tone = (30 + rand() * 20) * fade;
          ctx.fillStyle = `rgb(${Math.round(tone)},${Math.round(tone * 1.02)},${Math.round(tone * 1.26)})`;
          round(ctx, x + 1.5, y + 1.5, w - 3, h - 3, h * .32); ctx.fill();
          ctx.fillStyle = `rgba(190,206,250,${(.06 * fade).toFixed(3)})`; round(ctx, x + 3, y + 2.5, w - 6, h * .28, h * .14); ctx.fill();
        }
        y += h;
      }
      for (const [hw, y, tone] of [[112, GROUND, 72], [138, GROUND + 13, 58]]) {
        ctx.fillStyle = `rgb(${tone},${tone + 2},${tone + 14})`; ctx.fillRect(-hw, y, hw * 2, 13);
        ctx.fillStyle = 'rgba(210,222,255,.16)'; ctx.fillRect(-hw, y, hw * 2, 1.6);
        ctx.fillStyle = 'rgba(0,0,0,.42)'; ctx.fillRect(-hw, y + 10.6, hw * 2, 2.4);
      }
      // Snow lies on everything that is flat.
      ctx.fillStyle = 'rgba(178,196,240,.15)';
      ctx.beginPath(); ctx.moveTo(-EDGE - 34, EAVE + 10); ctx.lineTo(-EDGE - 12, RIDGE); ctx.lineTo(EDGE + 12, RIDGE); ctx.lineTo(EDGE + 34, EAVE + 10); ctx.closePath(); ctx.fill();
      for (let k = 0; k < 64; k++) {                 // drifts and icicles along the eave
        const x = -EDGE - 30 + (k + rand() * .6) / 64 * (EDGE * 2 + 60), len = 5 + rand() * rand() * 26;
        ctx.fillStyle = `rgba(190,210,250,${(.3 + rand() * .3).toFixed(2)})`;
        ctx.beginPath(); ctx.moveTo(x - 2.4, EAVE + 9); ctx.lineTo(x + 2.4, EAVE + 9); ctx.lineTo(x, EAVE + 9 + len); ctx.closePath(); ctx.fill();
      }
      cap(ctx, -EDGE - 36, EAVE + 11, EDGE * 2 + 72, 11, rand);
      cap(ctx, -EDGE - 12, RIDGE + 2, EDGE * 2 + 24, 9, rand);
      for (const w of this.win.concat(this.shut)) cap(ctx, w.x - WW - 15, w.y + WH + 8.6, WW * 2 + 30, 9, rand);
      cap(ctx, -BW + 22, BY - BH + 1, BW * 2 - 44, 10, rand);
      cap(ctx, -26, DTOP - 29, 52, 8, rand);
      cap(ctx, bx - 25, by - 63, 12, 5, rand); cap(ctx, bx + 13, by - 63, 12, 5, rand);
      cap(ctx, cx - 18, cy - 83, 36, 9, rand); cap(ctx, cx - 31, cy - 53, 11, 5, rand); cap(ctx, cx + 20, cy - 53, 11, 5, rand);
      for (const side of [-1, 1]) {                  // a drift along the wall, trodden away at the door
        cap(ctx, side < 0 ? -X : 152, GROUND + 5, X - 152, 12, rand);
        const lie = ctx.createLinearGradient(0, GROUND, 0, GROUND + 58);
        lie.addColorStop(0, 'rgba(150,168,214,.42)'); lie.addColorStop(1, 'rgba(150,168,214,0)');
        ctx.fillStyle = lie; ctx.fillRect(side < 0 ? -X : 152, GROUND + 5, X - 152, 54);
      }
      ctx.fillStyle = 'rgba(176,194,238,.07)'; ctx.fillRect(-X, GROUND + 20, X * 2, Y);
      ctx.restore();

      // The corners of the picture sink into the night.
      const far = Math.hypot(s.width, s.height) / 2, dim = ctx.createRadialGradient(s.cx, s.cy, far * .5, s.cx, s.cy, far);
      dim.addColorStop(0, 'rgba(0,0,6,0)'); dim.addColorStop(1, 'rgba(0,0,6,.6)');
      ctx.fillStyle = dim; ctx.fillRect(0, 0, s.width, s.height);
      return sheet;
    }

    // A window of the front: a player's — dark glass and open shutters, nobody's — shut for the night.
    paintWindow(ctx, x, y, shut) {
      const top = y - WH, bottom = y + WH;
      ctx.fillStyle = '#1b1410'; arch(ctx, x, top, WW, bottom, 9); ctx.fill();
      ctx.strokeStyle = 'rgba(255,214,170,.09)'; ctx.lineWidth = 1.4; arch(ctx, x, top, WW, bottom, 8.4); ctx.stroke();
      if (shut) {
        ctx.save();
        arch(ctx, x, top, WW, bottom); ctx.clip();
        ctx.fillStyle = '#1e2d2f'; ctx.fillRect(x - WW, top, WW * 2, WH * 2);
        for (let yy = top + 9; yy < bottom; yy += 10) {
          ctx.fillStyle = 'rgba(0,0,0,.4)'; ctx.fillRect(x - WW, yy, WW * 2, 1.8);
          ctx.fillStyle = 'rgba(160,200,200,.06)'; ctx.fillRect(x - WW, yy + 1.8, WW * 2, 1);
        }
        ctx.fillStyle = '#101a1c'; ctx.fillRect(x - 2.4, top, 4.8, WH * 2);
        ctx.restore();
        ctx.fillStyle = IRON;
        for (const dy of [-18, 44]) { ctx.fillRect(x - WW - 2, y + dy, 26, 5); ctx.fillRect(x + WW - 24, y + dy, 26, 5); }
        ctx.fillRect(x - 20, y + 12, 40, 6);
      } else {
        const glass = ctx.createLinearGradient(x - WW, top, x + WW, bottom);
        glass.addColorStop(0, '#0e162c'); glass.addColorStop(.55, '#070a16'); glass.addColorStop(1, '#111a33');
        ctx.fillStyle = glass; arch(ctx, x, top, WW, bottom); ctx.fill();
        ctx.save(); ctx.clip();
        ctx.fillStyle = 'rgba(170,196,255,.055)';      // the moon on the glass
        for (const dx of [-26, 20]) { ctx.beginPath(); ctx.moveTo(x + dx, top); ctx.lineTo(x + dx + 22, top); ctx.lineTo(x + dx - 40, bottom); ctx.lineTo(x + dx - 62, bottom); ctx.closePath(); ctx.fill(); }
        ctx.restore();
        bars(ctx, x, y);
        for (const side of [-1, 1]) {
          const x0 = side < 0 ? x - WW - 10 - LEAF : x + WW + 10, y0 = top + 20, h = bottom - y0;
          ctx.fillStyle = 'rgba(0,0,0,.32)'; ctx.fillRect(x0 + 3, y0 + 4, LEAF, h);
          ctx.fillStyle = '#213336'; ctx.fillRect(x0, y0, LEAF, h);
          for (let yy = y0 + 9; yy < bottom - 4; yy += 9) {
            ctx.fillStyle = 'rgba(0,0,0,.36)'; ctx.fillRect(x0 + 4, yy, LEAF - 8, 1.6);
            ctx.fillStyle = 'rgba(160,200,200,.07)'; ctx.fillRect(x0 + 4, yy + 1.6, LEAF - 8, 1);
          }
          ctx.strokeStyle = '#111a1c'; ctx.lineWidth = 2; ctx.strokeRect(x0 + 1, y0 + 1, LEAF - 2, h - 2);
          ctx.fillStyle = IRON;
          for (const dy of [14, h - 20]) ctx.fillRect(side < 0 ? x0 + LEAF - 4 : x0 - 6, y0 + dy, 10, 5);
        }
      }
      ctx.fillStyle = '#4b4856'; ctx.fillRect(x - WW - 15, bottom + 8, WW * 2 + 30, 8);
      ctx.fillStyle = 'rgba(200,214,250,.14)'; ctx.fillRect(x - WW - 15, bottom + 8, WW * 2 + 30, 1.6);
      ctx.fillStyle = 'rgba(0,0,0,.36)'; ctx.fillRect(x - WW - 12, bottom + 16, WW * 2 + 24, 5);
    }

    // The door: planks, iron straps, a ring, a little barred window with light behind it.
    paintLeaf() {
      const sheet = this.doorSheet(), ctx = sheet.ctx, rand = rng(911), wood = ctx.createLinearGradient(-DW, 0, DW, 0);
      wood.addColorStop(0, '#3d2616'); wood.addColorStop(1, '#2a190d');
      ctx.fillStyle = wood; ctx.fillRect(-DW, DTOP, DW * 2, GROUND - DTOP);
      for (let k = 0; k < 5; k++) {
        const x0 = -DW + k * 32;
        ctx.fillStyle = k % 2 ? 'rgba(255,214,160,.035)' : 'rgba(0,0,0,.09)'; ctx.fillRect(x0, DTOP, 32, GROUND - DTOP);
        ctx.fillStyle = 'rgba(0,0,0,.5)'; ctx.fillRect(x0 - 1, DTOP, 2, GROUND - DTOP);
        ctx.fillStyle = 'rgba(255,220,170,.06)'; ctx.fillRect(x0 + 1, DTOP, 1, GROUND - DTOP);
        ctx.strokeStyle = 'rgba(0,0,0,.24)'; ctx.lineWidth = .9;
        for (let j = 0; j < 6; j++) {
          const gx = x0 + 4 + rand() * 24, gy = DTOP + rand() * 200, len = 30 + rand() * 70;
          ctx.beginPath(); ctx.moveTo(gx, gy); ctx.quadraticCurveTo(gx + (rand() - .5) * 5, gy + len / 2, gx + (rand() - .5) * 3, gy + len); ctx.stroke();
        }
      }
      for (const y of [150, 246, 306]) {       // straps from the hinges
        ctx.fillStyle = '#14151a'; ctx.fillRect(-DW, y, 124, 9);
        ctx.beginPath(); ctx.moveTo(44, y - 4); ctx.lineTo(58, y + 4.5); ctx.lineTo(44, y + 13); ctx.closePath(); ctx.fill();
        ctx.fillStyle = 'rgba(190,204,240,.16)'; ctx.fillRect(-DW, y, 124, 1.4);
        for (let x = -DW + 12; x < 40; x += 22) { ctx.fillStyle = '#2c2f3a'; ctx.beginPath(); ctx.arc(x, y + 4.5, 2.4, 0, TAU); ctx.fill(); }
      }
      ctx.fillStyle = '#ffb658'; round(ctx, -22, 186, 44, 40, 5); ctx.fill();
      ctx.strokeStyle = '#14151a'; ctx.lineWidth = 3;
      ctx.beginPath(); for (const dx of [-11, 0, 11]) { ctx.moveTo(dx, 186); ctx.lineTo(dx, 226); } ctx.moveTo(-22, 206); ctx.lineTo(22, 206); ctx.stroke();
      ctx.lineWidth = 4.4; round(ctx, -22, 186, 44, 40, 5); ctx.stroke();
      ctx.fillStyle = '#14151a'; ctx.beginPath(); ctx.arc(50, 268, 5, 0, TAU); ctx.fill();
      ctx.strokeStyle = '#2a2c36'; ctx.lineWidth = 3.4; ctx.beginPath(); ctx.arc(50, 279, 11, 0, TAU); ctx.stroke();
      const edge = ctx.createLinearGradient(-DW, 0, DW, 0);       // the arch throws a shadow on the door
      edge.addColorStop(0, 'rgba(0,0,0,.4)'); edge.addColorStop(.14, 'rgba(0,0,0,0)'); edge.addColorStop(.86, 'rgba(0,0,0,0)'); edge.addColorStop(1, 'rgba(0,0,0,.4)');
      ctx.fillStyle = edge; ctx.fillRect(-DW, DTOP, DW * 2, GROUND - DTOP);
      return sheet;
    }

    // What is behind the door: the hall of the tavern in the light of a lamp and a hearth.
    paintInside() {
      const sheet = this.doorSheet(), ctx = sheet.ctx, hall = ctx.createRadialGradient(8, 196, 8, 0, 220, 200);
      hall.addColorStop(0, '#fff0c4'); hall.addColorStop(.4, '#f6b45c'); hall.addColorStop(1, '#8c4a1c');
      ctx.fillStyle = hall; ctx.fillRect(-DW, DTOP, DW * 2, GROUND - DTOP);
      ctx.fillStyle = 'rgba(70,32,10,.6)'; ctx.fillRect(-DW, 148, DW * 2, 9);            // a beam under the ceiling
      ctx.strokeStyle = 'rgba(60,26,8,.8)'; ctx.lineWidth = 2; ctx.beginPath(); ctx.moveTo(8, 157); ctx.lineTo(8, 180); ctx.stroke();
      const lamp = ctx.createRadialGradient(8, 188, 0, 8, 188, 34);
      lamp.addColorStop(0, 'rgba(255,255,236,1)'); lamp.addColorStop(1, 'rgba(255,236,170,0)');
      ctx.fillStyle = lamp; ctx.fillRect(-30, 150, 80, 80);
      ctx.fillStyle = 'rgba(74,34,12,.8)';
      ctx.fillRect(-DW, 216, 50, 4);                                                       // a shelf with bottles
      for (const [x, h] of [[-72, 20], [-60, 15], [-48, 22]]) { ctx.fillRect(x, 216 - h + 6, 8, h - 6); ctx.fillRect(x + 2.5, 216 - h, 3, 7); }
      const hearth = ctx.createRadialGradient(66, 296, 2, 66, 296, 64);
      hearth.addColorStop(0, 'rgba(255,150,50,.8)'); hearth.addColorStop(1, 'rgba(255,130,40,0)');
      ctx.fillStyle = hearth; ctx.fillRect(0, 230, 130, 100);
      ctx.fillStyle = 'rgba(255,226,170,.22)';                                             // the floor
      ctx.beginPath(); ctx.moveTo(-DW, 300); ctx.lineTo(DW, 300); ctx.lineTo(DW, GROUND); ctx.lineTo(-DW, GROUND); ctx.closePath(); ctx.fill();
      ctx.strokeStyle = 'rgba(90,44,14,.4)'; ctx.lineWidth = 1.2;
      for (let k = -4; k <= 4; k++) { ctx.beginPath(); ctx.moveTo(k * 14, 300); ctx.lineTo(k * 34, GROUND); ctx.stroke(); }
      ctx.fillStyle = 'rgba(46,20,7,.88)';                                                 // a table, two tankards, a guest
      ctx.fillRect(-74, 284, 96, 6); ctx.fillRect(-66, 290, 5, 34); ctx.fillRect(10, 290, 5, 34);
      ctx.fillRect(-30, 272, 9, 12); ctx.fillRect(-8, 270, 9, 14);
      ctx.beginPath(); ctx.arc(50, 250, 11, 0, TAU); ctx.fill();
      ctx.beginPath(); ctx.moveTo(29, 300); ctx.quadraticCurveTo(30, 261, 50, 262); ctx.quadraticCurveTo(70, 261, 71, 300); ctx.closePath(); ctx.fill();
      return sheet;
    }

    // ---- Paint ------------------------------------------------------------------------------------------
    // One stroke of the brush: thick paint with the marks of the bristles; while it is wet it has the
    // colour of the player.
    stroke(ctx, pts, i, wet) {
      if (pts.length < 2) return;
      this.line(pts, 6.4, PAINT, 1, ctx);
      this.line(pts.map((p, k) => ({x: p.x + 1.3 + Math.sin(k * 1.9) * .7, y: p.y + .9 + Math.cos(k * 2.3) * .7})), 1.1, 'rgb(168,150,118)', .6, ctx);
      this.line(pts.map((p, k) => ({x: p.x - 1.3 + Math.cos(k * 1.7) * .6, y: p.y - 1 + Math.sin(k * 2.1) * .6})), 1, 'rgb(255,251,238)', .55, ctx);
      if (wet > 0) this.line(pts, 6.4, this.tint[i].color, .6 * wet, ctx);
      ctx.globalAlpha = 1;
    }

    // ---- The ceremony ---------------------------------------------------------------------------------
    arrive(i, t) {
      const s = this.scene;
      s.cue(t + 380, () => s.play(v => {      // a flint is struck behind the glass
        for (let k = 0; k < 3; k++) v.noise(v.ctx.currentTime + k * .19, .05, .03, 'bandpass', 3800, 2300, .15, 3);
      }), true);
      s.cue(t + T.charge, () => s.play(v => {
        const now = v.ctx.currentTime;
        v.duckMusic();
        v.noise(now, .5, .06, 'lowpass', 280, 1300, .3);      // the lamp catches
        v.ping(1568, now + .03, .03, 1.2, .5);                // the bell over the door
        v.ping(3136, now + .03, .011, .7, .5);
        v.tlink(i, .9, .16);
      }));
      this.signCue(i, PAINT_AT, () => s.play(v => {      // the brush on the board
        for (let k = 0; k < 3; k++) v.noise(v.ctx.currentTime + k * .3, .27, .016, 'bandpass', 620, 1500, .25, 1.1);
      }));
    }

    startFinale(t) {
      const s = this.scene;
      s.cue(t + F.morph, () => s.play(v => {
        const now = v.ctx.currentTime;
        v.noise(now, .07, .06, 'lowpass', 900, 260, .2);                 // the latch
        v.noise(now + .12, 1.9, .026, 'bandpass', 360, 640, .35, 7);     // the hinges
        v.noise(now + .5, 2.6, .02, 'lowpass', 300, 900, .5);            // the hum of the hall
        for (let k = 0; k < 6; k++) v.tlink(k * 2 + 1, .2, .6 + k * .3, 1);
      }), true);
    }

    // ---- The street lives ---------------------------------------------------------------------------------
    // −1…1: it never blows evenly; now and then a gust comes.
    wind() {
      const t = this.scene.time, b = beat(t, 11000, 19);
      if (this.scene.reduced) return 0;
      return Math.sin(t / 1900) * .34 + Math.sin(t / 760) * .14 + (b.ms > 0 && b.ms < 3000 ? Math.sin(Math.PI * b.ms / 3000) * .8 * Math.sin(b.ms / 260) : 0);
    }

    // A lantern on its hook; returns where its light is.
    lantern([x, y], turn) {
      const ctx = this.ctx, top = y - 60;
      ctx.save();
      ctx.translate(x, top); ctx.rotate(turn); ctx.translate(-x, -top);
      ctx.strokeStyle = ctx.fillStyle = IRON; ctx.lineWidth = 2.6; ctx.lineCap = 'round';
      ctx.beginPath(); ctx.moveTo(x, top); ctx.lineTo(x, y - 24); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(x - 15, y - 16); ctx.lineTo(x, y - 28); ctx.lineTo(x + 15, y - 16); ctx.closePath(); ctx.fill();
      ctx.fillStyle = '#ffc76f'; ctx.fillRect(x - 10, y - 16, 20, 30);
      ctx.lineWidth = 2.4; ctx.strokeRect(x - 10, y - 16, 20, 30);
      ctx.beginPath(); ctx.moveTo(x, y - 16); ctx.lineTo(x, y + 14); ctx.stroke();
      ctx.fillStyle = IRON; ctx.fillRect(x - 13, y + 14, 26, 4);
      ctx.fillStyle = '#a9b7da'; ctx.beginPath(); ctx.moveTo(x - 14, y - 16); ctx.quadraticCurveTo(x - 6, y - 26, x, y - 31); ctx.quadraticCurveTo(x + 6, y - 26, x + 14, y - 16); ctx.quadraticCurveTo(x, y - 21, x - 14, y - 16); ctx.fill();
      ctx.restore();
      return {x: x - Math.sin(turn) * 60, y: top + Math.cos(turn) * 60};
    }

    // Guests of the tavern pass behind the little window of the door.
    behindDoor() {
      const s = this.scene, ctx = this.ctx, b = beat(s.time, 6500, 61), q = b.ms / 2600;
      if (s.reduced || q <= 0 || q >= 1) return;
      const dir = b.rand() < .5 ? -1 : 1, tall = b.rand() * 8, x = dir * mix(-40, 40, q);
      ctx.save();
      ctx.beginPath(); ctx.rect(-20, 188, 40, 36); ctx.clip();
      ctx.globalAlpha = .82; ctx.fillStyle = '#3a1806';
      ctx.beginPath(); ctx.arc(x, 204 - tall + Math.sin(s.time / 130) * 1.3, 8.5, 0, TAU); ctx.fill();
      ctx.beginPath(); ctx.ellipse(x, 230 - tall, 17, 17, 0, 0, TAU); ctx.fill();
      ctx.strokeStyle = '#14151a'; ctx.lineWidth = 3; ctx.globalAlpha = 1;
      ctx.beginPath(); for (const dx of [-11, 0, 11]) { ctx.moveTo(dx, 186); ctx.lineTo(dx, 226); } ctx.moveTo(-22, 206); ctx.lineTo(22, 206); ctx.stroke();
      ctx.restore();
    }

    // Somebody carries a candle past a window where nobody has come yet.
    candle(ages) {
      const s = this.scene, dark = ages.map((_, i) => i).filter(i => ages[i] < 0), b = beat(s.time, 5200, 83), q = b.ms / 3200;
      if (s.reduced || !dark.length || q <= 0 || q >= 1) return;
      const w = this.win[dark[Math.floor(b.rand() * dark.length)]], dir = b.rand() < .5 ? -1 : 1, ctx = this.ctx, a = Math.min(1, q * 5, (1 - q) * 5), x = w.x + dir * mix(-WW - 26, WW + 26, q), y = w.y + 22 + Math.sin(s.time / 210) * 2.4;
      ctx.save();
      arch(ctx, w.x, w.y - WH, WW, w.y + WH); ctx.clip();
      ctx.globalCompositeOperation = 'lighter';
      this.glow(this.sprites.soft.ember, x, y, 96, .62 * a); this.glow(this.sprites.glow.warm, x, y, 34, .8 * a); this.glow(this.sprites.core, x, y, 3, a);
      ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = .55 * a; ctx.fillStyle = '#05060c';      // the one who carries it
      ctx.beginPath(); ctx.arc(x - dir * 24, y - 22, 13, 0, TAU); ctx.fill();
      ctx.beginPath(); ctx.ellipse(x - dir * 27, y + 42, 25, 50, 0, 0, TAU); ctx.fill();
      ctx.restore();
      ctx.globalAlpha = 1;
      bars(ctx, w.x, w.y);
    }

    // The cat: its tail is never still, now and then it twitches an ear.
    cat(wind) {
      const s = this.scene, t = s.reduced ? 0 : s.time, ctx = this.ctx, b = beat(t, 4300, 7), twitch = b.ms > 0 && b.ms < 260 ? Math.sin(b.ms / 26) * 2.4 : 0, sweep = Math.sin(t / 900) * 9 + Math.sin(t / 370) * 4 + wind * 3;
      ctx.strokeStyle = ctx.fillStyle = '#08080d'; ctx.lineWidth = 3.8; ctx.lineCap = 'round'; ctx.globalAlpha = 1;
      ctx.beginPath(); ctx.moveTo(CAT.x + 9, CAT.y - 4); ctx.bezierCurveTo(CAT.x + 27, CAT.y - 2, CAT.x + 24 + sweep * .4, CAT.y + 12, CAT.x + 27 + sweep, CAT.y + 24 - Math.abs(sweep) * .6); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(CAT.x + 1, CAT.y - 41); ctx.lineTo(CAT.x + 8 + twitch, CAT.y - 50); ctx.lineTo(CAT.x + 9, CAT.y - 37); ctx.fill();
    }

    // A traveller goes by, sometimes with a dog. Returns where the lantern is (scene units) or null.
    passer(level) {
      const s = this.scene, ctx = this.ctx, b = beat(s.time, 34000, 2), q = b.ms / 18000, X = s.width / 2 / s.unit + 110;
      if (s.reduced || level <= 0 || q <= 0 || q >= 1) return null;
      const dir = b.rand() < .5 ? -1 : 1, pet = b.rand() < .65, x = dir * mix(-X, X, q), y = GROUND + 66, step = b.ms / 205, bob = Math.abs(Math.cos(step)) * 3, swing = Math.sin(step) * .16;
      ctx.globalAlpha = .5 * level; ctx.fillStyle = '#000';
      ctx.beginPath(); ctx.ellipse(x, y, 42, 7, 0, 0, TAU); ctx.fill();
      if (pet) { ctx.beginPath(); ctx.ellipse(x - dir * 92, y + 8, 34, 5, 0, 0, TAU); ctx.fill(); }
      ctx.globalAlpha = level;
      ctx.save(); ctx.translate(x, y - bob); ctx.scale(dir * 1.04, 1.04); traveller(ctx, step, Math.sin(b.ms / 400));
      ctx.translate(34, -100); ctx.rotate(swing);      // the lantern in the hand
      ctx.strokeStyle = IRON; ctx.lineWidth = 2; ctx.beginPath(); ctx.moveTo(0, 0); ctx.lineTo(0, 9); ctx.stroke();
      ctx.fillStyle = '#ffd68a'; ctx.fillRect(-6, 11, 12, 16); ctx.strokeRect(-6, 11, 12, 16);
      ctx.restore();
      if (pet) { ctx.save(); ctx.translate(x - dir * 92, y + 8); ctx.scale(dir, 1); dog(ctx, step); ctx.restore(); }
      ctx.globalAlpha = 1;
      return {x: x + dir * (35 - swing * 20), y: y - bob - 84};
    }

    // Snow in three depths; `front` — the flakes close to the viewer.
    snowfall(front) {
      const s = this.scene, ctx = this.ctx, t = s.reduced ? 0 : s.time / 1000, u = s.unit, W = s.width, H = s.height, at = f => {
        const y = (f.y * H + t * f.v * u) % (H + 40 * u) - 20 * u, x = (((f.x * W + t * f.v * .34 * u + Math.sin(t * .7 + f.p) * f.w * u) % (W + 40 * u)) + W + 40 * u) % (W + 40 * u) - 20 * u;
        return [x, y];
      };
      if (front) {
        for (const f of this.snow.near) { const [x, y] = at(f); this.glow(this.sprites.soft.white, x, y, f.size * u, .5); }
        return;
      }
      ctx.fillStyle = 'rgb(206,220,255)';
      for (const [list, a] of [[this.snow.far, .42], [this.snow.mid, .7]]) {
        ctx.globalAlpha = a; ctx.beginPath();
        for (const f of list) { const [x, y] = at(f), r = f.size * u; ctx.moveTo(x + r, y); ctx.arc(x, y, r, 0, TAU); }
        ctx.fill();
      }
      ctx.globalAlpha = 1;
    }

    pool(sprite, x, y, rx, ry, alpha) {
      if (alpha <= 0) return;
      this.ctx.globalAlpha = Math.min(1, alpha);
      this.ctx.drawImage(sprite, x - rx, y - ry, rx * 2, ry * 2);
    }

    draw(ft) {
      const s = this.scene, ctx = this.ctx, u = s.unit, t = s.time, reduced = s.reduced, finale = s.phase === 'finale';
      const n = s.players.length, sp = this.sprites, o = this.o;
      ctx.globalCompositeOperation = 'source-over';
      ctx.globalAlpha = 1;
      ctx.drawImage(this.back.canvas, 0, 0, s.width, s.height);
      const ages = s.players.map((_, i) => this.age(i)), signs = s.players.map((_, i) => this.signAge(i));
      const lit = ages.map(age => {
        if (age < 0) return 0;
        if (reduced) return ease((age - 300) / 700);
        const strike = age < T.charge ? .2 * clamp01((age - 380) / 80) * (Math.sin(age / 29) * .5 + .5) * (Math.sin(age / 97) > -.2 ? 1 : .15) : 0;
        return Math.max(strike, ease((age - T.charge) / 420));
      });
      const flick = k => reduced ? 0 : Math.sin(t / 91 + k * 2.3) * .5 + Math.sin(t / 233 + k * 1.1) * .5;
      const open = !finale ? 0 : reduced ? ease((ft - 1500) / 1200) : easeInOut((ft - F.morph) / F.morphLength);
      const cheer = !finale ? 0 : reduced ? ease((ft - 600) / 600) : easeOut((ft - 500) / 1100), rise = finale ? ease((ft - 300) / 3800) : 0;
      const swing = reduced ? 0 : open * 1.27, wide = Math.cos(swing);

      const wind = this.wind();
      ctx.save();
      ctx.translate(o.x, o.y); ctx.scale(u, u);
      const light = LAMPS.map((lamp, k) => this.lantern(lamp, wind * .13 + (reduced ? 0 : Math.sin(t / 640 + k * 1.4) * .045)));
      this.cat(wind);
      // The door and what is behind it.
      if (open > 0) {
        ctx.save();
        arch(ctx, 0, DTOP, DW, GROUND); ctx.clip();
        ctx.globalAlpha = clamp01(open * 1.8);
        ctx.drawImage(this.inside.canvas, -DW, DTOP, DW * 2, GROUND - DTOP);
        ctx.restore();
      }
      ctx.globalAlpha = reduced ? 1 - open : 1;
      if (ctx.globalAlpha > 0) ctx.drawImage(this.leaf.canvas, -DW, DTOP, DW * 2 * wide, GROUND - DTOP);
      if (open <= 0) this.behindDoor();
      this.candle(ages);
      ctx.globalAlpha = 1;
      if (swing > 0) {       // the leaf turns away from the light and goes dark, its edge catches the lamp
        ctx.save();
        ctx.translate(-DW, 0); ctx.scale(wide, 1); ctx.translate(DW, 0);
        arch(ctx, 0, DTOP, DW, GROUND);
        ctx.restore();
        ctx.globalAlpha = .66 * open; ctx.fillStyle = '#070302'; ctx.fill();
        ctx.globalAlpha = Math.min(1, open * 2); ctx.fillStyle = '#ffcf86';
        ctx.fillRect(-DW + DW * 2 * wide - 3, DTOP + 64, 3.4, GROUND - DTOP - 64);
      }
      // The windows: light, curtains, the guest.
      for (let i = 0; i < n; i++) {
        if (lit[i] <= 0) continue;
        const w = this.win[i], age = ages[i];
        ctx.save();
        arch(ctx, w.x, w.y - WH, WW, w.y + WH); ctx.clip();
        ctx.globalAlpha = lit[i];
        ctx.fillStyle = this.warm[i]; ctx.fillRect(w.x - WW, w.y - WH, WW * 2, WH * 2);
        ctx.fillStyle = this.tint[i].drape;
        for (const side of [-1, 1]) {
          ctx.beginPath(); ctx.moveTo(w.x + side * WW, w.y - WH); ctx.lineTo(w.x + side * 4, w.y - WH);
          ctx.quadraticCurveTo(w.x + side * (WW - 18), w.y - WH + 34, w.x + side * (WW - 21), w.y + 8); ctx.lineTo(w.x + side * WW, w.y + 26); ctx.closePath(); ctx.fill();
        }
        const up = reduced ? ease((age - 500) / 600) : easeOut((age - T.charge - 250) / 720);
        if (up > 0) {
          const sway = reduced ? 0 : Math.sin(t / 1700 + i * 1.7) * 1.6, lift = reduced ? cheer : cheer * (.9 + .1 * Math.sin(t / 380 + i * 2));
          figure(ctx, this.kind[i], w.x + sway, w.y + WH + (1 - up) * 126, w.x < 0 ? 1 : -1, lift);
        }
        ctx.restore();
        ctx.globalAlpha = 1;
        bars(ctx, w.x, w.y);
      }
      // The sign on the board: dry paint lies on its sheet, wet paint is laid stroke by stroke.
      const tips = [];
      for (let i = 0; i < n; i++) {
        if (this.baked[i] || signs[i] < (reduced ? 1700 : BAKE)) continue;
        for (const run of this.inked[i]) { this.line(run, 8.8, 'rgb(22,12,6)', .55, this.paint.edge.ctx); this.stroke(this.paint.body.ctx, run, i, 0); }
        this.baked[i] = true;
      }
      const wetRuns = [];
      for (let i = 0; i < n; i++) {
        if (this.baked[i] || signs[i] < 0) continue;
        const q = reduced ? ease((signs[i] - 500) / 900) : ease((signs[i] - PAINT_AT) / PAINT_LEN);
        if (q <= 0) continue;
        const wet = reduced ? 0 : 1 - ease((signs[i] - PAINT_AT - PAINT_LEN * .6) / (BAKE - PAINT_AT - PAINT_LEN * .6));
        for (const run of this.inked[i]) {
          const pts = partial(run, q);
          wetRuns.push([i, pts, wet]);
          if (q < 1) tips.push([i, pts[pts.length - 1]]);
        }
      }
      ctx.globalAlpha = 1;
      ctx.drawImage(this.paint.edge.canvas, -BW, BY - BH, BW * 2, BH * 2);
      for (const [, pts] of wetRuns) this.line(pts, 8.8, 'rgb(22,12,6)', .55, ctx);
      ctx.globalAlpha = 1;
      ctx.drawImage(this.paint.body.canvas, -BW, BY - BH, BW * 2, BH * 2);
      for (const [i, pts, wet] of wetRuns) this.stroke(ctx, pts, i, wet);
      const walker = this.passer(finale ? 1 - ease(ft / 900) : 1);
      ctx.restore();
      ctx.globalAlpha = 1;
      this.banks(this.mist, 1 - .5 * rise);
      this.snowfall(false);

      ctx.globalCompositeOperation = 'lighter';
      // Smoke over the chimney.
      for (let k = 0; k < 7; k++) {
        const q = ((reduced ? 0 : t / 9000) + k / 7) % 1, p = this.px(CHIMNEY.x + 70 * q + Math.sin(q * 7 + k) * 9, CHIMNEY.y - 12 - 170 * q);
        this.glow(sp.soft.white, p.x, p.y, (16 + 64 * q) * u, .075 * (1 - q) * Math.min(1, q * 7));
      }
      // The lanterns and the little window in the door.
      light.forEach((at, k) => {
        const f = flick(k + 9), p = this.px(at.x, at.y);
        this.glow(sp.soft.ember, p.x, p.y, (160 + 8 * f + 80 * rise) * u, .2 + .02 * f + .1 * rise);
        this.glow(sp.glow.warm, p.x, p.y, (32 + 2 * f + 10 * rise) * u, .9);
        this.pool(sp.soft.ember, p.x, o.y + (GROUND + 30) * u, 120 * u, 26 * u, .1 + .06 * rise);
      });
      if (walker) {
        const p = this.px(walker.x, walker.y), f = flick(21);
        this.glow(sp.soft.ember, p.x, p.y, (150 + 8 * f) * u, .34); this.glow(sp.glow.warm, p.x, p.y, 40 * u, .95); this.glow(sp.core, p.x, p.y, 3 * u, .9);
        this.pool(sp.soft.ember, p.x, o.y + (GROUND + 72) * u, 150 * u, 30 * u, .3);
      }
      const grille = this.px(0, 206);
      this.glow(sp.glow.warm, grille.x, grille.y, (40 + 3 * flick(4)) * u, .4 * (1 - open));
      // The windows shine on the wall and on the street.
      for (let i = 0; i < n; i++) {
        if (lit[i] <= 0) continue;
        const p = this.at[i], since = ages[i] - T.charge, burst = reduced || since < 0 || since > T.settle ? 0 : 1 - easeOut(since / T.settle);
        const gold = finale ? this.goldAt(i, ft) : {flare: 0, hold: 0}, f = flick(i);
        this.glow(sp.soft.ember, p.x, p.y, (184 + 8 * f + 50 * rise) * u, (.25 + .03 * f) * lit[i]);
        this.glow(this.tint[i].glow, p.x, p.y, (112 + 130 * burst) * u, (.22 + .5 * burst) * lit[i] * (1 - gold.hold * .6));
        if (burst > 0) {
          this.glow(sp.glow.warm, p.x, p.y, (70 + 150 * burst) * u, burst * .8);
          this.glow(sp.spike, p.x, p.y, (60 + 200 * burst) * u, burst * .8);
        }
        this.pool(sp.soft.ember, p.x, o.y + (GROUND + 34) * u, 150 * u, 30 * u, lit[i] * (this.win[i].y > 0 ? .17 : .08));
        if (gold.flare > 0 || gold.hold > 0) {
          this.glow(sp.glow.gold, p.x, p.y, (90 + 110 * gold.flare) * u, Math.max(gold.flare * .9, gold.hold * .4));
          if (!reduced) this.glow(sp.spikeGold, p.x, p.y, (60 + 80 * gold.flare) * u, gold.flare * .6);
        }
      }
      // The spark: from the window to the board, then it is the tip of the brush.
      for (let i = 0; i < n; i++) {
        const fly = (signs[i] - FLY_AT) / FLY_LEN;
        if (reduced || signs[i] < 0 || fly <= 0 || fly >= 1) continue;
        const from = this.win[i], to = this.arc[i].to, dx = to.x - from.x, dy = to.y - from.y, len = Math.hypot(dx, dy) || 1;
        for (let j = 13; j >= 0; j--) {
          const q = easeInOut(clamp01(fly - j * .014)), bend = Math.sin(Math.PI * q) * this.arc[i].bend;
          const p = this.px(mix(from.x, to.x, q) - dy / len * bend, mix(from.y, to.y, q) + dx / len * bend);
          this.glow(this.tint[i].glow, p.x, p.y, (24 - j * 1.4) * u, (1 - j / 14) * .8);
          if (!j) this.glow(sp.core, p.x, p.y, 3.2 * u, 1);
        }
      }
      tips.forEach(([i, m]) => {
        if (reduced) return;
        const p = this.px(m.x, m.y);
        this.glow(this.tint[i].glow, p.x, p.y, 26 * u, .95);
        this.glow(sp.core, p.x, p.y, 2.6 * u, 1);
      });
      // The door is open: light pours out on the steps and the street.
      if (open > 0) {
        const d = this.px(0, 236), named = 1 - .6 * ease((ft - F.title + 300) / 900);
        this.glow(sp.soft.ember, d.x, d.y, (260 + 340 * open) * u, .3 * open);
        this.glow(sp.soft.gold, d.x, d.y - 150 * u, (110 + 60 * open) * u, .12 * open);
        ctx.save();
        ctx.translate(o.x, o.y); ctx.scale(u, u);
        ctx.globalAlpha = 1;
        for (const [spread, a] of [[1, .2], [1.4, .12], [1.9, .07]]) {
          const g = ctx.createLinearGradient(0, GROUND - 4, 0, GROUND + 330);
          g.addColorStop(0, `rgba(255,190,104,${(a * open).toFixed(3)})`); g.addColorStop(.12, `rgba(255,190,104,${(a * open * named).toFixed(3)})`); g.addColorStop(1, 'rgba(255,190,104,0)');
          ctx.fillStyle = g;
          ctx.beginPath(); ctx.moveTo(-DW, GROUND - 4); ctx.lineTo(DW, GROUND - 4); ctx.lineTo(DW + 250 * spread, GROUND + 330); ctx.lineTo(-DW - 250 * spread, GROUND + 330); ctx.closePath(); ctx.fill();
        }
        ctx.restore();
      }
      this.snowfall(true);
      // Dust in the light, and the eyes of the cat.
      const alive = Math.min(1, s.lit.size / 3) * .8 + .2 + rise;
      for (const m of this.motes) {
        const p = this.px(m.x + (reduced ? 0 : Math.sin(t / 2600 + m.p) * 14), m.y - (reduced ? 0 : (t / 1000 * m.v) % 60));
        this.glow(sp.glow.warm, p.x, p.y, m.size * 3 * u, (reduced ? .16 : .1 + .12 * Math.sin(t / 1400 + m.p)) * alive);
      }
      const blink = reduced ? 1 : (t % 5200 < 160 ? 0 : 1), eyes = this.px(CAT.x, CAT.y - 35);
      for (const dx of [-3.4, 3.4]) this.glow(sp.glow.gold, eyes.x + dx * u, eyes.y, 3.6 * u, .9 * blink);
      // The gold gathers on the board.
      const gilt = finale ? ease((ft - F.trace) / 1600) : 0;
      if (gilt > 0) { const b = this.px(0, BY); this.glow(sp.soft.gold, b.x, b.y, 300 * u, .2 * gilt); }
      ctx.globalCompositeOperation = 'source-over';
      ctx.globalAlpha = 1;
      if (finale) this.goldSign(ft, p => this.place(p), .94, true);
      for (let i = 0; i < n; i++) s.customLabel(i, this.anchors[i], ft);
      ctx.globalCompositeOperation = 'source-over';
      ctx.globalAlpha = 1;
    }

    destroy() { this.scene.title.style.top = ''; this.scene.title.style.textShadow = ''; }
  }

  Scene.registerIntro('tavern', {name: 'Ночная таверна', label: 'Окна участников', create: scene => new TavernIntro(scene)});
})();
