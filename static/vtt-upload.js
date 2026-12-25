/* Загрузка больших файлов поля с процентами на кнопке: видео-карта (static/vtt-video.js) и окно «Новое поле» (templates/vtt_fields.html). */
(function () {
  'use strict';
  /* url, FormData, кнопка → Promise({ok, …}); ошибка связи — {ok: false, error} */
  window.vttUpload = function (url, fd, btn) {
    var was = btn ? btn.textContent : '';
    function say(t) { if (btn) { btn.textContent = t; btn.setAttribute('aria-live', 'polite'); } }
    return new Promise(function (done) {
      var x = new XMLHttpRequest();
      function end(j) { if (btn) { btn.disabled = false; btn.textContent = was; } done(j); }
      if (btn) btn.disabled = true;
      say('Загружаю…');
      x.open('POST', url); x.setRequestHeader('X-Requested-With', 'fetch');
      x.upload.onprogress = function (e) { if (e.lengthComputable && e.total) { var p = Math.floor(100 * e.loaded / e.total); say(p < 100 ? 'Загружаю ' + p + ' %' : 'Читаю файл…'); } };
      x.upload.onload = function () { say('Читаю файл…'); };
      x.onload = function () {
        var j = null; try { j = JSON.parse(x.responseText); } catch (e) { /* страница ошибки */ }
        end(j || {ok: false, error: x.status === 413 ? 'Файл слишком большой.' : 'Не получилось загрузить файл.'});
      };
      x.onerror = function () { end({ok: false, error: 'Не получилось загрузить файл. Проверьте связь.'}); };
      x.send(fd);
    });
  };
  document.addEventListener('submit', function (e) {          // «Новое поле»: файл едет с процентами, ошибка остаётся в окне
    var f = e.target; if (!f.matches || !f.matches('form[data-vtt-upload]') || e.defaultPrevented) return;
    e.preventDefault();
    var btn = f.querySelector('button.btn:not([type=button])');
    window.vttUpload(f.action, new FormData(f), btn).then(function (j) {
      if (j.ok) { location.href = j.url; return; }
      if (window.Toast) window.Toast.error(j.error); else alert(j.error);
    });
  });
})();
