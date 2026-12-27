/* Масштаб и сдвиг «мира» внутри «сцены»: колесо, перетаскивание, щипок двумя пальцами, клавиши, перелёт к точке.
   Общий код карты кампании (static/campmap.js) и поля (static/vtt.js).

   var pz = PanZoom(stage, world, {
     w, h,            — размер мира в его собственных пикселях (картинка карты)
     maxZ: 4,         — предел приближения
     minF: 1,         — насколько можно отдалить относительно «весь мир на экране» (0.5 — вдвое дальше)
     loose: false,    — true: мир можно увести за край сцены (до половины экрана) — нужно полю, чтобы ставить камеру на крайние клетки;
                        число — какая доля сцены обязана остаться занятой с каждого края (0.1 — почти весь мир за край)
     ignore: '…',     — селектор: нажатия на таких элементах сцену не двигают
     canDrag(e),      — можно ли одним пальцем сдвигать (false — палец занят инструментом; два пальца двигают всегда)
     onApply(pz),     — после каждой смены вида
     onTap(e),        — короткое нажатие без сдвига
     onUser(),        — вид сменил человек (а не программа): колесо, палец, клавиши
     onPast(f, x, y, held) — масштаб уже на пределе, а его тянут дальше: f > 1 — ближе, f < 1 — дальше; held — двумя пальцами
     keys: true       — false: клавиши + − и стрелки не слушать
   });
   pz.z, pz.tx, pz.ty — текущий вид; pz.apply(anim), pz.zoomAt(f, clientX, clientY, anim), pz.fit(anim),
   pz.flyTo(x, y, z) — центр сцены на точку мира; pz.set(z, tx, ty, anim); pz.toWorld(clientX, clientY) → {x, y} в пикселях мира;
   pz.size(w, h) — мир сменил размер; pz.busy() — идёт жест; pz.maxZ() — предел приближения; pz.zoomed — когда масштаб менялся последний раз. */
(function () {
  'use strict';
  function reduced() { return matchMedia('(prefers-reduced-motion: reduce)').matches || document.documentElement.classList.contains('fx-reduced'); }

  window.PanZoom = function (stage, world, o) {
    o = o || {};
    var pz = {z: 1, tx: 0, ty: 0, zoomed: 0}, W = o.w || 1, H = o.h || 1, maxZ = o.maxZ || 4;
    var pts = {}, drag = null, pinch = null, moved = false, btn = 0, eatMenu = 0;
    function skip(e) { var t = e.target; if (t && t.nodeType !== 1) t = t.parentElement; return !!(t && o.ignore && t.closest(o.ignore)); }

    pz.minZ = function () { return Math.min(stage.clientWidth / W, stage.clientHeight / H) * (o.minF || 1); };
    pz.maxZ = function () { return maxZ; };
    function clamp() {
      if (pz.locked) return;            // точный масштаб «ТВ на столе» (static/vtt-table.js): вид задаётся снаружи
      if (pz.free) return;              // карту приподняли над панелью (static/maplabels-edit.js)
      var sw = stage.clientWidth, sh = stage.clientHeight, ww = W * pz.z, wh = H * pz.z;
      if (o.loose) {
        var k = o.loose === true ? 0.5 : o.loose;
        pz.tx = Math.min(sw * (1 - k), Math.max(sw * k - ww, pz.tx));
        pz.ty = Math.min(sh * (1 - k), Math.max(sh * k - wh, pz.ty));
      } else {
        pz.tx = ww <= sw ? (sw - ww) / 2 : Math.min(0, Math.max(sw - ww, pz.tx));
        pz.ty = wh <= sh ? (sh - wh) / 2 : Math.min(0, Math.max(sh - wh, pz.ty));
      }
    }
    pz.apply = function (anim) {
      clamp();
      var ms = typeof anim === 'number' ? anim : 450;
      world.style.transition = anim && !reduced() ? 'transform ' + ms + 'ms cubic-bezier(.2, .8, .3, 1)' : 'none';
      world.style.transform = 'translate(' + pz.tx + 'px,' + pz.ty + 'px) scale(' + pz.z + ')';
      world.style.setProperty('--pz-z', pz.z);
      if (o.onApply) o.onApply(pz);
    };
    pz.zoomAt = function (f, cx, cy, anim) {
      var nz = Math.max(pz.minZ(), Math.min(maxZ, pz.z * f)); if (Math.abs(nz / pz.z - 1) < 1e-9) { if (o.onPast && Math.abs(f - 1) > .001) o.onPast(f, cx, cy, !!pinch); return; }
      pz.zoomed = performance.now();
      var r = stage.getBoundingClientRect(); cx = cx == null ? r.width / 2 : cx - r.left; cy = cy == null ? r.height / 2 : cy - r.top;
      pz.tx = cx - (cx - pz.tx) * nz / pz.z; pz.ty = cy - (cy - pz.ty) * nz / pz.z; pz.z = nz; pz.apply(anim);
    };
    pz.fit = function (anim) {
      pz.z = Math.min(stage.clientWidth / W, stage.clientHeight / H);
      pz.tx = (stage.clientWidth - W * pz.z) / 2; pz.ty = (stage.clientHeight - H * pz.z) / 2; pz.apply(anim);
    };
    pz.flyTo = function (x, y, nz, anim) {
      pz.z = Math.max(pz.minZ(), Math.min(maxZ, nz || Math.max(pz.z, pz.minZ() * 2.2)));
      pz.tx = stage.clientWidth / 2 - x * pz.z; pz.ty = stage.clientHeight / 2 - y * pz.z; pz.apply(anim == null ? true : anim);
    };
    pz.set = function (z, tx, ty, anim) { pz.z = Math.max(pz.minZ(), Math.min(maxZ, z)); pz.tx = tx; pz.ty = ty; pz.apply(anim); };
    pz.toWorld = function (cx, cy) { var r = stage.getBoundingClientRect(); return {x: (cx - r.left - pz.tx) / pz.z, y: (cy - r.top - pz.ty) / pz.z}; };
    pz.center = function () { return {x: (stage.clientWidth / 2 - pz.tx) / pz.z, y: (stage.clientHeight / 2 - pz.ty) / pz.z}; };
    pz.size = function (w, h) { W = w; H = h; };
    pz.busy = function () { return !!(drag && moved) || !!pinch; };
    function user() { if (o.onUser) o.onUser(); }

    stage.addEventListener('wheel', function (e) { e.preventDefault(); pz.zoomAt(e.deltaY < 0 ? 1.18 : 1 / 1.18, e.clientX, e.clientY); user(); }, {passive: false});
    stage.addEventListener('pointerdown', function (e) {
      if (o.ignore && e.target.closest(o.ignore)) return;
      pts[e.pointerId] = {x: e.clientX, y: e.clientY};
      try { stage.setPointerCapture(e.pointerId); } catch (_) {}
      var ids = Object.keys(pts);
      if (ids.length === 1) {
        moved = false; btn = e.pointerType === 'mouse' ? e.button : 0;
        // правая и средняя кнопки мыши тянут вид всегда, даже когда левая занята инструментом; нажатием («тап») они не считаются
        drag = btn > 0 || !o.canDrag || o.canDrag(e) ? {x: e.clientX, y: e.clientY, tx: pz.tx, ty: pz.ty} : null;
      } else if (ids.length === 2) {
        var a = pts[ids[0]], b = pts[ids[1]];
        pinch = {d: Math.hypot(a.x - b.x, a.y - b.y) || 1, z: pz.z, mx: (a.x + b.x) / 2, my: (a.y + b.y) / 2}; drag = null; moved = true;
      }
    });
    stage.addEventListener('pointermove', function (e) {
      if (!pts[e.pointerId]) return;
      pts[e.pointerId] = {x: e.clientX, y: e.clientY};
      var ids = Object.keys(pts);
      if (pinch && ids.length === 2) {
        var a = pts[ids[0]], b = pts[ids[1]], d = Math.hypot(a.x - b.x, a.y - b.y), mx = (a.x + b.x) / 2, my = (a.y + b.y) / 2;
        pz.tx += mx - pinch.mx; pz.ty += my - pinch.my; pinch.mx = mx; pinch.my = my;      // два пальца ещё и сдвигают
        var f = pinch.z * d / pinch.d / pz.z;
        if (Math.abs(f - 1) > .001) pz.zoomAt(f, mx, my); else pz.apply();
        user();
      } else if (drag) {
        var dx = e.clientX - drag.x, dy = e.clientY - drag.y;
        if (Math.abs(dx) + Math.abs(dy) > 5) moved = true;
        if (moved) { pz.tx = drag.tx + dx; pz.ty = drag.ty + dy; pz.apply(); stage.classList.add('dragging'); user(); }
      }
    });
    function up(e) {
      if (!pts[e.pointerId]) return;
      delete pts[e.pointerId];
      if (Object.keys(pts).length < 2) pinch = null;
      stage.classList.remove('dragging');
      if (drag && !moved && btn === 0 && e.type === 'pointerup' && o.onTap) o.onTap(e);
      if (drag && moved && btn === 2) eatMenu = Date.now();     // отпустили правую кнопку, может быть, уже за краем сцены
      drag = null;
    }
    stage.addEventListener('pointerup', up); stage.addEventListener('pointercancel', up);
    // над самой сценой меню браузера не открывается (правой кнопкой её тянут), средняя кнопка не включает автопрокрутку;
    // над кнопками, карточками и ссылками из o.ignore всё как обычно
    stage.addEventListener('contextmenu', function (e) { if (!skip(e)) e.preventDefault(); });
    window.addEventListener('contextmenu', function (e) { if (Date.now() - eatMenu < 600) { e.preventDefault(); eatMenu = 0; } }, true);
    stage.addEventListener('mousedown', function (e) { if (e.button === 1 && !skip(e)) e.preventDefault(); });
    // клавиши сцены — только когда нажали на ней самой: в поле карточки или панели внутри сцены «+», «−», «=» и стрелки — это текст и курсор
    function typing(t) { return !!t && (t.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName)); }
    stage.addEventListener('keydown', function (e) {
      if (o.keys === false || e.ctrlKey || e.metaKey || e.altKey || typing(e.target)) return;
      var step = 60;
      if (e.key === '+' || e.key === '=') pz.zoomAt(1.25, null, null, true);
      else if (e.key === '-') pz.zoomAt(1 / 1.25, null, null, true);
      else if (e.key === 'ArrowLeft') { pz.tx += step; pz.apply(); } else if (e.key === 'ArrowRight') { pz.tx -= step; pz.apply(); }
      else if (e.key === 'ArrowUp') { pz.ty += step; pz.apply(); } else if (e.key === 'ArrowDown') { pz.ty -= step; pz.apply(); }
      else return;
      e.preventDefault(); user();
    });
    window.addEventListener('resize', function () { pz.apply(); });
    return pz;
  };
  window.PanZoom.reduced = reduced;
  /* Подписи меток не ложатся друг на друга: из двух соседних остаётся первая, у второй метки — класс mute.
     Наложение зависит только от масштаба, поэтому пересчёт — после смены масштаба, а не при каждом сдвиге. */
  window.PanZoom.thin = function (world, pin, label, icon, done) {
    var t = 0, z = null;
    function run() {
      t = 0; if (world.getAnimations && world.getAnimations().length) { t = setTimeout(run, 120); return; }
      var all = Array.prototype.slice.call(world.querySelectorAll(pin)).map(function (e) { return {e: e, b: e.querySelector(label), i: e.querySelector(icon)}; }).filter(function (q) { return q.b && q.i; });
      all.forEach(function (q) { q.r = q.b.getBoundingClientRect(); q.c = q.i.getBoundingClientRect(); });
      var kept = [], hit = function (a, b, d) { return a.left < b.right - d && a.right > b.left + d && a.top < b.bottom - d && a.bottom > b.top + d; };
      all.forEach(function (q) { q.off = kept.some(function (k) { return hit(q.r, k.r, 1); }) || all.some(function (k) { return k !== q && hit(q.r, k.c, 4); }); if (!q.off) kept.push(q); });
      all.forEach(function (q) { q.e.classList.toggle('mute', q.off); });
      if (done) done();
    }
    return function (force) { var now = world.style.getPropertyValue('--pz-z'); if (!force && now === z) return; z = now; clearTimeout(t); t = setTimeout(run, 140); };
  };
  /* телевизор: карта города стоит на месте, подписи разводятся, когда она появилась (static/tv.js меняет разметку целиком) */
  function tvMap() { var box = document.querySelector('.tv-map-box'); if (box && box.querySelector('.k-house')) window.PanZoom.thin(box, '.cm-pin.k-house', '.cm-pin-t', '.cm-pin-ic')(true); }
  document.addEventListener('live:refreshed', tvMap); window.addEventListener('load', tvMap);
})();
