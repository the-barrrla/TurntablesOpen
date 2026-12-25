// Касание в ритуале сбора (static/ritual-touch.js и предметы заставок static/ritual-touch-<заставка>.js): каждый предмет
// на подставной странице — рисуется до касания и после, кнопка встаёт на предмет, касание по предмету срабатывает,
// подпись меняется, звук играет, после касания открывается экран ожидания. Экран, звук и сеть — подставные.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const read = name => fs.readFileSync(path.join(__dirname, '../static', name), 'utf8');
const INTROS = ['stars', 'glass', 'map', 'circle', 'tavern', 'beacons', 'loom', 'gate', 'lake', 'forest', 'forge', 'cauldron', 'dragon', 'ship',
  'orrery', 'phoenix', 'clock', 'mirror', 'giant', 'sands'];

// холст: любые вызовы проходят, градиенты принимают остановки цвета
const paint = () => new Proxy({}, {get: (target, key) => {
  if (key === 'createRadialGradient' || key === 'createLinearGradient') return () => ({addColorStop() {}});
  if (key === 'getImageData') return (x, y, w, h) => ({data: new Uint8ClampedArray(Math.max(1, w * h * 4))});
  if (key === 'measureText') return () => ({width: 10});
  return key in target ? target[key] : () => {};
}, set: (target, key, value) => { target[key] = value; return true; }});

function element(extra = {}) {
  const classes = new Set(), handlers = {};
  return {
    dataset: {}, style: {}, textContent: '', width: 0, height: 0, handlers, disabled: false,
    classList: {add: (...c) => c.forEach(x => classes.add(x)), remove: (...c) => c.forEach(x => classes.delete(x)), contains: c => classes.has(c)},
    addEventListener(type, fn) { handlers[type] = fn; },
    getContext: paint, setAttribute() {}, insertBefore() {}, firstChild: null,
    ...extra
  };
}

// звук: узлы принимают любые вызовы, а созданные генераторы считаются
function audio(world) {
  const param = () => ({value: 0, setValueAtTime() {}, exponentialRampToValueAtTime() {}, linearRampToValueAtTime() {}});
  const node = () => ({connect: n => n, start() {}, stop() {}, gain: param(), frequency: param(), detune: param(), Q: param(), type: '', buffer: null});
  return class {
    constructor() { this.currentTime = 1; this.sampleRate = 8000; this.destination = node(); }
    resume() { return Promise.resolve(); }
    createGain() { return node(); }
    createOscillator() { world.tones++; return node(); }
    createBiquadFilter() { return node(); }
    createConvolver() { return node(); }
    createBufferSource() { world.noises++; return node(); }
    createBuffer(ch, n) { return {getChannelData: () => new Float32Array(n)}; }
  };
}

async function run(intro, {count = 5, seat = 2, reduced = false, stay = false, done = false} = {}) {
  const world = {now: 1000, frames: [], timers: [], tones: 0, noises: 0, errors: [], replaced: null, submitted: false, posted: 0};
  const rect = {left: 22, top: 140, width: 330, height: 330};
  const star = element(), lead = element({textContent: 'Коснитесь своей звезды'});
  const form = element({querySelector: () => star, getBoundingClientRect: () => rect});
  form.requestSubmit = () => { world.submitted = true; form.handlers.submit({preventDefault() {}}); };
  const box = element({querySelector: sel => sel === '.touch-sky' ? form : lead});
  Object.assign(box.dataset, {count: String(count), star: String(seat), sign: 'dash', intro: intro === 'stars' ? '' : intro, phase: 'gather'});
  if (stay) box.dataset.stay = '1';
  if (done) box.dataset.done = '1';
  const body = element();
  Object.assign(body.dataset, {run: '7', user: '11', quiet: '0'});
  const others = Array.from({length: count}, (_, i) => ({joined: i !== seat && i % 2 === 0, stage: i === seat ? 'absent' : 'here'}));
  const context = {
    document: {getElementById: id => id === 'touch' ? box : null, body, createElement: () => element()},
    matchMedia: () => ({matches: reduced}), addEventListener() {}, innerWidth: 375, innerHeight: 812, devicePixelRatio: 2,
    performance: {now: () => world.now},
    requestAnimationFrame: fn => world.frames.push(fn),
    setTimeout: (fn, ms = 0) => world.timers.push({at: world.now + ms, fn}),
    fetch: async (url, opts) => {
      if (opts && opts.method === 'POST') { world.posted++; return {ok: true, url: '/ritual'}; }
      return {ok: true, redirected: false, url, json: async () => ({phase: 'gather', players: others})};
    },
    sessionStorage: {setItem() {}}, navigator: {}, FormData: class {}, URL,
    location: {href: '/ritual/touch', replace(url) { world.replaced = url; }, reload() { world.reloaded = true; }},
    console: {error: (...a) => world.errors.push(a.join(' ')), log() {}, warn() {}},
    Math, JSON, Date, Promise, Array, Object, Number, String, Set, Map, Float32Array, Uint8ClampedArray, Error, isFinite
  };
  context.AudioContext = audio(world);
  context.window = context;
  vm.createContext(context);
  for (const name of ['ritual-signs.js', 'ritual-geo.js']) vm.runInContext(read(name), context, {filename: name});
  if (intro !== 'stars') vm.runInContext(read(`ritual-touch-${intro}.js`), context, {filename: `ritual-touch-${intro}.js`});
  vm.runInContext(read('ritual-touch.js'), context, {filename: 'ritual-touch.js'});

  const settle = () => new Promise(done => setImmediate(done));
  async function advance(ms, step = 1000 / 30) {
    const end = world.now + ms;
    while (world.now < end) {
      world.now = Math.min(end, world.now + step);
      const due = world.timers.filter(t => t.at <= world.now); world.timers = world.timers.filter(t => t.at > world.now);
      for (const t of due) await t.fn();
      const frames = world.frames; world.frames = [];
      for (const fn of frames) fn(world.now);
      await settle();
    }
  }
  const tag = `${intro} (мест ${count}, место ${seat}${reduced ? ', reduced' : ''}${stay ? ', остаётся' : ''}${done ? ', уже коснулся' : ''})`;
  assert.deepEqual(world.errors, [], `${tag}: предмет не собрался`);
  const item = intro === 'stars' ? null : context.RitualTouch[intro];
  if (intro !== 'stars') assert.equal(typeof item, 'function', `${tag}: нет предмета`);

  if (done) {                       // репетиция: экран уже коснувшегося — подпись «после», касаний и звука нет, экран не уходит
    await advance(2600);
    assert.deepEqual(world.errors, [], tag);
    assert.doesNotMatch(lead.textContent, /^Коснитесь /, `${tag}: подпись не «после касания»`);
    assert.equal(star.disabled, true, tag);
    form.handlers.submit({preventDefault() {}});
    await advance(1000);
    assert.equal(world.posted, 0, `${tag}: повторная отметка`);
    assert.equal(world.replaced, null, `${tag}: экран ушёл`);
    return lead.textContent;
  }
  await advance(2600);              // до касания: опрос сбора, чужие пришли, предмет ждёт
  const left = parseFloat(star.style.left), top = parseFloat(star.style.top);
  if (intro === 'stars') assert.equal(lead.textContent, 'Коснитесь своей звезды', tag);
  else {
    assert.match(lead.textContent, /^Коснитесь /, `${tag}: подпись до касания`);
    assert.ok(left > 0 && left < 100 && top > 0 && top < 100, `${tag}: кнопка вне предмета (${left}, ${top})`);
    // касание по самому предмету, мимо кнопки
    form.handlers.click({target: form, clientX: rect.left + rect.width * left / 100, clientY: rect.top + rect.height * top / 100});
    assert.ok(world.submitted, `${tag}: касание предмета не сработало`);
  }
  if (!world.submitted) form.handlers.submit({preventDefault() {}});
  assert.equal(star.disabled, true, tag);
  await advance(3200);              // вспышка, подпись меняется, звук, экран ожидания
  assert.deepEqual(world.errors, [], tag);
  assert.doesNotMatch(lead.textContent, /^Коснитесь /, `${tag}: подпись не сменилась`);
  assert.ok(world.tones > 0, `${tag}: нет звука`);
  assert.equal(world.posted, 1, `${tag}: отметка не ушла`);
  assert.equal(world.replaced, stay ? null : '/ritual', stay ? `${tag}: экран ушёл, а должен остаться` : `${tag}: не открылся экран ожидания`);
  return lead.textContent;
}

(async () => {
  const after = {};
  for (const intro of INTROS) {
    after[intro] = await run(intro);
    await run(intro, {reduced: true});
    await run(intro, {count: 8, seat: 7});
    await run(intro, {count: 3, seat: 0});           // сбор — от 3 до 8 мест (SEATS в turntables/ritual_live.py)
    await run(intro, {stay: true});                  // лаборатория: после касания экран остаётся у игрока
    assert.equal(await run(intro, {stay: true, done: true}), after[intro], `${intro}: у вошедшего не та подпись`);
  }
  // у каждой заставки своя подпись после касания
  assert.equal(new Set(Object.values(after)).size, INTROS.length, JSON.stringify(after));
  console.log('ritual touch: ok');
})().catch(err => { console.error(err); process.exit(1); });
