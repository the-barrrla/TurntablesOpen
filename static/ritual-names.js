/* Имя и пол участника сбора. Пол подставляется по имени из базы (static/people-names.js, подключается раньше), пока его
   не поменяли переключателем «М / Ж»; тот же поиск на сервере — turntables/people_names.py, правила менять вместе.
   По той же базе подсказывает static/suggest.js: список «ritual-names» в window.SUGGEST_LISTS.
   Строка участника: [data-person] с полем input[data-person-name] и переключателями type=radio «m» и «f». */
window.RitualNames = (function () {
  'use strict';
  var base = null, hints = [];
  function fold(name) { return String(name || '').trim().toLowerCase().replace(/ё/g, 'е'); }
  function load() {
    if (base) return base;
    base = new Map();
    var src = window.PEOPLE_NAMES || {m: '', f: ''};       // без базы — догадка по окончанию
    var lists = ['m', 'f'].map(function (g) { return src[g].split(/\s+/).filter(Boolean); });
    lists.forEach(function (names, i) {
      names.forEach(function (n) { var key = fold(n); base.set(key, base.has(key) ? 'mf' : 'mf'[i]); });
    });
    // списки чередуются, чтобы в подсказках на одну букву были и мужские, и женские имена
    var seen = new Set(), note = {m: 'м', f: 'ж', mf: 'м · ж'};
    for (var i = 0; i < Math.max(lists[0].length, lists[1].length); i++) lists.forEach(function (names) {
      var key = fold(names[i]);
      if (!key || seen.has(key)) return;
      seen.add(key);
      hints.push({v: names[i], note: note[base.get(key)]});
    });
    return base;
  }
  (window.SUGGEST_LISTS = window.SUGGEST_LISTS || {})['ritual-names'] = function () { load(); return {names: hints}; };
  // имя из базы: целиком или по первому слову («Катя Б.»); null — такого нет
  function known(name) {
    var key = fold(name), first = key.split(/[\s._\-\d]/)[0], names = load();
    var hit = names.has(key) ? key : names.has(first) ? first : '';
    return hit ? {key: hit, g: names.get(hit)[0]} : null;      // имя подходит обоим — мужской
  }
  function gender(name) {
    var hit = known(name);
    return hit ? hit.g : /[аяa]$/.test(fold(name)) ? 'f' : 'm';
  }

  function set(row, g) {
    row.querySelectorAll('input[type=radio]').forEach(function (r) { r.checked = r.value === g; });
    var seg = row.querySelector('.seg');
    if (seg) seg.dispatchEvent(new Event('change'));      // без всплытия: только сдвинуть ползунок переключателя (motion.js)
  }
  function keyOf(name) { var hit = known(name); return hit ? hit.key : fold(name); }
  var last = new WeakMap();      // строка → имя, по которому пол уже стоит: правка «Саша» → «Саша К.» выбор не сбрасывает
  function row(e) { return e.target.matches && e.target.matches('[data-person-name]') ? e.target.closest('[data-person]') : null; }
  document.addEventListener('focusin', function (e) {
    var r = row(e);
    if (r) last.set(r, keyOf(e.target.value));
  });
  function sync(e) {
    var r = row(e);
    if (!r) return;
    var value = e.target.value, key = keyOf(value);
    // незнакомое имя ждёт конца ввода: по недописанному слову пол бы прыгал
    if (!value.trim() || key === last.get(r) || (e.type === 'input' && !known(value))) return;
    last.set(r, key);
    set(r, gender(value));
  }
  document.addEventListener('input', sync);
  document.addEventListener('change', sync);

  // Enter в списке имён — к следующему участнику, а не отправка всей формы. На window: выбор подсказки (suggest.js,
  // на document) успевает раньше и отменяет событие.
  window.addEventListener('keydown', function (e) {
    if (e.key !== 'Enter' || e.defaultPrevented || e.isComposing || !row(e) || !e.target.closest('[data-person-list]')) return;
    e.preventDefault();
    var all = Array.prototype.slice.call(e.target.closest('[data-person-list]').querySelectorAll('[data-person-name]'));
    var next = all[all.indexOf(e.target) + 1];
    if (next) next.focus(); else e.target.blur();
  });
  // список имён, вставленный в одно поле, раскладывается по строкам начиная с него
  document.addEventListener('paste', function (e) {
    var list = row(e) && e.target.closest('[data-person-list]');
    var names = list ? (e.clipboardData.getData('text') || '').split(/[\r\n]+/).map(function (x) { return x.trim(); }).filter(Boolean) : [];
    if (names.length < 2) return;
    e.preventDefault();
    var all = Array.prototype.slice.call(list.querySelectorAll('[data-person-name]')), from = all.indexOf(e.target);
    all.slice(from, from + names.length).forEach(function (input, i) {
      input.value = names[i];
      input.dispatchEvent(new Event('input', {bubbles: true}));       // образец знака считает участников
      input.dispatchEvent(new Event('change', {bubbles: true}));
    });
  });

  return {known: known, gender: gender, set: set};
})();
