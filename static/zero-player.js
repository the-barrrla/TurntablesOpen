/* Нулевая сессия, страница игрока (templates/zero_player.html, turntables/zero_flow.py).

   Экраны: плюс «Создать героя» → выбор записки → «Записка в чаше» → (записки на столе) → герой.
   Когда записки раскрыты, у всех игроков один и тот же экран — сетка выбора: ждёт человек или выбирает заново,
   со стороны не отличить. Что именно произошло с его запиской, говорит одна строка наверху. Когда на столе пустует
   место (жребий, возврат), все складывают записку заново: у кого выбор остался — свою же, той же кнопкой.
   «Подробнее» в нижней полосе (и «Листать классы» в чаше) открывает окно с записью справочника — static/zero-read.js. */
(function () {
  'use strict';
  const root = document.getElementById('zp');
  if (!root || !window.ZERO) return;
  const stage = document.getElementById('zp-stage'), live = document.getElementById('zp-live');
  const OPT = window.ZERO.options;
  const KIND = {class: {n: 'первая', word: 'класс', many: 'классы', ask: 'Кем вы будете?', pick: 'Выберите класс'},
                race: {n: 'вторая', word: 'раса', many: 'расы', ask: 'Из какого вы народа?', pick: 'Выберите расу'}};
  const OPEN = ['class_open', 'race_open'];
  let state = window.ZERO.state, sel = {value: '', sub: ''}, ART = {}, view = '', busy = false;
  let entered = false, justFolded = false;      // записка только что сложена: сгиб играет один раз, не при каждом опросе
  try { entered = sessionStorage.getItem('zero-entered') === location.pathname; } catch (e) { /* без памяти вкладки */ }

  const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
  const maskOf = id => 'mk-' + ([...String(id)].reduce((a, c) => a * 31 + c.charCodeAt(0), 7) % 48);
  const art = (it, kind) => {
    const a = (ART[kind === 'class' ? 'classes' : 'races'] || {})[it.id];
    const img = a && a.url ? `<img src="${esc(a.url)}" alt="" loading="lazy" style="transform: translate(${+a.x || 0}%, ${+a.y || 0}%) scale(${+a.s || 1})" onerror="this.remove()">` : '';
    return `<span class="pk-art ${maskOf(it.id)}" aria-hidden="true"><b>${esc(it.name.charAt(0))}</b>${img}</span>`;
  };
  const item = (kind, id) => OPT[kind].find(o => o.id === id);
  const labelOf = (kind, value, sub) => {
    const it = item(kind, value);
    if (!it) return '';
    const s = (it.subs || []).find(x => x.id === sub);
    return s ? `${it.name} (${s.short})` : it.name;
  };
  const say = text => { if (live.textContent !== text) live.textContent = text; };
  const ic = name => (window.ic ? window.ic(name) : '');

  // ---------- части экранов ----------
  const PLUS = '<svg class="zp-plus-art" viewBox="0 0 240 240" aria-hidden="true"><circle class="zp-ring-out" cx="120" cy="120" r="112"/>' +
    '<circle class="zp-ring" cx="120" cy="120" r="98"/><g class="zp-ticks">' +
    [0, 90, 180, 270].map(a => `<path d="M120 4v14" transform="rotate(${a} 120 120)"/>`).join('') +
    [45, 135, 225, 315].map(a => `<circle cx="120" cy="11" r="2.2" transform="rotate(${a} 120 120)"/>`).join('') +
    '</g><path class="zp-cross" d="M120 72v96M72 120h96"/></svg>';
  const BOWL = '<svg class="zp-bowl-art" viewBox="0 0 260 220" aria-hidden="true">' +
    '<ellipse class="zp-bowl-in" cx="130" cy="118" rx="96" ry="20"/>' +
    '<g class="zp-fall"><path class="zp-paper" d="M112 20l40 8-6 34-40-8z"/><path class="zp-fold" d="M109 37l40 8"/></g>' +
    '<path class="zp-bowl-body" d="M34 118c2 46 40 76 96 76s94-30 96-76c-22 16-60 22-96 22s-74-6-96-22z"/>' +
    '<path class="zp-bowl-foot" d="M96 196h68"/></svg>';
  const seals = () => {
    const got = ['class', 'race'].filter(k => state.sealed && state.sealed[k]);
    return got.length ? '<div class="zp-seals">' + got.map(k => `<span class="zp-seal"><small>${KIND[k].word}</small>${esc(state.sealed[k].label)}</span>`).join('') + '</div>' : '';
  };
  const words = () => ZeroWords.of(state);         // куда бросают записку: чаша, мимик, колодец звёзд, костёр, вороны
  const count = () => state.total ? `<p class="zp-count">${ZeroWords.count(state)}</p>` : '';

  function plus(title, note, href) {
    const tag = href ? 'a' : 'button', attr = href ? `href="${esc(href)}"` : 'type="button" data-act="enter"';
    return `<${tag} class="zp-plus" ${attr}>${PLUS}<span class="zp-plus-t">${esc(title)}</span></${tag}>` + (note ? `<p class="zp-note">${esc(note)}</p>` : '');
  }

  function statusLine() {
    const me = state.me || {}, open = OPEN.includes(state.phase), f = state.fold;
    if (open && f) {
      if (me.folded) return `Записка сложена. Ждём остальных: сложили ${f.done} из ${f.total}.`;
      return {accepted: 'Ваш выбор сохранён. Сложите записку ещё раз — так никто не поймёт, кто выбирает заново.',
              burnt: 'Ваш выбор достался другому. Выберите заново и сложите записку.',
              returned: 'Мастер вернул записку. Выберите другое и сложите записку.'}[me.state] || 'Все складывают записки заново. Сложите свою — выбор останется прежним.';
    }
    if (open) return {thrown: 'Записки на столе. Решает Мастер.', accepted: 'Ваш выбор сохранён. Ждём остальных.',
                      burnt: 'Ваш выбор достался другому. Выберите заново.', returned: 'Мастер вернул записку. Выберите другое.'}[me.state] || '';
    if (state.round > 1) return 'Новый круг: выберите заново или оставьте как было.';
    return KIND[state.kind].ask;
  }

  // мягкий перенос в длинных словах («Изобре-татель»): браузер на Windows сам русские слова не переносит,
  // и на узкой плитке телефона слово рвалось на «Изобретател-ь». Место — граница слога ближе к середине
  const VOW = /[аеёиоуыэюяАЕЁИОУЫЭЮЯ]/;
  const soft = s => s.replace(/[А-Яа-яЁё]{9,}/g, w => {
    const m = w.length >> 1, v = i => VOW.test(w[i]), ok = i => i >= 3 && i <= w.length - 3 && !v(i) && !/[ьъй]/.test(w[i]);
    for (let d = 0; d < m - 2; d++) {
      const at = [m - d, m + d].filter(ok);
      // лучше между двумя согласными («Вол-шебник»), иначе после гласной («Изобре-татель»)
      const i = at.find(i => !v(i - 1) && v(i - 2) && v(i + 1)) ?? at.find(i => v(i - 1));
      if (i !== undefined) return w.slice(0, i) + '\u00ad' + w.slice(i);
    }
    return w;
  });

  function grid(kind, active) {
    const blocked = (state.me && state.me.blocked) || {};
    let group = null;
    return '<div class="zp-grid zp-grid-' + kind + '" role="listbox" aria-label="' + KIND[kind].pick + '">' + OPT[kind].map(it => {
      const why = blocked[it.id], on = sel.value === it.id;
      const head = it.group && it.group !== group ? `<h3 class="zp-group">${esc(it.group)}</h3>` : '';
      group = it.group || group;
      return head + `<button type="button" class="zp-tile${on ? ' on' : ''}${why ? ' off' : ''}" role="option" aria-selected="${on}" data-id="${esc(it.id)}"` +
        `${why || !active ? ' aria-disabled="true"' : ''}>${art(it, kind)}<span class="zp-tile-n">${soft(esc(it.name))}</span>` +
        (why ? `<em class="zp-why">${esc(why)}</em>` : '') + '</button>';
    }).join('') + '</div>';
  }

  function bar(kind, active) {
    const it = item(kind, sel.value), subs = it ? it.subs || [] : [], me = state.me || {}, fold = !!state.fold;
    const ready = it && (!subs.length || subs.some(s => s.id === sel.sub));
    // описание выбранного — кнопка в окно «Подробнее»; пока ничего не выбрано — «Листать классы»
    const about = it ? `<button type="button" class="zp-about" data-act="read"><span class="zp-about-h"><b>${esc(it.name)}</b>` +
        `${it.meta ? `<small>${esc(it.meta)}</small>` : ''}<span class="zp-more">Подробнее${ic('u-chev-r')}</span></span>` +
        `<span class="zp-about-t">${esc(it.desc)}</span></button>`
      : `<div class="zp-about zp-about-empty"><span>${KIND[kind].pick}: нажмите на плитку.</span>` +
        `<button type="button" class="linkbtn zp-more" data-act="read">Листать ${KIND[kind].many}${ic('u-chev-r')}</button></div>`;
    const chips = subs.length ? `<div class="zp-subs" role="radiogroup" aria-label="${esc(it.sub_title)}"><span class="zp-subs-t">${esc(it.sub_title)}</span>` +
      subs.map(s => `<button type="button" class="zp-sub${s.id === sel.sub ? ' on' : ''}" role="radio" aria-checked="${s.id === sel.sub}" data-sub="${esc(s.id)}"${active ? '' : ' aria-disabled="true"'}>${esc(s.name)}</button>`).join('') + '</div>' : '';
    const slip = `<span class="zp-slip${ready ? '' : ' empty'}${me.folded ? ' is-folded' + (justFolded ? ' is-folding' : '') : ''}">${ready ? esc(labelOf(kind, sel.value, sel.sub)) : 'Записка пуста'}</span>`;
    // складывают все: выбирающий заново и тот, у кого выбор остался, жмут одну и ту же кнопку
    const btn = active ? `<button type="button" class="btn zp-throw" data-act="throw"${ready ? '' : ' aria-disabled="true"'}>${fold ? 'Сложить записку' : words().do}</button>`
      : me.fold ? '<button type="button" class="btn zp-throw" data-act="fold">Сложить записку</button>'
      : me.folded ? '<button type="button" class="btn zp-throw" data-act="folded" aria-disabled="true">Записка сложена</button>'
      : '<button type="button" class="btn zp-throw" data-act="still">Записка на столе</button>';
    return `<div class="zp-bar">${about}${chips}<div class="zp-bar-row">${slip}${btn}</div></div>`;
  }

  function picker(kind, active) {
    return `<section class="zp-pick"><p class="zp-step">Записка ${KIND[kind].n}: ${KIND[kind].word}</p>` +
      `<p class="zp-status">${esc(statusLine())}</p>${seals()}${grid(kind, active)}${bar(kind, active)}</section>`;
  }

  function heroView() {
    const h = state.hero || {state: 'new'}, late = state.kind && !state.plays;
    const head = seals();
    if (h.state === 'new') return head + plus('Создать героя', late ? 'Жеребьёвка идёт без вас: героя вы создаёте обычным путём.'
      : state.sealed && state.sealed.class ? 'Класс и раса уже вписаны из записок. Изменить их может только Мастер.' : '', h.url);
    if (h.state === 'started') return head + plus('Продолжить героя', h.name ? `Черновик «${h.name}» ждёт вас.` : 'Черновик ждёт вас.', h.url);
    const card = (cls, title, text, link, linkText) => `<div class="zp-hero ${cls}"><span class="zp-hero-mark" aria-hidden="true"></span>` +
      `<h2>${esc(h.name)}</h2><p class="zp-hero-t">${esc(title)}</p>${text ? `<p class="zp-note">${esc(text)}</p>` : ''}` +
      (link ? `<a class="btn" href="${esc(link)}">${esc(linkText)}</a>` : '') + '</div>';
    if (h.gap && h.gap.up) return head + card('is-draft', `Повышение до ${h.gap.start} уровня`, `Сейчас ${h.gap.level} уровень. Уровни проходят по одному.`, h.gap.up, `Повысить: ${h.gap.level} → ${h.gap.level + 1}`);
    if (h.gap && h.state !== 'approved') return head + card('is-rework', `Уровень героя ${h.gap.level}, старт кампании ${h.gap.start}`, h.gap.kind === 'low' ? 'Повысьте героя на его листе или оставьте решить Мастеру.'
      : 'Понизьте героя на его листе или оставьте решить Мастеру.', h.url, 'Открыть героя');
    if (h.state === 'draft') return head + card('is-draft', 'Герой собран', 'Проверьте лист и отправьте героя Мастеру.', h.url, 'Открыть героя');
    if (h.state === 'rework') return head + card('is-rework', 'Мастер вернул на переделку', h.note || 'Поправьте героя и отправьте снова.', h.edit, 'Поправить героя');
    if (h.state === 'pending') return head + card('is-pending', 'Ждёт Мастера', 'Мастер читает ваш лист.', h.url, 'Посмотреть лист');
    return head + card('is-approved', 'Согласован, ждём остальных', '', h.url, 'Посмотреть лист');
  }

  // ---------- что показывать ----------
  function screen() {
    const me = state.me;
    if (state.phase === 'cards') return ['cards', '<div class="zp-hero is-approved"><span class="zp-hero-mark" aria-hidden="true"></span><h2>Отряд собран</h2><p class="zp-hero-t">Смотрите на экран</p></div>'];
    if (!state.kind || !state.plays) return ['hero', heroView()];
    if (!state.turn) return ['wait', seals() + '<div class="zp-hero is-pending"><span class="zp-hero-mark" aria-hidden="true"></span><h2>Записки на столе</h2>' +
      '<p class="zp-note">Этот круг идёт без вашей записки: расу вы выберете сами, когда откроется создание героя.</p>' +
      `<button type="button" class="btn btn-ghost zp-read-open" data-act="read">${ic('u-book')}Листать ${KIND[state.kind].many}</button></div>`];
    const kind = state.kind;
    if (OPEN.includes(state.phase)) return ['table', picker(kind, me.need)];
    if (me.state === 'thrown') return ['bowl', seals() + `<div class="zp-bowl">${ZeroWords.small(state) || BOWL}<h2>${words().in}</h2><p class="zp-mine">${esc(me.label)}</p>${count()}` +
      '<p class="zp-links"><button type="button" class="linkbtn zp-take" data-act="take">Достать и переписать</button>' +
      `<button type="button" class="linkbtn zp-take" data-act="read">Листать ${KIND[kind].many}</button></p></div>`];
    if (kind === 'class' && state.round === 1 && me.state === 'none' && !entered) return ['plus', plus('Создать героя', 'Начнём с записки: кем вы будете.')];
    return ['pick', picker(kind, true)];
  }

  // с какого уровня начинают герои: наверху на всех экранах, до выбора класса тоже
  const lv = document.getElementById('zp-level');
  function level(was) {
    lv.innerHTML = state.level ? `Герои начинают с <b>${state.level}</b> уровня` : '';
    if (was && state.level && was !== state.level && window.Toast) Toast.ok(`Мастер сменил стартовый уровень: ${was} → ${state.level}.`);
  }

  function render(keepScroll) {
    const [name, html] = screen();
    stage.innerHTML = html;
    stage.dataset.view = name;
    if (name !== view || !keepScroll) {
      stage.classList.remove('zp-in'); void stage.offsetWidth; stage.classList.add('zp-in');
      window.scrollTo(0, 0);
    }
    view = name;
    justFolded = false;
    say(name === 'bowl' ? `${words().in}. ${words().count} ${state.thrown} из ${state.total}.` : name === 'table' || name === 'pick' ? statusLine() : '');
  }

  // выбор на экране следует за записью на сервере: своя записка подставляется, чужой запрет — снимает выбор
  function syncSel(force) {
    const me = state.me;
    if (!me) { sel = {value: '', sub: ''}; return; }
    const blocked = me.blocked || {};
    if (force || !sel.value) sel = me.value && !blocked[me.value] && !(me.need && OPEN.includes(state.phase)) ? {value: me.value, sub: me.sub} : {value: '', sub: ''};
    if (sel.value && blocked[sel.value]) sel = {value: '', sub: ''};
  }

  function apply(next) {
    const before = state, kindChanged = !state || next.kind !== state.kind || next.phase !== state.phase || next.round !== state.round;
    const mine = next.me && before.me && next.me.state !== before.me.state;
    justFolded = !!(next.me && next.me.folded && !(before.me && before.me.folded));
    state = next;
    if (state.phase === 'done') { location.replace(root.dataset.home); return; }
    syncSel(kindChanged || mine);
    level(before && before.level);
    render(!kindChanged);
    if (window.ZeroRead) ZeroRead.refresh();
  }

  // окно «Подробнее» (static/zero-read.js): листает записи справочника того, что выбирают сейчас
  function openRead() {
    const kind = state.kind;
    if (!kind || !window.ZeroRead) return;
    const me = state.me || {};
    ZeroRead.open({
      kind, items: OPT[kind], start: sel.value || me.value || '',
      art: it => art(it, kind),
      // выбирать можно, пока виден выбор этого же круга; на столе у всех одна кнопка — не выбирающему она скажет своё
      mode: () => state.kind !== kind ? 'read' : view === 'pick' ? 'pick' : view === 'table' ? (state.me && state.me.need ? 'pick' : 'deny') : 'read',
      blocked: () => (state.kind === kind && state.me && state.me.blocked) || {},
      current: () => sel.value,
      onPick: id => {          // выбранная плитка — перед глазами: среди 42 рас её иначе не найти
        choose(id);
        const t = stage.querySelector('.zp-tile.on');
        const calm = matchMedia('(prefers-reduced-motion: reduce)').matches || document.documentElement.classList.contains('fx-reduced');
        if (t) t.scrollIntoView({block: 'center', behavior: calm ? 'auto' : 'smooth'});
      },
      onDeny: () => {
        const m = state.me || {};
        if (window.Toast) Toast.ok(m.folded ? 'Записка сложена: ляжет на стол, когда сложат все.'
          : m.fold ? 'Ваш выбор остался прежним: сложите записку внизу экрана.' : 'Ваша записка уже на столе.');
      },
    });
  }

  function choose(id) {
    const it = item(state.kind, id);
    if (!it) return;
    sel = {value: it.id, sub: (it.subs || []).length === 1 ? it.subs[0].id : ''};
    render(true);
  }

  async function post(data) {
    if (busy) return;
    busy = true;
    try {
      const body = new URLSearchParams(Object.assign({csrf_token: (window.LIVE || {}).csrf || ''}, data));
      const r = await fetch(root.dataset.slip, {method: 'POST', body, headers: {'X-Requested-With': 'fetch'}});
      const j = await r.json().catch(() => ({error: 'Не удалось отправить записку.'}));
      if (!r.ok || j.error) { if (window.Toast) Toast.error(j.error || 'Не удалось отправить записку.'); await poll(true); }
      else apply(j);
    } catch (e) { if (window.Toast) Toast.error('Нет связи с сайтом. Попробуйте ещё раз.'); }
    busy = false;
  }

  async function poll(force) {
    if (document.hidden && !force) return;
    try {
      const r = await fetch(root.dataset.state, {headers: {'X-Requested-With': 'fetch'}});
      if (r.redirected || !r.ok) { if (r.status === 403 || r.redirected) location.replace(root.dataset.home); return; }
      const j = await r.json();
      if (force || j.rev !== state.rev || j.phase !== state.phase || JSON.stringify(j.hero || null) !== JSON.stringify(state.hero || null)) apply(j);
    } catch (e) { /* связь вернётся — перечитаем */ }
  }

  stage.addEventListener('click', e => {
    const b = e.target.closest('button');
    if (!b || !stage.contains(b)) return;
    const act = b.dataset.act;
    if (b.dataset.id) {
      if (b.getAttribute('aria-disabled') === 'true') return;
      choose(b.dataset.id);
    } else if (act === 'read') openRead();
    else if (b.dataset.sub) {
      if (b.getAttribute('aria-disabled') === 'true') return;
      sel.sub = b.dataset.sub;
      render(true);
    } else if (act === 'enter') {
      entered = true;
      try { sessionStorage.setItem('zero-entered', location.pathname); } catch (err) { /* без памяти вкладки */ }
      render();
    } else if (act === 'throw') {
      if (b.getAttribute('aria-disabled') === 'true') { if (window.Toast) Toast.error(sel.value ? 'Выберите разновидность — без неё записка не полна.' : KIND[state.kind].pick + ': нажмите на плитку.'); return; }
      post({value: sel.value, sub: sel.sub});
    } else if (act === 'take') post({action: 'take'});
    else if (act === 'fold') post({action: 'fold'});
    else if (act === 'folded') { if (window.Toast) Toast.ok('Записка сложена: ляжет на стол, когда сложат все.'); }
    else if (act === 'still') { if (window.Toast) Toast.ok('Ваша записка уже на столе.'); }
  });

  fetch('/art/map.json').then(r => r.json()).then(j => { ART = j; if (view === 'pick' || view === 'table') render(true); }).catch(() => {});
  syncSel(true);
  level();
  render();
  setInterval(poll, 1500);
  document.addEventListener('visibilitychange', () => { if (!document.hidden) poll(true); });
})();
