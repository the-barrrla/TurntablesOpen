/* Лаборатория, «Что нового»: аукцион на телевизоре (25.12.2026). Играет настоящую сцену сайта — static/auction-tv.js — на вымышленных торгах:
   те же данные, что сайт отдаёт телевизору (turntables/auction.py, tv). */
(function () {
  'use strict';
  var host = document.querySelector('#wn-auction'); if (!host || !window.AuctionTV) return;
  if (!window.ic) window.ic = function (n) { return '<svg class="ic" aria-hidden="true" focusable="false"><use href="../static/icons.svg#' + n + '"></use></svg>'; };
  var FOES = [{key: 'f1', n: 'Леди Морвен', look: 'lady', mask: 2, src: ''}, {key: 'f2', n: 'Гость в капюшоне', look: 'hood', mask: 5, src: ''}, {key: 'f3', n: 'Скупщик', look: 'hat', mask: 4, src: ''}];
  var HEROES = [{key: 'h1', n: 'Торин', mask: 1, src: ''}, {key: 'h2', n: 'Элара', mask: 3, src: ''}];
  var LOTS = [['Кольцо герцога', 'u-backpack', 50, 1], ['Длинный меч', 'u-combat', 8], ['Карта склепа Ашкелонов', 'u-scroll', 20], ['Письмо к казначею', 'u-scroll', 15]];
  var run = 0, rev = 0, timers = [], bye = null, actx = null;
  var gp = function (n) { return n + ' зм'; };
  function pub(i, status) {
    var x = LOTS[i];
    return {id: i + 1, no: i + 1, name: x[0], qty: 1, icon: x[1], pic: null, magic: !!x[3], sum: '', pitch: i ? '' : 'Из личного собрания старого герцога!', start_t: gp(x[2]), status: status || 'wait', mode: i === 3 ? 'sealed' : 'open'};
  }
  function state(i, status, bids, more) {
    var rows = (bids || []).map(function (b, n) { return {id: n + 1, who: b[0], cp: b[1] * 100, t: gp(b[1])}; }), top = rows[rows.length - 1];
    var out = {id: 'lab-' + run, rev: ++rev, title: 'Распродажа дома Вельтов', host: 'Мастер Орвик', count: null, paused: '', total: 4, catalog: LOTS.map(function (_, n) { return pub(n, n === i ? status : ''); }),
      lot: null, lead: top ? top.who : null, bids: rows, envelopes: [], foes: FOES, heroes: HEROES, line: 'Торги скоро начнутся'};
    if (i !== null) {
      out.lot = Object.assign(pub(i, status), {key: (i + 1) + '-1', step_t: gp(5), revealed: false, round: 1, why: ''});
      out.price = top ? top.cp : LOTS[i][2] * 100;
      out.price_t = top ? top.t : gp(LOTS[i][2]);
      out.line = status === 'sold' ? 'Продано! ' + top.who.n + ', ' + top.t : status === 'passed' ? 'Лот не продан' : top ? top.who.n + ': ' + top.t + '. Кто больше?' : 'Начальная цена ' + out.price_t;
    }
    return Object.assign(out, more || {});
  }
  function stop() {
    timers.forEach(clearTimeout); timers = [];
    AuctionTV.update(null);
    if (bye) { bye.remove(); bye = null; }
    document.documentElement.style.overflow = '';
  }
  var at = function (ms, fn) { timers.push(setTimeout(function () { AuctionTV.update(fn()); }, ms)); };
  var SHOWS = {
    open: function () {
      var B = [[HEROES[0], 50], [FOES[0], 70], [HEROES[1], 90], [FOES[0], 110], [HEROES[1], 130]];
      AuctionTV.update(state(null));
      at(3000, function () { return state(0, 'live', []); });
      B.forEach(function (_, n) { at(5000 + n * 1500, function () { return state(0, 'live', B.slice(0, n + 1)); }); });
      at(12500, function () { return state(0, 'live', B, {count: {ms: 0, pace: 1500}}); });
      at(17000, function () { return state(0, 'sold', B); });
    },
    sealed: function () {
      var B = [[FOES[0], 33], [HEROES[0], 40], [HEROES[1], 65]], W = [HEROES[0], HEROES[1], FOES[0]], SEALED = 'Кладите ставки в конверты';
      AuctionTV.update(state(3, 'live', [], {line: SEALED}));
      W.forEach(function (_, n) { at(2000 + n * 1200, function () { return state(3, 'live', [], {envelopes: W.slice(0, n + 1), line: SEALED}); }); });
      at(6500, function () { var s = state(3, 'live', B); s.lot.revealed = true; s.line = 'Конверты вскрыты'; return s; });
      at(11500, function () { var s = state(3, 'sold', B); s.lot.revealed = true; return s; });
    },
    passed: function () {
      AuctionTV.update(state(1, 'live', []));
      at(3000, function () { return state(1, 'passed', []); });
    }
  };
  function play(name) {
    stop(); run++;
    var AC = window.AudioContext || window.webkitAudioContext;
    if (AC && window.FX) {
      if (!actx || actx.state === 'closed') actx = new AC();
      if (actx.resume) actx.resume();
      FX.onSound = function (key, tier) { if (FX.TUNES && FX.TUNES[key]) FX.TUNES[key](actx, tier); };
    }
    document.documentElement.style.overflow = 'hidden';
    bye = document.createElement('button'); bye.type = 'button'; bye.className = 'btn wn-dt-x'; bye.textContent = 'Закрыть'; bye.onclick = stop;
    document.body.appendChild(bye); bye.focus();
    SHOWS[name]();
  }
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && bye) stop(); });
  host.addEventListener('click', function (e) { var b = e.target.closest('[data-auction]'); if (b) play(b.dataset.auction); });
})();
