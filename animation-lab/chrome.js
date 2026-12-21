/* Общая шапка лаборатории: вкладки, оформление и меню пользователя — как на основном сайте.
   Быстрое меню «Оформление» (🎨) и меню пользователя лаборатория берёт у самого сайта, своей копии нет:
   стиль, тема и размер текста — общие с сайтом и сохраняются в аккаунт. */
(function () {
  var root = document.documentElement;
  var serverUi = window.LAB_UI;
  var TABS = [['index.html', 'Анимации'], ['ritual.html', 'Ритуал сбора'], ['zero.html', 'Нулевая сессия'], ['sounds.html', 'Звуки'], ['player-sounds.html', 'Звуки плеера'], ['whats-new.html', 'Что нового']];
  var ICONS = location.protocol !== 'file:';
  var REOPEN = 'lab:appearance-open';   // после смены стиля страница перезагружается — меню снова открыто

  function ic(n) { return ICONS ? '<svg class="ic" aria-hidden="true"><use href="../static/icons.svg#' + n + '"></use></svg>' : ''; }
  function schemeOf(id) {
    var t = serverUi ? serverUi.themes.filter(function (x) { return x.id === id; })[0] : null;
    return t ? t.scheme : '';
  }

  // оформление из аккаунта (сервер кладёт его в window.LAB_UI); без сервера страница остаётся как есть
  if (serverUi) {
    root.dataset.style = serverUi.style;
    if (serverUi.scale) root.dataset.scale = serverUi.scale;
    if (serverUi.font) root.dataset.font = serverUi.font;
    if (serverUi.font_css && !document.getElementById('lab-font-css')) {     // шрифты стиля (static/fonts/style-<стиль>.css)
      var fl = document.createElement('link'); fl.rel = 'stylesheet'; fl.id = 'lab-font-css'; fl.href = serverUi.font_css; document.head.appendChild(fl);
    }
    if (serverUi.font_roles_css && !document.getElementById('ui-font-roles')) {   // свои шрифты ролей поверх набора стиля (turntables/fonts.py)
      (serverUi.font_extra || []).forEach(function (href) { var el = document.createElement('link'); el.rel = 'stylesheet'; el.href = href; document.head.appendChild(el); });
      var rs = document.createElement('style'); rs.id = 'ui-font-roles'; rs.textContent = serverUi.font_roles_css; document.head.appendChild(rs);
    }
    if (serverUi.style_css && !document.getElementById('lab-style-css')) {
      var sl = document.createElement('link'); sl.rel = 'stylesheet'; sl.id = 'lab-style-css'; sl.href = serverUi.style_css; document.head.appendChild(sl);
    }
    applyTheme(serverUi.theme);   // сразу, до отрисовки: без вспышки чужой темы
  }
  function applyTheme(theme) {
    root.dataset.theme = theme;
    if (theme === 'custom' && serverUi.custom) {
      root.dataset.themeBase = serverUi.theme_base;
      Object.keys(serverUi.custom).forEach(function (key) {
        if (key !== 'base') root.style.setProperty('--custom-' + key, serverUi.custom[key]);
      });
      root.style.setProperty('--custom-on-accent', serverUi.custom_on_accent);
      root.style.colorScheme = serverUi.custom_scheme || schemeOf(serverUi.theme_base);
    } else {
      delete root.dataset.themeBase;
      root.style.colorScheme = schemeOf(theme);
    }
  }
  // значок вкладки браузера — тот же, что у основного сайта
  if (ICONS) {
    document.querySelectorAll('link[rel~="icon"]').forEach(function (l) { l.remove(); });
    var fav = document.createElement('link'); fav.rel = 'icon'; fav.type = 'image/png'; fav.href = '../static/icons/favicon.png'; document.head.appendChild(fav);
  }

  // Своё меню «Оформление» лаборатории ведёт так же, как сайт: выбор сразу виден и сохраняется в аккаунт.
  // На странице «Темы оформления» (themes.html) работает скрипт самого сайта — там ничего не делаем.
  var pending = Promise.resolve();
  function save(key, value) {
    var body = new URLSearchParams({csrf_token: serverUi.csrf}); body.append(key, value);
    return pending = pending.catch(function () {}).then(function () {
      return fetch('../appearance', {method: 'POST', body: body, credentials: 'same-origin'});
    }).then(function (r) { if (!r.ok) throw new Error('save'); return true; });
  }
  function mark(menu, key, value) {
    menu.querySelectorAll('[data-ui="' + key + '"]').forEach(function (b) { b.setAttribute('aria-pressed', b.dataset.value === value ? 'true' : 'false'); });
  }
  // круг новой темы от места клика — как на сайте (вид перехода берётся из настройки сайта на этом устройстве)
  function reveal(change, e) {
    if (!document.startViewTransition || matchMedia('(prefers-reduced-motion: reduce)').matches) { change(); return; }
    var fx = 'circle'; try { fx = localStorage.getItem('ui:themefx') || 'circle'; } catch (err) { /* по умолчанию круг */ }
    var x = e.clientX, y = e.clientY;
    if (fx === 'iris' || !(x || y)) { x = innerWidth / 2; y = innerHeight / 2; }
    var r = Math.hypot(Math.max(x, innerWidth - x), Math.max(y, innerHeight - y)), at = ' at ' + x + 'px ' + y + 'px)';
    var frames = {curtain: ['inset(0 0 100% 0)', 'inset(0 0 0 0)'], wipe: ['inset(0 100% 0 0)', 'inset(0 0 0 0)']}[fx]
      || ['circle(0px' + at, 'circle(' + r + 'px' + at];
    document.startViewTransition(change).ready.then(function () {
      root.animate({clipPath: frames}, {duration: 650, easing: 'cubic-bezier(.4, 0, .2, 1)', pseudoElement: '::view-transition-new(root)'});
    }).catch(function () {});
  }
  function wireAppearance(menu) {
    menu.addEventListener('click', function (e) {
      var b = e.target.closest('button[data-ui]'); if (!b) return;
      var key = b.dataset.ui, value = b.dataset.value;
      if (b.getAttribute('aria-pressed') === 'true') return;
      mark(menu, key, value);
      if (key === 'style') {
        // у стиля свои темы, шрифты и файл подписей: сохраняем и открываем страницу заново, уже в новом стиле
        document.body.style.cursor = 'progress';
        save(key, value).then(function () {
          try { sessionStorage.setItem(REOPEN, '1'); } catch (err) { /* меню просто останется закрытым */ }
          location.reload();
        }).catch(function () { document.body.style.cursor = ''; mark(menu, key, root.dataset.style); });
        return;
      }
      if (key === 'theme') reveal(function () { applyTheme(value); }, e);
      else root.dataset[key] = value;
      save(key, value).catch(function () { /* не сохранилось — до перезагрузки выбор всё равно виден */ });
    });
  }

  // Кнопка «Перезапустить сайт» — та же, что в шапке сайта у Мастера (её разметку тоже берём с сайта; у игроков её нет).
  // Сайт перезапускается, лаборатория ждёт, пока он ответит, и открывает страницу заново.
  function addRestart(site) {
    var slot = document.querySelector('#lab-chrome .topright');
    if (!site || !slot || !serverUi || document.getElementById('restart-site')) return;
    var btn = document.importNode(site, true);
    if (!btn.title) btn.title = (btn.dataset.tip || '').split('|')[0] || 'Перезапустить сайт';
    slot.insertBefore(btn, slot.firstChild);
    btn.addEventListener('click', function () {
      if (!confirm('Перезапустить сайт? Все на секунды потеряют связь, данные сохранятся.')) return;
      var ico = btn.innerHTML; btn.disabled = true; btn.textContent = '…';
      function back() { btn.disabled = false; btn.innerHTML = ico; }
      fetch('../admin/restart', {method: 'POST', credentials: 'same-origin', body: new URLSearchParams({csrf_token: serverUi.csrf})})
        .then(function (r) { return r.json(); }).then(function (j) {
          if (!j.ok) { alert(j.error || 'Не удалось перезапустить.'); back(); return; }
          var tries = 0;
          setTimeout(function wait() {
            tries++;
            fetch('../', {cache: 'no-store', credentials: 'same-origin'}).then(function (r) {
              if (r.status < 500) location.reload(); else if (tries < 60) setTimeout(wait, 1000);
            }).catch(function () { if (tries < 60) setTimeout(wait, 1000); else btn.textContent = '↻ Не ответил'; });
          }, 3000);
        }).catch(back);
    });
  }

  function build() {
    var page = location.pathname.split('/').pop() || 'index.html';
    var tabs = TABS.map(function (t) {
      var on = page === t[0];
      return '<a class="' + (on ? 'active' : '') + '" href="' + t[0] + '"' + (on ? ' aria-current="page"' : '') + '>' + t[1] + '</a>';
    }).join('');
    var wrap = document.createElement('div');
    wrap.id = 'lab-chrome';
    wrap.innerHTML =
      '<div class="topbar lab-topbar">' +
        '<a class="brand" href="index.html">' + ic('u-magic') + ' Лаборатория анимаций</a>' +
        '<nav class="mainnav" aria-label="Лаборатория">' + tabs + '</nav>' +
        '<div class="topright">' +
          // место меню «Оформление»: содержимое придёт с сайта
          (serverUi && ICONS ? '<details class="menu appearance" id="lab-appearance"><summary title="Оформление: стиль, тема, размер текста" aria-label="Оформление">' + ic('u-palette') + '</summary>' +
            '<div class="dropdown appearance-panel"><p class="muted small">Загружаем…</p></div></details>' : '') +
          '<details class="menu usermenu"><summary>' + ic('u-user') + ' <span id="lab-user">Профиль</span> ▾</summary>' +
            '<div class="dropdown" id="lab-usermenu"><a href="../">' + ic('u-combat') + ' Вернуться на основной сайт</a></div></details>' +
        '</div>' +
      '</div>';
    document.body.insertBefore(wrap, document.body.firstChild);
    root.style.setProperty('--topbar-h', (wrap.querySelector('.lab-topbar').offsetHeight || 52) + 'px');
    // как на сайте: открытое меню закрывается щелчком в стороне и при открытии соседнего
    document.addEventListener('click', function (e) {
      wrap.querySelectorAll('details.menu[open]').forEach(function (d) { if (!d.contains(e.target)) d.removeAttribute('open'); });
    });
    wrap.addEventListener('toggle', function (e) {
      var d = e.target;
      if (d.matches && d.matches('details.menu') && d.open) wrap.querySelectorAll('details.menu[open]').forEach(function (o) { if (o !== d) o.removeAttribute('open'); });
    }, true);
    if (!ICONS) return;
    // меню пользователя и «Оформление» берём у самого сайта: то же содержимое, имя и выход
    fetch('../', {credentials: 'same-origin'}).then(function (r) { return r.text(); }).then(function (html) {
      var doc = new DOMParser().parseFromString(html, 'text/html');
      var sum = doc.querySelector('.usermenu > summary'), dd = doc.querySelector('.usermenu > .dropdown');
      if (sum && dd) {
        // шапка профиля — ровно как на сайте (кружок с буквой, ник, «Мастер»), без своего значка и «▾»
        document.getElementById('lab-user').closest('summary').innerHTML = sum.innerHTML;
        document.getElementById('lab-usermenu').insertAdjacentHTML('beforeend', dd.innerHTML);
      }
      addRestart(doc.getElementById('restart-site'));
      var mine = document.getElementById('lab-appearance'), site = doc.querySelector('details.appearance');
      if (!mine) return;
      if (!site) { mine.remove(); return; }
      mine.innerHTML = site.innerHTML;
      // мы уже в лаборатории: ссылка на неё не нужна, а полные настройки — в её же каталоге тем
      mine.querySelectorAll('.ap-links a:not(.theme-catalog-link)').forEach(function (a) { a.remove(); });
      var all = mine.querySelector('.theme-catalog-link'); if (all) all.setAttribute('href', 'themes.html');
      var own = mine.querySelector('a.theme-new'); if (own) own.setAttribute('href', 'themes.html#custom-theme-title');
      if (!document.querySelector('.ap-page')) wireAppearance(mine);
      var reopen = false; try { reopen = sessionStorage.getItem(REOPEN) === '1'; sessionStorage.removeItem(REOPEN); } catch (err) { /* ничего */ }
      if (reopen) mine.open = true;
    }).catch(function () {
      var mine = document.getElementById('lab-appearance'); if (mine) mine.remove();   // без сайта остаётся только возврат на сайт
    });
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', build); else build();
})();
