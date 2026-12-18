/* Панель форматирования над полем Markdown.
   Подключается к <textarea data-mdbar>: жирный, курсив, заголовок, список, цитата, [[ссылка на статью]].
   Кнопки только вставляют разметку — текст остаётся обычным Markdown; Ctrl+B / Ctrl+I работают и без мыши. */
(function () {
  'use strict';
  var TOOLS = [
    ['bold', 'Ж', 'Жирный (Ctrl+B)'], ['italic', 'К', 'Курсив (Ctrl+I)'], ['head', 'Заг', 'Заголовок'],
    ['list', '•', 'Список'], ['quote', '❝', 'Цитата'], ['link', '[[ ]]', 'Ссылка на статью вики']
  ];
  function wrap(ta, before, after, empty) {
    var s = ta.selectionStart, e = ta.selectionEnd, sel = ta.value.slice(s, e) || empty;
    ta.setRangeText(before + sel + after, s, e, 'select');
    ta.selectionStart = s + before.length; ta.selectionEnd = s + before.length + sel.length;
  }
  function lines(ta, prefix) {      // приставка к каждой выделенной строке (или к строке с курсором)
    var v = ta.value, s = v.lastIndexOf('\n', ta.selectionStart - 1) + 1, e = v.indexOf('\n', ta.selectionEnd);
    if (e < 0) e = v.length;
    var block = v.slice(s, e).split('\n').map(function (l) { return l.indexOf(prefix) === 0 ? l.slice(prefix.length) : prefix + l; }).join('\n');
    ta.setRangeText(block, s, e, 'select');
  }
  function apply(ta, kind) {
    if (kind === 'bold') wrap(ta, '**', '**', 'жирный текст');
    else if (kind === 'italic') wrap(ta, '*', '*', 'курсив');
    else if (kind === 'head') lines(ta, '### ');
    else if (kind === 'list') lines(ta, '- ');
    else if (kind === 'quote') lines(ta, '> ');
    else if (kind === 'link') wrap(ta, '[[', ']]', 'Название статьи');
    ta.focus();
    ta.dispatchEvent(new Event('input', {bubbles: true}));
  }
  function enhance(ta) {
    if (ta.dataset.mdbarOn) return;
    ta.dataset.mdbarOn = '1';
    var bar = document.createElement('div');
    bar.className = 'mdbar'; bar.setAttribute('role', 'toolbar'); bar.setAttribute('aria-label', 'Оформление текста');
    TOOLS.forEach(function (t) {
      var b = document.createElement('button');
      b.type = 'button'; b.className = 'mdb mdb-' + t[0]; b.textContent = t[1]; b.title = t[2]; b.setAttribute('aria-label', t[2]);
      b.addEventListener('mousedown', function (e) { e.preventDefault(); });      // выделение в поле не сбрасывается
      b.addEventListener('click', function () { apply(ta, t[0]); });
      bar.appendChild(b);
    });
    ta.parentNode.insertBefore(bar, ta);
    ta.classList.add('has-mdbar');
    ta.addEventListener('keydown', function (e) {
      if (!(e.ctrlKey || e.metaKey) || e.altKey) return;
      var k = e.key.toLowerCase();
      if (k === 'b' || k === 'и') { e.preventDefault(); apply(ta, 'bold'); }
      else if (k === 'i' || k === 'ш') { e.preventDefault(); apply(ta, 'italic'); }
    });
  }
  document.querySelectorAll('textarea[data-mdbar]').forEach(enhance);
})();
