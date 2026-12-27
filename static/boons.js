/* Дары (turntables/boons.py): страница Мастера — выдать, приготовить, забрать, собрать свой; лист — выбор внутри дара;
   у игрока на любой странице — сцена вручения (static/boon-scene.js), один раз. */
(function () {
  'use strict';
  const doc = document, $ = (s, r) => (r || doc).querySelector(s), $$ = (s, r) => Array.from((r || doc).querySelectorAll(s));
  const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'})[c]);
  const ic = n => window.ic ? window.ic(n) : '';
  const csrf = () => (window.LIVE && LIVE.csrf) || ($('input[name=csrf_token]') || {}).value || '';
  function send(url, data) {
    const fd = new FormData(); fd.set('csrf_token', csrf()); Object.keys(data || {}).forEach(k => fd.set(k, typeof data[k] === 'string' ? data[k] : JSON.stringify(data[k])));
    return fetch(url, {method: 'POST', body: fd, credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}})
      .then(r => r.json().catch(() => ({ok: false, error: 'Сервер не ответил. Обновите страницу.'})), () => ({ok: false, error: 'Нет связи с сервером.'}));
  }
  const say = t => { if (window.Toast && Toast.error) Toast.error(t); };
  const fresh = () => { if (window.liveRefreshNow) liveRefreshNow(); else location.reload(); };
  const sure = (q, yes) => window.sure ? window.sure(q, yes) : Promise.resolve(confirm(q));
  const page = () => $('#bn-page'), data = () => JSON.parse($('#bn-data').textContent);
  const act = (what, body) => send(page().dataset.act, {act: what, body: body || {}});

  /* ================= поля ================= */
  let uid = 0;
  const opts = (list, cur, empty) => (empty ? `<option value="">${esc(empty)}</option>` : '') + list.map(o => `<option value="${esc(o[0])}"${String(o[0]) === String(cur == null ? '' : cur) ? ' selected' : ''}>${esc(o[1])}</option>`).join('');
  const sel = (n, t, list, cur, empty) => `<div class="bn-f"><label for="bnf${++uid}">${esc(t)}</label><select id="bnf${uid}" data-ps-fluid data-n="${n}">${opts(list, cur, empty)}</select></div>`;
  const inp = (n, t, cur, more) => `<div class="bn-f"><label for="bnf${++uid}">${esc(t)}</label><input id="bnf${uid}" data-n="${n}" value="${esc(cur == null ? '' : cur)}" ${more || ''}></div>`;
  const seg = (n, t, list, cur) => `<div class="bn-f"><span class="bn-lab">${esc(t)}</span><div class="seg radio-seg" role="radiogroup" aria-label="${esc(t)}">${list.map(o => `<label><input type="radio" name="${n}" value="${esc(o[0])}"${o[0] === cur ? ' checked' : ''}><span>${esc(o[1])}</span></label>`).join('')}</div></div>`;
  const val = (box, n) => { const x = $(`[data-n="${n}"]`, box); return x ? x.value.trim() : ''; };
  const chosen = (box, n) => { const x = $(`input[name="${n}"]:checked`, box); return x ? x.value : ''; };

  function dialog(cls, html) {
    const d = doc.createElement('dialog'); d.className = 'modal bn bn-dlg ' + cls; d.setAttribute('aria-labelledby', 'bn-dlg-t'); d.innerHTML = html; doc.body.appendChild(d);
    d.addEventListener('close', () => d.remove());
    d.addEventListener('click', e => { if (e.target.closest('[data-x]')) d.close(); });
    d.showModal(); return d;
  }

  /* ================= выдать или приготовить ================= */
  function give(key, was) {
    const D = data(), b = D.book.find(x => x.key === key), w = was || {}; if (!b) { say('Такого дара в справочнике уже нет.'); return; }
    const days = w.term_days || b.days || '', kind = w.term_kind || (b.days ? 'days' : 'none');
    const d = dialog('k-' + b.kind, `<form autocomplete="off"><div class="bn-dlg-head"><i class="bn-ic" aria-hidden="true">${ic(b.icon)}</i><div><h2 id="bn-dlg-t">${esc(b.name)}</h2>${b.uses ? `<small>${esc(b.uses)}</small>` : ''}</div></div>
      <div class="bn-dlg-b"><p>${esc(b.text)}${b.hand ? ` <span class="muted">За столом: ${esc(b.hand)}.</span>` : ''}</p>
        <div class="bn-f"><span class="bn-lab">Кому</span><div class="bn-plates">${D.party.map(h => `<label class="check"><input type="checkbox" name="hero" value="${h.id}"${(w.heroes || []).includes(h.id) ? ' checked' : ''}><span>${esc(h.name)}</span></label>`).join('') || '<p class="muted">В кампании нет героев.</p>'}</div></div>
        <p class="bn-need" data-warn hidden></p><div class="bn-2" data-pick hidden></div>
        ${seg('giver_kind', 'От кого', D.givers, w.giver_kind || 'god')}
        <div class="bn-2">${inp('giver', 'Имя дарителя', w.giver, 'maxlength="80" list="bn-givers"')}${inp('why', 'За что', w.why, 'maxlength="200"')}</div><datalist id="bn-givers"></datalist>
        <div class="bn-2">${seg('term_kind', 'Срок', [['none', 'Без срока'], ['days', 'Дни'], ['event', 'До события']], kind)}
          <div data-term="days">${inp('term_days', 'Сколько дней', days, 'type="number" min="1" max="36500" inputmode="numeric"')}</div><div data-term="event">${inp('term_text', 'До какого события', w.term_text, 'maxlength="120"')}</div></div>
        ${D.clock ? '' : '<p class="muted" data-term="days">Дни пойдут, когда вы включите время мира.</p>'}
        <div class="bn-plates"><label class="check"><input type="checkbox" name="tv"${w.tv ? ' checked' : ''}><span>Показать на телевизоре</span></label><label class="check"><input type="checkbox" name="secret"${w.secret ? ' checked' : ''}><span>Втайне от отряда</span></label></div>
        <p class="bn-err" role="alert"></p></div>
      <div class="bn-foot"><button type="button" class="btn btn-ghost bn-left" data-x>Отмена</button><button type="button" class="btn btn-ghost" data-go="${w.id ? 'edit' : 'prepare'}">${w.id ? 'Сохранить' : 'Приготовить'}</button>${w.id ? '' : '<button class="btn" data-go="give">Вручить</button>'}</div></form>`);
    const f = $('form', d), heroes = () => $$('input[name=hero]:checked', d).map(x => +x.value); let asked = '';
    function terms() { const k = chosen(d, 'term_kind'); $$('[data-term]', d).forEach(x => { x.hidden = x.dataset.term !== k; }); }
    function givers() { $('#bn-givers', d).innerHTML = chosen(d, 'giver_kind') === 'faction' ? D.factions.map(n => `<option value="${esc(n)}">`).join('') : ''; }
    function picks() {
      const ids = heroes(), box = $('[data-pick]', d), w1 = $('[data-warn]', d), many = D.party.filter(h => ids.includes(h.id)), t = [];
      if (b.kind === 'epic' && many.some(h => h.level < 20)) t.push('По книге эпический дар получает герой 20 уровня. Вручить можно и раньше.');
      if (b.kind === 'blessing') many.filter(h => h.bless && !h.has.includes(b.key)).forEach(h => t.push(`${h.name}: благословение уже есть. По книге их обычно одно.`));
      if (b.pick && ids.length !== 1) t.push(ids.length ? 'Выбор внутри дара сделают сами игроки.' : '');
      w1.textContent = t.filter(Boolean).join(' '); w1.hidden = !w1.textContent;
      if (!b.pick || ids.length !== 1) { box.hidden = true; box.innerHTML = ''; asked = ''; return; }
      if (asked === key + ids[0]) return; asked = key + ids[0];
      fetch(`${page().dataset.options}?key=${encodeURIComponent(key)}&hero=${ids[0]}`, {credentials: 'same-origin'}).then(r => r.json()).then(j => {
        if (asked !== key + ids[0]) return; const p = w.pick || {}, cur = {item: p.item, foe: p.foe, spell: p.spell, plane: p.plane, ab1: (p.ab || [])[0], ab2: (p.ab || []).slice(-1)[0], feat: p.feat, ab: Array.isArray(p.ab) ? '' : p.ab};
        box.innerHTML = j.fields.map((x, i) => { const h = sel(x.n, x.t, x.o, cur[x.n], i ? 'Выберите' : 'Выберет игрок'); return x.by ? h.replace('class="bn-f"', `class="bn-f" hidden data-by="${esc(JSON.stringify(x.by))}"`) : h; }).join('');
        box.hidden = !j.fields.length; by(box);
      }).catch(() => {});
    }
    d.addEventListener('change', e => { const n = e.target.name; terms(); givers(); if (n === 'secret' && e.target.checked) $('input[name=tv]', d).checked = false; if (n === 'tv' && e.target.checked) $('input[name=secret]', d).checked = false; if (n === 'hero') picks(); by(d); });
    function go(what) {
      const pick = {}; $$('[data-pick] [data-n]', d).forEach(x => { if (!x.closest('.bn-f').hidden) pick[x.dataset.n] = x.value; });
      const body = {id: w.id, key, heroes: heroes(), pick, giver_kind: chosen(d, 'giver_kind'), giver: val(d, 'giver'), why: val(d, 'why'), term_kind: chosen(d, 'term_kind'), term_days: val(d, 'term_days'), term_text: val(d, 'term_text'),
        tv: $('input[name=tv]', d).checked, secret: $('input[name=secret]', d).checked};
      run(d, what, body);
    }
    f.addEventListener('submit', e => { e.preventDefault(); go(w.id ? 'edit' : 'give'); });
    $$('[data-go]', d).forEach(x => x.addEventListener('click', e => { e.preventDefault(); go(x.dataset.go); }));
    terms(); givers(); picks();
  }
  function run(d, what, body) {
    if (d.busy) return; d.busy = true; const err = $('.bn-err', d); err.textContent = '';
    act(what, body).then(j => { d.busy = false; if (!j.ok) { err.textContent = j.error || 'Не получилось.'; err.scrollIntoView({block: 'nearest'}); return; } d.close(); fresh(); });
  }
  // «Характеристика +1» — только у черт, которые её дают
  function by(root) {
    $$('[data-by]', root).forEach(x => {
      const map = JSON.parse(x.dataset.by), lead = $('[data-n=feat], [name=feat]', x.parentElement), ok = map[lead && lead.value] || [], s = $('select', x); x.hidden = !ok.length;
      if (x.dataset.for === (lead && lead.value)) return; x.dataset.for = lead ? lead.value : '';
      if (!x.all) x.all = Array.from(s.options).map(o => [o.value, o.textContent]);
      s.innerHTML = opts(x.all.filter(o => !o[0] || ok.includes(o[0])), s.value); if (ok.length === 1) s.value = ok[0]; s.dispatchEvent(new Event('change', {bubbles: true}));
    });
  }

  /* ================= свой дар ================= */
  function own(id) {
    const D = data(), b = id ? D.book.find(x => x.own === id) : null, s = (b && b.spec) || {kind: 'blessing', icon: 'u-sun', parts: []}, P = {}; D.parts.forEach(p => { P[p[0]] = p; });
    const d = dialog('', `<form autocomplete="off"><div class="bn-dlg-head"><i class="bn-ic" aria-hidden="true">${ic(s.icon)}</i><h2 id="bn-dlg-t">${b ? 'Изменить дар' : 'Свой дар'}</h2></div>
      <div class="bn-dlg-b">${inp('name', 'Название', s.name, 'maxlength="60" required')}${seg('kind', 'Вид', D.kinds, s.kind)}
        <div class="bn-f"><span class="bn-lab">Значок</span><div class="bn-icons" role="radiogroup" aria-label="Значок">${D.icons.map((n, i) => `<label><input type="radio" name="icon" value="${n}" aria-label="Значок ${i + 1}"${n === s.icon ? ' checked' : ''}>${ic(n)}</label>`).join('')}</div></div>
        <div class="bn-f"><span class="bn-lab">Что даёт</span><div class="bn-parts"></div></div>
        ${sel('add', 'Добавить часть', D.parts.map(p => [p[0], p[1]]), '', 'Выберите')}
        <div class="bn-2">${inp('uses', 'Сколько раз', s.uses ? s.uses[0] : '', 'type="number" min="1" max="20" inputmode="numeric" placeholder="Без счёта"')}<div data-back>${sel('reset', 'Возвращаются', D.resets, s.uses ? s.uses[1] : 'long')}</div></div>
        <div class="bn-f"><label for="bn-own-text">Что ещё, словами</label><textarea id="bn-own-text" data-n="text" rows="2" maxlength="750">${esc(s.text)}</textarea></div>
        <p class="bn-err" role="alert"></p></div>
      <div class="bn-foot">${b ? '<button type="button" class="btn btn-ghost bn-left" data-del>Удалить</button>' : ''}<button type="button" class="btn btn-ghost" data-x>Отмена</button><button class="btn">Сохранить</button></div></form>`);
    const list = $('.bn-parts', d);
    function add(k, v) {
      const p = P[k], el = doc.createElement('div'); if (!p) return; el.className = 'bn-part'; el.dataset.k = k;
      el.innerHTML = `<b>${esc(p[1])}</b><div class="bn-part-f">${p[2].map(x => x[2] === 'num' ? inp(x[0], x[1], v[x[0]], `type="number" min="${x[3][0]}" max="${x[3][1]}" inputmode="numeric" placeholder="${x[3][0]}–${x[3][1]}"`)
        : sel(x[0], x[1], x[2] === 'skill' ? D.skills : x[2] === 'spell' ? D.spells : x[3], v[x[0]], x[2] === 'spell' ? 'Выберите' : '')).join('')}</div><button type="button" class="btn btn-ghost icon-btn" data-rm aria-label="Убрать часть: ${esc(p[1])}">${ic('u-close')}</button>`;
      list.appendChild(el); state();
    }
    function state() {
      const charm = chosen(d, 'kind') === 'charm', n = val(d, 'uses'); $('[data-back]', d).hidden = charm || !n; $('.bn-dlg-head .bn-ic', d).innerHTML = ic(chosen(d, 'icon')); d.className = d.className.replace(/ k-\w+/, '') + ' k-' + chosen(d, 'kind');
      $$('.bn-part[data-k=skill]', list).forEach(x => { $('[data-n=n]', x).closest('.bn-f').hidden = val(x, 'w') !== 'add'; });
      $$('.bn-part[data-k=spell]', list).forEach(x => { $('[data-n=n]', x).closest('.bn-f').hidden = !n; if (!$('[data-n=n]', x).value) $('[data-n=n]', x).value = 1; });
    }
    s.parts.forEach(p => add(p.k, p)); state();
    d.addEventListener('input', state);
    d.addEventListener('change', e => { if (e.target.dataset.n === 'add' && e.target.value) { const k = e.target.value; e.target.value = ''; e.target.dispatchEvent(new Event('change', {bubbles: true})); add(k, k === 'ab' ? {cap: 22} : {}); const x = $('input, .ps-btn', list.lastElementChild); if (x) x.focus(); } else state(); });
    d.addEventListener('click', e => {
      if (e.target.closest('[data-rm]')) { e.target.closest('.bn-part').remove(); state(); }
      if (e.target.closest('[data-del]')) sure('Удалить дар из справочника? У героев он останется.', 'Удалить').then(ok => { if (ok) run(d, 'own_del', {id}); });
    });
    $('form', d).addEventListener('submit', e => {
      e.preventDefault();
      const parts = $$('.bn-part', list).map(x => { const o = {k: x.dataset.k}; $$('[data-n]', x).forEach(y => { o[y.dataset.n] = y.value; }); return o; });
      run(d, 'own_save', {id, name: val(d, 'name'), kind: chosen(d, 'kind'), icon: chosen(d, 'icon'), uses: val(d, 'uses'), reset: val(d, 'reset'), text: val(d, 'text'), parts});
    });
  }

  /* ================= страница ================= */
  let tab = 'charm';
  const tabs = () => { const p = page(); if (!p) return; $$('.bn-tab', p).forEach(x => { x.hidden = x.dataset.tab !== tab; }); const r = $(`input[name=bn-tab][value=${tab}]`, p); if (r) r.checked = true; };
  doc.addEventListener('live:refreshed', tabs);
  doc.addEventListener('change', e => { if (e.target.name === 'bn-tab') { tab = e.target.value; tabs(); } const f = e.target.closest && e.target.closest('.bn-pick'); if (f) by(f); });
  doc.addEventListener('click', e => {
    const t = e.target.closest && e.target.closest('[data-bn-give], [data-bn-own], [data-bn-edit], [data-bn-act]'); if (!t || !page()) return;
    if (t.dataset.bnGive) return give(t.dataset.bnGive);
    if ('bnOwn' in t.dataset) return own(+t.dataset.bnOwn || 0);
    if (t.dataset.bnEdit) { const w = JSON.parse(t.dataset.bnEdit); return give(w.key, w); }
    const go = () => { t.disabled = true; act(t.dataset.bnAct, {id: +t.dataset.id}).then(j => { t.disabled = false; if (!j.ok) say(j.error); else { if (t.dataset.bnAct === 'tv' && window.Toast) Toast.ok('Показываем на телевизоре'); fresh(); } }); };
    if (t.dataset.sure) sure(t.dataset.sure, 'Забрать').then(ok => { if (ok) go(); }); else go();
  });

  /* ================= выбор на листе ================= */
  doc.addEventListener('submit', e => {
    const f = e.target.closest && e.target.closest('[data-bn-pick]'); if (!f) return; e.preventDefault();
    const pick = {}, err = $('.bn-err', f); $$('select', f).forEach(x => { if (!x.closest('.bn-f').hidden) pick[x.name] = x.value; });
    if (Object.keys(pick).some(k => !pick[k])) { err.textContent = 'Выберите из списка.'; return; }
    sure('Выбор делают один раз. Поменять его сможет Мастер.', 'Выбрать').then(ok => { if (ok) send(f.dataset.bnPick, {body: pick}).then(j => { if (j.ok) fresh(); else err.textContent = j.error || 'Не получилось.'; }); });
  });

  /* ================= сцена у игрока ================= */
  let playing = false; const shown = {}; let known = null;
  doc.addEventListener('live-data', e => {
    const list = (e.detail && e.detail.boons) || [], LY = window.Layers, ids = list.map(b => b.id).join();
    if (known !== null && ids !== known && ids) fresh(); known = ids;          // тайный дар версию кампании не меняет — лист обновляем сами
    const b = list.find(x => !shown[x.id]); if (!b || playing || doc.hidden || page()) return;
    if (LY && (LY.dialog && LY.dialog() || LY.typing && LY.typing() || !LY.may('scene'))) return;
    shown[b.id] = 1; const seen = () => send('/boon/' + b.id + '/seen', {});
    if (window.Calm && Calm.on() || !window.BoonScene) { if (window.Toast) Toast.ok(`${b.hero}: ${b.name}`); seen(); return; }
    playing = true;
    const box = doc.createElement('dialog'); box.className = 'bns-box'; box.setAttribute('aria-label', `${b.word}: ${b.name}`); doc.body.appendChild(box); box.showModal();
    let over = false; const end = () => { if (over) return; over = true; sc.stop(); seen(); setTimeout(() => { box.close(); box.remove(); playing = false; if (LY) LY.hide('scene'); }, 450); };
    const sc = BoonScene.play(box, b, {done: end, mute: !!(window.LIVE || {}).common_sound_only});
    box.addEventListener('cancel', x => { x.preventDefault(); end(); });
    box.addEventListener('click', x => { if (!x.target.closest('a')) end(); else { x.preventDefault(); const u = x.target.closest('a').href; end(); setTimeout(() => { if (location.href.split('#')[0] === u.split('#')[0]) { const s = $('#boons'); if (s) s.scrollIntoView({block: 'start'}); } else location.href = u; }, 460); } });
    if (LY) LY.show('scene', {alive: () => !over, hold: true, label: 'дар'});
  });
})();
