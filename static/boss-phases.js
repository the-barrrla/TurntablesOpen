/* «Фазы босса» у Мастера (turntables/boss_phases.py): карточка «Порог» на любой странице, пока фаза ждёт решения,
   и «Сменить фазу сейчас» в меню строки. Данные — /live → boss, их получает только Мастер. */
(function () {
  'use strict';
  var box = null, list = [], hidden = {}, busy = false, carry = {};
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]; }); }
  function csrf() { return window.LIVE && LIVE.csrf || ''; }
  function act(url, fields) {
    if (busy) return; busy = true;
    var fd = new FormData(); fd.set('csrf_token', csrf()); Object.keys(fields).forEach(function (k) { fd.set(k, fields[k]); });
    fetch(url, {method: 'POST', body: fd, credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}}).then(function (r) { return r.json(); }).then(function (j) {
      busy = false; if (!j.ok) { fail(j.error); return; }
      list = list.filter(function (x) { return x.key !== fields.key; }); draw(); if (window.liveNow) liveNow();
      document.dispatchEvent(new CustomEvent('vtt:poke'));
    }).catch(function () { busy = false; fail('Нет связи с сайтом'); });
  }
  function fail(t) { var e = box && box.querySelector('.boss-err'); if (e) e.textContent = t || 'Не получилось'; else alert(t || 'Не получилось'); }
  function draw() {
    var b = list.find(function (x) { return !hidden[x.key]; });
    if (!b) { if (box) { box.remove(); box = null; } return; }
    var key = JSON.stringify(b) + list.length; if (box && box.dataset.key === key) return;
    var c = carry[b.key] == null ? b.carry : carry[b.key], first = !box;
    if (!box) { box = document.createElement('section'); box.className = 'card boss-card'; box.setAttribute('role', 'region'); box.setAttribute('aria-label', 'Порог фазы'); document.body.appendChild(box); }
    box.dataset.key = key; box.classList.toggle('in', first);
    box.innerHTML = '<header><span class="boss-k">' + esc(b.why ? b.why.charAt(0).toUpperCase() + b.why.slice(1) : 'Порог: ' + b.when) + '</span><button type="button" class="icon-btn" data-b="hide" aria-label="Свернуть" title="Свернуть: останется кнопка в строке врага"><svg class="ic" aria-hidden="true"><use href="' + (window.CHAT ? CHAT.icons : '/static/icons.svg') + '#u-close"></use></svg></button></header>' +
      '<b class="boss-n">' + esc(b.name) + (b.to ? ' <span aria-hidden="true">→</span> ' + esc(b.to) : '') + '</b>' + (b.say ? '<p class="boss-say">«' + esc(b.say) + '»</p>' : '') +
      (b.adds ? '<p class="boss-adds">Вступят в бой: ' + esc(b.adds) + '</p>' : '') +
      (b.over ? '<div class="sgm-f boss-over"><span class="sgm-lab">Лишний урон ' + b.over + '</span><div class="seg" role="group"><button type="button" data-b="burn" aria-pressed="' + !c + '">Сгорает</button><button type="button" data-b="carry" aria-pressed="' + !!c + '">Переходит</button></div></div>' : '') +
      (b.wait ? '<p class="boss-wait">Ещё ' + b.wait + ' урона пришло после порога: дойдёт до новой фазы.</p>' : '') +
      '<div class="boss-acts"><button type="button" class="btn" data-b="go">' + (b.scene ? 'Пустить сцену' : 'Сменить фазу') + '</button>' + (b.scene ? '<button type="button" class="btn btn-ghost" data-b="quiet">Сменить без сцены</button>' : '') +
      '<button type="button" class="btn btn-ghost" data-b="skip">Не менять</button></div><p class="boss-err" role="alert"></p>' + (list.length > 1 ? '<p class="muted small">Ждут решения: ' + list.length + '</p>' : '');
    box._b = b;
  }
  document.addEventListener('click', function (e) {
    var t = e.target.closest('[data-boss-open], [data-boss-next], [data-boss-bar], .boss-card [data-b]'); if (!t) return;
    if (t.dataset.bossOpen) { e.preventDefault(); list.forEach(function (x) { if (String(x.cb) === t.dataset.bossOpen) hidden[x.key] = 0; else hidden[x.key] = 1; }); draw(); return; }
    if (t.dataset.bossNext) { e.preventDefault(); act(t.dataset.url, {cb: t.dataset.bossNext, op: 'next'}); return; }
    if (t.dataset.bossBar) { e.preventDefault(); act(t.dataset.url, {cb: t.dataset.bossBar, op: 'bar', step: t.dataset.step}); return; }
    var b = box._b, k = t.dataset.b, pend = b.key.split('-')[1], c = carry[b.key] == null ? b.carry : carry[b.key];
    if (k === 'hide') { hidden[b.key] = 1; draw(); }
    else if (k === 'burn' || k === 'carry') { carry[b.key] = k === 'carry'; box.querySelectorAll('.seg button').forEach(function (x) { x.setAttribute('aria-pressed', String(x === t)); }); }
    else act(b.url, {cb: b.cb, id: pend, key: b.key, op: k === 'skip' ? 'skip' : 'go', scene: k === 'quiet' ? '0' : '1', carry: c ? '1' : '0'});
  });
  document.addEventListener('live-data', function (e) { var j = e.detail || {}; if (!j.boss) return; list = j.boss; draw(); });
})();
