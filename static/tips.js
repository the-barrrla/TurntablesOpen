/* Быстрые подсказки вместо системного title (он появляется через секунду и не работает на телефоне).
   data-tip="Главное|пояснение мелко" — текст подсказки;
   data-tip-hidden — у «+N»: список скрытых соседей с классом .mt-x (их значок и data-tip).
   Мышь — наведение, клавиатура — фокус. На касание: отдельный элемент — нажатие,
   элемент внутри кнопки или ссылки (например, уровень на плитке героя) — долгое нажатие, чтобы не открыть саму плитку. */
(function () {
  'use strict';
  var SEL = '[data-tip],[data-tip-hidden],[data-tip-card]';
  var pop = null, cur = null, timer = null, press = null, eatClick = false;

  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]; }); }
  function line(text) { var p = String(text).split('|'); return esc(p[0]) + (p[1] ? '<small>' + esc(p[1]) + '</small>' : ''); }

  function content(el) {
    if (el.hasAttribute('data-tip-card')) {          // карточка-превью: готовая разметка внутри элемента (.tip-card-src)
      var src = el.querySelector('.tip-card-src'); return src ? src.innerHTML : '';
    }
    if (el.hasAttribute('data-tip-hidden')) {
      var box = el.parentElement, items = box ? box.querySelectorAll('.mt-x') : [];
      var h = '<span class="tip-h">Ещё ' + items.length + '</span><ul>';
      Array.prototype.forEach.call(items, function (it) {
        var svg = it.querySelector('svg'), p = (it.getAttribute('data-tip') || it.textContent).split('|');
        h += '<li style="color:' + getComputedStyle(it).color + '">' + (svg ? svg.outerHTML : '<span>' + esc(it.textContent) + '</span>') +
          '<span>' + esc(p[0]) + '</span>' + (p[1] ? '<em>' + esc(p[1]) + '</em>' : '') + '</li>';
      });
      return h + '</ul>';
    }
    return line(el.getAttribute('data-tip'));
  }

  function show(el) {
    hide();
    cur = el; pop = document.createElement('div'); pop.className = 'tip-pop' + (el.hasAttribute('data-tip-card') ? ' tip-card' : ''); pop.setAttribute('role', 'tooltip');
    if (el.hasAttribute('data-tip-card')) pop.style.cssText = el.getAttribute('style') || '';
    pop.innerHTML = content(el); document.body.appendChild(pop);
    // пункт меню, поднятого в верхний слой (static/menu-float.js), или элемент в окне поверх страницы (showModal):
    // подсказка — тоже в верхний слой, иначе меню или окно её накроет
    if (pop.showPopover && inTopLayer(el)) {
      pop.classList.add('dd-float'); pop.setAttribute('popover', 'manual');
      try { pop.showPopover(); } catch (e) { pop.removeAttribute('popover'); }
    }
    var r = el.getBoundingClientRect(), w = pop.offsetWidth, h = pop.offsetHeight;
    var x = Math.max(8, Math.min(innerWidth - w - 8, r.left + r.width / 2 - w / 2));
    var y;
    if (el.hasAttribute('data-tip-card') || el.hasAttribute('data-tip-below')) {   // превью (статьи вики) — под строкой, вверх только если внизу не помещается
      y = r.bottom + 8; if (y + h > innerHeight - 8 && r.top - h - 8 >= 8) y = r.top - h - 8;
    } else { y = r.top - h - 8; if (y < 8) y = r.bottom + 8; }
    pop.style.setProperty('--tx', x + 'px'); pop.style.setProperty('--ty', y + 'px');
    pop.style.transform = 'translate(' + x + 'px,' + y + 'px)';
  }
  function inTopLayer(el) {
    if (el.closest(':popover-open')) return true;
    try { return !!el.closest('dialog:modal'); } catch (e) { return false; }   // старые браузеры не знают :modal
  }
  function hide() { clearTimeout(timer); if (pop) pop.remove(); pop = null; cur = null; }
  function insideControl(el) { return !!el.closest('a, button, summary, label'); }   // сам элемент или его родитель нажимается — подсказка по долгому нажатию

  // мышь
  document.addEventListener('pointerover', function (e) {
    if (e.pointerType === 'touch' || e.pointerType === 'pen') return;
    var el = e.target.closest && e.target.closest(SEL); if (!el || el === cur) return;
    clearTimeout(timer); timer = setTimeout(function () { show(el); }, 80);
  });
  document.addEventListener('pointerout', function (e) {
    if (e.pointerType === 'touch' || e.pointerType === 'pen') return;
    var el = e.target.closest && e.target.closest(SEL); if (!el) return;
    if (e.relatedTarget && el.contains(e.relatedTarget)) return;
    clearTimeout(timer); if (cur === el) hide();
  });
  // касание
  var lastType = 'mouse';
  document.addEventListener('pointerdown', function (e) {
    lastType = e.pointerType || 'mouse';
    if (e.pointerType === 'mouse') return;
    var el = e.target.closest && e.target.closest(SEL);
    if (!el) { if (pop && !(e.target.closest && e.target.closest('.tip-pop'))) hide(); return; }
    if (insideControl(el)) {
      press = setTimeout(function () { press = null; eatClick = true; show(el); if (navigator.vibrate) try { navigator.vibrate(10); } catch (x) { /* ничего */ } }, 450);
    }
  }, {passive: true});
  ['pointerup', 'pointercancel', 'pointermove'].forEach(function (ev) {
    document.addEventListener(ev, function (e) {
      if (e.pointerType === 'mouse' || !press) return;
      if (ev === 'pointermove' && Math.abs(e.movementX || 0) + Math.abs(e.movementY || 0) < 4) return;
      clearTimeout(press); press = null;
    }, {passive: true});
  });
  document.addEventListener('click', function (e) {
    if (eatClick) { eatClick = false; e.preventDefault(); e.stopPropagation(); return; }
    var el = e.target.closest && e.target.closest(SEL);
    if (!el || insideControl(el) || (lastType !== 'touch' && lastType !== 'pen')) return;
    if (cur === el) hide(); else show(el);
  }, true);
  document.addEventListener('contextmenu', function (e) { if (cur && e.target.closest && e.target.closest(SEL)) e.preventDefault(); });
  // клавиатура
  document.addEventListener('focusin', function (e) { var el = e.target.closest && e.target.closest(SEL); if (el && el.matches(':focus-visible')) show(el); });
  document.addEventListener('focusout', function () { if (cur) hide(); });
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape') hide(); });
  window.addEventListener('scroll', hide, {passive: true, capture: true});
  document.addEventListener('live:refreshed', hide);
})();
