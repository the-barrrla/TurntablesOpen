(function () {
  'use strict';
  const byId = id => document.getElementById(id);
  // Этапы комнаты ожидания — как на телевизоре: «Выбирает имя», начало каждой главы туториала игрока, «Выбирает пароль»;
  // подпись, значок, настроение и доля пройденного приходят с сайта (ritual_live.lab_path). Страница с диска (снимки
  // tools/) берёт короткую заготовку. Последний пункт списка — «Готов».
  const path = ((window.LAB_UI || {}).ritual_path || {}).stops ? window.LAB_UI.ritual_path : {
    stops: [['Выбирает имя', 'key', '', 0], ['Создаёт героя', 'hero', '', .08], ['Бросает проверку', 'dice', '', .2], ['Делит добычу', 'loot', 'loot', .4],
            ['Пишет в журнал', 'journal', '', .5], ['Сражается с гоблином', 'fight', 'fight', .6], ['Отдыхает у костра', 'rest', 'rest', .75], ['Выбирает пароль', 'key', '', 1]]
      .map(([label, icon, mood, progress]) => ({title: label, label, icon, mood, progress})),
    trail: ['hero', 'dice', 'star', 'journal', 'fight', 'hero', 'key', 'star']
  };
  const steps = path.stops.map(s => s.label).concat('Готов'), READY = String(path.stops.length);
  const stopOf = p => p.ready ? READY : String(Math.max(0, path.stops.findIndex(s => s.label === p.step && (p.progress === undefined || s.progress === p.progress))));
  const change = value => value === READY ? {step: 'Готов', ready: true} : (({label, icon, mood, progress}) => ({step: label, icon, mood, progress}))(path.stops[value]);
  const key = 'turntables.ritual-rehearsal.v4', tabKey = 'turntables.ritual-lab.tab', speedKey = 'turntables.ritual-lab.speed';
  const deviceKey = 'turntables.ritual-lab.device', wideKey = 'turntables.ritual-lab.wide';
  // Скорость репетиции: замедлить немного или ускорить до 4×. На телевизоре сцена всегда идёт как есть.
  const speeds = [.5, .75, 1, 1.5, 2, 3, 4];
  const Signs = window.RitualSigns, Scene = window.RitualScene, lab = window.LAB_UI || {};
  // Имена участников приходят с сайта: свои имена человека, недостающие — случайные (ritual_live.sample_names).
  // Страница, открытая с диска (снимки tools/), берёт постоянные заготовки, чтобы кадры не менялись от раза к разу.
  const names = (lab.ritual_names || []).length >= 8 ? lab.ritual_names : ['Саша', 'Женя', 'Миша', 'Даша', 'Катя', 'Маша', 'Паша', 'Лиза'];
  const gender = window.RitualNames.gender;      // по базе имён сайта: static/people-names.js
  const word = p => (p.gender === 'f' ? 'Готова' : 'Готов');
  // Свои знаки: у Мастера — те же, что на странице «Ритуал сбора» (приходят с сайта и туда же сохраняются), у остальных
  // и у страницы с диска — только в этом браузере.
  const Editor = window.RitualSignEditor, Svg = window.RitualSignSvg;
  const shelf = lab.ritual_admin ? Editor.server(lab.ritual_admin, lab.csrf) : Editor.local('turntables.ritual-signs');
  // рисунки своих знаков — их получает и планшет игрока, как с сайта (data-sign-def)
  const defs = new Map(), keep = def => { Signs.add(def); defs.set(def.id, def); return def; };
  for (const def of lab.ritual_signs || (shelf.list ? shelf.list() : [])) { try { keep(def); } catch { /* нечитаемый знак просто не показываем */ } }
  // Названия, описания и значки сцен — те же, что у плиток на странице Мастера (ritual-previews/scenes.js).
  const shown = window.RitualPreviews || {intros: [], rooms: []};
  const meta = {intro: Object.fromEntries(shown.intros.map(s => [s.id, s])), room: Object.fromEntries(shown.rooms.map(s => [s.id, s]))};
  const scenes = {intro: Scene.intros(), room: Scene.rooms()};
  const pick = {count: 6, intro: scenes.intro[0].id, room: scenes.room[0].id, sign: Signs.DEFAULT};
  let scene, rows = [];

  const title = (kind, id) => (meta[kind][id] || scenes[kind].find(s => s.id === id) || {}).name || id;
  function save() {
    if (!scene) return;
    try { localStorage.setItem(key, JSON.stringify({...scene.snapshot(), sign: pick.sign, intro: pick.intro, room: pick.room})); }
    catch { byId('status').textContent = 'Браузер не разрешил сохранить репетицию.'; }
  }
  function party() {
    byId('party-players').replaceChildren();
    scene.players.forEach(p => {
      const card = document.createElement('article'); card.textContent = p.name;
      byId('party-players').appendChild(card);
    });
    byId('party').hidden = false;
  }

  // ---- Шаблоны: заставка и комната — плитки с кадром сцены, знак — плитки с рисунком и образец неба ----
  function describe(kind, id = pick[kind]) {
    const box = byId(kind + '-desc'), note = (meta[kind][id] || {}).note, name = document.createElement('b');
    name.textContent = title(kind, id);
    box.replaceChildren(name, note ? ` — ${note}.` : '');
  }
  function radio(name, value) {
    const input = document.createElement('input');
    input.type = 'radio'; input.name = name; input.value = value;
    return input;
  }
  function gallery(kind) {
    const box = byId(kind);
    for (const {id} of scenes[kind]) {
      const tile = document.createElement('label'), input = radio(kind, id), shot = document.createElement('span');
      const img = new Image(), name = document.createElement('span');
      tile.className = 'rl-tile';
      shot.className = 'rl-shot';
      img.alt = ''; img.width = 480; img.height = 270; img.decoding = 'async';
      img.src = `ritual-previews/${kind}-${id}.webp`;
      // Нет кадра (новая сцена ещё не снята tools/ritual_previews.py) — вместо него значок, как у Мастера.
      img.addEventListener('error', () => {
        img.remove(); tile.classList.add('no-shot');
        const icon = (meta[kind][id] || {}).icon;
        if (icon) shot.insertAdjacentHTML('afterbegin', `<svg class="rl-icon" viewBox="0 0 64 64" aria-hidden="true" focusable="false">${icon}</svg>`);
      });
      shot.append(img);
      shot.insertAdjacentHTML('beforeend', '<svg class="rl-ic rl-check" aria-hidden="true" focusable="false"><use href="#rl-done"/></svg>');
      name.className = 'rl-tile-name'; name.textContent = title(kind, id);
      tile.append(input, shot, name);
      input.addEventListener('change', () => { pick[kind] = id; start(); });
      tile.addEventListener('pointerenter', () => describe(kind, id));
      tile.addEventListener('pointerleave', () => describe(kind));
      box.append(tile);
    }
  }
  function sky(id = pick.sign) {
    const made = Signs.sketch(pick.count, id), svg = byId('sky').querySelectorAll('figure svg');
    svg[0].innerHTML = made ? made.sky : '';
    svg[1].innerHTML = made ? made.sign : '';
  }
  function signTiles() {
    const box = byId('sign');
    box.querySelectorAll('.rl-sign').forEach(tile => tile.remove());      // вместе с плиткой «Добавить свой знак»
    for (const s of Signs.list) {
      const tile = document.createElement('label'), input = radio('sign', s.id), mark = document.createElement('span'), name = document.createElement('span');
      tile.className = 'rl-sign' + (s.drawn ? ' is-own' : '');
      if (s.drawn) tile.title = 'Свой знак';
      mark.className = 'rl-emblem'; mark.innerHTML = Signs.emblem(s.id);
      name.className = 'rl-tile-name'; name.textContent = s.name;
      tile.append(input, mark, name);
      if (s.drawn) tile.insertAdjacentHTML('beforeend', '<svg class="rl-ic rl-own-mark" aria-hidden="true" focusable="false"><use href="#rl-pen"/></svg>');
      input.addEventListener('change', () => { pick.sign = s.id; start(); });
      tile.addEventListener('pointerenter', () => sky(s.id));
      tile.addEventListener('pointerleave', () => sky());
      box.append(tile);
    }
    const extra = (d, text, press) => {
      const add = document.createElement('button');
      add.type = 'button'; add.className = 'rl-sign rl-add';
      add.innerHTML = `<span class="rl-emblem"><svg viewBox="-262 -252 524 500" aria-hidden="true" focusable="false"><path d="${d}"/></svg></span><span class="rl-tile-name">${text}</span>`;
      add.addEventListener('click', press);
      box.append(add);
      return add;
    };
    extra('M0 -120V120M-120 0H120', 'Добавить свой знак', () => draw());
    extra('M0 110V-120M-90 -30L0 -120L90 -30M-130 60V170H130V60', 'Загрузить SVG', () => Svg.pick(load)).title = 'Выберите один или несколько файлов SVG или перетащите их сюда: каждый станет новым знаком';
  }
  // Файлы SVG (static/ritual-sign-svg.js): каждый сразу становится знаком, выбранным остаётся последний.
  async function load(files) {
    const {saved, notes} = await Svg.each(files, async def => keep(await shelf.save(def)));
    if (saved.length) { pick.sign = saved[saved.length - 1].id; signTiles(); start(); }
    const note = byId('sign-note');
    note.textContent = notes.join(' '); note.hidden = !notes.length;
  }
  Svg.drop(byId('sign'), load);
  // Окно черчения (static/ritual-sign-editor.js): новый знак или правка своего.
  const mine = () => Signs.list.find(s => s.id === pick.sign && s.drawn);
  function draw(sign) {
    Editor.open({
      count: pick.count, spare: Editor.spare(),
      name: sign && sign.name, strokes: sign && Signs.lines(sign.id), base: sign ? null : {id: pick.sign, name: Signs.name(pick.sign)},
      async save(def) {
        const saved = keep(await shelf.save({...def, id: sign && sign.id}));
        pick.sign = saved.id;
        signTiles(); start();
      }
    });
  }
  byId('own-edit').addEventListener('click', () => draw(mine()));
  byId('own-delete').addEventListener('click', async () => {
    const sign = mine();
    if (!sign || !confirm(`Удалить знак «${sign.name}»? Вернуть его будет нельзя.`)) return;
    try { await shelf.remove(sign.id); } catch (error) { byId('status').textContent = error.message; return; }
    Signs.remove(sign.id); defs.delete(sign.id);
    pick.sign = Signs.DEFAULT;
    signTiles(); start();
  });
  function countSwitch() {
    for (let n = 3; n <= 8; n++) {
      const option = document.createElement('label'), input = radio('count', String(n)), text = document.createElement('span');
      text.textContent = n;
      option.append(input, text);
      input.addEventListener('change', () => { pick.count = n; start(); });
      byId('count').append(option);
    }
  }
  // Отметки и подписи — по выбору, без перезапуска сцены.
  function sync() {
    for (const kind of ['count', 'intro', 'room', 'sign']) {
      for (const input of document.querySelectorAll(`input[name="${kind}"]`)) input.checked = input.value === String(pick[kind]);
    }
    for (const option of byId('count').querySelectorAll('label')) {
      const n = Number(option.firstChild.value);
      option.title = `${n} участников — небо «${Signs.layout(pick.sign, n).name}»`;
    }
    document.querySelector('[data-pick="intro"]').textContent = title('intro', pick.intro);
    document.querySelector('[data-pick="room"]').textContent = title('room', pick.room);
    document.querySelector('[data-pick="sign"]').textContent = Signs.name(pick.sign);
    byId('sky-name').textContent = `Небо сбора — «${Signs.layout(pick.sign, pick.count).name}»`;
    byId('own').hidden = !mine();
    if (mine()) byId('own-edit').textContent = `Изменить знак «${mine().name}»`;
    describe('intro'); describe('room'); sky();
  }

  // ---- Вкладки шаблонов ----
  const tabs = [...document.querySelectorAll('.rl-tabs [role="tab"]')];
  function openTab(tab, focus) {
    for (const t of tabs) {
      const on = t === tab;
      t.setAttribute('aria-selected', String(on));
      t.tabIndex = on ? 0 : -1;
      byId(t.getAttribute('aria-controls')).hidden = !on;
    }
    if (focus) tab.focus();
    try { localStorage.setItem(tabKey, tab.id); } catch { /* вкладка просто не запомнится */ }
  }
  tabs.forEach((tab, i) => {
    tab.addEventListener('click', () => openTab(tab));
    tab.addEventListener('keydown', event => {
      const to = {ArrowRight: i + 1, ArrowLeft: i - 1, Home: 0, End: tabs.length - 1}[event.key];
      if (to === undefined) return;
      event.preventDefault();
      openTab(tabs[(to + tabs.length) % tabs.length], true);
    });
  });

  // ---- Участники: имя, вход и этап обучения; цвет — как у места на сцене ----
  function roster(players) {
    byId('players').replaceChildren();
    const hues = Scene.kit.HUES;
    rows = players.map((p, i) => {
      const row = document.createElement('div'), seat = document.createElement('span');
      row.className = 'rl-player';
      row.style.setProperty('--seat', `rgb(${hues[i % hues.length].join(' ')})`);
      seat.className = 'rl-seat'; seat.textContent = i + 1; seat.setAttribute('aria-hidden', 'true');
      const nameLabel = document.createElement('label'), hint = document.createElement('span'), name = document.createElement('input');
      nameLabel.className = 'rl-name';
      hint.className = 'offscreen'; hint.textContent = `Задуманное имя, место ${i + 1}`;
      name.value = p.name; name.maxLength = 60; name.autocomplete = 'off'; name.spellcheck = false;
      name.addEventListener('change', () => {
        const value = name.value.trim() || p.name;
        name.value = value;
        scene.updatePlayer(p.id, {name: value, gender: gender(value)});
        if (i === held && !touching) openTablet(held);      // на экране игрока — новое имя
      });
      nameLabel.append(hint, name);
      const join = document.createElement('button');
      join.type = 'button'; join.className = 'btn btn-small btn-ghost rl-join';
      join.addEventListener('click', () => scene.join(p.id));
      const stepLabel = document.createElement('label'), stepHint = document.createElement('span'), step = document.createElement('select');
      stepLabel.className = 'rl-step'; stepHint.textContent = 'Этап';
      path.stops.forEach((s, n) => step.add(new Option(s.title, String(n))));
      step.add(new Option('Готов', READY));
      step.value = stopOf(p);
      step.addEventListener('change', () => scene.updatePlayer(p.id, change(step.value)));
      stepLabel.append(stepHint, step);
      row.append(seat, nameLabel, join, stepLabel);
      byId('players').appendChild(row);
      return {row, join, step};
    });
  }

  const phases = ['gathering', 'finale', 'tutorial', 'complete'];
  const messages = {
    gathering: 'Впускайте участников касанием предмета на экране игрока, кнопкой «Впустить» у имени или всех сразу. Входы сохраняются при обновлении страницы.',
    finale: 'Финал: места участников складываются в знак кампании — 10 секунд.',
    tutorial: 'Комната ожидания: выбирайте у участников главу туториала — на сцене будет то же, что на телевизоре. «Готов» — последний этап.',
    departing: 'Все готовы — открывается «Отряд».',
    complete: 'Репетиция завершена. «Начать заново» вернёт сцену к началу.'
  };
  function refresh() {
    if (!scene) return;
    const phase = scene.phase, total = scene.players.length;
    const joined = scene.players.filter(p => p.joined).length, ready = scene.players.filter(p => p.ready).length;
    rows.forEach((row, i) => {
      const p = scene.players[i];
      row.join.disabled = p.joined || phase !== 'gathering';
      row.join.textContent = p.ready ? word(p) : p.joined ? (p.gender === 'f' ? 'Вошла' : 'Вошёл') : 'Впустить';
      row.step.disabled = phase !== 'tutorial' || p.ready;
      row.step.options[row.step.options.length - 1].text = word(p);
      if (p.ready) row.step.value = READY;
      row.row.dataset.state = p.ready ? 'ready' : p.joined ? 'joined' : 'away';
    });
    const joinAll = byId('join-all'), allReady = byId('all-ready');
    joinAll.disabled = phase !== 'gathering' || joined === total;
    allReady.disabled = phase !== 'tutorial';
    joinAll.classList.toggle('btn-ghost', joinAll.disabled);      // залита только кнопка, которая сейчас к месту
    allReady.classList.toggle('btn-ghost', allReady.disabled);
    const now = phase === 'complete' ? phases.length : phases.indexOf(phase === 'departing' ? 'complete' : phase);
    document.querySelectorAll('#phases li').forEach((li, i) => {
      li.dataset.state = i < now ? 'done' : i === now ? 'now' : 'next';
      if (i === now) li.setAttribute('aria-current', 'step'); else li.removeAttribute('aria-current');
    });
    document.querySelector('[data-tally="joined"]').textContent = `${joined} из ${total}`;
    document.querySelector('[data-tally="ready"]').textContent = `${ready} из ${total} готовы`;
    byId('status').textContent = messages[phase];
    syncTablet();
  }

  // ---- Экран игрока: тот же экран касания, что у игрока с аккаунтом (ritual-tablet.html в рамке телефона, планшета или ПК) ----
  // Касание предмета впускает игрока на сцене — как на сайте отметка с его экрана впускает его на телевизоре.
  // Экран остаётся у этого игрока: можно смотреть, как приход разыгрывается на телевизоре. Другого игрока выбирают
  // в списке «Чей»; у вошедшего экран сразу «после касания», а «Повторить касание» проигрывает его ещё раз только на экране.
  const tablet = byId('tablet'), device = byId('device'), who = byId('tablet-who'), again = byId('tablet-again');
  const screens = document.querySelector('.rl-screens');
  let held = 0, touching = false, heldIn = false;      // чей экран; идёт касание; вошёл ли игрок на открытом экране
  // Вид экрана: телефон 375×812 или планшет и ПК 1180×820 — страница в настоящем размере, уменьшенная до рамки.
  const SIZES = {phone: 375, desk: 1180};
  const fit = () => device.style.setProperty('--k', String(device.clientWidth / SIZES[screens.dataset.device]));
  new ResizeObserver(fit).observe(device);
  function deviceKind(kind) {
    screens.dataset.device = SIZES[kind] ? kind : 'phone';
    for (const input of document.querySelectorAll('input[name="device"]')) input.checked = input.value === screens.dataset.device;
    fit();
  }
  for (const input of document.querySelectorAll('input[name="device"]')) input.addEventListener('change', () => {
    deviceKind(input.value);
    try { localStorage.setItem(deviceKey, input.value); } catch { /* вид экрана просто не запомнится */ }
  });
  try { deviceKind(localStorage.getItem(deviceKey) || 'phone'); } catch { deviceKind('phone'); }
  const joinedSeats = () => scene.players.map((p, i) => p.joined ? i : -1).filter(i => i >= 0);
  function openTablet(i, replay = false) {
    const p = scene.players[i];
    held = i; touching = false; heldIn = !!p.joined;
    const ask = new URLSearchParams({intro: pick.intro, seat: String(i), count: String(scene.players.length), sign: pick.sign, name: p.name, camp: 'ШТРИХ',
      joined: joinedSeats().join(','), done: p.joined && !replay ? '1' : '0', quiet: byId('sound').checked ? '0' : '1', reduced: byId('reduced').checked ? '1' : '0'});
    if (defs.has(pick.sign)) ask.set('def', JSON.stringify(defs.get(pick.sign)));
    tablet.src = 'ritual-tablet.html?' + ask;
    who.value = String(i);
    again.hidden = !p.joined;
  }
  function whoList() {
    who.replaceChildren(...scene.players.map((p, i) => new Option(`${i + 1}. ${p.name}`, String(i))));
    held = Math.min(held, scene.players.length - 1);
  }
  who.addEventListener('change', () => openTablet(Number(who.value)));
  again.addEventListener('click', () => openTablet(held, true));
  addEventListener('message', event => {
    if (event.source !== tablet.contentWindow || !event.data || event.data.ritualTablet !== 'touch') return;
    const p = scene.players[event.data.seat];
    if (!p || p.joined) return;      // повтор у вошедшего — только на экране
    touching = true; scene.join(p.id);
  });
  // Сцена изменилась: экран узнаёт, кто вошёл (чужие предметы зажигаются); подписи в списке — с отметкой входа.
  // Игрока этого экрана впустили кнопкой или сбор начали заново — экран открывается заново в нужном состоянии.
  function syncTablet() {
    if (who.options.length !== scene.players.length) return;
    scene.players.forEach((p, i) => { who.options[i].text = `${i + 1}. ${p.name}${p.joined ? (p.gender === 'f' ? ' — вошла' : ' — вошёл') : ''}`; });
    if (tablet.contentWindow) tablet.contentWindow.postMessage({ritualJoined: joinedSeats()}, '*');
    const joined = !!scene.players[held].joined;
    again.hidden = !joined;
    if (joined === heldIn) return;
    if (touching && joined) { heldIn = true; touching = false; }      // вошёл своим касанием: экран уже «после касания»
    else if (!touching) openTablet(held);
  }

  function start(saved) {
    if (scene) scene.destroy();
    scene = null;
    byId('party').hidden = true;
    if (saved) {
      pick.count = saved.players.length;
      if (Signs.has(saved.sign)) pick.sign = saved.sign;
      if (scenes.intro.some(s => s.id === saved.intro)) pick.intro = saved.intro;
      if (scenes.room.some(s => s.id === saved.room)) pick.room = saved.room;
    }
    if (!Signs.has(pick.sign)) pick.sign = Signs.DEFAULT;
    sync();
    const players = saved ? saved.players.map(p => ({gender: gender(p.name), ...p})) : names.slice(0, pick.count).map((name, i) => ({id: String(i), name, gender: gender(name)}));
    // шкала обучения как на телевизоре: восемь делений и значки дел по делениям
    scene = new Scene(byId('scene'), {
      players, title: 'ШТРИХ', steps, sign: pick.sign, intro: pick.intro, room: pick.room, segments: 8, trail: path.trail,
      onChange: () => { save(); refresh(); }, onPhase: refresh, onComplete: party
    });
    if (!saved) players.forEach(p => scene.updatePlayer(p.id, change('0'), true));      // все начинают с «Выбирает имя»
    roster(saved ? players : scene.players);      // у сохранённой репетиции этапы — из сохранения
    if (saved) scene.restore(saved);
    if (scene.phase === 'complete') party();
    whoList(); openTablet(held);      // экран того же игрока, что был выбран
    scene.setReducedMotion(byId('reduced').checked);
    scene.setSpeed(speeds[byId('speed').value]);
    // Sound is on by default; a browser that holds audio back starts it on the first click or key press.
    scene.setMusic(byId('music').checked);
    scene.setSound(byId('sound').checked).catch(() => { byId('status').textContent = 'Браузер не включил звук. Нажмите на «Звук» ещё раз.'; });
    refresh(); save();
  }

  byId('reset').addEventListener('click', () => start());
  byId('join-all').addEventListener('click', () => scene.players.forEach(p => scene.join(p.id)));
  byId('all-ready').addEventListener('click', () => {
    scene.players.forEach(p => scene.updatePlayer(p.id, change(READY)));
    rows.forEach(row => { row.step.value = READY; });
  });
  byId('sound').addEventListener('change', async () => {
    try { await scene.setSound(byId('sound').checked); }
    catch { byId('sound').checked = false; byId('status').textContent = 'Браузер не включил звук. Попробуйте ещё раз.'; }
    if (!touching) openTablet(held);      // звук экрана игрока — тем же переключателем
  });
  byId('music').addEventListener('change', () => scene.setMusic(byId('music').checked));
  function showSpeed() {
    const k = speeds[byId('speed').value], text = String(k).replace('.', ',') + '×';
    byId('speed-out').value = text;
    byId('speed').setAttribute('aria-valuetext', text);
    if (scene) scene.setSpeed(k);
  }
  try {
    const kept = speeds.indexOf(Number(localStorage.getItem(speedKey)));
    if (kept >= 0) byId('speed').value = kept;
  } catch { /* обычная скорость */ }
  showSpeed();
  byId('speed').addEventListener('input', () => {
    showSpeed();
    try { localStorage.setItem(speedKey, String(speeds[byId('speed').value])); } catch { /* без хранилища скорость просто не запомнится */ }
  });
  byId('reduced').checked = matchMedia('(prefers-reduced-motion: reduce)').matches;
  byId('reduced').addEventListener('change', () => {
    scene.setReducedMotion(byId('reduced').checked);
    if (!touching) openTablet(held);
  });
  // Шаблоны сворачиваются: сцена и экран игрока занимают всю ширину. Выбор запоминается.
  function wide(on) {
    document.querySelector('.rl-main').classList.toggle('is-wide', on);
    byId('side').hidden = on;
    byId('wide').setAttribute('aria-expanded', String(!on));
    byId('wide').querySelector('span').textContent = on ? 'Показать шаблоны' : 'Свернуть шаблоны';
  }
  byId('wide').addEventListener('click', () => {
    const on = !byId('side').hidden;
    wide(on);
    try { localStorage.setItem(wideKey, on ? '1' : ''); } catch { /* без хранилища выбор просто не запомнится */ }
  });
  try { wide(localStorage.getItem(wideKey) === '1'); } catch { /* шаблоны открыты */ }
  byId('full').addEventListener('click', async () => {
    try { await byId('preview').requestFullscreen(); }
    catch { byId('status').textContent = 'Полноэкранный режим недоступен в этом браузере.'; }
  });

  countSwitch(); gallery('intro'); gallery('room'); signTiles();
  let remembered = null;
  try { remembered = byId(localStorage.getItem(tabKey)); } catch { /* первая вкладка */ }
  openTab(tabs.includes(remembered) ? remembered : tabs[0]);

  let saved;
  try {
    const parsed = JSON.parse(localStorage.getItem(key));
    if (parsed && Array.isArray(parsed.players) && parsed.players.length >= 3 && parsed.players.length <= 8
      && parsed.players.every(p => p && typeof p.id === 'string' && typeof p.name === 'string')
      && new Set(parsed.players.map(p => p.id)).size === parsed.players.length) saved = parsed;
  } catch { /* An empty or obsolete rehearsal starts a new sky. */ }
  // Ссылка со страницы Мастера («Посмотреть выбранное в репетиции») открывает новую репетицию с его выбором.
  const asked = new URLSearchParams(location.search);
  if (['intro', 'room', 'sign', 'count'].some(name => asked.has(name))) {
    saved = undefined;
    if (scenes.intro.some(s => s.id === asked.get('intro'))) pick.intro = asked.get('intro');
    if (scenes.room.some(s => s.id === asked.get('room'))) pick.room = asked.get('room');
    if (Signs.has(asked.get('sign'))) pick.sign = asked.get('sign');
    const count = Number(asked.get('count'));
    if (count >= 3 && count <= 8) pick.count = count;
  }
  window.ritualLab = {get scene() { return scene; }};      // для снимков и проверок из консоли
  start(saved);
})();
