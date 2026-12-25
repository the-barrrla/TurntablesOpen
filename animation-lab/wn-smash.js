/* Лаборатория, «Что нового»: предмет ломается (25.12.2026). Настоящая сцена сайта — static/fx-smash.js — на вымышленных предметах. */
(function () {
  'use strict';
  var host = document.querySelector('#wn-smash'); if (!host || !window.FX || !FX.scene) return;
  var SHOWS = [
    {name: 'Дубовая дверь', word: 'сломана', mat: 'wood', icon: 'u-door'}, {name: 'Окно', word: 'разбито', mat: 'glass', icon: 'u-window'},
    {name: 'Статуя', word: 'разрушена', mat: 'stone', icon: 'u-user'}, {name: 'Решётка', word: 'сломана', mat: 'metal', icon: 'u-grate'},
    {name: 'Верёвка', word: 'порвана', mat: 'cloth', icon: 'u-swirl'}];
  var actx;
  host.addEventListener('click', function (e) {
    var b = e.target.closest('button[data-smash]'); if (!b) return;
    var A = window.AudioContext || window.webkitAudioContext;
    if (A) { actx = actx || new A(); if (actx.resume) actx.resume(); FX.onSound = function (key, tier) { if (FX.TUNES && FX.TUNES[key]) FX.TUNES[key](actx, tier); }; }
    FX.scene('smash', Object.assign({}, SHOWS[+b.dataset.smash]));
  });
})();
