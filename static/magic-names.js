/* Готовые названия магических предметов (turntables/magic_items.py → /ref/magic/names.json): «Длинный меч +1», «Плащ защиты».
   Грузятся один раз, когда открыли окно с подсказками: «+ Предмет» (templates/_item_dialog.html), «В общую добычу» (party.js).
   magicNames() → [{n: название, m: «редкий»}] */
(function () {
  'use strict';
  if (window.magicNames) return;
  var RAR = {common: 'обычный', uncommon: 'необычный', rare: 'редкий', veryrare: 'очень редкий', legendary: 'легендарный', artifact: 'артефакт'};
  var load = null;
  window.magicNames = function () {
    if (!load) {
      load = fetch('/ref/magic/names.json', {credentials: 'same-origin'}).then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
        .then(function (j) { return j.items.map(function (x) { return {n: x.n, m: RAR[x.r] || ''}; }); })
        .catch(function () { load = null; return []; });
    }
    return load;
  };
})();
