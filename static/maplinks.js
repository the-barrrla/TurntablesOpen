/* Связанные карты на экране «Карта» (turntables/map_links.py): вид карты сохраняется при смене времени и слоя, шторка сравнивает две
   эпохи, рамка выбирает кусок для карты региона. Работает поверх window.CampMap; рамка — static/mapscrap.js. */
(() => {
  'use strict';
  const CM = window.CampMap;
  if (!CM) return;
  const wrap = CM.wrap, stage = wrap.querySelector('.cm-stage'), pz = CM.pz, KEY = 'cm-view';

  /* ---------- другая эпоха открывается в том же месте и масштабе ---------- */
  document.querySelectorAll('[data-cm-keep]').forEach(a => a.addEventListener('click', () => {
    try { sessionStorage.setItem(KEY, JSON.stringify([pz.z, pz.tx, pz.ty, stage.clientWidth, a.href])); } catch (e) { /* без хранилища карта просто откроется целиком */ }
  }));
  try {
    const v = JSON.parse(sessionStorage.getItem(KEY) || 'null');
    sessionStorage.removeItem(KEY);
    if (v && v[3] === stage.clientWidth && v[4] === location.href) requestAnimationFrame(() => pz.set(v[0], v[1], v[2]));
  } catch (e) { /* то же */ }

  /* ---------- шторка: слева раньше, справа позже ---------- */
  const go = document.querySelector('[data-cm-cmp]');
  if (go) {
    const all = JSON.parse(go.dataset.cmCmp), me = all.findIndex(x => x.on), img = wrap.querySelector('.cm-img');
    let at = 0.5, other = me ? me - 1 : 1, pic = null, bar = null, tags = [];
    const paint = () => {
      if (!pic) return;
      const w = stage.clientWidth, x = Math.max(0, Math.min(1, (at * w - pz.tx) / (CM.W * pz.z))) * 100;
      pic.style.clipPath = other < me ? `inset(0 ${100 - x}% 0 0)` : `inset(0 0 0 ${x}%)`;
      bar.style.left = at * 100 + '%';
      bar.setAttribute('aria-valuenow', Math.round(at * 100));
    };
    const load = () => {
      pic.src = all[other].src;
      tags.forEach(t => t.remove());
      const side = i => (i < Math.max(me, other) ? 'l' : 'r');
      tags = [other, me].map(i => {
        const swap = i === other && all.length > 2, t = Object.assign(document.createElement(swap ? 'button' : 'span'), { className: 'cm-cmp-t ' + side(i), textContent: all[i].name + (swap ? ' ⇄' : '') });
        if (swap) { t.type = 'button'; t.onclick = () => { do other = (other + 1) % all.length; while (other === me); load(); }; }
        stage.append(t);
        return t;
      });
      paint();
    };
    const set = on => {
      go.setAttribute('aria-pressed', on);
      stage.classList.toggle('cmp', on);
      if (!on) { [pic, bar, ...tags].forEach(x => x && x.remove()); pic = bar = null; tags = []; return; }
      if (CM.admin) CM.setMode('view');
      pic = Object.assign(new Image(), { className: 'cm-img cmp', alt: '', draggable: false });
      img.after(pic);
      bar = Object.assign(document.createElement('button'), { type: 'button', className: 'cm-curtain', innerHTML: '<i aria-hidden="true">⇆</i>' });
      for (const [k, v] of [['role', 'slider'], ['aria-label', 'Граница между двумя картами'], ['aria-valuemin', 0], ['aria-valuemax', 100]]) bar.setAttribute(k, v);
      bar.addEventListener('pointerdown', e => { e.preventDefault(); e.stopPropagation(); bar.focus({ preventScroll: true }); bar.setPointerCapture(e.pointerId); });
      bar.addEventListener('pointermove', e => { if (bar.hasPointerCapture(e.pointerId)) { const r = stage.getBoundingClientRect(); at = Math.max(0.02, Math.min(0.98, (e.clientX - r.left) / r.width)); paint(); } });
      bar.addEventListener('keydown', e => { const d = { ArrowLeft: -0.03, ArrowRight: 0.03 }[e.key]; if (d) { e.preventDefault(); e.stopPropagation(); at = Math.max(0.02, Math.min(0.98, at + d)); paint(); } });
      stage.append(bar);
      load();
    };
    go.addEventListener('click', () => set(!pic));
    CM.moves.push(paint);
    addEventListener('resize', paint);
    document.addEventListener('keydown', e => { if (e.key === 'Escape' && pic) set(false); });
  }

  /* ---------- карта региона: обвести кусок ---------- */
  const region = wrap.querySelector('[data-cm-region]');
  let area = null;
  const pick = () => CM.frame({ ratio: 1, text: 'Обведите край, который хотите увеличить.', done: a => {
    area = a;
    if (a[2] - a[0] < 0.05) { CM.hint('Слишком маленький кусок, обведите побольше. <button type="button" class="linkbtn" data-ms-off>Отмена</button>', true); return; }
    const m = CM.data().mpp, w = m ? Math.round((a[2] - a[0]) * CM.W * m) : 0;
    CM.hint((w ? w + ' ' + (w % 10 === 1 && w % 100 !== 11 ? 'миля' : w % 10 > 1 && w % 10 < 5 && (w % 100 < 10 || w % 100 > 20) ? 'мили' : 'миль') + ' в ширину. ' : '') +
      '<button type="button" class="btn btn-small" data-cm-grow>Создать карту региона</button> <button type="button" class="linkbtn" data-ms-off>Отмена</button>', true);
  } });
  if (region && CM.frame) region.addEventListener('click', pick);
  document.addEventListener('click', e => { if (e.target.closest('[data-cm-grow]') && area) location.href = region.dataset.cmRegion + '&box=' + area.map(v => v.toFixed(5)).join(','); });

  /* ---------- окна «Другое время» и «Другой слой» ---------- */
  document.querySelectorAll('.cm-kin-dlg').forEach(d => {
    const f = d.querySelector('form'), name = f.elements.name, ok = d.querySelector('[data-kin-go]'), [make, keep] = ok.dataset.kinGo.split('|'), style = d.querySelector('[data-kin-style]');
    const NAMES = { under: 'Подземье', same: 'Царство Теней', new: 'Другой план' };
    let typed = false;
    name.addEventListener('input', () => { typed = true; sync(); });
    const sync = () => { ok.textContent = name.value.trim() ? make : keep; if (style) style.hidden = f.elements.how.value !== 'same'; };
    f.addEventListener('change', e => { if (e.target.name === 'how' && (!typed || !name.value.trim())) { name.value = NAMES[f.elements.how.value]; typed = false; } sync(); });
    sync();
  });
})();
