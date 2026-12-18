/* Room «Длинный стол»: a long table in a tavern, laid for the party. Every player has a place: a tall chair
   upholstered in the player's colour, a candle, a plate and a glass tankard. The light of the finale lights
   the candle. With every division of the tutorial the tankard fills by one mark; the medallion on the chair
   shows what the player is doing, the name is on a plaque on the table's apron. A fight sticks a dagger into
   the board, loot piles coins by the plate, a rest lets steam rise from the food. When the player is ready,
   the foam runs over the rim and the campaign sign glows in the medallion. */
(function () {
  'use strict';
  const Scene = window.RitualScene, kit = Scene.kit;
  const {TAU, HUES, clamp01, ease, easeOut, mix, rng, canvas} = kit;
  const FAR = 70, NEAR = 178, LIP = 190, APRON = 262, FLOOR = 368, BEAM = -356;      // the table: far and near edge of its top, the foot of the board's edge, the foot of the apron; the floor; the beam on the wall
  const MUG = {w: 26, top: 29.5, h: 96, base: 10, wall: 4};                          // the tankard: half-width at the foot and at the rim, height, thick bottom, glass
  const ALE = -MUG.base + (-MUG.h + 5 + MUG.base) * .9;                               // how high the ale stands in a full tankard
  const rgb = (c, k = 1, to = [0, 0, 0], w = 0) => `rgb(${c.map((v, j) => Math.round(Math.max(0, Math.min(255, mix(v * k, to[j], w))))).join(',')})`;
  const poly = (ctx, pts) => { ctx.beginPath(); ctx.moveTo(pts[0], pts[1]); for (let j = 2; j < pts.length; j += 2) ctx.lineTo(pts[j], pts[j + 1]); ctx.closePath(); ctx.fill(); };
  const oval = (ctx, x, y, rx, ry, turn = 0) => { ctx.beginPath(); ctx.ellipse(x, y, rx, ry, turn, 0, TAU); ctx.fill(); };
  const mugHalf = y => mix(MUG.w, MUG.top, clamp01(-y / MUG.h));
  // The tankard between two heights (0 is its foot, up is negative), `inset` from the glass.
  const mugPath = (ctx, y0, y1, inset) => { ctx.beginPath(); ctx.moveTo(-mugHalf(y0) + inset, y0); ctx.lineTo(mugHalf(y0) - inset, y0); ctx.lineTo(mugHalf(y1) - inset, y1); ctx.lineTo(-mugHalf(y1) + inset, y1); ctx.closePath(); };

  class TableRoom extends kit.RoomBase {
    constructor(scene) {
      super(scene, 'table');
      const rand = rng(6113 + scene.players.length);
      this.tint = scene.players.map((_, i) => kit.softSprite(HUES[i % HUES.length]));
      this.motes = Array.from({length: 26}, () => ({x: (rand() * 2 - 1) * 760, y: rand(), v: .008 + rand() * .012, p: rand() * TAU, s: .5 + rand()}));
      this.bubbles = Array.from({length: 6}, () => ({x: rand() * 2 - 1, p: rand(), v: .7 + rand() * .6}));
    }

    arrange() {
      const s = this.scene, n = s.players.length, u = s.unit;
      const pitch = this.pitch = Math.min(230, 1440 / n), K = this.K = Math.min(1, pitch / 200);
      this.xs = s.players.map((_, i) => (i - (n - 1) / 2) * pitch);
      this.half = n * pitch / 2 + 40;                       // half the table at its far edge
      this.k = u * s.ratio;
      this.crest = FAR - 322 * K;                           // the medallions on the chairs
      this.flames = this.xs.map(x => ({x, y: FAR + 30 - 50 * K}));
      this.mugs = this.xs.map(x => ({x: x - 48 * K, y: NEAR - 16}));
      this.plates = this.xs.map(x => ({x: x + 46 * K, y: NEAR - 24}));
      this.back = this.paintBack();
      this.shine = this.paintShine();
      this.shade = canvas(Math.max(2, Math.ceil(s.width / 4)), Math.max(2, Math.ceil(s.height / 4)));
      this.anchors = this.flames.map(f => this.px(f.x, f.y));
      this.nodes.forEach((node, i) => {
        const card = this.px(this.xs[i], LIP + 9), crest = this.px(this.xs[i], this.crest), size = 32 * K * u;
        this.put(node.card, card.x, card.y, (pitch - 32) * u);
        this.put(node.icon, crest.x, crest.y - size / 2, size);
      });
    }

    // ---- Painted once -------------------------------------------------------------------------------
    // The room as the candles see it: the wall, the chairs, the table and all that stands on it but the ale.
    paintBack() {
      const s = this.scene, u = s.unit, sheet = this.sheet(), ctx = sheet.ctx, rand = rng(4421), K = this.K, n = s.players.length;
      const X = s.width / 2 / u + 2, Y = s.height / 2 / u + 2, W0 = this.half, W1 = W0 + 26;
      ctx.save();
      ctx.translate(s.cx, s.cy); ctx.scale(u, u);
      // The wall: plaster between dark timbers.
      const wall = ctx.createLinearGradient(0, -Y, 0, FAR);
      wall.addColorStop(0, '#4a3620'); wall.addColorStop(1, '#98744a');
      ctx.fillStyle = wall; ctx.fillRect(-X, -Y, X * 2, Y + FLOOR);
      for (let j = 0; j < 170; j++) {
        const x = (rand() * 2 - 1) * X, y = mix(-Y, FLOOR, rand()), r = 18 + rand() * 70, blot = ctx.createRadialGradient(x, y, 1, x, y, r);
        blot.addColorStop(0, rand() < .55 ? 'rgba(0,0,0,.08)' : 'rgba(255,230,190,.05)'); blot.addColorStop(1, 'rgba(0,0,0,0)');
        ctx.fillStyle = blot; ctx.fillRect(x - r, y - r, r * 2, r * 2);
      }
      const timber = (x, y, w, h) => {
        const up = h > w, wood = up ? ctx.createLinearGradient(x, 0, x + w, 0) : ctx.createLinearGradient(0, y, 0, y + h);
        wood.addColorStop(0, '#2a1a0d'); wood.addColorStop(.3, '#5c3b1f'); wood.addColorStop(.7, '#472d17'); wood.addColorStop(1, '#1e1208');
        ctx.fillStyle = wood; ctx.fillRect(x, y, w, h);
        ctx.strokeStyle = 'rgba(0,0,0,.26)'; ctx.lineWidth = 1;
        for (let j = 0; j < 5; j++) {
          const f = .14 + rand() * .72;
          ctx.beginPath();
          if (up) { ctx.moveTo(x + w * f, y); ctx.lineTo(x + w * f + (rand() - .5) * 3, y + h); } else { ctx.moveTo(x, y + h * f); ctx.lineTo(x + w, y + h * f + (rand() - .5) * 3); }
          ctx.stroke();
        }
      };
      for (let x = -950; x <= 950; x += 380) {
        timber(x - 16, -Y, 32, Y + FLOOR);
        for (const y of [BEAM + 9, BEAM + 23]) { ctx.fillStyle = '#140c05'; oval(ctx, x, y, 3, 3); ctx.fillStyle = 'rgba(255,220,170,.16)'; oval(ctx, x - .8, y - .8, 1.1, 1.1); }
      }
      timber(-X, BEAM, X * 2, 32);
      const loft = ctx.createLinearGradient(0, BEAM + 32, 0, BEAM + 60);
      loft.addColorStop(0, 'rgba(0,0,0,.45)'); loft.addColorStop(1, 'rgba(0,0,0,0)');
      ctx.fillStyle = loft; ctx.fillRect(-X, BEAM + 32, X * 2, 28);
      ctx.fillStyle = 'rgba(0,0,0,.3)'; ctx.fillRect(-X, -Y, X * 2, Y + BEAM);
      // The floor: boards that run to the one who looks.
      const floor = ctx.createLinearGradient(0, FLOOR, 0, Y);
      floor.addColorStop(0, '#463019'); floor.addColorStop(1, '#1f140a');
      ctx.fillStyle = floor; ctx.fillRect(-X, FLOOR, X * 2, Y - FLOOR);
      ctx.strokeStyle = 'rgba(0,0,0,.42)'; ctx.lineWidth = 1.4;
      for (let c = -18; c <= 18; c++) { ctx.beginPath(); ctx.moveTo(c * 84, FLOOR); ctx.lineTo(c * 84 * (Y - FLOOR + 250) / 250, Y); ctx.stroke(); }
      for (let c = -18; c <= 18; c++) { const y = FLOOR + 12 + rand() * (Y - FLOOR - 16), f = (y - FLOOR + 250) / 250; ctx.beginPath(); ctx.moveTo(c * 84 * f, y); ctx.lineTo((c + 1) * 84 * f, y); ctx.stroke(); }
      ctx.fillStyle = '#2a1a0d'; ctx.fillRect(-X, FLOOR - 15, X * 2, 15);
      ctx.fillStyle = 'rgba(255,220,170,.14)'; ctx.fillRect(-X, FLOOR - 15, X * 2, 1.4);
      // Casks by the wall where the table leaves room for them.
      if (W1 + 152 <= X) for (const side of [-1, 1]) this.paintCask(ctx, side * (W1 + 84), FLOOR + 22, 132, 206);
      // The dark under the table, the legs of the chairs in it.
      const under = ctx.createLinearGradient(0, APRON, 0, FLOOR + 40);
      under.addColorStop(0, 'rgba(6,4,2,.9)'); under.addColorStop(.75, 'rgba(6,4,2,.74)'); under.addColorStop(1, 'rgba(6,4,2,0)');
      ctx.fillStyle = under; ctx.fillRect(-W1 + 10, LIP, W1 * 2 - 20, FLOOR + 40 - LIP);
      ctx.fillStyle = '#1b1108';
      for (const x of this.xs) for (const side of [-1, 1]) ctx.fillRect(x + side * 50 * K - 5 * K, APRON, 10 * K, FLOOR - APRON - 2);
      // The chairs behind the table.
      this.xs.forEach((x, i) => this.paintChair(ctx, x, i));
      // The table: trestles, the top, the edge of the board, the apron.
      for (const side of [-1, 1]) {
        const lx = side * (W1 - 104), leg = ctx.createLinearGradient(lx - 36, 0, lx + 36, 0);
        leg.addColorStop(0, '#1f1308'); leg.addColorStop(.36, '#5c3b1f'); leg.addColorStop(.7, '#3a2413'); leg.addColorStop(1, '#170d05');
        ctx.fillStyle = leg; ctx.fillRect(lx - 36, APRON - 4, 72, FLOOR + 10 - APRON);
        const foot = ctx.createLinearGradient(0, FLOOR - 4, 0, FLOOR + 16);
        foot.addColorStop(0, '#5c3b1f'); foot.addColorStop(1, '#1f1308');
        ctx.fillStyle = foot; ctx.fillRect(lx - 62, FLOOR - 4, 124, 20);
        ctx.fillStyle = 'rgba(0,0,0,.5)'; oval(ctx, lx, FLOOR + 20, 84, 7);
      }
      const top = ctx.createLinearGradient(0, FAR, 0, NEAR);
      top.addColorStop(0, '#7d5530'); top.addColorStop(1, '#ab7741');
      ctx.fillStyle = top; poly(ctx, [-W0, FAR, W0, FAR, W1, NEAR, -W1, NEAR]);
      ctx.save();
      ctx.beginPath(); ctx.moveTo(-W0, FAR); ctx.lineTo(W0, FAR); ctx.lineTo(W1, NEAR); ctx.lineTo(-W1, NEAR); ctx.closePath(); ctx.clip();
      for (let j = 0; j < 90; j++) {                        // the grain
        const y = mix(FAR + 2, NEAR - 2, rand()), x = (rand() * 2 - 1) * W1, len = 60 + rand() * 260;
        ctx.strokeStyle = `rgba(52,26,8,${(.08 + rand() * .15).toFixed(3)})`; ctx.lineWidth = .8 + rand();
        ctx.beginPath(); ctx.moveTo(x, y); ctx.quadraticCurveTo(x + len / 2, y + (rand() - .5) * 4, x + len, y + (rand() - .5) * 2); ctx.stroke();
      }
      for (let j = 0; j < 7; j++) {                         // knots
        const x = (rand() * 2 - 1) * W0, y = mix(FAR + 10, NEAR - 10, rand()), r = 4 + rand() * 5;
        ctx.fillStyle = 'rgba(46,22,6,.42)'; oval(ctx, x, y, r, r * .36);
        ctx.strokeStyle = 'rgba(46,22,6,.3)'; ctx.lineWidth = 1; ctx.beginPath(); ctx.ellipse(x, y, r * 1.9, r * .7, 0, 0, TAU); ctx.stroke();
      }
      const seams = [0, .3, .63, 1].map(f => mix(FAR, NEAR, f));
      for (let j = 1; j < 3; j++) {
        ctx.fillStyle = 'rgba(0,0,0,.42)'; ctx.fillRect(-W1, seams[j], W1 * 2, 1.4);
        ctx.fillStyle = 'rgba(255,224,176,.14)'; ctx.fillRect(-W1, seams[j] + 1.4, W1 * 2, 1);
      }
      for (let j = 0; j < 3; j++) for (let x = -W1 + 120 + rand() * 300; x < W1; x += 330 + rand() * 260) { ctx.fillStyle = 'rgba(0,0,0,.34)'; ctx.fillRect(x, seams[j], 1.3, seams[j + 1] - seams[j]); }
      const back = ctx.createLinearGradient(0, FAR, 0, FAR + 26);          // the chairs keep the light from the far edge
      back.addColorStop(0, 'rgba(0,0,0,.38)'); back.addColorStop(1, 'rgba(0,0,0,0)');
      ctx.fillStyle = back; ctx.fillRect(-W1, FAR, W1 * 2, 26);
      ctx.restore();
      const edge = ctx.createLinearGradient(0, NEAR, 0, LIP);
      edge.addColorStop(0, '#b98247'); edge.addColorStop(.22, '#8c5e33'); edge.addColorStop(1, '#5c3a1c');
      ctx.fillStyle = edge; ctx.fillRect(-W1, NEAR, W1 * 2, LIP - NEAR);
      ctx.fillStyle = 'rgba(255,228,180,.34)'; ctx.fillRect(-W1, NEAR, W1 * 2, 1.4);
      for (let x = -W1 + rand() * 60; x < W1; x += 22 + rand() * 60) { ctx.fillStyle = 'rgba(40,20,6,.2)'; ctx.fillRect(x, NEAR + 2, 1, LIP - NEAR - 3); }
      const apron = ctx.createLinearGradient(0, LIP, 0, APRON);
      apron.addColorStop(0, '#3a2413'); apron.addColorStop(.22, '#50331c'); apron.addColorStop(1, '#2e1c0e');
      ctx.fillStyle = apron; ctx.fillRect(-W1 + 16, LIP, (W1 - 16) * 2, APRON - LIP);
      const lip = ctx.createLinearGradient(0, LIP, 0, LIP + 13);
      lip.addColorStop(0, 'rgba(0,0,0,.6)'); lip.addColorStop(1, 'rgba(0,0,0,0)');
      ctx.fillStyle = lip; ctx.fillRect(-W1 + 16, LIP, (W1 - 16) * 2, 13);
      ctx.fillStyle = 'rgba(0,0,0,.5)'; ctx.fillRect(-W1 + 16, APRON - 2.4, (W1 - 16) * 2, 2.4);
      // A plaque for every name.
      for (const x of this.xs) {
        const w = this.pitch - 20, x0 = x - w / 2, y0 = LIP + 7, h = APRON - LIP - 13, r = 7;
        const plate = () => { ctx.beginPath(); ctx.moveTo(x0 + r, y0); ctx.lineTo(x0 + w - r, y0); ctx.quadraticCurveTo(x0 + w, y0, x0 + w, y0 + r); ctx.lineTo(x0 + w, y0 + h - r); ctx.quadraticCurveTo(x0 + w, y0 + h, x0 + w - r, y0 + h); ctx.lineTo(x0 + r, y0 + h); ctx.quadraticCurveTo(x0, y0 + h, x0, y0 + h - r); ctx.lineTo(x0, y0 + r); ctx.quadraticCurveTo(x0, y0, x0 + r, y0); ctx.closePath(); };
        const dark = ctx.createLinearGradient(0, y0, 0, y0 + h);
        dark.addColorStop(0, '#1c1108'); dark.addColorStop(1, '#2a1a0d');
        ctx.fillStyle = dark; plate(); ctx.fill();
        ctx.strokeStyle = 'rgba(190,150,74,.78)'; ctx.lineWidth = 1.4; plate(); ctx.stroke();
        for (const [dx, dy] of [[9, 9], [w - 9, 9], [9, h - 9], [w - 9, h - 9]]) { ctx.fillStyle = '#d9b25a'; oval(ctx, x0 + dx, y0 + dy, 1.9, 1.9); ctx.fillStyle = 'rgba(255,246,214,.7)'; oval(ctx, x0 + dx - .6, y0 + dy - .6, .7, .7); }
      }
      // The places: a candle, a plate with bread and cheese, the glass of the tankard.
      this.xs.forEach((x, i) => { this.paintCandle(ctx, x, FAR + 30); this.paintPlate(ctx, this.plates[i].x, this.plates[i].y, i); this.paintGlass(ctx, this.mugs[i].x, this.mugs[i].y); });
      ctx.restore();
      return sheet;
    }

    paintCask(ctx, cx, foot, w, h) {
      const half = f => w * (.4 + .34 * f * (1 - f));
      ctx.fillStyle = 'rgba(0,0,0,.5)'; oval(ctx, cx, foot, w * .5, 9);
      const staves = ctx.createLinearGradient(cx - w * .5, 0, cx + w * .5, 0);
      staves.addColorStop(0, '#241408'); staves.addColorStop(.32, '#7a5230'); staves.addColorStop(.62, '#553619'); staves.addColorStop(1, '#1c1006');
      ctx.fillStyle = staves; ctx.beginPath(); ctx.moveTo(cx - w * .4, foot - h); ctx.quadraticCurveTo(cx - w * .57, foot - h / 2, cx - w * .4, foot); ctx.lineTo(cx + w * .4, foot); ctx.quadraticCurveTo(cx + w * .57, foot - h / 2, cx + w * .4, foot - h); ctx.closePath(); ctx.fill();
      ctx.strokeStyle = 'rgba(0,0,0,.3)'; ctx.lineWidth = 1.2;
      for (const f of [-.3, -.19, -.07, .05, .17, .29]) { ctx.beginPath(); ctx.moveTo(cx + f * w, foot - h); ctx.quadraticCurveTo(cx + f * w * 1.42, foot - h / 2, cx + f * w, foot); ctx.stroke(); }
      for (const f of [.1, .34, .66, .9]) {
        const y = foot - h * f, hw = half(f), iron = ctx.createLinearGradient(cx - hw, 0, cx + hw, 0);
        iron.addColorStop(0, '#1a1a1c'); iron.addColorStop(.32, '#8e8e90'); iron.addColorStop(.6, '#4a4a4c'); iron.addColorStop(1, '#141416');
        ctx.fillStyle = iron; ctx.fillRect(cx - hw, y - 5, hw * 2, 10);
        ctx.fillStyle = 'rgba(0,0,0,.4)'; ctx.fillRect(cx - hw, y + 5, hw * 2, 2);
      }
      ctx.fillStyle = '#5a3c20'; oval(ctx, cx, foot - h, w * .4, 9);
      ctx.strokeStyle = 'rgba(0,0,0,.45)'; ctx.lineWidth = 1.4; ctx.beginPath(); ctx.ellipse(cx, foot - h, w * .4, 9, 0, 0, TAU); ctx.stroke();
      ctx.fillStyle = '#2a1a0c'; oval(ctx, cx - w * .08, foot - h * .5, 6, 6);          // the bung
      ctx.fillStyle = 'rgba(255,220,170,.2)'; oval(ctx, cx - w * .08 - 1.6, foot - h * .5 - 1.6, 2, 2);
    }

    // A tall chair: turned posts, an arched head that holds the medallion, a cushion of the player's colour.
    paintChair(ctx, x, i) {
      const K = this.K, c = HUES[i % HUES.length];
      ctx.save();
      ctx.translate(x, FAR); ctx.scale(K, K);
      const head = () => { ctx.beginPath(); ctx.moveTo(-47, -256); ctx.lineTo(-47, -292); ctx.bezierCurveTo(-47, -342, -30, -370, 0, -370); ctx.bezierCurveTo(30, -370, 47, -342, 47, -292); ctx.lineTo(47, -256); ctx.quadraticCurveTo(0, -284, -47, -256); ctx.closePath(); };
      ctx.fillStyle = 'rgba(0,0,0,.34)'; ctx.fillRect(-70, -300, 140, 316);          // the chair keeps the light from the wall
      ctx.fillStyle = '#5a3a1e'; ctx.fillRect(-47, -282, 94, 298);
      for (const side of [-1, 1]) {
        const post = ctx.createLinearGradient(side * 45, 0, side * 61, 0);
        post.addColorStop(0, '#a87644'); post.addColorStop(.45, '#70492a'); post.addColorStop(1, '#2e1c0e');
        ctx.fillStyle = post; ctx.fillRect(side > 0 ? 45 : -61, -296, 16, 312);
        ctx.fillStyle = '#2e1c0e';
        for (const y of [-258, -252, -58, -52]) ctx.fillRect(side > 0 ? 44 : -62, y, 18, 3);
        ctx.fillRect(side * 53 - 8, -299, 16, 4);
        const knob = ctx.createRadialGradient(side * 53 - 3, -311, 1, side * 53, -308, 10.5);
        knob.addColorStop(0, '#c08a52'); knob.addColorStop(1, '#4a2e17');
        ctx.fillStyle = knob; oval(ctx, side * 53, -308, 10, 10);
      }
      const arch = ctx.createLinearGradient(0, -370, 0, -256);
      arch.addColorStop(0, '#b07c48'); arch.addColorStop(.5, '#74502c'); arch.addColorStop(1, '#4e3219');
      ctx.fillStyle = arch; head(); ctx.fill();
      ctx.strokeStyle = 'rgba(0,0,0,.5)'; ctx.lineWidth = 1.4; head(); ctx.stroke();
      ctx.strokeStyle = 'rgba(255,228,180,.34)'; ctx.lineWidth = 1.3; ctx.beginPath(); ctx.moveTo(-45, -292); ctx.bezierCurveTo(-45, -340, -29, -368, 0, -368); ctx.bezierCurveTo(29, -368, 45, -340, 45, -292); ctx.stroke();
      ctx.strokeStyle = 'rgba(0,0,0,.3)'; ctx.lineWidth = 1.2; ctx.beginPath(); ctx.moveTo(-40, -268); ctx.lineTo(-40, -292); ctx.bezierCurveTo(-40, -336, -26, -362, 0, -362); ctx.bezierCurveTo(26, -362, 40, -336, 40, -292); ctx.lineTo(40, -268); ctx.stroke();
      const rail = ctx.createLinearGradient(0, -30, 0, -12);
      rail.addColorStop(0, '#8a5e34'); rail.addColorStop(1, '#4e3219');
      ctx.fillStyle = rail; ctx.fillRect(-47, -30, 94, 18);
      // the cushion
      const cushion = () => { ctx.beginPath(); ctx.moveTo(-36, -38); ctx.lineTo(-36, -250); ctx.quadraticCurveTo(0, -274, 36, -250); ctx.lineTo(36, -38); ctx.closePath(); };
      const velvet = ctx.createLinearGradient(0, -264, 0, -38);
      velvet.addColorStop(0, rgb(c, .32)); velvet.addColorStop(1, rgb(c, .8));
      ctx.fillStyle = velvet; cushion(); ctx.fill();
      const round = ctx.createLinearGradient(-36, 0, 36, 0);
      round.addColorStop(0, 'rgba(0,0,0,.46)'); round.addColorStop(.26, 'rgba(0,0,0,0)'); round.addColorStop(.74, 'rgba(0,0,0,0)'); round.addColorStop(1, 'rgba(0,0,0,.46)');
      ctx.fillStyle = round; cushion(); ctx.fill();
      ctx.save();
      cushion(); ctx.clip();
      const knots = [];
      for (let r = 0; r < 9; r++) for (const kx of r % 2 ? [-17, 17] : [-34, 0, 34]) knots.push([kx, -256 + r * 28]);
      for (const [kx, ky] of knots) for (const side of [-1, 1]) {
        ctx.strokeStyle = 'rgba(0,0,0,.26)'; ctx.lineWidth = 1.4; ctx.beginPath(); ctx.moveTo(kx, ky); ctx.lineTo(kx + side * 17, ky + 28); ctx.stroke();
        ctx.strokeStyle = 'rgba(255,255,255,.08)'; ctx.lineWidth = 1; ctx.beginPath(); ctx.moveTo(kx + 1.4, ky + 1); ctx.lineTo(kx + side * 17 + 1.4, ky + 29); ctx.stroke();
      }
      for (const [kx, ky] of knots) { ctx.fillStyle = rgb(c, .26); oval(ctx, kx, ky, 2.6, 2.6); ctx.fillStyle = 'rgba(255,255,255,.32)'; oval(ctx, kx - .8, ky - .8, .9, .9); }
      ctx.restore();
      ctx.strokeStyle = 'rgba(0,0,0,.5)'; ctx.lineWidth = 1.8; cushion(); ctx.stroke();
      for (let y = -246; y <= -44; y += 14.4) for (const side of [-1, 1]) { ctx.fillStyle = '#d9b25a'; oval(ctx, side * 40.4, y, 1.9, 1.9); ctx.fillStyle = 'rgba(255,246,214,.7)'; oval(ctx, side * 40.4 - .6, y - .6, .7, .7); }
      // the medallion
      const disc = ctx.createRadialGradient(-8, -332, 3, 0, -322, 30);
      disc.addColorStop(0, '#9a6a3c'); disc.addColorStop(1, '#3e2613');
      ctx.fillStyle = disc; oval(ctx, 0, -322, 29, 29);
      ctx.strokeStyle = 'rgba(0,0,0,.5)'; ctx.lineWidth = 1.3; ctx.beginPath(); ctx.arc(0, -322, 29, 0, TAU); ctx.stroke();
      ctx.strokeStyle = '#d0a850'; ctx.lineWidth = 2; ctx.beginPath(); ctx.arc(0, -322, 25, 0, TAU); ctx.stroke();
      const well = ctx.createRadialGradient(0, -328, 4, 0, -322, 23.5);
      well.addColorStop(0, '#150d06'); well.addColorStop(1, '#2c1c0e');
      ctx.fillStyle = well; oval(ctx, 0, -322, 23.5, 23.5);
      ctx.strokeStyle = 'rgba(0,0,0,.55)'; ctx.lineWidth = 2.2; ctx.beginPath(); ctx.arc(0, -322, 22.5, Math.PI * 1.05, Math.PI * 1.95); ctx.stroke();
      ctx.restore();
    }

    paintCandle(ctx, x, y) {
      ctx.save();
      ctx.translate(x, y); ctx.scale(this.K, this.K);
      ctx.fillStyle = 'rgba(0,0,0,.4)'; oval(ctx, 4, 3, 22, 6);
      const brass = ctx.createLinearGradient(-18, 0, 18, 0);
      brass.addColorStop(0, '#6a4a16'); brass.addColorStop(.4, '#e6c064'); brass.addColorStop(1, '#5a3c10');
      ctx.fillStyle = brass; oval(ctx, 0, 0, 18, 5.4);
      ctx.fillStyle = '#4a3410'; oval(ctx, 0, -1.2, 12.5, 3.3);
      ctx.fillStyle = brass; ctx.fillRect(-8, -9, 16, 8);
      oval(ctx, 0, -9, 8, 2.2);
      const wax = ctx.createLinearGradient(-6.5, 0, 6.5, 0);
      wax.addColorStop(0, '#cdb98e'); wax.addColorStop(.42, '#fff4da'); wax.addColorStop(1, '#bfa97c');
      ctx.fillStyle = wax; ctx.fillRect(-6.5, -45, 13, 37);
      ctx.fillStyle = '#fff8e6'; oval(ctx, 0, -45, 6.5, 2);
      ctx.fillStyle = '#efe0b8'; ctx.beginPath(); ctx.moveTo(2, -45); ctx.quadraticCurveTo(9, -38, 5, -27); ctx.quadraticCurveTo(3, -35, 2, -45); ctx.fill();
      ctx.fillStyle = '#1d140b'; ctx.fillRect(-.8, -51, 1.6, 6);
      ctx.restore();
    }

    paintPlate(ctx, x, y, i) {
      ctx.save();
      ctx.translate(x, y); ctx.scale(this.K, this.K);
      ctx.fillStyle = 'rgba(0,0,0,.4)'; oval(ctx, 5, 4, 46, 12.5);
      const pewter = ctx.createLinearGradient(-44, 0, 44, 0);
      pewter.addColorStop(0, '#66645e'); pewter.addColorStop(.36, '#cbc7bb'); pewter.addColorStop(1, '#504d47');
      ctx.fillStyle = pewter; oval(ctx, 0, 0, 44, 12.5);
      ctx.fillStyle = '#817d74'; oval(ctx, 0, .8, 31, 8);
      ctx.strokeStyle = 'rgba(255,255,255,.4)'; ctx.lineWidth = 1.2; ctx.beginPath(); ctx.ellipse(0, 0, 43, 11.8, 0, Math.PI * 1.05, Math.PI * 1.6); ctx.stroke();
      const flip = i % 2 ? -1 : 1;                          // neighbours are served a little differently
      ctx.scale(flip, 1);
      const apple = ctx.createRadialGradient(4, -27, 1, 7, -23, 10);
      apple.addColorStop(0, '#f27a62'); apple.addColorStop(1, '#8a1c18');
      ctx.fillStyle = apple; oval(ctx, 7, -23, 9.4, 9);
      ctx.strokeStyle = '#3a2412'; ctx.lineWidth = 1.4; ctx.beginPath(); ctx.moveTo(7, -31); ctx.quadraticCurveTo(8, -36, 11, -37); ctx.stroke();
      const loaf = ctx.createRadialGradient(-15, -15, 2, -10, -9, 25);
      loaf.addColorStop(0, '#dea052'); loaf.addColorStop(.7, '#a8672a'); loaf.addColorStop(1, '#6a3c12');
      ctx.fillStyle = loaf; oval(ctx, -10, -9, 22, 13.5, -.08);
      ctx.strokeStyle = 'rgba(246,210,146,.78)'; ctx.lineWidth = 1.8; ctx.lineCap = 'round';
      for (const dx of [-9, 0, 9]) { ctx.beginPath(); ctx.moveTo(-15 + dx, -19); ctx.quadraticCurveTo(-10 + dx, -13, -9 + dx, -6); ctx.stroke(); }
      ctx.fillStyle = '#c4942a'; poly(ctx, [9, 0, 35, -2, 35, -12, 9, -8]);
      ctx.fillStyle = '#f2cf5e'; poly(ctx, [9, -8, 35, -12, 21, -21]);
      ctx.fillStyle = '#a2761a'; oval(ctx, 17, -5, 2.1, 1.8); oval(ctx, 27, -7, 1.6, 1.5); oval(ctx, 22, -14, 1.7, 1.1);
      ctx.restore();
    }

    // The glass of a tankard, empty, as it stands on the table; its shine is laid over the ale every frame.
    paintGlass(ctx, x, y) {
      ctx.save();
      ctx.translate(x, y); ctx.scale(this.K, this.K);
      ctx.fillStyle = 'rgba(0,0,0,.42)'; oval(ctx, 6, 2, 37, 7.5);
      ctx.lineCap = 'round';
      ctx.strokeStyle = 'rgba(170,192,204,.56)'; ctx.lineWidth = 9;
      ctx.beginPath(); ctx.moveTo(-MUG.top + 2, -75); ctx.bezierCurveTo(-64, -80, -64, -22, -MUG.w - 1, -25); ctx.stroke();
      ctx.strokeStyle = 'rgba(255,255,255,.42)'; ctx.lineWidth = 2;
      ctx.beginPath(); ctx.moveTo(-MUG.top - 3, -78); ctx.bezierCurveTo(-63, -82, -66, -40, -52, -30); ctx.stroke();
      const glass = ctx.createLinearGradient(-MUG.top, 0, MUG.top, 0);
      glass.addColorStop(0, 'rgba(214,230,238,.36)'); glass.addColorStop(.2, 'rgba(214,230,238,.12)'); glass.addColorStop(.8, 'rgba(214,230,238,.09)'); glass.addColorStop(1, 'rgba(214,230,238,.32)');
      ctx.fillStyle = glass; mugPath(ctx, 0, -MUG.h, 0); ctx.fill();
      ctx.fillStyle = 'rgba(224,238,246,.3)'; mugPath(ctx, 0, -MUG.base, 0); ctx.fill();
      ctx.restore();
    }

    // What lies on the glass before the ale: facets, a mark for every division, the shine, the rim.
    paintShine() {
      const K = this.K, k = this.k, N = this.scene.segments, sheet = canvas(Math.max(2, Math.ceil(150 * K * k)), Math.max(2, Math.ceil(140 * K * k))), ctx = sheet.getContext('2d');
      ctx.setTransform(k * K, 0, 0, k * K, 92 * K * k, 122 * K * k);
      for (let j = -2; j <= 2; j++) {
        ctx.strokeStyle = j % 2 ? 'rgba(255,255,255,.14)' : 'rgba(0,0,0,.1)'; ctx.lineWidth = 1;
        ctx.beginPath(); ctx.moveTo(j * 10.5, -MUG.base - 3); ctx.lineTo(j * 11.6, -MUG.h + 14); ctx.stroke();
      }
      ctx.strokeStyle = 'rgba(255,255,255,.44)'; ctx.lineWidth = 1.1;
      for (let j = 1; j <= N; j++) {
        const y = mix(-MUG.base, ALE, j / N), hw = mugHalf(y) - MUG.wall;
        ctx.beginPath(); ctx.moveTo(hw - (j === N ? 13 : 7), y); ctx.lineTo(hw - 1.5, y); ctx.stroke();
      }
      const shine = ctx.createLinearGradient(0, -MUG.h, 0, 0);
      shine.addColorStop(0, 'rgba(255,255,255,.64)'); shine.addColorStop(1, 'rgba(255,255,255,.12)');
      ctx.fillStyle = shine; ctx.beginPath(); ctx.moveTo(-22, -MUG.h + 11); ctx.quadraticCurveTo(-18.5, -MUG.h + 7, -15.5, -MUG.h + 11); ctx.lineTo(-13.5, -17); ctx.quadraticCurveTo(-16, -13.5, -19, -17); ctx.closePath(); ctx.fill();
      ctx.fillStyle = 'rgba(255,214,150,.4)'; ctx.fillRect(17.5, -MUG.h + 14, 2.6, MUG.h - 34);
      ctx.strokeStyle = 'rgba(232,242,250,.52)'; ctx.lineWidth = 1.5; mugPath(ctx, 0, -MUG.h, 0); ctx.stroke();
      ctx.strokeStyle = 'rgba(255,255,255,.72)'; ctx.lineWidth = 1.8; ctx.beginPath(); ctx.ellipse(0, -MUG.h, MUG.top, 4.6, 0, 0, TAU); ctx.stroke();
      ctx.strokeStyle = 'rgba(255,255,255,.3)'; ctx.lineWidth = 1.2; ctx.beginPath(); ctx.moveTo(-MUG.w + 3, -MUG.base); ctx.lineTo(MUG.w - 3, -MUG.base); ctx.stroke();
      return sheet;
    }

    // ---- Every frame --------------------------------------------------------------------------------
    flame(ctx, x, y, size, sway) {
      ctx.globalAlpha = 1; ctx.fillStyle = 'rgb(255,176,78)';
      ctx.beginPath(); ctx.moveTo(x - size * .5, y); ctx.quadraticCurveTo(x - size * .66 + sway, y - size * .9, x + sway * 1.7, y - size * 2); ctx.quadraticCurveTo(x + size * .66 + sway, y - size * .9, x + size * .5, y); ctx.quadraticCurveTo(x, y + size * .34, x - size * .5, y); ctx.fill();
      ctx.fillStyle = 'rgb(255,240,186)';
      ctx.beginPath(); ctx.moveTo(x - size * .25, y); ctx.quadraticCurveTo(x - size * .3 + sway * .6, y - size * .55, x + sway, y - size * 1.2); ctx.quadraticCurveTo(x + size * .3 + sway * .6, y - size * .55, x + size * .25, y); ctx.fill();
    }

    // The ale of player i: it rises mark by mark, bubbles climb in it; when the player is ready the foam runs over.
    ale(ctx, i, w, t) {
      const m = this.mugs[i], K = this.K, reduced = this.scene.reduced, foot = -MUG.base, top = mix(foot, ALE, w.share);
      ctx.save();
      ctx.translate(m.x, m.y); ctx.scale(K, K);
      if (w.share > .004) {
        const body = ctx.createLinearGradient(0, top, 0, foot), heart = ctx.createLinearGradient(-MUG.w, 0, MUG.w, 0);
        body.addColorStop(0, 'rgb(255,198,74)'); body.addColorStop(1, 'rgb(188,108,20)');
        heart.addColorStop(0, 'rgba(110,54,0,.38)'); heart.addColorStop(.46, 'rgba(255,238,170,.3)'); heart.addColorStop(1, 'rgba(110,54,0,.32)');
        ctx.globalAlpha = .95 * w.lit;
        ctx.fillStyle = body; mugPath(ctx, foot, top, MUG.wall); ctx.fill();
        ctx.fillStyle = heart; mugPath(ctx, foot, top, MUG.wall); ctx.fill();
        if (!reduced && foot - top > 12) for (const b of this.bubbles) {
          const q = ((t / 2600 * b.v + b.p + i * .37) % 1 + 1) % 1, y = mix(foot - 3, top + 5, q);
          ctx.globalAlpha = .6 * Math.sin(Math.PI * q) * w.lit; ctx.fillStyle = 'rgb(255,244,206)';
          oval(ctx, b.x * (mugHalf(y) - MUG.wall - 4) + Math.sin(q * 9 + b.p * 20) * 1.6, y, 1.25, 1.25);
        }
        const head = mix(Math.min(7, (foot - top) * .5), top + MUG.h - 2, top < ALE + 4 ? w.ready : 0);      // a thin head; in a full tankard of a ready player it stands to the rim
        ctx.globalAlpha = w.lit; ctx.fillStyle = 'rgb(255,246,224)'; mugPath(ctx, top + .6, top - head, MUG.wall); ctx.fill();
        ctx.fillStyle = 'rgba(206,160,84,.5)'; mugPath(ctx, top + 1.6, top + .2, MUG.wall); ctx.fill();
      }
      ctx.restore();
      ctx.globalAlpha = .3 + .7 * w.lit;
      ctx.drawImage(this.shine, m.x - 92 * K, m.y - 122 * K, 150 * K, 140 * K);
      if (w.ready > 0) {
        const r = w.ready;
        ctx.save();
        ctx.translate(m.x, m.y); ctx.scale(K, K);
        ctx.globalAlpha = w.lit; ctx.fillStyle = 'rgb(255,247,228)';
        ctx.beginPath(); ctx.moveTo(-14, -MUG.h + 2); ctx.lineTo(-14, -MUG.h + 24 * r); ctx.quadraticCurveTo(-14, -MUG.h + 4 + 28 * r, -9.5, -MUG.h + 4 + 28 * r); ctx.quadraticCurveTo(-5, -MUG.h + 4 + 28 * r, -5, -MUG.h + 24 * r); ctx.lineTo(-5, -MUG.h + 2); ctx.closePath(); ctx.fill();
        ctx.beginPath(); ctx.moveTo(9, -MUG.h + 2); ctx.lineTo(9, -MUG.h + 10 * r); ctx.quadraticCurveTo(9, -MUG.h + 3 + 12 * r, 12.5, -MUG.h + 3 + 12 * r); ctx.quadraticCurveTo(16, -MUG.h + 3 + 12 * r, 16, -MUG.h + 10 * r); ctx.lineTo(16, -MUG.h + 2); ctx.closePath(); ctx.fill();
        for (const [dx, dy, rr] of [[-25, 4, 6.4], [23, 4, 6.8], [-16, -3, 9.6], [12, -4, 10.4], [-3, -8, 12.4]]) oval(ctx, dx, -MUG.h + mix(8, dy, r), rr * r, rr * r);
        ctx.fillStyle = 'rgba(214,176,112,.5)';
        for (const [dx, dy, rr] of [[-16, 2, 6], [12, 1, 6.6], [-3, -1, 8]]) { ctx.beginPath(); ctx.arc(dx, -MUG.h + mix(8, dy, r), rr * r, Math.PI * .15, Math.PI * .85); ctx.fill(); }
        ctx.restore();
      }
      ctx.globalAlpha = 1;
    }

    paint(ctx, t) {
      const s = this.scene, u = s.unit, sp = this.sprites, reduced = s.reduced, n = s.players.length, N = s.segments, K = this.K;
      const left = this.leaving(), boost = left < 0 ? 0 : ease(left / 2200);
      const flick = j => reduced ? 0 : Math.sin(t / 89 + j * 2.3) * .5 + Math.sin(t / 227 + j * 1.1) * .5;
      const seen = s.players.map((_, i) => {
        const lit = this.lit(i), ready = this.readiness(i);
        return {lit, ready, share: this.level(i) / N, f: flick(i), fight: this.mood(i, 'fight') * lit, loot: this.mood(i, 'loot') * lit, rest: this.mood(i, 'rest') * lit,
          power: lit * (.84 + .16 * ready + .3 * boost)};
      });
      ctx.drawImage(this.back.canvas, 0, 0, s.width, s.height);
      // The dark: everything the candles do not reach.
      const shade = this.shade, dctx = shade.getContext('2d'), q = shade.width / s.width;
      dctx.globalCompositeOperation = 'source-over'; dctx.globalAlpha = 1;
      dctx.fillStyle = 'rgba(5,3,3,.95)'; dctx.fillRect(0, 0, shade.width, shade.height);
      dctx.globalCompositeOperation = 'destination-out';
      const hole = (x, y, r, a) => { if (a <= 0 || r <= 0) return; const p = this.px(x, y); dctx.globalAlpha = Math.min(1, a); dctx.drawImage(sp.soft.white, (p.x - r * u) * q, (p.y - r * u) * q, r * 2 * u * q, r * 2 * u * q); };
      hole(0, 60, 1200, .14 + .28 * boost);
      for (let i = 0; i < n; i++) {
        const w = seen[i], f = this.flames[i];
        hole(f.x, f.y + 24 * K, 320 * K * (1 + .03 * w.f), .9 * w.power);
        hole(f.x, f.y - 90 * K, 250 * K, .5 * w.power);
        hole(f.x, this.crest, 84 * K, .5 * w.lit + .36 * w.ready);
        hole(f.x, LIP + 36, 160 * K, .56 * w.lit);
        hole(f.x, FLOOR + 50, 250 * K, .4 * w.power);
      }
      ctx.globalAlpha = 1;
      ctx.drawImage(shade, 0, 0, s.width, s.height);
      ctx.save();
      ctx.translate(s.cx, s.cy); ctx.scale(u, u);
      for (let i = 0; i < n; i++) {
        const w = seen[i], x = this.xs[i], f = this.flames[i], m = this.mugs[i], p = this.plates[i];
        this.ale(ctx, i, w, t);
        if (w.lit <= 0) continue;
        // moods: a dagger in the board, coins by the plate, steam over the food
        if (w.fight > 0) {
          const beat = reduced ? 0 : Math.pow(Math.max(0, Math.sin(t / 620 + i * 1.7)), 6), red = .5 + .5 * Math.sin(t / 160 + i);
          ctx.fillStyle = 'rgba(0,0,0,.5)'; ctx.globalAlpha = w.fight; oval(ctx, x + 2 * K, NEAR - 9, 8 * K, 2.4 * K);
          ctx.save();
          ctx.translate(x + 2 * K, NEAR - 9 - (1 - w.fight) * 34); ctx.scale(K, K); ctx.rotate(-.24 + (reduced ? 0 : Math.sin(t / 38) * .05 * beat));
          const steel = ctx.createLinearGradient(-4.5, 0, 4.5, 0);
          steel.addColorStop(0, '#f2f6f8'); steel.addColorStop(.5, '#b9c3ca'); steel.addColorStop(.52, '#7f8b94'); steel.addColorStop(1, '#5d6870');
          ctx.fillStyle = steel; poly(ctx, [-4.6, -36, 4.6, -36, 3, 0, -3, 0]);
          ctx.fillStyle = '#c9a24a'; ctx.fillRect(-14, -40.5, 28, 5.4);
          ctx.fillStyle = '#f1d68a'; ctx.fillRect(-14, -40.5, 28, 1.4);
          ctx.fillStyle = '#3b2414'; ctx.fillRect(-3.8, -61, 7.6, 21);
          ctx.fillStyle = 'rgba(0,0,0,.4)'; for (let j = 0; j < 4; j++) ctx.fillRect(-3.8, -58 + j * 5, 7.6, 1.4);
          ctx.fillStyle = '#c9a24a'; oval(ctx, 0, -64, 4.8, 4.8);
          ctx.restore();
          ctx.globalAlpha = 1; ctx.globalCompositeOperation = 'lighter';
          this.glow(sp.soft.red, x, NEAR - 40, 150 * K, (.16 + .1 * (reduced ? .5 : red)) * w.fight);
          this.glow(sp.spike, x + 11 * K, NEAR - 46 * K, 46 * beat * K, beat * w.fight);
          ctx.globalCompositeOperation = 'source-over';
        }
        if (w.loot > 0) {
          ctx.save();
          ctx.translate(x + 2 * K, NEAR - 8); ctx.scale(K * (.6 + .4 * w.loot), K * (.6 + .4 * w.loot)); ctx.globalAlpha = w.loot;
          ctx.fillStyle = 'rgba(0,0,0,.4)'; oval(ctx, 3, 3, 24, 5);
          const coin = (cx, cy) => { ctx.fillStyle = '#9c6e16'; oval(ctx, cx, cy + 1.6, 9.4, 3.6); ctx.fillStyle = '#e4b444'; oval(ctx, cx, cy, 9.4, 3.6); ctx.fillStyle = '#ffe79a'; oval(ctx, cx - 1.6, cy - .7, 5.4, 1.7); };
          coin(12, 2); coin(17, -4); coin(2, 5);
          for (let j = 0; j < 5; j++) coin(-9 + (j % 2) * .8, 1 - j * 3.6);
          ctx.fillStyle = '#4fc9d4'; poly(ctx, [21, -15, 27, -9, 21, -1, 15, -9]);
          ctx.fillStyle = '#b6f3f6'; poly(ctx, [21, -15, 24, -9, 21, -7, 18, -9]);
          ctx.restore();
          ctx.globalCompositeOperation = 'lighter';
          for (let j = 0; j < 3; j++) {
            const tw = reduced ? (j ? 0 : .5) : Math.pow(Math.max(0, Math.sin(t / 640 + j * 2.1 + i)), 6);
            this.glow(sp.spikeGold, x + [-7, 19, 14][j] * K, NEAR - [26, 18, 12][j] * K, 26 * tw * K, tw * w.loot);
          }
          this.glow(sp.soft.gold, x, NEAR - 20, 90 * K, .16 * w.loot);
          ctx.globalCompositeOperation = 'source-over';
        }
        if (w.rest > 0) for (let j = 0; j < 3; j++) {
          const q2 = reduced ? .5 : ((t / 2800 + j / 3 + i * .23) % 1 + 1) % 1, bx = p.x + (j - 1) * 14 * K, by = p.y - 30 * K;
          const wisp = Array.from({length: 8}, (_, e) => ({x: bx + Math.sin(e * .8 + q2 * 6 + j * 2) * 7 * K * (e / 7), y: by - (q2 * 34 + e * 7) * K}));
          this.line(wisp, 3.6 * K, 'rgb(255,244,226)', .26 * Math.sin(Math.PI * q2) * w.rest);
        }
        // the candle
        const size = (7 + 1.8 * w.ready + 3.4 * boost) * K * w.lit * (1 + .08 * w.f);
        ctx.globalCompositeOperation = 'lighter';
        this.glow(sp.soft.ember, f.x, f.y - size, 170 * K + 10 * w.f, .2 * w.power);
        this.glow(this.tint[i], x, FAR - 150 * K, 190 * K, .1 * w.power);
        this.glow(sp.glow.warm, f.x, f.y - size * .8, size * 4.2, .8 * w.lit);
        this.flame(ctx, f.x, f.y, size, w.f * 1.4 * K);
        this.glow(sp.core, f.x + w.f * .6, f.y - size * .5, size * .36, w.lit);
        if (w.share > .02) this.glow(sp.soft.gold, m.x, m.y - 44 * K, 62 * K, (.1 + .1 * w.ready) * w.share * w.lit);       // the candle shines through the ale
        // the light that has just landed on the wick
        const since = this.landedFor(i);
        if (since >= 0 && since < 1500 && !reduced) {
          const fl = 1 - easeOut(since / 1500);
          this.glow(sp.glow.white, f.x, f.y - 6, 20 + 90 * fl, fl);
          this.glow(sp.spike, f.x, f.y - 6, 40 + 150 * fl, .8 * fl);
        }
        // ready: gold over the foam, the campaign sign in the medallion
        if (w.ready > 0) {
          const r = 23 * K, beat = 1 + (reduced ? 0 : .08 * Math.sin(t / 1500 + i)) + .3 * boost;
          this.glow(sp.glow.gold, m.x, m.y - 96 * K, 46 * K * beat, .34 * w.ready);
          for (let j = 0; j < 2; j++) {
            const tw = reduced ? (j ? 0 : .5) : Math.pow(Math.max(0, Math.sin(t / 760 + j * 2.6 + i * 1.3)), 8);
            this.glow(sp.spikeGold, m.x + (j ? 14 : -12) * K, m.y - (j ? 104 : 98) * K, 30 * tw * K, tw * w.ready);
          }
          this.glow(sp.glow.gold, x, this.crest, r * 2.6 * beat, .46 * w.ready);
          ctx.globalCompositeOperation = 'source-over';
          for (const run of this.signPaths(x, this.crest, r * 1.3)) this.line(run, r * .19, 'rgb(40,22,6)', .9 * w.ready);
          for (const run of this.signPaths(x, this.crest, r * 1.3)) this.line(run, r * .11, 'rgb(244,196,92)', w.ready);
          ctx.globalCompositeOperation = 'lighter';
          for (const run of this.signPaths(x, this.crest, r * 1.3)) this.line(run, r * .036, 'rgb(255,248,226)', .9 * w.ready);
        }
        // the party sets out: sparks rise from the tankards
        if (boost > 0 && !reduced) for (let e = 0; e < 4; e++) {
          const q2 = ((t / 1900 + e / 4 + i * .31) % 1 + 1) % 1;
          this.glow(sp.glow.gold, m.x + Math.sin(q2 * 7 + e * 1.9) * 18 * K, m.y - (100 + q2 * 150) * K, 3.6, Math.sin(Math.PI * q2) * .9 * boost);
        }
        ctx.globalCompositeOperation = 'source-over';
      }
      // Dust in the candlelight.
      ctx.globalCompositeOperation = 'lighter';
      const alive = seen.reduce((sum, w) => sum + w.power, 0) / n;
      for (const mote of this.motes) {
        const y = mix(FAR, -330, ((mote.y + (reduced ? 0 : t / 1000 * mote.v)) % 1 + 1) % 1), x = mote.x + (reduced ? 0 : Math.sin(t / 2700 + mote.p) * 20);
        this.glow(sp.glow.warm, x, y, mote.s * 2.4, (reduced ? .12 : .08 + .1 * Math.sin(t / 1200 + mote.p)) * Math.min(1, alive * 1.2));
      }
      ctx.restore();
    }
  }

  Scene.registerRoom('table', {name: 'Длинный стол', create: scene => new TableRoom(scene)});
})();
