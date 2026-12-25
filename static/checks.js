/* Окно проверки: обычно / с преимуществом / с помехой, разбор бонусов, предупреждения от состояний.
   Кубики бросаются за столом; здесь можно вписать выпавшее и записать в лог. */
(function () {
  'use strict';
  var CFG = window.LIVE || {};
  var esc = function (s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]; }); };
  var fmt = function (n) { return (n >= 0 ? '+' : '−') + Math.abs(n); };
  var box;

  function list(title, items, cls) {
    if (!items || !items.length) return '';
    return '<div class="roll-sec ' + cls + '"><b>' + title + '</b><ul>' + items.map(function (x) { return '<li>' + iconize(esc(x)) + '</li>'; }).join('') + '</ul></div>';
  }

  function open(data, c, hero) {
    if (!box) {
      box = document.createElement('div');
      box.id = 'roll-modal'; box.className = 'check-modal roll-modal'; box.hidden = true;
      box.setAttribute('role', 'dialog'); box.setAttribute('aria-modal', 'true');
      document.body.appendChild(box);
      box.addEventListener('click', function (e) { if (e.target === box) close(); });
      document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && !box.hidden) close(); });
    }
    var mode = c.fail.length ? 'normal' : (c.dis.length && !c.adv.length ? 'dis' : (c.adv.length && !c.dis.length ? 'adv' : 'normal'));
    // из чего бонус — по нажатию на само число (пунктир, общая подсказка «откуда это число» .xv ниже в этом файле)
    var xv = JSON.stringify({t: 'Бонус ' + fmt(c.bonus_n), l: c.parts.map(function (p) { return [p[0], fmt(p[1])]; }).concat([['Итого к броску', fmt(c.bonus_n)]])});
    // тот же вид, что у всех окон бросков: кто и бонус → ▲/▼ → причины → к20 → «Можно добавить» → итог → кнопки
    var h = '<div class="check-card roll-card rq-card chk-card"><button type="button" class="roll-x" aria-label="Закрыть">×</button>' +
      '<div class="rq-eyebrow">' + ic('u-dice') + '<span>' + (/^sv:/.test(c.key) ? 'Спасбросок' : 'Проверка') + '</span></div><h2>' + esc(c.both ? c.short : c.name) + '</h2>' +
      '<p class="rq-hero">' + esc(data.name) + (c.both ? ' · ' + esc(c.tool) : '') + '</p><div class="rq-who"><span class="rq-bonus"><small>Бонус</small><b class="xv" tabindex="0" role="button" data-xv="' + esc(xv) + '" aria-label="Бонус ' + fmt(c.bonus_n) + ': из чего он">' + fmt(c.bonus_n) + '</b></span>' +
      (c.dc ? '<span class="rq-bonus tlu-rdc"><small>' + (c.dc_sure ? 'Сл' : 'Обычно Сл') + '</small><b>' + c.dc + '</b></span>' : c.dc_secret ? '<span class="rq-bonus tlu-rdc"><small>Сл знает</small><b>Мастер</b></span>' : '') + '</div>' +
      '<div class="rq-modes seg radio-seg chk-mode" role="radiogroup" aria-label="Как бросаете">' +
      [['normal', 'Обычный'], ['adv', '▲ Преимущество'], ['dis', '▼ Помеха']].map(function (m) {
        return '<label><input type="radio" name="roll-mode" value="' + m[0] + '"' + (m[0] === mode ? ' checked' : '') + '><span>' + m[1] + '</span></label>';
      }).join('') + '</div>' +
      // проверка навыка: подходит инструмент, которым герой владеет, — преимущество, если Мастер согласен (turntables/tool_uses.py)
      (c.tools ? '<div class="tlu-aid" role="group" aria-label="Поможет инструмент">' + c.tools.map(function (t, i) {
        return '<button type="button" data-aid="' + i + '" aria-pressed="false">▲ ' + esc(t.n) + '<small>' + esc(t.t) + '. Если Мастер согласен</small></button>'; }).join('') + '</div>' : '') +
      '<p class="roll-how"></p>' +
      list(ic('u-blocked') + ' Автоматический провал', c.fail, 'fail') +
      list('▼ Помеха', c.dis, 'dis') + list('▲ Преимущество', c.adv, 'adv') +
      (c.adv.length && c.dis.length ? '<p class="small muted">Преимущество и помеха отменяют друг друга, бросается один к20.</p>' : '') +
      list('Учтите', c.notes, 'notes');
    if (data.can_log) {
      h += '<form class="roll-form rq-form" novalidate>' +
        '<div class="rq-dice"><label class="rq-die"><span class="rq-d1">Выпало на к20</span><input name="d1" type="number" min="1" max="20" inputmode="numeric" autocomplete="off" placeholder="—"></label>' +
        '<label class="rq-die rq-d2 d2" hidden><span>Вторая кость</span><input name="d2" type="number" min="1" max="20" inputmode="numeric" autocomplete="off" placeholder="—"></label></div>' +
        '<div class="chk-extras rq-extras"></div><p class="rq-sum" aria-live="polite"></p>' +
        '<details class="roll-note-box"><summary class="linkbtn small">Заметка в лог</summary><input name="note" maxlength="120" placeholder="напр. ищет ловушки у двери" aria-label="Заметка в лог"></details>' +
        '<div class="row check-btns"><button class="btn">' + ic('u-scroll') + ' Записать в лог</button><button type="button" class="btn btn-ghost roll-close">Закрыть</button></div>' +
        '<p class="muted small roll-msg" role="status"></p></form>';
    } else {
      h += '<p class="small">Бросьте за столом и назовите результат Мастеру.</p>' +
        '<div class="row check-btns"><button type="button" class="btn roll-close">Понятно</button></div>';
    }
    box.innerHTML = h + '</div>';
    box.hidden = false;
    if (window.Layers && Layers.holdToasts) Layers.holdToasts();       // уведомления от других подождут, пока окно открыто
    var card = box.querySelector('.roll-card'), f = box.querySelector('.roll-form'), extra = 0;
    if (f && hero && window.RollExtras) {       // «Везунчик», «Указание», «Вдохновение барда» — прямо в этом окне
      RollExtras.mount(box.querySelector('.chk-extras'), {hero: hero, kind: /^sv:/.test(c.key) ? 'save' : 'check', key: c.key, label: c.name,
        d1: function () { return f.d1; }, onSum: function (s) { extra = s; update(); }, onD1: function (v) { f.d1.value = v; update(); }});
    }
    var cur = function () { return box.querySelector('input[name=roll-mode]:checked').value; };
    function update() {
      var m = cur();
      box.querySelector('.roll-how').innerHTML = m === 'normal'
        ? 'Бросьте <b>один к20</b>.'
        : 'Бросьте <b>два к20</b>: в зачёт пойдёт <b>' + (m === 'adv' ? 'больший' : 'меньший') + '</b>.';
      if (!f) return;
      box.querySelector('.roll-how').hidden = f.d1.readOnly;          // «Знамение» уже встало вместо броска
      var two = m !== 'normal', sum = box.querySelector('.rq-sum');
      f.querySelector('.d2').hidden = !two;
      f.querySelector('.rq-dice').classList.toggle('two', two);
      f.querySelector('.rq-d1').textContent = two ? 'Первая кость' : 'Выпало на к20';
      var d1 = +f.d1.value, d2 = +f.d2.value;
      if (!(d1 >= 1 && d1 <= 20)) { sum.classList.remove('ready'); sum.textContent = 'Впишите выпавшее, и сайт посчитает итог.'; return; }
      var d = two && d2 >= 1 && d2 <= 20 ? (m === 'adv' ? Math.max(d1, d2) : Math.min(d1, d2)) : d1;
      sum.classList.add('ready');
      sum.innerHTML = '<span class="rq-eq">' + d + ' <i>' + fmt(c.bonus_n) + '</i>' + (extra ? ' <i>+' + extra + '</i>' : '') + '</span> = <b>' + (d + c.bonus_n + extra) + '</b>' +
        (d === 20 ? '<span class="rq-verdict ok">натуральная 20!</span>' : d === 1 ? '<span class="rq-verdict bad">натуральная 1</span>' : '');
    }
    card.querySelectorAll('[data-aid]').forEach(function (b) { b.onclick = function () {
      var on = b.getAttribute('aria-pressed') !== 'true';
      card.querySelectorAll('[data-aid]').forEach(function (x) { x.setAttribute('aria-pressed', String(on && x === b)); });
      var r = box.querySelector('input[name=roll-mode][value=' + (on ? c.dis.length ? 'normal' : 'adv' : mode) + ']');
      r.checked = true; r.dispatchEvent(new Event('change', {bubbles: true}));
      if (f) f.note.value = on ? c.tools[b.dataset.aid].n : '';
    }; });
    card.addEventListener('input', update);
    card.addEventListener('change', update);
    card.querySelectorAll('.roll-close, .roll-x').forEach(function (b) { b.onclick = close; });
    if (f) f.addEventListener('submit', function (e) {
      e.preventDefault();
      var msg = box.querySelector('.roll-msg');
      if (!(+f.d1.value >= 1 && +f.d1.value <= 20)) { msg.textContent = 'Впишите, что выпало на к20 (от 1 до 20).'; msg.className = 'small roll-msg bad'; f.d1.focus(); return; }
      var fd = new FormData(f);
      fd.set('csrf_token', CFG.csrf); fd.set('key', c.key); fd.set('mode', cur()); if (extra) fd.set('extra', extra);
      fetch(data.url, {method: 'POST', body: fd, credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}})
        .then(function (r) { return r.json().catch(function () { return {error: r.status === 403 ? 'Сейчас записывать нельзя: сессия не идёт или данные вносит Мастер.' : 'Не удалось записать.'}; }); })
        .then(function (j) {
          if (j.error) { msg.textContent = j.error; msg.className = 'small roll-msg bad'; return; }
          msg.textContent = j.say || '✓ Записано: ' + j.text; msg.className = j.say ? 'roll-msg ok rq-said' : 'small roll-msg ok'; msg.scrollIntoView({block: 'nearest'});
          var m = cur(), d1 = +f.d1.value, d2 = +f.d2.value;       // натуральные 20 и 1 — сцена с костью (static/live.js, natural)
          var nat = m !== 'normal' && d2 >= 1 && d2 <= 20 ? (m === 'adv' ? Math.max(d1, d2) : Math.min(d1, d2)) : d1;
          if (nat !== 20 && nat !== 1 && window.FX && FX.sig) FX.sig('dice');      // натуральные 20 и 1 звучат своей сценой
          if (window.liveNatural) window.liveNatural(m !== 'normal' && d2 >= 1 && d2 <= 20 ? (m === 'adv' ? Math.max(d1, d2) : Math.min(d1, d2)) : d1, data.name, c.name);
          f.querySelector('button.btn').disabled = true;
          if (window.livePoll) window.livePoll(true);
          setTimeout(close, j.say ? 2200 : 1400);
        });
    });
    update();
    setTimeout(function () { (f ? f.d1 : card.querySelector('.roll-close')).focus(); }, 30);
  }
  function close() { if (box) { box.hidden = true; box.innerHTML = ''; } }
  window.Checks = {open: open};          // окно инструмента (static/tool-uses.js)

  document.addEventListener('click', function (e) {
    var b = e.target.closest('[data-chk][data-key]');
    if (!b) return;
    var src = document.getElementById('chk-' + b.dataset.chk);
    if (!src) return;
    var data = JSON.parse(src.textContent);
    var c = data.checks[b.dataset.key];
    if (c) { e.preventDefault(); open(data, c, b.dataset.chk); }
  });
})();

/* «Откуда это число»: подсказка с разбором у значений с пунктиром (.xv). Срабатывает раньше окна броска. */
(function () {
  'use strict';
  var esc = function (s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]; }); };
  var pop = null, owner = null, openedAt = 0;
  function close() { if (pop) { pop.remove(); pop = null; owner = null; } }
  function show(el) {
    if (owner === el) { close(); return; }
    close();
    var e; try { e = JSON.parse(el.dataset.xv); } catch (err) { return; }
    pop = document.createElement('div');
    pop.className = 'xv-pop'; pop.setAttribute('role', 'tooltip');
    var rows = (e.l || []).map(function (r) {
      return '<tr class="' + (r[2] ? 'cur' : '') + (/^Итого/.test(r[0]) ? ' sum' : '') + '"><td>' + esc(r[0]) + '</td><td>' + (r[3] ? '<span class="xv-max">(MAX)</span> ' : '') + esc(r[1]) + (r[2] ? ' ◂' : '') + '</td></tr>';
    }).join('');
    pop.innerHTML = '<b class="xv-t">' + esc(e.t) + '</b>' + (rows ? '<table>' + rows + '</table>' : '') + (e.n ? '<p>' + esc(e.n) + '</p>' : '');
    document.body.appendChild(pop);
    owner = el; openedAt = Date.now();
    var r = el.getBoundingClientRect(), vw = document.documentElement.clientWidth, vh = window.innerHeight;
    var pw = pop.offsetWidth, ph = pop.offsetHeight;
    var left = Math.max(8, Math.min(r.left + r.width / 2 - pw / 2, vw - pw - 8));
    var top = r.bottom + 8 + ph <= vh ? r.bottom + 8 : Math.max(8, r.top - 8 - ph);
    pop.style.left = left + 'px'; pop.style.top = top + 'px';
  }
  document.addEventListener('click', function (ev) {
    var el = ev.target.closest && ev.target.closest('.xv');
    if (el) { ev.preventDefault(); ev.stopPropagation(); show(el); return; }
    if (pop && !pop.contains(ev.target)) close();
  }, true);
  document.addEventListener('keydown', function (ev) {
    if (ev.key === 'Escape') close();
    var el = ev.target.closest && ev.target.closest('.xv');
    if (el && (ev.key === 'Enter' || ev.key === ' ')) { ev.preventDefault(); ev.stopPropagation(); show(el); }
  }, true);
  window.addEventListener('scroll', function () { if (Date.now() - openedAt > 400) close(); }, true);
  window.addEventListener('resize', close);
})();
