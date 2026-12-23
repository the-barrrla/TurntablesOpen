/* Карточки ловушек на ширме (только у Мастера): окно правки, скрыть и вернуть, «В сцену», «На поле» — turntables/screen_traps.py,
   templates/_screen_traps.html, _screen_trap_dlg.html.
   «В сцену» заполняет форму «Скрытое в сцене» на «Отряде» (templates/_scene_secrets.html), «На поле» отдаёт ловушку инструменту
   «Тайное» (static/vtt-secret.js, ключ trap:field): остаётся провести по клеткам. Это копия: карточка от неё не зависит. */
(function () {
  var me = document.currentScript, URL_ = me && me.dataset.url; if (!URL_) return;
  var dlg, opener, camp, start;

  function store(k, v) { try { if (v === undefined) { v = sessionStorage.getItem(k); sessionStorage.removeItem(k); return JSON.parse(v); } sessionStorage.setItem(k, JSON.stringify(v)); return true; } catch (e) { return null; } }
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]; }); }
  function fail() { ScreenEdit.say('error', 'Не получилось. Проверьте связь и попробуйте ещё раз.'); }
  function campOf(b) { return (b.closest('[data-scr-camp]') || {dataset: {}}).dataset.scrCamp || ''; }
  function show(html) {
    if (dlg) dlg.remove();
    dlg = ScreenEdit.el(html); document.body.appendChild(dlg);
    dlg.addEventListener('close', function () { if (opener && opener.isConnected) opener.focus(); });
    dlg.showModal(); dlg.scrollTop = 0;
  }

  // ---------- окно карточки ----------
  function snap() { return new URLSearchParams(new FormData(dlg.querySelector('form'))).toString(); }
  function leave() {
    if (snap() === start) { dlg.close(); return; }
    ScreenEdit.sure('Закрыть без сохранения?', 'Закрыть').then(function (ok) { if (ok) dlg.close(); });
  }
  function state() {
    var f = dlg.querySelector('form').elements, none = f.ab.value === 'none';
    dlg.querySelectorAll('[data-trp-save]').forEach(function (x) { x.hidden = none; });
    if (f.level) dlg.querySelectorAll('[data-trp-advice]').forEach(function (x) { x.hidden = x.dataset.trpAdvice !== f.level.value; });
  }
  function save(force) {
    if (snap() === start && dlg.dataset.trpKey !== 'new') { dlg.close(); return; }
    var b = dlg.querySelector('[data-trp-save-btn]'), err = dlg.querySelector('.trp-err'), data = {};
    new FormData(dlg.querySelector('form')).forEach(function (v, k) { data[k] = v; });
    if (camp) data.c = camp; if (force) data.force = '1';
    b.disabled = true; err.hidden = true;
    ScreenEdit.ask(URL_, data).then(function (j) { finish(j, 'Сохранено'); }).catch(function (x) {
      if (x && x.late) return ScreenEdit.sure('Пока вы правили, эту карточку сохранили в другом окне. Заменить её вашей?', 'Заменить').then(function (ok) { if (ok) save(true); });
      if (x && x.error) { err.textContent = x.error; err.hidden = false; err.scrollIntoView({block: 'nearest'}); } else fail();
    }).then(function () { b.disabled = false; });
  }
  function finish(j, text) {
    var key = dlg && dlg.open ? dlg.dataset.trpKey : '';
    if (dlg && dlg.open) dlg.close();
    ScreenEdit.done(j, text, key && key !== 'new' ? '[data-trap-edit="' + key + '"]' : '');
  }
  function open(b) {
    opener = b; camp = campOf(b);
    var q = new URLSearchParams({id: b.dataset.trapEdit, kind: b.dataset.kind || ''}); if (camp) q.set('c', camp);
    fetch(URL_ + '?' + q, {credentials: 'same-origin', cache: 'no-store'}).then(function (r) { if (!r.ok || r.redirected) throw r.status; return r.text(); }).then(function (html) {
      show(html); state(); start = snap();
      dlg.addEventListener('cancel', function (e) { e.preventDefault(); leave(); });
      dlg.addEventListener('change', state);
      dlg.querySelector('form').addEventListener('submit', function (e) { e.preventDefault(); save(); });
      if (dlg.dataset.trpKey === 'new') dlg.querySelector('[name=name]').focus();
    }).catch(fail);
  }
  function act(b) {
    var d = b.dataset, from = campOf(b) || (dlg && dlg.contains(b) ? camp : ''), all = dlg && dlg.contains(b) && dlg.querySelector('[name=all]');
    (d.sure ? ScreenEdit.sure(d.sure, d.sureYes || 'Удалить') : Promise.resolve(true)).then(function (ok) {
      if (!ok) return;
      var data = {act: d.trapAct, id: d.id, c: from, all: d.trapAct === 'hide' && all && all.checked ? '1' : ''};
      if (d.cid !== undefined) data.cid = d.cid;
      ScreenEdit.ask(me.dataset.act, data).then(function (j) { finish(j, {hide: 'Скрыта. Вернуть можно под карточками', show: 'Карточка снова на ширме', drop: 'Удалено'}[d.trapAct] || 'Готово'); }).catch(fail);
    });
  }

  // ---------- «В сцену» ----------
  var filled = null;      // что вписано в форму и ещё не отправлено: живое обновление «Отряда» форму стирает
  function form() { return document.querySelector('#scene-secrets .secret-add'); }
  function put(f, d) {
    Object.keys(d).forEach(function (k) { var i = f.elements[k]; if (i && i.type !== 'checkbox' && i.type !== 'hidden') i.value = d[k] === 0 ? '' : d[k]; });
    f.elements.kind.dispatchEvent(new Event('change', {bubbles: true}));
    f.querySelector('.secret-more').open = !!(+d.depth || d.dmg2 || d.cond || d.how === 'magic');
    f.querySelectorAll('.secret-trap textarea, [name=text]').forEach(function (t) { t.style.minHeight = Math.min(t.scrollHeight + 2, 320) + 'px'; });
  }
  function toScene(d) {
    var f = form(); if (!f) return false;
    f.closest('details').open = true; put(f, d); filled = d;
    var up = f.closest('details').parentElement; while (up) { if (up.tagName === 'DETAILS') up.open = true; up = up.parentElement; }
    f.scrollIntoView({block: 'start', behavior: 'instant'});
    f.elements.title.focus({preventScroll: true});
    ScreenEdit.say('ok', 'Проверьте поля и нажмите «Добавить скрытое»');
    return true;
  }
  document.addEventListener('input', function (e) {
    var f = form(); if (!filled || !f || !f.contains(e.target)) return;
    filled = {}; [].forEach.call(f.elements, function (i) { if (i.name && i.type !== 'checkbox' && i.type !== 'hidden') filled[i.name] = i.value; });
  });
  document.addEventListener('submit', function (e) { if (e.target === form()) filled = null; });
  document.addEventListener('live:refreshed', function () { var f = form(); if (filled && f && !f.elements.title.value) put(f, filled); });
  if (form()) window.addEventListener('load', function () {
    var was = store('trap:scene'), here = /\/campaign\/(\d+)\//.exec(form().getAttribute('action'));      // form.action — это скрытое поле с тем же именем
    if (was && here && +here[1] === was.c) setTimeout(function () { toScene(was.trap); }, 300);      // после того, как страница встала на место
  });
  function go(b) { var box = b.closest('[data-trap-go]'); return box ? JSON.parse(box.dataset.trapGo) : null; }
  function scene(b) {
    var d = JSON.parse(b.dataset.trapScene), g = go(b), panel = b.closest('dialog.gms');
    if (panel && form()) { panel.querySelector('[data-gms-close]').click(); setTimeout(function () { toScene(d); }, 30); return; }
    if (store('trap:scene', {c: g.c, trap: d})) location.href = g.party; else fail();
  }

  // ---------- «На поле» ----------
  function toField(d, f) { if (store('trap:field', {f: f.id, trap: d})) location.href = f.u; else fail(); }
  function field(b) {
    var d = JSON.parse(b.dataset.trapField), g = go(b), now = g.fields.filter(function (f) { return f.id === g.now; })[0] || (g.fields.length === 1 && g.fields[0]);
    if (now) { toField(d, now); return; }
    opener = b;
    show('<dialog class="modal trp-pick" aria-labelledby="trp-p"><h2 id="trp-p">' + (g.fields.length ? 'На какое поле' : 'Полей пока нет') + '</h2>'
      + (g.fields.length ? '<div class="trp-list">' + g.fields.map(function (f, i) { return '<button type="button" class="btn btn-ghost" data-trp-f="' + i + '">' + esc(f.t) + '</button>'; }).join('') + '</div>'
        : '<p>Загрузите картинку поля, и ловушку можно будет поставить на клетки.</p>')
      + '<div class="brf-foot"><span class="brf-gap"></span><button type="button" class="btn btn-ghost" data-trp-close>Отмена</button>' + (g.fields.length ? '' : '<a class="btn" href="' + esc(g.lib) + '">К полям</a>') + '</div></dialog>');
    dlg.addEventListener('click', function (e) { var p = e.target.closest('[data-trp-f]'); if (p) toField(d, g.fields[+p.dataset.trpF]); });
  }

  document.addEventListener('click', function (e) {
    var b = e.target.closest && e.target.closest('[data-trap-edit], [data-trap-act], [data-trap-scene], [data-trap-field], [data-trp-close]'); if (!b) return;
    var d = b.dataset; e.preventDefault();
    if (d.trapEdit) open(b); else if (d.trapAct) act(b); else if (d.trapScene) scene(b); else if (d.trapField) field(b);
    else if (dlg.querySelector('form')) leave(); else dlg.close();
  });
})();
