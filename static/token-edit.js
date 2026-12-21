/* Окно «Фишка»: кадр круглой фишки для поля — подвинуть, увеличить, уменьшить (turntables/tokens.py).
   Кнопка: <button data-token-edit data-src="исходник" data-fallback="портрет" data-crop="x,y,s фишки" data-pcrop="x,y,s портрета"
             data-url="/token/pc/1" data-own="1">. Картинки фишки на странице: [data-token-img] — обновляются после сохранения.
   Кадр уходит на сервер долями исходника: crop_x, crop_y, crop_s (как у static/cropper.js). */
(function () {
  'use strict';
  var dlg, stage, img, zoom, prevImg, btnReset, st = null, cur = null, D = 240;

  function csrf() { var i = document.querySelector('input[name="csrf_token"]'); return (window.LIVE && window.LIVE.csrf) || (i && i.value) || ''; }

  function build() {
    if (!document.querySelector('link[data-token-css]')) {
      var l = document.createElement('link'); l.rel = 'stylesheet'; l.href = '/static/token-edit.css'; l.setAttribute('data-token-css', ''); document.head.appendChild(l);
    }
    dlg = document.createElement('dialog');
    dlg.className = 'modal tok-dialog';
    dlg.setAttribute('aria-labelledby', 'tok-title');
    dlg.innerHTML =
      '<h2 id="tok-title">Фишка на поле</h2>' +
      '<p class="muted small">Перетащите картинку и приблизьте — на фишку попадёт то, что в круге. Кадр портрета не меняется.</p>' +
      '<div class="tok-body">' +
      '<div class="tok-stage" tabindex="0" aria-label="Кадр фишки: стрелки двигают, плюс и минус приближают"><img alt="" draggable="false"><span class="tok-ring" aria-hidden="true"></span></div>' +
      '<div class="tok-side"><div class="tok-zoom"><button type="button" class="btn btn-ghost tok-step" data-tok-step="-1" aria-label="Уменьшить">−</button>' +
      '<input type="range" min="1" max="6" step="0.01" value="1" aria-label="Масштаб"><button type="button" class="btn btn-ghost tok-step" data-tok-step="1" aria-label="Увеличить">+</button></div>' +
      '<p class="tok-prev-l muted small">Так на поле</p><div class="tok-grid" aria-hidden="true"><span class="tok-chip"><img alt=""></span><span class="tok-chip sm"><img alt=""></span></div></div></div>' +
      '<p class="tok-err small" role="alert" hidden></p>' +
      '<div class="row tok-acts"><button type="button" class="btn tok-ok">Сохранить фишку</button>' +
      '<button type="button" class="btn btn-ghost tok-reset">Как на портрете</button>' +
      '<button type="button" class="btn btn-ghost tok-cancel">Отмена</button></div>';
    document.body.appendChild(dlg);
    stage = dlg.querySelector('.tok-stage'); img = stage.querySelector('img'); zoom = dlg.querySelector('input[type=range]');
    prevImg = dlg.querySelectorAll('.tok-chip img'); btnReset = dlg.querySelector('.tok-reset');

    var drag = null, pts = {}, pinch = null;
    stage.addEventListener('pointerdown', function (e) {
      stage.setPointerCapture(e.pointerId); pts[e.pointerId] = [e.clientX, e.clientY];
      var ids = Object.keys(pts);
      if (ids.length === 2) { pinch = { d: dist(), k: st.k }; drag = null; }
      else drag = { x: e.clientX, y: e.clientY, ox: st.ox, oy: st.oy };
    });
    stage.addEventListener('pointermove', function (e) {
      if (!pts[e.pointerId]) return;
      pts[e.pointerId] = [e.clientX, e.clientY];
      if (pinch && Object.keys(pts).length === 2) { setK(pinch.k * dist() / pinch.d); return; }
      if (!drag) return;
      var r = D / stage.clientWidth;
      st.ox = drag.ox + (e.clientX - drag.x) * r; st.oy = drag.oy + (e.clientY - drag.y) * r; clamp(); paint();
    });
    function up(e) { delete pts[e.pointerId]; if (Object.keys(pts).length < 2) pinch = null; drag = null; }
    stage.addEventListener('pointerup', up); stage.addEventListener('pointercancel', up);
    function dist() { var v = Object.keys(pts).map(function (k) { return pts[k]; }); return Math.hypot(v[0][0] - v[1][0], v[0][1] - v[1][1]) || 1; }
    stage.addEventListener('wheel', function (e) { e.preventDefault(); setK(st.k * (e.deltaY < 0 ? 1.08 : 1 / 1.08)); }, { passive: false });
    stage.addEventListener('keydown', function (e) {
      var m = { ArrowLeft: [8, 0], ArrowRight: [-8, 0], ArrowUp: [0, 8], ArrowDown: [0, -8] }[e.key];
      if (m) { e.preventDefault(); st.ox += m[0]; st.oy += m[1]; clamp(); paint(); }
      else if (e.key === '+' || e.key === '=') setK(st.k * 1.08); else if (e.key === '-') setK(st.k / 1.08);
    });
    zoom.addEventListener('input', function () { setK(st.min * +zoom.value); });
    dlg.querySelectorAll('[data-tok-step]').forEach(function (b) {
      b.addEventListener('click', function () { setK(st.k * (b.dataset.tokStep === '1' ? 1.15 : 1 / 1.15)); });
    });
    dlg.querySelector('.tok-cancel').addEventListener('click', function () { dlg.close(); });
    dlg.querySelector('.tok-ok').addEventListener('click', function () {
      var w = st.w, h = st.h, k = st.k;
      send({ crop_x: (-st.ox / k / w).toFixed(5), crop_y: (-st.oy / k / h).toFixed(5), crop_s: (D / k / w).toFixed(5) });
    });
    btnReset.addEventListener('click', function () { send({ action: 'reset' }); });
  }

  function setK(k) {
    var cx = (D / 2 - st.ox) / st.k, cy = (D / 2 - st.oy) / st.k;          // приближаем к середине круга
    st.k = Math.max(st.min, Math.min(st.min * 6, k));
    st.ox = D / 2 - cx * st.k; st.oy = D / 2 - cy * st.k;
    zoom.value = (st.k / st.min).toFixed(2); clamp(); paint();
  }
  function clamp() {
    st.ox = Math.min(0, Math.max(D - st.w * st.k, st.ox)); st.oy = Math.min(0, Math.max(D - st.h * st.k, st.oy));
  }
  function paint() {
    var s = 100 / D;
    img.style.width = (st.w * st.k * s) + '%'; img.style.left = (st.ox * s) + '%'; img.style.top = (st.oy * s) + '%';
    prevImg.forEach(function (p) { p.style.width = img.style.width; p.style.left = img.style.left; p.style.top = img.style.top; });
  }

  function send(fields) {
    var fd = new FormData(); fd.set('csrf_token', csrf());
    Object.keys(fields).forEach(function (k) { fd.set(k, fields[k]); });
    var err = dlg.querySelector('.tok-err'); err.hidden = true;
    fetch(cur.dataset.url, { method: 'POST', body: fd, credentials: 'same-origin', headers: { 'X-Requested-With': 'fetch' } })
      .then(function (r) { return r.json().then(function (j) { if (!r.ok || !j.ok) throw j; return j; }); })
      .then(function (j) {
        document.querySelectorAll('[data-token-img]').forEach(function (i) { if (i.closest('[data-token-for]') === cur.closest('[data-token-for]')) i.src = j.img; });
        cur.dataset.own = j.own ? '1' : '';
        if (fields.crop_s) cur.dataset.crop = [fields.crop_x, fields.crop_y, fields.crop_s].join(','); else cur.dataset.crop = '';
        dlg.close();
      })
      .catch(function (j) { err.textContent = (j && j.error) || 'Не сохранилось. Проверьте связь.'; err.hidden = false; });
  }

  function open(btn) {
    if (!dlg) build();
    cur = btn;
    btnReset.hidden = !btn.dataset.own;
    var url = btn.dataset.src;
    img.onerror = function () { if (btn.dataset.fallback && img.src.indexOf(btn.dataset.fallback) < 0) img.src = btn.dataset.fallback; };
    img.onload = function () {
      var w = img.naturalWidth, h = img.naturalHeight, min = D / Math.min(w, h);
      st = { w: w, h: h, min: min, k: min, ox: (D - w * min) / 2, oy: (D - h * min) / 2 };
      var c = (btn.dataset.crop || btn.dataset.pcrop || '').split(',').map(Number);
      if (c.length === 3 && c[2] > 0) { st.k = Math.max(min, D / (c[2] * w)); st.ox = -c[0] * w * st.k; st.oy = -c[1] * h * st.k; }
      zoom.value = (st.k / st.min).toFixed(2); clamp(); paint();
      prevImg.forEach(function (p) { p.src = img.src; });
    };
    img.src = url;
    dlg.showModal();
    stage.focus();
  }

  document.addEventListener('click', function (e) {
    var b = e.target.closest && e.target.closest('[data-token-edit]');
    if (b) { e.preventDefault(); open(b); }
  });
})();
