/* «Карта по кускам» на телевизоре: тот же стол, пока его трогают, и сцена сборки. Из /tv/state приходит только {key, kind, url};
   сам стол телевизор спрашивает чаще, по url (turntables/torn_map.py → torn_tv): движения видны почти сразу. */
(function () {
  'use strict';
  const doc = document; if (!window.TornTable) return;
  let cur = null;
  const count = s => s.status === 'done' ? 'Карта собрана' : 'Найдено: ' + s.found + (s.total ? ' из ' + s.total : '');
  function drop() { if (!cur) return false; const c = cur; cur = null; c.dead = true; doc.body.classList.remove('torn-on'); c.el.classList.remove('in'); setTimeout(() => { if (c.T) c.T.stop(); c.el.remove(); }, TornTable.still() ? 0 : 700); return true; }
  function text(c, s) { c.el.querySelector('h1').textContent = s.title; c.el.querySelector('p').textContent = count(s); }
  function loop(c) {
    if (c.dead) return;
    const v = c.T ? c.T.state().v : '';
    fetch(c.url + '?v=' + encodeURIComponent(v), {credentials: 'same-origin', cache: 'no-store'}).then(r => { if (!r.ok || r.redirected) throw r.status; return r.json(); }).then(s => {
      if (c.dead || s.same) return;
      if (!c.T) { c.T = TornTable.make(c.el.querySelector('.trm-tv-hold'), s, {}); c.id = s.id; requestAnimationFrame(() => c.el.classList.add('in')); }
      else if (c.id !== s.id) { c.T.stop(); c.T = TornTable.make(c.el.querySelector('.trm-tv-hold'), s, {}); c.id = s.id; }
      else c.T.set(s);
      text(c, s);
    }).catch(() => {}).finally(() => { if (!c.dead) c.t = setTimeout(() => loop(c), 650); });
  }
  function update(d) {
    if (!d) return drop();
    if (cur) return false;
    const el = doc.createElement('div'); el.className = 'trm-tv'; el.innerHTML = '<div class="trm-tv-say"><h1></h1><p></p></div><div class="trm-tv-hold"></div>'; doc.body.append(el); doc.body.classList.add('torn-on');
    cur = {el, url: d.url}; loop(cur); return true;
  }
  window.TornTV = {update, busy: () => !!cur};
})();
