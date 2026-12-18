/* Shared server rules: options contain independently selectable catalog slots. */
window.StartingEquipment = function (rules, catalog, st, owned) {
  const box = document.getElementById('starting-equipment');
  const esc = s => String(s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  let previousClass = st.class;
  function allowed(o) {
    if (!o.requires) return true;
    const p = owned();
    if (p[o.requires]) return true;
    const w = catalog[o.requires.slice(7)];
    return o.requires.startsWith('weapon:') && w && !!p['weapon:' + w.category];
  }
  function sync(random = false) {
    if (!box) return;
    const rule = rules[st.class];
    if (previousClass !== st.class) st.starting_equipment = [];
    previousClass = st.class;
    if (!rule) { box.innerHTML = '<p>Выберите класс.</p>'; return; }
    const pick = xs => xs[random ? Math.floor(Math.random() * xs.length) : 0];
    st.starting_equipment = rule.choices.map((c, i) => {
      const old = (st.starting_equipment || [])[i];
      const n = !random && old && c.options[old.option] && allowed(c.options[old.option]) ? old.option : pick(c.options.map((o,n) => n).filter(n => allowed(c.options[n])));
      return {option:n, items:c.options[n].items.map((s,j) => !random && old?.option === n && s.pool.includes(old.items?.[j]) ? old.items[j] : pick(s.pool))};
    });
    const item = (id,qty) => `${esc(catalog[id].name)} ×${qty}`;
    box.innerHTML = '<p>При первом сохранении эти предметы появятся в инвентаре. Наденьте нужное снаряжение на листе героя.</p>' +
      '<ul>' + rule.fixed.map(s => `<li>${item(s.pool[0],s.qty)}</li>`).join('') + '</ul>' + rule.choices.map((c,i) => {
        const value = st.starting_equipment[i];
        return `<fieldset class="prof-choice"><legend>${esc(c.label)}</legend><label>Вариант<select data-starter-option="${i}">` + c.options.map((o,n) => `<option value="${n}" ${n === value.option ? 'selected' : ''} ${allowed(o) ? '' : 'disabled'}>${esc(o.label)}</option>`).join('') + '</select></label>' +
          c.options[value.option].items.map((s,j) => `<label>Предмет ×${s.qty}<select data-starter-item="${i}" data-slot="${j}">` + s.pool.map(id => `<option value="${id}" ${value.items[j] === id ? 'selected' : ''}>${esc(catalog[id].name)}</option>`).join('') + '</select></label>').join('') + '</fieldset>';
      }).join('');
  }
  box?.addEventListener('change', e => {
    if (e.target.hasAttribute('data-starter-option')) st.starting_equipment[+e.target.dataset.starterOption] = {option:+e.target.value,items:[]};
    if (e.target.hasAttribute('data-starter-item')) st.starting_equipment[+e.target.dataset.starterItem].items[+e.target.dataset.slot] = e.target.value;
    sync();
  });
  return {sync};
};
