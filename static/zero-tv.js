/* Нулевая сессия на телевизоре: сцена записок (static/zero-scene.js), за ней комната создания героев
   (static/zero-room.js). Состояние приходит в общем опросе телевизора (/tv/state → zero); вызывается из static/tv.js.
   Переход: записки сворачиваются в знак кампании, и из его света раскрывается комната — она заранее встаёт под сценой. */
(() => {
  'use strict';
  let scene = null, box = null, finale = false;

  function close() {
    finale = false;
    if (!scene) return;
    const gone = scene, wrap = box;
    scene = box = null;
    gone.leave().then(() => { gone.destroy(); wrap.remove(); });
  }

  window.ZeroTV = {
    /** Показать, что сейчас происходит в нулевой сессии. Возвращает true, пока сцена на экране (заставка простоя не нужна). */
    update(state) {
      const toRoom = !!window.ZeroRoom && ZeroRoom.shows(state);
      if (scene && toRoom && !finale && scene.canFinale()) {         // со стола рас — в знак, из его света — комната
        const mine = scene;
        finale = true;
        ZeroRoom.update(state, box);
        mine.finale(() => ZeroRoom.release()).then(() => { if (scene === mine) close(); });
        return true;
      }
      const room = !!window.ZeroRoom && ZeroRoom.update(state, finale ? box : null);      // иначе комната проявляется поверх уходящих записок
      if (finale && toRoom) return true;
      if (finale) close();                                          // Мастер вернул стол посреди перехода: сцена начинается заново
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
