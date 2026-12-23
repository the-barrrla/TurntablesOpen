/* Загрузка героя из LSS (templates/lss_import.html): «Новое для сайта» — «В справочник», «То же, что…» или
   «Только у героя». Выбор лежит в скрытом поле строки (форма создания, form="lss-create"); «То же, что…»
   открывает поле с подсказками (static/suggest.js, список — #lss-alias), подпись под названием меняется вместе с выбором. */
(function () {
  'use strict';
  document.addEventListener('click', function (e) {
    var b = e.target.closest('[data-unk-val]');
    if (!b) return;
    var row = b.closest('[data-unk-row]'), val = b.getAttribute('data-unk-val');
    if (!row) return;
    row.querySelector('[data-unk-pick]').value = val;
    row.querySelectorAll('[data-unk-val]').forEach(function (x) { x.setAttribute('aria-pressed', String(x === b)); });
    var to = row.querySelector('[data-unk-to]'), hint = row.querySelector('[data-unk-hint]');
    if (hint) hint.textContent = hint.getAttribute('data-hint-' + val) || '';
    if (!to) return;
    var was = !to.hidden;
    to.hidden = val !== 'alias';
    var inp = to.querySelector('input');
    if (val === 'alias' && !was && inp && !inp.value) inp.focus();
  });
  document.addEventListener('change', function (e) {      // «не хватает характеристик» — о той кампании, что была выбрана
    if (e.target.id !== 'lss-camp') return;
    document.querySelectorAll('[data-lss-level]').forEach(function (x) { x.hidden = x.getAttribute('data-lss-level') !== e.target.value; });   // стартовый уровень у каждой кампании свой
    var no = document.querySelector('[data-lss-refusal]');
    if (!no) return;
    no.hidden = no.getAttribute('data-lss-refusal') !== e.target.value;
    document.querySelector('[data-lss-go]').disabled = !no.hidden;
  });
})();
