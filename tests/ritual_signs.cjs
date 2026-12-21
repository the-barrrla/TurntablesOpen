/* Свои знаки кампании: линии редактора (static/ritual-sign-editor.js), файлы SVG (static/ritual-sign-svg.js) и места
   звёзд на начерченном знаке (static/ritual-signs.js). Запускается из tests/test_ritual_signs.py. */
'use strict';
const assert = require('node:assert/strict'), fs = require('node:fs'), path = require('node:path'), vm = require('node:vm');

const sandbox = {window: {}, console, localStorage: {getItem: () => null, setItem() {}}};
vm.createContext(sandbox);
for (const file of ['ritual-signs.js', 'ritual-sign-editor.js', 'ritual-sign-svg.js']) vm.runInContext(fs.readFileSync(path.join(__dirname, '../static', file), 'utf8'), sandbox, {filename: file});
const Signs = sandbox.window.RitualSigns, {kit, spare} = sandbox.window.RitualSignEditor;
const near = (a, b, d = .6) => Math.hypot(a.x - b.x, a.y - b.y) <= d;
const pt = (x, y) => ({x, y});
const corner = p => ({...p, i: null, o: null});
const line = (a, b, s = '') => kit.fresh([corner(a), corner(b)], {s});

// --- Любой знак библиотеки можно взять за основу: линии читаются и сохраняются без потерь. ---
for (const {id} of Signs.list) {
  const lines = Signs.lines(id), items = kit.read(lines, 0), back = kit.strokesOf(items);
  assert.ok(items.length && back.length <= kit.MAX, `${id}: линии прочитаны`);
  assert.ok(back.every(d => /^M[MLCQZ\d .\-]{2,3000}$/.test(d)), `${id}: сервер примет такие линии`);
  assert.deepEqual([...kit.strokesOf(kit.read(back, 0))], [...back], `${id}: повторная правка ничего не меняет`);
  assert.equal(Signs.add({id: 'u1', name: 'копия', strokes: back}), true);
  const a = Signs.layout(id, 4), b = Signs.layout('u1', 4);
  assert.equal(b.pts.length, 4, `${id}: на копии хватает мест для звёзд`);
  assert.ok(a.trace.length && b.trace.length);
  Signs.remove('u1');
}

// --- Симметрия: повторы вокруг осей, лишних двойников нет. ---
const count = (...items) => kit.strokesOf(items).length;
assert.equal(count(line(pt(20, 0), pt(90, 50))), 1);
assert.equal(count(line(pt(20, 0), pt(90, 50), 'x')), 2);
assert.equal(count(line(pt(0, -90), pt(0, 90), 'x')), 1, 'линия на самой оси не раздваивается');
assert.equal(count(line(pt(-90, 30), pt(90, 30), 'x')), 1, 'линия поперёк оси совпадает со своим отражением');
assert.equal(count(line(pt(20, 10), pt(90, 50), 'xy')), 4);
assert.equal(count(line(pt(0, 0), pt(0, -90), 'r5')), 5);
assert.equal(count(line(pt(0, 0), pt(0, -90), 'd6')), 6, 'луч на оси при отражении по кругу не раздваивается');
assert.equal(count(line(pt(0, -60), pt(40, -110), 'd6')), 12);
const options = {sides: 6, tips: 5, through: false, turns: 2};
for (const shape of kit.shapes.ring(pt(0, 0), 80, 0, options)) assert.equal(count({...shape, s: 'd6'}), 1, 'круг в центре остаётся один');
assert.equal(count({...kit.shapes.star(pt(0, 0), 80, -Math.PI / 2, options)[0], s: 'x'}), 1, 'звезда на оси остаётся одна');

// --- Фигуры: каждая даёт линии, которые понимают и сервер, и сцена. ---
for (const name in kit.shapes) {
  const made = name === 'rect' ? kit.shapes.rect(pt(0, 0), 90, 60) : kit.shapes[name](pt(0, 0), 120, -Math.PI / 2, options);
  assert.equal(Signs.add({id: 'u1', name, strokes: kit.strokesOf(made)}), true, name);
  for (let n = 3; n <= 8; n++) assert.equal(Signs.layout('u1', n).pts.length, n, `${name}/${n}`);
  Signs.remove('u1');
}
assert.equal(kit.shapes.gon(pt(0, 0), 100, 0, {...options, sides: 7})[0].n.length, 7);
assert.ok(kit.shapes.star(pt(0, 0), 100, 0, {...options, tips: 6, through: true}).length === 2, 'шестиконечная звезда линиями насквозь — два треугольника');

// --- Дуга проходит через вершину, за которую её тянут, с обеих сторон. ---
for (const h of [40, -40, 130, -130]) {
  const nodes = kit.bow(pt(-100, 0), pt(100, 0), h);
  assert.ok(near(nodes[0], pt(-100, 0)) && near(nodes.at(-1), pt(100, 0)));
  const centre = pt(0, (h * h - 100 * 100) / (2 * h)), radius = Math.abs(h - centre.y);
  assert.ok(nodes.every(p => Math.abs(Math.hypot(p.x - centre.x, p.y - centre.y) - radius) < .5), 'узлы лежат на одной окружности');
  if (nodes.length % 2) assert.ok(near(nodes[(nodes.length - 1) / 2], pt(0, h)), `вершина дуги — там, где ромбик (${h})`);
}

// --- От руки: дрожащая линия становится отрезком. ---
const shaky = Array.from({length: 40}, (_, i) => pt(i * 5, Math.sin(i) * 2));
assert.equal(kit.simplify(shaky, 5).length, 2);

// --- Места звёзд на начерченном знаке: углы и концы линий, а не случайные точки посередине. ---
const stars = (strokes, n) => { Signs.add({id: 'u1', name: 'проба', strokes}); const made = Signs.layout('u1', n); Signs.remove('u1'); return made; };
const square = stars(['M-200 -200 L200 -200 L200 200 L-200 200 Z'], 4).pts;
assert.equal(new Set(square.map(p => `${Math.sign(p.sx)} ${Math.sign(p.sy + 2)}`)).size, 4, 'у квадрата звёзды в четырёх углах');
assert.ok(square.every(p => Math.abs(Math.abs(p.sx) - Math.abs(square[0].sx)) < 2));

// --- Множество пересечений: небо остаётся созвездием, а не сеткой, где каждая звезда соединена с каждой. ---
const flake = kit.strokesOf([line(pt(0, 0), pt(0, -200), 'd6'), line(pt(0, -120), pt(50, -170), 'd6'), ...kit.shapes.ring(pt(0, 0), 80, 0, options)]);
assert.equal(flake.length, 19);
for (let n = 3; n <= 8; n++) {
  const made = stars(flake, n), joined = made.edges.filter(e => !e.extra), seen = new Set([0]);
  assert.ok(made.edges.length <= n + 2, `снежинка/${n}: линий неба ${made.edges.length}`);
  for (let grown = true; grown;) { grown = false; for (const e of joined) if (seen.has(e.a) !== seen.has(e.b)) { seen.add(e.a); seen.add(e.b); grown = true; } }
  assert.equal(seen.size, n, `снежинка/${n}: звёзды связаны`);
}
const before = Date.now();
stars(Array.from({length: 12}, (_, i) => i * 40 - 220).flatMap(k => [`M${k} -220 L${k} 220`, `M-220 ${k} L220 ${k}`]), 8);
assert.ok(Date.now() - before < 4000, 'решётка из 24 линий считается быстро');

// --- Название по умолчанию не повторяется. ---
assert.equal(spare(), 'Свой знак');
Signs.add({id: 'u1', name: 'Свой знак', strokes: ['M0 0 L90 90']});
assert.equal(spare(), 'Свой знак 2');
Signs.remove('u1');
assert.equal(spare('Дракон'), 'Дракон');
assert.equal(spare('Меч'), 'Меч 2', 'файл с именем готового знака не путается с ним');

// --- Несколько файлов за один миг: у каждого знака свой номер. ---
(async () => {
  let kept = '[]';
  sandbox.localStorage.getItem = () => kept; sandbox.localStorage.setItem = (_, text) => { kept = text; };
  const shelf = sandbox.window.RitualSignEditor.local('знаки'), made = [];
  for (const name of ['а', 'б', 'в']) made.push((await shelf.save({name, strokes: ['M0 0 L9 9']})).id);
  assert.equal(new Set(made).size, 3);
  assert.equal(shelf.list().length, 3);
})().catch(error => { console.error(error); process.exitCode = 1; });

// --- Зодиак: все двенадцать в начале списка, на 4–8 участников хватает мест, линии делятся на стыках. ---
assert.deepEqual([...Signs.list].slice(0, 12).map(s => s.name), ['Овен', 'Телец', 'Близнецы', 'Рак', 'Лев', 'Дева', 'Весы', 'Скорпион', 'Стрелец', 'Козерог', 'Водолей', 'Рыбы']);
assert.equal(Signs.DEFAULT, 'fork', 'имя первого знака в базе прежнее: сохранённые сборы его не теряют');
for (const {id} of [...Signs.list].slice(0, 12)) for (let n = 3; n <= 8; n++) {
  const at = Signs.layout(id, n).pts.map(p => `${Math.round(p.sx)} ${Math.round(p.sy)}`);
  assert.equal(new Set(at).size, n, `${id}/${n}: звёзды стоят в разных местах`);
}

// --- Файлы SVG. Разбор XML в браузере делает он сам, здесь — столько, сколько нужно для проверки. ---
function tree(text) {
  const root = {children: [], textContent: ''}, stack = [root];
  for (const m of text.matchAll(/<(\/?)([\w:-]+)((?:\s+[\w:-]+="[^"]*")*)\s*(\/?)>|([^<]+)/g)) {
    const top = stack[stack.length - 1];
    if (!m[2]) { top.textContent += m[5]; continue; }
    if (m[1]) { stack.pop(); continue; }
    const set = Object.fromEntries([...m[3].matchAll(/([\w:-]+)="([^"]*)"/g)].map(a => [a[1], a[2]]));
    const el = {localName: m[2], children: [], textContent: '', getAttribute: name => set[name] ?? null};
    top.children.push(el);
    if (!m[4]) stack.push(el);
  }
  return root.children[0];
}
const Svg = sandbox.window.RitualSignSvg.kit;
const svg = (inside, more = 'viewBox="0 0 100 100"') => Svg.convert(tree(`<svg ${more}>${inside}</svg>`));
const size = made => made.strokes.length, box = d => kit.bounds(kit.read([d], 0)), thin = 'fill="none" stroke="#000"';
const sides = made => made.strokes.map(d => { const b = box(d); return [b.w, b.h].map(Math.round); });

// Путь: слитная запись, относительные команды, отражённые рычаги, флаги дуги без пробелов.
const ends = d => Svg.parse(d).map(l => [l.n.at(-1).x, l.n.at(-1).y].map(v => Math.round(v * 100) / 100));
assert.deepEqual([...ends('M10-20l5 5-3-3h4v.5.5')[0]], [16, -17]);
assert.deepEqual([...ends('m1 1 2 2 3 3z m10 10 1 1')].map(x => [...x]), [[6, 6], [12, 12]], 'после z путь продолжается от начала фигуры');
assert.deepEqual([...ends('M0 0a5 5 0 01 10 0a5 5 0 0110 0')[0]], [20, 0]);
const mirrored = Svg.parse('M0 0C0 10 10 10 10 0S20-10 20 0')[0].n[1].o;
assert.deepEqual([mirrored.x, mirrored.y], [10, -10]);
const half = kit.bounds([kit.fresh(Svg.parse('M-10 0A10 10 0 0 1 10 0')[0].n)]);
assert.ok(Math.abs(half.y0 + 10) < .05 && Math.abs(half.y1) < .05, 'полукруг выгнут в нужную сторону');
assert.equal(Svg.parse('M0 0L10 10L20').length, 1, 'оборванный путь читается до места обрыва');

// Что видно на листе, то и знак: невидимое, подложка и кладовая <defs> пропускаются.
assert.equal(size(svg(`<rect width="100" height="100" fill="#fff"/><path ${thin} d="M10 10L90 90"/>`)), 1, 'подложка');
assert.equal(size(svg(`<path d="M0 0h100v100H0z" stroke="none" fill="none"/><path ${thin} d="M10 10L90 90"/>`)), 1, 'прозрачный квадрат');
assert.equal(size(svg(`<defs><path ${thin} d="M0 0L50 5"/></defs><g display="none"><circle r="9"/></g><path ${thin} d="M10 10L90 90"/>`)), 1);
assert.equal(size(svg('<style>.a{fill:none} .b, .c{stroke:#111;fill:none}</style><circle class="a" r="40"/><circle class="b" cx="50" cy="50" r="40"/>')), 1, 'стили по классу');
assert.equal(size(svg(`<g fill="none"><path d="M0 0L9 9"/><path style="stroke:red" d="M10 10L90 90"/></g>`)), 1, 'заливка наследуется от слоя');
assert.deepEqual(sides(svg(`<rect x="10" y="30" width="80" height="40" ${thin}/>`))[0], [450, 225], 'рисунок вписан в поле');
// Преобразования слоёв и повторы через use.
assert.deepEqual(sides(svg(`<g transform="translate(5 5) rotate(90)"><g transform="scale(2 1)"><rect width="10" height="10" ${thin}/></g></g>`))[0], [225, 450]);
assert.equal(size(svg(`<defs><path id="p" ${thin} d="M50 50L50 5"/></defs><use href="#p"/><use xlink:href="#p" transform="rotate(90 50 50)"/><use href="#p" transform="rotate(180 50 50)"/><use href="#нет"/>`)), 3, 'три луча из одной точки — три линии');
assert.ok(size(svg(`<g id="loop"><use href="#loop"/><path ${thin} d="M10 10L90 90"/></g>`)) >= 1, 'ссылка на саму себя не зацикливает');
// Отдельные отрезки сшиваются, двойники уходят, точка становится кружком.
assert.deepEqual([...svg([[10, 10, 90, 10], [90, 90, 90, 10], [90, 90, 10, 90], [10, 90, 10, 10]].map(([a, b, c, d]) => `<line x1="${a}" y1="${b}" x2="${c}" y2="${d}" ${thin}/>`).join('')).strokes].map(d => d.endsWith('Z')), [true]);
assert.equal(size(svg(`<circle cx="50" cy="50" r="40"/><circle cx="50" cy="50" r="40" ${thin}/>`)), 1);
assert.deepEqual(sides(svg(`<path ${thin} d="M0 0L24 24"/><path ${thin} stroke-width="4" d="M12 4h.01"/>`, 'viewBox="0 0 24 24"'))[0].map(v => v > 20 && v < 100), [true, true]);
// Сложный рисунок: сервер примет и его.
const hairy = svg(Array.from({length: 70}, (_, i) => `<path ${thin} d="M${i} ${i}L${i + 3 + i / 4} ${99 - i}"/>`).join('') + `<path ${thin} d="M${Array.from({length: 900}, (_, i) => `${50 + 45 * Math.cos(i / 143.2)} ${50 + (40 + 4 * Math.sin(i / 5)) * Math.sin(i / 143.2)}`).join(' ')}"/>`);
assert.equal(size(hairy), kit.MAX);
assert.match(hairy.note, /из 71 линий взяты 48/);
assert.ok(hairy.strokes.every(d => /^M[MLCQZ\d .\-]{2,3000}$/.test(d)), 'длина и запись линий — как ждёт сервер');
assert.equal(Signs.add({id: 'u1', name: 'сложный', strokes: hairy.strokes}), true);
assert.equal(Signs.layout('u1', 8).pts.length, 8);
Signs.remove('u1');
// Чего взять нельзя, объясняется словами.
assert.throws(() => svg('<image href="x.png" width="9" height="9"/>'), /обычная картинка/);
assert.throws(() => svg('<text x="1" y="2">Герб</text>'), /надпись/);
assert.throws(() => svg(''), /ни одной видимой линии/);
assert.throws(() => Svg.convert(tree('<html></html>')), /не файл SVG/);
console.log('ritual_signs.cjs: OK');
