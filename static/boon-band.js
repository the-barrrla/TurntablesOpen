/* «Воины Валгаллы» (turntables/boon_band.py): окно «Удар отряда», «По одному» в списке боя, «Вывести в бой» и «Отпустить». */
(function () {
  'use strict';
  const doc = document, $ = (s, r) => (r || doc).querySelector(s), $$ = (s, r) => Array.from((r || doc).querySelectorAll(s));
  const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'})[c]);
  const csrf = () => (window.LIVE && LIVE.csrf) || ($('input[name=csrf_token]') || {}).value || '';
  const say = t => { if (window.Toast && Toast.error) Toast.error(t); };
  const fresh = () => { if (window.liveRefreshNow) liveRefreshNow(); if (window.livePoll) livePoll(true); doc.dispatchEvent(new CustomEvent('vtt:poke')); };
  const word = (n, a, b, c) => n % 10 === 1 && n % 100 !== 11 ? a : n % 10 > 1 && n % 10 < 5 && (n % 100 < 12 || n % 100 > 14) ? b : c;
  function send(url, data) {
    const fd = new FormData(); fd.set('csrf_token', csrf()); Object.keys(data).forEach(k => fd.set(k, data[k]));
    return fetch(url, {method: 'POST', body: fd, credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}})
      .then(r => r.json().catch(() => ({ok: false, error: 'Сервер не ответил. Обновите страницу.'})), () => ({ok: false, error: 'Нет связи с сервером.'}));
  }

  /* ---------- окно удара ---------- */
  let aim = '', how = 'site', wild = false;          // помним до следующего удара: цель, чьи кости, «Безрассудно»
  function strike(url) {
    fetch(url, {credentials: 'same-origin'}).then(r => r.json()).catch(() => ({ok: false, error: 'Нет связи с сервером.'})).then(D => {
      if (!D.ok) { say(D.error || 'Не получилось.'); return; }
      if ($('.bb-dlg')) return;
      const d = doc.createElement('dialog'); d.className = 'modal bb-dlg'; d.setAttribute('aria-labelledby', 'bb-t'); doc.body.appendChild(d);
      d.addEventListener('close', () => d.remove());
      d.addEventListener('click', e => { if (e.target.closest('[data-x]')) d.close(); });
      ask(d, D, url); d.showModal();
    });
  }
  function ask(d, D, url) {
    if (!D.targets.some(t => t.key === aim)) aim = (D.targets.filter(t => t.foe)[0] || {}).key || '';
    d.innerHTML = `<form autocomplete="off"><div><h2 id="bb-t">Удар отряда</h2><span class="muted">${esc(D.name)}</span></div>
      <div class="bb-dlg-b">
        <div><span class="bb-lab">Цель</span><div class="bb-foes" role="radiogroup" aria-label="Цель">${D.targets.map(t => `<label class="check"><input type="radio" name="target" value="${esc(t.key)}"${t.key === aim ? ' checked' : ''}>
          <span>${esc(t.name)}${t.near == null ? '' : `<small>рядом ${t.near} из ${D.ready}</small>`}</span></label>`).join('')}</div></div>
        <div class="bb-how">
          <div><label class="bb-lab" for="bb-n">Сколько бьют, из ${D.ready}</label><div class="bb-n"><button type="button" class="btn btn-ghost" data-d="-1" aria-label="Меньше">−</button><input id="bb-n" name="n" type="number" min="1" max="${D.ready}" inputmode="numeric" required><button type="button" class="btn btn-ghost" data-d="1" aria-label="Больше">+</button></div></div>
          <div><span class="bb-lab">Кости</span><div class="seg radio-seg" role="radiogroup" aria-label="Кости"><label><input type="radio" name="mode" value="site"${how === 'site' ? ' checked' : ''}><span>Бросит сайт</span></label><label><input type="radio" name="mode" value="hand"${how === 'hand' ? ' checked' : ''}><span>Свои</span></label></div></div>
        </div>
        <div class="bb-how" data-hand><div><label class="bb-lab" for="bb-h">Попали</label><input id="bb-h" name="hits" type="number" min="0" max="${D.ready}" inputmode="numeric"></div><div><label class="bb-lab" for="bb-d">Урон всех вместе</label><input id="bb-d" name="dmg" type="number" min="0" max="999" inputmode="numeric"></div></div>
        <div class="bb-how"><label class="check"><input type="checkbox" name="reckless"${wild ? ' checked' : ''}><span>Безрассудно<small class="muted"> преимущество им и тем, кто бьёт их</small></span></label><p class="muted">${esc(D.say)}</p></div>
        <p class="bb-err" role="alert">${D.ready ? '' : 'В этот ход все уже били.'}</p></div>
      <div class="bb-foot"><button type="button" class="btn btn-ghost" data-x>Закрыть</button><button class="btn"${D.ready ? '' : ' disabled'}>Ударить</button></div></form>`;
    const f = $('form', d), n = f.elements.n, val = k => (f.querySelector(`[name="${k}"]:checked`) || {}).value;
    const near = () => { const t = D.targets.filter(x => x.key === val('target'))[0]; return t && t.near ? t.near : D.ready; };
    function sync() { const hand = val('mode') === 'hand'; $('[data-hand]', f).hidden = !hand; f.elements.hits.required = f.elements.dmg.required = hand; }
    n.value = near(); sync();
    f.addEventListener('click', e => { const b = e.target.closest('[data-d]'); if (b) n.value = Math.max(1, Math.min(D.ready, (+n.value || 0) + +b.dataset.d)); });
    f.addEventListener('change', e => { if (e.target.name === 'target') n.value = near(); sync(); });
    f.addEventListener('submit', e => {
      e.preventDefault(); const go = $('.bb-foot .btn:last-child', f), err = $('.bb-err', f); aim = val('target') || ''; how = val('mode'); wild = f.elements.reckless.checked;
      if (!aim) { err.textContent = 'Выберите цель.'; return; }
      go.disabled = true; err.textContent = '';
      send(url, {target: aim, n: n.value, mode: how, hits: f.elements.hits.value, dmg: f.elements.dmg.value || 0, reckless: wild ? 1 : 0}).then(j => {
        if (!j.ok) { go.disabled = false; err.textContent = j.error || 'Не получилось.'; return; }
        done(d, D, url, j); fresh();
      });
    });
  }
  function done(d, D, url, j) {
    const more = j.ready > 0;
    d.innerHTML = `<div><h2 id="bb-t">${esc(j.target)}</h2><span class="muted">${esc(D.name)}</span></div><div class="bb-dlg-b"><div class="bb-res" role="status">
      ${j.rolls.length ? `<ul class="bb-rolls">${j.rolls.map((r, i) => `<li class="${r.crit ? 'hit crit' : r.hit ? 'hit' : ''}" style="--i:${i}"><b>${r.sum}</b><span>${r.crit ? 'крит, ' + r.dmg : r.hit ? 'урон ' + r.dmg : 'мимо'}</span></li>`).join('')}</ul>` : ''}
      <p class="bb-sum" style="--n:${j.rolls.length}">${j.hits ? 'Урон ' + j.sum : 'Мимо'}<small>попали ${j.hits} из ${j.went}${j.sum !== j.raw && j.hits ? `, до защит цели ${j.raw}` : ''}${j.down ? '. Цель повержена' : ''}</small></p></div></div>
      <div class="bb-foot"><button type="button" class="btn btn-ghost" data-x>Закрыть</button>${more ? `<button type="button" class="btn${D.turn ? ' btn-ghost' : ''}" data-again>Ещё ${j.ready} ${word(j.ready, 'удар', 'удара', 'ударов')}</button>` : ''}${D.turn ? `<button type="button" class="btn" data-end>Закончить ход</button>` : ''}</div>`;
    const again = $('[data-again]', d), end = $('[data-end]', d);
    if (again) again.onclick = () => { fetch(url, {credentials: 'same-origin'}).then(r => r.json()).then(N => { if (N.ok) ask(d, N, url); else { say(N.error); d.close(); } }, () => say('Нет связи с сервером.')); };
    if (end) end.onclick = () => { end.disabled = true; const fd = new FormData(); fd.set('csrf_token', csrf()); fd.set('cb', D.cb); fetch(D.end, {method: 'POST', body: fd, credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}}).then(() => { d.close(); fresh(); }, () => { end.disabled = false; say('Нет связи с сервером.'); }); };
    (end || again || $('[data-x]', d)).focus({preventScroll: true});
  }

  /* ---------- «По одному»: раскрыт ли отряд, помнит страница, а не разметка, которую меняет обновление ---------- */
  const wide = new Set();
  function rows() {
    $$('[data-bb-more]').forEach(b => { const on = wide.has(b.dataset.bbMore); b.setAttribute('aria-expanded', on); b.textContent = on ? 'Свернуть' : 'По одному'; });
    $$('tr.bb-one').forEach(r => { r.hidden = !wide.has(r.dataset.bb); });
  }
  doc.addEventListener('live:refreshed', rows);

  doc.addEventListener('click', e => {
    const s = e.target.closest('[data-band-strike]'), m = e.target.closest('[data-bb-more]'), a = e.target.closest('[data-bb-act]');
    if (s) { e.preventDefault(); strike(s.dataset.bandStrike); }
    else if (m) { const id = m.dataset.bbMore; if (!wide.delete(id)) wide.add(id); rows(); }
    else if (a) {
      const leave = a.dataset.bbAct === 'leave', go = () => { a.disabled = true; send(a.dataset.url, {act: a.dataset.bbAct}).then(j => { a.disabled = false; if (!j.ok) say(j.error || 'Не получилось.'); else fresh(); }); };
      if (!leave) go(); else (window.sure ? window.sure('Отпустить воинов? Они исчезнут.', 'Отпустить') : Promise.resolve(confirm('Отпустить воинов?'))).then(ok => { if (ok) go(); });
    }
  });
})();
