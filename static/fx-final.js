/* Финальная анимация добивания врага или НПС.
   Сервер помечает строку боя data-fx-final="счётчик.вид.подтип.типы.крит.степень" на 15 секунд после добивания; дальше строка остаётся «павшей» (.fallen).
   FX.finals(корень) играет финал один раз на устройстве (по счётчику), затем переводит строку в вид «павший». Пока финал один — «когти»;
   ролики по оружию, типу урона и заклинаниям добавляются через FX.FINALS[ключ] (шаги 9–10 плана). */
(function () {
  'use strict';
  var FX = window.FX;
  if (!FX || !FX.CARDS) return;
  var doc = document, H = FX.h, playing = {};
  FX.FINALS = FX.FINALS || {};

  // запасной финал: когти — три-четыре красные полосы по строке
  FX.CARDS.final = {dur: 1900, build: function (d) {
    var h = '<span class="fxc-tint fxc-dmg"></span><span style="inset:0" class="big">' + H.times(4, function (i, n) {
      return '<i class="fxc-slash" style="--y:' + ((i - (n - 1) / 2) * 16) + 'px;--d:' + (i * .07).toFixed(2) + 's"></i>'; }) + '</span>' +
      H.center(H.burst('fx-p fxc-shard', 12, 80, '--fx-c:var(--red);--d:.1s;'));
    return {html: h, host: 'fx-shake-big', sound: 'heavy', tier: 'heavy'};
  }};

  // «Оглушить, а не убить»: над строкой кружат звёздочки, удар мягкий
  FX.CARDS.ko = {dur: 1700, build: function () {
    var h = '<span class="fxc-tint" style="--fx-c:var(--gold)"></span><span style="inset:0" class="big fx-ko">' + H.times(5, function (i, n) {
      return '<i class="fx-ko-star" style="--a:' + Math.round(360 * i / n) + 'deg;--d:' + (i * .06).toFixed(2) + 's">✦</i>'; }) + '<b class="fx-ko-word">оглушён</b></span>';
    return {html: h, host: 'fx-shake', sound: 'cond', tier: 'light'};
  }};

  function parse(s) {
    var p = String(s || '').split('.');
    return {n: p[0], k: p[1] || '', s: p[2] || '', t: p[3] ? p[3].split('+') : [], c: p[4] === '1', tier: +p[5] || 0};
  }
  function settle(n) {
    doc.querySelectorAll('[data-fx-final^="' + n + '."]').forEach(function (el) { el.classList.remove('dying', 'fx-gone'); el.classList.add('fallen', 'fallen-in'); });      // fallen-in: плавное появление павшей строки
    delete playing[n];
  }
  function visible(el) { return !!(el.offsetWidth || el.offsetHeight || el.getClientRects().length) && !el.closest('[hidden], dialog:not([open])'); }

  FX.finals = function (root) {
    (root || doc).querySelectorAll('[data-fx-final]').forEach(function (el) {
      var hit = parse(el.dataset.fxFinal), n = hit.n;
      if (playing[n]) { el.classList.add('fx-gone'); return; }  // уже идёт; строку заменило обновление страницы — прячем новую, пока финал не закончится
      if (!visible(el) || FX.seenOnce('final-' + n)) { el.classList.remove('dying'); el.classList.add('fallen'); return; }
      playing[n] = true;
      if (hit.k === 'ko') {                    // «Оглушить, а не убить»: звёздочки вместо добивания
        FX.card(el, 'ko', {hit: hit});
        setTimeout(function () { settle(n); }, FX.CARDS.ko.dur / (FX.speed || 1) + 150);
        return;
      }
      if (FX.finish) { FX.finish(el, hit, {tier: hit.tier, onDone: function () { settle(n); }}); return; }          // движок финалов (fx-finish.js)
      FX.card(el, 'final', {hit: hit});                                                                             // старые устройства: запасные когти
      setTimeout(function () { settle(n); }, FX.CARDS.final.dur / (FX.speed || 1) + 150);
    });
  };
})();
