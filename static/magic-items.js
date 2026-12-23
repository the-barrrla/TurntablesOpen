/* Карточка магического предмета у Мастера, «Выдать герою» (templates/_magic_give.html): вариант и основа складываются
   в готовое название. Карточку подгружает static/reference.js, поэтому события ловятся на документе. */
(function () {
  'use strict';
  function sync(box) {
    var data = box.querySelector('[data-mg-names]');
    if (!data) return;
    var names = JSON.parse(data.textContent);
    var key = box.querySelector('[data-mg-v]').value + '|' + box.querySelector('[data-mg-b]').value;
    var name = names[key] || box.querySelector('[data-mg-name]').value;
    box.querySelector('[data-mg-name]').value = name;
    box.querySelector('[data-mg-line]').textContent = name;
    box.querySelector('[data-mg-shown]').hidden = !box.querySelector('[data-mg-unid]').checked;
  }
  document.addEventListener('change', function (e) {
    var box = e.target.closest && e.target.closest('[data-mg-give]');
    if (box) sync(box);
  });
})();
