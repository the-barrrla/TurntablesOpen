/* Метамагия в окне «Действие» (turntables/metamagic.py): под заклинанием — плашки вариантов, которые ему подходят.
   К заклинанию один вариант, «Усиленное» и «Ищущее» — вместе с любым. Цена «Удвоенного» — круг ячейки. Списывает и считает сервер. */
(function () {
  var f = document.getElementById('action-form'), box = document.getElementById('mm'); if (!f || !box) return;
  var left = +box.dataset.left, spell = null, pact = 0, held = 0;
  var opts = Array.prototype.slice.call(box.querySelectorAll('input[name=mm]')), does = document.getElementById('mm-does');
  var high = document.getElementById('mm_high'), dt = document.getElementById('mm_dt');
  function level() { var v = (document.getElementById('slot') || {}).value || ''; return /^\d$/.test(v) ? +v : v === 'pact' ? pact : held || (spell ? spell.level : 0); }
  function cost(i) { return +i.dataset.cost || Math.max(1, level()); }
  function on(key) { return opts.some(function (i) { return i.value === key && i.checked; }); }
  function econ(from, to) {
    var cur = f.querySelector('input[name=econ]:checked'), el = f.querySelector('input[name=econ][value=' + to + ']');
    if (cur && cur.value === from && el) { el.checked = true; el.dispatchEvent(new Event('change', {bubbles: true})); }
  }
  function targets() {
    var seen = {};          // кого задел взрыв «Ледяного кинжала», тоже спасается
    return Array.prototype.filter.call(f.querySelectorAll('input[name=target]:checked, #aw-boom:not(:disabled) input[name=boom_t]:checked'), function (i) { return !i.disabled && !seen[i.value] && (seen[i.value] = 1); });
  }
  function name(i) { return (i.dataset.name || i.closest('label').textContent).replace(/\s+/g, ' ').trim(); }
  function field(id, sel, show) { document.getElementById(id).hidden = !show; sel.disabled = !show; }
  function sync() {
    var spent = 0;
    opts.forEach(function (i) { if (i.checked) spent += cost(i); });
    var said = [];
    opts.forEach(function (i) {
      var n = cost(i);
      i.closest('label').querySelector('.mm-cost').textContent = n + ' ед.';
      i.disabled = !i.checked && n > left - spent + (i.dataset.beside ? 0 : opts.reduce(function (s, x) { return s + (x.checked && !x.dataset.beside ? cost(x) : 0); }, 0));
      if (i.checked) said.push(i.dataset.does);
    });
    var t = targets();
    if (on('twinned') && t.length !== 2) said.push('Отметьте две цели.');
    does.hidden = !said.length; does.textContent = said.join(' ');
    var was = high.value;
    high.innerHTML = '';
    t.forEach(function (i) { var o = document.createElement('option'); o.value = i.value; o.textContent = name(i); high.appendChild(o); });
    if (t.some(function (i) { return i.value === was; })) high.value = was;
    else { var foe = t.filter(function (i) { return i.value.indexOf('pc:') !== 0; })[0]; if (foe) high.value = foe.value; }
    field('mm-high-field', high, on('heightened') && t.length > 1);
    field('mm-dt-field', dt, on('transmuted'));
  }
  function pick(d) {
    var s = d.spell, other = s !== spell;
    spell = s; pact = d.pact || 0; held = d.held || 0;
    var fit = s && !s.ritual_only ? s.mm || [] : [];
    opts.forEach(function (i) {
      var yes = fit.indexOf(i.value) >= 0;
      if (other || !yes) i.checked = false;
      i.closest('label').hidden = !yes;
    });
    box.hidden = !fit.length || !opts.some(function (i) { return !i.closest('label').hidden; });
    if (other && dt.options.length) Array.prototype.some.call(dt.options, function (o) { if (o.dataset.ru === (f.dtype || {}).value) return false; dt.value = o.value; return true; });
    sync();
  }
  document.addEventListener('spell-pick', function (e) { pick(e.detail); });
  if (f.spellPick) pick(f.spellPick);        // заклинание выбрали раньше, чем загрузился этот файл
  f.addEventListener('change', function (e) {
    var i = e.target;
    if (i.name === 'mm') {
      if (i.checked && !i.dataset.beside) opts.forEach(function (x) { if (x !== i && !x.dataset.beside && x.checked) { x.checked = false; if (x.value === 'quickened') econ('bonus', 'action'); } });
      if (i.value === 'quickened') { if (i.checked) econ('action', 'bonus'); else econ('bonus', 'action'); }
      sync();
    } else if (i.name === 'target' || i.name === 'boom_t' || i.id === 'slot') sync();
  });
})();
