/* Лаборатория, вкладка «Звуки»: режим «Звук и анимация». По нажатию на звук играет анимация сайта, которая этот звук издаёт,
   на маленькой сцене в углу (карточка героя и строка врага) или на весь экран. Звук звучит в свой момент анимации.
   Какая анимация какой звук издаёт, не записано вручную, а собирается из самих эффектов: у сцены свой sound, эффект карточки
   возвращает свой звук, ролик урона — свой, финал добивания — по семейству. Звуки без анимации (интерфейс, чат, ход) играют сами по себе.
   Данные для сцен — те же, что в каталоге лаборатории (lab.js). */
(function () {
  'use strict';
  var FX = window.FX; if (!FX) return;

  var SCENE_DATA = {
    'combat-start': {}, 'combat-end': {rounds: 4, damage: 112, healed: 38, best: {who: 'Борин', n: 23, crit: true}, standing: 3, total: 3},
    nat20: {who: 'Мирра', what: 'спасбросок от смерти'}, nat1: {who: 'Торин', what: 'атака → Гоблин 1'}, 'crit-hit': {who: 'Торин', target: 'Гоблин 2'},
    'session-start': {number: 7, title: 'Тропа под корнями', date: '14 Марта 1024 н. э.', epigraph: 'Ранее: отряд нашёл карту старой шахты и ушёл из Ривервью затемно.'},
    'session-end': {number: 7, title: 'Тропа под корнями', teaser: 'Кто-то стучит в дверь таверны…'},
    'short-rest': {}, 'long-rest': {}, loot: {sub: '«Зелье лечения» ×2'}, 'journal-done': {title: 'Найти пропавшего барона', kind: 'Задание'},
    level: {name: 'Эйр', from: 4, to: 5}, death: {name: 'Эйр'}, resurrect: {name: 'Эйр'}, stable: {name: 'Эйр'},
    shock: {who: 'Торин', kind: 'zero'}, wound: {who: 'Мирра', kind: 'inj-scar'},
    'shape-enter': {who: 'Лира', form: 'Волк', mode: 'wild'}, 'shape-revert': {who: 'Лира', form: 'Бурый медведь', mode: 'wild'}
  };
  var HOLD_OK = {stable: 1};      // сцена ждёт броска 1к4 — её звук есть только у неё; закрывается щелчком или следующим звуком
  var TYPES = ['fire', 'cold', 'lightning', 'thunder', 'acid', 'poison', 'necrotic', 'radiant', 'force', 'psychic'];
  // сундук с картами: какой звук — такая самая редкая вещь (0 обычная … 4 легендарная); карты раскрываются сами
  function chest(r) {
    return {by: 'auto', items: [{n: 'Кошель с монетами', k: 'coins', r: 0, s: '40 зм'}, {n: 'Походный фонарь', k: 'gear', r: 0, s: 'Светит на 9 м'},
      {n: ['Кинжал', 'Кольцо тёплых рук', 'Плащ эльфийской тени', 'Звёздный самоцвет', 'Клинок Рассветной Клятвы'][r], k: r ? 'magic' : 'weapon', r: r, s: 'Вещь из сундука'}]};
  }
  var LOOT = {'chest-open': 0, 'chest-open-rare': 2, 'chest-open-legendary': 4, 'card-wait': 2,
    'card-flip-common': 0, 'card-flip-uncommon': 1, 'card-flip-rare': 2, 'card-flip-veryrare': 3, 'card-flip-legendary': 4};
  // эффекты карточки: сначала эти данные (у одного эффекта бывает несколько звуков), потом остальные с обычными
  var CARD_DATA = [
    ['damage', {amount: 7}], ['damage', {amount: 2, light: true}], ['damage', {amount: 14, heavy: true}],
    ['damage', {amount: 18, hit: {n: 1, k: '', s: '', t: [], c: true, m: ''}}],          // критический удар — свой звук (dmg-crit)
    ['damage', {amount: 7, hit: {n: 1, k: 'n', s: 'claws', t: ['slash'], c: false, m: ''}}],      // «Когти» — прежний рисунок, свой звук
    ['shield', {amount: 4}], ['shield', {amount: 2, soft: true}], ['heal', {amount: 8}], ['down', {amount: 9}],
    ['death-ok', {s: 2, f: 1}], ['death-fail', {s: 1, f: 2}], ['death-crit-fail', {s: 1, f: 2}], ['revive', {amount: 1}],
    ['cond', {id: 'poisoned'}], ['cond-off', {name: 'Отравлен'}], ['level', {level: 5}],
    ['blocked', {hit: {n: 1, k: 'm', s: 'fire', t: ['fire'], c: false, m: 'i'}}]
  ];
  var SKIP_CARDS = {final: 1, temp: 1, stable: 1, dead: 1};     // служебные и повторы: их звуки лучше показывают другие эффекты

  function hitFor(key) {                                  // удар, как его вписал бы сервер, по ключу реестра (w:longsword, type:fire …)
    var kv = String(key).split(':'), ty = kv[0] === 'type' ? kv[1] : (['slash', 'pierce', 'bludg'].indexOf(kv[1]) >= 0 ? kv[1] : '');
    if (key === 'ko') return {n: 1, k: 'ko', s: '', t: ['bludg'], c: false, m: ''};      // «оглушён»: рукопашный удар, как на сайте чаще всего
    if (kv.length < 2) return {n: 1, k: '', s: '', t: [], c: false, m: ''};
    return {n: 1, k: kv[0] === 'type' ? 'm' : kv[0], s: kv[0] === 'type' ? '' : kv[1], t: ty ? [ty] : [], c: false, m: ''};
  }
  // сцены со своим звуком, хотя семейство у них общее
  var OWN = {'w:greatsword': 'cleave', 'w:dagger-thrown': 'fan', 'w:longbow': 'longbow', 'w:antimatter-rifle': 'antimatter', 's:eldritch-blast': 'eldritch', 'f:sneak-attack': 'sneak',
    'w:grapple': 'grapple', 'w:kick': 'kick', 'n:kick': 'kick', 'w:headbutt': 'headbutt', 'w:shield': 'bash', 'e:lava': 'lava', 's:flame-strike': 'pillar', 'f:divine-smite': 'smite', 's:branding-smite': 'smite',
    's:finger-of-death': 'skull', 's:moonbeam': 'moon', 's:spirit-guardians': 'spirits'};
  // какой звук издаёт финал добивания: по семейству, у некоторых — по параметрам (так же решают static/fx-finales*.js)
  function finSound(key, type) {
    var r = FX.FINALS[key], o = (r && r.opts) || {}, fam = (r && r.fam) || key;
    if (/:breath$/.test(fam)) return 'fin-breath-' + (type || 'fire');
    if (OWN[key]) return 'fin-' + OWN[key];
    if (fam === 'pierce') return o.snd ? 'fin-' + o.snd : o.venom ? 'fin-sting' : o.n === 3 ? 'fin-rapier' : o.n > 3 ? 'fin-spikes' : 'fin-pierce';
    if (fam === 'impale' && o.prongs) return 'fin-trident';
    if (fam === 'rubble') return o.more === 2 ? 'fin-quake' : o.more === 1 ? 'fin-flail' : o.snd ? 'fin-rubble' : 'fin-sling';
    if (fam === 'strips') return 'fin-' + (o.snd || 'whip');
    if (fam === 'squash') return o.big ? 'fin-smash' : 'fin-squash';
    if (fam === 'launch' && o.dir) return 'fin-wave';
    if (fam === 'glass') return o.snd ? 'fin-glass' : 'fin-stool';
    if (fam === 'sink' && o.ladder === 'ice') return 'fin-drown';
    return 'fin-' + (o.snd || fam);
  }

  var MAP = null;
  function map() {
    if (MAP) return MAP;
    MAP = {};
    function put(k, v) { if (k && !MAP[k]) MAP[k] = v; }
    Object.keys(SCENE_DATA).forEach(function (n) {
      var s = (FX.sceneVersion && FX.sceneVersion(n) === 'new' && FX.SCENES_NEXT && FX.SCENES_NEXT[n]) || (FX.SCENES || {})[n];
      if (s && s.sound && (!s.hold || HOLD_OK[n])) put(s.sound, {t: 'scene', n: n, d: SCENE_DATA[n]});
    });
    if (FX.SCENES && FX.SCENES.shock) put('shock-daze', {t: 'scene', n: 'shock', d: {who: 'Борин', kind: 'stun'}});      // та же сцена, другой исход — свой звук
    if (FX.SCENES && FX.SCENES['loot-cards']) Object.keys(LOOT).forEach(function (k) { put(k, {t: 'scene', n: 'loot-cards', d: chest(LOOT[k])}); });
    var probe = function (n, d) {
      try { var b = FX.CARDS[n].build(d); put(b.sound, {t: 'card', n: n, d: d, tier: b.tier || 'normal'}); } catch (e) { /* нет такого эффекта */ }
    };
    CARD_DATA.forEach(function (x) { if (FX.CARDS && FX.CARDS[x[0]]) probe(x[0], x[1]); });
    Object.keys(FX.CARDS || {}).forEach(function (n) { if (!SKIP_CARDS[n]) probe(n, {amount: 7}); });
    if (FX.DMG) FX.DMG.keys().sort().forEach(function (k) {
      // у дыхания звук свой для каждого вида урона — пробуем все
      (/:breath$/.test(k) ? TYPES : ['']).forEach(function (t) {
        var hit = hitFor(k); if (t) hit.t = [t];
        var rec = FX.DMG.recipe(hit);
        try { var r = rec && rec({amount: 7, hit: hit}, 'normal', 0); if (r) put(r.sound, {t: 'card', n: 'damage', d: {amount: 7, hit: hit}, tier: 'normal'}); } catch (e) { /* без ролика */ }
      });
    });
    if (FX.FINALS && FX.finish) {
      Object.keys(FX.FINALS).forEach(function (k) {
        if (/:breath$/.test(k)) TYPES.forEach(function (t) { put(finSound(k, t), {t: 'fin', n: k, type: t}); });      // дыхание: десять записей, по виду урона
        else put(finSound(k), {t: 'fin', n: k});
      });
    }
    return MAP;
  }

  /* ---------- сцена в углу: карточка героя и строка врага ---------- */
  var stage, tile, row, clean, fin = null, demoCtx = null;
  // пометка у хитов — как в таблице боя (templates/_combat.html)
  var KO_MARK = '<span class="ko-mark"><svg class="ic" aria-hidden="true"><use href="../static/icons.svg#u-ko"></use></svg> оглушён</span>';
  function mount() {
    if (stage) return stage;
    stage = document.createElement('aside');
    stage.className = 'sounds-stage'; stage.hidden = true; stage.setAttribute('aria-label', 'Сцена анимаций');
    stage.innerHTML = '<div class="sounds-stage-t"><b>Анимация</b><span class="small muted" aria-live="polite"></span></div>' +
      '<div class="sounds-stage-body" aria-hidden="true"><div class="party-page"><div class="member-tiles">' +
      '<div class="member-tile status-alive" data-fx-key="pc-2" data-fx-name="Борин"><span class="party-portrait"><span class="mini-avatar pm-7">Б</span>' +
      '<span class="party-level">4</span></span><span class="mt-body"><b class="mt-name">Борин</b><span class="mt-sub">Воин 4 · Аня</span>' +
      '<span class="mt-hp"><span class="hpbar"><span style="width:100%"></span></span> <span class="hp-v"><span class="hp-n">44</span>/44</span></span><span class="mt-icons"></span></span></div>' +
      '</div></div><div class="table-wrap"><table class="table combat-table"><tbody><tr class="kind-enemy"><td class="turn-mark"></td>' +
      '<td class="who" data-fx-anchor>Гоблин <span class="kind-tag">враг</span></td><td><b>9</b></td></tr></tbody></table></div></div>';
    document.body.append(stage);
    tile = stage.querySelector('.member-tile'); row = stage.querySelector('tr'); clean = row.cloneNode(true);
    return stage;
  }
  function note(t) { if (stage) stage.querySelector('.sounds-stage-t span').textContent = t || ''; }
  function stop() {
    if (FX.skip) FX.skip();                               // сцена на весь экран
    if (fin) {
      var f = fin; fin = null; try { f.end(); } catch (e) { /* уже закончился */ }
    }
    // строка снова обычная: прерванный финал гаснет ещё 0,4 с и потом снимает «fx-gone» со старой строки, а «оглушён» остаётся на ней до следующего показа
    if (row) { var fresh = clean.cloneNode(true); row.replaceWith(fresh); row = fresh; }
    FX.onSound = null;
    if (demoCtx) { try { demoCtx.close(); } catch (e) { /* уже закрыт */ } demoCtx = null; }
    note('');
  }
  var WHERE = {scene: 'на весь экран', card: 'на карточке героя', fin: 'на строке врага'};

  window.SoundStage = {
    finSound: finSound,
    // какой звук издаёт удар или добивание этим оружием (ключ реестра, w:pistol)
    soundOf: function (key, fin) {
      if (fin) return finSound(key);
      var hit = hitFor(key), rec = FX.DMG && FX.DMG.recipe(hit), r = rec && rec({amount: 7, hit: hit}, 'normal', 0); return (r && r.sound) || '';
    },
    has: function (key) { return !!map()[key]; },
    where: function (key) { var m = map()[key]; return m ? WHERE[m.t] : ''; },
    show: function (on) { mount().hidden = !on; if (!on) stop(); },
    stop: stop,
    // показ без карточки звука (страница «Что нового»): сцена, эффект карточки героя или мини-карточка — со своим звуком сайта
    demo: function (m) {
      mount(); stop(); var d = JSON.parse(JSON.stringify(m.d || {}));
      // звук: сцены и эффекты просят его через FX.onSound, а на страницах лаборатории его никто не задаёт — играем сами
      var Audio = window.AudioContext || window.webkitAudioContext;
      if (Audio) {
        if (!demoCtx || demoCtx.state === 'closed') demoCtx = new Audio();
        var a = demoCtx; if (a.resume) a.resume();
        FX.onSound = function (k, tier) { if (a.state !== 'closed' && FX.TUNES[k]) FX.TUNES[k](a, tier); };
      }
      if (m.t === 'scene') FX.scene(m.n, d);
      else if (m.t === 'card') { stage.hidden = false; note(m.note || WHERE.card); FX.card(tile, m.n, m.n === 'damage' && m.key ? Object.assign({amount: 7}, d, {hit: hitFor(m.key)}) : d); }
      else if (m.t === 'fin' && FX.finish) {
        stage.hidden = false; note(m.note || WHERE.fin); var el = row, hit = hitFor(m.n), h; if (m.type) hit.t = [m.type];      // у дыхания — свой вид урона
        h = fin = FX.finish(el, hit, {recipe: m.n, onDone: function () { if (fin === h) fin = null; el.classList.remove('fx-gone', 'fallen'); }});
      }
      else if (m.t === 'float' && FX.float) FX.float(m.n, d, m.n === 'damage' ? '<div class="mini-avatar">Э</div>' : '', m.n === 'damage' ? 'Эйр' : '');
    },
    // a — AudioContext страницы звуков: в него идут и звук нажатой карточки, и звуки самой анимации
    run: function (key, a) {
      var m = map()[key]; if (!m) return false;
      mount(); stop();
      FX.onSound = function (k, tier) { if (a.state !== 'closed' && FX.TUNES[k]) FX.TUNES[k](a, tier); };
      note(WHERE[m.t]);
      if (m.t === 'scene') FX.scene(m.n, JSON.parse(JSON.stringify(m.d)));
      else if (m.t === 'card') {
        // карточка гасит звук, если эффекты идут чаще раза в 0,45 с — при быстром переборе версий звук играем сами
        FX.card(tile, m.n, Object.assign(JSON.parse(JSON.stringify(m.d)), {silent: true}));
        FX.TUNES[key](a, m.tier);
      } else if (m.t === 'fin') {
        // «оглушён»: враг жив, и строка такой и остаётся — приглушена, с пометкой у хитов, как в бою; остальные финалы возвращают обычную строку
        var ko = m.n === 'ko', el = row;
        if (ko) el.lastElementChild.innerHTML = KO_MARK;
        var hit = hitFor(m.n); if (m.type) hit.t = [m.type];
        // слой финала поверх закреплённой сцены движок держит сам (fx-finish.js, pinned) — прокрутку здесь не вычитать
        var h = fin = FX.finish(el, hit, {recipe: m.n, onDone: function () {
          if (fin === h) fin = null;
          el.classList.remove('fx-gone'); el.classList.toggle('fallen', ko); el.classList.toggle('knocked', ko);
        }});
      }
      return true;
    }
  };
})();
