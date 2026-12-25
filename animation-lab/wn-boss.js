/* Лаборатория, «Что нового»: фазы босса на телевизоре (25.12.2026). Настоящая сцена и настоящая полоса сайта — static/boss-tv.js — на вымышленных врагах. */
(function () {
  'use strict';
  var host = document.querySelector('#wn-boss'); if (!host || !window.WnStage || !window.BossTV) return;
  var SHOWS = [
    {look: 'beast', hue: 'blood', eye: 'red', place: 'crypt', opt: {head: 'wolf'}, kin: 'undead', name: 'Страд, владыка волков', title: 'Вы сами этого хотели', secs: 14,
      was: {look: 'vampire', hue: 'blood', eye: 'red', place: 'crypt', opt: {}, name: 'Страд'}},
    {look: 'dragon', hue: 'fire', eye: 'amber', place: 'abyss', opt: {horns: 'back', crest: 1}, kin: 'dragon', name: 'Пепельное сердце', title: 'Довольно масок', secs: 14,
      was: {look: 'knight', hue: 'ice', eye: 'blue', place: 'crypt', opt: {crown: 1}, name: 'Рыцарь в сером'}},
    {look: 'lich', hue: 'acid', eye: 'green', place: 'crypt', opt: {}, kin: 'undead', name: 'Последнее дыхание', title: 'Смерть меня уже отпускала', secs: 14,
      was: {look: 'hag', hue: 'acid', eye: 'green', place: 'swamp', opt: {}, name: 'Матушка Гнилозуб'}},
    {look: 'dragon', hue: 'fire', eye: 'amber', place: 'abyss', opt: {}, kin: 'dragon', name: 'Пепельное сердце', title: 'Довольно масок', secs: 14, pic: 'ritual-previews/intro-dragon.webp',
      was: {look: 'knight', hue: 'ice', eye: 'blue', place: 'crypt', opt: {crown: 1}, name: 'Рыцарь в сером'}}];
  var pct = 65;
  function bar() { BossTV.update([{id: 1, name: 'Страд, владыка волков', pct: pct, past: 1, left: 0, marks: [], say: ''}]); }
  host.addEventListener('click', function (e) {
    var b = e.target.closest('button'); if (!b) return;
    if (b.dataset.boss) WnStage.play({kind: 'phase', data: JSON.parse(JSON.stringify(SHOWS[+b.dataset.boss]))}, b);
    else if (b.dataset.hit) { pct = pct <= 10 ? 65 : pct - 15; bar(); }
  });
  bar();
})();
