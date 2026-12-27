/* Карандаш у текста правил (только у Мастера): окно правки, turntables/briefs.py → /brief.
   В окне — краткий пересказ и полный текст (turntables/full_texts.py). Правка действует на всём сайте: в справочнике,
   у всех героев, на печати, при создании героя.
   У заклинаний там же время, дистанция, компоненты и длительность: они действуют и в бою.
   Кнопка: data-brief-edit="ключ"; пересказ, который меняется после сохранения: data-brief="ключ".
   data-brief-char="id" у общего родителя — подставлять числа этого героя (лист, печать, страница «Умения»).
   События на document: «brief:open» {key, dialog, opener}; «brief:saved» {key, text, short, full}. Изменился полный
   текст или в справочнике появилась пометка «изменено» (тогда тоже full) — страница перечитывается: открытые умения
   раскрываются снова. */
(function () {
  var me = document.currentScript, URL_ = me && me.dataset.url; if (!URL_) return;
  var dlg, cur, timer, opener, NOTE = 'brf:note', TOP = 'brf:top', OPEN = 'brf:open', CONC = /,?\s*концентрация,?\s*/i;

  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"]/g, function (c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]; }); }
  function csrf() { return me.dataset.csrf || (window.LIVE || {}).csrf || ''; }
  function say(kind, text) { if (window.Toast) Toast[kind](text); }
  function fail() { say('error', 'Не получилось. Проверьте связь и попробуйте ещё раз.'); }
  function ask(url, data) {
    var opt = {credentials: 'same-origin', cache: 'no-store'};
    if (data) { opt.method = 'POST'; opt.body = new URLSearchParams(Object.assign({csrf_token: csrf()}, data)); }
    return fetch(url, opt).then(function (r) { if (!r.ok || r.redirected) throw r.status; return r.json(); });
  }
  function area(id) { return dlg.querySelector('#brf-' + id); }
  function changed(f) { return area(f.id).value !== f.value; }

  function build() {
    dlg = document.createElement('dialog');
    dlg.className = 'modal brf-dlg'; dlg.setAttribute('aria-labelledby', 'brf-t');
    dlg.innerHTML = '<h2 id="brf-t"></h2><p class="brf-where muted"><span></span> <b class="brf-was" hidden>Изменено Мастером</b></p><div class="brf-fields"></div>'
      + '<p class="brf-note muted"></p>'
      + '<div class="brf-foot"><span class="brf-gap"></span>'
      + '<button type="button" class="btn btn-ghost" data-close-dialog>Отмена</button><button type="button" class="btn brf-save">Сохранить</button></div>';
    document.body.appendChild(dlg);
    dlg.addEventListener('input', function (e) {
      if (e.target.id === 'brf-text') { clearTimeout(timer); timer = setTimeout(preview, 250); }
      if (e.target.dataset.comp) {
        area('components').value = [].filter.call(dlg.querySelectorAll('[data-comp]'), function (x) { return x.checked; }).map(function (x) { return x.dataset.comp; }).join(', ') || '—';
        var m = area('material'), was = cur.fields.filter(function (f) { return f.id === 'material'; })[0].default;
        if (e.target.dataset.comp === 'М' && e.target.checked && !m.value && was) m.value = was;
      } else if (e.target.hasAttribute('data-conc')) area('duration').value = conc(area('duration').value.trim(), e.target.checked);
      state();
    });
    dlg.addEventListener('keydown', function (e) { if (e.key === 'Enter' && e.target.matches('.brf-line-in')) { e.preventDefault(); save(dlg.querySelector('.brf-save')); } });
    dlg.addEventListener('click', function (e) {
      var t = e.target.closest('[data-tok]'), r = e.target.closest('[data-reset]');
      if (t) {
        var a = area('text');
        a.setRangeText('{' + t.dataset.tok + '}', a.selectionStart, a.selectionEnd, 'end');
        a.focus(); a.dispatchEvent(new Event('input', {bubbles: true}));
      } else if (r) {
        var f = cur.fields.filter(function (x) { return x.id === r.dataset.reset; })[0], b = area(f.id);
        b.value = f.default; b.focus(); b.dispatchEvent(new Event('input', {bubbles: true}));
      } else if (e.target.closest('.brf-save')) save(e.target.closest('.brf-save'));
    });
    dlg.addEventListener('close', function () { clearTimeout(timer); if (opener && opener.isConnected) opener.focus(); });
  }
  function state() {
    cur.fields.forEach(function (f) {
      dlg.querySelector('[data-reset="' + f.id + '"]').hidden = f.default == null || area(f.id).value.trim() === f.default.trim();
    });
    if (!area('components')) return;
    var on = area('components').value.split(', ');
    dlg.querySelectorAll('[data-comp]').forEach(function (x) { x.checked = on.indexOf(x.dataset.comp) >= 0; });
    dlg.querySelector('[data-f="material"]').hidden = on.indexOf('М') < 0;
    dlg.querySelector('[data-conc]').checked = CONC.test(area('duration').value);
  }
  /* «1 минута» ↔ «Концентрация, вплоть до 1 минуты», как в книге */
  function conc(v, on) {
    var from = ['минута', 'час', 'раунд', 'день'], to = ['минуты', 'часа', 'раунда', 'дня'];
    function swap(s, a, b) { return s.replace(/^1 ([а-я]+)$/, function (all, w) { return a.indexOf(w) < 0 ? all : '1 ' + b[a.indexOf(w)]; }); }
    if (!on) { v = swap(v.replace(CONC, '').replace(/^вплоть до\s*/i, ''), to, from); return v.charAt(0).toUpperCase() + v.slice(1); }
    return 'Концентрация, вплоть до ' + (/^\d/.test(v) ? swap(v, from, to) : '1 минуты');
  }
  /* строка с подсказками; длинная («1 реакция, совершаемая…») — в две строки */
  function line(f) {
    var id = ' id="brf-' + f.id + '" class="brf-line-in" maxlength="' + f.limit + '"', long = f.id === 'material' || f.value.length > 32;
    return (long ? '<textarea' + id + ' rows="2"></textarea>' : '<input type="text" autocomplete="off"' + id + (f.hints.length ? ' list="brf-l-' + f.id + '"' : '') + '>')
      + (f.hints.length && !long ? '<datalist id="brf-l-' + f.id + '">' + f.hints.map(function (x) { return '<option value="' + esc(x) + '">'; }).join('') + '</datalist>' : '')
      + (f.id === 'duration' ? '<label class="check brf-check"><input type="checkbox" data-conc> Концентрация</label>' : '');
  }
  function comps() {
    return '<input type="hidden" id="brf-components"><div class="brf-comps" role="group" aria-label="Компоненты">'
      + [['В', 'Вербальный'], ['С', 'Соматический'], ['М', 'Материальный']].map(function (c) {
        return '<label class="check brf-check"><input type="checkbox" data-comp="' + c[0] + '"> ' + c[1] + '</label>'; }).join('') + '</div>';
  }
  function field(f, who) {
    var brief = f.id === 'text', long = f.value.split('\n').reduce(function (n, x) { return n + 1 + Math.floor(x.length / (window.innerWidth < 480 ? 30 : 62)); }, 0);
    var rows = brief ? 3 : f.id === 'summary' ? 2 : Math.min(12, Math.max(4, long));
    var head = '<div class="brf-f">' + (f.type === 'comps' ? '<span class="brf-lab">' : '<label class="brf-lab" for="brf-' + f.id + '">') + esc(f.label) + (f.type === 'comps' ? '</span>' : '</label>')
      + '<button type="button" class="brf-reset" data-reset="' + f.id + '" aria-label="Сбросить: ' + esc(f.label) + '" hidden>Сбросить</button></div>';
    if (f.type) return '<div class="brf-cell' + (f.id === 'time' && f.value.length <= 32 || f.id === 'range' ? '' : ' wide') + '" data-f="' + f.id + '">' + head + (f.type === 'comps' ? comps() : line(f)) + '</div>';
    return head
      + '<textarea id="brf-' + f.id + '" rows="' + rows + '" maxlength="' + f.limit + '"></textarea>'
      + (brief ? '<div class="brf-tok" role="group" aria-label="Вставить число героя">' + cur.tokens.map(function (t) {
          return '<button type="button" class="chip" data-tok="' + esc(t.t) + '">' + esc(t.t) + (t.v ? ' <b>' + esc(t.v) + '</b>' : '') + '</button>'; }).join('') + '</div>'
        + '<p class="brf-lab brf-see">' + (who ? 'У этого героя' : 'В справочнике') + '</p><p class="brf-prev" aria-live="polite">' + esc(cur.text) + '</p>' : '');
  }
  function preview() {
    var key = cur.key;
    ask(URL_ + '/preview', {key: key, char: cur.char, text: area('text').value})
      .then(function (j) { if (cur.key === key) dlg.querySelector('.brf-prev').textContent = j.text || 'Пусто: вернётся готовый пересказ.'; }, function () { /* предпросмотр — не главное */ });
  }
  function open(btn) {
    var key = btn.dataset.briefEdit, holder = btn.closest('[data-brief-char]'), who = holder ? holder.dataset.briefChar : '';
    opener = btn;
    ask(URL_ + '?key=' + encodeURIComponent(key) + '&char=' + encodeURIComponent(who)).then(function (j) {
      if (!dlg) build();
      cur = j; cur.char = who;
      dlg.querySelector('h2').textContent = j.name;
      dlg.querySelector('.brf-where span').textContent = j.where.charAt(0).toUpperCase() + j.where.slice(1);
      dlg.querySelector('.brf-was').hidden = !j.changed;
      dlg.querySelector('.brf-fields').innerHTML = j.fields.map(function (f) { return field(f, who); }).join('');
      j.fields.forEach(function (f) { area(f.id).value = f.value; f.value = area(f.id).value; });
      dlg.querySelector('.brf-note').textContent = 'Изменится на всём сайте: в справочнике, у всех героев и на печати.'
        + (j.tokens ? ' Слова в фигурных скобках сайт заменяет числами каждого героя.' : area('time') ? ' Время и длительность действуют и в бою.' : '');
      state();
      document.dispatchEvent(new CustomEvent('brief:open', {detail: {key: key, dialog: dlg, opener: btn}}));
      dlg.showModal(); dlg.scrollTop = 0;
      var a = area(j.fields[0].id); a.focus({preventScroll: true}); a.setSelectionRange(a.value.length, a.value.length);
    }).catch(fail);
  }
  function save(b) {
    var data = {key: cur.key, char: cur.char}, any = false;
    cur.fields.forEach(function (f) { if (changed(f)) { data[f.id] = area(f.id).value; any = true; } });
    if (!any) { dlg.close(); return; }
    b.disabled = true;
    ask(URL_, data).then(function (j) {
      dlg.close();
      if (j.changed !== cur.changed && document.querySelector('[data-ref-rec]')) j.full = true;       // в справочнике пометка стоит и в списке, и над записью
      document.dispatchEvent(new CustomEvent('brief:saved', {detail: j}));
      if (j.full) {
        try {
          sessionStorage.setItem(OPEN, JSON.stringify([].map.call(document.querySelectorAll('details'), function (d) { return +d.open; })));
          sessionStorage.setItem(NOTE, 'Сохранено на всём сайте'); sessionStorage.setItem(TOP, location.pathname + ' ' + window.scrollY); } catch (e) { /* без памяти вкладки — просто перечитаем */ }
        location.reload(); return;
      }
      document.querySelectorAll('[data-brief]').forEach(function (el) { if (el.dataset.brief === j.key) el.textContent = j.text; });
      document.querySelectorAll('.brf-pen').forEach(function (el) {
        if (el.dataset.briefEdit !== j.key) return;
        el.classList.toggle('is-changed', j.changed); el.dataset.tip = j.changed ? 'Изменено Мастером|в окне можно сбросить' : 'Изменить текст|изменится на всём сайте';
      });
      say('ok', 'Сохранено на всём сайте');
    }).catch(fail).then(function () { b.disabled = false; });
  }
  document.addEventListener('click', function (e) {
    var b = e.target.closest && e.target.closest('[data-brief-edit]');
    if (b) { e.preventDefault(); open(b); }      // карандаш стоит и в заголовке раскрывающегося умения — его не раскрываем
  });
  window.addEventListener('load', function () {
    try {
      var note = sessionStorage.getItem(NOTE), top = (sessionStorage.getItem(TOP) || '').split(' ');
      var was = JSON.parse(sessionStorage.getItem(OPEN) || '[]');
      sessionStorage.removeItem(NOTE); sessionStorage.removeItem(TOP); sessionStorage.removeItem(OPEN);
      var all = document.querySelectorAll('details');
      if (note && was.length === all.length) all.forEach(function (d, i) { if (was[i]) d.open = true; });
      if (note && top[0] === location.pathname) window.scrollTo({top: +top[1] || 0, behavior: 'instant'});
      if (note) say('ok', note);
    } catch (e) { /* без памяти вкладки */ }
  });
})();
