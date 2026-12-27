/* Форма «Фазы босса» (templates/boss_edit.html): карточки смен, полоса порогов, готовые наборы, окошко сцены.
   Всё уходит одной строкой JSON; разбирает и проверяет turntables/boss_phases.py: clean(). */
(function () {
  'use strict';
  var root = document.getElementById('bph'); if (!root) return;
  var D = JSON.parse(document.getElementById('bph-data').textContent), O = D.opts, boss = D.boss || {phases: [], bar: 'after', scene: 1}, forms = D.forms || {};
  var list = document.getElementById('bph-list'), err = document.getElementById('bph-err'), dirty = false, seq = 0;
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]; }); }
  function ic(n) { return '<svg class="ic" aria-hidden="true"><use href="' + (window.CHAT ? CHAT.icons : '/static/icons.svg') + '#' + n + '"></use></svg>'; }
  function opts(rows, val, first) { return (first == null ? '' : '<option value="">' + esc(first) + '</option>') + rows.map(function (r) { return '<option value="' + esc(r[0]) + '"' + (String(r[0]) === String(val || '') ? ' selected' : '') + '>' + esc(r[1]) + '</option>'; }).join(''); }
  function field(id, label, input, cls) { return '<div class="sgm-f' + (cls ? ' ' + cls : '') + '"><label for="' + id + '">' + label + '</label>' + input + '</div>'; }
  function text(id, k, p, more) { return '<input id="' + id + '" data-k="' + k + '" value="' + esc(p[k]) + '" ' + (/maxlength/.test(more) ? '' : 'maxlength="240" ') + (more || '') + '>'; }
  function looks(p) { return '<option value="">Как было</option>' + O.looks.map(function (g) { return '<optgroup label="' + esc(g.g) + '">' + opts(g.rows, p.look) + '</optgroup>'; }).join(''); }

  /* ---------- картинка и подмога ---------- */
  function picUrl(b) { return '/boss/pic/' + b + '.s.webp'; }
  function picOpts(v) {
    var known = O.pics.some(function (x) { return x.b === v; });
    return opts([['no', 'Силуэт']].concat(O.pics.map(function (x) { return [x.b, x.n]; }), v && v !== 'no' && !known ? [[v, 'Своя картинка']] : []), v, 'Сама: по облику');
  }
  function thumb(li) { var s = li.querySelector('[data-k=pic]'), i = li.querySelector('.bph-pic img'); if (!s) return; i.hidden = !s.value || s.value === 'no'; if (!i.hidden && i.dataset.b !== s.value) { i.dataset.b = s.value; i.src = picUrl(s.value); } }
  function foe(x) {
    var n = 'f' + (++seq);
    return '<div class="bph-foe">' + field(n + 'm', 'Существо', '<input id="' + n + 'm" data-foe data-suggest-src="/bestiary/picker" value="' + esc(x.name) + '" data-ref="' + esc(x.ref || '') + '" data-name="' + esc(x.name) + '" placeholder="Волк">') +
      field(n + 'n', 'Сколько', '<input id="' + n + 'n" data-foe-n inputmode="numeric" maxlength="2" value="' + esc(x.n || 1) + '">') + '<button type="button" class="icon-btn" data-foe-del aria-label="Убрать существо" title="Убрать">' + ic('u-trash') + '</button></div>';
  }

  /* ---------- карточка смены ---------- */
  function card(p) {
    var n = 'p' + (++seq), li = document.createElement('section'), locked = (boss.done || []).indexOf(p.id) >= 0;
    li.className = 'card sgm-form bph-card' + (locked ? ' done' : ''); li.dataset.id = p.id || '';
    var S = 'data-suggest-list="mon-suggest" data-suggest-multi', more = ['form', 'speed', 'res', 'imm', 'vuln', 'cimm', 'traits', 'actions', 'legendary', 'music'].filter(function (k) { return p[k]; }).length;
    li.innerHTML = '<header class="bph-card-h"><h2><span data-num></span></h2>' + (locked ? '<span class="chip">Уже была</span>' :
        '<span class="bph-card-a"><button type="button" class="icon-btn" data-up aria-label="Выше" title="Выше">↑</button><button type="button" class="icon-btn" data-del aria-label="Убрать смену" title="Убрать смену">' + ic('u-trash') + '</button></span>') + '</header>' +
      (locked ? '<p class="muted">' + esc(p.name || 'Смена облика') + '</p>' :
      '<div class="bph-grid when">' +
        field(n + 'w', 'Когда', '<select id="' + n + 'w" data-k="when">' + opts(O.when, p.when) + '</select>') +
        field(n + 'o', 'Кто', text(n + 'o', 'who', p, 'maxlength="60" placeholder="Любой союзник"'), 'bph-who-f') +
        field(n + 'a', '<span data-at-l></span>', text(n + 'a', 'at', p, 'inputmode="numeric" maxlength="4"'), 'bph-at') +
        field(n + 'h', 'Хиты после смены', '<select id="' + n + 'h" data-k="hp">' + opts(O.hp, p.hp) + '</select>') +
        field(n + 'n', 'Сколько хитов', '<input id="' + n + 'n" data-k="hpn" inputmode="numeric" maxlength="4" value="' + (p.hpn || '') + '">', 'bph-hpn') + '</div>' +
      '<div class="sgm-2">' + field(n + 'm', 'Новое имя', text(n + 'm', 'name', p, 'maxlength="60" placeholder="Прежнее"')) + field(n + 's', 'Фраза на телевизоре', text(n + 's', 'say', p, 'maxlength="200" placeholder="Вы сами этого хотели"')) + '</div>' +
      '<div class="bph-grid look">' + field(n + 'l', 'Облик', '<select id="' + n + 'l" data-k="look">' + looks(p) + '</select>') +
        field(n + 'u', 'Свет', '<select id="' + n + 'u" data-k="hue">' + opts(O.hues, p.hue, 'Сам сменится') + '</select>') + field(n + 'e', 'Глаза', '<select id="' + n + 'e" data-k="eye">' + opts(O.eyes, p.eye, 'Как были') + '</select>') +
        field(n + 'p', 'Место', '<select id="' + n + 'p" data-k="place">' + opts(O.places, p.place, 'То же') + '</select>') +
        '<button type="button" class="btn btn-ghost" data-look>' + ic('u-tv') + ' Сцена</button></div>' +
      '<div class="bph-pic">' + field(n + 'g', 'Картинка в сцене', '<select id="' + n + 'g" data-k="pic">' + picOpts(p.pic) + '</select>') + '<img alt="" hidden><button type="button" class="btn btn-ghost" data-up-pic>' + ic('u-image') + ' Загрузить</button><input type="file" accept="image/*" hidden></div>' +
      '<div class="bph-grid ac">' + field(n + 'c', 'КД', text(n + 'c', 'ac', p, 'maxlength="3" placeholder="18 или +2"')) +
        '<label class="check"><input type="checkbox" data-k="conds"' + (p.conds ? ' checked' : '') + '> Снять состояния</label><label class="check"><input type="checkbox" data-k="conc"' + (p.conc ? ' checked' : '') + '> Оборвать концентрацию</label>' +
        '<label class="check"><input type="checkbox" data-k="legend"' + (p.legend ? ' checked' : '') + '> Вернуть легендарные</label></div>' +
      '<div class="bph-adds"><div class="bph-adds-rows">' + (p.adds || []).map(foe).join('') + '</div><button type="button" class="btn btn-ghost" data-foe-add>' + ic('u-plus') + ' Подмога</button></div>' +
      '<details class="bph-more"' + (more ? ' open' : '') + '><summary>Защита, умения, музыка</summary>' +
        '<div class="sgm-2">' + field(n + 'f', 'Взять статблок', '<input id="' + n + 'f" data-form data-suggest-src="/bestiary/picker" value="' + esc(forms[p.form] || '') + '" data-ref="' + esc(p.form || '') + '" placeholder="Прежний">') +
          field(n + 'v', 'Скорость', text(n + 'v', 'speed', p, 'maxlength="120" placeholder="40 фт., летая 60 фт. или +10"')) +
          field(n + 'r', 'Сопротивление', text(n + 'r', 'res', p, 'data-suggest="dmg" ' + S + ' placeholder="Прежнее, «нет» — убрать"')) + field(n + 'i', 'Иммунитет', text(n + 'i', 'imm', p, 'data-suggest="dmg" ' + S + ' placeholder="Прежний, «нет» — убрать"')) +
          field(n + 'y', 'Уязвимость', text(n + 'y', 'vuln', p, 'data-suggest="dmg" ' + S + ' placeholder="Прежняя, «нет» — убрать"')) + field(n + 'x', 'Иммунитет к состояниям', text(n + 'x', 'cimm', p, 'data-suggest="cond" ' + S + ' placeholder="Прежний, «нет» — убрать"')) +
          (O.music.length ? field(n + 'z', 'Музыка', '<select id="' + n + 'z" data-k="music">' + opts(O.music, p.music, 'Не менять') + '</select>') : '') + '</div>' +
        [['traits', 'Особенности'], ['actions', 'Действия'], ['legendary', 'Легендарные действия']].map(function (x) { return field(n + x[0], x[1], '<textarea id="' + n + x[0] + '" data-k="' + x[0] + '" rows="2" maxlength="7500" data-max-rows="40" placeholder="Название: описание. Так же названное заменится, «- Название» — убрать">' + esc(p[x[0]]) + '</textarea>'); }).join('') + '</details>');
    return li;
  }
  function read(li) {
    var p = {id: li.dataset.id};
    li.querySelectorAll('[data-k]').forEach(function (e) { p[e.dataset.k] = e.type === 'checkbox' ? (e.checked ? 1 : 0) : e.value.trim(); });
    p.adds = Array.prototype.map.call(li.querySelectorAll('.bph-foe'), function (r) { var e = r.querySelector('[data-foe]'); return {ref: e.dataset.ref, name: e.value.trim(), n: r.querySelector('[data-foe-n]').value.trim()}; }).filter(function (x) { return x.name; });
    var f = li.querySelector('[data-form]'); if (f) p.form = f.value.trim() ? f.dataset.ref : '';
    return p;
  }
  function done(p) { return (boss.done || []).indexOf(p.id) >= 0; }
  function phases() { return Array.prototype.map.call(list.children, function (li) { var old = (boss.phases || []).find(function (p) { return p.id && p.id === li.dataset.id; }); return li.classList.contains('done') ? old : read(li); }); }
  function all() {
    var out = {phases: phases(), monster: root.dataset.ref, who: D.who.name || (document.getElementById('bph-title') || {}).value || '', first: boss.first || {}};
    root.querySelectorAll('[data-top]').forEach(function (e) { out[e.dataset.top] = e.type === 'checkbox' ? (e.checked ? 1 : 0) : /^(auto|carry|scene|step)$/.test(e.dataset.top) ? +e.value : e.value.trim(); });
    return out;
  }

  /* ---------- вид ---------- */
  var UNIT = {pct: 'Доля, %', hp: 'Хитов', round: 'Раунд', fall: 'Сколько погибло'}, START = {pct: 50, hp: 40, round: 3, fall: 1};
  function show() {
    var max = +root.dataset.hp || 0, now = root.dataset.now === '' ? null : +root.dataset.now, marks = '', last = 101, warn = '';
    Array.prototype.forEach.call(list.children, function (li, i) {
      li.querySelector('[data-num]').textContent = 'Фаза ' + (i + 2); var up = li.querySelector('[data-up]'); if (up) up.disabled = !i || list.children[i - 1].classList.contains('done');
      if (li.classList.contains('done')) return;
      var p = read(li), at = +p.at || 0, pct = p.when === 'pct' ? at : p.when === 'hp' ? (max ? at / max * 100 : null) : p.when === 'zero' ? 0 : null;
      li.querySelector('.bph-at').hidden = !UNIT[p.when]; li.querySelector('[data-at-l]').textContent = UNIT[p.when] || ''; li.querySelector('.bph-hpn').hidden = p.hp !== 'heal' && p.hp !== 'pool';
      li.querySelector('.bph-who-f').hidden = p.when !== 'fall'; li.querySelector('.when').classList.toggle('fall', p.when === 'fall');
      li.querySelector('[data-foe-add]').hidden = li.querySelectorAll('.bph-foe').length >= O.adds; thumb(li);
      if (pct == null) return;
      marks += '<i class="bph-m' + (pct < 12 ? ' l' : pct > 88 ? ' r' : '') + '" style="left:' + Math.min(100, pct) + '%"><b>' + (i + 2) + '</b><small>' + (p.when === 'zero' ? '0' : p.when === 'hp' ? at : max ? Math.max(1, Math.floor(max * at / 100)) : at + ' %') + '</small></i>';
      if (pct >= last && !warn) warn = 'Порог фазы ' + (i + 2) + ' не ниже предыдущего: они сработают друг за другом.';
      var was = now != null && max && now <= max * pct / 100 && now > 0; if (was && !warn) warn = 'Хиты уже ниже порога фазы ' + (i + 2) + ': она сменится от следующего урона.';
      last = p.hp === 'keep' ? pct : 101;
    });
    document.getElementById('bph-strip').innerHTML = '<div class="bph-bar"><span style="width:' + (now != null && max ? Math.max(0, Math.min(100, now / max * 100)) : 100) + '%"></span>' + marks + '</div><p class="bph-note' + (warn ? ' warn' : '') + '">' + esc(warn || (max ? (now != null ? 'Хиты ' + now + ' из ' + max : 'Хитов по книге: ' + max) : 'Максимум хитов станет известен в бою')) + '</p>';
    document.getElementById('bph-step-f').hidden = document.getElementById('bph-bar').value === 'off';
    document.getElementById('bph-add').hidden = list.children.length >= O.max;
    document.getElementById('bph-presets').hidden = Array.prototype.some.call(list.children, function (li) { return li.classList.contains('done'); });
    var att = document.getElementById('bph-attach-l'); if (att) att.hidden = !root.dataset.ref;
  }
  function fill(ps) { list.textContent = ''; ps.forEach(function (p) { list.appendChild(card(p)); }); show(); if (window.prettySelects) prettySelects.scan(list); }
  document.getElementById('bph-presets').innerHTML = O.presets.map(function (p, i) { return '<button type="button" class="bph-preset" data-preset="' + i + '"><b>' + esc(p.name) + '</b><small>' + esc(p.about) + '</small></button>'; }).join('');
  root.querySelectorAll('[data-top]').forEach(function (e) { var v = boss[e.dataset.top]; if (v == null) return; if (e.type === 'checkbox') e.checked = !!v; else e.value = v; });
  fill(boss.phases && boss.phases.length ? boss.phases : [{when: 'pct', at: 50, hp: 'keep', conds: 1}]);

  root.addEventListener('input', function () { dirty = true; show(); });
  root.addEventListener('change', function (e) {
    dirty = true; var f = e.target.closest('[data-form]'); if (f && f.dataset.name !== f.value.trim() && f.value.trim() !== (forms[f.dataset.ref] || '')) f.dataset.ref = '';
    var m = e.target.closest('[data-foe]'), card_ = e.target.closest('.bph-card');
    if (m && m.dataset.name !== m.value.trim()) m.dataset.ref = '';
    if (e.target.dataset.k === 'when' && START[e.target.value]) card_.querySelector('[data-k=at]').value = START[e.target.value];
    if (e.target.type === 'file') { upload(card_, e.target); return; }
    if (e.target.id === 'bph-from') { dirty = false; location.href = e.target.value || location.pathname; return; }
    show();
  });
  root.addEventListener('suggest-pick', function (e) {
    var ref = e.detail && e.detail.ref || '', f = e.target.closest('[data-form], [data-foe]');
    if (f) { f.dataset.ref = ref; f.dataset.name = f.value.trim(); forms[ref] = f.value.trim(); dirty = true; show(); }
    else if (e.target.id === 'bph-mon' && ref) { root.dataset.ref = ref; D.who.name = e.target.value.trim(); root.dataset.hp = e.detail.hp || ''; dirty = true; show(); photos(ref); }
  });
  var mon = document.getElementById('bph-mon'); if (mon) mon.addEventListener('input', function () { root.dataset.ref = ''; root.dataset.hp = ''; D.who.name = mon.value.trim(); show(); });

  root.addEventListener('click', function (e) {
    var b = e.target.closest('button'), li = b && b.closest('.bph-card'); if (!b) return;
    if (b.dataset.preset) { fill(O.presets[+b.dataset.preset].phases); dirty = true; }
    else if (b.id === 'bph-add') { var c = card({when: 'pct', at: 25, hp: 'keep', conds: 1}); list.appendChild(c); if (window.prettySelects) prettySelects.scan(c); show(); dirty = true; c.querySelector('select, input').focus(); }
    else if (b.hasAttribute('data-foe-add')) { var box_ = li.querySelector('.bph-adds-rows'); box_.insertAdjacentHTML('beforeend', foe({name: '', n: 1})); show(); dirty = true; box_.lastElementChild.querySelector('input').focus(); }
    else if (b.hasAttribute('data-foe-del')) { b.closest('.bph-foe').remove(); show(); dirty = true; }
    else if (b.hasAttribute('data-up-pic')) li.querySelector('input[type=file]').click();
    else if (b.hasAttribute('data-del')) { li.remove(); show(); dirty = true; }
    else if (b.hasAttribute('data-up')) { list.insertBefore(li, li.previousElementSibling); show(); dirty = true; b.focus(); }
    else if (b.hasAttribute('data-look')) look(Array.prototype.indexOf.call(list.children, li));
    else if (b.dataset.save) send(b.dataset.save, b);
    else if (b.dataset.kill) sure(b.dataset.sure).then(function (ok) { if (ok) send(b.dataset.kill, b); });
  });

  /* ---------- сохранить ---------- */
  function post(url, fields) {
    var fd = new FormData(); fd.set('csrf_token', root.dataset.csrf); Object.keys(fields).forEach(function (k) { fd.set(k, fields[k]); });
    return fetch(url, {method: 'POST', body: fd, credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}}).then(function (r) { return r.json(); });
  }
  function setPics(li, v) { var s = li.querySelector('[data-k=pic]'); if (!s) return; s.innerHTML = picOpts(v); s.dispatchEvent(new Event('change', {bubbles: true})); if (window.prettySelects) prettySelects.scan(li); }
  function photos(ref) {                                 // выбрали другое существо: в списке картинок — его фото
    fetch(root.dataset.pics + '?ref=' + encodeURIComponent(ref), {credentials: 'same-origin'}).then(function (r) { return r.json(); }).then(function (j) { O.pics = j.pics || []; Array.prototype.forEach.call(list.children, function (li) { var s = li.querySelector('[data-k=pic]'); if (s) setPics(li, s.value); }); }).catch(function () {});
  }
  function upload(li, inp) {
    var b = li.querySelector('[data-up-pic]'); if (!inp.files[0]) return; b.disabled = true; err.textContent = '';
    post(root.dataset.pics, {file: inp.files[0]}).then(function (j) { b.disabled = false; inp.value = ''; if (!j.ok) { err.textContent = j.error || 'Не загрузилось'; return; } dirty = true; setPics(li, j.b); }).catch(function () { b.disabled = false; err.textContent = 'Нет связи с сайтом'; });
  }
  function send(op, b) {
    if (b) b.disabled = true; err.textContent = '';
    post(location.pathname, {op: op || '', boss: JSON.stringify(all())}).then(function (j) {
      if (!j.ok) { err.textContent = j.error || 'Не сохранилось'; if (b) b.disabled = false; return; }
      dirty = false; location.href = j.url; if (j.url.split('#')[0] === location.pathname) location.reload();
    }).catch(function () { err.textContent = 'Нет связи с сайтом'; if (b) b.disabled = false; });
  }
  root.addEventListener('submit', function (e) { e.preventDefault(); send('', e.submitter); });
  window.addEventListener('beforeunload', function (e) { if (dirty) { e.preventDefault(); e.returnValue = ''; } });

  /* ---------- окошко сцены ---------- */
  var dlg = document.getElementById('bph-look'), box = document.getElementById('bph-screen'), view = null, last = null;
  function play() { if (view) view.stop(); view = null; box.textContent = ''; if (last && window.Stage) view = Stage.mount(box, {key: 'p' + Date.now(), kind: 'phase', data: JSON.parse(JSON.stringify(last)), age: 0}); }
  function look(n) {
    post(root.dataset.preview, {n: n, boss: JSON.stringify(all())}).then(function (j) { if (!j.ok) { err.textContent = j.error; return; } last = j.data; dlg.showModal(); play(); }).catch(function () { err.textContent = 'Нет связи с сайтом'; });
  }
  document.getElementById('bph-again').addEventListener('click', play);
  dlg.addEventListener('close', function () { if (view) view.stop(); view = null; });
})();
