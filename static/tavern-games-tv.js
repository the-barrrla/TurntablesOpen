/* Игры в таверне на телевизоре: круглый стол под лампой, медальоны вокруг, в середине то, вокруг чего спор (turntables/tavern_games.py, tv).
   Данные — j.tavern из /tv/state: только общее, тайных костей в них нет. Холст 1920×1080 целиком масштабируется под экран.
   Рисунок — силуэты, дымка и свет, как у простоя и лавки. Места живут по ключу: портрет не мигает, меняется только сказанное о нём. */
(function () {
  'use strict';
  const doc = document, W = 1920, H = 1080, GOLD = 'зм';
  const T = {first: 1300, show: 4600, reveal: 1500, fly: 260};          // мс: тишина первого кадра, сколько держим вскрытые кости, пауза перед ними, полёт ножа
  const calm = () => !!(window.Calm && Calm.on());          // «Тихая сессия»: стол виден, но без движения и без победы на весь экран
  const reduced = () => calm() || matchMedia('(prefers-reduced-motion: reduce)').matches;
  const esc = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
  const ic = n => window.ic ? window.ic(n) : '';
  const sound = kind => { if (window.FX && FX.onSound) FX.onSound(kind); };
  const has = (a, k) => (a || []).includes(k);
  const GAMES = {liar: ['Лжец', 'u-eye-off', 'Врать или поймать на вранье'], poker: ['Покер на костях', 'u-dice', 'Поднять ставку или бросить руку'], twenty: ['Двадцать одно', 'u-flame', 'Ещё или хватит'],
    arm: ['Армрестлинг', 'u-hand', 'Кто дожмёт первым'], drink: ['Кто кого перепьёт', 'u-food', 'Кто останется на ногах'], knives: ['Ножи в стену', 'u-aoe', 'С каждым кругом мишень меньше'],
    ante: ['Ставка трёх драконов', 'u-flame', 'Карты, драконы и общий банк'], chess: ['Драконьи шахматы', 'u-layers', 'Небо, земля, подземелье'], rats: ['Крысиные бега', 'u-run', 'Чья крыса прибежит первой'],
    shell: ['Напёрстки', 'u-eye', 'Уследить за горошиной'], fist: ['Кулачный круг', 'u-combat', 'Пять раундов или нокаут']};
  const OUT = {fold: 'пас', bust: 'перебор', fell: 'под столом', lost: 'проигрыш', left: 'вне игры', caught: 'пойман за руку', miss: 'промах', mate: 'мат', yield: 'сдача', ko: 'нокаут'};
  const AIMS = [['Доска', 10], ['Кольцо', 15], ['Яблочко', 20]], ALE = '#e0a040';
  const SND = {cup: 'light-hit', bid: 'ui-place', doubt: 'hit', coin: 'coins-count', fold: 'light-hit', roll: 'dice', bust: 'downtime-bad', best: 'downtime-good', push: 'dmg-punch', pour: 'downtime-slot', fell: 'hit', hit: 'dmg-dagger', wide: 'light-hit',
    accuse: 'ui-warn', caught: 'stamp', start: 'coins-count',
    card: 'ui-place', step: 'ui-place', take: 'hit', luck: 'ui-warn', run: 'light-hit', spin: 'downtime-slot', sway: 'dmg-punch', extra: 'ui-place'};

  let L = null, D = null, sig = '', seen = 0, els = {}, timers = [], open = '', winner = '', tilt = 0, arm = 0, knives = 0;
  const $ = s => L.querySelector(s);
  const later = (fn, ms) => { const t = setTimeout(() => { if (L) fn(); }, ms); timers.push(t); return t; };
  const money = cp => { const out = []; [[GOLD, 100], ['см', 10], ['мм', 1]].forEach(([n, v]) => { const c = Math.floor(cp / v); cp -= c * v; if (c) out.push(String(c).replace(/\B(?=(\d{3})+$)/g, '\u00a0') + '\u00a0' + n); }); return out.join(' ') || '0\u00a0мм'; };
  const seat = k => D.seats.find(s => s.k === k);
  const more = () => D.phase !== 'lobby' && window.TavernTVMore[D.game];
  const nm = k => (seat(k) || {}).name || (D.last && D.last.shown[k]) || 'Незнакомец';

  /* ---------- рисунок ---------- */
  function room() {
    const bottle = (x, h, w) => `<path d="M${x} 300v${-h * .55}q0 -${h * .12} ${w * .3} -${h * .16}v-${h * .29}h${w * .4}v${h * .29}q${w * .3} ${h * .04} ${w * .3} ${h * .16}v${h * .55}Z"/>`;
    const keg = x => `<path d="M${x} 300q-16 -58 0 -116h150q16 58 0 116Z"/>`;
    return `<svg viewBox="0 0 ${W} ${H}" class="tgv-art">
      <defs><radialGradient id="tgv-top" cx="50%" cy="34%" r="66%"><stop offset="0" stop-color="#b9753a"/><stop offset=".45" stop-color="#7d4a25"/><stop offset="1" stop-color="#2f1a10"/></radialGradient>
        <linearGradient id="tgv-cone" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ffd890" stop-opacity=".62"/><stop offset="1" stop-color="#ffb655" stop-opacity="0"/></linearGradient></defs>
      <g class="back"><path d="M0 300H620V312H0ZM1300 300H1920V312H1300Z"/>${keg(60)}${keg(236)}${[430, 470, 506, 556].map((x, i) => bottle(x, [96, 70, 110, 84][i], 30)).join('')}${[1330, 1380, 1416, 1462].map((x, i) => bottle(x, [80, 112, 66, 98][i], 30)).join('')}${keg(1530)}${keg(1706)}</g>
      <path class="cone" d="M900 40H1020L1640 760H280Z" fill="url(#tgv-cone)"/>
      <g class="lamp"><path d="M957 0H963V34H957Z"/><path d="M880 74Q960 -4 1040 74Z"/></g><ellipse cx="960" cy="78" rx="52" ry="12" class="bulb"/>
      <g class="wall"><path class="planks" d="M700 330H1220V900H700Z"/><path class="seams" d="M804 330V900M908 330V900M1012 330V900M1116 330V900"/></g>
      <g class="table"><ellipse cx="960" cy="734" rx="668" ry="290" class="under"/><ellipse cx="960" cy="702" rx="660" ry="282" fill="url(#tgv-top)"/><ellipse cx="960" cy="702" rx="628" ry="260" class="rim"/>
      <path class="legs" d="M560 940Q600 1010 590 1080H700Q700 1020 720 972ZM1360 940Q1320 1010 1330 1080H1220Q1220 1020 1200 972Z"/></g></svg>`;
  }
  function smoke() {
    return [[300, 420, 17], [860, 250, 23], [1420, 380, 19], [1100, 520, 27]].map(([x, y, d], i) => `<i style="left:${x}px;top:${y}px;animation-duration:${d}s;animation-delay:${1.4 - i * 5}s"></i>`).join('');
  }
  const PIPS = {1: [4], 2: [0, 8], 3: [0, 4, 8], 4: [0, 2, 6, 8], 5: [0, 2, 4, 6, 8], 6: [0, 2, 3, 5, 6, 8]};
  const die = (v, cls) => `<svg class="tgv-die ${cls || ''}" viewBox="0 0 40 40"><rect x="1" y="1" width="38" height="38" rx="8"/>${PIPS[v].map(i => `<circle cx="${10 + i % 3 * 10}" cy="${10 + Math.floor(i / 3) * 10}" r="3.8"/>`).join('')}</svg>`;
  const cup = on => `<svg class="tgv-cup${on ? ' on' : ''}" viewBox="0 0 60 60"><path d="M15 8H45L54 52Q30 60 6 52Z"/><path class="band" d="M12.4 20H47.6L49 27H11Z"/></svg>`;
  function mug(fill, color, cls) {
    return `<svg class="tgv-mug ${cls || ''}" viewBox="0 0 100 100"><path class="ear" d="M70 34h10q14 0 14 18t-14 18h-10"/><path class="body" d="M14 18H72L68 92H18Z"/><path class="ale" d="M20 ${86 - fill * 60}H${66 + fill * 2}L64 86H22Z" style="fill:${color}"/>${fill > .9 ? '<path class="foam" d="M12 22q4 -14 16 -8q8 -10 18 -2q12 -8 18 2q12 0 9 10q-6 9 -14 3q-8 8 -18 1q-12 7 -29 -6Z"/>' : ''}</svg>`;
  }
  const coins = n => `<svg class="tgv-coins" viewBox="0 0 220 96">${Array.from({length: n}, (_, i) => { const c = i % 5, h = Math.floor(i / 5); return `<g transform="translate(${26 + c * 42} ${80 - h * 11 - (c % 2) * 3})"><ellipse rx="22" ry="8" class="s" cy="4"/><ellipse rx="22" ry="8"/></g>`; }).join('')}</svg>`;

  /* ---------- слой ---------- */
  function fit() {
    if (!L) return;
    const w = innerWidth, h = innerHeight, k = Math.min(w / W, h / H);
    $('.tgv-box').style.transform = `translate(${(w - W * k) / 2}px, ${(h - H * k) / 2}px) scale(${k})`;
  }
  addEventListener('resize', fit);
  function build() {
    L = doc.createElement('section');
    L.className = 'tgv';
    L.setAttribute('aria-label', 'Игры в таверне');
    L.innerHTML = `<div class="tgv-box"><div class="tgv-room" aria-hidden="true">${room()}</div><div class="tgv-smoke" aria-hidden="true">${smoke()}</div>
      <div class="tgv-mid"></div><div class="tgv-bank"></div><div class="tgv-seats"></div>
      <header class="tgv-head"><span></span><b></b><span></span></header><p class="tgv-say"></p><div class="tgv-win" hidden></div></div>`;
    doc.body.appendChild(L);
    fit();
  }

  /* ---------- места ---------- */
  function place(i, n) {                   // дугой над столом; низ экрана свободен для слов
    const a = (n === 1 ? 90 : n <= 4 ? 180 - 180 * i / (n - 1) : 196 - 212 * i / (n - 1)) * Math.PI / 180;
    return [960 + (n > 7 ? 815 : 770) * Math.cos(a), 640 - 428 * Math.sin(a)];
  }
  function face(s) {
    return s.src ? `<span class="tgv-ava pm-${s.mask}"><img src="${esc(s.src)}" alt=""></span>` : `<span class="tgv-ava pm-${s.mask}"><b>${s.name === 'Незнакомец' ? ic('u-user') : esc(s.name.slice(0, 1).toUpperCase())}</b></span>`;
  }
  const outed = k => open === 'doubt' && D.g.show.loser === k ? '' : D.out[k];          // пока все смотрят на «Не верю», проигравшего не выдаём
  function about(s) {                      // две строки под именем: крупное число места и что он сейчас делает
    const k = s.k, g = D.g, out = outed(k);
    if (D.phase === 'lobby') return ['', s.on === '-' ? 'смотрит' : s.on ? 'ставит на: ' + esc(nm(s.on)) : ''];
    if (D.back[k]) return ['', 'ставка на: ' + esc(nm(D.back[k]))];
    if (!has(D.play, k)) return ['', 'смотрит'];
    let big = '', small = out ? OUT[out] : '';
    if (more()) return more().about ? more().about(V, k) : ['', small];
    if (D.game === 'liar') {
      if (open === 'dice' && g.show && g.show.dice[k]) big = `<span class="tgv-dice">${g.show.dice[k].map(v => die(v, v === g.show.f || g.show.wild && v === 1 ? 'hit' : '')).join('')}</span>`;
      else if (!out) big = cup(open === 'doubt' || has(g.in, k));
      if (!out) small = 'костей: ' + (g.left[k] + (open === 'doubt' && g.show.loser === k ? 1 : 0));
    } else if (D.game === 'poker') {
      if (g.show && g.show[k]) { big = `<span class="tgv-dice">${g.show[k].dice.map(v => die(v)).join('')}</span>`; small = g.show[k].name; }
      else if (!out) { big = cup(has(g.in, k)); if (D.stake) small = money(D.put[k]); }
    } else if (D.game === 'twenty') { big = g.sum[k] ? `<b class="tgv-n${g.sum[k] === 21 ? ' best' : ''}">${g.sum[k]}</b>` : ''; if (!out) small = has(g.done, k) ? g.sum[k] === 21 ? 'ровно' : 'хватит' : g.host === k ? 'ведёт' : ''; }
    else if (D.game === 'arm') { if (g.last) { big = `<b class="tgv-n">${g.last.by[k].sum}</b>`; small = small || 'против ' + g.last.by[k].dc; } if (has(g.in, k)) small = 'готов'; }
    else if (D.game === 'drink') { big = `<span class="tgv-mugs">${mug(has(g.in, k) ? 0 : 1, has(g.in, k) ? 'none' : ALE)}<b class="tgv-n">${g.mugs[k]}</b></span>`; if (!out && has(g.in, k)) small = 'выпито'; }
    else big = `<span class="tgv-dots">${g.hits[k].slice(-6).map(h => `<i class="${h.ok ? 'win' : 'on'}"></i>`).join('')}</span>`;
    return [big, small];
  }
  function seats() {
    const box = $('.tgv-seats'), all = D.seats, shown = more() && more().noseats ? [] : more() && more().place ? all.filter(s => has(D.play, s.k)) : all, n = shown.length, now = new Set(shown.map(s => s.k));
    box.dataset.n = n > 7 ? 'many' : 'few';
    Object.keys(els).forEach(k => { if (!now.has(k)) { els[k].el.remove(); delete els[k]; } });
    shown.forEach((s, i) => {
      let e = els[s.k];
      const [x, y] = (more() && more().place || place)(i, n), [big, small] = about(s), step = D.game === 'drink' && D.phase !== 'lobby' ? Math.min(2, D.g.mugs[s.k] || 0) : 0;
      if (!e) { e = els[s.k] = {el: doc.createElement('div')}; box.appendChild(e.el); e.el.innerHTML = '<div class="tgv-face"></div><b class="tgv-nm"></b><div class="tgv-big"></div><small></small>'; }
      const c = e.el.children, put = (j, h) => { if (e[j] !== h) { e[j] = h; c[j].innerHTML = h; if (j === 1) fitName(c[1]); } };
      e.el.style.left = x + 'px'; e.el.style.top = y + 'px';
      e.el.className = 'tgv-seat' + (D.phase === 'play' && has(D.waits, s.k) ? ' turn' : '') + (outed(s.k) || s.gone ? ' out' : '') + (D.phase === 'over' && open === 'win' && has(D.res.win, s.k) ? ' won' : '') + (step && !D.out[s.k] ? ' sway' + step : '') + (D.out[s.k] === 'fell' ? ' fell' : D.out[s.k] === 'ko' ? ' ko' : '') + (D.acc && D.acc.to === s.k ? ' accused' : '');
      put(0, face(s)); put(1, esc(s.name)); put(2, big); put(3, small);
    });
  }
  function fitName(el) {
    let s = 32; el.style.fontSize = '';
    while ((el.scrollHeight > s * 2.3 || el.scrollWidth > el.clientWidth + 1) && s > 20) { s -= 2; el.style.fontSize = s + 'px'; }
  }

  /* ---------- середина стола ---------- */
  function mid() {
    const g = D.g, [name, icon, pitch] = GAMES[D.game];
    if (D.phase === 'lobby') return `<div class="tgv-title">${ic(icon)}<b>${name}</b><span>${pitch}</span><small>Садитесь со своих планшетов: «Отряд», «За стол»</small></div>`;
    if (more()) return more().mid(V);
    if (D.game === 'liar') {
      if (open === 'doubt') return '<div class="tgv-doubt">Не верю</div>';
      if (g.show) return `<div class="tgv-bid"><b>${g.show.n}</b><i>×</i>${die(g.show.f)}</div><p class="${g.show.got >= g.show.n ? 'good' : 'bad'}">Нашлось: ${g.show.got}. Минус кость: ${esc(nm(g.show.loser))}</p>`;
      if (g.stage === 'roll') return `<p class="tgv-stage">Кости под ладонь</p>`;
      return g.bid ? `<div class="tgv-bid new"><b>${g.bid.n}</b><i>×</i>${die(g.bid.f)}</div><p>Называет: ${esc(nm(g.bid.by))}. Всего костей: ${g.total}</p>` : `<p class="tgv-stage">Первое слово: ${esc(nm(D.turn))}</p><p>Всего костей: ${g.total}</p>`;
    }
    if (D.game === 'poker') return `<p class="tgv-stage">${{roll: 'Кости под ладонь', bet: `Круг ставок ${g.lap}`, swap: 'Переброс', show: 'Вскрытие'}[g.stage]}</p>${D.stake && g.stage !== 'show' && g.stage !== 'roll' ? `<p>Ставка: ${money(g.to)}</p>` : ''}`;
    if (D.game === 'twenty') {
      const x = D.feed.filter(e => e.s === 'roll').pop(), m = x && /ещё (\d)/.exec(x.t);
      return m ? `<div class="tgv-bid new">${die(+m[1])}</div><p>${esc(nm(x.k))}</p>` : `<p class="tgv-stage">Кто ближе к 21</p><p>Ведёт: ${esc(nm(g.host))}</p>`;
    }
    if (D.game === 'arm') return `<svg class="tgv-arm" viewBox="-420 -330 840 400">${[-3, -2, -1, 0, 1, 2, 3].map(i => { const a = i * 24 * Math.PI / 180; return `<circle cx="${(Math.sin(a) * 296).toFixed(0)}" cy="${(-Math.cos(a) * 296 + 10).toFixed(0)}" r="${Math.abs(i) === 3 ? 13 : 9}" data-p="${-i}"/>`; }).join('')}<path class="r up"/><path class="r"/><path class="r cuff"/><path class="l up"/><path class="l"/><path class="l cuff"/><g class="fist"><path d="M-46 14q-10 -52 30 -62q30 -14 54 6q24 14 16 52q-6 34 -50 36q-44 0 -50 -32Z"/><path class="lines" d="M-24 -30q6 24 -2 40M-2 -38q6 24 0 42M20 -36q6 22 0 38M-44 22q30 10 60 0"/></g></svg>`;
    if (D.game === 'drink') return `<div class="tgv-pour">${mug(1, ALE, 'huge')}</div><p>Круг ${D.round}, Сл ${g.dc}</p>`;
    return target();
  }
  function target() {
    const R = [62, 34, 9], lvl = D.g.lvl;
    let out = '', n = 0;
    D.play.forEach((k, j) => (D.g.hits[k] || []).forEach((h, i) => {
      const a = (j / D.play.length + i * .31 / D.play.length + .07) * Math.PI * 2, r = h.ok ? R[h.lvl] : 92;
      n++;
      out += `<g transform="translate(${(Math.cos(a) * r).toFixed(1)} ${(Math.sin(a) * r).toFixed(1)}) rotate(${(a * 57.3 + 90).toFixed(0)})" class="${h.ok ? '' : 'wide'}"><g data-kn="${k}-${i}"><path d="M0 0L3.4 -8V-15H-3.4V-8Z"/><path class="grip" d="M-2.6 -15H2.6V-27H-2.6Z"/></g></g>`;
    }));
    knives = n;
    return `<svg class="tgv-target" viewBox="-116 -116 232 232"><circle r="78"/><circle r="50" class="ring"/><circle r="20" class="bull"/><circle r="${[78, 50, 20][lvl]}" class="now"/>${out}</svg><p class="tgv-aim">${AIMS[lvl][0]}, КД ${AIMS[lvl][1]}</p>`;
  }
  function drawArm(a) {                    // локти на столе, руки сходятся в кулаке; наклон — счёт
    const s = $('.tgv-arm');
    if (!s) return;
    const r = a * 24 * Math.PI / 180, x = -Math.sin(r) * 226, y = -Math.cos(r) * 226 + 16;
    const limb = (x1, y1, x2, y2, w1, w2) => { const d = Math.hypot(x2 - x1, y2 - y1), nx = -(y2 - y1) / d, ny = (x2 - x1) / d, p = (px, py, k) => `${(px + nx * k).toFixed(1)} ${(py + ny * k).toFixed(1)}`;
      return `M${p(x1, y1, w1)}L${p(x2, y2, w2)}A${w2} ${w2} 0 0 0 ${p(x2, y2, -w2)}L${p(x1, y1, -w1)}A${w1} ${w1} 0 0 0 ${p(x1, y1, w1)}Z`; };
    [['l', -1], ['r', 1]].forEach(([c, d]) => {
      const p = s.querySelectorAll('path.' + c), ex = d * 236, ey = 34, wx = x + d * 16, wy = y + 14, mx = ex + (wx - ex) * .34, my = ey + (wy - ey) * .34;
      p[0].setAttribute('d', limb(d * 420, 62, ex, ey, 60, 52)); p[1].setAttribute('d', limb(ex, ey, wx, wy, 50, 28)); p[2].setAttribute('d', limb(ex, ey, mx, my, 54, 46));
    });
    s.querySelector('.fist').setAttribute('transform', `translate(${x.toFixed(1)} ${y.toFixed(1)}) rotate(${(-a * 20).toFixed(1)})`);
    s.querySelectorAll('circle').forEach(c => c.classList.toggle('at', +c.dataset.p === Math.round(a)));
  }
  function swing(to) {
    cancelAnimationFrame(arm);
    const from = tilt, t0 = performance.now(), ms = reduced() || from === to ? 0 : 900;
    const tick = t => { const p = ms ? Math.min(1, (t - t0) / ms) : 1, e = 1 + 2.2 * Math.pow(p - 1, 3) + 1.2 * Math.pow(p - 1, 2); tilt = from + (to - from) * e; if (!L) return; drawArm(tilt); if (p < 1) arm = requestAnimationFrame(tick); };
    tick(t0);
  }

  /* ---------- победа ---------- */
  function win() {
    const box = $('.tgv-win'), w = D.res.win, pay = D.res.pay;
    open = 'win'; seats();
    if (calm()) return say({t: (w.length > 1 ? 'Ничья: ' : w.length ? 'Победа: ' : 'Победителя нет') + w.map(nm).join(', ')});
    box.innerHTML = `<div class="tgv-rays" aria-hidden="true"></div><div class="tgv-heads">${w.slice(0, 4).map(k => face(seat(k) || {name: nm(k), src: '', mask: 0})).join('')}</div>
      <b>${w.length ? w.slice(0, 4).map(k => esc(nm(k))).join(', ') : 'Победителя нет'}</b><span>${w.length > 1 ? 'Ничья' : w.length ? 'Победа' : ''}</span>${D.bank ? `<em>${ic('u-coins')} ${w.length && pay[w[0]] ? money(pay[w[0]]) + (w.length > 1 ? ' каждому' : '') : money(D.bank)}</em>` : ''}
      ${reduced() || !D.bank ? '' : `<div class="tgv-rain" aria-hidden="true">${Array.from({length: 34}, (_, i) => `<i style="left:${(i * 137) % 1500 - 750}px;animation-delay:${(i * 71 % 900)}ms;--r:${i * 53 % 360}deg"></i>`).join('')}</div>`}`;
    box.hidden = false;
    sound(D.bank ? 'loot' : 'combat-end');
  }

  /* ---------- что случилось ---------- */
  function say(e) {
    $('.tgv-say').innerHTML = e ? `<span>${e.k ? `<b>${esc(nm(e.k))}:</b> ` : ''}${esc(e.t)}</span>` : '';
  }
  function events(first) {
    const fresh = D.feed.filter(e => e.i > seen && e.s !== 'win'), loud = fresh.filter(e => SND[e.s]).pop();
    seen = Math.max(seen, ...D.feed.map(e => e.i), 0);
    if (D.acc) say({k: D.acc.by, t: 'обвиняет в жульничестве: ' + nm(D.acc.to)});
    else say(D.phase === 'lobby' ? null : fresh.pop() || D.feed.filter(e => e.s !== 'win').pop());
    if (first) return;
    return loud ? SND[loud.s] : '';
  }

  /* ---------- обновление с сервера: true — на экране что-то изменилось ---------- */
  function stop() { timers.forEach(clearTimeout); timers = []; }
  function hide() {
    if (!L) return false;
    stop(); cancelAnimationFrame(arm);
    const el = L; L = null; D = null; sig = ''; els = {}; open = ''; winner = ''; seen = 0; tilt = 0; knives = 0;
    el.classList.add('out');
    setTimeout(() => el.remove(), reduced() ? 0 : 900);
    return true;
  }
  function draw() {
    const box = $('.tgv-mid'), html = mid(), was = knives;
    if (box.dataset.sig !== html) {
      const old = new Set([...box.querySelectorAll('[data-kn]')].map(x => x.dataset.kn));
      box.dataset.sig = html; box.innerHTML = html;
      if (D.game === 'knives' && old.size && was) box.querySelectorAll('[data-kn]').forEach(x => { if (!old.has(x.dataset.kn)) x.classList.add('fly'); });
    }
    if (D.game === 'arm' && D.phase !== 'lobby') { drawArm(tilt); swing(D.g.lean); }
    if (more() && more().paint) more().paint(V, box);
    seats();
  }
  function update(d) {
    if (!d) return hide();
    const s = JSON.stringify(d);
    if (s === sig) return false;
    const first = !L, old = D;
    sig = s; D = d;
    if (first) { build(); requestAnimationFrame(() => { if (L) L.classList.add('in'); }); }
    L.classList.toggle('still', calm());
    L.dataset.game = d.game; L.dataset.phase = d.phase;
    const h = $('.tgv-head').children;
    h[0].textContent = d.phase === 'lobby' ? '' : 'Партия ' + d.party;
    h[1].innerHTML = ic(GAMES[d.game][1]) + ' ' + GAMES[d.game][0];
    h[2].textContent = d.stake ? 'Ставка ' + money(d.stake) : 'На интерес';
    $('.tgv-bank').innerHTML = d.bank && d.phase !== 'lobby' && !has(['arm', 'knives', 'rats', 'chess', 'ante'], d.game) ? coins(Math.min(20, 4 + d.play.length * 2 + Math.floor(d.bank / Math.max(1, d.stake)))) + `<b>${money(d.bank)}</b>` : d.bank && d.phase !== 'lobby' ? `<b>${money(d.bank)}</b>` : '';
    const kind = events(first);
    const show = d.game === 'liar' && d.g && d.g.show ? `${d.party}-${d.round}` : '', wkey = d.phase === 'over' ? `${d.party}-${d.res.win}` : '';
    const fresh = show && show !== L.dataset.show;
    if (!show) L.dataset.show = '';
    if (!wkey || wkey !== winner) { $('.tgv-win').hidden = true; if (open === 'win' || !show) open = show ? 'dice' : ''; }
    if (fresh) {                          // «Не верю», пауза, ладони поднимаются
      stop(); winner = '';
      L.dataset.show = show;
      open = first ? 'dice' : 'doubt';
      if (!first) { say({k: d.g.show.doubt, t: 'не верит'}); sound('hit'); later(() => { open = 'dice'; draw(); sound('dice'); say(d.feed.filter(e => e.s !== 'win').pop()); }, reduced() ? 700 : T.reveal); }
    }
    draw();
    if (kind && !fresh) { const go = () => sound(kind); kind === 'dmg-dagger' ? later(go, T.fly) : go(); }
    if (wkey && wkey !== winner) {
      winner = wkey;
      const wait = d.game === 'liar' && show ? T.show + (first ? 0 : T.reveal) : d.game === 'poker' && d.g.show ? T.show : more() ? more().wait : 1700;
      later(win, first ? T.first : old && old.phase === 'over' ? 300 : wait);
    } else if (!wkey) winner = '';
    return true;
  }
  /* что видят большие игры (static/tavern-tv-more.js) */
  const V = {get D() { return D; }, OUT, has, esc, nm, seat, face, sound, reduced, top: (sum, k) => sum[k] === Math.max(...Object.keys(sum).filter(x => !D.out[x]).map(x => sum[x]))};
  window.TavernTV = {update};
})();
