/* Рисунки стилей: каждый — функция, которая возвращает SVG в миллиметрах листа. Размер листа — S.W() × S.H() (A4, Letter); задумано на 210 × 297,
   dx и dy — на сколько лист шире и выше задуманного: ими сдвигается всё, что стоит у правого и нижнего края */
(function () {
  var S = window.PrintSkins, D = S.deco, A = S.after, svg = S.svg, f = S.f;
  var mm = S.mm, over = S.over;
  function ridge(r, y, amp, step, W, H, sharp) { var p = 'M0 ' + H + 'V' + f(y), x = 0; while (x < W) { x += step * (.5 + r()); p += (sharp ? 'L' : 'L') + f(Math.min(x, W)) + ' ' + f(y + (r() - .5) * amp * 2); } return p + 'V' + H + 'Z'; }

  /* ---- Созвездие ---- */
  D.night = function (flow) {
    var W = S.W(), H = S.H(), dx = W - 210, dy = H - 297, r = S.rnd(flow ? 77 : 41), s = '', i;
    for (i = 0; i < 260; i++) { var y = Math.pow(r(), 1.5) * 270, o = .15 + r() * .6; s += '<circle cx="' + f(r() * W) + '" cy="' + f(y) + '" r="' + f(.08 + Math.pow(r(), 4) * .42) + '" opacity="' + f(o * (y > 90 ? .55 : 1)) + '"/>'; }
    var orb = flow ? '' : '<g data-d="orbit" data-mv><g transform="translate(' + f(dx) + ' 0)"><g fill="none" stroke="var(--accent)" stroke-width=".18" opacity=".55"><circle cx="173" cy="34" r="27"/><circle cx="173" cy="34" r="36" stroke-dasharray=".5 1.4"/><circle cx="173" cy="34" r="52" opacity=".6"/></g>' +
      '<g fill="var(--accent)"><circle cx="149.6" cy="20.5" r="1.1"/><circle cx="204" cy="52.2" r=".8"/><circle cx="123" cy="48" r=".7" opacity=".8"/></g></g></g>';
    var tower = '<g data-d="tower" data-mv><g transform="translate(62 ' + f(113.6 + dy) + ') scale(.6)"><path d="M150 279v-14l-1.2-.6v-3l1 .5v-1.6l1 .4v1.6l1 .3v-9l2-6 2 6v9l1-.3v-1.6l1-.4v1.6l1-.5v3l-1.2.6v14zM163 280v-9l1.6-4.5 1.6 4.5v9z" fill="var(--hill2)"/><path d="M153.6 257h.8v1.7h-.8zM153.6 263h.8v1.7h-.8z" fill="var(--accent)"/></g></g>';
    var hills = '<path data-d="hills" d="' + ridge(S.rnd(9), 272 + dy, 7, 13, W, H) + '" fill="var(--hill1)"/>' + tower + '<path data-d="hills" d="' + ridge(S.rnd(23), 280 + dy, 4.5, 9, W, H) + '" fill="var(--hill2)"/><path data-d="hills" d="' + ridge(S.rnd(5), 288.5 + dy, 1.6, 5, W, H) + '" fill="var(--hill3)"/>';
    return svg('sky', '<g fill="var(--star)" data-d="stars">' + s + '</g>' + orb + hills);
  };
  A.night = function (sheet) {
    var p = sheet.querySelector('.p1'), band = p.querySelector('.band'); p.querySelectorAll('.star,.link').forEach(function (e) { e.remove(); });
    var pts = [].map.call(p.querySelectorAll('.abil'), function (a) {
      var s = +a.style.getPropertyValue('--score'), k = Math.max(.34, Math.min(1.25, (s - 5) / 13)), t = document.createElement('div');
      t.innerHTML = '<svg class="star" viewBox="-50 -50 100 100"><circle r="' + f(16 * k) + '" fill="var(--accent)" opacity=".16"/><circle r="' + f(9 * k) + '" fill="var(--accent)" opacity=".35"/><path transform="scale(' + f(k) + ')" d="M0-44Q3-6 44 0 6 3 0 44-3 6-44 0-6-3 0-44z" fill="var(--accent)"/><circle r="' + f(4.5 * k) + '" fill="var(--star)"/></svg>';
      a.insertBefore(t.firstChild, a.firstChild); var m = mm(a.firstChild, p); return [m.x + m.w / 2, m.y + m.h / 2];
    });
    var d = pts.map(function (q, i) { return (i ? 'L' : 'M') + f(q[0]) + ' ' + f(q[1]); }).join('');
    p.querySelector('.deco').insertAdjacentHTML('beforeend', svg('link', '<path data-d="link" d="' + d + '" fill="none" stroke="var(--accent)" stroke-width=".25" opacity=".7"/>'));
  };
  /* ---- Рукопись ---- */
  function ivy(x, y, a, k, c) { return '<g transform="translate(' + f(x) + ' ' + f(y) + ') rotate(' + f(a) + ') scale(' + f(k) + ')"><path d="M0 0C-1.6-.4-2.4-1.5-2-2.9-1.2-2.5-.9-2.7-1-3.6-.8-4.6-.2-5.2 0-5.8.2-5.2.8-4.6 1-3.6.9-2.7 1.2-2.5 2-2.9 2.4-1.5 1.6-.4 0 0z" fill="' + c + '" stroke="#2b1d12" stroke-width=".22"/></g>'; }
  function spray(x0, y0, dx, dy, len, seed, amp) {      // стебель волной, на каждом изгибе — завиток с листьями и золотыми бусинами
    var r = S.rnd(seed), s = '', st = 'M' + f(x0) + ' ' + f(y0), n = Math.round(len / 9), step = len / n, cols = ['#1f4482', '#a3221c', '#c8962e', '#3f6b3a'];
    for (var i = 1; i <= n; i++) {
      var side = i % 2 ? 1 : -1, px = x0 + dx * step * i, py = y0 + dy * step * i, mx = x0 + dx * step * (i - .5) + dy * side * amp, my = y0 + dy * step * (i - .5) + dx * side * amp;
      st += 'Q' + f(mx + dy * side * amp * .6) + ' ' + f(my + dx * side * amp * .6) + ' ' + f(px) + ' ' + f(py);
      var ang = Math.atan2(dx * side, -dy * side) * 0 + (dx ? (side > 0 ? 180 : 0) : (side > 0 ? 90 : -90)), bx = mx, by = my, k = .62 + r() * .3;
      s += ivy(bx, by, ang - 38, k, cols[i % 4]) + ivy(bx, by, ang + 34, k * .86, cols[(i + 2) % 4]);
      var gx = px + dy * -side * 2.2, gy = py + dx * -side * 2.2;
      s += '<path d="M' + f(px) + ' ' + f(py) + 'L' + f(gx) + ' ' + f(gy) + '" stroke="#2b1d12" stroke-width=".18"/><circle cx="' + f(gx) + '" cy="' + f(gy) + '" r=".8" fill="#c8962e" stroke="#2b1d12" stroke-width=".18"/>';
      s += '<path d="M' + f(px) + ' ' + f(py) + 'q' + f(dx * 2 + dy * side) + ' ' + f(dy * 2 + dx * side) + ' ' + f(dx * 1.2 + dy * side * 2.6) + ' ' + f(dy * 1.2 + dx * side * 2.6) + '" fill="none" stroke="#2b1d12" stroke-width=".18"/>';
    }
    return '<path d="' + st + '" fill="none" stroke="#2b1d12" stroke-width=".55"/><path d="' + st + '" fill="none" stroke="#c8962e" stroke-width=".22"/>' + s;
  }
  D.codex = function (flow) {
    var x = flow ? 14 : 43, E = S.H() - 16, R = S.W() - 14, s = '', y = 16, i = 0, c = ['#a3221c', '#1f4482'], hs = [34, 22, 46, 30, 26, 40, 24, 43];
    while (y < E) { var h = Math.min(hs[i % 8], E - y); s += '<rect x="' + x + '" y="' + f(y) + '" width="2.6" height="' + f(h) + '" fill="' + c[i % 2] + '"/><path d="M' + (x + 1.3) + ' ' + f(y + 1.5) + 'v' + f(h - 3) + '" stroke="#f7e7bd" stroke-width=".22" stroke-dasharray="1.6 1"/>'; y += h; if (y < E) { s += '<path d="M' + (x - 1.2) + ' ' + f(y) + 'l2.5-2 2.5 2-2.5 2z" fill="#c8962e" stroke="#2b1d12" stroke-width=".25"/>'; } i++; }
    s = '<g data-d="bar"><rect x="' + (x - .7) + '" y="15.3" width="4" height="' + f(E - 14.6) + '" fill="#c8962e" stroke="#2b1d12" stroke-width=".3"/>' + s + '</g>';
    return svg('vine', s + '<g data-d="vine">' + spray(x + 1.3, 15.3, 1, 0, R - x, 11, 2.3) + spray(x + 1.3, E + .7, 1, 0, R - x, 29, 2.3) + spray(x + 1.3, 15.3, -1, 0, x - 8, 7, 1.8) + spray(x + 1.3, E + .7, -1, 0, x - 8, 5, 1.8) + '</g>');
  };

  /* ---- Газета ---- */
  A.gazette = function (sheet) {
    var p = sheet.querySelector('.p1'), n = p.querySelector('.name'), k = p.querySelector('.kicker'), size = 66;
    k.dataset.l = p.querySelector('.foot').textContent.split(' · ')[0]; k.dataset.r = p.querySelector('.foot').textContent.split(' · ')[2] || '';
    do { n.style.setProperty('--mast', size + 'pt'); size -= 1; } while (n.scrollWidth > n.clientWidth + 1 && size > 18);
  };

  /* ---- Чертёж ---- */
  D.blueprint = function (flow) {
    var c = 'var(--strong)', dy = f(S.H() - 297), low = ' transform="translate(0 ' + dy + ')"', s = '<path data-d="grid" d="' + S.grid(20, 5, 5) + '" stroke="var(--grid)" stroke-width=".1"/><g class="gostframe" fill="none" stroke="' + c + '"><path d="M20 5H' + f(S.W() - 5) + 'V' + f(S.H() - 5) + 'H20z" stroke-width=".6"/><path data-d="side"' + low + ' d="M8 147V292M13 147V292M8 147H20M8 182H20M8 207H20M8 232H20M8 267H20M8 292H20" stroke-width=".35"/><path data-d="side" d="M8 5V65M13 5V65M8 5H20M8 65H20" stroke-width=".35"/></g>';
    s += '<g data-d="side"' + low + ' fill="var(--muted)" font-family="Jura" font-weight="600" font-size="2.6" text-anchor="middle">' + [['Инв. №', 279.5], ['Подпись и дата', 249.5], ['Взамен №', 219.5], ['Проверил Мастер', 164.5]].map(function (t) { return '<text transform="translate(11.4 ' + t[1] + ') rotate(-90)">' + t[0] + '</text>'; }).join('') + '</g>';
    return svg('gost', s);
  };
  A.blueprint = function (sheet) {
    var p = sheet.querySelector('.p1'), foot = p.querySelector('.foot').textContent.split(' · '), k = p.querySelector('.kicker'), m = p.querySelector('.medal'), pages = sheet.querySelectorAll('.page').length;
    k.dataset.r = 'Лист 1, листов ' + pages; p.querySelectorAll('.lead').forEach(function (e) { e.remove(); }); if (!m || m.hidden) return;
    var q = mm(m, p), s = '<g data-d="leads">', aim = [[.3, .2], [.12, .52], [.24, .84], [.7, .2], [.88, .52], [.76, .84]];
    p.querySelectorAll('.abil').forEach(function (a, i) {
      var b = mm(a, p), left = i < 3, y = b.y + b.h / 2, x0 = left ? b.x + b.w + 1.5 : b.x - 1.5, tx = q.x + q.w * aim[i][0], ty = q.y + q.h * aim[i][1], kx = left ? q.x - 5 : q.x + q.w + 5;
      s += '<path d="M' + f(x0) + ' ' + f(y) + 'H' + f(kx) + 'L' + f(tx) + ' ' + f(ty) + '"/><circle cx="' + f(tx) + '" cy="' + f(ty) + '" r=".7" fill="var(--accent2)" stroke="none"/>';
    });
    var L = q.x, Rr = q.x + q.w, T = q.y, B = q.y + q.h;
    s += '</g><g data-d="axis" stroke="var(--muted)" stroke-width=".2"><path d="M' + f(L + q.w / 2) + ' ' + f(T - 3) + 'V' + f(B + 3) + 'M' + f(L - 3) + ' ' + f(T + q.h / 2) + 'H' + f(Rr + 3) + '" stroke-dasharray="5 1 1 1"/></g>';
    m.insertAdjacentHTML('afterend', '<svg class="lead" style="position:absolute;inset:0;width:100%;height:100%;pointer-events:none" viewBox="0 0 ' + S.W() + ' ' + S.H() + '"><g fill="none" stroke="var(--accent2)" stroke-width=".28">' + s + '</g></svg>');
  };
  /* ---- Личное дело ---- */
  D.dossier = function (flow) {
    var W = S.W(), H = S.H(), sheet = 'M9 11.5H' + f(W - 8) + 'V' + f(H - 7.5) + 'H9z', s = '<path d="M5 9H' + (flow ? 60 : 20) + 'l3-5h62l3 5H' + f(W - 5) + 'V' + f(H - 5) + 'H5z" fill="#dcc49a" stroke="#a58a5c" stroke-width=".3"/>' +
      '<path d="' + sheet + '" fill="#f7f3e8"/><path d="' + sheet + '" fill="none" stroke="#c9bfa8" stroke-width=".25"/>';
    [40, 120, H - 119, H - 39].forEach(function (y) { s += '<circle data-d="holes" cx="14.4" cy="' + y + '" r="2.4" fill="#dcc49a" stroke="#b9a67f" stroke-width=".25"/>'; });
    var t = '<text x="' + (flow ? 94 : 54) + '" y="8.6" font-family="PT Mono" font-size="3.4" text-anchor="middle" fill="#4a3c20">' + (flow ? 'Приложение' : 'Личное дело') + '</text>';
    return svg('folder', s + t);
  };
  A.dossier = function (sheet) {
    var p = sheet.querySelector('.p1'), m = p.querySelector('.medal'), lvl = p.querySelector('.medal-lvl').textContent.trim(), arc = p.querySelector('.kicker').textContent.trim().slice(0, 44);
    p.querySelectorAll('.stamp').forEach(function (e) { e.remove(); });
    if (m) m.classList.add('photo'); var q = m && !m.hidden ? mm(m, p) : null;      // скрепка — у правого края снимка, лица не касается
    var clip = q ? '<g data-d="clip" data-mv><path d="M' + f(q.x + q.w - 10) + ' ' + f(q.y - 5) + 'h11v23h-11z" fill="transparent"/><g transform="translate(' + f(q.x + q.w - 5.6) + ' ' + f(q.y - 5) + ') rotate(9)" fill="none" stroke-linecap="round"><path d="M0 13V3.2a2.6 2.6 0 0 1 5.2 0V16a4 4 0 0 1-8 0V4" stroke="#6f757c" stroke-width=".9"/><path d="M0 13V3.2a2.6 2.6 0 0 1 5.2 0V16a4 4 0 0 1-8 0V4" stroke="#c9ced3" stroke-width=".32"/></g></g>' : '';
    var st = '<g data-d="stamp" data-mv><circle cx="150" cy="54.5" r="14.6" fill="transparent"/><g transform="translate(150 54.5) rotate(-13)" fill="none" stroke="var(--stamp)" opacity=".82"><circle r="14.6" stroke-width=".75"/><circle r="13.6" stroke-width=".25"/><circle r="8.8" stroke-width=".3"/><path id="arcT" d="M-10.4 0A10.4 10.4 0 0 1 10.4 0" stroke="none"/><path id="arcB" d="M-12.2 0A12.2 12.2 0 0 0 12.2 0" stroke="none"/>' +
      '<g fill="var(--stamp)" stroke="none" font-family="PT Sans" font-weight="700"><text font-size="2.5" text-anchor="middle"><textPath href="#arcT" startOffset="50%" textLength="' + Math.min(30, arc.length * 1.5) + '" lengthAdjust="spacingAndGlyphs">' + arc + '</textPath></text><text font-size="2.5" text-anchor="middle"><textPath href="#arcB" startOffset="50%">лист героя</textPath></text><text y="1.6" font-size="8.4" text-anchor="middle" font-family="PT Mono">' + lvl + '</text><text y="5" font-size="2.6" text-anchor="middle">уровень</text></g></g></g>';
    over(p, 'stamp', st, 'mix-blend-mode:multiply'); over(p, 'stamp', clip);
  };

  /* ---- Витраж ---- */
  var GL = ['#2f5fa8', '#c23a35', '#e2a62d', '#3c8a5b', '#6a4a9c', '#2f8f9d', '#d97a2b'], PALE = ['#dbe6f7', '#fbdcd8', '#fdebc0', '#d7eedd', '#e6dcf3', '#d3edf0'], LEAD = '#1a1820';
  function P(a, r, cx, cy) { return f(cx + Math.sin(a) * r) + ' ' + f(cy - Math.cos(a) * r); }
  D.rose = function (flow) {
    var W = S.W(), H = S.H(), w = (W - 22) / 24, h = (H - 22) / 35, s = '', i, a;
    if (flow) {
      var pane = function (x, y, w, h, n) { return '<rect x="' + f(x) + '" y="' + f(y) + '" width="' + f(w) + '" height="' + f(h) + '" fill="' + GL[(n * 3 + (n % 2)) % 7] + '"/>'; };
      for (i = 0; i < 24; i++) s += pane(11 + i * w, 6, w, 5, i) + pane(11 + i * w, H - 11, w, 5, i + 2);
      for (i = 0; i < 35; i++) s += pane(6, 11 + i * h, 5, h, i + 4) + pane(W - 11, 11 + i * h, 5, h, i + 1);
      [[6, 6], [W - 11, 6], [6, H - 11], [W - 11, H - 11]].forEach(function (c) { s += '<rect x="' + f(c[0]) + '" y="' + f(c[1]) + '" width="5" height="5" fill="#f2c14e"/>'; });
      return svg('glass', '<g data-d="mosaic"><g stroke="' + LEAD + '" stroke-width=".7" stroke-linejoin="round">' + s + '</g><path d="M6 6H' + f(W - 6) + 'V' + f(H - 6) + 'H6zM11 11H' + f(W - 11) + 'V' + f(H - 11) + 'H11z" fill="none" stroke="' + LEAD + '" stroke-width="1.3"/></g>');
    }
    var cx = f(W / 2), cy = 58, pi = Math.PI;
    s += '<circle cx="' + cx + '" cy="58" r="50.5" fill="#f2c14e" stroke-width="1.6"/>';
    for (i = 0; i < 36; i++) { a = i * pi / 18; s += '<path d="M' + P(a, 50.5, cx, cy) + 'L' + P(a, 45.5, cx, cy) + 'A45.5 45.5 0 0 1 ' + P(a + pi / 18, 45.5, cx, cy) + 'L' + P(a + pi / 18, 50.5, cx, cy) + 'A50.5 50.5 0 0 0 ' + P(a, 50.5, cx, cy) + 'z" fill="' + GL[(i * 3 + (i % 2)) % 7] + '" stroke-width=".7"/>'; }
    for (i = 0; i < 6; i++) { a = i * pi / 3;                                                       // между лепестками — тёмное стекло клином
      var m = a + pi / 6; s += '<path d="M' + P(a, 45.5, cx, cy) + 'A45.5 45.5 0 0 1 ' + P(a + pi / 3, 45.5, cx, cy) + 'L' + P(m, 19, cx, cy) + 'z" fill="' + GL[i] + '" stroke-width=".9"/><path d="M' + P(m - .17, 44.4, cx, cy) + 'L' + P(m, 33, cx, cy) + 'L' + P(m + .17, 44.4, cx, cy) + 'z" fill="' + GL[(i + 3) % 7] + '" stroke-width=".7"/>'; }
    for (i = 0; i < 6; i++) { a = i * pi / 3; var c = P(a, 32.6, cx, cy).split(' '); s += '<ellipse cx="' + c[0] + '" cy="' + c[1] + '" rx="12.4" ry="13.4" transform="rotate(' + (i * 60) + ' ' + c[0] + ' ' + c[1] + ')" fill="' + PALE[i] + '" stroke-width="1.3"/>'; }
    s += '<circle cx="' + cx + '" cy="58" r="20.5" fill="' + LEAD + '" stroke="none"/>';
    return svg('glass', '<g stroke="' + LEAD + '" stroke-linejoin="round">' + s + '</g>');
  };
  A.rose = function (sheet) {
    var p = sheet.querySelector('.p1'), side = p.querySelector('.side'); if (!side) { side = document.createElement('div'); side.className = 'side'; p.querySelector('.band').appendChild(side); p.querySelectorAll('.trio .stat').forEach(function (e) { side.appendChild(e); }); p.querySelectorAll('.band-side .pill').forEach(function (e) { side.appendChild(e); }); var t = p.querySelector('.trio'); if (t) t.remove(); }
    p.querySelectorAll('.lancet').forEach(function (e) { e.remove(); });
    p.querySelectorAll('.col').forEach(function (c, i) {
      var m = mm(c, p), w = m.w, h = m.h, A0 = 'M.7 ' + f(h - .7) + 'V9Q' + f(w * .2) + ' 3.2 ' + f(w / 2) + ' .7Q' + f(w * .8) + ' 3.2 ' + f(w - .7) + ' 9V' + f(h - .7) + 'z', col = GL[[0, 1, 3][i]], pal = ['#f3f7fd', '#fffaf0', '#f4faf5'][i];
      var tri = '<path d="M.7 9V.7H' + f(w / 2) + 'Q' + f(w * .2) + ' 3.2 .7 9z" fill="' + col + '"/><path d="M' + f(w - .7) + ' 9V.7H' + f(w / 2) + 'Q' + f(w * .8) + ' 3.2 ' + f(w - .7) + ' 9z" fill="' + GL[[2, 4, 2][i]] + '"/>';
      c.insertAdjacentHTML('afterbegin', '<svg class="lancet" viewBox="0 0 ' + f(w) + ' ' + f(h) + '" preserveAspectRatio="none"><g data-d="lancet" stroke="' + LEAD + '" stroke-width="1.1" stroke-linejoin="round"><path d="' + A0 + '" fill="' + (S.isOff(S.state)('pane') ? 'none' : pal) + '"/>' + tri + '</g></svg>');
    });
  };
})();
