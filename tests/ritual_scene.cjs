// State-machine regression checks with a controlled frame clock and a minimal DOM.
// Browser rendering and sound still require a visual/auditory rehearsal.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const context = new Proxy({}, {get: (target, key) => {
  if (key === 'createRadialGradient' || key === 'createLinearGradient') return () => ({addColorStop() {}});
  if (key === 'createImageData') return (w, h) => ({data: new Uint8ClampedArray(w * h * 4)});
  return target[key] || (() => {});
}});
class Element {
  constructor() {
    this.children = []; this.style = {setProperty() {}}; this.dataset = {}; this.attributes = {};
    const names = this.classNames = new Set();
    this.classList = {add: (...list) => list.forEach(c => names.add(c)), remove: (...list) => list.forEach(c => names.delete(c)),
      toggle: (c, on) => { if (on === undefined ? !names.has(c) : on) names.add(c); else names.delete(c); }, contains: c => names.has(c)};
    this.clientWidth = 1920; this.clientHeight = 1080;
  }
  appendChild(child) { this.children.push(child); }
  replaceChildren() { this.children = []; }
  setAttribute(name, value) { this.attributes[name] = value; }
  getContext() { return context; }
}
const sandbox = {
  window: {}, document: {hidden: false, createElement: () => new Element(), createElementNS: () => new Element()},
  matchMedia: () => ({matches: false}), devicePixelRatio: 1,
  ResizeObserver: class { observe() {} disconnect() {} },
  requestAnimationFrame: () => 1, cancelAnimationFrame() {},
  Path2D: class { constructor() { return new Proxy({}, {get: () => () => {}}); } }
};
// node ritual_scene.cjs 2/6 — the second of six independent shares of the long list at the end; without it — everything in turn.
const [share, shares] = (process.argv[2] || '1/1').split('/').map(Number);
assert.ok(share >= 1 && share <= shares, 'a share is written as 2/6');
const mine = i => i % shares === share - 1;
// The other intros and rooms register themselves in the same sandbox; the first checks below run on the built-in pair.
const extra = fs.readdirSync(path.join(__dirname, '../static')).filter(f => /^ritual-(intro|room)-[a-z]+\.js$/.test(f)).sort();
vm.createContext(sandbox);
sandbox.window.RitualSigns = undefined;
for (const file of ['ritual-signs.js', 'ritual-geo.js', 'scene-kit.js', 'ritual.js', 'ritual-paint.js', ...extra]) vm.runInContext(fs.readFileSync(path.join(__dirname, '../static', file), 'utf8'), sandbox, {filename: file});
const Scene = sandbox.window.RitualScene;
const {arrivalGap: gap, finaleDelay, finale, departing} = Scene.timing;
assert.deepEqual(Object.keys(Scene.skies), ['3', '4', '5', '6', '7', '8'], 'every party size has its own sky');
let clock = 0;
function advance(scene, ms) {
  const end = clock + ms;
  while (clock < end) { clock += Math.min(20, end - clock); scene.frame(clock); }
}
function make(count, options = {}) {
  const scene = new Scene(new Element(), {
    players: Array.from({length: count}, (_, i) => ({id: String(i), name: `Игрок ${i}`})), ...options
  });
  scene.frame(clock);
  return scene;
}
for (let count = 3; count <= 8; count++) {
  let completed = 0;
  const scene = make(count, {onComplete: () => completed++});
  const ids = scene.players.map(p => p.id).reverse();
  assert.equal(scene.join('unknown'), false);
  ids.forEach(id => assert.equal(scene.join(id), true));
  assert.equal(scene.join(ids[0]), false, 'a duplicate cannot enter the queue');
  advance(scene, 20);
  assert.equal(scene.lit.size, 1);
  advance(scene, gap - 20);
  assert.equal(scene.lit.size, 1, 'simultaneous arrivals have separate entrances');
  advance(scene, 20);
  assert.equal(scene.lit.size, 2);
  advance(scene, gap * (count - 2) + finaleDelay - 20);
  assert.equal(scene.phase, 'gathering', 'the last name stays readable before the finale');
  advance(scene, 20);
  assert.equal(scene.phase, 'finale');
  assert.ok(scene.edges.filter(e => !e.extra).every(e => e.start !== undefined), 'every lit neighbour pair is joined by an edge');
  const remaining = finale - (scene.time - scene.phaseStart);
  advance(scene, remaining - 20);
  assert.equal(scene.phase, 'finale', 'the finale lasts its full length');
  advance(scene, 20);
  assert.equal(scene.phase, 'tutorial');
  assert.equal(scene.banners.hidden, false);
  ids.forEach(id => scene.updatePlayer(id, {ready: true}));
  advance(scene, departing + 20);
  assert.equal(scene.phase, 'complete');
  assert.equal(completed, 1);
  advance(scene, 4000);
  assert.equal(completed, 1, 'completion is emitted only once');
  const reloaded = make(count);
  reloaded.restore(scene.snapshot());
  assert.equal(reloaded.phase, 'complete');
  assert.equal(reloaded.queue.length, 0);
  scene.destroy(); reloaded.destroy();
}
const original = make(8);
original.join('3'); original.join('6');
advance(original, 600);
const restored = make(8);
restored.restore(original.snapshot());
assert.equal(restored.lit.size, 2, 'accepted arrivals survive a reload during the queue');
assert.equal(restored.join('3'), false);
assert.equal(restored.phase, 'gathering');
restored.updatePlayer('3', {name: '<b>Имя</b>', step: 'Пишет в журнал'});
assert.equal(restored.labels[3].name.textContent, '<b>Имя</b>', 'names are plain text');
assert.equal(restored.bannerNodes[3].name.textContent, '<b>Имя</b>');
const before = restored.time;
sandbox.document.hidden = true;
advance(restored, 5000);
assert.equal(restored.time, before, 'hidden tabs pause the ceremony');
sandbox.document.hidden = false;
restored.setReducedMotion(true);
restored.join('0');
advance(restored, gap);
assert.equal(restored.lit.size, 3, 'reduced motion retains arrivals');
const edgeless = make(6);
edgeless.join('2'); edgeless.join('5');
advance(edgeless, gap * 2);
assert.ok(edgeless.edges.every(e => e.start === undefined), 'unconnected stars stay without an edge');
edgeless.join('0');
advance(edgeless, gap);
assert.equal(edgeless.edges.filter(e => e.start !== undefined).length, 1, 'the fork joins only its lit neighbour');
edgeless.destroy();
for (const count of [3, 4, 5, 6, 7, 8]) {
  const small = make(count);
  small.root.clientWidth = 390; small.root.clientHeight = 540; small.resize();
  small.players.forEach(p => small.join(p.id));
  advance(small, count * gap + finaleDelay + finale + 20);
  assert.equal(small.phase, 'tutorial');
  small.destroy();
}
original.destroy(); restored.destroy();

// --- The host's clock: a screen opened or reloaded mid-ceremony lands where the ceremony is now. ---
function gathered(count, extra = {}) {
  const scene = make(count);
  scene.restore({players: scene.players.map(p => ({id: p.id, name: p.name, joined: true})), ...extra});
  return scene;
}
const legacy = gathered(5);
assert.equal(legacy.phase, 'tutorial', 'without the host clock a fully gathered scene still opens on the banners');
legacy.destroy();
const mid = gathered(5, {finaleElapsed: 4000});
assert.equal(mid.phase, 'finale', 'a reload during the finale resumes the finale');
assert.equal(mid.time - mid.phaseStart, 4000, 'at the second the host is at');
assert.ok(mid.edges.filter(e => !e.extra).every(e => e.start !== undefined), 'with the whole figure joined');
advance(mid, finale - 4000 - 20);
assert.equal(mid.phase, 'finale');
advance(mid, 40);
assert.equal(mid.phase, 'tutorial', 'and ends together with the host');
mid.destroy();
const early = gathered(6, {finaleElapsed: -3000});
assert.equal(early.phase, 'gathering', 'a finale that is still ahead is not skipped');
advance(early, 2980);
assert.equal(early.phase, 'gathering');
advance(early, 40);
assert.equal(early.phase, 'finale', 'it starts when the host starts it');
early.destroy();
const over = gathered(4, {finaleElapsed: finale + 500});
assert.equal(over.phase, 'tutorial', 'a finished finale is not replayed');
over.destroy();

// Sounds that are already in the past are dropped; state changes are not.
const quiet = make(7);
let played = 0;
quiet.play = () => { played++; };
quiet.restore({players: quiet.players.map(p => ({id: p.id, name: p.name, joined: true})), finaleElapsed: 8000});
advance(quiet, 20);
assert.equal(played, 0, 'no burst of overdue finale sounds');
advance(quiet, 600);
assert.equal(quiet.banners.hidden, false, 'what is still ahead happens on time: the banners come up');
advance(quiet, 1400);
assert.ok(quiet.bannerNodes.every(node => node.landed), 'and their lights land');
assert.equal(played, 7, 'each with its own sound');
quiet.destroy();
const verylate = make(7);
played = 0;
verylate.play = () => { played++; };
verylate.restore({players: verylate.players.map(p => ({id: p.id, name: p.name, joined: true})), finaleElapsed: 9900});
advance(verylate, 20);
assert.ok(verylate.bannerNodes.every(node => node.landed) && !verylate.banners.hidden, 'overdue state changes are applied at once');
assert.ok(played <= 2, 'without the sounds that are more than half a second overdue');
verylate.destroy();

// A lagging screen catches up; a screen that keeps time is left alone.
const lagging = make(4);
lagging.join('0'); lagging.join('1');
advance(lagging, 200);
lagging.syncFinale(-100);
lagging.syncFinale(1000);
assert.equal(lagging.phase, 'gathering', 'a small lead of the host does not cut an entrance short');
lagging.syncFinale(5000);
assert.equal(lagging.phase, 'finale', 'far behind the host: straight into the finale');
assert.equal(lagging.lit.size, 4, 'with every star lit');
assert.equal(lagging.time - lagging.phaseStart, 5000);
lagging.syncFinale(5600);
assert.equal(lagging.time - lagging.phaseStart, 5000, 'small drift is ignored');
lagging.syncFinale(8200);
assert.equal(lagging.time - lagging.phaseStart, 8200, 'large drift is corrected');
lagging.syncFinale(finale + 1);
lagging.syncTutorial();
assert.equal(lagging.phase, 'finale', 'the finale is allowed to finish');
lagging.destroy();
const intime = make(4);
intime.players.forEach(p => intime.join(p.id));
advance(intime, gap * 3 + 2600);
assert.equal(intime.phase, 'gathering');
intime.syncFinale(0);
assert.equal(intime.phase, 'finale', 'a settled sky starts the finale the moment the host does');
intime.destroy();
const late = make(8);
late.join('2');
advance(late, 100);
late.syncTutorial();
assert.equal(late.phase, 'tutorial', 'a screen opened after the finale goes to the banners');
assert.equal(late.lit.size, 8);
late.destroy();

// The waiting music grows with the gathering: every entrance makes it fuller.
const band = make(4);
const levels = [];
band.voice = {setMusicLevel: k => levels.push(k), startMusic() {}, stopMusic() {}, ctx: {state: 'suspended'}};
band.sound = true;
band.join('0'); band.join('1'); band.join('2');
advance(band, gap * 3);
assert.equal(levels.join(','), '0.25,0.5,0.75', 'each star raises the music by its share');
band.setMusic(true);
assert.equal(levels.at(-1), .75, 'switching the music on starts it at the current level');
band.voice = null;
band.destroy();

// The waiting room: what each player is doing right now, as the host reports it.
const room = make(5, {segments: 8, steps: ['Знакомится с миром', 'Готов']});
room.restore({players: room.players.map(p => ({id: p.id, name: p.name, joined: true}))});
const banner = room.bannerNodes[1];
assert.equal(banner.segments.length, 8, 'a finer progress bar when the host sends a share');
room.updatePlayer('1', {step: 'Сражается с гоблином', icon: 'fight', mood: 'fight', progress: .27});
assert.equal(banner.banner.dataset.mood, 'fight', 'a banner in combat is framed');
assert.equal(banner.iconName, 'fight');
assert.equal(banner.segments.map(s => s.className).join('|'), 'is-done|is-done|is-current|||||', 'the bar shows the share of the tutorial done');
room.updatePlayer('1', {step: 'Делит монеты', icon: 'loot', mood: 'loot', progress: .5});
assert.equal(banner.banner.dataset.mood, 'loot');
assert.equal(banner.segments.filter(s => s.className === 'is-done').length, 4);
room.updatePlayer('1', {step: 'Выбирает пароль', icon: 'key', mood: '', progress: 1});
assert.equal(banner.iconName, 'key');
assert.equal(banner.banner.dataset.mood, '');
assert.ok(banner.segments.every(s => s.className === 'is-done'));
room.updatePlayer('2', {step: 'Пишет в журнал', icon: 'no-such-icon', mood: 'rest'});
assert.equal(room.bannerNodes[2].iconName, 'journal', 'an unknown icon falls back to the one guessed from the caption');
room.updatePlayer('2', {ready: true});
assert.equal(room.bannerNodes[2].banner.dataset.mood, '', 'a raised banner is calm');
assert.equal(room.bannerNodes[2].iconName, '');
assert.equal(room.bannerNodes[2].caption, 'Готов');
room.updatePlayer('2', {gender: 'f'});
assert.equal(room.bannerNodes[2].caption, 'Готова', 'the caption follows the gender');
room.destroy();

// Invitation scrolls draw the same figure the television gathers.
for (const count of [3, 4, 5, 6, 7, 8]) {
  const figure = Scene.figure(count);
  assert.equal(figure.stars.length, count);
  assert.equal(figure.edges.filter(([a, b]) => a !== b && a < count && b < count).length, figure.edges.length);
  const linked = new Set(figure.edges.flat());
  assert.equal(linked.size, count, 'every star of the scroll figure has an edge');
}
assert.equal(Scene.figure(2), null);

// --- The library of signs: any of them can be gathered from 3–8 stars. ---
const Signs = sandbox.window.RitualSigns;
assert.ok(Signs.list.length >= 20 && Signs.list[0].id === Signs.DEFAULT, 'a library of signs, the old one first');
assert.equal(new Set(Signs.list.map(s => s.id)).size, Signs.list.length, 'sign ids are unique');
assert.ok(Signs.list.every(s => /^[a-z0-9-]{1,32}$/.test(s.id) && s.name), 'ids fit the server check, every sign has a name');
assert.equal(Signs.layout('no-such-sign', 5).sign, Signs.DEFAULT, 'an unknown sign falls back to the first one');
assert.equal(Signs.emblem(Signs.DEFAULT), '<svg viewBox="-262 -252 524 500" aria-hidden="true" focusable="false">' +
  '<path pathLength="1" d="M0 -20C-28 -115 -110 -220 -236 -224"/><path pathLength="1" d="M0 -20C28 -115 110 -220 236 -224"/>' +
  '<path pathLength="1" d="M0 -20L0 220"/><circle cx="0" cy="-20" r="17"/><circle cx="-236" cy="-224" r="13"/>' +
  '<circle cx="236" cy="-224" r="13"/><circle cx="0" cy="220" r="13"/></svg>', 'the first sign is drawn exactly as before');
const fork6 = Signs.layout(Signs.DEFAULT, 6);
// values made inside the sandbox belong to another realm: compare them as text
const same = (a, b, message) => assert.equal(JSON.stringify(a), JSON.stringify(b), message);
same(fork6.edges.map(e => [e.a, e.b, e.extra]), [[0, 1, false], [1, 2, false], [0, 3, false], [3, 4, false], [0, 5, false], [4, 5, true]], 'and keeps its hand-made skies');
same([fork6.pts[2].sx, fork6.pts[2].sy, fork6.pts[5].sx, fork6.pts[5].sy], [-236, -224, 0, 220]);
for (const {id} of Signs.list.filter((_, i) => mine(i))) for (let count = 3; count <= 8; count++) {
  const made = Signs.layout(id, count), where = `${id}/${count}`;
  assert.equal(made.pts.length, count, `${where}: a star for everyone`);
  assert.ok(made.pts.every(p => [p.x, p.y, p.z, p.mag, p.sx, p.sy, p.frac, p.depth].every(Number.isFinite)), `${where}: every star has its places`);
  assert.ok(made.pts.every(p => p.frac >= 0 && p.frac <= 1 + 1e-9 && Math.abs(p.sx) <= 237 && p.sy >= -225 && p.sy <= 221), `${where}: the sign fits the scene`);
  made.pts.forEach((p, i) => made.pts.forEach((q, j) => {
    if (i < j) assert.ok(Math.hypot(p.sx - q.sx, p.sy - q.sy) > 20 && Math.hypot(p.x - q.x, p.y - q.y) > 60, `${where}: stars ${i} and ${j} stand apart`);
  }));
  // the sky stands the way the sign does: turned by its roll, the stars lie on the side of the centre they will fold to
  const mid = key => made.pts.reduce((sum, p) => sum + p[key], 0) / count, lean = made.roll * Math.PI / 180;
  let dot = 0, cross = 0;
  for (const p of made.pts) {
    const x = p.x - mid('x'), y = p.y - mid('y'), rx = x * Math.cos(lean) - y * Math.sin(lean), ry = x * Math.sin(lean) + y * Math.cos(lean);
    dot += rx * (p.sx - mid('sx')) + ry * (p.sy - mid('sy')); cross += rx * (p.sy - mid('sy')) - ry * (p.sx - mid('sx'));
  }
  assert.ok(Math.abs(Math.atan2(cross, dot)) < .02, `${where}: the sky is not turned against its sign`);
  // one figure: every star can be reached from the first
  const seen = new Set([0]);
  for (let grown = true; grown;) {
    grown = false;
    for (const e of made.edges) if (seen.has(e.a) !== seen.has(e.b)) { seen.add(e.a); seen.add(e.b); grown = true; }
  }
  assert.equal(seen.size, count, `${where}: the sky is one figure`);
  for (const e of made.edges) {
    assert.ok(e.a !== e.b && e.a >= 0 && e.b < count, `${where}: edges join two different stars`);
    if (e.extra) continue;
    const first = e.path[0], last = e.path[e.path.length - 1];
    assert.ok(Math.hypot(first.x - made.pts[e.a].sx, first.y - made.pts[e.a].sy) < .01 && Math.hypot(last.x - made.pts[e.b].sx, last.y - made.pts[e.b].sy) < .01,
      `${where}: an edge folds into the line of the sign between its two stars`);
  }
  assert.ok(made.trace.length && made.trace.every(t => t.ta >= 0 && t.tb >= 0 && t.tau > 0 && (t.ta + t.tb + t.tau) / 2 <= 1 + 1e-6),
    `${where}: the golden line is finished by the end of the trace`);
  same(Signs.layout(id, count), made, `${where}: the same sign always gives the same sky`);
  same(Scene.figure(count, id).edges, made.edges.map(e => [e.a, e.b]), `${where}: the scrolls show this very sky`);
}
// However long the party gathers, the sky only sways around the way the sign will stand.
const patient = make(5);
patient.join(patient.players[0].id);
if (share === 1) for (let i = 0; i < 1200; i++) {      // twenty minutes, a second at a time
  patient.step(1000);
  assert.ok(Math.abs(patient.rollNow - patient.roll) <= 7.01 * Math.PI / 180, 'the gathering sky does not spin away');
}
patient.destroy();
// A whole ceremony with every sign, each at one party size.
Signs.list.forEach(({id}, index) => {
  if (!mine(index)) return;
  const count = 3 + index % 6;
  const scene = make(count, {sign: id});
  assert.equal(scene.sign, id);
  assert.ok(scene.crest.innerHTML.includes('<path') && scene.crest.innerHTML === Signs.emblem(id), 'the crest carries the chosen sign');
  scene.players.forEach(p => scene.join(p.id));
  advance(scene, count * gap + finaleDelay + 20);
  assert.equal(scene.phase, 'finale', `${id}: the finale starts`);
  assert.ok(scene.edges.every(e => e.start !== undefined), `${id}: the whole sky is joined`);
  advance(scene, finale);
  assert.equal(scene.phase, 'tutorial', `${id}: the sign folds and the banners come`);
  scene.destroy();
});
assert.equal(make(5).sign, Signs.DEFAULT, 'without a choice the scene gathers the first sign');

// --- A sign drawn by the Master: lines that touch or cross become one figure. ---
const listed = Signs.list.length;
assert.equal(Signs.add({id: 'u7', name: 'Крест с дугой', strokes: ['M0 -200 L0 200', 'M-150 0 L150 0', 'M-150 0 C-150 120 150 120 150 0', 'M60 -100 L0 -100']}), true);
assert.equal(Signs.list.length, listed + 1);
assert.ok(Signs.list.at(-1).drawn && Signs.name('u7') === 'Крест с дугой');
for (let count = 3; count <= 8; count++) {
  const made = Signs.layout('u7', count), joined = made.edges.filter(e => !e.extra);
  assert.equal(made.pts.length, count);
  const seen = new Set([0]);
  for (let grown = true; grown;) { grown = false; for (const e of joined) if (seen.has(e.a) !== seen.has(e.b)) { seen.add(e.a); seen.add(e.b); grown = true; } }
  assert.equal(seen.size, count, `drawn/${count}: crossing and touching lines are joined without sky-only threads`);
}
const cross = Signs.layout('u7', 4).pts[0];
assert.ok(Math.hypot(cross.sx, cross.sy + 2) < 12, 'the busiest crossing becomes the root of a drawn sign');
const drawn = make(6, {sign: 'u7'});
drawn.players.forEach(p => drawn.join(p.id));
advance(drawn, 6 * gap + finaleDelay + finale + 20);
assert.equal(drawn.phase, 'tutorial', 'a drawn sign plays the whole finale');
drawn.destroy();
assert.throws(() => Signs.add({id: 'u8', name: 'x', strokes: ['M0 0 L']}), 'an unreadable drawing is refused');
assert.equal(Signs.has('u8'), false);
assert.equal(Signs.add({id: Signs.DEFAULT, name: 'x', strokes: ['M0 0 L10 10']}), false, 'the library cannot be overwritten');
assert.equal(Signs.add({id: 'sword', name: 'x', strokes: ['M0 0 L10 10']}), false);
Signs.add({id: 'tmp', name: 'черновик', strokes: ['M0 0 L100 100'], hidden: true});
assert.equal(Signs.list.length, listed + 1, 'an unfinished drawing stays out of the list');
Signs.remove('tmp'); Signs.remove('u7'); Signs.remove('sword');
assert.equal(Signs.list.length, listed, 'a drawn sign can be removed, a library sign cannot');
assert.equal(Signs.layout('u7', 5).sign, Signs.DEFAULT);

// --- Until the whole party is here the map, the window and the loom do not tell of the sign: the marks of the players
// lie aside from their places in it (in a narrow piece there may be no room for that, but never in most of them). ---
const Geo = sandbox.window.RitualGeo;
for (const {id} of Signs.list.filter((_, i) => mine(i))) for (let count = 3; count <= 8; count++) {
  const made = Signs.layout(id, count), torn = Geo.torn(made, 318, 246, .9), glass = Geo.glass(made, 300, .88, true);
  const seals = Geo.marks(torn.pieces.map(piece => Geo.spots(piece.poly, 34)), torn.stars, torn.lines, count);
  for (const [where, marks, stars] of [['map', seals, torn.stars], ['glass', glass.marks, glass.stars]]) {
    assert.equal(marks.length, count);
    const aside = marks.filter((m, i) => Math.hypot(m.x - stars[i].x, m.y - stars[i].y) >= 30).length;
    assert.ok(aside >= count * .7, `${where}, ${id}/${count}: the marks do not draw the sign before its time`);
  }
}

// --- Intros and rooms are chosen separately: every intro plays with every room. ---
const introIds = JSON.parse(JSON.stringify(Scene.intros())).map(s => s.id), roomIds = JSON.parse(JSON.stringify(Scene.rooms())).map(s => s.id);
assert.equal(introIds[0], 'stars'); assert.equal(roomIds[0], 'banners');
assert.deepEqual(extra, [...introIds.slice(1).map(id => `ritual-intro-${id}.js`), ...roomIds.slice(1).map(id => `ritual-room-${id}.js`)].sort(), 'every scene file registers under its own name');
assert.ok(JSON.parse(JSON.stringify(Scene.intros())).every(s => s.name) && JSON.parse(JSON.stringify(Scene.rooms())).every(s => s.name), 'every scene has a name');
const fallback = make(5, {intro: 'no-such-intro', room: 'no-such-room'});
assert.deepEqual([fallback.introId, fallback.roomId], ['stars', 'banners'], 'an unknown choice falls back to the first intro and room');
fallback.destroy();
let pairing = 0;
for (const intro of introIds) for (const room of roomIds) {
  // every intro (with the first room) and every room (with the first intro) also plays for a party of three
  const trio = intro === introIds[0] || room === roomIds[0], count = trio ? 3 : 4 + pairing % 5, where = `${intro} + ${room} / ${count}`;
  if (!mine(pairing++)) continue;
  let completed = 0;
  const scene = make(count, {intro, room, segments: 8, sign: Signs.list[pairing % Signs.list.length].id, onComplete: () => completed++});
  assert.deepEqual([scene.introId, scene.roomId, scene.root.dataset.intro, scene.root.dataset.room], [intro, room, intro, room], where);
  assert.equal(scene.room.nodes.length, count, `${where}: a place in the room for everyone`);
  assert.equal(scene.room.root.hidden, true, `${where}: the room waits behind the intro`);
  scene.players.forEach(p => scene.join(p.id));
  advance(scene, gap + 20);
  assert.equal(scene.lit.size, 2, `${where}: arrivals keep their separate entrances`);
  // The sign waits until the last player has come in to the end, and is all laid on before the finale.
  advance(scene, (count - 2) * gap);
  assert.equal(scene.lit.size, count, `${where}: everyone is here`);
  if (scene.intro) {
    const {signHold, labelPop} = Scene.timing, starts = scene.players.map((_, i) => scene.intro.signStart(i) + scene.intro.signLead - scene.lastIgnition);
    assert.ok(signHold > labelPop + 700 && Math.min(...starts) >= signHold, `${where}: the sign does not begin before the last player is in`);
    assert.ok(Math.max(...starts) + 1000 < scene.finaleDelay, `${where}: and is there before the finale`);
  }
  advance(scene, scene.finaleDelay - 40);
  assert.equal(scene.phase, 'gathering', `${where}: the finale waits for the sign`);
  advance(scene, gap);
  assert.equal(scene.phase, 'finale', `${where}: the finale starts`);
  assert.equal(scene.lightsFrom.length, count, `${where}: a light for every player`);
  assert.ok(scene.lightsFrom.every(p => Number.isFinite(p.x) && Number.isFinite(p.y)), `${where}: the lights know where they start`);
  advance(scene, finale - (scene.time - scene.phaseStart) + 20);
  assert.equal(scene.phase, 'tutorial', `${where}: the room opens`);
  assert.equal(scene.room.root.hidden, false);
  assert.equal(scene.introLayer.hidden, true, `${where}: the intro has left`);
  assert.equal(scene.room.anchors.length, count, `${where}: a place for every light`);
  assert.ok(scene.room.anchors.every(p => p.x >= 0 && p.x <= 1920 && p.y >= 0 && p.y <= 1080), `${where}: every light lands on the screen`);
  assert.ok(scene.room.nodes.every(node => node.landed), `${where}: every light has landed`);
  scene.updatePlayer('1', {name: '<b>Имя</b>', step: 'Сражается с гоблином', icon: 'fight', mood: 'fight', progress: .4});
  const node = scene.room.nodes[1];
  assert.equal(node.name.textContent, '<b>Имя</b>', `${where}: names are plain text`);
  assert.deepEqual([node.iconName, node.mood, node.done, node.ready, node.caption], ['fight', 'fight', 3, false, 'Сражается с гоблином'], `${where}: the room knows what the player is doing`);
  for (const [icon, mood, progress] of [['loot', 'loot', .55], ['rest', 'rest', .7], ['key', '', 1], ['dice', '', .1], ['no-such-icon', '', .2]]) {
    scene.updatePlayer('2', {step: 'Пишет в журнал', icon, mood, progress});
    advance(scene, 400);
  }
  assert.equal(scene.room.nodes[2].iconName, 'journal', `${where}: an unknown icon falls back to the caption`);
  scene.updatePlayer('2', {ready: true});
  assert.deepEqual([scene.room.nodes[2].ready, scene.room.nodes[2].mood, scene.room.nodes[2].done], [true, '', 8], `${where}: a ready place is calm and complete`);
  scene.root.clientWidth = 390; scene.root.clientHeight = 540; scene.resize();
  assert.ok(scene.room.anchors.every(p => p.x >= 0 && p.x <= 390 && p.y >= 0 && p.y <= 540), `${where}: the room fits a narrow screen`);
  scene.root.clientWidth = 1920; scene.root.clientHeight = 1080; scene.resize();
  scene.players.forEach(p => scene.updatePlayer(p.id, {ready: true}));
  advance(scene, departing + 40);
  assert.equal(scene.phase, 'complete', `${where}: the party leaves`);
  assert.equal(completed, 1);
  const reloaded = make(count, {intro, room, segments: 8});
  reloaded.restore(scene.snapshot());
  assert.equal(reloaded.phase, 'complete');
  scene.destroy(); reloaded.destroy();
}
// Every intro: a reload mid-gathering, the host's clock in the finale, a narrow screen, reduced motion.
for (const intro of introIds.filter((_, i) => mine(i))) {
  const half = make(7, {intro});
  half.join('3'); half.join('6');
  advance(half, 600);
  const again = make(7, {intro});
  again.restore(half.snapshot());
  assert.equal(again.lit.size, 2, `${intro}: accepted arrivals survive a reload`);
  assert.equal(again.phase, 'gathering');
  advance(again, 3000);
  again.setReducedMotion(true);
  again.join('0');
  advance(again, gap + 2000);
  assert.equal(again.lit.size, 3, `${intro}: reduced motion retains arrivals`);
  again.root.clientWidth = 390; again.root.clientHeight = 540; again.resize();
  advance(again, 500);
  half.destroy(); again.destroy();
  const mid = make(5, {intro});
  mid.restore({players: mid.players.map(p => ({id: p.id, name: p.name, joined: true})), finaleElapsed: 4000});
  assert.equal(mid.phase, 'finale', `${intro}: a reload during the finale resumes the finale`);
  assert.equal(mid.time - mid.phaseStart, 4000);
  advance(mid, finale - 4000 + 20);
  assert.equal(mid.phase, 'tutorial', `${intro}: and ends together with the host`);
  mid.destroy();
  const calm = make(6, {intro});
  calm.setReducedMotion(true);
  calm.players.forEach(p => calm.join(p.id));
  advance(calm, 6 * gap + calm.finaleDelay + finale + 20);
  assert.equal(calm.phase, 'tutorial', `${intro}: the whole ceremony plays with reduced motion`);
  calm.destroy();
  const late = make(8, {intro});
  late.join('2');
  advance(late, 100);
  late.syncTutorial();
  assert.equal(late.phase, 'tutorial', `${intro}: a screen opened after the finale goes straight to the room`);
  late.destroy();
}
console.log('ALL OK');
