/* Лаборатория анимаций: каталог всего, что показывает сайт, и симулятор карточки.
   Ничего своего не рисует — вызывает те же FX.scene / FX.card / FX.edge / FX.float и showMessage, что и live.js. */
(function () {
  'use strict';
  var $ = function (s) { return document.querySelector(s); };
  var esc = function (s) { return String(s).replace(/[&<>"]/g, function (c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]; }); };
  var ALL = 'для всех за столом: телевизор, экраны игроков и Мастера';
  var CARD = 'на карточке существа у всех, кто её видит (вкладка «Отряд», строка боя, лист героя); скрытые от игроков хиты врагов не анимируются';
  var MINE = 'только у владельца героя, поверх всего экрана';

  /* ---------- сцены, которые ждут людей: лаборатория отвечает за остальных ---------- */
  var FOLK = [{id: 1, name: 'Эйр', kind: 'pc', bonus: 3}, {id: 2, name: 'Борин', kind: 'pc', bonus: 1}, {id: 3, name: 'Лиора', kind: 'pc', bonus: 2},
    {id: 4, name: 'Капитан Рейвен', kind: 'npc', bonus: 1}, {id: 5, name: 'Гоблин 1', kind: 'enemy', bonus: 2}, {id: 6, name: 'Гоблин 2', kind: 'enemy', bonus: 2}];
  var ORDER = [['Эйр', 'pc', 21], ['Гоблин 2', 'enemy', 17], ['Лиора', 'pc', 14], ['Капитан Рейвен', 'npc', 11], ['Борин', 'pc', 9], ['Гоблин 1', 'enemy', 5]]
    .map(function (o) { return {name: o[0], kind: o[1], init: o[2]}; });
  // набросок для «Материала»: картинка кампании в лабораторию не попадает
  var SKETCH = 'data:image/svg+xml,' + encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 260" width="800" height="520"><rect width="400" height="260" fill="#e9dcb8"/>' +
    '<g fill="none" stroke="#5a3d20" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><path d="M110 226V92q0-62 90-70q90 8 90 70v134M132 226V100q0-44 68-52q68 8 68 52v126M96 226h208"/>' +
    '<path d="M200 84l12 30 32 2-25 20 9 31-28-18-28 18 9-31-25-20 32-2z"/><path d="M150 206c20-14 80-14 100 0M160 190c18-10 62-10 80 0" stroke-width="2"/></g></svg>');
  function copy(o) { return Object.assign({}, o); }
  function sgn(n) { return (n < 0 ? '−' : '+') + Math.abs(n); }
  // role: me — игрок вписывает Эйра, gm — Мастер вписывает врагов и НПС, tv — телевизор только смотрит
  function fight(role) {
    var key = 'lab-' + Date.now(), rows = FOLK.map(function (f) { return {id: f.id, name: f.name, kind: f.kind, ini: null}; });
    function hand(f) { return role === 'me' ? f.id === 1 : role === 'gm' && f.kind !== 'pc'; }
    function open(f) { return rows.some(function (r) { return r.id === f.id && r.ini == null; }); }
    function lines(f) { return {id: f.id, name: f.name, kind: f.kind, bonus: sgn(f.bonus), can_enter: true}; }
    function now() { var own = FOLK.filter(function (f) { return hand(f) && open(f); }).map(lines); return {rows: rows.map(copy), mine: role === 'me' ? own : [], gm: role === 'gm' ? own : []}; }
    function push() {
      if (FX.combatOpen() !== key) return;
      if (rows.some(function (r) { return r.ini == null; })) { FX.combatSync(now()); return; }
      FX.combatOrder(rows.slice().sort(function (a, b) { return b.ini - a.ini; }).map(function (r) { return {name: r.name, kind: r.kind, init: r.ini}; }));
    }
    FOLK.filter(function (f) { return !hand(f); }).forEach(function (f, i) {
      setTimeout(function () { rows[f.id - 1].ini = ORDER.filter(function (o) { return o.name === f.name; })[0].init; push(); }, 4200 + i * 1300);
    });
    return Object.assign(now(), {key: key, tv: role === 'tv', send: function (fields) {
      rows.forEach(function (r) { if (fields['ini_' + r.id] != null) r.ini = +fields['ini_' + r.id]; });
      setTimeout(push, 500);
      return Promise.resolve({ok: true});
    }});
  }
  var CAMP = [{id: 1, name: 'Эйр', die: 10, con: 2, left: 3, hp0: 14, max: 36}, {id: 2, name: 'Борин', die: 10, con: 3, left: 2, hp0: 18, max: 44, dice: [9, 4]}, {id: 3, name: 'Лиора', die: 6, con: 0, left: 2, hp0: 22, max: 22, dice: []}];
  function campDone(mine) {
    return CAMP.map(function (h) {
      var dice = h.id === 1 && mine ? mine : h.dice || [7], sum = dice.reduce(function (s, v) { return s + v; }, 0);
      return {name: h.name, hp0: h.hp0, hp1: Math.min(h.max, h.hp0 + sum), max: h.max, dice: dice, die: 'к' + h.die};
    });
  }
  function camp(role) {
    var key = 'lab-' + Date.now(), mine = [], done = {}, left = 3;
    function heroes() {
      return CAMP.map(function (h) {
        var o = {id: h.id, name: h.name, done: !!done[h.id]};
        return role === 'me' && h.id === 1 ? Object.assign(o, {die: h.die, con: h.con, left: left, min: 0, url: '#'}) : o;
      });
    }
    function push() {
      if (FX.restOpen() !== key) return;
      if (CAMP.every(function (h) { return done[h.id]; })) FX.restFinish(campDone(mine)); else FX.restSync({heroes: heroes()});
    }
    CAMP.forEach(function (h, i) { if (role !== 'me' || h.id !== 1) setTimeout(function () { done[h.id] = 1; push(); }, 5200 + i * 2200); });
    if (role !== 'me') mine = [8];
    return {key: key, from: '14:00', to: '15:00', heroes: heroes(), gm: role === 'gm', tv: role === 'tv', send: function (h, f) {
      if (f.action === 'spend') { left--; mine.push(+f.value + 2); return Promise.resolve({ok: true, heal: +f.value + 2, left: left}); }
      done[1] = 1; setTimeout(push, 500); return Promise.resolve({ok: true});
    }, close: function () { CAMP.forEach(function (h) { done[h.id] = 1; }); setTimeout(push, 300); return Promise.resolve({ok: true}); }};
  }

  // [группа, [id, название, вид, имя FX, данные или функция с данными, когда, кто видит]]
  var GROUPS = [
    ['На весь экран', [
      ['combat-start', 'Начало боя — игрок', 'scene', 'combat-start', function () { return fight('me'); }, 'Мастер начал бой. Сцена висит, пока все не впишут инициативу, потом показывает порядок ходов. Впишите бросок Эйра — за остальных ответит лаборатория.', 'у игроков; каждый вписывает своего героя'],
      ['combat-start-gm', 'Начало боя — Мастер', 'scene', 'combat-start', function () { return fight('gm'); }, 'То же начало боя: Мастер вписывает итог за врагов, НПС и героев, чьи игроки не вписывают сами.', 'у Мастера'],
      ['combat-start-tv', 'Начало боя — телевизор', 'scene', 'combat-start', function () { return fight('tv'); }, 'То же начало боя: на телевизоре видно, кого ещё ждём.', 'на телевизоре'],
      ['initiative', 'Порядок ходов', 'scene', 'initiative', {order: ORDER}, 'Инициативу вписал последний участник. Если сцена «Бой!» ещё открыта, порядок ходов появляется прямо в ней.', ALL],
      ['combat-end', 'Конец боя', 'scene', 'combat-end', {rounds: 4, damage: 112, healed: 38, best: {who: 'Борин', n: 23, crit: true}, standing: 3, total: 3}, 'Мастер завершил бой (кнопкой боя или вместе с сессией). Итоги — из записей боя.', ALL],
      ['combat-end-hidden', 'Конец боя — хиты врагов скрыты', 'scene', 'combat-end', {rounds: 4, kills: 3, healed: 38, best: {who: 'Борин', crit: true}, standing: 2, total: 3}, 'Если Мастер скрыл хиты врагов, чисел урона нет: вместо них — сколько врагов повержено.', 'для игроков и телевизора; Мастер видит урон'],
      ['nat20-scene', 'Натуральная 20', 'scene', 'nat20', {who: 'Мирра', what: 'спасбросок от смерти'}, 'Герой вписал 20 на к20 в окне броска: концентрация, спасброски, инициатива, состязание, спасбросок от смерти, своя проверка с листа, бросок по просьбе Мастера. Сайт ничего не бросает — сцена показывает уже вписанное.', 'у того, кто вписал бросок, и на телевизоре (бросок по просьбе Мастера — только у бросившего); броски врагов и НПС сцену не вызывают'],
      ['nat1-scene', 'Натуральная 1', 'scene', 'nat1', {who: 'Торин', what: 'атака → Гоблин 1'}, 'Герой вписал 1 на к20 в тех же окнах или в окне броска атаки: кость трескается и темнеет.', 'у того, кто вписал бросок, и на телевизоре'],
      ['crit-hit', 'Критическое попадание', 'scene', 'crit-hit', {who: 'Торин', target: 'Гоблин 2'}, 'В окне броска атаки выпал крит (20 на к20 или попадание по беспомощной цели вплотную). Следом, когда запишут урон, идёт обычная анимация урона.', ALL],
      ['session-start', 'Начало сессии — «Новая глава»', 'scene', 'session-start', {number: 7, title: 'Тропа под корнями', date: '14 Марта 1024 н. э.', epigraph: 'Ранее: отряд нашёл карту старой шахты и ушёл из Ривервью затемно.'}, 'Мастер начал или продолжил сессию. Летопись раскрывается, на странице — глава, название сессии, дата в мире из календаря и эпиграф. Название, номер главы, дату и эпиграф Мастер задаёт на странице подготовки или в окне «Начать сессию».', ALL + '; с подготовленным вступлением — в свой черёд, на выбранных экранах'],
      ['session-end', 'Конец сессии — книга закрывается', 'scene', 'session-end', {number: 7, title: 'Тропа под корнями', teaser: 'Кто-то стучит в дверь таверны…'}, 'Мастер завершил сессию. Закладка ложится на страницу, летопись закрывается, на обложку опускается печать. День следующей встречи и фразу-тизер Мастер вписывает в окне «Завершить сессию».', ALL],
      ['short-rest', 'Короткий отдых — игрок', 'scene', 'short-rest', function () { return camp('me'); }, 'Мастер объявил короткий отдых. Игрок тратит кости хитов прямо в сцене; она ждёт всех и заканчивается итогом привала.', 'у игроков'],
      ['short-rest-gm', 'Короткий отдых — Мастер', 'scene', 'short-rest', function () { return camp('gm'); }, 'Мастер видит, кто ещё отдыхает, и может завершить привал сам.', 'у Мастера'],
      ['rest-done', 'Привал окончен', 'scene', 'rest-done', {heroes: campDone([8, 5])}, 'Отдохнули все или Мастер завершил привал. Если сцена привала открыта, итог появляется прямо в ней.', ALL],
      ['long-rest', 'Долгий отдых', 'scene', 'long-rest', {}, 'Мастер завершил долгий отдых.', ALL],
      ['rest-broken', 'Отдых прерван', 'scene', 'rest-broken', {}, 'Долгий отдых сорван: лагерь ночью, костёр гаснет.', ALL],
      ['loot', 'Новая добыча', 'scene', 'loot', {sub: '«Зелье лечения» ×2'}, 'Мастер положил предмет или монеты в общую добычу; подпись — что именно.', ALL],
      ['loot-one', 'Новая добыча — один предмет', 'scene', 'loot', {item: {n: 'Клинок рассвета', k: 'weapon', r: 3, s: '1к8 рубящий · магический'}}, 'Мастер положил в добычу один предмет: карточка поднимается из сундука.', ALL],
      ['loot-purse', 'Новая добыча — только монеты: кошель', 'scene', 'loot', {item: {n: 'Кошель с монетами', k: 'coins', r: 0, s: '5 зм · 2 см'}}, 'Мастер положил в добычу только монеты: они приходят одной картой. До 100 зм в пересчёте — кошель.', ALL],
      ['loot-hoard', 'Новая добыча — только монеты: куча', 'scene', 'loot', {item: {n: 'Куча монет', k: 'coins', r: 1, s: '240 зм · 60 см'}}, 'От 100 зм в пересчёте — «Куча монет», от 1000 зм карта становится редкой.', ALL],
      ['loot-known', 'Предмет опознан', 'scene', 'loot', {note: 'Опознано · Элара', item: {n: 'Плащ эльфийской работы', k: 'magic', r: 1, s: 'Преимущество на Скрытность'}}, 'Мастер открыл свойства предмета героя: та же карта, подпись — «Опознано».', ALL],
      ['loot-cards', 'Сундук с несколькими предметами — легендарный', 'scene', 'loot-cards', {items: [{n: 'Груда золота', k: 'coins', r: 2, s: '1 200 зм'}, {n: 'Походный фонарь', k: 'gear', r: 0, s: 'Светит на 9 м · масла на 6 часов'}, {n: 'Кинжал с костяной рукоятью', k: 'weapon', r: 0, s: '1к4 колющий'}, {n: 'Зелье большого лечения', q: 2, k: 'consumable', r: 1, s: '4к4+4 лечения'}, {n: 'Звёздный самоцвет', k: 'treasure', r: 3, s: '3 заряда «Света» и «Солнечного луча»'}, {n: 'Клинок Рассветной Клятвы', k: 'weapon', r: 4, s: '+3 к атаке и урону · на рассвете горит'}]}, 'Мастер положил в общую добычу два предмета и больше. Сундук ведёт себя по самой редкой вещи: с легендарной взлетает, загораются руны, по полу бегут кольца. Карты вылетают рубашкой вверх; нажмите на карту — она раскроется (лучшая — последней и в центре) — или «Раскрыть все». На сайте карты открывает Мастер или игрок, которого он выбрал; у остальных и на телевизоре они переворачиваются следом.', ALL],
      ['loot-cards-rare', 'Сундук с несколькими предметами — редкий', 'scene', 'loot-cards', {items: [{n: 'Куча монет', k: 'coins', r: 1, s: '140 зм'}, {n: 'Карта старых штолен', k: 'other', r: 0, s: 'Отмечены три входа и обвал'}, {n: 'Потайной фонарь', k: 'gear', r: 0, s: 'Закрывается шторкой'}, {n: 'Зелье лечения', k: 'consumable', r: 0, s: '2к4+2 лечения'}, {n: 'Кольцо тёплых рук', k: 'magic', r: 1, s: 'Сопротивление холоду'}, {n: 'Плащ эльфийской тени', k: 'armor', r: 2, s: 'Помеха тем, кто пытается вас заметить'}]}, 'Лучшая вещь — редкая: сундук дрожит, из щели бьёт свет, отлетает замок. Перед редкой картой она дрожит и светится по краю.', ALL],
      ['loot-cards-common', 'Сундук с несколькими предметами — обычные, сами', 'scene', 'loot-cards', {by: 'auto', items: [{n: 'Кошель с монетами', k: 'coins', r: 0, s: '18 зм'}, {n: 'Кинжал', k: 'weapon', r: 0, s: '1к4 колющий'}, {n: 'Письмо без подписи', k: 'other', r: 0, s: 'Сургуч сломан, адрес — Ольховец'}, {n: 'Фонарь с треснувшим стеклом', k: 'gear', r: 0, s: 'Светит на 6 м'}]}, 'Только обычные вещи: сундук просто открывается. Здесь Мастер выбрал «карты раскрываются сами» — нажимать не нужно.', ALL],
      ['loot-deal', 'Делёж добычи — все согласны', 'scene', 'loot-distributed', {heroes: [{n: 'Борин', coins: '60 зм', items: [{n: 'Боевой топор +1', q: 1, r: 1}]}, {n: 'Элара', coins: '60 зм', items: [{n: 'Плащ смещения', q: 1, r: 2}, {n: 'Свиток «Щита»', q: 1, r: 0}]}, {n: 'Торин', coins: '60 зм', items: [{n: 'Зелье лечения', q: 2, r: 0}]}, {n: 'Мирра', coins: '60 зм', items: [{n: 'Посох Рассвета', q: 1, r: 4}]}], total_coins: '240 зм'}, 'Каждый участник поставил согласие в ведомости дележа на «Отряде». Ведомость разворачивается, герои ставят печати своего цвета, вещи и монеты слетают к медальонам, сверху — штамп «Отряд согласен». Нажатие во время сцены — сразу итог; закрывается нажатием, на телевизоре — сама.', ALL],
      ['loot-deal-gm', 'Делёж добычи — завершил Мастер', 'scene', 'loot-distributed', {forced: true, heroes: [{n: 'Борин', coins: '15 зм', items: []}, {n: 'Элара', coins: '', items: [{n: 'Кольцо тепла', q: 1, r: 1}]}, {n: 'Торин', coins: '15 зм', items: [{n: 'Верёвка', q: 2, r: 0}, {n: 'Факел', q: 5, r: 0}, {n: 'Кинжал', q: 1, r: 0}, {n: 'Мел', q: 1, r: 0}]}], total_coins: '30 зм'}, 'Мастер завершил делёж, не дожидаясь согласий: вместо печатей героев — одна печать Мастера, штамп «Решение Мастера». У кого вещей больше трёх — «+N».', ALL],
      ['loot-deal-many', 'Делёж добычи — шесть героев, с разменом', 'scene', 'loot-distributed', {exchanged: true, heroes: [{n: 'Борин', coins: '40 зм', items: [{n: 'Щит +1', q: 1, r: 2}]}, {n: 'Элара', coins: '40 зм', items: []}, {n: 'Торин', coins: '40 зм', items: [{n: 'Кольчуга', q: 1, r: 0}]}, {n: 'Мирра', coins: '40 зм', items: [{n: 'Жезл паутины', q: 1, r: 3}]}, {n: 'Кассиан Длинное Имя', coins: '40 зм', items: [{n: 'Сапоги эльфов', q: 1, r: 1}]}, {n: 'Ива', coins: '40 зм', items: [{n: 'Зелье лечения', q: 3, r: 0}]}], total_coins: '240 зм'}, 'Большой отряд: медальоны мельче, ведомость длиннее. Монеты делили с разменом.', ALL],
      ['loot-deal-mine', 'Делёж добычи — экран игрока', 'scene', 'loot-distributed', {mine: [1], heroes: [{n: 'Борин', coins: '60 зм', items: [{n: 'Боевой топор +1', q: 1, r: 1}]}, {n: 'Элара', coins: '60 зм', items: [{n: 'Плащ смещения', q: 1, r: 2}, {n: 'Свиток «Щита»', q: 1, r: 0}]}, {n: 'Торин', coins: '60 зм', items: [{n: 'Зелье лечения', q: 2, r: 0}]}, {n: 'Мирра', coins: '60 зм', items: [{n: 'Посох Рассвета', q: 1, r: 4}]}], total_coins: '240 зм'}, 'Так делёж видит игрок у себя на телефоне: крупно его квитанция «Ваша доля», его печать и его медальон, вещи летят к нему; после итога внизу — что досталось остальным. Мастер и телевизор видят общую ведомость.', 'игрок у себя: только его доля'],
      ['journal-done', 'Задание выполнено', 'scene', 'journal-done', {title: 'Найти пропавшего барона', kind: 'Задание'}, 'Статус записи журнала сменили на «Выполнено»: печать-штамп с хлопком.', ALL],
      ['level', 'Новый уровень', 'scene', 'level', {name: 'Эйр', from: 4, to: 5}, 'Мастер повысил уровень. Затем открывается окно повышения.', 'у владельца героя; на телевизоре — та же сцена без имени героя; остальные видят компактный «Уровень» на карточке, когда игрок закончит повышение'],
      ['death', 'Гибель героя', 'scene', 'death', {name: 'Эйр', sub: '15 Марта 1024'}, 'Третий провал спасброска от смерти или статус «Погиб». День — по календарю мира; без календаря под именем просто «погиб».', 'у владельца, на телевизоре (какая бы страница там ни была открыта) и у всех, кто сейчас видит карточку героя'],
      ['stable-scene', 'Стабилизирован', 'scene', 'stable', {name: 'Эйр'}, 'Третий успех спасброска от смерти. Сцена ждёт, пока игрок впишет бросок 1к4, показывает, через сколько часов герой очнётся с 1 хитом, и через 6 секунд закрывается.', 'только у владельца героя; остальные видят «Стабилен» на карточке'],
      ['resurrect', 'Воскрешение', 'scene', 'resurrect', {name: 'Эйр'}, 'Погибший герой снова жив: статус «Погиб» снят или провалы спасбросков обнулены.', 'у владельца, на телевизоре (какая бы страница там ни была открыта) и у всех, кто сейчас видит карточку героя']
    ]],
    ['Материалы и путь', [
      ['handout', 'Материал от Мастера: письмо', 'scene', 'handout', {title: 'Письмо капитана Рейвена'}, 'Мастер показал текстовый материал. Следом открывается сам материал.', ALL],
      ['handout-img', 'Материал от Мастера: рисунок', 'scene', 'handout', {title: 'Знак на воротах', img: SKETCH}, 'Мастер показал картинку: лист планирует на доску, его прижимает булавка.', ALL],
      ['travel', 'Отряд в пути', 'scene', 'travel', {from: 'Ольховец', to: 'Старая шахта', days: 3, date: ['15 Марта', '16 Марта', '17 Марта']}, 'Мастер отметил новое место отряда на открытой карте мира. На сайте путь идёт по самой карте кампании, здесь — по нарисованной.', ALL]
    ]],
    ['Экран владельца', [
      ['edge-hurt', 'Сильный удар по мне', 'edge', 'hurt', null, 'Урон по моему герою — треть максимума хитов или больше (вместе с временными).', MINE + ', вместе с эффектом на карточке'],
      ['edge-down', 'Я без сознания', 'edge', 'down', 'Без сознания', 'Мой герой упал до 0 хитов.', MINE],
      ['edge-heal', 'Снова в строю', 'edge', 'heal', null, 'Моего героя подняли с 0 хитов.', MINE],
      ['edge-warn', 'Истощение 5', 'edge', 'warn', 'Ещё одна степень истощения — смерть', 'У моего героя пятая степень истощения.', MINE],
      ['float', 'Мини-карточка', 'float', 'damage', {amount: 7}, 'С моим героем что-то случилось, а его карточки на странице нет (например, я читаю вики).', 'только у владельца героя, в стопке уведомлений сверху'],
      ['nat1', 'Натуральная 1 врага', 'float', 'nat1', {}, 'Мастер вписал 1 на к20 в окне атаки за врага или НПС: большой сцены нет, только эта карточка.', 'только у Мастера']
    ]],
    ['Карточка: хиты', [
      ['damage-light', 'Царапина', 'card', 'damage', {amount: 2, light: true}, 'Урон меньше 8% максимума хитов, пока их больше половины (меньше 4% — когда меньше половины): один коготь, без тряски.', CARD],
      ['damage', 'Урон', 'card', 'damage', {amount: 7}, 'Хиты уменьшились.', CARD],
      ['damage-heavy', 'Сильный урон', 'card', 'damage', {amount: 14, heavy: true}, 'Урон не меньше трети максимума хитов.', CARD],
      ['damage-shield', 'Урон сквозь щит', 'card', 'damage', {amount: 5, shield: true}, 'Временные хиты приняли часть удара, остальное прошло.', CARD],
      ['shield', 'Удар принял щит', 'card', 'shield', {amount: 4}, 'Весь урон ушёл во временные хиты.', CARD],
      ['shield-soft', 'Щит: лёгкий удар', 'card', 'shield', {amount: 2, soft: true}, 'Временные хиты приняли совсем немного (меньше 8% максимума) — без тряски.', CARD],
      ['shield-broke', 'Щит исчерпан', 'card', 'shield', {amount: 6, broke: true}, 'Временные хиты кончились ровно на этом ударе.', CARD],
      ['heal', 'Лечение', 'card', 'heal', {amount: 8}, 'Хиты выросли.', CARD],
      ['temp', 'Временные хиты', 'card', 'temp', {amount: 8}, 'Появились или выросли временные хиты.', CARD],
      ['down', 'Падение до 0', 'card', 'down', {amount: 9}, 'Хиты стали 0 (или наложено «Без сознания»).', CARD],
      ['death-ok', 'Спасбросок от смерти: успех', 'card', 'death-ok', {s: 2, f: 1}, 'Вписан спасбросок от смерти 10+ (или отмечен успех вручную).', CARD],
      ['death-fail', 'Спасбросок от смерти: провал', 'card', 'death-fail', {s: 1, f: 2}, 'Вписан спасбросок ниже 10, отмечен провал или пришёл урон при 0 хитов.', CARD],
      ['death-crit', 'Спасбросок от смерти: 20', 'card', 'death-crit', {}, 'На к20 выпало 20 — герой встаёт с 1 хитом. Похоже на стабилизацию, но золотом.', CARD],
      ['death-crit-fail', 'Спасбросок от смерти: 1', 'card', 'death-crit-fail', {s: 1, f: 2}, 'На к20 выпало 1 — два провала разом.', CARD],
      ['stable', 'Стабилен', 'card', 'stable', {}, 'Три успеха спасбросков от смерти. Подсказка: через 1к4 часа — 1 хит.', 'на карточке у всех, кроме владельца героя (у него — сцена на весь экран)'],
      ['revive', 'Снова в строю', 'card', 'revive', {amount: 1}, 'Хиты поднялись с 0 (лечение или 20 на спасброске).', CARD],
      ['dead', 'Погиб', 'card', 'dead', {}, 'Третий провал или статус «Погиб».', CARD],
      ['resurrect-card', 'Воскрешён', 'card', 'resurrect', {}, 'Погибший снова жив.', CARD]
    ]],
    ['Карточка: урон по виду удара', [
      ['hit-crit', 'Критический удар', 'card', 'damage', {amount: 12, hit: {n: 1, k: 'w', s: '', t: ['slash'], c: true, m: ''}}, 'Мастер отметил «критический удар» в форме действия: степень на единицу выше и золотая звезда в точке удара.', CARD],
      ['hit-resist', 'Цель сопротивляется', 'card', 'damage', {amount: 12, heavy: false, hit: {n: 1, k: 'm', s: 'fire', t: ['fire'], c: false, m: 'r'}}, 'Мастер отметил «сопротивляется»: удар на степень слабее (здесь — обычный).', CARD],
      ['hit-blocked', 'Иммунитет: удар отражён', 'card', 'blocked', {hit: {n: 1, k: 'm', s: 'fire', t: ['fire'], c: false, m: 'i'}}, 'Мастер отметил «иммунитет» и урон 0: хиты те же, но удар был — искры отскакивают от рамки цветом типа урона.', CARD]
    ]],
    ['Карточка: состояния', [
      ['poisoned', 'Отравлен', 'card', 'cond', {id: 'poisoned'}, 'Наложено состояние.', CARD],
      ['charmed', 'Очарован', 'card', 'cond', {id: 'charmed'}, 'Наложено состояние.', CARD],
      ['frightened', 'Испуган', 'card', 'cond', {id: 'frightened'}, 'Наложено состояние.', CARD],
      ['stunned', 'Ошеломлён / недееспособен', 'card', 'cond', {id: 'stunned'}, 'Наложено «Ошеломлён» или «Недееспособен».', CARD],
      ['paralyzed', 'Парализован', 'card', 'cond', {id: 'paralyzed'}, 'Наложено состояние.', CARD],
      ['petrified', 'Окаменел', 'card', 'cond', {id: 'petrified'}, 'Наложено состояние.', CARD],
      ['restrained', 'Схвачен / опутан', 'card', 'cond', {id: 'restrained'}, 'Наложено «Схвачен» или «Опутан».', CARD],
      ['prone', 'Сбит с ног', 'card', 'cond', {id: 'prone'}, 'Наложено состояние.', CARD],
      ['blinded', 'Ослеплён', 'card', 'cond', {id: 'blinded'}, 'Наложено состояние.', CARD],
      ['invisible', 'Невидим', 'card', 'cond', {id: 'invisible'}, 'Наложено состояние.', CARD],
      ['deafened', 'Оглох', 'card', 'cond', {id: 'deafened'}, 'Наложено состояние: карточка за значком слегка размывается, звук бьётся в края и глохнет.', CARD],
      ['cond-off', 'Состояние снято', 'card', 'cond-off', {id: 'poisoned', name: 'Отравлен, Испуган'}, 'Снято одно или несколько состояний — одна волна на все.', CARD]
    ]],
    ['Карточка: прочее', [
      ['conc-start', 'Начало концентрации', 'card', 'conc-start', {}, 'Герой начал концентрироваться на заклинании.', CARD],
      ['conc-held', 'Концентрация удержана', 'card', 'conc-held', {}, 'Проверка концентрации пройдена.', CARD],
      ['conc-lost', 'Концентрация сорвана', 'card', 'conc-lost', {}, 'Концентрация пропала: провал проверки, урон в том же действии или недееспособность. Спокойное завершение — без анимации.', CARD],
      ['save-ok', 'Спасбросок выдержан', 'card', 'save-ok', {}, 'Повторный спасбросок против состояния выдержан (дальше — «Снято: …»).', CARD],
      ['save-fail', 'Спасбросок провален', 'card', 'save-fail', {}, 'Повторный спасбросок против состояния провален.', CARD],
      ['inspiration', 'Вдохновение', 'card', 'inspiration', {}, 'Герой получил вдохновение.', CARD],
      ['insp-spend', 'Вдохновение использовано', 'card', 'insp-spend', {}, 'Герой потратил вдохновение.', CARD],
      ['exh-on', 'Истощение', 'card', 'exh-on', {}, 'Появилось истощение (любой степени). Рост и снижение степени — без анимации.', CARD],
      ['exh-warn', 'Истощение 5', 'card', 'exh-warn', {}, 'Пятая степень — следующая смертельна. У владельца ещё и красная кромка экрана.', CARD],
      ['exh-off', 'Истощение снято', 'card', 'exh-off', {}, 'Истощение снято полностью.', CARD],
      ['level-card', 'Уровень', 'card', 'level', {level: 5}, 'Игрок закончил повышение уровня.', CARD]
    ]],
    ['Журнал отряда', [
      ['arrive', 'Новая запись или заметка', 'arrive', '', null, 'Кто-то добавил запись в журнал или заметку под ней. Появляется у всех, кто смотрит журнал (или блок «Журнал» на «Отряде»); в углу — уведомление о новой записи.', 'все, кто видит запись (тайную заметку — только автор и Мастер)'],
      ['jt-done', 'Запись выполнена', 'jt', 'done', null, 'Статус записи сменили на «Выполнено»: печать и зачёркнутое название. У заданий сначала идёт сцена на весь экран.', 'у всех, кто смотрит журнал'],
      ['jt-failed', 'Запись провалена', 'jt', 'failed', null, 'Статус записи сменили на «Провалено».', 'у всех, кто смотрит журнал'],
      ['jt-dropped', 'Запись отложена', 'jt', 'dropped', null, 'Статус записи сменили на «Отложено».', 'у всех, кто смотрит журнал'],
      ['jt-open', 'Запись снова открыта', 'jt', 'open', null, 'Закрытую запись открыли снова: печать отрывается.', 'у всех, кто смотрит журнал']
    ]],
    ['Тайные послания', [
      ['msg-letter', 'Письмо с печатью', 'msg', 'letter', null, 'Мастер отправил послание этого вида.', 'только получатели послания'],
      ['msg-note', 'Записка под дверью', 'msg', 'note', null, 'Мастер отправил послание этого вида.', 'только получатели послания'],
      ['msg-whisper', 'Шёпот', 'msg', 'whisper', null, 'Мастер отправил послание этого вида.', 'только получатели послания'],
      ['msg-vision', 'Видение', 'msg', 'vision', null, 'Мастер отправил послание этого вида.', 'только получатели послания'],
      ['msg-voice', 'Голос в голове', 'msg', 'voice', null, 'Мастер отправил послание этого вида.', 'только получатели послания']
    ]]
  ];
  var $$ = function (s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); };
  var ITEMS = {}, LAST = {}, current = null, tab = 'fx', TARGET = 1;   // TARGET — карточка, на которой играет эффект (вторая; в «Как на сайте» — выбранная)

  /* ---------- карточки отряда (та же разметка, что на «Отряде») ---------- */
  var PEOPLE = [
    {key: 'pc-1', name: 'Эйр', sub: 'Следопыт 4 · вы', hp: 36, max: 36, level: 4, mine: true},
    {key: 'pc-2', name: 'Борин', sub: 'Воин 4 · Аня', hp: 44, max: 44, level: 4},
    {key: 'pc-3', name: 'Лиора', sub: 'Волшебница 4 · Саша', hp: 22, max: 22, level: 4, conc: true}
  ];
  function state(p) {
    return [p.hp, p.max, p.temp || 0, (p.conds || []).slice().sort().join(','), p.conc ? 1 : '', p.check ? 1 : 0, p.insp ? 1 : 0,
            p.df || 0, p.ds || 0, p.dead ? 'dead' : 'alive', p.level, p.exh || 0,
            p.roll ? [p.roll.n, p.roll.k, p.roll.r || '', p.roll.ok ? 1 : 0].join('.') : '',
            p.hit ? [p.hit.n, p.hit.k, p.hit.s, p.hit.t, p.hit.c ? 1 : 0, p.hit.m].join('.') : ''].join(';');
  }
  function tile(p) {
    var pct = Math.max(0, Math.min(100, Math.round(100 * p.hp / p.max))), i = PEOPLE.indexOf(p);
    return '<button type="button" class="member-tile status-' + (p.dead ? 'dead' : 'alive') + (p.hp === 0 ? ' down' : pct <= 50 ? ' bloodied' : '') + (p.conc ? ' concentrating' : '') + (i === TARGET ? ' is-target' : '') +
      '" data-fx-key="' + p.key + '" data-fx-name="' + esc(p.name) + '" data-fx="' + state(p) + '"' + (p.mine ? ' data-fx-mine' : '') + '>' +
      '<span class="party-portrait"><span class="mini-avatar pm-' + (i * 7 % 40) + '">' + esc(p.name[0]) + '</span>' +
      (p.level ? '<span class="party-level" role="img" aria-label="' + p.level + ' уровень">' + p.level + '</span>' : '') + '</span><span class="mt-body"><b class="mt-name">' + esc(p.name) + '</b><span class="mt-sub">' + esc(p.sub) + '</span>' +
      '<span class="mt-hp"><span class="hpbar"><span style="width:' + pct + '%" class="' + (pct <= 30 ? 'low' : '') + '"></span></span> <span class="hp-v"><span class="hp-n">' + p.hp + '</span>/' + p.max + '</span>' +
      (p.temp ? ' <span class="temp-hp">+' + p.temp + '</span>' : '') + '</span>' +
      '<span class="mt-icons">' + (p.conds || []).map(function (c) { return '<span class="cond-mini">' + esc(FX.COND[c] || c) + '</span>'; }).join(' ') +
      (p.insp ? ' ★' : '') + '</span></span></button>';
  }
  function drawTiles() { $('#tiles').innerHTML = PEOPLE.map(tile).join(''); }
  function markTarget() { $$('#tiles .member-tile').forEach(function (t, i) { t.classList.toggle('is-target', i === TARGET); }); }
  function targetTile() { return document.querySelector('#tiles .member-tile:nth-child(2)'); }

  /* ---------- русские названия ключей (оружие, заклинание, тип урона …) ---------- */
  var NAMES = {}, CAT = {w: 'Оружие', s: 'Заклинание', type: 'Тип урона', n: 'Природное оружие', f: 'Умение', e: 'Окружение', i: 'Предмет'};
  var CAT_T = {w: 'Оружие и рукопашная', n: 'Природное оружие', s: 'Заклинания', type: 'Типы урона', f: 'Умения', i: 'Предметы', e: 'Окружение и ловушки'};
  var CAT_ORDER = ['w', 'n', 's', 'type', 'f', 'i', 'e'];
  var STATIC = {'type:slash': 'рубящий', 'type:pierce': 'колющий', 'type:bludg': 'дробящий', 'type:fire': 'огонь', 'type:cold': 'холод', 'type:lightning': 'электричество', 'type:thunder': 'звук', 'type:acid': 'кислота', 'type:poison': 'яд',
    'type:necrotic': 'некротический', 'type:radiant': 'излучение', 'type:force': 'силовое поле', 'type:psychic': 'психический', 'w:slash': 'рубящее без оружия', 'w:pierce': 'колющее без оружия', 'w:bludg': 'дробящее без оружия',
    'w:unarmed': 'безоружный удар', 'w:punch': 'кулак', 'w:kick': 'пинок', 'w:headbutt': 'удар головой или плечом', 'w:flurry': 'ураган ударов', 'w:shield': 'удар щитом', 'w:improvised': 'подручный предмет', 'w:grapple': 'захват', 'w:slamground': 'бросок о землю',
    'w:breath': 'дыхание дракона', 'n:breath': 'дыхание существа', 'n:bite': 'укус', 'n:slam': 'удар хвостом, рогом, копытом', 'n:sting': 'жало', 'n:tentacle': 'щупальце', 'n:squeeze': 'сдавливание', 'n:punch': 'кулак существа', 'n:kick': 'пинок существа',
    'f:divine-smite': 'Божественная кара', 'f:sneak-attack': 'Скрытая атака', 'e:fall': 'падение', 'e:trap-spikes': 'шипы, яма с кольями', 'e:trap-dart': 'отравленный дротик', 'e:trap-boulder': 'катящийся валун', 'e:trap-fire': 'огненные струи',
    'e:lava': 'лава', 'e:drowning': 'утопление, удушье', 'e:cold-exposure': 'мороз', 'e:heat-exposure': 'жара', 'e:acid-bath': 'кислотная ванна', 'e:poison-potion': 'яд, болезнь', 'e:bleed': 'кровотечение', 'i:alchemists-fire': 'алхимический огонь',
    'i:oil': 'масло', 'i:holy-water': 'святая вода', 'i:torch': 'факел', 'w:alchemists-fire': 'алхимический огонь', 'w:holy-water': 'святая вода', 'w:torch': 'факел'};
  function shortName(k) {
    var p = k.split(':'), id = p[1] || k, nm = STATIC[k];
    if (!nm && /-thrown$/.test(id)) nm = (NAMES[id.replace(/-thrown$/, '')] || id) + ' (метнули)';
    nm = nm || NAMES[id] || id;
    return nm.charAt(0).toUpperCase() + nm.slice(1);
  }
  function keyName(k) { var p = k.split(':')[0], n = shortName(k); return (CAT[p] || p) + ': ' + (STATIC[k] ? n.toLowerCase() : n); }
  function loadNames() {
    return Promise.all([fetch('../static/equipment.json').then(function (r) { return r.json(); }), fetch('../static/spells.json').then(function (r) { return r.json(); })]).then(function (a) {
      a[0].weapons.concat(a[0].gear).forEach(function (x) { NAMES[x.id] = x.name; });
      a[1].spells.forEach(function (x) { NAMES[x.id] = x.name; });
    }).catch(function () { /* без названий останутся id */ });
  }

  /* ---------- финалы добивания: название и что происходит ---------- */
  var FAMN = {claws: ['Когти — лоскуты', 'запасной финал без вида удара'], cut: ['Разрез', 'строка делится косыми линиями, части падают'], chop: ['Раскол', 'тяжёлая трещина сверху вниз'], strips: ['Полосы', 'горизонтальные полосы сматываются вбок'],
    pierce: ['Укол', 'светящееся отверстие, строка оседает'], impale: ['Пригвождена', 'оружие пробивает строку, её уносит вбок'], rubble: ['Обломки', 'трещины от удара, рассыпается кусками'], squash: ['Смята', 'плющится в полосу, пыль'],
    launch: ['Нокаут', 'выбита за край, вращается'], pixels: ['Пиксели', 'рассыпается квадратиками'], glass: ['Вдребезги', 'осколки, как стекло'], bite: ['Откушено', 'полукруглые «укусы»'], squeeze: ['Раздавлена', 'сжимается в комок и лопается'],
    drag: ['Утащена', 'щупальце утаскивает за край'], ash: ['Сгорает', 'огонь идёт вдоль строки, остаётся пепел'], charred: ['Обуглена молнией', 'негатив-вспышка, чернеет, сажу сдувает'], blast: ['Взрыв волной', 'кольца и разлёт кусков'],
    melt: ['Оплавлена', 'тает в лужу, пар'], wilt: ['Увяла', 'желтеет, оседает, туман и пузырьки'], wither: ['Иссушена', 'серея стареет, тёмные жилы, дымок души'], radiate: ['Рассеяна светом', 'добела и искрами вверх'],
    implode: ['Схлопнута', 'сжимается в точку с кольцом'], crt: ['Помехи и выключение', 'сбои, затем гаснет, как экран'], hush: ['Тихо угасает', 'серая, без пыли и шума'], sink: ['Проваливается', 'уходит вниз'],
    explode: ['Взрыв огненного шара', 'раздувается, пылающие обломки'], crater: ['Метеориты', 'падают, кратер, обломки'], holes: ['Дыры', 'пробитые и прожжённые отверстия'], rainbow: ['Радужные полосы', 'семь цветных полос разлетаются'],
    storm: ['Гроза', 'молнии и осколки'], shatter: ['Раскол льда', 'замерзает и рассыпается осколками'], bleed: ['Кровотечение', 'краснеет, капли, плавно гаснет']};
  function finNew() { return FX.finishVersion ? FX.finishVersion() === 'new' : FX.finishPick !== 'old'; }

  /* ---------- что можно показать: сцены и эффекты, ролики урона, финалы ---------- */
  var KIND = {scene: 'экран', edge: 'экран', float: 'угол', card: 'карточка', msg: 'послание', arrive: 'журнал', jt: 'журнал'};
  var STAGE = {card: 'tiles', arrive: 'journal', jt: 'journal'};
  var byName = function (a, b) { return a.name.localeCompare(b.name, 'ru'); };
  var norm = function (s) { return String(s).toLowerCase().replace(/ё/g, 'е'); };
  function add(it) { ITEMS[it.id] = it; return it; }
  function itemHTML(it) {
    var on = current && current.id === it.id;
    return '<button type="button" class="lab-item' + (it.desc ? ' two' : '') + '" data-id="' + esc(it.id) + '" data-q="' + esc(norm(it.name + ' ' + (it.group || '') + ' ' + (it.desc || '') + ' ' + (it.find || ''))) + '"' +
      (on ? ' aria-current="true"' : '') + '><span class="lab-item-name">' + esc(it.name) + '</span>' + (it.desc ? '<span class="lab-item-desc">' + esc(it.desc) + '</span>' : '') +
      '</button>';
  }
  function groupHTML(title, list) {
    return '<section class="lab-group"><h3>' + esc(title) + ' <small>' + list.length + '</small></h3><div class="lab-items">' + list.map(itemHTML).join('') + '</div></section>';
  }
  function drawFx() {
    $('#panel-fx').innerHTML = GROUPS.map(function (g) {
      return groupHTML(g[0], g[1].map(function (r) {
        return add({id: r[0], tab: 'fx', name: r[1], group: g[0], find: KIND[r[2]], stage: STAGE[r[2]] || 'screen', row: r,
          about: function () { return [['Когда', r[5]], ['Кто видит', r[6]]]; }, play: function () { run(r); }});
      }));
    }).join('');
  }
  function drawDmg() {
    var by = {};
    FX.DMG.keys().forEach(function (k) { var p = k.split(':')[0]; (by[p] = by[p] || []).push(k); });
    var order = CAT_ORDER.concat(Object.keys(by).filter(function (p) { return CAT_ORDER.indexOf(p) < 0; }));
    $('#panel-dmg').innerHTML = order.filter(function (p) { return by[p]; }).map(function (p) {
      return groupHTML(CAT_T[p] || CAT[p] || p, by[p].map(function (k) {
        return add({id: 'dmg:' + k, tab: 'dmg', name: shortName(k), group: CAT_T[p] || p, find: k, stage: 'tiles', key: k,
          about: function () { return [['Где', 'На второй карточке, удар обычной силы. На сайте лёгкий или сильный вариант ролика выбирается сам — по тому, сколько хитов снято.']]; },
          play: function () { playDmg(k); }});
      }).sort(byName));
    }).join('');
  }
  function drawFin() {
    $('#panel-fin').innerHTML = '<div class="lab-items wide">' + Object.keys(FX.FINAL_FAMILIES).map(function (k) {
      var n = FAMN[k] || [k, ''];
      return add({id: 'fin:' + k, tab: 'fin', name: n[0], desc: n[1], stage: 'fin', fam: k, ver: true, find: (FX.FINAL_FAMILIES[k] || []).map(keyName).join(' '),
        about: function () {
          var ks = FX.FINAL_FAMILIES[k] || [], nw = finNew() && (FX.FINAL_NOTES_NEXT || {})[k];
          return [['Что видно', nw || n[1]], ['Где играет', ks.length ? ks.map(keyName).join('; ') : 'нигде']];
        }, play: function () { playFin(k); }});
    }).sort(byName).map(itemHTML).join('') + '</div>';
  }
  add({id: 'site', tab: 'sim', name: 'Как на сайте', stage: 'tiles', play: function () { $('#sim').requestSubmit(); },
    about: function () { return [['Как', 'Меняете поля и нажимаете «Применить» — сайт сравнивает карточку с прошлым снимком и сам решает, что проиграть, точно как после обновления у игрока.']]; }});

  /* ---------- как играет каждая ---------- */
  function run(r) {
    var kind = r[2], name = r[3], data = r[4];
    if (kind === 'scene') FX.scene(name, typeof data === 'function' ? data() : Object.assign({}, data));
    else if (kind === 'edge') FX.edge(name, data);
    else if (kind === 'float') FX.float(name, Object.assign({}, data), name === 'damage' ? '<div class="mini-avatar">Э</div>' : '', name === 'damage' ? 'Эйр' : '');
    else if (kind === 'card') FX.card(targetTile(), name, Object.assign({}, data));
    else if (kind === 'jt') FX.journalStatus(document.querySelector('#lab-journal .jt'), name === 'open' ? 'done' : 'open', name);
    else if (kind === 'arrive') {
      var j = document.querySelector('#lab-journal .jt');
      j.classList.remove('fx-arrive'); void j.offsetWidth; j.classList.add('fx-arrive'); FX.h.sound('jt-new');
    } else if (kind === 'msg') {
      window.showMessage({key: 'lab-' + Date.now(), style: name, body: 'Ночью у колодца тебя будет ждать человек в сером плаще. Приходи один и не говори остальным.',
        sign: name === 'voice' ? '' : 'Незнакомец', typewriter: true, vanish: 0, sound: true}, {preview: true});
    }
  }
  function playDmg(k) {
    var kv = k.split(':'), ty = kv[0] === 'type' ? kv[1] : (['slash', 'pierce', 'bludg'].indexOf(kv[1]) >= 0 ? kv[1] : '');
    var hit = {n: 1, k: kv[0] === 'type' ? 'm' : kv[0], s: kv[0] === 'type' ? '' : kv[1], t: ty ? [ty] : [], c: $('#dmg-crit').checked, m: ''};
    FX.card(targetTile(), 'damage', {amount: 7, shield: $('#dmg-shield').checked, hit: hit});
  }
  // финал играет на строке сайта или на телевизоре (tv-stage.html в рамке): там свои стили, строки и размер эффектов
  var view = 'site', tvReady = null;
  function playFin(k) {
    var key = (FX.FINAL_FAMILIES[k] || [k])[0], go = function (F, row) {
      row.classList.remove('fallen', 'fallen-in');
      F.finish(row, {k: '', s: '', t: ['fire']}, {recipe: key, onDone: function () { row.classList.add('fallen', 'fallen-in'); }});
    };
    if (view === 'tv') tvStage().then(function (w) { if (view === 'tv') { syncTv(w); go(w.FX, w.document.getElementById('fin-row')); } }); else go(FX, $('#fin-row'));
  }
  function tvStage() {
    return tvReady || (tvReady = new Promise(function (ok) {
      var f = $('#fin-tv iframe');
      f.addEventListener('load', function () { syncTv(f.contentWindow); ok(f.contentWindow); }, {once: true});
      f.src = 'tv-stage.html';
    }));
  }
  function syncTv(w) {                  // тема, стиль, скорость, «без движения», версия и звук — как в лаборатории
    var a = document.documentElement, b = w.document.documentElement, F = w.FX;
    ['data-style', 'data-theme', 'data-theme-base', 'data-font', 'style'].forEach(function (n) { if (a.hasAttribute(n)) b.setAttribute(n, a.getAttribute(n)); else b.removeAttribute(n); });
    b.classList.toggle('fx-reduced', a.classList.contains('fx-reduced'));
    ['lab-font-css', 'lab-style-css'].forEach(function (id) {
      var from = document.getElementById(id), to = w.document.getElementById(id); if (!from || (to && to.href === from.href)) return;
      if (to) to.href = from.href; else w.document.head.appendChild(w.document.importNode(from, true));
    });
    F.speed = FX.speed; F.finishPick = FX.finishPick; F.bigScreen = true;
    F.onSound = function (k, tier) { if (FX.onSound) FX.onSound(k, tier); };
  }
  function setView(v) {
    view = v === 'tv' ? 'tv' : 'site'; save('finview', view);
    $('#fin-tv').hidden = view !== 'tv'; $('.t-fin .table-wrap').hidden = view === 'tv';
    $$('#view-seg button').forEach(function (b) { b.setAttribute('aria-pressed', b.dataset.view === view ? 'true' : 'false'); });
    if (view === 'tv') tvStage();
  }

  /* ---------- выбранная: название, когда и кто видит, версия ---------- */
  function sceneVer(it) { return it && it.row && it.row[2] === 'scene' && FX.SCENES_NEXT && FX.SCENES_NEXT[it.row[3]] && FX.SCENES[it.row[3]]; }
  function drawAbout() {
    var p = $('#fx-about');
    p.classList.remove('open', 'more');
    p.innerHTML = current ? current.about().map(function (kv) { var v = String(kv[1]); return '<b>' + esc(kv[0]) + '.</b> ' + esc(v.charAt(0).toUpperCase() + v.slice(1)); }).join('<br>') : '';
    requestAnimationFrame(function () { p.classList.toggle('more', p.scrollHeight > p.clientHeight + 2); });
  }
  function drawVer() {
    var seg = $('#ver-seg'), scene = sceneVer(current), fin = current && current.ver;
    seg.hidden = !scene && !fin; if (seg.hidden) return;
    var v = scene ? FX.sceneVersion(current.row[3]) : (finNew() ? 'new' : 'old');
    seg.querySelectorAll('button').forEach(function (b) { b.setAttribute('aria-pressed', b.dataset.ver === v ? 'true' : 'false'); });
  }
  function setStage(s) { $('#stage').dataset.stage = s; $('#view-seg').hidden = s !== 'fin'; if (s === 'fin') setView(pref('finview', 'site')); }
  function select(id, play) {
    var it = ITEMS[id]; if (!it) return;
    current = it; LAST[it.tab] = id;
    $$('.lab-item').forEach(function (b) { if (b.dataset.id === id) b.setAttribute('aria-current', 'true'); else b.removeAttribute('aria-current'); });
    $('#fx-title').textContent = it.name;
    drawAbout(); drawVer(); setStage(it.stage);
    try { history.replaceState(null, '', '#' + id); } catch (e) { /* файл */ }
    if (play) it.play();
  }
  function visible() { return $$('#panel-' + tab + ' .lab-item:not([hidden])'); }
  function step(d, focus) {           // соседняя в списке открытой вкладки (с учётом поиска), по кругу
    var list = visible(); if (!list.length) return;
    var i = -1;
    list.forEach(function (b, n) { if (current && b.dataset.id === current.id) i = n; });
    var b = list[i < 0 ? (d > 0 ? 0 : list.length - 1) : (i + d + list.length) % list.length];
    select(b.dataset.id, true);
    if (focus) b.focus({preventScroll: true});
    b.scrollIntoView({block: 'nearest'});
  }

  /* ---------- вкладки и поиск ---------- */
  function setTab(t, keep) {
    tab = t;
    $$('.lab-tabs [role=tab]').forEach(function (b) {
      var on = b.dataset.tab === t, row = b.parentNode; b.setAttribute('aria-selected', on ? 'true' : 'false'); b.tabIndex = on ? 0 : -1;
      if (on && row.scrollWidth > row.clientWidth) {   // на телефоне ряд вкладок прокручивается: выбранная целиком на виду
        var rr = row.getBoundingClientRect(), br = b.getBoundingClientRect();
        if (br.left < rr.left || br.right > rr.right) row.scrollLeft += br.left - rr.left - 14;
      }
    });
    $$('.lab-panel').forEach(function (p) { p.hidden = p.id !== 'panel-' + t; });
    $('.lab-tools').dataset.tab = t; $('#stage').dataset.tab = t;
    TARGET = t === 'sim' ? (+$('#sim').who.value || 0) : 1; markTarget();
    save('tab', t); filter();
    if (keep) return;
    var id = LAST[t];
    if (!id) { var f = visible()[0] || document.querySelector('#panel-' + t + ' .lab-item'); id = f ? f.dataset.id : 'site'; }
    select(id, false);
  }
  var COUNT = {};
  function filter() {
    var words = norm($('#q').value).trim().split(/\s+/).filter(Boolean);
    ['fx', 'dmg', 'fin'].forEach(function (t) {
      var n = 0;
      $$('#panel-' + t + ' .lab-item').forEach(function (b) { var ok = words.every(function (w) { return b.dataset.q.indexOf(w) >= 0; }); b.hidden = !ok; if (ok) n++; });
      $$('#panel-' + t + ' .lab-group').forEach(function (g) {
        var k = g.querySelectorAll('.lab-item:not([hidden])').length;
        g.hidden = !k; g.querySelector('h3 small').textContent = k;
      });
      COUNT[t] = n;
      document.querySelector('[data-count="' + t + '"]').textContent = n;
    });
    $('#empty').hidden = tab === 'sim' || COUNT[tab] > 0;
  }

  /* ---------- симулятор ---------- */
  function fillSim() {
    var f = $('#sim'), p = PEOPLE[+f.who.value || 0];
    f.hp.value = p.hp; f.max.value = p.max; f.temp.value = p.temp || 0; f.level.value = p.level; f.df.value = p.df || 0; f.ds.value = p.ds || 0;
    f.exh.value = p.exh || 0; f.roll.value = '';
    f.insp.checked = !!p.insp; f.conc.checked = !!p.conc; f.check.checked = !!p.check; f.dead.checked = !!p.dead;
    f.querySelectorAll('input[name=cond]').forEach(function (i) { i.checked = (p.conds || []).indexOf(i.value) >= 0; });
  }
  function initSim() {
    var f = $('#sim');
    f.who.innerHTML = PEOPLE.map(function (p, i) { return '<option value="' + i + '">' + esc(p.name) + (p.mine ? ' (мой)' : '') + '</option>'; }).join('');
    $('#sim-conds').innerHTML = Object.keys(FX.COND).map(function (c) { return '<label class="check"><input type="checkbox" name="cond" value="' + c + '"> ' + esc(FX.COND[c]) + '</label>'; }).join('');
    f.who.addEventListener('change', function () { fillSim(); if (tab === 'sim') { TARGET = +f.who.value || 0; markTarget(); } });
    f.addEventListener('submit', function (e) {
      e.preventDefault();
      var p = PEOPLE[+f.who.value || 0], before = state(p);
      p.max = Math.max(1, +f.max.value || p.max); p.hp = Math.max(0, Math.min(p.max, +f.hp.value)); p.temp = Math.max(0, +f.temp.value || 0);
      p.level = Math.max(1, +f.level.value || p.level); p.df = +f.df.value || 0; p.ds = +f.ds.value || 0;
      p.insp = f.insp.checked; p.conc = f.conc.checked; p.check = f.check.checked; p.dead = f.dead.checked;
      p.conds = Array.prototype.filter.call(f.querySelectorAll('input[name=cond]'), function (i) { return i.checked; }).map(function (i) { return i.value; });
      p.exh = Math.max(0, Math.min(6, +f.exh.value || 0));
      if (f.roll.value) {         // бросок, как его записал бы сервер (tracker.mark_roll), — вместе с последствиями
        var rk = f.roll.value.split(':'), k = rk[0], v = rk[1], n = ((p.roll || {}).n || 0) + 1;
        p.roll = {n: n, k: k, r: v === '20' ? 20 : v === '1' ? 1 : null, ok: v === 'ok' || v === '20'};
        if (k === 'death') {
          p.hp = 0;
          if (v === '20') { p.hp = 1; p.ds = 0; p.df = 0; } else if (v === '1') p.df = Math.min(3, (p.df || 0) + 2);
          else if (v === 'ok') p.ds = Math.min(3, (p.ds || 0) + 1); else p.df = Math.min(3, (p.df || 0) + 1);
        } else if (k === 'conc') { p.check = false; if (v === 'fail') p.conc = false; }
      }
      if (f.htype.value || f.hcrit.checked || f.hmod.value) {      // удар, как его записал бы сервер (tracker.mark_hit)
        var ty = f.htype.value, phys = ['slash', 'pierce', 'bludg'].indexOf(ty) >= 0;
        p.hit = {n: ((p.hit || {}).n || 0) + 1, k: ty ? (phys ? 'w' : 'm') : 'w', s: ty, t: ty, c: f.hcrit.checked, m: f.hmod.value};
      }
      var r = FX.diff(FX.parse(before), FX.parse(state(p)));
      var NAMES = {damage: 'урон', shield: 'удар принял щит', heal: 'лечение', temp: 'временные хиты', down: 'падение до 0', stable: 'стабилен',
        revive: 'снова в строю', dead: 'погиб', resurrect: 'воскрешён', 'conc-lost': 'концентрация сорвана', 'conc-start': 'начало концентрации',
        'conc-held': 'концентрация удержана', inspiration: 'вдохновение', 'insp-spend': 'вдохновение использовано', level: 'уровень',
        'cond-off': 'снятие состояния', 'save-ok': 'спасбросок выдержан', 'save-fail': 'спасбросок провален', 'death-ok': 'успех спасброска от смерти',
        'death-fail': 'провал спасброска от смерти', 'death-crit': '20 на спасброске от смерти', 'death-crit-fail': '1 на спасброске от смерти',
        'exh-on': 'истощение', blocked: 'удар отражён (иммунитет)', 'exh-warn': 'истощение 5 — тревога', 'exh-off': 'истощение снято'};
      var OWN = {hurt: 'красная кромка экрана', down: 'тёмная кромка «Без сознания»', heal: 'зелёная кромка', warn: 'тревожная кромка',
        death: 'сцена гибели', resurrect: 'сцена воскрешения'};
      $('#sim-out').textContent = r.cards.length ? 'Сыграет: ' + r.cards.map(function (x) {
        return x[0] === 'cond' ? FX.COND[x[1].id].toLowerCase() : (NAMES[x[0]] || x[0]) + (x[0] === 'damage' && x[1].heavy ? ' (сильный)' : x[0] === 'damage' && x[1].light ? ' (царапина)' : '');
      }).join(' → ') + (p.mine && r.owner.length ? ' · на экране владельца: ' + r.owner.map(function (k) { return OWN[k]; }).join(', ') : '') : 'Ничего не изменилось — анимации нет.';
      drawTiles();           // как live.js: новая разметка карточек → FX.scan сравнивает со снимком
      FX.scan($('#tiles'));
    });
    fillSim();
  }

  /* ---------- настройки ---------- */
  var AC = null;
  function audio() { if (!AC) { var C = window.AudioContext || window.webkitAudioContext; if (C) AC = new C(); } return AC; }
  function pref(k, d) { try { var v = localStorage.getItem('lab:' + k); return v === null ? d : v; } catch (e) { return d; } }
  function prefs() {
    $('#speed').value = pref('speed', '1'); drawSpeed();
    $('#sound').checked = pref('sound', '0') === '1'; $('#reduced').checked = pref('reduced', '0') === '1';
    apply();
  }
  function drawSpeed() {
    var sel = $('#speed'), seg = $('#speed-seg');
    if (!seg.children.length) {
      Array.prototype.forEach.call(sel.options, function (o) {
        var b = document.createElement('button'); b.type = 'button'; b.dataset.value = o.value; b.textContent = o.textContent;
        b.onclick = function () { sel.value = o.value; sel.dispatchEvent(new Event('change')); };
        seg.append(b);
      });
      sel.addEventListener('change', drawSpeed);
    }
    Array.prototype.forEach.call(seg.children, function (b) { b.setAttribute('aria-pressed', b.dataset.value === sel.value ? 'true' : 'false'); });
  }
  function save(k, v) { try { localStorage.setItem('lab:' + k, v); } catch (e) { /* ничего */ } }
  function apply() {
    document.documentElement.classList.toggle('fx-reduced', $('#reduced').checked);
    FX.speed = +$('#speed').value || 1;
    FX.onSound = $('#sound').checked ? function (k, tier) { var a = audio(); if (!a) return; if (a.state === 'suspended') a.resume(); if (FX.TUNES[k]) FX.TUNES[k](a, tier); } : null;
  }
  ['speed', 'sound', 'reduced'].forEach(function (id) {
    $('#' + id).addEventListener('change', function (e) { save(id, e.target.type === 'checkbox' ? (e.target.checked ? '1' : '0') : e.target.value); apply(); });
  });

  // live.js переназначает FX.onSound на свой сигнал — в лаборатории звук свой
  document.addEventListener('DOMContentLoaded', function () {
    drawFx(); drawDmg(); drawFin(); drawTiles(); initSim(); prefs();
    FX.forget(); FX.scan($('#tiles'));
    // высота «экрана» — чтобы выбранная строка не пряталась под ним при прокрутке
    var stage = $('#stage'), fit = function () { document.documentElement.style.setProperty('--stage-h', stage.offsetHeight + 'px'); };
    if (window.ResizeObserver) new ResizeObserver(fit).observe(stage); fit();

    // один щелчок по строке — анимация играет; стрелки — соседняя
    $$('.lab-panel').forEach(function (p) {
      p.addEventListener('click', function (e) { var b = e.target.closest('.lab-item'); if (b) select(b.dataset.id, true); });
      p.addEventListener('keydown', function (e) {
        if (!e.target.closest('.lab-item')) return;
        var d = {ArrowDown: 1, ArrowRight: 1, ArrowUp: -1, ArrowLeft: -1}[e.key]; if (!d) return;
        e.preventDefault(); step(d, true);
      });
    });
    $('#play').addEventListener('click', function () { if (current) current.play(); });
    $('#prev').addEventListener('click', function () { step(-1); });
    $('#next').addEventListener('click', function () { step(1); });
    $('#fx-about').addEventListener('click', function () { if (this.classList.contains('more')) this.classList.toggle('open'); });
    $('#ver-seg').addEventListener('click', function (e) {
      var b = e.target.closest('button[data-ver]'); if (!b || !current) return;
      var old = b.dataset.ver === 'old';
      if (sceneVer(current)) { FX.scenePick[current.row[3]] = old ? 'old' : 'new'; FX.skip(); }
      else if (current.ver) FX.finishPick = old ? 'old' : null;    // финалы: новая — частицы на canvas, момент удара, последний вздох
      else return;
      drawVer(); drawAbout(); current.play();
    });
    $('#fin-reset').addEventListener('click', function () {
      var w = view === 'tv' && $('#fin-tv iframe').contentWindow, row = w ? w.document.getElementById('fin-row') : $('#fin-row');
      if (row) row.classList.remove('fallen', 'fallen-in');
    });
    $('#view-seg').addEventListener('click', function (e) {
      var b = e.target.closest('button[data-view]'); if (!b || b.dataset.view === view) return;
      setView(b.dataset.view); if (current) current.play();
    });
    var box = $('#fin-tv'), size = function () { if (box.clientWidth) box.style.setProperty('--k', box.clientWidth / 1920); };
    if (window.ResizeObserver) new ResizeObserver(size).observe(box); size();
    // сменили тему в шапке — экран телевизора меняет её сразу
    new MutationObserver(function () { if (tvReady) tvReady.then(syncTv); }).observe(document.documentElement, {attributes: true, attributeFilter: ['data-style', 'data-theme', 'data-font']});
    ['dmg-shield', 'dmg-crit'].forEach(function (id) { $('#' + id).addEventListener('change', function () { if (current && current.tab === 'dmg') current.play(); }); });

    // вкладки: щелчок или стрелки влево-вправо по ним
    var tabs = $('.lab-tabs');
    tabs.addEventListener('click', function (e) { var b = e.target.closest('[role=tab]'); if (b && b.dataset.tab !== tab) setTab(b.dataset.tab); });
    tabs.addEventListener('keydown', function (e) {
      var d = {ArrowRight: 1, ArrowLeft: -1}[e.key]; if (!d) return;
      var all = $$('[role=tab]', tabs), i = all.indexOf(document.activeElement); if (i < 0) return;
      var b = all[(i + d + all.length) % all.length]; e.preventDefault(); b.focus(); setTab(b.dataset.tab);
    });
    var q = $('#q');
    q.addEventListener('input', function () { filter(); });
    q.addEventListener('keydown', function (e) {
      if (e.key === 'Escape' && q.value) { q.value = ''; filter(); }
      else if (e.key === 'ArrowDown') { var f = visible()[0]; if (f) { e.preventDefault(); select(f.dataset.id, true); f.focus(); } }
    });

    loadNames().then(function () { drawDmg(); drawFin(); filter(); if (current) { current = ITEMS[current.id] || current; $('#fx-title').textContent = current.name; drawAbout(); } });

    var h = decodeURIComponent((location.hash || '').slice(1)), start = ITEMS[h] ? h : null;
    var t = start ? ITEMS[start].tab : pref('tab', 'fx');
    if (['fx', 'dmg', 'fin', 'sim'].indexOf(t) < 0) t = 'fx';
    if (start) LAST[t] = start;
    setTab(t);
  });
})();
