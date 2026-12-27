/* Окно НПС.
   «Так увидят игроки»: строка превью — кнопка-переключатель для скрытого show_<поле>; значения обновляются по мере ввода.
   Режим «Быстрый / Полный», отношение чипами, «Взять из бестиария» (хиты и КД), «Случайный НПС» (имя по расе, занятие, черта,
   крючок — в заметки Мастера), «Вывести в сцену сразу» в быстром режиме. */
(function () {
  'use strict';
  var me = document.currentScript, form = document.querySelector('.npc-win');
  if (!form) return;
  var $ = function (s, r) { return (r || form).querySelector(s); };
  var all = function (s) { return Array.prototype.slice.call(form.querySelectorAll(s)); };

  /* ---------- превью: открыть или спрятать строку ---------- */
  function box(key) { return form.querySelector('input[type=checkbox][name="show_' + key + '"]'); }
  function setShown(row, on) {
    row.setAttribute('aria-pressed', on ? 'true' : 'false');
    var b = box(row.dataset.key); if (b) b.checked = on;
  }
  all('.np-row').forEach(function (row) {
    row.addEventListener('click', function () {
      setShown(row, row.getAttribute('aria-pressed') !== 'true');
      form.dispatchEvent(new Event('change', {bubbles: true}));       // «Не сохранено» (data-unsaved)
    });
  });
  all('[data-all]').forEach(function (b) {
    b.addEventListener('click', function () { all('.np-row').forEach(function (r) { setShown(r, b.dataset.all === '1'); }); form.dispatchEvent(new Event('change', {bubbles: true})); });
  });
  function sync(el) {
    var v = form.querySelector('.np-v[data-for="' + el.name + '"]'); if (!v) return;
    v.textContent = (el.value || '').trim() || '—';
  }
  form.addEventListener('input', function (e) { if (e.target.name) sync(e.target); });
  form.addEventListener('change', function (e) {
    if (e.target.name) sync(e.target);
    if (e.target.name === 'attitude') markAtt();
  });
  // портрет: новая картинка, кадр или форма края — и в превью; окно кадра новой картинки начинает с нынешней формы
  var pv = document.getElementById('portrait-preview'), npImg = document.getElementById('np-img'),
      file = document.getElementById('f-portrait'), noPic = document.getElementById('portrait-empty-tpl');
  function syncPic() {
    var img = document.getElementById('portrait-preview'), pic = null;
    if (img && img.tagName === 'IMG') { pic = document.createElement('img'); pic.className = img.className; pic.alt = ''; pic.src = img.src; }
    else if (noPic) pic = noPic.content.querySelector('svg').cloneNode(true);
    if (pic) npImg.replaceChildren(pic);
    if (file) file.dataset.cropMask = img && img.tagName === 'IMG' ? img.className : '';
  }
  if (pv && npImg && window.MutationObserver) {
    syncPic();
    new MutationObserver(function () {
      syncPic();
      form.dispatchEvent(new Event('change', {bubbles: true}));       // «Не сохранено» (data-unsaved)
    }).observe(pv.parentNode, {childList: true, subtree: true, attributes: true, attributeFilter: ['src', 'class']});
  }

  /* ---------- быстрый / полный ---------- */
  all('.npc-mode [data-mode]').forEach(function (b) {
    b.addEventListener('click', function () {
      form.classList.toggle('is-quick', b.dataset.mode === 'quick');
      all('.npc-mode [data-mode]').forEach(function (x) { x.setAttribute('aria-pressed', x === b ? 'true' : 'false'); });
    });
  });

  /* ---------- отношение чипами ---------- */
  var att = form.querySelector('[name=attitude]');
  function markAtt() {
    all('.att-chip').forEach(function (c) { c.setAttribute('aria-pressed', att && att.value.trim() === c.dataset.att ? 'true' : 'false'); });
  }
  all('.att-chip').forEach(function (c) {
    c.addEventListener('click', function () {
      if (!att) return;
      att.value = att.value.trim() === c.dataset.att ? '' : c.dataset.att;
      att.dispatchEvent(new Event('input', {bubbles: true})); att.dispatchEvent(new Event('change', {bubbles: true}));
    });
  });

  /* ---------- быстрый режим: «Вывести в сцену сразу» ---------- */
  form.addEventListener('submit', function () {
    var go = document.getElementById('npc-to-scene');
    if (!go || !go.checked || !form.classList.contains('is-quick')) return;
    var scene = form.querySelector('input[name=place][value=scene]'); if (scene) scene.checked = true;
    var listed = form.querySelector('input[name=listed]'); if (listed) listed.checked = true;
    ['portrait', 'name', 'occupation', 'attitude'].forEach(function (k) { var b = box(k); if (b) b.checked = true; });
  });

  /* ---------- взять из бестиария: хиты и КД ---------- */
  var beast = document.getElementById('npc-beast'), beasts = null;
  function loadBeasts() {
    if (beasts || !me) return;
    beasts = [];
    fetch(me.dataset.beasts, {credentials: 'same-origin'}).then(function (r) { return r.json(); }).then(function (j) {
      beasts = j.monsters || [];
    }).catch(function () { beasts = null; });
  }
  if (beast) {
    beast.addEventListener('focus', loadBeasts);
    beast.addEventListener('suggest-pick', function (e) {
      var m = (beasts || []).filter(function (x) { return x.ref === e.detail.ref; })[0]; if (!m) return;
      [['hp', m.hp], ['ac', m.ac]].forEach(function (p) {
        var f = form.querySelector('[name=' + p[0] + ']'); if (f && p[1] != null) { f.value = p[1]; f.dispatchEvent(new Event('input', {bubbles: true})); }
      });
      if (window.Toast) Toast.ok('Хиты и КД взяты у «' + m.name.replace(' ★', '') + '»');
    });
  }

  /* ---------- случайный НПС ---------- */
  var RACES = [['человек', 'human'], ['эльф', 'elf'], ['дварф', 'dwarf'], ['полурослик', 'halfling'], ['гном', 'gnome'],
               ['полуэльф', 'half-elf'], ['полуорк', 'half-orc'], ['тифлинг', 'tiefling'], ['драконорождённый', 'dragonborn']];
  var JOBS = ['трактирщик', 'кузнец', 'стражник', 'торговец пряностями', 'жрец', 'охотник', 'контрабандист', 'травница', 'писарь', 'моряк',
              'наёмник', 'менестрель', 'рыбак', 'алхимик', 'конюх', 'гадалка', 'сборщик податей', 'библиотекарь', 'могильщик', 'паромщик'];
  var TRAITS = ['говорит загадками и смеётся невпопад', 'подозрителен к чужакам, но любит сладкое', 'громкий, щедрый, хвастливый',
                'тихий и наблюдательный, всё записывает', 'вечно торопится и путает имена', 'набожен и суеверен', 'остроумен и язвителен',
                'устал от жизни, но честен', 'любопытен до неприличия', 'вежлив до приторности — что-то скрывает'];
  var HOOKS = ['задолжал опасным людям и ищет защитников', 'видел, кто ограбил храм, но боится говорить', 'прячет в подвале раненого незнакомца',
               'продаёт карту, которая ведёт не туда', 'ищет пропавшую сестру', 'тайно служит культу', 'знает обходную тропу через перевал',
               'хранит письмо, адресованное одному из героев'];
  var pick = function (a) { return a[Math.floor(Math.random() * a.length)]; };
  var NAMES = null;
  function setVal(name, v) {
    var f = form.querySelector('[name=' + name + ']'); if (!f) return;
    f.value = v; f.dispatchEvent(new Event('input', {bubbles: true})); f.dispatchEvent(new Event('change', {bubbles: true}));
  }
  function randomize() {
    var raceF = form.querySelector('[name=race]'), raceTxt = ((raceF && raceF.value) || '').toLowerCase();
    var race = RACES.filter(function (r) { return raceTxt && raceTxt.indexOf(r[0].slice(0, 6)) === 0; })[0];
    if (!race) { race = pick(RACES); setVal('race', race[0][0].toUpperCase() + race[0].slice(1)); }
    var female = Math.random() < .5;
    setVal('gender', female ? 'женский' : 'мужской');
    var styles = (NAMES.race_styles[race[1]] || NAMES.race_styles.human).map(function (id) { return NAMES.styles.filter(function (s) { return s.id === id; })[0]; }).filter(Boolean);
    var st = pick(styles);
    setVal('name', pick(female ? st.f : st.m));
    setVal('occupation', pick(JOBS));
    setVal('personality', pick(TRAITS));
    var notes = form.querySelector('[name=gm_notes]');
    if (notes && !notes.value.trim()) setVal('gm_notes', 'Крючок: ' + pick(HOOKS) + '.');
  }
  var rnd = document.getElementById('npc-random');
  if (rnd) rnd.addEventListener('click', function () {
    if (NAMES) return randomize();
    fetch(me.dataset.names).then(function (r) { return r.json(); }).then(function (j) { NAMES = j; randomize(); })
      .catch(function () { if (window.Toast) Toast.error('Не удалось загрузить имена'); });
  });
})();
