/* Лаборатория: варианты остальных звуков сайта (кроме финалов), сделанные ИИ-моделями на компьютере Мастера (декабрь 2026).
   Файлы — animation-lab/ai-sounds/. Подключается в лаборатории
   после fx-picks.js; сайт этот файл не грузит: там звуки остаются прежними, пока Мастер не выберет варианты.
   Нынешние версии звука остаются первыми и выбраны по умолчанию, варианты моделей — после них (лучший по оценке CLAP — первым).
   Громкость варианта подобрана по нынешнему звуку. Кнопка «Скопировать выбор» — список выбранного. */
(function () {
  'use strict';
  var FX = window.FX; if (!FX || !FX.TUNES || !FX.soundVersion) return;
  var BASE = new URL('ai-sounds/', document.currentScript.src).href;   // рядом с этим файлом: сайт отдаёт лабораторию по /lab/
  var MODELS = {moss: 'MOSS', sa3: 'Stable Audio', jingle: 'Джингл', motif: 'По мотиву', mix: 'Со звуком действия', sync: 'Под анимацию', redo: 'Заново', fresh: 'Новый', synth: 'Новый синтез', eleven: 'ElevenLabs'};
  // звук → [[файл без .mp3, громкость в дБ], …] — лучший первым
  var CAND = {
    "combat": [["combat/eleven-1", -10.0], ["combat/eleven-2", -12.1], ["combat/eleven-3", -9.2]],
    "combat-end": [["combat-end/eleven-1", -22.3], ["combat-end/eleven-2", -20.3], ["combat-end/eleven-3", -18.0]],
    "turn": [["turn/eleven-8", -17.2]],
    "hit": [["hit/eleven-8", -7.1]],
    "light-hit": [["light-hit/eleven-4", -14.5]],
    "heavy": [["heavy/eleven-1", -8.9]],
    "shield": [["shield/eleven-8", -26.4]],
    "shield-soft": [["shield-soft/eleven-7", -27.5]],
    "dmg-block": [["dmg-block/eleven-6", -14.4]],
    "dmg-crit": [["dmg-crit/eleven-6", -13.9]],
    "crit": [["crit/eleven-3", -19.5]],
    "nat20": [["nat20/eleven-8", -18.2], ["nat20/eleven-9", -17.7], ["nat20/eleven-10", -16.3], ["nat20/eleven-11", -17.5], ["nat20/eleven-15", -16.3]],
    "fumble": [["fumble/eleven-1", -25.1]],
    "nat1": [["nat1/eleven-3", -13.0]],
    "down": [["down/eleven-3", -12.5]],
    "death-ok": [["death-ok/eleven-3", -16.4]],
    "death-fail": [["death-fail/eleven-1", -13.9], ["death-fail/eleven-2", -17.1], ["death-fail/eleven-3", -13.2]],
    "death-crit": [["death-crit/eleven-2", -12.8]],
    "death-crit-fail": [["death-crit-fail/eleven-2", -11.6]],
    "stable": [["stable/eleven-1", -16.5], ["stable/eleven-2", -17.8], ["stable/fresh-1", -15.6]],
    "stable-set": [["stable-set/eleven-3", -18.8]],
    "rise": [["rise/eleven-1", -15.6], ["rise/eleven-2", -17.5], ["rise/eleven-3", -18.2]],
    "death": [["death/eleven-3", -14.0]],
    "resurrect": [["resurrect/eleven-6", -15.7], ["resurrect/eleven-7", -15.6], ["resurrect/eleven-10", -15.1], ["resurrect/eleven-12", -12.1], ["resurrect/eleven-13", -14.6], ["resurrect/eleven-14", -15.1], ["resurrect/eleven-15", -11.8]],
    "cond": [["cond/eleven-1", -20.6], ["cond/eleven-3", -19.5], ["cond/eleven-5", -16.1], ["cond/eleven-6", -14.0], ["cond/eleven-8", -18.4]],
    "clear": [["clear/eleven-1", -22.3], ["clear/eleven-2", -21.3], ["clear/eleven-4", -18.6], ["clear/eleven-7", -17.1]],
    "conc-start": [["conc-start/eleven-1", -22.8], ["conc-start/eleven-4", -24.2], ["conc-start/eleven-5", -23.4], ["conc-start/eleven-6", -24.7], ["conc-start/eleven-7", -22.8], ["conc-start/eleven-8", -25.3]],
    "conc-held": [["conc-held/eleven-1", -23.4], ["conc-held/eleven-4", -22.5], ["conc-held/eleven-5", -21.9], ["conc-held/eleven-7", -20.8]],
    "conc": [["conc/eleven-1", -16.3], ["conc/eleven-2", -14.8], ["conc/eleven-3", -16.0], ["conc/eleven-4", -15.3], ["conc/eleven-5", -17.6], ["conc/eleven-6", -17.2], ["conc/eleven-7", -8.5], ["conc/eleven-8", -19.0]],
    "save-ok": [["save-ok/eleven-1", -16.8], ["save-ok/eleven-2", -15.6], ["save-ok/eleven-3", -13.0], ["save-ok/eleven-4", -13.3], ["save-ok/eleven-7", -13.0]],
    "save-fail": [["save-fail/eleven-1", -19.9], ["save-fail/eleven-2", -19.5], ["save-fail/eleven-3", -20.1], ["save-fail/eleven-4", -18.7], ["save-fail/eleven-6", -13.6], ["save-fail/eleven-7", -15.0], ["save-fail/eleven-8", -13.3]],
    "insp": [["insp/eleven-1", -18.7], ["insp/eleven-2", -18.2], ["insp/eleven-3", -14.3], ["insp/eleven-4", -16.9], ["insp/eleven-5", -22.3], ["insp/eleven-6", -21.2], ["insp/eleven-7", -17.3], ["insp/eleven-8", -15.7]],
    "insp-spend": [["insp-spend/eleven-1", -15.0], ["insp-spend/eleven-3", -15.6], ["insp-spend/eleven-4", -14.2]],
    "exh": [["exh/eleven-1", -18.7], ["exh/eleven-2", -18.2], ["exh/eleven-3", -21.7], ["exh/eleven-4", -21.1], ["exh/eleven-5", -22.2], ["exh/eleven-6", -19.0], ["exh/eleven-7", -18.8], ["exh/eleven-8", -17.1]],
    "exh-warn": [["exh-warn/eleven-1", -16.4], ["exh-warn/eleven-2", -18.6], ["exh-warn/eleven-3", -21.5], ["exh-warn/eleven-4", -17.8], ["exh-warn/eleven-5", -11.0], ["exh-warn/eleven-6", -16.0], ["exh-warn/eleven-7", -16.3], ["exh-warn/eleven-8", -15.0]],
    "exh-off": [["exh-off/eleven-2", -19.8], ["exh-off/eleven-3", -14.1], ["exh-off/eleven-5", -21.5], ["exh-off/eleven-6", -19.5], ["exh-off/eleven-7", -17.6]],
    "break-end": [["break-end/fresh-1", -21.0]],
    "ui-delete": [["ui-delete/fresh-2", -25.6]],
    "rest-short": [["rest-short/eleven-1", -30], ["rest-short/eleven-2", -30], ["rest-short/eleven-3", -29.5], ["rest-short/eleven-4", -30], ["rest-short/eleven-5", -22.1], ["rest-short/eleven-6", -23.1], ["rest-short/eleven-7", -22.0], ["rest-short/eleven-8", -19.7], ["rest-short/jingle-1", -25.8], ["rest-short/jingle-2", -23.4], ["rest-short/jingle-3", -26.1], ["rest-short/motif-1", -25.3], ["rest-short/motif-2", -23.8], ["rest-short/moss-1", 0], ["rest-short/moss-2", -4.9], ["rest-short/moss-3", -20.6]],
    "level": [["level/eleven-1", -17.2], ["level/eleven-2", -18.8], ["level/eleven-3", -16.8], ["level/eleven-4", -17.4], ["level/eleven-5", -18.4], ["level/eleven-6", -17.8], ["level/eleven-7", -18.7], ["level/eleven-8", -19.6], ["level/jingle-1", -16.9], ["level/jingle-2", -17.8], ["level/jingle-3", -16.0], ["level/motif-1", -17.1], ["level/motif-2", -13.2], ["level/sa3-1", -19.1], ["level/sa3-2", -19.1], ["level/moss-1", -20.0], ["level/moss-2", -16.5], ["level/moss-3", -19.7]],
    "dmg-chop": [["dmg-chop/moss-1", -7.5], ["dmg-chop/moss-2", -4], ["dmg-chop/moss-3", -9.4]],
    "dmg-whip": [["dmg-whip/redo-1", -10.1], ["dmg-whip/redo-2", -6.1], ["dmg-whip/redo-3", -8.0], ["dmg-whip/redo-4", -4], ["dmg-whip/moss-1", -5.7], ["dmg-whip/moss-2", -6.1], ["dmg-whip/moss-3", -4]],
    "dmg-stab": [["dmg-stab/sa3-1", -11.3], ["dmg-stab/sa3-2", -11.0], ["dmg-stab/moss-1", -16.1], ["dmg-stab/moss-2", -11.0], ["dmg-stab/moss-3", -16.4]],
    "dmg-sting": [["dmg-sting/redo-1", -13.7], ["dmg-sting/redo-2", -13.8], ["dmg-sting/redo-3", -14.4], ["dmg-sting/redo-4", -12.1], ["dmg-sting/sa3-1", -16.4], ["dmg-sting/sa3-2", -17.4], ["dmg-sting/moss-1", -18.7], ["dmg-sting/moss-2", -18.9], ["dmg-sting/moss-3", -15.7]],
    "dmg-lance": [["dmg-lance/sa3-1", -12.7], ["dmg-lance/moss-1", -16.2], ["dmg-lance/moss-2", -16.0], ["dmg-lance/sa3-2", -12.7], ["dmg-lance/moss-3", -16.6]],
    "dmg-pick": [["dmg-pick/moss-1", -15.8], ["dmg-pick/sa3-1", -6.1], ["dmg-pick/sa3-2", -5.7], ["dmg-pick/moss-2", -14.0], ["dmg-pick/moss-3", -15.1]],
    "dmg-flail": [["dmg-flail/moss-1", -13.4], ["dmg-flail/moss-2", -10.2], ["dmg-flail/moss-3", -10.8], ["dmg-flail/sa3-1", -8.0], ["dmg-flail/sa3-2", -11.1]],
    "dmg-bash": [["dmg-bash/moss-1", -7.2], ["dmg-bash/sa3-1", -5.8], ["dmg-bash/sa3-2", -4.5], ["dmg-bash/moss-2", -4.8], ["dmg-bash/moss-3", -7.2]],
    "dmg-maul": [["dmg-maul/redo-1", -4], ["dmg-maul/redo-2", -5.3], ["dmg-maul/redo-3", -5.3], ["dmg-maul/redo-4", -6.3], ["dmg-maul/moss-1", -11.2], ["dmg-maul/moss-2", -13.8], ["dmg-maul/moss-3", -11.2]],
    "dmg-punch": [["dmg-punch/redo-1", -4], ["dmg-punch/redo-2", -6.5], ["dmg-punch/redo-3", -6.5], ["dmg-punch/redo-4", -5.1], ["dmg-punch/sa3-1", -5.1], ["dmg-punch/sa3-2", -4.9], ["dmg-punch/moss-1", -5.4], ["dmg-punch/moss-2", -8.6], ["dmg-punch/moss-3", -5.5]],
    "dmg-kick": [["dmg-kick/sa3-1", -10.2], ["dmg-kick/sa3-2", -7.7], ["dmg-kick/moss-1", -12.5], ["dmg-kick/moss-2", -10.2], ["dmg-kick/moss-3", -10.5]],
    "dmg-headbutt": [["dmg-headbutt/redo-1", -4], ["dmg-headbutt/redo-2", -4], ["dmg-headbutt/redo-3", -4], ["dmg-headbutt/redo-4", -4.5], ["dmg-headbutt/moss-1", -4], ["dmg-headbutt/moss-2", -4], ["dmg-headbutt/moss-3", -8.2]],
    "dmg-flurry": [["dmg-flurry/sync-1", -11.3], ["dmg-flurry/sync-2", -10.5], ["dmg-flurry/sync-3", -10.2], ["dmg-flurry/moss-1", -6.1], ["dmg-flurry/moss-2", -7.7], ["dmg-flurry/moss-3", -4.4]],
    "dmg-shield": [["dmg-shield/moss-1", -10.7], ["dmg-shield/sa3-1", -8.0], ["dmg-shield/moss-2", -12.2], ["dmg-shield/sa3-2", -8.2], ["dmg-shield/moss-3", -10.0]],
    "dmg-improvised": [["dmg-improvised/sa3-1", -11.6], ["dmg-improvised/moss-1", -11.1], ["dmg-improvised/moss-2", -9.0], ["dmg-improvised/sa3-2", -11.2], ["dmg-improvised/moss-3", -7.0]],
    "dmg-bite": [["dmg-bite/moss-1", -4], ["dmg-bite/moss-2", -10.8], ["dmg-bite/moss-3", -10.1]],
    "dmg-tentacle": [["dmg-tentacle/moss-1", -12.1], ["dmg-tentacle/moss-2", -9.4], ["dmg-tentacle/moss-3", -12.1]],
    "dmg-squeeze": [["dmg-squeeze/sa3-1", -15.3], ["dmg-squeeze/sa3-2", -10.5], ["dmg-squeeze/moss-1", -12.4], ["dmg-squeeze/moss-2", -6.4], ["dmg-squeeze/moss-3", -7.7]],
    "dmg-slamground": [["dmg-slamground/redo-1", -6.8], ["dmg-slamground/redo-2", -8.3], ["dmg-slamground/redo-3", -4.5], ["dmg-slamground/redo-4", -6.6], ["dmg-slamground/moss-1", -11.5], ["dmg-slamground/moss-2", -11.5], ["dmg-slamground/moss-3", -12.0]],
    "dmg-sneak": [["dmg-sneak/moss-1", -11.9], ["dmg-sneak/moss-2", -4], ["dmg-sneak/moss-3", -4]],
    "dmg-arrow": [["dmg-arrow/redo-1", -15.9], ["dmg-arrow/redo-2", -13.7], ["dmg-arrow/redo-3", -17.7], ["dmg-arrow/redo-4", -15.1], ["dmg-arrow/moss-1", -12.2], ["dmg-arrow/moss-2", -16.3], ["dmg-arrow/moss-3", -12.7]],
    "dmg-arrow-long": [["dmg-arrow-long/redo-1", -13.2], ["dmg-arrow-long/redo-2", -13.4], ["dmg-arrow-long/redo-3", -13.5], ["dmg-arrow-long/redo-4", -18.8], ["dmg-arrow-long/moss-1", -19.1], ["dmg-arrow-long/moss-2", -19.4], ["dmg-arrow-long/moss-3", -19.9]],
    "dmg-bolt": [["dmg-bolt/redo-1", -6.3], ["dmg-bolt/redo-2", -9.6], ["dmg-bolt/redo-3", -7.0], ["dmg-bolt/redo-4", -12.7], ["dmg-bolt/moss-1", -12.3], ["dmg-bolt/sa3-1", -6.7], ["dmg-bolt/sa3-2", -4.3], ["dmg-bolt/moss-2", -12.8], ["dmg-bolt/moss-3", -4]],
    "dmg-bolt-hand": [["dmg-bolt-hand/redo-1", -15.1], ["dmg-bolt-hand/redo-2", -16.6], ["dmg-bolt-hand/redo-3", -8.6], ["dmg-bolt-hand/redo-4", -7.0], ["dmg-bolt-hand/sa3-1", -10.1], ["dmg-bolt-hand/moss-1", -9.7], ["dmg-bolt-hand/moss-2", -11.9], ["dmg-bolt-hand/sa3-2", -7.4], ["dmg-bolt-hand/moss-3", -12.7]],
    "dmg-bolt-heavy": [["dmg-bolt-heavy/redo-1", -4], ["dmg-bolt-heavy/redo-2", -5.4], ["dmg-bolt-heavy/redo-3", -4], ["dmg-bolt-heavy/redo-4", -12.6], ["dmg-bolt-heavy/moss-1", -11.6], ["dmg-bolt-heavy/moss-2", -11.7], ["dmg-bolt-heavy/sa3-1", -4], ["dmg-bolt-heavy/moss-3", -10.3]],
    "dmg-dart": [["dmg-dart/redo-1", -12.9], ["dmg-dart/redo-2", -10.9], ["dmg-dart/redo-3", -13.9], ["dmg-dart/redo-4", -11.7], ["dmg-dart/moss-1", -10.1], ["dmg-dart/moss-2", -11.6], ["dmg-dart/moss-3", -10.1]],
    "dmg-needle": [["dmg-needle/redo-1", -14.2], ["dmg-needle/redo-2", -12.5], ["dmg-needle/redo-3", -12.5], ["dmg-needle/redo-4", -17.1], ["dmg-needle/moss-1", -14.0], ["dmg-needle/sa3-1", -9.9], ["dmg-needle/sa3-2", -11.0], ["dmg-needle/moss-2", -9.6], ["dmg-needle/moss-3", -14.3]],
    "dmg-sling": [["dmg-sling/moss-1", -8.0], ["dmg-sling/sa3-1", -4], ["dmg-sling/sa3-2", -4], ["dmg-sling/moss-2", -5.4], ["dmg-sling/moss-3", -7.7]],
    "dmg-javelin": [["dmg-javelin/redo-1", -12.1], ["dmg-javelin/redo-2", -9.6], ["dmg-javelin/redo-3", -10.8], ["dmg-javelin/redo-4", -10.9], ["dmg-javelin/moss-1", -8.3], ["dmg-javelin/moss-2", -8.4], ["dmg-javelin/moss-3", -8.9]],
    "dmg-trident": [["dmg-trident/sa3-1", -10.8], ["dmg-trident/sa3-2", -11.2], ["dmg-trident/moss-1", -10.8], ["dmg-trident/moss-2", -16.3], ["dmg-trident/moss-3", -4.9]],
    "dmg-dagger": [["dmg-dagger/redo-1", -19.3], ["dmg-dagger/redo-2", -14.2], ["dmg-dagger/redo-3", -12.9], ["dmg-dagger/redo-4", -13.8], ["dmg-dagger/moss-1", -4.6], ["dmg-dagger/moss-2", -12.3], ["dmg-dagger/moss-3", -11.1]],
    "dmg-axe-thrown": [["dmg-axe-thrown/moss-1", -4], ["dmg-axe-thrown/sa3-1", -7.3], ["dmg-axe-thrown/sa3-2", -6.9], ["dmg-axe-thrown/moss-2", -4], ["dmg-axe-thrown/moss-3", -4]],
    "dmg-hammer-thrown": [["dmg-hammer-thrown/redo-1", -5.8], ["dmg-hammer-thrown/redo-2", -4.8], ["dmg-hammer-thrown/redo-3", -5.2], ["dmg-hammer-thrown/redo-4", -9.7], ["dmg-hammer-thrown/moss-1", -9.4], ["dmg-hammer-thrown/moss-2", -4.2], ["dmg-hammer-thrown/moss-3", -8.9]],
    "dmg-flask-fire": [["dmg-flask-fire/sa3-1", -14.7], ["dmg-flask-fire/sa3-2", -20.0], ["dmg-flask-fire/moss-1", -22.3], ["dmg-flask-fire/moss-2", -19.6], ["dmg-flask-fire/moss-3", -18.6]],
    "dmg-flask-oil": [["dmg-flask-oil/moss-1", -14.2], ["dmg-flask-oil/moss-2", -15.7], ["dmg-flask-oil/sa3-1", -11.5], ["dmg-flask-oil/moss-3", -12.9], ["dmg-flask-oil/sa3-2", -9.5]],
    "dmg-flask-holy": [["dmg-flask-holy/moss-1", -16.5], ["dmg-flask-holy/sa3-1", -12.6], ["dmg-flask-holy/sa3-2", -10.2], ["dmg-flask-holy/moss-2", -15.8], ["dmg-flask-holy/moss-3", -13.5]],
    "dmg-torch": [["dmg-torch/sa3-1", -13.2], ["dmg-torch/sa3-2", -13.2], ["dmg-torch/moss-1", -11.9], ["dmg-torch/moss-2", -11.2], ["dmg-torch/moss-3", -17.5]],
    "dmg-fire": [["dmg-fire/sa3-1", -13.9], ["dmg-fire/sa3-2", -14.5], ["dmg-fire/moss-1", -18.1], ["dmg-fire/moss-2", -15.0], ["dmg-fire/moss-3", -17.2]],
    "dmg-cold": [["dmg-cold/sa3-1", -14.6], ["dmg-cold/sa3-2", -16.3], ["dmg-cold/moss-1", -8.6], ["dmg-cold/moss-2", -7.4], ["dmg-cold/moss-3", -9.4]],
    "dmg-lightning": [["dmg-lightning/moss-1", -4], ["dmg-lightning/sa3-1", -8.1], ["dmg-lightning/sa3-2", -8.5], ["dmg-lightning/moss-2", -4], ["dmg-lightning/moss-3", -4]],
    "dmg-thunder": [["dmg-thunder/sa3-1", -11.7], ["dmg-thunder/moss-1", -15.8], ["dmg-thunder/sa3-2", -10.9], ["dmg-thunder/moss-2", -13.5], ["dmg-thunder/moss-3", -15.6]],
    "dmg-acid": [["dmg-acid/moss-1", -14.4], ["dmg-acid/moss-2", -14.4], ["dmg-acid/moss-3", -8.4]],
    "dmg-poison": [["dmg-poison/moss-1", -17.8], ["dmg-poison/moss-2", -15.7], ["dmg-poison/moss-3", -14.4]],
    "dmg-necrotic": [["dmg-necrotic/sa3-1", -16.0], ["dmg-necrotic/sa3-2", -18.9], ["dmg-necrotic/moss-1", -18.1], ["dmg-necrotic/moss-2", -20.5], ["dmg-necrotic/moss-3", -19.3]],
    "dmg-radiant": [["dmg-radiant/redo-1", -16.8], ["dmg-radiant/redo-2", -17.7], ["dmg-radiant/redo-3", -18.8], ["dmg-radiant/redo-4", -15.6], ["dmg-radiant/moss-1", -21.7], ["dmg-radiant/moss-2", -17.5], ["dmg-radiant/moss-3", -17.1]],
    "dmg-force": [["dmg-force/moss-1", -15.9], ["dmg-force/moss-2", -14.7], ["dmg-force/sa3-1", -10.6], ["dmg-force/sa3-2", -11.3], ["dmg-force/moss-3", -13.9]],
    "dmg-psychic": [["dmg-psychic/moss-1", -22.6], ["dmg-psychic/sa3-1", -14.8], ["dmg-psychic/sa3-2", -15.9], ["dmg-psychic/moss-2", -25.0], ["dmg-psychic/moss-3", -21.5]],
    "dmg-sp-fire-bolt": [["dmg-sp-fire-bolt/sa3-1", -19.0], ["dmg-sp-fire-bolt/sa3-2", -18.2], ["dmg-sp-fire-bolt/moss-1", -14.2], ["dmg-sp-fire-bolt/moss-2", -16.9], ["dmg-sp-fire-bolt/moss-3", -14.5]],
    "dmg-sp-produce-flame": [["dmg-sp-produce-flame/sa3-1", -7.9], ["dmg-sp-produce-flame/moss-1", -7.3], ["dmg-sp-produce-flame/sa3-2", -6.2], ["dmg-sp-produce-flame/moss-2", -7.6], ["dmg-sp-produce-flame/moss-3", -4]],
    "dmg-sp-acid-splash": [["dmg-sp-acid-splash/sa3-1", -11.3], ["dmg-sp-acid-splash/moss-1", -8.4], ["dmg-sp-acid-splash/sa3-2", -9.8], ["dmg-sp-acid-splash/moss-2", -13.4], ["dmg-sp-acid-splash/moss-3", -5.9]],
    "dmg-sp-acid-arrow": [["dmg-sp-acid-arrow/sa3-1", -18.7], ["dmg-sp-acid-arrow/moss-1", -15.8], ["dmg-sp-acid-arrow/sa3-2", -16.5], ["dmg-sp-acid-arrow/moss-2", -18.0], ["dmg-sp-acid-arrow/moss-3", -17.3]],
    "dmg-sp-poison-spray": [["dmg-sp-poison-spray/moss-1", -23.6], ["dmg-sp-poison-spray/moss-2", -23.7], ["dmg-sp-poison-spray/moss-3", -20.2]],
    "dmg-sp-guiding-bolt": [["dmg-sp-guiding-bolt/redo-1", -18.4], ["dmg-sp-guiding-bolt/redo-2", -17.4], ["dmg-sp-guiding-bolt/redo-3", -23.4], ["dmg-sp-guiding-bolt/redo-4", -20.5], ["dmg-sp-guiding-bolt/moss-1", -24.2], ["dmg-sp-guiding-bolt/moss-2", -20.2], ["dmg-sp-guiding-bolt/moss-3", -22.3]],
    "dmg-sp-eldritch-blast": [["dmg-sp-eldritch-blast/sa3-1", -16.3], ["dmg-sp-eldritch-blast/sa3-2", -16.5], ["dmg-sp-eldritch-blast/moss-1", -18.1], ["dmg-sp-eldritch-blast/moss-2", -13.9], ["dmg-sp-eldritch-blast/moss-3", -20.5]],
    "dmg-sp-ray-of-frost": [["dmg-sp-ray-of-frost/sa3-1", -20.5], ["dmg-sp-ray-of-frost/sa3-2", -19.2], ["dmg-sp-ray-of-frost/moss-1", -19.8], ["dmg-sp-ray-of-frost/moss-2", -16.5], ["dmg-sp-ray-of-frost/moss-3", -15.9]],
    "dmg-sp-scorching-ray": [["dmg-sp-scorching-ray/moss-1", -15.3], ["dmg-sp-scorching-ray/sa3-1", -15.6], ["dmg-sp-scorching-ray/sa3-2", -14.7], ["dmg-sp-scorching-ray/moss-2", -21.2], ["dmg-sp-scorching-ray/moss-3", -14.6]],
    "dmg-sp-disintegrate": [["dmg-sp-disintegrate/sa3-1", -13.5], ["dmg-sp-disintegrate/sa3-2", -16.1], ["dmg-sp-disintegrate/moss-1", -11.3], ["dmg-sp-disintegrate/moss-2", -6.0], ["dmg-sp-disintegrate/moss-3", -8.1]],
    "dmg-sp-sacred-flame": [["dmg-sp-sacred-flame/redo-1", -22.1], ["dmg-sp-sacred-flame/redo-2", -20.4], ["dmg-sp-sacred-flame/redo-3", -23.9], ["dmg-sp-sacred-flame/redo-4", -21.5], ["dmg-sp-sacred-flame/moss-1", -21.8], ["dmg-sp-sacred-flame/moss-2", -22.3], ["dmg-sp-sacred-flame/moss-3", -14.6]],
    "dmg-sp-sunbeam": [["dmg-sp-sunbeam/redo-1", -24.3], ["dmg-sp-sunbeam/redo-2", -20.1], ["dmg-sp-sunbeam/redo-3", -20.4], ["dmg-sp-sunbeam/redo-4", -17.7], ["dmg-sp-sunbeam/moss-1", -23.9], ["dmg-sp-sunbeam/moss-2", -24.7], ["dmg-sp-sunbeam/moss-3", -23.3]],
    "dmg-sp-moonbeam": [["dmg-sp-moonbeam/redo-1", -19.7], ["dmg-sp-moonbeam/redo-2", -20.1], ["dmg-sp-moonbeam/redo-3", -19.2], ["dmg-sp-moonbeam/redo-4", -21.6], ["dmg-sp-moonbeam/moss-1", -12.3], ["dmg-sp-moonbeam/moss-2", -22.9], ["dmg-sp-moonbeam/moss-3", -12.6]],
    "dmg-sp-flame-strike": [["dmg-sp-flame-strike/sa3-1", -21.8], ["dmg-sp-flame-strike/sa3-2", -20.7], ["dmg-sp-flame-strike/moss-1", -21.1], ["dmg-sp-flame-strike/moss-2", -22.0], ["dmg-sp-flame-strike/moss-3", -22.1]],
    "dmg-sp-lightning-bolt": [["dmg-sp-lightning-bolt/sa3-1", -17.2], ["dmg-sp-lightning-bolt/sa3-2", -12.7], ["dmg-sp-lightning-bolt/moss-1", -20.5], ["dmg-sp-lightning-bolt/moss-2", -17.4], ["dmg-sp-lightning-bolt/moss-3", -18.6]],
    "dmg-sp-call-lightning": [["dmg-sp-call-lightning/sa3-1", -13.3], ["dmg-sp-call-lightning/moss-1", -16.6], ["dmg-sp-call-lightning/moss-2", -16.6], ["dmg-sp-call-lightning/moss-3", -20.6]],
    "dmg-sp-chain-lightning": [["dmg-sp-chain-lightning/sa3-1", -10.6], ["dmg-sp-chain-lightning/sa3-2", -7.8], ["dmg-sp-chain-lightning/moss-1", -4.6], ["dmg-sp-chain-lightning/moss-2", -12.5], ["dmg-sp-chain-lightning/moss-3", -8.6]],
    "dmg-sp-shocking-grasp": [["dmg-sp-shocking-grasp/sa3-1", -17.0], ["dmg-sp-shocking-grasp/moss-1", -10.9], ["dmg-sp-shocking-grasp/moss-2", -7.0], ["dmg-sp-shocking-grasp/moss-3", -9.2]],
    "dmg-sp-chill-touch": [["dmg-sp-chill-touch/redo-1", -19.2], ["dmg-sp-chill-touch/redo-2", -18.5], ["dmg-sp-chill-touch/redo-3", -20.6], ["dmg-sp-chill-touch/redo-4", -17.2], ["dmg-sp-chill-touch/moss-1", -16.9], ["dmg-sp-chill-touch/moss-2", -21.1], ["dmg-sp-chill-touch/moss-3", -19.3]],
    "dmg-sp-vampiric-touch": [["dmg-sp-vampiric-touch/moss-1", -19.9], ["dmg-sp-vampiric-touch/moss-2", -20.0], ["dmg-sp-vampiric-touch/sa3-1", -18.8], ["dmg-sp-vampiric-touch/sa3-2", -18.8], ["dmg-sp-vampiric-touch/moss-3", -19.8]],
    "dmg-sp-inflict-wounds": [["dmg-sp-inflict-wounds/sa3-1", -17.6], ["dmg-sp-inflict-wounds/sa3-2", -16.2], ["dmg-sp-inflict-wounds/moss-1", -6.7], ["dmg-sp-inflict-wounds/moss-2", -11.0], ["dmg-sp-inflict-wounds/moss-3", -5.6]],
    "dmg-sp-harm": [["dmg-sp-harm/moss-1", -20.0], ["dmg-sp-harm/sa3-1", -17.4], ["dmg-sp-harm/sa3-2", -18.3], ["dmg-sp-harm/moss-2", -22.1], ["dmg-sp-harm/moss-3", -20.9]],
    "dmg-sp-vicious-mockery": [["dmg-sp-vicious-mockery/moss-1", -20.8], ["dmg-sp-vicious-mockery/moss-2", -21.6], ["dmg-sp-vicious-mockery/moss-3", -19.9]],
    "dmg-sp-magic-missile": [["dmg-sp-magic-missile/sa3-1", -8.1], ["dmg-sp-magic-missile/sa3-2", -13.0], ["dmg-sp-magic-missile/moss-1", -15.2], ["dmg-sp-magic-missile/moss-2", -22.7], ["dmg-sp-magic-missile/moss-3", -18.0]],
    "dmg-sp-burning-hands": [["dmg-sp-burning-hands/moss-1", -19.4], ["dmg-sp-burning-hands/moss-2", -20.9], ["dmg-sp-burning-hands/sa3-1", -19.4], ["dmg-sp-burning-hands/sa3-2", -19.4], ["dmg-sp-burning-hands/moss-3", -20.5]],
    "dmg-sp-thunderwave": [["dmg-sp-thunderwave/sa3-1", -11.9], ["dmg-sp-thunderwave/moss-1", -15.3], ["dmg-sp-thunderwave/sa3-2", -12.4], ["dmg-sp-thunderwave/moss-2", -10.9], ["dmg-sp-thunderwave/moss-3", -11.6]],
    "dmg-sp-hellish-rebuke": [["dmg-sp-hellish-rebuke/sa3-1", -19.3], ["dmg-sp-hellish-rebuke/sa3-2", -19.9], ["dmg-sp-hellish-rebuke/moss-1", -21.5], ["dmg-sp-hellish-rebuke/moss-2", -21.9], ["dmg-sp-hellish-rebuke/moss-3", -23.4]],
    "dmg-sp-spiritual-weapon": [["dmg-sp-spiritual-weapon/moss-1", -14.1], ["dmg-sp-spiritual-weapon/sa3-1", -18.6], ["dmg-sp-spiritual-weapon/moss-2", -12.6], ["dmg-sp-spiritual-weapon/moss-3", -13.3], ["dmg-sp-spiritual-weapon/sa3-2", -18.7]],
    "dmg-sp-spirit-guardians": [["dmg-sp-spirit-guardians/redo-1", -22.1], ["dmg-sp-spirit-guardians/redo-2", -20.2], ["dmg-sp-spirit-guardians/redo-3", -20.5], ["dmg-sp-spirit-guardians/redo-4", -19.8], ["dmg-sp-spirit-guardians/sa3-1", -21.2], ["dmg-sp-spirit-guardians/moss-1", -23.5], ["dmg-sp-spirit-guardians/moss-2", -19.1], ["dmg-sp-spirit-guardians/moss-3", -17.5]],
    "dmg-sp-fireball": [["dmg-sp-fireball/sa3-1", -12.4], ["dmg-sp-fireball/sa3-2", -11.6], ["dmg-sp-fireball/moss-1", -15.6], ["dmg-sp-fireball/moss-2", -13.8], ["dmg-sp-fireball/moss-3", -12.9]],
    "dmg-sp-heat-metal": [["dmg-sp-heat-metal/sa3-2", -14.1], ["dmg-sp-heat-metal/sa3-3", -12.6], ["dmg-sp-heat-metal/moss-1", -20.4], ["dmg-sp-heat-metal/sa3-1", -23.5], ["dmg-sp-heat-metal/moss-2", -18.0], ["dmg-sp-heat-metal/moss-3", -17.5]],
    "dmg-sp-ice-storm": [["dmg-sp-ice-storm/sa3-1", -12.1], ["dmg-sp-ice-storm/sa3-2", -9.3], ["dmg-sp-ice-storm/moss-1", -13.9], ["dmg-sp-ice-storm/moss-2", -12.0], ["dmg-sp-ice-storm/moss-3", -14.9]],
    "dmg-sp-cone-of-cold": [["dmg-sp-cone-of-cold/moss-1", -20.2], ["dmg-sp-cone-of-cold/moss-2", -19.7], ["dmg-sp-cone-of-cold/moss-3", -19.1], ["dmg-sp-cone-of-cold/sa3-1", -11.5], ["dmg-sp-cone-of-cold/sa3-2", -10.9]],
    "dmg-sp-fire-storm": [["dmg-sp-fire-storm/sa3-1", -19.7], ["dmg-sp-fire-storm/sa3-2", -17.6], ["dmg-sp-fire-storm/moss-1", -22.7], ["dmg-sp-fire-storm/moss-2", -22.9], ["dmg-sp-fire-storm/moss-3", -22.2]],
    "dmg-sp-wall-of-fire": [["dmg-sp-wall-of-fire/sa3-1", -20.5], ["dmg-sp-wall-of-fire/moss-1", -22.6], ["dmg-sp-wall-of-fire/sa3-2", -17.7], ["dmg-sp-wall-of-fire/moss-2", -22.2], ["dmg-sp-wall-of-fire/moss-3", -19.3]],
    "dmg-sp-cloudkill": [["dmg-sp-cloudkill/moss-1", -17.2], ["dmg-sp-cloudkill/moss-2", -15.7], ["dmg-sp-cloudkill/sa3-1", -19.0], ["dmg-sp-cloudkill/sa3-2", -18.2], ["dmg-sp-cloudkill/moss-3", -20.4]],
    "dmg-sp-stinking-cloud": [["dmg-sp-stinking-cloud/sa3-1", -16.1], ["dmg-sp-stinking-cloud/sa3-2", -18.0], ["dmg-sp-stinking-cloud/moss-1", -19.3], ["dmg-sp-stinking-cloud/moss-2", -16.6], ["dmg-sp-stinking-cloud/moss-3", -15.2]],
    "dmg-sp-finger-of-death": [["dmg-sp-finger-of-death/sa3-1", -11.1], ["dmg-sp-finger-of-death/sa3-2", -8.4], ["dmg-sp-finger-of-death/moss-1", -13.6], ["dmg-sp-finger-of-death/moss-2", -12.8], ["dmg-sp-finger-of-death/moss-3", -12.2]],
    "dmg-sp-circle-of-death": [["dmg-sp-circle-of-death/redo-1", -20.2], ["dmg-sp-circle-of-death/redo-2", -22.3], ["dmg-sp-circle-of-death/redo-3", -19.6], ["dmg-sp-circle-of-death/redo-4", -19.8], ["dmg-sp-circle-of-death/moss-1", -20.8], ["dmg-sp-circle-of-death/moss-2", -21.1], ["dmg-sp-circle-of-death/moss-3", -18.6]],
    "dmg-sp-blight": [["dmg-sp-blight/moss-1", -7.0], ["dmg-sp-blight/sa3-1", -14.5], ["dmg-sp-blight/moss-2", -4], ["dmg-sp-blight/sa3-2", -14.0], ["dmg-sp-blight/moss-3", -5.4]],
    "dmg-sp-meteor-swarm": [["dmg-sp-meteor-swarm/sync-1", -7.4], ["dmg-sp-meteor-swarm/sync-2", -9.0], ["dmg-sp-meteor-swarm/sync-3", -8.7], ["dmg-sp-meteor-swarm/sa3-1", -7.6], ["dmg-sp-meteor-swarm/sa3-2", -9.3], ["dmg-sp-meteor-swarm/moss-1", -15.8], ["dmg-sp-meteor-swarm/moss-2", -14.9], ["dmg-sp-meteor-swarm/moss-3", -16.9]],
    "dmg-sp-prismatic-spray": [["dmg-sp-prismatic-spray/redo-1", -18.3], ["dmg-sp-prismatic-spray/redo-2", -20.1], ["dmg-sp-prismatic-spray/redo-3", -17.5], ["dmg-sp-prismatic-spray/redo-4", -21.3], ["dmg-sp-prismatic-spray/moss-1", -19.0], ["dmg-sp-prismatic-spray/moss-2", -18.8], ["dmg-sp-prismatic-spray/moss-3", -15.8]],
    "dmg-sp-power-word-kill": [["dmg-sp-power-word-kill/moss-1", -12.6], ["dmg-sp-power-word-kill/moss-2", -14.7], ["dmg-sp-power-word-kill/moss-3", -12.2]],
    "dmg-sp-storm-of-vengeance": [["dmg-sp-storm-of-vengeance/sa3-1", -9.3], ["dmg-sp-storm-of-vengeance/moss-1", -14.9], ["dmg-sp-storm-of-vengeance/moss-2", -16.4], ["dmg-sp-storm-of-vengeance/moss-3", -13.0]],
    "dmg-sp-shatter": [["dmg-sp-shatter/moss-1", -19.5], ["dmg-sp-shatter/sa3-1", -13.7], ["dmg-sp-shatter/sa3-2", -12.0], ["dmg-sp-shatter/moss-2", -20.6], ["dmg-sp-shatter/moss-3", -18.7]],
    "dmg-sp-earthquake": [["dmg-sp-earthquake/sa3-1", -8.1], ["dmg-sp-earthquake/sa3-2", -8.1], ["dmg-sp-earthquake/moss-1", -11.9], ["dmg-sp-earthquake/moss-2", -8.3], ["dmg-sp-earthquake/moss-3", -10.9]],
    "dmg-sp-phantasmal-killer": [["dmg-sp-phantasmal-killer/moss-1", -14.8], ["dmg-sp-phantasmal-killer/sa3-1", -12.1], ["dmg-sp-phantasmal-killer/sa3-2", -12.9], ["dmg-sp-phantasmal-killer/moss-2", -13.7], ["dmg-sp-phantasmal-killer/moss-3", -13.2]],
    "dmg-sp-weird": [["dmg-sp-weird/sa3-1", -16.0], ["dmg-sp-weird/sa3-2", -15.0], ["dmg-sp-weird/moss-1", -14.3], ["dmg-sp-weird/moss-2", -13.0], ["dmg-sp-weird/moss-3", -14.4]],
    "dmg-sp-flame-blade": [["dmg-sp-flame-blade/moss-1", -19.4], ["dmg-sp-flame-blade/sa3-1", -18.0], ["dmg-sp-flame-blade/sa3-2", -16.4], ["dmg-sp-flame-blade/moss-2", -24.2], ["dmg-sp-flame-blade/moss-3", -22.6]],
    "dmg-sp-branding-smite": [["dmg-sp-branding-smite/redo-1", -11.5], ["dmg-sp-branding-smite/redo-2", -11.5], ["dmg-sp-branding-smite/redo-3", -11.8], ["dmg-sp-branding-smite/redo-4", -13.0], ["dmg-sp-branding-smite/sa3-1", -5.1], ["dmg-sp-branding-smite/sa3-2", -7.3], ["dmg-sp-branding-smite/moss-1", -10.2], ["dmg-sp-branding-smite/moss-2", -10.6], ["dmg-sp-branding-smite/moss-3", -12.3]],
    "dmg-sp-divine-smite": [["dmg-sp-divine-smite/fresh-4", -7.1]],
    "dmg-breath-fire": [["dmg-breath-fire/moss-1", -20.9], ["dmg-breath-fire/moss-2", -17.3], ["dmg-breath-fire/sa3-1", -20.7], ["dmg-breath-fire/sa3-2", -20.1], ["dmg-breath-fire/moss-3", -21.3]],
    "dmg-breath-cold": [["dmg-breath-cold/sa3-1", -19.8], ["dmg-breath-cold/sa3-2", -19.8], ["dmg-breath-cold/moss-1", -19.5], ["dmg-breath-cold/moss-2", -20.4], ["dmg-breath-cold/moss-3", -20.3]],
    "dmg-breath-lightning": [["dmg-breath-lightning/sa3-1", -18.1], ["dmg-breath-lightning/sa3-2", -17.7], ["dmg-breath-lightning/moss-1", -21.2], ["dmg-breath-lightning/moss-2", -21.9], ["dmg-breath-lightning/moss-3", -18.1]],
    "dmg-breath-thunder": [["dmg-breath-thunder/moss-1", -24.7], ["dmg-breath-thunder/moss-2", -21.9], ["dmg-breath-thunder/moss-3", -23.0], ["dmg-breath-thunder/sa3-1", -20.7], ["dmg-breath-thunder/sa3-2", -18.9]],
    "dmg-breath-acid": [["dmg-breath-acid/sa3-1", -18.1], ["dmg-breath-acid/sa3-2", -15.1], ["dmg-breath-acid/moss-1", -19.6], ["dmg-breath-acid/moss-2", -22.3], ["dmg-breath-acid/moss-3", -21.4]],
    "dmg-breath-poison": [["dmg-breath-poison/sa3-1", -19.6], ["dmg-breath-poison/sa3-2", -19.4], ["dmg-breath-poison/moss-1", -21.2], ["dmg-breath-poison/moss-2", -22.7], ["dmg-breath-poison/moss-3", -22.9]],
    "dmg-breath-necrotic": [["dmg-breath-necrotic/moss-1", -17.4], ["dmg-breath-necrotic/sa3-1", -17.2], ["dmg-breath-necrotic/sa3-2", -20.6], ["dmg-breath-necrotic/moss-2", -20.2], ["dmg-breath-necrotic/moss-3", -21.0]],
    "dmg-breath-radiant": [["dmg-breath-radiant/sa3-1", -22.0], ["dmg-breath-radiant/sa3-2", -21.7], ["dmg-breath-radiant/moss-1", -23.9], ["dmg-breath-radiant/moss-2", -24.0], ["dmg-breath-radiant/moss-3", -22.5]],
    "dmg-breath-force": [["dmg-breath-force/sa3-1", -20.7], ["dmg-breath-force/sa3-2", -19.7], ["dmg-breath-force/moss-1", -17.5], ["dmg-breath-force/moss-2", -20.0], ["dmg-breath-force/moss-3", -22.0]],
    "dmg-breath-psychic": [["dmg-breath-psychic/sa3-1", -20.2], ["dmg-breath-psychic/sa3-2", -18.8], ["dmg-breath-psychic/moss-1", -19.9], ["dmg-breath-psychic/moss-2", -22.0], ["dmg-breath-psychic/moss-3", -17.5]],
    "crit-hit": [["crit-hit/eleven-1", -9.9], ["crit-hit/eleven-2", -8.4], ["crit-hit/eleven-3", -8.0], ["crit-hit/eleven-4", -10.2], ["crit-hit/eleven-5", -11.0], ["crit-hit/eleven-6", -10.8], ["crit-hit/eleven-7", -9.3], ["crit-hit/eleven-8", -10.7], ["crit-hit/mix-1", -8.6], ["crit-hit/mix-2", -7.5], ["crit-hit/jingle-1", -6.1], ["crit-hit/jingle-2", -7.7], ["crit-hit/jingle-3", -7.7], ["crit-hit/motif-1", -8.3], ["crit-hit/motif-2", -7.9], ["crit-hit/moss-1", -11.4], ["crit-hit/sa3-1", -7.8], ["crit-hit/sa3-2", -8.0], ["crit-hit/moss-2", -10.2], ["crit-hit/moss-3", -11.5]],
    "chest-open": [["chest-open/fresh-3", -21.5]],
    "chest-open-rare": [["chest-open-rare/fresh-2", -14.1]],
    "chest-open-legendary": [["chest-open-legendary/fresh-2", -9.4]],
    "card-wait": [["card-wait/eleven-1", -21.3], ["card-wait/eleven-2", -18.2], ["card-wait/moss-1", -11.5], ["card-wait/moss-2", -15.2], ["card-wait/sa3-1", -14.5], ["card-wait/sa3-2", -18.4], ["card-wait/moss-3", -7.4]],
    "card-flip-common": [["card-flip-common/eleven-1", -14.7], ["card-flip-common/eleven-2", -14.2], ["card-flip-common/eleven-4", -11.1], ["card-flip-common/sa3-1", -13.9], ["card-flip-common/sa3-2", -10.5], ["card-flip-common/moss-1", -19.0], ["card-flip-common/moss-2", -9.3], ["card-flip-common/moss-3", -4.7]],
    "card-flip-uncommon": [["card-flip-uncommon/eleven-1", -8.7], ["card-flip-uncommon/eleven-2", -8.6], ["card-flip-uncommon/eleven-3", -9.8], ["card-flip-uncommon/eleven-4", -12.3], ["card-flip-uncommon/sa3-1", -9.4], ["card-flip-uncommon/sa3-2", -12.7], ["card-flip-uncommon/moss-1", -7.1], ["card-flip-uncommon/moss-2", -5.6], ["card-flip-uncommon/moss-3", -6.5]],
    "card-flip-rare": [["card-flip-rare/eleven-1", -7.3], ["card-flip-rare/eleven-2", -9.0], ["card-flip-rare/eleven-3", -7.1], ["card-flip-rare/eleven-4", -11.0], ["card-flip-rare/jingle-1", -15.6], ["card-flip-rare/jingle-2", -16.2], ["card-flip-rare/jingle-3", -16.9], ["card-flip-rare/motif-1", -18.4], ["card-flip-rare/motif-2", -16.1], ["card-flip-rare/moss-1", -7.8], ["card-flip-rare/sa3-1", -13.0], ["card-flip-rare/moss-2", -8.1], ["card-flip-rare/moss-3", -1.3], ["card-flip-rare/sa3-2", -17.1]],
    "card-flip-veryrare": [["card-flip-veryrare/eleven-1", -12.0], ["card-flip-veryrare/eleven-2", -12.0], ["card-flip-veryrare/eleven-3", -11.2], ["card-flip-veryrare/eleven-4", -12.1], ["card-flip-veryrare/jingle-1", -15.0], ["card-flip-veryrare/jingle-2", -16.0], ["card-flip-veryrare/jingle-3", -16.4], ["card-flip-veryrare/motif-1", -14.8], ["card-flip-veryrare/motif-2", -16.0], ["card-flip-veryrare/sa3-1", -14.6], ["card-flip-veryrare/sa3-2", -19.2], ["card-flip-veryrare/moss-1", -4.0], ["card-flip-veryrare/moss-2", -9.5], ["card-flip-veryrare/moss-3", -8.4]],
    "card-flip-legendary": [["card-flip-legendary/jingle-2", -12.0]],
    "dmg-fall": [["dmg-fall/redo-1", -5.4], ["dmg-fall/redo-2", -8.9], ["dmg-fall/redo-3", -4], ["dmg-fall/redo-4", -7.5], ["dmg-fall/moss-1", -4], ["dmg-fall/moss-2", -4], ["dmg-fall/moss-3", -5.4]],
    "dmg-spikes": [["dmg-spikes/moss-1", -19.6], ["dmg-spikes/moss-2", -19.6], ["dmg-spikes/moss-3", -17.9], ["dmg-spikes/sa3-1", -9.9]],
    "dmg-trap-dart": [["dmg-trap-dart/redo-1", -19.7], ["dmg-trap-dart/redo-2", -15.5], ["dmg-trap-dart/redo-3", -17.3], ["dmg-trap-dart/redo-4", -14.0], ["dmg-trap-dart/moss-1", -10.9], ["dmg-trap-dart/moss-2", -13.7], ["dmg-trap-dart/moss-3", -13.7]],
    "dmg-boulder": [["dmg-boulder/moss-1", -12.0], ["dmg-boulder/moss-2", -11.3], ["dmg-boulder/moss-3", -16.0], ["dmg-boulder/sa3-1", -7.4], ["dmg-boulder/sa3-2", -10.0]],
    "dmg-env-lava": [["dmg-env-lava/sa3-1", -12.7], ["dmg-env-lava/moss-1", -16.4], ["dmg-env-lava/moss-2", -17.6], ["dmg-env-lava/moss-3", -17.6]],
    "dmg-env-drown": [["dmg-env-drown/sa3-1", -17.8], ["dmg-env-drown/sa3-2", -17.8], ["dmg-env-drown/moss-1", -12.2], ["dmg-env-drown/moss-2", -11.9], ["dmg-env-drown/moss-3", -16.9]],
    "dmg-env-cold": [["dmg-env-cold/sa3-1", -22.0], ["dmg-env-cold/sa3-2", -19.3], ["dmg-env-cold/moss-1", -24.1], ["dmg-env-cold/moss-2", -22.4], ["dmg-env-cold/moss-3", -18.7]],
    "dmg-env-heat": [["dmg-env-heat/moss-1", -4], ["dmg-env-heat/moss-2", -15.3], ["dmg-env-heat/moss-3", -4.1], ["dmg-env-heat/sa3-1", -16.8], ["dmg-env-heat/sa3-2", -13.8]],
    "dmg-env-bleed": [["dmg-env-bleed/sa3-1", -11.3], ["dmg-env-bleed/sa3-2", -9.5], ["dmg-env-bleed/moss-1", -12.5], ["dmg-env-bleed/moss-2", -4], ["dmg-env-bleed/moss-3", -8.0]],
    "level-flag": [["level-flag/eleven-1", -17.4], ["level-flag/eleven-2", -18.3], ["level-flag/eleven-3", -18.9], ["level-flag/eleven-4", -15.1], ["level-flag/eleven-5", -17.6], ["level-flag/eleven-6", -18.9], ["level-flag/eleven-7", -17.2], ["level-flag/eleven-8", -17.7], ["level-flag/synth-1", -9.9], ["level-flag/synth-2", -13.5], ["level-flag/synth-3", -9.2], ["level-flag/synth-4", -10.1], ["level-flag/fresh-1", -17.7], ["level-flag/fresh-2", -16.9], ["level-flag/fresh-3", -15.7]],
    "quest-seal": [["quest-seal/fresh-1", -16.3]],
    "jt-new": [["jt-new/eleven-1", -21.5], ["jt-new/eleven-2", -21.0], ["jt-new/eleven-3", -24.0], ["jt-new/eleven-4", -23.1], ["jt-new/eleven-5", -21.8], ["jt-new/eleven-6", -20.8], ["jt-new/eleven-7", -20.4], ["jt-new/eleven-8", -20.6]],
    "jt-drop": [["jt-drop/eleven-1", -23.2], ["jt-drop/eleven-2", -25.4], ["jt-drop/eleven-3", -21.2], ["jt-drop/eleven-4", -25.0], ["jt-drop/eleven-5", -18.8], ["jt-drop/eleven-6", -16.2], ["jt-drop/eleven-7", -17.1], ["jt-drop/eleven-8", -17.5]],
    "jt-open": [["jt-open/eleven-1", -19.8], ["jt-open/eleven-2", -16.3], ["jt-open/eleven-3", -17.5], ["jt-open/eleven-4", -18.3], ["jt-open/eleven-5", -12.6], ["jt-open/eleven-6", -16.1], ["jt-open/eleven-7", -9.7], ["jt-open/eleven-8", -12.2]],
    "shock": [["shock/eleven-1", -9.4], ["shock/eleven-2", -9.5], ["shock/eleven-3", -8.9], ["shock/eleven-4", -9.5], ["shock/eleven-5", -8.1], ["shock/eleven-6", -7.7], ["shock/eleven-7", -7.6], ["shock/eleven-8", -10.0], ["shock/eleven-10", -13.5], ["shock/eleven-11", -8.6]],
    "shock-daze": [["shock-daze/eleven-1", -11.4], ["shock-daze/eleven-2", -9.9], ["shock-daze/eleven-3", -9.8], ["shock-daze/eleven-4", -9.7], ["shock-daze/eleven-5", -9.0], ["shock-daze/eleven-6", -9.4], ["shock-daze/eleven-8", -10.8], ["shock-daze/eleven-10", -12.2], ["shock-daze/eleven-11", -10.5]],
    "wound": [["wound/eleven-4", -9.1], ["wound/eleven-5", -9.5], ["wound/eleven-6", -9.9], ["wound/eleven-7", -7.9], ["wound/eleven-8", -11.8], ["wound/eleven-10", -10.9], ["wound/eleven-11", -10.2]],
    "downtime": [["downtime/eleven-1", -17.8], ["downtime/eleven-4", -20.8]],
    "downtime-good": [["downtime-good/eleven-1", -14.6], ["downtime-good/eleven-2", -18.0], ["downtime-good/eleven-3", -13.8]],
    "downtime-bad": [["downtime-bad/eleven-1", -12.8], ["downtime-bad/eleven-2", -19.1], ["downtime-bad/eleven-3", -11.6], ["downtime-bad/eleven-4", -18.1]],
    "downtime-end": [["downtime-end/eleven-1", -14.3], ["downtime-end/eleven-2", -16.5], ["downtime-end/eleven-3", -18.0], ["downtime-end/eleven-4", -16.4]],
    "downtime-fly": [["downtime-fly/eleven-2", -12.9], ["downtime-fly/eleven-3", -15.9], ["downtime-fly/eleven-4", -16.6], ["downtime-fly/eleven-5", -19.3]],
    "downtime-lit": [["downtime-lit/eleven-1", -17.1], ["downtime-lit/eleven-2", -10.1], ["downtime-lit/eleven-3", -15.9], ["downtime-lit/eleven-4", -13.4]],
    "downtime-slot": [["downtime-slot/eleven-1", -10.7], ["downtime-slot/eleven-2", -11.3], ["downtime-slot/eleven-3", -11.1], ["downtime-slot/eleven-4", -12.5]],
    "dmg-gun": [["dmg-gun/eleven-1", -9.4], ["dmg-gun/eleven-2", -13.2], ["dmg-gun/eleven-3", -12.7], ["dmg-gun/eleven-4", -9.5], ["dmg-gun/eleven-5", -9.2]],
    "dmg-gun-big": [["dmg-gun-big/eleven-1", -10.1], ["dmg-gun-big/eleven-2", -8.0], ["dmg-gun-big/eleven-3", -9.5], ["dmg-gun-big/eleven-4", -10.4], ["dmg-gun-big/eleven-5", -8.1]],
    "dmg-gun-burst": [["dmg-gun-burst/eleven-1", -11.3], ["dmg-gun-burst/eleven-2", -12.5], ["dmg-gun-burst/eleven-3", -12.9], ["dmg-gun-burst/eleven-4", -11.7]],
    "dmg-gun-shot": [["dmg-gun-shot/eleven-1", -12.8], ["dmg-gun-shot/eleven-2", -13.7], ["dmg-gun-shot/eleven-3", -11.6], ["dmg-gun-shot/eleven-4", -12.9]],
    "dmg-gun-laser": [["dmg-gun-laser/eleven-1", -14.7], ["dmg-gun-laser/eleven-2", -13.1], ["dmg-gun-laser/eleven-3", -15.1], ["dmg-gun-laser/eleven-4", -13.9]],
    "dmg-gun-antimatter": [["dmg-gun-antimatter/eleven-1", -10.5], ["dmg-gun-antimatter/eleven-2", -10.4], ["dmg-gun-antimatter/eleven-3", -8.6], ["dmg-gun-antimatter/eleven-4", -10.3]],
    "shape-enter": [["shape-enter/eleven-1", -10.9], ["shape-enter/eleven-2", -5.2], ["shape-enter/eleven-3", -4.8], ["shape-enter/eleven-4", -9.5], ["shape-enter/eleven-5", -11.7], ["shape-enter/eleven-6", -12.8], ["shape-enter/eleven-7", -12.2], ["shape-enter/eleven-8", -11.3]],
    "shape-revert": [["shape-revert/eleven-1", -16.3], ["shape-revert/eleven-2", -18.0], ["shape-revert/eleven-3", -13.9], ["shape-revert/eleven-4", -14.9], ["shape-revert/eleven-5", -15.4], ["shape-revert/eleven-6", -10.6], ["shape-revert/eleven-7", -12.4], ["shape-revert/eleven-8", -12.3]],
    "loot-stow": [["loot-stow/eleven-1", -10.0], ["loot-stow/eleven-2", -17.9]],
    "coins-count": [["coins-count/eleven-1", -14.5], ["coins-count/eleven-2", -18.8]]
  };
  var KEY = 'sound-ai:';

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
  function id(f) { return 'ai-' + f.split('/').pop(); }
  function label(v) { var m = /^ai-([a-z0-9]+)-(\d+)$/.exec(v); return m ? (MODELS[m[1]] || m[1]) + ' ' + m[2] : v; }
  function stored(k) { try { return localStorage.getItem(KEY + k); } catch (e) { return null; } }

  var ver = FX.soundVersion, setVer = FX.setSoundVersion, ids = FX.soundVersionIds, lab = FX.soundVersionLabel;
  // нынешние версии звука; у звука без версий — одна «сейчас»; пусто — в наборе «Старые» здесь тихо, вариантов не добавляем
  function base(k) {
    var x = ids ? ids(k) : Object.keys(FX.soundVersions[k] || {});
    return x.length || FX.soundVersions[k] ? x : ['new'];
  }
  var tunes = {};
  Object.keys(CAND).forEach(function (k) {
    var cur = FX.TUNES[k]; if (!cur) return;
    var t = tunes[k] = {};
    CAND[k].forEach(function (c) { t[id(c[0])] = fileTune(c[0], c[1]); });
    FX.TUNES[k] = function (a, tier) { var v = FX.soundVersion(k); return t[v] ? t[v](a, tier) : cur(a, tier); };
  });
  FX.soundVersion = function (k) {
    if (tunes[k]) { var v = stored(k); if (tunes[k][v] && base(k).length) return v; }
    return ver(k);
  };
  FX.setSoundVersion = function (k, v) {
    if (!tunes[k]) return setVer(k, v);
    if (tunes[k][v]) { try { localStorage.setItem(KEY + k, v); return true; } catch (e) { return false; } }
    try { localStorage.removeItem(KEY + k); } catch (e) { /* ничего */ }
    return FX.soundVersions[k] ? setVer(k, v) : v === 'new';
  };
  FX.soundVersionIds = function (k) {
    if (!tunes[k]) return ids ? ids(k) : Object.keys(FX.soundVersions[k] || {});
    var b = base(k); return b.length ? b.concat(Object.keys(tunes[k])) : b;
  };
  FX.soundVersionLabel = function (k, v) {
    if (tunes[k] && tunes[k][v]) return label(v);
    if (tunes[k] && !FX.soundVersions[k] && v === 'new') return 'Синтез (сейчас)';
    return lab ? lab(k, v) : v;
  };

  // лаборатория включает анимацию, когда выбранный вариант уже загружен: иначе в первый раз звук отстал бы от картинки
  var ready = FX.soundReady;
  FX.soundReady = function (k, a) {
    var v = FX.soundVersion(k), c = (CAND[k] || []).filter(function (x) { return id(x[0]) === v; })[0];
    return c ? buffer(a, c[0]).catch(function () { /* без звука */ }) : ready ? ready(k, a) : Promise.resolve();
  };

  // список выбранного — для кнопки «Скопировать выбор» (sounds.js)
  (window.LAB_COPY = window.LAB_COPY || []).push(function () {
    return Object.keys(tunes).filter(function (k) { return tunes[k][FX.soundVersion(k)]; }).map(function (k) { return k + ' — ' + label(FX.soundVersion(k)); });
  });
})();
