/* Окно «Что построить»: вид места, его настройки, шесть вариантов, что положить внутрь. Настройки каждого места — PLAN.KINDS (gen.js и соседи).
   «Построить» сразу делает поля боя, «Сначала поправить» открывает план в редакторе (editor.js, window.PM). */
(() => {
  'use strict';
  if (!window.PM) return;
  const { cfg, esc } = PM, P = window.PLAN, K = P.KINDS, root = document.querySelector('[data-pm]'), $ = s => root.querySelector(s), dlg = $('[data-pm-start]'), tiles = $('[data-pm-tiles]'), err = $('[data-pm-err]'), name = $('[data-pm-title]'), N = 6;
  const under = K.sewer?.set.find(s => s[0] === 'town'); if (under && cfg.towns?.length) { under[2] = [['', 'Без города'], ...cfg.towns.map(t => [String(t.id), t.title])]; cfg.towns.forEach(t => { P.TOWNS[t.id] = { ...t, w: null }; }); }
  const sets = Object.fromEntries(Object.keys(K).map(k => [k, { ...K[k].def }]));
  if (cfg.o && K[cfg.kind]) for (const [k, v] of Object.entries(cfg.o)) if (K[cfg.kind].set.some(s => s[0] === k && s[2].some(q => String(q[0]) === v))) sets[cfg.kind][k] = v;          // местность, сезон и время — из дороги кампании
  if (cfg.site) for (const k of Object.keys(K)) if (k !== 'house') delete sets[k];
  let kind = K[cfg.kind] ? cfg.kind : 'dungeon', list = [], pick = 0, turn = 0, typed = false, first = true;
  const o = () => sets[kind], oops = t => { err.textContent = t || ''; err.hidden = !t; }, plural = (n, a, b, c) => ((n %= 100), n > 10 && n < 20 ? c : n % 10 === 1 ? a : n % 10 > 1 && n % 10 < 5 ? b : c);
  function form() {
    $('[data-pm-kinds]').hidden = !!cfg.site; if (cfg.site) $('#pm-start-t').textContent = 'Дом изнутри'; $('[data-pm-kinds]').innerHTML = Object.keys(K).map(k => `<button type="button" data-kind="${k}" aria-pressed="${k === kind}">${K[k].t}</button>`).join('');
    const q = K[kind]; $('[data-pm-set]').innerHTML = q.set.filter(s => !s[3] || s[3](o())).map(([k, t, v]) => v.length > 16 ? `<label class="pm-of">${t} <select data-pick="${k}">${v.map(([a, n]) => `<option value="${a}"${String(o()[k]) === String(a) ? ' selected' : ''}>${n}</option>`).join('')}</select></label>` : `<div class="tm-f"><span>${t}</span><div class="wm-seg" role="group" aria-label="${t}">${v.map(([a, n]) => `<button type="button" data-set="${k}" data-v="${a}" aria-pressed="${String(o()[k]) === String(a)}">${n}</button>`).join('')}</div></div>`).join('') +
      (q.sw?.length ? `<div class="tm-f"><span>Ещё</span><div class="pm-sws">${q.sw.map(([k, t]) => `<label class="switch"><input type="checkbox" data-sw="${k}"${o()[k] ? ' checked' : ''}><span class="slider"></span> ${t}</label>`).join('')}</div></div>` : '');
    const calm = q.calm; root.querySelectorAll('[data-want]').forEach(i => { i.closest('label').hidden = !!calm?.includes(i.dataset.want); });
  }
  const usual = () => root.querySelectorAll('[data-want]').forEach(i => { i.checked = !K[kind].off?.includes(i.dataset.want); });          // в обычном доме врагов и ловушек нет, пока Мастер их не попросит
  const about = d => { const n = d.floors.reduce((s, f) => s + f.areas.filter(a => a.k === 'room').length, 0), foes = d.floors.reduce((s, f) => s + f.spots.filter(q => q.k === 'foe' || q.k === 'boss').length, 0), L = [d.floors.length > 1 ? `${d.floors.length} ${plural(d.floors.length, 'этаж', 'этажа', 'этажей')}` : '', n > 1 ? `${n} ${plural(n, 'комната', 'комнаты', 'комнат')}` : '', foes ? `${foes} ${plural(foes, 'место', 'места', 'мест')} с врагами` : '']; return K[kind].about ? K[kind].about(d) : L.filter(Boolean).join(', '); };
  function show(cv, d) {
    const f = d.floors[d.o?.front || 0] || d.floors[0], c = cv.getContext('2d'); let b = [0, 0, f.W, f.H]; const own = f.yard ? f.areas.filter(a => a.k === 'room') : []; if (own.length) { const L = own.map(a => P.box(a.s)), m = d.kind === 'castle' ? 7 : 3, e = [0, 1].map(i => Math.min(...L.map(q => q[i])) - m).concat([2, 3].map(i => Math.max(...L.map(q => q[i])) + m)), k = cv.width / cv.height, w = Math.max(e[2] - e[0], (e[3] - e[1]) * k), h = w / k, x = (e[0] + e[2] - w) / 2, y = (e[1] + e[3] - h) / 2; b = [x, y, x + w, y + h]; }          // дом — крупно, улица вокруг подождёт
    const z = Math.min(cv.width / (b[2] - b[0]), cv.height / (b[3] - b[1])), p = P.paint(f, d, { C: Math.max(8, Math.ceil(z)), dark: 0.6 }); c.fillStyle = c.canvas.style.background = '#1b1512'; c.fillRect(0, 0, cv.width, cv.height); if (f.ground === 'sea' || b[0] < 0 || b[2] > f.W) { const s = Math.max(cv.width / f.W, cv.height / f.H); c.filter = 'blur(14px)'; c.drawImage(p, (cv.width - f.W * s) / 2, (cv.height - f.H * s) / 2, f.W * s, f.H * s); c.filter = 'none'; } c.drawImage(p, cv.width / 2 - ((b[0] + b[2]) / 2) * z, cv.height / 2 - ((b[1] + b[3]) / 2) * z, f.W * z, f.H * z);
  }
  const mark = () => [...tiles.children].forEach((b, i) => b.setAttribute('aria-checked', i === pick));
  async function city() {                    // ходы под городом: сам город нужен только тут, поэтому грузится, когда его выбрали
    const t = kind === 'sewer' && P.TOWNS[o().town]; if (!t || t.w) return; try { t.w = TOWN.open(await (await fetch(t.data, { credentials: 'same-origin' })).json()); } catch (_) { oops('Карта города не открылась. Обновите страницу.'); }
  }
  async function roll() {
    const mine = ++turn; list = []; pick = 0; oops(); tiles.innerHTML = Array.from({ length: N }, (_, i) => `<button type="button" role="radio" class="wm-tile" data-i="${i}" aria-checked="${!i}" aria-label="Вариант ${i + 1}"><canvas width="560" height="350"></canvas><span>&nbsp;</span></button>`).join(''); await city();
    for (let i = 0; i < N; i++) {
      await new Promise(r => setTimeout(r, 0)); if (mine !== turn || !dlg.open) return; let d = null;
      for (let k = 0; k < 6 && !d; k++) try { d = K[kind].make({ ...o(), seed: 1 + ((Math.random() * 1e6) | 0) }); } catch (_) { d = null; }
      if (!d) continue; list[i] = d; const b = tiles.children[i]; show(b.querySelector('canvas'), d); b.querySelector('span').textContent = about(d) || 'Вариант ' + (i + 1);
    }
  }
  const word = () => { const L = K[kind].name?.(o()) || [K[kind].t], was = name.value; let t = was; for (let k = 0; k < 8 && t === was; k++) t = L[(Math.random() * L.length) | 0]; return t; };
  const named = () => { if (!typed) name.value = word(); };
  function open(again) { first = !again; if (cfg.title && first) { name.value = cfg.title; typed = true; } $('[data-pm-no]').textContent = first ? 'Назад' : 'Отмена'; if (again && PM.plan) { if (K[PM.plan.kind]) { kind = PM.plan.kind; Object.assign(o(), Object.fromEntries(Object.keys(o()).filter(k => PM.plan.o?.[k] !== undefined).map(k => [k, PM.plan.o[k]]))); } name.value = PM.title(); typed = !!name.value; } $('[data-pm-go]').hidden = !!again; $('[data-pm-edit]').textContent = again ? 'Заменить план' : 'Сначала поправить'; $('[data-pm-edit]').classList.toggle('btn-ghost', !again); form(); usual(); named(); dlg.showModal(); dlg.scrollTop = 0; roll(); }
  PM.hooks.start = () => open(true);
  dlg.addEventListener('click', e => {
    const b = e.target.closest('button'); if (!b) return;
    if (b.dataset.kind) { kind = b.dataset.kind; form(); usual(); named(); roll(); }
    else if (b.dataset.set) { const k = b.dataset.set, v = b.dataset.v; o()[k] = typeof K[kind].def[k] === 'number' ? +v : v; form(); if (k === 'theme' || k === 'town' || k === K[kind].by) named(); roll(); dlg.querySelector(`[data-set="${k}"][data-v="${v}"]`)?.focus(); }
    else if (b.dataset.i) { pick = +b.dataset.i; mark(); }
  });
  dlg.addEventListener('change', e => { if (e.target.dataset.pick) { o()[e.target.dataset.pick] = e.target.value; form(); if (e.target.dataset.pick === K[kind].by) named(); roll(); dlg.querySelector(`[data-pick="${e.target.dataset.pick}"]`)?.focus(); } if (e.target.dataset.sw) { o()[e.target.dataset.sw] = e.target.checked ? 1 : 0; roll(); } });
  name.addEventListener('input', () => { typed = !!name.value; }); $('[data-pm-name]').onclick = () => { name.value = word(); typed = false; }; $('[data-pm-again]').onclick = roll;
  async function chosen(btn) {                // нажали раньше, чем вариант нарисовался, — дождёмся его
    const till = Date.now() + 9000; btn.disabled = true; while (!list[pick] && dlg.open && Date.now() < till) await new Promise(r => setTimeout(r, 40)); btn.disabled = false; if (!list[pick]) oops('Этот вариант не получился. Возьмите другой.'); return list[pick];
  }
  const want = () => ({ foes: 0, loot: 0, traps: 0, ...Object.fromEntries([...root.querySelectorAll('[data-want]')].filter(i => !i.closest('label').hidden).map(i => [i.dataset.want, i.checked ? 1 : 0])), heroes: +$('[data-pm-heroes]').value || 4, level: +$('[data-pm-level]').value || 1 });
  $('[data-pm-go]').onclick = async e => { const d = await chosen(e.currentTarget); if (!d) return; turn++; PM.want = want(); PM.load(d, name.value.trim() || K[kind].t); const bad = await PM.create(); if (bad) oops(bad); };
  const begin = d => { turn++; if (first) { dlg.close(); PM.want = want(); PM.load(d, name.value.trim() || K[d.kind]?.t || ''); } else { dlg.close(); const w = want(); PM.want = { ...(PM.want || { foes: 1, loot: 1, traps: 1 }), heroes: w.heroes, level: w.level }; PM.swap(d, name.value.trim()); } first = false; };          // числа отряда из окна действуют и при замене плана
  $('[data-pm-edit]').onclick = async e => { const d = await chosen(e.currentTarget); if (!d) return; if (!first && cfg.pid && !(await (window.sure ? window.sure('План сменится целиком: стены, двери, свет и комнаты на поле станут новыми. Фишки, клад и ловушки, которые уже стоят, останутся на своих клетках.', 'Заменить') : Promise.resolve(true)))) return; begin(d); };
  $('[data-pm-empty]').onclick = () => begin((K[kind].blank || (() => P.blank(kind === 'cave' ? 'cave' : 'dungeon')))(o()));
  $('[data-pm-no]').onclick = () => (first ? (location.href = cfg.back) : dlg.close()); dlg.addEventListener('cancel', e => { if (first) { e.preventDefault(); location.href = cfg.back; } });
  const file = $('[data-pm-pick]'); $('[data-pm-file]').onclick = () => { file.value = ''; file.click(); };
  file.onchange = async () => { const f = file.files[0]; if (!f) return; try { const raw = await f.arrayBuffer(), zip = new Uint8Array(raw)[0] === 0x1f, s = await (zip ? new Response(new Blob([raw]).stream().pipeThrough(new DecompressionStream('gzip'))) : new Response(raw)).text(), d = P.open(JSON.parse(s)); if (!typed && d.title) name.value = d.title; begin(d); } catch (_) { oops('Это не план. Подойдёт файл .plan, сохранённый в этом редакторе.'); } };
  async function enter() {                   // дом с карты города: контур, улица и соседи берутся оттуда
    if (!cfg.site) return cfg.pid || open();
    try { const w = TOWN.open(await (await fetch(cfg.site.town, { credentials: 'same-origin' })).json()); sets.house.site = P.siteOf(w, cfg.site.spot); sets.house.k = sets.house.site.k; } catch (_) { oops('Карта города не открылась. Обновите страницу.'); }
    if (!cfg.pid) open();
  }
  enter();
})();
