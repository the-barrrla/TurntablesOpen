// Планшет участника в ритуале (static/ritual-player.js): что он показывает по ответам сервера. Экран, звук и сеть — подставные.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const source = fs.readFileSync(path.join(__dirname, '../static/ritual-player.js'), 'utf8');

const paint = new Proxy({}, {get: (target, key) => {
  if (key === 'createRadialGradient' || key === 'createLinearGradient') return () => ({addColorStop() {}});
  if (key === 'getImageData') return (x, y, w, h) => ({data: new Uint8ClampedArray(Math.max(1, w * h * 4))});
  return target[key] || (() => {});
}, set: () => true});

function element(extra = {}) {
  const classes = new Set(), handlers = {};
  return {
    hidden: false, dataset: {}, style: {}, textContent: '', children: [], width: 0, height: 0, handlers,
    classList: {add: (...c) => c.forEach(x => classes.add(x)), remove: (...c) => c.forEach(x => classes.delete(x)), contains: c => classes.has(c), toggle: (c, on) => on ? classes.add(c) : classes.delete(c)},
    addEventListener(type, fn) { handlers[type] = fn; },
    replaceChildren(...kids) { this.children = kids; },
    getBoundingClientRect: () => ({left: 10, top: 10, width: 120, height: 40}),
    getContext: () => paint, setAttribute() {}, setCustomValidity(text) { this.validity = text; }, reportValidity() { this.reported = this.validity; }, querySelector: () => element(),
    ...extra
  };
}

// Запускает скрипт на «странице» с такими данными; возвращает всё, что нужно для проверок.
function boot({stage = 'wait', phase = 'gather', quiet = '0', run = '7', user = '11', wakeLock = true, arrived = false} = {}) {
  const ids = {};
  for (const id of ['name', 'welcome', 'next', 'hold', 'ready', 'count', 'hint', 'my-name']) ids[id] = element();
  const form = (...names) => { const fields = names.map(() => element()); return element({elements: Object.assign([...fields], Object.fromEntries(names.map((n, i) => [n, fields[i]])))}); };
  ids.learn = form('name');
  ids.password = form('login', 'password', 'confirm');
  ids.next.hidden = ids.hold.hidden = ids.ready.hidden = ids.password.hidden = true;
  ids.name.textContent = 'Федя!';
  const body = element({firstChild: null, insertBefore() {}});
  Object.assign(body.dataset, {run, user, stage, phase, quiet});
  const sound = {contexts: 0, tones: 0};
  const world = {replaced: null, wake: 0, timers: [], docHandlers: {}, next: null, storage: arrived ? {['ritual-arrival-' + run + '-' + user]: '1'} : {}};
  class AudioContext {
    constructor() { sound.contexts++; this.currentTime = 0; this.destination = {}; }
    resume() { return Promise.resolve(); }
    createOscillator() { sound.tones++; return {frequency: {}, connect: () => ({connect() {}}), start() {}, stop() {}}; }
    createGain() { return {gain: {setValueAtTime() {}, exponentialRampToValueAtTime() {}}, connect: () => ({connect() {}})}; }
  }
  const sandbox = {
    document: {
      body, hidden: false, getElementById: id => ids[id], querySelector: () => element(),
      createElement: () => element(), addEventListener: (type, fn) => { world.docHandlers[type] = fn; }
    },
    matchMedia: () => ({matches: false}), innerWidth: 800, innerHeight: 1200, devicePixelRatio: 1,
    addEventListener() {}, requestAnimationFrame() {}, getComputedStyle: () => ({}), performance: {now: () => 1000},
    sessionStorage: {getItem: k => world.storage[k] || null, setItem: (k, v) => { world.storage[k] = v; }},
    navigator: wakeLock ? {wakeLock: {request: () => { world.wake++; return Promise.resolve({addEventListener() {}}); }}} : {},
    AudioContext, FormData: class {}, URL,
    location: {href: 'http://tablet/ritual', replace(url) { world.replaced = url; }, reload() {}},
    fetch: async () => world.next, setTimeout: fn => { world.timers.push(fn); }, clearTimeout() {}
  };
  sandbox.window = sandbox;
  world.next = {ok: false, redirected: false, url: 'http://tablet/ritual/state', json: async () => ({})};
  vm.runInNewContext(source, sandbox);
  const settle = () => new Promise(resolve => setImmediate(resolve));
  async function say(state, response = {}) {
    await settle();      // первый опрос, начатый при загрузке страницы, должен успеть поставить следующий
    world.next = {ok: true, redirected: false, url: 'http://tablet/ritual/state', json: async () => state, ...response};
    const run = world.timers.pop();
    world.timers.length = 0;
    await run();
    await settle();
  }
  return {ids, body, sound, world, say, settle};
}
const me = (extra = {}) => ({id: '11', name: 'Федя', joined: 5, ready: false, ...extra});
const other = (id, joined = 0) => ({id: String(id), name: '', joined, ready: false});
const gather = (extra = {}) => ({phase: 'gather', stage: 'wait', quiet: false, elapsed: 1e9, hints: [], players: [me(), other(12), other(13), other(14)], ...extra});

(async () => {
  // вход: приветственная нота, экран не гаснет, счётчик собравшихся без чужих имён
  let t = boot();
  await t.settle();
  assert.equal(t.sound.tones, 3, 'при входе звучит приветствие');
  assert.equal(t.world.wake, 1, 'экран планшета просят не гаснуть');
  await t.say(gather());
  assert.equal(t.ids.count.textContent, 'Собралось 1 из 4');
  await t.say(gather({players: [me(), other(12, 6), other(13, 7), other(14, 8)]}));
  assert.equal(t.ids.count.textContent, 'Все в сборе');
  assert.equal(t.ids.welcome.hidden, false, 'до финала — приветствие');

  // повторно открытая страница приветствие не повторяет; без поддержки «не гасить экран» ничего не ломается
  t = boot({arrived: true, wakeLock: false});
  await t.settle();
  assert.equal(t.sound.tones, 0, 'перезагрузка страницы не играет приветствие заново');
  await t.say(gather());
  assert.equal(t.ids.count.textContent, 'Собралось 1 из 4');

  // тихий режим: ни приветствия, ни финала; Мастер включает звук на ходу
  t = boot({quiet: '1'});
  await t.settle();
  assert.equal(t.sound.tones, 0, 'тихий планшет при входе молчит');
  await t.say(gather({quiet: true, phase: 'finale', elapsed: .2}));
  assert.equal(t.sound.tones, 0, 'и в финале молчит');
  assert.ok(t.body.classList.contains('ending'), 'но финал показывает');
  t = boot({arrived: true});
  await t.say(gather({phase: 'finale', elapsed: .2}));
  assert.equal(t.sound.tones, 4, 'со звуком финал начинается аккордом');
  t = boot({arrived: true});
  await t.say(gather({quiet: true}));
  await t.say(gather({quiet: true, phase: 'finale', elapsed: .2}));
  assert.equal(t.sound.tones, 0, 'звук, выключенный Мастером на ходу, выключен');

  // подсказки внизу экрана: появляются, обновляются с анимацией, после финала убираются
  t = boot({arrived: true});
  await t.say(gather({hints: ['Ищите под лестницей']}));
  assert.equal(t.ids.hint.hidden, false);
  assert.equal(t.ids.hint.children.map(p => p.textContent).join('|'), 'Ищите под лестницей');
  assert.ok(!t.ids.hint.classList.contains('fresh'), 'подсказка, что была при загрузке, не «выпрыгивает»');
  await t.say(gather({hints: ['Ищите под лестницей', 'Личная']}));
  assert.equal(t.ids.hint.children.length, 2);
  assert.ok(t.ids.hint.classList.contains('fresh'), 'новая подсказка появляется заметно');
  await t.say(gather({hints: []}));
  assert.equal(t.ids.hint.hidden, true, 'без подсказок полоса скрыта');
  await t.say(gather({hints: ['Ищите под лестницей'], phase: 'learn', elapsed: 60}));
  assert.equal(t.ids.hint.hidden, true, 'после финала подсказки не нужны');

  // после финала — окно имени; пока Мастер придержал переход — ожидание
  t = boot({arrived: true, phase: 'finale'});
  await t.say(gather({phase: 'finale', elapsed: 12, hold: 1}));
  assert.deepEqual([t.ids.welcome.hidden, t.ids.next.hidden, t.ids.learn.hidden, t.ids.hold.hidden], [true, false, true, false], 'финал прошёл, Мастер придержал: «Ожидаем Мастера…»');
  t = boot({arrived: true, phase: 'learn'});
  await t.say(gather({phase: 'learn', elapsed: 60}));
  assert.deepEqual([t.ids.welcome.hidden, t.ids.next.hidden, t.ids.learn.hidden, t.ids.hold.hidden], [true, false, false, true], 'обучение открыто: окно «Как к вам обращаться?»');
  assert.equal(t.world.replaced, null, 'обучение само не начинается — игрок подтверждает имя');
  assert.equal(typeof t.ids.learn.handlers.submit, 'function', 'имя отправляется без перезагрузки');

  // имя, которое поправил Мастер, видно сразу — и в приветствии, и на странице пароля
  t = boot({arrived: true});
  await t.say(gather({players: [me({name: 'Александр'}), other(12), other(13), other(14)]}));
  assert.equal(t.ids.name.textContent, 'Александр!');
  assert.equal(t.ids['my-name'].textContent, 'Александр');

  // выбор пароля, готовность и «отпущен Мастером»
  for (const [stage, password, ready] of [['password', false, true], ['ready', true, false], ['away', true, false]]) {
    t = boot({arrived: true, phase: 'learn', stage});
    await t.say(gather({phase: 'learn', stage, elapsed: 60}));
    assert.deepEqual([t.ids.password.hidden, t.ids.ready.hidden, t.ids.welcome.hidden, t.ids.next.hidden], [password, ready, true, true], 'этап места: ' + stage);
  }

  // последний шаг: отказ сервера виден у того поля, о котором речь, и снимается, как только что-то исправили; удача — дальше
  t = boot({arrived: true, phase: 'learn', stage: 'password'});
  const send = async response => { t.world.next = response; await t.ids.password.handlers.submit({preventDefault() {}}); await t.settle(); };
  await t.settle();
  await send({ok: false, status: 400, json: async () => ({field: 'login', error: 'Такой логин уже занят.'})});
  const {login, password: pass} = t.ids.password.elements;
  assert.deepEqual([login.reported, pass.reported, t.world.replaced], ['Такой логин уже занят.', undefined, null], 'отказ — у поля логина');
  t.ids.password.handlers.input();
  assert.equal(login.validity, '', 'исправили — отказ снят');
  await send({ok: true, status: 200, url: 'http://tablet/ritual'});
  assert.equal(t.world.replaced, 'http://tablet/ritual', 'логин и пароль приняты');

  // сбор окончен — на сайт; вход устарел (сбор вернули к началу) — на страницу входа; сбой сети — ждём дальше
  t = boot({arrived: true});
  await t.say({phase: 'done'});
  assert.equal(t.world.replaced, '/', 'после сбора планшет открывает сайт');
  t = boot({arrived: true});
  await t.say({}, {redirected: true, url: 'http://tablet/login'});
  assert.equal(t.world.replaced, '/login', 'устаревший вход уводит на страницу входа');
  t = boot({arrived: true});
  await t.say({}, {ok: false});
  assert.equal(t.world.replaced, null);
  assert.equal(t.world.timers.length, 1, 'после ошибки опрос продолжается');
  console.log('ALL OK');
})().catch(error => { console.error(error); process.exit(1); });
