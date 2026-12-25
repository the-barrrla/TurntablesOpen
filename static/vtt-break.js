/* Поле: прочность дверей и других преград (вызывается из static/vtt.js как VTTBreak(api), после стен).
   Всем — трещины поверх задетой преграды; тому, чья фишка рядом, — кнопка «Ударить»: она открывает окно «Действие»,
   а если у героя есть дело для инструмента, рядом с ней гаечный ключ (окно — static/tool-uses.js, раздел 5).
   Чисел здесь нет, если Мастер их не открыл. Сервер — turntables/breakables.py. */
window.VTTBreak = function (api) {
  'use strict';
  var G = window.VTTGeom, S = api.S, root = api.root, GM = api.mode === 'gm', VIEW = api.mode === 'tv' || root.dataset.as === 'tv';
  var BASE = '/map/' + root.dataset.mid + '/tough';
  var box = document.createElement('div'); box.className = 'vtt-bkb'; api.over.insertBefore(box, api.over.firstChild);
  var was = '';
  function pub(w) { return (S.brks || []).filter(function (b) { return b.id === w; })[0] || null; }
  function hitter() {                 // чья фишка бьёт: своя у игрока, единственная выделенная у Мастера
    if (VIEW) return null;
    if (!GM) return api.mine ? api.mine() : null;
    var s = api.selected(); return s.length === 1 ? S.tokens[s[0]] : null;
  }
  function dist(x, y, s) { var dx = s[2] - s[0], dy = s[3] - s[1], k = Math.max(0, Math.min(1, ((x - s[0]) * dx + (y - s[1]) * dy) / (dx * dx + dy * dy || 1))); return Math.hypot(x - s[0] - k * dx, y - s[1] - k * dy); }
  function near(t, s) { var px = api.grid().px; return dist(t.x, t.y, s) <= px * ((G.SIZES[t.size] || 1) / 2 + 1.2); }
  function crack(b) {                 // ломаная вдоль преграды и короткие ответвления; у почти сломанной их больше
    var s = b.s, px = api.grid().px, dx = s[2] - s[0], dy = s[3] - s[1], L = Math.hypot(dx, dy) || 1, ux = dx / L, uy = dy / L, seed = b.id * 7 + 3, d = '';
    function r() { seed = (seed * 16807) % 2147483647; return seed / 2147483647 - .5; }
    function p(t, off) { return (s[0] + ux * t - uy * off).toFixed(1) + ' ' + (s[1] + uy * t + ux * off).toFixed(1); }
    var n = Math.max(3, Math.round(L / px * 4)), deep = b.stage > 1 ? .2 : .11, i, t, off = 0;
    for (i = 0; i <= n; i++) {
      t = L * (.08 + .84 * i / n); off = (i % 2 ? 1 : -1) * px * deep * (.6 + Math.abs(r()));
      d += (i ? 'L' : 'M') + p(t, off);
      if (i % (b.stage > 1 ? 1 : 2) === 0 && i && i < n) d += 'L' + p(t + r() * px * .3, off * 2.6) + 'M' + p(t, off);
    }
    return '<path class="under" d="' + d + '"/><path class="s' + b.stage + '" d="' + d + '"/>';
  }
  function draw() {
    var list = S.brks || [], who = hitter(), px = api.grid().px;
    var acts = who ? list.filter(function (b) { return (!b.broken || b.tools) && near(who, b.s); }) : [];
    var key = JSON.stringify([list, acts.map(function (b) { return b.id; }), px, S.field.w, S.field.h]);
    if (key === was) return; was = key;
    box.innerHTML = '<svg viewBox="0 0 ' + S.field.w + ' ' + S.field.h + '" aria-hidden="true">' + list.filter(function (b) { return b.stage === 1 || b.stage === 2; }).map(crack).join('') + '</svg>' +
      list.filter(function (b) { return !VIEW && (b.stage === 1 || b.stage === 2) && root.querySelector('[data-door="' + b.id + '"]'); }).map(function (b) { return '<i class="s' + b.stage + '" style="left:' + (b.s[0] + b.s[2]) / 2 + 'px;top:' + (b.s[1] + b.s[3]) / 2 + 'px"></i>'; }).join('') +
      acts.map(function (b) {
        var s = b.s, x = (s[0] + s[2]) / 2, y = (s[1] + s[3]) / 2, L = Math.hypot(s[2] - s[0], s[3] - s[1]) || 1, nx = -(s[3] - s[1]) / L, ny = (s[2] - s[0]) / L;
        if ((who.x - x) * nx + (who.y - y) * ny > 0) { nx = -nx; ny = -ny; }          // за преградой, чтобы не закрыть фишку
        var at = ' style="left:' + x.toFixed(1) + 'px;top:' + y.toFixed(1) + 'px;--nx:' + nx.toFixed(3) + ';--ny:' + ny.toFixed(3) + '" ', name = api.esc(b.name);
        return (b.broken ? '' : '<button type="button" data-bkb-strike="' + b.id + '"' + at + 'aria-label="Ударить: ' + name + (b.weak ? ', слабое место, урон ×2' : '') + '" data-tip="Ударить|' + name + ': ' + api.esc(b.word) + (b.weak ? '. Слабое место: урон атаки ×2' : '') + '">' + api.ic('u-smash') + (b.weak ? '<b aria-hidden="true">×2</b>' : '') + '</button>') +
          (b.tools ? '<button type="button" class="tool' + (b.broken ? ' solo' : '') + '" data-bkt-open="' + api.esc(b.tools) + '"' + at + 'aria-label="Инструмент: ' + name + '" data-tip="Инструмент|' + name + '">' + api.ic('u-wrench') + '</button>' : '');
      }).join('');
  }
  ['state', 'field', 'select'].forEach(function (ev) { api.on(ev, draw); });
  if (!VIEW) setInterval(function () { if (!document.hidden) draw(); }, 600);          // выделение и ход фишки своего события не имеют
  draw();

  root.addEventListener('click', function (e) {
    var b = e.target.closest('[data-bkb-strike]'), who = b && hitter(); if (!who || b.disabled) return;
    e.stopPropagation(); b.disabled = true;
    fetch(BASE + '/' + b.dataset.bkbStrike + '/strike?actor=' + encodeURIComponent(GM && who.key || ''), {credentials: 'same-origin'})
      .then(function (r) { return r.json(); }).catch(function () { return {error: 'Нет связи. Попробуйте ещё раз.'}; })
      .then(function (j) { if (j.ok) location.href = j.url; else { b.disabled = false; api.toast('error', j.error || 'Не получилось.'); } });
  });

  /* ---------- Мастер: «Прочность» на карточке преграды ---------- */
  if (!GM || VIEW) return;
  var KIND = {door: 'Дверь', secret: 'Тайная дверь', window: 'Окно', grate: 'Решётка', wall: 'Стена', low: 'Низкая преграда'};
  api.toughBtn = function (w) {
    if (!KIND[w.k] || !window.BkbDialog) return '';
    var b = pub(w.id), t = w.t || {};
    return '<button type="button" class="btn btn-small" data-bkb-wall-open="' + w.id + '">' + api.ic('u-smash') + ' Прочность' + (b ? ': ' + api.esc(b.word) : '') + (w.hpm && t.thr ? ', порог ' + t.thr : '') + (b && b.weak ? ', слабое место ×2' : '') + (b && b.braced ? ', ' + b.braced : '') + (t.magic ? ', магия' : '') + '</button>' +
      (b && b.tools ? '<button type="button" class="btn btn-small" data-bkt-open="' + api.esc(b.tools) + '">' + api.ic('u-wrench') + ' Инструмент героя</button>' : '');
  };
  root.addEventListener('click', function (e) {
    var b = e.target.closest('[data-bkb-wall-open]'); if (!b) return;
    var w = (S.walls || []).filter(function (x) { return x.id === +b.dataset.bkbWallOpen; })[0]; if (!w) return;
    window.BkbDialog.wall(w, KIND[w.k], function (fd) {
      var data = {}; fd.forEach(function (v, k) { data[k] = k in data ? [].concat(data[k], v) : v; });
      return api.post(BASE, data).then(function (j) { if (j && j.ok && api.redrawSub) api.redrawSub(); return j; });
    });
  });
};
