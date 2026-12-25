/* Поле: общее для нескольких выбранных фишек, только у Мастера (вызывается из static/vtt.js как VTTMany(api)): урон с половиной для
   спасшихся, лечение и состояния. Блок стоит в инспекторе; сопротивления, запись в журнал и отмену считает сервер
   (turntables/vtt_many.py). Состояния есть и у одной выбранной фишки. */
window.VTTMany = function (api) {
  'use strict';
  if (api.mode !== 'gm') return;
  var S = api.S, U = api.urls, root = api.root, ic = api.ic, esc = api.esc;
  var META = JSON.parse(root.querySelector('[data-vtt-meta]').textContent).many;
  var st = {n: '', heal: false, dt: '', magic: false, half: {}, conds: false}, last = '';

  function toks(sel) { return sel.map(function (i) { return S.tokens[i]; }).filter(Boolean); }
  function row(t) {
    var l = t.live || {}, hp = l.dead || t.kind !== 'pc' && l.hp === 0 ? 'повержен' : l.max ? l.hp + ' / ' + l.max : l.hp != null ? l.hp : 'без хитов', half = !!st.half[t.id];
    return '<li><span class="mini">' + (t.img ? '<img src="' + esc(t.img) + '" alt="">' : esc(((t.letter || t.name || '?')[0] || '?').toUpperCase())) + '</span><span class="nm"><b>' + esc(t.name) + '</b><small>' + hp + '</small></span>' +
      (st.heal ? '' : '<button type="button" class="vm-half" data-vm-half="' + t.id + '" aria-pressed="' + half + '" aria-label="' + esc(t.name) + ': спасся, половина урона">½</button>') + '</li>';
  }
  function condBlock(list) {
    list = list.filter(function (t) { return t.kind !== 'mon'; });          // вне боя состояний у существа нет
    if (!list.length) return '';
    var has = {}, on = [];
    list.forEach(function (t) { ((t.live || {}).conds || []).forEach(function (c) { has[c.k] = (has[c.k] || 0) + 1; }); });
    var chips = META.conds.map(function (c) {
      var n = has[c[0]] || 0, all = n === list.length;
      if (n) on.push(c[1]);
      return '<button type="button" class="chip' + (n ? ' on' : '') + '" data-vm-cond="' + c[0] + '" aria-pressed="' + (all ? 'true' : n ? 'mixed' : 'false') + '">' + ic('c-' + c[0]) + ' ' + c[1] + (n && !all ? ' ' + n + '/' + list.length : '') + '</button>';
    }).join('');
    return '<details class="vm-conds" data-vm-conds' + (st.conds ? ' open' : '') + '><summary class="vtt-muted">Состояния' + (on.length ? ': ' + on.join(', ').toLowerCase() : '') + '</summary><div class="vm-chips">' + chips + '</div></details>';
  }
  api.manyBlock = function (sel) {
    var list = toks(sel), key = sel.slice().sort().join();
    if (key !== last) { last = key; st.half = {}; st.n = ''; }              // другой выбор — прежние «½» и число ни к чему
    var types = META.dtypes.map(function (d) { return '<option value="' + d[0] + '"' + (st.dt === d[0] ? ' selected' : '') + '>' + d[1] + '</option>'; }).join('');
    return '<form class="vm" data-vm><div class="seg"><button type="button" data-vm-heal="" aria-pressed="' + !st.heal + '">Урон</button><button type="button" data-vm-heal="1" aria-pressed="' + st.heal + '">Лечение</button></div>' +
      '<div class="vm-row"><label>Хиты<input type="number" name="n" min="1" max="999" inputmode="numeric" autocomplete="off" value="' + esc(st.n) + '"></label>' +
      (st.heal ? '' : '<label>Вид<select name="dt"><option value="">без вида</option>' + types + '</select></label>') + '<button class="btn">' + (st.heal ? 'Вернуть' : 'Снять') + '</button></div>' +
      (!st.heal && META.phys.indexOf(st.dt) >= 0 ? '<label class="check small"><input type="checkbox" name="magic"' + (st.magic ? ' checked' : '') + '> Магическое оружие</label>' : '') +
      (st.heal ? '' : '<p class="vm-cap vtt-muted">Спаслись: ½</p>') + '<ul class="vtt-list vm-list">' + list.map(row).join('') + '</ul></form>' + condBlock(list);
  };
  api.condBlock = function (t) { return condBlock([t]); };

  function redraw() { var a = document.activeElement; if (a && a.closest && a.closest('.vtt-pane')) a.blur(); if (api.redrawInsp) api.redrawInsp(); }
  function send(f) { f.ids = JSON.stringify(api.selected().map(Number)); return api.post(U.token, f); }
  root.addEventListener('input', function (e) { if (e.target.matches('[data-vm] [name=n]')) st.n = e.target.value; });
  root.addEventListener('change', function (e) {
    var f = e.target.closest && e.target.closest('[data-vm]'); if (!f) return;
    if (e.target.name === 'dt') { st.dt = e.target.value; redraw(); } else if (e.target.name === 'magic') st.magic = e.target.checked;
  });
  root.addEventListener('toggle', function (e) { if (e.target.matches && e.target.matches('[data-vm-conds]')) st.conds = e.target.open; }, true);
  root.addEventListener('click', function (e) {
    var b = e.target.closest('[data-vm-heal], [data-vm-half], [data-vm-cond]'); if (!b) return;
    if (b.dataset.vmHeal != null) { st.heal = !!b.dataset.vmHeal; redraw(); return; }
    if (b.dataset.vmHalf) { var id = b.dataset.vmHalf; st.half[id] = !st.half[id]; b.setAttribute('aria-pressed', !!st.half[id]); return; }
    b.disabled = true;
    send({action: 'cond', key: b.dataset.vmCond, on: b.getAttribute('aria-pressed') === 'true' ? '0' : '1'}).then(function (j) {
      b.disabled = false; redraw();
      if (j && j.ok && j.many && j.many.text) api.toast('info', j.many.text);
    });
  });
  root.addEventListener('submit', function (e) {
    var f = e.target.closest('[data-vm]'); if (!f) return;
    e.preventDefault();
    var n = parseInt(f.elements.n.value, 10), b = f.querySelector('.btn');
    if (!(n > 0)) { api.toast('error', 'Впишите число: сколько хитов ' + (st.heal ? 'вернуть.' : 'снять.')); f.elements.n.focus(); return; }
    b.disabled = true;
    send({action: 'harm', n: n, heal: st.heal ? '1' : '', dt: st.dt, magic: st.magic && META.phys.indexOf(st.dt) >= 0 ? '1' : '', half: JSON.stringify(Object.keys(st.half).filter(function (k) { return st.half[k]; }).map(Number))}).then(function (j) {
      b.disabled = false;
      if (!j || !j.ok) return;
      st.n = ''; st.half = {}; redraw();
      if (j.many && j.many.text) api.toast('ok', j.many.text);
    });
  });
};
