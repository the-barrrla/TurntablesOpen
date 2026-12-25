/* Поле: видео-карта — вода течёт, огонь горит. Видео лежит поверх картинки поля, под сеткой, туманом
   и фишками, идёт по кругу без звука. Пока оно грузится, а также при «меньше движения» на экране остаётся картинка.
   Подключается из static/vtt.js после тумана: туман должен лечь раньше видео. Сервер — turntables/vtt_video.py.
   У Мастера — окно «Видео поля» (⋯). */
(function () {
  'use strict';
  var KEY = 'vttVideoOff';
  function off() { try { return localStorage.getItem(KEY) === '1'; } catch (e) { return false; } }

  window.VTTVideo = function (api) {
    var S = api.S, map = api.map, root = api.root, U = api.urls, esc = api.esc, toast = api.toast;
    var GM = api.mode === 'gm' && root.dataset.as !== 'tv', el = null, cur = '', bad = '', again = null;

    function want() { var u = ((S.field || {}).src || {}).video || ''; return u && u !== bad && !api.reduced() && !off() ? u : ''; }
    function drop() { clearTimeout(again); if (!el) return; var v = el; el = null; v.pause(); v.removeAttribute('src'); v.load(); v.remove(); }
    function play() { if (!el || document.hidden) return; var p = el.play(); if (p && p.catch) p.catch(function () {}); }      // не разрешили — остаётся картинка
    /* туман на ТВ размыт и у самой кромки карты полупрозрачен: по краю видео прячем, там остаются открытые плитки картинки */
    function edge() {
      if (!el) return;
      var mode = (S.fog || {}).mode || 'none', px = api.grid().px;
      el.style.clipPath = GM || mode === 'none' ? '' : 'inset(' + Math.ceil(px * (mode === 'manual' ? .6 : .25)) + 'px)';
    }
    function apply() {
      var u = want(); if (u === cur) return edge(); cur = u; drop(); if (!u) return;
      var v = el = document.createElement('video');
      v.className = 'vtt-video'; v.setAttribute('aria-hidden', 'true'); v.setAttribute('playsinline', ''); v.setAttribute('muted', '');
      v.muted = v.defaultMuted = v.loop = v.playsInline = true; v.preload = 'auto'; v.disablePictureInPicture = true; v.disableRemotePlayback = true; v.tabIndex = -1;
      v.addEventListener('playing', function () { v.classList.add('on'); });
      v.addEventListener('error', function () {
        if (v !== el) return;
        var code = (v.error || {}).code;
        drop(); cur = '';
        if (code === 3 || code === 4) { bad = u; if (GM) toast('error', 'Этот браузер не показывает видео поля, осталась картинка.'); }
        else again = setTimeout(apply, 5000);                  // пропала связь — попробуем ещё
      });
      map.insertBefore(v, map.querySelector('.vtt-grid'));
      edge(); v.src = u; play();
    }
    document.addEventListener('visibilitychange', function () { if (el) { if (document.hidden) el.pause(); else play(); } });
    document.addEventListener('pointerdown', function () { if (el && el.paused) play(); }, {passive: true});
    api.on('field', apply); api.on('state', apply);
    apply();
    if (!GM) return;

    /* ---------- окно «Видео поля» ---------- */
    var dlg = null;
    function mb(n) { return n >= 1e7 ? Math.round(n / 1048576) + ' МБ' : (n / 1048576).toFixed(1).replace('.', ',') + ' МБ'; }
    function fill() {
      if (!dlg) return;
      var has = !!(S.field.src || {}).video, i = S.field.video || {};
      dlg.querySelector('[data-vv-now]').innerHTML = has ? '<b>' + esc(i.name || 'Видео') + '</b><small>' + (i.w ? i.w + ' × ' + i.h + ' · ' : '') + (i.size ? mb(i.size) : '') + '</small>' : '<b>На поле картинка</b><small>видео нет</small>';
      dlg.querySelector('[data-vv-off]').hidden = !has;
      dlg.querySelector('[data-vv-go]').textContent = has ? 'Заменить видео' : 'Загрузить видео';
      dlg.querySelector('[data-vv-here]').checked = !off();
    }
    function open() {
      if (!dlg) {
        dlg = document.createElement('dialog'); dlg.className = 'modal vtt-dlg'; dlg.id = 'vtt-video'; dlg.setAttribute('aria-labelledby', 'vtt-video-t');
        dlg.innerHTML = '<form method="dialog"><h2 id="vtt-video-t">Видео поля</h2>' +
          '<div class="vv-now"><span data-vv-now></span><button type="button" class="btn btn-ghost btn-small" data-vv-off>Убрать видео</button></div>' +
          '<input type="file" name="file" accept="video/mp4,video/webm,.m4v" hidden>' +
          '<label class="switch sw-line"><input type="checkbox" data-vv-here><span class="slider"></span> Показывать видео на этом устройстве</label>' +
          '<ul class="vtt-muted"><li>Файл mp4 или webm, до 150 МБ.</li><li>Видео идёт по кругу без звука. Сетка, стены и туман остаются.</li><li>Под туманом видео видно вам и на ТВ, у игроков неподвижная картинка: файл выдал бы закрытые комнаты.</li></ul>' +
          '<div class="foot"><button type="button" class="btn btn-ghost" data-close-dialog>Закрыть</button><button type="button" class="btn" data-vv-go>Загрузить видео</button></div></form>';
        root.appendChild(dlg);
        var fm = dlg.querySelector('form'), go = dlg.querySelector('[data-vv-go]');
        go.addEventListener('click', function () { fm.file.click(); });
        fm.file.addEventListener('change', function () {
          var file = fm.file.files[0]; if (!file) return;
          var fd = new FormData(); fd.append('file', file); fd.append('csrf_token', root.dataset.csrf); fd.append('since', S.rev);
          window.vttUpload(U.video, fd, go).then(function (j) {
            fm.file.value = '';
            if (j.ok) { bad = ''; api.take(j); toast('ok', 'Видео поля загружено.'); dlg.close(); } else toast('error', j.error || 'Не получилось загрузить видео.');
            fill();
          });
        });
        dlg.querySelector('[data-vv-off]').addEventListener('click', function () { api.post(U.video, {off: '1'}).then(function (j) { if (j && j.ok) { toast('ok', 'Видео убрано, осталась картинка поля.'); fill(); } }); });
        dlg.querySelector('[data-vv-here]').addEventListener('change', function () { try { localStorage.setItem(KEY, this.checked ? '0' : '1'); } catch (e) { /* только до перезагрузки */ } bad = ''; apply(); });
      }
      fill(); dlg.showModal();
    }
    api.on('field', fill);
    root.addEventListener('click', function (e) { var b = e.target.closest('[data-vtt-menu=video]'); if (b) { var d = b.closest('details'); if (d) d.open = false; open(); } });
  };
})();
