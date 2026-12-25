/* Свитки-приглашения: рисунок-фрагмент и слова на свитке зависят от заставки сбора. Здесь только данные и SVG,
   без сцены — страница печати не грузит сцены телевизора. Геометрия знака — в ritual-signs.js.

   Фрагмент — это то, что игрок потом узнает на телевизоре: его звезда, его стёкла, его обрывок карты. Если сложить
   все свитки, фрагменты сойдутся в целую фигуру, а в финале она станет знаком кампании. У каждого знака фигура
   своя, поэтому знак и заставку выбирают до печати свитков. */
(function () {
  'use strict';
  const S = window.RitualSigns;
  const INK = '#1d1812', FADED = '#7d6f52', PAPER = '#fbf6e8';
  const n1 = n => Math.round(n * 10) / 10;
  const scrolls = {};

  // Созвездие: звезда этого места — крупная, от неё короткие отрезки рёбер к соседям; остальные звёзды — точками.
  scrolls.stars = {
    lead: 'Небо ждёт тебя. Войди — и твоя звезда зажжётся.', caption: 'Твоя звезда', label: 'Фрагмент созвездия',
    draw(count, sign, seat) {
      const fig = S.figure(count, sign);
      if (!fig) return '';
      const k = 280 / Math.max(...fig.stars.map(s => Math.hypot(s.x, s.y)));
      const P = fig.stars.map(s => ({x: s.x * k, y: s.y * k})), me = P[seat];
      let h = '';
      for (const e of fig.edges) {
        if (e[0] !== seat && e[1] !== seat) continue;
        const o = P[e[0] === seat ? e[1] : e[0]], d = Math.hypot(o.x - me.x, o.y - me.y), t = Math.min(.5, 150 / d);
        h += `<line x1="${n1(me.x)}" y1="${n1(me.y)}" x2="${n1(me.x + (o.x - me.x) * t)}" y2="${n1(me.y + (o.y - me.y) * t)}" stroke="${INK}" stroke-width="8" stroke-linecap="round"/>`;
      }
      P.forEach((s, j) => { if (j !== seat) h += `<circle cx="${n1(s.x)}" cy="${n1(s.y)}" r="11" fill="none" stroke="${FADED}" stroke-width="4"/>`; });
      let star = '';
      for (let n = 0; n < 16; n++) {
        const a = n * Math.PI / 8, r = n % 2 ? 15 : n % 4 ? 42 : 78;
        star += (n ? 'L' : 'M') + n1(me.x + Math.sin(a) * r) + ' ' + n1(me.y - Math.cos(a) * r);
      }
      return h + `<path d="${star}Z" fill="${INK}"/><circle cx="${n1(me.x)}" cy="${n1(me.y)}" r="8" fill="${PAPER}"/>`;
    }
  };

  const outline = poly => poly.map((p, k) => (k ? 'L' : 'M') + n1(p.x) + ' ' + n1(p.y)).join('') + 'Z';

  // Витраж: круглое окно, свинцовая сетка — тонко; стёкла этого места залиты, в них — его камень.
  scrolls.glass = {
    lead: 'Тёмное окно ждёт света. Войди — и твои стёкла загорятся.', caption: 'Твои стёкла', label: 'Фрагмент витража',
    draw(count, sign, seat) {
      const made = S.layout(sign, count), G = window.RitualGeo;
      if (!made || !G) return '';
      const glass = G.glass(made, 300, .88), me = glass.stars[seat];
      let mine = '', rest = '';
      for (const cell of glass.cells) { if (cell.owner === seat) mine += outline(cell.poly); else rest += outline(cell.poly); }
      return `<path d="${rest}" fill="none" stroke="${FADED}" stroke-width="1.6" stroke-linejoin="round"/>`
        + `<path d="${mine}" fill="${INK}" stroke="${PAPER}" stroke-width="3" stroke-linejoin="round"/>`
        + `<circle r="304" fill="none" stroke="${INK}" stroke-width="8"/><circle r="316" fill="none" stroke="${FADED}" stroke-width="2"/>`
        + `<circle cx="${n1(me.x)}" cy="${n1(me.y)}" r="14" fill="${PAPER}" stroke="${INK}" stroke-width="4"/><circle cx="${n1(me.x)}" cy="${n1(me.y)}" r="5" fill="${INK}"/>`;
    }
  };

  const open = line => line.map((p, k) => (k ? 'L' : 'M') + n1(p.x) + ' ' + n1(p.y)).join('');

  // Разорванная карта: обрывок этого места — крупно, со своей частью знака и печатью; остальные — пунктиром.
  scrolls.map = {
    lead: 'Карта разорвана на части. Принеси свой обрывок — без него её не сложить.', caption: 'Твой обрывок', label: 'Обрывок карты',
    draw(count, sign, seat) {
      const made = S.layout(sign, count), G = window.RitualGeo;
      if (!made || !G) return '';
      const torn = G.torn(made, 318, 246, .9), me = torn.stars[seat];
      let h = '';
      torn.pieces.forEach((piece, j) => {
        if (j !== seat) h += `<path d="${outline(piece.poly)}" fill="none" stroke="${FADED}" stroke-width="2" stroke-dasharray="7 6" stroke-linejoin="round"/>`;
      });
      h += `<path d="${outline(torn.pieces[seat].poly)}" fill="${PAPER}" stroke="${INK}" stroke-width="5" stroke-linejoin="round"/>`;
      for (const run of G.fragments(made, p => ({x: p.x * .9, y: (p.y + 2) * .9}))[seat]) {
        h += `<path d="${open(run)}" fill="none" stroke="${INK}" stroke-width="7" stroke-linecap="round" stroke-linejoin="round"/>`;
      }
      return h + `<circle cx="${n1(me.x)}" cy="${n1(me.y)}" r="17" fill="${INK}"/><circle cx="${n1(me.x)}" cy="${n1(me.y)}" r="10" fill="none" stroke="${PAPER}" stroke-width="2.5"/>`
        + `<circle cx="${n1(me.x)}" cy="${n1(me.y)}" r="3.5" fill="${PAPER}"/>`;
    }
  };

  // Круг призыва: двойное кольцо — пунктиром, дуга этого места и его часть знака — жирно; вокруг камни, его — с руной.
  scrolls.circle = {
    lead: 'Камни спят, и круг не горит. Войди — и твоя руна проснётся.', caption: 'Твой камень', label: 'Фрагмент круга призыва',
    draw(count, sign, seat) {
      const made = S.layout(sign, count), G = window.RitualGeo;
      if (!made || !G) return '';
      const all = G.stones(made), me = all[seat], cy = 34, on = p => ({x: p.x * .58, y: cy + (p.y + 2) * .58});
      const arc = (r, a0, a1) => { const out = []; for (let n = 0; n <= 40; n++) { const a = a0 + (a1 - a0) * n / 40; out.push({x: Math.cos(a) * r, y: cy + Math.sin(a) * r}); } return open(out); };
      let h = `<circle cy="${cy}" r="218" fill="none" stroke="${FADED}" stroke-width="2.4" stroke-dasharray="8 7"/><circle cy="${cy}" r="188" fill="none" stroke="${FADED}" stroke-width="2" stroke-dasharray="8 7"/>`;
      h += `<path d="${arc(218, me.from, me.to)}" fill="none" stroke="${INK}" stroke-width="8" stroke-linecap="round"/><path d="${arc(188, me.from, me.to)}" fill="none" stroke="${INK}" stroke-width="5" stroke-linecap="round"/>`;
      for (const run of G.fragments(made, on)[seat]) h += `<path d="${open(run)}" fill="none" stroke="${INK}" stroke-width="7" stroke-linecap="round" stroke-linejoin="round"/>`;
      // камни стоят венцом, как в финале на телевизоре
      const rock = 'M-19 0L-22 -34L-16 -64L-3 -78L14 -66L21 -32L19 0Z';
      all.forEach((s, j) => {
        const at = `translate(${n1(Math.cos(s.a) * 230)} ${n1(cy + Math.sin(s.a) * 230)}) rotate(${n1(s.a * 180 / Math.PI + 90)}) scale(${j === seat ? 1.34 : 1.12})`;
        if (j !== seat) { h += `<path transform="${at}" d="${rock}" fill="none" stroke="${FADED}" stroke-width="2.4" stroke-linejoin="round"/>`; return; }
        const rune = G.stoneRune(j).map(run => run.map(([x, y], k) => (k ? 'L' : 'M') + n1(x * 1.9) + ' ' + n1(y * 1.9 - 35)).join('')).join('');
        h += `<g transform="${at}"><path d="${rock}" fill="${INK}" stroke="${INK}" stroke-width="5" stroke-linejoin="round"/><path d="${rune}" fill="none" stroke="${PAPER}" stroke-width="4.5" stroke-linecap="round" stroke-linejoin="round"/></g>`;
      });
      return h;
    }
  };

  // Ночная таверна: вывеска — крупно, со своей частью знака; под ней фасад, где своё окно залито и светится.
  scrolls.tavern = {
    lead: 'В таверне ждут. Зажги свет в своём окне — и на вывеске проступит твоя часть знака.', caption: 'Твоё окно', label: 'Вывеска и окно таверны',
    draw(count, sign, seat) {
      const made = S.layout(sign, count), G = window.RitualGeo;
      if (!made || !G) return '';
      const front = G.tavern(made), on = p => ({x: p.x * .72, y: -98 + (p.y + 2) * .72});
      let h = `<path d="M-232 -306H232M-127 -306V-282M127 -306V-282" fill="none" stroke="${INK}" stroke-width="5" stroke-linecap="round"/>`
        + `<rect x="-195" y="-282" width="390" height="368" rx="32" fill="none" stroke="${INK}" stroke-width="5"/>`;
      for (const line of G.lines(made, on, 8)) h += `<path d="${open(line)}" fill="none" stroke="${FADED}" stroke-width="2.4" stroke-dasharray="7 7" stroke-linecap="round"/>`;
      for (const run of G.fragments(made, on)[seat]) h += `<path d="${open(run)}" fill="none" stroke="${INK}" stroke-width="8" stroke-linecap="round" stroke-linejoin="round"/>`;
      // фасад: стена, крыша, вывеска, дверь, окна
      const fx = x => n1(x * .3), fy = y => n1(222 + y * .28);
      h += `<path d="M-234 ${fy(-330)}L-226 ${fy(-402)}H226L234 ${fy(-330)}Z" fill="none" stroke="${FADED}" stroke-width="2.4" stroke-linejoin="round"/>`
        + `<rect x="${fx(-745)}" y="${fy(-330)}" width="${n1(745 * .6)}" height="${n1(660 * .28)}" fill="none" stroke="${FADED}" stroke-width="2.4"/>`
        + `<rect x="${fx(-184)}" y="${fy(-278)}" width="${n1(368 * .3)}" height="${n1(348 * .28)}" rx="7" fill="none" stroke="${FADED}" stroke-width="2.4"/>`
        + `<path d="M-24 ${fy(330)}V${fy(190)}a24 24 0 0 1 48 0V${fy(330)}" fill="none" stroke="${FADED}" stroke-width="2.4"/>`;
      const pane = (w, mine) => {
        const x = w.x * .3, y = 222 + w.y * .28;
        return `<path d="M${n1(x - 17)} ${n1(y + 21)}V${n1(y - 4)}a17 17 0 0 1 34 0V${n1(y + 21)}Z" fill="${mine ? INK : 'none'}" stroke="${mine ? INK : FADED}" stroke-width="${mine ? 4 : 2.4}" stroke-linejoin="round"/>`;
      };
      for (const w of front.shut) h += pane(w, false) + `<path d="M${n1(w.x * .3 - 17)} ${n1(222 + w.y * .28 + 6)}h34" stroke="${FADED}" stroke-width="2.4"/>`;
      front.windows.forEach((w, j) => { if (j !== seat) h += pane(w, false); });
      const me = front.windows[seat], mx = me.x * .3, my = 222 + me.y * .28;
      let rays = '';
      for (let n = 0; n < 10; n++) { const a = n * Math.PI / 5 + .3; rays += `M${n1(mx + Math.cos(a) * 30)} ${n1(my + Math.sin(a) * 34)}L${n1(mx + Math.cos(a) * 40)} ${n1(my + Math.sin(a) * 45)}`; }
      return h + `<path d="${rays}" stroke="${INK}" stroke-width="3.4" stroke-linecap="round"/>` + pane(me, true);
    }
  };

  // Сигнальные огни: горы с башнями — тонко; своя башня с огнём — жирно, от неё пунктир к своему месту в знаке.
  scrolls.beacons = {
    lead: 'Огни на вершинах ещё не горят. Зажги свой — и над горами проступит твоя часть знака.', caption: 'Твой огонь', label: 'Сигнальный огонь и знак',
    draw(count, sign, seat) {
      const made = S.layout(sign, count), G = window.RitualGeo;
      if (!made || !G) return '';
      const on = p => ({x: p.x * .84, y: -118 + (p.y + 2) * .84}), stars = made.pts.map(p => on({x: p.sx, y: p.sy}));
      const fires = G.beacons(made).map(f => ({x: f.x * .47, y: 150 + f.y * .5, layer: f.layer})), me = fires[seat];
      let h = '';
      for (let layer = 0; layer < 3; layer++) {       // три гряды: вершины с огнями и седловины между ними
        const row = fires.filter(f => f.layer === layer).sort((a, b) => a.x - b.x), low = 196 + layer * 40;
        let d = `M-320 ${low}`;
        for (const f of row) d += `L${n1(f.x - 46)} ${low}L${n1(f.x)} ${n1(f.y)}L${n1(f.x + 46)} ${low}`;
        h += `<path d="${d}L320 ${low}" fill="none" stroke="${FADED}" stroke-width="2.4" stroke-linejoin="round"/>`;
      }
      const tower = (f, mine) => `<path d="M${n1(f.x - 6)} ${n1(f.y)}V${n1(f.y - 17)}h-2v-5h16v5h-2V${n1(f.y)}Z" fill="${mine ? INK : PAPER}" stroke="${mine ? INK : FADED}" stroke-width="${mine ? 3 : 2.4}" stroke-linejoin="round"/>`;
      fires.forEach((f, j) => { if (j !== seat) h += tower(f, false); });
      stars.forEach((p, j) => { if (j !== seat) h += `<circle cx="${n1(p.x)}" cy="${n1(p.y)}" r="9" fill="none" stroke="${FADED}" stroke-width="3"/>`; });
      const star = stars[seat], top = me.y - 44;
      h += `<path d="M${n1(me.x)} ${n1(top - 8)}Q${n1(me.x + (star.x - me.x) * .1)} ${n1(star.y + (top - star.y) * .3)} ${n1(star.x)} ${n1(star.y + 20)}" fill="none" stroke="${INK}" stroke-width="3" stroke-dasharray="3 9" stroke-linecap="round"/>`;
      for (const run of G.fragments(made, on)[seat]) h += `<path d="${open(run)}" fill="none" stroke="${INK}" stroke-width="8" stroke-linecap="round" stroke-linejoin="round"/>`;
      h += `<circle cx="${n1(star.x)}" cy="${n1(star.y)}" r="13" fill="${INK}"/>`;
      // своя башня и пламя над ней
      return h + tower(me, true) + `<path d="M${n1(me.x - 8)} ${n1(me.y - 24)}C${n1(me.x - 12)} ${n1(me.y - 36)} ${n1(me.x - 2)} ${n1(me.y - 40)} ${n1(me.x)} ${n1(me.y - 52)}C${n1(me.x + 2)} ${n1(me.y - 40)} ${n1(me.x + 12)} ${n1(me.y - 36)} ${n1(me.x + 8)} ${n1(me.y - 24)}Z" fill="${INK}"/>`;
    }
  };

  // Ткацкий стан: полотно в рамке, чужие куски — пунктиром; свой кусок заштрихован рядами утка, в нём — его часть знака.
  scrolls.loom = {
    lead: 'Гобелен ещё не соткан. Вплети свою нить — и в полотне проступит твоя часть знака.', caption: 'Твой кусок полотна', label: 'Кусок гобелена',
    draw(count, sign, seat) {
      const made = S.layout(sign, count), G = window.RitualGeo;
      if (!made || !G) return '';
      const on = p => ({x: p.x * .99, y: (p.y - 18) * .99}), stars = made.pts.map(p => on({x: p.sx, y: p.sy})), me = stars[seat];
      const hw = 316.8, hh = 277.2, cells = G.voronoi(stars, [{x: -hw, y: -hh}, {x: hw, y: -hh}, {x: hw, y: hh}, {x: -hw, y: hh}]);
      let h = `<clipPath id="loom-${seat}"><path d="${outline(cells[seat])}"/></clipPath>`, weft = '';
      for (let y = -hh + 7; y < hh; y += 14) weft += `M${-hw} ${n1(y)}H${hw}`;
      h += `<path d="${weft}" stroke="${FADED}" stroke-width="2" clip-path="url(#loom-${seat})"/>`;
      cells.forEach((poly, j) => { if (j !== seat && poly.length > 2) h += `<path d="${outline(poly)}" fill="none" stroke="${FADED}" stroke-width="2" stroke-dasharray="7 6" stroke-linejoin="round"/>`; });
      h += `<path d="${outline(cells[seat])}" fill="none" stroke="${INK}" stroke-width="5" stroke-linejoin="round"/>`
        + `<rect x="${-hw}" y="${-hh}" width="${hw * 2}" height="${hh * 2}" fill="none" stroke="${INK}" stroke-width="3"/>`;
      for (const run of G.fragments(made, on)[seat]) {
        h += `<path d="${open(run)}" fill="none" stroke="${PAPER}" stroke-width="15" stroke-linecap="round" stroke-linejoin="round"/>`
          + `<path d="${open(run)}" fill="none" stroke="${INK}" stroke-width="7" stroke-linecap="round" stroke-linejoin="round"/>`;
      }
      // розетка на своём месте
      return h + `<path d="M${n1(me.x)} ${n1(me.y - 22)}L${n1(me.x + 22)} ${n1(me.y)}L${n1(me.x)} ${n1(me.y + 22)}L${n1(me.x - 22)} ${n1(me.y)}Z" fill="${PAPER}" stroke="${INK}" stroke-width="5" stroke-linejoin="round"/>`
        + `<path d="M${n1(me.x)} ${n1(me.y - 8)}L${n1(me.x + 8)} ${n1(me.y)}L${n1(me.x)} ${n1(me.y + 8)}L${n1(me.x - 8)} ${n1(me.y)}Z" fill="${INK}"/>`;
    }
  };

  // Врата подземелья: створки под аркой, на арке замки (свой открыт), на створках своя часть знака, внизу герой с фонарём.
  scrolls.gate = {
    lead: 'Врата заперты, и один из замков — твой. Войди с фонарём, чтобы он открылся.', caption: 'Твой замок', label: 'Врата, замок и часть знака',
    draw(count, sign, seat) {
      const made = S.layout(sign, count), G = window.RitualGeo;
      if (!made || !G) return '';
      const on = p => ({x: p.x * .64, y: -32 + (p.y + 2) * .64}), stars = made.pts.map(p => on({x: p.sx, y: p.sy})), me = stars[seat];
      const arch = (g, w, c) => `<path d="M${-214 - g} 214V-64A${214 + g} ${214 + g} 0 0 1 ${214 + g} -64V214" fill="none" stroke="${c}" stroke-width="${w}"/>`;
      let h = arch(0, 4, INK) + arch(44, 7, INK) + `<path d="M0 -278V214" stroke="${FADED}" stroke-width="3"/><path d="M-280 214H280M-300 234H300M-320 254H320" stroke="${INK}" stroke-width="5" stroke-linecap="round"/>`;
      for (const x of [-24, 24]) h += `<circle cx="${x}" cy="150" r="11" fill="${PAPER}" stroke="${INK}" stroke-width="4"/>`;
      for (let k = 0; k < count; k++) {
        const a = Math.PI + (count > 1 ? .16 + .68 * k / (count - 1) : .5) * Math.PI, x = n1(Math.cos(a) * 236), y = n1(-64 + Math.sin(a) * 236);
        h += k === seat ? `<circle cx="${x}" cy="${y}" r="20" fill="${INK}"/><circle cx="${x}" cy="${y}" r="12" fill="none" stroke="${PAPER}" stroke-width="3" stroke-dasharray="18 7"/><circle cx="${x}" cy="${y}" r="4" fill="${PAPER}"/>` : `<circle cx="${x}" cy="${y}" r="13" fill="${PAPER}" stroke="${FADED}" stroke-width="3"/>`;
      }
      stars.forEach((p, j) => { if (j !== seat) h += `<circle cx="${n1(p.x)}" cy="${n1(p.y)}" r="8" fill="${PAPER}" stroke="${FADED}" stroke-width="3"/>`; });
      for (const run of G.fragments(made, on)[seat]) h += `<path d="${open(run)}" fill="none" stroke="${PAPER}" stroke-width="20" stroke-linecap="round" stroke-linejoin="round"/><path d="${open(run)}" fill="none" stroke="${INK}" stroke-width="8" stroke-linecap="round" stroke-linejoin="round"/>`;
      h += `<circle cx="${n1(me.x)}" cy="${n1(me.y)}" r="15" fill="${INK}"/><circle cx="${n1(me.x)}" cy="${n1(me.y)}" r="5" fill="${PAPER}"/>`;
      // герой этого места: плащ, капюшон, фонарь
      const x = count > 1 ? -210 + seat * 420 / (count - 1) : 0, side = x > 0 ? 1 : -1;
      return h + `<g transform="translate(${n1(x)} 318) scale(${side} 1)"><path d="M-30 0Q-27 -42 -16 -72Q-22 -92 2 -108Q22 -94 17 -72Q27 -42 30 0Z" fill="${INK}" stroke="${PAPER}" stroke-width="5" paint-order="stroke"/><path d="M14 -58L46 -62V-52" fill="none" stroke="${INK}" stroke-width="5" stroke-linecap="round"/><path d="M37 -50h18v26h-18z" fill="${PAPER}" stroke="${INK}" stroke-width="4"/><circle cx="46" cy="-37" r="4.5" fill="${INK}"/><path d="M46 -16v9M66 -37h9M60 -56l6 -6M60 -18l6 6" stroke="${INK}" stroke-width="3" stroke-linecap="round"/></g>`;
    }
  };

  // Озеро перевозчика: бумажный кораблик на воде, под ним — круги и своя часть знака в отражении.
  scrolls.lake = {
    lead: 'Перевозчик ждёт, в твоём кораблике ещё темно. Войди — и в нём загорится огонёк.', caption: 'Твой кораблик', label: 'Бумажный кораблик на воде и часть знака',
    draw(count, sign, seat) {
      const made = S.layout(sign, count), G = window.RitualGeo;
      if (!made || !G) return '';
      const on = p => ({x: p.x * .78, y: 96 + (p.y + 2) * .74}), stars = made.pts.map(p => on({x: p.sx, y: p.sy})), me = stars[seat];
      let h = '', waves = '';
      for (let k = 0; k < 11; k++) { const y = -96 + k * 40, w = 300 - Math.abs(k - 5) * 12, gap = 40 + (k * 53 % 90); waves += `M${-w} ${y}h${gap}m34 0h${w - gap}m40 0h${w - 120}`; }
      h += `<path d="${waves}" fill="none" stroke="${FADED}" stroke-width="1.8" stroke-linecap="round" opacity=".7"/>`;
      stars.forEach((p, j) => { if (j !== seat) h += `<circle cx="${n1(p.x)}" cy="${n1(p.y)}" r="9" fill="${PAPER}" stroke="${FADED}" stroke-width="3"/>`; });
      for (const run of G.fragments(made, on)[seat]) h += `<path d="${open(run)}" fill="none" stroke="${PAPER}" stroke-width="17" stroke-linecap="round" stroke-linejoin="round"/><path d="${open(run)}" fill="none" stroke="${INK}" stroke-width="8" stroke-linecap="round" stroke-linejoin="round"/>`;
      h += `<circle cx="${n1(me.x)}" cy="${n1(me.y)}" r="13" fill="${INK}"/>`;
      // бумажный кораблик с огоньком
      const x = -210 + seat * (420 / Math.max(1, count - 1)), y = -170, line = pts => 'M' + pts.map(([a, b]) => `${n1(x + a)} ${y + b}`).join('L');
      return h + `<path d="M${n1(x - 112)} ${y + 46}h224M${n1(x - 70)} ${y + 60}h140" stroke="${INK}" stroke-width="4" stroke-linecap="round"/>`
        + `<path d="${line([[0, -92], [-44, -8], [44, -8]])}Z" fill="${PAPER}" stroke="${INK}" stroke-width="7" stroke-linejoin="round"/><path d="${line([[0, -92], [44, -8], [0, -8]])}Z" fill="${INK}"/>`
        + `<path d="${line([[-96, -24], [-30, 6], [30, 6], [96, -24], [56, 44], [-56, 44]])}Z" fill="${PAPER}" stroke="${INK}" stroke-width="7" stroke-linejoin="round"/><path d="${line([[-30, 6], [0, 42], [30, 6]])}" fill="none" stroke="${INK}" stroke-width="5" stroke-linejoin="round"/>`;
    }
  };

  // Светящийся лес: старое дерево с совой; в кроне светлячками — своя часть знака, в траве — стайка этого места.
  scrolls.forest = {
    lead: 'Старый лес спит. Войди — и твои светлячки проснутся и поднимутся над травой.', caption: 'Твои светлячки', label: 'Дерево, светлячки и часть знака',
    draw(count, sign, seat) {
      const made = S.layout(sign, count), G = window.RitualGeo;
      if (!made || !G) return '';
      const on = p => ({x: p.x * .64, y: -94 + (p.y + 2) * .64}), stars = made.pts.map(p => on({x: p.sx, y: p.sy})), me = stars[seat], side = seat % 2 ? 1 : -1;
      let crown = '';      // край кроны — дужками
      for (let k = 0; k <= 22; k++) { const a = Math.PI * .5 + .24 + k / 22 * (2 * Math.PI - .48), w = 1 + .05 * Math.sin(a * 5 + 1), x = n1(Math.cos(a) * 300 * w), y = n1(-86 + Math.sin(a) * 190 * w); crown += k ? `A34 34 0 0 1 ${x} ${y}` : `M${x} ${y}`; }
      let h = `<path d="${crown}" fill="none" stroke="${INK}" stroke-width="7" stroke-linejoin="round" stroke-linecap="round"/>`;
      h += `<path d="M-46 112C-40 170 -48 226 -128 262H128C48 226 40 170 46 112C46 104 50 100 56 96M-46 112C-46 104 -50 100 -56 96" fill="none" stroke="${INK}" stroke-width="7" stroke-linecap="round" stroke-linejoin="round"/>`;
      h += `<g transform="translate(${-side * 112} 168)"><path d="M${side * 72} 26Q${side * 20} 20 ${-side * 34} 15" fill="none" stroke="${INK}" stroke-width="6" stroke-linecap="round"/><path d="M-19 -46L-15 -36Q-24 14 0 16Q24 14 15 -36L19 -46Q0 -36 -19 -46Z" fill="${INK}"/><circle cx="-7" cy="-26" r="5" fill="${PAPER}"/><circle cx="7" cy="-26" r="5" fill="${PAPER}"/></g>`;
      stars.forEach((p, j) => { if (j !== seat) h += `<circle cx="${n1(p.x)}" cy="${n1(p.y)}" r="8" fill="none" stroke="${FADED}" stroke-width="3"/>`; });
      for (const run of G.fragments(made, on)[seat]) h += `<path d="${open(run)}" fill="none" stroke="${FADED}" stroke-width="2.5" stroke-linecap="round"/><path d="${open(run)}" fill="none" stroke="${INK}" stroke-width="13" stroke-linecap="round" stroke-dasharray="0 21"/>`;
      h += `<circle cx="${n1(me.x)}" cy="${n1(me.y)}" r="15" fill="${INK}"/><circle cx="${n1(me.x)}" cy="${n1(me.y)}" r="5" fill="${PAPER}"/>`;
      // трава этого места и светлячки над ней
      const x = side * 218; let grass = '', fly = '';
      for (let k = -5; k <= 5; k++) grass += `M${x + k * 13} 300Q${x + k * 14} ${260 + Math.abs(k) * 4} ${x + k * 18} ${222 + Math.abs(k) * 7 + (k % 2 ? 12 : 0)}`;
      for (const [a, b, r] of [[-52, 196, 7], [-18, 168, 9], [22, 190, 7], [54, 162, 8], [2, 216, 6], [78, 208, 6]]) fly += `<circle cx="${x + a}" cy="${b}" r="${r}" fill="${INK}"/><circle cx="${x + a}" cy="${b}" r="${r + 8}" fill="none" stroke="${FADED}" stroke-width="2" stroke-dasharray="3 7"/>`;
      return h + `<path d="M-320 300H320" stroke="${INK}" stroke-width="5" stroke-linecap="round"/><path d="${grass}" fill="none" stroke="${INK}" stroke-width="4.5" stroke-linecap="round"/>` + fly;
    }
  };

  // Кузница: круглая форма с жёлобом для знака, в желобе — своя часть, сбоку тигель этого места.
  scrolls.forge = {
    lead: 'Угли горячие, форма закрыта. Войди — и твой металл пойдёт в общую отливку.', caption: 'Твой металл в форме', label: 'Форма для отливки, тигель и часть знака',
    draw(count, sign, seat) {
      const made = S.layout(sign, count), G = window.RitualGeo;
      if (!made || !G) return '';
      const on = p => ({x: p.x * .75, y: -34 + (p.y + 2) * .75}), stars = made.pts.map(p => on({x: p.sx, y: p.sy})), me = stars[seat], side = seat % 2 ? 1 : -1;
      const ring = (r, w, c) => `<circle cx="0" cy="-34" r="${r}" fill="none" stroke="${c}" stroke-width="${w}"/>`;
      let h = ring(290, 8, INK) + ring(274, 3, FADED);
      stars.forEach((p, j) => { if (j !== seat) h += `<circle cx="${n1(p.x)}" cy="${n1(p.y)}" r="9" fill="none" stroke="${FADED}" stroke-width="3"/>`; });
      for (const run of G.fragments(made, on)[seat]) h += `<path d="${open(run)}" fill="none" stroke="${INK}" stroke-width="27" stroke-linecap="round" stroke-linejoin="round"/><path d="${open(run)}" fill="none" stroke="${PAPER}" stroke-width="16" stroke-linecap="round" stroke-linejoin="round"/><path d="${open(run)}" fill="none" stroke="${INK}" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/>`;
      h += `<circle cx="${n1(me.x)}" cy="${n1(me.y)}" r="17" fill="${INK}"/><circle cx="${n1(me.x)}" cy="${n1(me.y)}" r="7" fill="${PAPER}"/>`;
      // тигель льёт, металл бежит к форме; внизу угли
      const pot = `<g transform="translate(${side * 206} 258) scale(${-side} 1) rotate(30)"><path d="M-44 -24H54L40 -8C42 34 26 52 0 52C-30 52 -44 30 -44 -24Z" fill="${INK}"/><circle r="8" fill="${PAPER}"/></g>`;
      h += pot + `<path d="M${side * 164} 262C${side * 150} 290 ${side * 132} 296 ${side * 96} 296" fill="none" stroke="${INK}" stroke-width="9" stroke-linecap="round"/>`;
      for (let k = 0; k < 5; k++) { const x = -side * (150 - k * 50), y = 296 + (k % 2 ? 7 : 0); h += `<path d="M${x - 20} ${y + 8}l8 -20l16 -4l14 12l-4 16l-20 6z" fill="${k % 2 ? INK : PAPER}" stroke="${INK}" stroke-width="4" stroke-linejoin="round"/>`; }
      return h;
    }
  };

  // Котёл алхимика: котёл со склянкой этого места, над ним в пару — своя часть знака.
  scrolls.cauldron = {
    lead: 'Котёл уже на огне. Войди — и твоё зелье закрутится в общем вареве.', caption: 'Твоя часть пара', label: 'Котёл, склянка и часть знака',
    draw(count, sign, seat) {
      const made = S.layout(sign, count), G = window.RitualGeo;
      if (!made || !G) return '';
      const on = p => ({x: p.x * .76, y: -104 + (p.y + 2) * .76}), stars = made.pts.map(p => on({x: p.sx, y: p.sy})), me = stars[seat], side = seat % 2 ? 1 : -1;
      let h = '';
      stars.forEach((p, j) => { if (j !== seat) h += `<circle cx="${n1(p.x)}" cy="${n1(p.y)}" r="8" fill="none" stroke="${FADED}" stroke-width="3"/>`; });
      for (const run of G.fragments(made, on)[seat]) h += `<path d="${open(run)}" fill="none" stroke="${FADED}" stroke-width="24" stroke-linecap="round" stroke-linejoin="round" opacity=".4"/><path d="${open(run)}" fill="none" stroke="${INK}" stroke-width="7" stroke-linecap="round" stroke-linejoin="round"/>`;
      h += `<circle cx="${n1(me.x)}" cy="${n1(me.y)}" r="15" fill="${INK}"/><circle cx="${n1(me.x)}" cy="${n1(me.y)}" r="5" fill="${PAPER}"/>`;
      for (const x of [-70, 0, 70]) h += `<path d="M${x} 128q-16 -20 0 -38t0 -36" fill="none" stroke="${FADED}" stroke-width="4" stroke-linecap="round"/>`;
      // котёл
      h += `<path d="M-190 168C-214 300 -120 344 0 344S214 300 190 168Z" fill="${INK}"/><ellipse cx="0" cy="164" rx="196" ry="34" fill="${PAPER}" stroke="${INK}" stroke-width="10"/><path d="M-120 168C-60 140 70 146 110 166S20 186 -30 174 10 158 40 166" fill="none" stroke="${INK}" stroke-width="5" stroke-linecap="round"/>`;
      // склянка этого места
      return h + `<g transform="translate(${side * 262} 236) rotate(${side * -14})"><path d="M-12 -56V-18L-44 40Q-46 54 -32 54H32Q46 54 44 40L12 -18V-56Z" fill="${PAPER}" stroke="${INK}" stroke-width="6" stroke-linejoin="round"/><path d="M-30 18H30L42 42Q42 51 32 51H-32Q-42 51 -42 42Z" fill="${INK}"/><path d="M-18 -56H18" stroke="${INK}" stroke-width="9" stroke-linecap="round"/></g>`;
    }
  };

  // Логово дракона: в круге луны своя часть знака, под ней на скале спит дракон, на утёсе — факел этого места.
  scrolls.dragon = {
    lead: 'Дракон спит. Войди тихо, с факелом, — он проснётся, когда соберутся все.', caption: 'Твой факел', label: 'Луна с частью знака, спящий дракон и факел',
    draw(count, sign, seat) {
      const made = S.layout(sign, count), G = window.RitualGeo;
      if (!made || !G) return '';
      const on = p => ({x: p.x * .62, y: -104 + (p.y + 2) * .62}), stars = made.pts.map(p => on({x: p.sx, y: p.sy})), me = stars[seat];
      let h = `<circle cx="0" cy="-104" r="214" fill="none" stroke="${INK}" stroke-width="7"/>`;
      for (let k = 0; k < 40; k++) { const a = k * Math.PI / 20, r = 226 + (k % 2 ? 12 : 20), c = Math.cos(a), v = Math.sin(a); if (v < .5) h += `<path d="M${n1(c * 226)} ${n1(-104 + v * 226)}L${n1(c * r)} ${n1(-104 + v * r)}" stroke="${INK}" stroke-width="3.5" stroke-linecap="round"/>`; }
      stars.forEach((p, j) => { if (j !== seat) h += `<circle cx="${n1(p.x)}" cy="${n1(p.y)}" r="8" fill="${PAPER}" stroke="${FADED}" stroke-width="3"/>`; });
      for (const run of G.fragments(made, on)[seat]) h += `<path d="${open(run)}" fill="none" stroke="${INK}" stroke-width="8" stroke-linecap="round" stroke-linejoin="round"/>`;
      h += `<circle cx="${n1(me.x)}" cy="${n1(me.y)}" r="14" fill="${INK}"/><circle cx="${n1(me.x)}" cy="${n1(me.y)}" r="5" fill="${PAPER}"/>`;
      // спящий дракон: хвост, туловище, крыло, голова
      h += `<g transform="translate(0 214) scale(.98)" stroke-linejoin="round"><path d="M-243 108L-248 99L-253 85L-256 70L-253 54L-246 39L-235 24L-238 12L-221 11L-203 -1L-203 -15L-184 -14L-166 -28L-167 -45L-145 -44L-125 -57L-128 -75L-104 -68L-82 -78L-58 -84L-34 -85L-11 -83L10 -79L30 -71L50 -61L52 -68L68 -51L85 -44L87 -50L100 -37L113 -32L114 -39L126 -28L138 -26L147 -24L145 0L136 0L122 0L107 0L91 0L74 -2L56 -3L37 -1L17 0L-2 0L-19 0L-35 0L-50 0L-65 0L-83 0L-103 0L-126 0L-149 0L-172 14L-192 20L-210 27L-225 36L-235 46L-243 58L-248 70L-248 84L-244 98L-241 108Z" fill="${INK}" stroke="${PAPER}" stroke-width="9" paint-order="stroke"/>`
        + `<path d="M156 -22Q134 -28 122 -41Q112 -48 96 -48Q106 -36 118 -28Q132 -18 146 -14ZM134 -22Q160 -27 172 -20Q184 -17 194 -19Q203 -21 207 -14Q208 -6 200 -3Q168 4 134 2Z" fill="${INK}"/><path d="M159 -15Q163 -13 167 -15M172 -6L198 -8" fill="none" stroke="${PAPER}" stroke-width="2.5" stroke-linecap="round"/>`
        + `<path d="M6 -58Q-12 -82 -18 -106Q-90 -96 -168 -42Q-140 -44 -156 -24Q-126 -32 -134 -12Q-104 -24 -106 -8" fill="${INK}" stroke="${PAPER}" stroke-width="3.5" stroke-linecap="round"/><path d="M-18 -106L-154 -26M-18 -106L-132 -14M-18 -106L-105 -10" stroke="${PAPER}" stroke-width="2"/></g>`
        + `<path d="M-226 236L-196 216H214L250 238M-226 236L-244 290M250 238L262 290" fill="none" stroke="${INK}" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/>`;
      // факел этого места
      const side = seat % 2 ? 1 : -1;
      return h + `<g transform="translate(${side * 290} 150)"><path d="M0 130L0 24" stroke="${INK}" stroke-width="10" stroke-linecap="round"/><path d="M-15 26H15L9 4H-9Z" fill="${INK}"/><path d="M0 -62C6 -36 24 -28 20 -6C17 8 -17 8 -20 -6C-23 -24 -6 -34 0 -62Z" fill="${PAPER}" stroke="${INK}" stroke-width="5" stroke-linejoin="round"/><path d="M0 -24C3 -12 9 -10 8 -3C6 3 -6 3 -8 -3C-9 -10 -2 -12 0 -24Z" fill="${INK}"/></g>`;
    }
  };

  // Корабль: поднятый парус со своей частью знака, корма с окнами, на канате — огни (свой горит).
  scrolls.ship = {
    lead: 'Корабль стоит на якоре, парус свёрнут. Войди — и твой огонь поднимут на канат.', caption: 'Твой огонь', label: 'Корабль, огни на канатах и часть знака',
    draw(count, sign, seat) {
      const made = S.layout(sign, count), G = window.RitualGeo;
      if (!made || !G) return '';
      const on = p => ({x: p.x * .62, y: -102 + (p.y + 2) * .62}), stars = made.pts.map(p => on({x: p.sx, y: p.sy})), me = stars[seat];
      let h = `<path d="M0 -318V70M-222 -262H222" stroke="${INK}" stroke-width="10" stroke-linecap="round"/><path d="M4 -316Q32 -326 46 -314Q60 -304 82 -312" fill="none" stroke="${INK}" stroke-width="6" stroke-linecap="round"/>`
        + `<path d="M-200 -256H200Q184 -100 206 58Q0 24 -206 58Q-184 -100 -200 -256Z" fill="${PAPER}" stroke="${INK}" stroke-width="7" stroke-linejoin="round"/>`
        + `<path d="M-112 66Q0 92 112 66Q114 96 130 124Q140 156 118 196Q110 222 92 234H-92Q-110 222 -118 196Q-140 156 -130 124Q-114 96 -112 66Z" fill="${INK}"/>`;
      for (let k = -2; k <= 2; k++) h += `<path d="M${k * 38 - 10} 162V142Q${k * 38} 128 ${k * 38 + 10} 142V162Z" fill="${PAPER}"/>`;
      h += `<path d="M-290 246h120m30 0h280m40 0h110M-240 266h190m50 0h240M-150 286h110m40 0h150" stroke="${INK}" stroke-width="4" stroke-linecap="round"/>`;
      stars.forEach((p, j) => { if (j !== seat) h += `<circle cx="${n1(p.x)}" cy="${n1(p.y)}" r="8" fill="${PAPER}" stroke="${FADED}" stroke-width="3"/>`; });
      for (const run of G.fragments(made, on)[seat]) h += `<path d="${open(run)}" fill="none" stroke="${PAPER}" stroke-width="18" stroke-linecap="round" stroke-linejoin="round"/><path d="${open(run)}" fill="none" stroke="${INK}" stroke-width="8" stroke-linecap="round" stroke-linejoin="round"/>`;
      h += `<circle cx="${n1(me.x)}" cy="${n1(me.y)}" r="14" fill="${INK}"/><circle cx="${n1(me.x)}" cy="${n1(me.y)}" r="5" fill="${PAPER}"/>`;
      // канаты к сваям и огни на них: 0 — конец реи, 1 — свая
      const at = (side, q) => ({x: side * (222 + 78 * q - 18 * 4 * q * (1 - q)), y: -256 + 400 * q + 18 * 4 * q * (1 - q)});
      for (const side of [-1, 1]) { let d = ''; for (let k = 0; k <= 12; k++) { const p = at(side, k / 12); d += `${k ? 'L' : 'M'}${n1(p.x)} ${n1(p.y)}`; } h += `<path d="${d}" fill="none" stroke="${INK}" stroke-width="3"/><path d="M${side * 300} 136V268" stroke="${INK}" stroke-width="13" stroke-linecap="round"/>`; }
      for (let i = 0; i < count; i++) {
        const right = i % 2, many = right ? Math.floor(count / 2) : Math.ceil(count / 2), row = Math.floor(i / 2), p = at(right ? 1 : -1, many > 1 ? .86 - .68 * row / (many - 1) : .5), x = n1(p.x), y = n1(p.y + 12);
        if (i !== seat) { h += `<circle cx="${x}" cy="${y}" r="10" fill="${PAPER}" stroke="${FADED}" stroke-width="3"/>`; continue; }
        h += `<circle cx="${x}" cy="${y}" r="15" fill="${INK}"/><circle cx="${x}" cy="${y}" r="5" fill="${PAPER}"/>`;
        for (let k = 0; k < 8; k++) { const a = k * Math.PI / 4 + .39; h += `<path d="M${n1(x + Math.cos(a) * 22)} ${n1(y + Math.sin(a) * 22)}L${n1(x + Math.cos(a) * 31)} ${n1(y + Math.sin(a) * 31)}" stroke="${INK}" stroke-width="4" stroke-linecap="round"/>`; }
      }
      return h;
    }
  };

  // Точки знака и линии своей части — общие для рисунков ниже: знак тонкий на чёрном или жирный на бумаге.
  const pointsOf = (made, k, y) => { const on = p => ({x: p.x * k, y: y + (p.y + 2) * k}); return {on, stars: made.pts.map(p => on({x: p.sx, y: p.sy}))}; };
  const mineOf = (made, on, seat, ink, paper, w = 9) => window.RitualGeo.fragments(made, on)[seat].map(run => `<path d="${open(run)}" fill="none" stroke="${paper}" stroke-width="${w * 2.1}" stroke-linecap="round" stroke-linejoin="round"/><path d="${open(run)}" fill="none" stroke="${ink}" stroke-width="${w}" stroke-linecap="round" stroke-linejoin="round"/>`).join('');
  const rays = (x, y, r0, r1, many = 8, w = 4, from = 0) => Array.from({length: many}, (_, k) => { const a = k * Math.PI * 2 / many + from; return `<path d="M${n1(x + Math.cos(a) * r0)} ${n1(y + Math.sin(a) * r0)}L${n1(x + Math.cos(a) * r1)} ${n1(y + Math.sin(a) * r1)}" stroke="${INK}" stroke-width="${w}" stroke-linecap="round"/>`; }).join('');

  // Звездочёт: кольца небесной сферы над куполом; своё кольцо жирное, на нём своя планета, в середине — часть знака.
  scrolls.orrery = {
    lead: 'Кольца небесной сферы пусты. Войди — и на своём загорится твоя планета.', caption: 'Твоя планета', label: 'Небесная сфера, планеты и часть знака',
    draw(count, sign, seat) {
      const made = S.layout(sign, count);
      if (!made || !window.RitualGeo) return '';
      const cy = -58, tilt = -14, ring = i => 168 + (count > 1 ? 122 * i / (count - 1) : 60), at = (i, a) => { const t = tilt * Math.PI / 180, x = Math.cos(a) * ring(i), y = Math.sin(a) * ring(i) * .56; return {x: x * Math.cos(t) - y * Math.sin(t), y: cy + x * Math.sin(t) + y * Math.cos(t)}; };
      let h = '';
      for (let i = 0; i < count; i++) h += `<ellipse cx="0" cy="${cy}" rx="${n1(ring(i))}" ry="${n1(ring(i) * .56)}" transform="rotate(${tilt} 0 ${cy})" fill="none" stroke="${i === seat ? INK : FADED}" stroke-width="${i === seat ? 7 : 2}"/>`;
      const {on, stars} = pointsOf(made, .34, cy); h += mineOf(made, on, seat, INK, PAPER, 7); stars.forEach((p, j) => { h += `<circle cx="${n1(p.x)}" cy="${n1(p.y)}" r="${j === seat ? 9 : 5}" fill="${j === seat ? INK : PAPER}" stroke="${j === seat ? INK : FADED}" stroke-width="2.5"/>`; });
      for (let i = 0; i < count; i++) { const p = at(i, i * 2.4 + .6), x = n1(p.x), y = n1(p.y); h += i === seat ? `<circle cx="${x}" cy="${y}" r="31" fill="${PAPER}"/><circle cx="${x}" cy="${y}" r="23" fill="${INK}"/><path d="M${n1(p.x - 39)} ${n1(p.y + 9)}Q${x} ${n1(p.y + 25)} ${n1(p.x + 39)} ${n1(p.y - 9)}" fill="none" stroke="${INK}" stroke-width="5" stroke-linecap="round"/><path d="M${n1(p.x - 13)} ${n1(p.y - 8)}Q${n1(p.x - 5)} ${n1(p.y - 17)} ${n1(p.x + 5)} ${n1(p.y - 15)}" fill="none" stroke="${PAPER}" stroke-width="4" stroke-linecap="round"/>` : `<circle cx="${x}" cy="${y}" r="10" fill="${PAPER}" stroke="${FADED}" stroke-width="3"/>`; }
      // обсерватория на холме
      return h + `<path d="M-300 292Q-120 214 0 214T300 292Z" fill="${INK}"/><path d="M-52 232V188A52 52 0 0 1 52 188V232Z" fill="${INK}" stroke="${PAPER}" stroke-width="4"/><path d="M-58 190H58" stroke="${PAPER}" stroke-width="4"/><path d="M6 150L44 96L64 110L26 164Z" fill="${INK}" stroke="${PAPER}" stroke-width="4"/><path d="M-9 230V212A9 9 0 0 1 9 212V230Z" fill="${PAPER}"/>`;
    }
  };

  // Феникс: веер перьев над гнездом; своё перо залито, над ним — часть знака.
  scrolls.phoenix = {
    lead: 'Гнездо остыло, но угли ещё тлеют. Войди — и твоё перо загорится первым.', caption: 'Твоё перо', label: 'Перья феникса над гнездом и часть знака',
    draw(count, sign, seat) {
      const made = S.layout(sign, count);
      if (!made || !window.RitualGeo) return '';
      const feather = (i, mine) => {
        const a = (count > 1 ? i / (count - 1) - .5 : 0) * 126, w = mine ? 27 : Math.min(24, 118 / count + 8); let v = '';
        for (let k = 1; k < 9; k++) { const y = -92 - k * 21, q = w * .86 * Math.sin(Math.PI * (.12 + k / 11)); v += `M0 ${y}L${n1(-q)} ${n1(y - 17)}M0 ${y}L${n1(q)} ${n1(y - 17)}`; }
        return `<g transform="translate(0 196) rotate(${n1(a)})"><path d="M0 -78C${-w * 1.5} -150 ${-w * 1.3} -262 0 -308C${w * 1.3} -262 ${w * 1.5} -150 0 -78Z" fill="${mine ? INK : PAPER}" stroke="${mine ? INK : FADED}" stroke-width="${mine ? 5 : 2.6}" stroke-linejoin="round"/><path d="${v}M0 -40V-286" fill="none" stroke="${mine ? PAPER : FADED}" stroke-width="${mine ? 3 : 1.6}" stroke-linecap="round"/>${mine ? `<circle cy="-262" r="10" fill="${PAPER}"/><circle cy="-262" r="4.5" fill="${INK}"/>` : ''}</g>`;
      };
      let h = ''; for (let i = 0; i < count; i++) if (i !== seat) h += feather(i, false); h += feather(seat, true);
      const {on, stars} = pointsOf(made, .3, -216); h += `<circle cy="-216" r="98" fill="${PAPER}" stroke="${INK}" stroke-width="4"/>` + mineOf(made, on, seat, INK, PAPER, 6.5); stars.forEach((p, j) => { h += `<circle cx="${n1(p.x)}" cy="${n1(p.y)}" r="${j === seat ? 8 : 4.5}" fill="${j === seat ? INK : PAPER}" stroke="${j === seat ? INK : FADED}" stroke-width="2.4"/>`; });
      // гнездо
      const r = window.RitualGeo.rng(7); let t = ''; for (let k = 0; k < 44; k++) { const a = Math.PI * r(), q = 128 + r() * 44, x = -Math.cos(a) * q, y = 214 + Math.sin(a) * 40, d = (r() - .5) * 1.2, l = 30 + r() * 34; t += `M${n1(x - Math.cos(d) * l)} ${n1(y - Math.sin(d) * l * .6)}L${n1(x + Math.cos(d) * l)} ${n1(y + Math.sin(d) * l * .6)}`; }
      return h + `<ellipse cy="216" rx="152" ry="34" fill="${INK}"/><path d="${t}" stroke="${INK}" stroke-width="7" stroke-linecap="round"/><path d="M-60 210h26M-14 218h30M44 208h22" stroke="${PAPER}" stroke-width="5" stroke-linecap="round"/>`;
    }
  };

  // Часовая башня: циферблат, лампы по ободу, стрелка указывает на свою; в середине — часть знака.
  scrolls.clock = {
    lead: 'Часы башни стоят. Войди — и пробьёт твой час.', caption: 'Твой час', label: 'Циферблат, лампы игроков и часть знака',
    draw(count, sign, seat) {
      const made = S.layout(sign, count);
      if (!made || !window.RitualGeo) return '';
      const at = (i, r) => { const a = -Math.PI / 2 + (i + .5) / count * Math.PI * 2; return {x: Math.cos(a) * r, y: Math.sin(a) * r, a}; };
      let h = `<circle r="272" fill="${PAPER}" stroke="${INK}" stroke-width="16"/><circle r="250" fill="none" stroke="${INK}" stroke-width="3"/><circle r="188" fill="none" stroke="${INK}" stroke-width="6"/>`, ticks = '';
      for (let k = 0; k < 60; k++) { const a = k / 60 * Math.PI * 2, r = k % 5 ? 242 : 236; ticks += `M${n1(Math.cos(a) * 250)} ${n1(Math.sin(a) * 250)}L${n1(Math.cos(a) * r)} ${n1(Math.sin(a) * r)}`; }
      h += `<path d="${ticks}" stroke="${INK}" stroke-width="3"/>`;
      ['XII', 'I', 'II', 'III', 'IV', 'V', 'VI', 'VII', 'VIII', 'IX', 'X', 'XI'].forEach((s, k) => { const a = k * 30; h += `<text transform="rotate(${a}) translate(0 -212)" text-anchor="middle" dominant-baseline="central" font-family="Georgia, serif" font-weight="700" font-size="34" fill="${INK}">${s}</text>`; });
      const {on, stars} = pointsOf(made, .58, 0); stars.forEach((p, j) => { if (j !== seat) h += `<circle cx="${n1(p.x)}" cy="${n1(p.y)}" r="7" fill="${PAPER}" stroke="${FADED}" stroke-width="3"/>`; });
      const me = at(seat, 272), d = n1(me.a * 180 / Math.PI); h += `<g transform="rotate(${d})"><path d="M-34 -5H132V-15L184 0L132 15V5H-34Z" fill="${FADED}" opacity=".45"/></g>`;
      h += mineOf(made, on, seat, INK, PAPER, 9) + `<circle cx="${n1(stars[seat].x)}" cy="${n1(stars[seat].y)}" r="13" fill="${INK}"/><circle cx="${n1(stars[seat].x)}" cy="${n1(stars[seat].y)}" r="5" fill="${PAPER}"/>`;
      for (let i = 0; i < count; i++) { const p = at(i, 272); h += i === seat ? `<circle cx="${n1(p.x)}" cy="${n1(p.y)}" r="29" fill="${INK}" stroke="${PAPER}" stroke-width="6"/><circle cx="${n1(p.x)}" cy="${n1(p.y)}" r="9" fill="${PAPER}"/>` : `<circle cx="${n1(p.x)}" cy="${n1(p.y)}" r="15" fill="${PAPER}" stroke="${INK}" stroke-width="5"/>`; }
      return h;
    }
  };

  // Разбитое зеркало: овальная рама, трещины; свой осколок залит, на нём — часть знака.
  scrolls.mirror = {
    lead: 'Зеркало разбито, рама пуста. Принеси свой осколок — без него отражение не сложится.', caption: 'Твой осколок', label: 'Осколок зеркала с частью знака',
    draw(count, sign, seat) {
      const made = S.layout(sign, count), G = window.RitualGeo;
      if (!made || !G) return '';
      const {on, stars} = pointsOf(made, .62, -26), oval = Array.from({length: 72}, (_, k) => { const a = k / 72 * Math.PI * 2; return {x: Math.cos(a) * 190, y: -26 + Math.sin(a) * 256}; }), cells = G.voronoi(stars, oval);
      let rest = ''; cells.forEach((poly, i) => { if (i !== seat) rest += outline(poly); });
      let h = `<ellipse cy="-26" rx="212" ry="278" fill="${PAPER}" stroke="${INK}" stroke-width="16"/><ellipse cy="-26" rx="234" ry="300" fill="none" stroke="${FADED}" stroke-width="2.5"/><path d="${rest}" fill="none" stroke="${FADED}" stroke-width="2.4" stroke-linejoin="round"/><path d="${outline(cells[seat])}" fill="${INK}" stroke="${PAPER}" stroke-width="5" stroke-linejoin="round"/>`;
      stars.forEach((p, j) => { if (j !== seat) h += `<circle cx="${n1(p.x)}" cy="${n1(p.y)}" r="7" fill="${PAPER}" stroke="${FADED}" stroke-width="3"/>`; });
      h += mineOf(made, on, seat, PAPER, INK, 8) + `<circle cx="${n1(stars[seat].x)}" cy="${n1(stars[seat].y)}" r="12" fill="${PAPER}"/><circle cx="${n1(stars[seat].x)}" cy="${n1(stars[seat].y)}" r="5" fill="${INK}"/>`;
      return h + `<path d="M-120 296Q-76 292 -50 250H50Q76 292 120 296Z" fill="${INK}"/>`;
    }
  };

  // Каменный страж: гора-великан с лесом на плечах; своя руна крупная на груди, под ней — часть знака, остальные руны — по плечам.
  scrolls.giant = {
    lead: 'Гора спит, и лес растёт у неё на плечах. Войди — и твоя руна разбудит стража.', caption: 'Твоя руна', label: 'Каменный страж, руны игроков и часть знака',
    draw(count, sign, seat) {
      const made = S.layout(sign, count), G = window.RitualGeo;
      if (!made || !G) return '';
      const rune = (i, x, y, s, w, color) => `<path d="${G.stoneRune(i).map(run => run.map(([a, b], q) => `${q ? 'L' : 'M'}${n1(x + a * s)} ${n1(y + b * s)}`).join('')).join('')}" fill="none" stroke="${color}" stroke-width="${w}" stroke-linecap="round" stroke-linejoin="round"/>`;
      let h = `<path d="M-306 300C-288 120 -238 -16 -132 -62Q-88 -78 -82 -106C-104 -196 -92 -286 0 -304C92 -286 104 -196 82 -106Q88 -78 132 -62C238 -16 288 120 306 300Z" fill="${INK}"/>`, t = '';
      for (const [x, y] of [[-236, 22], [-206, -14], [-176, -40], [-146, -58], [146, -58], [176, -40], [206, -14], [236, 22], [-44, -296], [-16, -304], [14, -304], [42, -296]]) t += `M${x - 13} ${y + 10}L${x} ${y - 36}L${x + 13} ${y + 10}Z`;
      h += `<path d="${t}" fill="${INK}"/><path d="M-70 -216Q-34 -198 -6 -208L-14 -160H14L6 -208Q34 -198 70 -216M-40 -126H40M-62 -186H-28M28 -186H62" fill="none" stroke="${PAPER}" stroke-width="6" stroke-linecap="round" stroke-linejoin="round"/>`;
      const list = Array.from({length: count}, (_, i) => i).filter(i => i !== seat); list.forEach((i, q) => { const left = q % 2 === 0, row = q >> 1; h += rune(i, (left ? -1 : 1) * (168 + row * 28), 20 + row * 66, 2.3, 5, FADED); });
      const {on, stars} = pointsOf(made, .46, 178); h += `<circle cy="178" r="126" fill="${PAPER}"/>`; stars.forEach((p, j) => { if (j !== seat) h += `<circle cx="${n1(p.x)}" cy="${n1(p.y)}" r="6" fill="${PAPER}" stroke="${FADED}" stroke-width="3"/>`; });
      h += mineOf(made, on, seat, INK, PAPER, 8) + `<circle cx="${n1(stars[seat].x)}" cy="${n1(stars[seat].y)}" r="11" fill="${INK}"/><circle cx="${n1(stars[seat].x)}" cy="${n1(stars[seat].y)}" r="4" fill="${PAPER}"/>`;
      return h + rune(seat, 0, -6, 5.2, 11, PAPER);
    }
  };

  // Храм в песках: ступенчатый храм с частью знака, по сторонам — обелиски; свой горит.
  scrolls.sands = {
    lead: 'Храм спит под песком. Войди — и твой обелиск укажет, где он.', caption: 'Твой обелиск', label: 'Храм в песках, обелиски игроков и часть знака',
    draw(count, sign, seat) {
      const made = S.layout(sign, count);
      if (!made || !window.RitualGeo) return '';
      let body = 'M-214 214', h = `<circle cy="-190" r="78" fill="${PAPER}" stroke="${INK}" stroke-width="6"/>${rays(0, -190, 94, 122, 16, 5, .196)}`; const steps = 7, at = k => 214 - k * 58;
      for (let k = 0; k < steps; k++) { const x = -(214 - k * 26); body += `L${x} ${at(k)}V${at(k + 1)}`; } body += `H${214 - 6 * 26}`; for (let k = steps - 1; k >= 0; k--) { const x = 214 - k * 26; body += `L${x} ${at(k + 1)}V${at(k)}`; }
      h += `<path d="${body}Z" fill="${INK}" stroke="${PAPER}" stroke-width="5" stroke-linejoin="round"/>`;
      const {on, stars} = pointsOf(made, .4, 50); stars.forEach((p, j) => { if (j !== seat) h += `<circle cx="${n1(p.x)}" cy="${n1(p.y)}" r="5" fill="${INK}" stroke="${FADED}" stroke-width="3"/>`; });
      h += mineOf(made, on, seat, PAPER, INK, 7) + `<circle cx="${n1(stars[seat].x)}" cy="${n1(stars[seat].y)}" r="10" fill="${PAPER}"/><circle cx="${n1(stars[seat].x)}" cy="${n1(stars[seat].y)}" r="4" fill="${INK}"/><path d="M-17 214V182H17V214Z" fill="${PAPER}"/><path d="M-314 240Q-160 200 0 222T314 236V300H-314Z" fill="${PAPER}"/><path d="M-314 240Q-160 200 0 222T314 236M-300 268Q-120 240 60 262T300 262" fill="none" stroke="${INK}" stroke-width="4" stroke-linecap="round"/>`;
      // обелиски: свой ближний и большой, остальные мельче
      const sides = [[], []]; for (let i = 0; i < count; i++) sides[i % 2].push(i);
      sides.forEach((list, side) => list.forEach((i, row) => { const mine = i === seat, x = (side ? 1 : -1) * (288 - row * 34), y = 262 - row * 9, tall = mine ? 250 : 150 - row * 14, w = mine ? 19 : 11; if (mine) return; h += `<path d="M${x - w} ${y}L${n1(x - w * .64)} ${n1(y - tall + w * 1.3)}L${x} ${n1(y - tall)}L${n1(x + w * .64)} ${n1(y - tall + w * 1.3)}L${x + w} ${y}Z" fill="${PAPER}" stroke="${FADED}" stroke-width="3" stroke-linejoin="round"/>`; }));
      { const row = seat >> 1, x = (seat % 2 ? 1 : -1) * (288 - row * 34), y = 270, w = 21, tall = 262; let g = ''; for (let k = 0; k < 6; k++) { const yy = y - 26 - k * 33; g += [`M${x - 8} ${yy}H${x + 8}`, `M${x - 8} ${yy + 5}L${x} ${yy - 6}L${x + 8} ${yy + 5}`, `M${x - 7} ${yy - 5}H${x + 7}M${x} ${yy - 5}V${yy + 7}`][(k + seat) % 3]; }
        h += `<path d="M${x - w} ${y}L${n1(x - w * .64)} ${n1(y - tall + w * 1.3)}L${x} ${y - tall}L${n1(x + w * .64)} ${n1(y - tall + w * 1.3)}L${x + w} ${y}Z" fill="${INK}" stroke="${PAPER}" stroke-width="5" stroke-linejoin="round"/><path d="${g}" fill="none" stroke="${PAPER}" stroke-width="3.6" stroke-linecap="round" stroke-linejoin="round"/>${rays(x, y - tall - 4, 14, 32, 8, 5, .39)}`; }
      return h;
    }
  };

  const get = id => scrolls[id] || scrolls.stars;
  window.RitualScrolls = {
    INK, FADED, PAPER, n1,
    add(id, def) { scrolls[id] = def; },
    get,
    // Заполняет все свитки страницы: рисунок места (data-seat), подпись под ним и строку под заголовком.
    fill(cards, intro, sign) {
      const scroll = get(intro);
      cards.forEach(card => {
        const svg = card.querySelector('.sky svg'), h = S ? scroll.draw(cards.length, sign, Number(card.dataset.seat)) : '';
        if (!h) return;
        svg.innerHTML = h;
        svg.setAttribute('aria-label', scroll.label);
        card.querySelector('.sky small').textContent = scroll.caption;
        card.querySelector('header p').textContent = scroll.lead;
      });
    }
  };
})();
