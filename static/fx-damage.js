/* Анимации урона по виду удара: оружие, тип урона, заклинание.
   Подключается после fx.js. Реестр FX.DMG выбирает ролик по тому, чем нанесён удар (hit из снимка карточки);
   если ролика нет — карточка играет прежние «когти». Ролики добавляются так:
     FX.DMG.add('w:longsword', function (d, tier, delay) { return {html: '…', host: 'fx-shake', sound: 'dmg-blade'}; });
   Ключи: «вид:подтип» (w:longsword, s:fireball, n:bite, f:divine-smite, e:fall) или «type:fire» (по типу урона).
   d — данные удара (amount, shield, broke, hit …), tier — light | normal | heavy, delay — задержка щита (с). */
(function () {
  'use strict';
  var FX = window.FX;
  if (!FX || !FX.h) return;
  var H = FX.h, reg = {};
  var DMG = FX.DMG = {};

  // цвет эффекта по типу урона (токены в fx-damage.css)
  var COLOR = {slash: 'steel', pierce: 'steel', bludg: 'steel', fire: 'fire', cold: 'cold', lightning: 'lightning', thunder: 'thunder',
               acid: 'acid', poison: 'poison', necrotic: 'necrotic', radiant: 'radiant', force: 'force', psychic: 'psychic'};
  DMG.color = function (hit) { return 'var(--fx-' + (COLOR[hit && hit.t && hit.t[0]] || 'steel') + ')'; };

  // цвет кромки экрана владельца и каёмки щита по типу урона; для физического урона — обычные (красная, синяя)
  DMG.edgeColor = function (hit) { var t = hit && hit.t && hit.t[0]; return t && COLOR[t] !== 'steel' && COLOR[t] ? 'var(--fx-' + COLOR[t] + ')' : ''; };
  DMG.tint = function (hit) { var c = DMG.edgeColor(hit); return c ? ' style="--sc:' + c + '"' : ''; };

  DMG.add = function (key, fn) { reg[key] = fn; };
  DMG.has = function (key) { return !!reg[key]; };
  DMG.keys = function () { return Object.keys(reg); };

  // ролик для удара: сначала по подтипу (оружие, заклинание …), затем по типу урона; нет — null (останутся когти)
  DMG.recipe = function (hit) {
    if (!hit) return null;
    var keys = [];
    if (hit.s) keys.push(hit.k + ':' + hit.s);
    if (hit.k !== 'n') (hit.t || []).forEach(function (t) { keys.push('type:' + t); });      // природное оружие без своего ролика — когти
    for (var i = 0; i < keys.length; i++) if (reg[keys[i]]) {
      var main = reg[keys[i]], second = keys[i].indexOf('type:') === 0 && hit.t && hit.t.length > 1 ? reg['type:' + hit.t[1]] : null;
      if (!second) return main;
      return function (d, tier, delay) {                    // два типа в одном ударе: главный полностью, второй — тоньше и без звука
        var a = main(d, tier, delay), b = second(d, 'light', delay + .05);
        a.html += b.html;
        if (a.run || b.run) { var ra = a.run, rb = b.run; a.run = function (layer) { var s1 = ra && ra(layer), s2 = rb && rb(layer); return function () { if (s1) s1(); if (s2) s2(); }; }; }
        return a;
      };
    }
    return null;
  };

  // сдвиг степени: критический и уязвимость — на единицу вверх, сопротивление — вниз
  DMG.shift = function (hit) { return (hit && hit.c ? 1 : 0) + (hit && hit.m === 'v' ? 1 : 0) - (hit && hit.m === 'r' ? 1 : 0); };

  // критический удар: золотая звезда и искры в точке удара, без текста
  DMG.crit = function () {
    return H.center('<i class="fxc-crit">' + H.ICON.star4 + '</i>' + H.burst('fx-p fxc-glint', 10, 64, '--d:.12s;'));
  };

  // иммунитет: хиты не изменились, но удар был — искры отскакивают от рамки цветом типа урона
  FX.CARDS.blocked = {dur: 1300, build: function (d) {
    var c = DMG.color(d.hit);
    return {html: '<span class="fxc-block" style="--fxt:' + c + '"></span>' + H.center(H.burst('fx-p fxc-shard', 10, 72, '--fx-c:' + c + ';--d:.1s;')),
            host: 'fx-nudge', sound: 'dmg-block', tier: 'light'};
  }};
})();
