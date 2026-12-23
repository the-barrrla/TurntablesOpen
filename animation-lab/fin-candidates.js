/* Лаборатория: варианты звуков финалов добивания. С 22.12.2026 первым у каждого финала идёт вариант ElevenLabs — он же играет на сайте
   (static/fx-picks.js), дальше остальные записи ElevenLabs, варианты моделей с компьютера Мастера (11 декабря 2026) и «Синтез» — как звучало раньше.
   Файлы — animation-lab/fin-sounds/.
   Подключается в лаборатории после fx-finales.js и fx-picks.js; сайт этот файл не грузит.
   Все варианты одного финала одинаково громкие. Кнопка «Скопировать выбор» — список выбранного. */
(function () {
  'use strict';
  var FX = window.FX; if (!FX || !FX.TUNES || !FX.soundVersions) return;
  var BASE = new URL('fin-sounds/', document.currentScript.src).href;   // рядом с этим файлом: сайт отдаёт лабораторию по /lab/
  var MODELS = {eleven: 'ElevenLabs', moss: 'MOSS', sa3: 'Stable Audio', sync: 'Под анимацию', redo: 'Заново', fresh: 'Новый'};
  // финал → [[файл без .mp3, громкость в дБ], …] — первым тот, что на сайте
  var CAND = {
    "fin-claws": [["fin-claws/eleven-3", -12.3], ["fin-claws/eleven-1", -14.0], ["fin-claws/eleven-2", -10.0], ["fin-claws/moss-1", -9.6], ["fin-claws/moss-2", -9.4], ["fin-claws/sa3-1", -8.5], ["fin-claws/sa3-2", -9.7], ["fin-claws/moss-3", -9.1]],
    "fin-cut": [["fin-cut/eleven-1", -14.0], ["fin-cut/eleven-2", -12.8], ["fin-cut/eleven-3", -14.1], ["fin-cut/moss-1", -9.1], ["fin-cut/moss-2", -9.2], ["fin-cut/moss-3", -9.2], ["fin-cut/sa3-1", -2.4], ["fin-cut/sa3-2", -5.2]],
    "fin-ash": [["fin-ash/eleven-2", -11.2], ["fin-ash/eleven-1", -8.3], ["fin-ash/sa3-1", -9.0], ["fin-ash/sa3-2", -7.4], ["fin-ash/moss-1", 0], ["fin-ash/moss-2", 0], ["fin-ash/moss-3", -4.2]],
    "fin-shatter": [["fin-shatter/eleven-1", -7.8], ["fin-shatter/eleven-2", -8.4], ["fin-shatter/sa3-1", -7.6], ["fin-shatter/sa3-2", -7.2], ["fin-shatter/moss-1", -1.6], ["fin-shatter/moss-2", -0.7], ["fin-shatter/moss-3", 0]],
    "fin-chop": [["fin-chop/eleven-1", -8.5], ["fin-chop/eleven-2", -9.0], ["fin-chop/sa3-1", -6.3], ["fin-chop/sa3-2", -7.6], ["fin-chop/moss-1", -4.2], ["fin-chop/moss-2", -8.4], ["fin-chop/moss-3", -1.8]],
    "fin-whip": [["fin-whip/eleven-1", -13.9], ["fin-whip/eleven-2", -13.6], ["fin-whip/redo-1", -9.5], ["fin-whip/redo-2", -9.5], ["fin-whip/redo-3", -9.4], ["fin-whip/redo-4", -2.1], ["fin-whip/moss-1", -0.2], ["fin-whip/moss-2", -1.3], ["fin-whip/moss-3", -1.6]],
    "fin-pierce": [["fin-pierce/eleven-1", -11.6], ["fin-pierce/eleven-2", -11.3], ["fin-pierce/moss-1", -7.3], ["fin-pierce/moss-2", -9.4], ["fin-pierce/sa3-1", -3.1], ["fin-pierce/sa3-2", -1.3], ["fin-pierce/moss-3", -8.5]],
    "fin-impale": [["fin-impale/eleven-1", -11.1], ["fin-impale/eleven-2", -10.6], ["fin-impale/sa3-1", -5.5], ["fin-impale/sa3-2", -3.5], ["fin-impale/moss-1", -6.9], ["fin-impale/moss-2", -8.9], ["fin-impale/moss-3", -6.9]],
    "fin-pinned": [["fin-pinned/eleven-2", -11.2], ["fin-pinned/eleven-1", -12.8], ["fin-pinned/sa3-1", -3.5], ["fin-pinned/moss-1", -8.7], ["fin-pinned/sa3-2", -4.7], ["fin-pinned/moss-2", -10.4], ["fin-pinned/moss-3", -7.3]],
    "fin-bolt": [["fin-bolt/eleven-1", -11.6], ["fin-bolt/eleven-2", -11.9], ["fin-bolt/moss-1", -7.5], ["fin-bolt/moss-2", -9.3], ["fin-bolt/moss-3", -2.2]],
    "fin-rubble": [["fin-rubble/eleven-2", -10.6], ["fin-rubble/eleven-1", -11.5], ["fin-rubble/moss-1", -2.9], ["fin-rubble/sa3-1", 0], ["fin-rubble/moss-2", -5.2], ["fin-rubble/sa3-2", 0], ["fin-rubble/moss-3", -6.2]],
    "fin-squash": [["fin-squash/eleven-1", -7.3], ["fin-squash/eleven-2", -9.7], ["fin-squash/moss-1", -0.9], ["fin-squash/sa3-1", -4.8], ["fin-squash/moss-2", -7.3], ["fin-squash/sa3-2", -2.5], ["fin-squash/moss-3", -5.9]],
    "fin-smash": [["fin-smash/eleven-1", -9.2], ["fin-smash/eleven-2", -8.4], ["fin-smash/moss-1", -7.5], ["fin-smash/moss-2", -7.6], ["fin-smash/sa3-1", 0], ["fin-smash/sa3-2", 0], ["fin-smash/moss-3", -6.9]],
    "fin-launch": [["fin-launch/eleven-2", -8.3], ["fin-launch/eleven-1", -6.5], ["fin-launch/moss-1", -8.1], ["fin-launch/sa3-1", -6.4], ["fin-launch/sa3-2", -5.9], ["fin-launch/moss-2", -8.8], ["fin-launch/moss-3", -8.7]],
    "fin-pixels": [["fin-pixels/eleven-1", -8.5], ["fin-pixels/eleven-2", -10.8], ["fin-pixels/eleven-3", -10.4], ["fin-pixels/sa3-1", -5.3], ["fin-pixels/sa3-2", -7.6], ["fin-pixels/moss-1", -9.1], ["fin-pixels/moss-2", -9.1], ["fin-pixels/moss-3", -4.9]],
    "fin-glass": [["fin-glass/eleven-1", -11.7], ["fin-glass/eleven-2", -11.8], ["fin-glass/eleven-3", -11.0], ["fin-glass/moss-1", -8.7], ["fin-glass/moss-2", -9.2], ["fin-glass/sa3-1", -6.0], ["fin-glass/moss-3", -9.1], ["fin-glass/sa3-2", -4.7]],
    "fin-bite": [["fin-bite/eleven-1", -12.8], ["fin-bite/eleven-2", -12.1], ["fin-bite/sync-1", -6.2], ["fin-bite/sync-2", -6.6], ["fin-bite/sync-3", -8.4], ["fin-bite/moss-1", -9.3], ["fin-bite/moss-2", -7.8], ["fin-bite/sa3-1", -4.7], ["fin-bite/sa3-2", -1.7], ["fin-bite/moss-3", -5.6]],
    "fin-squeeze": [["fin-squeeze/eleven-1", -12.1], ["fin-squeeze/eleven-2", -12.6], ["fin-squeeze/sa3-1", 0], ["fin-squeeze/moss-1", -3.1], ["fin-squeeze/sa3-2", -1.8], ["fin-squeeze/moss-2", -1.2], ["fin-squeeze/moss-3", 0]],
    "fin-drag": [["fin-drag/eleven-1", -12.2], ["fin-drag/eleven-2", -13.4], ["fin-drag/sa3-1", -5.5], ["fin-drag/sa3-2", -7.0], ["fin-drag/moss-1", -0.7], ["fin-drag/moss-2", -1.1], ["fin-drag/moss-3", -0.1]],
    "fin-charred": [["fin-charred/eleven-1", -15.3], ["fin-charred/eleven-2", -12.0], ["fin-charred/moss-1", -9.1], ["fin-charred/sa3-1", -2.2], ["fin-charred/sa3-2", -3.8], ["fin-charred/moss-2", -8.6], ["fin-charred/moss-3", -9.4]],
    "fin-blast": [["fin-blast/eleven-1", -9.1], ["fin-blast/eleven-2", -7.6], ["fin-blast/sa3-1", -7.3], ["fin-blast/sa3-2", -7.5], ["fin-blast/moss-1", -7.5], ["fin-blast/moss-2", -7.5], ["fin-blast/moss-3", -7.5]],
    "fin-melt": [["fin-melt/eleven-1", -12.5], ["fin-melt/eleven-2", -10.5], ["fin-melt/sa3-1", -12.0], ["fin-melt/sa3-2", -12.0], ["fin-melt/moss-1", -10.9], ["fin-melt/moss-2", 0], ["fin-melt/moss-3", -10.6]],
    "fin-wilt": [["fin-wilt/eleven-2", -14.9], ["fin-wilt/eleven-1", -14.3], ["fin-wilt/moss-1", -10.7], ["fin-wilt/moss-2", -8.4], ["fin-wilt/moss-3", -7.5], ["fin-wilt/sa3-1", -9.7], ["fin-wilt/sa3-2", -9.1]],
    "fin-wither": [["fin-wither/eleven-1", -16.7], ["fin-wither/eleven-2", -16.1], ["fin-wither/sa3-1", -11.0], ["fin-wither/sa3-2", -11.0], ["fin-wither/moss-1", -11.0], ["fin-wither/moss-2", -9.5], ["fin-wither/moss-3", -8.0]],
    "fin-radiate": [["fin-radiate/eleven-1", -15.6], ["fin-radiate/eleven-2", -15.7], ["fin-radiate/moss-1", -9.0], ["fin-radiate/moss-2", -9.0], ["fin-radiate/moss-3", -9.0], ["fin-radiate/sa3-1", -9.2], ["fin-radiate/sa3-2", -9.1]],
    "fin-implode": [["fin-implode/eleven-1", -11.4], ["fin-implode/eleven-2", -12.0], ["fin-implode/moss-1", -9.4], ["fin-implode/sa3-1", -9.2], ["fin-implode/sa3-2", -9.2], ["fin-implode/moss-2", -9.1], ["fin-implode/moss-3", -9.0]],
    "fin-crt": [["fin-crt/eleven-1", -13.7], ["fin-crt/eleven-2", -13.4], ["fin-crt/sa3-1", -9.1], ["fin-crt/sa3-2", -8.0], ["fin-crt/moss-1", -8.6], ["fin-crt/moss-2", -8.1], ["fin-crt/moss-3", 0]],
    "fin-hush": [["fin-hush/eleven-1", -17.1], ["fin-hush/eleven-2", -17.2], ["fin-hush/eleven-3", -17.2], ["fin-hush/moss-1", -10.6], ["fin-hush/moss-2", -11.1], ["fin-hush/sa3-1", -11.3], ["fin-hush/sa3-2", -11.2], ["fin-hush/moss-3", -10.2]],
    "fin-bleed": [["fin-bleed/eleven-1", -6.5], ["fin-bleed/eleven-2", -6.5], ["fin-bleed/moss-1", 0], ["fin-bleed/moss-2", -0.2], ["fin-bleed/sa3-1", 0], ["fin-bleed/sa3-2", -3.9], ["fin-bleed/moss-3", 0]],
    "fin-sink": [["fin-sink/eleven-2", -12.7], ["fin-sink/eleven-1", -10.7], ["fin-sink/moss-1", -11.0], ["fin-sink/sa3-1", -6.5], ["fin-sink/sa3-2", -9.4], ["fin-sink/moss-2", -8.4], ["fin-sink/moss-3", -10.1]],
    "fin-explode": [["fin-explode/eleven-1", -10.8], ["fin-explode/eleven-2", -11.3], ["fin-explode/sa3-1", -7.5], ["fin-explode/sa3-2", -7.6], ["fin-explode/moss-1", -7.6], ["fin-explode/moss-2", -7.6], ["fin-explode/moss-3", -7.7]],
    "fin-crater": [["fin-crater/fresh-2", -4.6]],
    "fin-holes": [["fin-holes/eleven-1", -11.7], ["fin-holes/eleven-2", -13.4], ["fin-holes/sa3-1", -9.4], ["fin-holes/sa3-2", -9.5], ["fin-holes/moss-1", -9.1], ["fin-holes/moss-2", -8.9], ["fin-holes/moss-3", -7.2]],
    "fin-rainbow": [["fin-rainbow/eleven-1", -14.7], ["fin-rainbow/eleven-2", -14.3], ["fin-rainbow/sa3-1", -8.9], ["fin-rainbow/sa3-2", -8.9], ["fin-rainbow/moss-1", -8.9], ["fin-rainbow/moss-2", -9.1], ["fin-rainbow/moss-3", -8.6]],
    "fin-disintegrate": [["fin-disintegrate/eleven-2", -12.5], ["fin-disintegrate/eleven-1", -13.6], ["fin-disintegrate/moss-1", -6.2], ["fin-disintegrate/moss-2", -8.6], ["fin-disintegrate/moss-3", -8.6]],
    "fin-rapier": [["fin-rapier/eleven-1", -14.3], ["fin-rapier/eleven-2", -14.1]],
    "fin-trident": [["fin-trident/eleven-1", -11.0], ["fin-trident/eleven-2", -9.5]],
    "fin-flail": [["fin-flail/eleven-2", -14.9], ["fin-flail/eleven-1", -12.2]],
    "fin-sling": [["fin-sling/eleven-1", -8.6], ["fin-sling/eleven-2", -9.9]],
    "fin-stool": [["fin-stool/eleven-1", -10.2], ["fin-stool/eleven-2", -12.7], ["fin-stool/eleven-3", -9.9]],
    "fin-sting": [["fin-sting/eleven-2", -12.0], ["fin-sting/eleven-1", -12.1]],
    "fin-ko": [["fin-ko/eleven-2", -9.0], ["fin-ko/eleven-1", -7.1]],
    "fin-storm": [["fin-storm/eleven-1", -13.2], ["fin-storm/eleven-2", -14.0]],
    "fin-quake": [["fin-quake/eleven-2", -8.8], ["fin-quake/eleven-1", -9.7]],
    "fin-wave": [["fin-wave/eleven-2", -11.1], ["fin-wave/eleven-1", -9.5]],
    "fin-spikes": [["fin-spikes/eleven-1", -12.5], ["fin-spikes/eleven-2", -13.2]],
    "fin-drown": [["fin-drown/eleven-1", -11.4], ["fin-drown/eleven-2", -9.8]],
    "fin-gun": [["fin-gun/eleven-1", -8.0], ["fin-gun/eleven-2", -11.4], ["fin-gun/eleven-3", -2.7], ["fin-gun/eleven-4", -5.0]],
    "fin-gun-big": [["fin-gun-big/eleven-1", -11.5], ["fin-gun-big/eleven-2", -8.0], ["fin-gun-big/eleven-3", -5.9], ["fin-gun-big/eleven-4", -7.2]],
    "fin-gun-burst": [["fin-gun-burst/eleven-1", -11.4], ["fin-gun-burst/eleven-2", -12.2], ["fin-gun-burst/eleven-3", -11.4]],
    "fin-gun-shot": [["fin-gun-shot/eleven-1", -12.9], ["fin-gun-shot/eleven-2", -13.0], ["fin-gun-shot/eleven-3", -12.5], ["fin-gun-shot/eleven-4", -13.5]],
    "fin-laser": [["fin-laser/eleven-1", -10.6], ["fin-laser/eleven-2", -9.7], ["fin-laser/eleven-3", -11.6], ["fin-laser/eleven-4", -10.6]],
    "fin-flense": [["fin-flense/eleven-1", -12.0], ["fin-flense/eleven-2", -13.7]],
    "fin-twin": [["fin-twin/eleven-1", -15.1], ["fin-twin/eleven-2", -14.5]],
    "fin-cleave": [["fin-cleave/eleven-1", -13.3], ["fin-cleave/eleven-2", -14.8]],
    "fin-fan": [["fin-fan/eleven-1", -5.8], ["fin-fan/eleven-2", -1.6]],
    "fin-longbow": [["fin-longbow/eleven-1", -14.5], ["fin-longbow/eleven-2", -13.0]],
    "fin-antimatter": [["fin-antimatter/eleven-1", -9.4], ["fin-antimatter/eleven-2", -8.1]],
    "fin-eldritch": [["fin-eldritch/eleven-1", -11.3], ["fin-eldritch/eleven-2", -11.7]],
    "fin-sneak": [["fin-sneak/eleven-1", -10.8], ["fin-sneak/eleven-2", -10.2]],
    "fin-kick": [["fin-kick/eleven-1", -5.4], ["fin-kick/eleven-2", -7.1]],
    "fin-headbutt": [["fin-headbutt/eleven-2", -10.4], ["fin-headbutt/eleven-1", -7.4]],
    "fin-bash": [["fin-bash/eleven-1", -14.6], ["fin-bash/eleven-2", -14.9]],
    "fin-lava": [["fin-lava/eleven-2", -14.5], ["fin-lava/eleven-1", -15.0]],
    "fin-pillar": [["fin-pillar/eleven-1", -10.2], ["fin-pillar/eleven-2", -11.6]],
    "fin-smite": [["fin-smite/eleven-1", -9.8], ["fin-smite/eleven-2", -9.1]],
    "fin-skull": [["fin-skull/eleven-1", -11.3], ["fin-skull/eleven-2", -12.8]],
    "fin-moon": [["fin-moon/eleven-2", -17.8], ["fin-moon/eleven-1", -18.8]],
    "fin-spirits": [["fin-spirits/eleven-1", -14.9], ["fin-spirits/eleven-2", -14.6]],
    "fin-breath-fire": [["fin-breath-fire/eleven-1", -12.8], ["fin-breath-fire/eleven-2", -11.3]],
    "fin-breath-cold": [["fin-breath-cold/eleven-1", -13.3], ["fin-breath-cold/eleven-2", -13.1]],
    "fin-breath-acid": [["fin-breath-acid/eleven-1", -13.8], ["fin-breath-acid/eleven-2", -13.5]],
    "fin-breath-poison": [["fin-breath-poison/eleven-1", -13.0], ["fin-breath-poison/eleven-2", -12.6]],
    "fin-breath-lightning": [["fin-breath-lightning/eleven-1", -14.5], ["fin-breath-lightning/eleven-2", -14.8]],
    "fin-breath-thunder": [["fin-breath-thunder/eleven-1", -13.5], ["fin-breath-thunder/eleven-2", -13.3]],
    "fin-breath-necrotic": [["fin-breath-necrotic/eleven-1", -12.9], ["fin-breath-necrotic/eleven-2", -12.6]],
    "fin-breath-radiant": [["fin-breath-radiant/eleven-1", -13.5], ["fin-breath-radiant/eleven-2", -13.5]],
    "fin-breath-force": [["fin-breath-force/eleven-1", -11.9], ["fin-breath-force/eleven-2", -11.7]],
    "fin-breath-psychic": [["fin-breath-psychic/eleven-1", -12.8], ["fin-breath-psychic/eleven-2", -13.5]],
    "fin-grapple": [["fin-grapple/eleven-1", -10.6], ["fin-grapple/eleven-2", -10.9], ["fin-grapple/eleven-3", -12.0]],
    "fin-dart": [["fin-dart/eleven-1", -9.1], ["fin-dart/eleven-2", -8.5]]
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
  // выбор версии с круга ElevenLabs хранится заново (раньше — 'sound-version:'): там, где уже щёлкали по старым вариантам, иначе играли бы они
  var KEY = 'fin-version:';
  function stored(k) { try { return localStorage.getItem(KEY + k); } catch (e) { return null; } }
  var setSoundVersion = FX.setSoundVersion;
  FX.setSoundVersion = function (k, v) {
    if (!CAND[k]) return setSoundVersion(k, v);
    if (!FX.soundVersions[k][v]) return false;
    try { localStorage.setItem(KEY + k, v); return true; } catch (e) { return false; }
  };
  var soundVersion = FX.soundVersion, soundVersionIds = FX.soundVersionIds, soundVersionLabel = FX.soundVersionLabel;
  FX.soundVersion = function (k) {
    if (!CAND[k]) return soundVersion(k);
    var v = stored(k); return v && FX.soundVersions[k][v] ? v : id(CAND[k][0][0]);
  };
  FX.soundVersionIds = function (k) { return CAND[k] ? CAND[k].map(function (c) { return id(c[0]); }).concat('new') : soundVersionIds(k); };
  FX.soundVersionLabel = function (k, v) { return CAND[k] ? (v === 'new' ? 'Синтез' : label(v) + (v === id(CAND[k][0][0]) ? ' (на сайте)' : '')) : soundVersionLabel(k, v); };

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
