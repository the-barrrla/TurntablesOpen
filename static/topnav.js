/* Шапка: пункты меню помещаются при любом шрифте и размере текста.
   Шапка сама мерит, хватает ли места. Не хватает — сначала ужимается (.nav-tight: без названия сайта и ника,
   поиск значком, «Персонажи» без «Все»), а если и этого мало — последние пункты уходят в меню «Ещё»
   (открытый сейчас раздел остаётся на виду). Пересчёт — при смене ширины окна, шрифта, размера текста
   и когда в шапке появляется что-то новое (например, «Перерыв?»). */
(function () {
  var bar = document.querySelector('.topbar'), nav = bar && bar.querySelector('.mainnav');
  var more = nav && nav.querySelector('.nav-more');
  if (!more) return;
  var list = more.querySelector('.nav-more-list'), search = bar.querySelector('.searchbox');
  var links = [].slice.call(nav.children).filter(function (el) { return el.tagName === 'A'; });

  function over() {
    var last = more.hidden ? more.previousElementSibling : more;   // точно, с долями пикселя
    if (last && last.getBoundingClientRect().right > nav.getBoundingClientRect().right + .5) return true;
    if (nav.scrollWidth > nav.clientWidth + 1 || bar.scrollWidth > bar.clientWidth + 1) return true;
    // полное поле поиска не даём сжать в щёлку — лучше свернуть его в значок
    return !bar.classList.contains('nav-tight') && search && search.offsetWidth > 60 && search.offsetWidth < 150;
  }
  function fit() {
    bar.classList.remove('nav-tight');
    links.forEach(function (a) { nav.insertBefore(a, more); });
    more.hidden = true;
    if (getComputedStyle(nav).display === 'none') return;   // телефон: разделы — в нижней панели
    if (!over()) return;
    bar.classList.add('nav-tight');
    if (!over()) return;
    more.hidden = false;
    for (var i = links.length - 1; i >= 0 && over(); i--) {
      if (links[i].classList.contains('active')) continue;
      list.insertBefore(links[i], list.firstChild);
    }
    more.classList.toggle('has-alert', !!list.querySelector('.has-problems'));
    more.classList.toggle('active', !!list.querySelector('.active'));
  }

  var queued = false;
  function later() { if (queued) return; queued = true; requestAnimationFrame(function () { queued = false; fit(); }); }
  fit();
  if (window.ResizeObserver) {
    var ro = new ResizeObserver(later);
    ro.observe(bar);
    [].forEach.call(bar.children, function (el) { ro.observe(el); });
    links.forEach(function (a) { ro.observe(a); });
    // новое в шапке (пилюля «Перерыв?») — следим и за ним; появление и скрытие ловит ResizeObserver
    new MutationObserver(function (ms) {
      ms.forEach(function (m) { [].forEach.call(m.addedNodes, function (n) { if (n.nodeType === 1) ro.observe(n); }); });
      later();
    }).observe(bar, { childList: true });
  } else {
    window.addEventListener('resize', later);
  }
  if (document.fonts) {
    document.fonts.addEventListener && document.fonts.addEventListener('loadingdone', later);
    document.fonts.ready.then(later);
  }
})();
