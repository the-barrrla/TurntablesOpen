/* Поле, фаза 9: телевизор, лежащий на столе.
   На экране телевизора: клетка — ровно дюйм по калибровке, масштаб и камера выключены, поле стоит по целым клеткам;
   поля по краям и поворот; фишки — «подставки» под миниатюры; плашка хода и полоса — у ближнего края и (по настройке)
   у дальнего, перевёрнутые; стрелка «Сдвиньте миниатюры…» после сдвига; экран калибровки с линейкой и банковской картой.
   У Мастера: во вкладке «ТВ» — «На стене / На столе», сдвиг клетками, калибровка и её профили.
   Сервер: turntables/vtt_table.py, маршрут /map/<id>/tv. Подключается из static/vtt.js: VTTTable(api). */
(function () {
  'use strict';
  window.VTTTable = function (api) {
    var S = api.S, root = api.root, pz = api.pz, U = api.urls, esc = api.esc;
    var TV = api.mode === 'tv', GM = api.mode === 'gm' && root.dataset.as !== 'tv';
    function view() { return (S.tv || {}).view || {}; }
    function tbl() { return (S.tv || {}).table || null; }
    function isTable() { return !!(S.tv && S.tv.on && view().mode === 'table' && tbl()); }
    api.tableOn = isTable;
    function cellsWord(n) { var a = n % 10, b = n % 100; return n + ' ' + (a === 1 && b !== 11 ? 'клетку' : a >= 2 && a <= 4 && (b < 12 || b > 14) ? 'клетки' : 'клеток'); }
    function num(v) { return String(v).replace('.', ','); }

    /* ================= экран телевизора ================= */
    if (TV) {
      var lastShift = (view().shift || {}).n || 0, msg = null, cal = null, near = null, far = null, timer = null, was = false;
      var layout = function () {
        var t = tbl(), on = isTable(), calOn = !!(view().calibrate && t), st = root.style;
        root.classList.toggle('vtt-table', on);
        if (!(on || calOn)) {
          if (was) { ['left', 'top', 'right', 'bottom', 'width', 'height', 'transform', 'transformOrigin'].forEach(function (k) { st[k] = ''; }); pz.locked = false; was = false; pz._placed = false; }
          return;
        }
        was = true;
        var W = window.innerWidth, H = window.innerHeight, m = t.m, w = Math.max(50, W - m[3] - m[1]), h = Math.max(50, H - m[0] - m[2]), r = t.rot;
        st.left = m[3] + 'px'; st.top = m[0] + 'px'; st.right = 'auto'; st.bottom = 'auto';
        if (r === 90 || r === 270) {
          st.width = h + 'px'; st.height = w + 'px'; st.transformOrigin = '0 0';
          st.transform = r === 90 ? 'translateX(' + w + 'px) rotate(90deg)' : 'translateY(' + h + 'px) rotate(-90deg)';
        } else { st.width = w + 'px'; st.height = h + 'px'; st.transformOrigin = '50% 50%'; st.transform = r === 180 ? 'rotate(180deg)' : ''; }
        root.style.setProperty('--in', t.ppi + 'px');
        if (on) {           // клетка = дюйм; левый верхний угол экрана — угол клетки (ox, oy)
          var g = api.grid(), z = t.ppi / g.px, v = view();
          pz.locked = true; pz.z = z; pz.tx = -(g.ox + (v.ox || 0) * g.px) * z; pz.ty = -(g.oy + (v.oy || 0) * (g.py || g.px)) * z; pz.apply(false);
        } else pz.locked = false;
      };
      var shiftMsg = function () {
        var sh = view().shift || {}; if (!sh.n || sh.n === lastShift) return; lastShift = sh.n; if (!isTable()) return;
        var dx = -sh.dx, dy = -sh.dy, parts = [];           // миниатюры едут вместе с картинкой — против сдвига вида
        if (dx) parts.push(cellsWord(Math.abs(dx)) + ' ' + (dx > 0 ? '→' : '←'));
        if (dy) parts.push(cellsWord(Math.abs(dy)) + ' ' + (dy > 0 ? '↓' : '↑'));
        if (!msg) { msg = document.createElement('div'); msg.className = 'vtt-shiftmsg'; root.appendChild(msg); }
        var text = 'Сдвиньте миниатюры на ' + parts.join(' и ');
        msg.innerHTML = (view().edges === 2 ? '<span class="far">' + esc(text) + '</span>' : '') +
          '<i style="transform: rotate(' + Math.round(Math.atan2(dy, dx) * 180 / Math.PI) + 'deg)">➜</i><span>' + esc(text) + '</span>';
        msg.hidden = false; clearTimeout(timer); timer = setTimeout(function () { msg.hidden = true; }, 5000);
      };
      var calib = function () {
        var t = tbl(), on = !!(view().calibrate && t);
        if (!on) { if (cal) cal.hidden = true; return; }
        if (!cal) { cal = document.createElement('div'); cal.className = 'vtt-calib'; root.appendChild(cal); }
        var mm = t.ppi / 25.4, ticks = '';
        for (var i = 0; i <= 20; i++) ticks += '<i style="left:' + (i * 10 * mm).toFixed(2) + 'px"' + (i % 5 === 0 ? ' class="big"' : '') + '>' + (i % 2 === 0 ? '<b>' + i + '</b>' : '') + '</i>';
        cal.innerHTML = '<h2>Калибровка «ТВ на столе» · ' + esc(t.name) + '</h2>' +
          '<div class="vc-ruler" style="width:' + (200 * mm).toFixed(2) + 'px">' + ticks + '</div><p>Линейка 20 см, мерьте по рискам.</p>' +
          '<div class="vc-row"><div class="vc-card" style="width:' + (85.6 * mm).toFixed(2) + 'px;height:' + (54 * mm).toFixed(2) + 'px">85,6 × 54 мм</div>' +
          '<p>Приложите банковскую карту или линейку.<br>Подгоняйте с пульта, пока не совпадёт.</p></div>' +
          '<div class="vc-grid"></div><p>Клетки по 1 дюйму (2,54 см)</p><p class="vc-now">Сейчас: ' + num(t.ppi) + ' px на дюйм</p>' +
          '<span class="vc-c tl"></span><span class="vc-c tr"></span><span class="vc-c bl"></span><span class="vc-c br"></span>';
        cal.hidden = false;
      };
      var edges = function () {
        if (!isTable()) { if (near) { near.remove(); far.remove(); near = far = null; } return; }
        if (!near) { near = document.createElement('div'); near.className = 'vtt-edge near'; far = document.createElement('div'); far.className = 'vtt-edge far'; root.appendChild(near); root.appendChild(far); }
        var strip = root.querySelector(':scope > [data-vtt-strip]'), plate = root.querySelector(':scope > [data-vtt-plate]');
        var h = (plate && !plate.hidden ? '<div class="vtt-plate">' + plate.innerHTML + '</div>' : '') + (strip && strip.innerHTML ? '<div class="vtt-tvstrip">' + strip.innerHTML + '</div>' : '');
        near.innerHTML = h; far.innerHTML = view().edges === 2 ? h : '';
      };
      var all = function () { layout(); calib(); edges(); shiftMsg(); };
      api.on('tv', all); api.on('combat', edges); api.on('field', layout);
      all();
      return;
    }

    /* ================= вкладка «ТВ» у Мастера ================= */
    if (!GM) return;
    var prev = api.tvExtra, step = 1;
    function seg(attr, val, text, on) { return '<button type="button" data-tbl="' + attr + '" data-v="' + val + '" aria-pressed="' + (on ? 'true' : 'false') + '">' + text + '</button>'; }
    function btn(attr, val, text, tip) { return '<button type="button" class="btn btn-small btn-ghost" data-tbl="' + attr + '" data-v="' + val + '"' + (tip ? ' data-tip="' + tip + '"' : '') + '>' + text + '</button>'; }
    api.tvExtra = function () {
      var v = view(), t = tbl(), c = (S.tv || {}).calib || {profiles: [], cur: ''}, table = v.mode === 'table';
      var h = (prev ? prev() : '') + '<h4 class="vtt-tbl-h">Где телевизор</h4><div class="seg">' + seg('mode', 'wall', 'На стене', !table) + seg('mode', 'table', 'На столе', table) + '</div>';
      if (table && t) {
        h += '<p class="vtt-muted">На столе клетка ровно в дюйм, под миниатюры: ' + num(t.ppi) + ' px' + (t.done ? '' : ' <b>(не откалибровано)</b>') + ', на экране ' + Math.floor(t.cols) + ' × ' + Math.floor(t.rows) +
          ' клеток. Камера не двигается, поле сдвигается только целыми клетками, а телевизор покажет, куда переставить миниатюры.</p>' +
          '<div class="row vtt-tbl-pad">' + btn('shift', '-1,0', '←', 'Показать то, что левее') + btn('shift', '0,-1', '↑', 'Показать то, что выше') + btn('shift', '0,1', '↓', 'Показать то, что ниже') + btn('shift', '1,0', '→', 'Показать то, что правее') +
          '<label>по <select data-tbl-step><option value="1"' + (step === 1 ? ' selected' : '') + '>1</option><option value="5"' + (step === 5 ? ' selected' : '') + '>5</option><option value="10"' + (step === 10 ? ' selected' : '') + '>10</option></select> кл.</label>' +
          btn('center', '', 'По центру') + '</div>' +
          '<div class="row"><span>Плашка хода:</span><div class="seg">' + seg('edges', '1', 'у одного края', v.edges !== 2) + seg('edges', '2', 'у двух краёв', v.edges === 2) + '</div></div>';
      }
      h += '<details class="vtt-tbl-cal"' + (v.calibrate ? ' open' : '') + '><summary>Калибровка телевизора</summary>' +
        '<label>Калибровка<select data-tbl-pick>' + c.profiles.map(function (n) { return '<option' + (n === c.cur ? ' selected' : '') + '>' + esc(n) + '</option>'; }).join('') + '</select></label>' +
        '<div class="row">' + btn('calib_show', v.calibrate ? '0' : '1', v.calibrate ? 'Убрать экран калибровки' : 'Показать экран калибровки на ТВ') + '</div>';
      if (v.calibrate && t) {
        h += '<p class="vtt-muted">Приложите к экрану линейку (20 см) или банковскую карту и подгоняйте, пока не совпадёт. Сейчас: <b>' + num(t.ppi) + ' px на дюйм</b>.</p>' +
          '<div class="row"><span>Линейка на ТВ:</span>' + btn('calib_adj', '-5', '−5 мм', 'Линейка на экране длиннее настоящей') + btn('calib_adj', '-1', '−1 мм') + btn('calib_adj', '1', '+1 мм') + btn('calib_adj', '5', '+5 мм', 'Линейка на экране короче настоящей') + '</div>' +
          '<div class="row"><label>Ширина картинки, см <input type="text" inputmode="decimal" size="6" data-tbl-in="cm" placeholder="121,8"></label>' + btn('calib_width', '', 'Задать', 'Мерьте саму картинку, а не рамку телевизора') + '</div>' +
          '<div class="row"><span>Поля, px:</span>' + ['t', 'r', 'b', 'l'].map(function (k, i) { return '<label>' + ['верх', 'право', 'низ', 'лево'][i] + ' <input type="number" min="0" max="300" style="width:4.2em" data-tbl-in="' + k + '" value="' + t.m[i] + '"></label>'; }).join('') + btn('calib_margin', '', 'Задать', 'Если телевизор обрезает края картинки') + '</div>' +
          '<div class="row"><span>Поворот:</span><div class="seg">' + [0, 90, 180, 270].map(function (r) { return seg('calib_rot', r, r + '°', t.rot === r); }).join('') + '</div></div>' +
          '<div class="row"><label>Сохранить как <input type="text" maxlength="40" size="14" data-tbl-in="name" placeholder="Гостиная, 55″"></label>' + btn('calib_save', '', 'Сохранить') + (c.profiles.length > 1 ? btn('calib_del', '', 'Удалить эту') : '') + '</div>';
      }
      return h + '</details>';
    };
    var pane = root.querySelector('[data-vtt-pane=tv]');
    function post(fields) { return api.post(U.tv, fields).then(function (j) { if (j && j.ok && j.tv) api.apply({tv: j.tv}); return j; }); }
    function val(k) { var el = pane.querySelector('[data-tbl-in=' + k + ']'); return el ? el.value.trim() : ''; }
    if (pane) {
      pane.addEventListener('click', function (e) {
        var b = e.target.closest('[data-tbl]'); if (!b) return;
        var a = b.dataset.tbl, v = b.dataset.v, c = (S.tv || {}).calib || {};
        if (a === 'mode') post({action: 'mode', mode: v});
        else if (a === 'edges') post({action: 'edges', n: v});
        else if (a === 'shift') { var d = v.split(','); post({action: 'shift', dx: d[0] * step, dy: d[1] * step}); }
        else if (a === 'center') post({action: 'center'});
        else if (a === 'calib_show') post({action: 'calib_show', on: v});
        else if (a === 'calib_adj') post({action: 'calib_adj', mm: v});
        else if (a === 'calib_width') post({action: 'calib_width', cm: val('cm')});
        else if (a === 'calib_margin') post({action: 'calib_margin', t: val('t'), r: val('r'), b: val('b'), l: val('l')});
        else if (a === 'calib_rot') post({action: 'calib_rot', rot: v});
        else if (a === 'calib_save') post({action: 'calib_save', name: val('name')}).then(function (j) { if (j && j.ok) api.toast('ok', 'Калибровка сохранена.'); });
        else if (a === 'calib_del') post({action: 'calib_del', name: c.cur});
      });
      pane.addEventListener('change', function (e) {
        if (e.target.matches('[data-tbl-step]')) step = +e.target.value || 1;
        else if (e.target.matches('[data-tbl-pick]')) post({action: 'calib_pick', name: e.target.value});
      });
    }
  };
})();
