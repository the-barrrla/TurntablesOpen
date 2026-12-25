/* Лаборатория, «Что нового»: красота для телевизора (24.12.2026). Кнопки-картинки играют настоящие сцены сайта на весь экран и со звуком:
   «Сцены за столом» — static/tv-stage.js и scenes-*.js, заставки — scenes-savers.js, погода — tv-weather.js.
   Враги — те же данные, что сайт считает по бестиарию (turntables/foe_looks.py), их картинки — animation-lab/stage. */
(function () {
  'use strict';
  var host = document.querySelector('#wn-stage'); if (!host || !window.Stage) return;
  var FOES = [
    {"look": "dragon", "hue": "fire", "eye": "amber", "place": "abyss", "opt": {"horns": "back", "crest": 1}, "name": "Взрослый красный дракон", "title": "Огромный дракон", "kin": "dragon"},
    {"look": "demon", "hue": "fire", "eye": "amber", "place": "abyss", "opt": {"flame": 1}, "name": "Балор", "title": "Огромное исчадие", "kin": "fiend"},
    {"look": "kraken", "hue": "sea", "eye": "amber", "place": "sea", "opt": {}, "name": "Кракен", "title": "Громадное чудовище", "kin": "monstrosity"},
    {"look": "lich", "hue": "acid", "eye": "green", "place": "crypt", "opt": {}, "name": "Лич", "title": "Средняя нежить", "kin": "undead"},
    {"look": "beholder", "hue": "arcane", "eye": "red", "place": "cave", "opt": {}, "name": "Бехолдер", "title": "Большая аберрация", "kin": "aberration"},
    {"look": "giant", "hue": "fire", "eye": "amber", "place": "abyss", "opt": {"beard": 1, "flame": 1}, "name": "Огненный великан", "title": "Огромный великан", "kin": "giant"},
    {"look": "angel", "hue": "holy", "eye": "gold", "place": "sky", "opt": {"wings4": 1}, "name": "Планетар", "title": "Большой небожитель", "kin": "celestial"},
    {"look": "spider", "hue": "poison", "eye": "red", "place": "cave", "opt": {}, "name": "Гигантский паук", "title": "Большой зверь", "kin": "beast"},
    {"look": "golem", "hue": "earth", "eye": "amber", "place": "crypt", "opt": {"seed": 4}, "name": "Каменный голем", "title": "Большой конструкт", "kin": "construct"},
    {"look": "flame", "hue": "fire", "eye": "gold", "place": "abyss", "opt": {}, "name": "Огненный элементаль", "title": "Большой элементаль", "kin": "elemental"},
    {"look": "hag", "hue": "acid", "eye": "green", "place": "swamp", "opt": {}, "name": "Зелёная карга", "title": "Средняя фея", "kin": "fey"},
    {"look": "beast", "hue": "night", "eye": "amber", "place": "forest", "opt": {"head": "wolf", "pack": 1}, "name": "Лютый волк", "title": "Большой зверь", "kin": "beast"},
    {"look": "knight", "hue": "ice", "eye": "blue", "place": "crypt", "opt": {"crown": 1}, "name": "Рыцарь смерти", "title": "Средняя нежить", "kin": "undead"},
    {"look": "hydra", "hue": "acid", "eye": "amber", "place": "swamp", "opt": {"heads": 5}, "name": "Гидра", "title": "Огромное чудовище", "kin": "monstrosity"},
    {"look": "vampire", "hue": "blood", "eye": "red", "place": "crypt", "opt": {}, "name": "Вампир", "title": "Средняя нежить", "kin": "undead"},
    {"look": "medusa", "hue": "acid", "eye": "green", "place": "crypt", "opt": {}, "name": "Медуза", "title": "Среднее чудовище", "kin": "monstrosity"},
    {"look": "worm", "hue": "fire", "eye": "red", "place": "desert", "opt": {}, "name": "Пурпурный червь", "title": "Громадное чудовище", "kin": "monstrosity"},
    {"look": "beast", "hue": "holy", "eye": "gold", "place": "forest", "opt": {"head": "horse", "horn1": 1}, "name": "Единорог", "title": "Большой небожитель", "kin": "celestial"},
    {"look": "sphinx", "hue": "gold", "eye": "gold", "place": "desert", "opt": {}, "name": "Андросфинкс", "title": "Большое чудовище", "kin": "monstrosity"},
    {"look": "band", "hue": "fire", "eye": "amber", "place": "forest", "opt": {"race": "goblin"}, "name": "Гоблин", "title": "Маленький гуманоид", "kin": "humanoid"}
  ];
  var HEROES = [{name: 'Эйвинн', note: 'Эльф, следопыт'}, {name: 'Рорик', note: 'Дварф, воин'}, {name: 'Сельма', note: 'Человек, жрица'}];
  var CREDITS = {camp: 'Тени Морвена', ses: 'Сессия 12', title: 'Дорога к перевалу', n: 4, roll: 26, end: 'Продолжение следует', next: '4 января', blocks: [
    {h: 'Герои', rows: [['Торин', 'Паша'], ['Элара', 'Аня'], ['Мирра', 'Лена'], ['Кай', 'Дима']]},
    {h: 'Отличились', rows: [['Гроза великанов', 'Торин', '64 урона за бой'], ['Ангел-хранитель', 'Элара', '38 хитов вернула']]},
    {h: 'Враги', rows: [['Гоблин × 6', ''], ['Огненный великан', '']]}, {h: 'Находки', rows: [['Плащ защиты', ''], ['Карта перевала', '']]}]};
  var DOOM = {title: 'Ритуал культа', what: 'Тиамат войдёт в мир', size: 8};
  var arrive = function (view, name, sub) { return {kind: 'arrive', data: {view: view, name: name, sub: sub, n: 4}}; };
  var timer = function (view, over) { return {kind: 'timer', left: 14, total: 14, data: {view: view, title: 'Куда бежать?', over: over}}; };
  var voice = function (tone, text, who) { return {kind: 'voice', data: {tone: tone, text: text, who: who || ''}}; };
  var saver = function (id) { return {kind: 'saver', data: {view: id}}; };
  var weather = function (k, wind) { return {kind: 'saver', data: {view: 'weather-' + k, p: 3, wind: wind}}; };
  var S = '../static/img/stage/', V = '../static/img/savers/';
  // [раздел, пояснение, [[картинка, подпись, сцена], …]]
  var ROWS = [
    ['Появление врага', 'Глаза в темноте, свет в спину, существо встаёт в рост, имя. У каждого существа бестиария свой облик, свет, место и голос.', FOES.map(function (f, i) { return ['stage/foe-' + (i + 1) + '.webp', f.name, {kind: 'foe', data: f}]; })],
    ['Прибытие', 'Отряд выходит на край и видит место. Вид подбирается по названию, его можно сменить.', [
      [S + 'arr-city.webp', 'Город', arrive('arr-city', 'Невервинтер', 'Город искусных рук')], [S + 'arr-village.webp', 'Деревня', arrive('arr-village', 'Фандалин', 'Дым из труб и запах хлеба')], [S + 'arr-inn.webp', 'Таверна', arrive('arr-inn', 'Зевающий портал', '')],
      [S + 'arr-port.webp', 'Порт', arrive('arr-port', 'Лускан', 'Город парусов')], [S + 'castle.webp', 'Замок', arrive('castle', 'Замок Равенлофт', '')], [S + 'arr-woods.webp', 'Лес', arrive('arr-woods', 'Лес Невервинтер', '')],
      [S + 'arr-swamp.webp', 'Болото', arrive('arr-swamp', 'Топь мертвецов', '')], [S + 'arr-snow.webp', 'Снега', arrive('arr-snow', 'Долина Ледяного Ветра', '')], [S + 'drake.webp', 'Горы', arrive('drake', 'Хребет Мира', '')], [S + 'caravan.webp', 'Пустыня', arrive('caravan', 'Анорах', '')],
      [S + 'arr-ruins.webp', 'Руины', arrive('arr-ruins', 'Забытый храм', '')], [S + 'arr-dungeon.webp', 'Подземелье', arrive('arr-dungeon', 'Подгорье', '')], [S + 'arr-hall.webp', 'Город под горой', arrive('arr-hall', 'Мифрил-Халл', '')], [S + 'deep.webp', 'Под водой', arrive('deep', 'Затонувший храм', '')],
      [S + 'isles.webp', 'Небесные острова', arrive('isles', 'Облачный удел', '')], [S + 'gate.webp', 'Другой мир', arrive('gate', 'Фейвайлд', '')], [S + 'arr-hell.webp', 'Преисподняя', arrive('arr-hell', 'Аверн', 'Первый круг')]]],
    ['Отсчёт', 'Пять видов. Здесь по 14 секунд: последние десять тикают, в конце развязка.', [
      [S + 'tm-candle.webp', 'Свеча', timer('tm-candle', 'Свеча догорела')], [S + 'tm-glass.webp', 'Песочные часы', timer('tm-glass', 'Песок кончился')], [S + 'tm-fuse.webp', 'Фитиль', timer('tm-fuse', 'Взрыв!')],
      [S + 'tm-flood.webp', 'Вода прибывает', timer('tm-flood', 'Вода дошла доверху')], [S + 'tm-dawn.webp', 'До рассвета', timer('tm-dawn', 'Рассвело')]]],
    ['Часы беды', 'Счётчик надвигающейся беды. Мастер прибавляет деление, и тень наползает на солнце. Полное затмение — беда случилась.', [
      [S + 'doom.webp', 'Ещё одно деление', {kind: 'doom', data: Object.assign({filled: 5, was: 4}, DOOM)}], [S + 'doom.webp', 'Последнее деление', {kind: 'doom', data: Object.assign({filled: 8, was: 7}, DOOM)}]]],
    ['Голос из темноты', 'Одна фраза для всего стола. Кто говорит — слышно и видно по цвету.', [
      [S + 'voice.webp', 'Призрак', voice('ghost', 'Один из вас уже обещан мне…')], ['', 'Исчадие', voice('hell', 'Я помню цену. А вы?', 'Асмодей')], ['', 'Божество', voice('holy', 'Встань. Твой путь ещё не окончен.')],
      ['', 'Дух природы', voice('wild', 'Лес видел, что вы сделали.')], ['', 'Бездна', voice('deep', 'Мы ждали под водой тысячу лет.')]]],
    ['Небо павших и титры', 'Павшие зажигаются созвездиями, у каждого своё. Титры собираются из сессии сами.', [
      [S + 'fallen.webp', 'Небо павших', {kind: 'fallen', data: {heroes: HEROES}}], [S + 'credits.webp', 'Титры сессии', {kind: 'credits', data: CREDITS}]]],
    ['Заставки', 'Идут на перерыве и в простое, сменяются вразнобой раз в минуту. Одну можно закрепить с пульта. Без звука.', [
      [V + 'whale.webp', 'Небесный кит', saver('whale')], [V + 'drake.webp', 'Спящий хребет', saver('drake')], [V + 'castle.webp', 'Замок на скале', saver('castle')], [V + 'caravan.webp', 'Караван', saver('caravan')],
      [V + 'deep.webp', 'Затонувший город', saver('deep')], [V + 'isles.webp', 'Парящие острова', saver('isles')], [V + 'gate.webp', 'Врата между мирами', saver('gate')], [V + 'eye.webp', 'Луна, которая смотрит', saver('eye')]]],
    ['Погода', 'Лежит позади карточек отряда и поверх карты мира. Без звука.', [['', 'Дождь', weather('rain')], ['', 'Гроза с ветром', weather('rain', 1)], ['', 'Снег', weather('snow')], ['', 'Метель', weather('snow', 1)], ['', 'Туман', weather('mist')], ['', 'Песчаная буря', weather('sand', 1)]]]
  ];
  host.innerHTML = ROWS.map(function (r, i) {
    return '<h4 class="wn-hit-h">' + r[0] + '</h4><p class="wn-lead muted">' + r[1] + '</p><div class="wn-st">' + r[2].map(function (x, j) {
      return '<button class="wn-st-b' + (x[0] ? '' : ' plain') + '" type="button" data-st="' + i + '.' + j + '">' + (x[0] ? '<img src="' + x[0] + '" width="320" height="180" alt="" loading="lazy">' : '') + '<span>' + x[1] + '</span></button>'; }).join('') + '</div>';
  }).join('');

  var n = 0, actx = null, box = null, view = null, bye = null, from = null;
  function stop() {
    if (view) { view.stop(); view = null; } if (box) { box.remove(); box = null; } if (bye) { bye.remove(); bye = null; }
    document.documentElement.style.overflow = ''; if (from) { from.focus(); from = null; }
  }
  function play(st, btn) {
    stop(); from = btn; var AC = window.AudioContext || window.webkitAudioContext;
    if (AC) {
      if (!actx || actx.state === 'closed') actx = new AC(); if (actx.resume) actx.resume();
      FX.onSound = function (key, tier) { if (box && FX.TUNES && FX.TUNES[key]) FX.TUNES[key](actx, tier); };
    }
    document.documentElement.style.overflow = 'hidden';
    box = document.createElement('div'); box.className = 'stg-tv'; document.body.appendChild(box);
    bye = document.createElement('button'); bye.type = 'button'; bye.className = 'btn wn-dt-x'; bye.textContent = 'Закрыть'; bye.onclick = stop; document.body.appendChild(bye); bye.focus({preventScroll: true});
    view = Stage.mount(box, Object.assign({key: 'lab' + (++n), age: 0}, st), {sound: st.kind !== 'saver', quality: 1, fps: 30});
  }
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && view) stop(); });
  host.addEventListener('click', function (e) { var b = e.target.closest('[data-st]'); if (!b) return; var p = b.dataset.st.split('.'); play(ROWS[p[0]][2][p[1]][2], b); });
  window.WnStage = {foes: FOES, play: play, stop: stop};
})();
