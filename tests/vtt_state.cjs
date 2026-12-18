// Поле (static/vtt.js): чистые расчёты клиента — применение дельт, привязка к клеткам, камера «за ходом», расстояние.
// Запускается из tests/test_vtt_client.py. DOM не нужен: без document файл только отдаёт window.VTT.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');

const sandbox = {window: {}};
vm.createContext(sandbox);
vm.runInContext(fs.readFileSync(path.join(__dirname, '..', 'static', 'vtt.js'), 'utf8'), sandbox);
const V = sandbox.window.VTT;
// значения из песочницы vm — из другого «мира» объектов: сравниваем через JSON
const eq = (a, b, msg) => assert.deepEqual(JSON.parse(JSON.stringify(a)), b, msg);
const tok = (id, x, y, more) => Object.assign({id, x, y, key: 't:' + id, size: 'medium', cells: 1, live: {}}, more);

// ---------- применение состояния ----------
const S = {tokens: {}, combat: null, field: {id: 1}, tv: {}, rev: 0, lv: 0, pg: 0};
let ch = V.mergeState(S, {full: true, rev: 5, lv: 2, pg: 0, tokens: [tok(1, 35, 35), tok(2, 105, 35)], combat: null, field: {id: 1, title: 'Склеп'}, undo: true, redo: false});
eq([ch.added, ch.changed, ch.removed, ch.full], [[1, 2], [], [], true], 'полное состояние: все фишки новые');
assert.equal(S.rev, 5); assert.equal(S.field.title, 'Склеп'); assert.equal(S.undo, true);

ch = V.mergeState(S, {rev: 6, tokens: [tok(2, 175, 35)], gone: []});
eq([ch.added, ch.changed, ch.removed], [[], [2], []], 'дельта: изменилась одна фишка');
assert.equal(S.tokens[2].x, 175); assert.equal(S.tokens[1].x, 35, 'остальные не тронуты');
assert.equal(S.combat, null, 'дельта без блока боя бой не трогает');

ch = V.mergeState(S, {rev: 7, tokens: [tok(3, 245, 35)], gone: [1, 99]});
eq([ch.added, ch.changed, ch.removed], [[3], [], [1]], 'новая фишка и исчезнувшая; неизвестный номер в «gone» не мешает');
eq(Object.keys(S.tokens), ['2', '3']);

ch = V.mergeState(S, {rev: 7, lv: 3, tokens: [], gone: [], live: {2: tok(2, 175, 35, {live: {hp: 3, max: 7}}), 3: tok(3, 245, 35)}, combat: {map: 1, turn: 't:2', next: 't:3', order: []}});
eq(ch.changed.sort(), [2, 3], 'живые данные обновляют все видимые фишки');
assert.equal(S.tokens[2].live.hp, 3); assert.equal(S.combat.turn, 't:2'); assert.equal(S.lv, 3);

ch = V.mergeState(S, {full: true, rev: 9, tokens: [tok(3, 245, 35)]});
eq([ch.changed, ch.removed], [[3], [2]], 'полное состояние убирает «призраков», которых на сервере уже нет');

ch = V.mergeState(S, {tv: {on: true, seq: 4}});
eq([ch.added, ch.changed, ch.removed], [[], [], []]); assert.equal(S.tv.seq, 4, 'ответ только про ТВ фишки не трогает');

// ---------- привязка к клеткам: те же правила, что на сервере (turntables/vtt.py: snap) ----------
const g = {type: 'square', px: 70, py: 70, ox: 0, oy: 0, ft: 5};
eq(V.snapPoint(g, 180, 180, 'medium'), {x: 175, y: 175}, 'Средний — центр клетки');
eq(V.snapPoint(g, 180, 180, 'huge'), {x: 175, y: 175}, 'Огромный (3 × 3) — центр клетки');
eq(V.snapPoint(g, 300, 400, 'large'), {x: 280, y: 420}, 'Большой (2 × 2) — пересечение линий');
eq(V.snapPoint(g, 10, 60, 'tiny'), {x: 17.5, y: 52.5}, 'Крошечный — четверть клетки');
eq(V.snapPoint({type: 'square', px: 50, ox: 13, oy: 7}, 120, 120, 'small'), {x: 138, y: 132}, 'сдвиг сетки учитывается');
eq(V.snapPoint({type: 'none', px: 70, ox: 0, oy: 0}, 181, 183, 'medium'), {x: 181, y: 183}, 'без сетки — без привязки');
eq(V.snapPoint(g, -10, -80, 'medium'), {x: -35, y: -105}, 'закулисье: отрицательные клетки');

// ---------- расстояние в футах (5/5/5) ----------
assert.equal(V.distFt(g, {x: 35, y: 35}, {x: 245, y: 35}), 15, 'три клетки по прямой — 15 фт.');
assert.equal(V.distFt(g, {x: 35, y: 35}, {x: 245, y: 175}), 15, 'диагональ стоит как прямая (5/5/5)');
assert.equal(V.distFt(Object.assign({}, g, {ft: 10}), {x: 35, y: 35}, {x: 105, y: 35}), 10, 'клетка 10 фт.');

// ---------- камера «за ходом» ----------
const tokens = {1: tok(1, 350, 350, {key: 'pc:1'}), 2: tok(2, 490, 350, {key: 'en:5'}), 3: tok(3, 5000, 5000, {key: 't:3'})};
const combat = {map: 1, turn: 'pc:1', next: 'en:5', order: [{key: 'pc:1'}, {key: 'en:5'}]};
let c = V.turnCamera(tokens, combat, g, 1920, 1080);
assert.ok(c.z * g.px >= 64, 'клетка на ТВ 1080p — не меньше 64 px');
eq([c.x, c.y], [420, 350], 'участники рядом — в кадре: камера между ними; посторонняя фишка не учитывается');
tokens[2].x = 9000;
c = V.turnCamera(tokens, combat, g, 1920, 1080);
eq([c.x, c.y], [350, 350], 'участники далеко — камера на том, чей ход');
assert.equal(V.turnCamera(tokens, {map: 1, turn: null, order: []}, g, 1920, 1080), null, 'хода нет — камера не двигается');
assert.equal(V.turnCamera(tokens, Object.assign({}, combat, {turn: 'en:77'}), g, 1920, 1080), null, 'у ходящего нет видимой фишки (спрятан) — камера стоит');
assert.ok(V.turnCamera(tokens, combat, g, 3840, 2160).z * g.px >= 96, 'на 4K клетка не меньше 96 px');
console.log('vtt_state ok');
