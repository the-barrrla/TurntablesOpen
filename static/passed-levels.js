/* «Пройденные уровни» в конструкторе героя: кампания начинается не с 1 уровня, и за каждый прожитый уровень игрок берёт то же,
   что дало бы повышение, — кость хитов и повышение характеристик (+2 к одной, +1 к двум или черта).
   Правила и хранение — turntables/passed_levels.py, здесь то же самое для браузера:
     st.asi_picks — {"fighter:4": {m: "2", a: ["str"]}}: что взято на этом уровне класса; "old" — учтено раньше;
     сами прибавки — в st.abilities_extra и st.feats, как всегда, поэтому итог нигде не складывается дважды;
     st.hp_rolls — {"2": 7}: что выпало на кости за уровень героя, пусто — среднее.
   Рисует себя в два блока раздела «Пройденные уровни» (templates/character_edit.html), вид — static/passed-levels.css. */
(function (root) {
  'use strict';
  const MODES = [['2', '+2 к одной'], ['11', '+1 к двум'], ['feat', 'Черта']];
  const obj = v => v && typeof v === 'object' && !Array.isArray(v) ? v : null;

  /* o: {AB, C — классы, F — черты, asiOf(id) — уровни повышений класса, path() — класс на каждый уровень, off() — уровни без черт,
        scores(), cap(ab), hp() — {mode, con, per, own, fixed}, half(f) — между чем выбирают +1 черты, more(f) — разделы с её выборами,
        host — узел со списком черт, multi(), ic(имя), esc, fmt, admin, locked, edit, changed(), light(), go(раздел)} */
  function create(st, o) {
    const esc = o.esc, AB = o.AB, NAME = Object.fromEntries(AB.map(a => [a.id, a.name]));
    if (!obj(st.hp_rolls)) st.hp_rolls = {};
    const mode = {}, freed = new Set();          // что нажато, но ещё не выбрано; какие «учтённые раньше» открыли заново
    let openFeat = '';                           // у какого уровня раскрыт список черт

    const rows = () => {
      const n = {};
      return o.path().map((cls, i) => ({cls, level: n[cls] = (n[cls] || 0) + 1, hero: i + 1}))
        .filter(r => o.asiOf(r.cls).includes(r.level)).map(r => Object.assign(r, {key: `${r.cls}:${r.level}`}));
    };
    if (!obj(st.asi_picks)) {                    // герой до появления раздела или из файла: что взято, уже в его числах
      st.asi_picks = {};
      if (o.edit) rows().forEach(r => { st.asi_picks[r.key] = {m: 'old'}; });
    }
    const was = new Set(Object.keys(st.asi_picks).filter(k => st.asi_picks[k].m === 'old'));
    const picks = () => st.asi_picks;
    const gain = p => p && p.a ? Object.fromEntries(p.a.map(a => [a, p.m === '2' ? 2 : 1])) : {};
    const recorded = () => {
      const out = Object.fromEntries(AB.map(a => [a.id, 0]));
      Object.values(picks()).forEach(p => Object.entries(gain(p)).forEach(([a, n]) => { out[a] += n; }));
      return out;
    };
    const extra = a => +st.abilities_extra[a] || 0;
    const manual = a => extra(a) - recorded()[a];                      // «Прочее»: всё, что не записано за уровнями
    const setManual = (a, v) => { st.abilities_extra[a] = recorded()[a] + Math.max(-10, Math.min(10, v)); };

    // ---- взять и вернуть
    function back(p) {
      Object.entries(gain(p)).forEach(([a, n]) => { st.abilities_extra[a] = extra(a) - n; });
      if (p.m === 'feat') { const i = st.feats.lastIndexOf(p.f); if (i >= 0) st.feats.splice(i, 1); }
    }
    const drop = key => { const p = picks()[key]; delete picks()[key]; if (p && p.m !== 'old') back(p); };
    function put(key, p) {
      const g = Object.entries(gain(p)), mine = freed.has(key) && g.every(([a, n]) => manual(a) >= n);      // эта прибавка уже лежит в «Прочем»: переносим, а не прибавляем
      if (!mine) g.forEach(([a, n]) => { st.abilities_extra[a] = extra(a) + n; });
      if (p.m === 'feat' && !(freed.has(key) && loose().includes(p.f))) st.feats.push(p.f);
      picks()[key] = p;
    }
    // черты, не записанные за уровнями: бесплатные, от предыстории и взятые раньше
    const loose = () => { const left = st.feats.slice(); feats().forEach(f => { const i = left.lastIndexOf(f); if (i >= 0) left.splice(i, 1); }); return left; };
    const feats = () => Object.values(picks()).filter(p => p.m === 'feat').map(p => p.f);
    const fits = (a, n, key) => o.scores()[a] - (gain(picks()[key])[a] || 0) + n <= o.cap(a) || freed.has(key) && manual(a) >= n;

    // раскладку уровней или класс сменили: взятое переезжает на свободный уровень, а лишнему места больше нет
    function sync() {
      const list = rows(), have = {}, live = new Set(list.map(r => r.key)), pk = picks();
      Object.keys(pk).filter(k => !live.has(k)).forEach(k => {
        const p = pk[k], r = list.find(x => !pk[x.key] && !(p.m === 'feat' && o.off().has(x.level)));
        delete pk[k];
        if (r) pk[r.key] = p; else if (p.m !== 'old') back(p);
      });
      list.forEach(r => { if (!pk[r.key] && was.has(r.key) && !freed.has(r.key)) pk[r.key] = {m: 'old'}; });
      st.feats.forEach(f => { have[f] = (have[f] || 0) + 1; });
      list.forEach(r => { const p = pk[r.key]; if (p && p.m === 'feat' && !(have[p.f]-- > 0)) delete pk[r.key]; });      // черту убрали в разделе «Черты»
      const path = o.path();
      Object.keys(st.hp_rolls).forEach(k => { const c = path[k - 1]; if (!(st.hp_rolls[k] > 0) || c && st.hp_rolls[k] > o.C[c].hit_die) delete st.hp_rolls[k]; });
      if (openFeat && !(live.has(openFeat) && modeOf(openFeat) === 'feat')) openFeat = '';
    }
    const modeOf = key => (picks()[key] || {}).m || mode[key] || '';
    const need1 = f => { const from = o.half(f); return from.length > 0 && !from.includes((st.choices['asi_' + f] || [])[0]) && from.some(a => o.scores()[a] < o.cap(a)); };
    const state = key => {
      const p = picks()[key];
      return !p ? 'open' : p.m === 'old' ? 'old' : p.m === 'feat' ? (need1(p.f) ? 'half' : 'done') : p.a.length === (p.m === '2' ? 1 : 2) ? 'done' : 'half';
    };
    const left = () => rows().filter(r => ['open', 'half'].includes(state(r.key)));

    // ---- хиты
    const die = lv => o.C[o.path()[lv - 1]].hit_die;
    const levels = () => o.path().slice(1).map((_, i) => i + 2);
    const canRoll = () => !o.locked && o.hp().mode !== 'avg' || o.admin;
    const dry = () => o.hp().own ? [] : levels().filter(lv => !st.hp_rolls[lv]);
    const hpNeed = () => o.hp().mode === 'roll' && !o.hp().fixed ? dry() : [];
    const hpSum = () => o.path().reduce((s, c, i) => s + (i ? Math.max(1, (st.hp_rolls[i + 1] || o.C[c].hit_die / 2 + 1) + o.hp().con) : o.C[c].hit_die + o.hp().con), 0);
    const roll = lv => { st.hp_rolls[lv] = 1 + Math.floor(Math.random() * die(lv)); };

    // прибавки уровней, что были позже: на плитке 4 уровня видно, что получилось тогда, а не в итоге
    const later = (a, key) => { const list = rows(); return list.slice(list.findIndex(r => r.key === key) + 1).reduce((s, r) => {
      const p = picks()[r.key];
      return s + (gain(p)[a] || 0) + (p && p.m === 'feat' && (st.choices['asi_' + p.f] || [])[0] === a ? 1 : 0);
    }, 0); };

    // ---- вид
    const tag = r => `${esc(o.C[r.cls].name)}, ${r.level} уровень`;
    const plate = (key, kind, value, label, on, off, type) => `<label class="check"><input type="${type}" name="pas-${kind}:${esc(key)}" data-pas-${kind}="${esc(key)}" value="${esc(value)}"${on ? ' checked' : ''}${off ? ' disabled' : ''}>${label}</label>`;
    function abilities(r, m) {
      const p = picks()[r.key] || {a: []}, n = m === '2' ? 2 : 1, sc = o.scores(), full = m === '11' && p.a.length > 1;
      return `<div class="pas-abs plates" role="${m === '2' ? 'radiogroup' : 'group'}" aria-label="${m === '2' ? 'К какой характеристике +2' : 'К каким двум характеристикам +1'}">` + AB.map(a => {
        const on = p.a.includes(a.id), from = sc[a.id] - (on ? n : 0) - later(a.id, r.key), room = fits(a.id, n, r.key), kept = !on && freed.has(r.key) && manual(a.id) >= n;
        const small = !room && !on ? `${sc[a.id]} — предел` : kept ? `${from}, уже в «Прочем»` : `${from} → <b>${from + n}</b>`;
        return plate(r.key, 'ab', a.id, `<span>${esc(a.name)}<small>${small}</small></span>`, on, !on && (!room || full), m === '2' ? 'radio' : 'checkbox');
      }).join('') + '</div>';
    }
    function feat(r) {
      const p = picks()[r.key], f = p && p.m === 'feat' ? o.F[p.f] : null;
      if (!f || openFeat === r.key) return '<div class="pas-host"></div>' + (f ? `<p><button type="button" class="btn btn-ghost btn-small" data-pas-shut="${r.key}">Оставить «${esc(f.name)}»</button></p>` : '');
      const half = o.half(p.f), got = (st.choices['asi_' + p.f] || [])[0], from = half.length === 1 && got ? [] : half, more = o.more(p.f);
      return `<div class="pas-feat"><b>${esc(f.name)}</b><button type="button" class="btn btn-ghost btn-small" data-pas-swap="${r.key}">Сменить</button></div>` +
        (from.length ? `<p class="pas-lab">+1 от черты</p><div class="pas-abs plates" role="radiogroup" aria-label="+1 от черты «${esc(f.name)}»">` + AB.filter(a => from.includes(a.id)).map(a => {
          const on = got === a.id, sum = o.scores()[a.id], room = sum + (on ? 0 : 1) <= o.cap(a.id), now = sum - (on ? 1 : 0) - later(a.id, r.key);
          return plate(r.key, 'one', a.id, `<span>${esc(a.name)}<small>${room || on ? `${now} → <b>${now + 1}</b>` : `${sum} — предел`}</small></span>`, on, !on && !room, 'radio');
        }).join('') + '</div>' : '') +
        more.map(([sec, name]) => `<p class="pas-more">У черты есть свой выбор: <button type="button" class="linkbtn" data-pas-go="${sec}">«${esc(name)}»</button></p>`).join('');
    }
    const result = key => {
      const p = picks()[key];
      return !p || p.m === 'old' ? '' : p.m === 'feat' ? [esc((o.F[p.f] || {}).name || '')].concat(o.half(p.f).length ? (st.choices['asi_' + p.f] || []).map(a => esc(NAME[a]) + ' +1') : []).join(', ') : p.a.map(a => `${esc(NAME[a])} +${p.m === '2' ? 2 : 1}`).join(', ');
    };
    function tile(r) {
      const s = state(r.key), m = modeOf(r.key), off = o.off().has(r.level) && !o.admin;
      const head = `<header><span class="pas-ic" aria-hidden="true">${o.ic('k-' + r.cls)}</span><b>${tag(r)}</b>`;
      if (s === 'old') return `<article class="pas-tile is-old" data-pas-tile="${r.key}">${head}<span class="pas-res">учтено раньше</span>` +
        (o.locked ? '' : `<button type="button" class="btn btn-ghost btn-small" data-pas-free="${r.key}" title="Записать, что взято на этом уровне. Числа героя не изменятся, пока прибавка есть в «Прочем»">Выбрать здесь</button>`) + '</header></article>';
      return `<article class="pas-tile is-${s}" data-pas-tile="${r.key}">${head}<span class="pas-res">${result(r.key) || 'не выбрано'}</span></header>` +
        `<div class="pas-modes plates" role="radiogroup" aria-label="${tag(r)}: что взять">` +
        MODES.map(([v, t]) => plate(r.key, 'mode', v, v === 'feat' && off ? '<span>Черта<small>выключена Мастером</small></span>' : t, m === v, v === 'feat' && off && m !== v, 'radio')).join('') + '</div>' +
        (m === 'feat' ? feat(r) : m ? abilities(r, m) : '') + '</article>';
    }
    function drawAsi(el) {
      const list = rows();
      el.hidden = !list.length;
      if (!list.length) { el.innerHTML = ''; return; }
      const done = list.length - left().length;
      el.innerHTML = `<div class="pas-top"><h4 id="pas-asi-h">Повышения характеристик</h4><span class="pas-pill${left().length ? '' : ' is-ok'}">${done} из ${list.length}</span></div>` +
        `<div class="pas-tiles">${list.map(tile).join('')}</div>`;
      const host = el.querySelector('.pas-host');
      if (host) { openFeat = host.closest('[data-pas-tile]').dataset.pasTile; host.replaceWith(o.host); }
    }
    const cellRes = lv => st.hp_rolls[lv] ? '' : ' is-avg';
    function drawHp(el) {
      const path = o.path(), hp = o.hp(), can = canRoll(), all = dry().length, multi = o.multi();
      el.hidden = path.length < 2;
      if (path.length < 2) { el.innerHTML = ''; return; }
      const mark = c => multi ? `<span class="pas-ic" title="${esc(o.C[c].name)}">${o.ic('k-' + c)}</span>` : '';
      const cells = path.map((c, i) => {
        const lv = i + 1, d = o.C[c].hit_die, avg = d / 2 + 1, v = st.hp_rolls[lv];
        if (!i) return `<li class="pas-die is-max"><span class="pas-lab">${mark(c)}1 уровень, максимум</span><b>${d}</b>${can ? '' : `<small>к${d}</small>`}</li>`;
        if (!can) return `<li class="pas-die${cellRes(lv)}"><span class="pas-lab">${mark(c)}${lv} уровень</span><b>${v || avg}</b><small>${v ? `выпало на к${d}` : `среднее к${d}`}</small></li>`;
        return `<li class="pas-die${cellRes(lv)}"><label class="pas-lab" for="pas-hp-${lv}">${mark(c)}${lv} уровень</label><span class="pas-in"><input id="pas-hp-${lv}" data-pas-hp="${lv}" inputmode="numeric" autocomplete="off" maxlength="2" value="${v || ''}" placeholder="${hp.mode === 'roll' ? '' : avg}" aria-label="${lv} уровень: выпало на к${d}"${hp.own ? ' disabled' : ''}>` +
          `<button type="button" data-pas-roll="${lv}" aria-label="${lv} уровень: бросить к${d}"${hp.own ? ' disabled' : ''}>${o.ic('u-dice')}к${d}</button></span></li>`;
      }).join('');
      el.innerHTML = `<div class="pas-top"><h4 id="pas-hp-h">Хиты</h4><span class="pas-num"><b id="pas-hp-sum"></b><small id="pas-hp-note"></small></span></div>` +
        (can && !hp.own ? `<div class="pas-acts"><button type="button" class="btn" data-pas-all${all ? '' : ' disabled'}>${o.ic('u-dice')} <span>${all && all < path.length - 1 ? 'Бросить остальные' : 'Бросить все'}</span></button>` +
          `<button type="button" class="btn btn-ghost" data-pas-avg${all < path.length - 1 ? '' : ' disabled'}>${hp.mode === 'roll' ? 'Очистить' : 'Всё по среднему'}</button><span class="pas-err" id="pas-hp-err" role="status"></span></div>` : '') +
        `<ol class="pas-dice">${cells}</ol>`;
      total(el);
    }
    // число хитов и подпись под ним — без перерисовки ячеек: в одной из них может стоять курсор
    function total(el) {
      const hp = o.hp(), n = o.path().length, dice = o.path().reduce((s, c, i) => s + (i ? st.hp_rolls[i + 1] || o.C[c].hit_die / 2 + 1 : o.C[c].hit_die), 0), b = el.querySelector('#pas-hp-sum'), t = el.querySelector('#pas-hp-note');
      if (!b) return;
      const wait = hpNeed().length;
      b.textContent = hp.own || (wait ? '≈ ' : '') + Math.max(n, hpSum() + hp.per);
      t.textContent = hp.own ? 'вписан свой максимум' : wait ? `осталось вписать: ${wait}` : [`кости ${dice}`, hpSum() - dice ? `Телосложение ${o.fmt(hpSum() - dice)}` : '', hp.per ? `раса, черты и умения ${o.fmt(hp.per)}` : ''].filter(Boolean).join(', ');
      t.classList.toggle('is-need', wait > 0);
      b.classList.toggle('is-wait', wait > 0);           // пока вписано не всё, недостающее считается по среднему
    }
    let box = {};
    function draw() {
      const act = document.activeElement, q = act && box.root && box.root.contains(act) && ['pasMode', 'pasAb', 'pasOne', 'pasHp', 'pasRoll'].map(k => k in act.dataset
        ? `[data-${k.replace(/[A-Z]/g, c => '-' + c.toLowerCase())}="${act.dataset[k]}"]${act.value && act.type !== 'text' && k !== 'pasRoll' ? `[value="${act.value}"]` : ''}` : '').find(Boolean);
      drawHp(box.hp); drawAsi(box.asi);
      const back = q && box.root.querySelector(q);
      if (back && back !== document.activeElement) back.focus({preventScroll: true});
    }

    function bind(el, hpEl, asiEl) {
      box = {root: el, hp: hpEl, asi: asiEl};
      const err = t => { const e = el.querySelector('#pas-hp-err'); if (e) e.textContent = t; };
      const light = () => { total(hpEl); const all = el.querySelector('[data-pas-all]'), avg = el.querySelector('[data-pas-avg]'), n = dry().length, of = levels().length;
        if (all) { all.disabled = !n; all.querySelector('span').textContent = n && n < of ? 'Бросить остальные' : 'Бросить все'; avg.disabled = n === of; } o.light(); };
      const show = lv => { const i = el.querySelector(`[data-pas-hp="${lv}"]`), li = i.closest('.pas-die'); i.value = st.hp_rolls[lv] || ''; i.removeAttribute('aria-invalid');
        li.classList.toggle('is-avg', !st.hp_rolls[lv]); li.classList.remove('is-new'); void li.offsetWidth; if (st.hp_rolls[lv]) li.classList.add('is-new'); };
      el.addEventListener('input', e => {
        const t = e.target, lv = +t.dataset.pasHp; if (!lv) return;
        const v = t.value.trim(), n = +v, d = die(lv), good = /^\d+$/.test(v) && n >= 1 && n <= d;
        if (good) st.hp_rolls[lv] = n; else delete st.hp_rolls[lv];
        t.toggleAttribute('aria-invalid', !!v && !good); t.closest('.pas-die').classList.toggle('is-avg', !good);
        err(v && !good ? `${lv} уровень: кость к${d}, от 1 до ${d}.` : '');
        light();
        const next = el.querySelector(`[data-pas-hp="${lv + 1}"]`);            // число уже не продолжить второй цифрой — курсор сам идёт дальше
        if (good && (n * 10 > d || v.length > 1) && next && !next.value) next.focus();
      });
      el.addEventListener('keydown', e => {
        const lv = +e.target.dataset.pasHp; if (!lv || e.key !== 'Enter') return;
        e.preventDefault(); const next = el.querySelector(`[data-pas-hp="${lv + 1}"]`); if (next) next.focus();
      });
      el.addEventListener('focusout', e => { const lv = +e.target.dataset.pasHp; if (lv && e.target.hasAttribute('aria-invalid')) { e.target.value = ''; e.target.removeAttribute('aria-invalid'); err(''); } });
      el.addEventListener('change', e => {
        const t = e.target, d = t.dataset;
        if (d.pasMode) {
          const key = d.pasMode, m = t.value, p = picks()[key], keep = p && p.a ? p.a[0] : '';
          drop(key); mode[key] = m; openFeat = m === 'feat' ? key : openFeat === key ? '' : openFeat;
          if (keep && m !== 'feat' && fits(keep, m === '2' ? 2 : 1, key)) put(key, {m, a: [keep]});       // выбранная характеристика остаётся
          o.changed();
        } else if (d.pasAb) {
          const key = d.pasAb, m = modeOf(key), p = picks()[key], had = p && p.a ? p.a : [];
          drop(key); mode[key] = m;
          const a = m === '2' ? [t.value] : had.includes(t.value) ? had.filter(x => x !== t.value) : had.concat(t.value).slice(0, 2);
          if (a.length) put(key, {m, a});
          o.changed();
        } else if (d.pasOne) {
          st.choices['asi_' + picks()[d.pasOne].f] = [t.value]; o.changed();
        }
      });
      el.addEventListener('click', e => {
        const b = e.target.closest('button'); if (!b) return;
        const d = b.dataset;
        if (d.pasRoll) { roll(+d.pasRoll); show(+d.pasRoll); err(''); light(); }
        else if ('pasAll' in d) { dry().forEach(lv => { roll(lv); show(lv); }); err(''); light(); }
        else if ('pasAvg' in d) { levels().forEach(lv => { delete st.hp_rolls[lv]; show(lv); }); err(''); light(); }
        else if (d.pasFree) { freed.add(d.pasFree); delete picks()[d.pasFree]; o.changed(); }
        else if (d.pasSwap) { openFeat = d.pasSwap; o.changed(); }
        else if (d.pasShut) { openFeat = ''; o.changed(); }
        else if (d.pasGo) o.go(d.pasGo);
      });
    }
    // ---- список черт внутри плитки
    const featNow = () => { const p = picks()[openFeat]; return p && p.m === 'feat' ? p.f : ''; };
    const featWhy = (f, again) => f === featNow() || again || !st.feats.includes(f) || freed.has(openFeat) && loose().includes(f) ? '' : 'Эта черта у героя уже есть.';
    function takeFeat(f) {
      const key = openFeat; if (!key) return;
      drop(key); put(key, {m: 'feat', f}); openFeat = '';
      const from = o.half(f); if (from.length === 1 && o.scores()[from[0]] < o.cap(from[0])) st.choices['asi_' + f] = [from[0]];
      setTimeout(() => { const t = box.root.querySelector(`[data-pas-tile="${key}"]`); if (t) t.scrollIntoView({block: 'nearest'}); });
    }
    // ---- «Случайный персонаж»: сначала главная характеристика класса до 20, потом следующие
    function fill(order) {
      left().filter(r => state(r.key) === 'open' || picks()[r.key].m !== 'feat').forEach(r => {
        drop(r.key);
        const two = order.find(a => fits(a, 2, r.key) && o.scores()[a] % 2 === 0), one = order.filter(a => fits(a, 1, r.key)).slice(0, 2);
        if (two && order.indexOf(two) <= 1 || one.length < 2) put(r.key, {m: '2', a: [two || order.find(a => fits(a, 2, r.key)) || order[0]]});
        else put(r.key, {m: '11', a: one});
      });
      left().filter(r => state(r.key) === 'half').forEach(r => { const f = picks()[r.key].f, a = order.find(x => o.half(f).includes(x) && o.scores()[x] < o.cap(x)); if (a) st.choices['asi_' + f] = [a]; });
      if (o.hp().mode === 'roll') dry().forEach(roll);
    }
    const reset = () => Object.keys(picks()).forEach(k => { if (picks()[k].m !== 'old') drop(k); });
    const summary = () => {
      const n = rows().length, l = left().length, wait = hpNeed().length;
      return {need: n > 0 || o.hp().mode === 'roll' && !o.hp().fixed, ok: !l && !wait,
        text: [wait ? `хиты: осталось ${wait}` : `хиты ${o.hp().own || Math.max(o.path().length, hpSum() + o.hp().per)}`, n ? `повышения ${n - l} из ${n}` : ''].filter(Boolean).join(' · ')};
    };
    return {rows, sync, draw, bind, recorded, manual, setManual, feats, loose, state, picks, drop, hpSum, summary, fill, reset, featNow, featWhy, takeFeat};
  }
  root.PassedLevels = {create};
})(typeof window !== 'undefined' ? window : globalThis);
