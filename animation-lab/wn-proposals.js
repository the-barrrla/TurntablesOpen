/* Лаборатория, «Что нового» → «Предложения: новые анимации» (21.12.2026). Живые наброски для решения Мастера, на сайте их нет:
   1) новая добыча — свечение по редкости, монеты счётчиком, карточки улетают в «Общую добычу»;
   2) делёж — ведомость раскрывается, печати согласия, вещи и монеты летят к героям, итоговая квитанция;
   3) шаг отряда по карте — фишка идёт следами, по сторонам проступают названия мест, над картой проходят день и ночь;
   4) десять ещё не перерисованных финалов добивания: «как сейчас» (настоящий финал сайта) и что предлагаю.
   При «уменьшить движение» каждая сцена сразу показывает итог. */
(function () {
  'use strict';
  var $ = function (s, r) { return (r || document).querySelector(s); };
  var RM = window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches;
  var EASE = 'cubic-bezier(.2,.8,.3,1)', SPRING = 'cubic-bezier(.3,1.35,.5,1)';
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]; }); }
  function an(el, kf, o) { return el.animate(kf, Object.assign({fill: 'both', easing: EASE}, o)); }

  /* у каждой сцены свой «прогон»: новый запуск отменяет таймеры и анимации прежнего */
  function Run() { this.t = []; this.dead = false; }
  Run.prototype.at = function (ms, fn) { var me = this; this.t.push(setTimeout(function () { if (!me.dead) fn(); }, RM ? 0 : ms)); };
  Run.prototype.kill = function () { this.dead = true; this.t.forEach(clearTimeout); };
  function stageRun(box) { if (box._run) box._run.kill(); box.getAnimations({subtree: true}).forEach(function (a) { a.cancel(); }); return (box._run = new Run()); }
  function rel(el, box) { var a = el.getBoundingClientRect(), b = box.getBoundingClientRect(); return {x: a.left - b.left + a.width / 2, y: a.top - b.top + a.height / 2}; }

  /* звук: синтез сайта (FX.TUNES), как в остальной лаборатории */
  var actx = null;
  function sound(k, tier) {
    var A = window.AudioContext || window.webkitAudioContext; if (!A || !window.FX || !FX.TUNES || !FX.TUNES[k]) return;
    if (!actx) actx = new A(); if (actx.resume) actx.resume();
    try { FX.TUNES[k](actx, tier || 'normal'); } catch (e) { /* звука нет — сцена идёт молча */ }
  }

  /* ================= 1. Новая добыча ================= */
  var ITEMS = {
    common: ['Обычный', 'Свеча вечного огня'],
    uncommon: ['Необычный', 'Сумка хранения'],
    rare: ['Редкий', 'Плащ смещения'],
    veryrare: ['Очень редкий', 'Посох силы'],
    legendary: ['Легендарный', 'Святой мститель']
  };
  function lootHTML() {
    return '<div class="pp-title">Новая добыча</div><div class="pp-cards"></div><div class="pp-coins"><span class="n">0</span><small>зм</small></div>' +
      '<div class="pp-tray">Общая добыча <b>0</b></div><div class="pp-hint">Нажмите «Показать»</div>';
  }
  function playLoot(box, list, coins) {
    var R = stageRun(box); box.innerHTML = lootHTML(); $('.pp-hint', box).textContent = '';
    var cards = $('.pp-cards', box), title = $('.pp-title', box), cn = $('.pp-coins', box), tray = $('.pp-tray', box), trayN = $('b', tray);
    var slots = list.map(function (r) {
      var s = document.createElement('div'); s.className = 'pp-slot r-' + r;
      s.innerHTML = '<span class="pp-rays"></span><div class="pp-card"><span class="pp-edge"></span><div class="pp-card-in"><span class="pp-gem"></span>' +
        '<span class="pp-rar">' + ITEMS[r][0] + '</span><b>' + ITEMS[r][1] + '</b></div></div>';
      cards.append(s); return s;
    });
    an(title, [{opacity: 0, transform: 'translateY(-8px)', letterSpacing: '.3em'}, {opacity: 1, transform: 'none', letterSpacing: '.06em'}], {duration: RM ? 1 : 700});
    an(tray, [{opacity: 0}, {opacity: 1}], {duration: RM ? 1 : 500, delay: RM ? 0 : 300});
    var step = list.length > 2 ? 700 : 1000, t0 = 600;
    slots.forEach(function (s, i) {
      R.at(t0 + i * step, function () {
        var r = list[i], big = r === 'legendary' || r === 'veryrare';
        an(s, [{opacity: 0, transform: 'translateY(40px) scale(.6)'}, {opacity: 1, transform: 'translateY(-6px) scale(1.06)', offset: .7}, {opacity: 1, transform: 'none'}],
          {duration: RM ? 1 : 700, easing: SPRING});
        var card = $('.pp-card', s);
        // свечение по редкости: у обычного — тёплое и тихое, чем реже, тем сильнее и дольше пульсирует
        var glow = {common: 14, uncommon: 18, rare: 26, veryrare: 34, legendary: 46}[r];
        if (!RM) card.animate([{boxShadow: '0 0 0 1px transparent, 0 0 0 transparent'},
          {boxShadow: '0 0 0 1px color-mix(in srgb, var(--rc) 70%, transparent), 0 0 ' + glow + 'px color-mix(in srgb, var(--rc) 70%, transparent)'},
          {boxShadow: '0 0 0 1px color-mix(in srgb, var(--rc) 50%, transparent), 0 0 ' + Math.round(glow * .55) + 'px color-mix(in srgb, var(--rc) 45%, transparent)'}],
          {duration: big ? 1800 : 1100, iterations: big ? Infinity : 1, direction: big ? 'alternate' : 'normal', fill: 'both', easing: 'ease-in-out'});
        else card.style.boxShadow = '0 0 ' + Math.round(glow * .55) + 'px color-mix(in srgb, var(--rc) 45%, transparent)';
        if (r === 'legendary') {
          var rays = $('.pp-rays', s), edge = $('.pp-edge', s);
          an(rays, [{opacity: 0, transform: 'scale(.4)'}, {opacity: 1, transform: 'scale(1)'}], {duration: RM ? 1 : 900});
          if (!RM) { rays.animate([{rotate: '0deg'}, {rotate: '360deg'}], {duration: 24000, iterations: Infinity, easing: 'linear'});
            edge.animate([{transform: 'rotate(0deg)'}, {transform: 'rotate(360deg)'}], {duration: 3200, iterations: Infinity, easing: 'linear'}); }
        } else if (r === 'veryrare') {
          var rr = $('.pp-rays', s); rr.style.opacity = '.5';
        }
        sound({rare: 'card-flip-rare', veryrare: 'card-flip-veryrare', legendary: 'card-flip-legendary'}[r] || 'loot', 'normal');
      });
    });
    var tc = t0 + slots.length * step + 200;
    if (coins) R.at(tc, function () {
      an(cn, [{opacity: 0, transform: 'scale(.8)'}, {opacity: 1, transform: 'none'}], {duration: RM ? 1 : 400});
      var n = $('.n', cn), D = RM ? 0 : 1500, st = performance.now();
      (function tick(now) {
        if (R.dead) return; var k = D ? Math.min(1, (now - st) / D) : 1, e = 1 - Math.pow(1 - k, 3);
        n.textContent = Math.round(coins * e); if (k < 1) requestAnimationFrame(tick);
      })(st);
      if (!RM) for (var i = 0; i < 14; i++) (function (i) {
        var c = document.createElement('span'); c.className = 'pp-coin'; box.append(c);
        var to = rel(cn, box), x = to.x + (Math.random() - .5) * 120;
        c.style.left = x + 'px'; c.style.top = '0px';
        an(c, [{transform: 'translate(-50%, -20px)', opacity: 0}, {opacity: 1, offset: .2}, {transform: 'translate(' + (to.x - x - 5) + 'px,' + (to.y - 8) + 'px)', opacity: 1, offset: .9}, {transform: 'translate(' + (to.x - x - 5) + 'px,' + (to.y - 8) + 'px) scale(.3)', opacity: 0}],
          {duration: 900, delay: i * 70, easing: 'cubic-bezier(.5,0,.9,.6)'});
      })(i);
    });
    // карточки улетают в «Общую добычу»
    var tf = tc + (coins ? 1900 : 300);
    R.at(tf, function () {
      var to = rel(tray, box);
      slots.forEach(function (s, i) {
        var at = rel(s, box);
        an(s, [{transform: 'none', opacity: 1}, {transform: 'translate(' + (to.x - at.x) + 'px,' + (to.y - at.y) + 'px) scale(.15)', opacity: 0}],
          {duration: RM ? 1 : 650, delay: RM ? 0 : i * 140, easing: 'cubic-bezier(.6,0,.4,1)'});
        R.at(650 + i * 140, function () {
          trayN.textContent = String(i + 1);
          if (!RM) an(tray, [{transform: 'translateX(-50%) scale(1.08)'}, {transform: 'translateX(-50%)'}], {duration: 260, fill: 'none'});
        });
      });
      if (coins) an(cn, [{opacity: 1}, {opacity: 0, transform: 'translateY(30px) scale(.6)'}], {duration: RM ? 1 : 600, delay: RM ? 0 : slots.length * 140});
      R.at(slots.length * 140 + 700, function () { trayN.textContent = slots.length + (coins ? ' · ' + coins + ' зм' : ''); });
    });
  }

  /* ================= 2. Делёж ================= */
  var HEROES = [['Б', 'Борин', 'var(--red)'], ['Э', 'Элара', 'var(--green)'], ['Т', 'Торин', 'var(--blue)'], ['М', 'Мира', 'var(--secret)']];
  var SPLIT = [['Меч +1', 0, 'Борин'], ['Плащ смещения', 1, 'Элара'], ['Зелье лечения ×2', 2, 'Торин'], ['Свиток «Щита»', 3, 'Мира'], ['240 зм', -1, 'поровну, по 60']];
  function splitHTML() {
    var rows = SPLIT.map(function (r) { return '<div class="pp-lrow"><span>' + esc(r[0]) + '</span><span class="to">→ ' + esc(r[2]) + '</span><span class="pp-sealslot"></span></div>'; }).join('');
    return '<div class="pp-ledger"><h5>Ведомость дележа<small>Курган у Серой чащи · 14 вьюжня</small></h5>' + rows + '</div>' +
      '<div class="pp-heroes">' + HEROES.map(function (h) { return '<div class="pp-hero" style="--hc:' + h[2] + '"><span class="pp-av">' + h[0] + '</span><span>' + h[1] + '</span><em></em></div>'; }).join('') + '</div>' +
      '<div class="pp-hint">Нажмите «Показать»</div>';
  }
  function playSplit(box) {
    var R = stageRun(box); box.innerHTML = splitHTML(); $('.pp-hint', box).textContent = '';
    var led = $('.pp-ledger', box), rows = [].slice.call(box.querySelectorAll('.pp-lrow')), heroes = [].slice.call(box.querySelectorAll('.pp-hero'));
    // 1) ведомость раскрывается сверху вниз, строки проступают чернилами
    an(led, [{clipPath: 'inset(0 0 100% 0)', transform: 'translateX(-50%) translateY(-10px)'}, {clipPath: 'inset(0 0 0 0)', transform: 'translateX(-50%)'}], {duration: RM ? 1 : 900});
    heroes.forEach(function (h, i) { an(h, [{opacity: 0, transform: 'translateY(14px)'}, {opacity: 1, transform: 'none'}], {duration: RM ? 1 : 450, delay: RM ? 0 : 300 + i * 90}); });
    rows.forEach(function (r, i) {
      an(r, [{opacity: 0, filter: 'blur(3px)', transform: 'translateX(-6px)'}, {opacity: 1, filter: 'blur(0)', transform: 'none'}], {duration: RM ? 1 : 500, delay: RM ? 0 : 700 + i * 260});
    });
    R.at(700, function () { sound('loot'); });
    // 2) печати согласия: каждый герой ставит свою, общая строка монет — печать отряда после всех
    var t = 700 + rows.length * 260 + 300;
    HEROES.forEach(function (h, i) {
      R.at(t + i * 650, function () {
        var slot = $('.pp-sealslot', rows[i]), seal = document.createElement('span'), rip = document.createElement('span');
        seal.className = 'pp-seal'; seal.textContent = h[0]; rip.className = 'pp-ripple'; slot.append(seal, rip);
        // печать цвета героя: игрок узнаёт свою
        seal.style.background = 'radial-gradient(circle at 38% 32%, color-mix(in srgb, ' + h[2] + ' 60%, #fff) 0%, ' + h[2] + ' 40%, color-mix(in srgb, ' + h[2] + ' 55%, #000) 100%)';
        seal.style.color = 'var(--on-accent)'; rip.style.borderColor = h[2];
        an(seal, [{opacity: 0, transform: 'scale(2.4) rotate(-20deg)'}, {opacity: 1, transform: 'scale(.92) rotate(4deg)', offset: .75}, {opacity: 1, transform: 'scale(1) rotate(0)'}], {duration: RM ? 1 : 420, easing: 'cubic-bezier(.5,0,.75,0)'});
        if (!RM) an(rip, [{opacity: .9, transform: 'scale(1)'}, {opacity: 0, transform: 'scale(2.2)'}], {duration: 600, delay: 320});
        var hero = heroes[i]; hero.classList.add('ok'); $('em', hero).textContent = '✓ согласен';
        if (!RM) an($('.pp-av', hero), [{transform: 'scale(1.15)'}, {transform: 'none'}], {duration: 300, delay: 320, fill: 'none'});
        sound('stamp');
      });
    });
    var t2 = t + HEROES.length * 650;
    R.at(t2, function () {
      var slot = $('.pp-sealslot', rows[4]), seal = document.createElement('span');
      seal.className = 'pp-seal'; seal.textContent = '✦'; seal.style.background = 'radial-gradient(circle at 38% 32%, color-mix(in srgb, var(--accent) 60%, #fff), var(--accent) 45%, color-mix(in srgb, var(--accent) 55%, #000))';
      seal.style.color = 'var(--on-accent)'; slot.append(seal);
      an(seal, [{opacity: 0, transform: 'scale(2.4)'}, {opacity: 1, transform: 'scale(1)'}], {duration: RM ? 1 : 420, easing: 'cubic-bezier(.5,0,.75,0)'});
      sound('stamp');
    });
    // 3) вещи и монеты летят к героям
    var t3 = t2 + 700;
    R.at(t3, function () {
      SPLIT.forEach(function (r, i) {
        var targets = r[1] >= 0 ? [r[1]] : [0, 1, 2, 3];
        targets.forEach(function (hi, j) {
          var f = document.createElement('span'); f.className = 'pp-fly'; f.textContent = r[1] >= 0 ? r[0] : '60 зм'; box.append(f);
          var a = rel(rows[i].firstChild, box), b = rel($('.pp-av', heroes[hi]), box);
          f.style.left = a.x + 'px'; f.style.top = a.y + 'px';
          var dx = b.x - a.x, dy = b.y - a.y;
          an(f, [{transform: 'translate(-50%,-50%) scale(.9)', opacity: 0}, {transform: 'translate(-50%,-50%) scale(1)', opacity: 1, offset: .15},
            {transform: 'translate(calc(-50% + ' + (dx * .5) + 'px), calc(-50% + ' + (dy * .5 - 40) + 'px))', opacity: 1, offset: .55},
            {transform: 'translate(calc(-50% + ' + dx + 'px), calc(-50% + ' + dy + 'px)) scale(.3)', opacity: 0}],
            {duration: RM ? 1 : 1000, delay: RM ? 0 : i * 280 + j * 90, easing: 'ease-in-out'});
          R.at(i * 280 + j * 90 + 950, function () {
            var hero = heroes[hi]; (hero._got = hero._got || []).push(r[1] >= 0 ? r[0] : '60 зм'); $('em', hero).textContent = hero._got.join(' · ');
            if (!RM) an($('.pp-av', heroes[hi]), [{boxShadow: '0 0 0 2px var(--bg), 0 0 18px var(--hc)'}, {boxShadow: '0 0 0 2px var(--bg), 0 0 0 3px color-mix(in srgb, var(--hc) 60%, transparent)'}], {duration: 500, fill: 'none'});
          });
        });
      });
      R.at(1200, function () { sound('loot'); });
    });
    // 4) итоговая квитанция
    var t4 = t3 + SPLIT.length * 280 + 1500;
    R.at(t4, function () {
      an(led, [{opacity: 1, transform: 'translateX(-50%)'}, {opacity: 0, transform: 'translateX(-50%) translateY(-20px) scale(.96)'}], {duration: RM ? 1 : 500});
      var rc = document.createElement('div'); rc.className = 'pp-receipt';
      rc.innerHTML = '<h5>Квитанция</h5>' + HEROES.map(function (h, i) { return '<div><span>' + h[1] + '</span><span>' + esc(SPLIT[i][0]) + ', 60 зм</span></div>'; }).join('') +
        '<div class="sum"><span>Разделено</span><span>5 вещей · 240 зм</span></div><span class="pp-stamp"><span><b>✦</b>Отряд<br>согласен</span></span>';
      box.append(rc);
      an(rc, [{opacity: 0, transform: 'translateX(-50%) translateY(60px)'}, {opacity: 1, transform: 'translateX(-50%)'}], {duration: RM ? 1 : 700, delay: RM ? 0 : 300, easing: SPRING});
      heroes.forEach(function (h, i) { $('em', h).textContent = '✓'; });
      R.at(1200, function () {
        var st = $('.pp-stamp', rc);
        an(st, [{opacity: 0, transform: 'rotate(-12deg) scale(2.2)'}, {opacity: 1, transform: 'rotate(-12deg) scale(1)'}], {duration: RM ? 1 : 380, easing: 'cubic-bezier(.5,0,.75,0)'});
        sound('stamp');
      });
    });
  }

  /* ================= 3. Шаг отряда по карте ================= */
  var ROUTE = 'M70,372 C140,345 190,262 262,252 S372,292 432,226 S520,122 602,142 S700,112 742,76';
  var PLACES = [[70, 372, 'Тихая заводь', 0, 24, 0], [282, 248, 'Старый мост', 0, -18, 0], [432, 226, 'Курганы', 0, 30, 0], [602, 142, 'Серая чаща', -10, 34, 0],
    [742, 76, 'Застава Вэлл', -58, 34, 0], [168, 268, 'Ведьмин холм', -40, -26, 1], [352, 330, 'Сгоревшая мельница', 0, 30, 1], [520, 96, 'Пустошь Скорби', -30, -20, 1], [690, 200, 'Брод Лисицы', 0, 28, 1]];
  function mapHTML() {
    var trees = '', i, x, y;
    for (i = 0; i < 26; i++) { x = 560 + (i % 7) * 14 + (i * 37 % 9); y = 150 + Math.floor(i / 7) * 13 + (i * 13 % 7); trees += '<path class="tree" d="M' + x + ',' + (y - 14) + ' l7,16 h-14 z"/>'; }
    var mounds = '<path class="mound" d="M404,236 q14,-16 28,0 z M440,244 q11,-12 22,0 z M418,250 q9,-10 18,0 z"/>';
    var tower = '<path class="tower" d="M748,74 h10 v-26 l-5,-6 l-5,6 z M732,76 h10 v-18 l-5,-5 l-5,5 z"/>';
    return '<svg viewBox="0 0 800 450" preserveAspectRatio="xMidYMid slice" aria-hidden="true">' +
      '<rect class="land" width="800" height="450"/>' +
      '<path class="hill2" d="M0,450 L0,300 C90,270 160,330 250,320 S420,360 520,330 S700,350 800,310 L800,450 Z"/>' +
      '<path class="hill" d="M0,130 C70,90 120,120 170,95 S270,60 330,90 L330,0 L0,0 Z M520,0 C560,40 640,30 700,48 S780,20 800,30 L800,0 Z"/>' +
      '<path class="river" d="M200,450 C232,380 300,320 284,232 S330,80 300,0"/>' +
      '<path class="route" d="' + ROUTE + '"/>' + trees + mounds + tower +
      '<g class="steps"></g><g class="places"></g>' +
      '<rect class="night" width="800" height="450"/><circle class="sun" r="13" cx="-40" cy="-40"/><circle class="moon" r="12" cx="-40" cy="-40"/>' +
      '<g class="token"><circle class="tok-glow" r="22"/><circle class="tok" r="9"/></g></svg>' +
      '<div class="pp-clock">День 1 · <span class="h">08:00</span> <small class="m">· 0 миль</small></div><div class="pp-hint">Нажмите «Показать»</div>';
  }
  function playMap(box, withNight) {
    var R = stageRun(box); box.innerHTML = mapHTML();
    var NS = 'http://www.w3.org/2000/svg', svg = $('svg', box), route = $('.route', box), L = route.getTotalLength();
    var stepsG = $('.steps', box), placesG = $('.places', box), tok = $('.token', box), night = $('.night', box), sun = $('.sun', box), moon = $('.moon', box);
    var clockH = $('.h', box), clockM = $('.m', box), clockD = $('.pp-clock', box).firstChild;
    // следы — по паре на шаг, левый и правый, вдоль пути
    var steps = [], d, k = 0;
    for (d = 8; d < L - 4; d += 13, k++) {
      var p = route.getPointAtLength(d), q = route.getPointAtLength(Math.min(L, d + 1)), ang = Math.atan2(q.y - p.y, q.x - p.x), side = k % 2 ? 4 : -4;
      var e = document.createElementNS(NS, 'ellipse'); e.setAttribute('class', 'step'); e.setAttribute('rx', 3.2); e.setAttribute('ry', 1.8);
      e.setAttribute('transform', 'translate(' + (p.x - Math.sin(ang) * side).toFixed(1) + ',' + (p.y + Math.cos(ang) * side).toFixed(1) + ') rotate(' + (ang * 180 / Math.PI).toFixed(0) + ')');
      stepsG.append(e); steps.push([d / L, e]);
    }
    // места: на пути — по ближайшей точке пути, по сторонам — по ближайшей точке, когда отряд проходит рядом
    var near = function (x, y) { var best = 0, bd = 1e9, s, pt; for (s = 0; s <= L; s += 4) { pt = route.getPointAtLength(s); var dd = (pt.x - x) * (pt.x - x) + (pt.y - y) * (pt.y - y); if (dd < bd) { bd = dd; best = s; } } return best / L; };
    var places = PLACES.map(function (pl) {
      var g = document.createElementNS(NS, 'g'); g.setAttribute('class', 'place' + (pl[5] ? ' side' : ''));
      g.innerHTML = '<circle cx="' + pl[0] + '" cy="' + pl[1] + '" r="' + (pl[5] ? 3 : 4.5) + '"/><text x="' + (pl[0] + pl[3]) + '" y="' + (pl[1] + pl[4]) + '" text-anchor="middle">' + esc(pl[2]) + '</text>';
      placesG.append(g); return [Math.max(0, near(pl[0], pl[1]) - (pl[5] ? .07 : .02)), g, false];
    });
    var MILES = 46, HOURS = withNight ? 34 : 9, DUR = RM ? 0 : (withNight ? 12000 : 8000), start = null;
    function sky(h) {       // h — часы от 08:00 первого дня
      var hour = (8 + h) % 24, dark = hour >= 20 || hour < 6 ? 1 : hour >= 18 ? (hour - 18) / 2 : hour < 8 ? (8 - hour) / 2 : 0;
      night.style.opacity = (dark * .62).toFixed(3);
      var dayT = (hour - 6) / 14, nightT = ((hour + 24 - 20) % 24) / 10;
      if (hour >= 6 && hour <= 20) { sun.setAttribute('cx', 40 + dayT * 600); sun.setAttribute('cy', 60 - Math.sin(dayT * Math.PI) * 40); moon.setAttribute('cx', -40); }
      else { moon.setAttribute('cx', 40 + nightT * 600); moon.setAttribute('cy', 60 - Math.sin(nightT * Math.PI) * 40); sun.setAttribute('cx', -40); }
      clockD.textContent = (hour >= 20 || hour < 6 ? 'Ночь ' : 'День ') + (1 + Math.floor((8 + h) / 24)) + ' · ';
      clockH.textContent = String(Math.floor(hour)).padStart(2, '0') + ':' + String(Math.floor((hour % 1) * 6) * 10).padStart(2, '0');
    }
    function frame(now) {
      if (R.dead) return; if (start === null) start = now;
      var k2 = DUR ? Math.min(1, (now - start) / DUR) : 1;
      // шаг неровный: отряд идёт, на месте чуть задерживается
      var e = k2 < 1 ? k2 - Math.sin(k2 * Math.PI * 8) * .012 : 1, p = route.getPointAtLength(e * L);
      tok.setAttribute('transform', 'translate(' + p.x.toFixed(1) + ',' + p.y.toFixed(1) + ')');
      // узкий экран: карта целиком не влезает — камера идёт за фишкой
      var vw = 450 * box.clientWidth / box.clientHeight;
      if (vw < 790) svg.setAttribute('viewBox', Math.max(0, Math.min(800 - vw, p.x - vw / 2)).toFixed(1) + ' 0 ' + vw.toFixed(1) + ' 450');
      steps.forEach(function (s) {
        if (!s[2] && s[0] <= e) { s[2] = 1; if (RM) s[1].style.opacity = .55; else s[1].animate([{opacity: 0}, {opacity: .95, offset: .1}, {opacity: .5}], {duration: 2400, fill: 'forwards'}); }
      });
      places.forEach(function (pl) {
        if (!pl[2] && pl[0] <= e) {
          pl[2] = true;
          if (RM) pl[1].style.opacity = 1;
          else { pl[1].animate([{opacity: 0, filter: 'blur(4px)'}, {opacity: 1, filter: 'blur(0)'}], {duration: 1100, fill: 'forwards', easing: EASE});
            var c = pl[1].querySelector('circle'); c.animate([{r: 14, opacity: 0}, {r: c.getAttribute('r'), opacity: 1}], {duration: 700, fill: 'none'}); }
        }
      });
      sky(withNight ? e * HOURS : e * HOURS);
      clockM.textContent = '· ' + Math.round(e * MILES) + ' миль';
      if (k2 < 1) requestAnimationFrame(frame);
      else { $('.pp-hint', box).textContent = 'Отряд у заставы: 46 миль, ' + (withNight ? 'в пути полтора дня' : 'в пути 9 часов');
        if (!RM) $('.tok-glow', box).animate([{r: 22, opacity: .25}, {r: 34, opacity: .05}], {duration: 1400, iterations: Infinity, direction: 'alternate'}); }
    }
    sky(0); $('.pp-hint', box).textContent = '';
    R.at(300, function () { sound('steps'); requestAnimationFrame(frame); });
  }

  /* ================= 4. Финалы добивания ================= */
  // [семейство, название, где играет, [[ключ, подпись, вид урона]], как было, как стало]
  var FINS = [
    ['chop', 'Топоры', 'ручной и боевой топор, секира, алебарда, брошенный топорик', [['w:greataxe', 'секира'], ['w:halberd', 'алебарда']],
      'тяжёлая трещина сверху вниз, половины строки расходятся.',
      'сверху падает взмах и разрубает строку клином, летит щепа, самого топора не видно; миг тишины, по волокну бежит светлый скол, и строка раскалывается, как полено, — половинки валятся в стороны. Алебарда бьёт наискось.'],
    ['strips', 'Кнут', 'кнут', [['w:whip', 'кнут']],
      'горизонтальные полосы с рубцами по очереди сматываются вбок.',
      'три щелчка наискось, каждый оставляет светлый рубец и вспышку, самого кнута не видно. После третьего строка распадается по рубцам на ленты, они закручиваются и опадают.'],
    ['rubble', 'Кирка, кистень, праща, «Землетрясение»', 'боевая кирка, моргенштерн, цеп, праща, «Землетрясение»', [['w:war-pick', 'кирка'], ['w:flail', 'кистень'], ['w:sling', 'праща'], ['s:earthquake', 'землетрясение']],
      'трещины от точки удара, строка рассыпается обломками.',
      'от удара кирки строку пробивает насквозь, трещины расходятся кругами, она оседает грудой камня в пыли. Кистень: две вмятины от шипов. Праща: камень прилетает по дуге. «Землетрясение»: строка ходит волной, ломается на куски, от последнего толчка они подпрыгивают и осыпаются в пыль.'],
    ['pixels', 'Шквал ударов и «Распад»', 'шквал ударов монаха, «Распад»', [['w:flurry', 'шквал'], ['s:disintegrate', 'распад']],
      'строка рассыпается квадратиками-пикселями — и у монаха, и у «Распада».',
      'теперь это два разных финала. Шквал: семь быстрых ударов в разные места, строка вздрагивает от каждого, последний отбрасывает её вверх, и она падает. «Распад»: короткая вспышка зелёного луча, от точки попадания расходится светящаяся кромка, за ней строка исчезает, пыль уносит ветром.'],
    ['glass', 'Подручное оружие и «Дребезги»', 'импровизированное оружие, «Дребезги»', [['w:improvised', 'подручное'], ['s:shatter', 'дребезги']],
      'строка разбивается на осколки, как стекло, — одинаково в обоих случаях.',
      'тоже два разных. Подручное: в строку летит табурет, разлетается щепками, строка заваливается набок. «Дребезги»: расходятся кольца звука, строка дрожит всё сильнее, как бокал, по ней бегает волна, и она лопается крупными осколками, которые взлетают и звякают об пол.'],
    ['crt', 'Психический урон', '«Злая насмешка», «Смертельный ужас», «Жуть», любой психический урон', [['type:psychic', 'психический', 'psychic']],
      'помехи, а потом «выключение кинескопа», как у старого телевизора.',
      'строка двоится толчками, всё чаще и сильнее, а потом гаснет с краёв и сжимается в одну точку.'],
    ['rainbow', '«Призматические брызги»', '«Призматические брызги»', [['s:prismatic-spray', 'призматические брызги']],
      'семь цветных полос разлетаются каждая по-своему.',
      'веер из семи лучей бьёт из одной точки, строка делится на семь полос, и каждая гибнет своим уроном: красная горит, оранжевая стекает кислотой, жёлтая трещит молнией и чернеет, зелёная увядает ядом, синяя леденеет, синевато-фиолетовая каменеет и осыпается, фиолетовая схлопывается в другой план.'],
    ['sink', 'Падение и утопление', 'падение, утопление', [['e:fall', 'падение'], ['e:drowning', 'утопление']],
      'строка проваливается вниз, у падения — пыль, у утопления — синий цвет.',
      'два разных. Падение: строка срывается и падает всё быстрее, снизу глухой удар и облачко пыли. Утопление: по строке поднимается вода, бегут пузыри, строка синеет и уходит под воду, гладь успокаивается, лопается последний пузырь.'],
    ['bleed', 'Кровотечение', 'кровотечение', [['e:bleed', 'кровотечение']],
      'строка краснеет, кровь стекает каплями, всё плавно гаснет.',
      'строка бледнеет, проступают тёмные капли и стекают дорожками; по строке проходит свет сердцебиения — каждый удар реже и слабее, на последнем строка гаснет и оседает. Без яркого красного.'],
    ['breath', 'Дыхание чудовищ', 'оружие дыхания драконов и чудовищ', [['n:breath', 'огонь', 'fire'], ['n:breath', 'холод', 'cold'], ['n:breath', 'молния', 'lightning'], ['n:breath', 'кислота', 'acid'], ['n:breath', 'яд', 'poison']],
      'один общий поток по всей строке для любого вида урона.',
      'сначала вдох: у края строки сгущается тень, разгорается свет, воздух стягивается в пасть. Потом поток цвета урона проходит через всю строку, и дальше играет финал этого урона: огонь сжигает, холод раскалывает льдом, кислота растворяет, яд иссушает, молния бьёт разрядами.']
  ];
  var ROW = '<div class="table-wrap"><table class="table combat-table"><tbody><tr class="kind-enemy"><td class="turn-mark"></td><td class="who" data-fx-anchor>Гоблин <span class="kind-tag">враг</span></td><td><b>9</b></td></tr></tbody></table></div>';
  function cap(t) { return t.charAt(0).toUpperCase() + t.slice(1); }
  function finsHTML() {
    return FINS.map(function (f) {
      return '<article class="pp-fin" data-fam="' + f[0] + '"><h5>' + esc(f[1]) + '</h5><span class="where">Где играет: ' + esc(f[2]) + '</span>' + ROW +
        '<div class="pp-bar">' + f[3].map(function (v) { return '<button class="btn btn-ghost" type="button" data-fin="' + v[0] + '" data-t="' + (v[2] || '') + '">▶ ' + esc(v[1]) + '</button>'; }).join('') +
        '<div class="seg pp-ver" role="group" aria-label="Версия"><button type="button" data-ver="new" aria-pressed="true">Новая</button><button type="button" data-ver="old" aria-pressed="false">Прежняя</button></div></div>' +
        '<dl><dt>Стало</dt><dd>' + esc(cap(f[5])) + '</dd><dt>Было</dt><dd class="now">' + esc(cap(f[4])) + '</dd></dl></article>';
    }).join('');
  }
  var finNow = null;
  function playFin(btn) {
    if (!window.FX || !FX.finish) return;
    var card = btn.closest('.pp-fin'), row = $('tr', card), old = !!$('.pp-ver [data-ver="old"][aria-pressed="true"]', card);
    if (finNow) { try { finNow.end(); } catch (e) { /* уже закончился */ } finNow = null; }
    var fresh = row.cloneNode(true); fresh.classList.remove('fx-gone', 'fallen', 'fallen-in'); row.replaceWith(fresh); row = fresh;
    var A = window.AudioContext || window.webkitAudioContext;
    if (A) { if (!actx) actx = new A(); if (actx.resume) actx.resume();
      FX.onSound = function (k, tier) { if (FX.TUNES && FX.TUNES[k]) FX.TUNES[k](actx, tier); }; }
    var key = btn.dataset.fin, hit = {n: 1, k: '', s: '', t: btn.dataset.t ? [btn.dataset.t] : [], c: false, m: ''}, was = FX.finishPick;
    FX.finishPick = old ? 'old' : null;                // версия выбирается в миг запуска; потом возвращаем как было
    try { var h = finNow = FX.finish(row, hit, {recipe: key, onDone: function () { if (finNow === h) finNow = null; row.classList.remove('fx-gone', 'fallen'); }}); }
    finally { FX.finishPick = was; }
  }
  function pickVer(b) {
    Array.prototype.forEach.call(b.parentNode.querySelectorAll('button'), function (x) { x.setAttribute('aria-pressed', String(x === b)); });
    var play = $('[data-fin]', b.closest('.pp-fin')); if (play) playFin(play);
  }

  // настоящая сцена сайта: сундук с картами (static/fx-moments.js), без номера сундука — раскрывается сама
  var CHESTS = {
    many: ['loot-cards', {by: 'auto', coins: '', more: 0, items: [
      {n: 'Кошель с монетами', q: 1, k: 'coins', r: 0, s: '120 зм, 30 см'}, {n: 'Верёвка', q: 2, k: 'gear', r: 0, s: 'Снаряжение'},
      {n: 'Кольцо тепла', q: 1, k: 'magic', r: 1, s: 'Тепло даже в метель'}, {n: 'Клинок Рассвета', q: 1, k: 'weapon', r: 4, s: 'Горит на рассвете'}]}],
    one: ['loot', {sub: '«Плащ ночи»', coins: '', item: {n: 'Плащ ночи', q: 1, k: 'armor', r: 2, s: 'Тень скрывает владельца'}}],
    coins: ['loot', {sub: '+640 зм', coins: '', item: {n: 'Груда золота', q: 1, k: 'coins', r: 2, s: '640 зм, 15 эм'}}]
  };
  function playChest(k) {
    var c = CHESTS[k]; if (!c || !window.FX || !FX.scene) return;
    var A = window.AudioContext || window.webkitAudioContext;
    if (A) { if (!actx) actx = new A(); if (actx.resume) actx.resume();
      FX.onSound = function (key, tier) { if (FX.TUNES && FX.TUNES[key]) FX.TUNES[key](actx, tier); }; }
    FX.scene(c[0], JSON.parse(JSON.stringify(c[1])));
  }

  // настоящая сцена дележа (static/fx-deal.js) — те же данные, что пишет сайт, когда ведомость закрыта
  var DEALS = {
    all: {total_coins: '240 зм', heroes: [{n: 'Борин', coins: '60 зм', items: [{n: 'Боевой топор +1', q: 1, r: 1}]},
      {n: 'Элара', coins: '60 зм', items: [{n: 'Плащ смещения', q: 1, r: 2}, {n: 'Свиток «Щита»', q: 1, r: 0}]},
      {n: 'Торин', coins: '60 зм', items: [{n: 'Зелье лечения', q: 2, r: 0}]}, {n: 'Мирра', coins: '60 зм', items: [{n: 'Посох Рассвета', q: 1, r: 4}]}]},
    gm: {forced: true, total_coins: '30 зм', heroes: [{n: 'Борин', coins: '15 зм', items: []}, {n: 'Элара', coins: '', items: [{n: 'Кольцо тепла', q: 1, r: 1}]},
      {n: 'Торин', coins: '15 зм', items: [{n: 'Верёвка', q: 2, r: 0}, {n: 'Факел', q: 5, r: 0}, {n: 'Кинжал', q: 1, r: 0}, {n: 'Мел', q: 1, r: 0}]}]},
    many: {exchanged: true, total_coins: '240 зм', heroes: [{n: 'Борин', coins: '40 зм', items: [{n: 'Щит +1', q: 1, r: 2}]}, {n: 'Элара', coins: '40 зм', items: []},
      {n: 'Торин', coins: '40 зм', items: [{n: 'Кольчуга', q: 1, r: 0}]}, {n: 'Мирра', coins: '40 зм', items: [{n: 'Жезл паутины', q: 1, r: 3}]},
      {n: 'Кассиан', coins: '40 зм', items: [{n: 'Сапоги эльфов', q: 1, r: 1}]}, {n: 'Ива', coins: '40 зм', items: [{n: 'Зелье лечения', q: 3, r: 0}]}]}
  };
  DEALS.mine = JSON.parse(JSON.stringify(DEALS.all)); DEALS.mine.mine = [1];      // как видит делёж игрок Элары
  function playDeal(k) {
    if (!DEALS[k] || !window.FX || !FX.scene) return;
    var A = window.AudioContext || window.webkitAudioContext;
    if (A) { if (!actx) actx = new A(); if (actx.resume) actx.resume();
      FX.onSound = function (key, tier) { if (FX.TUNES && FX.TUNES[key]) FX.TUNES[key](actx, tier); }; }
    FX.scene('loot-distributed', JSON.parse(JSON.stringify(DEALS[k])));
  }

  /* ================= сборка блока ================= */
  function build() {
    var host = $('#wn-proposals'); if (!host) return;
    host.innerHTML =
      '<div class="pp-demo"><h4>1. Добыча: карты по редкости, монеты и улёт в «Общую добычу» — на сайте</h4>' +
      '<p>Просили: оставить наши карты по редкости и показывать их, даже когда предмет один; добавить монеты и полёт карт в общую добычу. Сделано: один предмет и одни монеты тоже выходят картой (так было и раньше, подсказку в окне «В общую добычу» поправил). На карте монет сумма набегает счётчиком, из карты сыплются монетки. Когда карты закрывают нажатием, они по очереди слетаются в мешок «Общая добыча» внизу: мешок вздрагивает от каждой и считает находки, монеты летят следом, их сумма под мешком набегает. Второе нажатие — сразу закрыть. На телевизоре улёт идёт сам через 20 секунд. Кнопки ниже играют настоящую сцену сайта: дождитесь, пока все карты откроются, и нажмите на экран.</p>' +
      '<div class="pp-bar"><button class="btn" type="button" data-chest="many">▶ Сундук: 3 предмета и монеты</button><button class="btn btn-ghost" type="button" data-chest="one">▶ Один предмет</button><button class="btn btn-ghost" type="button" data-chest="coins">▶ Только монеты</button></div>' +
      '<details class="pp-old"><summary>Мой прежний набросок (не взят)</summary>' +
      '<div class="pp-bar"><button class="btn btn-ghost" type="button" data-loot="all">▶ Показать: всё сразу</button>' +
      Object.keys(ITEMS).map(function (k) { return '<button class="btn btn-ghost" type="button" data-loot="' + k + '">' + ITEMS[k][0] + '</button>'; }).join('') + '</div>' +
      '<div class="pp-stage" id="pp-loot"></div></details></div>' +

      '<div class="pp-demo"><h4>2. Делёж добычи — настоящая сцена сайта</h4>' +
      '<p>Просили: набросок был блёклым — сделать нормальный делёж. Сделано: когда ведомость на «Отряде» закрыта, у всех и на телевизоре идёт сцена «Добыча распределена» с настоящими героями и вещами. В тёплом луче разворачивается пергамент с ведомостью: кто что берёт, вещи — цветом редкости. Каждый герой ставит сургучную печать своего цвета, медальон внизу отмечается галочкой. Потом вещи слетают с ведомости к медальонам, монеты сыплются следом, медальон вспыхивает цветом лучшей вещи. В конце — штамп «Отряд согласен» и итог. Если делёж завершил Мастер — одна его печать и штамп «Решение Мастера». Нажатие во время сцены — сразу итог; закрывается нажатием, на телевизоре — сама.</p>' +
      '<p>Просили: игроку — своя доля, на телевизоре — общая сцена. Сделано: у игрока на телефоне своя квитанция «Ваша доля» — крупно его вещи, его печать и его медальон; что досталось остальным — коротко внизу после итога. Мастер и телевизор видят общую ведомость. Восемь героев помещаются: длинная ведомость ужимается, на телефоне Мастера медальоны теснее.</p>' +
      '<div class="pp-bar"><button class="btn" type="button" data-deal="all">▶ Все согласны</button><button class="btn btn-ghost" type="button" data-deal="gm">▶ Завершил Мастер</button><button class="btn btn-ghost" type="button" data-deal="many">▶ Шесть героев</button><button class="btn btn-ghost" type="button" data-deal="mine">▶ Экран игрока</button></div>' +
      '<details class="pp-old"><summary>Прежний набросок (блёклый, не взят)</summary>' +
      '<p>Сейчас после дележа показывается одна общая сцена с итогом. Предлагаю постановку по шагам: ведомость раскрывается, строки проступают чернилами. Каждый герой ставит сургучную печать своего цвета — в тот миг, когда игрок нажал «Согласен», а не все разом. За ним общую строку закрывает печать отряда. Потом вещи и монеты летят к героям (монеты делятся на четыре и разлетаются каждому), а ведомость сменяется квитанцией со штампом «Отряд согласен». Квитанция остаётся в журнале.</p>' +
      '<div class="pp-bar"><button class="btn btn-ghost" type="button" data-split>▶ Показать</button></div><div class="pp-stage" id="pp-split"></div></details></div>' +

      '<div class="pp-demo"><h4>3. Шаг отряда по карте</h4>' +
      '<p>Для телевизора, когда Мастер переносит отряд по карте. Фишка идёт по пути, за ней остаются следы, которые потом бледнеют. Названия мест на пути проступают, когда отряд до них доходит, а по сторонам — когда он проходит рядом. Справа сверху идут часы мира и мили. Если в пути больше дня, над картой проходят вечер, ночь с луной и рассвет. Часы берутся из календаря кампании.</p>' +
      '<div class="pp-bar"><button class="btn" type="button" data-map="1">▶ Показать: полтора дня пути</button><button class="btn btn-ghost" type="button" data-map="0">▶ Без ночи: 9 часов</button></div>' +
      '<div class="pp-stage pp-map" id="pp-map"></div></div>' +

      '<div class="pp-demo"><h4>4. Последние десять финалов добивания перерисованы</h4>' +
      '<p>Теперь перерисованы все 32 финала. Ниже — последние десять. Кнопки проигрывают финал сайта; переключатель «Новая / Прежняя» показывает, как было. Шквал и «Распад», подручное и «Дребезги», падение и утопление теперь разные финалы. Дыхание чудовищ начинается с вдоха, дальше идёт финал своего вида урона: можно выбрать огонь, холод, молнию, кислоту или яд. Новая версия уже стоит на сайте и на телевизоре.</p>' +
      '<div class="pp-fins">' + finsHTML() + '</div></div>';

    var loot = $('#pp-loot'), split = $('#pp-split'), map = $('#pp-map');
    loot.innerHTML = lootHTML(); split.innerHTML = splitHTML(); map.innerHTML = mapHTML();
    host.addEventListener('click', function (e) {
      var b = e.target.closest('button'); if (!b) return;
      if (b.dataset.chest) playChest(b.dataset.chest);
      else if (b.dataset.deal) playDeal(b.dataset.deal);
      else if (b.dataset.loot) playLoot(loot, b.dataset.loot === 'all' ? ['common', 'uncommon', 'rare', 'veryrare', 'legendary'] : [b.dataset.loot], b.dataset.loot === 'all' ? 240 : 0);
      else if ('split' in b.dataset) playSplit(split);
      else if (b.dataset.map) playMap(map, b.dataset.map === '1');
      else if (b.dataset.fin) playFin(b);
      else if (b.dataset.ver && b.closest('.pp-ver')) pickVer(b);
    });
    window.PPDemo = {loot: function () { playLoot(loot, ['common', 'uncommon', 'rare', 'veryrare', 'legendary'], 240); }, split: function () { playSplit(split); }, map: function (n) { playMap(map, n !== false); }};
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', build); else build();
})();
