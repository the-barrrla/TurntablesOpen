/* Договор на телевизоре: пока лист на столе — сам лист и чьи подписи уже стоят; скрепили — падает печать, нарушили — горит.
   Из /tv/state приходит только {key, kind, age, v, url}; лист телевизор берёт сам по url (turntables/contracts.py → contract_tv) —
   ровно то, что видит отряд. Тайный договор сюда не попадает. Рисунок — static/contract-paper.js. */
(function () {
  'use strict';
  const P = window.CtrPaper, doc = document; if (!P) return;
  let cur = null, wait = '', miss = 0;
  const calm = () => !!(window.Calm && Calm.on());
  function drop(fade) { if (!cur) return false; const c = cur; cur = null; doc.body.classList.remove('contract-on'); if (c.scene) c.scene.stop(fade ? 1200 : 700); else { c.el.classList.add('out'); setTimeout(() => c.el.remove(), P.reduced() ? 0 : 900); } return true; }
  const STATE = {wait: 'читает', ask: 'обсуждает условия', signed: 'подпись стоит', refused: 'отказ'};
  function table(d, s) {
    const say = '<b>Договор на столе</b><ul>' + s.signers.map(x => `<li class="s-${x.state}">${P.esc(x.name)}<span>${STATE[x.state]}</span></li>`).join('') + '</ul>';
    if (cur && cur.kind === 'table') { cur.paper.set(s, {play: !calm()}); $s(cur.el).innerHTML = say; fit(); return; }
    drop();
    const el = doc.createElement('div'), paper = P.make(s, {}); el.className = 'ctv lk-' + s.look; el.innerHTML = `<div class="ctv-in"><div class="ctv-hold"></div><div class="ctv-say">${say}</div></div>`;
    el.querySelector('.ctv-hold').appendChild(paper.el); doc.body.appendChild(el); cur = {kind: 'table', el, paper}; fit(); requestAnimationFrame(() => el.classList.add('in'));
    if (doc.fonts && doc.fonts.ready) doc.fonts.ready.then(fit);
  }
  const $s = el => el.querySelector('.ctv-say');
  function fit() { if (!cur || cur.kind !== 'table') return; const h = cur.el.querySelector('.ctv-hold'); cur.el.className = cur.el.className.replace(/lk-\w+/, (cur.paper.el.className.match(/lk-\w+/) || ['lk-guild'])[0]); cur.paper.fit(Math.min(h.clientWidth, innerWidth * .6), h.clientHeight, innerWidth / 48); cur.paper.redraw(); }
  addEventListener('resize', fit);
  function update(d) {
    if (!d) { wait = ''; return drop(true); }
    const id = d.key + ':' + d.v; if (id === wait || cur && cur.id === id) return false;
    if (cur && cur.key === d.key && d.kind !== 'table') return false;          // сцена идёт: правка листа её не прерывает
    wait = id;
    fetch(d.url, {credentials: 'same-origin', cache: 'no-store'}).then(r => { if (!r.ok || r.redirected) throw r.status; return r.json(); }).then(s => {
      if (wait !== id) return; miss = 0;
      if (d.kind === 'table') table(d, s);
      else {
        const old = cur, quiet = calm(); P.hush = quiet; cur = null; if (old) { if (old.scene) old.scene.stop(700); else { old.el.classList.add('out'); setTimeout(() => old.el.remove(), 900); } }
        // телевизор узнаёт о сцене опросом, через секунду-три: только что начатая идёт с самого начала
        cur = {kind: d.kind, scene: P.scene(doc.body, s, d.kind, {tv: true, still: quiet, age: d.age < 6 ? 0 : d.age})};
      }
      cur.key = d.key; cur.id = id; doc.body.classList.add('contract-on');
    }).catch(() => { if (wait === id && miss++ < 5) wait = ''; });
    return true;
  }
  window.ContractTV = {update, busy: () => !!cur};
})();
