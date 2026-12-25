/* Мультикласс в конструкторе героя: какой класс рос на каждом уровне, подклассы и заклинания каждого класса.
   Правила и хранение — turntables/multiclass.py, здесь то же самое для браузера:
     st.class_path — классы по уровням (есть только у героя с двумя и более), st.subclasses, st.spells_by, st.prepared_by — по классам;
     st.class — первый класс, st.level — уровень героя, st.spell_ids и st.prepared_ids — объединения.
   lens(класс, fn) — выполнить fn так, будто у героя только этот класс: st.class, st.subclass, st.level и заклинания на это время его.
   Поэтому страница, написанная для одного класса, работает и с несколькими. У героя с одним классом lens просто зовёт fn. */
(function (root) {
  'use strict';
  const MAX = 20, SHARED = ['fstyle'];
  const uniq = a => [...new Set(a)];
  const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));

  // C — классы по id; o: {ic: значок по имени, req: {класс: [[характеристики]]}, min, names, scores(), mode(), can(), locked(), changed()}
  function create(st, C, o) {
    const ic = o.ic || (() => '');
    let on = '', held = null;
    const obj = k => { if (!st[k] || typeof st[k] !== 'object' || Array.isArray(st[k])) st[k] = {}; return st[k]; };
    const path = () => Array.isArray(st.class_path) && new Set(st.class_path).size > 1 ? st.class_path : null;
    const multi = () => !!path();
    const full = () => path() || (st.class ? Array(st.level).fill(st.class) : []);
    const first = () => (path() || [st.class])[0] || '';
    const count = (p, id) => p.filter(x => x === id).length;
    const heroLv = () => multi() ? path().length : st.level;
    const mine = () => multi() ? uniq(path()).map(id => ({id, sub: (on === id ? st.subclass : obj('subclasses')[id]) || '', level: count(path(), id)}))
      : st.class ? [{id: st.class, sub: st.subclass || '', level: st.level}] : [];
    const lv = id => (mine().find(c => c.id === id) || {level: 0}).level;
    // уровень, с которым действует книжное умение: у самого класса или у своего, который его взял (turntables/class_links.py)
    const has = (book, feat, sub) => Math.max(0, ...mine().map(c => {
      if (c.id === book && (!sub || c.sub === sub)) return c.level;
      const k = book + (sub ? '/' + sub : '') + '|' + feat;
      return Math.max(0, ...[c.id, c.id + '/' + c.sub].map(p => { const at = ((o.taken || {})[p] || {})[k]; return at && c.level >= at[0] ? Math.max(c.level, at[1]) : 0; }));
    }));
    const key = (set, id, one) => SHARED.includes(set) && id && id !== (one || first()) ? `${set}@${id}` : set;
    const label = () => multi() ? mine().map(c => `${C[c.id].name} ${c.level}`).join(' / ') : '';

    // ---- глазами одного класса
    function enter(id) {
      held = {class: st.class, subclass: st.subclass, level: st.level};
      Object.assign(st, {class: id, subclass: obj('subclasses')[id] || '', level: count(path(), id), spell_ids: (obj('spells_by')[id] || []).slice(),
        prepared_ids: (obj('prepared_by')[id] || []).slice()});
      on = id;
    }
    function leave() {
      const put = (k, v, full) => { if (full) obj(k)[on] = v; else delete obj(k)[on]; };
      put('subclasses', st.subclass, st.subclass);
      put('spells_by', st.spell_ids, st.spell_ids.length);
      put('prepared_by', st.prepared_ids, st.prepared_ids.length);
      on = '';
      Object.assign(st, held);
      st.subclass = st.subclasses[first()] || '';
      union();
    }
    function union() {
      const all = k => uniq([].concat(...uniq(path()).map(id => obj(k)[id] || [])));
      st.spell_ids = all('spells_by'); st.prepared_ids = all('prepared_by');
    }
    function lens(id, fn) {
      if (!multi() || !id || on === id) return fn();
      const was = on;
      if (was) leave();
      enter(id);
      try { return fn(); } finally { leave(); if (was) enter(was); }
    }
    const each = fn => mine().map(c => lens(c.id, () => fn(c)));
    const spells = () => multi() ? uniq([].concat(...uniq(path()).map(id => on === id ? st.spell_ids : obj('spells_by')[id] || []))) : st.spell_ids;

    // ---- раскладка уровней
    function setPath(p) {
      const was = mine(), one = first(), ids = uniq(p), old = multi();
      if (!old && was.length) {                      // до сих пор класс был один: всё, что есть, — от него
        st.subclasses = st.subclass ? {[one]: st.subclass} : {};
        st.spells_by = {[one]: st.spell_ids.slice()}; st.prepared_by = {[one]: st.prepared_ids.slice()};
      }
      const styles = {};
      was.forEach(c => SHARED.forEach(s => { const k = key(s, c.id, one); if (st.choices[k]) { styles[c.id + s] = st.choices[k]; delete st.choices[k]; } }));
      ids.forEach(id => SHARED.forEach(s => { if (styles[id + s]) st.choices[key(s, id, p[0])] = styles[id + s]; }));
      ['subclasses', 'spells_by', 'prepared_by'].forEach(k => Object.keys(obj(k)).forEach(id => { if (!ids.includes(id)) delete st[k][id]; }));
      ids.forEach(id => { if (count(p, id) < C[id].subclass_level) delete st.subclasses[id]; });
      st.class = p[0]; st.subclass = st.subclasses[p[0]] || ''; st.level = p.length;
      if (ids.length > 1) { st.class_path = p; union(); return; }
      st.spell_ids = (st.spells_by[p[0]] || []).slice(); st.prepared_ids = (st.prepared_by[p[0]] || []).slice();
      ['class_path', 'subclasses', 'spells_by', 'prepared_by'].forEach(k => delete st[k]);
    }
    const spare = (p, id) => { for (let i = p.length - 1; i >= 0; i--) if (p[i] !== id && count(p, p[i]) > 1) return i; return -1; };      // чей последний уровень можно забрать
    // новый класс забирает последний уровень героя; у героя 1 уровня — прибавляет второй
    function add(id) {
      const p = full().slice(), i = spare(p, id);
      if (i >= 0) { p.splice(i, 1); p.push(id); } else if (!o.locked() && p.length < MAX) p.push(id); else return false;
      setPath(p); return true;
    }
    function step(id, d) {
      const p = full().slice(), last = p.lastIndexOf(id);
      if (o.locked()) {                             // уровень героя задал Мастер: уровни только переходят от класса к классу
        const i = d > 0 ? spare(p, id) : count(p, id) > 1 ? last : -1, ids = uniq(p);
        if (i < 0) return;
        p[i] = d > 0 ? id : ids[(ids.indexOf(id) + ids.length - 1) % ids.length];
      } else if (d > 0) { if (p.length >= MAX) return; p.push(id); } else { if (count(p, id) < 2) return; p.splice(last, 1); }
      setPath(p);
    }
    function drop(id) {
      const p = full(), rest = p.filter(x => x !== id);
      if (id !== p[0] && rest.length) setPath(o.locked() ? p.map(x => x === id ? p[0] : x) : rest);
    }
    function swap(i, j) { const p = full().slice(); [p[i], p[j]] = [p[j], p[i]]; setPath(p); }
    const single = () => { if (multi()) setPath(path().map(() => path()[0])); };
    function setTotal(n) {                          // другая кампания — другой стартовый уровень
      if (!multi()) { st.level = n; return; }
      const p = path().slice(0, n); while (p.length < n) p.push(p[p.length - 1]);
      setPath(p);
    }

    // ---- требования книги: 13 и больше, у нового класса и у всех нынешних
    const need = g => g.map(a => o.names[a]).join(' или ') + ' ' + o.min;
    const missing = id => { const sc = o.scores(); return (o.req[id] || []).filter(g => Math.max(...g.map(a => sc[a])) < o.min)
      .map(g => `${need(g)}, у героя ${Math.max(...g.map(a => sc[a]))}`); };
    const lacks = ids => ids.filter(id => missing(id).length).map(id => `${C[id].name}: ${missing(id).join('; ')}`);
    const bad = () => multi() && o.mode() === 'book' ? lacks(mine().map(c => c.id)) : [];

    // ---- блок «Классы героя»
    let grab = -1;
    function draw(el, cur, busy) {
      const p = path(), can = o.can();
      el.hidden = !p;
      if (!p) { el.innerHTML = ''; grab = -1; return; }
      const rows = mine(), turn = {}, mode = o.mode(), no = bad();
      const last = c => can && o.locked() ? spare(p, c.id) < 0 : p.length >= MAX;
      const btn = (c, d, off) => `<button type="button" data-mc-step="${d}" data-id="${c.id}" aria-label="${d > 0 ? 'Прибавить уровень' : 'Убавить уровень'}: ${esc(C[c.id].name)}"${off ? ' disabled' : ''}>${d > 0 ? '+' : '−'}</button>`;
      el.innerHTML = `<div class="mcl-ed-top"><span>Уровень героя <b>${p.length}</b></span><span class="muted small">сумма уровней классов${can && o.locked() ? '; стартовый уровень задал Мастер' : ''}</span></div>` +
        rows.map((c, n) => {
          const x = C[c.id], open = c.level >= x.subclass_level, s = x.subclasses.find(v => v.id === c.sub);
          return `<div class="mcl-ed-row"><span class="mcl-ic">${ic('k-' + c.id)}</span><span class="mcl-ed-name"><b>${esc(x.name)}</b><small>${n ? 'к' + x.hit_die : 'первый класс, к' + x.hit_die}</small></span>` +
            (open ? `<button type="button" class="btn btn-ghost mcl-ed-sub${s ? '' : ' is-need'}" data-mc-sub="${c.id}" aria-pressed="${cur === c.id}">${esc(s ? s.name : 'Выбрать: ' + x.subclass_label.toLowerCase())}</button>`
              : `<span class="mcl-ed-sub muted small">${esc(x.subclass_label)} с ${x.subclass_level} уровня</span>`) +
            (can ? `<span class="stepper">${btn(c, -1, c.level < 2)}<input value="${c.level}" readonly tabindex="-1" aria-label="${esc('Уровень: ' + x.name)}">${btn(c, 1, last(c))}</span>` +
              `<button type="button" class="icon-btn" data-mc-drop="${c.id}" aria-label="${esc('Убрать класс: ' + x.name)}"${n ? ' title="Убрать класс"' : ' disabled title="Первый класс не убрать: сначала поставьте на 1 уровень другой"'}>×</button>`
              : `<b class="mcl-ed-lv">${c.level}</b>`) + '</div>';
        }).join('') +
        (can ? `<button type="button" class="btn btn-ghost mcl-ed-add" data-mc-add aria-expanded="${!!busy}">${busy ? 'Не добавлять' : '+ Добавить класс'}</button>` : '') +
        '<div><div class="trk-label">Порядок уровней</div><ol class="mcl-path">' + p.map((id, i) => {
          turn[id] = (turn[id] || 0) + 1;
          const inner = `${ic('k-' + id)}<b>${i + 1}</b><small>${esc(C[id].name)} ${turn[id]}</small>`;
          return `<li${grab === i ? ' class="on"' : ''}>` + (can ? `<button type="button" draggable="true" data-mc-lv="${i}" aria-pressed="${grab === i}" aria-label="${i + 1} уровень: ${esc(C[id].name)}">${inner}</button>` : inner) + '</li>';
        }).join('') + '</ol></div>' +
        `<p class="muted small" role="status">${!can ? 'Раскладку уровней по классам меняет Мастер.' : grab >= 0 ? 'Теперь нажмите уровень, с которым поменять местами.'
          : 'Чтобы поменять уровни местами, перетащите плитку или нажмите одну, потом другую. Первый уровень даёт спасброски, все владения класса, снаряжение и полную кость хитов.'}</p>` +
        (mode === 'off' ? '<p class="mcl-ed-bad small">Мультикласс в этой кампании выключен.</p>'
          : mode === 'free' ? '<p class="muted small">Характеристики не проверяются: в кампании стоит «Свободно».</p>'
          : no.length ? `<p class="mcl-ed-bad small">По книге не хватает характеристик. ${esc(no.join('. '))}.</p>`
          : `<p class="mcl-ed-ok small">✓ Требования книги выполнены: ${esc(uniq(rows.flatMap(c => (o.req[c.id] || []).map(need))).join(', '))}.</p>`);
    }
    function bind(el, act) {
      const focus = q => { const b = el.querySelector(q); if (b) b.focus({preventScroll: true}); };
      el.addEventListener('click', e => {
        const b = e.target.closest('button'); if (!b) return;
        const d = b.dataset;
        if (d.mcSub) { act.sub(d.mcSub); return; }
        if ('mcAdd' in d) { act.add(); focus('[data-mc-add]'); return; }
        if (d.mcStep) { step(d.id, +d.mcStep); o.changed(); focus(`[data-mc-step="${d.mcStep}"][data-id="${d.id}"]`); return; }
        if (d.mcDrop) { drop(d.mcDrop); o.changed(); focus('[data-mc-add]'); return; }
        if (d.mcLv) {
          const i = +d.mcLv;
          if (grab < 0) grab = i; else { if (grab !== i) swap(grab, i); grab = -1; }
          o.changed(); focus(`[data-mc-lv="${i}"]`);
        }
      });
      el.addEventListener('keydown', e => { if (e.key === 'Escape' && grab >= 0) { grab = -1; o.changed(); } });
      el.addEventListener('dragstart', e => { const b = e.target.closest && e.target.closest('[data-mc-lv]'); if (b) { grab = +b.dataset.mcLv; e.dataTransfer.effectAllowed = 'move'; e.dataTransfer.setData('text/plain', b.dataset.mcLv); } });
      el.addEventListener('dragover', e => { if (grab >= 0 && e.target.closest('[data-mc-lv]')) e.preventDefault(); });
      el.addEventListener('drop', e => { const b = e.target.closest('[data-mc-lv]'); if (!b || grab < 0) return; e.preventDefault(); const i = +b.dataset.mcLv; if (i !== grab) swap(grab, i); grab = -1; o.changed(); });
      el.addEventListener('dragend', () => { if (grab >= 0) { grab = -1; o.changed(); } });
    }
    return {multi, path, mine, first, lv, has, heroLv, key, label, lens, each, spells, add, step, drop, swap, single, setTotal, missing, lacks, bad, need: id => (o.req[id] || []).map(need).join(', '), draw, bind};
  }
  root.MultiClass = {create};
})(typeof window !== 'undefined' ? window : globalThis);
