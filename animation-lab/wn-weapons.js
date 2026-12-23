/* Лаборатория, «Что нового»: новое оружие (23.12.2026). Удар и добивание каждого — настоящие анимации сайта на сцене в углу (sounds-stage.js),
   со звуком, который сейчас выбран на этом устройстве: выбрали другую запись в разделе «Выстрелы» — здесь зазвучит она. */
(function () {
  'use strict';
  var FX = window.FX, host = document.querySelector('#wn-weapons'); if (!host || !FX || !window.SoundStage) return;
  // ключ оружия, название, что видно при ударе, что при добивании
  var W = [
    ['pistol', 'Пистоль', 'вспышка и пуля', 'пробоина, строка сыплется'],
    ['revolver', 'Револьвер', 'вспышка и пуля', 'пробоина, строка сыплется'],
    ['pistol-automatic', 'Автоматический пистолет', 'очередь', 'шесть пуль подряд'],
    ['musket', 'Мушкет', 'тяжёлый выстрел и дым', 'пробоина, строка сыплется'],
    ['rifle-hunting', 'Охотничья винтовка', 'тяжёлый выстрел и дым', 'пробоина, строка сыплется'],
    ['rifle-automatic', 'Автоматическая винтовка', 'очередь', 'шесть пуль подряд'],
    ['shotgun', 'Дробовик', 'сноп дроби', 'один залп, середину вырывает'],
    ['laser-pistol', 'Лазерный пистолет', 'красный луч', 'рез, края плавятся'],
    ['laser-rifle', 'Лазерная винтовка', 'толстый красный луч', 'рез, края плавятся'],
    ['antimatter-rifle', 'Винтовка на антиматерии', 'фиолетовый луч и пыль', 'чёрная сфера втягивает строку'],
    ['double-bladed-scimitar', 'Двухклинковый скимитар', 'два встречных разреза', 'вихрь, пять разрезов'],
    ['flensing-claws', 'Разделочные когти', 'два коротких разреза', 'решётка и рывок в стороны']
  ];
  var grid = document.createElement('div'); grid.className = 'wn-weapons';
  W.forEach(function (w) {
    var card = document.createElement('div'); card.className = 'wn-weapon';
    var b = document.createElement('b'); b.textContent = w[1]; card.append(b);
    [['hit', 'Удар', w[2]], ['fin', 'Добивание', w[3]]].forEach(function (x) {
      var act = document.createElement('div'), btn = document.createElement('button'), s = document.createElement('small'); btn.type = 'button'; btn.className = 'btn btn-ghost';
      btn.dataset.weapon = w[0]; btn.dataset.show = x[0]; btn.textContent = '▶ ' + x[1]; btn.setAttribute('aria-label', x[1] + ': ' + w[1]);
      s.textContent = x[2]; act.append(btn, s); card.append(act);
    });
    grid.append(card);
  });
  host.append(grid);
  var run = 0;
  // те же кнопки стоят и в блоке «Переделано по вашим замечаниям»: название — в data-name
  document.addEventListener('click', function (e) {
    var b = e.target.closest('[data-show][data-weapon]'); if (!b) return;
    var key = 'w:' + b.dataset.weapon, fin = b.dataset.show === 'fin', name = b.dataset.name || b.closest('.wn-weapon').querySelector('b').textContent, my = ++run;
    var stop = document.querySelector('#stop'); if (stop) stop.click();            // чтобы не звучало вместе с карточкой из списка ниже
    // анимация ждёт, пока запись загрузится (не дольше 3 с): тогда выстрел и вспышка совпадают и в первый раз
    var sound = SoundStage.soundOf(key, fin), Off = window.OfflineAudioContext, ready = sound && FX.soundReady && Off ? FX.soundReady(sound, new Off(2, 1, 44100)) : null;
    Promise.race([Promise.resolve(ready).catch(function () {}), new Promise(function (ok) { setTimeout(ok, 3000); })]).then(function () {
      if (my !== run) return;
      SoundStage.demo(fin ? {t: 'fin', n: key, note: name + ' — на строке врага'} : {t: 'card', n: 'damage', key: key, note: name + ' — на карточке героя'});
    });
  });
})();
