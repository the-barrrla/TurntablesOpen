/* Рваная бумага: неровный край, старая бумага, разрыв карты на куски. Одно место на весь сайт:
   «Обрывок карты» (static/mapscrap.js) и «Карта по кускам» (static/torn-gm.js).

     Tear.scrap(cv, pic, {edge, seed})          — один обрывок из картинки pic на холсте cv
     Tear.split(w, h, n, {edge, seed})          — как порвать лист w×h на n кусков: [{poly, box, c, nb, q}]; null — так не порвать
     Tear.aged(pic, {edge, seed})               — та же картинка на старой бумаге: из неё потом куски и целая карта
     Tear.piece(aged, part, {edge, seed})       — холст одного куска
     Tear.whole(aged, parts, {edge})            — карта после сборки: внешний край и едва заметные швы

   edge: torn — рваный, burnt — обгоревший, cut — ровный. Одинаковые seed и размер дают одинаковый рисунок. */
(() => {
  'use strict';
  const rnd = s => { let v = (s * 7919 + 13) % 2147483647; return () => (v = (v * 16807) % 2147483647) / 2147483647; };
  function side(n, amp, r) {                                               // неровность одной стороны: крупные выхваты и мелкая бахрома
    const out = new Float32Array(n + 1);
    for (const [step, k] of [[n / 3, 0.55], [n / 8, 0.32], [n / 22, 0.2], [2, 0.09]]) {
      const g = Array.from({ length: Math.ceil(n / step) + 2 }, r);
      for (let i = 0; i <= n; i++) { const u = i / step, a = u | 0, t = u - a, s = t * t * (3 - 2 * t); out[i] += (g[a] * (1 - s) + g[a + 1] * s) * k * amp; }
    }
    return out;
  }
  function outline(W, H, pad, amp, r) {                                    // четырёхугольник с чуть сбитыми углами, стороны рвутся внутрь
    const k = [[pad, pad, 1, 1], [W - pad, pad, -1, 1], [W - pad, H - pad, -1, -1], [pad, H - pad, 1, -1]].map(q => [q[0] + q[2] * r() * amp * 0.5, q[1] + q[3] * r() * amp * 0.5]);
    const p = [], nx = 160, inward = [[0, 1], [-1, 0], [0, -1], [1, 0]];
    for (let a = 0; a < 4; a++) {
      const n = a % 2 ? Math.max(40, Math.round((nx * H) / W)) : nx, s = side(n, amp, r), A = k[a], B = k[(a + 1) % 4], d = inward[a];
      for (let i = 0; i < n; i++) { const t = i / n, v = s[i] * Math.min(1, 9 * Math.min(t, 1 - t)); p.push([A[0] + (B[0] - A[0]) * t + d[0] * v, A[1] + (B[1] - A[1]) * t + d[1] * v]); }
    }
    return p;
  }
  const trace = (c, p) => { c.beginPath(); p.forEach((q, i) => (i ? c.lineTo(q[0], q[1]) : c.moveTo(q[0], q[1]))); c.closePath(); };
  const canvas = (w, h) => Object.assign(document.createElement('canvas'), { width: Math.max(1, Math.round(w)), height: Math.max(1, Math.round(h)) });

  /* старая бумага: желтизна, пятна, два сгиба */
  function paper(c, W, H, m, r) {
    c.globalCompositeOperation = 'multiply';
    c.fillStyle = '#f3e3c2'; c.fillRect(0, 0, W, H);
    for (let i = 0; i < 5; i++) {
      const x = r() * W, y = r() * H, R = m * (0.1 + 0.25 * r()), g = c.createRadialGradient(x, y, R * 0.2, x, y, R);
      g.addColorStop(0, 'rgba(176,132,74,.2)'); g.addColorStop(0.85, 'rgba(150,104,52,.16)'); g.addColorStop(1, 'rgba(150,104,52,0)');
      c.fillStyle = g; c.fillRect(0, 0, W, H);
    }
    c.globalCompositeOperation = 'source-over';
    for (const [x, y, w, h, dx, dy] of [[W * (0.46 + 0.08 * r()), 0, 1, H, 1, 0], [0, H * (0.46 + 0.08 * r()), W, 1, 0, 1]]) {
      const t = m * 0.012, g = c.createLinearGradient(x - t * dx, y - t * dy, x + t * dx, y + t * dy);
      g.addColorStop(0, 'rgba(60,36,14,0)'); g.addColorStop(0.46, 'rgba(60,36,14,.3)'); g.addColorStop(0.54, 'rgba(255,248,226,.42)'); g.addColorStop(1, 'rgba(255,248,226,0)');
      c.fillStyle = g; c.fillRect(x - t * dx, y - t * dy, w + 2 * t * dx, h + 2 * t * dy);
    }
  }
  /* край темнеет внутрь: у обгоревшего — широко и до черноты. Тень от всего, что снаружи обрывка, ложится ровно, без ступенек */
  function dark(c, W, H, m, inner, burnt) {
    for (const [blur, col] of burnt ? [[0.3, 'rgba(92,48,16,.8)'], [0.14, 'rgba(38,18,6,.95)'], [0.05, 'rgba(12,6,2,1)']] : [[0.16, 'rgba(120,78,34,.55)'], [0.04, 'rgba(84,50,20,.5)']]) {
      c.save();
      c.shadowColor = col; c.shadowBlur = m * blur; c.shadowOffsetX = 4 * W;   // сама фигура за кадром, видна только её тень
      c.beginPath(); c.rect(-5 * W, -W, 3 * W, H + 2 * W);
      inner.forEach((q, n) => (n ? c.lineTo(q[0] - 4 * W, q[1]) : c.moveTo(q[0] - 4 * W, q[1]))); c.closePath();
      c.fillStyle = '#000'; c.fill('evenodd');
      c.restore();
    }
    c.lineJoin = 'round';
    if (burnt) { c.strokeStyle = 'rgba(214,92,28,.5)'; c.lineWidth = Math.max(2, m * 0.007); trace(c, inner); c.stroke(); }
  }
  const under = edge => (edge === 'burnt' ? '#1a0f08' : '#f2e6cb');          // по разрыву видна светлая бумага, по огню — уголь

  function scrap(cv, pic, o) {
    const W = pic.width, H = pic.height, m = Math.min(W, H), pad = Math.round(m * 0.035), r = rnd(o.seed), amp = m * 0.075, burnt = o.edge === 'burnt';
    cv.width = W; cv.height = H;
    const c = cv.getContext('2d'), rim = outline(W, H, pad, amp, r), mid = [W / 2, H / 2];
    const inner = rim.map(q => { const dx = mid[0] - q[0], dy = mid[1] - q[1], L = Math.hypot(dx, dy) || 1, k = m * (burnt ? 0.004 : 0.004 + 0.012 * r()); return [q[0] + (dx / L) * k, q[1] + (dy / L) * k]; });
    c.save();
    c.shadowColor = 'rgba(0,0,0,.55)'; c.shadowBlur = pad * 0.8; c.shadowOffsetY = pad * 0.25;
    c.fillStyle = under(o.edge);
    trace(c, rim); c.fill();
    c.restore();
    c.save();
    trace(c, inner); c.clip();
    c.drawImage(pic, 0, 0);
    paper(c, W, H, m, r);
    dark(c, W, H, m, inner, burnt);
    c.restore();
  }

  /* ---------- карта на куски ---------- */
  function area(p) { let s = 0; for (let i = 0, j = p.length - 1; i < p.length; j = i++) s += p[j][0] * p[i][1] - p[i][0] * p[j][1]; return Math.abs(s) / 2; }
  function middle(p) {                                                     // центр тяжести
    let s = 0, x = 0, y = 0;
    for (let i = 0, j = p.length - 1; i < p.length; j = i++) { const k = p[j][0] * p[i][1] - p[i][0] * p[j][1]; s += k; x += (p[j][0] + p[i][0]) * k; y += (p[j][1] + p[i][1]) * k; }
    return [x / (3 * s), y / (3 * s)];
  }
  function inside(p, x, y) {
    let on = false;
    for (let i = 0, j = p.length - 1; i < p.length; j = i++) if (p[i][1] > y !== p[j][1] > y && x < ((p[j][0] - p[i][0]) * (y - p[i][1])) / (p[j][1] - p[i][1]) + p[i][0]) on = !on;
    return on;
  }
  function box(p) { let a = 1e9, b = 1e9, c = -1e9, d = -1e9; for (const q of p) { a = Math.min(a, q[0]); b = Math.min(b, q[1]); c = Math.max(c, q[0]); d = Math.max(d, q[1]); } return [a, b, c, d]; }
  function long(p) {                                                       // куда кусок вытянут: по главной оси точек
    const m = middle(p); let xx = 0, yy = 0, xy = 0;
    for (const q of p) { const x = q[0] - m[0], y = q[1] - m[1]; xx += x * x; yy += y * y; xy += x * y; }
    return Math.atan2(2 * xy, xx - yy) / 2;
  }
  function tear2(p, r, M, flat) {                                          // порвать кусок поперёк; общая линия у обеих половин из одних и тех же точек
    const m = middle(p), a = long(p) + Math.PI / 2 + (r() - 0.5) * 1.1, dx = Math.cos(a), dy = Math.sin(a), hit = [];
    if (!inside(p, m[0], m[1])) return null;
    for (let i = 0; i < p.length; i++) {
      const A = p[i], B = p[(i + 1) % p.length], ex = B[0] - A[0], ey = B[1] - A[1], det = dx * ey - dy * ex;
      if (Math.abs(det) < 1e-9) continue;
      const u = ((A[0] - m[0]) * ey - (A[1] - m[1]) * ex) / det, v = ((A[0] - m[0]) * dy - (A[1] - m[1]) * dx) / det;
      if (v >= 0 && v < 1) hit.push([u, i, v]);
    }
    const L = hit.filter(h => h[0] < 0).sort((x, y) => y[0] - x[0])[0], R = hit.filter(h => h[0] > 0).sort((x, y) => x[0] - y[0])[0];
    if (!L || !R) return null;
    const at = h => { const A = p[h[1]], B = p[(h[1] + 1) % p.length]; return [A[0] + (B[0] - A[0]) * h[2], A[1] + (B[1] - A[1]) * h[2]]; };
    const A = at(L), B = at(R), len = Math.hypot(B[0] - A[0], B[1] - A[1]), n = Math.max(14, Math.round(len / (M * 0.012))), amp = flat ? 0 : Math.min(len * 0.34, M * 0.2), s = side(n, amp, r), z = amp * 0.58, nx = -(B[1] - A[1]) / len, ny = (B[0] - A[0]) / len;
    const line = [];
    for (let i = 1; i < n; i++) { const t = i / n, v = (s[i] - z) * Math.min(1, 6 * Math.min(t, 1 - t)); line.push([A[0] + (B[0] - A[0]) * t + nx * v, A[1] + (B[1] - A[1]) * t + ny * v]); }
    if (line.some(q => !inside(p, q[0], q[1]))) return null;
    const walk = (from, to) => { const out = []; for (let i = (from + 1) % p.length; ; i = (i + 1) % p.length) { out.push(p[i]); if (i === to) break; } return out; };
    if (L[1] === R[1]) return null;
    return [[A, ...line, B, ...walk(R[1], L[1])], [B, ...line.slice().reverse(), A, ...walk(L[1], R[1])]];
  }
  const near = (p, q) => {                                                 // общие точки двух кусков: середина шва — там, где они сходятся
    const key = v => Math.round(v[0] * 50) + ':' + Math.round(v[1] * 50), set = new Set(q.map(key)), hit = p.filter(v => set.has(key(v)));
    if (hit.length < 5) return null;
    const x = hit.reduce((s, v) => s + v[0], 0) / hit.length, y = hit.reduce((s, v) => s + v[1], 0) / hit.length;
    return hit.reduce((a, v) => (Math.hypot(v[0] - x, v[1] - y) < Math.hypot(a[0] - x, a[1] - y) ? v : a));
  };
  function split(w, h, n, o) {
    const M = Math.min(w, h), flat = o.edge === 'cut';
    for (let go = 0; go < 60; go++) {
      const r = rnd(o.seed + go * 977), list = [outline(w, h, M * 0.012, flat ? 0 : M * 0.035, r)];
      let bad = false;
      while (list.length < n && !bad) {
        list.sort((a, b) => area(b) - area(a));
        let two = null;
        for (let i = 0; i < 24 && !two; i++) { two = tear2(list[0], r, M, flat); if (two) { const a = area(two[0]), b = area(two[1]); if (Math.min(a, b) / (a + b) < 0.36) two = null; } }
        if (two) list.splice(0, 1, ...two); else bad = true;
      }
      if (bad) continue;
      const sizes = list.map(area);
      if (Math.max(...sizes) / Math.min(...sizes) > 3.2) continue;
      list.sort((a, b) => { const p = middle(a), q = middle(b); return Math.round((p[1] / h) * 3) - Math.round((q[1] / h) * 3) || p[0] - q[0]; });
      const parts = list.map(p => { const b = box(p); return { poly: p, box: b, c: [(b[0] + b[2]) / 2, (b[1] + b[3]) / 2], nb: [], q: {} }; });
      parts.forEach((a, i) => parts.forEach((b, k) => { if (k <= i) return; const q = near(a.poly, b.poly); if (q) { a.nb.push(k); b.nb.push(i); a.q[k] = q; b.q[i] = q; } }));
      const seen = new Set([0]), go2 = [0];
      while (go2.length) for (const k of parts[go2.pop()].nb) if (!seen.has(k)) { seen.add(k); go2.push(k); }
      if (seen.size === n) return parts;
    }
    return null;
  }
  function aged(pic, o) {
    const cv = canvas(pic.width, pic.height), c = cv.getContext('2d');
    c.drawImage(pic, 0, 0);
    paper(c, cv.width, cv.height, Math.min(cv.width, cv.height), rnd(o.seed + 5));
    return cv;
  }
  function shrink(p, k) {                                                  // линия рисунка чуть внутри края: там видна сама бумага
    const n = p.length, turn = p.reduce((s, q, i) => { const e = p[(i + 1) % n]; return s + q[0] * e[1] - e[0] * q[1]; }, 0) > 0 ? 1 : -1;
    return p.map((q, i) => { const a = p[(i + n - 2) % n], b = p[(i + 2) % n], dx = b[0] - a[0], dy = b[1] - a[1], L = Math.hypot(dx, dy) || 1, v = k(i) * turn; return [q[0] - (dy / L) * v, q[1] + (dx / L) * v]; });
  }
  function piece(sheet, part, o) {
    const [x0, y0, x1, y1] = part.box, cv = canvas(x1 - x0, y1 - y0), c = cv.getContext('2d'), M = Math.min(sheet.width, sheet.height), burnt = o.edge === 'burnt', flat = o.edge === 'cut';
    const r = rnd(o.seed + Math.round(x0 * 3 + y0)), rim = part.poly.map(q => [q[0] - x0, q[1] - y0]), grain = Array.from({ length: Math.ceil(rim.length / 3) + 1 }, r);
    const inner = shrink(rim, i => M * (flat ? 0.0022 : burnt ? 0.0025 : 0.0018 + 0.0058 * grain[(i / 3) | 0]));
    c.fillStyle = under(o.edge); trace(c, rim); c.fill();
    c.save();
    trace(c, rim); c.clip(); trace(c, inner); c.clip();
    c.drawImage(sheet, -x0, -y0);
    if (!flat) dark(c, cv.width, cv.height, M * (burnt ? 0.42 : 0.34), inner, burnt);
    c.restore();
    return cv;
  }
  function whole(sheet, parts, o) {
    const cv = canvas(sheet.width, sheet.height), c = cv.getContext('2d'), M = Math.min(cv.width, cv.height), all = canvas(cv.width, cv.height), s = all.getContext('2d');
    s.lineJoin = 'round'; s.lineWidth = Math.max(1.5, M * 0.006);
    parts.forEach(p => { s.fillStyle = s.strokeStyle = '#000'; trace(s, p.poly); s.fill(); });
    s.strokeStyle = '#000'; s.lineWidth = Math.max(2, M * 0.004); parts.forEach(p => { trace(s, p.poly); s.stroke(); });
    c.drawImage(all, 0, 0);
    c.globalCompositeOperation = 'source-in'; c.drawImage(sheet, 0, 0);
    c.globalCompositeOperation = 'source-atop'; c.lineJoin = 'round';
    for (const [w, col] of o.edge === 'burnt' ? [[0.02, 'rgba(70,34,10,.16)'], [0.004, 'rgba(40,18,4,.5)']] : [[0.012, 'rgba(96,60,24,.13)'], [0.0024, 'rgba(84,50,20,.42)']]) {
      c.strokeStyle = col; c.lineWidth = Math.max(1, M * w); parts.forEach(p => { trace(c, p.poly); c.stroke(); });
    }
    return cv;
  }
  window.Tear = { scrap, split, aged, piece, whole };
})();
