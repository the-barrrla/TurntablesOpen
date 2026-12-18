/* «Из файлов сессий» рядом с выбором файла в материалах и на картах (turntables/session_prep.py, sfile_pick):
   окно со списком — сверху «Файлы этой сессии», ниже остальные сессии кампании. Выбранный файл уходит с формой
   полем session_file вместо загрузки; выбор с устройства его отменяет. */
(function () {
  'use strict';
  var doc = document, dlg = null, target = null;
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]; }); }
  function mb(n) { return n >= 1048576 ? (n / 1048576).toFixed(1).replace('.0', '') + ' МБ' : Math.max(1, Math.round(n / 1024)) + ' КБ'; }
  var KIND_IC = {video: '🎬', audio: '♪'};

  function dialog() {
    if (dlg) return dlg;
    dlg = doc.createElement('dialog');
    dlg.className = 'modal sfile-dlg';
    dlg.innerHTML = '<h2>Файлы сессий</h2><div class="sfile-body"><p class="muted">Загружаю…</p></div>' +
      '<div class="row"><button type="button" class="btn btn-ghost" data-sfile-close>Закрыть</button></div>';
    doc.body.appendChild(dlg);
    dlg.addEventListener('click', function (e) {
      if (e.target === dlg || e.target.closest('[data-sfile-close]')) { dlg.close(); return; }
      var b = e.target.closest('[data-sfile-id]'); if (b) { choose(b); dlg.close(); }
    });
    return dlg;
  }
  function render(j) {
    var body = dlg.querySelector('.sfile-body');
    if (!j.groups.length) {
      body.innerHTML = '<p class="muted">У сессий этой кампании пока нет подходящих файлов. Их загружают на странице «Подготовка сессии»' +
        (j.prep ? ' — <a href="' + esc(j.prep) + '">открыть</a>' : '') + '.</p>';
      return;
    }
    body.innerHTML = j.groups.map(function (g) {
      return '<section class="sfile-group' + (g.current ? ' current' : '') + '"><h3>' + esc(g.title) + '</h3><div class="sfile-grid">' +
        g.files.map(function (f) {
          var thumb = f.kind === 'image' ? '<img src="' + esc(f.url) + '" alt="" loading="lazy">' : '<span class="sfile-ic" aria-hidden="true">' + (KIND_IC[f.kind] || '') + '</span>';
          return '<button type="button" class="sfile-item" data-sfile-id="' + f.id + '" data-name="' + esc(f.name) + '" data-kind="' + esc(f.kind_name) + '">' +
            thumb + '<span class="sfile-name">' + esc(f.name) + '</span><small class="muted">' + esc(f.kind_name) + ' · ' + mb(f.size) + '</small></button>';
        }).join('') + '</div></section>';
    }).join('');
  }
  function box(el) { return el.closest('.sfile-pick'); }
  function fileInput(p) {
    var form = p.closest('form'); if (!form) return null;
    return form.querySelector('input[type=file][name=file]');
  }
  function choose(b) {
    var p = target; if (!p) return;
    p.querySelector('input[name=session_file]').value = b.dataset.sfileId;
    var chip = p.querySelector('.sfile-chosen');
    chip.innerHTML = 'Выбран: <b>' + esc(b.dataset.name) + '</b> <span class="muted small">· ' + esc(b.dataset.kind) + '</span> ' +
      '<button type="button" class="linkbtn danger" data-sfile-clear title="Не брать файл сессии">×</button>';
    chip.hidden = false;
    var inp = fileInput(p);
    if (inp) {
      if (inp.required) { inp.dataset.sfileRequired = '1'; inp.required = false; }
      inp.value = '';
    }
    var title = p.closest('form').querySelector('input[name=title]');
    if (title && !title.value.trim()) { title.value = b.dataset.name; title.dataset.sfileTitle = '1'; }
  }
  function clear(p) {
    p.querySelector('input[name=session_file]').value = '';
    var chip = p.querySelector('.sfile-chosen'); chip.hidden = true; chip.innerHTML = '';
    var inp = fileInput(p);
    if (inp && inp.dataset.sfileRequired) { inp.required = true; delete inp.dataset.sfileRequired; }
    var title = p.closest('form').querySelector('input[name=title]');
    if (title && title.dataset.sfileTitle) { title.value = ''; delete title.dataset.sfileTitle; }
  }
  doc.addEventListener('click', function (e) {
    var x = e.target.closest('[data-sfile-clear]'); if (x) { clear(box(x)); return; }
    var b = e.target.closest('[data-sfile]'); if (!b) return;
    target = box(b);
    var d = dialog();
    d.querySelector('.sfile-body').innerHTML = '<p class="muted">Загружаю…</p>';
    if (d.showModal) d.showModal(); else d.setAttribute('open', '');
    fetch(b.dataset.sfile, {credentials: 'same-origin'}).then(function (r) { return r.json(); }).then(render)
      .catch(function () { d.querySelector('.sfile-body').innerHTML = '<p class="muted">Не получилось загрузить список.</p>'; });
  });
  // выбрали файл с устройства — файл сессии больше не нужен
  doc.addEventListener('change', function (e) {
    var inp = e.target;
    if (!(inp.matches && inp.matches('input[type=file][name=file]')) || !inp.files || !inp.files.length) return;
    var form = inp.closest('form'), p = form && form.querySelector('.sfile-pick');
    if (p && p.querySelector('input[name=session_file]').value) clear(p);
  });
})();
