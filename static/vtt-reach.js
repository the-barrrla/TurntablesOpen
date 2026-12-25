/* Поле: клетки, куда фишка дойдёт за этот ход (вызывается из static/vtt.js как VTTReach(api)). Считает сервер (turntables/vtt_reach.py) —
   так же, как сам ход. Игроку — весь его ход тонким обводом, под пальцем и с открытой карточкой ярче и с пунктиром «докуда с Рывком»;
   Мастеру — у выбранной фишки, чей ход; телевизору — только лежащему на столе, под миниатюрой того, кто ходит. */
window.VTTReach = function (api) {
  'use strict';
  var G = window.VTTGeom, S = api.S, NS = 'http://www.w3.org/2000/svg', GM = api.mode === 'gm', TV = api.mode === 'tv', U = api.urls;
  if (!U.reach || (api.root.dataset.as === 'tv' && !TV)) return;
  var layer = document.createElementNS(NS, 'svg'); layer.setAttribute('class', 'vtt-reach' + (TV ? ' table' : '')); layer.setAttribute('aria-hidden', 'true');
  var under = api.stage.querySelector('.vtt-auras') || api.stage.querySelector('.vtt-tokens'); under.parentNode.insertBefore(layer, under);
  var data = null, asked = '', shown = '', moving = null;

  function acts(t) { return !!(t && t.mv && t.mv.fight && t.mv.turn && !(t.live && (t.live.dead || t.live.down))); }
  function lead(t) { return t && api.lead ? api.lead(t) : t; }
  function eyed() {                    // на кого смотрят: под пальцем, выбранная, с открытой карточкой
    var ids = moving != null ? [moving] : api.selected ? api.selected() : [];
    if (!ids.length && api.cardToken && api.cardToken()) ids = [api.cardToken().id];
    return ids.length === 1 ? lead(S.tokens[ids[0]]) : null;
  }
  function who() {                     // чьи клетки: {t: номер фишки, strong} или null
    if (!S.combat || (S.field.rules || {}).reach === false || api.grid().type === 'none') return null;
    if (TV) return api.tableOn && api.tableOn() ? {t: '', strong: true} : null;
    var t = eyed();
    if (GM) return acts(t) ? {t: t.id, strong: true} : null;
    if (acts(t) && (t.mine || t.own || t.rider && (S.tokens[t.rider] || {}).mine)) return {t: t.id, strong: true};
    var mine = Object.keys(S.tokens).map(function (i) { return S.tokens[i]; }).filter(function (x) { return (x.mine || x.own) && !x.foe && acts(lead(x)); });
    mine.sort(function (a, b) { return (b.mine ? 1 : 0) - (a.mine ? 1 : 0); });
    return mine.length ? {t: lead(mine[0]).id, strong: false} : null;
  }

  function hexPoly(g, c) {
    var p = G.cellCenter(g, c), s = g.px / Math.sqrt(3), out = [];
    for (var i = 0; i < 6; i++) { var a = Math.PI / 180 * (60 * i + (g.type === 'hex_pointy' ? 30 : 0)); out.push((p[0] + s * Math.cos(a)).toFixed(1) + ' ' + (p[1] + s * Math.sin(a)).toFixed(1)); }
    return out;
  }
  function fill(g, cells) {
    var h = g.py || g.px;
    return cells.map(G.isHex(g) ? function (c) { return 'M' + hexPoly(g, c).join('L') + 'z'; } :
      function (c) { return 'M' + (g.ox + c[0] * g.px) + ' ' + (g.oy + c[1] * h) + 'h' + g.px + 'v' + h + 'h' + (-g.px) + 'z'; }).join('');
  }
  function edges(g, cells) {
    if (!G.isHex(g)) return G.edges(g, cells);
    var seen = {};                     // сторона, общая для двух клеток, встречается дважды — она внутри
    cells.forEach(function (c) { var p = hexPoly(g, c); p.forEach(function (a, i) { var b = p[(i + 1) % 6], k = a < b ? a + '|' + b : b + '|' + a; seen[k] = (seen[k] || 0) + 1; }); });
    return Object.keys(seen).filter(function (k) { return seen[k] === 1; }).map(function (k) { return 'M' + k.replace('|', 'L'); }).join('');
  }
  function path(cls, d) { var el = document.createElementNS(NS, 'path'); el.setAttribute('class', cls); el.setAttribute('d', d); layer.appendChild(el); }

  function draw(w) {
    var g = api.grid(), on = w && data && data.id && (TV || data.id === w.t), key = on ? JSON.stringify([data, g, w.strong]) : '';
    if (key === shown) return; shown = key;
    layer.textContent = ''; if (!on) return;
    layer.setAttribute('viewBox', '0 0 ' + S.field.w + ' ' + S.field.h); layer.classList.toggle('on', !!w.strong);
    if (data.near.length) { path('re-in', fill(g, data.near)); path('re-back', edges(g, data.near)); path('re-out', edges(g, data.near)); }
    if (w.strong && !TV && data.far.length) path('re-dash', edges(g, data.near.concat(data.far)));
  }
  function update() {
    var w = who(), k = w ? [w.t, S.rev, S.lv, S.fg, (S.tv || {}).seq].join('|') : '';
    draw(w);
    if (!w || k === asked) return;
    asked = k;
    fetch(U.reach + (TV ? '?as=tv' : '?t=' + w.t), {credentials: 'same-origin', cache: 'no-store'}).then(function (r) { return r.ok ? r.json() : null; }).then(function (j) {
      if (!j || k !== asked) return;
      data = j; draw(who());
    }).catch(function () { asked = ''; });          // нет связи — спросим со следующим изменением
  }
  api.on('carry', function (id, on) { moving = on ? id : null; update(); });
  ['state', 'field', 'select', 'card', 'combat', 'tv'].forEach(function (ev) { api.on(ev, update); });
  update();
};
