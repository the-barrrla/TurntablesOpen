/* Новый набор звуков сайта — выбор Мастера 10 декабря 2026.
   Файлы — static/sounds/ (откуда каждый — static/AUDIO_CREDITS.md). Подключается после fx.js и всех fx-*.js.
   Набор выбирается на устройстве (вкладка «Звуки» лаборатории): «Новые» — по умолчанию, «Старые» — как звучал сайт
   до 11 декабря. У звука из нового набора версия 'pick'; в наборе «Старые» она не играет, а звуки мест, которые
   раньше молчали (интерфейс, перерыв, карта, чат), молчат и теперь. Как выбирается версия — FX.soundVersion в fx.js.
   FX.sig(вид)  — событие для всех (перерыв, шаги отряда, бросок вписан): через сигналы сайта или звук телевизора.
   FX.ui(вид)   — звук интерфейса у того, кто нажал; на телевизоре молчит. */
(function () {
  'use strict';
  var FX = window.FX; if (!FX || !FX.TUNES || !FX.soundVersions) return;
  var doc = document, root = doc.documentElement;
  var BASE = new URL('sounds/', doc.currentScript.src).href;

  // вид звука → [файл в static/sounds, громкость в дБ]. Громкость подобрана по замеру (ebur128): новый звук звучит
  // так же громко, как прежний звук того же события; у новых мест интерфейса — тише уведомлений.
  // Третье число — задержка в секундах, чтобы удар в файле совпал с картинкой: печать «Выполнено» ложится на лист на 0,49 с,
  // а удар в stamp.mp3 — на 0,03 с от начала. Четвёртое — сцена идёт под музыку: если файл загрузился позже, он играет не с начала,
  // а с того места, где сцена сейчас.
  // Вместо одного файла может стоять список записей [[файл, дБ, задержка, по ходу сцены, название в лаборатории], …]: какая играет,
  // выбирает сцена или карточка (FX.take ниже), а без них — случай.
  // Выбор Мастера 18.12.2026 (круг ElevenLabs: «Ваш ход», натуральная 20, удары и щиты, «Здоровье героя»): громкость — та же, с какой
  // вариант звучал в лаборатории; файлы — те же записи. Звук начинается сразу,
  // без задержки, вместе с анимацией
  var FILES = {
    turn: ['beckon', -17.2], ping: ['ping', -15.2], message: ['message', -15.2], handout: ['reveal', -15.8],
    // начало и конец боя — по три записи ElevenLabs, выбор Мастера 17.12.2026.
    // Сцена «Бой!» начинается вместе с музыкой и идёт по тактам своей записи (static/fx-table.js, TAKES)
    combat: [['clash-1', -10, 0, true, 'ElevenLabs 1'], ['clash-2', -12.1, 0, true, 'ElevenLabs 2'], ['clash-3', -9.2, 0, true, 'ElevenLabs 3']],
    'combat-end': [['victory-1', -22.3, 0, false, 'ElevenLabs 1'], ['victory-2', -20.3, 0, false, 'ElevenLabs 2'], ['victory-3', -18, 0, false, 'ElevenLabs 3']],
    hit: ['thud', -7.1], 'light-hit': ['tap', -14.5], heal: ['stardust', -12.1],
    shield: ['ward', -26.4], 'shield-soft': ['ward-soft', -27.5], 'dmg-block': ['deflect', -14.4],
    'dmg-crit': ['crack', -13.9],                    // критический удар по карточке: вместо обычного удара (static/fx.js, CARDS.damage)
    // выстрелы — огнестрел, лазеры, антиматерия (static/fx-ranged.js, fx-spells.js), ElevenLabs, 23.12.2026: выстрел с первого мгновения, дальше его эхо.
    // Выбраны по замерам, другие записи — в лаборатории, «Что нового»
    'dmg-gun': ['gun', -9.4], 'dmg-gun-big': ['gun-big', -10.1], 'dmg-gun-burst': ['gun-burst', -12.5], 'dmg-gun-shot': ['gun-shot', -12.8],
    'dmg-gun-laser': ['gun-laser', -14.7], 'dmg-gun-antimatter': ['gun-antimatter', -10.5],
    death: ['requiem', -14],
    // сцены ран на телевизоре (static/fx-wounds.js), ElevenLabs, 22.12.2026: удар в записи — на 1,3 с, когда вспыхивает рана на силуэте.
    // Выбраны по замерам, другие записи — в лаборатории, «Что нового»
    shock: ['blow', -9.5, 0, true], 'shock-daze': ['dazed', -12.2, 0, true], wound: ['scar', -11.8, 0, true],
    // «Сцены за столом» на телевизоре (static/tv-stage.js), ElevenLabs, 24.12.2026. Появление врага: удары на 0,45 и 1,25 с, главный — на 2,7 с,
    // вместе с голосом существа; прибытие раскрывается на 2,1 с; часы беды бьют второй раз на 2,6 с, полный круг — на 3,4 с.
    // Собраны из слоёв — docs/proposals/sounds-ai/tools/eleven_stage.py
    'stage-foe-dragon': ['stage-foe-dragon', -11.3, 0, true], 'stage-foe-beast': ['stage-foe-beast', -10.7, 0, true], 'stage-foe-crawl': ['stage-foe-crawl', -12.3, 0, true],
    'stage-foe-mind': ['stage-foe-mind', -11.4, 0, true], 'stage-foe-deep': ['stage-foe-deep', -12.1, 0, true], 'stage-foe-giant': ['stage-foe-giant', -12.2, 0, true],
    'stage-foe-fiend': ['stage-foe-fiend', -9.6, 0, true], 'stage-foe-dead': ['stage-foe-dead', -10.8, 0, true], 'stage-foe-holy': ['stage-foe-holy', -13.7, 0, true],
    'stage-foe-fey': ['stage-foe-fey', -12.7, 0, true], 'stage-foe-iron': ['stage-foe-iron', -11.1, 0, true], 'stage-foe-storm': ['stage-foe-storm', -9.6, 0, true],
    'stage-foe-folk': ['stage-foe-folk', -10.9, 0, true],
    'stage-arrive': ['stage-arrive', -16.9, 0, true], 'stage-doom': ['stage-doom', -13.8, 0, true], 'stage-doom-full': ['stage-doom-full', -12.8, 0, true],
    // предмет сломан (static/fx-smash.js): готовые записи добиваний, удар в каждой — на 1,5 с сцены
    'stage-smash-wood': ['fin-stool', -10.2, 1.18, true], 'stage-smash-stone': ['fin-rubble', -10.6, 1.28, true], 'stage-smash-glass': ['shatter-1', -16.3, 1.5, true],
    'stage-smash-metal': ['fin-bash', -14.6, 1.48, true], 'stage-smash-cloth': ['fin-cut', -14, 1.42, true],
    'stage-timer': ['stage-timer', -20.3], 'stage-tick': ['stage-tick', -18.4],
    'stage-over-candle': ['stage-over-candle', -16.7, 0, true], 'stage-over-glass': ['stage-over-glass', -15.2, 0, true], 'stage-over-fuse': ['stage-over-fuse', -10.8, 0, true],
    'stage-over-flood': ['stage-over-flood', -15.2, 0, true], 'stage-over-dawn': ['stage-over-dawn', -16.1, 0, true],
    'stage-voice-ghost': ['stage-voice-ghost', -19.3, 0, true], 'stage-voice-hell': ['stage-voice-hell', -19.1, 0, true], 'stage-voice-holy': ['stage-voice-holy', -19.0, 0, true],
    'stage-voice-wild': ['stage-voice-wild', -18.7, 0, true], 'stage-voice-deep': ['stage-voice-deep', -18.9, 0, true],
    'stage-fallen': ['stage-fallen', -14.8, 0, true], 'stage-credits': ['stage-credits', -17.0, 0, true],
    // простой на телевизоре (static/downtime-tv.js), ElevenLabs, 22.12.2026: город, огонёк в окне, ячейка броска, итоги, полёт дней и утро.
    // Полёт дней собран из нот «огонька» и кончается там, где вступает утро. Выбраны по замерам, другие записи — в лаборатории, «Что нового»
    downtime: ['downtime', -17.8], 'downtime-fly': ['downtime-fly', -19.3, 0, true], 'downtime-end': ['downtime-end', -18, 0, true],
    'downtime-lit': [['downtime-lit-1', -17.1, 0, false, 'ElevenLabs 1'], ['downtime-lit-2', -15.9, 0, false, 'ElevenLabs 3']],
    'downtime-slot': [['downtime-slot-1', -10.7, 0, false, 'ElevenLabs 1'], ['downtime-slot-2', -11.3, 0, false, 'ElevenLabs 2'], ['downtime-slot-3', -12.5, 0, false, 'ElevenLabs 4']],
    'downtime-good': [['downtime-good-1', -14.6, 0, false, 'ElevenLabs 1'], ['downtime-good-2', -18, 0, false, 'ElevenLabs 2'], ['downtime-good-3', -13.8, 0, false, 'ElevenLabs 3']],
    'downtime-bad': [['downtime-bad-1', -11.6, 0, false, 'ElevenLabs 3'], ['downtime-bad-2', -12.8, 0, false, 'ElevenLabs 1']],
    // натуральная 20 на весь экран: пять записей; удар у 9, 10, 11 и 15 — около 1,05 с, когда кость встаёт, у 8 — на 0,58 с, когда она бьётся о стол
    nat20: [['jubilee-1', -18.2, 0, false, 'ElevenLabs 8'], ['jubilee-2', -17.7, 0, false, 'ElevenLabs 9'], ['jubilee-3', -16.3, 0, false, 'ElevenLabs 10'],
      ['jubilee-4', -17.5, 0, false, 'ElevenLabs 11'], ['jubilee-5', -16.3, 0, false, 'ElevenLabs 15']],
    down: ['collapse', -12.5], 'death-ok': ['glimmer', -16.4],
    'death-fail': [['gloom-1', -13.9, 0, false, 'ElevenLabs 1'], ['gloom-2', -17.1, 0, false, 'ElevenLabs 2'], ['gloom-3', -13.2, 0, false, 'ElevenLabs 3']],
    'death-crit-fail': ['abyss', -11.6],
    // воскрешение: вспышка в записи — на 1,46 с, когда сердце взрывается светом (static/fx-scenes.js)
    // воскрешение — второй выбор Мастера 18.12: семь торжественных записей вразнобой, у всех вспышка на 1,46 с, когда взрывается сердце
    resurrect: [['rebirth-1', -15.7, 0, false, 'ElevenLabs 6'], ['rebirth-2', -15.6, 0, false, 'ElevenLabs 7'], ['rebirth-3', -14.6, 0, false, 'ElevenLabs 10'], ['rebirth-4', -12.1, 0, false, 'ElevenLabs 12'], ['rebirth-5', -14.6, 0, false, 'ElevenLabs 13'], ['rebirth-6', -15.1, 0, false, 'ElevenLabs 14'], ['rebirth-7', -11.8, 0, false, 'ElevenLabs 15']],
    // «Здоровье героя» — ElevenLabs, выбор Мастера 18.12.2026; стабилизация — прежняя «Новая» и две записи ElevenLabs вразнобой
    'death-crit': ['rally', -12.8],
    stable: [['relief', -15.6, 0, false, 'Новая'], ['calm-1', -16.5, 0, false, 'ElevenLabs 1'], ['calm-2', -17.8, 0, false, 'ElevenLabs 2']],
    'stable-set': ['haven', -18.8],
    rise: [['rise-1', -15.6, 0, false, 'ElevenLabs 1'], ['rise-2', -17.5, 0, false, 'ElevenLabs 2'], ['rise-3', -18.2, 0, false, 'ElevenLabs 3']],
    // второй круг выбора, 12.12.2026 (вечер): варианты «Новый» из лаборатории. У сундуков, печати и кары — прежний синтез до главного мига
    // и джингл в этот миг, уже внутри файла, поэтому задержка не нужна
    'chest-open': ['chest', -21.5], 'chest-open-rare': ['chest-rare', -14.1], 'chest-open-legendary': ['chest-legend', -9.4],
    // финал «Метеориты»: свист на подлёте, взрыв на 0,46 с, удары на 0,76, 1,06 и 1,36 с, обвал на 1,74 с (static/fx-finales-6.js)
    'fin-crater': ['meteors', -4.6, 0, true],
    // остальные финалы добивания — ElevenLabs, 22.12.2026. Каждый звук собран под свою
    // анимацию: удар стоит на том же миге, что на экране. Другие варианты — в лаборатории
    // <финалы ElevenLabs>
    'fin-claws': ['fin-claws', -12.3, 0, true], 'fin-cut': ['fin-cut', -14, 0, true], 'fin-ash': ['fin-ash', -11.2, 0, true], 'fin-shatter': ['fin-shatter', -7.8, 0, true],
    'fin-chop': ['fin-chop', -8.5, 0, true], 'fin-whip': ['fin-whip', -13.9, 0, true], 'fin-pierce': ['fin-pierce', -11.6, 0, true], 'fin-impale': ['fin-impale', -11.1, 0, true],
    'fin-pinned': ['fin-pinned', -11.2, 0, true], 'fin-bolt': ['fin-bolt', -11.6, 0, true], 'fin-rubble': ['fin-rubble', -10.6, 0, true], 'fin-squash': ['fin-squash', -7.3, 0, true],
    'fin-smash': ['fin-smash', -9.2, 0, true], 'fin-launch': ['fin-launch', -8.3, 0, true], 'fin-pixels': ['fin-pixels', -8.5, 0, true], 'fin-glass': ['fin-glass', -11.7, 0, true],
    'fin-bite': ['fin-bite', -12.8, 0, true], 'fin-squeeze': ['fin-squeeze', -12.1, 0, true], 'fin-drag': ['fin-drag', -12.2, 0, true], 'fin-charred': ['fin-charred', -15.3, 0, true],
    'fin-blast': ['fin-blast', -9.1, 0, true], 'fin-melt': ['fin-melt', -12.5, 0, true], 'fin-wilt': ['fin-wilt', -14.9, 0, true], 'fin-wither': ['fin-wither', -16.7, 0, true],
    'fin-radiate': ['fin-radiate', -15.6, 0, true], 'fin-implode': ['fin-implode', -11.4, 0, true], 'fin-crt': ['fin-crt', -13.7, 0, true], 'fin-hush': ['fin-hush', -17.1, 0, true],
    'fin-bleed': ['fin-bleed', -6.5, 0, true], 'fin-sink': ['fin-sink', -12.7, 0, true], 'fin-explode': ['fin-explode', -10.8, 0, true], 'fin-holes': ['fin-holes', -11.7, 0, true],
    'fin-rainbow': ['fin-rainbow', -14.7, 0, true], 'fin-disintegrate': ['fin-disintegrate', -12.5, 0, true], 'fin-rapier': ['fin-rapier', -14.3, 0, true], 'fin-trident': ['fin-trident', -11, 0, true],
    'fin-flail': ['fin-flail', -14.9, 0, true], 'fin-sling': ['fin-sling', -8.6, 0, true], 'fin-stool': ['fin-stool', -10.2, 0, true], 'fin-sting': ['fin-sting', -12, 0, true],
    'fin-ko': ['fin-ko', -9, 0, true], 'fin-storm': ['fin-storm', -13.2, 0, true], 'fin-quake': ['fin-quake', -8.8, 0, true], 'fin-wave': ['fin-wave', -11.1, 0, true],
    'fin-spikes': ['fin-spikes', -12.5, 0, true], 'fin-drown': ['fin-drown', -11.4, 0, true], 'fin-gun': ['fin-gun', -8, 0, true], 'fin-gun-big': ['fin-gun-big', -11.5, 0, true],
    'fin-gun-burst': ['fin-gun-burst', -11.4, 0, true], 'fin-gun-shot': ['fin-gun-shot', -12.9, 0, true], 'fin-laser': ['fin-laser', -10.6, 0, true], 'fin-flense': ['fin-flense', -12, 0, true],
    'fin-twin': ['fin-twin', -15.1, 0, true], 'fin-cleave': ['fin-cleave', -13.3, 0, true], 'fin-fan': ['fin-fan', -5.8, 0, true], 'fin-longbow': ['fin-longbow', -14.5, 0, true],
    'fin-antimatter': ['fin-antimatter', -9.4, 0, true], 'fin-eldritch': ['fin-eldritch', -11.3, 0, true], 'fin-sneak': ['fin-sneak', -10.8, 0, true], 'fin-kick': ['fin-kick', -5.4, 0, true],
    'fin-headbutt': ['fin-headbutt', -10.4, 0, true], 'fin-bash': ['fin-bash', -14.6, 0, true], 'fin-lava': ['fin-lava', -14.5, 0, true], 'fin-pillar': ['fin-pillar', -10.2, 0, true],
    'fin-smite': ['fin-smite', -9.8, 0, true], 'fin-skull': ['fin-skull', -11.3, 0, true], 'fin-moon': ['fin-moon', -17.8, 0, true], 'fin-spirits': ['fin-spirits', -14.9, 0, true],
    'fin-breath-fire': ['fin-breath-fire', -12.8, 0, true], 'fin-breath-cold': ['fin-breath-cold', -13.3, 0, true], 'fin-breath-acid': ['fin-breath-acid', -13.8, 0, true], 'fin-breath-poison': ['fin-breath-poison', -13, 0, true],
    'fin-breath-lightning': ['fin-breath-lightning', -14.5, 0, true], 'fin-breath-thunder': ['fin-breath-thunder', -13.5, 0, true], 'fin-breath-necrotic': ['fin-breath-necrotic', -12.9, 0, true], 'fin-breath-radiant': ['fin-breath-radiant', -13.5, 0, true],
    'fin-breath-force': ['fin-breath-force', -11.9, 0, true], 'fin-breath-psychic': ['fin-breath-psychic', -12.8, 0, true], 'fin-grapple': ['fin-grapple', -10.6, 0, true], 'fin-dart': ['fin-dart', -9.1, 0, true],
    // </финалы ElevenLabs>
    valhalla: ['valhalla', -14.1, 0, true],      // рог и ответ рога, «Воины Валгаллы» (static/valhalla.js): волны на 1,3, 2,0 и 2,7 с
    'quest-seal': ['sealed', -16.3], 'dmg-sp-divine-smite': ['smite', -7.1],
    'card-flip-legendary': ['legend', -12],
    session: ['reveal', -15.3], 'session-end': ['finale', -17.6], 'rest-long': ['nocturne', -15.2],
    loot: ['treasure', -14.6], stamp: ['stamp', -6.7, .46], 'jt-stamp': ['stamp', -6.7, .32],       // штамп на записи журнала касается её на 0,35 с
    'break-min': ['signal-x3', -8.9], 'break-end': ['resume', -21], steps: ['steps-grass', -9.8], dice: ['streak', -11.3],
    chat: ['bubble', -8.1], 'chat-send': ['dispatch', -12.6],
    'ui-error': ['shake', -10.6], 'ui-warn': ['nudge', -11.8], 'ui-success': ['settle', -12.5],
    'ui-click': ['tab', -16.6], 'ui-select': ['petal', -13.3], 'ui-menu': ['popover', -9.8], 'ui-sheet': ['drawer', -12.6],
    'ui-next': ['advance', -13.5], 'ui-back': ['retreat', -13.4], 'ui-delete': ['sweep', -25.6], 'ui-undo': ['rebound', -9.3],
    'ui-hp': ['level', -10], 'ui-pickup': ['pickup', -11.3], 'ui-place': ['place', -11.5],
    'ui-light': ['daylight', -15.5], 'ui-dark': ['nightfall', -13.6], 'ui-offline': ['dusk', -16.3], 'ui-online': ['dawn', -17.7],
    'ui-upload': ['place', -9.5], 'ui-rating': ['heart', -12.6],
    // круг ElevenLabs, выбор Мастера 17.12.2026: тяжёлый удар, натуральные 20 и 1 на карточке, сцена натуральной 1.
    // Анимации подогнаны под ноты: карточка 20 — static/fx-cards.css (nxf-crit), сцена 1 — static/fx-moments.css (.fxs-nat1)
    heavy: ['crush', -8.9], crit: ['fortune', -19.5], fumble: ['blunder', -25.1], nat1: ['flop', -13],
    // круг 11, 23.12.2026: события, которые до этого играл синтез. По замерам, Мастер их ещё не слышал — остальные записи в лаборатории.
    // Клинок сверкает на 0,16 с, след лапы падает на землю на 1,32 с, фигура встаёт из тумана с 1,40 с, новая цифра уровня — на 1,05 с
    'crit-hit': ['crit-strike', -11, 0, true], 'shape-enter': ['beast', -11.7, 0, true], 'shape-revert': ['unshape', -16.3, 0, true], level: ['ascend', -18.7, 0, true],
    'loot-stow': ['stow', -17.9], 'coins-count': [['coins-1', -14.5, 0, false, 'ElevenLabs 1'], ['coins-2', -18.8, 0, false, 'ElevenLabs 2']],
    'jt-new': ['quill', -24], 'jt-drop': ['setaside', -25], 'jt-open': ['reopen', -17.5],
    // «Состояния и броски», выбор Мастера 18.12.2026 (отмечен в лаборатории кнопкой «В выбор»): записи вразнобой, громкость как в лаборатории
    'cond': [['hex-1', -20.6, 0, false, 'ElevenLabs 1'], ['hex-2', -19.5, 0, false, 'ElevenLabs 3'], ['hex-3', -16.1, 0, false, 'ElevenLabs 5'], ['hex-4', -14.0, 0, false, 'ElevenLabs 6'], ['hex-5', -18.4, 0, false, 'ElevenLabs 8']],
    'clear': [['cleanse-1', -22.3, 0, false, 'ElevenLabs 1'], ['cleanse-2', -21.3, 0, false, 'ElevenLabs 2'], ['cleanse-3', -18.6, 0, false, 'ElevenLabs 4'], ['cleanse-4', -17.1, 0, false, 'ElevenLabs 7']],
    'conc-start': [['focus-1', -22.8, 0, false, 'ElevenLabs 1'], ['focus-2', -24.2, 0, false, 'ElevenLabs 4'], ['focus-3', -23.4, 0, false, 'ElevenLabs 5'], ['focus-4', -24.7, 0, false, 'ElevenLabs 6'], ['focus-5', -22.8, 0, false, 'ElevenLabs 7'], ['focus-6', -25.3, 0, false, 'ElevenLabs 8']],
    'conc-held': [['steady-1', -23.4, 0, false, 'ElevenLabs 1'], ['steady-2', -22.5, 0, false, 'ElevenLabs 4'], ['steady-3', -21.9, 0, false, 'ElevenLabs 5'], ['steady-4', -20.8, 0, false, 'ElevenLabs 7']],
    'conc': [['shatter-1', -16.3, 0, false, 'ElevenLabs 1'], ['shatter-2', -14.8, 0, false, 'ElevenLabs 2'], ['shatter-3', -16.0, 0, false, 'ElevenLabs 3'], ['shatter-4', -15.3, 0, false, 'ElevenLabs 4'], ['shatter-5', -17.6, 0, false, 'ElevenLabs 5'], ['shatter-6', -17.2, 0, false, 'ElevenLabs 6'], ['shatter-7', -8.5, 0, false, 'ElevenLabs 7'], ['shatter-8', -19.0, 0, false, 'ElevenLabs 8']],
    'save-ok': [['resist-1', -16.8, 0, false, 'ElevenLabs 1'], ['resist-2', -15.6, 0, false, 'ElevenLabs 2'], ['resist-3', -13.0, 0, false, 'ElevenLabs 3'], ['resist-4', -13.3, 0, false, 'ElevenLabs 4'], ['resist-5', -13.0, 0, false, 'ElevenLabs 7']],
    'save-fail': [['succumb-1', -19.9, 0, false, 'ElevenLabs 1'], ['succumb-2', -19.5, 0, false, 'ElevenLabs 2'], ['succumb-3', -20.1, 0, false, 'ElevenLabs 3'], ['succumb-4', -18.7, 0, false, 'ElevenLabs 4'], ['succumb-5', -13.6, 0, false, 'ElevenLabs 6'], ['succumb-6', -15.0, 0, false, 'ElevenLabs 7'], ['succumb-7', -13.3, 0, false, 'ElevenLabs 8']],
    'insp': [['spark-1', -18.7, 0, false, 'ElevenLabs 1'], ['spark-2', -18.2, 0, false, 'ElevenLabs 2'], ['spark-3', -14.3, 0, false, 'ElevenLabs 3'], ['spark-4', -16.9, 0, false, 'ElevenLabs 4'], ['spark-5', -22.3, 0, false, 'ElevenLabs 5'], ['spark-6', -21.2, 0, false, 'ElevenLabs 6'], ['spark-7', -17.3, 0, false, 'ElevenLabs 7'], ['spark-8', -15.7, 0, false, 'ElevenLabs 8']],
    'insp-spend': [['kindle-1', -15.0, 0, false, 'ElevenLabs 1'], ['kindle-2', -15.6, 0, false, 'ElevenLabs 3'], ['kindle-3', -14.2, 0, false, 'ElevenLabs 4']],
    'exh': [['weary-1', -18.7, 0, false, 'ElevenLabs 1'], ['weary-2', -18.2, 0, false, 'ElevenLabs 2'], ['weary-3', -21.7, 0, false, 'ElevenLabs 3'], ['weary-4', -21.1, 0, false, 'ElevenLabs 4'], ['weary-5', -22.2, 0, false, 'ElevenLabs 5'], ['weary-6', -19.0, 0, false, 'ElevenLabs 6'], ['weary-7', -18.8, 0, false, 'ElevenLabs 7'], ['weary-8', -17.1, 0, false, 'ElevenLabs 8']],
    'exh-warn': [['brink-1', -16.4, 0, false, 'ElevenLabs 1'], ['brink-2', -18.6, 0, false, 'ElevenLabs 2'], ['brink-3', -21.5, 0, false, 'ElevenLabs 3'], ['brink-4', -17.8, 0, false, 'ElevenLabs 4'], ['brink-5', -11.0, 0, false, 'ElevenLabs 5'], ['brink-6', -16.0, 0, false, 'ElevenLabs 6'], ['brink-7', -16.3, 0, false, 'ElevenLabs 7'], ['brink-8', -15.0, 0, false, 'ElevenLabs 8']],
    'exh-off': [['relief-1', -19.8, 0, false, 'ElevenLabs 2'], ['relief-2', -14.1, 0, false, 'ElevenLabs 3'], ['relief-3', -21.5, 0, false, 'ElevenLabs 5'], ['relief-4', -19.5, 0, false, 'ElevenLabs 6'], ['relief-5', -17.6, 0, false, 'ElevenLabs 7']]
  };
  // обычные удары и урон — ElevenLabs, 23.12.2026 (Мастер: «обновить и обычные анимации урона, сделать к ним нормальные звуки»). Запись — один
  // удар, он стоит на том же миге, что на карточке: [[файл, дБ], …] — записи вразнобой, дальше — повторы: сдвиги (с) для царапины, обычного
  // и тяжёлого удара (второй взмах, пять ударов шквала, лучи «Мистического заряда»). Строки пишет docs/proposals/sounds-ai/tools/eleven_dmg.py
  var HITS = {
    // <удары ElevenLabs>
    'dmg-blade': [[['hit/blade-1', -16.6], ['hit/blade-2', -16.7], ['hit/blade-3', -17.8]], [[0], [0], [0, 0.2]]],
    'dmg-scimitar': [[['hit/scimitar-1', -16.9], ['hit/scimitar-2', -15.9]], [[0], [0], [0, 0.2]]],
    'dmg-greatsword': [[['hit/greatsword-1', -15.6], ['hit/greatsword-2', -16.1]], [[0], [0], [0, 0.2]]],
    'dmg-chop': [[['hit/chop-1', -10.3], ['hit/chop-2', -10.9]]],
    'dmg-whip': [[['hit/whip-1', -14.8], ['hit/whip-2', -14.8], ['hit/whip-3', -15.1]], [[0], [0], [0, 0.22]]],
    'dmg-stab': [[['hit/stab-1', -11.8], ['hit/stab-2', -13.8], ['hit/stab-3', -11.6]], [[0], [0], [0, 0.13]]],
    'dmg-rapier': [[['hit/rapier-1', -15.6], ['hit/rapier-2', -15.7]], [[0], [0, 0.13, 0.26], [0, 0.13, 0.26, 0.39]]],
    'dmg-sting': [[['hit/sting-1', -12.6], ['hit/sting-2', -12.1]]],
    'dmg-lance': [[['hit/lance-1', -15.8], ['hit/lance-2', -14.8]]],
    'dmg-tines': [[['hit/tines-1', -14.8], ['hit/tines-2', -14.1]]],
    'dmg-pick': [[['hit/pick-1', -15.6], ['hit/pick-2', -14.2]]],
    'dmg-flail': [[['hit/flail-1', -17.2], ['hit/flail-2', -18]], [[0], [0], [0, 0.22]]],
    'dmg-bash': [[['hit/bash-1', -14.5], ['hit/bash-2', -12.8]]],
    'dmg-club': [[['hit/club-1', -11.5], ['hit/club-2', -11.3]]],
    'dmg-staff': [[['hit/staff-1', -10], ['hit/staff-2', -10]]],
    'dmg-maul': [[['hit/maul-1', -11.8], ['hit/maul-2', -12]]],
    'dmg-slam': [[['hit/slam-1', -8.2], ['hit/slam-2', -13]]],
    'dmg-punch': [[['hit/punch-1', -9.9], ['hit/punch-2', -9.7], ['hit/punch-3', -9.4]]],
    'dmg-kick': [[['hit/kick-1', -13.3], ['hit/kick-2', -11.5]]],
    'dmg-headbutt': [[['hit/headbutt-1', -11.9], ['hit/headbutt-2', -9.8]]],
    'dmg-flurry': [[['hit/flurry-1', -9.4], ['hit/flurry-2', -7.7], ['hit/flurry-3', -8.8]], [[0], [0, 0.09, 0.18], [0, 0.09, 0.18, 0.27, 0.36]]],
    'dmg-shield': [[['hit/shield-1', -16.7], ['hit/shield-2', -14.3]]],
    'dmg-improvised': [[['hit/improvised-1', -13], ['hit/improvised-2', -15.7]]],
    'dmg-squeeze': [[['hit/squeeze-1', -10.5], ['hit/squeeze-2', -12], ['hit/squeeze-3', -13.2]], [[0], [0, 0.32, 0.64], [0, 0.32, 0.64]]],
    'dmg-slamground': [[['hit/slamground-1', -11.4], ['hit/slamground-2', -9.1]]],
    'dmg-bite': [[['hit/bite-1', -14.6], ['hit/bite-2', -15.6]]],
    'dmg-claws': [[['hit/claws-1', -15.8], ['hit/claws-2', -12.5]]],
    'dmg-tentacle': [[['hit/tentacle-1', -15], ['hit/tentacle-2', -14.9]]],
    'dmg-arrow': [[['hit/arrow-1', -13.4], ['hit/arrow-2', -13]]],
    'dmg-arrow-long': [[['hit/arrow-long-1', -13.4], ['hit/arrow-long-2', -13.3]], [[0], [0], [0, 0.15]]],
    'dmg-bolt': [[['hit/bolt-1', -12.4], ['hit/bolt-2', -13.1]]],
    'dmg-bolt-hand': [[['hit/bolt-hand-1', -15.5], ['hit/bolt-hand-2', -15.9]]],
    'dmg-bolt-heavy': [[['hit/bolt-heavy-1', -10.7], ['hit/bolt-heavy-2', -10.5]]],
    'dmg-dart': [[['hit/dart-1', -14.2], ['hit/dart-2', -14.4]]],
    'dmg-needle': [[['hit/needle-1', -18.1], ['hit/needle-2', -18.2]]],
    'dmg-sling': [[['hit/sling-1', -13.7], ['hit/sling-2', -11.7]]],
    'dmg-javelin': [[['hit/javelin-1', -14.5], ['hit/javelin-2', -13.1]]],
    'dmg-trident': [[['hit/trident-1', -13.5], ['hit/trident-2', -15.1]]],
    'dmg-dagger': [[['hit/dagger-1', -7.2], ['hit/dagger-2', -12.2]]],
    'dmg-axe-thrown': [[['hit/axe-thrown-1', -14.5], ['hit/axe-thrown-2', -14.9]]],
    'dmg-hammer-thrown': [[['hit/hammer-thrown-1', -15.5], ['hit/hammer-thrown-2', -13.2]]],
    'dmg-flask-fire': [[['hit/flask-fire-1', -15.6], ['hit/flask-fire-2', -16.5]]],
    'dmg-flask-oil': [[['hit/flask-oil-1', -16.1], ['hit/flask-oil-2', -16.3]]],
    'dmg-flask-holy': [[['hit/flask-holy-1', -16.2], ['hit/flask-holy-2', -17]]],
    'dmg-torch': [[['hit/torch-1', -14.8], ['hit/torch-2', -15.5]]],
    'dmg-sp-fire-bolt': [[['hit/sp-fire-bolt-1', -12.2], ['hit/sp-fire-bolt-2', -11.9]]],
    'dmg-sp-acid-splash': [[['hit/sp-acid-splash-1', -16.4], ['hit/sp-acid-splash-2', -15.2]]],
    'dmg-sp-acid-arrow': [[['hit/sp-acid-arrow-1', -14.7]]],
    'dmg-sp-poison-spray': [[['hit/sp-poison-spray-1', -14.1], ['hit/sp-poison-spray-2', -13]]],
    'dmg-sp-guiding-bolt': [[['hit/sp-guiding-bolt-1', -15.6], ['hit/sp-guiding-bolt-2', -17]]],
    'dmg-sp-eldritch-blast': [[['hit/sp-eldritch-blast-1', -14.9], ['hit/sp-eldritch-blast-2', -14.2], ['hit/sp-eldritch-blast-3', -13.8]], [[0], [0, 0.16], [0, 0.16, 0.32]]],
    'dmg-sp-ray-of-frost': [[['hit/sp-ray-of-frost-1', -19.8], ['hit/sp-ray-of-frost-2', -19.1]]],
    'dmg-sp-scorching-ray': [[['hit/sp-scorching-ray-1', -13.7], ['hit/sp-scorching-ray-2', -14.1]], [[0], [0, 0.16], [0, 0.16, 0.32]]],
    'dmg-sp-disintegrate': [[['hit/sp-disintegrate-1', -15.7], ['hit/sp-disintegrate-2', -15.1]]],
    'dmg-sp-sacred-flame': [[['hit/sp-sacred-flame-1', -14.6], ['hit/sp-sacred-flame-2', -11.5]]],
    'dmg-sp-sunbeam': [[['hit/sp-sunbeam-1', -12.9]]],
    'dmg-sp-moonbeam': [[['hit/sp-moonbeam-1', -18.6], ['hit/sp-moonbeam-2', -19.7]]],
    'dmg-sp-flame-strike': [[['hit/sp-flame-strike-1', -12.3]]],
    'dmg-sp-lightning-bolt': [[['hit/sp-lightning-bolt-1', -14.5], ['hit/sp-lightning-bolt-2', -13.4]]],
    'dmg-sp-call-lightning': [[['hit/sp-call-lightning-1', -11.4], ['hit/sp-call-lightning-2', -10.9]]],
    'dmg-sp-chain-lightning': [[['hit/sp-chain-lightning-1', -15.9], ['hit/sp-chain-lightning-2', -17.2]], [[0, 0.18], [0, 0.18, 0.36], [0, 0.18, 0.36]]],
    'dmg-sp-shocking-grasp': [[['hit/sp-shocking-grasp-1', -15.5], ['hit/sp-shocking-grasp-2', -16]]],
    'dmg-sp-chill-touch': [[['hit/sp-chill-touch-1', -16.5], ['hit/sp-chill-touch-2', -15.3]]],
    'dmg-sp-vampiric-touch': [[['hit/sp-vampiric-touch-1', -13.7]]],
    'dmg-sp-inflict-wounds': [[['hit/sp-inflict-wounds-1', -15.6], ['hit/sp-inflict-wounds-2', -15.6]]],
    'dmg-sp-vicious-mockery': [[['hit/sp-vicious-mockery-1', -18.7], ['hit/sp-vicious-mockery-2', -16.9], ['hit/sp-vicious-mockery-3', -17.7]]],
    'dmg-sp-magic-missile': [[['hit/sp-magic-missile-1', -14.7], ['hit/sp-magic-missile-2', -16.2], ['hit/sp-magic-missile-3', -11.3]], [[0], [0, 0.12, 0.24], [0, 0.12, 0.24, 0.36, 0.48]]],
    'dmg-sp-burning-hands': [[['hit/sp-burning-hands-1', -14.4], ['hit/sp-burning-hands-2', -15.9]]],
    'dmg-sp-thunderwave': [[['hit/sp-thunderwave-1', -12.6], ['hit/sp-thunderwave-2', -12.9]]],
    'dmg-sp-hellish-rebuke': [[['hit/sp-hellish-rebuke-1', -13.7]]],
    'dmg-sp-spiritual-weapon': [[['hit/sp-spiritual-weapon-1', -14.5], ['hit/sp-spiritual-weapon-2', -15.2]]],
    'dmg-sp-spirit-guardians': [[['hit/sp-spirit-guardians-1', -17.3], ['hit/sp-spirit-guardians-2', -16.3]]],
    'dmg-sp-fireball': [[['hit/sp-fireball-1', -13.7], ['hit/sp-fireball-2', -12.6]]],
    'dmg-sp-heat-metal': [[['hit/sp-heat-metal-1', -19.2], ['hit/sp-heat-metal-2', -18.6]]],
    'dmg-sp-ice-storm': [[['hit/sp-ice-storm-1', -18.6], ['hit/sp-ice-storm-2', -18.6]]],
    'dmg-sp-cone-of-cold': [[['hit/sp-cone-of-cold-1', -15.6], ['hit/sp-cone-of-cold-2', -16.6]]],
    'dmg-sp-fire-storm': [[['hit/sp-fire-storm-1', -13.3]]],
    'dmg-sp-wall-of-fire': [[['hit/sp-wall-of-fire-1', -14.4], ['hit/sp-wall-of-fire-2', -12.6]]],
    'dmg-sp-cloudkill': [[['hit/sp-cloudkill-1', -16.6], ['hit/sp-cloudkill-2', -15.2]]],
    'dmg-sp-finger-of-death': [[['hit/sp-finger-of-death-1', -12.5]]],
    'dmg-sp-circle-of-death': [[['hit/sp-circle-of-death-1', -14.7]]],
    'dmg-sp-blight': [[['hit/sp-blight-1', -16.3]]],
    'dmg-sp-meteor-swarm': [[['hit/sp-meteor-swarm-1', -14], ['hit/sp-meteor-swarm-2', -15.1]], [[0, 0.24, 0.48, 0.72], [0, 0.24, 0.48, 0.72], [0, 0.24, 0.48, 0.72]]],
    'dmg-sp-prismatic-spray': [[['hit/sp-prismatic-spray-1', -17.7], ['hit/sp-prismatic-spray-2', -18]]],
    'dmg-sp-power-word-kill': [[['hit/sp-power-word-kill-1', -17.4]]],
    'dmg-sp-storm-of-vengeance': [[['hit/sp-storm-of-vengeance-1', -14]]],
    'dmg-sp-shatter': [[['hit/sp-shatter-1', -13.8], ['hit/sp-shatter-2', -17]]],
    'dmg-sp-earthquake': [[['hit/sp-earthquake-1', -13.3]]],
    'dmg-sp-phantasmal-killer': [[['hit/sp-phantasmal-killer-1', -16.4], ['hit/sp-phantasmal-killer-2', -13.3]]],
    'dmg-sp-flame-blade': [[['hit/sp-flame-blade-1', -15.2], ['hit/sp-flame-blade-2', -15.3]]],
    'dmg-sp-branding-smite': [[['hit/sp-branding-smite-1', -13.5]]],
    'dmg-sneak': [[['hit/sneak-1', -15.6], ['hit/sneak-2', -16.1]]],
    'dmg-fall': [[['hit/fall-1', -10.8], ['hit/fall-2', -11.7]]],
    'dmg-spikes': [[['hit/spikes-1', -12], ['hit/spikes-2', -12.8]], [[0, 0.05, 0.1], [0, 0.05, 0.1, 0.15, 0.2], [0, 0.05, 0.1, 0.15, 0.2, 0.25, 0.3]]],
    'dmg-trap-dart': [[['hit/trap-dart-1', -11.9]]],
    'dmg-trap-fire': [[['hit/trap-fire-1', -15.9], ['hit/trap-fire-2', -17.5]]],
    'dmg-boulder': [[['hit/boulder-1', -12.1], ['hit/boulder-2', -11.7]]],
    'dmg-env-lava': [[['hit/env-lava-1', -16.5], ['hit/env-lava-2', -14.7]]],
    'dmg-env-drown': [[['hit/env-drown-1', -13.7], ['hit/env-drown-2', -11.8]]],
    'dmg-env-cold': [[['hit/env-cold-1', -17.7], ['hit/env-cold-2', -19.4]]],
    'dmg-env-heat': [[['hit/env-heat-1', -16.3]]],
    'dmg-env-acid': [[['hit/env-acid-1', -15.4]]],
    'dmg-env-poison': [[['hit/env-poison-1', -16.1]]],
    'dmg-env-bleed': [[['hit/env-bleed-1', -10.2], ['hit/env-bleed-2', -10.7]]],
    'dmg-fire': [[['hit/fire-1', -13.6], ['hit/fire-2', -12.8]]],
    'dmg-breath-fire': [[['hit/breath-fire-1', -12.3], ['hit/breath-fire-2', -12.6]]],
    'dmg-cold': [[['hit/cold-1', -18.4], ['hit/cold-2', -16.6]]],
    'dmg-breath-cold': [[['hit/breath-cold-1', -16.2], ['hit/breath-cold-2', -15.3]]],
    'dmg-lightning': [[['hit/lightning-1', -17.5], ['hit/lightning-2', -17.1]]],
    'dmg-breath-lightning': [[['hit/breath-lightning-1', -15.8], ['hit/breath-lightning-2', -15.2]]],
    'dmg-thunder': [[['hit/thunder-1', -12.8], ['hit/thunder-2', -12]]],
    'dmg-breath-thunder': [[['hit/breath-thunder-1', -13.1], ['hit/breath-thunder-2', -12.9]]],
    'dmg-acid': [[['hit/acid-1', -15.3], ['hit/acid-2', -14.4]]],
    'dmg-breath-acid': [[['hit/breath-acid-1', -14.4], ['hit/breath-acid-2', -14.5]]],
    'dmg-poison': [[['hit/poison-1', -15.1], ['hit/poison-2', -16.2]]],
    'dmg-breath-poison': [[['hit/breath-poison-1', -14], ['hit/breath-poison-2', -14.2]]],
    'dmg-necrotic': [[['hit/necrotic-1', -14.6], ['hit/necrotic-2', -14.4]]],
    'dmg-breath-necrotic': [[['hit/breath-necrotic-1', -13.4], ['hit/breath-necrotic-2', -12.7]]],
    'dmg-radiant': [[['hit/radiant-1', -14.7], ['hit/radiant-2', -14.6]]],
    'dmg-breath-radiant': [[['hit/breath-radiant-1', -13.8], ['hit/breath-radiant-2', -14.2]]],
    'dmg-force': [[['hit/force-1', -11.4], ['hit/force-2', -13.7]]],
    'dmg-breath-force': [[['hit/breath-force-1', -11.5], ['hit/breath-force-2', -12.4]]],
    'dmg-psychic': [[['hit/psychic-1', -15.7], ['hit/psychic-2', -12.8]]],
    'dmg-breath-psychic': [[['hit/breath-psychic-1', -14.4], ['hit/breath-psychic-2', -11.7]]],
    'dmg-scimitar-2': [[['hit/scimitar-1', -16.9], ['hit/scimitar-2', -15.9]], [[0], [0, 0.2], [0, 0.2]]],
    'dmg-stab-2': [[['hit/stab-1', -11.8], ['hit/stab-2', -13.8], ['hit/stab-3', -11.6]], [[0], [0, 0.13], [0, 0.13, 0.26]]],
    'dmg-flail-2': [[['hit/flail-1', -17.2], ['hit/flail-2', -18]], [[0], [0, 0.22], [0, 0.22, 0.44]]],
    'dmg-sp-produce-flame': [[['hit/sp-fire-bolt-1', -12.2], ['hit/sp-fire-bolt-2', -11.9]]],
    'dmg-sp-harm': [[['hit/sp-inflict-wounds-1', -15.6], ['hit/sp-inflict-wounds-2', -15.6]]],
    'dmg-sp-weird': [[['hit/sp-phantasmal-killer-1', -16.4], ['hit/sp-phantasmal-killer-2', -13.3]]],
    'dmg-sp-stinking-cloud': [[['hit/sp-cloudkill-1', -16.6], ['hit/sp-cloudkill-2', -15.2]]]
    // </удары ElevenLabs>
  };
  // царапина тише и чуть выше, тяжёлый удар громче и ниже: [какой список повторов, дБ, скорость]
  var TIER = {light: [0, -4, 1.06], normal: [1, 0, 1], heavy: [2, 1.5, .94]};

  // старый звук там, где событие раньше звучало чужим сигналом: «Перерыв окончен» — как «Ваш ход!», материал — как уведомление
  var BEFORE = {handout: 'ping', 'break-end': 'turn'};

  var bytes = {}, decoded = {};
  function load(name) {
    if (!bytes[name]) bytes[name] = fetch(BASE + name + '.mp3', {credentials: 'same-origin'}).then(function (r) { if (!r.ok) throw r; return r.arrayBuffer(); });
    return bytes[name];
  }
  function buffer(a, name) {
    if (!decoded[name]) decoded[name] = load(name).then(function (ab) {
      // старый Safari понимает только decodeAudioData с обратными вызовами
      return new Promise(function (ok, bad) { var p = a.decodeAudioData(ab.slice(0), ok, bad); if (p && p.catch) p.catch(bad); });
    }).catch(function (e) { delete decoded[name]; throw e; });
    return decoded[name];
  }
  function playFile(a, name, db, delay, inStep, rate) {
    var out = FX.out(a), asked = a.currentTime, at = asked + (delay || 0) / (FX.speed || 1);
    return buffer(a, name).then(function (buf) {
      if (a.state === 'closed' || a.currentTime - asked > 1.5) return;      // опоздал больше чем на полторы секунды — уже не к месту
      var s = a.createBufferSource(), g = a.createGain();
      s.buffer = buf; s.playbackRate.value = rate || 1; g.gain.value = Math.pow(10, db / 20);
      s.connect(g); g.connect(out); s.start(Math.max(at, a.currentTime), inStep ? Math.max(0, a.currentTime - at) : 0);
    }).catch(function () { /* без звука */ });
  }
  function fileTune(f) { return function (a) { playFile(a, f[0], f[1], f[2], f[3]); }; }

  /* Несколько записей одного звука. Сцена или карточка спрашивает FX.take(вид, данные) до того, как зазвучит: запись выбирается по ключу
     события (бой, конец боя, спасбросок на карточке героя), поэтому у всех экранов стола — телефонов и телевизора — играет одна и та же,
     а от раза к разу они чередуются. Без ключа (лаборатория) — случайная; data.take задаёт запись прямо. Выбор запоминается в data.take:
     сцена и звук не разойдутся. У каждой записи есть и своя версия 'take-N' — лаборатория даёт послушать её отдельно; вариант лаборатории
     «ElevenLabs N» — та же запись, что на сайте, если она там есть (по названию записи).
     0 — у вида одна запись или выбрана прежняя версия звука («Старая», «Ранняя»): сцена идёт по прежним тактам. */
  var chosen = {};
  function hash(s) { var h = 0; for (var i = 0; i < s.length; i++) h = (h * 31 + s.charCodeAt(i)) | 0; return Math.abs(h); }
  function takes(kind) { if (HITS[kind]) return HITS[kind][0]; var list = FILES[kind]; return list && typeof list[0] !== 'string' ? list : null; }
  FX.take = function (kind, d) {
    var list = takes(kind); if (!list) return 0;
    var v = FX.soundVersion(kind), one = /^take-(\d+)$/.exec(v), lab = /^ai-eleven-(\d+)$/.exec(v), n = 0;
    if (one) n = +one[1];
    else if (lab) list.forEach(function (f, i) { if (f[4] === 'ElevenLabs ' + lab[1]) n = i + 1; });
    else if (v === 'pick') n = d && +d.take ? +d.take : d && d.key ? hash(String(d.key)) % list.length + 1 : 1 + Math.floor(Math.random() * list.length);
    if (!(n >= 1 && n <= list.length)) return 0;
    if (d) d.take = n;
    chosen[kind] = {n: n, at: Date.now()};
    return n;
  };
  function takesTune(kind, list) {
    return function (a) {
      var c = chosen[kind], n = c && Date.now() - c.at < 3000 ? c.n : 1 + Math.floor(Math.random() * list.length);     // звук без сцены — любая запись
      delete chosen[kind];
      var f = list[n - 1]; playFile(a, f[0], f[1], f[2], f[3]);
    };
  }

  // удар: какая запись — по событию (FX.take), повторы берут следующие записи
  function hitTune(kind, h) {
    return function (a, tier) {
      var t = TIER[tier] || TIER.normal, c = chosen[kind], n = c && Date.now() - c.at < 3000 ? c.n - 1 : Math.floor(Math.random() * h[0].length), times = h[1] ? h[1][t[0]] : [0];
      delete chosen[kind];
      times.forEach(function (at, i) { var f = h[0][(n + i) % h[0].length]; playFile(a, f[0], f[1] + t[1] - (times.length > 2 ? 1.5 : 0), at, true, t[2] * (i % 2 ? 1.03 : 1)); });
    };
  }

  // версии: у вида, который уже звучал, — прежние версии и новая 'pick'; у нового места — только 'pick'
  function addPick(kind, f, tune) {
    var versions = FX.soundVersions[kind];
    if (!versions) {
      var before = FX.TUNES[kind] || (BEFORE[kind] && function (a, tier) { var t = FX.TUNES[BEFORE[kind]]; return t && t(a, tier); });
      versions = FX.soundVersions[kind] = before ? {new: before} : {};
      FX.TUNES[kind] = function (a, tier) { var t = versions[FX.soundVersion(kind)]; return t && t(a, tier); };
    }
    if (tune) { versions.pick = tune; f[0].forEach(function (x, i) { versions['take-' + (i + 1)] = fileTune([x[0], x[1], 0, true]); }); return; }
    versions.pick = typeof f[0] === 'string' ? fileTune(f) : takesTune(kind, f);
    if (typeof f[0] !== 'string') f.forEach(function (x, i) { versions['take-' + (i + 1)] = fileTune(x); });
  }
  // в лаборатории у звука с несколькими записями: «Вразнобой» (как на сайте) и каждая запись отдельно — сразу после неё
  var versionIds = FX.soundVersionIds, versionLabel = FX.soundVersionLabel;
  FX.soundVersionIds = function (kind) {
    var ids = versionIds(kind), list = takes(kind), at = ids.indexOf('pick') + 1;
    if (!list || !at) return ids.filter(function (id) { return !/^take-/.test(id); });
    return ids.slice(0, at).concat(list.map(function (x, i) { return 'take-' + (i + 1); }), ids.slice(at).filter(function (id) { return !/^take-/.test(id); }));
  };
  FX.soundVersionLabel = function (kind, id) {
    var list = takes(kind), one = /^take-(\d+)$/.exec(id);
    if (list && one) return list[one[1] - 1][4] || 'Запись ' + one[1];
    if (list && id === 'pick' && FX.soundSet() === 'new') return 'Вразнобой';
    return versionLabel(kind, id);
  };
  // какие звуки уже звучат файлами (выбор Мастера) — лаборатория собирает их внизу вкладки «Звуки»
  FX.pickKinds = function () { return Object.keys(FILES).concat(Object.keys(HITS)); };
  Object.keys(FILES).forEach(function (kind) { addPick(kind, FILES[kind]); });
  Object.keys(HITS).forEach(function (kind) { addPick(kind, HITS[kind], hitTune(kind, HITS[kind])); });

  // заранее скачать файлы нового набора (браузер их кэширует; раскладываются в звук только при первом проигрывании)
  function prefetch() {
    if (FX.soundSet() !== 'new' || (navigator.connection && navigator.connection.saveData)) return;
    // звуки финалов нужны только там, где бьют врагов: на странице боя и на телевизоре, звуки простоя и сцен за столом — только на телевизоре. Остальным — по требованию
    var fight = window.TV || doc.querySelector('.combat-table');
    var names = {}; Object.keys(FILES).forEach(function (k) { if (!fight && /^fin-/.test(k) || !window.TV && /^(downtime|stage-)/.test(k)) return; (typeof FILES[k][0] === 'string' ? [FILES[k]] : FILES[k]).forEach(function (f) { names[f[0]] = 1; }); });
    // удары нужны там, где карточки героев: оружие и виды урона — всем, заклинания, дыхание и ловушки заранее — бою и телевизору, остальным по требованию
    if (fight || doc.querySelector('[data-fx-key]')) Object.keys(HITS).forEach(function (k) { if (fight || !/^dmg-(sp|breath|env|trap)/.test(k)) HITS[k][0].forEach(function (f) { names[f[0]] = 1; }); });
    Object.keys(names).forEach(function (n, i) { setTimeout(function () { load(n).catch(function () { delete bytes[n]; }); }, 300 * i); });
  }
  if (doc.readyState === 'complete') setTimeout(prefetch, 2500); else window.addEventListener('load', function () { setTimeout(prefetch, 2500); });

  /* ---------- где звучат новые места ---------- */
  var last = {}, lastSig = 0;
  function quiet(kind, gap) { var now = Date.now(); if (now - (last[kind] || 0) < (gap || 90)) return true; last[kind] = now; return false; }
  FX.sig = function (kind, common) {
    if (quiet(kind, 400)) return;
    lastSig = Date.now();
    if (window.liveSignal) window.liveSignal(kind, !!common);
    else if (FX.onSound) FX.onSound(kind);
  };
  FX.ui = function (kind) {
    if (window.TV || !window.liveSignal || quiet(kind)) return;
    if (kind === 'ui-success' && Date.now() - lastSig < 1500) return;      // событие уже прозвучало своим звуком
    if (!FX.soundVersions[kind] || FX.soundVersion(kind) !== 'pick') return;       // набор «Старые»: здесь было тихо
    window.liveSignal(kind);
  };
  if (window.TV) return;

  function text(el) { return (el.textContent || '').replace(/\s+/g, ' ').trim(); }
  doc.addEventListener('click', function (e) {
    var t = e.target.closest ? e.target : e.target.parentElement; if (!t) return;
    var b = t.closest('button, a, [role="tab"], summary, label, input'); if (!b || b.disabled || b.getAttribute('aria-disabled') === 'true') return;
    if (b.closest('[data-no-ui-sound], .fb-toast, .chat-send')) return;
    if (b.matches('.hp-quick button, .hp-pad button')) return FX.ui('ui-hp');
    if (b.matches('[data-tut="next"]') || /^(Далее|Дальше|Вперёд)(\s|$|\s*[→›])/.test(text(b))) return FX.ui('ui-next');
    if (/^([←‹]\s*)?Назад(\s|$)/.test(text(b))) return FX.ui('ui-back');
    if (b.matches('.lb-tile, .theme-btn, .style-card, [data-motion-bg], [data-ui]:not([data-ui="theme"])')) return FX.ui('ui-select');
    if (b.matches('[role="tab"], .seg > button, .tabs a, .switch input, input[type="checkbox"]')) return FX.ui('ui-click');
  }, true);
  // меню «⋯» и пояснения: раскрылась <details> с кнопкой-многоточием или с классом menu/more
  doc.addEventListener('toggle', function (e) {
    var d = e.target; if (!d || d.tagName !== 'DETAILS' || !d.open) return;
    var s = d.querySelector('summary');
    if (/(^|\s)(menu|[a-z]+-more|more|tip|help)(\s|$)/.test(d.className) || (s && /^[⋯…?]$/.test(text(s)))) FX.ui('ui-menu');
  }, true);
  doc.addEventListener('change', function (e) {
    var el = e.target;
    if (el.matches && el.matches('.rate-opt input')) FX.ui('ui-rating');
    else if (el.type === 'file' && el.files && el.files.length) FX.ui('ui-upload');
  }, true);
  // окно на телефоне выезжает шторкой снизу (static/components.css, до 700px)
  var proto = window.HTMLDialogElement && HTMLDialogElement.prototype;
  if (proto && proto.showModal && !proto.showModal._fxSheet) {
    var show = proto.showModal;
    proto.showModal = function () { var r = show.apply(this, arguments); if (matchMedia('(max-width: 700px)').matches) FX.ui('ui-sheet'); return r; };
    proto.showModal._fxSheet = true;
  }
  // смена темы: светлая — «рассвет», тёмная — «закат»; смотрим, какая схема цвета стала у страницы
  var scheme = null;
  function curScheme() { return getComputedStyle(root).colorScheme.indexOf('light') >= 0 && getComputedStyle(root).colorScheme.indexOf('dark') < 0 ? 'light' : 'dark'; }
  window.addEventListener('load', function () {
    scheme = curScheme();
    new MutationObserver(function () {
      setTimeout(function () { var s = curScheme(); if (s !== scheme) { scheme = s; FX.ui(s === 'light' ? 'ui-light' : 'ui-dark'); } }, 30);
    }).observe(root, {attributes: true, attributeFilter: ['data-theme', 'data-theme-base']});
  });
})();
