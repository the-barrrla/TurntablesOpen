/* Карточка справочника: закладка и её папка, «Нашли ошибку? Сообщить Мастеру» (turntables/ref_marks.py).
   Звёздочка открывает меню «Папка закладки»: первое нажатие сразу кладёт карточку в закладки, дальше — выбрать
   свою папку, создать новую или убрать из закладок. Папка видна на самой кнопке.
   Карточки подгружаются в страницу скриптом (static/reference.js), поэтому всё — делегированием от document. */
(function () {
  'use strict';
  function csrf() { var m = document.querySelector('meta[name="csrf-token"]'); var i = document.querySelector('input[name="csrf_token"]');
    return (window.LIVE && window.LIVE.csrf) || (m && m.content) || (i && i.value) || ''; }
  function box(el) { return el.closest('[data-ref-tools]'); }
  function post(url, b, fields) {
    var fd = new FormData(); fd.set('csrf_token', csrf()); fd.set('sec', b.dataset.sec); fd.set('rid', b.dataset.rid);
    Object.keys(fields).forEach(function (k) { fd.set(k, fields[k]); });
    return fetch(url, { method: 'POST', body: fd, credentials: 'same-origin', headers: { 'X-Requested-With': 'fetch' } })
      .then(function (r) { return r.json().then(function (j) { if (!r.ok) throw j; return j; }); });
  }
  function paint(b, on, grp) {
    var s = b.querySelector('[data-ref-star]'), f = b.querySelector('[data-ref-star-f]');
    s.classList.toggle('on', on);
    s.querySelector('.ref-star-ic').textContent = on ? '★' : '☆';
    s.querySelector('[data-ref-star-t]').textContent = on ? 'В закладках' : 'В закладки';
    if (grp != null) {
      b.querySelectorAll('[data-ref-folder]').forEach(function (x) { x.setAttribute('aria-checked', x.dataset.refFolder === grp ? 'true' : 'false'); });
      f.querySelector('[data-ref-star-fn]').textContent = grp;
    }
    f.hidden = !on || !f.querySelector('[data-ref-star-fn]').textContent;
  }
  function closeMenu(b) { var d = b.querySelector('[data-ref-mark]'); if (d) d.open = false; }
  // внизу экрана тесно — меню папок раскрывается вверх (на окне, до static/menu-float.js: тот меряет уже готовое место)
  window.addEventListener('toggle', function (e) {
    var d = e.target;
    if (!d || !d.matches || !d.matches('[data-ref-mark]')) return;
    var p = d.querySelector('.ref-mark-dd');
    p.classList.remove('ref-mark-up');
    if (!d.open) return;
    var r = p.getBoundingClientRect(), sr = d.querySelector('summary').getBoundingClientRect();
    if (r.bottom > innerHeight - 8 && sr.top > innerHeight - sr.bottom) p.classList.add('ref-mark-up');
  }, true);
  function folder(b, name) {          // выбрать папку (и положить в закладки, если ещё не там)
    var list = b.querySelector('[data-ref-folds]');
    if (name && !Array.prototype.some.call(list.querySelectorAll('[data-ref-folder]'), function (x) { return x.dataset.refFolder === name; })) {
      var tpl = list.querySelector('[data-ref-folder]').cloneNode(true);
      tpl.dataset.refFolder = name; tpl.querySelector('span').textContent = name;
      list.appendChild(tpl);
    }
    paint(b, true, name); closeMenu(b);
    post('/ref/mark', b, { star: '1', grp: name }).then(function (j) { paint(b, j.star, j.grp); });
  }

  document.addEventListener('click', function (e) {
    var s = e.target.closest && e.target.closest('[data-ref-star]');
    if (s) {                            // меню открывает сам <details>; первое нажатие ещё и кладёт в закладки
      var b = box(s);
      if (!s.classList.contains('on')) {
        paint(b, true);
        post('/ref/mark', b, { star: '1' }).then(function (j) { paint(b, j.star, j.grp); }).catch(function () { paint(b, false); });
      }
      return;
    }
    var fo = e.target.closest && e.target.closest('[data-ref-folder]');
    if (fo) { folder(box(fo), fo.dataset.refFolder); return; }
    var add = e.target.closest && e.target.closest('[data-ref-fold-add]');
    if (add) {
      var inp = add.parentNode.querySelector('[data-ref-fold-in]');
      add.hidden = true; inp.hidden = false; inp.querySelector('input').focus();
      return;
    }
    var un = e.target.closest && e.target.closest('[data-ref-unstar]');
    if (un) {
      var bu = box(un); paint(bu, false); closeMenu(bu);
      post('/ref/mark', bu, { star: '0' }).then(function (j) { paint(bu, j.star); }).catch(function () { paint(bu, true); });
      return;
    }
    var cp = e.target.closest && e.target.closest('[data-ref-copy]');
    if (cp) { copyLink(cp); return; }
    var o = e.target.closest && e.target.closest('[data-ref-report-open]');
    if (o) {
      var f = box(o).querySelector('[data-ref-report]'), open = f.hidden;
      f.hidden = !open; o.setAttribute('aria-expanded', open ? 'true' : 'false');
      if (open) f.querySelector('textarea').focus();
    }
  });

  /* «Скопировать ссылку»: буфер обмена есть не везде (адрес по http в локальной сети) — тогда старый способ */
  function copyLink(b) {
    var url = b.dataset.url, t = b.querySelector('[data-ref-copy-t]');
    function done(ok) { t.textContent = ok ? '✓ Ссылка скопирована' : url; setTimeout(function () { t.textContent = 'Скопировать ссылку'; }, ok ? 2000 : 8000); }
    function old() {
      var ta = document.createElement('textarea'); ta.value = url; ta.setAttribute('readonly', ''); ta.style.position = 'fixed'; ta.style.opacity = '0';
      document.body.appendChild(ta); ta.select(); var ok = false; try { ok = document.execCommand('copy'); } catch (e) {} ta.remove(); done(ok);
    }
    if (navigator.clipboard && window.isSecureContext) navigator.clipboard.writeText(url).then(function () { done(true); }, old); else old();
  }

  document.addEventListener('submit', function (e) {
    var nf = e.target.closest && e.target.closest('[data-ref-fold-new]');
    if (nf) {
      e.preventDefault();
      var name = nf.querySelector('[data-ref-fold-name]').value.split(/\s+/).filter(Boolean).join(' ').slice(0, 60);
      if (name) folder(box(nf), name);
      nf.querySelector('[data-ref-fold-name]').value = '';
      nf.querySelector('[data-ref-fold-in]').hidden = true; nf.querySelector('[data-ref-fold-add]').hidden = false;
      return;
    }
    var f = e.target.closest && e.target.closest('[data-ref-report]');
    if (!f) return;
    e.preventDefault();
    var st = f.querySelector('[data-ref-report-st]'), t = f.querySelector('textarea');
    st.textContent = 'Отправляю…'; st.classList.remove('bad');
    post('/ref/report', box(f), { text: t.value }).then(function () {
      st.textContent = '✓ Отправлено Мастеру. Ответ придёт уведомлением.'; t.value = '';
    }).catch(function (j) { st.textContent = (j && j.error) || 'Не отправилось. Проверьте связь.'; st.classList.add('bad'); });
  });

})();
