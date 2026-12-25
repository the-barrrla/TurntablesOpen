/* Дорога на карте мира: линии маршрута, точки, фишка в пути и карточка сбоку (turntables/journey.py). Работает у всех;
   окна Мастера «Маршрут» и «День пути» — static/journey-gm.js. Карту рисует static/campmap.js и зовёт отсюда draw().
   Игроку сервер отдаёт только data.road: день, где отряд по их мнению, цель и погоду; о сбившемся отряде здесь нет ничего. */
(function () {
  'use strict';
  var M = window.CampMap; if (!M) return;
  var NS = 'http://www.w3.org/2000/svg', W = M.W, H = M.H, esc = M.esc, ic = M.ic;
  var URLS = JSON.parse(M.wrap.dataset.urls), card = M.wrap.querySelector('[data-jr-card]'), day = null;
  var svg = document.createElementNS(NS, 'svg');
  svg.setAttribute('class', 'cm-svg jr-svg'); svg.setAttribute('viewBox', '0 0 ' + W + ' ' + H); svg.setAttribute('aria-hidden', 'true');
  M.world.insertBefore(svg, M.pins);
  var nodes = document.createElement('div'); nodes.className = 'jr-nodes'; M.world.insertBefore(nodes, M.pins);

  function line(pts, cls, color) {          // прямая или дорога: ломаная через все точки
    var l = document.createElementNS(NS, 'polyline');
    l.setAttribute('class', cls); l.setAttribute('points', pts.map(function (q) { return q[0] * W + ',' + q[1] * H; }).join(' '));
    if (color) l.style.stroke = color;
    svg.appendChild(l);
  }
  function node(x, y, cls, html) {
    var s = document.createElement('span'); s.className = cls; s.style.left = x * 100 + '%'; s.style.top = y * 100 + '%';
    if (html) s.innerHTML = html;
    nodes.appendChild(s); return s;
  }
  function miles(pts, g) {                  // чуть дальше середины: у начала отрезка висит подпись места; короткий на экране отрезок подпись прячет (--len)
    var len = 0, a = pts[0], b = pts[pts.length - 1], far = pts.map(function (q, i) { return len += i ? Math.hypot((q[0] - pts[i - 1][0]) * W, (q[1] - pts[i - 1][1]) * H) : 0; });
    var i = far.findIndex(function (f) { return f >= len * .54; }), k = (len * .54 - far[i - 1]) / (far[i] - far[i - 1] || 1), p = pts[i - 1], q = pts[i];
    var s = node(p[0] + (q[0] - p[0]) * k, p[1] + (q[1] - p[1]) * k, 'jr-miles', esc(g.miles));
    s.style.borderColor = g.color; s.style.setProperty('--len', Math.round(Math.hypot((b[0] - a[0]) * W, (b[1] - a[1]) * H)));
  }
  function named(x, y) {                    // у точки уже есть метка места с подписью — вторую не пишем
    return M.data().places.some(function (p) { return Math.abs(p.x - x) < 1e-6 && Math.abs(p.y - y) < 1e-6; });
  }
  function draw() {
    svg.innerHTML = ''; nodes.innerHTML = '';
    var d = M.data(), j = d.journey, r = d.road;
    if (j) {                                // Мастер: отрезки цвета местности, без дороги — пунктиром, мили — на середине
      var at = j.status === 'road' ? j.at : j.from, from = j.status === 'road' ? j.leg : 0;
      var astray = j.status === 'road' && Math.hypot(j.at[0] - j.seen[0], j.at[1] - j.seen[1]) > .004;      // сбились: игроки видят отряд не там
      j.legs.forEach(function (g, i) {
        if (i < from) return;
        var b = [g.x, g.y], pts = [at].concat(j.status === 'road' && i === from ? j.ahead || [] : g.way || [], [b]);
        if (at) {
          line(pts, 'jr-under'); line(pts, 'jr-leg' + (g.road ? '' : ' off'), g.color);
          if (g.miles && !(astray && i === from) && Math.hypot((b[0] - at[0]) * W, (b[1] - at[1]) * H) > W * .05) miles(pts, g);
        }
        node(g.x, g.y, 'jr-way' + (i === j.legs.length - 1 ? ' goal' : ''), named(g.x, g.y) ? '' : '<b>' + esc(g.label) + '</b>');
        at = b;
      });
      if (astray) node(j.seen[0], j.seen[1], 'jr-ghost', '<b>Игроки видят отряд здесь</b>');
    } else if (r && r.route.length) {       // игроки: одна линия до цели
      var pts = [[r.x, r.y]].concat(r.route), b = pts[pts.length - 1];
      line(pts, 'jr-under'); line(pts, 'jr-leg off jr-pl');
      node(b[0], b[1], 'jr-way goal', named(b[0], b[1]) ? '' : '<b>' + esc(r.goal) + '</b>');
    }
    side(j, r);
    if (window.CMJourneyGM) CMJourneyGM.draw(j);
    var n = r ? r.day : null;
    if (!M.admin && day !== null && n !== null && n > day && window.Toast) Toast.info('В пути, день ' + n + '.');
    day = n;
  }

  /* ---------- карточка сбоку ---------- */
  function wx(w) { return w ? '<span class="jr-wx">' + ic(w.icon) + ' ' + esc(w.text) + '</span>' : ''; }
  function side(j, r) {
    var html = '';
    if (j && j.status === 'plan') {
      var t = j.total;
      html = '<h2>' + ic('u-footprints') + ' Маршрут</h2>' + (t ? '<b class="jr-big">' + esc(t.miles) + '</b><p class="jr-sub">' + esc(t.days) + (j.wx ? ' · ' + wx(j.wx) : '') + '</p>' :
        '<p class="muted small">' + (j.scale ? 'Отметьте, где отряд: «Отряд сюда».' : 'Чтобы посчитать мили и дни, задайте масштаб карты.') + '</p>') +
        '<div class="jr-acts">' + (j.scale ? '' : '<button type="button" class="btn" data-cm-ruler>' + ic('u-ruler') + ' Отмерить масштаб</button>') +
        '<button type="button" class="btn' + (j.scale ? '' : ' btn-ghost') + '" data-jr-open="plan">В путь…</button></div>';
    } else if (j) {
      html = '<h2>' + ic('u-footprints') + ' День ' + j.day + ' из ' + j.days + '</h2><p class="jr-sub"><b>' + esc(j.to) + '</b> · ' + esc(j.terrain.toLowerCase()) + (j.wx ? ' · ' + wx(j.wx) : '') + '</p>' +
        bar(j) + (j.why.length ? '<p class="jr-why">' + j.why.map(function (w) { return '<span>' + esc(w) + '</span>'; }).join('') + '</p>' : '') +
        '<div class="jr-acts"><button type="button" class="btn" data-jr-open="day">День пути</button></div>';
    } else if (r) {
      html = '<h2>' + ic('u-footprints') + ' В пути, день ' + r.day + '</h2>' + (r.goal ? '<p class="jr-sub">Куда: <b>' + esc(r.goal) + '</b></p>' : '') + (r.wx ? '<p class="jr-sub">' + wx(r.wx) + '</p>' : '') + crew(r.crew || []);
    }
    if (card.dataset.html === html) return;          // опрос раз в 4 секунды не должен закрывать открытый список
    card.dataset.html = html; card.hidden = !html; card.innerHTML = html;
  }
  function bar(j) {
    var a = parseFloat(String(j.walked).replace(',', '.')) || 0, b = parseFloat(String(j.all).replace(',', '.')) || 1;
    return '<div class="jr-bar" role="img" aria-label="Пройдено ' + esc(j.walked) + ' из ' + esc(j.all) + '"><i style="width:' + Math.min(100, a / b * 100).toFixed(1) + '%"></i></div>';
  }
  var JOBS = [['watch', 'Следит за опасностью', 'u-eye'], ['nav', 'Ищет дорогу', 'u-compass'], ['food', 'Ищет еду', 'u-leaf'], ['map', 'Рисует карту', 'u-map'], ['track', 'Идёт по следу', 'u-footprints'], ['other', 'Занимается своим', 'u-user']];
  var RANKS = [['front', 'Впереди'], ['mid', 'В середине'], ['back', 'Сзади']];
  function opts(list, cur) { return list.map(function (o) { return '<option value="' + o[0] + '"' + (o[0] === cur ? ' selected' : '') + '>' + esc(o[1]) + '</option>'; }).join(''); }
  function crewRow(p) {                     // своё дело — двумя списками, чужое — словами
    var job = JOBS.filter(function (x) { return x[0] === p.job; })[0] || JOBS[0], rank = RANKS.filter(function (x) { return x[0] === p.row; })[0] || RANKS[1];
    return '<li class="jr-man' + (p.mine ? ' mine' : '') + '">' + ic(job[2]) + '<b>' + esc(p.name) + '</b>' + (p.mine ?
      '<span class="jr-man-f"><label>Дело <select data-jr-job="' + esc(p.key) + '">' + opts(JOBS.filter(function (x) { return x[0] === 'food' ? p.hunt : x[0] !== 'nav' || p.key.indexOf('pc:') === 0; }), p.job) + '</select></label>' +
      '<label>Место <select data-jr-rank="' + esc(p.key) + '">' + opts(RANKS, p.row) + '</select></label></span>' : '<small>' + esc(job[1].toLowerCase()) + ' · ' + esc(rank[1].toLowerCase()) + '</small>') + '</li>';
  }
  function crew(list) {
    return list.length ? '<h3 class="jr-h3">Дела в пути</h3><ul class="jr-crew">' + list.map(crewRow).join('') + '</ul>' : '';
  }
  document.addEventListener('change', function (e) {
    var s = e.target, a = s.dataset && s.dataset.jrJob, b = s.dataset && s.dataset.jrRank;
    if (!a && !b) return;
    M.post(URLS.journey, a ? {action: 'job', key: a, job: s.value} : {action: 'job', key: b, row: s.value});
  });

  window.CMJourney = {
    draw: draw, crew: crew, opts: opts, wx: wx, bar: bar, url: URLS.journey,
    tap: function (p) { M.post(URLS.journey, {action: 'add', x: p.x, y: p.y}); },
    undo: function () {
      var j = M.data().journey; if (!j || j.status !== 'plan' || !j.legs.length) return false;
      M.post(URLS.journey, {action: 'pop'}); return true;
    }
  };
  draw();
})();
