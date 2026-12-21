/* Атаки толпы (Руководство Мастера): Мастер выбирает толпу, атаку, сколько бьют и цель — сайт считает попадания.
   Сервер: POST /campaign/<cid>/mob (turntables/mob_attack.py). Видно только Мастеру. */
(function () {
  'use strict';
  function csrf() { var i = document.querySelector('input[name=csrf_token]'); return (window.LIVE && window.LIVE.csrf) || (i && i.value) || ''; }
  function fit(box) {
    var o = box.querySelector('[data-mob-atk]'), n = box.querySelector('[data-mob-n]');
    var opt = o && o.selectedOptions[0];
    if (!opt || !n) return;
    var max = +opt.dataset.max || 1;
    if (+n.max !== max) { n.max = max; n.value = max; }
    else if (+n.value > max) n.value = max;
  }
  document.addEventListener('change', function (e) {
    if (e.target.matches && e.target.matches('[data-mob-atk]')) fit(e.target.closest('.mob-attack'));
  });
  document.addEventListener('click', function (e) {
    var b = e.target.closest && e.target.closest('[data-mob-go]');
    if (!b) return;
    var box = b.closest('.mob-attack'), out = box.querySelector('.mob-out');
    var o = box.querySelector('[data-mob-atk]'), opt = o.selectedOptions[0];
    var fd = new FormData();
    fd.set('csrf_token', csrf());
    fd.set('group', opt ? opt.dataset.group : '');
    fd.set('attack', o.value);
    fd.set('n', box.querySelector('[data-mob-n]').value);
    fd.set('target', box.querySelector('[data-mob-target]').value);
    b.disabled = true;
    fetch(box.dataset.mobUrl, { method: 'POST', body: fd, credentials: 'same-origin' })
      .then(function (r) { return r.json(); })
      .then(function (d) {
        out.hidden = false;
        out.textContent = '';
        if (!d.ok) { out.textContent = d.error || 'Не вышло.'; return; }
        var head = document.createElement('strong');
        head.textContent = d.target + ' (КД ' + d.ac + '): ' + d.text;
        out.appendChild(head);
        [d.note, d.dmg].forEach(function (t) {
          if (!t) return;
          var s = document.createElement('span'); s.textContent = t; out.appendChild(s);
        });
      })
      .catch(function () { out.hidden = false; out.textContent = 'Нет связи с сайтом.'; })
      .then(function () { b.disabled = false; });
  });
})();
