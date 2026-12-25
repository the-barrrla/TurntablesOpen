/* Владения фракций на карте (turntables/faction_lands.py). Земли — готовая картинка с сервера поверх карты, гербы — метки в общем слое меток.
   У Мастера режим «Владения»: нажатия ставят контур, первая точка или «Замкнуть» его закрывает, дальше окно «чья земля».
   Берёт window.CampMap, отвечает window.CMLands (draw, tap, undo, edit) — их зовёт static/campmap.js. */
(function () {
  'use strict';
  var CM = window.CampMap; if (!CM) return;
  var wrap = CM.wrap, dlg = document.getElementById('fcl-dlg'), bar = wrap.querySelector('[data-fcl-bar]'), esc = CM.esc;
  var full = true, NS = 'http://www.w3.org/2000/svg', img = null, src = '', ring = [], cur = null, redraw = null, svg = null;
  function still() { return matchMedia('(prefers-reduced-motion: reduce)').matches || document.documentElement.classList.contains('fx-reduced'); }
  function lands() { return CM.data().lands || {src: '', list: []}; }
  function on() { return CM.admin && CM.mode() === 'land'; }
  function entire() { return full && !redraw && !!window.CMLife && CMLife.split(); }      // город с районами: нажатие берёт район целиком (static/townmap/life.js)

  /* новая картинка проявляется поверх прежней: сменился хозяин — сменился цвет */
  function layer() {
    var want = lands().src;
    if (want === src) return;
    src = want;
    var old = img, next = null;
    function go() {
      if (want !== src) return;
      img = next;
      if (next) CM.world.querySelector('.cm-svg').before(next);
      if (!old) return;
      if (still() || !old.animate) { old.remove(); return; }
      if (next) next.animate([{opacity: 0}, {opacity: 1}], {duration: 700, easing: 'ease-in-out'});
      old.animate([{opacity: 1}, {opacity: 0}], {duration: 900, easing: 'ease-in-out'}).onfinish = function () { old.remove(); };
    }
    if (!want) { go(); return; }
    next = new Image(); next.className = 'cm-lands'; next.alt = ''; next.draggable = false;
    next.onload = go; next.src = want;
  }
  function pin(l) {
    var el = document.createElement('button'); el.type = 'button'; el.className = 'cm-pin cm-land' + (l.hidden || l.own.quiet ? ' hidden-p' : '') + (l.country ? ' country' : '');
    el.style.left = l.x * 100 + '%'; el.style.top = l.y * 100 + '%';
    el.innerHTML = '<img src="' + esc(l.own.crest) + '" alt="" draggable="false">' + (l.title && !l.country ? '<span class="cm-pin-t">' + esc(l.title) + '</span>' : '');
    el.setAttribute('aria-label', (l.title || (l.country ? 'Страна' : 'Земля')) + ': ' + l.own.name);
    el._p = {id: 'land-' + l.id, land: l, country: l.country, ties: l.ties, x: l.x, y: l.y, title: l.title || l.own.name, kind: 'land', kind_name: l.country ? 'Страна' : 'Владение', icon: 'u-flag', note: '', hidden: l.hidden, own: l.own};
    CM.pins.appendChild(el);
  }
  function draw() { layer(); lands().list.forEach(pin); trace(); }

  /* ---------- Мастер: контур ---------- */
  function trace() {
    if (!CM.admin) return;
    if (!svg) { svg = document.createElementNS(NS, 'svg'); svg.setAttribute('class', 'cm-svg fcl-svg'); svg.setAttribute('viewBox', '0 0 ' + CM.W + ' ' + CM.H); svg.setAttribute('aria-hidden', 'true'); CM.world.querySelector('.cm-pins').before(svg); }
    if (!on()) { ring = []; redraw = null; }
    var p = ring.map(function (q) { return (q[0] * CM.W).toFixed(1) + ',' + (q[1] * CM.H).toFixed(1); }), z = CM.pz.z || 1;
    svg.innerHTML = p.length ? '<polygon points="' + p.join(' ') + '"/><polyline points="' + p.join(' ') + '"/>' + (entire() ? [] : ring).map(function (q, i) {
      return '<circle cx="' + q[0] * CM.W + '" cy="' + q[1] * CM.H + '" r="' + ((i ? 5 : 9) / z).toFixed(2) + '"' + (i ? '' : ' class="a"') + '/>'; }).join('') : '';
    if (bar) { bar.hidden = !on(); bar.querySelector('[data-fcl-close]').disabled = ring.length < 3; bar.querySelector('[data-fcl-close]').hidden = entire(); var sg = bar.querySelector('[data-fcl-how]'); sg.hidden = !!redraw || !window.CMLife || !CMLife.split(); sg.querySelectorAll('button').forEach(function (b) { b.setAttribute('aria-pressed', String((b.dataset.v === 'all') === full)); }); }
    if (on() && entire()) CM.hint('Нажмите на район.'); else if (on()) CM.hint(ring.length ? ring.length < 3 ? 'Ставьте точки по границе.' : 'Нажмите на первую точку, чтобы замкнуть.' : redraw ? 'Обведите землю заново.' : 'Обведите точками район или область.');
  }
  function close() {
    if (ring.length < 3) return;
    var pts = JSON.stringify(ring);
    if (redraw) { var id = redraw; redraw = null; ring = []; CM.post(url(), {action: 'shape', id: id, pts: pts}); return; }
    open(null);
  }
  function whole(q) {                        // район целиком: у него уже есть хозяин — открыть его землю
    if (!q || !q.ring.length) return; if (q.land) { open(q.land); return; }
    if (!on()) CM.setMode('land'); full = true; ring = q.ring; trace(); open(null); dlg.querySelector('form').title.value = q.t;
  }
  function url() { return dlg.querySelector('form').dataset.url; }
  function open(l) {
    var f = dlg.querySelector('form'); cur = l; f.reset();
    dlg.querySelector('h2').textContent = l ? 'Земля: ' + (l.title || l.own.name) : 'Новая земля';
    dlg.querySelectorAll('[data-fcl-del], [data-fcl-re]').forEach(function (b) { b.hidden = !l; });
    if (l) { f.owner.value = l.own.id; f.title.value = l.title; f.hidden.checked = l.hidden; f.owner.dispatchEvent(new Event('change', {bubbles: true})); }
    dlg.showModal();
  }
  if (dlg) {
    dlg.querySelector('form').addEventListener('submit', function (e) {
      e.preventDefault();
      var f = e.target, l = cur;
      CM.post(url(), {action: l ? 'edit' : 'add', id: l ? l.id : null, pts: l ? null : JSON.stringify(ring), owner: f.owner.value, title: f.title.value,
                      hidden: f.hidden.checked ? '1' : null, tell: f.tell.checked ? '1' : null}).then(function (j) {
        if (!j) return;
        ring = []; dlg.close(); trace();
        if (j.note && window.Toast) Toast.info(j.note);
      });
    });
    dlg.querySelector('[data-fcl-re]').addEventListener('click', function () { var l = cur; dlg.close(); CM.setMode('land'); ring = []; redraw = l.id; trace(); });
    dlg.querySelector('[data-fcl-del]').addEventListener('click', function () {
      var l = cur; if (!l) return;
      window.sure('Удалить землю «' + (l.title || l.own.name) + '»?').then(function (yes) { if (yes) CM.post(url(), {action: 'delete', id: l.id}).then(function () { dlg.close(); }); });
    });
  }
  if (dlg) dlg.addEventListener('close', function () { if (entire() && ring.length) { ring = []; trace(); } });
  if (bar) bar.addEventListener('click', function (e) { var b = e.target.closest('[data-v]'); if (b) { full = b.dataset.v === 'all'; ring = []; trace(); } if (e.target.closest('[data-fcl-close]')) close(); });
  CM.moves.push(function () { if (ring.length) trace(); });

  window.CMLands = {
    draw: draw, trace: trace, edit: open,
    whole: whole,
    tap: function (p) {
      if (entire()) { whole(CMLife.quarter(p)); return; }
      var a = ring[0], z = CM.pz.z || 1;
      if (a && ring.length > 2 && Math.hypot((p.x - a[0]) * CM.W, (p.y - a[1]) * CM.H) * z < 24) { close(); return; }
      if (ring.length < 200) ring.push([+p.x.toFixed(4), +p.y.toFixed(4)]);
      trace();
    },
    undo: function () { if (ring.length) ring.pop(); else if (window.Toast) Toast.info('Отменять нечего.'); trace(); }
  };
  draw();
})();
