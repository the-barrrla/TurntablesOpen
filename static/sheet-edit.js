/* Редактор таблицы вики (templates/sheet_edit.html; сервер — turntables/sheets.py, sheet_save).
   Данные — тот же JSON, что хранит сервер (sheets.clean): листы с ячейками, объединениями, ширинами столбцов,
   скрытыми строками и столбцами, и общий список стилей. Сервер всё равно перепроверит то, что придёт. */
(function () {
  'use strict';
  var root = document.querySelector('[data-xse]');
  if (!root) return;
  var cfg = JSON.parse(document.querySelector('[data-xse-cfg]').textContent);
  var data = JSON.parse(document.querySelector('[data-xse-data]').textContent);
  var form = document.querySelector('[data-xse-form]');
  var statusEl = document.querySelector('[data-xse-status]');
  var grid = root.querySelector('[data-xse-grid]');
  var bar = root.querySelector('[data-xse-bar]'), addrEl = root.querySelector('[data-xse-addr]');
  var tabsEl = root.querySelector('[data-xse-tabs]'), nameEl = root.querySelector('[data-xse-sheetname]');
  var BAD_NAME = /[\[\]|#^\\\/:*?\n\r\t]/g;
  var cur = 0;                                  // номер листа
  var sel = {r: 0, c: 0, r2: 0, c2: 0};         // r, c — активная ячейка; r2, c2 — второй угол выделения
  var editing = null;                           // {r, c, box, orig}
  var dirty = false, base = cfg.base, saving = null;
  var undoStack = [], redoStack = [];
  var view = {nr: 0, nc: 0}, cells = {}, css = [];
  var dragging = false;

  function toast(kind, msg) { if (window.Toast && window.Toast[kind]) window.Toast[kind](msg); }
  function sure(msg, yes) { return window.sure ? window.sure(msg, yes) : Promise.resolve(window.confirm(msg)); }
  function say(t) { statusEl.textContent = t; }
  function esc(s) { return String(s).replace(/[&<>"]/g, function (ch) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[ch]; }); }
  function sh() { return data.sheets[cur]; }
  function letter(c) { var s = ''; c += 1; while (c) { var m = (c - 1) % 26; s = String.fromCharCode(65 + m) + s; c = Math.floor((c - 1) / 26); } return s; }
  function key(r, c) { return r + ':' + c; }
  function list(s, k) { return s[k] || (s[k] = []); }

  /* ---------- стили: как sheets.css_of на сервере (ink, fill — цвета под тему) ---------- */
  function lum(c) {
    var v = [1, 3, 5].map(function (i) { var x = parseInt(c.substr(i, 2), 16) / 255; return x <= 0.03928 ? x / 12.92 : Math.pow((x + 0.055) / 1.055, 2.4); });
    return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2];
  }
  function ink(c) {
    var l = lum(c);
    return 'light-dark(color-mix(in srgb,' + c + ' ' + Math.round(82 - 50 * l) + '%,var(--text)),color-mix(in srgb,' + c + ' ' + Math.round(25 + 60 * l) + '%,var(--text)))';
  }
  function fill(c) {
    return 'light-dark(color-mix(in srgb,' + c + ' 45%,var(--panel)),color-mix(in srgb,' + c + ' ' + Math.round(36 - 22 * lum(c)) + '%,var(--panel)))';
  }
  function styleCss(st) {
    var o = [], d = [];
    if (st.b) o.push('font-weight:600');
    if (st.i) o.push('font-style:italic');
    if (st.u) d.push('underline');
    if (st.st) d.push('line-through');
    if (d.length) o.push('text-decoration:' + d.join(' '));
    if (st.c) o.push('color:' + ink(st.c));
    if (st.bg) o.push('background:' + fill(st.bg));
    if (st.al) o.push('text-align:' + {l: 'left', c: 'center', r: 'right'}[st.al]);
    if (st.va) o.push('vertical-align:' + {t: 'top', m: 'middle', b: 'bottom'}[st.va]);
    if (st.fs) o.push('font-size:' + Math.max(0.75, Math.min(2, st.fs / 11)).toFixed(2) + 'em');
    return o.join(';');
  }
  function restyle() { css = data.styles.map(styleCss); }
  function styleKey(st) { return JSON.stringify(Object.keys(st).sort().map(function (k) { return [k, st[k]]; })); }
  function styleWith(idx, change) {            // номер стиля = старый стиль + изменения (или null — без стиля)
    var st = Object.assign({}, idx != null && data.styles[idx] || {});
    Object.keys(change).forEach(function (k) { if (change[k]) st[k] = change[k]; else delete st[k]; });
    if (!Object.keys(st).length) return null;
    var want = styleKey(st);
    for (var i = 0; i < data.styles.length; i++) if (styleKey(data.styles[i]) === want) return i;
    data.styles.push(st); css.push(styleCss(st));
    return data.styles.length - 1;
  }

  /* ---------- ячейки ---------- */
  function cellAt(r, c) { var row = sh().rows[r]; return row && row[c] != null ? row[c] : null; }
  function shown(cell) { return cell == null ? '' : typeof cell === 'string' ? cell : (cell.v || cell.f || ''); }
  function editText(cell) { return cell == null ? '' : typeof cell === 'string' ? cell : (cell.f || cell.v || ''); }
  function isNum(cell) { return cell && typeof cell === 'object' && ('n' in cell || 'd' in cell) && typeof cell.n !== 'boolean'; }
  function put(r, c, cell) {
    var rows = sh().rows;
    while (rows.length <= r) rows.push([]);
    var row = rows[r];
    while (row.length <= c) row.push(null);
    row[c] = cell;
    while (row.length && row[row.length - 1] == null) row.pop();
  }
  // текст из редактора → ячейка: число, проценты, ИСТИНА/ЛОЖЬ, =формула или текст; оформление и ссылка остаются
  function parse(raw, old) {
    var keep = {};
    if (old && typeof old === 'object') { if (old.s != null) keep.s = old.s; if (old.h) keep.h = old.h; }
    raw = String(raw).replace(/\r\n?/g, '\n').slice(0, 10000);
    var t = raw.trim(), out;
    if (!t) return keep.s != null || keep.h ? Object.assign({v: ''}, keep) : null;
    if (t.charAt(0) === '=' && t.length > 1) out = {v: '', f: t};
    else if (/^-?\d{1,15}(?:[.,]\d+)?$/.test(t) || /^-?\d{1,3}(?:[ \u00a0]\d{3})+(?:[.,]\d+)?$/.test(t)) out = {v: t, n: parseFloat(t.replace(/[ \u00a0]/g, '').replace(',', '.'))};
    else if (/^-?\d{1,13}(?:[.,]\d+)?\s?%$/.test(t)) out = {v: t, n: parseFloat(t.replace(',', '.')) / 100};
    else if (/^(ИСТИНА|ЛОЖЬ)$/i.test(t)) out = {v: t.toUpperCase(), n: t.toUpperCase() === 'ИСТИНА'};
    else out = {v: raw};
    Object.assign(out, keep);
    return Object.keys(out).length === 1 && 'v' in out ? out.v : out;
  }

  /* ---------- объединения, скрытое ---------- */
  function mergeMaps() {
    var span = {}, cover = {};
    (sh().merges || []).forEach(function (m) {
      span[key(m[0], m[1])] = m;
      for (var r = m[0]; r <= m[2]; r++) for (var c = m[1]; c <= m[3]; c++) if (r !== m[0] || c !== m[1]) cover[key(r, c)] = m;
    });
    return {span: span, cover: cover};
  }
  function master(r, c) {
    var ms = sh().merges || [];
    for (var i = 0; i < ms.length; i++) { var m = ms[i]; if (r >= m[0] && r <= m[2] && c >= m[1] && c <= m[3]) return [m[0], m[1]]; }
    return [r, c];
  }
  function has(arr, x) { return (arr || []).indexOf(x) >= 0; }

  /* ---------- сетка ---------- */
  function extent() {
    var s = sh(), nr = s.rows.length, nc = 0;
    s.rows.forEach(function (row) { nc = Math.max(nc, row.length); });
    (s.merges || []).forEach(function (m) { nr = Math.max(nr, m[2] + 1); nc = Math.max(nc, m[3] + 1); });
    (s.hr || []).forEach(function (r) { nr = Math.max(nr, r + 1); });
    (s.hc || []).forEach(function (c) { nc = Math.max(nc, c + 1); });
    return {nr: nr, nc: nc};
  }
  function render() {
    var s = sh(), e = extent();
    view.nr = Math.max(30, e.nr + 15, Math.max(sel.r, sel.r2) + 8);
    view.nc = Math.max(10, e.nc + 5, Math.max(sel.c, sel.c2) + 4);
    var mm = mergeMaps(), widths = s.cols || [], dw = s.dw || 96, hr = s.hr || [], hc = s.hc || [];
    var h = ['<table class="xse-table"><colgroup><col class="xse-rhcol">'];
    for (var c = 0; c < view.nc; c++) h.push('<col style="width:' + (widths[c] || dw) + 'px">');
    h.push('</colgroup><thead><tr><th class="xse-corner" data-all title="Выделить всё"></th>');
    for (c = 0; c < view.nc; c++) {
      var hid = has(hc, c);
      h.push('<th class="xse-ch' + (hid ? ' xs-hid' : '') + '" data-c="' + c + '"' + (hid ? ' title="Столбец скрыт от игроков"' : '') + '>' + letter(c) + '</th>');
    }
    h.push('</tr></thead><tbody>');
    for (var r = 0; r < view.nr; r++) {
      var rh = has(hr, r);
      h.push('<tr' + (rh ? ' class="xs-hid"' : '') + '><th class="xse-rn" data-r="' + r + '"' + (rh ? ' title="Строка скрыта от игроков"' : '') + '>' + (r + 1) + '</th>');
      for (c = 0; c < view.nc; c++) {
        var k = key(r, c);
        if (mm.cover[k]) continue;
        var m = mm.span[k], cell = cellAt(r, c);
        var cls = (isNum(cell) ? 'xs-n' : '') + (has(hc, c) ? ' xs-hid' : '') + (cell && typeof cell === 'object' && !cell.v && cell.f ? ' xs-f' : '');
        var st = cell && typeof cell === 'object' && cell.s != null ? css[cell.s] : '';
        h.push('<td data-r="' + r + '" data-c="' + c + '"' + (cls.trim() ? ' class="' + cls.trim() + '"' : '')
          + (m ? (m[2] > m[0] ? ' rowspan="' + (m[2] - m[0] + 1) + '"' : '') + (m[3] > m[1] ? ' colspan="' + (m[3] - m[1] + 1) + '"' : '') : '')
          + (st ? ' style="' + esc(st) + '"' : '') + '>' + esc(shown(cell)) + '</td>');
      }
      h.push('</tr>');
    }
    h.push('</tbody></table>');
    var x = grid.scrollLeft, y = grid.scrollTop;
    grid.innerHTML = h.join('');
    grid.scrollLeft = x; grid.scrollTop = y;
    cells = {};
    grid.querySelectorAll('td[data-r]').forEach(function (td) { cells[key(+td.dataset.r, +td.dataset.c)] = td; });
    heads.c = Array.prototype.slice.call(grid.querySelectorAll('.xse-ch'));
    heads.r = Array.prototype.slice.call(grid.querySelectorAll('.xse-rn'));
    paint();
  }
  function refreshCell(r, c) {                  // одна ячейка поменялась — без перерисовки всей сетки
    var td = cells[key(r, c)];
    if (!td || r >= view.nr - 2 || c >= view.nc - 1) return render();
    var cell = cellAt(r, c);
    td.textContent = shown(cell);
    td.classList.toggle('xs-n', !!isNum(cell));
    td.classList.toggle('xs-f', !!(cell && typeof cell === 'object' && !cell.v && cell.f));
    var st = cell && typeof cell === 'object' && cell.s != null ? css[cell.s] : '';
    if (st) td.setAttribute('style', st); else td.removeAttribute('style');
  }
  function range() {
    return {r0: Math.min(sel.r, sel.r2), r1: Math.max(sel.r, sel.r2), c0: Math.min(sel.c, sel.c2), c1: Math.max(sel.c, sel.c2)};
  }
  var painted = [], heads = {c: [], r: []};
  function paint() {
    painted.forEach(function (td) { td.classList.remove('is-sel', 'is-cur'); });
    painted = [];
    var g = range(), n = 0;
    for (var r = g.r0; r <= g.r1 && n < 20000; r++) for (var c = g.c0; c <= g.c1 && n < 20000; c++, n++) {
      var td = cells[key(r, c)];
      if (td) { td.classList.add('is-sel'); painted.push(td); }
    }
    var m = master(sel.r, sel.c), cur = cells[key(m[0], m[1])];
    if (cur) { cur.classList.add('is-cur'); painted.push(cur); }
    heads.c.forEach(function (th, i) { th.classList.toggle('is-on', i >= g.c0 && i <= g.c1); });
    heads.r.forEach(function (th, i) { th.classList.toggle('is-on', i >= g.r0 && i <= g.r1); });
    addrEl.textContent = letter(g.c0) + (g.r0 + 1) + (g.r1 > g.r0 || g.c1 > g.c0 ? ':' + letter(g.c1) + (g.r1 + 1) : '');
    if (document.activeElement !== bar) bar.value = editText(cellAt(m[0], m[1]));
    tools();
  }
  function reveal() {
    var m = master(sel.r, sel.c), td = cells[key(m[0], m[1])];
    if (td) td.scrollIntoView({block: 'nearest', inline: 'nearest'});
  }
  function go(r, c, extend) {
    r = Math.max(0, r); c = Math.max(0, c);
    if (extend) { sel.r2 = r; sel.c2 = c; } else { sel.r = sel.r2 = r; sel.c = sel.c2 = c; }
    if (r >= view.nr - 3 || c >= view.nc - 2) render(); else paint();
    reveal();
  }
  function move(dr, dc, extend) {
    var r = extend ? sel.r2 : sel.r, c = extend ? sel.c2 : sel.c;
    if (!extend) {                               // из объединённой ячейки — за её край
      var ms = sh().merges || [];
      for (var i = 0; i < ms.length; i++) {
        var m = ms[i];
        if (r >= m[0] && r <= m[2] && c >= m[1] && c <= m[3]) { if (dr > 0) r = m[2]; if (dc > 0) c = m[3]; if (dr < 0) r = m[0]; if (dc < 0) c = m[1]; break; }
      }
    }
    go(r + dr, c + dc, extend);
  }

  /* ---------- история правок ---------- */
  function snap() { return JSON.stringify({sheets: data.sheets, styles: data.styles}); }
  function remember() {
    undoStack.push({s: snap(), cur: cur});
    var size = 0;
    for (var i = undoStack.length - 1; i >= 0; i--) { size += undoStack[i].s.length; if (size > 40e6 || undoStack.length - i > 100) { undoStack.splice(0, i + 1); break; } }
    redoStack = [];
    changed();
  }
  function restore(from, to) {
    if (!from.length) return;
    if (editing) cancelEdit();
    to.push({s: snap(), cur: cur});
    var st = from.pop(), d = JSON.parse(st.s);
    data.sheets = d.sheets; data.styles = d.styles;
    cur = Math.min(st.cur, data.sheets.length - 1);
    restyle(); changed(); drawTabs(); render();
  }
  function changed() { dirty = true; say('Есть несохранённые изменения'); tools(); }

  /* ---------- правка ячейки ---------- */
  function startEdit(text) {
    if (editing) return;
    var m = master(sel.r, sel.c), td = cells[key(m[0], m[1])];
    if (!td) return;
    sel.r = sel.r2 = m[0]; sel.c = sel.c2 = m[1]; paint();
    var box = document.createElement('textarea');
    box.className = 'xse-input'; box.spellcheck = false; box.maxLength = bar.maxLength; box.setAttribute('aria-label', 'Ячейка ' + letter(m[1]) + (m[0] + 1));
    var orig = editText(cellAt(m[0], m[1]));
    box.value = text != null ? text : orig;
    var tr = td.getBoundingClientRect(), gr = grid.getBoundingClientRect();
    box.style.left = tr.left - gr.left - grid.clientLeft + grid.scrollLeft + 'px';
    box.style.top = tr.top - gr.top - grid.clientTop + grid.scrollTop + 'px';
    box.style.minWidth = Math.max(td.offsetWidth, 120) + 'px'; box.style.minHeight = td.offsetHeight + 'px';
    var st = cellAt(m[0], m[1]);
    if (st && typeof st === 'object' && st.s != null && css[st.s]) box.setAttribute('style', box.getAttribute('style') + ';' + css[st.s].replace(/background:[^;]+;?/, ''));
    grid.appendChild(box);
    editing = {r: m[0], c: m[1], box: box, orig: orig};
    grow(); box.focus();
    box.setSelectionRange(box.value.length, box.value.length);
    box.addEventListener('input', function () { grow(); bar.value = box.value; });
    box.addEventListener('keydown', editKey);
    box.addEventListener('blur', function () { setTimeout(function () { if (editing && editing.box === box && document.activeElement !== bar) commitEdit(); }, 0); });
  }
  function grow() {
    var b = editing && editing.box;
    if (!b) return;
    b.style.height = 'auto'; b.style.height = b.scrollHeight + 2 + 'px';
  }
  function setCell(r, c, text) {
    var old = cellAt(r, c);
    if (editText(old) === text) return false;
    if (old && typeof old === 'object' && old.f && text.trim().charAt(0) !== '=') toast('info', 'В ячейке была формула — теперь в ней просто значение.');
    put(r, c, parse(text, old));
    return true;
  }
  function commitEdit() {
    if (!editing) return;
    var e = editing; editing = null;
    var text = e.box.value;
    e.box.remove();
    if (text !== e.orig) { remember(); setCell(e.r, e.c, text); refreshCell(e.r, e.c); }
    paint();
  }
  function cancelEdit() {
    if (!editing) return;
    editing.box.remove(); editing = null; paint();
  }
  function editKey(e) {
    if (e.key === 'Escape') { e.preventDefault(); cancelEdit(); grid.focus(); return; }
    if (e.key === 'Enter' && !e.shiftKey && !e.altKey) { e.preventDefault(); commitEdit(); grid.focus(); move(e.ctrlKey ? 0 : 1, 0); return; }
    if (e.key === 'Enter' && e.altKey) {           // Alt+Enter — перенос строки, как в Excel
      e.preventDefault();
      var b = e.target, p = b.selectionStart;
      b.value = b.value.slice(0, p) + '\n' + b.value.slice(b.selectionEnd); b.setSelectionRange(p + 1, p + 1); grow();
      return;
    }
    if (e.key === 'Tab') { e.preventDefault(); commitEdit(); grid.focus(); move(0, e.shiftKey ? -1 : 1); return; }
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 's') { e.preventDefault(); commitEdit(); save(); }
  }

  /* ---------- строка формул ---------- */
  bar.addEventListener('focus', function () { if (editing) commitEdit(); });
  bar.addEventListener('keydown', function (e) {
    if (e.key === 'Enter' && !e.shiftKey && !e.altKey) { e.preventDefault(); barCommit(); grid.focus(); move(1, 0); }
    else if (e.key === 'Escape') { e.preventDefault(); bar.value = editText(cellAt(sel.r, sel.c)); grid.focus(); }
    else if (e.key === 'Tab' && !e.shiftKey) { e.preventDefault(); barCommit(); grid.focus(); move(0, 1); }
  });
  bar.addEventListener('change', barCommit);
  function barCommit() {
    var m = master(sel.r, sel.c);
    if (editText(cellAt(m[0], m[1])) === bar.value) return;
    remember(); setCell(m[0], m[1], bar.value); refreshCell(m[0], m[1]); paint();
  }

  /* ---------- мышь ---------- */
  function cellFrom(e) {
    var t = document.elementFromPoint(e.clientX, e.clientY);
    return t && t.closest ? t.closest('td[data-r], th[data-r], th[data-c], th[data-all]') : null;
  }
  grid.addEventListener('pointerdown', function (e) {
    if (e.button !== 0 || e.target.closest('.xse-input')) return;
    var t = cellFrom(e);
    if (!t) return;
    if (editing) commitEdit();
    if (e.pointerType !== 'touch') e.preventDefault();
    grid.focus({preventScroll: true});
    if (t.hasAttribute('data-all')) { sel = {r: 0, c: 0, r2: view.nr - 1, c2: view.nc - 1}; paint(); return; }
    if (t.tagName === 'TH' && t.dataset.c != null) {          // буква столбца — весь столбец
      var c = +t.dataset.c;
      if (e.shiftKey) { sel.c2 = c; sel.r = 0; sel.r2 = view.nr - 1; } else sel = {r: 0, c: c, r2: view.nr - 1, c2: c};
      paint(); return;
    }
    if (t.tagName === 'TH' && t.dataset.r != null) {          // номер строки — вся строка
      var r = +t.dataset.r;
      if (e.shiftKey) { sel.r2 = r; sel.c = 0; sel.c2 = view.nc - 1; } else sel = {r: r, c: 0, r2: r, c2: view.nc - 1};
      paint(); return;
    }
    var m = master(+t.dataset.r, +t.dataset.c), again = m[0] === sel.r && m[1] === sel.c && sel.r === sel.r2 && sel.c === sel.c2;
    go(+t.dataset.r, +t.dataset.c, e.shiftKey);
    if (e.pointerType === 'touch') { tapped = again && !e.shiftKey; return; }   // палец: тянуть — листать сетку, второе касание — править
    dragging = true;
  });
  var tapped = false;
  grid.addEventListener('pointerup', function (e) { if (tapped && e.pointerType === 'touch') { tapped = false; startEdit(); } });
  grid.addEventListener('pointercancel', function () { tapped = false; dragging = false; });
  document.addEventListener('pointermove', function (e) {
    if (!dragging) return;
    var t = cellFrom(e);
    if (t && t.tagName === 'TD' && (+t.dataset.r !== sel.r2 || +t.dataset.c !== sel.c2)) { sel.r2 = +t.dataset.r; sel.c2 = +t.dataset.c; paint(); }
  });
  document.addEventListener('pointerup', function () { dragging = false; });
  grid.addEventListener('dblclick', function (e) {
    var t = cellFrom(e);
    if (t && t.tagName === 'TD') { go(+t.dataset.r, +t.dataset.c); startEdit(); }
  });

  /* ---------- клавиатура ---------- */
  grid.addEventListener('keydown', function (e) {
    if (editing || e.target !== grid) return;
    var k = e.key, ctrl = e.ctrlKey || e.metaKey, low = k.toLowerCase();
    if (ctrl && (low === 'z' || low === 'я') && !e.shiftKey) { e.preventDefault(); restore(undoStack, redoStack); return; }
    if (ctrl && (low === 'y' || low === 'н' || ((low === 'z' || low === 'я') && e.shiftKey))) { e.preventDefault(); restore(redoStack, undoStack); return; }
    if (ctrl && (low === 's' || low === 'ы')) { e.preventDefault(); save(); return; }
    if (ctrl && (low === 'b' || low === 'и')) { e.preventDefault(); bold(); return; }
    if (ctrl && (low === 'a' || low === 'ф')) { e.preventDefault(); sel = {r: 0, c: 0, r2: view.nr - 1, c2: view.nc - 1}; paint(); return; }
    var moves = {ArrowDown: [1, 0], ArrowUp: [-1, 0], ArrowRight: [0, 1], ArrowLeft: [0, -1], PageDown: [20, 0], PageUp: [-20, 0]};
    if (moves[k]) {
      e.preventDefault();
      var d = moves[k];
      if (ctrl) {                                // Ctrl+стрелка — к краю данных
        var ex = extent();
        if (d[0] > 0) go(Math.max(ex.nr - 1, 0), sel.c, e.shiftKey); else if (d[0] < 0) go(0, sel.c, e.shiftKey);
        else if (d[1] > 0) go(sel.r, Math.max(ex.nc - 1, 0), e.shiftKey); else go(sel.r, 0, e.shiftKey);
        return;
      }
      move(d[0], d[1], e.shiftKey); return;
    }
    if (k === 'Home') { e.preventDefault(); go(ctrl ? 0 : sel.r, 0, e.shiftKey); return; }
    if (k === 'Tab') { e.preventDefault(); move(0, e.shiftKey ? -1 : 1); return; }
    if (k === 'Enter' || k === 'F2') { e.preventDefault(); startEdit(); return; }
    if (k === 'Delete' || k === 'Backspace') { e.preventDefault(); clearRange(); return; }
    if (k.length === 1 && !ctrl && !e.altKey) { e.preventDefault(); startEdit(k); }
  });

  function clearRange() {
    var g = range(), any = false;
    for (var r = g.r0; r <= g.r1; r++) for (var c = g.c0; c <= g.c1; c++) if (shown(cellAt(r, c)) || editText(cellAt(r, c))) { any = true; break; }
    if (!any) return;
    remember();
    var ex = extent();
    for (r = g.r0; r <= Math.min(g.r1, ex.nr - 1); r++) for (c = g.c0; c <= Math.min(g.c1, ex.nc - 1); c++) {
      var old = cellAt(r, c);
      if (old != null) put(r, c, parse('', old));
    }
    render();
  }

  /* ---------- копировать и вставить (как в Excel: столбцы через Tab, строки — с новой строки) ---------- */
  function tsvField(s) { return /[\t\n"]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s; }
  function selectionTsv() {
    var g = range(), ex = extent(), out = [];
    for (var r = g.r0; r <= Math.min(g.r1, Math.max(ex.nr - 1, g.r0)); r++) {
      var row = [];
      for (var c = g.c0; c <= Math.min(g.c1, Math.max(ex.nc - 1, g.c0)); c++) row.push(tsvField(shown(cellAt(r, c))));
      out.push(row.join('\t'));
    }
    return out.join('\n');
  }
  function parseTsv(t) {
    t = t.replace(/\r\n?/g, '\n');
    if (t.slice(-1) === '\n') t = t.slice(0, -1);
    var rows = [[]], f = '', q = false;
    for (var i = 0; i < t.length; i++) {
      var ch = t[i];
      if (q) {
        if (ch === '"' && t[i + 1] === '"') { f += '"'; i++; }
        else if (ch === '"') q = false;
        else f += ch;
      } else if (ch === '"' && f === '') q = true;
      else if (ch === '\t') { rows[rows.length - 1].push(f); f = ''; }
      else if (ch === '\n') { rows[rows.length - 1].push(f); rows.push([]); f = ''; }
      else f += ch;
    }
    rows[rows.length - 1].push(f);
    return rows;
  }
  function ours(e) { return !editing && document.activeElement === grid; }
  document.addEventListener('copy', function (e) { if (!ours(e)) return; e.preventDefault(); e.clipboardData.setData('text/plain', selectionTsv()); });
  document.addEventListener('cut', function (e) { if (!ours(e)) return; e.preventDefault(); e.clipboardData.setData('text/plain', selectionTsv()); clearRange(); });
  document.addEventListener('paste', function (e) {
    if (!ours(e)) return;
    var text = e.clipboardData.getData('text/plain');
    if (!text) return;
    e.preventDefault();
    var rows = parseTsv(text), g = range();
    if (rows.length * rows[0].length > 50000) { toast('warn', 'Слишком много ячеек за раз: вставьте по частям или загрузите файл Excel.'); return; }
    remember();
    if (rows.length === 1 && rows[0].length === 1 && (g.r1 - g.r0 + 1) * (g.c1 - g.c0 + 1) <= 50000) {   // одно значение во всё выделение
      for (var r = g.r0; r <= g.r1 && r < view.nr; r++) for (var c = g.c0; c <= g.c1 && c < view.nc; c++) setCell(r, c, rows[0][0]);
    } else {
      rows.forEach(function (row, i) { row.forEach(function (v, j) { setCell(g.r0 + i, g.c0 + j, v); }); });
      sel.r2 = g.r0 + rows.length - 1; sel.c2 = g.c0 + Math.max.apply(null, rows.map(function (x) { return x.length; })) - 1;
      sel.r = g.r0; sel.c = g.c0;
    }
    render();
  });

  /* ---------- строки и столбцы ---------- */
  // ось 0 — строки, 1 — столбцы; at — с какого места, n > 0 — вставить, n < 0 — удалить -n штук
  function shiftAxis(axis, at, n) {
    var s = sh(), cnt = -n;
    if (axis === 0) {
      if (n > 0) { while (s.rows.length < at) s.rows.push([]); for (var i = 0; i < n; i++) s.rows.splice(at, 0, []); }
      else s.rows.splice(at, cnt);
    } else {
      s.rows.forEach(function (row) {
        if (n > 0) { if (row.length > at) row.splice.apply(row, [at, 0].concat(new Array(n).fill(null))); }
        else row.splice(at, cnt);
        while (row.length && row[row.length - 1] == null) row.pop();
      });
      if (s.cols) {
        if (n > 0) { if (s.cols.length > at) s.cols.splice.apply(s.cols, [at, 0].concat(new Array(n).fill(null))); }
        else s.cols.splice(at, cnt);
      }
    }
    var lo = axis === 0 ? 0 : 1, hi = axis === 0 ? 2 : 3, hk = axis === 0 ? 'hr' : 'hc';
    s.merges = (s.merges || []).map(function (m) {
      m = m.slice();
      if (n > 0) {
        if (m[lo] >= at) { m[lo] += n; m[hi] += n; } else if (m[hi] >= at) m[hi] += n;
        return m;
      }
      var end = at + cnt - 1;
      if (m[hi] < at) return m;
      if (m[lo] > end) { m[lo] -= cnt; m[hi] -= cnt; return m; }
      if (m[lo] >= at) return null;                 // удалена строка (столбец) с текстом объединения
      m[hi] = m[hi] > end ? m[hi] - cnt : at - 1;
      return m;
    }).filter(function (m) { return m && (m[2] > m[0] || m[3] > m[1]); });
    if (!s.merges.length) delete s.merges;
    if (s[hk]) {
      s[hk] = s[hk].filter(function (x) { return n > 0 || x < at || x >= at + cnt; })
        .map(function (x) { return x >= at ? x + (n > 0 ? n : -cnt) : x; });
      if (!s[hk].length) delete s[hk];
    }
    if (s.freeze && s.freeze[axis] > at) {
      s.freeze[axis] = n > 0 ? s.freeze[axis] + n : Math.max(at, s.freeze[axis] - cnt);
      if (!s.freeze[0] && !s.freeze[1]) delete s.freeze;
    }
  }
  function rowsCols(act) {
    var g = range();
    if (act === 'row-add') { remember(); shiftAxis(0, g.r1 + 1, 1); go(g.r1 + 1, sel.c); render(); }
    else if (act === 'col-add') { remember(); shiftAxis(1, g.c1 + 1, 1); go(sel.r, g.c1 + 1); render(); }
    else if (act === 'row-del' || act === 'col-del') {
      var axis = act === 'row-del' ? 0 : 1, a = axis ? g.c0 : g.r0, b = axis ? g.c1 : g.r1, ex = extent();
      var lim = axis ? ex.nc : ex.nr;
      if (a >= lim) return;
      b = Math.min(b, lim - 1);
      remember(); shiftAxis(axis, a, -(b - a + 1));
      sel = {r: axis ? sel.r : a, c: axis ? a : sel.c, r2: axis ? sel.r : a, c2: axis ? a : sel.c};
      render();
    } else if (act === 'row-hide' || act === 'col-hide') {
      var s = sh(), hk = act === 'row-hide' ? 'hr' : 'hc', from = hk === 'hr' ? g.r0 : g.c0, to = hk === 'hr' ? g.r1 : g.c1;
      var limit = hk === 'hr' ? Math.max(extent().nr, from + 1) : Math.max(extent().nc, from + 1);
      to = Math.min(to, limit - 1);
      var on = !has(s[hk], hk === 'hr' ? sel.r : sel.c);
      remember();
      var set = (s[hk] || []).filter(function (x) { return x < from || x > to; });
      if (on) for (var x = from; x <= to; x++) set.push(x);
      set.sort(function (p, q) { return p - q; });
      if (set.length) s[hk] = set; else delete s[hk];
      if (on) toast('info', (hk === 'hr' ? 'Строка скрыта' : 'Столбец скрыт') + ' от игроков: видите только вы.');
      render();
    }
  }
  function bold() {
    var g = range(), m = master(sel.r, sel.c), first = cellAt(m[0], m[1]);
    var on = !(first && typeof first === 'object' && first.s != null && data.styles[first.s] && data.styles[first.s].b);
    var ex = extent(), small = (g.r1 - g.r0 + 1) * (g.c1 - g.c0 + 1) <= 400;   // пустые ячейки — только в небольшом выделении
    remember();
    for (var r = g.r0; r <= g.r1; r++) for (var c = g.c0; c <= g.c1; c++) {
      var old = cellAt(r, c);
      if (old == null && (!on || !small)) continue;
      var cell = old == null ? {v: ''} : typeof old === 'string' ? {v: old} : Object.assign({}, old);
      var s = styleWith(cell.s, {b: on ? 1 : 0});
      if (s == null) delete cell.s; else cell.s = s;
      put(r, c, Object.keys(cell).length === 1 ? (cell.v || null) : cell);
    }
    render();
  }

  /* ---------- листы ---------- */
  function drawTabs() {
    tabsEl.innerHTML = '';
    data.sheets.forEach(function (s, i) {
      var b = document.createElement('button');
      b.type = 'button'; b.className = 'xs-tab' + (s.hidden ? ' is-secret' : '');
      b.setAttribute('role', 'tab'); b.setAttribute('aria-selected', i === cur ? 'true' : 'false');
      if (s.hidden) b.innerHTML = '<svg class="ic" aria-hidden="true" focusable="false"><use href="' + esc(cfg.icons) + '#u-lock"></use></svg> ';
      b.appendChild(document.createTextNode(s.name));
      if (s.hidden) b.title = 'Лист скрыт от игроков';
      b.addEventListener('click', function () { if (editing) commitEdit(); cur = i; sel = {r: 0, c: 0, r2: 0, c2: 0}; drawTabs(); render(); grid.scrollTop = grid.scrollLeft = 0; });
      tabsEl.appendChild(b);
    });
    nameEl.value = sh().name;
  }
  function uniqueName(base, skip) {
    var taken = {};
    data.sheets.forEach(function (s, i) { if (i !== skip) taken[s.name.toLocaleLowerCase()] = 1; });
    var name = base, n = 2;
    while (taken[name.toLocaleLowerCase()]) name = base + ' (' + (n++) + ')';
    return name;
  }
  nameEl.addEventListener('change', function () {
    var v = nameEl.value.replace(BAD_NAME, ' ').replace(/\s+/g, ' ').trim().slice(0, 100);
    if (!v) { nameEl.value = sh().name; return; }
    v = uniqueName(v, cur);
    if (v === sh().name) { nameEl.value = v; return; }
    remember(); sh().name = v; drawTabs();
  });
  nameEl.addEventListener('keydown', function (e) { if (e.key === 'Enter') { e.preventDefault(); nameEl.blur(); } });
  function sheets(act) {
    if (act === 'sheet-add') {
      remember();
      data.sheets.push({name: uniqueName('Лист' + (data.sheets.length + 1)), rows: []});
      cur = data.sheets.length - 1; sel = {r: 0, c: 0, r2: 0, c2: 0};
      drawTabs(); render(); grid.focus();
    } else if (act === 'sheet-hide') {
      remember();
      if (sh().hidden) delete sh().hidden; else sh().hidden = 1;
      if (data.sheets.every(function (s) { return s.hidden; })) toast('info', 'Все листы скрыты: игроки увидят пустую таблицу.');
      drawTabs(); tools();
    } else if (act === 'sheet-del') {
      if (data.sheets.length < 2) return;
      sure('Удалить лист «' + sh().name + '»? Вернуть его можно отменой или из истории изменений.', 'Удалить лист').then(function (ok) {
        if (!ok) return;
        remember(); data.sheets.splice(cur, 1); cur = Math.max(0, cur - 1); sel = {r: 0, c: 0, r2: 0, c2: 0};
        drawTabs(); render();
      });
    }
  }

  /* ---------- панель ---------- */
  function tools() {
    var q = function (a) { return root.querySelector('[data-act="' + a + '"]'); };
    var s = sh(), m = master(sel.r, sel.c), cell = cellAt(m[0], m[1]);
    q('sheet-hide').setAttribute('aria-pressed', s.hidden ? 'true' : 'false');
    q('sheet-hide').lastChild.textContent = s.hidden ? ' Лист скрыт' : ' Скрыть лист';
    q('sheet-del').disabled = data.sheets.length < 2;
    var rh = has(s.hr, sel.r), ch = has(s.hc, sel.c);
    q('row-hide').setAttribute('aria-pressed', rh ? 'true' : 'false');
    q('row-hide').lastChild.textContent = rh ? ' Показать строку' : ' Скрыть строку';
    q('col-hide').setAttribute('aria-pressed', ch ? 'true' : 'false');
    q('col-hide').lastChild.textContent = ch ? ' Показать столбец' : ' Скрыть столбец';
    q('bold').setAttribute('aria-pressed', cell && typeof cell === 'object' && cell.s != null && data.styles[cell.s] && data.styles[cell.s].b ? 'true' : 'false');
    q('undo').disabled = !undoStack.length; q('redo').disabled = !redoStack.length;
  }
  root.addEventListener('click', function (e) {
    var b = e.target.closest('[data-act]');
    if (!b || b.disabled) return;
    if (editing) commitEdit();
    var act = b.dataset.act;
    if (act.indexOf('sheet-') === 0) sheets(act);
    else if (act === 'undo') restore(undoStack, redoStack);
    else if (act === 'redo') restore(redoStack, undoStack);
    else if (act === 'bold') bold();
    else rowsCols(act);
    if (act !== 'sheet-del' && act !== 'sheet-add') grid.focus({preventScroll: true});
  });

  /* ---------- сохранение ---------- */
  function save(force) {
    if (editing) commitEdit();
    if (document.activeElement === bar) barCommit();
    if (saving) return saving;
    if (!form.title.value.trim()) { toast('error', 'Укажите название таблицы.'); form.title.focus(); return Promise.resolve(false); }
    say('Сохраняю…');
    var fd = new FormData();
    fd.append('csrf_token', cfg.csrf); fd.append('title', form.title.value); fd.append('category', form.category.value);
    if (form.is_secret.checked) fd.append('is_secret', '1');
    fd.append('base', base); if (force) fd.append('force', '1');
    var sent = snap() + '|' + form.title.value + '|' + form.category.value + '|' + form.is_secret.checked;
    fd.append('sheet', new Blob([JSON.stringify(data)], {type: 'application/json'}), 'sheet.json');
    saving = fetch(cfg.urls.save, {method: 'POST', body: fd, credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}})
      .then(function (r) { return r.json(); })
      .then(function (j) {
        saving = null;
        if (j.ok) {
          base = j.updated_at;
          dirty = snap() + '|' + form.title.value + '|' + form.category.value + '|' + form.is_secret.checked !== sent;
          var d = new Date();
          say(dirty ? 'Есть несохранённые изменения' : 'Сохранено в ' + ('0' + d.getHours()).slice(-2) + ':' + ('0' + d.getMinutes()).slice(-2));
          if (j.edit && location.pathname !== decodeURI(j.edit)) history.replaceState(null, '', j.edit);
          document.querySelectorAll('[data-xse-view]').forEach(function (a) { a.href = j.view; });
          var crumb = document.querySelector('.crumbs [data-xse-view]'); if (crumb) crumb.textContent = j.title;
          cfg.urls.view = j.view;
          return true;
        }
        say('Не сохранено');
        if (j.conflict) return sure(j.error + ' Сохранить вашу версию поверх? Чужие правки останутся в истории изменений.', 'Сохранить поверх')
          .then(function (ok) { return ok ? save(true) : false; });
        toast('error', j.error || 'Не получилось сохранить таблицу.');
        return false;
      })
      .catch(function () {
        saving = null; say('Не сохранено');
        toast('error', 'Не получилось сохранить таблицу: нет связи с сайтом. Изменения остались на странице — попробуйте ещё раз.');
        return false;
      });
    return saving;
  }
  form.addEventListener('submit', function (e) { e.preventDefault(); save(); });
  form.addEventListener('input', changed);
  document.querySelectorAll('[data-xse-view]').forEach(function (a) {
    a.addEventListener('click', function (e) {
      if (editing) commitEdit();
      if (!dirty) return;
      e.preventDefault();
      Promise.resolve(save()).then(function (ok) { if (ok) location.href = cfg.urls.view; });
    });
  });
  document.addEventListener('keydown', function (e) {
    if ((e.ctrlKey || e.metaKey) && (e.key.toLowerCase() === 's' || e.key.toLowerCase() === 'ы') && !e.defaultPrevented) { e.preventDefault(); save(); }
  });
  window.addEventListener('beforeunload', function (e) { if (dirty || editing) { e.preventDefault(); e.returnValue = ''; } });

  restyle(); drawTabs(); render();
  var big = extent();
  if (big.nr * big.nc > 60000) toast('info', 'Большая таблица: на сайте её удобно поправить по мелочи, а крупные правки проще сделать в Excel и загрузить новой версией.');
})();
