/* Нулевая сессия на телевизоре: сцена записок (static/zero-scene.js), за ней комната создания героев
   (static/zero-room.js). Состояние приходит в общем опросе телевизора (/tv/state → zero); вызывается из static/tv.js. */
(() => {
  'use strict';
  let scene = null, box = null;

  function close() {
    if (!scene) return;
    const gone = scene, wrap = box;
    scene = box = null;
    gone.leave().then(() => { gone.destroy(); wrap.remove(); });
  }

  window.ZeroTV = {
    /** Показать, что сейчас происходит в нулевой сессии. Возвращает true, пока сцена на экране (заставка простоя не нужна). */
    update(state) {
      const room = !!window.ZeroRoom && ZeroRoom.update(state);       // комната открывается поверх уходящих записок
      if (!window.ZeroScene || !ZeroScene.shows(state)) { close(); return room; }
      if (!scene) {
        box = document.createElement('div');
        box.className = 'zero-tv';
        const root = document.createElement('div');
        box.append(root);
        document.body.append(box);
        scene = new ZeroScene(root);
      }
      scene.update(state);
      return true;
    }
  };
})();
