/* Фото к статьям справочника и вики (turntables/media.py, templates/_media.html, static/media.css):
   альбом — стрелки, миниатюры, «1/x», смахивание; главное фото — во весь экран; у Мастера — окно «Фото».
   Карточки справочника подгружаются скриптом (static/reference.js), поэтому всё — делегированием от document. */
(function () {
  'use strict';
  var swipedAt = 0;

  function csrf() {
    var m = document.querySelector('meta[name="csrf-token"]'), i = document.querySelector('input[name="csrf_token"]');
    return (window.LIVE && window.LIVE.csrf) || (m && m.content) || (i && i.value) || '';
  }
  function ic(name, alt) { return window.ic ? window.ic(name) : alt; }
  function reduce() { return window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches; }
  function boxOf(el) { return el && el.closest('[data-md]'); }
  function cur(box) { var s = box.querySelector('.md-slide.on'); return s ? +s.dataset.mdI : 0; }

  /* ---------- альбом ---------- */
  function show(box, i) {
    var slides = box.querySelectorAll('.md-slide'), n = slides.length;
    if (!n) return;
    i = ((i % n) + n) % n;
    slides.forEach(function (s, k) { s.classList.toggle('on', k === i); s.hidden = k !== i; });
    box.querySelectorAll('.md-th').forEach(function (t, k) {
      t.classList.toggle('on', k === i);
      if (k === i) { t.setAttribute('aria-current', 'true'); centerThumb(t); } else t.removeAttribute('aria-current');
    });
    var c = box.querySelector('[data-md-count] b'); if (c) c.textContent = i + 1;
    var cap = box.querySelector('[data-md-capline]'), txt = slides[i].dataset.mdCap || '';
    if (cap) { cap.textContent = txt; cap.hidden = !txt; }
  }
  function centerThumb(t) {
    var s = t.parentNode, left = t.offsetLeft - (s.clientWidth - t.offsetWidth) / 2;
    if (s.scrollTo) s.scrollTo({left: Math.max(0, left), behavior: reduce() ? 'auto' : 'smooth'}); else s.scrollLeft = left;
  }

  /* смахивание по главному фото и по фото во весь экран */
  var sw = null;
  document.addEventListener('pointerdown', function (e) {
    var m = e.target.closest && e.target.closest('.md-main, .md-lb-fig');
    sw = m ? {el: m, x: e.clientX, y: e.clientY} : null;
  });
  document.addEventListener('pointerup', function (e) {
    if (!sw) return;
    var dx = e.clientX - sw.x, dy = e.clientY - sw.y, el = sw.el; sw = null;
    if (Math.abs(dx) < 40 || Math.abs(dx) < Math.abs(dy) * 1.5) return;
    swipedAt = Date.now();
    if (el.classList.contains('md-lb-fig')) lbGo(dx < 0 ? 1 : -1);
    else { var b = boxOf(el); show(b, cur(b) + (dx < 0 ? 1 : -1)); }
  });

  /* ---------- во весь экран ---------- */
  var lb = null;
  function lightbox(box, i) {
    if (!lb) {
      lb = document.createElement('dialog');
      lb.className = 'md-lb';
      lb.setAttribute('aria-label', 'Фото во весь экран');
      lb.innerHTML = '<figure class="md-lb-fig"><img alt="" draggable="false"><figcaption></figcaption></figure>' +
        '<button type="button" class="md-lb-x" data-lb-close aria-label="Закрыть">×</button>' +
        '<button type="button" class="md-lb-nav md-lb-prev" data-lb-step="-1" aria-label="Предыдущее фото">' + ic('u-chev-l', '‹') + '</button>' +
        '<button type="button" class="md-lb-nav md-lb-next" data-lb-step="1" aria-label="Следующее фото">' + ic('u-chev-r', '›') + '</button>' +
        '<span class="md-lb-count" aria-live="polite"></span>';
      document.body.appendChild(lb);
      lb.addEventListener('click', function (e) {
        if (Date.now() - swipedAt < 400) return;
        var st = e.target.closest('[data-lb-step]');
        if (st) { lbGo(+st.dataset.lbStep); return; }
        if (e.target === lb || e.target.closest('[data-lb-close]') || e.target.classList.contains('md-lb-fig')) lb.close();
      });
      lb.addEventListener('keydown', function (e) {
        if (e.key === 'ArrowLeft') { e.preventDefault(); lbGo(-1); } else if (e.key === 'ArrowRight') { e.preventDefault(); lbGo(1); }
      });
    }
    lb._box = box; lb._i = i; lbPaint(); lb.showModal();
  }
  function lbGo(d) {
    if (!lb || !lb.open) return;
    var n = lb._box.querySelectorAll('.md-slide').length;
    lb._i = ((lb._i + d) % n + n) % n; lbPaint(); show(lb._box, lb._i);
  }
  function lbPaint() {
    var s = lb._box.querySelectorAll('.md-slide'), sl = s[lb._i], n = s.length, img = lb.querySelector('img'), fc = lb.querySelector('figcaption');
    img.src = sl.dataset.mdFull; img.alt = sl.dataset.mdCap || '';
    fc.textContent = sl.dataset.mdCap || ''; fc.hidden = !sl.dataset.mdCap;
    lb.querySelector('.md-lb-count').textContent = n > 1 ? (lb._i + 1) + ' / ' + n : '';
    lb.querySelectorAll('.md-lb-nav').forEach(function (b) { b.hidden = n < 2; });
  }

  /* ---------- нажатия ---------- */
  document.addEventListener('click', function (e) {
    var t = e.target; if (!t.closest) return;
    var st = t.closest('[data-md-step]');
    if (st) { var b = boxOf(st); show(b, cur(b) + (+st.dataset.mdStep)); return; }
    var th = t.closest('.md-th');
    if (th) { show(boxOf(th), +th.dataset.mdI); return; }
    var sl = t.closest('.md-slide');
    if (sl) { if (Date.now() - swipedAt > 400) lightbox(boxOf(sl), +sl.dataset.mdI); return; }
    var op = t.closest('[data-md-open]');
    if (op) {
      var box = Array.prototype.filter.call(document.querySelectorAll('[data-md]'), function (x) { return x.dataset.mdTarget === op.dataset.mdOpen; })[0];
      var d = box && box.querySelector('.md-dlg');
      var menu = op.closest('details[open]'); if (menu) menu.removeAttribute('open');
      if (d) { d.showModal(); var s0 = box.querySelector('[data-md-st]'); if (s0) s0.hidden = true; }
      return;
    }
    var cl = t.closest('[data-md-close]');
    if (cl) { cl.closest('dialog').close(); return; }
    var act = t.closest('[data-md-act]');
    if (act) act_(act);
  });
  document.addEventListener('keydown', function (e) {
    if (e.key !== 'ArrowLeft' && e.key !== 'ArrowRight') return;
    var g = e.target.closest && e.target.closest('.md-main, .md-album');
    if (!g) return;
    e.preventDefault();
    var b = boxOf(g); show(b, cur(b) + (e.key === 'ArrowLeft' ? -1 : 1));
    var on = b.querySelector('.md-th.on'); if (on && g.classList.contains('md-album')) on.focus();
  });

  /* ---------- окно «Фото» (Мастер) ---------- */
  function post(url, box, fields, files) {
    var fd = new FormData();
    fd.set('csrf_token', csrf()); fd.set('target', box.dataset.mdTarget);
    Object.keys(fields).forEach(function (k) { fd.set(k, fields[k]); });
    (files || []).forEach(function (f) { fd.append('file', f); });
    var st = box.querySelector('[data-md-st]');
    st.hidden = false; st.classList.remove('bad'); st.textContent = files ? 'Загружаю…' : 'Сохраняю…';
    box.classList.add('md-busy');
    return fetch(url, {method: 'POST', body: fd, credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}})
      .then(function (r) { return r.json().then(function (j) { apply(box, j); if (!r.ok || !j.ok) throw j; return j; }); })
      .then(function (j) { st.textContent = j.st || 'Готово.'; })
      .catch(function (j) { st.textContent = (j && (j.error || j.st)) || 'Не получилось. Проверьте связь.'; st.classList.add('bad'); })
      .then(function () { box.classList.remove('md-busy'); });
  }
  function apply(box, j) {
    if (!j || j.gallery == null) return;
    var keep = cur(box);
    box.querySelector('[data-md-gallery]').innerHTML = j.gallery;
    box.querySelector('[data-md-list]').innerHTML = j.manage;
    box.classList.toggle('is-empty', !j.n);
    if (j.n) show(box, Math.min(keep, j.n - 1));
  }
  function act_(b) {
    var box = boxOf(b), row = b.closest('[data-md-id]');
    if (!box || !row) return;
    if (b.dataset.mdAct === 'delete' && !window.confirm('Удалить это фото? Вернуть его будет нельзя.')) return;
    post('/media/' + row.dataset.mdId, box, {action: b.dataset.mdAct});
  }
  document.addEventListener('change', function (e) {
    var t = e.target; if (!t.closest) return;
    var f = t.closest('[data-md-file]');
    if (f) {
      var bx = boxOf(f), fromAdd = !!f.closest('[data-md-add]');
      if (f.files.length) {
        var go = post('/media/upload', bx, {}, Array.prototype.slice.call(f.files));
        // из рамки «+» на месте фото: после загрузки — окно «Фото», где подписать и скрыть от игроков
        if (fromAdd) go.then(function () { var d = bx.querySelector('.md-dlg'); if (d && !d.open) d.showModal(); });
      }
      f.value = ''; return;
    }
    var c = t.closest('[data-md-caption]');
    if (c) post('/media/' + c.closest('[data-md-id]').dataset.mdId, boxOf(c), {action: 'caption', caption: c.value});
  });
  var DROP = '[data-md-drop], [data-md-add]';
  document.addEventListener('dragenter', function (e) { var d = e.target.closest && e.target.closest(DROP); if (d) d.classList.add('over'); });
  document.addEventListener('dragleave', function (e) { var d = e.target.closest && e.target.closest(DROP); if (d && !d.contains(e.relatedTarget)) d.classList.remove('over'); });
  document.addEventListener('drop', function (e) { var d = e.target.closest && e.target.closest(DROP); if (d) d.classList.remove('over'); });
})();
