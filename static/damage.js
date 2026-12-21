/* «⚡ Действие»: урон из нескольких видов («+ ещё вид») и расчёт по каждой цели с её сопротивлениями (только Мастеру).
   Сервер: turntables/combat_plus.py — /campaign/<id>/damage/preview; при записи действия расчёт повторяется на сервере. */
(function () {
  'use strict';
  var f = document.getElementById('action-form'); if (!f) return;
  var me = document.currentScript, url = me && me.dataset.preview, box = f.querySelector('.dmg-parts'), add = document.getElementById('dmg-part-add');
  if (!box || !add) return;
  var timer = 0, seq = 0;

  function row(dt, hint, tag) {
    var d = document.createElement('div');
    d.className = 'dmg-part';
    if (tag) d.dataset.tag = tag;
    d.innerHTML = '<label class="small-f">Ещё урона <input name="part_n" type="number" min="0" inputmode="numeric" placeholder="0"></label>' +
      '<label>Вид <input name="part_dt" list="dtypes" placeholder="излучение, огонь…"></label>' +
      '<button type="button" class="linkbtn danger dmg-part-x" aria-label="Убрать вид урона">×</button>';
    box.appendChild(d);
    if (dt) d.querySelector('input[name=part_dt]').value = dt;
    if (hint) { d.querySelector('input[name=part_n]').placeholder = hint; d.querySelector('label').firstChild.textContent = hint + ' '; }
    if (!tag) d.querySelector('input').focus();
    return d;
  }
  add.addEventListener('click', function () { row(); });
  // программно: окно атаки добавляет строку «Скрытая атака 3к6» и убирает её по метке
  window.DamageParts = {
    add: function (dt, hint, tag) { var d = row(dt, hint, tag); return d; },
    drop: function (tag) { box.querySelectorAll('.dmg-part').forEach(function (d) { if (d.dataset.tag && (d.dataset.tag === tag || d.dataset.tag.indexOf(tag + ':') === 0)) d.remove(); }); schedule(); }
  };
  box.addEventListener('click', function (e) { var x = e.target.closest('.dmg-part-x'); if (x) { x.closest('.dmg-part').remove(); schedule(); } });

  function clear() { f.querySelectorAll('.dmg-calc').forEach(function (s) { s.remove(); }); }
  function preview() {
    if (!url) return;
    var eff = f.querySelector('input[name=effect]:checked');
    if (!eff || eff.value !== 'damage' || (f.hitmod && f.hitmod.value)) { clear(); return; }
    var fd = new FormData(f), my = ++seq;
    if (!fd.getAll('target').length) { clear(); return; }
    var src = f.querySelector('#src_sel'), t = f.querySelector('input[name=type]:checked').value;
    var sel = Array.prototype.filter.call(f.querySelectorAll('.act-src[data-for~="' + t + '"] select'), function (s) { return s.value; })[0];
    var so = sel && sel.selectedOptions[0];        // у приёма без оружия свой адрес в data-src («src-melee=punch»)
    fd.set('src_sel', sel ? (so && so.dataset.src) || sel.id + '=' + sel.value : (src ? src.value : ''));
    fetch(url, {method: 'POST', body: fd, credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}})
      .then(function (r) { return r.json(); }).then(function (j) {
        if (my !== seq || !j.ok) return;
        clear();
        Object.keys(j.rows).forEach(function (k) {
          var inp = Array.prototype.filter.call(f.querySelectorAll('input[name=target]'), function (i) { return i.value === k; })[0];
          var r = j.rows[k], tr = inp && inp.closest('.target-row');
          if (!tr || (!r.changed && fd.getAll('part_n').filter(Boolean).length === 0)) return;
          var s = document.createElement('small'); s.className = 'dmg-calc' + (r.changed ? ' changed' : ''); s.textContent = 'Урон: ' + r.text;
          tr.appendChild(s);
        });
      }).catch(function () {});
  }
  function schedule() { clearTimeout(timer); timer = setTimeout(preview, 350); }
  f.addEventListener('input', function (e) { if (/^(amount|dtype|part_n|part_dt|amt_|half_)/.test(e.target.name || '')) schedule(); });
  f.addEventListener('change', function (e) { if (/^(target|effect|hitmod|type|half_)/.test(e.target.name || '') || /^src-/.test(e.target.id || '')) schedule(); });
})();
