/* Планшет игрока в репетиции ритуала: ritual.html показывает ritual-tablet.html в рамке телефона рядом с телевизором.
   Здесь только то, что на сайте даёт сервер: место игрока, имя, заставка, знак, кто уже вошёл. Рисуют и звучат настоящие
   static/ritual-touch.js и предметы заставок static/ritual-touch-<заставка>.js.
   Касание не уходит на сервер: репетиция узнаёт о нём сообщением («touch») и впускает игрока на своей сцене, как сайт
   впускает его на телевизоре. После касания экран остаётся у этого игрока (data-stay), а у уже вошедшего сразу открывается
   в состоянии «после касания» (done=1, data-done) — и в обоих случаях видит, кто ещё вошёл.
   Адрес: ritual-tablet.html?intro=&seat=&count=&sign=&def=&name=&camp=&joined=&done=&quiet=&reduced= */
(function () {
  'use strict';
  const ask = new URLSearchParams(location.search);
  const count = Math.min(8, Math.max(3, Number(ask.get('count')) || 5)), seat = Math.min(count - 1, Math.max(0, Number(ask.get('seat')) || 0));
  const box = document.getElementById('touch'), name = ask.get('name') || 'Саша';
  Object.assign(box.dataset, {count: String(count), star: String(seat), sign: ask.get('sign') || '', signDef: ask.get('def') || '', intro: ask.get('intro') || '',
    stay: '1', done: ask.get('done') === '1' ? '1' : ''});
  document.body.dataset.quiet = ask.get('quiet') === '1' ? '1' : '0';
  box.querySelector('.touch-camp').textContent = ask.get('camp') || 'ШТРИХ';
  box.querySelector('.touch-name').textContent = name;
  box.querySelector('.touch-star').setAttribute('aria-label', `Это я, ${name}: зажечь мою звезду`);
  box.querySelector('.touch-out').addEventListener('submit', event => event.preventDefault());      // «Выйти» здесь некуда

  // «Уменьшить движение» репетиции — как системная настройка на телефоне игрока
  if (ask.has('reduced')) {
    const real = window.matchMedia.bind(window), on = ask.get('reduced') === '1';
    window.matchMedia = query => /prefers-reduced-motion/.test(query)
      ? {matches: on, media: query, addEventListener() {}, removeEventListener() {}, addListener() {}, removeListener() {}}
      : real(query);
  }

  // кто уже вошёл: сначала из адреса, дальше репетиция присылает сама — чужие предметы зажигаются, как на сайте
  const joined = new Set((ask.get('joined') || '').split(',').filter(Boolean).map(Number));
  addEventListener('message', event => {
    if (event.source !== parent || !event.data || !Array.isArray(event.data.ritualJoined)) return;
    joined.clear(); event.data.ritualJoined.forEach(i => joined.add(i));
  });
  const tell = what => { if (parent !== window) parent.postMessage({ritualTablet: what, seat}, '*'); };

  // вместо сервера: состояние сбора (/ritual/state) и отметка касания (POST на адрес страницы)
  const real = window.fetch ? window.fetch.bind(window) : null;
  window.fetch = async (url, options = {}) => {
    if (options.method === 'POST') {
      tell('touch');
      return {ok: true, url: location.pathname + location.search};
    }
    if (String(url).endsWith('/ritual/state')) {
      const players = Array.from({length: count}, (_, i) => ({joined: i !== seat && joined.has(i), stage: i === seat ? 'absent' : 'here'}));
      return {ok: true, redirected: false, url: String(url), json: async () => ({phase: 'gather', players})};
    }
    return real(url, options);
  };
})();
