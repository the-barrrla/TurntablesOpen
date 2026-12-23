/* Печатный лист героя: блоки раскладываются по страницам. Какие разделы скрыты — PrintPages.hide, остальное решает layout.js. */
(function () {
  var root = document.documentElement, P = window.PrintPages = {hide: [], run: run};
  function off(el, k) { return P.hide.indexOf(el.dataset[k]) >= 0; }
  function run() {
    document.querySelectorAll('[data-sec]').forEach(function (el) { el.hidden = off(el, 'sec'); });
    document.querySelectorAll('[data-sec-off]').forEach(function (el) { el.hidden = !off(el, 'secOff'); });
    document.getElementById('pagesize').textContent = '@page { size: ' + (root.getAttribute('data-paper') === 'letter' ? 'letter' : 'A4') + (root.hasAttribute('data-land') ? ' landscape' : '') + '; margin: 0; }';
    fitFacts(); paginate();
  }
  /* Шапка: слова не рвутся — если пять граф не встают в строку, буквы понемногу уменьшаются. */
  function fitFacts() {
    var f = document.querySelector('.facts'), size = 10;
    function over() { return f.scrollWidth > f.clientWidth + 1; }
    f.classList.remove('brk'); f.style.removeProperty('--facts-size');
    function shrink(bad, min) { while (bad() && size > min) { size -= .25; f.style.setProperty('--facts-size', size + 'pt'); } }
    shrink(over, 7.5);
    if (over()) { f.classList.add('brk'); size = 9; f.style.setProperty('--facts-size', '9pt'); shrink(over, 7.5); }
    var race = document.createRange(); race.selectNodeContents(f.children[1].lastChild);
    shrink(function () { return race.getBoundingClientRect().height > size * 96 / 72 * 3.2; }, 9);      // раса в три строки — чуть мельче, чтобы встала в две
  }
  /* Умения начинаются на первой странице; возвращает, сколько строк туда поместилось. */
  function firstSkills(blk) {
    var box = document.getElementById('sk-first'), n = 0;
    box.textContent = '';
    if (!blk || box.closest('[hidden]')) return 0;
    for (; n < blk.children.length; n++) {
      box.appendChild(blk.children[n].cloneNode(true));
      if (box.scrollHeight > box.clientHeight + 1) { box.removeChild(box.lastElementChild); break; }
    }
    while (n && n < blk.children.length && box.lastElementChild.classList.contains('sl-h')) { box.removeChild(box.lastElementChild); n--; }
    return n;
  }
  /* Страницы 2, 3…: блоки (умения, заклинания, снаряжение, личность, предыстория, заметки) раскладываются по страницам сами.
     Список заклинаний — колонками; не поместился — продолжается на новой странице с тем же заголовком круга. */
  function paginate() {
    var sheet = document.getElementById('sheet'), tpl = document.getElementById('flow-page'), src = document.getElementById('flow-src'), page, body;
    sheet.querySelectorAll('.page.flow').forEach(function (p) { p.remove(); });
    function newPage() {
      var frag = tpl.content.cloneNode(true); page = frag.querySelector('.page'); body = page.querySelector('.flow-body');
      sheet.appendChild(page);
    }
    function over() { return body.scrollHeight > body.clientHeight + 1; }
    function fit(cols) { cols.style.height = Math.max(40, body.clientHeight - (cols.offsetTop - body.offsetTop)) + 'px'; }
    function colsOver(cols) { return cols.scrollWidth > cols.clientWidth + 2; }
    function settle(cols) { cols.style.height = ''; cols.classList.add('done'); }
    var skills = src.querySelector('.skills'), from = firstSkills(skills);
    newPage();
    [].forEach.call(src.children, function (blk) {
      if (blk.dataset.sec && off(blk, 'sec')) return;
      if (blk.classList.contains('fl-cols')) {
        var skip = blk === skills ? from : 0;
        if (skip >= blk.children.length) return;        // всё уже на предыдущих страницах
        var cols = blk.cloneNode(false), head = null; body.appendChild(cols); fit(cols);
        [].slice.call(blk.children, 0, skip).forEach(function (it) { if (it.classList.contains('sl-h')) head = it; });
        if (head && !blk.children[skip].classList.contains('sl-h')) { var h0 = head.cloneNode(true); h0.classList.add('cont'); cols.appendChild(h0); }
        [].slice.call(blk.children, skip).forEach(function (it) {
          var c = it.cloneNode(true);
          if (c.classList.contains('sl-h')) head = c;
          cols.appendChild(c);
          if (!colsOver(cols)) return;
          cols.removeChild(c);
          if (cols.lastElementChild && cols.lastElementChild.classList.contains('sl-h')) cols.removeChild(cols.lastElementChild);
          newPage(); cols = blk.cloneNode(false); body.appendChild(cols); fit(cols);
          if (!c.classList.contains('sl-h') && head) { var h = head.cloneNode(true); h.classList.add('cont'); cols.appendChild(h); }
          cols.appendChild(c);
        });
        settle(cols);
        return;
      }
      var b = blk.cloneNode(true); b.hidden = false; body.appendChild(b);
      if (over() && body.children.length > 1) { body.removeChild(b); newPage(); body.appendChild(b); }
    });
    var all = sheet.querySelectorAll('.page');
    sheet.querySelectorAll('.page.flow .pg').forEach(function (el, i) { el.textContent = 'стр. ' + (i + 2) + ' из ' + all.length; });
  }
})();
