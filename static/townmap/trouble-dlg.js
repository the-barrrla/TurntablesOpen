/* Окно «Беда или праздник» на экране «Карта»: что случилось, как сильно и где. Сверху — этот самый город, каким он станет
   (static/townmap/trouble.js). Кнопка «Начать» отправляет событие на сервер (turntables/town_event.py), картинки для игроков
   и телевизора дорисует static/townmap/live.js. Открывает карточка «Город сейчас» (life.js). */
(() => {
  'use strict';
  const CM = window.CampMap, dlg = document.querySelector('[data-tw-evd]'); if (!CM || !dlg) return;
  const $ = s => dlg.querySelector(s), esc = CM.esc, pic = $('[data-ev-pic]'), VAR = 9973; let ev = null, w = null, raf = 0, turn = 0;
  function draw() { cancelAnimationFrame(raf); raf = requestAnimationFrame(async () => { const n = ++turn, t = CM.data().town, cv = await TOWNS.picture(w, t.style, 1120, t.now.stage, ev); if (n !== turn) return; pic.width = cv.width; pic.height = cv.height; pic.getContext('2d').drawImage(cv, 0, 0); pic.dataset.ready = `${ev.k}${ev.v}${ev.d}`; }); }
  function show() {
    const K = TOWNE.KINDS; delete pic.dataset.ready;
    $('[data-ev-k]').innerHTML = Object.entries(K).map(([k, q]) => `<button type="button" data-v="${k}" aria-pressed="${k === ev.k}">${CM.ic(q.ic)} ${q.t}</button>`).join('');
    $('[data-ev-v]').innerHTML = K[ev.k].v.map((t, i) => `<button type="button" data-v="${i + 1}" aria-pressed="${i + 1 === ev.v}">${t}</button>`).join('');
    draw();
  }
  window.CMTrouble = {
    async open(wards) {
      w = await CMTown.pen(); if (!w) return; const was = CM.data().town.ev, sel = $('[data-ev-d]');
      ev = was ? { k: was.k, v: was.v, d: was.d, s: was.s } : { k: 'fire', v: 2, d: 0, s: (Math.random() * VAR) | 0 };
      sel.innerHTML = `<option value="0">${wards.length > 1 ? 'Весь город' : esc(CM.data().title)}</option>` + (wards.length > 1 ? wards.map(q => `<option value="${q.id + 1}">${esc(q.t)}</option>`).join('') : ''); sel.value = String(ev.d); if (sel.selectedIndex < 0) { sel.value = '0'; ev.d = 0; }
      sel.dispatchEvent(new Event('change', { bubbles: true })); sel.disabled = wards.length < 2;
      $('[data-ev-stop]').hidden = !was; $('[data-ev-go]').textContent = was ? 'Сохранить' : 'Начать'; $('[data-ev-tell]').checked = false; show(); dlg.showModal();
    },
  };
  dlg.addEventListener('click', e => {
    const b = e.target.closest('button'); if (!b || !ev) return;
    if (b.parentNode.matches('[data-ev-k]')) { ev.k = b.dataset.v; show(); } else if (b.parentNode.matches('[data-ev-v]')) { ev.v = +b.dataset.v; show(); }
    if ('evS' in b.dataset) { ev.s = (Math.random() * VAR) | 0; show(); }
    if ('evStop' in b.dataset) CM.post(CM.data().town.event, { act: 'stop' }).then(j => { if (j) { dlg.close(); if (window.Toast) Toast.ok('Город снова прежний.'); } });
  });
  $('[data-ev-d]').addEventListener('change', e => { if (!ev || ev.d === +e.target.value) return; ev.d = +e.target.value; show(); });
  $('form').addEventListener('submit', e => {
    e.preventDefault(); const go = $('[data-ev-go]'), sel = $('[data-ev-d]'); go.disabled = true;
    CM.post(CM.data().town.event, { act: 'start', ...ev, where: ev.d ? sel.selectedOptions[0].textContent : '', hit: JSON.stringify(TOWNE.hits(w, ev)), tell: $('[data-ev-tell]').checked ? 1 : 0 }).then(j => { go.disabled = false; if (j) { dlg.close(); if (window.Toast) Toast.ok('Карта сейчас перерисуется.'); } });
  });
})();
