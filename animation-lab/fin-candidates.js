/* Лаборатория: варианты звуков финалов добивания, сделанные ИИ-моделями на компьютере Мастера (декабрь 2026).
   Файлы — animation-lab/fin-sounds/. Подключается в лаборатории после fx-finales.js и fx-picks.js;
   сайт этот файл не грузит: там финалы звучат прежним синтезом, пока Мастер не выберет вариант (выбранные — в static/fx-picks.js).
   У каждого финала: варианты моделей (лучший по оценке CLAP — первым и выбран по умолчанию) и «Синтез» — как звучит сейчас.
   Громкость варианта подобрана по прежнему звуку того же финала. Кнопка «Скопировать выбор» — список выбранного. */
(function () {
  'use strict';
  var FX = window.FX; if (!FX || !FX.TUNES || !FX.soundVersions) return;
  var BASE = new URL('fin-sounds/', document.currentScript.src).href;   // рядом с этим файлом: сайт отдаёт лабораторию по /lab/
  var MODELS = {moss: 'MOSS', sa3: 'Stable Audio', sync: 'Под анимацию', redo: 'Заново', fresh: 'Новый'};
  // финал → [[файл без .mp3, громкость в дБ], …] — лучший первым
  var CAND = {
    "fin-claws": [["fin-claws/moss-1", -9.7], ["fin-claws/moss-2", -9.7], ["fin-claws/sa3-1", -9.0], ["fin-claws/sa3-2", -9.7], ["fin-claws/moss-3", -9.7]],
    "fin-cut": [["fin-cut/moss-1", -9.5], ["fin-cut/moss-2", -9.5], ["fin-cut/moss-3", -9.5], ["fin-cut/sa3-1", -2.6], ["fin-cut/sa3-2", -5.6]],
    "fin-ash": [["fin-ash/sa3-1", -14.0], ["fin-ash/sa3-2", -12.3], ["fin-ash/moss-1", -4.8], ["fin-ash/moss-2", -4.1], ["fin-ash/moss-3", -9.0]],
    "fin-shatter": [["fin-shatter/sa3-1", -12.5], ["fin-shatter/sa3-2", -12.1], ["fin-shatter/moss-1", -7.2], ["fin-shatter/moss-2", -6.3], ["fin-shatter/moss-3", -3.0]],
    "fin-shatter-2": [["fin-shatter-2/moss-1", -14.0], ["fin-shatter-2/moss-2", -14.0], ["fin-shatter-2/sa3-1", -8.5], ["fin-shatter-2/sa3-2", -6.6], ["fin-shatter-2/moss-3", -13.8]],
    "fin-chop": [["fin-chop/sa3-1", -11.3], ["fin-chop/sa3-2", -12.6], ["fin-chop/moss-1", -9.1], ["fin-chop/moss-2", -14.0], ["fin-chop/moss-3", -6.8]],
    "fin-whip": [["fin-whip/redo-1", -14.0], ["fin-whip/redo-2", -14.0], ["fin-whip/redo-3", -14.0], ["fin-whip/redo-4", -7.0], ["fin-whip/moss-1", -4.9], ["fin-whip/moss-2", -7.3], ["fin-whip/moss-3", -6.6]],
    "fin-pierce": [["fin-pierce/moss-1", -14.0], ["fin-pierce/moss-2", -14.0], ["fin-pierce/sa3-1", -8.7], ["fin-pierce/sa3-2", -6.3], ["fin-pierce/moss-3", -14.0]],
    "fin-impale": [["fin-impale/sa3-1", -10.5], ["fin-impale/sa3-2", -8.6], ["fin-impale/moss-1", -11.8], ["fin-impale/moss-2", -13.8], ["fin-impale/moss-3", -11.8]],
    "fin-pinned": [["fin-pinned/sa3-1", -6.5], ["fin-pinned/moss-1", -11.8], ["fin-pinned/sa3-2", -7.6], ["fin-pinned/moss-2", -13.4], ["fin-pinned/moss-3", -10.3]],
    "fin-bolt": [["fin-bolt/moss-1", -13.6], ["fin-bolt/moss-2", -14.0], ["fin-bolt/moss-3", -7.1]],
    "fin-rubble": [["fin-rubble/moss-1", -8.1], ["fin-rubble/sa3-1", -1.3], ["fin-rubble/moss-2", -10.2], ["fin-rubble/sa3-2", -2.1], ["fin-rubble/moss-3", -11.8]],
    "fin-squash": [["fin-squash/moss-1", -7.5], ["fin-squash/sa3-1", -9.8], ["fin-squash/moss-2", -12.1], ["fin-squash/sa3-2", -7.4], ["fin-squash/moss-3", -10.7]],
    "fin-smash": [["fin-smash/moss-1", -6.0], ["fin-smash/moss-2", -6.0], ["fin-smash/sa3-1", 1.9], ["fin-smash/sa3-2", 5.7], ["fin-smash/moss-3", -5.3]],
    "fin-launch": [["fin-launch/moss-1", -14.0], ["fin-launch/sa3-1", -11.4], ["fin-launch/sa3-2", -10.9], ["fin-launch/moss-2", -14.0], ["fin-launch/moss-3", -13.8]],
    "fin-pixels": [["fin-pixels/sa3-1", -10.1], ["fin-pixels/sa3-2", -12.3], ["fin-pixels/moss-1", -14.0], ["fin-pixels/moss-2", -14.0], ["fin-pixels/moss-3", -9.8]],
    "fin-glass": [["fin-glass/moss-1", -14.0], ["fin-glass/moss-2", -14.0], ["fin-glass/sa3-1", -10.8], ["fin-glass/moss-3", -14.0], ["fin-glass/sa3-2", -9.6]],
    "fin-bite": [["fin-bite/sync-1", -11.3], ["fin-bite/sync-2", -11.7], ["fin-bite/sync-3", -13.3], ["fin-bite/moss-1", -14.0], ["fin-bite/moss-2", -12.5], ["fin-bite/sa3-1", -9.5], ["fin-bite/sa3-2", -6.3], ["fin-bite/moss-3", -10.5]],
    "fin-squeeze": [["fin-squeeze/sa3-1", -3.0], ["fin-squeeze/moss-1", -5.8], ["fin-squeeze/sa3-2", -4.9], ["fin-squeeze/moss-2", -4.3], ["fin-squeeze/moss-3", -0.7]],
    "fin-drag": [["fin-drag/sa3-1", -10.3], ["fin-drag/sa3-2", -11.8], ["fin-drag/moss-1", -5.7], ["fin-drag/moss-2", -5.7], ["fin-drag/moss-3", -5.1]],
    "fin-sleep": [["fin-sleep/sa3-1", -9.3], ["fin-sleep/sa3-2", -9.2], ["fin-sleep/moss-1", -10.5], ["fin-sleep/moss-2", -8.1], ["fin-sleep/moss-3", -6.1]],
    "fin-charred": [["fin-charred/moss-1", -14.0], ["fin-charred/sa3-1", -7.0], ["fin-charred/sa3-2", -8.7], ["fin-charred/moss-2", -14.0], ["fin-charred/moss-3", -14.0]],
    "fin-blast": [["fin-blast/sa3-1", -6.1], ["fin-blast/sa3-2", -6.1], ["fin-blast/moss-1", -6.1], ["fin-blast/moss-2", -6.1], ["fin-blast/moss-3", -6.1]],
    "fin-melt": [["fin-melt/sa3-1", -14.0], ["fin-melt/sa3-2", -14.0], ["fin-melt/moss-1", -14.0], ["fin-melt/moss-2", -1.9], ["fin-melt/moss-3", -14.0]],
    "fin-wilt": [["fin-wilt/moss-1", -14.0], ["fin-wilt/moss-2", -11.0], ["fin-wilt/moss-3", -10.3], ["fin-wilt/sa3-1", -12.6], ["fin-wilt/sa3-2", -11.9]],
    "fin-wither": [["fin-wither/sa3-1", -14.0], ["fin-wither/sa3-2", -14.0], ["fin-wither/moss-1", -14.0], ["fin-wither/moss-2", -12.5], ["fin-wither/moss-3", -10.8]],
    "fin-radiate": [["fin-radiate/moss-1", -14.0], ["fin-radiate/moss-2", -14.0], ["fin-radiate/moss-3", -14.0], ["fin-radiate/sa3-1", -14.0], ["fin-radiate/sa3-2", -14.0]],
    "fin-implode": [["fin-implode/moss-1", -14.0], ["fin-implode/sa3-1", -14.0], ["fin-implode/sa3-2", -14.0], ["fin-implode/moss-2", -14.0], ["fin-implode/moss-3", -14.0]],
    "fin-crt": [["fin-crt/sa3-1", -14.0], ["fin-crt/sa3-2", -14.0], ["fin-crt/moss-1", -14.0], ["fin-crt/moss-2", -13.3], ["fin-crt/moss-3", -3.4]],
    "fin-hush": [["fin-hush/moss-1", -9.7], ["fin-hush/moss-2", -10.2], ["fin-hush/sa3-1", -10.2], ["fin-hush/sa3-2", -10.2], ["fin-hush/moss-3", -10.2]],
    "fin-bleed": [["fin-bleed/moss-1", 3.4], ["fin-bleed/moss-2", -3.2], ["fin-bleed/sa3-1", -1.6], ["fin-bleed/sa3-2", -6.9], ["fin-bleed/moss-3", 0.9]],
    "fin-sink": [["fin-sink/moss-1", -9.1], ["fin-sink/sa3-1", -4.6], ["fin-sink/sa3-2", -7.5], ["fin-sink/moss-2", -6.4], ["fin-sink/moss-3", -8.2]],
    "fin-explode": [["fin-explode/sa3-1", -12.2], ["fin-explode/sa3-2", -12.2], ["fin-explode/moss-1", -12.2], ["fin-explode/moss-2", -12.2], ["fin-explode/moss-3", -12.2]],
    "fin-crater": [["fin-crater/fresh-2", -4.6], ["fin-crater/fresh-1", -4.5], ["fin-crater/fresh-3", -3.7]],
    "fin-holes": [["fin-holes/sa3-1", -13.1], ["fin-holes/sa3-2", -13.1], ["fin-holes/moss-1", -13.1], ["fin-holes/moss-2", -13.1], ["fin-holes/moss-3", -11.9]],
    "fin-rainbow": [["fin-rainbow/sa3-1", -14.0], ["fin-rainbow/sa3-2", -14.0], ["fin-rainbow/moss-1", -14.0], ["fin-rainbow/moss-2", -14.0], ["fin-rainbow/moss-3", -14.0]],
    "fin-disintegrate": [["fin-disintegrate/moss-1", -12.6], ["fin-disintegrate/moss-2", -13.4], ["fin-disintegrate/moss-3", -14.0]]
  };

  var decoded = {};                                  // AudioBuffer годится для любого AudioContext: раскладываем файл один раз
  function buffer(a, f) {
    if (!decoded[f]) decoded[f] = fetch(BASE + f + '.mp3').then(function (r) { if (!r.ok) throw r; return r.arrayBuffer(); }).then(function (ab) {
      return new Promise(function (ok, bad) { var p = a.decodeAudioData(ab, ok, bad); if (p && p.catch) p.catch(bad); });
    }).catch(function (e) { delete decoded[f]; throw e; });
    return decoded[f];
  }
  function fileTune(f, db) {
    return function (a) {
      var out = FX.out(a), asked = a.currentTime;
      buffer(a, f).then(function (buf) {
        if (a.state === 'closed' || a.currentTime - asked > 1.5) return;
        var s = a.createBufferSource(), g = a.createGain();
        s.buffer = buf; g.gain.value = Math.pow(10, db / 20);
        s.connect(g); g.connect(out); s.start(Math.max(asked, a.currentTime));
      }).catch(function () { /* без звука */ });
    };
  }
  function id(f) { return f.split('/').pop(); }
  function label(v) { var m = /^([a-z0-9]+)-(\d+)$/.exec(v); return m ? (MODELS[m[1]] || m[1]) + ' ' + m[2] : v; }

  Object.keys(CAND).forEach(function (k) {
    var synth = FX.TUNES[k]; if (!synth) return;
    var versions = FX.soundVersions[k] = {new: synth};
    CAND[k].forEach(function (c) { versions[id(c[0])] = fileTune(c[0], c[1]); });
    FX.TUNES[k] = function (a, tier) { var t = versions[FX.soundVersion(k)] || synth; return t(a, tier); };
  });
  function stored(k) { try { return localStorage.getItem('sound-version:' + k); } catch (e) { return null; } }
  var soundVersion = FX.soundVersion, soundVersionIds = FX.soundVersionIds, soundVersionLabel = FX.soundVersionLabel;
  FX.soundVersion = function (k) {
    if (!CAND[k]) return soundVersion(k);
    var v = stored(k); return v && FX.soundVersions[k][v] ? v : id(CAND[k][0][0]);
  };
  FX.soundVersionIds = function (k) { return CAND[k] ? CAND[k].map(function (c) { return id(c[0]); }).concat('new') : soundVersionIds(k); };
  FX.soundVersionLabel = function (k, v) { return CAND[k] ? (v === 'new' ? 'Синтез' : label(v)) : soundVersionLabel(k, v); };

  // лаборатория включает анимацию, когда выбранный вариант уже загружен: иначе в первый раз звук отстал бы от картинки
  var ready = FX.soundReady;
  FX.soundReady = function (k, a) {
    var v = FX.soundVersion(k), c = (CAND[k] || []).filter(function (x) { return id(x[0]) === v; })[0];
    return c ? buffer(a, c[0]).catch(function () { /* без звука */ }) : ready ? ready(k, a) : Promise.resolve();
  };

  // список выбранного — для кнопки «Скопировать выбор» (sounds.js): только то, что выбрано руками на этом устройстве
  (window.LAB_COPY = window.LAB_COPY || []).push(function () {
    return Object.keys(CAND).filter(stored).map(function (k) { return k + ' — ' + FX.soundVersionLabel(k, FX.soundVersion(k)); });
  });
})();
