/* Бросок атаки в окне «Действие» (turntables/combat_plus.py): бонус, переключатели, причины ▲/▼, к20 → «Попадание» или «Промах».
   Бьёт оружие, приём, действие существа и заклинание с проверкой попадания. Игрок не видит КД цели и шанса; Мастер видит расчёт.
   Итог уходит событием atk-outcome (hit, crit, miss или пусто) — показывает его static/action-win.js. */
(function () {
  'use strict';
  var box = document.getElementById('atk-box'); if (!box) return;
  var f = document.getElementById('action-form'), cfg = box.dataset, info = null, busy = 0, extra = 0, sure = 0, fixed = 0, sent = false;          // fixed — «Знамение»: число вместо к20, живёт до броска
  var $ = function (s) { return box.querySelector(s); };
  var esc = function (s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]; }); };
  var markOn = null;        // «Пометить цель»: что выбрал человек, пока окно открыто (null — как по умолчанию)
  var thrown = false, lastSel = '', wanted = '';      // wanted — умение, с которым пришли из вкладки «Умение»: включить, как узнаем атаку
  function cast() {         // чем накладывают заклинание: от этого кости и Сл
    if (!isSpell()) return '';
    var s = document.getElementById('slot'), w = document.getElementById('cast_way');
    return '&slot=' + encodeURIComponent(s ? s.value : '') + '&way=' + encodeURIComponent(w ? w.value : '');
  }
  var SRC = ['src-weapon', 'src-melee', 'src-monster'];        // у «— без оружия —» в «Чем бьёт» адрес выбранного приёма — в data-src

  function isSpell() { var t = f.querySelector('input[name=type]:checked'); return !!t && t.value === 'spell'; }
  function srcSel() {
    if (isSpell()) {        // луч или удар заклинанием: один бросок; несколько лучей бросают за столом, каждый своим к20
      var F = window.ActionForm, sp = F && F.curSpell(), n = sp && sp.nums;
      return n && n.atk && !(F.rays(sp) > 1) ? 'src-spell=' + sp.id : '';
    }
    var tp = f.querySelector('input[name=type]:checked'); if (!tp || tp.value !== 'attack') return '';
    for (var i = 0; i < SRC.length; i++) {
      var el = document.getElementById(SRC[i]); if (!el || !el.value) continue;
      var o = el.selectedOptions[0]; return (o && o.dataset.src) || SRC[i] + '=' + el.value;
    }
    return '';
  }
  function target() { return $('#atk-target').value; }
  function picked() { return Array.prototype.map.call(box.querySelectorAll('.atk-r:checked'), function (i) { return i.dataset.r; }); }
  function outcome(v) { document.dispatchEvent(new CustomEvent('atk-outcome', {detail: v})); }
  function clearResult() {
    var had = !!$('.atk-result').innerHTML;
    $('.atk-result').innerHTML = ''; $('.atk-result').className = 'atk-result'; document.getElementById('atk_id').value = '';
    if (had) outcome('');
    var ad = $('.atk-addons'); if (ad) { ad.innerHTML = ''; ad.hidden = true; }
    if (window.DamageParts) DamageParts.crit();
  }

  function mode() {
    if (!info) return 'normal';
    var on = picked(), adv = false, dis = false, a = [], d = [];
    info.reasons.forEach(function (r) { if (on.indexOf(r.id) >= 0) { if (r.side === 'adv') { adv = true; a.push(r.text); } else { dis = true; d.push(r.text); } } });
    var m = fixed || adv && dis ? 'normal' : adv ? 'adv' : dis ? 'dis' : 'normal';
    $('.atk-mode').innerHTML = fixed ? '' : adv && dis ? 'Обычный бросок: преимущество и помеха отменяют друг друга.'
      : m === 'adv' ? '<b class="atk-side adv">▲ Преимущество</b>: бросьте два к20, берётся больший.' : m === 'dis' ? '<b class="atk-side dis">▼ Помеха</b>: бросьте два к20, берётся меньший.' : '';
    if (m === 'adv' && info.feat_adv) $('.atk-mode').innerHTML += '<span class="feat-tip">' + window.ic('u-feature') + ' <span>' + esc(info.feat_adv) + '</span></span>';      // «Эльфийская точность» (turntables/feat_hints.py)
    $('.atk-d2').hidden = m === 'normal';
    $('.atk-dice').classList.toggle('two', m !== 'normal');
    $('.atk-d1-l').textContent = m === 'normal' ? 'Выпало на к20' : 'Первый к20';
    return m;
  }

  function fix(v) { fixed = v; $('#atk-d1').value = v; clearResult(); mode(); if (window.ActionWin) ActionWin.sync(); }

  function load() {
    var sel = srcSel(), t = target();
    if (sent) { fixed = 0; sent = false; }
    clearResult(); info = null; document.dispatchEvent(new CustomEvent('atk-info', {detail: null}));
    $('.atk-body').hidden = !(sel && t);
    if (!sel || !t) {
      busy++; $('.atk-toggles').innerHTML = ''; $('.atk-head').textContent = '';
      return;
    }
    var my = ++busy;
    if (sel !== lastSel) { thrown = !lastSel && /[?&]thrown=1/.test(location.search); lastSel = sel; }          // «Метнуть» с поля — уже включено
    tick('thrown', thrown);
    var q = '?actor=' + encodeURIComponent(cfg.actor) + '&target=' + encodeURIComponent(t) + '&src=' + encodeURIComponent(sel) + (thrown ? '&thrown=1' : '') + (cfg.mh ? '&mh=' + encodeURIComponent(cfg.mh) : '') + cast();
    fetch(cfg.info + q, {credentials: 'same-origin'}).then(function (r) { return r.json(); }).then(function (j) {
      if (my !== busy) return;
      if (!j.ok) { $('.atk-head').textContent = j.error || 'Эту атаку сайт не считает: отметьте, попали или нет.'; $('.atk-body').hidden = true; document.dispatchEvent(new CustomEvent('atk-fail')); return; }
      info = j;
      document.dispatchEvent(new CustomEvent('atk-info', {detail: j}));        // «Оглушить, а не убить» — только у рукопашной (action.html)
      $('.atk-head').textContent = '';
      // бонус, урон и (Мастеру) КД цели — плашками, как в окнах бросков
      var N = j.nums || {}, dm = [N.base].concat((N.extra || []).map(function (x) { return x.dice; })).filter(Boolean).join(' + ');
      $('.atk-who').innerHTML = '<span class="rq-bonus"><small>К попаданию</small><b>' + esc(j.bonus_txt) + '</b></span>' +
        (dm ? '<span class="rq-bonus atk-dmg-pill"><small>Урон</small><b>' + esc(dm) + '</b></span>' : '') +
        (j.ac !== undefined ? '<span class="rq-bonus rq-dc atk-gm" data-tip="Видит только Мастер"><small>КД цели</small><b>' + (j.ac === null ? '?' : j.ac) +
          (j.cover ? '+' + j.cover : '') + '</b></span>' : '');
      $('.atk-reasons').innerHTML = j.reasons.map(function (r) {
        return '<li><label class="plate aw-tick"><input type="checkbox" class="atk-r" data-r="' + esc(r.id) + '"' + (r.on ? ' checked' : '') + '>' +
          '<b class="atk-side ' + r.side + '">' + (r.side === 'adv' ? '▲' : '▼') + '</b><span>' + esc(r.text) + '</span></label></li>';
      }).join('');
      $('.atk-auto').hidden = !j.auto;
      if (j.auto) { $('.atk-auto span').textContent = j.auto_why; $('#atk-autocrit').checked = true; }
      $('.atk-notes').innerHTML = (j.notes || []).map(function (n) { return '<li>' + esc(n) + '</li>'; }).join('');
      // тумблеры: «Мастер большого оружия», «Меткий стрелок», «Безрассудная атака», «Ярость» — меняют бонус и урон сразу
      // «Мастер большого оружия (−5 / +10)» → плашка «Мастер большого оружия» с бейджем «−5 / +10» и «?»; недоступная — серым с причиной
      var tog = function (cls, attrs, on, off, nm, badge, why, q) {
        return '<span class="plate aw-tog atk-tg' + (on ? ' on' : '') + (off ? ' off' : '') + '"><label><input type="checkbox" class="' + cls + '" ' + attrs + (on ? ' checked' : '') + (off && !on ? ' disabled' : '') + '>' +
          '<span class="atk-tg-n">' + esc(nm) + (why ? '<small class="atk-tg-why">' + esc(why) + '</small>' : '') + '</span>' + (badge ? '<i>' + esc(badge) + '</i>' : '') + '</label>' +
          (q ? '<button type="button" class="aw-q" data-a="info" data-v="' + q + '" aria-expanded="false" aria-label="Что это: ' + esc(nm) + '">?</button>' : '') + '</span>';
      };
      $('.atk-toggles').innerHTML = (j.toggles || []).map(function (t) {
        var m = /^(.*?) \((.+)\)$/.exec(t.name), nm = m ? m[1] : t.name, badge = m ? m[2].replace(/ к урону$/, ' урона') : '';
        return tog('atk-tgl', 'data-k="' + t.key + '"', t.on, !t.ok, nm, badge, t.ok ? '' : t.why, t.key);
      }).join('') + (j.thrown_ok ? tog('', 'id="atk-thrown"', thrown, false, 'Метнуть', '', '', 'thrown') : '') +
        (j.mark ? tog('atk-mark', 'name="mark" value="1"', markOn === null ? j.mark.on : markOn, false, 'Пометить цель', '', '', 'mark') : '');        // «Пометка» (turntables/marking.py)
      var ex = $('.atk-extras'); ex.innerHTML = ''; extra = sure = 0;
      if (/^pc:/.test(cfg.actor) && window.RollExtras) {        // «Везунчик», «Благословение», чужие кубики — к этой атаке
        RollExtras.mount(ex, {hero: cfg.actor.slice(3), kind: 'atk', key: j.ranged ? 'atk:ranged' : j.melee ? 'atk:melee' : '', label: 'атака: ' + j.name, d1: function () { return $('#atk-d1'); }, d2: function () { return $('#atk-d2'); }, target: target,
          onHit: function () { sure = 1; clearResult(); },          // «Боевая удаль»: промах станет попаданием (turntables/boons.py)
          onSum: function (s) { extra = s; clearResult(); }, onD1: function (v) { $('#atk-d1').value = v; clearResult(); }, onFix: fix, fixed: fixed});
      } else if (window.RollExtras) {        // враг или НПС: только «Знамение» прорицателя (turntables/portents.py)
        RollExtras.mount(ex, {who: cfg.actor, camp: (/campaign\/(\d+)/.exec(cfg.info) || [])[1], kind: 'atk', d1: function () { return $('#atk-d1'); }, onD1: function (v) { $('#atk-d1').value = v; clearResult(); }, onFix: fix, fixed: fixed});
      }
      var cnt = j.attacks || {};
      $('.atk-count').textContent = cnt.max > 1 ? 'Действие «Атака»: ' + cnt.max + ' атаки за ход' + (cnt.n ? ' · сделано ' + cnt.n : '') + '.' : '';
      mode();
      var w = wanted && $('.atk-tgl[data-k="' + wanted + '"]'); wanted = '';
      if (w && !w.checked && !w.disabled) { w.checked = true; w.dispatchEvent(new Event('change', {bubbles: true})); }
    }).catch(function () { if (my !== busy) return; $('.atk-head').textContent = 'Нет связи: бонус не посчитан. Отметьте, попали или нет.'; $('.atk-body').hidden = true; document.dispatchEvent(new CustomEvent('atk-fail')); });
  }

  function tick(name, on) { var el = f.querySelector('input[name=' + name + ']'); if (el) el.checked = on; if (name === 'crit' && window.DamageParts) DamageParts.crit(); }
  function radio(name, v) { var el = f.querySelector('input[name=' + name + '][value="' + v + '"]'); if (el) { el.checked = true; el.dispatchEvent(new Event('change', {bubbles: true})); } }

  function roll() {
    var m = mode(), d1 = +$('#atk-d1').value, d2 = +$('#atk-d2').value, res = $('.atk-result');
    var bad = function (t) { res.className = 'atk-result atk-bad'; res.textContent = t; outcome(''); };
    if (!(d1 >= 1 && d1 <= 20)) { bad('Впишите, что выпало на к20: от 1 до 20.'); $('#atk-d1').focus(); return; }
    if (m !== 'normal' && !(d2 >= 1 && d2 <= 20)) { bad('Впишите второй к20.'); $('#atk-d2').focus(); return; }
    var fd = new FormData();
    fd.set('csrf_token', f.querySelector('input[name=csrf_token]').value);
    fd.set('actor', cfg.actor); fd.set('target', target()); fd.set('src', srcSel()); fd.set('d1', d1); if (m !== 'normal') fd.set('d2', d2); if (fixed) fd.set('fixed', '1');
    fd.set('picked', '1'); picked().forEach(function (id) { fd.append('on', id); });
    if (extra) fd.set('extra_bonus', extra); if (sure) fd.set('sure', '1');
    var mk = $('.atk-mark'); if (mk && mk.checked) fd.set('mark', '1'); if (cfg.mh) fd.set('mh', cfg.mh);
    var ac = $('#atk-autocrit'); fd.set('autocrit', ac && ac.checked && !$('.atk-auto').hidden ? '1' : '0');
    if (thrown) fd.set('thrown', '1');
    if (isSpell()) { var sl = document.getElementById('slot'), wy = document.getElementById('cast_way'); fd.set('slot', sl ? sl.value : ''); fd.set('way', wy ? wy.value : ''); }
    var cov = $('#atk-cover'); if (cov) fd.set('cover', cov.value);
    $('#atk-go').disabled = true;
    fetch(cfg.roll, {method: 'POST', body: fd, credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}})
      .then(function (r) { return r.json(); }).then(function (j) {
        $('#atk-go').disabled = false;
        if (!j.ok) { bad(j.error || 'Не удалось записать бросок.'); return; }
        document.getElementById('atk_id').value = j.id; sent = true;
        res.className = 'atk-result ' + (j.crit ? 'atk-crit' : j.hit ? 'atk-hit' : 'atk-miss');
        res.innerHTML = '<b class="atk-verdict">' + (j.crit ? 'Критическое попадание!' : j.hit ? '✓ Попадание' : '✗ Промах') + '</b>' +
          (j.nat1 ? '<span class="small">натуральная 1</span>' : '') +
          (j.gm ? '<span class="small atk-gm">' + esc(j.gm) + '</span>' : '');
        var t = target(), tbox = Array.prototype.filter.call(f.querySelectorAll('input[name=target]'), function (i) { return i.value === t; })[0];
        if (tbox) tbox.checked = true;
        var played = rollScene(j);
        if (j.hit) {
          radio('effect', 'damage'); tick('crit', !!j.crit);
          if (f.dtype && !f.dtype.value && j.dtype) (window.ActionForm ? window.ActionForm.setDt : function (v) { f.dtype.value = v; })(j.dtype);
          outcome(j.crit ? 'crit' : 'hit');
          if (!played) setTimeout(function () { focusNum(); }, 30);
        } else { radio('effect', 'none'); tick('crit', false); outcome('miss'); }
        if (window.FX && !j.fx) { if (j.crit) FX.float('nat20', {}, '', 'Критическое попадание!'); else if (j.nat1) FX.float('nat1', {}, '', 'Натуральная 1'); }
        addons(j.addons || [], j.crit);
        if (j.wait) waitReaction(j.wait, res);
        document.dispatchEvent(new CustomEvent('attack-rolled', {detail: j}));
      }).catch(function () { $('#atk-go').disabled = false; bad('Нет связи. Попробуйте ещё раз.'); });
  }

  // крит — сцена «Критическое попадание!», натуральная 1 героя — сцена с расколотой костью (static/fx-moments.js): сервер
  // присылает её в ответе (j.fx), та же идёт на телевизоре. Сцены ждут, пока человек печатает, поэтому поле к20 отпускаем,
  // а к полю урона (если попал) возвращаемся после сцены.
  var focusAmount = false, hooked = false;
  function focusNum() { var a = document.getElementById('aw-n'); if (a && a.offsetParent) { var r = a.getBoundingClientRect(); a.focus({preventScroll: r.top > 60 && r.bottom < innerHeight - 190}); } }
  function glow() { var r = document.querySelector('.atk-result.fx-wait'); if (r) r.classList.remove('fx-wait'); }       // свечение крита — после сцены
  function toAmount() { glow(); if (!focusAmount) return; focusAmount = false; focusNum(); }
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
            res.classList.replace('atk-crit', 'atk-hit'); res.querySelector('.atk-verdict').textContent = '✓ Попадание'; tick('crit', false); outcome('hit');
          }
          if (s.hit === false) {
            res.className = 'atk-result atk-miss'; res.querySelector('.atk-verdict').textContent = '✗ Промах';
            radio('effect', 'none'); tick('crit', false); addons([]); outcome('miss');
          }
        } else p.textContent = s.name + ': реакции нет.';
      }).catch(function () { setTimeout(tickWait, 1500); });
    })();
  }
  // реакция требует второй к20: помеха — берётся меньший, переброс — новый; итог пересчитывает сервер
  function redo(s, res) {
    var q = document.createElement('div'); q.className = 'atk-redo';
    q.innerHTML = '<label class="aw-f die"><span>' + (s.redo === 'dis' ? 'Второй к20 (помеха)' : 'Новый к20') + '</span>' +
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
          if (!j.hit) { radio('effect', 'none'); addons([]); } else radio('effect', 'damage');
          tick('crit', !!j.crit); outcome(j.crit ? 'crit' : j.hit ? 'hit' : 'miss');
        });
    }
    q.querySelector('button').onclick = go;
    inp.addEventListener('keydown', function (e) { if (e.key === 'Enter') { e.preventDefault(); go(); } });
  }
  // «После попадания можно»: отметка и своё поле «выпало» справа; отмеченное уходит отдельной строкой урона и списывает ресурс при записи.
  // Кость x.one крит тоже не удваивает («Пронзатель»).
  // x.sv — урон решит спасбросок цели («Отравитель»): число уходит отдельно (sv_…), а не в урон удара; x.back — атакующий на столько же лечится,
  // а с x.only это число только лечит: урон уже вписан вместе с ударом («Хрустальный клинок»)
  // Яд (x.psn) отмечен сразу; его кости крит не удваивает, а урон решит спасбросок цели — поэтому поле у него своё, psn_n (turntables/poisons.py)
  // x.of > 1 — «сколько»: заряды посоха ударов (0–3, не больше x.n оставшихся); кости — за каждый, id уходит как «charge:2» (у вещи на герое — «charge:41:1»)
  function times(dice, k) { return dice.replace(/^(\d*)к/, function (m0, n) { return k * (+n || 1) + 'к'; }); }
  function addons(list, crit) {
    var box = $('.atk-addons'); box.innerHTML = '';
    box.hidden = true;
    box.dataset.twice = crit && (f.dataset.crit || 'dice') === 'dice' ? '1' : '';
    if (window.DamageParts) DamageParts.crit();
    if (!list.length) return;
    box.innerHTML = '<div class="atk-ad-h"><b>После попадания можно добавить</b><span>выпало</span></div>' + list.map(function (x) {
      var dice = x.dice ? (!x.psn && !x.one && crit && (f.dataset.crit || 'dice') === 'dice' ? times(x.dice, 2) : x.dice) : '', pick = x.of > 1 && x.ok;
      return '<div class="atk-ad' + (x.ok ? '' : ' is-off') + (x.psn ? ' is-psn' : '') + (x.sv ? ' is-sv' : '') + (dice ? '' : ' no-dice') + (pick ? ' is-pick' : '') + '">' +
        (pick ? '<div class="atk-ad-card">' : '<label class="atk-ad-card">') + '<input type="checkbox" class="atk-addon" value="' + esc(x.id) + '" data-dice="' + esc(dice) +
        '" data-dt="' + esc(x.dtype) + '" data-name="' + esc(x.name) + '"' + (x.psn ? ' data-psn="1"' : '') + (x.sv ? ' data-sv="1"' : '') + (x.back ? ' data-back="1"' : '') + (x.only ? ' data-only="1"' : '') + (x.ok ? '' : ' disabled') + '><span class="atk-add-t">' +
        (x.psn ? window.ic('u-poison') : '') + '<span>' + esc(x.name) + (dice ? ' <b>' + (pick ? '' : esc(/^\d+$/.test(dice) ? '+' + dice : dice)) + '</b>' : '') + '<small>' + esc(x.cost) + (x.why ? ' — ' + esc(x.why) : '') + '</small></span></span>' +
        (pick ? '<span class="seg atk-ad-seg" role="group" aria-label="' + esc(x.name) + ': сколько потратить" data-one="' + esc(dice) + '">' + Array.from({length: x.of + 1}, function (_, k) {
          return '<button type="button" data-k="' + k + '" aria-pressed="' + !k + '"' + (k > x.n ? ' disabled' : '') + '>' + k + '</button>'; }).join('') + '</span></div>' : '</label>') +
        (dice ? '<input type="number" class="atk-ad-n" min="0" max="999" inputmode="numeric" autocomplete="off" placeholder="—" aria-label="Выпало: ' + esc(x.name + ' ' + dice) + '"' + (x.ok ? '' : ' disabled') + '>' +
          (x.back ? '<input type="hidden" class="atk-ad-back">' : '') +
          (x.psn || x.sv || x.only ? '' : '<input type="hidden" class="atk-ad-dt" value="' + esc(x.dtype) + '"><input type="hidden" class="atk-ad-cm" value="' + (window.DamageParts && !x.one ? DamageParts.max(dice) : 0) + '">') : '') + '</div>';
    }).join('');
    box.hidden = false;
    list.forEach(function (x, i) {
      var c = box.querySelectorAll('.atk-addon')[i];
      if (x.less) c.dataset.less = x.less;
      if (x.on && x.ok) { c.checked = true; adSync(c); }
    });
  }
  // «Зловещее проклятие»: умение забирает кости «Скрытой атаки» — у её строки остаётся меньше костей, а сама она отмечается
  function trade(x) {
    var box = $('.atk-addons'), sn = box.querySelector('.atk-addon[value=sneak]'), less = 0;
    if (!sn) return;
    var off = function (c) { c.checked = false; adSync(c); }, taken = function () { return [].slice.call(box.querySelectorAll('.atk-addon[data-less]:checked')); };
    if (x === sn && !x.checked) taken().forEach(off);             // без «Скрытой атаки» отдавать нечего
    if (x !== sn && x.checked && !sn.checked) { sn.checked = true; adSync(sn); }
    sn.dataset.full = sn.dataset.full || sn.dataset.dice;
    var sum = function () { return taken().reduce(function (n, c) { return n + +c.dataset.less; }, 0) * (box.dataset.twice ? 2 : 1); };
    if (x !== sn && x.checked && sum() > parseInt(sn.dataset.full, 10)) off(x);       // костей на второе такое умение не хватает
    less = sum();
    var row = sn.closest('.atk-ad'), n = row.querySelector('.atk-ad-n'), cm = row.querySelector('.atk-ad-cm'), k = /^(\d+)к(\d+)$/.exec(sn.dataset.full);
    if (!k) return;
    var left = Math.max(0, +k[1] - less), dice = left ? left + 'к' + k[2] : '0';
    sn.dataset.dice = dice; row.querySelector('.atk-add-t b').textContent = dice;
    n.setAttribute('aria-label', 'Выпало: Скрытая атака ' + dice);
    if (!left) n.value = 0; else if (n.value === '0') n.value = '';
    if (cm && window.DamageParts) { cm.value = left ? DamageParts.max(dice) : 0; DamageParts.crit(); }
  }
  // «сколько»: 0 — не тратить; иначе строка отмечена, а кости, их максимум для крита и подпись поля — на столько зарядов
  function pickN(seg, k) {
    var row = seg.closest('.atk-ad'), c = row.querySelector('.atk-addon'), n = row.querySelector('.atk-ad-n'), cm = row.querySelector('.atk-ad-cm'), one = seg.dataset.one, dice = /^\d+$/.test(one) ? String(one * (k || 1)) : times(one, k || 1);          // «1» — за каждый временный хит столько же урона
    seg.querySelectorAll('button').forEach(function (b) { b.setAttribute('aria-pressed', String(+b.dataset.k === k)); });
    c.checked = k > 0; c.value = c.value.replace(/\d+$/, k || 1); c.dataset.dice = dice;
    row.querySelector('.atk-add-t b').textContent = k ? dice : '';
    n.setAttribute('aria-label', 'Выпало: ' + c.dataset.name + ' ' + dice);
    if (cm) cm.value = window.DamageParts && +cm.value ? DamageParts.max(dice) : cm.value;
    if (!k) n.value = '';
    adSync(c);
  }
  f.addEventListener('click', function (e) {
    var b = e.target.closest('.atk-ad-seg button'); if (!b) return;
    pickN(b.parentNode, +b.dataset.k);
    if (+b.dataset.k) b.closest('.atk-ad').querySelector('.atk-ad-n').focus();
  });
  // имена полей — только у отмеченных строк: в форму уходит то, что добавили
  function adSync(x) {
    var row = x.closest('.atk-ad'), n = row.querySelector('.atk-ad-n'), on = x.checked, psn = !!x.dataset.psn, sv = !!x.dataset.sv, bk = row.querySelector('.atk-ad-back');
    row.classList.toggle('on', on);
    x.name = on ? 'addon' : '';
    if (n) { n.name = on ? (psn ? 'psn_n' : sv ? 'sv_' + x.value : x.dataset.only ? '' : 'part_n') : ''; n.required = on && (psn || sv || /^charge:/.test(x.value)); }        // заряд потрачен — выпавшее нужно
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
    var seg = e.target.closest('.atk-ad').querySelector('.atk-ad-seg');
    if (!c.checked && !c.disabled && e.target.value !== '') { if (seg) pickN(seg, 1); else { c.checked = true; adSync(c); } } else if (window.DamageParts) DamageParts.crit();
  });
  f.addEventListener('change', function (e) {
    if (e.target.classList.contains('atk-addon')) {
      adSync(e.target);
      if (e.target.dataset.less || e.target.value === 'sneak') trade(e.target);
      var num = e.target.checked && e.target.closest('.atk-ad').querySelector('.atk-ad-n');
      if (num) num.focus();
    }
    if (e.target.classList.contains('atk-mark')) { markOn = e.target.checked; e.target.closest('.aw-tog').classList.toggle('on', markOn); }
    if (e.target.id === 'atk-thrown') { thrown = e.target.checked; load(); return; }
    if (e.target.classList.contains('atk-tgl')) {
      var fd = new FormData(); fd.set('csrf_token', f.querySelector('input[name=csrf_token]').value);
      fd.set('actor', cfg.actor); fd.set('key', e.target.dataset.k); fd.set('on', e.target.checked ? '1' : '0');
      fetch(cfg.toggle, {method: 'POST', body: fd, credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}})
        .then(function (r) { return r.json(); }).then(function (j) { if (!j.ok && j.error) alert(j.error); load(); });
    }
  });
  f.addEventListener('change', function (e) {
    var id = e.target.id;
    if (e.target.classList.contains('atk-r')) { clearResult(); mode(); }
  });
  $('#atk-go').addEventListener('click', roll);
  box.addEventListener('keydown', function (e) { if (e.key === 'Enter' && e.target.classList.contains('atk-ad-n')) { e.preventDefault(); return; }
    if (e.key === 'Enter' && e.target.tagName === 'INPUT' && e.target.type === 'number') { e.preventDefault(); roll(); } });
  // цель и источник меняет вид окна (static/action-win.js) и зовёт reload; снаружи цель можно поставить и событием change на #atk-target
  $('#atk-target').addEventListener('change', load);
  window.AttackBox = {reload: load, clear: function () { clearResult(); $('#atk-d1').value = $('#atk-d2').value = ''; }, want: function (k) { wanted = k; }};
})();
