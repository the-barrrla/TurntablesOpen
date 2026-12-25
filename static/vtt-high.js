/* Поле: высота фишки (вызывается из static/vtt.js как VTTHigh(api)). Блок «Высота» в карточке своей фишки и в инспекторе Мастера:
   степпер по 5 футов и «На землю»; у падающей — «Падает с 30 фт.» и поле для выпавшего урона. Считает сервер
   (turntables/vtt_high.py): подъём тратит движение хода, расстояния и области учитывают высоту. */
window.VTTHigh = function (api) {
  'use strict';
  var S = api.S, U = api.urls, root = api.root, GM = api.mode === 'gm', ic = api.ic, esc = api.esc, want = {}, timer = {};

  api.highText = function (e) { return !e ? '' : e > 0 ? '↑' + e : '↓' + -e; };
  function sign(t) { var k = (t.mv || {}).mode; return k === 'swim' || k === 'burrow' ? -1 : k === 'fly' || k === 'climb' ? 1 : 0; }
  function stepper(id, v, name) {
    return '<span class="stepper"><button type="button" data-high-by="-5" aria-label="' + name + ': меньше">−</button><input type="number" step="5" inputmode="numeric" data-high-in value="' + v + '" aria-label="' + name + ', футов">' +
      '<button type="button" data-high-by="5" aria-label="' + name + ': больше">+</button></span>';
  }
  api.stepper = stepper;
  function drop(t) {                   // падает: сколько костей и сколько выпало
    var n = Math.min(20, Math.floor(t.elev / 10));
    return '<form class="vtt-drop" data-land="' + t.id + '"><b>' + ic('u-warning') + ' Падает с ' + t.elev + ' фт.: ' + esc(t.mv.fall) + '</b>' +
      (n ? '<label>Урон, ' + n + 'к6 дробящего<input name="n" type="number" min="0" max="500" inputmode="numeric" autocomplete="off"></label><button class="btn">Применить</button>' : '') +
      '<button type="button" class="btn' + (n ? ' btn-ghost' : '') + '" data-land-0>' + (n ? 'Без урона' : 'На земле') + '</button></form>';
  }
  /* always — и у стоящего на земле (у Мастера в «Ещё»): поставить на крышу или на дерево */
  api.highBlock = function (t, always) {
    if (t.mv && t.mv.fall && t.elev > 0) return always ? '' : drop(t);
    var s = sign(t), e = want[t.id] != null ? want[t.id] : t.elev || 0;
    if (always ? s || e : !s && !e) return '';                       // показан один раз: либо у движения, либо в «Ещё»
    var deep = s < 0 || !s && e < 0, name = deep ? 'Глубина' : 'Высота';
    if (!GM && !s) return '<div class="vtt-high" data-high="' + t.id + '"><span>Стоит: ' + name.toLowerCase() + ' ' + Math.abs(e) + ' фт.</span></div>';
    return '<div class="vtt-high" data-high="' + t.id + '"' + (deep ? ' data-deep' : '') + '><span>' + name + ', фт.</span>' + stepper(t.id, deep ? -e : e, name) +
      (e ? '<button type="button" class="btn btn-ghost" data-high-to="0">' + (deep ? 'Наверх' : 'На землю') + '</button>' : '') + '</div>';
  };
  function send(id, v, wait) {
    want[id] = Math.round(v / 5) * 5; clearTimeout(timer[id]);
    timer[id] = setTimeout(function () {
      var t = S.tokens[id], to = want[id];
      if (!t || to === (t.elev || 0)) { delete want[id]; return; }
      api.post(U.token, {action: 'high', ids: JSON.stringify([+id]), elev: to}).then(function (j) {
        if (want[id] === to) delete want[id];
        var m = j && j.move || {};
        if (m.wait) api.toast('info', 'Ждём ответа: ' + m.wait.join(', ') + ' может ударить вслед.');
        if (api.redrawInsp) api.redrawInsp();
        if (!(j && j.ok) && api.cardToken() && api.cardToken().id === +id) api.openCard(api.cardToken());
      });
    }, wait ? 450 : 0);
  }
  root.addEventListener('click', function (e) {
    var box = e.target.closest('[data-high]'), b = e.target.closest('[data-high-by], [data-high-to], [data-land-0]'); if (!b) return;
    if (b.matches('[data-land-0]')) { land(b.closest('[data-land]').dataset.land, 0); return; }
    if (!box) return;
    var id = box.dataset.high, inp = box.querySelector('[data-high-in]'), t = S.tokens[id]; if (!t) return;
    if (b.dataset.highTo) { send(id, 0); return; }
    var v = (Math.round((+inp.value || 0) / 5) * 5) + +b.dataset.highBy;
    if (!GM || sign(t)) v = Math.max(0, v);          // у летящего вниз — только до земли, у плывущего вверх — до поверхности
    inp.value = v; send(id, 'deep' in box.dataset ? -v : v, true);
  });
  root.addEventListener('change', function (e) {
    if (!e.target.matches('[data-high-in]')) return;
    var box = e.target.closest('[data-high]'); if (!box) return;
    var v = +e.target.value || 0; e.target.blur(); send(box.dataset.high, 'deep' in box.dataset ? -v : v);
  });
  function land(id, n) { api.post(U.token, {action: 'land', ids: JSON.stringify([+id]), n: n}); }
  root.addEventListener('submit', function (e) {
    var f = e.target.closest('[data-land]'); if (!f) return;
    e.preventDefault();
    if (f.n.value === '') { f.n.focus(); return; }
    var n = +f.n.value; f.n.blur(); land(f.dataset.land, n);
  });
};
