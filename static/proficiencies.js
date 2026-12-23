/* Выборы владений: декларативные правила приходят с сервера (proficiencies.py).
   Чистый resolver проверяется на совпадение с сервером в tests/test_proficiencies.py. */
(function (root) {
  'use strict';
  const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const EXTRA = 'Дополнительно / прежняя запись';
  function create(def, st, gm) {
    const byId = Object.fromEntries(def.catalog.map(x => [x.id, x]));
    st.proficiency_ids = st.proficiency_ids || [];
    st.proficiency_removed = st.proficiency_removed || [];      // «Убрать у этого героя» (как proficiencies.resolve)
    st.proficiency_choices = st.proficiency_choices || {};
    st.proficiency_version = 1;
    function resolve() {
      const keys = [`class:${st.class || ''}`, `race:${st.race || ''}`, `sub:${st.race || ''}:${st.subrace || ''}`, `bg:${st.background || ''}`].concat((st.feats || []).map(f => 'feat:' + f));
      const spec = (def.rules[keys[3]] || {}).spec;      // у предыстории свои владения за вариант (Дом Эберрона)
      if (spec) (st.choices?.[spec] || []).forEach(x => keys.push(`${keys[3]}:${x}`));
      const path = Array.isArray(st.class_path) && st.class_path.length > 1 ? st.class_path : null;        // мультикласс: turntables/multiclass.py
      const own = path ? [...new Set(path)] : [st.class], lvlOf = c => path ? path.filter(x => x === c).length : +st.level || 1, subOf = c => path ? (st.subclasses || {})[c] : st.subclass;
      own.forEach(c => { if (c && c !== st.class) keys.push('multiclass:' + c); });
      Object.entries(def.rules).forEach(([key, src]) => { if (src.cls && own.includes(src.cls) && !(st.choices?.tce_ranger || []).includes(src.excludes) && (!src.sub || src.sub === subOf(src.cls)) && lvlOf(src.cls) >= src.level) keys.push(key); });
      const fixed = {}, choices = [], notes = [], taken = {}, cut = st.proficiency_removed;
      keys.forEach(key => {
        const src = def.rules[key]; if (!src) return;
        if (src.note && !src.fixed.some(id => cut.includes(id))) notes.push(src.note);
        src.fixed.forEach(id => {
          const kind = byId[id].kind;
          if ((fixed[id] || taken[id]) && ['skill', 'tool'].includes(kind)) choices.push({id:'replace:' + key + ':' + id, n:1,
            pool:def.catalog.filter(x => x.kind === byId[id].kind).map(x => x.id), optional:false,
            label:src.name + ': замена повторного владения «' + byId[id].name + '»'});
          const to = cut.includes(id) ? taken : fixed;
          (to[id] = to[id] || []).push(src.name);
        });
        src.choices.forEach(c => choices.push(Object.assign({}, c, {id:key + ':' + c.key, label:src.name + ': ' + c.label})));
      });
      const owned = Object.assign({}, fixed), selected = {}, pending = [];
      choices.forEach(c => {
        const values = (st.proficiency_choices[c.id] || []).filter((x, i, all) => c.pool.includes(x) && !owned[x] && all.indexOf(x) === i).slice(0, c.n);
        selected[c.id] = values; c.selected = values;
        values.forEach(id => owned[id] = [c.label]);
        if (values.length < c.n && !c.optional) pending.push({id:c.id, label:c.label, missing:c.n - values.length});
      });
      st.proficiency_ids.filter(id => byId[id]).forEach(id => { if (!owned[id]) owned[id] = [EXTRA]; });
      const removed = Object.fromEntries(Object.entries(taken).filter(([id]) => !owned[id]));
      return {fixed, owned, choices, selected, pending, notes, removed};
    }
    function sync() {
      const p = resolve();
      st.proficiency_choices = Object.fromEntries(Object.entries(p.selected).filter(([, v]) => v.length));
      st.proficiency_removed = Object.keys(p.removed);
      st.skills = Object.keys(p.owned).filter(x => x.startsWith('skill:') && !p.fixed[x]).map(x => x.slice(6));
      st.proficiency_skills_snapshot = st.skills.slice();
      const dwarf = { 'tool:smiths-tools':'smith', 'tool:brewers-supplies':'brewer', 'tool:masons-tools':'mason' };
      st.choices = st.choices || {}; delete st.choices.dwarf_tool; delete st.choices.skilled_skills;
      const tool = (p.selected['race:dwarf:tools'] || [])[0];
      if (tool) st.choices.dwarf_tool = [dwarf[tool]];
      return p;
    }
    // случайный выбор: сначала самые узкие выборы («Атлетика или Анализ»), иначе широкий выбор класса заберёт их варианты;
    // не сошлось — бросаем заново
    function randomize(kind) {
      const ours = c => !kind || byId[c.pool[0]].kind === kind, clear = () => resolve().choices.filter(ours).forEach(c => delete st.proficiency_choices[c.id]);
      for (let tries = 0; tries < 12; tries++) {
        clear();
        const todo = resolve().choices.filter(c => ours(c) && !c.optional), mine = new Set(todo.map(c => c.id));
        while (todo.length) {
          const owned = resolve().owned, free = c => c.pool.filter(id => !owned[id]);
          todo.sort((x, y) => (free(x).length - x.n) - (free(y).length - y.n));
          const c = todo.shift(), all = free(c), usual = all.filter(id => byId[id].kind !== 'language' || byId[id].group === 'обычный');
          const pool = usual.length >= c.n && c.pool.length > 2 ? usual : all;      // редкий язык — только когда обычных в выборе не хватает
          for (let i = pool.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [pool[i], pool[j]] = [pool[j], pool[i]]; }
          st.proficiency_choices[c.id] = pool.slice(0, c.n);
        }
        if (!resolve().pending.some(x => mine.has(x.id))) break;
      }
      return sync();
    }
    const link = id => byId[id].url ? `<a href="${byId[id].url}" target="_blank" rel="noopener" title="${esc(byId[id].description)}">${esc(byId[id].name)}</a>` : `<span title="${esc(byId[id].description)}">${esc(byId[id].name)}</span>`;
    function choiceHtml(c, p) {
      let h = `<fieldset class="prof-choice"><legend>${esc(c.label)}</legend><p class="muted small">Выбрано ${c.selected.length} из ${c.n}${c.optional ? ' (необязательно)' : ''}</p>`;
      for (let n = 0; n < c.n; n++) {
        const current = c.selected[n] || '';
        h += `<div class="prof-choice-row"><select data-prof-choice="${esc(c.id)}" data-slot="${n}" aria-label="${esc(c.label)}: ${n + 1}"><option value="">— выберите —</option>`;
        c.pool.forEach(id => {
          if (id !== current && p.owned[id]) return;
          const row = byId[id];
          h += `<option value="${esc(id)}" ${id === current ? 'selected' : ''}>${esc(row.name)}${row.kind === 'language' && row.group !== 'обычный' ? ' (' + esc(row.group) + ')' : ''}</option>`;
        });
        h += `</select>${current ? link(current) : ''}</div>`;
      }
      return h + '</fieldset>';
    }
    // только игроку: это убирал Мастер (hero_gifts.P_LOCKED) — вернуть можно через его решение
    const byGm = id => !gm && (st.proficiency_removed_gm || []).includes(id);
    const KIND = {language: 'язык', skill: 'навык', tool: 'инструмент', weapon: 'оружие', armor: 'доспех', save: 'спасбросок'};
    // «Дать или убрать у этого героя»: убирается то, что приходит само (раса, класс, предыстория, черта); выбранное —
    // снимается с выбора, данное отдельно — забирается
    function take(id) {
      st.proficiency_ids = st.proficiency_ids.filter(x => x !== id);
      if (resolve().fixed[id]) st.proficiency_removed.push(id);
      else Object.keys(st.proficiency_choices).forEach(k => { st.proficiency_choices[k] = st.proficiency_choices[k].filter(x => x !== id); });
    }
    const back = id => { st.proficiency_removed = st.proficiency_removed.filter(x => x !== id); };
    function give(id) {                          // → что ответить под полем
      const p = resolve(), name = byId[id].name;
      if (p.owned[id]) return `«${name}» у героя уже есть: ${p.owned[id][0] === EXTRA ? 'дано отдельно' : p.owned[id].join('; ')}.`;
      if (p.removed[id]) { back(id); return `«${name}» возвращено.`; }
      st.proficiency_ids.push(id);
      return `Дано: ${name}.`;
    }
    const takeBtn = (id, from) => `<button type="button" class="prof-x" data-prof-take="${esc(id)}" title="${esc(from === 'choice' ? 'Снять выбор' : 'Убрать у этого героя')}" aria-label="${esc((from === 'choice' ? 'Снять выбор: ' : 'Убрать у этого героя: ') + byId[id].name)}">×</button>`;
    const backBtn = id => `<button type="button" class="prof-back" data-prof-back="${esc(id)}" aria-label="${esc('Вернуть: ' + byId[id].name)}">Вернуть</button>`;
    const chosen = (id, p) => !p.fixed[id] && p.owned[id] && p.owned[id][0] !== EXTRA;
    // крестик или «Вернуть» у навыка в разделе «Навыки»; '' — у героя его нет и не было
    const skillBtn = (id, p) => p.removed[id] ? backBtn(id) : p.owned[id] ? takeBtn(id, chosen(id, p) ? 'choice' : '') : '';
    const wait = id => byGm(id) ? ', решит Мастер' : '';
    function ownHtml(p) {
      const box = document.getElementById('prof-own-lists'); if (!box) return;
      const given = def.catalog.filter(r => (p.owned[r.id] || [])[0] === EXTRA), gone = def.catalog.filter(r => p.removed[r.id]);
      const row = (r, cls, small, btn) => `<li class="${cls}"><span class="prof-nm">${link(r.id)}<small>${esc(small)}</small></span>${btn}</li>`;
      box.innerHTML = (given.length ? '<h5>Дано отдельно</h5><ul class="prof-owned is-given">' + given.map(r => row(r, '', KIND[r.kind] + wait(r.id), takeBtn(r.id, ''))).join('') + '</ul>' : '') +
        (gone.length ? '<h5>Убрано</h5><ul class="prof-owned is-gone">' + gone.map(r => row(r, 'gone', p.removed[r.id].join('; ') + (byGm(r.id) ? ', убрал Мастер' : ''), backBtn(r.id))).join('') + '</ul>' : '');
    }
    const giveInput = () => document.querySelector('[data-prof-give]');
    function render() {
      const p = sync(), isSkill = c => c.pool.every(id => byId[id].kind === 'skill');
      const skillBox = document.getElementById('skill-proficiency-choices');
      skillBox.innerHTML = p.choices.filter(isSkill).map(c => choiceHtml(c, p)).join('');
      let h = '<p class="muted small">Отмечено автоматически по расе, классу и предыстории. Владение инструментом не добавляет его в инвентарь.</p>';
      def.groups.filter(([kind]) => kind !== 'skill').forEach(([kind, name]) => {
        const owned = def.catalog.filter(r => r.kind === kind && p.owned[r.id] && p.owned[r.id][0] !== EXTRA);
        if (owned.length) h += `<h4>${esc(name)}</h4><ul class="prof-owned">` + owned.map(r => `<li><span class="prof-nm">${link(r.id)}<small>${esc(p.owned[r.id].join('; ') + wait(r.id))}</small></span>${takeBtn(r.id, chosen(r.id, p) ? 'choice' : '')}</li>`).join('') + '</ul>';
      });
      h += p.choices.filter(c => !isSkill(c)).map(c => choiceHtml(c, p)).join('');
      h += '<p class="muted small">Экзотические, тайные и авторские языки вне автоматических выдач выбирайте по согласованию с Мастером.</p>';
      document.getElementById('proficiency-picker').innerHTML = h;
      ownHtml(p);
      return p;
    }
    function bind(onChange) {
      document.getElementById('charform').addEventListener('change', e => {
        const el = e.target;
        if (el.hasAttribute('data-prof-choice')) {
          const id = el.dataset.profChoice, values = (st.proficiency_choices[id] || []).slice();
          values[+el.dataset.slot] = el.value;
          st.proficiency_choices[id] = values.filter(Boolean); onChange();
        }
      });
      document.getElementById('charform').addEventListener('click', e => {
        const b = e.target.closest('[data-prof-take], [data-prof-back]'); if (!b) return;
        e.preventDefault();
        const id = b.dataset.profTake || b.dataset.profBack, undo = !b.dataset.profTake, box = b.closest('#skills') ? '#skills' : '#sec-prof';
        if (undo) back(id); else take(id);
        onChange();
        // список перерисован: фокус — на ту же вещь (крестик ↔ «Вернуть»), чтобы с клавиатуры не терять место
        const again = [...document.querySelectorAll(box + ' [data-prof-back], ' + box + ' [data-prof-take]')].find(x => (x.dataset.profBack || x.dataset.profTake) === id);
        (again || giveInput() || document.body).focus({preventScroll: true});
      });
      // «Дать»: выбор из подсказок (suggest-pick) или точное название и Enter
      const say = t => { const m = document.querySelector('[data-prof-give-msg]'); if (m) m.textContent = t; };
      const giveName = (el, name) => {
        const q = name.trim().toLocaleLowerCase(), row = q && def.catalog.find(r => r.name.toLocaleLowerCase() === q);
        if (!q) return;
        if (!row) { say('Такого владения на сайте нет — выберите из подсказок.'); return; }
        const text = give(row.id); el.value = ''; onChange(); say(text);
      };
      const inp = giveInput();
      if (inp) {
        (root.SUGGEST_LISTS = root.SUGGEST_LISTS || {})['prof-give'] = () => ({k: def.catalog.map(r => ({v: r.name, h: KIND[r.kind]}))});
        inp.addEventListener('suggest-pick', e => giveName(inp, e.detail.v));
        inp.addEventListener('keydown', e => {      // отмеченную стрелками подсказку берёт сам suggest.js
          if (e.key !== 'Enter' || document.querySelector('.suggest-box:not([hidden]) .suggest-item.active')) return;
          e.preventDefault(); giveName(inp, inp.value);
        });
        inp.addEventListener('input', () => say(''));
      }
    }
    return {resolve, sync, randomize, render, bind, link, take, back, give, skillBtn};
  }
  root.Proficiencies = {create};
})(typeof window !== 'undefined' ? window : globalThis);
