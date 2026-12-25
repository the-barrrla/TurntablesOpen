/* Раскрытый герой на планшетах игроков (turntables/hero_cards.py → /live → hero_cards; стили — static/hero-reveal.css,
   стороны карточки — static/hero-cards.js и static/hero-cards.css).

   reveal — Мастер показал героя столу: карточка на весь экран. Сама она не закрывается: её рассматривают и читают,
            закрывает игрок. На карточке портрет, имя, раса, класс и описание внешности — ни характеристик, ни заклинаний.
   fight  — героя раскрыл бой: короткая строка «В бою раскрыт: …»; карточку можно открыть из неё. Строка ждёт,
            пока уйдёт заставка боя и бросок инициативы: под ними её не видно.
   Каждое событие устройство показывает один раз (localStorage). Окно стоит в общей очереди слоёв (static/layers.js). */
(() => {
  'use strict';
  const F = window.HeroCardFaces, LY = window.Layers;
  if (!F) return;
  const mem = new Set();
  const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
  const seen = key => { if (mem.has(key)) return true; try { return !!localStorage.getItem('seen:hero:' + key); } catch { return false; } };
  const mark = key => { mem.add(key); try { localStorage.setItem('seen:hero:' + key, '1'); } catch { /* без памяти */ } };
  const reduced = () => matchMedia('(prefers-reduced-motion: reduce)').matches;
  const sound = kind => { if (window.FX && FX.h) FX.h.sound(kind); };
  let queue = [], notes = [], shown = null;

  function close() {
    if (!shown) return;
    const it = shown;
    shown = null;
    mark(it.key);
    it.el.classList.add('out');
    setTimeout(() => it.el.remove(), 320);
    document.removeEventListener('keydown', onKey);
    if (it.focus && it.focus.isConnected) it.focus.focus();
    if (LY) LY.hide('hero');
    pump();
  }
  function onKey(e) { if (e.key === 'Escape') close(); }

  function show(it) {
    const h = it.hero, el = document.createElement('div');
    const head = it.mine ? 'Вашего героя узнал стол' : it.kind === 'fight' ? 'Бой раскрыл героя' : 'Мастер показал героя';
    el.className = 'hr-overlay';
    el.setAttribute('role', 'dialog'); el.setAttribute('aria-modal', 'true'); el.setAttribute('aria-label', head + ': ' + h.name);
    el.innerHTML = '<div class="hr-stage"><p class="hr-kicker">' + esc(head) + '</p>' +
      '<div class="hr-cardbox"><div class="hc-card"><div class="hc-flip"><div class="hc-side hc-a">' + F.back(it.sign, it.back) + '</div>' +
      '<div class="hc-side hc-b">' + F.hero(h) + '</div></div></div></div>' +
      (h.text ? '<div class="hr-text" tabindex="0">' + esc(h.text).split(/\n{2,}/).map(p => '<p>' + p.replace(/\n/g, '<br>') + '</p>').join('') + '</div>' : '') +
      '<div class="hr-foot"><button type="button" class="btn hr-close">Закрыть</button></div></div>';
    document.body.append(el);
    shown = {key: it.key, el, focus: document.activeElement};
    const flip = el.querySelector('.hc-flip'), lit = [el.querySelector('.hr-stage'), el.querySelector('.hc-card')];
    const open = how => { flip.classList.add(how); lit.forEach(x => x.classList.add('is-shown')); sound('card-flip-rare'); };
    if (reduced()) open('is-open');
    else setTimeout(() => { if (el.isConnected) open('is-turning'); }, 520);
    el.querySelector('.hr-close').addEventListener('click', close);
    el.querySelector('.hr-close').focus({preventScroll: true});
    document.addEventListener('keydown', onKey);
    if (LY) LY.show('hero', {el, label: 'раскрытый герой'});
  }

  function pump() {
    if (shown || !queue.length) return;
    if (LY && (!LY.may('hero') || LY.dialog())) { LY.wait('hero', 'раскрытый герой'); return; }
    show(queue.shift());
  }

  // бой: короткая строка в углу; «Открыть» — та же карточка
  function toast(it) {
    const stack = document.getElementById('toasts');
    if (!stack) return;
    const el = document.createElement('div');
    el.className = 'toast hr-toast'; el.setAttribute('role', 'status');
    el.innerHTML = '<div class="toast-text">' + (it.mine ? 'Бой раскрыл вашего героя: ' : 'В бою раскрыт: ') + '<b>' + esc(it.hero.name) + '</b></div>' +
      '<button type="button" class="toast-link hr-toast-open">Открыть карточку</button><button type="button" class="toast-x" title="Закрыть" aria-label="Закрыть">×</button>';
    const gone = () => el.remove();
    el.querySelector('.toast-x').addEventListener('click', gone);
    el.querySelector('.hr-toast-open').addEventListener('click', () => { gone(); queue.unshift(it); pump(); });
    setTimeout(gone, 20000);
    stack.append(el);
  }

  // заставка на весь экран (бой, вступление, свой бросок) закрывает угол со строками
  function covered() {
    if (!LY) return false;
    const top = LY.top();
    return !!top && (LY.PRIO[top] || 0) >= LY.PRIO.intro;
  }
  function tell() {
    if (!notes.length || covered()) return;
    notes.splice(0).forEach(it => { mark(it.key); toast(it); });
  }

  function update(list) {
    for (const it of list || []) {
      if (seen(it.key) || queue.concat(notes).some(x => x.key === it.key) || (shown && shown.key === it.key)) continue;
      (it.kind === 'fight' ? notes : queue).push(it);
    }
    tell();
    pump();
  }

  document.addEventListener('live-data', e => update(e.detail && e.detail.hero_cards));
  document.addEventListener('layers:free', () => { tell(); pump(); });
  window.HeroReveal = {update};
})();
