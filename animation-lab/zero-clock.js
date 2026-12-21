/* Часы репетиции нулевой сессии: ползунок «Скорость» (0,5×–4×) ускоряет и замедляет всё сразу — движок записок
   (zero-sim.js) и настоящие сцены сайта на экране (записки, комната, карточки), не трогая их код.

   LabClock.now()  — время репетиции в мс (как Date.now), идёт со скоростью k; им живёт движок на странице пульта.
   LabClock.set(k) — новая скорость: время не прыгает, меняется только его ход.
   На странице экрана (<script src="zero-clock.js" data-install>) часы подменяют и само время окна: таймеры,
   performance.now, Date.now и кадры анимации идут в k раз быстрее, а CSS-анимации и переходы получают playbackRate = k.
   Звуки сцен играют как есть: их длительность скорость не меняет. */
(function () {
  'use strict';
  const w = window, perf = performance.now.bind(performance), date = Date.now;
  const offset = date() - perf();
  let k = 1, real0 = perf(), virt0 = real0, dirty = false;
  const vperf = () => virt0 + (perf() - real0) * k;

  const clock = {
    now: () => Math.round(offset + vperf()),
    speed: () => k,
    set(next) {
      const v = Math.max(.25, Math.min(4, Number(next) || 1));
      if (v === k) return;
      virt0 = vperf(); real0 = perf(); k = v; dirty = true;
    }
  };
  w.LabClock = clock;

  const me = document.currentScript;
  if (!me || !me.hasAttribute('data-install')) return;

  // время окна: всё, что сцены меряют и ждут, идёт со скоростью репетиции
  const timeout = w.setTimeout.bind(w), interval = w.setInterval.bind(w), frame = w.requestAnimationFrame.bind(w);
  performance.now = vperf;
  Date.now = clock.now;
  w.setTimeout = (fn, ms, ...rest) => timeout(fn, Math.max(0, (Number(ms) || 0) / k), ...rest);
  w.setInterval = (fn, ms, ...rest) => interval(fn, Math.max(0, (Number(ms) || 0) / k), ...rest);
  w.requestAnimationFrame = fn => frame(() => fn(vperf()));

  // CSS-анимации и переходы появляются и пропадают с классами: каждый кадр новые получают ход часов
  const pace = () => {
    if (k !== 1 || dirty) {
      for (const a of document.getAnimations()) if (a.playbackRate !== k) a.playbackRate = k;
      dirty = false;
    }
    frame(pace);
  };
  frame(pace);
})();
