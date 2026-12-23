/* Лаборатория, «Что нового»: обычные удары — было и стало (23.12.2026). Снимок прежней анимации над снимком новой (hits/<ключ>.webp, 0,1–0,5 с
   после удара), кнопка играет настоящую анимацию сайта со звуком на сцене в углу (sounds-stage.js). Сила удара — общий переключатель сверху. */
(function () {
  'use strict';
  var FX = window.FX, host = document.querySelector('#wn-hits'); if (!host || !FX || !window.SoundStage) return;
  // группа: [название, пояснение, [[ключ реестра, название, что видно], …]]
  var G = [
    ['Оружие', 'Самого оружия на экране нет, как и в финалах: взмах, удар и след на карточке.', [
      ['w:longsword', 'Длинный меч', 'серп света и рана'], ['w:battleaxe', 'Боевой топор', 'зарубка, трещины, щепки'], ['w:whip', 'Кнут', 'щелчок и рубец'],
      ['w:dagger', 'Кинжал', 'два укола'], ['w:spear', 'Копьё', 'насквозь'], ['w:mace', 'Булава', 'вмятина и волна'],
      ['w:maul', 'Молот', 'карточка трескается'], ['w:flail', 'Цеп', 'два удара, следы шипов'], ['w:war-pick', 'Боевая кирка', 'пробоина и крошка'],
      ['w:greatsword', 'Двуручный меч', 'широкий взмах'], ['w:improvised', 'Подручное', 'разлетается в щепки'], ['n:bite', 'Укус', 'челюсти и следы зубов']]],
    ['Стрелы, метательное, склянки', 'Снаряды нарисованы и летят со следом. Царапина — снаряд чиркнул по карточке и улетел.', [
      ['w:shortbow', 'Короткий лук', 'вонзается и дрожит'], ['w:crossbow-heavy', 'Тяжёлый арбалет', 'болт с волной'], ['w:handaxe-thrown', 'Брошенный топорик', 'кувыркается и врубается'],
      ['w:musket', 'Мушкет', 'росчерк и пробоина'], ['w:alchemists-fire', 'Алхимический огонь', 'склянка и пламя'], ['w:sling', 'Праща', 'камень и вмятина']]],
    ['Виды урона', 'Играют и у любого заклинания, у которого нет своей анимации.', [
      ['type:fire', 'Огонь', 'языки пламени'], ['type:cold', 'Холод', 'иней и кристаллы'], ['type:lightning', 'Электричество', 'живая молния'],
      ['type:thunder', 'Звук', 'волны, контур дребезжит'], ['type:acid', 'Кислота', 'проедает карточку'], ['type:poison', 'Яд', 'туман и пузыри'],
      ['type:necrotic', 'Некротика', 'жилы, карточка тускнеет'], ['type:radiant', 'Излучение', 'столп света'], ['type:force', 'Силовое поле', 'гранёные волны'],
      ['type:psychic', 'Психический', 'карточка двоится']]],
    ['Заклинания', 'Свой рисунок у всех пятидесяти заклинаний с анимацией и у ваших собственных. Здесь — самые заметные.', [
      ['s:fireball', 'Огненный шар', 'взрыв и пламя'], ['s:magic-missile', 'Волшебная стрела', 'заряды по дуге'], ['s:eldritch-blast', 'Мистический заряд', 'лучи по очереди'],
      ['s:disintegrate', 'Распад', 'карточка крошится'], ['s:lightning-bolt', 'Молния', 'от края до края'], ['s:chill-touch', 'Леденящее прикосновение', 'отпечаток ладони'],
      ['s:spirit-guardians', 'Духовные стражи', 'огни кружат'], ['s:cone-of-cold', 'Конус холода', 'волна и лёд']]],
    ['Ловушки и окружение', '', [
      ['e:fall', 'Падение', 'удар о землю'], ['e:trap-spikes', 'Шипы', 'один за другим'], ['e:trap-boulder', 'Валун', 'прокатывается'],
      ['e:lava', 'Лава', 'поднимается снизу'], ['e:drowning', 'Утопление', 'вода смыкается'], ['e:trap-fire', 'Струи огня', 'бьют сбоку']]]
  ];
  var TIERS = [['light', 'Царапина'], ['normal', 'Обычный'], ['heavy', 'Тяжёлый']], tier = 'normal', run = 0, last = null;
  function el(tag, cls, text) { var n = document.createElement(tag); if (cls) n.className = cls; if (text) n.textContent = text; return n; }
  var bar = el('div', 'wn-hit-bar'), seg = el('div', 'seg'); seg.setAttribute('role', 'group'); seg.setAttribute('aria-label', 'Сила удара');
  TIERS.forEach(function (t) { var b = el('button', '', t[1]); b.type = 'button'; b.dataset.tier = t[0]; b.setAttribute('aria-pressed', t[0] === tier ? 'true' : 'false'); seg.append(b); });
  bar.append(el('span', '', 'Сила удара'), seg); host.append(bar);
  G.forEach(function (g) {
    host.append(el('h4', 'wn-hit-h', g[0])); if (g[1]) host.append(el('p', 'wn-lead muted', g[1]));
    var grid = el('div', 'wn-hits');
    g[2].forEach(function (x) {
      var b = el('button', 'wn-hit'), pic = el('span', 'wn-hit-pic'), im = el('img'), cap = el('span', 'wn-hit-cap'); b.type = 'button'; b.dataset.hit = x[0]; b.setAttribute('aria-label', 'Сыграть: ' + x[1]);
      im.src = 'hits/' + x[0].split(':')[1] + '.webp'; im.alt = ''; im.loading = 'lazy'; im.width = 406; im.height = 304;
      pic.append(im, el('i', '', 'Было'), el('i', 'now', 'Стало')); cap.append(el('b', '', '▶ ' + x[1]), el('small', '', x[2])); b.append(pic, cap); grid.append(b);
    });
    host.append(grid);
  });
  function play(b) {
    var key = b.dataset.hit, name = b.querySelector('b').textContent.slice(2), my = ++run; last = b;
    host.querySelectorAll('.wn-hit.on').forEach(function (n) { n.classList.remove('on'); }); b.classList.add('on');
    var stop = document.querySelector('#stop'); if (stop) stop.click();            // чтобы не звучало вместе с карточкой из списка ниже
    // анимация ждёт, пока запись загрузится (не дольше 3 с): тогда удар и звук совпадают и в первый раз
    var sound = SoundStage.soundOf(key), Off = window.OfflineAudioContext, ready = sound && FX.soundReady && Off ? FX.soundReady(sound, new Off(2, 1, 44100)) : null;
    Promise.race([Promise.resolve(ready).catch(function () {}), new Promise(function (ok) { setTimeout(ok, 3000); })]).then(function () {
      if (my === run) SoundStage.demo({t: 'card', n: 'damage', key: key, d: {amount: tier === 'light' ? 2 : tier === 'heavy' ? 24 : 9, light: tier === 'light', heavy: tier === 'heavy'}, note: name});
    });
  }
  host.addEventListener('click', function (e) {
    var t = e.target.closest('[data-tier]'), b = e.target.closest('[data-hit]');
    if (t) { tier = t.dataset.tier; seg.querySelectorAll('button').forEach(function (n) { n.setAttribute('aria-pressed', n === t ? 'true' : 'false'); }); if (last) play(last); }
    else if (b) play(b);
  });
})();
