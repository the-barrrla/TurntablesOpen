/* Лаборатория, «Что нового»: простой между приключениями на телевизоре (22.12.2026). Играет настоящую сцену сайта — static/downtime-tv.js —
   на вымышленном отряде: те же данные, что сайт отдаёт телевизору (turntables/downtime.py, tv). Кнопки — весь простой или одна часть. */
(function () {
  'use strict';
  var host = document.querySelector('#wn-downtime'); if (!host || !window.DowntimeTV) return;
  if (!window.ic) window.ic = function (n) { return '<svg class="ic" aria-hidden="true" focusable="false"><use href="../static/icons.svg#' + n + '"></use></svg>'; };
  var A = {
    pit: {days: 5, ic: 'u-combat', place: 'pit', tv: 'дерётся в яме'}, gamble: {days: 5, ic: 'u-dice', place: 'tavern', tv: 'играет на деньги'},
    secret: {days: 5, ic: 'u-user', place: 'inn', tv: 'по своим делам'}, research: {days: 5, ic: 'u-search', place: 'library', tv: 'копается в книгах'},
    craft: {days: 1, ic: 'u-wrench', place: 'forge', tv: 'мастерит'}};
  var HEROES = [
    {id: 1, n: 'Торин', acts: [A.pit, A.gamble], line: 'дерётся в яме', then: 'потом играет на деньги', end: [{good: 1, ic: 'u-combat', t: 'Выигрыш 100 зм'}, {good: -1, ic: 'u-dice', t: 'Проиграно всё, и долг 50 зм'}]},
    {id: 2, n: 'Элара', acts: [A.secret, A.research], line: 'по своим делам', then: 'потом копается в книгах', end: [{good: 1, ic: 'u-search', t: 'Два факта'}]},
    {id: 3, n: 'Мирра', acts: [A.craft], line: 'мастерит', then: '', end: [{good: 1, ic: 'u-wrench', t: 'Зелье лечения: готово'}]},
    {id: 4, n: 'Кай', acts: [], line: 'просто живёт', then: '', end: [{good: 0, ic: 'u-home', t: 'Отдых'}]}];
  var RES = [
    {key: 'a', hero: 1, place: 'pit', ic: 'u-combat', tv: 'дерётся в яме', good: 1, t: 'Выигрыш 100 зм', slots: [{t: 'Атлетика', v: 17, dc: 1, ok: true}, {t: 'Акробатика', v: 11, dc: 1, ok: false}, {t: 'Телосложение', v: 22, dc: 1, ok: true}]},
    {key: 'b', hero: 1, place: 'tavern', ic: 'u-dice', tv: 'играет на деньги', good: -1, t: 'Проиграно всё, и долг 50 зм', slots: [{t: 'Проницательность', v: 8, dc: 1, ok: false}, {t: 'Обман', v: 5, dc: 1, ok: false}, {t: 'Запугивание', v: 11, dc: 1, ok: false}]},
    {key: 'c', hero: 2, place: 'library', ic: 'u-search', tv: 'копается в книгах', good: 1, t: 'Два факта', slots: [{t: 'Интеллект', v: 15, dc: 0, ok: false}]}];
  var run = 0, timers = [], actx = null, bye = null;
  // o: ready — кто уже выбрал, rolled — кто бросил, stage, res — сколько итогов показано
  function state(o) {
    return {id: 'lab-' + run, camp: 'Лаборатория', cut: false, days: 14, span: '14 дней', place: 'Морвен', from: '11 Апреля', to: '25 Апреля',
      ticks: Array.from({length: 14}, function (x, i) { return i + 1; }), events: [{day: 3, t: 'Ярмарка'}, {day: 9, t: 'Полнолуние'}],
      stage: o.stage || 'plan', now: o.now || null, results: RES.slice(0, o.res || 0),
      heroes: HEROES.map(function (h) {
        var on = !o.ready || o.ready.indexOf(h.id) >= 0;
        return {id: h.id, n: h.n, mask: h.id, src: '', ready: on, rolled: (o.rolled || []).indexOf(h.id) >= 0, acts: on ? h.acts : [], line: on ? h.line : 'ещё выбирает', then: on ? h.then : '', end: h.end};
      })};
  }
  var TOWN = [[0, {ready: []}], [2600, {ready: [3]}], [4800, {ready: [3, 1]}], [6800, {ready: [3, 1, 2]}], [8600, {}]];
  var NOW = {hero: 1, place: 'pit', ic: 'u-combat', tv: 'дерётся в яме', slots: [{t: 'Атлетика'}, {t: 'Акробатика'}, {t: 'Телосложение'}]};
  var ROLLS = [[0, {stage: 'rolls', now: NOW, rolled: [3, 4]}], [2600, {stage: 'rolls', res: 3, rolled: [1, 2, 3, 4]}]];
  var DONE = {stage: 'done', res: 3, rolled: [1, 2, 3, 4]};
  var shift = function (list, ms) { return list.map(function (x) { return [x[0] + ms, x[1]]; }); };
  var SHOW = {
    all: TOWN.concat(shift(ROLLS, 12500), [[41000, DONE]]), town: TOWN, rolls: ROLLS,
    end: [[0, {stage: 'rolls', res: 3, rolled: [1, 2, 3, 4]}], [1800, DONE]]};
  function stop() {
    timers.forEach(clearTimeout); timers = [];
    DowntimeTV.update(null);
    if (bye) { bye.remove(); bye = null; }
    document.documentElement.style.overflow = '';
  }
  function play(k) {
    stop(); run++;
    var AC = window.AudioContext || window.webkitAudioContext;
    if (AC) {
      if (!actx || actx.state === 'closed') actx = new AC();
      if (actx.resume) actx.resume();
      FX.onSound = function (key, tier) { if (FX.TUNES && FX.TUNES[key]) FX.TUNES[key](actx, tier); };
    }
    document.documentElement.style.overflow = 'hidden';
    bye = document.createElement('button'); bye.type = 'button'; bye.className = 'btn wn-dt-x'; bye.textContent = 'Закрыть'; bye.onclick = stop;
    document.body.appendChild(bye); bye.focus();
    SHOW[k].forEach(function (x) { timers.push(setTimeout(function () { DowntimeTV.update(state(x[1])); }, x[0])); });
  }
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && bye) stop(); });
  host.addEventListener('click', function (e) { var b = e.target.closest('[data-dt]'); if (b) play(b.dataset.dt); });
  document.addEventListener('click', function (e) { var b = e.target.closest('[data-dt-go]'); if (b) play(b.dataset.dtGo); });      // те же показы из блока «Переделано по вашим замечаниям»
})();
