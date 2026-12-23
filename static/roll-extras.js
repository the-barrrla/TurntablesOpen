/* Добавки к броску (turntables/roll_extras.py): один блок «Можно добавить» во всех окнах бросков героя —
   атака, проверка, спасбросок, «Мастер просит бросок», проверка концентрации и повторный спасбросок.
   - «Везунчик (2/3)»: впишите второй к20 и выберите, какой взять (очко тратится);
   - чужие кубики: «к8 Вдохновения от Лиры», «Благословение (+к4)», «Указание (к4)» — вписанное прибавляется к итогу;
   - полурослику при 1 на к20 — «Удачливый: перебросьте».
   - подсказки черт (turntables/feat_hints.py): «Бездонная удача» союзника при 1, «Хаотическая вспышка» при 1 и 20.
   RollExtras.mount(место, {hero, kind: 'atk'|'save'|'check', label, d1: () => поле к20, onSum(сумма, строки), onD1(новое значение)}) */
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
    if (!host || !o || !o.hero) return null;
    var st = {sum: 0, notes: [], done: []}, box = document.createElement('div');
    box.className = 'rx'; box.hidden = true;
    host.appendChild(box);
    function sum() { if (o.onSum) o.onSum(st.sum, st.notes.slice()); }
    function render(x) {
      var parts = [];
      if (x.luck) parts.push('<button type="button" class="rx-btn rx-luck"' + (x.luck.cur > 0 ? '' : ' disabled') + '>' + window.ic('u-clover') + ' Везунчик (' + x.luck.cur + '/' + x.luck.max + '): второй к20</button>');
      (x.dice || []).forEach(function (d) {
        parts.push('<button type="button" class="rx-btn rx-die" data-id="' + esc(d.id) + '" data-die="' + esc(d.die) + '" data-name="' + esc(d.name) + '" data-neg="' + (d.neg ? 1 : '') + '">' + window.ic('u-dice') + ' ' + esc(d.name) + '</button>');
      });
      box.innerHTML = (parts.length ? '<span class="rx-title small">Можно добавить:</span> ' + parts.join(' ') : '') +
        '<div class="rx-input" hidden></div><p class="rx-halfling small" hidden>' + window.ic('u-clover') + ' Удачливый: выпала 1, перебросьте к20 и впишите новое: <input class="rx-reroll" type="number" min="1" max="20" inputmode="numeric"> <button type="button" class="btn btn-small rx-take">Взять</button></p>' +
        (x.hints || []).map(function (h, i) {
          return '<p class="rx-hint feat-tip small" data-i="' + i + '" hidden>' + window.ic(h.reroll ? 'u-clover' : 'u-feature') + ' <span>' + esc(h.text) + '</span>' +
            (h.reroll ? '<label class="small">новое <input class="rx-reroll" type="number" min="1" max="20" inputmode="numeric"></label><button type="button" class="btn btn-ghost btn-small rx-take">Взять</button>' : '') + '</p>';
        }).join('') +
        '<ul class="rx-applied small">' + st.done.map(function (t) { return '<li>✓ ' + esc(t) + '</li>'; }).join('') + '</ul><p class="rx-err small bad" hidden></p>';
      box.hidden = !parts.length && !x.halfling && !st.done.length;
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
      if (b.classList.contains('rx-luck')) {
        ask('<label class="small">Второй к20 <input type="number" min="1" max="20" inputmode="numeric"></label>', function (v, inp) {
          if (!(v >= 1 && v <= 20)) { err('Впишите число от 1 до 20.'); return; }
          var fd = new FormData(); fd.set('what', 'luck'); fd.set('value', v); fd.set('label', o.label || ''); fd.set('kind', o.kind || '');
          post(o.hero, fd).then(function (j) {
            if (!j.ok) { err(j.error); return; }
            render(j.extras);             // сначала перерисовка (очков стало меньше), потом выбор — иначе он стёрся бы
            var pick = box.querySelector('.rx-input'), d1 = o.d1 && o.d1() ? +o.d1().value : 0;
            pick.innerHTML = 'Какой к20 взять? ' + (d1 ? '<button type="button" class="btn btn-small" data-take="' + d1 + '">' + d1 + '</button> ' : '') +
              '<button type="button" class="btn btn-small" data-take="' + v + '">' + v + '</button>';
            pick.hidden = false;
            pick.querySelectorAll('[data-take]').forEach(function (t) {
              t.onclick = function () { if (o.onD1) o.onD1(+t.dataset.take); applied('Везунчик: второй к20 ' + v + ', взят ' + t.dataset.take); pick.hidden = true; pick.innerHTML = ''; };
            });
          });
        });
        return;
      }
      var size = parseInt(String(b.dataset.die).replace(/\D/g, ''), 10) || 20;
      ask('<label class="small">Выпало на ' + esc(b.dataset.die) + ' <input type="number" min="1" max="' + size + '" inputmode="numeric"></label>', function (v, inp) {
        if (!(v >= 1 && v <= size)) { err('На ' + b.dataset.die + ' выпадает от 1 до ' + size + '.'); return; }
        var fd = new FormData(); fd.set('what', 'mark:' + b.dataset.id); fd.set('value', v); fd.set('label', o.label || ''); fd.set('kind', o.kind || '');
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
    fetch('/character/' + o.hero + '/roll-extras?kind=' + encodeURIComponent(o.kind || ''), {credentials: 'same-origin'})
      .then(function (r) { return r.ok ? r.json() : null; }).then(function (j) { if (j && j.ok) render(j); }).catch(function () {});
    return {sum: function () { return st.sum; }, notes: function () { return st.notes.slice(); }, el: box};
  }
  window.RollExtras = {mount: mount};
  // «Подготовка»: условие наступило — «Сработало» (реакцией)
  document.addEventListener('click', function (e) {
    var b = e.target.closest('[data-ready-fire]'); if (!b) return;
    e.preventDefault();
    var fd = new FormData(); fd.set('csrf_token', csrf()); fd.set('who', b.dataset.who); fd.set('mark', b.dataset.readyFire);
    fetch(b.dataset.url, {method: 'POST', body: fd, credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}})
      .then(function () { var chip = b.closest('.mark-chip'); if (chip) chip.remove(); if (window.livePoll) window.livePoll(true); });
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
