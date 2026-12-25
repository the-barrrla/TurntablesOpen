/* Поле: ауры вокруг героев (вызывается из static/vtt.js как VTTAura(api)). Какие ауры сейчас действуют, решает сервер
   (turntables/auras.py → field): без сознания, без нужного облика или ярости круга нет. Здесь — клетки, до которых аура
   достаёт, тем же счётом расстояния, каким сайт прибавляет её к спасброскам. Обычно виден тонкий обвод; ведут или
   выбирают хозяина ауры либо союзника внутри неё — круг светлеет и подписан. */
window.VTTAura = function (api) {
  'use strict';
  var G = window.VTTGeom, S = api.S, NS = 'http://www.w3.org/2000/svg', esc = api.esc, moving = {};
  var layer = document.createElementNS(NS, 'svg'); layer.setAttribute('class', 'vtt-auras'); layer.setAttribute('aria-hidden', 'true');
  var under = api.stage.querySelector('.vtt-aoe') || api.stage.querySelector('.vtt-tokens'); under.parentNode.insertBefore(layer, under);
  var names = document.createElement('div'); names.className = 'vtt-auranames'; names.setAttribute('aria-hidden', 'true'); api.over.appendChild(names);

  function grid() { return api.grid(); }
  function diag() { return (S.field.rules || {}).diag || '555'; }
  function space(t) { var p = api.spot(t.id); return G.spaceCells(grid(), p[0], p[1], t.size); }
  function inside(o, t, ft) {
    var g = grid(), a = api.spot(o.id), b = api.spot(t.id);
    if (g.type === 'none') return Math.hypot(a[0] - b[0], a[1] - b[1]) <= ((o.cells || 1) + (t.cells || 1)) * g.px / 2 + ft / (g.ft || 5) * g.px;
    return G.feet(g, G.gap(g, space(o), space(t), diag(), G.rise(g, o.elev, o.size, t.elev, t.size))) <= ft;
  }
  function eyed() {                    // на кого сейчас смотрят: фишки под пальцем, иначе выбранная, иначе та, чья карточка открыта
    var ids = Object.keys(moving);
    if (!ids.length) ids = api.selected ? api.selected() : [];
    if (!ids.length && api.cardToken && api.cardToken()) ids = [api.cardToken().id];
    return ids.map(function (i) { return S.tokens[i]; }).filter(Boolean);
  }
  function lit(o, ft, who) { return who.some(function (t) { return t.id === o.id || t.side === 'ally' && inside(o, t, ft); }); }

  function title(n) {                  // «Ауры защиты, храбрости» вместо трёх одинаковых слов подряд
    return n.length > 1 && n.every(function (x) { return x.indexOf('Аура ') === 0; }) ? 'Ауры ' + n.map(function (x) { return x.slice(5); }).join(', ') : n.join(' · ');
  }

  function draw() {
    var g = grid(), who = eyed(), fr = document.createDocumentFragment(), html = '';
    layer.setAttribute('viewBox', '0 0 ' + S.field.w + ' ' + S.field.h);
    Object.keys(S.tokens).forEach(function (id) {
      var t = S.tokens[id]; if (!t.auras || !t.auras.length || (t.live && t.live.dead)) return;
      var p = api.spot(id);
      t.auras.forEach(function (a) {
        var on = lit(t, a.ft, who), box, el, f = null;
        if (g.type === 'square') {
          var cells = G.auraCells(g, space(t), a.ft, diag()), h = g.py || g.px;
          el = document.createElementNS(NS, 'path'); el.setAttribute('d', G.edges(g, cells));
          if (on) {
            f = document.createElementNS(NS, 'path'); f.setAttribute('class', 'au-in');
            f.setAttribute('d', cells.map(function (c) { return 'M' + (g.ox + c[0] * g.px) + ' ' + (g.oy + c[1] * h) + 'h' + g.px + 'v' + h + 'h' + (-g.px) + 'z'; }).join(''));
          }
          box = g.oy + Math.min.apply(null, cells.map(function (c) { return c[1]; })) * h;
        } else {
          var r = (t.cells || 1) * g.px / 2 + a.ft / (g.ft || 5) * g.px;
          el = document.createElementNS(NS, 'circle'); el.setAttribute('cx', p[0]); el.setAttribute('cy', p[1]); el.setAttribute('r', r);
          box = p[1] - r;
        }
        el.setAttribute('class', 'au-out');
        var w = document.createElementNS(NS, 'g'); w.setAttribute('class', 'au' + (on ? ' on' : '')); w.dataset.id = id;
        if (f) w.appendChild(f);
        w.appendChild(el); fr.appendChild(w);
        if (on) html += '<span class="au-name" data-id="' + id + '" style="left:' + p[0] + 'px;top:' + box + 'px">' + esc(title(a.n)) + ' · ' + a.ft + ' фт.</span>';
      });
    });
    layer.textContent = ''; layer.appendChild(fr); names.innerHTML = html;
  }

  var last = '', due = 0;
  function key() {                     // перерисовываем, только если что-то действительно сместилось
    return JSON.stringify([grid(), eyed().map(function (t) { return [t.id, t.elev].concat(space(t)); }), Object.keys(S.tokens).filter(function (i) { return S.tokens[i].auras; }).map(function (i) {
      var t = S.tokens[i]; return [i, api.spot(i), t.elev, t.size, t.auras, !!(t.live && t.live.dead)]; })]);
  }
  function soon() {
    if (due) return;
    due = requestAnimationFrame(function () { due = 0; var k = key(); if (k !== last) { last = k; draw(); } });
  }
  api.on('carry', function (id, on) { if (on) moving[id] = 1; else delete moving[id]; soon(); });
  ['state', 'field', 'select', 'card'].forEach(function (ev) { api.on(ev, soon); });
  api.on('walk', function (id, w) {
    var k = key(); if (k !== last) { last = k; draw(); }
    [layer, names].forEach(function (box, i) {
      box.querySelectorAll('[data-id="' + id + '"]').forEach(function (el) {
        el.animate(w.steps.map(function (s) { var v = s.dx + 'px, ' + s.dy + 'px'; return i ? {translate: v.replace(',', ''), offset: s.at} : {transform: 'translate(' + v + ')', offset: s.at}; }), {duration: w.dur, easing: 'linear'});
      });
    });
  });
  soon();
};
