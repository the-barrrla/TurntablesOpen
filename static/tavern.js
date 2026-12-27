/* Меню таверны на «Отряде» (turntables/food_tavern.py): выбор блюд, «С собой», «Угостить отряд». Содержимое — /campaign/<id>/tavern.json,
   итог считает и сервер: он сверяет цены с теми, что видел игрок. */
(function () {
  'use strict';
  var dlg = document.getElementById('tavern-dlg');
  if (!dlg) return;
  var box = dlg.querySelector('[data-tavern]'), data = null, cart = {}, go = {}, hero = null, busy = false;

  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]; }); }
  function money(cp) {
    var out = [];
    [[100, 'зм'], [10, 'см'], [1, 'мм']].forEach(function (x) { var n = Math.floor(cp / x[0]); cp -= n * x[0]; if (n) out.push(n + ' ' + x[1]); });
    return out.join(' ') || 'даром';
  }
  function stars(q) { var h = ''; for (var i = 1; i <= 4; i++) h += '<i' + (i <= q ? ' class="on"' : '') + '></i>'; return '<span class="fd-stars" title="' + ['', 'Простое', 'Обычное', 'Хорошее', 'Отличное'][q] + '">' + h + '</span>'; }
  function me() { return data.heroes.filter(function (h) { return h.id === hero; })[0] || data.heroes[0]; }
  function sums() {
    var cp = 0, pts = 0, n = 0;
    data.rows.forEach(function (x, i) { var k = cart[i] || 0; n += k; cp += k * x.cp; if (!go[i]) pts += k * x.pts; });
    return {cp: cp, pts: pts, n: n};
  }
  function draw() {
    if (!data) return;
    if (!data.open) { if (dlg.open) dlg.close(); return; }
    var h = me(), s = sums(), act = document.activeElement, key = act && box.contains(act) ? act.dataset.k : '', list = box.querySelector('ul'), top = list ? list.scrollTop : 0;
    if (h) hero = h.id;
    dlg.querySelector('[data-tavern-title]').textContent = data.title;
    dlg.querySelector('[data-tavern-purse]').textContent = h ? 'в кошельке ' + h.purse : '';
    var html = data.heroes.length > 1 ? '<label class="fd-pay">Платит <select data-tavern-hero>' + data.heroes.map(function (x) { return '<option value="' + x.id + '"' + (x === h ? ' selected' : '') + '>' + esc(x.name) + '</option>'; }).join('') + '</select></label>' : '';
    html += '<ul class="fd-menu-rows' + (data.quality ? '' : ' no-q') + (data.norm ? '' : ' no-pts') + '"><li class="hd" aria-hidden="true"><span></span><span>Блюдо</span><span class="q">Качество</span><span class="c">Цена</span><span class="s">Сытость</span><span></span></li>' + data.rows.map(function (x, i) {
      var n = cart[i] || 0, sub = [x.tag, x.go && !n ? 'можно с собой, ' + x.go : ''].filter(Boolean).join(', ');
      return '<li' + (n ? ' class="on"' : '') + '><span class="fd-ic"><svg aria-hidden="true"><use href="' + esc(x.i) + '"/></svg></span><span class="fd-n"><b>' + esc(x.n) + '</b>' + (sub ? '<small>' + esc(sub) + '</small>' : '') +
        (x.go && n ? '<label class="check"><input type="checkbox" data-k="g' + i + '" data-tavern-go="' + i + '"' + (go[i] ? ' checked' : '') + '> С собой, ' + esc(x.go) + '</label>' : '') + '</span>' +
        '<span class="q">' + stars(x.q) + '</span><span class="c">' + esc(x.price) + '</span><span class="s fd-pts">' + (x.pts || '') + '</span>' +
        (h ? (n ? '<span class="fd-step"><button type="button" data-k="m' + i + '" data-tavern-n="' + i + '" data-d="-1" aria-label="Меньше: ' + esc(x.n) + '">−</button><b>' + n + '</b><button type="button" data-k="p' + i + '" data-tavern-n="' + i + '" data-d="1" aria-label="Больше: ' + esc(x.n) + '">+</button></span>' :
          '<button type="button" class="btn btn-ghost" data-k="p' + i + '" data-tavern-n="' + i + '" data-d="1">Взять</button>') : '<span></span>') + '</li>';
    }).join('') + '</ul>';
    html += '<div class="fd-foot"><span class="fd-today">' + (h && data.norm ? 'Сегодня: <b>' + h.ate + (s.pts ? ' + ' + s.pts : '') + '</b> из ' + data.norm : '') + '</span><span class="fdt-acts">' +
      (data.edit ? '<a class="btn btn-ghost" href="' + esc(data.edit) + '">Изменить меню</a>' : '') +
      (h && data.guests > 1 ? '<button type="button" class="btn btn-ghost" data-tavern-order="treat"' + (s.n ? '' : ' disabled') + '>Угостить отряд' + (s.n && s.cp ? ' · ' + money(s.cp * data.guests) : '') + '</button>' : '') +
      (h ? '<button type="button" class="btn" data-tavern-order=""' + (s.n && s.cp <= h.cp ? '' : ' disabled') + '>' + (s.n && s.cp > h.cp ? 'Не хватает ' + money(s.cp - h.cp) : 'Заказать' + (s.n ? ' · ' + money(s.cp) : '')) + '</button>' : '') + '</span></div>';
    box.innerHTML = html; box.querySelector('ul').scrollTop = top;
    if (key) { var f = box.querySelector('[data-k="' + key + '"]') || box.querySelector('[data-k="p' + key.slice(1) + '"]'); if (f) f.focus({preventScroll: true}); }
  }
  function got(j) { if (data && data.open && j.open && data.id !== j.id) { cart = {}; go = {}; } data = j; draw(); }
  function load() { return fetch(dlg.dataset.tavernUrl, {credentials: 'same-origin', cache: 'no-store'}).then(function (r) { if (!r.ok) throw r.status; return r.json(); }).then(got); }
  function order(treat) {
    if (busy) return;
    var fd = new FormData();
    busy = true;
    fd.set('csrf_token', dlg.dataset.csrf); fd.set('hero', hero);
    if (treat) fd.set('treat', '1');
    data.rows.forEach(function (x, i) { if (cart[i]) { fd.append('row', i); fd.append('n', cart[i]); fd.append('cp', x.cp); fd.append('name', x.n); if (go[i] && !treat) fd.append('go', i); } });
    fetch(data.url, {method: 'POST', body: fd, credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}}).then(function (r) { if (r.status === 403) throw 403; return r.json(); }).then(function (j) {
      if (j.ok) { cart = {}; go = {}; if (window.Toast) Toast.ok(j.message); got(j.tavern); dlg.close(); if (window.liveRefreshNow) window.liveRefreshNow(); }
      else { got(j.tavern); if (window.Toast) Toast.error(j.error); }
    }).catch(function (e) { if (window.Toast) Toast.error(e === 403 ? 'Сейчас заказать нельзя.' : 'Не удалось заказать. Проверьте связь и повторите.'); }).then(function () { busy = false; });
  }
  function open() { return load().then(function () { if (data.open && !dlg.open) dlg.showModal(); }, function () { if (window.Toast) Toast.error('Не удалось открыть меню. Проверьте связь.'); }); }
  document.addEventListener('click', function (e) {
    var b;
    if (e.target.closest('[data-tavern-open]')) return void open();
    if ((b = e.target.closest('[data-tavern-n]'))) { var i = b.dataset.tavernN; cart[i] = Math.max(0, Math.min(50, (cart[i] || 0) + +b.dataset.d)); if (!cart[i]) delete go[i]; return draw(); }
    if ((b = e.target.closest('[data-tavern-order]'))) order(b.dataset.tavernOrder === 'treat');
  });
  box.addEventListener('change', function (e) {
    var d = e.target.dataset;
    if ('tavernHero' in d) { hero = +e.target.value; draw(); }
    if (d.tavernGo) { go[d.tavernGo] = e.target.checked; draw(); }
  });
  if (location.hash === '#tavern') open();
})();
