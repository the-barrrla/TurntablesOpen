/* Анимации событий — одна библиотека для сайта и для лаборатории (animation-lab/).
   FX.scene(имя, данные)        — сцена на весь экран; сцены идут по очереди, нажатие — пропустить
   FX.card(элемент, имя, данные) — компактный эффект поверх карточки существа
   FX.edge, FX.float            — кромка экрана и мини-карточка события (static/fx-cards.js, там же половина эффектов карточки)
   FX.scan()                    — сравнить карточки [data-fx-key] с прошлым снимком и сыграть изменения
   Оформление — static/fx.css. Звук — через FX.onSound(вид) (на сайте его задаёт live.js). */
(function () {
  'use strict';
  var FX = window.FX = window.FX || {};
  var doc = document;
  function reduced() { return matchMedia('(prefers-reduced-motion: reduce)').matches || doc.documentElement.classList.contains('fx-reduced'); }
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]; }); }
  function rnd(a, b) { return a + Math.random() * (b - a); }
  function px(n) { return n.toFixed(1) + 'px'; }
  function times(n, fn) { var s = ''; for (var i = 0; i < n; i++) s += fn(i, n); return s; }
  FX.speed = 1;                                   // лаборатория замедляет и ускоряет
  function ms(t) { return t / FX.speed; }

  /* ---------- звук ---------- */
  FX.onSound = FX.onSound || null;
  var lastCardSound = 0;
  function sound(kind, card, tier) {          // tier — степень удара (light|normal|heavy): рецепты урона звучат по-разному
    if (!FX.onSound) return;
    if (card) { var now = Date.now(); if (now - lastCardSound < 450) return; lastCardSound = now; }
    try { FX.onSound(kind, tier); } catch (e) { /* без звука */ }
  }
  // Общая громкость (на этом устройстве, 0–100, по умолчанию 70 — как звучало раньше): все звуки идут через один регулятор
  FX.volume = function () {
    var v = 70;
    try { var s = localStorage.getItem('sig:volume'); if (s !== null && s !== '' && !isNaN(+s)) v = +s; } catch (e) { /* по умолчанию */ }
    return Math.max(0, Math.min(100, v));
  };
  var OUTS = [];
  function calm() { return !!(window.Calm && window.Calm.on()); }          // «Тихая сессия» (static/calm.js)
  FX.out = function (a) {
    if (!a._fxOut) { a._fxOut = a.createGain(); a._fxOut.connect(a.destination); }
    if (OUTS.indexOf(a) < 0) OUTS.push(a);
    a._fxOut.gain.value = calm() ? 0 : Math.pow(FX.volume() / 70, 2);        // 70 — прежняя громкость, 100 — вдвое громче, 0 — тишина
    return a._fxOut;
  };
  FX.tone = function (a, freq, at, dur, type, vol, slide) {
    var o = a.createOscillator(), g = a.createGain(), t = a.currentTime + at;
    o.type = type || 'triangle'; o.frequency.setValueAtTime(freq, t);
    if (slide) o.frequency.exponentialRampToValueAtTime(slide, t + dur);
    g.gain.setValueAtTime(0.0001, t); g.gain.exponentialRampToValueAtTime(vol || 0.2, t + 0.015);
    g.gain.exponentialRampToValueAtTime(0.0001, t + dur);
    o.connect(g); g.connect(FX.out(a)); o.start(t); o.stop(t + dur + 0.05);
  };
  // звон с хвостом: высота скользит f → f2 за glide с, громкость сперва быстро падает на 12 дБ (сам «дзинь»),
  // потом плавно гаснет до тишины к dur — звук не обрывается
  FX.ring = function (a, f, at, glide, f2, dur, type, vol) {
    var o = a.createOscillator(), g = a.createGain(), t = a.currentTime + at;
    o.type = type || 'sine'; o.frequency.setValueAtTime(f, t); o.frequency.exponentialRampToValueAtTime(f2 || f, t + glide);
    g.gain.setValueAtTime(0.0001, t); g.gain.exponentialRampToValueAtTime(vol, t + 0.012);
    g.gain.exponentialRampToValueAtTime(vol / 4, t + glide); g.gain.exponentialRampToValueAtTime(0.0001, t + dur);
    o.connect(g); g.connect(FX.out(a)); o.start(t); o.stop(t + dur + 0.05);
  };
  function noise(a, at, dur, vol, freq) {     // короткий шорох — удар, звон монет
    var n = Math.floor(a.sampleRate * dur), b = a.createBuffer(1, n, a.sampleRate), d = b.getChannelData(0);
    for (var i = 0; i < n; i++) d[i] = (Math.random() * 2 - 1) * (1 - i / n);
    var s = a.createBufferSource(), f = a.createBiquadFilter(), g = a.createGain(), t = a.currentTime + at;
    s.buffer = b; f.type = 'bandpass'; f.frequency.value = freq || 1800; g.gain.value = vol || .2;
    s.connect(f); f.connect(g); g.connect(FX.out(a)); s.start(t);
  }
  FX.noise = noise;
  // шум с плавно меняющимся фильтром и затуханием: «вжух», шипение, раскаты (f0 -> f1 Гц)
  FX.nz = function (a, at, dur, vol, f0, f1, type, q) {
    var n = Math.floor(a.sampleRate * dur), b = a.createBuffer(1, n, a.sampleRate), d = b.getChannelData(0);
    for (var i = 0; i < n; i++) d[i] = Math.random() * 2 - 1;
    var s = a.createBufferSource(), f = a.createBiquadFilter(), g = a.createGain(), t = a.currentTime + at;
    s.buffer = b; f.type = type || 'bandpass'; f.Q.value = q || 1;
    f.frequency.setValueAtTime(f0, t); f.frequency.exponentialRampToValueAtTime(Math.max(20, f1 || f0), t + dur);
    g.gain.setValueAtTime(vol || .2, t); g.gain.exponentialRampToValueAtTime(0.0001, t + dur);
    s.connect(f); f.connect(g); g.connect(FX.out(a)); s.start(t);
  };
  var tn = FX.tone;
  function bell(a, f, at, dur, vol) {          // колокол: несколько обертонов, медленно гаснут
    [[1, 1], [2.76, .45], [5.4, .25], [.5, .35]].forEach(function (p) { tn(a, f * p[0], at, dur * (p[0] > 1 ? .6 : 1), 'sine', (vol || .1) * p[1]); });
  }
  function arp(a, notes, at, step, dur, type, vol) { notes.forEach(function (f, i) { tn(a, f, at + i * step, dur, type || 'triangle', vol || .08); }); }
  function crackle(a, at, len, n) { for (var i = 0; i < n; i++) noise(a, at + Math.random() * len, .03 + Math.random() * .04, .12 + Math.random() * .15, 2500 + Math.random() * 2500); }
  var campfireURL = new URL('campfire.ogg', doc.currentScript.src).href;
  var campfirePreload = new Audio(campfireURL);
  campfirePreload.preload = 'auto';
  function campfire(a) {
    var clip = campfirePreload.cloneNode(), source = a.createMediaElementSource(clip), gain = a.createGain();
    var t = a.currentTime, dur = 3.3;
    gain.gain.setValueAtTime(.0001, t);
    gain.gain.linearRampToValueAtTime(.5, t + .12);
    gain.gain.setValueAtTime(.5, t + dur - .3);
    gain.gain.linearRampToValueAtTime(.0001, t + dur);
    source.connect(gain); gain.connect(FX.out(a));
    clip.play().catch(function () {});
    setTimeout(function () { clip.pause(); clip.src = ''; }, (dur + .1) * 1000);
  }
  function chirp(a, at, f) { tn(a, f, at, .09, 'sine', .05, f * 1.4); tn(a, f * 1.1, at + .12, .08, 'sine', .04, f * 1.6); }
  function drum(a, at, vol) { tn(a, 95, at, .35, 'sine', vol || .5, 40); noise(a, at, .08, (vol || .5) * .4, 300); }
  FX.TUNES = {
    combat: function (a) { drum(a, 0, .55); drum(a, .22, .45); noise(a, .6, .3, .45, 3600); tn(a, 2400, .6, .5, 'sine', .05, 1800);
      tn(a, 147, .75, .5, 'sawtooth', .07); tn(a, 196, .95, .5, 'sawtooth', .08); tn(a, 294, 1.15, .8, 'sawtooth', .08); drum(a, 1.2, .4); },
    'combat-end': function (a) { arp(a, [392, 330, 262], 0, .32, .7, 'triangle', .1); tn(a, 196, 1, 1.4, 'sine', .1); noise(a, .2, .4, .08, 900); },
    hit: function (a) { noise(a, 0, .12, .35, 1400); tn(a, 160, 0, .18, 'square', .06, 70); },
    'light-hit': function (a) { noise(a, 0, .07, .18, 2200); tn(a, 220, 0, .1, 'triangle', .05, 140); },
    heavy: function (a) { noise(a, 0, .2, .5, 900); tn(a, 110, 0, .35, 'sawtooth', .12, 40); noise(a, .09, .15, .3, 2400); drum(a, .02, .4); },
    shield: function (a) { tn(a, 1046, 0, .25, 'sine', .08, 880); tn(a, 1568, .02, .3, 'sine', .05, 1318); },
    'shield-soft': function (a) { tn(a, 1318, 0, .18, 'sine', .05, 1175); },
    heal: function (a) { arp(a, [523, 659, 784, 1046], 0, .1, .5, 'sine', .08); tn(a, 1568, .4, .6, 'sine', .03); },
    down: function (a) { tn(a, 70, 0, .2, 'sine', .45); tn(a, 70, .32, .2, 'sine', .35); tn(a, 70, .9, .2, 'sine', .2); tn(a, 220, .1, 1.4, 'triangle', .06, 110); },
    death: function (a) { bell(a, 147, 0, 3.2, .16); tn(a, 70, .3, .2, 'sine', .3); tn(a, 70, 1.3, .2, 'sine', .15); bell(a, 110, 2.1, 3.2, .12); },
    resurrect: function (a) { tn(a, 110, 0, 1.6, 'sine', .12, 220); arp(a, [392, 523, 659, 784, 1046, 1318], .7, .12, 1.2, 'sine', .06); bell(a, 784, 1.5, 2.4, .08); },
    rise: function (a) { arp(a, [392, 523, 784], 0, .12, .6, 'triangle', .1); },
    level: function (a) { arp(a, [523, 659, 784, 1046], 0, .12, .4, 'triangle', .1); [1046, 1318, 1568].forEach(function (f) { tn(a, f, .6, 1.3, 'triangle', .05); }); bell(a, 2093, .6, 1.4, .03); },
    'rest-short': function (a) { crackle(a, 0, 3, 26); tn(a, 294, .1, 1.2, 'sine', .07); tn(a, 370, .6, 1.4, 'sine', .05); tn(a, 440, 1.3, 1.6, 'sine', .04); },
    'rest-long': function (a) { for (var i = 0; i < 6; i++) { tn(a, 4200, i * .28, .05, 'sine', .015); tn(a, 4200, i * .28 + .07, .05, 'sine', .015); }
      arp(a, [262, 330, 392], 1.2, .5, 1.6, 'sine', .07); chirp(a, 2.4, 2600); chirp(a, 2.9, 3000); chirp(a, 3.3, 2800); tn(a, 523, 2.6, 1.8, 'sine', .06); },
    // иммунитет: тот же звон соль → вниз, щелчок и треугольник ля → вниз; с 18.12.2026 звон гаснет за 0,7 с и тихо отзывается эхом
    'dmg-block': function (a) {
      FX.ring(a, 1568, 0, .12, 1200, .7, 'sine', .07); noise(a, 0, .05, .2, 4000); FX.ring(a, 880, .05, .2, 700, .75, 'triangle', .04);
      FX.ring(a, 1568, .2, .12, 1200, .55, 'sine', .012); FX.ring(a, 1568, .4, .12, 1200, .45, 'sine', .004);
    },
    'dmg-crit': function (a) { arp(a, [1318, 1760, 2093], 0, .05, .25, 'sine', .05); noise(a, 0, .06, .18, 5200); },
    stamp: function (a) { tn(a, 150, .56, .16, 'sine', .55, 48); noise(a, .55, .07, .5, 650); noise(a, .57, .14, .2, 2400); tn(a, 1240, .62, .1, 'sine', .03, 900); },
    loot: function (a) { noise(a, 0, .1, .3, 500); noise(a, 1.05, .15, .2, 700); for (var i = 0; i < 9; i++) tn(a, 1800 + Math.random() * 1800, 1.15 + i * .06, .14, 'sine', .05);
      arp(a, [523, 659, 784, 1046], 1.6, .09, .6, 'triangle', .08); },
    session: function (a) { arp(a, [196, 294, 392, 494, 587, 784], 0, .11, 1.4, 'triangle', .07); tn(a, 392, .9, 1.6, 'sine', .07); },
    'session-end': function (a) { arp(a, [784, 587, 494, 392, 294, 196], 0, .13, 1.4, 'triangle', .07); tn(a, 196, 1, 2, 'sine', .08); },
    cond: function (a) { tn(a, 330, 0, .35, 'triangle', .08, 247); },
    clear: function (a) { tn(a, 880, 0, .2, 'sine', .07); tn(a, 1175, .08, .35, 'sine', .06); },
    crit: function (a) { tn(a, 784, 0, .15, 'square', .06); tn(a, 1046, .1, .15, 'square', .06); tn(a, 1568, .2, .6, 'triangle', .1); },
    fumble: function (a) { tn(a, 330, 0, .25, 'triangle', .1, 220); tn(a, 196, .22, .5, 'triangle', .1, 110); },
    insp: function (a) { tn(a, 1318, 0, .3, 'sine', .07); tn(a, 1760, .12, .5, 'sine', .06); },
    'insp-spend': function (a) { arp(a, [1760, 1318, 1046], 0, .06, .3, 'sine', .06); tn(a, 523, .15, .6, 'triangle', .06); },
    conc: function (a) { noise(a, 0, .15, .2, 4000); tn(a, 880, 0, .4, 'sawtooth', .04, 220); },
    'conc-start': function (a) { tn(a, 440, 0, .8, 'sine', .06, 660); tn(a, 660, .1, .8, 'sine', .04, 990); },
    'conc-held': function (a) { tn(a, 660, 0, .3, 'sine', .06); tn(a, 990, .12, .5, 'sine', .05); },
    'save-ok': function (a) { tn(a, 587, 0, .18, 'triangle', .08); tn(a, 880, .12, .4, 'triangle', .08); },
    'save-fail': function (a) { tn(a, 294, 0, .25, 'square', .05, 247); tn(a, 220, .18, .4, 'square', .05, 165); },
    'death-ok': function (a) { tn(a, 70, 0, .18, 'sine', .3); tn(a, 523, .1, .5, 'sine', .06); },
    'death-fail': function (a) { tn(a, 70, 0, .18, 'sine', .3); tn(a, 196, .1, .6, 'triangle', .07, 147); },
    'death-crit': function (a) { tn(a, 70, 0, .18, 'sine', .35); tn(a, 70, .25, .18, 'sine', .4); arp(a, [523, 784, 1046, 1568], .45, .08, .7, 'triangle', .09); },
    stable: function (a) { tn(a, 70, 0, .2, 'sine', .32); tn(a, 70, .3, .2, 'sine', .24); tn(a, 70, 1.5, .2, 'sine', .14); arp(a, [392, 494, 587, 784], .8, .2, 1.6, 'sine', .055); },
    'stable-set': function (a) { bell(a, 659, 0, 2.2, .06); tn(a, 988, .2, 1.4, 'sine', .035); tn(a, 1318, .45, 1.2, 'sine', .025); },
    'death-crit-fail': function (a) { tn(a, 70, 0, .2, 'sine', .4); noise(a, .05, .2, .3, 700); tn(a, 147, .1, .9, 'sawtooth', .07, 73); },
    exh: function (a) { tn(a, 147, 0, .9, 'sine', .1, 110); noise(a, .1, .5, .06, 400); },
    'exh-warn': function (a) { tn(a, 110, 0, .4, 'sawtooth', .07); tn(a, 104, .45, .4, 'sawtooth', .07); tn(a, 98, .9, .9, 'sawtooth', .08); bell(a, 220, .2, 1.6, .06); },
    'exh-off': function (a) { arp(a, [392, 494, 587], 0, .1, .5, 'sine', .07); }
  };

  // Сохраняем исходные версии до замены; выбор хранится на текущем устройстве.
  FX.soundVersions = {
    session: {old: FX.TUNES.session},
    'session-end': {old: FX.TUNES['session-end']},
    'rest-short': {old: FX.TUNES['rest-short']},
    'rest-long': {old: FX.TUNES['rest-long']},
    level: {old: FX.TUNES.level},
    loot: {old: FX.TUNES.loot},
    stamp: {old: FX.TUNES.stamp},
    cond: {old: FX.TUNES.cond},
    'save-ok': {old: FX.TUNES['save-ok']},
    'save-fail': {old: FX.TUNES['save-fail']},
    turn: {old: function (a) {
      var tv = !!window.TV;
      tn(a, 523, 0, .14, 'triangle', tv ? .14 : .2);
      tn(a, 659, .12, .14, 'triangle', tv ? .14 : .2);
      tn(a, 784, .24, .32, 'triangle', tv ? .2 : .24);
    }},
    ping: {old: function (a) { tn(a, 880, 0, .18, 'sine', .15); tn(a, 1320, .1, .22, 'sine', .1); }},
    message: {old: function (a) { tn(a, 392, 0, .5, 'sine', .12, 330); tn(a, 587, .25, .7, 'sine', .1); tn(a, 784, .55, .9, 'sine', .07); }},
    combat: {old: function (a) {
      if (window.TV) return FX.soundVersions.combat.new(a);
      tn(a, 120, 0, .45, 'sine', .5, 45); tn(a, 120, .22, .45, 'sine', .45, 45);
      tn(a, 196, .5, .22, 'sawtooth', .07); tn(a, 294, .7, .45, 'sawtooth', .08);
    }}
  };
  // Версий у звука может быть сколько угодно: {id: функция}. 'new' — синтез по умолчанию, 'old' — прежний синтез,
  // 'pick' — файл из нового набора (static/fx-picks.js). Набор на устройстве: 'new' (по умолчанию) или 'old' — как звучал
  // сайт до 11 декабря 2026. Выбор версии хранится отдельно для каждого набора: в «Старых» — как раньше ('sound-version:').
  FX.soundVersionNames = {old: 'Прежняя', new: 'Новая'};
  FX.soundSet = function () {
    try { return localStorage.getItem('sound-set') === 'old' ? 'old' : 'new'; } catch (e) { return 'new'; }
  };
  FX.setSoundSet = function (set) {
    try { localStorage.setItem('sound-set', set === 'old' ? 'old' : 'new'); return true; } catch (e) { return false; }
  };
  function picking(kind) { return FX.soundSet() === 'new' && !!(FX.soundVersions[kind] || {}).pick; }
  FX.soundVersion = function (kind) {
    var versions = FX.soundVersions[kind] || {}, v = null, pick = picking(kind);
    try { v = localStorage.getItem((pick ? 'sound-pick:' : 'sound-version:') + kind); } catch (e) { /* по умолчанию */ }
    if (pick) return v && versions[v] ? v : 'pick';
    return v && v !== 'pick' && versions[v] ? v : 'new';
  };
  FX.setSoundVersion = function (kind, version) {
    var versions = FX.soundVersions[kind], pick = picking(kind);
    if (!versions || !versions[version] || (version === 'pick' && !pick)) return false;
    try { localStorage.setItem((pick ? 'sound-pick:' : 'sound-version:') + kind, version); return true; }
    catch (e) { return false; }
  };
  // какие версии показывать в лаборатории и как их назвать: в новом наборе «Новая» — файл, «Старая» — нынешний синтез
  FX.soundVersionIds = function (kind) {
    var ids = Object.keys(FX.soundVersions[kind] || {}), pick = picking(kind), order = pick ? ['pick', 'new', 'old'] : ['new', 'old'];
    return ids.filter(function (id) { return order.indexOf(id) >= 0; }).sort(function (x, y) { return order.indexOf(x) - order.indexOf(y); });
  };
  FX.soundVersionLabel = function (kind, id) {
    if (picking(kind)) return {pick: 'Новая', new: 'Старая', old: 'Ранняя'}[id] || id;
    return FX.soundSet() === 'old' ? ({new: 'Обычная', old: 'Ранняя'}[id] || id) : (FX.soundVersionNames[id] || id);
  };
  // Мягкий деревянный щипок со стеклянными обертонами и тихим эхом.
  function pluck(a, f, at, vol) {
    tn(a, f, at, .65, 'triangle', vol);
    tn(a, f * 2.01, at, .22, 'sine', vol * .24);
    tn(a, f * 3, at, .09, 'sine', vol * .08);
    tn(a, f, at + .19, .6, 'sine', vol * .18);
  }
  FX.TUNES.turn = function (a) { [523, 659, 784].forEach(function (f, i) { pluck(a, f, i * .14, .12); }); };
  FX.TUNES.session = function (a) { drum(a, 0, .22); [196, 294, 392, 587].forEach(function (f, i) { pluck(a, f, .18 + i * .17, .065); }); bell(a, 784, .92, 1.35, .04); };
  FX.TUNES['session-end'] = function (a) { bell(a, 587, 0, 1.4, .045); [494, 392, 294, 196].forEach(function (f, i) { pluck(a, f, .15 + i * .2, .06); }); tn(a, 196, 1.05, 1.3, 'sine', .035); };
  FX.TUNES['rest-short'] = function (a) {
    campfire(a);
    tn(a, 294, .1, 1.2, 'sine', .07);
    tn(a, 370, .6, 1.4, 'sine', .05);
    tn(a, 440, 1.3, 1.6, 'sine', .04);
  };
  FX.TUNES['rest-long'] = function (a) { FX.nz(a, 0, 1.2, .055, 550, 1600, 'lowpass'); [262, 330, 392, 523].forEach(function (f, i) { pluck(a, f, .65 + i * .32, .055); }); bell(a, 784, 2, 1.6, .035); };
  // «динь» — когда выплывает новая цифра уровня (fxl-new в fx.css, 1,05 с); перебор поднимается к нему
  FX.TUNES.level = function (a) { [392, 523, 659, 784, 1046].forEach(function (f, i) { pluck(a, f, i * .2, .08); }); bell(a, 1318, 1.08, 1.8, .06); };
  FX.TUNES.loot = function (a) { noise(a, 0, .1, .18, 750); [1046, 1318, 1568].forEach(function (f, i) { bell(a, f, .12 + i * .16, .75, .035); }); noise(a, .42, .08, .09, 2300); };
  // удар — когда печать ложится на лист (fxst-seal в fx.css: 0,05 с + 80 % от 0,55 с ≈ 0,49 с)
  FX.TUNES.stamp = function (a) { noise(a, .49, .09, .24, 650); tn(a, 115, .49, .24, 'sine', .3, 55); noise(a, .53, .055, .09, 1800); };
  // Один высокий отзвук для уведомления; два низких удара и ответ для сообщения.
  FX.TUNES.ping = function (a) { bell(a, 1175, 0, .7, .065); };
  FX.TUNES.message = function (a) { pluck(a, 392, 0, .11); pluck(a, 392, .19, .09); bell(a, 587, .38, .85, .06); };
  FX.TUNES.cond = function (a) { noise(a, 0, .12, .055, 1600); pluck(a, 330, .03, .08); pluck(a, 247, .16, .07); };
  FX.TUNES['save-ok'] = function (a) { [587, 740, 880].forEach(function (f, i) { pluck(a, f, i * .09, .08); }); };
  FX.TUNES['save-fail'] = function (a) { pluck(a, 294, 0, .09); pluck(a, 220, .16, .08); tn(a, 110, .1, .65, 'sine', .05); };
  Object.keys(FX.soundVersions).forEach(function (kind) {
    var versions = FX.soundVersions[kind];
    versions.new = FX.TUNES[kind];
    FX.TUNES[kind] = function (a, tier) { var t = versions[FX.soundVersion(kind)]; return t && t(a, tier); };
  });

  /* ---------- рисунки ---------- */
  var ICON = {
    heart: '<svg viewBox="0 0 24 24"><path d="M12 21s-7.5-4.6-9.6-9.3C.9 8.4 2.9 4.5 6.6 4.5c2.1 0 3.6 1.2 5.4 3.2 1.8-2 3.3-3.2 5.4-3.2 3.7 0 5.7 3.9 4.2 7.2C19.5 16.4 12 21 12 21z" fill="currentColor"/></svg>',
    star4: '<svg viewBox="0 0 24 24"><path d="M12 0l2.6 9.4L24 12l-9.4 2.6L12 24l-2.6-9.4L0 12l9.4-2.6z" fill="currentColor"/></svg>',
    star5: '<svg viewBox="0 0 24 24"><path d="M12 2l2.9 6.3 6.9.7-5.2 4.6 1.5 6.8L12 17l-6.1 3.4 1.5-6.8L2.2 9l6.9-.7z" fill="currentColor"/></svg>',
    skull: '<svg viewBox="0 0 24 24"><path fill="currentColor" d="M12 2C7 2 3.5 5.6 3.5 10.2c0 2.8 1.3 4.9 3.3 6.1V20c0 .6.4 1 1 1h1.4v-2h1.6v2h2.4v-2h1.6v2h1.4c.6 0 1-.4 1-1v-3.7c2-1.2 3.3-3.3 3.3-6.1C20.5 5.6 17 2 12 2z"/>' +
      '<circle cx="8.6" cy="11" r="2.2" fill="#111"/><circle cx="15.4" cy="11" r="2.2" fill="#111"/><path d="M12 13.4l-1.3 2.3h2.6z" fill="#111"/></svg>',
    eye: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M2 12s3.6-6 10-6 10 6 10 6-3.6 6-10 6S2 12 2 12z"/><circle cx="12" cy="12" r="3"/><path d="M4 20L20 4" stroke-width="2.4"/></svg>',
    bolt: '<svg viewBox="0 0 60 100" preserveAspectRatio="none"><path fill="currentColor" d="M34 0L14 44h14L10 100l36-60H31L44 0z"/></svg>',
    d20: function (n, crack) {
      return '<svg viewBox="0 0 60 64"><polygon points="30,2 56,17 56,47 30,62 4,47 4,17"/><polygon points="30,14 50,46 10,46" opacity=".55"/>' +
        '<path d="M30 2v12M56 17L50 46M4 17l6 29M30 62l-20-16M30 62l20-16" opacity=".4"/><text x="30" y="33">' + n + '</text>' +
        (crack ? '<path class="crack" d="M44 8l-6 12 5 6-7 9"/>' : '') + '</svg>';
    }
  };
  function sword(cls) {
    return '<g class="cb-sword ' + cls + '"><polygon class="blade" points="56.5,16 60,5 63.5,16 63.5,80 56.5,80"/>' +
      '<line class="fuller" x1="60" y1="14" x2="60" y2="76"/><rect class="guard" x="45" y="79" width="30" height="6" rx="3"/>' +
      '<rect class="grip" x="57.2" y="85" width="5.6" height="17" rx="2"/><circle class="pommel" cx="60" cy="106" r="4.6"/></g>';
  }
  function embers(n, o) {        // угольки/искры: o = {x, y (в %), spread, up, size, c, from и delay — когда появляются}
    o = o || {};
    return times(n, function (i) {
      return '<i class="fx-p fx-ember" style="left:' + (o.x == null ? rnd(10, 90) : o.x + rnd(-o.spread || 0, o.spread || 0)).toFixed(1) + '%;top:' +
        (o.y == null ? rnd(30, 95) : o.y).toFixed(1) + '%;--dx:' + px(rnd(-60, 60)) + ';' + (o.up ? '--dy:' + px(-rnd(o.up * .6, o.up)) + ';' : '') +
        '--s:' + px(rnd(2.5, o.size || 6)) + ';--d:' + rnd(o.from || 0, o.delay || 1.6).toFixed(2) + 's;--dur:' + rnd(1.6, 2.8).toFixed(2) + 's' + (o.c ? ';--fx-c:' + o.c : '') + '"></i>';
    });
  }
  var COND = {blinded: 'Ослеплён', charmed: 'Очарован', deafened: 'Оглох', frightened: 'Испуган', grappled: 'Схвачен',
    incapacitated: 'Недееспособен', invisible: 'Невидим', paralyzed: 'Парализован', petrified: 'Окаменел', poisoned: 'Отравлен',
    prone: 'Сбит с ног', restrained: 'Опутан', stunned: 'Ошеломлён', unconscious: 'Без сознания'};
  FX.COND = COND;

  // символы, что кружат на заднем плане начала боя (свои копии иконок сайта — работают и без icons.svg)
  var RUNES = [
    '<path d="M14.5 17.5 3 6V3h3l11.5 11.5"/><path d="m13 19 6-6M16 16l4 4M19 21l2-2"/><path d="M14.5 6.5 18 3h3v3l-3.5 3.5"/><path d="m5 14 4 4M7 17l-3 3M3 19l2 2"/>',
    '<path d="M12 3 4 6v6c0 4 3 7 8 9 5-2 8-5 8-9V6Z"/><path d="M8 10h8"/>',
    '<path d="M8 21v-4c-3-1-4-3-4-6a8 8 0 0 1 16 0c0 3-1 5-4 6v4Z"/><circle cx="8.5" cy="11" r="1.5"/><circle cx="15.5" cy="11" r="1.5"/><path d="M12 18v3"/>',
    '<polygon points="12,3 20,7.5 20,16.5 12,21 4,16.5 4,7.5"/><polygon points="12,3 20,16.5 4,16.5"/>',
    '<polyline points="12,3 14.5,9.5 21,12 14.5,14.5 12,21"/><polyline points="12,21 9.5,14.5 3,12 9.5,9.5 12,3"/>',
    '<path d="M12 21 4.5 13C.5 8.5 5 1 12 7"/><path d="M12 7c7-6 11.5 1.5 7.5 6L12 21"/>',
    '<path d="m10 7 1.8 5.2L17 14l-5.2 1.8L10 21l-1.8-5.2L3 14l5.2-1.8Z"/><path d="m18 3 .8 2.2L21 6l-2.2.8L18 9l-.8-2.2L15 6l2.2-.8Z"/><path d="M5 3v4M3 5h4"/>',
    '<path d="M4 14s3-5 8-5 8 5 8 5-3 5-8 5-8-5-8-5Z"/><circle cx="12" cy="14" r="2"/><path d="M12 3v2M4 5l2 2m14-2-2 2"/>'
  ];
  function rune(i) { return '<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">' + RUNES[i % RUNES.length] + '</svg>'; }
  function motes(n, o) {         // пылинки в луче: медленно плывут вверх
    o = o || {};
    return times(n, function () {
      return '<i class="fx-p fx-mote" style="left:' + rnd(5, 95).toFixed(1) + '%;top:' + rnd(20, 95).toFixed(1) + '%;--s:' + px(rnd(2, 4.5)) + ';--d:' + rnd(o.from || 0, o.delay || 2).toFixed(2) +
        's;--dur:' + rnd(3, 5).toFixed(2) + 's;--dx:' + px(rnd(-40, 40)) + ';--fx-c:' + (o.c || 'var(--accent2)') + '"></i>';
    });
  }

  // лагерь долгого отдыха: рисунок 400×180 (видимая часть по центру), земля, ели и кусты тянутся на 1000 в обе стороны
  var CAMP = '<svg viewBox="-1000 0 2400 180" preserveAspectRatio="none" aria-hidden="true"><defs>' +
    '<radialGradient id="fxlr-g-air"><stop offset="0" stop-color="#ff9a4a" stop-opacity=".42"/><stop offset="1" stop-color="#ff7a3a" stop-opacity="0"/></radialGradient>' +
    '<radialGradient id="fxlr-g-door" cx=".5" cy=".85" r=".8"><stop offset="0" stop-color="#ffe0a0"/><stop offset=".6" stop-color="#f59a45"/><stop offset="1" stop-color="#b8521f"/></radialGradient>' +
    '<radialGradient id="fxlr-g-coal"><stop offset="0" stop-color="#ff8a3a"/><stop offset="1" stop-color="#b0301a" stop-opacity="0"/></radialGradient></defs>' +
    '<circle class="fxlr-light" cx="200" cy="112" r="110" fill="url(#fxlr-g-air)"/>' +
    '<g class="fxlr-gnd"><path d="M-1000 180V158C-920 158-880 142-800 142S-680 158-600 158C-520 158-470 140-380 141S-250 156-160 156C-90 156-40 144 20 144H380' +
    'C440 144 490 156 560 156C640 156 690 138 780 140S900 158 980 158C1060 158 1110 146 1190 147S1320 158 1400 158V180Z"/>' +
    '<path d="M-60 40L-48.6 78.1L-54.8 77L-41.3 111.7L-52.7 109.4L-34 143L-56.9 143L-56.9 152L-63.1 152L-63.1 143L-86 143L-67.3 109.4L-78.7 111.7L-65.2 77L-71.4 78.1Z' +
    'M-112 85L-104.5 109.5L-108.6 108.8L-99.8 131.1L-107.2 129.6L-95 151.2L-110 151.2L-110 157L-114 157L-114 151.2L-129 151.2L-116.8 129.6L-124.2 131.1L-115.4 108.8L-119.5 109.5Z' +
    'M470 60L479.7 91.3L474.4 90.4L485.8 118.9L476.2 117L492 144.6L472.6 144.6L472.6 152L467.4 152L467.4 144.6L448 144.6L463.8 117L454.2 118.9L465.6 90.4L460.3 91.3Z' +
    'M522 95L528.6 116.1L525 115.5L532.8 134.7L526.2 133.4L537 152L523.8 152L523.8 157L520.2 157L520.2 152L507 152L517.8 133.4L511.2 134.7L519 115.5L515.4 116.1Z"/>' +
    '<circle cx="-250" cy="155" r="7"/><circle cx="-240" cy="151" r="9"/><circle cx="-229" cy="155" r="6"/><circle cx="630" cy="152" r="7"/><circle cx="641" cy="148" r="9"/><circle cx="652" cy="152" r="6"/>' +
    '<ellipse cx="40" cy="144" rx="9" ry="4"/><ellipse cx="364" cy="145" rx="7" ry="3"/>' +
    '<path d="' + [36, 66, 170, 236, 252, 330, 384].map(function (x) { return 'M' + x + ' 145l1.5-6 1 6 1.5-8 1 8 1.5-5 1 5z'; }).join('') + '"/></g>' +
    '<ellipse class="fxlr-light" cx="200" cy="146" rx="120" ry="16" fill="url(#fxlr-g-air)"/>' +
    '<g class="fxlr-tent"><polygon class="s" points="122,74 88,68 50,140 84,144"/><polygon class="f" points="84,144 122,74 160,144"/>' +
    '<polygon class="dk" points="109,144 122,100 135,144"/><polygon class="fxlr-door" points="109,144 122,100 135,144" fill="url(#fxlr-g-door)"/>' +
    '<polygon class="s" points="122,100 135,144 147,143"/><path d="M122 74v26M122 74l2-8M88 68l-2-7"/><path class="r" d="M124 68L178 144M86 63L30 144"/>' +
    '<ellipse class="fxlr-door" cx="124" cy="145" rx="22" ry="3" fill="#ffb05a" opacity=".45"/></g>' +
    '<g class="fxlr-tent"><polygon class="s" points="284,94 312,89 342,140 312,144"/><polygon class="f" points="256,144 284,94 312,144"/>' +
    '<polygon class="dk" points="276,144 284,118 292,144"/><path d="M284 94v24M284 94l-1-6M312 89l2-6"/><path class="r" d="M283 89L238 144M314 84L368 144"/></g>' +
    '<ellipse class="fxlr-coal" cx="200" cy="143" rx="26" ry="6" fill="url(#fxlr-g-coal)"/>' +
    '<rect class="fxlr-log" x="176" y="137" width="48" height="7" rx="3.5" transform="rotate(-14 200 140)"/><rect class="fxlr-log" x="176" y="137" width="48" height="7" rx="3.5" transform="rotate(14 200 140)"/>' +
    '<g transform="translate(200 141) scale(.36) translate(-100 -168)"><g class="fxlr-fire">' +
    '<path class="fxr-flame a" d="M100 50c26 36 42 54 37 88-3 21-18 30-37 30s-34-9-37-30c-5-34 11-52 37-88z"/>' +
    '<path class="fxr-flame b" d="M100 80c19 26 28 39 25 62-2 15-12 23-25 23s-23-8-25-23c-3-23 6-36 25-62z"/>' +
    '<path class="fxr-flame c" d="M100 110c11 16 15 24 13 38-1 10-7 15-13 15s-12-5-13-15c-2-14 2-22 13-38z"/></g></g>' +
    '<g class="fxlr-stones"><ellipse cx="177" cy="145" rx="6" ry="3.6"/><ellipse cx="187" cy="148" rx="6" ry="3.6"/><ellipse cx="200" cy="149" rx="7" ry="3.6"/>' +
    '<ellipse cx="213" cy="148" rx="6" ry="3.6"/><ellipse cx="223" cy="145" rx="6" ry="3.6"/></g>' +
    '<g class="fxlr-smoke"><path pathLength="90" d="M200 98c-7-12 7-20 0-32s6-18-1-30"/><path pathLength="90" style="--d:1.5s" d="M202 100c6-11-6-19 1-30s-5-18 2-29"/></g></svg>';

  /* ==========================================================================
     Сцены на весь экран
     ========================================================================== */
  var SCENES = {
    'combat-start': {dur: 2900, sound: 'combat', build: function (d) {
      var drift = times(22, function (i) {
        return '<span class="cb-ic" style="left:' + rnd(3, 95).toFixed(1) + '%;top:' + rnd(6, 90).toFixed(1) + '%;--d:' + rnd(0, 1.1).toFixed(2) +
          's;--s:' + rnd(1.3, 3.8).toFixed(2) + 'rem;--r:' + Math.round(rnd(-35, 35)) + 'deg">' + rune(i) + '</span>';
      });
      var sparks = times(14, function (i) { return '<i class="fx-p fx-spark" style="--r:' + (i * 360 / 14 + rnd(-8, 8)).toFixed(0) + 'deg;--l:' + px(rnd(70, 150)) + '"></i>'; });
      return {cls: 'cb-start', html: '<div class="cb-glow"></div><div class="fx-flash"></div>' + drift + embers(18, {y: 96, up: 420, delay: 2.2}) +
        '<div class="cb-center fx-slam"><div class="fxs-art" style="width:min(46vw,230px)"><i class="fx-shock"></i><i class="fx-shock" style="--d:.78s"></i>' +
        '<svg class="cb-swords" viewBox="0 0 120 120" aria-hidden="true">' + sword('left') + sword('right') + '<circle class="cb-clash" cx="60" cy="49" r="9"/></svg>' +
        '<div style="position:relative;width:100%;height:100%;top:-9%">' + sparks + '</div></div>' +
        '<div class="cb-title">' + esc(d.title || 'Бой!') + '</div><div class="cb-sub">' + esc(d.sub || 'Бросайте инициативу') + '</div></div>'};
    }},
    'combat-end': {dur: 3000, sound: 'combat-end', build: function (d) {
      return {cls: 'fxs-combat-end', html: '<div class="fxs-bg"></div>' + embers(18, {y: 30, delay: 2}) + motes(14) +
        '<div class="fxs-center"><div class="fxs-art" style="width:min(42vw,210px)"><i class="fxe-wreath"></i>' +
        '<svg viewBox="0 0 120 120" aria-hidden="true">' + sword('left') + sword('right') + '</svg></div>' +
        '<div class="fxs-title">Бой окончен</div><div class="fxs-sub">' + esc(d.rounds ? 'Раундов: ' + d.rounds + '. Можно перевести дух' : 'Можно перевести дух') + '</div></div>'};
    }},
    'level': {dur: 3600, sound: 'level', build: function (d) {
      var to = +d.to || 2, from = d.from != null ? +d.from : to - 1;
      return {cls: 'fxs-level', html: '<div class="fxs-bg"></div>' + motes(20, {delay: 1.5}) + '<div class="fxs-center"><div class="fxs-art"><div class="fxl-rays"></div>' +
        '<i class="fxl-ring"></i><i class="fxl-ring" style="--d:1.25s"></i><i class="fxl-ring" style="--d:1.45s"></i><div class="fxl-flash"></div>' +
        '<div class="fxl-medal"><span class="fxl-num old">' + from + '</span><span class="fxl-num new">' + to + '</span></div>' +
        '<div style="position:absolute;inset:0">' + embers(24, {x: 50, spread: 40, y: 70, up: 280, delay: 2}) + '</div></div>' +
        '<div class="fxs-title">Новый уровень!</div><div class="fxs-sub">' + esc((d.name ? d.name + ', уровень ' : 'Уровень ') + to) + '</div></div>'};
    }},
    'short-rest': {dur: 3800, sound: 'rest-short', build: function (d) {
      var stars = times(26, function () {
        return '<i class="fxn-star" style="left:' + rnd(2, 98).toFixed(1) + '%;top:' + rnd(2, 40).toFixed(1) + '%;--d:' + rnd(-1.6, 0).toFixed(2) + 's;transform:scale(' + rnd(.4, 1).toFixed(2) + ');opacity:.6"></i>';
      });
      return {cls: 'fxs-short-rest', html: '<div class="fxs-bg"></div>' + stars + '<div class="fxs-center"><div class="fxs-art">' +
        '<svg class="fxr-smoke" viewBox="0 0 200 200" aria-hidden="true"><path d="M100 70c-14-18 12-30 0-48"/><path d="M106 66c12-16-8-28 4-44" style="--d:.8s"/></svg>' +
        '<svg class="fxr-fire" viewBox="0 0 200 200" aria-hidden="true">' +
        '<ellipse cx="100" cy="176" rx="70" ry="10" fill="rgba(0,0,0,.45)"/>' +
        '<g fill="#5a544c" stroke="#2f2b26" stroke-width="2"><ellipse cx="44" cy="172" rx="12" ry="8"/><ellipse cx="156" cy="172" rx="12" ry="8"/><ellipse cx="70" cy="180" rx="11" ry="7"/><ellipse cx="130" cy="180" rx="11" ry="7"/></g>' +
        '<rect class="fxr-log" x="48" y="158" width="104" height="16" rx="8" transform="rotate(-13 100 166)"/>' +
        '<rect class="fxr-log" x="48" y="158" width="104" height="16" rx="8" transform="rotate(13 100 166)"/>' +
        '<path class="fxr-flame a" d="M100 50c26 36 42 54 37 88-3 21-18 30-37 30s-34-9-37-30c-5-34 11-52 37-88z"/>' +
        '<path class="fxr-flame b" d="M100 80c19 26 28 39 25 62-2 15-12 23-25 23s-23-8-25-23c-3-23 6-36 25-62z"/>' +
        '<path class="fxr-flame c" d="M100 110c11 16 15 24 13 38-1 10-7 15-13 15s-12-5-13-15c-2-14 2-22 13-38z"/></svg>' +
        '<div style="position:absolute;inset:0">' + embers(22, {x: 50, spread: 14, y: 62, up: 240, size: 4, delay: 3}) + '</div></div>' +
        '<div class="fxs-title">Короткий отдых</div><div class="fxs-sub">' + esc(d.sub || 'Час у костра: можно потратить кости хитов') + '</div></div>'};
    }},
    // ночь у костра сменяется рассветом. Лагерь — один рисунок постоянных пропорций по центру (ширина --cw в fx.css),
    // земля из него уходит за края экрана: палатки целиком видны и на телефоне, и на широком мониторе
    'long-rest': {dur: 5000, sound: 'rest-long', build: function (d) {
      var stars = times(70, function (i) {
        return '<i class="fxlr-star' + (i % 7 ? '' : ' b') + '" style="left:' + rnd(0, 100).toFixed(1) + '%;top:' + rnd(0, 100).toFixed(1) + '%;--s:' + px(i % 7 ? rnd(1, 2.2) : rnd(2.4, 3.2)) +
          ';--tw:' + rnd(1.1, 2.4).toFixed(2) + 's;--d:' + rnd(-2.4, 0).toFixed(2) + 's"></i>';
      });
      var flies = times(12, function () {
        return '<i class="fx-p fxlr-fly" style="left:' + rnd(6, 94).toFixed(1) + '%;top:' + rnd(68, 90).toFixed(1) + '%;--d:' + rnd(0, .7).toFixed(2) + 's;--dx:' + px(rnd(-40, 40)) + ';--dy:' + px(rnd(-30, 10)) + '"></i>';
      });
      var birds = times(4, function (i) {
        return '<svg viewBox="0 0 20 8" style="--d:' + (2.9 + i * .22).toFixed(2) + 's;--x:' + (i * 16 + (i % 2) * 6) + 'px;--y:' + (i % 2 ? 12 : 0) + 'px"><path d="M0 6q5-6 10 0q5-6 10 0"/></svg>';
      });
      return {cls: 'fxs-long-rest', html: '<div class="fxlr-sky"></div><div class="fxlr-dawn"></div><div class="fxlr-warm"></div><div class="fxlr-stars">' + stars + '</div>' +
        '<i class="fxlr-comet"></i><div class="fxlr-moon"><i></i></div><div class="fxlr-sun"></div><div class="fxlr-birds">' + birds + '</div>' +
        '<div class="fxlr-world"><div class="fxlr-ridge far"></div><div class="fxlr-ridge mid"></div><div class="fxlr-mist"></div><div class="fxlr-ridge pines"></div>' +
        '<div class="fxlr-flies">' + flies + '</div><div class="fxlr-fore"></div><div class="fxlr-camp">' + CAMP +
        '<div class="fxlr-sparks">' + embers(14, {x: 50, spread: 2, y: 55, up: 150, size: 3.5, delay: 1.4}) + '</div></div></div>' +
        '<div class="fxs-center"><div class="fxs-title">Долгий отдых</div><div class="fxs-sub">' + esc(d.sub || 'Хиты, ячейки и силы восстановлены') + '</div></div>'};
    }},
    'loot-distributed': {dur: 2300, sound: 'loot', build: function (d) {
      return {cls: 'fxs-loot-distributed', html: '<div class="fxs-bg"></div><div class="fxs-center"><div class="deal-fx-seal">✓</div><div class="fxs-title">Добыча распределена</div><div class="fxs-sub">' + esc(d.sub || '') + '</div></div>'};
    }},
    'journal-done': {dur: 2900, sound: 'stamp', build: function (d) {
      return {cls: 'fxs-stamp', html: '<div class="fxs-bg"></div><div class="fxs-center">' +
        '<div class="fxst-paper"><div class="fxst-kind">' + esc(d.kind || 'Задание') + '</div><div class="fxst-name">' + esc(d.title || '') + '</div>' +
        '<div class="fxst-line"></div><div class="fxst-line short"></div>' +
        '<div class="fxst-seal"><span>Выполнено</span></div><i class="fx-shock fxst-shock"></i></div>' +
        '<div class="fxs-sub">Запись в журнале закрыта</div></div>'};
    }},
    'loot': {dur: 3800, sound: 'loot', build: function (d) {
      var coins = times(20, function (i) {
        return '<i class="fx-p fxt-coin' + (i % 5 === 4 ? ' gem' : '') + '" style="--dx:' + px(rnd(-170, 170)) + ';--up:' + px(-rnd(90, 210)) + ';--d:' + (1.15 + i * .045).toFixed(2) + 's"></i>';
      });
      var glints = times(8, function (i) {
        return '<i class="fx-p fxt-glint" style="left:' + rnd(15, 85).toFixed(1) + '%;top:' + rnd(15, 70).toFixed(1) + '%;--d:' + (1.6 + i * .18).toFixed(2) + 's">' + ICON.star4 + '</i>';
      });
      return {cls: 'fxs-loot', html: '<div class="fxs-bg"></div><div class="fxs-center"><div class="fxs-art"><div class="fxt-beam"></div><div class="fxt-glow"></div>' +
        '<svg class="fxt-chest" viewBox="0 0 200 200" aria-hidden="true"><ellipse cx="100" cy="174" rx="72" ry="9" fill="rgba(0,0,0,.35)"/><g class="fxt-body">' +
        '<rect class="fxt-wood" x="40" y="100" width="120" height="70" rx="6"/><rect class="fxt-band" x="40" y="116" width="120" height="8"/>' +
        '<rect class="fxt-band" x="56" y="100" width="9" height="70"/><rect class="fxt-band" x="135" y="100" width="9" height="70"/>' +
        '<rect class="fxt-lock" x="89" y="106" width="22" height="26" rx="3"/><circle cx="100" cy="117" r="3" fill="#3b220f"/><path d="M100 119v7" stroke="#3b220f" stroke-width="2.5"/></g>' +
        '<g class="fxt-lid"><path class="fxt-wood" d="M40 102V82q60-46 120 0v20z"/><rect class="fxt-band" x="56" y="66" width="9" height="36"/><rect class="fxt-band" x="135" y="66" width="9" height="36"/>' +
        '<path d="M40 86q60-44 120 0" fill="none" stroke="var(--accent)" stroke-width="5"/></g></svg>' +
        '<div style="position:absolute;inset:0">' + coins + glints + '</div></div>' +
        '<div class="fxs-title">Новая добыча!</div><div class="fxs-sub">' + esc(d.sub || 'В общей добыче отряда') + '</div></div>'};
    }},
    'death': {dur: 5600, sound: 'death', build: function (d) {
      return {cls: 'fxs-death', html: '<div class="fxd-vignette"></div>' + motes(10, {c: 'rgba(220,210,190,.6)', delay: 3}) +
        '<div class="fxs-center"><div class="fxs-art" style="width:min(40vw,190px)"><div class="fxd-halo"></div>' +
        '<svg class="fxd-candle" viewBox="0 0 100 200" aria-hidden="true"><ellipse cx="50" cy="184" rx="36" ry="7" fill="#6d665a"/>' +
        '<rect class="fxd-wax" x="35" y="92" width="30" height="90" rx="3"/><path class="fxd-wax" d="M35 98q5 14 2 26q4 4 6-8 2-12 0-18z"/>' +
        '<line class="fxd-wick" x1="50" y1="92" x2="50" y2="82"/><circle class="fxd-ember" cx="50" cy="82" r="2"/><g class="fxd-wickflame"><path d="M50 40c10 18 14 28 10 38-2 6-6 8-10 8s-8-2-10-8c-4-10 0-20 10-38z"/>' +
        '<ellipse class="fxd-core" cx="50" cy="76" rx="4" ry="7"/></g>' +
        '<path class="fxd-smoke" d="M50 82c-10-15 10-25 0-40-8-12 8-22 0-37"/><path class="fxd-smoke" style="--d:2.35s" d="M50 82c8-13-8-22 2-36 7-10-6-20 3-34"/></svg></div>' +
        '<div class="fxs-title">' + esc(d.name || 'Герой') + '</div><div class="fxd-rule"></div><div class="fxs-sub">' + esc(d.sub || 'погиб') + '</div></div>'};
    }},
    'resurrect': {dur: 5000, sound: 'resurrect', build: function (d) {
      return {cls: 'fxs-resurrect', html: '<div class="fxv-dark"></div><div class="fxv-beam"></div>' + motes(26, {delay: 2.5}) +
        '<div class="fxs-center"><div class="fxs-art"><i class="fxl-ring" style="--d:1.6s"></i><i class="fxl-ring" style="--d:1.9s"></i>' +
        '<div class="fxv-halo"></div><div class="fxv-heart">' + ICON.heart + '</div>' +
        '<div style="position:absolute;inset:0">' + embers(20, {x: 50, spread: 30, y: 60, up: 260, delay: 2.4}) + '</div></div>' +
        '<div class="fxs-title">Воскрешение!</div><div class="fxs-sub">' + esc((d.name || 'Герой') + ' возвращается к жизни') + '</div></div>'};
    }},
    // стабилизация (три успеха спасбросков от смерти) — только у владельца героя. Сцена ждёт ввода: игрок бросает 1к4,
    // и окно показывает, через сколько часов герой очнётся с 1 хитом; затем закрывается само.
    'stable': {hold: true, sound: 'stable', build: function (d) {
      return {cls: 'fxs-stable', html: '<div class="fxst-glow"></div><div class="fxst-dawn"></div>' + motes(18, {c: 'rgba(160,205,255,.75)', delay: 3}) +
        '<div class="fxs-center fxst-col"><div class="fxst-art"><i class="fxst-ring"></i><i class="fxst-ring" style="--d:2.8s"></i>' +
        '<span class="fxst-heart">' + ICON.heart + '</span></div>' +
        stableRest(d) + '</div>'};
    }, bind: function (el, end) {
      var panel = el.querySelector('.fxst-panel'), f = el.querySelector('form'), inp = f.elements.d4, err = el.querySelector('.fxst-err');
      setTimeout(function () { if (f.isConnected) { try { inp.focus({preventScroll: true}); } catch (e) { inp.focus(); } } }, reduced() ? 60 : ms(2700));
      var idle = setTimeout(end, ms(30000));      // никто не ответил за 30 секунд — сцена закрывается сама
      el.querySelector('.fxst-close').addEventListener('click', end);
      el.addEventListener('keydown', function (e) { if (e.key === 'Escape') end(); });
      f.addEventListener('input', function () { err.textContent = ''; });
      f.addEventListener('submit', function (e) {
        e.preventDefault();
        var n = Number(inp.value);
        if (!inp.value || !(n >= 1 && n <= 4 && Math.floor(n) === n)) { err.textContent = 'На к4 выпадает число от 1 до 4.'; inp.focus(); return; }
        clearTimeout(idle);
        var h = n === 1 ? 'час' : 'часа', life = 6500;
        panel.classList.add('done');
        panel.innerHTML = '<svg class="fxst-glass" viewBox="0 0 24 32" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' +
          '<path d="M5 2h14M5 30h14"/><path d="M6.5 2c0 7 5.5 8 5.5 14S6.5 23 6.5 30M17.5 2c0 7-5.5 8-5.5 14s5.5 7 5.5 14"/>' +
          '<path class="top" d="M8.2 6.5h7.6L12 14z" fill="currentColor" stroke="none"/><path class="bot" d="M7.6 29l4.4-5 4.4 5z" fill="currentColor" stroke="none"/>' +
          '<path class="run" d="M12 14.5v12" stroke-width="1.1" stroke-dasharray="1 2"/></svg>' +
          '<div class="fxst-hours">' + n + '<small>' + h + '</small></div>' +
          '<p class="fxst-res">Вы восстановите <b>1&nbsp;хит</b> и придёте в себя через ' + n + '&nbsp;' + h + '.</p>' +
          '<p class="fxst-res-sub">Если вас вылечат раньше, очнётесь сразу.</p>' +
          '<i class="fxst-timer" style="--life:' + (life / 1000) + 's"></i><div class="fxst-hint">нажмите, чтобы закрыть</div>';
        panel.setAttribute('role', 'status');
        el.classList.add('settled');
        sound('stable-set');
        setTimeout(function () { el.addEventListener('click', end); }, 500);
        setTimeout(end, ms(life));
      });
    }},
    'session-start': {dur: 3600, sound: 'session', build: function (d) { return session(d, false); }},
    'session-end': {dur: 3800, sound: 'session-end', build: function (d) { return session(d, true); }}
  };
  function session(d, end) {
    return {cls: 'fxs-session' + (end ? ' ending' : ''), html: '<div class="fxs-bg"></div>' + motes(22, {delay: 2.5}) + '<div class="fxss-box">' +
      '<svg class="fxss-frame" viewBox="0 0 400 240" preserveAspectRatio="none" aria-hidden="true">' +
      '<rect x="3" y="3" width="394" height="234" rx="4" pathLength="100" style="--len:100" vector-effect="non-scaling-stroke"/>' +
      '<rect class="inner" x="13" y="13" width="374" height="214" rx="2" pathLength="100" style="--len:100;--d:.25s" vector-effect="non-scaling-stroke"/>' +
      '<path class="orn" d="M3 50Q3 3 50 3M397 50Q397 3 350 3M3 190Q3 237 50 237M397 190Q397 237 350 237" pathLength="100" style="--len:100;--d:.6s" vector-effect="non-scaling-stroke"/>' +
      '<path class="orn" d="M170 13q30 14 60 0M170 227q30-14 60 0" pathLength="100" style="--len:100;--d:.9s" vector-effect="non-scaling-stroke"/></svg>' +
      '<i class="fxss-seal">' + ICON.star4 + '</i>' +
      '<div class="fxss-kicker">' + (d.number === 0 ? (end ? 'Конец пролога' : 'Начало истории') : end ? 'Конец главы' : 'Новая глава') + '</div>' +
      '<div class="fxs-title fxss-ink">' + esc(d.number === 0 ? 'Пролог' : d.number ? 'Сессия ' + d.number : 'Сессия') + '</div><div class="fxss-rule"></div>' +
      '<div class="fxs-sub">' + esc(d.sub || (end ? 'Завершена. До встречи за столом!' : 'Начинаем!')) + '</div></div>'};
  }
  FX.SCENES = SCENES;
  // низ окна стабилизации (кардиограмма, отметки, текст, форма броска 1к4) — общий у прежней и новой версии
  function stableRest(d) {
      var tick = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg>';
    return '<svg class="fxst-ecg" viewBox="0 0 200 40" preserveAspectRatio="none" aria-hidden="true">' +
        '<path class="base" d="M0 22h200"/><path class="wild" pathLength="100" d="M0 22l8-16 7 30 6-26 8 22 6-18 9 24 7-28 8 20 7-12 9 14 8-10 9 8 8-6 10 6 9-3 10 2h53"/>' +
        '<path class="trace" pathLength="100" d="M0 22h58l5-4 4 4h6l5-17 6 31 5-14h8l6-5 6 5h91"/></svg>' +
        '<div class="fxst-pips" role="img" aria-label="Три успеха">' + times(3, function (i) { return '<i style="--d:' + (.55 + i * .3).toFixed(2) + 's">' + tick + '</i>'; }) + '</div>' +
        '<div class="fxs-title">Стабилизирован</div>' +
        '<div class="fxs-sub">' + esc(d.name || 'Герой') + ' без сознания, но смерть отступила. Спасброски от смерти больше не нужны.</div>' +
        '<div class="fxst-panel"><button type="button" class="fxst-close" aria-label="Закрыть">×</button>' +
        '<form class="fxst-form" novalidate><div class="fxst-kicker">Что дальше</div>' +
        '<div class="fxst-ask"><svg class="fxst-d4" viewBox="0 0 32 32" aria-hidden="true"><polygon points="16,3 30,28 2,28"/><path d="M16 3v25"/><text x="16" y="25">4</text></svg>' +
        '<span>Бросьте <b>1к4</b></span></div>' +
        '<p class="fxst-text">Выпавшее число — это часы. Если никто не вылечит вас раньше, через столько часов вы сами придёте в себя с&nbsp;1&nbsp;хитом.</p>' +
        '<p class="fxst-note">До тех пор вы лежите без сознания. Если за это время получите урон, снова придётся бросать спасброски от смерти.</p>' +
        '<div class="fxst-entry"><label>Выпало на к4<input name="d4" type="number" min="1" max="4" step="1" inputmode="numeric" autocomplete="off"></label>' +
        '<button type="submit" class="fxst-go">Подтвердить</button></div><p class="fxst-err" role="alert"></p></form></div>';
  }

  /* ==========================================================================
     Сцены на весь экран — новая версия (играет по умолчанию; прежние — в SCENES выше).
     Общее: тёмная «киношная» подложка при любой теме (.fxn), частицы на canvas (fxCanvas),
     время частиц берётся у CSS-анимации .fxn-clock — они идут вровень с остальным, слушаются скорости и перемотки.
     Лаборатория может включить прежнюю версию: FX.scenePick[имя] = 'old'.
     ========================================================================== */
  function cssColor(el, v, fallback) {
    var p = doc.createElement('i'); p.style.cssText = 'position:absolute;width:0;height:0;color:var(' + v + ',' + fallback + ')';
    el.appendChild(p); var c = getComputedStyle(p).color; p.remove();
    try {                                                     // color-mix отдаёт «color(srgb …)» — переводим в RGB через пиксель
      var cv = doc.createElement('canvas'); cv.width = cv.height = 1; var x = cv.getContext('2d');
      x.fillStyle = c; x.fillRect(0, 0, 1, 1); var d = x.getImageData(0, 0, 1, 1).data; return [d[0], d[1], d[2]];
    } catch (e) { return [255, 200, 120]; }
  }
  function stage(dur) { return '<canvas class="fxn-cv" aria-hidden="true"></canvas><i class="fxn-clock" style="animation-duration:' + dur + 's"></i>'; }
  function ntitle(text, t, cls) { var s = esc(text); return '<div class="fxn-title' + (cls ? ' ' + cls : '') + '" style="--t:' + t + 's"><span>' + s + '</span></div>'; }
  function kicker(text, t) { return '<div class="fxn-kicker" style="--t:' + t + 's">' + esc(text) + '</div>'; }
  function nsub(text, t) { return text ? '<div class="fxn-sub" style="--t:' + t + 's">' + esc(text) + '</div>' : ''; }
  function steelDefs(id) {
    return '<defs><linearGradient id="' + id + '" x1="0" x2="1"><stop offset="0" stop-color="#7d8794"/><stop offset=".45" stop-color="#f4f7fb"/>' +
      '<stop offset=".55" stop-color="#c9d1db"/><stop offset="1" stop-color="#6b7480"/></linearGradient></defs>';
  }

  // Частицы. setup(P) описывает сцену: P.at(t, fn) — событие, P.every(t0, t1, в_секунду, fn) — поток, P.add(частица), P.paint(fn) — свой рисунок.
  // Частица: x, y, vx, vy, g (тяжесть), drag (доля скорости через секунду), life, shape (dot|streak|smoke|flame|coin|gem|flake|star),
  // r/w — размер, c0→c1→c2 — цвет по жизни, add — светится (сложение), floor/bounce — пол, wob — покачивание, spinV — вращение, update — своё движение.
  function fxCanvas(el, setup) {
    if (reduced()) return;
    var cv = el.querySelector('.fxn-cv'); if (!cv || !cv.getContext) return;
    var g = cv.getContext('2d'), dpr = Math.min(window.devicePixelRatio || 1, 2), clock = el.querySelector('.fxn-clock');
    var clockA = clock && clock.getAnimations ? clock.getAnimations()[0] : null, t0 = performance.now(), simT = 0;
    var parts = [], events = [], emitters = [], painters = [];
    var P = {W: 0, H: 0, t: 0, rnd: rnd,
      rgb: function (v, fb) { return cssColor(el, v, fb); },
      pt: function (sel, fx, fy) {
        var n = typeof sel === 'string' ? el.querySelector(sel) : sel; if (!n) return [P.W / 2, P.H / 2];
        var r = n.getBoundingClientRect(), o = el.getBoundingClientRect();
        return [r.left - o.left + r.width * (fx == null ? .5 : fx), r.top - o.top + r.height * (fy == null ? .5 : fy), r.width, r.height];
      },
      at: function (t, fn) { events.push({t: t, fn: fn}); },
      every: function (a, b, rate, fn) { emitters.push({t0: a, t1: b, rate: rate, fn: fn, acc: 0}); },
      add: function (p) { p.age = 0; p.vx = p.vx || 0; p.vy = p.vy || 0; p.life = p.life || 1; parts.push(p); return p; },
      paint: function (fn) { painters.push(fn); }};
    function size() { P.W = el.clientWidth; P.H = el.clientHeight; cv.width = P.W * dpr; cv.height = P.H * dpr; g.setTransform(dpr, 0, 0, dpr, 0, 0); }
    size(); window.addEventListener('resize', size);
    setup(P);
    function now() { return clockA && clockA.currentTime != null ? clockA.currentTime / 1000 : (performance.now() - t0) / 1000 * FX.speed; }
    function reset() { parts = []; simT = 0; events.forEach(function (e) { e.done = false; }); emitters.forEach(function (e) { e.acc = 0; }); }
    function step(dt, t) {
      P.t = t;
      events.forEach(function (e) { if (!e.done && t >= e.t) { e.done = true; e.fn(P); } });
      emitters.forEach(function (e) {
        if (t < e.t0 || t > e.t1) return;
        e.acc += (typeof e.rate === 'function' ? e.rate(t) : e.rate) * dt;
        while (e.acc >= 1) { e.acc -= 1; e.fn(P, t); }
      });
      parts.forEach(function (p) {
        p.age += dt;
        if (p.update) { p.update(p, dt, t); return; }
        if (p.drag != null) { var k = Math.pow(p.drag, dt); p.vx *= k; p.vy *= k; }
        p.vy += (p.g || 0) * dt;
        if (p.wob) p.x += Math.sin(p.age * (p.wf || 3) + (p.ph || 0)) * p.wob * dt;
        p.x += p.vx * dt; p.y += p.vy * dt;
        if (p.floor != null && p.y > p.floor) {
          p.y = p.floor; p.vy *= -(p.bounce || .35); p.vx *= .6;
          if (Math.abs(p.vy) < 60) { p.vy = 0; p.g = 0; p.vx *= .3; p.rest = true; }
        }
        if (p.spinV) { p.spin = (p.spin || 0) + p.spinV * dt; if (p.rest) p.spinV *= Math.pow(.02, dt); }
        if (p.grow) p.r += p.grow * dt;
      });
      parts = parts.filter(function (p) { return p.age < p.life; });
    }
    function mix(a, b, k) { k = Math.max(0, Math.min(1, k)); return 'rgb(' + Math.round(a[0] + (b[0] - a[0]) * k) + ',' + Math.round(a[1] + (b[1] - a[1]) * k) + ',' + Math.round(a[2] + (b[2] - a[2]) * k) + ')'; }
    function colorOf(p, k) { var c1 = p.c1 || p.c0; return !p.c2 ? mix(p.c0, c1, k) : k < .5 ? mix(p.c0, c1, k * 2) : mix(c1, p.c2, (k - .5) * 2); }
    function shape(p, k, a) {
      var c = colorOf(p, k), s, gr;
      switch (p.shape) {
        case 'streak':
          g.strokeStyle = k < .12 && p.hot !== false ? '#fff' : c; g.globalAlpha = a * (1 - k * k); g.lineWidth = p.w * (1 - k * .6); g.lineCap = 'round';
          g.beginPath(); g.moveTo(p.x - p.vx * (p.tail || .05), p.y - p.vy * (p.tail || .05)); g.lineTo(p.x, p.y); g.stroke();
          if (k < .35 && p.halo !== false) { g.globalAlpha = a * (1 - k / .35) * .45; g.lineWidth = p.w * 3.5; g.stroke(); }
          break;
        case 'smoke':
          gr = g.createRadialGradient(p.x, p.y, 0, p.x, p.y, p.r);
          gr.addColorStop(0, 'rgba(' + p.c0.join(',') + ',' + (a * Math.min(1, (1 - k) * 1.4) * Math.min(1, p.age * 6)).toFixed(3) + ')'); gr.addColorStop(1, 'rgba(' + p.c0.join(',') + ',0)');
          g.globalAlpha = 1; g.fillStyle = gr; g.beginPath(); g.arc(p.x, p.y, p.r, 0, 7); g.fill(); break;
        case 'flame':
          s = p.r * (1 - k * .7); gr = g.createRadialGradient(p.x, p.y, 0, p.x, p.y, s);
          gr.addColorStop(0, c); gr.addColorStop(1, 'rgba(0,0,0,0)');
          g.globalAlpha = a * (1 - k); g.fillStyle = gr; g.beginPath(); g.arc(p.x, p.y, s, 0, 7); g.fill(); break;
        case 'coin':
          g.globalAlpha = a * (k > .85 ? (1 - k) / .15 : 1);
          g.save(); g.translate(p.x, p.y); g.scale(Math.max(.14, Math.abs(Math.cos(p.spin || 0))), 1);
          g.fillStyle = 'rgb(' + p.c1.join(',') + ')'; g.beginPath(); g.arc(0, 0, p.r, 0, 7); g.fill();
          g.fillStyle = 'rgb(' + p.c0.join(',') + ')'; g.beginPath(); g.arc(0, 0, p.r * .76, 0, 7); g.fill();
          g.fillStyle = 'rgba(255,255,255,.6)'; g.beginPath(); g.arc(-p.r * .25, -p.r * .3, p.r * .24, 0, 7); g.fill(); g.restore(); break;
        case 'gem':
          g.globalAlpha = a * (k > .85 ? (1 - k) / .15 : 1);
          g.save(); g.translate(p.x, p.y); g.rotate(p.spin || 0); g.fillStyle = c; g.shadowColor = c; g.shadowBlur = 10;
          g.beginPath(); g.moveTo(0, -p.r); g.lineTo(p.r * .7, 0); g.lineTo(0, p.r); g.lineTo(-p.r * .7, 0); g.closePath(); g.fill(); g.shadowBlur = 0;
          g.fillStyle = 'rgba(255,255,255,.65)'; g.beginPath(); g.moveTo(0, -p.r); g.lineTo(p.r * .35, -p.r * .1); g.lineTo(0, 0); g.closePath(); g.fill(); g.restore(); break;
        case 'flake':
          g.globalAlpha = a * Math.sin(Math.min(1, k) * Math.PI);
          g.save(); g.translate(p.x, p.y); g.rotate(p.spin || 0); g.scale(1, Math.abs(Math.cos((p.spin || 0) * 1.7)) * .8 + .2);
          g.fillStyle = c; g.fillRect(-p.r, -p.r * .6, p.r * 2, p.r * 1.2); g.restore(); break;
        case 'star':
          s = p.r * Math.sin(Math.min(1, k) * Math.PI);
          g.globalAlpha = a; g.fillStyle = c; g.save(); g.translate(p.x, p.y); g.rotate(p.spin || 0);
          g.beginPath(); g.moveTo(0, -s); g.quadraticCurveTo(0, 0, s, 0); g.quadraticCurveTo(0, 0, 0, s); g.quadraticCurveTo(0, 0, -s, 0); g.quadraticCurveTo(0, 0, 0, -s); g.fill(); g.restore(); break;
        default:
          g.globalAlpha = a * (p.flat ? 1 - k : Math.sin(Math.min(1, k) * Math.PI)); g.fillStyle = c;
          if (p.glow !== 0) { g.shadowColor = c; g.shadowBlur = p.glow || 8; }
          g.beginPath(); g.arc(p.x, p.y, p.r || 2, 0, 7); g.fill(); g.shadowBlur = 0;
      }
    }
    function draw() {
      g.setTransform(dpr, 0, 0, dpr, 0, 0); g.clearRect(0, 0, P.W, P.H);
      painters.forEach(function (fn) { g.save(); fn(g, P.t, P); g.restore(); });
      [false, true].forEach(function (add) {
        g.globalCompositeOperation = add ? 'lighter' : 'source-over';
        parts.forEach(function (p) {
          if (!!p.add !== add) return;
          var a = p.a == null ? 1 : p.a;
          if (p.fadeIn && p.age < p.fadeIn) a *= p.age / p.fadeIn;
          shape(p, p.age / p.life, a);
        });
      });
      g.globalAlpha = 1; g.globalCompositeOperation = 'source-over'; g.shadowBlur = 0;
    }
    function frame() {
      if (!el.isConnected) { window.removeEventListener('resize', size); return; }
      var t = now(), h = 1 / 90, guard = 0;
      if (t + .05 < simT) reset();                            // перемотка назад — копим заново
      while (simT + h <= t && guard++ < 1200) { simT += h; step(h, simT); }
      draw();
      requestAnimationFrame(frame);
    }
    el._fxnDraw = frame;                                      // лаборатория: дорисовать кадр после перемотки
    requestAnimationFrame(frame);
  }
  // готовые выбросы частиц
  var PS = {
    sparks: function (P, x, y, n, o) {
      o = o || {};
      for (var i = 0; i < n; i++) {
        var a = o.a0 == null ? rnd(0, Math.PI * 2) : rnd(o.a0, o.a1), v = rnd(o.v0 || 380, o.v1 || 1300) * (Math.random() < .2 ? 1.4 : 1);
        P.add({shape: 'streak', x: x, y: y, vx: Math.cos(a) * v, vy: Math.sin(a) * v - rnd(80, 260) * (o.lift == null ? 1 : o.lift), g: o.g == null ? 900 : o.g, drag: o.drag || .3,
          life: rnd(.6, 1.5) * (o.life || 1), w: rnd(1.6, 3.4) * (o.w || 1), c0: o.c0, c1: o.c1, add: true, tail: o.tail, a: o.alpha});
      }
    },
    smoke: function (P, x, y, n, o) {
      o = o || {};
      for (var i = 0; i < n; i++) P.add({shape: 'smoke', x: x + rnd(-(o.sx || 40), o.sx || 40), y: y + rnd(-(o.sy || 20), o.sy || 20), vx: rnd(-(o.vx || 90), o.vx || 90),
        vy: rnd(o.vy0 == null ? -50 : o.vy0, o.vy1 == null ? 10 : o.vy1), r: rnd(40, 90) * (o.size || 1), grow: o.grow || 40, drag: .4, life: rnd(1.6, 2.6) * (o.life || 1), c0: o.c || [70, 62, 58], a: o.a || .22});
    },
    stars: function (P, x, y, n, o) {
      o = o || {};
      for (var i = 0; i < n; i++) {
        var a = rnd(0, Math.PI * 2), v = rnd(o.v0 || 60, o.v1 || 420);
        P.add({shape: 'star', x: x, y: y, vx: Math.cos(a) * v, vy: Math.sin(a) * v, drag: .15, g: o.g || 0, life: rnd(.6, 1.4) * (o.life || 1), r: rnd(3, 9) * (o.size || 1),
          spin: rnd(0, 1), spinV: rnd(-2, 2), c0: o.c0 || [255, 255, 255], c1: o.c1, add: true});
      }
    },
    rise: function (P, c0, c1, o) {        // поток пылинок снизу вверх (для P.every)
      o = o || {};
      return function () {
        P.add({x: rnd(o.x0 == null ? 0 : o.x0 * P.W, o.x1 == null ? P.W : o.x1 * P.W), y: o.y == null ? P.H + 10 : o.y * P.H, vx: rnd(-20, 20), vy: -rnd(o.v0 || 40, o.v1 || 150),
          life: rnd(1.6, 3) * (o.life || 1), r: rnd(1, 2.6) * (o.size || 1), wob: 25, ph: rnd(0, 6), c0: c0, c1: c1, add: true, a: o.a});
      };
    }
  };

  var NEXT = {
    // начало и конец боя, короткий отдых — static/fx-table.js
    'session-start': {dur: 3900, sound: 'session', build: function (d) { return nbook(d, false); }, start: function (el) { bookFx(el, false); }},
    'session-end': {dur: 4100, sound: 'session-end', build: function (d) { return nbook(d, true); }, start: function (el) { bookFx(el, true); }},

    // Долгий отдых: звёзды прочерчивают дуги вокруг полюса (ночь за секунды), луна садится, светает, солнце встаёт,
    // туман; затем по очереди наполняются хиты, ячейки и силы.
    'long-rest': {dur: 5400, sound: 'rest-long', build: function (d) {
      var row = [['heart', 'Хиты', '#ff6b6b'], ['gem', 'Ячейки', '#7fb4ff'], ['star', 'Силы', '#ffd36b']].map(function (r, i) {
        var ic = r[0] === 'heart' ? ICON.heart : r[0] === 'star' ? ICON.star5 :
          '<svg viewBox="0 0 24 24"><path fill="currentColor" d="M12 2l7 7-7 13-7-13z"/><path fill="rgba(255,255,255,.5)" d="M12 2l3 7h-6z"/></svg>';
        return '<div class="fxn-lr-res" style="--c:' + r[2] + ';--d:' + (3.85 + i * .22).toFixed(2) + 's"><span class="orb"><i class="fill"></i>' + ic + '</span><small>' + r[1] + '</small></div>';
      }).join('');
      var birds = times(3, function (i) { return '<svg class="fxn-lr-bird" viewBox="0 0 20 8" style="--d:' + (3.3 + i * .22).toFixed(2) + 's;--y:' + (i * 16) + 'px"><path d="M0 6q5-6 10 0q5-6 10 0"/></svg>'; });
      return {cls: 'fxn fxn-lr', html: '<div class="fxn-layer fxn-lr-night"></div><div class="fxn-layer fxn-lr-dawn"></div>' + stage(5.4) +
        '<div class="fxn-lr-moon"></div><div class="fxn-lr-sun"><i></i></div>' + birds +
        '<svg class="fxn-layer fxn-lr-land" viewBox="0 0 400 200" preserveAspectRatio="xMidYMax slice" aria-hidden="true">' +
        '<path class="far" d="M0 120L40 96L70 110L110 78L150 108L190 90L230 112L270 84L320 110L360 92L400 104V200H0z"/>' +
        '<path class="near" d="M0 150Q80 128 170 146T400 140V200H0z"/>' +
        '<path class="tent" d="M236 160l22-34 22 34z"/><path class="tent" d="M282 162l15-24 15 24z"/></svg>' +
        '<div class="fxn-layer fxn-lr-mist"></div>' +
        '<div class="fxn-stage fxn-lr-text">' + kicker('Ночь прошла', 3.25) + ntitle('Долгий отдых', 3.4) +
        '<div class="fxn-lr-row">' + row + '</div>' + nsub(d.sub || 'Хиты, ячейки и силы восстановлены', 4.5) + '</div>'};
    }, start: function (el) {
      fxCanvas(el, function (P) {
        var stars = [], pole = [0, 0], R = 0;
        for (var i = 0; i < 170; i++) stars.push({r: Math.sqrt(Math.random()), a: rnd(0, Math.PI * 2), s: rnd(.5, 1.6), b: rnd(.25, 1)});
        P.paint(function (g, t) {
          pole = [P.W * .5, P.H * .1]; R = Math.hypot(P.W, P.H) * .95;
          var fade = t < 2.6 ? 1 : Math.max(0, 1 - (t - 2.6) / 1.5); if (!fade) return;
          var len = Math.min(t, 3.6) * .26;
          g.lineCap = 'round';
          stars.forEach(function (s) {
            var r = 20 + s.r * R;
            g.strokeStyle = 'rgba(220,230,255,' + (s.b * fade * .75).toFixed(3) + ')'; g.lineWidth = s.s;
            g.beginPath(); g.arc(pole[0], pole[1], r, s.a, s.a + len); g.stroke();
          });
        });
        P.every(0, 2.4, 10, function () {
          P.add({x: rnd(.1, .9) * P.W, y: rnd(.6, .9) * P.H, vx: rnd(-20, 20), vy: rnd(-20, 10), wob: 30, wf: 2, ph: rnd(0, 6), life: rnd(1.4, 2.2), r: rnd(1.2, 2), c0: [210, 255, 140], add: true, glow: 10});
        });
        P.at(3.85, function () {
          el.querySelectorAll('.fxn-lr-res .orb').forEach(function (o, i) {
            var p = P.pt(o), c = [[255, 107, 107], [127, 180, 255], [255, 211, 107]][i];
            P.at(3.85 + i * .22 + .35, function () { PS.stars(P, p[0], p[1], 10, {c0: [255, 255, 255], c1: c, v1: 160, size: .7}); });
          });
        });
      });
    }},

    // Новая добыча: сундук падает в луч света (пыль), замок дрожит, крышку выбивает — фонтан монет и камней с отскоком,
    // из сундука поднимается карточка с тем, что положили.
    'loot': {dur: 4300, sound: 'loot', build: function (d) {
      return {cls: 'fxn fxn-lt', html: '<div class="fxn-layer fxn-lt-spot"></div>' + stage(4.3) +
        '<div class="fxn-stage fxn-lt-col">' + ntitle('Новая добыча!', 1.35) +
        '<div class="fxn-lt-card"><small>В общей добыче</small><b>' + esc(d.sub || 'Сокровища отряда') + '</b></div>' +
        '<div class="fxn-lt-chest"><i class="fxn-lt-glow"></i><svg viewBox="0 0 200 170" aria-hidden="true"><ellipse class="shadow" cx="100" cy="160" rx="74" ry="9"/>' +
        '<g class="body"><rect class="wood" x="38" y="86" width="124" height="72" rx="6"/><rect class="plank" x="38" y="110" width="124" height="3"/><rect class="plank" x="38" y="134" width="124" height="3"/>' +
        '<rect class="band" x="56" y="86" width="9" height="72"/><rect class="band" x="135" y="86" width="9" height="72"/><rect class="band" x="38" y="86" width="124" height="7"/></g>' +
        '<ellipse class="inner" cx="100" cy="88" rx="58" ry="7"/>' +
        '<g class="lid"><path class="wood" d="M38 88V70q62-50 124 0v18z"/><rect class="band" x="56" y="50" width="9" height="38"/><rect class="band" x="135" y="50" width="9" height="38"/>' +
        '<path d="M38 74q62-48 124 0" fill="none" class="rim"/></g>' +
        '<g class="lock"><rect x="88" y="80" width="24" height="28" rx="4"/><circle cx="100" cy="92" r="3.4"/><path d="M100 94v7"/></g></svg></div></div>'};
    }, start: function (el) {
      fxCanvas(el, function (P) {
        var hot = P.rgb('--n-hot', '#ffd27a');
        P.at(.36, function () {
          var p = P.pt('.fxn-lt-chest svg', .5, 158 / 170);
          PS.smoke(P, p[0], p[1], 14, {sx: p[2] * .35, sy: 4, vx: 200, vy0: -50, vy1: -5, size: .5, grow: 30, life: .7, c: [140, 120, 96], a: .32});
        });
        P.at(1.05, function () {
          var p = P.pt('.fxn-lt-chest svg', .5, 86 / 170), floor = P.pt('.fxn-lt-chest svg', .5, 160 / 170)[1], w = p[2];
          PS.sparks(P, p[0], p[1], 40, {c0: hot, c1: [255, 140, 40], a0: -Math.PI * .95, a1: -Math.PI * .05, v0: 300, v1: 900, life: .8});
          var gems = [[90, 200, 255], [255, 90, 140], [120, 255, 160], [200, 120, 255]];
          for (var i = 0; i < 44; i++) {
            var gem = i % 6 === 5, side = rnd(-1, 1);
            P.add({shape: gem ? 'gem' : 'coin', x: p[0] + side * w * .18, y: p[1], vx: side * rnd(120, 420), vy: -rnd(520, 980), g: 1500, floor: floor + rnd(-4, 12), bounce: .42,
              spin: rnd(0, 6), spinV: rnd(8, 16) * (Math.random() < .5 ? -1 : 1), r: gem ? rnd(6, 9) : rnd(5, 8), life: rnd(2.6, 3.2),
              c0: gem ? gems[i % 4] : [255, 208, 84], c1: gem ? null : [176, 112, 30]});
          }
        });
        P.every(1.2, 4, 9, function () {
          var p = P.pt('.fxn-lt-chest svg', .5, .55);
          P.add({shape: 'star', x: p[0] + rnd(-p[2] * .6, p[2] * .6), y: p[1] + rnd(-p[3] * .9, p[3] * .3), life: rnd(.5, .9), r: rnd(5, 10), spin: rnd(0, 1), c0: [255, 255, 255], c1: hot, add: true});
        });
        P.every(1.1, 4.2, 18, function () {
          var p = P.pt('.fxn-lt-chest svg', .5, 88 / 170);
          P.add({x: p[0] + rnd(-p[2] * .25, p[2] * .25), y: p[1], vy: -rnd(60, 160), wob: 20, ph: rnd(0, 6), life: rnd(1.2, 2.2), r: rnd(1, 2.2), c0: [255, 255, 230], c1: hot, add: true});
        });
      });
    }},

    // Добыча распределена: кучка монет разлетается дугами по четырём кошелям, кошели подпрыгивают, сверху — печать с галочкой.
    'loot-distributed': {dur: 3100, sound: 'loot', build: function (d) {
      var bag = '<svg class="fxn-ld-bag" viewBox="0 0 60 64" aria-hidden="true"><path class="sack" d="M18 18Q6 30 8 46Q10 60 30 60T52 46Q54 30 42 18z"/>' +
        '<path class="neck" d="M18 18q12 6 24 0l3-8q-15 5-30 0z"/><path class="tie" d="M17 19q13 6 26 0"/><circle class="coin" cx="30" cy="42" r="6"/></svg>';
      return {cls: 'fxn fxn-ld', html: '<div class="fxn-layer fxn-lt-spot"></div>' + stage(3.1) +
        '<div class="fxn-stage"><div class="fxn-ld-board"><div class="fxn-ld-pile"><svg viewBox="0 0 120 70" aria-hidden="true">' +
        times(14, function (i) { var x = 30 + (i % 5) * 15 + (Math.floor(i / 5) % 2) * 7, y = 58 - Math.floor(i / 5) * 9; return '<ellipse cx="' + x + '" cy="' + y + '" rx="9" ry="4.5"/>'; }) +
        '</svg></div><div class="fxn-ld-seal"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"><path pathLength="1" d="M5 12.5l4.5 4.5L19 7.5"/></svg></div>' +
        '<div class="fxn-ld-bags">' + times(4, function (i) { return '<div class="fxn-ld-slot" style="--i:' + i + '">' + bag + '</div>'; }) + '</div></div>' +
        ntitle('Добыча распределена', 1.55, 'small') + nsub(d.sub || 'Каждый получил свою долю', 1.9) + '</div>'};
    }, start: function (el) {
      fxCanvas(el, function (P) {
        var n = 32;
        for (var j = 0; j < n; j++) (function (j) {
          P.at(.3 + j * .022, function () {
            var a = P.pt('.fxn-ld-pile svg', .5, .7), b = P.pt(el.querySelectorAll('.fxn-ld-slot svg')[j % 4], .5, .3), T = rnd(.5, .65);
            var x0 = a[0] + rnd(-a[2] * .25, a[2] * .25), y0 = a[1] + rnd(-6, 4), cx = (x0 + b[0]) / 2 + rnd(-30, 30), cy = Math.min(y0, b[1]) - rnd(60, 140);
            P.add({shape: 'coin', x: x0, y: y0, r: rnd(4.5, 6.5), spin: rnd(0, 6), spinV: rnd(10, 18), life: T, c0: [255, 208, 84], c1: [176, 112, 30],
              update: function (p, dt) {
                var k = Math.min(1, p.age / T), q = 1 - k;
                p.x = q * q * x0 + 2 * q * k * cx + k * k * b[0]; p.y = q * q * y0 + 2 * q * k * cy + k * k * b[1]; p.spin += p.spinV * dt;
              }});
          });
        })(j);
        P.at(1.32, function () { var p = P.pt('.fxn-ld-seal'); PS.stars(P, p[0], p[1], 16, {c1: P.rgb('--n-hot', '#ffd27a'), v1: 260}); });
      });
    }},

    // Стабилизирован: та же форма броска 1к4, новая картинка — защитный круг из рун замыкается вокруг бьющегося сердца.
    'stable': {hold: true, sound: 'stable', build: function (d) {
      var ticks = times(36, function (i) { return '<path d="M60 ' + (i % 3 ? 9 : 6) + 'V13" transform="rotate(' + (i * 10) + ' 60 60)"/>'; });
      return {cls: 'fxs-stable fxn-sb', html: '<div class="fxst-glow"></div><div class="fxst-dawn"></div><div class="fxn-layer fxn-sb-bg"></div>' + stage(60) +
        '<div class="fxs-center fxst-col"><div class="fxst-art fxn-sb-art"><svg class="ward" viewBox="0 0 120 120" aria-hidden="true">' +
        '<circle class="w1" pathLength="1" cx="60" cy="60" r="56"/><g class="spin">' + ticks + '</g><circle class="w2" pathLength="1" cx="60" cy="60" r="44"/>' +
        '<path class="hex" pathLength="1" d="M60 18L96 39V81L60 102L24 81V39Z"/></svg><i class="fxst-ring"></i><i class="fxst-ring" style="--d:2.8s"></i>' +
        '<span class="fxst-heart">' + ICON.heart + '</span></div>' + stableRest(d) + '</div>'};
    }, bind: function (el, end, d) { return SCENES.stable.bind(el, end, d); }, start: function (el) {
      fxCanvas(el, function (P) {
        P.every(0, 60, 9, function () {
          P.add({x: rnd(0, P.W), y: rnd(.3, 1) * P.H, vx: rnd(-12, 12), vy: -rnd(14, 40), wob: 16, ph: rnd(0, 6), life: rnd(2.5, 4), r: rnd(1, 2.2), c0: [170, 210, 255], add: true, glow: 8, a: .8});
        });
        P.at(.9, function () { var p = P.pt('.fxn-sb-art'); PS.stars(P, p[0], p[1], 14, {c0: [255, 255, 255], c1: [140, 195, 255], v0: 80, v1: 300}); });
      });
    }}
  };
  FX.SCENES_NEXT = NEXT;
  FX.fxCanvas = fxCanvas; FX.PS = PS;   // для лаборатории: свои частицы в сценах-предложениях

  // Начало и конец сессии: летопись открывается (обложка, листы, свет со страниц, название сессии проступает от руки) или захлопывается (пыль).
  function nbook(d, end) {
    var zero = d.number === 0, title = zero ? 'Пролог' : d.number ? 'Сессия ' + d.number : 'Сессия';
    var leaves = times(3, function (i) { return '<i class="fxn-ss-leaf" style="--d:' + ((end ? .2 : .78) + i * .11).toFixed(2) + 's"></i>'; });
    var lines = function (n) { return times(n, function (i) { return '<i class="ln' + (i === n - 1 ? ' s' : '') + '"></i>'; }); };
    return {cls: 'fxn fxn-ss' + (end ? ' end' : ''), html: '<div class="fxn-layer fxn-ss-glow"></div><div class="fxn-layer fxn-ss-rays"></div>' + stage(end ? 4.1 : 3.9) +
      '<div class="fxn-stage fxn-ss-col">' + kicker(zero ? (end ? 'Конец пролога' : 'Начало истории') : end ? 'Конец главы' : 'Новая глава', end ? 1.95 : .95) + ntitle(title, end ? 1.8 : 1.05) +
      '<div class="fxn-ss-book"><div class="fxn-ss-spread">' +
      '<div class="fxn-ss-page r"><div class="fxn-ss-hand">' + esc(end ? 'До встречи за столом' : (d.sub || 'Начинаем!')) + '</div>' + lines(5) + '</div>' + leaves +
      '<div class="fxn-ss-cover"><div class="front"><i class="orn"></i><span class="emb">' + ICON.star4 + '</span></div>' +
      '<div class="back"><b class="drop">' + esc(d.number || '✦') + '</b>' + lines(6) + '</div></div></div></div>' +
      (end ? nsub(d.sub || 'Сессия завершена', 2.2) : '') + '</div>'};
  }
  function bookFx(el, end) {
    fxCanvas(el, function (P) {
      var hot = P.rgb('--n-hot', '#ffd27a');
      if (!end) {
        P.at(1.0, function () { var p = P.pt('.fxn-ss-spread', .5, .45); PS.stars(P, p[0], p[1], 18, {c1: hot, v0: 80, v1: 380}); });
        P.every(1.0, 3.9, 30, function () {
          var p = P.pt('.fxn-ss-spread', .5, .4);
          P.add({x: p[0] + rnd(-p[2] * .45, p[2] * .45), y: p[1] + rnd(-p[3] * .2, p[3] * .3), vy: -rnd(30, 110), wob: 22, ph: rnd(0, 6), life: rnd(1.4, 2.4), r: rnd(1, 2.2), c0: [255, 250, 225], c1: hot, add: true});
        });
      } else {
        P.at(1.62, function () {
          var p = P.pt('.fxn-ss-spread', .75, .95);
          PS.smoke(P, p[0] - p[2] * .26, p[1], 8, {sx: 10, sy: 8, vx: 60, vy0: -40, vy1: 0, size: .45, life: .9, c: [170, 150, 120], a: .3});
          PS.smoke(P, p[0] + p[2] * .26, p[1], 8, {sx: 10, sy: 8, vx: 60, vy0: -40, vy1: 0, size: .45, life: .9, c: [170, 150, 120], a: .3});
          for (var i = 0; i < 30; i++) P.add({x: p[0] + rnd(-p[2] * .28, p[2] * .28), y: p[1] - rnd(0, p[3] * .6), vx: rnd(-160, 160), vy: -rnd(20, 120), g: 90, drag: .3, life: rnd(1, 1.8), r: rnd(.8, 1.8), c0: [255, 240, 200], c1: [120, 110, 90], add: true, glow: 4});
        });
        P.every(1.9, 4.1, 14, PS.rise(P, hot, [255, 255, 255], {v0: 15, v1: 50, a: .6, size: .8}));
      }
    });
  }

  FX.scenePick = FX.scenePick || {};          // лаборатория: {имя: 'old' | 'new'} — какую версию сыграть
  // Эти сцены на сайте перерисованы позже «киношных» (11 декабря): по умолчанию играет местная версия, «киношная» — в лаборатории
  var LOCAL_FIRST = {'long-rest': 1, 'session-start': 1, 'session-end': 1};
  FX.sceneVersion = function (name) {
    if (!NEXT[name]) return 'old';
    var pick = FX.scenePick[name] || (LOCAL_FIRST[name] ? 'old' : 'new');
    return pick === 'new' ? 'new' : 'old';
  };
  function sceneDef(name) { return FX.sceneVersion(name) === 'new' ? NEXT[name] : SCENES[name]; }

  var queue = [], active = null, idle = [], waitT = 0;
  FX.busy = function () { return !!active || queue.length > 0; };
  FX.playing = function () { return !!active; };
  // менеджер слоёв (static/layers.js): заставка ждёт, пока закроют окно броска и человек допишет текст
  var LY = window.Layers;
  function mustWait() { return !!LY && (!LY.may('scene') || LY.typing()); }
  if (LY) {
    doc.addEventListener('layers:free', function () { if (!active && queue.length) next(); });
    doc.addEventListener('focusout', function () { if (!active && queue.length) setTimeout(function () { if (!active && queue.length) next(); }, 50); });
  }
  FX.onIdle = function (fn) { idle.push(fn); };
  // заголовок сцены не рвётся посреди слова («Стабилизиров-ан»): если слово не влезает в строку, шрифт уменьшается
  function fitTitles(root) {
    root.querySelectorAll('.fxs-title, .fxn-title').forEach(function (t) {
      var size = parseFloat(getComputedStyle(t).fontSize), guard = 0;
      while (t.scrollWidth > t.clientWidth + 1 && size > 14 && guard++ < 30) { size *= .93; t.style.fontSize = size + 'px'; }
    });
  }
  FX.fitTitles = fitTitles;
  // Линии, которые «прочерчиваются» (pathLength + штрих), на растянутом рисунке обрывались на трети: длину штриха браузер считает
  // в единицах рисунка, а чертит в пикселях экрана. Пересчитываем pathLength под настоящую длину линии на экране.
  function fitLines(root) {
    Array.prototype.forEach.call(root.querySelectorAll('svg [pathLength]'), function (p) {
      try {
        if (getComputedStyle(p).vectorEffect !== 'non-scaling-stroke') return;
        var m = p.getCTM(), len = p.getTotalLength(), n = 24, real = 0, i, q, x, y, px, py;
        if (!m || !len) return;
        for (i = 0; i <= n; i++) {
          q = p.getPointAtLength(len * i / n); x = m.a * q.x + m.c * q.y; y = m.b * q.x + m.d * q.y;
          if (i) real += Math.sqrt((x - px) * (x - px) + (y - py) * (y - py));
          px = x; py = y;
        }
        if (real) p.setAttribute('pathLength', (+p.getAttribute('pathLength') * len / real * .98).toFixed(5));
      } catch (e) { /* рисунок ещё не на странице — линия останется как была */ }
    });
  }
  FX.fitLines = fitLines;
  FX.scene = function (name, data) {
    if (!SCENES[name] && !NEXT[name]) return;
    if (calm() && FX.calm(name, data || {})) { if (!active && !queue.length) setTimeout(rest, 0); return; }      // тихая сессия: вместо сцены — сообщение
    queue.push([name, data || {}]);
    if (!active) next();
  };
  function rest() { if (!active && !queue.length) idle.forEach(function (fn) { try { fn(); } catch (e) { /* ничего */ } }); }
  // тихую сессию включили или выключили: звучащее смолкает, очередь сцен уходит сообщениями, идущая сцена гаснет.
  // Сцену, что ждёт ответа человека, не обрываем (на телевизоре отвечать некому — гаснет и она)
  FX.hush = function () {
    OUTS.forEach(FX.out);
    if (!calm()) return;
    var had = queue.length;
    queue = queue.filter(function (it) { return !FX.calm(it[0], it[1]); });
    if (active && !active.force && (!active.hold || FX.bigScreen)) active.end();
    else if (had && !active && !queue.length) setTimeout(rest, 0);
  };
  function next() {
    clearTimeout(waitT);
    if (queue.length && mustWait()) { active = null; LY.wait('scene', 'заставка'); waitT = setTimeout(next, 700); return; }
    var it = queue.shift();
    if (!it) { active = null; rest(); return; }
    var sc = sceneDef(it[0]), b = sc.build(it[1]);
    var el = doc.createElement('div');
    el.className = 'fxs ' + b.cls;
    if (b.style) el.setAttribute('style', b.style);            // сцена может задать свои такты (--hit у «Бой!» — по записи)
    el.setAttribute('role', 'status'); el.setAttribute('aria-live', 'polite');
    el.innerHTML = b.html + (sc.hold ? '' : '<div class="fxs-skip">нажмите, чтобы пропустить</div>');
    doc.body.appendChild(el);
    // открытое окно (карточка героя) лежит в верхнем слое браузера — сцена видна поверх него, только если тоже встанет туда
    if (el.showPopover && doc.querySelector('dialog[open]')) { el.setAttribute('popover', 'manual'); try { el.showPopover(); } catch (e) { /* останется под окном */ } }
    fitTitles(el); fitLines(el);
    if (FX.speed !== 1) el.getAnimations({subtree: true}).forEach(function (a) { a.playbackRate = FX.speed; });
    var snd = b.sound || sc.sound;                             // у разных исходов одной сцены бывает свой звук («Массивный урон»)
    if (FX.take && snd) FX.take(snd, it[1]);          // у звука несколько записей — какая (static/fx-picks.js); сцена могла выбрать сама
    var lag = typeof sc.soundAt === 'function' ? sc.soundAt(it[1]) : sc.soundAt;          // звук позже картинки, с
    if (lag) setTimeout(function () { if (el.isConnected) sound(snd); }, reduced() ? 0 : ms(lag * 1000)); else sound(snd);
    if (sc.start) { try { sc.start(el, it[1]); } catch (e) { /* без частиц */ } }
    var done = false, timer;
    var end = function () {
      if (done) return; done = true; clearTimeout(timer);
      el.classList.add('out');
      setTimeout(function () { el.remove(); if (LY) LY.hide('scene'); next(); }, ms(reduced() ? 150 : 480));
    };
    active = {el: el, end: end, name: it[0], hold: !!sc.hold, force: !!it[1].force};
    if (LY) LY.show('scene', {el: el, hold: true});         // короткая — её не обрывают, окна ждут, пока доиграет
    if (sc.hold) { el.classList.add('hold'); if (sc.bind) sc.bind(el, end, it[1]); return; }   // ждёт ответа и закрывается сама
    el.addEventListener('click', end);
    timer = setTimeout(end, reduced() && !sc.read ? 1600 : ms(b.dur || sc.dur));     // read — карточку с текстом успевают прочесть; b.dur — длина под запись
  }
  FX.skip = function () { queue.length = 0; if (active) active.end(); };

  /* ==========================================================================
     Компактные эффекты на карточке
     ========================================================================== */
  var ICON2 = {
    hourglass: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M6 2h12M6 22h12M7 2c0 5 5 6 5 10s-5 5-5 10M17 2c0 5-5 6-5 10s5 5 5 10"/>' +
      '<path class="sand-top" d="M8.5 5h7l-3.5 5z" fill="currentColor" stroke="none"/><path class="sand-bot" d="M8 21l4-4 4 4z" fill="currentColor" stroke="none"/><path class="sand-run" d="M12 11v8" stroke-dasharray="1 2"/></svg>',
    mute: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 9h4l5-4v14l-5-4H4z" fill="currentColor" fill-opacity=".25"/><path d="M16 9l5 6M21 9l-5 6"/></svg>',
    wave: '<svg viewBox="0 0 20 40" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"><path d="M4 4q12 16 0 32"/></svg>'
  };
  function label(text, color, dur, own) {       // own — цвет не из темы: плашка под ним тёмная
    return '<span class="fxc-label' + (own ? ' own' : '') + '" style="--lc:' + (color || 'var(--accent)') + ';--ld:' + (dur || 2) + 's">' + esc(text) + '</span>';
  }
  function num(text, color, size) { return '<span class="fxc-num' + (size ? ' ' + size : '') + '" style="--nc:' + color + '">' + esc(text) + '</span>'; }
  function burst(cls, n, dist, style) {
    return times(n, function (i) {
      var a = (i / n) * Math.PI * 2 + rnd(-.2, .2), r = rnd(dist * .6, dist);
      return '<i class="' + cls + '" style="' + (style || '') + '--dx:' + px(Math.cos(a) * r) + ';--dy:' + px(Math.sin(a) * r) + ';transform:rotate(' + (a * 57.3).toFixed(0) + 'deg)"></i>';
    });
  }
  function rising(cls, n, o) {
    return times(n, function () {
      return '<i class="' + cls + '" style="left:' + rnd(8, 88).toFixed(1) + '%;--s:' + px(rnd(o.min, o.max)) + ';--d:' + rnd(0, o.delay || .7).toFixed(2) + 's;--dur:' +
        rnd(1.2, 1.9).toFixed(2) + 's;--dx:' + px(rnd(-14, 14)) + '">' + (o.html || '') + '</i>';
    });
  }
  function center(html) { return '<span style="left:50%;top:50%">' + html + '</span>'; }
  function sweep(color, delay) { return '<span class="fxc-sweep" style="--sw:color-mix(in srgb,' + color + ' 45%,transparent);--d:' + (delay || 0) + 's"></span>'; }
  // host — что анимировать целиком (тряска, наклон); класс снимается после эффекта
  // удары по щиту, падение и возвращение, спасброски, гибель, натуральные 20 и 1, печати состояний — static/fx-cards.js
  var CARDS = {
    damage: {dur: 1700, build: function (d) {
      var lvl = d.light ? 'light' : d.heavy ? 'big' : '', h = '', tier = d.light ? 'light' : d.heavy ? 'heavy' : 'normal';
      var rec = d.hit && FX.DMG ? FX.DMG.recipe(d.hit) : null;          // свой ролик по оружию, заклинанию или типу урона (static/fx-damage.js)
      var r = rec ? rec(d, tier, d.shield ? .18 : 0) : null;
      if (d.shield) h += '<span class="fxc-shield' + (d.broke ? ' broke' : '') + '"' + (d.hit && FX.DMG ? FX.DMG.tint(d.hit) : '') + '></span>';
      if (r) h += r.html;
      else {                                                            // без типа удара — когти, как раньше
        h += '<span class="fxc-tint fxc-dmg' + (d.light ? ' soft' : '') + '"></span><span style="inset:0" class="' + lvl + '">' +
          times(d.light ? 1 : d.heavy ? 4 : 3, function (i, n) { return '<i class="fxc-slash" style="--y:' + ((i - (n - 1) / 2) * (d.heavy ? 16 : 14)) + 'px;--d:' + ((d.shield ? .18 : 0) + i * .07).toFixed(2) + 's"></i>'; }) + '</span>';
        if (d.heavy) h += center(burst('fx-p fxc-shard', 12, 80, '--fx-c:var(--red);--d:.1s;'));
      }
      if (d.hit && d.hit.c && FX.DMG) h += FX.DMG.crit(d);
      if (!d.bare) h += num('−' + (d.amount || ''), 'var(--red)', d.heavy ? 'big' : d.light ? 'small' : '');          // bare — хиты врага от зрителя скрыты: удар без числа
      if (d.shield) h += label(d.broke ? 'Щит пробит' : 'Часть урона принял щит', 'var(--blue)', 1.7);
      return {html: h, run: r && r.run, host: (r && r.host) || (d.heavy ? 'fx-shake-big' : d.light ? 'fx-nudge' : 'fx-shake'), tier: tier,
              // критический удар звучит своим звуком (выбор Мастера 18.12.2026), остальные — по оружию или по силе удара
              sound: d.hit && d.hit.c ? 'dmg-crit' : (r && r.sound) || (d.hit && d.hit.k === 'n' && FX.TUNES['dmg-claws'] ? 'dmg-claws' : '') || (d.heavy ? 'heavy' : d.light ? 'light-hit' : 'hit'),
              pre: d.shield ? 'shield-soft' : '', lag: d.shield ? .18 : 0};          // сначала звякнул щит, потом прошёл удар
    }},
    heal: {dur: 1800, build: function (d) {
      return {html: '<span class="fxc-tint fxc-heal"></span>' + rising('fxc-plus', 10, {min: 12, max: 22, html: '+'}) +
        num('+' + (d.amount || ''), 'var(--green)') + label('Лечение', 'var(--green)', 1.8), sound: 'heal'};
    }},
    'conc-start': {dur: 1700, build: function () {
      return {html: '<svg class="fxc-conc-ring" viewBox="0 0 80 80"><circle class="draw" pathLength="1" cx="40" cy="40" r="32"/><circle class="draw d2" pathLength="1" cx="40" cy="40" r="25"/></svg>' +
        '<span class="fxc-runes"><i></i><i></i><i></i></span>' + label('Концентрация', 'var(--secret)', 1.7), sound: 'conc-start'};
    }},
    'conc-held': {dur: 1500, build: function () {
      return {html: '<svg class="fxc-conc-ring held" viewBox="0 0 80 80"><circle cx="40" cy="40" r="32"/><circle cx="40" cy="40" r="25"/></svg>' +
        '<span class="fxc-ring" style="--rc:var(--secret);--d:.2s"></span>' + label('Концентрация удержана', 'var(--secret)', 1.5), sound: 'conc-held'};
    }},
    'conc-lost': {dur: 1500, build: function () {
      return {html: '<span class="fxc-conc"></span>' + center(burst('fx-p fxc-shard', 10, 75)) +
        label('Концентрация сорвана', 'var(--secret)', 1.5), host: 'fx-shake', sound: 'conc'};
    }},
    inspiration: {dur: 1900, build: function () {
      return {html: '<span class="fxc-star">' + ICON.star4 + '</span>' + center(burst('fx-p fxc-glint', 8, 60, '--fx-c:var(--fx-insp);')) +
        sweep('var(--fx-insp)', .5) + label('Вдохновение', 'var(--fx-insp)', 1.9, true), sound: 'insp'};
    }},
    'insp-spend': {dur: 1600, build: function () {
      return {html: '<span class="fxc-star spend">' + ICON.star4 + '</span>' + center(burst('fx-p fxc-glint', 14, 95, '--d:.35s;--fx-c:var(--fx-insp);')) +
        '<span class="fxc-tint fxc-lvl" style="--td:1.2s;--lv:var(--fx-insp)"></span>' + label('Вдохновение использовано', 'var(--fx-insp)', 1.6, true), sound: 'insp-spend'};
    }},
    level: {dur: 1900, build: function (d) {
      return {html: '<span class="fxc-tint fxc-lvl"></span>' + times(3, function (i) { return '<i class="fxc-chev" style="--d:' + (i * .22) + 's"></i>'; }) +
        sweep('var(--fx-level)', .4) + label('Уровень ' + (d.level || '↑'), 'var(--fx-level)', 1.9, true), sound: 'level'};
    }},
    'exh-on': {dur: 2000, build: function () {
      return {html: '<span class="fxc-weight"></span>' + times(9, function () {
        return '<i class="fxc-ash" style="left:' + rnd(5, 92).toFixed(1) + '%;--d:' + rnd(0, .8).toFixed(2) + 's;--s:' + px(rnd(2, 4)) + '"></i>';
      }) + label('Истощение', 'var(--muted)', 2), host: 'fx-sag', sound: 'exh'};
    }},
    'exh-warn': {dur: 2600, build: function () {
      return {html: '<span class="fxc-warn"></span><span class="fxc-hourglass">' + ICON2.hourglass + '</span>' +
        label('Истощение 5: ещё одна степень смертельна', 'var(--red)', 2.6), host: 'fx-tremble', sound: 'exh-warn'};
    }},
    'exh-off': {dur: 1600, build: function () {
      return {html: sweep('var(--accent2)') + rising('fxc-plus', 6, {min: 8, max: 12, html: '✦'}) +
        label('Истощение снято', 'var(--green)', 1.6), host: 'fx-lift', sound: 'exh-off'};
    }},
    cond: {dur: 2200, build: function (d) { return condition(d.id, d.name || COND[d.id] || 'Состояние'); }},
    'cond-off': {dur: 1500, build: function (d) {
      return {html: '<span class="fxc-sweep fxc-clear" style="--d:0s"></span>' + center(burst('fx-p fxc-glint', 8, 70)) +
        label('Снято: ' + (d.name || 'состояние'), 'var(--green)', 1.5), sound: 'clear'};
    }}
  };
  function condition(id, name) {
    var h = '', host = '', lc = 'var(--accent)', snd = 'cond';
    switch (id) {
      case 'poisoned': lc = 'var(--green)';
        h = '<span class="fxc-tint fxc-poison"></span>' + rising('fxc-bubble', 12, {min: 7, max: 15, delay: 1}); break;
      case 'charmed': lc = '#ff7eb6';
        h = '<span class="fxc-tint fxc-charm"></span>' + rising('fxc-hearty', 8, {min: 12, max: 22, delay: .9, html: ICON.heart}); break;
      case 'frightened': lc = 'var(--secret)'; host = 'fx-tremble';
        h = '<span class="fxc-fear"></span>'; break;
      case 'stunned': case 'incapacitated': lc = '#ffd94a';
        h = '<span class="fxc-orbit"><span class="fxc-orbit-in"><i>' + ICON.star5 + '</i><i>' + ICON.star5 + '</i><i>' + ICON.star5 + '</i></span></span>'; break;
      case 'paralyzed': lc = 'var(--blue)'; host = 'fx-para';
        h = '<span class="fxc-tint fxc-para"></span>' + ['5%', '38%', '68%'].map(function (x, i) { return '<span class="fxc-bolt" style="left:' + x + ';width:28%;--d:' + (i * .22) + 's">' + ICON.bolt + '</span>'; }).join(''); break;
      case 'petrified': lc = 'var(--muted)'; host = 'fx-stone';
        h = '<span class="fxc-stone"></span><svg class="fxc-crack" viewBox="0 0 100 100" preserveAspectRatio="none"><path pathLength="1" d="M30 0l6 22-8 14 10 18-5 20 7 26" vector-effect="non-scaling-stroke"/>' +
          '<path pathLength="1" style="--d:1.35s" d="M70 100l-6-24 9-12-7-20 6-18M36 22l14 6 6-8M63 56l14 3" vector-effect="non-scaling-stroke"/></svg>' +
          times(6, function (i) { return '<i class="fxc-chip" style="left:' + (12 + i * 15) + '%;--d:' + (1.5 + rnd(0, .4)).toFixed(2) + 's;--r:' + Math.round(rnd(-90, 90)) + 'deg"></i>'; }); break;
      case 'grappled': case 'restrained': lc = 'var(--muted)'; host = 'fx-shake';
        h = '<span class="fxc-chain"></span><span class="fxc-chain b"></span>'; break;
      case 'prone': lc = 'var(--muted)'; host = 'fx-knock';
        h = times(4, function (i) { return '<i class="fxc-dust" style="left:' + (10 + i * 22) + '%;--dx:' + px((i - 1.5) * 22) + ';--d:' + (.18 + i * .04).toFixed(2) + 's"></i>'; }); break;
      case 'blinded': lc = 'var(--muted)';
        h = '<span class="fxc-ink"></span><span class="fxc-eye">' + ICON.eye + '</span>'; break;
      case 'invisible': lc = 'var(--blue)'; host = 'fx-fadeout';
        h = '<span class="fxc-ripple"></span>'; break;
      case 'deafened': lc = 'var(--accent)'; host = 'fx-hush';   // карточка размывается, звук бьётся в «уши» по бокам и глохнет
        h = ['l', 'r'].map(function (side) {
          return '<span class="fxc-ear ' + side + '">' + times(3, function (i) { return '<i style="--d:' + (i * .22).toFixed(2) + 's">' + ICON2.wave + '</i>'; }) + '</span>';
        }).join('') + '<span class="fxc-mute">' + ICON2.mute + '</span>'; break;
      case 'unconscious': return CARDS.down.build({});
      default:            // всё, у чего нет своей картинки, — печать с названием
        return {html: '<span class="fxc-stamp">' + esc(name) + '</span>', host: 'fx-shake', sound: 'cond'};
    }
    return {html: h + label(name, lc, 2.2), host: host, sound: snd};
  }
  FX.CARDS = CARDS;
  // помощники для файлов с роликами (static/fx-damage.js)
  FX.h = {esc: esc, rnd: rnd, px: px, times: times, burst: burst, rising: rising, center: center, sweep: sweep, num: num, label: label, ICON: ICON, ms: ms, reduced: reduced, sound: sound, stage: stage, ntitle: ntitle, nsub: nsub,
    embers: embers, motes: motes, rune: rune, sword: sword, steelDefs: steelDefs};

  // куда лечь эффекту на трекере: каждый — на свой блок (концентрация — на «Концентрацию», состояния — на «Состояния»,
  // вдохновение — на звезду; если она спрятана в компактном виде — на портрет героя); остальное — на хиты
  var ZONE = {'conc-start': 'conc', 'conc-held': 'conc', 'conc-lost': 'conc',
    cond: 'cond', 'cond-off': 'cond', 'exh-on': 'cond', 'exh-warn': 'cond', 'exh-off': 'cond',
    inspiration: 'insp', 'insp-spend': 'insp'};
  function anchorFor(el, name) {
    var z = ZONE[name];
    if (z) {
      var zone = el.querySelector('[data-fx-zone="' + z + '"]');
      if (zone && visible(zone) && zone.offsetHeight >= 56) return zone;   // в компактном виде строка низкая — эффект ляжет на хиты
    }
    if (z === 'insp') {
      var hero = el.closest && el.closest('.hero'), pic = hero && hero.querySelector('.hero-pic');
      if (pic && visible(pic)) return pic;
    }
    return el.querySelector('[data-fx-anchor]') || el;
  }
  FX.card = function (el, name, data) {
    var c = CARDS[name];
    if (!el || !c) return;
    if (doc.querySelectorAll('.fxc').length >= 6) return;    // массовое действие: не больше шести эффектов разом
    var host = anchorFor(el, name);
    var b = c.build(data || {});
    // «уменьшить движение»: финал добивания короче карточки, и «Без сознания» осталась бы на уже павшей строке — от карточки только звук
    if (reduced() && FX.finish && el.dataset && el.dataset.fxFinal) { if (!data || !data.silent) sound(b.sound, true, b.tier); return; }
    host.classList.add('fx-host');
    var layer = doc.createElement('span');
    layer.className = 'fxc'; layer.setAttribute('aria-hidden', 'true');
    layer.innerHTML = b.html;
    host.appendChild(layer);
    fitLines(layer);
    var stop = b.run ? b.run(layer) : null;                  // рисунок на canvas (static/fx-strike.js)
    var own = host.dataset && host.dataset.fxZone && host.dataset.fxZone !== 'hp';   // свой блок трекера: трясётся он, а не вся карточка
    var shaker = b.host ? (el.matches('tr') || own ? host : el) : null;
    if (shaker) { shaker.classList.remove(b.host); void shaker.offsetWidth; shaker.classList.add(b.host); }
    if (FX.speed !== 1) layer.getAnimations({subtree: true}).concat(shaker ? shaker.getAnimations() : []).forEach(function (a) { a.playbackRate = FX.speed; });
    if (!data || !data.silent) {
      // у звука несколько записей (static/fx-picks.js): какая — по герою и событию, чтобы у всех экранов стола звучала одна и та же
      if (FX.take && b.sound) try { FX.take(b.sound, {key: ((el.dataset && el.dataset.fxKey) || '') + ':' + name + ':' + JSON.stringify(data || {})}); } catch (e) { /* любая запись */ }
      if (b.pre && Date.now() - lastCardSound >= 450) {          // звук в два шага: вступление сразу, главный — в свой миг
        sound(b.pre);
        setTimeout(function () { sound(b.sound, true, b.tier); }, reduced() ? 0 : ms((b.lag || 0) * 1000));
      } else sound(b.sound, true, b.tier);
    }
    hold(reduced() ? 1800 : ms(c.dur + 100));
    setTimeout(function () {
      if (stop) stop();
      layer.remove();
      if (shaker) shaker.classList.remove(b.host);
    }, reduced() ? 1800 : ms(c.dur + 100));
    return layer;
  };
  // та же карточка после обновления страницы (live.js заменяет разметку целиком)
  function current(el) {
    if (el.isConnected || !el.dataset.fxKey) return el;
    var same = Array.prototype.filter.call(doc.querySelectorAll('[data-fx-key="' + el.dataset.fxKey + '"]'), function (x) { return x.tagName === el.tagName && visible(x); });
    return same[0] || el;
  }
  // пока карточки играют, страницу нельзя перерисовывать: новая разметка оборвёт анимацию (live.js ждёт FX.cardsBusy())
  var busyUntil = 0;
  function hold(t) { busyUntil = Math.max(busyUntil, Date.now() + t); }
  FX.cardsBusy = function () { return Date.now() < busyUntil; };
  FX.cardsHold = hold;
  // несколько эффектов подряд на одной карточке: следующий начинается, когда предыдущий уже гаснет
  FX.cards = function (el, list) {
    var at = 0, end = 0;
    list.forEach(function (x) {
      setTimeout(function () { var e = current(el); if (e.isConnected) FX.card(e, x[0], x[1]); }, ms(at));
      var dur = CARDS[x[0]] ? CARDS[x[0]].dur : 1000;
      end = Math.max(end, at + dur + 100);
      at += Math.max(900, dur - 350);
    });
    hold(ms(end));
    return at;
  };

  /* ==========================================================================
     Что изменилось на карточке. Снимок data-fx:
     хиты;макс;врем;состояния;концентрация;проверка;вдохн;провалы;успехи;статус;уровень;истощение;бросок(n.вид.к20.успех);удар(n.вид.подтип.типы.крит.мод)
     ========================================================================== */
  function parse(s) {
    var p = String(s || '').split(';'), n = function (v) { return v === '' || v == null ? null : +v; };
    var r = (p[12] || '').split('.');
    var h = (p[13] || '').split('.');
    return {hp: n(p[0]), max: n(p[1]), temp: +p[2] || 0, conds: p[3] ? p[3].split(',') : [], conc: p[4] || '', check: p[5] === '1',
            insp: p[6] === '1', df: +p[7] || 0, ds: +p[8] || 0, status: p[9] || '', level: n(p[10]), exh: +p[11] || 0,
            roll: r.length === 4 ? {n: +r[0], k: r[1], r: r[2] === '' ? null : +r[2], ok: r[3] === '1'} : null,
            // чем нанесён удар: вид (w оружие, m магия по типу, s заклинание, f умение, n природное, i предмет, e прочее), подтип, типы урона через +
            hit: h.length === 6 ? {n: +h[0], k: h[1], s: h[2], t: h[3] ? h[3].split('+') : [], c: h[4] === '1', m: h[5]} : null};
  }
  FX.parse = parse;
  var INCAP = /^(incapacitated|paralyzed|petrified|stunned|unconscious)$/;
  FX.diff = function (a, b) {
    var out = [], extra = [];
    var wasDead = a.status === 'dead' || a.df >= 3, isDead = b.status === 'dead' || b.df >= 3;
    if (isDead && !wasDead) return {cards: [['dead', {}]], owner: ['death']};
    if (wasDead && !isDead) return {cards: [['resurrect', {}]], owner: ['resurrect']};
    var roll = b.roll && (!a.roll || b.roll.n !== a.roll.n) ? b.roll : null;
    var deathRoll = roll && roll.k === 'death' && !isDead ? roll : null;      // погибший не бросает: ни «успеха», ни стабилизации
    // спасбросок от смерти: свой эффект у 20 и 1
    if (deathRoll) {
      if (deathRoll.r === 20) out.push(['death-crit', {}]);
      else if (deathRoll.r === 1) out.push(['death-crit-fail', {s: b.ds, f: b.df}]);
      else out.push([deathRoll.ok ? 'death-ok' : 'death-fail', {s: b.ds, f: b.df}]);
    } else if (b.hp === 0 && a.hp === 0 && !isDead) {      // вписали вручную или урон при 0 хитов
      if (b.ds > a.ds) out.push(['death-ok', {s: b.ds, f: b.df}]);
      if (b.df > a.df) out.push(['death-fail', {s: b.ds, f: b.df, two: b.df - a.df > 1}]);
    }
    var hit = b.hit && (!a.hit || b.hit.n !== a.hit.n) ? b.hit : null;      // свежий удар; старый при обновлении страницы не повторяем
    var hpKnown = a.hp !== null && b.hp !== null, lost = 0, tempLost = Math.max(0, a.temp - b.temp);
    if (hpKnown && b.hp < a.hp) {
      lost = a.hp - b.hp;
      var heavy = b.max ? (lost + tempLost >= Math.ceil(b.max / 3)) : lost >= 10;
      // лёгкая царапина: меньше 8% максимума, пока хитов больше половины, и меньше 4% — когда уже меньше половины
      var light = !heavy && b.max && lost / b.max < (b.hp / b.max > .5 ? .08 : .04);
      if (hit && FX.DMG) {         // критический удар и уязвимость — на степень сильнее, сопротивление — на степень слабее
        var lvl = Math.max(0, Math.min(2, (heavy ? 2 : light ? 0 : 1) + FX.DMG.shift(hit)));
        heavy = lvl === 2; light = lvl === 0;
      }
      if (b.hp === 0) { if (tempLost) out.push(['shield', {amount: tempLost, broke: true, silent: true, hit: hit}]); out.push(['down', {amount: lost, hit: hit}]); extra.push('down'); }
      else { out.push(['damage', {amount: lost, heavy: heavy, light: light, shield: tempLost > 0, broke: tempLost > 0 && b.temp === 0, hit: hit}]); if (heavy) extra.push('hurt'); }
    } else if (hpKnown && b.hp === a.hp && tempLost && b.temp < a.temp) {
      out.push(['shield', {amount: tempLost, broke: b.temp === 0, soft: !!(b.max && tempLost / b.max < .08), hit: hit}]);
    } else if (hpKnown && b.hp > a.hp) {
      if (a.hp === 0) { if (!(deathRoll && deathRoll.r === 20)) out.push(['revive', {amount: b.hp}]); extra.push('heal'); }
      else out.push(['heal', {amount: b.hp - a.hp}]);
    }
    if (hit && hit.m === 'i' && !lost && !tempLost) out.push(['blocked', {hit: hit}]);      // иммунитет: хиты те же, но удар был
    if (b.temp > a.temp) out.push(['temp', {amount: b.temp}]);
    if (b.hp === 0 && b.ds >= 3 && a.ds < 3 && !isDead) { out.push(['stable', {}]); extra.push('stable'); }
    // концентрация
    var added = b.conds.filter(function (c) { return a.conds.indexOf(c) < 0; }),
        gone = a.conds.filter(function (c) { return b.conds.indexOf(c) < 0 && !(c === 'unconscious' && hpKnown && b.hp > 0); });
    if (!a.conc && b.conc) out.push(['conc-start', {}]);
    if (roll && roll.k === 'conc' && roll.ok && b.conc) out.push(['conc-held', {}]);
    if (a.conc && !b.conc && (a.check || lost > 0 || (roll && roll.k === 'conc' && !roll.ok) || added.some(function (c) { return INCAP.test(c); })))
      out.push(['conc-lost', {}]);
    // повторный спасбросок против состояния
    if (roll && roll.k === 'save') out.push([roll.ok ? 'save-ok' : 'save-fail', {r: roll.r}]);
    // состояния: каждое новое — своей анимацией, по очереди
    added.forEach(function (c) {
      if (c === 'unconscious' && out.some(function (x) { return x[0] === 'down'; })) return;
      out.push(['cond', {id: c, name: COND[c]}]);
    });
    if (gone.length) out.push(['cond-off', {id: gone[0], ids: gone, name: gone.map(function (c) { return COND[c] || c; }).join(', ')}]);
    // истощение: появилось, стало опасным (5), снято — промежуточные степени без анимации
    if (b.exh >= 5 && a.exh < 5) { out.push(['exh-warn', {}]); extra.push('warn'); }
    else if (b.exh > 0 && a.exh === 0) out.push(['exh-on', {}]);
    if (a.exh > 0 && b.exh === 0) out.push(['exh-off', {}]);
    if (!a.insp && b.insp) out.push(['inspiration', {}]);
    if (a.insp && !b.insp) out.push(['insp-spend', {}]);
    if (a.level !== null && b.level !== null && b.level > a.level) out.push(['level', {level: b.level}]);
    return {cards: out, owner: extra};
  };

  var SNAP = {}, SNAP_KEY = 'fx:snap', FRESH = 10 * 60 * 1000;
  try { SNAP = JSON.parse(sessionStorage.getItem(SNAP_KEY) || '{}'); } catch (e) { SNAP = {}; }
  function visible(el) { return !!(el.offsetWidth || el.offsetHeight || el.getClientRects().length) && !el.closest('[hidden], dialog:not([open])'); }
  var sceneAt = {};
  /* ---------- хиты прокручиваются, как счётчик: цифры катятся от старого числа к новому (вниз — урон, вверх — лечение) ---------- */
  FX.odometer = function (el, a, b) {
    var n = el.querySelector('.hp-n');
    if (!n || reduced() || a === b) return;
    var A = String(a), B = String(b), L = Math.max(A.length, B.length), down = b < a, html = '';
    while (A.length < L) A = ' ' + A;
    while (B.length < L) B = ' ' + B;
    for (var i = 0; i < L; i++) {
      var x = A[i], y = B[i];
      if (x === y) { html += '<span class="odo-d">' + (y === ' ' ? '' : y) + '</span>'; continue; }
      var k = x === ' ' ? 0 : +x, to = y === ' ' ? 0 : +y, seq = [x === ' ' ? '' : x], guard = 0;
      while (k !== to && guard++ < 10) { k = down ? (k + 9) % 10 : (k + 1) % 10; seq.push(String(k)); }
      if (y === ' ') seq[seq.length - 1] = '';
      if (down) seq.reverse();
      // разряд, который исчезает (10 → 8) или появляется (9 → 10), плавно сужается или раздвигается — число не прыгает к центру в конце
      html += '<span class="odo-col"' + (y === ' ' ? ' data-g="out"' : x === ' ' ? ' data-g="in"' : '') + '><span class="odo-strip" style="--n:' + (seq.length - 1) + '">' +
        seq.map(function (d) { return '<span>' + (d || '&nbsp;') + '</span>'; }).join('') + '</span></span>';
    }
    clearTimeout(n._odo);
    n.innerHTML = html;
    n.classList.remove('odo-up', 'odo-down'); void n.offsetWidth;
    n.classList.add('odo', down ? 'odo-down' : 'odo-up');
    n.querySelectorAll('.odo-col[data-g]').forEach(function (c) {
      var w = c.getBoundingClientRect().width;
      if (!c.animate || !w) return;
      var fr = [{width: w + 'px'}, {width: '0px'}];
      c.animate(c.dataset.g === 'out' ? fr : fr.reverse(), {duration: ms(950), easing: 'cubic-bezier(.2, .85, .25, 1)', fill: 'forwards'});
    });
    n._odo = setTimeout(function () { n.textContent = String(b); n.classList.remove('odo', 'odo-up', 'odo-down'); }, ms(1500));
  };

  /* ---------- хиты: штриховка снятого — сколько унёс удар; держится, потом сжимается к новому краю (полоса, шкала, сердце, цепь) ---------- */
  FX.hpGhost = function (el, a, b) {
    var box = el.querySelector('.trk-hp'), max = b.max || a.max;
    if (!box || !max || box.closest('.hero-dlg')) return;      // в окне героя у хитов кольцо со своей отметкой урона
    var hi = Math.min(100, a.hp / max * 100), lo = Math.max(0, Math.min(100, b.hp / max * 100));
    if (!(hi > lo)) return;
    var life = ms(reduced() ? 3200 : 2600);
    var chain = box.querySelector(':scope > .hp-chain');
    if (chain) {           // звенья между новым и прежним уровнем — порванные
      var links = [].slice.call(chain.children, Math.ceil(lo / 10), Math.ceil(hi / 10));
      links.forEach(function (l) { l.classList.add('lost'); });
      setTimeout(function () { links.forEach(function (l) { l.classList.remove('lost'); }); }, life);
      return;
    }
    var host = box.querySelector(':scope > .hp-heart .hh-vessel') || box.querySelector(':scope > .hpbar.big');
    if (!host) return;
    var g = doc.createElement('i');
    g.setAttribute('aria-hidden', 'true');
    if (host.classList.contains('hh-vessel')) { g.className = 'hh-ghost'; g.style.setProperty('--lo', lo); g.style.setProperty('--hi', hi); }
    else { g.className = 'hp-ghost'; g.style.left = lo + '%'; g.style.width = (hi - lo) + '%'; }
    g.style.setProperty('--life', life + 'ms');
    host.appendChild(g);
    setTimeout(function () { g.remove(); }, life + 60);
  };

  /* «жизнь» героя, уже показанная сценами: погиб, стабилизирован или жив (localStorage — общее для вкладок и страниц) */
  var LIFE_KEY = 'fx:life';
  function lifeOf(p) { return p.status === 'dead' || p.df >= 3 ? 'dead' : p.hp === 0 && p.ds >= 3 ? 'stable' : 'alive'; }
  function lifeMap() { try { return JSON.parse(localStorage.getItem(LIFE_KEY) || '{}') || {}; } catch (e) { return {}; } }
  function lifeSet(name, v) {
    if (!name) return;
    var m = lifeMap();
    if (m[name] === v) return;
    m[name] = v;
    try { localStorage.setItem(LIFE_KEY, JSON.stringify(m)); } catch (e) { /* ничего */ }
  }

  // видно ли сейчас хоть одну карточку своего героя (под шапкой и над нижней панелью — не считается)
  function onScreen(name) {
    return Array.prototype.some.call(doc.querySelectorAll('[data-fx-mine]'), function (el) {
      if (el.dataset.fxName !== name || !visible(el)) return false;
      var r = (el.querySelector('[data-fx-anchor]') || el).getBoundingClientRect();
      return r.bottom > 70 && r.top < window.innerHeight - 60;
    });
  }

  var scanned = false;
  FX.scan = function (root) {
    var groups = {}, now = Date.now(), first = !scanned;
    scanned = true;
    (root || doc).querySelectorAll('[data-fx-key]').forEach(function (el) { (groups[el.dataset.fxKey] = groups[el.dataset.fxKey] || []).push(el); });
    Object.keys(groups).forEach(function (key) {
      var els = groups[key], s = els[0].dataset.fx, old = SNAP[key];
      SNAP[key] = {s: s, t: now};
      if (!old || now - old.t > FRESH) {        // видим впервые: при открытии страницы запомнить, жив ли; новая карточка посреди игры прежнее не сбивает
        if (first || lifeMap()[els[0].dataset.fxName] === undefined) lifeSet(els[0].dataset.fxName, lifeOf(parse(s)));
        return;
      }
      if (old.s === s) return;
      var po = parse(old.s), pn = parse(s), r = FX.diff(po, pn);
      var was = lifeMap()[els[0].dataset.fxName || ''];      // что из «жизни» героя уже показано сценой (ниже)
      if (lifeOf(po) !== lifeOf(pn)) lifeSet(els[0].dataset.fxName, lifeOf(pn));
      // плитки «Отряда» и ТВ прокручивает motion.js после живого обновления, окно героя — своё кольцо (hero-dlg.js); здесь — остальные карточки
      if (po.hp != null && pn.hp != null && po.hp !== pn.hp) els.filter(function (el) { return visible(el) && !el.matches('.member-tile, .tv-hero') && !el.closest('.hero-dlg'); }).forEach(function (el) { FX.odometer(el, po.hp, pn.hp); });
      if (po.hp != null && pn.hp != null && pn.hp < po.hp) els.filter(visible).forEach(function (el) { FX.hpGhost(el, po, pn); });
      if (!r.cards.length) return;
      var shown = els.filter(visible), mine = els[0].hasAttribute('data-fx-mine'), name = els[0].dataset.fxName || '';
      // у владельца стабилизация идёт сценой на весь экран — на карточке её не повторяем
      var cards = mine ? r.cards.filter(function (c) { return c[0] !== 'stable'; }) : r.cards;
      if (cards.length) shown.forEach(function (el) { FX.cards(el, cards); });
      // свой герой не на экране (нет на странице, свёрнут или пролистан) — то же самое скажет мини-карточка сверху
      if (cards.length && mine && !onScreen(name)) {
        var av = els[0].querySelector('.mini-avatar, .charcard-avatar, .portrait');
        av = av ? av.outerHTML.replace(/class="[^"]*"/, 'class="mini-avatar"') : '';
        cards.filter(function (c) {                    // у каждого эффекта — своя; один герой двумя карточками (герой и строка боя) — не дважды
          var tag = 'float:' + name + ':' + c[0] + ':' + ((c[1] && c[1].id) || '');
          if (now - (sceneAt[tag] || 0) < 4000) return false;
          if (calm() && (c[0] === 'dead' || c[0] === 'resurrect')) return false;          // об этом скажет сообщение вместо сцены
          sceneAt[tag] = now; return true;
        }).slice(0, 4).forEach(function (c, i) {
          setTimeout(function () { FX.float(c[0], Object.assign({}, c[1], shown.length ? {silent: true} : {}), av, name); }, i * 600);
        });
      }
      if (mine && !calm()) r.owner.forEach(function (k) {          // в тихую сессию края экрана не вспыхивают: то же сказано на карточке
        if (k === 'hurt') FX.edge('hurt', '', FX.DMG ? FX.DMG.edgeColor((cards.filter(function (c) { return c[1] && c[1].hit; })[0] || [0, {}])[1].hit) : '');
        else if (k === 'down') FX.edge('down', 'Без сознания');
        else if (k === 'heal') FX.edge('heal');
        else if (k === 'warn') FX.edge('warn', 'Следующая степень истощения смертельна');
      });
      // один герой бывает на странице несколькими карточками с разными ключами (плитка, строка боя), на разных страницах и вкладках —
      // сцена одна: повтор отсекается по уже показанному состоянию, а не по времени (погиб → «Отменить» → снова погиб — видны обе гибели)
      ['death', 'resurrect', 'stable'].forEach(function (k) {
        if (r.owner.indexOf(k) < 0 || !(mine || ((shown.length || FX.bigScreen) && k !== 'stable'))) return;
        if (k === 'death' ? was === 'dead' : k === 'resurrect' ? was && was !== 'dead' : was === 'stable') return;
        FX.scene(k, {name: name, sub: k === 'death' ? els[0].dataset.fxDay || '' : ''});
      });
    });
    try { sessionStorage.setItem(SNAP_KEY, JSON.stringify(SNAP)); } catch (e) { /* ничего */ }
    if (FX.finals) FX.finals(root);        // добивание врагов: финальная анимация строки боя (static/fx-final.js)
  };

  /* ---------- новые записи (журнал отряда): мягкое появление у всех, кто смотрит ---------- */
  var ARR_KEY = 'fx:arrive:' + location.pathname;
  FX.arrivals = function (root) {
    var known = null;
    try { known = JSON.parse(sessionStorage.getItem(ARR_KEY) || 'null'); } catch (e) { known = null; }
    var els = (root || doc).querySelectorAll('[data-arrive]'), keys = [], came = 0;
    els.forEach(function (el) {
      keys.push(el.dataset.arrive);
      var at = el.dataset.arriveAt ? new Date(el.dataset.arriveAt.replace(' ', 'T')).getTime() : 0;
      var fresh = !at || isNaN(at) || Date.now() - at < 30 * 60 * 1000;     // старое, просто ранее скрытое фильтром, — не «новое»
      if (known && fresh && known.indexOf(el.dataset.arrive) < 0 && !reduced()) {
        el.classList.add('fx-arrive'); came++;
        setTimeout(function () { el.classList.remove('fx-arrive'); }, 2600);
      }
    });
    if (came) sound('jt-new');
    if (known) keys = keys.concat(known.filter(function (k) { return keys.indexOf(k) < 0; }).slice(-300));
    try { sessionStorage.setItem(ARR_KEY, JSON.stringify(keys)); } catch (e) { /* ничего */ }
  };

  FX.forget = function () { SNAP = {}; try { sessionStorage.removeItem(SNAP_KEY); } catch (e) { /* ничего */ } };
  function seenOnce(k) {
    try { if (localStorage.getItem('seen:' + k)) return true; localStorage.setItem('seen:' + k, '1'); } catch (e) { /* ничего */ }
    return false;
  }
  FX.seenOnce = seenOnce;
})();
