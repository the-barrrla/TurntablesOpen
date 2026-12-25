/* «Тихая сессия» (turntables/calm.py): без звуков и сцен на весь экран, вместо сцены — короткое сообщение.
   Состояние приносит опрос: /live → calm (список кампаний), /tv/state → calm (да или нет), при открытии страницы — window.LIVE.calm.
   Кто спрашивает Calm.on(): FX.scene, FX.out, FX.scan (static/fx.js), FX.finals (static/fx-final.js), HeroCards (static/hero-cards.js),
   signal (static/live.js) и sound (static/tv.js). Музыка, вступление и материалы сюда не заглядывают — их включает Мастер.
   Сцена с force: true идёт и в тишине: её запустил сам Мастер. Подключается после fx-*.js и до intro.js и live.js. */
(function () {
  'use strict';
  var FX = window.FX, doc = document, CFG = window.LIVE || {}, tv = !!window.TV;
  if (!FX) return;
  var list = CFG.calm || [], state = false, hold = 0;
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]; }); }
  function plural(n, a, b, c) { var m = n % 10, h = n % 100; return m === 1 && h !== 11 ? a : m >= 2 && m <= 4 && (h < 12 || h > 14) ? b : c; }
  function names(rows, f) { return (rows || []).map(f).filter(Boolean).join(', '); }

  /* ---------- что сказать вместо сцены: [значок, заголовок, строка, сколько секунд] ---------- */
  function things(items) { return names(items, function (i) { return i.k === 'coins' ? i.s : i.n && i.n + (i.q > 1 ? ' ×' + i.q : ''); }); }
  function order(d) { return names((d.order || []).slice(0, 10), function (p) { return p.name; }) + ((d.order || []).length > 10 ? '…' : ''); }
  function share(h) { return [things(h.items), h.coins].filter(Boolean).join(', ') || 'ничего'; }
  function chest(d) { return ['u-chest', d.note ? 'Опознано' : 'Новая добыча', things(d.items) + (+d.more ? ' и ещё ' + d.more : '') + (d.coins ? ', ' + d.coins : '')]; }
  function chapter(d, zero, one) { return ['u-scroll', d.number === 0 ? zero : (d.number ? 'Сессия ' + d.number : 'Сессия') + ' ' + one, d.title || '']; }
  function shape(d) { return ['u-shape', d.who || 'Облик', d.form || '']; }
  function pair(d) { return [d.who, d.target].filter(Boolean).join(' → '); }
  function nat(d) { return [d.who, d.what].filter(Boolean).join(', '); }
  var SAY = {
    'combat-start': function (d) { return ['u-combat', 'Бой начался', order(d)]; },
    initiative: function (d) { return ['u-combat', 'Порядок ходов', order(d), 8]; },
    'combat-end': function (d) { return ['u-flag', 'Бой окончен', d.rounds ? 'Раундов: ' + d.rounds : '']; },
    'crit-hit': function (d) { return ['u-combat', 'Критический удар', pair(d)]; },
    nat20: function (d) { return ['u-dice', 'Натуральная 20', nat(d)]; },
    nat1: function (d) { return ['u-dice', 'Натуральная 1', nat(d)]; },
    death: function (d) { return ['u-skull', 'Гибель героя', [d.name, d.sub].filter(Boolean).join(', '), 8]; },
    resurrect: function (d) { return ['u-heart', 'Возвращение к жизни', d.name || '', 8]; },
    // единственная сцена с правилом: игрок бросает к4 и узнаёт, когда герой очнётся
    stable: function (d) { return ['u-heart', (d.name || 'Герой') + ': смерть отступила', 'Спасброски от смерти больше не нужны. 1к4 — через сколько часов герой очнётся с 1 хитом.', 16]; },
    level: function (d) { return ['u-levelup', 'Новый уровень' + (d.to ? ': ' + d.to : ''), [d.name, d.cls].filter(Boolean).join(', ')]; },
    'session-start': function (d) { return chapter(d, 'Пролог начался', d.resumed ? 'продолжается' : 'началась'); },
    'session-end': function (d) { return chapter(d, 'Пролог завершён', 'завершена'); },
    'short-rest': function (d) { return ['u-rest-short', 'Короткий отдых', d.from && d.to ? d.from + ' – ' + d.to : '']; },
    'rest-done': function (d) {
      var n = (d.heroes || []).reduce(function (s, h) { return s + Math.max(0, (+h.hp1 || 0) - (+h.hp0 || 0)); }, 0);
      return ['u-rest-short', 'Привал окончен', n ? 'Отряд восстановил ' + n + ' ' + plural(n, 'хит', 'хита', 'хитов') : ''];
    },
    'long-rest': function () { return ['u-rest-long', 'Долгий отдых завершён', '']; },
    'rest-broken': function (d) { return ['u-rest-long', 'Отдых прерван', d.sub || 'Силы не восстановились']; },
    loot: function (d) { return ['u-chest', d.note || 'Новая добыча', d.sub || '']; },
    'loot-one': chest, 'loot-cards': chest,
    'loot-distributed': function (d) {
      var my = tv ? [] : (d.mine || []).map(function (i) { return (d.heroes || [])[i]; }).filter(Boolean);
      return my.length ? ['u-coins', 'Ваша доля', my.length > 1 ? names(my, function (h) { return h.n + ': ' + share(h); }) : share(my[0]), 10]
        : ['u-coins', 'Добыча поделена', d.heroes ? (d.heroes.map(function (h) { return h.n + ': ' + share(h); }).join('; ')) : d.sub || '', 10];
    },
    smash: function (d) { return ['u-smash', d.name || 'Предмет', d.word || '']; },
    'journal-done': function (d) { return ['u-flag', d.title || 'Запись в журнале', (d.kind || 'Задание') + ': выполнено']; },
    'shape-enter': shape,
    'shape-revert': function (d) { return ['u-shape', d.who || 'Герой', 'снова в своём облике']; },
    valhalla: function (d) { return ['u-users', 'Воины Валгаллы', (d.who || 'Герой') + ': ' + d.n + ' ' + plural(+d.n, 'воин', 'воина', 'воинов')]; },
    'lyc-turn': function (d) { return ['u-moon', d.who || 'Герой', 'Облик: ' + (d.beast || 'зверь') + (d.form === 'hybrid' ? ', гибрид' : '')]; },
    'lyc-back': function (d) { return ['u-moon', d.who || 'Герой', 'снова в своём облике']; },
    travel: function (d) { var n = Math.round(+d.days || 0); return ['u-compass', d.to || 'Новое место', n ? n + ' ' + plural(n, 'день', 'дня', 'дней') + ' пути' : 'Отряд на новом месте']; },
    'hero-cards': function (d) {
      var c = d.cards || [], who = names(c, function (x) { return x.hero && x.hero.name; });
      return c.length && c[0].kind === 'fight' ? ['u-portrait', 'Бой раскрыл героя', who] : ['u-portrait', c.length > 1 ? 'Новые герои в отряде' : 'Новый герой в отряде', who];
    },
    handout: null, 'loot-card': null          // материал открывается сразу окном; карта сундука без сундука ни о чём не говорит
  };
  SAY['combat-hold'] = SAY['combat-start']; SAY['rest-hold'] = SAY['short-rest'];

  // сцена, которой нет в списке (новая, травма, «Массивный урон»): её собственные слова, без рисунка
  function words(name, d) {
    var sc = FX.sceneVersion && FX.sceneVersion(name) === 'new' ? FX.SCENES_NEXT[name] : FX.SCENES[name], got = '';
    try { got = sc.build(d).html; } catch (e) { return null; }
    var box = new DOMParser().parseFromString(got, 'text/html');
    function text(sel) { return [].map.call(box.querySelectorAll(sel), function (x) { return x.textContent.trim(); }).filter(Boolean).join('. '); }
    var title = text('.fxs-title, .fxn-title, .wd-boom-t b');
    return title ? ['u-info', title, text('.fxs-sub, .fxn-sub, .wd-boom-t em')] : null;
  }

  /* ---------- сообщение ---------- */
  var up = 0, later = [];
  function place() {
    var box = doc.querySelector(tv ? '.hush-tv' : '.toasts');
    if (!box) { box = doc.createElement('div'); box.className = tv ? 'hush-tv' : 'toasts'; box.setAttribute('aria-live', 'polite'); doc.body.appendChild(box); }
    return box;
  }
  function say(t) {
    if (up >= 3) { later.push(t); return; }           // разом не больше трёх, остальные ждут
    up++;
    var el = doc.createElement('div'), gone = false, secs = t[3] || 6;
    el.className = 'hush-note'; el.setAttribute('role', 'status');
    el.innerHTML = '<span class="hush-ic">' + (window.ic ? window.ic(t[0]) : '') + '</span><span class="hush-t"><b>' + esc(t[1]) + '</b>' + (t[2] ? '<span>' + esc(t[2]) + '</span>' : '') + '</span>';
    function close() {
      if (gone) return; gone = true; el.classList.add('out');
      setTimeout(function () { el.remove(); up--; if (later.length) say(later.shift()); }, 300);
    }
    el.addEventListener('click', close);
    place().appendChild(el);
    setTimeout(close, (tv ? secs + 2 : secs) * 1000);
  }
  // о добыче игрокам уже пришло обычное уведомление с тем же списком — второй раз не говорим
  function told(what) { return !!what && [].some.call(doc.querySelectorAll('.toasts > .toast'), function (x) { return x.textContent.indexOf(what) >= 0; }); }

  // зовёт FX.scene: true — сцены не будет
  FX.calm = function (name, d) {
    if (!state || (d && d.force)) return false;
    d = d || {};
    // «Бой!» и привал больше не ждут людей в сцене: окна инициативы и костей хитов приходят обычной очередью (FX.tableSync их не трогает)
    if (/^(combat|short|rest)-(start|hold|rest)$/.test(name)) d.state = 'calm';
    var f = SAY[name], t = f ? f(d) : f === null ? null : words(name, d);
    if (!t) return true;
    if (!tv && name.indexOf('loot') === 0 && name !== 'loot-distributed') {
      setTimeout(function () { if (!told(d.sub || (d.items && d.items[0] || {}).n)) say(t); }, 250);
    } else say(t);
    return true;
  };

  /* ---------- включено ли ---------- */
  function apply(now) {
    if (now !== state) { state = now; if (FX.hush) FX.hush(); }
    if (tv) return;
    var on = {}; list.forEach(function (c) { on[c.cid] = 1; });
    doc.querySelectorAll('[data-calm]').forEach(function (b) {
      var is = !!on[b.dataset.calm];
      b.setAttribute('aria-pressed', (b.dataset.calmSet ? is === (b.dataset.calmSet === '1') : is) ? 'true' : 'false');
    });
    doc.querySelectorAll('[data-calm-chip]').forEach(function (b) { b.hidden = !list.length; });
    doc.querySelectorAll('[data-calm-line]').forEach(function (b) { b.hidden = !state; });
  }
  function update(l) {
    list = l || [];
    apply(list.some(function (c) { return c.live || String(c.cid) === String(CFG.cid); }));
  }
  function set(cid, want) {
    var fd = new FormData(); fd.set('csrf_token', CFG.csrf); fd.set('on', want ? '1' : '0');
    return fetch(String(CFG.url || '/live').replace(/live$/, 'campaign/' + cid + '/calm'), {method: 'POST', body: fd, credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}})
      .then(function (r) { if (!r.ok || r.redirected) throw r.status; return r.json(); })
      .then(function (j) { hold = Date.now() + 1200; update(j.calm); });        // опрос, ушедший до нажатия, вернёт прежнее — секунду его не слушаем
  }
  window.Calm = {on: function () { return state; }, tv: function (now) { apply(!!now); }, update: update};
  if (tv) return;
  doc.addEventListener('live-data', function (e) { if (Date.now() > hold) update(e.detail && e.detail.calm); });
  doc.addEventListener('click', function (e) {
    var b = e.target.closest && e.target.closest('[data-calm], [data-calm-chip]'); if (!b || b.disabled) return;
    var off = b.hasAttribute('data-calm-chip'), want = !off && (b.dataset.calmSet ? b.dataset.calmSet === '1' : b.getAttribute('aria-pressed') !== 'true');
    b.disabled = true;
    (off ? Promise.all(list.map(function (c) { return set(c.cid, false); })) : set(b.dataset.calm, want)).then(function () {
      if (window.Toast) Toast.ok(want ? 'Тихая сессия включена: звуков и больших сцен нет ни у кого' : 'Тихая сессия выключена');
    }).catch(function () { if (window.Toast) Toast.error('Не удалось переключить. Обновите страницу.'); }).then(function () { b.disabled = false; });
  });
  update(list);
})();
