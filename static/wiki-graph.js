/* Граф статей вики, как «Граф» в Obsidian: точки — статьи, линии — ссылки [[…]] между ними (turntables/graph.py).

   Бережёт силы:
   — данные грузятся, только когда граф показался на экране; сервер отвечает 304, если ничего не менялось;
   — раскладка — простая силовая модель: пружины-ссылки, отталкивание только от соседей по сетке (O(n) на шаг)
     и тяга к центру. Считается кусками по 8 мс за кадр и запоминается в localStorage: в следующий раз граф
     появляется сразу, а новые статьи встают к своим, не перетряхивая остальных;
   — холст перерисовывается только когда что-то изменилось: все линии — одним путём, точки — одним путём на цвет,
     то, что за краем, не рисуется; подписи — только у крупных точек и при приближении.
   Мышь: наведение — статья и её связи, щелчок — открыть, тянуть — двигать, Ctrl + колесо — масштаб.
   Телефон: касание — показать статью, второе касание — открыть; «На весь экран» — двигать и щипком приближать. */
(function () {
  'use strict';
  var box = document.querySelector('[data-wiki-graph]'); if (!box) return;
  var canvas = box.querySelector('canvas'), ctx = canvas.getContext('2d');
  var stage = box.querySelector('.wg-stage'), status = box.querySelector('.wg-status'), hint = box.querySelector('.wg-hint');
  var legend = box.querySelector('.wg-legend'), find = box.querySelector('.wg-find');
  var prefix = box.getAttribute('data-article') || '/wiki/';
  var reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  var STORE = 'wiki-graph-layout';
  var L = 34, CELL = 70, CHARGE = 70, GRAVITY = 0.07, DECAY = 0.4, FONT = '500 12px system-ui, sans-serif';

  var N = 0, title = [], cat = [], X, Y, VX, VY, R, deg, adj = [], E = new Int32Array(0), byCat = [];
  var linkStr, linkBias, head, next, HB = 1, order = [], lw, labelOf = [];
  function short(i) { return title[i].length > 32 ? title[i].slice(0, 31) + '…' : title[i]; }
  var tones = [], colors = [], col = {};
  var view = { x: 0, y: 0, k: 1 }, W = 0, H = 0, dpr = 1;
  var hover = -1, pinned = -1, catFocus = -1, alpha = 0, userMoved = false, queued = false, version = '';

  /* ---------- цвета темы ---------- */
  var probe = document.createElement('span'); probe.hidden = true; box.appendChild(probe);
  function resolve(css) { probe.style.color = ''; probe.style.color = css; return getComputedStyle(probe).color || '#888'; }
  function recolor() {
    col.edge = resolve('var(--muted)'); col.text = resolve('var(--text)'); col.accent = resolve('var(--accent)');
    col.halo = resolve('var(--panel)');
    colors = tones.map(resolve); redraw();
  }
  new MutationObserver(recolor).observe(document.documentElement, { attributes: true, attributeFilter: ['class', 'data-theme', 'data-style', 'style'] });

  /* ---------- размеры ---------- */
  function resize() {
    var r = stage.getBoundingClientRect(); dpr = Math.min(window.devicePixelRatio || 1, 2);
    if (!r.width || !r.height) return;
    W = r.width; H = r.height; canvas.width = Math.round(W * dpr); canvas.height = Math.round(H * dpr);
    if (!userMoved) fit(); redraw();
  }
  if (window.ResizeObserver) new ResizeObserver(resize).observe(stage); else window.addEventListener('resize', resize);

  /* ---------- раскладка ---------- */
  function cellHash(cx, cy) { return (Math.imul(cx, 73856093) ^ Math.imul(cy, 19349663)) & (HB - 1); }
  function tick() {
    var i, j, e, a, b, dx, dy, d2, l, f, cx, cy, ox, oy, h;
    for (e = 0; e < E.length; e += 2) {                      // пружины-ссылки
      a = E[e]; b = E[e + 1];
      dx = X[b] + VX[b] - X[a] - VX[a]; dy = Y[b] + VY[b] - Y[a] - VY[a];
      l = Math.sqrt(dx * dx + dy * dy) || 1e-3; l = (l - L) / l * alpha * linkStr[e >> 1];
      dx *= l; dy *= l; f = linkBias[e >> 1];
      VX[b] -= dx * f; VY[b] -= dy * f; VX[a] += dx * (1 - f); VY[a] += dy * (1 - f);
    }
    head.fill(-1);                                            // отталкивание: только соседи по сетке
    for (i = 0; i < N; i++) { h = cellHash(Math.floor(X[i] / CELL), Math.floor(Y[i] / CELL)); next[i] = head[h]; head[h] = i; }
    for (i = 0; i < N; i++) {
      cx = Math.floor(X[i] / CELL); cy = Math.floor(Y[i] / CELL);
      for (ox = -1; ox <= 1; ox++) for (oy = -1; oy <= 1; oy++) {
        for (j = head[cellHash(cx + ox, cy + oy)]; j >= 0; j = next[j]) {
          if (j <= i) continue;
          dx = X[j] - X[i]; dy = Y[j] - Y[i]; d2 = dx * dx + dy * dy;
          if (d2 > CELL * CELL) continue;
          if (d2 < 1) { dx = (i % 7) - 3 || 1; dy = (j % 5) - 2 || 1; d2 = dx * dx + dy * dy; }
          f = CHARGE * alpha / d2;
          VX[i] -= dx * f; VY[i] -= dy * f; VX[j] += dx * f; VY[j] += dy * f;
        }
      }
    }
    for (i = 0; i < N; i++) {                                 // к центру, трение, шаг
      VX[i] -= X[i] * GRAVITY * alpha; VY[i] -= Y[i] * GRAVITY * alpha;
      VX[i] *= 1 - DECAY; VY[i] *= 1 - DECAY; X[i] += VX[i]; Y[i] += VY[i];
    }
    alpha += (0 - alpha) * 0.0228;
  }
  function settle() {
    if (alpha < 0.003) { alpha = 0; save(); status.hidden = true; redraw(); return; }
    var t0 = performance.now();
    do { tick(); } while (alpha >= 0.003 && performance.now() - t0 < 8);
    if (!reduce) { if (!userMoved) fit(); draw(); }
    requestAnimationFrame(settle);
  }
  function save() {
    try {
      var pos = {}; for (var i = 0; i < N; i++) pos[title[i]] = [Math.round(X[i]), Math.round(Y[i])];
      localStorage.setItem(STORE, JSON.stringify({ v: version, pos: pos }));
    } catch (e) { /* место кончилось или хранилище закрыто — посчитаем в другой раз */ }
  }
  function load(d) {
    N = d.n.length; version = d.v || '';
    title = d.n.map(function (n) { return n[0]; }); cat = d.n.map(function (n) { return n[1]; });
    tones = d.c.map(function (c) { return c[1]; });
    E = new Int32Array(d.e); X = new Float64Array(N); Y = new Float64Array(N); VX = new Float64Array(N); VY = new Float64Array(N);
    deg = new Int32Array(N); adj = []; for (var i = 0; i < N; i++) adj.push([]);
    for (var e = 0; e < E.length; e += 2) { deg[E[e]]++; deg[E[e + 1]]++; adj[E[e]].push(E[e + 1]); adj[E[e + 1]].push(E[e]); }
    linkStr = new Float64Array(E.length / 2); linkBias = new Float64Array(E.length / 2);
    for (e = 0; e < E.length; e += 2) {
      var a = deg[E[e]], b = deg[E[e + 1]];
      linkStr[e >> 1] = 1 / Math.min(a, b); linkBias[e >> 1] = a / (a + b);
    }
    R = new Float64Array(N); for (i = 0; i < N; i++) R[i] = 3 + Math.sqrt(deg[i]) * 1.6;
    order = []; for (i = 0; i < N; i++) order.push(i); order.sort(function (a, b) { return R[b] - R[a] || a - b; });
    lw = new Float32Array(N).fill(-1);
    byCat = d.c.map(function () { return []; }); for (i = 0; i < N; i++) byCat[cat[i]].push(i);
    while (HB < N * 2) HB *= 2; head = new Int32Array(HB); next = new Int32Array(N);
    var old = null; try { old = JSON.parse(localStorage.getItem(STORE) || 'null'); } catch (e2) { old = null; }
    var known = 0, ga = Math.PI * (3 - Math.sqrt(5));
    for (i = 0; i < N; i++) {
      var p = old && old.pos && old.pos[title[i]];
      if (p) { X[i] = p[0]; Y[i] = p[1]; known++; }
      else { var r = 10 * Math.sqrt(0.5 + i); X[i] = r * Math.cos(i * ga); Y[i] = r * Math.sin(i * ga); }
    }
    if (old && old.v === version && known === N) alpha = 0;     // тот же граф — сразу готовый рисунок
    else alpha = known > N * 0.6 ? 0.3 : 1;                     // добавились статьи — немного подвинуть
    legendFill(d.c); recolor(); resize();
    if (alpha > 0) { status.hidden = false; requestAnimationFrame(settle); } else status.hidden = true;
  }

  /* ---------- вид ---------- */
  function fit() {
    if (!N || !W) return;
    var x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
    for (var i = 0; i < N; i++) { if (X[i] < x0) x0 = X[i]; if (X[i] > x1) x1 = X[i]; if (Y[i] < y0) y0 = Y[i]; if (Y[i] > y1) y1 = Y[i]; }
    var k = Math.min((W - 40) / Math.max(x1 - x0, 1), (H - 40) / Math.max(y1 - y0, 1));
    view.k = Math.max(0.15, Math.min(k, 2.5)); view.x = -(x0 + x1) / 2 * view.k; view.y = -(y0 + y1) / 2 * view.k;
  }
  function zoomAt(f, px, py) {
    var k = Math.max(0.1, Math.min(view.k * f, 8)); f = k / view.k;
    var cx = px - W / 2, cy = py - H / 2;
    view.x = cx - (cx - view.x) * f; view.y = cy - (cy - view.y) * f; view.k = k; userMoved = true; redraw();
  }
  function toWorld(px, py) { return [(px - W / 2 - view.x) / view.k, (py - H / 2 - view.y) / view.k]; }
  function hit(px, py) {
    var w = toWorld(px, py), best = -1, bd = Infinity, i, dx, dy, d, lim;
    for (i = 0; i < N; i++) {
      dx = X[i] - w[0]; dy = Y[i] - w[1]; d = dx * dx + dy * dy; lim = Math.max(R[i], 9 / view.k);
      if (d < lim * lim && d < bd) { bd = d; best = i; }
    }
    return best;
  }

  /* ---------- рисование ---------- */
  function redraw() { if (!queued) { queued = true; requestAnimationFrame(function () { queued = false; draw(); }); } }
  function draw() {
    if (!W || !N) return;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0); ctx.clearRect(0, 0, W, H);
    ctx.translate(W / 2 + view.x, H / 2 + view.y); ctx.scale(view.k, view.k);
    var focus = hover >= 0 ? hover : pinned, near = {}, i, j, e, c, list;
    if (focus >= 0) { near[focus] = 1; adj[focus].forEach(function (n) { near[n] = 1; }); }
    var dim = focus >= 0 || catFocus >= 0;
    var w0 = toWorld(0, 0), w1 = toWorld(W, H), m = 40 / view.k;
    function seen(i) { return X[i] > w0[0] - m && X[i] < w1[0] + m && Y[i] > w0[1] - m && Y[i] < w1[1] + m; }
    function lit(i) { return focus >= 0 ? near[i] : catFocus < 0 || cat[i] === catFocus; }

    ctx.lineWidth = 1 / view.k; ctx.strokeStyle = col.edge; ctx.globalAlpha = dim ? 0.12 : 0.6;
    ctx.beginPath();
    for (e = 0; e < E.length; e += 2) { i = E[e]; j = E[e + 1]; ctx.moveTo(X[i], Y[i]); ctx.lineTo(X[j], Y[j]); }
    ctx.stroke();
    if (focus >= 0) {
      ctx.globalAlpha = 0.9; ctx.strokeStyle = col.accent; ctx.lineWidth = 1.6 / view.k; ctx.beginPath();
      adj[focus].forEach(function (n) { ctx.moveTo(X[focus], Y[focus]); ctx.lineTo(X[n], Y[n]); }); ctx.stroke();
    }
    for (var pass = 0; pass < (dim ? 2 : 1); pass++) {          // сначала приглушённые, поверх — выделенные
      ctx.globalAlpha = dim && pass === 0 ? 0.22 : 1;
      for (c = 0; c < byCat.length; c++) {
        list = byCat[c]; ctx.fillStyle = colors[c] || col.edge; ctx.beginPath();
        for (var n = 0; n < list.length; n++) {
          i = list[n]; if (!seen(i) || (dim && (pass === 0) === !!lit(i))) continue;
          ctx.moveTo(X[i] + R[i], Y[i]); ctx.arc(X[i], Y[i], R[i], 0, 6.2832);
        }
        ctx.fill();
      }
    }
    if (focus >= 0) {
      ctx.globalAlpha = 1; ctx.lineWidth = 2 / view.k; ctx.strokeStyle = col.accent; ctx.beginPath();
      ctx.arc(X[focus], Y[focus], R[focus] + 2 / view.k, 0, 6.2832); ctx.stroke();
    }
    // подписи: у крупных точек, при приближении и у выделенных; сначала крупные, наезжающие на них — пропускаем
    ctx.font = FONT; var placed = [], k = view.k;
    for (var o = -1; o < N && placed.length < 160; o++) {
      i = o < 0 ? focus : order[o];
      if (i < 0 || (o >= 0 && i === focus)) continue;
      var show = focus >= 0 ? near[i] : R[i] * k >= 6.5 && lit(i);
      if (!show || !seen(i)) continue;
      if (lw[i] < 0) lw[i] = ctx.measureText(short(i)).width;
      var sx = X[i] * k + view.x + W / 2, sy = (Y[i] + R[i]) * k + view.y + H / 2 + 3, hw = lw[i] / 2 + 3, clash = false;
      for (var q = 0; q < placed.length && !clash; q += 4) {
        clash = sx - hw < placed[q + 2] && sx + hw > placed[q] && sy < placed[q + 3] && sy + 15 > placed[q + 1];
      }
      if (clash && i !== focus) continue;
      labelOf[placed.length >> 2] = i; placed.push(sx - hw, sy, sx + hw, sy + 15);
    }
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0); ctx.textAlign = 'center'; ctx.textBaseline = 'top';
    ctx.lineJoin = 'round'; ctx.lineWidth = 3; ctx.strokeStyle = col.halo; ctx.fillStyle = col.text;
    for (q = 0; q < placed.length; q += 4) {
      var li = labelOf[q >> 2], t = short(li);
      ctx.globalAlpha = focus < 0 || li === focus ? 1 : 0.85;
      ctx.strokeText(t, (placed[q] + placed[q + 2]) / 2, placed[q + 1]); ctx.fillText(t, (placed[q] + placed[q + 2]) / 2, placed[q + 1]);
    }
    ctx.globalAlpha = 1;
  }

  /* ---------- управление ---------- */
  var ptrs = {}, start = null, moved = false, pinch = 0;
  function pos(e) { var r = canvas.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; }
  function open(i, newTab) {
    var url = prefix + encodeURIComponent(title[i]).replace(/%2F/g, '/');
    if (newTab) window.open(url, '_blank', 'noopener'); else location.href = url;
  }
  canvas.addEventListener('pointerdown', function (e) {
    ptrs[e.pointerId] = pos(e); moved = false; start = { p: pos(e), x: view.x, y: view.y };
    var ids = Object.keys(ptrs);
    if (ids.length === 2) { var a = ptrs[ids[0]], b = ptrs[ids[1]]; pinch = Math.hypot(a[0] - b[0], a[1] - b[1]); }
  });
  canvas.addEventListener('pointermove', function (e) {
    var p = pos(e);
    if (!ptrs[e.pointerId]) {                                      // мышь без кнопки — подсветка под указателем
      if (e.pointerType !== 'mouse') return;
      var h = hit(p[0], p[1]);
      if (h !== hover) { hover = h; canvas.style.cursor = h >= 0 ? 'pointer' : 'grab'; canvas.title = h >= 0 ? title[h] : ''; redraw(); }
      return;
    }
    ptrs[e.pointerId] = p;
    var ids = Object.keys(ptrs);
    if (ids.length === 2 && pinch) {                               // щипок
      var a = ptrs[ids[0]], b = ptrs[ids[1]], d = Math.hypot(a[0] - b[0], a[1] - b[1]);
      zoomAt(d / pinch, (a[0] + b[0]) / 2, (a[1] + b[1]) / 2); pinch = d; moved = true; return;
    }
    if (!start) return;
    var dx = p[0] - start.p[0], dy = p[1] - start.p[1];
    if (!moved && dx * dx + dy * dy < 25) return;
    if (!moved) { moved = true; try { canvas.setPointerCapture(e.pointerId); } catch (e2) { /* уже отпустили */ } }
    view.x = start.x + dx; view.y = start.y + dy; userMoved = true; canvas.style.cursor = 'grabbing'; redraw();
  });
  function up(e) {
    var wasTap = ptrs[e.pointerId] && !moved && e.type === 'pointerup' && Object.keys(ptrs).length === 1;
    delete ptrs[e.pointerId]; if (Object.keys(ptrs).length < 2) pinch = 0;
    if (!Object.keys(ptrs).length) { start = null; canvas.style.cursor = hover >= 0 ? 'pointer' : 'grab'; }
    if (!wasTap) return;
    var p = pos(e), h = hit(p[0], p[1]);
    if (h < 0) { if (pinned >= 0) { pinned = -1; redraw(); } return; }
    if (e.pointerType === 'mouse' || pinned === h) open(h, e.ctrlKey || e.metaKey || e.button === 1);
    else { pinned = h; canvas.title = title[h]; redraw(); tell('«' + title[h] + '» — коснитесь ещё раз, чтобы открыть'); }
  }
  canvas.addEventListener('pointerup', up);
  canvas.addEventListener('pointercancel', up);
  canvas.addEventListener('pointerleave', function (e) { if (e.pointerType === 'mouse' && hover >= 0) { hover = -1; redraw(); } });
  canvas.addEventListener('wheel', function (e) {
    if (!(e.ctrlKey || e.metaKey || box.classList.contains('wg-full'))) { tell('Ctrl + колесо — приблизить'); return; }
    e.preventDefault(); var p = pos(e); zoomAt(Math.exp(-e.deltaY * 0.0015), p[0], p[1]);
  }, { passive: false });

  var tellTimer = 0;
  function tell(msg) {
    hint.textContent = msg; hint.hidden = false; clearTimeout(tellTimer);
    tellTimer = setTimeout(function () { hint.hidden = true; }, 1800);
  }
  box.addEventListener('click', function (e) {
    var b = e.target.closest('[data-wg]'); if (!b) return;
    var act = b.getAttribute('data-wg');
    if (act === 'in') zoomAt(1.35, W / 2, H / 2);
    else if (act === 'out') zoomAt(1 / 1.35, W / 2, H / 2);
    else if (act === 'fit') { userMoved = false; fit(); redraw(); }
    else if (act === 'full') full(!box.classList.contains('wg-full'));
    else if (act === 'cat') {
      var c = +b.getAttribute('data-c'); catFocus = catFocus === c ? -1 : c;
      legend.querySelectorAll('[data-wg="cat"]').forEach(function (x) { x.setAttribute('aria-pressed', String(+x.getAttribute('data-c') === catFocus)); });
      redraw();
    }
  });
  function full(on) {
    box.classList.toggle('wg-full', on); document.documentElement.classList.toggle('wg-lock', on);
    if (!on) box.querySelector('[data-wg="full"]').focus();
    resize(); if (!userMoved) { fit(); redraw(); }
  }
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && box.classList.contains('wg-full')) full(false); });

  /* поиск статьи на графе: выделить и показать; Enter — открыть */
  if (find) {
    find.addEventListener('input', function () {
      var q = find.value.trim().toLowerCase(), i, best = -1;
      if (q) for (i = 0; i < N; i++) { var t = title[i].toLowerCase(); if (t.indexOf(q) === 0) { best = i; break; } if (best < 0 && t.indexOf(q) > 0) best = i; }
      pinned = best;
      if (best >= 0) { view.x = -X[best] * view.k; view.y = -Y[best] * view.k; if (view.k < 1.2) zoomAt(1.2 / view.k, W / 2, H / 2); userMoved = true; }
      redraw();
    });
    find.addEventListener('keydown', function (e) { if (e.key === 'Enter' && pinned >= 0) { e.preventDefault(); open(pinned, e.ctrlKey || e.metaKey); } });
  }

  function legendFill(cats) {
    legend.textContent = '';
    cats.forEach(function (c, i) {
      if (!byCat[i].length) return;
      var b = document.createElement('button'); b.type = 'button'; b.className = 'wg-cat'; b.setAttribute('data-wg', 'cat');
      b.setAttribute('data-c', i); b.setAttribute('aria-pressed', 'false');
      var dot = document.createElement('i'); dot.style.background = c[1]; dot.setAttribute('aria-hidden', 'true');
      b.appendChild(dot); b.appendChild(document.createTextNode(c[0] + ' ' + byCat[i].length)); legend.appendChild(b);
    });
  }

  /* ---------- загрузка, когда граф виден ---------- */
  function start0() {
    fetch(box.getAttribute('data-src'), { credentials: 'same-origin' })
      .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
      .then(load)
      .catch(function () { status.textContent = 'Граф не загрузился — обновите страницу.'; status.hidden = false; });
  }
  if ('IntersectionObserver' in window) {
    var io = new IntersectionObserver(function (es) { if (es.some(function (x) { return x.isIntersecting; })) { io.disconnect(); start0(); } }, { rootMargin: '200px' });
    io.observe(box);
  } else start0();
})();
