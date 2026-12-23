/* Лавка на телевизоре: вечерняя витрина. Товары стоят на полках под фонарями, под ними ценники; покупка — вещь вспыхивает
   и внизу появляется, кто что купил. Данные — j.shop из /tv/state (turntables/shop.py, tv): только то, что видят игроки.
   Холст 1920×1080 целиком масштабируется под экран. Рисунок — силуэты, дымка и свет, как у простоя (static/downtime-tv.js). */
(function () {
  'use strict';
  const doc = document, W = 1920, H = 1080;
  const T = {first: 1300, page: 13000, deal: 6500};      // мс: тишина первого кадра, страница полок, показ сделки
  const TOP = 116, FLOOR = 926;                           // полки живут между шапкой и прилавком
  const reduced = () => matchMedia('(prefers-reduced-motion: reduce)').matches;
  const esc = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
  const tie = s => esc(s).replace(/(\d) (зм|см|мм|шт)/g, '$1\u00a0$2').replace(/, (\d+) (фут)/g, ', $1\u00a0$2');
  const ic = n => window.ic ? window.ic(n) : '';
  const sound = kind => { if (window.FX && FX.onSound) FX.onSound(kind); };

  let L = null, D = null, sig = '', known = new Set(), q = [], page = 0, timers = [], turn = 0, showing = false;
  const $ = s => L.querySelector(s);
  const later = (fn, ms) => { const t = setTimeout(fn, ms); timers.push(t); return t; };

  /* ---------- рисунок: стена, балки, фонари, травы, весы на прилавке ---------- */
  function room() {
    const lamp = x => `<g transform="translate(${x} 84)"><g class="sway"><path d="M0 0V34" class="cord"/><path d="M-17 44Q0 22 17 44ZM-14 82H14L18 90H-18Z" class="iron"/><path d="M-14 46H14L12 82H-12Z" class="glass"/><path d="M0 56q9 10 0 21q-9 -11 0 -21Z" class="wick"/><path d="M-14 46L-12 82M14 46L12 82M0 44V50" class="bar"/></g></g>`;
    const herb = (x, h) => `<g transform="translate(${x} 84)" class="herb"><path d="M0 0V${h * .4}"/><path d="M0 ${h * .3}q-24 ${h * .3} -16 ${h * .7}q8 -${h * .2} 12 -${h * .3}q0 ${h * .3} 4 ${h * .4}q6 -${h * .2} 5 -${h * .4}q6 ${h * .1} 12 ${h * .26}q6 -${h * .4} -17 -${h * .66}Z"/></g>`;
    const planks = Array.from({length: 13}, (_, i) => `<path d="M${i * 160} 84V1080"/>`).join('');
    return `<i class="shv-wall"></i><svg viewBox="0 0 ${W} ${H}" class="shv-art"><g class="seam">${planks}</g>
      <g class="beam"><path d="M0 84H1920V100H0Z"/></g>${[30, 1890].map(x => herb(x, 150)).join('')}${herb(84, 104)}${herb(1840, 110)}${[420, 1500].map(lamp).join('')}</svg>
      <i class="shv-glow a"></i><i class="shv-glow b"></i>`;
  }
  function motes() {
    let s = 7;
    const r = () => (s = (s * 16807) % 2147483647) / 2147483647;
    return Array.from({length: 26}, () => `<i style="left:${(r() * 1880).toFixed(0)}px;top:${(180 + r() * 700).toFixed(0)}px;--d:${(9 + r() * 9).toFixed(1)}s;--w:${(1.4 + r() * 8).toFixed(1)}s;--x:${(-40 + r() * 80).toFixed(0)}px"></i>`).join('');
  }

  /* ---------- слой ---------- */
  function fit() {
    if (!L) return;
    const w = innerWidth, h = innerHeight, k = Math.min(w / W, h / H);
    $('.shv-box').style.transform = `translate(${(w - W * k) / 2}px, ${(h - H * k) / 2}px) scale(${k})`;
  }
  addEventListener('resize', fit);
  function build() {
    L = doc.createElement('section');
    L.className = 'shv';
    L.setAttribute('aria-label', 'Лавка');
    L.innerHTML = `<div class="shv-box"><div class="shv-room" aria-hidden="true">${room()}</div><div class="shv-shelves"></div>
      <div class="shv-motes" aria-hidden="true">${reduced() ? '' : motes()}</div>
      <header class="shv-top"><span></span><b></b><span class="shv-pages"></span></header><footer class="shv-desk"></footer></div>`;
    doc.body.appendChild(L);
    fit();
  }

  /* ---------- полки ---------- */
  function plan(n) {                      // мало товара — крупнее
    if (n <= 4) return [1, Math.max(1, n)];
    if (n <= 8) return [2, 4];
    if (n <= 10) return [2, 5];
    return [3, 5];
  }
  const size = () => { const [r, c] = plan(D.goods.length); return r * c; };
  const pages = () => Math.max(1, Math.ceil(D.goods.length / size()));
  function tag(x) {
    if (x.left === 0) return '<span class="shv-tag gone">Продано</span>';
    return x.price ? `<span class="shv-tag">${tie(x.price)}${x.per > 1 ? `<small>за ${x.per} шт.</small>` : ''}</span>` : '<span class="shv-tag ask">цену назовёт торговец</span>';
  }
  // картинка товара (turntables/item_pics.py): своя или значок из набора; нет — прежний значок вида
  function face(x) {
    const p = x.pic;
    return !p ? ic(x.icon) : p.i ? `<svg class="ic" aria-hidden="true"><use href="${p.i}"></use></svg>` : `<img src="${p.v}" alt="">`;
  }
  function shelves(move) {
    const n = D.goods.length, [rows, cols] = plan(n), per = rows * cols;
    page = Math.min(page, pages() - 1);
    const now = D.goods.slice(page * per, page * per + per), box = $('.shv-shelves'), h = Math.floor((FLOOR - TOP) / rows);
    box.dataset.rows = rows;
    box.innerHTML = n ? Array.from({length: Math.ceil(now.length / cols)}, (_, r) => `<div class="shv-shelf" style="--h:${h}px;--c:${cols}">${now.slice(r * cols, r * cols + cols).map((x, i) =>
      `<div class="shv-good${x.left === 0 ? ' out' : ''}${x.magic ? ' magic' : ''}${move ? ' come' : ''}" data-g="${x.id}" style="--i:${r + i}"><div class="shv-stand">${face(x)}${x.left > 0 && x.left <= 99 && x.left !== null ? `<em>${x.left}</em>` : ''}</div>
        <b class="shv-nm">${tie(x.name)}</b>${tag(x)}</div>`).join('')}</div>`).join('') : '<p class="shv-none">Торговец раскладывает товар</p>';
    box.querySelectorAll('.shv-nm').forEach(fitName);
    const p = pages();
    $('.shv-pages').innerHTML = p > 1 ? Array.from({length: p}, (_, i) => `<i${i === page ? ' class="on"' : ''}></i>`).join('') : '';
  }
  function fitName(el) {                  // не больше двух строк: длинное имя становится мельче, а не обрезается
    let s = parseFloat(getComputedStyle(el).fontSize);
    const room = parseFloat(getComputedStyle(el).lineHeight) * 2 + 2;
    while ((el.scrollHeight > room || el.scrollWidth > el.clientWidth + 1) && s > 20) { s -= 2; el.style.fontSize = s + 'px'; }
  }
  function flip() {
    clearTimeout(turn);
    turn = setTimeout(() => { if (!L) return; if (!showing && pages() > 1) { page = (page + 1) % pages(); shelves(true); } flip(); }, T.page);
  }

  /* ---------- прилавок: последняя сделка ---------- */
  function ava(h) {
    const m = 'shv-ava pm-' + h.mask;
    return h.src ? `<span class="${m}"><img src="${esc(h.src)}" alt=""></span>` : `<span class="${m}"><b>${h.n ? esc(h.n.slice(0, 1).toUpperCase()) : ic('u-user')}</b></span>`;
  }
  const what = d => { const a = d.items; return tie(a.length > 3 ? a.slice(0, 3).join(', ') + ' и ещё ' + (a.length - 3) : a.join(', ')); };
  function desk(d, live) {
    const f = $('.shv-desk');
    if (!d) { f.innerHTML = '<p class="shv-hint">Покупайте со своих телефонов: «Отряд», «Зайти»</p>'; return; }
    f.innerHTML = `<div class="shv-deal${live ? ' live' : ''}">${ava(d.who)}<p><small>${esc(d.who.n || 'Кто-то из отряда')}: ${d.kind === 'buy' ? 'покупка' : 'продажа'}</small><b>${what(d)}</b></p>${d.sum ? `<span class="shv-sum">${ic('u-coins')} ${tie(d.sum)}</span>` : ''}</div>`;
  }
  function next() {
    const d = q.shift();
    showing = !!d;
    if (!d) return;
    const i = D.goods.findIndex(x => d.goods.includes(x.id)), at = i < 0 ? page : Math.floor(i / size());
    if (at !== page) { page = at; shelves(true); }
    desk(d, !reduced());
    sound('loot');
    d.goods.forEach(id => { const el = L.querySelector(`[data-g="${id}"]`); if (el) el.classList.add('hit'); });
    later(() => { L.querySelectorAll('.hit').forEach(el => el.classList.remove('hit')); next(); }, T.deal);
  }

  /* ---------- обновление с сервера: true — на экране что-то изменилось ---------- */
  function hide() {
    if (!L) return false;
    timers.forEach(clearTimeout); clearTimeout(turn);
    timers = []; q = []; page = 0; showing = false;
    const el = L; L = null; D = null; sig = ''; known = new Set();
    el.classList.add('out');
    setTimeout(() => el.remove(), reduced() ? 0 : 900);
    return true;
  }
  function update(d) {
    if (!d) return hide();
    const s = JSON.stringify(d);
    if (s === sig) return false;
    if (L && D.id !== d.id) hide();
    const first = !L, goods = D && JSON.stringify(D.goods);
    sig = s; D = d;
    if (first) {
      build();
      d.deals.forEach(x => known.add(x.key));
      requestAnimationFrame(() => { if (L) L.classList.add('in'); });
      flip();
    }
    const t = $('.shv-top').children;
    t[1].innerHTML = ic('u-coins') + ' ' + esc(d.title);
    t[0].textContent = '';
    if (first || goods !== JSON.stringify(d.goods)) shelves(false);
    d.deals.forEach(x => { if (!known.has(x.key)) { known.add(x.key); q.push(x); } });
    if (first || !q.length && !showing) desk(d.deals[d.deals.length - 1], false);      // отменили покупку — её строка уходит
    if (q.length && !showing) { showing = true; later(next, first ? T.first : 60); }
    return true;
  }
  window.ShopTV = {update};
})();
