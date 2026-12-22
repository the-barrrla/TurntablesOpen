/* Слежение за папкой Obsidian (turntables/vault_watch.py): плашка на страницах Мастера и список изменений.
   Папку сервер проверяет отдельным запросом, когда страница уже показана: при открытии вики, при открытии сайта и при перезагрузке. */
(function () {
  'use strict';
  var slot = document.getElementById('vault-slot');
  function post(url, data) {
    var fd = new FormData();
    Object.keys(data).forEach(function (k) { fd.set(k, data[k]); });
    return fetch(url, {method: 'POST', body: fd, credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}});
  }

  if (slot && !slot.dataset.on) {
    slot.dataset.on = '1';
    var show = function (r) {
      if (!r.ok) return;
      return r.json().then(function (d) {
        var next = document.createElement('div'); next.innerHTML = d.html;
        // то же самое не перерисовываем: под рукой может быть кнопка
        if (next.textContent.replace(/\s+/g, ' ').trim() === slot.textContent.replace(/\s+/g, ' ').trim()) return;
        slot.innerHTML = d.html;
      });
    };
    var quiet = function () {};
    var nav = performance.getEntriesByType && performance.getEntriesByType('navigation')[0];
    var reload = !!nav && nav.type === 'reload', first = false;
    try { first = !sessionStorage.getItem('vault:open'); sessionStorage.setItem('vault:open', '1'); } catch (x) {}
    if (reload || first || slot.hasAttribute('data-wiki')) {
      var data = {csrf_token: slot.dataset.csrf};
      if (!reload) data.soft = '1';
      var go = function () { post(slot.dataset.check, data).then(show).catch(quiet); };
      if (document.readyState === 'complete') go(); else addEventListener('load', go, {once: true});
    }
    // страница открыта часами: проверка по часам идёт на сервере, здесь — только спросить, что она нашла
    setInterval(function () {
      if (!document.hidden) fetch(slot.dataset.state, {credentials: 'same-origin'}).then(show).catch(quiet);
    }, 10 * 60 * 1000);
    slot.addEventListener('submit', function (e) {
      var f = e.target.closest('[data-vault-later]'); if (!f) return;
      e.preventDefault();
      post(f.action, {csrf_token: f.elements.csrf_token.value, keys: f.elements.keys.value})
        .then(function (r) { if (r.ok) slot.innerHTML = ''; else f.submit(); }).catch(function () { f.submit(); });
    });
  }

  // ---------- список изменений ----------
  function load(d) {
    if (d.dataset.done) return;
    d.dataset.done = '1';
    var body = d.querySelector('.vw-body');
    fetch(d.dataset.diff, {credentials: 'same-origin'}).then(function (r) { if (!r.ok) throw r.status; return r.text(); })
      .then(function (html) { body.innerHTML = html; })
      .catch(function () { d.dataset.done = ''; body.textContent = 'Не получилось загрузить. Обновите страницу: заметка могла измениться ещё раз.'; });
  }
  document.querySelectorAll('.vw-more').forEach(function (d) {
    if (d.open) load(d);
    d.addEventListener('toggle', function () { if (d.open) load(d); });
  });
  var form = document.getElementById('vw-form'), sum = document.getElementById('vw-sum'), goBtn = document.getElementById('vw-go');
  if (!form || !goBtn) return;
  function count() {
    var n = {take: 0, skip: 0, drop: 0}, names = {};
    form.querySelectorAll('.vw-pick input').forEach(function (i) { names[i.name] = names[i.name] || i.checked; if (i.checked) n[i.value]++; });
    var wait = Object.keys(names).filter(function (k) { return !names[k]; }).length;
    sum.textContent = [n.take && 'взять\u00a0' + n.take, n.drop && 'удалить\u00a0на\u00a0сайте\u00a0' + n.drop, n.skip && 'не\u00a0менять\u00a0' + n.skip, wait && 'не\u00a0решено\u00a0' + wait]
      .filter(Boolean).join(' · ');
    goBtn.disabled = !(n.take + n.skip + n.drop);
    if (n.drop) {
      goBtn.dataset.sure = 'Удалить с сайта отмеченные статьи вместе с историей? Копия базы останется в «Участниках».'; goBtn.dataset.sureYes = 'Удалить';
    } else { delete goBtn.dataset.sure; delete goBtn.dataset.sureYes; }
  }
  form.addEventListener('change', count);
  form.addEventListener('click', function (e) {
    var b = e.target.closest('[data-all]'); if (!b) return;
    b.closest('.vw-group').querySelectorAll('.vw-pick input[value="' + b.dataset.all + '"]').forEach(function (i) { i.checked = true; });
    form.dispatchEvent(new Event('change'));
  });
  count();
})();
