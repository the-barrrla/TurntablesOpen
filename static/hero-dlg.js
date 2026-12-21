/* Окно героя из «Членов отряда».
   Поверх обычного трекера (_tracker.html): быстрые −10…+10 одним рядом (кнопки с data-op/data-n — их отправляет общий обработчик live.js),
   кнопка-список «Вид урона» со значком выбранного вида (без памяти: после удара снова пусто),
   вкладки «Бой · Магия · Силы · Заметки», хиты в шапке окна на телефоне.
   Трекер после каждой правки приходит с сервера заново — поэтому всё навешивается снова (MutationObserver). */
(function () {
  'use strict';
  // значок на кнопке «Вид урона» — по выбранному виду; окружение (падение, ловушки, лава…) — значок местности
  var DICON = {slash: 'u-combat', pierce: 'u-combat', bludg: 'u-combat', fire: 'u-flame', cold: 'u-frozen', lightning: 'u-action',
               thunder: 'u-sound', acid: 'u-potion', poison: 'u-potion', necrotic: 'u-skull', radiant: 'u-sun', force: 'u-magic',
               psychic: 'u-concentration'};
  var TABS = [['fight', 'Бой', '.trk-status, .trk-quiet, .rest-hint, .rest-row'], ['magic', 'Магия', '.trk-slots'],
              ['powers', 'Силы', '.trk-res'], ['notes', 'Заметки', '.trk-notes']];
  // выбранный вид урона: его же получают быстрые «−», кнопка списка — значок вида и подсветку.
  // Пишем в DOM только при изменении: вызывается на каждую перемену в окне (MutationObserver)
  function setDsrc(t, v) {
    t.querySelectorAll('.hp-q.dmg').forEach(function (b) { if (v) { if (b.dataset.dsrc !== v) b.dataset.dsrc = v; } else if (b.dataset.dsrc) delete b.dataset.dsrc; });
    var box = t.querySelector('.trk-hp-form .ps'), btn = box && box.querySelector('.ps-btn');
    if (!btn) return;                    // свой список ещё не собран (selects.js) — значок поставим при следующем вызове
    if (box.classList.contains('is-set') !== !!v) box.classList.toggle('is-set', !!v);
    if (box.style.minWidth) box.style.minWidth = '';      // ширину кнопки задаёт раскладка строки, а не замер при сборке
    var name = v ? (DICON[v] || 'u-terrain') : 'u-combat', ic = btn.querySelector('.ps-ic');
    if (!window.ic || (ic && ic.dataset.ic === name)) return;
    if (!ic) { ic = document.createElement('span'); ic.className = 'ps-ic'; btn.insertBefore(ic, btn.firstChild); }
    ic.dataset.ic = name; ic.innerHTML = window.ic(name);
  }

  function enhance(dlg) {
    var t = dlg.querySelector('.tracker');
    if (t && t !== dlg._trk) { dlg._trk = t; ringFlow(dlg, t); }
    if (t && !t.dataset.heroOn) {
      t.dataset.heroOn = '1';
      var form = t.querySelector('.trk-hp-form');
      if (form) {
        // быстрые −10…+10 одним рядом: две сцепленные группы — урон и лечение. Кнопки трекера с data-op и data-n
        // отправляет общий обработчик (как отметки и счётчики); число — та же запись, что «− Урон» / «+ Лечение»
        var q = document.createElement('div'); q.className = 'hp-quick';
        var noHeal = !!form.querySelector('.btn-heal[disabled]');      // погибшего не лечат — и быстрые «+» выключены
        q.innerHTML = [[true, [10, 5, 1]], [false, [1, 5, 10]]].map(function (g) {
          var dmg = g[0];
          return '<div class="hp-qg ' + (dmg ? 'dmg' : 'heal') + '" role="group" aria-label="' + (dmg ? 'Быстрый урон' : 'Быстрое лечение') + '">' + g[1].map(function (n) {
            return '<button type="button" class="hp-q ' + (dmg ? 'dmg' : 'heal') + '" data-op="' + (dmg ? 'damage' : 'heal') + '" data-n="' + n + '" aria-label="' + (dmg ? 'Урон ' : 'Лечение ') + n + '"' + (!dmg && noHeal ? ' disabled' : '') + '>' + (dmg ? '−' : '+') + n + '</button>';
          }).join('') + '</div>';
        }).join('');
        form.parentNode.insertBefore(q, form.nextSibling);
        // вид урона — один список (нужен только для анимации на карточках); выбор не запоминается — новый трекер после удара снова без вида
        var sel = form.querySelector('.trk-dsrc');
        if (sel) {
          if (window.prettySelects) window.prettySelects.scan(form);
          sel.addEventListener('change', function () { setDsrc(t, sel.value); });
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
    var ds = t && t.querySelector('.trk-hp-form .trk-dsrc');
    if (ds) setDsrc(t, ds.value);          // значок и подсветка кнопки вида урона (и когда selects.js собрал список позже нас)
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
