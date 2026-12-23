// Калькулятор опасности своего врага (static/mon-cr.js): таблица «Руководства Мастера», разбор урона, бонуса атаки и Сл
// по тексту действий, итог — без браузера. Последним аргументом можно передать JSON со всеми существами бестиария
// (его пишет tests/test_bestiary_cr.py): расчёт по ним должен в основном совпадать с напечатанной опасностью.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const C = require('../static/mon-cr.js');

// таблица
assert.equal(C.rows.length, 34, 'строки от 0 до 30, включая 1/8, 1/4, 1/2');
assert.equal(C.row('1/2').xp, 100);
assert.equal(C.row('5').pb, 3);
assert.equal(C.row('17').dc, 19);
assert.equal(C.row('31'), null);
assert.equal(C.num('1/4'), 0.25);
assert.equal(C.num('12'), 12);
assert.deepEqual([3, 2, 1, 0, -1, -2, -3].map(C.steps), [1, 1, 0, 0, 0, -1, -1], 'каждые 2 единицы — ступень, в обе стороны');

// урон, бонус атаки, Сл
const HIT = 'Рукопашная атака оружием: +4 к попаданию, досягаемость 5 фт., одна цель. Попадание: 5 (1к6 + 2) рубящего урона.';
assert.equal(C.damage(HIT), 5);
assert.equal(C.damage('Попадание: 6 (1к8 + 2) рубящего урона или 7 (1к10 + 2) рубящего урона, если используется двумя руками.'), 7, '«или» — больший вариант, не сумма');
assert.equal(C.damage('Существо восстанавливает 7 (2к4 + 2) хитов.'), 0, 'лечение — не урон');
assert.equal(C.damage('Попадание: 1 колющий урон.'), 1, 'урон без костей');
assert.equal(C.atkOf('Скимитар: ' + HIT), 4);
assert.equal(C.dcOf('Цель должна преуспеть в спасброске Ловкости Сл 13.'), 13);

// мультиатака: три атаки — одна укусом и две когтями
const TROLL = 'Мультиатака: Тролль совершает три атаки: одну укусом и две когтями.\n' +
  'Укус: Рукопашная атака оружием: +7 к попаданию, досягаемость 5 фт., одна цель. Попадание: 7 (1к6 + 4) колющего урона.\n' +
  'Коготь: Рукопашная атака оружием: +7 к попаданию, досягаемость 5 фт., одна цель. Попадание: 11 (2к6 + 4) рубящего урона.';
assert.equal(C.offense(TROLL, '', TROLL).dpr, 29, 'укус 7 и два когтя по 11');
// перезарядка: первый раунд дыханием, дальше обычной атакой — среднее за три раунда
const BREATH = 'Укус: Рукопашная атака оружием: +6 к попаданию, досягаемость 5 фт., одна цель. Попадание: 10 (2к6 + 3) колющего урона.\n' +
  'Огненное дыхание (перезарядка 5–6): Каждое существо в 30-футовом конусе совершает спасбросок Ловкости Сл 13, получая 24 (7к6) урона огнём при провале.';
const br = C.offense(BREATH, '', BREATH);
assert.equal(br.base, 10);
assert.equal(br.burst, 24);
assert.equal(br.dpr, 15, '(24 + 2 × 10) / 3');

// итог
const goblin = {hp: 7, ac: 15, actions: 'Скимитар: ' + HIT};
let e = C.estimate(goblin);
assert.equal(e.def.row.cr, '1/4', 'хиты 7 — строка 1/8, КД 15 на 2 выше ожидаемого — ступень вверх');
assert.equal(e.off.dpr, 5);
assert.equal(e.off.atk, 4);
assert.equal(e.row.cr, '1/4');
e = C.estimate(goblin, {dpr: 60});
assert.equal(e.off.row.cr, '8', 'свой урон за раунд вместо оценки');
assert.equal(e.row.cr, '4');
assert.equal(C.estimate({hp: 1, ac: 10, actions: ''}).row.cr, '0');

// сопротивления: физический урон от немагического оружия учитывается сам, одна стихия — по галочке
e = C.estimate({hp: 50, ac: 13, res: 'дробящий, колющий, рубящий от немагических атак', actions: ''});
assert.ok(e.def.useResist);
assert.equal(e.def.effHp, 100, 'ожидаемая опасность до 4 — хиты × 2');
e = C.estimate({hp: 50, ac: 13, res: 'огонь', actions: ''});
assert.ok(e.def.canResist && !e.def.useResist);
assert.equal(e.def.effHp, 50);
assert.equal(C.estimate({hp: 50, ac: 13, res: 'огонь', actions: ''}, {resist: true}).def.effHp, 100);

// легендарное сопротивление, спасброски, сопротивление магии
e = C.estimate({hp: 200, ac: 18, saves: 'ЛОВ +6, ТЕЛ +9, МДР +6, ХАР +8', actions: '',
  traits: 'Легендарное сопротивление (3/день): Если дракон проваливает спасбросок, он может вместо этого преуспеть.\nСопротивление магии: преимущество.'});
assert.equal(e.def.effHp, 260, 'по 20 хитов за каждое использование при ожидаемой опасности 5–10');
assert.equal(e.def.effAc, 22, '+2 за 4 спасброска и +2 за сопротивление магии');
assert.ok(C.estimate({hp: 30, ac: 12, traits: 'Использование заклинаний: маг 5 уровня', actions: ''}).notes.length, 'заклинатель — подсказка вписать урон самому');

let checks = 30;
// все существа бестиария
if (process.argv[2]) {
  const idx = (cr) => C.rows.findIndex((r) => r.cr === String(cr));
  // у духов заклинаний призыва опасности нет («—»): сравнивать не с чем
  const all = JSON.parse(fs.readFileSync(process.argv[2], 'utf8')).filter((m) => idx(m.cr) >= 0);
  const compare = (ms, what) => {
    let exact = 0, near1 = 0, near2 = 0;
    for (const m of ms) {
      const d = Math.abs(C.estimate(m).row.i - idx(m.cr));
      exact += d === 0; near1 += d <= 1; near2 += d <= 2;
    }
    const pct = (k) => Math.round(100 * k / ms.length);
    console.log(`${what}: ${ms.length} существ, опасность совпала у ${pct(exact)}%, ±1 ступень — ${pct(near1)}%, ±2 — ${pct(near2)}%`);
    return [pct(exact), pct(near1), pct(near2)];
  };
  const srd = all.filter((m) => !m.from_book), books = all.filter((m) => m.from_book);
  assert.ok(srd.length > 300, 'существ в бестиарии: ' + srd.length);
  const [exact, near1, near2] = compare(srd, 'бестиарий');
  assert.ok(exact >= 33 && near1 >= 80 && near2 >= 90, 'расчёт по бестиарию не стал хуже');
  // среди существ из книг много заклинателей и тех, кто опасен не уроном: их урон калькулятор просит вписать самому
  assert.ok(compare(books, 'из книг')[2] >= 80, 'у существ из книг расчёт в целом рядом');
  checks += 3;
}
console.log('проверок калькулятора: ' + checks);
