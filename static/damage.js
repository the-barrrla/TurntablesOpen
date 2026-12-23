/* «⚡ Действие»: урон из нескольких видов («+ ещё вид») и расчёт по каждой цели с её сопротивлениями (только Мастеру).
   Сервер: turntables/combat_plus.py — /campaign/<id>/damage/preview; при записи действия расчёт повторяется на сервере. */
(function () {
  'use strict';
  var f = document.getElementById('action-form'); if (!f) return;
  var me = document.currentScript, url = me && me.dataset.preview, box = f.querySelector('.dmg-parts'), add = document.getElementById('dmg-part-add');
  if (!box || !add) return;
  var timer = 0, seq = 0;
  /* Критический удар по правилу кампании (data-crit формы): dice — кости уже брошены дважды, число готовое; max — к обычному
     броску прибавляется максимум костей; double — итог вдвое. Считает сервер, здесь — строка с расчётом и подстановка максимума. */
  var MODE = f.dataset.crit || 'dice', aim = null, vers = false, touched = false;
  var cmBox = f.querySelector('.crit-max'), cmInp = f.querySelector('#crit_max'), sumEl = f.querySelector('#crit-sum');
  function diceMax(t, first) { var s = 0, m, rx = /(\d*)\s*[кd]\s*(\d+)/g; while ((m = rx.exec(t || ''))) { s += (+m[1] || 1) * +m[2]; if (first) break; } return s; }
  function kind() { var t = f.querySelector('input[name=type]:checked'); return t ? t.value : ''; }
  function aimed() { return kind() === 'attack' ? aim : null; }        // сведения об ударе оружием к заклинанию и умению не относятся
  function ticked() {
    var c = f.querySelector('input[name=crit]'), e = f.querySelector('input[name=effect]:checked');
    return !!c && c.checked && !c.disabled && !!e && e.value === 'damage';
  }
  function critOn() { return MODE !== 'dice' && ticked(); }
  function manualRows() { return box.querySelectorAll('.dmg-part:not([data-tag])'); }
  function autoMax() {
    var k = kind();
    if (k !== 'attack') return k === 'spell' ? diceMax(f.dataset.spdice) : 0;
    if (aim) return (vers && aim.vers ? aim.vers : aim.max) + (manualRows().length || box.querySelector('[data-tag=wpn]') ? 0 : aim.extra);        // кости второго вида — своей строкой
    var w = document.getElementById('src-weapon'), m = document.getElementById('src-monster');
    if (w && w.value && w.selectedOptions[0].dataset.hint) return diceMax(w.selectedOptions[0].dataset.hint);
    if (m && m.value) return diceMax(m.selectedOptions[0].dataset.hint, true);
    return 0;
  }
  function crit() {
    if (!cmInp || !sumEl) return;
    if (MODE === 'dice') {        // по правилам книги: у заклинания с проверенными числами видно, сколько костей бросать
      var sd = kind() === 'spell' && ticked() && f.dataset.spdice || '';
      sumEl.hidden = !sd;
      sumEl.textContent = sd ? 'Крит: ' + sd.replace(/(\d+)к/g, function (m, n) { return n * 2 + 'к'; }) + ' вместо ' + sd : '';
      return;
    }
    var on = critOn(), aim = aimed(), max = on && MODE === 'max';
    cmBox.hidden = !max; cmInp.disabled = !max;
    if (max && !touched) cmInp.value = autoMax() || '';
    box.querySelectorAll('.part-cm').forEach(function (l) { l.hidden = !max; });
    var rolled = 0, mx = 0, any = false;
    function count(v, m) { if (v === '') return; any = true; rolled += Math.max(0, +v || 0); mx += Math.max(0, +m || 0); }
    count(f.amount.value, cmInp.value);
    f.querySelectorAll('.dmg-part, .atk-ad.on:not(.is-psn):not(.is-sv):not(.no-dice)').forEach(function (d) { count(d.querySelector('[name=part_n]').value, d.querySelector('[name=part_cm]').value); });
    sumEl.hidden = !(on && any) && !(max && aim && aim.vers);
    sumEl.textContent = '';
    if (on && any) {
      var b = document.createElement('b');
      b.textContent = MODE === 'double' ? rolled * 2 : rolled + mx;
      sumEl.append('Крит: ' + (MODE === 'double' ? rolled + ' × 2' : rolled + ' + ' + mx + ' (максимум костей)') + ' = ', b, ' урона');
    }
    if (max && aim && aim.vers && !touched) {
      var t = document.createElement('button'); t.type = 'button'; t.className = 'linkbtn small'; t.id = 'crit-vers';
      t.textContent = vers ? 'одной рукой: максимум ' + aim.max : 'двумя руками: максимум ' + aim.vers;
      t.onclick = function () { vers = !vers; crit(); schedule(); };
      sumEl.append(any ? ' ' : '', t);
    }
  }
  document.addEventListener('atk-info', function (e) { aim = e.detail && e.detail.crit || null; vers = touched = false; crit(); });

  function row(dt, hint, tag) {
    var d = document.createElement('div');
    d.className = 'dmg-part';
    if (tag) d.dataset.tag = tag;
    var kinds = Array.prototype.map.call(f.elements.dtype.options, function (o) { return o.value; }).filter(Boolean);
    if (dt && kinds.indexOf(dt) < 0) kinds.push(dt);
    d.className = 'dmg-part aw-eq';
    d.innerHTML = '<label class="aw-f n"><span></span><input name="part_n" type="number" min="0" inputmode="numeric" autocomplete="off" placeholder="—"></label>' +
      '<label class="aw-f n part-cm" hidden><span>Максимум костей</span><input name="part_cm" type="number" min="0" max="999" inputmode="numeric" placeholder="0"></label>' +
      '<label class="aw-f"><span>Вид урона</span><select name="part_dt" data-ps-fluid><option value="">не важен</option></select></label>' +
      '<button type="button" class="aw-rm dmg-part-x" aria-label="Убрать этот урон">' + window.ic('u-close') + '</button>';
    var ks = d.querySelector('select'); kinds.forEach(function (k) { var o = document.createElement('option'); o.value = o.textContent = k; ks.appendChild(o); });
    box.appendChild(d);
    if (dt) ks.value = dt;
    d.querySelector('label span').textContent = hint ? (/^\d/.test(hint) ? 'Выпало на ' : '') + hint : 'Ещё урона';
    var cm = tag ? diceMax(hint) : aimed() && manualRows().length === 1 ? aim.extra : 0;      // «+ ещё вид» забирает кости второго вида у основного урона
    if (cm) d.querySelector('input[name=part_cm]').value = cm;
    crit(); said();
    if (!tag) d.querySelector('input').focus();
    return d;
  }
  function said() { document.dispatchEvent(new CustomEvent('damage-parts')); }
  add.addEventListener('click', function () { row(); });
  // программно: окно действия добавляет строку урона своей добавки и убирает её по метке
  window.DamageParts = {
    add: function (dt, hint, tag) { var d = row(dt, hint, tag); return d; },
    drop: function (tag) { box.querySelectorAll('.dmg-part').forEach(function (d) { if (d.dataset.tag && (d.dataset.tag === tag || d.dataset.tag.indexOf(tag + ':') === 0)) d.remove(); }); crit(); schedule(); },
    clear: function () { box.innerHTML = ''; touched = vers = false; crit(); clear(); },
    crit: function () { crit(); schedule(); },
    max: function (t) { return diceMax(t); },        // максимум костей добавки — для крита «кости + максимум» (attack.js)
    // из окна броска по тексту (dice-text.js): максимум костей вписан вместе с числом
    critMax: function (n) { if (cmInp) { cmInp.value = n; touched = true; } crit(); schedule(); }
  };
  box.addEventListener('click', function (e) { var x = e.target.closest('.dmg-part-x'); if (x) { x.closest('.dmg-part').remove(); crit(); schedule(); said(); } });

  function clear() { f.querySelectorAll('.dmg-calc').forEach(function (s) { s.remove(); }); }
  function preview() {
    if (!url) return;
    var eff = f.querySelector('input[name=effect]:checked');
    if (!eff || eff.value !== 'damage' || (f.hitmod && f.hitmod.value)) { clear(); return; }
    var fd = new FormData(f), my = ++seq;
    if (!fd.getAll('target').length) { clear(); return; }
    fd.set('src_sel', window.actSrcNow ? window.actSrcNow() : '');
    fetch(url, {method: 'POST', body: fd, credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}})
      .then(function (r) { return r.json(); }).then(function (j) {
        if (my !== seq || !j.ok) return;
        clear();
        Object.keys(j.rows).forEach(function (k) {
          var r = j.rows[k], tr = Array.prototype.filter.call(f.querySelectorAll('.target-row'), function (i) { return i.dataset.k === k; })[0];
          if (!tr || (!r.changed && fd.getAll('part_n').filter(Boolean).length === 0)) return;
          var s = document.createElement('small'); s.className = 'dmg-calc' + (r.changed ? ' changed' : ''); s.textContent = 'Урон: ' + r.text;
          tr.appendChild(s);
        });
        said();
      }).catch(function () {});
  }
  function schedule() { clearTimeout(timer); timer = setTimeout(preview, 350); }
  f.addEventListener('input', function (e) {
    if (e.target === cmInp) touched = true;
    if (/^(amount|crit|part_)/.test(e.target.name || '')) crit();
    if (/^(amount|crit_max|dtype|part_|amt_|half_)/.test(e.target.name || '')) schedule();
  });
  f.addEventListener('change', function (e) {
    if (e.target.name === 'type' || /^src-/.test(e.target.id || '')) touched = vers = false;       // другой источник — другой максимум
    if (/^(crit|effect|type|slot|cast_way)$/.test(e.target.name || '') || /^src-/.test(e.target.id || '')) setTimeout(crit, 0);
  });
  f.addEventListener('change', function (e) { if (/^(target|effect|hitmod|type|crit|half_)/.test(e.target.name || '') || /^src-/.test(e.target.id || '')) schedule(); });
})();
