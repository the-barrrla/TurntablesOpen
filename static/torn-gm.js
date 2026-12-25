/* «Карта по кускам» у Мастера: «Порвать карту» (templates/torn_new.html) и страница порванной карты (templates/torn_map.html).
   Рвёт static/tear.js прямо здесь: на сервер уходят готовые куски и целая карта. Тайные метки едут отдельно, числами: ни в одной
   картинке их нет (turntables/torn_map.py). */
document.addEventListener('DOMContentLoaded', function () {        // после torn.js и torn-table.js: они подключены ниже, в base.html
  'use strict';
  const doc = document, {post, load, esc, toast} = window.Torn || {}; if (!post) return;
  const ic = n => window.ic ? window.ic(n) : '';
  const TIP = 'Нажмите место на карте, чтобы поставить тайную метку. Она проступит, когда карта срастётся.';

  /* ---------- тайные метки: точки на карте и строки с подписями ---------- */
  function Marks(sheet, list, none, o) {
    let rows = (o.marks || []).map(m => Object.assign({}, m));
    const layer = sheet.querySelector('[data-marks]') || sheet.appendChild(Object.assign(doc.createElement('div'), {className: 'trm-marks'}));
    function draw(focus) {
      layer.innerHTML = rows.map((m, i) => `<span class="trm-dot" style="left:${m.x * 100}%;top:${m.y * 100}%">${i + 1}</span>`).join('');
      list.innerHTML = rows.map((m, i) => `<li><b aria-hidden="true">${i + 1}</b><input maxlength="80" value="${esc(m.t)}" data-i="${i}" aria-label="Подпись метки ${i + 1}" placeholder="Здесь зарыт сундук" autocomplete="off"><button type="button" class="icon-btn" data-del="${i}" aria-label="Убрать метку ${i + 1}" title="Убрать">${ic('u-trash')}</button></li>`).join('');
      none.hidden = rows.length > 0;
      if (focus) { const f = list.querySelector(`[data-i="${rows.length - 1}"]`); if (f) f.focus({preventScroll: innerWidth > 1000}); }
    }
    sheet.addEventListener('click', e => {
      if (!o.on()) return; const r = layer.getBoundingClientRect(), x = (e.clientX - r.left) / r.width, y = (e.clientY - r.top) / r.height;
      if (x < 0 || y < 0 || x > 1 || y > 1) return;
      if (rows.length >= 8) return toast('error', 'Восьми меток на карту достаточно.');
      rows.push({x: +x.toFixed(4), y: +y.toFixed(4), t: ''}); draw(true);
    });
    list.addEventListener('input', e => { if (e.target.dataset.i) rows[+e.target.dataset.i].t = e.target.value; });
    list.addEventListener('change', () => { if (o.change && rows.every(m => m.t.trim())) o.change(rows); });
    list.addEventListener('click', e => { const b = e.target.closest('[data-del]'); if (!b) return; rows.splice(+b.dataset.del, 1); draw(); if (o.change && rows.every(m => m.t.trim())) o.change(rows); });
    draw();
    return {rows: () => rows, set(n) { rows = n.map(m => Object.assign({}, m)); draw(); }, clear() { rows = []; draw(); }, empty: () => rows.findIndex(m => !m.t.trim())};
  }

  /* ================= порвать карту ================= */
  const fresh = doc.getElementById('trm-new');
  if (fresh) {
    const $ = q => fresh.querySelector(q), form = $('form'), sheet = $('[data-sheet]'), cv = $('canvas'), say = t => { $('[data-say]').textContent = t || ''; };
    let pic = null, words = [], parts = null, seed = 1 + Math.floor(Math.random() * 1e6), edge = 'torn', turn = 0, busy = false, auto = '';
    const marks = Marks(sheet, $('[data-mlist]'), $('[data-nomarks]'), {on: () => !!parts});
    const fit = side => { const k = Math.min(1, side / Math.max(pic.naturalWidth, pic.naturalHeight)), c = doc.createElement('canvas'); c.width = Math.round(pic.naturalWidth * k); c.height = Math.round(pic.naturalHeight * k); const x = c.getContext('2d'); x.imageSmoothingQuality = 'high'; x.drawImage(pic, 0, 0, c.width, c.height); if (words.length) MapLabels.paint(x, words, c.width, c.height); return c; };      // words — надписи Мастера поверх карты
    function draw() {
      say(''); if (!pic) return;
      const src = fit(1100); parts = Tear.split(src.width, src.height, +form.n.value, {edge, seed});
      $('.trm-go').disabled = $('[data-again]').disabled = !parts; if (!parts) return say('Так карту не порвать. Попробуйте другое число кусков.');
      const age = Tear.aged(src, {seed}); cv.width = src.width; cv.height = src.height; const c = cv.getContext('2d');
      parts.forEach(p => c.drawImage(Tear.piece(age, p, {edge, seed}), p.box[0], p.box[1]));
      cv.hidden = false; $('[data-empty]').hidden = true; $('[data-hint]').hidden = false; sheet.style.aspectRatio = src.width + ' / ' + src.height;
      parts.size = [src.width, src.height];
    }
    function take(url, name, labels) {
      const now = ++turn, im = new Image(), rows = labels ? labels.rows : []; sheet.classList.add('busy'); if (labels) MapFonts.add(labels.fonts);
      im.onload = async () => {
        if (rows.length) await MapLabels.ready(rows);
        if (now !== turn) return; sheet.classList.remove('busy');
        if (Math.min(im.naturalWidth, im.naturalHeight) < 200 || Math.max(im.naturalWidth, im.naturalHeight) / Math.min(im.naturalWidth, im.naturalHeight) > 4) return say('Карта слишком маленькая или слишком узкая.');
        pic = im; words = rows; marks.clear(); if (!form.title.value.trim() || form.title.value === auto) form.title.value = auto = name || ''; draw(); plaque();
      };
      im.onerror = () => { if (now !== turn) return; sheet.classList.remove('busy'); say('Картинка не открылась. Попробуйте другую.'); };
      im.src = url;
    }
    const plaque = () => { const q = form.map.selectedOptions[0], url = q && q.dataset.plaque, p = $('p[data-plaque]'); p.hidden = !url || !form.hide.checked; if (url) p.querySelector('a').href = url; };
    const veil = () => { $('[data-alias]').hidden = !form.hide.checked; plaque(); }; form.hide.addEventListener('change', veil); veil();
    const pick = () => { const q = form.map.selectedOptions[0]; if (q && q.dataset.src) take(q.dataset.src, q.textContent.trim(), q.dataset.labels && JSON.parse(q.dataset.labels)); };
    form.map.addEventListener('change', pick); form.n.addEventListener('change', draw);
    $('[type=file]').addEventListener('change', e => {
      const f = e.target.files[0]; if (!f) return;
      if (!/^image\/(png|jpeg|webp)$/.test(f.type)) return say('Нужна картинка: png, jpg или webp.');
      const own = form.map.querySelector('[value=own]'); own.hidden = false; own.textContent = f.name; form.map.value = 'own';
      $('[data-file]').textContent = 'Другая'; take(URL.createObjectURL(f), f.name.replace(/\.[^.]+$/, '').replace(/[_-]+/g, ' ').slice(0, 80));
    });
    form.addEventListener('click', e => {
      const b = e.target.closest('[data-edge], [data-again]'); if (!b) return;
      if (b.dataset.edge) { edge = b.dataset.edge; form.querySelectorAll('[data-edge]').forEach(q => q.setAttribute('aria-pressed', q === b)); } else seed = 1 + Math.floor(Math.random() * 1e6);
      draw();
    });
    form.addEventListener('submit', async e => {
      e.preventDefault(); if (busy || !parts) return;
      const title = form.title.value.trim(), hole = marks.empty();
      if (!title) { say('Назовите карту.'); return form.title.focus(); }
      if (hole >= 0) { say('Подпишите метку ' + (hole + 1) + ' или уберите её.'); return form.querySelector(`[data-i="${hole}"]`).focus(); }
      busy = true; const go = $('.trm-go'); go.disabled = true; go.textContent = 'Рвём…'; say('');
      try {
        await new Promise(ok => setTimeout(ok, 30));
        const src = fit(1800), k = src.width / parts.size[0], S = q => [q[0] * k, q[1] * k];
        const big = parts.map(p => ({poly: p.poly.map(S), box: p.box.map(v => v * k), c: S(p.c), nb: p.nb, q: Object.fromEntries(Object.entries(p.q).map(([i, q]) => [i, S(q)]))}));
        const age = Tear.aged(src, {seed}), fd = new FormData(), blob = c => new Promise((ok, no) => c.toBlob(b => b ? ok(b) : no(new Error('Картинка не сохранилась.')), 'image/webp', .92)), put = async (n, c) => { const b = await blob(c); fd.set(n, b, n + (b.type === 'image/webp' ? '.webp' : '.png')); };
        fd.set('csrf_token', (window.LIVE || {}).csrf || '');
        fd.set('body', JSON.stringify({title, hide: form.hide.checked, alias: form.alias.value.trim(), edge, w: src.width, h: src.height, marks: marks.rows(), parts: big.map(p => ({w: p.box[2] - p.box[0], h: p.box[3] - p.box[1], c: p.c, nb: p.q}))}));
        await put('whole', Tear.whole(age, big, {edge}));
        for (let i = 0; i < big.length; i++) await put('p' + i, Tear.piece(age, big[i], {edge, seed}));
        const r = await fetch(fresh.dataset.url, {method: 'POST', body: fd, credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}}).catch(() => { throw new Error('Нет связи с сайтом.'); }), j = await r.json().catch(() => ({}));
        if (!j.ok) throw new Error(j.error || 'Не получилось. Попробуйте ещё раз.');
        location.href = j.url;
      } catch (x) { busy = false; go.disabled = false; go.textContent = 'Порвать карту'; say(x.message); }
    });
    pick();
  }

  /* ================= порванная карта ================= */
  const page = doc.getElementById('trm-map');
  if (page) {
    const $ = q => page.querySelector(q), D = JSON.parse(doc.getElementById('trm-data').textContent), ACT = page.dataset.act;
    let s = D.state, gen = 0, busy = 0, sig = '';
    const run = (act, body) => { gen++; busy++; return post(ACT, act, body).then(j => { if (j.url) { location.href = j.url; return j; } if (j.state) s = j.state; draw(); return j; }, x => { if (x.state) s = x.state; toast('error', x.message); draw(true); throw x; }).finally(() => { gen++; busy--; }); };
    const quiet = p => p.catch(() => {});
    const sheet = $('[data-sheet]'); sheet.style.aspectRatio = s.w + ' / ' + s.h; sheet.innerHTML = '<div class="trm-map"></div><div class="trm-marks" data-marks></div>';
    const AT = {gm: 'у вас', loot: 'в общей добыче', table: 'на столе'}, at = p => p.at === 'hero' ? p.name : AT[p.at];
    const open = () => s.status === 'open';

    $('[data-side]').innerHTML = `<label class="trm-f"><span>Название</span><input data-name maxlength="80" autocomplete="off"></label>
      <div class="trm-checks plates"><label class="check"><input type="checkbox" data-hide> <span>Скрыть название от игроков</span></label></div>
      <label class="trm-f" data-alias-row><span>Что они видят вместо него</span><input data-alias maxlength="80" autocomplete="off" placeholder="Неизвестная карта"></label>
      <div class="trm-f"><span>Тайные метки</span><ol class="trm-mlist" data-mlist></ol><p class="muted" data-nomarks>Пока ни одной.</p></div>
      <div class="trm-checks plates"><label class="check"><input type="checkbox" data-total> <span>Отряд знает, сколько всего кусков</span></label><label class="check"><input type="checkbox" data-tv> <span>Показывать стол на телевизоре</span></label></div>`;
    $('[data-name]').value = s.title; $('[data-name]').addEventListener('change', e => quiet(run('title', {title: e.target.value})));
    const veil = () => quiet(run('veil', {v: $('[data-hide]').checked, name: $('[data-alias]').value})); $('[data-hide]').addEventListener('change', veil); $('[data-alias]').addEventListener('change', veil);
    $('[data-total]').addEventListener('change', e => quiet(run('total', {v: e.target.checked}))); $('[data-tv]').addEventListener('change', e => quiet(run('tv', {v: e.target.checked})));
    const marks = Marks(sheet, $('[data-mlist]'), $('[data-nomarks]'), {marks: s.marks, on: open, change: rows => quiet(run('marks', {marks: rows}))});

    $('[data-rows]').innerHTML = s.pieces.map(p => `<li data-u="${p.u}"><img src="${esc(p.img)}" alt=""><div class="trm-row-h"><b>Кусок ${p.n}</b><small data-at></small></div>
      <label class="trm-f"><span>Где спрятан</span><input data-k="place" maxlength="300" value="${esc(p.place)}" autocomplete="off" placeholder="За портретом в кабинете"></label>
      <label class="trm-f"><span>Надпись на обороте</span><input data-k="note" maxlength="300" value="${esc(p.note)}" autocomplete="off" placeholder="Ищи вторую половину у вдовы"></label>
      <div class="trm-give"><label class="trm-f"><span>Куда отдать</span><select>${D.heroes.map(h => `<option value="hero:${h.id}">${esc(h.name)}</option>`).join('')}<option value="loot">В общую добычу</option><option value="table">Сразу на стол</option><option value="gm">Забрать к себе</option></select></label><button type="button" class="btn btn-ghost" data-give>Отдать</button></div></li>`).join('');
    const rowOf = e => e.target.closest('[data-u]');
    $('[data-rows]').addEventListener('change', e => { const k = e.target.dataset.k; if (k) quiet(run('note', {u: rowOf(e).dataset.u, [k]: e.target.value})); else words(rowOf(e)); });
    function words(li) { const v = li.querySelector('select').value; li.querySelector('[data-give]').textContent = v === 'gm' ? 'Забрать' : v === 'table' ? 'Положить' : 'Отдать'; }
    $('[data-rows]').addEventListener('click', e => {
      const b = e.target.closest('[data-give]'); if (!b) return; const li = rowOf(e), v = li.querySelector('select').value.split(':'); b.disabled = true;
      quiet(run('give', {u: li.dataset.u, to: v[0], hero: +v[1] || 0}).then(() => toast('ok', v[0] === 'hero' ? 'Обрывок отдан' : v[0] === 'gm' ? 'Обрывок у вас' : v[0] === 'loot' ? 'Обрывок в общей добыче' : 'Обрывок на столе'))).then(() => { b.disabled = !open(); });
    });
    $('[data-remove]').addEventListener('click', () => { const t = 'Убрать «' + s.title + '»? ' + (open() ? 'Обрывки пропадут из сумок. ' : 'В материалах она останется. ') + 'Вернуть можно в логе.'; (window.sure ? window.sure(t, 'Убрать') : Promise.resolve(confirm(t))).then(ok => { if (ok) quiet(run('remove')); }); });

    function draw(force) {
      const n = s.pieces.length, on = s.status === 'done';
      $('[data-title]').textContent = s.title;
      $('[data-meta]').innerHTML = on ? '<em class="ok">Собрана</em>' : `<span>Найдено ${s.found} из ${n}</span>${s.found === n ? '<em class="ok">Можно складывать</em>' : ''}${s.onair ? `<span>${ic('u-tv')} На телевизоре</span>` : ''}`;
      const key = JSON.stringify([s.pieces.map(p => [p.at, p.name, p.lost]), s.status, s.marks, s.total_open, s.tv, s.title, s.hid, s.alias]); if (key === sig && !force) return; sig = key;
      sheet.firstChild.innerHTML = on ? `<img class="all" src="${esc(s.whole_img)}" alt="Собранная карта">` : s.pieces.map(p => `<span class="trm-bit${p.at === 'gm' ? ' away' : ''}" style="left:${p.c[0] / s.w * 100}%;top:${p.c[1] / s.h * 100}%;width:${p.w / s.w * 100}%;height:${p.h / s.h * 100}%"><img src="${esc(p.img)}" alt=""></span>`).join('') + s.pieces.map(p => `<b class="trm-num${p.at === 'gm' ? ' away' : ''}" style="left:${p.c[0] / s.w * 100}%;top:${p.c[1] / s.h * 100}%">${p.n}</b>`).join('');
      $('[data-hint]').textContent = on ? 'Метки на карте теперь видят все.' : 'Яркие куски уже у отряда. ' + TIP;
      const act = doc.activeElement; if (JSON.stringify(marks.rows()) !== JSON.stringify(s.marks) && !(act && act.closest && act.closest('[data-mlist]')) && marks.empty() < 0) marks.set(s.marks);
      if (act !== $('[data-name]')) $('[data-name]').value = s.title;
      $('[data-hide]').checked = s.hid; $('[data-alias-row]').hidden = !s.hid; if (act !== $('[data-alias]')) $('[data-alias]').value = s.alias;
      $('[data-total]').checked = s.total_open; $('[data-tv]').checked = s.tv;
      page.querySelectorAll('[data-mlist] :is(input, button), [data-rows] :is(select, button)').forEach(q => { q.disabled = on; }); $('[data-total]').disabled = on;
      s.pieces.forEach(p => { const li = page.querySelector(`[data-rows] [data-u="${p.u}"]`); if (!li) return; const t = li.querySelector('[data-at]'); t.textContent = on ? 'сросся' : at(p) + (p.lost ? '. Героя нет в отряде: заберите обрывок' : ''); t.className = p.lost && !on ? 'bad' : p.at === 'gm' ? '' : 'ok'; if (p.lost && !on && !li.dataset.lost) { li.dataset.lost = 1; const q = li.querySelector('select'); q.value = 'gm'; q.dispatchEvent(new Event('change', {bubbles: true})); } });
    }
    draw();
    (async function poll() {
      if (!doc.hidden && !busy) { const g = gen; try { const n = await load(page.dataset.state + '?v=' + encodeURIComponent(s.v)); if (g === gen && !busy && !n.same) { s = n; draw(); } } catch (x) { if (x.gone) return void (location.href = $('.cw-head-acts a').href); } }
      setTimeout(poll, 1500);
    })();
  }
});
