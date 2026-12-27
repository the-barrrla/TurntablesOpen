/* Поле, фаза 11: погода и тонировка дня и ночи.
   Погода — частицы на прозрачном холсте поверх карты (дождь, ливень, снег, метель, туман, пепел, искры, листопад,
   песчаная буря), сила 1–3, «сильный ветер» наклоняет и разгоняет. На телефоне частиц вдвое меньше; при «меньше
   движения» и в «Тихой сессии» частиц нет — только лёгкая тонировка (классы vtt-wx-*). Тонировка дня и ночи — классы
   vtt-tint-dawn / dusk / night. У Мастера — плашка погоды на поле и окно «Погода» (⋯ → Погода) с подсказками правил.
   Сервер: turntables/vtt_weather.py. Подключается из static/vtt.js: VTTWeather(api). */
(function () {
  'use strict';
  /* вид → [частиц на мегапиксель при силе 2, скорость px/с, размер px, наклон, цвет, форма] */
  var KINDS = {
    rain:     {n: 170, v: 900,  s: 14, slant: .12, c: 'rgba(190,215,255,.55)', shape: 'line'},
    storm:    {n: 420, v: 1300, s: 22, slant: .22, c: 'rgba(190,215,255,.6)',  shape: 'line'},
    snow:     {n: 110, v: 70,   s: 3,  slant: .1,  c: 'rgba(255,255,255,.85)', shape: 'dot', sway: 26},
    blizzard: {n: 380, v: 260,  s: 3,  slant: 1.6, c: 'rgba(255,255,255,.8)',  shape: 'dot', sway: 14},
    fog:      {n: 9,   v: 14,   s: 320, slant: 6,  c: 'rgba(225,230,235,.10)', shape: 'blob'},
    ash:      {n: 80,  v: 45,   s: 3,  slant: .3,  c: 'rgba(150,150,150,.75)', shape: 'dot', sway: 30},
    sparks:   {n: 55,  v: -90,  s: 2.4, slant: .2, c: 'rgba(255,170,60,.95)',  shape: 'dot', sway: 40, glow: true},
    leaves:   {n: 28,  v: 110,  s: 7,  slant: .7,  c: 'rgba(214,138,48,.9)',   shape: 'leaf', sway: 50},
    sand:     {n: 520, v: 120,  s: 2,  slant: 7,   c: 'rgba(226,190,120,.6)',  shape: 'dot', sway: 6}
  };
  var NAMES = [['', 'Ясно'], ['rain', 'Дождь'], ['storm', 'Ливень'], ['snow', 'Снег'], ['blizzard', 'Метель'], ['fog', 'Туман'], ['ash', 'Пепел'], ['sparks', 'Искры'], ['leaves', 'Листопад'], ['sand', 'Песчаная буря']];
  function reduced() { return matchMedia('(prefers-reduced-motion: reduce)').matches || document.documentElement.classList.contains('fx-reduced'); }

  window.VTTWeather = function (api) {
    var S = api.S, root = api.root, stage = api.stage, U = api.urls, esc = api.esc;
    var GM = api.mode === 'gm' && root.dataset.as !== 'tv', TV = api.mode === 'tv';
    var cv = null, ctx = null, parts = [], raf = 0, last = 0, cur = '', chip = null, tintEl = null;
    function wx() { return (S.field || {}).weather || null; }

    function stop() { if (raf) cancelAnimationFrame(raf); raf = 0; if (cv) { cv.remove(); cv = ctx = null; } parts = []; }
    function size() {
      if (!cv) return;
      var r = window.devicePixelRatio > 1 && !TV ? 1.5 : 1;
      cv._w = stage.clientWidth; cv._h = stage.clientHeight; cv._r = r;
      cv.width = Math.round(cv._w * r); cv.height = Math.round(cv._h * r);
    }
    function spawn(k, any) {
      var w = stage.clientWidth, h = stage.clientHeight, up = k.v < 0;
      return {x: Math.random() * (w + 400) - 200, y: any ? Math.random() * h : (up ? h + 20 : -20 - Math.random() * 60), z: .6 + Math.random() * .8, ph: Math.random() * 6.28, life: Math.random()};
    }
    function start(w) {
      stop();
      var k = KINDS[w.k]; if (!k) return;
      cv = document.createElement('canvas'); cv.className = 'vtt-weather'; cv.setAttribute('aria-hidden', 'true'); stage.appendChild(cv); ctx = cv.getContext('2d'); size();
      var mp = stage.clientWidth * stage.clientHeight / 1e6, light = matchMedia('(max-width: 820px)').matches ? .5 : 1;
      var n = Math.max(3, Math.round(k.n * mp * [0, .5, 1, 1.7][w.p || 2] * light)); if (n > 1400) n = 1400;
      for (var i = 0; i < n; i++) parts.push(spawn(k, true));
      last = 0;
      var wind = w.wind ? 1 : 0;
      var frame = function (t) {
        raf = requestAnimationFrame(frame);
        if (document.hidden) { last = 0; return; }
        var dt = last ? Math.min(.05, (t - last) / 1000) : .016; last = t;
        var W = stage.clientWidth, H = stage.clientHeight;
        // поле меняет высоту и без изменения окна: в бою у игрока появляются лента инициативы и панель хода. Слой растёт и
        // сжимается вместе с ним, иначе строки ниже поля никто не стирает и снег копится в них полосой
        if (W !== cv._w || H !== cv._h) size();
        var r = cv._r || 1, slant = k.slant + wind * (k.shape === 'line' ? .5 : 1.5), sp = k.v * (1 + wind * .35);
        ctx.setTransform(r, 0, 0, r, 0, 0); ctx.clearRect(0, 0, W, H);
        ctx.fillStyle = ctx.strokeStyle = k.c; ctx.lineCap = 'round';
        if (k.glow) { ctx.shadowColor = 'rgba(255,140,40,.9)'; ctx.shadowBlur = 6; }
        for (var i = 0; i < parts.length; i++) {
          var p = parts[i], vy = sp * p.z, vx = Math.abs(sp) * slant * p.z + (k.sway ? Math.sin(t / 900 + p.ph) * k.sway : 0);
          p.x += vx * dt; p.y += vy * dt;
          if (p.y > H + 30 || p.y < -90 || p.x > W + 220) { parts[i] = p = spawn(k, false); if (k.shape === 'blob' || slant > 3) { p.x = -200; p.y = Math.random() * H; } }
          if (k.shape === 'line') { ctx.lineWidth = 1.2 * p.z; ctx.beginPath(); ctx.moveTo(p.x, p.y); ctx.lineTo(p.x - vx / Math.abs(sp) * k.s * p.z, p.y - k.s * p.z); ctx.stroke(); }
          else if (k.shape === 'blob') { var g = ctx.createRadialGradient(p.x, p.y, 0, p.x, p.y, k.s * p.z); g.addColorStop(0, k.c); g.addColorStop(1, 'rgba(225,230,235,0)'); ctx.fillStyle = g; ctx.fillRect(p.x - k.s * p.z, p.y - k.s * p.z, 2 * k.s * p.z, 2 * k.s * p.z); }
          else if (k.shape === 'leaf') { ctx.save(); ctx.translate(p.x, p.y); ctx.rotate(t / 500 + p.ph); ctx.beginPath(); ctx.ellipse(0, 0, k.s * p.z, k.s * p.z * .45, 0, 0, 6.283); ctx.fill(); ctx.restore(); }
          else { ctx.beginPath(); ctx.arc(p.x, p.y, k.s * p.z * .5, 0, 6.283); ctx.fill(); }
        }
      };
      raf = requestAnimationFrame(frame);
    }

    function apply() {
      var w = wx(), key = w ? [w.k, w.p, w.wind, w.quiet, w.tint, reduced()].join() : '';
      if (key === cur) return; cur = key;
      Array.prototype.slice.call(root.classList).forEach(function (c) { if (c.indexOf('vtt-wx-') === 0 || c.indexOf('vtt-tint-') === 0) root.classList.remove(c); });
      stop();
      var still = !!(w && w.k && (w.quiet || reduced()));
      if (w && w.tint) root.classList.add('vtt-tint-' + w.tint);
      if (still) root.classList.add('vtt-wx-' + w.k);                           // без частиц — лёгкая тонировка
      else if (w && w.k) start(w);
      if (!tintEl) { tintEl = document.createElement('div'); tintEl.setAttribute('aria-hidden', 'true'); stage.appendChild(tintEl); }
      tintEl.className = 'vtt-tintlayer' + (w && w.tint ? ' t-' + w.tint : '') + (still ? ' w-' + w.k : '');
      if (GM) drawChip(w);
    }
    window.addEventListener('resize', function () { size(); });

    /* ---------- Мастер: плашка на поле и окно «Погода» ---------- */
    function drawChip(w) {
      if (!chip) { chip = document.createElement('button'); chip.type = 'button'; chip.className = 'vtt-ui vtt-wxchip'; chip.addEventListener('click', openDlg); stage.appendChild(chip); }
      chip.hidden = !(w && (w.k || w.wind));
      if (!chip.hidden) { chip.innerHTML = '<span aria-hidden="true">' + esc(w.icon || '') + '</span> ' + esc(w.title || '') + (w.quiet ? ' (без частиц)' : ''); chip.setAttribute('data-tip', (w.rules || []).join(' ') || 'Погода для атмосферы, правил не меняет'); }
    }
    var dlg = null;
    function openDlg() {
      if (!dlg) {
        dlg = document.createElement('dialog'); dlg.className = 'modal vtt-dlg'; dlg.id = 'vtt-weather';
        dlg.innerHTML = '<h2>Погода на поле</h2><form method="dialog" class="vtt-wxform">' +
          '<label>Что за окном<select name="kind">' + NAMES.map(function (n) { return '<option value="' + n[0] + '">' + n[1] + '</option>'; }).join('') + '</select></label>' +
          '<label>Сила<select name="power"><option value="1">Слабая</option><option value="2">Обычная</option><option value="3">Сильная</option></select></label>' +
          '<label class="switch sw-line"><input type="checkbox" name="wind"><span class="slider"></span> Сильный ветер</label>' +
          '<div data-wx-rules class="vtt-muted"></div>' +
          '<p class="vtt-muted">Погоду видят игроки и телевизор. Правила сайт только подсказывает, сам ничего не меняет. Если на устройстве включено уменьшение движения или в настройках кампании «Погода без частиц», вместо частиц будет лёгкая тонировка.</p>' +
          '<div class="row"><button class="btn" value="ok">Готово</button><button type="button" class="btn btn-ghost" data-wx-clear>Ясно</button></div></form>';
        root.appendChild(dlg);
        var fm = dlg.querySelector('form');
        var send = function () { return api.post(U.weather, {kind: fm.kind.value, power: fm.power.value, wind: fm.wind.checked ? '1' : '0'}).then(fill); };
        fm.kind.addEventListener('change', function () { fm.wind.checked = fm.kind.value === 'blizzard' || fm.kind.value === 'sand'; send(); });
        fm.power.addEventListener('change', send); fm.wind.addEventListener('change', send);
        dlg.querySelector('[data-wx-clear]').addEventListener('click', function () { fm.kind.value = ''; fm.wind.checked = false; send().then(function () { dlg.close(); }); });
      }
      fill(); dlg.showModal();
    }
    function fill() {
      if (!dlg) return;
      var w = wx() || {}, fm = dlg.querySelector('form');
      fm.kind.value = w.k || ''; fm.power.value = w.p || 2; fm.wind.checked = !!w.wind;
      dlg.querySelector('[data-wx-rules]').innerHTML = (w.rules || []).length ? '<b>Правила (Руководство Мастера):</b><ul>' + w.rules.map(function (r) { return '<li>' + esc(r) + '</li>'; }).join('') + '</ul>' : (w.k ? 'Эта погода для атмосферы, правил не меняет.' : '');
    }
    if (GM) root.addEventListener('click', function (e) { var b = e.target.closest('[data-vtt-menu=weather]'); if (b) { var d = b.closest('details'); if (d) d.open = false; openDlg(); } });

    api.on('field', function () { apply(); fill(); });
    apply();
  };
})();
