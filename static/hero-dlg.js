/* Окно героя из «Членов отряда».
   Поверх обычного трекера (_tracker.html): быстрые −10…+10 (кнопки с data-op/data-n — их отправляет общий обработчик live.js),
   вид урона чипами с памятью, цифровая панель, вкладки «Бой · Магия · Силы · Заметки», хиты в шапке окна на телефоне.
   Трекер после каждой правки приходит с сервера заново — поэтому всё навешивается снова (MutationObserver). */
(function () {
  'use strict';
  var CHIPS = ['slash', 'pierce', 'bludg', 'fire', 'cold', 'lightning', 'poison'];   // частые; остальные виды и окружение — в списке рядом
  var TABS = [['fight', 'Бой', '.trk-status, .trk-quiet, .rest-hint, .rest-row'], ['magic', 'Магия', '.trk-slots'],
              ['powers', 'Силы', '.trk-res'], ['notes', 'Заметки', '.trk-notes']];
  function store(k, v) { try { if (v === undefined) return localStorage.getItem(k); localStorage.setItem(k, v); } catch (e) { return null; } }
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]; }); }

  function setDsrc(t, v) {
    var sel = t.querySelector('.trk-dsrc'); if (sel) sel.value = v;
    t.querySelectorAll('.hp-q.dmg').forEach(function (b) { if (v) b.dataset.dsrc = v; else delete b.dataset.dsrc; });
    t.querySelectorAll('.hp-dt').forEach(function (c) { c.setAttribute('aria-pressed', c.dataset.v === v ? 'true' : 'false'); });
  }

  function enhance(dlg) {
    var t = dlg.querySelector('.tracker');
    if (t && t !== dlg._trk) { dlg._trk = t; ringFlow(dlg, t); }
    if (t && !t.dataset.heroOn) {
      t.dataset.heroOn = '1';
      var form = t.querySelector('.trk-hp-form');
      if (form) {
        // быстрые −10…+10: кнопки трекера с data-op и data-n — их отправляет общий обработчик (как отметки и счётчики)
        var q = document.createElement('div'); q.className = 'hp-quick'; q.setAttribute('role', 'group'); q.setAttribute('aria-label', 'Быстро: урон и лечение');
        var noHeal = !!form.querySelector('.btn-heal[disabled]');      // погибшего не лечат — и быстрые «+» выключены
        q.innerHTML = [-10, -5, -1, 1, 5, 10].map(function (d) {
          var n = Math.abs(d), dmg = d < 0;
          return '<button type="button" class="chip hp-q ' + (dmg ? 'dmg' : 'heal') + '" data-op="' + (dmg ? 'damage' : 'heal') + '" data-n="' + n + '" aria-label="' + (dmg ? 'Урон ' : 'Лечение ') + n + '"' + (!dmg && noHeal ? ' disabled' : '') + '>' + (dmg ? '−' : '+') + n + '</button>';
        }).join('') + '<button type="button" class="chip hp-pad-btn" aria-expanded="false" aria-label="Цифровая панель">123</button>';
        form.parentNode.insertBefore(q, form.nextSibling);
        // цифровая панель: любое число — в поле «Количество хитов», дальше «− Урон» / «+ Лечение»
        var pad = document.createElement('div'); pad.className = 'hp-pad'; pad.hidden = true;
        pad.innerHTML = ['1', '2', '3', '4', '5', '6', '7', '8', '9', 'C', '0', '⌫'].map(function (k) {
          return '<button type="button" class="hp-key" data-k="' + k + '" aria-label="' + (k === 'C' ? 'Очистить' : k === '⌫' ? 'Стереть цифру' : k) + '">' + k + '</button>';
        }).join('');
        q.parentNode.insertBefore(pad, q.nextSibling);
        var num = form.querySelector('[name=n]');
        q.querySelector('.hp-pad-btn').addEventListener('click', function (e) {
          pad.hidden = !pad.hidden; e.currentTarget.setAttribute('aria-expanded', pad.hidden ? 'false' : 'true');
        });
        pad.addEventListener('click', function (e) {
          var k = e.target.closest('[data-k]'); if (!k || !num) return;
          var v = num.value || '';
          num.value = k.dataset.k === 'C' ? '' : k.dataset.k === '⌫' ? v.slice(0, -1) : (v + k.dataset.k).replace(/^0+(?=\d)/, '').slice(0, 3);
        });
        // вид урона чипами (тот же выпадающий список остаётся для редких видов и окружения); последний выбор запоминается
        var sel = form.querySelector('.trk-dsrc');
        if (sel) {
          var opts = {}; Array.prototype.forEach.call(sel.options, function (o) { if (o.value) opts[o.value] = o.textContent; });
          var row = document.createElement('div'); row.className = 'hp-dtypes'; row.setAttribute('role', 'group'); row.setAttribute('aria-label', 'Вид урона');
          row.innerHTML = CHIPS.filter(function (v) { return opts[v]; }).map(function (v) {
            return '<button type="button" class="chip hp-dt" data-v="' + v + '" aria-pressed="false">' + esc(opts[v]) + '</button>';
          }).join('');
          form.parentNode.insertBefore(row, form);
          row.addEventListener('click', function (e) {
            var c = e.target.closest('.hp-dt'); if (!c) return;
            var v = c.getAttribute('aria-pressed') === 'true' ? '' : c.dataset.v;
            store('hero:dsrc', v); setDsrc(t, v);
          });
          sel.addEventListener('change', function () { store('hero:dsrc', sel.value); setDsrc(t, sel.value); });
          setDsrc(t, store('hero:dsrc') || '');
        }
      }
      // вкладки справа: по ситуации, выбор помнится, пока окно открыто
      var tabs = TABS.filter(function (x) { return t.querySelector(x[2]); });
      if (tabs.length > 1) {
        tabs.forEach(function (x) { t.querySelectorAll(x[2]).forEach(function (el) { el.dataset.heroTab = x[0]; }); });
        var bar = document.createElement('div'); bar.className = 'hero-tabs seg'; bar.setAttribute('role', 'tablist'); bar.setAttribute('aria-label', 'Разделы героя');
        bar.innerHTML = tabs.map(function (x) { return '<button type="button" role="tab" data-tab="' + x[0] + '" aria-selected="false">' + x[1] + '</button>'; }).join('');
        var first = t.querySelector('[data-hero-tab]');
        var anchor = first.closest('.trk-pools') && first.closest('.trk-pools').parentNode === t ? first.closest('.trk-pools') : first;
        t.insertBefore(bar, t.querySelector('.trk-quiet, .trk-status, .trk-pools') || anchor);
        bar.addEventListener('click', function (e) { var b = e.target.closest('[data-tab]'); if (b) pick(t, dlg, b.dataset.tab); });
        pick(t, dlg, dlg.dataset.heroTab && tabs.some(function (x) { return x[0] === dlg.dataset.heroTab; }) ? dlg.dataset.heroTab : tabs[0][0]);
      }
    }
    // шапка окна: хиты рядом с именем — на телефоне это и есть «полоса паспорта», когда список прокручен
    var head = dlg.querySelector('.md-head'), hp = dlg.querySelector('.trk-hp .hp-n'), max = dlg.querySelector('.trk-hp .hp-big .muted');
    if (head && hp && !hp.classList.contains('odo')) {     // пока число катится, в нём полоски цифр — шапку обновим, когда оно встанет
      var chip = head.querySelector('.md-hp');
      if (!chip) { chip = document.createElement('span'); chip.className = 'md-hp'; head.appendChild(chip); }
      var txt = hp.textContent.trim() + ' ' + (max ? max.textContent.replace(/\s+/g, ' ').trim() : '');
      if (chip.textContent !== txt) chip.textContent = txt;
    }
  }
  /* кольцо хитов: трекер после правки — новый элемент, поэтому прежние значения ставим на миг вручную,
     и кольцо перетекает к новым (переход — в party-layout.css), а число прокручивается счётчиком (FX.odometer) */
  var HP = {};
  function reduced() { return matchMedia('(prefers-reduced-motion: reduce)').matches || document.documentElement.classList.contains('fx-reduced'); }
  function num(v) { v = parseFloat(v); return isNaN(v) ? 0 : v; }
  function ringFlow(dlg, t) {
    var hp = t.querySelector('.trk-hp'), big = hp && hp.querySelector(':scope > .hp-big'), n = big && big.querySelector('.hp-n');
    if (!big || !n) return;
    var now = {p: num(hp.style.getPropertyValue('--p')), t: num(hp.style.getPropertyValue('--t')), n: parseInt(n.textContent, 10),
               col: getComputedStyle(big).getPropertyValue('--hp-col').trim()};
    var old = HP[dlg.id]; HP[dlg.id] = now;
    if (!old || !dlg.open || reduced()) return;
    if (old.p !== now.p || old.t !== now.t || old.col !== now.col) {
      big.style.setProperty('--hp-p', old.p); big.style.setProperty('--hp-t', old.t);
      if (old.col) big.style.setProperty('--hp-col', old.col);
      void big.offsetWidth;
      ['--hp-p', '--hp-t', '--hp-col'].forEach(function (k) { big.style.removeProperty(k); });
    }
    if (isNaN(old.n) || isNaN(now.n) || old.n === now.n) return;
    var d = now.n - old.n, cls = d < 0 ? 'hp-hit' : 'hp-heal';
    if (window.FX && FX.odometer) FX.odometer(big, old.n, now.n);
    big.classList.remove('hp-hit', 'hp-heal'); void big.offsetWidth; big.classList.add(cls);
    setTimeout(function () { big.classList.remove(cls); }, 900);
    var tag = document.createElement('span');
    tag.className = 'hp-delta ' + (d < 0 ? 'dmg' : 'heal'); tag.setAttribute('aria-hidden', 'true');
    tag.textContent = (d < 0 ? '−' : '+') + Math.abs(d);
    big.appendChild(tag);
    setTimeout(function () { tag.remove(); }, 1500);
  }
  function pick(t, dlg, key) {
    dlg.dataset.heroTab = key; t.dataset.heroTabOn = key;
    t.querySelectorAll('.hero-tabs [data-tab]').forEach(function (b) { b.setAttribute('aria-selected', b.dataset.tab === key ? 'true' : 'false'); b.setAttribute('aria-pressed', b.dataset.tab === key ? 'true' : 'false'); });
  }
  function bind(dlg) {
    if (dlg._heroObs) return;
    dlg._heroObs = new MutationObserver(function () { enhance(dlg); });
    dlg._heroObs.observe(dlg, {childList: true, subtree: true});
    enhance(dlg);
  }
  document.querySelectorAll('dialog.hero-dlg').forEach(bind);
  // живое обновление «Отряда» приносит окна героев заново — навешиваем и на новые
  document.addEventListener('live:refreshed', function () { document.querySelectorAll('dialog.hero-dlg').forEach(bind); });
})();
