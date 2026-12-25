/* Страница стола (templates/torn_table.html): стол, повороты, свои обрывки сбоку и опрос. Сам стол — static/torn-table.js. */
document.addEventListener('DOMContentLoaded', function () {        // после torn.js и torn-table.js: они подключены ниже, в base.html
  'use strict';
  const doc = document, page = doc.getElementById('trm-desk'); if (!page || !window.TornTable) return;
  const $ = q => page.querySelector(q), ACT = page.dataset.act, URL_ = page.dataset.state, gm = !!page.dataset.gm;
  const esc = t => String(t == null ? '' : t).replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
  let s = JSON.parse(doc.getElementById('trm-data').textContent), sig = '', gen = 0, now = {sel: null, set: []};
  const post = (act, body) => { gen++; return Torn.post(ACT, act, body).finally(() => { gen++; }); };
  const say = (t, bad) => { const e = $('[data-say]'); e.textContent = t; e.classList.toggle('bad', !!bad); };
  const T = TornTable.make($('[data-desk]'), s, {live: true, post, say, change, done});
  const word = (n, a, b, c) => { const m = n % 10, h = n % 100; return m === 1 && h !== 11 ? a : m >= 2 && m <= 4 && (h < 12 || h > 14) ? b : c; };

  function change(n) { now = n; if (n.state) s = n.state; draw(); }
  function draw() {
    const on = s.status === 'done', h = $('[data-title]'); if (h.textContent !== s.title) { h.textContent = s.title; doc.title = s.title; }      // Мастер открыл название
    $('[data-meta]').textContent = on ? 'Карта собрана' : 'Найдено: ' + s.found + (s.total ? ' из ' + s.total : '');
    $('[data-turn]').hidden = on; doc.querySelectorAll('[data-spin]').forEach(b => { b.disabled = !now.sel && !now.drag; });
    const notes = on ? s.table.filter(d => d.note) : now.set.filter(d => d.note), one = !on && now.sel && now.set.length === 1 && now.sel.back ? now.sel : null, key = JSON.stringify([on, notes.map(d => d.u), one && one.u, s.bag, s.loot, s.table.length, s.whole && s.whole.url]);
    if (key === sig) return; sig = key;
    const card = (d, from) => `<li><img src="${esc(d.img)}" alt=""><span>${from ? `<b>${esc(from)}</b>` : ''}${d.note ? `<small>${esc(d.note)}</small>` : ''}</span><button type="button" class="btn btn-small" data-lay="${esc(d.u)}">На стол</button></li>`;
    const bag = (s.bag || []).map(d => card(d, d.hero)), loot = (s.loot || []).map(d => card(d, ''));
    $('[data-bag]').innerHTML = (one ? `<button type="button" class="btn btn-ghost trm-back" data-back="${esc(one.u)}">${gm ? 'Забрать к себе' : 'Забрать со стола'}</button>` : '')
      + (notes.length ? `<section class="trm-notes"><h2>На обороте</h2>${notes.map(d => `<p>${esc(d.note)}</p>`).join('')}</section>` : '')
      + (on ? `<p>${gm ? 'Карта лежит в материалах вместе с метками.' : 'Карта теперь у отряда: она лежит в материалах.'}</p>${s.whole.url ? `<a class="btn" href="${esc(s.whole.url)}">К материалам</a>` : ''}`
        : (bag.length ? `<section><h2>В сумке</h2><ul class="trm-bag">${bag.join('')}</ul></section>` : '') + (loot.length ? `<section><h2>В общей добыче</h2><ul class="trm-bag">${loot.join('')}</ul></section>` : '')
          + (!s.table.length && !bag.length && !loot.length ? `<p class="muted">${gm ? 'Отдайте обрывок герою или положите его на стол сами.' : 'Обрывков пока нет.'}</p>` : ''));
  }
  function done(n, play) { draw(); if (play) doc.dispatchEvent(new CustomEvent('torn:done', {detail: n.id})); }
  page.addEventListener('click', e => {
    const b = e.target.closest('[data-spin], [data-lay], [data-back]'); if (!b) return;
    if (b.dataset.spin) return T.spin(+b.dataset.spin);
    b.disabled = true; say('');
    post('give', b.dataset.lay ? {u: b.dataset.lay, to: 'table'} : {u: b.dataset.back, to: gm ? 'gm' : 'back'}).then(j => { if (b.dataset.lay) TornTable.sound('ui-pickup'); if (j.state) T.set(j.state); }, x => { b.disabled = false; say(x.message, true); if (x.state) T.set(x.state); });
  });
  let miss = 0;
  async function poll() {
    if (!doc.hidden && !T.busy()) {
      const g = gen;
      try {
        const n = await Torn.load(URL_ + '?v=' + encodeURIComponent(T.state().v || ''));
        if (miss > 2) say(''); miss = 0;
        if (g === gen && !n.same && !T.busy()) { T.set(n); draw(); }
      } catch (x) { if (x.gone) { location.href = $('.cw-head-acts a').href; return; } if (++miss === 3) say('Нет связи. Когда она вернётся, стол обновится сам.', true); }
    }
    setTimeout(poll, doc.hidden ? 2500 : miss > 2 ? 2000 : 700);
  }
  draw(); setTimeout(poll, 700);
});
