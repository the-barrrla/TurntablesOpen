/* Поля ввода: показ пароля, живые правила пароля, плавающие подписи на формах входа, автоподгонка высоты текстовых областей.
   Идеи — из каталога ui-motion-prompts.pages.dev (Floating Label, Glow Border, Underline Grow, Password Reveal, Strength Meter,
   Shake Input, Red Echo, Message Drop, Auto Grow), код свой.
   Работает и на страницах без base.html (ритуал): никаких зависимостей. Стили — static/forms.css. */
(function () {
  'use strict';
  function reduced() { return matchMedia('(prefers-reduced-motion: reduce)').matches || document.documentElement.classList.contains('fx-reduced'); }
  var EYE = '<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' +
    '<path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/><path class="pw-slash" d="M3 3l18 18"/></svg>';

  /* ---------- показ пароля ---------- */
  function initPassword(inp) {
    if (inp.dataset.pw) return;
    inp.dataset.pw = '1';
    var wrap = document.createElement('span'); wrap.className = 'pw-wrap';
    inp.parentNode.insertBefore(wrap, inp); wrap.appendChild(inp);
    var b = document.createElement('button');
    b.type = 'button'; b.className = 'pw-eye'; b.setAttribute('aria-label', 'Показать пароль'); b.title = 'Показать пароль'; b.innerHTML = EYE;
    wrap.appendChild(b);
    var busy = false;
    b.addEventListener('click', function () {
      if (busy) return;
      var show = inp.type === 'password';
      b.classList.toggle('on', show);
      var t = show ? 'Скрыть пароль' : 'Показать пароль';
      b.setAttribute('aria-label', t); b.title = t;
      inp.focus({preventScroll: true});
      var v = inp.value;
      if (reduced() || !v || v.length > 40 || inp.scrollWidth > inp.clientWidth + 2) { inp.type = show ? 'text' : 'password'; return; }
      // буквы по одной превращаются из точек в символы (и обратно — справа налево)
      busy = true;
      var cs = getComputedStyle(inp), ov = document.createElement('span'); ov.className = 'pw-anim'; ov.setAttribute('aria-hidden', 'true');
      ['font', 'letterSpacing', 'paddingTop', 'paddingRight', 'paddingBottom', 'paddingLeft', 'borderRadius'].forEach(function (k) { ov.style[k] = cs[k]; });
      ov.innerHTML = v.split('').map(function (c) { return '<span>' + (show ? '•' : c.replace(/[&<>]/g, function (x) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;'}[x]; })) + '</span>'; }).join('');
      wrap.appendChild(ov); wrap.classList.add('pw-busy');
      var spans = ov.children, n = spans.length, step = Math.max(22, Math.min(55, 420 / n));
      for (var i = 0; i < n; i++) (function (i) {
        setTimeout(function () {
          var sp = spans[show ? i : n - 1 - i]; sp.textContent = show ? v.charAt(i) : '•';
          sp.classList.remove('flip'); void sp.offsetWidth; sp.classList.add('flip');
        }, i * step);
      })(i);
      setTimeout(function () { inp.type = show ? 'text' : 'password'; wrap.classList.remove('pw-busy'); ov.remove(); busy = false; }, n * step + 200);
    });
    if (inp.minLength > 0 && /^(password|new)$/.test(inp.name)) initRules(inp, wrap);
  }

  /* ---------- живые правила пароля и шкала надёжности ---------- */
  function initRules(inp, wrap) {
    var form = inp.form; if (!form) return;
    var confirm = form.querySelector('input[name="password2"], input[name="confirm"]');
    var user = form.querySelector('input[name="login"]') || form.querySelector('input[name="username"]');
    var box = document.createElement('div'); box.className = 'pw-rules'; box.setAttribute('aria-live', 'polite');
    var min = inp.minLength || 6;
    var rules = [
      {id: 'len', text: 'Не меньше ' + min + ' символов', must: true, test: function (v) { return v.length >= min; }},
      {id: 'long', text: 'Надёжнее от 8 символов', test: function (v) { return v.length >= 8; }}
    ];
    if (user) rules.push({id: 'user', text: 'Не совпадает с логином', test: function (v) { return !!v && v.toLowerCase() !== user.value.trim().toLowerCase(); }});
    if (confirm) rules.push({id: 'same', text: 'Пароли совпадают', must: true, test: function (v) { return !!v && v === confirm.value; }});
    box.innerHTML = '<div class="pw-meter" aria-hidden="true"><i></i><i></i><i></i><i></i></div><ul>' +
      rules.map(function (r) { return '<li data-r="' + r.id + '"><b aria-hidden="true"></b><span>' + r.text + '</span></li>'; }).join('') + '</ul>';
    var host = wrap.closest('label') || wrap;
    host.insertAdjacentElement('afterend', box);
    var meter = box.querySelector('.pw-meter');
    function score(v) {
      if (v.length < min) return v ? 1 : 0;
      var kinds = [/[a-zа-яё]/, /[A-ZА-ЯЁ]/, /\d/, /[^\w\sа-яёА-ЯЁ]/].filter(function (re) { return re.test(v); }).length;
      var s = 2;
      if (v.length >= 8) s = 3;
      if (v.length >= 10 && kinds >= 3) s = 4;
      if (v.length < 8 && kinds >= 3) s = 3;
      return s;
    }
    function update() {
      var v = inp.value, s = score(v);
      meter.dataset.s = s; meter.className = 'pw-meter s' + s;
      rules.forEach(function (r) {
        var li = box.querySelector('[data-r="' + r.id + '"]'), ok = !!v && r.test(v);
        if (r.id === 'same') ok = !!confirm.value && v === confirm.value;
        if (ok && !li.classList.contains('ok')) { li.classList.add('pop'); setTimeout(function () { li.classList.remove('pop'); }, 500); }
        li.classList.toggle('ok', ok);
        li.classList.toggle('bad', !!v && !ok && !!r.must && (r.id !== 'same' || !!confirm.value));
      });
    }
    inp.addEventListener('input', update);
    if (confirm) confirm.addEventListener('input', update);
    if (user) user.addEventListener('input', update);
    update();
  }

  /* ---------- плавающие подписи (Floating Label), свет по рамке (Glow Border), линия от касания (Underline Grow) ---------- */
  function bgOf(el) {                       // первый непрозрачный фон вверх по дереву — им «вырезается» разрыв рамки под подписью
    for (; el && el.nodeType === 1; el = el.parentElement) {
      var c = getComputedStyle(el).backgroundColor;
      if (c && c !== 'transparent' && !/rgba\(.*,\s*0\)$/.test(c)) return c;
    }
    return getComputedStyle(document.body).backgroundColor;
  }
  function paint(label, inp) {
    label.style.setProperty('--fld-in', bgOf(inp));
    label.style.setProperty('--fld-out', bgOf(label.parentElement));
  }
  function initFloating(label) {
    if (label.classList.contains('fld')) return;
    var inp = label.querySelector('input:not([type=hidden]):not([type=checkbox]):not([type=radio]):not([type=file]):not([type=range]):not([type=number]), textarea');
    if (!inp) return;
    var node = null;
    for (var i = 0; i < label.childNodes.length; i++) {
      var c = label.childNodes[i];
      if (c.nodeType === 3 && c.nodeValue.trim()) { node = c; break; }
    }
    if (!node) return;
    var t = document.createElement('span'); t.className = 'fld-t'; t.textContent = node.nodeValue.trim();
    label.removeChild(node);
    label.classList.add('fld');
    if (!inp.placeholder) inp.placeholder = ' ';
    var ring = document.createElement('i'); ring.className = 'fld-ring'; ring.setAttribute('aria-hidden', 'true');
    var ul = document.createElement('i'); ul.className = 'fld-line'; ul.setAttribute('aria-hidden', 'true');
    label.appendChild(t); label.appendChild(ring); label.appendChild(ul);
    paint(label, inp);
    // автозаполнение браузера не всегда снимает :placeholder-shown — следим сами
    function up() { label.classList.toggle('up', !!inp.value); }
    inp.addEventListener('input', function () {
      up(); label.classList.remove('bad');
      var m = label.nextElementSibling; if (m && m.classList.contains('fld-msg')) m.remove();
    });
    inp.addEventListener('animationstart', up); setTimeout(up, 400);
    label.addEventListener('pointerdown', function (e) {
      var r = label.getBoundingClientRect(); label.style.setProperty('--fld-x', Math.max(0, Math.min(r.width, e.clientX - r.left)) + 'px');
    });
    inp.addEventListener('focus', function () {
      if (reduced()) return;
      label.classList.remove('lit'); void label.offsetWidth; label.classList.add('lit');
      setTimeout(function () { label.classList.remove('lit'); }, 1200);
    });
    inp.addEventListener('blur', function () { label.style.removeProperty('--fld-x'); });
  }
  /* ошибка у поля: дрожь, красная рамка, «эхо» и выпадающее сообщение (Shake Input, Red Echo, Message Drop) */
  // доступность (аудит, п. 9): поле помечается aria-invalid, сообщение связано с ним через aria-describedby; правка поля снимает ошибку
  var errN = 0;
  window.fieldError = function (inp, msg) {
    if (!inp) return;
    var label = inp.closest('label.fld'), anchor = label || inp.closest('label') || inp;
    inp.setAttribute('aria-invalid', 'true');
    if (label) {
      label.classList.add('bad');
      if (!reduced()) {
        label.classList.remove('shake'); void label.offsetWidth; label.classList.add('shake');
        for (var i = 0; i < 2; i++) {
          var e = document.createElement('i'); e.className = 'fld-echo'; label.appendChild(e);
          setTimeout(function (x) { x.remove(); }.bind(null, e), 1300);
        }
      }
    }
    var old = anchor.nextElementSibling; if (old && old.classList.contains('fld-msg')) old.remove();
    var ids = (inp.getAttribute('aria-describedby') || '').split(' ').filter(function (x) { return x && x.indexOf('fld-err-') !== 0; });
    if (msg) {
      var m = document.createElement('div'); m.className = 'fld-msg'; m.id = 'fld-err-' + (++errN);
      m.setAttribute('role', 'alert'); m.textContent = msg; anchor.insertAdjacentElement('afterend', m);
      ids.push(m.id);
    }
    if (ids.length) inp.setAttribute('aria-describedby', ids.join(' ')); else inp.removeAttribute('aria-describedby');
    if (!inp._fldClear) {
      inp._fldClear = function () {
        inp.removeAttribute('aria-invalid'); if (label) label.classList.remove('bad');
        var n = anchor.nextElementSibling; if (n && n.classList.contains('fld-msg')) n.remove();
        var rest = (inp.getAttribute('aria-describedby') || '').split(' ').filter(function (x) { return x && x.indexOf('fld-err-') !== 0; });
        if (rest.length) inp.setAttribute('aria-describedby', rest.join(' ')); else inp.removeAttribute('aria-describedby');
      };
      inp.addEventListener('input', inp._fldClear); inp.addEventListener('change', inp._fldClear);
    }
  };
  // проверка браузера (обязательное поле, длина, число) — сообщением у самого поля, а не всплывающей подсказкой браузера
  var firstBad = null;
  document.addEventListener('invalid', function (e) {
    var t = e.target;
    if (!t.matches || !t.matches('input, select, textarea') || t.type === 'hidden' || t.closest('form[novalidate]')) return;
    e.preventDefault();
    window.fieldError(t, t.validationMessage);
    if (!firstBad) { firstBad = t; setTimeout(function () { if (firstBad) firstBad.focus(); firstBad = null; }, 0); }
  }, true);
  // вход не удался: кроме сообщения сверху, «трясётся» и краснеет само поле пароля (или логина)
  function authError() {
    var fl = document.querySelector('.flash.flash-error'), form = document.querySelector('.auth form');
    if (!fl || !form || form.dataset.errShown) return;
    form.dataset.errShown = '1';
    var pw = form.querySelector('input[type=password]'), user = form.querySelector('input[name=username]');
    var target = /парол/i.test(fl.textContent) && pw ? pw : (user || pw);
    if (!target || !target.closest('label.fld')) return;
    setTimeout(function () { window.fieldError(target, ''); target.focus({preventScroll: true}); }, 300);
  }

  /* ---------- автоподгонка высоты (Auto Grow) ---------- */
  function grow(ta) {
    if (!ta.offsetParent || ta.hasAttribute('data-fixed') || ta.readOnly) return;
    var cs = getComputedStyle(ta), border = (parseFloat(cs.borderTopWidth) || 0) + (parseFloat(cs.borderBottomWidth) || 0);
    var max = Math.max(160, window.innerHeight * 0.6);
    ta.style.height = 'auto';
    var h = ta.scrollHeight + border;
    ta.style.height = Math.min(h, max) + 'px';
    ta.style.overflowY = h > max ? 'auto' : 'hidden';
  }
  document.addEventListener('input', function (e) { if (e.target.tagName === 'TEXTAREA') grow(e.target); });
  document.addEventListener('focusin', function (e) { if (e.target.tagName === 'TEXTAREA') grow(e.target); });
  document.addEventListener('toggle', function (e) {
    if (e.target.tagName === 'DETAILS' && e.target.open) e.target.querySelectorAll('textarea').forEach(grow);
  }, true);
  window.addEventListener('resize', function () { document.querySelectorAll('textarea').forEach(grow); });

  /* ---------- запуск и слежение за новой разметкой ---------- */
  var FLOAT = '.auth form label:not(.check), .card.narrow form label:not(.check), form[data-float] label:not(.check)';
  function scan() {
    document.querySelectorAll('input[type=password]:not([data-pw])').forEach(initPassword);
    document.querySelectorAll(FLOAT).forEach(initFloating);
    document.querySelectorAll('textarea:not([data-ag])').forEach(function (ta) { ta.dataset.ag = '1'; if (ta.value) grow(ta); });
    authError();
  }
  var timer = 0;
  function later() { clearTimeout(timer); timer = setTimeout(scan, 60); }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', scan); else scan();
  new MutationObserver(later).observe(document.documentElement, {childList: true, subtree: true});
})();
