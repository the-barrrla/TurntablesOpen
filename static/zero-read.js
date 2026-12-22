/* Нулевая сессия: окно «Подробнее» на странице игрока (templates/zero_player.html, static/zero-player.js).

   Полная запись справочника о классе или расе — та же, что в «Справочнике» (/ref/classes/<id>?frag=1): таблица уровней,
   умения, подклассы, черты и подрасы. Листать — кнопками внизу, клавишами ← → и смахиванием в сторону; соседние записи
   подгружаются заранее. «Выбрать» кладёт класс (расу) в записку, когда выбирать можно. Ссылка на другую запись
   (заклинание в умении, подкласс) открывается здесь же, «‹ Назад» возвращает к классу.

   Окно только читает: на сервер уходят лишь запросы к справочнику, никому не видно, кто что листал.
   Пока записки на столе, у всех одна и та же кнопка «Выбрать» — нажатие у того, кто не выбирает заново, говорит то же,
   что и кнопка «Записка на столе» (o.deny), так что через плечо не понять, кто выбирает.

   ZeroRead.open({kind, items, start, art(it), mode() → 'pick' | 'deny' | 'read', blocked() → {id: почему},
                  current() → id, onPick(id), onDeny()}); ZeroRead.refresh() — состояние страницы поменялось. */
(function () {
  'use strict';
  const root = document.getElementById('zp');
  if (!root) return;
  const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
  const ic = name => (window.ic ? window.ic(name) : '');
  const toast = (text, bad) => { if (window.Toast) (bad ? Toast.error : Toast.ok)(text); };
  const BASE = {class: root.dataset.refClasses, race: root.dataset.refRaces};
  const WORD = {class: {one: 'Класс', taken: 'Этот класс уже занят: его записка на столе.'},
                race: {one: 'Раса', taken: 'Эта раса уже занята: её записка на столе.'}};
  const SEC = {spells: 'Заклинание', classes: 'Класс', races: 'Раса', feats: 'Черта', backgrounds: 'Предыстория', languages: 'Язык',
               options: 'Вариант умения', weapons: 'Оружие', armor: 'Доспех', gear: 'Снаряжение', conditions: 'Состояние', rules: 'Правила',
               glossary: 'Глоссарий'};
  const REF = /^\/ref\/([a-z]+)\/([^?#]+)(#sub-[\w-]+)?$/;
  const cache = new Map();
  let dlg, o = null, idx = 0, nested = null, token = 0, downOut = false;

  function load(url) {
    if (!cache.has(url)) {
      cache.set(url, fetch(url + '?frag=1', {credentials: 'same-origin'}).then(r => {
        if (!r.ok || r.redirected) throw new Error(String(r.status));
        return r.text();
      }).catch(e => { cache.delete(url); throw e; }));
    }
    return cache.get(url);
  }
  const urlOf = it => BASE[o.kind] + '/' + encodeURIComponent(it.id);
  const at = d => o.items[(idx + d + o.items.length) % o.items.length];

  function build() {
    dlg = document.createElement('dialog');
    dlg.className = 'modal modal-lg zd';
    dlg.setAttribute('aria-labelledby', 'zd-title');
    dlg.innerHTML =
      '<header class="zd-head"><span class="zd-art" aria-hidden="true"></span>' +
      '<div class="zd-head-t"><p class="zd-eyebrow"></p><h2 class="zd-title" id="zd-title"></h2><p class="zd-kicker"></p></div>' +
      `<button type="button" class="icon-btn zd-x" data-zd="close" aria-label="Закрыть">${ic('u-close')}</button></header>` +
      '<p class="zd-taken" role="note" hidden></p>' +
      '<div class="zd-body" tabindex="-1"></div>' +
      '<footer class="zd-foot"><div class="zd-nav">' +
      `<button type="button" class="btn btn-ghost zd-step" data-zd="prev">${ic('u-chev-l')}<span></span></button>` +
      `<button type="button" class="btn btn-ghost zd-step" data-zd="next"><span></span>${ic('u-chev-r')}</button>` +
      `<button type="button" class="btn btn-ghost zd-back" data-zd="back" hidden>${ic('u-chev-l')}<span></span></button></div>` +
      '<button type="button" class="btn zd-pick" data-zd="pick"></button></footer>';
    document.body.appendChild(dlg);
    dlg.addEventListener('pointerdown', e => { downOut = e.target === dlg; });   // выделение текста, ушедшее за край, окно не закрывает
    dlg.addEventListener('click', onClick);
    dlg.addEventListener('keydown', onKey);
    dlg.addEventListener('close', () => { nested = null; token++; });
    const body = dlg.querySelector('.zd-body');
    let sx = 0, sy = 0, skip = true;
    body.addEventListener('touchstart', e => {
      const t = e.touches[0];
      skip = e.touches.length > 1 || !!e.target.closest('.table-wrap, input, textarea, select');
      sx = t.clientX; sy = t.clientY;
    }, {passive: true});
    body.addEventListener('touchend', e => {
      if (skip || nested) return;
      const t = e.changedTouches[0], dx = t.clientX - sx, dy = t.clientY - sy;
      if (Math.abs(dx) > 70 && Math.abs(dx) > 2 * Math.abs(dy)) flip(dx < 0 ? 1 : -1);
    }, {passive: true});
  }

  // ---------- шапка, подвал и запись ----------
  function head(rec) {
    const q = s => dlg.querySelector(s), it = o.items[idx];
    const kicker = rec && rec.querySelector('.ref-kicker'), title = rec && rec.querySelector('.ref-title');
    q('.zd-art').hidden = !!nested;
    if (!nested) q('.zd-art').innerHTML = o.art(it);
    q('.zd-eyebrow').textContent = nested ? (SEC[nested.sec] || 'Справочник') : `${WORD[o.kind].one} ${idx + 1} из ${o.items.length}`;
    if (title) q('.zd-title').innerHTML = title.innerHTML;       // разметка справочника: имя и английское название
    else q('.zd-title').textContent = nested ? '' : it.name;
    q('.zd-kicker').textContent = kicker ? kicker.textContent.trim() : (nested ? '' : it.meta || '');
    q('.zd-kicker').hidden = !q('.zd-kicker').textContent;
  }

  function foot() {
    if (!dlg || !o) return;
    const q = s => dlg.querySelector(s), it = o.items[idx], mode = o.mode(), why = (o.blocked() || {})[it.id];
    q('.zd-step[data-zd=prev]').hidden = q('.zd-step[data-zd=next]').hidden = !!nested;
    const prev = at(-1), next = at(1);
    q('.zd-step[data-zd=prev] span').textContent = prev.name;
    q('.zd-step[data-zd=prev]').setAttribute('aria-label', 'Предыдущий: ' + prev.name);
    q('.zd-step[data-zd=next] span').textContent = next.name;
    q('.zd-step[data-zd=next]').setAttribute('aria-label', 'Следующий: ' + next.name);
    const back = q('.zd-back');
    back.hidden = !nested;
    back.querySelector('span').textContent = it.name;
    back.setAttribute('aria-label', 'Назад: ' + it.name);
    const taken = q('.zd-taken');
    taken.hidden = nested || !why || mode === 'read';
    taken.textContent = why === 'занято' ? WORD[o.kind].taken : why ? 'Мастер вернул такую записку: выберите другое.' : '';
    const pick = q('.zd-pick'), mine = it.id === o.current() && mode === 'pick';
    pick.hidden = !!nested;
    pick.className = 'btn zd-pick' + (mode === 'read' ? ' btn-ghost' : '') + (mine ? ' is-mine' : '');
    pick.textContent = mode === 'read' ? 'Закрыть' : mine ? 'Выбрано' : 'Выбрать';
    if (why && mode !== 'read') pick.setAttribute('aria-disabled', 'true'); else pick.removeAttribute('aria-disabled');
  }

  async function show(url, dir, sub) {
    const my = ++token, body = dlg.querySelector('.zd-body');
    body.setAttribute('aria-busy', 'true');
    if (!cache.has(url)) body.innerHTML = '<p class="zd-load muted"><span class="fb-dots"><i></i><i></i><i></i></span> Загрузка…</p>';
    head(null);
    foot();
    let html;
    try { html = await load(url); } catch (e) {
      if (my !== token) return;
      body.removeAttribute('aria-busy');
      body.innerHTML = `<p class="flash flash-error">Не удалось открыть описание. <a href="${esc(url)}" target="_blank" rel="noopener">Открыть в справочнике</a></p>`;
      return;
    }
    if (my !== token) return;
    body.innerHTML = html;
    body.removeAttribute('aria-busy');
    const rec = body.querySelector('.ref-rec');
    body.querySelectorAll('a[href]').forEach(a => {     // ссылки не на запись справочника — в новой вкладке, страница записок остаётся
      const h = a.getAttribute('href');
      if (!h.startsWith('#') && !REF.test(h)) { a.target = '_blank'; a.rel = 'noopener'; }
    });
    head(rec);
    foot();
    if (rec && dir) rec.classList.add(dir > 0 ? 'zd-in-r' : 'zd-in-l');
    body.scrollTop = 0;
    document.dispatchEvent(new CustomEvent('gloss:scan', {detail: body}));
    if (sub) openSub(sub);
    if (!nested) [at(-1), at(1)].forEach(x => load(urlOf(x)).catch(() => {}));      // соседей — заранее: листается без ожидания
  }

  function openSub(id) {
    const d = dlg.querySelector('.zd-body [id="' + id.replace(/"/g, '') + '"]');
    if (!d) return;
    if (d.tagName === 'DETAILS') d.open = true;
    const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches || document.documentElement.classList.contains('fx-reduced');
    d.scrollIntoView({block: 'start', behavior: reduce ? 'auto' : 'smooth'});
  }

  function flip(d) {
    if (!o || nested) return;
    idx = (idx + d + o.items.length) % o.items.length;
    show(urlOf(o.items[idx]), d);
  }

  function pick() {
    const it = o.items[idx], mode = o.mode(), why = (o.blocked() || {})[it.id];
    if (mode === 'read') { dlg.close(); return; }
    if (why) { toast(why === 'занято' ? WORD[o.kind].taken : 'Мастер вернул такую записку: выберите другое.', true); return; }
    if (mode === 'deny') { o.onDeny(); return; }
    if (it.id !== o.current()) o.onPick(it.id);
    dlg.close();
  }

  function onClick(e) {
    if (e.target === dlg) { if (downOut) dlg.close(); return; }       // щелчок по затемнению вокруг окна
    const b = e.target.closest('[data-zd]');
    if (b) {
      const act = b.dataset.zd;
      if (act === 'close') dlg.close();
      else if (act === 'prev') flip(-1);
      else if (act === 'next') flip(1);
      else if (act === 'back') { nested = null; show(urlOf(o.items[idx]), -1); }
      else if (act === 'pick') pick();
      return;
    }
    const a = e.target.closest('.zd-body a[href]');
    if (!a) return;
    const h = a.getAttribute('href');
    if (h.startsWith('#sub-')) { e.preventDefault(); openSub(h.slice(1)); return; }
    const m = REF.exec(h);
    if (!m) return;
    e.preventDefault();
    const sub = m[3] ? m[3].slice(1) : '';
    if (!nested && h.split('#')[0] === urlOf(o.items[idx])) { if (sub) openSub(sub); return; }
    nested = {sec: m[1]};
    show('/ref/' + m[1] + '/' + m[2], 1, sub);
  }

  function onKey(e) {
    if (nested || e.altKey || e.ctrlKey || e.metaKey || (e.key !== 'ArrowLeft' && e.key !== 'ArrowRight')) return;
    if (e.target.closest('.table-wrap, input, textarea, select, summary')) return;
    e.preventDefault();
    flip(e.key === 'ArrowRight' ? 1 : -1);
  }

  window.ZeroRead = {
    open(opts) {
      if (!dlg) build();
      o = opts;
      nested = null;
      idx = Math.max(0, o.items.findIndex(x => x.id === o.start));
      if (!dlg.open) dlg.showModal();
      dlg.querySelector('.zd-body').focus({preventScroll: true});
      show(urlOf(o.items[idx]), 0);
    },
    refresh() { if (dlg && dlg.open) foot(); },
  };
})();
