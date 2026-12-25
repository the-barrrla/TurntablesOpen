/* Поле, фаза 7 — тактика в браузере (вызывается из static/vtt.js как VTTTactic(api), последним):
   «Прицел» — кто в кого: расстояние от края до края, укрытие с четырьмя линиями (перекрытые — красным), подсказки атаки
   (не видит цель, цель ничком, враг вплотную, фланг), дальность по выбранному оружию. У Мастера — инструмент «Прицел»:
   коснуться атакующего, затем цели. У игрока — кнопка «Прицел» в карточке своей фишки, затем касание цели.
   Считает сервер (turntables/vtt_tactic.py): игрок получает ответ только о видимой цели. */
window.VTTTactic = function (api) {
  'use strict';
  var S = api.S, root = api.root, stage = api.stage, U = api.urls, ic = api.ic, esc = api.esc, toast = api.toast;
  var GM = api.mode === 'gm', VIEW = api.mode === 'tv' || root.dataset.as === 'tv', EDIT = GM && !VIEW;
  if (VIEW) return;
  var NS = 'http://www.w3.org/2000/svg', from = null, to = null, data = null;
  var layer = document.createElementNS(NS, 'g'); layer.setAttribute('class', 'vtt-aim'); stage.querySelector('.vtt-lines').appendChild(layer);
  var bar = document.createElement('div'); bar.className = 'vtt-ui vtt-aimbar'; bar.hidden = true; stage.appendChild(bar);
  function name(id) { return (S.tokens[id] || {}).name || 'фишка'; }
  function notes(d) {                 // подсказки поля о паре; что с каждым оружием — в самом списке
    var out = [], cv = d.cover;
    if (cv && cv.level) out.push({sign: cv.level === 3 ? 'no' : 'ac', text: 'укрытие ' + cv.name + (cv.ac ? ': +' + cv.ac + ' к КД и спасброскам Ловкости' : ': цель нельзя выбрать напрямую') + (cv.why ? ' — ' + cv.why : '')});
    return out.concat(d.hints || []);
  }
  function noteList(d) {
    var list = notes(d);
    return list.length ? '<ul class="va-list">' + list.map(function (h) { return '<li class="s-' + h.sign + '">' + ({adv: '▲ ', dis: '▼ ', no: '✕ ', ac: '◆ '}[h.sign] || '') + esc(h.text) + '</li>'; }).join('') + '</ul>' : '';
  }
  /* чем ударить (turntables/vtt_strike.py): строка — оружие, числа и знак; нажатие открывает «⚡ Действие» с этой целью. Недостающее — бледнее, в конце */
  var SIGN = {adv: '▲ преимущество', dis: '▼ помеха'};
  function strikeList(d) {
    var k = d.strike, man = k && k.stunts || []; if (!k || !k.rows.length && !man.length) return '';
    return (k.spent ? '<p class="va-spent">' + (k.mode === 'reaction' ? 'Реакция уже потрачена' : 'Действие уже потрачено') + '</p>' : k.mode === 'reaction' ? '<p class="va-spent">Не свой ход: реакцией</p>' : '') +
      '<div class="va-rows">' + k.rows.map(function (r) {
        var nums = [r.hit, r.save, r.dmg ? r.dmg + (r.dt ? ' ' + r.dt : '') : '', r.lvl ? r.lvl + ' круг' : ''].filter(Boolean).join(' · ');
        return '<a class="va-row s-' + r.st + '" href="' + esc(r.href) + '"><b>' + esc(r.name) + '</b><span>' + esc(nums) + '</span>' + (SIGN[r.st] || r.note ? '<small>' + esc([SIGN[r.st], r.note].filter(Boolean).join(': ')) + '</small>' : '') + '</a>';
      }).join('') + '</div>' + (man.length ? '<div class="va-stunts">' + man.map(function (s) { return '<a class="btn btn-small btn-ghost" href="' + esc(s.href) + '">' + esc(s.name) + '</a>'; }).join('') + '</div>' : '');
  }
  function far(d) { return d.ft + ' фт.' + (d.up ? ', цель ' + (d.up > 0 ? 'выше' : 'ниже') + ' на ' + Math.abs(d.up) : ''); }
  function draw() {
    layer.innerHTML = '';
    if (!data) { bar.hidden = true; bar.innerHTML = ''; return; }
    ((data.cover || {}).lines || []).forEach(function (l) {
      var el = document.createElementNS(NS, 'line'); el.setAttribute('x1', l[0]); el.setAttribute('y1', l[1]); el.setAttribute('x2', l[2]); el.setAttribute('y2', l[3]); el.setAttribute('class', 'va-line' + (l[4] ? ' cut' : '')); layer.appendChild(el);
    });
    bar.hidden = false;
    bar.innerHTML = '<div class="va-head"><b>' + esc(name(data.from)) + ' → ' + esc(name(data.to)) + '</b> <span>' + far(data) + '</span><button type="button" class="icon-btn" data-aim="x" aria-label="Закрыть прицел">×</button></div>' +
      (noteList(data) || '<p class="vtt-muted va-clear">Ничего не мешает.</p>') + strikeList(data);
  }
  function fetchAim() {
    if (from == null || to == null) return;
    var url = U.aim + (U.aim.indexOf('?') < 0 ? '?' : '&') + 'from=' + from + '&to=' + to;
    fetch(url, {credentials: 'same-origin', cache: 'no-store'}).then(function (r) { return r.json(); }).then(function (j) {
      if (!j || !j.ok) { toast('error', (j && j.error) || 'Не получилось посчитать.'); data = null; draw(); return; }
      data = j; lastK = keyNow(); draw(); if (EDIT && api.redrawSub) api.redrawSub();
    }).catch(function () { toast('error', 'Нет связи, прицел не посчитан.'); });
  }
  var lastK = '';
  function keyNow() { var a = S.tokens[from], t = S.tokens[to]; return a && t ? [a.x, a.y, t.x, t.y, S.sr, S.lv].join(',') : ''; }
  function clear(all) { to = null; data = null; if (all) from = null; draw(); }
  root.addEventListener('click', function (e) {
    var b = e.target.closest('[data-aim]'); if (!b) return;
    var k = b.dataset.aim;
    if (k === 'x') { clear(!EDIT); stopAim(); }
    else if (k === 'again') clear(false);
    else if (k === 'who') clear(true);
    else if (k === 'start') { from = (api.cardToken() || api.mine() || {}).id || null; if (from != null) { aiming = true; api.closeCard(); toast('info', 'Прицел: коснитесь цели.'); root.classList.add('vtt-aiming'); } }
    if (EDIT && api.redrawSub) api.redrawSub();
  });
  api.on('state', function () {        // фишки сдвинулись — пересчитать; пропали — убрать
    if (!data) return;
    if (!S.tokens[data.from] || !S.tokens[data.to]) { clear(false); return; }
    var k = keyNow();
    if (k !== lastK) { lastK = k; fetchAim(); }
  });

  /* ---------- нажал на врага — чем его ударить: у игрока в карточке фишки, у Мастера в инспекторе (бьёт тот, чей ход) ---------- */
  var known = {key: '', d: null, busy: ''};
  function turnTok() { var k = (S.combat || {}).turn; return k ? Object.keys(S.tokens).map(function (i) { return S.tokens[i]; }).filter(function (t) { return t.key === k; })[0] || null : null; }
  function striker(t) {
    var now = turnTok(), who = GM ? now : now && now.own ? now : api.mine();
    return who && who.id !== t.id && who.side !== t.side && !(t.live || {}).dead && ((S.combat || {}).order || []).some(function (o) { return o.key === t.key; }) ? who : null;
  }
  function strikeFor(t, redraw) {
    var who = striker(t); if (!who) return '';
    var key = [who.id, t.id, who.x, who.y, t.x, t.y, S.sr, S.lv, (S.combat || {}).turn].join(',');
    if (known.key !== key && known.busy !== key) {
      known.busy = key;
      fetch(U.aim + (U.aim.indexOf('?') < 0 ? '?' : '&') + 'from=' + who.id + '&to=' + t.id, {credentials: 'same-origin', cache: 'no-store'}).then(function (r) { return r.json(); }).then(function (j) {
        known = {key: key, d: j && j.ok ? j : null, busy: ''}; redraw(t);
      }).catch(function () { known.busy = ''; });
    }
    var d = known.d && known.d.from === who.id && known.d.to === t.id ? known.d : null, list = d ? strikeList(d) : '';
    return list ? '<div class="va-strike">' + (GM ? '<b>' + esc(who.name) + ' бьёт · ' + far(d) + '</b>' : '') + noteList(d) + list + '</div>' : '';
  }

  /* ---------- игрок: «Прицел» в карточке своей фишки, затем касание цели ---------- */
  var aiming = false;
  function stopAim() { aiming = false; root.classList.remove('vtt-aiming'); }
  if (!GM) {
    var prevCard = api.cardExtra, prevTap = api.onTap;
    api.cardExtra = function (t) {
      var h = prevCard ? prevCard(t) : '';
      return t.mine || t.own ? h + '<span class="vc-btns"><button type="button" class="btn btn-small btn-ghost" data-aim="start">' + ic('u-aoe-line') + ' Прицел: расстояние и укрытие</button></span>' : h + strikeFor(t, function () { if ((api.cardToken() || {}).id === t.id) api.openCard(S.tokens[t.id]); });
    };
    api.onTap = function (pt, e, dbl) {
      if (aiming) {
        var hit = document.elementFromPoint(e.clientX, e.clientY); hit = hit && hit.closest ? hit.closest('.vt') : null;
        var t = hit && S.tokens[hit.dataset.id];
        if (t && t.id !== from) { to = t.id; fetchAim(); return true; }
        if (!t) { stopAim(); clear(true); return true; }
      }
      return prevTap ? prevTap(pt, e, dbl) : false;
    };
    return;
  }
  if (!EDIT) return;

  /* ================= Мастер: инструмент «Прицел» ================= */
  function on() { return api.tool && api.tool() === 'aim'; }
  var prevSub = api.subFor, prevIns = api.inspectExtra;
  function note(t) { return '<span class="btn btn-small btn-ghost" style="cursor: default">' + t + '</span>'; }
  api.subFor = function (tool) {
    if (tool !== 'aim') return prevSub ? prevSub(tool) : null;
    if (from == null || !S.tokens[from]) return note('Прицел: коснитесь фишки того, кто атакует');
    if (to == null || !S.tokens[to]) return note('Атакует ' + esc(name(from)) + ', теперь коснитесь цели') + '<button type="button" class="btn btn-small btn-ghost" data-aim="who">Другой атакующий</button>';
    var lk = (S.tokens[from].links || {}).action;
    return note(esc(name(from)) + ' → ' + esc(name(to))) + '<button type="button" class="btn btn-small btn-ghost" data-aim="again">Другая цель</button><button type="button" class="btn btn-small btn-ghost" data-aim="who">Другой атакующий</button>' +
      (lk ? '<a class="btn btn-small" href="' + esc(lk) + '">' + ic('u-action') + ' Действие</a>' : '');
  };
  api.on('select', function (ids) {
    if (!on() || !ids || ids.length !== 1) return;
    var id = ids[0];
    if (from == null || !S.tokens[from]) { from = id; to = null; data = null; draw(); }
    else if (id !== from) { to = id; fetchAim(); }
    if (api.redrawSub) api.redrawSub();
  });
  api.on('tool', function (t) {
    if (t === 'aim') { var s = api.selected(); from = s.length === 1 ? s[0] : null; to = null; data = null; draw(); if (api.redrawSub) api.redrawSub(); }
    else clear(true);
  });
  /* инспектор: досягаемость существа (для атак по возможности и «не достаёт») */
  api.inspectTop = function (t) { return on() ? '' : strikeFor(t, function () { api.redrawInsp(); }); };
  api.inspectExtra = function (t) {
    var h = prevIns ? prevIns(t) : '', low = U.ground && !(t.live || {}).dead ? t.ground || [] : [];
    if (low.length) h += '<div class="vi-move vi-ground"><b>На земле</b><div class="row">' + low.map(function (g) {      // выбитое из рук (turntables/disarm.py)
      return '<button type="button" class="btn btn-small btn-ghost" data-vi-ground="' + esc(g.id) + '">Подобрать: ' + esc(g.name) + (g.ft == null ? '' : ' <small>' + (g.ft ? g.ft + ' фт.' : 'у ног') + '</small>') + '</button>';
    }).join('') + '</div></div>';
    return h + '<label class="vi-reach">Досягаемость <select data-vi-reach>' + [5, 10, 15, 20].map(function (v) { return '<option value="' + v + '"' + ((t.reach || 5) === v ? ' selected' : '') + '>' + v + ' фт.</option>'; }).join('') + '</select></label>';
  };
  root.addEventListener('click', function (e) {
    var b = e.target.closest('[data-vi-ground]'), s = api.selected(), t = s.length === 1 && S.tokens[s[0]]; if (!b || !t) return;
    b.disabled = true;
    api.post(U.ground, {id: b.dataset.viGround, who: t.actor}).then(function (j) { b.disabled = false; if (j && j.ok) toast('ok', j.text); if (api.poll) api.poll(); });
  });
  root.addEventListener('change', function (e) {
    if (e.target.matches('[data-vi-reach]') && api.selected().length) api.post(U.token, {action: 'reach', ids: JSON.stringify(api.selected()), reach: e.target.value});
  });
};
