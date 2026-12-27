/* Поле, фаза 12: погоня.
   У всех: дорожка «бегущие фишки» внизу поля — участники по расстоянию, промежутки в футах, раунд; последнее
   осложнение (на телевизоре — крупно на несколько секунд). У Мастера: окно «Погоня» (⋯ → Погоня или кнопка на дорожке):
   начать с выделенными фишками (кто убегает, местность, фора), «Ход», «Рывок», истощение, выбыл, местность (город, дикая или своя таблица Мастера), осложнение по кости
   (бросает сходивший, достаётся следующему по очереди или кому решит Мастер), следующий раунд, закончить. Спасбросок или проверка героя из осложнения — сразу окном у игрока. Сервер: turntables/vtt_chase.py (/map/<id>/chase). Подключается из static/vtt.js. */
(function () {
  'use strict';
  window.VTTChase = function (api) {
    var S = api.S, root = api.root, stage = api.stage, U = api.urls, esc = api.esc, ic = api.ic, toast = api.toast;
    var GM = api.mode === 'gm' && root.dataset.as !== 'tv', TV = api.mode === 'tv';
    var bar = null, dlg = null, lastN = null, flash = null, flashTimer = 0, key = '';
    function chase() { return (S.field || {}).chase || null; }
    function letter(n) { return esc((n || '?').trim().charAt(0).toUpperCase()); }
    function isPc(r) { return r.key === undefined || /^pc:/.test(r.key); }   // фишка героя (в старых погонях ключа нет — сервер разберётся)
    function alive(c) { return c.runners.filter(function (r) { return !r.out; }).sort(function (a, b) { return b.pos - a.pos; }); }

    /* ---------- дорожка ---------- */
    function drawBar() {
      var c = chase(), k = JSON.stringify(c || 0);
      if (k === key) return; key = k;
      if (!c) { if (bar) { bar.remove(); bar = null; } lastN = null; return; }
      if (!bar) { bar = document.createElement('div'); bar.className = 'vtt-ui vtt-chase'; stage.appendChild(bar); bar.addEventListener('click', function (e) { if (GM && e.target.closest('[data-chase-open]')) open(); }); }
      var rs = alive(c), lo = rs.length ? rs[rs.length - 1].pos : 0, hi = rs.length ? rs[0].pos : 1, span = Math.max(1, hi - lo);
      var h = '<div class="vc-head"><b>Погоня</b> · раунд ' + c.round + ' · ' + esc(c.terrain_name || '') + (GM ? ' <button type="button" class="btn btn-small" data-chase-open>Управление</button>' : '') + '</div><div class="vc-lane">';
      rs.forEach(function (r, i) {
        var x = 6 + 88 * (r.pos - lo) / span;
        h += '<span class="vc-run s-' + r.side + '" style="left:' + x.toFixed(2) + '%"><i>' + letter(r.name) + '</i><em>' + esc(r.name) + '</em></span>';
        if (i) { var prev = rs[i - 1], mid = 6 + 88 * ((r.pos + prev.pos) / 2 - lo) / span; if (prev.pos - r.pos > 0) h += '<span class="vc-gap" style="left:' + mid.toFixed(2) + '%">' + (prev.pos - r.pos) + ' фт.</span>'; }
      });
      h += '</div>' + (c.last ? '<div class="vc-last"><b>' + esc(c.last.who) + ':</b> ' + esc(c.last.text) + '</div>' : '');
      bar.innerHTML = h;
      var n = c.last ? c.last.n : 0;
      if (lastN !== null && n && n !== lastN && !GM) showFlash(c.last);      // новое осложнение — крупно
      lastN = n;
    }
    function showFlash(last) {
      if (!flash) { flash = document.createElement('div'); flash.className = 'vtt-chaseflash'; root.appendChild(flash); }
      flash.innerHTML = '<b>' + esc(last.who) + '</b><span>' + esc(last.text) + '</span>'; flash.hidden = false;
      clearTimeout(flashTimer); flashTimer = setTimeout(function () { flash.hidden = true; }, TV ? 9000 : 6000);
    }

    /* ---------- окно Мастера ---------- */
    function post(fields) { return api.post(U.chase, fields).then(function (j) { if (j && j.ok && j.note) toast('info', j.note); return j; }); }
    function open() {
      if (!dlg) {
        dlg = document.createElement('dialog'); dlg.className = 'modal vtt-dlg vtt-chasedlg'; dlg.id = 'vtt-chase';
        root.appendChild(dlg);
        dlg.addEventListener('click', onClick);
        dlg.addEventListener('change', function (e) { if (e.target.matches('[data-ch-terrain]') && chase()) post({action: 'terrain', terrain: e.target.value}); });
      }
      drawDlg(); if (!dlg.open) dlg.showModal();
    }
    function drawDlg() {
      if (!dlg) return;
      var c = chase(), h = '<h2>Погоня</h2>';
      var terr = function (v, bare) {   // bare — в строке раунда: без подписи над списком, чтобы список стоял вровень с «Раундом» и кнопкой
        var opt = function (k, n) { return '<option value="' + esc(k) + '"' + (v === k ? ' selected' : '') + '>' + esc(n) + '</option>'; }, own = (S.field || {}).chase_own || [];
        var s = '<select data-ch-terrain aria-label="Местность">' + opt('city', 'Город') + opt('wild', 'Дикая местность') +
          (own.length ? '<optgroup label="Свои таблицы">' + own.map(function (t) { return opt(t.k, t.name + (t.die !== 20 ? ' (к' + t.die + ')' : '')); }).join('') + '</optgroup>' : '') + '</select>';
        return bare ? s : '<label>Где ' + s + '</label>';
      };
      if (!c) {
        var sel = api.selected().map(function (id) { return S.tokens[id]; });
        h += '<p class="vtt-muted">Погоня показывает дорожку с расстояниями: кто впереди и на сколько футов. Выделите на поле фишки участников, отметьте, кто убегает, и начните. Бой при этом не меняется.</p>';
        if (sel.length < 2) h += '<p><b>Выделите на поле хотя бы две фишки</b> (рамкой или с Shift) и откройте окно снова.</p>';
        else h += '<ul class="vtt-list">' + sel.map(function (t) { return '<li><span class="nm"><b>' + esc(t.name) + '</b></span><label class="switch sw-line"><input type="checkbox" data-ch-q="' + t.id + '"' + (t.side === 'enemy' ? ' checked' : '') + '><span class="slider"></span> убегает</label></li>'; }).join('') + '</ul>' +
          '<div class="row">' + terr('city') + '<label>Фора беглецов, фт. <input type="number" min="5" max="2000" step="5" value="60" data-ch-gap style="width:6em"></label></div>' +
          '<p class="vtt-chown"><a href="/campaign/' + window.LIVE.cid + '/tables/new?chase=1">' + ic('u-plus') + ' Своя таблица осложнений</a></p>';
        h += '<form method="dialog" class="row">' + (sel.length >= 2 ? '<button type="button" class="btn" data-ch="start">Начать погоню</button>' : '') + '<button class="btn btn-ghost">Закрыть</button></form>';
        dlg.innerHTML = h; return;
      }
      var order = alive(c), outs = c.runners.filter(function (r) { return r.out; });
      h += '<div class="row"><b>Раунд ' + c.round + '</b>' + terr(c.terrain, true) + '<button type="button" class="btn btn-small" data-ch="round">Следующий раунд</button></div>';
      h += '<ul class="vtt-list vtt-chlist">' + order.concat(outs).map(function (r, i) {
        var over = r.dashes > r.free, gap = !r.out && i ? order[i - 1].pos - r.pos : null;
        return '<li class="' + (r.out ? 'out' : '') + '"><span class="nm"><b>' + esc(r.name) + ' <i class="vc-side s-' + r.side + '">' + (r.side === 'quarry' ? 'беглец' : 'преследует') + '</i></b>' +
          '<small>' + (r.out ? 'выбыл' : r.pos + ' фт.' + (gap != null ? ' · до бегущего впереди ' + gap + ' фт.' : ' · впереди всех')) + ' · скорость ' + (r.pace != null ? r.pace : r.speed) + ' · рывки <b class="' + (over ? 'vc-over' : '') + '">' + r.dashes + ' из ' + r.free + '</b>' +
          (r.exh ? ' · истощение ' + r.exh + (r.exh >= 2 ? ': скорость вдвое меньше' : '') : '') + '</small></span>' +
          (r.out ? '<button type="button" class="btn btn-small btn-ghost" data-ch="back" data-id="' + r.id + '">Вернуть</button>' :
            '<span class="vc-acts">' + ((r.modes || []).length ? '<span class="seg vc-ways" role="group" aria-label="Чем движется: ' + esc(r.name) + '">' + r.modes.map(function (m) {
              return '<button type="button" data-ch="mode" data-id="' + r.id + '" data-mode="' + m.k + '" aria-pressed="' + !!m.on + '" aria-label="' + esc(m.name) + ', ' + m.ft + ' фт." data-tip="' + esc(m.name) + '|' + m.ft + ' фт. за ход">' + ic(m.icon) + ' ' + m.ft + '</button>';
            }).join('') + '</span>' : '') + '<button type="button" class="btn btn-small" data-ch="move" data-id="' + r.id + '" data-tip="Движение на скорость">Ход</button>' +
            '<button type="button" class="btn btn-small" data-ch="dash" data-id="' + r.id + '" data-tip="Движение и Рывок: две скорости">Рывок</button>' +
            '<button type="button" class="btn btn-small btn-ghost" data-ch="exh" data-id="' + r.id + '" data-tip="Провалил проверку Телосложения: +1 уровень истощения">+ истощ.</button>' +
            '<button type="button" class="icon-btn" data-ch="out" data-id="' + r.id + '" aria-label="Выбыл: пойман, ушёл или сдался" data-tip="Выбыл: пойман, ушёл или сдался">×</button></span>') + '</li>';
      }).join('') + '</ul>';
      if (order.length) h += '<div class="vtt-chcomp"><b>' + (c.ask ? 'Конец хода: ' + esc(c.ask.name) : 'Осложнение') + '</b><div class="row"><label>Выпало на к' + (c.die || 20) + ' <input type="number" min="1" max="' + (c.die || 20) + '" data-ch-roll></label>' +
        '<label>Кому достанется <select data-ch-to>' + order.filter(function (r) { return !c.ask || r.id !== c.ask.id || order.length === 1; }).map(function (r) {
          return '<option value="' + r.id + '"' + (r.id === c.next ? ' selected' : '') + '>' + esc(r.name) + '</option>'; }).join('') + '</select></label>' +
        '<button type="button" class="btn btn-small" data-ch="comp" data-id="' + (c.ask ? c.ask.id : '') + '" data-tip="Осложнение|спасбросок или проверка героя — сразу окном у игрока">Осложнение</button></div></div>';
      if (c.last) h += '<p class="vtt-enc"><b>' + esc(c.last.who) + ', к' + (c.last.die || 20) + ': ' + c.last.roll + (c.last.by ? ', бросок: ' + esc(c.last.by) : '') + '</b><small>' + esc(c.last.text) + (c.last.asked ? ' <span class="vtt-muted">У игрока окно: ' + esc(c.last.asked) + '.' + (c.last.gs ? ' <a href="/campaign/' + window.LIVE.cid + '/party#gs-' + c.last.gs + '">Применить на «Отряде»</a>' : '') + '</span>' : '') + '</small>' +
        (c.last.do ? '<button type="button" class="btn btn-small btn-ghost" data-rtable="' + esc(c.last.do.key) + '" data-roll="' + c.last.do.at + '" data-who="' + esc(c.last.do.who) + '">' + esc(c.last.do.text) + '</button>' : '') + '</p>';
      h += '<p class="vtt-muted">' + ['dash', 'comp', 'escape'].map(function (k) { return esc((c.notes || {})[k] || ''); }).join(' ') + '</p>' +
        '<form method="dialog" class="row"><button type="button" class="btn btn-danger" data-ch="end">Закончить погоню</button><button class="btn btn-ghost">Закрыть</button></form>';
      dlg.innerHTML = h;
    }
    function onClick(e) {
      var b = e.target.closest('[data-ch]'); if (!b) return;
      var a = b.dataset.ch, id = b.dataset.id;
      if (a === 'start') {
        var ids = api.selected(), q = [];
        dlg.querySelectorAll('[data-ch-q]').forEach(function (x) { if (x.checked) q.push(+x.dataset.chQ); });
        post({action: 'start', ids: JSON.stringify(ids), quarry: JSON.stringify(q), terrain: dlg.querySelector('[data-ch-terrain]').value, gap: dlg.querySelector('[data-ch-gap]').value});
      } else if (a === 'comp') {
        var inp = dlg.querySelector('[data-ch-roll]'), to = dlg.querySelector('[data-ch-to]').value;
        if (!inp.value) { toast('info', 'Впишите, что выпало на к' + (chase().die || 20) + '.'); inp.focus(); return; }
        post({action: 'comp', id: id || to, to: to, roll: inp.value});
      } else if (a === 'exh') post({action: 'exh', id: id, d: 1});
      else if (a === 'mode') post({action: 'mode', id: id, mode: b.dataset.mode});
      else if (a === 'out') post({action: 'out', id: id, on: 1});
      else if (a === 'back') post({action: 'out', id: id, on: 0});
      else if (a === 'end') post({action: 'end'}).then(function () { dlg.close(); });
      else post({action: a, id: id});
    }
    if (GM) root.addEventListener('click', function (e) { var b = e.target.closest('[data-vtt-menu=chase]'); if (b) { var d = b.closest('details'); if (d) d.open = false; open(); } });

    api.on('field', function () { drawBar(); if (dlg && dlg.open) drawDlg(); });
    drawBar();
  };
})();
