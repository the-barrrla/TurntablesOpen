(() => {
  const steps = ['Знакомится с миром', 'Создаёт героя', 'Сражается', 'Делит добычу', 'Пишет в журнал', 'Готов'];
  let scene, root, runId;

  function close() {
    scene?.destroy();
    root?.remove();
    scene = null;
  }

  function open(state) {
    close();
    root = document.createElement('div');
    root.style.cssText = 'position:fixed;inset:0;z-index:980;width:100%;height:100%';
    document.body.append(root);
    runId = state.id;
    // знак, начерченный Мастером, приходит вместе с состоянием сбора
    if (state.sign_def && typeof RitualSigns !== 'undefined') { try { RitualSigns.add(state.sign_def); } catch { /* останется первый знак */ } }
    scene = new RitualScene(root, {
      players: state.players.map(({id, name}) => ({id, name})),
      title: (state.title || '').toUpperCase(), steps, segments: 8, trail: state.trail, sign: state.sign,
      intro: state.intro, room: state.room      // заставку и комнату ожидания выбирает Мастер, каждую отдельно
    });
    // Экран открыли или перезагрузили посреди сбора: сцена встаёт туда, где сбор сейчас по часам сервера, —
    // в нужную секунду финала, а не сразу к знамёнам.
    scene.restore({players: state.players.map(p => ({
      id: p.id, name: p.name, gender: p.gender, joined: p.joined, ready: false, step: p.chapter
    })), finaleElapsed: state.phase === 'finale' ? state.elapsed * 1000 : undefined});
    scene.setSound(true).catch(() => {});
    scene.setMusic(true);
  }

  async function poll() {
    try {
      const response = await fetch('/ritual/state');
      if (!response.ok) return;
      const state = await response.json();
      if (['done','draft'].includes(state.phase)) {
        if (scene && scene.phase !== 'departing') close();
        return;
      }
      if (!scene || runId !== state.id) open(state);
      for (const p of [...state.players].sort((a,b) => a.joined-b.joined)) {
        const ready = p.ready && !(state.hold && state.players.every(other => other.ready));
        const step = ready ? 'Готов' : p.chapter;
        const previous = scene.players.find(other => other.id === p.id);
        // что игрок делает сейчас: подпись, значок, настроение знамени и доля пройденного обучения
        const mood = p.mood || '', icon = p.icon || '', progress = typeof p.progress === 'number' ? p.progress : undefined;
        if (previous.name !== p.name || (previous.gender || '') !== (p.gender || '') || previous.step !== step || previous.ready !== ready ||
            (previous.mood || '') !== mood || previous.progress !== progress) {
          scene.updatePlayer(p.id, {name:p.name, gender: p.gender, step, ready, icon, mood, progress});
        }
        if (p.joined && !scene.accepted.has(p.id)) scene.join(p.id);
      }
      if (state.phase === 'finale') scene.syncFinale(state.elapsed * 1000);
      if (state.phase === 'learn' || state.phase === 'leaving') scene.syncTutorial();
    } finally {
      setTimeout(poll, 1200);
    }
  }
  poll();
})();
