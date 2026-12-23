/* «Числа правил» (только у Мастера): окно с ширмы и раздел в настройках кампании — turntables/rule_nums.py, templates/_rule_nums.html.
   Открыть окно: число на ширме — [data-rule-num="id"], блок — [data-rule-nums="блок"] (пусто — с начала), событие «nums:open» {num, camp}.
   После записи ширма перечитывается так же, как после карандаша: ScreenEdit.done (static/screen-edit.js). */
(function () {
  var me = document.currentScript, URL_ = me && me.dataset.url; if (!URL_) return;
  var dlg, camp, opener, start;

  function all(root, sel) { return [].slice.call(root.querySelectorAll(sel)); }
  function parse(v) { var n = parseFloat(String(v).replace(/[\s\u00a0]/g, '').replace('−', '-').replace(',', '.')); return isNaN(n) ? null : n; }
  function text(n) {      // как num_text на сервере
    var s = String(Math.abs(Math.round(n * 100) / 100)).split('.');
    if (s[0].length > 4) s[0] = s[0].replace(/\B(?=(\d{3})+$)/g, '\u00a0');
    return (n < 0 ? '−' : '') + s.join(',');
  }
  function input(f) { return f.querySelector('input'); }
  function now(f) { var i = input(f); return i.type === 'checkbox' ? (i.checked ? '1' : '0') : i.value.trim() || f.dataset.base; }
  function same(a, b) { return a === b || parse(a) !== null && parse(a) === parse(b); }
  function put(f, v) { var i = input(f); if (i.type === 'checkbox') i.checked = v === '1'; else i.value = v; }

  /* цвет у изменённых, счёт у блоков */
  function state(root) {
    all(root, '[data-rn-block]').forEach(function (b) {
      var n = 0, mine = false;
      all(b, '[data-rn-f]').forEach(function (f) {
        var v = now(f), on = !same(v, f.dataset.book);
        f.classList.toggle('is-changed', on); n += on; mine = mine || !same(v, f.dataset.base);
      });
      var c = b.querySelector('[data-rn-count]'); c.hidden = !n; c.textContent = 'изменено: ' + n;
      b.querySelector('[data-rn-reset]').hidden = !mine;
    });
  }
  /* вписанное приводим к тому, что запишется: пределы, целые */
  function tidy(f) {
    var i = input(f), d = f.dataset; if (i.type === 'checkbox' || !i.value.trim()) return;
    var n = parse(i.value);
    if (n === null) { i.value = d.base; return; }
    n = Math.min(+d.hi, Math.max(+d.lo, n));
    i.value = text(d.kind === 'int' ? Math.round(n) : n);
  }
  function find(root, q) {
    q = q.trim().toLowerCase().replace(/ё/g, 'е');
    var any = false;
    all(root, '[data-rn-block]').forEach(function (b) {
      var title = b.querySelector('summary b').textContent.toLowerCase().replace(/ё/g, 'е'), whole = q && title.indexOf(q) >= 0, hit = false;
      all(b, '[data-rn-f]').forEach(function (f) {
        var ok = !q || whole || f.dataset.name.replace(/ё/g, 'е').indexOf(q) >= 0; f.hidden = !ok; hit = hit || ok;
      });
      b.hidden = !hit; any = any || hit;
      if (q) { if (b.dataset.was === undefined) b.dataset.was = b.open ? '1' : ''; b.open = hit; }
      else if (b.dataset.was !== undefined) { b.open = !!b.dataset.was; delete b.dataset.was; }
    });
    all(root, '.rn-theme').forEach(function (t) { t.hidden = !t.querySelector('[data-rn-block]:not([hidden])'); });
    root.querySelector('[data-rn-none]').hidden = any;
  }
  function take(root, b) {
    var src = root.querySelector('[data-rn-src]'), name = src.options[src.selectedIndex].text;
    b.disabled = true;
    ScreenEdit.ask(me.dataset.from + '?src=' + src.value).then(function (j) {
      all(root, '[data-rn-f]').forEach(function (f) { put(f, j.nums[f.dataset.rnF]); });
      state(root); root.dispatchEvent(new Event('input', {bubbles: true}));
      ScreenEdit.say('ok', 'Числа из «' + name + '» в полях. Осталось сохранить');
    }).catch(function () { ScreenEdit.say('error', 'Не получилось. Проверьте связь и попробуйте ещё раз.'); }).then(function () { b.disabled = false; });
  }
  function wire(root) {
    root.addEventListener('input', function (e) {
      if (e.target.matches('[data-rn-find]')) find(root, e.target.value); else if (e.target.closest('[data-rn-f]')) state(root);
    });
    root.addEventListener('change', function (e) { var f = e.target.closest('[data-rn-f]'); if (f) { tidy(f); state(root); } });
    root.addEventListener('keydown', function (e) { if (e.key === 'Enter' && e.target.matches('[data-rn-find]')) e.preventDefault(); });
    root.addEventListener('click', function (e) {
      var r = e.target.closest('[data-rn-reset]'), t = e.target.closest('[data-rn-take]');
      if (r) { all(r.closest('[data-rn-block]'), '[data-rn-f]').forEach(function (f) { put(f, f.dataset.base); }); state(root); root.dispatchEvent(new Event('input', {bubbles: true})); }
      if (t) take(root, t);
    });
    state(root);
  }

  // ---------- окно ----------
  function snap() { return new URLSearchParams(new FormData(dlg.querySelector('form'))).toString(); }
  function leave() {
    if (snap() === start) { dlg.close(); return; }
    ScreenEdit.sure('Закрыть без сохранения?', 'Закрыть').then(function (ok) { if (ok) dlg.close(); });
  }
  function save(e) {
    e.preventDefault();
    all(dlg, '[data-rn-f]').forEach(tidy);
    if (snap() === start) { dlg.close(); return; }
    var b = dlg.querySelector('[data-rn-save]'), err = dlg.querySelector('.rn-err'), data = {};
    new FormData(dlg.querySelector('form')).forEach(function (v, k) { data[k] = v; });
    if (camp) data.c = camp;
    b.disabled = true; err.hidden = true;
    ScreenEdit.ask(URL_, data).then(function (j) {
      dlg.close();
      ScreenEdit.done(j, 'Сохранено', opener && opener.dataset.ruleNum ? '[data-rule-num="' + opener.dataset.ruleNum + '"]' : '');
    }).catch(function (x) {
      if (x && x.error) { err.textContent = x.error; err.hidden = false; err.scrollIntoView({block: 'nearest'}); } else ScreenEdit.say('error', 'Не получилось. Проверьте связь и попробуйте ещё раз.');
    }).then(function () { b.disabled = false; });
  }
  function open(num, block, from) {
    camp = from || '';
    var q = new URLSearchParams(); if (num) q.set('n', num); if (block) q.set('b', block); if (camp) q.set('c', camp);
    fetch(URL_ + '?' + q, {credentials: 'same-origin', cache: 'no-store'}).then(function (r) { if (!r.ok || r.redirected) throw r.status; return r.text(); }).then(function (html) {
      if (dlg) dlg.remove();
      dlg = ScreenEdit.el(html); document.body.appendChild(dlg); wire(dlg);
      dlg.querySelector('form').addEventListener('submit', save);
      dlg.addEventListener('cancel', function (e) { e.preventDefault(); leave(); });
      dlg.addEventListener('close', function () { if (opener && opener.isConnected) opener.focus(); });
      dlg.addEventListener('click', function (e) { if (e.target.closest('[data-rn-close]')) leave(); });
      start = snap(); dlg.showModal();
      var f = num && dlg.querySelector('[data-rn-f="' + num + '"]'), b = dlg.querySelector('[data-rn-block][open]');
      if (f) { input(f).focus({preventScroll: true}); if (input(f).select) input(f).select(); f.classList.add('is-asked'); f.scrollIntoView({block: 'center'}); }
      else if (b && block) { b.querySelector('summary').focus({preventScroll: true}); b.scrollIntoView({block: 'start'}); }
      else dlg.scrollTop = 0;
    }).catch(function () { ScreenEdit.say('error', 'Не получилось. Проверьте связь и попробуйте ещё раз.'); });
  }
  document.addEventListener('click', function (e) {
    var b = e.target.closest && e.target.closest('[data-rule-num], [data-rule-nums]'); if (!b) return;
    e.preventDefault(); opener = b;
    open(b.dataset.ruleNum, b.dataset.ruleNums, (b.closest('[data-scr-camp]') || {dataset: {}}).dataset.scrCamp);
  });
  document.addEventListener('keydown', function (e) {      // число на ширме — не кнопка, а слово в строке: так оно переносится вместе с текстом
    if ((e.key === 'Enter' || e.key === ' ') && e.target.matches && e.target.matches('.rn-num')) { e.preventDefault(); e.target.click(); }
  });
  document.addEventListener('nums:open', function (e) { opener = null; open(e.detail.num, '', e.detail.camp); });
  all(document, 'section[data-rn]').forEach(wire);
})();
