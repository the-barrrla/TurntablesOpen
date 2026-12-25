/* «Карта по кускам» на всех страницах сайта: окно найденного обрывка, окно «Карта собрана», кнопки у обрывка в сумке и в добыче
   (templates/_torn.html). Новости приходят опросом: /live → torn (turntables/torn_map.py → live).
   Обрывок открывается сам: не в бою, не поверх важного окна и не посреди набора текста. Закрыли — сервер запомнил, что показан. */
(function () {
  'use strict';
  const doc = document, LY = window.Layers;
  const esc = t => String(t == null ? '' : t).replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
  const toast = (kind, t) => { if (window.Toast) (Toast[kind] || Toast.info || Toast.ok)(t); };
  const mem = {get(k) { try { return localStorage.getItem(k); } catch (e) { return null; } }, set(k) { try { localStorage.setItem(k, '1'); } catch (e) { /* память закрыта */ } }};
  if (LY) { LY.PRIO.torn = 62; LY.NAME.torn = 'обрывок карты'; }

  function post(url, act, body) {
    const fd = new FormData(); fd.set('csrf_token', (window.LIVE || {}).csrf || ''); fd.set('act', act); fd.set('body', JSON.stringify(body || {}));
    return fetch(url, {method: 'POST', body: fd, credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}}).catch(() => { throw Object.assign(new Error('Нет связи'), {offline: true}); })
      .then(r => r.json().catch(() => ({})).then(j => { if (!r.ok || j.ok === false) throw Object.assign(new Error(j.error || 'Не удалось. Обновите страницу.'), {status: r.status, state: j.state}); return j; }));
  }
  const load = url => fetch(url, {credentials: 'same-origin', cache: 'no-store'}).then(r => { if (r.status === 404 || r.redirected) throw Object.assign(new Error('gone'), {gone: true}); if (!r.ok) throw new Error('bad'); return r.json(); });
  window.Torn = {post, load, esc, toast};

  let win = null;
  function open(title, sub, body, acts, cls) {
    if (win) win.close();
    const d = doc.createElement('dialog'); d.className = 'modal trm-win ' + (cls || ''); d.setAttribute('data-layer', 'torn'); d.setAttribute('aria-labelledby', 'trm-win-t');
    d.innerHTML = `<h2 id="trm-win-t">${esc(title)}</h2>${sub ? `<p class="muted">${esc(sub)}</p>` : ''}<div class="trm-win-b"></div><p class="bad" role="alert"></p><div class="trm-win-acts"></div>`;
    d.querySelector('.trm-win-b').append(...body); const row = d.querySelector('.trm-win-acts');
    acts.forEach(a => { const b = doc.createElement(a.url ? 'a' : 'button'); b.className = 'btn' + (a.main ? '' : ' btn-ghost'); b.textContent = a.t; if (a.url) b.href = a.url; else b.type = 'button';
      b.addEventListener('click', () => { if (a.url) return; if (!a.go) return d.close(); b.disabled = true; a.go().then(() => d.close(), e => { b.disabled = false; d.querySelector('.bad').textContent = e.message; }); }); row.append(b); });
    d.addEventListener('close', () => { d.remove(); if (win === d) win = null; if (LY) LY.hide('torn'); });
    d.addEventListener('click', e => { if (e.target === d) d.close(); });
    doc.body.append(d); d.showModal(); win = d; if (LY) LY.show('torn', {el: d}); return d;
  }
  function pic(src, note) {
    const f = doc.createElement('figure'); f.className = 'trm-find'; f.innerHTML = `<img src="${esc(src)}" alt="Обрывок карты">${note ? `<figcaption><b>На обороте</b>${esc(note)}</figcaption>` : ''}`; return [f];
  }
  const refresh = () => { if (window.liveRefreshNow) window.liveRefreshNow(); else location.reload(); };

  /* ---------- кнопки у обрывка ---------- */
  doc.addEventListener('click', e => {
    const b = e.target.closest && e.target.closest('[data-torn]'); if (!b) return; const x = b.dataset;
    const lay = () => post(x.post, 'give', {u: x.u, to: 'table'}).then(() => { location.href = x.url; });
    if (x.torn === 'look') { const near = b.parentNode.querySelector('[data-torn="give"][data-to="table"]'); return open('Обрывок карты', x.title, pic(x.img, x.note), [{t: 'Закрыть', main: !near}].concat(near ? [{t: 'На стол', main: true, go: lay}] : [])); }
    b.disabled = true; const menu = b.closest('details'); if (menu) menu.open = false;
    post(x.post, 'give', {u: x.u, to: x.to, hero: +x.hero || 0}).then(() => { if (window.FX && FX.ui) FX.ui('ui-pickup'); toast('ok', x.to === 'table' ? 'Обрывок на столе' : x.to === 'loot' ? 'Обрывок в общей добыче' : 'Обрывок отдан'); refresh(); }, er => { b.disabled = false; toast('error', er.message); });
  });

  /* ---------- новости ---------- */
  const here = () => { const p = doc.getElementById('trm-desk'); return p ? p.dataset.act : ''; };
  const shut = {};
  doc.addEventListener('live-data', e => {
    const rows = (e.detail && e.detail.torn) || []; if (!rows.length) return;
    const desk = here(), gm = !!(window.LIVE || {}).admin || !!(window.MUSIC && MUSIC.gm);
    for (const r of rows) {
      if (r.done) {
        if (r.act === desk) { mem.set('trm-done:' + r.done); continue; }
        if (mem.get('trm-done:' + r.done)) continue;
        if (gm) { mem.set('trm-done:' + r.done); toast('ok', r.name + ': собрана'); continue; }
        if (win || r.fight || doc.hidden || LY && (LY.dialog() || LY.typing())) continue;
        if (LY && !LY.may('torn')) { LY.wait('torn', 'карта собрана'); continue; }
        mem.set('trm-done:' + r.done);
        load(r.url.replace(/table$/, 'state')).then(s => { if (s.whole && !win) open('Карта собрана', s.title, [TornTable.whole(s.whole, {play: !TornTable.still()})], [{t: 'Закрыть'}, {t: 'К карте', main: true, url: r.url}], 'wide'); }).catch(() => {});
        return;
      }
      if (r.act === desk) { for (const x of r.new || []) if (!shut[x.u]) { shut[x.u] = 1; if (window.FX && FX.onSound) FX.onSound('handout'); post(r.act, 'seen', {u: x.u}).catch(() => {}); } continue; }        // за столом обрывок и так появился рядом
      const n = (r.new || []).find(x => !shut[x.u]); if (!n || win || r.fight || doc.hidden || LY && (LY.dialog() || LY.typing())) continue;
      if (LY && !LY.may('torn')) { LY.wait('torn'); continue; }
      const d = open(n.hero + ': найден обрывок', r.name + '. Найдено: ' + r.found + (r.total ? ' из ' + r.total : ''), pic(n.img, n.note), [{t: 'В сумку'}, {t: 'На стол', main: true, go: () => post(r.act, 'give', {u: n.u, to: 'table'}).then(() => { location.href = r.url; })}]);
      if (window.FX && FX.onSound) FX.onSound('handout');
      d.addEventListener('close', () => { shut[n.u] = 1; setTimeout(() => { delete shut[n.u]; }, 15000); post(r.act, 'seen', {u: n.u}).catch(() => {}); });
      return;
    }
  });
})();
