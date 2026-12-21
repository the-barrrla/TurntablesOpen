/* «Новая глава» — окно «Начать сессию» (templates/party.html): кнопка «Показать на телевизоре».
   Отправляет то, что сейчас вписано в окне (название, глава, дата в мире, эпиграф), — сцена играет только на телевизоре,
   ничего не сохраняется и сессия не начинается. Сервер — turntables/chapter.py, сама сцена — static/fx-moments.js. */
(function () {
  'use strict';
  document.addEventListener('click', function (e) {
    var b = e.target.closest && e.target.closest('[data-chapter-preview]');
    if (!b) return;
    var form = b.closest('form'), state = form && form.querySelector('[data-chapter-state]');
    if (!form) return;
    var fd = new FormData();
    ['csrf_token', 'number', 'title', 'chapter', 'world_date', 'epigraph'].forEach(function (k) { if (form[k]) fd.set(k, form[k].value); });
    var say = function (t) { if (state) state.textContent = t; };
    b.disabled = true; say('Отправляю…');
    fetch(b.dataset.chapterPreview, {method: 'POST', body: fd, credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}})
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (j) { say(j && j.ok ? 'Показано на телевизоре. Если его экран открыт, сцена начнётся через пару секунд.' : 'Не получилось — попробуйте ещё раз.'); })
      .catch(function () { say('Нет связи — попробуйте ещё раз.'); })
      .then(function () { b.disabled = false; });
  });
  // «Начать с ритуала сбора»: пульт сбора — в новой вкладке, эта остаётся в «Отряде»; сессия начнётся, когда отряд собран
  document.addEventListener('submit', function (e) {
    var form = e.target, box = form.querySelector && form.querySelector('[data-ritual-start]');
    if (!box) return;
    form.target = box.checked ? '_blank' : '';
    if (box.checked) {
      var dlg = form.closest('dialog');
      setTimeout(function () { if (dlg && dlg.open) dlg.close(); }, 0);
    }
  });
})();
