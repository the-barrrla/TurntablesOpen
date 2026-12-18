/* Полноэкранные сцены, вторая редакция (декабрь 2026): перерисованы на витрине и перенесены на сайт.
   Формат тот же, что в fx.js: FX.SCENES_NEXT[имя] = {dur, sound, build(d) → {cls, html}, start, bind}. Подключается
   после fx.js и fx-moments.js — заменяет сцены с теми же именами; оформление — static/fx-scenes.css.
     death         — «Свеча и камень»: свеча гаснет, имя высекается на камне; sub — день гибели по календарю мира
     resurrect     — сердце раскалывает тьму, рассвет, крылья
     level         — знамя: старое число сменяется новым
     journal-done  — страница журнала, галочка чернилами, сургучная печать
     loot с item   — один предмет: сундук с одной картой и фанфара «Новой добычи» */
(function () {
  'use strict';
  var FX = window.FX;
  if (!FX || !FX.SCENES_NEXT || !FX.h) return;
  var H = FX.h, esc = H.esc, rnd = H.rnd, px = H.px, times = H.times, motes = H.motes, N = FX.SCENES_NEXT, T = FX.TUNES;

  /* ---------- гибель героя: свеча гаснет, имя высекается на камне ---------- */
  function tomb(d, epi) {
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
    return '<div class="nxd-plot">' + far + '<i class="nxd-mound"></i>' +
      '<div class="nxd-candle">' + '<i class="nxd-glow"></i><svg viewBox="0 0 60 120" aria-hidden="true">' +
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
  N.death = {dur: 6600, sound: 'death', build: function (d) {
    return {cls: 'fxs-nx-death', html: night(26) + '<i class="nxd-moon"></i><div class="nxd-cold"></div><div class="fxs-center nxd-col">' + tomb(d, d.sub || 'погиб') + '</div>'};
  }};

  /* ---------- воскрешение: во тьме бьётся искра сердца, тьма раскалывается на осколки — за ней рассвет и крылья света ----------
     Осколок — размером со свой кусок экрана (края внахлёст, под ними до раскола тёмная подложка — без щелей), свечение трещин —
     вторая широкая полупрозрачная линия, искры без размытой тени: так сцена не тормозит и на слабых телефонах. */
  // звук revival.mp3 начинается на 1 с и звучит 5,3 с: его главный удар — в миг, когда сердце взрывается светом (1,46 с; static/fx-picks.js)
  N.resurrect = {dur: 6400, sound: 'resurrect', build: function (d) {
    var VW = window.innerWidth || 1280, VH = window.innerHeight || 760, cx = VW / 2, cy = VH * .44, R = Math.hypot(VW, VH);
    var sh = '', cracks = '', n = 9, b0 = rnd(0, 40), lap = .02, i, j, k;
    for (j = 0; j < n; j++) {
      var a1 = (b0 + (j + rnd(-.12, .12)) * 360 / n) * Math.PI / 180 - lap, a2 = (b0 + (j + 1) * 360 / n) * Math.PI / 180 + lap, am = (a1 + a2) / 2;
      var P = [[cx, cy], [cx + Math.cos(a1) * R, cy + Math.sin(a1) * R], [cx + Math.cos(am) * R * 1.1, cy + Math.sin(am) * R * 1.1], [cx + Math.cos(a2) * R, cy + Math.sin(a2) * R]];
      var xs = P.map(function (q) { return q[0]; }), ys = P.map(function (q) { return q[1]; });
      var x0 = Math.max(0, Math.min.apply(0, xs)), x1 = Math.min(VW, Math.max.apply(0, xs)), y0 = Math.max(0, Math.min.apply(0, ys)), y1 = Math.min(VH, Math.max.apply(0, ys));
      sh += '<i class="nxrl-shard" style="left:' + x0.toFixed(0) + 'px;top:' + y0.toFixed(0) + 'px;width:' + Math.ceil(x1 - x0 + 2) + 'px;height:' + Math.ceil(y1 - y0 + 2) + 'px;clip-path:polygon(' +
        P.map(function (q) { return (q[0] - x0).toFixed(0) + 'px ' + (q[1] - y0).toFixed(0) + 'px'; }).join(',') + ');--dx:' + (Math.cos(am) * 70).toFixed(1) + 'vw;--dy:' + (Math.sin(am) * 70).toFixed(1) + 'vh;--r:' +
        rnd(-50, 50).toFixed(0) + 'deg;--d:' + (1.46 + rnd(0, .08)).toFixed(2) + 's"></i>';
    }
    for (i = 0, b0 = rnd(0, 30); i < 12; i++) {
      var a = (b0 + i * 30 + (i ? rnd(-9, 9) : 0)) * Math.PI / 180, r = 0, pts = [[50, 44]];
      while (r < 75) { r += rnd(6, 13); k = a + rnd(-.06, .06); pts.push([50 + Math.cos(k) * r, 44 + Math.sin(k) * r]); }
      pts = ' pathLength="1" style="--d:' + (1 + rnd(0, .18)).toFixed(2) + 's" points="' + pts.map(function (q) { return (q[0] * VW / 100).toFixed(1) + ',' + (q[1] * VH / 100).toFixed(1); }).join(' ') + '"/>';
      cracks += '<polyline class="g"' + pts + '<polyline' + pts;
    }
    var feathers = times(7, function (f) {
      var len = 98 - f * 9;
      return '<path class="f" style="--r:' + (-6 - f * 12) + 'deg;--d:' + (1.7 + f * .06).toFixed(2) + 's" d="M0 0C' + (len * .3) + ' -9 ' + (len * .8) + ' -7 ' + len + ' 0C' + (len * .8) + ' 6 ' + (len * .3) + ' 7 0 0z"/>';
    });
    function wing(side) { return '<svg class="fxn-rs-wing ' + side + '" viewBox="-10 -110 130 130" aria-hidden="true"><g transform="translate(12 -2)">' + feathers + '</g></svg>'; }
    return {cls: 'fxn fxn-rs', html: '<div class="fxn-layer fxn-rs-dawn"></div><div class="fxn-layer fxn-rs-rays"></div><i class="fxn-layer nxrl-flash"></i><i class="nxrl-wave"></i><i class="nxrl-wave b"></i>' +
      '<div class="fxn-layer fxn-rs-dark">' + sh + '</div>' +
      '<svg class="fxn-layer fxn-rs-cracks" viewBox="0 0 ' + VW + ' ' + VH + '" preserveAspectRatio="none" aria-hidden="true">' + cracks + '</svg>' + H.stage(5.3) +
      '<div class="fxn-stage fxn-rs-col"><div class="fxn-rs-art">' + wing('l') + wing('r') + '<i class="halo"></i><i class="ring"></i><i class="ring" style="--d:1.75s"></i>' +
      '<span class="heart">' + H.ICON.heart + '</span></div>' + H.ntitle('Воскрешение!', 2.05) + H.nsub((d.name || 'Герой') + ' возвращается к жизни', 2.45) + '</div>'};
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

  /* ---------- звуки знамени и страницы журнала: под их движения ---------- */
  function tone(a, f, at, dur, type, vol, slide) { FX.tone(a, f, at, dur, type, vol, slide); }
  T['level-flag'] = function (a) {
    // «Взлёт» — выбор Мастера 12.12.2026:
    // пассаж вверх через две октавы, вершина — на смене числа (1,6 с), потом отзвук с эхом
    var C4 = 261.63, E4 = 329.63, G4 = 392, C5 = 523.25, E5 = 659.25, G5 = 783.99, C6 = 1046.5, E6 = 1318.5, G6 = 1568, C7 = 2093;
    function brass(f, at, dur, vol) { tone(a, f, at, dur, 'triangle', vol); tone(a, f, at + .01, dur * .8, 'sawtooth', vol * .16); tone(a, f * 2, at + .012, dur * .5, 'sine', vol * .22); }
    tone(a, 150, .44, .22, 'sine', .14, 82); FX.noise(a, .44, .04, .05, 420);                      // древко встало
    FX.nz(a, .5, .55, .06, 260, 1400, 'lowpass', .6);                                              // ткань разворачивается — без шипения
    [C4, E4, G4, C5, E5, G5].forEach(function (f, i) { tone(a, f, 1.06 + i * .09, .16, 'triangle', .05 + i * .01); tone(a, f * 2, 1.06 + i * .09, .1, 'sine', .015 + i * .003); });
    [C6, G5, E5].forEach(function (f, i) { brass(f, 1.6, 1.3, .1 - i * .02); });                   // число сменилось
    tone(a, C5, 1.6, 1.3, 'triangle', .05); tone(a, C4, 1.6, 1.2, 'sine', .07);
    tone(a, C7, 1.62, 1.6, 'sine', .03); tone(a, C7 * 2.76, 1.62, .8, 'sine', .009); tone(a, C7 * 5.4, 1.62, .45, 'sine', .0036);
    [[2.05, G5], [2.2, C6], [2.35, E6]].forEach(function (p) { tone(a, p[1], p[0], .3, 'triangle', .055); });
    [C6, E6, G6].forEach(function (f, i) {                                                          // отзвук с эхом: повторы тише и короче
      for (var k = 0; k <= 3; k++) tone(a, f, 2.52 + k * .23, 1.5 * (1 - k * .12), 'sine', (.06 - i * .01) * Math.pow(.38, k));
    });
    tone(a, C5, 2.52, 1.5, 'triangle', .04);
  };
  T['quest-seal'] = function (a) {
    FX.nz(a, .08, .4, .12, 1600, 4200, 'bandpass', .7);                                            // страница ложится
    [.6, .7, .8].forEach(function (t) { FX.nz(a, t, .12, .04, 5200, 6800, 'highpass'); });         // строки
    FX.nz(a, 1, .07, .12, 3600, 5000, 'bandpass', 2); FX.nz(a, 1.08, .17, .12, 4200, 6600, 'bandpass', 2);   // галочка пером
    tone(a, 150, 1.95, .16, 'sine', .55, 48); FX.noise(a, 1.95, .07, .5, 650); FX.noise(a, 1.97, .14, .2, 2400);   // печать
    FX.nz(a, 2, .22, .07, 900, 380, 'lowpass');                                                    // сургуч
    [784, 1046, 1318].forEach(function (f, i) { tone(a, f, 2.25 + i * .08, .7, 'sine', .05); });
  };

  /* ---------- один предмет добычи: сундук с одной картой, когда она раскрылась — знакомая фанфара ---------- */
  var CHEST = FX.SCENES['loot-cards'];
  if (CHEST) {
    FX.SCENES['loot-one'] = {hold: true, build: CHEST.build, bind: function (el, end, d) {
      CHEST.bind(el, end, d);
      var slot = el.querySelector('.fxg-slot');
      if (!slot || !window.MutationObserver) return;
      var mo = new MutationObserver(function () {
        if (!slot.classList.contains('open')) return;
        mo.disconnect();
        setTimeout(function () { H.sound('loot'); }, H.ms(280));
      });
      mo.observe(slot, {attributes: true, attributeFilter: ['class']});
    }};
    var sceneWas = FX.scene;
    FX.scene = function (name, d) {           // в событии «Новая добыча» пришла карта предмета (turntables/loot_cards.py)
      if (name === 'loot' && d && d.item) return sceneWas.call(FX, 'loot-one', {by: 'auto', items: [d.item], coins: d.coins || '', note: d.note || ''});
      return sceneWas.apply(FX, arguments);
    };
  }

  /* ---------- новый уровень: знамя падает сверху, старое число сменяется новым ---------- */
  N.level = {dur: 4400, sound: 'level-flag', build: function (d) {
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
  N['journal-done'] = {dur: 4500, sound: 'quest-seal', build: function (d) {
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
})();
