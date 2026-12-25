/* «Карта по кускам»: сам стол. Один на игрока, Мастера, телевизор и лабораторию.

     const T = TornTable.make(host, state, {live, post, change, say})
     T.set(state)      — новое состояние с сервера (turntables/torn_map.py → state)
     T.spin(deg)       — повернуть выбранный или тот, что в руках
     T.stop()
     TornTable.whole(state, {play}) — собранная карта отдельно: для окна «Карта собрана»

   live — можно двигать; post(act, body) → обещание {state, joined}; ошибка с полями message, state, offline.
   Сервер знает стол 1000×1000. Кусок ставит палец сразу, а срастается он только по ответу сервера. Пока кусок в руках, на сервер
   уходит его место трижды в секунду, по одному запросу: поздний ответ не вернёт кусок назад.
   Нажать можно только на саму бумагу: прозрачный угол картинки пропускает палец к куску под ним. */
(function () {
  'use strict';
  const doc = document, EASE = 'cubic-bezier(.2,.7,.2,1)';
  const still = () => matchMedia('(prefers-reduced-motion: reduce)').matches || !!(window.Calm && Calm.on());
  const sound = kind => { if (window.FX && FX.onSound && !(window.Calm && Calm.on())) FX.onSound(kind); };
  const el = (tag, cls, html) => { const e = doc.createElement(tag); if (cls) e.className = cls; if (html != null) e.innerHTML = html; return e; };
  const rot = (x, y, d) => { const a = d * Math.PI / 180, c = Math.cos(a), s = Math.sin(a); return [x * c - y * s, x * s + y * c]; };
  const near = (from, to) => from + ((to - from + 540) % 360 + 360) % 360 - 180;       // к тому же углу кратчайшей дорогой
  const wait = ms => new Promise(ok => setTimeout(ok, ms));

  /* ---------- тайная метка: крест чернилами и подпись ---------- */
  function mark(m, i, play) {
    const e = el('div', 'trm-mark' + (m.x > .62 ? ' left' : '') + (play ? ' play' : ''));
    e.style.left = m.x * 100 + '%'; e.style.top = m.y * 100 + '%'; e.style.setProperty('--d', i * .7 + 's');
    e.innerHTML = '<svg viewBox="0 0 60 60" aria-hidden="true"><path pathLength="1" d="M9 11C20 19 33 34 52 50"/><path pathLength="1" d="M50 8C39 20 24 35 10 53"/></svg>';
    const t = el('span'); t.textContent = m.t; e.append(t);
    return e;
  }
  function whole(w, o) {
    const box = el('div', 'trm-whole'), im = el('img'); im.src = w.img; im.alt = 'Собранная карта'; box.style.aspectRatio = w.w + ' / ' + w.h; box.append(im);
    (w.marks || []).forEach((m, i) => box.append(mark(m, i, o && o.play)));
    return box;
  }

  function make(host, first, o) {
    o = o || {};
    const root = el('div', 'trm-table' + (o.live ? ' live' : '')), empty = el('p', 'trm-none', 'На столе пока пусто'), P = new Map();
    root.append(empty); host.append(root);
    let s = null, u = 1, sel = null, drag = null, dead = false, done = false, queue = Promise.resolve(), pend = 0;
    const size = () => { u = root.clientWidth / 1000 || 1; root.style.setProperty('--u', u + 'px'); };
    const ro = window.ResizeObserver ? new ResizeObserver(size) : null; if (ro) ro.observe(root); size();
    const say = (t, bad) => { if (o.say) o.say(t || '', bad); };

    /* ---------- куски ---------- */
    function add(d) {
      const b = el('button', 'trm-p'), im = el('img'); b.type = 'button'; b.draggable = false; im.draggable = false; im.alt = ''; b.append(im);
      const p = {u: d.u, el: b, im, a: d.r, mask: null};
      im.onload = () => {                                              // маска для пальца: где на картинке есть бумага
        const k = Math.min(1, 120 / Math.max(im.naturalWidth, im.naturalHeight)), c = doc.createElement('canvas'); c.width = Math.max(1, im.naturalWidth * k); c.height = Math.max(1, im.naturalHeight * k);
        const x = c.getContext('2d', {willReadFrequently: true}); x.drawImage(im, 0, 0, c.width, c.height);
        try { p.mask = {w: c.width, h: c.height, d: x.getImageData(0, 0, c.width, c.height).data}; } catch (e) { /* без маски — прямоугольником */ }
      };
      im.src = d.img; b.style.setProperty('--w', d.w); b.style.setProperty('--h', d.h);
      if (!o.live) b.tabIndex = -1; else b.addEventListener('keydown', e => key(e, p));
      root.append(b); P.set(d.u, p);
      if (s && !still()) { b.classList.add('new'); setTimeout(() => b.classList.remove('new'), 700); }
      return p;
    }
    function place(p, x, y, a, how) {
      p.x = x; p.y = y; p.a = how === 'hand' ? a : near(p.a, a);
      p.el.style.transition = how && how !== 'hand' ? 'transform ' + how : 'none';
      p.el.style.transform = `translate(calc(${p.x.toFixed(2)} * var(--u)), calc(${p.y.toFixed(2)} * var(--u))) translate(-50%, -50%) rotate(${p.a.toFixed(2)}deg)`;
    }
    const mates = p => Array.from(P.values()).filter(q => q === p || (p.d.g && q.d.g === p.d.g));
    function hit(cx, cy) {                                             // верхний кусок, у которого под пальцем бумага
      const r = root.getBoundingClientRect(), x = (cx - r.left) / u, y = (cy - r.top) / u;
      return Array.from(P.values()).sort((a, b) => b.el.style.zIndex - a.el.style.zIndex).find(p => {
        const [a, b] = rot(x - p.x, y - p.y, -p.a), i = a / p.d.w + .5, j = b / p.d.h + .5;
        if (i < 0 || j < 0 || i >= 1 || j >= 1) return false;
        return !p.mask || p.mask.d[((j * p.mask.h | 0) * p.mask.w + (i * p.mask.w | 0)) * 4 + 3] > 40;
      });
    }
    const at = e => { const r = root.getBoundingClientRect(); return [(e.clientX - r.left) / u, (e.clientY - r.top) / u]; };
    function paint() {
      const S = sel && P.get(sel), M = S ? mates(S) : [];
      P.forEach(p => {
        p.el.classList.toggle('sel', M.includes(p)); p.el.classList.toggle('hand', !!drag && drag.set.includes(p));
        p.el.classList.toggle('busy', !!(p.d.hold && !p.d.hold.me)); p.el.setAttribute('aria-pressed', M.includes(p));
        p.el.setAttribute('aria-label', 'Кусок карты' + (p.d.g ? ', сросся с соседним' : '') + (p.d.note ? '. На обороте: ' + p.d.note : '') + (p.d.hold && !p.d.hold.me ? '. В руках: ' + p.d.hold.n : ''));
      });
      root.querySelectorAll('.trm-who').forEach(e => e.remove());
      const seen = new Set();
      P.forEach(p => { const h = p.d.hold; if (!h || h.me || seen.has(p.d.g || p.u)) return; seen.add(p.d.g || p.u); const t = el('span', 'trm-who'); t.textContent = h.n; t.style.transform = `translate(calc(${p.x} * var(--u)), calc(${p.y} * var(--u))) translate(-50%, -50%)`; root.append(t); });
      if (o.change) o.change({sel: S ? S.d : null, set: M.map(p => p.d), drag: !!drag, state: s});
    }

    /* ---------- запросы: строго по очереди ---------- */
    function send(act, body) {
      pend++;
      const go = queue.then(() => o.post(act, body)).then(j => { pend--; if (!dead && j.state) set(j.state, j.joined); return j; }, e => {
        pend--; if (dead) return null;
        if (drag && !e.offline && (act === 'grab' || act === 'move')) { drag = null; }
        say(e.offline ? 'Нет связи. Когда она вернётся, стол обновится сам.' : e.message, true);
        if (e.state) set(e.state); else paint();
        return null;
      });
      queue = go; return go;
    }
    function select(p) { sel = p ? p.u : null; paint(); }
    function choose(p) {                                               // нажатие без движения: выбрать, приложить, отпустить
      say('');
      if (p.d.hold && !p.d.hold.me) return say('Кусок сейчас в руках: ' + p.d.hold.n, true);
      const S = sel && P.get(sel);
      if (S && !mates(S).includes(p)) { const from = S.u; return send('join', {u: from, to: p.u}); }
      select(S ? null : p);
    }

    /* ---------- палец ---------- */
    let down = null; const fingers = new Map();
    function start(d) {
      const set = mates(d.p); drag = {p: d.p, set, id: d.id, rel: set.map(q => [q.x - d.p.x, q.y - d.p.y, q.a - d.p.a]), dx: d.p.x - d.at[0], dy: d.p.y - d.at[1], x: d.p.x, y: d.p.y, a: d.p.a, a0: d.p.a, t: 0};
      set.forEach(q => { q.el.style.zIndex = 5000; }); sel = d.p.u; say(''); paint(); send('grab', {u: d.p.u});
    }
    function draw() { const D = drag; D.set.forEach((q, i) => { const [x, y] = rot(D.rel[i][0], D.rel[i][1], D.a - D.a0); place(q, D.x + x, D.y + y, D.a + D.rel[i][2], 'hand'); }); }
    function tell() { const D = drag; if (!D) return; D.late = true; if (pend || performance.now() - D.t < 300) return; D.t = performance.now(); D.late = false; send('move', {u: D.p.u, x: D.x, y: D.y, r: D.a}); }
    let beat = 0, wide = null;
    function second(e) { const A = fingers.get(drag.id); if (A) drag.two = {id: e.pointerId, a: Math.atan2(e.clientY - A[1], e.clientX - A[0]), from: drag.a}; e.preventDefault(); try { root.setPointerCapture(e.pointerId); } catch (er) { /* палец уже убрали */ } }
    if (o.live) {
      root.addEventListener('pointerdown', e => {
        if (done || e.button) return;
        fingers.set(e.pointerId, [e.clientX, e.clientY]);
        if (drag && e.pointerId !== drag.id) return second(e);
        const p = hit(e.clientX, e.clientY); down = {id: e.pointerId, p, at: at(e), cx: e.clientX, cy: e.clientY};
        if (p) { e.preventDefault(); p.el.focus({preventScroll: true}); }
        try { root.setPointerCapture(e.pointerId); } catch (er) { /* палец уже убрали */ }
      });
      wide = e => { if (!drag || root.contains(e.target) || e.target.closest('button, a')) return; fingers.set(e.pointerId, [e.clientX, e.clientY]); second(e); };       // кусок у самого края: второй палец ложится мимо стола
      doc.addEventListener('pointerdown', wide);
      root.addEventListener('pointermove', e => {
        if (!fingers.has(e.pointerId)) return; fingers.set(e.pointerId, [e.clientX, e.clientY]);
        if (!drag && down && down.id === e.pointerId && down.p && Math.hypot(e.clientX - down.cx, e.clientY - down.cy) > 7) {
          const h = down.p.d.hold; if (h && !h.me) { say('Кусок сейчас в руках: ' + h.n, true); down = null; return; }
          start(down);
        }
        if (!drag) return;
        if (e.pointerId === drag.id) { const q = at(e); drag.x = Math.max(0, Math.min(1000, q[0] + drag.dx)); drag.y = Math.max(0, Math.min(1000, q[1] + drag.dy)); }
        if (drag.two) { const A = fingers.get(drag.id), B = fingers.get(drag.two.id); if (A && B) drag.a = drag.two.from + ((Math.atan2(B[1] - A[1], B[0] - A[0]) - drag.two.a) * 180 / Math.PI); }
        draw(); tell();
      });
      const up = e => {
        fingers.delete(e.pointerId);
        if (drag && drag.two && drag.two.id === e.pointerId) { drag.two = null; return; }
        if (drag && drag.id === e.pointerId) { const D = drag, body = {u: D.p.u, x: D.x, y: D.y, r: D.a}; drag = null; down = null; paint(); send('drop', body); return; }
        const d = down; if (!d || d.id !== e.pointerId) return; down = null; if (e.type === 'pointercancel') return;
        if (d.p) return choose(d.p);
        const S = sel && P.get(sel); if (S) send('drop', {u: S.u, x: d.at[0], y: d.at[1], r: S.a, tap: 1});
      };
      root.addEventListener('pointerup', up); root.addEventListener('pointercancel', up);
      beat = setInterval(() => { if (drag && !pend && (drag.late || performance.now() - drag.t > 2000)) { drag.t = 0; tell(); } }, 250);       // последнее движение доходит всегда; держит, не двигая — кусок остаётся за ним
    }
    const STEP = {ArrowLeft: [-25, 0], ArrowRight: [25, 0], ArrowUp: [0, -25], ArrowDown: [0, 25]};
    function key(e, p) {
      if (done) return;
      if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); if (!e.repeat) choose(p); }
      else if (e.key === 'Escape' && sel) { e.preventDefault(); select(null); }
      else if (STEP[e.key]) { e.preventDefault(); if (pend) return; const q = STEP[e.key]; send('drop', {u: p.u, x: p.x + q[0], y: p.y + q[1], r: p.a}); }
      else if (e.key === '[' || e.key === ']' || e.key === 'х' || e.key === 'ъ') { e.preventDefault(); spin(e.key === '[' || e.key === 'х' ? -30 : 30, p); }
    }
    function spin(deg, p) {
      if (drag) { drag.a += deg; if (drag.two) drag.two.from += deg; draw(); return tell(); }
      p = p || sel && P.get(sel); if (p) { say(''); send('turn', {u: p.u, d: deg}); }
    }

    /* ---------- состояние с сервера ---------- */
    function set(n, joined) {
      const old = s; if (dead) return; const was = new Set(P.keys());
      if (n.status === 'done' && !done) { s = n; return finish(n, !!old && old.status === 'open'); }
      if (done) { if (n.status === 'done') { s = n; return; } reset(); }        // Мастер отменил сборку
      n.table.forEach(d => {
        was.delete(d.u); const p = P.get(d.u) || add(d), prev = p.d; p.d = d;
        if (drag && drag.set.includes(p)) return;
        p.el.style.zIndex = d.z + 1;
        const far = prev && (Math.abs(prev.x - d.x) > .3 || Math.abs(prev.y - d.y) > .3 || Math.abs(near(p.a, d.r) - p.a) > .3 || Math.abs(p.x - d.x) > .3 || Math.abs(p.y - d.y) > .3);
        if (!prev) place(p, d.x, d.y, d.r); else if (far) place(p, d.x, d.y, d.r, still() ? '' : d.hold && !d.hold.me ? '.75s linear' : '.24s ' + EASE);
      });
      was.forEach(k => { const p = P.get(k); if (drag && drag.set.includes(p)) drag = null; p.el.remove(); P.delete(k); if (sel === k) sel = null; });
      if (drag) { const g = mates(drag.p); if (g.length !== drag.set.length) { const D = drag; D.set = g; D.a0 = D.a; D.rel = g.map(q => [q === D.p ? 0 : q.x - D.p.x, q === D.p ? 0 : q.y - D.p.y, q === D.p ? 0 : q.a - D.p.a]); } }
      if (old && fused(n) > fused(old)) { sound('ui-place'); if (joined) { const S = sel && P.get(sel); (S ? mates(S) : []).forEach(q => { q.el.classList.remove('join'); void q.el.offsetWidth; q.el.classList.add('join'); }); sel = null; say(''); } }
      s = n; empty.hidden = P.size > 0; paint();
    }
    const fused = n => { const seen = {}; let k = 0; n.table.forEach(d => { if (d.g) { k += seen[d.g] ? 1 : 0; seen[d.g] = 1; } }); return k; };
    function reset() { done = false; root.classList.remove('done', 'glow', 'full'); root.querySelectorAll('.trm-whole').forEach(e => e.remove()); P.forEach(p => { p.el.hidden = false; }); }

    /* ---------- последний край сошёлся ----------
       0 с — куски съезжаются в середину, 1,1 с — швы загораются, 2,1 с — под светом карта уже целая, 3,3 с — проступает метка */
    async function finish(n, play) {
      done = true; drag = null; sel = null; fingers.clear(); empty.hidden = true;
      const slow = play && !still();
      n.table.forEach(d => { const p = P.get(d.u) || add(d); p.d = d; place(p, d.x, d.y, d.r, slow && p.x != null ? '.9s ' + EASE : ''); });
      paint(); root.classList.add('done');
      const w = whole(n.whole, {play: slow}); w.style.width = `calc(${n.whole.w} * var(--u))`;
      if (slow) {
        await wait(1100); if (dead || !done) return; root.classList.add('glow'); sound('heal');
        await wait(1000); if (dead || !done) return; w.classList.add('come'); root.append(w); sound('handout');
        await wait(1200); if (dead || !done) return; if ((n.whole.marks || []).length) sound('jt-new');
      } else root.append(w);
      root.classList.remove('glow'); root.classList.add('full'); P.forEach(p => { p.el.hidden = true; });
      if (o.done) o.done(n, play);
    }
    set(first);
    return {set, spin, el: root, select: () => select(null), busy: () => !!drag || pend > 0, state: () => s, stop() { dead = true; clearInterval(beat); if (wide) doc.removeEventListener('pointerdown', wide); if (ro) ro.disconnect(); root.remove(); }};
  }
  window.TornTable = {make, whole, still, sound};
})();
