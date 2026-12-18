/* Репетиция нулевой сессии: то, что сервер отдаёт телевизору, — только на вымышленных игроках и без сервера.
   tv()    повторяет turntables/zero_flow.py → tv_state и room_state (записки, комната);
   cards() повторяет turntables/hero_cards.py → tv (колода финала, новый герой, раскрытие);
   party() — строка отряда, как в templates/_tv_body.html.
   Решения Мастера — те же, что в zero_gm: start, shuffle, accept, accept_all, return, reroll, lot, force, next, reset.
   Сцены берут это состояние как настоящее (static/zero-scene.js, zero-room.js, hero-cards.js), поэтому формы ответов
   сверяет tests/test_zero_lab.py. Работает и в браузере (window.ZeroSim), и в Node (module.exports). */
(function (root, make) {
  if (typeof module === 'object' && module.exports) module.exports = make();
  else root.ZeroSim = make();
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';
  const STAGES = ['Происхождение', 'Призвание', 'Способности', 'Магия и снаряжение', 'Личность'];
  const STAGE_ICONS = ['world', 'fight', 'dice', 'loot', 'heart'];
  // чем занят игрок на этапе — подписи разделов конструктора (SECTIONS в zero_flow); при загадке экран называет один этап
  const WORK = ['Изучает расу', 'Изучает класс', 'Распределяет характеристики', 'Собирает снаряжение', 'Пишет историю героя'];
  const DIVISIONS = STAGES.length + 1;
  const LAYOUT = {1: [1], 2: [2], 3: [2, 1], 4: [2, 2], 5: [3, 2], 6: [3, 3], 7: [2, 3, 2], 8: [3, 3, 2]};
  const T = {shuffle: 5200, step: 1700, lot: 4200, roomOut: 6400, card: 6500, roomFade: 900, deckTail: 1500, ttl: 90000};
  const ON_TABLE = ['thrown', 'accepted'], OPEN = {class_open: 'class', race_open: 'race'}, SLIP = {class: 'class', class_open: 'class', race: 'race', race_open: 'race'};

  // Вымышленный отряд. Первые записки нарочно совпадают (два воина, два эльфа): так видны три кнопки Мастера.
  // Второе слово — что игрок напишет, если его записку вернули, она сгорела в жребии или круг перебросили.
  const CAST = [
    {name: 'Доброгнев', gender: 'm', cls: ['Воин', 'Паладин'], race: ['Дварф (холмовой)', 'Дварф (горный)'], hero: 'Громобой Каменная Длань'},
    {name: 'Ярослава', gender: 'f', cls: ['Воин', 'Следопыт'], race: ['Эльф (лесной)', 'Полуэльф'], hero: 'Велимудра Затаённая'},
    {name: 'Светозар', gender: 'm', cls: ['Волшебник', 'Чародей'], race: ['Эльф (высший)', 'Гном (лесной)'], hero: 'Тихомир'},
    {name: 'Милорада', gender: 'f', cls: ['Бард', 'Плут'], race: ['Полурослик (легконогий)', 'Человек (вариант)'], hero: 'Лада Полуночница'},
    {name: 'Велимир', gender: 'm', cls: ['Жрец', 'Друид'], race: ['Драконорождённый', 'Полуорк'], hero: 'Ратмир Серый Плащ'},
    {name: 'Забава', gender: 'f', cls: ['Колдун', 'Монах'], race: ['Тифлинг', 'Аасимар'], hero: 'Зоряна'},
    {name: 'Ратибор', gender: 'm', cls: ['Варвар', 'Изобретатель'], race: ['Голиаф', 'Табакси'], hero: 'Буревой Тяжёлый Шаг'},
    {name: 'Любава', gender: 'f', cls: ['Плут', 'Бард'], race: ['Человек (обычный)', 'Кенку'], hero: 'Синица'}
  ];
  const LATE = {name: 'Опоздавший', gender: 'm', hero: 'Горислав Поздний Гость', cls: 'Колдун', race: 'Человек (обычный)'};
  // если оба слова игрока закрыты (заняты или возвращены Мастером), он берёт первое свободное отсюда
  const POOL = {class: ['Бард', 'Варвар', 'Воин', 'Волшебник', 'Друид', 'Жрец', 'Изобретатель', 'Колдун', 'Монах', 'Паладин', 'Плут', 'Следопыт', 'Чародей'],
                race: ['Человек', 'Эльф', 'Дварф', 'Полурослик', 'Гном', 'Полуэльф', 'Полуорк', 'Тифлинг', 'Драконорождённый', 'Аасимар', 'Голиаф', 'Табакси', 'Кенку', 'Фирболг', 'Тритон']};
  const main = label => label.split(' (')[0];      // совпадение рас считается по основной расе, без подрасы
  const SIGN = '<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' +
    '<path d="M14.5 17.5 3 6V3h3l11.5 11.5"/><path d="m13 19 6-6"/><path d="m16 16 4 4"/><path d="m19 21 2-2"/><path d="M14.5 6.5 18 3h3v3l-3.5 3.5"/><path d="m5 14 4 4"/><path d="m7 17-3 3"/><path d="m3 19 2 2"/></svg>';

  function rowsFor(n) {
    if (LAYOUT[n]) return LAYOUT[n].slice();
    if (n <= 0) return [];
    const k = Math.ceil(n / 4), base = Math.floor(n / k), extra = n % k;
    return Array.from({length: k}, (_, i) => base + (i < extra ? 1 : 0));
  }
  // случайность с зерном: порядок карточек при загадке один и тот же при каждом опросе
  function seeded(seed) {
    let s = seed >>> 0 || 1;
    return () => { s ^= s << 13; s >>>= 0; s ^= s >>> 17; s ^= s << 5; s >>>= 0; return s / 4294967296; };
  }
  function shuffled(list, rnd) {
    const a = list.slice();
    for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(rnd() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; }
    return a;
  }

  class ZeroSim {
    /** opts: n — игроков (3–8), classRepeat и raceRepeat — можно ли повторяться, mystery — загадка, title, sign,
        now — часы (мс), rnd — случайность 0…1 (обе подменяют тесты). */
    constructor(opts = {}) {
      this.opts = Object.assign({n: 4, classRepeat: false, raceRepeat: true, mystery: false, title: 'Тени над Невервинтером', sign: SIGN, room: 'masks'}, opts);
      this.opts.n = Math.max(3, Math.min(CAST.length, +this.opts.n || 4));
      this.now = this.opts.now || (() => Date.now());
      this.rnd = this.opts.rnd || Math.random;
      this.reset();
    }

    reset() {
      this.phase = null; this.rev = 0; this.eventN = 0; this.event = null;
      this.people = CAST.slice(0, this.opts.n).map((p, i) => Object.assign({id: i}, p));
      this.slips = {class: [], race: []};
      this.round = {class: 1, race: 1}; this.opened = {}; this.count = {}; this.rules = {};
      this.seats = this.people.map(() => ({at: -1, top: 0, state: 'idle'}));       // at — раздел конструктора, state — что с листом
      this.heroes = []; this.shows = []; this.showId = 0; this.cardsAt = 0; this.started = 0;
      this.run = 'lab' + Math.floor(this.now()).toString(36);      // ключи карточек у каждого прогона свои: экран помнит сыгранные
    }

    /* ---------- запись ---------- */
    write(phase, event) {
      if (phase) this.phase = phase;
      this.rev++;
      if (event) { this.eventN++; this.event = Object.assign({n: this.eventN, at: this.now()}, event); }
    }
    refuse(text) { return {ok: false, error: text}; }
    kind() { return SLIP[this.phase] || null; }
    slipOf(kind, uid) { return this.slips[kind].find(s => s.uid === uid) || null; }
    allowed(kind) { return this.rules[kind] !== undefined ? this.rules[kind] : this.opts[kind + 'Repeat']; }
    conflicts(rows) {
      const groups = {};
      rows.forEach(s => { if (s.pos !== null && ON_TABLE.includes(s.state)) (groups[s.value] = groups[s.value] || []).push(s); });
      Object.keys(groups).forEach(v => { if (groups[v].length < 2 || !groups[v].some(s => s.state === 'thrown')) delete groups[v]; });
      return groups;
    }
    revealLeft() {
      const kind = OPEN[this.phase];
      if (!kind || !this.opened[kind]) return 0;
      return Math.max(0, this.opened[kind] + T.shuffle + (this.count[kind] || 0) * T.step - this.now());
    }
    lotLeft() { return this.event && this.event.type === 'lot' ? Math.max(0, this.event.at + T.lot - this.now()) : 0; }

    /* ---------- игроки: записки ---------- */
    /** Что игроку сейчас не выбрать (blocked в zero_flow): занятое на раскрытом столе и то, что вернул Мастер. */
    blocked(kind, uid) {
      const out = new Set(), mine = this.slipOf(kind, uid);
      if (OPEN[this.phase] && !this.allowed(kind)) {
        this.slips[kind].forEach(s => { if (s.uid !== uid && s.pos !== null && ON_TABLE.includes(s.state)) out.add(s.value); });
      }
      (mine ? mine.back : []).forEach(v => out.add(v));
      return out;
    }
    /** Что игрок напишет сейчас: первое слово, а после возврата, жребия или переброса — запасное. */
    wish(kind, p, s) {
      const own = p[kind === 'class' ? 'cls' : 'race'], no = this.blocked(kind, p.id);
      const list = (s && s.tries ? own.slice(1).concat(own[0]) : own).concat(POOL[kind]);
      return list.find(w => !no.has(main(w))) || list[0];
    }
    needs(kind) {
      const opened = !!OPEN[this.phase];
      return this.people.filter(p => {
        const s = this.slipOf(kind, p.id);
        return opened ? !!s && (s.state === 'burnt' || s.state === 'returned') : !s || s.state !== 'thrown';
      });
    }
    /** Игрок бросает записку в чашу; после перемешивания — кладёт новую на пустое место стола. */
    throwSlip(uid) {
      const kind = this.kind(), p = this.people[uid];
      if (!kind || !p) return this.refuse('Сейчас записки не принимаются.');
      const opened = !!OPEN[this.phase], mine = this.slipOf(kind, uid);
      if (opened && (!mine || !(mine.state === 'burnt' || mine.state === 'returned'))) return this.refuse('Записка уже на столе.');
      if (!opened && mine && mine.state === 'thrown') return this.refuse('Записка уже в чаше.');
      if (opened && this.lotLeft() > 0) return this.refuse('Экран ещё тянет жребий.');
      if (!mine) {
        const label = this.wish(kind, p, null);
        this.slips[kind].push({uid, value: main(label), label, state: 'thrown', pos: null, tries: 0, back: []});
        this.write(null, {type: 'throw'});
        return {ok: true};
      }
      let pos = mine.pos;
      if (opened) {       // новая записка ложится на случайное из пустых мест: по месту не понять, чья она
        const free = this.slips[kind].filter(s => s.pos !== null && (s.state === 'burnt' || s.state === 'returned'));
        const other = free[Math.floor(this.rnd() * free.length)];
        if (other !== mine) { pos = other.pos; other.pos = mine.pos; }
      }
      const label = this.wish(kind, p, mine);
      Object.assign(mine, {value: main(label), label, state: 'thrown', pos});
      this.write(null, opened ? {type: 'land', pos} : {type: 'throw'});
      return {ok: true};
    }
    throwAll() {
      const kind = this.kind();
      if (!kind) return this.refuse('Сейчас записки не принимаются.');
      const who = this.needs(kind);
      if (!who.length) return this.refuse('Все записки уже на месте.');
      for (const p of who) { const r = this.throwSlip(p.id); if (!r.ok) return r; }
      return {ok: true};
    }

    /* ---------- Мастер ---------- */
    gmAct(act, arg) {
      if (act === 'start' || act === 'reset') { this.reset(); this.started = this.now(); this.write('class'); return {ok: true}; }
      if (!this.phase) return this.refuse('Нулевая сессия ещё не начата.');
      if (this.phase === 'done') return this.refuse('Нулевая сессия уже окончена.');
      const phase = this.phase, kind = this.kind();
      if (!kind) return this.refuse('Записки уже разобраны.');
      const rows = this.slips[kind];
      if (act === 'shuffle') {
        if (OPEN[phase]) return this.refuse('Чашу уже перемешали.');
        const thrown = rows.filter(s => s.state === 'thrown');
        if (!thrown.length) return this.refuse('В чаше пока нет ни одной записки.');
        this.slips[kind] = thrown;
        shuffled(thrown.map((_, i) => i), this.rnd).forEach((pos, i) => { thrown[i].pos = pos; });
        this.rules[kind] = this.opts[kind + 'Repeat']; this.opened[kind] = this.now(); this.count[kind] = thrown.length;
        this.write(kind + '_open', {type: 'shuffle', kind});
        return {ok: true};
      }
      if (!OPEN[phase]) return this.refuse('Сначала перемешайте чашу.');
      if (this.revealLeft() > 0) return this.refuse('Записки ещё раскрываются на экране.');
      const forbid = !this.allowed(kind), groups = forbid ? this.conflicts(rows) : {};
      const at = pos => rows.find(s => s.pos === pos) || null;
      if (act === 'accept') {
        const s = at(arg);
        if (!s || s.state !== 'thrown') return this.refuse('Этой записки на столе уже нет.');
        if (groups[s.value]) return this.refuse('Эта записка совпала с другой: решите совпадение — перебросить, жребий или принять всё равно.');
        s.state = 'accepted';
        this.write(null, {type: 'accept', pos: [s.pos]});
      } else if (act === 'accept_all') {
        const good = rows.filter(s => s.pos !== null && s.state === 'thrown' && !groups[s.value]);
        if (!good.length) return this.refuse(Object.keys(groups).length ? 'Принимать нечего: остались только совпавшие записки.' : 'Все записки уже приняты.');
        good.forEach(s => { s.state = 'accepted'; });
        this.write(null, {type: 'accept', pos: good.map(s => s.pos).sort((a, b) => a - b)});
      } else if (act === 'return') {
        const s = at(arg);
        if (!s || !ON_TABLE.includes(s.state)) return this.refuse('Этой записки на столе уже нет.');
        s.state = 'returned'; s.tries++; s.back.push(s.value);
        this.write(null, {type: 'return', pos: [s.pos]});
      } else if (act === 'reroll') {        // весь круг заново, все игроки: иначе было бы видно, кто совпал
        rows.forEach(s => { s.state = 'draft'; s.pos = null; s.tries++; s.back = []; });
        this.round[kind]++;
        this.write(kind, {type: 'reroll', kind});
      } else if (act === 'lot' || act === 'force') {
        const group = groups[arg];
        if (!group) return this.refuse('Этого совпадения на столе уже нет.');
        const pos = group.map(s => s.pos).sort((a, b) => a - b);
        if (act === 'force') {
          group.forEach(s => { s.state = 'accepted'; });
          this.write(null, {type: 'force', pos});
        } else {
          const win = group[Math.floor(this.rnd() * group.length)];
          group.forEach(s => { if (s === win) s.state = 'accepted'; else { s.state = 'burnt'; s.tries++; } });
          this.write(null, {type: 'lot', pos, win: win.pos});
        }
      } else if (act === 'next') {
        if (!rows.length || rows.some(s => s.state !== 'accepted')) return this.refuse('Сначала примите все записки.');
        this.write(kind === 'class' ? 'race' : 'room', {type: 'next', kind});
      } else return this.refuse('Такого решения нет.');
      return {ok: true};
    }

    /* ---------- комната: игроки собирают героев, Мастер согласует ---------- */
    /** Игрок делает следующий шаг: раздел за разделом, потом перечитывает лист и отправляет Мастеру. */
    work(uid) {
      const s = this.seats[uid];
      if (this.phase !== 'room' || !s) return this.refuse('Комната сейчас закрыта.');
      if (s.state === 'approved') return this.refuse('Герой уже согласован.');
      if (s.state === 'pending') return this.refuse('Лист уже у Мастера.');
      if (s.state === 'rework' || s.state === 'draft') s.state = 'pending';
      else if (s.at < STAGES.length - 1) { s.at++; s.top = Math.max(s.top, s.at); s.state = 'work'; }
      else s.state = 'draft';
      this.write();
      return {ok: true};
    }
    workAll() {
      if (this.phase !== 'room') return this.refuse('Комната сейчас закрыта.');
      const who = this.seats.map((s, i) => i).filter(i => !['approved', 'pending'].includes(this.seats[i].state));
      if (!who.length) return this.refuse('Все листы уже у Мастера.');
      who.forEach(i => this.work(i));
      return {ok: true};
    }
    /** Мастер согласовал героя: он встаёт в отряд (при загадке — тайной). Согласованы все — финал комнаты. */
    approve(uid) {
      const s = this.seats[uid];
      if (this.phase !== 'room' || !s) return this.refuse('Комната сейчас закрыта.');
      if (s.state !== 'pending') return this.refuse('Игрок ещё не отправил лист Мастеру.');
      s.state = 'approved';
      this.join(this.people[uid]);
      this.write();
      this.advance();
      return {ok: true};
    }
    approveAll() {
      if (this.phase !== 'room') return this.refuse('Комната сейчас закрыта.');
      const who = this.seats.map((s, i) => i).filter(i => this.seats[i].state === 'pending');
      if (!who.length) return this.refuse('Листов на согласовании нет.');
      who.forEach(i => this.approve(i));
      return {ok: true};
    }
    /** Мастер вернул лист на доработку: деление откатывается. */
    rework(uid) {
      const s = this.seats[uid];
      if (this.phase !== 'room' || !s || s.state !== 'pending') return this.refuse('Возвращать нечего.');
      s.state = 'rework';
      this.write();
      return {ok: true};
    }
    join(p) {
      const hero = {id: 101 + this.heroes.length, name: p.hero, race: this.slipWord('race', p), cls: this.slipWord('class', p),
                    owner: p.name, veiled: !!this.opts.mystery};
      this.heroes.push(hero);
      this.show(hero, 'join', hero.veiled ? 'veiled' : 'open');
      return hero;
    }
    /** Класс и раса героя — из принятых записок игрока; у опоздавшего записок не было. */
    slipWord(kind, p) {
      const own = p[kind === 'class' ? 'cls' : 'race'];
      if (!Array.isArray(own)) return own;
      const s = this.slipOf(kind, p.id);
      return s ? s.label : own[0];
    }
    show(hero, kind, face) { this.shows.push({id: ++this.showId, hero: hero.id, kind, face, at: this.now()}); }

    /** Часы: фаза карточек кончается сама, когда экран их доиграл (cards_ms в zero_flow). */
    advance() {
      if (this.phase === 'room' && this.seats.every(s => s.state === 'approved')) { this.cardsAt = this.now(); this.write('cards'); }
      if (this.phase === 'cards' && this.now() - this.cardsAt >= T.roomOut + this.deckMs()) this.write('done', {type: 'done'});
    }
    deckRows() {
      const rows = this.heroes.filter(h => this.shows.some(e => e.hero === h.id && e.kind === 'join' && e.at >= this.started));
      return this.opts.mystery ? shuffled(rows, seeded(Math.floor(this.cardsAt))) : rows;
    }
    deckMs() { const n = this.deckRows().length; return n ? T.roomFade + n * T.card + T.deckTail : 0; }

    /* ---------- после нулевой сессии ---------- */
    /** Опоздавший: новый герой согласован, когда отряд уже представлен. */
    late() {
      if (this.phase !== 'done') return this.refuse('Сначала доиграйте финал комнаты.');
      if (this.heroes.some(h => h.owner === LATE.name)) return this.refuse('Опоздавший уже в отряде.');
      this.join(LATE);
      this.write();
      return {ok: true};
    }
    /** «Показать столу» (reveal) или бой (fight): героя узнают все. */
    reveal(heroId, kind = 'reveal') {
      const h = this.heroes.find(x => x.id === heroId);
      if (!h) return this.refuse('Такого героя нет.');
      if (!h.veiled) return this.refuse('Герой уже известен столу.');
      h.veiled = false;
      this.show(h, kind, 'open');
      this.write();
      return {ok: true};
    }
    fight(ids) {
      const who = this.heroes.filter(h => h.veiled && ids.includes(h.id));
      if (!who.length) return this.refuse('В этом бою некого раскрывать.');
      who.forEach(h => this.reveal(h.id, 'fight'));
      return {ok: true};
    }

    /* ---------- что видит экран ---------- */
    key(h) { return 'v' + (h.id * 7919 % 10007).toString(36); }       // ключ ячейки «?»: по нему героя не узнать
    face(h) { return {name: h.name, race: h.race, cls: h.cls, letter: (h.name || '?').trim().slice(0, 1).toUpperCase() || '?', img: ''}; }
    card(key, kind, h, veiled) {
      const out = {key, kind, veil: this.key(h), cell: null, hero: null};
      if (!veiled) { out.cell = 'tv-pc-' + h.id; out.hero = this.face(h); }
      return out;
    }
    seat(i) {
      const p = this.people[i], s = this.seats[i];
      let done, step, icon;
      if (s.state === 'approved') [done, step, icon] = [DIVISIONS, '', ''];
      else if (s.state === 'pending') [done, step, icon] = [DIVISIONS, 'Ждёт Мастера', 'scroll'];
      else if (s.state === 'rework') [done, step, icon] = [DIVISIONS - 1, 'Переделывает', 'redo'];
      else if (s.state === 'draft') [done, step, icon] = [STAGES.length, 'Перечитывает лист', 'journal'];
      else if (s.at < 0) [done, step, icon] = [0, 'Собирается с мыслями', 'world'];
      else [done, step, icon] = [Math.max(s.top, s.at), this.opts.mystery ? STAGES[s.at] : WORK[s.at], STAGE_ICONS[s.at]];
      return {name: p.name, gender: p.gender, step, icon, done, ready: s.state === 'approved'};
    }
    tv() {
      this.advance();
      if (!this.phase || this.phase === 'done') return null;        // оконченную нулевую сессию сервер экрану не отдаёт
      const kind = this.kind();
      if (this.phase === 'room' || this.phase === 'cards') {
        const out = {phase: this.phase, rev: this.rev, title: this.opts.title, room: this.opts.room, sign_id: '', sign_def: [], divisions: DIVISIONS,
                     players: this.people.slice().sort((a, b) => a.name.localeCompare(b.name, 'ru'))       // места по алфавиту: порядок не выдаёт записок
                       .map((p, n) => Object.assign(this.seat(p.id), {id: 's' + n}))};
        if (this.phase === 'cards') Object.assign(out, {since: Math.floor(this.now() - this.cardsAt), out_ms: T.roomOut});
        return out;
      }
      const rows = this.slips[kind], ev = this.event;
      const out = {phase: this.phase, rev: this.rev, kind, title: this.opts.title, sign: this.opts.sign,
                   total: this.people.length, thrown: rows.filter(s => ON_TABLE.includes(s.state)).length, round: this.round[kind],
                   strip: kind === 'race' ? this.slips.class.filter(s => s.state === 'accepted').map(s => s.label).sort((a, b) => a.localeCompare(b, 'ru')) : [],
                   event: ev ? ['n', 'type', 'pos', 'win', 'kind'].reduce((o, k) => { if (ev[k] !== undefined) o[k] = ev[k]; return o; }, {}) : null};
      if (OPEN[this.phase]) {
        const table = rows.filter(s => s.pos !== null).sort((a, b) => a.pos - b.pos), forbid = !this.allowed(kind);
        const groups = forbid ? this.conflicts(rows) : {};
        Object.assign(out, {
          forbid, rows: rowsFor(table.length),
          slips: table.map(s => ({pos: s.pos, state: ON_TABLE.includes(s.state) ? s.state : 'empty', label: ON_TABLE.includes(s.state) ? s.label : '',
                                  clash: !!groups[s.value] && ON_TABLE.includes(s.state)})),
          groups: Object.keys(groups).sort().map(v => groups[v].map(s => s.pos).sort((a, b) => a - b)),
          since: Math.floor(this.now() - (this.opened[kind] || 0)), shuffle_ms: T.shuffle, step_ms: T.step, lot_ms: T.lot});
      }
      return out;
    }
    cards() {
      this.advance();
      const out = [], now = this.now(), byId = id => this.heroes.find(h => h.id === id);
      let kinds = ['join', 'reveal', 'fight'], held = 0;
      if (this.phase === 'room' || this.phase === 'cards') {
        kinds = ['reveal', 'fight'];
        if (this.phase === 'cards') this.deckRows().forEach(h => out.push(this.card(this.run + '-deck-' + this.key(h), 'join', h, h.veiled)));
      } else if (this.phase) held = this.cardsAt;
      this.shows.filter(e => e.at >= now - T.ttl && kinds.includes(e.kind) && (e.kind !== 'join' || e.at > held)).forEach(e => {
        const h = byId(e.hero), veiled = e.kind === 'join' && e.face === 'veiled';
        if (!h || (!veiled && h.veiled)) return;
        const item = this.card(this.run + '-hs-' + e.id, e.kind, h, veiled);
        if (veiled && !h.veiled) item.cell = 'tv-pc-' + h.id;
        out.push(item);
      });
      return out.length ? {sign: this.opts.sign, list: out} : null;
    }
    /** Строка отряда на экране: известные герои и «?» на месте тайных. */
    party() {
      return {heroes: this.heroes.filter(h => !h.veiled).map(h => Object.assign({id: h.id}, this.face(h))),
              mystery: this.heroes.filter(h => h.veiled).map(h => ({key: this.key(h)}))};
    }

    /* ---------- что видит Мастер: подписи и доступные решения для пульта репетиции ---------- */
    gm() {
      this.advance();
      const kind = this.kind(), rows = kind ? this.slips[kind] : [];
      const forbid = kind ? !this.allowed(kind) : false, groups = kind && OPEN[this.phase] && forbid ? this.conflicts(rows) : {};
      return {
        phase: this.phase, kind, round: kind ? this.round[kind] : 0, total: this.people.length,
        thrown: rows.filter(s => ON_TABLE.includes(s.state)).length, need: kind ? this.needs(kind).map(p => p.id) : [],
        revealLeft: this.revealLeft(), lotLeft: this.lotLeft(),
        table: rows.filter(s => s.pos !== null).sort((a, b) => a.pos - b.pos).map(s => ({pos: s.pos, state: s.state, label: s.label, clash: !!groups[s.value]})),
        clashes: Object.keys(groups).sort().map(v => ({value: v, n: groups[v].length})),
        allAccepted: rows.length > 0 && rows.every(s => s.state === 'accepted'),
        people: this.people.map((p, i) => ({id: i, name: p.name, seat: this.seats[i].state, step: this.seat(i).step})),
        heroes: this.heroes.map(h => ({id: h.id, name: h.name, owner: h.owner, veiled: h.veiled})),
        cardsLeft: this.phase === 'cards' ? Math.max(0, this.cardsAt + T.roomOut + this.deckMs() - this.now()) : 0,
        late: this.heroes.some(h => h.owner === LATE.name)
      };
    }
  }
  Object.assign(ZeroSim, {T, STAGES, WORK, DIVISIONS, CAST, POOL, rowsFor});
  return ZeroSim;
});
