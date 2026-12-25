/* Сцены за столом, которым нужны данные сайта (декабрь 2026; сервер — turntables/fx_table.py). Формат тот же, что
   в fx.js: FX.SCENES_NEXT[имя] = {dur, sound, build(d) → {cls, html}, bind}. Подключается после fx-scenes.js;
   оформление — static/fx-table.css.
     combat-start — «Бой!» на весь экран под джингл; потом мечи уменьшаются, встаёт окно инициативы и ждёт, пока впишут все;
                    дальше на том же экране — порядок ходов
     initiative   — порядок ходов отдельной сценой (у тех, кто скрыл «Бой!»)
     combat-end   — клинок в ножны и плашки итогов
     short-rest   — привал ждёт, пока все потратят кости хитов; потом на том же экране — итог
     rest-done    — итог привала отдельной сценой
     handout      — материал от Мастера: конверт с печатью или лист на булавке; за ней открывается сам материал
     travel       — отряд идёт по карте кампании: путь прорисовывается, дни сменяются
   Сеть сцены не трогают: вписанное отдают наружу — d.send(…) возвращает Promise с ответом (static/live.js), а новости
   приходят через FX.combatSync / FX.combatOrder и FX.restSync / FX.restFinish. Без d.rows и d.heroes бой и привал
   играют сами и закрываются. */
(function () {
  'use strict';
  var FX = window.FX;
  if (!FX || !FX.SCENES_NEXT || !FX.h) return;
  var H = FX.h, esc = H.esc, rnd = H.rnd, px = H.px, times = H.times, N = FX.SCENES_NEXT;
  var FAIL = 'Не удалось записать. Проверьте соединение и попробуйте ещё раз.';

  function sgn(n) { n = +n || 0; return (n < 0 ? '−' : '+') + Math.abs(n); }
  function whole(v) { return parseInt(String(v == null ? 0 : v).replace('−', '-'), 10) || 0; }
  function plural(n, a, b, c) { var m = n % 100, k = n % 10; return m > 10 && m < 20 ? c : k === 1 ? a : k > 1 && k < 5 ? b : c; }
  function side(kind) { return kind === 'enemy' ? 'enemy' : kind === 'npc' ? 'npc' : 'pc'; }
  function face(p, cls) {           // портрет или первая буква имени
    return '<i class="' + cls + '">' + (p.av ? '<img src="' + esc(p.av) + '" alt="">' : esc(String(p.name || '?').charAt(0))) + '</i>';
  }
  function chip(p) {
    return '<span class="nxc-chip ' + side(p.kind) + '" data-id="' + esc(p.id) + '">' + face(p, 'nxc-av') + '<b>' + esc(p.name) + '</b><em></em></span>';
  }
  function focus(i, after) {
    setTimeout(function () { if (i && i.isConnected && !i.disabled) i.focus({preventScroll: true}); }, H.reduced() ? 60 : H.ms(after));
  }
  function dialog(el, label) { el.setAttribute('role', 'dialog'); el.setAttribute('aria-label', label); el.removeAttribute('aria-live'); }
  function note(html) { var p = document.createElement('p'); p.className = 'nxc-mine'; p.setAttribute('role', 'status'); p.innerHTML = html; return p; }
  function speed(el) { if (FX.speed !== 1) el.getAnimations({subtree: true}).forEach(function (a) { a.playbackRate = FX.speed; }); }

  // плашки участников и счётчик «вписали 2 из 5»: общие у боя и привала
  function roster(el, words) {
    var box = el.querySelector('.nxc-chips'), count = el.querySelector('.nxc-count');
    function all() { return [].slice.call(box.querySelectorAll('.nxc-chip')); }
    function find(id) { return all().filter(function (c) { return c.dataset.id === String(id); })[0]; }
    function say() {
      var l = all(), n = l.filter(function (c) { return c.classList.contains('done'); }).length;
      count.innerHTML = !l.length ? '' : n < l.length ? words[0] + ': <b>' + n + '</b> из ' + l.length : words[1];
    }
    function set(id, done, text) {
      var c = find(id); if (!c) return false;
      var was = c.classList.contains('done');
      c.classList.toggle('done', !!done);
      c.querySelector('em').textContent = done && text != null ? text : '';
      return !!done && !was;
    }
    return {say: say, set: set, sync: function (list) {        // list: [{id, name, kind, av, done, text, form}]; form — строка уже стоит в форме Мастера
      var fresh = 0;
      all().forEach(function (c) { if (!list.some(function (p) { return String(p.id) === c.dataset.id; })) c.remove(); });
      list.forEach(function (p) {
        if (!find(p.id)) box.insertAdjacentHTML('beforeend', chip(p));
        find(p.id).classList.toggle('gmrow', !!p.form);
        if (set(p.id, p.done, p.text)) fresh++;
      });
      say();
      return fresh;
    }};
  }

  /* ---------- начало боя: клинки сшибаются, «Бой!» ждёт инициативу, затем — порядок ходов ----------
     d: {key, rows: [{id, name, kind, ini, av}], mine: [{id, name, bonus, can_enter, hero_id}], gm: [{id, name, kind, bonus}],
         order, tv, send({ini_<id>: итог, roll_<id>: кость}) → Promise<{ok, error}>, hide()} */
  function sparks() {
    return times(18, function (i) {
      return '<i class="nxc-spark" style="--r:' + (i * 20 + rnd(-6, 6)).toFixed(0) + 'deg;--k:' + rnd(.22, .62).toFixed(2) + ';--d:' + rnd(0, .08).toFixed(2) + 's;--w:' + rnd(2, 3.6).toFixed(1) + 'px"></i>';
    });
  }
  /* Звук сцены — одна из трёх записей начала боя (static/sounds/clash-1…3.mp3, выбор Мастера 17.12.2026). Какую — решает FX.take
     (static/fx-picks.js) по ключу боя: у всех экранов стола одна, от боя к бою они чередуются. Сцена начинается вместе с музыкой
     и идёт по тактам своей записи, с: hit — главный удар (мечи сходятся, --hit в fx-table.css), two — вторая фраза (мечи налегают ещё раз,
     блик по надписи, кольцо и искры), press — сильные доли дальше (мечи налегают), up — мечи и надпись уходят наверх, land — окно
     инициативы встало на место (сильная доля), dur — сколько идёт сцена без окна инициативы. Эффекты у каждой записи свои (fx):
     ember — разгон без барабанов: зарево разгорается ровно, на долях — кольца и взлетающие угли;
     drum  — долгая барабанная дробь: на каждом ударе (beats) вздрагивают зарево и мечи, после удара камеру встряхивает на долях (и after);
     steel — удар почти сразу: мечи влетают, на долях — росчерки клинков, искры и встряска. */
  var TAKES = {
    1: {fx: 'ember', hit: 1.28, two: 3, press: [4.72, 5.58], up: 5.67, land: 6.42, dur: 7300},
    2: {fx: 'drum', hit: 3.2, two: 4.4, press: [5, 5.6], up: 5.65, land: 6.4, dur: 8600, beats: [.34, .62, 1, 1.88, 2.02, 2.22, 2.38, 2.76, 3], after: [7.02, 8]},
    3: {fx: 'steel', hit: .68, two: 2.36, press: [3.22, 4.08, 4.72], up: 5.05, land: 5.8, dur: 6900}
  };
  /* Первый показ сцены видеокарта готовит долго: картинка встаёт через 0,6–0,9 с, а часы анимаций уже идут. У «стали» удар
     на 0,68 с — подлёт мечей весь уходил на эту паузу, и перед ударом мелькал один кадр: огромные мечи у краёв экрана посреди
     взмаха. Запись, у которой до удара меньше RUN, ждёт (late, как у OLD), и сцена сдвигается на столько же: такты в TAKES —
     по самой записи, а мечам до удара всегда RUN, как у «углей». */
  var RUN = 1.28;
  function lead(B) {
    var s = Math.round((RUN - B.hit) * 100) / 100, o = {late: s};
    if (!(s > 0)) return B;
    function add(t) { return Math.round((t + s) * 100) / 100; }
    Object.keys(B).forEach(function (k) {
      var v = B[k];
      o[k] = k === 'dur' ? v + Math.round(s * 1000) : typeof v === 'number' ? add(v) : Array.isArray(v) ? v.map(add) : v;
    });
    return o;
  }
  Object.keys(TAKES).forEach(function (n) { TAKES[n] = lead(TAKES[n]); });
  // прежние версии звука («Старая», «Ранняя», варианты лаборатории): короткий удар на 0,6 с от начала звука — звук ждём до 1,38 с,
  // сцена — по тактам прежнего battle.mp3 (вторая фраза и сильная доля — в fx-table.css)
  var OLD = {hit: 1.98, two: 4.35, press: [5.25], up: 5.95, land: 6.7, dur: 7300, late: 1.38};
  function beat(d) { var n = FX.take ? FX.take('combat', d) : 0; return TAKES[n] || OLD; }
  function anim(list, a) { return list.map(function (t) { return a + ' ' + t + 's'; }).join(', '); }
  function fight(title, sub, B) {
    var lines = times(14, function (i) {            // чем ближе удар, тем чаще
      return '<i class="cbx-line ' + (i % 2 ? 'r' : 'l') + '" style="top:' + rnd(8, 92).toFixed(1) + '%;--w:' + rnd(18, 46).toFixed(0) + 'vw;--d:' + (.4 - 1.1 * Math.pow(Math.random(), 2)).toFixed(2) + 's;--h:' + rnd(1, 3).toFixed(1) + 'px"></i>';
    });
    var runes = times(8, function (i) {
      return '<span class="nxc-ic" style="left:' + rnd(4, 94).toFixed(1) + '%;top:' + rnd(10, 88).toFixed(1) + '%;--s:' + rnd(1.2, 3).toFixed(2) + 'rem;--r:' + Math.round(rnd(-35, 35)) + 'deg;--d:' + rnd(0, 3.4).toFixed(2) +
        's;--rd:' + rnd(3.4, 5.4).toFixed(2) + 's">' + H.rune(i) + '</span>';
    });
    var take = B !== OLD, move = take && !H.reduced(), acc = [B.two].concat(B.press), back = '', art = '', css = {};
    var embers = H.embers(10, {y: 96, up: 260, from: take ? Math.max(.1, B.hit - 1.1) : .1, delay: take ? B.hit : 1.2, c: '#ff9a3a'}) +
      H.embers(16, {y: 96, up: 340, from: take ? B.two - 1 : 2, delay: take ? B.land - .5 : 5.2, c: '#ff9a3a'});
    if (move) {                     // толчки на долях записи; при «меньше движения» их нет — остаётся итоговый кадр (fx-table.css)
      css.title = 'cbx-shine 1s ease-in-out calc(var(--hit) + .8s) both, cbx-shine 1s ease-in-out ' + B.two + 's';
    }
    if (B.fx === 'ember') {
      art = B.press.map(function (t) { return '<i class="cbx-ring" style="--d:' + t + 's"></i>'; }).join('');
      embers += acc.map(function (t) { return H.embers(7, {x: 50, spread: 16, y: 60, up: 300, size: 7, from: t, delay: t + .12, c: '#ffb45a'}); }).join('');
    } else if (B.fx === 'drum') {
      back = '<div class="cbx-pulse"' + (move ? ' style="animation:' + anim(B.beats.concat(acc, B.after), 'cbx-thump .45s ease-out') + '"' : '') + '></div>';
      if (move) {
        css.swords = anim(B.beats, 'cbx-tremble .26s ease-out');
        css.cam = 'cbx-shake .6s linear var(--hit) both, cbx-push 3.1s ease-out var(--hit) both, ' + anim(B.press.concat(B.after), 'cbx-nudge .45s linear');
      }
    } else if (B.fx === 'steel') {
      back = acc.map(function (t, i) { return '<div class="cbx-slash thin" style="--hit:' + t + 's;top:' + (40 + (i % 3) * 7) + '%;rotate:' + (i % 2 ? 15 : -19) + 'deg"></div>'; }).join('');
      art = B.press.map(function (t) { return '<div class="nxc-sparks" style="--hit:' + t + 's">' + sparks() + '</div>'; }).join('');
      if (move) css.cam = 'cbx-shake .6s linear var(--hit) both, cbx-push 3.1s ease-out var(--hit) both, ' + anim(acc, 'cbx-nudge .4s linear');
    }
    function st(k) { return css[k] ? ' style="animation:' + css[k] + '"' : ''; }
    return {cls: take ? ' cbx-take cbx-' + B.fx : '', style: '--hit:' + B.hit + 's', cam: st('cam'),
      back: '<div class="cbx-beat"></div>' + back + '<div class="cbx-dark"></div><div class="cbx-rays"></div><div class="nxc-drift">' + runes + '</div>' + lines + '<div class="cbx-slash"></div><div class="cbx-flash"></div>' +
        '<div class="nxc-embers">' + embers + '</div>',
      head: '<div class="cbx-art"' + st('art') + '><i class="cbx-ring"></i><i class="cbx-ring" style="--d:calc(var(--hit) + .1s)"></i><i class="cbx-ring" style="--d:calc(var(--hit) + .22s)"></i><i class="cbx-ring" style="--d:' + B.two + 's"></i>' + art +
        '<svg class="cbx-swords" viewBox="0 0 120 120" aria-hidden="true"' + st('swords') + '>' + H.steelDefs('cbx-steel') + H.sword('left') + H.sword('right') + '<circle class="cbx-clash" cx="60" cy="49" r="7"/></svg>' +
        '<div class="nxc-sparks">' + sparks() + '</div><div class="nxc-sparks" style="--hit:' + B.two + 's">' + sparks() + '</div></div><div class="cbx-kicker">Раунд 1</div>' +
        '<div class="cbx-title" data-t="' + esc(title) + '"><span' + st('title') + '>' + esc(title) + '</span></div><div class="cbx-sub">' + esc(sub) + '</div>'};
  }
  N['combat-start'] = {dur: 7300, sound: 'combat', soundAt: function (d) { return beat(d).late || 0; }, build: function (d) {
    var B = beat(d), f = fight(d.title || 'Бой!', d.sub || 'Бросайте инициативу', B);
    return {cls: 'fxs-nx-combat cbx cbx-long stage' + f.cls, style: f.style, dur: B.dur, html: f.back + '<div class="fxs-center nxc-col"><div class="nxc-head cbx-cam"' + f.cam + '>' + f.head + '</div></div>'};
  }};

  function iniForm(me) {
    var f = document.createElement('form');
    f.className = 'nxc-form'; f.noValidate = true;
    f.innerHTML = '<label for="nxc-d20"><b>' + esc(me.name) + '</b>: что выпало на к20?</label>' +
      '<div class="nxc-entry"><input id="nxc-d20" name="d20" type="number" min="1" max="20" step="1" inputmode="numeric" autocomplete="off">' +
      '<span class="nxc-bonus">' + sgn(whole(me.bonus)) + '</span><span class="nxc-total" aria-live="polite"></span><button type="submit" class="nxc-go">Записать</button></div>' +
      '<div class="nxc-extras"></div><p class="nxc-err" role="alert"></p>';
    return f;
  }
  var KIND = {enemy: 'враг', npc: 'НПС', pc: 'персонаж'};
  function gmRow(r) {
    return '<label class="nxc-gm-row ' + side(r.kind) + '" data-id="' + esc(r.id) + '">' + face(r, 'nxc-av') + '<span><b>' + esc(r.name) + '</b><small>' + KIND[side(r.kind)] +
      (r.bonus ? ', к20 ' + esc(r.bonus) : '') + '</small></span><input type="text" inputmode="numeric" autocomplete="off" aria-label="Инициатива: ' + esc(r.name) + '"></label>';
  }

  N['combat-hold'] = {hold: true, sound: 'combat', soundAt: function (d) { return beat(d).late || 0; }, build: function (d) {
    var mine = d.mine || [], gm = d.gm || [], enter = gm.length || mine.some(function (m) { return m.can_enter; });
    var f = fight('Бой!', mine.length ? 'Бросайте инициативу' : gm.length ? 'Впишите инициативу' : 'Ждём, пока все бросят инициативу', beat(d));
    return {cls: 'fxs-nx-combat cbx cbx-long stage' + f.cls, style: f.style, html: f.back + '<div class="fxs-center nxc-col"><div class="nxc-head cbx-cam"' + f.cam + '>' + f.head + '</div>' +
      '<div class="nxc-wait"><div class="nxc-slot"></div><div class="nxc-chips"></div><div class="nxc-count" role="status"></div>' +
      (d.tv ? '' : '<button type="button" class="nxc-hide">' + (enter ? 'Скрыть — впишу позже' : 'Скрыть') + '</button>') + '</div></div><div class="fxs-skip">' + (d.tv ? '' : 'нажмите, чтобы пропустить') + '</div>'};
  }, bind: function (el, end, d) {
    var up = 0, landed = false, after = [], deal = null, over = false, sent = {}, at = {}, open = null, list = roster(el, ['Инициативу вписали', 'Все готовы']), slot = el.querySelector('.nxc-slot'), hide = el.querySelector('.nxc-hide');
    var state = {rows: d.rows || [], mine: d.mine || [], gm: d.gm || []}, B = beat(d);
    dialog(el, 'Начало боя: инициатива');
    el.dataset.key = d.key || '';

    function mark(id, v) { sent[id] = v; at[id] = Date.now(); }
    /* Заставка доиграла (или её пропустили): мечи и надпись уменьшаются на своё место наверху, под ними встаёт окно инициативы.
       Место считаем по двум вёрсткам — .stage и без неё, а путь между ними проходят сами части. */
    function dock(skip) {
      if (up || !el.isConnected || el.classList.contains('out')) return;
      up = Date.now(); clearTimeout(timer);
      if (skip) el.getAnimations({subtree: true}).forEach(function (a) {          // недоигранное — сразу в конец
        var t = a.effect && a.effect.target;
        if (t && t.closest('.nxc-col, .cbx-line, .cbx-flash, .cbx-slash, .cbx-beat, .cbx-pulse, .cbx-dark, .cbx-rays')) try { a.finish(); } catch (e) { /* бесконечная — пусть идёт */ }
      });
      if (deal) { deal(); return; }                 // вписали заранее — окно уже не нужно
      var parts = [].slice.call(el.querySelectorAll('.cbx-art, .cbx-kicker, .cbx-title, .cbx-sub')), still = H.reduced(), T = still ? 0 : H.ms(skip ? 450 : (B.land - B.up) * 1000);
      var was = parts.map(function (p) { return p.getBoundingClientRect(); });
      el.style.setProperty('--up', T + 'ms');
      el.classList.remove('stage');
      if (!still) parts.forEach(function (p, i) {
        var a = was[i], b = p.getBoundingClientRect();
        if (a.width && b.width) p.animate([{transform: 'translate(' + px(a.left + a.width / 2 - b.left - b.width / 2) + ',' + px(a.top + a.height / 2 - b.top - b.height / 2) + ') scale(' + (a.width / b.width).toFixed(3) + ')'}, {transform: 'none'}],
          {duration: T, easing: 'cubic-bezier(.6, 0, .2, 1)'});
      });
      setTimeout(function () { landed = true; el.classList.add('landed'); after.splice(0).forEach(function (fn) { fn(); }); }, T);
    }
    function settled(fn) { if (landed) fn(); else after.push(fn); }
    var timer = setTimeout(dock, H.ms(B.up * 1000));
    el.addEventListener('click', function () { dock(true); });
    el.tabIndex = -1;
    if (!d.tv) el.focus({preventScroll: true});

    function order(o) {               // вписали все: раздаётся порядок ходов; во время заставки — сразу за ней
      if (over || !(o || []).length) return;
      over = true;
      function go() {
        if (!el.isConnected || el.classList.contains('out')) return;
        el.classList.add('go');
        setTimeout(function () {
          var box = document.createElement('div');
          box.className = 'nxc-ord fxs-nx-order';
          box.innerHTML = N.initiative.build({order: o}).html;
          el.appendChild(box);
          speed(box); FX.fitTitles(box);
          if (!deal) H.sound('turn');               // сразу за заставкой звучит её последний аккорд
          el.addEventListener('click', end);
          setTimeout(end, H.reduced() ? 4200 : H.ms(5200));
        }, H.reduced() ? 60 : H.ms(460));
      }
      if (!up) { deal = go; return; }
      settled(function () { setTimeout(go, Math.max(0, H.ms(1600) - (Date.now() - up))); });
    }

    function hero() {                 // форма своего героя; вписал одного — очередь следующего
      var next = state.mine.filter(function (m) { return m.can_enter && sent[m.id] == null; })[0];
      if (hide) hide.textContent = next ? 'Скрыть — впишу позже' : 'Скрыть';
      if (open && next && open === next.id) return;
      if (!next) {
        if (open) { slot.textContent = ''; open = null; }
        var ask = state.mine.filter(function (m) { return !m.can_enter; })[0];
        if (ask && !slot.firstChild) slot.appendChild(note('<b class="nm">' + esc(ask.name) + '</b>: бросьте к20 ' + sgn(whole(ask.bonus)) + ' и назовите результат Мастеру.'));
        return;
      }
      var f = iniForm(next), inp = f.elements.d20, err = f.querySelector('.nxc-err'), tot = f.querySelector('.nxc-total'), plus = whole(next.bonus), extra = 0;
      open = next.id;
      slot.textContent = ''; slot.appendChild(f);
      function val() { var n = Number(inp.value); return inp.value && n >= 1 && n <= 20 && Math.floor(n) === n ? n : 0; }
      function paint() { f.querySelector('.nxc-bonus').textContent = sgn(plus + extra); tot.textContent = val() ? '= ' + (val() + plus + extra) : ''; }
      settled(function () { focus(inp, 60); });
      inp.addEventListener('input', function () { err.textContent = ''; paint(); });
      if (window.RollExtras && next.hero_id) RollExtras.mount(f.querySelector('.nxc-extras'), {hero: next.hero_id, kind: 'check', key: 'init', label: 'инициатива', d1: function () { return inp; },      // «Везунчик», чужие кубики
        onSum: function (s) { extra = s; paint(); }, onD1: function (v) { inp.value = v; paint(); }});
      f.addEventListener('submit', function (e) {
        e.preventDefault();
        if (!val()) { err.textContent = 'На к20 выпадает число от 1 до 20.'; inp.focus(); return; }
        var total = val() + plus + extra, fd = {}, go = f.querySelector('.nxc-go');
        fd['ini_' + next.id] = total; fd['roll_' + next.id] = val();
        go.disabled = true;
        d.send(fd).then(function (r) {
          go.disabled = false;
          if (!r || !r.ok) { err.textContent = (r && r.error) || FAIL; return; }
          mark(next.id, total); open = null;
          slot.textContent = ''; slot.appendChild(note('Ваша инициатива — <b>' + total + '</b>' + (+fd['roll_' + next.id] === 20 ? ', натуральная 20!' : '.') + ' Ждём остальных.'));
          if (list.set(next.id, true, total)) H.sound('ping', true);
          list.say(); hero();
        });
      });
    }

    function master() {               // Мастер: враги, НПС и герои, чьи игроки не вписывают сами
      var f = slot.querySelector('.nxc-gm'), rows = state.gm.filter(function (r) { return sent[r.id] == null; });
      if (!rows.length) {
        if (f) { slot.textContent = ''; slot.appendChild(note('Всё вписано. Ждём игроков.')); }
        return;
      }
      if (!f) {
        slot.textContent = '';
        f = document.createElement('form'); f.className = 'nxc-form nxc-gm'; f.noValidate = true;
        f.innerHTML = '<p class="nxc-gm-head">Впишите итог: к20 + бонус. Когда игрок впишет сам, его строка исчезнет.</p><div class="nxc-gm-rows"></div>' +
          '<div class="nxc-gm-btns"><button type="submit" class="nxc-go">Записать</button></div><p class="nxc-err" role="alert"></p>';
        slot.appendChild(f);
        f.addEventListener('submit', function (e) {
          e.preventDefault();
          var err = f.querySelector('.nxc-err'), go = f.querySelector('.nxc-go'), fd = {}, done = [], bad = false;
          [].forEach.call(f.querySelectorAll('.nxc-gm-row'), function (r) {
            var v = r.querySelector('input').value.trim().replace('−', '-');
            if (!v) return;
            if (!/^-?\d{1,2}$/.test(v)) { bad = true; return; }
            fd['ini_' + r.dataset.id] = +v; done.push([r.dataset.id, +v]);
          });
          if (bad) { err.textContent = 'Впишите итог числом: к20 + бонус.'; return; }
          if (!done.length) { err.textContent = 'Впишите хотя бы одно число.'; return; }
          err.textContent = ''; go.disabled = true;
          d.send(fd).then(function (r) {
            go.disabled = false;
            if (!r || !r.ok) { err.textContent = (r && r.error) || FAIL; return; }
            done.forEach(function (x) { mark(x[0], x[1]); list.set(x[0], true, x[1]); });
            H.sound('ping', true); list.say(); master();
          });
        });
      }
      var box = f.querySelector('.nxc-gm-rows'), had = box.children.length;
      [].forEach.call(box.querySelectorAll('.nxc-gm-row'), function (r) { if (!rows.some(function (x) { return String(x.id) === r.dataset.id; })) r.remove(); });
      rows.forEach(function (r) { if (!box.querySelector('[data-id="' + r.id + '"]')) box.insertAdjacentHTML('beforeend', gmRow(r)); });
      if (!had) settled(function () { focus(box.querySelector('input'), 60); });
    }

    function sync(s) {
      if (over) return;
      var gm = s.gm || [];
      state = {rows: s.rows || [], mine: s.mine || [], gm: gm};
      state.rows.forEach(function (r) { if (r.ini == null && at[r.id] && Date.now() - at[r.id] > 9000) { delete sent[r.id]; delete at[r.id]; } });      // Мастер отменил запись — ждём снова
      var fresh = list.sync(state.rows.map(function (r) {
        var got = r.ini != null ? r.ini : sent[r.id];          // своё число уже записано, а опрос ещё прежний
        return {id: r.id, name: r.name, kind: r.kind, av: r.av, done: got != null, text: got, form: gm.some(function (x) { return x.id === r.id; })};
      }));
      if (fresh && s.live && up) H.sound('ping', true);
      if (d.tv) return;
      if (gm.length || slot.querySelector('.nxc-gm')) master(); else hero();
    }
    d.state = 'open';
    if (d.gone) { end(); return; }                  // пока сцена ждала очереди, бой уже кончился
    el.nxSync = function (s) { s.live = true; sync(s); }; el.nxOrder = order; el.nxGone = function () { if (!over) end(); };
    sync(state);
    function away() { if (over || d.tv) return; if (d.hide) d.hide(); end(); }
    if (hide) hide.addEventListener('click', away);
    el.addEventListener('keydown', function (e) {
      if (!up && /^(Escape|Enter| )$/.test(e.key)) { e.preventDefault(); dock(true); }
      else if (e.key === 'Escape') away();
    });
    if (d.order) order(d.order);
    if (H.reduced()) dock();
  }};
  function fighting() { var el = document.querySelector('.fxs-nx-combat.hold:not(.out)'); return el && el.nxSync ? el : null; }
  FX.combatOpen = function () { var el = fighting(); return el ? el.dataset.key : ''; };
  FX.combatSync = function (s) { var el = fighting(); if (el) el.nxSync(s); };
  FX.combatOrder = function (order) { var el = fighting(); if (!el) return false; el.nxOrder(order); return true; };
  FX.combatGone = function () { var el = fighting(); if (el) el.nxGone(); };

  /* ---------- порядок ходов: карточки по инициативе. d: {order: [{name, kind, init, av}]} ---------- */
  N.initiative = {dur: 5200, read: true, sound: 'turn', build: function (d) {
    var list = (d.order || []).slice(0, 10), more = (d.order || []).length - list.length;
    var cards = list.map(function (p, i) {
      return '<div class="nxo-card ' + side(p.kind) + (i === 0 ? ' first' : '') + '" style="--i:' + i + '"><b class="nxo-n">' + (i + 1) + '</b>' + face(p, 'nxo-av') +
        '<span class="nxo-name">' + esc(p.name || '') + '</span><span class="nxo-ini">' + (p.init == null ? '—' : esc(p.init)) + '</span></div>';
    }).join('');
    var a = list[0], b = list[1], sub = a ? 'Первым ходит <b>' + esc(a.name) + '</b>' + (b ? ', следом ' + esc(b.name) : '') : '';
    return {cls: 'fxs-nx-order', html: '<div class="fxs-bg"></div><div class="fxs-center nxo-col">' +
      '<div class="nxo-kicker">Раунд 1</div><div class="fxs-title nxo-title">Порядок ходов</div>' +
      '<div class="nxo-row">' + cards + (more > 0 ? '<div class="nxo-more" style="--i:' + list.length + '">+' + more + '</div>' : '') + '</div>' +
      (sub ? '<div class="fxs-sub nxo-sub">' + sub + '</div>' : '') + '</div>'};
  }};

  /* ---------- конец боя: клинок в ножны, плашки итогов ----------
     d: {rounds, damage, healed, kills, best: {who, n, crit}, standing, total}; чего нет — той плашки нет. Когда хиты врагов
     скрыты, игроки не получают damage и best.n: вместо урона — сколько врагов повержено, у лучшего удара — только имя */
  var EIC = {
    rounds: '<path d="M6 3h12M6 21h12M7 3c0 5 5 6 5 9s-5 4-5 9M17 3c0 5-5 6-5 9s5 4 5 9"/>',
    damage: '<path d="M14.5 17.5 3 6V3h3l11.5 11.5"/><path d="m13 19 6-6M16 16l4 4M19 21l2-2"/>',
    best: '<path d="M12 3l2.6 5.6 6 .7-4.5 4.1 1.3 6L12 16.4 6.6 19.4l1.3-6L3.4 9.3l6-.7z"/>',
    stand: '<path d="M12 3 4 6v6c0 4 3 7 8 9 5-2 8-5 8-9V6Z"/><path d="m8.5 12 2.5 2.5 4.5-5"/>',
    heal: '<path d="M12 20s-7-4.4-9-8.8C1.6 8 3.5 4.5 7 4.5c2 0 3.4 1.1 5 3 1.6-1.9 3-3 5-3 3.5 0 5.4 3.5 4 6.7C19 15.6 12 20 12 20z"/>'
  };
  function blade() {                // меч остриём вверх, 80×400: две грани, дол, гарда, рукоять с оплёткой, навершие
    return '<svg class="nx-sword" viewBox="0 0 80 400" aria-hidden="true"><polygon class="b1" points="40,3 28,46 28,300 40,300"/><polygon class="b2" points="40,3 52,46 52,300 40,300"/>' +
      '<line class="fl" x1="40" y1="58" x2="40" y2="284"/><line class="gl" x1="33" y1="294" x2="33" y2="30"/>' +
      '<path class="gd" d="M4 300q0-6 7-6h58q7 0 7 6v4q0 7-8 7H12q-8 0-8-7z"/><rect class="gd2" x="32" y="290" width="16" height="24" rx="3"/>' +
      '<rect class="gr" x="33" y="313" width="14" height="54" rx="3"/><path class="wr" d="M33 324l14-7M33 336l14-7M33 348l14-7M33 360l14-7"/>' +
      '<circle class="pm" cx="40" cy="379" r="13"/><circle class="pm2" cx="40" cy="379" r="5"/></svg>';
  }
  N['combat-end'] = {dur: 5600, read: true, sound: 'combat-end', build: function (d) {
    var rows = [], best = d.best || {};
    if (d.rounds) rows.push(['rounds', 'Раундов', +d.rounds, '']);
    if (d.damage) rows.push(['damage', 'Урона нанесено', +d.damage, '']);
    else if (d.kills) rows.push(['damage', 'Врагов повержено', +d.kills, '']);
    if (d.healed) rows.push(['heal', 'Вылечено', +d.healed, '']);
    if (best.who) rows.push(best.n ? ['best', 'Лучший удар', +best.n, best.who + (best.crit ? ' (крит)' : '')] : ['best', best.crit ? 'Лучший удар — крит' : 'Лучший удар', '', best.who]);
    if (d.standing != null && d.total) rows.push(['stand', 'Устояли', +d.standing, 'из ' + d.total]);
    var plates = rows.map(function (r, i) {
      return '<div class="nxe-plate" style="--i:' + i + '"><span class="nxe-ic"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + EIC[r[0]] + '</svg></span>' +
        '<span class="nxe-k">' + r[1] + (r[3] ? '<small>' + esc(r[3]) + '</small>' : '') + '</span>' +
        (r[2] === '' ? '' : '<b class="nxe-v" style="--nxn:' + r[2] + '" role="img" aria-label="' + r[2] + '"></b>') + '</div>';
    }).join('');
    var dust = times(9, function (i) {
      return '<i class="nxe-dust" style="--dx:' + px(rnd(-46, 46)) + ';--dy:' + px(-rnd(8, 34)) + ';--s:' + px(rnd(8, 18)) + ';--d:' + (1.02 + i * .02).toFixed(2) + 's"></i>';
    });
    return {cls: 'fxs-nx-end' + (rows.length ? '' : ' bare'), html: '<div class="fxs-bg"></div><div class="nxe-motes">' + H.motes(14, {c: 'rgba(240,220,170,.7)', delay: 3}) + '</div>' +
      '<div class="fxs-center nxe-wrap"><div class="nxe-art"><div class="nxe-blade">' + blade() + '</div>' +
      '<svg class="nxe-sheath" viewBox="0 0 80 400" aria-hidden="true"><path class="lt" d="M24 96h32l-4 262q-1 30-12 38q-11-8-12-38z"/>' +
      '<path class="st" d="M40 112v276"/><path class="mt" d="M21 88h38v22H21z"/><path class="mt" d="M27 322h26l-2 38q-1 26-11 34q-10-8-11-34z"/>' +
      '<path class="mt" d="M23 196h34v12H23z"/><circle class="rv" cx="40" cy="99" r="3"/><circle class="rv" cx="40" cy="202" r="2.4"/></svg>' +
      '<i class="nxe-click"></i>' + dust + '</div><div class="nxe-info"><div class="fxs-title nxe-title">Бой окончен</div>' + (plates ? '<div class="nxe-plates">' + plates + '</div>' : '') +
      '<div class="fxs-sub">Можно перевести дух</div></div></div>'};
  }};

  /* ---------- короткий отдых: лагерь долгого отдыха, только вечер; часы отсчитывают час ---------- */
  function campWorld() {            // тот же рисунок лагеря, что у долгого отдыха
    var t = document.createElement('div'); t.innerHTML = FX.SCENES['long-rest'].build({}).html;
    var w = t.querySelector('.fxlr-world'), sp = w && w.querySelector('.fxlr-sparks');
    if (sp) sp.insertAdjacentHTML('beforeend', H.embers(16, {x: 50, spread: 2, y: 55, up: 150, size: 3.5, from: 1.4, delay: 4.2}));
    return w ? w.outerHTML : '';
  }
  function dusk(late) {
    var stars = times(16, function () {
      return '<i style="left:' + rnd(2, 98).toFixed(1) + '%;top:' + rnd(2, 30).toFixed(1) + '%;--s:' + px(rnd(1, 2.4)) + ';--d:' + (late ? 0 : rnd(2.6, 4.2)).toFixed(2) + 's"></i>';
    });
    return '<div class="nxr-sky"></div><div class="nxr-dusk"></div><div class="nxr-stars">' + stars + '</div><div class="fxlr-warm"></div><div class="fxlr-sun"></div>' + campWorld();
  }
  function camp(d, sub, panel) {
    var h0 = 60, m = /^(\d{1,2}):(\d\d)$/.exec(d.from || '');
    if (m) h0 = ((+m[1] % 12) + (+m[2]) / 60) * 30;
    var ticks = times(12, function (i) {
      return '<line class="tick' + (i % 3 ? ' s' : '') + '" x1="50" y1="' + (i % 3 ? 17 : 15) + '" x2="50" y2="' + (i % 3 ? 21 : 23) + '" transform="rotate(' + i * 30 + ' 50 50)"/>';
    });
    return dusk() + '<div class="fxs-center"><div class="nxr-watch"><svg viewBox="0 0 100 112" aria-hidden="true"><g transform="translate(0 12)">' +
      '<rect class="rim" x="44" y="-11" width="12" height="12" rx="3"/><circle class="rim" cx="50" cy="-8" r="6.5" fill="none"/><circle class="rim" cx="50" cy="50" r="48"/><circle class="face" cx="50" cy="50" r="41"/>' +
      '<circle class="arc" cx="50" cy="50" r="27" pathLength="100"/>' + ticks +
      '<line class="hh" x1="50" y1="50" x2="50" y2="29" style="--h0:' + h0.toFixed(1) + 'deg"/><line class="mh" x1="50" y1="54" x2="50" y2="17"/><circle class="pin" cx="50" cy="50" r="3.4"/></g></svg></div>' +
      '<div class="nxr-time">' + (d.from && d.to ? esc(d.from) + '<i>→</i><b>' + esc(d.to) + '</b>' : '<b>+1 час</b>') + '</div>' +
      '<div class="fxs-title">Короткий отдых</div><div class="fxs-sub">' + esc(sub) + '</div>' + (panel || '') + '</div>';
  }
  N['short-rest'] = {dur: 5200, sound: 'rest-short', build: function (d) {
    return {cls: 'fxs-long-rest fxs-nx-rest', html: camp(d, d.sub || 'Час у костра: можно потратить кости хитов')};
  }};

  /* ---------- итог привала: кости гаснут, полоса хитов набирается ----------
     d: {heroes: [{name, av, hp0, hp1, max, dice: [лечение за каждую кость], die: 'к10', у своих ещё mine: 1 и back: ['ячейка 1 круга', …]}]} */
  var DIE = '<svg viewBox="0 0 20 20" aria-hidden="true"><path d="M10 1.6l7.4 4.2v8.4L10 18.4l-7.4-4.2V5.8z"/></svg>';
  function pills(list) { return list.map(function (x) { return '<b>' + esc(x) + '</b>'; }).join(''); }
  function summary(heroes) {
    var total = 0, spent = 0, html = (heroes || []).slice(0, 8).map(function (h, i) {
      var max = Math.max(1, +h.max || 1), a = Math.max(0, Math.min(max, +h.hp0 || 0)), b = Math.max(a, Math.min(max, +h.hp1 || 0)), dice = h.dice || [], gain = b - a;
      total += gain; spent += dice.length;
      return '<div class="nxq-row' + (gain ? '' : ' idle') + (h.mine ? ' mine' : '') + '" style="--i:' + i + ';--p0:' + (a / max * 100).toFixed(1) + ';--p1:' + (b / max * 100).toFixed(1) + '">' +
        face(h, 'nxq-av') + '<span class="nxq-name">' + esc(h.name || '') + '</span>' +
        '<span class="nxq-dice">' + (dice.length ? dice.slice(0, 8).map(function (v, k) { return '<i style="--k:' + k + '">' + DIE + '</i>'; }).join('') + '<small>' + esc(h.die || '') + '</small>' : '<small>без костей хитов</small>') + '</span>' +
        '<span class="nxq-bar"><i class="gain"></i><i class="base"></i></span>' +
        '<span class="nxq-hp"><b class="nxq-v" style="--n0:' + a + ';--nxn:' + b + '"></b> / ' + max + '</span><b class="nxq-plus">' + (gain ? '+' + gain : '') + '</b>' +
        ((h.back || []).length ? '<span class="nxq-res">Вернулось ' + pills(h.back) + '</span>' : '') + '</div>';
    }).join('');
    return '<div class="nxq-kicker">Прошёл час</div><div class="fxs-title">Привал окончен</div><div class="nxq-rows">' + html + '</div><div class="fxs-sub">' +
      (total ? 'Отряд восстановил ' + total + ' ' + plural(total, 'хит', 'хита', 'хитов') : spent ? 'Хиты и так были полны' : 'Кости хитов никто не тратил') + '</div>';
  }
  N['rest-done'] = {dur: 7200, read: true, sound: 'heal', build: function (d) {
    return {cls: 'fxs-long-rest fxs-nx-rest nxr-late', html: dusk(true) + '<div class="fxs-center nxq-col">' + summary(d.heroes) + '</div>'};
  }};

  /* ---------- долгий отдых прерван: тот же лагерь глубокой ночью, костёр гаснет ---------- */
  N['rest-broken'] = {dur: 4400, sound: 'death-fail', build: function (d) {
    var stars = times(34, function () {
      return '<i style="left:' + rnd(2, 98).toFixed(1) + '%;top:' + rnd(2, 44).toFixed(1) + '%;--s:' + px(rnd(1, 2.6)) + ';--d:' + rnd(0, .5).toFixed(2) + 's"></i>';
    });
    return {cls: 'fxs-long-rest fxs-nx-rest nxr-broken', html: '<div class="fxlr-sky"></div><div class="nxr-stars">' + stars + '</div><i class="nxr-moon"></i>' + campWorld() + '<div class="fxs-center"><div class="fxs-title">Отдых прерван</div><div class="fxs-sub">' +
      esc(d.sub || 'Силы не восстановились') + '</div></div>'};
  }};

  /* ---------- короткий отдых, который ждёт всех ----------
     d: {key, from, to, heroes: [{id, name, av, done, а у своих ещё die, con, left, min, url, rec — какие ячейки можно вернуть}], gm, tv,
         send(герой, {action: 'spend', value} | {slots: '1,2'} | {action: 'done'}) → Promise<{ok, heal, left, error}>, close() → Promise<{ok}>}
     Игрок тратит кости здесь же; закончили все или Мастер завершил — FX.restFinish с итогом. */
  N['rest-hold'] = {hold: true, sound: 'rest-short', build: function (d) {
    var mine = (d.heroes || []).some(function (h) { return h.url && !h.done; }), rec = (d.heroes || []).some(function (h) { return h.rec && !h.done; });
    return {cls: 'fxs-long-rest fxs-nx-rest nxw-hold' + (rec ? ' has-rec' : ''), html: camp(d, rec ? 'Час у костра: кости хитов и ячейки' : mine ? 'Час у костра: потратьте кости хитов' : 'Час у костра: герои тратят кости хитов',
      '<div class="nxc-wait nxw-wait"><div class="nxc-slot"></div><div class="nxc-chips"></div><div class="nxc-count" role="status"></div>' +
      (d.gm ? '<button type="button" class="nxc-go nxw-end">Завершить привал</button>' : '') +
      (d.tv ? '' : '<button type="button" class="nxc-hide">' + (mine ? 'Скрыть — потрачу позже' : 'Скрыть') + '</button>') + '</div>')};
  }, bind: function (el, end, d) {
    var over = false, heroes = d.heroes || [], list = roster(el, ['Закончили отдых', 'Все отдохнули']), slot = el.querySelector('.nxc-slot'), open = 0, ended = {}, kitSync = null, recSync = null, workSync = null;
    dialog(el, 'Короткий отдых');
    el.dataset.key = d.key || '';
    function finish(result) {
      if (over) return;
      over = true;
      el.classList.add('go');
      setTimeout(function () {
        if (!el.isConnected || el.classList.contains('out')) return;
        var box = document.createElement('div');
        box.className = 'fxs-center nxq-col nxw-sum'; box.innerHTML = summary(result);
        el.classList.add('nxr-late'); el.scrollTop = 0;
        el.appendChild(box);
        speed(box);
        H.sound('heal');
        el.addEventListener('click', end);
        setTimeout(end, H.reduced() ? 5200 : H.ms(7200));
      }, H.reduced() ? 60 : H.ms(460));
    }
    function spend(h) {               // форма своего героя: кость за костью, потом «Хватит»
      if (!h) return;
      var first = !slot.firstChild, die = +h.die || 8, con = whole(h.con), left = +h.left || 0, spent = [], pools = h.pools || null, kits = h.kits || null, food = h.food || null, f = document.createElement('form');
      var me = {name: h.name, die: die, con: con, left: left, spent: spent}, who = me;        // кому кость: герою или его напарнику (turntables/sidekicks.py)
      open = h.id;
      f.className = 'nxc-form nxw-form'; f.noValidate = true;
      f.innerHTML = '<div class="nxw-kit nxw-pals"></div><label for="nxw-d"><b>' + esc(h.name) + '</b>: кость хитов <span class="nxw-kind">к' + die + '</span> <span class="nxw-left"></span></label>' +
        '<div class="nxw-kit nxw-pools"></div><div class="nxw-kit nxw-heal"></div><div class="nxc-entry"><input id="nxw-d" name="d" type="number" min="1" max="' + die + '" step="1" inputmode="numeric" autocomplete="off">' +
        '<span class="nxc-bonus">' + sgn(con) + '</span><span class="nxc-total" aria-live="polite"></span><button type="submit" class="nxc-go">Потратить</button></div>' +
        '<p class="nxc-err" role="alert"></p><div class="nxw-spent" role="status"></div><div class="nxw-food"></div><div class="nxw-rec"></div><div class="nxw-work"></div><button type="button" class="nxw-done">Хватит, отдыхаю</button>';
      slot.textContent = ''; slot.appendChild(f);
      var inp = f.elements.d, go = f.querySelector('.nxc-go'), done = f.querySelector('.nxw-done'), err = f.querySelector('.nxc-err'), tot = f.querySelector('.nxc-total');
      function val() { var n = Number(inp.value); return inp.value && n >= 1 && n <= die && Math.floor(n) === n ? n : 0; }
      function paint() {
        f.querySelector('.nxw-left').textContent = left > 0 ? '· осталось ' + left : '· кончились';
        f.querySelector('.nxw-spent').innerHTML = spent.map(function (v) { return '<span class="nxw-die">' + DIE + '<b>+' + v + '</b></span>'; }).join('');
        inp.disabled = go.disabled = left <= 0 || who === me && !!(kits && !kits.length);
      }
      if ((h.pals || []).length) {
        f.querySelector('.nxw-pals').innerHTML = [me].concat(h.pals).map(function (p, i) {
          return '<label class="nxw-kc"><input type="radio" name="who" value="' + i + '"' + (i ? '' : ' checked') + '><b>' + esc(p.name) + '</b></label>';
        }).join('');
        f.querySelector('.nxw-pals').addEventListener('change', function (e) {
          who.die = die; who.left = left;
          who = +e.target.value ? h.pals[+e.target.value - 1] : me;
          die = +who.die || 8; con = whole(who.con); left = +who.left || 0; spent = who.spent = who.spent || [];
          f.querySelector('label[for=nxw-d] b').textContent = who.name; f.querySelector('.nxw-kind').textContent = 'к' + die; f.querySelector('.nxc-bonus').textContent = sgn(con);
          inp.max = die; inp.value = ''; tot.textContent = ''; err.textContent = '';
          ['.nxw-pools', '.nxw-heal', '.nxw-food', '.nxw-rec', '.nxw-work'].forEach(function (s) { f.querySelector(s).hidden = who !== me; });
          paint(); inp.focus();
        });
      }
      // мультикласс: кости хитов разных видов — какую бросить, решает игрок
      function poolPaint() {
        if (!pools) return;
        var now = pools.filter(function (p) { return p.die === die && p.left > 0; })[0] || pools.filter(function (p) { return p.left > 0; })[0];
        if (now) { die = now.die; inp.max = die; f.querySelector('.nxw-kind').textContent = 'к' + die; }
        f.querySelector('.nxw-pools').innerHTML = pools.map(function (p) {
          return '<label class="nxw-kc"><input type="radio" name="die" value="' + p.die + '"' + (now && p.die === die ? ' checked' : '') + (p.left ? '' : ' disabled') + '><b>к' + p.die + '</b> осталось ' + p.left + '</label>';
        }).join('');
      }
      f.querySelector('.nxw-pools').addEventListener('change', function (e) { die = +e.target.value; poolPaint(); err.textContent = ''; inp.value = ''; tot.textContent = ''; inp.focus(); });
      // хоумрул «Кости хитов — только с набором целителя»: перед первой костью — чей заряд
      function kitPaint() {
        var box = f.querySelector('.nxw-heal'), was = box.querySelector('input:checked'), pick = was && +was.value;
        if (kits && kits.length && !kits.some(function (k) { return k.id === pick; })) pick = kits[0].id;
        box.innerHTML = !kits ? '' : !kits.length ? '<p>В отряде нет набора целителя с зарядами: кости хитов не потратить.</p>' :
          '<span class="nxw-kt">Заряд набора целителя</span>' + kits.map(function (k) {
            return '<label class="nxw-kc"><input type="radio" name="kit" value="' + k.id + '"' + (k.id === pick ? ' checked' : '') + '><b>' + esc(k.n) + '</b> ' + k.left + '</label>';
          }).join('');
      }
      // «Особая еда» повара (turntables/feat_dice.py): после первой кости — ещё 1к8 хитов, раз за отдых
      function foodPaint() {
        var box = f.querySelector('.nxw-food');
        if (!food) { box.innerHTML = ''; return; }
        if (box.firstChild) return;
        box.innerHTML = '<label for="nxw-f">' + esc(food.name) + ' (' + esc(food.who) + '): выпало на к' + food.die + '</label><div class="nxc-entry"><input id="nxw-f" type="number" min="1" max="' + food.die +
          '" step="1" inputmode="numeric" autocomplete="off"><button type="button" class="nxw-eat">Поесть</button></div>';
        var fi = box.querySelector('input'), eat = box.querySelector('button');
        fi.addEventListener('input', function () { err.textContent = ''; });
        fi.addEventListener('keydown', function (e) { if (e.key === 'Enter') { e.preventDefault(); eat.click(); } });
        eat.addEventListener('click', function () {
          var n = Number(fi.value);
          if (!(n >= 1 && n <= food.die && Math.floor(n) === n)) { err.textContent = 'На к' + food.die + ' выпадает число от 1 до ' + food.die + '.'; fi.focus(); return; }
          eat.disabled = true;
          d.send(h, {action: 'food', value: n}).then(function (r) {
            eat.disabled = false;
            if (!r || !r.ok) { err.textContent = (r && r.error) || FAIL; return; }
            spent.push(r.heal); food = null; foodPaint(); H.sound('heal', true); paint(); done.focus();
          });
        });
      }
      // «Магическое восстановление» волшебника, «Естественное» — друида Круга Земли (turntables/resources_plus.py): раз в день вернуть ячейки
      var rec = h.rec || null, picked = [], rbox = f.querySelector('.nxw-rec');
      function recSum() { return picked.reduce(function (s, x) { return s + x.lvl; }, 0); }
      function recPaint() {
        picked = [];
        if (!rec) { rbox.innerHTML = ''; return; }
        var chips = rec.slots.map(function (x) { return times(x[1], function (i) { return '<button type="button" class="nxw-rc" data-l="' + x[0] + '" data-i="' + i + '" aria-pressed="false"><i></i>' + x[0] + ' круг</button>'; }); }).join('');
        rbox.innerHTML = '<h4>' + esc(rec.name) + '</h4><p>Раз в день. Выбрано кругов: <b aria-live="polite">0</b> из ' + rec.limit + '</p><div class="nxw-rcs' + (rec.slots.reduce(function (s, x) { return s + x[1]; }, 0) > 9 ? ' many' : '') + '">' + chips +
          '</div><p class="nxw-rerr" role="alert"></p><button type="button" class="nxw-rgo">Вернуть ячейки</button>';
        recMark();
      }
      function recMark() {
        var sum = recSum();
        rbox.querySelector('p b').textContent = sum;
        rbox.querySelectorAll('.nxw-rc').forEach(function (b) {
          var on = picked.some(function (x) { return x.el === b; });
          b.setAttribute('aria-pressed', on);
          b.disabled = !on && sum + +b.dataset.l > rec.limit;
        });
      }
      rbox.addEventListener('click', function (e) {
        var b = e.target.closest('button'), say = rbox.querySelector('.nxw-rerr');
        if (!b || !rec) return;
        say.textContent = '';
        if (b.dataset.l) {
          if (picked.some(function (x) { return x.el === b; })) picked = picked.filter(function (x) { return x.el !== b; }); else picked.push({el: b, lvl: +b.dataset.l});
          recMark(); return;
        }
        if (!picked.length) { say.textContent = 'Отметьте ячейки.'; return; }
        b.disabled = true;
        d.send(h, {slots: picked.map(function (x) { return x.lvl; }).join(','), res: rec.res}).then(function (r) {
          b.disabled = false;
          if (!r || !r.ok) { say.textContent = (r && r.error) || FAIL; return; }
          var got = '<p class="nxq-res">Вернулось ' + pills(r.back || []) + '</p>';
          rec = r.rec || null; picked = [];          // волшебник-друид: следом второе восстановление
          if (rec) { recPaint(); rbox.insertAdjacentHTML('afterbegin', got); } else { recSync = null; rbox.innerHTML = got; }
          H.sound('heal', true);
          (inp.disabled ? done : inp).focus();
        });
      });
      recSync = function (now) { if (picked.length || JSON.stringify(now) === JSON.stringify(rec)) return; rec = now; recPaint(); };
      recPaint();
      foodPaint();
      // «Чем заняться на привале» (turntables/tool_works.py): еда повара, ловушка, стрелы
      var work = h.work || null, wbox = f.querySelector('.nxw-work');
      workSync = function (now) { if (JSON.stringify(now) === JSON.stringify(work) && wbox.firstChild) return; work = now; wbox.innerHTML = work && window.ToolWork ? window.ToolWork.html(work, 'rest' + h.id) : ''; };
      if (work) workSync(work);
      wbox.addEventListener('toolwork:done', function (e) { work = e.detail.work; if (e.detail.heal) { me.spent.push(e.detail.heal); H.sound('heal', true); paint(); } });
      kitSync = function (now) { if (me.spent.length || JSON.stringify(now) === JSON.stringify(kits)) return; kits = now; kitPaint(); paint(); };
      poolPaint(); kitPaint(); paint(); focus(inp, first ? 3900 : 60);
      inp.addEventListener('input', function () { err.textContent = ''; tot.textContent = val() ? '= +' + Math.max(who === me && +h.min || 0, 0, val() + con) : ''; });
      f.addEventListener('submit', function (e) {
        e.preventDefault();
        if (left <= 0 || go.disabled) return;
        if (!val()) { err.textContent = 'На к' + die + ' выпадает число от 1 до ' + die + '.'; inp.focus(); return; }
        go.disabled = done.disabled = true;
        if (who !== me) {
          d.send({url: who.url}, {action: 'spend', value: val()}).then(function (r) {
            go.disabled = done.disabled = false;
            if (!r || !r.ok) { err.textContent = (r && r.error) || FAIL; return; }
            spent.push(r.heal); left = r.left; inp.value = ''; tot.textContent = '';
            H.sound('heal', true); paint();
            if (left > 0) inp.focus();
          });
          return;
        }
        d.send(h, {action: 'spend', value: val(), die: pools ? die : '', kit: kits && f.elements.kit ? f.elements.kit.value : ''}).then(function (r) {
          go.disabled = done.disabled = false;
          if (!r || !r.ok) { err.textContent = (r && r.error) || FAIL; if (r && r.kits) kitSync(r.kits); return; }
          if (kits) { kits = null; kitPaint(); }
          spent.push(r.heal); (r.extra || []).forEach(function (x) { spent.push(x.heal); });
          left = r.left; if (r.pools) { pools = r.pools; poolPaint(); } inp.value = ''; tot.textContent = ''; food = r.food || null; foodPaint();
          H.sound('heal', true); paint();
          if (left > 0) inp.focus(); else done.focus();
        });
      });
      done.addEventListener('click', function () {
        if (picked.length) { rbox.querySelector('.nxw-rerr').textContent = 'Верните выбранные ячейки или снимите отметки.'; return; }
        done.disabled = go.disabled = true;
        d.send(h, {action: 'done'}).then(function (r) {
          done.disabled = false; go.disabled = inp.disabled;
          if (!r || !r.ok) { err.textContent = (r && r.error) || FAIL; return; }
          spent = me.spent;
          var sum = spent.reduce(function (s, v) { return s + v; }, 0);
          ended[h.id] = 1; open = 0;
          slot.textContent = '';
          slot.appendChild(note((spent.length ? esc(h.name) + ': восстановлено <b>' + sum + '</b> ' + plural(sum, 'хит', 'хита', 'хитов') : esc(h.name) + ' отдыхает без костей хитов') + '. Ждём остальных.'));
          if (list.set(h.id, true)) H.sound('ping', true);
          list.say(); mine();
        });
      });
    }
    function mine() { if (!d.tv && !open) spend(heroes.filter(function (h) { return h.url && !h.done && !ended[h.id]; })[0]); }
    function sync(s) {
      if (over) return;
      heroes = s.heroes || [];
      if (list.sync(heroes.map(function (h) { return {id: h.id, name: h.name, av: h.av, done: h.done || ended[h.id]}; })) && s.live) H.sound('ping', true);
      if (open && heroes.some(function (h) { return h.id === open && h.done; })) { open = 0; slot.textContent = ''; }      // закончил в обычном окне отдыха
      if (open && kitSync) heroes.forEach(function (h) { if (h.id === open) kitSync(h.kits || null); });      // заряд ушёл на другого героя
      if (open && workSync) heroes.forEach(function (h) { if (h.id === open) workSync(h.work || null); });      // отряд накормили
      if (open && recSync) heroes.forEach(function (h) { if (h.id === open) recSync(h.rec || null); });      // ячейки вернули в обычном окне отдыха
      mine();
    }
    d.state = 'open';
    if (d.gone) { end(); return; }
    el.nxSync = function (s) { sync({heroes: s.heroes, live: true}); }; el.nxEnd = finish; el.nxGone = function () { if (!over) end(); };
    sync({heroes: heroes});
    var hide = el.querySelector('.nxc-hide'), stop = el.querySelector('.nxw-end');
    if (hide) hide.addEventListener('click', end);
    if (stop) stop.addEventListener('click', function () { stop.disabled = true; d.close().then(function (r) { if (!r || !r.ok) stop.disabled = false; }); });
    el.addEventListener('keydown', function (e) { if (e.key === 'Escape' && !d.tv) end(); });
    if (d.result) finish(d.result);
  }};
  function resting() { var el = document.querySelector('.nxw-hold:not(.out)'); return el && el.nxSync ? el : null; }
  FX.restOpen = function () { var el = resting(); return el ? el.dataset.key : ''; };
  FX.restSync = function (s) { var el = resting(); if (el) el.nxSync(s); };
  FX.restFinish = function (heroes) { var el = resting(); if (!el) return false; el.nxEnd(heroes); return true; };
  FX.restGone = function () { var el = resting(); if (el) el.nxGone(); };

  /* Сверка ждущих сцен с ответом опроса (/live и /tv/state): кто вписал, кто закончил, не кончилось ли всё.
     w = {fight, camp} — данные последних сцен (их отдали в FX.scene; пока сцена в очереди, state пусто — правим данные),
     mark(ключ) — «уже показано», who({key, rows}) → {rows, mine, gm} — что вписывают с этого экрана. */
  function first(list, fn) { return (list || []).filter(fn)[0]; }
  FX.tableSync = function (w, j, mark, who) {
    var f = w.fight, c = w.camp, now, done;
    if (f && (!f.state || FX.combatOpen() === f.key)) {
      now = first(j.ini_wait, function (x) { return x.key === f.key; });
      done = first(j.fx, function (e) { return e.key === f.key + '-order'; });
      if (now) { Object.assign(f, who ? who({key: f.key, rows: now.rows}) : {rows: now.rows}); FX.combatSync({rows: f.rows, mine: f.mine, gm: f.gm}); }
      else if (done) { mark(done.key); f.order = done.data.order; FX.combatOrder(f.order); }
      else if (!f.order) { f.gone = true; FX.combatGone(); }
    }
    if (c && (!c.state || FX.restOpen() === c.key)) {
      now = first(j.rest, function (x) { return x.key === c.key; });
      done = first(j.fx, function (e) { return e.kind === 'rest-done' && e.data.rid === c.rid; });
      if (now) { c.heroes = now.heroes; FX.restSync(now); }
      else if (done) { mark(done.key); c.result = done.data.heroes; FX.restFinish(c.result); }
      else if (!c.result) { c.gone = true; FX.restGone(); }
    }
  };

  /* ---------- материал от Мастера: конверт с печатью (текст) или лист на булавке (картинка) ----------
     Короткая: сразу за ней открывается окно самого материала. d: {title, img} */
  N.handout = {dur: 2700, sound: 'handout', build: function (d) {
    var kick = '<div class="nxh-kicker">Материал от Мастера</div>', title = '<div class="fxs-title nxh-cap">' + esc(d.title || 'Раздаточный материал') + '</div>';
    if (d.img) return {cls: 'fxs-nx-hand pic', html: '<div class="fxs-center nxh-col">' + kick + '<div class="nxh-board"><div class="nxh-sk"><img class="nxh-img" src="' + esc(d.img) + '" alt="">' + title + '<i class="nxh-pin"></i></div></div></div>'};
    var crumbs = times(7, function () { return '<i class="nxh-crumb" style="--s:' + px(rnd(3, 6)) + ';--dx:' + px(rnd(-46, 46)) + ';--dy:' + px(rnd(20, 70)) + '"></i>'; });
    return {cls: 'fxs-nx-hand', html: '<div class="fxs-center nxh-col">' + kick + '<div class="nxh-env"><i class="nxh-in"></i><i class="nxh-sheet"></i><i class="nxh-pocket"></i><i class="nxh-bottom"></i><i class="nxh-flap"></i>' + crumbs +
      '<span class="nxh-seal"><i>✦</i><i>✦</i></span></div>' + title + '</div>'};
  }};

  /* ---------- отряд идёт по карте: путь прорисовывается, дни сменяются ----------
     d: {from, to, days, date: [подписи дней], src, w, h — карта кампании, a: [x, y], b: [x, y] — откуда и куда, доли картинки}.
     Кадр — кусок карты вокруг обеих точек. Без src — рисованный пергамент. */
  var MW = 400, MH = 260, INK = 'M70 192C104 160 112 206 160 176S214 96 252 124S304 112 330 74', routeId = 0;
  function peak(x, y, s) { return 'M' + x + ' ' + y + 'l' + 10 * s + '-' + 19 * s + ' ' + 6 * s + ' ' + 9 * s + ' ' + 5 * s + '-' + 7 * s + ' ' + 11 * s + ' ' + 17 * s; }
  function pine(x, y) { return 'M' + x + ' ' + y + 'l4-11 4 11zM' + (x + 4) + ' ' + y + 'v3.5'; }
  function drawn() {
    var peaks = [peak(176, 78, 1), peak(204, 70, 1.25), peak(236, 80, .9), peak(96, 96, .9), peak(118, 88, 1.1), peak(286, 50, .8), peak(350, 120, .8)].join('');
    var pines = [[40, 120], [54, 128], [30, 134], [148, 226], [162, 232], [176, 224], [190, 234], [300, 180], [314, 188], [328, 178], [342, 190], [124, 40], [138, 46], [110, 48]].map(function (p) { return pine(p[0], p[1]); }).join('');
    return {a: [70, 192], b: [330, 74], path: INK, art: '<g class="nxt-ink"><rect class="thin" x="7" y="7" width="386" height="246" rx="3"/><rect class="thin" x="11" y="11" width="378" height="238" rx="2"/>' +
      '<path d="' + peaks + '"/><path class="thin" d="' + pines + '"/><circle class="thin" cx="352" cy="216" r="17"/><path class="solid" d="M352 194l4.5 17.5L374 216l-17.5 4.5L352 238l-4.5-17.5L330 216l17.5-4.5z"/></g>' +
      '<path class="nxt-river" d="M300 254C282 222 304 202 284 172S246 160 234 200 206 238 196 256"/>'};
  }
  function real(d) {
    var w = +d.w || 1, h = +d.h || 1, ax = d.a[0] * w, ay = d.a[1] * h, bx = d.b[0] * w, by = d.b[1] * h;
    var vw = Math.min(Math.max(Math.abs(bx - ax) * 1.7, Math.abs(by - ay) * 2 * MW / MH, w * .2), Math.max(w, h * MW / MH)), vh = vw * MH / MW;
    function fit(c, v, full) { return v >= full ? (full - v) / 2 : Math.max(0, Math.min(full - v, c - v / 2)); }
    var x0 = fit((ax + bx) / 2, vw, w), y0 = fit((ay + by) / 2, vh, h), k = MW / vw;
    var A = [(ax - x0) * k, (ay - y0) * k], B = [(bx - x0) * k, (by - y0) * k], dx = B[0] - A[0], dy = B[1] - A[1];
    function at(t, off) { return (A[0] + dx * t - dy * off).toFixed(1) + ' ' + (A[1] + dy * t + dx * off).toFixed(1); }       // лёгкий изгиб: дорога не бывает прямой
    return {a: A, b: B, path: 'M' + at(0, 0) + 'C' + at(.2, .13) + ' ' + at(.36, .1) + ' ' + at(.52, 0) + 'S' + at(.8, -.12) + ' ' + at(1, 0),
      art: '<image href="' + esc(d.src) + '" x="' + (-x0 * k).toFixed(1) + '" y="' + (-y0 * k).toFixed(1) + '" width="' + (w * k).toFixed(1) + '" height="' + (h * k).toFixed(1) + '" preserveAspectRatio="none"/>' +
      (d.labels ? '<g class="nxt-words" transform="translate(' + (-x0 * k).toFixed(1) + ' ' + (-y0 * k).toFixed(1) + ') scale(' + k + ')"></g>' : '')};
  }
  function words(el, d) {                  // надписи Мастера поверх карты (static/maplabels.js): файлы нужны только этой сцене
    var g = el.querySelector('.nxt-words'); if (!g) return;
    (d.labels.js || []).reduce(function (p, src) {
      return p.then(function () { return window[/mapfonts/.test(src) ? 'MapFonts' : 'MapLabels'] || new Promise(function (ok, no) { var s = document.createElement('script'); s.src = src; s.onload = ok; s.onerror = no; document.head.appendChild(s); }); });
    }, Promise.resolve()).then(function () { MapFonts.add(d.labels.fonts); MapLabels.show(g, d.labels.rows, +d.w || 1, +d.h || 1); }).catch(function () { /* без надписей */ });
  }
  N.travel = {dur: 6200, read: true, sound: 'turn', start: words, build: function (d) {
    var m = d.src && d.a && d.b ? real(d) : drawn(), id = 'nxt-m' + (++routeId), days = Math.round(+d.days || 0), from = d.from || '', to = d.to || 'Новое место';
    var steps = (d.date || []).slice(0, 6), len = 2.9 / (steps.length || 1), dayHtml = steps.map(function (t, k) {
      var last = k === steps.length - 1;
      return '<span' + (last ? ' class="last"' : '') + ' style="--d:' + (k ? 1.1 + k * len : .75).toFixed(2) + 's;--len:' + (k ? len : len + .35).toFixed(2) + 's">' + esc(t) + '</span>';
    }).join('');
    function label(p, text, cls) {        // подпись под точкой, у нижнего края — над ней; к боковым краям не липнет
      return text ? '<span class="nxt-lbl ' + cls + '" style="left:' + Math.max(15, Math.min(85, p[0] / MW * 100)).toFixed(1) + '%;top:' + ((p[1] > MH * .8 ? p[1] - 34 : p[1] + 9) / MH * 100).toFixed(1) + '%">' + esc(text) + '</span>' : '';
    }
    var A = m.a, B = m.b, way = [days ? days + ' ' + plural(days, 'день', 'дня', 'дней') + ' пути' : '', from && from !== to ? 'из места «' + from + '»' : ''].filter(Boolean).join(', ');
    return {cls: 'fxs-nx-travel', html: '<div class="fxs-center nxt-col"><div class="nxt-kicker">Отряд в пути</div><div class="nxt-map' + (d.src ? ' real' : '') + '"><svg viewBox="0 0 400 260" aria-hidden="true">' + m.art +
      '<mask id="' + id + '" maskUnits="userSpaceOnUse" x="0" y="0" width="400" height="260"><path class="nxt-reveal" pathLength="100" d="' + m.path + '"/></mask>' +
      '<g mask="url(#' + id + ')"><path class="nxt-dash under" d="' + m.path + '"/><path class="nxt-dash" d="' + m.path + '"/></g>' +
      '<circle class="nxt-place" cx="' + A[0].toFixed(1) + '" cy="' + A[1].toFixed(1) + '" r="4"/><circle class="nxt-place" cx="' + B[0].toFixed(1) + '" cy="' + B[1].toFixed(1) + '" r="4"/>' +
      '<path class="nxt-goal" d="M' + (B[0] - 11).toFixed(1) + ' ' + (B[1] - 11).toFixed(1) + 'l22 22m0-22l-22 22"/>' +
      '<g class="nxt-token" style="offset-path:path(\'' + m.path + '\')"><g><path class="pl" d="M0-8V-27"/><path class="fl" d="M0-27l13 4.5-13 4.5z"/><circle class="tk" r="7.5"/></g></g></svg>' +
      label(A, from, '') + label(B, d.to, 'to') + (dayHtml ? '<div class="nxt-day">' + dayHtml + '</div>' : '') + '</div>' +
      '<div class="fxs-title">' + esc(to) + '</div>' + (way ? '<div class="fxs-sub">' + esc(way.charAt(0).toUpperCase() + way.slice(1)) + '</div>' : '') + '</div>'};
  }};

  // с участниками и героями от сайта «Бой!» и привал ждут людей, без них — короткая сцена
  var sceneWas = FX.scene;
  FX.scene = function (name, data) {
    if (name === 'combat-start' && data && data.rows && FX.sceneVersion(name) === 'new') name = 'combat-hold';
    if (name === 'short-rest' && data && (data.heroes || []).length && FX.sceneVersion(name) === 'new') name = 'rest-hold';
    return sceneWas.call(FX, name, data);
  };
})();
