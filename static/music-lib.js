/* Медиатека плеера (templates/music.html): вкладки и поиск, перетаскивание файлов, прослушивание,
   длина новых файлов (её узнаёт браузер), порядок треков и фон плейлиста, «Включить сейчас». */
(function () {
  'use strict';
  var doc = document, ML = window.ML || {};
  function $$(sel, root) { return Array.prototype.slice.call((root || doc).querySelectorAll(sel)); }
  function post(url, data) {
    var fd = new FormData(); fd.append('csrf_token', ML.csrf);
    Object.keys(data).forEach(function (k) { fd.append(k, data[k]); });
    return fetch(url, {method: 'POST', body: fd, credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}}).then(function (r) { return r.json(); });
  }
  function fmt(s) { s = Math.floor(s || 0); return Math.floor(s / 60) + ':' + ('0' + s % 60).slice(-2); }

  /* ---------- вкладки и поиск ---------- */
  var kind = (doc.querySelector('[data-ml-tab].active') || {dataset: {}}).dataset.mlTab || 'music', search = doc.querySelector('[data-ml-search]');
  function filter() {
    var q = (search.value || '').trim().toLowerCase();
    $$('.ml-track').forEach(function (d) { d.hidden = d.dataset.kind !== kind || (q && d.dataset.find.indexOf(q) < 0); });
    $$('.ml-empty').forEach(function (p) { p.hidden = p.dataset.kind !== kind || !!q; });
  }
  $$('[data-ml-tab]').forEach(function (b) {
    b.addEventListener('click', function () {
      kind = b.dataset.mlTab;
      $$('[data-ml-tab]').forEach(function (x) { x.classList.toggle('active', x === b); x.setAttribute('aria-selected', x === b); });
      var sel = doc.querySelector('[data-ml-drop] select[name=kind]'); if (sel) sel.value = kind;
      var imp = doc.querySelector('#ml-import [name=kind]'); if (imp) imp.value = kind;
      history.replaceState(null, '', '?kind=' + kind + location.hash);
      filter();
    });
  });
  if (search) search.addEventListener('input', filter);
  if (location.hash) { var open = doc.querySelector(location.hash); if (open && open.tagName === 'DETAILS') { open.open = true; if (open.dataset.kind && open.dataset.kind !== kind) { var tb = doc.querySelector('[data-ml-tab="' + open.dataset.kind + '"]'); if (tb) tb.click(); } } }

  /* ---------- загрузка: перетаскивание ---------- */
  var drop = doc.querySelector('[data-ml-drop]');
  if (drop) {
    var input = drop.querySelector('input[type=file]');
    ['dragenter', 'dragover'].forEach(function (ev) { drop.addEventListener(ev, function (e) { e.preventDefault(); drop.classList.add('over'); }); });
    ['dragleave', 'drop'].forEach(function (ev) { drop.addEventListener(ev, function () { drop.classList.remove('over'); }); });
    drop.addEventListener('drop', function (e) {
      e.preventDefault();
      if (!e.dataTransfer || !e.dataTransfer.files.length) return;
      input.files = e.dataTransfer.files;
      drop.requestSubmit ? drop.requestSubmit() : drop.submit();
    });
    drop.addEventListener('submit', function () { var b = drop.querySelector('[data-busy]'); if (b) { b.disabled = true; b.textContent = b.dataset.busy; } });
  }

  /* ---------- подтверждения ---------- */
  doc.addEventListener('click', function (e) {
    var b = e.target.closest('[data-confirm]');
    if (b && !confirm(b.dataset.confirm)) { e.preventDefault(); e.stopPropagation(); }
  }, true);

  /* ---------- послушать ---------- */
  var player = new Audio(), playing = null;
  function setIcon(btn, on) { btn.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="' + (on ? 'M7 5h3.5v14H7zM13.5 5H17v14h-3.5z' : 'M8 5l11 7-11 7z') + '"/></svg>'; }
  player.addEventListener('ended', function () { if (playing) setIcon(playing, false); playing = null; });
  $$('[data-ml-play]').forEach(function (b) {
    b.addEventListener('click', function (e) {
      e.preventDefault(); e.stopPropagation();
      if (playing === b) { player.pause(); setIcon(b, false); playing = null; return; }
      if (playing) setIcon(playing, false);
      player.src = b.dataset.mlPlay; player.play().catch(function () {});
      playing = b; setIcon(b, true);
    });
  });

  /* ---------- длина новых файлов ---------- */
  $$('[data-ml-dur]').forEach(function (el) {
    if (el.dataset.known) return;
    var a = new Audio(); a.preload = 'metadata';
    a.addEventListener('loadedmetadata', function () {
      if (!isFinite(a.duration) || !a.duration) return;
      el.textContent = fmt(a.duration);
      post('/music/track/' + el.dataset.mlDur + '/meta', {duration: a.duration.toFixed(2)});
      a.removeAttribute('src'); a.load();
    });
    a.addEventListener('error', function () { el.textContent = 'не читается'; el.title = 'Браузер не смог прочитать файл: возможно, формат не поддерживается.'; });
    a.src = el.dataset.src;
  });

  /* ---------- включить сейчас ---------- */
  function control(data) { return post('/music/control', data).then(function (j) { if (j && !j.ok && j.error) alert(j.error); return j; }); }
  $$('[data-ml-now]').forEach(function (b) {
    b.addEventListener('click', function () {
      var t = b.dataset.mlNow, k = b.dataset.kind;
      if (k === 'music') return control({action: 'play', pl: '', t: t});
      if (k === 'ambient') return control({action: 'layer', t: t, on: 1});
      return control({action: 'sfx', t: t});
    });
  });
  $$('[data-ml-pl]').forEach(function (b) {
    b.addEventListener('click', function (e) { e.preventDefault(); e.stopPropagation(); control({action: 'play', pl: b.dataset.mlPl}); });
  });
  var win = doc.querySelector('[data-ml-window]');
  if (win) win.addEventListener('click', function () { window.open('/music/window', 'tt-music', 'popup=yes,width=440,height=820'); });

  /* ---------- форма плейлиста: порядок треков и фон ---------- */
  var names = {}; (ML.tracks || []).forEach(function (t) { names[t.id] = t.name; });
  $$('[data-ml-plform]').forEach(function (form) {
    var hidden = form.querySelector('[data-ml-tracks]'), list = form.querySelector('[data-ml-order]'), add = form.querySelector('[data-ml-add]');
    function sync() { hidden.value = JSON.stringify($$('li[data-id]', list).map(function (li) { return +li.dataset.id; })); }
    function row(id) {
      var li = doc.createElement('li'); li.dataset.id = id;
      li.innerHTML = '<span></span><button type="button" data-ml-up aria-label="Выше">↑</button><button type="button" data-ml-down aria-label="Ниже">↓</button><button type="button" data-ml-rm aria-label="Убрать">✕</button>';
      li.firstChild.textContent = names[id] || '…';
      return li;
    }
    list.addEventListener('click', function (e) {
      var b = e.target.closest('button'), li = b && b.closest('li'); if (!li) return;
      if (b.hasAttribute('data-ml-rm')) li.remove();
      else if (b.hasAttribute('data-ml-up') && li.previousElementSibling && li.previousElementSibling.dataset.id) list.insertBefore(li, li.previousElementSibling);
      else if (b.hasAttribute('data-ml-down') && li.nextElementSibling && li.nextElementSibling.dataset.id) list.insertBefore(li.nextElementSibling, li);
      sync();
    });
    if (add) add.addEventListener('change', function () {
      var id = +add.value; add.value = '';
      if (!id) return;
      var auto = $$('li.auto', list).filter(function (li) { return li.querySelector('span').textContent === names[id]; })[0];
      if (auto) auto.remove();
      if (list.querySelector('li[data-id="' + id + '"]')) return;
      var firstAuto = list.querySelector('li.auto');
      list.insertBefore(row(id), firstAuto);
      sync();
    });
    var amb = form.querySelector('[data-ml-amb]');
    function syncAmb() {
      if (!amb) return;
      amb.value = JSON.stringify($$('[data-ml-amb-on]', form).filter(function (c) { return c.checked; }).slice(0, 4).map(function (c) {
        return {t: +c.dataset.mlAmbOn, v: +form.querySelector('[data-ml-amb-v="' + c.dataset.mlAmbOn + '"]').value};
      }));
    }
    form.addEventListener('change', function (e) {
      if (e.target.matches('[data-ml-amb-on]') && e.target.checked && $$('[data-ml-amb-on]', form).filter(function (c) { return c.checked; }).length > 4) {
        e.target.checked = false; alert('В фоне плейлиста не больше четырёх слоёв.');
      }
      syncAmb();
    });
    form.addEventListener('input', function (e) { if (e.target.matches('[data-ml-amb-v]')) syncAmb(); });
  });
})();
