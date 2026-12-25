/* Инструменты (turntables/tool_uses.py, tool_works.py; вид — static/tool-uses.css).

   1. Окно инструмента: кнопка на листе героя (data-tool) → карточка с делами; нажали на дело — обычное окно броска (static/checks.js).
   2. Карандаши Мастера в карточке: здесь же, в справочнике и с листа.
   3. «Мастер просит бросок» → «Инструмент»: поиск дела, готовая Сл, у каждого героя его бонус.
   4. window.ToolWork — «Чем заняться на привале»: один вид для «Привала», окна короткого отдыха и «Что дал отдых».
   5. «Инструмент» у ломаемого предмета: окно с делами героя (turntables/break_tools.py). */
(function () {
  'use strict';
  var doc = document;
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]; }); }
  function ic(n) { return window.ic ? window.ic(n) : ''; }
  function sgn(n) { return (n >= 0 ? '+' : '−') + Math.abs(n); }
  function csrf() { return (window.LIVE || {}).csrf || (doc.querySelector('input[name=csrf_token]') || {}).value || ''; }
  function net(e) { return e instanceof TypeError ? 'Нет связи. Попробуйте ещё раз.' : e.message; }
  function post(url, fd) {
    fd.set('csrf_token', csrf());
    return fetch(url, {method: 'POST', body: fd, credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}}).then(function (r) {
      return r.json().catch(function () { return {}; }).then(function (j) { if (!r.ok || !j.ok) throw new Error(j.error || 'Не удалось сохранить. Попробуйте ещё раз.'); return j; });
    });
  }

  /* ---------- 1. окно инструмента ---------- */
  var dlg = null;
  function get(url) {
    return fetch(url, {credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}}).then(function (r) {
      return r.ok ? r.text() : r.json().catch(function () { return {}; }).then(function (j) { throw new Error(j.error || 'Не удалось открыть инструмент.'); });
    });
  }
  function open(url) {
    if (!dlg) {
      dlg = doc.createElement('dialog'); dlg.className = 'modal tlu-dlg'; dlg.setAttribute('aria-labelledby', 'tlu-t');
      doc.body.appendChild(dlg);
      dlg.addEventListener('click', function (e) { if (e.target === dlg) dlg.close(); });
    }
    return get(url).then(function (html) { dlg.innerHTML = html; dlg.showModal(); dlg.scrollTop = 0; mend(); },
      function (e) { if (window.Toast) window.Toast.error(net(e)); });
  }
  function reload(card) {
    return get(card.dataset.url).then(function (html) {
      var box = doc.createElement('div'); box.innerHTML = html;
      var now = box.querySelector('[data-tlu-card]'), kit = card.querySelector('.tlu-kit');
      if (kit && kit.open && now.querySelector('.tlu-kit')) now.querySelector('.tlu-kit').open = true;
      card.replaceWith(now);
    });
  }
  function fold(card, key) {          // открыта одна форма за раз
    card.querySelectorAll('[data-tlu-form]').forEach(function (f) { f.hidden = !(f.dataset.tluForm === key && f.hidden); if (!f.hidden) (f.elements.name || f.elements.text).focus(); });
    card.querySelectorAll('[data-tlu-pen]').forEach(function (b) { var f = card.querySelector('[data-tlu-form="' + b.dataset.tluPen + '"]'); b.setAttribute('aria-expanded', String(!!f && !f.hidden)); });
  }
  function save(f, act) {
    var fd = new FormData(f), err = f.querySelector('.tlu-err'), card = f.closest('[data-tlu-card]'), bs = f.querySelectorAll('button');
    if (act) fd.set('do', act);
    err.hidden = true; bs.forEach(function (b) { b.disabled = true; });
    post(f.getAttribute('action'), fd).then(function () { return reload(card); })
      .catch(function (e) { err.textContent = net(e); err.hidden = false; bs.forEach(function (b) { b.disabled = false; }); });
  }
  doc.addEventListener('click', function (e) {
    var t = e.target.closest && e.target.closest('[data-tool][data-ch], [data-tlu-close], [data-tlu-roll], [data-tlu-pen], [data-tlu-cancel], [data-tlu-do]');
    if (!t) return;
    var card = t.closest('[data-tlu-card]');
    if (t.dataset.tool) open('/tools/' + encodeURIComponent(t.dataset.tool) + '?ch=' + t.dataset.ch);
    else if (t.hasAttribute('data-tlu-close')) dlg.close();
    else if (t.dataset.tluRoll) {
      var src = card.querySelector('[data-tlu-chk]'), data = JSON.parse(src.textContent), c = data.checks[t.dataset.tluRoll];
      if (dlg && dlg.open) dlg.close();          // окно броска живёт под верхним слоем: сперва закрыть это
      if (c && window.Checks) window.Checks.open(data, c, src.dataset.tluChk);
    } else if (t.dataset.tluPen) fold(card, t.dataset.tluPen);
    else if (t.hasAttribute('data-tlu-cancel')) { t.closest('form').reset(); fold(card, ''); }
    else save(t.closest('form'), t.dataset.tluDo);
  });
  doc.addEventListener('submit', function (e) { if (e.target.matches('[data-tlu-form]')) { e.preventDefault(); save(e.target); } });

  /* ---------- 3. «Мастер просит бросок» ---------- */
  function plain(s) { return s.toLowerCase().replace(/ё/g, 'е'); }
  function ask(f) {
    if (f.tla) return f.tla;
    var d = JSON.parse(f.querySelector('[data-tla-data]').textContent), found = f.querySelector('[data-tla-found]'), q = f.querySelector('[data-tla-q]');
    function tool() { return d.tools.filter(function (t) { return t.id === f.elements.tool.value; })[0]; }
    function deed() { return tool().deeds.filter(function (x) { return x.k === f.elements.deed.value; })[0]; }
    function put(sel, v) { sel.value = v; sel.dispatchEvent(new CustomEvent('change', {bubbles: true, detail: 'tla'})); }
    function deeds(k) {
      f.elements.deed.innerHTML = tool().deeds.map(function (x) { return '<option value="' + esc(x.k) + '"' + (x.k === k ? ' selected' : '') + '>' + esc(x.n) + '</option>'; }).join('') + '<option value="">Другое дело</option>';
      pick(true);
    }
    function pick(fresh) {
      var x = deed();
      if (x) { put(f.elements.ab, x.ab); f.elements.dc.value = x.dc || ''; }
      heroes(fresh); hard();
    }
    function hard() {          // «Легче / Как обычно / Труднее»: на 5 от обычной Сл дела; у дела без Сл обычная — 15, «средне» по книге
      var x = deed(), usual = x && x.dc || 15;
      f.querySelectorAll('[data-tla-hard]').forEach(function (b) {
        var n = Math.max(1, Math.min(40, usual + +b.dataset.tlaHard));
        b.querySelector('b').textContent = n; b.setAttribute('aria-pressed', String(+f.elements.dc.value === n));
      });
    }
    function heroes(fresh) {          // у кого есть владение — первыми и отмечены
      var id = tool().id, ab = f.elements.ab.value, x = deed(), box = f.querySelector('.fear-who'), any = false;
      d.heroes.map(function (h) {
        var o = h.has[id], both = o && x ? x.sk.filter(function (s) { return h.sk.indexOf(s) >= 0; }) : [];
        if (both.length) any = true;
        return {h: h, o: o, both: both, n: o ? h.ab[ab][0] + h.prof * (o.x2 ? 2 : 1) : h.ab[ab][1]};
      }).sort(function (a, b) { return !!b.o - !!a.o || b.n - a.n; }).forEach(function (r) {
        var el = f.querySelector('[data-tla-hero="' + r.h.id + '"]');
        el.querySelector('small').textContent = sgn(r.n) + (r.o ? (r.o.x2 ? ', компетентность' : ', владеет') + (r.o.bag === false ? ', в сумке нет' : '') : ', не владеет') +
          (r.both.length ? ', ▲ ' + r.both.map(function (s) { return d.skills[s]; }).join(', ') : '');
        if (fresh) el.querySelector('input').checked = !!r.o;
        box.appendChild(el);
      });
      f.querySelector('[data-tla-both]').hidden = !any;
    }
    function find() {
      var s = plain(q.value.trim()), out = [];
      if (s.length > 1) d.tools.forEach(function (t) { t.deeds.forEach(function (x) { if (plain(x.n + ' ' + t.n).indexOf(s) >= 0) out.push([t, x]); }); });
      found.hidden = s.length < 2;
      found.innerHTML = out.slice(0, 8).map(function (r) {
        return '<button type="button" class="tla-hit" data-t="' + esc(r[0].id) + '" data-d="' + esc(r[1].k) + '"><b>' + esc(r[1].n) + '</b><small>' + esc(r[0].n) + (r[1].dc ? ', обычно Сл ' + r[1].dc : '') + '</small></button>';
      }).join('') || '<p class="muted">Такого дела нет. Выберите инструмент и «Другое дело».</p>';
    }
    q.addEventListener('input', find);
    q.addEventListener('keydown', function (e) { if (e.key === 'Enter') { e.preventDefault(); var b = found.querySelector('button'); if (b) b.click(); } });
    found.addEventListener('click', function (e) {
      var b = e.target.closest('button'); if (!b) return;
      put(f.elements.tool, b.dataset.t); deeds(b.dataset.d); q.value = ''; find();
    });
    f.addEventListener('input', function (e) { if (e.target.name === 'dc') hard(); });
    f.addEventListener('click', function (e) {
      var b = e.target.closest('[data-tla-hard]'); if (!b) return;
      f.elements.dc.value = b.querySelector('b').textContent; hard();
    });
    f.addEventListener('change', function (e) {
      if (e.detail === 'tla') return;
      if (e.target.name === 'tool') deeds((tool().deeds[0] || {}).k); else if (e.target.name === 'deed') pick(false); else if (e.target.name === 'ab') heroes(false);
    });
    deeds((tool().deeds[0] || {}).k);
    return (f.tla = true);
  }
  doc.addEventListener('change', function (e) {
    if (!e.target.matches || !e.target.matches('input[name=rq-ask]') || e.target.value !== 'tool') return;
    ask(e.target.closest('.rq-panel').querySelector('[data-tla]'));
  });

  /* ---------- 4. «Чем заняться на привале» ---------- */
  var works = {};          // ключ места → {w: данные, v: выбранная работа, f: вписанное}; переживает перерисовку чужих окон
  function body(k) {
    var s = works[k], w = s.w, h = '';
    if (w.meal) h += '<p class="tlw-meal">' + ic('u-food') + '<span>' + esc(w.meal) + '</span></p>';
    if (w.done) return h + '<p class="tlw-done">' + '<b aria-hidden="true">✓</b><span>' + esc(w.done) + '</span></p>';
    if (!w.list.length) return h;
    var now = w.list.filter(function (x) { return x.id === s.v; })[0] || (w.list.length === 1 ? w.list[0] : null);
    h += '<div class="tlw-tiles" role="group" aria-label="Чем заняться на привале">' + w.list.map(function (x) {
      return '<button type="button" class="tlw-tile" data-tlw-v="' + x.id + '" aria-pressed="' + (x === now) + '">' + ic(x.i) + '<span><b>' + esc(x.n) + '</b><small>' + esc(x.tool) + (x.no ? ', в сумке нет' : '') + '</small></span></button>';
    }).join('') + '</div>';
    if (!now) return h;
    h += '<p class="tlw-say">' + esc(now.s) + '</p>';
    var stop = now.need && !now.need.ok || now.pick && now.pick.opts.some(function (o) { return o.no && o.id === s.f.pick; });          // сырья или еды нет — делать не из чего
    if (now.need) h += '<p class="tlw-need' + (now.need.ok ? '' : ' no') + '">' + ic(now.need.ok ? 'u-backpack' : 'u-warning') + '<span>' + esc(now.need.t) + '</span></p>';
    if (now.pick) {
      h += '<div class="tlw-opts" role="group" aria-label="' + esc(now.pick.n) + '">' + now.pick.opts.map(function (o) {
        return '<button type="button" class="tlw-opt" data-tlw-pick="' + esc(o.id) + '" aria-pressed="' + (s.f.pick === o.id) + '"' + (o.no ? ' disabled' : '') + '><b>' + esc(o.n) + '</b><small>' + esc(o.s) + '</small></button>';
      }).join('') + '</div>';
    }
    return h + '<div class="tlw-line">' + (now.what ? '<label class="tlw-grow">' + esc(now.what) + '<input data-tlw-f="what" maxlength="50" autocomplete="off" value="' + esc(s.f.what || '') + '"></label>' : '') +
      (now.num ? '<label class="tlw-num">Итог проверки<input data-tlw-f="num" type="number" min="1" max="60" inputmode="numeric" autocomplete="off" value="' + esc(s.f.num || '') + '"></label>' : '') +
      '<button type="button" class="tlw-go" data-tlw-go' + (stop ? ' disabled' : '') + '>Сделать</button></div>' +
      (now.num ? '<p class="tlw-hint">к20 ' + esc(now.num) + ', ' + esc(now.ab) + ' и владение</p>' : '') + '<p class="tlw-err" role="alert" hidden></p>';
  }
  function html(w, k) {
    var s = works[k] = works[k] || {v: '', f: {}};
    s.w = w;
    return '<div class="tlw" data-tlw="' + esc(k) + '">' + body(k) + '</div>';
  }
  function redraw(el) {
    var a = doc.activeElement, at = el.contains(a) && (a.dataset.tlwV ? '[data-tlw-v="' + a.dataset.tlwV + '"]' : a.dataset.tlwPick ? '[data-tlw-pick="' + a.dataset.tlwPick + '"]' : '');
    el.innerHTML = body(el.dataset.tlw);
    if (at && el.querySelector(at)) el.querySelector(at).focus({preventScroll: true});
  }
  function go(el) {
    if (el.querySelector('[data-tlw-go]').disabled) return;
    var s = works[el.dataset.tlw], v = s.v || (s.w.list[0] || {}).id, err = el.querySelector('.tlw-err'), b = el.querySelector('[data-tlw-go]'), out = {v: v};
    Object.keys(s.f).forEach(function (n) { if (s.f[n]) out[n] = s.f[n]; });
    err.hidden = true;
    if (!s.w.url) { el.dispatchEvent(new CustomEvent('toolwork:go', {bubbles: true, detail: out})); return; }          // «Что дал отдых» шлёт сам
    var fd = new FormData(); Object.keys(out).forEach(function (n) { fd.set(n, out[n]); });
    b.disabled = true;
    post(s.w.url, fd).then(function (j) {
      s.w = j.work || s.w; redraw(el);
      if (window.FX && FX.sig) FX.sig('ping');
      el.dispatchEvent(new CustomEvent('toolwork:done', {bubbles: true, detail: j}));
      if (window.livePoll) window.livePoll(true);
    }, function (e) { b.disabled = false; err.textContent = net(e); err.hidden = false; });
  }
  doc.addEventListener('click', function (e) {
    var b = e.target.closest && e.target.closest('[data-tlw] button'); if (!b) return;
    var el = b.closest('[data-tlw]'), s = works[el.dataset.tlw];
    if (b.dataset.tlwV) { s.v = b.dataset.tlwV; redraw(el); } else if (b.dataset.tlwPick) { s.f.pick = b.dataset.tlwPick; redraw(el); } else go(el);
  });
  doc.addEventListener('input', function (e) { var i = e.target; if (i.dataset && i.dataset.tlwF) works[i.closest('[data-tlw]').dataset.tlw].f[i.dataset.tlwF] = i.value; });
  doc.addEventListener('keydown', function (e) { if (e.key === 'Enter' && e.target.dataset && e.target.dataset.tlwF) { e.preventDefault(); go(e.target.closest('[data-tlw]')); } }, true);
  window.ToolWork = {html: html};

  /* ---------- 5. «Инструмент» у ломаемого предмета ---------- */
  doc.addEventListener('click', function (e) {
    var b = e.target.closest && e.target.closest('[data-bkt-open], [data-bkt-roll], [data-bkt-do]'); if (!b) return;
    if (b.dataset.bktOpen) { var m = b.closest('details.menu'); if (m) m.open = false; return void open(b.dataset.bktOpen); }
    var card = b.closest('[data-bkt-card]'), err = card.querySelector('.tlu-err');
    if (b.dataset.bktRoll) {
      var src = card.querySelector('[data-bkt-chk]'), data = JSON.parse(src.textContent);
      dlg.close();          // окно броска живёт под верхним слоем: сперва закрыть это
      return void window.Checks.open(data, data.checks[b.dataset.bktRoll], src.dataset.bktChk);
    }
    send(b.dataset.bktDo, new FormData(), b, err);
  });
  function send(url, fd, b, err) {
    b.disabled = true; err.hidden = true;
    post(url, fd).then(function (j) {
      dlg.close(); if (window.Toast) window.Toast.ok(j.text); if (window.livePoll) window.livePoll(true);
    }, function (x) { b.disabled = false; err.textContent = net(x); err.hidden = false; });
  }
  function mend() {          // ремонт: поля выбранного инструмента, часы и — у Мастера — сколько хитов станет
    var f = dlg.querySelector('[data-bkt-form]'); if (!f) return;
    var tool = (f.querySelector('[name=tool]:checked') || f.elements.tool).value, h = +f.querySelector('[name=hours]:checked').value, d = f.elements.d1;
    f.querySelectorAll('[data-bkt-for]').forEach(function (x) { x.hidden = x.dataset.bktFor !== tool; });
    if (d) d.disabled = d.closest('[data-bkt-for]').hidden;
    var ch = f.querySelector('[data-bkt-h]'), to = f.querySelector('[data-bkt-to]');
    if (ch) ch.textContent = h;
    if (to) to.textContent = Math.min(+f.dataset.top, +f.dataset.hp + 10 * h * (d && !d.disabled && d.value && +d.value + +f.dataset.bonus >= (+f.dataset.dc || 15) ? 2 : 1));
  }
  doc.addEventListener('input', function (e) { if (e.target.closest && e.target.closest('[data-bkt-form]')) mend(); });
  doc.addEventListener('submit', function (e) {
    var f = e.target.closest('[data-bkt-form]'); if (!f) return;
    e.preventDefault();
    send(f.action, new FormData(f), e.submitter || f.querySelector('.btn'), f.closest('[data-bkt-card]').querySelector('.tlu-err'));
  });
  doc.addEventListener('change', function (e) {
    if (e.target.closest && e.target.closest('[data-bkt-form]')) return void mend();
    if (e.target.name !== 'bkt-who') return;
    get(e.target.closest('[data-bkt-card]').dataset.url + '?who=' + e.target.value).then(function (h) {
      dlg.innerHTML = h; dlg.querySelector('[name=bkt-who]:checked').focus(); mend();
    }, function (x) { if (window.Toast) window.Toast.error(net(x)); });
  });
  doc.querySelectorAll('[data-tool-work]').forEach(function (el) {          // обычное окно короткого отдыха (templates/rest.html)
    var w = JSON.parse(el.querySelector('script').textContent);
    el.insertAdjacentHTML('beforeend', html(w, 'page'));
    el.addEventListener('toolwork:done', function (e) { if (e.detail.heal || e.detail.work && e.detail.work.done) setTimeout(function () { location.reload(); }, 900); });
  });
})();
