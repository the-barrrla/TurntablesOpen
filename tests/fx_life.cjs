// Сцены гибели, воскрешения и стабилизации без браузера: один герой двумя карточками — сцена одна;
// погиб → «Отменить» → снова погиб — обе гибели видны; погибшего «три успеха» не стабилизируют.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const el = () => new Proxy(function () {}, {get: (t, k) => k === 'classList' ? {add() {}, remove() {}, contains: () => false} : k === 'style' ? {} : k === 'dataset' ? {} : () => el(), apply: () => el()});
const store = () => { const m = {}; return {getItem: (k) => (k in m ? m[k] : null), setItem: (k, v) => { m[k] = String(v); }, removeItem: (k) => { delete m[k]; }}; };
let cards = [];       // карточки героя на «странице»
const card = (key, fx) => ({
  dataset: {fxKey: key, fxName: 'Торин', fx}, offsetWidth: 10, offsetHeight: 10, getClientRects: () => [1],
  closest: () => null, matches: () => false, hasAttribute: (a) => a === 'data-fx-mine', querySelector: () => null,
  getBoundingClientRect: () => ({top: 100, bottom: 200})
});
const sandbox = {
  URL, Audio: function () { return {preload: '', cloneNode() { return this; }}; },
  window: {innerHeight: 900},
  document: {currentScript: {src: 'http://localhost/static/fx.js'}, documentElement: el(), body: el(), createElement: () => el(), addEventListener() {},
             querySelector: () => null, querySelectorAll: (sel) => (sel === '[data-fx-key]' || sel === '[data-fx-mine]' ? cards : [])},
  matchMedia: () => ({matches: false}), sessionStorage: store(), localStorage: store(),
  location: {pathname: '/'}, setTimeout: () => 0, clearTimeout() {}, console, Math, Date, JSON, Object, Array, String, Number, isNaN
};
sandbox.window = Object.assign(sandbox, {innerHeight: 900});
vm.runInNewContext(fs.readFileSync(path.join(__dirname, '../static', 'fx.js'), 'utf8'), sandbox, {filename: 'fx.js'});
const FX = sandbox.FX;
let scenes = [], played = [];
FX.scene = (k) => scenes.push(k);
FX.cards = (e, c) => played.push(...c.map((x) => x[0]));
FX.edge = FX.float = FX.odometer = FX.hpGhost = () => {};

// хиты;макс;врем;состояния;конц;проверка;вдохн;провалы;успехи;статус;уровень;истощение;бросок;удар
const S = (hp, f = 0, s = 0, status = 'alive', roll = '') => `${hp};20;0;;;0;0;${f};${s};${status};4;0;${roll};`;
const step = (tile, row) => { scenes = []; played = []; cards = [card('pc-1', tile), card('cb-5', row === undefined ? tile : row)]; FX.scan(); return scenes; };

assert.deepEqual(step(S(12)), [], 'первый взгляд — без сцен');
assert.deepEqual(step(S(0, 3, 0, 'dead')), ['death'], 'гибель: одна сцена на две карточки героя');
assert.deepEqual(step(S(12)), ['resurrect'], '«Отменить»: воскрешение');
assert.deepEqual(step(S(0, 3, 0, 'dead')), ['death'], 'снова погиб — сцена гибели снова видна');
// погибшему поставили три успеха (старые данные): не «стабилизирован», без «успеха спасброска»
assert.deepEqual(step(S(0, 3, 3, 'dead')), [], 'погибший не стабилизируется');
assert.ok(!played.includes('stable') && !played.includes('death-ok'), 'на карточке нет «Стабилизирован» и «успех»');
assert.deepEqual(step(S(0, 3, 3, 'dead', '7.death.20.1')), [], 'бросок 20 погибшего не играет «встаёт с 1 хитом»');
assert.ok(!played.includes('death-crit'), 'нет «Натуральная 20» у погибшего');

// одна карточка свежая, другая (строка боя) обновится позже — гибель не повторяется
step(S(12));
assert.deepEqual(step(S(0, 3, 0, 'dead'), S(12)), ['death'], 'свежая плитка: гибель');
assert.deepEqual(step(S(0, 3, 0, 'dead'), S(0, 3, 0, 'dead')), [], 'строка боя догнала — второй гибели нет');

// стабилизация — одна, повторная после нового падения — снова видна
step(S(0, 0, 2));
assert.deepEqual(step(S(0, 0, 3)), ['stable'], 'три успеха: стабилизирован');
step(S(0, 1, 0));
assert.deepEqual(step(S(0, 1, 3)), ['stable'], 'новое падение и снова три успеха — сцена снова');

// перезагрузка вкладки (снимки на месте): ничего не повторяется
assert.deepEqual(step(S(0, 1, 3)), [], 'без изменений — без сцен');
console.log('OK fx_life');
