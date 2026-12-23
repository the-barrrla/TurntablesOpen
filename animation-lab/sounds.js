(() => {
let ctx;
const cards = [];
const setPlaying = card => cards.forEach(c => c.classList.toggle('playing', c === card));
const status = document.querySelector('#status');
const stop = () => { if (window.SoundStage) SoundStage.stop(); if (ctx) { ctx.close(); ctx = null; } };
// режим нажатия: только звук или звук вместе с анимацией сайта, которая его издаёт (sounds-stage.js); выбор живёт на этом устройстве
const MODE_KEY = 'lab:sounds-mode';
// страница «Что нового» (whats-new.html) задаёт свой список: window.LAB_GROUPS = [[заголовок, [[звук, название, пояснение], …], вступление], …];
// там звук по умолчанию идёт вместе с анимацией
const ONLY = window.LAB_GROUPS || null;
const animMode = () => { try { const v = localStorage.getItem(MODE_KEY); return !!window.SoundStage && (v ? v === 'anim' : !!ONLY); } catch (e) { return !!ONLY && !!window.SoundStage; } };
// несколько вариантов на один звук (просьба Мастера 18.12.2026: «выбирать несколько вариантов на этой странице») — сайт возьмёт их вразнобой.
// Хранится на этом устройстве: lab:multi:<звук> = [версии]; попадает в «Скопировать выбор» вместо одной выбранной версии
const MULTI = 'lab:multi:';
const multiGet = k => { try { const v = JSON.parse(localStorage.getItem(MULTI + k) || '[]'); return Array.isArray(v) ? v : []; } catch (e) { return []; } };
const multiSet = (k, v) => { try { if (v.length) localStorage.setItem(MULTI + k, JSON.stringify(v)); else localStorage.removeItem(MULTI + k); return true; } catch (e) { return false; } };
const multiKeys = () => { try { return Object.keys(localStorage).filter(x => x.startsWith(MULTI)).map(x => x.slice(MULTI.length)).filter(k => FX.TUNES[k] && multiGet(k).length); } catch (e) { return []; } };
const versionLabel = (k, id) => FX.soundVersionLabel ? FX.soundVersionLabel(k, id) : id;
// один список на всё: звуки (ai-candidates.js) и финалы (fin-candidates.js)
(() => {
 const host = document.querySelector('.sounds-actions'), st = document.querySelector('#status'); if (!host || !window.LAB_COPY) return;
 const b = document.createElement('button'); b.type = 'button'; b.className = 'btn btn-ghost'; b.textContent = 'Скопировать выбор'; b.dataset.copyPicks = '';
 b.onclick = () => {
  const multi = multiKeys();
  const lines = window.LAB_COPY.flatMap(f => f()).filter(x => !multi.some(k => x.startsWith(k + ' — ')))
    .concat(multi.map(k => { const v = multiGet(k); return k + ' — ' + v.map(id => versionLabel(k, id)).join(', ') + (v.length > 1 ? ' (вразнобой)' : ''); }));
  const fins = lines.filter(x => x.startsWith('fin-')).length;
  const text = lines.length ? lines.join('\n') + '\nостальные — как сейчас' : 'Ничего не выбрано: всё — как сейчас';
  (navigator.clipboard ? navigator.clipboard.writeText(text) : Promise.reject()).then(() => { st.textContent = `Скопировано: звуков — ${lines.length - fins}, финалов — ${fins}`; },
   () => window.prompt('Скопируйте выбор', text));
 };
 host.insertBefore(b, st);
})();
document.querySelector('#stop').onclick = () => { stop(); setPlaying(null); document.querySelector('#status').textContent = 'Остановлено'; };
// Звуки, которые Мастер уже выбрал и которые сайт играет файлом (static/fx-picks.js), — в самом низу, в «Уже на сайте», и только то,
// что играет сайт: сама запись, а у звука с несколькими записями — «Вразнобой» и каждая отдельно. Старые версии и варианты не показываются
// (просьба Мастера 18.12.2026). Кроме звуков, для которых ещё ищем варианты (OPEN). В наборе «Старые» всё как раньше
const OPEN = new Set(['dmg-gun', 'dmg-gun-big', 'dmg-gun-burst', 'dmg-gun-shot', 'dmg-gun-laser', 'dmg-gun-antimatter', 'shock', 'shock-daze', 'wound', 'downtime', 'downtime-lit', 'downtime-slot', 'downtime-good', 'downtime-bad', 'downtime-fly', 'downtime-end', 'crit-hit', 'shape-enter', 'shape-revert', 'level', 'loot-stow', 'coins-count', 'jt-new', 'jt-drop', 'jt-open']);                         // сюда — звук, выбранный на сайт, если Мастер просит для него новые варианты
const DONE_TITLE = 'Уже на сайте';
// финалы звучат файлами с 22.12.2026, но варианты для них Мастер ещё не выбирал — они остаются в своей группе со всеми версиями
// удары и урон звучат файлами с 23.12.2026 (static/sounds/hit), и их Мастер тоже ещё не выбирал; уже выбраны иммунитет, крит и кара
const PICKED = new Set(['fin-crater', 'dmg-block', 'dmg-crit', 'dmg-sp-divine-smite']);
const isOpen = key => OPEN.has(key) || (/^(fin|dmg)-/.test(key) && !PICKED.has(key));
const done = key => !!(FX.pickKinds && FX.soundSet && FX.soundSet() === 'new' && !isOpen(key) && FX.pickKinds().includes(key));
const addSound = (key, host) => {
 const name = names[key] || key;
 const card = document.createElement('div'); card.className = 'sound-card'; cards.push(card);
 const b = document.createElement('button'); b.type = 'button'; b.className = 'sound-play';
 b.innerHTML = '<span class="sound-ico" aria-hidden="true">▶</span><span class="sound-name"></span>';
 b.querySelector('.sound-name').textContent = name;
 const play = async () => {
   stop(); const Audio = window.AudioContext || window.webkitAudioContext;
   if (!Audio) { status.textContent = 'Браузер не поддерживает звук'; return; }
   const current = ctx = new Audio();
   try {
     await current.resume(); if (ctx !== current) return;
     // анимация ждёт, пока вариант загрузится (не дольше 3 с): тогда удар в звуке совпадает с картинкой и в первый раз
     if (animMode() && FX.soundReady) { await Promise.race([FX.soundReady(key, current), new Promise(ok => setTimeout(ok, 3000))]); if (ctx !== current) return; }
     const anim = animMode() && SoundStage.run(key, current);
     if (!anim) FX.TUNES[key](current, 'normal');
     status.textContent = 'Играет: ' + name + (anim ? ' — анимация ' + SoundStage.where(key) : animMode() ? ' — у этого звука нет анимации' : ''); setPlaying(card);
   }
   catch (e) { status.textContent = 'Не удалось воспроизвести звук'; }
 };
 b.onclick = play; card.append(b);
 if (notes[key]) { const p = document.createElement('p'); p.className = 'sound-note'; p.textContent = notes[key]; card.append(p); }
 if (animMode() && !SoundStage.has(key)) {
   card.classList.add('no-anim'); b.title = 'У этого звука нет анимации: играет только звук';
   const tag = document.createElement('span'); tag.className = 'sound-tag'; tag.textContent = 'только звук'; b.append(tag);
 }
 let ids = FX.soundVersionIds ? FX.soundVersionIds(key) : Object.keys(FX.soundVersions[key] || {});
 if (done(key)) {
   const site = ids.filter(id => id === 'pick' || /^take-\d+$/.test(id)); ids = site.length ? site : ids.slice(0, 1);      // у финала версия сайта — первая
   if (!ids.includes(FX.soundVersion(key))) FX.setSoundVersion(key, ids[0]);      // на этом устройстве была выбрана старая версия — теперь та, что на сайте
 }
 if (FX.soundVersions[key] && !ids.length) { card.classList.add('sound-off'); b.disabled = true; b.title = 'В наборе «Старые» здесь тихо'; }
 if (ids.length > 1) {
   card.classList.add('has-versions');
   const label = id => FX.soundVersionLabel ? FX.soundVersionLabel(key, id) : ((FX.soundVersionNames || {})[id] || id);
   const choose = id => {
     if (!FX.setSoundVersion(key, id)) { status.textContent = 'Не удалось сохранить выбор'; return false; }
     return true;
   };
   if (ids.length <= 3) {
     // до трёх версий — кнопки в самой карточке
     const seg = document.createElement('div'); seg.className = 'seg sound-seg'; seg.setAttribute('role', 'group'); seg.setAttribute('aria-label', 'Версия звука: ' + name);
     const buttons = ids.map(value => {
       const vb = document.createElement('button'); vb.type = 'button'; vb.textContent = label(value); vb.dataset.value = value;
       vb.onclick = () => { if (choose(value)) { mark(); play(); } };
       seg.append(vb); return vb;
     });
     const mark = () => buttons.forEach(vb => vb.setAttribute('aria-pressed', vb.dataset.value === FX.soundVersion(key) ? 'true' : 'false'));
     mark(); card.append(seg);
   } else {
     // больше трёх — выпадающий список в том же углублении
     card.classList.add('has-dropdown');
     const dd = document.createElement('div'); dd.className = 'sound-dd';
     // стрелки по бокам — соседняя версия без раскрытия списка (по кругу); стрелки ← → на клавиатуре делают то же
     const step = dir => { const i = ids.indexOf(FX.soundVersion(key)); const v = ids[(Math.max(0, i) + dir + ids.length) % ids.length]; if (choose(v)) { mark(); close(); play(); } };
     const arrow = (dir, text, title) => { const x = document.createElement('button'); x.type = 'button'; x.className = 'sound-step'; x.textContent = text; x.title = title; x.setAttribute('aria-label', title + ': ' + name); x.onclick = () => step(dir); return x; };
     const prev = arrow(-1, '‹', 'Предыдущая версия'), next = arrow(1, '›', 'Следующая версия');
     const head = document.createElement('button'); head.type = 'button'; head.className = 'sound-dd-head';
     head.setAttribute('aria-haspopup', 'listbox'); head.setAttribute('aria-expanded', 'false');
     const list = document.createElement('ul'); list.className = 'sound-dd-list'; list.setAttribute('role', 'listbox'); list.hidden = true;
     const items = ids.map(value => {
       const li = document.createElement('li'); li.setAttribute('role', 'option'); li.tabIndex = -1; li.dataset.value = value; li.textContent = label(value);
       const pick = () => { if (choose(value)) { mark(); close(); play(); } };
       li.onclick = pick; li.onkeydown = e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); pick(); } else if (e.key === 'Escape') { close(); head.focus(); } else if (e.key === 'ArrowDown') { e.preventDefault(); (li.nextElementSibling || li).focus(); } else if (e.key === 'ArrowUp') { e.preventDefault(); (li.previousElementSibling || li).focus(); } };
       list.append(li); return li;
     });
     const mark = () => {
       const cur = FX.soundVersion(key);
       head.innerHTML = '<span class="muted">Версия:</span> <b></b><span class="sound-dd-arrow" aria-hidden="true">▾</span>';
       head.querySelector('b').textContent = label(cur);
       items.forEach(li => li.setAttribute('aria-selected', li.dataset.value === cur ? 'true' : 'false'));
     };
     const close = () => { list.hidden = true; head.setAttribute('aria-expanded', 'false'); card.classList.remove('dd-open'); };
     const open = () => {
       document.querySelectorAll('.sound-card.dd-open').forEach(c => c.querySelector('.sound-dd-head').click());
       list.hidden = false; head.setAttribute('aria-expanded', 'true'); card.classList.add('dd-open');
       const sel = items.find(li => li.getAttribute('aria-selected') === 'true'); (sel || items[0]).focus();
     };
     head.onclick = () => list.hidden ? open() : close();
     head.onkeydown = e => { if (e.key === 'ArrowLeft' || e.key === 'ArrowRight') { e.preventDefault(); step(e.key === 'ArrowLeft' ? -1 : 1); } };
     document.addEventListener('click', e => { if (!dd.contains(e.target)) close(); });
     const bar = document.createElement('div'); bar.className = 'sound-dd-bar'; bar.append(prev, head, next);
     mark(); dd.append(bar, list); card.append(dd);
   }
 }
 // «В выбор»: копит несколько версий звука; ★ в списке — уже в выборе. У звуков «Уже на сайте» не нужен
 if (ids.length > 1 && !done(key)) {
   const box = document.createElement('div'); box.className = 'sound-multi';
   const tog = document.createElement('button'); tog.type = 'button'; tog.className = 'sound-multi-add';
   const chips = document.createElement('div'); chips.className = 'sound-multi-chips';
   const paint = () => {
     const sel = multiGet(key).filter(id => ids.includes(id)), cur = FX.soundVersion(key), on = sel.includes(cur);
     tog.textContent = on ? '✓ «' + versionLabel(key, cur) + '» в выборе' : '+ В выбор: «' + versionLabel(key, cur) + '»';
     tog.setAttribute('aria-pressed', on ? 'true' : 'false');
     chips.textContent = '';
     sel.forEach(id => {
       const chip = document.createElement('span'); chip.className = 'sound-chip';
       const go = document.createElement('button'); go.type = 'button'; go.textContent = versionLabel(key, id); go.title = 'Послушать';
       go.onclick = () => { const el = card.querySelector('[data-value="' + id + '"]'); if (el) el.click(); };
       const del = document.createElement('button'); del.type = 'button'; del.className = 'sound-chip-x'; del.textContent = '×';
       del.title = 'Убрать из выбора'; del.setAttribute('aria-label', 'Убрать из выбора: ' + versionLabel(key, id));
       del.onclick = e => { e.stopPropagation(); multiSet(key, multiGet(key).filter(x => x !== id)); paint(); };
       chip.append(go, del); chips.append(chip);
     });
     card.querySelectorAll('[data-value]').forEach(el => el.classList.toggle('in-multi', sel.includes(el.dataset.value)));
     card.classList.toggle('has-multi', sel.length > 0);
   };
   tog.onclick = e => {
     e.stopPropagation();
     const cur = FX.soundVersion(key), sel = multiGet(key);
     const next = sel.includes(cur) ? sel.filter(x => x !== cur) : sel.concat([cur]);
     if (!multiSet(key, next)) { status.textContent = 'Не удалось сохранить выбор'; return; }
     status.textContent = name + ': в выборе ' + next.length; paint();
   };
   card.addEventListener('click', () => setTimeout(paint));          // версию сменили стрелкой или списком — кнопка пишет новую
   box.append(tog, chips); card.append(box); paint();
 }
 host.append(card);
};
const groups = [["Бой", [["combat", "Начало боя"], ["combat-end", "Конец боя"], ["turn", "Ваш ход"], ["hit", "Удар"], ["light-hit", "Лёгкий удар"], ["heavy", "Тяжёлый удар"], ["shield", "Удар принял щит"], ["shield-soft", "Щит: лёгкий удар"], ["dmg-block", "Удар заблокирован"], ["dmg-crit", "Критический удар"], ["crit", "Натуральная 20"], ["nat20", "Натуральная 20: сцена"], ["fumble", "Натуральная 1"], ["nat1", "Натуральная 1: сцена"], ["heal", "Лечение"]]], ["Здоровье героя", [["down", "Падение до 0 хитов"], ["death-ok", "Спасбросок от смерти: успех"], ["death-fail", "Спасбросок от смерти: провал"], ["death-crit", "Спасбросок от смерти: 20"], ["death-crit-fail", "Спасбросок от смерти: 1"], ["stable", "Герой стабилизирован"], ["stable-set", "Стабилизация закреплена"], ["rise", "Снова в строю"], ["death", "Гибель героя"], ["resurrect", "Воскрешение"], ["shock", "Массивный урон: упал до 0"], ["shock-daze", "Массивный урон: ошеломлён, нет реакций"], ["wound", "Длительная травма"]]], ["Состояния и броски", [["cond", "Наложено состояние"], ["clear", "Состояние снято"], ["conc-start", "Начало концентрации"], ["conc-held", "Концентрация удержана"], ["conc", "Срыв концентрации"], ["save-ok", "Спасбросок выдержан"], ["save-fail", "Спасбросок провален"], ["insp", "Вдохновение получено"], ["insp-spend", "Вдохновение использовано"], ["exh", "Истощение"], ["exh-warn", "Истощение 5: опасно"], ["exh-off", "Истощение снято"], ["shape-enter", "Облик зверя: превращение"], ["shape-revert", "Облик спал"]]], ["Перерыв, карта, чат", [["break-min", "Перерыв: осталась минута"], ["break-end", "Перерыв окончен"], ["steps", "Отряд шагнул по карте"], ["dice", "Бросок вписан"], ["handout", "Раздаточный материал"], ["chat", "Сообщение в чате"], ["chat-send", "Своё сообщение отправлено"]]], ["Интерфейс", [["ui-success", "Готово"], ["ui-warn", "Предупреждение"], ["ui-error", "Ошибка"], ["ui-click", "Вкладка, переключатель"], ["ui-select", "Выбор плитки"], ["ui-menu", "Меню «⋯» и «?»"], ["ui-sheet", "Шторка на телефоне"], ["ui-next", "«Далее»"], ["ui-back", "«Назад»"], ["ui-delete", "Удалено"], ["ui-undo", "«Вернуть»"], ["ui-hp", "± хиты, цифры"], ["ui-pickup", "Фишку взяли"], ["ui-place", "Фишку поставили"], ["ui-light", "Тема стала светлой"], ["ui-dark", "Тема стала тёмной"], ["ui-offline", "Связь пропала"], ["ui-online", "Связь вернулась"], ["ui-upload", "Файл загружен"], ["ui-rating", "Оценка сессии"]]], ["Сессия и отряд", [["session", "Начало сессии"], ["session-end", "Конец сессии"], ["rest-short", "Короткий отдых"], ["rest-long", "Долгий отдых"], ["level-flag", "Новый уровень: сцена со знаменем"], ["level", "Новый уровень: на карточке"], ["loot", "Новая добыча"], ["quest-seal", "Задание выполнено: сцена"], ["jt-stamp", "Журнал: печать на записи"], ["jt-drop", "Журнал: запись отложена"], ["jt-open", "Журнал: запись снова открыта"], ["jt-new", "Журнал: новая запись"], ["stamp", "Печать «Выполнено» (прежняя сцена)"], ["ping", "Уведомление"], ["message", "Сообщение"]]], ["Простой на телевизоре", [["downtime", "Простой начался"], ["downtime-lit", "Окно зажглось"], ["downtime-slot", "Ячейка броска"], ["downtime-good", "Удача"], ["downtime-bad", "Неудача"], ["downtime-fly", "Полёт дней"], ["downtime-end", "Утро и итоги"]]], ["Ближний бой", [["dmg-blade", "Меч, клинок"], ["dmg-scimitar", "Скимитар, серп: быстрый взмах"], ["dmg-scimitar-2", "Парные клинки: два взмаха"], ["dmg-greatsword", "Двуручный меч, глефа"], ["dmg-chop", "Топор, рубящий удар"], ["dmg-whip", "Хлыст"], ["dmg-stab", "Колющий удар"], ["dmg-stab-2", "Кинжал: два укола"], ["dmg-rapier", "Рапира: три укола"], ["dmg-sting", "Жало"], ["dmg-lance", "Копьё, пика"], ["dmg-tines", "Трезубец"], ["dmg-pick", "Кирка, клевец"], ["dmg-flail", "Цеп"], ["dmg-flail-2", "Цеп: два удара"], ["dmg-bash", "Дубина, дробящий удар"], ["dmg-club", "Дубина"], ["dmg-staff", "Боевой посох: два удара"], ["dmg-maul", "Молот"], ["dmg-punch", "Кулак"], ["dmg-kick", "Пинок"], ["dmg-headbutt", "Удар головой"], ["dmg-flurry", "Шквал ударов"], ["dmg-shield", "Удар щитом"], ["dmg-improvised", "Подручный предмет"], ["dmg-bite", "Укус"], ["dmg-claws", "Когти"], ["dmg-slam", "Удар чудовища: лапа, хвост"], ["dmg-tentacle", "Щупальце"], ["dmg-squeeze", "Сдавливание"], ["dmg-slamground", "Удар о землю"], ["dmg-sneak", "Скрытая атака"]]], ["Дальний бой и метание", [["dmg-arrow", "Стрела"], ["dmg-arrow-long", "Стрела из длинного лука"], ["dmg-bolt", "Арбалетный болт"], ["dmg-bolt-hand", "Ручной арбалет"], ["dmg-bolt-heavy", "Тяжёлый арбалет"], ["dmg-dart", "Дротик"], ["dmg-needle", "Игла"], ["dmg-sling", "Праща"], ["dmg-javelin", "Метательное копьё"], ["dmg-trident", "Брошенный трезубец"], ["dmg-dagger", "Брошенный кинжал"], ["dmg-axe-thrown", "Метательный топор"], ["dmg-hammer-thrown", "Брошенный молот"], ["dmg-flask-fire", "Склянка с огнём"], ["dmg-flask-oil", "Склянка с маслом"], ["dmg-flask-holy", "Святая вода"], ["dmg-torch", "Факел"], ["dmg-gun", "Пистоль и револьвер"], ["dmg-gun-big", "Мушкет и охотничья винтовка"], ["dmg-gun-burst", "Очередь"], ["dmg-gun-shot", "Дробовик"], ["dmg-gun-laser", "Лазер"], ["dmg-gun-antimatter", "Винтовка на антиматерии"]]], ["Виды урона", [["dmg-fire", "Огонь"], ["dmg-cold", "Холод"], ["dmg-lightning", "Электричество"], ["dmg-thunder", "Звук (гром)"], ["dmg-acid", "Кислота"], ["dmg-poison", "Яд"], ["dmg-necrotic", "Некротическая энергия"], ["dmg-radiant", "Излучение"], ["dmg-force", "Силовое поле"], ["dmg-psychic", "Психическая энергия"]]], ["Заклинания", [["dmg-sp-fire-bolt", "Огненный снаряд"], ["dmg-sp-produce-flame", "Создание пламени"], ["dmg-sp-acid-splash", "Брызги кислоты"], ["dmg-sp-acid-arrow", "Кислотная стрела"], ["dmg-sp-poison-spray", "Ядовитые брызги"], ["dmg-sp-guiding-bolt", "Направляющий снаряд"], ["dmg-sp-eldritch-blast", "Мистический заряд"], ["dmg-sp-ray-of-frost", "Луч холода"], ["dmg-sp-scorching-ray", "Палящий луч"], ["dmg-sp-disintegrate", "Распад"], ["dmg-sp-sacred-flame", "Священное пламя"], ["dmg-sp-sunbeam", "Солнечный луч"], ["dmg-sp-moonbeam", "Лунный луч"], ["dmg-sp-flame-strike", "Огненный столп"], ["dmg-sp-lightning-bolt", "Молния"], ["dmg-sp-call-lightning", "Призыв молнии"], ["dmg-sp-chain-lightning", "Цепная молния"], ["dmg-sp-shocking-grasp", "Электрическое прикосновение"], ["dmg-sp-chill-touch", "Ледяное прикосновение"], ["dmg-sp-vampiric-touch", "Вампирское прикосновение"], ["dmg-sp-inflict-wounds", "Нанесение ран"], ["dmg-sp-harm", "Вред"], ["dmg-sp-vicious-mockery", "Злая насмешка"], ["dmg-sp-magic-missile", "Волшебная стрела"], ["dmg-sp-burning-hands", "Огненные ладони"], ["dmg-sp-thunderwave", "Волна грома"], ["dmg-sp-hellish-rebuke", "Адское возмездие"], ["dmg-sp-spiritual-weapon", "Духовное оружие"], ["dmg-sp-spirit-guardians", "Духи-хранители"], ["dmg-sp-fireball", "Огненный шар"], ["dmg-sp-heat-metal", "Раскалённый металл"], ["dmg-sp-ice-storm", "Ледяная буря"], ["dmg-sp-cone-of-cold", "Конус холода"], ["dmg-sp-fire-storm", "Огненный шторм"], ["dmg-sp-wall-of-fire", "Огненная стена"], ["dmg-sp-cloudkill", "Облако смерти"], ["dmg-sp-stinking-cloud", "Зловонное облако"], ["dmg-sp-finger-of-death", "Палец смерти"], ["dmg-sp-circle-of-death", "Круг смерти"], ["dmg-sp-blight", "Увядание"], ["dmg-sp-meteor-swarm", "Град метеоритов"], ["dmg-sp-prismatic-spray", "Призматические брызги"], ["dmg-sp-power-word-kill", "Слово силы: смерть"], ["dmg-sp-storm-of-vengeance", "Буря возмездия"], ["dmg-sp-shatter", "Дребезги"], ["dmg-sp-earthquake", "Землетрясение"], ["dmg-sp-phantasmal-killer", "Фантомный убийца"], ["dmg-sp-weird", "Жуть"], ["dmg-sp-flame-blade", "Пылающий клинок"], ["dmg-sp-branding-smite", "Клеймящая кара"], ["dmg-sp-divine-smite", "Божественная кара"]]], ["Дыхание чудовищ", [["dmg-breath-fire", "Дыхание: огонь"], ["dmg-breath-cold", "Дыхание: холод"], ["dmg-breath-lightning", "Дыхание: молния"], ["dmg-breath-thunder", "Дыхание: гром"], ["dmg-breath-acid", "Дыхание: кислота"], ["dmg-breath-poison", "Дыхание: яд"], ["dmg-breath-necrotic", "Дыхание: некротика"], ["dmg-breath-radiant", "Дыхание: свет"], ["dmg-breath-force", "Дыхание: силовое поле"], ["dmg-breath-psychic", "Дыхание: психика"]]], ["Финалы добивания врагов", [["fin-cut", "Финал: Разрез мечом"], ["fin-cleave", "Финал: Двуручный меч: разрублена до пола"], ["fin-fan", "Финал: Брошенный кинжал: страницы"], ["fin-chop", "Финал: Раскол топором"], ["fin-whip", "Финал: Кнут: три щелчка"], ["fin-pierce", "Финал: Укол кинжалом"], ["fin-rapier", "Финал: Рапира: три укола"], ["fin-impale", "Финал: Копьё насквозь"], ["fin-trident", "Финал: Трезубец"], ["fin-pinned", "Финал: Стрела: прибита"], ["fin-longbow", "Финал: Длинный лук: навылет вдоль строки"], ["fin-dart", "Финал: Дротик, ручной арбалет"], ["fin-bolt", "Финал: Болт арбалета"], ["fin-rubble", "Финал: Кирка: обломки"], ["fin-flail", "Финал: Кистень и моргенштерн: два удара"], ["fin-sling", "Финал: Камень из пращи"], ["fin-squash", "Финал: Булава: раздавлена"], ["fin-smash", "Финал: Молот: сокрушена"], ["fin-stool", "Финал: Подручное оружие: табурет"], ["fin-launch", "Финал: Нокаут: вылет за край"], ["fin-kick", "Финал: Удар ногой: в небо"], ["fin-headbutt", "Финал: Удар головой: звёздочки"], ["fin-bash", "Финал: Удар щитом: смята"], ["fin-pixels", "Финал: Шквал ударов"], ["fin-ko", "Финал: Оглушён (враг жив)"], ["fin-grapple", "Финал: Захват, удушение"], ["fin-squeeze", "Финал: Сдавливание, питон"], ["fin-claws", "Финал: Когти"], ["fin-bite", "Финал: Укус"], ["fin-sting", "Финал: Жало с ядом"], ["fin-drag", "Финал: Щупальце утащило"], ["fin-breath-fire", "Финал: Дыхание: огонь"], ["fin-breath-cold", "Финал: Дыхание: холод"], ["fin-breath-acid", "Финал: Дыхание: кислота"], ["fin-breath-poison", "Финал: Дыхание: яд"], ["fin-breath-lightning", "Финал: Дыхание: молния"], ["fin-breath-thunder", "Финал: Дыхание: звук"], ["fin-breath-necrotic", "Финал: Дыхание: некротика"], ["fin-breath-radiant", "Финал: Дыхание: излучение"], ["fin-breath-force", "Финал: Дыхание: сила"], ["fin-breath-psychic", "Финал: Дыхание: психика"], ["fin-ash", "Финал: Огонь: сгорание"], ["fin-pillar", "Финал: Удар пламени: столп с неба"], ["fin-lava", "Финал: Лава: утонула"], ["fin-shatter", "Финал: Холод: раскол льда"], ["fin-charred", "Финал: Молния: обуглена"], ["fin-blast", "Финал: Гром: взрыв волной"], ["fin-melt", "Финал: Кислота: оплавлена"], ["fin-wilt", "Финал: Яд: увяла"], ["fin-wither", "Финал: Некротика: иссушена"], ["fin-skull", "Финал: Палец смерти: проглочена черепом"], ["fin-radiate", "Финал: Излучение: рассеяна светом"], ["fin-smite", "Финал: Божественная кара"], ["fin-moon", "Финал: Лунный луч"], ["fin-spirits", "Финал: Духовные стражи"], ["fin-implode", "Финал: Силовое поле"], ["fin-crt", "Финал: Психический урон"], ["fin-explode", "Финал: Огненный шар"], ["fin-crater", "Финал: Метеоритный дождь"], ["fin-disintegrate", "Финал: Распад"], ["fin-antimatter", "Финал: Антиматерия: втянута в сферу"], ["fin-glass", "Финал: Дребезги"], ["fin-quake", "Финал: Землетрясение"], ["fin-wave", "Финал: Волна грома"], ["fin-storm", "Финал: Гроза мщения"], ["fin-holes", "Финал: Волшебная стрела: дыры"], ["fin-eldritch", "Финал: Мистический заряд: три луча"], ["fin-rainbow", "Финал: Радужные брызги"], ["fin-hush", "Финал: Слово силы: смерть"], ["fin-sneak", "Финал: Скрытая атака"], ["fin-sink", "Финал: Падение с высоты"], ["fin-drown", "Финал: Утопление"], ["fin-spikes", "Финал: Шипы ловушки"], ["fin-gun", "Финал: пистоль и револьвер"], ["fin-gun-big", "Финал: мушкет и охотничья винтовка"], ["fin-gun-burst", "Финал: очередь"], ["fin-gun-shot", "Финал: дробовик"], ["fin-twin", "Финал: двухклинковый скимитар"], ["fin-flense", "Финал: разделочные когти"], ["fin-laser", "Финал: лазер"], ["fin-bleed", "Финал: Кровотечение"]], "Первым у каждого финала — звук ElevenLabs, который играет на сайте; дальше другие записи, варианты от 11 декабря и прежний синтез. Понравился другой — «+ В выбор» и «Скопировать выбор» вверху страницы."], ["Добыча и находки", [["crit-hit", "Критическое попадание"], ["chest-open", "Сундук открыт"], ["chest-open-rare", "Сундук: редкое"], ["chest-open-legendary", "Сундук: легендарное"], ["card-wait", "Карта ждёт"], ["card-flip-common", "Карта: обычная"], ["card-flip-uncommon", "Карта: необычная"], ["card-flip-rare", "Карта: редкая"], ["card-flip-veryrare", "Карта: очень редкая"], ["card-flip-legendary", "Карта: легендарная"], ["loot-stow", "Вещь убрана в добычу"], ["coins-count", "Счёт монет"]]], ["Ловушки и окружение", [["dmg-fall", "Падение"], ["dmg-spikes", "Шипы"], ["dmg-trap-dart", "Ловушка с дротиком"], ["dmg-boulder", "Валун"], ["dmg-trap-fire", "Струи огня"], ["dmg-env-lava", "Лава"], ["dmg-env-acid", "Кислотная ванна"], ["dmg-env-poison", "Яд изнутри"], ["dmg-env-drown", "Утопление"], ["dmg-env-cold", "Мороз"], ["dmg-env-heat", "Жара"], ["dmg-env-bleed", "Кровотечение"]]]];
if (ONLY) groups.splice(0, groups.length, ...ONLY.map(g => [g[0], g[1], g[2] || '']));
const names = {}; const notes = {}; const placed = new Set();
groups.forEach(([, list]) => list.forEach(([k, n, t]) => { names[k] = n; if (t) notes[k] = t; placed.add(k); }));
const UNUSED = new Set(['fin-sleep', 'fin-shatter-2']);      // этих звуков нынешние анимации финалов не просят
const rest = ONLY ? [] : Object.keys(FX.TUNES).filter(k => !placed.has(k) && !UNUSED.has(k));
if (rest.length) groups.push(['Прочее', rest.map(k => [k, k])]);
const root = document.querySelector('#sounds');
// набор звуков на этом устройстве: «Новые» (выбор Мастера 10 декабря 2026, static/fx-picks.js) или «Старые» — как было
const setBox = document.createElement('div'); setBox.className = 'sound-set';
setBox.innerHTML = '<span class="sound-set-t">Набор звуков на этом устройстве</span><div class="seg" role="group" aria-label="Набор звуков">' +
  '<button type="button" data-set="new">Новые</button><button type="button" data-set="old">Старые</button></div>' +
  '<p class="small muted"></p>';
document.querySelector('.sounds-head > div').append(setBox);
if (ONLY) setBox.style.display = 'none';          // на «Что нового» набор не выбирают: там только новые звуки
const markSet = () => {
 const set = FX.soundSet ? FX.soundSet() : 'old';
 setBox.querySelectorAll('[data-set]').forEach(x => x.setAttribute('aria-pressed', x.dataset.set === set ? 'true' : 'false'));
 setBox.querySelector('p').textContent = set === 'new' ? 'Звуки, выбранные Мастером 10 декабря: на карточке можно вернуть отдельному звуку старую версию.'
   : 'Как сайт звучал до 11 декабря. Новые места (интерфейс, перерыв, карта, чат) в этом наборе молчат.';
};
setBox.querySelectorAll('[data-set]').forEach(x => x.onclick = () => {
 if (!FX.setSoundSet || !FX.setSoundSet(x.dataset.set)) { status.textContent = 'Не удалось сохранить выбор'; return; }
 stop(); setPlaying(null); status.textContent = x.dataset.set === 'new' ? 'Набор: новые звуки' : 'Набор: старые звуки'; markSet(); draw();
});
markSet();
if (window.SoundStage) {
 const modeBox = document.createElement('div'); modeBox.className = 'sound-set';
 modeBox.innerHTML = '<span class="sound-set-t">При нажатии на звук</span><div class="seg" role="group" aria-label="Что играет при нажатии">' +
   '<button type="button" data-mode="sound">Только звук</button><button type="button" data-mode="anim">Звук и анимация</button></div>' +
   '<p class="small muted"></p>';
 setBox.after(modeBox);
 const markMode = () => {
   const on = animMode();
   modeBox.querySelectorAll('[data-mode]').forEach(x => x.setAttribute('aria-pressed', (x.dataset.mode === 'anim') === on ? 'true' : 'false'));
   modeBox.querySelector('p').textContent = on ? 'Вместе со звуком играет анимация сайта, которая его издаёт: эффекты карточки и финалы — на сцене в правом нижнем углу, большие сцены — на весь экран. Звуки интерфейса и чата анимации не имеют.'
     : 'Играет только звук.';
   SoundStage.show(on);
 };
 modeBox.querySelectorAll('[data-mode]').forEach(x => x.onclick = () => {
   try { localStorage.setItem(MODE_KEY, x.dataset.mode); } catch (e) { status.textContent = 'Не удалось сохранить выбор'; return; }
   stop(); setPlaying(null); status.textContent = x.dataset.mode === 'anim' ? 'Режим: звук и анимация' : 'Режим: только звук'; markMode(); draw();
 });
 markMode();
}
// вкладка «Звуки»: выбранное переезжает из своих групп в «Уже на сайте» в самом низу (на «Что нового» группы заданы вручную)
const view = () => {
 if (ONLY || !FX.pickKinds || FX.soundSet() !== 'new') return groups;
 const moved = [], seen = new Set();
 const rest = groups.map(([title, list, intro]) => [title, list.filter(x => {
   if (!done(x[0])) return true;
   if (!seen.has(x[0])) { seen.add(x[0]); moved.push(x); }
   return false;
 }), intro]);
 return moved.length ? rest.concat([[DONE_TITLE, moved, 'Выбраны Мастером и уже звучат на сайте. У каждого — только то, что играет сайт; где записей несколько, сайт берёт их вразнобой.']]) : rest;
};
const draw = () => {
 const open = new Set([...root.querySelectorAll('details[open] > summary > span')].map(s => s.textContent));
 root.textContent = ''; cards.length = 0;
 view().forEach(([title, list, intro], i) => {
 const keys = list.map(x => x[0]).filter(k => FX.TUNES[k]); if (!keys.length) return;
 const det = document.createElement('details'); det.className = 'sound-group'; if (open.size ? open.has(title) : (ONLY || i === 0)) det.open = true;
 const sum = document.createElement('summary'); sum.innerHTML = '<span></span><small class="muted"></small>';
 sum.firstChild.textContent = title; sum.lastChild.textContent = keys.length;
 const grid = document.createElement('div'); grid.className = 'sound-grid';
 keys.forEach(k => addSound(k, grid)); det.append(sum);
 if (intro) { const p = document.createElement('p'); p.className = 'sound-intro'; p.textContent = intro; det.append(p); }
 det.append(grid); root.append(det);
 });
};
draw();
document.querySelector('#groups-open').onclick = () => root.querySelectorAll('details').forEach(d => d.open = true);
document.querySelector('#groups-close').onclick = () => root.querySelectorAll('details').forEach(d => d.open = false);
window.addEventListener('pagehide', stop);
})();
