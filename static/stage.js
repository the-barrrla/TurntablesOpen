/* Страница Мастера «Сцены за столом» (templates/stage.html, turntables/stage.py): живое окошко сцены, поля, строка «Сейчас на экране».
   Окошко рисует тот же static/tv-stage.js, что и телевизор: данные приходят с /stage/preview и ничего не показывают столу. */
(function () {
  'use strict';
  var root = document.getElementById('sgm'); if (!root || !window.Stage) return;
  var box = document.getElementById('sgm-screen'), err = document.getElementById('sgm-err'), form = root.querySelector('[data-preview-form]'), scene = root.dataset.scene, view = null, last = '', want = 0, shown = null, T;
  function $(id) { return document.getElementById(id); }
  function post(url, fd) { if (!fd.get('csrf_token')) fd.set('csrf_token', root.dataset.csrf); return fetch(url, {method: 'POST', body: fd, credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}}).then(function (r) { return r.json(); }); }
  function say(text) { err.textContent = text || ''; }

  /* ---------- окошко ---------- */
  function draw(data) {
    var st = {key: 'p' + (++want), kind: scene, data: data, age: 0};
    if (scene === 'timer') { st.left = st.total = data.total; }
    shown = data; if (view) view.set(st, true); else view = Stage.mount(box, st);
  }
  function preview(force) {
    var fd = form ? new FormData(form) : new FormData(), sel = root.querySelector('.sgm-clock.sel'); fd.set('kind', scene); fd.delete('hold');
    if (scene === 'doom') { if (!sel) return draw({title: 'Ритуал культа', what: 'Тиамат войдёт в мир', size: 8, filled: 5, was: 4}); fd.set('id', sel.dataset.clock); }
    if (!form && scene !== 'doom') return sample();
    var key = JSON.stringify(Array.from(fd.entries())); if (!force && key === last) return; last = key;
    post(root.dataset.preview, fd).then(function (j) { if (key !== last) return; if (j.ok) { say(''); draw(j.data); } else if (!view) sample(); }).catch(function () { say('Нет связи с сайтом'); });
  }
  // пока поля пустые, окошко показывает пример, а не чёрный прямоугольник
  function sample() {
    var S = {arrive: {name: 'Невервинтер', sub: 'Город искусных рук', view: 'arr-city', n: 4}, voice: {text: 'Один из вас уже обещан мне…', who: '', tone: 'ghost'}, fallen: {heroes: [{name: 'Имя героя', note: 'Созвездие у каждого своё'}]},
      foe: {look: 'dragon', hue: 'fire', eye: 'amber', place: 'abyss', opt: {horns: 'back', crest: 1}, name: 'Имя врага', title: ''}, credits: {camp: 'Кампания', ses: 'Сессия', title: '', blocks: [], end: 'Продолжение следует', n: 4, roll: 8}};
    if (S[scene]) draw(S[scene]);
  }
  function soon() { clearTimeout(T); T = setTimeout(preview, 350); }
  $('sgm-again').addEventListener('click', function () { if (shown) draw(shown); else preview(true); });
  // картинки видов лежат вне формы (form=), поэтому слушаем всю страницу
  ['input', 'change'].forEach(function (ev) { root.addEventListener(ev, function (e) { if (form && e.target.form === form) soon(); }); });

  /* ---------- поля сцен ---------- */
  var who = $('sgm-who'), over = $('sgm-over'), min = $('sgm-min');
  var taken = who ? who.value.trim() : '';                    // существо, чьи имя и облик уже в полях: уход с поля не должен затирать поправленное
  function pick(value, name) {
    fetch(root.dataset.foe + '?who=' + encodeURIComponent(value) + (name ? '&name=' + encodeURIComponent(name) : ''), {credentials: 'same-origin'}).then(function (r) { return r.json(); }).then(function (j) {
      var f = j.foe; if (!f) { $('sgm-ref').value = ''; if (name) { $('sgm-name').value = name; who.value = ''; } preview(); return; }
      $('sgm-ref').value = f.ref; who.value = f.who; taken = f.who; $('sgm-name').value = f.name; $('sgm-title').value = f.title;
      $('sgm-look').value = f.look.pick || ''; $('sgm-place').value = f.look.place; $('sgm-hue').value = f.look.hue; $('sgm-eye').value = f.look.eye;
      preview();
    }).catch(function () { say('Нет связи с сайтом'); });
  }
  if (who) {
    who.addEventListener('suggest-pick', function (e) { pick(e.detail && e.detail.ref || who.value); });
    who.addEventListener('change', function () { var v = who.value.trim(); if (v && v === taken) return; taken = v; if (v) pick(v); else $('sgm-ref').value = ''; });
    root.addEventListener('click', function (e) { var b = e.target.closest('[data-foe-who]'); if (b) pick(b.dataset.foeWho, b.dataset.foeName); });
  }
  if (over) root.addEventListener('change', function (e) {
    if (e.target.name !== 'view') return;
    over.dataset.overs.split(';').forEach(function (x) { x = x.split('='); if (x[0] === e.target.value) over.placeholder = x[1]; });
  });
  if (min) {
    var segs = form.querySelectorAll('[data-min]'), mark = function () { segs.forEach(function (b) { b.setAttribute('aria-pressed', b.dataset.min === min.value.trim() ? 'true' : 'false'); }); };
    segs.forEach(function (b) { b.addEventListener('click', function () { min.value = b.dataset.min; mark(); soon(); }); }); min.addEventListener('input', mark);
  }
  if (scene === 'doom') {
    var clocks = root.querySelectorAll('.sgm-clock'), choose = function (li) { clocks.forEach(function (x) { x.classList.toggle('sel', x === li); }); preview(true); };
    clocks.forEach(function (li) { li.addEventListener('click', function (e) { if (!e.target.closest('button')) choose(li); }); });
    if (clocks.length) { var id = sessionStorage.getItem('sgm-clock'), li = root.querySelector('.sgm-clock[data-clock="' + (/^\d+$/.test(id || '') ? id : '0') + '"]'); (li || clocks[0]).classList.add('sel'); }
  }

  /* ---------- сейчас на экране ---------- */
  var live = null, at = 0;
  function left() { if (!live) return null; var go = (performance.now() - at) / 1000; if (live.kind === 'timer') return live.paused ? live.left : live.left - go; return live.secs == null ? null : live.secs - live.age - go; }
  function bar() {
    var box = $('sgm-now'), l = left(), tm = live && live.kind === 'timer'; box.hidden = !live; if (!live) return;
    var d = live.data; $('sgm-now-name').textContent = live.name + (d.name || d.title ? ': ' + (d.name || d.title) : '');
    $('sgm-now-left').textContent = l == null ? '' : tm ? (l <= 0 ? d.over : Math.floor(Math.ceil(l) / 60) + ':' + ('0' + Math.ceil(l) % 60).slice(-2)) : l > 0 ? 'уйдёт через ' + Math.ceil(l) + ' с' : '';
    $('sgm-tm').hidden = !tm || l <= 0; $('sgm-pause').textContent = live.paused ? 'Продолжить' : 'Пауза'; $('sgm-hold').textContent = live.hold ? 'Пусть уйдёт сама' : 'Держать';
  }
  function take(st) { live = st; at = performance.now(); bar(); }
  var boot = $('sgm-live'); if (boot) take(JSON.parse(boot.textContent));
  setInterval(bar, 250);
  setInterval(function () { if (!document.hidden) fetch(root.dataset.now, {credentials: 'same-origin'}).then(function (r) { return r.json(); }).then(function (j) { take(j.stage); }).catch(function () { /* повторится */ }); }, 2500);
  $('sgm-now').addEventListener('click', function (e) {
    var b = e.target.closest('[data-act]'); if (!b) return; var fd = new FormData(), act = b.dataset.act;
    fd.set('action', act === 'pause' && live.paused ? 'resume' : act); if (act === 'hold') fd.set('on', live.hold ? '0' : '1');
    post(root.dataset.url, fd).then(function (j) { if (j.error) say(j.error); take(j.stage); }).catch(function () { say('Нет связи с сайтом'); });
  });

  /* ---------- отправка: показ — без перезагрузки, правка списков — с ней ---------- */
  root.addEventListener('submit', function (e) {
    var f = e.target, b = e.submitter; if (!f.matches('[data-stage]') || e.defaultPrevented) return; e.preventDefault();
    var fd = new FormData(f), act = b ? b.value : 'show'; fd.set('action', act); clearTimeout(T);
    if (f.contains(root.querySelector('[data-foe-who]')) || who) { if (!who.value.trim()) fd.set('ref', ''); }
    if (b) b.disabled = true; if (fd.get('id') && scene === 'doom') sessionStorage.setItem('sgm-clock', fd.get('id'));
    post(root.dataset.url, fd).then(function (j) {
      if (b) b.disabled = false; if (!j.ok) return say(j.error || 'Не получилось'); say(''); take(j.stage);
      if (act !== 'show' && act !== 'clock_show') location.reload(); else if (window.Toast && Toast.ok) Toast.ok('На экране');
    }).catch(function () { if (b) b.disabled = false; say('Нет связи с сайтом'); });
  });
  // на телефоне плитки едут вбок: выбранная должна быть видна
  var tiles = root.querySelector('.sgm-tiles'), on = tiles && tiles.querySelector('[aria-current]'); if (on && tiles.scrollWidth > tiles.clientWidth) tiles.scrollLeft = on.offsetLeft - (tiles.clientWidth - on.offsetWidth) / 2;
  preview(true);
})();
