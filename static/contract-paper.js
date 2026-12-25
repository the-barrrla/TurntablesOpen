/* Лист договора: бумага, подпись и сцены. Один рисунок на всех экранах — окно игрока, страница, предпросмотр Мастера, телевизор.
   Данные — sheet() из turntables/contracts.py; чего смотрящему знать нельзя, сюда не приходит.
     CtrPaper.make(sheet, {pick})      → лист {el, set(sheet, {play}), fit(w, h)}; pick — строки можно отмечать («попросить изменить»)
     CtrPaper.pad(host, {look, ink, change}) → поле подписи {ink(), clear(), set(ink), look(вид)}
     CtrPaper.scene(host, sheet, kind, {age, tv, done}) → сцена: seal, done, broken, void, bought, fine; {stop()}
   Росчерк — [[x, y, толщина ×10, …], …] в поле 1000 × 300: рисует его везде draw(), поэтому подпись у всех одинаковая.
   Вязь скрытого мелкого шрифта рисуется из номера договора: ни длины, ни числа строк по ней не узнать.
   Тематик много: здесь шесть первых, остальные и общие формы — static/contract-looks.js.
   «Меньше движения» — подписи и печать сразу на месте, сцена стоит на главном кадре. */
(function () {
  'use strict';
  const FW = 1000, FH = 300, PAD = 60, TAU = Math.PI * 2;                      // PAD — запас вокруг поля: свет и искры не обрезаются
  const doc = document, reduced = () => matchMedia('(prefers-reduced-motion: reduce)').matches;
  const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
  const cl = v => Math.max(0, Math.min(1, v)), mix = (a, b, k) => a + (b - a) * k, ease = k => { k = cl(k); return k * k * (3 - 2 * k); };
  const rng = s => () => { s |= 0; s = s + 0x6D2B79F5 | 0; let t = Math.imul(s ^ s >>> 15, 1 | s); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
  const sound = kind => { if (window.FX && FX.onSound && !window.CtrPaper.hush) FX.onSound(kind); };
  // звуки — из записей сайта (static/fx-picks.js): загорелась подпись, штамп и мелодия печати, треск и огонь, перезвон
  const TUNE = {'contract-sign': ['insp-spend'], 'contract-stamp': ['stamp'], 'contract-seal': ['quest-seal'], 'contract-broken': ['dmg-crit', 'fin-charred'], 'contract-done': ['death-ok'], 'contract-void': ['jt-drop'], 'contract-coins': ['coins-count'], 'contract-bought': ['death-ok'], 'contract-fine': ['cond'],
    // лист гибнет по-своему: горит, тонет, тает, осыпается, колется, рвётся, уходит в пустоту
    'contract-burn': ['dmg-crit', 'fin-charred'], 'contract-drown': ['fin-drown'], 'contract-melt': ['fin-melt'], 'contract-dust': ['fin-ash'], 'contract-shatter': ['fin-glass'], 'contract-parts': ['fin-rubble'],
    'contract-tear': ['fin-cut'], 'contract-cut': ['fin-cleave'], 'contract-claws': ['fin-claws'], 'contract-shred': ['fin-flense'], 'contract-bolt': ['fin-bolt'], 'contract-gulp': ['fin-implode']};
  if (window.FX && FX.TUNES) Object.keys(TUNE).forEach(k => { FX.TUNES[k] = (a, tier) => TUNE[k].forEach(n => { if (FX.TUNES[n]) FX.TUNES[n](a, tier); }); });

  // чернила, жар только что написанного и свет вокруг — у каждой бумаги свои
  const X = window.CtrLooks || {L: {}, SEAL: {}};
  const LOOK = {
    hell: {ink: [255, 138, 74], hot: [255, 244, 196], glow: [255, 92, 24], up: 1, name: 'ember'},
    moon: {ink: [222, 232, 255], hot: [255, 255, 255], glow: [120, 170, 255], up: .25, name: 'star', bit: 'star', end: 'dust'},
    guild: {ink: [46, 26, 18], hot: [255, 170, 70], glow: [255, 120, 40], up: .5, name: 'spark', end: 'tear'},
    oath: {ink: [104, 66, 6], hot: [255, 226, 120], glow: [255, 190, 60], up: .6, name: 'spark'},
    hire: {ink: [28, 48, 108], hot: [150, 190, 255], glow: [80, 130, 255], up: .4, name: 'spark', end: 'tear'},
    fey: {ink: [222, 250, 184], hot: [250, 255, 214], glow: [130, 255, 120], up: .35, name: 'fly', bit: 'petal', end: 'dust'}
  };
  Object.assign(LOOK, X.L);
  const look = k => LOOK[k] || LOOK.guild;
  const rgba = (c, a) => `rgba(${c[0] | 0},${c[1] | 0},${c[2] | 0},${a})`;

  /* ---------- рисунки: силуэты и свет ---------- */
  const EMBLEM = {
    hell: '<path d="M50 80C36 72 31 58 34 46C23 43 16 32 19 15C24 29 33 35 41 35H59C67 35 76 29 81 15C84 32 77 43 66 46C69 58 64 72 50 80Z"/><path class="cut" d="M40 50l8 5-8 3zM60 50l-8 5 8 3z"/>',
    moon: '<path d="M63 18A33 33 0 1 0 63 82A27 27 0 1 1 63 18Z"/><path d="M70 36l3 9 9 3-9 3-3 9-3-9-9-3 9-3z"/>',
    guild: '<path d="M47 18h6v8l24 5v4l-3-.5L85 58a11 11 0 0 1-22 0L73 34l-20-4v44h12v6H35v-6h12V30l-20 4L37 58a11 11 0 0 1-22 0L26 34.5 23 35v-4l24-5zM26 41l-7 16h14zM74 41l-7 16h14z"/>',
    oath: '<path d="M22 66a28 28 0 0 1 56 0zM14 72h72v5H14zM47 14h6v17h-6zM18 27l4-4 12 12-4 4zM82 27l-4-4-12 12 4 4zM8 52l1-5 16 4-1 5zM92 52l-1-5-16 4 1 5z"/>',
    hire: '<path d="M22 64L15 30L34 46L50 20L66 46L85 30L78 64ZM23 70h54v8H23z"/>',
    fey: '<path d="M52 86C22 70 20 38 50 12C80 38 80 66 54 82Z"/><path class="cut" d="M49 82C48 60 50 44 50 28l2 0C53 46 53 62 53 82z"/>'
  };
  Object.keys(X.L).forEach(k => { EMBLEM[k] = X.L[k].em; });
  const BLOB = 'M50 3C62 1 70 8 79 14C90 20 96 30 96 43C101 55 95 65 90 75C84 87 75 94 62 96C50 101 39 98 28 93C16 88 8 79 5 66C0 55 2 43 7 32C12 20 20 11 32 8C38 4 44 5 50 3Z';
  const ART = {
    // пламя снизу
    hell: '<path class="a" d="M0 300V214C30 240 44 196 60 150C76 196 70 224 96 232C118 220 112 160 142 108C152 170 172 196 196 214C222 204 214 150 236 132C246 176 268 190 280 222C306 214 312 150 344 90C352 160 372 190 398 220C424 212 418 170 444 146C454 186 470 204 486 226C512 214 508 166 540 118C550 176 566 200 588 222C612 210 612 176 632 158C644 190 656 214 700 206V300Z"/><path class="b" d="M0 300V256C36 262 50 232 66 208C84 240 96 262 128 262C150 250 146 216 168 190C178 230 200 254 230 260C258 252 262 214 286 192C300 232 316 256 344 262C372 252 372 214 398 184C410 228 430 256 460 262C486 250 484 226 506 204C518 238 536 256 562 262C590 254 592 226 616 200C632 236 660 258 700 250V300Z"/>',
    moon: '<path class="a" d="M0 300V236C70 214 120 190 176 202C240 216 268 176 334 172C404 168 430 216 498 206C566 196 606 168 700 190V300Z"/><path class="b" d="M0 300V262C90 236 150 252 226 244C312 234 360 214 440 240C530 268 610 226 700 236V300Z"/>',
    guild: '<path class="a" d="M0 300V246H28V214L52 190L76 214V246H104V180L118 150L132 180V228H176V204L206 178L236 204V240H272V168H282V130L300 96L318 130V168H330V240H372V212L398 188L424 212V244H462V196L476 160L490 196V244H530V218L560 192L590 218V240H622V204L648 180L674 204V248H700V300Z"/>',
    oath: '<path class="a" d="M350 300L0 236V206L350 300L30 96L58 74L350 300L196 0H236L350 300L464 0H504L350 300L642 74L670 96L350 300L700 206V236Z"/>',
    hire: '<path class="a" d="M0 300V262C60 246 100 270 160 258C230 244 270 262 340 256C420 248 470 268 540 256C600 246 650 262 700 252V300Z"/><path class="b" d="M430 246L454 262H560L590 244H566V168C596 176 612 200 616 228H566M560 240V146L496 226H556" />',
    fey: '<path class="a" d="M0 300V170C40 190 66 220 70 260C96 220 130 214 160 226C140 236 130 250 130 268C180 246 230 250 262 276C320 262 380 262 440 278C470 248 520 244 566 262C566 240 556 228 540 220C580 206 610 220 632 254C640 210 664 184 700 166V300Z"/>'
  };
  const WAX = {body: `<path class="wax" d="${BLOB}"/>`, rim: '<circle class="rim" cx="50" cy="50" r="35"/>', k: .56};
  const bit = X.bit || ((c, kind, x, y, s) => { c.beginPath(); c.arc(x, y, s, 0, TAU); c.fill(); });
  // выкуплен: на месте печати горка монет
  const COIN = (x, y, r) => `<g transform="translate(${x} ${y}) rotate(${r})"><ellipse class="c2" cy="3.4" rx="17" ry="9"/><ellipse class="c1" rx="17" ry="9"/><ellipse class="c3" rx="11.5" ry="5.6"/></g>`;
  const HEAP = `<svg class="ctp-heap" viewBox="0 0 100 100" aria-hidden="true">${[[24, 82, -4], [52, 86, 3], [78, 81, 6], [38, 73, 5], [66, 72, -6], [30, 64, -8], [54, 62, 4], [74, 61, 9], [44, 52, -5], [62, 50, 7], [52, 40, -3]].map(c => COIN(...c)).join('')}</svg>`;
  function sealSvg(lk, id) {
    const S = X.SEAL[look(lk).seal] || WAX, e = S.em || EMBLEM[lk] || EMBLEM.guild;
    const half = n => `<g class="ctp-half h${n}" clip-path="url(#${id}-${n})">${S.body}${S.rim}${S.k ? `<g class="em" transform="translate(50 50) scale(${S.k}) translate(-50 -50)">${e}</g>` : ''}</g>`;
    return `<svg class="ctp-seal" viewBox="0 0 100 100" aria-hidden="true"><defs><clipPath id="${id}-1"><path d="M-9-9H54L46 22L56 40L43 58L54 76L47 135H-9Z"/></clipPath><clipPath id="${id}-2"><path d="M109-9H54L46 22L56 40L43 58L54 76L47 135H109Z"/></clipPath></defs>${half(1)}${half(2)}</svg>`;
  }
  /* Подложка новых тематик: форма листа, знак в середине, силуэт снизу, уголки. У первых шести — только силуэт. */
  function under(lk) {
    const l = X.L[lk]; if (!l) return `<svg class="ctp-art" viewBox="0 0 700 300" preserveAspectRatio="xMidYMax slice" aria-hidden="true">${ART[lk] || ''}</svg>`;
    return `<div class="ctp-bg"${l.shape ? ` style="clip-path:${l.shape}"` : ''} aria-hidden="true">${l.mid ? `<svg class="ctp-mid" viewBox="0 0 200 200">${l.mid}</svg>` : ''}${l.art ? `<svg class="ctp-art" viewBox="0 0 700 300" preserveAspectRatio="xMidYMax slice">${l.art}</svg>` : ''}${l.corner ? [1, 2, 3, 4].map(i => `<svg class="ctp-c c${i}" viewBox="0 0 60 60">${l.corner}</svg>`).join('') : ''}</div>${l.knife ? '<svg class="ctp-knife" viewBox="0 0 40 90" aria-hidden="true"><path class="k1" d="M14 4h12l3 34H11Z"/><path class="k2" d="M4 38h32v7H4Z"/><path class="k3" d="M13 45h14l-7 43Z"/><path class="k4" d="M20 45h7l-7 43Z"/></svg>' : ''}`;
  }
  /* Вязь: строки похожи на письмо, но ни из чего не читаются. seed — номер договора, строк всегда две. */
  function murk(seed) {
    const r = rng(seed * 7919 + 13); let d = '';
    for (let row = 0; row < 2; row++) {
      let x = 4, y = 10 + row * 13;
      while (x < (row ? 420 : 590)) {
        const n = 2 + (r() * 7 | 0); d += `M${x.toFixed(1)} ${y}`;
        for (let i = 0; i < n; i++) { const w = 3 + r() * 3, h = (r() < .22 ? 8 : 3.4) * (r() < .5 ? -1 : 1); d += `q${(w / 2).toFixed(1)} ${h.toFixed(1)} ${w.toFixed(1)} ${((r() - .5) * .8).toFixed(1)}`; x += w; }
        x += 5 + r() * 5;
      }
    }
    return `<svg class="ctp-murk" viewBox="0 0 600 30" preserveAspectRatio="xMinYMid meet" aria-hidden="true"><path d="${d}"/></svg>`;
  }

  /* ---------- росчерк ---------- */
  function segs(ink) {
    const out = []; let total = 0;
    for (const s of ink || []) {
      const n = s.length / 3; if (!n) continue;
      if (n === 1) { out.push({x0: s[0], y0: s[1], cx: s[0], cy: s[1], x1: s[0] + .1, y1: s[1], w0: s[2] / 10, w: s[2] / 10, at: total}); total += 6; continue; }
      let px = s[0], py = s[1], pw = s[2] / 10;
      for (let i = 1; i < n; i++) {                                    // гладко через середины отрезков
        const ax = s[i * 3 - 3], ay = s[i * 3 - 2], bx = s[i * 3], by = s[i * 3 + 1], w = s[i * 3 + 2] / 10, last = i === n - 1;
        const mx = last ? bx : (ax + bx) / 2, my = last ? by : (ay + by) / 2;
        out.push({x0: px, y0: py, cx: ax, cy: ay, x1: mx, y1: my, w0: pw, w: w, at: total});
        total += Math.hypot(mx - px, my - py) + .01; px = mx; py = my; pw = w;
      }
      total += 26;                                                     // перенос руки между штрихами
    }
    return {list: out, total: total || 1};
  }
  function prep(cv) {          // холст по своему месту: поле 1000×300 и запас вокруг
    const r = cv.getBoundingClientRect(), k = cv.offsetWidth ? r.width / cv.offsetWidth : 1, dpr = Math.min(3, (window.devicePixelRatio || 1) * Math.max(1, k));
    const w = Math.max(1, Math.round((cv.offsetWidth || 300) * dpr)), h = Math.max(1, Math.round(w * (FH + PAD * 2) / (FW + PAD * 2)));
    if (cv.width !== w || cv.height !== h) { cv.width = w; cv.height = h; }
    const c = cv.getContext('2d'), s = w / (FW + PAD * 2);
    c.setTransform(1, 0, 0, 1, 0, 0); c.clearRect(0, 0, w, h); c.setTransform(s, 0, 0, s, PAD * s, PAD * s); c.lineCap = c.lineJoin = 'round';
    return {c, s, min: 1.15 * dpr / s};
  }
  function line(c, q, min) { c.lineWidth = Math.max(min, (q.w0 + q.w) / 2); c.beginPath(); c.moveTo(q.x0, q.y0); c.quadraticCurveTo(q.cx, q.cy, q.x1, q.y1); c.stroke(); }
  function draw(cv, ink, lk, warm) {          // готовая подпись; warm 0…1 — сколько в ней ещё жара
    const L = look(lk), g = segs(ink), p = prep(cv), c = p.c; warm = warm || 0;
    if (warm > .02) { c.save(); c.globalCompositeOperation = 'lighter'; c.shadowColor = rgba(L.glow, .9 * warm); c.shadowBlur = 26 * p.s * warm + 1; c.strokeStyle = rgba(L.glow, .5 * warm); g.list.forEach(q => line(c, q, p.min)); c.restore(); }
    c.strokeStyle = rgba(L.ink.map((v, i) => mix(v, L.hot[i], warm)), 1); g.list.forEach(q => line(c, q, p.min));
  }
  /* Подпись пишется заново и загорается по ходу росчерка: горячая голова, за ней остывающие чернила, искры. */
  function play(cv, ink, lk, o) {
    o = o || {};
    if (reduced()) { draw(cv, ink, lk); if (o.done) o.done(); return {stop() {}}; }
    const L = look(lk), g = segs(ink), T = o.time || Math.min(1500, 650 + g.total * .28), COOL = 1500, bits = [], r = rng(g.total | 0); let raf = 0, t0 = 0, last = 0, stop = false, fed = 0;
    function frame(now) {
      if (stop || !cv.isConnected) return;
      t0 = t0 || now; const t = now - t0, dt = Math.min(50, now - (last || now)) / 1000, p = prep(cv), c = p.c, head = g.total * ease(t / T); last = now;
      for (const q of g.list) {
        if (q.at > head) break;
        const age = t - T * inv(q.at / g.total), heat = cl(1 - age / COOL);
        if (heat > .02) { c.save(); c.globalCompositeOperation = 'lighter'; c.strokeStyle = rgba(L.glow, .34 * heat); const w0 = q.w0, w = q.w; line(c, {...q, w0: w0 + 26 * heat, w: w + 26 * heat}, p.min); c.restore(); }
        c.strokeStyle = rgba(L.ink.map((v, i) => mix(v, L.hot[i], heat)), 1); line(c, q, p.min);
        if (t < T && q.at + 40 > head && q.at > fed) { fed = q.at; const n = L.name === 'ember' || L.end === 'burn' ? 3 : 2; for (let i = 0; i < n; i++) bits.push({x: q.x1, y: q.y1, vx: (r() - .5) * 150, vy: -L.up * (40 + r() * 170) + (r() - .5) * 70, life: 1, s: 2.5 + r() * 5, a: r() * TAU}); }
      }
      c.save(); c.globalCompositeOperation = 'lighter';
      if (t < T) { const q = g.list.filter(q => q.at <= head).pop(); if (q) { const G = c.createRadialGradient(q.x1, q.y1, 0, q.x1, q.y1, 70); G.addColorStop(0, rgba(L.hot, .95)); G.addColorStop(.25, rgba(L.glow, .55)); G.addColorStop(1, rgba(L.glow, 0)); c.fillStyle = G; c.fillRect(q.x1 - 70, q.y1 - 70, 140, 140); } }
      for (const b of bits) { b.life -= dt * 1.1; if (b.life <= 0) continue; b.x += b.vx * dt; b.y += b.vy * dt; b.vy -= L.up * 60 * dt; c.fillStyle = c.strokeStyle = rgba(L.hot.map((v, i) => mix(L.glow[i], v, b.life)), b.life); bit(c, L.bit, b.x, b.y, b.s * b.life * (L.bit ? 1.5 : 1), b.a + b.life * 3); }
      c.restore();
      if (t < T + COOL) raf = requestAnimationFrame(frame); else { draw(cv, ink, lk); if (o.done) o.done(); }
    }
    raf = requestAnimationFrame(frame);
    return {stop() { stop = true; cancelAnimationFrame(raf); draw(cv, ink, lk); }};
  }
  function inv(k) { let a = 0, b = 1; for (let i = 0; i < 12; i++) { const m = (a + b) / 2; if (ease(m) < k) a = m; else b = m; } return b; }      // когда голова росчерка дошла до доли k

  /* ---------- бумага ---------- */
  let seq = 0;
  const mark = st => st === 'done' ? '<i class="ctp-m ok">исполнено</i>' : st === 'broken' ? '<i class="ctp-m bad">нарушено</i>' : '';
  function row(x, o, cls) {
    const inner = `<span>${esc(x.t)}</span>${x.chg ? '<i class="ctp-m chg">изменено</i>' : ''}${mark(x.st)}`, k = `${cls || ''}${x.chg ? ' chg' : ''}${x.st ? ' st-' + x.st : ''}`;
    return o.pick ? `<li class="${k}"><label class="ctp-pick"><input type="checkbox" value="${esc(x.id)}">${inner}</label></li>` : `<li class="${k}" data-item="${esc(x.id)}">${inner}</li>`;
  }
  function fineRow(x, o) {
    const from = x.fired ? '<i class="ctp-m old">стояла в договоре с самого начала</i>' : x.secret ? '<i class="ctp-m own">видите только вы</i>' : x.mine ? '<i class="ctp-m own">разобрали вы</i>' : '';
    return row(x, o, x.secret ? 'secret' : x.fired ? 'fired' : '').replace('</span>', '</span>' + from);
  }
  function body(s, o) {
    const has = k => (s.chg || []).indexOf(k) >= 0, chg = k => has(k) ? '<i class="ctp-m chg">изменено</i>' : '', id = 'ctps' + (++seq);
    const list = (t, xs) => xs.length ? `<section><h3>${t}</h3><ul>${xs.map(x => row(x, o)).join('')}</ul></section>` : '';
    const para = (k, t, v) => v ? (o.pick ? `<label class="ctp-pick ctp-p"><input type="checkbox" value="${k}"><span><b>${t}</b> ${esc(v)}</span></label>` : `<p class="ctp-p${has(k) ? ' chg' : ''}" data-item="${k}"><span><b>${t}</b> ${esc(v)}</span>${chg(k)}</p>`) : '';
    const sealed = ['signed', 'done', 'broken', 'void', 'bought'].indexOf(s.status) >= 0, mine = s.signers.filter(x => x.me), peek = mine.length && s.dim && o.peek;
    const wait = mine.find(x => x.peek === 1), no = mine.find(x => x.peek === 2);
    return `${under(s.look)}<span class="ctp-frame" aria-hidden="true"></span>
      <header><svg class="ctp-em" viewBox="0 0 100 100" aria-hidden="true">${EMBLEM[s.look] || ''}</svg><h2>${esc(s.title)}</h2>
        ${s.party ? `<p class="ctp-with">Вторая сторона: <b>${esc(s.party)}</b>${chg('party')}</p>` : ''}${s.intro ? `<p class="ctp-intro">${esc(s.intro)}</p>` : ''}</header>
      <div class="ctp-cols">${list('Подписавший получает', s.gives)}${list('Подписавший отдаёт', s.takes)}</div>
      ${(s.cut || []).length ? `<div class="ctp-cut"><b>Убрано:</b> ${s.cut.map(t => `<s>${esc(t)}</s>`).join(' ')}</div>` : ''}
      ${para('term', 'Срок:', s.term)}${para('breach', 'Если нарушить:', s.breach)}${para('buy', 'Выкуп:', s.buy).replace('</span>', '</span>' + (s.buylate && !o.pick ? '<i class="ctp-m own">назначен после подписания</i>' : ''))}
      ${s.fine.length || s.dim ? `<div class="ctp-fine">${s.fine.length ? `<ul>${s.fine.map(x => fineRow(x, o)).join('')}</ul>` : ''}
        ${s.dim && s.role !== 'gm' ? `<div class="ctp-dim">${peek ? `<button type="button" class="ctp-peek" data-ctr="peek"${wait ? ' disabled' : ''}>${murk(s.id)}<span class="sr-only">Неразборчивый мелкий шрифт. Рассмотреть</span></button>` : `${murk(s.id)}<span class="sr-only">Неразборчивый мелкий шрифт</span>`}${s.dimchg ? '<i class="ctp-m chg">здесь что-то изменилось</i>' : ''}</div>${peek && (wait || no) ? `<p class="ctp-no">${wait ? 'Мастер решает' : 'Строки не поддаются'}</p>` : ''}` : ''}</div>` : ''}
      <footer><div class="ctp-signs">${s.signers.map(x => `<div class="ctp-sign s-${x.state}" data-sign="${x.id}"><div class="ctp-ink"><canvas></canvas>${x.state === 'refused' ? '<em>отказ</em>' : x.state === 'signed' && !x.ink.length ? '<em>подпись скрыта</em>' : ''}</div><b>${esc(x.name)}</b></div>`).join('')}</div>
        <div class="ctp-place">${sealed ? sealSvg(s.look, id) : ''}${s.status === 'bought' ? HEAP : ''}</div></footer>${s.day && sealed ? `<p class="ctp-day">Скреплено: ${esc(s.day)}</p>` : ''}`;
  }
  function make(s, o) {
    o = o || {};
    const el = doc.createElement('article'), live = []; let cur = null, ro = null;
    function inks(playNew, was) {
      live.splice(0).forEach(x => x.stop());
      cur.signers.forEach(x => {
        const cv = el.querySelector(`[data-sign="${x.id}"] canvas`); if (!cv || !x.ink.length) return;
        const fresh = playNew && !(was || []).some(y => y.id === x.id && y.ink.length);
        if (fresh) { live.push(play(cv, x.ink, cur.look)); sound('contract-sign'); } else draw(cv, x.ink, cur.look);
      });
    }
    // название пишет человек: длинное слово в узком листе не рвём, а уменьшаем заголовок, пока оно не войдёт
    function word() {
      const h = el.querySelector('h2'); if (!h || !el.offsetWidth) return;
      h.style.fontSize = ''; h.style.overflowWrap = 'normal'; const k = h.parentNode.clientWidth / h.offsetWidth;
      if (k < 1) h.style.fontSize = `calc(2.05em * var(--tk) * ${Math.max(.5, k * .98).toFixed(3)})`; h.style.overflowWrap = '';
    }
    const api = {el,
      set(next, how) {
        const was = cur && cur.signers; cur = next;
        el.className = `ctp${X.L[next.look] ? ' nx' : ''} lk-${next.look} is-${next.status}${o.cls ? ' ' + o.cls : ''}`; el.setAttribute('aria-label', 'Договор: ' + next.title);
        el.innerHTML = body(next, Object.assign({}, o, how && 'pick' in how ? {pick: how.pick} : {}));
        requestAnimationFrame(() => { if (el.isConnected) { word(); if (doc.fonts) doc.fonts.ready.then(word); inks(how && how.play, was); } });
        return api;
      },
      redraw() { if (cur) inks(false); },
      // подобрать размер букв, чтобы лист поместился в w × h целиком
      fit(w, h, max) {
        let a = 5, b = max || 40; el.style.width = w + 'px';
        for (let i = 0; i < 11; i++) { const m = (a + b) / 2; el.style.fontSize = m + 'px'; word(); if (el.offsetHeight <= h) a = m; else b = m; }
        el.style.fontSize = a.toFixed(2) + 'px'; word(); return a;
      }};
    api.set(s);
    if (window.ResizeObserver) { let w0 = 0; ro = new ResizeObserver(() => { const w = el.offsetWidth; if (w && Math.abs(w - w0) > 1) { const first = !w0; w0 = w; word(); if (!first && !live.length) inks(false); } }); ro.observe(el); }
    return api;
  }

  /* ---------- поле подписи ---------- */
  function pad(host, o) {
    o = o || {};
    let ink = o.ink || [], act = null, pen = false, lk = o.look, lastPen = 0;
    const box = doc.createElement('div'), cv = doc.createElement('canvas'), hint = doc.createElement('span');
    box.className = 'ctp-pad lk-' + lk; cv.setAttribute('role', 'img'); cv.setAttribute('aria-label', 'Поле для подписи: распишитесь пальцем или пером'); hint.className = 'ctp-here'; hint.textContent = 'Подпишите здесь'; box.append(cv, hint); host.appendChild(box);
    function paint() { const all = act ? ink.concat([act.s]) : ink; draw(cv, all, lk); hint.hidden = all.length > 0; }
    function at(e) { const r = cv.getBoundingClientRect(), k = (FW + PAD * 2) / r.width; return [(e.clientX - r.left) * k - PAD, (e.clientY - r.top) * k - PAD]; }
    function add(e) {
      const s = act.s, n = s.length, p = at(e), x = Math.max(0, Math.min(FW, Math.round(p[0]))), y = Math.max(0, Math.min(FH, Math.round(p[1])));
      const d = n ? Math.hypot(x - s[n - 3], y - s[n - 2]) : 99; if (d < 4 || act.count > 3600) return;
      const dt = Math.max(1, e.timeStamp - act.t); act.t = e.timeStamp;
      let w = e.pointerType === 'pen' && e.pressure ? 3 + 14 * e.pressure : Math.max(5, 13.5 - 2.2 * (n ? d / dt : 0));      // перо — от нажима, палец — от скорости
      act.w = act.w ? act.w * .7 + w * .3 : e.pointerType === 'pen' ? w : 9;
      s.push(x, y, Math.round(act.w * 10)); act.count++;
    }
    cv.addEventListener('pointerdown', e => {
      if (e.pointerType === 'mouse' && e.button) return;
      if (e.pointerType === 'pen') { pen = true; lastPen = Date.now(); if (act && act.type === 'touch') act = null; }          // ладонь легла раньше пера — её след убираем
      else if (e.pointerType === 'touch' && pen && Date.now() - lastPen < 60000) return;
      if (act) return;                                                 // второй палец линию не начинает
      e.preventDefault(); try { cv.setPointerCapture(e.pointerId); } catch (x) { /* ничего */ }
      act = {id: e.pointerId, type: e.pointerType, s: [], w: 0, t: e.timeStamp, count: ink.reduce((n, s) => n + s.length / 3, 0)}; add(e); paint();
    });
    cv.addEventListener('pointermove', e => {
      if (!act || e.pointerId !== act.id) return; e.preventDefault(); if (e.pointerType === 'pen') lastPen = Date.now();
      const list = e.getCoalescedEvents ? e.getCoalescedEvents() : []; (list.length ? list : [e]).forEach(add); paint();
    });
    function up(e) { if (!act || e.pointerId !== act.id) return; if (act.s.length && ink.length < 60) ink = ink.concat([act.s]); act = null; paint(); if (o.change) o.change(ink); }
    cv.addEventListener('pointerup', up); cv.addEventListener('pointercancel', up);          // система забрала касание — нарисованное остаётся
    ['touchstart', 'touchmove'].forEach(k => cv.addEventListener(k, e => e.preventDefault(), {passive: false}));      // старые WebView: без прокрутки и масштаба
    cv.addEventListener('contextmenu', e => e.preventDefault());
    if (window.ResizeObserver) new ResizeObserver(() => { if (cv.isConnected) paint(); }).observe(box); else requestAnimationFrame(paint);
    return {el: box, ink: () => ink, busy: () => !!act, clear() { ink = []; act = null; pen = false; paint(); if (o.change) o.change(ink); }, set(v) { ink = v || []; paint(); },
      look(k) { if (k !== lk) { box.classList.replace('lk-' + lk, 'lk-' + k); lk = k; paint(); } }, long: () => segs(ink).total >= 90};
  }

  /* ---------- сцены ---------- */
  const WORD = {seal: 'Договор скреплён', done: 'Договор исполнен', broken: 'Договор нарушен', void: 'Договор расторгнут', fine: 'Мелкий шрифт', bought: 'Договор выкуплен'};
  function edge(x, seed) { return Math.sin(x * 11 + seed) * .35 + Math.sin(x * 27 + seed * 2) * .22 + Math.sin(x * 61) * .12; }          // рваный край горящего листа
  function scene(host, s, kind, o) {
    o = o || {};
    const L = look(s.look), still = reduced() || o.still || (o.age || 0) > 7, el = doc.createElement('div'), timers = [], P = make(kind === 'seal' ? Object.assign({}, s, {signers: s.signers.map(x => Object.assign({}, x))}) : s, {cls: 'big'});
    el.className = `ctq k-${kind} lk-${s.look}${still ? ' still' : ''}${o.tv ? ' tv' : ''}`;
    const last = kind === 'fine' ? s.fine.filter(x => x.fired).slice(-1)[0] : null, names = s.signers.map(x => x.name).join(', ');
    const sub = kind === 'broken' ? s.breach : kind === 'bought' ? [s.title, s.buy].filter(Boolean).join(': ') : kind === 'fine' ? (last ? last.t : '') : kind === 'seal' ? [names, s.party].filter(Boolean).join(' и ') : s.title;
    el.innerHTML = `<canvas class="ctq-bg" aria-hidden="true"></canvas><div class="ctq-in"><div class="ctq-hold"></div><div class="ctq-say"><b>${WORD[kind]}</b><i></i>${sub ? `<p>${esc(sub)}</p>` : ''}${kind === 'fine' ? '<small>Эта строка стояла в договоре с самого начала</small>' : ''}</div></div><canvas class="ctq-fx" aria-hidden="true"></canvas>`;
    el.style.setProperty('--sl', rgba(L.glow, 1)); host.appendChild(el);
    const hold = el.querySelector('.ctq-hold'), fx = el.querySelector('.ctq-fx'), bg = el.querySelector('.ctq-bg'); hold.appendChild(P.el);
    const later = (f, t) => timers.push(setTimeout(f, t)); let W = 0, H = 0, raf = 0, stop = false, bits = [], rings = [], burn = 0, light = 0, flood = null, marks = [], coins = [], t0 = performance.now(), prev = t0;
    const r = rng(s.id * 31 + 7);
    function size() {
      const b = el.getBoundingClientRect(), d = Math.min(1.5, window.devicePixelRatio || 1); W = b.width; H = b.height;
      [bg, fx].forEach(c => { c.width = Math.max(1, W * d); c.height = Math.max(1, H * d); c.getContext('2d').setTransform(d, 0, 0, d, 0, 0); });
      const h = hold.getBoundingClientRect(); P.fit(Math.min(h.width, o.tv ? 1150 * W / 1920 : 760), h.height, o.tv ? W / 48 : 22);
    }
    function back(t) {                          // тёмный зал и свет от листа
      const c = bg.getContext('2d'), b = P.el.getBoundingClientRect(), e = el.getBoundingClientRect(), x = b.left - e.left + b.width / 2, y = b.top - e.top + b.height / 2, R = Math.max(W, H) * .75;
      c.clearRect(0, 0, W, H); const pulse = .92 + .08 * Math.sin(t * 1.7);
      const g = c.createRadialGradient(x, y, 0, x, y, R); g.addColorStop(0, rgba(L.glow, (.42 + light * .4) * pulse)); g.addColorStop(.45, rgba(L.glow, (.16 + light * .2) * pulse)); g.addColorStop(1, rgba(L.glow, 0)); c.fillStyle = g; c.fillRect(0, 0, W, H);
      c.save(); c.globalCompositeOperation = 'lighter'; const q = rng(s.id + 3);      // пылинки света
      for (let i = 0; i < 46; i++) { const sp = (8 + q() * 22) * (L.up < 0 ? -1.6 : 1), px = q() * W + Math.sin(t * .4 + i) * 20, py = ((q() * H - t * sp) % H + H) % H, a = (.15 + q() * .5) * (.6 + .4 * Math.sin(t * 1.3 + i * 2)); c.fillStyle = c.strokeStyle = rgba(L.cols ? L.cols[i % L.cols.length] : L.hot, a * .8); bit(c, L.bit, px, py, ((.8 + q() * 2.2) * W / 1500 + .5) * (L.bit ? 1.7 : 1), t * (.3 + i % 5 * .12) + i); }
      c.restore();
      if (flood) {                             // вода или тушь поднимается позади листа
        c.save(); c.globalAlpha = Math.min(1, flood[1]) * .8; const y0 = flood[0], w = c.createLinearGradient(0, y0, 0, H), f = L.flood || L.glow; w.addColorStop(0, rgba(f, .85)); w.addColorStop(1, rgba(f.map(v => v * .25), .95)); c.fillStyle = w;
        c.beginPath(); c.moveTo(0, H); for (let i = 0; i <= 60; i++) c.lineTo(W * i / 60, y0 + Math.sin(i * .5 + t * 2.4) * H * .012 + Math.sin(i * .21 - t * 1.6) * H * .014); c.lineTo(W, H); c.fill(); c.restore();
      }
    }
    function sealAt() { const n = P.el.querySelector('.ctp-place').getBoundingClientRect(), e = el.getBoundingClientRect(); return [n.left - e.left + n.width / 2, n.top - e.top + n.height / 2, n.width]; }
    function burst(n, k) { const [x, y, w] = sealAt(); for (let i = 0; i < n; i++) { const a = r() * TAU, v = (.4 + r()) * w * 3 * k; bits.push({x: x + Math.cos(a) * w * .4, y: y + Math.sin(a) * w * .4, vx: Math.cos(a) * v, vy: Math.sin(a) * v - w * L.up, life: 1, d: .5 + r() * .5, s: (1 + r() * 2.6) * W / 1100 + .6, a: r() * TAU, c: L.cols && L.cols[r() * L.cols.length | 0]}); } rings.push({x, y, w, t: 0}); }
    function front(t, dt) {
      const c = fx.getContext('2d'); c.clearRect(0, 0, W, H);
      for (const q of coins) {                 // монеты летят дугой к печати, вращаясь, и ложатся на её место
        q.t += dt; const k = (q.t - q.wait) / q.fly; if (k <= 0 || k >= 1) continue; const e = 1 - Math.pow(1 - k, 1.7), x = mix(q.x0, q.x1, e), y = mix(q.y0, q.y1, e) - Math.sin(k * Math.PI) * q.up, w = q.r, h = Math.max(.12, Math.abs(Math.cos(q.t * q.spin + q.a))) * q.r;
        c.save(); c.translate(x, y); c.rotate(q.tilt); c.fillStyle = '#7a4a0c'; c.beginPath(); c.ellipse(0, q.r * .16, w, h, 0, 0, TAU); c.fill(); c.fillStyle = '#f2c14a'; c.beginPath(); c.ellipse(0, 0, w, h, 0, 0, TAU); c.fill(); c.strokeStyle = '#fff0b0'; c.lineWidth = Math.max(1, q.r * .1); c.beginPath(); c.ellipse(0, 0, w * .68, h * .66, 0, 0, TAU); c.stroke(); c.restore();
      }
      c.save(); c.globalCompositeOperation = 'lighter';
      for (const q of rings) { q.t += dt; const k = q.t / .9; if (k > 1) continue; c.strokeStyle = rgba(L.hot, (1 - k) * .8); c.lineWidth = (1 - k) * q.w * .12 + 1; c.beginPath(); c.arc(q.x, q.y, q.w * (.5 + ease(k) * 2.6), 0, TAU); c.stroke(); }
      if (burn > 0 && burn < 1) {               // кромка идёт по листу: огонь и вода снизу, капли сверху, прах справа
        const b = P.el.getBoundingClientRect(), e = el.getBoundingClientRect(), K = L.end === 'dust' ? 'side' : L.end === 'melt' ? 'down' : 'up', wave = L.end === 'drown', line = [], pc = [];
        for (let i = 0; i <= 44; i++) {
          const u = i / 44, n = wave ? Math.sin(u * 9 + t * 3) * .3 + Math.sin(u * 21 - t * 2) * .12 : edge(u, s.id) + Math.sin(t * 3 + i) * .06;
          let d = burn * 1.12 - .06 - n * .09; if (K === 'down') d = burn * 1.2 - .14 - n * .05 + Math.pow(Math.abs(Math.sin(u * 14 + s.id)), 5) * .2 * Math.min(1, burn * 5);      // потёки
          const x = K === 'side' ? 1 - d : u, y = K === 'side' ? u : K === 'down' ? d : 1 - d; pc.push([x, y]); line.push([b.left - e.left + x * b.width, b.top - e.top + y * b.height]);
        }
        const f = pc[0], z = pc[44], all = K === 'side' ? [[-.3, -.3], [f[0], -.3], ...pc, [z[0], 1.3], [-.3, 1.3]] : [[-.3, K === 'up' ? -.3 : 1.3], [1.3, K === 'up' ? -.3 : 1.3], [1.3, z[1]], ...pc.slice().reverse(), [-.3, f[1]]];
        P.el.style.clipPath = `polygon(${all.map(p => `${(p[0] * 100).toFixed(1)}% ${(p[1] * 100).toFixed(1)}%`).join(', ')})`;
        if (wave) flood = [line.reduce((q, p) => q + p[1], 0) / 45, Math.sin(Math.min(1, burn * 1.25) * Math.PI / 2) * (burn > .8 ? (1 - burn) * 5 : 1)];
        [[34, L.glow, .16], [14, L.glow, .5], [4, L.name === 'ember' || L.end === 'burn' ? [255, 236, 170] : L.hot, .95]].slice(L.end === 'dust' ? 1 : 0).forEach(([w, col, a]) => { c.strokeStyle = rgba(col, L.end === 'dust' ? a * .35 : a); c.lineWidth = w * W / 1500; c.beginPath(); line.forEach((p, i) => i ? c.lineTo(p[0], p[1]) : c.moveTo(p[0], p[1])); c.stroke(); });
        for (let i = 0; i < (K === 'side' ? 11 : 5); i++) { const p = line[r() * line.length | 0]; if (p[1] < H && r() < .8) bits.push({x: p[0], y: p[1], vx: K === 'side' ? 60 + r() * 260 : (r() - .5) * 60, vy: K === 'down' ? 170 + r() * 430 : K === 'side' ? -90 + r() * 120 : -60 - r() * 160, life: 1, d: .4 + r() * .5, s: (1 + r() * 3) * (K === 'side' ? .55 : 1) * W / 1300 + .5, a: r() * TAU, c: L.cols && L.cols[r() * L.cols.length | 0]}); }
      } else if (flood) flood = null;
      marks = marks.filter(m => m.life > 0);          // следы когтей, клинка и молния
      for (const m of marks) { m.life -= dt * m.d; m.k = Math.min(1, m.k + dt * m.v); const n = Math.max(2, Math.ceil(m.p.length * m.k)); [[26, L.glow, .25], [9, L.glow, .7], [3, L.hot, 1]].forEach(([w, col, a]) => { c.strokeStyle = rgba(col, a * cl(m.life)); c.lineWidth = w * m.w * W / 1500; c.lineJoin = 'round'; c.beginPath(); m.p.slice(0, n).forEach((p, i) => i ? c.lineTo(p[0], p[1]) : c.moveTo(p[0], p[1])); c.stroke(); }); }
      bits = bits.filter(b => b.life > 0); for (const b of bits) { b.life -= dt * b.d * 1.2; b.x += b.vx * dt; b.y += b.vy * dt; b.vx *= 1 - 1.6 * dt; b.vy = b.vy * (1 - 1.4 * dt) - 40 * L.up * dt; if (b.life <= 0) continue; c.fillStyle = c.strokeStyle = rgba(b.c || L.hot.map((v, i) => mix(L.glow[i], v, b.life)), b.life); bit(c, L.bit, b.x, b.y, b.s * (.4 + b.life * .6) * (L.bit ? 1.6 : 1), (b.a || 0) + b.life * 5); }
      c.restore();
    }
    function loop(now) { if (stop) return; if (!el.isConnected) { api.stop(); return; } const dt = Math.min(.05, (now - prev) / 1000); prev = now; const t = (now - t0) / 1000; back(t); front(t, dt); raf = requestAnimationFrame(loop); }
    function tween(ms, f) { const a = performance.now(); (function go() { if (stop) return; const k = cl((performance.now() - a) / ms); f(k); if (k < 1) requestAnimationFrame(go); })(); }
    /* Лист распадается на куски: копии листа, каждая со своим вырезом. cut — ломаная раздела для полос, доли листа. */
    function zig(x0, y0, x1, y1, n, amp) { const q = []; for (let i = 0; i <= n; i++) { const k = i / n, d = i && i < n ? (r() - .5) * amp : 0; q.push([mix(x0, x1, k) + d, mix(y0, y1, k)]); } return q; }
    function polys(end) {
      if (end === 'shatter' || end === 'parts') {
        const nx = 4, ny = 4, v = [], j = end === 'parts' ? 0 : .13; for (let y = 0; y <= ny; y++) for (let x = 0; x <= nx; x++) v.push([x === 0 ? -.3 : x === nx ? 1.3 : x / nx + (r() - .5) * j, y === 0 ? -.3 : y === ny ? 1.3 : y / ny + (r() - .5) * j]);
        const out = []; for (let y = 0; y < ny; y++) for (let x = 0; x < nx; x++) { const i = y * (nx + 1) + x; out.push({p: [v[i], v[i + 1], v[i + nx + 2], v[i + nx + 1]], x: (x + .5) / nx - .5, y: (y + .5) / ny - .5}); } return out;
      }
      const lines = end === 'shred' ? Array.from({length: 13}, (_, i) => [[(i + 1) / 14, -.3], [(i + 1) / 14, 1.3]]) : end === 'claws' ? [0, 1, 2].map(i => zig(.42 + i * .2, -.3, .1 + i * .2, 1.3, 14, .02)) : end === 'cut' ? [[[1.3, .1], [-.3, .74]]] : [zig(.56, -.3, .44, 1.3, 26, end === 'bolt' ? .13 : .05)];
      if (end === 'cut') return [{p: [[-.3, -.3], [1.3, -.3], [1.3, .1], [-.3, .74]], x: -.25, y: -.3, l: lines[0]}, {p: [[1.3, .1], [1.3, 1.3], [-.3, 1.3], [-.3, .74]], x: .25, y: .3}];
      const all = [[[-.3, -.3], [-.3, 1.3]], ...lines, [[1.3, -.3], [1.3, 1.3]]], n = all.length - 1;
      return all.slice(1).map((l, i) => ({p: all[i].concat(l.slice().reverse()), x: (i + .5) / n - .5, y: 0, l: i < n - 1 ? l : null}));
    }
    function pieces(end, frozen) {
      const w = P.el.offsetWidth, h = P.el.offsetHeight, box = doc.createElement('div'), base = P.el.cloneNode(true), from = P.el.querySelectorAll('canvas'), parts = polys(end), many = end === 'shatter' || end === 'parts' || end === 'shred';
      base.querySelectorAll('canvas').forEach((c, i) => { const im = new Image(); im.src = from[i].toDataURL(); im.alt = ''; c.replaceWith(im); });
      box.className = 'ctq-bits'; box.setAttribute('aria-hidden', 'true'); box.style.cssText = `left:${P.el.offsetLeft}px;top:${P.el.offsetTop}px;width:${w}px;height:${h}px`;
      parts.forEach((q, i) => {
        const c = i === parts.length - 1 ? base : base.cloneNode(true), a = (r() - .5) * (many ? 90 : 0) + q.x * (many ? 30 : 16), dx = q.x * w * (many ? .55 : .34), dy = q.y * h * .3;
        c.style.clipPath = `polygon(${q.p.map(p => `${(p[0] * 100).toFixed(1)}% ${(p[1] * 100).toFixed(1)}%`).join(', ')})`; c.style.transformOrigin = `${(q.x + .5) * 100}% ${(q.y + .5) * 100}%`; box.appendChild(c);
        const go = (k, down) => `translate(${(dx * k).toFixed(1)}px, ${(dy * k + down * h).toFixed(1)}px) rotate(${(a * k).toFixed(1)}deg)`;
        if (frozen) { c.style.transform = go(.16, 0); return; }
        const slow = end === 'shred' ? i % 5 * 130 + r() * 200 : many ? (.5 - q.y) * 260 : 0;
        c.animate([{transform: 'none', opacity: 1}, {transform: go(.12, 0), opacity: 1, offset: .14, easing: 'cubic-bezier(.5, 0, .9, .6)'}, {transform: go(1, many ? .75 + r() * .4 : .5), opacity: 0}], {duration: many ? 2300 : 2700, delay: slow, easing: 'cubic-bezier(.2, .8, .3, 1)', fill: 'both'});
      });
      hold.appendChild(box); P.el.style.visibility = 'hidden';
      const b = P.el.getBoundingClientRect(), e = el.getBoundingClientRect(), px = p => [b.left - e.left + p[0] * b.width, b.top - e.top + p[1] * b.height];
      if (!frozen && end !== 'shred') parts.forEach(q => { if (q.l) marks.push({p: q.l.length > 2 ? q.l.map(px) : [0, .25, .5, .75, 1].map(k => px([mix(q.l[0][0], q.l[1][0], k), mix(q.l[0][1], q.l[1][1], k)])), life: 1.25, d: end === 'bolt' ? 1.5 : 1.2, k: 0, v: 9, w: end === 'bolt' ? 1.6 : 1}); });
      if (!frozen) for (let i = 0; i < 90; i++) { const p = px([r(), r()]), k = (r() - .5) * 2; bits.push({x: p[0], y: p[1], vx: k * w * .5, vy: (r() - .75) * h * .5, life: 1, d: .35 + r() * .5, s: (1 + r() * 3) * W / 1200 + .5, a: r() * TAU, c: L.cols && L.cols[r() * L.cols.length | 0]}); }
    }
    function pay() {          // кошелёк высыпается снизу: сперва редко, потом ливнем
      const [x, y, w] = sealAt(); for (let i = 0; i < 34; i++) coins.push({t: 0, wait: i < 5 ? i * .16 : .8 + (i - 5) * .032, fly: .75 + r() * .3, x0: x + (r() - .72) * W * .55, y0: H * 1.06, x1: x + (r() - .5) * w * .6, y1: y + (r() - .1) * w * .34, up: H * (.12 + r() * .2), r: w * (.11 + r() * .035), a: r() * TAU, spin: 6 + r() * 7, tilt: (r() - .5) * .9});
    }
    function gulp() {          // бездна втягивает лист в глаз печати
      const [x, y] = sealAt(), b = P.el.getBoundingClientRect(), e = el.getBoundingClientRect(); P.el.style.transformOrigin = `${x - b.left + e.left}px ${y - b.top + e.top}px`;
      P.el.animate([{transform: 'none', filter: 'none'}, {transform: 'scale(1.03) rotate(-3deg)', filter: 'none', offset: .16}, {transform: 'scale(.5, .7) rotate(70deg) skewX(16deg)', filter: 'brightness(.6)', offset: .7}, {transform: 'scale(0) rotate(230deg)', filter: 'brightness(.2)'}], {duration: 2300, easing: 'cubic-bezier(.6, 0, .8, .4)', fill: 'both'});
      later(() => { rings.push({x, y, w: b.width * .22, t: 0}); burst(60, .7); }, 2250);
    }
    const FRONT = {burn: 3600, drown: 4200, melt: 3800, dust: 3200};
    const api = {el, stop(fade) { if (stop) return; stop = true; cancelAnimationFrame(raf); timers.forEach(clearTimeout); removeEventListener('resize', size); el.classList.add('out'); setTimeout(() => el.remove(), fade == null ? 700 : fade); if (o.done) { const f = o.done; o.done = null; f(); } }};
    size(); addEventListener('resize', size); back(0);
    if (doc.fonts && doc.fonts.ready) doc.fonts.ready.then(() => { if (!stop && el.isConnected) size(); });
    if (still) {
      el.classList.add('go', 'hit', 'say'); light = .35; back(1);
      if (kind === 'bought') el.classList.add('paid');
      if (kind === 'broken') { el.classList.add('crack'); const end = L.end || 'burn'; if (FRONT[end]) { burn = .3; front(0, 0); burn = 0; } else if (end !== 'void') pieces(end, true); }
      return api;
    }
    raf = requestAnimationFrame(loop);
    requestAnimationFrame(() => el.classList.add('go'));
    if (kind === 'seal') {
      const cvs = s.signers.map(x => [P.el.querySelector(`[data-sign="${x.id}"] canvas`), x.ink]).filter(x => x[0] && x[1].length);
      const wipe = () => cvs.forEach(x => prep(x[0])); requestAnimationFrame(() => requestAnimationFrame(wipe)); later(wipe, 200);
      const step = Math.min(900, 2600 / Math.max(1, cvs.length));
      cvs.forEach((x, i) => later(() => { play(x[0], x[1], s.look, {time: 1100}); sound('contract-sign'); }, 1300 + i * step));
      const T = 1300 + Math.max(0, cvs.length - 1) * step + 1350;
      later(() => { sound('contract-stamp'); }, T - 470);          // удар в записи штампа — через 0,47 с
      later(() => el.classList.add('fall'), T - 420);
      later(() => { sound('contract-seal'); el.classList.add('hit'); burst(70, 1); tween(1400, k => { light = (1 - k) * 1 + .3 * k; }); }, T);
      later(() => el.classList.add('say'), T + 500);
    } else if (kind === 'broken') {
      const end = L.end || 'burn';
      el.classList.add('hit'); later(() => { sound(end === 'burn' ? 'contract-broken' : 'dmg-crit'); el.classList.add('crack'); burst(60, 1.2); }, 1400);
      s.signers.forEach(x => { const cv = P.el.querySelector(`[data-sign="${x.id}"] canvas`); if (cv && x.ink.length) later(() => tween(900, k => draw(cv, x.ink, s.look, k)), 1500); });
      if (end !== 'burn') later(() => sound(end === 'void' ? 'contract-gulp' : 'contract-' + end), 2250);
      if (!FRONT[end]) later(() => { if (end === 'void') gulp(); else pieces(end); tween(1800, k => { light = .5 * (1 - k); }); }, 2300);
      else later(() => tween(FRONT[end], k => { burn = Math.max(.001, k * .999); if (k === 1) { burn = 0; P.el.style.visibility = 'hidden'; } light = .5 * (1 - k); }), 2300);
      later(() => el.classList.add('say'), 3000);
    } else if (kind === 'done') {
      el.classList.add('hit'); later(() => { sound('contract-done'); el.classList.add('shine'); burst(80, .8); tween(1800, k => { light = ease(k); }); }, 1300);
      later(() => el.classList.add('say'), 1900);
    } else if (kind === 'bought') {
      el.classList.add('hit'); later(() => { sound('contract-coins'); pay(); }, 1200);
      later(() => { el.classList.add('paid'); burst(50, .9); tween(1500, k => { light = .9 * ease(k) - .4 * k; }); }, 3000);
      later(() => sound('contract-bought'), 3300); later(() => el.classList.add('say'), 3500);
    } else if (kind === 'fine') {
      el.classList.add('hit'); later(() => { sound('contract-fine'); el.classList.add('lit'); tween(1600, k => { light = .5 * ease(k); }); }, 1200); later(() => el.classList.add('say'), 1900);
    } else { el.classList.add('hit'); later(() => { sound('contract-void'); el.classList.add('fadeseal'); tween(1500, k => { light = -.3 * k; }); }, 1300); later(() => el.classList.add('say'), 1800); }
    return api;
  }

  /* Росчерк рисунком SVG: для бумаги, где холст вышел бы мыльным. */
  const vec = (ink, col) => `<svg class="ctp-vec" viewBox="${-PAD} ${-PAD} ${FW + PAD * 2} ${FH + PAD * 2}" fill="none" stroke="${col}" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${segs(ink).list.map(q => `<path d="M${q.x0} ${q.y0}Q${q.cx} ${q.cy} ${q.x1} ${q.y1}" stroke-width="${Math.max(3, (q.w0 + q.w) / 2).toFixed(1)}"/>`).join('')}</svg>`;
  window.CtrPaper = {vec: (ink, lk, col) => vec(ink, col || rgba(look(lk).ink, 1)), make, pad, scene, draw, play, murk, emblem: k => `<svg viewBox="0 0 100 100" aria-hidden="true">${EMBLEM[k] || ''}</svg>`, reduced, esc, sound};
})();
