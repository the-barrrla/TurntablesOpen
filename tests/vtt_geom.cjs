// Геометрия поля в браузере (static/vtt-geom.js) совпадает с серверной: эталоны tests/fixtures/vtt_geom.json посчитаны Python
// (tools/vtt_geom_fixtures.py). Плюс умный путь (astar) — он есть только в браузере. Запускается из tests/test_vtt_geom.py.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const sandbox = {};
sandbox.globalThis = sandbox;
vm.createContext(sandbox);
vm.runInContext(fs.readFileSync(path.join(__dirname, '..', 'static', 'vtt-geom.js'), 'utf8'), sandbox);
const G = sandbox.VTTGeom;
const data = JSON.parse(fs.readFileSync(path.join(__dirname, 'fixtures', 'vtt_geom.json'), 'utf8'));
const FN = {cell_of: 'cellOf', cell_center: 'cellCenter', cells_dist: 'cellsDist', line_cells: 'lineCells', snap: 'snap', space_cells: 'spaceCells',
  gap: 'gap', rise: 'rise', path_cells: 'pathCells', path_cost: 'pathCost', feet: 'feet', in_shape: 'inShape', fog_closed: 'fogClosed', shape_center: 'shapeCenter',
  seg_hit: 'segHit', seg_dist: 'segDist', space_offs: 'spaceOffs', step_wall: 'stepWall', path_wall: 'pathWall', aoe_cells: 'aoeCells'};
const plain = v => JSON.parse(JSON.stringify(v));
function close(a, b, where) {
  if (typeof a === 'number' && typeof b === 'number') { assert.ok(Math.abs(a - b) < 1e-6, `${where}: ${a} ≠ ${b}`); return; }
  if (Array.isArray(b)) { assert.ok(Array.isArray(a) && a.length === b.length, `${where}: длина ${a && a.length} ≠ ${b.length}`); b.forEach((v, i) => close(a[i], v, where + '[' + i + ']')); return; }
  if (b && typeof b === 'object') { Object.keys(b).forEach(k => close(a[k], b[k], where + '.' + k)); return; }
  assert.equal(a, b, where);
}
let n = 0;
for (const c of data.cases) {
  const g = data.grids[c.grid];
  const args = c.fn === 'path_cost' ? [c.args[0], c.kw] : c.args;
  const res = c.grid ? G[FN[c.fn]](g, ...args) : G[FN[c.fn]](...args);          // у функций тумана сетки нет
  close(plain(res), c.out, `${c.fn}(${c.grid}, ${JSON.stringify(c.args).slice(0, 80)})`);
  n++;
}
assert.ok(n > 800, 'эталонов достаточно: ' + n);

// ---------- умный путь ----------
const g = data.grids.sq;
const eq = (a, b, m) => assert.deepEqual(plain(a), b, m);
const free = (a, b) => 5;
eq(G.astar(g, [0, 0], [3, 0], free), [[0, 0], [1, 0], [2, 0], [3, 0]], 'по прямой — прямо');
eq(G.astar(g, [0, 0], [2, 2], free).length, 3, 'по диагонали — три клетки (5/5/5)');
const wall = {'1,0': 1, '1,1': 1, '1,-1': 1};
const blocked = (a, b) => wall[b[0] + ',' + b[1]] ? null : 5;
const around = G.astar(g, [0, 0], [2, 0], blocked);
assert.ok(around && around.length === 5 && !around.some(c => wall[c[0] + ',' + c[1]]), 'преграду обходит');
const mud = {'1,0': 1};
const slow = (a, b) => mud[b[0] + ',' + b[1]] ? 10 : 5;
assert.ok(!plain(G.astar(g, [0, 0], [2, 0], slow)).some(c => c[0] === 1 && c[1] === 0), 'труднопроходимую клетку обходит, если это не дольше');
assert.equal(G.astar(g, [0, 0], [5, 5], () => null), null, 'пути нет — null');
assert.equal(G.astar(g, [0, 0], [400, 400], free, 200), null, 'слишком далеко — отказ по пределу узлов');
eq(G.astar(data.grids.hexp, [0, 0], [3, -1], free).length, 4, 'гексы: путь длиной в расстояние');
console.log('vtt_geom ok ' + n);
