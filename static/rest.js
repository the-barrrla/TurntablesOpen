/* Отдых с выбором (turntables/resources_plus.py, раздел 23, 1.21): «Магическое / Естественное восстановление» в окне короткого отдыха.
   Сумма кругов выбранных ячеек — не выше предела (data-limit); ячейка, которая не поместится, — серым с причиной; «Вернуть ячейки» — только с выбором. */
(function () {
  'use strict';
  // у мультикласса (волшебник и друид Круга земли) восстановлений два — каждая форма считает свою сумму
  document.querySelectorAll('.rest-recover').forEach(function (f) {
  var lim = +f.dataset.limit, sumEl = f.querySelector('.rr-sum'), go = f.querySelector('.rr-go');
  function update() {
    var sum = 0;
    f.querySelectorAll('.rr-slot:checked').forEach(function (i) { sum += +i.value; });
    sumEl.textContent = sum;
    var over = sum > lim;
    sumEl.classList.toggle('bad', over);
    if (go) go.disabled = over || !sum;
    f.querySelectorAll('.rr-slot:not(:checked)').forEach(function (i) {
      i.disabled = sum + +i.value > lim;
      var l = i.closest('label'); if (l) l.title = i.disabled ? 'Не поместится: выбрано ' + sum + ' из ' + lim + ' кругов' : '';
    });
  }
  f.addEventListener('change', update);
  update();
  });
})();
