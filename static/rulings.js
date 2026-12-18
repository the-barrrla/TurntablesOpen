/* «Не по правилам» — решает Мастер: живое число вопросов (мерцает на кружке с именем Мастера, стоит у «Админки»
   в меню и у раздела «Игра» в админке — все [data-rulings-badge]) и один тост на пачку вопросов.

   Данные приходят с опросом /live (событие live-data из static/live.js): rulings = {n, ids, combat, url}.
   - Счётчик в шапке обновляется сразу, без перезагрузки.
   - Новые вопросы, пришедшие почти одновременно, — один тост «3 новых вопроса от игроков»; ещё пришедшие за
     ближайшие полминуты прибавляются в тот же тост. Какие вопросы уже «объявлены» — помнит этот браузер (localStorage),
     так что в соседней вкладке тот же тост не повторится.
   - В бою тостов нет, только счётчик; после боя — один тост «Пока шёл бой: 4 вопроса».
   - На самой панели «На решение» тоста нет: новые вопросы просто появляются в списке (или кнопка «показать»,
     если Мастер как раз пишет комментарий). */
(function () {
  var SEEN = 'rul-seen', CB = 'rul-combat-from', GATHER = 2500, JOIN = 30000;
  var page = document.getElementById('rulings-page');
  var batch = null, gatherTimer = null, gatherFrom = null, gatherMax = 0, lastIds = [];

  function ls(k, v) {
    try {
      if (v === undefined) return localStorage.getItem(k);
      if (v === null) localStorage.removeItem(k); else localStorage.setItem(k, String(v));
    } catch (e) { return null; }
    return null;
  }
  function plural(n, one, few, many) {
    var a = Math.abs(n) % 100, b = a % 10;
    return a > 10 && a < 20 ? many : b === 1 ? one : b >= 2 && b <= 4 ? few : many;
  }
  function word(n) { return n === 1 ? 'Новый вопрос от игрока: «не по правилам»' : n + ' ' + plural(n, 'новый вопрос', 'новых вопроса', 'новых вопросов') + ' от игроков'; }

  function badge(r) {
    document.querySelectorAll('[data-rulings-badge]').forEach(function (el) {
      var b = el.querySelector('b'), was = b ? +b.textContent : 0;
      if (b) b.textContent = r.n;
      el.hidden = !r.n;
      el.setAttribute('aria-label', 'На решение: ' + r.n);
      if (r.n > was) { el.classList.remove('rul-bump'); void el.offsetWidth; el.classList.add('rul-bump'); }
    });
  }

  function toast(text, url) {
    if (!window.Toast) return null;
    var t = Toast.warn(text, 9000);
    if (t && url) {
      var a = document.createElement('a'); a.className = 'toast-link rul-toast-link'; a.href = url; a.textContent = 'Открыть';
      var x = t.querySelector('.fb-x'); t.insertBefore(a, x || null);
    }
    return t;
  }
  function announce(n, url, text) {
    if (!n) return;
    if (!text && batch && batch.el && batch.el.isConnected && Date.now() - batch.t < JOIN) {      // та же пачка
      batch.n += n; batch.t = Date.now();
      var m = batch.el.querySelector('.fb-msg'); if (m) m.textContent = word(batch.n);
      return;
    }
    var el = toast(text || word(n), url);
    batch = text ? null : {n: n, t: Date.now(), el: el};
  }

  function refreshList() {
    var list = document.getElementById('rul-list'), fresh = document.getElementById('rul-fresh');
    if (!list) return;
    var busy = list.contains(document.activeElement) && /^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement.tagName)
      || [].some.call(list.querySelectorAll('input[name=comment]'), function (i) { return i.value.trim(); });
    if (busy) { if (fresh) fresh.hidden = false; return; }          // Мастер пишет — не мешаем, предлагаем показать
    fetch(location.href, {credentials: 'same-origin'}).then(function (r) { return r.ok ? r.text() : null; }).then(function (html) {
      if (!html) return;
      var doc = new DOMParser().parseFromString(html, 'text/html');
      var nl = doc.getElementById('rul-list'), tabs = doc.querySelector('.rul-tabs'), np = doc.getElementById('rulings-page');
      if (nl) list.innerHTML = nl.innerHTML;
      var t = document.querySelector('.rul-tabs'); if (t && tabs) t.innerHTML = tabs.innerHTML;
      if (np) page.dataset.ids = np.dataset.ids;
      if (fresh) fresh.hidden = true;
    }).catch(function () {});
  }
  if (page) {
    var fb = document.getElementById('rul-fresh-btn');
    if (fb) fb.addEventListener('click', function () { location.reload(); });
  }

  document.addEventListener('live-data', function (e) {
    var r = e.detail && e.detail.rulings;
    if (!r) return;
    badge(r);
    var ids = r.ids || [], max = ids.length ? Math.max.apply(null, ids) : 0;
    lastIds = ids;
    var seenRaw = ls(SEEN);
    if (seenRaw === null || seenRaw === undefined || seenRaw === '') { ls(SEEN, max); return; }     // первый раз — без тоста за старое
    var seen = +seenRaw || 0;
    var fresh = ids.filter(function (id) { return id > seen; });
    if (page) {
      var shown = (page.dataset.ids || '').split(',').filter(Boolean).map(Number);
      if (ids.some(function (id) { return shown.indexOf(id) < 0; })) refreshList();
      if (fresh.length) ls(SEEN, max);
      ls(CB, null);
      return;                                                         // панель открыта — тост не нужен
    }
    if (r.combat) {                                                   // в бою — только счётчик
      if (ls(CB) === null) ls(CB, seen);
      if (fresh.length) ls(SEEN, max);
      return;
    }
    var cbFrom = ls(CB);
    if (cbFrom !== null) {                                            // бой кончился — один тост за всё, что пришло в бою
      ls(CB, null);
      var during = ids.filter(function (id) { return id > (+cbFrom || 0); }).length;
      if (during) announce(during, r.url, 'Пока шёл бой: ' + during + ' ' + plural(during, 'вопрос', 'вопроса', 'вопросов') + ' от игроков');
      if (fresh.length) ls(SEEN, max);
      return;
    }
    if (!fresh.length) return;
    // пачка: ждём пару секунд — вдруг следом придут вопросы от других игроков; потом один тост на всех
    if (gatherFrom === null) { gatherFrom = seen; gatherMax = 0; }
    if (max <= gatherMax) return;                                     // ничего нового с прошлого опроса — таймер идёт
    gatherMax = max;
    clearTimeout(gatherTimer);
    gatherTimer = setTimeout(function () {
      var from = gatherFrom; gatherFrom = null;
      var now = lastIds.filter(function (id) { return id > from; });
      if (!now.length) return;
      ls(SEEN, Math.max.apply(null, now));
      announce(now.length, r.url);
    }, GATHER);
  });
})();
