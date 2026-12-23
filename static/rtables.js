/* Таблицы случайностей (turntables/random_tables.py). Сайт не бросает: Мастер вписывает выпавшее — строка подсвечивается.
   - Блок броска (.rt-widget на странице таблицы и в окне «Бросок по таблице»): поле «Выпало», результат, действие строки
     (в добычу, вещь, состояние, эффект, хиты до 0, спасбросок, проверка, атака, пассивное Восприятие, начать бой, форма действия)
     и «Показать всем» / «Только мне».
   - Окно из других мест: кнопка data-rtable="ключ" (или «ключ1,ключ2» — выбор из них; пусто — все таблицы), data-cid;
     data-roll и data-who — сразу на нужной строке и с отмеченной целью (осложнение погони).
   - Редактор своей таблицы (form.rte) и поиск на списке таблиц. */
(function () {
  'use strict';
  var doc = document;
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]; }); }
  function csrf() { var i = doc.querySelector('input[name=csrf_token]'); return (window.LIVE && window.LIVE.csrf) || (i && i.value) || ''; }
  function post(url, data) {
    var fd = new FormData(); fd.set('csrf_token', csrf());
    Object.keys(data).forEach(function (k) {
      if (Array.isArray(data[k])) data[k].forEach(function (v) { fd.append(k, v); }); else fd.set(k, data[k]);
    });
    return fetch(url, {method: 'POST', body: fd, credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}})
      .then(function (r) { return r.json().catch(function () { return {ok: false, error: 'Не получилось.'}; }); });
  }
  function getJSON(url) { return fetch(url, {credentials: 'same-origin'}).then(function (r) { return r.json(); }); }
  function isInt(s) { return /^\d+$/.test(String(s)); }

  /* ---------- блок броска ---------- */
  function widget(host, t, ctx) {
    host.classList.add('rt-w');
    host.innerHTML =
      '<div class="rt-top"><label class="rt-in-l">Выпало на к' + t.die +
      '<input type="number" class="rt-in" min="1" max="' + t.die + '" inputmode="numeric" autocomplete="off" aria-describedby="rt-hint-' + esc(t.key) + '"></label>' +
      '<p class="muted small" id="rt-hint-' + esc(t.key) + '">Бросьте к' + t.die + ' и впишите результат или нажмите строку.</p></div>' +
      '<div class="rt-res" hidden aria-live="polite"></div>' +
      '<div class="rt-list"><table class="rt-rows"><thead><tr><th scope="col">к' + t.die + '</th><th scope="col">Результат</th></tr></thead><tbody>' +
      t.rows.map(function (r, i) {
        return '<tr data-i="' + i + '" tabindex="0"><td class="rt-n">' + esc(r.label) + '</td><td>' + esc(r.text) +
          (r.act_text ? ' <small class="muted rt-act-hint">(' + esc(r.act_text) + ')</small>' : '') + '</td></tr>';
      }).join('') + '</tbody></table></div>';
    var inp = host.querySelector('.rt-in'), res = host.querySelector('.rt-res'), list = host.querySelector('.rt-list');
    function rowOf(n) {
      for (var i = 0; i < t.rows.length; i++) if (t.rows[i].lo <= n && n <= t.rows[i].hi) return i;
      return -1;
    }
    function show() {
      var n = +inp.value;
      host.querySelectorAll('tr.on').forEach(function (tr) { tr.classList.remove('on'); });
      if (!inp.value || !(n >= 1 && n <= t.die) || Math.floor(n) !== n) { res.hidden = true; res.innerHTML = ''; return; }
      var i = rowOf(n), tr = i >= 0 && host.querySelector('tr[data-i="' + i + '"]');
      if (tr) {
        tr.classList.add('on');
        var top = tr.offsetTop - list.clientHeight / 2 + tr.clientHeight / 2;
        if (list.scrollHeight > list.clientHeight) list.scrollTo({top: Math.max(0, top), behavior: 'smooth'});
      }
      res.innerHTML = result(t, ctx, n, i >= 0 ? t.rows[i] : null);
      res.hidden = false;
    }
    inp.addEventListener('input', show);
    host.addEventListener('click', function (e) {
      var tr = e.target.closest('tr[data-i]');
      if (tr && list.contains(tr)) { inp.value = t.rows[+tr.dataset.i].lo; show(); inp.focus(); return; }
      var b = e.target.closest('button[data-rt]'); if (!b) return;
      act(b, t, ctx, +inp.value, host);
    });
    host.addEventListener('keydown', function (e) {
      var tr = e.target.closest && e.target.closest('tr[data-i]');
      if (tr && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); tr.click(); }
    });
    return inp;
  }

  /* Кому: герои отряда, а если есть — спутники, НПС в сцене, враги и НПС в бою (по группам).
     o.heroes — только герои (проверки, пассивное Восприятие), o.one — одна цель (атака), o.all — все отмечены. */
  function heroesHtml(ctx, o) {
    o = o || {};
    var list = ctx.targets || ctx.heroes.map(function (h) { return {key: 'pc:' + h.id, name: h.name, group: 'Отряд'}; });
    if (o.heroes) list = list.filter(function (p) { return p.key.indexOf('pc:') === 0; });
    if (!list.length) return '<p class="muted small">В кампании нет героев.</p>';
    var groups = [];
    list.forEach(function (p) {
      var g = groups.filter(function (x) { return x.name === p.group; })[0];
      if (!g) groups.push(g = {name: p.group, items: []});
      g.items.push(p);
    });
    /* Цели — чипами; при нескольких группах подпись группы стоит слева от её чипов (на телефоне — над ними). */
    return '<div class="rt-who">' + groups.map(function (g) {
      var chips = '<div class="rt-heroes" role="group" aria-label="Кому: ' + esc(g.name) + '">' + g.items.map(function (p) {
        return '<label class="check"><input type="' + (o.one ? 'radio' : 'checkbox') + '" name="who" value="' + esc(p.key) + '"' +
          (o.all ? ' checked' : '') + '> ' + esc(p.name) + '</label>';
      }).join('') + '</div>';
      return groups.length > 1 ? '<div class="rt-tg"><span class="rt-grp">' + esc(g.name) + '</span>' + chips + '</div>' : chips;
    }).join('') + '</div>';
  }
  /* Поля «Выпало на 2к6 дробящий» для частей урона строки (r.act_dmg — подписи с сервера). */
  function dmgInputs(r) {
    return r.act.dmg.map(function (p, i) {
      var fixed = isInt(p.dice);
      return '<label class="small-f">' + (fixed ? 'Урон' : 'Выпало на') + ' ' + esc(r.act_dmg[i] || p.dice) +
        '<input type="number" name="dmg_' + i + '" min="0" inputmode="numeric" value="' + (fixed ? esc(p.dice) : '') + '"' + (fixed ? ' readonly' : '') + '></label>';
    }).join('');
  }
  function coinWord(k) { return {cp: 'мм', sp: 'см', ep: 'эм', gp: 'зм', pp: 'пм'}[k] || k; }
  function result(t, ctx, n, r) {
    var h = '<div class="rt-res-head"><span class="rt-res-n">' + n + '</span><div class="rt-res-text">' +
      (r ? (String(+r.label) === String(n) ? '' : '<small class="muted">' + esc(r.label) + '</small>') +   // «8» над «8» не повторяем, «56–65» — да
        '<b>' + esc(r.text) + '</b>' : '<b>Ни одна строка не подходит.</b>') + '</div></div>';
    var a = r && r.act;
    if (a && a.t === 'loot') {
      h += '<div class="rt-act"><b class="rt-act-t">В общую добычу</b>' + (a.items.length ? '<p class="small">' + a.items.map(esc).join(', ') + '</p>' : '') +
        '<div class="row">' + a.coins.map(function (c, i) {
          var fixed = isInt(c.dice);
          return '<label class="small-f">' + (fixed ? '' : 'Выпало на ' + esc(c.dice)) + (c.mul !== 1 ? (fixed ? esc(c.dice) : '') + ' × ' + c.mul : '') + ' ' + coinWord(c.k) +
            '<input type="number" name="coin_' + i + '" min="0" inputmode="numeric" value="' + (fixed ? esc(c.dice) : '') + '"' + (fixed ? ' readonly' : '') + '></label>';
        }).join('') + '<button type="button" class="btn" data-rt="loot">' + 'В добычу</button></div></div>';
    } else if (a && (a.t === 'cond' || a.t === 'mark')) {
      var cname = a.t === 'cond' ? (ctx.conds.filter(function (c) { return c.id === a.cond; })[0] || {}).name : '';
      var alt = a.t === 'cond' && a.alt && a.alt.length ? [a.cond].concat(a.alt) : null;      // «ослеплён или оглох» — выбор Мастера
      h += '<div class="rt-act"><b class="rt-act-t">' + (alt ? 'Состояние на выбор' + (a.mark ? ' и эффект' : '') :
          a.t === 'cond' ? 'Состояние «' + esc(cname) + '»' + (a.mark ? ' и эффект' : '') : 'Эффект герою: ' + esc(a.text || r.text)) + '</b>' +
        heroesHtml(ctx) + '<div class="row">' +
        (alt ? '<label class="small-f">Что вышло <select name="cond">' + alt.map(function (id) {
          return '<option value="' + esc(id) + '">' + esc((ctx.conds.filter(function (c) { return c.id === id; })[0] || {}).name || id) + '</option>';
        }).join('') + '</select></label>' : '') +
        (t.dur ? '<label class="small-f">Срок: выпало на ' + esc(t.dur.dice) + ' (' + esc(t.dur.unit) + ')' +
          '<input type="number" name="dur" min="1" max="100" inputmode="numeric" required></label>' : '') +       // безумие: снимут часы мира
        (a.t === 'cond' ? '<label class="small-f">Раунды <input type="number" name="rounds" min="1" inputmode="numeric" value="' + (a.rounds || '') + '" placeholder="' +
          (t.dur ? 'по сроку' : 'без срока') + '"></label>' : '') +
        '<button type="button" class="btn" data-rt="' + a.t + '">' + (a.t === 'cond' ? 'Поставить' : 'Добавить') + '</button></div></div>';
    } else if (a && (a.t === 'hp0' || a.t === 'hp0-stable')) {
      var stable = a.t === 'hp0-stable';
      h += '<div class="rt-act"><b class="rt-act-t">' + (stable ? 'Хиты до 0: без сознания, но стабилизирован' : 'Хиты до 0: без сознания, спасброски от смерти') + '</b>' +
        heroesHtml(ctx) + '<div class="row"><button type="button" class="btn" data-rt="hp0">' +
        (stable ? 'Уронить и стабилизировать' : 'Уронить до 0') + '</button></div></div>';
    } else if (a && a.t === 'save') {
      h += '<div class="rt-act"><b class="rt-act-t">' + esc(r.act_text) + '</b>' + heroesHtml(ctx) + '<div class="row">' + dmgInputs(r) +
        '<button type="button" class="btn" data-rt="save">Попросить спасбросок</button></div>' +
        '<p class="muted small">Героям откроется окно броска, врагам к20 впишете сами; урон и состояния — по «Применить» на «Отряде».</p></div>';
    } else if (a && a.t === 'check') {
      h += '<div class="rt-act"><b class="rt-act-t">' + esc(r.act_text) + '</b>' + heroesHtml(ctx, {heroes: true}) +
        '<div class="row"><button type="button" class="btn" data-rt="check">Попросить бросок</button></div>' +
        '<p class="muted small">Из вариантов сайт возьмёт тот, где у героя бонус больше; Сл игрокам не видна.' +
        ' Что будет при провале, решаете вы по тексту строки.</p></div>';
    } else if (a && a.t === 'attack') {
      h += '<div class="rt-act"><b class="rt-act-t">' + esc(r.act_text) + '</b>' + heroesHtml(ctx, {one: true}) + '<div class="row">' +
        '<label class="small-f">Выпало на к20<input type="number" name="d20" min="1" max="20" inputmode="numeric"></label>' + dmgInputs(r) +
        '<button type="button" class="btn" data-rt="attack">Атаковать</button></div>' +
        '<p class="muted small">Сайт сложит к20 с бонусом и сравнит с КД цели. На 20 — критическое попадание: ' +
        (ctx.crit === 'max' ? 'впишите обычный бросок урона, максимум костей сайт прибавит сам.' :
          ctx.crit === 'double' ? 'впишите обычный бросок урона, сайт удвоит итог.' : 'кубики урона бросьте дважды.') + '</p></div>';
    } else if (a && a.t === 'passive') {
      h += '<div class="rt-act"><b class="rt-act-t">Против пассивного Восприятия героев</b>' + heroesHtml(ctx, {heroes: true, all: true}) + '<div class="row">' +
        '<label class="small-f">Итог его проверки<input type="number" name="total" inputmode="numeric"></label>' +
        '<button type="button" class="btn" data-rt="passive">Кто заметил</button></div>' +
        '<p class="muted small">Заметит тот, у кого пассивное Восприятие выше итога. Видите только вы.</p></div>';
    } else if (a && a.t === 'item') {
      h += '<div class="rt-act"><b class="rt-act-t">Вещь «' + esc(a.name) + '»</b><p class="muted small">Описание вещи — текст строки.</p>' +
        heroesHtml(ctx, {heroes: true, one: true}) + '<div class="row">' +
        '<button type="button" class="btn" data-rt="item-hero">Выдать герою</button>' +
        '<button type="button" class="btn btn-ghost" data-rt="item-loot">В добычу</button></div></div>';
    } else if (a && a.t === 'combat') {
      h += '<div class="rt-act"><b class="rt-act-t">' + (ctx.combat ? 'Добавить в идущий бой' : 'Начать бой') + '</b><div class="row">' +
        a.enemies.map(function (en, i) {
          var fixed = isInt(en.count);
          return '<label class="small-f">' + esc(en.name) + (fixed ? '' : ' <span class="muted">(' + esc(en.count) + ')</span>') +
            '<input type="number" name="en_' + i + '" min="1" max="20" inputmode="numeric" value="' + (fixed ? esc(en.count) : '') + '" placeholder="сколько"></label>';
        }).join('') + '<button type="button" class="btn" data-rt="combat">' + (ctx.combat ? '+ Враги' : 'Начать бой') + '</button></div></div>';
    } else if (a && a.t === 'action') {
      h += '<div class="rt-act"><b class="rt-act-t">Форма действия</b><div class="row"><label class="small-f">Кто <select name="actor">' +
        ctx.parts.map(function (p) { return '<option value="' + esc(p.key) + '">' + esc(p.name) + (p.group ? ' (' + esc(p.group) + ')' : '') + '</option>'; }).join('') +
        '</select></label><button type="button" class="btn" data-rt="action"' + (ctx.parts.length ? '' : ' disabled') + '>Открыть форму</button></div></div>';
    }
    // у строки с действием главная кнопка — действие, «Показать всем» / «Только мне» — тише, отдельной строкой внизу
    var sh = a ? 'btn btn-ghost btn-small' : 'btn';
    h += '<div class="rt-res-btns' + (a ? ' rt-res-foot' : '') + '"><button type="button" class="' + sh + '" data-rt="all">Показать всем</button>' +
      '<button type="button" class="btn btn-ghost' + (a ? ' btn-small' : '') + '" data-rt="me">Только мне</button><span class="rt-status small" role="status"></span></div>';
    return h;
  }
  function act(b, t, ctx, n, host) {
    var res = host.querySelector('.rt-res'), st = res.querySelector('.rt-status');
    function say(text, bad) { st.textContent = text; st.classList.toggle('bad', !!bad); }
    var r = null;
    for (var i = 0; i < t.rows.length; i++) if (t.rows[i].lo <= n && n <= t.rows[i].hi) { r = t.rows[i]; break; }
    var kind = b.dataset.rt;
    if (kind === 'all' || kind === 'me') {
      b.disabled = true;
      post(t.roll, {roll: n, show: kind}).then(function (j) {
        b.disabled = false;
        if (!j.ok) { say(j.error || 'Не получилось.', true); return; }
        say(j.shown ? '✓ Показано всем' : '✓ Записано для себя');
      });
      return;
    }
    var data = {roll: n};
    if (kind === 'loot') {
      res.querySelectorAll('input[name^=coin_]').forEach(function (x) { data[x.name] = x.value; });
    } else if (kind === 'cond' || kind === 'mark' || kind === 'hp0') {
      data.who = Array.prototype.map.call(res.querySelectorAll('input[name=who]:checked'), function (x) { return x.value; });
      var rd = res.querySelector('input[name=rounds]'); if (rd) data.rounds = rd.value;
      var cs = res.querySelector('select[name=cond]'); if (cs) data.cond = cs.value;
      if (!data.who.length) { say('Отметьте, кому.', true); return; }
      var du = res.querySelector('input[name=dur]');
      if (du) { if (!du.value) { say('Впишите срок: сколько выпало на ' + t.dur.dice + '.', true); du.focus(); return; } data.dur = du.value; }
    } else if (kind === 'save' || kind === 'check' || kind === 'attack' || kind === 'passive') {
      data.who = Array.prototype.map.call(res.querySelectorAll('input[name=who]:checked'), function (x) { return x.value; });
      res.querySelectorAll('input[name^=dmg_], input[name=d20], input[name=total]').forEach(function (x) { data[x.name] = x.value; });
      if (!data.who.length) { say(kind === 'attack' ? 'Отметьте, кого атакуют.' : 'Отметьте, кому.', true); return; }
    } else if (kind === 'item-hero' || kind === 'item-loot') {
      data.to = kind === 'item-hero' ? 'hero' : 'loot';
      var who = res.querySelector('input[name=who]:checked');
      if (kind === 'item-hero') { if (!who) { say('Отметьте героя.', true); return; } data.who = who.value; }
    } else if (kind === 'combat') {
      var list = [], miss = false;
      r.act.enemies.forEach(function (en, i) {
        var v = +res.querySelector('input[name=en_' + i + ']').value;
        if (!v) { miss = true; return; }
        list.push({enemy_pick: en.name, enemy_count: String(Math.min(20, v)), hp_mode: 'std'});
      });
      if (miss) { say('Впишите, сколько врагов выпало.', true); return; }
      location.href = ctx.party + '?' + (ctx.combat ? 'add_enemies=' : 'enemies=') + encodeURIComponent(JSON.stringify(list)) + '#combat';
      return;
    } else if (kind === 'action') {
      var actor = res.querySelector('select[name=actor]').value;
      location.href = ctx.action + '?actor=' + encodeURIComponent(actor) + '&ty=' + encodeURIComponent(r.act.ty) +
        '&desc=' + encodeURIComponent(t.name + ': ' + r.text) + '&next=' + encodeURIComponent(location.pathname + location.search);
      return;
    }
    b.disabled = true;
    post(t.apply, data).then(function (j) {
      b.disabled = false;
      say(j.ok ? '✓ ' + j.done : (j.error || 'Не получилось.'), !j.ok);
      if (j.ok && j.url) {         // спасбросок — к таблице «Применить» на «Отряде», проверка — к просьбам о бросках
        var go = doc.createElement('a'); go.href = j.url; go.textContent = (j.url_text || 'Открыть') + ' →';
        st.appendChild(doc.createTextNode(' ')); st.appendChild(go);
      }
      if (j.ok && window.livePoll) window.livePoll(true);
    });
  }

  doc.querySelectorAll('.rt-widget[data-table]').forEach(function (host) {
    try { widget(host, JSON.parse(host.dataset.table), JSON.parse(host.dataset.ctx)); } catch (e) { /* остаётся таблица без скрипта */ }
  });

  /* ---------- окно «Бросок по таблице» из других мест ---------- */
  var dlg = null;
  function dialog() {
    if (dlg) return dlg;
    dlg = doc.createElement('dialog');
    dlg.className = 'modal rt-dlg';
    var ic = (window.MUSIC && window.MUSIC.icons) ? '<svg class="ic" aria-hidden="true" focusable="false"><use href="' + esc(window.MUSIC.icons) + '#u-dice"></use></svg> ' : '';
    dlg.innerHTML = '<div class="rt-dlg-head"><h2>' + ic + 'Таблицы случайностей</h2><button type="button" class="linkbtn" data-rt-close aria-label="Закрыть">✕</button></div>' +
      '<div class="rt-dlg-body"></div>';
    doc.body.appendChild(dlg);
    dlg.addEventListener('click', function (e) {
      if (e.target === dlg || e.target.closest('[data-rt-close]')) { dlg.close(); return; }
      var b = e.target.closest('[data-rt-open]'); if (b) openTable(dlg.dataset.cid, b.dataset.rtOpen);
    });
    return dlg;
  }
  function body() { return dialog().querySelector('.rt-dlg-body'); }
  function chooser(cid, only) {
    var cat = only && only.indexOf('cat:') === 0 ? only.slice(4) : '', keys = only && !cat ? only.split(',') : null;
    body().innerHTML = '<p class="muted">Загружаю…</p>';
    getJSON('/campaign/' + cid + '/tables?format=json').then(function (j) {
      var groups = j.tables.map(function (g) {
        return {cat: g.cat, items: g.items.filter(function (t) { return (!keys || keys.indexOf(t.key) >= 0) && (!cat || g.cat === cat); })};
      }).filter(function (g) { return g.items.length; });
      if (keys && groups.length === 1 && groups[0].items.length === 1) { openTable(cid, groups[0].items[0].key); return; }
      body().innerHTML = (keys || cat ? '' : '<input type="search" class="rt-search" placeholder="Найти таблицу…" aria-label="Найти таблицу" data-rt-dsearch>') +
        groups.map(function (g) {
          return '<section class="rt-cat"><h3>' + esc(g.cat) + '</h3><div class="rt-grid">' + g.items.map(function (t) {
            return '<button type="button" class="rt-card" data-rt-open="' + esc(t.key) + '" data-name="' + esc(t.name.toLowerCase()) + '">' +
              '<span class="rt-die">к' + t.die + '</span><span class="rt-card-main"><b>' + esc(t.name) + '</b></span></button>';
          }).join('') + '</div></section>';
        }).join('') + '<p class="small"><a href="/campaign/' + cid + '/tables">Все таблицы, включая свои →</a></p>';
      var s = body().querySelector('[data-rt-dsearch]'); if (s) { s.addEventListener('input', function () { filter(body(), s.value); }); s.focus(); }
    }).catch(function () { body().innerHTML = '<p class="muted">Не получилось загрузить таблицы.</p>'; });
  }
  function openTable(cid, key, at) {
    body().innerHTML = '<p class="muted">Загружаю…</p>';
    getJSON('/campaign/' + cid + '/tables/' + encodeURIComponent(key) + '?format=json').then(function (j) {
      var t = j.table;
      body().innerHTML = '<div class="rt-dlg-title">' +
        '<h3>' + esc(t.name) + ' <span class="rt-die">к' + t.die + '</span></h3><a class="small" href="' + esc(t.url) + '">страница таблицы →</a></div>' +
        (t.note ? '<p class="muted small">' + esc(t.note) + '</p>' : '') + '<div class="rt-widget-dlg"></div>';
      var inp = widget(body().querySelector('.rt-widget-dlg'), t, j.ctx);
      if (at && at.roll) {
        inp.value = at.roll; inp.dispatchEvent(new Event('input'));
        body().querySelectorAll('.rt-res input[name=who]').forEach(function (x) { if (at.who) x.checked = x.value === at.who; });
      }
      setTimeout(function () { try { inp.focus({preventScroll: true}); } catch (e) { inp.focus(); } }, 40);
    }).catch(function () { body().innerHTML = '<p class="muted">Не получилось загрузить таблицу.</p>'; });
  }
  doc.addEventListener('click', function (e) {
    var b = e.target.closest('[data-rtable]'); if (!b) return;
    e.preventDefault();
    var cid = b.dataset.cid || (window.LIVE && window.LIVE.cid), d = dialog(), keys = b.dataset.rtable || '';
    if (!cid) return;
    d.dataset.cid = cid; d.dataset.only = keys;
    if (keys && keys.indexOf(',') < 0 && keys.indexOf('cat:') !== 0) { d.dataset.single = '1'; openTable(cid, keys, {roll: b.dataset.roll, who: b.dataset.who}); } else { delete d.dataset.single; chooser(cid, keys); }
    if (d.showModal) { if (!d.open) d.showModal(); } else d.setAttribute('open', '');
  });

  /* ---------- поиск на списке таблиц ---------- */
  function filter(root, q) {
    q = q.trim().toLowerCase();
    var any = false;
    root.querySelectorAll('.rt-cat').forEach(function (sec) {
      var shown = 0;
      sec.querySelectorAll('.rt-card').forEach(function (c) { var ok = !q || c.dataset.name.indexOf(q) >= 0; c.hidden = !ok; if (ok) shown++; });
      sec.hidden = !shown; if (shown) any = true;
    });
    var none = root.querySelector('.rt-none'); if (none) none.hidden = any;
  }
  var search = doc.querySelector('[data-rt-search]');
  if (search) search.addEventListener('input', function () { filter(doc, search.value); });

  /* ---------- редактор своей таблицы ---------- */
  var form = doc.querySelector('form.rte');
  if (!form) return;
  var rowsEl = form.querySelector('.rte-rows'), tpl = doc.getElementById('rte-row-tpl'), dieSel = form.querySelector('.rte-die');
  var PH = {loot: 'Зелье лечения, 2 Факел; 2к6×10 зм', combat: '1к4+1 Волк, Капитан бандитов', mark: 'текст метки (пусто — текст строки)',
            save: 'Ловкость 12; 2к6 дробящий; сбитый с ног', item: 'название вещи (описание — текст строки)', check: 'Сила (Атлетика) или Ловкость (Акробатика); Сл 10', attack: '+3; 1к6+1 колющий'};
  function sync(li) {
    var kind = li.querySelector('select[name=act]').value;
    li.querySelectorAll('[data-for]').forEach(function (el) { el.hidden = (' ' + el.dataset.for + ' ').indexOf(' ' + kind + ' ') < 0; });
    var p = li.querySelector('input[name=param]'); p.placeholder = PH[kind] || '';
  }
  function addRow(r) {
    var li = tpl.content.firstElementChild.cloneNode(true);
    li.querySelectorAll('input[type=number]').forEach(function (x) { x.max = dieSel.value; });
    if (r) { li.querySelector('[name=lo]').value = r.lo; li.querySelector('[name=hi]').value = r.hi === r.lo ? '' : r.hi; li.querySelector('[name=text]').value = r.text; }
    rowsEl.appendChild(li); sync(li);
    return li;
  }
  rowsEl.querySelectorAll('.rte-row').forEach(sync);
  if (!rowsEl.children.length) for (var k = 0; k < 3; k++) addRow(null);
  form.addEventListener('change', function (e) {
    if (e.target.name === 'act') sync(e.target.closest('.rte-row'));
    if (e.target === dieSel) form.querySelectorAll('.rte-row input[type=number]').forEach(function (x) { x.max = dieSel.value; });
  });
  form.addEventListener('click', function (e) {
    var x = e.target.closest('.rte-x');
    if (x) { x.closest('.rte-row').remove(); if (!rowsEl.children.length) addRow(null); return; }
    if (e.target.closest('[data-rte-add]')) { addRow(null).querySelector('[name=lo]').focus(); return; }
    if (e.target.closest('[data-rte-number]')) {
      var lis = rowsEl.querySelectorAll('.rte-row'), n = lis.length, die = +dieSel.value, step = (die % n === 0 && n < die) ? die / n : 1;
      lis.forEach(function (li, i) { li.querySelector('[name=lo]').value = i * step + 1; li.querySelector('[name=hi]').value = step > 1 ? (i + 1) * step : ''; });
      return;
    }
    var p = e.target.closest('[data-rte-paste]'); if (!p) return;
    var note = form.querySelector('.rte-paste-note'), text = form.querySelector('.rte-paste-text').value;
    if (!text.trim()) { note.textContent = 'Вставьте список.'; return; }
    post(form.dataset.parse, {die: dieSel.value, text: text}).then(function (j) {
      if (!j.ok || !j.rows.length) { note.textContent = 'Не нашлось ни одной строки.'; return; }
      if (p.dataset.rtePaste === 'replace') rowsEl.innerHTML = '';
      else rowsEl.querySelectorAll('.rte-row').forEach(function (li) { if (!li.querySelector('[name=text]').value.trim() && !li.querySelector('[name=lo]').value) li.remove(); });
      j.rows.forEach(addRow);
      note.textContent = 'Строк: ' + j.rows.length + '. ' + (j.problems || []).join(' ');
      form.querySelector('.rte-paste-text').value = '';
      form.dispatchEvent(new Event('input', {bubbles: true}));
    });
  });
})();
