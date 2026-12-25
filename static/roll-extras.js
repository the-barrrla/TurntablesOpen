/* Добавки к броску (turntables/roll_extras.py): один блок «Можно добавить» во всех окнах бросков героя —
   атака, проверка, спасбросок, «Мастер просит бросок», проверка концентрации и повторный спасбросок.
   - «Везунчик (2/3)»: впишите второй к20 и выберите, какой взять (очко тратится);
   - чужие кубики: «к8 Вдохновения, Лира», «Благословение (+к4)», «Указание (к4)» — вписанное прибавляется к итогу;
   - свои кости умений (fx.own_die): «Прилив адреналина: +к12 (осталось 3)» — счётчик и урон себе сайт спишет сам;
   - полурослику при 1 на к20 — «Удачливый: перебросьте».
   - подсказки черт (turntables/feat_hints.py): «Бездонная удача» союзника при 1, «Хаотическая вспышка» при 1 и 20;
   - «Знамение: 18» — число прорицателя вместо к20 (turntables/portents.py): поле запирается, преимущество и помеха уже ни при чём.
     Бросает враг или НПС — вместо hero передают who («en:5») и camp (кампания): тогда в блоке только «Знамение».
   RollExtras.mount(место, {hero, kind: 'atk'|'save'|'check', key: 'sv:con'|'init'…, label, d1: () => поле к20, onSum(сумма, строки), onD1(новое значение), onFix(число «Знамения»)}) */
(function () {
  'use strict';
  var esc = function (s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]; }); };
  function csrf() { var i = document.querySelector('input[name=csrf_token]'); return (window.LIVE && window.LIVE.csrf) || (i && i.value) || ''; }
  function post(hero, fd) {
    fd.set('csrf_token', csrf());
    return fetch('/character/' + hero + '/roll-extras/use', {method: 'POST', body: fd, credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}})
      .then(function (r) { return r.json().catch(function () { return {ok: false, error: r.status === 403 ? 'Сейчас вносить нельзя.' : 'Не удалось записать.'}; }); });
  }

  function mount(host, o) {
    if (!host || !o || !(o.hero || o.who && o.camp)) return null;
    var st = {sum: 0, notes: [], done: o.fixed ? ['Знамение: ' + o.fixed + ' вместо броска'] : [], fixed: o.fixed || 0, camp: o.camp}, box = document.createElement('div');
    box.className = 'rx'; box.hidden = true;
    host.appendChild(box);
    function sum() { if (o.onSum) o.onSum(st.sum, st.notes.slice()); }
    // число встало вместо броска: поле к20 заперто, второй кости и выбора ▲/▼ нет
    function lock(v) {
      var el = o.d1 && o.d1(); st.fixed = v;
      if (el) { el.value = v; el.readOnly = true; el.classList.add('rx-fixed'); }
      var card = el && el.closest('.check-card'), modes = card && card.querySelector('input[name=mode], input[name=roll-mode]');
      if (modes) {
        var seg = modes.closest('.rq-modes'), plain = card.querySelector('input[name=' + modes.name + '][value=""], input[name=' + modes.name + '][value=normal]');
        if (seg) seg.hidden = true;
        if (plain) { plain.checked = true; plain.dispatchEvent(new Event('change', {bubbles: true})); }
      }
      if (o.onFix) o.onFix(v); else if (o.onD1) o.onD1(v);
    }
    function omen(b) {
      var fd = new FormData(), v = +b.dataset.v; fd.set('csrf_token', csrf()); fd.set('who', o.who || 'pc:' + o.hero); fd.set('what', b.dataset.what); fd.set('label', o.label || '');
      b.disabled = true;
      fetch('/campaign/' + st.camp + '/portents', {method: 'POST', body: fd, credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}})
        .then(function (r) { return r.json().catch(function () { return {ok: false, error: r.status === 403 ? 'Сейчас вносить нельзя.' : 'Не удалось записать.'}; }); })
        .then(function (j) {
          if (!j.ok) { b.disabled = false; err(j.error); return; }
          lock(v); st.done.push('Знамение: ' + v + ' вместо броска'); render(st.last);
        }).catch(function () { b.disabled = false; err('Нет связи. Попробуйте ещё раз.'); });
    }
    function render(x) {
      var parts = [];
      st.last = x; if (x.camp) st.camp = x.camp;
      if (st.fixed) x = Object.assign({}, x, {luck: null, halfling: false, hints: [], fix: [], dice: (x.dice || []).filter(function (d) { return !d.reroll; })});       // броска нет — перебрасывать нечего
      var omens = {};
      (x.fix || []).forEach(function (d) { (omens[d.from] = omens[d.from] || []).push(d); });
      var omenRows = Object.keys(omens).map(function (from) {          // строка на прорицателя: «Знамение, Элара:  18  3  7»
        return '<div class="rx-omens"><span class="rx-title small">' + window.ic('u-eye') + ' Знамение' + (from ? ', ' + esc(from) : '') + ', вместо броска:</span> ' + omens[from].map(function (d) {
          return '<button type="button" class="rx-btn rx-omen" data-what="' + esc(d.id) + '" data-v="' + d.v + '" aria-label="Знамение' + (from ? ', ' + esc(from) : '') + ': ' + d.v + ' вместо броска">' + d.v + '</button>';
        }).join(' ') + '</div>';
      }).join('');
      if (x.luck) parts.push('<button type="button" class="rx-btn rx-luck"' + (x.luck.cur > 0 ? '' : ' disabled') + '>' + window.ic('u-clover') + ' Везунчик (' + x.luck.cur + '/' + x.luck.max + '): второй к20</button>');
      (x.dice || []).forEach(function (d) {
        if (d.reroll) { parts.push('<button type="button" class="rx-btn rx-luck" data-id="' + esc(d.id) + '" data-name="' + esc(d.name.split(':')[0]) + '" data-plus="' + (d.plus || 0) + '">' + window.ic('u-dice') + ' ' + esc(d.name) + '</button>'); return; }
        if (d.hit && !o.onHit) return;
        if (d.flat || d.hit) { parts.push('<button type="button" class="rx-btn rx-own" data-id="' + esc(d.id) + '" data-n="' + (d.flat || 0) + '"' + (d.hit ? ' data-hit="1"' : '') + ' data-name="' + esc(d.name.split(':')[0]) + '">' + window.ic('u-feature') + ' ' + esc(d.name) + '</button>'); return; }
        parts.push('<button type="button" class="rx-btn rx-die" data-id="' + esc(d.id) + '" data-die="' + esc(d.die) + '" data-name="' + esc(d.name) + '" data-neg="' + (d.neg ? 1 : '') + '" data-say="' + esc(d.tip || '') + '">' + window.ic('u-dice') + ' ' + esc(d.name) + '</button>');
      });
      (x.flat || []).forEach(function (d) {          // аура союзника, до которого сайт не знает расстояния: число без броска
        if (st.done.indexOf(d.name + ': ' + (d.n < 0 ? '−' : '+') + Math.abs(d.n)) >= 0) return;
        parts.push('<button type="button" class="rx-btn rx-flat" data-n="' + d.n + '" data-name="' + esc(d.name) + '">' + window.ic('u-shield') + ' ' + esc(d.name) + ': ' + (d.n < 0 ? '−' : '+') + Math.abs(d.n) + '</button>');
      });
      box.innerHTML = omenRows + (parts.length ? '<span class="rx-title small">Можно добавить:</span> ' + parts.join(' ') : '') +
        '<div class="rx-input" hidden></div><p class="rx-halfling small" hidden>' + window.ic('u-clover') + ' Удачливый: выпала 1, перебросьте к20 и впишите новое: <input class="rx-reroll" type="number" min="1" max="20" inputmode="numeric"> <button type="button" class="btn btn-small rx-take">Взять</button></p>' +
        (x.hints || []).map(function (h, i) {
          return '<p class="rx-hint feat-tip small" data-i="' + i + '" hidden>' + window.ic(h.reroll ? 'u-clover' : 'u-feature') + ' <span>' + esc(h.text) + '</span>' +
            (h.reroll ? '<label class="small">новое <input class="rx-reroll" type="number" min="1" max="20" inputmode="numeric"></label><button type="button" class="btn btn-ghost btn-small rx-take">Взять</button>' : '') + '</p>';
        }).join('') +
        '<ul class="rx-applied small">' + st.done.map(function (t) { return '<li>✓ ' + esc(t) + '</li>'; }).join('') + '</ul><p class="rx-err small bad" hidden></p>';
      box.hidden = !omenRows && !parts.length && !x.halfling && !st.done.length;
      st.halfling = x.halfling; st.hints = x.hints || [];
      watch();
    }
    function err(t) { var e = box.querySelector('.rx-err'); e.textContent = t || ''; e.hidden = !t; }
    function applied(text) { st.done.push(text); var li = document.createElement('li'); li.textContent = '✓ ' + text; box.querySelector('.rx-applied').appendChild(li); box.hidden = false; }
    function ask(html, onOk) {
      var inp = box.querySelector('.rx-input');
      inp.innerHTML = html + ' <button type="button" class="btn btn-small rx-ok">Добавить</button> <button type="button" class="linkbtn rx-cancel">отмена</button>';
      inp.hidden = false;
      var field = inp.querySelector('input'); setTimeout(function () { field.focus(); }, 20);
      inp.querySelector('.rx-cancel').onclick = function () { inp.hidden = true; inp.innerHTML = ''; };
      inp.querySelector('.rx-ok').onclick = function () { onOk(+field.value, inp); };
      field.addEventListener('keydown', function (e) { if (e.key === 'Enter') { e.preventDefault(); e.stopPropagation(); onOk(+field.value, inp); } });
    }
    box.addEventListener('click', function (e) {
      var b = e.target.closest('.rx-btn'); if (!b) return;
      err('');
      if (b.classList.contains('rx-omen')) { omen(b); return; }
      if (b.classList.contains('rx-flat')) {
        var t = b.dataset.name + ': ' + (+b.dataset.n < 0 ? '−' : '+') + Math.abs(+b.dataset.n);
        st.sum += +b.dataset.n; st.notes.push(t); applied(t); b.remove(); sum();
        if (!box.querySelector('.rx-btn')) { var ti = box.querySelector('.rx-title'); if (ti) ti.remove(); }
        return;
      }
      if (b.classList.contains('rx-own')) {          // число без броска за счётчик: «Догма битвы» +5
        var od = new FormData(); od.set('what', b.dataset.id); od.set('value', b.dataset.n); od.set('label', o.label || ''); od.set('kind', o.kind || ''); od.set('key', o.key || '');
        post(o.hero, od).then(function (j) {
          if (!j.ok) { err(j.error); return; }
          if (b.dataset.hit) { o.onHit(); applied(b.dataset.name + ': промах станет попаданием'); render(j.extras); return; }
          var said = b.dataset.name + ': +' + b.dataset.n;
          st.sum += +b.dataset.n; st.notes.push(said); applied(said); render(j.extras); sum();
        });
        return;
      }
      if (b.classList.contains('rx-luck')) {
        ask('<label class="small">Второй к20 <input type="number" min="1" max="20" inputmode="numeric"></label>', function (v, inp) {
          if (!(v >= 1 && v <= 20)) { err('Впишите число от 1 до 20.'); return; }
          var fd = new FormData(), what = b.dataset.name || 'Везунчик', plus = +b.dataset.plus || 0; fd.set('what', b.dataset.id || 'luck'); fd.set('value', v); fd.set('label', o.label || ''); fd.set('kind', o.kind || ''); fd.set('key', o.key || '');
          post(o.hero, fd).then(function (j) {
            if (!j.ok) { err(j.error); return; }
            render(j.extras);             // сначала перерисовка (очков стало меньше), потом выбор — иначе он стёрся бы
            var pick = box.querySelector('.rx-input'), d1 = o.d1 && o.d1() ? +o.d1().value : 0;
            pick.innerHTML = 'Какой к20 взять? ' + (d1 ? '<button type="button" class="btn btn-small" data-take="' + d1 + '">' + d1 + '</button> ' : '') +
              '<button type="button" class="btn btn-small" data-take="' + v + '" data-new="1">' + v + (plus ? ' +' + plus : '') + '</button>';
            pick.hidden = false;
            pick.querySelectorAll('[data-take]').forEach(function (t) {
              t.onclick = function () { if (o.onD1) o.onD1(+t.dataset.take); if (plus && t.dataset.new) { st.sum += plus; st.notes.push(what + ': +' + plus); sum(); } applied(what + ': второй к20 ' + v + ', взят ' + t.dataset.take); pick.hidden = true; pick.innerHTML = ''; };
            });
          });
        });
        return;
      }
      var dm = String(b.dataset.die).match(/^(\d*)\D(\d+)$/), size = dm ? (+dm[1] || 1) * +dm[2] : parseInt(b.dataset.die, 10) || 20;      // «2к6» — до 12
      ask('<label class="small">Выпало на ' + esc(b.dataset.die) + ' <input type="number" min="1" max="' + size + '" inputmode="numeric"></label>' + (b.dataset.say ? '<span class="rx-tip small">' + esc(b.dataset.say) + '</span>' : ''), function (v, inp) {
        if (!(v >= 1 && v <= size)) { err('На ' + b.dataset.die + ' выпадает от 1 до ' + size + '.'); return; }
        var fd = new FormData(); fd.set('what', (/^own:/.test(b.dataset.id) ? '' : 'mark:') + b.dataset.id); fd.set('value', v); fd.set('label', o.label || ''); fd.set('kind', o.kind || ''); fd.set('key', o.key || ''); fd.set('target', o.target ? o.target() || '' : '');
        post(o.hero, fd).then(function (j) {
          if (!j.ok) { err(j.error); return; }
          var sg = b.dataset.neg ? -1 : 1;           // «Порча»: кубик отнимается
          st.sum += sg * v; st.notes.push(b.dataset.name + ': ' + (sg < 0 ? '−' : '+') + v); applied(b.dataset.name + ': ' + (sg < 0 ? '−' : '+') + v);
          inp.hidden = true; inp.innerHTML = ''; render(j.extras); sum();
        });
      });
    });
    // полурослик: 1 на к20 — переброс (без траты)
    function watch() {
      var el = o.d1 && o.d1(), hf = box.querySelector('.rx-halfling');
      if (!el || !hf) return;
      var el2 = o.d2 && o.d2();
      function dice() { return [el, el2].filter(function (x) { return x && x.offsetParent !== null; }).map(function (x) { return +x.value; }); }
      var show = function () {
        if (!hf.isConnected) return;
        hf.hidden = !(st.halfling && +el.value === 1); if (!hf.hidden) box.hidden = false;
        var got = dice();
        box.querySelectorAll('.rx-hint').forEach(function (p) {
          var h = st.hints[+p.dataset.i]; p.hidden = !(got.indexOf(1) >= 0 || h.on === 'edge' && got.indexOf(20) >= 0); if (!p.hidden) box.hidden = false;
        });
      };
      el.addEventListener('input', show); if (el2) el2.addEventListener('input', show);
      show();
      hf.querySelector('.rx-take').onclick = function () {
        var v = +hf.querySelector('.rx-reroll').value;
        if (!(v >= 1 && v <= 20)) { err('Впишите число от 1 до 20.'); return; }
        if (o.onD1) o.onD1(v);
        applied('Удачливый: переброс 1 → ' + v); hf.hidden = true;
      };
      box.querySelectorAll('.rx-hint .rx-take').forEach(function (b) {
        b.onclick = function () {
          var p = b.closest('.rx-hint'), v = +p.querySelector('.rx-reroll').value, second = +el.value !== 1 && el2;
          if (!(v >= 1 && v <= 20)) { err('Впишите число от 1 до 20.'); return; }
          err('');
          if (second) { el2.value = v; el2.dispatchEvent(new Event('input', {bubbles: true})); } else if (o.onD1) o.onD1(v);
          applied(st.hints[+p.dataset.i].name + ': переброс 1 → ' + v); p.hidden = true;
        };
      });
    }
    var url = o.hero ? '/character/' + o.hero + '/roll-extras?kind=' + encodeURIComponent(o.kind || '') + (o.key ? '&key=' + encodeURIComponent(o.key) : '')
      : '/campaign/' + o.camp + '/portents?who=' + encodeURIComponent(o.who);
    function get(first) {
      return fetch(url, {credentials: 'same-origin'}).then(function (r) { return r.ok ? r.json() : null; }).then(function (j) {
        if (!j || !j.ok) return;
        if (!first && (st.fixed || JSON.stringify(j.fix) === JSON.stringify((st.last || {}).fix) || !box.querySelector('.rx-input') || !box.querySelector('.rx-input').hidden)) return;
        render(j);
        if (first && st.fixed) lock(st.fixed);
        st.watch = j.watch;
      }).catch(function () {});
    }
    get(true);
    // в отряде есть прорицатель: пока окно открыто, он может отдать число этому броску — кнопка появится сама
    document.addEventListener('live-data', function look(e) {
      if (!box.isConnected) { document.removeEventListener('live-data', look); return; }
      var v = ((e.detail || {}).v || {})[st.camp], old = st.ver; st.ver = v;
      if (st.watch && !st.fixed && v !== old) get(false);
    });
    return {sum: function () { return st.sum; }, notes: function () { return st.notes.slice(); }, el: box};
  }
  window.RollExtras = {mount: mount};
  // «Подготовка»: условие наступило — «Сработало» (реакцией)
  document.addEventListener('click', function (e) {
    var b = e.target.closest('[data-ready-fire]'); if (!b) return;
    e.preventDefault();
    var fd = new FormData(); fd.set('csrf_token', csrf()); fd.set('who', b.dataset.who); fd.set('mark', b.dataset.readyFire);
    fetch(b.dataset.url, {method: 'POST', body: fd, credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}})
      .then(function (r) { return r.json(); }).catch(function () { return {}; }).then(function (j) {
        if (j.go) { location.href = j.go; return; }          // подготовленное заклинание: сразу записать, что вышло
        var chip = b.closest('.mark-chip'); if (chip) chip.remove(); if (window.livePoll) window.livePoll(true);
      });
  });
  // «Торин рядом» и «Торин далеко» у меток аур: поля боя нет, расстояние до её хозяина говорят за столом (turntables/auras.py)
  document.addEventListener('click', function (e) {
    var b = e.target.closest('[data-aura-near]'); if (!b || b.disabled) return;
    e.preventDefault(); b.disabled = true;
    var fd = new FormData(); fd.set('csrf_token', csrf()); fd.set('who', b.dataset.who); fd.set('owner', b.dataset.auraNear); fd.set('on', b.dataset.on);
    fetch(b.dataset.url, {method: 'POST', body: fd, credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}})
      .then(function (r) { if (!r.ok) throw 0; if (window.liveRefreshNow) window.liveRefreshNow(); }).catch(function () { b.disabled = false; });        // сразу, а не со следующим опросом: первый опрос страницы мог это изменение уже проглотить
  });
  // Мастер снимает метку в таблице боя (кнопка «×» у метки)
  document.addEventListener('click', function (e) {
    var b = e.target.closest('[data-mark-remove]'); if (!b) return;
    e.preventDefault();
    var fd = new FormData(); fd.set('csrf_token', csrf()); fd.set('who', b.dataset.who); fd.set('mark', b.dataset.markRemove);
    fetch(b.dataset.url, {method: 'POST', body: fd, credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}})
      .then(function () { var chip = b.closest('.mark-chip'); if (chip) chip.remove(); if (window.livePoll) window.livePoll(true); });
  });
})();
