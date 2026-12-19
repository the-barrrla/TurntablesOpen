/* Схемы Mermaid в статьях вики, как в Obsidian: блок ```mermaid … ``` становится картинкой.
   Библиотека (static/vendor/mermaid.min.js, 3,6 МБ) грузится только на страницах, где схема есть.
   Цвета берутся из темы сайта и меняются вместе с ней; схемы, появившиеся позже (живое обновление,
   предпросмотр, раздатка на телевизоре), рисуются сами. Безопасность: securityLevel 'strict' —
   без скриптов и щелчков, подписи чистит DOMPurify внутри библиотеки. */
(function () {
  'use strict';
  var SEL = 'pre > code.language-mermaid:not([data-mm])';
  var me = document.currentScript;
  var LIB = me && me.getAttribute('data-lib');
  var loading = null, queue = Promise.resolve(), seq = 0, themeKey = '', scanTimer = 0;
  var drawn = [];                       // {box, src}: перерисовать при смене темы

  function load() {
    if (window.mermaid) return Promise.resolve(window.mermaid);
    if (!loading) loading = new Promise(function (ok, fail) {
      var s = document.createElement('script');
      s.src = LIB; s.async = true;
      s.onload = function () { window.mermaid ? ok(window.mermaid) : fail(new Error('нет mermaid')); };
      s.onerror = function () { loading = null; fail(new Error('библиотека схем не загрузилась')); };
      document.head.appendChild(s);
    });
    return loading;
  }

  /* цвет из переменной темы → #rrggbb (Mermaid не понимает color-mix и oklch); полупрозрачный — поверх фона */
  var probe, cv, cx;
  function hex(name, under) {
    if (!probe) {
      probe = document.createElement('span'); probe.style.display = 'none'; document.body.appendChild(probe);
      cv = document.createElement('canvas'); cv.width = cv.height = 1;
      cx = cv.getContext('2d', {willReadFrequently: true});
    }
    probe.style.color = 'var(' + name + ')';
    var c = getComputedStyle(probe).color;
    cx.globalCompositeOperation = 'copy';
    cx.fillStyle = under || '#808080'; cx.fillRect(0, 0, 1, 1);
    cx.globalCompositeOperation = 'source-over';
    cx.fillStyle = c; cx.fillRect(0, 0, 1, 1);
    var d = cx.getImageData(0, 0, 1, 1).data;
    return '#' + [d[0], d[1], d[2]].map(function (v) { return (v < 16 ? '0' : '') + v.toString(16); }).join('');
  }
  function mix(a, b, t) {               // a → b на долю t
    var p = function (h, i) { return parseInt(h.substr(1 + i * 2, 2), 16); };
    return '#' + [0, 1, 2].map(function (i) {
      var v = Math.round(p(a, i) + (p(b, i) - p(a, i)) * t); return (v < 16 ? '0' : '') + v.toString(16);
    }).join('');
  }
  function dark(h) {
    var p = function (i) { return parseInt(h.substr(1 + i * 2, 2), 16) / 255; };
    return 0.2126 * p(0) + 0.7152 * p(1) + 0.0722 * p(2) < 0.45;
  }

  function theme() {
    var bg = hex('--bg', '#808080'), panel = hex('--panel', bg), text = hex('--text', bg), muted = hex('--muted', bg);
    var accent = hex('--accent', bg), border = hex('--border', bg), warn = hex('--warn', bg);
    var soft = mix(panel, accent, 0.16), font = getComputedStyle(document.body).fontFamily;
    return {
      darkMode: dark(bg), background: bg, fontFamily: font, fontSize: '15px',
      primaryColor: soft, primaryTextColor: text, primaryBorderColor: accent,
      secondaryColor: mix(panel, hex('--blue', bg), 0.18), secondaryTextColor: text, secondaryBorderColor: border,
      tertiaryColor: panel, tertiaryTextColor: text, tertiaryBorderColor: border,
      mainBkg: soft, nodeBorder: accent, nodeTextColor: text, textColor: text, titleColor: text,
      lineColor: muted, defaultLinkColor: muted, edgeLabelBackground: bg,
      clusterBkg: mix(bg, panel, 0.6), clusterBorder: border,
      noteBkgColor: mix(panel, warn, 0.18), noteTextColor: text, noteBorderColor: warn,
      actorBkg: soft, actorBorder: accent, actorTextColor: text, actorLineColor: muted,
      signalColor: text, signalTextColor: text, labelBoxBkgColor: panel, labelBoxBorderColor: border,
      labelTextColor: text, loopTextColor: text, activationBkgColor: panel, activationBorderColor: accent,
      sequenceNumberColor: bg, errorBkgColor: panel, errorTextColor: text
    };
  }

  function setup(m) {
    var t = theme(), key = JSON.stringify(t);
    if (key === themeKey) return false;
    themeKey = key;
    m.initialize({startOnLoad: false, securityLevel: 'strict', theme: 'base', themeVariables: t, fontFamily: t.fontFamily,
                  suppressErrorRendering: true, flowchart: {curve: 'basis'}});
    return true;
  }

  function draw(m, item) {
    var id = 'mm-' + (++seq);
    return m.render(id, item.src).then(function (r) {
      item.box.innerHTML = r.svg;
      item.box.classList.remove('is-bad');
    }, function (e) {
      var old = document.getElementById('d' + id); if (old) old.remove();
      item.box.classList.add('is-bad');
      item.box.textContent = '';
      var p = document.createElement('p'); p.className = 'md-mermaid-err';
      p.textContent = 'Схема не разобрана: ' + String((e && e.message) || e).split('\n')[0].slice(0, 200);
      var pre = document.createElement('pre'); pre.textContent = item.src;
      item.box.appendChild(p); item.box.appendChild(pre);
    });
  }

  function scan() {
    scanTimer = 0;
    var codes = document.querySelectorAll(SEL);
    if (!codes.length || !LIB) return;
    var items = [];
    codes.forEach(function (code) {
      code.setAttribute('data-mm', '1');
      var pre = code.parentNode, box = document.createElement('div');
      box.className = 'md-mermaid';
      box.setAttribute('aria-busy', 'true');
      pre.parentNode.insertBefore(box, pre);
      pre.classList.add('md-mermaid-src');
      var item = {box: box, src: code.textContent, pre: pre};
      drawn.push(item); items.push(item);
    });
    queue = queue.then(load).then(function (m) {
      setup(m);
      return items.reduce(function (p, it) { return p.then(function () { return draw(m, it); }); }, Promise.resolve());
    }).catch(function (e) {
      items.forEach(function (it) {     // библиотека не загрузилась — показываем текст схемы как был
        it.box.remove(); it.box = null;
        it.pre.classList.remove('md-mermaid-src');
      });
      drawn = drawn.filter(function (it) { return it.box; });
      if (window.console) console.warn('Mermaid:', e);
    }).then(function () { items.forEach(function (it) { if (it.box) it.box.removeAttribute('aria-busy'); }); });
  }

  function retheme() {
    if (!window.mermaid || !drawn.length) return;
    queue = queue.then(function () {
      drawn = drawn.filter(function (it) { return it.box && it.box.isConnected; });
      if (!setup(window.mermaid)) return;
      return drawn.reduce(function (p, it) { return p.then(function () { return draw(window.mermaid, it); }); }, Promise.resolve());
    });
  }

  function start() {
    scan();
    new MutationObserver(function (list) {
      for (var i = 0; i < list.length; i++) {
        if (list[i].addedNodes.length) { if (!scanTimer) scanTimer = setTimeout(scan, 120); return; }
      }
    }).observe(document.body, {childList: true, subtree: true});
    var t = 0;
    new MutationObserver(function () { clearTimeout(t); t = setTimeout(retheme, 250); })
      .observe(document.documentElement, {attributes: true, attributeFilter: ['data-theme', 'data-theme-base', 'data-style', 'style', 'class']});
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start); else start();
})();
