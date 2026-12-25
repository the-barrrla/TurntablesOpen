/* Печать договора: один лист на страницу, буквы такого размера, чтобы условия заняли её целиком и ничего не обрезалось.
   Росчерк на бумаге — вектор (CtrPaper.vec): холст вышел бы мыльным. Данные — sheet() из turntables/contracts.py. */
(function () {
  'use strict';
  const P = window.CtrPaper, $ = s => document.querySelector(s), DATA = JSON.parse($('#cpr-data').textContent), box = $('[data-sheet]');
  const SIZE = {A4: [210, 297], A5: [148, 210]}, val = k => { const e = $('[data-' + k + ']'); return e ? e.value : ''; };
  P.hush = true;
  function zoom() { const w = SIZE[val('size')][0] * 96 / 25.4, room = document.documentElement.clientWidth - 24; box.style.setProperty('--z', Math.min(1, room / (w + 24)).toFixed(3)); }
  function draw() {
    const [w, h] = SIZE[val('size')], plain = val('ink') === 'plain', blank = val('signs') === 'blank', src = DATA[val('who')] || DATA.player || DATA.own;
    const s = Object.assign({}, src, {chg: [], cut: [], dimchg: false}); ['gives', 'takes', 'fine'].forEach(k => { s[k] = s[k].map(x => Object.assign({}, x, {chg: false})); });
    if (blank) { s.signers = s.signers.map(x => Object.assign({}, x, {ink: [], state: 'wait'})); }
    $('#pagesize').textContent = `@page { size: ${val('size')} portrait; margin: 0; }`;
    box.className = 'cpr-sheet' + (plain ? ' plain' : '') + (val('size') === 'A5' ? ' a5' : ''); box.style.setProperty('--pw', w + 'mm'); box.style.setProperty('--ph', h + 'mm'); box.style.setProperty('--z', 1); box.textContent = '';
    const p = P.make(s, {}), el = p.el; box.appendChild(el);
    s.signers.forEach(x => { const c = el.querySelector(`[data-sign="${x.id}"] canvas`); if (c) c.outerHTML = x.ink.length ? P.vec(x.ink, s.look, plain ? '#1b1815' : '') : ''; });
    const cs = getComputedStyle(box), W = box.clientWidth - 2 * parseFloat(cs.paddingLeft), H = box.clientHeight - 2 * parseFloat(cs.paddingTop);
    el.style.height = ''; p.fit(W, H, w * .14); el.style.height = H + 'px'; zoom();
  }
  document.querySelectorAll('select').forEach(x => x.addEventListener('change', draw));
  addEventListener('resize', zoom); $('[data-go]').addEventListener('click', () => print());
  draw(); if (document.fonts && document.fonts.ready) document.fonts.ready.then(draw);
})();
