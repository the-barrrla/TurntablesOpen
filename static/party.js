/* Вкладка «Отряд»: липкие вкладки по разделам страницы и компактный режим героя.
   Разделы помечены data-tab="Название" data-tab-icon="u-…" (и data-tab-badge — точка или число). */
(function () {
  'use strict';
  var nav = document.getElementById('party-tabs');
  if (!nav) return;
  var root = document.documentElement;
  var page = nav.closest('main');

  // высота шапки сайта — вкладки прилипают сразу под ней (на телефоне шапка уезжает вверх — тогда к самому верху)
  var topbar = document.querySelector('.topbar');
  function barH() { return topbar && getComputedStyle(topbar).position === 'sticky' ? topbar.offsetHeight : 0; }
  function measure() { root.style.setProperty('--topbar-h', barH() + 'px'); }
  measure();
  if (window.ResizeObserver && topbar) new ResizeObserver(measure).observe(topbar);
  window.addEventListener('resize', measure);

  function reduced() { return matchMedia('(prefers-reduced-motion: reduce)').matches || root.classList.contains('fx-reduced'); }
  function sections() { return Array.prototype.slice.call(document.querySelectorAll('[data-tab][id]')); }
  function build() {
    // После live-обновления разметка может прийти в версии, выбранной в другой вкладке браузера.
    page.classList.toggle('party-page', !!page.querySelector('.party-title'));
    var list = sections(), cur = nav.querySelector('.active');
    var curId = cur ? cur.getAttribute('href').slice(1) : null;
    nav.innerHTML = list.map(function (s) {
      var b = s.dataset.tabBadge;
      return '<a href="#' + s.id + '" class="ptab' + (s.id === curId ? ' active' : '') + (s.dataset.tabHot ? ' hot' : '') + '"' + (s.id === curId ? ' aria-current="location"' : '') + '>' +
        (s.dataset.tabIcon ? ic(s.dataset.tabIcon) : '') + '<span>' + s.dataset.tab + '</span>' +
        (b ? (b === '•' ? '<i class="ptab-badge dot" title="Есть новое"><span class="sr-only">есть новое</span></i>'
          : '<i class="ptab-badge" title="Количество: ' + b + '"><span class="sr-only">, количество: </span>' + b + '</i>') : '') + '</a>';
    }).join('');
    nav.hidden = list.length < 2;
    spy(); edges();
  }
  // край вкладок тает с той стороны, где не поместились ещё вкладки
  function edges() {
    var rest = nav.scrollWidth - nav.clientWidth;
    nav.classList.toggle('more-l', rest > 4 && nav.scrollLeft > 4);
    nav.classList.toggle('more-r', rest > 4 && nav.scrollLeft < rest - 4);
  }
  nav.addEventListener('scroll', edges, {passive: true});
  window.addEventListener('resize', edges);
  function offset() { return barH() + nav.offsetHeight + 12; }
  var picked = null, pickedUntil = 0, pickedY = 0;     // раздел, выбранный нажатием, — пока страница до него докручивается
  function spy() {
    var list = sections(), y = offset(), active = list[0];
    var bestTop = -Infinity, currentTab = nav.querySelector('.ptab.active');
    var currentId = currentTab && currentTab.getAttribute('href').slice(1);
    list.forEach(function (s) {
      var top = s.getBoundingClientRect().top;
      // Добыча и журнал могут стоять рядом: сохраняем выбранную вкладку при одинаковой высоте.
      if (top - y <= 4 && (top > bestTop + 4 || (Math.abs(top - bestTop) <= 4 && s.id === currentId))) {
        active = s; bestTop = top;
      }
    });
    if (window.innerHeight + window.scrollY >= document.documentElement.scrollHeight - 4 && list.length) active = list[list.length - 1];
    if (picked) {
      // держим выбор, пока плавная прокрутка не дойдёт до раздела (или не истечёт долгий предел)
      active = document.getElementById(picked) || active;
      if (Date.now() >= pickedUntil || Math.abs(window.scrollY - pickedY) <= 4) picked = null;
    }
    nav.querySelectorAll('.ptab').forEach(function (a) {
      var on = active && a.getAttribute('href') === '#' + active.id;
      a.classList.toggle('active', on);
      if (on) a.setAttribute('aria-current', 'location'); else a.removeAttribute('aria-current');
      if (on && nav.scrollWidth > nav.clientWidth) {
        var l = a.offsetLeft - nav.clientWidth / 2 + a.offsetWidth / 2;
        if (Math.abs(nav.scrollLeft - l) > 30) nav.scrollTo({left: l, behavior: reduced() ? 'auto' : 'smooth'});
      }
    });
  }
  var ticking = false;
  window.addEventListener('scroll', function () {
    if (!ticking) { ticking = true; requestAnimationFrame(function () { ticking = false; spy(); }); }
  }, {passive: true});
  // прокрутка к разделу; openDetails — раскрыть «свёрнутый» раздел (только по нажатию на вкладку)
  function go(id, openDetails) {
    var s = document.getElementById(id); if (!s) return;
    if (openDetails && s.tagName === 'DETAILS') s.open = true;
    var top = s.getBoundingClientRect().top + window.scrollY - offset() + 6;
    var max = document.documentElement.scrollHeight - window.innerHeight;   // у самого низа страницы дальше не уехать
    pickedY = Math.max(0, Math.min(top, max));
    picked = s.dataset.tabParent || (s.closest('[data-tab][id]') || s).id; pickedUntil = Date.now() + 8000;
    window.scrollTo({top: pickedY, behavior: reduced() ? 'auto' : 'smooth'});
    history.replaceState(null, '', '#' + s.id);
    spy();
  }
  nav.addEventListener('click', function (e) {
    var a = e.target.closest('a.ptab'); if (!a) return;
    e.preventDefault();
    go(a.getAttribute('href').slice(1), true);
  });

  // компактный режим героя: только то, что нужно в бою (запоминается на этом устройстве)
  function compactOn() { try { return localStorage.getItem('hero:compact') === '1'; } catch (e) { return false; } }
  function applyCompact() {
    var hero = document.getElementById('hero'), on = compactOn();
    if (hero) hero.classList.toggle('compact', on);
    document.querySelectorAll('[data-compact-set]').forEach(function (b) { b.setAttribute('aria-pressed', (b.dataset.compactSet === '1') === on ? 'true' : 'false'); });
    document.querySelectorAll('[data-compact]').forEach(function (b) {
      b.setAttribute('aria-pressed', on ? 'true' : 'false');
      b.innerHTML = on ? '⤢ Подробно' : '⤡ Компактно';
      b.title = on ? 'Показать всё: кости хитов, вдохновение, ресурсы целиком, проверки' : 'Оставить только нужное в бою: хиты, концентрация, состояния, ячейки и ресурсы';
    });
  }
  document.addEventListener('click', function (e) {
    var set = e.target.closest('[data-compact-set]');
    if (set) { try { localStorage.setItem('hero:compact', set.dataset.compactSet); } catch (er) { /* ничего */ } applyCompact(); return; }
    if (!e.target.closest('[data-compact]')) return;
    try { localStorage.setItem('hero:compact', compactOn() ? '0' : '1'); } catch (er) { /* ничего */ }
    applyCompact();
  });

  // у Мастера: «Сейчас показывается … осталось N с»
  setInterval(function () {
    document.querySelectorAll('.ho-live[data-ends]').forEach(function (b) {
      if (b.dataset.ends === '') return;
      var n = +b.dataset.ends - 1;
      b.dataset.ends = n;
      var l = b.querySelector('.ho-live-left'); if (l) l.textContent = Math.max(0, n);
      if (n <= 0) b.remove();
    });
  }, 1000);

  // «Разделить поровну»: что получит каждый — считает сервер (тот же расчёт, что при дележе)
  function splitPreview(f) {
    var out = f.querySelector('.split-preview'), qs = new URLSearchParams();
    f.querySelectorAll('input[name=chid]:checked').forEach(function (c) { qs.append('chid', c.value); });
    if (f.exchange.checked) qs.set('exchange', '1');
    out.innerHTML = '<span class="skel" style="width:70%"></span><span class="skel" style="width:45%"></span><span class="sr-only">Считаю…</span>';
    fetch(f.dataset.preview + '?' + qs, {credentials: 'same-origin'}).then(function (r) { return r.json(); }).then(function (j) {
      f.querySelector('button[value=split]').disabled = !j.ok;
      if (!j.ok) { out.textContent = j.text; return; }
      var same = j.rows.every(function (r) { return r.coins === j.rows[0].coins; });
      out.innerHTML = (same ? 'Каждому (' + j.rows.length + '): <b>' + esc(j.rows[0].coins) + '</b>'
        : 'Поровну по <b>' + esc(j.value) + '</b>, разными монетами:<br>' + j.rows.map(function (r) { return esc(r.name) + ' — <b>' + esc(r.coins) + '</b>'; }).join('<br>')) +
        (j.rest ? '<br>Останется в добыче: <b>' + esc(j.rest) + '</b>' : '<br>Поделится без остатка.');
    }).catch(function () { out.textContent = 'Не удалось посчитать. Проверьте связь.'; });
  }
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]; }); }
  document.addEventListener('change', function (e) { var f = e.target.closest('.split-form'); if (f) splitPreview(f); });
  document.addEventListener('click', function (e) {
    var b = e.target.closest('[data-dialog="loot-split"]');
    if (b) setTimeout(function () { var f = document.querySelector('.split-form'); if (f) splitPreview(f); }, 0);
  });

  // «В общую добычу»: несколько предметов за раз + деньги, с живым итогом
  var laSeq = 0;
  function laAdd(f, focus) {
    var tpl = f.querySelector('.la-tpl'), n = ++laSeq;
    var html = tpl.innerHTML.replace(/r___/g, 'r' + n + '_').replace(/value="__"/, 'value="' + n + '"');
    var box = document.createElement('div'); box.innerHTML = html;
    var row = box.firstElementChild;
    f.querySelector('.la-rows').appendChild(row);
    laRenumber(f);
    if (focus) row.querySelector('.la-name').focus();
    return row;
  }
  function laRenumber(f) {
    var rows = f.querySelectorAll('.la-row');
    rows.forEach(function (r, i) { r.querySelector('.la-num').textContent = i + 1; r.querySelector('.la-del').hidden = rows.length < 2; });
  }
  function laFmt(v) { return String(v).replace(/\B(?=(\d{3})+(?!\d))/g, ' '); }
  function laGp(v) { var g = Math.floor(v / 100), s = Math.floor(v % 100 / 10), c = v % 10, o = [];
    if (g) o.push(laFmt(g) + ' зм'); if (s) o.push(s + ' см'); if (c) o.push(c + ' мм'); return o.join(' ') || '0'; }
  function laSum(f) {
    var cat = new Set(laCat(f).map(function (o) { return o.n.toLowerCase(); }));
    var items = 0, pcs = 0, w = 0;
    f.querySelectorAll('.la-row').forEach(function (r) {
      var name = r.querySelector('.la-name').value.trim(), q = Math.max(1, +r.querySelector('[name$="_qty"]').value || 1);
      var inCat = !!name && cat.has(name.toLowerCase());
      r.classList.toggle('from-cat', inCat); r.querySelector('.la-cat').hidden = !inCat;
      if (!name) return;
      items++; pcs += q; w += (parseFloat((r.querySelector('[name$="_weight"]').value || '0').replace(',', '.')) || 0) * q;
    });
    var cp = 0;
    f.querySelectorAll('.la-coins input').forEach(function (i) { cp += Math.max(0, +i.value || 0) * +i.dataset.cp; });
    f.querySelector('.la-coins-sum').textContent = cp ? '= ' + laFmt(cp) + ' мм' + (cp >= 10 ? ' ≈ ' + laGp(cp) : '') : '';
    var parts = [];
    if (items) parts.push(items + ' ' + (items % 10 === 1 && items % 100 !== 11 ? 'предмет' : items % 10 >= 2 && items % 10 <= 4 && (items % 100 < 10 || items % 100 >= 20) ? 'предмета' : 'предметов') + (pcs > items ? ' (' + pcs + ' шт.)' : '') + (w ? ', ' + (Math.round(w * 10) / 10) + ' фнт.' : ''));
    if (cp) parts.push(laFmt(cp) + ' мм');
    f.querySelector('.la-summary').textContent = parts.join(' + ') || 'Пока пусто';
    f.querySelectorAll('button[value=add], button[value=gift]').forEach(function (b) { b.disabled = !parts.length; });
  }
  // режим окна: «В общую добычу» или «Выдать герою» (одному игроку, минуя сундук)
  function laMode(f, mode) {
    f.dataset.mode = mode;
    f.querySelectorAll('.la-only-add').forEach(function (el) { el.hidden = mode !== 'add'; });
    f.querySelectorAll('.la-only-gift').forEach(function (el) { el.hidden = mode !== 'gift'; });
    var s = f.querySelector('select[name=chid]'); if (s) s.disabled = mode !== 'gift';
  }
  document.addEventListener('click', function (e) {
    var b = e.target.closest('[data-dialog="loot-add"][data-loot-mode]'); if (!b) return;
    var f = document.querySelector('.loot-add-form'); if (f) laMode(f, b.dataset.lootMode);
  });
  function laReset(f) {
    f.querySelector('.la-rows').innerHTML = '';
    f.querySelectorAll('.la-coins input').forEach(function (i) { i.value = ''; });
    laAdd(f); laSum(f);
  }
  document.querySelectorAll('.loot-add-form').forEach(laReset);
  document.addEventListener('input', function (e) {
    var f = e.target.closest('.loot-add-form'); if (!f) return;
    if (e.target.classList.contains('la-notes')) { e.target.style.height = 'auto'; e.target.style.height = e.target.scrollHeight + 'px'; }
    // дописали название в последней строке — сразу появляется пустая следующая
    var rows = f.querySelectorAll('.la-row'), last = rows[rows.length - 1];
    if (e.target.classList.contains('la-name') && e.target.closest('.la-row') === last && e.target.value.trim() && rows.length < 40) laAdd(f);
    laSum(f);
  });
  document.addEventListener('click', function (e) {
    var f = e.target.closest('.loot-add-form'); if (!f) return;
    if (e.target.closest('.la-more')) { var rows = f.querySelectorAll('.la-row'), last = rows[rows.length - 1];
      if (last && !last.querySelector('.la-name').value.trim()) last.querySelector('.la-name').focus(); else laAdd(f, true); laSum(f); }
    var d = e.target.closest('.la-del');
    if (d) { d.closest('.la-row').remove(); laRenumber(f); laSum(f); }
  });
  document.addEventListener('keydown', function (e) {   // Enter в названии — к следующей строке, а не отправка
    if (e.key !== 'Enter' || !e.target.classList.contains('la-name')) return;
    var f = e.target.closest('.loot-add-form'), row = e.target.closest('.la-row'), next = row.nextElementSibling;
    e.preventDefault();
    (next || laAdd(f)).querySelector('.la-name').focus(); laSum(f);
  });
  // окошко подсказок из справочника под полем названия (вместо системного списка браузера)
  function laCat(f) {
    if (!f._cat) { var el = f.querySelector('.la-cat-data'); try { f._cat = el ? JSON.parse(el.textContent) : []; } catch (e) { f._cat = []; } }
    if (!f._magic && window.magicNames && f.closest('dialog[open]')) {     // магические предметы справочника — при открытии окна
      f._magic = true;
      window.magicNames().then(function (all) {
        var have = {}; f._cat.forEach(function (o) { have[o.n] = 1; });
        all.forEach(function (x) { if (!have[x.n]) f._cat.push({n: x.n, g: 'm', i: x.m, w: 0}); });
        laSum(f); if (laInput && document.activeElement === laInput) laOpen(laInput);
      });
    }
    return f._cat;
  }
  var LA_GROUPS = {w: ['Оружие', 'u-combat'], a: ['Доспехи и щиты', 'u-shield'], g: ['Снаряжение', 'u-backpack'], e: ['Огнестрел и взрывчатка', 'u-combat'], m: ['Магические предметы', 'u-magic']};
  var laPop = null, laInput = null, laIdx = -1;
  function laClose() { if (laPop) { laPop.remove(); laPop = null; } laInput = null; laIdx = -1; }
  function laHi(s, q) {
    var i = s.toLowerCase().indexOf(q);
    return i < 0 ? esc(s) : esc(s.slice(0, i)) + '<mark>' + esc(s.slice(i, i + q.length)) + '</mark>' + esc(s.slice(i + q.length));
  }
  function laOpen(inp) {
    var f = inp.closest('.loot-add-form'), q = inp.value.trim().toLowerCase();
    var all = laCat(f), hits = all.filter(function (o) { return q ? o.n.toLowerCase().indexOf(q) >= 0 : o.g !== 'e'; });
    hits.sort(function (a, b) { return (a.n.toLowerCase().indexOf(q) !== 0) - (b.n.toLowerCase().indexOf(q) !== 0); });
    if (q && hits.length === 1 && hits[0].n.toLowerCase() === q) hits = [];
    if (!hits.length) { laClose(); return; }
    if (!laPop) { laPop = document.createElement('div'); laPop.className = 'la-pop'; laPop.setAttribute('role', 'listbox');
      laPop.setAttribute('popover', 'manual');     // верхний слой — поверх открытого окна
      inp.closest('dialog').appendChild(laPop);
      if (laPop.showPopover) laPop.showPopover(); }
    laInput = inp; laIdx = -1;
    var html = '', g = null, k = 0;
    ['w', 'a', 'g', 'e', 'm'].forEach(function (grp) {
      var part = hits.filter(function (o) { return o.g === grp; }).slice(0, 40);
      if (!part.length) return;
      html += '<div class="la-pop-h">' + LA_GROUPS[grp][0] + '</div>';
      part.forEach(function (o) {
        html += '<div class="la-pop-i" role="option" data-k="' + (k++) + '" data-n="' + esc(o.n) + '"><span class="la-pop-dot g-' + grp + '"></span><span class="la-pop-n">' + laHi(o.n, q) + '</span>' +
          '<span class="la-pop-m">' + esc(o.i || '') + (o.w ? (o.i ? ', ' : '') + String(o.w).replace('.', ',') + ' фнт.' : '') + '</span></div>';
      });
    });
    laPop.innerHTML = html;
    laPlace();
  }
  function laPlace() {
    if (!laPop || !laInput) return;
    var r = laInput.getBoundingClientRect();
    var below = window.innerHeight - r.bottom, up = below < 220 && r.top > below;
    laPop.style.left = r.left + 'px';
    laPop.style.width = Math.max(r.width, Math.min(360, window.innerWidth - r.left - 20)) + 'px';      // поле на телефоне узкое: подсказка шире, иначе названия рвутся по слогам
    laPop.style.maxHeight = Math.max(140, Math.min(320, (up ? r.top : below) - 16)) + 'px';
    if (up) { laPop.style.top = 'auto'; laPop.style.bottom = (window.innerHeight - r.top + 4) + 'px'; }
    else { laPop.style.bottom = 'auto'; laPop.style.top = (r.bottom + 4) + 'px'; }
  }
  function laPick(n) {
    var inp = laInput; if (!inp) return;
    inp.value = n; laClose();
    inp.dispatchEvent(new Event('input', {bubbles: true}));
    laClose();
    var q = inp.closest('.la-row').querySelector('[name$="_qty"]'); if (q) { q.focus(); q.select(); }
  }
  function laMove(d) {
    var items = laPop.querySelectorAll('.la-pop-i'); if (!items.length) return;
    laIdx = (laIdx + d + items.length) % items.length;
    items.forEach(function (x, i) { x.classList.toggle('on', i === laIdx); });
    items[laIdx].scrollIntoView({block: 'nearest'});
  }
  // окно ещё «вырастает» из кнопки — подсказки ждут конца анимации, иначе всплывают раньше самого окна
  function laOpenSoon(inp) { setTimeout(function () { laOpenNow(inp); }, 0); }   // анимация стартует после фокуса
  function laOpenNow(inp) {
    if (document.activeElement !== inp) return;
    var d = inp.closest('dialog'), run = d && d.getAnimations ? d.getAnimations().filter(function (a) { return a.playState === 'running'; }) : [];
    if (!run.length) { laOpen(inp); return; }
    Promise.all(run.map(function (a) { return a.finished.catch(function () {}); })).then(function () {
      if (document.activeElement === inp && d.open) laOpen(inp);
    });
  }
  // только поле названия в форме добычи: у окна «+ Предмет» (инвентарь героя) то же поле .la-name, но свои подсказки
  function laField(el) { return el.classList && el.classList.contains('la-name') && el.closest('.loot-add-form'); }
  document.addEventListener('focusin', function (e) { if (laField(e.target)) laOpenSoon(e.target); else if (laPop && !e.target.closest('.la-pop')) laClose(); });
  document.addEventListener('input', function (e) { if (laField(e.target) && document.activeElement === e.target) laOpen(e.target); });
  document.addEventListener('mousedown', function (e) {
    var it = e.target.closest('.la-pop-i');
    if (it) { e.preventDefault(); laPick(it.dataset.n); return; }
    if (laPop && !e.target.closest('.la-pop') && e.target !== laInput) laClose();
  });
  document.addEventListener('keydown', function (e) {
    if (!laPop || e.target !== laInput) return;
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { e.preventDefault(); laMove(e.key === 'ArrowDown' ? 1 : -1); }
    else if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); laClose(); }
    else if (e.key === 'Enter' && laIdx >= 0) { e.preventDefault(); e.stopImmediatePropagation(); laPick(laPop.querySelectorAll('.la-pop-i')[laIdx].dataset.n); }
  }, true);
  document.addEventListener('scroll', function (e) { if (laPop && !(e.target.closest && e.target.closest('.la-pop'))) laPlace(); }, true);
  window.addEventListener('resize', laPlace);
  document.addEventListener('close', function (e) { if (e.target.id === 'loot-add') laClose(); }, true);

  // курс монет: открыт только один попап
  document.addEventListener('toggle', function (e) {
    if (e.target.classList && e.target.classList.contains('coin-d') && e.target.open)
      document.querySelectorAll('.coin-d[open]').forEach(function (d) { if (d !== e.target) d.open = false; });
  }, true);
  document.addEventListener('click', function (e) { if (!e.target.closest('.coin-d')) document.querySelectorAll('.coin-d[open]').forEach(function (d) { d.open = false; }); });

  // «Игроки сами вносят данные»: переключается без перезагрузки; при ошибке переключатель возвращается обратно
  // то же для «Игроки видят лог»
  document.addEventListener('change', function (e) {
    var cb = e.target, f = cb.closest && cb.closest('form[data-players-act], form[data-log-public]'); if (!f || cb.type !== 'checkbox') return;
    var want = cb.checked; cb.disabled = true;
    fetch(f.action, {method: 'POST', body: new FormData(f), credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}})
      .then(function (r) { if (!r.ok) throw r.status; return r.json(); })
      .then(function (j) {
        if (f.hasAttribute('data-log-public')) {
          cb.checked = j.log_public;
          var lab = cb.closest('label');
          if (lab && lab.dataset.tip) lab.dataset.tip = (j.log_public ? 'Игроки видят лог' : 'Лог видите только вы') + '|кроме строк «только Мастеру»';
        } else cb.checked = j.players_act;
      })
      .catch(function () { cb.checked = !want; if (window.Toast) Toast.error('Не удалось переключить. Обновите страницу.'); })
      .then(function () { cb.disabled = false; });
  });
  // заметка в лог: «Всем / Только мне»
  document.addEventListener('click', function (e) {
    var b = e.target.closest && e.target.closest('[data-note-who]'); if (!b) return;
    var f = b.closest('form'); if (!f || !f.elements.gm_only) return;
    noteWho(f, b.dataset.noteWho); noteKeep(f);
  });
  function noteWho(f, v) {
    f.elements.gm_only.value = v;
    f.querySelectorAll('[data-note-who]').forEach(function (x) { x.setAttribute('aria-pressed', x.dataset.noteWho === v ? 'true' : 'false'); });
  }
  // Начатая заметка живёт до отправки: её не стирают ни живое обновление, ни загрузка страницы после другой кнопки. Текст хранится
  // вместе с «Всем / Только мне», иначе личная заметка вернулась бы как общая. Помнит эта вкладка браузера
  var NOTE = 'note:' + location.pathname, note = null;
  try { note = JSON.parse(sessionStorage.getItem(NOTE)); } catch (er) { /* с пустой */ }
  function notePut(v) {
    note = v;
    try { if (v) sessionStorage.setItem(NOTE, JSON.stringify(v)); else sessionStorage.removeItem(NOTE); } catch (er) { /* до закрытия страницы помнит note */ }
  }
  function noteKeep(f) { var t = f.elements.text.value, w = f.elements.gm_only.value; notePut(t || w ? {text: t, who: w} : null); }
  function noteBack() {
    var f = note && document.querySelector('.note-form'); if (!f) return;
    if (!f.elements.text.value) f.elements.text.value = note.text;
    noteWho(f, note.who);
  }
  document.addEventListener('input', function (e) { if (e.target.name === 'text' && e.target.closest('.note-form')) noteKeep(e.target.form); });
  document.addEventListener('submit', function (e) { if (e.target.matches('.note-form')) notePut(null); });
  document.addEventListener('live:refreshed', noteBack);
  noteBack();
  // Журнал: «… закрепил «…» — Закрепить и мне». Скрытое крестиком больше не показывается на этом устройстве.
  function nudgeKey(n) { return 'jnudge:' + n.dataset.nudgeKey; }
  function hideNudges() {
    document.querySelectorAll('.j-nudge[data-nudge-key]').forEach(function (n) { try { if (localStorage.getItem(nudgeKey(n))) n.remove(); } catch (er) { /* ничего */ } });
  }
  document.addEventListener('click', function (e) {
    var x = e.target.closest && e.target.closest('[data-nudge-x]'); if (!x) return;
    var n = x.closest('.j-nudge'); try { localStorage.setItem(nudgeKey(n), '1'); } catch (er) { /* ничего */ }
    n.remove();
  });
  // Журнал: «Закрепить у себя / Открепить» и «Закрепить и мне» — без перезагрузки страницы
  document.addEventListener('submit', function (e) {
    var f = e.target;
    if (!f.closest || !f.closest('#journal') || !(f.classList.contains('j-pin-form') || f.closest('.j-nudge'))) return;
    if (!window.fetch || !window.liveRefreshNow) return;
    e.preventDefault();
    var fd = new FormData(f), b = e.submitter || f.querySelector('button[name=action]');
    if (b && b.name) fd.set(b.name, b.value);
    f.querySelectorAll('button').forEach(function (x) { x.disabled = true; });
    fetch(f.action, {method: 'POST', body: fd, credentials: 'same-origin'})
      .then(function (r) { if (!r.ok) throw r; window.liveRefreshNow(); })
      .catch(function () {
        if (b && b.name) { var h = document.createElement('input'); h.type = 'hidden'; h.name = b.name; h.value = b.value; f.appendChild(h); }
        f.submit();
      });
  });
  // [data-keep] — вписанное, но ещё не отправленное (урон рядом с «Применить») живое обновление страницы не стирает
  var kept = {};
  document.addEventListener('input', function (e) { if (e.target.dataset && e.target.dataset.keep) kept[e.target.dataset.keep] = e.target.value; });
  document.addEventListener('live:refreshed', function () {
    document.querySelectorAll('[data-keep]').forEach(function (x) { if (!x.value && kept[x.dataset.keep]) x.value = kept[x.dataset.keep]; });
  });
  document.addEventListener('live:refreshed', hideNudges);
  hideNudges();
  // «Вывести» на сцене: раскрывает «Все НПС кампании», где НПС переключают на «в сцене»
  document.addEventListener('click', function (e) {
    if (!(e.target.closest && e.target.closest('[data-scene-add]'))) return;
    var d = document.querySelector('#scene .all-npcs'); if (!d) return;
    d.open = true; d.scrollIntoView({behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth', block: 'center'});
  });

  document.addEventListener('live:refreshed', function () { build(); applyCompact(); document.querySelectorAll('.loot-add-form').forEach(function (f) { if (!f.querySelector('.la-row')) laReset(f); }); });
  build();
  applyCompact();
  // ссылка с #раздел — с учётом липкой шапки
  // (при открытии по ссылке свёрнутый раздел не раскрывается — он остаётся закрытым, пока его не откроют вручную)
  // Ссылка на конкретный переключатель (плитки настроек в «Кампании»): он по центру экрана и подсвечен.
  // Браузер сам прыгает к якорю при загрузке (и повторяет это, пока страница дорисовывается) — поэтому ждём конца загрузки,
  // докручиваем сами, а подсветку включаем, когда прокрутка встала, и держим несколько секунд (даже если живое обновление перерисует блок).
  var flashId = null, flashUntil = 0;
  function showFlash() {
    var el = flashId && document.getElementById(flashId); if (!el) return;
    if (Date.now() < flashUntil) el.classList.add('hash-flash');
  }
  function flashScroll(el) {
    var r = el.getBoundingClientRect(), max = document.documentElement.scrollHeight - window.innerHeight;
    var top = r.top + window.scrollY - (window.innerHeight - r.height) / 2 + (barH() + nav.offsetHeight) / 2;
    window.scrollTo({top: Math.max(0, Math.min(top, max)), behavior: reduced() ? 'auto' : 'smooth'});
  }
  function flash(el) {
    flashId = el.id; flashScroll(el);
    var last = -1, still = 0, tries = 0;
    (function wait() {
      var cur = document.getElementById(flashId); if (!cur) return;
      var y = Math.round(window.scrollY);
      still = y === last ? still + 1 : 0; last = y;
      if (++tries < 25 && still < 3) { setTimeout(wait, 100); return; }
      var r = cur.getBoundingClientRect(), lo = barH() + nav.offsetHeight;
      if (r.top < lo + 4 || r.bottom > window.innerHeight - 4) { flashScroll(cur); }   // браузер успел сдвинуть — ставим на место
      flashUntil = Date.now() + 6000; showFlash();
      setTimeout(function () { var c = document.getElementById(flashId); if (c) c.classList.remove('hash-flash'); }, 6100);
    })();
  }
  document.addEventListener('live:refreshed', showFlash);
  if (location.hash && document.getElementById(location.hash.slice(1))) {
    var hashEl = document.getElementById(location.hash.slice(1));
    var start = function () { setTimeout(function () { if (hashEl.matches('[data-flash]')) flash(hashEl); else go(hashEl.id, false); }, 120); };
    if (document.readyState === 'complete') start(); else window.addEventListener('load', start);
  }
})();
