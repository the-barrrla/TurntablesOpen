/* Правка прямо на печатном листе (templates/character_print.html): щелчок по строке открывает окно, turntables/print_edit.py.
   data-pe="вид:что" — окно с сервера; data-brief-edit="ключ" — общее окно карандаша (static/briefs.js), там же «Не печатать»
   для строки с data-pe-skip. После сохранения страница перечитывается: листы складываются заново. */
(function () {
  var me = document.currentScript, URL_ = me.dataset.url, CSRF = me.dataset.csrf, NOTE = 'pe:note', TOP = 'pe:top';
  var dlg, view, what, opener;

  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"]/g, function (c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]; }); }
  function toast(text, bad) {
    var t = document.querySelector('.pe-toast') || document.body.appendChild(document.createElement('div'));
    t.className = 'pe-toast' + (bad ? ' bad' : ''); t.setAttribute('role', 'status'); t.textContent = text;
    (document.querySelector('dialog[open]') || document.body).appendChild(t);
    clearTimeout(toast.t); toast.t = setTimeout(function () { t.remove(); }, bad ? 6000 : 3000);
  }
  window.Toast = {ok: function (m) { toast(m); }, error: function (m) { toast(m, true); }};
  function fail(e) { toast(e && e.said || 'Не получилось. Проверьте связь и попробуйте ещё раз.', true); }
  function again(note) {
    try { sessionStorage.setItem(NOTE, note); sessionStorage.setItem(TOP, window.scrollY); } catch (e) { /* без памяти вкладки — просто перечитаем */ }
    location.reload();
  }
  function send(data, note) {
    return fetch(URL_, {method: 'POST', credentials: 'same-origin', body: new URLSearchParams(Object.assign({csrf_token: CSRF}, data))}).then(function (r) {
      if (r.redirected) throw 0;
      return r.json().catch(function () { return {}; }).then(function (j) { if (!r.ok || !j.ok) throw {said: j.error}; again(j.note || note); });
    });
  }

  function control(f) {
    var id = ' id="pe-' + esc(f.id) + '"';
    if (f.type === 'area') {
      var n = String(f.value).split('\n').reduce(function (s, x) { return s + 1 + Math.floor(x.length / (window.innerWidth < 480 ? 30 : 62)); }, 0);
      return '<textarea' + id + ' maxlength="' + f.limit + '" rows="' + Math.min(12, Math.max(view.fields.length > 2 ? 2 : 4, n)) + '">' + '</textarea>';
    }
    if (f.type === 'number') return '<input' + id + ' type="number" inputmode="numeric" min="0" max="' + f.limit + '">';
    return '<input' + id + ' type="text" autocomplete="off" maxlength="' + f.limit + '"' + (f.list ? ' list="pe-list"' : '') + '>'
      + (f.list ? '<datalist id="pe-list">' + f.list.map(function (x) { return '<option value="' + esc(x) + '">'; }).join('') + '</datalist>' : '');
  }
  function box(f) { return dlg.querySelector('#pe-' + f.id); }
  function build() {
    dlg = document.createElement('dialog');
    dlg.className = 'modal brf-dlg'; dlg.setAttribute('aria-labelledby', 'pe-t');
    document.body.appendChild(dlg);
    dlg.addEventListener('click', function (e) {
      if (e.target.closest('.brf-save')) save();
      else if (e.target.closest('.pe-remove')) remove(e.target.closest('.pe-remove'));
    });
    dlg.addEventListener('keydown', function (e) { if (e.key === 'Enter' && e.target.matches('input')) { e.preventDefault(); save(); } });
    dlg.addEventListener('close', back);
  }
  function back() { if (opener && opener.isConnected) opener.focus({preventScroll: true}); }
  function open(el) {
    what = el.dataset.pe; opener = el;
    fetch(URL_ + '?what=' + encodeURIComponent(what), {credentials: 'same-origin', cache: 'no-store'}).then(function (r) {
      if (!r.ok || r.redirected) throw 0;
      return r.json();
    }).then(function (j) {
      if (!dlg) build();
      view = j;
      dlg.innerHTML = '<h2 id="pe-t">' + esc(j.title) + '</h2>' + (j.where ? '<p class="brf-where muted">' + esc(j.where) + '</p>' : '')
        + (j.text ? '<p class="pe-text">' + esc(j.text) + '</p>' : '')
        + '<div class="pe-fields' + (j.row ? ' row' : '') + '">' + j.fields.map(function (f) {
          return '<div class="pe-f pe-' + f.type + '"><label class="brf-lab" for="pe-' + esc(f.id) + '">' + esc(f.label) + '</label>' + control(f) + '</div>'; }).join('') + '</div>'
        + (j.note ? '<p class="brf-note muted">' + esc(j.note) + '</p>' : '')
        + (j.links || []).map(function (l) { return '<p class="pe-link"><a href="' + esc(l.href) + '">' + esc(l.text) + '</a></p>'; }).join('')
        + '<div class="brf-foot">' + (j.remove ? '<button type="button" class="btn btn-danger pe-remove">' + esc(j.remove) + '</button>' : '')
        + (j.skip ? skipButton(j.skip) : '') + '<span class="brf-gap"></span>'
        + '<button type="button" class="btn btn-ghost" data-close-dialog>' + (j.fields.length ? 'Отмена' : 'Закрыть') + '</button>'
        + (j.fields.length ? '<button type="button" class="btn brf-save">Сохранить</button>' : '') + '</div>';
      j.fields.forEach(function (f) { box(f).value = f.value; f.value = box(f).value; });
      dlg.showModal(); dlg.scrollTop = 0;
      var first = j.fields.filter(function (f) { return f.id === el.dataset.peFocus; })[0] || j.fields[0];
      if (first) { box(first).focus({preventScroll: !el.dataset.peFocus}); if (first.type === 'number') box(first).select(); }
    }).catch(fail);
  }
  function save() {
    var b = dlg.querySelector('.brf-save'), data = {what: what}, any = false;
    view.fields.forEach(function (f) { if (box(f).value !== f.value) { data[f.id] = box(f).value; any = true; } });
    if (!any) { dlg.close(); return; }
    b.disabled = true;
    send(data, what === 'new' ? 'Вещь добавлена' : 'Сохранено').catch(function (e) { b.disabled = false; fail(e); });
  }
  function remove(b) {
    if (!b.dataset.sure) { b.dataset.sure = 1; b.textContent = 'Точно убрать?'; return; }
    b.disabled = true;
    send({what: 'remove:' + what.split(':')[1]}, 'Убрано у героя').catch(function (e) { b.disabled = false; fail(e); });
  }
  function skipButton(id) { return '<button type="button" class="btn btn-ghost pe-skip" data-skip="' + esc(id) + '">Не печатать</button>'; }

  /* окно карандаша у умения: рядом с «Отмена» — «Не печатать» */
  document.addEventListener('brief:open', function (e) {
    var foot = e.detail.dialog.querySelector('.brf-foot'), old = foot.querySelector('.pe-skip'), id = e.detail.opener.dataset.peSkip;
    if (old) old.remove();
    if (id) foot.insertAdjacentHTML('afterbegin', skipButton(id));
  });
  document.addEventListener('brief:saved', function (e) { if (!e.detail.full) again('Сохранено на всём сайте'); });      // полный текст перечитает briefs.js

  document.addEventListener('click', function (e) {
    var t = e.target.closest('[data-close-dialog], .pe-skip, [data-pe-back], a, [data-brief-edit], [data-pe]');
    if (!t) return;
    if (t.matches('[data-close-dialog]')) t.closest('dialog').close();
    else if (t.matches('.pe-skip')) { t.disabled = true; send({what: 'skip:' + t.dataset.skip}, 'Больше не печатается').catch(function (x) { t.disabled = false; fail(x); }); }
    else if (t.matches('[data-pe-back]')) { t.disabled = true; send({what: 'print:' + t.dataset.peBack}, 'Снова печатается').catch(function (x) { t.disabled = false; fail(x); }); }
    else if (t.matches('[data-pe]') && !String(window.getSelection())) open(t);      // выделяют текст мышью — не мешаем
  });
  document.addEventListener('keydown', function (e) {
    if ((e.key === 'Enter' || e.key === ' ') && e.target.matches('.sheet [data-pe], .sheet [data-brief-edit]')) { e.preventDefault(); e.target.click(); }
  });
  /* страницы сложены заново — строки снова доступны с клавиатуры */
  function reach() {
    document.querySelectorAll('.sheet [data-pe], .sheet [data-brief-edit]').forEach(function (el) { el.tabIndex = 0; el.setAttribute('role', 'button'); });
  }
  document.addEventListener('sheet:laid', reach); reach();
  window.addEventListener('load', function () {
    try {
      var note = sessionStorage.getItem(NOTE), top = sessionStorage.getItem(TOP);
      sessionStorage.removeItem(NOTE); sessionStorage.removeItem(TOP);
      if (note) { window.scrollTo({top: +top || 0, behavior: 'instant'}); toast(note); }
    } catch (e) { /* без памяти вкладки */ }
  });
})();
