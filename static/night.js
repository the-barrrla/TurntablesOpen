/* Долгий отдых у Мастера (templates/_night.html).
   «Отдых прерван»: часы кнопками «−» и «+», не меньше уже прошедших и не больше восьми.
   «Ночлег»: сколько спишется и что делать с теми, кому не хватает. Считает и проверяет всё ещё раз сервер (turntables/lodging.py). */
(function () {
  'use strict';
  document.addEventListener('click', function (e) {
    var b = e.target.closest && e.target.closest('[data-night-step]'); if (!b) return;
    var inp = b.parentNode.querySelector('input'), n = parseFloat(String(inp.value).replace(',', '.')) || 0;
    inp.value = Math.max(+inp.min, Math.min(+inp.max, n + +b.dataset.nightStep));
  });

  var kept = {};           // выбор по герою переживает перерисовку
  function esc(s) { var d = document.createElement('div'); d.textContent = s; return d.innerHTML.replace(/"/g, '&quot;'); }
  function money(cp) {
    var out = [];
    [[100, 'зм'], [10, 'см'], [1, 'мм']].forEach(function (u) { var n = Math.floor(cp / u[0]); cp -= n * u[0]; if (n) out.push(n + ' ' + u[1]); });
    return out.join(' ') || '0 зм';
  }
  function plan() {                                       // скрытое поле часов не должно мешать отправке спокойного или короткого отдыха
    var form = document.querySelector('#rest-dialog form'); if (!form || !form.elements.hours) return;
    form.elements.hours.disabled = form.elements.kind.value !== 'long' || form.elements.night.value === 'calm';
  }
  function lodge() {
    var box = document.querySelector('.night-lodge'); if (!box) return;
    var form = box.closest('form'), data = JSON.parse(box.dataset.lodge), id = form.elements.lodging.value, sum = box.querySelector('.lodge-sum'), short = box.querySelector('.lodge-short');
    var level = data.levels.filter(function (l) { return l.id === id; })[0], aristo = box.querySelector('.lodge-aristo');
    aristo.hidden = id !== 'aristo';
    if (!level) { sum.textContent = ''; short.textContent = ''; return; }
    var price = id === 'aristo' ? Math.max(level.cp, (parseInt(form.elements.aristo_gp.value, 10) || 0) * 100) : level.cp;
    var on = {}; form.querySelectorAll('input[name=pc]:checked').forEach(function (i) { on[i.value] = 1; });
    var guests = data.heroes.filter(function (h) { return on[h.id]; }), paid = guests.filter(function (h) { return h.paid; });
    var due = guests.filter(function (h) { return !h.paid; }), poor = due.filter(function (h) { return h.cp < price; });
    var parts = [];
    if (price && due.length > poor.length) parts.push('Спишется по ' + money(price) + ': ' + due.filter(function (h) { return h.cp >= price; }).map(function (h) { return h.n; }).join(', '));
    if (paid.length) parts.push('Эта ночь уже оплачена: ' + paid.map(function (h) { return h.n; }).join(', '));
    var html = poor.map(function (h) {
      var opts = data.levels.filter(function (l) { return l.cp <= h.cp && l.cp < price; }).reverse().map(function (l) { return ['lvl:' + l.id, l.n + ', ' + l.price]; });
      data.heroes.forEach(function (p) { if (p.id !== h.id && p.cp >= price) opts.push(['pc:' + p.id, 'Платит ' + p.n]); });
      opts.push(['free', level.n + ', бесплатно']);
      var cur = opts.some(function (o) { return o[0] === kept[h.id]; }) ? kept[h.id] : opts[0][0];
      return '<label class="lodge-f"><span>' + esc(h.n) + ' <span class="muted">есть ' + money(h.cp) + '</span></span><select name="pay_' + h.id + '">' + opts.map(function (o) {
        return '<option value="' + o[0] + '"' + (o[0] === cur ? ' selected' : '') + '>' + esc(o[1]) + '</option>';
      }).join('') + '</select></label>';
    }).join('');
    html = html ? '<b class="small">Не хватает монет</b><div class="lodge-fields">' + html + '</div>' : '';
    var same = html.replace(/ selected/g, '');          // сменился только выбор — списки не пересобираем, фокус остаётся
    if (short.dataset.html !== same) { short.dataset.html = same; short.innerHTML = html; }
    // кто платит за других — хватит ли ему на всех
    var bill = {}, bad = false;
    short.querySelectorAll('select').forEach(function (s) { if (s.value.indexOf('pc:') === 0) bill[s.value.slice(3)] = (bill[s.value.slice(3)] || 0) + price; });
    data.heroes.forEach(function (h) {
      if (!bill[h.id]) return;
      var all = bill[h.id] + (on[h.id] && !h.paid ? price : 0), lack = all > h.cp;
      parts.push(h.n + ': всего ' + money(all) + (lack ? ', а есть ' + money(h.cp) : '')); bad = bad || lack;
    });
    sum.textContent = parts.join('. '); sum.classList.toggle('bad', bad);
  }
  document.addEventListener('change', function (e) {
    var form = e.target.closest && e.target.closest('#rest-dialog form'); if (!form) return;
    if (/^pay_/.test(e.target.name)) kept[e.target.name.slice(4)] = e.target.value;
    plan(); lodge();
  });
  document.addEventListener('input', function (e) { if (e.target.name === 'aristo_gp') lodge(); });
  if (location.hash === '#rest-long') window.addEventListener('load', function () {        // «Встать лагерем» в дороге (static/journey.js)
    var b = document.querySelector('[data-dialog=rest-dialog]:not(:disabled)'), r = document.querySelector('#rest-dialog input[name=kind][value=long]');
    try { history.replaceState(null, '', location.pathname + location.search); } catch (e) { /* ничего */ }
    if (!b || !r) return;
    r.checked = true; b.click(); r.dispatchEvent(new Event('change', {bubbles: true}));
  });
  document.addEventListener('click', function (e) { if (e.target.closest && e.target.closest('[data-dialog=rest-dialog]')) { plan(); lodge(); } });
})();
