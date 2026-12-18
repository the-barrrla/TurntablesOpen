/* Нулевая сессия на телевизоре: комната создания героев. Та же сцена, что комната ожидания ритуала (static/ritual.js),
   но без сбора: у каждого игрока своё место, деления — этапы пути героя, «готов» — герой согласован Мастером.
   Согласованы все — комната играет свой финал и гаснет. Состояние приходит в общем опросе телевизора
   (/tv/state → zero, фазы room и cards, turntables/zero_flow.py → room_state); зовёт static/zero-tv.js.
   Материалы Мастера и заставки ложатся поверх комнаты (слои — static/zero-scene.css); пока у материала идёт свой звук,
   комната притихает (событие media:hold от static/music.js). */
(() => {
  'use strict';
  const FADE = 900;
  const LOUD = .8, HUSH = .14;          // громкость сцены: обычная (как в static/ritual.js) и под звук материала
  let scene = null, box = null, key = '', over = false, hushed = false;

  function hush() {
    const v = scene && scene.voice;
    if (!v || !v.master || !v.ctx) return;
    v.master.gain.setTargetAtTime(hushed ? HUSH : LOUD, v.ctx.currentTime, hushed ? .15 : .5);
  }
  document.addEventListener('media:hold', e => { hushed = !!(e.detail && e.detail.on); hush(); });

  // Состав комнаты: сменился (или согласованного вернули на переделку) — сцена собирается заново.
  const roster = state => [state.room, state.sign_id, state.title, state.divisions, ...state.players.map(p => p.id + ':' + p.name)].join('|');
  const seat = (p, divisions) => ({name: p.name, gender: p.gender, step: p.step, icon: p.icon, progress: p.done / divisions, ready: p.ready});

  function close(now) {
    if (!box) return;
    const gone = scene, wrap = box;
    scene = box = null;
    key = '';
    wrap.classList.add('is-gone');
    setTimeout(() => { gone.destroy(); wrap.remove(); }, now ? 0 : FADE);
  }

  function open(state) {
    box = document.createElement('div');
    box.className = 'zero-tv zero-room';
    const root = document.createElement('div');
    root.className = 'zero-room-scene';
    box.append(root);
    document.body.append(box);
    // знак, начерченный Мастером, приходит вместе с состоянием комнаты
    if (state.sign_def && typeof RitualSigns !== 'undefined') { try { RitualSigns.add(state.sign_def); } catch { /* останется первый знак */ } }
    const wrap = box;
    scene = new RitualScene(root, {
      players: state.players.map(p => ({id: p.id, name: p.name})), title: (state.title || '').toUpperCase(),
      segments: state.divisions, sign: state.sign_id, room: state.room, roomOnly: true, finish: 'Герои созданы',
      onComplete: () => { if (box === wrap) { over = true; close(); } }       // отряд ушёл — комната гаснет
    });
    for (const p of state.players) scene.updatePlayer(p.id, seat(p, state.divisions), true);
    scene.openRoom();
    scene.setSound(true).catch(() => {});
    hush();                                   // комнату открыли, когда материал уже звучит
    key = roster(state);
  }

  window.ZeroRoom = {
    shows(state) { return !!(state && (state.phase === 'room' || state.phase === 'cards') && state.players && state.players.length); },

    /** Показать комнату. Возвращает true, пока она на экране. */
    update(state) {
      if (!window.RitualScene || !this.shows(state)) { over = false; close(); return false; }
      if (over) return false;                                   // финал уже сыгран: экран свободен для карточек отряда
      if (scene && (key !== roster(state) || state.players.some(p => !p.ready && scene.players.find(q => q.id === p.id).ready))) close(true);
      if (!scene) {
        // экран открыли, когда финал комнаты уже идёт: с середины его не начать
        if (state.phase === 'cards' && state.since > 1500) { over = true; return false; }
        open(state);
        return true;
      }
      for (const p of state.players) {
        const now = scene.players.find(q => q.id === p.id), next = seat(p, state.divisions);
        if (now.name !== next.name || (now.gender || '') !== (next.gender || '') || now.step !== next.step || (now.icon || '') !== next.icon ||
            now.progress !== next.progress || now.ready !== next.ready) scene.updatePlayer(p.id, next);
      }
      return true;
    }
  };
})();
