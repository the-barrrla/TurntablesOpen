/* Кадрирование портрета: перетаскивание, приближение (ползунок, колёсико, два пальца).
   Кадр квадратный. На сервер уходят доли от размеров картинки: crop_x, crop_y, crop_s.

   <input type="file" data-crop data-crop-preview="#id" data-crop-submit data-max-mb="15">
   <button type="button" data-recrop="URL исходника" data-crop-form="id формы">  — перекадрировать загруженный */
(function () {
  'use strict';
  var dlg, stage, img, zoom, state, onDone, onCancel, shapes, curMask = -1;
  // рамки портрета — формы края 100…107 (кляксы — 0…39); тот же список — PORTRAIT_FRAMES в app.py, маски — tools/gen_frames.py
  var FRAMES = ['Медальон', 'Щит', 'Арка', 'Стрельчатое окно', 'Ромб', 'Восьмигранник', 'Картуш', 'Знамя'];
  window.PORTRAIT_FRAMES = FRAMES;
  var okMask = function (i) { return (i >= 0 && i < 40) || (i >= 100 && i < 100 + FRAMES.length); };

  // вкладки «Кляксы» / «Рамки» в окнах формы края: кнопки [data-shape-tab], наборы [data-shape-set] рядом с ними
  function shapeTab(box, which) {
    box.querySelectorAll('[data-shape-tab]').forEach(function (b) { b.setAttribute('aria-pressed', b.dataset.shapeTab === which ? 'true' : 'false'); });
    box.querySelectorAll('[data-shape-set]').forEach(function (g) { g.hidden = g.dataset.shapeSet !== which; });
  }
  window.shapeTab = shapeTab;
  document.addEventListener('click', function (e) {
    var t = e.target.closest && e.target.closest('[data-shape-tab]');
    if (t) shapeTab(t.closest('.shape-tabs').parentElement, t.dataset.shapeTab);
  });

  function build() {
    dlg = document.createElement('dialog');
    dlg.className = 'modal crop-dialog';
    dlg.innerHTML =
      '<h2>Кадр портрета</h2>' +
      '<p class="muted small">Перетащите картинку и приблизьте ползунком (на телефоне двумя пальцами). В портрет попадёт то, что в светлой области.</p>' +
      '<div class="crop-body"><div class="crop-main">' +
      '<div class="crop-stage"><img alt="" draggable="false"><div class="crop-shade"></div><div class="crop-frame"></div></div>' +
      '<label class="crop-zoom">Масштаб <input type="range" min="1" max="5" step="0.01" value="1"></label></div>' +
      '<div class="crop-side" hidden><h3>Форма края</h3><p class="muted small">Клякса подобрана автоматически, можно выбрать другую или рамку.</p>' +
      '<div class="seg shape-tabs" role="group" aria-label="Кляксы или рамки"><button type="button" data-shape-tab="blob" aria-pressed="true">Кляксы</button>' +
      '<button type="button" data-shape-tab="frame" aria-pressed="false">Рамки</button></div>' +
      '<div class="crop-shapes" data-shape-set="blob"></div><div class="crop-shapes crop-frames" data-shape-set="frame" hidden></div></div></div>' +
      '<div class="row"><button type="button" class="btn crop-ok">Готово</button>' +
      '<button type="button" class="btn btn-ghost crop-cancel">Отмена</button></div>';
    document.body.appendChild(dlg);
    stage = dlg.querySelector('.crop-stage');
    img = stage.querySelector('img');
    zoom = dlg.querySelector('input[type=range]');
    shapes = dlg.querySelector('.crop-side');
    var shapeBtn = function (i, title, box) {
      var sb = document.createElement('button'); sb.type = 'button'; sb.className = 'crop-shape pm-' + i; sb.title = title;
      sb.dataset.i = i; sb.innerHTML = '<span></span>';
      sb.onclick = function () { setMask(+this.dataset.i); };
      box.appendChild(sb);
    };
    for (var i = 0; i < 40; i++) shapeBtn(i, 'Вариант ' + (i + 1), dlg.querySelector('[data-shape-set=blob]'));
    FRAMES.forEach(function (name, k) { shapeBtn(100 + k, name, dlg.querySelector('[data-shape-set=frame]')); });
    zoom.addEventListener('input', function () { setZoom(+zoom.value); });
    dlg.querySelector('.crop-ok').onclick = finish;
    dlg.querySelector('.crop-cancel').onclick = function () { dlg.close(); };
    dlg.addEventListener('close', function () { if (onCancel) { var c = onCancel; onCancel = null; c(); } });

    var pts = {}, last = null, pinch = null;
    stage.addEventListener('pointerdown', function (e) {
      stage.setPointerCapture(e.pointerId);
      pts[e.pointerId] = {x: e.clientX, y: e.clientY};
      var ids = Object.keys(pts);
      if (ids.length === 2) { var a = pts[ids[0]], b = pts[ids[1]]; pinch = {d: Math.hypot(a.x - b.x, a.y - b.y), z: state.z}; }
      last = {x: e.clientX, y: e.clientY};
    });
    stage.addEventListener('pointermove', function (e) {
      if (!pts[e.pointerId]) return;
      pts[e.pointerId] = {x: e.clientX, y: e.clientY};
      var ids = Object.keys(pts);
      if (ids.length >= 2 && pinch) {
        var a = pts[ids[0]], b = pts[ids[1]];
        setZoom(pinch.z * Math.hypot(a.x - b.x, a.y - b.y) / pinch.d);
      } else if (last) {
        state.ox += e.clientX - last.x; state.oy += e.clientY - last.y;
        last = {x: e.clientX, y: e.clientY};
        apply();
      }
    });
    function up(e) { delete pts[e.pointerId]; pinch = null; var ids = Object.keys(pts); last = ids.length ? pts[ids[0]] : null; }
    stage.addEventListener('pointerup', up);
    stage.addEventListener('pointercancel', up);
    stage.addEventListener('wheel', function (e) { e.preventDefault(); setZoom(state.z * (e.deltaY < 0 ? 1.08 : 1 / 1.08)); }, {passive: false});
  }

  function setMask(i) {
    curMask = i;
    stage.className = 'crop-stage has-mask pm-' + i;
    shapes.querySelectorAll('.crop-shape').forEach(function (b) { b.classList.toggle('on', +b.dataset.i === i); });
  }

  function F() { return stage.clientWidth; }
  function scale() { return state.base * state.z; }
  function apply() {
    var f = F(), s = scale(), w = state.w * s, h = state.h * s;
    state.ox = Math.min(0, Math.max(f - w, state.ox));
    state.oy = Math.min(0, Math.max(f - h, state.oy));
    img.style.width = w + 'px'; img.style.height = h + 'px';
    img.style.transform = 'translate(' + state.ox + 'px,' + state.oy + 'px)';
    zoom.value = state.z;
  }
  function setZoom(z) {
    z = Math.max(1, Math.min(5, z));
    var f = F(), s0 = scale(), cx = (f / 2 - state.ox) / s0, cy = (f / 2 - state.oy) / s0;   // точка в центре рамки
    state.z = z;
    var s1 = scale();
    state.ox = f / 2 - cx * s1; state.oy = f / 2 - cy * s1;
    apply();
  }

  function open(src, done, cancel, init) {
    if (!dlg) build();
    onDone = done; onCancel = cancel;
    init = init || {};
    stage.className = 'crop-stage' + (init.mask ? ' has-mask ' + init.mask : '');
    dlg.classList.toggle('crop-wide', !!init.shapes);
    dlg.querySelector('.crop-side').hidden = !init.shapes;
    curMask = -1;
    if (init.shapes) {
      setMask(okMask(init.maskIdx) ? init.maskIdx : Math.floor(Math.random() * 40));   // клякса подбирается сама
      shapeTab(shapes, curMask >= 100 ? 'frame' : 'blob');
    }
    img.onload = function () {
      state = {w: img.naturalWidth, h: img.naturalHeight, z: 1};
      dlg.showModal();
      state.base = F() / Math.min(state.w, state.h);
      state.ox = (F() - state.w * state.base) / 2; state.oy = (F() - state.h * state.base) / 2;
      var c = init.crop;      // прежний кадр: открываем ровно так, как сейчас выглядит портрет
      if (c && c.length === 3 && c[2] > 0) {
        state.z = Math.max(1, Math.min(5, Math.min(state.w, state.h) / (c[2] * state.w)));
        var s = scale();
        state.ox = -c[0] * state.w * s; state.oy = -c[1] * state.h * s;
      }
      apply();
    };
    img.onerror = function () { if (cancel) cancel(); alert('Не удалось открыть картинку.'); };
    img.src = src;
  }

  function finish() {
    var s = scale(), side = F() / s;
    var crop = {x: -state.ox / s / state.w, y: -state.oy / s / state.h, s: side / state.w};
    var c = document.createElement('canvas'); c.width = c.height = 256;
    try { c.getContext('2d').drawImage(img, -state.ox / s, -state.oy / s, side, side, 0, 0, 256, 256); } catch (e) { /* ничего */ }
    var done = onDone; onCancel = null; dlg.close();
    var url = ''; try { url = c.toDataURL('image/jpeg', 0.85); } catch (e) { /* ничего */ }
    done(crop, url, curMask);
  }

  function setFields(form, crop) {
    ['x', 'y', 's'].forEach(function (k) {
      var el = form.querySelector('input[name=crop_' + k + ']');
      if (!el) { el = document.createElement('input'); el.type = 'hidden'; el.name = 'crop_' + k; form.appendChild(el); }
      el.value = crop ? crop[k].toFixed(5) : '';
    });
  }
  function setMaskField(form, m) {
    var el = form.querySelector('input[name=portrait_mask]');
    if (el && m >= 0) el.value = m;
  }
  function maskIdx(c) { var m = /pm-(\d+)/.exec(c || ''); return m ? +m[1] : -1; }
  function preview(sel, url) {
    var p = sel && document.querySelector(sel);
    if (!p || !url) return;
    var im = document.createElement('img'); im.id = p.id; im.src = url; im.alt = '';
    p.replaceWith(im);
  }

  document.addEventListener('change', function (e) {
    var inp = e.target;
    if (!inp.matches || !inp.matches('input[type=file][data-crop]')) return;
    var f = inp.files[0]; if (!f) return;
    var mb = +inp.dataset.maxMb || 15;
    if (f.size > mb * 1024 * 1024) { alert('Картинка больше ' + mb + ' МБ.'); inp.value = ''; return; }
    var url = URL.createObjectURL(f);
    open(url, function (crop, pv, m) {
      setFields(inp.form, crop);
      setMaskField(inp.form, m);
      preview(inp.dataset.cropPreview, pv);
      if (inp.hasAttribute('data-crop-submit')) inp.form.submit();
    }, function () { inp.value = ''; setFields(inp.form, null); }, {mask: inp.dataset.cropMask, shapes: inp.hasAttribute('data-crop-shapes'), maskIdx: maskIdx(inp.dataset.cropMask)});
  });
  document.addEventListener('click', function (e) {
    var b = e.target.closest('[data-recrop]');
    if (!b) return;
    e.preventDefault();
    var form = document.getElementById(b.dataset.cropForm) || b.form;
    var fallback = b.dataset.recropFallback;
    var saved = (b.dataset.recropCrop || '').split(',').map(parseFloat);
    var go = function (src) {
      open(src, function (crop, pv, m) {
        setFields(form, crop);
        setMaskField(form, m);
        preview(b.dataset.cropPreview, pv);
        if (b.hasAttribute('data-crop-submit')) form.submit();
      }, function () { setFields(form, null); }, {mask: b.dataset.cropMask, shapes: b.hasAttribute('data-crop-shapes'), maskIdx: maskIdx(b.dataset.cropMask), crop: saved.length === 3 && saved.every(isFinite) ? saved : null});
    };
    // у старых портретов исходника нет — берём сам портрет
    var probe = new Image();
    probe.onload = function () { go(b.dataset.recrop); };
    probe.onerror = function () { if (fallback) go(fallback); };
    probe.src = b.dataset.recrop;
  });
})();
