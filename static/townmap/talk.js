/* Слухи жильцов и связи между домами на экране «Карта» (turntables/town_talk.py). У Мастера — карточка сбоку, строки в карточке дома,
   список с кнопкой «Отдать игрокам» и линии связей на карте; у игроков — только слухи, которые им отдали. */
(() => {
  'use strict';
  const wrap = document.querySelector('[data-cm]'), card = wrap && wrap.querySelector('[data-tw-talk]'), CM = window.CampMap; if (!card || !CM) return;
  const esc = CM.esc, ic = CM.ic, plural = (n, a, b, c) => (n % 10 === 1 && n % 100 !== 11 ? a : [2, 3, 4].includes(n % 10) && ![12, 13, 14].includes(n % 100) ? b : c);
  const talk = () => CM.data().town && CM.data().town.talk, ICON = { kin: 'u-users', debt: 'u-coins', feud: 'u-combat', love: 'u-heart' };

  /* ---------- игроки: что отряд уже слышал ---------- */
  if (!CM.admin) {
    window.CMTalk = { pop(el, p) {
      const L = p && p.id ? (CM.data().talk || []).filter(t => t.place === p.id) : [], ul = el && el.querySelector('.cm-folk'); if (!L.length) return;
      const html = L.map(t => `<p class="tk-say">${esc(t.text)}</p>`).join(''); if (ul) ul.insertAdjacentHTML('afterend', html); else el.querySelector('.cm-pop-f').insertAdjacentHTML('beforebegin', `<div class="cm-pop-b">${html}</div>`);
    }, tap: () => false };
    const list = () => { const L = CM.data().talk || []; card.hidden = !L.length; card.innerHTML = `<h2>${ic('u-chat')} Слухи города</h2><ul class="tk-list">${L.map(t => `<li><p>${esc(t.text)}</p>${t.from ? `<small>${esc(t.from)}</small>` : ''}</li>`).join('')}</ul>`; };
    CM.draws.push(list); list(); return;
  }

  /* ---------- линии связей ---------- */
  const KEY = 'tw-ties'; let all = false, home = 0, svg = null, drawn = ''; try { all = localStorage.getItem(KEY) === '1'; } catch (_) { /* без памяти: просто выключены */ }
  function lines() {
    const T = talk(); if (!T) return; const L = T.ties.filter(t => all || t.a.place === home || t.b.place === home), key = JSON.stringify([home, L]); if (key === drawn) return; drawn = key; if (svg) svg.remove(); svg = null; if (!L.length) return;
    svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg'); svg.setAttribute('class', 'cm-svg tk-svg'); svg.setAttribute('viewBox', `0 0 ${CM.W} ${CM.H}`); svg.setAttribute('aria-hidden', 'true');
    svg.innerHTML = L.map(t => {
      const [ax, ay] = [t.a.at[0] * CM.W, t.a.at[1] * CM.H], [bx, by] = [t.b.at[0] * CM.W, t.b.at[1] * CM.H], d = `M${ax.toFixed(1)} ${ay.toFixed(1)}Q${((ax + bx) / 2 - (by - ay) * 0.14).toFixed(1)} ${((ay + by) / 2 + (bx - ax) * 0.14).toFixed(1)} ${bx.toFixed(1)} ${by.toFixed(1)}`;
      return `<g class="k-${t.k}${home && t.a.place !== home && t.b.place !== home ? ' far' : ''}"><path class="h" d="${d}"/><path class="l" d="${d}"/><path class="e" d="M${ax.toFixed(1)} ${ay.toFixed(1)}h.01M${bx.toFixed(1)} ${by.toFixed(1)}h.01"/></g>`;
    }).join(''); CM.world.insertBefore(svg, CM.pins);
  }

  /* ---------- карточка сбоку ---------- */
  function side() {
    const T = talk(); if (!T) return; card.hidden = false; const n = T.rumors.length, m = T.ties.length, told = T.rumors.filter(r => r.told).length;
    card.innerHTML = `<h2>${ic('u-chat')} Слухи и связи</h2>` + (n || m ? `<div class="tk-nums"><button type="button" data-tk-list="rumors"><b>${n}</b><span>${plural(n, 'слух', 'слуха', 'слухов')}</span><small>${told ? `${told} у игроков` : 'игроки не знают'}</small></button><button type="button" data-tk-list="ties"><b>${m}</b><span>${plural(m, 'связь', 'связи', 'связей')}</span><small>видите только вы</small></button></div>
      <label class="switch sw-line"><input type="checkbox" data-tk-lines ${all ? 'checked' : ''}><span class="slider"></span> Связи на карте</label>${all && m ? `<p class="tk-key">${Object.entries(T.kinds).filter(([k]) => T.ties.some(t => t.k === k)).map(([k, v]) => `<span class="k-${k}"><svg viewBox="0 0 34 8" aria-hidden="true"><path class="l" d="M2 4h30"/></svg>${v}</span>`).join('')}</p>` : ''}`
      : `<button type="button" class="btn btn-ghost btn-small" data-tk-make${T.folk ? '' : ' disabled'}>${ic('u-dice')} Придумать слухи и связи</button>${T.folk ? '' : '<p class="muted small">В домах пока никто не живёт.</p>'}`);
    lines(); if (box.open) fill();
  }

  /* ---------- строки ---------- */
  const say = r => `<div class="tk-r"><p class="tk-say">${esc(r.text)}</p><div class="tk-do"><span class="tk-truth${r.truth ? '' : ' no'}">${r.truth ? 'Правда' : 'Ложь'}</span><button type="button" class="btn btn-small btn-ghost" data-tk-tell="${r.id}" aria-pressed="${!!r.told}">${ic(r.told ? 'u-eye' : 'u-chat')} ${r.told ? 'Игроки знают' : 'Отдать игрокам'}</button><button type="button" class="icon-btn" data-tk-edit="${r.id}" aria-label="Изменить слух" data-tip="Изменить слух">${ic('u-edit')}</button></div></div>`;
  function tie(t, from) {                    // from — номер дома, из которого смотрим: тогда ниже сказано, кто второй и где живёт
    const o = from ? (t.a.place === from ? t.b : t.a) : null, to = t.k === 'debt' ? '→' : '↔';
    return `<li class="tk-tie k-${t.k}"><button type="button" data-tk-go="${(o || t.a).spot}">${ic(ICON[t.k])}<span><small>${talk().kinds[t.k]}</small><b>${esc(t.a.name)} ${to} ${esc(t.b.name)}</b><small>${o ? `${esc(o.name)}: ${esc([o.who, o.home].filter(Boolean).join(', '))}` : `${esc(t.a.home)} ${to} ${esc(t.b.home)}`}</small>${t.note ? `<em>${esc(t.note)}</em>` : ''}</span></button><button type="button" class="icon-btn" data-tk-tie="${t.id}" aria-label="Изменить связь" data-tip="Изменить связь">${ic('u-edit')}</button></li>`;
  }

  /* ---------- список ---------- */
  const box = document.querySelector('[data-tk-box]'), $ = s => box.querySelector(s); let tab = 'rumors', kind = 'all';
  function fill() {
    const T = talk(); box.querySelectorAll('[data-tk-tab]').forEach(b => b.setAttribute('aria-pressed', b.dataset.tkTab === tab));
    const F = tab === 'rumors' ? [['all', 'Все'], ['new', 'Не отданы'], ['told', 'У игроков']] : [['all', 'Все'], ...Object.entries(T.kinds)]; if (!F.some(f => f[0] === kind)) kind = 'all';
    $('[data-tk-kinds]').innerHTML = F.map(([k, t]) => `<button type="button" data-tk-kind="${k}" aria-pressed="${k === kind}">${t}</button>`).join('');
    const L = tab === 'rumors' ? T.rumors.filter(r => kind === 'all' || (kind === 'told') === !!r.told) : T.ties.filter(t => kind === 'all' || t.k === kind);
    $('[data-tk-rows]').innerHTML = L.map(q => (tab === 'rumors' ? `<li><button type="button" class="tk-who" data-tk-go="${q.spot}"><b>${esc(q.name)}</b><small>${esc([q.who, q.home].filter(Boolean).join(', '))}</small></button>${say(q)}</li>` : tie(q))).join('') || '<li class="muted small">Здесь пока пусто.</li>';
  }

  /* ---------- окна: слух и связь ---------- */
  const rum = document.querySelector('[data-tk-rumor]'), bond = document.querySelector('[data-tk-bond]'); let cur = null;
  const press = (root, sel, v) => root.querySelectorAll(sel + ' button').forEach(b => b.setAttribute('aria-pressed', b.dataset.v === String(v)));
  function editRumor(p) { cur = { id: p.id, truth: p.truth == null ? 1 : p.truth, had: !!p.text }; rum.querySelector('h2').textContent = p.name; rum.querySelector('textarea').value = p.text || ''; press(rum, '[data-tk-true]', cur.truth); rum.querySelector('[data-tk-drop]').hidden = !cur.had; rum.showModal(); if (!p.text) roll(); }
  const roll = () => CM.post(talk().url, { act: 'roll', id: cur.id }).then(j => { if (!j) return; rum.querySelector('textarea').value = j.text; cur.truth = j.truth; press(rum, '[data-tk-true]', j.truth); });
  const opts = (L, v) => L.map(q => `<option value="${q.id}"${q.id === v ? ' selected' : ''}>${esc(q.name)}${q.who ? `, ${esc(q.who)}` : ''}</option>`).join('');
  function editTie(t) {                      // t: {id, k, note, a, b — выбранные жильцы, A, B — все жильцы обоих домов}
    cur = t; bond.querySelector('[data-tk-a]').innerHTML = opts(t.A, t.a); bond.querySelector('[data-tk-b]').innerHTML = opts(t.B, t.b); bond.querySelector('[data-tk-note]').value = t.note || ''; bond.querySelector('[data-tk-cut]').hidden = !t.id; names(); bond.showModal();
    bond.querySelectorAll('select').forEach(s => s.dispatchEvent(new Event('change', { bubbles: true })));
  }
  function names() { press(bond, '[data-tk-k]', cur.k); const d = cur.k === 'debt'; bond.querySelector('[data-tk-la]').textContent = d ? 'Кто должен' : 'Кто'; bond.querySelector('[data-tk-lb]').textContent = d ? 'Кому' : 'С кем'; bond.querySelector('[data-tk-swap]').hidden = !d; }

  /* второй конец связи выбирают на карте */
  let pick = null;                           // {id дома, люди}
  function choose(on) { pick = on; CM.wrap.querySelector('.cm-stage').classList.toggle('picking', !!on || CM.mode() !== 'view'); if (on) CM.hint('С кем связь? Нажмите на дом.', true); else if (CM.mode() === 'view') CM.hint('', false); }
  async function second(f, p) {
    const w = await CMTown.town(), b = p ? null : w && TOWN.houseAt(w, f.x * w.W, f.y * w.H, 4), spot = p ? p.spot : b && b.i, from = pick; if (!spot || !from) return; if (spot === from.spot) { if (window.Toast) Toast.info('Это тот же дом. Выберите другой.'); return; }
    let q = p && p.people && p.people.length ? p : w.places.find(v => v.spot === spot && v.people && v.people.length); if (!q) { const j = await CM.post(CM.data().town.house, { act: 'fill', spot }); q = j && j.card; if (q) CMTown.note(q); }
    if (!q || !q.people || !q.people.length) { if (window.Toast) Toast.info('Здесь никто не живёт. Выберите другой дом.'); return; }
    choose(null); editTie({ id: 0, k: 'kin', note: '', a: from.people[0].id, b: q.people[0].id, A: from.people, B: q.people });
  }

  window.CMTalk = {
    tap(f, p) { if (!pick) return false; second(f, p); return true; },
    /* карточка дома: слух под каждым жильцом, ниже связи; p пусто — карточку закрыли */
    pop(el, p) {
      home = p && p.people && p.people.length ? p.id : 0; lines(); const T = talk(); if (!home || !T) return; const by = new Map(T.rumors.map(r => [r.id, r]));
      el.querySelectorAll('.cm-folk > li').forEach((li, i) => { const q = p.people[i], r = by.get(q.id); if (r) { li.classList.add('has'); li.insertAdjacentHTML('beforeend', say(r)); } else li.querySelector('.icon-btn').insertAdjacentHTML('beforebegin', `<button type="button" class="icon-btn" data-tk-add="${q.id}" aria-label="Придумать слух" data-tip="Придумать слух">${ic('u-chat')}</button>`); });
      const L = T.ties.filter(t => t.a.place === home || t.b.place === home);
      el.querySelector('.cm-pop-b').insertAdjacentHTML('beforeend', `<div class="tk-ties">${L.length ? `<b>Связи</b><ul>${L.map(t => tie(t, home)).join('')}</ul>` : ''}<button type="button" class="linkbtn" data-tk-new>${ic('u-plus')} Связь с другим домом</button></div>`);
      el._tk = p;
    },
  };

  const send = (act, f = {}) => CM.post(talk().url, { act, ...f });
  /* карточка дома открыта — после ответа сервера показываем её заново */
  const again = p => { if (!p) return; const q = CM.data().places.find(v => v.id === p.id) || p; CM.open({ ...q, people: q.people || p.people }); };
  const nowOpen = () => { const el = wrap.querySelector('.cm-pop'); return el && el._tk; };
  document.addEventListener('click', e => {
    const b = e.target.closest('button'), d = b && b.dataset; if (!b || !talk()) return; const p = nowOpen(), T = talk();
    if ('tkList' in d) { tab = d.tkList; kind = 'all'; fill(); box.showModal(); $('[data-tk-rows]').scrollTop = 0; }
    if ('tkTab' in d) { tab = d.tkTab; kind = 'all'; fill(); $('[data-tk-rows]').scrollTop = 0; }
    if ('tkKind' in d) { kind = d.tkKind; fill(); }
    if ('tkMake' in d) { b.disabled = true; const n = T.rumors.length, m = T.ties.length; send('make').then(j => { b.disabled = false; if (j && window.Toast) { const t = talk(), x = t.rumors.length - n, y = t.ties.length - m; Toast.ok(x || y ? `Добавлено: ${x} ${plural(x, 'слух', 'слуха', 'слухов')}, ${y} ${plural(y, 'связь', 'связи', 'связей')}.` : 'Слухов и связей в городе уже достаточно.'); } }); }
    if (d.tkTell) { const on = b.getAttribute('aria-pressed') === 'true' ? 0 : 1; b.disabled = true; send('tell', { id: d.tkTell, on }).then(() => again(p)); }
    if (d.tkEdit) editRumor(T.rumors.find(r => r.id === +d.tkEdit));
    if (d.tkAdd && p) editRumor(p.people.find(q => q.id === +d.tkAdd));
    if (d.tkGo) { box.close(); CMTown.town().then(w => { const h = w && w.b.find(q => q.i === +d.tkGo), c = h && TOWN.center(h.p); if (c) CMTown.show(c[0] / w.W, c[1] / w.H); }); }
    if ('tkNew' in d && p) { CM.close(); choose({ spot: p.spot, people: p.people }); }
    if (d.tkTie) { const t = T.ties.find(q => q.id === +d.tkTie); editTie({ id: t.id, k: t.k, note: t.note, a: t.a.id, b: t.b.id, A: [t.a], B: [t.b] }); }
    if ('tkRoll' in d) roll();
    if (b.closest('[data-tk-true]')) { cur.truth = +d.v; press(rum, '[data-tk-true]', d.v); }
    if (b.closest('[data-tk-k]')) { cur.k = d.v; names(); }
    if ('tkSwap' in d) { const v = s => +bond.querySelector(s).value; editSwap(v('[data-tk-a]'), v('[data-tk-b]')); }
    if ('tkDrop' in d) send('rumor', { id: cur.id, text: '' }).then(j => { if (j) { rum.close(); again(p); } });
    if ('tkCut' in d) send('untie', { id: cur.id }).then(j => { if (j) { bond.close(); again(p); } });
  });
  function editSwap(a, b) { const note = bond.querySelector('[data-tk-note]').value; bond.close(); editTie({ ...cur, a: b, b: a, A: cur.B, B: cur.A, note }); }
  rum.querySelector('form').addEventListener('submit', e => { e.preventDefault(); const p = nowOpen(), text = rum.querySelector('textarea').value.trim(); if (!text) return rum.querySelector('textarea').focus(); send('rumor', { id: cur.id, text, truth: cur.truth }).then(j => { if (j) { rum.close(); again(p); } }); });
  bond.querySelector('form').addEventListener('submit', e => { e.preventDefault(); const p = nowOpen(), v = s => bond.querySelector(s).value; send('tie', { id: cur.id || '', k: cur.k, a: v('[data-tk-a]'), b: v('[data-tk-b]'), note: v('[data-tk-note]').trim() }).then(j => { if (j) { bond.close(); again(p); } }); });
  document.addEventListener('keydown', e => { if (e.key === 'Escape' && pick) choose(null); });
  card.addEventListener('change', e => { if (e.target.matches('[data-tk-lines]')) { all = e.target.checked; try { localStorage.setItem(KEY, all ? '1' : '0'); } catch (_) { /* запомнить негде */ } side(); } });
  CM.draws.push(side); side();
})();
