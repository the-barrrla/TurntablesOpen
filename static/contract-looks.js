/* Тематики договора: рисунки и повадки бумаги. Подключается до contract-paper.js и только отдаёт ему данные.
   Цвета, шрифты и узоры — static/contract-looks.css, тексты заготовок — turntables/contracts_themes.py.
     ink, hot, glow — чернила, жар свежей подписи и свет вокруг; up — искры вверх (> 0) или вниз (< 0); bit — из чего искры
     end   — как гибнет нарушенный лист: burn, drown, melt, dust — кромка идёт по листу; shatter, tear, claws, shred, cut, bolt — куски; void — затягивает в печать
     flood — цвет того, что топит лист, если он не цвета света; cols — разноцветные искры
     em    — знак (100 × 100), art — силуэт снизу (700 × 300), mid — бледный знак в середине листа (200 × 200), corner — уголок (60 × 60, левый верхний)
     seal  — форма печати, shape — форма листа: точки по краю, отступ в em, поэтому от размера и пропорций листа не зависит */
(function () {
  'use strict';
  const TAU = Math.PI * 2, f1 = v => (+v).toFixed(1);
  const rng = s => () => { s = s + 0x6D2B79F5 | 0; let t = Math.imul(s ^ s >>> 15, 1 | s); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
  const rot = (n, x, y, inner, from) => Array.from({length: n}, (_, i) => `<g transform="rotate(${f1((from || 0) + 360 / n * i)} ${x} ${y})">${inner}</g>`).join('');
  const ln = (d, w) => `<path class="ln" stroke-width="${w || 5}" d="${d}"/>`;
  const dot = (x, y, r, cls) => `<circle${cls ? ` class="${cls}"` : ''} cx="${x}" cy="${y}" r="${r}"/>`;
  const gear = (x, y, r, n, hole) => `<path d="${gearPath(x, y, r, n)}"/>` + (hole ? dot(x, y, hole, 'cut') : '');
  function gearPath(x, y, r, n) { let d = ''; for (let i = 0; i < n; i++) [[.0, .82], [.18, .82], [.27, 1], [.55, 1], [.64, .82]].forEach(([a, k], j) => { const t = (i + a) / n * TAU; d += (i || j ? 'L' : 'M') + f1(x + Math.cos(t) * r * k) + ' ' + f1(y + Math.sin(t) * r * k); }); return d + 'Z'; }

  /* ---------- форма листа ---------- */
  const at = (p, e) => e ? `calc(${f1(p * 100)}% ${e < 0 ? '-' : '+'} ${Math.abs(e).toFixed(2)}em)` : f1(p * 100) + '%';
  // n точек на сторону, depth(сторона, доля, номер) — отступ внутрь; corner — срез угла в em (число или функция)
  function edge(nx, ny, depth, corner) {
    const c = typeof corner === 'function' ? corner : () => corner || 0, out = [], C = [0, 1, 2, 3].map(i => [c(i, 0), c(i, 1)]);
    const side = (s, n, a, b) => { for (let i = 0; i <= n; i++) { const p = i / n, d = Math.max(0, depth(s, p, i)), e = a * (1 - p) - b * p; out.push(s === 0 ? [at(p, e), at(0, d)] : s === 1 ? [at(1, -d), at(p, e)] : s === 2 ? [at(1 - p, -e), at(1, -d)] : [at(0, d), at(1 - p, -e)]); } };
    side(0, nx, C[0][0], C[1][0]); side(1, ny, C[1][1], C[2][1]); side(2, nx, C[2][0], C[3][0]); side(3, ny, C[3][1], C[0][1]);
    return 'polygon(' + out.map(p => p.join(' ')).join(', ') + ')';
  }
  const noise = (seed, a, b) => { const r = rng(seed); return () => a + r() * (b - a); };
  const torn = (seed, d) => edge(34, 40, noise(seed, 0, d), d);
  const scallop = () => edge(22 * 6, 28 * 6, (s, p) => .42 * (1 - Math.abs(Math.sin(p * Math.PI * (s % 2 ? 28 : 22)))), .1);
  // вогнутые углы, как у билета
  function ticket(r) { const q = []; const arc = (px, py, a0) => { for (let i = 0; i <= 7; i++) { const a = (a0 - i / 7 * 90) * Math.PI / 180; q.push(at(px, Math.cos(a) * r) + ' ' + at(py, Math.sin(a) * r)); } }; arc(0, 0, 90); arc(1, 0, 180); arc(1, 1, 270); arc(0, 1, 360); return `polygon(${q.join(', ')})`; }
  const hide = () => { const r = noise(41, 0, .3), k = p => Math.pow(Math.sin(p * Math.PI), .55); return edge(26, 30, (s, p) => (s === 0 ? .75 : s === 2 ? .85 : 1.05) * k(p) + r() + .12 * Math.sin(p * 19), .5); };
  const slab = () => { const r = noise(77, 0, .22), c = noise(5, .5, 1.5); return edge(9, 11, () => r(), () => c()); };
  const ice = () => { const r = noise(23, 0, .7), c = noise(9, 1.2, 2.6); return edge(5, 7, (s, p, i) => i % 2 ? r() : .05, () => c()); };

  /* ---------- повторяющиеся рисунки ---------- */
  function web(n, R, step) { let d = ''; const a = i => i / (n - 1) * Math.PI / 2; for (let i = 0; i < n; i++) d += `M0 0L${f1(Math.cos(a(i)) * R)} ${f1(Math.sin(a(i)) * R)}`; for (let q = step; q < R; q += step) { d += `M${f1(q)} 0`; for (let i = 1; i < n; i++) { const m = (a(i) + a(i - 1)) / 2, k = q * .84; d += `Q${f1(Math.cos(m) * k)} ${f1(Math.sin(m) * k)} ${f1(Math.cos(a(i)) * q)} ${f1(Math.sin(a(i)) * q)}`; } } return d; }
  function rose(x, y, r) { return `<g transform="translate(${x} ${y}) scale(${r / 20})">${rot(5, 0, 0, '<path class="a" d="M0 0C-14-4-13-20 0-20S14-4 0 0Z"/>')}<path class="ln" stroke-width="2.6" d="M-7 1a7 7 0 1 1 7 7a5 5 0 1 1 2-9"/></g>`; }
  function leaf(x, y, a, k) { return `<path class="b" transform="translate(${x} ${y}) rotate(${a}) scale(${k || 1})" d="M0 0C8-12 24-12 34 0C24 12 8 12 0 0Z"/>`; }
  const ticks = (n, r1, r2) => { let d = ''; for (let i = 0; i < n; i++) { const a = i / n * TAU; d += `M${f1(100 + Math.cos(a) * r1)} ${f1(100 + Math.sin(a) * r1)}L${f1(100 + Math.cos(a) * r2)} ${f1(100 + Math.sin(a) * r2)}`; } return d; };
  const poly = (n, r, k, from) => { let d = ''; for (let i = 0; i <= n; i++) { const a = ((from || -90) + 360 / n * k * i) * Math.PI / 180; d += (i ? 'L' : 'M') + f1(100 + Math.cos(a) * r) + ' ' + f1(100 + Math.sin(a) * r); } return d + 'Z'; };
  const ring = (r, w) => `<circle class="ln" stroke-width="${w || 1}" cx="100" cy="100" r="${r}"/>`;
  function guilloche() { let d = ''; for (let k = 0; k < 9; k++) { for (let i = 0; i <= 90; i++) { const a = i / 90 * TAU, r = 62 + 26 * Math.sin(a * 8 + k * .7) * Math.cos(k * .35); d += (i ? 'L' : 'M') + f1(100 + Math.cos(a) * r) + ' ' + f1(100 + Math.sin(a) * r); } } return ln(d, .7); }
  function scales() { let d = ''; for (let y = 0; y < 7; y++) for (let x = -1; x < 15; x++) { const X = x * 50 + (y % 2) * 25, Y = 40 + y * 40; d += `M${X} ${Y}C${X} ${Y + 34} ${X + 14} ${Y + 48} ${X + 25} ${Y + 56}C${X + 36} ${Y + 48} ${X + 50} ${Y + 34} ${X + 50} ${Y}`; } return ln(d, 2.5); }

  const SKULL = '<path d="M50 10C27 10 14 26 14 45c0 12 6 20 14 25v14h9v-9h6v11h14V75h6v9h9V70c8-5 14-13 14-25C86 26 73 10 50 10Z"/><path class="cut" d="M26 47a10 10 0 1 1 20 1c-1 8-19 9-20-1ZM54 48a10 10 0 1 1 20-1c-1 10-19 9-20 1ZM50 56l-6 10h12Z"/>';
  const PINE = (x, y, h) => `<path class="b" d="M${x} ${y - h}l${f1(h * .14)} ${f1(h * .3)}h${f1(-h * .06)}l${f1(h * .14)} ${f1(h * .28)}h${f1(-h * .07)}l${f1(h * .17)} ${f1(h * .42)}h${f1(-h * .64)}l${f1(h * .17)} ${f1(-h * .42)}h${f1(-h * .07)}l${f1(h * .14)} ${f1(-h * .28)}h${f1(-h * .06)}Z"/>`;
  const STONE = (x, y, w, h) => `<path class="b" d="M${x} ${y}V${y - h + w / 2}a${w / 2} ${w / 2} 0 0 1 ${w} 0V${y}Z"/>`;

  /* ---------- тематики ---------- */
  const L = {
    // ---- тьма
    crypt: {ink: [198, 226, 196], hot: [240, 255, 230], glow: [110, 220, 140], up: .3, bit: 'dot', end: 'dust', seal: 'shield', shape: torn(11, .55), em: SKULL,
      art: `<path class="a" d="M0 300V236C120 214 240 244 350 224C470 204 590 238 700 218V300Z"/>${STONE(70, 262, 62, 92)}${STONE(178, 270, 48, 64)}${STONE(500, 262, 56, 84)}<path class="b" d="M396 266v-62h-22v-14h22v-26h14v26h22v14h-22v62zM610 270V170c-26-8-30-26-50-32 20-2 32 6 44 16-2-24-16-34-20-54 16 10 26 24 32 42 2-26 16-36 30-50-2 22-14 34-18 52 12-8 22-10 34-8-16 6-24 16-38 24v110z"/><path class="b" d="M0 300V268C200 250 480 276 700 258V300Z"/>`,
      corner: '<path d="M8 20a7 7 0 1 1 8-10a7 7 0 1 1 6 11L46 45a7 7 0 1 1-4 9a7 7 0 1 1-7-9Z" transform="scale(.8)"/>'},
    deep: {ink: [196, 255, 238], hot: [235, 255, 250], glow: [60, 230, 190], up: .5, bit: 'bubble', end: 'void', seal: 'eye', shape: '', mid: rot(8, 100, 100, '<path class="ln" stroke-width="3" d="M100 78C92 50 118 40 104 8"/>') + '<path class="ln" stroke-width="2.4" d="M44 100C70 66 130 66 156 100C130 134 70 134 44 100Z"/>' + ring(20, 2.4),
      em: '<path d="M6 40C24 14 76 14 94 40C76 66 24 66 6 40Z"/><circle class="cut" cx="50" cy="40" r="17"/><ellipse cx="50" cy="40" rx="5" ry="13"/>' + ln('M26 66C22 78 34 82 26 94M42 70C40 80 50 84 44 96M58 70C62 80 52 86 60 96M74 66C80 76 68 84 78 94', 6),
      art: '<g class="tn"><path stroke-width="34" d="M40 330C20 250 110 250 90 180C80 140 36 150 44 180"/><path stroke-width="24" d="M190 330C230 260 150 240 180 180C200 150 230 170 214 192"/><path stroke-width="38" d="M640 330C680 250 590 240 620 160C634 124 680 136 668 166"/><path stroke-width="24" d="M500 330C470 270 550 250 520 190C506 164 476 180 490 200"/><path stroke-width="18" d="M340 330C360 290 320 270 344 236"/></g>'},
    vamp: {ink: [255, 96, 104], hot: [255, 190, 190], glow: [230, 20, 50], up: -.5, bit: 'drop', end: 'melt', seal: 'wax', shape: ticket(1.7),
      em: '<path d="M50 40l6-12 4 9c9-1 11-9 13-16 13 5 22 18 25 37-8-6-16-6-20 2-5-6-11-4-14 2L50 86 36 62c-3-6-9-8-14-2-4-8-12-8-20-2 3-19 12-32 25-37 2 7 4 15 13 16l4-9Z"/>',
      art: '<path class="a" d="M0 300V250C140 226 260 262 380 236C500 214 600 248 700 230V300Z"/><path class="b" d="M210 300V196h14v-46l-6-4 17-44 17 44-6 4v46h22v-30h12v-60l-7-4 23-58 23 58-7 4v60h12v30h26v-64l-6-4 18-48 18 48-6 4v64h20v-22l-5-3 15-34 15 34-5 3V300Z"/><path class="cut" d="M282 160v-14a6 6 0 0 1 12 0v14ZM365 178v-12a5 5 0 0 1 10 0v12Z"/>',
      corner: ln('M3 57V24C3 12 12 3 24 3H57M12 46C12 26 26 12 46 12M12 46c8-4 14 0 13 8M46 12c-4 8 0 14 8 13', 2.2) + dot(24, 24, 4)},
    drow: {ink: [226, 206, 255], hot: [255, 255, 255], glow: [180, 100, 255], up: -.2, bit: 'star', end: 'cut', seal: 'wax', shape: '',
      em: '<ellipse cx="50" cy="64" rx="15" ry="19"/><circle cx="50" cy="39" r="9"/><path class="cut" d="M50 52l5 8-5 7-5-7ZM50 68l4 6-4 5-4-5Z"/>' + ln('M43 42C30 36 25 24 24 8M57 42C70 36 75 24 76 8M40 50C26 46 14 40 8 26M60 50C74 46 86 40 92 26M38 60C24 60 14 68 6 80M62 60C76 60 86 68 94 80M40 72C32 78 28 86 26 96M60 72C68 78 72 86 74 96', 4.5),
      art: '<path class="a" d="M0 300V210l26 50 20-94 26 104 24-52 30 62 34-40 40 46 50-22 60 26 60-24 70 24 60-34 40 32 36-64 24 60 30-108 24 100 22-40 24 38V300Z"/><path class="b" d="M0 300V262l60 22 90-14 120 18 150-14 130 14 90-24 60 14V300Z"/>',
      corner: ln(web(5, 58, 11), 1.3)},
    witch: {ink: [58, 44, 30], hot: [190, 255, 120], glow: [120, 220, 60], up: .6, bit: 'bubble', end: 'melt', seal: 'stain', shape: torn(31, .8),
      em: '<path d="M14 42h72v9h-6c3 6 5 11 5 16 0 9-5 16-12 21l5 9h-9l-5-6a42 42 0 0 1-28 0l-5 6h-9l5-9c-7-5-12-12-12-21 0-5 2-10 5-16h-6Z"/>' + dot(34, 28, 7) + dot(54, 18, 10) + dot(70, 32, 6),
      art: '<path class="a" d="M0 300V262C130 240 260 270 380 252C500 236 610 262 700 246V300Z"/><path class="b" d="M92 270c4-26 2-36 0-46-26 6-42-2-46-12 12-34 88-34 102 0-6 10-20 16-38 12 0 14 2 28 8 46ZM176 272c2-16 2-22 0-28-14 2-24-2-26-8 8-20 46-20 54 0-4 6-10 8-18 8 0 8 2 16 4 28ZM520 266V176h-20l58-64 12 12 6-24 14 4-6 32 34 40h-22v90ZM548 216h20v-22h-20ZM430 274c0-40-8-60-20-80M430 274c2-36 10-56 24-72"/>' + leaf(410, 194, -110, .7) + leaf(418, 224, -160, .7) + leaf(454, 202, -60, .7) + leaf(440, 230, -20, .7),
      corner: ln('M6 54C14 34 30 18 54 8', 2.6) + leaf(18, 34, -100, .5) + leaf(18, 36, -10, .5) + leaf(32, 20, -110, .5) + leaf(34, 20, 6, .5)},
    // ---- природа и стихии
    frost: {ink: [22, 74, 128], hot: [255, 255, 255], glow: [130, 215, 255], up: -.35, bit: 'flake', end: 'shatter', seal: 'hex', shape: ice(),
      em: rot(6, 50, 50, '<path d="M47 50V7l3-5 3 5v43ZM50 36L36 25l3-5 11 8 11-8 3 5ZM50 22l-9-7 3-4 6 4 6-4 3 4Z"/>'),
      art: '<path class="a" d="M0 300V200L46 128 92 220 128 170 176 250 236 206 280 262 350 236 420 262 470 200 512 246 560 120 604 214 640 156 700 234V300Z"/><path class="b" d="M46 128L60 220 24 300H0V200ZM560 120l10 110-40 70h-50l32-54ZM640 156l4 90-30 54h-30l20-86Z"/>',
      corner: ln('M4 4L54 54M22 22V6M22 22H6M36 36V16M36 36H16M46 46V32M46 46H32', 2.4)},
    storm: {ink: [214, 240, 255], hot: [255, 255, 255], glow: [110, 190, 255], up: .15, bit: 'zap', end: 'bolt', seal: 'burst', shape: '',
      em: '<path d="M62 3L18 56h24L30 97 82 40H56Z"/>',
      art: '<path class="a" d="M0 300V230L70 180 120 220 200 140 280 230 340 200 420 252 500 168 580 236 640 196 700 240V300Z"/><path class="b" d="M206 0L176 74h22L172 142l58-84h-24L236 0ZM560 0l-24 54h18l-22 58 48-70h-20L586 0Z"/>',
      corner: '<path d="M34 2L10 30h12L8 58 44 22H30L46 2Z"/>'},
    wild: {ink: [52, 26, 14], hot: [255, 190, 110], glow: [220, 100, 30], up: .3, bit: 'dot', end: 'claws', seal: 'paint', shape: hide(),
      em: '<path d="M50 48c15 0 27 14 27 28 0 11-10 15-17 12-7-3-13-3-20 0-7 3-17-1-17-12 0-14 12-28 27-28Z"/><ellipse cx="17" cy="46" rx="9" ry="13" transform="rotate(-24 17 46)"/><ellipse cx="37" cy="25" rx="9" ry="14" transform="rotate(-8 37 25)"/><ellipse cx="63" cy="25" rx="9" ry="14" transform="rotate(8 63 25)"/><ellipse cx="83" cy="46" rx="9" ry="13" transform="rotate(24 83 46)"/>',
      art: '<path class="a" d="M0 300V230L110 150 190 214 290 120 400 220 500 160 600 226 700 180V300Z"/>' + [[40, 276, 90], [96, 284, 120], [150, 288, 74], [540, 284, 100], [596, 280, 130], [656, 286, 86]].map(p => PINE(p[0], p[1], p[2])).join('') + '<path class="b" d="M0 300V276C200 262 460 286 700 268V300Z"/>',
      corner: ln('M8 50L26 14M20 54L40 14M34 54L52 18', 3.4)},
    sea: {ink: [24, 54, 82], hot: [220, 250, 255], glow: [60, 170, 210], up: -.4, bit: 'drop', end: 'drown', seal: 'wax', shape: torn(53, .7),
      em: '<circle class="ln" stroke-width="6" cx="50" cy="14" r="8"/><path d="M46 24h8v9h16v8H54v40c14-2 24-11 27-24l-8 3 11-19 11 19-7-2C85 78 70 92 50 96 30 92 15 78 12 58l-7 2 11-19 11 19-8-3c3 13 13 22 27 24V41H30v-8h16Z"/>',
      art: '<path class="b" transform="translate(-104 -10)" d="M470 196l22 34h110l26-42-34 8h-18v-20c30-6 40-22 38-46-10 14-24 18-38 18V82h-8v66c-24 0-44 8-56 30 18-4 36-2 56 0v18ZM548 176v20h-40c4-12 18-18 40-20Z"/><path class="a" d="M0 300V244C30 226 60 226 90 244S150 262 180 244 240 226 270 244 330 262 360 244 420 226 450 244 510 262 540 244 600 226 630 244 680 260 700 248V300Z"/><path class="b" d="M0 300V270C30 254 70 254 100 270S170 286 200 270 270 254 300 270 370 286 400 270 470 254 500 270 570 286 600 270 670 254 700 268V300Z"/>',
      corner: ln('M6 54V22C6 12 12 6 22 6H54M6 40C22 40 40 22 40 6', 4) + dot(40, 40, 4)},
    // ---- город
    thief: {ink: [235, 230, 214], hot: [255, 255, 255], glow: [200, 200, 190], up: .1, bit: 'dot', end: 'tear', seal: 'print', shape: torn(67, 1), knife: 1,
      em: '<path d="M50 98L41 44h18ZM26 34h48v8H26ZM46 14h8v20h-8Z"/>' + dot(50, 10, 7),
      art: '<path class="a" d="M0 300V206h54l30-30 30 30h24V170h20v36h38l44-42 44 42h30v-70h22v70h50l36-36 36 36h40v-46h18v46h50l42-40 42 40h50V300Z"/><path class="cut" d="M72 230h20v24H72ZM232 226h18v22h-18ZM404 232h18v22h-18ZM620 228h20v24h-20Z"/><path class="b" d="M462 206l8-26-4-12 8 6 8-6-2 14 14 24Z"/>'},
    bank: {ink: [18, 62, 44], hot: [230, 255, 190], glow: [150, 210, 90], up: -.3, bit: 'coin', end: 'shred', seal: 'coin', shape: scallop(), mid: guilloche() + ring(92, 1.6) + ring(96, .8),
      em: '<rect x="18" y="76" width="58" height="15" rx="7.5"/><rect x="25" y="57" width="58" height="15" rx="7.5"/><rect x="17" y="38" width="58" height="15" rx="7.5"/><ellipse cx="54" cy="21" rx="29" ry="12"/><path class="cut" d="M54 14l9 7-9 7-9-7Z"/>',
      corner: ln('M4 56V4H56M12 48C12 28 28 12 48 12M12 48a18 18 0 0 1 18-18a18 18 0 0 1 18-18', 1.8) + '<path d="M20 12l8 8-8 8-8-8Z"/>'},
    court: {ink: [24, 26, 34], hot: [255, 214, 150], glow: [150, 160, 190], up: .1, bit: 'dot', end: 'tear', seal: 'stampmark', shape: '',
      em: '<g transform="rotate(38 50 40)"><rect x="30" y="16" width="40" height="26"/><rect x="22" y="11" width="8" height="36" rx="3"/><rect x="70" y="11" width="8" height="36" rx="3"/><rect x="46" y="42" width="8" height="50" rx="3"/></g><path d="M52 86h40v8H52Z"/>',
      art: '<path class="a" d="M60 0h14v300H60ZM146 0h14v300h-14ZM232 0h14v300h-14ZM318 0h14v300h-14ZM404 0h14v300h-14ZM490 0h14v300h-14ZM576 0h14v300h-14ZM648 0h14v300h-14ZM0 96h700v12H0ZM0 214h700v12H0Z"/>'},
    tavern: {ink: [240, 238, 224], hot: [255, 255, 255], glow: [255, 200, 110], up: -.25, bit: 'dot', end: 'dust', seal: 'mugring', shape: '',
      em: '<path d="M18 34h50v52a8 8 0 0 1-8 8H26a8 8 0 0 1-8-8ZM68 42h9a13 13 0 0 1 13 13v14a14 14 0 0 1-14 14h-8v-9h7a6 6 0 0 0 6-6V56a5 5 0 0 0-5-5h-8Z"/>' + dot(24, 26, 10) + dot(40, 19, 13) + dot(58, 25, 12) + '<path class="cut" d="M29 48h6v34h-6ZM41 48h6v34h-6ZM53 48h6v34h-6Z"/>',
      art: '<path class="ln" stroke-width="3.4" d="M44 282V206h52V282ZM96 222h14q12 0 12 14v18q0 14-14 14H96M40 206q-6-16 12-18q6-18 24-10q22-6 22 14q10 10-2 14M60 224v40M78 224v40M570 282c-24-20-24-62 0-82h70c24 20 24 62 0 82ZM558 222h94M556 262h96M600 200v82M200 282l12-56q-22-10-10-42h44q12 32-10 42l12 56ZM420 286q40-26 80 0M430 270l60-34M446 236l-16 34M474 226l10 14"/>'},
    // ---- власть и честь
    royal: {ink: [62, 16, 62], hot: [255, 226, 150], glow: [240, 180, 70], up: .3, bit: 'star', end: 'cut', seal: 'rosette', shape: '',
      em: '<path d="M50 3c12 14 13 26 6 44 7-19 29-19 32-3 2 11-8 17-17 11 3-2 1-8-4-7-6 1-9 6-10 11h13v9H56c0 12 4 18-6 29-10-11-6-17-6-29H30v-9h13c-1-5-4-10-10-11-5-1-7 5-4 7-9 6-19 0-17-11 3-16 25-16 32 3-7-18-6-30 6-44Z"/>',
      art: '<path class="a" d="M0 300V288C120 262 230 250 350 250S580 262 700 288V300Z"/><path class="b" d="M302 252l-14-58 32 22 30-44 30 44 32-22-14 58Z"/>',
      corner: ln('M3 58V16C3 8 8 3 16 3H58M10 44C10 24 24 10 44 10M10 44c10-2 14 4 11 11M44 10c-2 10 4 14 11 11', 2.4) + '<path d="M22 14c6 4 8 8 6 14 6-2 10 0 14 6-6 0-10 0-14 4 0-8-6-14-14-10 4-4 8-6 8-14Z"/>'},
    dwarf: {ink: [250, 214, 140], hot: [255, 255, 226], glow: [255, 170, 60], up: .5, bit: 'dot', end: 'shatter', seal: 'octa', shape: slab(),
      em: '<path d="M8 46h84v9c-16 2-26 9-28 19v7h14v12H22V81h14v-7C34 64 24 57 8 55Z"/><path d="M22 8h34v24H22ZM56 15h36v9H56Z"/>',
      art: '<path class="a" d="M0 300V120h50l14 26v128h30V146l14-26h64l14 26v128h30V146l14-26h140l14 26v128h30V146l14-26h64l14 26v128h30V146l14-26h106V300Z"/>',
      corner: ln('M4 56V4H56M14 56V14H56M26 56V40H40V26H56M4 26H26V4', 3)},
    dragon: {ink: [255, 206, 104], hot: [255, 250, 210], glow: [255, 120, 30], up: 1, bit: 'dot', end: 'burn', seal: 'coin', shape: ticket(1.3),
      em: '<path d="M3 56C22 26 78 26 97 56 78 86 22 86 3 56ZM14 34L18 4l14 22ZM40 24L50 0l10 24ZM68 26L82 4l4 30Z"/><path class="cut" d="M50 34c10 15 10 29 0 44-10-15-10-29 0-44Z"/>',
      art: scales(),
      corner: '<path d="M2 2C30 2 52 12 58 34 48 24 38 20 28 22c6 6 8 12 6 20-6-8-12-12-20-12 2 8 0 16-4 26C4 40 2 20 2 2Z"/>'},
    wed: {ink: [116, 34, 62], hot: [255, 230, 236], glow: [255, 140, 170], up: -.3, bit: 'petal', end: 'dust', seal: 'heart', shape: scallop(),
      em: '<circle class="ln" stroke-width="7" cx="35" cy="66" r="24"/><circle class="ln" stroke-width="7" cx="65" cy="66" r="24"/><path d="M50 34C36 25 33 15 39 9c4-4 9-2 11 3 2-5 7-7 11-3 6 6 3 16-11 25Z"/>',
      art: [[60, 262, 34], [128, 284, 24], [640, 262, 34], [572, 284, 24], [206, 294, 16], [494, 294, 16]].map(p => rose(p[0], p[1], p[2])).join('') + leaf(92, 252, -50, 1.3) + leaf(150, 272, -20) + leaf(24, 226, -80, 1.2) + leaf(608, 252, -130, 1.3) + leaf(550, 272, -160) + leaf(676, 226, -100, 1.2),
      corner: ln('M4 56C6 28 28 6 56 4', 1.6) + rose(17, 17, 13) + leaf(26, 10, -6, .55) + leaf(10, 26, 96, .55)},
    arena: {ink: [84, 34, 16], hot: [255, 226, 160], glow: [240, 150, 50], up: .2, bit: 'dot', end: 'cut', seal: 'coin', shape: torn(83, .3),
      em: '<path d="M50 14c22 0 35 14 35 34v44H63V66l-13 9-13-9v26H15V48C15 28 28 14 50 14Z"/><path d="M26 16C30-2 70-2 74 16 60 8 40 8 26 16Z"/><path class="cut" d="M24 46h20l4 9H29ZM76 46H56l-4 9h19Z"/>',
      art: '<path class="a" d="M0 300V150C120 124 240 112 350 112S580 124 700 150V300Z"/><path class="cut" d="' + Array.from({length: 11}, (_, i) => { const x = 22 + i * 61; return `M${x} 212v-28a18 18 0 0 1 36 0v28ZM${x} 292v-34a18 18 0 0 1 36 0v34Z`; }).join('') + '"/>',
      corner: ln('M8 56C6 32 20 12 44 6', 2.4) + [0, 1, 2, 3].map(i => leaf(9 + i * 9, 42 - i * 11, -130 + i * 14, .42) + leaf(10 + i * 9, 40 - i * 10, -30 + i * 14, .42)).join('')},
    // ---- диковины
    gnome: {ink: [236, 248, 255], hot: [255, 236, 170], glow: [255, 190, 80], up: .3, bit: 'square', end: 'parts', seal: 'gear', shape: ticket(.01), mid: ring(88, .8) + ring(60, .8) + ln('M4 100H196M100 4V196M38 38L162 162M162 38L38 162', .6) + `<path class="ln" stroke-width="1" d="${gearPath(100, 100, 76, 18)}"/><path class="ln" stroke-width="1" d="${gearPath(100, 100, 34, 10)}"/>` + ticks(48, 88, 92).replace(/^/, '<path class="ln" stroke-width=".8" d="') + '"/>',
      em: gear(40, 58, 36, 10, 14) + gear(78, 24, 21, 8, 7),
      corner: ln('M4 40V4H40M4 16H16V4', 2) + '<circle class="ln" stroke-width="2" cx="28" cy="28" r="7"/>' + ln('M23 33l10-10', 2)},
    arcane: {ink: [232, 208, 255], hot: [255, 255, 255], glow: [170, 90, 255], up: .4, bit: 'star', end: 'burn', seal: 'star', shape: '', mid: ring(94, 1.6) + ring(86, .8) + ring(48, 1) + ln(poly(7, 86, 3) + poly(7, 48, 2), 1) + rot(14, 100, 100, '<path class="ln" stroke-width="1.4" d="M97 12h6M100 8v8M96 16l8-8"/>'),
      em: '<path d="M6 36c16-6 32-4 41 4v52c-9-8-25-10-41-4ZM94 36c-16-6-32-4-41 4v52c9-8 25-10 41-4Z"/><path d="M50 2l4 11 11 4-11 4-4 11-4-11-11-4 11-4Z"/>',
      corner: '<path d="M22 4l4 14 14 4-14 4-4 14-4-14-14-4 14-4Z"/>' + dot(48, 10, 2.6) + dot(10, 48, 2.6)},
    djinn: {ink: [255, 226, 150], hot: [255, 255, 230], glow: [60, 220, 220], up: .4, bit: 'dot', end: 'dust', seal: 'star', shape: ticket(2.1),
      em: '<path d="M4 50c10 0 17 2 24 6 6-7 14-10 24-10s20 3 26 9c7-3 12-9 18-18 1 22-12 34-28 40v7h9v8H27v-8h9v-7C20 71 10 62 4 50ZM40 40a12 9 0 0 1 24 0Z"/>' + dot(52, 28, 4) + ln('M10 42C2 32 16 26 8 14c-2-4 0-8 4-10', 4),
      art: '<path class="a" d="M0 300V236C90 190 190 210 270 236C370 270 480 196 700 224V300Z"/><path class="b" d="M430 232v-52h10v-50l-4-4 10-26 10 26-4 4v50h16c0-34 34-40 40-62 6 22 40 28 40 62h16v-50l-4-4 10-26 10 26-4 4v50h10v56ZM96 240c4-40 2-60-6-86-14-6-26 0-34 12 0-18 14-26 30-22-6-10-16-14-26-10 12-12 28-6 34 6 4-14 16-20 30-14-10 0-18 6-20 16 16-6 28 4 28 20-6-10-16-16-28-12 6 28 8 52 4 90Z"/><path class="b" d="M0 300V276C160 246 330 290 470 272C570 260 640 268 700 262V300Z"/>',
      corner: ln('M30 4C30 18 18 30 4 30M42 4C42 26 26 42 4 42M56 4C44 10 46 20 34 22M4 56C10 44 20 46 22 34', 2) + '<path d="M34 34c8 0 14 6 14 14-8 0-14-6-14-14Z"/>'},
    clock: {ink: [40, 34, 28], hot: [255, 232, 170], glow: [230, 180, 90], up: 0, bit: 'square', end: 'shatter', seal: 'gear', shape: '', mid: ring(96, 2) + ring(90, .8) + ln(ticks(60, 84, 90), 1) + ln(ticks(12, 74, 90), 3) + ln('M100 100L64 62M100 108V32', 3) + '<circle cx="100" cy="100" r="5"/>' + ring(24, .8),
      em: '<path d="M20 3h60v9h-7c0 20-11 28-17 38 6 10 17 18 17 38h7v9H20v-9h7c0-20 11-28 17-38-6-10-17-18-17-38h-7Z"/><path class="cut" d="M37 26h26c-3 8-8 12-13 19-5-7-10-11-13-19ZM35 86c2-12 9-15 15-24 6 9 13 12 15 24Z"/>',
      corner: gear(16, 16, 15, 9, 5) + gear(40, 11, 9, 7, 3) + gear(11, 40, 9, 7, 3)},
    circus: {ink: [36, 30, 92], hot: [255, 250, 200], glow: [255, 190, 60], up: -.5, bit: 'square', cols: [[255, 90, 90], [255, 214, 90], [90, 200, 255], [150, 240, 130], [255, 150, 230]], end: 'shred', seal: 'burst', shape: '',
      em: '<path d="M48 2h4v4l18 6-18 6v4c12 14 26 22 42 26l-5 10v36H62V72L50 62 38 72v22H11V58L6 48c16-4 30-12 42-26Z"/><path class="cut" d="M32 42l-7 14v30h-6V54ZM68 42l7 14v30h6V54Z"/>',
      art: '<path class="a" d="M0 300V240L90 190 180 240V300ZM260 300V206L350 140 440 206V300ZM520 300V240L610 190 700 240V300Z"/><path class="b" d="M86 190v-26l26 9-26 9ZM346 140v-30l30 10-30 10ZM606 190v-26l26 9-26 9ZM326 300v-60l24-20 24 20v60ZM76 300v-40l14-12 14 12v40ZM596 300v-40l14-12 14 12v40Z"/>'},
    east: {ink: [22, 20, 22], hot: [255, 120, 90], glow: [220, 60, 40], up: .15, bit: 'petal', end: 'drown', flood: [92, 86, 96], seal: 'hanko', shape: '',
      em: '<path d="M2 14c30 10 66 10 96 0l2 13c-32 9-68 9-100 0ZM12 42h76v9H12ZM24 28h11l-3 66H19ZM65 28h11l5 66H68ZM45 28h10v14H45Z"/>',
      art: '<path class="a" d="M0 300V230C60 190 90 120 130 104C160 122 176 180 220 206C260 188 280 160 306 152C340 172 360 214 420 230C480 214 520 196 560 190C610 206 650 226 700 232V300Z"/><path class="b" d="M0 300V268C80 246 150 238 220 252C330 270 450 246 700 270V300ZM0 118C44 128 84 122 118 96c-6 20-22 30-40 34 20 0 34-2 50-12-20 26-62 34-128 22Z"/>'}
  };

  /* ---------- печати: сургуч бывает не у всех ---------- */
  const blob = (n, k, seed) => { const r = rng(seed); let d = ''; const p = Array.from({length: n}, (_, i) => { const a = i / n * TAU, q = 46 * (1 - r() * k); return [50 + Math.cos(a) * q, 50 + Math.sin(a) * q]; }); p.forEach((v, i) => { const w = p[(i + 1) % n], m = [(v[0] + w[0]) / 2, (v[1] + w[1]) / 2]; d += i ? `Q${f1(v[0])} ${f1(v[1])} ${f1(m[0])} ${f1(m[1])}` : `M${f1(m[0])} ${f1(m[1])}`; }); const v = p[0], w = p[1]; return d + `Q${f1(v[0])} ${f1(v[1])} ${f1((v[0] + w[0]) / 2)} ${f1((v[1] + w[1]) / 2)}Z`; };
  const starry = (n, a, b) => { let d = ''; for (let i = 0; i < n * 2; i++) { const t = i / n / 2 * TAU - Math.PI / 2, r = i % 2 ? b : a; d += (i ? 'L' : 'M') + f1(50 + Math.cos(t) * r) + ' ' + f1(50 + Math.sin(t) * r); } return d + 'Z'; };
  const reg = (n, r, from) => { let d = ''; for (let i = 0; i < n; i++) { const t = i / n * TAU + from; d += (i ? 'L' : 'M') + f1(50 + Math.cos(t) * r) + ' ' + f1(50 + Math.sin(t) * r); } return d + 'Z'; };
  // body — тело печати, rim — ободок, k — размер знака
  const SEAL = {
    shield: {body: '<path class="wax" d="M50 1C64 8 80 11 94 10C98 50 84 84 50 100C16 84 2 50 6 10C20 11 36 8 50 1Z"/>', rim: '<path class="rim" d="M50 11C62 16 74 18 85 18C87 50 77 77 50 90C23 77 13 50 15 18C26 18 38 16 50 11Z"/>', k: .52},
    eye: {body: `<path class="wax" d="${blob(9, .22, 8)}"/>`, rim: '<path class="rim" d="M12 50C30 22 70 22 88 50C70 78 30 78 12 50Z"/>', k: 1, em: '<circle cx="50" cy="50" r="17"/><ellipse class="cut" cx="50" cy="50" rx="5" ry="14"/>'},
    stain: {body: `<path class="wax" d="${blob(13, .2, 21)}"/>` + dot(4, 80, 6, 'wax') + dot(97, 22, 4, 'wax'), rim: '', k: .62},
    hex: {body: `<path class="wax" d="${reg(6, 50, -Math.PI / 2)}"/><path class="facet" d="M50 0L93 25 50 50 7 25ZM50 50V100L7 75V25Z"/>`, rim: `<path class="rim" d="${reg(6, 40, -Math.PI / 2)}"/>`, k: .54},
    burst: {body: `<path class="wax" d="${starry(16, 52, 42)}"/>`, rim: '<circle class="rim" cx="50" cy="50" r="35"/>', k: .5},
    paint: {body: '', rim: '', k: .96},
    print: {body: '', rim: `<path class="rim" d="${[8, 15, 22, 29, 36].map((r, i) => `M${50 - r} ${f1(56 + r * .5)}V${f1(50 - i)}a${r} ${f1(r * 1.15)} 0 0 1 ${r * 2} 0V${f1(60 + r * .7 - i * 2)}`).join('')}M50 48V88"/>`, k: 0},
    coin: {body: dot(50, 50, 49, 'wax') + ln(ticks(60, 43, 48).replace(/-?\d+\.\d/g, v => f1(v - 50)), 1.4), rim: '<circle class="rim" cx="50" cy="50" r="39"/>', k: .58},
    stampmark: {body: '', rim: '<circle class="rim" cx="50" cy="50" r="46"/><circle class="rim" cx="50" cy="50" r="34"/>' + ln(ticks(24, 37, 43).replace(/-?\d+\.\d/g, v => f1(v - 50)), 2.4), k: .48},
    mugring: {body: '', rim: `<path class="rim" style="stroke-width:7" d="M88 34A42 42 0 1 0 84 74M90 44A42 42 0 0 1 89 62"/>` + dot(95, 86, 3, 'wax') + dot(8, 12, 2.4, 'wax'), k: .56},
    rosette: {body: '<path class="tail" d="M30 74L18 128 34 118 46 130 52 80ZM70 74L82 128 66 118 54 130 48 80Z"/><path class="wax" d="' + starry(20, 51, 45) + '"/>', rim: '<circle class="rim" cx="50" cy="50" r="36"/>', k: .54},
    octa: {body: `<path class="wax" d="${reg(8, 51, Math.PI / 8)}"/>`, rim: `<path class="rim" d="${reg(8, 41, Math.PI / 8)}"/>`, k: .54},
    heart: {body: '<path class="wax" d="M50 98C14 74-2 50 4 26C10 2 40-2 50 20C60-2 90 2 96 26C102 50 86 74 50 98Z"/>', rim: '<path class="rim" d="M50 86C22 66 9 48 14 29C19 12 42 10 50 32C58 10 81 12 86 29C91 48 78 66 50 86Z"/>', k: .42},
    gear: {body: `<path class="wax" d="${gearPath(50, 50, 52, 14)}"/>`, rim: '<circle class="rim" cx="50" cy="50" r="36"/>', k: .5},
    star: {body: `<path class="wax" d="${starry(8, 54, 41)}"/>`, rim: '<circle class="rim" cx="50" cy="50" r="33"/>', k: .48},
    hanko: {body: '<path class="wax" d="M6 4L95 6 96 94 4 97Z"/>', rim: '<path class="rim" d="M13 12L87 13 88 87 12 89Z"/>', k: .6}
  };

  /* ---------- частицы: снег, капли, лепестки, пузыри… (x, y, размер, поворот) ---------- */
  const DRAW = {
    flake(c, s) { c.lineWidth = Math.max(.7, s * .28); c.beginPath(); for (let i = 0; i < 3; i++) { const a = i * Math.PI / 3; c.moveTo(-Math.cos(a) * s * 1.7, -Math.sin(a) * s * 1.7); c.lineTo(Math.cos(a) * s * 1.7, Math.sin(a) * s * 1.7); } c.stroke(); },
    star(c, s) { c.beginPath(); for (let i = 0; i < 8; i++) { const a = i * Math.PI / 4, q = i % 2 ? s * .45 : s * 2; c.lineTo(Math.cos(a) * q, Math.sin(a) * q); } c.fill(); },
    petal(c, s) { c.beginPath(); c.ellipse(0, 0, s * 1.8, s * .9, 0, 0, TAU); c.fill(); },
    square(c, s) { c.fillRect(-s, -s * .6, s * 2, s * 1.2); },
    coin(c, s) { c.beginPath(); c.ellipse(0, 0, s * 1.4, s * .8, 0, 0, TAU); c.fill(); },
    bubble(c, s) { c.lineWidth = Math.max(.7, s * .3); c.beginPath(); c.arc(0, 0, s * 1.4, 0, TAU); c.stroke(); },
    drop(c, s) { c.rotate(-c.__a || 0); c.beginPath(); c.moveTo(0, -s * 2.2); c.quadraticCurveTo(s * 1.3, 0, 0, s); c.quadraticCurveTo(-s * 1.3, 0, 0, -s * 2.2); c.fill(); },
    zap(c, s) { c.lineWidth = Math.max(.7, s * .4); c.beginPath(); c.moveTo(-s * 2, -s); c.lineTo(-s * .2, s * .5); c.lineTo(s * .2, -s * .5); c.lineTo(s * 2, s); c.stroke(); }
  };
  function bit(c, kind, x, y, s, a) {
    const f = DRAW[kind]; if (!f) { c.beginPath(); c.arc(x, y, s, 0, TAU); c.fill(); return; }
    c.save(); c.translate(x, y); if (kind !== 'drop') c.rotate(a || 0); f(c, s); c.restore();
  }

  window.CtrLooks = {L, SEAL, bit, edge, torn, rng};
})();
