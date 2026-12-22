/* «Код оформления» (страница «Оформление», templates/_appearance_catalog.html → #ap-code).
   Код — строка вида TT1-sukno-tavern-alegreya-m-Hspectral-C1f1a16…-k3f9:
     TT1              — версия формата: старые коды должны читаться и дальше; новый вид кода — новое число
     стиль-тема-набор шрифтов-размер — id со страницы; у своей темы здесь тема-основа
     H… B… U… N…      — шрифт роли поверх набора (заголовки, текст, кнопки, цифры), если он выбран отдельно
     C + 30 цифр      — своя тема: фон, карточки, текст, акцент, второй акцент по 6 шестнадцатеричных цифр
     последние 4 знака — сумма: ловит обрезанный и испорченный код
   Всё из кода — чужие данные: id ищутся в списках этой страницы, на страницу попадает только найденное там
   (незнакомое слово — текстом), цвета проверяются по виду. Сохраняет обычный POST /appearance, он проверяет ещё раз.
   Незнакомые части (у друга другая версия сайта) пропускаются, и человек видит, какие. */
(function () {
  'use strict';
  var ROLES = [['H', 'head', 'заголовков'], ['B', 'body', 'текста'], ['U', 'ui', 'кнопок и подписей'], ['N', 'num', 'цифр']];
  var COLORS = ['bg', 'panel', 'text', 'accent', 'accent2'];

  function checksum(s) {      // FNV-1a, 4 знака
    var h = 0x811c9dc5;
    for (var i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 0x01000193) >>> 0; }
    return ('000' + (h % 1679616).toString(36)).slice(-4);
  }
  function byId(list, id) { return (list || []).filter(function (x) { return x.id === id; })[0]; }

  /* вид: {style, theme, font, scale, roles: {head: …}, colors: {bg: '#…', …} | null}; у своей темы theme — основа */
  function encode(v) {
    var parts = ['TT1', v.style, v.theme, v.font, v.scale];
    ROLES.forEach(function (r) { if (v.roles && v.roles[r[1]]) parts.push(r[0] + v.roles[r[1]]); });
    if (v.colors) parts.push('C' + COLORS.map(function (c) { return v.colors[c].slice(1).toLowerCase(); }).join(''));
    var body = parts.join('-');
    return body + '-' + checksum(body);
  }

  /* текст (можно всё сообщение с кодом внутри) → {code: [части]} или {error: 'что не так'} */
  function decode(text) {
    text = String(text || '').slice(0, 4000).replace(/[\u00ad\u200b-\u200d\u2060\ufeff]/g, '').replace(/[\u2010-\u2015\u2212]/g, '-');
    if (!text.trim()) return {error: 'Вставьте код, который прислал друг.'};
    var error = 'Это не код оформления: он начинается с «TT1-».';
    var tries = [text, text.replace(/\s+/g, '')];      // второй раз — код, который мессенджер или почта разбили на строки
    for (var i = 0; i < tries.length; i++) {
      var m = /TT(\d{1,3})-([0-9A-Za-z-]+)/.exec(tries[i]);
      if (!m) continue;
      if (+m[1] > 1) return {error: 'Этот код сделан в более новой версии сайта. Обновите сайт и вставьте код ещё раз.'};
      if (m[1] !== '1') continue;
      var parts = m[0].replace(/-+$/, '').split('-'), sum = parts.pop();
      if (parts.length >= 5 && checksum(parts.join('-')) === sum) return {code: parts.slice(1)};
      error = 'Код скопирован не целиком или изменён. Попросите друга прислать его ещё раз.';
    }
    return {error: error};
  }

  function luminance(hex) {
    return [1, 3, 5].reduce(function (sum, o, i) {
      var v = parseInt(hex.slice(o, o + 2), 16) / 255;
      return sum + (v <= 0.04045 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4)) * [0.2126, 0.7152, 0.0722][i];
    }, 0);
  }
  function contrast(a, b) { var x = luminance(a), y = luminance(b); return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05); }

  /* части кода + списки этого сайта + нынешний вид → {view, skipped: [фразы]} */
  function resolve(parts, lists, now) {
    var skipped = [], style = byId(lists.styles, parts[0]), known = !!style;
    if (!known) { style = byId(lists.styles, now.style); skipped.push('стиля «' + parts[0] + '» на этом сайте нет, остаётся ваш'); }
    var v = {style: style.id, theme: now.theme, font: now.font, scale: now.scale, roles: {}, colors: null};
    var theme = byId(style.themes, parts[1]), font = byId(style.fonts, parts[2]), scale = byId(lists.scales, parts[3]);
    var roles = {}, colors = null, odd = false;
    parts.slice(4).forEach(function (p) {
      var role = ROLES.filter(function (r) { return r[0] === p.charAt(0); })[0], id = p.slice(1);
      if (role) {
        if (byId(lists.families, id)) roles[role[1]] = id;
        else skipped.push('шрифта «' + id + '» для ' + role[2] + ' нет');
      } else if (/^C[0-9a-f]{30}$/.test(p)) {
        colors = {};
        COLORS.forEach(function (c, i) { colors[c] = '#' + id.slice(i * 6, i * 6 + 6); });
      } else odd = true;
    });
    if (odd) skipped.push('часть настроек этот сайт не знает');
    if (colors && contrast(colors.bg, colors.text) < 2) { colors = null; skipped.push('цвета своей темы: текст на таком фоне не видно'); }
    if (known) {
      if (!theme && !colors) skipped.push('темы «' + parts[1] + '» нет, взята «' + style.themes[0].name + '»');
      if (!font) skipped.push('набора шрифтов «' + parts[2] + '» нет, взят «' + style.fonts[0].name + '»');
      v.theme = (theme || style.themes[0]).id;
      v.font = (font || style.fonts[0]).id;
      v.colors = colors;
      v.roles = roles;
    } else {
      // чужая тема без её стиля не живёт; свои цвета и шрифты ролей подходят любому стилю
      v.colors = colors || now.colors;
      v.roles = Object.keys(roles).length ? roles : now.roles;
    }
    if (scale) v.scale = scale.id; else skipped.push('размера текста «' + parts[3] + '» нет, остаётся ваш');
    return {view: v, skipped: skipped};
  }

  var api = {encode: encode, decode: decode, resolve: resolve, checksum: checksum};
  if (typeof module !== 'undefined' && module.exports) { module.exports = api; return; }

  document.addEventListener('DOMContentLoaded', function () {
    var box = document.getElementById('ap-code'), bar = document.getElementById('ap-code-bar');
    if (!box || !bar) return;
    var lists = JSON.parse(document.getElementById('ap-code-lists').textContent);
    var root = document.documentElement, rolesStyle = document.getElementById('ui-font-roles');
    var mine = box.querySelector('[data-code-mine]'), theirs = box.querySelector('[data-code-theirs]');
    var err = box.querySelector('[data-code-err]'), what = bar.querySelector('[data-code-what]'), skip = bar.querySelector('[data-code-skip]');
    var applyBtn = bar.querySelector('[data-code-apply]'), title = document.getElementById('ap-show-t');
    var saved = null;      // идёт предпросмотр: как всё было до него
    var target = null;     // вид из кода
    var seq = 0;

    /* ---------- мой код ---------- */
    function current() {
      var own = root.dataset.theme === 'custom', colors = null;
      if (own) { colors = {}; COLORS.forEach(function (c) { colors[c] = root.style.getPropertyValue('--custom-' + c).trim(); }); }
      return {style: root.dataset.style, theme: own ? root.dataset.themeBase : root.dataset.theme, font: root.dataset.font,
        scale: root.dataset.scale, roles: window.uiFontRoles ? window.uiFontRoles() : {}, colors: colors};
    }
    function showMine() { if (!saved) mine.value = encode(current()); }
    showMine();
    new MutationObserver(showMine).observe(root, {attributes: true, attributeFilter: ['data-style', 'data-theme', 'data-theme-base', 'data-font', 'data-scale', 'style']});
    if (rolesStyle) new MutationObserver(showMine).observe(rolesStyle, {childList: true, characterData: true, subtree: true});

    mine.addEventListener('focus', function () { mine.select(); });
    box.querySelector('[data-code-copy]').addEventListener('click', function () {
      function done() { if (window.Toast) window.Toast.ok('Код оформления скопирован'); }
      function old() {      // по HTTP браузер буфер обмена не даёт
        mine.focus(); mine.select();
        var ok = false; try { ok = document.execCommand('copy'); } catch (e) { /* ничего */ }
        if (ok) done(); else if (window.Toast) window.Toast.error('Не получилось скопировать. Код выделен — скопируйте его вручную.');
      }
      if (navigator.clipboard && (window.isSecureContext || window.TurntablesApp)) navigator.clipboard.writeText(mine.value).then(done, old); else old();
    });

    /* ---------- предпросмотр: только эта страница, без сохранения ---------- */
    var SHEETS = [['fonts_css', /\/fonts\/style-[\w-]+\.css/], ['css', /\/styles\/[\w-]+\.css/]];
    function sheetLink(href) {
      var l = document.createElement('link'); l.rel = 'stylesheet'; l.href = href;
      l.ready = new Promise(function (ok) { l.addEventListener('load', ok, {once: true}); l.addEventListener('error', ok, {once: true}); });
      return l;
    }
    function load(v) {      // файлы стиля и шрифтов встают рядом с прежними: правила стилей привязаны к data-style и не мешают
      var style = byId(lists.styles, v.style), added = [];
      if (v.style !== root.dataset.style) SHEETS.forEach(function (s) {
        var cur = Array.prototype.filter.call(document.querySelectorAll('link[rel="stylesheet"]'), function (l) { return s[1].test(l.getAttribute('href')); })[0];
        var l = sheetLink(style[s[0]]);
        if (cur) cur.after(l); else document.head.appendChild(l);
        added.push(l);
      });
      ROLES.forEach(function (r) {
        var f = byId(lists.families, v.roles[r[1]]);
        if (!f || !f.href || document.querySelector('link[href="' + f.href + '"]')) return;
        var l = sheetLink(f.href); document.head.appendChild(l); added.push(l);
      });
      return added;
    }
    function meta(name) { return document.querySelector('meta[name="' + name + '"]'); }
    var ATTRS = ['data-style', 'data-theme', 'data-theme-base', 'data-font', 'data-scale'];
    var PROPS = COLORS.concat('on-accent').map(function (c) { return '--custom-' + c; }).concat('color-scheme');
    function paint(v) {
      var style = byId(lists.styles, v.style), theme = byId(style.themes, v.theme), bg = theme.bg, scheme = theme.scheme;
      root.dataset.style = v.style; root.dataset.font = v.font; root.dataset.scale = v.scale;
      root.dataset.theme = v.colors ? 'custom' : v.theme;
      delete root.dataset.themeBase;
      root.style.colorScheme = '';
      if (v.colors) {      // то же, что applyCustom в _appearance_script.html
        root.dataset.themeBase = v.theme;
        COLORS.forEach(function (c) { root.style.setProperty('--custom-' + c, v.colors[c]); });
        root.style.setProperty('--custom-on-accent', luminance(v.colors.accent) > 0.179 ? '#000000' : '#ffffff');
        bg = v.colors.bg; scheme = luminance(bg) > 0.179 ? 'light' : 'dark';
        root.style.colorScheme = scheme;
      }
      meta('theme-color').content = bg; meta('color-scheme').content = scheme;
      var decl = ROLES.map(function (r) { var f = byId(lists.families, v.roles[r[1]]); return f ? '--font-' + r[1] + ':' + f.css + ';' : ''; }).join('');
      if (rolesStyle) rolesStyle.textContent = decl ? 'html:root[data-style][data-font]{' + decl + '}' : '';
      if (title) title.textContent = 'Так выглядит «' + style.name + '» (' + (v.colors ? 'своя тема' : theme.name) + ')';
    }
    function snapshot(links) {
      return {attrs: ATTRS.map(function (a) { return root.getAttribute(a); }), props: PROPS.map(function (p) { return root.style.getPropertyValue(p); }), roles: rolesStyle ? rolesStyle.textContent : '',
        bg: meta('theme-color').content, scheme: meta('color-scheme').content, title: title ? title.innerHTML : '', view: current(), links: links};
    }
    function restore() {
      var s = saved; if (!s) return;
      ATTRS.forEach(function (a, i) { if (s.attrs[i] === null) root.removeAttribute(a); else root.setAttribute(a, s.attrs[i]); });
      PROPS.forEach(function (p, i) { if (s.props[i]) root.style.setProperty(p, s.props[i]); else root.style.removeProperty(p); });
      if (rolesStyle) rolesStyle.textContent = s.roles;
      meta('theme-color').content = s.bg; meta('color-scheme').content = s.scheme;
      if (title) title.innerHTML = s.title;
      s.links.forEach(function (l) { l.remove(); });
      saved = target = null;
      bar.hidden = true;
      showMine();
    }
    function fail(text) {
      err.hidden = !text; err.textContent = text || '';
      if (text) theirs.setAttribute('aria-invalid', 'true'); else theirs.removeAttribute('aria-invalid');
    }
    function describe(v, base) {
      var style = byId(lists.styles, v.style), out = ['стиль «' + style.name + '»', v.colors ? 'своя тема' : 'тема «' + byId(style.themes, v.theme).name + '»'];
      if (Object.keys(v.roles).length) out.push('свои шрифты');
      if (v.scale !== base.scale) out.push('размер текста ' + byId(lists.scales, v.scale).pct + '%');
      return out.join(', ');
    }
    function look(quiet) {
      var my = ++seq, d = decode(theirs.value);
      if (d.error) { if (saved) restore(); fail(quiet ? '' : d.error); return; }
      fail('');
      var base = saved ? saved.view : current(), r = resolve(d.code, lists, base);
      if (encode(r.view) === encode(base)) {
        if (saved) restore();
        fail(r.skipped.length ? 'Из этого кода здесь нечего применить: ' + r.skipped.join('; ') + '.' : 'У вас уже такое оформление.');
        return;
      }
      if (target && encode(target) === encode(r.view)) return;
      if (saved) restore();
      var links = load(r.view);
      var wait = new Promise(function (ok) { setTimeout(ok, 2500); });
      Promise.race([Promise.all(links.map(function (l) { return l.ready; })), wait]).then(function () {
        if (my !== seq) { links.forEach(function (l) { l.remove(); }); return; }      // за это время вставили другой код или нажали другое
        saved = snapshot(links); target = r.view;
        what.textContent = describe(r.view, base) + '.';
        var notes = [];
        if (r.skipped.length) notes.push('Пропущено: ' + r.skipped.join('; ') + '.');
        if (r.view.colors && lists.own) notes.push('Ваша своя тема заменится этой.');
        skip.textContent = notes.join(' '); skip.hidden = !notes.length;
        applyBtn.disabled = false;
        paint(r.view);
        bar.hidden = false;
      });
    }
    theirs.addEventListener('input', function (e) { look(e.inputType !== 'insertFromPaste' && e.inputType !== 'insertFromDrop'); });
    theirs.addEventListener('change', function () { if (theirs.value.trim()) look(); else fail(''); });
    theirs.addEventListener('keydown', function (e) { if (e.key === 'Enter') { e.preventDefault(); look(); } });
    box.querySelector('[data-code-look]').addEventListener('click', function () { look(); });
    function back() { seq++; restore(); }
    bar.querySelector('[data-code-back]').addEventListener('click', function () { back(); theirs.focus({preventScroll: true}); });
    // человек выбрал что-то на странице или в меню во время предпросмотра: сперва возвращается его вид, потом его выбор
    document.addEventListener('click', function (e) {
      if (e.target.closest && e.target.closest('[data-ui], [data-font-family], [data-font-roles-reset], [data-custom-color]')) back();
    }, true);

    applyBtn.addEventListener('click', function () {
      var v = target; if (!v) return;
      var body = new URLSearchParams({csrf_token: box.dataset.csrf, style: v.style, theme: v.colors ? 'custom' : v.theme, font: v.font,
        scale: v.scale, font_roles: JSON.stringify(v.roles)});
      if (v.colors) body.append('custom_theme', JSON.stringify(Object.assign({base: v.theme}, v.colors)));
      applyBtn.disabled = true;
      fetch(box.dataset.url, {method: 'POST', body: body, credentials: 'same-origin'}).then(function (r) {
        if (!r.ok) throw new Error('save');
        try { sessionStorage.setItem('ui:code-ok', '1'); } catch (e) { /* ничего */ }
        location.reload();      // списки тем и шрифтов на странице — уже нового стиля
      }).catch(function () {
        applyBtn.disabled = false;
        if (window.Toast) window.Toast.error('Не удалось сохранить. Проверьте соединение и нажмите «Применить» ещё раз.');
      });
    });
    try {
      if (sessionStorage.getItem('ui:code-ok')) { sessionStorage.removeItem('ui:code-ok'); if (window.Toast) window.Toast.ok('Оформление применено'); }
    } catch (e) { /* ничего */ }
  });
})();
