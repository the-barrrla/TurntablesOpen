/* Лаборатория, «Что нового»: дары героям (25.12.2026). Настоящая сцена сайта — static/boon-scene.js — на вымышленных именах. */
(function () {
  'use strict';
  var host = document.querySelector('#wn-boons'); if (!host || !window.BoonScene) return;
  if (!window.ic) window.ic = function (id) { return '<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><use href="../static/icons.svg#' + id + '"/></svg>'; };
  var SHOWS = [
    {id: 11, kind: 'charm', word: 'Чары', gk: 'place', icon: 'u-flag', heroes: ['Торин'], name: 'Чары героизма', line: '10 временных хитов и Благословение на час', uses: '1 раз', giver: 'Старый колодец'},
    {id: 12, kind: 'blessing', word: 'Благословение', gk: 'god', icon: 'u-shield', heroes: ['Торин', 'Элара'], name: 'Благословение защиты', line: '+1 к КД и спасброскам', giver: 'Храм Рассвета', why: 'спасли город от чумы'},
    {id: 13, kind: 'epic', word: 'Эпический дар', gk: 'other', icon: 'u-heart', heroes: ['Элара'], name: 'Дар стойкости', line: '+40 к максимуму хитов', giver: 'Память павших', why: 'закрыли врата'}];
  var sc = null, bye = null, from = null, actx = null;
  function stop() { if (sc) { sc.stop(); sc = null; } if (bye) { bye.remove(); bye = null; } document.documentElement.style.overflow = ''; if (from) { from.focus(); from = null; } }
  host.addEventListener('click', function (e) {
    var b = e.target.closest('button[data-boon], button[data-band]'), AC = window.AudioContext || window.webkitAudioContext; if (!b) return; stop(); from = b;
    if (AC && window.FX) { if (!actx) actx = new AC(); if (actx.resume) actx.resume(); FX.onSound = function (key, tier) { if ((sc || b.dataset.band) && FX.TUNES && FX.TUNES[key]) FX.TUNES[key](actx, tier); }; }
    if (b.dataset.band) { FX.scene('valhalla', {who: 'Торин', n: +b.dataset.band, mine: b.hasAttribute('data-mine')}); return; }          // «Воины Валгаллы»: static/valhalla.js
    document.documentElement.style.overflow = 'hidden'; sc = BoonScene.play(document.body, SHOWS[+b.dataset.boon], {tv: true, done: stop});
    bye = document.createElement('button'); bye.type = 'button'; bye.className = 'btn wn-dt-x'; bye.style.zIndex = 99999; bye.textContent = 'Закрыть'; bye.onclick = stop; document.body.appendChild(bye); bye.focus({preventScroll: true});
  });
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && sc) stop(); });
})();
