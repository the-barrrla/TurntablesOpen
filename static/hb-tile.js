/* Поле-плитка: подпись, значение и черта под ним (.hb-tile, вид — static/homebrew.css). Общая для правки справочника
   (homebrew.js) и мастерской классов (class-forge.js): из подписи берётся единица и значок, плитка следит за значением.
   Чипы, кнопки, значки и характеристики остаются без плитки. Составное поле само просит плитку: data-tile. */
window.HBTile = (function () {
  'use strict';
  // «Скорость, фт.» → «Скорость», а «фт.» встаёт рядом с числом; коротко — чтобы не вышло «3 фунтов»
  var UNIT = /^(.+?), (фт\.|фунтов|дней|очков|минут)(: .+)?$/, SHORT = {'фунтов': 'фнт.', 'дней': 'дн.', 'очков': 'очк.', 'минут': 'мин.'};
  var SIGNS = {'Скорость': 'u-footprints', 'Тёмное зрение': 'u-eye', 'Полёт': 'u-fly', 'Плавание': 'u-swim', 'Лазание': 'u-climb', 'Копание': 'u-burrow'};
  // → {name, unit: полное слово для чтеца, short: у числа, sign: значок, cls: классы поля}
  function read(label, c) {
    var m = c.matches('input') ? UNIT.exec(label) : null, cls = '';
    if (c.matches('.hb-seg')) cls = ' hb-tile-seg';                    // рядом с плитками в одной строке — тоже плитка
    else if (c.matches('textarea')) cls = ' hb-tile hb-tile-area';
    else if (c.matches('input') && (m || c.type === 'number')) cls = ' hb-tile hb-tile-num';
    else if (c.matches('input, select, .hb-tokens, [data-tile]')) cls = ' hb-tile';
    return m ? {name: m[1] + (m[3] || ''), unit: m[2], short: SHORT[m[2]] || m[2], sign: SIGNS[m[1]], cls: cls} : {name: label, cls: cls};
  }
  function bind(box, control) {
    if (!control.matches('input, textarea')) return;
    var mark = function () {        // пустое — бледнее; у слова («как ходьба») единицы нет; длинное — мельче, чтобы поместилось
      var v = control.value.trim();
      box.classList.toggle('is-empty', !v);
      box.classList.toggle('is-word', !!v && !/^[\d+−-]/.test(v));
      box.classList.toggle('is-long', v.length > 26);
    };
    control.addEventListener('input', mark);
    control.addEventListener('suggest-pick', mark);
    mark();
    box.addEventListener('click', function (e) {      // нажатие в любое место плитки ставит курсор
      if (e.target === box || e.target.matches('.hb-lab, .hb-lab > .ic, .hb-lab > .ic *, .hb-unit')) control.focus();
    });
  }
  return {read: read, bind: bind};
})();
