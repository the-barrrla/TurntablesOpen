/* Перерыв. Данные приходят опросом: на сайте — /live (live.js → Break.update), на телевизоре —
   /tv/state (tv.js → Break.tv). Время считает сервер: здесь только отсчёт до присланного остатка.
   Игрок: окно поверх любой страницы — подпись, отсчёт, «Продолжим в 20:40», «Я вернулся», «Свернуть» → пилюля с чашкой и «12:34» в шапке.
   Мастер: то же окно с ±минутами, «Закончить сейчас» и отметками, кто вернулся; окно «Начать перерыв» (кнопка с data-brk-start
   на «Отряде» и напоминание «Перерыв?» в шапке) открывается на той же странице и начинает перерыв без перезагрузки.
   ТВ: экран у костра с портретами героев или, если Мастер выбрал на пульте, ночные сцены вместо костра (static/tv-scenes.js). */
(function () {
  'use strict';
  var CFG = window.LIVE || {};
  function ic(name) { return window.ic ? window.ic(name) : ''; }      // иконка из спрайта сайта (base.html)
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"]/g, function (c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]; }); }
  function mmss(sec) { sec = Math.max(0, Math.round(sec)); var m = Math.floor(sec / 60), s = sec % 60; return m + ':' + (s < 10 ? '0' : '') + s; }
  function reduced() { return matchMedia('(prefers-reduced-motion: reduce)').matches || document.documentElement.classList.contains('fx-reduced'); }
  // Отсчёт «как на счётчике»: каждая цифра — своя ячейка. Скачок времени (±минуты, «или до») не подменяет число,
  // а быстро прокручивает его от старого значения к новому с замедлением к концу; цифры катятся вверх, если время
  // прибавили, и вниз, если убавили. Обычный ход секунд — без анимации. При «уменьшить движение» — сразу новое число.
  function clockPaint(el, sec, dir) {
    var txt = mmss(sec), cells = el.children;
    if (cells.length !== txt.length || !el.querySelector('.brk-d')) {
      el.innerHTML = txt.split('').map(function (c) { return '<i class="brk-d"><i>' + c + '</i></i>'; }).join('');
      el.setAttribute('aria-label', txt); return;
    }
    el.setAttribute('aria-label', txt);
    for (var i = 0; i < txt.length; i++) {
      var cell = cells[i], now = cell.lastElementChild;
      if (now.textContent === txt[i]) continue;
      if (!dir) { cell.innerHTML = '<i>' + txt[i] + '</i>'; continue; }
      while (cell.children.length > 1) cell.removeChild(cell.firstElementChild);   // прежняя уходящая цифра
      now.className = dir > 0 ? 'out-up' : 'out-down';
      var n = document.createElement('i'); n.className = dir > 0 ? 'in-up' : 'in-down'; n.textContent = txt[i];
      cell.appendChild(n);
    }
  }
  function clockSet(st, el, left) {
    if (!el) return;
    var to = Math.max(0, Math.round(left));
    st.to = to;
    if (st.el !== el) { st.el = el; if (st.shown != null) clockPaint(el, st.shown, 0); }   // окно перерисовали — начинаем с показанного
    if (st.raf) return;                                         // уже катится — подхватит новую цель
    if (st.shown == null || Math.abs(to - st.shown) < 3 || reduced()) { clockPaint(el, to, 0); st.shown = to; return; }
    var from = st.shown, t0 = performance.now(), dur = 750, last = 0;
    (function step(t) {
      var p = Math.min(1, (t - t0) / dur), e = 1 - Math.pow(1 - p, 3);
      var v = p < 1 ? Math.round(from + (st.to - from) * e) : st.to;
      if (v !== st.shown && (p >= 1 || t - last > 40)) { clockPaint(st.el, v, v > st.shown ? 1 : -1); st.shown = v; last = t; }
      st.raf = p < 1 ? requestAnimationFrame(step) : 0;
    })(t0);
  }
  function store(k, v) { try { if (v === undefined) return sessionStorage.getItem(k); sessionStorage.setItem(k, v); } catch (e) { return null; } }

  var cur = null, endAt = 0, box = null, pill = null, timer = null, done = {}, winClock = {}, tvClock = {};

  function post(url, data) {
    var fd = new FormData(); fd.set('csrf_token', CFG.csrf || '');
    Object.keys(data).forEach(function (k) { fd.set(k, data[k]); });
    return fetch(url, {method: 'POST', body: fd, credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}})
      .then(function (r) { return r.json(); })
      .then(function (j) { if (j && j.ok === false && j.error && window.Toast) Toast.error(j.error); if (j && 'brk' in j) apply(j.brk ? [j.brk] : []); return j; })
      .catch(function () { if (window.Toast) Toast.error('Нет связи с сайтом'); });
  }
  function url(b, tail) { return '/campaign/' + b.cid + '/break' + (tail || ''); }

  function render() {
    var b = cur; if (!b) return;
    var collapsed = store('brk-min:' + b.key) === '1';
    if (!box) {
      box = document.createElement('section'); box.className = 'brk-win'; box.setAttribute('role', 'dialog'); box.setAttribute('aria-labelledby', 'brk-t');
      document.body.appendChild(box);
      box.addEventListener('click', onClick);
      box.addEventListener('submit', function (e) {
        var f = e.target.closest('[data-brk-until]'); if (!f || !cur) return;
        e.preventDefault(); post(url(cur), {action: 'until', until: f.until.value});
      });
    }
    var heroes = (b.heroes || []).map(function (h) {
      return '<li class="brk-hero' + (h.ready ? ' ready' : '') + '">' + (h.portrait ? '<img src="' + esc(h.portrait) + '" alt="">' : '<span class="brk-ini">' + esc(h.name.charAt(0)) + '</span>') +
        '<span>' + esc(h.name) + (h.ready ? ' ✓' : '') + '</span></li>';
    }).join('');
    box.innerHTML = '<div class="brk-cup" aria-hidden="true">' + ic('u-break') + '</div>' +
      '<h2 id="brk-t">Перерыв</h2>' + (b.note ? '<p class="brk-note">' + esc(b.note) + '</p>' : '') +
      '<p class="brk-clock" aria-live="off"><b class="brk-left" role="timer"></b><span>Продолжим в ' + esc(b.until) + '</span></p>' +
      (heroes ? '<ul class="brk-heroes" aria-label="Кто вернулся">' + heroes + '</ul>' : '') +
      (CFG.admin ? '<div class="brk-gm" role="group" aria-label="Время перерыва">' +
         [-5, -1, 1, 5, 10].map(function (d) { return '<button type="button" class="chip" data-brk-add="' + d + '">' + (d > 0 ? '+' : '−') + Math.abs(d) + ' мин</button>'; }).join('') + '</div>' +
         '<form class="brk-until" data-brk-until><label>или до <input type="time" name="until" value="' + esc(b.until) + '" required></label><button class="btn btn-small btn-ghost">Поставить</button></form>' : '') +
      '<div class="brk-acts">' +
        (CFG.admin ? '<button type="button" class="btn" data-brk-end>' + (b.all_back ? 'Все вернулись — продолжаем' : 'Закончить сейчас') + '</button>'
                   : '<button type="button" class="btn' + (b.mine ? ' btn-ghost' : '') + '" data-brk-ready="' + (b.mine ? '0' : '1') + '">' + (b.mine ? '✓ Я вернулся' : 'Я вернулся') + '</button>') +
        '<button type="button" class="btn btn-ghost" data-brk-min>Свернуть</button></div>';
    box.hidden = collapsed;
    box.classList.toggle('soon', (endAt - Date.now()) < 60000);
    if (!pill) {
      pill = document.createElement('button'); pill.type = 'button'; pill.className = 'brk-pill';
      pill.addEventListener('click', function () { store('brk-min:' + cur.key, '0'); render(); });
      var bar = document.querySelector('.topbar'), anchor = bar && bar.querySelector('.searchbox');
      if (bar && anchor) bar.insertBefore(pill, anchor); else (bar || document.body).appendChild(pill);
    }
    pill.hidden = !collapsed;
    pill.setAttribute('aria-label', 'Перерыв — открыть');
    tick();
  }
  function tick() {
    if (!cur) return;
    var left = (endAt - Date.now()) / 1000;
    clockSet(winClock, box && box.querySelector('.brk-left'), left);
    if (pill) pill.innerHTML = ic('u-break') + ' ' + mmss(left);
    if (box) box.classList.toggle('soon', left < 60);
    soon(cur.key, left);
  }
  // «осталась минута»: один раз, когда отсчёт перешёл через 60 с (если окно открыли уже на последней минуте — молчит)
  var lastLeft = {};
  function soon(key, left) {
    var was = lastLeft[key]; lastLeft[key] = left;
    if (was !== undefined && was >= 60 && left < 60 && left > 1 && window.FX && FX.sig) FX.sig('break-min', true);
  }
  function onClick(e) {
    var b = cur; if (!b) return;
    var add = e.target.closest('[data-brk-add]'), end = e.target.closest('[data-brk-end]'), rd = e.target.closest('[data-brk-ready]');
    if (e.target.closest('[data-brk-min]')) { store('brk-min:' + b.key, '1'); render(); return; }
    if (add) post(url(b), {action: 'add', delta: add.dataset.brkAdd});
    if (end) post(url(b), {action: 'end'});
    if (rd) post(url(b, '/ready'), {ready: rd.dataset.brkReady});
  }
  function finish(key) {
    if (done[key]) return; done[key] = true;
    if (window.FX && FX.sig) FX.sig('break-end', true); else if (window.liveSignal) window.liveSignal('turn');
    if (window.Toast) Toast.ok('Перерыв окончен, возвращаемся к игре.', 6000);
  }
  function clear() {
    if (cur) finish(cur.key);
    cur = null; clearInterval(timer); timer = null;
    if (box) box.hidden = true; if (pill) pill.hidden = true;
  }
  // напоминание Мастеру «Перерыв?» (время — в настройках кампании): нажал — окно «Начать перерыв» прямо здесь, «×» — не сейчас
  var nudgePill = null;
  function nudge(list) {
    var n = !cur && (list || []).filter(function (x) { return store('brk-nudge:' + x.key) !== '1'; })[0];
    if (!n) { if (nudgePill) nudgePill.hidden = true; return; }
    if (!nudgePill) {
      nudgePill = document.createElement('span'); nudgePill.className = 'brk-pill brk-nudge';
      var bar = document.querySelector('.topbar'), anchor = bar && bar.querySelector('.searchbox');
      if (bar && anchor) bar.insertBefore(nudgePill, anchor); else (bar || document.body).appendChild(nudgePill);
    }
    nudgePill.innerHTML = '<a href="' + esc(n.url) + '" data-brk-start="' + esc(n.cid) + '">' + ic('u-break') + ' Перерыв?</a>' +
      '<button type="button" aria-label="Не сейчас" title="Не сейчас">×</button>';
    nudgePill.querySelector('button').onclick = function () { store('brk-nudge:' + n.key, '1'); nudgePill.hidden = true; };
    nudgePill.hidden = false;
  }

  /* ---------- Мастер: окно «Начать перерыв» ---------- */
  var startDlg = null, sending = false;
  function two(n) { return (n < 10 ? '0' : '') + n; }
  function startMins() {
    var own = +startDlg.querySelector('[data-brk-own]').value;
    if (own) return Math.round(own);
    var r = startDlg.querySelector('input[name=minutes]:checked'); return r ? +r.value : 15;
  }
  function startEnd() {          // «Продолжим примерно в 21:05» под длительностью
    var m = startMins(), out = startDlg.querySelector('[data-brk-end-at]'), d = new Date(Date.now() + m * 60000);
    out.textContent = m >= 1 && m <= 180 ? 'Продолжим примерно в ' + two(d.getHours()) + ':' + two(d.getMinutes()) : 'От 1 до 180 минут';
  }
  function startForm(cid) {
    if (cur && String(cur.cid) === String(cid)) { store('brk-min:' + cur.key, '0'); render(); return; }   // уже идёт — показать его окно
    if (!startDlg) {
      startDlg = document.createElement('dialog'); startDlg.className = 'modal brk-dlg'; startDlg.setAttribute('aria-labelledby', 'brk-dlg-t');
      document.body.appendChild(startDlg);
      startDlg.addEventListener('click', function (e) { if (e.target.closest('[data-brk-x]')) startDlg.close(); });
      var onEdit = function (e) {
        var seg = startDlg.querySelector('.seg');
        if (e.target.matches('[data-brk-own]') && e.target.value) {      // своё число — снимаем выбор в сегменте
          startDlg.querySelectorAll('input[name=minutes]').forEach(function (r) { r.checked = false; });
          if (e.type === 'input' && seg) seg.dispatchEvent(new Event('change'));
        }
        if (e.target.name === 'minutes') startDlg.querySelector('[data-brk-own]').value = '';
        startEnd();
      };
      startDlg.addEventListener('input', onEdit); startDlg.addEventListener('change', onEdit);
      startDlg.addEventListener('submit', function (e) {
        e.preventDefault();
        if (sending) return;
        var f = e.target, m = startMins(), err = startDlg.querySelector('.brk-err');
        if (!(m >= 1 && m <= 180)) { err.textContent = 'Перерыв может длиться от 1 до 180 минут.'; return; }
        var data = {action: 'start', minutes: m, note: f.note.value};
        if (f.stop_timer.checked) data.stop_timer = '1';
        sending = true; err.textContent = '';
        post(url({cid: startDlg.dataset.cid}), data).then(function (j) {
          sending = false;
          if (!j || !j.ok) { if (j && j.error) err.textContent = j.error; return; }
          startDlg.close();
          if (nudgePill) nudgePill.hidden = true;
          if (window.livePoll) window.livePoll(true);
        });
      });
    }
    startDlg.dataset.cid = cid;
    startDlg.innerHTML = '<form class="brk-form" novalidate>' +
      '<h2 id="brk-dlg-t"><span class="brk-badge" aria-hidden="true">' + ic('u-break') + '</span>Перерыв</h2>' +
      '<p class="muted small">Отсчёт идёт по часам сайта. У игроков откроется окно с таймером, на телевизоре загорится костёр. Начало и конец попадут в лог.</p>' +
      '<div class="brk-box" role="group" aria-labelledby="brk-len-t"><span class="brk-box-t" id="brk-len-t">Сколько отдыхаем</span>' +
        '<div class="seg seg-radio" role="radiogroup" aria-label="Длительность">' + [5, 10, 15, 20, 30].map(function (m) {
          return '<label><input type="radio" name="minutes" value="' + m + '"' + (m === 15 ? ' checked' : '') + '><span>' + m + ' мин</span></label>';
        }).join('') + '</div>' +
        '<div class="brk-own"><label>или своё <input type="number" min="1" max="180" step="1" inputmode="numeric" placeholder="45" data-brk-own aria-label="Своя длительность, минут"> мин</label>' +
        '<output class="brk-end-at" data-brk-end-at aria-live="polite"></output></div>' +
      '</div>' +
      '<label class="brk-box brk-note-f"><span class="brk-box-t">Подпись для игроков</span><input name="note" maxlength="80" placeholder="Например: пицца приехала!"></label>' +
      '<label class="check"><input type="checkbox" name="stop_timer" value="1" checked> Остановить таймер хода, если идёт бой</label>' +
      '<p class="brk-err" role="alert"></p>' +
      '<div class="row brk-dlg-acts"><button class="btn">Начать перерыв</button><button type="button" class="btn btn-ghost" data-brk-x>Отмена</button></div></form>';
    startEnd();
    if (!startDlg.open) startDlg.showModal();
  }
  document.addEventListener('click', function (e) {
    var b = e.target.closest && e.target.closest('[data-brk-start]');
    if (b && !b.disabled && CFG.admin) { e.preventDefault(); startForm(b.getAttribute('data-brk-start')); }
  });
  // старые ссылки «?brk=1» (напоминание из прежней версии): открыть окно на «Отряде» и убрать метку из адреса
  if (/[?&]brk=1/.test(location.search)) {
    try { var u = new URL(location.href); u.searchParams.delete('brk'); history.replaceState(history.state, '', u.pathname + u.search + u.hash); } catch (e) {}
    var opener = document.querySelector('.party-gm-actions [data-brk-start]');
    if (opener && !opener.disabled && CFG.admin) setTimeout(function () { startForm(opener.getAttribute('data-brk-start')); }, 300);
  }
  function apply(list, nudges) {
    if (nudges) setTimeout(function () { nudge(nudges); }, 0);
    var b = (list || []).filter(function (x) { return !x.over; })[0];
    (list || []).forEach(function (x) { if (x.over) finish(x.key); });
    if (!b) { if (cur) clear(); return; }
    if (!cur || cur.key !== b.key) { cancelAnimationFrame(winClock.raf); winClock = {}; }   // новый перерыв — без прокрутки от старого
    cur = b; endAt = Date.now() + b.left * 1000;
    render();
    if (!timer) timer = setInterval(tick, 1000);
  }

  /* ---------- телевизор: экран у костра ---------- */
  var tvBox = null, tvKey = null, tvEnd = 0, tvTimer = null, factI = 0, factT = 0;
  function tv(b) {
    if (!b || b.over) {
      if (tvBox && !tvBox.hidden && tvKey) {
        tvBox.classList.add('brk-back'); tvBox.querySelector('.brk-tv-title').textContent = 'Возвращаемся!';
        if (window.FX && FX.sig) FX.sig('break-end', true);
        setTimeout(function () { tvBox.hidden = true; tvBox.classList.remove('brk-back'); if (window.TVScenes) TVScenes.want('brk', false); }, 3500);
      } else if (window.TVScenes && (!tvBox || tvBox.hidden)) TVScenes.want('brk', false);
      tvKey = null; clearInterval(tvTimer); tvTimer = null; return;
    }
    if (!tvBox) {
      tvBox = document.createElement('div'); tvBox.className = 'brk-tv'; tvBox.setAttribute('role', 'status');
      document.body.appendChild(tvBox);
    }
    if (tvKey !== b.key) { cancelAnimationFrame(tvClock.raf); tvClock = {}; }
    tvKey = b.key; tvEnd = Date.now() + b.left * 1000;
    var heroes = (b.heroes || []).map(function (h, i) {
      // по сторонам костра: чётные — слева, нечётные — справа, дальше от огня — чуть выше
      var k = Math.floor(i / 2), side = i % 2 ? 1 : -1;
      return '<li class="brk-hero' + (h.ready ? ' ready' : '') + '" style="--x:' + (side * (15 + k * 15)) + 'vh;--y:' + (k * 4) + 'vh">' + (h.portrait ? '<img src="' + esc(h.portrait) + '" alt="">' : '<span class="brk-ini">' + esc(h.name.charAt(0)) + '</span>') +
        '<span>' + esc(h.name) + '</span></li>';
    }).join('');
    tvBox.innerHTML = '<div class="brk-fire" aria-hidden="true"><i></i><i></i><i></i></div>' +
      '<ul class="brk-ring">' + heroes + '</ul>' +
      '<div class="brk-tv-text"><p class="brk-tv-eyebrow">' + ic('u-break') + ' Перерыв</p><h1 class="brk-tv-title">Продолжим в ' + esc(b.until) + '</h1>' +
      '<p class="brk-tv-left"></p>' + (b.note ? '<p class="brk-tv-note">' + esc(b.note) + '</p>' : '') +
      ((b.facts || []).length ? '<div class="brk-tv-facts" aria-live="off"><p class="brk-tv-fh">Пока вы отдыхаете</p>' +
        b.facts.map(function (f, i) { return '<p class="brk-fact' + (i === factI % b.facts.length ? ' on' : '') + '"><b>' + esc(f.t) + '</b> ' + esc(f.v) + '</p>'; }).join('') + '</div>' : '') + '</div>';
    clockSet(tvClock, tvBox.querySelector('.brk-tv-left'), b.left);
    tvBox.hidden = false;
    if (window.TVScenes) TVScenes.want('brk', true);      // ночные сцены вместо костра, если выбраны на пульте (static/tv-scenes.js)
    tvBox.classList.toggle('soon', b.left < 60);
    if (!tvTimer) tvTimer = setInterval(function () {
      var left = (tvEnd - Date.now()) / 1000, el = tvBox.querySelector('.brk-tv-left');
      if (++factT % 8 === 0) {      // факт меняется раз в 8 секунд
        var fs = tvBox.querySelectorAll('.brk-fact'); if (fs.length) { factI++; fs.forEach(function (f, i) { f.classList.toggle('on', i === factI % fs.length); }); }
      }
      clockSet(tvClock, el, left);
      tvBox.classList.toggle('soon', left < 60);
      soon('tv:' + tvKey, left);
    }, 1000);
  }

  window.Break = {update: apply, tv: tv};
})();
