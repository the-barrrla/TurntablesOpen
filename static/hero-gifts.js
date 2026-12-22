/* «Дать или убрать» у одного героя: сопротивление, заклинание расы, боевой стиль. Правила — turntables/hero_gifts.py, здесь то же
   самое для редактора: st.hero_removed — что убрано (может и игрок), st.hero_given — что дал Мастер, st.hero_removed_gm — что убрал
   сам Мастер: вернуть это игрок может только через его решение. */
(function (root) {
  'use strict';
  const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
  const cap = s => s.charAt(0).toUpperCase() + s.slice(1);
  function create(def, st, gm) {
    ['hero_removed', 'hero_given'].forEach(k => { if (!Array.isArray(st[k])) st[k] = []; });
    const TO = Object.fromEntries(def.dtypes), AB = Object.fromEntries(def.casting), STYLE = Object.fromEntries(def.styles);
    const names = {k: []};                      // подсказки поля «Заклинание»: заполняются, когда пришёл список заклинаний
    let spells = {}, kept = [], places = 0;     // kept — стили, выбранные до «Убрать»: «Вернуть» ставит их на место; places — мест стиля у класса
    const racial = () => def.races[`${st.race || ''}:${st.subrace || ''}`] || def.races[`${st.race || ''}:`] || [];
    const cut = id => st.hero_removed.includes(id);
    const has = id => st.hero_given.includes(id);
    const byGm = id => !gm && (st.hero_removed_gm || []).includes(id);      // только игроку: это убирал Мастер
    function given() {
      return st.hero_given.map(id => {
        const [kind, ...rest] = id.split(':');
        if (kind === 'resist') return {id, kind, ref: rest[0], name: rest[0]};
        if (kind !== 'spell') return {id, kind, ref: '', name: 'боевой стиль'};
        const ab = rest.pop(), ref = rest.join(':');
        return {id, kind, ref, ab, name: (spells[ref] || {}).name || 'заклинание'};
      });
    }
    const gone = () => racial().filter(x => cut(x.id)).map(x => x.id).concat(places && cut('style') ? ['style'] : []);

    // ---- расчёт редактора: строки выборов без убранного и с данным (как hero_gifts.strip, class_rows, rows)
    const classRows = rows => cut('style') ? rows.filter(r => r.set !== 'fstyle') : rows;
    const raceRows = rows => rows.filter(r => !r.set || !cut('spell:' + r.set)).map(r => !r.always ? r : Object.assign({}, r, {
      always: Object.fromEntries(Object.entries(r.always).map(([lv, ids]) => [lv, ids.filter(i => !cut('spell:' + i))]))}));
    function rows() {
      const out = [], sp = given().filter(x => x.kind === 'spell').map(x => x.ref);
      if (sp.length) out.push({lvl: 1, set: null, n: 0, feature: def.gift, granted: {1: sp}});
      if (has('style')) out.push({lvl: 1, set: 'fstyle', n: 1, only: Object.keys(STYLE), feature: def.gift});
      return out;
    }

    // ---- раздел редактора
    const box = () => document.getElementById('sec-gifts');
    const xBtn = (id, name) => `<button type="button" class="gft-x" data-gft-take="${esc(id)}" title="Убрать у этого героя" aria-label="${esc('Убрать: ' + name)}">×</button>`;
    const backBtn = (id, name) => `<button type="button" class="gft-back" data-gft-back="${esc(id)}" aria-label="${esc('Вернуть: ' + name)}">Вернуть</button>`;
    const dropBtn = (id, name) => `<button type="button" class="gft-x" data-gft-drop="${esc(id)}" title="Забрать" aria-label="${esc('Забрать: ' + name)}">×</button>`;
    const li = (cls, name, small, btn) => `<li${cls ? ` class="${cls}"` : ''}><span class="gft-nm"><b>${esc(name)}</b><small>${esc(small)}</small></span>${btn}</li>`;
    const own = (id, name, small) => cut(id) ? li('is-gone', name, small + (byGm(id) ? ', убрал Мастер' : ', убрано'), backBtn(id, name))
      : li('', name, small + (byGm(id) ? ', решит Мастер' : ''), xBtn(id, name));
    const gift = (x, name, small) => li('is-given', name, small, gm ? dropBtn(x.id, name) : '');
    // classStyles — строки класса и подкласса с местом боевого стиля на этом уровне, ability — характеристика заклинаний класса
    function render(classStyles, ability) {
      places = classStyles.reduce((s, r) => s + (r.n || 0), 0);
      const el = box(); if (!el) return;
      const mine = given(), put = (k, html, none) => { el.querySelector(`[data-gft-list="${k}"]`).innerHTML = html ? `<ul class="gft-list">${html}</ul>` : `<p class="muted small gft-none">${none}</p>`; };
      const noRace = st.race ? '' : 'Раса ещё не выбрана.';
      const from = x => x.src + (x.lvl > 1 ? `, с ${x.lvl} уровня` : '');
      put('resist', racial().filter(x => x.kind === 'resist').map(x => own(x.id, cap(x.name), x.src)).join('') +
        mine.filter(x => x.kind === 'resist').map(x => gift(x, cap(x.name), 'дал Мастер')).join(''), noRace || 'Раса сопротивлений не даёт.');
      put('spell', racial().filter(x => x.kind === 'spell').map(x => own(x.id, x.name, from(x))).join('') +
        mine.filter(x => x.kind === 'spell').map(x => gift(x, x.name, 'дал Мастер, ' + (AB[x.ab] || ''))).join(''), noRace || 'У расы заклинаний нет.');
      const n = places, list = (st.choices.fstyle || []).map(i => STYLE[i]).filter(Boolean);
      const label = (xs, all) => xs.length ? xs.join(', ') : all > 1 ? 'Стили не выбраны' : 'Стиль не выбран';
      put('style', (n ? own('style', cut('style') ? kept.map(i => STYLE[i]).join(', ') || 'Боевой стиль' : label(list.slice(0, n), n), 'от класса' + (n > 1 ? `, мест: ${n}` : '')) : '') +
        mine.filter(x => x.kind === 'style').map(x => gift(x, label(list.slice(cut('style') ? 0 : n), 1), 'дал Мастер')).join(''), st['class'] ? 'Класс боевого стиля не даёт.' : 'Класс ещё не выбран.');
      const ab = el.querySelector('#gft-ab');
      if (ab && !ab.dataset.touched) ab.value = AB[ability] ? ability : 'cha';
    }
    const summary = () => { const g = gone().length, d = st.hero_given.length;
      return {text: [g && `убрано: ${g}`, d && `дано: ${d}`].filter(Boolean).join(', ') || 'ничего не менялось', filled: !!(g || d)}; };

    function drop(id, classN) {
      if (id === 'style') st.choices.fstyle = (st.choices.fstyle || []).slice(0, cut('style') ? 0 : classN);
      st.hero_given = st.hero_given.filter(x => x !== id);
    }
    function take(id, classN) {
      if (id === 'style') { const all = st.choices.fstyle || []; kept = all.slice(0, classN); st.choices.fstyle = all.slice(classN); }
      st.hero_removed.push(id);
    }
    function back(id) {
      if (id === 'style') { st.choices.fstyle = kept.concat((st.choices.fstyle || []).filter(x => !kept.includes(x))); kept = []; }
      st.hero_removed = st.hero_removed.filter(x => x !== id);
    }
    // «Дать» → что ответить под полем
    function give(kind, v, ab) {
      if (kind === 'resist') {
        if (!v) return 'Выберите вид урона.';
        const id = 'resist:' + v, race = racial().some(x => x.id === id);
        if (race && cut(id)) { back(id); return `Возвращено: сопротивление ${TO[v]}.`; }
        if (race || has(id)) return `Сопротивление ${TO[v]} у героя уже есть.`;
        st.hero_given.push(id);
        return `Дано: сопротивление ${TO[v]}.`;
      }
      if (kind === 'spell') {
        const q = String(v || '').trim().toLocaleLowerCase(), sp = q && Object.values(spells).find(s => s.name.toLocaleLowerCase() === q);
        if (!sp) return q ? 'Такого заклинания на сайте нет. Выберите из подсказок.' : 'Впишите название заклинания.';
        const id = 'spell:' + sp.id, race = racial().some(x => x.id === id), old = given().find(x => x.kind === 'spell' && x.ref === sp.id);
        if (race && cut(id)) { back(id); return `Возвращено: «${sp.name}».`; }
        if (race || (old && old.ab === ab)) return `«${sp.name}» у героя уже есть.`;
        st.hero_given = st.hero_given.filter(x => !old || x !== old.id).concat(`${id}:${ab}`);
        return old ? `«${sp.name}»: теперь ${AB[ab]}.` : `Дано: «${sp.name}», ` + (sp.level ? 'раз за долгий отдых без ячейки.' : 'сколько угодно раз.');
      }
      if (has('style')) return 'Место от Мастера уже есть.';
      const taken = st.choices.fstyle || [];
      if (v && taken.includes(v)) return `«${STYLE[v]}» у героя уже есть.`;
      st.hero_given.push('style');
      if (v) st.choices.fstyle = taken.concat(v);
      return v ? `Дано: «${STYLE[v]}».` : 'Место дано. Стиль выбирают в «Выборах класса».';
    }

    function bind(onChange, classN) {
      const el = box(); if (!el) return;
      const says = [...el.querySelectorAll('[role=status]')].map(m => [m, m.textContent]);      // подсказка поля до первого «Дать»
      // список перерисован: фокус — на ту же вещь (крестик ↔ «Вернуть»), чтобы с клавиатуры не терять место
      const focus = id => { const b = [...el.querySelectorAll('[data-gft-take], [data-gft-back]')].find(x => (x.dataset.gftTake || x.dataset.gftBack) === id);
        (b || el.querySelector('.acc-head')).focus({preventScroll: true}); };
      const doGive = kind => {
        const f = el.querySelector(`[data-gft-form="${kind}"]`), inp = f.querySelector('[data-gft-v]'), ab = f.querySelector('#gft-ab');
        const before = st.hero_given.join() + st.hero_removed.join(), text = give(kind, inp.value, ab && ab.value);
        if (st.hero_given.join() + st.hero_removed.join() !== before) { inp.value = ''; onChange(); }
        f.querySelector('[role=status]').textContent = text;
      };
      el.addEventListener('click', e => {
        const g = e.target.closest('[data-gft-give]'), b = e.target.closest('[data-gft-take], [data-gft-back], [data-gft-drop]');
        if (g) { doGive(g.dataset.gftGive); return; }
        if (!b) return;
        const d = b.dataset, id = d.gftTake || d.gftBack || d.gftDrop;
        if (d.gftTake) take(id, classN()); else if (d.gftBack) back(id); else drop(id, classN());
        says.forEach(([m, text]) => { m.textContent = text; });
        onChange(); focus(id);
      });
      const sp = el.querySelector('#gft-spell'), ab = el.querySelector('#gft-ab');
      if (ab) ab.addEventListener('change', () => { ab.dataset.touched = '1'; });
      if (!sp) return;
      (root.SUGGEST_LISTS = root.SUGGEST_LISTS || {})['gift-spells'] = () => names;
      sp.addEventListener('keydown', e => {      // отмеченную стрелками подсказку берёт сам suggest.js
        if (e.key !== 'Enter' || document.querySelector('.suggest-box:not([hidden]) .suggest-item.active')) return;
        e.preventDefault(); doGive('spell');
      });
    }
    function setSpells(all) {
      spells = Object.fromEntries(all.map(s => [s.id, s]));
      names.k.splice(0, names.k.length, ...all.map(s => ({v: s.name, a: [s.en].filter(Boolean), h: s.level ? `${s.level} круг` : 'заговор'})));
    }
    return {classRows, raceRows, rows, render, summary, take, back, drop, give, bind, setSpells};
  }
  root.HeroGifts = {create};
})(typeof window !== 'undefined' ? window : globalThis);
