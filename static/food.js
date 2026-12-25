/* Еда и вода (turntables/food.py): окно «Ужин отряда», «Отряд недоел» Мастеру, кнопки карточки героя и плашки места.
   Окна наполняет /campaign/<id>/food.json; их правят вместе, поэтому открытое окно перечитывается, когда меняется версия кампании
   (событие live-data из static/live.js). Каждое нажатие сразу уходит на сервер, он отвечает новым содержимым. */
(function () {
  'use strict';
  var dlg = document.getElementById('food-dlg');
  if (!dlg) return;
  var due = document.getElementById('food-due-dlg'), body = dlg.querySelector('[data-food-body]');
  var data = null, tab = null, off = {}, ver = null, busy = false, whoOpen = false;

  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]; }); }
  function ic(id) { var u = dlg.querySelector('h2 use').getAttribute('href').split('#')[0]; return '<svg class="ic" aria-hidden="true"><use href="' + u + '#' + id + '"/></svg>'; }
  function pic(x) { return '<span class="fd-ic">' + (x.s ? '<img src="' + esc(x.s) + '" alt="">' : x.i ? '<svg aria-hidden="true"><use href="' + esc(x.i) + '"/></svg>' : ic('u-food')) + '</span>'; }
  function sat(x) { return data.mode === 'rations' ? '<span></span>' : '<span class="fd-sat"><small>сытость</small><span class="fd-pts">' + esc(x.pts) + '</span></span>'; }
  function age(x) {
    var h = '';
    if (x.fresh != null) { h = '<span class="fd-age' + (x.fresh <= 1 ? ' w' : '') + '" aria-hidden="true">'; for (var i = 0; i < 5; i++) h += '<i' + (i < x.fresh ? ' class="on"' : '') + '></i>'; h += '</span>'; }
    return h + '<span' + (x.bad ? ' class="fd-bad"' : '') + '>' + esc(x.left) + '</span>';
  }

  /* ---------- «Ужин отряда» ---------- */
  function bar(t) {
    return '<div class="fd-sum"><b>' + esc(t.total) + '<small> / ' + esc(t.norm) + '</small></b><span class="fd-bar" aria-hidden="true"><i class="day" style="width:' + t.p[0] + '%"></i><i class="pot" style="width:' + t.p[1] + '%"></i></span>' +
      '<span class="fd-leg">' + (t.day !== '0' ? '<span><i class="day"></i>съедено днём ' + esc(t.day) + '</span>' : '') + '<span><i class="pot"></i>в котле ' + esc(t.got) + '</span>' +
      (t.miss ? '<span class="fd-short">не хватает ' + esc(t.miss) + '</span>' : '<span class="ok">' + (t.who ? 'хватит' : 'всем хватит') + '</span>') + '</span></div>';
  }
  function water(t) {
    var w = t.water, p = data.place;
    if (!w || p.water) return '';
    return '<div class="fd-water' + (w.low ? ' is-low' : '') + '">' + ic('u-water') + '<span class="fd-bar" aria-hidden="true"><i class="wet" style="width:' + w.p + '%"></i></span><span>Воды рядом нет' + (p.hot ? ', жарко' : '') + '. С собой <b>' + esc(w.have) + '</b>, на сутки ' + esc(w.need) + '</span></div>';
  }
  function draw() {
    if (!data) return;
    var ts = data.tables, t = ts.filter(function (x) { return x.key === tab; })[0] || ts[0], top = body.scrollTop, act = document.activeElement, key = act && body.contains(act) ? act.dataset.k : '';
    dlg.querySelector('[data-food-title]').textContent = t && t.who ? 'Ужин: ' + t.who : 'Ужин отряда';
    if (!t) { body.innerHTML = '<p class="fd-empty">В отряде пока некому есть.</p>'; return; }
    tab = t.key;
    var h = ts.length > 1 ? '<div class="seg fd-tabs" role="group" aria-label="Чей ужин">' + ts.map(function (x) { return '<button type="button" class="' + (x === t ? 'active' : '') + '" aria-pressed="' + (x === t) + '" data-food-tab="' + esc(x.key) + '">' + esc(x.who || 'Отряд') + '</button>'; }).join('') + '</div>' : '';
    if (data.mode !== 'off') {
      h += bar(t) + water(t) + '<div class="fd-cols"><div><h3>В котле</h3>' + (t.pot.length ? '<ul class="fd-pot">' + t.pot.map(function (x) {
        return '<li' + (x.bad ? ' class="is-bad"' : '') + '><em>×' + x.put + '</em><button type="button" class="fd-out" data-k="o' + x.id + '" data-food-put="' + x.id + '" data-n="' + (x.put - 1) + '" aria-label="Убрать из котла: ' + esc(x.n) + '">−</button>' + pic(x) + '<span>' + esc(x.n) + '</span>' + sat(x) +
          (x.bad ? '<small class="fd-bad">испорчено</small>' : '') + (t.who ? '' : '<small>' + esc(x.who) + '</small>') + '</li>';
      }).join('') + '</ul>' : '<p class="fd-empty">Котёл пуст.</p>') + '</div>';
      h += '<div><h3>' + (data.admin ? 'Еда в сумках' : 'Ваша еда') + '</h3>' + (t.bag.length ? '<ul class="fd-rows">' + t.bag.map(function (x) {
        var stop = x.put >= x.have || (x.bad && data.bad === 'no');
        return '<li>' + pic(x) + '<span class="fd-n"><b>' + esc(x.n) + (x.have > 1 ? ' ×' + x.have : '') + '</b><small>' + age(x) + '</small>' + (x.who ? '<small>' + esc(x.who) + '</small>' : '') + '</span>' + sat(x) +
          '<span class="fd-step"><button type="button" data-k="m' + x.id + '" data-food-put="' + x.id + '" data-n="' + (x.put - 1) + '"' + (x.put ? '' : ' disabled') + ' aria-label="Меньше: ' + esc(x.n) + '">−</button><b>' + x.put + '</b><button type="button" data-k="p' + x.id + '" data-food-put="' + x.id + '" data-n="' + (x.put + 1) + '"' + (stop ? ' disabled' : '') + ' aria-label="Больше: ' + esc(x.n) + '">+</button></span></li>';
      }).join('') + '</ul>' : '<p class="fd-empty">' + (data.admin ? 'В сумках еды нет.' : 'У вас еды нет.') + '</p>') + '</div></div>';
    } else h += water(t) || '<p class="muted">Вода рядом есть.</p>';
    if (data.admin) h += '<details class="fd-who"' + (whoOpen ? ' open' : '') + '><summary>Кто ест: ' + t.eaters.filter(function (e) { return !e.skip; }).length + ' из ' + t.eaters.length + '</summary><ul class="fd-people">' + t.eaters.map(function (e) {
      return '<li><label class="plate"><input type="checkbox" data-food-skip="' + esc(e.key) + '"' + (e.skip ? '' : ' checked') + '> ' + esc(e.name) + (e.why ? ' <small>' + esc(e.why) + '</small>' : e.ate ? ' <small>съедено ' + esc(e.ate) + '</small>' : '') + '</label></li>';
    }).join('') + '</ul></details>';
    h += '<div class="fd-foot">' + (data.mode === 'off' ? '' : '<button type="button" class="btn btn-ghost" data-k="fill" data-food-fill>' + ic('u-magic') + ' Собрать до полной</button>') + '<button type="button" class="btn" data-close-dialog>Готово</button></div>';
    body.innerHTML = h; body.scrollTop = top;
    if (key) { var f = body.querySelector('[data-k="' + key + '"]:not(:disabled)'); if (f) f.focus({preventScroll: true}); }
  }

  /* ---------- «Отряд недоел» ---------- */
  function pips(list) { return '<span class="fd-pips" aria-hidden="true">' + list.map(function (t) { return '<i class="' + (t === 1 ? 'on' : t ? 'h' : '') + '"></i>'; }).join('') + '</span>'; }
  function drawDue() {
    if (!due || !data) return;
    var d = data.due, box = due.querySelector('[data-food-due]'), kept = {};
    if (!d) { if (due.open) due.close(); return; }
    box.querySelectorAll('input[data-die]').forEach(function (x) { kept[x.dataset.die] = x.value; });
    due.querySelector('[data-food-due-title]').textContent = d.food ? 'Отряд недоел' : 'Отряду не хватило воды';
    var h = d.food && d.norm !== '0' ? '<div class="fd-sum"><b>' + esc(d.got) + '<small> / ' + esc(d.norm) + '</small></b><span class="fd-bar" aria-hidden="true"><i class="pot" style="width:' + d.pct + '%"></i></span><span class="fd-leg"><span>' + (d.nights > 1 ? 'Ночей: ' + d.nights : 'За сутки') + '</span><span class="fd-short">не хватило ' + esc(d.miss) + '</span></span></div>' : '';
    h += '<ul class="fd-rows">' + d.rows.map(function (r) {
      var no = off[r.key], line = [], bad = r.exh || r.edge || r.water;
      if (r.days) line.push(r.days.charAt(0).toUpperCase() + r.days.slice(1) + ' из ' + r.lim + (r.exh ? '' : r.edge ? ', завтра истощение' : ''));
      if (r.exh) line.push('истощение ' + r.now + ' → ' + Math.min(6, r.now + r.exh));
      if (r.half) line.push('отдых неполный: половина хитов и ячеек');
      if (r.water) line.push(r.water === 'exh' ? 'почти без воды: истощение +' + r.dry : 'мало воды: спасбросок Телосложения Сл ' + d.dc + ', провал: истощение +' + r.dry);
      return '<li class="' + (no ? 'is-off' : '') + (bad && !no ? ' is-low' : '') + '"><span class="fd-n"><b>' + esc(r.name) + '</b><small' + (bad && !no ? ' class="fd-bad"' : '') + '>' + (no ? 'Без последствий' : esc(line.map(function (s) { return s.charAt(0).toUpperCase() + s.slice(1); }).join('. '))) + '</small></span>' + (r.days ? pips(r.ticks) : '<span></span>') +
        '<span class="fd-ctl">' + (r.water === 'save' && !r.pc && !no ? '<label class="fd-die">К20 <input data-die="' + esc(r.key) + '" inputmode="numeric" maxlength="2" autocomplete="off" value="' + esc(kept[r.key] || '') + '"></label>' : '') +
        '<button type="button" class="btn btn-ghost" data-food-off="' + esc(r.key) + '">' + (no ? 'Вернуть' : 'Простить') + '</button></span></li>';
    }).join('') + '</ul>';
    if (d.rows.some(function (r) { return r.water === 'save' && r.pc && !off[r.key]; })) h += '<p class="muted small">Спасбросок от жажды попросит у игроков кнопка «Записать».</p>';
    var left = d.rows.filter(function (r) { return !off[r.key]; }).length;
    box.innerHTML = h + '<div class="fd-foot"><button type="button" class="btn btn-ghost" data-food-forgive>Никому ничего</button><button type="button" class="btn" data-food-settle' + (left ? '' : ' disabled') + '>' + (left === d.rows.length ? 'Записать всем' : 'Записать: ' + left) + '</button></div>';
  }

  /* ---------- сервер ---------- */
  function got(j) { data = j; draw(); drawDue(); }
  function load() { return fetch(dlg.dataset.foodUrl, {credentials: 'same-origin', cache: 'no-store'}).then(function (r) { if (!r.ok) throw r.status; return r.json(); }).then(got); }
  function send(f) {
    if (busy) return Promise.resolve(null);
    busy = true;
    var fd = new FormData();
    fd.set('csrf_token', dlg.dataset.csrf);
    Object.keys(f).forEach(function (k) { (Array.isArray(f[k]) ? f[k] : [f[k]]).forEach(function (v) { fd.append(k, v); }); });
    return fetch(dlg.dataset.foodPost, {method: 'POST', body: fd, credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}}).then(function (r) {
      if (r.status === 403) throw 403;
      return r.json();
    }).then(function (j) {
      if (j.food) got(j.food);
      if (window.Toast) { if (!j.ok) Toast.error(j.error); else if (j.message) Toast.ok(j.message); }
      if (window.liveRefreshNow) window.liveRefreshNow();
      return j;
    }).catch(function (e) { if (window.Toast) Toast.error(e === 403 ? 'Сейчас менять нельзя.' : 'Не удалось сохранить. Проверьте связь и повторите.'); return null; })
      .then(function (j) { busy = false; return j; });
  }

  document.addEventListener('click', function (e) {
    var t = e.target, b;
    if (t.closest('[data-food-open]')) {
      var rest = t.closest('dialog');                          // из «Отдыха»: котёл поверх него
      return void load().then(function () { if (!dlg.open) dlg.showModal(); if (rest) dlg._rest = rest; }, function () { if (window.Toast) Toast.error('Не удалось открыть. Проверьте связь.'); });
    }
    if (t.closest('[data-dialog="food-due-dlg"]')) { off = {}; return void load(); }
    if ((b = t.closest('[data-food-tab]'))) { tab = b.dataset.foodTab; return draw(); }
    if ((b = t.closest('[data-food-put]'))) return void send({act: 'put', t: tab, id: b.dataset.foodPut, n: b.dataset.n});
    if (t.closest('[data-food-fill]')) return void send({act: 'fill', t: tab});
    if ((b = t.closest('[data-food-off]'))) { if (off[b.dataset.foodOff]) delete off[b.dataset.foodOff]; else off[b.dataset.foodOff] = 1; return drawDue(); }
    if (t.closest('[data-food-forgive]')) return void send({act: 'forgive'});
    if (t.closest('[data-food-settle]')) {
      var f = {act: 'settle', forgive: Object.keys(off)};
      due.querySelectorAll('input[data-die]').forEach(function (x) { f['d20:' + x.dataset.die] = x.value; });
      return void send(f);
    }
    if ((b = t.closest('[data-food-do]'))) {
      var d = b.dataset, q = {act: d.foodDo}, menu = b.closest('details.menu[open]');
      ['id', 'who', 'to', 'n'].forEach(function (k) { if (d[k] != null) q[k] = d[k]; });
      if (menu) menu.open = false;
      if (d.foodSure) return void window.sure(d.foodSure, d.foodYes).then(function (ok) { if (ok) send(q); });
      send(q);
    }
  });
  document.addEventListener('change', function (e) { var x = e.target; if (x.dataset && x.dataset.foodSkip) send({act: 'skip', key: x.dataset.foodSkip}); });
  body.addEventListener('toggle', function (e) { if (e.target.matches('.fd-who')) whoOpen = e.target.open; }, true);
  document.addEventListener('live-data', function (e) {
    var v = JSON.stringify((e.detail || {}).v || {});
    if (ver !== null && v !== ver && !busy && (dlg.open || (due && due.open))) load().catch(function () { /* следующий опрос */ });
    ver = v;
  });
  if (location.hash === '#food') load().then(function () { dlg.showModal(); });
})();
