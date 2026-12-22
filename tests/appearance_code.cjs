/* Код оформления: static/appearance-code.js без браузера. Списки стилей и шрифтов приходят со страницы (test_appearance_code.py).
   Печатает JSON: коды и виды, которые Python сохраняет на втором аккаунте. */
const assert = require('assert');
const path = require('path');
const C = require(path.join(__dirname, '..', 'static', 'appearance-code.js'));
const L = JSON.parse(require('fs').readFileSync(0, 'utf8'));
const copy = (x) => JSON.parse(JSON.stringify(x));
const now = {style: 'sukno', theme: 'tavern', font: 'alegreya', scale: 'm', roles: {}, colors: null};
const seal = (body) => body + '-' + C.checksum(body);
const read = (code, lists, cur) => { const d = C.decode(code); assert(!d.error, d.error); return C.resolve(d.code, lists || L, cur || now); };
const colors = {bg: '#101820', panel: '#1b2530', text: '#f0e6d2', accent: '#d08020', accent2: '#e0a050'};
const roles = {head: 'spectral', body: 'ptserif', ui: 'rubik', num: 'jetbrainsmono'};

// каждая тема, набор и размер каждого стиля — туда и обратно, ничего не пропущено
let n = 0;
for (const s of L.styles) for (const t of s.themes) for (const f of s.fonts) for (const z of L.scales)
  for (const extra of [{roles: {}, colors: null}, {roles: {head: 'spectral'}, colors}, {roles, colors: null}]) {
    const v = Object.assign({style: s.id, theme: t.id, font: f.id, scale: z.id}, copy(extra));
    const code = C.encode(v), r = read(code);
    assert.deepStrictEqual(r.view, v); assert.deepStrictEqual(r.skipped, []);
    assert(/^TT1-[0-9A-Za-z-]+$/.test(code) && code.length < 140, code); n++;
  }
// код внутри сообщения, разбитый на строки, с «умными» тире
const mine = {style: 'noir', theme: 'sepia', font: 'forum', scale: 'l', roles: {num: 'rubik'}, colors};
const code = C.encode(mine);
// старый код должен читаться всегда: эта строка — образец формата TT1, менять её нельзя
const OLD = 'TT1-sukno-crypt-lora-xl-Hspectral-Nrubik-C1018201b2530f0e6d2d08020e0a050-o9fc';
assert.deepStrictEqual(read(OLD).view, {style: 'sukno', theme: 'crypt', font: 'lora', scale: 'xl', roles: {head: 'spectral', num: 'rubik'}, colors});
for (const msg of ['Лови: ' + code + ' — вставь у себя', '«' + code + '».', code.slice(0, 20) + '\n' + code.slice(20), code.replace(/-/g, '\u2013'), code + '-'])
  assert.deepStrictEqual(read(msg).view, mine, msg);
// обрезанный с любого места и с любой заменённой буквой — ошибка, а не чужой вид
for (let i = 0; i < code.length; i++) assert(C.decode(code.slice(0, i)).error, 'обрезан до ' + i);
for (let i = 4; i < code.length; i++) assert(C.decode(code.slice(0, i) + (code[i] === 'x' ? 'y' : 'x') + code.slice(i + 1)).error, 'испорчен знак ' + i);
for (const bad of ['', '  ', 'привет', 'https://example.org', 'TT1', 'TT1-', 'TT0-a-b-c-d-0000', '<img src=x onerror=alert(1)>', null, 'x'.repeat(1e6)]) assert(C.decode(bad).error);
assert(/более новой версии/.test(C.decode('TT2-abc-def').error));
// сумма верная, а внутри незнакомое: остальное применяется, пропущенное названо; служебные имена объектов — просто незнакомые слова
const less = copy(L); less.styles = less.styles.filter((s) => s.id !== 'noir');
let r = read(code, less, now);
assert(r.view.style === 'sukno' && r.view.theme === 'tavern' && r.view.font === 'alegreya' && r.view.scale === 'l' && r.view.roles.num === 'rubik' && r.view.colors.bg === '#101820');
assert(r.skipped.length === 1 && /стиля «noir»/.test(r.skipped[0]));
r = read(seal('TT1-noir-constructor-toString-huge-Hnofont-Hconstructor-Zfuture-Cjavascript'));
assert.deepStrictEqual(r.view, {style: 'noir', theme: L.styles.find((s) => s.id === 'noir').themes[0].id, font: 'prata', scale: 'm', roles: {}, colors: null});
assert.strictEqual(r.skipped.length, 6);
r = read(seal('TT1-constructor-tavern-lora-m'));
assert.deepStrictEqual(r.view, now); assert.strictEqual(r.skipped.length, 1);
// своя тема, где текст сливается с фоном, не применяется
r = read(C.encode(Object.assign({}, mine, {colors: Object.assign({}, colors, {text: '#111920'})})));
assert(r.view.colors === null && r.view.theme === 'sepia' && /не видно/.test(r.skipped[0]));

const samples = [mine, {style: 'skazka', theme: 'comet', font: 'lora', scale: 's', roles, colors: null},
  {style: 'clean', theme: 'light', font: 'inter', scale: 'xxl', roles: {}, colors: null}, {style: 'arcade', theme: 'bit8', font: 'tiny5', scale: 'm', roles: {body: 'syssans'}, colors}];
console.log(JSON.stringify({n, samples: samples.map((v) => ({code: C.encode(v), view: read(C.encode(v)).view}))}));
