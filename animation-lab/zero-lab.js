/* Репетиция нулевой сессии (zero.html). Сервера нет: состояние ведёт ZeroSim (zero-sim.js), а экран телевизора
   в рамке (zero-screen.html) показывает его настоящими сценами сайта. Здесь — пульт: одна главная кнопка ведёт
   по всей сессии, рядом решения Мастера и шаги каждого игрока. */
(() => {
  'use strict';
  const byId = id => document.getElementById(id);
  const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
  const KEY = 'turntables.zero-rehearsal.v1', TICK = 400;
  const WORD = {class: {many: 'Классы', next: 'Дальше — расы', rule: 'классы'}, race: {many: 'Расы', next: 'Дальше — создание героев', rule: 'расы'}};
  const ORDER = ['class', 'race', 'room', 'cards', 'done'];
  const STEP = {class: 'class', class_open: 'class', race: 'race', race_open: 'race', room: 'room', cards: 'cards', done: 'done'};
  const plural = (n, one, few, many) => (n % 10 === 1 && n % 100 !== 11 ? one : n % 10 >= 2 && n % 10 <= 4 && (n % 100 < 12 || n % 100 > 14) ? few : many);

  /* ---------- правила репетиции: запоминаются на этом устройстве ---------- */
  const rules = {n: 4, cls: 'diff', race: 'diff', heroes: 'mystery', sound: true};
  try { Object.assign(rules, JSON.parse(localStorage.getItem(KEY) || '{}')); } catch { /* по умолчанию */ }
  const keep = () => { try { localStorage.setItem(KEY, JSON.stringify(rules)); } catch { /* не запомнится */ } };
  const CHOICES = {
    count: ['n', [3, 4, 5, 6, 7, 8].map(n => [n, String(n)])],
    'rule-class': ['cls', [['any', 'Могут повторяться'], ['diff', 'Только разные']]],
    'rule-race': ['race', [['any', 'Могут повторяться'], ['diff', 'Только разные']]],
    'rule-heroes': ['heroes', [['open', 'Открыты'], ['mystery', 'Загадка']]]
  };
  for (const [id, [field, list]] of Object.entries(CHOICES)) {
    if (!list.some(([v]) => String(v) === String(rules[field]))) rules[field] = list[0][0];
    byId(id).innerHTML = list.map(([v, text]) => '<label><input type="radio" name="' + id + '" value="' + v + '"' +
      (String(v) === String(rules[field]) ? ' checked' : '') + '><span>' + esc(text) + '</span></label>').join('');
    byId(id).addEventListener('change', e => {
      rules[field] = field === 'n' ? Number(e.target.value) : e.target.value;
      keep();
      restart();
    });
  }

  /* ---------- экран и движок ---------- */
  const frame = byId('screen'), box = byId('screen-box');
  const screen = () => { try { return frame.contentWindow && frame.contentWindow.ZeroScreen; } catch { return null; } };
  let sim = null, shown = '';

  function restart() {
    sim = new ZeroSim({n: rules.n, classRepeat: rules.cls === 'any', raceRepeat: rules.race === 'any', mystery: rules.heroes === 'mystery'});
    const s = screen();
    if (s) s.clear();
    shown = '';
    tick();
  }

  // Экран в рамке — маленький телевизор 1280×720: так его шрифты и раскладка те же, что на настоящем.
  function fitScreen() {
    const full = document.fullscreenElement === box;
    frame.style.transform = full ? '' : 'scale(' + (box.clientWidth / 1280).toFixed(4) + ')';
    box.classList.toggle('is-full', full);
  }
  new ResizeObserver(fitScreen).observe(box);
  document.addEventListener('fullscreenchange', fitScreen);

  /* ---------- что делает главная кнопка ---------- */
  function plan(g) {
    const k = g.kind;
    if (!g.phase) return {text: 'Открыть записки', run: () => sim.gmAct('start'), say: 'Нулевая сессия не начата. На экране — обычный «Отряд», пока пустой.'};
    if (g.phase === 'class' || g.phase === 'race') {
      const lead = WORD[k].many + (g.round > 1 ? ', круг ' + g.round : '') + ': ';
      if (g.need.length) return {text: g.thrown ? 'Остальные бросают записки' : 'Игроки бросают записки', run: () => sim.throwAll(),
                                 say: lead + 'игроки тайно пишут и бросают записки в чашу. Что на них, не видно никому.'};
      return {text: 'Перемешать и раскрыть', run: () => sim.gmAct('shuffle'), say: lead + 'все записки в чаше. Перемешайте её — экран раскроет записки по одной.'};
    }
    if (k) {
      if (g.revealLeft > 0) return {wait: 'Экран раскрывает записки', say: 'Чаша перемешана: записки ложатся на стол и раскрываются по одной. Пока идёт раскрытие, решать нельзя.'};
      if (g.lotLeft > 0) return {wait: 'Экран тянет жребий', say: 'Жребий: одна из совпавших записок получит печать, остальные сгорят.'};
      if (g.clashes.length) {
        const c = g.clashes[0];
        return {wait: 'Решите совпадение', hold: true,
                say: 'Совпали: «' + c.value + '» ×' + c.n + '. В правилах репетиции ' + WORD[k].rule + ' не повторяются — у Мастера три кнопки: перебросить, жребий или принять всё равно.'};
      }
      if (g.need.length) return {text: plural(g.need.length, 'Игрок пишет', 'Игроки пишут', 'Игроки пишут') + ' заново', run: () => sim.throwAll(),
                                 say: 'На столе ' + g.need.length + ' ' + plural(g.need.length, 'пустое место', 'пустых места', 'пустых мест') + ': автор выбирает заново, занятое для него закрыто.'};
      if (!g.allAccepted) return {text: 'Принять все', run: () => sim.gmAct('accept_all'), say: 'Записки раскрыты. Примите их — на каждой встанет печать. Любую можно вернуть автору.'};
      return {text: WORD[k].next, run: () => sim.gmAct('next'), say: 'Все записки приняты.'};
    }
    if (g.phase === 'room') {
      const busy = g.people.filter(p => !['pending', 'approved'].includes(p.seat)).length, wait = g.people.filter(p => p.seat === 'pending').length;
      if (busy) return {text: 'Игроки делают шаг', run: () => sim.workAll(), say: 'Комната создания героев: у каждого игрока своё место, и оно меняется с каждым этапом пути.' +
        (rules.heroes === 'mystery' ? ' При загадке экран называет только этап, без подробностей.' : '')};
      return {text: wait > 1 ? 'Согласовать всех' : 'Согласовать героя', run: () => sim.approveAll(), say: 'Листы у Мастера. Согласуйте героев — когда согласованы все, комната сыграет финал.'};
    }
    if (g.phase === 'cards') return {wait: 'Экран представляет отряд', say: 'Финал комнаты: отряд уходит, комната гаснет, и карточки героев по одной вылетают в «Отряд»' +
      (rules.heroes === 'mystery' ? ' — с «?» вместо героя.' : '.')};
    const hidden = g.heroes.filter(h => h.veiled);
    if (hidden.length) return {text: 'Показать героя столу', run: () => sim.reveal(hidden[0].id),
                               say: 'Нулевая сессия окончена. Герои — загадка: карточка с «?» вылетит из ячейки и перевернётся, когда вы покажете героя или он вступит в бой.'};
    if (!g.late) return {text: 'Впустить опоздавшего', run: () => sim.late(), say: 'Отряд известен столу. Новый герой после нулевой сессии получает свою карточку сразу, как только вы его согласуете.'};
    return {wait: 'Репетиция пройдена', hold: true, say: 'Репетиция пройдена: записки, комната, карточки и раскрытие. «Начать заново» — ещё один прогон, слева можно сменить правила.'};
  }

  /* ---------- пульт Мастера ---------- */
  const btn = (act, text, cls = '', attrs = '') => '<button type="button" class="btn ' + cls + '" data-act="' + act + '"' + attrs + '>' + esc(text) + '</button>';
  const SEAT = {idle: 'ещё не начал', work: 'собирает героя', draft: 'собрал, не отправил', rework: 'переделывает', pending: 'ждёт вашего решения', approved: 'согласован'};

  // три кнопки Мастера на совпадение — те же слова и подсказки, что на странице нулевой сессии
  const three = (c, off = '') => btn('reroll', 'Перебросить', 'btn-ghost', ' title="Весь круг выбирает заново, все игроки"' + off) +
    btn('lot', 'Жребий', 'btn-ghost', ' data-value="' + esc(c.value) + '" title="Одна записка получает печать, остальные сгорают"' + off) +
    btn('force', 'Принять всё равно', 'btn-danger', ' data-value="' + esc(c.value) + '" title="Принять совпавшие записки вопреки правилу"' + off);

  function gmHtml(g) {
    const k = g.kind;
    if (!g.phase) return '<p class="zl-lead">Игроки тайно выберут классы, потом расы, а затем создадут героев.</p><div class="zl-row">' + btn('start', 'Открыть записки') + '</div>';
    if (g.phase === 'class' || g.phase === 'race') {
      return '<p class="zl-eyebrow">' + WORD[k].many + (g.round > 1 ? ' · круг ' + g.round : '') + '</p>' +
        '<p class="zl-lead">В чаше <b>' + g.thrown + '</b> из <b>' + g.total + '</b>.</p>' +
        '<div class="zl-row">' + btn('shuffle', 'Перемешать и раскрыть', '', g.thrown ? '' : ' disabled') + '</div>' +
        (g.thrown && g.need.length ? '<p class="rl-hint">Можно не ждать всех: кто не успел бросить записку, создаст героя позже обычным путём.</p>' : '');
    }
    if (k) {
      const held = g.revealLeft > 0 || g.lotLeft > 0, off = held ? ' disabled' : '';
      const slips = g.table.map(s => {
        const empty = !['thrown', 'accepted'].includes(s.state);
        return '<li class="zl-slip' + (s.clash ? ' is-clash' : '') + (s.state === 'accepted' ? ' is-accepted' : '') + (empty ? ' is-empty' : '') + '">' +
          '<span class="zl-word">' + (empty ? 'ждём новую записку' : esc(s.label)) + '</span>' +
          (s.state === 'accepted' ? '<span class="zl-mark">принята</span>' : s.clash ? '<span class="zl-mark">совпала</span>' : '') +
          (empty ? '' : '<span class="zl-slip-act">' + (s.state === 'thrown' && !s.clash ? btn('accept', 'Принять', 'btn-small', ' data-pos="' + s.pos + '"' + off) : '') +
            btn('return', 'Вернуть', 'btn-small btn-ghost', ' data-pos="' + s.pos + '"' + off) + '</span>') + '</li>';
      }).join('');
      const clashes = g.clashes.map(c => '<div class="zl-clash"><p><b>Совпали: ' + esc(c.value) + ' ×' + c.n + '</b></p><div class="zl-row">' + three(c, off) + '</div></div>').join('');
      const loose = g.table.some(s => s.state === 'thrown' && !s.clash);
      return '<p class="zl-eyebrow">' + WORD[k].many + ' на столе' + (g.round > 1 ? ' · круг ' + g.round : '') + '</p>' +
        (held ? '<p class="rl-hint">' + (g.revealLeft > 0 ? 'Экран раскрывает записки: решения откроются, когда он закончит.' : 'Экран тянет жребий.') + '</p>' : '') +
        '<ul class="zl-slips">' + slips + '</ul>' + clashes +
        '<div class="zl-row">' + (loose ? btn('accept_all', 'Принять все', '', off) : '') + (g.allAccepted ? btn('next', WORD[k].next) : '') + '</div>';
    }
    if (g.phase === 'room' || g.phase === 'cards') {
      const list = g.people.map(p => '<li class="zl-hero' + (p.seat === 'approved' ? ' is-accepted' : '') + '"><span class="zl-word">' + esc(p.name) + '</span>' +
        '<span class="zl-mark">' + SEAT[p.seat] + '</span>' + (p.seat === 'pending' ? '<span class="zl-slip-act">' +
          btn('approve', 'Согласовать', 'btn-small', ' data-uid="' + p.id + '"') + btn('rework', 'На доработку', 'btn-small btn-ghost', ' data-uid="' + p.id + '"') + '</span>' : '') + '</li>').join('');
      return '<p class="zl-eyebrow">' + (g.phase === 'cards' ? 'Отряд представляется' : 'Игроки создают героев') + '</p><ul class="zl-slips">' + list + '</ul>' +
        (g.people.some(p => p.seat === 'pending') ? '<div class="zl-row">' + btn('approve_all', 'Согласовать всех') + '</div>' : '') +
        (rules.heroes === 'mystery' ? '<p class="rl-hint">Новые герои — загадка: остальные игроки увидят «?», пока вы не покажете героя столу.</p>' : '');
    }
    const hidden = g.heroes.filter(h => h.veiled);
    const list = g.heroes.map(h => '<li class="zl-hero' + (h.veiled ? '' : ' is-accepted') + '"><span class="zl-word">' + esc(h.name) + '</span>' +
      '<span class="zl-mark">' + esc(h.owner) + ' · ' + (h.veiled ? 'тайна' : 'известен столу') + '</span>' +
      (h.veiled ? '<span class="zl-slip-act">' + btn('reveal', 'Показать столу', 'btn-small', ' data-hero="' + h.id + '"') + '</span>' : '') + '</li>').join('');
    return '<p class="zl-eyebrow">Отряд</p><ul class="zl-slips">' + list + '</ul><div class="zl-row">' +
      (hidden.length ? btn('fight', 'Начать бой', 'btn-ghost', ' title="В бой вступают двое тайных героев: бой раскроет только их"') : '') +
      (g.late ? '' : btn('late', 'Впустить опоздавшего', 'btn-ghost')) + '</div>' +
      (hidden.length ? '<p class="rl-hint">Бой раскрывает только своих участников. Спрятать героя обратно нельзя.</p>' : '');
  }

  /* ---------- игроки ---------- */
  function playersHtml(g) {
    const k = g.kind, slips = !!k, room = g.phase === 'room';
    const rows = g.people.map((p, i) => {
      let state = '', act = '';
      if (slips) {
        const needs = g.need.includes(p.id), open = g.phase.endsWith('_open');
        state = needs ? (open ? 'пишет заново' : g.round > 1 ? 'пишет заново' : 'выбирает') : open ? 'записка на столе' : 'записка в чаше';
        if (needs) act = btn('throw', 'Бросить записку', 'btn-small', ' data-uid="' + p.id + '"' + (g.lotLeft > 0 ? ' disabled' : ''));
      } else if (room) {
        state = p.step || 'герой согласован';
        if (!['pending', 'approved'].includes(p.seat)) act = btn('work', p.seat === 'draft' || p.seat === 'rework' ? 'Отправить Мастеру' : 'Шаг дальше', 'btn-small', ' data-uid="' + p.id + '"');
      } else if (g.phase) state = 'герой в отряде';
      else state = 'ждёт начала';
      return '<li class="zl-player"><span class="zl-seat">' + (i + 1) + '</span>' +
        '<span class="zl-word">' + esc(p.name) + '</span><span class="zl-mark">' + esc(state) + '</span>' + (act ? '<span class="zl-slip-act">' + act + '</span>' : '') + '</li>';
    }).join('');
    const all = slips && g.need.length > 1 && g.lotLeft <= 0 ? btn('throw_all', 'Все бросают записки', 'btn-ghost btn-small') :
      room && g.people.filter(p => !['pending', 'approved'].includes(p.seat)).length > 1 ? btn('work_all', 'Все делают шаг', 'btn-ghost btn-small') : '';
    return '<ul class="zl-slips">' + rows + '</ul>' + (all ? '<div class="zl-row">' + all + '</div>' : '');
  }

  /* ---------- отрисовка ---------- */
  function tally(g) {
    const out = {class: '', race: '', room: '', done: ''};
    if (g.kind) out[g.kind] = g.thrown + '/' + g.total;
    if (g.phase === 'room') out.room = g.people.filter(p => p.seat === 'approved').length + '/' + g.total;
    if (g.phase === 'done') out.done = g.heroes.filter(h => !h.veiled).length + '/' + g.heroes.length;
    return out;
  }

  let todo = null;
  function render(g) {
    const now = ORDER.indexOf(STEP[g.phase] || ''), counts = tally(g);
    for (const li of byId('phases').children) {
      const i = ORDER.indexOf(li.dataset.phase);
      li.dataset.state = now < 0 || i > now ? 'next' : i < now ? 'done' : 'now';
      const b = li.querySelector('[data-tally]');
      if (b) b.textContent = counts[b.dataset.tally] || '';
    }
    todo = plan(g);
    byId('step-text').textContent = todo.text || todo.wait + (todo.hold ? '' : '…');
    byId('step').disabled = !todo.run;
    const clash = todo.hold && g.clashes.length ? g.clashes[0] : null;          // решение за Мастером: кнопки — прямо под экраном
    byId('step').hidden = !!clash;
    byId('choice').hidden = !clash;
    byId('choice').innerHTML = clash ? three(clash) : '';
    byId('status').textContent = todo.say;
    byId('gm').innerHTML = gmHtml(g);
    byId('players').innerHTML = playersHtml(g);
  }

  function tick() {
    if (!sim) return;
    const s = screen();
    if (s) s.update({title: sim.opts.title, tv: sim.tv(), cards: sim.cards(), party: sim.party()});
    const g = sim.gm();
    // перерисовываем пульт только когда изменилось то, что на нём написано (секунды ожидания — нет)
    const key = JSON.stringify([sim.rev, g.phase, g.revealLeft > 0, g.lotLeft > 0, g.cardsLeft > 0, g.need]);
    if (key === shown) return;
    const held = document.activeElement && document.activeElement.closest && document.activeElement.closest('#gm, #players, #choice');
    shown = key;
    render(g);
    if (held) (byId('step').hidden ? byId('choice').querySelector('.btn') : byId('step')).focus({preventScroll: true});     // прежняя кнопка исчезла вместе с шагом
  }

  /* ---------- нажатия ---------- */
  function done(result) {
    if (result && !result.ok) byId('status').textContent = result.error;
    else { shown = ''; tick(); }
  }
  function unlock() { const s = screen(); if (s) s.sound(byId('sound').checked); }

  byId('step').addEventListener('click', () => { unlock(); if (todo && todo.run) done(todo.run()); });
  byId('reset').addEventListener('click', () => { unlock(); restart(); });
  byId('full').addEventListener('click', async () => {
    unlock();
    try { await box.requestFullscreen(); } catch { byId('status').textContent = 'Браузер не дал развернуть экран.'; }
  });
  byId('sound').checked = rules.sound !== false;
  byId('sound').addEventListener('change', () => { rules.sound = byId('sound').checked; keep(); unlock(); });

  document.querySelector('.rl-main').addEventListener('click', e => {
    const b = e.target.closest('[data-act]');
    if (!b || b.disabled) return;
    unlock();
    const d = b.dataset, act = d.act, uid = Number(d.uid);
    if (act === 'throw') return done(sim.throwSlip(uid));
    if (act === 'throw_all') return done(sim.throwAll());
    if (act === 'work') return done(sim.work(uid));
    if (act === 'work_all') return done(sim.workAll());
    if (act === 'approve') return done(sim.approve(uid));
    if (act === 'approve_all') return done(sim.approveAll());
    if (act === 'rework') return done(sim.rework(uid));
    if (act === 'reveal') return done(sim.reveal(Number(d.hero)));
    if (act === 'fight') return done(sim.fight(sim.heroes.filter(h => h.veiled).slice(0, 2).map(h => h.id)));
    if (act === 'late') return done(sim.late());
    if (act === 'accept' || act === 'return') return done(sim.gmAct(act, Number(d.pos)));
    done(sim.gmAct(act, d.value));
  });

  frame.addEventListener('load', () => { shown = ''; restart(); });
  restart();
  setInterval(tick, TICK);
  window.ZeroLab = {get sim() { return sim; }, rules, restart};          // для проверки в браузере (tests, снимки)
})();
