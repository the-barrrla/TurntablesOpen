/* Лаборатория, «Что нового»: лавка на телевизоре (22.12.2026). Играет настоящую витрину сайта — static/shop-tv.js — на вымышленных товарах:
   те же данные, что сайт отдаёт телевизору (turntables/shop.py, tv). */
(function () {
  'use strict';
  var host = document.querySelector('#wn-shop'); if (!host || !window.ShopTV) return;
  if (!window.ic) window.ic = function (n) { return '<svg class="ic" aria-hidden="true" focusable="false"><use href="../static/icons.svg#' + n + '"></use></svg>'; };
  var G = [['Зелье лечения', 'u-potion', '50 зм', 3, 1], ['Плащ зари', 'u-backpack', '350 зм', 1, 1], ['Тусклый клинок', 'u-combat', '', 1], ['Длинный меч', 'u-combat', '16 зм 5 см', 1],
    ['Кольчужная рубаха', 'u-shield', '55 зм', 1], ['Стрелы', 'u-combat', '1 зм 1 см', null, 0, 20], ['Верёвка пеньковая, 50 футов', 'u-swirl', '1 зм 1 см', null], ['Факел', 'u-torch', '1 мм', null],
    ['Книга', 'u-book', '27 зм 5 см', null], ['Замок', 'u-lock', '11 зм', 2], ['Лютня', 'u-sound', '38 зм 5 см', 1], ['Спальник', 'u-moon', '1 зм 1 см', null]];
  var run = 0, timers = [], bye = null, actx = null;
  function state(n, sold) {
    return {id: 'lab-' + run, title: 'Лавка старой Гретты',
      goods: G.slice(0, n).map(function (x, i) { return {id: i + 1, name: x[0], icon: x[1], price: x[2], left: sold && i === 3 ? 0 : x[3], magic: !!x[4], per: x[5] || 1}; }),
      deals: sold ? [{key: 'b1', who: {n: 'Торин', mask: 1, src: ''}, kind: 'buy', items: ['Длинный меч'], goods: [4], sum: '16 зм 5 см'}] : []};
  }
  function stop() {
    timers.forEach(clearTimeout); timers = [];
    ShopTV.update(null);
    if (bye) { bye.remove(); bye = null; }
    document.documentElement.style.overflow = '';
  }
  function play(n) {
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
    ShopTV.update(state(n));
    timers.push(setTimeout(function () { ShopTV.update(state(n, true)); }, 4500));
  }
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && bye) stop(); });
  host.addEventListener('click', function (e) { var b = e.target.closest('[data-shop]'); if (b) play(+b.dataset.shop); });
})();
