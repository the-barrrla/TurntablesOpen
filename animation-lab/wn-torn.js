/* Лаборатория, «Что нового»: «Карта по кускам» (25.12.2026). Настоящий стол сайта (static/torn-table.js) и настоящий разрыв (static/tear.js)
   на вымышленной карте. Сайта здесь нет, поэтому куски складываются сами: разбросаны, съезжаются, срастаются, проступают метки. */
(function () {
  'use strict';
  var host = document.querySelector('#wn-torn'); if (!host || !window.Tear || !window.TornTable) return;
  var pic = new Image(), T = null, timer = 0, S = 660, n = 5;
  function play(edge) {
    clearTimeout(timer); if (T) T.stop();
    var seed = 1 + Math.floor(Math.random() * 1e6), k = Math.min(1, 1100 / Math.max(pic.naturalWidth, pic.naturalHeight)), src = document.createElement('canvas');
    src.width = pic.naturalWidth * k; src.height = pic.naturalHeight * k; src.getContext('2d').drawImage(pic, 0, 0, src.width, src.height);
    var u = S / Math.max(src.width, src.height), parts = Tear.split(src.width, src.height, n, {edge: edge, seed: seed}), age = Tear.aged(src, {seed: seed}), w = src.width * u, h = src.height * u;
    var row = function (p, i) { return {u: 'p' + i, img: p.img, w: (p.box[2] - p.box[0]) * u, h: (p.box[3] - p.box[1]) * u, z: i, g: 0, x: 210 + 290 * (i % 3), y: 270 + 420 * (i / 3 | 0) + 40 * (i % 2), r: [30, 330, 60, 300, 150][i % 5]}; };
    parts.forEach(function (p) { p.img = Tear.piece(age, p, {edge: edge, seed: seed}).toDataURL('image/webp', .9); });
    var open = {status: 'open', table: parts.map(row)};
    T = TornTable.make(host.querySelector('[data-torn-hold]'), open, {});
    timer = setTimeout(function () {
      T.set({status: 'done', table: parts.map(function (p, i) { return Object.assign(row(p, i), {x: 500 - w / 2 + p.c[0] * u, y: 500 - h / 2 + p.c[1] * u, r: 0, g: 1}); }),
        whole: {img: Tear.whole(age, parts, {edge: edge}).toDataURL('image/webp', .9), w: w, h: h, marks: [{x: .68, y: .37, t: 'Здесь зарыт сундук'}, {x: .22, y: .72, t: 'Тихая бухта'}]}});
    }, 1600);
  }
  host.addEventListener('click', function (e) { var b = e.target.closest('[data-torn-edge]'); if (b && pic.complete) play(b.dataset.tornEdge); });
  pic.src = 'torn-map.webp';
})();
