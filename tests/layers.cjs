// Менеджер слоёв: очередь окон с приоритетами, вытеснение и возврат, строка «Ещё N ждут»,
// склейка тостов. Страница, таймеры и события — подставные; вид окон проверяется в браузере.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const source = fs.readFileSync(path.join(__dirname, '../static/layers.js'), 'utf8');

function boot() {
  const world = {now: 1000, timers: [], intervals: [], handlers: {}, events: [], ids: {}, waits: [], helps: [], dialogs: [], stacks: [], intro: null, active: null};
  function el(tag = 'div', extra = {}) {
    const classes = new Set(), attrs = {}, kids = [];
    const e = {
      tagName: tag.toUpperCase(), hidden: false, isConnected: true, dataset: {}, style: {}, textContent: '', children: kids, open: false,
      classList: {add: (...c) => c.forEach(x => classes.add(x)), remove: (...c) => c.forEach(x => classes.delete(x)),
                  contains: c => classes.has(c), toggle: (c, on) => { on = on === undefined ? !classes.has(c) : on; if (on) classes.add(c); else classes.delete(c); return on; }},
      setAttribute(k, v) { attrs[k] = String(v); }, getAttribute: k => attrs[k], hasAttribute: k => k in attrs, removeAttribute(k) { delete attrs[k]; },
      appendChild(c) { kids.push(c); c.parent = e; c.isConnected = true; if (c.classList.contains('ly-wait')) world.waits.push(c); return c; },
      contains(x) { for (let n = x; n; n = n.parent) if (n === e) return true; return false; },
      querySelector(sel) { if (sel === '.ly-wait') return kids.find(k => k.classList.contains('ly-wait') && k.isConnected) || null; return null; },
      remove() { e.isConnected = false; if (e.parent) e.parent.children.splice(e.parent.children.indexOf(e), 1); },
      matches: sel => sel === ':modal' ? !!e.modal : false,
      getClientRects: () => [], getBoundingClientRect: () => ({left: 0, top: 0, width: 0, height: 0, bottom: 0}),
      ...extra
    };
    Object.defineProperty(e, 'className', {get: () => [...classes].join(' '), set: v => { classes.clear(); String(v).split(/\s+/).filter(Boolean).forEach(c => classes.add(c)); }});
    return e;
  }
  const body = el('body');
  const doc = {
    readyState: 'complete', body, activeElement: body, hidden: false,
    documentElement: {style: {setProperty() {}, removeProperty() {}}},
    createElement: tag => el(tag),
    getElementById: id => world.ids[id] || null,
    querySelector: sel => sel === '.intro' ? world.intro : null,
    querySelectorAll: sel => {
      if (sel === '.ly-wait') return world.waits.filter(w => w.isConnected);
      if (sel === '.help-pop:not([hidden])') return world.helps.filter(h => !h.hidden);
      if (sel === 'dialog[open]') return world.dialogs.filter(d => d.open);
      if (sel === '.toasts') return world.stacks;
      return [];
    },
    addEventListener(type, fn) { (world.handlers[type] = world.handlers[type] || []).push(fn); },
    dispatchEvent(ev) { world.events.push(ev.type); (world.handlers[ev.type] || []).slice().forEach(fn => fn(ev)); return true; }
  };
  Object.defineProperty(doc, 'activeElement', {get: () => world.active || body});
  const sandbox = {
    document: doc, innerHeight: 800, innerWidth: 1200, addEventListener() {}, getComputedStyle: () => ({}),
    Date: {now: () => world.now}, CustomEvent: class { constructor(type) { this.type = type; } },
    MutationObserver: class { observe() {} },
    setTimeout: fn => { world.timers.push(fn); return world.timers.length; }, clearTimeout() {},
    setInterval: fn => { world.intervals.push(fn); return 1; }
  };
  sandbox.window = sandbox;
  vm.runInNewContext(source, sandbox);
  world.L = sandbox.Layers;
  world.el = el; world.body = body;
  world.flush = () => { while (world.timers.length) world.timers.shift()(); };
  world.tick = () => world.intervals.forEach(fn => fn());
  return world;
}
// окно-«карточка»: строка ожидания появляется в нём
function windowOf(w) { const box = w.el('div'), card = w.el('div'); box.appendChild(card); return {box, card}; }

/* ---------- приоритеты: важное окно одно, остальные ждут ---------- */
{
  const w = boot(), L = w.L, roll = windowOf(w);
  assert.equal(L.may('message'), true, 'пусто — показать можно');
  L.show('roll', {el: roll.box, card: roll.card, label: 'проверка концентрации'});
  assert.equal(L.may('message'), false, 'бросок открыт — тайное послание ждёт');
  assert.equal(L.may('scene'), false, 'бросок открыт — заставка ждёт');
  assert.equal(L.may('notice'), false, 'бросок открыт — итог повышения ждёт');
  assert.equal(L.may('roll'), true, 'следующий бросок можно показать в том же окне');
  assert.equal(L.top(), 'roll');
  assert.equal(L.busy(), true, 'открыто важное окно');
  assert.equal(w.body.classList.contains('ly-modal'), true, 'body.ly-modal — туториал и подсказки уступают место');
  assert.ok(w.events.includes('layers:change'), 'событие layers:change для туториала');
  L.hide('roll');
  assert.equal(L.may('message'), true, 'бросок закрыт — послание можно показать');
  w.flush();
  assert.ok(w.events.includes('layers:free'), 'после закрытия ждущие получают layers:free');
  assert.equal(w.body.classList.contains('ly-modal'), false);
}

/* ---------- «Ваш ход!» + тайное послание: послание уступает место и возвращается само, его время не идёт ---------- */
{
  const w = boot(), L = w.L, msg = windowOf(w), roll = windowOf(w);
  let away = 0, back = 0;
  L.show('message', {el: msg.box, card: msg.card, yield: () => { away++; msg.box.hidden = true; }, resume: () => { back++; msg.box.hidden = false; }});
  assert.equal(L.may('roll'), true, 'бросок важнее послания');
  L.show('roll', {el: roll.box, card: roll.card, label: '«Ваш ход!»'});
  assert.equal(away, 1, 'послание уступило место');
  assert.equal(L.isHeld('message'), true, 'послание ждёт возврата');
  assert.equal(L.isOpen('message'), false);
  assert.equal(L.waitText(L.waiting(), 'roll'), 'Ждёт своей очереди: тайное послание', 'в окне хода видно, что ждёт послание');
  L.hide('roll'); w.flush();
  assert.equal(back, 1, 'после хода послание вернулось само');
  assert.equal(L.top(), 'message');
}

/* ---------- концентрация во время показа материала: материал сворачивается в значок и возвращается ---------- */
{
  const w = boot(), L = w.L, ho = windowOf(w), roll = windowOf(w);
  let mini = 0, back = 0;
  const hoLayer = {el: ho.box, card: ho.card, label: 'материал', yield: () => { mini++; ho.box.hidden = true; }, resume: () => { back++; ho.box.hidden = false; }};
  assert.equal(L.want('handout', hoLayer), true, 'материал показан сразу');
  L.show('roll', {el: roll.box, card: roll.card, label: 'проверка концентрации'});
  assert.equal(mini, 1, 'материал свернулся');
  L.hide('roll'); w.flush();
  assert.equal(back, 1, 'материал вернулся после ответа');
  // материал пришёл, когда открыт бросок: сразу ждёт значком
  L.show('roll', {el: roll.box, card: roll.card});
  ho.box.hidden = false;
  assert.equal(L.want('handout', hoLayer), false, 'бросок открыт — материал ждёт');
  assert.equal(L.isHeld('handout'), true);
  L.hide('roll'); w.flush();
  assert.equal(back, 2, 'и показался сам, когда окно закрыли');
}

/* ---------- тайное послание важнее материала, материал — важнее итога повышения ---------- */
{
  const w = boot(), L = w.L, ho = windowOf(w), msg = windowOf(w), nt = windowOf(w);
  let hoBack = 0;
  L.show('handout', {el: ho.box, card: ho.card, yield: () => { ho.box.hidden = true; }, resume: () => { hoBack++; ho.box.hidden = false; }});
  assert.equal(L.may('message'), true, 'послание вытесняет материал');
  assert.equal(L.may('notice'), false, 'итог повышения ждёт материал');
  L.show('message', {el: msg.box, card: msg.card});
  // пока открыто послание, уведомление ждёт; материал (уступивший) вернётся раньше уведомления
  let noticeTried = null;
  w.handlers['layers:free'] = [() => { noticeTried = L.may('notice'); }];
  L.hide('message'); w.flush();
  assert.equal(noticeTried, false, 'на «освободилось» уведомление не опережает уступивший материал');
  assert.equal(hoBack, 1, 'материал вернулся первым');
  assert.equal(L.top(), 'handout');
}

/* ---------- заставка короткая: её не обрывают, окна ждут, пока доиграет ---------- */
{
  const w = boot(), L = w.L, sc = w.el('div');
  L.show('scene', {el: sc, hold: true});
  assert.equal(L.may('roll'), false, 'идёт заставка — бросок ждёт её конца');
  assert.equal(L.may('message'), false);
  sc.remove();                              // заставка убрала себя сама
  w.tick();                                 // менеджер заметил
  assert.equal(L.may('roll'), true, 'исчезнувшее окно считается закрытым');
  w.flush();
  assert.ok(w.events.includes('layers:free'));
}

/* ---------- окно убрали, не сказав менеджеру: оно не держит очередь ---------- */
{
  const w = boot(), L = w.L, box = windowOf(w);
  L.show('notice', {el: box.box, card: box.card});
  assert.equal(L.may('deal'), false);
  box.box.hidden = true;                    // «Позже» спрятало окно
  assert.equal(L.may('deal'), true, 'скрытое окно не мешает');
  w.tick();
  assert.equal(L.top(), null);
}

/* ---------- строка «Ещё N ждут» внизу открытого окна ---------- */
{
  const w = boot(), L = w.L, roll = windowOf(w);
  L.show('roll', {el: roll.box, card: roll.card});
  L.wait('notice', 'итог повышения');
  L.wait('message', 'тайное послание');
  L.wait('roll', 'проверка концентрации');           // тот же вид, что открыт, — не считается
  const line = roll.card.querySelector('.ly-wait');
  assert.ok(line, 'строка ожидания добавлена в окно');
  assert.equal(line.textContent, 'Ещё 2 ждут: тайное послание, итог повышения', 'от главного к менее важному');
  w.now += 6000; w.tick();                           // ожидающие больше не подтверждаются — забываются
  assert.equal(roll.card.querySelector('.ly-wait'), null, 'устаревшая строка убрана');
  assert.equal(L.waitText([{kind: 'handout', label: 'материал'}], 'roll'), 'Ждёт своей очереди: материал');
}

/* ---------- своя проверка (#roll-modal) и чужой <dialog>: всё новое ждёт ---------- */
{
  const w = boot(), L = w.L;
  w.ids['roll-modal'] = w.el('div');
  assert.equal(L.may('roll'), false, 'человек сам открыл проверку — окно броска ждёт');
  assert.equal(L.may('message'), false);
  assert.equal(L.busy(), true);
  w.ids['roll-modal'].hidden = true;
  assert.equal(L.may('roll'), true);
  const d = w.el('dialog', {modal: true}); d.open = true; w.dialogs.push(d);
  assert.equal(L.dialog(), d, 'открыт диалог человека');
  d.setAttribute('data-layer', 'deal');
  assert.equal(L.dialog(), null, 'диалог дележа — свой слой, не «чужой»');
}

/* ---------- вступление сессии: послания и материалы ждут, заставки идут ---------- */
{
  const w = boot(), L = w.L;
  w.intro = w.el('div');
  assert.equal(L.may('message'), false, 'идёт вступление — тайное послание ждёт');
  assert.equal(L.may('handout'), false);
  assert.equal(L.may('scene'), true, 'заставка «Сессия N» внутри вступления идёт');
  assert.equal(L.may('roll'), true);
}

/* ---------- делёж добычи уступает место заставке и возвращается ---------- */
{
  const w = boot(), L = w.L, dlg = w.el('dialog');
  dlg.open = true;
  let closed = 0, reopened = 0;
  L.show('deal', {el: dlg, card: dlg, yield: () => { closed++; dlg.open = false; }, resume: () => { reopened++; dlg.open = true; }});
  assert.equal(L.may('scene'), true, 'заставка важнее дележа');
  const sc = w.el('div');
  L.show('scene', {el: sc, hold: true});
  assert.equal(closed, 1, 'ведомость закрылась на время заставки');
  L.hide('scene'); w.flush();
  assert.equal(reopened, 1, 'и открылась снова');
}

/* ---------- подсказки «?» закрываются, когда открывается важное окно ---------- */
{
  const w = boot(), L = w.L, roll = windowOf(w), q = w.el('button'), pop = w.el('div');
  pop.previousElementSibling = q; w.helps.push(pop);
  L.show('roll', {el: roll.box, card: roll.card});
  assert.equal(pop.hidden, true, 'подсказка «?» убрана');
  assert.equal(q.getAttribute('aria-expanded'), 'false');
  const inside = w.el('div'); roll.box.appendChild(inside); w.helps.push(inside);
  L.show('roll', {el: roll.box, card: roll.card});
  assert.equal(inside.hidden, false, 'подсказка внутри самого окна остаётся');
}

/* ---------- набор текста: заставка не перебивает ввод ---------- */
{
  const w = boot(), L = w.L, box = w.el('div');
  w.active = w.el('input', {type: 'text', value: 'Иду к двери'});
  assert.equal(L.typing(), true, 'в поле есть текст — человек пишет');
  w.active = w.el('input', {type: 'checkbox', value: 'on'});
  assert.equal(L.typing(), false, 'галочка — не ввод');
  const inner = w.el('input', {type: 'number', value: '14'}); box.appendChild(inner); w.active = inner;
  assert.equal(L.typing(box), false, 'поле внутри самого окна не мешает');
  w.active = w.el('textarea', {value: ''});
  assert.equal(L.typing(), false, 'пустое поле в фокусе, клавиш давно не нажимали — не мешает');
}

/* ---------- тосты: одна колонка, не больше трёх, одинаковые склеены, остальные — «и ещё N» ---------- */
{
  const {L} = boot();
  assert.equal(L.toastKey('t', 'Мастер изменил хиты: 12 → 8'), L.toastKey('t', 'Мастер изменил хиты: 8 → 5'), 'числа не мешают склейке');
  assert.equal(L.toastKey('t', 'Торин: хиты 12 → 8 ×2'), L.toastKey('t', 'Торин: хиты 7 → 3'), 'счётчик «×2» не входит в ключ');
  assert.notEqual(L.toastKey('t', 'Торин: портрет обновлён'), L.toastKey('t', 'Торин: портрет удалён'));
  const keys = ['a', 'b', 'c', 'd', 'e'].map(k => ({key: k}));
  let plan = L.toastPlan(keys, 3, false);
  assert.deepEqual(Object.keys(plan.lead).map(Number), [2, 3, 4], 'видны три новых');
  assert.equal(plan.more, 2, '«и ещё 2»');
  assert.deepEqual(Array.from(plan.off), [0, 1]);
  plan = L.toastPlan(keys, 3, true);
  assert.equal(plan.more, 0, 'развёрнуто — видны все');
  // три одинаковых («Мастер изменил хиты») и одно другое
  plan = L.toastPlan([{key: 'hp'}, {key: 'x'}, {key: 'hp'}, {key: 'hp'}], 3, false);
  assert.equal(plan.lead[3], 3, 'самое свежее — «×3»');
  assert.equal(plan.lead[1], 1);
  assert.deepEqual(Array.from(plan.off).sort(), [0, 2], 'старые копии спрятаны');
  assert.equal(plan.more, 0);
  // шесть групп: три видны, остальные — «и ещё», считаются все спрятанные тосты
  plan = L.toastPlan([{key: 'a'}, {key: 'a'}, {key: 'b'}, {key: 'c'}, {key: 'd'}, {key: 'e'}], 3, false);
  assert.equal(plan.more, 3, '«и ещё 3»: два «a» и «b»');
}

/* ---------- окно броска читают первым: уведомления от других ждут, сообщения сайта видны ---------- */
{
  const w = boot(), L = w.L, roll = windowOf(w), msg = windowOf(w), stack = w.el('div');
  const other = w.el('div'), own = w.el('div');
  other.className = 'toast'; own.className = 'fb-toast'; stack.appendChild(other); stack.appendChild(own);
  w.stacks.push(stack);
  L.show('message', {el: msg.box, card: msg.card});
  assert.equal(L.holding(), false, 'тайное послание уведомлений не прячет');
  L.hide('message'); w.flush();
  L.show('roll', {el: roll.box, card: roll.card});
  assert.equal(L.holding(), true, 'открыто окно броска — уведомления ждут');
  assert.equal(stack.classList.contains('ly-hold'), true);
  assert.equal(other.dataset.lyKey, undefined, 'ждущее уведомление места в стопке не занимает');
  assert.ok(own.dataset.lyKey, 'сообщение сайта — на месте');
  assert.ok(!w.events.includes('layers:toasts'));
  L.hide('roll');
  assert.equal(L.holding(), true, 'сразу не выскакивают: следом часто открывается другое окно');
  w.flush();
  assert.equal(L.holding(), false);
  assert.equal(stack.classList.contains('ly-hold'), false, 'окно закрыли — уведомления вышли');
  assert.ok(w.events.includes('layers:toasts'), 'их срок отсчитывается заново (static/live.js)');
  assert.ok(other.dataset.lyKey);
}

console.log('layers.cjs: OK');
