/* Низ листа героя: карточки (спасброски, личность, раса, предыстория, черты, владения, заклинания, заметки) стоят
   в двух колонках одинаковой высоты, без пустых мест. Колонка у карточки выбирается один раз, при открытии листа:
   раскрыли заклинание — сдвигается только то, что под ним, карточки между колонками не прыгают.
   Заклинаний больше, чем всего остального, — их карточка встаёт вниз на всю ширину; «О герое» — всегда внизу и широкая.
   Порядок в разметке не меняется; на узком экране и без скрипта — обычная сетка .sheet-grid. */
(function () {
  'use strict';
  var pack = document.getElementById('sheet-pack');
  if (!pack || !window.ResizeObserver) return;
  var cards = [];
  pack.querySelectorAll('.sheet-grid').forEach(function (g) {
    Array.prototype.forEach.call(g.children, function (el) {
      if (el.tagName === 'DIV' && !el.classList.contains('card')) Array.prototype.push.apply(cards, el.children);
      else cards.push(el);
    });
  });
  if (cards.length < 2 || cards.length > 14) return;
  var gap = parseFloat(getComputedStyle(pack).fontSize) || 16, on = false, chosen = false;
  function height(el) { return Math.ceil(el.getBoundingClientRect().height) + gap; }
  // перебор всех раскладок: первая карточка слева, колонки как можно ровнее, при равенстве — ближе к порядку в листе
  function split(list) {
    var h = list.map(height), n = list.length, best = null;
    for (var m = 0; m < 1 << (n - 1); m++) {
      var a = h[0], b = 0, turns = 0, last = 0;
      for (var i = 1; i < n; i++) {
        var right = m >> (i - 1) & 1;
        if (right) b += h[i]; else a += h[i];
        if (right === last) turns++; last = right;
      }
      var cost = Math.max(a, b) + turns * 4;
      if (!best || cost < best.cost) best = {m: m, cost: cost, a: a, b: b};
    }
    return best;
  }
  function span(el) { el.style.gridRowEnd = 'span ' + Math.round(height(el)); }
  function choose() {
    var spells = document.getElementById('spells'), about = document.getElementById('about');
    var list = cards.filter(function (el) { return el !== about; });
    if (about) { about.style.gridColumn = '1 / -1'; about.style.order = '2'; }
    list.forEach(function (el) { el.style.gridColumn = '1'; });      // мерить надо уже в ширине колонки
    if (spells && list.indexOf(spells) >= 0) {
      var rest = list.reduce(function (s, el) { return el === spells ? s : s + height(el); }, 0);
      if (height(spells) > rest) list.splice(list.indexOf(spells), 1); else spells = null;
    } else spells = null;
    var best = split(list);
    list.forEach(function (el, i) { el.style.gridColumn = i && best.m >> (i - 1) & 1 ? '2' : '1'; });
    if (spells) { spells.style.gridColumn = '1 / -1'; spells.style.order = '1'; }
    chosen = true;
  }
  function layout() {
    var want = pack.clientWidth >= 640;
    if (want !== on) {
      on = want; pack.classList.toggle('packed', on);
      cards.forEach(function (el) { el.classList.toggle('sheet-pk', on); });
    }
    if (!on) { cards.forEach(function (el) { el.style.gridColumn = el.style.gridRowEnd = el.style.order = ''; }); chosen = false; return; }
    if (!chosen) choose();
    cards.forEach(span);
  }
  layout();
  var ro = new ResizeObserver(function () { layout(); });
  ro.observe(pack); cards.forEach(function (el) { ro.observe(el); });
  // шрифты догрузились — высоты стали другими: выбрать колонки заново, пока лист ещё не начали читать
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(function () { if (window.scrollY < 200) { chosen = false; layout(); } });
})();
