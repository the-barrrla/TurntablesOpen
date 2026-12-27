/* «Недуги» (turntables/afflictions.py, poisons.py): окна, которые открывает static/live.js, и окно «Нанести яд» с инвентаря.
   Окна собираются из частей окна броска (kit из live.js) — как у ран в static/wounds.js, поэтому файл идёт после него. */
(function () {
  'use strict';
  var W = window.Wounds; if (!W) return;
  function esc(s) { return String(s === null || s === undefined ? '' : s).replace(/[&<>"']/g, function (m) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[m]; }); }
  var ICONS = {psn: 'u-poison', ill: 'u-ill', mad: 'u-mad', lyc: 'u-moon', fear: 'u-eye', heart: 'u-heart', hurt: 'u-heart'};

  /* ---------- спасбросок от яда: за врага вписывает Мастер, за героя — игрок ---------- */
  W.win.poison = function (c, box, k) {
    var why = (c.adv || []).map(function (x) { return '▲ ' + esc(x); }).concat((c.dis || []).map(function (x) { return '▼ ' + esc(x); }));
    return {h: k.rollWin({cls: 'save-card psn-win', icon: 'u-poison', eyebrow: c.eyebrow, title: 'Спасбросок ' + c.ab, dc: c.dc,
      bonus: c.bonus === null || c.bonus === undefined ? '' : c.bonus, who: '<b>' + esc(c.name) + '</b>',
      what: '<b>' + esc([c.poison, c.n === null || c.n === undefined ? '' : (c.poison ? 'выпало ' : 'Выпало ') + c.n].filter(Boolean).join(', ')) + '</b><span class="psn-terms">' + esc(c.text) + '</span>' +
        (why.length ? '<span class="psn-why">' + why.join(', ') + '</span>' : ''),
      enter: c.can_enter, modes: true, adv: c.mode, btns: c.can_enter ? k.OKFAIL + k.later(c) : k.later(c),
      pre: c.dice ? '<label class="psn-dmg"><span><b>Урон ядом: ' + esc(c.dice) + '</b><small>' + (c.half ? 'при успехе половина' : 'нужен при провале') + '</small></span>' +
        '<input name="dmg" type="number" min="0" max="999" inputmode="numeric" autocomplete="off" placeholder="—"></label>' : '',
      away: 'Бросьте к20 за столом и назовите результат Мастеру, он его внесёт.'}),
      after: function (f) {
        k.bindRoll(box, f, c.dc, function (r, ok) {
          var err = box.querySelector('.roll-err');
          if (f.dmg && f.dmg.value === '' && (!ok || c.half)) { err.textContent = 'Впишите, сколько выпало на ' + c.dice + '.'; err.hidden = false; f.dmg.focus(); return; }
          var fd = new FormData(); fd.set('result', ok ? 'ok' : 'fail'); fd.set('roll', r.d); fd.set('total', r.total);
          if (f.dmg) fd.set('dmg', f.dmg.value);
          k.post(c.url, fd, c.key, c.hero_id ? {d: r.d, who: c.name, what: 'спасбросок от яда'} : null);
        });
      }};
  };

  /* ---------- карточка о своём герое: «Яд подействовал», «Болезнь прошла» ---------- */
  W.win.affnote = function (c, box, k) {
    return {h: '<div class="check-card roll-card rq-card aff-note is-' + esc(c.icon || 'ill') + (c.tone ? ' is-' + esc(c.tone) : '') + '"><span class="aff-ic">' +
      window.ic(ICONS[c.icon] || 'u-ill') + '</span><h2>' + esc(c.title) + '</h2><p class="rq-hero">' + esc(c.about || c.name) + '</p>' +
      (c.text ? '<p class="rq-what">' + esc(c.text) + '</p>' : '') +
      ((c.lines || []).length ? '<ul class="aff-now' + (c.head ? ' is-list' : '') + '">' + (c.head ? '<li class="aff-now-h"><b>' + esc(c.head) + '</b></li>' : '') + c.lines.map(function (l) { return '<li>' + (l[0] ? '<b>' + esc(l[0]) + '</b>' : '') + (l[1] ? '<span>' + esc(l[1]) + '</span>' : '') + '</li>'; }).join('') + '</ul>' : '') +
      '<form class="check-form"><div class="row check-btns"><button class="btn">' + esc(c.btn || 'Хорошо') + '</button>' +
      (c.no ? '<button type="button" class="btn btn-ghost mad-refuse">Не хочу это играть</button>' : '') + '</div></form></div>',
      after: function (f) {
        f.addEventListener('submit', function (e) { e.preventDefault(); k.post(c.url, new FormData(), c.key); });
        var no = box.querySelector('.mad-refuse');
        if (no) no.addEventListener('click', function () { k.post(c.no, new FormData(), c.key); });          /* строка замолчит, дальше решает Мастер */
      }};
  };

  /* ---------- «Что со мной, решат кости»: к100 и 1к10 у игрока ---------- */
  W.win.madroll = function (c, box, k) {
    function die(name, text, max) {
      return '<label class="mad-die"><span>' + text + '</span><input name="' + name + '" type="number" min="1" max="' + max + '" inputmode="numeric" autocomplete="off" placeholder="—"></label>';
    }
    return {h: '<div class="check-card roll-card rq-card aff-note is-mad mad-win"><span class="aff-ic">' + window.ic('u-mad') + '</span><h2>' + esc(c.title) + '</h2><p class="rq-hero">' + esc(c.name) + '</p>' +
      '<p class="rq-what">' + esc(c.text) + '</p><form class="check-form" novalidate><div class="mad-dice' + (c.dur ? ' two' : '') + '">' + die('d100', 'Выпало на к' + c.die, c.die) + (c.dur ? die('dur', 'Выпало на 1к10', 10) : '') + '</div>' +
      '<div class="mad-alt" hidden><p>Тут решает ещё один к100.</p>' + die('alt', 'Второй к100', 100) + '</div>' +
      '<p class="roll-err flash flash-error" role="alert" hidden></p><div class="row check-btns"><button class="btn">Узнать, что со мной</button>' + k.later(c) + '</div></form></div>',
      after: function (f) {
        var err = box.querySelector('.roll-err'), alt = box.querySelector('.mad-alt');
        function two() { var n = +f.d100.value; return (c.alts || []).some(function (r) { return r[0] <= n && n <= r[1]; }); }
        f.addEventListener('input', function () { err.hidden = true; alt.hidden = !two(); });
        f.addEventListener('submit', function (e) {
          e.preventDefault();
          var bad = [f.d100, f.dur, two() ? f.alt : null].filter(function (i) { return i && !(+i.value >= 1 && +i.value <= +i.max); })[0];
          if (bad) { err.textContent = 'Впишите, что выпало: от 1 до ' + bad.max + '.'; err.hidden = false; bad.focus(); return; }
          var b = f.querySelector('.btn'), fd = new FormData(f); fd.set('csrf_token', csrf()); b.disabled = true;
          fetch(c.url, {method: 'POST', body: fd, credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}}).then(function (r) { return r.json(); }).then(function (j) {
            if (!j.ok) throw j.error || 'Не вышло.';
            window.liveSkip(c.key); refresh();
          }).catch(function (x) { b.disabled = false; err.textContent = typeof x === 'string' ? x : 'Нет связи. Попробуйте ещё раз.'; err.hidden = false; });
        });
      }};
  };

  /* ---------- «Мастер просит бросок»: «Любой бросок», «Страх» — у каждого своя форма ---------- */
  document.addEventListener('change', function (e) {
    var t = e.target; if (!t.matches || !t.matches('input[name=rq-ask]')) return;
    var root = t.closest('.rq-panel');
    root.querySelectorAll('[data-ask-for]').forEach(function (f) { f.hidden = f.dataset.askFor !== t.value; });
  });
  function dcChips(f) { f.querySelectorAll('[data-fear-dc]').forEach(function (b) { b.setAttribute('aria-pressed', String(b.dataset.fearDc === f.dc.value)); }); }
  document.addEventListener('input', function (e) { if (e.target.name === 'dc' && e.target.closest('.fear-ask')) dcChips(e.target.form); });
  document.addEventListener('click', function (e) {
    var b = e.target.closest && e.target.closest('[data-fear-dc]'); if (!b) return;
    var f = b.closest('form'); f.dc.value = b.dataset.fearDc; dcChips(f);
  });

  /* ---------- окно Мастера «Недуги»: виды приходят с сервера, формы отвечают, куда идти дальше ---------- */
  var Aff = window.Aff = {view: 'now', busy: false, n: 0};
  function win() { return document.getElementById('aff-dialog'); }
  function csrf() { return (window.LIVE || {}).csrf || (document.querySelector('input[name=csrf_token]') || {}).value || ''; }
  Aff.open = function (view, quiet) {
    var d = win(); if (!d) return;
    var body = d.querySelector('.aff-dialog-body');
    Aff.view = view || 'now';
    if (!d.open) { body.innerHTML = '<p class="muted aff-load"><span class="fb-dots"><i></i><i></i><i></i></span> Загрузка…</p>'; d.showModal(); }
    var n = ++Aff.n;                       /* ответ на прошлый вид не должен лечь поверх нового */
    Aff.busy = true;
    fetch(d.dataset.url + '?view=' + encodeURIComponent(Aff.view), {credentials: 'same-origin', cache: 'no-store'})
      .then(function (r) { if (!r.ok || r.redirected) throw 0; return r.text(); })
      .then(function (h) {
        if (n !== Aff.n) return;
        Aff.busy = false;
        if (quiet && h === Aff.last) return;
        Aff.last = h; body.innerHTML = h; if (!quiet) d.scrollTop = 0;
        body.querySelectorAll('[data-aff-form]').forEach(shown);
        document.dispatchEvent(new CustomEvent('aff:view', {detail: body}));
      }).catch(function () { if (n !== Aff.n) return; Aff.busy = false; if (!quiet) body.innerHTML = '<p class="flash flash-error">Не удалось открыть. Закройте окно и попробуйте ещё раз.</p>'; });
  };
  /* живое обновление: ждём бросков — ответы появляются сами; число, которое Мастер как раз вписывает, не трогаем */
  Aff.tick = function () {
    var d = win(); if (!d || !d.open || Aff.busy || !/^(now|save)/.test(Aff.view)) return;
    var a = document.activeElement;
    if (a && d.contains(a) && /^(INPUT|TEXTAREA|SELECT)$/.test(a.tagName) || Aff.view !== 'now' && !d.querySelector('[data-aff-live]') || d.querySelector('.aff-roll:not([hidden]) input:not(:placeholder-shown)')) return;
    Aff.open(Aff.view, true);
  };
  function err(text) { var d = win(), p = d && d.querySelector('.aff-err'); if (!p) return; p.textContent = text; p.hidden = false; p.scrollIntoView({block: 'nearest'}); }
  function send(url, fd, btn, after) {
    fd.set('csrf_token', csrf());
    if (btn) btn.disabled = true;
    return fetch(url, {method: 'POST', body: fd, credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}}).then(function (r) { return r.json(); }).then(function (j) {
      if (btn) btn.disabled = false;
      if (!j.ok) { err(j.error || 'Не вышло.'); return; }
      if (after) { after(j); return; }
      if (j.toast && window.Toast) Toast.ok(j.toast);
      if (j.close) { win().close(); refresh(); return; }
      Aff.open(j.go || 'now'); refresh();
    }).catch(function () { if (btn) btn.disabled = false; err('Нет связи. Попробуйте ещё раз.'); });
  }
  /* «так увидит игрок»: текст и галочки формы сразу отражаются в примере */
  function gates(f) {
    f.querySelectorAll('[data-aff-if]').forEach(function (b) {            /* блок виден, пока поле равно одному из значений */
      var p = b.dataset.affIf.split('='), el = f.elements[p[0]], one = el && (el.tagName ? el : el[0]);
      var v = !el || one.disabled ? '' : el.type === 'checkbox' ? (el.checked ? '1' : '') : el.value;      /* поле само спрятано — его условие не выполнено */
      b.hidden = p[1].split('|').indexOf(v) < 0;
      b.querySelectorAll('input, select, textarea').forEach(function (x) { x.disabled = b.hidden; });
    });
  }
  function shown(f) {
    gates(f);
    f.querySelectorAll('select, input[type=radio][data-set]:checked').forEach(function (s) {                  /* что написано под полем, зависит от выбранной строки */
      var o = s.options ? s.options[s.selectedIndex] : s, set = o && o.dataset.set && JSON.parse(o.dataset.set); if (!set) return;
      Object.keys(set).forEach(function (k) {
        f.querySelectorAll('[data-aff-set="' + k + '"]').forEach(function (x) { x.textContent = set[k]; });
        f.querySelectorAll('[data-aff-val="' + k + '"]').forEach(function (x) {
          if (x.dataset.from === s.value) return;
          x.dataset.from = s.value; x.value = set[k];
        });
        f.querySelectorAll('[data-aff-radio="' + k + '"]').forEach(function (x) {
          if (x.dataset.from === s.value) return;
          x.dataset.from = s.value; x.checked = x.value === set[k];
          if (x.checked && x.closest('.seg')) x.closest('.seg').dispatchEvent(new Event('change'));      /* ползунок (static/motion.js) едет следом; дальше событие не идёт */
        });
      });
    });
    f.querySelectorAll('[data-aff-text]').forEach(function (x) {         /* надпись кнопки по выбранному способу */
      var i = x.dataset.affText.indexOf(':'), el = f.elements[x.dataset.affText.slice(0, i)], t = JSON.parse(x.dataset.affText.slice(i + 1))[el && el.value];
      if (t) x.textContent = t;
    });
    f.querySelectorAll('[data-aff-mirror]').forEach(function (i) {
      f.querySelectorAll('[data-aff-mirror-to="' + i.dataset.affMirror + '"]').forEach(function (o) { o.textContent = i.value || o.dataset.empty || ''; o.hidden = !o.textContent; });
    });
    f.querySelectorAll('[data-aff-show]').forEach(function (i) {
      var k = i.dataset.affShow, o = f.querySelector('[data-aff-shown="' + k + '"]'), n = k === 'name' && f.querySelector('[data-aff-name]');
      if (o) o.hidden = !i.checked;
      if (n) { n.dataset.full = n.dataset.full || n.textContent; n.textContent = i.checked ? n.dataset.full : n.dataset.affName; }
    });
    gates(f);                                                             /* списки могли сменить поля, от которых зависят блоки */
  }
  /* «Свести с ума»: выпавшее на к100 сразу выбирает строку таблицы */
  function madRow(t) {
    if (t.dataset.madDie === undefined || !t.value) return;
    var list = t.closest('.mad-kind').querySelector('.mad-rows'), r = [].filter.call(list.querySelectorAll('input'), function (i) { return +i.dataset.lo <= +t.value && +t.value <= +i.dataset.hi; })[0];
    if (!r) return;
    r.checked = true;
    list.scrollTop += r.closest('label').getBoundingClientRect().top - list.getBoundingClientRect().top - 6;
  }
  /* урон яда: выпало одно число, у каждого своя доля; исправленное руками больше не пересчитываем */
  function dose(t) {
    var box = t.closest('[data-psn-hit]'); if (!box) return;
    if (t.dataset.cut !== undefined) { t.dataset.mine = '1'; return; }
    if (t.dataset.psnN === undefined) return;
    box.querySelectorAll('[data-cut]').forEach(function (i) {
      if (i.dataset.mine) return;
      i.value = t.value === '' ? '' : (i.dataset.cut ? i.dataset.cut.split(',') : []).reduce(function (n, d) { return Math.floor(n / d); }, +t.value);
    });
  }
  document.addEventListener('input', function (e) { var f = e.target.closest && e.target.closest('[data-aff-form]'); if (f) { dose(e.target); madRow(e.target); shown(f); } });
  document.addEventListener('change', function (e) { var f = e.target.closest && e.target.closest('[data-aff-form]'); if (f) shown(f); });
  document.addEventListener('submit', function (e) {
    var f = e.target.closest('[data-aff-form]'), r = e.target.closest('[data-aff-roll]');
    if (!f && !r) return;
    e.preventDefault();
    var fd = new FormData(e.target), b = e.submitter || e.target.querySelector('button:not([type=button])');
    if (e.submitter && e.submitter.name) fd.set(e.submitter.name, e.submitter.value);
    send(e.target.getAttribute('action'), fd, b, r ? function () { Aff.open(Aff.view); refresh(); } : null);
  });
  document.addEventListener('click', function (e) {
    if (!e.target.closest) return;
    var m = e.target.closest('[data-aff-msg]');
    if (m) { e.preventDefault(); e.stopPropagation(); letter(JSON.parse(m.dataset.affMsg)); return; }
    var o = e.target.closest('[data-aff-open]');
    if (o) { e.preventDefault(); e.stopPropagation(); Aff.open(o.dataset.affOpen); return; }
    var g = e.target.closest('[data-aff-go]');
    if (g) { Aff.open(g.dataset.affGo); return; }
    var p = e.target.closest('[data-aff-post]');
    if (p) {
      var fd = new FormData(), x = JSON.parse(p.dataset.fields || '{}');
      Object.keys(x).forEach(function (k) { fd.set(k, x[k]); });
      send(p.dataset.affPost, fd, p, p.hasAttribute('data-aff-stay') ? function (j) { if (j.toast && window.Toast) Toast.ok(j.toast); refresh(); } : null);
      return;
    }
    var n = e.target.closest('[data-aff-enter]');
    if (n) { n.hidden = true; win().querySelectorAll('.aff-roll').forEach(function (f) { f.hidden = false; }); var i = win().querySelector('.aff-roll input'); if (i) i.focus(); return; }
    var q = e.target.closest('[data-aff-dialog]');
    if (q) { win().close(); var b = document.querySelector('[data-dialog="' + q.dataset.affDialog + '"]'); if (b) b.click(); }
  }, true);

  /* «Прислать видение», «Подать повод», «Написать лично»: окно послания уже с этим игроком и нужным видом */
  function letter(x) {
    var d = document.getElementById('msg-dialog'), f = d && d.querySelector('.msg-form'); if (!f) return;
    var a = win(); if (a && a.open) a.close();
    f.querySelectorAll('input[name^=to_]').forEach(function (i) { i.checked = i.name === 'to_0' && i.value === String(x.to); });
    var s = f.querySelector('input[name=style][value="' + x.style + '"]'), n = f.querySelector('input[name=sign_mode][value=none]');
    if (n && x.style !== 'note') { n.checked = true; n.closest('.seg').dispatchEvent(new Event('change')); }
    if (s) s.checked = true;
    (s || n).dispatchEvent(new Event('change', {bubbles: true}));
    var to = f.querySelector('input[name=to_0]:checked'); if (to) to.dispatchEvent(new Event('change', {bubbles: true}));
    d.showModal();
    f.querySelector('textarea[name=body_0]').focus({preventScroll: true});
  }

  /* ---------- «Нанести» на флаконе с ядом: на что ---------- */
  var dlg = null;
  function refresh() { if (window.liveRefreshNow) window.liveRefreshNow(); else location.reload(); }
  function openCoat(btn) {
    var url = btn.dataset.poison;
    btn.disabled = true;
    fetch(url, {credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}}).then(function (r) { return r.json(); }).then(function (j) {
      btn.disabled = false;
      if (!j.ok) { if (window.Toast) Toast.error(j.error || 'Не вышло.'); return; }
      if (!dlg) { dlg = document.createElement('dialog'); dlg.className = 'modal psn-dlg'; dlg.setAttribute('aria-labelledby', 'psn-dlg-t'); document.body.appendChild(dlg); }
      dlg.innerHTML = '<h2 id="psn-dlg-t">' + window.ic('u-poison') + '<span>' + esc(j.name) + '</span></h2><p class="psn-lead">' + esc(j.text) + '</p>' +
        (j.targets.length || j.field ? '<form method="dialog">' + (j.field ? '<label class="psn-field"><span class="psn-q">' + esc(j.field) + '</span><input name="text" maxlength="240" autocomplete="off" required placeholder="' + esc(j.hold) + '"></label>'
          : '<fieldset class="psn-pick"><legend class="psn-q">' + esc(j.ask || 'На что нанести?') + '</legend>' + j.targets.map(function (t, i) {
          return '<label class="plate"><input type="radio" name="target" value="' + t.id + '"' + (i ? '' : ' checked') + '><span><b>' + esc(t.name) + '</b>' + (t.sub ? '<small>' + esc(t.sub) + '</small>' : '') + '</span></label>';
        }).join('') + '</fieldset>') + '<p class="psn-note">' + (j.combat ? 'В бою это действие. ' : '') + esc(j.note || 'Флакон потратится.') + '</p>' +
          '<div class="row"><button class="btn" value="ok">' + esc(j.btn || 'Нанести') + '</button><button type="button" class="btn btn-ghost" data-close-dialog>Отмена</button></div></form>'
          : '<p class="psn-note">' + esc(j.none || 'Не на что: нужно рубящее или колющее оружие, стрелы, болты или иглы.') + '</p><div class="row"><button type="button" class="btn btn-ghost" data-close-dialog>Понятно</button></div>');
      var f = dlg.querySelector('form');
      if (f) f.addEventListener('submit', function (e) {
        e.preventDefault();
        var fd = new FormData(f), b = f.querySelector('.btn'); fd.set('csrf_token', (window.LIVE || {}).csrf || document.querySelector('input[name=csrf_token]').value);
        b.disabled = true;
        fetch(url, {method: 'POST', body: fd, credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}}).then(function (r) {
          if (r.status === 403) throw 'Сейчас менять нельзя.';
          return r.json();
        }).then(function (a) {
          if (a.error) throw a.error;
          dlg.close(); if (window.Toast && a.message) Toast.ok(a.message); refresh();
        }).catch(function (er) { b.disabled = false; if (window.Toast) Toast.error(typeof er === 'string' ? er : 'Не удалось. Проверьте связь и повторите.'); });
      });
      dlg.showModal();
    }).catch(function () { btn.disabled = false; if (window.Toast) Toast.error('Нет связи. Попробуйте ещё раз.'); });
  }
  /* «Скрытое в сцене»: болезнь, яд или опасность может быть вовсе не заметить, Сл обнаружения тогда пустая */
  document.addEventListener('change', function (e) {
    if (!e.target.matches || !e.target.matches('select[data-secret-kind]')) return;
    var dc = e.target.form && e.target.form.elements.dc, harm = e.target.value === 'harm', free = harm || e.target.value === 'hazard';
    if (dc) { dc.required = !free; dc.placeholder = free ? 'не заметить' : ''; }
    [['title', 'Сточный канал'], ['text', 'Вода цветёт, у берега дохлая рыба…']].forEach(function (x) {
      var i = e.target.form && e.target.form.elements[x[0]]; if (!i) return;
      if (!i.dataset.ph) i.dataset.ph = i.placeholder;
      i.placeholder = harm ? x[1] : i.dataset.ph;
    });
  });
  document.addEventListener('click', function (e) {
    var b = e.target.closest && e.target.closest('[data-poison]');
    if (b) { e.preventDefault(); openCoat(b); }
  });

  /* по ссылкам со страницы «Всё своё» (turntables/own_all.py) окно открывается само: #aff=<вид окна «Недуги»>, #go=<кнопка>:<значение>[:вид] */
  window.addEventListener('load', function () {
    var h = decodeURIComponent(location.hash), m = /^#aff=([\w:-]+)$/.exec(h), g = /^#go=(trap-edit|scr-own|scr-own-id|bn-own):([\w-]*)(?::(trap|hazard))?$/.exec(h);
    if (!m && !g) return;
    history.replaceState(null, '', location.pathname + location.search);       // обновили страницу — окно само не выскакивает
    if (m) { Aff.open(m[1]); return; }
    var b = document.querySelector('[data-' + g[1] + '="' + g[2] + '"]' + (g[3] ? '[data-kind="' + g[3] + '"]' : ''));
    if (b) b.click();
  });
})();
