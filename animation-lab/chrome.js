/* Общая шапка лаборатории: вкладки, оформление и меню пользователя — как на основном сайте. */
(function () {
  var root = document.documentElement;
  var serverUi = window.LAB_UI;
  var THEMES = serverUi ? serverUi.themes.map(function (t) {
    return [t.id, t.name, t.scheme, t.c[0], t.c[1], t.c[2], t.c[3]];
  }) : [['tavern', 'Таверна', 'dark', '#17130f', '#2a221a', '#d4a04c', '#e9dfcc'], ['dark', 'Тёмная', 'dark', '#121316', '#202328', '#d9b26a', '#e4e6ea'],
    ['light', 'Светлая', 'light', '#f1f2f5', '#ffffff', '#a26f1e', '#1d2127'], ['parchment', 'Пергамент', 'light', '#e9dec3', '#f7efda', '#9a3f1f', '#3a2915'],
    ['frost', 'Иней', 'light', '#e7eef5', '#fbfdff', '#2c6aa3', '#182635'], ['forest', 'Лунный лес', 'dark', '#0e1511', '#1a261f', '#8fbf7f', '#dde8dd'],
    ['underdark', 'Подземье', 'dark', '#110e18', '#1f1829', '#a879e0', '#e7e0f2'], ['dragon', 'Драконье пламя', 'dark', '#150c0a', '#281611', '#e5733a', '#f2e3d9'],
    ['abyss', 'Бездна', 'dark', '#071c28', '#123545', '#53d8d0', '#dff4f5'], ['wine', 'Гранат', 'dark', '#28121f', '#46263a', '#f395bc', '#f8e4ee'],
    ['slate', 'Шторм', 'dark', '#202a38', '#324358', '#a7bfff', '#edf3fb'], ['olive', 'Бронза', 'dark', '#222318', '#393e29', '#d6c66c', '#f0f0d8'],
    ['sakura', 'Сакура', 'light', '#f7e6ee', '#fff8fb', '#a52c68', '#472439'], ['mint', 'Мятный сад', 'light', '#dfefe5', '#f8fff9', '#196b4b', '#193d2b'],
    ['lavender', 'Лаванда', 'light', '#eae4f6', '#fcf9ff', '#7042ad', '#35244f'], ['sand', 'Медные пески', 'light', '#f5dfcd', '#fff5eb', '#a44224', '#492d20'], ['nightparchment', 'Ночной пергамент', 'dark', '#241f19', '#352e26', '#d6b98c', '#e6dccb'], ['dusk', 'Сумеречная сирень', 'dark', '#221f2a', '#322e3d', '#bba9de', '#e5e0ee'], ['pine', 'Хвойный туман', 'dark', '#1c2421', '#2b3732', '#a0c6b0', '#dce7e0'], ['peach', 'Персиковое молоко', 'light', '#f6e4db', '#fff7f2', '#b5573d', '#4a2f28'], ['pistachio', 'Фисташка', 'light', '#e9efd8', '#fbfdf2', '#5f7d2c', '#2f3b1f'], ['cream', 'Лимонный крем', 'light', '#f5f0d2', '#fffdee', '#8c6f14', '#40371c'], ['seafoam', 'Морская пена', 'light', '#dbeeee', '#f6fdfd', '#1f7076', '#17393b'], ['pearl', 'Жемчуг', 'light', '#ece8e5', '#faf8f6', '#80586c', '#3a3036']];
  var SCALES = [['s', 'Меньше', 0.95], ['m', 'Обычный', 1], ['l', 'Крупнее', 1.1], ['xl', 'Крупный', 1.25], ['xxl', 'Очень крупный', 1.45]];
  var FONTS = [['serif', 'Книжный'], ['sans', 'Простой'], ['ptserif', 'PT Serif'], ['golostext', 'Golos Text'],
    ['spectral', 'Spectral'], ['comfortaa', 'Comfortaa'], ['montserrat', 'Montserrat'], ['rubik', 'Rubik']];
  var TABS = [['index.html', 'Анимации'], ['next.html', 'Новые анимации'], ['ritual.html', 'Ритуал сбора'], ['sounds.html', 'Звуки'], ['player-sounds.html', 'Звуки плеера'], ['whats-new.html', 'Что нового']];
  var ICONS = location.protocol !== 'file:';

  function cookie(n) { var m = document.cookie.match(new RegExp('(?:^|; )' + n + '=([^;]*)')); return m ? decodeURIComponent(m[1]) : ''; }
  function get(k, allowed, d) {
    var v = ''; try { v = localStorage.getItem('lab:' + k) || ''; } catch (e) { /* ничего */ }
    if (!v) v = cookie('ui_' + k);
    return allowed.indexOf(v) >= 0 ? v : d;
  }
  function put(k, v) { try { localStorage.setItem('lab:' + k, v); } catch (e) { /* ничего */ } }
  function ic(n) { return ICONS ? '<svg class="ic" aria-hidden="true"><use href="../static/icons.svg#' + n + '"></use></svg>' : ''; }

  var ui = {
    theme: serverUi ? serverUi.theme : get('theme', THEMES.map(function (t) { return t[0]; }), 'tavern'),
    scale: get('scale', SCALES.map(function (s) { return s[0]; }), 'm'),
    font: serverUi && serverUi.font ? serverUi.font : get('font', FONTS.map(function (f) { return f[0]; }), 'serif')
  };
  // стиль сайта (data-style) и его файл подписей — как на основном сайте
  if (serverUi && serverUi.style) {
    root.dataset.style = serverUi.style;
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
  }
  function applyUi() {
    root.dataset.theme = ui.theme; root.dataset.scale = ui.scale; root.dataset.font = ui.font;
    var themeId = ui.theme === 'custom' && serverUi ? serverUi.theme_base : ui.theme;
    var t = THEMES.filter(function (x) { return x[0] === themeId; })[0];
    if (t) root.style.colorScheme = t[2];
    if (ui.theme === 'custom' && serverUi && serverUi.custom) {
      root.dataset.themeBase = serverUi.theme_base;
      Object.keys(serverUi.custom).forEach(function (key) {
        if (key !== 'base') root.style.setProperty('--custom-' + key, serverUi.custom[key]);
      });
      root.style.setProperty('--custom-on-accent', serverUi.custom_on_accent);
      if (serverUi.custom_scheme) root.style.colorScheme = serverUi.custom_scheme;
    } else delete root.dataset.themeBase;
    document.querySelectorAll('[data-lab-ui]').forEach(function (b) { b.setAttribute('aria-pressed', ui[b.dataset.labUi] === b.dataset.value ? 'true' : 'false'); });
    document.querySelectorAll('[data-ui="theme"]').forEach(function (b) { b.setAttribute('aria-pressed', ui.theme === b.dataset.value ? 'true' : 'false'); });
  }
  // значок вкладки браузера — тот же, что у основного сайта
  if (ICONS) {
    document.querySelectorAll('link[rel~="icon"]').forEach(function (l) { l.remove(); });
    var fav = document.createElement('link'); fav.rel = 'icon'; fav.type = 'image/png'; fav.href = '../static/icons/favicon.png'; document.head.appendChild(fav);
  }
  applyUi();   // сразу, до отрисовки: без вспышки чужой темы

  var pendingThemeSave = Promise.resolve();
  function build() {
    var page = location.pathname.split('/').pop() || 'index.html';
    var tabs = TABS.map(function (t) {
      var on = page === t[0];
      return '<a class="' + (on ? 'active' : '') + '" href="' + t[0] + '"' + (on ? ' aria-current="page"' : '') + '>' + t[1] + '</a>';
    }).join('');
    var themes = THEMES.map(function (t) {
      return '<button type="button" class="theme-btn" data-lab-ui="theme" data-value="' + t[0] + '"><span class="swatch" style="background:' + t[3] + '"><i class="sw-panel" style="background:' + t[4] + '"></i><i class="sw-text" style="background:' + t[6] + '"></i><i class="sw-accent" style="background:' + t[5] + '"></i></span>' +
        '<span>' + t[1] + '<br><span class="muted small">' + (t[2] === 'light' ? 'светлая' : 'тёмная') + '</span></span></button>';
    }).join('');
    var scales = SCALES.map(function (s) {
      return '<button type="button" data-lab-ui="scale" data-value="' + s[0] + '" title="' + s[1] + '" style="font-size:calc(.95rem * ' + s[2] + ')">А<span class="scale-pct" aria-hidden="true">' + Math.round(s[2] * 100) + '%</span><span class="offscreen"> ' + s[1] + '</span></button>';
    }).join('');
    var fonts = FONTS.map(function (f) { return '<button type="button" class="font-' + f[0] + '" data-lab-ui="font" data-value="' + f[0] + '">' + f[1] + '</button>'; }).join('');
    var wrap = document.createElement('div');
    wrap.id = 'lab-chrome';
    wrap.innerHTML =
      '<div class="topbar lab-topbar">' +
        '<a class="brand" href="index.html">' + ic('u-magic') + ' Лаборатория анимаций</a>' +
        '<nav class="mainnav" aria-label="Лаборатория">' + tabs + '</nav>' +
        '<div class="topright">' +
          '<details class="menu appearance"><summary title="Оформление: тема, размер текста, шрифт" aria-label="Оформление">' + (ICONS ? ic('u-palette') : '🎨') + '</summary>' +
            '<div class="dropdown appearance-panel"><div class="ap-title">Тема</div><div class="themes">' + themes + '</div>' +
            '<a class="btn theme-catalog-link" href="themes.html">Все темы и примеры →</a>' +
            '<div class="ap-title">Размер текста</div><div class="seg" role="group" aria-label="Размер текста">' + scales + '</div>' +
            '<div class="ap-title">Шрифт</div><div class="seg font-seg" role="group" aria-label="Шрифт">' + fonts + '</div>' +
            '<p class="ap-note">Оформление лаборатории запоминается на этом устройстве.</p></div></details>' +
          '<details class="menu usermenu"><summary>' + ic('u-user') + ' <span id="lab-user">Профиль</span> ▾</summary>' +
            '<div class="dropdown" id="lab-usermenu"><a href="../">' + ic('u-combat') + ' Вернуться на основной сайт</a></div></details>' +
        '</div>' +
      '</div>';
    document.body.insertBefore(wrap, document.body.firstChild);
    applyUi();
    root.style.setProperty('--topbar-h', (wrap.querySelector('.lab-topbar').offsetHeight || 52) + 'px');
    wrap.addEventListener('click', function (e) {
      var b = e.target.closest('[data-lab-ui]'); if (!b) return;
      if (b.dataset.labUi === 'theme') {
        var catalogButton = document.querySelector('[data-ui="theme"][data-value="' + b.dataset.value + '"]');
        if (catalogButton) { catalogButton.click(); return; }
      }
      ui[b.dataset.labUi] = b.dataset.value;
      if (b.dataset.labUi === 'theme' && serverUi) {
        var body = new URLSearchParams({csrf_token: serverUi.csrf, theme: ui.theme});
        pendingThemeSave = pendingThemeSave.catch(function () {}).then(function () {
          return fetch('../appearance', {method: 'POST', body: body, credentials: 'same-origin'});
        }).then(function (response) {
          if (!response.ok) throw new Error('save');
        }).catch(function () {
          var status = document.getElementById('appearance-status');
          if (status) status.textContent = 'Не удалось сохранить тему. Проверьте соединение.';
        });
      } else put(b.dataset.labUi, b.dataset.value);
      applyUi();
    });
    new MutationObserver(function () {
      ui.theme = root.dataset.theme;
      wrap.querySelectorAll('[data-lab-ui="theme"]').forEach(function (quick) {
        quick.setAttribute('aria-pressed', quick.dataset.value === ui.theme ? 'true' : 'false');
      });
    }).observe(root, {attributes: true, attributeFilter: ['data-theme']});
    // как на сайте: открытое меню закрывается щелчком в стороне и при открытии соседнего
    document.addEventListener('click', function (e) {
      wrap.querySelectorAll('details.menu[open]').forEach(function (d) { if (!d.contains(e.target)) d.removeAttribute('open'); });
    });
    wrap.querySelectorAll('details.menu').forEach(function (d) {
      d.addEventListener('toggle', function () { if (d.open) wrap.querySelectorAll('details.menu[open]').forEach(function (o) { if (o !== d) o.removeAttribute('open'); }); });
    });
    // меню пользователя берём у самого сайта: то же содержимое, имя и выход
    if (ICONS) {
      fetch('../', {credentials: 'same-origin'}).then(function (r) { return r.text(); }).then(function (html) {
        var doc = new DOMParser().parseFromString(html, 'text/html');
        var sum = doc.querySelector('.usermenu > summary'), dd = doc.querySelector('.usermenu > .dropdown');
        if (!sum || !dd) return;
        // шапка профиля — ровно как на сайте (кружок с буквой, ник, «Мастер»), без своего значка и «▾»
        var mine = document.getElementById('lab-user').closest('summary');
        mine.innerHTML = sum.innerHTML;
        document.getElementById('lab-usermenu').insertAdjacentHTML('beforeend', dd.innerHTML);
      }).catch(function () { /* без сервера остаётся только возврат на сайт */ });
    }
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', build); else build();
})();
