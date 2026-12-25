/* Аукцион на телевизоре: зал с бархатным занавесом, лот на постаменте в луче света, справа цена и кто её дал, внизу соперники и герои.
   Продажа — удар молотка и печать. Данные — j.auction из /tv/state (turntables/auction.py, tv): только то, что видят все игроки.
   Пока идёт лот, экран сам спрашивает чаще: /auction/<id>/tv. Холст 1920×1080 масштабируется под экран, как у лавки (static/shop-tv.js). */
(function () {
  'use strict';
  const doc = document, W = 1920, H = 1080, FAST = 700;
  const T = {first: 1300, strike: 620, open: 1100};         // мс: тишина первого кадра, замах молотка, между конвертами
  const still = () => matchMedia('(prefers-reduced-motion: reduce)').matches || !!(window.Calm && Calm.on());
  const esc = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
  const tie = s => esc(s).replace(/(\d) (?=\d{3})/g, '$1\u00a0').replace(/(\d) (зм|см|мм|шт)/g, '$1\u00a0$2');
  const ic = n => window.ic ? window.ic(n) : '';
  const sound = kind => { if (window.FX && FX.onSound) FX.onSound(kind); };
  const FACES = (doc.querySelector('link[href*="auction-tv.css"]') || {href: '/static/'}).href.replace(/auction-tv\.css.*/, 'auction-faces.svg');

  let L = null, D = null, sig = '', count = null, said = 0, timers = [], poll = 0, busy = false, shown = 0;
  const $ = s => L.querySelector(s);
  const later = (fn, ms) => { const t = setTimeout(() => { if (L) fn(); }, ms); timers.push(t); return t; };

  /* ---------- зал: занавес, луч, постамент ---------- */
  function room() {
    const fold = (x, w, k) => `<path d="M${x} 0h${w}c${k * 10} 300 ${-k * 14} 620 ${k * 6} 900h${-w}c${-k * 12} -300 ${k * 12} -600 ${-k * 6} -900Z"/>`;
    const side = [0, 62, 124, 186].map((x, i) => fold(x, 40, i % 2 ? 1 : -1)).join('');
    const swag = Array.from({length: 6}, (_, i) => `<path d="M${i * 320} 84q160 128 320 0v-90h-320Z"/>`).join('');
    const fringe = Array.from({length: 6}, (_, i) => `<path d="M${i * 320} 84q160 128 320 0"/>`).join('');
    return `<i class="aut-wall"></i><i class="aut-beam"></i><i class="aut-spot"></i>
      <svg viewBox="0 0 ${W} ${H}" class="aut-art"><g class="fold">${side}</g><g class="fold" transform="matrix(-1 0 0 1 1920 0)">${side}</g>
      <g class="swag">${swag}</g><g class="fringe">${fringe}</g>
      <g class="stand"><path d="M210 640h760l-26 30H236Z"/><path d="M250 670h680v150H250Z"/><path d="M214 820h752v26H214Z"/></g></svg>`;
  }
  const GAVEL = '<svg viewBox="0 0 400 300" class="aut-gavel" aria-hidden="true"><g class="arm"><path d="M120 60h110a10 10 0 0 1 10 10v84a10 10 0 0 1-10 10H120a10 10 0 0 1-10-10V70a10 10 0 0 1 10-10Z"/><path d="M96 74h20v76H96ZM234 74h20v76h-20Z"/><path d="M250 100l138 14v14l-138 0Z"/></g><path class="block" d="M80 214h190v28H80ZM58 242h234v22H58Z"/></svg>';

  function fit() {
    if (!L) return;
    const w = innerWidth, h = innerHeight, k = Math.min(w / W, h / H);
    $('.aut-box').style.transform = `translate(${(w - W * k) / 2}px, ${(h - H * k) / 2}px) scale(${k})`;
  }
  addEventListener('resize', fit);
  function build() {
    L = doc.createElement('section');
    L.className = 'aut' + (still() ? ' still' : '');
    L.setAttribute('aria-label', 'Аукцион');
    L.innerHTML = `<div class="aut-box"><div class="aut-room" aria-hidden="true">${room()}</div><header class="aut-top"></header><div class="aut-stage"></div>
      <p class="aut-line"></p><footer class="aut-crowd"></footer><div class="aut-end"></div></div>`;
    doc.body.appendChild(L);
    fit();
  }

  /* ---------- кусочки ---------- */
  function ava(p, cls) {
    const inner = p.many && p.many.length ? `<b>${ic('u-users')}</b>` : p.src ? `<img src="${esc(p.src)}" alt="">` : p.look ? `<b><svg class="ic" aria-hidden="true"><use href="${FACES}#af-${esc(p.look)}"></use></svg></b>`
      : `<b>${p.n && p.n !== 'Кто-то из отряда' ? esc(p.n.slice(0, 1).toUpperCase()) : ic('u-user')}</b>`;
    return `<span class="aut-ava ${cls || ''} pm-${p.mask}">${inner}</span>`;
  }
  function pic(x) {
    const p = x.pic;
    return !p ? ic(x.icon) : p.i ? `<svg class="ic" aria-hidden="true"><use href="${esc(p.i)}"></use></svg>` : `<img src="${esc(p.f || p.v)}" alt="">`;
  }
  function shrink(el, rows, min) {          // длинное имя становится мельче, а не обрезается
    if (!el) return;
    let s = parseFloat(getComputedStyle(el).fontSize);
    while ((el.scrollHeight > s * 1.16 * rows + 4 || el.scrollWidth > el.clientWidth + 1) && s > min) { s -= 2; el.style.fontSize = s + 'px'; }
  }
  const title = x => esc(x.name) + (x.qty > 1 ? ` ×${x.qty}` : '');

  /* ---------- лот и цена ---------- */
  function stage(was) {
    const box = $('.aut-stage'), x = D.lot;
    if (!x) { catalog(box); return; }
    const same = was && was.lot && was.lot.key === x.key, live = x.status === 'live', sealed = x.mode === 'sealed';
    if (!same || !$('.aut-lot')) {
      box.innerHTML = `<div class="aut-lot${x.magic ? ' magic' : ''}"><div class="aut-pic">${pic(x)}</div></div>
        <div class="aut-plate"><b>${title(x)}</b>${x.sum || x.pitch ? `<small>${tie(x.pitch ? '«' + x.pitch + '»' : x.sum)}</small>` : ''}</div><div class="aut-bid"></div>`;
      shrink($('.aut-plate b'), 2, 30); shrink($('.aut-plate small'), 2, 22);
    }
    const bid = $('.aut-bid'), up = same && was.price !== D.price && live && !still();
    if (sealed && !x.revealed && live) {
      bid.innerHTML = `<p class="aut-cap">Ставки в конвертах</p><p class="aut-price">${tie(D.price_t)}</p><p class="aut-cap">начальная цена</p>
        <ul class="aut-envs">${D.envelopes.map((p, i) => `<li${!was || !was.envelopes || i >= was.envelopes.length || !same ? ' class="new"' : ''}><i>${ic('u-mail')}</i><b>${esc(p.n)}</b></li>`).join('')}</ul>`;
      return;
    }
    if (sealed && x.revealed) { reveal(bid, same && was.lot.revealed); return; }
    const prev = D.bids.slice(live ? -3 : -5, -1).reverse();
    bid.innerHTML = `<p class="aut-cap">${x.status === 'sold' ? 'Продано за' : D.lead ? 'Сейчас дают' : 'Начальная цена'}</p><p class="aut-price${up ? ' up' : ''}">${tie(D.price_t)}</p>
      ${D.lead ? `<div class="aut-lead${up ? ' up' : ''}">${ava(D.lead, 'big')}<b>${esc(D.lead.n)}</b></div>` : `<p class="aut-step">Шаг ${tie(x.step_t)}</p>`}
      <ol class="aut-count"${live ? '' : ' hidden'}><li>Раз</li><li>Два</li><li>Три</li></ol>
      <ul class="aut-prev">${prev.map(b => `<li><span>${esc(b.who.n)}</span><b>${tie(b.t)}</b></li>`).join('')}</ul>`;
    shrink($('.aut-price'), 1, 70); shrink($('.aut-lead > b'), 2, 34);
  }
  function reveal(bid, old) {               // конверты: от меньшей суммы к большей, лучшая — последней
    const n = D.bids.length, all = old || still();
    if (!old) shown = all ? n : 0;
    const draw = () => {
      const rows = D.bids.map((b, i) => `<li class="${i < shown ? 'open' : ''}${i === n - 1 && i < shown ? ' top' : ''}">${ava(b.who)}<span>${esc(b.who.n)}</span><b>${i < shown ? tie(b.t) : ic('u-mail')}</b></li>`).slice(-6).reverse().join('');
      bid.innerHTML = `<p class="aut-cap">Конверты вскрыты</p><ul class="aut-open">${rows}</ul>`;
    };
    draw();
    if (old || all) return;
    for (let i = 0; i < n; i++) later(() => { if (shown > i || !D.lot || !D.lot.revealed) return; shown = i + 1; draw(); sound(i === n - 1 ? 'loot' : 'handout'); }, 500 + i * T.open);
  }
  function catalog(box) {                   // между лотами: что сегодня в зале
    const all = D.catalog || [], left = all.filter(x => x.status !== 'sold'), rows = (left.length ? left : all).slice(0, 8);
    box.innerHTML = rows.length ? `<ul class="aut-cat" data-n="${rows.length > 4 ? 2 : 1}" style="--c:${rows.length > 4 ? Math.ceil(rows.length / 2) : rows.length}">${rows.map(x =>
      `<li${x.magic ? ' class="magic"' : ''}><div class="aut-pic">${pic(x)}</div><b>${title(x)}</b><span>${x.status === 'sold' ? 'Продан' : 'от ' + tie(x.start_t)}</span></li>`).join('')}</ul>` : `<div class="aut-soon">${ic('u-gavel')}</div>`;
    box.querySelectorAll('.aut-cat b').forEach(el => shrink(el, 2, 24));
  }
  function crowd() {
    const lead = D.lead ? D.lead.key : '', many = D.lead && D.lead.many ? D.lead.many.map(f => f.n) : [];
    const one = p => `<li class="${p.key === lead || many.includes(p.n) && p.n ? 'lead' : ''}${p.out ? ' out' : ''}">${ava(p)}<b>${esc(p.n)}</b></li>`;
    $('.aut-crowd').innerHTML = [D.foes, D.heroes || []].filter(a => a.length).map(a => `<ul>${a.map(one).join('')}</ul>`).join('');
    $('.aut-crowd').querySelectorAll('li > b').forEach(el => shrink(el, 2, 18));
  }

  /* ---------- молоток и печать ---------- */
  function ending(play) {
    const x = D.lot, end = $('.aut-end'), sold = x && x.status === 'sold';
    if (!x || x.status !== 'sold' && x.status !== 'passed') { end.innerHTML = ''; return; }
    const stamp = `<div class="aut-stamp${sold ? '' : ' off'}">${sold ? 'Продано!' : 'Не продано'}</div>`;
    if (!play || still()) { end.innerHTML = stamp; if (play) sound(sold ? 'loot' : 'jt-drop'); return; }
    if (!sold) { end.innerHTML = stamp; $('.aut-stamp').classList.add('hit'); sound('jt-drop'); return; }
    end.innerHTML = GAVEL;
    later(() => { sound('hit'); }, T.strike);
    later(() => { end.insertAdjacentHTML('beforeend', '<i class="aut-flash"></i>' + stamp); $('.aut-stamp').classList.add('hit'); sound('loot'); }, T.strike + 160);
  }

  /* ---------- «Раз, два, три» ---------- */
  function tell() {
    if (!L) return;
    const n = count && D.lot && D.lot.status === 'live' ? Math.min(3, Math.floor((performance.now() - count.at) / count.pace) + 1) : 0;
    L.querySelectorAll('.aut-count li').forEach((li, i) => { li.classList.toggle('on', i < n); li.classList.toggle('now', i === n - 1); });
    if (n !== said) { said = n; if (n) sound('stage-tick'); }
  }
  setInterval(tell, 100);

  /* ---------- свой частый опрос, пока идёт лот ---------- */
  function ask() {
    clearTimeout(poll);
    if (!L || !D || !(D.id > 0) || !D.lot || D.lot.status !== 'live') return;          // у показа в лаборатории сервера нет
    poll = setTimeout(() => {
      if (busy || !L || !D) { ask(); return; }
      busy = true;
      fetch(`/auction/${D.id}/tv`, {credentials: 'same-origin', cache: 'no-store'}).then(r => r.ok ? r.json() : Promise.reject(r.status)).then(j => { if (L && j.auction) update(j.auction); })
        .catch(() => { /* общий опрос телевизора догонит */ }).then(() => { busy = false; ask(); });
    }, FAST);
  }

  /* ---------- обновление с сервера: true — на экране что-то изменилось ---------- */
  function hide() {
    if (!L) return false;
    timers.forEach(clearTimeout); clearTimeout(poll);
    timers = []; count = null; said = 0; shown = 0;
    const el = L; L = null; D = null; sig = '';
    el.classList.add('out');
    setTimeout(() => el.remove(), still() ? 0 : 900);
    return true;
  }
  function update(d) {
    if (!d) return hide();
    if (L && D.id === d.id && d.rev < D.rev) return false;          // ответ, который ехал дольше других
    count = d.count ? {at: performance.now() - d.count.ms, pace: d.count.pace} : null;
    const c = d.count; d.count = null;
    const s = JSON.stringify(d); d.count = c;
    if (s === sig) { tell(); return false; }
    if (L && D.id !== d.id) hide();
    const first = !L, was = D;
    sig = s; D = d;
    if (first) { build(); requestAnimationFrame(() => { if (L) L.classList.add('in'); }); }
    L.classList.toggle('still', still());          // «Тихую сессию» могли включить посреди торгов
    $('.aut-top').innerHTML = `<b>${ic('u-gavel')} ${esc(d.title)}</b>${d.lot && d.total ? `<span>Лот ${d.lot.no} из ${d.total}</span>` : ''}`;
    const lot = d.lot, before = was && was.lot, moved = !before !== !lot || lot && before.key !== lot.key;
    if (moved) { timers.forEach(clearTimeout); timers = []; shown = 0; }
    stage(was);
    $('.aut-line').innerHTML = d.paused ? `<b>${esc(d.paused)}</b>` : `${d.host ? `<small>${esc(d.host)}</small>` : ''}<b>${tie(d.line)}</b>`;
    shrink($('.aut-line b'), 1, 26);
    crowd();
    const over = lot && lot.status !== 'live', wasOver = before && lot && before.key === lot.key && before.status === lot.status;
    if (!over || !wasOver) ending(!first && over && !!before && before.key === lot.key && before.status === 'live');
    L.classList.toggle('dim', !!over || !!d.paused);
    if (!first && lot && moved) { sound('handout'); if (!still()) { $('.aut-lot').classList.add('come'); $('.aut-plate').classList.add('come'); } }
    else if (!first && lot && lot.status === 'live' && before && (before.key === lot.key) && (d.bids.length > was.bids.length && !lot.revealed || d.envelopes.length > was.envelopes.length)) sound('coins-count');
    tell();
    ask();
    return true;
  }
  window.AuctionTV = {update};
})();
