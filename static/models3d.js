/* 3D-галерея: полоса загрузки, ускорение вращения при наведении на карточку, панель витрины
   (пауза, вернуть вид, анимации модели, во весь экран, ← → между моделями). Просмотрщик — static/vendor/model-viewer.min.js. */
(function () {
  'use strict';
  var calm = window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches;
  // в узкой высокой сцене (телефон) модель упирается в края — камеру дальше
  function orbit(mv) {
    var w = mv.clientWidth || 1, h = mv.clientHeight || 1;
    return '25deg 72deg ' + Math.round(150 * Math.max(1, h / w * .7)) + '%';
  }

  function prep(mv) {
    if (mv.dataset.m3) return;
    mv.dataset.m3 = '1';
    var spin = parseFloat(mv.dataset.spin) || 0;
    if (calm) mv.removeAttribute('auto-rotate');
    mv.setAttribute('camera-orbit', orbit(mv));
    var bar = mv.querySelector('.m3-progress'), fill = bar && bar.querySelector('span');
    function done() { if (bar) bar.classList.add('done'); }
    mv.addEventListener('progress', function (e) {
      var p = e.detail.totalProgress || 0;
      if (fill) fill.style.width = Math.round(p * 100) + '%';
      if (bar) bar.classList.toggle('done', p >= 1);
    });
    mv.addEventListener('load', done);
    mv.addEventListener('error', done);
    if (mv.loaded) done();
    var card = mv.closest('.m3-card, .m3-embed-item');
    if (card && spin && !calm) {
      card.addEventListener('mouseenter', function () { mv.rotationPerSecond = (spin * 4) + 'deg'; });
      card.addEventListener('mouseleave', function () { mv.rotationPerSecond = spin + 'deg'; });
    }
  }

  function show(root) {
    var mv = root.querySelector('model-viewer'), spin = parseFloat(mv.dataset.spin) || 0;
    var btn = function (a) { return root.querySelector('[data-act="' + a + '"]'); };
    var bSpin = btn('spin'), bAnim = btn('anim'), bFull = btn('full'), err = root.querySelector('.m3-error');
    var spinning = !!spin && !calm;
    function setSpin(on) {
      spinning = on;
      if (on) { if (!spin) { spin = 12; mv.rotationPerSecond = '12deg'; } mv.setAttribute('auto-rotate', ''); }
      else mv.removeAttribute('auto-rotate');
      bSpin.textContent = on ? '❚❚' : '▶';
      bSpin.setAttribute('aria-pressed', on ? 'true' : 'false');
    }
    setSpin(spinning);
    bSpin.addEventListener('click', function () { setSpin(!spinning); });
    btn('reset').addEventListener('click', function () {
      mv.cameraOrbit = orbit(mv); mv.fieldOfView = '26deg'; mv.cameraTarget = 'auto auto auto';
      if (mv.resetTurntableRotation) mv.resetTurntableRotation(0);
    });
    if (!document.fullscreenEnabled) bFull.hidden = true;
    bFull.addEventListener('click', function () {
      if (document.fullscreenElement) document.exitFullscreen(); else root.requestFullscreen().catch(function () {});
    });
    document.addEventListener('fullscreenchange', function () { bFull.classList.toggle('on', document.fullscreenElement === root); });
    function anims() {
      var list = mv.availableAnimations || [];
      if (!bAnim.hidden || !list.length) return;
      bAnim.hidden = false;
      var i = -1;
      if (list.length === 1) bAnim.querySelector('span').textContent = 'Анимация';
      bAnim.addEventListener('click', function () {
        // по кругу: первая анимация → вторая → … → стоп
        i = i + 1 >= list.length ? -1 : i + 1;
        if (i < 0) { mv.pause(); bAnim.classList.remove('on'); bAnim.querySelector('span').textContent = 'Анимация'; return; }
        mv.animationName = list[i]; mv.play({repetitions: Infinity});
        bAnim.classList.add('on');
        bAnim.querySelector('span').textContent = list.length > 1 ? (list[i] + ' (' + (i + 1) + '/' + list.length + ')') : 'Стоп';
      });
    }
    mv.addEventListener('load', anims);
    if (mv.loaded) anims();
    mv.addEventListener('error', function () { if (err) err.hidden = false; });
    ['pointerdown', 'wheel', 'touchstart'].forEach(function (ev) {
      mv.addEventListener(ev, function () { root.classList.add('touched'); }, {passive: true, once: true});
    });
    document.addEventListener('keydown', function (e) {
      var t = e.target;
      if (e.ctrlKey || e.metaKey || e.altKey || (t && (t.isContentEditable || /^(INPUT|TEXTAREA|SELECT|BUTTON)$/.test(t.tagName)))) return;
      if (e.key === ' ') { e.preventDefault(); setSpin(!spinning); }
      else if (e.key === 'f' || e.key === 'F' || e.key === 'а' || e.key === 'А') bFull.click();
      else {
        var nav = root.querySelector('[data-key="' + e.key + '"]');
        if (nav) location.href = nav.href;
      }
    });
  }

  function init() {
    document.querySelectorAll('.m3-stage model-viewer').forEach(prep);
    document.querySelectorAll('[data-m3-show]').forEach(show);
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();
})();
