/* Карточки героев на телевизоре (turntables/hero_cards.py → /tv/state → cards; стили — static/hero-cards.css).

   Герой встал в отряд (join): карточка рубашкой вверх вылетает в центр, переворачивается, четыре секунды лежит лицом
   и улетает в свою ячейку отряда. Открытый герой — портрет, имя, раса и класс; при загадке — «?».
   Героя раскрыли (reveal — «Показать столу», fight — бой): карточка с «?» вылетает из ячейки, переворачивается героем
   и возвращается; серая строка в отряде наполняется цветом.

   Сцена стоит в общей очереди заставок (static/fx.js): «Бой!» ждёт, пока карточки долетят. Пока карточка не прилетела,
   её ячейка в отряде пуста (вошедший) или остаётся «?» (раскрытый) — экран не выдаёт героя раньше карточки.
   Экран перерисовывается целиком (static/tv.js), поэтому метки ячеек ставит dress() после каждой перерисовки. */
(() => {
  'use strict';
  const FX = window.FX;
  if (!FX || !FX.SCENES || !FX.h) return;
  const H = FX.h, esc = H.esc;
  const T = {in: 900, rest: 250, flip: 700, hold: 4000, out: 650};      // вместе — CARD_MS в turntables/hero_cards.py
  const seen = new Set();         // карточки, которые уже ушли в очередь; между перезагрузками экрана их помнит localStorage
  const played = key => { try { return !!localStorage.getItem('tv:hc:' + key); } catch { return false; } };
  const remember = key => { seen.add(key); try { localStorage.setItem('tv:hc:' + key, '1'); } catch { /* без памяти */ } };
  const marks = new Map();        // ключ карточки → {card, mode}: await — ячейка пуста, masked — на ней «?»
  const wait = t => new Promise(done => setTimeout(done, t));

  const cellOf = c => (c.veil && document.querySelector('.tv-hero[data-veil="' + c.veil + '"]')) ||
    (c.cell && document.querySelector('.tv-hero[data-fx-key="' + c.cell + '"]')) || null;
  const rectOf = el => { const r = el && el.getBoundingClientRect(); return r && r.width > 2 && r.height > 2 ? r : null; };

  /** Метки на ячейках отряда: какие ещё ждут свою карточку. */
  function dress() {
    marks.forEach(m => {
      const el = cellOf(m.card);
      if (el) el.classList.add(m.mode === 'await' ? 'hc-await' : 'hc-masked');
    });
  }

  function landed(c) {
    const m = marks.get(c.key), el = cellOf(c);
    marks.delete(c.key);
    if (!m || !el) return;
    el.classList.remove('hc-await', 'hc-masked');
    el.classList.add(m.mode === 'await' ? 'hc-pop' : 'hc-fill');
    setTimeout(() => el.classList.remove('hc-pop', 'hc-fill'), 2600);
  }

  /* ---------- стороны карточки ---------- */
  // Рубашка кампании (id — turntables/session_zero.py, BACKS): «Решётка» нарисована стилями, остальные — картинкой static/backs/<id>.svg,
  // и знак кампании лежит на них в двух медальонах, сверху и снизу.
  const HERE = document.currentScript ? document.currentScript.src : '';
  const back = (sign, id) => /^[a-z]+$/.test(id || '') && id !== 'lattice' && HERE
    ? '<div class="hc-back is-art"><img src="' + esc(new URL('backs/' + id + '.svg', HERE).href) + '" alt=""><span class="hc-sign">' + (sign || '') + '</span><span class="hc-sign is-low">' + (sign || '') + '</span></div>'
    : '<div class="hc-back"><i class="hc-rim"></i><i class="hc-rings"></i><span class="hc-sign">' + (sign || '') + '</span></div>';
  const unknown = () => '<div class="hc-face hc-unknown"><i class="hc-rim"></i><div class="hc-art"><b>?</b></div>' +
    '<div class="hc-text"><b class="hc-name">???</b><span class="hc-race">Неизвестный герой</span></div></div>';
  function hero(h) {
    const long = (h.name || '').length > 18 ? ' is-long' : '';
    return '<div class="hc-face"><i class="hc-rim"></i><div class="hc-art">' + (h.img ? '<img src="' + esc(h.img) + '" alt="">' : '<b>' + esc(h.letter || '?') + '</b>') + '</div>' +
      '<div class="hc-text"><b class="hc-name' + long + '">' + esc(h.name) + '</b>' + (h.race ? '<span class="hc-race">' + esc(h.race) + '</span>' : '') +
      (h.cls ? '<span class="hc-cls">' + esc(h.cls) + '</span>' : '') + '</div></div>';
  }
  window.HeroCardFaces = {back, unknown, hero};        // те же стороны — у карточки на планшете (static/hero-reveal.js)

  // откуда карточка вылетает и куда садится: её место в центре → ячейка отряда
  function toCell(card, cell) {
    const a = rectOf(card), b = rectOf(cell);
    if (!a || !b) return null;
    const s = Math.max(.08, Math.min(.6, b.height / a.height));
    return 'translate(' + (b.left + b.width / 2 - a.left - a.width / 2).toFixed(1) + 'px,' + (b.top + b.height / 2 - a.top - a.height / 2).toFixed(1) + 'px) scale(' + s.toFixed(3) + ')';
  }

  async function play(stage, dim, c, sign, look) {
    const reveal = c.kind !== 'join', quiet = H.reduced(), ms = H.ms;
    const card = document.createElement('div');
    card.className = 'hc-card' + (reveal ? ' is-reveal' : '') + (c.hero ? '' : ' is-veiled');
    card.innerHTML = '<div class="hc-flip"><div class="hc-side hc-a">' + (reveal ? unknown() : back(sign, look)) + '</div>' +
      '<div class="hc-side hc-b">' + (c.hero ? hero(c.hero) : unknown()) + '</div></div>';
    stage.append(card);
    const flip = card.firstChild;
    dim.classList.add('on');
    if (quiet) {          // без полётов и переворота: карточка просто появляется лицом
      flip.classList.add('is-open');
      card.animate([{opacity: 0}, {opacity: 1}], {duration: 200, fill: 'both'});
      H.sound(c.hero ? 'card-flip-rare' : 'card-flip-common');
      await wait(T.hold);
      dim.classList.remove('on');
      card.animate([{opacity: 1}, {opacity: 0}], {duration: 200, fill: 'both'});
      await wait(200);
    } else {
      const from = (reveal && toCell(card, cellOf(c))) || 'translate(0, 78vh) rotate(-7deg) scale(.55)';
      card.animate([{transform: from, opacity: reveal ? 1 : 0}, {opacity: 1, offset: .25}, {transform: 'none', opacity: 1}],
                   {duration: ms(T.in), easing: 'cubic-bezier(.2, .8, .2, 1)', fill: 'both'});
      await wait(ms(T.in + T.rest));
      H.sound(c.hero ? 'card-flip-rare' : 'card-flip-common');
      flip.animate([{transform: 'rotateY(0deg)'}, {transform: 'translateY(-3%) rotateY(90deg) scale(1.06)', offset: .5}, {transform: 'rotateY(180deg)'}],
                   {duration: ms(T.flip), easing: 'cubic-bezier(.4, 0, .2, 1)', fill: 'forwards'});
      card.classList.add('is-shown');
      await wait(ms(T.flip + T.hold));
      dim.classList.remove('on');           // зал светлеет: видно, куда карточка садится
      const to = toCell(card, cellOf(c)) || 'translate(0, 70vh) scale(.4)';
      card.animate([{transform: 'none', opacity: 1}, {transform: to, opacity: 1, offset: .82}, {transform: to, opacity: 0}],
                   {duration: ms(T.out), easing: 'cubic-bezier(.5, 0, .5, 1)', fill: 'forwards'});
      await wait(ms(T.out));
    }
    card.remove();
    landed(c);
  }

  async function run(el, d) {
    const stage = el.querySelector('.hc-stage'), dim = el.querySelector('.hc-dim');
    for (const c of d.cards) {
      if (!el.isConnected) break;
      await play(stage, dim, c, d.sign, d.back);
    }
    d.cards.forEach(landed);        // сцену оборвали — ячейки всё равно открываются
  }

  FX.SCENES['hero-cards'] = {hold: true, build() {
    return {cls: 'fxs-hc', html: '<div class="hc-dim"></div><div class="hc-stage"></div>'};
  }, bind(el, end, d) { run(el, d).then(end, end); }};

  window.HeroCards = {
    /** Карточки из опроса телевизора. roomUp — комната создания героев ещё на экране: вошедшие ждут её финала.
        Возвращает true, если на экран ушла новая сцена. */
    tv(pack, roomUp) {
      const list = (pack && pack.list) || [], served = new Set(list.map(c => c.key));
      marks.forEach((m, key) => { if (!seen.has(key) && !served.has(key)) landed(m.card); });      // ждала комнату, но событие устарело
      const fresh = list.filter(c => !seen.has(c.key) && !played(c.key));
      if (!fresh.length) return false;
      fresh.forEach(c => { if (!marks.has(c.key)) marks.set(c.key, {card: c, mode: c.kind === 'join' ? 'await' : 'masked'}); });
      dress();
      const now = fresh.filter(c => !(roomUp && c.kind === 'join'));
      if (!now.length) return false;
      now.forEach(c => remember(c.key));
      const calm = !!(window.Calm && Calm.on()), shown = calm ? now.filter(c => c.kind === 'reveal') : now;
      if (calm) {                   // тихая сессия: карточку летит только тот, кого Мастер показывает столу сам; о прочих — сообщение
        for (const kind of ['join', 'fight']) {
          const some = now.filter(c => c.kind === kind);
          if (some.length) FX.scene('hero-cards', {cards: some});
          some.forEach(landed);
        }
      }
      if (shown.length) FX.scene('hero-cards', {cards: shown, sign: pack.sign, back: pack.back, force: calm});
      return true;
    },
    dress
  };
})();
