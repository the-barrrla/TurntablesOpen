/* Простой на телевизоре: «Город» (кто чем занят), броски по очереди крупно и итог — дни пролетают, наступает утро.
   Данные — j.downtime из /tv/state (turntables/downtime.py, tv). Холст 1920×1080 целиком масштабируется под экран.
   Рисунок — силуэты, дымка и свет: свет горит там, где герои. Звуки — виды downtime… в static/fx-picks.js. */
(function () {
  'use strict';
  const doc = document, W = 1920, H = 1080, G = 800;                                     // G — линия земли
  const SPOT = {alley: 130, forge: 372, tavern: 628, temple: 888, pit: 1130, library: 1372, market: 1592, inn: 1796};
  const TOPS = {alley: [156, 556], forge: [372, 616], tavern: [648, 540], temple: [922, 530], pit: [1130, 602], library: [1372, 530], market: [1584, 668], inn: [1796, 526]};
  const T = {step: 560, first: 900, read: 4600, fly: 3300, card: 620};        // мс: ячейка броска, пауза до первой, чтение итога, полёт дней, карточка итога
  const reduced = () => matchMedia('(prefers-reduced-motion: reduce)').matches;
  const esc = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c])).replace(/(\d) (зм|эм|см|мм|пм|дн|день|\d{3})(?!\d)/g, '$1\u00a0$2');
  const ic = n => window.ic ? window.ic(n) : '';
  const CHECK = '<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 13l5 5L20 6" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/></svg>';
  const sound = kind => { if (window.FX && FX.onSound) FX.onSound(kind); };

  // длинное слово в имени не рвётся на две строки, а становится мельче
  function fitName(el) {
    el.style.fontSize = '';
    const room = el.clientWidth, need = el.scrollWidth;
    if (need > room + 1) el.style.fontSize = Math.floor(parseFloat(getComputedStyle(el).fontSize) * room / need) + 'px';
  }

  /* ---------- рисунок города ---------- */
  function rnd(seed) { let s = seed; return () => (s = (s * 16807) % 2147483647) / 2147483647; }
  function town() {
    const r = rnd(41), S = SPOT;
    const win = (x, y, w, h, a) => `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${a || 1.5}" class="w"/>`;
    const arch = (x, y, w, h) => `<path d="M${x} ${y + h}V${y + w / 2}a${w / 2} ${w / 2} 0 0 1 ${w} 0V${y + h}Z" class="w"/>`;
    const house = (x, w, h, roof, o) => `<path d="M${x - w / 2} ${G}V${G - h}h${w}V${G}Z M${x - w / 2 - (o || 12)} ${G - h + 4}L${x} ${G - h - roof}L${x + w / 2 + (o || 12)} ${G - h + 4}Z"/>`;
    let far = '', x = -20;
    while (x < 1960) { const w = 44 + r() * 60, h = 90 + r() * 120, rf = 20 + r() * 46; far += `M${x.toFixed(0)} ${G}V${(G - h).toFixed(0)}l${(w / 2).toFixed(0)} ${(-rf).toFixed(0)}l${(w / 2).toFixed(0)} ${rf.toFixed(0)}V${G}Z`; x += w * .86; }
    const farWin = Array.from({length: 46}, () => `<rect x="${(r() * 1900).toFixed(0)}" y="${(G - 60 - r() * 110).toFixed(0)}" width="4" height="6" opacity="${(.15 + r() * .4).toFixed(2)}"/>`).join('');
    const stars = Array.from({length: 90}, () => `<circle cx="${(r() * 1920).toFixed(0)}" cy="${(80 + r() * 400).toFixed(0)}" r="${(.8 + r() * 1.4).toFixed(1)}" opacity="${(.25 + r() * .6).toFixed(2)}"/>`).join('');
    const b = {};
    b.alley = `<path d="M40 ${G}L46 ${G - 210}L30 ${G - 206}L78 ${G - 276}L122 ${G - 214}L108 ${G - 212}L112 ${G}Z M122 ${G}L118 ${G - 168}L106 ${G - 166}L156 ${G - 226}L214 ${G - 160}L200 ${G - 160}L206 ${G}Z"/>` + win(66, G - 176, 14, 22) + win(150, G - 128, 14, 20) + win(172, G - 74, 14, 20);
    b.forge = house(S.forge, 176, 104, 62) + `<path d="M${S.forge + 42} ${G - 90}V${G - 232}h34v150Z M${S.forge + 36} ${G - 232}h46v-12h-46Z"/>` + arch(S.forge - 58, G - 78, 72, 78) + win(S.forge + 34, G - 74, 26, 26);
    b.tavern = house(S.tavern + 20, 190, 150, 92) + house(S.tavern - 72, 92, 104, 56, 8) + `<path d="M${S.tavern + 74} ${G - 214}v-46h22v70Z M${S.tavern - 128} ${G - 96}h-34v5h8v30h-2v24h24v-24h-2v-30h6Z"/>` + [0, 1, 2].map(i => win(S.tavern - 50 + i * 54, G - 128, 24, 32)).join('') + arch(S.tavern - 4, G - 74, 44, 74) + win(S.tavern + 62, G - 66, 30, 34) + win(S.tavern - 96, G - 66, 30, 30) + win(S.tavern + 10, G - 188, 18, 24);
    b.temple = house(S.temple + 34, 170, 160, 92) + `<path d="M${S.temple - 92} ${G}V${G - 262}h66V${G}Z M${S.temple - 100} ${G - 258}L${S.temple - 59} ${G - 392}L${S.temple - 18} ${G - 258}Z M${S.temple - 61} ${G - 386}v-34h-9v-5h9v-12h5v12h9v5h-9v34Z"/><circle cx="${S.temple + 34}" cy="${G - 176}" r="19" class="w"/>` + [-34, 22, 78].map(d => arch(S.temple + d + 8, G - 122, 26, 78)).join('') + arch(S.temple - 70, G - 232, 20, 48) + arch(S.temple - 72, G - 80, 26, 80);
    b.pit = `<path d="M${S.pit - 116} ${G}V${G - 92}q116 -36 232 0V${G}Z"/><path d="M${S.pit - 104} ${G - 86}v-62h5v60Z M${S.pit + 99} ${G - 88}v-60h5v62Z M${S.pit - 3} ${G - 104}v-74h5v74Z"/><path d="M${S.pit + 2} ${G - 176}h46l-12 13l12 13h-46Z"/>` + [-84, -44, -14, 26, 64].map(d => arch(S.pit + d, G - 62, 22, 50)).join('');
    b.library = `<path d="M${S.library - 100} ${G}V${G - 150}h200V${G}Z M${S.library - 112} ${G - 150}h224v-14h-224Z M${S.library - 62} ${G - 164}v-34h124v34Z M${S.library - 62} ${G - 198}a62 58 0 0 1 124 0Z M${S.library - 3} ${G - 252}h6v-34h-6Z"/>` + [-82, -46, -10, 26, 62].map(d => arch(S.library + d, G - 124, 20, 76)).join('') + [-34, -8, 18].map(d => win(S.library + d, G - 188, 14, 18)).join('');
    b.market = [[-92, 74, 72], [-8, 92, 88], [78, 70, 66]].map(([d, w, h]) => `<path d="M${S.market + d - w / 2} ${G}V${G - h + 26}h${w}V${G}h-8V${G - h + 34}h${-(w - 16)}V${G}Z M${S.market + d - w / 2 - 8} ${G - h + 30}L${S.market + d} ${G - h - 26}L${S.market + d + w / 2 + 8} ${G - h + 30}Z"/>` + win(S.market + d - w / 2 + 10, G - h + 36, w - 20, h - 62, 2)).join('') + `<path class="rope" d="M${S.market - 104} ${G - 134}Q${S.market - 40} ${G - 96} ${S.market - 8} ${G - 128}T${S.market + 100} ${G - 122}"/>` + [-76, -46, -18, 30, 62].map((d, i) => `<circle cx="${S.market + d}" cy="${G - 112 + (i % 2) * 5}" r="5" class="w"/>`).join('');
    b.inn = house(S.inn, 196, 176, 80) + `<path d="M${S.inn - 70} ${G - 214}v-44h22v60Z"/>` + [0, 1].map(j => [0, 1, 2, 3].map(i => win(S.inn - 80 + i * 45, G - 156 + j * 52, 24, 30)).join('')).join('') + arch(S.inn - 20, G - 54, 40, 54) + win(S.inn - 10, G - 212, 20, 22);
    const all = Object.keys(b);
    const flame = d => `<path d="M${S.pit + d} ${G - 146}q-12 -16 0 -34q12 18 0 34Z"/>`;
    return `<div class="dtv-sky"></div><svg class="dtv-stars" viewBox="0 0 ${W} ${H}"><g fill="#f4e6cf">${stars}</g></svg>
      <i class="dtv-day"></i><i class="dtv-dawn"></i><div class="dtv-orb"><i class="sun"></i><i class="moon"></i></div>
      <svg class="dtv-town" viewBox="0 0 ${W} ${H}"><defs>
        <linearGradient id="dtvR" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#6d4236"/><stop offset=".25" stop-color="#2c2430"/><stop offset="1" stop-color="#0b0c14"/></linearGradient>
        <radialGradient id="dtvH"><stop offset="0" stop-color="#ffb04a" stop-opacity=".5"/><stop offset="1" stop-color="#ffb04a" stop-opacity="0"/></radialGradient>
        <linearGradient id="dtvF" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#c98a5a" stop-opacity="0"/><stop offset="1" stop-color="#c98a5a" stop-opacity=".34"/></linearGradient>
        <linearGradient id="dtvM" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff" stop-opacity=".55"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>
        <mask id="dtvK"><rect y="806" width="${W}" height="190" fill="url(#dtvM)"/></mask><filter id="dtvB" x="-5%" y="-5%" width="110%" height="110%"><feGaussianBlur stdDeviation="5 2"/></filter></defs>
        <path d="M0 690Q220 600 470 664T960 640T1450 660T1920 610V800H0Z" fill="#4a3239" opacity=".8"/>
        <path d="${far}" fill="#33242c"/><g class="farwin" fill="#ffc46b">${farWin}</g><rect y="520" width="${W}" height="280" fill="url(#dtvF)"/>
        ${all.map(k => `<ellipse class="halo" data-spot="${k}" cx="${S[k]}" cy="${G - 90}" rx="210" ry="180" fill="url(#dtvH)"/>`).join('')}
        <g id="dtvG" fill="#14101a">${all.map(k => `<g class="bld" data-spot="${k}">${b[k]}</g>`).join('')}</g>
        <rect y="800" width="${W}" height="280" fill="url(#dtvR)"/><g mask="url(#dtvK)"><use href="#dtvG" transform="matrix(1 0 0 -.62 0 1300)" filter="url(#dtvB)"/></g>
        <path d="M0 794H${W}V806H0Z" fill="#0d0a10"/><g stroke="#e9b97a" stroke-opacity=".16" stroke-width="2">${Array.from({length: 26}, () => `<path d="M${(r() * 1900).toFixed(0)} ${(826 + r() * 124).toFixed(0)}h${(30 + r() * 90).toFixed(0)}"/>`).join('')}</g></svg>
      <svg class="dtv-air" viewBox="0 0 ${W} ${H}"><g class="smoke" data-spot="forge"><ellipse cx="${S.forge + 60}" cy="${G - 262}" rx="17" ry="13"/><ellipse cx="${S.forge + 60}" cy="${G - 262}" rx="17" ry="13"/><ellipse cx="${S.forge + 60}" cy="${G - 262}" rx="17" ry="13"/></g>
        <g class="smoke thin" data-spot="inn"><ellipse cx="${S.inn - 59}" cy="${G - 276}" rx="11" ry="9"/><ellipse cx="${S.inn - 59}" cy="${G - 276}" rx="11" ry="9"/></g>
        <g class="fire" data-spot="pit">${flame(-102)}${flame(102)}</g></svg><i class="dtv-warm"></i>`;
  }

  /* ---------- слой ---------- */
  let L = null, D = null, sig = '', known = new Set(), q = [], playing = false, timers = [], raf = 0, shown = null, hush = 0;
  const $ = s => L.querySelector(s);
  const later = (fn, ms) => { const t = setTimeout(fn, ms); timers.push(t); return t; };
  function stopAll() { timers.forEach(clearTimeout); timers = []; cancelAnimationFrame(raf); playing = false; q = []; shown = null; }
  function fit() {
    if (!L) return;
    const w = innerWidth, h = innerHeight, k = Math.min(w / W, h / H);
    $('.dtv-box').style.transform = `translate(${(w - W * k) / 2}px, ${(h - H * k) / 2}px) scale(${k})`;
  }
  addEventListener('resize', fit);
  function build() {
    L = doc.createElement('section');
    L.className = 'dtv';
    L.setAttribute('aria-label', 'Простой');
    L.innerHTML = `<div class="dtv-box"><div class="dtv-cam" aria-hidden="true">${town()}</div><i class="dtv-shade"></i>
      <svg class="dtv-threads" viewBox="0 0 ${W} ${H}" aria-hidden="true"></svg><div class="dtv-perches"></div><div class="dtv-days"></div>
      <div class="dtv-roll"><div class="dtv-queue"></div><div class="dtv-spot"></div></div>
      <div class="dtv-end"></div><header class="dtv-top"><span></span><b></b><span></span></header></div>`;
    doc.body.appendChild(L);
    fit();
  }
  function ava(h, cls) {
    const m = 'dtv-ava ' + (cls || '') + ' pm-' + h.mask;
    return h.src ? `<span class="${m}"><img src="${esc(h.src)}" alt=""></span>` : `<span class="${m}"><b>${esc((h.n || '?').slice(0, 1).toUpperCase())}</b></span>`;
  }
  const hero = id => D.heroes.find(h => h.id === id);
  const goodCls = g => g > 0 ? 'good' : g < 0 ? 'bad' : '';
  const spotOf = h => h.acts.length && SPOT[h.acts[0].place] ? h.acts[0].place : 'inn';
  function light(list) {
    const on = new Set(list);
    L.querySelectorAll('[data-spot]').forEach(el => el.classList.toggle('lit', on.has(el.dataset.spot)));
  }
  function camera(place) {
    const cam = $('.dtv-cam');
    if (!place) { cam.style.transform = ''; return; }
    const k = 1.62, x = Math.max(-(W * k - W), Math.min(0, W / 2 - SPOT[place] * k)), y = 700 - 660 * k;
    cam.style.transform = `translate(${x}px, ${Math.max(-(H * k - H), Math.min(0, y))}px) scale(${k})`;
  }

  /* ---------- «Город»: имена висят над домами, нить ведёт туда, где герой ---------- */
  function drawTown(fresh) {
    const hs = D.heroes.map(h => ({h, k: spotOf(h), on: D.stage !== 'plan' || h.ready})).sort((a, b) => SPOT[a.k] - SPOT[b.k]);
    const w = Math.min(400, 1840 / Math.max(1, hs.length)), kf = Math.max(.6, Math.min(1, w / 330));
    hs.forEach((p, i) => { p.c = Math.max(SPOT[p.k], 40 + w / 2, i ? hs[i - 1].c + w : 0); });
    for (let i = hs.length - 1, lim = 1880 - w / 2; i >= 0; i--) { hs[i].c = Math.min(hs[i].c, lim); lim = hs[i].c - w; }
    const box = $('.dtv-perches'), th = $('.dtv-threads');
    box.style.setProperty('--k', kf);
    hs.forEach((p, i) => {
      const id = p.h.id, res = D.stage === 'rolls' ? (D.results || []).filter(r => r.hero === id).slice(-3) : [];
      let el = box.querySelector(`[data-h="${id}"]`);
      if (!el) { el = doc.createElement('div'); el.className = 'dtv-perch'; el.dataset.h = id; el.style.setProperty('--i', i); box.appendChild(el); }
      const html = `${ava(p.h, 'l')}<b class="nm">${esc(p.h.n)}</b>${res.length ? res.map(r => `<small class="end ${goodCls(r.good)}">${ic(r.ic)} ${esc(r.t)}</small>`).join('') : `<span>${esc(p.h.line)}</span>${p.h.then ? `<small>${esc(p.h.then)}</small>` : ''}`}`;
      if (el._html !== html) { el.innerHTML = html; el._html = html; }
      el.style.width = w + 'px';
      fitName(el.querySelector('b.nm'));
      el.style.transform = `translateX(${p.c - w / 2}px)`;
      el.classList.toggle('wait', !p.on);
      const [x, y] = TOPS[p.k], top = 116 + el.offsetHeight + 16, mid = Math.max(top + 40, 450), d = `M${p.c} ${top}C${p.c} ${mid} ${x} ${mid - 20} ${x} ${y}`;
      let g = th.querySelector(`[data-h="${id}"]`);
      if (!g) { th.insertAdjacentHTML('beforeend', `<g data-h="${id}"><path pathLength="1"/><circle r="6"/></g>`); g = th.lastElementChild; }
      const was = g.classList.contains('on'), moved = g._d !== d;
      g._d = d;
      g.firstElementChild.setAttribute('d', d);
      g.lastElementChild.setAttribute('cx', x); g.lastElementChild.setAttribute('cy', y);
      if (moved && was && p.on && !fresh) { g.classList.remove('on'); void g.getBoundingClientRect(); }           // герой перешёл к другому дому — нить тянется заново
      g.classList.toggle('on', p.on);
      if (p.on && !was && !fresh) { el.classList.remove('pop'); void el.offsetWidth; el.classList.add('pop'); }
    });
    box.querySelectorAll('[data-h]').forEach(el => { if (!hero(+el.dataset.h)) el.remove(); });
    th.querySelectorAll('[data-h]').forEach(el => { if (!hero(+el.dataset.h)) el.remove(); });
    light(hs.filter(p => p.on).map(p => p.k));
  }
  function days() {
    const n = D.days, ev = D.events.filter(e => e.day >= 1 && e.day <= n);
    $('.dtv-days').innerHTML = `<div class="ticks" style="--n:${n}">${(D.ticks || []).map(t => `<i>${t}</i>`).join('')}</div>` +
      `<div class="axis">${ev.map(e => `<span style="left:${((e.day - .5) / n * 100).toFixed(2)}%">${ic('u-flag')}<b>${esc(e.t)}</b></span>`).join('')}</div>`;
    // подписи соседних дней не налезают друг на друга: занятая строка — значит, ниже
    const ends = [];
    $('.dtv-days').querySelectorAll('.axis span').forEach(el => {
      const w = el.offsetWidth, mid = Math.max(w / 2 - 30, Math.min(1830 - w / 2, el.offsetLeft)), from = mid - w / 2;       // подпись стоит серединой на дне, но не уходит за край
      const i = ends.findIndex(x => x <= from), row = i < 0 ? ends.length : i;
      el.style.left = mid + 'px';
      ends[row] = from + w + 18;
      if (row > 1) el.remove(); else el.style.setProperty('--row', row);
    });
  }
  function head() {
    const t = $('.dtv-top').children;
    t[0].textContent = D.camp || '';
    t[1].innerHTML = ic('u-hourglass') + ' ' + esc(D.stage === 'done' ? (D.cut ? 'Простой прерван' : 'Простой закончен') : [D.span, D.place].filter(Boolean).join(' · '));
    t[2].textContent = D.stage === 'done' ? D.to : D.from && D.to ? D.from + ' → ' + D.to : '';
  }
  function mode(m) { L.dataset.mode = m; }

  /* ---------- броски: город темнеет, камера идёт к месту занятия, герой крупно ---------- */
  function queueRow(cur, hide) {
    $('.dtv-queue').innerHTML = D.heroes.map(h => {
      const done = h.rolled && !(hide && hide.has(h.id));
      return `<span class="${h.id === cur ? 'now' : ''}${done ? ' ok' : ''}">${ava(h, 's')}<b>${esc(h.n)}</b>${done ? CHECK : ''}</span>`;
    }).join('');
  }
  function spotlight(x, res) {
    const h = hero(x.hero); if (!h) return;
    mode('rolls');
    camera(SPOT[x.place] ? x.place : 'inn');
    light([SPOT[x.place] ? x.place : 'inn']);
    queueRow(h.id, new Set(q.concat(res ? [res] : []).map(r => r.hero)));
    const slots = x.slots || [], el = $('.dtv-spot'), key = JSON.stringify([h.id, x.tv, slots.map(s => s.t)]);
    if (el.dataset.wait === key) { delete el.dataset.wait; return true; }          // этот же бросок уже на экране и ждал костей — открываем числа, а не показываем всё заново
    const same = el.dataset.hero === String(h.id) && !!el.firstElementChild;       // второе занятие того же героя: лицо и имя стоят на месте
    el.innerHTML = `${ava(h, 'xl')}<div><b class="nm">${esc(h.n)}</b><span class="do">${ic(x.ic)} ${esc(x.tv)}</span>
      ${slots.length ? `<div class="slots n${Math.min(4, slots.length)}">${slots.map(s => `<div><small>${esc(s.t)}</small><b>?</b><i></i></div>`).join('')}</div>` : ''}<p class="res"></p></div>`;
    el.dataset.hero = h.id;
    if (res) delete el.dataset.wait; else el.dataset.wait = key;
    el.classList.remove('in'); el.classList.toggle('same', same); void el.offsetWidth; el.classList.add('in');
    return false;
  }
  function openSlot(i, s) {
    const el = $('.dtv-spot').querySelectorAll('.slots > div')[i]; if (!el) return;
    el.querySelector('b').textContent = s.v == null ? '—' : s.v;
    el.classList.add('open');
    if (s.dc) { el.classList.add(s.ok ? 'ok' : 'bad'); el.querySelector('i').innerHTML = s.ok ? CHECK : ic('u-close'); }
  }
  function verdict(r) {
    const p = $('.dtv-spot .res'); if (!p) return;
    p.textContent = r.t; p.className = 'res in ' + goodCls(r.good);
    queueRow(r.hero, new Set(q.map(x => x.hero)));
  }
  function play() {
    if (playing) return;
    const r = q.shift();
    if (!r) { rest(); return; }
    playing = true; shown = 'r:' + r.key;
    const calm = reduced(), step = calm ? 0 : T.step, seen = spotlight(r, r), at = calm ? 0 : seen ? 250 : T.first;
    r.slots.forEach((s, i) => later(() => { openSlot(i, s); if (!calm || !i) sound('downtime-slot'); }, at + i * step));
    later(() => { verdict(r); sound(r.good > 0 ? 'downtime-good' : r.good < 0 ? 'downtime-bad' : 'downtime-lit'); }, at + r.slots.length * step + (calm ? 0 : 260));
    later(() => { playing = false; play(); }, at + r.slots.length * step + T.read);
  }
  // очередь пуста: ждём того, кто бросает сейчас, а когда бросили все — снова весь город, с итогами под именами
  function rest() {
    if (D.stage === 'done') { finale(true); return; }
    if (D.stage === 'rolls' && D.now && hero(D.now.hero)) {
      const k = 'n:' + JSON.stringify(D.now);
      if (shown !== k) { shown = k; spotlight(D.now); } else queueRow(D.now.hero);
      return;
    }
    shown = 'town';
    mode('town'); camera(null); drawTown();
    delete $('.dtv-spot').dataset.hero;
  }

  /* ---------- итог: дни пролетают, наступает утро, герои с итогами ---------- */
  const DAWN = 314;
  const daysText = n => n + (n % 10 === 1 && n % 100 !== 11 ? ' день' : n % 10 > 1 && n % 10 < 5 && (n % 100 < 12 || n % 100 > 14) ? ' дня' : ' дней');
  const past = n => (n % 10 === 1 && n % 100 !== 11 ? 'Прошёл ' : 'Прошло ');
  function sky(turn) {            // turn — оборот неба в градусах: 0 — полдень, 180 — полночь
    const c = Math.cos(turn * Math.PI / 180), st = L.style;
    st.setProperty('--turn', turn.toFixed(2) + 'deg');
    st.setProperty('--day', Math.max(0, c * 1.25 - .1).toFixed(3));
    st.setProperty('--night', Math.max(0, -c).toFixed(3));
  }
  function cards(live) {
    const n = D.heroes.length, cols = n > 4 ? Math.ceil(n / 2) : n;        // карточки внизу: над ними видно рассвет и крыши
    $('.dtv-end').innerHTML = `<h2><span class="past">${past(D.days)}</span><span class="cnt">${esc(D.span)}</span></h2>
      <div class="cards${n > 4 ? ' two' : ''}" style="--c:${cols}">${D.heroes.map((h, i) => `<div class="card${live ? ' off' : ''}" style="--i:${i}"><div class="who">${ava(h, 'm')}<b class="nm">${esc(h.n)}</b></div>${(h.end || []).map(e =>
        `<p class="${goodCls(e.good)}">${ic(e.ic)}<span>${esc(e.t)}</span></p>`).join('')}</div>`).join('')}</div>`;
    $('.dtv-end').querySelectorAll('.nm').forEach(fitName);
  }
  function finale(live) {
    if (shown === 'end') return;
    shown = 'end';
    camera(null); light([]);
    cards(live);
    if (!live || reduced()) {
      mode('end'); sky(DAWN);
      $('.dtv-end').querySelectorAll('.card').forEach(c => c.classList.remove('off'));
      if (live) sound('downtime-end');
      return;
    }
    playing = true;
    hush = Date.now() + 9000;
    mode('fly');
    sound('downtime-fly');
    const cnt = $('.dtv-end .cnt'), pastEl = $('.dtv-end .past'), span = D.span, last = D.days, turns = last < 2 ? 0 : last < 5 ? 1 : 2;       // не чаще полутора смен дня и ночи в секунду
    const from = 100, to = DAWN + 360 * turns, t0 = performance.now();
    const ease = x => x < .5 ? 2 * x * x : 1 - Math.pow(-2 * x + 2, 2) / 2;
    (function frame(t) {
      const x = Math.min(1, Math.max(0, (t - t0) / T.fly)), e = ease(x);
      sky(from + (to - from) * e);
      const n = x < 1 ? Math.max(1, Math.round(last * e)) : last;                 // «Прошёл 1 день», «Прошло 2 дня», «Прошёл 21 день» — слово меняется вместе с числом
      pastEl.textContent = past(n); cnt.textContent = x < 1 ? daysText(n) : span;
      if (x < 1) { raf = requestAnimationFrame(frame); return; }
      mode('end');
      sound('downtime-end');
      $('.dtv-end').querySelectorAll('.card').forEach((c, i) => later(() => c.classList.remove('off'), 900 + i * T.card));
      later(() => { playing = false; }, 1200 + D.heroes.length * T.card);
    })(t0);
  }

  /* ---------- обновление с сервера: true — на экране что-то изменилось (заставка простоя ждёт) ---------- */
  function hide() {
    if (!L) return false;
    stopAll();
    const el = L; L = null; D = null; sig = ''; known = new Set();
    el.classList.add('out');
    setTimeout(() => el.remove(), reduced() ? 0 : 900);
    return true;
  }
  function update(d) {
    if (!d || !d.heroes.length) return hide();
    const s = JSON.stringify(d);
    if (s === sig) return false;
    const first = !L, prev = D;
    if (L && prev && prev.id !== d.id) { hide(); return update(d); }
    sig = s; D = d;
    if (first) {
      build();
      (d.results || []).forEach(r => known.add(r.key));
      sky(100);
      requestAnimationFrame(() => { if (L) L.classList.add('in'); });
    }
    head();
    if (d.stage === 'done') {
      if (first) { finale(false); return true; }
      if (prev.stage !== 'done') q = [];
      if (!playing) finale(true);                                   // идёт чей-то итог — он доиграет, и rest() покажет финал
      return true;
    }
    if (shown === 'end' || !first && prev.stage === 'rolls' && d.stage === 'plan') { stopAll(); $('.dtv-end').innerHTML = ''; sky(100); }       // Мастер отменил завершение или вернул выбор
    days();
    if (d.stage === 'plan') {
      const fresh = first || !prev || prev.stage !== 'plan', was = new Set(fresh ? [] : prev.heroes.filter(h => h.ready).map(h => h.id));
      shown = 'town'; mode('town'); camera(null); drawTown(first);
      if (first) later(() => sound('downtime'), reduced() ? 0 : 350);
      else if (d.heroes.some(h => h.ready && !was.has(h.id)) && !fresh) sound('downtime-lit');
      return true;
    }
    if (first) drawTown(true);
    (d.results || []).forEach(r => { if (!known.has(r.key)) { known.add(r.key); q.push(r); } });
    if (!playing) play();
    return true;
  }
  // дни пролетают под свою музыку: звуки плиток отряда (сняли истощение, добавили монеты) в эти секунды молчат — tv.js, sound
  const mutes = kind => Date.now() < hush && !/^downtime/.test(kind);
  window.DowntimeTV = {update, mutes};
})();
