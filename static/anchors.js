// Плавный переход по якорным ссылкам внутри страницы; карточка, куда пришли, на миг подсвечивается.
(function () {
  var calm = function () { return window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches; };
  function flash(el) {
    var box = el.closest('.card, .passport, .anchor-box') || el;
    box.classList.remove('anchor-flash'); void box.offsetWidth; box.classList.add('anchor-flash');
    setTimeout(function () { box.classList.remove('anchor-flash'); }, 1500);
  }
  function go(id) {
    var el = document.getElementById(id);
    if (!el || el.hasAttribute('data-tab')) return false;   // вкладки «Отряда» открывает их собственный код
    el.scrollIntoView({ behavior: calm() ? 'auto' : 'smooth', block: 'start' });
    flash(el);
    return true;
  }
  document.addEventListener('click', function (e) {
    var a = e.target.closest && e.target.closest('a[href^="#"]');
    if (!a || e.defaultPrevented || a.getAttribute('href').length < 2) return;
    var id; try { id = decodeURIComponent(a.getAttribute('href').slice(1)); } catch (x) { return; }
    if (go(id)) { e.preventDefault(); if (history.replaceState) history.replaceState(null, '', '#' + id); }
  });
})();
