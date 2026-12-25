/* Репетиция нулевой сессии (zero.html). Сервера нет: состояние ведёт ZeroSim (zero-sim.js), а экран телевизора
   в рамке (zero-screen.html) показывает его настоящими сценами сайта. Здесь — пульт: одна главная кнопка ведёт
   по всей сессии, рядом решения Мастера и шаги каждого игрока. Справа — планшет одного игрока: настоящая страница
   нулевой сессии (zero-tablet.html), за него выбирают на ней. Шаги хода — кнопки: репетиция начинается с любого.
   Скорость (zero-clock.js) ускоряет движок и экран вместе. */
(() => {
  'use strict';
  const byId = id => document.getElementById(id);
  const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
  const KEY = 'turntables.zero-rehearsal.v1', SPEED_KEY = 'turntables.zero-lab.speed', TICK = 400;
  const SPEEDS = [.5, .75, 1, 1.5, 2, 3, 4];
  const OPTIONS = (window.LAB_UI || {}).zero_options || null;       // классы и расы сайта (zero_flow.options())
  const KIND_WORD = {class: 'класс', race: 'расу'};
  const WORD = {class: {many: 'Классы', next: 'Дальше — расы', rule: 'классы'}, race: {many: 'Расы', next: 'Дальше — создание героев', rule: 'расы'}};
  const ORDER = ['class', 'race', 'room', 'cards', 'done'];
  const STEP = {class: 'class', class_open: 'class', race: 'race', race_open: 'race', room: 'room', cards: 'cards', done: 'done'};
  const plural = (n, one, few, many) => (n % 10 === 1 && n % 100 !== 11 ? one : n % 10 >= 2 && n % 10 <= 4 && (n % 100 < 12 || n % 100 > 14) ? few : many);

  /* ---------- правила репетиции: запоминаются на этом устройстве ---------- */
  const rules = {n: 4, cls: 'diff', race: 'diff', heroes: 'mystery', vessel: 'mimic', back: 'moons', sound: true, tablet: 0};
  try { Object.assign(rules, JSON.parse(localStorage.getItem(KEY) || '{}')); } catch { /* по умолчанию */ }
  const keep = () => { try { localStorage.setItem(KEY, JSON.stringify(rules)); } catch { /* не запомнится */ } };
  const CHOICES = {
    count: ['n', [3, 4, 5, 6, 7, 8].map(n => [n, String(n)])],
    'rule-class': ['cls', [['any', 'Могут повторяться'], ['diff', 'Только разные']]],
    'rule-race': ['race', [['any', 'Могут повторяться'], ['diff', 'Только разные']]],
    'rule-heroes': ['heroes', [['open', 'Открыты'], ['mystery', 'Загадка']]],
    'look-vessel': ['vessel', [['bowl', 'Чаша'], ['mimic', 'Мимик'], ['well', 'Колодец'], ['fire', 'Костёр'], ['ravens', 'Вороны']]],
    'look-back': ['back', [['lattice', 'Решётка'], ['moons', 'Луны'], ['rose', 'Роза'], ['compass', 'Компас'], ['sand', 'Песок'], ['eye', 'Око'], ['tree', 'Древо']]]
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
  const tab = () => (sim && sim.people[rules.tablet] ? rules.tablet : -1);      // игрок на планшете; -1 — планшет выключен

  function restart() {
    sim = new ZeroSim({n: rules.n, classRepeat: rules.cls === 'any', raceRepeat: rules.race === 'any', mystery: rules.heroes === 'mystery',
                       vessel: rules.vessel, back: rules.back, options: OPTIONS, now: LabClock.now});
    fresh();
  }
  // экран и планшет — с чистого листа: сцены прошлого прогона сняты, страница игрока открыта заново
  function fresh() {
    const s = screen();
    if (s) s.clear();
    openTablet();
    shown = '';
    tick();
  }
  /** Начать с шага хода: записки прошлых шагов разобраны сами, без сцен на экране. */
  function jump(stage) {
    if (!sim) return;
    const r = sim.jump(stage);
    if (!r.ok) { byId('status').textContent = r.error; return; }
    fresh();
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
    const k = g.kind, me = tab(), who = me >= 0 ? sim.people[me].name : '';
    const others = g.need.filter(id => id !== me), mine = me >= 0 && g.need.includes(me);
    const onTablet = {wait: 'Ждём ' + (k === 'class' ? 'класс' : 'расу') + ' с планшета', hold: true,
                      say: who + ' пишет ' + KIND_WORD[k] + ' на планшете справа. Бросить записку за него можно и в списке игроков.'};
    if (!g.phase) return {text: 'Открыть записки', run: () => sim.gmAct('start'), say: 'Нулевая сессия не начата. На экране — обычный «Отряд», пока пустой.'};
    if (g.phase === 'class' || g.phase === 'race') {
      const lead = WORD[k].many + (g.round > 1 ? ', круг ' + g.round : '') + ': ';
      if (others.length) return {text: g.thrown || mine ? 'Остальные бросают записки' : 'Игроки бросают записки', run: () => sim.throwAll(me),
                                 say: lead + 'игроки тайно пишут и бросают записки. Что на них, не видно никому.' + (mine ? ' ' + who + ' выбирает на планшете.' : '')};
      if (mine) return Object.assign({}, onTablet, {say: lead + onTablet.say});
      return {text: 'Перемешать и раскрыть', run: () => sim.gmAct('shuffle'), say: lead + 'все записки брошены. Перемешайте их — экран раскроет записки по одной.'};
    }
    if (k) {
      if (g.revealLeft > 0) return {wait: 'Экран раскрывает записки', say: 'Записки перемешаны: они ложатся на стол и раскрываются по одной. Пока идёт раскрытие, решать нельзя.'};
      if (g.lotLeft > 0) return {wait: 'Экран тянет жребий', say: 'Жребий: одна из совпавших записок получит печать, остальные сгорят.'};
      if (g.clashes.length) {
        const c = g.clashes[0];
        return {wait: 'Решите совпадение', hold: true,
                say: 'Совпали: «' + c.value + '» ×' + c.n + '. В правилах репетиции ' + WORD[k].rule + ' не повторяются — у Мастера три кнопки: перебросить, жребий или принять всё равно.'};
      }
      if (g.fold) {       // складывают все за столом: новые записки лягут, когда сложат все
        const left = others.length + g.toFold.filter(id => id !== me).length, mineToo = me >= 0 && (mine || g.toFold.includes(me));
        const say = 'Все складывают записки заново: сложили ' + g.fold.done + ' из ' + g.fold.total + '. Кто проиграл, выбирает новую, остальные складывают свою же — ' +
          'одним нажатием. Новые записки лягут на стол, только когда сложат все: по одному выбирающему за столом не понять, чья записка упала.';
        if (left) return {text: 'Все складывают записки', run: () => sim.throwAll(me), say: say + (mineToo ? ' ' + who + ' складывает на планшете.' : '')};
        return {wait: 'Ждём записку с планшета', hold: true, say: say + ' ' + who + ' складывает на планшете справа. Сложить за него можно и в списке игроков.'};
      }
      const holes = 'На столе ' + g.need.length + ' ' + plural(g.need.length, 'пустое место', 'пустых места', 'пустых мест') + ': автор выбирает заново, занятое для него закрыто.';
      if (others.length) return {text: plural(others.length, 'Игрок пишет', 'Игроки пишут', 'Игроки пишут') + ' заново', run: () => sim.throwAll(me), say: holes};
      if (mine) return Object.assign({}, onTablet, {say: holes + ' ' + onTablet.say});
      if (!g.allAccepted) return {text: 'Принять все', run: () => sim.gmAct('accept_all'), say: 'Записки раскрыты. Примите их — на каждой встанет печать. Любую можно вернуть автору.'};
      return {text: WORD[k].next, run: () => sim.gmAct('next'), say: 'Все записки приняты.'};
    }
    if (g.phase === 'room') {
      const free = p => !['pending', 'approved'].includes(p.seat), wait = g.people.filter(p => p.seat === 'pending').length;
      const busy = g.people.filter(p => free(p) && p.id !== me).length, mineBusy = me >= 0 && free(g.people[me]);
      if (busy) return {text: 'Игроки делают шаг', run: () => sim.workAll(me), say: 'Комната создания героев: у каждого игрока своё место, и оно меняется с каждым этапом пути.' +
        (rules.heroes === 'mystery' ? ' При загадке экран называет только этап, без подробностей.' : '') + (mineBusy ? ' ' + who + ' идёт сам — на планшете.' : '')};
      if (mineBusy && !wait) return {wait: 'Ждём героя с планшета', hold: true,
        say: who + ' собирает героя на планшете: каждое нажатие на плюс или «Продолжить героя» — следующий этап пути, потом «Открыть героя» отправляет лист Мастеру.'};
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
        '<p class="zl-lead">' + ZeroWords.count({vessel: rules.vessel, thrown: g.thrown, total: g.total}) + '.</p>' +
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
        (g.fold ? '<p class="rl-hint">Все складывают записки заново: сложили <b>' + g.fold.done + '</b> из ' + g.fold.total + '. Новые записки лягут на стол, когда сложат все.</p>' +
          (g.fold.ready && g.fold.done < g.fold.total ? '<div class="zl-row">' + btn('land', 'Не ждать: выложить', 'btn-ghost btn-small', ' title="Сложенные записки лягут сейчас: кто-то отошёл от стола"') + '</div>' : '') : '') +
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
  /** Что игрок напишет: список слов сайта; первое — «своё» (как задумано у вымышленного игрока), закрытое — серое. */
  function pickHtml(k, p) {
    const want = sim.picks[k][p.id] || '', no = sim.blockedWhy(k, p.id), own = sim.wish(k, sim.people[p.id], sim.slipOf(k, p.id), true);
    const opts = sim.choices(k).map(w => {
      const why = no.get(w.split(' (')[0]);
      return '<option value="' + esc(w) + '"' + (w === want ? ' selected' : '') + (why ? ' disabled' : '') + '>' + esc(w) + (why ? ' — ' + why : '') + '</option>';
    }).join('');
    return '<label class="zl-pick"><span>Напишет</span><select data-pick="' + p.id + '" aria-label="Что напишет ' + esc(p.name) + '">' +
      '<option value=""' + (want ? '' : ' selected') + '>своё: ' + esc(own) + '</option>' + opts + '</select></label>';
  }

  function playersHtml(g) {
    const k = g.kind, slips = !!k, room = g.phase === 'room', me = tab();
    const rows = g.people.map((p, i) => {
      let state = '', act = '', pick = '';
      if (slips) {
        const needs = g.need.includes(p.id), open = g.phase.endsWith('_open'), folds = g.toFold.includes(p.id), folded = !!g.fold && g.folded.includes(p.id);
        state = needs ? (open ? 'пишет заново' : g.round > 1 ? 'пишет заново' : 'выбирает') : folds ? 'складывает записку' : folded ? 'записка сложена' :
          open ? 'записка на столе' : 'записка брошена';
        if (needs) {
          act = btn('throw', g.fold ? 'Сложить новую' : 'Бросить записку', 'btn-small', ' data-uid="' + p.id + '"' + (g.lotLeft > 0 ? ' disabled' : ''));
          pick = pickHtml(k, p);
        } else if (folds) act = btn('fold', 'Сложить записку', 'btn-small', ' data-uid="' + p.id + '" title="Свою же записку: выбор остаётся"');
        else if (!open && sim.slipOf(k, p.id)) act = btn('take', 'Достать', 'btn-small btn-ghost', ' data-uid="' + p.id + '" title="Достать записку и переписать"');
      } else if (room) {
        state = p.step || 'герой согласован';
        if (!['pending', 'approved'].includes(p.seat)) act = btn('work', p.seat === 'draft' || p.seat === 'rework' ? 'Отправить Мастеру' : 'Шаг дальше', 'btn-small', ' data-uid="' + p.id + '"');
      } else if (g.phase) state = 'герой в отряде';
      else state = 'ждёт начала';
      return '<li class="zl-player' + (p.id === me ? ' is-tablet' : '') + '"><span class="zl-seat">' + (i + 1) + '</span>' +
        '<span class="zl-word">' + esc(p.name) + '</span>' + (p.id === me ? '<span class="zl-tag">планшет</span>' : '') +
        '<span class="zl-mark">' + esc(state) + '</span>' + (act ? '<span class="zl-slip-act">' + act + '</span>' : '') + pick + '</li>';
    }).join('');
    const all = slips && g.need.length + g.toFold.length > 1 && g.lotLeft <= 0 ?
      btn('throw_all', g.fold ? 'Все складывают записки' : 'Все бросают записки', 'btn-ghost btn-small', ' title="Все, кто пишет, — и игрок с планшета"') :
      room && g.people.filter(p => !['pending', 'approved'].includes(p.seat)).length > 1 ? btn('work_all', 'Все делают шаг', 'btn-ghost btn-small', ' title="Все, кто собирает героя, — и игрок с планшета"') : '';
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
    const key = JSON.stringify([sim.rev, g.phase, g.revealLeft > 0, g.lotLeft > 0, g.cardsLeft > 0, g.need, sim.picks, rules.tablet]);
    if (key === shown) return;
    const held = document.activeElement && document.activeElement.closest && document.activeElement.closest('#gm, #players, #choice');
    if (held && held.closest('#players') && document.activeElement.matches('select')) return;     // список открыт: дорисуем, когда выберут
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
    if (act === 'take') return done(sim.takeSlip(uid));
    if (act === 'fold') return done(sim.foldSlip(uid));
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

  // выбор за игрока: что он напишет на записке этого круга
  byId('players').addEventListener('change', e => {
    const sel = e.target.closest('[data-pick]');
    if (!sel || !sim || !sim.kind()) return;
    const r = sim.pick(Number(sel.dataset.pick), sim.kind(), sel.value);
    sel.blur();
    done(r);
  });

  // шаги хода: репетиция начинается с выбранного
  byId('phases').addEventListener('click', e => {
    const b = e.target.closest('[data-go]');
    if (!b) return;
    unlock();
    jump(b.dataset.go);
  });

  /* ---------- скорость: движок и экран — по одним часам ---------- */
  function speed(k) {
    LabClock.set(k);
    try { if (frame.contentWindow && frame.contentWindow.LabClock) frame.contentWindow.LabClock.set(k); } catch { /* экран ещё грузится */ }
  }
  function showSpeed() {
    const k = SPEEDS[byId('speed').value], text = String(k).replace('.', ',') + '×';
    byId('speed-out').value = text;
    byId('speed').setAttribute('aria-valuetext', text);
    speed(k);
  }
  try {
    const kept = SPEEDS.indexOf(Number(localStorage.getItem(SPEED_KEY)));
    if (kept >= 0) byId('speed').value = kept;
  } catch { /* обычная скорость */ }
  showSpeed();
  byId('speed').addEventListener('input', () => {
    showSpeed();
    try { localStorage.setItem(SPEED_KEY, String(SPEEDS[byId('speed').value])); } catch { /* не запомнится */ }
  });

  /* ---------- планшет игрока: настоящая страница нулевой сессии в рамке телефона ---------- */
  const tablet = byId('tablet'), device = byId('device'), who = byId('tablet-who');
  new ResizeObserver(() => device.style.setProperty('--k', (device.clientWidth / 375).toFixed(4))).observe(device);
  function fillWho() {
    who.innerHTML = Array.from({length: rules.n}, (_, i) => '<option value="' + i + '">' + esc(ZeroSim.CAST[i].name) + '</option>').join('') +
      '<option value="-1">Без планшета</option>';
    if (rules.tablet >= rules.n) rules.tablet = 0;
    who.value = String(rules.tablet);
  }
  function openTablet() {
    fillWho();
    const off = tab() < 0;
    tablet.hidden = off;
    byId('tablet-rest').hidden = !off;
    tablet.src = off ? 'about:blank' : 'zero-tablet.html?uid=' + rules.tablet;
  }
  who.addEventListener('change', () => { rules.tablet = Number(who.value); keep(); openTablet(); shown = ''; tick(); });

  // что приходит с планшета: записка (как POST /zero/slip) и шаги героя вместо конструктора
  function fromTablet(uid, form) {
    if (!sim) return {ok: false, error: 'Репетиция закрыта.'};
    const kind = sim.kind();
    let r;
    if (form.action === 'take') r = sim.takeSlip(uid);
    else if (form.action === 'fold') r = sim.foldSlip(uid);
    else if (!kind) r = {ok: false, error: 'Сейчас записки не принимаются.'};
    else {
      const label = sim.labelOf(kind, form.value || '', form.sub || '');
      r = label ? sim.throwSlip(uid, label) : {ok: false, error: 'Такой записки не бывает: выберите ' + (kind === 'class' ? 'класс' : 'расу и её разновидность') + '.'};
    }
    if (r.ok) { unlock(); shown = ''; tick(); }
    return r;
  }
  function heroStep(uid, href) {
    if (!sim) return {ok: false, error: 'Репетиция закрыта.'};
    const seat = sim.seats[uid] && sim.seats[uid].state;
    if (href === 'lab:site') return {ok: true, say: 'На сайте здесь — все страницы. В репетиции планшет остаётся на нулевой сессии.'};
    if (href === 'lab:sheet' && seat !== 'draft') return {ok: true, say: 'На сайте здесь открывается лист героя. В репетиции листа нет.'};
    const r = sim.work(uid);
    if (r.ok) { shown = ''; tick(); }
    const now = sim.seats[uid].state, at = sim.seats[uid].at;
    return r.ok ? {ok: true, say: now === 'pending' ? 'Лист отправлен Мастеру.' : now === 'draft' ? 'Герой собран: осталось открыть лист и отправить Мастеру.' :
      'На сайте здесь конструктор героя. В репетиции — этап «' + ZeroSim.STAGES[at] + '».'} : r;
  }

  frame.addEventListener('load', () => { speed(LabClock.speed()); shown = ''; restart(); });
  restart();
  setInterval(tick, TICK);
  window.ZeroLab = {get sim() { return sim; }, rules, restart, jump, options: OPTIONS, tablet: fromTablet, hero: heroStep};      // планшет и проверки в браузере
})();
