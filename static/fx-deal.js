/* Делёж добычи — сцена «Добыча распределена» на весь экран (новая версия; прежняя — FX.SCENES['loot-distributed'] в static/fx.js).
   Событие пишет app.py (loot_deal_action), когда делёж завершён: heroes [{n, img, coins, items: [{n, q, r}]}], forced (завершил
   Мастер), exchanged (с разменом), total_coins, sub. Без heroes (старое событие) играет прежняя короткая сцена.
   Ход: ведомость разворачивается, строки проступают чернилами → каждый герой ставит сургучную печать своего цвета (если делёж
   завершил Мастер — одна его печать) → вещи и монеты слетают с ведомости к медальонам героев → штамп «Отряд согласен», итог.
   Сцена держится, пока её не закроют нажатием (как сундук с картами); на телевизоре закрывается сама. Нажатие во время сцены —
   сразу итог. Без движения — сразу итог, без полётов. Подключается после fx.js (templates/base.html, tv.html, лаборатория).
   Игроку /live присылает mine — номера его героев (turntables/fx_table.py): у него своя квитанция «Ваша доля» крупно, только его
   печать и его медальон, а внизу после итога — что досталось остальным. Мастер и телевизор видят общую ведомость. */
(function () {
  'use strict';
  var FX = window.FX; if (!FX || !FX.SCENES_NEXT) return;
  var H = FX.h, esc = H.esc, NEXT = FX.SCENES_NEXT, PREV = NEXT['loot-distributed'];
  // цвет героя — по порядку в ведомости: печать, имя и медальон одного цвета, игрок узнаёт свою
  var COLORS = ['#ef5a4c', '#33c37d', '#4c95f2', '#b76cf0', '#f2a93b', '#2cc3bd', '#ec6aa8', '#a9b83c'];
  var RAR = ['#e2d8c4', '#9be38f', '#8cc0ff', '#cfa2ff', '#ffc85a'];       // как рамки карт сундука (static/fx-moments.css)
  var MAXI = 3;            // вещей в строке ведомости; остальные — «+N»
  var TV_HOLD = 16000;     // телевизор закрывает итог сам

  // _i — место героя в общей ведомости: цвет героя один и тот же на телевизоре и на телефоне
  function list(d) {
    return (d.heroes || []).slice(0, 8).map(function (h, i) { var c = {_i: i}; for (var k in h) c[k] = h[k]; return c; }).filter(function (h) { return h.n; });
  }
  function view(d) {
    var all = list(d), m = d.mine || [];
    var my = FX.bigScreen ? [] : all.filter(function (h) { return m.indexOf(h._i) >= 0; });
    return my.length ? {hs: my, rest: all.filter(function (h) { return m.indexOf(h._i) < 0; }), mine: true} : {hs: all, rest: [], mine: false};
  }
  function hc(h) { return COLORS[h._i % COLORS.length]; }
  function rgb(hex) { var n = parseInt(hex.slice(1), 16); return [n >> 16 & 255, n >> 8 & 255, n & 255]; }
  function plural(n, a, b, c) { var m = n % 10, h = n % 100; return m === 1 && h !== 11 ? a : m >= 2 && m <= 4 && (h < 12 || h > 14) ? b : c; }
  function itemText(it) { return it.n + (it.q > 1 ? ' ×' + it.q : ''); }
  // картинка вещи перед названием (turntables/item_pics.py)
  function picOf(it) { var p = it.p; return p ? '<span class="fxld-pic">' + (p.i ? '<svg aria-hidden="true"><use href="' + esc(p.i) + '"></use></svg>' : '<img src="' + esc(p.s) + '" alt="">') + '</span>' : ''; }
  function best(h) { return (h.items || []).reduce(function (m, it) { return Math.max(m, +it.r || 0); }, -1); }
  function chips(h, max) {
    max = max || MAXI;
    var its = h.items || [], out = its.slice(0, max).map(function (it, j) {
      return '<i class="fxld-chip r' + (+it.r || 0) + '" data-j="' + j + '">' + picOf(it) + esc(itemText(it)) + '</i>';
    });
    if (its.length > max) out.push('<i class="fxld-chip more">+' + (its.length - max) + '</i>');
    if (h.coins) out.push('<i class="fxld-chip coin">' + esc(h.coins) + '</i>');
    return out.join('') || '<i class="fxld-none">ничего не берёт</i>';
  }
  function gotText(h) {
    var its = h.items || [], s = its.slice(0, 2).map(itemText).join(', ') + (its.length > 2 ? ' +' + (its.length - 2) : '');
    return [s, h.coins].filter(Boolean).join(' · ') || 'ничего';
  }
  var SEAL = '<svg viewBox="0 0 40 40" aria-hidden="true"><path class="wax" d="M20 1.5c3 0 4 2.2 6.6 3s5-.6 6.6 1.6 0 4.8 1.3 7.2 3.8 3.6 3.8 6.7-2.6 4-3.6 6.6 .3 5.3-1.6 7-4.7.3-7.2 1.4-3.7 3.5-6.5 3.5-4-2.4-6.6-3.4-5.3 .2-7-1.7-.4-4.7-1.5-7.2S1.5 23 1.5 20s2.5-4.1 3.5-6.7-.2-5.2 1.7-6.9 4.6-.3 7.1-1.4S17 1.5 20 1.5z"/>' +
    '<circle class="rim" cx="20" cy="20" r="12.5"/></svg>';

  NEXT['loot-distributed'] = {hold: true, sound: 'loot', build: function (d) {
    var v = view(d), hs = v.hs;
    if (!hs.length && PREV) { var b = PREV.build(d); b.cls += ' fxld-old'; b.html += '<div class="fxs-skip">нажмите, чтобы пропустить</div>'; return b; }
    var n = hs.length, things = hs.reduce(function (s, h) { return s + (h.items || []).reduce(function (a, it) { return a + (+it.q || 1); }, 0); }, 0);
    var cash = v.mine ? hs.map(function (h) { return h.coins; }).filter(Boolean).join(' + ') : d.total_coins || '';
    var total = [things ? things + ' ' + plural(things, 'вещь', 'вещи', 'вещей') : '', cash].filter(Boolean).join(' · ') || (v.mine ? 'ничего' : 'ничего не выдано');
    var rows = hs.map(function (h, i) {
      return '<div class="fxld-row" style="--i:' + i + ';--hc:' + hc(h) + '"><b class="fxld-who">' + esc(h.n) + '</b>' +
        '<span class="fxld-what">' + chips(h, v.mine ? 8 : MAXI) + '</span><span class="fxld-slot"><span class="fxld-seal">' + SEAL + '<b>' + esc(h.n.trim().charAt(0).toUpperCase()) + '</b></span></span></div>';
    }).join('');
    var party = hs.map(function (h, i) {
      var face = h.img ? '<img src="' + esc(h.img) + '" alt="" loading="eager" decoding="async">' : '<b>' + esc(h.n.trim().charAt(0).toUpperCase()) + '</b>';
      return '<div class="fxld-hero" style="--i:' + i + ';--hc:' + hc(h) + '"><span class="fxld-med">' + face + '<i class="fxld-ok" aria-hidden="true">✓</i></span>' +
        '<b class="fxld-name">' + esc(h.n) + '</b><em class="fxld-got">' + esc(gotText(h)) + '</em></div>';
    }).join('');
    var sub = v.mine ? (d.forced ? 'Делёж завершил Мастер. ' : 'Отряд согласен. ') + (n > 1 ? 'Доли уже у ваших героев' : 'Всё уже в снаряжении героя')
      : d.forced ? 'Делёж завершил Мастер' : 'Каждый поставил печать — доли у героев';
    var REST = 4, more = v.rest.length - REST;      // у остальных — коротко, до четырёх строк и «ещё N»
    var rest = v.rest.length ? '<div class="fxld-rest"><b class="fxld-rest-h">У остальных</b>' + v.rest.slice(0, more > 0 ? REST - 1 : REST).map(function (h) {
      return '<span class="fxld-rest-i" style="--hc:' + hc(h) + '"><b>' + esc(h.n) + '</b> ' + esc(gotText(h)) + '</span>';
    }).join('') + (more > 0 ? '<span class="fxld-rest-i">и ещё ' + (more + 1) + ' ' + plural(more + 1, 'герой', 'героя', 'героев') + '</span>' : '') + '</div>' : '';
    return {cls: 'fxld' + (d.forced ? ' forced' : '') + (n > 4 ? ' many' : '') + (v.mine ? ' mine' + (n > 1 ? ' multi' : '') : ''), html:
      '<div class="fxld-glow"></div><div class="fxld-rays"></div>' + H.stage(600) +
      '<div class="fxld-stage" style="--n:' + n + '">' +
        '<div class="fxld-eb">Делёж добычи' + (d.exchanged ? ' · с разменом' : '') + '</div>' +
        '<div class="fxld-mid"><div class="fxld-sheet"><i class="fxld-roll"></i><div class="fxld-paper">' +
          '<div class="fxld-h">' + (v.mine ? 'Ваша доля' : 'Ведомость дележа') + '</div><div class="fxld-rows">' + rows +
          (d.forced ? '<span class="fxld-gm">' + SEAL + '<b>М</b></span>' : '') + '</div>' +
          '<div class="fxld-total"><span>Итого</span><b>' + esc(total) + '</b></div>' +
          '<div class="fxld-sign"><span class="fxld-stamp">' + (d.forced ? 'Решение Мастера' : 'Отряд согласен') + '</span></div>' +
        '</div><i class="fxld-roll bot"></i></div></div>' +
        '<div class="fxld-final"><div class="fxld-title">Добыча распределена</div><div class="fxld-sub">' + esc(sub) + '</div></div>' +
        '<div class="fxld-party">' + party + '</div>' + rest +
        '<div class="fxld-hint" role="status"></div>' +
      '</div>'};
  }, bind: function (el, end, d) {
    var v = view(d), hs = v.hs, red = H.reduced(), tv = !!FX.bigScreen, timers = [], st = {over: false, closed: false};
    function later(fn, t) { timers.push(setTimeout(fn, red ? 0 : H.ms(t))); }
    function close() { if (st.closed) return; st.closed = true; timers.forEach(clearTimeout); end(); }
    if (!hs.length) {                                      // старое событие без героев — прежняя короткая сцена
      if (PREV && PREV.start) { try { PREV.start(el, d); } catch (e) { /* без частиц */ } }
      el.addEventListener('click', close); timers.push(setTimeout(close, red ? 1600 : H.ms(3100))); return;
    }
    var stage = el.querySelector('.fxld-stage'), sheet = el.querySelector('.fxld-sheet'), hint = el.querySelector('.fxld-hint');
    var rows = [].slice.call(el.querySelectorAll('.fxld-row')), heroes = [].slice.call(el.querySelectorAll('.fxld-hero'));
    var n = hs.length, P = null;
    (function fit() {                                       // длинная ведомость на низком экране: мельче шрифт, а не наезд на итог
      var mid = el.querySelector('.fxld-mid'), fs = 1;
      while (fs > .62 && sheet.offsetHeight > mid.clientHeight) { fs -= .04; sheet.style.fontSize = fs.toFixed(2) + 'em'; }
    })();
    FX.fxCanvas(el, function (p) {
      P = p;
      p.every(.4, 600, 7, function () {                      // золотая пыль в луче над ведомостью
        var a = p.pt(sheet, .5, .5);
        p.add({x: a[0] + p.rnd(-a[2] * .7, a[2] * .7), y: a[1] + p.rnd(-a[3] * .2, a[3] * .6), vy: -p.rnd(20, 55), wob: 18, ph: p.rnd(0, 6),
          life: p.rnd(2.2, 3.6), r: p.rnd(1, 2.2), c0: [255, 244, 214], c1: [255, 190, 90], add: true, a: .8});
      });
    });
    function sparks(node, hex, k) {
      if (!P) return;
      var a = P.pt(node), c = rgb(hex), m = Math.round(22 * (k || 1));
      for (var i = 0; i < m; i++) {
        var ang = Math.random() * Math.PI * 2, v = P.rnd(120, 340) * (k || 1);
        P.add({x: a[0], y: a[1], vx: Math.cos(ang) * v, vy: Math.sin(ang) * v - 60, g: 520, drag: .08, life: P.rnd(.45, .9), r: P.rnd(1.4, 3),
          c0: [255, 250, 230], c1: i % 3 ? [255, 200, 90] : c, add: true, glow: 10});
      }
    }
    function coins(from, to, cnt, delay) {
      if (!P) return;
      for (var j = 0; j < cnt; j++) (function (j) {
        P.at(P.t + delay + j * .045, function () {
          var a = P.pt(from), b = P.pt(to, .5, .45), T = P.rnd(.6, .8);
          var x0 = a[0] + P.rnd(-a[2] * .3, a[2] * .3), y0 = a[1], cx = (x0 + b[0]) / 2 + P.rnd(-50, 50), cy = Math.min(y0, b[1]) - P.rnd(50, 130);
          P.add({shape: 'coin', x: x0, y: y0, r: P.rnd(5, 7.5), spin: P.rnd(0, 6), spinV: P.rnd(10, 18), life: T, c0: [255, 214, 96], c1: [178, 114, 28], add: false,
            update: function (p, dt) {
              var k = Math.min(1, p.age / T), q = 1 - k;
              p.x = q * q * x0 + 2 * q * k * cx + k * k * b[0]; p.y = q * q * y0 + 2 * q * k * cy + k * k * b[1]; p.spin += p.spinV * dt;
            }});
        });
      })(j);
    }
    function bump(node, cls) { node.classList.remove(cls); void node.offsetWidth; node.classList.add(cls); }
    function seal(i) {
      var row = rows[i]; row.classList.add('sealed'); H.sound('deal-seal');
      later(function () {
        sparks(row.querySelector('.fxld-seal'), getComputedStyle(row).getPropertyValue('--hc').trim() || '#ffc85a', .8);
        bump(sheet, 'thud'); heroes[i].classList.add('ok');
      }, 470);
    }
    function gmSeal() {
      sheet.classList.add('gm-sealed'); H.sound('deal-seal');
      later(function () { sparks(el.querySelector('.fxld-gm'), '#ffc85a', 1.3); bump(sheet, 'thud'); }, 470);
    }
    // вещи слетают с ведомости к медальону героя, монеты сыплются следом; медальон вспыхивает цветом лучшей вещи
    function fly(i) {
      var row = rows[i], hero = heroes[i], med = hero.querySelector('.fxld-med'), h = hs[i];
      var mr = med.getBoundingClientRect(), er = el.getBoundingClientRect(), tx = mr.left + mr.width / 2 - er.left, ty = mr.top + mr.height / 2 - er.top;
      var items = [].slice.call(row.querySelectorAll('.fxld-chip:not(.coin)'));
      items.forEach(function (c, j) {
        var r = c.getBoundingClientRect(), f = c.cloneNode(true), x = r.left - er.left, y = r.top - er.top;
        f.className += ' fxld-fly'; f.style.left = x + 'px'; f.style.top = y + 'px'; f.style.width = r.width + 'px';
        el.appendChild(f); c.classList.add('gone');
        var dx = tx - x - r.width / 2, dy = ty - y - r.height / 2;
        f.animate([{transform: 'none', opacity: 1}, {transform: 'translate(' + (dx * .45) + 'px,' + (dy * .45 - 70) + 'px) scale(1.12) rotate(' + (j % 2 ? 6 : -6) + 'deg)', opacity: 1, offset: .45},
          {transform: 'translate(' + dx + 'px,' + dy + 'px) scale(.18)', opacity: .2}],
          {duration: H.ms(820), delay: H.ms(j * 110), easing: 'cubic-bezier(.45,.05,.55,.95)', fill: 'forwards'});
        later(function () { f.remove(); }, 820 + j * 110 + 40);
      });
      var cc = row.querySelector('.fxld-chip.coin');
      if (cc) { coins(cc, med, v.mine ? 18 : Math.min(16, 8 + n), items.length * .11 + .1); later(function () { cc.classList.add('gone'); H.sound('coins-count'); }, items.length * 110 + 350); }
      var land = items.length * 110 + (cc ? 900 : 760);
      later(function () {
        var b = best(h);
        hero.style.setProperty('--gc', b >= 0 ? RAR[b] : '#ffc85a');
        hero.classList.add('got'); bump(med, 'pulse'); sparks(med, b >= 0 ? RAR[b] : '#ffc85a', .55);
      }, land);
      return land;
    }
    function final() {
      if (st.over) return;
      st.over = true; stage.classList.add('over');
      H.sound('quest-seal');
      later(function () { if (!st.closed) { sparks(el.querySelector('.fxld-stamp'), '#ff6a4a', 1.4); bump(sheet, 'slam'); } }, 380);
      hint.textContent = tv ? '' : 'нажмите, чтобы закрыть';
      if (tv) later(close, TV_HOLD);
    }
    // нажатие во время сцены — сразу итог: всё на местах, без полётов
    function skip() {
      timers.forEach(clearTimeout); timers = [];
      el.querySelectorAll('.fxld-fly').forEach(function (f) { f.remove(); });
      stage.classList.add('fin');
      rows.forEach(function (r) { r.classList.add('sealed'); r.querySelectorAll('.fxld-chip').forEach(function (c) { c.classList.add('gone'); }); });
      if (d.forced) sheet.classList.add('gm-sealed');
      heroes.forEach(function (h, i) { h.classList.add('got'); if (!d.forced) h.classList.add('ok'); var b = best(hs[i]); h.style.setProperty('--gc', b >= 0 ? RAR[b] : '#ffc85a'); });
      final();
    }
    el.addEventListener('click', function () { if (st.over) close(); else skip(); });
    hint.textContent = tv ? '' : 'нажмите, чтобы пропустить';
    if (red) { stage.classList.add('fin'); later(skip, 0); return; }
    stage.classList.add('go');
    var tSeal = 1150 + n * 170 + 350, step = 430;
    if (d.forced) later(gmSeal, tSeal); else rows.forEach(function (r, i) { later(function () { seal(i); }, tSeal + i * step); });
    var tFly = tSeal + (d.forced ? 1 : n) * step + 650, last = 0;
    later(function () { H.sound('loot-stow'); }, tFly);
    hs.forEach(function (h, i) {
      var at = tFly + i * 300;
      later(function () { var l = fly(i); last = Math.max(last, at + l); }, at);
    });
    later(final, tFly + (n - 1) * 300 + 1500);
  }};

  // печать на ведомости — тот же удар, что штамп журнала (запись stamp: удар на ~0,49 с после вызова), но как общий звук сцены
  FX.TUNES['deal-seal'] = function (a, tier) { var t = FX.TUNES.stamp; if (t && t !== FX.TUNES['deal-seal']) t(a, tier); };
})();
