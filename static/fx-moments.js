/* Большие моменты стола — отдельные сцены на весь экран поверх библиотеки static/fx.js:
   crit-hit — «Критическое попадание!»: крит в окне броска атаки (turntables/combat_plus.py), у всех и на телевизоре;
   nat20, nat1 — натуральные 20 и 1: к20 падает и встаёт нужной гранью — у того, кто вписал бросок, и на телевизоре
                 (turntables/fx_moments.py). Сцена показывает уже вписанный результат: сайт ничего не бросает.
   session-start, session-end — «Новая глава»: летопись раскрывается, на странице проступают глава, название сессии и дата
                 в мире; в конце сессии книга закрывается под печать (turntables/chapter.py). Заменяют прежнюю рамку из fx.js
                 (она остаётся запасной, если этот файл не загрузился); звуки те же — session и session-end.
   shape-enter  — «Дикий облик» / «Превращение»: фигура в плаще сворачивается в вихрь листьев, из вспышки встаёт след лапы;
   shape-revert — «Облик спал» (хиты формы на нуле, время, концентрация, «Выйти из облика»): след лапы рассыпается листьями
                 по ветру, из тумана встаёт фигура (turntables/shapes.py). У всех и на телевизоре.
   loot-cards — сундук с несколькими предметами: карты вылетают рубашкой вверх и раскрываются по одной, лучшая — последней
                 (turntables/loot_cards.py). Событие loot-card переворачивает одну карту у всех, кто смотрит сцену.
   Оформление — static/fx-moments.css. Подключается после fx.js. */
(function () {
  'use strict';
  var FX = window.FX;
  if (!FX || !FX.SCENES || !FX.h) return;
  var H = FX.h, T = FX.TUNES, tn = FX.tone, noise = FX.noise, nz = FX.nz, esc = H.esc;

  /* ---------- критическое попадание: росчерк клинка, вспышка, слово ---------- */
  FX.SCENES['crit-hit'] = {dur: 2400, sound: 'crit-hit', build: function (d) {
    var who = d.who || '', tgt = d.target || '';
    var sub = who && tgt ? esc(who) + ' <span class="fxk-arrow">→</span> ' + esc(tgt) : esc(who || tgt);
    var sparks = H.times(18, function (i) {
      return '<i class="fx-p fx-spark" style="--r:' + (i * 20 + H.rnd(-7, 7)).toFixed(0) + 'deg;--l:' + H.px(H.rnd(90, 210)) + ';--d:' + H.rnd(.2, .34).toFixed(2) + 's"></i>';
    });
    var embers = H.times(14, function () {
      return '<i class="fx-p fx-ember" style="left:' + H.rnd(12, 88).toFixed(1) + '%;top:' + H.rnd(50, 96).toFixed(1) + '%;--dx:' + H.px(H.rnd(-50, 50)) + ';--dy:' + H.px(-H.rnd(120, 300)) +
        ';--s:' + H.px(H.rnd(2.5, 5)) + ';--d:' + H.rnd(.25, 1.1).toFixed(2) + 's;--dur:' + H.rnd(1.2, 2).toFixed(2) + 's"></i>';
    });
    return {cls: 'fxs-crit', html: '<div class="fxk-glow"></div><div class="fxk-flash"></div><i class="fxk-slash"></i><i class="fxk-slash b"></i>' + embers +
      '<div class="fxs-center"><div class="fxk-burst"><i class="fxk-rays"></i><i class="fxk-ring"></i><i class="fxk-star">' + H.ICON.star4 + '</i>' + sparks + '</div>' +
      '<div class="fxs-title fxk-title">Критическое попадание!</div>' + (sub ? '<div class="fxs-sub">' + sub + '</div>' : '') + '</div>'};
  }};
  // свист клинка, удар и короткий звон вверх
  T['crit-hit'] = function (a) {
    nz(a, 0, .2, .28, 5200, 900, 'bandpass', 1.2);
    noise(a, .16, .14, .4, 1100); tn(a, 120, .16, .3, 'sine', .38, 48);
    tn(a, 2093, .18, .5, 'sine', .05);
    [784, 1046, 1568].forEach(function (f, i) { tn(a, f, .28 + i * .07, .5, 'triangle', .07); });
  };

  /* ---------- натуральные 20 и 1: к20 падает, кувыркается и встаёт гранью ---------- */
  var GOLD = ['#fff0c0', '#f0c46a', '#d29a3a', '#b07a22', '#8a5a14'], BONE = ['#f4ecda', '#d9cdb2', '#bcad8e', '#9a8a6c', '#5e5040'];
  // число на грани к20 под шрифт темы: вписывается в переднюю грань (треугольник 100,48 · 154,140 · 46,140) с запасом от рёбер.
  // Мелькающие числа — одного размера (по самому широкому из 10–19), итоговое — самое крупное, какое влезет само
  var numFit = {};
  function d20Fit(fam) {
    var f = numFit[fam];
    if (f) return f;
    var ctx = document.createElement('canvas').getContext('2d'), ink = [], i, m, up = 0, dn = 0;
    ctx.font = 'bold 100px ' + fam; ctx.textAlign = 'center'; ctx.textBaseline = 'alphabetic';
    for (i = 1; i <= 20; i++) {
      m = ctx.measureText(String(i));
      ink[i] = {w: m.actualBoundingBoxLeft + m.actualBoundingBoxRight, c: (m.actualBoundingBoxRight - m.actualBoundingBoxLeft) / 2,
        up: m.actualBoundingBoxAscent, dn: m.actualBoundingBoxDescent};
      up = Math.max(up, m.actualBoundingBoxAscent); dn = Math.max(dn, m.actualBoundingBoxDescent);
    }
    // центр чисел — в центре грани (109), размер — наибольший, при котором чернила не заходят за грань,
    // сжатую на 6 ед. к центру вписанной окружности (100; 109,1; r 30,9): обводка и воздух. Ширина с поправкой .9 —
    // верхние углы цифр скруглены и рёбер не касаются
    var k = (30.9 - 6) / 30.9, top = 109.1 - 61.1 * k, bot = 109.1 + 30.9 * k, C = 109;
    function fit(w, up, dn) {
      var h = up + dn, s = Math.min((bot - C) * 2 / h, (C - top) / (h / 2 + .9 * w / 2 * 92 / 54));   // низ — до основания, верх — до боковых рёбер
      return {s: s, y: C + (h / 2 - dn) * s};
    }
    var wide = 0; for (i = 10; i < 20; i++) wide = Math.max(wide, ink[i].w);
    // итоговое число — по высоте своих цифр: у «старинных» цифр единица ниже прочих, ей можно быть крупнее
    f = {ink: ink, blip: fit(wide, up, dn), fin: ink.map(function (v) { return fit(v.w, v.up, v.dn); })};
    if (!document.fonts || document.fonts.check('bold 100px ' + fam)) numFit[fam] = f;   // шрифт ещё грузится — не запоминаем
    return f;
  }
  function d20Num(n, fam, fin) {
    var f = d20Fit(fam), p = fin ? f.fin[n] : f.blip;
    return 'x="' + (100 - f.ink[n].c * p.s).toFixed(1) + '" y="' + p.y.toFixed(1) + '" font-size="' + (100 * p.s).toFixed(1) + '"';
  }
  // пока кость кувыркается, на грани мелькают случайные числа; итог (n) встаёт, когда она замирает
  function d20(n, c) {
    var fam = getComputedStyle(document.body).getPropertyValue('--font-head').trim() || 'Georgia, serif';
    var blips = H.times(13, function (i) { var r = 2 + Math.floor(Math.random() * 18); return '<text class="fxnd-num blip" ' + d20Num(r, fam) + ' style="--i:' + i + '">' + r + '</text>'; });
    return '<svg viewBox="0 0 200 200" aria-hidden="true"><g stroke="' + c[4] + '" stroke-width="2.5" stroke-linejoin="round">' +
      '<polygon points="100,6 20,52 100,48" fill="' + c[1] + '"/><polygon points="100,6 180,52 100,48" fill="' + c[2] + '"/>' +
      '<polygon points="20,52 100,48 46,140" fill="' + c[1] + '"/><polygon points="180,52 100,48 154,140" fill="' + c[3] + '"/>' +
      '<polygon points="20,52 20,148 46,140" fill="' + c[2] + '"/><polygon points="180,52 180,148 154,140" fill="' + c[3] + '"/>' +
      '<polygon points="20,148 100,194 46,140" fill="' + c[3] + '"/><polygon points="180,148 100,194 154,140" fill="' + c[4] + '"/>' +
      '<polygon points="46,140 154,140 100,194" fill="' + c[3] + '"/><polygon points="100,48 154,140 46,140" fill="' + c[0] + '"/></g>' +
      blips + '<text class="fxnd-num fin" ' + d20Num(n, fam, true) + '>' + n + '</text></svg>';
  }
  function natSub(d) { return [d.who, d.what].filter(Boolean).map(esc).join(', '); }
  function sparksAt(n, len, delay) {
    return H.times(n, function (i) {
      return '<i class="fx-p fx-spark" style="--r:' + (i * 360 / n + H.rnd(-8, 8)).toFixed(0) + 'deg;--l:' + H.px(H.rnd(len * .5, len)) + ';--d:' + (delay + H.rnd(0, .12)).toFixed(2) + 's"></i>';
    });
  }
  // кость бьётся о стол на 0,57 с и встаёт на 1,05 с. Звук — одна из пяти записей ElevenLabs по 3,6 с (выбор Мастера 18.12.2026, static/fx-picks.js):
  // у четырёх главный удар около 1,05 с, у одной — на 0,58 с, на ударе о стол. Сцена короткая, как просил Мастер: 3,9 с
  FX.SCENES.nat20 = {dur: 3900, sound: 'nat20', build: function (d) {
    var sub = natSub(d);
    var stars = H.times(22, function () {
      return '<i class="fx-p fx-ember" style="left:' + H.rnd(12, 88).toFixed(1) + '%;top:' + H.rnd(55, 98).toFixed(1) + '%;--dx:' + H.px(H.rnd(-40, 40)) + ';--dy:' + H.px(-H.rnd(160, 380)) +
        ';--s:' + H.px(H.rnd(2.5, 5)) + ';--d:' + H.rnd(1.15, 3.2).toFixed(2) + 's;--dur:' + H.rnd(1.4, 2.2).toFixed(2) + 's"></i>';
    });
    return {cls: 'fxs-nat fxs-nat20', html: '<div class="fxnd-dim"></div>' + stars +
      '<div class="fxs-center"><div class="fxnd-stage"><i class="fxnd-rays"></i><i class="fxnd-flash"></i><i class="fxnd-ring"></i><i class="fxnd-ring b"></i><i class="fxnd-shadow"></i>' +
      '<div class="fxnd-die"><div class="fxnd-pulse">' + d20(20, GOLD) + '</div></div>' + sparksAt(22, 230, 1.1) + '</div>' +
      '<div class="fxs-title">Натуральная 20!</div>' + (sub ? '<div class="fxs-sub">' + sub + '</div>' : '') + '</div>'};
  }};
  FX.SCENES.nat1 = {dur: 3900, sound: 'nat1', build: function (d) {
    var sub = natSub(d), die = d20(1, BONE);
    var shards = H.times(12, function (i) {
      return '<i class="fx-p fxnd-shard" style="--dx:' + H.px(H.rnd(-150, 150)) + ';--dy:' + H.px(H.rnd(60, 220)) + ';--r:' + Math.round(H.rnd(-260, 260)) + 'deg;--d:' + (2 + i * .012).toFixed(2) + 's"></i>';
    });
    return {cls: 'fxs-nat fxs-nat1', html: '<div class="fxnd-dim"></div><div class="fxnd-vig"></div>' +
      '<div class="fxs-center"><div class="fxnd-stage"><i class="fxnd-flash"></i><i class="fxnd-shadow"></i>' +
      '<div class="fxnd-die"><div class="fxnd-pulse"><div class="fxnd-half l">' + die + '</div><div class="fxnd-half r">' + die + '</div>' +
      '<svg class="fxnd-crack" viewBox="0 0 200 200" aria-hidden="true"><path pathLength="1" d="M102 8 L95 44 L108 70 L92 104 L106 134 L96 166 L101 194"/>' +
      '<path class="b" pathLength="1" d="M108 70 L128 84 L140 108"/><path class="b c" pathLength="1" d="M92 104 L70 116 L60 138"/></svg></div></div>' + shards + '</div>' +
      '<div class="fxs-title">Натуральная 1</div>' + (sub ? '<div class="fxs-sub">' + sub + '</div>' : '') + '</div>'};
  }};
  // стук кости о стол (падение, отскок, замерла), затем: 20 — фанфара и колокол, 1 — глухой удар и треск
  function clatter(a) { noise(a, .56, .05, .3, 1700); tn(a, 190, .56, .08, 'triangle', .1, 120); noise(a, .92, .04, .18, 2300); noise(a, 1.08, .03, .1, 2700); }
  T.nat20 = function (a) {
    clatter(a);
    [523, 659, 784, 1046].forEach(function (f, i) { tn(a, f, 1.12 + i * .09, .45, 'triangle', .09); });
    [1046, 1318, 1568].forEach(function (f) { tn(a, f, 1.5, 1.2, 'triangle', .045); });
    tn(a, 2093, 1.5, 1.3, 'sine', .03); noise(a, 1.12, .12, .1, 5200);
  };
  T.nat1 = function (a) {
    clatter(a);
    tn(a, 196, 1.3, .3, 'triangle', .08, 147);
    nz(a, 1.5, .5, .16, 3800, 1200, 'bandpass', 2);
    tn(a, 82, 2, .6, 'sine', .42, 38); noise(a, 2, .16, .4, 520); noise(a, 2.03, .1, .2, 2600);
    tn(a, 147, 2.15, .9, 'sawtooth', .05, 73);
  };

  /* ---------- «Новая глава»: начало и конец сессии — летопись раскрывается и закрывается ----------
     d: number — номер сессии (0 — пролог: «Пролог» вместо «Главы N» и «Конец пролога»), chapter — номер главы (если Мастер поправил), title — название сессии, date — дата в мире,
     epigraph — эпиграф или «Ранее…», resumed — сессию продолжают; в конце: next — когда следующая встреча, teaser — фраза-тизер.
     book — надпись на обложке (одна на кампанию; пусто — только герб). Длинная надпись мельчает и переносится, до трёх строк.
     Прежние данные {number, sub} (пересмотр старых вступлений) тоже понимаются: sub — это название. */
  var CREST = '<svg class="fxb-crest" viewBox="0 0 120 140" aria-hidden="true"><path d="M60 6 108 20v44c0 34-22 58-48 70C34 122 12 98 12 64V20z" fill="none" stroke="#e8c070" stroke-width="3"/>' +
    '<path d="M38 40 82 96M82 40 38 96" stroke="#e8c070" stroke-width="5" stroke-linecap="round"/><circle cx="60" cy="68" r="7" fill="#e8c070"/></svg>';
  var FLOURISH = '<svg class="fxb-fl" viewBox="0 0 300 24" aria-hidden="true"><path d="M0 12 H120 M180 12 H300" stroke="#7a4a1a" stroke-width="1.4"/><path d="M150 2 L160 12 L150 22 L140 12 Z" fill="#8b1e1e"/>' +
    '<path d="M120 12 C130 2 140 2 140 12 M180 12 C170 22 160 22 160 12" stroke="#7a4a1a" stroke-width="1.4" fill="none"/></svg>';
  var SEAL_WAX = '<svg viewBox="0 0 150 150" aria-hidden="true"><defs><radialGradient id="fxb-wax" cx=".38" cy=".32"><stop offset="0" stop-color="#e2554a"/><stop offset=".6" stop-color="#a51e1e"/><stop offset="1" stop-color="#5e0a0c"/></radialGradient></defs>' +
    '<path d="M75 6 C98 4 112 18 128 26 C146 40 144 62 146 78 C148 100 132 118 116 130 C98 144 76 146 56 142 C34 138 16 124 8 102 C2 82 4 58 14 40 C26 20 50 8 75 6 Z" fill="url(#fxb-wax)"/>' +
    '<circle cx="75" cy="76" r="46" fill="none" stroke="#6e0e10" stroke-width="3" opacity=".8"/>';
  var SEAL = SEAL_WAX + '<path d="M75 44 99 52v20c0 16-11 27-24 33-13-6-24-17-24-33V52z" fill="#8a1416" stroke="#5a0808" stroke-width="2"/>' +
    '<path d="M64 60 86 88M86 60 64 88" stroke="#d65a4e" stroke-width="4" stroke-linecap="round"/></svg>';
  // Знак кампании вместо щита (d.sign — линии и звёзды, turntables/campaign_sign.py): на обложке золотом, на печати —
  // оттиском в сургуче. Нет знака — прежний щит.
  function signMarks(sign, line, dot) {
    return sign.paths.map(function (d) { return '<path d="' + esc(d) + '" fill="none"' + line + ' stroke-linecap="round" stroke-linejoin="round"/>'; }).join('') +
      (sign.dots || []).map(function (s) { return '<circle cx="' + (+s[0] || 0) + '" cy="' + (+s[1] || 0) + '" r="' + (+s[2] || 0) + '"' + dot + '/>'; }).join('');
  }
  function crestHTML(sign) {
    if (!sign || !Array.isArray(sign.paths)) return CREST;
    return '<svg class="fxb-crest fxb-sign" viewBox="-262 -252 524 500" aria-hidden="true">' + signMarks(sign, ' stroke="#e8c070" stroke-width="20"', ' fill="#e8c070"') + '</svg>';
  }
  function sealHTML(sign) {
    if (!sign || !Array.isArray(sign.paths)) return SEAL;
    return SEAL_WAX + '<g transform="translate(75 76) scale(.118)">' + signMarks(sign, ' stroke="#5a0808" stroke-width="44"', ' fill="#5a0808"') +
      signMarks(sign, ' stroke="#d65a4e" stroke-width="22"', ' fill="#d65a4e"') + '</g></svg>';
  }
  function chapterOf(d) {
    var title = String(d.title || '').trim(), sub = String(d.sub || '').trim();
    if (!title && sub && !/^(Начинаем!|Продолжаем)$/.test(sub)) title = sub;
    // нулевая сессия — пролог: глава 0 (поправленная Мастером или сам номер сессии) зовётся «Пролог»
    var raw = d.chapter != null && d.chapter !== '' ? d.chapter : d.number, zero = raw === 0 || raw === '0';
    return {n: zero ? 0 : (d.chapter || d.number || ''), prologue: zero, number: d.number || '', title: title, resumed: !!d.resumed || sub === 'Продолжаем'};
  }
  // буквы проступают чернилами по очереди; слова не рвутся посреди
  function ink(text, from, span) {
    var n = text.replace(/\s/g, '').length || 1, step = Math.min(.05, span / n), i = 0;
    return text.split(/\s+/).map(function (w) {
      return '<span class="fxb-w">' + Array.from(w).map(function (ch) { return '<i style="--d:' + (from + step * i++).toFixed(2) + 's">' + esc(ch) + '</i>'; }).join('') + '</span>';
    }).join(' ');
  }
  function sizeOf(text, tiers) { var n = text.length; for (var i = 0; i < tiers.length; i++) if (n <= tiers[i][0]) return tiers[i][1]; return tiers[tiers.length - 1][1]; }
  function bookHTML(page, open, book, sign) {
    book = String(book || '').trim();
    var name = book ? '<span class="fxb-name" style="--fz:' + sizeOf(book, [[9, 2.7], [14, 2.5], [22, 2.3], [36, 2.1], [999, 1.8]]) + 'em">' + esc(book) + '</span>' : '';
    return '<div class="fxb-w3"><div class="fxb-book' + (open ? ' open' : '') + '"><div class="fxb-page">' + page + '</div>' +
      H.times(3, function (i) { return '<div class="fxb-leaf" style="--i:' + i + '"><i class="f"></i><i class="b"></i></div>'; }) +
      '<div class="fxb-cover"><div class="f' + (book ? '' : ' bare') + '"><i class="fxb-frame"></i>' + crestHTML(sign) + name + '</div><div class="b"></div></div></div></div>';
  }
  function bookMotes(n, from) {
    return H.times(n, function () {
      return '<i class="fx-p fx-ember" style="left:' + H.rnd(18, 82).toFixed(1) + '%;top:' + H.rnd(40, 92).toFixed(1) + '%;--dx:' + H.px(H.rnd(-30, 30)) + ';--dy:' + H.px(-H.rnd(120, 300)) +
        ';--s:' + H.px(H.rnd(2, 4.5)) + ';--d:' + H.rnd(from, from + 2.4).toFixed(2) + 's;--dur:' + H.rnd(1.8, 2.8).toFixed(2) + 's"></i>';
    });
  }
  FX.SCENES['session-start'] = {dur: 6400, read: true, sound: 'session', build: function (d) {
    var c = chapterOf(d), head = c.prologue ? 'Пролог' : c.n ? 'Глава ' + c.n : 'Новая глава';
    var epi = String(d.epigraph || '').trim() || (c.resumed ? 'Продолжаем' : '');
    // номер сессии под датой — только если он не совпал с номером главы, который уже стоит наверху страницы
    var foot = [d.date, c.number && String(c.number) !== String(c.n) ? 'сессия ' + c.number : ''].filter(Boolean).map(esc).join(', ');
    var title = c.title, cap = '';
    if (title) { var chars = Array.from(title); cap = '<span class="fxb-cap"><b>' + esc(chars[0]) + '</b></span>'; title = chars.slice(1).join(''); }
    var page = (c.title
      ? '<div class="fxb-eb">' + esc(head) + '</div><div class="fxb-title" style="--fz:' + sizeOf(c.title, [[18, 4.6], [34, 3.7], [60, 3], [999, 2.4]]) + 'em">' + cap + ink(title, 2.75, 1.1) + '</div>'
      : '<div class="fxb-eb">' + (c.resumed ? 'Продолжение' : c.prologue ? 'Начало истории' : 'Новая глава') + '</div><div class="fxb-title solo" style="--fz:5.4em">' + ink(head, 2.5, .8) + '</div>') +
      FLOURISH + (foot ? '<div class="fxb-date">' + foot + '</div>' : '') +
      (epi ? '<div class="fxb-epi" style="--fz:' + sizeOf(epi, [[70, 2.1], [150, 1.8], [999, 1.55]]) + 'em">' + esc(epi) + '</div>' : '<div class="fxb-lines"><i></i><i></i><i></i><i></i></div>');
    return {cls: 'fxs-book fxs-book-open', html: '<div class="fxb-dim"></div><div class="fxb-glow"></div>' + bookMotes(18, 1.3) +
      '<div class="fxs-center fxb-col"><div class="fxb-stage">' + bookHTML(page, false, d.book, d.sign) + '</div></div>'};
  }};
  FX.SCENES['session-end'] = {dur: 6200, read: true, sound: 'session-end', build: function (d) {
    var c = chapterOf(d), teaser = String(d.teaser || '').trim();
    var fin = c.prologue ? 'Конец пролога' : 'Конец главы';
    var page = '<div class="fxb-eb">' + esc(c.prologue ? 'Пролог' : c.n ? 'Глава ' + c.n : 'Глава') + '</div>' +
      (c.title ? '<div class="fxb-title done" style="--fz:' + sizeOf(c.title, [[18, 3.8], [34, 3.1], [999, 2.5]]) + 'em">' + esc(c.title) + '</div>' : '') +
      '<div class="fxb-lines still"><i></i><i></i><i></i></div><div class="fxb-fin">' + fin + '</div><i class="fxb-ribbon"></i>';
    var dust = H.times(10, function (i) { return '<i class="fx-p fxb-dust" style="--dx:' + H.px(H.rnd(-140, 140)) + ';--dy:' + H.px(-H.rnd(10, 60)) + ';--s:' + H.px(H.rnd(14, 30)) + ';--d:' + (2.75 + i * .015).toFixed(2) + 's"></i>'; });
    return {cls: 'fxs-book fxs-book-close', html: '<div class="fxb-dim"></div>' +
      '<div class="fxs-center fxb-col"><div class="fxb-stage">' + bookHTML(page, true, d.book, d.sign) + dust + '<i class="fxb-ring"></i><div class="fxb-seal">' + sealHTML(d.sign) + '</div></div>' +
      '<div class="fxs-title">' + esc(c.n ? 'Конец главы ' + c.n : fin) + '</div>' +
      (teaser ? '<div class="fxb-teaser">' + esc(teaser) + '</div>' : '') +
      '<div class="fxs-sub">Продолжение следует…</div></div>'};          // без дня следующей встречи: его обычно не знают
  }};

  /* ---------- сундук с несколькими предметами: карты вылетают рубашкой вверх и раскрываются по одной ---------- */
  // Редкость карты — число 0–4. Сундук ведёт себя по самой редкой вещи; лучшая карта (редкая и выше) открывается последней
  // и в центре. Кто открывает карты, решает сервер (turntables/loot_cards.py): нажатие уходит в /fx/chest, а переворот
  // у всех и на телевизоре начинается по событию loot-card. Без номера сундука (лаборатория) сцена работает сама по себе.
  var RAR = [['common', 'Обычный'], ['uncommon', 'Необычный'], ['rare', 'Редкий'], ['veryrare', 'Очень редкий'], ['legendary', 'Легендарный']];
  var ART = {
    weapon: '<path d="M32 3l5 8v29H27V11z"/><path d="M19 41h26M32 45v10"/><circle cx="32" cy="58" r="3"/><path class="f" d="M32 10v28"/>',
    armor: '<path d="M22 8l10 5 10-5 10 9-6 8v27H18V25l-6-8z"/><path d="M32 13v39M18 38h28"/>',
    shield: '<path d="M32 5l22 8v17c0 14-9 23-22 29C19 53 10 44 10 30V13z"/><path class="f" d="M32 14l12 5v11c0 8-5 14-12 18z" opacity=".5"/>',
    consumable: '<path d="M26 6h12M28 6v12L17 38a14 14 0 0 0 11 21h8a14 14 0 0 0 11-21L36 18V6"/><path class="f" d="M19 42h26a11 11 0 0 1-9 15h-8a11 11 0 0 1-9-15z" opacity=".55"/>',
    ammo: '<path d="M10 54L44 20M44 20H33M44 20v11M20 56l34-34M54 22H43M54 22v11"/><path d="M10 54l-3-9M10 54l9-3"/>',
    magic: '<circle cx="32" cy="40" r="15"/><circle cx="32" cy="40" r="10"/><path class="f" d="M25 14l7-8 7 8-7 10z"/>',
    tool: '<path d="M12 52l24-24"/><path d="M30 12l22 22-9 9-22-22z"/>',
    gear: '<path d="M24 10h16M32 4v6M22 14h20l-2 6H24zM22 20h20v28H22zM20 48h24l-2 6H22z"/><path class="f" d="M32 27c4 5 4 10 0 14-4-4-4-9 0-14z"/>',
    treasure: '<path d="M20 10h24l12 14-24 30L8 24z"/><path d="M8 24h48M20 10l6 14 6 30 6-30 6-14"/><path class="f" d="M26 24h12l-6 26z" opacity=".5"/>',
    other: '<path d="M18 10h28a6 6 0 0 1 0 12H18zM18 10a6 6 0 0 0 0 12v28a6 6 0 0 0 6 6h26V22"/><path d="M26 32h16M26 40h16M26 48h10"/>',
    // монеты: кошель с завязкой; от 100 зм — куча (два столбика монет с искрой)
    coins: '<path d="M23 23c-9 8-13 16-13 24a10 10 0 0 0 10 10h24a10 10 0 0 0 10-10c0-8-4-16-13-24z"/><path d="M23 23l-5-12c5 3 9 3 14 0 5 3 9 3 14 0l-5 12M21 23h22"/><circle class="f" cx="32" cy="41" r="7" opacity=".55"/><path d="M32 37v8"/>',
    hoard: '<ellipse cx="21" cy="28" rx="13" ry="5"/><path d="M8 28v20c0 3 6 5 13 5s13-2 13-5V28M8 38c0 3 6 5 13 5s13-2 13-5"/><ellipse cx="45" cy="42" rx="12" ry="4.5"/><path d="M33 42v9c0 3 5 4.5 12 4.5s12-1.500 12-4.5v-9"/><path class="f" d="M46 8l2.500 7 7 2.500-7 2.500-2.500 7-2.500-7-7-2.500 7-2.500z"/>'
  };
  // заголовок сцены: монеты считаются отдельно от предметов
  function headOf(items, total) {
    var c = items.filter(function (x) { return x.k === 'coins'; }).length, t = total - c;
    return t ? things(t) + (c ? ' и монеты' : '') : 'монеты';
  }
  function artOf(it) { return it.k === 'coins' ? (rk(it) >= 1 ? ART.hoard : ART.coins) : ART[it.k] || ART.other; }
  // у вещи своя картинка или значок (turntables/item_pics.py) — на карте они, крупно
  function faceOf(it) {
    var p = it.p;
    if (p && p.v) return '<i class="fxg-pic-bg" style="background-image:url(&quot;' + esc(p.s) + '&quot;)"></i><img class="fxg-pic" src="' + esc(p.v) + '" alt="">';
    return p && p.i ? '<svg class="fxg-ico" viewBox="0 0 24 24" aria-hidden="true"><use href="' + esc(p.i) + '"></use></svg>' : '<svg viewBox="0 0 64 64" aria-hidden="true">' + artOf(it) + '</svg>';
  }
  function rk(it) { var r = Math.round(+it.r || 0); return r < 0 ? 0 : r > 4 ? 4 : r; }
  function many(n, one, few, lots) { var m = n % 100, k = n % 10; return n + ' ' + (m > 10 && m < 20 ? lots : k === 1 ? one : k >= 2 && k <= 4 ? few : lots); }
  function things(n) { return many(n, 'предмет', 'предмета', 'предметов'); }
  function chestItems(d) { return (d.items || []).slice(0, 8).sort(function (a, b) { return rk(a) - rk(b); }); }
  function chestTier(top) { return top <= 1 ? 'a' : top < 4 ? 'b' : 'c'; }
  var OPEN_AT = {a: 1350, b: 2350, c: 3300};          // когда распахивается крышка, мс от начала сцены
  // обратная сторона: узор общий, а перед раскрытием «просыпается» по редкости — чем реже вещь, тем богаче
  function backHTML(r) {
    var o = '';
    if (r >= 1) o += '<rect x="34" y="34" width="202" height="312" rx="6" fill="none" stroke="currentColor" stroke-width="1.5"/>';
    if (r >= 2) o += '<path d="M48 36l9 14-9 14-9-14zM222 36l9 14-9 14-9-14zM48 316l9 14-9 14-9-14zM222 316l9 14-9 14-9-14z" fill="currentColor"/>';
    if (r >= 3) o += '<path d="M135 86l64 104-64 104-64-104z" fill="none" stroke="currentColor" stroke-width="1.5"/><circle cx="135" cy="190" r="22" fill="none" stroke="currentColor" stroke-width="2"/>';
    if (r >= 4) o += '<g stroke="currentColor" stroke-width="2.5" stroke-linecap="round">' + H.times(12, function (i) {
      var a = i * Math.PI / 6 + Math.PI / 12, c = Math.cos(a), s = Math.sin(a);
      return '<path d="M' + (135 + c * 100).toFixed(1) + ' ' + (190 + s * 100).toFixed(1) + 'L' + (135 + c * 122).toFixed(1) + ' ' + (190 + s * 122).toFixed(1) + '"/>';
    }) + '</g>';
    return '<svg viewBox="0 0 270 380" aria-hidden="true"><rect x="14" y="14" width="242" height="352" rx="12" fill="none" stroke="currentColor" stroke-width="2"/>' +
      '<rect x="24" y="24" width="222" height="332" rx="8" fill="none" stroke="currentColor" stroke-width="1" opacity=".5"/>' +
      '<path d="M135 110l50 80-50 80-50-80z" fill="none" stroke="currentColor" stroke-width="3"/><path d="M135 140l31 50-31 50-31-50z" fill="currentColor" opacity=".3"/>' +
      '<circle cx="135" cy="190" r="12" fill="currentColor"/><path d="M40 40l20 20M230 40l-20 20M40 340l20-20M230 340l-20-20" stroke="currentColor" stroke-width="2"/>' +
      '<g class="orn">' + o + '</g></svg><i class="fxg-leak"></i>';
  }
  // рамка лицевой стороны по редкости: от одной линии у обычной вещи до двойной рамки с углами и навершием у легендарной
  function frameHTML(r) {
    var s = '<rect x="5" y="5" width="260" height="370" rx="14" fill="none" stroke="currentColor" stroke-width="' + (r >= 3 ? 4 : 3) + '"/>';
    if (r >= 1) s += '<rect x="13" y="13" width="244" height="354" rx="9" fill="none" stroke="currentColor" stroke-width="1" opacity=".6"/>';
    if (r >= 2) s += '<path d="M22 12l10 10-10 10-10-10zM248 12l10 10-10 10-10-10zM22 348l10 10-10 10-10-10zM248 348l10 10-10 10-10-10z" fill="currentColor"/>';
    if (r >= 3) s += '<path d="M103 5l32 17 32-17M103 375l32-17 32 17" fill="none" stroke="currentColor" stroke-width="2"/><circle cx="135" cy="22" r="4" fill="currentColor"/><circle cx="135" cy="358" r="4" fill="currentColor"/>';
    if (r >= 4) s += '<path d="M13 62q22-6 28-28M257 62q-22-6-28-28M13 318q22 6 28 28M257 318q-22 6-28 28" fill="none" stroke="currentColor" stroke-width="2"/>' +
      '<path d="M40 5h56M174 5h56M40 375h56M174 375h56" stroke="currentColor" stroke-width="7" opacity=".55"/>';
    return '<svg class="fxg-frame" viewBox="0 0 270 380" preserveAspectRatio="none" aria-hidden="true">' + s + '</svg>';
  }
  function cardHTML(it, i, n) {
    var r = rk(it), name = String(it.n || 'Находка');
    return '<div class="fxg-slot r' + r + '" data-i="' + i + '" style="--i:' + i + '"><i class="fxg-halo"></i>' +
      '<div class="fxg-fly" style="--z:' + H.rnd(-40, 40).toFixed(0) + 'deg"><button type="button" class="fxg-card" aria-label="Карта ' + (i + 1) + ' из ' + n + ', закрыта">' +
      '<span class="fxg-face fxg-back">' + backHTML(r) + '</span>' +
      '<span class="fxg-face fxg-front">' + frameHTML(r) + '<span class="fxg-art">' + faceOf(it) + '</span>' +
      '<small>' + (it.k === 'coins' ? 'Монеты' : RAR[r][1]) + '</small><b style="--fz:' + sizeOf(name, [[14, 1.7], [26, 1.42], [44, 1.18], [999, 1]]) + 'em">' + esc(name) + (it.q > 1 ? ' <em>×' + (+it.q) + '</em>' : '') + '</b>' +
      (it.s ? '<span class="fxg-desc' + (it.k === 'coins' ? ' sum' : '') + '"' + (name.length > 26 ? ' style="--dl:2"' : '') + '>' + esc(it.s) + '</span>' : '') + '<i class="fxg-shine"></i></span></button></div>' +
      '<i class="fxg-flash"></i><i class="fxg-shock"></i></div>';
  }
  var chestUid = 0;
  // легендарный сундук: вместо прежних рун — ровный симметричный узор, который разгорается перед открытием (.fxg-runes в fx-moments.css).
  // Вид выбран Мастером 12.12.2026 из трёх (остальные два — в истории, коммит ae5c3534): [дерево сверху, дерево снизу, блик металла, узор]
  var LEGEND = ['#5a2a50', '#24102a', '#ffe2a0',                 // золотая оковка: самоцвет в центре, два малых по бокам
      '<path d="M78 104H126M194 104H242" fill="none" stroke="#ffd27a" stroke-width="2.5" stroke-linecap="round"/><path d="M160 80l17 24-17 24-17-24z" fill="#ffe9a8" stroke="#a8741c" stroke-width="2"/>' +
      '<path d="M160 90l8 14-8 14z" fill="#fff8dc" opacity=".7"/><path d="M102 94l7 10-7 10-7-10zM218 94l7 10-7 10-7-10z" fill="#ffd27a"/>'];
  function chestSVG(part, top) {
    var L = top === 4 ? LEGEND : null;
    var id = 'fxg' + (++chestUid), m1 = L ? L[2] : top >= 2 ? '#d8e6ff' : '#c9a070';
    var defs = '<defs><linearGradient id="w' + id + '" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="' + (L ? L[0] : '#8a5428') + '"/><stop offset="1" stop-color="' + (L ? L[1] : '#4a2a10') + '"/></linearGradient>' +
      '<linearGradient id="m' + id + '" x1="0" x2="1"><stop offset="0" stop-color="#6a4410"/><stop offset=".45" stop-color="' + m1 + '"/><stop offset=".6" stop-color="#c9902f"/><stop offset="1" stop-color="#6a4410"/></linearGradient></defs>';
    if (part === 'body') return '<svg viewBox="0 0 320 170" aria-hidden="true">' + defs +
      '<rect x="10" y="0" width="300" height="170" rx="8" fill="url(#w' + id + ')" stroke="#2a1606" stroke-width="3"/>' +
      '<path d="M12 56H308M12 112H308" stroke="#2a1006" stroke-width="3" opacity=".7"/>' +
      '<rect x="38" y="0" width="24" height="170" fill="url(#m' + id + ')"/><rect x="258" y="0" width="24" height="170" fill="url(#m' + id + ')"/>' +
      '<rect x="10" y="150" width="300" height="20" rx="4" fill="url(#m' + id + ')"/>' +
      (L ? '<g class="fxg-runes">' + L[3] + '</g>' : '') + '</svg>';
    return '<svg viewBox="0 0 320 110" aria-hidden="true">' + defs +
      '<path d="M10 110V54Q10 4 160 2Q310 4 310 54V110Z" fill="url(#w' + id + ')" stroke="#2a1606" stroke-width="3"/>' +
      '<path d="M38 110V26Q44 16 62 12V110Z" fill="url(#m' + id + ')"/><path d="M258 12Q276 16 282 26V110H258Z" fill="url(#m' + id + ')"/>' +
      '<rect x="10" y="96" width="300" height="14" fill="url(#m' + id + ')"/></svg>';
  }
  var CHEST_LOCK = '<svg viewBox="0 0 60 70" aria-hidden="true"><path d="M16 30V20a14 14 0 0 1 28 0v10" fill="none" stroke="#c9902f" stroke-width="6"/><rect x="6" y="28" width="48" height="38" rx="6" fill="#d8a447" stroke="#5a3608" stroke-width="3"/><circle cx="30" cy="44" r="5" fill="#3a2206"/><path d="M30 46v10" stroke="#3a2206" stroke-width="4"/></svg>';
  function chestHTML(top, tier) {
    var motes = tier === 'a' ? '' : H.times(tier === 'c' ? 22 : 12, function () {
      return '<i class="fx-p fxg-mote" style="left:' + H.rnd(4, 96).toFixed(1) + '%;--up:' + (-H.rnd(5, 12)).toFixed(1) + 'em;--d:' + (tier === 'c' ? 1.5 + H.rnd(0, 1.6) : 1.6 + H.rnd(0, .6)).toFixed(2) + 's"></i>';
    });
    return '<div class="fxg-chest"><i class="fxg-sh"></i>' + (tier === 'c' ? '<i class="fxg-ring"></i><i class="fxg-ring" style="--d:.38s"></i><i class="fxg-ring" style="--d:.76s"></i><i class="fxg-rays"></i>' : '') +
      '<i class="fxg-beam"></i><div class="fxg-drop"><div class="fxg-lift"><div class="fxg-shk">' +
      '<div class="fxg-body">' + chestSVG('body', top) + '</div><div class="fxg-lid">' + chestSVG('lid', top) + '</div><i class="fxg-seam"></i><div class="fxg-lock">' + CHEST_LOCK + '</div>' +
      '</div></div></div><i class="fxg-pop"></i>' + motes + '</div>';      // монеты сыплются только из карты монет, не из сундука
  }
  var chests = {}, early = {}, shown = null;          // shown — как закрыть сундук, чьи карты уже раскрыты и ждут нажатия
  // событие loot-card (карта открыта): ведущий получает его в ответе сервера, остальные и телевизор — обычным опросом
  function chestReveal(d) {
    if (d.chest == null) return;
    var st = chests[d.chest];
    if (st) { st.want(d.i); return; }
    var keys = Object.keys(early); if (keys.length > 12) delete early[keys[0]];
    (early[d.chest] = early[d.chest] || []).push(d.i);          // сцена ещё ждёт своей очереди — карта откроется, когда начнётся
  }
  var sceneWas = FX.scene;
  FX.scene = function (name, data) {
    if (name === 'loot-card') { chestReveal(data || {}); return; }
    if (shown && (FX.SCENES[name] || (FX.SCENES_NEXT || {})[name])) shown();          // следующая заставка не ждёт за раскрытыми картами
    return sceneWas.apply(FX, arguments);
  };
  FX.SCENES['loot-cards'] = {hold: true, build: function (d) {
    var items = chestItems(d), n = items.length, top = n ? rk(items[n - 1]) : 0, tier = chestTier(top);
    return {cls: 'fxs-chest', html: '<div class="fxg-dim"></div>' +
      '<div class="fxg-stage tier-' + tier + ' top' + top + '" style="--o:' + (OPEN_AT[tier] / 1000) + 's">' +
      '<div class="fxg-eb">' + (d.note ? 'Опознано' : 'Добыча: ' + headOf(items, n + (+d.more || 0))) + '</div>' +
      '<div class="fxg-cards">' + chestHTML(top, tier) + '<i class="fxg-spot"></i><div class="fxg-grid">' + items.map(function (it, i) { return cardHTML(it, i, n); }).join('') + '</div></div>' +
      '<div class="fxg-foot"><div class="fxg-hint" role="status"></div><button type="button" class="fxg-all" hidden>Раскрыть все</button></div>' +
      '<div class="fxg-final top' + top + '"></div>' +
      '<div class="fxg-bag" aria-hidden="true"><span class="fxg-bag-ico"><svg viewBox="0 0 64 64">' + ART.coins + '</svg></span>' +
      '<span class="fxg-bag-cap">Общая добыча</span><span class="fxg-bag-got"></span><span class="fxg-bag-coins"></span></div>' +
      '</div><div class="fxs-skip">нажмите мимо карт, чтобы пропустить</div>'};
  }, bind: function (el, end, d) {
    var items = chestItems(d), n = items.length, total = n + (+d.more || 0), top = n ? rk(items[n - 1]) : 0, tier = chestTier(top);
    var stage = el.querySelector('.fxg-stage'), box = el.querySelector('.fxg-cards'), grid = el.querySelector('.fxg-grid'), chest = el.querySelector('.fxg-chest');
    var slots = [].slice.call(el.querySelectorAll('.fxg-slot')), hint = el.querySelector('.fxg-hint'), allBtn = el.querySelector('.fxg-all'), fin = el.querySelector('.fxg-final');
    var red = H.reduced(), L = window.LIVE || {}, local = d.id == null, tv = !!FX.bigScreen;
    var url = String(L.url || '/live').replace(/live$/, 'fx/chest');
    var st = {done: {}, sent: {}, q: [], busy: false, ready: false, over: false, closed: false, timers: [], idleT: 0,
              can: d.by !== 'auto' && !tv && (local || !!L.admin), lead: !local && !!L.admin && d.by === 'gm'};
    function T(t) { return red ? Math.min(t, 400) : H.ms(t); }      // без движения карты проявляются одна за другой, без пауз и дрожи
    function later(fn, t) { st.timers.push(setTimeout(fn, t)); }
    function left() { var a = []; for (var i = 0; i < n; i++) if (!st.done[i]) a.push(i); return a; }
    function say() {
      var rest = left().length, on = rest > 0 && !st.over;
      hint.textContent = !on ? '' : d.by === 'auto' ? 'Карты раскрываются сами' : st.can ? 'Нажмите на карту' : d.by === 'pc' && d.who ? 'Карты открывает ' + d.who : 'Карты открывает Мастер';
      allBtn.hidden = !(on && st.can && st.ready && rest > st.q.length);
      stage.classList.toggle('can', on && st.can);
    }
    // размер карт: сколько в ряд, чтобы были крупнее; откуда вылетать (сундук) и куда выходит лучшая карта (центр)
    function fit() {
      var W = box.clientWidth, Hh = box.clientHeight, gap = Math.max(8, Math.min(W, Hh) * .025), cw = 0, cols = 1;
      for (var c = 1; c <= n; c++) {
        var rows = Math.ceil(n / c), w = Math.min((W - gap * (c - 1)) / c, (Hh - gap * (rows - 1)) / rows * 270 / 380);
        if (w > cw + .5) { cw = w; cols = c; }
      }
      cw = Math.max(40, Math.min(cw, Hh * .42 * 270 / 380));
      box.style.setProperty('--cw', cw.toFixed(1) + 'px'); box.style.setProperty('--gap', gap.toFixed(1) + 'px');
      grid.style.width = (cols * cw + (cols - 1) * gap + 1).toFixed(1) + 'px';
      var b = box.getBoundingClientRect(), ch = chest.getBoundingClientRect(), em = ch.height / 14;
      var ox = ch.left + ch.width / 2, oy = ch.top + 5 * em - (tier === 'c' ? 3 * em : 0);
      var big = Math.min(Hh * .6 * 270 / 380, W * .72), cx = b.left + W / 2, cy = b.top + Hh * .47;
      slots.forEach(function (s) {
        var r = s.getBoundingClientRect(), sx = r.left + r.width / 2, sy = r.top + r.height / 2;
        if (!s.classList.contains('center')) {
          s.style.setProperty('--fx', (ox - sx).toFixed(1) + 'px'); s.style.setProperty('--fy', (oy - sy).toFixed(1) + 'px');
          s.style.setProperty('--bx', (cx - sx).toFixed(1) + 'px'); s.style.setProperty('--by', (cy - sy).toFixed(1) + 'px');
        }
        s.style.setProperty('--bs', (big / cw).toFixed(3));
      });
      st.finalTop = b.top - el.getBoundingClientRect().top + Hh * .47 + big * 380 / 270 / 2;
    }
    function showFinal(big) {
      // итог — только куда всё легло: сколько чего, уже сказано сверху и на самих картах. Отдельно называем лишь то, у чего карты нет
      var best = big ? items[n - 1] : null, extra = [];
      if (+d.more) extra.push('Ещё ' + things(+d.more) + ' без карт');
      if (d.coins) extra.push(esc(d.coins));                       // старые события: деньги пришли строкой, а не картой
      var sum = d.note ? esc(d.note) : (extra.length ? extra.join(', ') + '. ' : '') + (total > 1 || d.coins ? 'Всё теперь в общей добыче отряда' : 'Теперь в общей добыче отряда');
      fin.innerHTML = big ? '<div class="fxg-name">' + esc(best.n) + '</div><div class="fxg-sum">' + sum + '</div>' : '<div class="fxg-sum solo">' + sum + '</div>';
      if (big && st.finalTop) { fin.style.top = Math.round(st.finalTop + 10) + 'px'; fin.style.bottom = 'auto'; }
      fin.classList.add('on');
    }
    function flip(i, cb) {
      var s = slots[i], r = rk(items[i]), big = i === n - 1 && r >= 2 && !left().length;
      function turn() {
        s.classList.remove('hot'); s.classList.add('open');
        s.querySelector('.fxg-card').setAttribute('aria-label', RAR[r][1] + ': ' + (items[i].n || 'находка'));
        H.sound('card-flip-' + RAR[r][0]);
        if (items[i].k === 'coins' && !red) {
          countUp(s.querySelector('.fxg-desc.sum'), String(items[i].s || ''), H.ms(1100), H.ms(260));
          s.insertAdjacentHTML('beforeend', H.times(10 + r * 4, function (j) {
            return '<i class="fxg-cb" style="--dx:' + H.rnd(-7, 7).toFixed(1) + 'em;--up:' + (-H.rnd(4, 9)).toFixed(1) + 'em;--d:' + (.18 + j * .035).toFixed(2) + 's"></i>';
          }));
          later(function () { H.sound('coins-count'); }, H.ms(300));
        }
      }
      if (big) {                 // финал: остальные гаснут, лучшая карта выходит в центр и раскрывается после паузы
        var at = 2100 + (r - 2) * 250;
        stage.classList.add('finale'); s.classList.add('best', 'center');
        later(function () { s.classList.add('hot'); H.sound('card-wait'); }, T(800));
        later(turn, T(at)); later(function () { showFinal(true); }, T(at + 500)); later(cb, T(at + 900));
        return;
      }
      var pre = r >= 2 ? [700, 950, 1300][r - 2] : 0;         // чем реже вещь, тем дольше она дрожит перед раскрытием
      if (pre) { s.classList.add('hot'); H.sound('card-wait'); }
      later(turn, T(pre)); later(cb, T(pre + (r === 0 ? 520 : r === 1 ? 680 : 900)));
    }
    function finish() {
      st.over = true; clearTimeout(st.idleT); say(); stage.classList.add('over');
      var big = stage.classList.contains('finale');
      if (!big) showFinal(false);
      // Раскрытые карты остаются на экране, пока их не закроют нажатием (решение Мастера 12.12.2026; прежде сцена уходила сама через 4 с).
      // На телевизоре нажимать некому — там карты видны 20 с. Пришла следующая заставка — карты уступают ей место (FX.scene ниже).
      if (tv) { later(close, 20000); return; }
      shown = st.hurry = function () { st.stowed = true; close(); };          // пришла следующая заставка — без улёта
      var sk = el.querySelector('.fxs-skip'); if (sk) sk.textContent = 'нажмите, чтобы закрыть';
    }
    function pump() {
      if (st.busy || !st.ready || st.over || st.closed) return;
      var i = st.q.shift();
      if (i === undefined) return;
      if (st.done[i]) { pump(); return; }
      st.busy = true; st.done[i] = 1; idle(); say();
      flip(i, function () { st.busy = false; if (left().length) pump(); else finish(); });
    }
    function want(i) {
      i = +i;
      if (st.closed || !(i >= 0 && i < n) || st.done[i] || st.q.indexOf(i) >= 0) return;
      st.q.push(i); say(); pump();
    }
    st.want = want;
    // минуту никто не открывает (ведущий отошёл, устройство уснуло) — оставшиеся карты раскрываются сами
    function idle() { clearTimeout(st.idleT); st.idleT = setTimeout(function () { left().forEach(want); }, 60000); }
    function cleanup() {
      st.timers.forEach(clearTimeout); clearTimeout(st.idleT); window.removeEventListener('resize', fit); window.removeEventListener('pagehide', leave);
      if (!local && chests[d.id] === st) delete chests[d.id];
    }
    function close() {
      if (st.closed) return;
      if (shown && shown === st.hurry) shown = null;
      if (st.over && !st.stowed && !red) { st.stowed = true; stow(close); return; }      // повторное нажатие во время улёта — сразу конец
      st.closed = true; cleanup(); end();
    }
    // сумма на карте монет набегает от нуля: «120 зм, 30 см» — числа растут, слова на месте
    function countUp(node, text, ms, wait) {
      if (!node || !/\d/.test(text)) return;
      var parts = text.split(/(\d+)/), t0 = 0;
      node.textContent = parts.map(function (x, j) { return j % 2 ? '0' : x; }).join('');
      function step(now) {
        if (st.closed) return;
        if (!t0) t0 = now + wait;
        var k = Math.max(0, Math.min(1, (now - t0) / ms)), e = 1 - Math.pow(1 - k, 3);
        node.textContent = parts.map(function (x, j) { return j % 2 ? String(Math.round(+x * e)) : x; }).join('');
        if (k < 1) requestAnimationFrame(step);
      }
      requestAnimationFrame(step);
    }
    // улёт: открытые карты по очереди слетаются в мешок «Общая добыча» внизу, мешок вздрагивает и считает находки; монеты сыплются следом
    function stow(done) {
      var bag = el.querySelector('.fxg-bag'), got = bag.querySelector('.fxg-bag-got'), cn = bag.querySelector('.fxg-bag-coins');
      var bb = bag.querySelector('.fxg-bag-ico').getBoundingClientRect(), bx = bb.left + bb.width / 2, by = bb.top + bb.height * .45;
      var things0 = 0, coinsText = '', step = 90, fly = 700, k = 0, last = 0;
      stage.classList.add('stow'); H.sound('loot-stow');
      slots.forEach(function (s, i) {
        var it = items[i], r = s.getBoundingClientRect(), cx = r.left + r.width / 2, cy = r.top + r.height / 2, c = s.classList.contains('center');
        var tx = parseFloat(s.style.getPropertyValue('--bx')) || 0, ty = parseFloat(s.style.getPropertyValue('--by')) || 0;
        if (c) { cx -= tx; cy -= ty; }                       // лучшая карта стоит в центре — улетает оттуда, где её видно
        s.style.setProperty('--t0', c ? 'translate(' + tx.toFixed(1) + 'px,' + ty.toFixed(1) + 'px) scale(' + (s.style.getPropertyValue('--bs') || 1) + ')' : 'none');
        s.style.setProperty('--o0', getComputedStyle(s).opacity);
        s.style.setProperty('--tx', (bx - cx).toFixed(1) + 'px'); s.style.setProperty('--ty', (by - cy).toFixed(1) + 'px');
        s.style.setProperty('--k', k); s.style.setProperty('--zr', H.rnd(-24, 24).toFixed(0) + 'deg');
        var at = k * step + fly; last = at; k++;
        if (it.k === 'coins') {                              // монеты высыпаются из карты и летят в мешок, сумма под мешком набегает
          coinsText = String(it.s || '');
          bag.insertAdjacentHTML('beforeend', H.times(14, function (j) {
            return '<i class="fxg-cfly" style="--sx:' + (cx - bx + H.rnd(-20, 20)).toFixed(0) + 'px;--sy:' + (cy - by + H.rnd(-20, 20)).toFixed(0) + 'px;--d:' + ((at - fly * .6) / 1000 + j * .03).toFixed(2) + 's"></i>';
          }));
          later(function () { cn.textContent = '+'; countUp(cn, '+' + coinsText.replace(/, /g, ', +'), H.ms(700), 0); H.sound('coins-count'); }, H.ms(at - fly * .3));
        }
        later(function () {
          bag.classList.remove('gulp'); void bag.offsetWidth; bag.classList.add('gulp');
          if (it.k !== 'coins') { things0 += 1; got.textContent = '+' + things(things0); }          // как в заголовке: карта — один предмет
        }, H.ms(at));
      });
      if (+d.more) later(function () { things0 += +d.more; got.textContent = '+' + things(things0); }, H.ms(last + 120));
      if (d.coins && !coinsText) later(function () { cn.textContent = String(d.coins); }, H.ms(last));      // старые события: деньги строкой
      later(done, H.ms(last + 900));
    }
    function send(body) {         // нажатие уходит на сервер; карта переворачивается, когда он подтвердил
      var fd = new FormData(); fd.set('csrf_token', L.csrf || ''); fd.set('chest', d.id);
      Object.keys(body).forEach(function (k) { fd.set(k, body[k]); });
      return fetch(url, {method: 'POST', body: fd, credentials: 'same-origin', keepalive: true, headers: {'X-Requested-With': 'fetch'}})
        .then(function (r) { return r.json().catch(function () { return null; }); })
        .then(function (j) {
          if (j && j.ok) (j.fx || []).forEach(function (e) { if (window.liveFx) window.liveFx(e); want(e.data.i); });
          return j;
        });
    }
    function nope(i) {
      var s = slots[i]; s.classList.remove('nope'); void s.offsetWidth; s.classList.add('nope');
      hint.textContent = 'Эта карта — последней'; later(say, 1800);
    }
    function tap(i) {
      if (!st.ready || st.over || st.done[i] || st.q.indexOf(i) >= 0) return;
      if (!st.can) { hint.classList.remove('nudge'); void hint.offsetWidth; hint.classList.add('nudge'); return; }
      if (i === n - 1 && top >= 2 && left().length - st.q.length > 1) { nope(i); return; }      // лучшая — последней
      if (local) { want(i); return; }
      if (st.sent[i]) return;
      st.sent[i] = 1;
      send({card: i}).then(function (j) {
        if (j && j.ok) return;
        delete st.sent[i];
        if (j && j.why === 'last') nope(i); else if (j && j.why === 'who') { st.can = false; say(); }
      }).catch(function () { delete st.sent[i]; });
    }
    function openAll() {
      if (!st.can || !st.ready || st.over) return;
      if (local) left().forEach(want); else send({all: 1}).catch(function () { /* ничего */ });
    }
    // ведущий закрыл сцену или ушёл со страницы с закрытыми картами — пусть остальные не ждут: раскрыть все
    function leave() { if (st.lead && !local && !st.over && !st.closed && left().length) send({all: 1}).catch(function () { /* ничего */ }); }
    function skip() { leave(); close(); }
    el.addEventListener('click', function (e) {
      if (st.over) { close(); return; }
      if (e.target.closest('.fxg-all')) { openAll(); return; }
      var s = e.target.closest('.fxg-slot');
      if (s) { tap(+s.dataset.i); return; }
      if (e.target.closest('.fxg-grid')) return;        // промежуток между картами — не «мимо»
      skip();
    });
    el.addEventListener('keydown', function (e) { if (e.key === 'Escape') skip(); });
    fit(); window.addEventListener('resize', fit); window.addEventListener('pagehide', leave);
    if (tv) { var sk = el.querySelector('.fxs-skip'); if (sk) sk.remove(); }       // на телевизоре нажимать некому
    H.sound(tier === 'a' ? 'chest-open' : tier === 'b' ? 'chest-open-rare' : 'chest-open-legendary');
    say();
    if (!local) {
      chests[d.id] = st;
      (early[d.id] || []).forEach(want); delete early[d.id];
      if (!tv && d.by !== 'auto') fetch(url + '?chest=' + encodeURIComponent(d.id), {credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}})
        .then(function (r) { return r.ok ? r.json() : null; })
        .then(function (j) { if (!j || !j.ok || st.closed) return; st.can = !!j.can; st.lead = !!j.lead; (j.open || []).forEach(want); say(); })
        .catch(function () { /* без ответа — как зритель */ });
    }
    (d.open || []).forEach(want);
    later(function () {
      st.ready = true; stage.classList.add('ready'); say(); idle(); pump();
      if (d.by === 'auto') later(function () { left().forEach(want); }, T(700));
    }, red ? 250 : H.ms(OPEN_AT[tier] + 250 + n * 130 + 900));
  }};
  // звуки: сундук — три вида по самой редкой вещи; карта — свой звук на каждую редкость (чем реже, тем богаче); ожидание перед редкой
  T['chest-open'] = function (a) {
    noise(a, .6, .14, .32, 320); noise(a, 1.32, .16, .22, 700); tn(a, 196, 1.35, .35, 'triangle', .08);
    for (var i = 0; i < 5; i++) tn(a, 1700 + Math.random() * 1500, 1.5 + i * .07, .14, 'sine', .04);
  };
  T['chest-open-rare'] = function (a) {
    noise(a, .6, .14, .34, 320); tn(a, 70, 1, 1.1, 'sine', .16, 110); nz(a, 1.65, .5, .12, 400, 2400, 'bandpass', 2);
    tn(a, 2637, 2.15, .3, 'sine', .06); noise(a, 2.15, .08, .25, 3000);
    noise(a, 2.33, .2, .26, 800); [523, 659, 784, 1046].forEach(function (f, i) { tn(a, f, 2.38 + i * .07, .6, 'triangle', .07); });
    for (var i = 0; i < 8; i++) tn(a, 1800 + Math.random() * 1800, 2.5 + i * .06, .14, 'sine', .04);
  };
  T['chest-open-legendary'] = function (a) {
    noise(a, .6, .14, .34, 320); tn(a, 55, 1.45, 1.8, 'sine', .2, 165); tn(a, 110, 1.45, 1.8, 'triangle', .06, 330);
    [0, .38, .76].forEach(function (t) { tn(a, 392, 1.45 + t, .5, 'sine', .07, 784); });
    nz(a, 2.35, .9, .16, 300, 4200, 'bandpass', 2); noise(a, 3.15, .1, .32, 3200);
    noise(a, 3.28, .3, .34, 600); tn(a, 65, 3.3, .7, 'sine', .3, 40);
    [392, 523, 659, 784, 1046, 1318].forEach(function (f, i) { tn(a, f, 3.32 + i * .06, 1.1, 'triangle', .07); });
    for (var i = 0; i < 12; i++) tn(a, 2000 + Math.random() * 2200, 3.5 + i * .06, .16, 'sine', .045);
  };
  T['loot-stow'] = function (a) { nz(a, 0, .4, .06, 500, 2600, 'bandpass', 1.4); [784, 988, 1319].forEach(function (f, i) { tn(a, f, .55 + i * .08, .4, 'triangle', .05); }); };
  T['coins-count'] = function (a) { for (var i = 0; i < 8; i++) tn(a, 2300 + Math.random() * 1500, i * .055 + Math.random() * .02, .08, 'sine', .032); };
  T['card-wait'] = function (a) { tn(a, 180, 0, .9, 'sine', .07, 520); nz(a, 0, .9, .06, 600, 3200, 'bandpass', 3); };
  T['card-flip-common'] = function (a) { nz(a, 0, .14, .16, 1800, 600, 'bandpass', 1); tn(a, 587, .1, .3, 'triangle', .07); };
  T['card-flip-uncommon'] = function (a) { nz(a, 0, .14, .16, 1800, 600, 'bandpass', 1); [587, 784].forEach(function (f, i) { tn(a, f, .1 + i * .08, .35, 'triangle', .07); }); };
  T['card-flip-rare'] = function (a) {
    nz(a, 0, .16, .18, 2200, 700, 'bandpass', 1); [659, 831, 988].forEach(function (f, i) { tn(a, f, .1 + i * .07, .5, 'triangle', .075); });
    tn(a, 1976, .3, .5, 'sine', .04);
  };
  T['card-flip-veryrare'] = function (a) {
    nz(a, 0, .18, .2, 2400, 700, 'bandpass', 1); [587, 740, 880, 1175].forEach(function (f, i) { tn(a, f, .1 + i * .07, .6, 'triangle', .075); });
    for (var i = 0; i < 5; i++) tn(a, 2000 + Math.random() * 1600, .4 + i * .07, .16, 'sine', .04);
  };
  T['card-flip-legendary'] = function (a) {
    nz(a, 0, .2, .22, 2600, 600, 'bandpass', 1); tn(a, 65, .1, .8, 'sine', .3, 40);
    [392, 523, 659, 784, 1046, 1568].forEach(function (f, i) { tn(a, f, .12 + i * .06, 1.2, 'triangle', .08); });
    for (var i = 0; i < 10; i++) tn(a, 2100 + Math.random() * 2200, .5 + i * .06, .18, 'sine', .045);
  };
  /* ---------- облик: тёмный силуэт на фоне луны. shape-enter — фигура в плаще сворачивается в вихрь листьев, из вспышки
     встаёт знак зверя — след лапы; shape-revert — след рассыпается листьями по ветру, из тумана встаёт фигура.
     У «Превращения» — искры вместо листьев и свой свет. Знак один на всех зверей (так решил Мастер 20.12.2026) ---------- */
  // рисунки 200×120, земля на 113
  var SIL = {
    paw: '<g transform="translate(52 4) scale(.96)"><ellipse cx="50" cy="66" rx="21" ry="17"/><ellipse cx="25" cy="42" rx="8.5" ry="11" transform="rotate(-18 25 42)"/>' +
      '<ellipse cx="41" cy="28" rx="8.5" ry="11.5" transform="rotate(-6 41 28)"/><ellipse cx="59" cy="28" rx="8.5" ry="11.5" transform="rotate(6 59 28)"/><ellipse cx="75" cy="42" rx="8.5" ry="11" transform="rotate(18 75 42)"/></g>',
    // фигура в плаще с посохом — кто бы ни был в облике
    hero: '<path d="M99 10C105 11 110 16 111 23C112 29 110 33 107 35C116 37 121 42 123 50L127 80L133 113Q116 110 100 113Q84 110 67 113L73 80L77 50C79 42 84 37 93 35C90 33 88 29 89 23C90 16 94 11 99 10Z"/>' +
      '<path class="s" stroke-width="5" d="M121 58L134 57"/><path class="s" stroke-width="2.6" d="M135 113L135 14C135 8 141 6 144 9C147 12 143 16 140 14"/>' +
      '<ellipse cx="141" cy="21" rx="4.5" ry="1.8" transform="rotate(-30 141 21)"/><ellipse cx="129" cy="19" rx="4.5" ry="1.8" transform="rotate(30 129 19)"/>'
  };
  function silhouette(key, cls) {
    return '<div class="fxsh-fig ' + cls + '"><svg viewBox="0 0 200 120" aria-hidden="true">' + SIL[key] + '</svg></div>';
  }
  function shapeScene(enter) {
    return {dur: 3400, sound: enter ? 'shape-enter' : 'shape-revert', build: function (d) {
      var who = d.who || '', form = d.form || '', poly = d.mode === 'poly';
      var a = enter ? who : form, b = enter ? form : who;
      var sub = a && b ? esc(a) + ' <span class="fxsh-arrow">→</span> ' + esc(b) : esc(b || a);
      var title = enter ? (poly ? 'Превращение' : 'Дикий облик') : 'Облик спал';
      // листья (искры у «Превращения»): у входа слетаются в фигуру со всех сторон, у выхода срываются со следа по ветру —
      // слева направо, вслед за тем, как след тает
      var bits = H.times(46, function (i, n) {
        var x = H.rnd(34, 66), y = H.rnd(18, 72), sz = H.px(H.rnd(9, 16)), st;
        if (enter) {                   // вихрь: каждый лист идёт к своей точке по спирали, все — в одну сторону
          var a0 = (i / n) * 360 + H.rnd(-20, 20);
          x = H.rnd(32, 68); y = H.rnd(18, 90);
          st = ';--a0:' + a0.toFixed(0) + 'deg;--a1:' + (a0 + H.rnd(200, 300)).toFixed(0) + 'deg;--r:' + H.px(H.rnd(130, 280)) +
            ';--d:' + H.rnd(.15, .55).toFixed(2) + 's;--dur:' + H.rnd(.7, 1).toFixed(2) + 's';
        } else {                       // ветер: листья срываются вслед за краем, который тает слева направо
          st = ';--dx:' + H.px(H.rnd(60, 230)) + ';--dy:' + H.px(-H.rnd(20, 160)) + ';--d:' + (.95 + (x - 34) / 32 * .75 + H.rnd(-.06, .06)).toFixed(2) +
            's;--dur:' + H.rnd(.8, 1.3).toFixed(2) + 's';
        }
        return '<i class="fx-p fxsh-bit" style="left:' + x.toFixed(1) + '%;top:' + y.toFixed(1) + '%;--s:' + sz + ';--rot:' + H.rnd(-320, 320).toFixed(0) + 'deg' + st + '"></i>';
      });
      var from = silhouette(enter ? 'hero' : 'paw', 'fxsh-from' + (enter ? ' is-hero' : ' is-paw')),
        to = silhouette(enter ? 'paw' : 'hero', 'fxsh-to' + (enter ? ' is-paw' : ' is-hero'));
      return {cls: 'fxs-shape ' + (enter ? 'fxsh-in' : 'fxsh-out') + (poly ? ' fxsh-poly' : ''),
        html: '<div class="fxsh-sky"></div>' +
          '<div class="fxs-center"><div class="fxsh-stage"><i class="fxsh-moon a"></i><i class="fxsh-moon b"></i>' + from + to +
          '<i class="fxsh-mist"></i>' + (enter ? '<i class="fxsh-bloom"></i><i class="fxsh-wave"></i>' : '') + bits + '</div>' +
          '<div class="fxs-title fxsh-title">' + title + '</div>' + (sub ? '<div class="fxs-sub">' + sub + '</div>' : '') + '</div>'};
    }};
  }
  FX.SCENES['shape-enter'] = shapeScene(true);
  FX.SCENES['shape-revert'] = shapeScene(false);
  // вход: шорох листьев закручивается, рык поднимается, зверь приземляется — и звериная фраза вверх с долгим хвостом
  T['shape-enter'] = function (a) {
    nz(a, 0, 1.2, .1, 500, 2600, 'bandpass', 1.4); nz(a, .3, 1, .07, 1400, 5200, 'bandpass', 2.5);
    tn(a, 82, .55, .9, 'sawtooth', .045, 150); nz(a, .6, .8, .1, 220, 520, 'lowpass', 1);
    noise(a, 1.32, .35, .3, 260); tn(a, 70, 1.32, .8, 'sine', .3, 38);
    [220, 330, 392, 440, 659].forEach(function (f, i) { tn(a, f, 1.42 + i * .1, 1.1 - i * .1, 'triangle', .075); });
    tn(a, 1318, 1.9, 1.3, 'sine', .03); tn(a, 880, 1.95, 1.4, 'sine', .035);
  };
  // выход: сразу мягкий вздох и рык вниз, ветер уносит листья, лесная фраза поднимается и тихо гаснет
  T['shape-revert'] = function (a) {
    nz(a, 0, .7, .12, 380, 160, 'lowpass', 1); tn(a, 147, .02, .6, 'sawtooth', .05, 98);
    nz(a, .8, 1.2, .08, 700, 3800, 'bandpass', 1.6); nz(a, 1.1, 1, .05, 2400, 6000, 'bandpass', 3);
    [294, 370, 440, 587].forEach(function (f, i) { tn(a, f, 1.45 + i * .14, 1 - i * .1, 'triangle', .07); });
    tn(a, 880, 2.05, 1.5, 'sine', .035); tn(a, 1175, 2.14, 1.3, 'sine', .02);
  };
})();
