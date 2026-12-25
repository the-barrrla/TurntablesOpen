/* Поле: верхом (вызывается из static/vtt.js как VTTMount(api)). Всадник и скакун ездят вместе: кого ни потяни — идёт скакун.
   Поставили фишку на скакуна — «Сесть верхом?»; в карточке — «Верхом» и «Слезть» (клетки вокруг подсвечены), у Мастера — «Скакун ходит сам».
   Скакун упал — «Спрыгнуть» или «Упасть ничком»; сдвинули силой — спасбросок. Правила считает сервер (turntables/vtt_mount.py). */
window.VTTMount = function (api) {
  'use strict';
  var S = api.S, U = api.urls, G = window.VTTGeom, GM = api.mode === 'gm', VIEW = api.mode === 'tv' || api.root.dataset.as === 'tv', ic = api.ic, esc = api.esc;
  var RANK = {tiny: 0, small: 1, medium: 2, large: 3, huge: 4, gargantuan: 5};

  api.lead = function (t) { return t && t.on && !t.foe && S.tokens[t.on] || t; };          // кто идёт: у всадника — скакун; кто держится на враге (foe), им не правит
  function post(id, f) { return api.post(U.token, Object.assign({ids: JSON.stringify([id])}, f)); }

  /* ---------- едут вместе под пальцем ---------- */
  var along = {};
  api.on('carry', function (id, on) {
    var t = S.tokens[id]; if (!t) return;
    [t.rider].concat(t.clings || []).forEach(function (k) { if (k && S.tokens[k] && api.els[k]) ride(t, S.tokens[k], api.els[k], id, on); });
  });
  function ride(t, r, el, id, on) {
    if (on) {
      var p = api.spot(id);
      along[r.id] = 1; el.classList.add('dragging'); el.style.left = p[0] + 'px'; el.style.top = p[1] + 'px'; api.carry(r.id, p[0], p[1]);
    } else if (along[r.id]) {
      delete along[r.id]; el.classList.remove('dragging'); r.x = t.x; r.y = t.y; api.dragged[r.id] = Date.now(); api.draw(r.id);
    }
  }

  /* ---------- кто годится в скакуны ---------- */
  function minded(o) { return o.kind === 'pc' || o.kind === 'npc' || (o.kind === 'en' && o.of); }          // своя голова: герой, НПС, спутник героя
  function fits(t, o) {
    return o.id !== t.id && o.kind !== 'obj' && !o.rider && !o.on && !(o.live && (o.live.dead || o.live.down)) && RANK[o.size] > RANK[t.size] &&
      (o.side === t.side || o.side === 'neutral' || t.side === 'neutral') && (GM || !minded(o) || o.mine || o.own);          // на чужого сажает Мастер
  }
  function can(t) { return !VIEW && !t.on && !t.rider && t.kind !== 'obj' && !(t.live && (t.live.dead || t.live.down)) && (GM || t.mine || t.own); }
  function near(t) { return can(t) ? Object.keys(S.tokens).map(function (k) { return S.tokens[k]; }).filter(function (o) { return fits(t, o) && api.farFt(t, o) <= 5; }) : []; }
  function cost(t) { var m = t.mv || {}; return m.fight && m.turn ? m.half : 0; }
  function ft(n) { return n ? ' (' + n + ' фт.)' : ''; }

  /* ---------- полоска с вопросом ---------- */
  var bar = null;
  function ask(html, buttons) {          // [[значение, надпись, приглушить]] → выбранное или ''
    if (bar) bar.end('');
    return new Promise(function (done) {
      var el = document.createElement('div'); el.className = 'vtt-ui vtt-rulerbar vtt-markbar'; el.setAttribute('role', 'alertdialog'); el.setAttribute('aria-label', 'Верхом');
      el.innerHTML = '<p>' + ic('u-mount') + ' <span>' + html + '</span></p><div class="vmb-acts">' + buttons.map(function (b) {
        return '<button type="button" class="btn btn-small' + (b[2] ? ' btn-ghost' : '') + '" data-sb="' + b[0] + '">' + b[1] + '</button>'; }).join('') + '</div>';
      api.stage.appendChild(el);
      var end = function (v) { if (!bar || bar.el !== el) return; bar = null; el.remove(); done(v); };
      bar = {el: el, end: end};
      el.addEventListener('click', function (e) { var b = e.target.closest('[data-sb]'); if (b) end(b.dataset.sb); });
      el.addEventListener('keydown', function (e) { if (e.key === 'Escape') { e.stopPropagation(); end(''); } });
      el.querySelector('button').focus();
    });
  }

  /* ---------- поставили на скакуна ---------- */
  /* t поставили в точку end по пути pts. Скакун там есть — спрашивает и ведёт дальше сам (true); plain() — «Просто поставить» */
  api.dropOn = function (t, pts, end, free, plain) {
    var g = api.grid(); if (g.type === 'none' || !can(t)) return false;
    var c = G.cellOf(g, end[0], end[1]), o = Object.keys(S.tokens).map(function (k) { return S.tokens[k]; }).filter(function (o) {
      return fits(t, o) && G.spaceCells(g, o.x, o.y, o.size).some(function (x) { return x[0] === c[0] && x[1] === c[1]; }); })[0];
    if (!o) return false;
    var way = null, walk = 0;
    if (api.farFt(t, o) > 5) {           // сначала дойти: первая свободная клетка пути рядом со скакуном
      var cells = G.pathCells(g, pts.concat([end])), busy = api.spaces(t), stop = 0;
      var offs = G.spaceOffs(g, t.x, t.y, t.size);
      for (var i = 1; i < cells.length && !stop; i++) {
        var q = G.cellCenter(g, cells[i]), z = api.snap(q[0], q[1], t.size);
        if (!offs.some(function (f) { return busy[G.key([cells[i][0] + f[0], cells[i][1] + f[1]])]; }) && api.farFt(Object.assign({}, t, {x: z.x, y: z.y}), o) <= 5) stop = i;
      }
      if (!stop) { api.toast('info', 'На этом пути рядом со скакуном нет свободной клетки. Проведите фишку с другой стороны.'); return true; }
      way = cells.slice(1, stop + 1).map(function (x) { return G.cellCenter(g, x); });
      var last = way.pop(), at = api.snap(last[0], last[1], t.size); way.push([at.x, at.y]);
      walk = api.pathInfo(t, [[t.x, t.y]].concat(way), free).ft;
    }
    var n = cost(t), m = t.mv || {}, few = n && walk + n > m.left;
    if (few && !GM) { api.toast('info', 'Не хватает движения: дойти и сесть — ' + (walk + n) + ' фт., осталось ' + m.left + '.'); return true; }
    ask('<b>Сесть верхом: ' + esc(o.name) + '?</b>' + (n ? '<br>' + (walk ? 'Дойти ' + walk + ', сесть ' + n : 'Половина скорости: ' + n) + ' фт. Осталось ' + m.left : ''), [['on', 'Сесть']].concat(GM ? [['plain', 'Просто поставить', 1]] : [], [['', 'Отмена', 1]])).then(function (v) {
      if (v === 'plain') plain();
      if (v !== 'on') return;
      if (!way) { post(t.id, {action: 'seat', on: o.id}); return; }
      var to = {}; to[t.id] = way[way.length - 1];
      post(t.id, {action: 'move', to: JSON.stringify(to), path: JSON.stringify(way.slice(0, -1)), base: S.tokens[t.id].rev, free: free ? '1' : '0'}).then(function (j) {
        if (!j || !j.ok) return;
        if (j.request) { api.toast('info', 'Заявка отправлена. Сесть можно, когда Мастер её примет.'); return; }
        if (j.move && (j.move.wait || j.move.trap)) { api.toast('info', j.move.wait ? 'Ждём ответа: ' + j.move.wait.join(', ') + ' может ударить вслед.' : 'Ловушка «' + j.move.trap + '»! Фишка остановилась.'); return; }
        post(t.id, {action: 'seat', on: o.id});
      });
    });
    return true;
  };
  /* скакун упал под своим героем: вопрос сразу на карте, не только в карточке */
  var asked = 0;
  function buck() {
    if (GM || VIEW) return;
    var r = Object.keys(S.tokens).map(function (k) { return S.tokens[k]; }).filter(function (t) { return (t.mine || t.own) && t.on && t.buck && t.buck.k === 'mount'; })[0];
    if (!r) { if (asked && bar && bar.buck) bar.end(''); asked = 0; return; }
    if (asked === r.id) return;
    asked = r.id;
    if (api.closeCard) api.closeCard();
    ask('<b>Скакун падает: ' + esc((S.tokens[r.on] || {}).name || '') + '</b>', (r.buck.react ? [['jump', 'Спрыгнуть (реакция)']] : []).concat([['fall', 'Упасть ничком', r.buck.react]])).then(function (v) {
      if (v) post(r.id, {action: 'saddle', what: v}); });
    bar.buck = true;
  }
  api.on('state', buck); buck();
  api.askThrown = function (list) {          // Мастер сдвинул пару «Без счёта» в бою
    var r = list && list[0]; if (!r) return;
    ask('<b>' + esc(r.name) + ': скакуна сдвинули силой?</b>', [['save', 'Спасбросок Ловкости Сл 10'], ['', 'Не нужно', 1]]).then(function (v) {
      if (v) post(r.id, {action: 'saddle', what: 'save'}).then(function () { api.askThrown(list.slice(1)); }); else api.askThrown(list.slice(1));
    });
  };

  /* ---------- в карточке и в инспекторе ---------- */
  api.mountBlock = function (t) {
    if (VIEW) return '';
    if (t.foe) return S.tokens[t.on] ? '<div class="vtt-saddle" data-saddle="' + t.id + '"><span class="vs-who">' + ic('u-climb') + ' Держится на враге: ' + esc(S.tokens[t.on].name) + '</span>' +
      (GM || t.mine || t.own ? '<button type="button" class="btn btn-ghost" data-sd="letgo">Отпустить' + ft((t.mv || {}).fight && t.mv.turn ? 5 : 0) + '</button>' : '') + '</div>' : '';
    var up = (t.clings || []).map(function (i) { return S.tokens[i]; }).filter(Boolean);
    return (up.length ? '<div class="vtt-saddle"><span class="vs-who">' + ic('u-climb') + ' На нём ' + (up.length > 1 ? 'держатся' : 'держится') + ': ' + up.map(function (o) { return esc(o.name); }).join(', ') + '</span></div>' : '') + saddle(t);
  };
  function saddle(t) {
    var r = t.on ? t : t.rider && S.tokens[t.rider];
    if (r && r.on) {
      var o = S.tokens[r.on], mine = GM || r.mine || r.own; if (!o) return '';
      var h = '<div class="vtt-saddle" data-saddle="' + r.id + '"><span class="vs-who">' + ic('u-mount') + ' ' + (t === r ? 'Верхом: ' + esc(o.name) : 'Всадник: ' + esc(r.name)) + '</span>';
      if (r.buck && r.buck.k === 'mount') h += '<span class="vs-fall">' + ic('u-warning') + ' Скакун падает</span>' +
        '<button type="button" class="btn" data-sd="jump"' + (r.buck.react || GM ? '' : ' disabled') + '>Спрыгнуть' + (r.buck.react ? ' (реакция)' : ', реакции нет') + '</button><button type="button" class="btn btn-ghost" data-sd="fall">Упасть ничком</button>';
      else if (r.buck) h += '<span class="vs-fall">' + ic('u-warning') + ' ' + (r.buck.k === 'down' ? 'Без сознания в седле' : 'Сбит с ног в седле') + '</span><button type="button" class="btn" data-sd="fall">Упасть рядом</button>';
      else if (mine) h += '<button type="button" class="btn btn-ghost" data-sd="off">Слезть' + ft(cost(r)) + '</button>';
      if (GM && r.buck) h += '<button type="button" class="btn btn-ghost" data-sd="stay">Остаётся в седле</button>';
      if (GM && !r.buck && o.mv && o.mv.fight) h += '<label class="switch"><input type="checkbox" data-sd-self' + (r.self ? ' checked' : '') + '><span class="slider"></span> Скакун ходит сам</label>';
      return h + '</div>';
    }
    var list = near(t).slice(0, 3); if (!list.length) return '';
    return '<div class="vtt-saddle" data-saddle="' + t.id + '">' + list.map(function (o) {
      return '<button type="button" class="btn btn-ghost" data-sd-on="' + o.id + '">' + ic('u-mount') + ' <span>Верхом: ' + esc(o.name) + ft(cost(t)) + '</span></button>'; }).join('') + '</div>';
  }
  api.root.addEventListener('click', function (e) {
    var b = e.target.closest('[data-sd], [data-sd-on]'); if (!b) return;
    var id = +b.closest('[data-saddle]').dataset.saddle;
    if (b.dataset.sdOn) { post(id, {action: 'seat', on: b.dataset.sdOn}); return; }
    if (b.dataset.sd === 'off' || b.dataset.sd === 'letgo') { spots(id, b.dataset.sd === 'off' ? 'unseat' : 'letgo'); return; }
    b.disabled = true; post(id, {action: 'saddle', what: b.dataset.sd}).then(function () { b.disabled = false; });
  });
  api.root.addEventListener('change', function (e) {
    if (e.target.matches('[data-sd-self]')) post(+e.target.closest('[data-saddle]').dataset.saddle, {action: 'saddle', what: 'self', on: e.target.checked ? '1' : '0'});
  });

  /* ---------- «Слезть»: куда встать ---------- */
  var box = null;
  function clear() { if (box) { box.remove(); box = null; } }
  function spots(id, how) {
    clear();
    post(id, {action: how}).then(function (j) {
      if (!j || !j.ok || !j.spots) return;
      if (api.closeCard) api.closeCard();
      var g = api.grid(), t = S.tokens[id], n = {tiny: .5, small: 1, medium: 1, large: 2, huge: 3, gargantuan: 4}[t.real || 'medium'] * g.px;
      box = document.createElement('div'); box.className = 'vtt-spots'; box.dataset.of = id; box.dataset.how = how;
      box.innerHTML = j.spots.map(function (p, i) { return '<button type="button" style="left:' + p[0] + 'px;top:' + p[1] + 'px;width:' + n + 'px;height:' + n + 'px" data-spot="' + p[0] + ',' + p[1] + '" aria-label="Слезть сюда, место ' + (i + 1) + '"></button>'; }).join('');
      api.over.appendChild(box);
      var st = api.stage.getBoundingClientRect(), hid = Array.prototype.some.call(box.children, function (b) {          // клетка под панелью или за краем — подъезжаем
        var r = b.getBoundingClientRect(); return r.left < st.left + 8 || r.right > st.right - 8 || r.top < st.top + 8 || r.bottom > st.bottom - 90; });
      if (hid) api.flyTo(t.x, t.y, api.pz.z, true);
      api.toast('info', t.name + ': коснитесь клетки, куда ' + (how === 'unseat' ? 'слезть.' : 'спрыгнуть.'));
    });
  }
  api.over.addEventListener('click', function (e) {
    var b = e.target.closest('[data-spot]'); if (!b || !box) return;
    var p = b.dataset.spot.split(','), id = +box.dataset.of, how = box.dataset.how; clear();
    post(id, {action: how, x: p[0], y: p[1]});
  });
  api.stage.addEventListener('pointerdown', function (e) { if (box && !e.target.closest('[data-spot]')) clear(); }, true);
  document.addEventListener('keydown', function (e) { if (box && e.key === 'Escape') { e.stopPropagation(); clear(); } }, true);
  api.on('state', function () { var t = box && S.tokens[box.dataset.of]; if (box && !(t && t.on)) clear(); });
};
