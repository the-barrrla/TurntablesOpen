/* Выборы владений: декларативные правила приходят с сервера (proficiencies.py).
   Чистый resolver проверяется на совпадение с сервером в tests/test_proficiencies.py. */
(function (root) {
  'use strict';
  const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  function create(def, st) {
    const byId = Object.fromEntries(def.catalog.map(x => [x.id, x]));
    st.proficiency_ids = st.proficiency_ids || [];
    st.proficiency_choices = st.proficiency_choices || {};
    st.proficiency_version = 1;
    function resolve() {
      const keys = [`class:${st.class || ''}`, `race:${st.race || ''}`, `sub:${st.race || ''}:${st.subrace || ''}`, `bg:${st.background || ''}`].concat((st.feats || []).map(f => 'feat:' + f));
      Object.entries(def.rules).forEach(([key, src]) => { if (src.cls && src.cls === st.class && !(st.choices?.tce_ranger || []).includes(src.excludes) && (!src.sub || src.sub === st.subclass) && (+st.level || 1) >= src.level) keys.push(key); });
      const fixed = {}, choices = [], notes = [];
      keys.forEach(key => {
        const src = def.rules[key]; if (!src) return;
        if (src.note) notes.push(src.note);
        src.fixed.forEach(id => {
          if (fixed[id] && ['skill', 'tool'].includes(byId[id].kind)) choices.push({id:'replace:' + key + ':' + id, n:1,
            pool:def.catalog.filter(x => x.kind === byId[id].kind).map(x => x.id), optional:false,
            label:src.name + ': замена повторного владения «' + byId[id].name + '»'});
          (fixed[id] = fixed[id] || []).push(src.name);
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
      st.proficiency_ids.filter(id => byId[id]).forEach(id => { if (!owned[id]) owned[id] = ['Дополнительно / прежняя запись']; });
      return {fixed, owned, choices, selected, pending, notes};
    }
    function sync() {
      const p = resolve();
      st.proficiency_choices = Object.fromEntries(Object.entries(p.selected).filter(([, v]) => v.length));
      st.skills = Object.keys(p.owned).filter(x => x.startsWith('skill:') && !p.fixed[x]).map(x => x.slice(6));
      st.proficiency_skills_snapshot = st.skills.slice();
      const dwarf = { 'tool:smiths-tools':'smith', 'tool:brewers-supplies':'brewer', 'tool:masons-tools':'mason' };
      st.choices = st.choices || {}; delete st.choices.dwarf_tool; delete st.choices.skilled_skills;
      const tool = (p.selected['race:dwarf:tools'] || [])[0];
      if (tool) st.choices.dwarf_tool = [dwarf[tool]];
      return p;
    }
    function randomize(kind) {
      let p = resolve();
      p.choices.filter(c => !kind || byId[c.pool[0]].kind === kind).forEach(c => delete st.proficiency_choices[c.id]);
      p = resolve();
      p.choices.forEach(c => {
        if (kind && byId[c.pool[0]].kind !== kind) return;
        const owned = resolve().owned;
        const pool = c.pool.filter(id => !owned[id] && (byId[id].kind !== 'language' || byId[id].group === 'обычный' || c.pool.length <= 2));
        for (let i = pool.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [pool[i], pool[j]] = [pool[j], pool[i]]; }
        st.proficiency_choices[c.id] = pool.slice(0, c.optional ? 0 : c.n);
      });
      return sync();
    }
    const link = id => `<a href="/wiki/${encodeURIComponent(byId[id].wiki)}" target="_blank" rel="noopener" title="${esc(byId[id].description)}">${esc(byId[id].name)}</a>`;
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
    function render() {
      const p = sync(), isSkill = c => c.pool.every(id => byId[id].kind === 'skill');
      const skillBox = document.getElementById('skill-proficiency-choices');
      skillBox.innerHTML = p.choices.filter(isSkill).map(c => choiceHtml(c, p)).join('');
      let h = '<p class="muted small">Отмечено автоматически по расе, классу и предыстории. Владение инструментом не добавляет его в инвентарь.</p>';
      def.groups.filter(([kind]) => kind !== 'skill').forEach(([kind, name]) => {
        const owned = def.catalog.filter(r => r.kind === kind && p.owned[r.id]);
        if (owned.length) h += `<h4>${esc(name)}</h4><ul class="prof-owned">` + owned.map(r => `<li>${link(r.id)} <small class="muted">${esc(p.owned[r.id].join('; '))}</small></li>`).join('') + '</ul>';
      });
      h += p.choices.filter(c => !isSkill(c)).map(c => choiceHtml(c, p)).join('');
      h += '<p class="muted small">Экзотические, тайные и авторские языки вне автоматических выдач выбирайте по согласованию с Мастером.</p>';
      document.getElementById('proficiency-picker').innerHTML = h;
      // Не перерисовываем раскрытый дополнительный список при каждом вводе поиска.
      const extra = document.getElementById('proficiency-extra');
      if (!extra.dataset.ready) {
        extra.dataset.ready = '1';
        extra.innerHTML = '<p class="muted small">Для обучения в игре, особых умений и договорённостей с Мастером. Эти владения идут сверх выборов выше.</p><label>Найти владение <input type="search" data-prof-search placeholder="Язык, инструмент, оружие, навык…"></label><label>Добавить <select data-prof-add aria-label="Дополнительное владение"><option value="">— выберите —</option>' + def.groups.map(([kind, name]) => `<optgroup label="${esc(name)}">` + def.catalog.filter(r => r.kind === kind).map(r => `<option value="${esc(r.id)}">${esc(r.name)}</option>`).join('') + '</optgroup>').join('') + '</select></label><ul data-prof-extras></ul>';
      }
      extra.querySelector('[data-prof-extras]').innerHTML = st.proficiency_ids.filter(id => byId[id]).map(id => `<li>${link(id)} <button type="button" class="linkbtn" data-prof-remove="${esc(id)}" aria-label="Убрать ${esc(byId[id].name)}">×</button></li>`).join('');
      return p;
    }
    function bind(onChange) {
      document.getElementById('charform').addEventListener('change', e => {
        const el = e.target;
        if (el.hasAttribute('data-prof-choice')) {
          const id = el.dataset.profChoice, values = (st.proficiency_choices[id] || []).slice();
          values[+el.dataset.slot] = el.value;
          st.proficiency_choices[id] = values.filter(Boolean); onChange();
        } else if (el.hasAttribute('data-prof-add') && el.value) {
          if (!st.proficiency_ids.includes(el.value)) st.proficiency_ids.push(el.value);
          el.value = ''; onChange();
        }
      });
      document.getElementById('charform').addEventListener('click', e => {
        const b = e.target.closest('[data-prof-remove]'); if (!b) return;
        st.proficiency_ids = st.proficiency_ids.filter(x => x !== b.dataset.profRemove); onChange();
      });
      document.getElementById('charform').addEventListener('input', e => {
        if (!e.target.hasAttribute('data-prof-search')) return;
        const q = e.target.value.toLocaleLowerCase();
        document.querySelectorAll('[data-prof-add] option[value]').forEach(o => { o.hidden = !!o.value && !o.textContent.toLocaleLowerCase().includes(q); });
      });
    }
    return {resolve, sync, randomize, render, bind, link};
  }
  root.Proficiencies = {create};
})(typeof window !== 'undefined' ? window : globalThis);
