/* Тайный чат: плавающая кнопка и окно. Игроки пишут друг другу и Мастеру от лица персонажей; Мастер видит всё.
   Сервер: /chat/api (GET — список и сообщения, POST — отправка и новая переписка). Непрочитанные приходят в /live. */
(function () {
  'use strict';
  var CFG = window.CHAT, LIVE = window.LIVE || {};
  if (!CFG) return;
  var esc = function (s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]; }); };
  var ic = function (n) { return '<svg class="ic" aria-hidden="true"><use href="' + CFG.icons + '#' + n + '"></use></svg>'; };
  var NOTE = 'Пишите игрокам от лица вашего персонажа. <b>Мастер видит все переписки.</b>';
  var fab, panel, body, view = 'list', chatId = null, data = null, timer = null, busy = false, swiped = false, knownMsgs = {}, undoTimer = 0;

  function build() {
    fab = document.createElement('button');
    fab.type = 'button'; fab.className = 'chat-fab'; fab.setAttribute('aria-label', 'Тайные сообщения');
    fab.innerHTML = ic('u-chat') + '<span class="chat-badge" hidden></span>';
    // на телефоне — значок в верхней полосе шапки (не накрывает кнопки страницы), на компьютере — в правом нижнем углу
    var slot = document.querySelector('.topbar .chat-slot'), phone = window.matchMedia ? matchMedia('(max-width: 900px)') : null;
    function placeFab() {
      var inBar = !!(slot && phone && phone.matches);
      (inBar ? slot : document.body).appendChild(fab); fab.classList.toggle('in-bar', inBar);
    }
    placeFab();
    if (phone && phone.addEventListener) phone.addEventListener('change', placeFab);
    panel = document.createElement('section');
    panel.className = 'chat-panel'; panel.hidden = true; panel.setAttribute('role', 'dialog'); panel.setAttribute('aria-label', 'Тайные сообщения');
    panel.innerHTML = '<header class="chat-head"><button type="button" class="chat-back" aria-label="Назад" hidden>←</button>' +
      '<b class="chat-title">Тайные сообщения</b>' +
      (LIVE.admin ? '<a class="chat-msg" href="' + esc(CFG.messages + (LIVE.cid ? '?cid=' + LIVE.cid : '')) + '" title="Тайное послание: окно посреди экрана у выбранных игроков" aria-label="Тайное послание">' + ic('u-mail') + '</a>' : '') +
      '<button type="button" class="chat-new" title="Новое сообщение" aria-label="Новое сообщение">+</button>' +
      '<button type="button" class="chat-x" aria-label="Закрыть">×</button></header>' +
      '<p class="chat-note">' + ic('u-lock') + ' ' + NOTE + '</p><div class="chat-body"></div>';
    document.body.appendChild(panel);
    body = panel.querySelector('.chat-body');
    fab.onclick = function () { panel.hidden ? open() : close(); };
    panel.querySelector('.chat-x').onclick = close;
    panel.querySelector('.chat-back').onclick = function () { view = 'list'; chatId = null; load(); };
    panel.querySelector('.chat-new').onclick = function () { view = 'new'; chatId = null; render(); };
    document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && !panel.hidden && !document.querySelector('dialog[open]')) close(); });
  }
  function open() { panel.hidden = false; fab.classList.add('on'); load(); clearInterval(timer); timer = setInterval(function () { if (view !== 'new') load(true); }, 2000); }
  function close() { panel.hidden = true; fab.classList.remove('on'); clearInterval(timer); }

  function url(extra) {
    var q = [];
    if (LIVE.cid) q.push('cid=' + LIVE.cid);
    if (chatId) q.push('chat=' + chatId);
    return CFG.api + (q.length ? '?' + q.join('&') : '') + (extra || '');
  }
  function load(quiet) {
    if (busy) return;
    busy = true;
    fetch(url(), {credentials: 'same-origin'}).then(function (r) { return r.ok ? r.json() : null; }).then(function (j) {
      busy = false;
      if (!j) { if (!quiet) body.innerHTML = '<p class="muted small">Чат недоступен: вы не участник этой кампании.</p>'; return; }
      var typing = panel.contains(document.activeElement) && /^(TEXTAREA|INPUT|SELECT)$/.test(document.activeElement.tagName);
      var same = data && j.messages.length === data.messages.length && j.chats.length === data.chats.length;
      data = j; badge(j.unread);
      if (quiet && (typing || same)) { if (view === 'list' && !typing) render(); return; }
      render();
    }).catch(function () { busy = false; });
  }
  function post(fd) {
    fd.set('csrf_token', LIVE.csrf);
    if (LIVE.cid) fd.set('cid', LIVE.cid);
    return fetch(CFG.api, {method: 'POST', body: fd, credentials: 'same-origin'}).then(function (r) { return r.json(); });
  }
  // от лица кого писать (если у игрока несколько героев в кампании); выбор запоминается на устройстве
  function asPicker() {
    var list = (data && data.as) || [];
    if (list.length < 2) return '';
    var saved = ''; try { saved = localStorage.getItem('chat-as-' + data.campaign.id) || ''; } catch (e) { /* ничего */ }
    return '<label class="chat-as">От лица <select name="as">' + list.map(function (c) {
      return '<option value="' + c.id + '"' + (String(c.id) === saved ? ' selected' : '') + '>' + esc(c.name) + '</option>';
    }).join('') + '</select></label>';
  }
  function rememberAs(form) {
    var s = form.querySelector('select[name=as]');
    if (s) try { localStorage.setItem('chat-as-' + data.campaign.id, s.value); } catch (e) { /* ничего */ }
  }
  document.addEventListener('change', function (e) { if (e.target.name === 'as' && e.target.closest('.chat-panel')) rememberAs(e.target.form); });
  var lastBadge = 0;
  function badge(n) {
    var b = fab && fab.querySelector('.chat-badge');
    if (!b) return;
    b.hidden = !n; b.textContent = n > 99 ? '99+' : n;
    if (n > lastBadge && window.FX && FX.sig) FX.sig('chat');
    if (n > lastBadge && !matchMedia('(prefers-reduced-motion: reduce)').matches) {
      b.classList.remove('hop'); void b.offsetWidth; b.classList.add('hop');
      fab.classList.remove('ping'); void fab.offsetWidth; fab.classList.add('ping');
    }
    lastBadge = n;
  }

  function render() {
    if (!data) return;
    panel.querySelector('.chat-back').hidden = view === 'list';
    panel.querySelector('.chat-new').hidden = view !== 'list';
    var title = panel.querySelector('.chat-title');
    if (view === 'list') {
      title.textContent = 'Тайные сообщения';
      var anyPinned = data.chats.some(function (c) { return c.pinned; }), secAll = false;
      body.innerHTML = data.chats.length ? '<ul class="chat-list">' + data.chats.map(function (c, k) {
        var mine = c.member, sec = '';
        // заголовки разделов: «Закреплённые» сверху, ниже — остальные переписки
        if (anyPinned && k === 0 && c.pinned) sec = '<li class="chat-sec pin" data-sec="pin">' + ic('u-pin') + 'Закреплённые</li>';
        if (anyPinned && !c.pinned && !secAll) { secAll = true; sec = '<li class="chat-sec" data-sec="all">Остальные</li>'; }
        return sec + '<li class="chat-item' + (c.pinned ? ' pinned' : '') + '" data-id="' + c.id + '">' +
          (mine ? '<div class="chat-pinzone" aria-hidden="true">' + ic('u-pin') + '<span>' + (c.pinned ? 'Открепить' : 'Закрепить') + '</span></div>' : '') +
          (mine ? '<div class="chat-actions"><button type="button" class="ca-pin" data-act="pin">' + ic('u-pin') + '<span>' + (c.pinned ? 'Открепить' : 'Закрепить') + '</span></button>' +
            '<button type="button" class="ca-del" data-act="hide">' + ic('u-trash') + '<span>Удалить</span></button></div>' +
            '<span class="chat-quick"><button type="button" class="cq-pin" data-act="pin" title="' + (c.pinned ? 'Открепить' : 'Закрепить') + '" aria-label="' + (c.pinned ? 'Открепить' : 'Закрепить') + '">' + ic('u-pin') + '</button>' +
            '<button type="button" class="cq-del" data-act="hide" title="Удалить у меня" aria-label="Удалить у меня">' + ic('u-trash') + '</button></span>' : '') +
          '<button type="button" class="chat-row" data-id="' + c.id + '">' +
          '<span class="chat-row-top">' + (c.pinned ? '<span class="chat-pin" title="Закреплено">' + ic('u-pin') + '</span>' : '') + '<b>' + esc(c.title) + '</b>' +
          '<span class="muted small">' + esc(c.at) + '</span></span>' +
          '<span class="chat-row-last">' + esc(c.last || '—') + '</span>' +
          (c.member ? '' : '<span class="chat-spy">' + ic('u-eye') + ' переписка игроков · ' + esc(c.members) + '</span>') +
          (c.unread ? '<span class="chat-unread">' + c.unread + '</span>' : '') + '</button></li>';
      }).join('') + '</ul>' : '<p class="muted small chat-empty">Переписок пока нет. Нажмите <b>+</b>, чтобы написать.</p>';
      body.querySelectorAll('.chat-row').forEach(function (b) { b.onclick = function () { if (swiped) { swiped = false; return; } chatId = +b.dataset.id; view = 'chat'; data.messages = []; delete knownMsgs[chatId]; load(); }; });
      bindSwipe();
    } else if (view === 'chat') {
      var c = data.chats.filter(function (x) { return x.id === chatId; })[0];
      title.textContent = c ? c.title : 'Переписка';
      var keep = body.querySelector('textarea'), draft = keep ? keep.value : '';
      body.innerHTML = (c ? '<p class="chat-members muted small">Участники: ' + esc(c.members) + '</p>' : '') +
        '<div class="chat-msgs">' + (data.messages.map(function (m) {
          var prev = knownMsgs[chatId], fresh = prev && !prev[m.id], ticks = '';
          if (m.mine && m.others) {
            var n = (m.seen || []).length, all = n >= m.others;
            ticks = ' <span class="chat-ticks ' + (all ? 'all' : n ? 'some' : '') + '" title="' + (n ? 'Прочитали: ' + esc(m.seen.join(', ')) : 'Доставлено') + '">' + (n ? '✓✓' : '✓') + '</span>';
          }
          return '<div class="chat-msg' + (m.mine ? ' mine' : '') + (fresh ? ' rise' : '') + '"><span class="chat-from">' + esc(m.name) +
            (m.sub && m.sub !== m.name ? ' <small>(' + esc(m.sub) + ')</small>' : '') + ' · <small>' + esc(m.at) + '</small>' + ticks + '</span>' +
            '<span class="chat-text">' + esc(m.text) + '</span></div>';
        }).join('') || '<p class="muted small">Сообщений нет.</p>') + '</div>' +
        (data.can_write ? '<form class="chat-form">' + asPicker() + '<textarea name="text" rows="2" maxlength="1000" placeholder="Сообщение от лица персонажа…" required></textarea>' +
          '<button class="btn btn-small chat-send"><span>Отправить</span><svg class="chat-arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h13M13 6l6 6-6 6"/></svg></button></form>'
          : '<p class="muted small chat-ro">' + ic('u-eye') + ' Вы видите эту переписку как Мастер, но не участвуете в ней.</p>');
      var box = body.querySelector('.chat-msgs'); box.scrollTop = box.scrollHeight;
      knownMsgs[chatId] = {}; data.messages.forEach(function (m) { knownMsgs[chatId][m.id] = 1; });
      var f = body.querySelector('.chat-form');
      if (f) {
        f.text.value = draft;
        f.text.addEventListener('keydown', function (e) { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); f.requestSubmit(); } });
        f.onsubmit = function (e) {
          e.preventDefault();
          var t = f.text.value.trim(); if (!t) return;
          var fd = new FormData(f); fd.set('chat', chatId); fd.set('text', t); rememberAs(f);
          f.text.value = '';
          if (window.FX && FX.ui) FX.ui('chat-send'); 
          var sb = f.querySelector('.chat-send'); if (sb) { sb.classList.remove('launch'); void sb.offsetWidth; sb.classList.add('launch'); }
          post(fd).then(function (j) { data = j; render(); });
        };
      }
    } else {
      title.textContent = 'Новое сообщение';
      body.innerHTML = '<form class="chat-new-form"><div class="trk-label">Кому (если выбрать нескольких, получится группа)</div><div class="chat-to">' +
        data.people.map(function (p) {
          return '<label class="check"><input type="checkbox" name="to" value="' + (p.admin ? 'gm' : p.id) + '"> <b>' + esc(p.name) + '</b>' +
            (p.sub && p.sub !== p.name ? ' <span class="muted small">' + esc(p.sub) + '</span>' : '') + '</label>';
        }).filter(function (v, i, a) { return a.indexOf(v) === i; }).join('') + '</div>' +
        '<label>Название группы <span class="muted small">(необязательно)</span><input name="title" maxlength="60"></label>' +
        asPicker() + '<label>Сообщение<textarea name="text" rows="3" maxlength="1000" required placeholder="От лица персонажа…"></textarea></label>' +
        '<p class="chat-err small" hidden></p><button class="btn btn-small">Отправить</button></form>';
      var nf = body.querySelector('form');
      nf.onsubmit = function (e) {
        e.preventDefault();
        var fd = new FormData(nf); fd.set('action', 'new'); rememberAs(nf);
        post(fd).then(function (j) {
          if (j.error) { var er = nf.querySelector('.chat-err'); er.textContent = j.error; er.hidden = false; return; }
          data = j; chatId = j.chat; view = 'chat'; render();
        });
      };
    }
  }


  /* ---------- свайп по строке переписки: влево — «Закрепить / Удалить», вправо — закрепить; удалённая строка рассыпается ----------
     Идеи — Swipe to Pin, Swipe to Delete, Dust Crumble, Inline Undo из каталога ui-motion-prompts.pages.dev, код свой. */
  var OPEN_W = 150, PIN_AT = 72;
  function reduced() { return matchMedia('(prefers-reduced-motion: reduce)').matches || document.documentElement.classList.contains('fx-reduced'); }
  function positions() {
    var m = {};
    body.querySelectorAll('.chat-item, .chat-sec').forEach(function (li) { m[li.dataset.id || li.dataset.sec] = li.getBoundingClientRect().top; });
    return m;
  }
  // FLIP: строки плавно переезжают на новые места; закреплённая взлетает наверх, приподнявшись над остальными
  function flipList(before, id, mode) {
    if (reduced()) return;
    body.querySelectorAll('.chat-item, .chat-sec').forEach(function (li) {
      var key = li.dataset.id || li.dataset.sec, b = before[key], me = li.dataset.id && +li.dataset.id === id;
      if (b == null) {
        if (me) li.animate([{opacity: 0, transform: 'translateX(-36px)'}, {opacity: 1, transform: 'none'}], {duration: 420, easing: 'cubic-bezier(.2, .9, .3, 1.15)'});
        else li.animate([{opacity: 0}, {opacity: 1}], {duration: 300});
        return;
      }
      var d = b - li.getBoundingClientRect().top;
      if (!d) return;
      li.animate(me && mode === 'pin' ? [
        {transform: 'translateY(' + d + 'px)', zIndex: 3},
        {transform: 'translateY(' + (d * .55) + 'px) scale(1.045)', boxShadow: '0 14px 34px rgba(0,0,0,.55)', zIndex: 3, offset: .45},
        {transform: 'none', zIndex: 3}
      ] : [{transform: 'translateY(' + d + 'px)'}, {transform: 'none'}], {duration: me ? 560 : 420, easing: 'cubic-bezier(.2, .9, .3, 1.08)'});
    });
    var li = body.querySelector('.chat-item[data-id="' + id + '"]');
    if (li && mode === 'pin') { li.classList.add('just-pinned'); setTimeout(function () { li.classList.remove('just-pinned'); }, 1300); }
  }
  function chatAct(id, act, value, after) {
    var fd = new FormData(); fd.set('action', act); fd.set('chat', id); if (value != null) fd.set('value', value);
    var before = view === 'list' ? positions() : null;
    post(fd).then(function (j) {
      data = j; render();
      if (before) flipList(before, id, act === 'pin' ? (+value ? 'pin' : 'unpin') : act);
      if (after) after();
    });
  }
  function togglePin(id) {
    var c = data.chats.filter(function (x) { return x.id === id; })[0];
    chatAct(id, 'pin', c && c.pinned ? 0 : 1);
  }
  function undoBar(id) {
    var old = panel.querySelector('.chat-undo'); if (old) old.remove();
    var bar = document.createElement('div'); bar.className = 'chat-undo';
    bar.innerHTML = '<span>Переписка удалена у вас</span><button type="button">Вернуть</button><i class="chat-undo-time" aria-hidden="true"></i>';
    panel.appendChild(bar);
    clearTimeout(undoTimer);
    bar.querySelector('button').onclick = function () { clearTimeout(undoTimer); bar.remove(); chatAct(id, 'unhide'); };
    undoTimer = setTimeout(function () { bar.classList.add('out'); setTimeout(function () { bar.remove(); }, 300); }, 6000);
  }

  /* удаление: строка рассыпается в пыль справа налево, пыль уносит ветром (Dust Crumble) */
  function crumble(li, done) {
    var row = li.querySelector('.chat-row');
    if (!row || reduced() || !row.offsetWidth) { done(); return; }
    var r = row.getBoundingClientRect(), w = Math.ceil(r.width), h = Math.ceil(r.height), PAD = 90, dpr = Math.min(window.devicePixelRatio || 1, 2);
    // «снимок» строки на холсте: фон, рамка, тексты
    var snap = document.createElement('canvas'); snap.width = w; snap.height = h;
    var s = snap.getContext('2d'), cs = getComputedStyle(row), rad = parseFloat(cs.borderTopLeftRadius) || 8;
    s.beginPath(); s.moveTo(rad, .5); s.arcTo(w - .5, .5, w - .5, h - .5, rad); s.arcTo(w - .5, h - .5, .5, h - .5, rad); s.arcTo(.5, h - .5, .5, .5, rad); s.arcTo(.5, .5, w - .5, .5, rad); s.closePath();
    var bg = cs.backgroundColor; if (!bg || /rgba\(.*,\s*0\)$/.test(bg) || bg === 'transparent') bg = getComputedStyle(panel).backgroundColor;
    s.fillStyle = bg; s.fill(); s.strokeStyle = cs.borderTopColor; s.lineWidth = 1; s.stroke();
    row.querySelectorAll('.chat-pin, b, .chat-row-top .muted, .chat-row-last, .chat-spy, .chat-unread').forEach(function (el) {
      var er = el.getBoundingClientRect(), ec = getComputedStyle(el), x = er.left - r.left, y = er.top - r.top;
      if (!er.width) return;
      if (el.classList.contains('chat-unread') || el.classList.contains('chat-pin')) {
        s.fillStyle = ec.backgroundColor; s.beginPath(); s.arc(x + er.width / 2, y + er.height / 2, er.height / 2, 0, 6.3); s.fill();
        if (el.classList.contains('chat-pin')) return;
      }
      s.save(); s.beginPath(); s.rect(x, y, er.width, er.height); s.clip();
      s.font = ec.fontStyle + ' ' + ec.fontWeight + ' ' + ec.fontSize + ' ' + ec.fontFamily; s.fillStyle = ec.color; s.textBaseline = 'middle';
      var center = el.classList.contains('chat-unread'); s.textAlign = center ? 'center' : 'left';
      s.fillText(el.textContent.trim(), center ? x + er.width / 2 : x, y + er.height / 2);
      s.restore();
    });
    // частицы — из пикселей снимка
    var px = s.getImageData(0, 0, w, h).data, P = [], ST = 2;
    for (var y = 0; y < h; y += ST) for (var x = 0; x < w; x += ST) {
      var i = (y * w + x) * 4; if (px[i + 3] < 40) continue;
      P.push({x: x, y: y, c: 'rgb(' + px[i] + ',' + px[i + 1] + ',' + px[i + 2] + ')', t: (1 - x / w) + (Math.random() - .5) * .12, vx: 0, vy: 0, wob: Math.random() * 6});
    }
    var cv = document.createElement('canvas'), W = w + PAD * 2, H = h + PAD * 2;
    cv.width = W * dpr; cv.height = H * dpr;
    cv.style.cssText = 'position:fixed;left:' + (r.left - PAD) + 'px;top:' + (r.top - PAD) + 'px;width:' + W + 'px;height:' + H + 'px;z-index:900;pointer-events:none';
    document.body.appendChild(cv);
    var g = cv.getContext('2d'); g.setTransform(dpr, 0, 0, dpr, 0, 0);
    row.style.visibility = 'hidden'; li.classList.add('crumbling');
    var t0 = performance.now(), SWEEP = 620, LIFE = 760;
    (function frame(now) {
      if (!cv.isConnected) return;
      var el = now - t0, alive = 0;
      g.clearRect(0, 0, W, H);
      for (var j = 0; j < P.length; j++) {
        var p = P[j], age = el - Math.max(0, p.t) * SWEEP;
        if (age < 0) { g.globalAlpha = 1; g.fillStyle = p.c; g.fillRect(PAD + p.x, PAD + p.y, ST, ST); alive++; continue; }
        if (age > LIFE) continue;
        alive++;
        if (!p.vx) { p.vx = -(.5 + Math.random() * 2.6); p.vy = -(.2 + Math.random() * 1.5); }
        var q = age / LIFE, sz = ST * (1 - q * .6);
        p.x += p.vx; p.y += p.vy + Math.sin(age * .018 + p.wob) * .45; p.vx *= .99; p.vy -= .015;
        g.globalAlpha = 1 - q * q; g.fillStyle = p.c; g.fillRect(PAD + p.x, PAD + p.y, sz, sz);
      }
      g.globalAlpha = 1;
      if (alive) requestAnimationFrame(frame); else cv.remove();
    })(t0);
    setTimeout(done, SWEEP + 120);                                  // строка схлопывается, когда пыль почти вся сорвалась
    setTimeout(function () { cv.remove(); }, SWEEP + LIFE + 500);   // страховка, если вкладка в фоне
  }
  function hideChat(id, item) {
    if (!item) { chatAct(id, 'hide', null, function () { undoBar(id); }); return; }
    item.classList.remove('open', 'arm');
    crumble(item, function () {
      item.classList.add('gone');
      setTimeout(function () { chatAct(id, 'hide', null, function () { undoBar(id); }); }, 230);
    });
  }
  function bindSwipe() {
    var items = body.querySelectorAll('.chat-item');
    items.forEach(function (li) {
      var row = li.querySelector('.chat-row'), acts = li.querySelector('.chat-actions'), id = +li.dataset.id, sx = 0, sy = 0, dx = 0, drag = false, start = 0, base = 0;
      li.addEventListener('click', function (e) {
        var b = e.target.closest('[data-act]'); if (!b) return;
        e.stopPropagation();
        if (b.dataset.act === 'pin') togglePin(id);
        else hideChat(id, li);
      });
      if (!row || !acts) return;
      li.addEventListener('pointerdown', function (e) {
        if (e.pointerType === 'mouse' || e.target.closest('[data-act]')) return;
        sx = e.clientX; sy = e.clientY; dx = 0; drag = false; start = Date.now(); base = li.classList.contains('open') ? -OPEN_W : 0;
      });
      li.addEventListener('pointermove', function (e) {
        if (!sx && !sy) return;
        var mx = e.clientX - sx, my = e.clientY - sy;
        if (!drag) {
          if (Math.abs(mx) < 8 || Math.abs(mx) < Math.abs(my) * 1.3) { if (Math.abs(my) > 10) { sx = sy = 0; } return; }
          drag = true; try { li.setPointerCapture(e.pointerId); } catch (er) { /* ничего */ } li.classList.add('dragging');
          body.querySelectorAll('.chat-item.open').forEach(function (o) { if (o !== li) o.classList.remove('open'); });
        }
        dx = Math.max(-OPEN_W * 1.9, Math.min(base ? 0 : 118, base + mx));
        if (dx > 0) dx = Math.min(dx, 40 + dx * .7);               // вправо тянется туже, «резинкой»
        li.style.setProperty('--sx', dx + 'px');
        li.classList.toggle('right', dx > 0);
        li.classList.toggle('arm-pin', dx > PIN_AT);
        li.classList.toggle('arm', dx < -OPEN_W * 1.45);           // дальше черты — красное «Удалить» на всю ширину, корзина подпрыгивает
        acts.style.width = Math.max(OPEN_W, -dx) + 'px';
      });
      function end() {
        if (!drag) { sx = sy = 0; return; }
        swiped = true; setTimeout(function () { swiped = false; }, 60);
        li.classList.remove('dragging', 'right', 'arm-pin'); li.style.removeProperty('--sx');
        var fast = Date.now() - start < 260 && dx < -60;
        if (dx > PIN_AT) { li.classList.remove('open'); acts.style.width = ''; togglePin(id); }
        else if (dx < -OPEN_W * 1.45) { hideChat(id, li); }
        else { acts.style.width = ''; li.classList.remove('arm'); if (dx < -50 || fast) li.classList.add('open'); else li.classList.remove('open'); }
        sx = sy = 0; drag = false;
      }
      li.addEventListener('pointerup', end); li.addEventListener('pointercancel', end);
    });
    // подсказка: первый раз строка чуть сдвигается — «меня можно смахнуть»
    var peek = items[0];
    if (peek && peek.querySelector('.chat-actions') && 'ontouchstart' in window && !matchMedia('(prefers-reduced-motion: reduce)').matches) {
      var seen = false; try { seen = localStorage.getItem('chat:peeked') === '1'; } catch (e) { /* ничего */ }
      if (!seen) { try { localStorage.setItem('chat:peeked', '1'); } catch (e) { /* ничего */ } setTimeout(function () { peek.classList.add('peek'); setTimeout(function () { peek.classList.remove('peek'); }, 1800); }, 500); }
    }
  }

  window.chatLive = function (j) { if (typeof j.chat_unread === 'number') badge(j.chat_unread); };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', build); else build();
})();
