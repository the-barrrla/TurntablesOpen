// Случайные последовательности для сцен гибели, воскрешения и стабилизации (static/fx.js, FX.scan):
// героя видно несколькими карточками, они догоняют правду вразнобой, строка боя появляется посреди игры, страница перезагружается.
// Что видит человек: гибель и воскрешение чередуются без повторов; переход «жив → погиб» (и обратно), замеченный карточкой
// после показанного противоположного, не теряется; у погибшего нет «стабилизации», «успеха» и «встаёт с 1 хитом».
// Запуск: node fx_life_fuzz.cjs [прогонов] [шагов]
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const SRC = fs.readFileSync(path.join(__dirname, '../static', 'fx.js'), 'utf8');
const el = () => new Proxy(function () {}, {get: (t, k) => k === 'classList' ? {add() {}, remove() {}, contains: () => false} : k === 'style' ? {} : k === 'dataset' ? {} : () => el(), apply: () => el()});
const store = () => { const m = {}; return {getItem: (k) => (k in m ? m[k] : null), setItem: (k, v) => { m[k] = String(v); }, removeItem: (k) => { delete m[k]; }}; };
const RUNS = +process.argv[2] || 400, STEPS = +process.argv[3] || 60;

let seed = 1;
const rnd = () => { seed = (seed * 1103515245 + 12345) % 2147483648; return seed / 2147483648; };
const pick = (a) => a[Math.floor(rnd() * a.length)];

function page(storage, cards, log) {          // одна «вкладка»: свой FX, общие хранилища
  const sb = {
    URL, Audio: function () { return {preload: '', cloneNode() { return this; }}; },
    document: {currentScript: {src: 'http://localhost/static/fx.js'}, documentElement: el(), body: el(), createElement: () => el(), addEventListener() {},
               querySelector: () => null, querySelectorAll: (sel) => (sel === '[data-fx-key]' || sel === '[data-fx-mine]' ? cards() : [])},
    matchMedia: () => ({matches: false}), sessionStorage: storage.session, localStorage: storage.local,
    location: {pathname: '/'}, setTimeout: () => 0, clearTimeout() {}, console, Math, Date, JSON, Object, Array, String, Number, isNaN, innerHeight: 900
  };
  sb.window = sb;
  vm.runInNewContext(SRC, sb, {filename: 'fx.js'});
  const FX = sb.FX;
  FX.scene = (k) => log.scenes.push(k);
  FX.cards = (e, c) => c.forEach((x) => log.cards.push(x[0]));
  FX.edge = FX.float = FX.odometer = FX.hpGhost = () => {};
  return FX;
}
const card = (key, fx) => ({dataset: {fxKey: key, fxName: 'Торин', fx}, offsetWidth: 10, offsetHeight: 10, getClientRects: () => [1],
  closest: () => null, matches: () => false, hasAttribute: (a) => a === 'data-fx-mine', querySelector: () => null, getBoundingClientRect: () => ({top: 100, bottom: 200})});
const S = (t) => `${t.hp};20;0;${t.hp === 0 && t.status !== 'dead' && t.f < 3 ? 'unconscious' : ''};;0;0;${t.f};${t.s};${t.status};4;0;${t.roll || ''};`;
const lifeOf = (t) => (t.status === 'dead' || t.f >= 3 ? 'dead' : t.hp === 0 && t.s >= 3 ? 'stable' : 'alive');

let rolls = 0, checks = 0, deaths = 0, rises = 0;
for (let run = 0; run < RUNS; run++) {
  seed = run + 1;
  const storage = {session: store(), local: store()};
  let truth = {hp: 12, f: 0, s: 0, status: 'alive'};
  const history = [Object.assign({}, truth)];
  const shown = {'pc-1': S(truth), 'pc-1b': S(truth)};          // плитка и трекер в окне — один ключ, обновляются вместе (синхронизация)
  let keys = ['pc-1', 'tv-pc-1'], view = {'pc-1': S(truth), 'tv-pc-1': S(truth)};
  const log = {scenes: [], cards: []};
  let FX = page(storage, () => keys.map((k) => card(k, view[k])), log);
  FX.scan();
  let lastSeen = null;          // что последним показано сценой гибели/воскрешения
  for (let i = 0; i < STEPS; i++) {
    // --- правда меняется
    const op = pick(['dmg', 'dmg', 'down', 'fail', 'fail', 'ok', 'roll', 'heal', 'undo', 'undo', 'none', 'kill', 'manual-dead', 'manual-alive']);
    const t = Object.assign({}, truth);
    const dead = t.status === 'dead' || t.f >= 3;
    if (op === 'dmg') { t.hp = Math.max(0, t.hp - pick([1, 4, 30])); if (t.hp === 0 && !dead && truth.hp > 0) t.f = t.s = 0; else if (truth.hp === 0 && !dead) t.f = Math.min(3, t.f + 1); }
    else if (op === 'down' && t.hp > 0) { t.hp = 0; t.f = t.s = 0; }
    else if (op === 'fail' && t.hp === 0 && !dead) t.f = Math.min(3, t.f + pick([1, 1, 2]));
    else if (op === 'ok' && t.hp === 0 && !dead) t.s = Math.min(3, t.s + 1);
    else if (op === 'roll' && t.hp === 0 && !dead) { const d = Math.ceil(rnd() * 20); t.roll = `${++rolls}.death.${d}.${d >= 10 ? 1 : 0}`; if (d === 20) { t.hp = 1; t.f = t.s = 0; } else if (d === 1) t.f = Math.min(3, t.f + 2); else if (d >= 10) t.s = Math.min(3, t.s + 1); else t.f = Math.min(3, t.f + 1); }
    else if (op === 'heal') { if (!dead || rnd() < .5) { t.hp = Math.min(20, t.hp + pick([1, 5])); t.f = t.s = 0; } }
    else if (op === 'kill') { t.hp = 0; t.f = 3; t.s = 0; t.status = 'dead'; }
    else if (op === 'manual-dead') t.status = 'dead';
    else if (op === 'manual-alive') t.status = 'alive';
    else if (op === 'undo' && history.length > 1) { history.pop(); Object.assign(t, history[history.length - 1]); }
    if (t.status === 'alive' && t.f >= 3 && truth.f < 3) t.status = 'dead';     // третий провал — «Погиб» (app.save_char_state)
    if (op !== 'undo') history.push(Object.assign({}, t));
    truth = t;
    // --- что-то на странице догоняет правду
    const ev = pick(['tile', 'tile', 'all', 'all', 'tv', 'none', 'combat', 'reload']);
    if (ev === 'combat' && !keys.includes('cb-5')) { keys.splice(1, 0, 'cb-5'); view['cb-5'] = S(truth); }      // бой начался: новая карточка
    else if (ev === 'reload') { FX = page(storage, () => keys.map((k) => card(k, view[k])), log); keys.forEach((k) => { view[k] = S(truth); }); }
    else if (ev === 'tile') view['pc-1'] = S(truth);
    else if (ev === 'tv') view['tv-pc-1'] = S(truth);
    else if (ev === 'all') keys.forEach((k) => { view[k] = S(truth); });
    const before = log.scenes.length, cardsBefore = log.cards.length;
    const lives = keys.map((k) => [k, view[k]]);
    FX.scan();
    const now = log.scenes.slice(before).filter((k) => k !== 'stable');
    // --- что увидел человек
    checks++;
    now.forEach((k) => {
      assert.notEqual(k, lastSeen, `прогон ${run}, шаг ${i}: «${k}» два раза подряд (${log.scenes.join(' ')})`);
      lastSeen = k;
      if (k === 'death') deaths++; else rises++;
    });
    assert.ok(log.scenes.slice(before).filter((k) => k === 'stable').length <= 1, 'стабилизация дважды за раз');
    const deadNow = lifeOf(truth) === 'dead';
    const newCards = log.cards.slice(cardsBefore);
    if (deadNow) ['stable', 'death-ok', 'death-crit'].forEach((c) => assert.ok(!newCards.includes(c) || !lives.every(([, v]) => v === S(truth)), `прогон ${run}, шаг ${i}: у погибшего «${c}»`));
  }
  // в конце все карточки догоняют правду: последняя показанная сцена соответствует ей, если менялось хоть что-то из «жизни»
  keys.forEach((k) => { view[k] = S(truth); });
  const before = log.scenes.length;
  FX.scan();
  log.scenes.slice(before).filter((k) => k !== 'stable').forEach((k) => { assert.notEqual(k, lastSeen, `прогон ${run}: в конце «${k}» повторно`); lastSeen = k; });
  if (lastSeen) assert.equal(lastSeen === 'death', lifeOf(truth) === 'dead', `прогон ${run}: последняя сцена «${lastSeen}», а герой ${lifeOf(truth)} (${log.scenes.join(' ')})`);
}
console.log(`OK fx_life_fuzz: прогонов ${RUNS}, проверок ${checks}, сцен гибели ${deaths}, воскрешений ${rises}`);
