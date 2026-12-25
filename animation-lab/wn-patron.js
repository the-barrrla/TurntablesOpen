/* Лаборатория, «Что нового»: покровитель отряда на телевизоре (25.12.2026). Настоящая сцена сайта — static/group-patron-tv.js — на вымышленных именах. */
(function () {
  'use strict';
  var host = document.querySelector('#wn-patron'); if (!host || !window.WnStage) return;
  var SHOWS = [
    {way: 'in', name: 'Королева Исольда', crest: 'wn-patron-ruler.svg', colors: ['#b3262e', '#e0b040'], secs: 13},
    {way: 'out', name: 'Граф Ольдвин', crest: 'wn-patron-noble.svg', colors: ['#2f5fa8', '#6d1f35'], secs: 13},
    {way: 'betray', name: 'Голос из колодца', crest: 'wn-patron-ancient.svg', colors: ['#1c1c22', '#6d1f35'], secs: 13}];
  host.addEventListener('click', function (e) {
    var b = e.target.closest('button[data-patron]'); if (b) WnStage.play({kind: 'patron', data: SHOWS[+b.dataset.patron]}, b);
  });
})();
