/* Страница «Умения для LSS и печати» (templates/character_skills.html, turntables/lss_skills.py): галочки → живой вид
   раздела справа, выбор сохраняется сам. Вид раздела повторяет lss_skills.final() и lss_text(). */
(function () {
  var root = document.getElementById('hsk'); if (!root) return;
  var data = JSON.parse(document.getElementById('hsk-data').textContent), picks = data.picks, rows = {};
  var prev = document.getElementById('hsk-prev'), own = document.getElementById('hsk-own'), state = document.querySelector('[data-hsk-state]');
  data.groups.forEach(function (g) { g.rows.forEach(function (r) { rows[r.id] = r; }); });

  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]; }); }
  function flip(list, id, has) { var i = list.indexOf(id); if (has && i < 0) list.push(id); if (!has && i >= 0) list.splice(i, 1); }
  function lower(s) { return /^([А-ЯЁA-Z]{2}|Сл(?![а-яё]))/.test(s) ? s : s.charAt(0).toLowerCase() + s.slice(1); }
  function body(s) { s = (s || '').trim(); return /(\.\.|(^|[^а-яё])(фт|ур|зм|ч|мин)\.)$/i.test(s) ? s : s.replace(/\.$/, ''); }
  function counters(r) { return r.cnt ? r.counters.filter(function (c) { return c.max < data.max; }) : []; }
  function ownLine(x) { var m = x.match(/^([^a-zа-яё]{2,}?) - /); return m && /[А-ЯЁA-Z]{2}/.test(m[1]) ? '<b>' + esc(m[1]) + '</b>' + esc(x.slice(m[1].length)) : esc(x); }

  function section(withCounters) {
    var html = '';
    data.groups.forEach(function (g) {
      var on = g.rows.filter(function (r) { return r.on; });
      if (!on.length) return;
      html += '<p class="hsk-pg"><b><u>' + esc(g.title) + ':</u></b></p>';
      on.forEach(function (r) {
        var cnt = withCounters ? counters(r) : [], t = body(cnt.length && cnt.length === r.counters.length ? r.short : r.text);
        html += '<p data-r="' + esc(r.id) + '"><b>' + esc(r.name.toUpperCase()) + '</b>' + (t ? ' - ' + esc(lower(t)) : '') + '</p>';
        cnt.forEach(function (c) {
          html += '<div class="hsk-res"><span>' + esc(c.name) + '</span><span><i>/</i>' + c.max + '</span><span>'
            + (c.reset ? '<svg class="ic" role="img" aria-label="' + esc(c.rest) + '"><use href="' + esc(data.icons) + '#u-' + (c.reset === 'short' ? 'flame' : 'sun') + '"></use></svg>' : '') + '</span></div>';
        });
      });
    });
    var mine = own.value.split('\n').map(function (x) { return x.trim(); }).filter(Boolean);
    return html + mine.map(function (x, i) { return '<p' + (i ? '' : ' class="hsk-pg"') + '>' + ownLine(x) + '</p>'; }).join('');
  }
  function paint(flash) {
    var top = prev.scrollTop, n = 0, all = 0, c = 0;
    prev.innerHTML = section(true) || '<p>Ничего не выбрано</p>';
    prev.scrollTop = top;
    data.groups.forEach(function (g) { g.rows.forEach(function (r) { all++; if (r.on) { n++; c += counters(r).length; } }); });
    document.querySelector('[data-hsk-sum]').textContent = 'Умений ' + n + ' из ' + all + ', счётчиков ' + c;
    var el = flash && [].filter.call(prev.querySelectorAll('[data-r]'), function (p) { return p.dataset.r === flash; })[0];
    if (el) {
      el.classList.add('hsk-new');
      if (prev.scrollHeight > prev.clientHeight) prev.scrollTop = Math.max(0, el.offsetTop - prev.offsetTop - prev.clientHeight / 3);
    }
  }

  /* ---------- сохранение: само, через полсекунды после последней правки ---------- */
  var timer, busy = Promise.resolve(true), dirty = false;
  function save() {
    clearTimeout(timer);
    if (!dirty) return busy;
    dirty = false; state.textContent = 'Сохраняю…'; state.classList.remove('is-bad');
    var fd = new FormData(); fd.set('csrf_token', window.LIVE.csrf); fd.set('picks', JSON.stringify(picks));
    busy = fetch(root.dataset.url, {method: 'POST', body: fd, credentials: 'same-origin'}).then(function (r) {
      if (!r.ok || r.redirected) throw r.status;
      state.textContent = 'Запомнено у героя.'; return true;
    }).catch(function () { dirty = true; state.classList.add('is-bad'); state.textContent = 'Не сохранилось. Проверьте связь и щёлкните галочку ещё раз.'; return false; });
    return busy;
  }
  function touched() { dirty = true; clearTimeout(timer); timer = setTimeout(save, 500); }
  addEventListener('pagehide', function () {
    if (!dirty) return;
    var fd = new FormData(); fd.set('csrf_token', window.LIVE.csrf); fd.set('picks', JSON.stringify(picks));
    navigator.sendBeacon(root.dataset.url, fd);
  });

  root.addEventListener('change', function (e) {
    var li = e.target.closest('[data-hsk-row]'); if (!li) return;
    var id = li.dataset.hskRow, r = rows[id], cnt = li.querySelector('[data-hsk-cnt]');
    if (e.target.matches('[data-hsk-on]')) {
      r.on = e.target.checked;
      flip(r.service ? picks.on : picks.off, id, r.service ? r.on : !r.on);
      li.classList.toggle('is-off', !r.on); if (cnt) cnt.disabled = !r.on;
    } else { r.cnt = e.target.checked; flip(picks.noc, id, !r.cnt); }
    paint(id); touched();
  });
  own.addEventListener('input', function () { picks.own = own.value; paint(); prev.scrollTop = prev.scrollHeight; touched(); });
  document.addEventListener('brief:saved', function (e) {
    var j = e.detail;
    Object.keys(rows).forEach(function (id) {
      var r = rows[id]; if (r.key !== j.key) return;
      ['text', 'short'].forEach(function (k) { r[k] = (j[k] + (r.tail ? (j[k] ? (/[.!?]$/.test(j[k]) ? ' ' : '. ') : '') + r.tail : '')).trim(); });
      root.querySelectorAll('[data-hsk-row]').forEach(function (li) { if (li.dataset.hskRow === id) li.querySelector('.hsk-t').textContent = r.text; });
      paint(id);
    });
  });

  /* скачать и открыть печать — после того, как последняя галочка сохранилась */
  root.querySelectorAll('[data-hsk-go]').forEach(function (a) {
    a.addEventListener('click', function (e) {
      if (!dirty) return;
      e.preventDefault();
      var tab = a.target === '_blank' ? window.open('', '_blank') : null;
      save().then(function (ok) { if (!ok) { if (tab) tab.close(); return; } if (tab) tab.location = a.href; else location.href = a.href; });
    });
  });
  root.querySelector('[data-hsk-copy]').addEventListener('click', function () {
    var box = document.createElement('div'), sel = getSelection(), done = false;
    box.className = 'hsk-copy'; box.innerHTML = section(false); document.body.appendChild(box);
    var range = document.createRange(); range.selectNodeContents(box); sel.removeAllRanges(); sel.addRange(range);
    try { done = document.execCommand('copy'); } catch (x) { /* ниже — запасной путь */ }      // так переносится и жирное, и по сети без https
    var text = [].map.call(box.children, function (p) { return p.textContent; }).join('\n');
    sel.removeAllRanges(); box.remove();
    function ok() { if (window.Toast) Toast.ok('Текст скопирован. Счётчики переносит только файл.'); }
    function no() { if (window.Toast) Toast.error('Браузер не дал скопировать. Скачайте файл.'); }
    if (done) ok(); else if (navigator.clipboard) navigator.clipboard.writeText(text).then(ok, no); else no();
  });
  paint();
})();
