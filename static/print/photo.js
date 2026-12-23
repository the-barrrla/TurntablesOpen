/* Обработка портрета: считается один раз на холсте и подставляется картинкой — так она одинаково выглядит на экране, в PDF и на бумаге.
   Сила 0…100: 0 — исходный снимок, 100 — эффект целиком. Сам файл портрета не меняется. */
(function () {
  var LIST = [['raw', 'Как есть'], ['soft', 'Мягкий'], ['bw', 'Чёрно-белый'], ['old', 'Старое фото'], ['tint', 'В краску листа'], ['pencil', 'Карандаш'], ['lines', 'Гравюра'], ['dots', 'Растр'], ['water', 'Акварель'], ['pixel', 'Пиксели']];
  var cache = {}, job = 0;
  function rgb(v) { var c = document.createElement('canvas').getContext('2d'); c.fillStyle = '#000'; c.fillStyle = v; c.fillRect(0, 0, 1, 1); var d = c.getImageData(0, 0, 1, 1).data; return [d[0], d[1], d[2]]; }
  function lum(c) { return .3 * c[0] + .59 * c[1] + .11 * c[2]; }
  function mixc(a, b, t) { return [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t]; }
  /* яркость с растянутым контрастом: тёмный и пересвеченный портрет одинаково хорошо ложатся в одну краску */
  function light(d, n) {
    var L = new Float32Array(n), h = new Uint32Array(256), i, s = 0, lo = 0, hi = 255; for (i = 0; i < n; i++) { L[i] = .3 * d[i * 4] + .59 * d[i * 4 + 1] + .11 * d[i * 4 + 2]; h[L[i] | 0]++; }
    for (i = 0; i < 256; i++) { s += h[i]; if (s > n * .015) { lo = i; break; } } for (s = 0, i = 255; i >= 0; i--) { s += h[i]; if (s > n * .03) { hi = i; break; } }
    var k = 1 / Math.max(40, hi - lo); for (i = 0; i < n; i++) L[i] = Math.max(0, Math.min(1, (L[i] - lo) * k)); return L;
  }
  function blur(a, w, h, r) {                                  // три прохода скользящего среднего — почти гауссово размытие
    var b = new Float32Array(a.length), p, x, y, s, k = 1 / (2 * r + 1); a = a.slice();
    for (p = 0; p < 3; p++) {
      for (y = 0; y < h; y++) { s = 0; for (x = -r; x <= r; x++) s += a[y * w + Math.min(w - 1, Math.max(0, x))]; for (x = 0; x < w; x++) { b[y * w + x] = s * k; s += a[y * w + Math.min(w - 1, x + r + 1)] - a[y * w + Math.max(0, x - r)]; } }
      for (x = 0; x < w; x++) { s = 0; for (y = -r; y <= r; y++) s += b[Math.min(h - 1, Math.max(0, y)) * w + x]; for (y = 0; y < h; y++) { a[y * w + x] = s * k; s += b[Math.min(h - 1, y + r + 1) * w + x] - b[Math.max(0, y - r) * w + x]; } }
    }
    return a;
  }
  function kuwahara(d, w, h, r) {                              // «акварель»: пятна цвета с ровными краями
    var o = new Uint8ClampedArray(d), x, y, q, i, j;
    for (y = 0; y < h; y++) for (x = 0; x < w; x++) {
      var best = 1e9, bi = (y * w + x) * 4, R0 = d[bi], G0 = d[bi + 1], B0 = d[bi + 2];
      for (q = 0; q < 4; q++) {
        var sx = q & 1 ? 0 : -r, sy = q & 2 ? 0 : -r, n = 0, sr = 0, sg = 0, sb = 0, l2 = 0, l1 = 0;
        for (j = sy; j <= sy + r; j++) { var yy = y + j; if (yy < 0 || yy >= h) continue; for (i = sx; i <= sx + r; i++) { var xx = x + i; if (xx < 0 || xx >= w) continue; var k = (yy * w + xx) * 4, a = d[k], b = d[k + 1], c = d[k + 2], l = .3 * a + .59 * b + .11 * c; sr += a; sg += b; sb += c; l1 += l; l2 += l * l; n++; } }
        var v = l2 / n - l1 / n * (l1 / n); if (v < best) { best = v; R0 = sr / n; G0 = sg / n; B0 = sb / n; }
      }
      o[bi] = R0; o[bi + 1] = G0; o[bi + 2] = B0;
    }
    return o;
  }
  function make(img, fx, pow, size, ink, paper, thumb) {
    var iw = img.naturalWidth, ih = img.naturalHeight, big = fx === 'dots' || fx === 'lines', k = size / Math.min(iw, ih); if (!big) k = Math.min(1, k);
    var w = Math.round(iw * k), h = Math.round(ih * k), c = document.createElement('canvas'), g = c.getContext('2d', {willReadFrequently: true}); c.width = w; c.height = h;
    g.fillStyle = 'rgb(' + paper.map(Math.round) + ')'; g.fillRect(0, 0, w, h); g.imageSmoothingQuality = 'high'; g.drawImage(img, 0, 0, w, h);
    var im = g.getImageData(0, 0, w, h), d = im.data, n = w * h, i, x, y, t = pow / 100, L, o = new Float32Array(n * 3), u = Math.min(w, h);
    function put(i, c) { o[i * 3] = c[0]; o[i * 3 + 1] = c[1]; o[i * 3 + 2] = c[2]; }
    var dark = lum(ink) < lum(paper) ? ink : paper, pale = dark === ink ? paper : ink;
    if (fx === 'soft') {
      var ch = [0, 1, 2].map(function (q) { var a = new Float32Array(n); for (var i = 0; i < n; i++) a[i] = d[i * 4 + q]; return blur(a, w, h, Math.max(2, Math.round(u / 60))); });
      for (i = 0; i < n; i++) { var v = [0, 1, 2].map(function (q) { var a = d[i * 4 + q], b = ch[q][i], s = 255 - (255 - a) * (255 - b * .55) / 255; return s * .82 + 38; }), m = lum(v); put(i, mixc([m, m, m], v, .78)); }
    } else if (fx === 'bw') { L = light(d, n); for (i = 0; i < n; i++) { var a = L[i]; a = a * a * (3 - 2 * a) * .5 + a * .5; put(i, [a * 243 + 10, a * 243 + 10, a * 243 + 10]); } }
    else if (fx === 'old') {
      L = light(d, n); var rn = window.PrintSkins ? window.PrintSkins.rnd(77) : Math.random;
      for (i = 0; i < n; i++) { x = (i % w) / w - .5; y = (i / w | 0) / h - .5; var q = Math.max(0, x * x + y * y - .12) * .75, e = Math.max(0, Math.min(1, L[i] * .86 + .08 + (rn() - .5) * .055 - q)); put(i, e < .5 ? mixc([44, 30, 20], [146, 112, 78], e * 2) : mixc([146, 112, 78], [246, 232, 204], e * 2 - 1)); }
    } else if (fx === 'tint') { L = light(d, n); for (i = 0; i < n; i++) { a = L[i]; a = a * a * (3 - 2 * a) * .35 + a * .65; put(i, mixc(dark, pale, .04 + a * .96)); } }
    else if (fx === 'pencil') {
      L = light(d, n); var inv = new Float32Array(n); for (i = 0; i < n; i++) inv[i] = 1 - L[i]; inv = blur(inv, w, h, Math.max(3, Math.round(u / 42)));
      for (i = 0; i < n; i++) { x = i % w; y = i / w | 0; a = Math.min(1, L[i] / Math.max(.02, 1 - inv[i])); a = Math.pow(a, 1.9); var hatch = Math.sin((x + y) * 6.283 / Math.max(3.4, u / 120)) * .5 + .5; a = Math.min(a, 1 - Math.max(0, .62 - L[i]) * (.35 + hatch * .75)); put(i, mixc(dark, pale, Math.max(0, a))); }
    } else if (fx === 'dots') {
      L = blur(light(d, n), w, h, Math.max(1, Math.round(u / 420))); var cell = u / (thumb ? 24 : 68), R2 = Math.SQRT1_2;
      for (i = 0; i < n; i++) { x = i % w; y = i / w | 0; var p1 = (x + y) * R2 * 6.283 / cell, p2 = (x - y) * R2 * 6.283 / cell, th = (Math.cos(p1) + Math.cos(p2)) / 4 + .5; a = Math.max(0, Math.min(1, (Math.pow(L[i], .85) * 1.12 - th) * 5 + .5)); put(i, mixc(dark, pale, a)); }
    } else if (fx === 'lines') {
      L = blur(light(d, n), w, h, Math.max(1, Math.round(u / 260))); var per = u / (thumb ? 24 : 62);
      for (i = 0; i < n; i++) {
        x = i % w; y = i / w | 0; var l = Math.pow(L[i], .9), wob = Math.sin(x / u * 9) * u * .008 + (l - .5) * per * 1.5, s1 = Math.cos((y + wob) * 6.283 / per) * .5 + .5, s2 = Math.cos((x * .72 + y * .72) * 6.283 / per) * .5 + .5;
        a = Math.max(0, Math.min(1, (l * 1.18 - s1) * 3.4 + .5)); if (l < .36) a = Math.min(a, Math.max(0, Math.min(1, (l * 2.6 - s2) * 3.4 + .5))); put(i, mixc(dark, pale, a));
      }
    } else if (fx === 'water') { var kw = kuwahara(kuwahara(d, w, h, Math.max(2, Math.round(u / 90))), w, h, Math.max(2, Math.round(u / 130))); for (i = 0; i < n; i++) { v = [kw[i * 4], kw[i * 4 + 1], kw[i * 4 + 2]]; m = lum(v); v = mixc([m, m, m], v, 1.18); put(i, mixc(v, [255, 252, 244], .1)); } }
    else if (fx === 'pixel') {
      var st = u / 44; for (y = 0; y < h; y++) for (x = 0; x < w; x++) { var X = Math.min(w - 1, (Math.floor(x / st) + .5) * st | 0), Y = Math.min(h - 1, (Math.floor(y / st) + .5) * st | 0), bi = (Y * w + X) * 4, bay = ((Math.floor(x / st) + Math.floor(y / st)) % 2 - .5) * 7; put(y * w + x, [0, 1, 2].map(function (q) { return Math.round((d[bi + q] + bay) / 42.5) * 42.5; })); }
    } else return img.src;
    for (i = 0; i < n; i++) { d[i * 4] += (o[i * 3] - d[i * 4]) * t; d[i * 4 + 1] += (o[i * 3 + 1] - d[i * 4 + 1]) * t; d[i * 4 + 2] += (o[i * 3 + 2] - d[i * 4 + 2]) * t; }
    g.putImageData(im, 0, 0); return c.toDataURL(big ? 'image/png' : 'image/jpeg', .93);
  }
  function colors() { var s = getComputedStyle(document.documentElement); return [rgb(s.getPropertyValue('--photo-ink').trim() || s.getPropertyValue('--ink')), rgb(s.getPropertyValue('--photo-paper').trim() || s.getPropertyValue('--paper'))]; }
  function render(img, fx, pow, size, thumb) {
    var c = colors(), key = [img.src.length > 300 ? img.src.length : img.src, fx, pow, size, c.join()].join('|'); if (cache[key]) return cache[key];
    try { return cache[key] = make(img, fx, pow, size, c[0], c[1], thumb); } catch (e) { return img.src; }          // не посчиталось — остаётся исходный снимок
  }
  window.PrintPhoto = {
    list: LIST, render: render,
    apply: function (p1, ph) {
      var img = p1.querySelector('.ph > img'), me = ++job; if (!img) return; var src = img.getAttribute('src'), fx = ph.fx || 'raw', pow = ph.pow == null ? 100 : ph.pow; if (fx === 'raw' || !pow) return;
      var o = new Image(); function go() { if (me !== job || !img.isConnected) return; img.src = render(o, fx, pow, 900); }
      o.src = src; if (o.complete && o.naturalWidth) go(); else o.onload = go;
    }
  };
})();
