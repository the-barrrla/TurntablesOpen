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
  var NS = 'http://www.w3.org/2000/svg', from = null, to = null, data = null, weapon = 'melee';
  var RANGES = [['melee', 'Рукопашная'], ['20/60', 'Метательное 20/60'], ['30/120', '30/120'], ['80/320', 'Короткий лук 80/320'], ['150/600', 'Длинный лук 150/600'], ['spell', 'Без дальности']];
  var layer = document.createElementNS(NS, 'g'); layer.setAttribute('class', 'vtt-aim'); stage.querySelector('.vtt-lines').appendChild(layer);
  var bar = document.createElement('div'); bar.className = 'vtt-ui vtt-aimbar'; bar.hidden = true; stage.appendChild(bar);
  function name(id) { return (S.tokens[id] || {}).name || 'фишка'; }
  function notes(d) {                 // подсказки с учётом выбранного оружия
    var out = [], cv = d.cover, melee = weapon === 'melee', r = weapon.split('/');
    if (melee && d.ft > d.reach) out.push({sign: 'no', text: 'не достаёт: ' + d.ft + ' фт., досягаемость ' + d.reach});
    if (r.length === 2) {
      if (d.ft > +r[1]) out.push({sign: 'no', text: 'вне дальности: ' + d.ft + ' фт., предел ' + r[1]});
      else if (d.ft > +r[0]) out.push({sign: 'dis', text: 'дальняя дистанция (дальше ' + r[0] + ' фт.): помеха'});
    }
    if (cv && cv.level) out.push({sign: cv.level === 3 ? 'no' : 'ac', text: 'укрытие ' + cv.name + (cv.ac ? ': +' + cv.ac + ' к КД и спасброскам Ловкости' : ': цель нельзя выбрать напрямую') + (cv.why ? ' (' + cv.why + ')' : '')});
    (d.hints || []).forEach(function (h) { if ((h.ranged && melee) || (h.melee && !melee)) return; out.push(h); });
    return out;
  }
  function draw() {
    layer.innerHTML = '';
    if (!data) { bar.hidden = true; bar.innerHTML = ''; return; }
    ((data.cover || {}).lines || []).forEach(function (l) {
      var el = document.createElementNS(NS, 'line'); el.setAttribute('x1', l[0]); el.setAttribute('y1', l[1]); el.setAttribute('x2', l[2]); el.setAttribute('y2', l[3]); el.setAttribute('class', 'va-line' + (l[4] ? ' cut' : '')); layer.appendChild(el);
    });
    var list = notes(data), adv = list.some(function (h) { return h.sign === 'adv'; }), dis = list.some(function (h) { return h.sign === 'dis'; });
    var sum = list.some(function (h) { return h.sign === 'no'; }) ? 'Атака невозможна (Мастер может решить иначе)' : adv && dis ? 'Преимущество и помеха: обычный бросок' : adv ? 'Преимущество' : dis ? 'Помеха' : 'Обычный бросок';
    bar.hidden = false;
    bar.innerHTML = '<div class="va-head"><b>' + esc(name(data.from)) + ' → ' + esc(name(data.to)) + '</b> · ' + data.ft + ' фт. от края до края<button type="button" class="icon-btn" data-aim="x" aria-label="Закрыть прицел">×</button></div>' +
      '<div class="seg va-w">' + RANGES.map(function (r) { return '<button type="button" data-aim-w="' + r[0] + '" aria-pressed="' + (r[0] === weapon) + '">' + (r[0] === 'melee' ? 'Рукопашная · ' + data.reach + ' фт.' : r[1]) + '</button>'; }).join('') + '</div>' +
      (list.length ? '<ul class="va-list">' + list.map(function (h) { return '<li class="s-' + h.sign + '">' + ({adv: '▲ ', dis: '▼ ', no: '✕ ', ac: '◆ '}[h.sign] || '') + esc(h.text) + '</li>'; }).join('') + '</ul>' : '<p class="vtt-muted">Ничего не мешает: укрытия нет, цель видна.</p>') +
      '<p class="va-sum">' + sum + '</p>';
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
    var b = e.target.closest('[data-aim], [data-aim-w]'); if (!b) return;
    if (b.dataset.aimW) { weapon = b.dataset.aimW; draw(); return; }
    var k = b.dataset.aim;
    if (k === 'x') { clear(!EDIT); stopAim(); }
    else if (k === 'again') clear(false);
    else if (k === 'who') clear(true);
    else if (k === 'start') { from = (api.mine() || {}).id || null; if (from != null) { aiming = true; api.closeCard(); toast('info', 'Прицел: коснитесь цели.'); root.classList.add('vtt-aiming'); } }
    if (EDIT && api.redrawSub) api.redrawSub();
  });
  api.on('state', function () {        // фишки сдвинулись — пересчитать; пропали — убрать
    if (!data) return;
    if (!S.tokens[data.from] || !S.tokens[data.to]) { clear(false); return; }
    var k = keyNow();
    if (k !== lastK) { lastK = k; fetchAim(); }
  });

  /* ---------- игрок: «Прицел» в карточке своей фишки, затем касание цели ---------- */
  var aiming = false;
  function stopAim() { aiming = false; root.classList.remove('vtt-aiming'); }
  if (!GM) {
    var prevCard = api.cardExtra, prevTap = api.onTap;
    api.cardExtra = function (t) {
      var h = prevCard ? prevCard(t) : '';
      return t.mine ? h + '<span class="vc-btns"><button type="button" class="btn btn-small btn-ghost" data-aim="start">' + ic('u-aoe-line') + ' Прицел: расстояние и укрытие</button></span>' : h;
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
