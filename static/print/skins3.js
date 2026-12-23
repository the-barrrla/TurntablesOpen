/* Рисунки стилей, часть третья: затмение, картридж, за столом */
(function () {
  var S = window.PrintSkins, D = S.deco, A = S.after, svg = S.svg, f = S.f, mm = S.mm;

  /* ---- Затмение ---- */
  function peaks(r, y, amp, step, bottom) { var p = 'M-6 ' + bottom + 'V' + f(y), x = -6, up = 1; while (x < 216) { x += step * (.45 + r()); p += 'L' + f(Math.min(x, 216)) + ' ' + f(up ? y - amp * (.35 + r() * .65) : y + amp * .25 * r()); up = !up; } return p + 'V' + bottom + 'z'; }
  function castle(x, y, k) {
    return '<g transform="translate(' + x + ' ' + y + ') scale(' + k + ')"><path d="M-15 12V0h2v-1.4h1.6V0h1.6v-9l2.6-9 2.6 9v5h1.8v-1.4h1.5V-4H0v-12.5l3.4-12.5 3.4 12.5V-4h1.6v-1.4H10V-4h1.8v-8.5l2.2-7.5 2.2 7.5V-1h2v-1.4h1.5V-1H22V12z"/>' +
      '<g fill="var(--blood)"><path d="M-7.6-8q.7-1.4 1.4 0v2.4h-1.4zM2.6-14q.8-1.6 1.6 0v3h-1.6zM2.6-7q.8-1.6 1.6 0v3h-1.6zM13.3-10q.7-1.3 1.4 0v2.3h-1.4zM-1.6 4.4q1.6-3 3.2 0V8h-3.2z"/></g><path d="M3.4-29v-3.6l3 1-3 1zM-7.2-18v-3l2.4.8-2.4.8z"/></g>';
  }
  function bird(x, y, k) { return '<path transform="translate(' + x + ' ' + y + ') scale(' + k + ')" d="M0 0C-1.2-1.6-3-2-5-1.4-3.4-1-1.8.2-.4 1.4L0 1 .4 1.4C1.8.2 3.4-1 5-1.4 3-2 1.2-1.6 0 0z"/>'; }
  D.eclipse = function (flow) {
    var s, r = S.rnd(31), i, em = '', dx = S.W() - 210;
    if (flow) return svg('ecl', '<defs><linearGradient id="ek" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="var(--sky1)"/><stop offset="1" stop-color="var(--sky2)"/></linearGradient></defs><path d="M-6 0H216V30H-6z" fill="url(#ek)"/><g data-d="moon"><circle cx="' + f(182 + dx) + '" cy="12.6" r="9.4" fill="var(--glow)" opacity=".28"/><circle cx="' + f(182 + dx) + '" cy="12.6" r="7.4" fill="var(--glow)"/><circle cx="' + f(182.5 + dx) + '" cy="12.9" r="6.7" fill="var(--sky1)"/></g><g fill="var(--night)"><path data-d="peaks" d="' + peaks(S.rnd(8), 27, 5.5, 10, 31) + '"/></g><path d="M-6 30H216" stroke="var(--blood)" stroke-width=".9"/>');
    for (i = 0; i < 46; i++) em += '<circle cx="' + f(r() * 210) + '" cy="' + f(4 + r() * 78) + '" r="' + f(.1 + Math.pow(r(), 3) * .42) + '" opacity="' + f(.2 + r() * .6) + '"/>';
    s = '<defs><linearGradient id="ek" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="var(--sky1)"/><stop offset=".55" stop-color="var(--sky2)"/><stop offset="1" stop-color="var(--blood)"/></linearGradient></defs><path d="M-6 0H216V122H-6z" fill="url(#ek)"/><g data-d="embers" fill="var(--glow)">' + em + '</g>';
    return svg('ecl', s + '<g data-d="peaks"><path d="' + peaks(S.rnd(14), 92, 15, 17, 122) + '" fill="var(--sky2)" opacity=".9"/></g><g data-d="castle" data-mv fill="var(--night)">' + castle(f(178 + dx), 86, .92) + '</g><g data-d="peaks"><path d="' + peaks(S.rnd(52), 99, 9, 11, 122) + '" fill="var(--night)"/></g><g data-d="birds" data-mv fill="var(--night)">' + bird(120, 12, .8) + bird(131, 16, .6) + bird(127, 8, .5) + '</g><path d="M-6 122H216" stroke="var(--blood)" stroke-width="1"/>');
  };
  A.eclipse = function (sheet) {
    var p = sheet.querySelector('.p1'), m = p.querySelector('.medal'), s = '', r = S.rnd(5), best = null; S.wipe(p, 'corona');
    if (m && !m.hidden) {
      var q = mm(m, p), cx = q.x + q.w / 2, cy = q.y + q.h / 2, R0 = q.w / 2, i, a, rays = '';
      for (i = 0; i < 90; i++) { a = i * Math.PI / 45; var l = R0 + 5 + Math.pow(r(), 2.2) * 17 + (i % 15 === 0 ? 8 : 0), w = .011 + r() * .014; rays += 'M' + f(cx + Math.sin(a - w) * R0) + ' ' + f(cy - Math.cos(a - w) * R0) + 'L' + f(cx + Math.sin(a) * l) + ' ' + f(cy - Math.cos(a) * l) + 'L' + f(cx + Math.sin(a + w) * R0) + ' ' + f(cy - Math.cos(a + w) * R0) + 'z'; }
      s = '<defs><radialGradient id="eg" gradientUnits="userSpaceOnUse" cx="' + f(cx) + '" cy="' + f(cy) + '" r="' + f(R0 + 24) + '"><stop offset="' + f(R0 / (R0 + 24) * .96) + '" stop-color="var(--glow)" stop-opacity=".95"/><stop offset="' + f(R0 / (R0 + 24) * 1.16) + '" stop-color="var(--blood)" stop-opacity=".75"/><stop offset="1" stop-color="var(--blood)" stop-opacity="0"/></radialGradient></defs><g data-d="corona"><circle cx="' + f(cx) + '" cy="' + f(cy) + '" r="' + f(R0 + 24) + '" fill="url(#eg)"/><path d="' + rays + '" fill="var(--glow)" opacity=".8"/></g>';
    }
    /* стрельчатые арки характеристик; у самой сильной окно светится */
    var ar = ''; p.querySelectorAll('.abil').forEach(function (a) { var sc = +a.style.getPropertyValue('--score'); if (!best || sc > best) best = sc; });
    p.querySelectorAll('.abil').forEach(function (a) {
      var b = mm(a, p), x = b.x + .9, w = b.w - 1.8, y = b.y, h = b.h, hot = +a.style.getPropertyValue('--score') === best;
      function arch(o) { return 'M' + f(x + o) + ' ' + f(y + h) + 'V' + f(y + 11 + o * .6) + 'Q' + f(x + o + w * .1) + ' ' + f(y + 4 + o) + ' ' + f(x + w / 2) + ' ' + f(y + o * 1.5) + 'Q' + f(x + w * .9 - o) + ' ' + f(y + 4 + o) + ' ' + f(x + w - o) + ' ' + f(y + 11 + o * .6) + 'V' + f(y + h); }
      ar += '<path d="' + arch(0) + 'z" fill="var(--night)"/><path d="' + arch(1.4) + '" fill="' + (hot ? 'var(--blood)' : 'none') + '" stroke="' + (hot ? 'var(--glow)' : 'var(--bone)') + '" stroke-width="' + (hot ? .5 : .28) + '" opacity="' + (hot ? 1 : .75) + '"/>';
      ar += '<path d="M' + f(x + w / 2) + ' ' + f(y + .4) + 'v-3.4M' + f(x + w / 2 - 1.1) + ' ' + f(y - 1.6) + 'h2.2" stroke="var(--night)" stroke-width=".7"/>';
    });
    p.querySelector('.deco').insertAdjacentHTML('beforeend', '<svg class="corona" viewBox="0 0 ' + S.W() + ' ' + S.H() + '">' + s + ar + '</svg>');
    var pk = p.querySelector('.ecl'); if (pk) pk.after(p.querySelector('.corona'));
  };

  /* ---- Картридж ---- */
  var SPR = {
    slime: ['....XXXX....', '..XXooooXX..', '.XoowwooooX.', '.XowwoooooX.', 'XoooXooXoooX', 'XoooXooXoooX', 'XooooooooooX', 'XooXooooXooX', 'XoooXXXXoooX', '.XXXXXXXXXX.'],
    chest: ['.XXXXXXXXXX.', 'XooooooooooX', 'XoXXXXXXXXoX', 'XooooooooooX', 'XXXXXwwXXXXX', 'XooooXXooooX', 'XooooXXooooX', 'XooooooooooX', 'XooooooooooX', 'XXXXXXXXXXXX'],
    potion: ['...XXXX...', '...XwwX...', '....XX....', '...XwwX...', '..XwwwwX..', '.XwwwwwwX.', '.XooooooX.', '.XoowoooX.', '.XooooooX.', '..XXXXXX..'],
    torch: ['....X....', '...XwX...', '..XwwX...', '..XwowX..', '.XwoowX..', '.XwoowX..', '..XwwX...', '..XXXX...', '...XX....', '...XX....', '...XX....', '...XX....'],
    skull: ['..XXXXXX..', '.XwwwwwwX.', 'XwwwwwwwwX', 'XwXXwwXXwX', 'XwXXwwXXwX', 'XwwwXXwwwX', '.XwwwwwwX.', '..XwXwXX..', '..XXXXXX..'],
    sword: ['.........XXX', '........XwwX', '.......XwwX.', '......XwwX..', '.....XwwX...', '.X..XwwX....', '.XXXwwX.....', '..XoXX......', '..XXoX......', '.XX..XX.....', 'XX..........']
  };
  var PX = {X: 'var(--ink)', o: 'var(--mid)', w: 'var(--pix, #fff)'};
  function sprite(id, x, y, c) { var s = '', rows = SPR[id], h = rows.length * c; ['w', 'o', 'X'].forEach(function (k) { var d = ''; rows.forEach(function (row, j) { for (var i = 0; i < row.length; i++) if (row[i] === k) d += 'M' + f(x + i * c - .02) + ' ' + f(y - h + j * c - .02) + 'h' + f(c + .04) + 'v' + f(c + .04) + 'h' + f(-c - .04) + 'z'; }); if (d) s += '<path d="' + d + '" fill="' + PX[k] + '"/>'; }); return '<g data-d="' + id + '" data-mv><g class="sprite" data-at="' + [x, rows[0].length * c, h].map(f).join(' ') + '">' + s + '</g></g>'; }
  D.arcade = function (flow) {
    var c = 1.05, W = S.W(), H = S.H(), y0 = H - 13, g = '', x;
    for (var j = 0; j < 3; j++) for (x = -((j % 2) * 5) * c; x < W; x += 10 * c) g += 'M' + f(x) + ' ' + f(y0 + j * 4.2) + 'h' + f(9 * c) + 'v3.2h-' + f(9 * c) + 'z';
    var gr = '<g data-d="ground"><path d="M0 ' + f(y0 - 1.05) + 'H' + W + 'V' + H + 'H0z" fill="var(--ink)"/><path d="' + g + '" fill="var(--mid)"/></g>', base = y0 - 1.05;
    return svg('pix', gr + (flow ? sprite('torch', 14, base, c) + sprite('chest', W - 30, base, c) : sprite('skull', 16, base, c) + sprite('slime', 82, base, c) + sprite('potion', 105, base, c)));
  };
  /* блок спустился до земли — картинка переходит на свободное место рядом; места нет нигде — не рисуется */
  A.arcade = function (sheet, st) {
    var p = sheet.querySelector('.p1'), mv = (st.move || {}).arcade || {}, off = S.isOff(st), base = S.H() - 14.05, busy = [], box = [].map.call(p.querySelectorAll('.cols .box'), function (b) { return mm(b, p); });
    p.querySelectorAll('.pix .sprite').forEach(function (g) {
      var q = g.dataset.at.split(' ').map(Number), x = q[0], id = g.parentNode.dataset.d; if (off(id)) return;
      function free(x) { return !box.some(function (b) { return x < b.x + b.w + 1.4 && x + q[1] > b.x - 1.4 && b.y + b.h > base - q[2] - .6; }) && !busy.some(function (b) { return x < b[1] + 2 && x + q[1] > b[0] - 2; }); }
      for (var i = 1, to; !mv[id] && !free(x) && i < 170; i++) { to = q[0] + (i % 2 ? 1 : -1) * Math.ceil(i / 2) * 1.05; if (to >= 11 && to + q[1] <= S.W() - 11) x = to; }
      var ok = mv[id] || free(x); g.style.display = ok ? '' : 'none'; if (ok) { g.setAttribute('transform', 'translate(' + f(x - q[0]) + ' 0)'); busy.push([x, x + q[1]]); }
    });
  };
  S.pre.arcade = function (sheet) {                          // хиты клетками: зачёркивать карандашом
    var box = sheet.querySelector('.box.hp'), b = box && box.querySelector('.hp-row b'), n = b ? parseInt(b.textContent, 10) || 0 : 0; if (!n) return;
    var step = n > 240 ? 10 : n > 120 ? 5 : n > 60 ? 2 : 1, d = document.createElement('div'), k = Math.ceil(n / step); d.className = 'cells'; d.dataset.d = 'cells';
    d.innerHTML = new Array(k + 1).join('<i></i>') + (step > 1 ? '<small>клетка — ' + step + ' хит' + (step > 4 ? 'ов' : 'а') + '</small>' : ''); box.querySelector('.hp-row').after(d);
  };

  /* ---- За столом ---- */
  D.table = function () { return ''; };
})();
