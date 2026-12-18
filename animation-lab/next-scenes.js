/* Новые сцены — предложение (витрина animation-lab/next.html). Тот же формат, что у сцен в static/fx.js:
   FX.SCENES[имя] = {dur, sound, build(d) → {cls, html}}. На сайт пока не подключены: при переносе хватит
   переименовать 'next-…' в имя события и перенести стили из next-scenes.css.
     next-combat        — «Скрещённые клинки»: клинки сшибаются, «Бой!» ждёт инициативу, потом раздаётся порядок ходов
     next-initiative    — «Порядок ходов»: карточки участников раздаются по порядку, первый загорается
     next-combat-end    — «Клинок в ножны» и плашки итогов боя
     next-death         — «Свеча и камень»: свеча гаснет, имя высекается на камне
     next-resurrect     — нынешнее воскрешение сайта, только легче (меньше слоёв во весь экран, искры без свечения)
     next-short-rest    — «Привал»: тот же лагерь, что у долгого отдыха, вечер, часы отсчитывают час
     next-rest          — привал ждёт всех: игрок тратит кости хитов здесь же, закончили все — итог на том же экране
     next-rest-done     — итог привала: потраченные кости хитов и рост хитов у каждого героя
     next-loot-one      — один предмет добычи: сундук с картами и фанфара старой сцены
     next-level         — новый уровень: знамя, старое число сменяется новым
     next-quest         — задание выполнено: страница журнала, галочка, сургучная печать
     FX.cardNext(el, имя, данные) — новые эффекты на карточке героя; FX.edgeNext(вид, текст) — кромка экрана
     next-handout       — раздаточный материал: конверт с сургучной печатью или набросок на булавке
     next-travel        — путь отряда по карте: фишка идёт по дороге, дни сменяются
   FX.island(…)         — мини-карточка «с моим героем что-то случилось» в верхнем «острове» уведомлений */
(function () {
  'use strict';
  var FX = window.FX;
  if (!FX || !FX.SCENES || !FX.h) return;
  var H = FX.h, esc = H.esc, rnd = H.rnd, px = H.px, times = H.times;

  function embers(n, o) {
    o = o || {};
    return times(n, function () {
      return '<i class="fx-p fx-ember" style="left:' + (o.x == null ? rnd(8, 92) : o.x + rnd(-(o.spread || 0), o.spread || 0)).toFixed(1) + '%;top:' +
        (o.y == null ? rnd(55, 98) : o.y + rnd(-(o.ys || 0), o.ys || 0)).toFixed(1) + '%;--dx:' + px(rnd(-50, 50)) + ';--dy:' + px(-rnd((o.up || 220) * .55, o.up || 220)) +
        ';--s:' + px(rnd(2, o.size || 4.5)) + ';--d:' + rnd(o.from || 0, o.delay || 1.6).toFixed(2) + 's;--dur:' + rnd(1.5, 2.6).toFixed(2) + 's' + (o.c ? ';--fx-c:' + o.c : '') + '"></i>';
    });
  }
  function motes(n, o) {
    o = o || {};
    return times(n, function () {
      return '<i class="fx-p fx-mote" style="left:' + rnd(5, 95).toFixed(1) + '%;top:' + rnd(20, 95).toFixed(1) + '%;--s:' + px(rnd(2, 4.5)) + ';--d:' + rnd(o.from || 0, o.delay || 2).toFixed(2) +
        's;--dur:' + rnd(3, 5).toFixed(2) + 's;--dx:' + px(rnd(-40, 40)) + ';--fx-c:' + (o.c || 'var(--accent2)') + '"></i>';
    });
  }
  // меч остриём вверх, 80×400: клинок в две грани, дол, гарда, рукоять с оплёткой, навершие
  function sword(cls) {
    return '<svg class="nx-sword ' + (cls || '') + '" viewBox="0 0 80 400" aria-hidden="true">' +
      '<polygon class="b1" points="40,3 28,46 28,300 40,300"/><polygon class="b2" points="40,3 52,46 52,300 40,300"/>' +
      '<line class="fl" x1="40" y1="58" x2="40" y2="284"/><line class="gl" x1="33" y1="294" x2="33" y2="30"/>' +
      '<path class="gd" d="M4 300q0-6 7-6h58q7 0 7 6v4q0 7-8 7H12q-8 0-8-7z"/><rect class="gd2" x="32" y="290" width="16" height="24" rx="3"/>' +
      '<rect class="gr" x="33" y="313" width="14" height="54" rx="3"/>' +
      '<path class="wr" d="M33 324l14-7M33 336l14-7M33 348l14-7M33 360l14-7"/>' +
      '<circle class="pm" cx="40" cy="379" r="13"/><circle class="pm2" cx="40" cy="379" r="5"/></svg>';
  }
  FX.nextArt = {sword: sword, embers: embers, motes: motes};

  /* ---------- начало боя: клинки сшибаются, «Бой!» ждёт инициативу, затем — порядок ходов ----------
     Сцена не закрывается сама: висит, пока все не впишут инициативу, потом показывает порядок и уходит.
       FX.scene('next-combat', {me: {name, bonus}, wait: [{name, kind}]})
       FX.combatReady(name, total) — участник вписал инициативу (сайт узнаёт это из опроса; у врагов total не передаётся)
       FX.combatOrder(order)       — вписали все: «Бой!» сменяется порядком ходов
     demo: true — витрина сама «вписывает» остальных и показывает порядок из order. */
  function driftIcons() {         // те же значки, что летают на фоне в нынешней сцене начала боя
    var cur = FX.SCENES['combat-start']; if (!cur) return '';
    var t = document.createElement('div'); t.innerHTML = cur.build({}).html;
    return [].slice.call(t.querySelectorAll('.cb-ic'), 0, 12).map(function (e) {
      return '<span class="nxc-ic" style="left:' + e.style.left + ';top:' + e.style.top + ';--s:' + e.style.getPropertyValue('--s') + ';--r:' + e.style.getPropertyValue('--r') +
        ';--d:' + rnd(0, 3.4).toFixed(2) + 's;--rd:' + rnd(3.4, 5.4).toFixed(2) + 's">' + e.innerHTML + '</span>';
    }).join('');
  }
  function sgn(n) { n = +n || 0; return (n < 0 ? '−' : '+') + Math.abs(n); }
  function sparks() {
    return times(18, function (i) {
      return '<i class="nxc-spark" style="--r:' + (i * 20 + rnd(-6, 6)).toFixed(0) + 'deg;--k:' + rnd(.22, .62).toFixed(2) + ';--d:' + rnd(0, .08).toFixed(2) + 's;--w:' + rnd(2, 3.6).toFixed(1) + 'px"></i>';
    });
  }
  function clash() {
    return '<div class="nxc-stage"><div class="nxc-sw l"><div>' + sword() + '</div></div><div class="nxc-sw r"><div>' + sword() + '</div></div>' +
      '<i class="nxc-flash"></i><i class="nxc-ring"></i><i class="nxc-ring b"></i><div class="nxc-sparks">' + sparks() + '</div></div>';
  }
  // «Бой!» как в нынешней «киношной» сцене, только легче: без размытия страницы под ней и без частиц на canvas,
  // линий и рун вдвое меньше, лучи не крутятся без конца, искры удара — лёгкие CSS
  function cine(title, sub) {
    var cur = FX.SCENES_NEXT && FX.SCENES_NEXT['combat-start']; if (!cur) return null;
    var t = document.createElement('div'); t.innerHTML = cur.build({title: title, sub: sub}).html;
    var q = function (s) { return [].slice.call(t.querySelectorAll(s)); };
    q('.fxn-cv, .fxn-clock, .cbx-bar').forEach(function (e) { e.remove(); });
    q('.cbx-line').forEach(function (e, i) { if (i % 2) e.remove(); });
    q('.cbx-rune').forEach(function (e, i) { if (i >= 6) e.remove(); });
    var cam = t.querySelector('.cbx-cam'), art = cam && cam.querySelector('.cbx-art'); if (!art) return null;
    art.insertAdjacentHTML('beforeend', '<div class="nxc-sparks">' + sparks() + '</div>');
    var head = (cam.querySelector('.cbx-stage, .nxc-head') || cam).innerHTML; cam.remove();
    return {back: t.innerHTML, head: head};
  }
  FX.SCENES['next-combat'] = {hold: true, sound: 'combat', build: function (d) {
    var me = d.me, chips = (d.wait || []).map(function (p, i) {
      var kind = p.kind === 'enemy' ? 'enemy' : p.kind === 'npc' ? 'npc' : 'hero';
      var mine = (d.gm || []).some(function (g) { return g.name === p.name; }) ? ' gmrow' : '';
      return '<span class="nxc-chip ' + kind + mine + '" data-name="' + esc(p.name) + '" style="--i:' + i + '"><i class="nxc-av">' + esc(String(p.name || '?').charAt(0)) + '</i><b>' + esc(p.name) + '</b><em></em></span>';
    }).join('');
    var form = me ? '<form class="nxc-form" novalidate><label for="nxc-d20"><b>' + esc(me.name) + '</b>: что выпало на к20?</label>' +
      '<div class="nxc-entry"><input id="nxc-d20" name="d20" type="number" min="1" max="20" step="1" inputmode="numeric" autocomplete="off">' +
      '<span class="nxc-bonus">' + sgn(me.bonus) + '</span><span class="nxc-total" aria-live="polite"></span><button type="submit" class="nxc-go">Записать</button></div>' +
      '<p class="nxc-err" role="alert"></p></form>' : '';
    var KIND = {enemy: 'враг', npc: 'НПС'};
    var gm = d.gm ? '<form class="nxc-form nxc-gm" novalidate><p class="nxc-gm-head">Впишите итог: к20 + бонус. Игроки, которые вписывают сами, сюда не попадают.</p><div class="nxc-gm-rows">' +
      d.gm.map(function (r) {
        var k = r.kind === 'enemy' ? 'enemy' : r.kind === 'npc' ? 'npc' : 'hero';
        return '<label class="nxc-gm-row ' + k + '" data-name="' + esc(r.name) + '"><i class="nxc-av">' + esc(String(r.name || '?').charAt(0)) + '</i><span><b>' + esc(r.name) + '</b><small>' +
          (KIND[r.kind] || 'персонаж') + (r.bonus != null ? ' · к20 ' + sgn(r.bonus) : '') + '</small></span>' +
          '<input type="text" inputmode="numeric" autocomplete="off" aria-label="Инициатива: ' + esc(r.name) + '"></label>';
      }).join('') + '</div><div class="nxc-gm-btns"><button type="submit" class="nxc-go">Записать</button></div><p class="nxc-err" role="alert"></p></form>' : '';
    var sub = d.sub || (me ? 'Бросайте инициативу' : d.gm ? 'Впишите инициативу врагов и НПС' : 'Ждём, пока все бросят инициативу');
    var wait = '<div class="nxc-wait">' + form + gm + '<div class="nxc-chips">' + chips + '</div><div class="nxc-count" role="status"></div>' +
      '<button type="button" class="nxc-hide">' + (me || d.gm ? 'Скрыть — впишу позже' : 'Скрыть') + '</button></div>';
    var emb = '<div class="nxc-embers">' + embers(10, {up: 300, from: .9, delay: 2.4, c: '#ff9a3a'}) + '</div>';
    var c = cine(d.title || 'Бой!', sub);
    if (c) return {cls: 'fxs-nx-combat cbx cb-start nxc-cine', html: c.back + emb +
      '<div class="fxs-center nxc-col"><div class="nxc-head cbx-cam">' + c.head + '</div>' + wait + '</div>'};
    return {cls: 'fxs-nx-combat', html: '<div class="nxc-vig"></div><div class="nxc-drift">' + driftIcons() + '</div>' + emb +
      '<div class="fxs-center nxc-col"><div class="nxc-head">' + clash() + '<div class="fxs-title nxc-title">' + esc(d.title || 'Бой!') + '</div>' +
      '<div class="fxs-sub">' + esc(sub) + '</div></div>' + wait + '</div>'};
  }, bind: function (el, end, d) {
    var count = el.querySelector('.nxc-count'), form = el.querySelector('.nxc-form:not(.nxc-gm)'), over = false, mine = null, entered = {};
    function chips() { return [].slice.call(el.querySelectorAll('.nxc-chip')); }
    function say() {
      var all = chips(), n = all.filter(function (c) { return c.classList.contains('done'); }).length;
      count.innerHTML = !all.length ? '' : n < all.length ? 'Инициативу вписали: <b>' + n + '</b> из ' + all.length : 'Все готовы';
      return all.length > 0 && n === all.length;
    }
    function order(list) {
      if (over || !FX.SCENES['next-initiative']) return;
      over = true;
      el.classList.add('go');
      setTimeout(function () {
        var box = document.createElement('div');
        box.className = 'nxc-ord fxs-nx-order';
        box.innerHTML = FX.SCENES['next-initiative'].build({order: list}).html;
        el.appendChild(box);
        if (FX.speed !== 1) box.getAnimations({subtree: true}).forEach(function (a) { a.playbackRate = FX.speed; });
        H.sound('turn');
        el.addEventListener('click', end);
        setTimeout(end, H.reduced() ? 4200 : H.ms(5200));
      }, H.reduced() ? 60 : H.ms(460));
    }
    function ready(name, total) {
      var c = chips().filter(function (x) { return x.dataset.name === name && !x.classList.contains('done'); })[0];
      if (!c || over) return;
      c.classList.add('done');
      if (total != null) c.querySelector('em').textContent = total;
      H.sound('ping', true);
      if (say() && d.demo && d.order) {          // витрина: порядок считаем сами; на сайте его пришлёт сервер
        var list = d.order.map(function (p) { var v = entered[p.name]; return v == null ? p : Object.assign({}, p, p.kind === 'enemy' ? {hid: v} : {init: v}); });
        list.sort(function (a, b) { return (b.init == null ? b.hid || 0 : b.init) - (a.init == null ? a.hid || 0 : a.init); });
        setTimeout(function () { order(list); }, H.ms(800));
      }
    }
    el.nxReady = ready; el.nxOrder = order;
    say();
    el.querySelector('.nxc-hide').addEventListener('click', end);
    el.addEventListener('keydown', function (e) { if (e.key === 'Escape' && !over) end(); });
    if (form) {
      var inp = form.elements.d20, err = el.querySelector('.nxc-err'), tot = el.querySelector('.nxc-total'), bonus = +d.me.bonus || 0;
      var val = function () { var n = Number(inp.value); return inp.value && n >= 1 && n <= 20 && Math.floor(n) === n ? n : 0; };
      setTimeout(function () { if (form.isConnected) { try { inp.focus({preventScroll: true}); } catch (e) { inp.focus(); } } }, H.reduced() ? 60 : H.ms(2300));
      form.addEventListener('input', function () { err.textContent = ''; tot.textContent = val() ? '= ' + (val() + bonus) : ''; });
      form.addEventListener('submit', function (e) {
        e.preventDefault();
        if (!val()) { err.textContent = 'На к20 выпадает число от 1 до 20.'; inp.focus(); return; }
        mine = val() + bonus; entered[d.me.name] = mine;
        var p = document.createElement('p'); p.className = 'nxc-mine'; p.setAttribute('role', 'status');
        p.innerHTML = 'Ваша инициатива — <b>' + mine + '</b>. Ждём остальных.';
        form.replaceWith(p);
        ready(d.me.name, mine);
      });
    }
    var gmf = el.querySelector('.nxc-gm');
    if (gmf) {
      var gerr = gmf.querySelector('.nxc-err');
      setTimeout(function () { var f = gmf.querySelector('input'); if (f && gmf.isConnected) { try { f.focus({preventScroll: true}); } catch (e) { f.focus(); } } }, H.reduced() ? 60 : H.ms(2300));
      gmf.addEventListener('submit', function (e) {
        e.preventDefault();
        var rows = [].slice.call(gmf.querySelectorAll('.nxc-gm-row')), num = function (r) { return r.querySelector('input').value.trim().replace('−', '-'); };
        if (rows.some(function (r) { return num(r) && !/^-?\d{1,2}$/.test(num(r)); })) { gerr.textContent = 'Впишите итог числом: к20 + бонус.'; return; }
        var filled = rows.filter(function (r) { return num(r); });
        if (!filled.length) { gerr.textContent = 'Впишите хотя бы одно число.'; return; }
        gerr.textContent = '';
        filled.forEach(function (r) { var v = +num(r), n = r.dataset.name; entered[n] = v; r.remove(); ready(n, v); });
        if (!gmf.querySelector('.nxc-gm-row') && gmf.isConnected) { var p = document.createElement('p'); p.className = 'nxc-mine'; p.setAttribute('role', 'status'); p.textContent = 'Всё вписано. Ждём игроков.'; gmf.replaceWith(p); }
      });
    }
    if (d.demo) {
      var others = (d.wait || []).filter(function (p) { return (!d.me || p.name !== d.me.name) && !(d.gm || []).some(function (g) { return g.name === p.name; }); });
      others.forEach(function (p, i) {
        var o = (d.order || []).filter(function (x) { return x.name === p.name; })[0];
        setTimeout(function () { ready(p.name, o && o.init != null ? o.init : null); }, H.ms(2900 + i * 950));
      });
    }
  }};
  FX.combatReady = function (name, total) { var el = document.querySelector('.fxs-nx-combat'); if (el && el.nxReady) el.nxReady(name, total); };
  FX.combatOrder = function (list) { var el = document.querySelector('.fxs-nx-combat'); if (el && el.nxOrder) el.nxOrder(list); else FX.scene('next-initiative', {order: list}); };

  /* ---------- порядок ходов: карточки по инициативе ---------- */
  FX.SCENES['next-initiative'] = {dur: 5200, read: true, sound: 'turn', build: function (d) {
    var list = (d.order || []).slice(0, 10), more = (d.order || []).length - list.length;
    var cards = list.map(function (p, i) {
      var kind = p.kind === 'enemy' ? 'enemy' : p.kind === 'npc' ? 'npc' : 'hero';
      return '<div class="nxo-card ' + kind + (i === 0 ? ' first' : '') + '" style="--i:' + i + '"><b class="nxo-n">' + (i + 1) + '</b>' +
        '<span class="nxo-av">' + esc(String(p.name || '?').charAt(0)) + '</span><span class="nxo-name">' + esc(p.name || '') + '</span>' +
        '<span class="nxo-ini">' + (p.init == null ? '—' : esc(p.init)) + '</span></div>';
    }).join('');
    var a = list[0], b = list[1];
    var sub = a ? 'Первым ходит — <b>' + esc(a.name) + '</b>' + (b ? ', за ним ' + esc(b.name) : '') : '';
    return {cls: 'fxs-nx-order', html: '<div class="fxs-bg"></div><div class="fxs-center nxo-col">' +
      '<div class="nxo-kicker">' + esc(d.kicker || 'Раунд 1') + '</div><div class="fxs-title nxo-title">Порядок ходов</div>' +
      '<div class="nxo-row">' + cards + (more > 0 ? '<div class="nxo-more" style="--i:' + list.length + '">+' + more + '</div>' : '') + '</div>' +
      (sub ? '<div class="fxs-sub nxo-sub">' + sub + '</div>' : '') + '</div>'};
  }};

  /* ---------- конец боя: клинок в ножны, плашки итогов ---------- */
  var EIC = {
    rounds: '<path d="M6 3h12M6 21h12M7 3c0 5 5 6 5 9s-5 4-5 9M17 3c0 5-5 6-5 9s5 4 5 9"/>',
    damage: '<path d="M14.5 17.5 3 6V3h3l11.5 11.5"/><path d="m13 19 6-6M16 16l4 4M19 21l2-2"/>',
    best: '<path d="M12 3l2.6 5.6 6 .7-4.5 4.1 1.3 6L12 16.4 6.6 19.4l1.3-6L3.4 9.3l6-.7z"/>',
    stand: '<path d="M12 3 4 6v6c0 4 3 7 8 9 5-2 8-5 8-9V6Z"/><path d="m8.5 12 2.5 2.5 4.5-5"/>',
    heal: '<path d="M12 20s-7-4.4-9-8.8C1.6 8 3.5 4.5 7 4.5c2 0 3.4 1.1 5 3 1.6-1.9 3-3 5-3 3.5 0 5.4 3.5 4 6.7C19 15.6 12 20 12 20z"/>'
  };
  function eic(k) { return '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + EIC[k] + '</svg>'; }
  FX.SCENES['next-combat-end'] = {dur: 5600, read: true, sound: 'combat-end', build: function (d) {
    var rows = [];
    if (d.rounds) rows.push(['rounds', 'Раундов', +d.rounds, '']);
    if (d.damage) rows.push(['damage', 'Урона нанесено', +d.damage, '']);
    if (d.healed) rows.push(['heal', 'Вылечено', +d.healed, '']);
    if (d.best && d.best.n) rows.push(['best', 'Лучший удар', +d.best.n, (d.best.who || '') + (d.best.crit ? ' · крит' : '')]);
    if (d.standing != null) rows.push(['stand', 'Устояли', +d.standing, d.total ? 'из ' + d.total : '']);
    var plates = rows.map(function (r, i) {
      return '<div class="nxe-plate" style="--i:' + i + '"><span class="nxe-ic">' + eic(r[0]) + '</span><span class="nxe-k">' + r[1] + (r[3] ? '<small>' + esc(r[3]) + '</small>' : '') + '</span>' +
        '<b class="nxe-v" style="--n:' + r[2] + ';--nxn:' + r[2] + '" aria-label="' + r[2] + '"></b></div>';
    }).join('');
    var dust = times(9, function (i) {
      return '<i class="nxe-dust" style="--dx:' + px(rnd(-46, 46)) + ';--dy:' + px(-rnd(8, 34)) + ';--s:' + px(rnd(8, 18)) + ';--d:' + (1.02 + i * .02).toFixed(2) + 's"></i>';
    });
    return {cls: 'fxs-nx-end' + (rows.length ? '' : ' bare'), html: '<div class="fxs-bg"></div><div class="nxe-motes">' + motes(14, {c: 'rgba(240,220,170,.7)', delay: 3}) + '</div>' +
      '<div class="fxs-center nxe-wrap"><div class="nxe-art"><div class="nxe-blade">' + sword() + '</div>' +
      '<svg class="nxe-sheath" viewBox="0 0 80 400" aria-hidden="true"><path class="lt" d="M24 96h32l-4 262q-1 30-12 38q-11-8-12-38z"/>' +
      '<path class="st" d="M40 112v276"/><path class="mt" d="M21 88h38v22H21z"/><path class="mt" d="M27 322h26l-2 38q-1 26-11 34q-10-8-11-34z"/>' +
      '<path class="mt" d="M23 196h34v12H23z"/><circle class="rv" cx="40" cy="99" r="3"/><circle class="rv" cx="40" cy="202" r="2.4"/></svg>' +
      '<i class="nxe-click"></i>' + dust + '</div>' +
      '<div class="nxe-info"><div class="fxs-title nxe-title">Бой окончен</div>' + (plates ? '<div class="nxe-plates">' + plates + '</div>' : '') +
      '<div class="fxs-sub">' + esc(d.sub || 'Можно перевести дух') + '</div></div></div>'};
  }};

  /* ---------- гибель героя и воскрешение: одна и та же свеча на одном и том же камне ---------- */
  function tomb(d, epi, top, back) {
    var name = d.name || 'Герой';
    var chips = times(16, function (i) {
      return '<i class="nxd-chip" style="--x:' + (6 + i * 5.8 + rnd(-2, 2)).toFixed(1) + '%;--s:' + px(rnd(2, 4)) + ';--dx:' + px(rnd(-10, 10)) + ';--dy:' + px(rnd(26, 60)) + ';--d:' + (3.05 + i * .1).toFixed(2) + 's"></i>';
    });
    var far = '<svg class="nxd-far" viewBox="0 0 900 200" preserveAspectRatio="xMidYMax meet" aria-hidden="true">' +
      '<g class="t" stroke-width="7"><path d="M132 200V118"/><path stroke-width="4.5" d="M132 150l-30-34M132 132l28-38M132 120l-16-44M102 116l-22-10M102 116l-4-26M160 94l22-8M160 94l-2-26M116 76l-16-18M116 76l10-24"/></g>' +
      '<path d="M228 200v-52h-13v-9h13v-17h9v17h13v9h-13v52z" transform="rotate(-7 232 200)"/>' +
      '<path d="M54 200v-26q0-14 13-14t13 14v26z"/><path d="M642 200v-34q0-17 16-17t16 17v34z"/>' +
      '<path d="M724 200v-66h-15v-10h15v-20h10v20h15v10h-15v66z" transform="rotate(5 729 200)"/><path d="M806 200v-24q0-13 12-13t12 13v24z" transform="rotate(4 818 200)"/>' +
      '<g class="t" stroke-width="3"><path d="M286 200v-22M300 200v-26M314 200v-22M328 200v-27M342 200v-22M280 184h68M564 200v-22M578 200v-26M592 200v-22M606 200v-27M558 184h54"/></g></svg>';
    return '<div class="nxd-plot">' + (back || '') + far + '<i class="nxd-mound"></i>' +
      '<div class="nxd-candle">' + (top || '') + '<i class="nxd-glow"></i><svg viewBox="0 0 60 120" aria-hidden="true">' +
      '<path class="nxd-smoke" pathLength="100" d="M30 36c-8-11 8-19 0-30-6-9 6-16 0-27-4-8 4-14 0-22"/><path class="nxd-smoke" pathLength="100" style="--d:2.75s" d="M30 36c7-10-6-18 2-29 5-8-5-15 2-25 3-6-2-12 1-18"/>' +
      '<ellipse class="nxd-plate" cx="30" cy="112" rx="24" ry="5.5"/><rect class="nxd-wax" x="20" y="44" width="20" height="68" rx="2"/>' +
      '<path class="nxd-drip" d="M20 48q3 12 1 22q3 3 4-6 1.5-9 0-16zM36 46q2 8 .5 15q2.5 2 3.5-5z"/>' +
      '<line class="nxd-wick" x1="30" y1="44" x2="30" y2="36"/><circle class="nxd-ember" cx="30" cy="36" r="2.2"/>' +
      '<g class="nxd-flame"><g><path class="o" d="M30 4c8 13 10.5 21 7.5 28.5-1.7 4.3-4.5 6-7.5 6s-5.8-1.7-7.5-6C19.5 25 22 17 30 4z"/><ellipse class="c" cx="30" cy="30" rx="3.4" ry="6.5"/></g></g></svg></div>' +
      '<div class="nxd-stone"><div class="nxd-face"><div class="nxd-carve"><div class="fxs-title nxd-name">' + esc(name) + '</div><i class="nxd-chisel"></i></div>' +
      '<div class="nxd-rule"></div>' + (epi ? '<div class="fxs-sub nxd-epi">' + esc(epi) + '</div>' : '') + '</div>' + chips + '</div><i class="nxd-base"></i>' +
      '<svg class="nxd-grass" viewBox="0 0 232 18" preserveAspectRatio="none" aria-hidden="true"><path d="M0 18L4 8l3 10 3-13 3 13 4-9 3 9 5-15 3 15 4-8 3 8zM186 18l4-10 3 10 4-14 3 14 3-8 3 8 5-12 3 12 4-7 3 7 5-11 2 11z"/></svg></div>';
  }
  function night(n) {
    return '<div class="nxd-sky">' + times(n, function (i) {
      return '<i style="left:' + rnd(2, 98).toFixed(1) + '%;top:' + rnd(2, 52).toFixed(1) + '%;--s:' + px(i % 5 ? rnd(1, 2) : rnd(2.2, 3)) + ';--tw:' + rnd(1.4, 2.8).toFixed(2) + 's;--d:' + rnd(-2.5, 0).toFixed(2) + 's"></i>';
    }) + '</div>';
  }
  FX.SCENES['next-death'] = {dur: 6600, sound: 'death', build: function (d) {
    return {cls: 'fxs-nx-death', html: night(26) + '<i class="nxd-moon"></i><div class="nxd-cold"></div><div class="fxs-center nxd-col">' + tomb(d, d.sub || 'погиб') + '</div>'};
  }};
  // трещины света: из пламени свечи по небу (только вверх и в стороны — земля не трескается)
  function cracks(n) {
    var out = '';
    for (var j = 0; j < n; j++) {
      var a = (-172 + j * 164 / (n - 1) + rnd(-6, 6)) * Math.PI / 180, r = 0, pts = ['0,0'], d = (1.15 + rnd(0, .22)).toFixed(2);
      while (r < 100) { r += rnd(5, 11); var aa = a + rnd(-.1, .1); pts.push((Math.cos(aa) * r).toFixed(1) + ',' + (Math.sin(aa) * r).toFixed(1)); }
      pts = pts.join(' ');
      out += '<polyline class="g" pathLength="1" style="--d:' + d + 's" points="' + pts + '"/><polyline pathLength="1" style="--d:' + d + 's" points="' + pts + '"/>';
    }
    return '<svg class="nxv-cracks" viewBox="-100 -100 200 200" aria-hidden="true">' + out + '</svg>';
  }
  function wing(side) {
    return '<svg class="nxv-wing ' + side + '" viewBox="-6 -100 112 106" aria-hidden="true"><g' + (side === 'l' ? ' transform="translate(100 0) scale(-1 1)"' : '') + '>' + times(6, function (i) {
      var len = 96 - i * 11;
      return '<path transform="rotate(' + (-8 - i * 13) + ')" d="M0 0C' + (len * .3).toFixed(1) + ' -8 ' + (len * .8).toFixed(1) + ' -6 ' + len + ' 0C' + (len * .8).toFixed(1) + ' 5 ' + (len * .3).toFixed(1) + ' 6 0 0z"/>';
    }) + '</g></svg>';
  }
  // Воскрешение — нынешняя сцена сайта, только легче. Тяжёлое было: 12 осколков тьмы во весь экран каждый, трещины с размытой
  // тенью (перерисовка всего экрана в каждом кадре), огромные лучи и искры со свечением (размытая тень на холсте).
  // Здесь: 9 осколков размером со свой кусок (края внахлёст, под ними тёмная подложка до раскола — без щелей), у трещин свечение —
  // вторая широкая полупрозрачная линия, искры без размытой тени. Динамика — дешёвыми средствами: вспышка, ударная волна,
  // толчок картинки, осколки летят на зрителя, лучи раскручиваются и замедляются.
  FX.SCENES['next-resurrect'] = {dur: 5300, sound: 'resurrect', build: function (d) {
    var base = FX.SCENES_NEXT && FX.SCENES_NEXT.resurrect; if (!base) return {cls: 'fxs-resurrect', html: ''};
    var out = base.build(d), t = document.createElement('div'); t.innerHTML = out.html;
    var VW = window.innerWidth || 1280, VH = window.innerHeight || 760, cx = VW / 2, cy = VH * .44, n = 9, b0 = rnd(0, 40), R = Math.hypot(VW, VH), lap = .02;
    var dark = t.querySelector('.fxn-rs-dark'), sh = '';
    for (var j = 0; j < n; j++) {
      var a1 = (b0 + (j + rnd(-.12, .12)) * 360 / n) * Math.PI / 180 - lap, a2 = (b0 + (j + 1) * 360 / n) * Math.PI / 180 + lap, am = (a1 + a2) / 2;
      var P = [[cx, cy], [cx + Math.cos(a1) * R, cy + Math.sin(a1) * R], [cx + Math.cos(am) * R * 1.1, cy + Math.sin(am) * R * 1.1], [cx + Math.cos(a2) * R, cy + Math.sin(a2) * R]];
      var xs = P.map(function (q) { return q[0]; }), ys = P.map(function (q) { return q[1]; });
      var x0 = Math.max(0, Math.min.apply(0, xs)), x1 = Math.min(VW, Math.max.apply(0, xs)), y0 = Math.max(0, Math.min.apply(0, ys)), y1 = Math.min(VH, Math.max.apply(0, ys));
      sh += '<i class="nxrl-shard" style="left:' + x0.toFixed(0) + 'px;top:' + y0.toFixed(0) + 'px;width:' + Math.ceil(x1 - x0 + 2) + 'px;height:' + Math.ceil(y1 - y0 + 2) + 'px;clip-path:polygon(' +
        P.map(function (q) { return (q[0] - x0).toFixed(0) + 'px ' + (q[1] - y0).toFixed(0) + 'px'; }).join(',') + ');--dx:' + (Math.cos(am) * 70).toFixed(1) + 'vw;--dy:' + (Math.sin(am) * 70).toFixed(1) + 'vh;--r:' +
        rnd(-50, 50).toFixed(0) + 'deg;--d:' + (1.46 + rnd(0, .08)).toFixed(2) + 's"></i>';
    }
    if (dark) dark.innerHTML = sh;
    [].forEach.call(t.querySelectorAll('.fxn-rs-cracks polyline'), function (pl) { var g = pl.cloneNode(); g.setAttribute('class', 'g'); pl.parentNode.insertBefore(g, pl); });
    var rays = t.querySelector('.fxn-rs-rays');
    if (rays) rays.insertAdjacentHTML('afterend', '<i class="fxn-layer nxrl-flash"></i><i class="nxrl-wave"></i><i class="nxrl-wave b"></i>');
    return {cls: out.cls + ' nxrl', html: t.innerHTML};
  }, start: function (el) {
    if (!FX.fxCanvas || !FX.PS) return;
    FX.fxCanvas(el, function (P) {
      var hot = P.rgb('--n-hot', '#ffd27a'), PS = FX.PS;
      P.every(.15, 1.45, 34, function () {                 // свет стягивается к сердцу
        var c = P.pt('.fxn-rs-art .heart'), a = rnd(0, Math.PI * 2), R = rnd(.25, .5) * Math.min(P.W, P.H), x0 = c[0] + Math.cos(a) * R, y0 = c[1] + Math.sin(a) * R, life = rnd(.7, 1.1);
        P.add({x: x0, y: y0, r: rnd(1.2, 2.6), life: life, c0: [255, 200, 150], c1: [255, 255, 255], add: true, glow: 0,
          update: function (p) { var k = Math.pow(p.age / life, 1.6); p.x = x0 + (c[0] - x0) * k; p.y = y0 + (c[1] - y0) * k; }});
      });
      P.at(1.5, function () { var c = P.pt('.fxn-rs-art .heart'); PS.sparks(P, c[0], c[1], 70, {c0: [255, 255, 255], c1: hot, g: 0, drag: .35, v0: 500, v1: 1700, tail: .09, lift: 0, life: 1.1}); });
      P.every(1.6, 5.3, 22, function () {
        P.add({x: rnd(0, P.W), y: P.H + 10, vx: rnd(-20, 20), vy: -rnd(40, 160), life: rnd(1.6, 3), r: rnd(1.2, 2.8), wob: 25, ph: rnd(0, 6), c0: [255, 255, 240], c1: hot, add: true, a: .9, glow: 0});
      });
    });
  }};

  /* ---------- короткий отдых: лагерь долгого отдыха вечером ---------- */
  function campWorld() {            // тот же рисунок лагеря, что у долгого отдыха (при переносе в fx.js — общая переменная CAMP)
    var lr = FX.SCENES['long-rest']; if (!lr) return '';
    var t = document.createElement('div'); t.innerHTML = lr.build({}).html;
    var w = t.querySelector('.fxlr-world'), sp = w && w.querySelector('.fxlr-sparks');
    if (sp) sp.insertAdjacentHTML('beforeend', embers(16, {x: 50, spread: 2, y: 55, up: 150, size: 3.5, from: 1.4, delay: 4.2, c: '#ffb347'}));
    return w ? w.outerHTML : '';
  }
  FX.SCENES['next-short-rest'] = {dur: 5200, sound: 'rest-short', build: function (d) {
    var h0 = 60, m = /^(\d{1,2})[:.](\d\d)$/.exec(d.from || '');
    if (m) h0 = ((+m[1] % 12) + (+m[2]) / 60) * 30;
    var ticks = times(12, function (i) {
      return '<line class="tick' + (i % 3 ? ' s' : '') + '" x1="50" y1="' + (i % 3 ? 17 : 15) + '" x2="50" y2="' + (i % 3 ? 21 : 23) + '" transform="rotate(' + i * 30 + ' 50 50)"/>';
    });
    var stars = times(16, function () {
      return '<i style="left:' + rnd(2, 98).toFixed(1) + '%;top:' + rnd(2, 30).toFixed(1) + '%;--s:' + px(rnd(1, 2.4)) + ';--d:' + rnd(2.6, 4.2).toFixed(2) + 's"></i>';
    });
    var time = d.from && d.to ? esc(d.from) + '<i>→</i><b>' + esc(d.to) + '</b>' : '<b>+1 час</b>';
    return {cls: 'fxs-long-rest fxs-nx-rest', html: '<div class="nxr-sky"></div><div class="nxr-dusk"></div><div class="nxr-stars">' + stars + '</div><div class="fxlr-warm"></div><div class="fxlr-sun"></div>' +
      campWorld() + '<div class="fxs-center"><div class="nxr-watch"><svg viewBox="0 0 100 112" aria-hidden="true"><g transform="translate(0 12)">' +
      '<rect class="rim" x="44" y="-11" width="12" height="12" rx="3"/><circle class="rim" cx="50" cy="-8" r="6.5" fill="none"/><circle class="rim" cx="50" cy="50" r="48"/><circle class="face" cx="50" cy="50" r="41"/>' +
      '<circle class="arc" cx="50" cy="50" r="27" pathLength="100"/>' + ticks +
      '<line class="hh" x1="50" y1="50" x2="50" y2="29" style="--h0:' + h0.toFixed(1) + 'deg"/><line class="mh" x1="50" y1="54" x2="50" y2="17"/><circle class="pin" cx="50" cy="50" r="3.4"/></g></svg></div>' +
      '<div class="nxr-time">' + time + '</div>' +
      '<div class="fxs-title">Короткий отдых</div><div class="fxs-sub">' + esc(d.sub || 'Час у костра: можно потратить кости хитов') + '</div></div>'};
  }};

  /* ---------- итог привала: сколько хитов вернул каждый герой ----------
     Играет, когда Мастер завершает короткий отдых: к этому моменту известно, кто сколько костей хитов потратил.
       FX.scene('next-rest-done', {heroes: [{name, hp0, hp1, max, dice: [лечение за каждую кость], die: 'к10'}]}) */
  var DIE = '<svg viewBox="0 0 20 20" aria-hidden="true"><path d="M10 1.6l7.4 4.2v8.4L10 18.4l-7.4-4.2V5.8z"/></svg>';
  function restRows(heroes) {       // строки итога: кости гаснут, полоса хитов набирается, всплывает «+N»
    var total = 0, html = (heroes || []).slice(0, 8).map(function (h, i) {
      var max = Math.max(1, +h.max || 1), a = Math.max(0, Math.min(max, +h.hp0 || 0)), b = Math.max(a, Math.min(max, +h.hp1 || 0)), dice = h.dice || [], gain = b - a;
      total += gain;
      return '<div class="nxq-row' + (gain ? '' : ' idle') + '" style="--i:' + i + ';--p0:' + (a / max * 100).toFixed(1) + ';--p1:' + (b / max * 100).toFixed(1) + '">' +
        '<span class="nxq-av">' + esc(String(h.name || '?').charAt(0)) + '</span><span class="nxq-name">' + esc(h.name || '') + '</span>' +
        '<span class="nxq-dice">' + (dice.length ? dice.map(function (v, k) { return '<i style="--k:' + k + '">' + DIE + '</i>'; }).join('') + '<small>' + esc(h.die || '') + '</small>' : '<small>кости хитов не тратил</small>') + '</span>' +
        '<span class="nxq-bar"><i class="gain"></i><i class="base"></i></span>' +
        '<span class="nxq-hp"><b class="nxq-v" style="--n0:' + a + ';--nxn:' + b + '"></b> / ' + max + '</span>' +
        '<b class="nxq-plus">' + (gain ? '+' + gain : '') + '</b></div>';
    }).join('');
    return {html: html, total: total};
  }
  function restSub(total) { return total ? 'Отряд восстановил ' + total + ' ' + plural(total, 'хит', 'хита', 'хитов') : 'Кости хитов никто не тратил'; }
  FX.SCENES['next-rest-done'] = {dur: 7200, read: true, sound: 'rest-short', build: function (d) {
    var r = restRows(d.heroes);
    var stars = times(18, function () {
      return '<i style="left:' + rnd(2, 98).toFixed(1) + '%;top:' + rnd(2, 32).toFixed(1) + '%;--s:' + px(rnd(1, 2.4)) + ';--d:0s"></i>';
    });
    return {cls: 'fxs-long-rest fxs-nx-rest nxr-late', html: '<div class="nxr-sky"></div><div class="nxr-dusk"></div><div class="nxr-stars">' + stars + '</div><div class="fxlr-warm"></div><div class="fxlr-sun"></div>' +
      campWorld() + '<div class="fxs-center nxq-col"><div class="nxq-kicker">Прошёл час</div><div class="fxs-title">Привал окончен</div>' +
      '<div class="nxq-rows">' + r.html + '</div><div class="fxs-sub">' + esc(d.sub || restSub(r.total)) + '</div></div>'};
  }};

  /* ---------- короткий отдых, который ждёт всех: лагерь и часы, ниже — кто ещё тратит кости хитов ----------
       FX.scene('next-rest', {heroes: [{name, die: 8, con: 2, left: 3, hp0, max}], me: 'Финн' | gm: true})
     Игрок тратит кости хитов прямо здесь (вписывает, что выпало), «Хватит — отдыхаю» — закончил.
     Мастер видит, кто закончил, и может завершить привал сам. Закончили все (или Мастер завершил) — на том же экране итог.
       FX.restReady(name, dice) — участник закончил (dice — лечение за каждую кость); FX.restEnd() — Мастер завершил привал
     demo: true — витрина сама «заканчивает» за остальных, их кости — из dice. */
  FX.SCENES['next-rest'] = {hold: true, sound: 'rest-short', build: function (d) {
    var base = FX.SCENES['next-short-rest'].build({from: d.from, to: d.to, sub: d.sub || (d.me ? 'Час у костра: потратьте кости хитов' : 'Час у костра: герои тратят кости хитов')});
    var me = (d.heroes || []).filter(function (h) { return h.name === d.me; })[0];
    var chips = (d.heroes || []).map(function (h) {
      return '<span class="nxc-chip hero" data-name="' + esc(h.name) + '"><i class="nxc-av">' + esc(String(h.name || '?').charAt(0)) + '</i><b>' + esc(h.name) + '</b><em></em></span>';
    }).join('');
    var form = me ? '<form class="nxc-form nxw-form" novalidate><label for="nxw-d"><b>' + esc(me.name) + '</b>: кость хитов к' + (+me.die || 8) +
      ' <span class="nxw-left">· осталось <b>' + (+me.left || 0) + '</b></span></label>' +
      '<div class="nxc-entry"><input id="nxw-d" name="d" type="number" min="1" max="' + (+me.die || 8) + '" step="1" inputmode="numeric" autocomplete="off">' +
      '<span class="nxc-bonus">' + sgn(me.con) + '</span><span class="nxc-total" aria-live="polite"></span><button type="submit" class="nxc-go">Потратить</button></div>' +
      '<p class="nxc-err" role="alert"></p><div class="nxw-spent" role="status"></div>' +
      '<button type="button" class="nxw-done">Хватит — отдыхаю</button></form>' : '';
    var panel = '<div class="nxc-wait nxw-wait">' + form + '<div class="nxc-chips">' + chips + '</div><div class="nxc-count" role="status"></div>' +
      (d.gm ? '<button type="button" class="nxc-go nxw-end">Завершить привал</button>' : '') +
      '<button type="button" class="nxc-hide">' + (me ? 'Скрыть — потрачу позже' : 'Скрыть') + '</button></div>';
    var h = base.html, cut = h.lastIndexOf('</div>');
    return {cls: base.cls + ' nxw-hold', html: h.slice(0, cut) + panel + '</div>'};
  }, bind: function (el, end, d) {
    var over = false, heroes = d.heroes || [], got = {}, count = el.querySelector('.nxc-count');
    function chips() { return [].slice.call(el.querySelectorAll('.nxc-chip')); }
    function say() {
      var all = chips(), n = all.filter(function (c) { return c.classList.contains('done'); }).length;
      count.innerHTML = !all.length ? '' : n < all.length ? 'Закончили отдых: <b>' + n + '</b> из ' + all.length : 'Все отдохнули';
      return all.length > 0 && n === all.length;
    }
    function finish() {
      if (over) return;
      over = true;
      el.classList.add('go', 'nxr-late');
      var list = heroes.map(function (h) {
        var dice = got[h.name] || [], sum = dice.reduce(function (s, v) { return s + v; }, 0), max = +h.max || 1;
        return {name: h.name, hp0: h.hp0, hp1: Math.min(max, (+h.hp0 || 0) + sum), max: max, dice: dice, die: 'к' + (+h.die || 8)};
      });
      setTimeout(function () {
        var r = restRows(list), box = document.createElement('div');
        box.className = 'fxs-center nxq-col nxw-sum';
        box.innerHTML = '<div class="nxq-kicker">Прошёл час</div><div class="fxs-title">Привал окончен</div><div class="nxq-rows">' + r.html + '</div><div class="fxs-sub">' + esc(restSub(r.total)) + '</div>';
        el.appendChild(box);
        if (FX.speed !== 1) box.getAnimations({subtree: true}).forEach(function (a) { a.playbackRate = FX.speed; });
        H.sound('heal');
        el.addEventListener('click', end);
        setTimeout(end, H.reduced() ? 5200 : H.ms(7200));
      }, H.reduced() ? 60 : H.ms(460));
    }
    function ready(name, dice) {
      var c = chips().filter(function (x) { return x.dataset.name === name && !x.classList.contains('done'); })[0];
      if (!c || over) return;
      if (dice) got[name] = dice;
      c.classList.add('done');
      H.sound('ping', true);
      if (say()) setTimeout(finish, H.ms(700));
    }
    el.nxReady = ready; el.nxEnd = finish;
    say();
    el.querySelector('.nxc-hide').addEventListener('click', end);
    var endBtn = el.querySelector('.nxw-end');
    if (endBtn) endBtn.addEventListener('click', finish);
    el.addEventListener('keydown', function (e) { if (e.key === 'Escape' && !over) end(); });
    var form = el.querySelector('.nxw-form');
    if (form) {
      var me = heroes.filter(function (h) { return h.name === d.me; })[0], die = +me.die || 8, con = +me.con || 0, left = +me.left || 0, spent = [];
      var inp = form.elements.d, err = form.querySelector('.nxc-err'), tot = form.querySelector('.nxc-total'), list = form.querySelector('.nxw-spent');
      var val = function () { var n = Number(inp.value); return inp.value && n >= 1 && n <= die && Math.floor(n) === n ? n : 0; };
      var paint = function () {
        form.querySelector('.nxw-left b').textContent = left;
        list.innerHTML = spent.map(function (v) { return '<span class="nxw-die">' + DIE + '<b>+' + v + '</b></span>'; }).join('');
        inp.disabled = form.querySelector('.nxc-go').disabled = left <= 0;
      };
      setTimeout(function () { if (form.isConnected) { try { inp.focus({preventScroll: true}); } catch (e) { inp.focus(); } } }, H.reduced() ? 60 : H.ms(3900));
      form.addEventListener('input', function () { err.textContent = ''; tot.textContent = val() ? '= +' + Math.max(0, val() + con) : ''; });
      form.addEventListener('submit', function (e) {
        e.preventDefault();
        if (left <= 0) return;
        if (!val()) { err.textContent = 'На к' + die + ' выпадает число от 1 до ' + die + '.'; inp.focus(); return; }
        spent.push(Math.max(0, val() + con)); left--; inp.value = ''; tot.textContent = '';
        H.sound('heal', true);
        paint();
        if (left > 0) inp.focus();
      });
      form.querySelector('.nxw-done').addEventListener('click', function () {
        var sum = spent.reduce(function (s, v) { return s + v; }, 0), p = document.createElement('p');
        p.className = 'nxc-mine'; p.setAttribute('role', 'status');
        p.innerHTML = spent.length ? 'Вы восстановили <b>' + sum + '</b> ' + plural(sum, 'хит', 'хита', 'хитов') + '. Ждём остальных.' : 'Вы отдыхаете без костей хитов. Ждём остальных.';
        form.replaceWith(p);
        ready(me.name, spent);
      });
    }
    if (d.demo) {
      heroes.filter(function (h) { return h.name !== d.me; }).forEach(function (h, i) {
        setTimeout(function () { ready(h.name, h.dice || []); }, H.ms(4800 + i * 1500));
      });
    }
  }};
  FX.restReady = function (name, dice) { var el = document.querySelector('.nxw-hold'); if (el && el.nxReady) el.nxReady(name, dice); };
  FX.restEnd = function () { var el = document.querySelector('.nxw-hold'); if (el && el.nxEnd) el.nxEnd(); };

  /* ---------- звуки знамени и страницы журнала: под их движения ---------- */
  var T = FX.TUNES;
  function tone(a, f, at, dur, type, vol, slide) { FX.tone(a, f, at, dur, type, vol, slide); }
  T['nx-level'] = function (a) {
    tone(a, 230, .44, .09, 'triangle', .2, 120); FX.noise(a, .44, .05, .22, 1100);                 // древко встало
    FX.nz(a, .5, .7, .16, 600, 2600, 'bandpass', .7);                                              // ткань разворачивается
    [.58, .74, .9, 1.04].forEach(function (t, i) { FX.noise(a, t, .06, .1 - i * .015, 1300 + i * 250); });   // хлопки полотнища
    [392, 523, 659].forEach(function (f, i) { tone(a, f, 1.3 + i * .09, .35, 'triangle', .06); });     // подъём к новому числу
    [1046, 1318, 1568].forEach(function (f) { tone(a, f, 1.6, 1.5, 'triangle', .05); });               // число сменилось
    tone(a, 523, 1.6, 1.2, 'sawtooth', .02); tone(a, 2093, 1.66, 1.3, 'sine', .03);
  };
  T['nx-quest'] = function (a) {
    FX.nz(a, .08, .4, .12, 1600, 4200, 'bandpass', .7);                                            // страница ложится
    [.6, .7, .8].forEach(function (t) { FX.nz(a, t, .12, .04, 5200, 6800, 'highpass'); });         // строки
    FX.nz(a, 1, .07, .12, 3600, 5000, 'bandpass', 2); FX.nz(a, 1.08, .17, .12, 4200, 6600, 'bandpass', 2);   // галочка пером
    tone(a, 150, 1.95, .16, 'sine', .55, 48); FX.noise(a, 1.95, .07, .5, 650); FX.noise(a, 1.97, .14, .2, 2400);   // печать
    FX.nz(a, 2, .22, .07, 900, 380, 'lowpass');                                                    // сургуч
    [784, 1046, 1318].forEach(function (f, i) { tone(a, f, 2.25 + i * .08, .7, 'sine', .05); });
  };

  /* ---------- один предмет добычи: новый сундук с картами + фанфара из старой сцены ---------- */
  var CHEST = FX.SCENES['loot-cards'];
  if (CHEST) FX.SCENES['next-loot-one'] = {hold: true, build: CHEST.build, bind: function (el, end, d) {
    CHEST.bind(el, end, d);
    var slot = el.querySelector('.fxg-slot'), played = false;
    if (!slot || !window.MutationObserver) return;
    var mo = new MutationObserver(function () {             // карта раскрылась — звучит знакомая «Новая добыча!»
      if (played || !slot.classList.contains('open')) return;
      played = true; mo.disconnect();
      setTimeout(function () { H.sound('loot'); }, H.ms(280));
    });
    mo.observe(slot, {attributes: true, attributeFilter: ['class']});
  }};

  /* ---------- «остров» с героем: то же, что FX.float, но в общей стопке уведомлений сверху ----------
     FX.island({name, avatar, kind, text, num, off}) — kind: damage | heal (число) или одно из ISL ниже (печать своего цвета со значком);
     FX.island({name, cond: 'poisoned', off}) — состояние: цвет --cond-… и значок icons.svg#c-… из трекера; off — состояние прошло */
  var ISL = {
    temp: ['var(--blue)', 'u-shield', 'Временные хиты', 'Временные хиты кончились', 'shield', 'shield-soft'],
    down: ['var(--red)', 'u-ko', 'Без сознания', '', 'down'],
    stable: ['var(--blue)', 'u-heart', 'Стабилизирован', '', 'stable-set'],
    revive: ['var(--accent2)', 'u-heart', 'Снова в строю', '', 'rise'],
    dead: ['var(--muted)', 'u-skull', 'Погиб', '', 'down'],
    resurrect: ['var(--accent2)', 'u-celebrate', 'Воскрешён', '', 'rise'],
    level: ['var(--accent2)', 'u-levelup', 'Новый уровень', '', 'level'],
    exh: ['#b0835a', 'u-exhaustion', 'Истощение', 'Истощение снято', 'exh', 'exh-off'],
    conc: ['var(--secret)', 'u-concentration', 'Концентрация', 'Концентрация сорвана', 'conc-start', 'conc'],
    insp: ['var(--accent2)', 'u-magic', 'Вдохновение', 'Вдохновение использовано', 'insp', 'insp-spend']
  };
  FX.island = function (d) {
    d = d || {};
    var stack = document.querySelector('.toasts');
    if (!stack) { stack = document.createElement('div'); stack.className = 'toasts'; stack.setAttribute('aria-live', 'polite'); document.body.appendChild(stack); }
    var el = document.createElement('div'), name = d.name || 'Герой', cond = d.cond, kind = cond ? 'cond' : d.kind || 'note', k = ISL[kind];
    var color = cond ? 'var(--cond-' + cond + ', var(--accent))' : k ? k[0] : '', icon = cond ? 'c-' + cond : k ? k[1] : '';
    var text = d.text || (cond ? ((FX.COND || {})[cond] || 'Состояние') + (d.off ? ' — прошло' : '') : k ? (d.off ? k[3] || k[2] : k[2]) + (d.what ? ': ' + d.what : '') : '');
    var snd = d.sound || (kind === 'damage' ? 'hit' : kind === 'heal' ? 'heal' : cond ? (d.off ? 'clear' : 'cond') : k ? (d.off && k[5] ? k[5] : k[4]) : 'ping');
    el.className = 'nxi ' + (cond || k ? 'cond' : kind) + (d.off ? ' off' : '');
    el.setAttribute('role', 'status');
    if (color) el.style.setProperty('--ic', color);
    el.innerHTML = '<span class="nxi-av">' + (d.avatar || '<span class="mini-avatar">' + esc(name.charAt(0)) + '</span>') + '</span>' +
      '<span class="nxi-body"><b>' + esc(name) + '</b><span>' + esc(text) + '</span></span>' +
      (d.num ? '<b class="nxi-num">' + esc(d.num) + '</b>' : icon ? '<span class="nxi-seal">' + (window.ic ? window.ic(icon) : '') + '</span>' : '<i class="nxi-dot"></i>');
    stack.appendChild(el);
    if (!d.silent) H.sound(snd, true);
    setTimeout(function () { el.classList.add('out'); setTimeout(function () { el.remove(); }, 340); }, H.ms(3400));
    return el;
  };
  FX.island.KINDS = ISL;

  /* ---------- новый уровень: знамя падает сверху, старое число сменяется новым ---------- */
  FX.SCENES['next-level'] = {dur: 4400, sound: 'nx-level', build: function (d) {
    var to = +d.to || 2, from = d.from != null ? +d.from : to - 1;
    return {cls: 'fxs-nx-level', html: '<div class="fxs-bg"></div><i class="nxl-rays"></i><div class="nxl-motes">' + motes(22, {from: 1.6, delay: 3}) + '</div>' +
      '<div class="fxs-center nxl-col"><div class="nxl-stage"><i class="nxl-rod"></i><div class="nxl-cloth">' +
      '<svg class="nxl-flag" viewBox="0 0 100 148" preserveAspectRatio="none" aria-hidden="true"><path class="f" d="M0 0H100V148L50 127L0 148Z"/><path class="fold" d="M0 0H16V144L0 148ZM84 0H100V148L84 144Z"/>' +
      '<path class="trim" d="M6 5H94V137.5L50 119L6 137.5Z"/></svg>' +
      '<span class="nxl-num old">' + from + '</span><span class="nxl-num new">' + to + '</span><span class="nxl-cap">уровень</span><i class="nxl-shine"></i></div>' +
      '<i class="nxl-ring"></i><i class="nxl-ring b"></i></div>' +
      '<div class="fxs-title">Новый уровень!</div><div class="fxs-sub">' + esc([d.name, d.cls].filter(Boolean).join(' · ') || 'Уровень ' + to) + '</div></div>'};
  }};

  /* ---------- задание выполнено: страница журнала, галочка чернилами, сургучная печать ---------- */
  FX.SCENES['next-quest'] = {dur: 4200, sound: 'nx-quest', build: function (d) {
    var drops = times(7, function (i) {
      return '<i class="nxj-drop" style="--r:' + (i * 51 + rnd(-14, 14)).toFixed(0) + 'deg;--l:' + px(rnd(50, 86)) + ';--s:' + px(rnd(4, 8)) + '"></i>';
    });
    return {cls: 'fxs-nx-quest', html: '<div class="fxs-bg"></div><div class="fxs-center nxj-col"><div class="nxj-page"><i class="nxj-mark"></i>' +
      '<div class="nxj-kind">' + esc(d.kind || 'Задание') + '</div>' +
      '<div class="nxj-row"><svg class="nxj-box" viewBox="0 0 40 40" aria-hidden="true"><rect x="5" y="9" width="24" height="24" rx="3"/><path pathLength="1" d="M10 21l7 8L35 6"/></svg>' +
      '<div class="fxs-title nxj-name">' + esc(d.title || '') + '</div></div>' +
      '<i class="nxj-line"></i><i class="nxj-line"></i><i class="nxj-line short"></i>' +
      '<div class="nxj-wax"><i class="nxj-shock"></i>' + drops + '<div class="nxj-seal"><span>Выполнено</span></div></div></div>' +
      '<div class="fxs-sub">' + esc(d.sub || 'Запись в журнале закрыта') + '</div></div>'};
  }};

  /* ---------- эффекты на карточке героя (не на весь экран) ----------
     FX.cardNext(el, name, data) — как FX.card, но с новыми рисунками:
       temp      — соты щита загораются от середины; shield — соты принимают удар (broke — осыпаются)
       down      — пульс: два удара и ровная линия; revive — ровная линия снова бьётся
       dead      — карточка теряет цвет, по ней идёт трещина; resurrect — трещина заливается золотом, цвет возвращается
       cond      — нынешний рисунок состояния + сургучная печать его цвета со значком; cond-off — печать раскалывается */
  function hexes(cls) {
    var r = 15, w = Math.sqrt(3) * r, out = '';
    for (var row = -1; row < 7; row++) for (var col = -1; col < 14; col++) {
      var x = col * w + (row % 2 ? w / 2 : 0), y = row * r * 1.5, pts = [];
      for (var k = 0; k < 6; k++) { var a = Math.PI / 180 * (60 * k - 30); pts.push((x + r * Math.cos(a)).toFixed(1) + ',' + (y + r * Math.sin(a)).toFixed(1)); }
      out += '<polygon points="' + pts.join(' ') + '" style="--d:' + (Math.hypot(x - 160, y - 45) / 330).toFixed(2) + 's;--fx:' + px(rnd(-12, 12)) + ';--fr:' + rnd(-50, 50).toFixed(0) + 'deg"/>';
    }
    return '<svg class="nxf-hex ' + cls + '" viewBox="0 0 320 90" preserveAspectRatio="xMidYMid slice">' + out + '</svg>';
  }
  function ecg(cls, path) {
    return '<svg class="nxf-ecg ' + cls + '" viewBox="0 0 300 44" preserveAspectRatio="none"><path class="g" pathLength="1" d="' + path + '"/><path pathLength="1" d="' + path + '"/></svg>';
  }
  var BEAT = 'l4-4 4 4h6l5-17 6 31 5-14';
  function seal(id) { return (window.ic ? window.ic('c-' + id) : '') || '<b>!</b>'; }
  function condName(d) { return d.name || (FX.COND || {})[d.id] || 'Состояние'; }
  var CRACK = ['M150 -2l9 17-13 11 17 15-11 15 15 13-7 24', 'M146 26l-33 7-15 19-30 4', 'M163 41l29-7 23 12 27-5 24 10', 'M152 56l-24 13-8 22'];
  function crack(cls) {
    var g = function (dx) { return CRACK.map(function (p, i) { return '<path pathLength="1" style="--d:' + [0, .34, .42, .5][i] + 's" transform="translate(' + dx + ' 0)" d="' + p + '"/>'; }).join(''); };
    return '<svg class="nxf-crack ' + (cls || '') + '" viewBox="0 0 320 90" preserveAspectRatio="none"><g class="sh">' + g(0) + '</g><g class="hl">' + g(1.2) + '</g><g class="core">' + g(0) + '</g></svg>';
  }
  var NC = FX.NEXT_CARDS = {
    temp: {dur: 2000, build: function (d) {
      return {html: hexes('gain') + H.label('Временные хиты' + (d.amount ? ': ' + d.amount : ''), 'var(--blue)', 2), sound: 'shield'};
    }},
    shield: {dur: 1900, build: function (d) {
      return {html: hexes(d.broke ? 'hit broke' : 'hit') + '<i class="nxf-impact"></i>' + H.num('−' + (d.amount || ''), 'var(--blue)') +
        H.label(d.broke ? 'Временные хиты кончились' : 'Удар принял щит', 'var(--blue)', 1.9), host: 'fx-shake', sound: 'shield'};
    }},
    down: {dur: 2500, build: function (d) {
      return {html: '<span class="nxf-cold"></span>' + ecg('fall', 'M0 22h26' + BEAT + 'h22' + BEAT.replace('-17 6 31 5-14', '-10 6 18 5-8') + 'h200') +
        (d.amount ? H.num('−' + d.amount, 'var(--red)', 'big') : '') + H.label('Без сознания', 'var(--red)', 2.5), host: 'fx-shake', sound: 'down'};
    }},
    revive: {dur: 2300, build: function (d) {
      return {html: '<span class="nxf-warm"></span>' + ecg('rise', 'M0 22h96' + BEAT + 'h26' + BEAT + 'h26' + BEAT + 'h60') +
        (d.amount ? H.num('+' + d.amount, 'var(--green)') : '') + H.label('Снова в строю!', 'var(--accent2)', 2.3), host: 'fx-lift', sound: 'rise'};
    }},
    dead: {dur: 2900, build: function () {
      return {html: '<span class="nxf-grey"></span>' + crack() + H.label('Погиб', 'var(--muted)', 2.9), host: 'fx-nudge', sound: 'down'};
    }},
    // воскрешение на карточке: трещина гибели заливается золотом, цвет возвращается
    resurrect: {dur: 3000, build: function () {
      return {html: '<span class="nxf-grey back"></span>' + crack('gold') + '<span class="nxf-warm late"></span>' +
        times(10, function () { return '<i class="nxf-mote" style="left:' + rnd(8, 92).toFixed(1) + '%;top:' + rnd(30, 90).toFixed(1) + '%;--d:' + rnd(1.1, 1.9).toFixed(2) + 's;--dx:' + px(rnd(-10, 10)) + '"></i>'; }) +
        H.label('Воскрешён!', 'var(--accent2)', 3), host: 'fx-lift', sound: 'resurrect'};
    }},
    // состояния: нынешний рисунок состояния + сургучная печать цвета из трекера
    cond: {dur: 2400, old: 'cond', build: function (d) {
      return {style: '--ic:var(--cond-' + d.id + ', var(--accent))', html: '<span class="nxf-seal">' + seal(d.id) + '</span><i class="nxf-ring"></i>'};
    }},
    'cond-off': {dur: 2000, old: 'cond-off', build: function (d) {
      return {style: '--ic:var(--cond-' + d.id + ', var(--accent))', html: '<span class="nxf-seal half a">' + seal(d.id) + '</span><span class="nxf-seal half b">' + seal(d.id) + '</span>'};
    }}
  };
  // концентрация, вдохновение, истощение: нынешний рисунок + печать своего цвета со значком; снято — печать раскалывается
  function status(old, icon, color, off) {
    return {dur: off ? 2000 : 2400, old: old, build: function () {
      var s = (window.ic && window.ic(icon)) || '<b>!</b>';
      return {style: '--ic:' + color, html: off ? '<span class="nxf-seal half a">' + s + '</span><span class="nxf-seal half b">' + s + '</span>' : '<span class="nxf-seal">' + s + '</span><i class="nxf-ring"></i>'};
    }};
  }
  NC['exh-on'] = status('exh-on', 'u-exhaustion', '#b0835a'); NC['exh-off'] = status('exh-off', 'u-exhaustion', '#b0835a', true);
  NC['conc-start'] = status('conc-start', 'u-concentration', 'var(--secret)'); NC['conc-lost'] = status('conc-lost', 'u-concentration', 'var(--secret)', true);
  NC.inspiration = status('inspiration', 'u-magic', 'var(--accent2)'); NC['insp-spend'] = status('insp-spend', 'u-magic', 'var(--accent2)', true);

  /* спасброски от смерти и «Стабилен»: та же линия пульса, что при падении; кружки — в правом верхнем углу, новый загорается.
     Остальное — печать в углу, как у состояний: спасбросок, натуральные 20 и 1 (кость), крит, сопротивление, иммунитет,
     удержанная концентрация, истощение 5. Где нынешний рисунок понятен — он остаётся, печать добавляется к нему. */
  var SOFT = 'l4-3 4 3h6l5-10 6 18 5-8', JOLT = 'l3-7 3 13 3-11 3 8 3-3';
  function pips(s, f, okNew, noNew) {
    function row(n, cls, fresh) {
      var out = '';
      for (var i = 0; i < 3; i++) {
        var k = fresh.indexOf(i);
        out += '<i class="' + cls + (i < n ? ' on' : '') + (k >= 0 ? ' new' : '') + '"' + (k >= 0 ? ' style="--d:' + (.45 + k * .5).toFixed(2) + 's"' : '') + '></i>';
      }
      return out;
    }
    return '<span class="nxf-pips">' + row(s, 'ok', okNew || []) + '<b></b>' + row(f, 'no', noNew || []) + '</span>';
  }
  function mark(kind) {             // галочка / крестик для печати спасброска
    return kind === 'ok' ? '<svg class="ic" viewBox="0 0 24 24"><path d="M5 12.5l4.5 4.5L19 7.5" fill="none" stroke="currentColor" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round"/></svg>'
      : '<svg class="ic" viewBox="0 0 24 24"><path d="M6.5 6.5l11 11M17.5 6.5l-11 11" fill="none" stroke="currentColor" stroke-width="3.2" stroke-linecap="round"/></svg>';
  }
  function stamp(color, inner, cls, side) {        // side — печать над портретом: справа вверху у урона стоит число
    var at = side ? ' side' : '';
    return {style: '--ic:' + color, html: '<span class="nxf-seal' + (cls ? ' ' + cls : '') + at + '">' + inner + '</span><i class="nxf-ring' + at + '"></i>'};
  }
  function split(color, inner) { return {style: '--ic:' + color, html: '<span class="nxf-seal half a">' + inner + '</span><span class="nxf-seal half b">' + inner + '</span>'}; }
  function icon(id) { return (window.ic && window.ic(id)) || '<b>!</b>'; }
  NC['death-ok'] = {dur: 2300, build: function (d) {
    var s = d.s || 1;
    return {html: '<span class="nxf-cold soft"></span>' + ecg('save', 'M0 22h120' + SOFT + 'h150') + pips(s, d.f || 0, [s - 1]) +
      H.label('Спасбросок от смерти: успех', 'var(--green)', 2.3), sound: 'death-ok'};
  }};
  NC['death-fail'] = {dur: 2300, build: function (d) {
    var f = d.f || 1;
    return {html: '<span class="nxf-cold"></span>' + ecg('jolt', 'M0 22h120' + JOLT + 'h165') + pips(d.s || 0, f, [], [f - 1]) +
      H.label('Спасбросок от смерти: провал', 'var(--red)', 2.3), host: 'fx-shake', sound: 'death-fail'};
  }};
  NC['death-crit-fail'] = {dur: 2600, build: function (d) {
    var f = Math.max(2, d.f || 2);
    return {html: '<span class="nxf-cold"></span>' + ecg('jolt two', 'M0 22h80' + JOLT + 'h60' + JOLT + 'h115') + pips(d.s || 0, f, [], [f - 2, f - 1]) +
      H.label('Натуральная 1: два провала', 'var(--red)', 2.6), host: 'fx-shake', sound: 'death-fail'};
  }};
  NC['death-crit'] = {dur: 2600, build: function () {
    return {html: '<span class="nxf-warm"></span>' + ecg('rise gold', 'M0 22h40' + BEAT + 'h20' + BEAT + 'h20' + BEAT + 'h20' + BEAT + 'h40') +
      H.label('Натуральная 20: встаёт с 1 хитом', 'var(--accent2)', 2.6), host: 'fx-lift', sound: 'rise'};
  }};
  NC.stable = {dur: 2800, build: function () {
    var b = stamp('var(--blue)', icon('u-heart'));
    b.html = ecg('calm', 'M0 22h46' + SOFT + 'h64' + SOFT + 'h64' + SOFT + 'h36') + b.html + H.label('Стабилен · 1 хит через 1к4 ч', 'var(--blue)', 2.8);
    b.sound = 'stable';
    return b;
  }};
  NC['save-ok'] = {dur: 2200, build: function () { var b = stamp('var(--green)', mark('ok')); b.html += H.label('Спасбросок выдержан', 'var(--green)', 2.2); b.sound = 'save-ok'; return b; }};
  NC['save-fail'] = {dur: 2200, build: function () {
    var b = split('var(--red)', mark('no')); b.html = '<span class="nxf-seal hit">' + mark('no') + '</span>' + b.html + H.label('Спасбросок провален', 'var(--red)', 2.2);
    b.host = 'fx-nudge'; b.sound = 'save-fail'; return b;
  }};
  // натуральные 20 и 1 — как было: кость по центру карточки, только видно лучше: грань кости сплошная (текст карточки под ней
  // не просвечивает), под костью затемнение, цифра крупнее и с обводкой, кость держится дольше
  function die(n, cls, crack) { return '<span class="nxf-scrim"></span><span class="fxc-d20 nxf-d20 ' + cls + '">' + H.ICON.d20(n, crack) + '</span>'; }
  NC.nat20 = {dur: 2400, build: function () {
    return {html: '<span class="fxc-rays nxf-d20rays"></span>' + die(20, 'crit') + H.center(H.burst('fx-p fxc-glint', 12, 90, '--d:.45s;')) +
      H.label('Натуральная 20!', 'var(--accent2)', 2.4), host: 'fx-lift', sound: 'crit'};
  }};
  NC.nat1 = {dur: 2400, build: function () {
    return {html: die(1, 'fumble', true) + H.times(3, function (i) { return '<i class="fxc-dust" style="left:' + (30 + i * 15) + '%;--dx:' + H.px((i - 1) * 25) + ';--d:.5s"></i>'; }) +
      H.label('Натуральная 1', 'var(--muted)', 2.4), host: 'fx-nudge', sound: 'fumble'};
  }};
  NC.crit = {dur: 2400, old: 'damage', build: function () { return stamp('#e9b949', '<b class="nxf-word">крит</b>', 'gold', true); }};
  NC.resist = {dur: 2400, old: 'damage', build: function () { return stamp('#d9803a', '<b class="nxf-word big">½</b>', '', true); }};
  NC.immune = {dur: 2400, old: 'blocked', build: function () { var b = stamp('#c9d2e0', icon('u-shield'), 'hold', true); b.html += '<i class="nxf-ring two side"></i>'; return b; }};
  NC['conc-held'] = {dur: 2400, old: 'conc-held', build: function () { return stamp('var(--secret)', icon('u-concentration'), 'hold'); }};
  FX.cardNext = function (el, name, data) {
    var c = NC[name];
    if (!el || !c) return null;
    data = data || {};
    if (c.old) FX.card(el, c.old, Object.assign({}, data, data.id ? {name: condName(data)} : {}));     // старый рисунок со своим звуком
    var b = c.build(data), layer = document.createElement('span');
    el.classList.add('fx-host');
    layer.className = 'fxc nxf nxf-' + name; layer.setAttribute('aria-hidden', 'true');
    if (b.style) layer.style.cssText = b.style;
    layer.innerHTML = b.html;
    el.appendChild(layer);
    if (b.host) { el.classList.remove(b.host); void el.offsetWidth; el.classList.add(b.host); }
    if (FX.speed !== 1) layer.getAnimations({subtree: true}).forEach(function (a) { a.playbackRate = FX.speed; });
    if (!data.silent && b.sound) H.sound(b.sound, true);
    setTimeout(function () { layer.remove(); if (b.host) el.classList.remove(b.host); }, H.reduced() ? 1800 : H.ms(c.dur + 100));
    return layer;
  };

  /* ---------- кромка экрана у владельца героя ----------
     FX.edgeNext(kind, text): hurt — удар (края размываются и краснеют, два толчка), down — темнеет в глазах,
     heal — края экрана тепло светятся, по ним мерцают искры; warn — янтарное предупреждение с надписью */
  function edgeSpot() {             // случайная точка у края экрана
    var s = Math.floor(rnd(0, 4)), a = rnd(3, 97).toFixed(1), b = rnd(1.5, 6).toFixed(1);
    return s === 0 ? 'left:' + a + '%;top:' + b + '%' : s === 1 ? 'left:' + a + '%;top:' + (100 - b) + '%' : s === 2 ? 'left:' + b + '%;top:' + a + '%' : 'left:' + (100 - b) + '%;top:' + a + '%';
  }
  FX.edgeNext = function (kind, text) {
    document.querySelectorAll('.nxg').forEach(function (x) { x.remove(); });
    var el = document.createElement('div'), life = {hurt: 1500, down: 4600, heal: 2700, warn: 4200}[kind] || 2000;
    el.className = 'nxg nxg-' + kind; el.setAttribute('aria-hidden', 'true');
    el.innerHTML = '<i class="nxg-blur"></i><i class="nxg-tint"></i>' +
      (kind === 'heal' ? times(22, function () {
        return '<i class="nxg-mote" style="' + edgeSpot() + ';--s:' + px(rnd(3, 6)) + ';--d:' + rnd(.15, 1.4).toFixed(2) + 's;--dx:' + px(rnd(-10, 10)) + ';--dy:' + px(rnd(-10, 10)) + '"></i>';
      }) : '') + (text ? '<b>' + esc(text) + '</b>' : '');
    document.body.appendChild(el);
    if (FX.speed !== 1) el.getAnimations({subtree: true}).forEach(function (a) { a.playbackRate = FX.speed; });
    setTimeout(function () { el.remove(); }, H.reduced() ? 1900 : H.ms(life));
    return el;
  };

  /* ---------- раздаточный материал: письмо в конверте или набросок на булавке ---------- */
  var SKETCH = ['M14 152q40-8 80-3t70-2 62 2', 'M30 151q50-52 96-47 60 6 92 45', 'M104 107l4-63M140 107l-4-63', 'M102 44h40M102 44v-9h8v6h8v-6h8v6h8v-6h8v9',
    'M119 64q3-7 6 0v9h-6z', 'M116 107V94q6-9 12 0v13', 'M122 109q-6 16 10 24t44 17', 'M176 149v-16q10-13 20 0v16M171 133h30',
    'M52 149v-9M45 140l7-15 7 15zM70 150v-8M64 142l6-13 6 13z', 'M60 42q5-5 9 0 4-5 9 0M86 27q4-4 7 0 3-4 7 0', 'M196 24a10 10 0 1 0 .1 0'];
  var HATCH = ['M110 60l8 8M110 73l10 10M111 87l10 10M128 79l6 6', 'M40 150l10-12M150 128l12-10M205 142l10-8'];
  FX.SCENES['next-handout'] = {dur: 6400, read: true, sound: 'message', build: function (d) {
    var kick = '<div class="nxh-kicker">Раздаточный материал</div>', title = d.title || 'Раздаточный материал';
    if (d.kind === 'sketch' || d.img) {
      var art = d.img ? '<img class="nxh-img" src="' + esc(d.img) + '" alt="">' :
        '<svg class="nxh-draw" viewBox="0 0 240 172" aria-hidden="true"><path class="wash" d="M30 151q50-52 96-47 60 6 92 45zM104 107l4-63h28l4 63z"/>' +
        SKETCH.map(function (p, i) { return '<path pathLength="1" style="--i:' + i + '" d="' + p + '"/>'; }).join('') +
        HATCH.map(function (p, i) { return '<path class="h" pathLength="1" style="--i:' + (SKETCH.length + i) + '" d="' + p + '"/>'; }).join('') + '</svg>';
      return {cls: 'fxs-nx-hand', html: '<div class="fxs-center nxh-col">' + kick + '<div class="nxh-board"><div class="nxh-sk">' + art +
        '<div class="fxs-title nxh-cap">' + esc(title) + '</div><i class="nxh-pin"></i></div></div></div>'};
    }
    var crumbs = times(7, function () { return '<i class="nxh-crumb" style="--s:' + px(rnd(3, 6)) + ';--dx:' + px(rnd(-46, 46)) + ';--dy:' + px(rnd(20, 70)) + '"></i>'; });
    return {cls: 'fxs-nx-hand', html: '<div class="fxs-center nxh-col">' + kick + '<div class="nxh-stage">' +
      '<div class="nxh-env"><i class="nxh-in"></i><i class="nxh-sheet"></i><i class="nxh-pocket"></i><i class="nxh-bottom"></i><i class="nxh-flap"></i>' + crumbs +
      '<span class="nxh-seal"><i>✦</i><i>✦</i></span></div>' +
      '<div class="nxh-paper"><div class="fxs-title nxh-title">' + esc(title) + '</div>' + (d.text ? '<p class="nxh-text">' + esc(d.text) + '</p>' : '') +
      (d.sign ? '<p class="nxh-sign">— ' + esc(d.sign) + '</p>' : '') + '</div></div></div>'};
  }};

  /* ---------- отряд идёт по карте: путь прорисовывается, туман расходится, дни сменяются ----------
     Карта здесь условная; на сайте под путём будет карта кампании, а точки — настоящие места. */
  var ROUTE = 'M70 192C104 160 112 206 160 176S214 96 252 124S304 112 330 74', routeId = 0;
  function plural(n, a, b, c) { var m = n % 100, k = n % 10; return m > 10 && m < 20 ? c : k === 1 ? a : k > 1 && k < 5 ? b : c; }
  function peak(x, y, s) { return 'M' + x + ' ' + y + 'l' + 10 * s + '-' + 19 * s + ' ' + 6 * s + ' ' + 9 * s + ' ' + 5 * s + '-' + 7 * s + ' ' + 11 * s + ' ' + 17 * s; }
  function pine(x, y) { return 'M' + x + ' ' + y + 'l4-11 4 11zM' + (x + 4) + ' ' + y + 'v3.5'; }
  FX.SCENES['next-travel'] = {dur: 6600, read: true, sound: 'turn', build: function (d) {
    var days = Math.max(1, Math.round(+d.days || 1)), from = d.from || 'Лагерь', to = d.to || 'Цель пути', id = 'nxt-m' + (++routeId), i;
    var steps = d.date && d.date.length ? d.date.slice(0, 6) : [];
    if (!steps.length) for (i = 1; i <= Math.min(days, 6); i++) steps.push('День ' + i);
    var len = 2.9 / steps.length, dayHtml = steps.map(function (t, k) {
      var last = k === steps.length - 1;
      return '<span' + (last ? ' class="last"' : '') + ' style="--d:' + (k ? 1.1 + k * len : .75).toFixed(2) + 's;--len:' + (k ? len : len + .35).toFixed(2) + 's">' + esc(t) + '</span>';
    }).join('');
    var peaks = [peak(176, 78, 1), peak(204, 70, 1.25), peak(236, 80, .9), peak(96, 96, .9), peak(118, 88, 1.1), peak(286, 50, .8), peak(350, 120, .8)].join('');
    var pines = [[40, 120], [54, 128], [30, 134], [148, 226], [162, 232], [176, 224], [190, 234], [300, 180], [314, 188], [328, 178], [342, 190], [124, 40], [138, 46], [110, 48]].map(function (p) { return pine(p[0], p[1]); }).join('');
    var fog = [[52, 60, 34, 1.5], [64, 28, 40, 2.1], [84, 34, 40, 2.6], [78, 62, 34, 2.4], [44, 22, 34, 1.9]].map(function (f) {
      return '<i style="left:' + f[0] + '%;top:' + f[1] + '%;--w:' + f[2] + '%;--d:' + f[3] + 's"></i>';
    }).join('');
    return {cls: 'fxs-nx-travel', html: '<div class="fxs-center nxt-col"><div class="nxt-kicker">Отряд в пути</div><div class="nxt-map">' +
      '<svg viewBox="0 0 400 260" aria-hidden="true"><g class="nxt-ink"><rect class="thin" x="7" y="7" width="386" height="246" rx="3"/><rect class="thin" x="11" y="11" width="378" height="238" rx="2"/>' +
      '<path d="' + peaks + '"/><path class="thin" d="M190 66l-4 9M216 54l-5 12M128 74l-4 9M296 40l-3 7"/><path class="thin" d="' + pines + '"/>' +
      '<circle class="thin" cx="352" cy="216" r="17"/><path class="solid" d="M352 194l4.5 17.5L374 216l-17.5 4.5L352 238l-4.5-17.5L330 216l17.5-4.5z"/><path class="thin" d="M352 190v-6M349 183l3-5 3 5"/></g>' +
      '<path class="nxt-river" d="M300 254C282 222 304 202 284 172S246 160 234 200 206 238 196 256"/>' +
      '<mask id="' + id + '" maskUnits="userSpaceOnUse" x="0" y="0" width="400" height="260"><path class="nxt-reveal" pathLength="100" d="' + ROUTE + '"/></mask>' +
      '<path class="nxt-dash" pathLength="100" mask="url(#' + id + ')" d="' + ROUTE + '"/>' +
      '<g class="nxt-ink"><path d="M58 190v-9l7-6 7 6v9zM74 190v-7l5-4 5 4v7z"/></g><circle class="nxt-place" cx="70" cy="192" r="4"/>' +
      '<g class="nxt-ink"><path d="M316 72v-12q14-16 28 0v12M322 72v-8q8-9 16 0v8"/></g><circle class="nxt-place" cx="330" cy="74" r="4"/>' +
      '<path class="nxt-goal" d="M319 63l22 22M341 63l-22 22"/></svg>' +
      '<div class="nxt-fog">' + fog + '</div>' +
      '<svg viewBox="0 0 400 260" aria-hidden="true"><g class="nxt-token" style="offset-path:path(\'' + ROUTE + '\')"><g><path class="pl" d="M0-8V-27"/><path class="fl" d="M0-27l13 4.5-13 4.5z"/><circle class="tk" r="7.5"/></g></g></svg>' +
      '<span class="nxt-lbl" style="left:17.5%;top:79%">' + esc(from) + '</span><span class="nxt-lbl to" style="left:82.5%;top:35%">' + esc(to) + '</span>' +
      '<div class="nxt-day">' + dayHtml + '</div></div>' +
      '<div class="fxs-title">' + esc(to) + '</div><div class="fxs-sub">' + esc(d.sub || (from + ' → ' + to + ' · ' + days + ' ' + plural(days, 'день', 'дня', 'дней') + ' пути')) + '</div></div>'};
  }};

  /* ---------- журнал отряда: смена статуса записи на самой карточке ----------
     FX.journalNext(карточка .jt, статус, сразу) — open / done / failed / dropped. Сейчас статус меняется молча: страница
     перезагружается, и штамп «Выполнено» просто уже стоит. Здесь: штамп опускается на карточку с оттиском, название
     зачёркивается чернилами слева направо, ярлык статуса переворачивается. Провалено — красный штамп, карточка вздрагивает;
     отложено — карточка отодвигается и тускнеет, серый штамп проступает без удара; снова открыто — штамп отрывается, зачёркивание
     стирается. На сайте: после перезагрузки карточка, у которой сменился статус, играет это один раз (как «новые записи»). */
  var JST = {open: 'Открыто', done: 'Выполнено', failed: 'Провалено', dropped: 'Отложено'};
  function jtTitle(card) {          // текст названия — в отдельной строке, чтобы зачёркивание шло ровно по словам
    var h = card.querySelector('.jt-title h2'), t = h && h.querySelector('.nxj-tt');
    if (h && !t) { t = document.createElement('span'); t.className = 'nxj-tt'; while (h.firstChild && !(h.firstChild.classList && h.firstChild.classList.contains('jt-pin'))) t.appendChild(h.firstChild); h.insertBefore(t, h.firstChild); }
    return t;
  }
  FX.journalNext = function (card, to, now) {
    if (!card) return;
    var from = (/status-(\w+)/.exec(card.className) || [])[1] || 'open', chip = card.querySelector('.jt-status'), old = card.querySelector('.jt-stamp');
    var calm = now || H.reduced();
    jtTitle(card);
    card.classList.remove('nxj-go', 'nxj-done', 'nxj-failed', 'nxj-dropped', 'nxj-open', 'status-' + from);
    card.classList.add('status-' + to, 'nxj');
    function swap() { if (chip) { chip.className = 'jt-status st-' + to; chip.textContent = JST[to]; } }
    if (old && (to === 'open' || to !== from)) {
      if (calm) old.remove(); else { old.classList.add('nxj-lift'); setTimeout(function () { old.remove(); }, H.ms(700)); }
    }
    if (to !== 'open') {
      var st = document.createElement('span');
      st.className = 'jt-stamp nxj-stamp nxj-' + to; st.setAttribute('aria-hidden', 'true'); st.textContent = JST[to];
      card.insertBefore(st, card.firstChild);
      var head = card.querySelector('.jt-head');        // под заголовком справа — не на ярлыке статуса
      if (head) st.style.top = Math.max(8, head.offsetTop + head.offsetHeight - 6) + 'px';
    }
    if (calm) { swap(); return; }
    void card.offsetWidth;
    card.classList.add('nxj-go', 'nxj-' + to);
    if (chip) { chip.classList.add('nxj-flip'); setTimeout(swap, H.ms(to === 'open' ? 180 : 420)); }
    if (to === 'done' || to === 'failed') H.sound('stamp', true);
    setTimeout(function () { card.classList.remove('nxj-go'); if (chip) chip.classList.remove('nxj-flip'); }, H.ms(2200));
  };
})();
