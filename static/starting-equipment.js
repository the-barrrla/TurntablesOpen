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
    if (!rule) {      // свой класс из мастерской: готового набора у него нет
      box.innerHTML = st.class ? '<p>У этого класса нет готового набора. При первом сохранении в инвентаре появится снаряжение предыстории, остальное впишите ниже.</p>' : '<p>Выберите класс.</p>';
      return;
    }
    const pick = xs => xs[random ? Math.floor(Math.random() * xs.length) : 0];
    st.starting_equipment = rule.choices.map((c, i) => {
      const old = (st.starting_equipment || [])[i];
      const n = !random && old && c.options[old.option] && allowed(c.options[old.option]) ? old.option : pick(c.options.map((o,n) => n).filter(n => allowed(c.options[n])));
      return {option:n, items:c.options[n].items.map((s,j) => !random && old?.option === n && s.pool.includes(old.items?.[j]) ? old.items[j] : pick(s.pool))};
    });
    const item = (id,qty) => `${esc(catalog[id].name)} ×${qty}`;
    const fixedPacks = rule.fixed.map(s => pack(s.pool[0])).join('');
    box.innerHTML = '<p>При первом сохранении эти предметы появятся в инвентаре. Наденьте нужное снаряжение на листе героя.</p>' +
      '<ul>' + rule.fixed.map(s => `<li>${item(s.pool[0],s.qty)}</li>`).join('') + '</ul>' + fixedPacks + rule.choices.map((c,i) => {
        const value = st.starting_equipment[i];
        return `<fieldset class="prof-choice"><legend>${esc(c.label)}</legend><label>Вариант<select data-starter-option="${i}">` + c.options.map((o,n) => `<option value="${n}" ${n === value.option ? 'selected' : ''} ${allowed(o) ? '' : 'disabled'}>${esc(o.label)}</option>`).join('') + '</select></label>' +
          c.options[value.option].items.map((s,j) => `<label>Предмет ×${s.qty}<select data-starter-item="${i}" data-slot="${j}">` + s.pool.map(id => `<option value="${id}" ${value.items[j] === id ? 'selected' : ''}>${esc(catalog[id].name)}</option>`).join('') + '</select></label>').join('') +
          value.items.map(pack).join('') + '</fieldset>';
      }).join('');
  }
  // набор: что в нём лежит — он разложится по сумке сам (turntables/starting_equipment.unpacked)
  const plural = (n, one, few, many) => { const a = n % 100, b = a % 10; return a > 10 && a < 20 ? many : b === 1 ? one : b >= 2 && b <= 4 ? few : many; };
  const sprite = () => (document.querySelector('svg.ic use')?.getAttribute('href') || '').split('#')[0];
  function pack(id) {
    const p = catalog[id];
    if (!p || !p.contents) return '';
    const n = p.contents.length, ic = sprite() ? `<svg class="ic" aria-hidden="true" focusable="false"><use href="${sprite()}#u-backpack"></use></svg> ` : '';
    return `<div class="pk-se"><p class="pk-se-h">${ic}<b>Что внутри ${esc(p.name.replace(/^Набор/, 'набора'))}</b> <span class="muted small">${n} ${plural(n, 'вещь', 'вещи', 'вещей')} · ${String(p.weight).replace('.', ',')} фнт.</span></p>` +
      '<ul class="pk-chips">' + p.contents.map(([i, q]) => `<li>${esc(catalog[i] ? catalog[i].name : i)}${q > 1 ? ` <b>×${q}</b>` : ''}</li>`).join('') + '</ul>' +
      '<p class="muted small">При сохранении набор сам разложится по сумке: каждую вещь можно будет тратить и отдавать отдельно.</p></div>';
  }
  box?.addEventListener('change', e => {
    if (e.target.hasAttribute('data-starter-option')) st.starting_equipment[+e.target.dataset.starterOption] = {option:+e.target.value,items:[]};
    if (e.target.hasAttribute('data-starter-item')) st.starting_equipment[+e.target.dataset.starterItem].items[+e.target.dataset.slot] = e.target.value;
    sync();
  });
  return {sync};
};
