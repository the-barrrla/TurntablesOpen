/* Портрет в форме правки героя и НПС (templates/_portrait_edit.html): «Кадр», окно «Форма края» и «Удалить».
   Картинку выбирает и кадрирует static/cropper.js; здесь — превью с выбранной формой и кнопки под ним. */
(() => {
  const box = document.getElementById('cw-avatar'); if (!box) return;
  const inp = document.getElementById('f-portrait'), mk = document.getElementById('f-pmask'), del = document.getElementById('f-pdel'),
        seg = box.querySelector('.cw-pseg'), cap = box.querySelector('.pp-cap'), cropBtn = document.getElementById('pa-crop'),
        dlg = document.getElementById('shape-dialog'), grid = document.getElementById('shape-grid'), formEl = box.closest('form');
  const prev = () => document.getElementById('portrait-preview');
  let has = box.dataset.has === '1', lastFile = null;
  if (has) cropBtn.dataset.recrop = box.dataset.orig;
  const curMask = () => { const m = +mk.value; return m >= 0 ? m : (+box.dataset.id || 0) % 40; };
  function paint() {
    const p = prev(); if (!p) return;
    p.className = p.tagName === 'IMG' ? 'pm-' + curMask() : p.className.replace(/\bpm-\d+\b/g, '').trim();
    seg.hidden = !has;
    cap.lastChild.textContent = ' ' + (has ? 'Сменить' : 'Выбрать файл');
  }
  new MutationObserver(() => {
    const p = prev(), f = inp.files && inp.files[0];
    if (p && p.tagName === 'IMG' && f && f !== lastFile) {      // новая загрузка (форму выбрало окно кадра)
      lastFile = f; has = true; del.value = '';
      cropBtn.dataset.recrop = URL.createObjectURL(f);
    }
    paint();
  }).observe(box.querySelector('.portrait-pick'), {childList: true});
  seg.addEventListener('click', e => {
    if (!e.target.closest('#pa-crop')) return;                   // окну кадра отдаём прежний кадр и форму
    const g = n => (formEl.querySelector('input[name=crop_' + n + ']') || {}).value;
    cropBtn.dataset.recropCrop = g('x') ? [g('x'), g('y'), g('s')].join(',') : (lastFile ? '' : box.dataset.cropSaved);
    cropBtn.dataset.cropMask = 'pm-' + curMask();
    cropBtn.dataset.recropFallback = lastFile ? '' : box.dataset.fallback;
  }, true);
  document.getElementById('pa-shape').addEventListener('click', () => {
    const src = prev().src, frames = document.getElementById('frame-grid'), cur = curMask(); grid.innerHTML = ''; frames.innerHTML = '';
    const opt = (i, title, html, box) => {
      const b = document.createElement('button'); b.type = 'button'; b.title = title;
      b.className = 'shape-opt' + (i >= 100 ? ' shape-fr' : '') + (i === cur ? ' on' : '');
      b.innerHTML = html;
      b.onclick = () => { mk.value = i; paint(); dlg.close(); };
      box.appendChild(b);
    };
    for (let i = 0; i < 40; i++) opt(i, 'Вариант ' + (i + 1), '<img class="pm-' + i + '" alt="" src="' + src + '">', grid);
    (window.PORTRAIT_FRAMES || []).forEach((name, k) => opt(100 + k, name, '<span class="pframe"><img class="pm-' + (100 + k) + '" alt="" src="' + src + '"></span><span class="shape-cap">' + name + '</span>', frames));
    window.shapeTab && window.shapeTab(dlg, cur >= 100 ? 'frame' : 'blob');      // открыть вкладку, где выбранная форма
    dlg.showModal();
  });
  document.getElementById('pa-del').addEventListener('click', () => {
    if (!confirm('Удалить портрет?')) return;
    if (box.dataset.has === '1') del.value = '1';
    inp.value = ''; lastFile = null; has = false; mk.value = -1;
    formEl.querySelectorAll('input[name^=crop_]').forEach(x => x.remove());
    cropBtn.dataset.recrop = '';
    prev().replaceWith(document.getElementById('portrait-empty-tpl').content.firstElementChild.cloneNode(true));
    paint();
  });
  paint();
})();
