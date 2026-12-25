/* Лаборатория, «Что нового»: ликантропия (25.12.2026). Настоящие сцены сайта — static/lycanthropy.js — на вымышленном герое. */
(function () {
  'use strict';
  var host = document.querySelector('#wn-lycanthropy'); if (!host || !window.FX || !FX.SCENES || !FX.SCENES['lyc-turn']) return;
  var SHOWS = {turn: ['lyc-turn', {who: 'Торин', beast: 'волк', form: 'beast', by: 'moon'}], mine: ['lyc-turn', {who: 'Торин', beast: 'волк', form: 'beast', by: 'moon', mine: 1, ctl: 'gm'}],
    back: ['lyc-back', {who: 'Торин', by: 'moon'}]};
  var actx = null;
  host.addEventListener('click', function (e) {
    var b = e.target.closest('[data-lyc]'), AC = window.AudioContext || window.webkitAudioContext; if (!b) return;
    if (AC) {
      if (!actx || actx.state === 'closed') actx = new AC(); if (actx.resume) actx.resume();
      FX.onSound = function (key, tier) { if (FX.TUNES && FX.TUNES[key]) FX.TUNES[key](actx, tier); };
    }
    var s = SHOWS[b.dataset.lyc]; FX.scene(s[0], JSON.parse(JSON.stringify(s[1])));
  });
})();
