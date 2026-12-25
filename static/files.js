/* Файлы.
   1) Видимое поле «Выберите файл» → зона «Перетащите сюда или нажмите»: превью картинки, имя и размер файла.
      Само поле остаётся (невидимым поверх зоны) — выбор и перетаскивание на зону работают силами браузера.
   2) Файл можно перетащить в любое место страницы: экран затемняется с надписью «Отпустите файл», потом окно
      «Что сделать с файлом?» — варианты берутся из полей страницы с data-drop-target="Подпись|пояснение|значок"
      (data-drop-open="id окна" — какое окно открыть перед этим). Если на странице файлу некуда деться — подскажет, куда идти. */
(function () {
  'use strict';
  function ic(name) {
    var u = document.querySelector('svg use[href*="icons.svg"]'), base = u ? u.getAttribute('href').split('#')[0] : '/static/icons.svg';
    return '<svg class="ic" aria-hidden="true"><use href="' + base + '#' + name + '"></use></svg>';
  }
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]; }); }
  function size(b) { return b > 1048576 ? (b / 1048576).toFixed(1).replace('.', ',') + ' МБ' : Math.max(1, Math.round(b / 1024)) + ' КБ'; }
  function accepts(input, file) {
    var acc = (input.getAttribute('accept') || '').split(',').map(function (s) { return s.trim().toLowerCase(); }).filter(Boolean);
    if (!acc.length) return true;
    var type = (file.type || '').toLowerCase(), name = file.name.toLowerCase();
    return acc.some(function (a) { return a.endsWith('/*') ? type.indexOf(a.slice(0, -1)) === 0 : a[0] === '.' ? name.endsWith(a) : type === a; });
  }
  function hint(input) {
    var acc = input.getAttribute('accept') || '';
    if (input.dataset.hint) return input.dataset.hint;
    if (/image/.test(acc) && /video|audio/.test(acc)) return /audio/.test(acc) ? 'картинка, видео или звук' : 'картинка или видео';
    if (/image/.test(acc)) return 'png, jpg, gif, webp';
    if (/zip/.test(acc)) return 'архив .zip';
    if (/(^|,)\s*\.json\b/.test(acc)) return 'файл .json';
    return input.hasAttribute('webkitdirectory') ? 'папка целиком' : 'любой файл';
  }

  /* ---------- 1. зоны загрузки ---------- */
  function enhance(input) {
    if (input.dataset.dz || input.hidden || input.hasAttribute('data-native')) return;
    if (getComputedStyle(input).display === 'none') return;
    input.dataset.dz = '1';
    var zone = document.createElement('span'); zone.className = 'dz';
    var folder = input.hasAttribute('webkitdirectory');
    zone.innerHTML = '<span class="dz-ic">' + ic(folder ? 'u-book' : 'u-download') + '</span><span class="dz-txt"><b>' + (folder ? 'Перетащите папку сюда' : input.multiple ? 'Перетащите файлы сюда' : 'Перетащите файл сюда') +
      '</b><small>или нажмите, чтобы выбрать' + (hint(input) ? ' (' + hint(input) + ')' : '') + '</small></span>';
    input.parentNode.insertBefore(zone, input); zone.appendChild(input);
    // выбранные файлы — нейтральный список под зоной; цвет — только у неподходящего файла
    var list = document.createElement('ul'); list.className = 'dz-list'; list.hidden = true;
    zone.appendChild(list);      // своей строкой внутри зоны, поверх невидимого поля: «убрать» нажимается, а не открывает выбор
    input.classList.add('dz-input');
    function typeIcon(f) {
      return /^audio\//.test(f.type) ? 'u-bell' : /zip/.test(f.type) || /\.zip$/i.test(f.name) ? 'u-book' : 'u-download';
    }
    function remove(i) {      // «убрать» один файл: поле файлов меняется только целиком — собираем новый список без него
      try {
        var dt = new DataTransfer();
        Array.prototype.forEach.call(input.files, function (f, k) { if (k !== i) dt.items.add(f); });
        input.files = dt.files;
      } catch (e) { input.value = ''; }
      input.dispatchEvent(new Event('change', {bubbles: true}));
    }
    function show() {
      var fs = Array.prototype.slice.call(input.files || []);
      zone.classList.toggle('has', fs.length > 0); list.hidden = !fs.length; list.innerHTML = '';
      fs.slice(0, 6).forEach(function (f, i) {
        var ok = accepts(input, f), row = document.createElement('li');
        row.className = 'dz-row' + (ok ? '' : ' bad');
        var type = document.createElement('span'); type.className = 'dz-type';
        if (/^image\//.test(f.type)) { var im = document.createElement('img'); im.alt = ''; im.src = URL.createObjectURL(f); type.appendChild(im); }
        else type.innerHTML = ic(typeIcon(f));
        row.appendChild(type);
        row.insertAdjacentHTML('beforeend', '<span class="dz-name">' + esc(f.name) + '</span><span class="dz-size">' +
          (ok ? size(f.size) : 'не подходит: ' + hint(input)) + '</span>' +
          '<button type="button" class="icon-btn dz-rm" aria-label="Убрать файл «' + esc(f.name) + '»" title="Убрать">×</button>');
        row.querySelector('.dz-rm').addEventListener('click', function () { remove(i); });
        list.appendChild(row);
      });
      if (fs.length > 6) list.insertAdjacentHTML('beforeend', '<li class="dz-more muted small">и ещё ' + (fs.length - 6) + '</li>');
    }
    input.addEventListener('change', show);
    ['dragenter', 'dragover'].forEach(function (ev) { zone.addEventListener(ev, function () { zone.classList.add('over'); }); });
    ['dragleave', 'drop'].forEach(function (ev) { zone.addEventListener(ev, function () { zone.classList.remove('over'); }); });
    if (input.form) input.form.addEventListener('reset', function () { setTimeout(show, 0); });
  }
  function scan(root) { (root || document).querySelectorAll('input[type=file]').forEach(enhance); }
  scan();
  document.addEventListener('live:refreshed', function () { scan(); });

  /* ---------- 2. перетащить файл в любое место ---------- */
  var ov = null, dlg = null, depth = 0;
  function hasFiles(e) { return e.dataTransfer && Array.prototype.indexOf.call(e.dataTransfer.types || [], 'Files') >= 0; }
  function overlay(on, type) {
    if (!ov) {
      ov = document.createElement('div'); ov.className = 'drop-ov'; ov.hidden = true;
      ov.innerHTML = '<div class="drop-zone"></div><div class="drop-msg"><span class="drop-big">' + ic('u-download') + '</span><b>Отпустите файл</b><span class="drop-sub"></span></div>';
      document.body.appendChild(ov);
    }
    ov.querySelector('.drop-sub').textContent = /^audio/.test(type) ? 'звук: для сцены или материалов' : /^image/.test(type) ? 'картинка: материал, портрет или вики' : 'картинка, видео или звук';
    ov.hidden = !on;
  }
  function targets(file) {
    return Array.prototype.slice.call(document.querySelectorAll('input[type=file][data-drop-target]')).filter(function (i) { return accepts(i, file); });
  }
  function ask(file) {
    if (!dlg) { dlg = document.createElement('dialog'); dlg.className = 'modal drop-dlg'; document.body.appendChild(dlg); }
    var ts = targets(file), img = /^image\//.test(file.type) ? URL.createObjectURL(file) : '';
    var head = '<div class="dd-head">' + (img ? '<img class="dd-thumb" src="' + img + '" alt="">' : '<span class="dd-thumb">' + ic(/^audio/.test(file.type) ? 'u-bell' : 'u-download') + '</span>') +
      '<div><b>Что сделать с файлом?</b><small>' + esc(file.name) + ' (' + size(file.size) + ')' + '</small></div><button type="button" class="dd-x" data-dd-close aria-label="Закрыть">×</button></div>';
    var body;
    if (ts.length) {
      body = '<div class="dd-opts">' + ts.map(function (t, i) {
        var p = t.getAttribute('data-drop-target').split('|');
        return '<button type="button" class="dd-opt" data-dd="' + i + '" aria-pressed="' + (i === 0) + '"><span class="dd-ic">' + ic(p[2] || 'u-download') + '</span><b>' + esc(p[0]) + '</b><small>' + esc(p[1] || '') + '</small></button>';
      }).join('') + '</div><div class="dd-foot"><span class="muted small">Первым предложено то, что подходит к этой странице.</span><button type="button" class="btn btn-ghost" data-dd-close>Отмена</button><button type="button" class="btn" data-dd-ok>Готово</button></div>';
    } else {
      body = '<p class="dd-none">На этой странице файл некуда положить. Материалы для игроков загружают в «Отряд» → «Материалы», портрет на листе героя или НПС, картинку для вики в «Вики» → «Картинки».</p>' +
        '<div class="dd-foot"><button type="button" class="btn" data-dd-close>Понятно</button></div>';
    }
    dlg.innerHTML = head + body;
    dlg._file = file; dlg._targets = ts;
    dlg.showModal();
  }
  function apply(input, file) {
    var open = input.getAttribute('data-drop-open'), d = open && document.getElementById(open);
    if (d && !d.open && d.showModal) d.showModal();
    try { var dt = new DataTransfer(); dt.items.add(file); input.files = dt.files; } catch (e) { return; }
    input.dispatchEvent(new Event('change', {bubbles: true}));
    var zone = input.closest('.dz'); (zone || input).scrollIntoView({block: 'center', behavior: 'smooth'});
  }
  document.addEventListener('click', function (e) {
    if (!dlg || !dlg.open) return;
    var o = e.target.closest('.dd-opt');
    if (o) { dlg.querySelectorAll('.dd-opt').forEach(function (x) { x.setAttribute('aria-pressed', x === o ? 'true' : 'false'); }); return; }
    if (e.target.closest('[data-dd-close]') || e.target === dlg) { dlg.close(); return; }
    if (e.target.closest('[data-dd-ok]')) {
      var sel = dlg.querySelector('.dd-opt[aria-pressed="true"]'), t = sel && dlg._targets[+sel.dataset.dd], f = dlg._file;
      dlg.close(); if (t) apply(t, f);
    }
  });
  window.addEventListener('dragenter', function (e) {
    if (!hasFiles(e) || (e.target.closest && e.target.closest('.dz, [data-drop-here]'))) return;
    e.preventDefault(); depth++;
    var it = e.dataTransfer.items && e.dataTransfer.items[0]; overlay(true, it ? it.type : '');
  });
  window.addEventListener('dragover', function (e) { if (hasFiles(e) && !(e.target.closest && e.target.closest('.dz, [data-drop-here]'))) e.preventDefault(); });
  window.addEventListener('dragleave', function (e) { if (!ov || ov.hidden) return; depth = Math.max(0, depth - 1); if (!depth) overlay(false); });
  window.addEventListener('drop', function (e) {
    if (!hasFiles(e) || (e.target.closest && e.target.closest('.dz, [data-drop-here]'))) { depth = 0; if (ov) ov.hidden = true; return; }
    e.preventDefault(); depth = 0; overlay(false);
    var f = e.dataTransfer.files && e.dataTransfer.files[0]; if (f) ask(f);
  });
})();
