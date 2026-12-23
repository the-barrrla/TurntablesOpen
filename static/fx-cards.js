/* Эффекты у карточки героя и у края экрана — новая версия. Подключается сразу после fx.js и fx-damage.js.
   Рисунки встают в общий список FX.CARDS, запускает их по-прежнему FX.card / FX.scan (static/fx.js):
     temp, shield          — соты щита загораются от середины; щит принимает удар (broke — соты осыпаются)
     down, revive          — линия пульса: два удара и ровная линия; ровная линия снова бьётся
     dead, resurrect       — карточка теряет цвет, по ней идёт трещина; трещина заливается золотом, цвет возвращается
     death-ok/-fail/-crit/-crit-fail, stable — та же линия пульса, кружки спасбросков — в углу, новый загорается
     save-ok, save-fail, nat20, nat1
     состояния, концентрация, вдохновение, истощение, «иммунитет» — рисунок из fx.js, поверх — сургучная печать своего цвета
       со значком; эффект снят — печать раскалывается. Крит и сопротивление — печать «крит» или «½» на ударе
   FX.edge(вид, текст, цвет)    — кромка экрана у владельца героя
   FX.island(…), FX.float(…)    — мини-карточка «с моим героем что-то случилось» в общей стопке уведомлений сверху,
                                  если карточки героя сейчас не видно на экране
   FX.journal()                 — журнал отряда: запись, у которой сменился статус, показывает это один раз
   Оформление — static/fx-cards.css. */
(function () {
  'use strict';
  var FX = window.FX;
  if (!FX || !FX.CARDS || !FX.h) return;
  var H = FX.h, C = FX.CARDS, esc = H.esc, rnd = H.rnd, px = H.px, times = H.times, doc = document;

  /* ---------- рисунки ---------- */
  function hexes(cls) {
    var r = 15, w = Math.sqrt(3) * r, out = '';
    var vh = FX.bigScreen ? 300 : 90, rows = Math.ceil(vh / (r * 1.5)) + 1;       // плитка на телевизоре высокая: рядов больше, соты той же величины
    for (var row = -1; row < rows; row++) for (var col = -1; col < 14; col++) {
      var x = col * w + (row % 2 ? w / 2 : 0), y = row * r * 1.5, pts = [];
      for (var k = 0; k < 6; k++) { var a = Math.PI / 180 * (60 * k - 30); pts.push((x + r * Math.cos(a)).toFixed(1) + ',' + (y + r * Math.sin(a)).toFixed(1)); }
      out += '<polygon points="' + pts.join(' ') + '" style="--d:' + (Math.hypot(x - 160, y - vh / 2) / 330).toFixed(2) + 's;--fx:' + px(rnd(-12, 12)) + ';--fr:' + rnd(-50, 50).toFixed(0) + 'deg"/>';
    }
    return '<svg class="nxf-hex ' + cls + '" viewBox="0 0 320 ' + vh + '" preserveAspectRatio="xMidYMid slice">' + out + '</svg>';
  }
  function ecg(cls, path) {
    return '<svg class="nxf-ecg ' + cls + '" viewBox="0 0 300 44" preserveAspectRatio="none"><path class="g" pathLength="1" d="' + path + '"/><path pathLength="1" d="' + path + '"/></svg>';
  }
  var BEAT = 'l4-4 4 4h6l5-17 6 31 5-14';
  function icon(id) { return (window.ic && window.ic(id)) || '<b>!</b>'; }
  var CRACK = ['M150 -2l9 17-13 11 17 15-11 15 15 13-7 24', 'M146 26l-33 7-15 19-30 4', 'M163 41l29-7 23 12 27-5 24 10', 'M152 56l-24 13-8 22'];
  function crack(cls) {
    var g = function (dx) { return CRACK.map(function (p, i) { return '<path pathLength="1" style="--d:' + [0, .34, .42, .5][i] + 's" transform="translate(' + dx + ' 0)" d="' + p + '"/>'; }).join(''); };
    return '<svg class="nxf-crack ' + (cls || '') + '" viewBox="0 0 320 90" preserveAspectRatio="none"><g class="sh">' + g(0) + '</g><g class="hl">' + g(1.2) + '</g><g class="core">' + g(0) + '</g></svg>';
  }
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
  function stamp(color, inner, cls) {
    return lay(color, '<span class="nxf-seal' + (cls ? ' ' + cls : '') + '">' + inner + '</span><i class="nxf-ring' + (/\bside\b/.test(cls || '') ? ' side' : '') + '"></i>');
  }
  function split(color, inner) { return lay(color, '<span class="nxf-seal half a">' + inner + '</span><span class="nxf-seal half b">' + inner + '</span>'); }
  // слой новых рисунков внутри эффекта: у него свой цвет печати (--ic) и свой размер — по нему печать и кружки ужимаются в низкой строке
  function lay(color, html) { return '<span class="nxf"' + (color ? ' style="--ic:' + color + '"' : '') + '>' + html + '</span>'; }

  /* ---------- карточка целиком перерисована ---------- */
  C.temp = {dur: 2000, build: function (d) {
    return {html: lay('', hexes('gain') + H.label('Временные хиты' + (d.amount ? ': ' + d.amount : ''), 'var(--blue)', 2)), sound: 'shield'};
  }};
  C.shield = {dur: 1900, build: function (d) {
    return {html: lay('', hexes(d.broke ? 'hit broke' : 'hit') + '<i class="nxf-impact"></i><span class="nxf-num">' + H.num('−' + (d.amount || ''), 'var(--blue)', d.soft ? 'small' : '') + '</span>' +
      H.label(d.broke ? 'Временные хиты кончились' : 'Удар принял щит', 'var(--blue)', 1.9)), host: d.soft ? 'fx-nudge' : 'fx-shake', sound: d.soft ? 'shield-soft' : 'shield'};
  }};
  // пульс под звук falling.mp3: удары сердца на 0,51, 1,01 и 1,55 с (последний — самый сильный), дальше ровная линия.
  // Линия чертится равномерно 2,9 с по ширине 300: зубец удара в момент t стоит на 103·t (fx-cards.css, .nxf-ecg.fall)
  var WEAK = BEAT.replace('-17 6 31 5-14', '-10 6 18 5-8');
  C.down = {dur: 3700, build: function (d) {
    return {html: lay('', '<span class="nxf-cold long"></span>' + ecg('fall', 'M0 22h33' + WEAK + 'h21' + WEAK + 'h26' + BEAT + 'h130') +
      (d.amount ? H.num('−' + d.amount, 'var(--red)', 'big') : '') + H.label('Без сознания', 'var(--red)', 3.7)), host: 'fx-shake', sound: 'down'};
  }};
  C.revive = {dur: 2300, build: function (d) {
    return {html: lay('', '<span class="nxf-warm"></span>' + ecg('rise', 'M0 22h96' + BEAT + 'h26' + BEAT + 'h26' + BEAT + 'h60') +
      (d.amount ? H.num('+' + d.amount, 'var(--green)') : '') + H.label('Снова в строю!', 'var(--accent2)', 2.3)), host: 'fx-lift', sound: 'rise'};
  }};
  C.dead = {dur: 2900, build: function () {
    return {html: lay('', '<span class="nxf-grey"></span>' + crack() + H.label('Погиб', 'var(--muted)', 2.9)), host: 'fx-nudge', sound: 'down'};
  }};
  C.resurrect = {dur: 3000, build: function () {
    return {html: lay('', '<span class="nxf-grey back"></span>' + crack('gold') + '<span class="nxf-warm late"></span>' +
      times(10, function () { return '<i class="nxf-mote" style="left:' + rnd(8, 92).toFixed(1) + '%;top:' + rnd(30, 90).toFixed(1) + '%;--d:' + rnd(1.1, 1.9).toFixed(2) + 's;--dx:' + px(rnd(-10, 10)) + '"></i>'; }) +
      H.label('Воскрешён!', 'var(--accent2)', 3)), host: 'fx-lift', sound: 'resurrect'};
  }};
  C['death-ok'] = {dur: 2300, build: function (d) {
    var s = d.s || 1;
    return {html: lay('', '<span class="nxf-cold soft"></span>' + ecg('save', 'M0 22h120' + SOFT + 'h150') + pips(s, d.f || 0, [s - 1]) +
      H.label('Спасбросок от смерти: успех', 'var(--green)', 2.3)), sound: 'death-ok'};
  }};
  C['death-fail'] = {dur: 2300, build: function (d) {
    var f = d.f || 1;
    return {html: lay('', '<span class="nxf-cold"></span>' + ecg('jolt', 'M0 22h120' + JOLT + 'h165') + pips(d.s || 0, f, [], d.two ? [f - 2, f - 1] : [f - 1]) +
      H.label('Спасбросок от смерти: ' + (d.two ? 'два провала' : 'провал'), 'var(--red)', 2.3)), host: 'fx-shake', sound: 'death-fail'};
  }};
  C['death-crit-fail'] = {dur: 2600, build: function (d) {
    var f = Math.max(2, d.f || 2);
    return {html: lay('', '<span class="nxf-cold"></span>' + ecg('jolt two', 'M0 22h80' + JOLT + 'h60' + JOLT + 'h115') + pips(d.s || 0, f, [], [f - 2, f - 1]) +
      H.label('Натуральная 1: два провала', 'var(--red)', 2.6)), host: 'fx-shake', sound: 'death-crit-fail'};
  }};
  // под звук second-wind.mp3: главная нота на 0,55 с — там первый зубец (линия идёт 125 единиц в секунду, fx-cards.css), дальше ровный пульс до края
  C['death-crit'] = {dur: 3500, build: function () {
    return {html: lay('', '<span class="nxf-warm"></span>' + ecg('rise gold', 'M0 22h50' + BEAT + 'h20' + BEAT + 'h20' + BEAT + 'h20' + BEAT + 'h70') +
      H.label('Натуральная 20: встаёт с 1 хитом', 'var(--accent2)', 3.5)), host: 'fx-lift', sound: 'death-crit'};
  }};
  C.stable = {dur: 2800, build: function () {
    return {html: lay('', ecg('calm', 'M0 22h46' + SOFT + 'h64' + SOFT + 'h64' + SOFT + 'h36') + H.label('Стабилен: 1 хит через 1к4 ч', 'var(--blue)', 2.8)) + stamp('var(--blue)', icon('u-heart')), sound: 'conc-held'};
  }};
  C['save-ok'] = {dur: 2200, build: function (d) {
    return {html: stamp('var(--green)', mark('ok')) + H.label(d.r === 20 ? 'Спасбросок: натуральная 20!' : 'Спасбросок выдержан', 'var(--green)', 2.2), sound: 'save-ok'};
  }};
  C['save-fail'] = {dur: 2200, build: function (d) {
    return {html: lay('var(--red)', '<span class="nxf-seal hit">' + mark('no') + '</span>') + split('var(--red)', mark('no')) +
      H.label(d.r === 1 ? 'Спасбросок: натуральная 1' : 'Спасбросок провален', 'var(--red)', 2.2), host: 'fx-nudge', sound: 'save-fail'};
  }};
  // натуральные 20 и 1: кость по центру; грань сплошная — текст карточки под ней не просвечивает, под костью затемнение
  function die(n, cls, broken) { return '<span class="nxf-scrim' + (cls === 'crit' ? ' long' : '') + '"></span><span class="fxc-d20 nxf-d20 ' + cls + '">' + H.ICON.d20(n, broken) + '</span>'; }
  // под звук fortune.mp3: кость встаёт на 0,48 с — на главной ноте, искры летят на 0,5 с; на 1,5 с звенит колокольчик — ещё горсть искр
  C.nat20 = {dur: 2700, build: function () {
    return {html: lay('', '<span class="fxc-rays nxf-d20rays"></span>' + die(20, 'crit') + H.center(H.burst('fx-p fxc-glint nxf-glint', 12, 90, '--d:.5s;') + H.burst('fx-p fxc-glint nxf-glint', 6, 55, '--d:1.5s;')) +
      H.label('Натуральная 20!', 'var(--accent2)', 2.7)), host: 'fx-lift', sound: 'crit'};
  }};
  C.nat1 = {dur: 2400, build: function () {
    return {html: lay('', die(1, 'fumble', true) + times(3, function (i) { return '<i class="fxc-dust" style="left:' + (30 + i * 15) + '%;--dx:' + px((i - 1) * 25) + ';--d:.5s"></i>'; }) +
      H.label('Натуральная 1', 'var(--muted)', 2.4)), host: 'fx-nudge', sound: 'fumble'};
  }};

  /* ---------- рисунок из fx.js остаётся, поверх — печать ---------- */
  function over(name, dur, seal) {
    var was = C[name]; if (!was) return;
    C[name] = {dur: Math.max(dur, was.dur), build: function (d) { var b = was.build(d), s = seal(d); if (s) b.html += s; return b; }};
  }
  function condColor(id) { return 'var(--cond-' + id + ', var(--accent))'; }
  over('cond', 2400, function (d) { return d.id === 'unconscious' ? '' : stamp(condColor(d.id), icon('c-' + d.id)); });      // «без сознания» — линия пульса, печать лишняя
  over('cond-off', 2000, function (d) { return d.id ? split(condColor(d.id), icon('c-' + d.id)) : ''; });
  over('exh-on', 2400, function () { return stamp('#b0835a', icon('u-exhaustion')); });
  over('exh-off', 2000, function () { return split('#b0835a', icon('u-exhaustion')); });
  over('conc-start', 2400, function () { return stamp('var(--secret)', icon('u-concentration')); });
  over('conc-held', 2400, function () { return stamp('var(--secret)', icon('u-concentration'), 'hold'); });
  over('conc-lost', 2000, function () { return split('var(--secret)', icon('u-concentration')); });
  over('inspiration', 2400, function () { return stamp('var(--fx-insp)', icon('u-magic')); });
  over('insp-spend', 2000, function () { return split('var(--fx-insp)', icon('u-magic')); });
  over('blocked', 2400, function () { return stamp('#c9d2e0', icon('u-shield'), 'hold side') + lay('#c9d2e0', '<i class="nxf-ring two side"></i>'); });
  // крит и сопротивление: справа вверху у урона стоит число, поэтому печать — слева, над портретом
  over('damage', 1700, function (d) {
    var h = d.hit; if (!h) return '';
    return h.c ? stamp('#e9b949', '<b class="nxf-word">крит</b>', 'gold side') : h.m === 'r' ? stamp('#d9803a', '<b class="nxf-word big">½</b>', 'side') : '';
  });

  /* ---------- кромка экрана у владельца героя ----------
     hurt — удар (края размываются и наливаются цветом урона, два толчка), down — темнеет в глазах,
     heal — края тепло светятся зелёным, по ним мерцают искры; warn — янтарное предупреждение с надписью */
  function edgeSpot() {             // случайная точка у края экрана
    var s = Math.floor(rnd(0, 4)), a = rnd(3, 97).toFixed(1), b = rnd(1.5, 6).toFixed(1);
    return s === 0 ? 'left:' + a + '%;top:' + b + '%' : s === 1 ? 'left:' + a + '%;top:' + (100 - b) + '%' : s === 2 ? 'left:' + b + '%;top:' + a + '%' : 'left:' + (100 - b) + '%;top:' + a + '%';
  }
  var lastEdge = 0;
  FX.edge = function (kind, text, color) {
    if (Date.now() - lastEdge < 1200) return null;
    lastEdge = Date.now();
    doc.querySelectorAll('.nxg').forEach(function (x) { x.remove(); });
    var el = doc.createElement('div'), life = {hurt: 1500, down: 4600, heal: 2700, warn: 4200}[kind] || 2000;
    el.className = 'nxg nxg-' + kind; el.setAttribute('aria-hidden', 'true');
    if (color) el.style.setProperty('--nxg', color);
    el.innerHTML = '<i class="nxg-blur"></i><i class="nxg-tint"></i>' +
      (kind === 'heal' ? times(22, function () {
        return '<i class="nxg-mote" style="' + edgeSpot() + ';--s:' + px(rnd(3, 6)) + ';--d:' + rnd(.15, 1.4).toFixed(2) + 's;--dx:' + px(rnd(-10, 10)) + ';--dy:' + px(rnd(-10, 10)) + '"></i>';
      }) : '') + (text ? '<b>' + esc(text) + '</b>' : '');
    doc.body.appendChild(el);
    if (FX.speed !== 1) el.getAnimations({subtree: true}).forEach(function (a) { a.playbackRate = FX.speed; });
    setTimeout(function () { el.remove(); }, H.reduced() ? 1900 : H.ms(life));
    return el;
  };

  /* ---------- «остров»: мини-карточка события с героем ----------
     FX.island({name, avatar, kind, text, num, off}) — kind: damage | heal (число) или одно из ISL ниже (печать своего цвета со значком);
     FX.island({name, cond: 'poisoned', off})        — состояние: цвет и значок из трекера; off — состояние прошло */
  var ISL = {
    temp: ['var(--blue)', 'u-shield', 'Временные хиты', 'Временные хиты кончились', 'shield', 'shield-soft'],
    down: ['var(--red)', 'u-ko', 'Без сознания', '', 'down'],
    stable: ['var(--blue)', 'u-heart', 'Стабилизирован', '', 'stable-set'],
    revive: ['var(--accent2)', 'u-heart', 'Снова в строю', '', 'rise'],
    dead: ['var(--muted)', 'u-skull', 'Погиб', '', 'down'],
    resurrect: ['var(--accent2)', 'u-celebrate', 'Воскрешён', '', 'rise'],
    level: ['var(--fx-level)', 'u-levelup', 'Новый уровень', '', 'level'],
    crit: ['var(--accent2)', 'u-levelup', 'Критическое попадание!', '', 'crit'],
    exh: ['#b0835a', 'u-exhaustion', 'Истощение', 'Истощение снято', 'exh', 'exh-off'],
    conc: ['var(--secret)', 'u-concentration', 'Концентрация', 'Концентрация сорвана', 'conc-start', 'conc'],
    insp: ['var(--fx-insp)', 'u-magic', 'Вдохновение', 'Вдохновение использовано', 'insp', 'insp-spend']
  };
  FX.island = function (d) {
    d = d || {};
    var stack = doc.querySelector('.toasts');
    if (!stack) { stack = doc.createElement('div'); stack.className = 'toasts'; stack.setAttribute('aria-live', 'polite'); doc.body.appendChild(stack); }
    var el = doc.createElement('div'), name = d.name || 'Герой', cond = d.cond, kind = cond ? 'cond' : d.kind || 'note', k = ISL[kind];
    var color = cond ? 'var(--cond-' + cond + ', var(--accent))' : k ? k[0] : '', ico = cond ? 'c-' + cond : k ? k[1] : '';
    var text = d.text || (cond ? ((FX.COND || {})[cond] || 'Состояние') + (d.off ? ' — прошло' : '') : k ? (d.off ? k[3] || k[2] : k[2]) + (d.what ? ': ' + d.what : '') : '');
    var snd = d.sound || (kind === 'damage' ? 'hit' : kind === 'heal' ? 'heal' : cond ? (d.off ? 'clear' : 'cond') : k ? (d.off && k[5] ? k[5] : k[4]) : 'ping');
    el.className = 'nxi ' + (cond || k ? 'cond' : kind) + (d.off ? ' off' : '') + (/^var\(--fx-/.test(color) ? ' own' : '');
    el.setAttribute('role', 'status');
    if (color) el.style.setProperty('--ic', color);
    el.innerHTML = '<span class="nxi-av">' + (d.avatar || '<span class="mini-avatar">' + esc(name.charAt(0)) + '</span>') + '</span>' +
      '<span class="nxi-body"><b>' + esc(name) + '</b><span>' + esc(text) + '</span></span>' +
      (d.num ? '<b class="nxi-num">' + esc(d.num) + '</b>' : ico ? '<span class="nxi-seal">' + icon(ico) + '</span>' : '<i class="nxi-dot"></i>');
    stack.appendChild(el);
    if (!d.silent) H.sound(snd, true);
    setTimeout(function () { el.classList.add('out'); setTimeout(function () { el.remove(); }, 340); }, H.ms(3400));
    return el;
  };
  FX.island.KINDS = ISL;
  // событие карточки → мини-карточка: у каждого эффекта и у его окончания — своя
  var TYPE = {slash: 'рубящий', pierce: 'колющий', bludg: 'дробящий', fire: 'огонь', cold: 'холод', lightning: 'электричество', thunder: 'звук', acid: 'кислота', poison: 'яд',
    necrotic: 'некротический', radiant: 'излучение', force: 'силовое поле', psychic: 'психический'};
  var TOI = {
    damage: function (d) {
      var h = d.hit, t = ((h && h.t) || []).map(function (x) { return TYPE[x]; }).filter(Boolean).join(', ');
      return {kind: 'damage', num: '−' + d.amount, text: (h && h.c ? 'Критический удар' : 'Урон') + (t ? ': ' + t : '') + (h && h.m === 'r' ? ' (сопротивление)' : h && h.m === 'v' ? ' (уязвимость)' : ''), sound: h && h.c ? 'dmg-crit' : d.heavy ? 'heavy' : d.light ? 'light-hit' : 'hit'};
    },
    heal: function (d) { return {kind: 'heal', num: '+' + d.amount, text: 'Лечение'}; },
    shield: function (d) { return d.broke ? {kind: 'temp', off: true} : {kind: 'temp', text: 'Удар принял щит: −' + d.amount, sound: d.soft ? 'shield-soft' : 'shield'}; },
    temp: function (d) { return {kind: 'temp', what: d.amount}; },
    blocked: function () { return {kind: 'temp', text: 'Иммунитет: урона нет', sound: 'dmg-block'}; },
    down: function () { return {kind: 'down'}; }, stable: function () { return {kind: 'stable'}; }, revive: function () { return {kind: 'revive'}; },
    dead: function () { return {kind: 'dead'}; }, resurrect: function () { return {kind: 'resurrect'}; },
    'death-ok': function (d) { return {kind: 'stable', text: 'Спасбросок от смерти: успех, ' + (d.s || 1) + ' из 3', sound: 'death-ok'}; },
    'death-fail': function (d) { return {kind: 'down', text: 'Спасбросок от смерти: провал, ' + (d.f || 1) + ' из 3', sound: 'death-fail'}; },
    'death-crit': function () { return {kind: 'revive', text: 'Натуральная 20: встаёт с 1 хитом', sound: 'death-crit'}; },
    'death-crit-fail': function (d) { return {kind: 'down', text: 'Натуральная 1: провалов ' + Math.max(2, d.f || 2) + ' из 3', sound: 'death-crit-fail'}; },
    'save-ok': function () { return {kind: 'stable', text: 'Спасбросок выдержан', sound: 'save-ok'}; },
    'save-fail': function () { return {kind: 'down', text: 'Спасбросок провален', sound: 'save-fail'}; },
    level: function (d) { return {kind: 'level', what: d.level}; },
    'conc-start': function () { return {kind: 'conc'}; }, 'conc-lost': function () { return {kind: 'conc', off: true}; },
    'conc-held': function () { return {kind: 'conc', text: 'Концентрация удержана', sound: 'conc-held'}; },
    inspiration: function () { return {kind: 'insp'}; }, 'insp-spend': function () { return {kind: 'insp', off: true}; },
    'exh-on': function () { return {kind: 'exh'}; }, 'exh-off': function () { return {kind: 'exh', off: true}; },
    'exh-warn': function () { return {kind: 'exh', text: 'Истощение 5: ещё степень — смерть', sound: 'exh-warn'}; },
    cond: function (d) { return {cond: d.id}; },
    'cond-off': function (d) { return {cond: d.id, off: true, text: 'Прошло: ' + String(d.name || 'состояние').toLowerCase()}; },
    nat20: function () { return {kind: 'crit', text: 'Критическое попадание!', sound: 'crit'}; }, nat1: function () { return {kind: 'exh', text: 'Натуральная единица — промах', sound: 'fumble'}; }
  };
  FX.float = function (name, data, avatarHTML, title) {
    var f = TOI[name]; if (!f) return null;
    return FX.island(Object.assign({name: title, avatar: avatarHTML, silent: !!(data && data.silent)}, f(data || {})));
  };

  /* ---------- журнал отряда: смена статуса записи на самой карточке ----------
     Штамп опускается на карточку с оттиском, название зачёркивается чернилами слева направо, ярлык статуса переворачивается.
     Провалено — красный штамп, карточка вздрагивает; отложено — карточка отодвигается и тускнеет, серый штамп проступает без удара;
     снова открыто — штамп отрывается, зачёркивание стирается. Страница перезагружается уже с новым статусом, поэтому FX.journal()
     сравнивает статусы с прошлым снимком и проигрывает смену один раз — и у того, кто её сделал, и у остальных. */
  var JST = {open: 'Открыто', done: 'Выполнено', failed: 'Провалено', dropped: 'Отложено'};
  // звуки журнала — тихие и короткие, под движение карточки: штамп касается записи на 0,35 с (jts-stamp в fx-cards.css)
  FX.TUNES['jt-stamp'] = function (a) { FX.tone(a, 150, .35, .16, 'sine', .5, 48); FX.noise(a, .34, .07, .45, 650); FX.noise(a, .36, .14, .18, 2400); FX.tone(a, 1240, .41, .1, 'sine', .03, 900); };
  FX.TUNES['jt-drop'] = function (a) {            // отложено: карточка отъезжает в сторону, две ноты вниз
    FX.nz(a, 0, .55, .05, 2400, 700, 'bandpass', .8); FX.tone(a, 392, .38, .3, 'sine', .05); FX.tone(a, 294, .58, .55, 'sine', .045);
  };
  FX.TUNES['jt-open'] = function (a) {            // снова открыто: штамп отрывается, две ноты вверх
    FX.nz(a, 0, .22, .06, 1500, 4200, 'bandpass', 1.2); FX.tone(a, 440, .2, .22, 'sine', .05); FX.tone(a, 587, .36, .5, 'sine', .05);
  };
  FX.TUNES['jt-new'] = function (a) {             // новая запись: два росчерка пера и тихая нота
    FX.nz(a, 0, .09, .07, 3600, 5200, 'bandpass', 2); FX.nz(a, .12, .16, .07, 4200, 6400, 'bandpass', 2); FX.tone(a, 659, .3, .5, 'sine', .045); FX.tone(a, 988, .36, .45, 'sine', .02);
  };
  function jtLook(card, st) {                            // запись в этом статусе, без движения
    Object.keys(JST).forEach(function (k) { card.classList.toggle('status-' + k, k === st); card.classList.remove('jts-' + k); });
    card.classList.remove('jts-go');
    card.querySelectorAll('.jt-stamp').forEach(function (x) { x.remove(); });
    var head = card.querySelector('.jt-head'), chip = card.querySelector('.jt-status');
    if (st !== 'open' && head) head.insertAdjacentHTML('beforeend', '<span class="jt-stamp jts-' + st + '" aria-hidden="true">' + JST[st] + '</span>');
    if (chip) { chip.className = 'jt-status st-' + st; chip.textContent = JST[st]; }
  }
  FX.journalStatus = function (card, from, to, wait) {
    var head = card.querySelector('.jt-head'), chip = card.querySelector('.jt-status'), life = 2200;
    if (!head || !JST[to] || !JST[from]) return 0;
    if (H.reduced()) { jtLook(card, to); return 1200; }
    jtLook(card, from);
    var started = Date.now();
    (function go() {
      if (!card.isConnected) return;
      // «Выполнено» сначала показывает сцена на весь экран — печать на карточке ложится, когда она закончится
      if (Date.now() - started < (wait || 0) || (wait && FX.busy && FX.busy() && Date.now() - started < 12000)) { if (FX.cardsHold) FX.cardsHold(600); setTimeout(go, 150); return; }
      if (FX.cardsHold) FX.cardsHold(H.ms(life + 700));  // пока играет, страница не перерисовывается
      jtLook(card, to);
      if (from !== 'open') {                             // прежний штамп отрывается и улетает
        head.insertAdjacentHTML('beforeend', '<span class="jt-stamp jts-' + from + ' jts-lift" aria-hidden="true">' + JST[from] + '</span>');
        var old = head.lastChild; setTimeout(function () { old.remove(); }, H.ms(700));
      }
      void card.offsetWidth;
      card.classList.add('jts-go', 'jts-' + to);
      if (chip) {                                        // ярлык переворачивается: до половины оборота на нём прежний статус
        chip.className = 'jt-status st-' + from + ' jts-flip'; chip.textContent = JST[from];
        setTimeout(function () { chip.className = 'jt-status st-' + to + ' jts-flip'; chip.textContent = JST[to]; }, H.ms(to === 'open' ? 180 : 420));
      }
      H.sound(to === 'done' || to === 'failed' ? 'jt-stamp' : to === 'dropped' ? 'jt-drop' : 'jt-open', true);
      setTimeout(function () { card.classList.remove('jts-go', 'jts-' + to); if (chip) chip.classList.remove('jts-flip'); }, H.ms(life));
      if (card.hasAttribute('data-jt-gone')) setTimeout(function () { jtFold(card); }, H.ms(life + 100));
    })();
    return life;
  };
  function jtFold(card) {
    card.style.height = card.offsetHeight + 'px'; card.classList.add('jts-fold'); void card.offsetWidth;
    ['height', 'opacity', 'margin', 'paddingTop', 'paddingBottom'].forEach(function (k) { card.style[k] = '0'; });
    setTimeout(function () { card.remove(); }, 480);
  }
  FX.journal = function (root) {
    var cards = (root || doc).querySelectorAll('.jt[data-jt]'), key = 'fx:jt:' + location.pathname, was = {}, n = 0;
    if (!cards.length) return;
    try { was = JSON.parse(sessionStorage.getItem(key) || '{}') || {}; } catch (e) { was = {}; }
    cards.forEach(function (card) {
      var to = card.dataset.jt, from = was[card.id], gone = card.hasAttribute('data-jt-gone');
      was[card.id] = to;
      if (!from || from === to || n++ >= 3) return;
      if (gone) card.classList.add('jts-leave');
      var life = FX.journalStatus(card, from, to, to === 'done' ? 900 : 0);
      if (gone && H.reduced()) setTimeout(function () { card.remove(); }, life);
    });
    try { sessionStorage.setItem(key, JSON.stringify(was)); } catch (e) { /* без снимка — без анимации */ }
  };
})();
