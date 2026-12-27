/* Живая игра: трекеры, автообновление вкладки «Отряд», проверки концентрации, «Ваш ход!».
   Настройки приходят из window.LIVE = {url, cid, csrf}. */
(function () {
  'use strict';
  var CFG = window.LIVE || {};
  var $ = function (s, r) { return (r || document).querySelector(s); };
  var esc = function (s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]; }); };

  /* ---------- номер запроса: защита от повторной отправки (app.py → request_key_seen) ----------
     Каждое нажатие уходит со своим случайным номером (поле rk). Сервер запоминает номер вместе с самим изменением и второй раз
     тот же номер не применяет. Если связь оборвалась и неясно, дошёл ли запрос, номер помнится здесь две минуты: повтор того же
     действия уйдёт с ним же — урон не запишется дважды. Пользуются: трекер (ниже), окно «Действие», поле (static/vtt-tools.js). */
  var RK = window.RK = (function () {
    var lost = {};
    function fresh() {
      var a = new Uint8Array(12), s = '', i;
      try { crypto.getRandomValues(a); } catch (e) { for (i = 0; i < a.length; i++) a[i] = Math.floor(Math.random() * 256); }
      for (i = 0; i < a.length; i++) s += (a[i] + 256).toString(16).slice(1);
      return s;
    }
    function sig(url, fd) {
      var p = [];
      fd.forEach(function (v, k) { if (k !== 'csrf_token' && k !== 'rk') p.push(k + '=' + v); });
      return url + '?' + p.join('&');
    }
    return {
      fresh: fresh,
      put: function (url, fd) { var s = sig(url, fd), f = lost[s]; fd.set('rk', f && Date.now() - f.t < 120000 ? f.k : fresh()); return s; },
      lost: function (s, fd) { lost[s] = {k: fd.get('rk'), t: Date.now()}; },
      done: function (s) { delete lost[s]; }
    };
  })();

  /* ---------- трекер ---------- */
  function send(t, fd) {
    if (t.classList.contains('busy')) return;      // уже отправляется: второй Enter не должен уйти вторым запросом
    fd.set('csrf_token', CFG.csrf);
    var sig = RK.put(t.dataset.url, fd);
    t.classList.add('busy');
    fetch(t.dataset.url, {method: 'POST', body: fd, credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}})
      .catch(function () { throw 'net'; })
      .then(function (r) { if (r.status === 403) throw 'forbidden'; if (!r.ok) throw r.status; return r.json(); })
      .then(function (j) {
        RK.done(sig);
        var tmp = document.createElement('div'); tmp.innerHTML = j.html.trim();
        if (j.ac && j.uid) document.querySelectorAll('[data-character-ac="' + j.uid + '"]').forEach(function(el) { el.textContent = j.ac.value; el.title = j.ac.manual ? 'Указан вручную' : j.ac.how; });
        if (j.ac && j.uid) {
          document.querySelectorAll('[data-auto-ac="' + j.uid + '"]').forEach(el => el.textContent = j.ac.auto);
          document.querySelectorAll('[data-ac-how="' + j.uid + '"]').forEach(el => el.textContent = j.ac.how);
        }
        var nt = tmp.firstElementChild;
        t.replaceWith(nt);
        // тот же герой на странице ещё и плиткой «Отряда», а она обновится, только когда окно закроют: снимок для анимаций — по свежему трекеру,
        // иначе урон, гибель и воскрешение сыграют все разом лишь при закрытии окна
        if (nt.dataset.fxKey) document.querySelectorAll('[data-fx-key]').forEach(function (el) { if (el !== nt && el.dataset.fxKey === nt.dataset.fxKey) fxCopy(el, nt); });
        if (window.FX) FX.scan();
        poll(true);
      })
      .catch(function (e) {
        t.classList.remove('busy');
        if (e === 'net' || typeof e === 'number') RK.lost(sig, fd);      // неясно, дошёл ли запрос: повтор уйдёт с тем же номером
        alert(e === 'forbidden' ? 'Сейчас менять нельзя: сессия не идёт или данные вносит Мастер.'
          : e === 'net' ? 'Нет связи. Нажмите ещё раз, когда связь вернётся: дважды не запишется.' : 'Не удалось сохранить. Обновите страницу.');
      });
  }
  document.addEventListener('click', function (e) {
    var t = e.target.closest('.tracker');
    var b = e.target.closest('button[data-op]');
    if (t && b && t.contains(b)) {
      var fd = new FormData();
      Object.keys(b.dataset).forEach(function (k) { if (k !== 'confirm') fd.set(k, b.dataset[k]); });
      if (b.dataset.confirm) window.sure(b.dataset.confirm).then(function (ok) { if (ok) send(t, fd); });
      else send(t, fd);
      return;
    }
    var d = e.target.closest('[data-dialog]');
    if (d) {
      var dlg = document.getElementById(d.dataset.dialog);
      if (dlg) { e.preventDefault(); dlg.showModal(); if (dlg.id === 'enemy-dialog') initEnemy(dlg); if (dlg.id === 'roll-dialog') loadRollPanel(dlg); }
      return;
    }
    var sbb = e.target.closest('[data-statblock]');
    if (sbb) {
      var sd = document.getElementById('statblock-dialog');
      if (sd) {
        sd.querySelector('.sb-body').innerHTML = '<p class="muted"><span class="fb-dots"><i></i><i></i><i></i></span> Загрузка…</p>';
        sd.showModal();
        fetch(sbb.dataset.statblock, {credentials: 'same-origin'}).then(function (r) { return r.text(); })
          .then(function (h) { sd.querySelector('.sb-body').innerHTML = h; });
      }
      return;
    }
    var q = e.target.closest('.enemy-queue');
    if (q) { queueEnemy(q.closest('form')); return; }
    var qx = e.target.closest('.setup-enemy-x');
    if (qx) { setupEnemies.splice(+qx.dataset.i, 1); renderSetupEnemies(); return; }
    var c = e.target.closest('[data-close-dialog]');
    if (c) { c.closest('dialog').close(); return; }
    // окно «Эффекты» в бою
    var fx = e.target.closest('.fx-btn');
    if (fx) openFx(JSON.parse(fx.dataset.fx));
    // «все / никого» в выборе участников боя
    var pa = e.target.closest('[data-pick-all]');
    if (pa) (pa.closest('form') || document).querySelectorAll('input[name="' + pa.dataset.pickAll + '"]').forEach(function (i) { i.checked = pa.dataset.v === '1'; });
  });
  function loadRollPanel(dlg) {
    var body = dlg.querySelector('.roll-dialog-body');
    body.innerHTML = '<p class="muted"><span class="fb-dots"><i></i><i></i><i></i></span> Загрузка…</p>';
    fetch(dlg.dataset.url + '?panel=1', {credentials: 'same-origin', cache: 'no-store'})
      .then(function (r) { if (!r.ok || r.redirected) throw new Error(); return r.text(); })
      .then(function (html) { if (dlg.open) { body.innerHTML = '<p class="roll-dialog-status" role="status"></p>' + html; rollPicked(body); } })
      .catch(function () { body.innerHTML = '<p class="flash flash-error">Не удалось открыть броски. <a href="' + dlg.dataset.url + '">Открыть страницу</a></p>'; });
  }
  /* выбранные проверки: счётчик в разделах и список ниже, у каждой — своя скрытая Сл */
  var rollDc = {};
  function rollPicked(scope) {
    (scope || document).querySelectorAll('.roll-ask').forEach(function (form) {
      form.querySelectorAll('.rq-checks').forEach(function (d) {
        var n = d.querySelectorAll('input[name=check]:checked').length, c = d.querySelector('.rq-count');
        if (c) { c.hidden = !n; c.textContent = n; }
      });
      var box = form.querySelector('.rq-picks'), list = box && box.querySelector('.rq-picks-list');
      if (!list) return;
      list.querySelectorAll('input.rq-dc').forEach(function (i) { rollDc[i.dataset.v] = i.value; });
      var on = [].slice.call(form.querySelectorAll('input[name=check]:checked'));
      list.innerHTML = '';
      on.forEach(function (cb) {
        var li = document.createElement('li'); li.className = 'rq-pick';
        var tag = cb.closest('.rq-checks').querySelector('summary').firstChild.textContent.trim();
        li.innerHTML = '<span class="rq-pick-name"><b></b><small></small></span><label class="rq-dc-wrap">Сл<input class="rq-dc" type="number" min="1" max="40" inputmode="numeric" placeholder="—"></label>' +
          '<button type="button" class="rq-pick-x" aria-label="Убрать" title="Убрать">×</button>';
        li.querySelector('b').textContent = cb.dataset.name; li.querySelector('small').textContent = tag;
        var inp = li.querySelector('input'); inp.name = 'dc:' + cb.value; inp.dataset.v = cb.value; inp.value = rollDc[cb.value] || '';
        li.querySelector('.rq-pick-x').onclick = function () { cb.checked = false; rollPicked(form.parentNode); };
        list.appendChild(li);
      });
      box.hidden = !on.length;
    });
  }
  document.addEventListener('DOMContentLoaded', function () { rollPicked(document); });
  /* обновляет только список «Сейчас бросают» и историю: форма выше остаётся как есть */
  var rollLiveBusy = false;
  function refreshRollLive(dlg) {
    dlg = dlg || document.getElementById('roll-dialog');
    var box = dlg && dlg.open && dlg.querySelector('#roll-results');
    if (!box || rollLiveBusy) return;
    var a = document.activeElement;
    if (a && box.contains(a) && a.tagName === 'INPUT' && a.value) return;      // Мастер как раз вписывает число
    rollLiveBusy = true;
    fetch(dlg.dataset.url + '?part=live', {credentials: 'same-origin', cache: 'no-store'})
      .then(function (r) { if (!r.ok || r.redirected) throw new Error(); return r.text(); })
      .then(function (html) {
        var a2 = document.activeElement;
        if (!dlg.open || (a2 && box.contains(a2) && a2.tagName === 'INPUT' && a2.value)) return;
        var hist = box.querySelector('.rq-history'), open = hist && hist.open;
        box.innerHTML = html;
        var h2 = box.querySelector('.rq-history'); if (h2 && open) h2.open = true;
      }).catch(function () {}).then(function () { rollLiveBusy = false; });
  }
  document.addEventListener('change', function (e) {
    var dlg = e.target.closest && e.target.closest('#roll-dialog');
    if (!dlg) return;
    if (e.target.name === 'check') rollPicked(e.target.closest('.roll-ask').parentNode);
    var f = e.target.closest('[data-rq-enter]');
    if (f && e.target.classList.contains('rq-box') && [].every.call(f.querySelectorAll('input.rq-box'), function (i) { return i.value; })) f.requestSubmit();
  });
  function submitRollPanel(form, dlg, button) {
    if (button) button.disabled = true;
    fetch(form.action, {method: 'POST', body: new FormData(form), credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}})
      .then(function (r) {
        if (r.redirected && !r.url.includes('/rolls')) throw new Error('Доступ к форме потерян.');
        if ((r.headers.get('content-type') || '').includes('application/json')) return r.json().then(function (j) { if (!r.ok || !j.ok) throw new Error(j.error || 'Не удалось сохранить.'); return j.aff; });
        if (!r.ok) throw new Error('Не удалось сохранить.');
      })
      .then(function (aff) {
        if (aff && window.Aff) { dlg.close(); form.reset(); Aff.open(aff); poll(true); return; }          // «Ужас»: ответы в окне «Недуги», итоги решает Мастер
        var status = dlg.querySelector('.roll-dialog-status');
        if (status) { status.classList.remove('bad'); status.textContent = form.matches('.roll-ask, .fear-ask') ? 'Просьба отправлена. Ответы появятся ниже, в «Сейчас бросают».' : ''; }
        refreshRollLive(dlg); poll(true);
      })
      .catch(function (err) { var status = dlg.querySelector('.roll-dialog-status'); if (status) { status.textContent = err.message; status.classList.add('bad'); } })
      .then(function () { if (button && button.isConnected) button.disabled = false; });
  }
  document.addEventListener('submit', function (e) {
    var rollDlg = e.target.closest('#roll-dialog');
    if (rollDlg) { e.preventDefault(); submitRollPanel(e.target, rollDlg, e.submitter); return; }
    var t = e.target.closest('.tracker');
    if (!t) return;
    e.preventDefault();
    var fd = new FormData(e.target);
    if (e.submitter && e.submitter.name) fd.set(e.submitter.name, e.submitter.value);
    var dlg = e.target.closest('dialog');
    if (dlg && t.contains(dlg)) dlg.close();
    send(t, fd);
  });
  /* вид урона «Падение»: высота → сколько костей (числа правил кампании); что выпало, вписывают в поле хитов */
  function fallCalc(box) {
    var inp = box.querySelector('[data-fall]'), n = box.closest('form').elements.n, ft = +box.dataset.ft, top = +box.dataset.max, v = parseFloat(inp.value), on = !box.hidden && v >= 0,
      d = on ? Math.min(top, Math.floor(v / ft)) : 0, dice = d ? d + 'к6' : '';
    box.querySelector('b').textContent = on ? dice || 'Без урона' : '1к6';
    box.querySelector('small').textContent = !on ? 'за каждые ' + ft + ' фт., не больше ' + top + 'к6' : d ? 'дробящего, затем ничком' + (v / ft >= top + 1 ? ' (это предел)' : '') : 'ниже ' + ft + ' фт.';
    n.placeholder = dice || '0';
  }
  document.addEventListener('change', function (e) {
    if (!e.target.matches('.trk-dsrc')) return;
    var box = e.target.form.querySelector('.trk-fall'); if (!box) return;
    box.hidden = e.target.value !== 'fall'; box.querySelector('[data-fall]').disabled = box.hidden; fallCalc(box);
  });
  document.addEventListener('input', function (e) { if (e.target.matches('[data-fall]')) fallCalc(e.target.closest('.trk-fall')); });
  document.addEventListener('keydown', function (e) {        // Enter в высоте ведёт к полю хитов, а не отправляет урон
    if (e.key === 'Enter' && e.target.matches('[data-fall]')) { e.preventDefault(); e.target.form.elements.n.focus(); }
  });
  document.addEventListener('change', function (e) {
    var p = e.target.closest('select.conc-pick');
    if (!p || !p.value) return;
    var els = p.form.elements, o = p.selectedOptions[0];
    els[p.dataset.nameField].value = p.value;
    els[p.dataset.roundsField].value = o.dataset.rounds || '';
  });
  /* ---------- «+ Враги»: выбор из бестиария, стандартные или свои хиты ---------- */
  var monsters = null;
  function initEnemy(dlg) {
    var f = dlg.querySelector('form'), picked = f.enemy_pick;
    var load = monsters ? Promise.resolve(monsters) : fetch(f.dataset.picker, {credentials: 'same-origin'})
      .then(function (r) { return r.json(); }).then(function (j) { monsters = j.monsters; return monsters; });
    load.then(function (ms) {
      if (!f.dataset.bound) { f.dataset.bound = 1; picked.addEventListener('suggest-pick', function (e) { f.dataset.picked = e.detail.ref || ''; enemyUpdate(f, ms); }); f.addEventListener('input', function () { enemyUpdate(f, ms); }); f.addEventListener('change', function () { enemyUpdate(f, ms); }); }
      enemyUpdate(f, ms);
      setTimeout(function () { f.enemy_pick.focus(); }, 30);
    });
  }
  function enemyUpdate(f, ms) {
    var low = function (s) { return s.replace(/ ★$/, '').trim().toLowerCase().replace(/ё/g, 'е'); }, v = low(f.enemy_pick.value);
    var same = ms.filter(function (x) { return low(x.name) === v; });      // свой и книжный могут зваться одинаково — тогда тот, что выбран в подсказках
    var m = same.filter(function (x) { return x.ref === f.dataset.picked; })[0] || same[0];
    f.enemy_ref.value = m ? m.ref : '';
    var info = f.querySelector('.enemy-info'), stdLabel = f.querySelector('.std-label'), std = f.querySelector('input[value=std]');
    if (m) {
      info.innerHTML = ic('u-shield') + ' КД <b>' + m.ac + '</b> · ' + ic('u-heart') + ' хиты <b>' + (m.hp == null ? '—' : m.hp) + '</b>' + (m.hd ? ' (' + esc(m.hd) + ')' : '') + ' · опасность ' + esc(m.cr);
      stdLabel.textContent = 'Стандартные: ' + (m.hp == null ? 'нет числа' : m.hp);
      std.disabled = false;
      // «Свои» включил сайт, пока имени не было, — у существа с хитами возвращаем «Стандартные»; выбор Мастера и вписанные хиты не трогаем
      var typed = Array.prototype.some.call(f.querySelectorAll('.enemy-hps input'), function (i) { return i.value; });
      if (f.dataset.autoHp && m.hp != null && !typed) std.checked = true;
      if (m.hp != null) delete f.dataset.autoHp;
    } else {
      info.textContent = v ? 'Такого нет в бестиарии. Будет свой враг, впишите хиты.' : 'Выберите из бестиария (ваши — с меткой «своё») или впишите своё название.';
      stdLabel.textContent = 'Стандартные хиты';
      std.disabled = true;
      if (std.checked) f.dataset.autoHp = 1;
      f.querySelector('input[value=custom]').checked = true;
    }
    var custom = f.querySelector('input[value=custom]').checked;
    var n = Math.max(1, Math.min(20, +f.enemy_count.value || 1));
    var box = f.querySelector('.enemy-hps');
    box.hidden = !custom;
    var have = box.querySelectorAll('input').length;
    if (custom && have !== n) {
      var old = Array.prototype.map.call(box.querySelectorAll('input'), function (i) { return i.value; });
      var h = '';
      for (var i = 1; i <= n; i++) h += '<label class="small-f">' + (n > 1 ? '№' + i : 'Хиты') + '<input name="enemy_hp_' + i + '" type="number" min="1" max="9999" inputmode="numeric" value="' + esc(old[i - 1] || '') + '" placeholder="' + (m && m.hp || '') + '"></label>';
      box.innerHTML = h;
    }
  }

  // враги при начале боя: окно «+ Враги» не отправляет форму, а кладёт группу в очередь окна «Кто участвует»
  var setupEnemies = [];
  function queueEnemy(f) {
    if (!f.reportValidity()) return;
    var e = {};
    new FormData(f).forEach(function (v, k) { if (k !== 'csrf_token') e[k] = v; });
    setupEnemies.push(e);
    renderSetupEnemies();
    f.reset(); f.enemy_ref.value = ''; f.querySelector('.enemy-hps').innerHTML = '';
    f.closest('dialog').close();
  }
  function renderSetupEnemies() {
    var setup = document.getElementById('combat-setup'); if (!setup) return;
    setup.querySelector('input[name=enemies]').value = JSON.stringify(setupEnemies);
    setup.querySelector('.setup-enemies-empty').hidden = setupEnemies.length > 0;
    setup.querySelector('.setup-enemies').innerHTML = setupEnemies.map(function (e, i) {
      var n = Math.max(1, Math.min(20, +e.enemy_count || 1)), hp;
      if (e.hp_mode === 'custom') {
        var hs = [];
        for (var j = 1; j <= n; j++) hs.push(e['enemy_hp_' + j] || '?');
        hp = 'хиты ' + hs.join(', ');
      } else hp = 'стандартные хиты';
      return '<li><span><b>' + esc(e.enemy_name || e.enemy_pick) + '</b>' + (n > 1 ? ' ×' + n : '') +
        ' <span class="muted small">(' + esc(hp) + ')</span></span>' +
        '<button type="button" class="linkbtn danger setup-enemy-x" data-i="' + i + '" title="Убрать">×</button></li>';
    }).join('');
    document.dispatchEvent(new CustomEvent('setup-enemies'));   // шкала сложности (static/combat-setup.js)
  }
  // «Начать бой с…» из таблицы случайностей (static/rtables.js): ?enemies=[…] — окно «Начать бой» с врагами в очереди;
  // ?add_enemies=[…] в идущем бою — окно «+ Враги» с первой группой (остальные — по одной, после добавления)
  (function fromTable() {
    var q = new URLSearchParams(location.search), raw = q.get('enemies') || q.get('add_enemies');
    if (!raw) return;
    var list;
    try { list = JSON.parse(raw).filter(function (e) { return e && e.enemy_pick; }).slice(0, 6); } catch (e) { return; }
    try { history.replaceState(null, '', location.pathname + location.hash); } catch (e) { /* ничего */ }
    var setup = document.getElementById('combat-setup'), en = document.getElementById('enemy-dialog');
    if (q.get('enemies') && setup) {
      list.forEach(function (e) { setupEnemies.push({enemy_pick: e.enemy_pick, enemy_count: e.enemy_count || '1', hp_mode: 'std', enemy_ref: ''}); });
      renderSetupEnemies();
      setTimeout(function () { setup.showModal(); }, 60);
    } else if (en && list.length) {
      var f = en.querySelector('form'), e0 = list[0];
      en.showModal(); initEnemy(en);
      f.enemy_pick.value = e0.enemy_pick; f.enemy_count.value = e0.enemy_count || '1';
      f.enemy_pick.dispatchEvent(new Event('input', {bubbles: true}));
    }
  })();

  function openFx(fx) {
    var dlg = $('#fx-dialog'); if (!dlg) return;
    var f = dlg.querySelector('form');
    dlg.querySelector('.fx-name').textContent = fx.name;
    dlg.querySelector('.fx-save').value = 'fx:' + fx.id;
    if (f.elements.was) f.elements.was.value = JSON.stringify(fx);      // что было в окне: сайт запишет только изменённое
    f.querySelectorAll('input[name=cond]').forEach(function (i) {
      i.checked = i.value in fx.conds;
      f.elements['cond_rounds_' + i.value].value = fx.conds[i.value] || '';
    });
    f.elements.exhaustion.value = fx.exhaustion;
    f.elements.temp.value = fx.temp || '';
    f.elements.conc_spell.value = fx.conc ? fx.conc.spell : '';
    f.elements.conc_rounds.value = fx.conc && fx.conc.rounds ? fx.conc.rounds : '';
    dlg.showModal();
  }

  /* ---------- автообновление вкладки «Отряд» ---------- */
  var versions = null, pending = false, refreshing = false;
  function busy(root) {
    if (root.querySelector('dialog[open]') || document.querySelector('dialog[open]')) return true;
    var a = document.activeElement;
    return a && root.contains(a) && /^(INPUT|TEXTAREA|SELECT)$/.test(a.tagName) && a.type !== 'checkbox';
  }
  // обновляемые куски страницы: #live-root на «Отряде» и блоки с data-live (например, снаряжение на листе)
  function liveRoots() { return Array.prototype.slice.call(document.querySelectorAll('#live-root, [data-live][id]')); }
  function refresh() {
    var roots = liveRoots();
    if (!roots.length || refreshing) return;
    if (window.FX && FX.cardsBusy && FX.cardsBusy()) { pending = true; return; }   // эффект ещё играет — перерисуем после него
    if (roots.some(busy)) { pending = true; peek(); return; }
    refreshing = true;
    fetch(location.href, {credentials: 'same-origin'}).then(function (r) { return r.text(); }).then(function (html) {
      var doc = new DOMParser().parseFromString(html, 'text/html');
      pending = false;
      roots.forEach(function (root) {
        var fresh = doc.getElementById(root.id);
        if (!fresh) return;
        if (busy(root)) { pending = true; return; }
        // блоки <details> остаются как были: раскрытые — раскрытыми, свёрнутые (даже раскрытые по умолчанию) — свёрнутыми
        var openKeys = {};
        root.querySelectorAll('details').forEach(function (d, i) { openKeys[d.id || d.className + '#' + i] = d.open; });
        root.innerHTML = fresh.innerHTML;
        root.querySelectorAll('details').forEach(function (d, i) { var k = d.id || d.className + '#' + i; if (k in openKeys) d.open = openKeys[k]; });
      });
      if (window.FX) { FX.scan(); FX.arrivals(); if (FX.journal) FX.journal(); }    // анимации: урон, лечение, состояния… — по разнице с прошлым снимком; новые записи журнала
      document.dispatchEvent(new CustomEvent('live:refreshed'));
    }).catch(function () { pending = true; }).then(function () { refreshing = false; });
  }
  /* открыто окно или человек печатает — страницу не перерисовываем, но снимки для анимаций берём свежие:
     урон, гибель, воскрешение проиграются сразу, а не все вместе, когда окно закроют. Один раз на каждое изменение кампании */
  function fxCopy(el, from) {
    el.dataset.fx = from.dataset.fx;
    if (from.dataset.fxDay) el.dataset.fxDay = from.dataset.fxDay; else delete el.dataset.fxDay;
  }
  var peekV = null, peeking = false;
  function peek() {
    var v = versions && CFG.cid ? versions[CFG.cid] : null;
    if (!window.FX || peeking || v == null || v === peekV) return;
    peekV = v; peeking = true;
    fetch(location.href, {credentials: 'same-origin'}).then(function (r) { return r.text(); }).then(function (html) {
      var fresh = {}, fdoc = new DOMParser().parseFromString(html, 'text/html');
      fdoc.querySelectorAll('[data-fx-key]').forEach(function (el) {
        if (!Object.prototype.hasOwnProperty.call(fresh, el.dataset.fxKey)) fresh[el.dataset.fxKey] = el;
      });
      // открытое окно героя: героя изменили снаружи («Отменить», ход игрока) — трекер в окне заменяется свежим, иначе кнопки
      // спасбросков и хитов остаются старыми и отправят старые числа. Не трогаем, пока человек что-то вписывает или открыл внутри
      document.querySelectorAll('dialog[open] .tracker[id][data-fx-key]').forEach(function (t) {
        var f = fdoc.getElementById(t.id), a = document.activeElement;
        if (!f || f.dataset.fx === t.dataset.fx || t.classList.contains('busy') || t.querySelector('dialog[open], details[open]')) return;
        if (a && t.contains(a) && /^(INPUT|TEXTAREA|SELECT)$/.test(a.tagName) && !/^(checkbox|radio|button|submit)$/.test(a.type)) return;
        if ([].some.call(t.querySelectorAll('input[name=n], [data-fall], textarea'), function (i) { return i.value; })) return;
        t.replaceWith(document.importNode(f, true));
      });
      liveRoots().forEach(function (root) {
        root.querySelectorAll('[data-fx-key]').forEach(function (el) { if (fresh[el.dataset.fxKey]) fxCopy(el, fresh[el.dataset.fxKey]); });
      });
      FX.scan();
    }).catch(function () { peekV = null; }).then(function () { peeking = false; });
  }
  document.addEventListener('focusout', function () { if (pending) setTimeout(refresh, 50); });
  document.addEventListener('close', function () { if (pending) setTimeout(refresh, 50); }, true);

  /* ---------- сигналы: звук и вибрация (настройки — на этом устройстве, в меню оформления) ---------- */
  var SIG_DEFAULT = {sound: true, vibrate: true, wake: false, tvonly: false};
  function pref(k) {
    try { var v = localStorage.getItem('sig:' + k); return v === null ? SIG_DEFAULT[k] : v === '1'; } catch (e) { return SIG_DEFAULT[k]; }
  }
  var AC = null;
  function audio() {
    if (!AC) { var C = window.AudioContext || window.webkitAudioContext; if (C) { try { AC = new C(); } catch (e) { AC = null; } } }
    return AC;
  }
  // браузер разрешает звук только после первого касания страницы
  ['pointerdown', 'keydown'].forEach(function (ev) {
    document.addEventListener(ev, function () { var a = audio(); if (a && a.state === 'suspended') a.resume(); }, {passive: true});
  });
  function tone(a, freq, at, dur, type, vol, slide) {
    var o = a.createOscillator(), g = a.createGain(), t = a.currentTime + at;
    o.type = type || 'triangle'; o.frequency.setValueAtTime(freq, t);
    if (slide) o.frequency.exponentialRampToValueAtTime(slide, t + dur);
    g.gain.setValueAtTime(0.0001, t); g.gain.exponentialRampToValueAtTime(vol || 0.2, t + 0.015);
    g.gain.exponentialRampToValueAtTime(0.0001, t + dur);
    o.connect(g); g.connect(window.FX ? FX.out(a) : a.destination); o.start(t); o.stop(t + dur + 0.05);
  }
  var TUNES = {
    turn: function (a) { tone(a, 523, 0, .14); tone(a, 659, .12, .14); tone(a, 784, .24, .32, 'triangle', .24); },
    combat: function (a) {
      tone(a, 120, 0, .45, 'sine', .5, 45); tone(a, 120, .22, .45, 'sine', .45, 45);
      tone(a, 196, .5, .22, 'sawtooth', .07); tone(a, 294, .7, .45, 'sawtooth', .08);
    },
    ping: function (a) { tone(a, 880, 0, .18, 'sine', .15); tone(a, 1320, .1, .22, 'sine', .1); },
    message: function (a) { tone(a, 392, 0, .5, 'sine', .12, 330); tone(a, 587, .25, .7, 'sine', .1); tone(a, 784, .55, .9, 'sine', .07); }
  };
  var VIBES = {turn: [200, 100, 200], combat: [90, 60, 90, 60, 260], ping: [60], message: [40, 80, 40],
               heavy: [120], down: [200, 120, 200], death: [400], level: [60, 40, 60, 40, 160],
               handout: [60], 'break-end': [200, 100, 200], 'break-min': [60, 60, 60]};
  var CALLS = {turn: 1, ping: 1, message: 1, handout: 1, 'break-end': 1, 'break-min': 1};          // в тихую сессию дрожит только личный зов
  function signal(kind, common, tier) {
    var a = audio(), fn = (window.FX && FX.TUNES[kind]) || TUNES[kind], calm = !!(window.Calm && Calm.on());          // «Тихая сессия»: static/calm.js
    if (!calm && !(common && CFG.common_sound_only) && pref('sound') && !pref('tvonly') && a && a.state === 'running' && fn) { try { fn(a, tier); } catch (e) { /* без звука */ } }
    // браузер вибрирует только после касания страницы; приложение для Android (static/app-bridge.js) — всегда
    var active = window.TurntablesApp || !navigator.userActivation || navigator.userActivation.hasBeenActive;
    if (pref('vibrate') && (!calm || CALLS[kind]) && navigator.vibrate && active && VIBES[kind]) navigator.vibrate(VIBES[kind]);
  }
  window.liveSignal = signal;
  // Только публичные эффекты. Личные приглашения, сообщения, проверки и стабилизация сохраняют звук.
  var COMMON_SOUNDS = new Set(['combat', 'combat-end', 'session', 'session-end', 'rest-short', 'rest-long', 'loot',
    'death', 'resurrect', 'level', 'level-flag', 'quest-seal', 'hit', 'heavy', 'light-hit', 'heal', 'shield', 'shield-soft', 'down', 'rise',
    'death-ok', 'death-fail', 'death-crit', 'death-crit-fail', 'exh', 'exh-warn', 'exh-off', 'clear', 'cond', 'ko', 'crit-hit', 'nat20', 'nat1', 'shape-enter', 'shape-revert', 'valhalla',
    'chest-open', 'chest-open-rare', 'chest-open-legendary', 'card-wait', 'card-flip-common', 'card-flip-uncommon', 'card-flip-rare', 'card-flip-veryrare', 'card-flip-legendary', 'loot-stow', 'coins-count', 'deal-seal']);
  if (window.FX) FX.onSound = function (kind, tier) { signal(kind, COMMON_SOUNDS.has(kind) || kind.indexOf('dmg-') === 0 || kind.indexOf('fin-') === 0, tier); };     // звуки анимаций — с теми же настройками, что и остальные сигналы
  // переключатели в меню оформления
  function syncSig() {
    document.querySelectorAll('[data-sig]').forEach(function (b) { b.setAttribute('aria-pressed', pref(b.dataset.sig) ? 'true' : 'false'); });
    var vol = window.FX ? FX.volume() : 70;
    document.querySelectorAll('[data-sig-volume]').forEach(function (r) {
      r.value = vol;
      var o = r.parentNode.querySelector('output'); if (o) o.textContent = vol + '%';
      r.disabled = !pref('sound');
    });
  }
  // регулятор громкости: запоминается на этом устройстве, при отпускании играет проверочный звук
  document.addEventListener('input', function (e) {
    var r = e.target.closest && e.target.closest('[data-sig-volume]'); if (!r) return;
    try { localStorage.setItem('sig:volume', String(r.value)); } catch (er) { /* ничего */ }
    syncSig();
  });
  document.addEventListener('change', function (e) {
    var r = e.target.closest && e.target.closest('[data-sig-volume]'); if (!r) return;
    var a = audio(); if (a) a.resume();
    setTimeout(function () { signal('ping'); }, 60);
  });
  document.addEventListener('click', function (e) {
    var b = e.target.closest('[data-sig]');
    if (b) { try { localStorage.setItem('sig:' + b.dataset.sig, pref(b.dataset.sig) ? '0' : '1'); } catch (er) { /* ничего */ } syncSig(); wake(); return; }
    if (e.target.closest('[data-sig-test]')) { var a = audio(); if (a) a.resume(); setTimeout(function () { signal('turn'); }, 60); }
  });
  syncSig();
  // «не гасить экран» на вкладке «Отряд» (в браузере только по HTTPS — так он требует; в приложении для Android — всегда)
  var lock = null;
  function wake() {
    var want = pref('wake') && CFG.cid && 'wakeLock' in navigator && (window.isSecureContext || window.TurntablesApp) && !document.hidden;
    if (want && !lock) navigator.wakeLock.request('screen').then(function (l) { lock = l; l.addEventListener('release', function () { lock = null; }); }).catch(function () {});
    if (!want && lock) { lock.release(); lock = null; }
  }
  document.addEventListener('visibilitychange', wake);
  wake();

  /* ---------- сцены на весь экран (static/fx.js): начало и конец боя, сессия, отдых, добыча, уровень ---------- */
  function seen(key) { try { return localStorage.getItem('seen:' + key); } catch (e) { return handled['seen:' + key]; } }
  function markSeen(key) { handled['seen:' + key] = 1; try { localStorage.setItem('seen:' + key, '1'); } catch (e) { /* ничего */ } }
  // пока играет сцена, окна бросков, уведомления и послания ждут (сцена, ждущая своей очереди, их не держит)
  function animating() { return !!(window.FX && (FX.playing ? FX.playing() : FX.busy())); }
  if (window.FX) FX.onIdle(function () { if (lastJ) { showQueue(lastJ); showNotices(lastJ.notices || []); showMessage(lastJ.message); } });
  function playScene(key, kind, data) {
    if (!window.FX || seen(key) || document.hidden) return;
    markSeen(key);
    data = data || {};
    if (!data.key) data.key = key;         // по ключу события сцена выбирает запись звука — ту же, что у телевизора и остальных (FX.take)
    FX.scene(kind, data);
  }
  /* Сцены, которые ждут людей (static/fx-table.js): «Бой!» висит, пока все не впишут инициативу, привал — пока все не потратят
     кости хитов. Сцена отдаёт вписанное через send, новости приносит опрос — их передаёт FX.tableSync. */
  var waiting = {fight: null, camp: null};
  function ask(url, fields) {           // запись из сцены: {ok} или {ok: false, error}
    var fd = new FormData(); fd.set('csrf_token', CFG.csrf);
    Object.keys(fields || {}).forEach(function (k) { fd.set(k, fields[k]); });
    return fetch(url, {method: 'POST', body: fd, credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}}).then(function (r) {
      if (r.status === 403) return {ok: false, error: 'Сейчас вносить нельзя: данные вносит Мастер или сессия не идёт.'};
      if (!r.ok) return {ok: false, error: 'Не удалось записать. Попробуйте ещё раз.'};
      var json = (r.headers.get('content-type') || '').indexOf('json') >= 0;
      return json ? r.json() : {ok: true};
    }).catch(function () { return {ok: false, error: 'Проверьте соединение и повторите отправку.'}; }).then(function (a) {
      if (a.ok) { pending = true; refresh(); poll(true); }
      return a;
    });
  }
  function fighters(c, j) {             // кто вписывает с этого экрана: свои герои или строки Мастера
    var ids = {}, inis = j.inis || [], gm = inis.filter(function (x) { return x.gm && x.key === 'ini-gm-' + c.key.slice(3); })[0];
    c.rows.forEach(function (r) { ids[r.id] = 1; });
    return {rows: c.rows, gm: gm ? gm.rows : [], mine: inis.filter(function (x) { return !x.gm && ids[x.id]; }), from: gm || inis.filter(function (x) { return ids[x.id]; })[0]};
  }
  function combatStart(list, j) {
    list.forEach(function (c) {
      if (!c.rows) { playScene(c.key, 'combat-start', {}); return; }
      if (!window.FX || seen(c.key) || document.hidden) return;
      if (c.order) markSeen(c.key + '-order');         // вписали заранее: порядок ходов покажет эта же сцена
      var d = waiting.fight = Object.assign({key: c.key, order: c.order}, fighters(c, j));
      d.send = function (fields) { return d.from ? ask(d.from.url, fields) : Promise.resolve({ok: false}); };
      d.hide = function () { if (d.gm.length) dismiss('ini-gm-' + c.key.slice(3)); d.mine.forEach(function (m) { dismiss(m.key); }); };
      playScene(c.key, 'combat-start', d);
    });
  }
  function restStart(e, j) {
    var x = ((j && j.rest) || []).filter(function (q) { return q.id === e.data.rid; })[0];
    if (!x || seen(e.key) || document.hidden) { playScene(e.key, 'short-rest', e.data); return; }
    var d = waiting.camp = {key: x.key, rid: x.id, from: e.data.from, to: e.data.to, heroes: x.heroes, gm: x.gm,
      send: function (h, fields) { return ask(fields.slots ? h.rec.url : h.url, Object.assign({from: 'scene'}, fields)); }, close: function () { return ask(x.close, {}); }};
    playScene(e.key, 'short-rest', d);
  }
  function fxEvents(list, j) {
    list.forEach(function (e) { if (e.kind === 'short-rest' && e.data && e.data.rid) restStart(e, j); else playScene(e.key, e.kind, e.data); });
  }
  // событие пришло прямо в ответе сервера (окно атаки): сыграть сразу, опрос его потом не повторит
  window.liveFx = function (e) { if (e && e.key) fxEvents([e]); };
  window.liveNow = function () { pending = true; refresh(); poll(true); };          // записали что-то сами — обновить страницу и окна сразу

  /* ---------- менеджер слоёв (static/layers.js): одно важное окно за раз, остальные ждут своей очереди ---------- */
  var LY = window.Layers || {may: function () { return true; }, want: function () { return true; }, show: function () {}, hide: function () {},
                             wait: function () {}, dialog: function () { return null; }, isOpen: function () { return false; }, holding: function () { return false; }};
  function cardIn(box) { return function () { return box.querySelector('.check-card') || box.firstElementChild; }; }
  var WAIT_NAMES = {conc: 'проверка концентрации', turn: '«Ваш ход!»', reaction: 'реакция', ini: 'инициатива', 'ini-gm': 'инициатива',
                    death: 'спасбросок от смерти', save: 'спасбросок', gsave: 'спасбросок', contest: 'встречная проверка', cleave: 'рассечение', markhit: 'удар вслед', shock: 'массивный урон',
                    'inj-ask': 'травма', 'inj-roll': 'к20 на травму', 'inj-loss': 'травма', 'inj-got': 'травма', 'inj-dash': 'спасбросок', 'inj-med': 'Медицина', 'inj-act': 'спасбросок перед действием'};
  function waitName(c) { return WAIT_NAMES[c.type] || 'бросок'; }
  document.addEventListener('layers:free', function () {
    if (!lastJ) return;
    showQueue(lastJ); showRolls(lastJ.rolls || []); showNotices(lastJ.notices || []); showMessage(lastJ.message);
  });

  /* ---------- окна, на которые нужно ответить: концентрация, броски хода, инициатива, «Ваш ход» ---------- */
  var handled = {}, lastJ = null, turnCard = null;
  function dismissed(key) { try { return sessionStorage.getItem('chk:' + key); } catch (e) { return handled[key]; } }
  function dismiss(key) { handled[key] = 1; try { sessionStorage.setItem('chk:' + key, '1'); } catch (e) { /* ничего */ } }
  function undismiss(key) { delete handled[key]; try { sessionStorage.removeItem('chk:' + key); } catch (e) { /* ничего */ } }
  var current = null, opened = {};
  function queueItems(j) {
    var list = [];
    (j.checks || []).forEach(function (c) { list.push(Object.assign({type: 'conc'}, c)); });
    // quiet — «Рассечение», записанное игроком: Мастеру окно открывает только кнопка «Выбрать» в бою;
    // у игрока — заряды, которые уже стоят строкой в окне «Что дал отдых» (static/rest-day.js)
    (j.prompts || []).forEach(function (c) {
      if (c.aoo && (new URLSearchParams(location.search).get('ao') === c.pid || document.querySelector('.vtt-aoo[data-map="' + c.map + '"]'))) return;       // уже бьёт; у Мастера на этом поле — своя полоса
      if (c.type === 'markhit' && document.querySelector('#action-form input[name=mh][value="' + c.pid + '"]')) return;       // уже бьёт вслед: это окно «Действие» его удара
      if (!c.quiet || opened[c.key]) list.push(c);
    });
    (j.inis || []).forEach(function (c) { list.push(Object.assign({type: c.gm ? 'ini-gm' : 'ini'}, c)); });
    if (turnCard) list.push(turnCard);
    return list;
  }
  // натуральные 20 и 1: сцена с костью у того, кто вписал бросок, и на телевизоре (static/fx-moments.js, turntables/fx_moments.py).
  // Зовётся, когда сервер уже принял бросок: who — имя героя из окна, what — что бросали. Сцену заводит сервер — только для героев;
  // local — бросок по просьбе Мастера (итог знает только он): сцена идёт у бросившего, на телевизор не уходит.
  function natural(d, who, what, local) {
    d = +d;
    if (!window.FX || (d !== 20 && d !== 1)) return;
    if (local) { FX.scene(d === 20 ? 'nat20' : 'nat1', {who: who || '', what: what || ''}); return; }
    var fd = new FormData(); fd.set('csrf_token', CFG.csrf); fd.set('n', d); fd.set('who', who || ''); fd.set('what', what || '');
    fetch(String(CFG.url || '/live').replace(/live$/, 'fx/natural'), {method: 'POST', body: fd, credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}})
      .then(function (r) { return r.ok ? r.json() : null; }).then(function (j) { if (j && j.fx) fxEvents([j.fx]); }).catch(function () { /* без сцены */ });
  }
  window.liveNatural = natural;
  window.liveIc = ic;
  window.liveSkip = function (key) { handled[key] = 1; close(); };          // окно отвечено своим модулем (static/wounds.js)
  // Окно закрывается сразу, ответ уходит следом. Сервер его не принял или пропала связь — окно возвращается с тем же
  // вписанным и с причиной: иначе бросок терялся молча, а запрос не показывался до перезагрузки страницы.
  var unsent = {};
  function formVals(f) {
    return [].map.call(f.elements, function (el) {
      return !el.name || el.type === 'hidden' || el.type === 'submit' || el.type === 'button' ? null
        : {name: el.name, value: el.value, on: el.type === 'checkbox' || el.type === 'radio' ? el.checked : null};
    }).filter(Boolean);
  }
  function refusal(text) {          // причина отказа: {error: …} или страница ошибки сайта (templates/error.html)
    try { var j = JSON.parse(text); if (j && (j.error || j.message)) return String(j.error || j.message); } catch (e) { /* не JSON */ }
    var p = new DOMParser().parseFromString(text, 'text/html').querySelector('.err-page p');
    return p ? p.textContent.trim() : '';
  }
  function rollError(box, msg) {
    var err = box.querySelector('.roll-err'), btns = box.querySelector('.check-btns');
    if (!err) {
      err = document.createElement('p'); err.className = 'roll-err flash flash-error'; err.setAttribute('role', 'alert');
      if (btns) btns.parentNode.insertBefore(err, btns); else (box.querySelector('.check-card') || box).appendChild(err);
    }
    err.textContent = msg; err.hidden = false;
  }
  function restore(box, f, back) {       // окно открыто заново после неудачной отправки: вернуть вписанное и сказать, что случилось
    if (f && back.vals) {
      back.vals.forEach(function (v) {
        [].forEach.call(f.elements, function (el) {
          if (el.name !== v.name || el.type === 'hidden') return;
          if (v.on === null) el.value = v.value; else if (el.value === v.value) el.checked = v.on;
        });
      });
      f.dispatchEvent(new Event('change')); f.dispatchEvent(new Event('input'));
    }
    rollError(box, back.msg);
  }
  function post(url, fd, key, nat) {            // nat — {d, who, what}: вписанная кость, если это бросок к20 героя
    fd.set('csrf_token', CFG.csrf);
    var box = $('#check-modal'), form = box && !box.hidden && current === key ? box.querySelector('form') : null, vals = form ? formVals(form) : null;
    handled[key] = 1; close();
    function back(msg, now) {
      delete handled[key]; unsent[key] = {vals: vals, msg: msg};
      if (now && lastJ) showQueue(lastJ);          // без связи свежего списка не будет: открыть из последнего
    }
    return fetch(url, {method: 'POST', body: fd, credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}})
      .then(function (r) {
        if (r.status === 403) alert('Сейчас вносить нельзя: данные вносит Мастер или сессия не идёт.');
        else if (r.ok) { if (nat) natural(nat.d, nat.who, nat.what); }
        else return r.text().then(function (t) { back((refusal(t) || 'Сервер не принял ответ.') + ' Ничего не записано: проверьте вписанное и запишите ещё раз.'); });
      }, function () { back('Нет связи с сервером: ответ не записан. Когда связь вернётся, запишите его ещё раз.', true); })
      .then(function () { pending = true; refresh(); poll(true); });
  }
  var deathDialog = $('#death-save-dialog'), activeDeath = null;
  if (deathDialog) { deathDialog.addEventListener('cancel', function (e) { e.preventDefault(); }); deathDialog.setAttribute('data-layer', 'roll'); }
  function close() {
    var box = $('#check-modal'); if (box) box.hidden = true;
    if (deathDialog && deathDialog.open) deathDialog.close();
    activeDeath = null; current = null;
    LY.hide('roll');
  }
  function recordDeath(c, f, fd) {
    var button = f.querySelector('button[type="submit"]'), error = f.querySelector('.death-error');
    button.disabled = true;
    error.textContent = '';
    fd.set('csrf_token', CFG.csrf);
    fetch(c.url, {method: 'POST', body: fd, credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}})
      .then(function (r) {
        if (!r.ok) throw new Error(r.status === 403
          ? 'Сейчас результат может внести только Мастер.'
          : 'Не удалось записать бросок. Попробуйте ещё раз.');
        handled[c.key] = 1;
        natural(fd.get('roll'), c.name, 'спасбросок от смерти');
        pending = true; refresh(); poll(true);
      }).catch(function (e) {
        button.disabled = false;
        error.textContent = e instanceof TypeError ? 'Проверьте соединение и повторите отправку.' : e.message;
      });
  }
  function later(c) { return '<button type="button" class="btn btn-ghost later">' + (c.can_enter === false ? 'Понятно' : 'Позже') + '</button>'; }
  function sgn(b) { return (b >= 0 ? '+' : '−') + Math.abs(b); }
  // ---------- одно окно броска ----------
  // Порядок во всех окнах один: кто и что → бонус и Сл → поле к20 (два при ▲/▼) → «Можно добавить» → итог и вердикт → кнопки.
  // Вид — как у «Мастер просит бросок» (.rq-card): крупное поле кубика, плашки бонуса и Сл, итог крупно.
  var MODES = [['', 'Обычный', ''], ['adv', 'Преимущество', '▲ '], ['dis', 'Помеха', '▼ ']];
  function rollWin(o) {
    var head = '<div class="check-card roll-card rq-card ' + (o.cls || '') + '"><div class="rq-eyebrow">' + ic(o.icon || 'u-dice') + '<span>' + esc(o.eyebrow) + '</span></div>' +
      '<h2>' + esc(o.title) + '</h2>';
    var has = o.bonus !== null && o.bonus !== undefined;
    // кто — строкой под заголовком, что происходит — под ним, числа броска (бонус | Сл) — одной полосой ниже
    var stats = o.stats !== undefined ? o.stats : ((has && o.enter ? '<label class="rq-bonus" title="Бонус к броску к20, можно поправить"><small>Бонус</small><input name="bonus" type="number" inputmode="numeric" value="' + esc(o.bonus) + '" placeholder="?" aria-label="Бонус к броску к20"></label>'
        : has ? '<span class="rq-bonus"><small>Бонус</small><b>' + (o.bonus === '' ? '?' : sgn(+o.bonus)) + '</b></span>' : '') +
      (o.dc !== null && o.dc !== undefined ? '<span class="rq-bonus rq-dc"><small>Сл</small><b>' + esc(o.dc) + '</b></span>' : ''));
    var who = (o.who ? '<p class="rq-hero">' + o.who + '</p>' : '') + (o.what ? '<p class="rq-what">' + o.what + '</p>' : '') +
      (stats ? '<div class="rq-who">' + stats + '</div>' : '');
    if (!o.enter) return head + who + '<p class="rq-away">' + esc(o.away || 'Бросьте к20 за столом и назовите результат Мастеру.') + '</p><div class="row check-btns">' + (o.btns || '') + '</div></div>';
    return head + '<form class="check-form rq-form" novalidate>' + who + (o.pre || '') +
      (o.modes ? '<div class="rq-modes seg radio-seg" role="radiogroup" aria-label="Как бросаете">' + MODES.map(function (m) {
        return '<label><input type="radio" name="mode" value="' + m[0] + '"' + (m[0] === (o.adv || '') ? ' checked' : '') + '><span>' + m[2] + m[1] + '</span></label>';
      }).join('') + '</div>' : '') +
      '<div class="rq-dice' + (o.pair ? ' two' : '') + '"><label class="rq-die"><span class="rq-d1">' + esc(o.label || 'Выпало на к20') + '</span><input name="d1" type="number" min="' + (o.min === undefined ? 1 : o.min) +
      '" max="' + (o.max || 20) + '" inputmode="numeric" autocomplete="off" placeholder="—"></label>' +
      (o.modes ? '<label class="rq-die rq-d2" hidden><span>Вторая кость</span><input name="d2" type="number" min="1" max="20" inputmode="numeric" autocomplete="off" placeholder="—"></label>'
        : o.pair ? '<label class="rq-die rq-d2"><span>' + esc(o.pair) + '</span><input name="d2" type="number" min="' + (o.min === undefined ? 1 : o.min) + '" max="' + (o.max || 20) +   // две кости без ▲/▼
          '" inputmode="numeric" autocomplete="off" placeholder="—"></label>' : '') + '</div>' +
      '<div class="rq-extras"></div>' + (o.sum === false ? '' : '<p class="rq-sum" aria-live="polite"></p>') +
      '<p class="roll-err flash flash-error" role="alert" hidden></p><div class="row check-btns">' + o.btns + '</div>' +
      (o.note ? '<p class="muted small rq-foot">' + esc(o.note) + '</p>' : '') + '</form></div>';
  }
  function twoDice(f) { return !!f.mode && (f.mode.value === 'adv' || f.mode.value === 'dis'); }
  // выпавшее с учётом ▲/▼; null — ещё не вписано или вне границ кубика
  function dieOf(f) {
    var lo = +f.d1.min, hi = +f.d1.max || 20, d1 = +f.d1.value, d2 = f.d2 ? +f.d2.value : 0;
    if (f.d1.value === '' || !(d1 >= lo && d1 <= hi) || d1 % 1) return null;          // дробного на кубике не бывает
    if (!twoDice(f)) return d1;
    if (f.d2.value === '' || !(d2 >= 1 && d2 <= 20) || d2 % 1) return null;
    return f.mode.value === 'adv' ? Math.max(d1, d2) : Math.min(d1, d2);
  }
  function syncDice(box, f) {
    var two = twoDice(f), d2 = box.querySelector('.rq-d2'), dice = box.querySelector('.rq-dice'), l = box.querySelector('.rq-d1');
    if (d2) d2.hidden = !two;
    if (dice) dice.classList.toggle('two', two);
    if (l && f.mode) l.textContent = two ? 'Первая кость' : 'Выпало на к20';
  }
  // итог «14 +3 = 17» и вердикт против Сл (если Сл известна); words — [успех, провал]
  function bindSum(box, f, dc, words) {
    var sum = box.querySelector('.rq-sum');
    return function () {
      syncDice(box, f);
      var d = dieOf(f), b = f.bonus ? (+f.bonus.value || 0) : 0;
      if (!sum) return d === null ? null : {d: d, total: d + b};
      if (d === null) { sum.classList.remove('ready'); sum.textContent = 'Впишите выпавшее, и сайт посчитает итог.'; return null; }
      var total = d + b, good = dc === null || dc === undefined ? null : total >= dc;
      sum.classList.add('ready');
      sum.innerHTML = '<span class="rq-eq">' + d + (f.bonus ? ' <i>' + sgn(b) + '</i>' : '') + '</span> = <b>' + total + '</b>' +
        (good === null ? '' : '<span class="rq-verdict ' + (good ? 'ok' : 'bad') + '">' + (good ? words[0] : words[1]) + '</span>');
      return {d: d, total: total};
    };
  }
  function bindRoll(box, f, dc, onSend, words) {
    var calc = bindSum(box, f, dc, words || ['похоже, выдержал', 'похоже, провал']), err = box.querySelector('.roll-err');
    f.addEventListener('input', function () { err.hidden = true; calc(); });
    f.addEventListener('change', function () { calc(); });
    calc();
    f.addEventListener('submit', function (e) {
      e.preventDefault();
      var r = calc();
      if (!r) { err.textContent = 'Впишите, что выпало' + (twoDice(f) ? ' на обеих костях.' : ' на кубике.'); err.hidden = false; f.d1.focus(); return; }
      onSend(r, (e.submitter || {}).value !== 'fail');
    });
  }
  var OKFAIL = '<button class="btn" value="ok">✓ Выдержал</button><button class="btn btn-danger" value="fail">✗ Провалил</button>';
  function render(c, box) {
    var h = '', after = null, own = window.Wounds && Wounds.win[c.type];
    // ауры героев рядом (turntables/auras.py): что уже в бонусе НПС и существа и что добавится, если герой не дальше 10 фт.
    var win = function (o) { if (c.hint) o.what = (o.what ? o.what + '<br>' : '') + esc(c.hint); return rollWin(o); };
    if (own) {                       // раны (static/wounds.js): окно собирает свой модуль из тех же частей
      own = own(c, box, {rollWin: win, bindRoll: bindRoll, dieOf: dieOf, post: post, later: later, esc: esc, sgn: sgn, OKFAIL: OKFAIL});
      h = own.h; after = own.after;
    } else if (c.type === 'conc') {
      var bonus = c.bonus === null || c.bonus === undefined ? '' : c.bonus;
      var cw = [];
      if (c.spell) cw.push('Удерживает «' + esc(c.spell) + '»');
      if (c.adv) cw.push('▲ ' + esc(c.adv));
      if (bonus === '') cw.push('бонус Телосложения возьмите из листа существа');
      h = win({cls: 'save-card', icon: 'u-concentration', eyebrow: 'Проверка концентрации', title: 'Спасбросок Телосложения', dc: c.dc, bonus: bonus,
        who: '<b>' + esc(c.name) + '</b>', what: cw.join('; '), enter: c.can_enter, modes: true, adv: c.adv ? 'adv' : '', btns: c.can_enter ? OKFAIL : later(c),
        away: 'Бросьте к20 за столом и назовите результат Мастеру, он его внесёт.'});
      after = function (f) {
        bindRoll(box, f, c.dc, function (r, ok) {
          var fd = new FormData(); fd.set('roll', r.d); fd.set('total', r.total);
          if (c.mode === 'combat') fd.set('action', (ok ? 'conc_ok:' : 'conc_fail:') + c.target); else fd.set('op', ok ? 'conc_ok' : 'conc_fail');
          post(c.url, fd, c.key, {d: r.d, who: c.name, what: 'проверка концентрации'});
        });
      };
    } else if (c.type === 'save') {
      var sb = c.bonus === null || c.bonus === undefined ? '' : c.bonus;
      h = win({cls: 'save-card', icon: 'u-dice', eyebrow: 'Повторный спасбросок', title: 'Спасбросок ' + c.ab, dc: c.dc, bonus: sb,
        who: '<b>' + esc(c.name) + '</b>', what: c.vs ? esc(c.vs) + '. Решают три успеха или три провала' : 'Пытается сбросить «' + esc(c.cond) + '», успех снимает состояние',
        enter: c.can_enter, modes: true, btns: c.can_enter ? OKFAIL + later(c) : later(c)});
      after = function (f) {
        bindRoll(box, f, c.dc, function (r, ok) {
          var fd = new FormData(); fd.set('pid', c.pid); fd.set('result', ok ? 'ok' : 'fail'); fd.set('roll', r.d); fd.set('total', r.total);
          post(c.url, fd, c.key, {d: r.d, who: c.name, what: 'спасбросок ' + c.ab});
        });
      };
    } else if (c.type === 'gsave') {
      // спасбросок по области (turntables/group_saves.py): итог считает сайт, урон применяет Мастер
      h = win({cls: 'save-card gs-prompt', icon: 'u-dice', eyebrow: c.solo ? 'Спасбросок' : 'Спасбросок по области', title: 'Спасбросок ' + c.ab, dc: c.dc, bonus: +c.bonus || 0,
        who: '<b>' + esc(c.name) + '</b>', what: esc(c.label) + (c.adv ? ' (▲ ' + esc(c.adv) + ')' : '') + (c.dis ? ' (▼ ' + esc(c.dis) + ')' : '') + (c.evasion && c.ab_short === 'ЛОВ' ? ' · Увёртливость: при успехе урона нет' : ''),
        enter: true, modes: true, adv: c.adv && !c.dis ? 'adv' : c.dis && !c.adv ? 'dis' : '', btns: '<button class="btn">Записать</button>' + later(c),
        note: c.solo ? 'Итог применит Мастер.' : 'Урон и состояние Мастер применит ко всем целям сразу.'});
      after = function (f) {
        bindRoll(box, f, c.dc, function () {
          var fd = new FormData(); fd.set('row', c.row); fd.set('d1', f.d1.value);
          if (twoDice(f) && f.d2.value) { fd.set('d2', f.d2.value); fd.set('mode', f.mode.value); }
          fd.set('extra', (+f.bonus.value || 0) - (+c.bonus || 0));
          post(c.url, fd, c.key, {d: dieOf(f), who: c.name, what: 'спасбросок ' + c.ab});
        });
      };
    } else if (c.type === 'contest') {
      // «Захват» или «Толчок» (turntables/common_actions.py): бросок цели. Бонус выбранного навыка — ячейкой (у героя — пунктир
      // с разбором) и в строке итога «14 +2 = 16»; итог считает и сервер, исхода окно не знает — итог нападающего игроку не виден
      var sk = c.skills || null, can = c.can || ['athletics', 'acrobatics'], SKN = {athletics: 'Атлетика', acrobatics: 'Акробатика'};      // манёврам отвечают одним навыком (stunts.py)
      var skB = function (k) {
        var s = sk[k], name = k === 'acrobatics' ? 'Акробатика' : 'Атлетика';
        return s.parts ? '<b class="xv" tabindex="0" role="button" aria-label="' + name + ' ' + sgn(s.n) + ': из чего бонус" data-xv="' + esc(JSON.stringify({t: name + ' ' + sgn(s.n),
          l: s.parts.map(function (p) { return [p[0], sgn(+p[1])]; }).concat([['Итого к броску', sgn(s.n)]])})) + '">' + sgn(s.n) + '</b>' : '<b>' + sgn(s.n) + '</b>';
      };
      // «Выбить оружие» (turntables/disarm.py): то же окно; по размеру цели — ▲/▼, и список, что у неё в руках
      var dis = c.kind === 'disarm', hold = c.hold || [], said = (c.item || '').toLowerCase();
      var pickHold = hold.filter(function (x) { return said && x.name.toLowerCase().indexOf(said) >= 0; })[0] || (said ? null : hold[0]);
      h = rollWin({cls: 'save-card' + (dis ? ' disarm-card' : ''), icon: 'u-combat', eyebrow: 'Состязание', title: dis ? 'Выбить оружие' : c.title || (c.kind === 'grapple' ? 'Захват' : 'Толчок'),
        who: '<b>' + esc(c.name) + '</b>', what: dis ? esc(c.actor_name) + ' выбивает ' + (c.item ? '«' + esc(c.item) + '»' : 'оружие') + '.' + (c.adv ? '<br>' + (c.adv === 'adv' ? '▲ Преимущество' : '▼ Помеха') + ': ' + esc(c.adv_why) + '.' : '')
          : esc(c.actor_name) + ' ' + (c.say || (c.kind === 'grapple' ? 'хватает' : 'толкает') + ' вас') + '.',
        modes: dis, adv: c.adv,
        stats: sk ? '<span class="rq-bonus ct-bonus"><small>' + (can.length > 1 ? 'Бонус' : SKN[can[0]]) + '</small>' + skB(can[0]) + '</span>' : undefined,
        enter: c.can_enter, sum: !!sk, away: 'Бросьте ' + can.map(function (k) { return k === 'athletics' ? 'Атлетику' : 'Акробатику'; }).join(' или ') + ' за столом и назовите итог Мастеру.',
        pre: (hold.length ? '<label class="ct-hold"><span>Что в руках</span><select name="hold">' + hold.map(function (x) { return '<option value="' + esc(x.id) + '"' + (x === pickHold ? ' selected' : '') + '>' + esc(x.name) + '</option>'; }).join('') +
          '<option value=""' + (pickHold ? '' : ' selected') + '>' + (c.item ? esc(c.item) : 'Другое') + '</option></select></label>' : '') +
          '<div class="rq-modes seg radio-seg" role="radiogroup" aria-label="Навык"' + (can.length > 1 ? '' : ' hidden') + '>' + can.map(function (k, i) {
            return '<label><input type="radio" name="skill" value="' + k + '"' + (i ? '' : ' checked') + '><span>' + SKN[k] + '</span></label>'; }).join('') + '</div>',
        btns: '<button class="btn">Записать</button>' + later(c), note: sk ? 'При равенстве у начавшего не выходит.' : 'Бонус навыка сайт прибавит сам; при равенстве у начавшего не выходит.'});
      after = function (f) {
        var sumEl = box.querySelector('.rq-sum');
        var calc = function () {
          syncDice(box, f);
          if (!sumEl) return;
          var d = dieOf(f), s = sk[f.skill.value], ex = +f.dataset.extra || 0;
          if (d === null) { sumEl.classList.remove('ready'); sumEl.textContent = 'Впишите выпавшее, и сайт посчитает итог.'; return; }
          sumEl.classList.add('ready');
          sumEl.innerHTML = '<span class="rq-eq">' + d + ' <i>' + sgn(s.n) + '</i>' + (ex ? ' <i>' + sgn(ex) + '</i>' : '') + '</span> = <b>' + (d + s.n + ex) + '</b>';
        };
        if (sk) {
          f.addEventListener('input', calc);
          f.addEventListener('change', function (e) {
            var b = box.querySelector('.ct-bonus b');
            if (e.target.name === 'skill' && b) b.outerHTML = skB(f.skill.value);
            calc();
          });
          calc();
        }
        f.addEventListener('submit', function (e) {
          e.preventDefault();
          if (dieOf(f) === null) { var er = box.querySelector('.roll-err'); er.textContent = twoDice(f) ? 'Впишите, что выпало на обеих костях.' : 'Впишите, что выпало на к20.'; er.hidden = false; f.d1.focus(); return; }
          var fd = new FormData(); fd.set('pid', c.pid); fd.set('d', f.d1.value); fd.set('skill', f.skill.value); fd.set('extra', f.dataset.extra || 0);
          if (twoDice(f)) { fd.set('d2', f.d2.value); fd.set('mode', f.mode.value); }
          if (f.hold) fd.set('hold', f.hold.value);
          post(c.url, fd, c.key, {d: dieOf(f), who: c.name, what: 'состязание: ' + (dis ? 'выбить оружие' : c.title ? c.title.toLowerCase() : c.kind === 'grapple' ? 'захват' : 'толчок')});
        });
      };
    } else if (c.type === 'cleave') {
      // «Рассечение» (turntables/cleave.py): кому остаток урона. Бросок тот же, с КД его сверяет сервер; КД в списке — только у тех,
      // кому кампания его показывает. Удар записан без броска — итог атаки вписывают здесь.
      var cvAsk = c.total === null && !c.nat;
      h = '<div class="check-card roll-card rq-card save-card cleave-card"><div class="rq-eyebrow">' + ic('u-combat') + '<span>Рассечение</span></div>' +
        '<h2>Остаток урона ' + c.left + ': кому?</h2><p class="rq-hero">' + esc(c.name) + '</p><p class="rq-what">' + esc(c.first) + ' падает с одного удара. ' +
        (c.nat ? 'Натуральная 20 попадёт по любому.' : cvAsk ? 'Тот же бросок должен пробить КД второго.' : 'Тот же бросок атаки, <b>' + c.total + '</b>, должен пробить КД второго.') + '</p>' +
        (cvAsk ? '<label class="cleave-total"><span>Итог броска атаки</span><input type="number" name="total" min="-5" max="60" inputmode="numeric" autocomplete="off" placeholder="—"></label>' : '') +
        '<div class="react-opts cleave-opts">' + (c.targets || []).map(function (t) {
          var sub = [t.ac === undefined ? '' : 'КД ' + t.ac, t.ft === null ? '' : t.ft + ' фт.'].filter(Boolean).join(' · ');
          return '<button type="button" class="btn btn-ghost react-opt" data-choice="' + esc(t.key) + '"><b>' + esc(t.name) + '</b>' + (sub ? '<small>' + sub + '</small>' : '') + '</button>';
        }).join('') + '</div>' + ((c.targets || []).length ? '' : '<p class="rq-away">В досягаемости больше никого.</p>') +
        '<p class="roll-err flash flash-error" role="alert" hidden></p>' +
        '<div class="row check-btns"><button type="button" class="linkbtn" data-choice="no">Никому</button></div></div>';
      after = null;
      setTimeout(function () {
        var inp = box.querySelector('input[name=total]'), er = box.querySelector('.roll-err'), all = box.querySelectorAll('[data-choice]');
        var fail = function (t) { er.textContent = t; er.hidden = false; all.forEach(function (b) { b.disabled = false; }); };
        all.forEach(function (b) {
          b.onclick = function () {
            var fd = new FormData(); fd.set('csrf_token', CFG.csrf); fd.set('pid', c.pid); fd.set('target', b.dataset.choice);
            if (inp && b.dataset.choice !== 'no') {
              if (inp.value.trim() === '') { fail('Впишите итог броска атаки.'); inp.focus(); return; }
              fd.set('total', inp.value);
            }
            all.forEach(function (x) { x.disabled = true; });
            fetch(c.url, {method: 'POST', body: fd, credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}})
              .then(function (r) { return r.json().catch(function () { return {ok: false, error: 'Сейчас вносить нельзя: данные вносит Мастер или сессия не идёт.'}; }); })
              .then(function (j) {
                if (!j.ok) { fail(j.error || 'Не удалось записать. Попробуйте ещё раз.'); return; }
                handled[c.key] = 1; close();
                if (j.text && window.Toast) Toast[j.hit ? 'ok' : 'info'](j.text, 5000);
                pending = true; refresh(); poll(true);
              }).catch(function () { fail('Проверьте соединение и попробуйте ещё раз.'); });
          };
        });
      }, 0);
    } else if (c.type === 'reaction') {
      // «Использовать реакцию?» (turntables/reactions.py): Мастер ждёт ответа несколько секунд; не бросок — выбор
      h = '<div class="check-card roll-card rq-card save-card react-card"><div class="rq-eyebrow">' + ic(c.title ? 'u-heart' : 'u-shield') + '<span>' + (c.title ? 'Умение' : 'Реакция') + '</span></div>' +
        '<h2>' + (c.title ? esc(c.title) : 'Использовать реакцию?') + '</h2><p class="rq-hero">' + esc(c.name) + '</p><p class="rq-what">' + esc(String(c.text).replace(/\s*(Использовать реакцию|Подчинение удачи)\?\s*$/, '')) + '</p>' +
        '<div class="react-opts">' + c.offers.map(function (o) {
          return '<button type="button" class="btn react-opt" data-choice="' + esc(o.id) + '"><b>' + esc(o.name) + '</b><small>' + esc(o.text) + '</small></button>' +
            (o.id === 'deflect' ? '<label class="rq-die react-d10"><span>к10 для «Отражения снарядов»</span><input type="number" min="1" max="10" inputmode="numeric" name="d10" placeholder="—"></label>' : '') +
            (o.id === 'bend' ? '<label class="rq-die react-d10"><span>к4 для «Подчинения удачи»</span><input type="number" min="1" max="4" inputmode="numeric" name="d4" placeholder="—"></label>' : '') +
            (o.n ? '<label class="rq-die react-d10"><span>' + esc(o.n[1]) + ' (до ' + o.n[0] + ')</span><input type="number" min="1" max="' + o.n[0] + '" value="1" inputmode="numeric" name="cnt" data-cnt="' + esc(o.id) + '"></label>' : '') +
            (o.die ? '<label class="rq-die react-d10"><span>' + esc(o.die[2]) + '</span><input type="number" min="1" max="' + o.die[1] + '" inputmode="numeric" name="' + esc(o.die[0]) + '" data-for="' + esc(o.id) + '" placeholder="—"></label>' : '');
        }).join('') + '<button type="button" class="btn btn-ghost react-opt react-no" data-choice="no">Нет, не использовать</button></div>' +
        '<p class="roll-err flash flash-error" role="alert" hidden></p>' +
        '<p class="muted small rq-foot" aria-live="polite">' + ic('u-hourglass') + ' ' + (c.foot ? esc(c.foot) : 'Мастер ждёт ответа ещё ' + c.left + ' с.') + '</p></div>';
      after = null;
      setTimeout(function () {
        box.querySelectorAll('.react-opt').forEach(function (b) {
          b.onclick = function () {
            // кость реакции («Отражение снарядов» — к10, «Подчинение удачи» — к4) вписывают до выбора: окно после ответа закрывается
            var od = (c.offers.filter(function (o) { return o.id === b.dataset.choice; })[0] || {}).die;     // реакция подкласса: своя кость
            var die = {deflect: ['d10', 10], bend: ['d4', 4]}[b.dataset.choice] || (od && [od[0], od[1]]);
            var inp = die && box.querySelector(od ? 'input[data-for="' + b.dataset.choice + '"]' : 'input[name=' + die[0] + ']');
            if (inp && !(+inp.value >= 1 && +inp.value <= die[1])) {
              var er = box.querySelector('.roll-err'); er.textContent = 'Сначала впишите, что выпало' + (od ? ' на ' + od[2].split(' для ')[0] : ' на к' + die[1]) + '.'; er.hidden = false; inp.focus(); return;
            }
            var fd = new FormData(); fd.set('choice', b.dataset.choice); fd.set('csrf_token', CFG.csrf);
            if (inp) fd.set(die[0], inp.value);
            var cnt = box.querySelector('input[data-cnt="' + b.dataset.choice + '"]'); if (cnt) fd.set('cnt', cnt.value || 1);
            handled[c.key] = 1; close();
            fetch(c.url, {method: 'POST', body: fd, credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}})
              .then(function (r) { return r.json(); }).then(function (j) {
                if (j && j.href) location.href = j.href;
                if (j && j.ok === false && j.error && b.dataset.choice !== 'no') {      // отказ: окно вернётся, если ответа ещё ждут
                  delete handled[c.key];
                  if (window.Toast) window.Toast.warn(j.error, 8000);
                }
                pending = true; refresh(); poll(true);
              });
          };
        });
      }, 0);
    } else if (c.type === 'wild' && c.kind !== 'barb' && c.stage === 'pick') {
      // волна дикой магии чародея, «Контролируемый хаос» (14 уровень, turntables/resources_plus.py): одна из двух строк таблицы
      h = '<div class="check-card roll-card rq-card save-card wild-card"><div class="rq-eyebrow">' + ic('u-swirl') + '<span>Дикая магия</span></div>' +
        '<h2>Волна: выберите строку</h2><p class="rq-hero">' + esc(c.name) + '</p><p class="rq-what">Контролируемый хаос: выпало ' +
        esc((c.rolls || []).join(' и ')) + '. Возьмите одну из двух строк таблицы.</p>' +
        '<div class="react-opts">' + (c.choices || []).map(function (o) {
          return '<button type="button" class="btn react-opt" data-n="' + o.n + '"><b>к100 = ' + o.n + '</b><small>' + esc(o.text) + '</small></button>';
        }).join('') + '</div><div class="row check-btns">' + later(c) + '</div></div>';
      setTimeout(function () {
        box.querySelectorAll('.react-opt[data-n]').forEach(function (b) {
          b.onclick = function () { var fd = new FormData(); fd.set('value', b.dataset.n); fd.set('action', 'pick'); post(c.url, fd, c.key); };
        });
      }, 0);
    } else if (c.type === 'wild' && c.kind === 'barb' && c.stage === 'pick') {
      // всплеск дикости варвара, «Контролируемый всплеск» (turntables/resources_plus.py): выбрать один из выпавших эффектов
      h = '<div class="check-card roll-card rq-card save-card wild-card"><div class="rq-eyebrow">' + ic('u-swirl') + '<span>Дикая магия</span></div>' +
        '<h2>Всплеск: выберите эффект</h2><p class="rq-hero">' + esc(c.name) + '</p><p class="rq-what">' +
        esc('Выпало ' + (c.rolls || []).join(' и ') + (c.rolls && c.rolls[0] === c.rolls[1] ? ': дубль, можно взять любой эффект таблицы.' : ': возьмите один из двух.')) + '</p>' +
        '<div class="react-opts">' + (c.choices || []).map(function (o) {
          return '<button type="button" class="btn react-opt" data-n="' + o.n + '"><b>' + o.n + '. ' + esc(o.title) + '</b><small>' + esc(o.text) + '</small></button>';
        }).join('') + '</div><div class="row check-btns">' + later(c) + '</div></div>';
      setTimeout(function () {
        box.querySelectorAll('.react-opt[data-n]').forEach(function (b) {
          b.onclick = function () { var fd = new FormData(); fd.set('value', b.dataset.n); fd.set('action', 'pick'); post(c.url, fd, c.key); };
        });
      }, 0);
    } else if (c.type === 'wild' && c.kind === 'barb') {
      // всплеск дикости варвара: к8 при входе в ярость (с 14 уровня — две к8); «Тёмные щупальца» — 1к12 временных хитов
      var t12 = c.stage === 'dice', pair = !t12 && c.two;
      h = rollWin({cls: 'save-card wild-card', icon: 'u-swirl', eyebrow: 'Дикая магия', title: t12 ? 'Всплеск: бросьте 1к12' : pair ? 'Всплеск дикости: бросьте две к8' : 'Всплеск дикости: бросьте к8',
        who: '<b>' + esc(c.name) + '</b>', what: t12 ? esc(c.row || '') + ' Временные хиты запишутся сами.'
          : (c.why === 'backlash' ? 'Нестабильная отдача: новый эффект заменит нынешний.' : 'Ярость пробуждает дикую магию: эффект по таблице к8 до конца ярости.') +
            (pair ? ' Контролируемый всплеск: возьмёте один из двух, на дубле — любой.' : ''),
        enter: true, sum: false, label: t12 ? 'Выпало на к12' : pair ? 'Первая к8' : 'Выпало на к8', pair: pair ? 'Вторая к8' : '', min: 1, max: t12 ? 12 : 8,
        btns: '<button class="btn">Записать</button>' + later(c)});
      after = function (f) {
        f.addEventListener('submit', function (e) {
          e.preventDefault();
          var hi = t12 ? 12 : 8, bad = [f.d1].concat(pair ? [f.d2] : []).filter(function (i) { return !(+i.value >= 1 && +i.value <= hi) || +i.value % 1; });
          if (bad.length) { var er = box.querySelector('.roll-err'); er.textContent = 'Впишите число от 1 до ' + hi + (pair ? ' на обеих костях.' : '.'); er.hidden = false; bad[0].focus(); return; }
          var fd = new FormData(); fd.set('value', f.d1.value); if (pair) fd.set('value2', f.d2.value); fd.set('action', 'roll'); post(c.url, fd, c.key);
        });
      };
    } else if (c.type === 'wild') {
      // волна дикой магии (turntables/resources_plus.py): к20, на 1 — к100
      var big = c.stage === 'd100', heal = c.stage === 'dice', two = big && c.two;      // dice — строка волны «восстановите 2к10 хитов» (1.22)
      h = rollWin({cls: 'save-card wild-card', icon: 'u-swirl', eyebrow: 'Дикая магия', title: heal ? 'Волна: бросьте ' + c.dice : two ? 'Волна! Бросьте два к100' : big ? 'Волна! Бросьте к100' : 'Волна дикой магии?',
        who: '<b>' + esc(c.name) + '</b>', what: heal ? esc(c.row || '') + ' Хиты прибавятся сами.' : two ? 'Контролируемый хаос: потом выберете одну из двух строк таблицы.'
          : big ? 'Бросок на эффект волны дикой магии.' : 'Бросьте к20: на 1 случится волна дикой магии.',
        enter: true, sum: false, label: heal ? 'Сумма на ' + c.dice : two ? 'Первый к100' : big ? 'Выпало на к100' : 'Выпало на к20', pair: two ? 'Второй к100' : '',
        min: heal ? 2 : 1, max: big ? 100 : 20, btns: '<button class="btn">Записать</button>' + later(c)});
      after = function (f) {
        f.addEventListener('submit', function (e) {
          e.preventDefault();
          var lo = heal ? 2 : 1, hi = big ? 100 : 20, bad = [f.d1].concat(two ? [f.d2] : []).filter(function (i) { return !(+i.value >= lo && +i.value <= hi) || +i.value % 1; });
          if (bad.length) { var er = box.querySelector('.roll-err'); er.textContent = 'Впишите число от ' + lo + ' до ' + hi + (two ? ' на обоих к100.' : '.'); er.hidden = false; bad[0].focus(); return; }
          var fd = new FormData(); fd.set('value', f.d1.value); if (two) fd.set('value2', f.d2.value); fd.set('action', 'roll'); post(c.url, fd, c.key);
        });
      };
    } else if (c.type === 'itemp') {
      // предметы (turntables/items_plus.py): восстановление зарядов, «бросьте к20» на разрушение, сбор боеприпасов
      var num = c.kind !== 'pickup', brk = c.kind === 'break';
      h = rollWin({cls: 'save-card item-card', icon: 'u-backpack', eyebrow: 'Предмет', title: {recharge: 'Заряды', 'break': 'Последний заряд', pickup: 'После боя'}[c.kind],
        what: esc(c.text), enter: true, sum: false, label: brk ? 'Выпало на к20' : 'Восстановилось зарядов', min: brk ? 1 : 0, max: brk ? 20 : 99,
        btns: '<button class="btn">' + (num ? 'Записать' : 'Подобрать') + '</button>' + (c.kind === 'pickup' ? '<button type="button" class="btn btn-ghost ip-skip">Не подбирать</button>' : later(c))});
      if (!num) h = h.replace(/<div class="rq-dice">[\s\S]*?<\/div><div class="rq-extras">/, '<div class="rq-extras">');
      after = function (f) {
        f.addEventListener('submit', function (e) {
          e.preventDefault();
          if (f.d1 && dieOf(f) === null) { var er = box.querySelector('.roll-err'); er.textContent = brk ? 'Впишите число от 1 до 20.' : 'Впишите, сколько зарядов восстановилось.'; er.hidden = false; f.d1.focus(); return; }
          var fd = new FormData(); if (f.d1) fd.set('value', f.d1.value); post(c.url, fd, c.key);
        });
        var sk = f.querySelector('.ip-skip'); if (sk) sk.onclick = function () { var fd = new FormData(); fd.set('action', 'skip'); post(c.url, fd, c.key); };
      };
    } else if (c.type === 'death') {
      h = '<div class="check-card death-card"><div class="check-icon">' + ic('u-skull') + '</div><h2' +
        (c.required ? ' id="death-save-title"' : '') + '>Спасбросок от смерти</h2>' +
        '<p class="check-who">Начался ход персонажа <b>' + esc(c.name) + '</b>. У него 0 хитов, и он без сознания.</p>' +
        '<p class="death-count" aria-live="polite">Успехи: <b class="death-successes">' + c.successes +
        '</b>/3 · Провалы: <b class="death-failures">' + c.failures + '</b>/3</p>' +
        '<p class="check-dc">Бросьте к20. Итог от <b>10</b> даёт успех. На кубике <b>1</b> даёт два провала, а <b>20</b> восстанавливает 1 хит.</p>' +
        '<p class="muted small">Три успеха стабилизируют персонажа. Три провала означают гибель.</p>';
      if (c.can_enter) {
        var db = +c.bonus || 0;
        // из чего сложен бонус: «Алмазная душа», надетые предметы, «Аура защиты» паладина рядом (её можно снять отметкой)
        var dparts = (c.parts || []).map(function (p) {
          return p.opt ? '<label class="check small"><input type="checkbox" class="ds-part" data-v="' + (+p.value) + '" checked> ' + esc(p.label) + ' <b>' + sgn(+p.value) + '</b></label>'
            : '<span class="small">' + esc(p.label) + ' <b>' + sgn(+p.value) + '</b></span>';
        }).join('') + (c.off || []).map(function (t) { return '<span class="small muted">' + esc(t) + '</span>'; }).join('');
        h += '<form class="check-form"><div class="check-inputs"><label>Выпало на к20<input name="d1" type="number" min="1" max="20" inputmode="numeric" required></label>' +
          '<label title="Базовый бонус +0. Особые эффекты, например Благословение или аура паладина, могут изменить бросок.">Бонус<input name="bonus" type="number" min="-20" max="20" inputmode="numeric" value="' + db + '"></label></div>' +
          (dparts ? '<div class="death-parts">' + dparts + '</div>' : '') +
          '<p class="muted small">' + (db ? 'Бонус посчитан сам: ' + sgn(db) + '. ' : 'Базовый бонус +0. ') +
          'Модификатор характеристики не прибавляется. Поправьте число, если действует другой эффект (например, «Благословение»).</p>' +
          '<div class="rq-extras"></div><p class="check-total"><span class="verdict"></span></p><div class="row check-btns"><button type="submit" class="btn">Записать</button>' +
          (c.required ? '' : later(c)) + '</div><p class="death-error" role="alert"></p></form>';
        after = function (f) {
          f.addEventListener('change', function (e) {
            if (!e.target.classList.contains('ds-part')) return;
            f.bonus.value = (+f.bonus.value || 0) + (e.target.checked ? 1 : -1) * (+e.target.dataset.v || 0);
            f.dispatchEvent(new Event('input'));
          });
          f.addEventListener('input', function () {
            var d = +f.d1.value, t = d + (+f.bonus.value || 0), v = box.querySelector('.verdict');
            v.textContent = !d ? '' : d === 20 ? '→ встаёт с 1 хитом!' : d === 1 ? '→ два провала' :
              (f.bonus.value && +f.bonus.value ? 'итог ' + t + ' ' : '') + (t >= 10 ? '→ успех' : '→ провал');
            v.className = 'verdict ' + (d === 20 || (d !== 1 && t >= 10) ? 'ok' : 'bad');
          });
          f.addEventListener('submit', function (e) {
            e.preventDefault(); var fd = new FormData(); fd.set('pid', c.pid); fd.set('roll', f.d1.value); fd.set('bonus', f.bonus.value || 0);
            recordDeath(c, f, fd);
          });
        };
      } else h += '<p>Бонус ' + sgn(+c.bonus || 0) + ((c.parts || []).length ? ' (' + c.parts.map(function (p) { return esc(p.label) + ' ' + sgn(+p.value); }).join(', ') + ')' : '') + '. Назовите результат Мастеру.</p>' +
        (c.required ? '' : '<div class="row check-btns">' + later(c) + '</div>');
      h += '</div>';
    } else if (c.type === 'ini') {
      var ib = parseInt(String(c.bonus).replace('−', '-'), 10) || 0;
      h = rollWin({cls: 'ini-card', icon: 'u-combat', eyebrow: 'Бой начинается', title: 'Инициатива!', who: '<b>' + esc(c.name) + '</b>', bonus: ib,
        enter: c.can_enter, away: 'Бросьте к20 ' + c.bonus + ' за столом и назовите Мастеру результат.',
        btns: c.can_enter ? '<button class="btn">Записать</button>' + later(c) : later(c)});
      if (c.can_enter) after = function (f) {
        var calc = bindSum(box, f, null), err = box.querySelector('.roll-err');
        f.addEventListener('input', function () { err.hidden = true; calc(); });
        calc();
        f.addEventListener('submit', function (e) {
          e.preventDefault(); var r = calc();
          if (!r) { err.textContent = 'Впишите, что выпало на к20.'; err.hidden = false; f.d1.focus(); return; }
          var fd = new FormData(); fd.set('ini_' + c.id, r.total); fd.set('roll_' + c.id, f.d1.value);
          post(c.url, fd, c.key, {d: f.d1.value, who: c.name, what: 'инициатива'});
        });
      };
    } else if (c.type === 'ini-gm') {
      h = '<div class="check-card ini-card"><div class="check-icon">' + ic('u-combat') + '</div><h2>Инициатива</h2>' +
        '<p class="muted small">Впишите итог (к20 + бонус). Игроки, которым разрешено вносить данные, впишут сами, и их строки исчезнут отсюда.</p>' +
        '<form class="check-form ini-gm-form">' + c.rows.map(function (r) {
          return '<label class="ini-row"><span><b>' + esc(r.name) + '</b> <span class="muted small">' + ({pc: 'персонаж', npc: 'НПС', enemy: 'враг'}[r.kind] || '') +
            (r.bonus ? ', к20 ' + esc(r.bonus) : '') + '</span></span><input class="mini" name="ini_' + r.id + '" inputmode="numeric" aria-label="Инициатива: ' + esc(r.name) + '"></label>';
        }).join('') + '<div class="row check-btns"><button class="btn">Записать</button>' + later({}) + '</div></form></div>';
      after = function (f) {
        f.addEventListener('submit', function (e) {
          e.preventDefault(); var fd = new FormData(f), any = false;
          fd.forEach(function (v) { if (String(v).trim()) any = true; });
          if (!any) { dismiss(c.key); close(); return; }
          post(c.url, fd, c.key);
        });
      };
    } else if (c.type === 'turn') {
      h = '<div class="check-card turn-card"><div class="check-icon">' + ic('u-combat') + '</div><h2>Ваш ход!</h2>' +
        '<p class="check-who"><b>' + esc(c.name) + '</b> · раунд ' + c.round + '</p>' +
        ((c.with || []).length ? '<p class="turn-with">Ходите вместе с ' + c.with.map(esc).join(', ') + ', в любом порядке. Ход перейдёт дальше, когда закончат все.</p>' : '') +
        '<ul class="turn-hint-list">' +
        c.hints.map(function (x) { return '<li>' + iconize(esc(x)) + '</li>'; }).join('') + '</ul>' +
        '<div class="row check-btns"><button type="button" class="btn later">Понятно</button>' +
        (c.can_end ? '<button type="button" class="btn btn-ghost turn-end">Закончить ход</button>' : '') +
        (location.pathname === c.url.split('#')[0] ? '' : '<a class="btn btn-ghost" href="' + esc(c.url) + '">К бою →</a>') + '</div>' +
        '<button type="button" class="btn btn-ghost btn-small turn-push" data-push-offer="' + esc(c.key) + '" hidden title="«Ваш ход!» придёт на это устройство, даже если вкладка закрыта или экран погас">' + ic('u-bell') + ' Включить уведомления о ходе</button></div>';
    }
    box.innerHTML = h;
    if (window.Push) window.Push.paint();
    var f = box.querySelector('form');
    if (after && f) after(f);
    // добавки к броску героя: спасброски, спасбросок от смерти и инициатива — «Везунчик», «Удачливый», чужие кубики (1.35)
    var XK = {conc: ['save', 'концентрация'], shock: ['save', 'массивный урон'], save: ['save', 'спасбросок'], poison: ['save', 'спасбросок от яда'], gsave: ['save', 'спасбросок'], death: ['save', 'спасбросок от смерти'],
      'inj-dash': ['save', 'спасбросок Ловкости'], 'inj-act': ['save', 'спасбросок Телосложения'], 'inj-med': ['check', 'Медицина'], ini: ['check', 'инициатива']};
    if (f && f.bonus && f.d1 && c.hero_id && window.RollExtras && XK[c.type] && f.querySelector('.rq-extras')) {
      var base = +f.bonus.value || 0, slot = f.querySelector('.rq-extras');
      RollExtras.mount(slot, {hero: c.hero_id, kind: XK[c.type][0], key: c.type === 'ini' ? 'init' : c.type === 'conc' ? 'conc' : '', label: XK[c.type][1], d1: function () { return f.d1; },
        onSum: function (s) { f.bonus.value = base + s; f.dispatchEvent(new Event('input')); }, onD1: function (v) { f.d1.value = v; f.dispatchEvent(new Event('input')); }});
    }
    if (f && f.d1 && c.type === 'contest' && c.hero_id && window.RollExtras && f.querySelector('.rq-extras')) {     // состязание: бонус навыка прибавит сайт
      RollExtras.mount(f.querySelector('.rq-extras'), {hero: c.hero_id, kind: 'check', label: c.kind === 'disarm' ? 'удержать оружие' : c.kind === 'grapple' ? 'захват' : 'толчок', d1: function () { return f.d1; },
        onSum: function (s) { f.dataset.extra = s; f.dispatchEvent(new Event('input')); }, onD1: function (v) { f.d1.value = v; f.dispatchEvent(new Event('input')); }});
    }
    // бросает не герой: добавок нет, но «Знамение» прорицателя заменит и его к20 (turntables/portents.py)
    var foe = c.who || c.akey;
    if (f && f.d1 && !c.hero_id && foe && c.cid && window.RollExtras && f.querySelector('.rq-extras')) {
      RollExtras.mount(f.querySelector('.rq-extras'), {who: foe, camp: c.cid, kind: 'save', d1: function () { return f.d1; }, onD1: function (v) { f.d1.value = v; f.dispatchEvent(new Event('input')); }});
    }
    var te = box.querySelector('.turn-end');
    if (te) te.onclick = function () { var fd = new FormData(); fd.set('cb', c.cb); post(c.end_url, fd, c.key); };
    if (unsent[c.key]) { restore(box, f, unsent[c.key]); delete unsent[c.key]; }
    var lt = box.querySelector('.later');
    if (lt) lt.onclick = function () { dismiss(c.key); close(); if (lastJ) showQueue(lastJ); };
    if (f && f.d1) setTimeout(function () { f.d1.focus(); }, 30);
    else if (f) setTimeout(function () { var i = f.querySelector('input'); if (i) i.focus(); }, 30);
  }
  function showQueue(j) {
    var box = $('#check-modal'); if (!box) return;
    var items = queueItems(j);
    var required = items.find(function (c) { return c.required && !handled[c.key]; });
    if (required && deathDialog) {
      turnCard = null;
      if (!activeDeath || activeDeath.key !== required.key || activeDeath.can_enter !== required.can_enter) {
        close();
        current = required.key; activeDeath = required; noticeOpen = null;
        render(required, deathDialog);
        deathDialog.showModal();
        LY.show('roll', {el: deathDialog, card: deathDialog, label: waitName(required)});
        signal('ping');
      } else {
        if (activeDeath.successes !== required.successes) {
          deathDialog.querySelector('.death-successes').textContent = required.successes;
        }
        if (activeDeath.failures !== required.failures) {
          deathDialog.querySelector('.death-failures').textContent = required.failures;
        }
        activeDeath = required;
      }
      return;
    }
    if (activeDeath) close();
    if (animating()) return;
    var todo = items.filter(function (c) { return !handled[c.key] && !dismissed(c.key); });
    if (current && todo.some(function (c) { return c.key === current; })) return;  // окно уже открыто
    // окно общее с уведомлениями: прячем его, только если в нём было наше
    if (!todo.length) { if (current) close(); return; }
    // открыто своё окно проверки или окно, начатое самим человеком (атака, настройки), — новое подождёт
    if (!current && (!LY.may('roll') || LY.dialog())) { LY.wait('roll', waitName(todo[0])); return; }
    // человек что-то печатает в форме — новое окно подождёт, пока он не выйдет из поля
    var a = document.activeElement;
    if (!current && a && /^(INPUT|TEXTAREA|SELECT)$/.test(a.tagName) && !box.contains(a) && a.type !== 'checkbox' && a.type !== 'radio') return;
    var c = todo[0]; current = c.key; noticeOpen = null; rollOpen = null;
    render(c, box);
    box.hidden = false;
    LY.show('roll', {el: box, card: cardIn(box), label: waitName(c)});
    if (c.type !== 'turn' && c.type !== 'conc') signal('ping');
  }
  // «Внести бросок» и «вписать всем» в карточке боя — открыть окно снова
  document.addEventListener('click', function (e) {
    var b = e.target.closest('[data-prompt], [data-open-ini], [data-open-roll]');
    if (!b || !lastJ) return;
    var key = b.dataset.openRoll ? b.dataset.openRoll : b.dataset.prompt ? 'pr-' + b.dataset.prompt : (lastJ.inis || []).map(function (x) { return x.key; })[0];
    if (!key) return;
    opened[key] = 1; undismiss(key); close(); showQueue(lastJ); showRolls(lastJ.rolls || []);
  });

  /* ---------- уведомления (повышение уровня, отдых …) ---------- */
  var noticeOpen = null;
  /* ---------- «Мастер просит бросок»: окно с бонусом героя и полем для выпавшего на d20 (Сл игроку не передаётся) ---------- */
  var rollOpen = null, rollDone = false;
  var ROLL_MODES = [['', 'Обычный', ''], ['adv', 'Преимущество', '▲ '], ['dis', 'Помеха', '▼ ']];
  function showRolls(list) {
    var box = $('#check-modal'); if (!box || current || animating() || rollDone) return;
    var r = list.filter(function (x) { return !x.quiet || opened[x.key]; })[0];      // quiet — строка в окне «Что дал отдых» (static/rest-day.js)
    if (!r) { if (rollOpen) { box.hidden = true; rollOpen = null; LY.hide('roll'); } return; }
    if (rollOpen === r.key) return;
    if (!LY.may('roll') || LY.dialog()) { LY.wait('roll', 'бросок по просьбе Мастера'); return; }
    var a = document.activeElement;
    if (document.hidden || (a && /^(INPUT|TEXTAREA|SELECT)$/.test(a.tagName) && !box.contains(a) && a.type !== 'checkbox' && a.type !== 'radio')) return;
    rollOpen = r.key; noticeOpen = null;
    box.innerHTML = '<div class="check-card roll-card rq-card"><div class="rq-eyebrow">' + ic('u-dice') + '<span>Мастер просит бросок</span></div>' +
      '<h2>' + esc(r.label) + '</h2>' +
      '<p class="rq-hero">' + esc(r.hero) + '</p>' + (r.why ? '<p class="rq-what">' + esc(r.why) + '</p>' : '') +
      // «Скрыть, что именно бросают»: ни бонуса, ни режима, ни добавок — только кость (две, если так решил сайт или Мастер)
      (r.hidden ? '' : '<div class="rq-who"><span class="rq-bonus"><small>Бонус</small>' + (r.parts ?
        // из чего бонус — по нажатию на число (пунктир, подсказка .xv из static/checks.js), как в проверке из листа героя
        '<b class="xv" tabindex="0" role="button" aria-label="Бонус ' + esc(r.bonus) + ': из чего он" data-xv="' + esc(JSON.stringify({t: 'Бонус ' + r.bonus,
          l: r.parts.map(function (p) { return [p[0], sgn(+p[1])]; }).concat([['Итого к броску', r.bonus]])})) + '">' + esc(r.bonus) + '</b>'
        : '<b>' + esc(r.bonus) + '</b>') + '</span></div>') +
      (r.note ? '<blockquote class="rq-note">' + esc(r.note) + '</blockquote>' : '') +
      (r.tools && !r.hidden ? '<p class="rq-what">Поможет: ' + esc(r.tools.map(function (t) { return t.n; }).join(', ')) + '. Спросите Мастера о преимуществе</p>' : '') +
      '<form class="rq-form" novalidate>' + (r.hidden ? '<input type="hidden" name="mode" value="' + esc(r.adv || '') + '">' : '<div class="rq-modes seg radio-seg" role="radiogroup" aria-label="Как бросаете">' +
      ROLL_MODES.map(function (m) { return '<label><input type="radio" name="mode" value="' + m[0] + '"' + (m[0] === (r.adv || '') ? ' checked' : '') + '><span>' + m[2] + m[1] + '</span></label>'; }).join('') + '</div>') +
      '<div class="rq-dice"><label class="rq-die"><span class="rq-d1"></span><input name="die1" type="number" min="1" max="20" inputmode="numeric" autocomplete="off" placeholder="—"></label>' +
      '<label class="rq-die rq-d2"><span>Вторая кость</span><input name="die2" type="number" min="1" max="20" inputmode="numeric" autocomplete="off" placeholder="—"></label></div>' +
      '<div class="rq-extras"></div><input type="hidden" name="extra" value="0">' +
      '<p class="rq-sum" aria-live="polite"></p><p class="roll-err flash flash-error" hidden></p>' +
      '<button class="btn rq-send">Отправить Мастеру</button></form></div>';
    box.hidden = false;
    LY.show('roll', {el: box, card: cardIn(box), label: 'бросок по просьбе Мастера'});
    var f = box.querySelector('form'), sum = box.querySelector('.rq-sum'), err = box.querySelector('.roll-err'), plus = 0;
    if (r.hero_id && !r.hidden && window.RollExtras) {         // добавки к броску: «Везунчик», чужие кубики
      RollExtras.mount(box.querySelector('.rq-extras'), {hero: r.hero_id, kind: /^Спасбросок/.test(r.label) ? 'save' : 'check', label: r.label,
        d1: function () { return f.die1; }, onSum: function (s) { plus = s; f.extra.value = s; sync(); }, onD1: function (v) { f.die1.value = v; sync(); }});
    }
    var HINT = r.hidden ? 'Впишите выпавшее. Результат увидит только Мастер.' : 'Впишите выпавшее, и сайт посчитает итог. Результат увидит только Мастер.';
    function two() { return f.mode.value === 'adv' || f.mode.value === 'dis'; }
    function eff() {
      var d1 = +f.die1.value, d2 = two() ? +f.die2.value : 0;
      if (!f.die1.value || !(d1 >= 1 && d1 <= 20) || (two() && (!f.die2.value || !(d2 >= 1 && d2 <= 20)))) return null;
      return !two() ? d1 : f.mode.value === 'adv' ? Math.max(d1, d2) : Math.min(d1, d2);
    }
    function sync() {
      box.querySelector('.rq-d2').hidden = !two();
      box.querySelector('.rq-dice').classList.toggle('two', two());
      box.querySelector('.rq-d1').textContent = two() ? 'Первая кость' : 'Выпало на к20';
      var e = eff();
      sum.classList.toggle('ready', e != null);
      if (r.hidden) { sum.textContent = HINT; sum.classList.remove('ready'); return; }
      sum.innerHTML = e == null ? esc(HINT) : '<span class="rq-eq">' + e + ' <i>' + esc(r.bonus) + '</i>' + (plus ? ' <i>+' + plus + '</i>' : '') + '</span> = <b>' + (e + r.bonus_n + plus) + '</b>';
    }
    sync();
    f.addEventListener('input', function () { err.hidden = true; sync(); });
    f.addEventListener('change', function () { err.hidden = true; sync(); });
    f.addEventListener('submit', function (ev) {
      ev.preventDefault();
      var btn = f.querySelector('.rq-send');
      if (eff() == null) { err.textContent = 'Впишите число от 1 до 20' + (two() ? ' для обеих костей.' : '.'); err.hidden = false; return; }
      var fd = new FormData(f); fd.set('csrf_token', CFG.csrf); btn.disabled = true;
      fetch(r.url, {method: 'POST', body: fd, credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}})
        .then(function (resp) { return resp.json().catch(function () { return {}; }).then(function (j) { return [resp.ok, j]; }); })
        .then(function (x) {
          if (x[0]) { var nat = eff(); rollSent(box, r); natural(nat, r.hero, r.label, true); return; }
          err.textContent = x[1].error || 'Не удалось отправить. Попробуйте ещё раз.'; err.hidden = false; btn.disabled = false;
          if (/закрыта/.test(err.textContent)) poll(true);
        }).catch(function () { err.textContent = 'Нет связи. Попробуйте ещё раз.'; err.hidden = false; btn.disabled = false; });
    });
    signal('ping');
    setTimeout(function () { if (rollOpen === r.key && f.die1) f.die1.focus({preventScroll: true}); }, 50);
  }
  /* после ответа окно показывает только «Ответ отправлен» — без итога и Сл; закрывается кнопкой или само */
  function rollSent(box, r) {
    rollOpen = null; rollDone = true; handled[r.key] = 1;
    box.innerHTML = '<div class="check-card roll-card rq-card roll-done"><div class="rq-eyebrow">' + ic('u-dice') + '<span>Мастер просит бросок</span></div><div class="rq-seal">✓</div><h2>Ответ отправлен</h2>' +
      '<p class="muted">' + esc(r.hero) + ': ' + esc(r.label) + '</p><p>Результат узнает только Мастер.</p>' +
      '<div class="row check-btns"><button type="button" class="btn">Хорошо</button></div></div>';
    function end() {
      if (!rollDone) return;
      rollDone = false;
      if (box.querySelector('.roll-done')) { box.hidden = true; LY.hide('roll'); }
      poll(true);
    }
    box.querySelector('button').onclick = end;
    setTimeout(end, 4000);
    poll(true);
  }

  function showNotices(list) {
    var box = $('#check-modal'); if (!box) return;
    var n = list.filter(function (x) { return !dismissed(x.key) && !handled[x.key]; })[0];
    if (!n) { if (noticeOpen && !current && !rollOpen && !rollDone) { box.hidden = true; noticeOpen = null; LY.hide('notice'); } return; }
    if (noticeOpen === n.key) return;
    var name = n.fx ? 'итог повышения' : n.title;
    // «Новый уровень!» не выскакивает посреди боя — ждёт, пока бой закончится
    if (n.fx && ((lastJ && lastJ.turns) || []).length) { LY.wait('notice', name + ' (после боя)'); return; }
    if (current || animating() || rollOpen || rollDone || !LY.may('notice') || LY.dialog()) { LY.wait('notice', name); return; }   // проверки концентрации важнее
    // заставка «Новый уровень!» играет не здесь, а на итоговой карточке — после сохранения (templates/levelup_done.html)
    if (location.pathname === n.url.split('#')[0]) return;     // уже на нужной странице
    noticeOpen = n.key;
    box.innerHTML = '<div class="check-card notice-card"><div class="check-icon">' + iconize(esc(n.icon || '🔔')) + '</div><h2>' + esc(n.title) + '</h2>' +
      '<p>' + esc(n.text) + '</p><div class="row check-btns"><a class="btn" href="' + n.url + '">' + esc(n.button || 'Открыть') + '</a>' +
      '<button type="button" class="btn btn-ghost later">Позже</button></div></div>';
    box.hidden = false;
    LY.show('notice', {el: box, card: cardIn(box), label: name,
                       yield: function () { if (noticeOpen) { noticeOpen = null; if (!current && !rollOpen && !rollDone) box.hidden = true; } }});
    box.querySelector('.later').onclick = function () { dismiss(n.key); box.hidden = true; noticeOpen = null; LY.hide('notice'); };
  }

  /* ---------- всплывающие уведомления в углу (Мастер изменил деньги, снаряжение …) ---------- */
  var toastEls = {}, TOAST_AFTER = 10000;
  // Срок вышел, а открыто окно броска (уведомления под ним ждут, static/layers.js) — уведомление остаётся до закрытия окна
  function toastLife(id, ms) {
    var el = toastEls[id]; if (!el) return;
    clearTimeout(el._timer); el._end = Date.now() + ms;
    el._timer = setTimeout(function () { if (!LY.holding()) closeToast(id, false); }, ms);
  }
  // окно закрыли — каждое уведомление видно ещё хотя бы 10 секунд
  document.addEventListener('layers:toasts', function () {
    Object.keys(toastEls).forEach(function (id) { var el = toastEls[id]; if (el && el._end - Date.now() < TOAST_AFTER) toastLife(id, TOAST_AFTER); });
  });
  function closeToast(id, tell) {
    var el = toastEls[id]; if (!el) return;
    clearTimeout(el._timer); el.remove(); toastEls[id] = null;
    if (tell) {
      var fd = new FormData(); fd.set('csrf_token', CFG.csrf);
      fetch(CFG.url.replace(/live$/, 'toast/' + id + '/dismiss'), {method: 'POST', body: fd, credentials: 'same-origin'}).catch(function () {});
    }
  }
  function showToasts(list) {
    var stack = $('#toasts'); if (!stack) return;
    list.forEach(function (t) {
      if (toastEls[t.id] !== undefined) return;     // уже показан (или закрыт на этой странице)
      var el = document.createElement('div'), book = window.Books && Books.link(t.url);      // ведёт к книге, листу или полке: открывается прямо здесь (static/books.js)
      if (book) Object.keys(toastEls).forEach(function (id) { if (toastEls[id] && toastEls[id]._book === book.key) closeToast(id, false); });      // о той же книге — только последнее
      el.className = 'toast'; el.setAttribute('role', 'status');
      el.innerHTML = '<div class="toast-text">' + iconize(esc(t.text)) + '</div>' +
        (book ? '<button type="button" class="toast-link linkbtn">' + book.label + '</button>' : t.url && location.pathname !== t.url.split('#')[0] ? '<a class="toast-link" href="' + esc(t.url) + '">Открыть</a>' : '') +
        '<button type="button" class="toast-x" title="Закрыть" aria-label="Закрыть">×</button>';
      el.querySelector('.toast-x').onclick = function () { closeToast(t.id, true); };
      if (book) { el._book = book.key; el.querySelector('.toast-link').onclick = function () { closeToast(t.id, true); book.run(); }; }
      toastEls[t.id] = el;
      toastLife(t.id, t.left * 1000);   // 3 минуты с момента события
      stack.appendChild(el);
    });
  }
  document.addEventListener('tome:open', function (e) {      // открыли книгу, лист или полку: уведомление о них больше не нужно, прежние ждут, пока читают
    Object.keys(toastEls).forEach(function (id) { var el = toastEls[id]; if (!el) return; if (el._book === e.detail) closeToast(id, true); else el.classList.add('tome-aside'); });
  });

  /* ---------- раздаточные материалы: показ поверх страницы, с таймером и уменьшающейся обводкой ---------- */
  var ho = null;      // {key, el, chip, endAt, total, timer}
  function fmtSec(s) { s = Math.max(0, Math.ceil(s)); return Math.floor(s / 60) + ':' + ('0' + s % 60).slice(-2); }
  function hoClose(tell) {
    if (!ho) return;
    var h = ho; ho = null;
    cancelAnimationFrame(h.timer);
    if (tell && h.info.end) { var fd = new FormData(); fd.set('csrf_token', CFG.csrf); fetch(h.info.end, {method: 'POST', body: fd, credentials: 'same-origin'}).catch(function () {}); }
    h.el.classList.add('out');
    var m = h.el.querySelector('video, audio'); if (m) m.pause();
    setTimeout(function () { h.el.remove(); }, 400);
    if (h.chip) h.chip.remove();
    LY.hide('handout');
  }
  function hoTick() {
    if (!ho) return;
    if (ho.endAt) {
      var left = (ho.endAt - Date.now()) / 1000, p = Math.max(0, Math.min(100, 100 * left / ho.total));
      ho.el.style.setProperty('--p', p.toFixed(2));
      if (ho.chip) ho.chip.style.setProperty('--p', p.toFixed(2));
      var d = fmtSec(left);
      ho.el.querySelectorAll('.ho-digits').forEach(function (x) { x.textContent = d; });
      if (ho.chip) ho.chip.querySelector('.ho-digits').textContent = d;
      ho.el.classList.toggle('ending', left <= 5);
      if (left <= 0) { hoClose(false); return; }
    }
    ho.timer = requestAnimationFrame(hoTick);
  }
  // auto: свернул менеджер слоёв (открылось окно поважнее) — значок «ждёт», материал вернётся сам
  function hoMinimize(on, auto) {
    if (!ho) return;
    ho.el.hidden = on; ho.auto = !!(on && auto);
    if (on && !ho.chip) {
      ho.chip = document.createElement('button');
      ho.chip.type = 'button'; ho.chip.className = 'ho-chip';
      ho.chip.innerHTML = ic('u-portrait') + '<span>' + esc(ho.info.title) + '</span>' + (ho.endAt && ho.info.countdown ? ' <span class="ho-digits"></span>' : '');
      ho.chip.onclick = hoOpen;
      (LY.dock ? LY.dock() : document.body).appendChild(ho.chip);
    } else if (!on && ho.chip) { ho.chip.remove(); ho.chip = null; }
    if (ho.chip) {
      ho.chip.classList.toggle('waiting', ho.auto);
      ho.chip.title = ho.auto ? 'Материал ждёт, пока закроется окно поважнее' : 'Развернуть материал';
      var w = ho.chip.querySelector('.ho-wait');
      if (ho.auto && !w) ho.chip.insertAdjacentHTML('beforeend', ' <span class="ho-wait">ждёт</span>');
      if (!ho.auto && w) w.remove();
    }
    if (LY.layout) LY.layout();
  }
  function hoLayer() {
    return {el: ho.el, label: 'материал', card: function () { return ho && ho.el.querySelector('.ho-bar'); },
            yield: function () { hoMinimize(true, true); }, resume: function () { hoMinimize(false); }};
  }
  function hoOpen() { if (ho && LY.may('handout')) { hoMinimize(false); LY.show('handout', hoLayer()); } }
  function hoUserMin() { hoMinimize(true); LY.hide('handout'); }
  // новый материал Мастера: сначала конверт или лист на булавке (сцена handout в static/fx-table.js), за ним — окно.
  // true — окно подождёт. Без сцены — видео и звук, свой повторный просмотр, короткий показ и когда экран уже занят.
  var hoWait = null, hoAfter = '';          // hoAfter — материал, чья сцена только что кончилась: окно открывается на уже тёмном фоне
  function hoScene(info, timed) {
    if (hoWait && hoWait.key === info.key) return true;
    if (!window.FX || info.mine || seen('ho-fx:' + info.key) || (timed && info.left < 20) || FX.busy() || document.hidden ||
        !LY.may('scene') || LY.dialog() || (LY.typing && LY.typing())) return false;
    markSeen('ho-fx:' + info.key);
    hoWait = info;
    var go = function (d) {              // d — данные сцены, null — сразу окно
      if (hoWait !== info) return;
      if (d && !FX.busy()) { FX.scene('handout', d); return; }
      hoWait = null; showHandout(info);
    };
    fetch(info.content, {credentials: 'same-origin'}).then(function (r) { if (!r.ok) throw r.status; return r.json(); }).then(function (c) {
      if (c.kind !== 'image' || !c.src) { go(c.kind === 'video' || c.kind === 'audio' ? null : {title: info.title}); return; }
      var im = new Image(), late = setTimeout(function () { late = 0; go(null); }, 2500);       // картинка грузится долго — открываем окно, в нём видно загрузку
      im.onload = function () { if (late) { clearTimeout(late); go({title: info.title, img: c.src}); } };
      im.onerror = function () { if (late) { clearTimeout(late); go(null); } };
      im.src = c.src;
    }).catch(function () { go(null); });
    return true;
  }
  if (window.FX) FX.onIdle(function () { var i = hoWait; if (i) { hoWait = null; hoAfter = i.key; showHandout(i); hoAfter = ''; } });
  function showHandout(info) {
    if (hoWait && (!info || info.key !== hoWait.key)) hoWait = null;        // Мастер убрал или сменил материал, пока шла сцена
    if (!info) { if (ho) hoClose(false); return; }
    // закрытый игроком показ «до закрытия» больше не открывается — и на других страницах; новый показ Мастера — новый ключ
    if (seen('ho-closed:' + info.key)) { if (ho) hoClose(false); return; }
    if (ho && ho.key === info.key) {          // тот же показ: сверяем время с сервером
      if (info.left !== null && ho.endAt && Math.abs((ho.endAt - Date.now()) / 1000 - info.left) > 1.5) ho.endAt = Date.now() + info.left * 1000;
      return;
    }
    if (ho) hoClose(false);
    var timed = info.left !== null && info.left !== undefined;
    if (hoScene(info, timed)) return;
    var el = document.createElement('div');
    el.className = 'ho-overlay' + (timed && info.countdown ? ' timed' : '') + (hoAfter === info.key ? ' after-fx' : '');
    el.setAttribute('role', 'dialog'); el.setAttribute('aria-label', 'Материал от Мастера: ' + info.title);
    el.innerHTML = '<div class="ho-stage"><div class="ho-frame"><div class="ho-media"><p class="muted"><span class="fb-dots"><i></i><i></i><i></i></span> Загрузка…</p></div></div>' +
      '<div class="ho-bar"><b class="ho-title">' + esc(info.title) + '</b>' +
      (timed && info.countdown ? '<span class="ho-timer"><i class="ho-dial"></i><span class="ho-digits"></span></span>' : '') +
      '<span class="ho-btns"><button type="button" class="btn btn-small btn-ghost ho-min">Свернуть</button>' +
      (!timed ? '<button type="button" class="btn btn-small ho-x">Закрыть</button>' : '') + '</span></div></div>';
    el.dataset.hid = info.hid || '';
    document.body.appendChild(el);
    ho = {key: info.key, el: el, info: info, total: info.total || info.left || 1, endAt: timed ? Date.now() + info.left * 1000 : null};
    el.querySelector('.ho-min').onclick = hoUserMin;
    var x = el.querySelector('.ho-x'); if (x) x.onclick = function () { markSeen('ho-closed:' + info.key); hoClose(info.mine); };
    el.addEventListener('click', function (e) { if (e.target === el) hoUserMin(); });
    if (!LY.want('handout', hoLayer())) hoMinimize(true, true);     // открыто окно поважнее — материал ждёт значком в углу
    if (!seen('ho-fx:' + info.key)) signal(window.FX && FX.TUNES.handout ? 'handout' : 'ping');      // после сцены звук уже был
    hoTick();
    fetch(info.content, {credentials: 'same-origin'}).then(function (r) { if (!r.ok) throw r.status; return r.json(); }).then(function (c) {
      if (!ho || ho.key !== info.key) return;
      var m = '';
      if (c.kind === 'image' && c.src) m = '<img src="' + esc(c.src) + '" alt="' + esc(c.title) + '">';
      else if (c.kind === 'video' && c.src) m = '<video src="' + esc(c.src) + '" controls playsinline autoplay></video>';
      else if (c.kind === 'audio' && c.src) m = '<div class="ho-audio">' + ic('u-bell') + '<audio src="' + esc(c.src) + '" controls autoplay></audio></div>';
      if (c.html) m += '<div class="wiki ho-text' + (m ? ' caption' : '') + '">' + c.html + '</div>';
      el.querySelector('.ho-media').innerHTML = m;
      el.querySelector('.ho-frame').classList.add('kind-' + c.kind);
      var media = el.querySelector('video, audio');
      if (media && media.play) media.play().catch(function () { /* браузер не дал включить звук сам — есть кнопка ▶ */ });
    }).catch(function () { if (ho && ho.key === info.key) el.querySelector('.ho-media').innerHTML = '<p>Не удалось загрузить материал.</p>'; });
  }
  // переключатели в окнах материалов и пересмотр
  document.addEventListener('change', function (e) {
    var t = e.target;
    if (t.dataset.toggle) { var box = document.querySelector(t.dataset.toggle); if (box) box.hidden = !t.checked; }
    if (t.dataset.toggleOn && t.checked) { var on = document.querySelector(t.dataset.toggleOn); if (on) on.hidden = false; }
    if (t.dataset.toggleOff && t.checked) { var off = document.querySelector(t.dataset.toggleOff); if (off) off.hidden = true; }
    if (t.name === 'until_closed' && t.form && t.form.seconds) t.form.seconds.disabled = t.checked;
  });
  document.addEventListener('click', function (e) {
    var s = e.target.closest('[data-secs]');
    if (s) { var f = s.closest('form'); f.seconds.value = s.dataset.secs; f.seconds.disabled = false; if (f.until_closed) f.until_closed.checked = false; return; }
    var v = e.target.closest('[data-ho-view]');
    if (!v) return;
    v.disabled = true;
    var fd = new FormData(); fd.set('csrf_token', CFG.csrf);
    var fresh = v.closest('.ho-item') && v.closest('.ho-item').querySelector('.ho-new-tag'); if (fresh) fresh.remove();   // открыли — уже не новое
    fetch(v.dataset.hoView, {method: 'POST', body: fd, credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}})
      .then(function (r) { return r.json().then(function (j) { if (!j.ok) alert('Нельзя пересмотреть: ' + (j.error || 'нет доступа') + '.'); }); })
      .catch(function () { alert('Не удалось открыть. Обновите страницу.'); })
      .then(function () { v.disabled = false; pending = true; poll(true); });
  });

  /* ---------- тайные послания Мастера: окно посреди экрана с анимацией по виду послания ---------- */
  var msg = null;      // {key, el, info, timer}
  var msgDone = {};    // послания, которые игрок уже закрыл: прошлый ответ сервера о них ещё не знает и показал бы окно заново
  var MSG_INTRO = {letter: 1900, note: 1300, whisper: 700, vision: 900, voice: 500};   // мс до появления текста
  var MSG_SCENE = {
    letter: '<div class="msg-env"><div class="msg-env-back"></div><div class="msg-env-flap"></div><div class="msg-seal"><i></i><i></i></div></div>',
    note: '<div class="msg-door"></div>',
    whisper: '<div class="msg-dark"></div>',
    vision: '<div class="msg-haze"><i></i><i></i><i></i></div>',
    voice: '<div class="msg-pulse"></div>'
  };
  // письмо от фракции (turntables/faction_letters.py): её герб вдавлен в печать на конверте и под текстом; у записки он рядом с подписью
  function msgScene(st, seal) {
    var h = MSG_SCENE[st] || '';
    return seal && st === 'letter' ? h.replace('class="msg-seal"', 'class="msg-seal own"').replace(/<i><\/i>/g, '<i><img src="' + esc(seal) + '" alt=""></i>') : h;
  }
  function msgSign(st, sign, seal) {
    return (!seal ? '' : st === 'letter' ? '<span class="msg-wax"><img src="' + esc(seal) + '" alt=""></span>' : st === 'note' ? '<img class="msg-by" src="' + esc(seal) + '" alt="">' : '') + esc(sign);
  }
  var still = function () { return matchMedia('(prefers-reduced-motion: reduce)').matches; };
  function msgClose(markRead) {
    if (!msg) return;
    var m = msg; msg = null;
    clearInterval(m.timer); clearTimeout(m.intro);
    if (markRead && !m.opts.preview && !m.opts.replay) msgDone[m.key] = 1;
    if (markRead && m.info.read_url && !m.opts.preview && !m.info.read_at) {
      var fd = new FormData(); fd.set('csrf_token', CFG.csrf);
      fetch(m.info.read_url, {method: 'POST', body: fd, credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}})
        .catch(function () { delete msgDone[m.key]; })          // отметка не дошла (нет связи): послание покажется снова
        .then(function () { poll(true); });
    }
    m.el.classList.add('out');
    setTimeout(function () { m.el.remove(); }, 600);
    LY.hide('message');
    if (m.opts.after) m.opts.after();
  }
  function msgText(m) {
    var box = m.el.querySelector('.msg-text'), body = m.info.body;
    m.el.classList.add('shown');
    if (!m.info.typewriter || still()) { box.textContent = body; msgReady(m); return; }
    var n = 0, step = Math.max(1, Math.ceil(body.length / 220));        // длинный текст — быстрее, но не дольше ~7 с
    m.timer = setInterval(function () {
      if (m.away) return;                      // окно уступило место броску — печать подождёт
      n = Math.min(body.length, n + step);
      box.textContent = body.slice(0, n);
      if (n >= body.length) { clearInterval(m.timer); msgReady(m); }
    }, 32);
    m.el.onclick = function (e) { if (n < body.length && !e.target.closest('button')) { n = body.length - step; } };   // нажатие — дописать сразу
  }
  function msgReady(m) {
    m.el.classList.add('ready');
    if (!m.info.vanish || m.opts.replay) return;
    var total = m.info.vanish * 1000, end = Date.now() + total;
    m.timer = setInterval(function () {
      if (m.away) { end += 100; return; }       // пока окно уступило место, время исчезновения не идёт
      var left = end - Date.now();
      m.el.style.setProperty('--p', Math.max(0, 100 * left / total).toFixed(2));
      if (left <= 0) { clearInterval(m.timer); m.el.classList.add('vanishing'); setTimeout(function () { msgClose(true); }, still() ? 0 : 1200); }
    }, 100);
  }
  function showMessage(info, opts) {
    opts = opts || {};
    if (!info) return;
    if (msg && msg.key === info.key) return;
    if (!opts.preview && !opts.replay && msgDone[info.key]) return;
    if (!opts.preview && !opts.replay) {
      // не перебиваем: заставку, бросок, своё окно и набор текста; материал и уведомление уступят место сами
      var box = $('#check-modal'), a = document.activeElement;
      if (msg || document.hidden) return;
      if (animating() || !LY.may('message') || LY.dialog() || (box && !box.hidden && !LY.isOpen('notice'))) { LY.wait('message', 'тайное послание'); return; }
      if (a && /^(INPUT|TEXTAREA|SELECT)$/.test(a.tagName) && a.type !== 'checkbox' && a.type !== 'radio') return;
    } else if (msg) msgClose(false);
    var st = info.style || 'letter';
    var el = document.createElement('div');
    el.className = 'msg-overlay style-' + st + (info.vanish && !opts.replay ? ' timed' : '');
    el.setAttribute('role', 'dialog'); el.setAttribute('aria-modal', 'true');
    el.setAttribute('aria-label', 'Тайное послание' + (info.sign ? ': ' + info.sign : ''));
    var scene = msgScene(st, info.seal);
    el.innerHTML = scene + '<div class="msg-paper"><div class="msg-text"></div>' +
      (info.sign ? '<p class="msg-sign-line">' + msgSign(st, info.sign, info.seal) + '</p>' : '') +
      '<div class="msg-bar">' + (info.vanish && !opts.replay ? '<span class="msg-timer" title="Послание исчезнет"><i></i></span>' : '') +
      ((st === 'letter' || st === 'note') && !info.vanish && !opts.replay ? '<span class="msg-keep">' + (st === 'letter' ? 'Письмо' : 'Записка') + ' останется у вас в инвентаре</span>' : '') +
      '<button type="button" class="btn msg-ok">' + (opts.preview ? 'Закрыть просмотр' : info.vanish && !opts.replay ? 'Закрыть' : 'Прочитано') + '</button></div></div>';
    document.body.appendChild(el);
    msg = {key: info.key, el: el, info: info, opts: opts};
    var m = msg;
    LY.show('message', {el: el, label: 'тайное послание', card: function () { return el.querySelector('.msg-paper'); },
                        yield: function () { m.away = true; el.hidden = true; },
                        resume: function () { m.away = false; el.hidden = false; var b = el.querySelector('.msg-ok'); if (b) b.focus({preventScroll: true}); }});
    el.querySelector('.msg-ok').onclick = function () { msgClose(true); };
    if (info.sound !== false) signal('message');
    m.intro = setTimeout(function () { if (msg === m) msgText(m); }, still() ? 0 : (MSG_INTRO[st] || 600));
    setTimeout(function () { var b = el.querySelector('.msg-ok'); if (b && msg === m) b.focus({preventScroll: true}); }, 50);
  }
  window.showMessage = showMessage;
  // «Открыть как в первый раз» в «Посланиях»
  document.addEventListener('click', function (e) {
    var r = e.target.closest('.msg-replay');
    if (r) { var info = JSON.parse(r.dataset.msg); showMessage(Object.assign(info, {key: info.key + '-replay'}), {replay: true}); }
  });
  /* составление послания (Мастер): сначала проверяем группы, чтобы набранный текст не пропал из-за забытой галочки */
  document.addEventListener('submit', function (e) {
    var f = e.target;
    if (!f.classList || !f.classList.contains('msg-form')) return;
    var problems = [], good = 0;
    f.querySelectorAll('.msg-group:not([hidden])').forEach(function (g) {
      var to = g.querySelectorAll('input[type=checkbox]:checked').length, body = g.querySelector('textarea').value.trim();
      g.classList.remove('msg-bad');
      if (to && body) good++;
      else if (to || body) { problems.push('Группа ' + (+g.dataset.group + 1) + ': ' + (to ? 'напишите текст' : 'отметьте, кому')); g.classList.add('msg-bad'); }
    });
    if (!good && !problems.length) problems.push('Отметьте получателей и напишите текст');
    var box = f.querySelector('.msg-error');
    if (!problems.length) { if (box) box.remove(); return; }
    e.preventDefault();
    if (!box) { box = document.createElement('p'); box.className = 'flash flash-error msg-error'; f.querySelector('.msg-send').closest('.row').before(box); }
    box.textContent = problems.join('; ') + '. Ничего не отправлено, текст остался в форме.';
    var bad = f.querySelector('.msg-bad'); if (bad) bad.scrollIntoView({block: 'center', behavior: 'smooth'});
  });
  document.addEventListener('change', function (e) {
    var g = e.target.closest && e.target.closest('.msg-group.msg-bad');
    if (g) g.classList.remove('msg-bad');
    // кнопка говорит, что будет: «Отправить 2 игрокам»
    var f = e.target.form;
    if (f && f.classList.contains('msg-form')) msgPv(f, e.target.name === 'typewriter' && e.target.checked);
    if (f && f.classList.contains('msg-form') && /^to_/.test(e.target.name || '')) {
      var ids = {}; f.querySelectorAll('.msg-group:not([hidden]) input[type=checkbox]:checked').forEach(function (c) { ids[c.value] = 1; });
      var n = Object.keys(ids).length, lbl = f.querySelector('[data-msg-send]');
      if (lbl) lbl.textContent = n ? 'Отправить ' + n + ' ' + (n % 10 === 1 && n % 100 !== 11 ? 'игроку' : 'игрокам') : 'Отправить';
    }
  });
  document.addEventListener('click', function (e) {
    var add = e.target.closest('.msg-group-add');
    if (add) {
      var next = add.form.querySelector('.msg-group[hidden]');
      if (next) { next.hidden = false; next.querySelector('textarea').focus(); }
      add.hidden = !add.form.querySelector('.msg-group[hidden]');
      return;
    }
    var gx = e.target.closest('.msg-group-x');
    if (gx) {
      var g = gx.closest('.msg-group');
      g.querySelectorAll('input').forEach(function (i) { i.checked = false; }); g.querySelector('textarea').value = ''; g.hidden = true;
      g.form.querySelector('.msg-group-add').hidden = false;
      return;
    }
    var sec = e.target.closest('[data-msg-sec]');
    if (sec) {                                  // «− 20 с +»: шаг 5 секунд, от 3 до 600
      var inp = sec.parentNode.querySelector('input');
      inp.value = Math.max(3, Math.min(600, (+inp.value || 20) + +sec.dataset.msgSec));
      if (+sec.dataset.msgSec > 0 && inp.value % 5) inp.value = Math.min(600, inp.value - inp.value % 5);
      msgPv(sec.form);
      return;
    }
    if (e.target.closest('.msg-group-add, .msg-group-x')) { var mf = e.target.closest('form'); setTimeout(function () { msgPv(mf); }); }
  });
  document.addEventListener('input', function (e) {
    var t = e.target;
    if (!t.form || !t.form.classList.contains('msg-form')) return;
    if (t.name === 'sign' && t.value) t.form.querySelector('input[name=sign_mode][value=npc]').checked = true;
    if (t.type === 'checkbox' || t.type === 'radio') return;       // их ловит «change» ниже
    if (t.tagName === 'TEXTAREA') t.form._msgG = t.closest('.msg-group');
    msgPv(t.form);
  });
  document.addEventListener('focusin', function (e) {
    var g = e.target.closest && e.target.closest('.msg-form .msg-group');
    if (g && g.form._msgG !== g) { g.form._msgG = g; msgPv(g.form); }
  });
  /* живой предпросмотр «Так увидит …»: то же окно, что откроется у игрока, — меняется вместе с формой */
  function msgPv(f, typeIt) {
    var stage = f && f.querySelector('[data-msg-pv]');
    if (!stage) return;
    var groups = [].slice.call(f.querySelectorAll('.msg-group:not([hidden])'));
    var has = function (g) { return g.querySelector('textarea').value.trim(); };
    var g = f._msgG && !f._msgG.hidden ? f._msgG : groups.filter(has)[0] || groups[0];
    var body = g ? g.querySelector('textarea').value.trim() : '';
    var st = (f.querySelector('input[name=style]:checked') || {}).value || 'letter';
    var mode = (f.querySelector('input[name=sign_mode]:checked') || {}).value;
    var sign = mode === 'gm' ? 'Мастер' : mode === 'npc' ? f.sign.value.trim() : '', own = mode === 'faction' ? f.faction.selectedOptions[0].dataset : null;
    if (own) sign = own.face;
    var vanish = f.vanish.checked;
    var who = g ? [].map.call(g.querySelectorAll('input[type=checkbox]:checked'), function (c) { return c.closest('.msg-chip').dataset.name; }) : [];
    f.querySelector('[data-msg-pv-cap]').textContent = who.length ? 'Так увидит ' + who[0] + (who.length > 1 ? ' и ещё ' + (who.length - 1) : '') : 'Так увидит игрок';
    if (stage.dataset.st !== st) {              // сцена вида: тьма, дымка, дверь…
      stage.dataset.st = st;
      stage.className = 'msg-overlay msg-pv-stage shown ready style-' + st;
      [].slice.call(stage.children).forEach(function (c) { if (!c.classList.contains('msg-paper')) c.remove(); });
      stage.insertAdjacentHTML('afterbegin', MSG_SCENE[st] || '');
    }
    var box = stage.querySelector('.msg-text');
    clearInterval(stage._type);
    box.classList.toggle('msg-pv-empty', !body);
    var text = body || 'Здесь будет ваш текст.';
    if (typeIt && body && !still() && !document.documentElement.classList.contains('fx-reduced')) {   // включили «по буквам» — показать разок
      var n = 0, step = Math.max(1, Math.ceil(text.length / 120));
      stage._type = setInterval(function () { n = Math.min(text.length, n + step); box.textContent = text.slice(0, n); if (n >= text.length) clearInterval(stage._type); }, 32);
    } else box.textContent = text;
    var line = stage.querySelector('.msg-sign-line');
    line.innerHTML = msgSign(st, sign, own && own.crest); line.hidden = !sign;
    stage.querySelector('.msg-bar').innerHTML = (vanish ? '<span class="msg-timer" title="Послание исчезнет через ' + Math.max(3, +f.vanish_sec.value || 20) + ' с"><i></i></span>' : '') +
      ((st === 'letter' || st === 'note') && !vanish ? '<span class="msg-keep">' + (st === 'letter' ? 'Письмо' : 'Записка') + ' останется у вас в инвентаре</span>' : '');
  }
  document.querySelectorAll('.msg-form').forEach(function (f) { msgPv(f); });

  /* ---------- личные заметки: сохраняются сами ---------- */
  var noteTimers = new WeakMap();
  function saveNote(t) {
    var st = t.closest('.my-note').querySelector('.mn-status');
    var fd = new FormData(); fd.set('csrf_token', CFG.csrf); fd.set('kind', t.dataset.noteKind); fd.set('id', t.dataset.noteId); fd.set('text', t.value);
    st.textContent = 'Сохраняю…';
    noteTimers.delete(t);
    fetch('/notes/save', {method: 'POST', body: fd, credentials: 'same-origin'})
      .then(function (r) { if (!r.ok) throw r.status; return r.json(); })
      .then(function (j) { st.textContent = '✓ Сохранено в ' + j.saved; t.dataset.saved = t.value; })
      .catch(function () { st.textContent = 'Не сохранилось. Проверьте связь.'; });
  }
  document.addEventListener('input', function (e) {
    var t = e.target.closest && e.target.closest('textarea.mn-text'); if (!t) return;
    clearTimeout(noteTimers.get(t));
    noteTimers.set(t, setTimeout(function () { saveNote(t); }, 700));
  });
  document.addEventListener('focusout', function (e) {
    var t = e.target.closest && e.target.closest('textarea.mn-text');
    if (t && noteTimers.get(t)) { clearTimeout(noteTimers.get(t)); saveNote(t); }
  });

  /* ---------- «Ваш ход!» ---------- */
  var lastTurn = null, tTimer = null;     // tTimer: таймер хода {key, left, limit, paused, at, beeped}
  function fmtT(s) { s = Math.max(0, Math.ceil(s)); return Math.floor(s / 60) + ':' + ('0' + s % 60).slice(-2); }
  function timerLeft() { return !tTimer ? 0 : tTimer.paused ? tTimer.left : Math.max(0, tTimer.left - (Date.now() - tTimer.at) / 1000); }
  function tickTimer() {
    var bar = $('#turn-banner'), span = bar && bar.querySelector('.turn-timer');
    if (!span || !tTimer) return;
    var left = timerLeft();
    span.textContent = (tTimer.paused ? '⏸ ' : '⏱ ') + fmtT(left);
    bar.classList.toggle('t-low', !tTimer.paused && left > 0 && left <= 10);
    bar.classList.toggle('t-late', left <= 0);
    if (left <= 0 && !tTimer.beeped) { tTimer.beeped = true; if (tTimer.notify) signal('ping'); }
  }
  setInterval(tickTimer, 250);
  function showTurns(list, wait) {           // wait — бои, где ещё вписывают инициативу: «Ваш ход!» подождёт порядка ходов
    var bar = $('#turn-banner'); if (!bar) return;
    var t = list.filter(function (x) { return x.mine; })[0] || (CFG.admin ? list[0] : null) ||
      list.filter(function (x) { return String(x.cid) === String(CFG.cid); })[0];
    if (!t) { bar.hidden = true; lastTurn = null; turnCard = null; return; }
    bar.hidden = true;      // нижней плашки больше нет: «Ваш ход!» и таймер — в панели «Мой ход» (static/turn-panel.js); сама плашка нужна таймеру для сигнала
    bar.className = 'turn-banner' + (t.mine ? ' mine' : '');
    var tm = t.timer;     // необязательный таймер хода
    if (tm) {
      var same = tTimer && tTimer.key === t.key;
      tTimer = {key: t.key, left: tm.left, limit: tm.limit, paused: tm.paused, at: Date.now(), notify: t.mine || CFG.admin,
                beeped: same ? tTimer.beeped : tm.left <= 0};
    } else tTimer = null;
    bar.innerHTML = (t.mine
      ? ic('u-combat') + ' <b>Ваш ход!</b> ' + esc(t.name) + ' · раунд ' + t.round
      : 'Ход: <b>' + esc(t.name) + '</b> · раунд ' + t.round) +
      (tm ? ' · <b class="turn-timer"></b>' : '') + ' <a href="' + t.url + '">к бою →</a>';
    tickTimer();
    if (t.mine && (wait || []).some(function (w) { return String(t.key).split('-')[0] === w.key.slice(3); })) { turnCard = null; return; }
    if (t.mine && t.key !== lastTurn) {
      if (!seen('turn-' + t.key)) { markSeen('turn-' + t.key); signal('turn'); }
      turnCard = (t.hints && t.hints.length) || (t.with || []).length || t.can_end
        ? {key: 'turn-' + t.key, type: 'turn', name: t.name, round: t.round, hints: t.hints || [], url: t.url, with: t.with, can_end: t.can_end, end_url: t.end_url, cb: t.cb} : null;
    }
    if (!t.mine) turnCard = null;
    lastTurn = t.key;
  }

  /* ---------- опрос ---------- */
  var inflight = false;
  function poll(force) {
    if ((document.hidden && !force) || inflight || !CFG.url) return;
    inflight = true;
    var acIds = [...new Set([...document.querySelectorAll('[data-character-ac]')].map(el => el.dataset.characterAc.replace('pc-', '')))];
    var act = window.Wounds && Wounds.acting ? Wounds.acting() : '', q = (acIds.length ? ['ac=' + acIds.join(',')] : []).concat(act ? ['act=' + act] : []);
    fetch(CFG.url + (q.length ? '?' + q.join('&') : ''), {credentials: 'same-origin'}).then(function (r) { return r.ok ? r.json() : null; }).then(function (j) {
      if (!j) { document.dispatchEvent(new Event('live:offline')); return; }
      document.dispatchEvent(new Event('live:online'));
      Object.entries(j.ac || {}).forEach(([uid, ac]) => {
        document.querySelectorAll('[data-character-ac="' + uid + '"]').forEach(el => { (el.querySelector('.xv') || el).textContent = ac.value; el.title = ac.manual ? 'Указан вручную' : ac.how; });
        document.querySelectorAll('[data-auto-ac="' + uid + '"]').forEach(el => el.textContent = ac.auto);
        document.querySelectorAll('[data-ac-how="' + uid + '"]').forEach(el => el.textContent = ac.how);
      });
      CFG.common_sound_only = !!j.common_sound_only;
      CFG.csrf = j.csrf || CFG.csrf;
      if (CFG.cid && versions && j.v[CFG.cid] !== versions[CFG.cid]) pending = true;
      versions = j.v;
      if (pending) refresh();
      if (CFG.cid && j.v[CFG.cid] !== (window.__rollV || {})[CFG.cid]) { (window.__rollV = window.__rollV || {})[CFG.cid] = j.v[CFG.cid]; refreshRollLive(); if (window.Aff) window.Aff.tick(); }
      lastJ = j;
      try { document.dispatchEvent(new CustomEvent('live-data', {detail: j})); } catch (e) { /* старые браузеры */ }
      if (window.FX && FX.tableSync) FX.tableSync(waiting, j, markSeen, function (c) { return fighters(c, j); });
      combatStart(j.combat_start || [], j);
      fxEvents(j.fx || [], j);
      showTurns(j.turns || [], j.ini_wait);
      showQueue(j);
      showRolls(j.rolls || []);
      showNotices(j.notices || []);
      showToasts(j.toasts || []);
      if (window.Break) Break.update(j.brk || [], j.brk_nudge || []);       // перерыв и «Перерыв?»: static/break.js
      showHandout(j.handout);
      showMessage(j.message);
      if (window.Intro) Intro.update(j.intro || null, CFG.admin ? 'gm' : 'pl');   // вступление сессии: static/intro.js
      if (window.Music) Music.update(j.music || null, CFG.admin ? 'gm' : 'pl');   // фоновая музыка: static/music.js
      if (window.lootDealLive) window.lootDealLive(j.loot_deals || []);
      if (window.chatLive) window.chatLive(j);
    }).catch(function () { document.dispatchEvent(new Event('live:offline')); /* сеть пропала — попробуем снова */ }).then(function () { inflight = false; });
  }
  if (window.FX) { FX.scan(); FX.arrivals(); if (FX.journal) FX.journal(); }   // первый снимок; изменения, случившиеся за перезагрузку, тоже проиграются
  setInterval(poll, 1500);
  document.addEventListener('visibilitychange', function () { if (!document.hidden) poll(true); });
  poll(true);
  window.livePoll = poll;
  window.liveRefreshNow = function () { pending = true; refresh(); };   // «потянуть, чтобы обновить» (static/motion.js)
})();
