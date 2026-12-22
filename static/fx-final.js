/* Финальная анимация добивания врага или НПС.
   Сервер помечает строку боя data-fx-final="счётчик.вид.подтип.типы.крит.степень" на 15 секунд после добивания; дальше строка остаётся «павшей» (.fallen).
   FX.finals(корень) играет финал один раз на устройстве (по счётчику), затем переводит строку в вид «павший». Пока финал один — «когти»;
   ролики по оружию, типу урона и заклинаниям добавляются через FX.FINALS[ключ] (шаги 9–10 плана). */
(function () {
  'use strict';
  var FX = window.FX;
  if (!FX || !FX.CARDS) return;
  var doc = document, H = FX.h, playing = {};
  FX.FINALS = FX.FINALS || {};

  // запасной финал: когти — три-четыре красные полосы по строке
  FX.CARDS.final = {dur: 1900, build: function (d) {
    var h = '<span class="fxc-tint fxc-dmg"></span><span style="inset:0" class="big">' + H.times(4, function (i, n) {
      return '<i class="fxc-slash" style="--y:' + ((i - (n - 1) / 2) * 16) + 'px;--d:' + (i * .07).toFixed(2) + 's"></i>'; }) + '</span>' +
      H.center(H.burst('fx-p fxc-shard', 12, 80, '--fx-c:var(--red);--d:.1s;'));
    return {html: h, host: 'fx-shake-big', sound: 'heavy', tier: 'heavy'};
  }};

  // «Оглушить, а не убить»: плашка «оглушён» посреди строки, вокруг неё кружат звёздочки, удар мягкий; звук свой — «бум» и кружащиеся звёздочки (оформление — fx-final.css)
  FX.CARDS.ko = {dur: 1700, build: function () {
    var h = '<span class="fxc-tint fx-ko-tint"></span><span style="inset:0" class="big fx-ko"><b class="fx-ko-word">оглушён</b>' + H.times(5, function (i, n) {
      return '<i class="fx-ko-star" style="--p:-' + (1.2 * i / n).toFixed(2) + 's">✦</i>'; }) + '</span>';
    return {html: h, host: 'fx-shake', sound: 'ko', tier: 'light'};
  }};
  // глухой мягкий удар, потом три звёздочки кружат вниз-вверх и звон тает
  FX.TUNES.ko = function (a) {
    FX.tone(a, 110, 0, .28, 'sine', .3, 55); FX.noise(a, 0, .09, .16, 700);
    [1568, 1319, 1760, 1397, 1976].forEach(function (f, i) { FX.tone(a, f, .2 + i * .11, .5, 'sine', .045); });
    FX.tone(a, 2093, .78, 1, 'sine', .02);
  };

  // «Оглушён» на строке боя — свой финал вместо карточки (на движке fx-finish.js): строку отбрасывает ударом, она качается,
  // вокруг имени кольцом кружат звёздочки (внизу ближе и ярче, вверху дальше и тусклее), пометка «оглушён» у хитов вспыхивает золотом;
  // потом звёздочки гаснут, строка оседает и приглушается, и под гаснущей копией уже стоит строка оглушённого — без мигания.
  // Без «последнего вздоха»: враг жив. Оформление звёздочек и пометки — fx-final.css (.fxf-ko-*).
  if (FX.FINALS) {
    FX.FINALS.ko = function (c) {
      c.breath = function () {};
      c.len = 3.4;
      c.sound('fin-ko');
      var p = c.piece(), pr = p.getBoundingClientRect(), i, k;
      function mid(q) { return q && q.width ? [q.left - pr.left + q.width / 2, q.top - pr.top + q.height / 2, q.width] : null; }
      var who = p.querySelector('.who, .tv-cb-name'), nm = null;
      if (who) {                                // имя — до пометки «враг» (у Мастера в той же клетке ещё КД, кнопки и счётчики)
        var rg = doc.createRange(), tag = who.querySelector('.kind-tag');
        if (tag) { rg.setStart(who, 0); rg.setEndBefore(tag); } else rg.selectNodeContents(who);
        nm = mid(rg.getBoundingClientRect());
      }
      nm = nm || [c.w * .3, c.h / 2, 80];
      // строку отбрасывает и качает, потом она оседает и сереет — как павшая строка, в которую перейдёт
      p.style.transformOrigin = nm[0].toFixed(1) + 'px ' + c.h + 'px';
      var sway = [[0, 0], [14, -7], [-9, 5], [6, -3.5], [-4, 2.5], [2.5, -1.5], [-1, .8], [0, 0]], fr = [];
      sway.forEach(function (s, j) { fr.push({transform: 'translateX(' + s[0] + 'px) skewX(' + s[1] + 'deg)', filter: 'grayscale(0)', opacity: 1, offset: j ? [0, .05, .13, .23, .34, .45, .56, .68][j] : 0, easing: 'ease-in-out'}); });
      fr.push({transform: 'translateY(2px)', filter: 'grayscale(.5)', opacity: .75, offset: 1});          // как строка оглушённого (.fallen.knocked)
      c.anim(p, fr, {dur: 3.1, ease: 'linear'});
      // звёздочки: кольцо вокруг имени, два оборота, затем опускаются и гаснут; живут внутри копии строки — качаются вместе с ней
      var n = 5, rx = Math.max(nm[2] / 2 + 20, 48), ry = Math.max(8, Math.min(13, c.h * .3)), T = 2.3, END = 2.8, steps = 40;
      for (i = 0; i < n; i++) {
        var st = doc.createElement('i'); st.className = 'fxf-ko-star'; st.textContent = '\u2726'; p.appendChild(st);
        var ph = i / n * Math.PI * 2, f = [], x, y, a, front;
        for (k = 0; k <= steps; k++) {
          a = ph + 2 * Math.PI * 2 * k / steps; x = nm[0] + Math.cos(a) * rx; y = nm[1] + Math.sin(a) * ry; front = Math.sin(a);
          f.push({transform: 'translate(' + x.toFixed(1) + 'px,' + y.toFixed(1) + 'px) translate(-50%,-50%) scale(' + (k ? .85 + .25 * front : .2).toFixed(2) + ')',
            opacity: k ? (.55 + .45 * front).toFixed(2) : 0, offset: T / END * k / steps});
        }
        f.push({transform: 'translate(' + x.toFixed(1) + 'px,' + (y + 14).toFixed(1) + 'px) translate(-50%,-50%) scale(.6)', opacity: 0, offset: 1});
        c.anim(st, f, {delay: .12, dur: END, ease: 'linear'});
      }
      // пометка «оглушён» у хитов вспыхивает золотом (в строке её нет — например, в лаборатории — ставим в клетку хитов копии)
      var mk = p.querySelector('.ko-mark');
      if (!mk) {
        var cell = p.querySelector('.cb-hp, .hp-cell, .tv-cb-hp') || [].filter.call(p.querySelectorAll('td'), function (td) { return !td.matches('.turn-mark, .who, .row-tools'); }).pop();
        if (cell) { cell.textContent = ''; mk = doc.createElement('span'); mk.className = 'ko-mark'; mk.textContent = 'оглушён'; cell.appendChild(mk); }
      }
      if (mk) {
        mk.classList.add('fxf-ko-mark');
        // узкая клетка у края строки: вспышку — левее, чтобы не обрезалась (середина от масштаба не зависит, ширина — без него)
        var mr = mk.getBoundingClientRect(), mw = mk.offsetWidth, over = mr.left + mr.width / 2 + mw * .7 + 12 - Math.min(pr.right, (c.root || p).getBoundingClientRect().right);
        if (over > 0) { mk.style.position = 'relative'; mk.style.left = (-over).toFixed(1) + 'px'; }
        if (FX.speed !== 1) mk.getAnimations().forEach(function (an) { an.playbackRate = FX.speed; });
      }
      // павшая строка встаёт под копию, пока та гаснет (иначе строка на миг пропадает); её обычное плавное появление не нужно
      var el = c.el;
      c.later(c.len, function () {
        el.classList.remove('fx-gone', 'dying'); el.classList.add('fallen', 'knocked', 'fxf-ko-shown');
        var h1 = el.getBoundingClientRect().height;          // павшая строка ниже ростом: копия съезжает к её середине, чтобы текст не двоился
        if (h1 && Math.abs(h1 - c.h) > 1) c.anim(c.box, [{translate: '0 0'}, {translate: '0 ' + ((h1 - c.h) / 2).toFixed(1) + 'px'}], {dur: .2});
      });
    };
    FX.FINALS.ko.fam = 'ko';
  }
  // удар и звёздочки, а в конце — мягкое «оседание» вниз
  FX.TUNES['fin-ko'] = function (a) {
    FX.TUNES.ko(a);
    FX.tone(a, 392, 2.3, .7, 'sine', .05, 196); FX.tone(a, 294, 2.5, .8, 'triangle', .03, 147);
  };

  function parse(s) {
    var p = String(s || '').split('.');
    return {n: p[0], k: p[1] || '', s: p[2] || '', t: p[3] ? p[3].split('+') : [], c: p[4] === '1', tier: +p[5] || 0};
  }
  function settle(n) {
    doc.querySelectorAll('[data-fx-final^="' + n + '."]').forEach(function (el) { el.classList.remove('dying', 'fx-gone'); el.classList.add('fallen', 'fallen-in'); });      // fallen-in: плавное появление павшей строки
    delete playing[n];
  }
  function visible(el) { return !!(el.offsetWidth || el.offsetHeight || el.getClientRects().length) && !el.closest('[hidden], dialog:not([open])'); }

  // идёт полноэкранная сцена (начало боя, новая глава, добыча…) — финал ждёт её конца, иначе строка разлетается поверх сцены
  var waiting = false;
  function seen(n) { try { return !!localStorage.getItem('seen:final-' + n); } catch (e) { return false; } }   // только посмотреть, не отмечая (FX.seenOnce отмечает)
  function sceneOn() { return !!(FX.playing && FX.playing()); }
  if (FX.onIdle) FX.onIdle(function () { if (waiting) { waiting = false; FX.finals(); } });

  FX.finals = function (root) {
    (root || doc).querySelectorAll('[data-fx-final]').forEach(function (el) {
      var hit = parse(el.dataset.fxFinal), n = hit.n;
      if (playing[n]) { el.classList.add('fx-gone'); return; }  // уже идёт; строку заменило обновление страницы — прячем новую, пока финал не закончится
      if (sceneOn() && visible(el) && !seen(n)) { waiting = true; return; }        // строка остаётся как есть; финал сыграет после сцены
      if (!visible(el) || FX.seenOnce('final-' + n) || (window.Calm && window.Calm.on())) {          // тихая сессия: строка просто гаснет
        el.classList.remove('dying'); el.classList.add('fallen'); return; }
      playing[n] = true;
      if (hit.k === 'ko') {                    // «Оглушить, а не убить»: свой финал на строке, без движка — карточка со звёздочками
        if (FX.finish && FX.FINALS.ko) { FX.finish(el, hit, {recipe: 'ko', onDone: function () { settle(n); }}); return; }
        FX.card(el, 'ko', {hit: hit});
        setTimeout(function () { settle(n); }, FX.CARDS.ko.dur / (FX.speed || 1) + 150);
        return;
      }
      if (FX.finish) { FX.finish(el, hit, {tier: hit.tier, onDone: function () { settle(n); }}); return; }          // движок финалов (fx-finish.js)
      FX.card(el, 'final', {hit: hit});                                                                             // старые устройства: запасные когти
      setTimeout(function () { settle(n); }, FX.CARDS.final.dur / (FX.speed || 1) + 150);
    });
  };
})();
