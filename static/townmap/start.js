/* Редактор города: с чего начать. Размер, вода и стены — сверху, ниже шесть готовых городов на выбор; из файла и пустая карта.
   То же окно строит город заново. Холст и инструменты — editor.js (window.TM). */
(() => {
  'use strict';
  if (!window.TM) return;
  const { cfg, hooks, esc } = TM, T = window.TOWN, D = window.TOWNS, root = document.querySelector('[data-tm]'), $ = s => root.querySelector(s), dlg = $('[data-tm-start]'), tiles = $('[data-tm-tiles]'), err = $('[data-tm-err]'), N = 6;
  document.getElementById('tm-streets').innerHTML = T.STREETS.map(t => `<option value="${esc(t)}">`).join('');
  const SET = {
    size: Object.entries(T.SIZES).map(([k, v]) => [k, v.t]), water: [['none', 'Нет'], ['river', 'Река'], ['lake', 'Озеро'], ['coast', 'Берег моря']],
    wall: [['none', 'Нет'], ['wall', 'Стена'], ['castle', 'Замок'], ['both', 'Стена и замок']],
  };
  const o = { size: cfg.like || 'village', water: cfg.water || 'river', wall: 'none' };
  let towns = [], pick = 0, turn = 0, first = true, typed = !!cfg.title, tuned = false;
  const segs = () => { for (const k in SET) $(`[data-set=${k}]`).innerHTML = SET[k].map(([v, n]) => `<button type="button" data-v="${v}" aria-pressed="${o[k] === v}">${n}</button>`).join(''); };
  const oops = t => { err.textContent = t || ''; err.hidden = !t; };
  const make = seed => T.make({ size: o.size, water: o.water, wall: o.wall === 'wall' || o.wall === 'both' ? 1 : 0, castle: o.wall === 'castle' || o.wall === 'both' ? 1 : 0, seed });
  async function roll() {
    const mine = ++turn; towns = []; pick = 0; oops(); if (!tiles.children.length) tiles.innerHTML = Array.from({ length: N }, (_, i) => `<button type="button" role="radio" class="wm-tile" data-i="${i}" aria-checked="${!i}" aria-label="Вариант ${i + 1}"><canvas width="560" height="350"></canvas></button>`).join('');
    mark(); await D.fonts('color');
    for (let i = 0; i < N; i++) {
      await new Promise(r => setTimeout(r, 0)); if (mine !== turn || !dlg.open) return;
      let w = null; for (let k = 0; k < 6 && !(w && w.b.length > 3); k++) try { w = make(1 + ((Math.random() * 1e6) | 0)); } catch (_) { w = null; }
      if (!w) continue; towns[i] = w; D.paint(tiles.children[i].querySelector('canvas').getContext('2d'), w, 'color', { S: 560 / w.W, labels: 0 });
    }
  }
  const mark = () => [...tiles.children].forEach((b, i) => b.setAttribute('aria-checked', i === pick));
  const name = $('[data-tm-title]');
  async function word() { const f = new FormData(); f.append('csrf_token', cfg.csrf); f.append('name', '1'); const j = await TM.post(cfg.folk, f).catch(() => ({})); return j.names?.[0] || ''; }
  function open() { first = !TM.ready; oops(); segs(); $('[data-tm-no]').textContent = first ? 'Назад' : 'Отмена'; if (!first) { name.value = TM.w.title || ''; typed = !!name.value; $('[data-tm-folk]').value = TM.w.o.folk || 'mix'; } dlg.showModal(); roll(); if (!name.value) { if (cfg.title) name.value = cfg.title; else word().then(t => { if (!name.value) name.value = t; }); } }
  hooks.start = open;
  dlg.addEventListener('click', e => {
    const b = e.target.closest('button'); if (!b) return; const g = b.closest('[data-set]');
    if (g) { o[g.dataset.set] = b.dataset.v; if (g.dataset.set === 'wall') tuned = true; if (g.dataset.set === 'size' && !tuned) o.wall = T.rural(o.size) ? 'none' : o.size === 'town' ? 'wall' : 'both'; segs(); return roll(); }
    if (b.dataset.i) { pick = +b.dataset.i; mark(); }
  });
  tiles.addEventListener('dblclick', e => e.target.closest('[data-i]') && go());
  name.addEventListener('input', () => { typed = !!name.value; });
  $('[data-tm-again]').onclick = roll; $('[data-tm-name]').onclick = async () => { name.value = (await word()) || name.value; };
  async function begin(w, names) {
    w.title = name.value.trim() || w.title || 'Новый город'; w.o.folk = $('[data-tm-folk]').value;
    if (!first) { if (TM.w.places.length && !(await (window.sure ? window.sure('Дома, метки и жители этой карты сменятся новыми. Вернуть прежние можно кнопкой «Отменить».', 'Построить') : Promise.resolve(confirm('Заменить город?'))))) return; TM.keep(); }
    turn++; dlg.close(); await TM.start(w, { fresh: 1, names });
  }
  async function go() {                      // нажали раньше, чем вариант нарисовался, — дождёмся его сами
    const b = $('[data-tm-go]'), till = Date.now() + 9000; b.disabled = true;
    while (!towns[pick] && dlg.open && Date.now() < till) await new Promise(r => setTimeout(r, 50));
    b.disabled = false; if (!dlg.open) return; if (!towns[pick]) return oops('Этот вариант не получился. Возьмите другой.'); begin(towns[pick], $('[data-tm-names]').checked);
  }
  $('[data-tm-go]').onclick = go;
  $('[data-tm-empty]').onclick = () => { const s = T.SIZES[o.size], w = T.make({ size: o.size, seed: 1 }); begin(Object.assign(T.blank(w.W, w.H), { seed: 1 + ((Math.random() * 1e6) | 0), size: s.homes ? 'village' : 'city' })); };
  $('[data-tm-no]').onclick = () => (first ? (location.href = cfg.back) : dlg.close());
  dlg.addEventListener('cancel', e => { if (first) { e.preventDefault(); location.href = cfg.back; } });
  const file = $('[data-tm-pick]'); $('[data-tm-file]').onclick = () => { file.value = ''; file.click(); };
  file.onchange = async () => {
    const f = file.files[0]; if (!f) return;
    try { const raw = await f.arrayBuffer(), zip = new Uint8Array(raw)[0] === 0x1f, s = await (zip ? new Response(new Blob([raw]).stream().pipeThrough(new DecompressionStream('gzip'))) : new Response(raw)).text(), w = T.open(JSON.parse(s)); if (!typed && w.title) name.value = w.title; begin(w); } catch (_) { oops('Это не карта города. Подойдёт файл .town, сохранённый в этом редакторе.'); }
  };
  if (!cfg.mid) open();
})();
