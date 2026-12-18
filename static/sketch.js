/* Общий помощник рисования: поле сейчас, «Листок для рисования» — позже.
   Sketch.simplify — прореживание точек мазка (Рамер — Дуглас — Пекер); Sketch.pathD — плавная линия SVG по точкам;
   Sketch.arrowD — стрелка с наконечником; Sketch.dist — расстояние от точки до ломаной (для ластика). Без зависимостей. */
(function (root) {
  'use strict';
  function segDist(p, a, b) {
    var vx = b[0] - a[0], vy = b[1] - a[1], ln = vx * vx + vy * vy;
    var t = ln < 1e-9 ? 0 : Math.max(0, Math.min(1, ((p[0] - a[0]) * vx + (p[1] - a[1]) * vy) / ln));
    return Math.hypot(p[0] - (a[0] + vx * t), p[1] - (a[1] + vy * t));
  }
  function simplify(pts, tol) {
    if (pts.length < 3) return pts.slice();
    var keep = new Array(pts.length), stack = [[0, pts.length - 1]]; keep[0] = keep[pts.length - 1] = true;
    while (stack.length) {
      var r = stack.pop(), best = 0, bi = -1;
      for (var i = r[0] + 1; i < r[1]; i++) { var d = segDist(pts[i], pts[r[0]], pts[r[1]]); if (d > best) { best = d; bi = i; } }
      if (bi >= 0 && best > tol) { keep[bi] = true; stack.push([r[0], bi]); stack.push([bi, r[1]]); }
    }
    return pts.filter(function (_, i) { return keep[i]; });
  }
  function f(v) { return Math.round(v * 10) / 10; }
  function pathD(pts) {                 // сглаженная линия: через середины отрезков квадратичными кривыми
    if (!pts.length) return '';
    if (pts.length < 3) return 'M' + pts.map(function (p) { return f(p[0]) + ' ' + f(p[1]); }).join('L');
    var d = 'M' + f(pts[0][0]) + ' ' + f(pts[0][1]);
    for (var i = 1; i < pts.length - 1; i++) d += 'Q' + f(pts[i][0]) + ' ' + f(pts[i][1]) + ' ' + f((pts[i][0] + pts[i + 1][0]) / 2) + ' ' + f((pts[i][1] + pts[i + 1][1]) / 2);
    return d + 'L' + f(pts[pts.length - 1][0]) + ' ' + f(pts[pts.length - 1][1]);
  }
  function arrowD(a, b, head) {
    var ang = Math.atan2(b[1] - a[1], b[0] - a[0]), h = head || 18;
    var l = [b[0] - h * Math.cos(ang - .45), b[1] - h * Math.sin(ang - .45)], r = [b[0] - h * Math.cos(ang + .45), b[1] - h * Math.sin(ang + .45)];
    return 'M' + f(a[0]) + ' ' + f(a[1]) + 'L' + f(b[0]) + ' ' + f(b[1]) + 'M' + f(l[0]) + ' ' + f(l[1]) + 'L' + f(b[0]) + ' ' + f(b[1]) + 'L' + f(r[0]) + ' ' + f(r[1]);
  }
  function dist(p, pts) {
    var best = Infinity;
    for (var i = 1; i < pts.length; i++) best = Math.min(best, segDist(p, pts[i - 1], pts[i]));
    return pts.length === 1 ? Math.hypot(p[0] - pts[0][0], p[1] - pts[0][1]) : best;
  }
  root.Sketch = {simplify: simplify, pathD: pathD, arrowD: arrowD, dist: dist, segDist: segDist};
})(typeof window !== 'undefined' ? window : globalThis);
