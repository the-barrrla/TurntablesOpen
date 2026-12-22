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
    hit: ['thud', -7.1], 'light-hit': ['tap', -14.5], 'dmg-blade': ['whip', -14], heal: ['stardust', -12.1],
    shield: ['ward', -26.4], 'shield-soft': ['ward-soft', -27.5], 'dmg-block': ['deflect', -14.4],
    'dmg-crit': ['crack', -13.9],                    // критический удар по карточке: вместо обычного удара (static/fx.js, CARDS.damage)
    death: ['requiem', -14],
    // сцены ран на телевизоре (static/fx-wounds.js), ElevenLabs, 22.12.2026: удар в записи — на 1,3 с, когда вспыхивает рана на силуэте.
    // Выбраны по замерам, другие записи — в лаборатории, «Что нового»
    shock: ['blow', -9.5, 0, true], 'shock-daze': ['dazed', -12.2, 0, true], wound: ['scar', -11.8, 0, true],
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
    // финал «Метеориты»: свист на подлёте, взрыв на 0,46 с, удары на 0,76, 1,06 и 1,36 с, обвал на 1,74 с (static/fx-finales-2.js)
    'fin-crater': ['meteors', -4.6, 0, true],
    // остальные финалы добивания — ElevenLabs, 22.12.2026. Каждый звук собран под свою
    // анимацию: удар стоит на том же миге, что на экране. Другие варианты — в лаборатории
    // <финалы ElevenLabs>
    'fin-claws': ['fin-claws', -12.3, 0, true], 'fin-cut': ['fin-cut', -15.7, 0, true], 'fin-ash': ['fin-ash', -11.2, 0, true], 'fin-shatter': ['fin-shatter', -7.8, 0, true],
    'fin-chop': ['fin-chop', -8.5, 0, true], 'fin-whip': ['fin-whip', -13.9, 0, true], 'fin-pierce': ['fin-pierce', -10.8, 0, true], 'fin-impale': ['fin-impale', -11.1, 0, true],
    'fin-pinned': ['fin-pinned', -12, 0, true], 'fin-bolt': ['fin-bolt', -11.6, 0, true], 'fin-rubble': ['fin-rubble', -10.6, 0, true], 'fin-squash': ['fin-squash', -7.3, 0, true],
    'fin-smash': ['fin-smash', -9.2, 0, true], 'fin-launch': ['fin-launch', -9.4, 0, true], 'fin-pixels': ['fin-pixels', -7.7, 0, true], 'fin-glass': ['fin-glass', -11.7, 0, true],
    'fin-bite': ['fin-bite', -12.8, 0, true], 'fin-squeeze': ['fin-squeeze', -10.8, 0, true], 'fin-drag': ['fin-drag', -12.5, 0, true], 'fin-charred': ['fin-charred', -15.3, 0, true],
    'fin-blast': ['fin-blast', -9.1, 0, true], 'fin-melt': ['fin-melt', -12.5, 0, true], 'fin-wilt': ['fin-wilt', -14.9, 0, true], 'fin-wither': ['fin-wither', -16.7, 0, true],
    'fin-radiate': ['fin-radiate', -15.6, 0, true], 'fin-implode': ['fin-implode', -9.9, 0, true], 'fin-crt': ['fin-crt', -14.4, 0, true], 'fin-hush': ['fin-hush', -13.4, 0, true],
    'fin-bleed': ['fin-bleed', -6.5, 0, true], 'fin-sink': ['fin-sink', -12.7, 0, true], 'fin-explode': ['fin-explode', -10.8, 0, true], 'fin-holes': ['fin-holes', -11.7, 0, true],
    'fin-rainbow': ['fin-rainbow', -14.9, 0, true], 'fin-disintegrate': ['fin-disintegrate', -12.5, 0, true], 'fin-rapier': ['fin-rapier', -15, 0, true], 'fin-trident': ['fin-trident', -11, 0, true],
    'fin-flail': ['fin-flail', -14.9, 0, true], 'fin-sling': ['fin-sling', -8.6, 0, true], 'fin-stool': ['fin-stool', -10.2, 0, true], 'fin-sting': ['fin-sting', -12, 0, true],
    'fin-ko': ['fin-ko', -9, 0, true], 'fin-storm': ['fin-storm', -11.6, 0, true], 'fin-quake': ['fin-quake', -8.8, 0, true], 'fin-wave': ['fin-wave', -11.1, 0, true],
    'fin-breath': ['fin-breath', -13.5, 0, true], 'fin-spikes': ['fin-spikes', -12.5, 0, true], 'fin-drown': ['fin-drown', -11.4, 0, true],
    // </финалы ElevenLabs>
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
  function playFile(a, name, db, delay, inStep) {
    var out = FX.out(a), asked = a.currentTime, at = asked + (delay || 0) / (FX.speed || 1);
    return buffer(a, name).then(function (buf) {
      if (a.state === 'closed' || a.currentTime - asked > 1.5) return;      // опоздал больше чем на полторы секунды — уже не к месту
      var s = a.createBufferSource(), g = a.createGain();
      s.buffer = buf; g.gain.value = Math.pow(10, db / 20);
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
  function takes(kind) { var list = FILES[kind]; return list && typeof list[0] !== 'string' ? list : null; }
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

  // версии: у вида, который уже звучал, — прежние версии и новая 'pick'; у нового места — только 'pick'
  function addPick(kind, f) {
    var versions = FX.soundVersions[kind];
    if (!versions) {
      var before = FX.TUNES[kind] || (BEFORE[kind] && function (a, tier) { var t = FX.TUNES[BEFORE[kind]]; return t && t(a, tier); });
      versions = FX.soundVersions[kind] = before ? {new: before} : {};
      FX.TUNES[kind] = function (a, tier) { var t = versions[FX.soundVersion(kind)]; return t && t(a, tier); };
    }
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
  FX.pickKinds = function () { return Object.keys(FILES); };
  Object.keys(FILES).forEach(function (kind) { addPick(kind, FILES[kind]); });

  // заранее скачать файлы нового набора (браузер их кэширует; раскладываются в звук только при первом проигрывании)
  function prefetch() {
    if (FX.soundSet() !== 'new' || (navigator.connection && navigator.connection.saveData)) return;
    // звуки финалов нужны только там, где бьют врагов: на странице боя и на телевизоре, звуки простоя — только на телевизоре. Остальным — по требованию
    var fight = window.TV || doc.querySelector('.combat-table');
    var names = {}; Object.keys(FILES).forEach(function (k) { if (!fight && /^fin-/.test(k) || !window.TV && /^downtime/.test(k)) return; (typeof FILES[k][0] === 'string' ? [FILES[k]] : FILES[k]).forEach(function (f) { names[f[0]] = 1; }); });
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
