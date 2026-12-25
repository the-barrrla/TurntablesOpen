/* Игры в таверне, продолжение: «Ставка трёх драконов», драконьи шахматы, крысиные бега, напёрстки, кулачный круг на планшете.
   Стол, деньги и связь — static/tavern-games.js; он зовёт отсюда части экрана и передаёт себя (T). Рисунки — static/tavern-art.js.
   У игры: mid — середина стола, turn — «моё действие», title — заголовок над ним, status и mark — подпись и число места, tip — «Сделать так». */
(function () {
  'use strict';
  var A = window.TavernArt, FILES = 'abcdefghijkl', LEVELS = ['Подземелье', 'Земля', 'Небо'], M = {};
  function btn(send, text, cls, off) { return '<button type="button" class="btn ' + (cls || '') + '" data-send=\'' + JSON.stringify(send) + '\'' + (off ? ' disabled' : '') + '>' + text + '</button>'; }
  function acts(html) { return html ? '<div class="tg-acts">' + html + '</div>' : ''; }
  function note(text) { return '<p class="tg-note">' + text + '</p>'; }

  /* ---------- «Ставка трёх драконов» ---------- */
  function cards(T, list, pick) {
    return '<div class="tgm-cards">' + list.map(function (c) {
      return pick ? '<button type="button" data-pick="card" data-v="' + c + '" aria-pressed="' + (T.U.card === c) + '">' + A.card(c) + '</button>' : '<span>' + A.card(c) + '</span>';
    }).join('') + '</div>';
  }
  function power(T, c) { return T.K.cards[c.split(':')[0]][1]; }
  function cname(T, c) { return T.K.cards[c.split(':')[0]][0] + ' ' + c.split(':')[1]; }
  var ASK = {blue: 'Синий дракон: откуда фишки', give: 'Отдать карту или заплатить 5', who: 'Стаи равны: чья', copy: 'Чью силу повторить', slay: 'Какого дракона сбросить', bronze: 'Какую карту взноса взять', toss: 'Какую карту сбросить', grab: 'Место в руке не для всех: какую взять', court: 'Чья сила сработает раньше'};
  M.ante = {
    mid: function (T) {
      var g = T.S().g, live = T.S().play;
      return '<div class="tg-bigs">' + (T.S().stake ? T.big('Банк монет', T.money(T.S().bank)) : '') + T.big('Гамбит', g.gambit + (g.limit ? ' из ' + g.limit : '') + (g.final ? ', последний' : '')) + T.big('Банк фишек', g.pot) + (g.stage === 'play' ? T.big('Круг', g.r > 3 ? g.r + ', до победы' : g.r + ' из 3') : '') + '</div>' +
        (g.center.length ? '<div class="tgm-ante"><small>Карты взноса</small>' + cards(T, g.center.map(function (x) { return x[1]; })) + '</div>' : '') +
        (g.druid ? note('Друид на столе: банк возьмёт слабейшая стая.') : '') +
        (g.stage !== 'ante' ? '<ul class="tgm-flights">' + live.map(function (k) {
          return '<li class="' + (T.S().out[k] ? 'out' : T.has(T.S().waits, k) ? 'on' : '') + '"><span><b>' + T.esc(T.name(k)) + '</b>' + (T.has(g.barred, k) ? '<small class="bad">банк не взять</small>' : g.leader === k ? '<small>ведёт</small>' : '') + '</span>' + cards(T, g.flight[k]) + '<b class="tg-num">' + (g.sum[k] || '—') + '</b></li>';
        }).join('') + '</ul>' : '');
    },
    status: function (T, k) { var g = T.S().g; return g.stage === 'ante' && T.has(g['in'], k) ? 'взнос на столе' : g.stage === 'gap' ? 'ждёт гамбита' : T.has(T.S().waits, k) ? g.ask ? 'выбирает' : g.stage === 'ante' ? 'выбирает взнос' : 'ходит' : 'за столом'; },
    mark: function (T, k) { var g = T.S().g; return '<b class="tg-num">' + g.hoard[k] + '</b><small>карт: ' + g.count[k] + (g.owes[k] ? ', долг ' + g.owes[k] : '') + '</small>'; },
    title: function (T, k) { var g = T.S().g, o = T.own(k); return o.q ? ASK[o.q.kind] : g.stage === 'gap' ? 'Гамбит окончен' : T.has(T.S().waits, k) ? g.stage === 'ante' ? 'Тайный взнос' : 'Карта в стаю' : ''; },
    turn: function (T, k) {
      var S = T.S(), g = S.g, o = T.own(k), U = T.U, q = o.q, html = '', waits = T.has(S.waits, k);
      if (!o.cards) return '';
      if (g.stage === 'gap') {
        html = '<p class="tg-last">' + T.ic('u-crown') + ' <span>' + (g.end && g.end.win ? T.esc(T.name(g.end.win)) + ': банк <b>' + g.end.pot + '</b>' : 'Банк никому не достался') + '</span></p>' + acts(btn({a: 'next'}, 'Новый гамбит'));
      } else if (q) {
        if (q.kind === 'who') html = acts(q.opts.map(function (x) { return btn({a: 'pick', v: x}, T.esc(T.name(x))); }).join(''));
        else if (q.kind === 'blue') html = acts(btn({a: 'pick', v: 'steal'}, 'Взять из банка: ' + q.n) + btn({a: 'pick', v: 'tax'}, 'Пусть платят соперники, по ' + q.n, 'btn-ghost'));
        else {
          var list = q.opts.filter(function (x) { return x !== 'pay'; });
          if (list.indexOf(U.card) < 0) U.card = '';
          html = (list.length ? cards(T, list, true) : note('Подходящей карты нет.')) + (U.card ? note('<b>' + cname(T, U.card) + '.</b> ' + power(T, U.card)) : '') +
            acts((list.length ? btn({a: 'pick', v: U.card}, {give: 'Отдать', copy: 'Повторить', slay: 'Сбросить', toss: 'Сбросить', court: 'Сначала эта'}[q.kind] || 'Взять', '', !U.card) : '') + (T.has(q.opts, 'pay') ? btn({a: 'pick', v: 'pay'}, 'Заплатить 5', list.length ? 'btn-ghost' : '') : ''));
        }
        return html;
      }
      var fix = g.stage === 'ante' && o.ante, hand = o.cards.concat(fix ? [o.ante] : []);
      if (hand.indexOf(U.card) < 0) U.card = '';
      if (fix && !waits) html += note('Ваш взнос: <b>' + cname(T, o.ante) + '</b>. Пока вскрыли не все, его можно сменить.');
      if (g.stage !== 'gap') {
        html += cards(T, fix ? o.cards : hand, g.stage === 'ante' || waits);
        if (U.card) html += note('<b>' + cname(T, U.card) + '.</b> ' + power(T, U.card) + (g.stage === 'play' && waits ? ' <i class="' + (g.last === null || +U.card.split(':')[1] <= g.last ? 'good">Сила сработает.' : 'bad">Сила промолчит: карта сильнее прошлой, ' + g.last + '.') + '</i>' : ''));
        if (g.stage === 'ante') html += acts(btn({a: 'ante', card: U.card}, fix ? 'Сменить взнос' : 'Сделать взнос', '', !U.card));
        else if (waits) html += acts(btn({a: 'card', card: U.card}, 'Положить в стаю', '', !U.card));
      }
      return html;
    },
    perk: function (T, k) { return acts(T.S().play.filter(function (x) { return x !== k && !T.S().out[x]; }).map(function (x) { return btn({a: 'peek', to: x}, T.ic('u-eye') + ' Рука: ' + T.esc(T.name(x)), 'btn-ghost'); }).join('')); },
    tip: function (T, x) { T.U.card = x.card || (x.v && x.v.indexOf(':') > 0 ? x.v : ''); return true; }
  };

  /* ---------- драконьи шахматы ---------- */
  function board(T, lvl, big, moves, k) {
    var g = T.S().g, U = T.U, flip = k && g.red === k, to = U.from && moves[U.from] || [], out = '', hits = 0;
    for (var r = 0; r < 8; r++) for (var c = 0; c < 12; c++) {
      var y = flip ? r : 7 - r, x = flip ? 11 - c : c, p = g.b[lvl * 96 + y * 12 + x], id = lvl + 1 + FILES[x] + (y + 1), can = to.indexOf(id) >= 0, cls = ((x + y) % 2 ? 'l' : 'd') + (g.last && g.last.indexOf(id) >= 0 ? ' last' : '') + (U.from === id ? ' from' : '') + (can ? p === '.' ? ' go' : ' hit' : '') +
        (g.check && p === (T.S().turn === g.gold ? 'K' : 'k') ? ' check' : '');
      hits += can;
      var what = id + (p === '.' ? '' : ', ' + T.K.pieces[p.toUpperCase()] + (p === p.toUpperCase() ? ', золотые' : ', алые'));
      out += big ? '<button type="button" class="' + cls + '" data-cell="' + id + '" aria-label="' + what + '">' + (p === '.' ? '' : A.piece(p)) + '</button>' : '<i class="' + cls + '">' + (p === '.' ? '' : A.piece(p)) + '</i>';
    }
    return '<div class="tgm-tier' + (big ? ' big' : '') + '" data-l="' + lvl + '"><p><b>' + LEVELS[lvl] + '</b>' + (hits ? '<small>ходов сюда: ' + hits + '</small>' : '') + '</p>' + (big ? '<div class="tgm-board">' + out + '</div>' : '<button type="button" class="tgm-board" data-lvl="' + lvl + '" aria-label="Открыть доску: ' + LEVELS[lvl] + '">' + out + '</button>') + '</div>';
  }
  function taken(T, k) { return (T.S().g.taken[k] || '').split('').map(function (p) { return A.piece(p); }).join(''); }
  M.chess = {
    mid: function (T) {
      var S = T.S(), g = S.g, k = T.has(S.play, T.me()) ? T.me() : '', moves = k ? T.own(k).moves || {} : {}, lvl = T.U.lvl == null ? 1 : T.U.lvl;
      return '<div class="tg-bigs">' + T.big(S.stake ? 'Банк' : 'Без ставки', S.stake ? T.money(S.bank) : 'на интерес') + T.big('Ход', S.round) + (S.phase === 'over' ? T.big('Итог', g.why || 'окончена') : T.big('Ходят', S.turn === g.gold ? 'золотые' : 'алые')) + '</div>' +
        '<div class="tgm-tiers">' + board(T, lvl, true, moves, k) + [2, 1, 0].filter(function (x) { return x !== lvl; }).map(function (x) { return board(T, x, false, moves, k); }).join('') + '</div>' +
        '<div class="tgm-taken">' + [g.gold, g.red].map(function (x) { return '<p><small>' + T.esc(T.name(x)) + ' берёт</small><span>' + (taken(T, x) || '—') + '</span></p>'; }).join('') + '</div>';
    },
    status: function (T, k) { var S = T.S(), g = S.g; return (g.gold === k ? 'золотые' : 'алые') + (S.turn === k ? g.check ? ', шах' : ', ходит' : ''); },
    mark: function (T, k) { return T.S().g.gold === k ? A.piece('K', 'tgm-king') : A.piece('k', 'tgm-king'); },
    title: function (T, k) { var S = T.S(); return T.has(S.waits, k) ? S.g.check ? 'Шах' : '' : ''; },
    turn: function (T, k) {
      var S = T.S(), g = S.g, U = T.U, p = U.from && g.b[T.sq(U.from)], html = '';
      if (T.has(S.waits, k)) html += note(p ? '<b>' + T.K.pieces[p.toUpperCase()] + ' ' + U.from + '.</b> ' + HOW[p.toUpperCase()] + ((T.own(k).moves[U.from] || []).length ? '' : ' Сейчас ходов нет.') : 'Нажмите на свою фигуру: клетки, куда она ходит, подсветятся на всех трёх досках.');
      if (g.offer && g.offer !== k) return html + '<p class="tg-hint">' + T.ic('u-hand') + ' <span>' + T.esc(T.name(g.offer)) + ': предлагает ничью.</span></p>' + acts(btn({a: 'offer'}, 'Согласиться') + btn({a: 'refuse'}, 'Играть дальше', 'btn-ghost'));
      return html + acts((g.offer ? '' : btn({a: 'offer'}, 'Предложить ничью', 'btn-ghost')) + (T.S().gm && g.log.length ? btn({a: 'back'}, T.ic('u-undo') + ' Вернуть ход', 'btn-ghost') : '') + '<button type="button" class="btn btn-danger-ghost" data-send=\'{"a":"yield"}\' data-sure="Сдать партию?" data-yes="Сдаться">Сдаться</button>');
    },
    click: function (T, d) {
      var S = T.S(), U = T.U, k = T.me(), moves = k && T.own(k).moves || {};
      if ('lvl' in d) { U.lvl = +d.lvl; T.draw(); return true; }
      if (!('cell' in d)) return false;
      if (U.from && (moves[U.from] || []).indexOf(d.cell) >= 0) { var f = U.from; U.from = ''; T.act('move', {from: f, to: d.cell}); return true; }
      U.from = moves[d.cell] || S.g.b[T.sq(d.cell)] !== '.' && T.has(S.waits, k) && T.mine(S.g.b[T.sq(d.cell)], k) ? U.from === d.cell ? '' : d.cell : '';
      T.draw();
      return true;
    },
    tip: function (T, x) { T.act('move', {from: x.from, to: x.to}); return true; }
  };
  var HOW = {
    S: 'Небо: шаг по диагонали вперёд, бьёт прямо вперёд и вниз под собой. С земли — только наверх.', G: 'Небо: прыгает на 3 и 2. На землю и обратно — по диагонали. На земле — шаг по диагонали.', R: 'Небо: сколько угодно по диагонали или шаг прямо. Бьёт на земле под собой и рядом, не сходя с места.',
    W: 'Шаг вперёд, бьёт по диагонали вперёд. Дойдёт до края — станет героем.', O: 'Сколько угодно прямо.', U: 'Ходит конём.', H: 'На 1 или 2 по диагонали, через фигуры. На небо и в подземелье — по диагонали, оттуда только назад.', T: 'Сколько угодно по диагонали.',
    C: 'На любой доске шаг в любую сторону, вверх или вниз.', M: 'Земля: сколько угодно в любую сторону. Небо и подземелье: шаг прямо. Вверх и вниз на 1 или 2 доски.', K: 'Земля: шаг в любую сторону, вверх или вниз. С неба и из подземелья — только на землю.',
    P: 'Земля: как король и как конь. На других досках — как король. Между досками прыгает конём.', D: 'Шаг вперёд или вбок, бьёт по диагонали вперёд. Из подземелья бьёт прямо вверх, с земли спускается вниз.', B: 'Шаг вперёд, прямо или по диагонали; назад без взятия. Фигура врага прямо над ним замирает.',
    E: 'Подземелье: 1–2 прямо или шаг по диагонали без взятия. Бьёт на земле: шаг прямо и вверх. Обратно так же.'
  };

  /* ---------- крысиные бега ---------- */
  M.rats = {
    mid: function (T) {
      var S = T.S(), g = S.g, l = g.last;
      return '<div class="tg-bigs">' + T.big(S.stake ? 'Банк' : 'Без ставки', S.stake ? T.money(S.bank) : 'на интерес') + T.big('Круг', S.round) + T.big('Дорожка', g.track * 10 + ' футов') + '</div><ul class="tgm-track">' + S.play.map(function (k, i) {
        var at = Math.min(1, g.pos[k] / g.track), x = l && l.by[k], luck = g.luck && g.luck.k === k && g.luck.what;
        return '<li class="' + (S.out[k] ? 'out' : '') + '"><b>' + T.esc(T.name(k)) + '</b><span class="lane"><i style="--at:' + at.toFixed(3) + '">' + A.rat(i) + '</i></span><small>' + g.pos[k] * 10 + (T.has(g.loose, k) ? ', сама по себе' : luck ? ', ' + {stitch: 'колет в боку', cheese: 'грызёт сыр', crowd: 'толпа ревёт', loose: 'рвётся из рук'}[luck] : x ? ', ' + (x.go ? '+' + x.go * 10 : 'стояла') : '') + '</small></li>';
      }).join('') + '</ul>';
    },
    status: function (T, k) { var g = T.S().g; return T.has(g.loose, k) ? 'крыса вырвалась' : T.has(g['in'], k) ? 'погоняет' : T.has(T.S().waits, k) ? 'ждём' : 'за столом'; },
    mark: function (T, k) { return '<b class="tg-num">' + T.S().g.pos[k] * 10 + '</b>'; },
    title: function (T, k) { var g = T.S().g; return !T.has(T.S().waits, k) ? T.has(g.loose, k) && T.S().phase === 'play' ? 'Крыса бежит сама' : '' : {luck: 'Что на дорожке', hold: 'Крыса рвётся из рук, Сл ' + g.save, run: 'Погоняйте, Сл ' + g.dc, photo: 'Нос к носу: у кого больше'}[g.stage]; },
    turn: function (T, k) {
      var g = T.S().g, m = T.seat(k).mods, o = T.own(k);
      if (!T.has(T.S().waits, k)) return '';
      if (g.stage === 'luck') return '<div class="tg-f"><span class="tg-lab">На к8</span>' + T.faces(8, T.U.val, 'val') + '</div>' + acts(btn({a: 'luck', val: T.U.val}, 'Готово', '', !T.U.val));
      if (g.stage === 'hold') return T.line('raw', 'Спасбросок Ловкости, к20', m.dexs, '<button type="button" class="btn" data-go="hold">Удержать</button>');
      return T.line('raw', g.stage === 'photo' ? 'На к20' : 'Уход за животными, к20', g.stage === 'photo' ? 0 : m.han, '<button type="button" class="btn" data-go="run">' + (g.stage === 'photo' ? 'Финиш' : 'Погнать') + '</button>', o.perk && g.stage === 'run' ? 'Перец подействовал: бросок с преимуществом.' : '');
    }
  };

  /* ---------- напёрстки ---------- */
  var CUPS = ['Левый', 'Средний', 'Правый'];
  function cups(T, on, pea, lift) {
    return '<div class="tgm-cups" role="group" aria-label="Напёрстки">' + CUPS.map(function (n, i) {
      var in_ = A.cup('tga-cup', lift != null && lift !== false && (lift === i || lift === 'all'), pea === i) + '<span>' + n + '</span>';
      return on ? '<button type="button" data-pick="cup" data-v="' + i + '" aria-pressed="' + (T.U.cup === String(i)) + '">' + in_ + '</button>' : '<div>' + in_ + '</div>';
    }).join('') + '</div>';
  }
  M.shell = {
    mid: function (T) {
      var S = T.S(), g = S.g, x = g.show;
      return '<div class="tg-bigs">' + T.big(S.stake ? 'Банк' : 'Без ставки', S.stake ? T.money(S.bank) : 'на интерес') + T.big('Ведёт', T.esc(T.name(g.host))) + (g.stage === 'pick' ? T.big('Выбрали', g['in'].length + ' из ' + (g['in'].length + S.waits.length)) : '') + '</div>' + (x ? cups(T, false, x.cup, x.cup == null ? 'all' : x.cup) +
        '<ul class="tgm-picks">' + Object.keys(x.pick).map(function (k) { return '<li><span>' + T.esc(T.name(k)) + '</span><b class="' + (T.has(x.right, k) ? 'good' : 'bad') + '">' + CUPS[x.pick[k]].toLowerCase() + '</b></li>'; }).join('') + '</ul>' : '');
    },
    status: function (T, k) { var g = T.S().g; return k === g.host ? g.stage === 'hide' ? 'прячет горошину' : 'ведёт' : T.has(g['in'], k) ? 'выбор сделан' : g.stage === 'pick' ? 'следит' : 'за столом'; },
    mark: function () { return ''; },
    title: function (T, k) { var g = T.S().g; return k === g.host ? g.stage === 'hide' ? 'Куда спрятать' : 'Горошина' : g.stage === 'pick' && T.has(T.S().waits, k) ? 'Где горошина' : ''; },
    turn: function (T, k) {
      var S = T.S(), g = S.g, o = T.own(k), m = T.seat(k).mods;
      if (k === g.host) {
        if (g.stage === 'hide') return cups(T, true) + T.line('raw', 'Ловкость рук, к20', m.sleight, '<button type="button" class="btn" data-go="hide">Крутить</button>');
        return o.palm ? note('Горошина у вас в ладони: под напёрстками пусто.') : cups(T, false, o.cup, o.cup) + (o.perk ? acts(btn({a: 'palm'}, T.ic('u-hand') + ' Спрятать горошину в ладонь', 'btn-ghost')) : '');
      }
      if (g.stage !== 'pick') return g.stage === 'hide' ? note('Ведущий прячет горошину. Смотрите на телевизор.') : '';
      if (o.pick != null) return note('Ваш выбор: <b>' + CUPS[o.pick].toLowerCase() + '</b>. Ждём остальных.');
      return cups(T, true) + acts('<button type="button" class="btn" data-go="cup"' + (T.U.cup ? '' : ' disabled') + '>Выбрать</button>') +
        (o.look ? '<p class="tg-hint" data-s="' + (o.look.ok ? 'read' : 'no') + '">' + T.ic(o.look.ok ? 'u-eye' : 'u-eye-off') + ' <span>' + (o.look.ok ? 'Вы уследили: горошина — <b>' + CUPS[o.saw].toLowerCase() + '</b>.' : 'Руки ведущего быстрее: проверка не помогла.') + '</span></p>' : T.line('look', 'Внимательность, к20', m.perc, '<button type="button" class="btn btn-ghost" data-go="look">Уследить за руками</button>'));
    },
    tip: function (T, x) { if (x.cup != null) T.U.cup = String(x.cup); T.draw(); var el = document.getElementById(x.a === 'look' ? 'tg-look' : 'tg-raw'); if (el && x.a !== 'pick') el.focus(); return 'done'; }
  };

  /* ---------- кулачный круг ---------- */
  var STYLES = {ath: ['Силой', 'Атлетика'], acr: ['Ловкостью', 'Акробатика']};
  M.fist = {
    mid: function (T) {
      var S = T.S(), g = S.g, l = g.last;
      function side(k) { return '<div class="tgm-side"><b>' + T.esc(T.name(k)) + '</b><span class="tg-dots" aria-label="Раундов: ' + g.wins[k] + '">' + [0, 1, 2].map(function (i) { return '<i' + (i < g.wins[k] ? ' class="win"' : '') + '></i>'; }).join('') + '</span>' + (l ? '<b class="tg-num' + (l.win === k ? ' good' : '') + '">' + l.by[k].sum + '</b><small>' + STYLES[l.by[k].style][0].toLowerCase() + '</small>' : '') + '</div>'; }
      return '<div class="tgm-ring">' + side(S.play[0]) + '<div class="tg-bigs">' + T.big(S.stake ? 'Банк' : 'Без ставки', S.stake ? T.money(S.bank) : 'на интерес') + T.big('Раунд', Math.min(g.bout, g.bouts) + ' из ' + g.bouts) + '</div>' + side(S.play[1]) + '</div>' + (l && l.hard && g.stage === 'save' ? '<p class="tg-note"><b>Тяжёлый удар.</b> ' + T.esc(T.name(g.down)) + ': устоять на ногах, Сл ' + g.dc + '</p>' : '');
    },
    status: function (T, k) { var g = T.S().g; return g.down === k && g.stage === 'save' ? 'шатается' : T.has(g['in'], k) ? 'замахнулся' : T.has(T.S().waits, k) ? 'ждём' : 'в круге'; },
    mark: function (T, k) { return '<b class="tg-num">' + T.S().g.wins[k] + '</b>'; },
    title: function (T, k) { var g = T.S().g; return T.has(T.S().waits, k) ? g.stage === 'save' ? 'Устоять на ногах, Сл ' + g.dc : 'Раунд ' + g.bout : ''; },
    turn: function (T, k) {
      var g = T.S().g, m = T.seat(k).mods, o = T.own(k), st = T.U.style;
      if (!T.has(T.S().waits, k)) return o['in'] ? note(STYLES[o['in'].style][0] + ', ' + o['in'].sum + '. Ждём соперника.') : '';
      if (g.stage === 'save') return T.line('raw', 'Спасбросок Телосложения, к20', m.con, '<button type="button" class="btn" data-go="fsave">Устоять</button>');
      return T.choice('style', STYLES, st, function (x, n) { return '<b>' + n[0] + '</b><small>' + n[1] + ' ' + T.signed(m[x]) + '</small>'; }) + T.line('raw', 'На к20', st ? m[st] : 0, '<button type="button" class="btn" data-go="hit">Ударить</button>', o.perk ? 'Камень в перчатке: бросок с преимуществом.' : '');
    }
  };
  window.TavernMore = M;
})();
