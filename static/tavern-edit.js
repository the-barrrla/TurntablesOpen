/* Меню таверны у Мастера (templates/_tavern_rows.html): добавить и убрать строку. */
(function () {
  'use strict';
  var n = 1000;
  document.addEventListener('click', function (e) {
    var add = e.target.closest('[data-fdt-add]'), del = e.target.closest('[data-fdt-del]');
    if (del) return void del.closest('[data-fdt-row]').remove();
    if (!add) return;
    var f = add.closest('form'), box = f.querySelector('[data-fdt-rows]');
    box.insertAdjacentHTML('beforeend', f.querySelector('[data-fdt-new]').innerHTML.replace(/NEW/g, String(n++)));
    box.lastElementChild.querySelector('.fdt-n input').focus();
  });
})();
