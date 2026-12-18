/* Экран телевизора в репетиции нулевой сессии (zero-screen.html). Делает то же, что static/tv.js на настоящем экране:
   рисует строку отряда, отдаёт состояние сценам сайта (ZeroTV → записки и комната, HeroCards → карточки) и включает звук.
   Состояние присылает страница репетиции (zero-lab.js): ZeroScreen.update({title, tv, cards, party}). */
(() => {
  'use strict';
  const FX = window.FX;
  const byId = id => document.getElementById(id);
  const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
  let drawn = '', soundOn = false, actx = null, room = null;

  /* ---------- звук: как на телевизоре — рецепты сайта (FX.TUNES) через свой AudioContext ---------- */
  function audio() {
    if (!actx) { const A = window.AudioContext || window.webkitAudioContext; if (A) try { actx = new A(); } catch { actx = null; } }
    return actx;
  }
  if (FX) {
    FX.bigScreen = true;
    FX.onSound = (kind, tier) => {
      const fn = FX.TUNES && FX.TUNES[kind];
      if (!soundOn || !actx || actx.state !== 'running' || !fn) return;
      try { fn(actx, tier); } catch { /* без звука */ }
    };
  }
  // Комната включает свой звук сама (static/zero-room.js); в репетиции его слушается общий флажок «Звук».
  if (window.RitualScene) {
    const turn = RitualScene.prototype.setSound;
    RitualScene.prototype.setSound = function (on) { room = this; return turn.call(this, !!on && soundOn); };
    RitualScene.prototype.labSound = function () { return turn.call(this, soundOn); };
  }

  /* ---------- экран «Отряд» ---------- */
  const hero = h => '<article class="tv-hero status-alive" data-fx-key="tv-pc-' + h.id + '">' +
    '<span class="tv-av-wrap"><div class="tv-avatar pm-' + (h.id % 40) + '">' + esc(h.letter) + '</div></span><div class="tv-hero-body">' +
    '<div class="tv-hero-name">' + esc(h.name) + '</div><div class="tv-hero-sub muted">' + esc([h.race, (h.cls ? h.cls + ' ' : '') + '1 ур.'].filter(Boolean).join(' · ')) + '</div>' +
    '<div class="tv-hp"><span class="hpbar"><span style="width: 100%"></span></span> <b>10</b><span class="muted">/10</span></div></div></article>';
  const veiled = q => '<article class="tv-hero tv-veiled" data-veil="' + esc(q.key) + '" aria-label="Неизвестный герой">' +
    '<span class="tv-av-wrap"><span class="tv-avatar" aria-hidden="true">?</span></span><div class="tv-hero-body">' +
    '<div class="tv-hero-name">???</div><div class="tv-hero-sub muted">Ещё не раскрыт</div></div></article>';

  // размер ячеек отряда — тем же расчётом, что fitHeroes в static/tv.js (спокойный экран: ни боя, ни сцены)
  function fit() {
    const box = byId('heroes'), cards = box.querySelectorAll('.tv-hero'), n = cards.length;
    const w = box.clientWidth, h = box.clientHeight;
    if (!n || !w || !h) return;
    let best = {cols: 1, factor: .5, score: -1};
    for (let cols = 1; cols <= Math.min(n, 8); cols++) {
      const rows = Math.ceil(n / cols), factor = Math.min(1.7, (w - (cols - 1) * 8) / cols / 250, (h - (rows - 1) * 8) / rows / 135);
      if (factor > best.score + .01 || (Math.abs(factor - best.score) <= .01 && cols > best.cols)) best = {cols, factor: Math.max(.2, factor), score: factor};
    }
    box.style.setProperty('--party-cols', best.cols);
    let factor = best.factor;
    box.style.setProperty('--hero-factor', factor.toFixed(2));
    while (factor > .2 && Array.from(cards).some(c => c.scrollHeight > c.clientHeight + 2 || c.scrollWidth > c.clientWidth + 2)) {
      factor = Math.max(.2, factor * .9);
      box.style.setProperty('--hero-factor', factor.toFixed(2));
    }
  }
  window.addEventListener('resize', fit);

  function party(p) {
    const html = p.heroes.map(hero).join('') + p.mystery.map(veiled).join('') ||
      '<p class="tv-muted">' + window.ic('u-shield') + ' В отряде пока никого.</p>';
    if (html === drawn) return;
    drawn = html;
    byId('heroes').innerHTML = html;
    fit();
    if (window.HeroCards) HeroCards.dress();          // ячейки, чьи карточки ещё не прилетели
  }

  function clock() {
    const d = new Date();
    byId('clock').textContent = String(d.getHours()).padStart(2, '0') + ':' + String(d.getMinutes()).padStart(2, '0');
  }
  byId('feed-title').innerHTML = window.ic('u-scroll') + ' События';
  clock();
  setInterval(clock, 20000);

  window.ZeroScreen = {
    ready: !!(FX && window.ZeroTV && window.HeroCards && window.ZeroRoom),

    /** Один «опрос»: то же, что телевизор получает в /tv/state (zero и cards) и рисует в «Отряде». */
    update(s) {
      byId('where').textContent = s.title || '';
      party(s.party || {heroes: [], mystery: []});
      const up = !!(window.ZeroTV && ZeroTV.update(s.tv || null));
      if (window.HeroCards) HeroCards.tv(s.cards || null, up);
      return up;
    },

    /** Флажок «Звук». Первый раз зовётся по нажатию в репетиции: браузер разрешает звук только после жеста. */
    sound(on) {
      soundOn = !!on;
      if (soundOn) { const a = audio(); if (a && a.state !== 'running') a.resume().catch(() => {}); }
      if (room && !room.destroyed) room.labSound().catch(() => {});
    },

    /** Начать заново: сцены сняты с экрана, сыгранные карточки прошлых прогонов забыты. */
    clear() {
      if (window.ZeroTV) ZeroTV.update(null);
      if (FX && FX.skip) FX.skip();                   // карточки, что ещё летят
      drawn = '';
      byId('heroes').innerHTML = '';
      try {
        Object.keys(localStorage).filter(k => k.indexOf('tv:hc:lab') === 0).forEach(k => localStorage.removeItem(k));
      } catch { /* без памяти */ }
    }
  };
})();
