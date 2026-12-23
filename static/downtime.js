/* Простой (turntables/downtime.py): страница игрока и Мастера и окно «Простой» на «Отряде». Правила и цены считает сервер:
   любое действие — POST, после него страница перечитывает себя и подменяет #dt-root. Введённое, но ещё не отправленное, не теряется. */
(function () {
  'use strict';
  var doc = document, root = doc.getElementById('dt-root'), busy = false, again = false, lifeTimer = null, asked = 0;
  var last = root ? root.innerHTML : '';

  function $(s, el) { return (el || doc).querySelector(s); }
  function all(s, el) { return Array.prototype.slice.call((el || doc).querySelectorAll(s)); }
  function csrf() { return (window.LIVE || {}).csrf || ($('input[name=csrf_token]') || {}).value || ''; }
  function clamp(v, lo, hi) { return Math.max(lo, Math.min(hi, v)); }
  function sure(b) { return !b.dataset.sure ? Promise.resolve(true) : window.sure ? window.sure(b.dataset.sure, b.dataset.sureYes) : Promise.resolve(confirm(b.dataset.sure)); }

  function post(url, data) {
    var fd = data instanceof FormData ? data : new FormData();
    if (fd !== data) Object.keys(data).forEach(function (k) { fd.append(k, data[k]); });
    fd.set('csrf_token', csrf());
    return fetch(url, {method: 'POST', body: fd, credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}}).then(function (r) {
      return r.json().catch(function () { return {ok: false, error: r.status === 403 ? 'Это может только владелец героя или Мастер.' : 'Не получилось. Попробуйте ещё раз.'}; });
    }).catch(function () { return {ok: false, error: 'Нет связи с сайтом.'}; });
  }
  function say(text, form) {
    var e = form && $('.dt-err', form);
    if (e) e.textContent = text || '';
    else if (text && window.Toast) Toast.error(text);
  }

  /* ---------- страница: перечитать себя ---------- */
  function refresh() {
    if (!root) return;
    if (busy || lifeTimer) { again = true; return; }
    busy = true;
    fetch(location.href, {credentials: 'same-origin', cache: 'no-store'}).then(function (r) { return r.ok ? r.text() : Promise.reject(r.status); }).then(function (html) {
      var next = new DOMParser().parseFromString(html, 'text/html').getElementById('dt-root');
      if (!next || lifeTimer) return;
      if (next.dataset.did !== root.dataset.did || next.dataset.status !== root.dataset.status) { location.reload(); return; }
      root.dataset.v = next.dataset.v;
      if (next.innerHTML !== last) swap(next);
    }).catch(function () { /* следующий опрос попробует снова */ }).then(function () {
      busy = false;
      if (again) { again = false; refresh(); }
    });
  }
  function changed(el) {
    if (el.tagName === 'SELECT') return !el.options[el.selectedIndex] || !el.options[el.selectedIndex].defaultSelected && el.selectedIndex > 0;
    return el.value !== el.defaultValue;
  }
  function swap(next) {
    var keep = {}, act = doc.activeElement, focus = act && root.contains(act) ? act.id : '';
    all('input[id], textarea[id], select[id]', root).forEach(function (el) { if (!el.dataset.life && changed(el)) keep[el.id] = el.value; });
    last = next.innerHTML;
    root.innerHTML = last;
    Object.keys(keep).forEach(function (id) { var el = doc.getElementById(id); if (el && root.contains(el)) el.value = keep[id]; });
    var f = focus && doc.getElementById(focus);
    if (f && !f.disabled) f.focus({preventScroll: true});
  }
  function heroUrl(el) {
    var h = (el.closest('[data-hero]') || root).dataset.hero;
    return '/downtime/' + root.dataset.did + '/hero/' + h;
  }
  function send(el, data, form) {
    var b = form ? $('button:not([type=button])', form) : el;
    if (b) b.setAttribute('aria-busy', 'true');
    return post(heroUrl(el), data).then(function (j) {
      if (b) b.removeAttribute('aria-busy');
      say(j.ok ? '' : j.error || 'Не получилось.', form);
      refresh();
      return j.ok;
    });
  }
  function go(b) {
    var h = b.closest('[data-hero]');
    b.setAttribute('aria-busy', 'true');
    post('/campaign/' + root.dataset.cid + '/downtime', {action: b.dataset.dtGo, hero: h ? h.dataset.hero : '', did: b.dataset.did || '', u: b.dataset.u || ''}).then(function (j) {
      b.removeAttribute('aria-busy');
      if (!j.ok) { say(j.error); refresh(); } else if (b.dataset.dtGo === 'cancel') location.href = j.url; else refresh();
    });
  }

  /* ---------- «Как живёт»: строки уровень + дни, у последней — остаток ---------- */
  function lifeRead() {
    return all('[data-row]', root).map(function (r) {
      var d = $('[data-life=d]', r), gp = $('[data-life=gp]', r);
      return {l: $('[data-life=l]', r).value, d: d ? Math.max(1, parseInt(d.value, 10) || 1) : 0, cp: gp ? (parseInt(gp.value, 10) || 10) * 100 : 0};
    });
  }
  function lifeSave(rows, now) {
    clearTimeout(lifeTimer);
    lifeTimer = setTimeout(function () { lifeTimer = null; again = false; send(root, {op: 'life', life: JSON.stringify(rows || lifeRead())}); }, now ? 0 : 450);
  }
  function lifeRest() {       // остаток последней строки считаем сразу; каждой строке ниже — хотя бы день
    var box = $('.dt-life', root), out = $('[data-life=rest]', root), ds = all('[data-life=d]', root), days = box ? +box.dataset.days : 0;
    var sum = ds.reduce(function (s, i) { return s + Math.max(1, parseInt(i.value, 10) || 1); }, 0);
    ds.forEach(function (i) { i.max = Math.max(1, days - 1 - (sum - Math.max(1, parseInt(i.value, 10) || 1))); });
    if (out) out.textContent = Math.max(1, days - sum);
  }

  /* ---------- окно «Чем заняться» ---------- */
  function formOpen(query) {
    var dlg = $('#dt-form'), n = ++asked, f = doc.activeElement, focus = f && dlg.contains(f) ? f.id : '', top = dlg.scrollTop, same = !!$('#dt-act', dlg) && /(^|&)sent=1/.test(query);
    return fetch(dlg.dataset.url + (query ? '?' + query : ''), {credentials: 'same-origin'}).then(function (r) { return r.ok ? r.text() : Promise.reject(r.status); }).then(function (html) {
      if (n !== asked) return;
      dlg.innerHTML = html;
      if (!dlg.open) dlg.showModal();
      dlg.scrollTop = same ? top : 0;
      var el = same && focus && doc.getElementById(focus);
      if (el) el.focus({preventScroll: true});
    }).catch(function () { if (dlg.open) dlg.close(); say('Не получилось открыть список занятий.'); });
  }
  function formQuery() { return new URLSearchParams(new FormData($('#dt-act'))).toString(); }

  /* ---------- окно «Простой» у Мастера: дата конца и события ---------- */
  function whenLoad(days) {
    var dlg = $('#downtime-dialog'), box = $('#dt-when');
    all('[data-dt-days]', dlg).forEach(function (b) { b.classList.toggle('on', +b.dataset.dtDays === days); });
    var n = ++asked;
    fetch(dlg.dataset.when + '?days=' + days, {credentials: 'same-origin'}).then(function (r) { return r.ok ? r.text() : ''; }).then(function (html) { if (n === asked) box.innerHTML = html; }).catch(function () {});
  }

  /* ---------- нажатия ---------- */
  doc.addEventListener('click', function (e) {
    var b = e.target.closest && e.target.closest('button, a');
    if (!b) return;
    var d = b.dataset;
    if (d.dtStep) {
      var i = b.parentNode.querySelector('input'), v = clamp((parseInt(i.value, 10) || 0) + (+d.dtStep), +i.min, +i.max);
      if (String(v) === i.value) return;
      i.value = v;
      i.dispatchEvent(new Event('input', {bubbles: true}));
      i.dispatchEvent(new Event('change', {bubbles: true}));
    } else if (d.dtDays) {
      $('#dt-days').value = d.dtDays; whenLoad(+d.dtDays);
    } else if ('dtFirst' in d) {
      var from = b.closest('dialog'), to = $('#downtime-dialog');
      if (from) from.close();
      if (to) to.showModal();
    } else if (!root) {
      return;
    } else if ('dtOpen' in d || 'dtList' in d) formOpen('');
    else if (d.dtAct) formOpen('act=' + encodeURIComponent(d.dtAct));
    else if (d.dtWork) formOpen('work=' + encodeURIComponent(d.dtWork));
    else if ('dtLifeadd' in d) {
      var rows = lifeRead(), z = rows[rows.length - 1], rest = +($('[data-life=rest]', root) || {}).textContent || +$('.dt-life', root).dataset.days;
      z.d = Math.ceil(rest / 2);
      rows.push({l: z.l, d: 0, cp: z.cp});
      lifeSave(rows, true);
    } else if ('dtLifedel' in d) {
      var row = b.closest('[data-row]'), at = all('[data-row]', root).indexOf(row), left = lifeRead();
      left.splice(at, 1);
      lifeSave(left, true);
    } else if (d.dt) {
      sure(b).then(function (ok) { if (ok) send(b, {op: d.dt, u: d.u || '', v: d.v || '', guest: d.guest || '', work: d.work || ''}); });
    } else if (d.dtGo) {
      sure(b).then(function (ok) { if (ok) go(b); });
    }
  });

  doc.addEventListener('input', function (e) {
    var el = e.target;
    if (root && el.dataset.life) { lifeRest(); if (el.dataset.life !== 'l') lifeSave(); }
    else if ('compN' in el.dataset) {
      var f = el.closest('form'), s = $('[data-comp-s]', f), n = parseInt(el.value, 10);
      if (n >= 1 && n < s.options.length) { s.selectedIndex = n; s.dispatchEvent(new Event('change', {bubbles: true})); }
    }
  });
  doc.addEventListener('change', function (e) {
    var el = e.target;
    if (el.id === 'dt-days') { el.value = clamp(parseInt(el.value, 10) || 1, +el.min, +el.max); whenLoad(+el.value); }
    else if (el.closest('#dt-act')) { if (el.type !== 'text' && el.name !== 'secret') formOpen(formQuery()); }
    else if (el.dataset.life === 'l') lifeSave(null, true);
    else if (el.dataset.life === 'd') { el.value = clamp(parseInt(el.value, 10) || 1, 1, +el.max); lifeRest(); lifeSave(); }
    else if ('compS' in el.dataset && el.value) {
      var f = el.closest('form');
      $('textarea', f).value = el.value;
      $('[data-comp-n]', f).value = el.selectedIndex;
    }
  });
  doc.addEventListener('keydown', function (e) {       // Enter в поле кости не должен сам показать осложнение игроку
    if (e.key === 'Enter' && e.target.dataset && 'compN' in e.target.dataset) e.preventDefault();
  });
  doc.addEventListener('submit', function (e) {
    var f = e.target, fd;
    if (!root) return;
    if (f.id === 'dt-act') {
      e.preventDefault();
      fd = new FormData(f); fd.set('op', 'add');
      send(root, fd, f).then(function (ok) { if (ok) $('#dt-form').close(); });
    } else if (f.matches('.dt-rollform, .dt-dcs, .dt-note, .dt-comp')) {
      e.preventDefault();
      fd = new FormData(f);
      fd.set('u', f.dataset.u);
      fd.set('op', f.matches('.dt-rollform') ? 'roll' : f.matches('.dt-dcs') ? 'dcs' : f.matches('.dt-note') ? 'note' : 'comp');
      if (f.matches('.dt-comp')) fd.set('v', e.submitter ? e.submitter.value : 'shown');
      send(f, fd, f);
    } else if (f.closest('#dt-cut')) {
      e.preventDefault();
      fd = new FormData(f); fd.set('action', 'cut');
      post('/campaign/' + root.dataset.cid + '/downtime', fd).then(function (j) { say(j.ok ? '' : j.error, f); if (j.ok) location.reload(); });
    }
  });

  if (root) {
    lifeRest();
    doc.addEventListener('live-data', function (e) {
      var v = ((e.detail || {}).v || {})[root.dataset.cid];
      setTimeout(function () {       // уведомление «Простой закончен…» здесь лишнее: итог уже на странице
        all('#toasts .toast').forEach(function (t) { if (/^Простой (закончен|прерван)/.test(t.textContent.trim())) $('.toast-x', t).click(); });
      }, 60);
      if (v !== undefined && String(v) !== root.dataset.v) refresh();
    });
  }
})();
