// Логика анимаций урона без браузера: разбор снимка, степени, критический удар, сопротивление, иммунитет, реестр.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const el = () => new Proxy(function () {}, {get: (t, k) => k === 'classList' ? {add() {}, remove() {}, contains: () => false} : k === 'style' ? {} : k === 'dataset' ? {} : () => el(), apply: () => el()});
const sandbox = {
  URL, Audio: function () { return {preload: '', cloneNode() { return this; }}; },
  window: {}, document: {currentScript: {src: 'http://localhost/static/fx.js'}, documentElement: el(), body: el(), createElement: () => el(), querySelectorAll: () => [], addEventListener() {}},
  matchMedia: () => ({matches: false}), sessionStorage: {getItem: () => null, setItem() {}}, localStorage: {getItem: () => null, setItem() {}},
  location: {pathname: '/'}, setTimeout: () => 0, clearTimeout() {}, console, Math, Date, JSON, Object, Array, String, Number, isNaN
};
sandbox.window = sandbox;
for (const f of ['fx.js', 'fx-damage.js']) vm.runInNewContext(fs.readFileSync(path.join(__dirname, '../static', f), 'utf8'), sandbox, {filename: f});
const FX = sandbox.FX;
const snap = (hp, max, temp, hit) => `${hp};${max};${temp};;;0;0;0;0;alive;4;0;;${hit || ''}`;
const diff = (a, b) => FX.diff(FX.parse(a), FX.parse(b));

assert.equal(JSON.stringify(FX.parse(snap(10, 20, 0, '3.w.longsword.slash+pierce.1.r')).hit), JSON.stringify({n: 3, k: 'w', s: 'longsword', t: ['slash', 'pierce'], c: true, m: 'r'}), 'удар разбирается');
assert.equal(FX.parse(snap(10, 20, 0)).hit, null, 'без поля удара — null');

// обычный удар: 20 -> 14 из 36 (17%) — «обычный»; без типа — как раньше, без поля hit
let r = diff(snap(20, 36, 0), snap(14, 36, 0));
assert.equal(r.cards[0][0], 'damage'); assert.ok(!r.cards[0][1].heavy && !r.cards[0][1].light && !r.cards[0][1].hit);
// тот же удар с типом: в данных удар есть
r = diff(snap(20, 36, 0), snap(14, 36, 0, '1.m.fire.fire.0.'));
assert.equal(r.cards[0][1].hit.t[0], 'fire');
// старый удар (тот же счётчик) не повторяется
r = diff(snap(20, 36, 0, '1.m.fire.fire.0.'), snap(14, 36, 0, '1.m.fire.fire.0.'));
assert.equal(r.cards[0][1].hit, null, 'тот же счётчик — удар не новый');
// критический: обычный -> тяжёлый (и кромка экрана владельца)
r = diff(snap(20, 36, 0), snap(14, 36, 0, '1.w..slash.1.'));
assert.ok(r.cards[0][1].heavy && r.owner.includes('hurt'), 'крит поднимает степень');
// сопротивление: тяжёлый -> обычный; уязвимость: обычный -> тяжёлый
r = diff(snap(36, 36, 0), snap(20, 36, 0, '1.m.fire.fire.0.r'));
assert.ok(!r.cards[0][1].heavy, 'сопротивление снижает степень');
r = diff(snap(20, 36, 0), snap(14, 36, 0, '1.m.fire.fire.0.v'));
assert.ok(r.cards[0][1].heavy, 'уязвимость повышает степень');
// царапина + крит -> обычный
r = diff(snap(36, 36, 0), snap(35, 36, 0, '1.w..slash.1.'));
assert.ok(!r.cards[0][1].light, 'крит делает царапину обычным ударом');
// иммунитет: хиты те же -> «удар отражён»; без иммунитета хиты те же -> ничего
r = diff(snap(20, 36, 0), snap(20, 36, 0, '1.m.fire.fire.0.i'));
assert.equal(r.cards.map(c => c[0]).join(), 'blocked');
assert.equal(diff(snap(20, 36, 0), snap(20, 36, 0, '1.m.fire.fire.0.')).cards.length, 0);
// щит: урон сквозь щит и полное поглощение несут удар
r = diff(snap(20, 36, 5), snap(18, 36, 0, '2.w..slash.0.'));
assert.ok(r.cards[0][1].shield && r.cards[0][1].hit);
r = diff(snap(20, 36, 5), snap(20, 36, 2, '2.w..slash.0.'));
assert.equal(r.cards[0][0], 'shield'); assert.ok(r.cards[0][1].hit);
// реестр: подтип важнее типа, нет ролика — null (когти)
const D = FX.DMG; assert.equal(D.recipe({k: 'w', s: 'x', t: ['fire']}), null);
D.add('type:fire', () => ({html: 'F'})); D.add('s:fireball', () => ({html: 'B'}));
assert.equal(D.recipe({k: 's', s: 'fireball', t: ['fire']})({}).html, 'B');
assert.equal(D.recipe({k: 'm', s: 'fire', t: ['fire']})({}).html, 'F');
assert.equal(D.recipe({k: 'w', s: 'longsword', t: ['slash']}), null);
// карточка урона собирается с роликом, критом и щитом
const b = FX.CARDS.damage.build({amount: 5, shield: true, hit: {k: 's', s: 'fireball', t: ['fire'], c: true, m: ''}});
assert.ok(b.html.includes('B') && b.html.includes('fxc-crit') && b.html.includes('fxc-shield'));
assert.equal(FX.CARDS.damage.build({amount: 5}).html.includes('fxc-slash'), true, 'без типа — когти');
assert.equal(FX.CARDS.blocked.build({hit: {t: ['cold']}}).sound, 'dmg-block');
console.log('fx_damage ok');

// ролики оружия вблизи: отдельная песочница, чтобы не мешать проверкам реестра выше
const sb2 = Object.assign({}, sandbox, {window: {}}); sb2.window = sb2;
for (const f of ['fx.js', 'fx-damage.js', 'fx-strike.js', 'fx-melee.js', 'fx-ranged.js', 'fx-magic.js', 'fx-spells.js', 'fx-env.js', 'fx-finish.js', 'fx-final.js']) vm.runInNewContext(fs.readFileSync(path.join(__dirname, '../static', f), 'utf8'), sb2, {filename: f});
const M = sb2.FX.DMG, keys = M.keys();
assert.ok(keys.length >= 50, 'ролики зарегистрированы: ' + keys.length);
for (const k of keys) for (const tier of ['light', 'normal', 'heavy']) for (const sh of [0, .18]) {
  const r = M.recipe({k: k.split(':')[0], s: k.split(':')[1], t: []})({amount: 5}, tier, sh);
  assert.ok(r.html.length > 20 && r.host !== undefined && r.sound.startsWith('dmg-'), k + ' ' + tier);
  assert.equal(typeof sb2.FX.TUNES[r.sound], 'function', 'у ролика ' + k + ' есть звук ' + r.sound);
}
// каждое оружие ближнего боя из справочника имеет свой ролик, природное «когти» — нет (остаются прежние когти)
const eq = JSON.parse(fs.readFileSync(path.join(__dirname, '../static/equipment.json'), 'utf8')).weapons;
for (const w of eq.filter(w => !w.ranged)) assert.ok(M.has('w:' + w.id), 'нет ролика для ' + w.id);
for (const w of eq.filter(w => w.ranged && w.damage)) assert.ok(M.has('w:' + w.id), 'нет ролика снаряда для ' + w.id);
for (const id of ['javelin', 'spear-thrown', 'trident-thrown', 'dagger-thrown', 'handaxe-thrown', 'light-hammer-thrown']) assert.ok(M.has('w:' + id), 'нет брошенного ' + id);
for (const id of ['alchemists-fire', 'oil', 'holy-water', 'torch']) assert.ok(M.has('i:' + id), 'нет метаемого предмета ' + id);
assert.equal(M.recipe({k: 'n', s: 'claws', t: ['slash']}), null, 'когти — прежняя анимация');
assert.equal(M.recipe({k: 'n', s: '', t: ['slash']}), null, 'природное без названия — когти');
assert.ok(M.recipe({k: 'n', s: 'bite', t: ['pierce']}), 'укус — свой ролик');
assert.ok(M.recipe({k: 'w', s: '', t: ['bludg']}), 'своё оружие без id — по виду урона');
for (const t of ['fire', 'cold', 'lightning', 'thunder', 'acid', 'poison', 'necrotic', 'radiant', 'force', 'psychic']) {
  assert.ok(M.has('type:' + t), 'нет ролика типа ' + t);
  assert.ok(M.edgeColor({t: [t]}).includes('--fx-' + t), 'цвет кромки ' + t);
  assert.ok(M.tint({t: [t]}).includes('--sc'), 'цвет щита ' + t);
}
assert.equal(M.edgeColor({t: ['slash']}), '', 'у физического урона кромка прежняя');
const two = M.recipe({k: 's', s: 'unknown', t: ['fire', 'radiant']})({amount: 5}, 'heavy', 0);
assert.ok(two.html.split('fxk-still').length === 3 && typeof two.run === 'function', 'два типа: главный и тонкий второй слой');
assert.equal(two.sound, 'dmg-fire', 'звук у главного типа');
assert.equal(M.recipe({k: 'm', s: 'psychic', t: ['psychic']})({}, 'normal', 0).host, 'fx-none', 'психический урон не двигает карточку');
// заклинания и умения: все id есть в справочнике, ролики собираются, звуки есть
const spellIds = new Set(JSON.parse(fs.readFileSync(path.join(__dirname, '../static/spells.json'), 'utf8')).spells.map(s => s.id));
assert.ok(M.spells.length >= 45, 'заклинаний с роликами: ' + M.spells.length);
for (const id of M.spells) {
  assert.ok(spellIds.has(id), 'заклинания нет в справочнике: ' + id);
  for (const tier of ['light', 'normal', 'heavy']) {
    const r = M.recipe({k: 's', s: id, t: []})({amount: 5, hit: {t: []}}, tier, .18);
    assert.ok(r.html.length > 30 && r.host, id + ' ' + tier);
    assert.equal(typeof sb2.FX.TUNES[r.sound], 'function', 'звук заклинания ' + id);
  }
}
for (const key of ['f:divine-smite', 'f:sneak-attack', 'w:breath', 'n:breath']) {
  for (const tier of ['light', 'normal', 'heavy']) {
    const r = M.recipe({k: key[0], s: key.split(':')[1], t: ['fire']})({amount: 5, hit: {t: ['fire']}}, tier, 0);
    assert.ok(r.html.length > 30 && typeof sb2.FX.TUNES[r.sound] === 'function', key + ' ' + tier);
  }
}
assert.equal(M.recipe({k: 's', s: 'fireball', t: ['fire']})({hit: {t: ['fire']}}, 'light', 0).host, 'fx-swell', 'Огненный шар не слабее обычного');
assert.equal(M.recipe({k: 's', s: 'unknown-spell', t: ['cold']})({hit: {t: ['cold']}}, 'normal', 0).sound, 'dmg-cold', 'заклинание без своего ролика — по типу урона');
// окружение и ловушки: все id из серверного списка (fx_hits.ENV) имеют ролик, три степени, звук
const envIds = JSON.parse(fs.readFileSync(path.join(__dirname, 'env_ids.json'), 'utf8'));
for (const id of envIds) for (const tier of ['light', 'normal', 'heavy']) {
  assert.ok(M.has('e:' + id), 'нет ролика окружения ' + id);
  const r = M.recipe({k: 'e', s: id, t: []})({amount: 5, hit: {t: []}}, tier, .18);
  assert.ok(r.html.length > 30 && r.host, id + ' ' + tier);
  assert.equal(typeof sb2.FX.TUNES[r.sound], 'function', 'звук окружения ' + id);
}
// финал добивания: запасной вариант «когти», разбор метки
const fin = sb2.FX.CARDS.final.build({});
assert.ok(fin.html.includes('fxc-slash') && fin.sound === 'heavy' && fin.tier === 'heavy', 'запасной финал — когти');
assert.equal(typeof sb2.FX.finals, 'function', 'FX.finals подключена');
assert.equal(sb2.FX.finish, undefined, 'без Web Animations движок финалов не включается — остаются запасные когти');
// новые эффекты карточки (static/fx-cards.js): печати поверх прежних рисунков и мини-карточка для каждого события
const isl = [];
const sb3 = Object.assign({}, sandbox); sb3.window = sb3; delete sb3.FX;
for (const f of ['fx.js', 'fx-damage.js', 'fx-cards.js']) vm.runInNewContext(fs.readFileSync(path.join(__dirname, '../static', f), 'utf8'), sb3, {filename: f});
const C3 = sb3.FX.CARDS;
sb3.FX.island = d => { isl.push(d); };
for (const n of ['temp', 'shield', 'down', 'revive', 'dead', 'resurrect', 'death-ok', 'death-fail', 'death-crit', 'death-crit-fail', 'stable', 'save-ok', 'save-fail', 'nat20', 'nat1'])
  assert.ok(C3[n] && C3[n].build({}).html.includes('nxf'), 'новый рисунок: ' + n);
assert.ok(C3.cond.build({id: 'poisoned'}).html.includes('--cond-poisoned'), 'у состояния — печать его цвета');
assert.ok(C3['cond-off'].build({id: 'poisoned', name: 'Отравлен'}).html.includes('nxf-seal half'), 'состояние снято — печать раскалывается');
assert.ok(C3.damage.build({amount: 5, hit: {k: 'w', s: '', t: ['slash'], c: true, m: ''}}).html.includes('крит'), 'крит — печать');
assert.ok(C3.damage.build({amount: 5, hit: {k: 'm', s: 'fire', t: ['fire'], c: false, m: 'r'}}).html.includes('½'), 'сопротивление — печать ½');
assert.ok(!C3.damage.build({amount: 5}).html.includes('nxf-seal'), 'обычный удар — без печати');
for (const n of Object.keys(C3).filter(n => n !== 'final' && n !== 'ko')) {
  isl.length = 0; sb3.FX.float(n, {amount: 3, id: 'poisoned', name: 'Отравлен', level: 5}, '', 'Торин');
  assert.ok(isl.length === 1 && isl[0].name === 'Торин' && (isl[0].kind || isl[0].cond), 'мини-карточка есть для: ' + n);
}
const off = sb3.FX.diff(sb3.FX.parse('10;20;0;poisoned,prone;;0;0;0;0;alive;4;0;;'), sb3.FX.parse('10;20;0;;;0;0;0;0;alive;4;0;;'));
assert.equal(JSON.stringify(off.cards[0][1].ids), JSON.stringify(['poisoned', 'prone']), 'какие состояния сняты — известно');
console.log('fx_melee ok');

// рисунок каждого ролика (static/fx-strike.js) — на поддельном canvas: три силы удара, карточка и длинная строка боя, тёмная и светлая тема.
// Ошибка в рисунке, NaN в координатах или отрицательный радиус на сайте оборвали бы анимацию молча
const parts = [];
function Fin() {}
Fin.prototype.add = function (p) { p.wait = p.wait || 0; parts.push(p); return p; };
Fin.prototype.paint = function (draw, o) { o = o || {}; return this.add({shape: 'paint', draw, x: 0, y: 0, life: o.life || 1, wait: o.wait || 0, add: !!o.add}); };
Fin.prototype.by = function (a, b, c) { return [a, b, c][this.tier]; };
let where = '';
const num = a => { for (const v of a) if (typeof v === 'number') assert.ok(Number.isFinite(v), where + ': не число в рисунке'); };
const paintStop = {addColorStop(o, c) { assert.ok(o >= 0 && o <= 1 && !/NaN|undefined/.test(c), where + ': цвет ' + c); }};
const g = new Proxy({}, {get: (t, k) => k in t ? t[k] : (...a) => {
  num(a);
  if (k === 'arc') assert.ok(a[2] >= 0, where + ': радиус ' + a[2]);
  if (k === 'ellipse') assert.ok(a[2] >= 0 && a[3] >= 0, where + ': радиусы ' + a[2] + ', ' + a[3]);
  if (k === 'createRadialGradient') assert.ok(a[2] >= 0 && a[5] >= 0, where + ': градиент ' + a);
  return /^create/.test(k) ? paintStop : undefined;
}, set: (t, k, v) => { if (typeof v === 'number') num([v]); if (typeof v === 'string') assert.ok(!/NaN|undefined/.test(v), where + ': ' + String(k) + ' = ' + v); t[k] = v; return true; }});
sb2.FX.FinCtx = Fin; sb2.FX.finZoom = () => 1; sb2.Path2D = function () { return {rect() {}, roundRect() {}, ellipse() {}}; };
sb2.requestAnimationFrame = () => 0; sb2.cancelAnimationFrame = () => {};
let latest = [0, ''], drawn = 0, light = false;
sb2.getComputedStyle = () => ({colorScheme: light ? 'light' : 'dark', borderTopLeftRadius: '12px'});
for (const [w, h] of [[394, 139], [1390, 92], [180, 40]]) for (light of [false, true]) for (const key of keys) for (const tier of ['light', 'normal', 'heavy']) {
  const [k, z] = key.split(':'); where = key + ' ' + tier + ' ' + w + '×' + h;
  const types = key.endsWith(':breath') ? ['fire', 'cold', 'psychic', 'slash'] : [''];
  for (const t of types) {
    parts.length = 0;
    const r = M.recipe({k, s: z, t: []})({amount: 5, hit: {k, s: z, t: t ? [t] : []}}, tier, 0);
    assert.equal(typeof r.run, 'function', where + ': нет рисунка');
    const layer = {offsetWidth: w, offsetHeight: h, classList: {add() {}}};
    const stop = r.run(layer); assert.equal(typeof stop, 'function', where); stop();
    assert.ok(parts.length > 3, where + ': почти пусто — ' + parts.length);
    for (const p of parts) {
      num([p.x, p.y, p.vx, p.vy, p.s, p.life, p.wait, p.grow].filter(v => v !== undefined)); assert.ok(p.life > 0, where + ': жизнь ' + p.life);
      if (p.wait + p.life > latest[0]) latest = [p.wait + p.life, where];
      if (p.draw) for (const at of [0, .02, .11, .3, .6, .97]) { p.draw(g, at * p.life, p); drawn++; }
    }
  }
}
assert.ok(latest[0] <= 2.6, 'рисунок намного длиннее карточки (1,8 с, под конец он гаснет — fxk-out в fx-strike.css): ' + latest.join(' '));
assert.ok(fs.readFileSync(path.join(__dirname, '../static/fx-strike.css'), 'utf8').includes('animation: fxk-out .3s linear 1.5s both'), 'рисунок гаснет до конца карточки, а не обрывается');
assert.equal(FX.CARDS.damage.dur, 1700, 'длина карточки урона сменилась — поменять и fxk-out');
console.log('fx_strike ok: роликов ' + keys.length + ', рисунков проверено ' + drawn + ', самый длинный ' + latest[0].toFixed(2) + ' с — ' + latest[1]);
