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
    "combat": [["combat/eleven-1", -10.0], ["combat/eleven-2", -12.1], ["combat/eleven-3", -9.2], ["combat/mix-1", -14.3], ["combat/mix-2", -9.7], ["combat/jingle-1", -8.6], ["combat/jingle-2", -8.7], ["combat/jingle-3", -9.5], ["combat/motif-1", -9.3], ["combat/motif-2", -7.6], ["combat/sa3-1", -9.6], ["combat/sa3-2", -5.8], ["combat/moss-1", -10.7], ["combat/moss-2", -14.3], ["combat/moss-3", -13.2]],
    "combat-end": [["combat-end/eleven-1", -22.3], ["combat-end/eleven-2", -20.3], ["combat-end/eleven-3", -18.0], ["combat-end/jingle-1", -22.4], ["combat-end/jingle-2", -21.1], ["combat-end/jingle-3", -22.7], ["combat-end/motif-1", -21.3], ["combat-end/motif-2", -22.4], ["combat-end/moss-1", -21.5], ["combat-end/moss-2", -22.3], ["combat-end/moss-3", -14.2]],
    "turn": [["turn/eleven-8", -17.2], ["turn/eleven-9", -16.1], ["turn/eleven-10", -17.5], ["turn/eleven-11", -16.5], ["turn/eleven-12", -19.8], ["turn/eleven-13", -18.8], ["turn/eleven-14", -19.2], ["turn/eleven-15", -18.4], ["turn/synth-4", -18.6], ["turn/synth-5", -17.9], ["turn/synth-6", -19.2], ["turn/synth-7", -20.0], ["turn/jingle-1", -18.2], ["turn/jingle-2", -16.8], ["turn/jingle-3", -17.2], ["turn/motif-1", -17.5], ["turn/motif-2", -17.6], ["turn/moss-1", -16.7], ["turn/moss-2", -14.8], ["turn/moss-3", -12.9], ["turn/sa3-1", -12.5], ["turn/sa3-2", -15.6]],
    "hit": [["hit/eleven-4", -12.9], ["hit/eleven-5", -5.8], ["hit/eleven-6", -13.3], ["hit/eleven-7", -9.1], ["hit/eleven-8", -7.1], ["hit/eleven-9", -16.4], ["hit/eleven-10", -12.0], ["hit/eleven-11", -12.0], ["hit/moss-1", -15.2], ["hit/moss-2", -11.2], ["hit/sa3-1", -11.8], ["hit/sa3-2", -12.4], ["hit/moss-3", -16.6]],
    "light-hit": [["light-hit/eleven-4", -14.5], ["light-hit/eleven-5", -14.7], ["light-hit/eleven-6", -14.1], ["light-hit/eleven-7", -13.7], ["light-hit/sa3-1", -13.7], ["light-hit/sa3-2", -11.9], ["light-hit/moss-1", -14.9], ["light-hit/moss-2", -10.8], ["light-hit/moss-3", -11.8]],
    "heavy": [["heavy/eleven-1", -8.9], ["heavy/eleven-2", -10.0], ["heavy/eleven-3", -14.5], ["heavy/moss-1", -14.9], ["heavy/moss-2", -14.1], ["heavy/moss-3", -13.4], ["heavy/sa3-1", -6.4], ["heavy/sa3-2", -4.4]],
    "shield": [["shield/eleven-5", -22.2], ["shield/eleven-6", -25.4], ["shield/eleven-7", -23.0], ["shield/eleven-8", -26.4], ["shield/synth-1", -13.8], ["shield/synth-2", -15.3], ["shield/synth-3", -13.9], ["shield/synth-4", -16.1]],
    "shield-soft": [["shield-soft/eleven-5", -27.9], ["shield-soft/eleven-6", -28.3], ["shield-soft/eleven-7", -27.5], ["shield-soft/eleven-8", -27.3], ["shield-soft/synth-1", -20.6], ["shield-soft/synth-2", -20.7], ["shield-soft/synth-3", -23.5]],
    "dmg-block": [["dmg-block/eleven-5", -11.9], ["dmg-block/eleven-6", -14.4], ["dmg-block/eleven-7", -13.8], ["dmg-block/eleven-8", -13.2], ["dmg-block/synth-1", -12.5], ["dmg-block/synth-2", -15.8], ["dmg-block/synth-3", -12.6], ["dmg-block/synth-4", -13.6]],
    "dmg-crit": [["dmg-crit/eleven-4", -16.1], ["dmg-crit/eleven-5", -11.6], ["dmg-crit/eleven-6", -13.9], ["dmg-crit/eleven-7", -15.0], ["dmg-crit/moss-1", -18.6], ["dmg-crit/moss-2", -19.3], ["dmg-crit/moss-3", -19.2], ["dmg-crit/sa3-1", -13.5], ["dmg-crit/sa3-2", -13.4]],
    "crit": [["crit/eleven-1", -20.9], ["crit/eleven-2", -19.7], ["crit/eleven-3", -19.5], ["crit/jingle-1", -20.9], ["crit/jingle-2", -22.7], ["crit/jingle-3", -20.9], ["crit/motif-1", -20.7], ["crit/motif-2", -20.2], ["crit/moss-1", -24.2], ["crit/sa3-1", -25.0], ["crit/moss-2", -24.4], ["crit/moss-3", -27.0], ["crit/sa3-2", -24.3]],
    "nat20": [["nat20/eleven-3", -12.9], ["nat20/eleven-8", -18.2], ["nat20/eleven-9", -17.7], ["nat20/eleven-10", -16.3], ["nat20/eleven-11", -17.5], ["nat20/eleven-14", -17.2], ["nat20/eleven-15", -16.3], ["nat20/jingle-1", -17.3], ["nat20/jingle-2", -18.7], ["nat20/jingle-3", -20.1], ["nat20/motif-1", -15.0], ["nat20/motif-2", -15.7], ["nat20/moss-1", -20.5], ["nat20/moss-2", -20.8], ["nat20/moss-3", -20.0], ["nat20/sa3-1", -20.1], ["nat20/sa3-2", -20.9]],
    "fumble": [["fumble/eleven-1", -25.1], ["fumble/eleven-2", -25.0], ["fumble/eleven-3", -23.7], ["fumble/fresh-1", -22.1], ["fumble/fresh-2", -22.6], ["fumble/fresh-3", -24.0], ["fumble/fresh-4", -16.1], ["fumble/jingle-1", -24.8], ["fumble/jingle-2", -23.1], ["fumble/jingle-3", -24.4], ["fumble/motif-1", -21.9], ["fumble/motif-2", -22.9]],
    "nat1": [["nat1/eleven-1", -19.8], ["nat1/eleven-2", -18.5], ["nat1/eleven-3", -13.0], ["nat1/jingle-1", -20.3], ["nat1/jingle-2", -15.9], ["nat1/jingle-3", -19.9], ["nat1/motif-1", -18.4], ["nat1/motif-2", -18.1], ["nat1/moss-1", -26.8], ["nat1/sa3-1", -20.8], ["nat1/sa3-2", -20.6], ["nat1/moss-2", -26.5], ["nat1/moss-3", -27.7]],
    "heal": [["heal/jingle-1", -22.3], ["heal/jingle-2", -17.1], ["heal/jingle-3", -20.0], ["heal/motif-1", -19.4], ["heal/motif-2", -20.2], ["heal/moss-1", -21.2], ["heal/moss-2", -22.7], ["heal/moss-3", -17.6]],
    "down": [["down/eleven-1", -12.8], ["down/eleven-2", -12.1], ["down/eleven-3", -12.5], ["down/jingle-1", -16.3], ["down/jingle-2", -11.4], ["down/jingle-3", -10.6], ["down/motif-1", -7.7], ["down/motif-2", -11.7], ["down/sa3-1", -9.6], ["down/sa3-2", -9.8], ["down/moss-1", -10.8], ["down/moss-2", -5.7], ["down/moss-3", -8.0]],
    "death-ok": [["death-ok/eleven-1", -15.7], ["death-ok/eleven-2", -15.9], ["death-ok/eleven-3", -16.4], ["death-ok/jingle-1", -16.8], ["death-ok/jingle-2", -18.0], ["death-ok/jingle-3", -19.6], ["death-ok/motif-1", -17.2], ["death-ok/motif-2", -16.3]],
    "death-fail": [["death-fail/eleven-1", -13.9], ["death-fail/eleven-2", -17.1], ["death-fail/eleven-3", -13.2], ["death-fail/jingle-1", -18.5], ["death-fail/jingle-2", -15.3], ["death-fail/jingle-3", -20.7], ["death-fail/motif-1", -12.8], ["death-fail/motif-2", -16.3], ["death-fail/moss-1", -9.4], ["death-fail/moss-2", -12.9], ["death-fail/moss-3", -18.7], ["death-fail/sa3-1", -11.6]],
    "death-crit": [["death-crit/eleven-1", -12.7], ["death-crit/eleven-2", -12.8], ["death-crit/eleven-3", -12.3], ["death-crit/fresh-1", -13.3], ["death-crit/fresh-2", -11.3], ["death-crit/fresh-3", -16.5], ["death-crit/fresh-4", -13.3], ["death-crit/jingle-1", -10.7], ["death-crit/jingle-2", -12.9], ["death-crit/jingle-3", -10.7], ["death-crit/motif-1", -9.8], ["death-crit/motif-2", -11.8]],
    "death-crit-fail": [["death-crit-fail/eleven-1", -12.4], ["death-crit-fail/eleven-2", -11.6], ["death-crit-fail/eleven-3", -13.1], ["death-crit-fail/jingle-1", -13.2], ["death-crit-fail/jingle-2", -10.8], ["death-crit-fail/jingle-3", -13.0], ["death-crit-fail/motif-1", -12.2], ["death-crit-fail/motif-2", -10.0], ["death-crit-fail/moss-1", -5.6], ["death-crit-fail/sa3-1", -10.3], ["death-crit-fail/sa3-2", -10.2], ["death-crit-fail/moss-2", -10.2], ["death-crit-fail/moss-3", -17.5]],
    "stable": [["stable/eleven-1", -16.5], ["stable/eleven-2", -17.8], ["stable/eleven-3", -16.3], ["stable/fresh-1", -15.6], ["stable/fresh-2", -16.3], ["stable/fresh-3", -13.5], ["stable/fresh-4", -16.3], ["stable/jingle-1", -15.6], ["stable/jingle-2", -12.6], ["stable/jingle-3", -13.3], ["stable/motif-1", -11.7], ["stable/motif-2", -13.3]],
    "stable-set": [["stable-set/eleven-1", -16.9], ["stable-set/eleven-2", -17.5], ["stable-set/eleven-3", -18.8], ["stable-set/jingle-1", -16.6], ["stable-set/jingle-2", -18.3], ["stable-set/jingle-3", -17.5], ["stable-set/motif-1", -18.1], ["stable-set/motif-2", -18.2]],
    "rise": [["rise/eleven-1", -15.6], ["rise/eleven-2", -17.5], ["rise/eleven-3", -18.2], ["rise/jingle-1", -18.7], ["rise/jingle-2", -17.7], ["rise/jingle-3", -18.7], ["rise/motif-1", -18.2], ["rise/motif-2", -17.3], ["rise/sa3-1", -14.4], ["rise/sa3-2", -13.7], ["rise/moss-1", -10.2], ["rise/moss-2", -13.4], ["rise/moss-3", -10.4]],
    "death": [["death/eleven-1", -16.2], ["death/eleven-3", -14.0], ["death/jingle-1", -12.8], ["death/jingle-2", -12.1], ["death/jingle-3", -13.5], ["death/motif-1", -10.3], ["death/motif-2", -10.9], ["death/moss-1", -15.4], ["death/moss-2", -9.8], ["death/moss-3", -6.0]],
    "resurrect": [["resurrect/eleven-1", -12.4], ["resurrect/eleven-2", -13.5], ["resurrect/eleven-3", -11.7], ["resurrect/eleven-4", -15.3], ["resurrect/eleven-6", -15.7], ["resurrect/eleven-7", -15.6], ["resurrect/eleven-8", -11.2], ["resurrect/eleven-10", -15.1], ["resurrect/eleven-11", -13.4], ["resurrect/eleven-12", -12.1], ["resurrect/eleven-13", -14.6], ["resurrect/eleven-14", -15.1], ["resurrect/eleven-15", -11.8], ["resurrect/jingle-1", -11.8], ["resurrect/jingle-2", -12.2], ["resurrect/jingle-3", -13.6], ["resurrect/motif-1", -11.1], ["resurrect/motif-2", -12.8], ["resurrect/sa3-1", -10.9], ["resurrect/sa3-2", -10.7], ["resurrect/moss-1", -14.7], ["resurrect/moss-2", -12.1], ["resurrect/moss-3", -12.2]],
    "cond": [["cond/eleven-1", -20.6], ["cond/eleven-2", -20.6], ["cond/eleven-3", -19.5], ["cond/eleven-4", -18.9], ["cond/eleven-5", -16.1], ["cond/eleven-6", -14.0], ["cond/eleven-7", -18.2], ["cond/eleven-8", -18.4], ["cond/jingle-1", -22.8], ["cond/jingle-2", -23.9], ["cond/jingle-3", -24.6], ["cond/motif-1", -21.5], ["cond/motif-2", -22.6], ["cond/moss-1", -19.0], ["cond/sa3-1", -18.4], ["cond/sa3-2", -18.4], ["cond/moss-2", -19.4], ["cond/moss-3", -20.0]],
    "clear": [["clear/eleven-1", -22.3], ["clear/eleven-2", -21.3], ["clear/eleven-3", -14.9], ["clear/eleven-4", -18.6], ["clear/eleven-5", -17.7], ["clear/eleven-6", -21.9], ["clear/eleven-7", -17.1], ["clear/eleven-8", -19.1], ["clear/jingle-1", -20.9], ["clear/jingle-2", -24.2], ["clear/jingle-3", -23.1], ["clear/motif-1", -22.1], ["clear/motif-2", -21.9], ["clear/moss-1", -22.7], ["clear/moss-2", -19.2], ["clear/sa3-1", -18.6], ["clear/moss-3", -22.7]],
    "conc-start": [["conc-start/eleven-1", -22.8], ["conc-start/eleven-2", -22.8], ["conc-start/eleven-3", -22.6], ["conc-start/eleven-4", -24.2], ["conc-start/eleven-5", -23.4], ["conc-start/eleven-6", -24.7], ["conc-start/eleven-7", -22.8], ["conc-start/eleven-8", -25.3], ["conc-start/jingle-1", -21.8], ["conc-start/jingle-2", -19.4], ["conc-start/jingle-3", -23.6], ["conc-start/motif-1", -22.9], ["conc-start/motif-2", -24.3], ["conc-start/moss-1", -22.8], ["conc-start/moss-2", -22.2], ["conc-start/moss-3", -25.2]],
    "conc-held": [["conc-held/eleven-1", -23.4], ["conc-held/eleven-2", -20.2], ["conc-held/eleven-3", -24.1], ["conc-held/eleven-4", -22.5], ["conc-held/eleven-5", -21.9], ["conc-held/eleven-6", -24.4], ["conc-held/eleven-7", -20.8], ["conc-held/eleven-8", -23.8], ["conc-held/jingle-1", -23.7], ["conc-held/jingle-2", -24.6], ["conc-held/jingle-3", -24.9], ["conc-held/motif-1", -24.1], ["conc-held/motif-2", -22.5], ["conc-held/moss-1", -25.6], ["conc-held/moss-2", -21.9], ["conc-held/moss-3", -28.8]],
    "conc": [["conc/eleven-1", -16.3], ["conc/eleven-2", -14.8], ["conc/eleven-3", -16.0], ["conc/eleven-4", -15.3], ["conc/eleven-5", -17.6], ["conc/eleven-6", -17.2], ["conc/eleven-7", -8.5], ["conc/eleven-8", -19.0], ["conc/jingle-1", -15.8], ["conc/jingle-2", -15.1], ["conc/jingle-3", -14.0], ["conc/motif-1", -15.5], ["conc/motif-2", -16.9], ["conc/moss-1", -13.7], ["conc/moss-2", -13.1], ["conc/moss-3", -13.7]],
    "save-ok": [["save-ok/eleven-1", -16.8], ["save-ok/eleven-2", -15.6], ["save-ok/eleven-3", -13.0], ["save-ok/eleven-4", -13.3], ["save-ok/eleven-5", -15.9], ["save-ok/eleven-6", -15.9], ["save-ok/eleven-7", -13.0], ["save-ok/eleven-8", -13.9], ["save-ok/jingle-1", -16.6], ["save-ok/jingle-2", -14.6], ["save-ok/jingle-3", -17.2], ["save-ok/motif-1", -18.4], ["save-ok/motif-2", -17.0], ["save-ok/moss-1", -16.8], ["save-ok/moss-2", -19.4], ["save-ok/moss-3", -20.8], ["save-ok/sa3-1", -10.9], ["save-ok/sa3-2", -11.8]],
    "save-fail": [["save-fail/eleven-1", -19.9], ["save-fail/eleven-2", -19.5], ["save-fail/eleven-3", -20.1], ["save-fail/eleven-4", -18.7], ["save-fail/eleven-5", -11.7], ["save-fail/eleven-6", -13.6], ["save-fail/eleven-7", -15.0], ["save-fail/eleven-8", -13.3], ["save-fail/jingle-1", -19.0], ["save-fail/jingle-2", -19.5], ["save-fail/jingle-3", -18.5], ["save-fail/motif-1", -17.9], ["save-fail/motif-2", -16.7], ["save-fail/sa3-1", -17.6], ["save-fail/sa3-2", -17.6], ["save-fail/moss-1", -15.8], ["save-fail/moss-2", -17.7], ["save-fail/moss-3", -14.1]],
    "insp": [["insp/eleven-1", -18.7], ["insp/eleven-2", -18.2], ["insp/eleven-3", -14.3], ["insp/eleven-4", -16.9], ["insp/eleven-5", -22.3], ["insp/eleven-6", -21.2], ["insp/eleven-7", -17.3], ["insp/eleven-8", -15.7], ["insp/jingle-1", -16.7], ["insp/jingle-2", -17.9], ["insp/jingle-3", -19.1], ["insp/motif-1", -19.6], ["insp/motif-2", -18.6], ["insp/moss-1", -20.5], ["insp/moss-2", -21.2], ["insp/moss-3", -21.4], ["insp/sa3-1", -21.7]],
    "insp-spend": [["insp-spend/eleven-1", -15.0], ["insp-spend/eleven-2", -18.7], ["insp-spend/eleven-3", -15.6], ["insp-spend/eleven-4", -14.2], ["insp-spend/eleven-5", -14.2], ["insp-spend/eleven-6", -13.6], ["insp-spend/eleven-7", -14.8], ["insp-spend/jingle-1", -18.9], ["insp-spend/jingle-2", -18.0], ["insp-spend/jingle-3", -15.7], ["insp-spend/motif-1", -17.0], ["insp-spend/motif-2", -18.5], ["insp-spend/moss-1", -16.7], ["insp-spend/moss-2", -17.4], ["insp-spend/moss-3", -22.1]],
    "exh": [["exh/eleven-1", -18.7], ["exh/eleven-2", -18.2], ["exh/eleven-3", -21.7], ["exh/eleven-4", -21.1], ["exh/eleven-5", -22.2], ["exh/eleven-6", -19.0], ["exh/eleven-7", -18.8], ["exh/eleven-8", -17.1], ["exh/jingle-1", -21.3], ["exh/jingle-2", -20.7], ["exh/jingle-3", -21.0], ["exh/motif-1", -21.0], ["exh/motif-2", -20.3], ["exh/moss-1", -4.9], ["exh/moss-2", -8.3], ["exh/moss-3", -1.1]],
    "exh-warn": [["exh-warn/eleven-1", -16.4], ["exh-warn/eleven-2", -18.6], ["exh-warn/eleven-3", -21.5], ["exh-warn/eleven-4", -17.8], ["exh-warn/eleven-5", -11.0], ["exh-warn/eleven-6", -16.0], ["exh-warn/eleven-7", -16.3], ["exh-warn/eleven-8", -15.0], ["exh-warn/jingle-1", -16.7], ["exh-warn/jingle-2", -17.2], ["exh-warn/jingle-3", -19.5], ["exh-warn/motif-1", -14.1], ["exh-warn/motif-2", -16.0], ["exh-warn/sa3-1", -15.2], ["exh-warn/sa3-2", -14.2], ["exh-warn/moss-1", -16.7], ["exh-warn/moss-2", -17.8], ["exh-warn/moss-3", -19.3]],
    "exh-off": [["exh-off/eleven-1", -15.8], ["exh-off/eleven-2", -19.8], ["exh-off/eleven-3", -14.1], ["exh-off/eleven-4", -16.3], ["exh-off/eleven-5", -21.5], ["exh-off/eleven-6", -19.5], ["exh-off/eleven-7", -17.6], ["exh-off/eleven-8", -19.1], ["exh-off/jingle-1", -21.8], ["exh-off/jingle-2", -19.1], ["exh-off/jingle-3", -19.6], ["exh-off/motif-1", -18.0], ["exh-off/motif-2", -18.9], ["exh-off/moss-1", -19.5], ["exh-off/moss-2", -18.4], ["exh-off/moss-3", -11.8]],
    "break-min": [["break-min/jingle-1", -4.6], ["break-min/jingle-2", -3.9], ["break-min/jingle-3", -4.8], ["break-min/moss-1", -3.9], ["break-min/moss-2", -6.9], ["break-min/moss-3", -3.0]],
    "break-end": [["break-end/fresh-1", -21.0], ["break-end/fresh-2", -21.1], ["break-end/fresh-3", -18.3], ["break-end/fresh-4", -18.6], ["break-end/jingle-1", -17.2], ["break-end/jingle-2", -18.5], ["break-end/jingle-3", -15.7], ["break-end/sa3-1", -14.3], ["break-end/sa3-2", -14.4], ["break-end/moss-1", -19.0], ["break-end/moss-2", -21.6], ["break-end/moss-3", -13.3]],
    "steps": [["steps/sa3-1", -13.8], ["steps/moss-1", -7.3], ["steps/sa3-2", -11.4], ["steps/moss-2", -5.2], ["steps/moss-3", -6.5]],
    "dice": [["dice/fresh-1", -4.2], ["dice/fresh-2", -18.5], ["dice/fresh-3", -18.0], ["dice/fresh-4", -10.8], ["dice/moss-1", -4.9], ["dice/moss-2", -5.5], ["dice/moss-3", -10.2], ["dice/sa3-1", -12.0], ["dice/sa3-2", -11.2]],
    "handout": [["handout/jingle-1", -21.8], ["handout/jingle-2", -21.2], ["handout/jingle-3", -26.1], ["handout/sa3-1", -14.6], ["handout/sa3-2", -13.5], ["handout/moss-1", -8.1], ["handout/moss-2", -13.8], ["handout/moss-3", -5.9]],
    "chat": [["chat/sa3-1", -10.9], ["chat/sa3-2", -11.6], ["chat/moss-1", -9.7], ["chat/moss-2", -12.2], ["chat/moss-3", -7.6]],
    "chat-send": [["chat-send/sa3-1", -16.6], ["chat-send/sa3-2", -13.6], ["chat-send/moss-1", -19.1], ["chat-send/moss-2", -14.6], ["chat-send/moss-3", -17.7]],
    "ui-success": [["ui-success/moss-1", -27.0], ["ui-success/moss-2", -25.6], ["ui-success/sa3-1", -17.8], ["ui-success/moss-3", -25.7]],
    "ui-warn": [["ui-warn/sa3-1", -16.7], ["ui-warn/moss-1", -11.4], ["ui-warn/sa3-2", -15.5], ["ui-warn/moss-2", -16.2], ["ui-warn/moss-3", -11.9]],
    "ui-error": [["ui-error/sa3-1", -15.9], ["ui-error/sa3-2", -15.2], ["ui-error/moss-1", -15.7], ["ui-error/moss-2", -14.3], ["ui-error/moss-3", -19.9]],
    "ui-click": [["ui-click/sa3-1", -15.7], ["ui-click/sa3-2", -16.3], ["ui-click/moss-1", -13.9], ["ui-click/moss-2", -14.0], ["ui-click/moss-3", -15.6]],
    "ui-select": [["ui-select/sa3-1", -17.9], ["ui-select/sa3-2", -15.6], ["ui-select/moss-1", -14.8], ["ui-select/moss-2", -12.4], ["ui-select/moss-3", -16.4]],
    "ui-menu": [["ui-menu/sa3-1", -17.8], ["ui-menu/sa3-2", -19.0], ["ui-menu/moss-1", -16.4], ["ui-menu/moss-2", -17.0], ["ui-menu/moss-3", -11.5]],
    "ui-sheet": [["ui-sheet/moss-1", -27.6], ["ui-sheet/moss-2", -26.7], ["ui-sheet/moss-3", -18.3], ["ui-sheet/sa3-1", -24.0], ["ui-sheet/sa3-2", -25.9]],
    "ui-next": [["ui-next/moss-1", -20.0], ["ui-next/moss-2", -15.2], ["ui-next/sa3-1", -18.9], ["ui-next/moss-3", -16.6], ["ui-next/sa3-2", -20.0]],
    "ui-back": [["ui-back/moss-1", -22.1], ["ui-back/moss-2", -21.0], ["ui-back/moss-3", -14.5], ["ui-back/sa3-1", -21.8], ["ui-back/sa3-2", -22.3]],
    "ui-delete": [["ui-delete/fresh-1", -19.8], ["ui-delete/fresh-2", -25.6], ["ui-delete/fresh-3", -17.4], ["ui-delete/fresh-4", -24.5], ["ui-delete/sa3-1", -14.0], ["ui-delete/sa3-2", -14.1], ["ui-delete/moss-1", -11.6], ["ui-delete/moss-2", -11.5], ["ui-delete/moss-3", -10.7]],
    "ui-undo": [["ui-undo/moss-1", -15.4], ["ui-undo/sa3-1", -17.6], ["ui-undo/moss-2", -15.0], ["ui-undo/sa3-2", -14.9], ["ui-undo/moss-3", -8.3]],
    "ui-hp": [["ui-hp/moss-1", -16.0], ["ui-hp/moss-2", -13.9], ["ui-hp/sa3-1", -17.8], ["ui-hp/moss-3", -18.3], ["ui-hp/sa3-2", -20.3]],
    "ui-pickup": [["ui-pickup/moss-1", -11.2], ["ui-pickup/sa3-1", -14.8], ["ui-pickup/moss-2", -4.2], ["ui-pickup/sa3-2", -14.9], ["ui-pickup/moss-3", -12.0]],
    "ui-place": [["ui-place/sa3-1", -14.3], ["ui-place/moss-1", -5.2], ["ui-place/sa3-2", -13.9], ["ui-place/moss-2", -14.2], ["ui-place/moss-3", -13.3]],
    "ui-light": [["ui-light/moss-1", -19.4], ["ui-light/moss-2", -17.2], ["ui-light/moss-3", -18.6]],
    "ui-dark": [["ui-dark/moss-1", -27.9], ["ui-dark/sa3-1", -18.2], ["ui-dark/moss-2", -20.7], ["ui-dark/moss-3", -11.1]],
    "ui-offline": [["ui-offline/moss-1", -27.0], ["ui-offline/moss-2", -24.9], ["ui-offline/moss-3", -28.6]],
    "ui-online": [["ui-online/sa3-1", -24.9], ["ui-online/moss-1", -18.1], ["ui-online/sa3-2", -26.9], ["ui-online/moss-2", -27.8], ["ui-online/moss-3", -23.2]],
    "ui-upload": [["ui-upload/sa3-1", -21.3], ["ui-upload/sa3-2", -21.2], ["ui-upload/moss-1", -13.3], ["ui-upload/moss-2", -20.9], ["ui-upload/moss-3", -23.6]],
    "ui-rating": [["ui-rating/sa3-1", -11.3], ["ui-rating/sa3-2", -12.9], ["ui-rating/moss-1", -11.3], ["ui-rating/moss-2", -13.7], ["ui-rating/moss-3", -21.2]],
    "session": [["session/jingle-1", -20.9], ["session/jingle-2", -20.5], ["session/jingle-3", -19.0], ["session/motif-1", -20.3], ["session/motif-2", -20.4], ["session/moss-1", -16.3], ["session/moss-2", -10.5], ["session/moss-3", -12.3]],
    "session-end": [["session-end/jingle-1", -20.4], ["session-end/jingle-2", -22.1], ["session-end/jingle-3", -20.3], ["session-end/motif-1", -23.3], ["session-end/motif-2", -24.4], ["session-end/moss-1", -6.2], ["session-end/moss-2", -7.4], ["session-end/moss-3", -8.1], ["session-end/sa3-1", -10.8], ["session-end/sa3-2", -13.8]],
    "rest-short": [["rest-short/eleven-1", -30], ["rest-short/eleven-2", -30], ["rest-short/eleven-3", -29.5], ["rest-short/eleven-4", -30], ["rest-short/eleven-5", -22.1], ["rest-short/eleven-6", -23.1], ["rest-short/eleven-7", -22.0], ["rest-short/eleven-8", -19.7], ["rest-short/jingle-1", -25.8], ["rest-short/jingle-2", -23.4], ["rest-short/jingle-3", -26.1], ["rest-short/motif-1", -25.3], ["rest-short/motif-2", -23.8], ["rest-short/moss-1", 0], ["rest-short/moss-2", -4.9], ["rest-short/moss-3", -20.6]],
    "rest-long": [["rest-long/jingle-1", -23.2], ["rest-long/jingle-2", -26.5], ["rest-long/jingle-3", -24.7], ["rest-long/motif-1", -24.1], ["rest-long/motif-2", -24.9], ["rest-long/sa3-1", -21.2], ["rest-long/sa3-2", -25.0], ["rest-long/moss-1", -1.2], ["rest-long/moss-2", -26.4], ["rest-long/moss-3", -12.4]],
    "level": [["level/eleven-1", -17.2], ["level/eleven-2", -18.8], ["level/eleven-3", -16.8], ["level/eleven-4", -17.4], ["level/eleven-5", -18.4], ["level/eleven-6", -17.8], ["level/eleven-7", -18.7], ["level/eleven-8", -19.6], ["level/jingle-1", -16.9], ["level/jingle-2", -17.8], ["level/jingle-3", -16.0], ["level/motif-1", -17.1], ["level/motif-2", -13.2], ["level/sa3-1", -19.1], ["level/sa3-2", -19.1], ["level/moss-1", -20.0], ["level/moss-2", -16.5], ["level/moss-3", -19.7]],
    "loot": [["loot/jingle-1", -22.6], ["loot/jingle-2", -20.2], ["loot/jingle-3", -23.6], ["loot/motif-1", -24.1], ["loot/motif-2", -21.0], ["loot/sa3-1", -18.5], ["loot/sa3-2", -18.8], ["loot/moss-1", -24.2], ["loot/moss-2", -16.5], ["loot/moss-3", -20.7]],
    "stamp": [["stamp/moss-1", -10.0], ["stamp/sa3-1", -9.4], ["stamp/sa3-2", -8.4], ["stamp/moss-2", -7.8], ["stamp/moss-3", -15.4]],
    "ping": [["ping/jingle-1", -20.9], ["ping/jingle-2", -23.7], ["ping/jingle-3", -19.1], ["ping/motif-1", -21.6], ["ping/motif-2", -22.1], ["ping/moss-1", -20.8], ["ping/moss-2", -28.5], ["ping/moss-3", -23.2], ["ping/sa3-1", -22.4], ["ping/sa3-2", -22.2]],
    "message": [["message/jingle-1", -25.9], ["message/jingle-2", -24.9], ["message/jingle-3", -26.4], ["message/motif-1", -25.5], ["message/motif-2", -24.4], ["message/moss-1", -10.3], ["message/moss-2", -15.6], ["message/moss-3", -15.6]],
    "dmg-blade": [["dmg-blade/sa3-1", -14.9], ["dmg-blade/sa3-2", -15.2], ["dmg-blade/moss-1", -21.0], ["dmg-blade/moss-2", -20.7], ["dmg-blade/moss-3", -22.5]],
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
    "dmg-sp-divine-smite": [["dmg-sp-divine-smite/fresh-1", -6.9], ["dmg-sp-divine-smite/fresh-2", -6.5], ["dmg-sp-divine-smite/fresh-3", -7.2], ["dmg-sp-divine-smite/fresh-4", -7.1], ["dmg-sp-divine-smite/redo-1", -17.5], ["dmg-sp-divine-smite/redo-2", -14.9], ["dmg-sp-divine-smite/redo-3", -13.8], ["dmg-sp-divine-smite/redo-4", -11.4], ["dmg-sp-divine-smite/moss-1", -15.5], ["dmg-sp-divine-smite/moss-2", -13.7], ["dmg-sp-divine-smite/moss-3", -11.9]],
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
    "crit-hit": [["crit-hit/mix-1", -8.6], ["crit-hit/mix-2", -7.5], ["crit-hit/jingle-1", -6.1], ["crit-hit/jingle-2", -7.7], ["crit-hit/jingle-3", -7.7], ["crit-hit/motif-1", -8.3], ["crit-hit/motif-2", -7.9], ["crit-hit/moss-1", -11.4], ["crit-hit/sa3-1", -7.8], ["crit-hit/sa3-2", -8.0], ["crit-hit/moss-2", -10.2], ["crit-hit/moss-3", -11.5]],
    "chest-open": [["chest-open/fresh-1", -20.3], ["chest-open/fresh-2", -19.1], ["chest-open/fresh-3", -21.5], ["chest-open/mix-1", -19.6], ["chest-open/mix-2", -21.3], ["chest-open/jingle-1", -19.8], ["chest-open/jingle-2", -20.8], ["chest-open/jingle-3", -21.7], ["chest-open/motif-1", -20.0], ["chest-open/motif-2", -17.5], ["chest-open/sa3-1", -12.7], ["chest-open/sa3-2", -15.0], ["chest-open/moss-1", -7.5], ["chest-open/moss-2", -15.2], ["chest-open/moss-3", -12.5]],
    "chest-open-rare": [["chest-open-rare/fresh-1", -15.5], ["chest-open-rare/fresh-2", -14.1], ["chest-open-rare/fresh-3", -13.5], ["chest-open-rare/mix-1", -16.6], ["chest-open-rare/mix-2", -15.9], ["chest-open-rare/jingle-1", -16.5], ["chest-open-rare/jingle-2", -13.7], ["chest-open-rare/jingle-3", -15.6], ["chest-open-rare/motif-1", -15.5], ["chest-open-rare/motif-2", -15.3], ["chest-open-rare/moss-1", -13.1], ["chest-open-rare/moss-2", -12.8], ["chest-open-rare/moss-3", -9.3], ["chest-open-rare/sa3-1", -9.5]],
    "chest-open-legendary": [["chest-open-legendary/fresh-1", -10.6], ["chest-open-legendary/fresh-2", -9.4], ["chest-open-legendary/fresh-3", -10.8], ["chest-open-legendary/mix-1", -11.9], ["chest-open-legendary/mix-2", -12.6], ["chest-open-legendary/jingle-1", -11.1], ["chest-open-legendary/jingle-2", -9.7], ["chest-open-legendary/jingle-3", -11.2], ["chest-open-legendary/motif-1", -10.0], ["chest-open-legendary/motif-2", -11.4], ["chest-open-legendary/sa3-1", -10.0], ["chest-open-legendary/sa3-2", -9.8], ["chest-open-legendary/moss-1", -14.4], ["chest-open-legendary/moss-2", -11.6], ["chest-open-legendary/moss-3", -14.3]],
    "card-wait": [["card-wait/moss-1", -11.5], ["card-wait/moss-2", -15.2], ["card-wait/sa3-1", -14.5], ["card-wait/sa3-2", -18.4], ["card-wait/moss-3", -7.4]],
    "card-flip-common": [["card-flip-common/sa3-1", -13.9], ["card-flip-common/sa3-2", -10.5], ["card-flip-common/moss-1", -19.0], ["card-flip-common/moss-2", -9.3], ["card-flip-common/moss-3", -4.7]],
    "card-flip-uncommon": [["card-flip-uncommon/sa3-1", -9.4], ["card-flip-uncommon/sa3-2", -12.7], ["card-flip-uncommon/moss-1", -7.1], ["card-flip-uncommon/moss-2", -5.6], ["card-flip-uncommon/moss-3", -6.5]],
    "card-flip-rare": [["card-flip-rare/jingle-1", -15.6], ["card-flip-rare/jingle-2", -16.2], ["card-flip-rare/jingle-3", -16.9], ["card-flip-rare/motif-1", -18.4], ["card-flip-rare/motif-2", -16.1], ["card-flip-rare/moss-1", -7.8], ["card-flip-rare/sa3-1", -13.0], ["card-flip-rare/moss-2", -8.1], ["card-flip-rare/moss-3", -1.3], ["card-flip-rare/sa3-2", -17.1]],
    "card-flip-veryrare": [["card-flip-veryrare/jingle-1", -15.0], ["card-flip-veryrare/jingle-2", -16.0], ["card-flip-veryrare/jingle-3", -16.4], ["card-flip-veryrare/motif-1", -14.8], ["card-flip-veryrare/motif-2", -16.0], ["card-flip-veryrare/sa3-1", -14.6], ["card-flip-veryrare/sa3-2", -19.2], ["card-flip-veryrare/moss-1", -4.0], ["card-flip-veryrare/moss-2", -9.5], ["card-flip-veryrare/moss-3", -8.4]],
    "card-flip-legendary": [["card-flip-legendary/jingle-1", -13.2], ["card-flip-legendary/jingle-2", -12.0], ["card-flip-legendary/jingle-3", -12.4], ["card-flip-legendary/motif-1", -11.4], ["card-flip-legendary/motif-2", -11.9], ["card-flip-legendary/sa3-1", -6.1], ["card-flip-legendary/sa3-2", -3.8], ["card-flip-legendary/moss-1", -10.3], ["card-flip-legendary/moss-2", -10.4], ["card-flip-legendary/moss-3", -9.6]],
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
    "quest-seal": [["quest-seal/fresh-1", -16.3], ["quest-seal/fresh-2", -14.5], ["quest-seal/fresh-3", -16.3]],
    "jt-new": [["jt-new/eleven-1", -15.9], ["jt-new/eleven-2", -15.4], ["jt-new/eleven-3", -18.4], ["jt-new/eleven-4", -17.5], ["jt-new/eleven-5", -16.2], ["jt-new/eleven-6", -15.2], ["jt-new/eleven-7", -14.8], ["jt-new/eleven-8", -15.0]],
    "jt-drop": [["jt-drop/eleven-1", -17.6], ["jt-drop/eleven-2", -19.8], ["jt-drop/eleven-3", -15.6], ["jt-drop/eleven-4", -19.4], ["jt-drop/eleven-5", -13.2], ["jt-drop/eleven-6", -10.6], ["jt-drop/eleven-7", -11.5], ["jt-drop/eleven-8", -11.9]],
    "jt-open": [["jt-open/eleven-1", -14.2], ["jt-open/eleven-2", -10.7], ["jt-open/eleven-3", -11.9], ["jt-open/eleven-4", -12.7], ["jt-open/eleven-5", -7.0], ["jt-open/eleven-6", -10.5], ["jt-open/eleven-7", -4.1], ["jt-open/eleven-8", -6.6]],
    "shock": [["shock/eleven-1", -9.4], ["shock/eleven-2", -9.5], ["shock/eleven-3", -8.9], ["shock/eleven-4", -9.5], ["shock/eleven-5", -8.1], ["shock/eleven-6", -7.7], ["shock/eleven-7", -7.6], ["shock/eleven-8", -10.0], ["shock/eleven-10", -13.5], ["shock/eleven-11", -8.6]],
    "shock-daze": [["shock-daze/eleven-1", -11.4], ["shock-daze/eleven-2", -9.9], ["shock-daze/eleven-3", -9.8], ["shock-daze/eleven-4", -9.7], ["shock-daze/eleven-5", -9.0], ["shock-daze/eleven-6", -9.4], ["shock-daze/eleven-8", -10.8], ["shock-daze/eleven-10", -12.2], ["shock-daze/eleven-11", -10.5]],
    "wound": [["wound/eleven-4", -9.1], ["wound/eleven-5", -9.5], ["wound/eleven-6", -9.9], ["wound/eleven-7", -7.9], ["wound/eleven-8", -11.8], ["wound/eleven-10", -10.9], ["wound/eleven-11", -10.2]],
    "downtime": [["downtime/eleven-1", -17.8], ["downtime/eleven-4", -20.8]],
    "downtime-good": [["downtime-good/eleven-1", -14.6], ["downtime-good/eleven-2", -18.0], ["downtime-good/eleven-3", -13.8]],
    "downtime-bad": [["downtime-bad/eleven-1", -12.8], ["downtime-bad/eleven-2", -19.1], ["downtime-bad/eleven-3", -11.6], ["downtime-bad/eleven-4", -18.1]],
    "downtime-end": [["downtime-end/eleven-1", -14.3], ["downtime-end/eleven-2", -16.5], ["downtime-end/eleven-3", -18.0], ["downtime-end/eleven-4", -16.4]],
    "downtime-fly": [["downtime-fly/eleven-2", -12.9], ["downtime-fly/eleven-3", -15.9], ["downtime-fly/eleven-4", -16.6], ["downtime-fly/eleven-5", -19.3]],
    "downtime-lit": [["downtime-lit/eleven-1", -17.1], ["downtime-lit/eleven-2", -10.1], ["downtime-lit/eleven-3", -15.9], ["downtime-lit/eleven-4", -13.4]],
    "downtime-slot": [["downtime-slot/eleven-1", -10.7], ["downtime-slot/eleven-2", -11.3], ["downtime-slot/eleven-3", -11.1], ["downtime-slot/eleven-4", -12.5]]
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
