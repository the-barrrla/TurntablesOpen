/* Поле — звук мест у Мастера (вызывается из static/vtt.js как VTTSound(api), после света): «⋯ → Звук мест» или клавиша U.
   Касание поля ставит круг со звуком из плеера («Фон», «Музыка») или своим файлом; дальше — радиус, громкость, «громче ближе
   к центру», «глуше за стеной», «Послушать» (только на этом устройстве). Что слышно на телевизоре, считает сервер по ближайшему
   герою (turntables/vtt_sound.py) и играет плеер (static/music.js). Игрокам круги не приходят. */
window.VTTSound = function (api) {
  'use strict';
  if (api.mode !== 'gm' || api.root.dataset.as === 'tv') return;
  var G = window.VTTGeom, S = api.S, root = api.root, U = api.urls, ic = api.ic, esc = api.esc, toast = api.toast;
  var NS = 'http://www.w3.org/2000/svg', lib = null, asked = false, track = 0, sel = null, drag = null, lkey = '', listen = null;
  var box = document.createElement('div'); box.className = 'vtt-lights vtt-sounds'; api.over.appendChild(box);
  var rings = document.createElementNS(NS, 'g'); rings.setAttribute('class', 'vtt-lrings'); api.stage.querySelector('.vtt-lines').appendChild(rings);
  var file = document.createElement('input'); file.type = 'file'; file.accept = 'audio/*'; file.hidden = true; file.setAttribute('aria-label', 'Свой звук'); root.appendChild(file);
  function post(f) { return api.post(U.sound, f); }
  function on() { return api.tool && api.tool() === 'sound'; }
  function list() { return S.sounds || []; }
  function byId(id) { return list().filter(function (s) { return s.id === id; })[0] || null; }
  function ftpx(ft) { var g = api.grid(); return ft / (g.ft || 5) * (g.type === 'none' ? 70 : g.px); }
  function sub(force) { if (on() && api.redrawSub && (force || !root.querySelector('[data-vtt-sub] :focus'))) api.redrawSub(); }
  function near(s) {              // герой в круге — место звучит
    return Object.keys(S.tokens).some(function (id) { var t = S.tokens[id]; return t.kind === 'pc' && !t.hidden && Math.hypot(t.x - s.x, t.y - s.y) <= ftpx(s.r); });
  }
  function draw(force) {
    var l = list(), key = JSON.stringify([l, on(), sel, api.grid().px, l.map(near)]);
    if ((key === lkey && !force) || drag) return; lkey = key;
    box.classList.toggle('on', on());
    box.innerHTML = l.map(function (s) {
      var tip = esc(s.name || 'Звук удалён из плеера') + ': ' + s.r + ' фт.' + (s.on ? (near(s) ? ', звучит' : '') : ', выключен');
      return '<button type="button" class="vlight snd' + (s.on && s.name ? '' : ' off') + (sel === s.id ? ' sel' : '') + '" style="left:' + s.x + 'px;top:' + s.y + 'px" data-snd="' + s.id + '" aria-label="' + tip + '" data-tip="' + tip + '">' + ic('u-sound') + '</button>';
    }).join('');
    rings.innerHTML = '';
    l.forEach(function (s) {
      if (!(on() || sel === s.id)) return;
      var c = document.createElementNS(NS, 'circle'); c.setAttribute('cx', s.x); c.setAttribute('cy', s.y); c.setAttribute('r', ftpx(s.r));
      c.setAttribute('class', 'vlr snd' + (s.on ? '' : ' dim') + (s.on && near(s) ? ' live' : '')); rings.appendChild(c);
    });
  }

  /* ---------- звуки плеера ---------- */
  function setLib(j) { lib = (j.tracks || []).filter(function (t) { return t.kind !== 'sfx'; }); if (!of(track)) track = 0; }
  function load() {
    if (asked) return; asked = true;
    fetch(U.music_lib, {credentials: 'same-origin'}).then(function (r) { return r.json(); }).then(function (j) { setLib(j); sub(true); }).catch(function () { asked = false; toast('error', 'Не получилось открыть список звуков. Проверьте связь.'); });
  }
  function of(id) { return (lib || []).filter(function (t) { return t.id === id; })[0] || null; }
  function options(cur) {
    var h = of(cur) ? '' : '<option value="0">— выберите —</option>';
    [['ambient', 'Фон'], ['music', 'Музыка']].forEach(function (k) {
      var l = (lib || []).filter(function (t) { return t.kind === k[0]; });
      if (l.length) h += '<optgroup label="' + k[1] + '">' + l.map(function (t) { return '<option value="' + t.id + '"' + (t.id === cur ? ' selected' : '') + '>' + esc(t.name) + '</option>'; }).join('') + '</optgroup>';
    });
    return h;
  }
  function vol(v, g) { v /= 100; return Math.min(1, v * v * (g || 1)); }
  function hush() { if (listen) { listen.el.pause(); listen = null; sub(true); } }
  function hear() {
    if (listen) return hush();
    var s = sel != null ? byId(sel) : null, t = of(s ? s.t : track); if (!t) return;
    listen = {el: new Audio(t.src), t: t}; listen.el.loop = true; listen.el.volume = vol(s ? s.v : 60, t.gain / 100);
    listen.el.play().catch(function () { hush(); toast('error', 'Файл не играет в этом браузере.'); }); sub(true);
  }

  /* ---------- подпанель ---------- */
  function sw(k, val, label) { return '<label class="switch"><input type="checkbox" data-snd-flag="' + k + '"' + (val ? ' checked' : '') + '><span class="slider"></span> ' + label + '</label>'; }
  var prevSub = api.subFor, prevTap = api.extTap;
  api.subFor = function (tool) {
    if (tool !== 'sound') return prevSub ? prevSub(tool) : null;
    load();
    var s = sel != null ? byId(sel) : null, cur = s ? s.t : track;
    var h = '<div class="snd-card"><div class="snd-row"><label class="vtt-sel">Звук <select data-snd-track' + (lib ? '' : ' disabled') + '>' + (lib ? options(cur) : '<option>Загружаю…</option>') + '</select></label>' +
      '<button type="button" class="btn btn-small btn-ghost" data-snd-a="listen" aria-pressed="' + !!listen + '"' + (of(cur) ? '' : ' disabled') + '>' + (listen ? ic('u-pause') + ' Стоп' : '▶ Послушать') + '</button>' +
      '<button type="button" class="btn btn-small btn-ghost" data-snd-a="file">' + ic('u-plus') + ' Свой файл</button></div>';
    if (!s) return h + '<p>' + (of(cur) ? 'Коснитесь поля, чтобы поставить звук.' : 'Выберите звук, затем коснитесь поля.') + '</p></div>';
    return h + '<div class="snd-row"><label class="vtt-sel">Радиус, фт. <input type="number" min="5" max="500" step="5" inputmode="numeric" data-snd-r value="' + s.r + '"></label>' +
      '<label class="vtt-sel">Громкость <input type="range" min="0" max="100" step="5" data-snd-v value="' + s.v + '"><output>' + s.v + '</output></label>' +
      '<button type="button" class="btn btn-small btn-ghost" data-snd-a="del">' + ic('u-trash') + ' Убрать</button></div>' +
      '<div class="snd-row">' + sw('on', s.on, 'Звучит') + sw('near', s.near, 'Громче ближе к центру') + sw('wall', s.wall, 'Глуше за стеной') + '</div></div>';
  };
  api.extTap = function (tool, pt, e, dbl) {
    if (tool !== 'sound') return prevTap ? prevTap(tool, pt, e, dbl) : false;
    if (sel != null) { pick(null); return true; }
    if (!track) { toast('info', 'Сначала выберите звук.'); return true; }
    var to = spot(pt, e);
    post({action: 'add', x: to[0], y: to[1], t: track}).then(function (j) { if (j && j.ok) pick(j.id); });
    return true;
  };
  function spot(pt, e) { var g = api.grid(); return g.type === 'none' || e.shiftKey ? [pt.x, pt.y] : G.cellCenter(g, G.cellOf(g, pt.x, pt.y)); }
  function pick(id) { if (id !== sel) hush(); sel = id; draw(true); sub(true); }

  /* круг: касание — выбрать, протяжка — передвинуть */
  box.addEventListener('pointerdown', function (e) {
    var b = e.target.closest('[data-snd]'); if (!b || !on()) return;
    e.preventDefault(); e.stopPropagation();
    try { b.setPointerCapture(e.pointerId); } catch (_) {}
    drag = {el: b, id: +b.dataset.snd, pid: e.pointerId, x: e.clientX, y: e.clientY, moved: false, to: null};
  });
  box.addEventListener('pointermove', function (e) {
    if (!drag || e.pointerId !== drag.pid) return;
    if (!drag.moved && Math.abs(e.clientX - drag.x) + Math.abs(e.clientY - drag.y) <= 6) return;
    drag.to = spot(api.toMap(e.clientX, e.clientY), e); drag.moved = true; api.hold = true;
    drag.el.style.left = drag.to[0] + 'px'; drag.el.style.top = drag.to[1] + 'px';
  });
  function dEnd(e) {
    if (!drag || e.pointerId !== drag.pid) return;
    var d = drag; drag = null; api.hold = false;
    if (!d.moved) return pick(sel === d.id ? null : d.id);
    if (e.type === 'pointerup' && d.to) post({action: 'edit', id: d.id, x: d.to[0], y: d.to[1]}).then(function () { draw(true); }); else draw(true);
  }
  box.addEventListener('pointerup', dEnd); box.addEventListener('pointercancel', dEnd);

  root.addEventListener('click', function (e) {
    if (e.target.closest('[data-vtt-menu="sound"]')) { api.setTool('sound'); return; }
    var b = e.target.closest('[data-snd-a]'); if (!b || !on()) return;
    var k = b.dataset.sndA, s = sel != null ? byId(sel) : null;
    b.blur();
    if (k === 'listen') hear();
    else if (k === 'file') file.click();
    else if (k === 'del' && s) { pick(null); post({action: 'del', id: s.id}); }
  });
  root.addEventListener('input', function (e) {
    if (!e.target.matches('[data-snd-v]')) return;
    e.target.nextElementSibling.textContent = e.target.value; if (listen) listen.el.volume = vol(+e.target.value, listen.t.gain / 100);
  });
  root.addEventListener('change', function (e) {
    var t = e.target, s = sel != null ? byId(sel) : null, f = {action: 'edit'};
    if (t === file) return own();
    if (t.matches('[data-snd-track]')) { track = +t.value; hush(); if (s && track) f.t = track; else sub(true); }
    else if (t.matches('[data-snd-r]')) f.r = t.value;
    else if (t.matches('[data-snd-v]')) f.v = t.value;
    else if (t.matches('[data-snd-flag]')) f[t.dataset.sndFlag] = t.checked ? '1' : '0';
    else return;
    if (s && Object.keys(f).length > 1) { f.id = s.id; if (!t.matches('input[type=number], input[type=range]')) t.blur(); post(f); }
  });
  function own() {
    var f = file.files[0], b = root.querySelector('[data-snd-a="file"]'); if (!f) return;
    var fd = new FormData(); fd.set('csrf_token', root.dataset.csrf); fd.set('kind', 'ambient'); fd.set('file', f); file.value = '';
    window.vttUpload(U.music_upload, fd, b).then(function (j) {
      if (j && j.errors && j.errors.length) toast('error', j.errors[0]);
      if (!j || !j.added || !j.added.length) return sub(true);
      setLib(j.lib); track = j.added[0]; hush(); sub(true);
      if (sel != null) post({action: 'edit', id: sel, t: track});
    });
  }
  document.addEventListener('keydown', function (e) {
    if (document.querySelector('dialog[open]') || (e.target.closest && e.target.closest('input, textarea, select'))) return;
    if (e.code === 'KeyU' && !e.ctrlKey && !e.metaKey && !e.altKey) { api.setTool('sound'); return; }
    if (!on() || sel == null) return;
    if (e.code === 'Delete' || e.code === 'Backspace') { var id = sel; pick(null); post({action: 'del', id: id}); }
    else if (e.code === 'Escape') pick(null);
    else return;
    e.preventDefault(); e.stopImmediatePropagation();
  }, true);

  var skey = '';
  api.on('state', function () {
    if (sel != null && !byId(sel)) sel = null;
    draw();
    var key = JSON.stringify([list(), sel]);
    if (key !== skey) { skey = key; sub(); }
  });
  api.on('field', function () { draw(true); });
  api.on('tool', function () { hush(); sel = null; draw(true); });
  draw(true);
};
