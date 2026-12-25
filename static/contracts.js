/* Договор (turntables/contracts.py): окно подписи у игрока, страница договора у игрока и у Мастера, своя сцена печати.
   Лист, поле подписи и сцены рисует static/contract-paper.js. Общая сцена на телевизоре — static/contracts-tv.js.

   Окно открывается само, когда Мастер положил лист: не в бою, не поверх важного (Layers, contract) и не после «Отложить».
   Недописанный росчерк лежит в памяти устройства (KEY): переживает сон планшета, перезагрузку и обрыв связи. Не ушла подпись —
   пробуем снова сами. Правка Мастера меняет редакцию: старый росчерк к новому тексту не подходит и забывается. */
(function () {
  'use strict';
  const P = window.CtrPaper, LY = window.Layers, doc = document; if (!P) return;
  const esc = P.esc, ic = n => window.ic ? window.ic(n) : '', $ = (s, r) => (r || doc).querySelector(s), $$ = (s, r) => Array.from((r || doc).querySelectorAll(s));
  const csrf = () => (window.LIVE || {}).csrf || '';
  const toast = (kind, t) => { if (window.Toast) (Toast[kind] || Toast.info || Toast.ok)(t); };
  const mem = {get(k) { try { return JSON.parse(localStorage.getItem(k)); } catch (e) { return null; } }, set(k, v) { try { v == null ? localStorage.removeItem(k) : localStorage.setItem(k, JSON.stringify(v)); } catch (e) { /* память закрыта */ } }};
  if (LY) { LY.PRIO.contract = 63; LY.NAME.contract = 'договор'; }

  function post(url, act, body) {
    const fd = new FormData(); fd.set('csrf_token', csrf()); fd.set('act', act); fd.set('body', JSON.stringify(body || {}));
    return fetch(url, {method: 'POST', body: fd, credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}}).catch(() => { throw Object.assign(new Error('Нет связи'), {offline: true}); })
      .then(r => r.json().catch(() => ({})).then(j => { if (!r.ok || j.ok === false) throw Object.assign(new Error(j.error || 'Не удалось. Обновите страницу.'), {status: r.status, sheet: j.sheet}); return j; }));
  }
  const load = url => fetch(url, {credentials: 'same-origin', cache: 'no-store'}).then(r => { if (r.status === 404 || r.redirected) throw Object.assign(new Error('gone'), {gone: true}); if (!r.ok) throw new Error('bad'); return r.json(); });
  const actUrl = url => url.replace(/data(\?.*)?$/, 'act');

  /* ================= лист у игрока: прочитать, подписать, попросить ================= */
  function View(host, s, url, o) {
    o = o || {};
    let who = null, asking = false, pad = null, timer = 0, busy = false, dead = false, loading = false;
    host.innerHTML = '<div class="ctr-view"><div class="ctr-paper"></div><div class="ctr-panel"></div></div>';
    const root = host.firstChild, left = $('.ctr-paper', root), right = $('.ctr-panel', root), paper = P.make(s, {peek: true});
    left.appendChild(paper.el);
    const next = doc.createElement('button'); next.type = 'button'; next.className = 'btn btn-ghost ctr-next'; next.textContent = 'Ниже есть ещё'; next.hidden = true; if (host.closest('.ctr-win')) root.appendChild(next);
    const more = () => { next.hidden = left.scrollHeight - left.scrollTop - left.clientHeight < 70; };
    left.addEventListener('scroll', more, {passive: true}); next.addEventListener('click', () => left.scrollBy({top: left.clientHeight * .8, behavior: P.reduced() ? 'instant' : 'smooth'}));
    if (window.ResizeObserver) { const ro = new ResizeObserver(more); ro.observe(left); ro.observe(paper.el); }
    const mine = () => s.signers.filter(x => x.me), cur = () => mine().find(x => x.id === who) || mine()[0], key = () => 'ctr-ink:' + s.id + ':' + cur().id;
    const draft = () => { const d = mem.get(key()); return d && d.rev === s.rev ? d : null; };
    function say(t, bad) { const e = $('.ctr-say', right); if (e) { e.textContent = t || ''; e.classList.toggle('bad', !!bad); } }
    function panel() {
      const me = cur(); pad = null; clearInterval(timer); timer = 0;
      const act = me && (s.status === 'open' || s.status === 'signed' && s.buy); root.classList.toggle('solo', !act); right.hidden = !act; if (!act) return;
      const many = mine().length > 1 ? `<div class="seg ctr-who" role="group" aria-label="Кто подписывает">${mine().map(x => `<button type="button" data-who="${x.id}" aria-pressed="${x.id === me.id}">${esc(x.name)}</button>`).join('')}</div>` : `<h3>${esc(me.name)}</h3>`;
      let html;
      if (s.status === 'signed') html = `<p class="ctr-big">Договор можно выкупить</p><dl class="ctr-buy"><div><dt>Выкуп</dt><dd>${esc(s.buy)}</dd></div>${/\d/.test(s.buy) ? `<div><dt>В кошельке</dt><dd>${esc(me.cash)}</dd></div>` : ''}</dl>${me.buy ? '<p class="ctr-asked">' + ic('u-chat') + '<span>Мастер решает. Деньги пока у вас.</span></p>' : ''}<p class="ctr-say" role="alert"></p>
        <div class="ctr-acts">${me.buy ? '<button type="button" class="btn btn-ghost" data-ctr="unbuy">Передумать</button>' : '<button type="button" class="btn" data-ctr="buy">Предложить выкуп</button>'}</div>`;
      else if (asking) html = `<p>Отметьте на листе строки, о которых хотите договориться.</p><label class="ctr-f"><span>Что изменить</span><textarea id="ctr-note" rows="3" maxlength="200" placeholder="Год службы вместо души">${esc(me.note || '')}</textarea></label>
        <p class="ctr-say" role="alert"></p><div class="ctr-acts"><button type="button" class="btn btn-ghost" data-ctr="ask-no">Отмена</button><button type="button" class="btn" data-ctr="ask-go">Попросить</button></div>`;
      else if (me.state === 'signed') html = '<p class="ctr-big ok">Подпись стоит</p><p class="muted">Пока Мастер не скрепил договор, её можно стереть.</p><p class="ctr-say" role="alert"></p><div class="ctr-acts"><button type="button" class="btn btn-ghost" data-ctr="unsign">Стереть подпись</button></div>';
      else if (me.state === 'refused') html = '<p class="ctr-big">Вы отказались</p><p class="muted">Пока договор на столе, можно передумать.</p><p class="ctr-say" role="alert"></p><div class="ctr-acts"><button type="button" class="btn" data-ctr="unsign">Передумать</button></div>';
      else html = `${me.state === 'ask' ? '<p class="ctr-asked">' + ic('u-chat') + '<span>Мастер видит вашу просьбу. Подписать можно и так.</span></p>' : ''}<div class="ctr-pad"></div><p class="ctr-say" role="alert"></p>
        <div class="ctr-acts sign"><button type="button" class="btn btn-ghost" data-ctr="wipe">Стереть</button><button type="button" class="btn" data-ctr="sign">Подписать</button></div>
        <div class="ctr-acts more"><button type="button" class="btn btn-ghost" data-ctr="ask">Попросить изменить</button><button type="button" class="btn btn-ghost" data-ctr="refuse">Отказаться</button></div>`;
      right.innerHTML = many + html;
      const box = $('.ctr-pad', right);
      if (box) {
        const d = draft(); pad = P.pad(box, {look: s.look, ink: d ? d.ink : [], change: ink => { say(''); mem.set(key(), ink.length ? {rev: s.rev, ink} : null); keys(); }}); keys();
        if (d && d.send) retry();
      }
    }
    function keys() { const n = pad && pad.ink().length; $$('[data-ctr="wipe"], [data-ctr="sign"]', right).forEach(b => { b.disabled = busy || !n; }); }
    function set(next, how) {
      const old = cur(), same = old && old.id && pad && next.rev === s.rev && next.status === s.status && next.look === s.look, st = old && old.state; s = next;
      const now = cur(); if (asking && (s.status !== 'open' || (how && how.fresh))) asking = false;
      paper.set(s, {play: how ? how.play !== false : true, pick: asking});
      if (same && now && now.state === st && s.status === 'open') keys(); else if (!asking || !same) panel();
      if (o.change) o.change(s);
    }
    function reload(how) { if (loading || dead) return Promise.resolve(); loading = true; return load(url).then(n => { if (n.role === 'author') throw {gone: true}; if (!dead && n.v !== s.v) { const rev = n.rev !== s.rev && n.status === 'open'; set(n, {fresh: rev}); if (rev) say('Условия изменились, подписи сняты. Новое на листе помечено.'); } }).catch(e => { if (e.gone && o.gone) o.gone(); }).then(() => { loading = false; }); }
    function go(act, body) {
      if (busy) return Promise.resolve(false); busy = true; keys(); const b = doc.activeElement; if (b && root.contains(b)) b.setAttribute('aria-busy', 'true');
      return post(actUrl(url), act, Object.assign({signer: cur().id, rev: s.rev}, body)).then(() => { busy = false; return load(url).then(n => { set(n); return true; }); })
        .catch(e => { busy = false; keys(); if (e.gone) { if (o.gone) o.gone(); return false; } if (e.offline) throw e; say(e.message, true); reload(); return false; }).finally(() => { if (b) b.removeAttribute('aria-busy'); });
    }
    function sign() {
      if (!pad || pad.busy()) return; if (!pad.long()) return say('Подпись слишком короткая: проведите линию длиннее.', true);
      const ink = pad.ink(), k = key(); mem.set(k, {rev: s.rev, ink, send: true});
      go('sign', {ink}).then(done => { mem.set(k, done ? null : {rev: s.rev, ink}); if (done) { clearInterval(timer); timer = 0; const box = $('[data-sign="' + cur().id + '"]', left); if (box) box.scrollIntoView({block: 'center', behavior: 'instant'}); } })
        .catch(() => { say('Нет связи. Подпись сохранена и уйдёт сама.', true); retry(); });
    }
    function retry() { if (timer) return; say('Нет связи. Подпись сохранена и уйдёт сама.', true); timer = setInterval(() => { if (!root.isConnected) return clearInterval(timer); const d = draft(); if (!d || !d.send || !pad) { clearInterval(timer); timer = 0; return; } if (!busy) sign(); }, 3000); }
    root.addEventListener('click', e => {
      const w = e.target.closest('[data-who]'); if (w) { who = +w.dataset.who; asking = false; paper.set(s, {pick: false}); return panel(); }
      const b = e.target.closest('[data-ctr]'); if (!b || b.disabled) return; const a = b.dataset.ctr, off = () => say('Нет связи. Попробуйте ещё раз.', true);
      if (a === 'wipe') pad.clear(); else if (a === 'sign') sign();
      else if (a === 'unsign' || a === 'refuse' || a === 'buy' || a === 'unbuy') go(a).catch(off);
      else if (a === 'peek') go('peek').then(ok => { if (ok) toast('ok', 'Мастер скажет, что нужно для проверки'); }).catch(() => toast('error', 'Нет связи. Попробуйте ещё раз.'));
      else if (a === 'ask' || a === 'ask-no') { asking = a === 'ask'; paper.set(s, {pick: asking}); if (asking) (cur().asks || []).forEach(id => { const i = $(`.ctp-pick input[value="${id}"]`, left); if (i) i.checked = true; }); panel(); root.classList.toggle('asking', asking); }
      else if (a === 'ask-go') go('ask', {items: $$('.ctp-pick input:checked', left).map(i => i.value), note: $('#ctr-note', right).value}).then(ok => { if (ok) { asking = false; root.classList.remove('asking'); paper.set(s, {pick: false}); panel(); } }).catch(off);
    });
    panel();
    return {v: () => s.v, id: s.id, reload, sheet: () => s, stop() { dead = true; clearInterval(timer); }};
  }

  /* ================= окно подписи ================= */
  let win = null;
  const laterKey = (id, rev) => 'ctr-later:' + id + ':' + rev;
  function openWin(url, o) {
    if (win) return; o = o || {}; win = {id: o.id, busy: true};
    load(url).then(s => {
      const d = doc.createElement('dialog'); let held = false, end = false;
      d.className = 'ctr-win'; d.setAttribute('data-layer', ''); d.setAttribute('aria-label', 'Договор: ' + s.title);
      d.innerHTML = `<header><b>${ic('u-quill')} <span>${o.as ? 'Подпись на вашем экране' : 'Договор'}</span></b><button type="button" class="btn btn-ghost" data-ctr-close></button></header><div class="ctr-win-b"></div>`;
      doc.body.appendChild(d);
      const word = x => { $('[data-ctr-close]', d).textContent = x.status === 'open' && x.signers.some(y => y.me && (y.state === 'wait' || y.state === 'ask')) ? 'Отложить' : 'Закрыть'; };
      const close = t => { if (end) return; end = true; const x = win.view.sheet(); if (!o.as && x.status === 'open') mem.set(laterKey(x.id, x.rev), 1); win.view.stop(); win = null; if (d.open) d.close(); d.remove(); if (LY) LY.hide('contract'); if (t) toast('info', t); if (o.done) o.done(); };
      win = {id: s.id, el: d, close, as: o.as, view: View($('.ctr-win-b', d), s, url, {change: word, gone: () => close('Договор убрали со стола')})}; word(s);
      d.addEventListener('cancel', e => { e.preventDefault(); close(); });
      d.addEventListener('close', () => { if (!held && !end) close(); });
      $('[data-ctr-close]', d).addEventListener('click', () => close());
      const show = () => { held = false; if (!d.open) d.showModal(); }, layer = {el: null, alive: () => !end, label: 'договор', 'yield': () => { held = true; d.close(); }, resume: show};
      if (LY && !o.as && !o.hand) { if (LY.want('contract', layer)) show(); } else { if (LY) LY.show('contract', layer); show(); }
    }).catch(() => { win = null; });
  }

  /* ================= своя сцена у подписавшего ================= */
  let playing = null;
  const SAY = {seal: 'Договор скреплён', done: 'Договор исполнен', broken: 'Договор нарушен', void: 'Договор расторгнут', bought: 'Договор выкуплен', fine: 'В договоре сработал мелкий шрифт'};
  function ownScene(r) {
    const k = 'ctr-ev:' + r.ev.key; if (playing || mem.get(k) || !SAY[r.ev.kind]) return; if (LY && !LY.may('scene')) return;
    mem.set(k, 1);
    if (window.Calm && Calm.on()) return toast('info', SAY[r.ev.kind] + ': ' + r.title);
    playing = {busy: true};
    load(r.url).then(s => {
      if (win) win.close();
      const box = doc.createElement('dialog'); box.className = 'ctr-scene'; box.setAttribute('aria-label', SAY[r.ev.kind] + ': ' + r.title); doc.body.appendChild(box); box.showModal();
      P.hush = !!(r.open && (window.LIVE || {}).common_sound_only);          // общий звук играет телевизор
      const end = () => { if (!playing) return; clearTimeout(t); playing = null; sc.stop(500); setTimeout(() => { box.close(); box.remove(); if (LY) LY.hide('scene'); P.hush = false; }, 450); };
      const sc = P.scene(box, s, r.ev.kind, {age: 0}), t = setTimeout(end, r.ev.kind === 'broken' ? 13000 : 11000);
      const b = doc.createElement('button'); b.type = 'button'; b.className = 'btn btn-ghost ctq-skip'; b.textContent = 'Закрыть'; sc.el.appendChild(b);
      box.addEventListener('click', end); box.addEventListener('cancel', e => { e.preventDefault(); end(); });
      playing = {id: r.id, end, t: r.title}; hush(r.title); if (LY) LY.show('scene', {alive: () => !!playing, hold: true, label: 'договор'});
    }).catch(() => { playing = null; });
  }

  /* ================= страница Мастера; ту же форму, но короче, получает игрок, который предлагает договор сам ================= */
  function Gm(page, D) {
    let s = D.sheet, F = null, dirty = false, saving = null, again = false, timer = 0, dead = false;
    P.hush = true;                   // у Мастера лист молчит: подпись звучит у игрока и на телевизоре
    const own = s.role === 'author', url = page.dataset.url, body = $('#ctr-body', page), act = (a, b) => post(page.dataset.act, a, b);
    const copy = x => JSON.parse(JSON.stringify(x));
    function take() { F = {title: s.title, party: s.party, intro: s.intro, look: s.look, breach: s.breach, gives: s.gives.map(x => ({id: x.id, t: x.t})), takes: s.takes.map(x => ({id: x.id, t: x.t})), fine: s.fine.map(x => ({id: x.id, t: x.t, mode: x.mode, hint: x.hint})),
      term_kind: s.term_kind, term_days: s.term_days || '', term_text: s.term_text, buy_price: s.buy_price, buy_text: s.buy_text, secret: s.secret, tv: s.tv || s.secret, heroes: s.signers.filter(x => x.hero).map(x => x.hero)}; }
    const edits = () => own ? s.status === 'idea' : s.status === 'draft' || s.status === 'open' || s.status === 'wish', auto = () => edits() && s.status !== 'open';          // auto — сохраняется сам
    const daysText = n => n + ' ' + (n % 10 === 1 && n % 100 !== 11 ? 'день' : n % 10 > 1 && n % 10 < 5 && (n % 100 < 12 || n % 100 > 14) ? 'дня' : 'дней');
    function preview() {             // лист из полей формы, ещё до сохранения
      if (!edits()) return s;
      const same = !dirty, keep = xs => xs.filter(x => x.t.trim());
      return Object.assign(copy(s), {title: F.title || 'Договор', party: F.party, intro: F.intro, look: F.look, breach: F.breach, gives: same ? s.gives : keep(F.gives), takes: same ? s.takes : keep(F.takes),
        fine: keep(F.fine).map(x => ({id: x.id, t: x.t, secret: x.mode !== 'open'})), chg: same ? s.chg : [], cut: same ? s.cut : [], buy: [F.buy_price.trim(), F.buy_text.trim()].filter(Boolean).join(' и '),
        term: F.term_kind === 'days' ? (+F.term_days ? daysText(+F.term_days) + ' с подписания' : '') : F.term_kind === 'event' ? F.term_text : '',
        signers: F.heroes.map(h => s.signers.find(x => x.hero === h) || {id: 'h' + h, name: (D.party.find(p => p.id === h) || {}).name || '', state: 'wait', ink: []}).map(x => x)});
    }

    /* ---------- форма ---------- */
    const rowsHtml = k => F[k].map((x, i) => `<div class="ctr-row" data-i="${i}"><input value="${esc(x.t)}" maxlength="240" aria-label="Строка ${i + 1}" data-r="${k}"${asked(x.id) ? ' class="asked"' : ''}><button type="button" class="icon-btn" data-del="${k}" aria-label="Убрать строку ${i + 1}">${ic('u-close')}</button>${asked(x.id)}</div>`).join('');
    const fineHtml = () => F.fine.map((x, i) => `<div class="ctr-row fine" data-i="${i}"><input value="${esc(x.t)}" maxlength="240" aria-label="Мелкий шрифт, строка ${i + 1}" data-r="fine"><button type="button" class="icon-btn" data-del="fine" aria-label="Убрать строку ${i + 1}">${ic('u-close')}</button>${asked(x.id)}
      <div class="ctr-when"><div class="ctr-f"><span id="ctr-m${i}">Когда видно</span><div class="seg radio-seg" role="radiogroup" aria-labelledby="ctr-m${i}">${D.modes.map(m => `<label><input type="radio" name="fm${i}" value="${m[0]}"${x.mode === m[0] ? ' checked' : ''} data-mode="${i}"><span>${esc(m[1])}</span></label>`).join('')}</div></div>
      ${x.mode !== 'open' ? `<label class="ctr-f"><span>Подсказка вам</span><input value="${esc(x.hint)}" maxlength="90" data-hint="${i}" placeholder="${x.mode === 'check' ? 'Анализ, Сл 15' : 'Когда герой погибнет'}"></label>` : ''}</div></div>`).join('');
    function asked(id) { const w = id && s.status === 'open' ? s.signers.filter(x => x.state === 'ask' && (x.asks || []).indexOf(id) >= 0) : []; return w.length ? `<small class="ctr-asks">${esc(w.map(x => x.name).join(', '))}: просит изменить</small>` : ''; }
    function paperNow() { const l = [].concat(...D.looks.map(g => g[1])).find(l => l[0] === F.look) || D.looks[0][1][0]; return `<i class="ctr-sw lk-${l[0]}">${P.emblem(l[0])}</i><span><b>${esc(l[1])}</b><small>${esc(l[2])}</small></span>${ic('u-chev-r')}`; }
    const listBox = (k, t) => `<fieldset class="ctr-set"><legend>${t}</legend><div data-list="${k}">${k === 'fine' ? fineHtml() : rowsHtml(k)}</div><button type="button" class="btn btn-ghost ctr-add" data-add="${k}">${ic('u-plus')} Добавить строку</button></fieldset>`;
    function form() {
      return `<form class="ctr-form" autocomplete="off" novalidate>
        <div class="ctr-2"><label class="ctr-f"><span>Название</span><input name="title" maxlength="80" value="${esc(F.title)}"></label><label class="ctr-f"><span>${own ? 'С кем договор' : 'Вторая сторона'}</span><input name="party" maxlength="80" value="${esc(F.party)}" placeholder="${own ? 'Капитан, гильдия, дракон' : 'Кто предлагает'}" data-suggest="party" data-suggest-list="ctr-sides" autocomplete="off"></label></div>
        <fieldset class="ctr-set"${own ? ' hidden' : ''}><legend>Кто подписывает</legend><div class="ctr-heroes">${D.party.map(p => `<label class="check"><input type="checkbox" name="hero" value="${p.id}"${F.heroes.indexOf(p.id) >= 0 ? ' checked' : ''}> ${esc(p.name)}</label>`).join('') || '<p class="muted">Живых героев в кампании нет.</p>'}</div></fieldset>
        ${listBox('gives', own ? 'Ваш герой получает' : 'Подписавший получает')}${listBox('takes', own ? 'Ваш герой отдаёт' : 'Подписавший отдаёт')}
        <div class="ctr-set"><div class="ctr-term"><div class="ctr-f"><span id="ctr-tk">Срок</span><div class="seg radio-seg" role="radiogroup" aria-labelledby="ctr-tk">${[['none', 'Без срока'], ['days', 'Дни'], ['event', 'До события']].map(t => `<label><input type="radio" name="term_kind" value="${t[0]}"${F.term_kind === t[0] ? ' checked' : ''}><span>${t[1]}</span></label>`).join('')}</div></div>
          <label class="ctr-f" data-term="days"><span>Дней по часам мира</span><input name="term_days" type="number" inputmode="numeric" min="1" max="36500" value="${esc(F.term_days)}"></label><label class="ctr-f" data-term="event"><span>До чего действует</span><input name="term_text" maxlength="120" value="${esc(F.term_text)}" placeholder="до первого снега"></label></div><div data-asks="term">${asked('term')}</div></div>
        <label class="ctr-f"><span>Если нарушить</span><textarea name="breach" rows="2" maxlength="300">${esc(F.breach)}</textarea><small data-asks="breach">${asked('breach')}</small></label>
        <div class="ctr-set"><div class="ctr-2"><label class="ctr-f"><span>Выкуп, монеты</span><input name="buy_price" maxlength="60" value="${esc(F.buy_price)}" placeholder="500 зм"></label><label class="ctr-f"><span>Выкуп, условие</span><input name="buy_text" maxlength="120" value="${esc(F.buy_text)}" placeholder="клык дракона"></label></div><div data-asks="buy">${asked('buy')}</div></div>
        ${own ? '' : listBox('fine', 'Мелкий шрифт')}
        <fieldset class="ctr-set"><legend>Бумага</legend><button type="button" class="ctr-now" data-paper aria-expanded="false" aria-controls="ctr-papers">${paperNow()}</button><div class="ctr-papers" id="ctr-papers" hidden>${D.looks.map(g => `<h3>${esc(g[0])}</h3><div class="ctr-looks">${g[1].map(l => `<label class="ctr-look"><input type="radio" name="look" value="${l[0]}"${F.look === l[0] ? ' checked' : ''}><i class="ctr-sw lk-${l[0]}">${P.emblem(l[0])}</i><span>${esc(l[1])}</span></label>`).join('')}</div>`).join('')}</div></fieldset>
        <label class="ctr-f"><span>Вступление</span><input name="intro" maxlength="300" value="${esc(F.intro)}"></label>
        <div class="ctr-checks"><label class="check"><input type="checkbox" name="secret"${F.secret ? ' checked' : ''}> ${own ? 'Тайно от отряда' : 'Тайный: знают вы и подписавшие'}</label><label class="check" data-tvrow${F.secret || own ? ' hidden' : ''}><input type="checkbox" name="tv"${F.tv ? ' checked' : ''}> Показывать на телевизоре</label></div></form>`;
    }

    /* ---------- подписи и действия ---------- */
    const STATE = {wait: 'читает', signed: 'подпись стоит', refused: 'отказ', ask: 'просит изменить'};
    const textOf = id => { const x = [].concat(s.gives, s.takes, s.fine).find(x => x.id === id); return x ? x.t : id === 'breach' ? 'Если нарушить' : id === 'term' ? 'Срок' : id === 'buy' ? 'Выкуп' : ''; };
    function signer(x) {
      const dark = s.fine.filter(f => f.secret);
      const peek = x.peek === 1 && (s.status === 'open' || s.status === 'signed') ? `<div class="ctr-peek"><b>Разбирает мелкий шрифт</b>${dark.map(f => `<label class="check"><input type="checkbox" value="${f.id}"${dark.length === 1 || f.mode === 'check' ? ' checked' : ''}> <span>${esc(f.t)}${f.hint ? `<small>${esc(f.hint)}</small>` : ''}</span></label>`).join('')}<div class="ctr-acts"><button type="button" class="btn btn-ghost" data-do="peek_no" data-sid="${x.id}">Не поддаётся</button><button type="button" class="btn" data-do="peek_yes" data-sid="${x.id}">Разобрать</button></div></div>` : '';
      const ask = x.state === 'ask' ? `<div class="ctr-wish">${x.note ? `<p>«${esc(x.note)}»</p>` : ''}${(x.asks || []).map(textOf).filter(Boolean).map(t => `<small>${esc(t)}</small>`).join('')}</div>` : '';
      const btn = s.status !== 'open' ? '' : x.state === 'signed' ? `<button type="button" class="btn btn-ghost" data-do="sign_clear" data-sid="${x.id}">Стереть подпись</button>` : `<button type="button" class="btn btn-ghost" data-hand="${x.id}">Подписать здесь</button>`;
      return `<li class="s-${x.state}"><div class="ctr-sig"><span><b>${esc(x.name)}</b>${s.status === 'open' ? `<small>${STATE[x.state]}</small>` : ''}</span>${btn}</div>${ask}${peek}</li>`;
    }
    function table() {
      const wait = s.signers.filter(x => x.state === 'wait' || x.state === 'ask').map(x => x.name), some = s.signers.some(x => x.state === 'signed'), can = !dirty && !wait.length && some;
      return `<section><h2 class="stage-h">Подписи</h2><ul class="ctr-sigs">${s.signers.map(signer).join('')}</ul>
        <div class="ctr-foot"><p>${dirty ? 'Сначала обновите лист' : wait.length ? 'Ещё решают: ' + esc(wait.join(', ')) : some ? 'Все решили' : 'Подписей нет'}</p><div class="ctr-acts">${s.secret ? '' : `<button type="button" class="btn btn-ghost" data-do="tv" data-v="${s.onair ? '' : 1}">${s.onair ? 'Убрать с ТВ' : 'Показать на ТВ'}</button>`}<button type="button" class="btn btn-ghost" data-do="withdraw">Убрать со стола</button><button type="button" class="btn" data-do="seal"${can ? '' : ' disabled'}>Скрепить печатью</button></div></div></section>`;
    }
    function duty() {
      const live = s.status === 'signed', seg = x => x.secret && s.status !== 'void' ? `<button type="button" class="btn btn-ghost" data-do="fire" data-item="${x.id}">Строка сработала</button>` : live ? `<div class="seg radio-seg ctr-st3" role="radiogroup" aria-label="${esc(x.t)}">${[['', 'в силе'], ['done', 'исполнено'], ['broken', 'нарушено']].map(v => `<label><input type="radio" name="it-${x.id}" value="${v[0]}" data-it="${x.id}"${(x.st || '') === v[0] ? ' checked' : ''}><span>${v[1]}</span></label>`).join('')}</div>` : x.st ? `<em class="ctr-st st-${x.st}">${x.st === 'done' ? 'исполнено' : 'нарушено'}</em>` : '';
      const list = (t, xs, extra) => xs.length ? `<section><h2 class="stage-h">${t}</h2><ul class="ctr-duty">${xs.map(x => `<li><span>${esc(x.t)}${extra ? extra(x) : ''}</span>${seg(x)}</li>`).join('')}</ul></section>` : '';
      const fine = x => x.secret ? `<small>${ic('u-eye-off')} ${x.hint ? esc(x.hint) : x.mode === 'check' ? 'после проверки' : 'когда сработает'}</small>` : x.fired ? '<small>сработала, видна всем</small>' : '';
      const peeks = s.signers.filter(x => x.peek === 1);
      return `${peeks.length && live ? `<section><ul class="ctr-sigs">${peeks.map(signer).join('')}</ul></section>` : ''}${list('Подписавший отдаёт', s.takes)}${list('Подписавший получает', s.gives)}${list('Мелкий шрифт', s.fine, fine)}${ransom()}
        ${live ? `<section><h2 class="stage-h">Чем кончилось</h2><div class="ctr-end"><button type="button" class="btn btn-ghost" data-do="done" data-sure="Закрыть договор: исполнен?" data-yes="Исполнен">Исполнен</button><button type="button" class="btn btn-ghost bad" data-do="broken" data-sure="Договор нарушен? ${s.secret ? 'Сцену расплаты увидит подписавший.' : 'Начнётся сцена расплаты.'}" data-yes="Нарушен">Нарушен</button><button type="button" class="btn btn-ghost" data-do="void" data-sure="Расторгнуть договор?" data-yes="Расторгнуть">Расторгнуть</button></div>${s.breach ? `<p class="muted">Если нарушить: ${esc(s.breach)}</p>` : ''}</section>` : ''}
        <div class="ctr-acts ctr-more">${s.secret ? '<button type="button" class="btn btn-ghost" data-do="reveal" data-sure="Раскрыть договор отряду? Лист увидят все игроки." data-yes="Раскрыть">Раскрыть отряду</button>' : `<button type="button" class="btn btn-ghost" data-do="tv" data-v="${s.onair ? '' : 1}">${s.onair ? 'Убрать с ТВ' : 'Повторить на ТВ'}</button>`}</div>`;
    }
    function ransom() {              // выкуп: просьба подписавшего, цена и кто платит
      if (s.status !== 'signed') return ''; const who = s.signers.find(x => x.buy), pays = s.signers.filter(x => x.hero);
      return `<section data-ransom><h2 class="stage-h">Выкуп</h2>${who ? `<div class="ctr-peek"><b>${esc(who.name)}: предлагает выкуп</b><p>${esc(s.buy)}${s.buy_price ? `. В кошельке: ${esc(who.cash)}` : ''}</p><div class="ctr-acts"><button type="button" class="btn btn-ghost" data-do="buy_no">Не принять</button><button type="button" class="btn" data-do="bought" data-sid="${who.id}">Принять выкуп</button></div></div>` : ''}
        <div class="ctr-price"><label class="ctr-f"><span>Монеты</span><input name="rp" maxlength="60" value="${esc(s.buy_price)}" placeholder="500 зм"></label><label class="ctr-f"><span>Условие</span><input name="rt" maxlength="120" value="${esc(s.buy_text)}" placeholder="клык дракона"></label><button type="button" class="btn btn-ghost" data-price>${s.buy ? 'Изменить' : 'Назначить'}</button></div>
        ${s.buy && !who ? `<div class="ctr-price paid"><div class="ctr-f"><span id="ctr-pays">Кто платит</span><div class="seg radio-seg" role="radiogroup" aria-labelledby="ctr-pays">${(s.buy_price ? pays : []).map((x, i) => `<label><input type="radio" name="pays" value="${x.id}"${i ? '' : ' checked'}><span>${esc(x.name)}</span></label>`).join('')}<label><input type="radio" name="pays" value="0"${s.buy_price && pays.length ? '' : ' checked'}><span>Без списания</span></label></div></div><button type="button" class="btn btn-ghost" data-paid>Выкуплен</button></div>` : ''}</section>`;
    }
    function offer() {               // предложение игрока: принять листом или вернуть с ответом
      return `<section class="ctr-peek ctr-offer"><b>${esc(s.wish)}: предлагает договор</b><label class="ctr-f"><span>Ответ, если возвращаете</span><input data-reply maxlength="200" placeholder="Капитан не станет ждать год"></label><div class="ctr-acts"><button type="button" class="btn btn-ghost" data-decline>Вернуть игроку</button></div></section>`;
    }
    const waiting = () => `<section class="ctr-sent"><p class="ctr-big">Договор у Мастера</p><p class="muted">Когда Мастер положит лист перед вами, он откроется сам. Условия могут измениться: новое будет помечено.</p><div class="ctr-acts"><button type="button" class="btn btn-ghost" data-do="take">Забрать и поправить</button></div></section>`;
    const foot = () => own ? `<div class="charwin-actions ctr-bar"><p class="ctr-saved" role="status"></p><button type="button" class="btn" data-do="send">Отправить Мастеру</button></div>` : auto() ? `<div class="charwin-actions ctr-bar"><p class="ctr-saved" role="status"></p><button type="button" class="btn" data-do="open">Положить перед героями</button></div>`
      : `<div class="charwin-actions ctr-bar" data-dirty hidden><p class="ctr-saved">Подписи снимутся, если изменился текст</p><button type="button" class="btn btn-ghost" data-back>Вернуть как было</button><button type="button" class="btn" data-update>Обновить лист</button></div>`;

    let paper = null;
    function head() {
      $('#ctr-h').textContent = s.title;
      $('#ctr-meta').innerHTML = `<em class="ctr-st st-${s.status}">${D.names[s.status]}</em>${s.secret ? `<span>${ic('u-eye-off')} тайный</span>` : ''}${s.left ? `<span${s.left.over ? ' class="bad"' : ''}>${esc(s.left.t)}</span>` : ''}${s.day ? `<span>скреплён: ${esc(s.day)}</span>` : ''}`;
      $$('[data-extra]', page).forEach(x => x.remove());
      if (own) return $('#ctr-head').insertAdjacentHTML('beforeend', `<button type="button" class="btn btn-ghost" data-extra data-do="drop" data-sure="Убрать договор? Вернуть его будет нельзя." data-yes="Убрать">Убрать</button>`);
      $('#ctr-head').insertAdjacentHTML('beforeend', `<button type="button" class="btn btn-ghost" data-extra data-do="copy">Копия</button><button type="button"${s.status === 'wish' ? ' hidden' : ''} class="btn btn-ghost" data-extra data-do="remove" data-sure="Убрать договор? Его можно вернуть кнопкой «Отменить» на «Отряде»." data-yes="Убрать">Убрать</button>`);
    }
    function draw() {
      const y = scrollY; clearTimeout(timer); head(); if (edits()) take(); dirty = false;
      body.innerHTML = `<div class="ctr-cols"><div class="ctr-work">${own && s.reply && edits() ? `<p class="ctr-asked">${ic('u-chat')}<span>Мастер: ${esc(s.reply)}</span></p>` : ''}${!own && s.status === 'wish' ? offer() : ''}${s.status === 'open' ? `<div data-table>${table()}</div>` : ''}${edits() ? `${s.status === 'open' ? '<h2 class="stage-h">Условия</h2>' : ''}${form()}${foot()}` : own ? waiting() : `<div data-duty>${duty()}</div>`}</div><aside class="ctr-side"><div class="ctr-prev"></div>${edits() ? '<p class="muted ctr-note"></p>' : ''}</aside></div>`;
      paper = P.make(preview(), {}); $('.ctr-prev', body).appendChild(paper.el); term(); note(); scrollTo(0, y);
      doc.dispatchEvent(new CustomEvent('live:refreshed'));
    }
    function note() { const n = $('.ctr-note', body); if (n) n.textContent = F.fine.some(x => x.t.trim() && x.mode !== 'open') ? 'Наклонные строки мелкого шрифта видите только вы. У подписавшего на их месте неразборчивая вязь.' : ''; }
    function term() { const f = $('.ctr-form', body); if (f) $$('[data-term]', f).forEach(x => { x.hidden = x.dataset.term !== F.term_kind; }); }
    function saved(t, bad) { const n = $('.ctr-saved', body); if (n && auto()) { n.textContent = t; n.classList.toggle('bad', !!bad); } }
    function changed(wait) {
      dirty = true; paper.set(preview()); note();
      if (auto()) { saved(''); clearTimeout(timer); timer = setTimeout(save, wait == null ? 700 : wait); }
      else { $('[data-dirty]', body).hidden = false; const b = $('[data-do="seal"]', body); if (b) b.disabled = true; const p = $('.ctr-foot > p', body); if (p) p.textContent = 'Сначала обновите лист'; }
    }
    const clean = () => Object.assign(copy(F), {tv: F.tv && !F.secret, term_days: +F.term_days || 0});
    const holes = () => F.term_kind === 'days' && !(+F.term_days >= 1) ? 'Впишите, на сколько дней' : F.term_kind === 'event' && !F.term_text.trim() ? 'Впишите, до какого события' : '';
    function save() {                // черновик сохраняется сам; пока ответ в пути, правки копятся
      if (dead) return Promise.resolve(); clearTimeout(timer); if (saving) { again = true; return saving; }
      const h = holes(); if (h) { saved(h, true); return Promise.resolve(); }
      const sent = clean(); saved('Сохраняю');
      saving = act('save', {fields: sent}).then(j => { s = j.sheet; ['gives', 'takes', 'fine'].forEach(k => { const rows = F[k].filter(x => x.t.trim()); if (rows.length === s[k].length) rows.forEach((x, i) => { x.id = s[k][i].id; }); }); $('#ctr-h').textContent = s.title; if (!again) { dirty = false; saved('Сохранено'); } })
        .catch(e => { saved(e.offline ? 'Нет связи, сохраню позже' : e.message, true); if (e.offline) timer = setTimeout(save, 3000); }).then(() => { saving = null; if (again) { again = false; return save(); } });
      return saving;
    }
    const refill = k => { $(`[data-list="${k}"]`, body).innerHTML = k === 'fine' ? fineHtml() : rowsHtml(k); };
    body.addEventListener('submit', e => e.preventDefault());
    body.addEventListener('input', e => {
      const t = e.target; if (!t.closest('.ctr-form')) return;
      if (t.dataset.r) F[t.dataset.r][+t.closest('[data-i]').dataset.i].t = t.value;
      else if (t.dataset.hint) F.fine[+t.dataset.hint].hint = t.value;
      else if (t.type === 'checkbox' || t.type === 'radio') return; else if (t.name in F) F[t.name] = t.value; changed();
    });
    body.addEventListener('change', e => {
      const t = e.target;
      if (t.dataset.it) return run('item', {item: t.dataset.it, v: t.value});
      if (!t.closest('.ctr-form') || (t.type !== 'checkbox' && t.type !== 'radio')) return;
      if (t.dataset.mode) { F.fine[+t.dataset.mode].mode = t.value; refill('fine'); const b = $(`[data-mode="${t.dataset.mode}"]:checked`, body); if (b) b.focus({preventScroll: true}); }
      else if (t.name === 'hero') F.heroes = $$('[name=hero]:checked', body).map(x => +x.value);
      else if (t.type === 'checkbox') { F[t.name] = t.checked; $('[data-tvrow]', body).hidden = F.secret; }
      else if (t.name === 'look') { F.look = t.value; $('[data-paper]', body).innerHTML = paperNow(); }
      else { F[t.name] = t.value; term(); if (t.name === 'term_kind' && t.value !== 'none') $(`[data-term="${t.value}"] input`, body).focus({preventScroll: true}); }
      changed(200);
    });
    function addRow(k) { if (F[k].length >= (k === 'fine' ? 6 : 8)) return toast('info', 'Больше строк на лист не поместится'); F[k].push(k === 'fine' ? {id: '', t: '', mode: 'check', hint: ''} : {id: '', t: ''}); refill(k); $$(`[data-r="${k}"]`, body).pop().focus(); }
    body.addEventListener('keydown', e => { const t = e.target; if (e.key !== 'Enter' || !t.dataset || !t.dataset.r) return; e.preventDefault(); const all = $$(`[data-r="${t.dataset.r}"]`, body), n = all[all.indexOf(t) + 1]; if (n) n.focus(); else if (t.value.trim()) addRow(t.dataset.r); });
    function run(a, b) {
      return act(a, b).then(j => { if (j.url) { dead = true; location.href = j.url; return; } const was = s.status; s = j.sheet; if (edits() && dirty && was === s.status && a !== 'save') { $('[data-table]', body).innerHTML = table(); } else draw(); })
        .catch(e => { toast('error', e.offline ? 'Нет связи. Попробуйте ещё раз.' : e.message); if (e.sheet) { s = e.sheet; if (!edits() || !dirty) draw(); } });
    }
    page.addEventListener('click', e => {
      const b = e.target.closest('button'); if (!b || b.disabled) return; const x = b.dataset;
      if ('paper' in x) { const box = $('#ctr-papers', body); box.hidden = !box.hidden; b.setAttribute('aria-expanded', !box.hidden); return; }
      if (x.add) return addRow(x.add);
      if (x.del) { const i = +b.closest('[data-i]').dataset.i, row = F[x.del].splice(i, 1)[0]; refill(x.del); if (row.t.trim()) changed(200); return; }
      if (x.hand) return openWin(url + '?as=' + x.hand, {as: true, done: () => sync()});
      if ('back' in x) return draw();
      if ('price' in x) return run('price', {buy_price: $('[name=rp]', body).value, buy_text: $('[name=rt]', body).value});
      if ('paid' in x) return run('bought', {signer: +$('[name=pays]:checked', body).value});
      if ('decline' in x) { clearTimeout(timer); b.disabled = true; return (saving || Promise.resolve()).then(() => run('decline', {note: $('[data-reply]', body).value})).then(() => { b.disabled = false; }); }
      if ('update' in x) { const h = holes(); return h ? toast('error', h) : run('save', {fields: clean()}); }
      if (!x.do) return;
      const go = () => {
        if (x.do === 'open' || x.do === 'send') { const h = holes(); if (h) return toast('error', h); clearTimeout(timer); b.disabled = true; return (saving || Promise.resolve()).then(() => run(x.do, {fields: clean()})).then(() => { b.disabled = false; }); }
        const p = {signer: +x.sid || 0, item: x.item, v: x.v}; if (x.do === 'peek_yes') p.ids = $$('input:checked', b.closest('.ctr-peek')).map(i => i.value);
        b.disabled = true; return run(x.do, p).then(() => { b.disabled = false; });
      };
      if (x.sure) (window.sure ? window.sure(x.sure, x.yes) : Promise.resolve(confirm(x.sure))).then(ok => { if (ok) go(); }); else go();
    });
    function sync() {                // герой подписал или попросил: обновить, не трогая недописанные правки
      return load(url).then(n => { if (n.role !== s.role) { dead = true; return location.reload(); } if (n.v === s.v && n.onair === s.onair || dead) return; if (own && edits() && n.status === s.status) return; if (!edits() && body.contains(doc.activeElement) && /^r[pt]$/.test(doc.activeElement.name || '')) return; const was = s; s = n; if (was.status === n.status && edits()) { if (!dirty && was.rev === n.rev && was.status === 'open') { $('[data-table]', body).innerHTML = table(); head(); paper.set(preview(), {play: true}); $$('[data-asks]', body).forEach(x => { x.innerHTML = asked(x.dataset.asks); }); ['gives', 'takes', 'fine'].forEach(k => { if (!$(`[data-list="${k}"]`, body).contains(doc.activeElement)) refill(k); }); return; } if (dirty) { if (n.status === 'open') $('[data-table]', body).innerHTML = table(); return; } } draw(); }).catch(e => { if (e.gone) location.href = $('#ctr-head a').href; });
    }
    addEventListener('beforeunload', e => { if (!dead && dirty && s.status === 'open') { e.preventDefault(); e.returnValue = ''; } });
    addEventListener('pagehide', () => { if (!dead && dirty && auto() && !holes()) { const fd = new FormData(); fd.set('csrf_token', csrf()); fd.set('act', 'save'); fd.set('body', JSON.stringify({fields: clean()})); navigator.sendBeacon(page.dataset.act, fd); } });
    draw();
    return {id: s.id, v: () => s.v, reload: sync};
  }

  // уведомления об этом же договоре поверх открытого листа и сцены не нужны
  function hush(t) { if (t) $$('#toasts .toast').forEach(x => { if (x.textContent.indexOf('«' + t + '»') >= 0 || /Мелкий шрифт удалось/.test(x.textContent)) { const b = $('.toast-x', x); if (b) b.click(); } }); }
  const swatches = () => $$('.ctr-sw:empty').forEach(x => { x.innerHTML = P.emblem((x.className.match(/lk-(\w+)/) || [])[1]); });

  /* ================= запуск и опрос ================= */
  swatches(); doc.addEventListener('live:refreshed', swatches);
  const page = $('#ctr-page'); let main = null, seen = {}, sig = null;
  if (page) {
    const D = JSON.parse($('#ctr-data').textContent);
    if (D.sheet.role === 'gm' || D.sheet.role === 'author') main = Gm(page, D);
    else {
      const meta = s => { $('#ctr-h').textContent = s.title; $('#ctr-meta').innerHTML = `<em class="ctr-st st-${s.status}">${D.names[s.status]}</em>${s.left ? `<span>${esc(s.left.t)}</span>` : ''}`; };
      main = View($('#ctr-body'), D.sheet, page.dataset.url, {change: meta, gone: () => { location.href = $('#ctr-head a').href; }}); meta(D.sheet);
    }
  }
  doc.addEventListener('click', e => { const a = e.target.closest && e.target.closest('[data-contract-open]'); if (!a || e.ctrlKey || e.metaKey || e.button) return; e.preventDefault(); openWin(a.href + '/data', {id: +a.dataset.contractOpen, hand: true}); });
  doc.addEventListener('live-data', e => {
    const rows = (e.detail && e.detail.contracts) || [], by = {}; rows.forEach(r => { by[r.id] = r; });
    [main, win && win.view].forEach(v => { if (!v) return; const r = by[v.id]; if (r && r.v !== v.v() || !r && seen[v.id]) v.reload(); });
    seen = by; const over = playing && playing.t || win && win.view && !win.as && win.view.sheet().title || main && main.sheet && main.sheet().title; if (over) { hush(over); setTimeout(() => hush(over), 700); }
    const now = JSON.stringify(rows.map(r => [r.id, r.v, r.n])); if (sig !== null && sig !== now && !main && window.liveRefreshNow) window.liveRefreshNow(); sig = now;      // тайный договор версию кампании не меняет
    const ev = rows.find(r => r.mine && r.ev && r.ev.kind !== 'open' && !mem.get('ctr-ev:' + r.ev.key)); if (ev) return ownScene(ev);
    if (win || playing || doc.hidden) return;
    const r = rows.find(r => r.mine && r.wait && !r.fight && !(main && main.id === r.id) && !mem.get(laterKey(r.id, r.rev)));
    if (r && !(LY && (LY.dialog() || LY.typing()))) { if (!LY || LY.may('contract')) openWin(r.url, {id: r.id}); else LY.wait('contract', 'договор'); }
  });
})();
