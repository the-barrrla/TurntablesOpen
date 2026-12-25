/* Ликантропия (turntables/lycanthropy.py): сцены превращения и окно игрока «Принять или бороться».
   lyc-turn — луна встаёт за фигурой, в тени загораются глаза, на луне проступает след зверя. У хозяина героя (mine) своя: он видит
   луну изнутри, свет сужается до зрачка, края режут следы когтей. lyc-back — луна уходит, след тает, фигура стоит в рассвете.
   Знак зверя один на всех — след лапы (решение Мастера 20.12.2026). Звуки готовые: shape-enter и shape-revert.
   Файл идёт после fx-moments.js, на сайте ещё и после afflictions.js. */
(function () {
  'use strict';
  var FX = window.FX, W = window.Wounds;
  function esc(s) { return String(s === null || s === undefined ? '' : s).replace(/[&<>"']/g, function (m) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[m]; }); }

  if (FX && FX.SCENES && FX.h) {
    var H = FX.h;
    var PAW = '<svg viewBox="0 0 100 90" aria-hidden="true"><ellipse cx="50" cy="66" rx="21" ry="17"/><ellipse cx="25" cy="42" rx="8.5" ry="11" transform="rotate(-18 25 42)"/>' +
      '<ellipse cx="41" cy="28" rx="8.5" ry="11.5" transform="rotate(-6 41 28)"/><ellipse cx="59" cy="28" rx="8.5" ry="11.5" transform="rotate(6 59 28)"/><ellipse cx="75" cy="42" rx="8.5" ry="11" transform="rotate(18 75 42)"/></svg>';
    var MAN = '<svg viewBox="0 0 80 120" aria-hidden="true"><path d="M39 8C46 9 50 15 50 22C50 28 48 32 45 34C55 36 60 42 62 51L66 82L72 114Q55 110 40 114Q24 110 8 114L14 82L18 51C20 42 25 36 34 34C31 31 29 27 30 22C30 14 33 8 39 8Z"/>' +
      '<g class="lyc-eyes"><ellipse cx="35.5" cy="21" rx="2" ry="1.3"/><ellipse cx="44" cy="21" rx="2" ry="1.3"/></g></svg>';
    var motes = function () {
      return H.times(26, function () {
        return '<i class="fx-p lyc-mote" style="left:' + H.rnd(6, 94).toFixed(1) + '%;top:' + H.rnd(30, 96).toFixed(1) + '%;--s:' + H.rnd(.18, .5).toFixed(2) + 'em;--dy:-' + H.rnd(3, 9).toFixed(1) + 'em;--d:' + H.rnd(0, 1.6).toFixed(2) + 's"></i>';
      });
    };
    var form = function (d) { return d.form === 'hybrid' ? (d.beast || 'зверь') + ', гибрид' : d.beast || 'зверь'; };
    var LEAD = {gm: 'До возвращения облика героя ведёт Мастер', goal: 'Ваша тайная цель ждёт в карточке', '': 'Облик ваш'};

    FX.SCENES['lyc-turn'] = {dur: 4200, sound: 'shape-enter', build: function (d) {
      if (d.mine) {
        return {cls: 'fxs-lyc is-mine', html: '<div class="lyc-sky"></div><div class="lyc-in"><i class="lyc-disc"></i><i class="lyc-pupil"></i></div>' +
          H.times(4, function (i) { return '<i class="lyc-claw" style="--i:' + i + '"></i>'; }) + '<i class="lyc-edge"></i>' +
          '<div class="fxs-center lyc-words"><div class="fxs-title">' + (d.by === 'moon' ? 'Луна взяла своё' : 'Вы меняетесь') + '</div><div class="fxs-sub">Ваш облик: ' + esc(form(d)) + '. ' + LEAD[d.ctl || ''] + '</div></div>'};
      }
      return {cls: 'fxs-lyc is-turn', html: '<div class="lyc-sky"></div>' + motes() + '<div class="fxs-center"><div class="lyc-stage"><i class="lyc-moon"></i><span class="lyc-paw">' + PAW + '</span><span class="lyc-man">' + MAN +
        '</span><i class="lyc-mist"></i></div><div class="fxs-title">' + (d.by === 'moon' ? 'Полнолуние' : 'Зверь внутри') + '</div><div class="fxs-sub">' + esc(d.who || '') + ' <span class="lyc-arrow">→</span> ' + esc(form(d)) + '</div></div>'};
    }};
    FX.SCENES['lyc-back'] = {dur: 3600, sound: 'shape-revert', build: function (d) {
      return {cls: 'fxs-lyc is-back' + (d.mine ? ' is-own' : ''), html: '<div class="lyc-sky"></div>' + motes() + '<div class="fxs-center"><div class="lyc-stage"><i class="lyc-moon"></i><span class="lyc-paw">' + PAW + '</span><span class="lyc-man">' + MAN +
        '</span><i class="lyc-mist"></i></div><div class="fxs-title">' + (d.by === 'moon' ? 'Рассвет' : 'Облик вернулся') + '</div><div class="fxs-sub">' + (d.mine ? 'Вы снова владеете собой' : esc(d.who || '') + ' снова в своём облике') + '</div></div>'};
    }};
  }
  if (!W) return;

  /* ---------- «Принять или бороться»: ответ уходит Мастеру, последствия решает он ---------- */
  W.win.lycask = function (c, box, k) {
    function way(v, name, text) { return '<label class="lyc-way plate"><input type="radio" name="pick" value="' + v + '" required><span><b>' + name + '</b><small>' + esc(text) + '</small></span></label>'; }
    return {h: '<div class="check-card roll-card rq-card aff-note is-lyc lyc-ask"><span class="aff-ic">' + window.ic('u-moon') + '</span><h2>' + esc(c.title) + '</h2><p class="rq-hero">' + esc(c.name) + '</p>' +
      '<p class="rq-what">' + esc(c.text) + '</p><form class="check-form"><div class="lyc-ways">' + way('fight', 'Бороться', c.fight) + way('accept', 'Принять', c.accept) + '</div>' +
      '<div class="row check-btns"><button class="btn">Ответить Мастеру</button>' + k.later(c) + '</div></form></div>',
      after: function (f) {
        f.addEventListener('submit', function (e) { e.preventDefault(); var v = f.querySelector('input:checked'); if (!v) return; var fd = new FormData(); fd.set('pick', v.value); k.post(c.url, fd, c.key); });
      }};
  };
})();
