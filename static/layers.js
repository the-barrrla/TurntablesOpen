/* Менеджер слоёв: окна и плашки не перекрывают друг друга.

   В каждый момент на экране одно важное окно, остальные ждут своей очереди; внизу окна — строка «Ещё 2 ждут: …».
   Порядок (от главного): бросок, концентрация, «Ваш ход!», реакция и своя проверка → заставки → вступление сессии →
   тайное послание → раскрытый герой → материал Мастера → итог повышения и другие уведомления → делёж добычи → решение Мастера →
   туториал → подсказки «?».

   Как пользоваться (live.js, fx.js, loot-deal.js):
     Layers.may(вид)            — можно ли показать окно сейчас (не открыто ли что-то не менее важное, не идёт ли заставка);
     Layers.show(вид, {...})    — окно открылось: менее важные уступают место (yield) и потом возвращаются сами (resume);
     Layers.want(вид, {...})    — показать, если можно; иначе окно ждёт (с resume — вернётся само, без — его покажут снова);
     Layers.hide(вид)           — окно закрылось: ждущие получают событие «layers:free», уступившие возвращаются;
     Layers.wait(вид, подпись)  — показать нельзя: окно ждёт и попадает в строку «Ещё N ждут».
   Заставка (hold) короткая — её не обрывают: остальные ждут, пока она доиграет.

   Здесь же — постоянные зоны: тосты одной колонкой поверх всего (не больше трёх, одинаковые склеиваются «×3», остальные — «и ещё N»;
   пока открыто окно броска, уведомления от других ждут — иначе на телефоне они закрывают его заголовок),
   нижний левый угол для значков (свёрнутый материал) и высота нижней панели телефона (--ly-bottom), над которой
   стоят «Ваш ход!», «Нет связи» и карточка туториала. Стили — static/layers.css. */
(function () {
  'use strict';
  if (window.Layers && window.Layers.version) return;
  var L = window.Layers = {version: 1};
  var doc = document, root = doc.documentElement;

  var PRIO = {own: 100, roll: 100, scene: 90, intro: 85, message: 70, hero: 66, handout: 65, notice: 60, deal: 50, decision: 45, tutorial: 20, tip: 10};
  var NAME = {own: 'бросок', roll: 'бросок', scene: 'заставка', intro: 'вступление', message: 'тайное послание', hero: 'раскрытый герой', handout: 'материал',
              notice: 'уведомление', deal: 'делёж добычи', decision: 'решение Мастера', tutorial: 'туториал'};
  var MODAL = 45;          // окна от этого приоритета — «важные»: туториал и подсказки уступают им место
  var WAIT_TTL = 5000;     // ожидание без подтверждения (опрос каждые 1,5 с) забывается
  var open = {}, held = {}, waiting = {}, probes = {};
  L.PRIO = PRIO; L.NAME = NAME; L.MODAL = MODAL;

  function prio(k) { return PRIO[k] || 0; }
  function clock() { return Date.now(); }
  function label(k, o) { return (o && o.label) || NAME[k] || k; }
  function alive(o) {
    if (o.alive) { try { return !!o.alive(); } catch (e) { return false; } }
    var el = o.el; if (!el) return true;
    if (!el.isConnected || el.hidden) return false;
    return el.tagName !== 'DIALOG' || el.open;
  }
  // окна, которые сами не сообщают о себе: своя проверка (#roll-modal, static/checks.js), вступление сессии (static/intro.js)
  L.probe = function (kind, test, opts) { probes[kind] = {test: test, hold: !!(opts && opts.hold), el: null}; };
  L.probe('own', function () { var b = doc.getElementById('roll-modal'); return !!(b && !b.hidden); });
  L.probe('intro', function () { var r = doc.querySelector('.intro'); return !!(r && !r.hidden && r.isConnected); });

  function sweep() {        // окно убрали, не сказав об этом, — считаем закрытым
    var gone = false;
    Object.keys(open).forEach(function (k) { if (!alive(open[k])) { delete open[k]; gone = true; } });
    Object.keys(held).forEach(function (k) { var el = held[k].el; if (el && !el.isConnected) { delete held[k]; gone = true; } });
    if (gone) { changed(); settleSoon(); }
  }
  function active() {      // открытые сейчас слои: свои и найденные проверками
    var out = {};
    Object.keys(open).forEach(function (k) { if (alive(open[k])) out[k] = open[k]; });
    Object.keys(probes).forEach(function (k) {
      if (out[k]) return;
      var on = false; try { on = probes[k].test(); } catch (e) { /* ничего */ }
      if (on) out[k] = probes[k];
    });
    return out;
  }
  L.may = function (kind) {
    var p = prio(kind), cur = active(), k;
    for (k in cur) if (k !== kind && (prio(k) >= p || cur[k].hold)) return false;
    for (k in held) if (k !== kind && prio(k) > p) return false;     // уступившее важное окно вернётся раньше
    return true;
  };
  L.top = function () {
    var cur = active(), best = null;
    Object.keys(cur).forEach(function (k) { if (!best || prio(k) > prio(best) || (prio(k) === prio(best) && (cur[k].t || 0) > (cur[best].t || 0))) best = k; });
    return best;
  };
  L.busy = function () { var t = L.top(); return !!t && prio(t) >= MODAL; };
  L.isOpen = function (kind) { return !!active()[kind]; };
  L.isHeld = function (kind) { return !!held[kind]; };

  // открытый поверх страницы чужой <dialog> (окно атаки, настройки …): человек занят им — новые окна подождут
  L.dialog = function () {
    var list = doc.querySelectorAll('dialog[open]');
    for (var i = 0; i < list.length; i++) {
      var d = list[i], modal = true;
      if (d.hasAttribute('data-layer')) continue;
      try { modal = d.matches(':modal'); } catch (e) { /* старый браузер: считаем окном */ }
      if (modal) return d;
    }
    return null;
  };
  // человек набирает текст: заставки и окна не выскакивают посреди фразы
  var lastKey = -Infinity;
  doc.addEventListener('keydown', function () { lastKey = clock(); }, true);
  L.typing = function (inside) {
    var a = doc.activeElement;
    if (!a || a === doc.body || (inside && inside.contains(a))) return false;
    var edit = a.isContentEditable || a.tagName === 'TEXTAREA' ||
      (a.tagName === 'INPUT' && !/^(checkbox|radio|button|submit|reset|range|color|file|image|hidden)$/i.test(a.type || ''));
    if (!edit) return false;
    return clock() - lastKey < 5000 || !!(a.value && String(a.value).trim()) || !!(a.isContentEditable && a.textContent.trim());
  };

  L.show = function (kind, o) {
    o = o || {};
    var p = prio(kind);
    open[kind] = {el: o.el || null, card: o.card || null, yield: o.yield || null, resume: o.resume || null, hold: !!o.hold,
                  alive: o.alive || null, label: o.label || '', t: clock()};
    delete waiting[kind]; delete held[kind];
    Object.keys(open).forEach(function (k) {         // менее важное уступает место
      if (k === kind || prio(k) >= p || !open[k].yield) return;
      var y = open[k]; delete open[k];
      if (y.resume) held[k] = y;
      try { y.yield(); } catch (e) { /* ничего */ }
    });
    if (p >= MODAL) closeHelp(o.el);
    changed();
  };
  L.want = function (kind, o) {
    if (L.may(kind)) { L.show(kind, o); return true; }
    o = o || {};
    if (o.resume) { held[kind] = {el: o.el || null, card: o.card || null, yield: o.yield || null, resume: o.resume, alive: o.alive || null, label: o.label || '', t: clock()}; delete waiting[kind]; changed(); }
    else L.wait(kind, o.label);
    return false;
  };
  L.hide = function (kind) {
    var was = !!open[kind] || !!held[kind];
    delete open[kind]; delete held[kind];
    if (was) { changed(); settleSoon(); }
  };
  L.wait = function (kind, text) {
    var w = waiting[kind];
    if (!w || w.label !== (text || '')) { waiting[kind] = {label: text || '', t: clock()}; paint(); }
    else w.t = clock();
  };
  L.waiting = function () {        // кто ждёт: [{kind, label}], от главного к менее важному
    var t = clock(), out = [], seen = {};
    Object.keys(waiting).forEach(function (k) { if (t - waiting[k].t > WAIT_TTL || open[k]) delete waiting[k]; });
    Object.keys(held).map(function (k) { return [k, held[k]]; }).concat(Object.keys(waiting).map(function (k) { return [k, waiting[k]]; }))
      .sort(function (a, b) { return prio(b[0]) - prio(a[0]); })
      .forEach(function (x) { var n = label(x[0], x[1]); if (!seen[n]) { seen[n] = 1; out.push({kind: x[0], label: n}); } });
    return out;
  };
  L.waitText = function (list, except) {
    var names = list.filter(function (w) { return w.kind !== except; }).map(function (w) { return w.label; });
    if (!names.length) return '';
    return names.length === 1 ? 'Ждёт своей очереди: ' + names[0] : 'Ещё ' + names.length + ' ждут: ' + names.join(', ');
  };

  // окно закрылось: сначала зовём ждущих (пусть займёт место самое важное), потом возвращаем уступивших
  var settleT = 0;
  function settleSoon() { if (!settleT) settleT = setTimeout(settle, 0); }
  function settle() {
    settleT = 0;
    fire('layers:free');
    Object.keys(held).sort(function (a, b) { return prio(b) - prio(a); }).forEach(function (k) {
      var h = held[k]; if (!h || !L.may(k)) return;
      delete held[k];
      h.t = clock(); open[k] = h;
      try { h.resume(); } catch (e) { delete open[k]; }
      changed();
    });
  }
  function fire(name) { try { doc.dispatchEvent(new CustomEvent(name)); } catch (e) { /* старые браузеры */ } }
  function closeHelp(inside) {
    doc.querySelectorAll('.help-pop:not([hidden])').forEach(function (p) {
      if (inside && inside.contains(p)) return;
      p.hidden = true;
      if (p.previousElementSibling) p.previousElementSibling.setAttribute('aria-expanded', 'false');
    });
  }
  var lastSig = '';
  function changed() {
    var top = L.top(), busy = !!top && prio(top) >= MODAL;
    if (doc.body) {
      doc.body.classList.toggle('ly-modal', busy);
      if (top) doc.body.setAttribute('data-ly-top', top); else doc.body.removeAttribute('data-ly-top');
    }
    var sig = (top || '') + '|' + busy;
    if (sig !== lastSig) { lastSig = sig; fire('layers:change'); }
    holdToasts();
    paint();
  }
  // строка «Ещё 2 ждут: тайное послание, итог повышения» внизу открытого окна
  function cardOf(o) {
    if (!o) return null;
    var c = typeof o.card === 'function' ? o.card() : o.card;
    return c && c.isConnected ? c : null;
  }
  function paint() {
    var top = L.top(), o = top ? (open[top] || null) : null, card = cardOf(o);
    doc.querySelectorAll('.ly-wait').forEach(function (x) { if (!card || !card.contains(x)) x.remove(); });
    if (!card) return;
    var text = L.waitText(L.waiting(), top), line = card.querySelector('.ly-wait');
    if (!text) { if (line) line.remove(); return; }
    if (!line) { line = doc.createElement('p'); line.className = 'ly-wait'; line.setAttribute('aria-live', 'polite'); card.appendChild(line); }
    if (line.dataset.t !== text) {
      line.dataset.t = text; line.textContent = text;
      if (window.ic) line.insertAdjacentHTML('afterbegin', window.ic('u-hourglass') + ' ');     // песочные часы — из общего набора иконок
    }
  }

  /* ---------- тосты: одна колонка, не больше трёх; одинаковые склеиваются «×3», остальные — «и ещё N» ---------- */
  var TOAST_MAX = 3;
  L.TOAST_MAX = TOAST_MAX;
  // ключ склейки: тот же текст без чисел («Мастер изменил хиты: 12 → 8» и «…: 8 → 5» — одно и то же)
  L.toastKey = function (kind, text) {
    return kind + ':' + String(text || '').replace(/\s*×\d+$/, '').replace(/\d+([.,]\d+)?/g, '#').replace(/\s+/g, ' ').trim().toLowerCase();
  };
  // план стопки: items — от старых к новым [{key}]. lead — индекс показанного → сколько в нём склеено; off — спрятанные; more — сколько ушло в «и ещё N»
  L.toastPlan = function (items, max, all) {
    var groups = [], by = {};
    items.forEach(function (it, i) {
      var g = by[it.key];
      if (!g) { g = by[it.key] = {members: []}; groups.push(g); }
      g.members.push(i);
    });
    groups.forEach(function (g) { g.lead = g.members[g.members.length - 1]; });      // видно самое свежее
    groups.sort(function (a, b) { return a.lead - b.lead; });
    var cut = all ? 0 : Math.max(0, groups.length - max), res = {lead: {}, off: [], more: 0};
    groups.forEach(function (g, i) {
      if (i < cut) { res.more += g.members.length; res.off = res.off.concat(g.members); return; }
      res.lead[g.lead] = g.members.length;
      g.members.forEach(function (m) { if (m !== g.lead) res.off.push(m); });
    });
    return res;
  };
  function toastEls(stack) {
    var wait = stack.classList.contains('ly-hold');       // ждущие в план стопки не входят: место — сообщениям сайта
    return Array.prototype.filter.call(stack.children, function (c) {
      return ((c.classList.contains('toast') && !wait) || c.classList.contains('fb-toast')) && !c.classList.contains('out');
    });
  }
  function toastText(el) {
    if (el.dataset.lyText === undefined) { var t = el.querySelector('.toast-text, .fb-msg'); el.dataset.lyText = ((t || el).textContent || '').replace(/\s+/g, ' ').trim(); }
    return el.dataset.lyText;
  }
  function arrange(stack) {
    var els = toastEls(stack), all = stack.classList.contains('ly-all');
    var keys = els.map(function (el) { return L.toastKey(el.classList.contains('fb-toast') ? 'fb' : 't', toastText(el)); });
    var plan = L.toastPlan(keys.map(function (k) { return {key: k}; }), TOAST_MAX, all);
    els.forEach(function (el, i) {
      el.dataset.lyKey = keys[i];
      el.classList.toggle('ly-off', plan.off.indexOf(i) >= 0);
      var n = plan.lead[i] || 0, slot = el.querySelector('.toast-text, .fb-msg') || el, b = slot.querySelector('.ly-n');
      if (n > 1) { if (!b) { b = doc.createElement('b'); b.className = 'ly-n'; slot.appendChild(b); } b.textContent = ' ×' + n; }
      else if (b) b.remove();
    });
    var more = stack.querySelector(':scope > .ly-more');
    if (plan.more || (all && els.length > TOAST_MAX)) {
      if (!more) {
        more = doc.createElement('button'); more.type = 'button'; more.className = 'ly-more';
        more.onclick = function () { stack.classList.toggle('ly-all'); arrange(stack); };
        stack.appendChild(more);
      }
      var t = all ? 'Свернуть' : 'и ещё ' + plan.more;
      if (more.textContent !== t) more.textContent = t;
    } else {
      if (more) more.remove();
      stack.classList.remove('ly-all');
    }
  }
  L.arrangeToasts = arrange;
  /* Окно броска (и всё, что живёт в #check-modal: «Ваш ход!», «Новый уровень!») читают первым. Уведомления от других
     («Мастер изменил — …», .toast) на это время прячутся и выходят, когда окно закроют; их срок в это время не кончается
     (static/live.js). Сообщения самого сайта (.fb-toast: ошибки, «Сохранено») видны как раньше — они про то, что человек
     делает сейчас. Возврат с паузой: следом за одним окном часто сразу открывается другое. */
  var hold = false, freeT = 0, HOLD_TAIL = 400;
  L.holding = function () { return hold; };
  function setHold(on) {
    hold = on;
    doc.querySelectorAll('.toasts').forEach(function (s) { s.classList.toggle('ly-hold', on); arrange(s); });
    if (!on) fire('layers:toasts');
  }
  function holdToasts() {
    var cur = active(), on = !!(cur.roll || cur.own || cur.notice);
    if (on) { clearTimeout(freeT); freeT = 0; if (!hold) setHold(true); }
    else if (hold && !freeT) freeT = setTimeout(function () { freeT = 0; setHold(false); }, HOLD_TAIL);
  }
  L.holdToasts = holdToasts;
  // закрыли склеенный тост — закрываются и все его копии
  doc.addEventListener('click', function (e) {
    var x = e.target.closest && e.target.closest('.toast-x, .fb-x'); if (!x) return;
    var t = x.closest('.toast, .fb-toast'), stack = t && t.parentNode;
    if (!t || !stack || !t.dataset.lyKey || !t.querySelector('.ly-n')) return;
    toastEls(stack).forEach(function (o) {
      if (o === t || o.dataset.lyKey !== t.dataset.lyKey) return;
      var b = o.querySelector('.toast-x, .fb-x'); if (b) setTimeout(function () { b.click(); }, 0);
    });
  }, true);
  function watchToasts() {
    doc.querySelectorAll('.toasts').forEach(function (s) {
      if (s._ly) return;
      s._ly = new MutationObserver(function (recs) {
        arrange(s);
        if (recs.some(function (r) { return Array.prototype.some.call(r.addedNodes, isToast); })) home(s);
      });
      s._ly.observe(s, {childList: true});
      stacks.push(s);
      s.classList.toggle('ly-hold', hold);
      arrange(s); home(s);
    });
  }

  /* ---------- тосты — поверх всего ----------
     Стопка тостов стоит в верхнем слое браузера (popover): над окнами <dialog>, материалом Мастера, окном броска,
     поднятыми меню (static/menu-float.js) и всем остальным. Новый тост поднимает стопку ещё раз — над тем, что
     открылось после неё; полоска отсчёта и анимации при этом не сбрасываются.
     Пока открыто модальное окно, страница вне его «неживая»: тост был бы виден, но крестик не нажимался бы, а чтец
     экрана его бы не прочёл. Поэтому на это время стопка переезжает внутрь самого верхнего окна, потом — обратно.
     Под заставками и вступлением сессии тостов не видно, как и раньше (static/layers.css). */
  var stacks = [], modals = [], strayMo = null;      // modals — открытые модальные окна в порядке открытия, последнее сверху
  function isToast(n) { return n.nodeType === 1 && (n.classList.contains('toast') || n.classList.contains('fb-toast')); }
  function isModal(d) { try { return d.matches(':modal'); } catch (e) { return false; } }
  function topModal() {
    modals = modals.filter(function (d) { return d.isConnected && d.open && isModal(d); });
    return modals[modals.length - 1] || null;
  }
  function raise(s) {
    if (!s.showPopover || !s.isConnected) return;
    if (!s.hasAttribute('popover')) s.setAttribute('popover', 'manual');
    var on = s.matches(':popover-open'), a = doc.activeElement;
    if (on && a && s.contains(a)) return;            // человек стоит на крестике (Tab) — фокус не дёргать
    try { if (on) s.hidePopover(); s.showPopover(); } catch (e) { /* останется в обычном слое */ }
  }
  function home(s) {
    var want = topModal() || doc.body;
    if (s.parentNode !== want) {
      try { if (want.moveBefore && s.isConnected) want.moveBefore(s, null); else want.appendChild(s); }
      catch (e) { want.appendChild(s); }
    }
    raise(s);
    // окно с тостами внутри убрали со страницы, не закрыв, — стопку вернуть сразу, пока никто не завёл новую
    var away = stacks.some(function (x) { return x.parentNode !== doc.body; });
    if (away && !strayMo) {
      strayMo = new MutationObserver(function () { stacks.forEach(function (x) { if (!x.isConnected) home(x); }); });
      strayMo.observe(doc.body, {childList: true, subtree: true});
    } else if (!away && strayMo) { strayMo.disconnect(); strayMo = null; }
  }
  function watchModals() {
    Array.prototype.forEach.call(doc.querySelectorAll('dialog[open]'), function (d) { if (isModal(d)) modals.push(d); });
    new MutationObserver(function (recs) {
      var hit = false;
      recs.forEach(function (r) {
        var d = r.target;
        if (d.tagName !== 'DIALOG') return;
        hit = true;
        if (d.open && isModal(d)) { modals = modals.filter(function (x) { return x !== d; }); modals.push(d); }
      });
      if (hit) stacks.forEach(home);
    }).observe(doc.documentElement, {attributes: true, attributeFilter: ['open'], subtree: true});
  }

  /* ---------- нижняя зона: высота нижней панели телефона и значки в нижнем левом углу ---------- */
  L.dock = function () {
    var d = doc.getElementById('ly-dock');
    if (!d) { d = doc.createElement('div'); d.id = 'ly-dock'; d.className = 'ly-dock'; doc.body.appendChild(d); }
    layout();
    return d;
  };
  function layout() {
    var bar = doc.querySelector('.tabbar'), h = 0, vh = window.innerHeight;
    if (bar && bar.getClientRects().length) {
      var r = bar.getBoundingClientRect();
      if (r.height && r.top < vh && getComputedStyle(bar).position === 'fixed') h = Math.round(vh - r.top);
    }
    if (h) root.style.setProperty('--ly-bottom', (h + 8) + 'px'); else root.style.removeProperty('--ly-bottom');
    root.style.setProperty('--ly-bar', h + 'px');
    // липкая панель сохранения формы у нижнего края: «Ваш ход!», «Нет связи» и значки встают над ней, а не на кнопку «Сохранить»
    var lift = 0, edge = vh - (h ? h + 8 : 12);
    // полоса выбора нулевой сессии (.zp-bar) — только если доходит до угла значков, то есть на телефоне
    doc.querySelectorAll('.charwin-actions, .prep-actions, .zp-bar').forEach(function (el) {
      if (!el.getClientRects().length) return;
      var r = el.getBoundingClientRect();
      if (el.classList.contains('zp-bar') && r.left > 76) return;
      if (r.bottom > edge - 60 && r.top < vh) lift = Math.max(lift, Math.round(vh - r.top + 8));
    });
    if (lift) root.style.setProperty('--ly-lift', lift + 'px'); else root.style.removeProperty('--ly-lift');
    var d = doc.getElementById('ly-dock'); if (!d) return;
    d.hidden = !d.children.length;       // размеры ниже — у видимого
    var side = d.offsetLeft + d.offsetWidth, act = doc.querySelector('.charwin-actions[data-turn-slot]');
    // широкое окно «Действие»: кружок задевает только пустой край панели — стоит в своём углу, как чат справа, а не над полями
    var aside = act && act.getBoundingClientRect().left + 12 >= side;
    var low = Math.max(h ? h + 8 : 12, aside ? 0 : lift);
    // телефон: полосу хода развернули — над ней кружок с кистью закрыл бы поля; вернётся, как только её свернут.
    // Границы те же, что у small() в static/turn-panel.js: на планшете полоса развёрнута сразу, и кисть там остаётся
    d.classList.toggle('ly-nobrush', !aside && !!doc.querySelector('[data-turn-slot] > #turn-panel:not(.min, [hidden])') &&
      window.matchMedia('(max-width: 640px), (max-height: 480px)').matches);
    // телефон, окно «Действие» в свой ход: у кружка с кистью место в строке полосы хода — над панелью он закрывал бы поля
    var strip = lift && window.innerWidth <= 560 && d.children.length === 1 && d.firstElementChild.classList.contains('sk-fab')
      ? doc.querySelector('[data-turn-slot] > #turn-panel.min:not([hidden])') : null;
    if (strip) {
      var sr = strip.getBoundingClientRect();
      root.style.setProperty('--ly-row', Math.round(side - sr.left + 8) + 'px');
      d.style.bottom = Math.round(vh - (sr.top + sr.bottom) / 2 - d.offsetHeight / 2) + 'px';
      return;
    }
    root.style.removeProperty('--ly-row');
    // значки встают над карточкой туториала и строкой музыки, если те в том же углу и не сбоку от значков;
    // над панелью хода — только если иначе легли бы на неё (над липкой панелью кнопок формы она встаёт в тот же ряд, что и значки)
    doc.querySelectorAll('.tut-card, .mu-line, #turn-panel').forEach(function (el) {
      if (el.hidden || !el.getClientRects().length) return;
      var r = el.getBoundingClientRect();
      if (r.left > window.innerWidth / 2 || (side && r.left >= side)) return;
      if (el.id === 'turn-panel' ? !(r.top < vh - low && r.bottom > vh - low - d.offsetHeight) : r.bottom < vh - 260) return;
      low = Math.max(low, Math.round(vh - r.top + 8));
    });
    d.style.bottom = low + 'px';
    // раскрыт список хода во весь экран: кружку негде встать, кроме шапки сайта, — пока прячется
    var head = doc.querySelector('[data-turn-slot] .tp-sheet') && doc.querySelector('.topbar');
    if (head && vh - low - d.offsetHeight < head.getBoundingClientRect().bottom) d.hidden = true;
  }
  L.layout = layout;

  function tick() { sweep(); holdToasts(); paint(); watchToasts(); layout(); }
  function start() {
    watchModals();
    changed(); tick();
    setInterval(function () { if (!doc.hidden) tick(); }, 700);
    window.addEventListener('resize', layout);
    var lt = 0;
    window.addEventListener('scroll', function () { if (!lt) lt = requestAnimationFrame(function () { lt = 0; layout(); }); }, {passive: true});
    doc.addEventListener('layers:change', layout);
  }
  if (doc.readyState === 'loading') doc.addEventListener('DOMContentLoaded', start); else start();
})();
