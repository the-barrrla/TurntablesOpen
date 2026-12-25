/* Разрушаемые предметы у Мастера: окно «Предмет» и кнопки карточек (templates/_breakables.html, _breakables_dialog.html).
   На поле то же окно правит прочность двери или стены: BkbDialog.wall(преграда, отправка) зовёт static/vtt-break.js. */
(function () {
  'use strict';
  var dlg = document.getElementById('bkb-dialog'); if (!dlg) return;
  var CSRF = document.currentScript.dataset.csrf, f = dlg.querySelector('form'), own = dlg.querySelector('.bkb-own'), save = dlg.querySelector('[data-bkb-save]');
  var cur = null, wall = null, icon = '', busy = false;          // cur — правим предмет, wall — преграду поля {w, send}
  var MARK = {'': ['', 'обычный урон'], r: ['½', 'половина'], v: ['×2', 'вдвое'], i: ['0', 'не вредит']}, NEXT = {'': 'r', r: 'v', v: 'i', i: ''};
  function el(n) { return f.elements[n]; }
  function toast(kind, t) { if (t && window.Toast) (window.Toast[kind] || window.Toast.info)(t); }
  function set(n, v) { var x = el(n); x.value = v == null ? '' : v; x.dispatchEvent(new Event('change', {bubbles: true})); }
  function mark(b, v) { b.dataset.v = v; b.lastElementChild.textContent = MARK[v][0]; b.setAttribute('aria-label', b.dataset.n + ': ' + MARK[v][1]); }
  function post(data) {
    if (busy) return Promise.resolve(null);
    busy = true;
    var fd = data instanceof FormData ? data : new FormData();
    if (fd !== data) Object.keys(data).forEach(function (k) { fd.append(k, data[k]); });
    fd.set('csrf_token', CSRF);
    return fetch(dlg.dataset.url, {method: 'POST', body: fd, credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}})
      .then(function (r) { return r.json().catch(function () { return {ok: false, error: 'Не удалось записать. Обновите страницу.'}; }); })
      .catch(function () { return {ok: false, error: 'Нет связи. Попробуйте ещё раз.'}; })
      .then(function (j) { busy = false; toast(j.ok ? 'ok' : 'error', j.ok ? j.text : j.error); if (window.liveNow) window.liveNow(); return j; });
  }
  function book() {          // материал и размер сменили — числа по книге
    var m = el('mat').selectedOptions[0], s = el('size').selectedOptions[0];
    el('ac').value = m.dataset.ac; el('hp').value = s.dataset[f.querySelector('[name=tough]:checked').value === '1' ? 'hi' : 'lo'];
    if (wall) el('build').checked = el('mat').value === 'stone';          // на поле каменное — постройка, у предмета решает Мастер
  }
  own.addEventListener('toggle', function () { save.hidden = !own.open; if (!cur) dlg.querySelector('.bkb-presets').hidden = own.open || !dlg.querySelector('.bkb-pre:not([hidden])'); });          // свои числа — вместо готовых
  var filling = false;
  function fill(p) {
    filling = true;
    set('name', p.name); set('mat', p.mat || 'wood'); set('size', p.size || 'medium');
    f.querySelector('[name=tough][value="' + (p.tough === 0 ? 0 : 1) + '"]').checked = true;
    set('ac', p.ac); set('hp', p.hp_max || p.hp); set('thr', p.thr || ''); set('dc', p.dc || ''); set('left', p.hp);
    icon = p.icon || '';
    f.querySelectorAll('[data-type]').forEach(function (b) {
      var k = b.dataset.type; mark(b, (p.imm || []).indexOf(k) >= 0 ? 'i' : (p.vuln || []).indexOf(k) >= 0 ? 'v' : (p.res || []).indexOf(k) >= 0 ? 'r' : '');
    });
    filling = false;
  }
  function flags(p) {
    ['seen', 'open', 'area'].forEach(function (k) { el(k).checked = !!p[k]; });
    f.querySelector('[name=weak][value="' + (p.weak ? '1' : p.weakno ? 'no' : '') + '"]').checked = true;
    el('build').checked = p.build == null ? !!wall && el('mat').value === 'stone' : !!p.build;
    el('magic').checked = !!p.magic; el('brace').checked = !!p.brace;
  }
  function open(title, btn, opened) {
    dlg.querySelector('[data-bkb-title]').textContent = title; save.textContent = btn; own.open = opened; save.hidden = !opened;
    el('seen').closest('label').hidden = !!(wall && /^(door|secret)$/.test(wall.w.k));          // дверь игроки видят и так
    dlg.querySelector('[data-bkb-brace]').hidden = !(cur ? cur.door : wall && wall.w.hpm && /^(door|secret|window)$/.test(wall.w.k));
    dlg.querySelectorAll('[data-bkb-left]').forEach(function (x) { x.hidden = !(cur || wall && wall.w.hpm); });
    dlg.querySelectorAll('[data-bkb-wall]').forEach(function (b) { b.hidden = !(wall && wall.w.hpm); });
    dlg.querySelectorAll('.bkb-pre').forEach(function (b) { var p = JSON.parse(b.dataset.p); b.hidden = !!(wall && p.wall.indexOf(wall.w.k) < 0); });
    dlg.querySelector('.bkb-presets').hidden = opened || !dlg.querySelector('.bkb-pre:not([hidden])');
    dlg.showModal(); dlg.scrollTop = 0;
  }
  function data(preset) {
    var fd = new FormData();
    ['seen', 'open', 'area'].forEach(function (k) { if (el(k).checked) fd.append(k, '1'); });
    if (preset) { fd.append('preset', preset); return fd; }
    ['name', 'mat', 'size', 'ac', 'hp', 'thr', 'dc'].forEach(function (k) { fd.append(k, el(k).value); });
    fd.append('tough', f.querySelector('[name=tough]:checked').value); fd.append('icon', icon); ['build', 'magic', 'brace'].forEach(function (k) { if (el(k).checked && !el(k).closest('label').hidden) fd.append(k, '1'); });
    if (cur || wall && wall.w.hpm) { fd.append('left', el('left').value); fd.append('weak', f.querySelector('[name=weak]:checked').value); }
    f.querySelectorAll('[data-type]').forEach(function (b) { var k = {r: 'res', v: 'vuln', i: 'imm'}[b.dataset.v]; if (k) fd.append(k, b.dataset.type); });
    return fd;
  }
  function send(fd) {
    if (wall) { fd.append('id', wall.w.id); return wall.send(fd).then(function (j) { if (j && j.ok) dlg.close(); }); }
    fd.append('action', cur ? 'save' : 'add'); if (cur) fd.append('id', cur.id);
    return post(fd).then(function (j) { if (j && j.ok) dlg.close(); });
  }
  function fresh() { cur = wall = null; fill({name: '', mat: 'wood', size: 'medium', ac: 15, hp: 18}); flags({seen: 1}); open('Предмет в сцену', 'Поставить', false); }

  document.addEventListener('click', function (e) {
    var t = e.target, card = t.closest('[data-bkb]'), b;
    if (t.closest('[data-bkb-new]')) return void fresh();
    if (t.closest('[data-bkb-edit]')) { cur = JSON.parse(card.dataset.bkb); wall = null; fill(cur); flags(cur); return void open(cur.name, 'Сохранить', true); }
    if ((b = t.closest('[data-bkb-do]'))) {
      var m = b.closest('details.menu'); if (m) m.open = false;
      return void post({action: b.dataset.bkbDo, id: card ? JSON.parse(card.dataset.bkb).id : ''});
    }
    if (!dlg.contains(t)) return;
    if ((b = t.closest('[data-type]'))) return void mark(b, NEXT[b.dataset.v]);
    if ((b = t.closest('[data-preset]'))) return void send(data(b.dataset.preset));
    if ((b = t.closest('[data-bkb-wall]'))) { var fd = new FormData(); fd.append('action', b.dataset.bkbWall); return void send(fd); }
    if (t.closest('[data-bkb-save]')) {
      send(data(''));
    }
  });
  f.addEventListener('change', function (e) {
    if (!filling && /^(mat|size|tough)$/.test(e.target.name)) book();
    if (e.target.name === 'brace' && +el('dc').value) el('dc').value = Math.max(1, Math.min(40, +el('dc').value + (e.target.checked ? 5 : -5)));          // Сл в поле — уже с укреплением
  });
  f.addEventListener('keydown', function (e) { if (e.key === 'Enter' && e.target.matches('input')) { e.preventDefault(); send(data('')); } });
  document.addEventListener('submit', function (e) {
    var q = e.target.closest('[data-bkb-form]'); if (!q) return;
    e.preventDefault();
    var fd = new FormData(q); fd.append('action', 'hit'); fd.append('id', JSON.parse(q.closest('[data-bkb]').dataset.bkb).id);
    post(fd).then(function (j) { if (j && j.ok) q.reset(); });
  });

  window.BkbDialog = {
    wall: function (w, name, sendWall) {          // w — преграда из состояния поля, w.t — её прочность
      cur = null; wall = {w: w, send: sendWall};
      var t = w.t || {}, mat = t.mat || {window: 'glass', grate: 'metal', wall: 'stone'}[w.k] || 'wood';
      fill({name: t.name || name, icon: t.icon, mat: mat, size: t.size || 'large', ac: w.ac, hp: w.hp, hp_max: w.hpm, thr: t.thr, dc: w.brk, res: t.res, vuln: t.vuln, imm: t.imm});
      if (!w.hpm) book();
      flags(t); open((t.name || name) + ': прочность', 'Сохранить', !!w.hpm);
    }
  };
})();
