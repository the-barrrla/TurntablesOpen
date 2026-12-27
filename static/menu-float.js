/* Выпадающие окошки не прячутся под краем карточки, соседним блоком или краем экрана.
   Панель раскрытого <details> (меню «⋯», статус героя, список кампаний, профиль и любое другое окошко
   с position: absolute или fixed, где есть ссылки, кнопки или поля) рисуется внутри своей карточки.
   Если карточка её обрезает (overflow: hidden/auto, ::details-content раздела), поверх ложится соседний блок
   или панель вылезает за край экрана (телефон), на время раскрытия она
   поднимается в верхний слой браузера (popover) и встаёт на то же место у кнопки, не дальше края экрана;
   если внизу тесно — раскрывается вверх, а совсем длинная получает свою прокрутку. При прокрутке страницы
   едет вместе с кнопкой, кнопка ушла с экрана — меню закрывается. Появилось важное окно сайта (материал Мастера,
   бросок, заставка… — static/layers.js) — поднятое меню закрывается, чтобы не лечь поверх окна.
   Разметка, классы и стили меню не меняются: закрываются они как раньше (щелчок мимо, Esc, повторный щелчок).
   Проверка всего сайта — tools/audit_dropdowns.py. */
(function () {
  'use strict';
  var TOP = typeof HTMLElement.prototype.showPopover === 'function';
  var GAP = 8, live = [], frame = 0;

  // панель — первый прямой потомок details (не summary) с position: absolute или fixed, где есть что нажать
  // (fixed — «Ещё» в нижней панели телефона: его может накрыть плавающая кнопка музыки). Украшения без ссылок
  // и кнопок не трогаем: их карточка может обрезать нарочно
  function panelOf(d) {
    for (var c = d.firstElementChild; c; c = c.nextElementSibling) {
      if (c.tagName !== 'SUMMARY' && /^(absolute|fixed)$/.test(getComputedStyle(c).position) &&
          (c.tagName === 'FORM' || c.querySelector('a, button, input, select, textarea, label'))) return c;
    }
    return null;
  }
  // анимацию панели (scale, clip-path) на миг выключить, чтобы мерить настоящее место; вернёт функцию «включить»
  function freeze(p) {
    var els = [p].concat([].slice.call(p.children)), was = els.map(function (e) { return e.style.animation; });
    els.forEach(function (e) { e.style.animation = 'none'; });
    return function () { els.forEach(function (e, i) { e.style.animation = was[i]; }); };
  }
  // держатель панели (от него отсчитывается её position): ближайший предок с transform/filter/contain,
  // а для absolute — и любой предок не static; у fixed без такого предка держатель — сам экран (null)
  function holderOf(p) {
    var fixed = getComputedStyle(p).position === 'fixed';
    for (var a = p.parentElement; a && a !== document.body; a = a.parentElement) {
      var s = getComputedStyle(a);
      if ((!fixed && s.position !== 'static') || s.transform !== 'none' || s.filter !== 'none' || /paint|layout|strict|content/.test(s.contain || '')) return a;
    }
    return fixed ? null : document.body;
  }
  function outside(b, r) { return b.left < r.left - 1 || b.top < r.top - 1 || b.right > r.right + 1 || b.bottom > r.bottom + 1; }
  // обрезает ли панель держатель или предок выше: свой overflow, а у раскрытого раздела <details> — его ::details-content
  // (motion.css: overflow: clip для плавного раскрытия), который режет всё, что лежит внутри раздела
  function clipped(p, b) {
    var h = holderOf(p);
    if (!h) return false;
    for (var a = h; a && a !== document.body && a !== document.documentElement; a = a.parentElement) {
      var s = getComputedStyle(a);
      if ((s.overflowX !== 'visible' || s.overflowY !== 'visible' || /paint|strict|content/.test(s.contain || '')) && outside(b, a.getBoundingClientRect())) return true;
      if (a !== h && a.tagName === 'DETAILS' && a.open) {
        var c = getComputedStyle(a, '::details-content');
        if (c.overflowX && (c.overflowX !== 'visible' || c.overflowY !== 'visible')) {
          var R = a.getBoundingClientRect(), sm = a.querySelector(':scope > summary'), x0 = R.left + a.clientLeft, y0 = R.top + a.clientTop;
          if (outside(b, {left: x0 + parseFloat(s.paddingLeft), right: x0 + a.clientWidth - parseFloat(s.paddingRight),
                          top: sm ? sm.getBoundingClientRect().bottom : y0, bottom: y0 + a.clientHeight - parseFloat(s.paddingBottom)})) return true;
        }
      }
    }
    return false;
  }
  // точки панели для проверки: сетка 5×5 и через каждые 24 px вдоль краёв (так видна и маленькая плавающая кнопка
  // на углу окошка); у самых углов — отступ, чтобы скругление не сочли чужим блоком
  function probes(b) {
    var pts = [], f = [0, .25, .5, .75, 1], i, j, n, k;
    for (i = 0; i < 5; i++) for (j = 0; j < 5; j++) {
      pts.push([b.left + Math.max(10, Math.min(b.width - 10, b.width * f[i])), b.top + Math.max(10, Math.min(b.height - 10, b.height * f[j]))]);
    }
    n = Math.max(1, Math.round((b.width - 48) / 24));
    for (k = 0; k <= n; k++) { i = b.left + 24 + (b.width - 48) * k / n; pts.push([i, b.top + 6], [i, b.bottom - 6]); }
    n = Math.max(1, Math.round((b.height - 48) / 24));
    for (k = 0; k <= n; k++) { j = b.top + 24 + (b.height - 48) * k / n; pts.push([b.left + 6, j], [b.right - 6, j]); }
    return pts;
  }
  // накрывает ли панель другой блок (или срезает то, что не нашёл clipped): что лежит сверху в этих точках
  function covered(p, b) {
    var vw = document.documentElement.clientWidth, vh = innerHeight, pts = probes(b);
    for (var i = 0; i < pts.length; i++) {
      var X = pts[i][0], Y = pts[i][1];
      if (X < 0 || Y < 0 || X >= vw || Y >= vh) continue;
      var e = document.elementFromPoint(X, Y);
      if (e && e !== p && !p.contains(e)) return true;
    }
    return false;
  }

  function place(it) {
    var p = it.p, vw = document.documentElement.clientWidth, vh = innerHeight;
    if (!it.d.isConnected) { drop(it, true); return; }                  // меню заменило живое обновление
    if (!it.d.open) return;
    var sr = it.s.getBoundingClientRect();
    if (sr.bottom < 0 || sr.top > vh) { it.d.open = false; return; }      // кнопка ушла с экрана — меню закрыть
    var keep = p.scrollTop;
    p.style.maxHeight = it.mh; p.style.overflowY = it.oy;                // естественная высота
    var h = p.offsetHeight, w = p.offsetWidth || it.w, top = sr.top + it.dy;
    var below = vh - GAP - (sr.bottom + it.gap), above = sr.top - it.gap - GAP;
    function limit(px) { px = Math.max(px, 96); p.style.maxHeight = px + 'px'; p.style.overflowY = 'auto'; h = Math.min(h, px); }
    if (it.side === 'below') {                                           // под кнопкой; тесно — над ней
      if (h > below && above > below) { if (h > above) limit(above); top = sr.top - it.gap - h; }
      else if (h > below) limit(below);
    } else if (it.side === 'above') {                                    // над кнопкой; тесно — под ней
      if (h > above && below > above) { top = sr.bottom + it.gap; if (h > below) limit(below); }
      else if (h > above) { limit(above); top = sr.top - it.gap - h; }
    } else {                                                             // сбоку — сдвинуть, чтобы влезло
      if (h > vh - 2 * GAP) limit(vh - 2 * GAP);
      top = Math.min(top, vh - GAP - h);
    }
    p.style.left = Math.max(GAP, Math.min(sr.left + it.dx, vw - w - GAP)) + 'px';
    p.style.top = Math.max(GAP, top) + 'px';
    p.scrollTop = keep;
  }

  function lift(d, p, b) {
    var s = d.querySelector(':scope > summary') || d, sr = s.getBoundingClientRect();
    var side = b.top >= sr.bottom - 1 ? 'below' : b.bottom <= sr.top + 1 ? 'above' : 'beside';
    var it = {d: d, p: p, s: s, css: p.style.cssText, mh: p.style.maxHeight, oy: p.style.overflowY, side: side,
              w: b.width, dx: b.left - sr.left, dy: b.top - sr.top, gap: side === 'below' ? b.top - sr.bottom : side === 'above' ? sr.top - b.bottom : 0};
    p.classList.add('dd-float');
    p.style.position = 'fixed'; p.style.margin = '0'; p.style.boxSizing = 'border-box';
    p.style.width = b.width + 'px'; p.style.right = 'auto'; p.style.bottom = 'auto';
    var up = false;
    if (TOP) { try { p.setAttribute('popover', 'manual'); p.showPopover(); up = true; } catch (e) { p.removeAttribute('popover'); } }
    if (!up) p.style.zIndex = '1200';
    live.push(it);
    place(it);
  }

  function drop(it, now) {
    clearTimeout(it.t);
    function done() {
      if (TOP && it.p.hasAttribute('popover')) { try { it.p.hidePopover(); } catch (e) { /* уже скрыта */ } it.p.removeAttribute('popover'); }
      it.p.classList.remove('dd-float');
      it.p.style.cssText = it.css;
      var i = live.indexOf(it); if (i >= 0) live.splice(i, 1);
    }
    // анимация закрытия (motion.css) доигрывает на том же месте, потом панель возвращается в карточку
    if (now || getComputedStyle(it.p).animationName === 'none') done(); else it.t = setTimeout(done, 240);
  }

  // Содержимое раскрытого <details> в первый миг ещё скрыто: плавное раскрытие (motion.css, content-visibility) начинается
  // со «скрыто», а показывает кадром позже. Скрытая панель не нарисована — проверка «накрыта ли» всегда скажет «да», —
  // и своё место она отсчитывает от ячейки содержимого, а не от кнопки: у названия поля боя (строка display: flex)
  // это точка справа от названия. Мерить в этот миг нельзя: ждём кадр, пока содержимое не покажется
  function veiled(d) {
    try { return getComputedStyle(d, '::details-content').contentVisibility === 'hidden'; } catch (e) { return false; }
  }
  var waits = [];                                                         // [details, номер кадра] — кто ждёт замера
  function unwait(d) {
    waits = waits.filter(function (w) { if (w[0] !== d) return true; cancelAnimationFrame(w[1]); return false; });
  }
  function measure(d, tries) {
    unwait(d);
    if (!d.open || !d.isConnected || live.some(function (x) { return x.d === d; })) return;
    if (tries > 0 && veiled(d)) { waits.push([d, requestAnimationFrame(function () { measure(d, tries - 1); })]); return; }
    var p = panelOf(d); if (!p) return;
    var thaw = freeze(p), r = p.getBoundingClientRect(), vw = document.documentElement.clientWidth;
    var b = {left: r.left, top: r.top, right: r.right, bottom: r.bottom, width: r.width, height: r.height};
    // за краем экрана, обрезано карточкой или накрыто соседним блоком — поднять
    var need = b.width > 0 && b.height > 0 && (b.left < -1 || b.right > vw + 1 || clipped(p, b) || covered(p, b));
    thaw();
    if (need) lift(d, p, b);
  }

  document.addEventListener('toggle', function (e) {
    var d = e.target;
    if (!d || d.tagName !== 'DETAILS') return;
    var it = live.filter(function (x) { return x.d === d; })[0];
    if (!d.open) { unwait(d); if (it) drop(it); return; }
    if (it) drop(it, true);                                              // открыли снова, пока доигрывало закрытие
    measure(d, 20);                                                       // 20 кадров — с запасом на всё раскрытие (.2 с)
  }, true);

  function follow(e) {
    if (!live.length || frame) return;
    if (e && e.type === 'scroll' && e.target.nodeType === 1 && live.some(function (it) { return it.p.contains(e.target); })) return;
    frame = requestAnimationFrame(function () { frame = 0; live.slice().forEach(place); });
  }
  // открылось важное окно сайта (материал Мастера, бросок, заставка, послание, раскрытый герой, делёж… — static/layers.js
  // ставит body.ly-modal и data-ly-top): оно рисуется обычным слоем страницы, и поднятое меню легло бы поверх него,
  // а щелчок, чтобы закрыть меню, свернул бы материал. Поэтому поднятые меню закрываются сразу, как только окно появилось
  var lyTop = document.body.getAttribute('data-ly-top');
  new MutationObserver(function () {
    var top = document.body.getAttribute('data-ly-top'), fresh = top !== lyTop;
    lyTop = top;
    if (fresh && top && document.body.classList.contains('ly-modal')) live.slice().forEach(function (it) { it.d.open = false; drop(it, true); });
  }).observe(document.body, {attributes: true, attributeFilter: ['class', 'data-ly-top']});

  document.addEventListener('scroll', follow, {capture: true, passive: true});
  // поворот экрана — закрыть (ширина окошка считана для прежнего экрана); другая высота (адресная строка) — переставить
  var lastW = document.documentElement.clientWidth;
  addEventListener('resize', function () {
    var w = document.documentElement.clientWidth;
    if (w !== lastW) live.slice().forEach(function (it) { it.d.open = false; });
    else follow();
    lastW = w;
  });
})();
