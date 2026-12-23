/* Добровольное участие и совместная ведомость общей добычи. */
(function () {
  'use strict';
  var deals = [], dialog, shown, dirty = false, sending = false, dismissed = {}, opening = null;
  function esc(v) { var e = document.createElement('span'); e.textContent = String(v); return e.innerHTML; }
  function mine(d) { return d.chars.filter(function (c) { return c.mine; }); }
  function joined(d) { return mine(d).some(function (c) { return d.data.participants.includes(c.id); }); }
  function summary(d) {
    return d.data.pool.items.map(function (i) { return i.name + ' ×' + i.qty; }).concat(d.coins.filter(function (c) { return d.data.coin_pool[c[0]]; }).map(function (c) { return d.data.coin_pool[c[0]] + ' ' + c[1]; })).join(', ');
  }
  // картинка находки (turntables/item_pics.py): значок или своя
  function pic(d, id) {
    var all = d.pics || {}, p = all[id];
    if (!p) return Object.keys(all).length ? '<span class="deal-pic"></span>' : '';           // названия в столбце стоят ровно
    return '<span class="deal-pic" aria-hidden="true">' + (p.i ? '<svg><use href="' + esc(p.i) + '"></use></svg>' : '<img src="' + esc(p.s) + '" alt="">') + '</span>';
  }
  function button(action, label) { return '<button type="button" class="btn btn-ghost" data-action="' + action + '">' + label + '</button>'; }
  var LY = window.Layers || {may: function () { return true; }, show: function () {}, hide: function () {}, dialog: function () { return null; }};
  function close() { if (shown) dismissed[shown.data.id] = true; dialog.close(); dirty = false; LY.hide('deal'); }
  // окно поважнее (бросок, заставка, послание): ведомость закрывается, набранное в ней сохраняется, потом она возвращается
  function layer() {
    return {el: dialog, card: dialog, label: 'делёж добычи',
            yield: function () { if (dialog.open) dialog.close(); }, resume: function () { if (shown && !dialog.open) dialog.showModal(); }};
  }
  function render(d, invite) {
    shown = d; dirty = false;
    var p = d.data, members = d.chars.filter(function (c) { return p.participants.includes(c.id); });
    var editable = d.can_edit && (joined(d) || d.admin), disabled = editable ? '' : ' disabled';
    var h = '<header class="deal-header"><div><span class="deal-eyebrow">ОБЩИЙ СУНДУК</span><h2 id="deal-title">' + (invite ? 'Делим находки?' : 'Раздел добычи') + '</h2></div>' + button('close', 'Закрыть') + '</header>';
    h += '<p class="deal-summary">' + esc(summary(d)) + '</p><div class="deal-members">';
    d.chars.forEach(function (c) {
      var active = p.participants.includes(c.id);
      h += '<div class="deal-member' + (active ? ' active' : '') + '"><b>' + esc(c.name) + '</b><span>' + (active ? (p.agreed.includes(c.id) ? '✓ Доля подтверждена' : 'Участвует') : ((p.declined || []).includes(c.id) ? 'Не участвует' : 'Приглашён')) + '</span></div>';
    });
    h += '</div>';
    if (invite) {
      h += '<p>Присоединитесь, чтобы распределить находки вместе. Можно отказаться и присоединиться позже во вкладке «Добыча».</p><div class="deal-actions">' + button('join', 'Присоединиться') + button('decline', 'Отказаться') + '</div>';
    } else {
      if (!joined(d) && mine(d).length && d.can_edit) h += '<div class="deal-actions">' + button('join', 'Присоединиться к разделу') + '</div>';
      h += '<p class="muted small">Распределите находки и сохраните предложение. Правки сбрасывают согласия. Остаток сохранится в сундуке.</p>';
      function field(cls, id, key, value, label) { return '<input aria-label="' + esc(label) + '" class="' + cls + '" data-id="' + id + '" data-key="' + key + '" type="number" min="0" step="1" value="' + (value || 0) + '"' + disabled + '>'; }
      if (members.length) {
        h += '<div class="deal-table-wrap"><table class="deal-table"><thead><tr><th>Находка / в сундуке</th>' + members.map(function (c) { return '<th>' + esc(c.name) + '</th>'; }).join('') + '</tr></thead><tbody>';
        p.pool.items.forEach(function (i) {
          h += '<tr><th>' + pic(d, i.id) + esc(i.name) + '<small>Доступно: ' + i.qty + '</small></th>';
          members.forEach(function (c) { h += '<td>' + field('deal-item', i.id, c.id, (p.items[i.id] || {})[c.id], i.name + ' — ' + c.name) + '</td>'; }); h += '</tr>';
        });
        d.coins.forEach(function (coin) {
          h += '<tr><th>' + esc(coin[1]) + '<small>Доступно: ' + p.coin_pool[coin[0]] + '</small></th>';
          members.forEach(function (c) { h += '<td>' + field('deal-coin', c.id, coin[0], (p.coins[c.id] || {})[coin[0]], coin[1] + ' — ' + c.name) + '</td>'; }); h += '</tr>';
        });
        h += '</tbody></table></div>';
      } else h += '<p>Пока никто не присоединился.</p>';
      h += '<div class="deal-actions">';
      if (editable && members.length) h += button('edit', 'Сохранить предложение') + button('equal', 'Монеты поровну') + '<label class="check"><input type="checkbox" class="deal-exchange"> Есть где разменять монеты</label>';
      mine(d).forEach(function (c) { if (d.can_edit && p.participants.includes(c.id) && !p.agreed.includes(c.id)) h += '<button class="btn" data-action="agree" data-character="' + c.id + '">Подтвердить долю: ' + esc(c.name) + '</button>'; });
      if (joined(d) && d.can_edit) h += button('decline', 'Не участвовать');
      if (d.admin) h += button('force', 'Завершить без всех согласий');
      h += '</div>';
    }
    dialog.innerHTML = h + '<p class="deal-error" role="status"></p>';
  }
  function open(d, invite) {
    if (!dialog) {
      dialog = document.createElement('dialog'); dialog.className = 'modal loot-deal'; dialog.setAttribute('aria-labelledby', 'deal-title'); dialog.setAttribute('data-layer', 'deal'); document.body.appendChild(dialog);
      dialog.addEventListener('cancel', function (e) { e.preventDefault(); close(); });
      dialog.addEventListener('input', function (e) { if (e.target.matches('.deal-item,.deal-coin')) dirty = true; });
      dialog.addEventListener('click', function (e) { var b = e.target.closest('[data-action]'); if (b) act(b.dataset.action, b.dataset.character); });
    }
    render(d, invite); if (!dialog.open) dialog.showModal();
    LY.show('deal', layer());
  }
  function post(cid, payload) {
    var f = new FormData(); f.set('csrf_token', window.LIVE.csrf); f.set('payload', JSON.stringify(payload));
    return fetch('/campaign/' + cid + '/loot/deal', {method: 'POST', body: f, credentials: 'same-origin'}).then(function (r) { return r.json().then(function (j) { if (!r.ok || !j.ok) throw Error(j.error || 'Действие недоступно.'); return j; }); });
  }
  function act(action, character) {
    if (action === 'close') { close(); return; }
    if (sending) return;
    if (dirty && action !== 'edit' && action !== 'decline') { dialog.querySelector('.deal-error').textContent = 'Сначала сохраните предложение.'; return; }
    if (action === 'force' && !confirm('Завершить делёж без всех согласий?')) return;
    var d = shown, p = {action: action, character: character, revision: d.revision, deal_id: d.data.id};
    if (action === 'edit') {
      p.participants = d.data.participants; p.items = {}; p.coins = {};
      dialog.querySelectorAll('.deal-item,.deal-coin').forEach(function (x) { var dst = x.classList.contains('deal-item') ? p.items : p.coins; (dst[x.dataset.id] || (dst[x.dataset.id] = {}))[x.dataset.key] = x.value; });
    }
    if (action === 'equal') p.exchange = dialog.querySelector('.deal-exchange').checked;
    sending = true;
    post(d.cid, p).then(function (r) { dirty = false; if (action === 'decline' || r.complete) close(); if (action === 'join') dismissed[d.data.id] = true; if (window.livePoll) window.livePoll(true); }).catch(function (err) { var latest = deals.find(function (x) { return x.cid === d.cid; }); if (latest && latest.revision !== d.revision) render(latest, false); dialog.querySelector('.deal-error').textContent = err.message; }).finally(function () { sending = false; });
  }
  document.addEventListener('click', function (e) {
    var b = e.target.closest('[data-loot-start]'); if (!b || sending) return;
    var cid = Number(b.dataset.lootStart), d = deals.find(function (x) { return x.cid === cid; });
    if (d) { open(d, false); return; }
    sending = true;
    post(cid, {action: 'start'}).then(function () { opening = cid; if (window.livePoll) window.livePoll(true); }).catch(function (err) { b.parentElement.querySelector('.deal-lobby-error').textContent = err.message; }).finally(function () { sending = false; });
  });
  document.addEventListener('live:refreshed', function () { window.lootDealLive(deals); });
  document.addEventListener('layers:free', function () { if (!dialog || !dialog.open) window.lootDealLive(deals); });
  window.lootDealSuspend = function () { if (dialog && dialog.open) close(); };
  window.lootDealLive = function (list) {
    deals = list;
    document.querySelectorAll('[data-loot-cid]').forEach(function (box) {
      var d = list.find(function (x) { return x.cid === Number(box.dataset.lootCid); });
      box.querySelector('.deal-lobby-summary').textContent = d ? 'Идёт раздел: ' + summary(d) + '. Участвуют: ' + (d.chars.filter(function (c) { return d.data.participants.includes(c.id); }).map(function (c) { return c.name; }).join(', ') || 'пока никто') : box.dataset.lootIdle || '';
      var b = box.querySelector('[data-loot-start]'); if (b) b.textContent = d ? (joined(d) || d.admin ? 'Открыть раздел добычи' : 'Посмотреть и присоединиться') : 'Начать раздел добычи';
    });
    if (dialog && dialog.open) {
      var d = list.find(function (x) { return x.cid === shown.cid && x.data.id === shown.data.id; });
      if (!d) { close(); shown = null; }
      else if (!dirty && !sending && d.revision !== shown.revision) render(d, !joined(d) && !d.admin && !dismissed[d.data.id]);
      else if (dirty && d.revision !== shown.revision) dialog.querySelector('.deal-error').textContent = 'Ведомость обновилась. При сохранении загрузится актуальная версия.';
      return;
    }
    if (document.hidden || (window.FX && FX.busy()) || !LY.may('deal') || LY.dialog() || (document.getElementById('check-modal') && !document.getElementById('check-modal').hidden)) return;
    var invite = list.find(function (d) { return d.can_edit && !dismissed[d.data.id] && mine(d).some(function (c) { return !d.data.participants.includes(c.id) && !(d.data.declined || []).includes(c.id); }); });
    var started = list.find(function (d) { return d.cid === opening; });
    if (started) { opening = null; open(started, false); }
    else if (invite) open(invite, true);
  };
})();
