// Телевизор в ритуале (static/ritual-tv.js): что он делает со сценой по ответам сервера. Сцена и сеть — подставные.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');

const scenes = [];
class FakeScene {
  constructor(root, options) {
    this.root = root; this.options = options; this.calls = []; this.accepted = new Set(); this.phase = 'gathering';
    this.players = options.players.map(p => ({...p, step: options.steps[0], ready: false}));
    scenes.push(this);
  }
  restore(snapshot) { this.calls.push(['restore', snapshot]); for (const p of snapshot.players) if (p.joined) this.accepted.add(p.id); }
  join(id) { this.calls.push(['join', id]); this.accepted.add(id); }
  updatePlayer(id, changes) { this.calls.push(['update', id, changes]); Object.assign(this.players.find(p => p.id === id), changes); }
  syncFinale(ms) { this.calls.push(['syncFinale', ms]); }
  syncTutorial() { this.calls.push(['syncTutorial']); }
  setSound() { this.calls.push(['sound']); return Promise.resolve(); }
  setMusic(on) { this.calls.push(['music', on]); }
  destroy() { this.calls.push(['destroy']); }
}
const body = [];
let pending = null, next = null;
const sandbox = {
  RitualScene: FakeScene,
  document: {
    createElement: () => ({style: {}, remove() { body.splice(body.indexOf(this), 1); }}),
    body: {append: el => body.push(el)}
  },
  fetch: async () => next,
  setTimeout: fn => { pending = fn; },
};
function reply(state, ok = true) { next = {ok, json: async () => state}; }
async function tick(state, ok = true) {
  reply(state, ok);
  const run = pending; pending = null;
  await run();
  await new Promise(resolve => setImmediate(resolve));
}
const player = (id, extra = {}) => ({id: String(id), name: '', joined: 0, ready: false, stage: 'wait', step: 0, chapter: 'Знакомится с миром', online: true, ...extra});

(async () => {
  reply({phase: 'draft'});
  vm.runInNewContext(fs.readFileSync(path.join(__dirname, '../static/ritual-tv.js'), 'utf8'), sandbox);
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(scenes.length, 0, 'черновик сбора на телевизоре не показывается');
  assert.ok(pending, 'опрос продолжается');

  // сбор начался: сцена открыта с названием кампании из ответа сервера, вошедшие зажжены сразу
  await tick({id: 7, title: 'Перекрёсток', phase: 'gather', hold: 0, elapsed: 1e9, sign: 'moon', intro: 'glass', room: 'road', trail: ['hero', 'fight'],
    players: [player(1, {name: 'Федя', joined: 5}), player(2), player(3), player(4)]});
  assert.equal(scenes.length, 1);
  const scene = scenes[0];
  assert.equal(scene.options.sign, 'moon', 'знак кампании — тот, что выбрал Мастер');
  assert.deepEqual([scene.options.intro, scene.options.room], ['glass', 'road'], 'заставка и комната ожидания — тоже, каждая отдельно');
  assert.equal(scene.options.title, 'ПЕРЕКРЁСТОК', 'название — из кампании, а не зашитое');
  assert.deepEqual(scene.options.trail, ['hero', 'fight'], 'значки дел по делениям обучения — тоже из ответа сервера');
  assert.equal(body.length, 1, 'сцена накрывает экран');
  const restore = scene.calls.find(c => c[0] === 'restore')[1];
  assert.equal(restore.finaleElapsed, undefined, 'на входе про финал сцене ничего не говорят');
  assert.deepEqual(restore.players.map(p => !!p.joined), [true, false, false, false]);
  assert.deepEqual(scene.options.players.map(p => p.name), ['Федя', '', '', ''], 'имена невошедших телевизору не приходят');
  assert.ok(!scene.calls.some(c => c[0] === 'syncFinale' || c[0] === 'syncTutorial'));

  // новый вошедший — выход на сцену; имя появляется вместе с ним
  await tick({id: 7, title: 'Перекрёсток', phase: 'gather', hold: 0, elapsed: 1e9,
    players: [player(1, {name: 'Федя', joined: 5}), player(2, {name: 'Тоня', joined: 9}), player(3), player(4)]});
  assert.deepEqual(scene.calls.filter(c => c[0] === 'join').map(c => c[1]), ['2']);
  assert.ok(scene.calls.some(c => c[0] === 'update' && c[1] === '2' && c[2].name === 'Тоня'));

  // сбой сети сцену не трогает
  const count = scene.calls.length;
  await tick({}, false);
  assert.equal(scene.calls.length, count, 'ошибка ответа ничего не меняет');
  assert.ok(pending, 'и опрос не останавливается');

  // финал: телевизору передают время сервера
  const all = [1, 2, 3, 4].map(i => player(i, {name: 'Игрок ' + i, joined: i}));
  await tick({id: 7, title: 'Перекрёсток', phase: 'finale', hold: 0, elapsed: 3.25, players: all});
  assert.deepEqual(scene.calls.filter(c => c[0] === 'syncFinale').map(c => c[1]), [3250]);
  await tick({id: 7, title: 'Перекрёсток', phase: 'finale', hold: 0, elapsed: -1.5, players: all});
  assert.equal(scene.calls.filter(c => c[0] === 'syncFinale').pop()[1], -1500, 'финал впереди — время отрицательное');

  // обучение: знамёна, главы и готовность; «придержать» не даёт поднять последнее знамя
  const learn = (stages, hold = 0) => ({id: 7, title: 'Перекрёсток', phase: 'learn', hold, elapsed: 60,
    players: all.map((p, i) => ({...p, stage: stages[i], ready: ['ready', 'absent', 'away'].includes(stages[i]), chapter: 'Сражается'}))});
  await tick(learn(['learning', 'ready', 'away', 'password']));
  assert.ok(scene.calls.some(c => c[0] === 'syncTutorial'), 'после финала сцена догоняет до знамён');
  assert.equal(scene.options.segments, 8, 'шкала обучения на знамёнах — мелкая');
  assert.deepEqual(scene.players.map(p => p.step), ['Сражается', 'Готов', 'Готов', 'Сражается']);
  assert.deepEqual(scene.players.map(p => p.ready), [false, true, true, false]);
  const seen = scene.calls.length;
  await tick({...learn(['learning', 'ready', 'away', 'password']), players: learn(['learning', 'ready', 'away', 'password']).players
    .map((p, i) => i ? p : {...p, chapter: 'Делит монеты', icon: 'loot', mood: 'loot', progress: .4})});
  const sent = scene.calls.slice(seen).filter(c => c[0] === 'update');
  assert.deepEqual(sent.map(c => c[1]), ['1'], 'знамя обновляется, только когда у игрока что-то изменилось');
  assert.deepEqual([sent[0][2].step, sent[0][2].icon, sent[0][2].mood, sent[0][2].progress], ['Делит монеты', 'loot', 'loot', .4],
    'телевизору передаются подпись, значок, настроение и доля пройденного');
  const held = learn(['ready', 'ready', 'ready', 'ready'], 1);
  scene.players.forEach(p => { p.ready = false; p.step = 'Сражается'; });
  await tick(held);
  assert.ok(scene.players.every(p => !p.ready), 'пока Мастер придержал выход, знамёна не объявляют «все готовы»');
  await tick(learn(['ready', 'ready', 'ready', 'ready']));
  assert.ok(scene.players.every(p => p.ready && p.step === 'Готов'));
  const women = learn(['ready', 'ready', 'ready', 'ready']);
  women.players[1].gender = 'f';
  await tick(women);
  assert.equal(scene.players[1].gender, 'f', 'пол участника доходит до сцены: она напишет «Готова»');

  // новый сбор с другим номером — новая сцена; экран, открытый посреди финала, встаёт в его середину
  await tick({id: 8, title: 'Штрих', phase: 'finale', hold: 0, elapsed: 6.5, players: all});
  assert.equal(scenes.length, 2, 'у нового сбора своя сцена');
  assert.ok(scene.calls.some(c => c[0] === 'destroy'), 'прежняя убрана');
  assert.equal(scenes[1].options.title, 'ШТРИХ');
  assert.equal(scenes[1].calls.find(c => c[0] === 'restore')[1].finaleElapsed, 6500, 'сцена открывается на нужной секунде финала');

  // сбор окончен: сцена уходит (кроме прощального «Отряд собран», который доигрывает сам)
  scenes[1].phase = 'departing';
  await tick({phase: 'done'});
  assert.ok(!scenes[1].calls.some(c => c[0] === 'destroy'), 'уход отряда доигрывается');
  scenes[1].phase = 'complete';
  await tick({phase: 'done'});
  assert.ok(scenes[1].calls.some(c => c[0] === 'destroy'), 'после него сцена снимается');
  assert.equal(body.length, 0, 'и экран свободен для «Отряда»');
  console.log('ALL OK');
})().catch(error => { console.error(error); process.exit(1); });
