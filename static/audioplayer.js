/* Плеер для звуковых материалов: большая кнопка «играть» (треугольник раскалывается на паузу), кольца-эхо, волна и
   полоса прокрутки вместо стандартных контролов. Идеи — Play Button: Triangle Split / Echo Rings / Dancing Wave
   из каталога ui-motion-prompts.pages.dev, код свой. Стили — static/audioplayer.css.
   Находит <audio> внутри .ho-audio (окно материала, static/live.js) и заменяет его контролы. */
(function () {
  'use strict';
  var BARS = 28;
  function fmt(s) { s = Math.max(0, Math.floor(s || 0)); return Math.floor(s / 60) + ':' + ('0' + (s % 60)).slice(-2); }

  function mount(audio) {
    if (audio.dataset.ap) return;
    audio.dataset.ap = '1';
    audio.removeAttribute('controls');
    var host = audio.closest('.ho-audio'); if (!host) return;
    var ui = document.createElement('div'); ui.className = 'ap';
    var bars = '';
    for (var i = 0; i < BARS; i++) {
      var h = 18 + Math.round(Math.abs(Math.sin(i * 1.7) * 0.6 + Math.sin(i * 0.5) * 0.4) * 70);
      bars += '<i style="--h:' + h + '%;--d:' + (0.5 + (i % 7) * 0.09).toFixed(2) + 's;--o:' + ((i * 37) % 11) / 10 + 's"></i>';
    }
    ui.innerHTML =
      '<button type="button" class="ap-play" aria-label="Играть"><span class="ap-rings" aria-hidden="true"><i></i><i></i><i></i></span>' +
      '<svg viewBox="0 0 24 24" aria-hidden="true"><path class="l" d="M8 5L13.5 8.5V15.5L8 19Z"/><path class="r" d="M13.5 8.5L19 12L13.5 15.5Z"/></svg></button>' +
      '<div class="ap-main"><div class="ap-wave" aria-hidden="true">' + bars + '</div>' +
      '<div class="ap-seekrow"><input class="ap-seek" type="range" min="0" max="1000" value="0" aria-label="Перемотка"><span class="ap-time">0:00</span></div></div>';
    host.querySelectorAll('.ic').forEach(function (n) { n.remove(); });
    host.insertBefore(ui, audio);
    var play = ui.querySelector('.ap-play'), seek = ui.querySelector('.ap-seek'), time = ui.querySelector('.ap-time'), drag = false;
    function paint() {
      var d = audio.duration || 0, t = audio.currentTime || 0;
      if (!drag) seek.value = d ? Math.round(t / d * 1000) : 0;
      seek.style.setProperty('--p', (d ? t / d * 100 : 0) + '%');
      time.textContent = fmt(t) + (d && isFinite(d) ? ' / ' + fmt(d) : '');
    }
    function state() {
      var on = !audio.paused && !audio.ended;
      ui.classList.toggle('on', on);
      play.setAttribute('aria-label', on ? 'Пауза' : 'Играть');
    }
    play.addEventListener('click', function () { if (audio.paused) audio.play().catch(function () {}); else audio.pause(); });
    seek.addEventListener('input', function () { drag = true; if (audio.duration) audio.currentTime = seek.value / 1000 * audio.duration; paint(); });
    seek.addEventListener('change', function () { drag = false; });
    ['play', 'pause', 'ended', 'playing', 'waiting'].forEach(function (ev) { audio.addEventListener(ev, state); });
    ['timeupdate', 'loadedmetadata', 'durationchange', 'seeked'].forEach(function (ev) { audio.addEventListener(ev, paint); });
    state(); paint();
  }

  function scan() { document.querySelectorAll('.ho-audio audio:not([data-ap])').forEach(mount); }
  var t = 0;
  new MutationObserver(function () { clearTimeout(t); t = setTimeout(scan, 30); }).observe(document.documentElement, {childList: true, subtree: true});
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', scan); else scan();
})();
