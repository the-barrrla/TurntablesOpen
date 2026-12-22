// Кости в текстах (static/dice-text.js): разбор записи костей и слов вокруг неё — без браузера.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const D = require('../static/dice-text.js');

const one = (s) => { const f = D.find(s); assert.equal(f.length, 1, 'одна запись в: ' + s); return f[0]; };
const ctx = (s, k = 0) => { const d = D.find(s)[k]; return D.context(s.slice(0, d.i), s.slice(d.i + d.len)); };
const nums = (d) => [d.n, d.die, d.mod];

// запись: «NкM», пробелы вокруг знака, латиница и англ. d, минус трёх видов
assert.deepEqual(nums(one('5 (1к6 + 2) рубящего урона')), [1, 6, 2]);
assert.deepEqual(nums(one('2к8+3')), [2, 8, 3]);
assert.deepEqual(nums(one('Hit: 9 (2d6 + 2) slashing damage')), [2, 6, 2]);
assert.deepEqual(nums(one('1к4 - 1')), [1, 4, -1]);
assert.deepEqual(nums(one('1к4 − 1')), [1, 4, -1]);
assert.deepEqual(nums(one('1к4–1')), [1, 4, -1]);
assert.deepEqual(nums(one('18к10+36')), [18, 10, 36]);
assert.deepEqual(nums(one('бросьте 1к100')), [1, 100, 0]);
assert.equal(one('урон 10 (2к6 + 3).').raw, '2к6 + 3', 'кнопкой становится ровно запись, без скобок и точки');
// модификатор не забирается, если дальше ещё одна кость или это не число броска
assert.deepEqual(D.find('1к6 + 2к8 урона').map(nums), [[1, 6, 0], [2, 8, 0]]);
assert.deepEqual(nums(one('1к10 + уровень хитов')), [1, 10, 0]);
assert.deepEqual(D.find('1к6 + 20к6').map(nums), [[1, 6, 0], [20, 6, 0]]);
// не кости: слово «к20» без числа костей, выдуманные кости, запись внутри слова или числа
for (const s of ['бросок к20', '12к золотых', '3к7', '2к5 + 1', 'а12к6', '1к6м', 'x2d6', '0к6', '1234к6', 'до 15 футов', 'Сл 13', '2024-12-11']) {
  assert.equal(D.find(s).length, 0, 'не кости: ' + s);
}
assert.equal(D.find('').length, 0);
assert.equal(D.find(null).length, 0);

// что за бросок — по словам вокруг
const hit = 'Попадание: 10 (2к6 + 3) рубящего урона плюс 3 (1к6) урона кислотой.';
assert.deepEqual(ctx(hit, 0), {kind: 'damage', dtype: 'рубящий'});
assert.deepEqual(ctx(hit, 1), {kind: 'damage', dtype: 'кислота'});
assert.deepEqual(ctx('7 (1к8 + 3) колющего урона и 7 (2к6) урона ядом.', 0), {kind: 'damage', dtype: 'колющий'});
assert.deepEqual(ctx('7 (1к8 + 3) колющего урона и 7 (2к6) урона ядом.', 1), {kind: 'damage', dtype: 'яд'});
assert.deepEqual(ctx('получает 8к6 урона огнём при провале или половину при успехе'), {kind: 'damage', dtype: 'огонь'});
assert.deepEqual(ctx('получает урон электричеством 3к10. Затем'), {kind: 'damage', dtype: 'электричество'});
assert.deepEqual(ctx('1к6 + 2к8 урона излучением', 0), {kind: 'damage', dtype: 'излучение'});
assert.deepEqual(ctx('Hit: 9 (2d6 + 2) slashing damage plus 3 (1d6) acid damage.', 0), {kind: 'damage', dtype: 'рубящий'});
assert.deepEqual(ctx('Hit: 9 (2d6 + 2) slashing damage plus 3 (1d6) acid damage.', 1), {kind: 'damage', dtype: 'кислота'});
assert.deepEqual(ctx('урон силовым полем 1к4 + 1'), {kind: 'damage', dtype: 'силовое поле'});
assert.deepEqual(ctx('3 (1к6) некротического урона'), {kind: 'damage', dtype: 'некротический'});
assert.deepEqual(ctx('5 (2к4) урона'), {kind: 'damage', dtype: ''}, 'урон без вида');
assert.equal(ctx('Бонусным действием восстанавливаете 1к10 + уровень хитов.').kind, 'heal');
assert.equal(ctx('Существо восстанавливает 2к8 + 2 хитов.').kind, 'heal');
assert.equal(ctx('Вы получаете 2к4 + 2 временных хита.').kind, 'temp');
assert.equal(ctx('длится 1к4 раунда').kind, 'roll');
assert.equal(ctx('Хиты 135 (18к10 + 36)').kind, 'roll');
assert.equal(ctx('Цель получает урон. Затем бросьте 1к4 и').kind, 'roll', 'урон из прошлой фразы не считается');
assert.equal(ctx('если отряд идёт по ядру, бросьте 1к6').dtype, '', '«яд» внутри слова — не вид урона');

// подпись, границы суммы, итог
const d = one('2к6 + 3');
assert.equal(D.label(d), '2к6 + 3');
assert.equal(D.label(d, true), '4к6 + 3', 'крит: костей вдвое больше, модификатор тот же');
assert.equal(D.label(one('1к4 - 1')), '1к4 − 1');
assert.deepEqual(D.range(d), {n: 2, min: 2, max: 12});
assert.deepEqual(D.range(d, true), {n: 4, min: 4, max: 24});
assert.equal(D.total(d, 7, 'damage'), 10);
assert.equal(D.total(one('1к4 - 1'), 1, 'damage'), 0);
assert.equal(D.total(one('1к4 - 3'), 1, 'damage'), 0, 'урон не бывает меньше нуля');
assert.equal(D.total(one('1к4 - 3'), 1, 'roll'), -2);
assert.equal(D.average(d), 10);

// крит по правилу кампании: кинжал 1к4 + 4, выпало 3
assert.equal(D.critTotal(one('1к4 + 4'), 3, 'max'), 11, 'бросок и максимум костей');
assert.equal(D.critTotal(one('1к4 + 4'), 3, 'double'), 14, 'итог вдвое');

// настоящие тексты бестиария (их выгружает test_dice_text.py): каждая запись в скобках находится, урон определяется
const file = path.join(__dirname, 'dice_lines.json');
if (fs.existsSync(file)) {
  const lines = JSON.parse(fs.readFileSync(file, 'utf8'));
  let total = 0, dmg = 0, typed = 0;
  for (const s of lines) {
    const found = D.find(s), raw = found.map((x) => x.raw.replace(/\s/g, ''));
    for (const m of s.matchAll(/\((\d{1,2}[кd]\d{1,3}(?:\s?[+\-−]\s?\d{1,3})?)\)/g)) {
      total++;
      const k = raw.indexOf(m[1].replace(/\s/g, ''));
      assert.ok(k >= 0, 'запись «' + m[1] + '» не найдена в: ' + s);
      const c = D.context(s.slice(0, found[k].i), s.slice(found[k].i + found[k].len));
      if (/^\)\s*(?:\S+\s+)?урон|^\)\s*\S+\s+damage/.test(s.slice(found[k].i + found[k].len))) {
        dmg++;
        assert.equal(c.kind, 'damage', 'урон не распознан: ' + s);
        if (c.dtype) typed++;
      }
    }
  }
  assert.ok(total > 300, 'в бестиарии мало записей костей: ' + total);
  assert.ok(typed >= dmg * 0.95, 'вид урона определён реже, чем в 95% случаев: ' + typed + ' из ' + dmg);
  console.log('бестиарий: записей ' + total + ', урон ' + dmg + ', с видом урона ' + typed);
}
console.log('dice_text OK');
