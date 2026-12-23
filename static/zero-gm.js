/* Нулевая сессия, пульт Мастера (templates/zero_gm.html, turntables/zero_flow.py).
   Записки анонимны: сервер присылает слово и место на столе, автора — никогда. */
(function () {
  'use strict';
  const root = document.getElementById('zg');
  if (!root || !window.ZERO_GM) return;
  const body = document.getElementById('zg-body'), foot = document.getElementById('zg-foot'), steps = document.getElementById('zg-steps');
  const dlg = document.getElementById('zg-confirm');
  let state = window.ZERO_GM.state, busy = false, tick = null;
  const OPEN = ['class_open', 'race_open'];
  const WORD = {class: {many: 'Классы', gen: 'классов', next: 'Дальше — расы', rule: 'классы'}, race: {many: 'Расы', gen: 'рас', next: 'Дальше — создание героев', rule: 'расы'}};
  const HERO = {new: 'ещё не начал', started: 'собирает героя', draft: 'собрал, не отправил', rework: 'переделывает', pending: 'ждёт вашего решения', approved: 'согласован'};
  const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
  const btn = (act, text, cls, extra) => `<button type="button" class="btn ${cls || ''}" data-act="${act}"${extra || ''}>${text}</button>`;
  const plural = (n, a, b, c) => (n % 10 === 1 && n % 100 !== 11 ? a : n % 10 >= 2 && n % 10 <= 4 && (n % 100 < 10 || n % 100 >= 20) ? b : c);

  function ask(title, text, yes, danger) {
    return new Promise(resolve => {
      document.getElementById('zg-confirm-t').textContent = title;
      document.getElementById('zg-confirm-p').textContent = text;
      const ok = document.getElementById('zg-confirm-yes');
      ok.textContent = yes;
      ok.className = 'btn' + (danger ? ' btn-danger' : '');
      dlg.returnValue = 'no';
      dlg.addEventListener('close', () => resolve(dlg.returnValue === 'yes'), {once: true});
      dlg.showModal();
    });
  }

  function strip() {
    return state.strip && state.strip.length ? '<div class="zg-strip"><span>Принятые классы</span>' + state.strip.map(s => `<b>${esc(s)}</b>`).join('') + '</div>' : '';
  }

  function ruleNote(kind) {
    const w = WORD[kind].rule;
    return `<p class="muted small zg-rule">${state.forbid ? `В кампании ${w} не повторяются: совпавшие записки решаете вы.` : `В кампании ${w} могут повторяться.`} ` +
      (OPEN.includes(state.phase) ? '' : `<a href="${esc(root.dataset.settings)}">Изменить правило</a> можно, пока чашу не перемешали.`) + '</p>';
  }

  function collect() {
    const k = state.kind, all = state.total > 0 && state.thrown >= state.total;
    return strip() + `<section class="zg-card zg-bowl"><p class="zg-eyebrow">${WORD[k].many}${state.round > 1 ? ' (круг ' + state.round + ')' : ''}</p>` +
      `<p class="zg-count"><b>${state.thrown}</b><span>из ${state.total}</span></p>` +
      `<p class="zg-lead">${all ? 'Все записки в чаше.' : state.thrown ? 'Записки падают в чашу. Что на них — не видно никому.' : 'Чаша пуста: игроки выбирают.'}</p>` +
      `<div class="row zg-actions">${btn('shuffle', 'Перемешать и раскрыть', '', state.thrown ? '' : ' disabled')}</div>` +
      (state.thrown && !all ? '<p class="muted small">Можно не ждать всех: кто не успел бросить записку, создаст героя позже обычным путём.</p>' : '') +
      ruleNote(k) + '</section>';
  }

  function table() {
    const k = state.kind, wait = state.reveal > 0;
    let i = 0;
    const rows = state.rows.map(n => '<div class="zg-row">' + state.slips.slice(i, i += n).map(s => {
      if (s.state === 'empty') return '<div class="zg-slip is-empty"><span class="zg-word">ждём новую записку</span></div>';
      return `<div class="zg-slip${s.state === 'accepted' ? ' is-accepted' : ''}${s.clash ? ' is-clash' : ''}"><span class="zg-word">${esc(s.label)}</span>` +
        (s.state === 'accepted' ? '<span class="zg-seal" aria-label="принята"></span>' : '') +
        '<span class="zg-slip-act">' + (s.state === 'thrown' && !s.clash ? btn('accept', 'Принять', 'btn-small', ` data-pos="${s.pos}"`) : '') +
        btn('return', 'Вернуть', 'btn-small btn-ghost', ` data-pos="${s.pos}"`) + '</span></div>';
    }).join('') + '</div>').join('');
    const groups = state.groups.map(g => `<div class="zg-group" role="group" aria-label="Совпадение: ${esc(g.label)}"><p><b>Совпали: ${esc(g.label)} × ${g.pos.length}.</b> ` +
      `В кампании ${WORD[k].rule} не повторяются — решите, как быть.</p><div class="row">` +
      btn('reroll', 'Перебросить', 'btn-ghost', ` data-value="${esc(g.value)}" title="Весь круг выбирает заново, все игроки"`) +
      btn('lot', 'Жребий', 'btn-ghost', ` data-value="${esc(g.value)}" data-label="${esc(g.label)}" title="Одна записка получает печать, остальные сгорают"`) +
      btn('force', 'Принять всё равно', 'btn-danger', ` data-value="${esc(g.value)}" data-label="${esc(g.label)}"`) + '</div></div>').join('');
    const loose = state.slips.some(s => s.state === 'thrown' && !s.clash);
    return strip() + `<section class="zg-card${wait ? ' is-wait' : ''}"><p class="zg-eyebrow">${WORD[k].many} на столе</p>` +
      (wait ? `<p class="zg-reveal" id="zg-reveal">Записки раскрываются на экране… <b>${Math.ceil(state.reveal)}</b> с</p>` : '') +
      `<div class="zg-table">${rows}</div>${groups}` +
      (state.fold ? fold() : state.waiting ? `<p class="zg-wait">Ждём ${state.waiting} ${plural(state.waiting, 'новую записку', 'новые записки', 'новых записок')}: автор выбирает заново.</p>` : '') +
      `<div class="row zg-actions">${loose ? btn('accept_all', 'Принять все') : ''}${state.can_next ? btn('next', WORD[k].next) : ''}</div>` + ruleNote(k) + '</section>';
  }

  // складывают все за столом: новые записки лягут, когда сложат все; кто именно ещё не сложил — не видно и Мастеру
  function fold() {
    const f = state.fold;
    return `<p class="zg-wait">Все складывают записки заново: сложили <b>${f.done}</b> из ${f.total}. Новые записки лягут на стол, когда сложат все.</p>` +
      (f.ready && f.done < f.total ? `<div class="row">${btn('land', 'Не ждать: выложить ' + (f.ready > 1 ? 'новые записки' : 'новую записку'), 'btn-ghost btn-small')}</div>` : '');
  }

  // герой собран на другом уровне: Мастер сменил стартовый, когда лист уже был готов
  function gapOf(h) {
    const g = h.gap;
    if (!g) return '';
    return `<em class="zg-gap">${g.level} ур., старт ${g.start}</em>` + (g.up ? '<span class="zg-up">игрок повышает</span>'
      : g.kind === 'low' ? `<button type="button" class="btn btn-small" data-gap="up" data-to="${esc(g.to)}">Поднять до ${g.start}</button>`
      : `<button type="button" class="btn btn-small btn-ghost" data-gap="down" data-to="${esc(g.to)}" data-start="${g.start}" data-name="${esc(h.name)}">Понизить до ${g.start}</button>`);
  }

  function room() {
    const list = (state.heroes || []).map(h => `<li class="zg-hero st-${h.state}"><b>${esc(h.player)}</b><span>${esc(HERO[h.state] || h.state)}` +
      `${h.name ? ' (' + esc(h.name) + ')' : ''}</span>${gapOf(h)}${h.url ? `<a class="btn btn-small btn-ghost" href="${esc(h.url)}">Открыть</a>` : ''}</li>`).join('');
    return strip() + `<section class="zg-card"><p class="zg-eyebrow">${state.phase === 'cards' ? 'Отряд представляется' : 'Игроки создают героев'}</p>` +
      '<p class="zg-lead">Класс и раса вписаны из записок: изменить их в листе можете только вы.</p>' +
      (list ? `<ul class="zg-heroes">${list}</ul>` : '<p class="muted">Записок не было — героев создают обычным путём.</p>') +
      (state.mystery ? '<p class="muted small">Новые герои — загадка: остальные игроки увидят «?», пока вы не покажете героя столу.</p>' : '') + '</section>';
  }

  /* Стартовый уровень — одно число с настройками кампании. Пишется сам, через миг после последнего нажатия; пока Мастер
     крутит число, опрос его не перебивает. */
  const lvBox = document.getElementById('zg-level'), lvIn = document.getElementById('zg-lv'), lvText = document.getElementById('zg-level-t');
  let lvTimer = 0;
  function level() {
    lvBox.hidden = state.phase === 'done';
    if (!lvTimer && document.activeElement !== lvIn) lvIn.value = state.level;
    lvText.textContent = state.phase === 'none' || state.kind ? 'Игроки увидят его до выбора класса.'
      : 'У тех, кто ещё собирает героя, уровень сменится сразу. Готовых героев поднимете из списка.';
  }
  function setLevel(n, wait) {
    clearTimeout(lvTimer);
    lvTimer = setTimeout(function push() {
      if (busy) { lvTimer = setTimeout(push, 200); return; }
      lvTimer = 0;
      if (n !== state.level) send({action: 'level', level: n}); else level();
    }, wait);
  }
  lvBox.addEventListener('click', e => {
    const b = e.target.closest('[data-lv-step]');
    if (!b) return;
    lvIn.value = Math.max(1, Math.min(20, (+lvIn.value || state.level) + +b.dataset.lvStep));
    setLevel(+lvIn.value, 600);
  });
  lvIn.addEventListener('input', () => { const n = +lvIn.value; if (Number.isInteger(n) && n >= 1 && n <= 20) setLevel(n, 900); });
  lvIn.addEventListener('change', () => { const n = Math.max(1, Math.min(20, Math.round(+lvIn.value) || state.level)); lvIn.value = n; setLevel(n, 0); });

  function render() {
    const p = state.phase, k = state.kind;
    level();
    steps.querySelectorAll('li').forEach(li => {
      const order = ['class', 'race', 'room', 'cards'], cur = k || (p === 'cards' ? 'cards' : p === 'room' ? 'room' : '');
      li.classList.toggle('on', li.dataset.step === cur);
      li.classList.toggle('past', p === 'done' || (cur && order.indexOf(li.dataset.step) < order.indexOf(cur)));
    });
    if (p === 'none') {
      body.innerHTML = '<section class="zg-card"><p class="zg-eyebrow">Ещё не начата</p><p class="zg-lead">Игроки тайно выберут классы, потом расы, а затем создадут героев. ' +
        'Записки откроются сами после ритуала сбора или когда вы начнёте пролог — либо этой кнопкой.</p>' +
        `<p class="muted small">Игроков в кампании: ${state.members}.${window.ZERO_GM.prologue ? '' : ' В настройках кампании пролог сейчас выключен.'} ` +
        `<a href="${esc(root.dataset.settings)}">Настройки нулевой сессии</a></p><div class="row zg-actions">${btn('start', 'Открыть записки')}</div></section>`;
      foot.innerHTML = '';
    } else if (p === 'done') {
      body.innerHTML = '<section class="zg-card"><p class="zg-eyebrow">Окончена</p><p class="zg-lead">Нулевая сессия позади: игроки на обычном сайте.</p>' +
        `<div class="row zg-actions">${btn('start', 'Провести заново', 'btn-ghost')}</div></section>`;
      foot.innerHTML = '';
    } else {
      body.innerHTML = OPEN.includes(p) ? table() : k ? collect() : room();
      foot.innerHTML = btn('finish', 'Завершить нулевую сессию', 'btn-ghost btn-small') + btn('reset', 'Начать её заново', 'btn-danger-ghost btn-small');
    }
    clearInterval(tick);
    if (state.reveal > 0) {       // обратный отсчёт раскрытия: кнопки оживут, когда экран покажет все записки
      const until = Date.now() + state.reveal * 1000;
      tick = setInterval(() => {
        const left = (until - Date.now()) / 1000, el = document.querySelector('#zg-reveal b');
        if (left <= 0) { clearInterval(tick); poll(true); } else if (el) el.textContent = Math.ceil(left);
      }, 250);
    }
  }

  async function send(data) {
    if (busy) return;
    busy = true;
    try {
      const r = await fetch(root.dataset.act, {method: 'POST', body: new URLSearchParams(Object.assign({csrf_token: (window.LIVE || {}).csrf || ''}, data)),
        headers: {'X-Requested-With': 'fetch'}});
      const j = await r.json().catch(() => ({error: 'Не удалось выполнить.'}));
      if (!r.ok || j.error) { if (window.Toast) Toast.error(j.error || 'Не удалось выполнить.'); busy = false; return poll(true); }
      state = j;
      render();
    } catch (e) { if (window.Toast) Toast.error('Нет связи с сайтом. Попробуйте ещё раз.'); }
    busy = false;
  }

  async function poll(force) {
    if (busy || (document.hidden && !force) || dlg.open) return;
    try {
      const r = await fetch(root.dataset.state, {headers: {'X-Requested-With': 'fetch'}});
      if (!r.ok) return;
      const j = await r.json();
      const moved = j.rev !== state.rev || j.phase !== state.phase || j.level !== state.level || (state.reveal > 0) !== (j.reveal > 0) ||
        JSON.stringify(j.heroes || null) !== JSON.stringify(state.heroes || null);
      if (force || moved) { state = j; render(); }
    } catch (e) { /* связь вернётся — перечитаем */ }
  }

  root.addEventListener('click', async e => {
    const g = e.target.closest('button[data-gap]');
    if (g) {
      if (g.dataset.gap === 'down' && !(await ask(`Понизить до ${g.dataset.start} уровня?`, `${g.dataset.name}: хиты, умения и ячейки пересчитаются. Лишние заклинания, черты и выборы ` +
        'сайт перечислит в проверке листа, прежний лист останется в истории.', 'Понизить'))) return;
      g.disabled = true;
      try {
        const r = await fetch(g.dataset.to, {method: 'POST', body: new URLSearchParams({csrf_token: (window.LIVE || {}).csrf || '', action: g.dataset.gap}), headers: {'X-Requested-With': 'fetch'}});
        const j = await r.json().catch(() => ({error: 'Не удалось выполнить.'}));
        if (window.Toast) { if (j.error) Toast.error(j.error); else if (g.dataset.gap === 'up') Toast.ok('Игроку открылось повышение.'); }
      } catch (err) { if (window.Toast) Toast.error('Нет связи с сайтом. Попробуйте ещё раз.'); }
      return poll(true);
    }
    const b = e.target.closest('button[data-act]');
    if (!b || b.disabled) return;
    const act = b.dataset.act, d = b.dataset, k = state.kind, w = k ? WORD[k].rule : '';
    if (act === 'shuffle' && state.thrown < state.total &&
        !(await ask('Бросили не все', `В чаше ${state.thrown} из ${state.total}. Кто не успел, создаст героя позже обычным путём.`, 'Перемешать'))) return;
    if (act === 'reroll' && !(await ask('Перебросить круг?', 'Выбирать заново будут все игроки, а не только совпавшие: иначе стало бы видно, кто совпал. Каждый сам решит, уступить или настоять на своём.', 'Перебросить'))) return;
    if (act === 'lot' && !(await ask(`Жребий: ${d.label}`, 'Одна из совпавших записок получит печать, остальные сгорят. Их авторы выберут заново — занятое будет для них серым, а все остальные сложат свои записки ещё раз: так не видно, кто выбирает.', 'Бросить жребий'))) return;
    if (act === 'force' && !(await ask('Принять всё равно?', `В правилах кампании ${w} не повторяются. Принять совпавшие записки «${d.label}» вопреки правилу?`, 'Принять всё равно', true))) return;
    if (act === 'land' && !(await ask('Не ждать остальных?', 'Готовые записки лягут на стол сейчас. Если место на столе ещё пустует, складывать будут снова все.', 'Выложить'))) return;
    if (act === 'finish' && !(await ask('Завершить нулевую сессию?', 'Игроки вернутся на обычный сайт. Кто не успел создать героя, создаст его обычным путём.', 'Завершить'))) return;
    if (act === 'reset' && !(await ask('Начать заново?', 'Все записки будут выброшены, чаша опустеет. Уже созданные герои останутся.', 'Начать заново', true))) return;
    if (act === 'start' && state.phase === 'done' && !(await ask('Провести заново?', 'Откроется новая чаша: игроки снова бросят записки.', 'Открыть записки'))) return;
    send({action: act, pos: d.pos || '', value: d.value || ''});
  });

  render();
  setInterval(poll, 1500);
  document.addEventListener('visibilitychange', () => { if (!document.hidden) poll(true); });
})();
