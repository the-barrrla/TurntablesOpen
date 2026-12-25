/* Куда дойдём за день, два и три (turntables/reach.py): кольца вокруг отряда на карте и выключатель у Мастера в карточке «Где отряд».
   Кольца считает сервер; они идут за отрядом сами. Игрокам приходит data.reach_all, только если Мастер их показал. */
(function () {
  'use strict';
  var M = window.CampMap; if (!M) return;
  var NS = 'http://www.w3.org/2000/svg', W = M.W, H = M.H, esc = M.esc, URL_ = JSON.parse(M.wrap.dataset.urls).reach;
  var box = M.wrap.querySelector('[data-rch]'), src = document.getElementById('journey-opts'), goes = src ? JSON.parse(src.textContent).goes : [], drawn = '';
  var svg = document.createElementNS(NS, 'svg'), tags = document.createElement('div'), WORD = {1: '1 день', 2: '2 дня', 3: '3 дня'};
  svg.setAttribute('class', 'cm-svg rch-svg'); svg.setAttribute('viewBox', '0 0 ' + W + ' ' + H); svg.setAttribute('aria-hidden', 'true');
  tags.className = 'rch-tags'; M.world.insertBefore(svg, M.world.querySelector('.cm-trail').ownerSVGElement); M.world.insertBefore(tags, M.pins);

  function draw() {
    var d = M.data(), v = d.reach && d.reach.on ? d.reach : d.reach_all, key = v ? JSON.stringify([v.rings, v.tags]) : '';
    if (key !== drawn) {
      drawn = key;
      svg.innerHTML = ((v && v.rings) || []).map(function (r) {
        var p = r[1].map(function (l) { return 'M' + l.map(function (q) { return (q[0] * W).toFixed(1) + ' ' + (q[1] * H).toFixed(1); }).join('L'); }).join('');
        return '<path class="rch-under" d="' + p + '"/><path class="rch-l d' + r[0] + '" d="' + p + '"/>';
      }).join('');
      tags.innerHTML = ((v && v.tags) || []).map(function (t) { return '<span class="rch-t d' + t[0] + '" style="--far:' + Math.round(away(v.rings, t)) + ';left:' + t[1] * 100 + '%;top:' + t[2] * 100 + '%">' + WORD[t[0]] + '</span>'; }).join('');
    }
    if (box) card(d.reach);
  }
  function away(rings, t) {                                // от подписи до середины кольца: на мелкой карте подпись под фишкой отряда не нужна (campmap.css)
    var p = [].concat.apply([], rings.filter(function (r) { return r[0] === t[0]; })[0][1]), n = p.length, x = 0, y = 0;
    p.forEach(function (q) { x += q[0] / n; y += q[1] / n; }); return Math.hypot((t[1] - x) * W, (t[2] - y) * H);
  }
  function card(r) {
    if (!r) return;
    var html = '<label class="switch sw-line"><input type="checkbox" data-rch-set="on"' + (r.on ? ' checked' : '') + '><span class="slider"></span> Куда дойдём за 3 дня</label>' + (!r.on ? '' :
      '<label>Идут <select data-rch-set="go">' + (r.way ? '<option value="">Как в маршруте: ' + esc(r.way.charAt(0).toLowerCase() + r.way.slice(1)) + '</option>' : '') + goes.filter(function (g) { return g[0] !== 'Другое'; }).map(function (g) {
        return '<optgroup label="' + esc(g[0]) + '">' + g[1].map(function (o) { return '<option value="' + o[0] + '"' + (o[0] === r.go || !r.go && !r.way && o[0] === 'walk:normal' ? ' selected' : '') + '>' + esc(o[1]) + '</option>'; }).join('') + '</optgroup>';
      }).join('') + '</select></label>' +
      (r.none ? '<p class="muted small">Нет отряда на карте или её масштаба.</p>' : r.stuck ? '<p class="muted small">Отсюда так не пройти: судну нужно море, пешим — суша.</p>' : !r.rings.length ? '<p class="muted small">Вся земля вокруг ближе одного дня пути.</p>' : '') +
      '<label class="switch sw-line"><input type="checkbox" data-rch-set="show"' + (r.show ? ' checked' : '') + '><span class="slider"></span> Видно игрокам и на ТВ</label>');
    if (box._html === html) return;
    var had = box.contains(document.activeElement) && document.activeElement.dataset.rchSet; box._html = html; box.innerHTML = html;
    if (had) { var el = box.querySelector('[data-rch-set=' + had + ']'); if (el) el.focus({preventScroll: true}); }
  }
  function fit(r) {                                       // показать самое дальнее кольцо целиком
    var pts = [].concat.apply([], ((r && r.rings) || []).map(function (q) { return [].concat.apply([], q[1]); })); if (!pts.length) return;
    var xs = pts.map(function (q) { return q[0]; }), ys = pts.map(function (q) { return q[1]; }), x0 = Math.min.apply(0, xs), x1 = Math.max.apply(0, xs), y0 = Math.min.apply(0, ys), y1 = Math.max.apply(0, ys), st = M.wrap.querySelector('.cm-stage');
    M.fly((x0 + x1) / 2, (y0 + y1) / 2, Math.max(M.pz.minZ(), Math.min(st.clientWidth / ((x1 - x0) * W), st.clientHeight / ((y1 - y0) * H)) * .84));
  }
  if (box) box.addEventListener('change', function (e) {
    var k = e.target.dataset.rchSet; if (!k) return;
    var f = k === 'on' ? {act: e.target.checked ? 'on' : 'off'} : k === 'go' ? {act: 'go', go: e.target.value} : {act: 'show', on: e.target.checked ? 1 : 0};
    M.post(URL_, f).then(function (j) { if (!j) { box._html = null; card(M.data().reach); } else if (k !== 'show') fit(M.data().reach); });
  });
  M.draws.push(draw); draw();
})();
