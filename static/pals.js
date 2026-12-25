/* Напарники (turntables/sidekicks.py): окно «Сделать напарником» и счётчики выбора на листе.
   Окно открывает [data-pal-open=адрес формы]; каждый выбор уходит на сервер, форма приходит заново — числа считает только он. */
(function () {
  'use strict';
  var dlg = null, run = 0;

  function box() {
    if (dlg) return dlg;
    dlg = document.createElement('dialog');
    dlg.className = 'modal pal-dlg';
    dlg.setAttribute('aria-labelledby', 'pal-dlg-t');
    document.body.appendChild(dlg);
    return dlg;
  }
  function fill(html) {                            // раскрытое, прокрутка и фокус остаются на месте
    var open = [].map.call(dlg.querySelectorAll('[data-pal-keep][open]'), function (d) { return d.dataset.palKeep; });
    var act = document.activeElement, name = act && dlg.contains(act) ? act.name : '', val = name ? act.value : '', top = dlg.scrollTop;
    dlg.innerHTML = html;
    open.forEach(function (k) { var d = dlg.querySelector('[data-pal-keep="' + k + '"]'); if (d) d.open = true; });
    dlg.scrollTop = top;
    if (name) {
      var all = [].filter.call(dlg.querySelectorAll('[name="' + name + '"]'), function (x) { return x.type !== 'hidden'; });
      var f = all.filter(function (x) { return x.value === val; })[0] || all[0];
      if (f) f.focus({preventScroll: true});
    }
    limits(dlg);
  }
  function ask(url, body) {
    var n = ++run;
    return fetch(url, {method: body ? 'POST' : 'GET', body: body || undefined, credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}})
      .then(function (r) { if (!r.ok) throw new Error(r.status); return r.text(); })
      .then(function (t) { if (n === run) fill(t); });
  }
  function fail(text) {
    var e = dlg && dlg.querySelector('[data-pal-err]');
    if (e) { e.textContent = text; e.hidden = false; e.scrollIntoView({block: 'nearest'}); }
  }

  /* «выбрано N из M»: лишнее не нажать */
  function limits(root) {
    root.querySelectorAll('[data-pal-max]').forEach(function (b) {
      var max = +b.dataset.palMax, all = [].slice.call(b.querySelectorAll('input[type=checkbox]')), on = all.filter(function (x) { return x.checked; });
      all.forEach(function (x) { x.disabled = !x.checked && on.length >= max; });
      var c = b.dataset.palName && document.querySelector('[data-pal-count="' + b.dataset.palName + '"]');
      if (c) { c.textContent = on.length + ' из ' + max; c.classList.toggle('ok', on.length === max); }
      if (b.dataset.palBody) {
        var sum = root.querySelector('[data-pal-keep="' + b.dataset.palBody + '"] [data-pal-sum]');
        if (sum) sum.textContent = on.length + ' из ' + max + (on.length ? ': ' + on.map(function (x) { return x.parentNode.textContent.trim(); }).join(', ') : '');
      }
    });
  }

  document.addEventListener('click', function (e) {
    var b = e.target.closest('[data-pal-open]');
    if (!b) return;
    e.preventDefault();
    box().innerHTML = '';
    ask(b.dataset.palOpen).then(function () { if (!dlg.open) dlg.showModal(); }, function () { location.reload(); });
  });
  function again(f) { ask(f.dataset.palForm, new FormData(f)).catch(function () { fail('Не получилось посчитать. Проверьте связь и попробуйте ещё раз.'); }); }
  document.addEventListener('change', function (e) {
    var f = e.target.closest('form[data-pal-form]');
    if (f) {
      if (e.target.name === 'skills') return limits(dlg);          // навыки чисел в окне не меняют
      if (e.target.name === 'name' || e.target.name === 'pick' || e.target.name === 'show') return;
      again(f);
    } else if (e.target.closest('[data-pal-up]')) limits(e.target.closest('[data-pal-up]'));
  });
  document.addEventListener('suggest-pick', function (e) { var f = e.target.closest('form[data-pal-form]'); if (f && e.target.name === 'pick') again(f); });
  document.addEventListener('submit', function (e) {
    var f = e.target.closest('form[data-pal-form]');
    if (!f) return;
    e.preventDefault();
    fetch(f.action, {method: 'POST', body: new FormData(f), credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}})
      .then(function (r) { return r.json(); })
      .then(function (j) { if (j.ok) location.href = j.url; else fail(j.error); })
      .catch(function () { fail('Не сохранилось. Проверьте связь и попробуйте ещё раз.'); });
  });
  document.querySelectorAll('[data-pal-up]').forEach(limits);
})();
