/* Раны по вариантам Руководства Мастера (turntables/wounds.py): окна, которые открывает static/live.js, и кнопки в строках боя
   и листа (templates/_wounds.html). Кости настоящие: сайт показывает таблицу и принимает выпавшее.
   Wounds.win[вид](c, box, kit) → {h: разметка, after: fn(форма)}; kit — части окна броска из live.js. */
(function () {
  'use strict';
  var W = window.Wounds = {win: {}};
  var CFG = window.LIVE || {};
  function $$(s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); }
  function esc(s) { return String(s === null || s === undefined ? '' : s).replace(/[&<>"']/g, function (m) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[m]; }); }
  function rng(a, b) { return a === b ? '' + a : a + '–' + b; }

  /* ---------- таблица под полем: выпавшая строка подсвечивается ---------- */
  function rows(list, cls) {
    return '<ul class="wd-tab ' + (cls || '') + '">' + list.map(function (r) {
      return '<li data-a="' + r[0] + '" data-b="' + r[1] + '"><b>' + rng(r[0], r[1]) + '</b><span>' + r[2] + '</span></li>';
    }).join('') + '</ul>';
  }
  function light(box, d) {
    var t = box.querySelector('.wd-tab'); if (!t) return;
    $$('li', t).forEach(function (l) { l.classList.toggle('on', d !== null && d >= +l.dataset.a && d <= +l.dataset.b); });
    t.classList.toggle('picked', d !== null);
  }
  function rowOf(list, d) { return list.filter(function (r) { return d >= r[0] && d <= r[1]; })[0] || null; }
  W.rows = rows; W.light = light;

  /* ---------- «Массивный урон» ---------- */
  var SHOCK = [
    [1, 1, 'Хиты падают до 0', 'Без сознания, дальше спасброски от смерти', 'zero'],
    [2, 3, 'Хиты падают до 0, но стабилен', 'Без сознания, спасброски от смерти не нужны', 'stable'],
    [4, 5, 'Ошеломлён', 'До конца своего следующего хода', 'stun'],
    [6, 7, 'Нет реакций, ▼ атаки и проверки', 'До конца своего следующего хода', 'daze'],
    [8, 10, 'Нет реакций', 'До конца своего следующего хода', 'noreact']];
  W.win.shock = function (c, box, k) {
    var table = c.stage === 'table', pc = c.akey.indexOf('pc:') === 0;
    var step = !table && c.queue > 1 ? '<div class="wd-queue"><b>1 из ' + c.queue + '</b><span>потом ' + (c.conc && c.queue === 2 ? 'концентрация: «' + esc(c.conc) + '»' : 'ещё броски') + '</span></div>' : '';
    if (!table) {
      var h = k.rollWin({cls: 'save-card wd-shock', icon: 'u-warning', eyebrow: 'Массивный урон', title: 'Спасбросок Телосложения', dc: c.dc,
        bonus: c.bonus === null || c.bonus === undefined ? '' : c.bonus, who: '<b>' + esc(c.name) + '</b>',
        what: '<span class="wd-hit"><b>' + c.n + '</b> урона одним ударом</span><span class="wd-half" aria-hidden="true"><i style="width:' + Math.min(100, 100 * c.n / c.max).toFixed(1) + '%"></i><u></u></span><small>порог ' + c.half + ': половина от ' + c.max + '</small>',
        enter: c.can_enter, modes: true, btns: c.can_enter ? k.OKFAIL : k.later(c), away: 'Бросьте к20 за столом и назовите результат Мастеру, он его внесёт.'});
      return {h: h.replace('<div class="rq-eyebrow">', step + '<div class="rq-eyebrow">'), after: function (f) {
        k.bindRoll(box, f, c.dc, function (r, ok) {
          var fd = new FormData(); fd.set('key', c.akey); fd.set('sid', c.sid); fd.set('result', ok ? 'ok' : 'fail'); fd.set('roll', r.d); fd.set('total', r.total);
          k.post(c.url, fd, c.key, pc ? {d: r.d, who: c.name, what: 'массивный урон'} : null);
        });
      }};
    }
    return {h: k.rollWin({cls: 'save-card wd-shock', icon: 'u-warning', eyebrow: 'Массивный урон', title: 'Последствие', who: '<b>' + esc(c.name) + '</b>',
      enter: c.can_enter, label: 'Выпало на к10', max: 10, btns: c.can_enter ? '<button class="btn">Записать</button>' : k.later(c),
      away: 'Бросьте к10 за столом и назовите результат Мастеру, он его внесёт.'}).replace('<div class="rq-extras">', rows(SHOCK) + '<div class="rq-extras">'),
      after: function (f) {
        var sum = box.querySelector('.rq-sum'), err = box.querySelector('.roll-err');
        var calc = function () {
          var d = k.dieOf(f), r = d === null ? null : rowOf(SHOCK, d);
          light(box, d); sum.classList.toggle('ready', !!r);
          sum.innerHTML = r ? '<span class="wd-res">' + r[2] + '</span><small class="wd-res-s">' + r[3] + '</small>' : '';
          return d;
        };
        f.addEventListener('input', function () { err.hidden = true; calc(); }); calc();
        f.addEventListener('submit', function (e) {
          e.preventDefault(); var d = calc();
          if (d === null) { err.textContent = 'Впишите число от 1 до 10.'; err.hidden = false; f.d1.focus(); return; }
          var fd = new FormData(); fd.set('key', c.akey); fd.set('sid', c.sid); fd.set('result', 'table'); fd.set('d10', d);
          k.post(c.url, fd, c.key);
        });
      }};
  };

  /* ---------- «Пометка» (turntables/marking.py): помеченный уходит, бьём вслед. Бросок — в окне «Действие», как у любой атаки ---------- */
  W.win.markhit = function (c, box) {
    var hero = !!c.hero, back = document.querySelector('[data-vtt-json]') ? '&next=' + encodeURIComponent(location.pathname + location.search) : '';          // с поля — обратно на поле
    setTimeout(function () {
      var no = box.querySelector('[data-mh=no]'); if (!no) return;
      no.onclick = function () {
        no.disabled = true; if (window.liveSkip) liveSkip(c.key);
        send(c.url, {pid: c.pid}, [no]);
      };
    }, 0);
    return {h: '<div class="check-card roll-card rq-card wd-behind-win"><div class="rq-eyebrow">' + (window.liveIc ? liveIc('u-flag') : '') + '<span>Атака по возможности</span></div>' +
      '<h2>' + esc(c.target) + ' уходит!</h2><p class="rq-hero"><b>' + esc(c.name) + '</b></p>' +
      '<p class="rq-what">' + (c.aoo ? 'Выходит из ' + (hero ? 'вашей ' : '') + 'досягаемости.' : 'Цель помечена ' + (hero ? 'вами' : 'этим врагом') + ' и выходит из досягаемости.') + '</p>' +
      '<ul class="wd-why">' + (c.aoo ? '' : '<li><b class="wd-up">▲</b> <span>Преимущество: цель помечена</span></li>') + '<li>' + (window.liveIc ? liveIc('u-shield') : '') + ' <span>Реакция <b>' + (c.aoo ? 'тратится' : 'не тратится') + '</b></span></li></ul>' +
      '<div class="row check-btns"><a class="btn" href="' + esc(c.go + back) + '">' + (window.liveIc ? liveIc('u-combat') : '') + ' Ударить</a>' +
      '<button type="button" class="btn btn-ghost" data-mh="no">Пропустить</button></div></div>', after: null};
  };

  /* ---------- «Длительные травмы» (turntables/injuries.py) ---------- */
  var INJ = [
    [1, 1, 'Потеря глаза', '▼ Внимательность и дальнобойные атаки', 'inj-eye'],
    [2, 2, 'Потеря руки', 'Двуручное оружие недоступно', 'inj-arm'],
    [3, 3, 'Потеря ноги', 'Скорость вдвое меньше', 'inj-leg'],
    [4, 4, 'Хромота', 'Скорость меньше на 5 фт.', 'inj-limp'],
    [5, 7, 'Внутренняя травма', 'Перед действием спасбросок ТЕЛ Сл 15', 'inj-internal'],
    [8, 10, 'Сломанные рёбра', 'Перед действием спасбросок ТЕЛ Сл 10', 'inj-ribs'],
    [11, 13, 'Ужасный шрам', '▼ Убеждение, ▲ Запугивание', 'inj-scar'],
    [14, 16, 'Гноящаяся рана', 'Каждые сутки максимум хитов меньше на 1', 'inj-fester'],
    [17, 20, 'Небольшой шрам', 'Только память о бое', 'inj-small']];
  function ic(n) { return window.liveIc ? liveIc(n) : ''; }
  function dots(n, m) { var h = ''; for (var i = 0; i < m; i++) h += '<i' + (i < n ? ' class="on"' : '') + '></i>'; return '<span class="wd-dots-r" aria-hidden="true">' + h + '</span>'; }
  function picks() {
    return '<div class="wd-picks">' + INJ.map(function (r) { return '<button type="button" data-sp="' + r[4] + '"><b>' + r[2] + '</b><small>' + r[3] + '</small></button>'; }).join('') + '</div>';
  }
  // ответ из окна: окно закрывается, только когда сервер принял (второй потерянный глаз — подскажет бросить ещё раз)
  function reply(c, f, box, then) {
    f.key = c.akey; if (c.iid) f.iid = c.iid;
    return send(c.url, f, $$('button', box)).then(function (j) { if (j && j.ok) { if (window.liveSkip) liveSkip(c.key); if (then) then(); } });
  }
  function card(o) {        // окно без кости: выбор кнопками
    return '<div class="check-card roll-card rq-card save-card wd-wound ' + (o.cls || '') + '">' + (o.fig || '') + '<div class="rq-eyebrow">' + ic(o.icon || 'u-skull') + '<span>' + esc(o.eyebrow || 'Длительная травма') + '</span></div>' +
      '<h2>' + esc(o.title) + '</h2>' + (o.what ? '<p class="rq-what">' + o.what + '</p>' : '') + (o.body || '') + '<div class="row check-btns">' + o.btns + '</div></div>';
  }
  function wire(box, c) {
    setTimeout(function () {
      $$('[data-do]', box).forEach(function (b) { b.onclick = function () { reply(c, {'do': b.dataset.do}, box); }; });
      var p = box.querySelector('[data-more]'), g = box.querySelector('.wd-picks');
      if (p && g) { g.hidden = true; p.onclick = function () { g.hidden = !g.hidden; p.setAttribute('aria-expanded', !g.hidden); p.textContent = g.hidden ? 'Выбрать рану' : 'Назад'; $$('[data-do]', box).forEach(function (b) { b.hidden = !g.hidden; }); }; }
      $$('.wd-picks [data-sp]', box).forEach(function (b) { b.onclick = function () { reply(c, {'do': 'pick', sp: b.dataset.sp}, box); }; });
    }, 0);
  }
  W.win['inj-ask'] = function (c, box, k) {
    wire(box, c);
    return {h: card({title: c.name + ': грозит травма', what: esc(c.what), body: picks(), cls: 'wd-ask',
      btns: '<button type="button" class="btn" data-do="give">Дать к20</button><button type="button" class="btn btn-ghost" data-more aria-expanded="false">Выбрать рану</button><button type="button" class="btn btn-ghost" data-do="skip">Пропустить</button>'}), after: null};
  };
  W.win['inj-loss'] = function (c, box) {
    wire(box, c);
    return {h: card({title: c.name + ': ' + c.wound.toLowerCase(), what: 'На к20 выпало ' + c.d20 + '. Рана останется, пока её не вылечит «Регенерация».', cls: 'wd-ask',
      btns: '<button type="button" class="btn" data-do="keep">Оставить</button><button type="button" class="btn btn-ghost" data-do="scar">Заменить на шрам</button>'}), after: null};
  };
  W.win['inj-roll'] = function (c, box, k) {
    return {h: k.rollWin({cls: 'save-card wd-shock wd-wound', icon: 'u-skull', eyebrow: 'Длительная травма', title: 'Что с раной?', who: '<b>' + esc(c.name) + '</b>', what: esc(c.what),
      enter: c.can_enter, btns: c.can_enter ? '<button class="btn">Записать</button>' : k.later(c), away: 'Бросьте к20 за столом и назовите результат Мастеру, он его внесёт.'})
      .replace('<div class="rq-extras">', rows(INJ, 'two') + '<div class="rq-extras">'),
      after: function (f) {
        var sum = box.querySelector('.rq-sum'), err = box.querySelector('.roll-err');
        var calc = function () {
          var d = k.dieOf(f), r = d === null ? null : rowOf(INJ, d);
          light(box, d); sum.classList.toggle('ready', !!r);
          sum.innerHTML = r ? '<span class="wd-res">' + r[2] + '</span><small class="wd-res-s">' + r[3] + '</small>' : '';
          return d;
        };
        f.addEventListener('input', function () { err.hidden = true; calc(); }); calc();
        f.addEventListener('submit', function (e) {
          e.preventDefault(); var d = calc();
          if (d === null) { err.textContent = 'Впишите число от 1 до 20.'; err.hidden = false; f.d1.focus(); return; }
          reply(c, {'do': 'roll', n: d}, box);
        });
      }};
  };
  W.win['inj-got'] = function (c, box) {
    var w = c.wound, small = w.sp === 'inj-small';
    wire(box, c);
    return {h: card({title: w.name, cls: 'wd-got' + (small ? ' mild' : ''), eyebrow: c.name + ': ' + (small ? 'шрам на память' : 'длительная травма'),
      fig: '<div class="wd-got-fig">' + (window.FX && FX.woundFigure ? FX.woundFigure(w.at) : '') + '</div>',
      body: '<ul class="wd-fx">' + w.fx.map(function (x) { return '<li>' + esc(x) + '</li>'; }).join('') + '</ul><p class="wd-cure">' + ic('u-heart') + '<span><small>Чем лечится</small>' + esc(w.cure) + '</span></p>',
      btns: '<button type="button" class="btn" data-do="seen">Понятно</button>'}), after: null};
  };
  // спасброски и Медицина: обычное окно броска, ответ — ok или fail
  function saveWin(act, o) {
    return function (c, box, k) {
      var p = o(c);
      return {h: k.rollWin({cls: 'save-card ' + (p.cls || 'wd-wound'), icon: p.icon || 'u-skull', eyebrow: p.eyebrow, title: p.title, dc: c.dc, bonus: c.bonus === null || c.bonus === undefined ? '' : c.bonus,
        who: '<b>' + esc(p.who || c.name) + '</b>', what: p.what, enter: c.can_enter, modes: true, adv: c.adv && !c.dis ? 'adv' : c.dis && !c.adv ? 'dis' : '', btns: c.can_enter ? (p.btns || k.OKFAIL) : k.later(c),
        away: 'Бросьте к20 за столом и назовите результат Мастеру, он его внесёт.'}).replace('<div class="rq-extras">', (p.mid || '') + '<div class="rq-extras">'),
        after: function (f) {
          k.bindRoll(box, f, c.dc, function (r, ok) {
            reply(c, {'do': act, res: ok ? 'ok' : 'fail', roll: r.d}, box, function () {
              if ((c.pc || act === 'med') && window.liveNatural) liveNatural(r.d, p.who || c.name, p.nat);
              if (act === 'act' && !ok) { var a = document.querySelector('#action-form [name=next]'); setTimeout(function () { location.href = a && a.value ? a.value : location.pathname.replace(/\/action$/, '/party') + '#combat'; }, 500); }
            });
          }, p.words);
        }};
    };
  }
  W.win['inj-act'] = saveWin('act', function (c) {
    return {eyebrow: c.wound, title: 'Спасбросок Телосложения', nat: 'спасбросок перед действием', what: 'Перед действием в бою. Провал: действие потеряно, реакций нет до начала следующего хода.'};
  });
  W.win['inj-dash'] = saveWin('dash', function (c) {
    return {eyebrow: 'Хромота', title: 'Спасбросок Ловкости', nat: 'спасбросок Ловкости', what: esc(c.what)};
  });
  W.win['inj-med'] = saveWin('med', function (c) {
    return {cls: 'wd-heal', icon: 'u-heart', eyebrow: 'Гноящаяся рана', title: 'Мудрость (Медицина)', who: c.healer, nat: 'Медицина', words: ['успех', 'не помогло'],
      what: esc(c.name) + '. ' + esc(c.what), mid: '<div class="wd-dots">' + dots(c.have, 10) + '<small>' + c.have + ' из 10</small></div>',
      btns: '<button class="btn" value="ok">✓ Успех</button><button class="btn btn-danger" value="fail">✗ Не помогло</button>'};
  });
  // чьё действие сейчас записывают — опрос спросит, нужен ли спасбросок перед действием (static/live.js → act=)
  W.acting = function () {
    var f = document.getElementById('action-form'); if (!f || !f.elements.actor) return '';
    var e = f.querySelector('input[name=econ]:checked');
    return !e || e.value === 'action' ? f.elements.actor.value : '';
  };

  /* окно Мастера «Травма»: что уже есть и новая рана */
  var dlg = null;
  function openInj(b, only) {
    var key = b.dataset.key, url = b.dataset.url, name = b.dataset.name, iid = b.dataset.iid || '', list = [];
    try { list = JSON.parse(b.dataset.wounds || '[]'); } catch (e) { list = []; }
    if (!dlg) {
      dlg = document.createElement('dialog'); dlg.className = 'modal wd-dlg'; dlg.setAttribute('aria-labelledby', 'wd-dlg-t');
      document.body.appendChild(dlg);
      dlg.addEventListener('click', function (e) { if (e.target === dlg || e.target.closest('[data-shut]')) dlg.close(); });
    }
    var step = function (w, by, cur) { return '<button type="button" class="btn btn-small btn-ghost" data-go="step" data-mid="' + w.id + '" data-by="' + by + '" aria-label="' + (by > 0 ? 'Прибавить' : 'Убавить') + '"' + (by < 0 && !cur ? ' disabled' : '') + '>' + (by > 0 ? '+' : '−') + '</button>'; };
    var row = function (w) {
      var cnt = w.days !== null && w.days !== undefined ? ['Дни покоя', w.days] : w.med !== null && w.med !== undefined ? ['Медицина', w.med] : null;
      return '<li' + (cnt ? ' class="cnt"' : '') + '><div class="wd-has-t"><b>' + esc(w.name) + '</b><small>' + esc(w.cure) + '</small></div>' +
        (cnt ? '<div class="wd-has-n"><span>' + cnt[0] + '</span>' + step(w, -1, cnt[1]) + '<b>' + cnt[1] + ' из 10</b>' + step(w, 1, cnt[1]) + '</div>' : '') +
        '<div class="wd-has-b">' + (w.pr !== null && w.pr !== undefined ? '<button type="button" class="btn btn-small btn-ghost" data-go="pr" data-mid="' + w.id + '" aria-pressed="' + !!w.pr + '">' + (w.pr ? 'Снять протез' : 'Есть протез') + '</button>' : '') +
        '<button type="button" class="btn btn-small btn-ghost" data-go="heal" data-mid="' + w.id + '">Снять травму</button></div></li>';
    };
    dlg.innerHTML = '<div class="section-head"><h2 id="wd-dlg-t">' + esc(name) + ': ' + (only ? 'какая рана?' : 'травма') + '</h2><button type="button" class="icon-btn" data-shut aria-label="Закрыть">×</button></div>' +
      (!only && list.length ? '<h3>Уже есть</h3><ul class="wd-has">' + list.map(row).join('') + '</ul><h3>Новая рана</h3>' : '') +
      (only ? '' : '<div class="wd-new"><button type="button" class="btn" data-go="new">Дать к20</button><span class="muted small">Или выберите рану сами:</span></div>') + picks();
    dlg.onclick = function (e) {
      var g = e.target.closest('[data-go], [data-sp]'); if (!g) return;
      var f = {key: key};
      if (g.dataset.sp) { f['do'] = only ? 'pick' : 'new'; f.sp = g.dataset.sp; if (iid) f.iid = iid; }
      else { f['do'] = g.dataset.go; if (g.dataset.mid) f.mid = g.dataset.mid; if (g.dataset.by) f.by = g.dataset.by; }
      send(url, f, $$('button', dlg)).then(function (j) { if (j && j.ok) dlg.close(); });
    };
    if (dlg.showModal) dlg.showModal(); else dlg.setAttribute('open', '');
  }
  document.addEventListener('click', function (e) {
    var o = e.target.closest('[data-inj-open]');
    if (o) { e.preventDefault(); var m = o.closest('details.row-more'); if (m) m.open = false; openInj(o, false); return; }
    var box = e.target.closest('[data-inj-box]'); if (!box) return;
    var p = e.target.closest('[data-inj-pick]'), b = e.target.closest('[data-inj]');
    if (p) { openInj({dataset: {key: box.dataset.key, url: box.dataset.url, iid: box.dataset.iid, name: (box.querySelector('h3') || p).textContent.split(':')[0]}}, true); return; }
    if (!b) return;
    e.preventDefault();
    var f = {key: box.dataset.key, 'do': b.dataset.inj}; if (box.dataset.iid) f.iid = box.dataset.iid; if (b.dataset.res) f.res = b.dataset.res;
    if (f['do'] === 'roll') {
      var i = box.querySelector('[data-inj-n]');
      if (!(+i.value >= 1 && +i.value <= 20)) { box.querySelector('.wd-alert-r').textContent = 'Впишите число от 1 до 20.'; i.focus(); return; }
      f.n = i.value;
    }
    send(box.dataset.url, f, $$('button', box));
  });
  document.addEventListener('input', function (e) {
    if (!e.target.matches || !e.target.matches('[data-inj-n]')) return;
    var d = +e.target.value, r = d >= 1 && d <= 20 ? rowOf(INJ, d) : null;
    e.target.closest('[data-inj-box]').querySelector('.wd-alert-r').textContent = r ? r[2] : '';
  });
  document.addEventListener('keydown', function (e) {
    if (e.key !== 'Enter' || !e.target.matches || !e.target.matches('[data-inj-n]')) return;
    e.preventDefault(); e.target.closest('[data-inj-box]').querySelector('[data-inj=roll]').click();
  });
  // силуэты ран в листе героя
  function figures() { $$('[data-wound-fig]').forEach(function (d) { if (!d.firstElementChild && window.FX && FX.woundFigure) d.innerHTML = FX.woundFigure(d.dataset.woundFig); }); }
  if (document.readyState === 'complete') figures(); else window.addEventListener('load', figures);
  document.addEventListener('live:refreshed', figures);

  /* ---------- кнопки в строке боя и в листе ---------- */
  function send(url, fields, btns) {
    var fd = new FormData(); fd.set('csrf_token', CFG.csrf);
    Object.keys(fields).forEach(function (x) { fd.set(x, fields[x]); });
    (btns || []).forEach(function (b) { b.disabled = true; });
    var fail = function (t) { (btns || []).forEach(function (b) { b.disabled = false; }); if (window.Toast) Toast.error(t); else alert(t); };
    return fetch(url, {method: 'POST', body: fd, credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}}).then(function (r) {
      return r.json().catch(function () { return {ok: false, error: r.status === 403 ? 'Сейчас вносить нельзя: данные вносит Мастер или сессия не идёт.' : 'Не удалось записать. Попробуйте ещё раз.'}; });
    }).then(function (j) {
      if (!j.ok) { fail(j.error || 'Не удалось записать. Попробуйте ещё раз.'); return j; }
      if (window.liveNow) liveNow(); else location.reload();
      return j;
    }).catch(function () { fail('Проверьте соединение и попробуйте ещё раз.'); return {ok: false}; });
  }
  W.send = send;
  document.addEventListener('click', function (e) {
    var lv = e.target.closest('[data-mark-leave]');
    if (lv) { e.preventDefault(); send(lv.dataset.url, {key: lv.dataset.who, by: lv.dataset.markLeave}, [lv]); return; }
    var b = e.target.closest('[data-shock]'); if (!b) return;
    var box = b.closest('.wd-alert'), res = b.dataset.shock, f = {key: box.dataset.key, sid: box.dataset.sid, result: res};
    if (res === 'table') {
      var i = box.querySelector('[data-shock-d10]');
      if (!(+i.value >= 1 && +i.value <= 10)) { box.querySelector('.wd-alert-r').textContent = 'Впишите число от 1 до 10.'; i.focus(); return; }
      f.d10 = i.value;
    }
    send(box.dataset.url, f, $$('button', box));
  });
  document.addEventListener('input', function (e) {
    if (!e.target.matches || !e.target.matches('[data-shock-d10]')) return;
    var d = +e.target.value, r = d >= 1 && d <= 10 ? rowOf(SHOCK, d) : null;
    e.target.closest('.wd-alert').querySelector('.wd-alert-r').textContent = r ? r[2] : '';
  });
  // поле к10 лежит внутри большой формы боя: Enter записывает последствие, а не отправляет форму
  document.addEventListener('keydown', function (e) {
    if (e.key !== 'Enter' || !e.target.matches || !e.target.matches('[data-shock-d10]')) return;
    e.preventDefault(); e.target.closest('.wd-alert').querySelector('[data-shock=table]').click();
  });
})();
