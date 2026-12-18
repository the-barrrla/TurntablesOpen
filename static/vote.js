/* Голосование отряда.
   Данные приходят опросом: на сайте — /live (событие 'live-data', ключ vote), на телевизоре — /tv/state (tv.js → PartyVote.tv).
   Мастер: кнопка «Голосование» на «Отряде» → форма (вопрос и 2–6 вариантов) → окно со счётом, «Закрыть голосование», «Отменить».
   Игрок: окно с вариантами через менеджер слоёв (static/layers.js): не выскакивает поверх броска, заставки, послания
   и в ход своего героя — тогда ждёт значком «Голосование» в шапке. Один голос, до закрытия его можно поменять.
   Телевизор: вопрос и столбики, которые растут по мере голосов; после закрытия — победивший вариант.
   Стили — static/vote.css. При «уменьшить движение» столбики меняют высоту без анимации (правило в CSS). */
(function () {
  'use strict';
  var CFG = window.LIVE || {}, doc = document;
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]; }); }
  function ic(name) { return window.ic ? window.ic(name) : ''; }
  function store(k, v) { try { if (v === undefined) return sessionStorage.getItem(k); sessionStorage.setItem(k, v); } catch (e) { return null; } }
  function plural(n, one, few, many) { n = Math.abs(n); return n % 10 === 1 && n % 100 !== 11 ? one : n % 10 >= 2 && n % 10 <= 4 && !(n % 100 >= 12 && n % 100 <= 14) ? few : many; }
  function share(v, n) { return v.voters ? Math.round(100 * n / v.voters) : 0; }       // доля от всех, от кого ждём голос
  function countText(v) { return 'Проголосовали ' + v.total + ' из ' + v.voters; }
  // итог одной строкой: «Выбрано: «В лес» — 3 голоса из 4», «Ничья: …», «Никто не проголосовал»
  function verdict(v) {
    if (!v.total) return 'Никто не проголосовал';
    var names = v.win.map(function (i) { return '«' + v.options[i].t + '»'; }), n = v.options[v.win[0]].n;
    if (v.tie) return 'Ничья: ' + names.join(' и ') + ' — по ' + n + ' ' + plural(n, 'голосу', 'голоса', 'голосов') + '. Решает Мастер';
    return 'Выбрано: ' + names[0] + ' — ' + n + ' ' + plural(n, 'голос', 'голоса', 'голосов') + ' из ' + v.total;
  }

  var LY = window.Layers || {may: function () { return true; }, show: function () {}, hide: function () {}, wait: function () {},
                             dialog: function () { return null; }, typing: function () { return false; }};
  // место в общей очереди окон: ниже броска, заставки, послания, материала и уведомлений; выше дележа добычи и подсказок
  if (LY.PRIO && !LY.PRIO.vote) { LY.PRIO.vote = 55; LY.NAME.vote = 'голосование'; }

  var cur = null, dlg = null, pill = null, sending = false, myTurn = false, sig = '', told = {};

  function post(url, data) {
    var fd = new FormData(); fd.set('csrf_token', (window.LIVE || {}).csrf || '');
    Object.keys(data).forEach(function (k) { [].concat(data[k]).forEach(function (x) { fd.append(k, x); }); });
    return fetch(url, {method: 'POST', body: fd, credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}})
      .then(function (r) { return r.json().catch(function () { return {ok: false, error: r.status === 403 ? 'Голосовать могут только игроки этой кампании.' : 'Не получилось — попробуйте ещё раз.'}; }); });
  }
  function fail(text) { var e = dlg && dlg.querySelector('.vote-err'); if (e) e.textContent = text || ''; else if (text && window.Toast) Toast.error(text); }

  /* ---------- окно голосования: игрок и Мастер ---------- */
  function isOpen() { return !!(dlg && dlg.open); }
  function layer() {
    return {el: dlg, card: dlg, label: 'голосование',
            yield: function () { if (dlg.open) dlg.close(); paintPill(); },
            // вернуться после окна поважнее — но не в ход своего героя: тогда остаётся значок в шапке
            resume: function () { if (cur && cur.status === 'open' && !myTurn && !dlg.open) dlg.showModal(); paintPill(); }};
  }
  function build() {
    dlg = doc.createElement('dialog');
    dlg.className = 'modal modal-sm vote-win'; dlg.setAttribute('aria-labelledby', 'vote-t'); dlg.setAttribute('data-layer', 'vote');
    doc.body.appendChild(dlg);
    dlg.addEventListener('cancel', function (e) { e.preventDefault(); minimize(); });      // Esc сворачивает, а не голосует
    dlg.addEventListener('click', onClick);
  }
  function render() {
    var v = cur; if (!v || !dlg) return;
    var closed = v.status === 'closed', admin = !!v.admin, can = !closed && !admin && v.can_vote;
    var focus = doc.activeElement && dlg.contains(doc.activeElement) ? doc.activeElement.getAttribute('data-vote-opt') : null;
    var rows = v.options.map(function (o, i) {
      var cls = 'vote-opt' + (v.mine === i ? ' mine' : '') + (closed && v.win.indexOf(i) >= 0 ? ' win' : '') + (closed && v.win.indexOf(i) < 0 ? ' lose' : '');
      var inner = '<span class="vote-bar" style="--p:' + share(v, o.n) + '"></span><span class="vote-t">' + esc(o.t) + '</span>' +
        '<b class="vote-n" aria-label="голосов: ' + o.n + '">' + o.n + '</b>' +
        (v.mine === i ? '<small class="vote-mine">ваш голос</small>' : '') +
        (o.who && o.who.length ? '<small class="vote-who">' + esc(o.who.join(', ')) + '</small>' : '');
      return '<li>' + (can ? '<button type="button" class="' + cls + '" data-vote-opt="' + i + '" aria-pressed="' + (v.mine === i) + '">' + inner + '</button>'
                           : '<div class="' + cls + '">' + inner + '</div>') + '</li>';
    }).join('');
    var sub = closed ? verdict(v) + '.'
      : admin ? (v.names ? 'Открытое: всем видно, кто за что.' : 'Тайное: видно только счёт.')
      : can ? (v.mine == null ? 'Выберите вариант. До закрытия голос можно поменять.' : 'Голос учтён. До закрытия его можно поменять.')
      : 'Голосуют игроки этой кампании.';
    var wait = admin && !closed ? (v.all_in ? 'Проголосовали все.' : v.waiting.length ? 'Ещё думают: ' + esc(v.waiting.join(', ')) + '.' : '') : '';
    dlg.innerHTML = '<p class="vote-eyebrow">' + ic('u-users') + ' Голосование отряда</p><h2 id="vote-t">' + esc(v.q) + '</h2>' +
      '<p class="vote-sub' + (closed ? ' vote-verdict' : '') + '">' + esc(sub) + '</p><ul class="vote-opts">' + rows + '</ul>' +
      '<p class="vote-count">' + countText(v) + (wait ? ' · ' + wait : '') + '</p>' +
      '<div class="vote-acts">' +
        (closed ? '<button type="button" class="btn" data-vote-min>Понятно</button>'
          : (admin ? '<button type="button" class="btn" data-vote-close>' + (v.all_in ? 'Все проголосовали — закрыть' : 'Закрыть голосование') + '</button>' +
                     '<button type="button" class="btn btn-ghost" data-vote-cancel>Отменить</button>' : '') +
            '<button type="button" class="btn btn-ghost" data-vote-min>' + (can && v.mine != null ? 'Готово' : 'Свернуть') + '</button>') +
      '</div><p class="vote-err" role="status"></p>';
    if (focus !== null) { var f = dlg.querySelector('[data-vote-opt="' + focus + '"]'); if (f) f.focus(); }
  }
  function open(byUser) {
    if (!cur) return;
    if (!dlg) build();
    if (!isOpen()) {
      // чужое важное окно открыто — не перекрываем его: по нажатию говорим об этом, сами ждём молча
      if (!LY.may('vote') || LY.dialog()) { if (byUser && window.Toast) Toast.info('Сначала закройте открытое окно — голосование подождёт.'); LY.wait('vote', 'голосование'); return; }
      render(); dlg.showModal();
      LY.show('vote', layer());
    } else render();
    store('vote-min:' + cur.key, '0');
    paintPill();
  }
  function minimize() {
    if (cur) store('vote-min:' + cur.key, '1');
    if (isOpen()) dlg.close();
    LY.hide('vote');
    paintPill();
  }
  function onClick(e) {
    var v = cur; if (!v) return;
    var opt = e.target.closest('[data-vote-opt]');
    if (e.target.closest('[data-vote-min]')) { minimize(); return; }
    if (sending) return;
    if (opt) {
      var i = +opt.getAttribute('data-vote-opt');
      if (v.mine === i) return;
      sending = true; fail('');
      post('/campaign/' + v.cid + '/vote/cast', {option: i, vote: v.id}).then(function (j) {
        sending = false;
        if (!j.ok) { fail(j.error); return; }
        take(j.vote);
      }).catch(function () { sending = false; fail('Нет связи с сайтом.'); });
      return;
    }
    var close = e.target.closest('[data-vote-close]'), cancel = e.target.closest('[data-vote-cancel]');
    if (!close && !cancel) return;
    if (cancel && !confirm('Отменить голосование? Голоса пропадут, в лог ничего не запишется.')) return;
    sending = true; fail('');
    post('/campaign/' + v.cid + '/vote', {action: close ? 'close' : 'cancel'}).then(function (j) {
      sending = false;
      if (!j.ok) { fail(j.error); return; }
      take(j.vote);
      if (window.livePoll) window.livePoll(true);
    }).catch(function () { sending = false; fail('Нет связи с сайтом.'); });
  }

  /* ---------- значок в шапке: голосование идёт, а окно свёрнуто или ждёт ---------- */
  function paintPill() {
    var on = !!cur && cur.status === 'open' && !isOpen();
    if (!on) { if (pill) pill.hidden = true; return; }
    if (!pill) {
      pill = doc.createElement('button'); pill.type = 'button'; pill.className = 'vote-pill';
      pill.addEventListener('click', function () { open(true); });
      var bar = doc.querySelector('.topbar'), anchor = bar && bar.querySelector('.searchbox');
      if (bar && anchor) bar.insertBefore(pill, anchor); else (bar || doc.body).appendChild(pill);
    }
    var need = !cur.admin && cur.can_vote && cur.mine == null;
    pill.className = 'vote-pill' + (need ? ' need' : '');
    pill.innerHTML = ic('u-users') + '<span class="vote-pill-w">' + (need ? 'Голосование' : 'Голоса') + '</span><span>' + cur.total + '/' + cur.voters + '</span>';
    pill.setAttribute('aria-label', 'Голосование отряда: ' + countText(cur).toLowerCase() + ' — открыть');
    pill.hidden = false;
  }

  /* ---------- новое состояние с сервера ---------- */
  function finish(v) {       // закрыто: итог тем, у кого окно не открыто, — тостом, один раз
    if (told[v.key] || store('vote-res:' + v.key) === '1') return;
    told[v.key] = true; store('vote-res:' + v.key, '1');
    if (!isOpen() && window.Toast) Toast.ok('Голосование «' + v.q + '». ' + verdict(v) + '.', 9000);
  }
  function drop(cancelled) {
    var was = cur; cur = null; sig = '';
    if (isOpen()) dlg.close();
    LY.hide('vote');
    paintPill();
    if (cancelled && was && !was.admin && window.Toast) Toast.info('Мастер отменил голосование «' + was.q + '».');
  }
  function take(v) {
    if (!v) { if (cur) drop(cur.status === 'open'); return; }
    var next = JSON.stringify(v), fresh = !cur || cur.key !== v.key;
    if (fresh && cur) drop(false);
    cur = v;
    if (v.status === 'closed') finish(v);
    if (next !== sig) { sig = next; if (isOpen()) render(); }
    paintPill();
    auto();
  }
  // окно само открывается у Мастера (он запустил) и у игрока, который ещё не голосовал; свёрнутое не возвращается
  function auto() {
    var v = cur;
    if (!v || v.status !== 'open' || isOpen() || store('vote-min:' + v.key) === '1') return;
    if (!v.admin && !(v.can_vote && v.mine == null)) return;
    if (doc.hidden) return;
    if (myTurn && !v.admin) return;                                  // ход своего героя не перебиваем: ждёт значок в шапке
    if ((window.FX && FX.busy && FX.busy()) || !LY.may('vote') || LY.dialog() || LY.typing()) { LY.wait('vote', 'голосование'); return; }
    open(false);
  }
  function update(list, j) {
    if (j) myTurn = (j.turns || []).some(function (t) { return t.mine; });
    list = list || [];
    var v = list.filter(function (x) { return cur && x.key === cur.key; })[0] ||
      list.filter(function (x) { return String(x.cid) === String(CFG.cid); })[0] || list[0] || null;
    take(v);
  }
  doc.addEventListener('live-data', function (e) { update((e.detail || {}).vote, e.detail || {}); });
  doc.addEventListener('layers:free', auto);

  /* ---------- Мастер: форма нового голосования ---------- */
  var form = null;
  function optRow(n, value) {
    return '<label class="vote-new-opt">Вариант ' + n + '<span class="vote-new-in"><input name="opt" maxlength="60" value="' + esc(value || '') + '"' + (n <= 2 ? ' required' : '') + '>' +
      (n > 2 ? '<button type="button" class="linkbtn danger" data-vote-del aria-label="Убрать вариант ' + n + '">×</button>' : '') + '</span></label>';
  }
  function renumber() {
    var rows = form.querySelectorAll('.vote-new-opt');
    rows.forEach(function (r, i) { r.firstChild.textContent = 'Вариант ' + (i + 1); var x = r.querySelector('[data-vote-del]'); if (x) x.setAttribute('aria-label', 'Убрать вариант ' + (i + 1)); });
    form.querySelector('[data-vote-add]').hidden = rows.length >= 6;
  }
  function newForm(cid) {
    if (cur && cur.status === 'open' && String(cur.cid) === String(cid)) { open(true); return; }
    if (!form) {
      form = doc.createElement('dialog'); form.className = 'modal modal-sm vote-new'; form.setAttribute('aria-labelledby', 'vote-new-t');
      doc.body.appendChild(form);
      form.addEventListener('click', function (e) {
        if (e.target.closest('[data-vote-x]')) { form.close(); return; }
        if (e.target.closest('[data-vote-add]')) {
          var box = form.querySelector('.vote-new-opts'), n = box.children.length + 1;
          if (n <= 6) { box.insertAdjacentHTML('beforeend', optRow(n)); renumber(); box.lastElementChild.querySelector('input').focus(); }
          return;
        }
        var del = e.target.closest('[data-vote-del]');
        if (del) { del.closest('.vote-new-opt').remove(); renumber(); }
      });
      form.addEventListener('submit', function (e) {
        e.preventDefault();
        if (sending) return;
        var f = e.target, err = form.querySelector('.vote-err');
        var opts = Array.prototype.map.call(f.querySelectorAll('input[name=opt]'), function (i) { return i.value; });
        sending = true; err.textContent = '';
        post('/campaign/' + form.dataset.cid + '/vote', {action: 'start', q: f.q.value, opt: opts, names: f.names.checked ? '1' : '0'}).then(function (j) {
          sending = false;
          if (!j.ok) { err.textContent = j.error || 'Не получилось.'; return; }
          form.close();
          if (j.vote) store('vote-min:' + j.vote.key, '0');
          take(j.vote);
          if (window.livePoll) window.livePoll(true);
        }).catch(function () { sending = false; err.textContent = 'Нет связи с сайтом.'; });
      });
    }
    form.dataset.cid = cid;
    form.innerHTML = '<form class="vote-form" novalidate><h2 id="vote-new-t">' + ic('u-users') + ' Голосование отряда</h2>' +
      '<p class="muted small">У игроков откроется окно с вариантами, на телевизоре — столбики. Один голос на игрока; до закрытия его можно поменять.</p>' +
      '<label>Вопрос<input name="q" maxlength="120" required placeholder="Куда идём?"></label>' +
      '<div class="vote-new-opts">' + optRow(1) + optRow(2) + '</div>' +
      '<button type="button" class="linkbtn" data-vote-add>+ Ещё вариант</button>' +
      '<label class="check vote-new-names"><input type="checkbox" name="names" value="1"> Показывать, кто за что голосует</label>' +
      '<p class="vote-err" role="alert"></p>' +
      '<div class="vote-acts"><button class="btn">Начать голосование</button><button type="button" class="btn btn-ghost" data-vote-x>Отмена</button></div></form>';
    if (!form.open) form.showModal();
    form.querySelector('input[name=q]').focus();
  }
  doc.addEventListener('click', function (e) {
    var b = e.target.closest && e.target.closest('[data-vote-new]');
    if (b) { e.preventDefault(); newForm(b.getAttribute('data-vote-new')); }
  });

  /* ---------- телевизор: вопрос и столбики ---------- */
  var tvBox = null, tvKey = null, tvSig = '';
  function tv(v) {
    if (!v) {
      if (!tvBox || tvBox.hidden) return false;
      tvBox.hidden = true; tvKey = null; tvSig = '';
      return true;
    }
    var next = JSON.stringify([v.status, v.total, v.voters, v.win, v.options]);
    if (v.key === tvKey && next === tvSig) return false;
    if (!tvBox) {
      tvBox = doc.createElement('div'); tvBox.className = 'vote-tv'; tvBox.setAttribute('role', 'status');
      doc.body.appendChild(tvBox);
    }
    if (v.key !== tvKey) {      // новое голосование — собираем экран заново; дальше меняются только числа и высота столбиков
      tvBox.innerHTML = '<div class="vote-tv-box"><p class="vote-tv-eyebrow">' + ic('u-users') + ' Голосование отряда</p>' +
        '<h1 class="vote-tv-q' + (v.q.length > 60 ? ' long' : '') + '">' + esc(v.q) + '</h1>' +
        // одна сетка: верхний ряд — столбики (общая линия пола), нижний — подписи вариантов любой длины
        '<div class="vote-tv-cols" style="--k:' + v.options.length + '">' + v.options.map(function () {
          return '<div class="vote-col vote-col-track"><b class="vote-col-n">0</b><i class="vote-col-bar" style="--p:0"></i></div>';
        }).join('') + v.options.map(function (o) {
          return '<div class="vote-col vote-col-label"><span class="vote-col-t">' + esc(o.t) + '</span><small class="vote-col-who"></small></div>';
        }).join('') + '</div><p class="vote-tv-foot"></p></div>';
      tvBox.hidden = false;
      void tvBox.offsetWidth;      // столбики растут от нуля и при первом показе
    }
    tvKey = v.key; tvSig = next;
    var closed = v.status === 'closed', tracks = tvBox.querySelectorAll('.vote-col-track'), labels = tvBox.querySelectorAll('.vote-col-label');
    v.options.forEach(function (o, i) {
      var c = tracks[i], l = labels[i]; if (!c || !l) return;
      c.querySelector('.vote-col-bar').style.setProperty('--p', share(v, o.n));
      c.querySelector('.vote-col-n').textContent = o.n;
      l.querySelector('.vote-col-who').textContent = (o.who || []).join(', ');
      [c, l].forEach(function (el) {
        el.classList.toggle('win', closed && v.win.indexOf(i) >= 0);
        el.classList.toggle('lose', closed && v.win.indexOf(i) < 0);
      });
    });
    tvBox.classList.toggle('closed', closed);
    tvBox.classList.toggle('tie', closed && !!v.tie);
    tvBox.querySelector('.vote-tv-foot').textContent = closed ? verdict(v) : countText(v);
    tvBox.hidden = false;
    return true;
  }

  window.PartyVote = {update: update, tv: tv, verdict: verdict};
})();
