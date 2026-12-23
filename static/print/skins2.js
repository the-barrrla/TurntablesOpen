/* Рисунки стилей, часть вторая: морская карта, вышивка, ар-деко, походный дневник */
(function () {
  var S = window.PrintSkins, D = S.deco, A = S.after, svg = S.svg, f = S.f, mm = S.mm;
  var add = S.over, clear = S.wipe;

  /* ---- Морская карта ---- */
  function blob(r0, seed, wob) {
    var r = S.rnd(seed), n = 14, i, q = [], d = '';
    for (i = 0; i < n; i++) { var a = i * 2 * Math.PI / n, k = r0 * (1 + (r() - .5) * wob); q.push([Math.cos(a) * k * 1.12, Math.sin(a) * k]); }
    function mid(i) { var a = q[i % n], b = q[(i + 1) % n]; return f((a[0] + b[0]) / 2) + ' ' + f((a[1] + b[1]) / 2); }
    d = 'M' + mid(0); for (i = 1; i <= n; i++) d += 'Q' + f(q[i % n][0]) + ' ' + f(q[i % n][1]) + ' ' + mid(i);
    return d + 'z';
  }
  function rose(R) {
    var s = '<g stroke="var(--ink)" stroke-width=".18" stroke-linejoin="round"><circle r="' + f(R * .74) + '" fill="none"/><circle r="' + f(R * .7) + '" fill="none"/>', i;
    for (i = 0; i < 32; i++) s += '<path d="M0 -' + f(R * .7) + 'V-' + f(R * .74) + '" transform="rotate(' + i * 11.25 + ')"/>';
    function star(n, off, len, w, c) { for (var j = 0; j < n; j++) { var t = 'transform="rotate(' + (off + j * 360 / n) + ')"'; s += '<path ' + t + ' d="M0 0L-' + f(w) + ' -' + f(w) + ' 0 -' + f(len) + 'z" fill="var(--land)"/><path ' + t + ' d="M0 0L' + f(w) + ' -' + f(w) + ' 0 -' + f(len) + 'z" fill="' + c + '"/>'; } }
    star(8, 22.5, R * .5, R * .055, 'var(--muted)'); star(4, 45, R * .68, R * .09, 'var(--accent)'); star(4, 0, R * .96, R * .125, 'var(--accent2)');
    return s + '<circle r="' + f(R * .06) + '" fill="var(--land)"/></g>';
  }
  D.chart = function () {
    var s = '', i, W = S.W(), H = S.H(), a = 6, b = 9, inn = 'M10.2 10.2H' + f(W - 10.2) + 'V' + f(H - 10.2) + 'H10.2z', k = '', w = (W - 2 * b) / 18, h = (H - 2 * b) / 26;
    for (i = 1; i < 18; i += 2) k += 'M' + f(b + i * w) + ' ' + a + 'h' + f(w) + 'v3h-' + f(w) + 'zM' + f(b + i * w) + ' ' + f(H - b) + 'h' + f(w) + 'v3h-' + f(w) + 'z';
    for (i = 1; i < 26; i += 2) k += 'M' + a + ' ' + f(b + i * h) + 'v' + f(h) + 'h3v-' + f(h) + 'zM' + f(W - b) + ' ' + f(b + i * h) + 'v' + f(h) + 'h3v-' + f(h) + 'z';
    [[W - 24, 58], [28, H - 47]].forEach(function (c) { for (var j = 0; j < 32; j++) { var t = j * Math.PI / 16; s += 'M' + f(c[0]) + ' ' + f(c[1]) + 'L' + f(c[0] + Math.cos(t) * 420) + ' ' + f(c[1] + Math.sin(t) * 420); } });
    return svg('rhumb', '<defs><clipPath id="mapin"><path d="' + inn + '"/></clipPath></defs><path data-d="rhumb" clip-path="url(#mapin)" d="' + s + '" stroke="var(--accent)" stroke-width=".12" opacity=".2" fill="none"/><g data-d="mapframe"><path d="' + k + '" fill="var(--ink)"/><path d="M6 6H' + f(W - 6) + 'V' + f(H - 6) + 'H6zM9 9H' + f(W - 9) + 'V' + f(H - 9) + 'H9z' + inn + '" fill="none" stroke="var(--ink)" stroke-width=".3"/></g>');
  };
  A.chart = function (sheet) {
    var p = sheet.querySelector('.p1'), band = mm(p.querySelector('.band'), p), s, route = [], best = null, isl = '', wav = '', X = f(S.W() - 10.2); clear(p, 'isles');
    var y0 = band.y - 1.5, y1 = band.y + band.h + 1.5;
    s = '<path d="M10.2 ' + f(y0) + 'H' + X + 'V' + f(y1) + 'H10.2z" fill="var(--sea)"/>';
    for (var wy = y0 + 3; wy < y1 - 1; wy += 4.4) for (var wx = 14 + (wy * 7 % 9); wx < X - 5; wx += 11.5) wav += 'M' + f(wx) + ' ' + f(wy) + 'q1-.9 2 0t2 0';
    s += '<path data-d="waves" d="' + wav + '" fill="none" stroke="var(--accent)" stroke-width=".16" opacity=".45"/>';
    p.querySelectorAll('.abil').forEach(function (a, i) {
      var m = mm(a, p), cx = m.x + m.w / 2, cy = m.y + m.h / 2, sc = +a.style.getPropertyValue('--score'), rings = Math.max(0, +a.dataset.mod), R = 9.6 + Math.min(rings, 5) * .55, seed = 100 + i * 37; route.push([cx, cy]);
      if (!best || sc > best.sc) best = {sc: sc, x: cx, y: cy, R: R};
      isl += '<g transform="translate(' + f(cx) + ' ' + f(cy) + ')"><path d="' + blob(R + 1.9, seed, .2) + '" fill="var(--deep)" opacity=".75"/><path d="' + blob(R + .9, seed, .2) + '" fill="none" stroke="var(--accent)" stroke-width=".16"/><path d="' + blob(R, seed, .2) + '" fill="var(--land)" stroke="var(--ink)" stroke-width=".38"/>';
      for (var j = 1; j <= Math.min(rings, 5); j++) isl += '<path d="' + blob(R - j * .8, seed, .2) + '" fill="none" stroke="#a98343" stroke-width=".2"/>';
      isl += '</g>';
    });
    var d = 'M' + f(route[0][0]) + ' ' + f(route[0][1]); route.slice(1).forEach(function (q, i) { var o = route[i], mx = (o[0] + q[0]) / 2; d += 'C' + f(mx) + ' ' + f(o[1]) + ' ' + f(mx) + ' ' + f(q[1]) + ' ' + f(q[0]) + ' ' + f(q[1]); });
    s += '<path data-d="route" d="' + d + '" fill="none" stroke="var(--accent2)" stroke-width=".55" stroke-dasharray="1.8 1.1"/>' + isl;
    if (best) s += '<path data-d="cross" data-mv d="M' + f(best.x - 1) + ' ' + f(best.y - best.R - 4.4) + 'l3 3m0-3l-3 3" stroke="var(--accent2)" stroke-width=".9" stroke-linecap="round"/>';
    s += '<path d="M10.2 ' + f(y0) + 'H' + X + 'M10.2 ' + f(y1) + 'H' + X + '" stroke="var(--ink)" stroke-width=".3"/>';
    p.querySelector('.deco').insertAdjacentHTML('beforeend', svg('isles', s));
    var v = p.querySelector('.vig'); if (v) v.innerHTML = v.offsetHeight < 60 ? '' : '<svg viewBox="-22 -22 44 44" style="width:100%;height:100%;display:block;overflow:visible"><g data-d="compass" data-mv>' + rose(20) + '</g></svg>';
  };

  /* ---- Вышивка ---- */
  var STAR = ['...X.....X...', '...XX...XX...', '...XXX.XXX...', 'XXXXXX.XXXXXX', '.XXXXX.XXXXX.', '..XXXX.XXXX..', '......O......', '..XXXX.XXXX..', '.XXXXX.XXXXX.', 'XXXXXX.XXXXXX', '...XXX.XXX...', '...XX...XX...', '...X.....X...'];
  function crosses(cells, c, col) {
    var d = ''; cells.forEach(function (q) { d += 'M' + f(q[0] + c * .1) + ' ' + f(q[1] + c * .1) + 'l' + f(c * .8) + ' ' + f(c * .8) + 'm0 ' + f(-c * .8) + 'l' + f(-c * .8) + ' ' + f(c * .8); });
    return '<path d="' + d + '" stroke="' + col + '" stroke-width="' + f(c * .42) + '" fill="none"/>';
  }
  S.crosses = crosses;
  function stitchBand(y, c, x1, x2) {                       // восьмилепестковая роза и ромб по очереди
    var red = [], blk = [], N = Math.floor((x2 - x1) / c), T = 28, x0 = x1 + (x2 - x1 - N * c) / 2, i, j;
    for (i = 0; i < N; i++) {
      var X = x0 + i * c, u = (((i - Math.floor(N / 2)) % T) + T) % T;       // 0 — центр розы, 14 — центр ромба
      if (i % 2) { red.push([X, y]); red.push([X, y + 16 * c]); }
      for (j = 0; j < 13; j++) {
        var Y = y + (j + 2) * c, x = u <= 6 ? u + 6 : (u >= T - 6 ? u - T + 6 : -1);
        if (x >= 0) { var ch = STAR[j][x]; if (ch === 'X') red.push([X, Y]); if (ch === 'O') blk.push([X, Y]); continue; }
        var dx = Math.abs(u - 14), dy = Math.abs(j - 6), dd = dx + dy;
        if (dd === 6 || dd === 5) red.push([X, Y]); else if (dd === 3 || dd === 0) blk.push([X, Y]); else if (dd >= 11 && dx >= 5) red.push([X, Y]);
      }
    }
    return crosses(red, c, 'var(--accent)') + crosses(blk, c, 'var(--ink)');
  }
  D.stitch = function () {
    var c = .96, W = S.W(), H = S.H(), s = '<path data-d="weave" d="' + S.grid(.15, .15, .6) + '" stroke="#786450" stroke-opacity=".05" stroke-width=".3"/><g data-d="ribbons">' + stitchBand(3.5, c, 3, W - 3) + stitchBand(H - 3.5 - 17 * c, c, 3, W - 3) + '</g>', red = [], blk = [], i, y;
    for (y = 21.4, i = 0; y < H - 22; y += c, i++) { var z = Math.abs(i % 8 - 4); [3, W - 3 - 5 * c].forEach(function (x) { red.push([x + z * c, y]); if (i % 8 === 0) blk.push([x + c, y]); if (i % 8 === 4) blk.push([x + 3 * c, y]); }); }
    return svg('stitches', s + '<g data-d="sides">' + crosses(red, c, 'var(--accent)') + crosses(blk, c, 'var(--ink)') + '</g>');
  };
  A.stitch = function (sheet) {
    var p = sheet.querySelector('.p1'), c = 1.07, red = [], blk = [], fr = [], fb = [], n = 14; clear(p, 'ribbon');
    p.querySelectorAll('.abil').forEach(function (a, i) {
      var m = mm(a, p), cx = m.x + m.w / 2, cy = m.y + m.h / 2;
      for (var x = -n; x <= n; x++) for (var y = -n; y <= n; y++) {
        var d = Math.abs(x) + Math.abs(y), X = cx + x * c - c / 2, Y = cy + y * c - c / 2;
        if (d === n || d === n - 1) red.push([X, Y]); else if (d === n - 3 && (x + y + 40) % 2 === 0) blk.push([X, Y]);
      }
      if (i < 5) [-1, 1].forEach(function (side) {            // между ромбами — маленький крестоцвет
        for (x = -4; x <= 4; x++) for (y = -4; y <= 4; y++) { d = Math.abs(x) + Math.abs(y); var q = [cx + 15 + x * c - c / 2, cy + side * 10.2 + y * c - c / 2]; if (d === 4 || d === 3 && x && y) fr.push(q); else if (d <= 1) fb.push(q); }
      });
    });
    p.querySelector('.deco').insertAdjacentHTML('beforeend', svg('ribbon', crosses(red, c, 'var(--accent)') + crosses(blk, c, 'var(--ink)') + '<g data-d="flowers">' + crosses(fr, c, 'var(--accent)') + crosses(fb, c, 'var(--ink)') + '</g>'));
  };

  /* ---- Ар-деко ---- */
  D.deco = function (flow) {
    var W = S.W(), y = f(S.H() - 10.6), m = W / 2, g = 'var(--gold)', s = '', i, foot = '<path data-d="base" d="M13 ' + y + 'H' + f(m - 31) + 'M' + f(m + 31) + ' ' + y + 'H' + f(W - 13) + '" stroke="var(--accent)" stroke-width=".3"/>';
    if (flow) return svg('fan', '<path d="M0 0H' + W + 'V25H0z" fill="var(--night)"/><path d="M0 26.2H' + W + '" stroke="var(--accent)" stroke-width=".8"/><path d="M0 27.7H' + W + '" stroke="var(--accent)" stroke-width=".25"/><path d="M8 14.5H40l3-3 3 3-3 3-3-3M' + f(W - 8) + ' 14.5H' + f(W - 40) + 'l-3-3-3 3 3 3 3-3" fill="none" stroke="' + g + '" stroke-width=".4"/>' + foot);
    for (i = -12; i <= 12; i++) { var a = i * Math.PI / 24 - Math.PI / 128, b = a + Math.PI / 64; s += '<path d="M' + f(m) + ' 74L' + f(m + Math.sin(a) * 190) + ' ' + f(74 - Math.cos(a) * 190) + 'L' + f(m + Math.sin(b) * 190) + ' ' + f(74 - Math.cos(b) * 190) + 'z"/>'; }
    return svg('fan', '<defs><clipPath id="dtop"><path d="M0 0H' + W + 'V75H0z"/></clipPath><radialGradient id="dg" gradientUnits="userSpaceOnUse" cx="' + f(m) + '" cy="74" r="110"><stop offset="0" stop-color="#d9b25c" stop-opacity=".75"/><stop offset=".6" stop-color="#d9b25c" stop-opacity=".22"/><stop offset="1" stop-color="#d9b25c" stop-opacity=".05"/></radialGradient></defs><path d="M0 0H' + W + 'V107H0z" fill="var(--night)"/><g data-d="rays" clip-path="url(#dtop)" fill="url(#dg)">' + s + '</g><path d="M0 75H' + W + '" stroke="' + g + '" stroke-width=".7"/><path d="M0 108.3H' + W + '" stroke="var(--accent)" stroke-width=".9"/><path d="M0 110H' + W + '" stroke="var(--accent)" stroke-width=".25"/>' + foot);
  };
  S.pre.deco = function (sheet) {                          // КД, скорость и бонусы — одной строкой под шапкой
    var p = sheet.querySelector('.p1'), side = document.createElement('div'); side.className = 'side'; p.insertBefore(side, p.querySelector('.cols'));
    p.querySelectorAll('.trio .stat, .band-side .pill').forEach(function (e) { side.appendChild(e); }); p.querySelector('.trio').remove(); p.querySelector('.band-side').remove();
    [].slice.call(side.querySelectorAll('.stat')).reverse().forEach(function (e) { side.prepend(e); });
  };

  /* ---- Походный дневник ---- */
  function hand(cx, cy, rx, ry, seed) {                       // круг от руки: чуть больше оборота, концы не сходятся
    var r = S.rnd(seed), q = [], n = 26, i, o; for (i = 0; i <= n + 3; i++) { var a = -1.9 + i * 2 * Math.PI / n, k = 1 + (r() - .5) * .07 + i * .0025; q.push([cx + Math.cos(a) * rx * k, cy + Math.sin(a) * ry * k]); }
    o = 'M' + f(q[0][0]) + ' ' + f(q[0][1]); for (i = 1; i < q.length - 1; i++) o += 'Q' + f(q[i][0]) + ' ' + f(q[i][1]) + ' ' + f((q[i][0] + q[i + 1][0]) / 2) + ' ' + f((q[i][1] + q[i + 1][1]) / 2); return o;
  }
  D.field = function () {
    var s = ''; for (var y = 14; y < S.H() - 7; y += 9.6) s += '<circle cx="6.5" cy="' + f(y) + '" r="2" fill="#3b342c" opacity=".82"/><path d="M-1 ' + f(y - 1.4) + 'C2 ' + f(y - 4.4) + ' 6 ' + f(y - 4) + ' 6.7 ' + f(y) + '" stroke="#9aa0a8" stroke-width="1" fill="none"/><path d="M-1 ' + f(y - 1.7) + 'C2 ' + f(y - 4.7) + ' 6 ' + f(y - 4.3) + ' 6.7 ' + f(y - .3) + '" stroke="#e6e9ec" stroke-width=".3" fill="none"/>';
    return svg('spiral', '<path data-d="grid" d="' + S.grid(0, 0, 5) + '" stroke="#5a8cc8" stroke-opacity=".26" stroke-width=".13"/><g data-d="spiral">' + s + '</g>');
  };
  A.field = function (sheet) {
    var p = sheet.querySelector('.p1'), s = '', q; clear(p, 'pen-l');
    p.querySelectorAll('.abil').forEach(function (a, i) {
      var m = mm(a.querySelector('b'), p), cx = m.x + m.w / 2, cy = m.y + m.h / 2, hot = +a.dataset.mod >= 3;
      s += '<path d="' + hand(cx, cy, 10, 7.6, 40 + i * 17) + '" fill="none" stroke="' + (hot ? 'var(--accent2)' : 'var(--ink)') + '" stroke-width="' + (hot ? .7 : .4) + '" stroke-linecap="round"/>';
      if (hot) s += '<path data-d="hot" d="' + hand(cx + .3, cy + .2, 10.7, 8.1, 90 + i) + '" fill="none" stroke="var(--accent2)" stroke-width=".4"/>';
    });
    p.querySelector('.deco').insertAdjacentHTML('beforeend', svg('pen-l', s));
    var md = p.querySelector('.medal'); if (md) md.classList.add('photo'); if (md && !md.hidden) { q = mm(md, p); add(p, 'pen-l', '<g data-d="tape" data-mv><path transform="translate(' + f(q.x + q.w / 2) + ' ' + f(q.y + 1.8) + ') rotate(-3)" d="M-11-3.2l1 .8-1 .8 1 .8-1 .8 1 .8-1 .8 1 .8-1 .8H11l-1-.8 1-.8-1-.8 1-.8-1-.8 1-.8-1-.8 1-.8z" fill="#e9dfb4" opacity=".82"/></g>'); }
    var h = p.querySelector('.in-hp'); if (h) { q = mm(h, p); add(p, 'pen-l', '<g data-d="pin" data-mv><circle cx="' + f(q.x + q.w - 6) + '" cy="' + f(q.y + 3) + '" r="1.7" fill="#c8322b"/><circle cx="' + f(q.x + q.w - 6.6) + '" cy="' + f(q.y + 2.4) + '" r=".5" fill="#fff" opacity=".7"/></g>'); }
  };
})();
