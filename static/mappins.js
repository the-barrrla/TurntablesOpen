/* Метки с заметками на картах-раздатках. Кнопка «Метки» включает режим: нажатие на карту ставит метку, нажатие на метку открывает
   заметку в шторке (Map Peek). Метки хранятся с картой (/handout/<id>/pins), видны по настройке «для всех» или «только мне».
   Работает в окне материала у игрока (static/live.js) и на странице карты (templates/handout_map.html). Стили — static/mappins.css.
   Карта мира (static/campmap.js) зовёт MapPins.mount(img, 0, {world: true, url, button, list, hint, fly}): слой лежит в мире карты и
   нажатий не перехватывает, кнопка своя, а место новой метки отдаёт сама карта — вызовом tap({x, y}). */
(function () {
  'use strict';
  var esc = function (s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]; }); };
  var PIN = '<svg viewBox="0 0 24 32" aria-hidden="true"><path d="M12 31C12 31 2 19 2 11a10 10 0 0 1 20 0c0 8-10 20-10 20z"/></svg>';
  var sheet = null;
  function reduced() { return matchMedia('(prefers-reduced-motion: reduce)').matches || document.documentElement.classList.contains('fx-reduced'); }

  function closeSheet() { if (sheet) { var s = sheet; sheet = null; s.classList.add('out'); setTimeout(function () { s.remove(); }, reduced() ? 0 : 220); } }
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && sheet) { e.stopPropagation(); closeSheet(); } }, true);

  function mount(img, hid, opts) {
    if (img.dataset.mp) return;
    img.dataset.mp = '1';
    opts = opts || {};
    var host = img.parentNode;
    if (getComputedStyle(host).position === 'static') host.style.position = 'relative';
    var layer = document.createElement('div'); layer.className = 'mp-layer';
    if (opts.world) layer.classList.add('world');
    var bar = document.createElement('div'); bar.className = 'mp-bar';
    bar.innerHTML = '<button type="button" class="mp-add" aria-pressed="false">' + PIN + '<span>Метки</span></button>';
    host.appendChild(layer); if (!opts.world) host.appendChild(bar);
    var pins = [], adding = false, last = '', draft = null, url = opts.url || '/handout/' + hid + '/pins';

    function fit() {
      layer.style.left = img.offsetLeft + 'px'; layer.style.top = img.offsetTop + 'px';
      layer.style.width = img.offsetWidth + 'px'; layer.style.height = img.offsetHeight + 'px';
    }
    function render(list) {
      layer.innerHTML = '';
      list.forEach(function (p, i) {
        var b = document.createElement('button'); b.type = 'button';
        b.className = 'mp-pin ' + p.scope + (p.mine ? ' mine' : ''); b.style.left = (p.x * 100) + '%'; b.style.top = (p.y * 100) + '%';
        b.style.setProperty('--i', i); b.setAttribute('aria-label', 'Метка ' + (i + 1) + ': ' + p.text);
        b.innerHTML = PIN + '<i>' + (i + 1) + '</i>';
        if (opts.world) b.setAttribute('data-tip', p.author + '|' + p.text);
        b.addEventListener('click', function (e) { e.stopPropagation(); open(p, i); });
        layer.appendChild(b);
      });
      if (draft) {
        var g = document.createElement('span'); g.className = 'mp-pin ghost'; g.style.left = (draft.x * 100) + '%'; g.style.top = (draft.y * 100) + '%'; g.innerHTML = PIN;
        layer.appendChild(g);
      }
      if (opts.list) {
        opts.list.innerHTML = list.length ? list.map(function (p, i) {
          return '<li><button type="button" data-i="' + i + '"><b>' + (i + 1) + '</b><span><em>' + esc(p.author) + (p.scope === 'me' ? ' (только мне)' : '') + '</em>' + esc(p.text) + '</span></button></li>';
        }).join('') : '<li class="muted">Меток пока нет.</li>';
        opts.list.querySelectorAll('button[data-i]').forEach(function (b) { b.onclick = function () { var p = pins[+b.dataset.i]; if (opts.fly) opts.fly(p.x, p.y); open(p, +b.dataset.i); }; });
        if (opts.count) opts.count(list.length);
      }
    }
    function apply(j) { if (!j || !j.pins) return; var s = JSON.stringify(j.pins); if (s === last) return; last = s; pins = j.pins; render(pins); }
    function call(fd) {
      fd.set('csrf_token', (window.LIVE && LIVE.csrf) || '');
      return fetch(url, {method: 'POST', body: fd, credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}}).then(function (r) { return r.json(); });
    }
    function load() { fetch(url, {credentials: 'same-origin'}).then(function (r) { return r.ok ? r.json() : null; }).then(apply).catch(function () { /* ничего */ }); }

    /* ---------- шторка заметки (Map Peek) ---------- */
    function open(p, i) {
      closeSheet();
      var isNew = !p.id, editable = isNew || p.can_edit;
      sheet = document.createElement('div'); sheet.className = 'mp-sheet';
      sheet.innerHTML = '<div class="mp-grip"></div>' +
        '<h3>' + (isNew ? 'Новая метка' : 'Метка ' + (i + 1)) + '</h3>' +
        (isNew ? '' : '<p class="mp-meta">' + esc(p.author) + ', ' + esc(p.at) + (p.scope === 'me' ? ' (только автору и Мастеру)' : '') + '</p>') +
        (p.can_edit || isNew ? '<textarea maxlength="300" rows="3" placeholder="Что здесь…">' + esc(p.text || '') + '</textarea>' : '<p class="mp-text">' + esc(p.text) + '</p>') +
        ((isNew || p.can_scope) ? '<div class="mp-scope" role="group"><label><input type="radio" name="mpscope" value="all"' + (p.scope !== 'me' ? ' checked' : '') + '><span>Для всех</span></label>' +
          '<label><input type="radio" name="mpscope" value="me"' + (p.scope === 'me' ? ' checked' : '') + '><span>Только мне</span></label></div>' : '') +
        '<p class="mp-err" hidden></p><div class="mp-acts">' + (editable ? '<button type="button" class="btn btn-small mp-save">Сохранить</button>' : '') +
        (!isNew && (p.can_edit || p.can_del) ? '<button type="button" class="btn btn-small btn-danger mp-del">Удалить</button>' : '') +
        '<button type="button" class="btn btn-small btn-ghost mp-close">' + (editable ? 'Отмена' : 'Закрыть') + '</button></div>';
      document.body.appendChild(sheet);
      var ta = sheet.querySelector('textarea'); if (ta) setTimeout(function () { ta.focus({preventScroll: true}); }, 250);
      sheet.querySelector('.mp-close').onclick = function () { draft = null; render(pins); closeSheet(); };
      var err = sheet.querySelector('.mp-err');
      function done(j) {
        if (!j.ok) { err.textContent = j.error || 'Не получилось.'; err.hidden = false; return; }
        draft = null; last = ''; apply(j); closeSheet();
      }
      var save = sheet.querySelector('.mp-save');
      if (save) save.onclick = function () {
        var fd = new FormData(), sc = sheet.querySelector('input[name=mpscope]:checked');
        fd.set('action', isNew ? 'add' : 'edit'); fd.set('text', ta.value); fd.set('scope', sc ? sc.value : 'all');
        if (isNew) { fd.set('x', p.x); fd.set('y', p.y); } else fd.set('id', p.id);
        call(fd).then(done);
      };
      var del = sheet.querySelector('.mp-del');
      if (del) del.onclick = function () { var fd = new FormData(); fd.set('action', 'delete'); fd.set('id', p.id); call(fd).then(done); };
    }

    /* ---------- режим «ставлю метку» ---------- */
    var btn = opts.world ? opts.button : bar.querySelector('.mp-add');
    function mode(on) {
      adding = on; if (btn) btn.setAttribute('aria-pressed', on ? 'true' : 'false'); layer.classList.toggle('adding', on);
      if (opts.hint) opts.hint(on);
    }
    if (btn) btn.onclick = function () { mode(!adding); if (!adding) { draft = null; render(pins); } };
    function put(q) { draft = q; render(pins); open({x: q.x, y: q.y, scope: 'all', text: ''}, -1); mode(false); }
    layer.addEventListener('click', function (e) {
      if (!adding || e.target !== layer) return;
      var r = layer.getBoundingClientRect();
      put({x: Math.max(0, Math.min(1, (e.clientX - r.left) / r.width)), y: Math.max(0, Math.min(1, (e.clientY - r.top) / r.height))});
    });

    fit(); load();
    img.addEventListener('load', fit);
    if (window.ResizeObserver) new ResizeObserver(fit).observe(img);
    window.addEventListener('resize', fit);
    var timer = setInterval(function () {
      if (!img.isConnected) { clearInterval(timer); closeSheet(); return; }
      if (!document.hidden && !sheet) load();
    }, 6000);
    return {tap: function (q) { if (!adding) return false; put(q); return true; }};
  }
  window.MapPins = {mount: mount};

  function scan() {
    document.querySelectorAll('.ho-overlay[data-hid] .ho-media > img:not([data-mp])').forEach(function (img) {
      var hid = img.closest('.ho-overlay').dataset.hid; if (hid) mount(img, hid);
    });
    document.querySelectorAll('img.mp-img[data-hid]:not([data-mp])').forEach(function (img) {
      mount(img, img.dataset.hid, {list: document.querySelector('[data-mp-list]')});
    });
  }
  var t = 0;
  new MutationObserver(function () { clearTimeout(t); t = setTimeout(scan, 60); }).observe(document.documentElement, {childList: true, subtree: true});
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', scan); else scan();
})();
