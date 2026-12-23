/* Окно броска атаки в «⚡ Действии» (turntables/combat_plus.py): цель, бонус, причины ▲/▼ с галочками, к20 → «Попадание» или «Промах».
   Игрок не видит КД цели и шанса; Мастер видит расчёт. При попадании форма сама отмечает цель, удар и крит. */
(function () {
  'use strict';
  var box = document.getElementById('atk-box'); if (!box) return;
  var f = document.getElementById('action-form'), cfg = box.dataset, info = null, busy = 0, extra = 0;
  var $ = function (s) { return box.querySelector(s); };
  var esc = function (s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]; }); };
  var markOn = null;        // «Пометить цель»: что выбрал человек, пока окно открыто (null — как по умолчанию)
  var SRC = ['src-weapon', 'src-melee', 'src-monster'];        // у «— без оружия —» в «Чем бьёт» адрес выбранного приёма — в data-src

  function srcSel() {
    for (var i = 0; i < SRC.length; i++) {
      var el = document.getElementById(SRC[i]); if (!el || !el.value) continue;
      var o = el.selectedOptions[0]; return (o && o.dataset.src) || SRC[i] + '=' + el.value;
    }
    return '';
  }
  function target() { return $('#atk-target').value; }
  function picked() { return Array.prototype.map.call(box.querySelectorAll('.atk-r:checked'), function (i) { return i.dataset.r; }); }
  function clearResult() {
    $('.atk-result').innerHTML = ''; $('.atk-result').className = 'atk-result'; document.getElementById('atk_id').value = '';
    var ad = $('.atk-addons'); if (ad) { ad.innerHTML = ''; ad.hidden = true; }
    if (window.DamageParts) DamageParts.crit();
  }

  function mode() {
    if (!info) return 'normal';
    var on = picked(), adv = false, dis = false, a = [], d = [];
    info.reasons.forEach(function (r) { if (on.indexOf(r.id) >= 0) { if (r.side === 'adv') { adv = true; a.push(r.text); } else { dis = true; d.push(r.text); } } });
    var m = adv && dis ? 'normal' : adv ? 'adv' : dis ? 'dis' : 'normal';
    $('.atk-mode').innerHTML = adv && dis ? 'Обычный бросок: преимущество и помеха отменяют друг друга. Бросьте один к20.'
      : m === 'adv' ? '<b class="atk-side adv">▲ Преимущество</b>: бросьте два к20, берётся больший.' : m === 'dis' ? '<b class="atk-side dis">▼ Помеха</b>: бросьте два к20, берётся меньший.' : 'Бросьте один к20.';
    if (m === 'adv' && info.feat_adv) $('.atk-mode').innerHTML += '<span class="feat-tip">' + window.ic('u-feature') + ' <span>' + esc(info.feat_adv) + '</span></span>';      // «Эльфийская точность» (turntables/feat_hints.py)
    $('.atk-d2').hidden = m === 'normal';
    $('.atk-dice').classList.toggle('two', m !== 'normal');
    $('.atk-d1-l').textContent = m === 'normal' ? 'Выпало на к20' : 'Первый к20';
    return m;
  }

  function load() {
    var sel = srcSel(), t = target();
    clearResult(); info = null; document.dispatchEvent(new CustomEvent('atk-info', {detail: null}));
    $('.atk-body').hidden = !(sel && t);
    if (!sel || !t) {
      $('.atk-toggles').innerHTML = '';
      var own = document.getElementById('own-weapon');        // своё оружие (action.html): бонуса сайт не знает
      $('.atk-head').textContent = sel ? 'Выберите цель атаки.' : own && own.value.trim() ? 'Своё оружие сайт не считает: бросок атаки — за столом.'
        : 'Выберите, чем атаковать: оружие, приём или действие существа.';
      return;
    }
    var my = ++busy, th = $('#atk-thrown');
    var q = '?actor=' + encodeURIComponent(cfg.actor) + '&target=' + encodeURIComponent(t) + '&src=' + encodeURIComponent(sel) + (th && th.checked ? '&thrown=1' : '') + (cfg.mh ? '&mh=' + encodeURIComponent(cfg.mh) : '');
    fetch(cfg.info + q, {credentials: 'same-origin'}).then(function (r) { return r.json(); }).then(function (j) {
      if (my !== busy) return;
      if (!j.ok) { $('.atk-head').textContent = j.error || 'Эту атаку не удалось разобрать. Заполните форму вручную.'; $('.atk-body').hidden = true; return; }
      info = j;
      document.dispatchEvent(new CustomEvent('atk-info', {detail: j}));        // «Оглушить, а не убить» — только у рукопашной (action.html)
      $('.atk-head').textContent = '';
      // бонус, урон и (Мастеру) КД цели — плашками, как в окнах бросков
      $('.atk-who').innerHTML = '<span class="rq-bonus"><small>К попаданию</small><b>' + esc(j.bonus_txt) + '</b></span>' +
        '<span class="rq-bonus atk-dmg-pill"><small>Урон</small><b>' + esc(String(j.dmg).replace(/^Урон:\s*/, '')) + '</b></span>' +
        (j.ac !== undefined ? '<span class="rq-bonus rq-dc atk-gm" data-tip="Видит только Мастер"><small>КД цели</small><b>' + (j.ac === null ? '?' : j.ac) +
          (j.cover ? '+' + j.cover : '') + '</b></span>' : '');
      $('.atk-reasons').innerHTML = j.reasons.map(function (r) {
        return '<li><label class="check small"><input type="checkbox" class="atk-r" data-r="' + esc(r.id) + '"' + (r.on ? ' checked' : '') + '> ' +
          '<b class="atk-side ' + r.side + '">' + (r.side === 'adv' ? '▲' : '▼') + '</b> ' + esc(r.text) + '</label></li>';
      }).join('') || '<li class="muted small">Причин для преимущества или помехи не видно.</li>';
      $('.atk-auto').hidden = !j.auto;
      if (j.auto) { $('.atk-auto span').textContent = j.auto_why; $('#atk-autocrit').checked = true; }
      var thr = $('.atk-thrown-row'); if (thr) thr.hidden = !j.thrown_ok;
      $('.atk-notes').innerHTML = (j.notes || []).map(function (n) { return '<li>' + esc(n) + '</li>'; }).join('');
      // тумблеры: «Мастер большого оружия», «Меткий стрелок», «Безрассудная атака», «Ярость» — меняют бонус и урон сразу
      // «Мастер большого оружия (−5 / +10)» → переключатель «Мастер большого оружия» с бейджем «−5 / +10»; недоступный — серым с причиной
      $('.atk-toggles').innerHTML = (j.toggles || []).map(function (t) {
        var m = /^(.*?) \((.+)\)$/.exec(t.name), nm = m ? m[1] : t.name, badge = m ? m[2] : '', off = !t.ok && !t.on;
        return '<label class="switch atk-tg' + (t.on ? ' on' : '') + (t.ok ? '' : ' off') + '"' + (t.why ? ' title="' + esc(t.why) + '"' : '') + '>' +
          '<input type="checkbox" class="atk-tgl" data-k="' + t.key + '"' + (t.on ? ' checked' : '') + (off ? ' disabled' : '') + '><span class="slider"></span>' +
          '<span class="atk-tg-t"><span class="atk-tg-n">' + esc(nm) + '</span>' + (badge ? ' <span class="atk-badge">' + esc(badge) + '</span>' : '') +
          (t.ok ? '' : ' <small class="atk-tg-why">' + esc(t.why) + '</small>') + '</span></label>';
      }).join('') + (!j.mark ? '' :        // «Пометка» (turntables/marking.py)
        '<label class="switch atk-tg atk-marktg"><input type="checkbox" class="atk-mark" name="mark" value="1"' + ((markOn === null ? j.mark.on : markOn) ? ' checked' : '') + '><span class="slider"></span>' +
        '<span class="atk-tg-t"><span class="atk-tg-n">Пометить цель</span> <span class="atk-badge">до конца ' + (/^pc:/.test(cfg.actor) ? 'вашего' : 'его') + ' след. хода</span>' +
        '<small class="atk-mark-sub">' + (/^pc:/.test(cfg.actor) ? 'Если цель отойдёт от вас, ударите вслед с преимуществом и без траты реакции' : 'Если цель отойдёт, ударит вслед с преимуществом и без траты реакции') + '</small></span></label>');
      var ex = $('.atk-extras'); ex.innerHTML = ''; extra = 0;
      if (/^pc:/.test(cfg.actor) && window.RollExtras) {        // «Везунчик», «Благословение», чужие кубики — к этой атаке
        RollExtras.mount(ex, {hero: cfg.actor.slice(3), kind: 'atk', label: 'атака: ' + j.name, d1: function () { return $('#atk-d1'); }, d2: function () { return $('#atk-d2'); },
          onSum: function (s) { extra = s; clearResult(); }, onD1: function (v) { $('#atk-d1').value = v; clearResult(); }});
      }
      var cnt = j.attacks || {};
      $('.atk-count').textContent = cnt.max > 1 ? 'Действие «Атака»: ' + cnt.max + ' атаки за ход' + (cnt.n ? ' · сделано ' + cnt.n : '') + '.' : '';
      mode();
    }).catch(function () { $('.atk-head').textContent = 'Не удалось получить сведения об атаке. Заполните форму вручную.'; });
  }

  function tick(name, on) { var el = f.querySelector('input[name=' + name + ']'); if (el) el.checked = on; if (name === 'crit' && window.DamageParts) DamageParts.crit(); }
  // крит стал обычным попаданием (реакция цели) или наоборот — подсказка урона та же, что при броске
  function dmgHint(res, crit) { var d = res.querySelector('.atk-dmg'); if (d && info) d.textContent = crit ? info.dmg_crit : info.dmg; }
  function radio(name, v) { var el = f.querySelector('input[name=' + name + '][value="' + v + '"]'); if (el) { el.checked = true; el.dispatchEvent(new Event('change', {bubbles: true})); } }

  function roll() {
    var m = mode(), d1 = +$('#atk-d1').value, d2 = +$('#atk-d2').value, res = $('.atk-result');
    if (!(d1 >= 1 && d1 <= 20)) { res.className = 'atk-result atk-bad'; res.textContent = 'Впишите, что выпало на к20 (от 1 до 20).'; $('#atk-d1').focus(); return; }
    if (m !== 'normal' && !(d2 >= 1 && d2 <= 20)) { res.className = 'atk-result atk-bad'; res.textContent = 'Впишите второй к20.'; $('#atk-d2').focus(); return; }
    var fd = new FormData();
    fd.set('csrf_token', f.querySelector('input[name=csrf_token]').value);
    fd.set('actor', cfg.actor); fd.set('target', target()); fd.set('src', srcSel()); fd.set('d1', d1); if (m !== 'normal') fd.set('d2', d2);
    fd.set('picked', '1'); picked().forEach(function (id) { fd.append('on', id); });
    if (extra) fd.set('extra_bonus', extra);
    var mk = $('.atk-mark'); if (mk && mk.checked) fd.set('mark', '1'); if (cfg.mh) fd.set('mh', cfg.mh);
    var ac = $('#atk-autocrit'); fd.set('autocrit', ac && ac.checked && !$('.atk-auto').hidden ? '1' : '0');
    var th = $('#atk-thrown'); if (th && th.checked) fd.set('thrown', '1'); tick('thrown', !!(th && th.checked));
    var cov = $('#atk-cover'); if (cov) fd.set('cover', cov.value);
    $('#atk-go').disabled = true;
    fetch(cfg.roll, {method: 'POST', body: fd, credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}})
      .then(function (r) { return r.json(); }).then(function (j) {
        $('#atk-go').disabled = false;
        if (!j.ok) { res.className = 'atk-result atk-bad'; res.textContent = j.error || 'Не удалось записать бросок.'; return; }
        document.getElementById('atk_id').value = j.id;
        res.className = 'atk-result ' + (j.crit ? 'atk-crit' : j.hit ? 'atk-hit' : 'atk-miss');
        res.innerHTML = '<b class="atk-verdict">' + (j.crit ? 'Критическое попадание!' : j.hit ? '✓ Попадание' : '✗ Промах') + '</b>' +
          (j.nat1 ? '<span class="small">натуральная 1</span>' : '') + (j.hit ? '<span class="atk-dmg">' + esc(j.dmg) + '</span>' : '') +
          (j.gm ? '<span class="small atk-gm">' + esc(j.gm) + '</span>' : '');
        var t = target(), tbox = Array.prototype.filter.call(f.querySelectorAll('input[name=target]'), function (i) { return i.value === t; })[0];
        if (tbox) tbox.checked = true;
        var played = rollScene(j);
        if (j.hit) {
          radio('effect', 'damage'); tick('crit', !!j.crit);
          if (f.dtype && !f.dtype.value && j.dtype) f.dtype.value = j.dtype;
          if (!played) { var amt = document.getElementById('amount'); if (amt) setTimeout(function () { amt.focus(); }, 30); }
        } else { radio('effect', 'none'); tick('crit', false); }
        if (window.FX && !j.fx) { if (j.crit) FX.float('nat20', {}, '', 'Критическое попадание!'); else if (j.nat1) FX.float('nat1', {}, '', 'Натуральная 1'); }
        addons(j.addons || [], j.crit);
        if (j.wait) waitReaction(j.wait, res);
        document.dispatchEvent(new CustomEvent('attack-rolled', {detail: j}));
      }).catch(function () { $('#atk-go').disabled = false; res.className = 'atk-result atk-bad'; res.textContent = 'Нет связи. Попробуйте ещё раз.'; });
  }

  // крит — сцена «Критическое попадание!», натуральная 1 героя — сцена с расколотой костью (static/fx-moments.js): сервер
  // присылает её в ответе (j.fx), та же идёт на телевизоре. Сцены ждут, пока человек печатает, поэтому поле к20 отпускаем,
  // а к полю урона (если попал) возвращаемся после сцены.
  var focusAmount = false, hooked = false;
  function glow() { var r = document.querySelector('.atk-result.fx-wait'); if (r) r.classList.remove('fx-wait'); }       // свечение крита — после сцены
  function toAmount() { glow(); if (!focusAmount) return; focusAmount = false; var amt = document.getElementById('amount'); if (amt) amt.focus(); }
  function rollScene(j) {
    if (!j.fx || !window.FX || !window.liveFx) return false;
    if (!hooked) { hooked = true; FX.onIdle(toAmount); }      // fx.js загружается позже этого файла — подписываемся при первой сцене
    if (document.activeElement && document.activeElement.blur) document.activeElement.blur();
    if (j.crit) { var r = document.querySelector('.atk-result.atk-crit'); if (r) r.classList.add('fx-wait'); }
    focusAmount = !!j.hit;
    window.liveFx(j.fx);
    if (!FX.busy()) toAmount();        // сцену уже показывали (повтор броска) — сразу к урону
    return true;
  }

  // просьба о реакции (turntables/reactions.py): «Ждём ответа Лиры…», «Не ждать»; ответ меняет итог
  function waitReaction(w, res) {
    var p = document.createElement('p'); p.className = 'small atk-wait';
    p.innerHTML = window.ic('u-hourglass') + ' Ждём ответа: ' + esc(w.name) + '… <button type="button" class="linkbtn small">Не ждать</button>';
    res.appendChild(p);
    var stop = false;
    p.querySelector('button').onclick = function () {
      stop = true;
      var fd = new FormData(); fd.set('csrf_token', f.querySelector('input[name=csrf_token]').value); fd.set('choice', 'no');
      fetch(w.skip, {method: 'POST', body: fd, credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}});
      p.textContent = 'Реакцию не ждём.';
    };
    (function tickWait() {
      if (stop) return;
      fetch(w.url, {credentials: 'same-origin'}).then(function (r) { return r.json(); }).then(function (s) {
        if (s.status === 'wait') { setTimeout(tickWait, 1000); return; }
        if (s.status === 'answered') {
          p.textContent = '↩ ' + s.name + ': ' + (s.note || 'реакция');
          if (s.redo) { redo(s, res); return; }
          if (s.crit === false && res.classList.contains('atk-crit')) {      // «Страж на пороге смерти»: крит → обычное
            res.classList.replace('atk-crit', 'atk-hit'); res.querySelector('.atk-verdict').textContent = '✓ Попадание'; tick('crit', false); dmgHint(res, false);
          }
          if (s.hit === false) {
            res.className = 'atk-result atk-miss'; res.querySelector('.atk-verdict').textContent = '✗ Промах';
            var dm = res.querySelector('.atk-dmg'); if (dm) dm.remove();
            radio('effect', 'none'); tick('crit', false); addons([]);
          }
        } else p.textContent = s.name + ': реакции нет.';
      }).catch(function () { setTimeout(tickWait, 1500); });
    })();
  }
  // реакция требует второй к20: помеха — берётся меньший, переброс — новый; итог пересчитывает сервер
  function redo(s, res) {
    var q = document.createElement('div'); q.className = 'atk-redo';
    q.innerHTML = '<label class="feat-f small-f"><span class="feat-l">' + (s.redo === 'dis' ? 'Второй к20 (помеха)' : 'Новый к20') + '</span>' +
      '<input type="number" min="1" max="20" inputmode="numeric" autocomplete="off" placeholder="—"></label>' +
      '<button type="button" class="btn">Пересчитать</button><p class="roll-err small" hidden></p>';
    res.appendChild(q);
    var inp = q.querySelector('input'); inp.focus();
    function go() {
      var fd = new FormData(); fd.set('csrf_token', f.querySelector('input[name=csrf_token]').value); fd.set('d', inp.value);
      fetch(s.redo_url, {method: 'POST', body: fd, credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}})
        .then(function (r) { return r.json(); }).then(function (j) {
          var er = q.querySelector('.roll-err');
          if (!j.ok) { er.textContent = j.error || 'Не вышло.'; er.hidden = false; return; }
          q.remove();
          res.querySelector('.atk-verdict').textContent = (j.crit ? '✓ Критическое попадание' : j.hit ? '✓ Попадание' : '✗ Промах') + ' (' + j.total + ')';
          res.className = 'atk-result ' + (j.crit ? 'atk-crit' : j.hit ? 'atk-hit' : 'atk-miss');
          if (!j.hit) { var dm = res.querySelector('.atk-dmg'); if (dm) dm.remove(); radio('effect', 'none'); addons([]); }
          tick('crit', !!j.crit); dmgHint(res, !!j.crit);
        });
    }
    q.querySelector('button').onclick = go;
    inp.addEventListener('keydown', function (e) { if (e.key === 'Enter') { e.preventDefault(); go(); } });
  }
  // «После попадания можно»: отметка и своё поле «выпало» справа; отмеченное уходит отдельной строкой урона и списывает ресурс при записи.
  // Кость x.one крит тоже не удваивает («Пронзатель»).
  // x.sv — урон решит спасбросок цели («Отравитель»): число уходит отдельно (sv_…), а не в урон удара; x.back — атакующий на столько же лечится
  // Яд (x.psn) отмечен сразу; его кости крит не удваивает, а урон решит спасбросок цели — поэтому поле у него своё, psn_n (turntables/poisons.py)
  function addons(list, crit) {
    var box = $('.atk-addons'); box.innerHTML = '';
    box.hidden = true;
    if (window.DamageParts) DamageParts.crit();
    if (!list.length) return;
    box.innerHTML = '<div class="atk-ad-h"><b>После попадания можно добавить</b><span>выпало</span></div>' + list.map(function (x) {
      var dice = x.dice ? (!x.psn && !x.one && crit && (f.dataset.crit || 'dice') === 'dice' ? x.dice.replace(/^(\d*)к/, function (m0, n) { return (2 * (+n || 1)) + 'к'; }) : x.dice) : '';
      return '<div class="atk-ad' + (x.ok ? '' : ' is-off') + (x.psn ? ' is-psn' : '') + (x.sv ? ' is-sv' : '') + (dice ? '' : ' no-dice') + '">' +
        '<label class="atk-ad-card"><input type="checkbox" class="atk-addon" value="' + esc(x.id) + '" data-dice="' + esc(dice) +
        '" data-dt="' + esc(x.dtype) + '" data-name="' + esc(x.name) + '"' + (x.psn ? ' data-psn="1"' : '') + (x.sv ? ' data-sv="1"' : '') + (x.back ? ' data-back="1"' : '') + (x.ok ? '' : ' disabled') + '><span class="atk-add-t">' +
        (x.psn ? window.ic('u-poison') : '') + '<span>' + esc(x.name) + (dice ? ' <b>' + esc(dice) + '</b>' : '') + '<small>' + esc(x.cost) + (x.why ? ' — ' + esc(x.why) : '') + '</small></span></span></label>' +
        (dice ? '<input type="number" class="atk-ad-n" min="0" max="999" inputmode="numeric" autocomplete="off" placeholder="—" aria-label="Выпало: ' + esc(x.name + ' ' + dice) + '"' + (x.ok ? '' : ' disabled') + '>' +
          (x.back ? '<input type="hidden" class="atk-ad-back">' : '') +
          (x.psn || x.sv ? '' : '<input type="hidden" class="atk-ad-dt" value="' + esc(x.dtype) + '"><input type="hidden" class="atk-ad-cm" value="' + (window.DamageParts && !x.one ? DamageParts.max(dice) : 0) + '">') : '') + '</div>';
    }).join('');
    box.hidden = false;
    list.forEach(function (x, i) { if (x.on && x.ok) { var c = box.querySelectorAll('.atk-addon')[i]; c.checked = true; adSync(c); } });
  }
  // имена полей — только у отмеченных строк: в форму уходит то, что добавили
  function adSync(x) {
    var row = x.closest('.atk-ad'), n = row.querySelector('.atk-ad-n'), on = x.checked, psn = !!x.dataset.psn, sv = !!x.dataset.sv, bk = row.querySelector('.atk-ad-back');
    row.classList.toggle('on', on);
    x.name = on ? 'addon' : '';
    if (n) { n.name = on ? (psn ? 'psn_n' : sv ? 'sv_' + x.value : 'part_n') : ''; n.required = on && (psn || sv); }
    if (n && on && n.value === '' && /^\d+$/.test(x.dataset.dice)) n.value = x.dataset.dice;        // «+3 к урону»: бросать нечего
    if (bk) { bk.name = on ? 'back_' + x.value : ''; bk.value = n.value; }
    var dt = row.querySelector('.atk-ad-dt'), cm = row.querySelector('.atk-ad-cm');
    if (dt) { dt.name = on ? 'part_dt' : ''; cm.name = on ? 'part_cm' : ''; }
    if (window.DamageParts) DamageParts.crit();
  }
  f.addEventListener('input', function (e) {
    if (!e.target.classList.contains('atk-ad-n')) return;
    var c = e.target.closest('.atk-ad').querySelector('.atk-addon');        // вписали число — значит, добавляют
    var bk = e.target.closest('.atk-ad').querySelector('.atk-ad-back'); if (bk) bk.value = e.target.value;
    if (!c.checked && !c.disabled && e.target.value !== '') { c.checked = true; adSync(c); } else if (window.DamageParts) DamageParts.crit();
  });
  f.addEventListener('change', function (e) {
    if (e.target.classList.contains('atk-addon')) {
      adSync(e.target);
      var num = e.target.checked && e.target.closest('.atk-ad').querySelector('.atk-ad-n');
      if (num) num.focus();
    }
    if (e.target.classList.contains('atk-mark')) markOn = e.target.checked;
    if (e.target.classList.contains('atk-tgl')) {
      var fd = new FormData(); fd.set('csrf_token', f.querySelector('input[name=csrf_token]').value);
      fd.set('actor', cfg.actor); fd.set('key', e.target.dataset.k); fd.set('on', e.target.checked ? '1' : '0');
      fetch(cfg.toggle, {method: 'POST', body: fd, credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}})
        .then(function (r) { return r.json(); }).then(function (j) { if (!j.ok && j.error) alert(j.error); load(); });
    }
  });
  f.addEventListener('change', function (e) {
    var id = e.target.id;
    if (SRC.indexOf(id) >= 0 || id === 'atk-target' || id === 'atk-thrown') load();
    if (e.target.classList.contains('atk-r')) { clearResult(); mode(); }
  });
  f.addEventListener('input', function (e) { if (e.target.id === 'own-weapon' && !srcSel()) load(); });
  $('#atk-go').addEventListener('click', roll);
  box.addEventListener('keydown', function (e) { if (e.key === 'Enter' && e.target.classList.contains('atk-ad-n')) { e.preventDefault(); return; }
    if (e.key === 'Enter' && e.target.tagName === 'INPUT' && e.target.type === 'number') { e.preventDefault(); roll(); } });
  // цель из списка «Цели» — подставить в окно, если там ещё пусто
  f.addEventListener('change', function (e) {
    if (e.target.name === 'target' && e.target.checked && !target() && Array.prototype.some.call($('#atk-target').options, function (o) { return o.value === e.target.value; })) {
      $('#atk-target').value = e.target.value; load();
    }
  });
  window.AttackBox = {reload: load, setTarget: function (k) { $('#atk-target').value = k; load(); }};
  load();
})();
