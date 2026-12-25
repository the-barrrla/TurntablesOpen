/* Беда на карте мира (turntables/woes.py): области войны, чумы, голода, мятежа и потопа поверх карты.
   У Мастера режим «Беда»: область обводят одним движением, дальше окно «Что случилось»; нажатие на подпись открывает его снова.
   Игрокам приходит data.woes_all — только открытые. Берёт window.CampMap, отвечает window.CMWoes.mode — его зовёт campmap.js. */
(function () {
  'use strict';
  var M = window.CampMap; if (!M || !document.querySelector('.woe-defs')) return;
  var NS = 'http://www.w3.org/2000/svg', W = M.W, H = M.H, esc = M.esc, ic = M.ic, stage = M.wrap.querySelector('.cm-stage');
  var dlg = document.getElementById('woe-dlg'), card = M.wrap.querySelector('[data-woe-card]'), drawn = '', line = null, cur = null, redo = null, fingers = {};
  var svg = document.createElementNS(NS, 'svg'), tags = document.createElement('div');
  svg.setAttribute('class', 'cm-svg woe-svg'); svg.setAttribute('viewBox', '0 0 ' + W + ' ' + H); svg.setAttribute('aria-hidden', 'true');
  tags.className = 'woe-tags'; M.world.insertBefore(svg, M.world.querySelector('.cm-trail').ownerSVGElement); M.world.insertBefore(tags, M.pins);

  function list() { var d = M.data(); return (M.admin ? d.woes : d.woes_all) || []; }
  function path(p, open) { return 'M' + p.map(function (q) { return (q[0] * W).toFixed(1) + ' ' + (q[1] * H).toFixed(1); }).join('L') + (open ? '' : 'Z'); }
  function wide(p) { var x = p.map(function (q) { return q[0]; }); return ((Math.max.apply(0, x) - Math.min.apply(0, x)) * 100).toFixed(1); }      // ширина области, % карты
  function draw() {
    var L = list(), key = JSON.stringify(L);
    if (key !== drawn) {
      drawn = key;
      svg.innerHTML = L.map(function (w) { var d = path(w.p); return '<g class="woe-' + w.k + (M.admin && !w.show ? ' quiet' : '') + '"><path class="woe-f" d="' + d + '"/><path class="woe-h" fill="url(#woe-' + w.k + ')" d="' + d + '"/></g>'; }).join('') + '<path class="woe-draw" d=""/>';
      tags.innerHTML = L.map(function (w) {
        var tag = M.admin ? 'button' : 'span';
        return '<' + tag + (M.admin ? ' type="button" data-woe="' + w.id + '"' : '') + ' class="woe-t woe-' + w.k + (M.admin && !w.show ? ' quiet' : '') + '" style="left:' + w.x * 100 + '%;top:' + w.y * 100 + '%;--w:' + wide(w.p) + '" aria-label="' + esc(w.t + (w.n ? ': ' + w.n : '')) + '">' + ic(M.admin && !w.show ? 'u-eye-off' : w.ic) + '<b>' + esc(w.t) + '</b>' + (w.n ? '<small>' + esc(w.n) + '</small>' : '') + '</' + tag + '>';
      }).join('');
      if (card) {
        card.hidden = !L.length; card.querySelector('.sec-n').textContent = L.length || '';
        card.querySelector('ul').innerHTML = L.map(function (w) {
          return '<li><button type="button" class="ml-go" data-woe="' + w.id + '"><span class="woe-row">' + ic(w.ic) + ' ' + esc(w.t + (w.n ? ': ' + w.n : '')) + '</span></button>' +
            '<button type="button" class="icon-btn" data-woe-eye="' + w.id + '" aria-pressed="' + !!w.show + '" aria-label="' + esc(w.t) + ': видно игрокам">' + ic(w.show ? 'u-eye' : 'u-eye-off') + '</button></li>';
        }).join('');
      }
    }
    svg.lastChild.setAttribute('d', line && line.length > 1 ? path(line, 1) : '');
  }
  M.draws.push(draw); draw();
  if (!M.admin || !dlg) return;

  /* ---------- Мастер: обвести и описать ---------- */
  var form = dlg.querySelector('form'), url = form.dataset.url;
  function on() { return M.mode() === 'woe'; }
  function one(id) { return list().filter(function (w) { return w.id === +id; })[0]; }
  function at(e) { var r = M.world.getBoundingClientRect(); return [Math.max(0, Math.min(1, (e.clientX - r.left) / r.width)), Math.max(0, Math.min(1, (e.clientY - r.top) / r.height))]; }
  function open(w) {
    cur = w; form.reset(); document.getElementById('woe-dlg-t').textContent = w ? w.t + (w.n ? ': ' + w.n : '') : 'Что случилось';
    dlg.querySelectorAll('[data-woe-del], [data-woe-re]').forEach(function (b) { b.hidden = !w; });
    if (w) { form.k.value = w.k; form.n.value = w.n; form.show.checked = !!w.show; }
    dlg.showModal();
  }
  M.grabs.push(on);                                       // один палец обводит, двумя карту двигают
  stage.addEventListener('pointerdown', function (e) {
    if (e.target.closest('.cm-tools, .cm-zoom, .cm-hint, .cm-pop')) return;
    fingers[e.pointerId] = 1;
    if (Object.keys(fingers).length > 1) { line = null; draw(); return; }
    if (on() && !e.button) line = [at(e)];
  });
  stage.addEventListener('pointermove', function (e) {
    if (!line || dlg.open) return;                        // обведено, открыто окно: контур ждёт, пока его опишут
    var p = at(e), q = line[line.length - 1];
    if (Math.hypot((p[0] - q[0]) * W, (p[1] - q[1]) * H) * M.pz.z < 5) return;
    if (line.length > 180) line = line.filter(function (_, i) { return !(i % 2); });
    line.push(p); draw();
  });
  function up(e) {
    delete fingers[e.pointerId];
    if (!line || dlg.open) return;
    if (e.type === 'pointercancel' || line.length < 6) { line = null; draw(); return; }
    var pts = JSON.stringify(line.map(function (q) { return [+q[0].toFixed(4), +q[1].toFixed(4)]; }));
    if (redo) { var id = redo; M.post(url, {act: 'shape', id: id, pts: pts}).then(function () { line = null; M.setMode('view'); draw(); }); return; }
    form.dataset.pts = pts; open(null);
  }
  window.addEventListener('pointerup', up); window.addEventListener('pointercancel', up);
  form.addEventListener('submit', function (e) {
    e.preventDefault();
    var w = cur, f = {act: w ? 'edit' : 'add', k: form.k.value, n: form.n.value, show: form.show.checked ? 1 : 0};
    if (w) f.id = w.id; else f.pts = form.dataset.pts;
    M.post(url, f).then(function (j) { if (j) { line = null; dlg.close(); if (on()) M.setMode('view'); draw(); } });
  });
  dlg.addEventListener('close', function () { line = null; draw(); });
  dlg.querySelector('[data-woe-del]').addEventListener('click', function () {
    var w = cur; window.sure('Убрать с карты: ' + (w.t + (w.n ? ': ' + w.n : '')) + '?').then(function (yes) { if (yes) M.post(url, {act: 'drop', id: w.id}).then(function () { dlg.close(); }); });
  });
  dlg.querySelector('[data-woe-re]').addEventListener('click', function () { var id = cur.id; dlg.close(); M.setMode('woe'); redo = id; });
  M.wrap.addEventListener('click', function (e) {
    var b = e.target.closest('[data-woe]'), v = e.target.closest('[data-woe-eye]'), w = one(b ? b.dataset.woe : v ? v.dataset.woeEye : 0);
    if (!w) return;
    if (v) M.post(url, {act: 'show', id: w.id, show: w.show ? 0 : 1});
    else { if (!b.classList.contains('woe-t')) M.fly(w.x, w.y); open(w); }
  });
  window.CMWoes = {mode: function () { redo = line = null; stage.classList.toggle('woeing', on()); draw(); }};
})();
