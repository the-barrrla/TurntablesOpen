/* Плашка фракции (turntables/factions.py → notes): «Отношение ухудшилось», знакомство, настоящее имя. Одна на телевизор и игроков.
   Не мешает: ждёт конца боя, сцен, окон и показов, потом выходит по одной. Несколько изменений одной фракции за это время — одна
   плашка; отменённое до показа не выходит (сервер его больше не присылает). Показанное помнит это устройство. */
(function () {
  'use strict';
  var doc = document, tv = !!window.TV, STORE = 'fac-seen', up = null, lately = 0;
  function seen() { try { return JSON.parse(localStorage.getItem(STORE)) || []; } catch (e) { return seen.own || []; } }
  function mark(keys) { var l = seen().concat(keys).slice(-80); seen.own = l; try { localStorage.setItem(STORE, JSON.stringify(l)); } catch (e) { /* без хранилища — до перезагрузки */ } }
  function still() { return window.matchMedia('(prefers-reduced-motion: reduce)').matches || doc.documentElement.classList.contains('fx-reduced') || doc.body.classList.contains('fx-reduced'); }
  function el(tag, cls, text) { var x = doc.createElement(tag); if (cls) x.className = cls; if (text) x.textContent = text; return x; }

  function merge(rows) {
    var out = [];
    rows.forEach(function (r) {
      var p = out.filter(function (x) { return x.f === r.f && x.who === r.who && x.kind !== 'unmask'; })[0];
      if (r.kind === 'change' && p) {          // узнали и тут же рассорились — одна плашка, с последней ступенью
        p.keys.push(r.key); p.t = r.t; p.word = r.word;
        if (p.kind === 'change' && p.dir !== r.dir) p.dir = Math.sign(p.t - p.was);
        return;
      }
      out.push(Object.assign({keys: [r.key]}, r));
    });
    // первая встреча с целым миром: больше трёх знакомств подряд — одна плашка с рядом гербов
    var news = out.filter(function (r) { return r.kind === 'known' && !r.who; });
    if (news.length > 3) {
      var one = {kind: 'known', many: news, name: 'Отряд узнал о фракциях', keys: []};
      news.forEach(function (r) { one.keys = one.keys.concat(r.keys); });
      out = [one].concat(out.filter(function (r) { return news.indexOf(r) < 0; }));
    }
    return out;
  }
  function busy() {
    if (up || Date.now() - lately < 900 || doc.hidden || window.FX && FX.busy && FX.busy()) return true;
    return !tv && !!doc.querySelector('dialog[open], .intro:not([hidden]), .ho-overlay');
  }
  function ring(r) {
    var ns = 'http://www.w3.org/2000/svg', s = doc.createElementNS(ns, 'svg'), t = doc.createElement('span');
    s.setAttribute('viewBox', '0 0 100 100'); s.setAttribute('class', 'fcp-ring'); s.setAttribute('aria-hidden', 'true');
    for (var i = 0; i < r.size; i++) {
      var c = doc.createElementNS(ns, 'circle'), at = {cx: 50, cy: 50, r: 40, pathLength: r.size * 10, 'stroke-dasharray': '8.4 ' + (r.size * 10 - 8.4), 'stroke-dashoffset': -(i * 10 + .8)};
      Object.keys(at).forEach(function (k) { c.setAttribute(k, at[k]); });
      if (i < r.now) c.setAttribute('class', i >= r.was ? 'on new' : 'on');
      s.appendChild(c);
    }
    t.className = 'fcp-plan'; t.append(s, el('em', '', r.full ? 'Свершилось' : r.now + ' из ' + r.size));
    return t;
  }
  function say(r) { return r.say ? r.say : r.kind === 'known' ? 'Отряд узнал о фракции' : r.kind === 'unmask' ? 'Раньше: ' + r.old : 'Отношение ' + (r.dir > 0 ? 'улучшилось' : r.dir < 0 ? 'ухудшилось' : 'изменилось'); }

  function show(r) {
    var moved = r.kind === 'change' && r.was !== r.t, box = el('div', 'fcp' + (tv ? ' tv' : '') + ' k-' + r.kind + (r.dir > 0 ? ' up' : r.dir < 0 ? ' down' : '') + (still() ? ' still' : ''));
    box.setAttribute('role', 'status');
    function pic(x) { var i = el('img', 'fcp-crest'); i.src = x.crest; i.alt = x.name; return i; }
    var tx = el('span', 'fcp-t'), img = r.many ? '' : pic(r);
    tx.append(el('b', '', r.name));
    if (r.many) { box.classList.add('many'); var set = el('span', 'fcp-set'); r.many.slice(0, 6).forEach(function (x) { set.appendChild(pic(x)); }); tx.appendChild(set); if (r.many.length > 6) tx.appendChild(el('span', 'fcp-say', 'и ещё ' + (r.many.length - 6))); }
    else tx.appendChild(el('span', 'fcp-say', (r.who ? r.who + '. ' : '') + say(r)));
    if (r.size) {                           // план: круг с делениями, новое загорается на глазах
      box.classList.add('has-ring');
      tx.appendChild(ring(r));
    }
    if (r.word) {
      var row = el('span', 'fcp-scale t' + r.t), bar = el('i', 'fcp-bar'), from = moved && !still() ? r.was : r.t;
      for (var i = -3; i < 4; i++) bar.appendChild(el('i', 't' + i));
      var dot = el('i', 'fcp-dot'); dot.style.left = (from + 3.5) / 7 * 100 + '%'; bar.appendChild(dot);
      if (moved && !still()) setTimeout(function () { dot.style.left = (r.t + 3.5) / 7 * 100 + '%'; }, 1300);         // сдвиг, когда плашку уже заметили
      row.append(bar, el('em', '', r.word)); tx.appendChild(row);
    }
    box.append(img, tx);
    doc.body.appendChild(box);
    up = box; mark(r.keys);
    if (window.FX && FX.onSound) FX.onSound(r.kind === 'change' ? (r.dir < 0 ? 'jt-drop' : 'jt-open') : 'handout');       // «Тихая сессия» глушит их сама
    var gone = false;
    function close() {
      if (gone) return; gone = true; box.classList.add('out');
      setTimeout(function () { box.remove(); up = null; lately = Date.now(); }, 400);
    }
    box.addEventListener('click', close);
    setTimeout(close, r.kind === 'change' ? 7000 : 9000);
  }
  function update(d, wait) {
    if (!d || !d.rows || !d.rows.length) return false;
    var had = seen(), rows = merge(d.rows.filter(function (r) { return had.indexOf(r.key) < 0; }));
    if (!rows.length || d.hold || wait || busy()) return false;
    show(rows[0]);
    return true;
  }
  window.FactionNote = {update: update};
  if (!tv) doc.addEventListener('live-data', function (e) { update((e.detail || {}).factions); });
})();
