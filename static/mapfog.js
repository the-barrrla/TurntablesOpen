/* Туман на карте мира у Мастера (templates/campaign_map.html, turntables/map_fog.py): что видят игроки, кисть «Открыть» и
   «Закрыть», сколько видно вокруг пути. Картинку под туманом сервер отдаёт игрокам готовой; здесь поверх полной карты лежит
   та же вуаль (data.fog.veil), мазок виден сразу, а точный край приходит с ответом сервера. Работает поверх window.CampMap. */
(function () {
  'use strict';
  var CM = window.CampMap; if (!CM || !CM.admin) return;
  var wrap = CM.wrap, stage = wrap.querySelector('.cm-stage'), url = JSON.parse(wrap.dataset.urls).fog;
  var bar = wrap.querySelector('[data-cf-bar]'), card = wrap.querySelector('[data-cf-card]'), size = bar.querySelector('[data-cf-size]');
  var cv = document.createElement('canvas'), ring = document.createElement('span'), sig = '', op = 'open', act = null, wait = 0, chain = Promise.resolve(), fingers = {};
  cv.className = 'cm-fog'; cv.width = 800; cv.height = Math.round(800 * CM.H / CM.W); cv.hidden = true;
  CM.world.insertBefore(cv, CM.world.querySelector('.cm-svg'));
  ring.className = 'cm-fog-ring'; ring.hidden = true; stage.appendChild(ring);
  var c = cv.getContext('2d');
  function on() { return CM.mode() === 'fog'; }
  function fog() { return CM.data().fog; }
  function rad() { return +size.value / 1000; }                          // радиус кисти, доля ширины карты

  function send(f) {                                                     // мазки уходят по одному, по порядку
    wait++;
    chain = chain.then(function () { return CM.post(url, f); }).catch(function () { if (window.Toast) Toast.error('Нет связи с сайтом. Последнее действие не сохранилось.'); }).then(function () { wait--; draw(true); });
    return chain;
  }
  function veil(force) {
    var f = fog(); if (!on() || (!force && f.sig === sig) || act || wait) return;
    var im = new Image(), s = f.sig;
    im.onload = function () {
      if (act || wait || s !== fog().sig) return;
      sig = s; c.globalCompositeOperation = 'source-over'; c.clearRect(0, 0, cv.width, cv.height); c.drawImage(im, 0, 0, cv.width, cv.height);
    };
    im.src = f.veil;
  }
  function draw(force) {
    var f = fog(), all = f.mode === 'open';
    card.querySelectorAll('[data-cf-mode]').forEach(function (b) { b.setAttribute('aria-pressed', String(b.dataset.cfMode === f.mode)); });
    var near = card.querySelector('[data-cf-near]'); near.closest('label').hidden = all;
    [].forEach.call(near.options, function (o) {
      var mi = CM.data().mpp ? Math.round(+o.value * CM.W * CM.data().mpp) : 0;
      o.textContent = o.dataset.t + (mi ? ', ' + mi + ' ' + plural(mi) : '');
    });
    near.value = String(f.near);
    bar.hidden = !on() || all; cv.hidden = !on() || all; stage.classList.toggle('fogging', on() && !all);
    bar.querySelector('[data-cf-reset]').disabled = !f.undo;
    if (on()) CM.hint(all ? 'Сейчас игрокам видна вся карта. <button type="button" class="linkbtn" data-cf-walk>Оставить только пройденное</button>' : (op === 'open' ? 'Ведите по карте, чтобы открыть её игрокам.' : 'Ведите по карте, чтобы закрыть её от игроков.') + (matchMedia('(pointer: coarse)').matches ? ' Двумя пальцами карта сдвигается.' : ' Правой кнопкой карта сдвигается.'));
    if (!on()) ring.hidden = true;
    veil(force);
  }
  function plural(n) { var k = n % 10, h = n % 100; return h > 10 && h < 20 ? 'миль' : k === 1 ? 'миля' : k > 1 && k < 5 ? 'мили' : 'миль'; }

  /* ---------- кисть ---------- */
  function at(e) { var r = CM.world.getBoundingClientRect(); return [(e.clientX - r.left) / r.width, (e.clientY - r.top) / r.height]; }
  function dab(a, b) {
    var W = cv.width, H = cv.height;
    c.globalCompositeOperation = op === 'open' ? 'destination-out' : 'source-over';
    c.strokeStyle = '#000'; c.lineCap = c.lineJoin = 'round'; c.lineWidth = rad() * 2 * W;
    c.beginPath(); c.moveTo(a[0] * W, a[1] * H); c.lineTo(b[0] * W + .01, b[1] * H); c.stroke();
  }
  function circle(e) {
    var r = stage.getBoundingClientRect(), d = rad() * 2 * CM.world.getBoundingClientRect().width;
    ring.hidden = false; ring.style.width = ring.style.height = d + 'px';
    ring.style.left = (e ? e.clientX - r.left : r.width / 2) + 'px'; ring.style.top = (e ? e.clientY - r.top : r.height / 2) + 'px';
  }
  function busy() { return on() && fog().mode !== 'open'; }
  stage.addEventListener('pointerdown', function (e) {
    if (e.target.closest('.cm-tools, .cm-zoom, .cm-hint, .cm-pop')) return;
    fingers[e.pointerId] = 1;
    if (Object.keys(fingers).length > 1) { if (act) { act = null; sig = ''; veil(true); } return; }      // лёг второй палец: это сдвиг, а не мазок
    if (!busy() || e.button) return;
    act = [at(e)]; dab(act[0], act[0]); circle(e);
  });
  stage.addEventListener('pointermove', function (e) {
    if (!busy()) return;
    if (e.pointerType === 'mouse' || act) { if (e.target.closest && e.target.closest('.cm-tools, .cm-zoom') && !act) ring.hidden = true; else circle(e); }
    if (!act) return;
    var p = at(e), q = act[act.length - 1];
    if (Math.hypot(p[0] - q[0], (p[1] - q[1]) * CM.H / CM.W) < rad() / 5) return;
    dab(q, p); act.push(p);
  });
  function up(e) {
    delete fingers[e.pointerId];
    if (e.pointerType !== 'mouse') ring.hidden = true;
    if (!act) return;
    var pts = act; act = null;
    if (e.type === 'pointercancel') { sig = ''; veil(true); return; }
    send({act: op, r: rad(), pts: JSON.stringify(pts.map(function (q) { return [+q[0].toFixed(4), +q[1].toFixed(4)]; }))});
  }
  window.addEventListener('pointerup', up); window.addEventListener('pointercancel', up);
  stage.addEventListener('pointerleave', function () { if (!act) ring.hidden = true; });

  /* ---------- кнопки ---------- */
  bar.addEventListener('click', function (e) {
    var b = e.target.closest('[data-cf-op]');
    if (b) { op = b.dataset.cfOp; bar.querySelectorAll('[data-cf-op]').forEach(function (x) { x.setAttribute('aria-pressed', String(x === b)); }); draw(); }
    else if (e.target.closest('[data-cf-reset]')) send({act: 'reset'});
  });
  size.addEventListener('input', function () { circle(); });
  size.addEventListener('change', function () { ring.hidden = true; });
  card.addEventListener('click', function (e) { var b = e.target.closest('[data-cf-mode]'); if (b && b.dataset.cfMode !== fog().mode) send({act: 'mode', mode: b.dataset.cfMode}); });
  card.querySelector('[data-cf-near]').addEventListener('change', function (e) { send({act: 'near', near: e.target.value}); });
  stage.addEventListener('click', function (e) { if (e.target.closest('[data-cf-walk]')) send({act: 'mode', mode: 'walk'}); });

  CM.grabs.push(busy);
  window.CMFog = {draw: draw, undo: function () { if (fog().undo) send({act: 'undo'}); else if (window.Toast) Toast.info('Отменять нечего.'); }};
  draw(true);
})();
