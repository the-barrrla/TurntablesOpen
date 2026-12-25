/* Движок финальных анимаций добивания.
   FX.finish(строка, удар, {tier, recipe, onDone}) копирует строку боя в контейнер поверх страницы, настоящую строку прячет и проигрывает рецепт
   из FX.FINALS[имя]. Рецепт получает контекст c: c.tier (0 добит, 1 сильно, 2 разнесён), c.len (длина в секундах: ≈ 3,6 / 7 / 11, потолок 12),
   кирпичики — срезы (piece + polygon), осколки (shards), растворение (dissolve), частицы (spray), вспышки (flash), кольца (ring), дрожь списка (shakeList).
   Для устройств без Web Animations — прежний запасной финал «когти» (fx-final.js); при «уменьшении движения» — короткое затухание.
   Новая версия (по умолчанию) рисует частицы на canvas и добавляет момент удара и «последний вздох»; FX.finishPick = 'old' — прежняя. */
(function () {
  'use strict';
  var FX = window.FX;
  if (!FX || !FX.h || !FX.h.ms || typeof Element === 'undefined' || !Element.prototype.animate) return;
  var doc = document, H = FX.h, LEN = [6, 6, 6], CAP = 12, uid = 0;      // одна длина финала: 6 секунд (степени «добит / сильно / разнесён» убраны)
  FX.FINALS = FX.FINALS || {};
  function S(sec) { return H.ms(sec * 1000); }
  function r(a, b) { return a + Math.random() * (b - a); }
  function pick(a) { return a[Math.floor(Math.random() * a.length)]; }
  function polyCss(poly) { return 'polygon(' + poly.map(function (p) { return p[0].toFixed(1) + 'px ' + p[1].toFixed(1) + 'px'; }).join(',') + ')'; }
  function centroid(poly) {
    var x = 0, y = 0;
    poly.forEach(function (p) { x += p[0]; y += p[1]; });
    return [x / poly.length, y / poly.length];
  }
  // делит выпуклый многоугольник прямой a-b на две части (слева и справа)
  function splitConvex(poly, a, b) {
    var L = [], R = [], n = poly.length, i;
    function side(p) { return (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0]); }
    for (i = 0; i < n; i++) {
      var p = poly[i], q = poly[(i + 1) % n], sp = side(p), sq = side(q);
      if (sp >= 0) L.push(p);
      if (sp <= 0) R.push(p);
      if ((sp > 0 && sq < 0) || (sp < 0 && sq > 0)) { var t = sp / (sp - sq), x = [p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t]; L.push(x); R.push(x); }
    }
    return [L, R];
  }
  function area(poly) {
    var s = 0, i;
    for (i = 0; i < poly.length; i++) { var p = poly[i], q = poly[(i + 1) % poly.length]; s += p[0] * q[1] - q[0] * p[1]; }
    return Math.abs(s / 2);
  }
  var STRIP = /^(data-fx|data-arrive)/;
  function scrub(node) {                          // у копии не должно быть меток анимаций и отправки форм
    [node].concat([].slice.call(node.querySelectorAll('*'))).forEach(function (n) {
      [].slice.call(n.attributes).forEach(function (a) { if (STRIP.test(a.name) || a.name === 'id' || a.name === 'name' || (a.name === 'href' && n.localName !== 'use')) n.removeAttribute(a.name); });      // у <use> href — сам рисунок значка
    });
    node.classList.remove('dying', 'fallen', 'fx-gone', 'current');
    return node;
  }

  /* ---------- контекст рецепта ---------- */
  function Ctx(el, hit, tier) {
    var rect = el.getBoundingClientRect(), pin = pinned(el), sx = pin ? 0 : window.pageXOffset || 0, sy = pin ? 0 : window.pageYOffset || 0;
    this.el = el; this.hit = hit || {}; this.tier = tier; this.len = Math.min(CAP, LEN[tier]); this.w = rect.width; this.h = rect.height;
    this.z = FX.finZoom(el);                   // крупность частиц, колец и росчерков: на телевизоре экран смотрят издали — крупнее
    this.timers = []; this.anims = []; this.raf = [];
    var box = this.box = doc.createElement('div'), clipL = 0, clipR = 0, anc = el.parentElement;
    box.className = 'fxf'; box.setAttribute('aria-hidden', 'true');
    while (anc && anc !== doc.body && !/(auto|scroll|hidden)/.test(getComputedStyle(anc).overflowX)) anc = anc.parentElement;
    if (anc && anc !== doc.body) { var ar = anc.getBoundingClientRect(); clipL = Math.max(0, ar.left - rect.left); clipR = Math.max(0, rect.right - ar.right); }
    if (clipL > 1 || clipR > 1) {              // строка шире видимой таблицы (телефон): обрезаем по бокам, иначе копия вылезет за экран
      var root = this.root = doc.createElement('div');
      root.className = 'fxf-clip';
      root.style.cssText = 'left:' + (rect.left + sx + clipL) + 'px;top:' + (rect.top + sy) + 'px;width:' + Math.max(0, rect.width - clipL - clipR) + 'px;height:' + rect.height + 'px';
      box.style.cssText = 'left:' + (-clipL) + 'px;top:0;width:' + rect.width + 'px;height:' + rect.height + 'px';
      root.appendChild(box); doc.body.appendChild(root);
    } else {                                   // иначе — обрезка по ширине окна: разлетевшиеся куски не уводят страницу вбок (телефон)
      var vw = doc.documentElement.clientWidth || window.innerWidth, wide = this.root = doc.createElement('div');
      wide.className = 'fxf-clip';
      wide.style.cssText = 'left:' + sx + 'px;top:' + (rect.top + sy) + 'px;width:' + vw + 'px;height:' + rect.height + 'px';
      box.style.cssText = 'left:' + rect.left + 'px;top:0;width:' + rect.width + 'px;height:' + rect.height + 'px';
      wide.appendChild(box); doc.body.appendChild(wide);
    }
    this.follow(rect, pin);
    this.proto = this.makeProto(el, rect);
  }
  // строка внутри «липкого» или закреплённого блока (сцена лаборатории): при прокрутке она стоит на экране, а не едет со страницей
  function pinned(el) {
    for (var n = el.parentElement; n && n !== doc.body; n = n.parentElement) if (/^(sticky|fixed)$/.test(getComputedStyle(n).position)) return true;
    return false;
  }
  // сцена каждый кадр стоит на своей строке: пока она идёт, страница выше может вырасти (упал ещё один враг, пришло обновление).
  // pin — строка в закреплённом блоке: сцена закреплена по экрану; иначе едет вместе со страницей, и при прокрутке догонять строку не нужно
  var STILL = 'matrix(1, 0, 0, 1, 0, 0)';       // так браузер называет список, который уже оттрясся
  Ctx.prototype.follow = function (r0, pin) {
    var self = this, root = this.root, key = this.el.getAttribute('data-fx-key'), x0 = r0.left + (pin ? 0 : window.pageXOffset || 0), y0 = r0.top + (pin ? 0 : window.pageYOffset || 0);
    if (pin) root.style.position = 'fixed';
    function row() {                            // обновление страницы могло заменить строку новой — с той же меткой
      if (self.el.isConnected || !key) return self.el;
      return [].slice.call(doc.querySelectorAll('[data-fx-key]')).filter(function (n) { return n.getAttribute('data-fx-key') === key && n.offsetWidth; })[0] || self.el;
    }
    (function tick() {
      var el = row(), list = el.closest('table, ol, ul'), shake = list && getComputedStyle(list).transform;
      if (el.isConnected && el.offsetWidth && (!shake || shake === 'none' || shake === STILL)) {      // список трясётся от удара (shakeList) — это не сдвиг, сцену за ним не ведём
        var r = el.getBoundingClientRect(), dx = r.left + (pin ? 0 : window.pageXOffset || 0) - x0, dy = r.top + (pin ? 0 : window.pageYOffset || 0) - y0;
        root.style.transform = Math.abs(dx) > .5 || Math.abs(dy) > .5 ? 'translate(' + dx.toFixed(1) + 'px,' + dy.toFixed(1) + 'px)' : '';
      }
      self._follow = requestAnimationFrame(tick);
    })();
  };
  Ctx.prototype.makeProto = function (el, rect) {
    var wrap, cl = scrub(el.cloneNode(true)), i;
    if (el.tagName === 'TR') {
      var tb = el.closest('table'), cg = doc.createElement('colgroup'), tbody = doc.createElement('tbody');
      wrap = doc.createElement('table'); wrap.className = tb ? tb.className : '';
      wrap.style.cssText = 'table-layout:fixed;border-collapse:collapse;margin:0;width:' + rect.width + 'px';
      for (i = 0; i < el.cells.length; i++) { var col = doc.createElement('col'); col.style.width = el.cells[i].getBoundingClientRect().width + 'px'; cg.appendChild(col); }
      wrap.appendChild(cg); tbody.appendChild(cl); wrap.appendChild(tbody);
    } else {
      var par = el.parentElement;
      wrap = doc.createElement(par ? par.tagName : 'ul'); wrap.className = par ? par.className : '';
      wrap.style.cssText = 'margin:0;padding:0;list-style:none;display:block;width:' + rect.width + 'px';
      // свои переменные списка (на ТВ — размер строк боя --cb-zoom): без них копия строки мельче настоящей
      if (par) for (i = 0; i < par.style.length; i++) if (par.style[i].indexOf('--') === 0) wrap.style.setProperty(par.style[i], par.style.getPropertyValue(par.style[i]));
      cl.style.width = rect.width + 'px'; cl.style.margin = '0';
      wrap.appendChild(cl);
    }
    wrap.classList.add('fxf-wrap');
    return wrap;
  };
  FX.FinCtx = Ctx;                              // те же частицы рисуют и обычные удары (static/fx-strike.js)
  Ctx.prototype.by = function (a, b, c) { return [a, b, c][this.tier]; };
  Ctx.prototype.anim = function (node, frames, o) {
    o = o || {};
    var a = node.animate(frames, {duration: Math.max(1, S(o.dur || 1)), delay: S(o.delay || 0), easing: o.ease || 'ease-out', fill: 'both', iterations: o.iter || 1});
    this.anims.push(a);
    if (this.next && node._c && !node._crumbed) this.crumbs(node, frames, o);
    return a;
  };
  // новая версия: кусок строки, который отламывается и падает, в момент отрыва сыплет крошкой и пылью
  var FALL = /translate\(\s*(-?[\d.]+)px\s*,\s*(-?[\d.]+)px/;
  Ctx.prototype.crumbs = function (node, frames, o) {
    var last = frames[frames.length - 1] || {}, m = FALL.exec(last.transform || ''), dy = m ? +m[2] : 0, c = node._c, at = (o.delay || 0) + (o.dur || 1) * .16, i;
    if (last.opacity !== 0 || dy < 30) return;
    node._crumbed = true;
    var acc = this.acc, pal = acc === ACC.shatter || acc === ACC.glass ? [['rgba(240,250,255,.95)', 'rgba(170,220,255,.9)'], '215,238,255', true]
      : acc === ACC.ash || acc === ACC.explode || acc === ACC.crater ? [['rgba(50,36,28,.95)', 'rgba(255,150,60,.95)', 'rgba(90,70,58,.95)'], '70,62,58', false]
      : [['rgba(205,195,178,.95)', 'rgba(140,130,118,.95)', 'rgba(90,82,74,.95)'], '190,180,165', false];
    for (i = 0; i < 4; i++) this.add({shape: 'rect', x: c[0] + r(-14, 14), y: c[1] + r(-6, 6), vx: r(-90, 90), vy: r(-120, 10), k: 1.2, g: 900, s: r(1.6, 3.4),
      spinV: r(-14, 14), life: r(.7, 1.2), wait: at, color: pick(pal[0]), add: pal[2]});
    this.add({shape: 'smoke', x: c[0], y: c[1] + 6, vx: r(-20, 20), vy: r(-30, -8), s: r(10, 18), grow: 22, k: .8, life: r(.8, 1.2), wait: at, rgb: pal[1], a: .26});
  };
  Ctx.prototype.later = function (sec, fn) { this.timers.push(setTimeout(fn, S(sec))); };
  Ctx.prototype.node = function (cls, css, parent) {
    var n = doc.createElement('div'); n.className = cls; if (css) n.style.cssText = css;
    (parent || this.box).appendChild(n);
    if (this.next && cls === 'fxd-flame') this.flame(parseFloat(n.style.left) || 0, parseFloat(n.style.top) || 0, parseFloat(n.style.getPropertyValue('--s')) || 20);
    return n;
  };
  // кусок копии строки; poly — многоугольник в пикселях строки (без него — вся строка)
  Ctx.prototype.piece = function (poly, o) {
    o = o || {};
    var d = doc.createElement('div'), c = poly ? centroid(poly) : [this.w / 2, this.h / 2];
    d.className = 'fxf-piece'; d.appendChild(this.proto.cloneNode(true));
    if (poly) d.style.clipPath = polyCss(poly);
    d.style.transformOrigin = c[0].toFixed(1) + 'px ' + c[1].toFixed(1) + 'px';
    d._c = c;
    (o.parent || this.box).appendChild(d);
    return d;
  };
  Ctx.prototype.rect = function () { return [[0, 0], [this.w, 0], [this.w, this.h], [0, this.h]]; };
  // режет строку прямыми (каждая — [[x1,y1],[x2,y2]]) на куски-многоугольники
  Ctx.prototype.cut = function (lines) {
    var polys = [this.rect()];
    lines.forEach(function (ln) {
      var next = [];
      polys.forEach(function (p) { var sp = splitConvex(p, ln[0], ln[1]); sp.forEach(function (q) { if (q.length >= 3 && area(q) > 20) next.push(q); }); });
      polys = next;
    });
    return polys;
  };
  // косые полосы (когти): n полос с наклоном slant пикселей
  Ctx.prototype.bands = function (n, slant) {
    var w = this.w, h = this.h, out = [], i;
    function line(i) { var x = w * i / n; return [x + slant, x - slant]; }
    for (i = 0; i < n; i++) {
      var a = i === 0 ? [-w, -w] : line(i), b = i === n - 1 ? [w * 3, w * 3] : line(i + 1);
      out.push([[a[0], 0], [b[0], 0], [b[1], h], [a[1], h]]);
    }
    return out.map(function (p) { return p.map(function (q) { return [Math.max(-50, Math.min(w + 50, q[0])), q[1]]; }); });
  };
  // осколки: сетка cols×rows с дрожащими узлами, каждая ячейка — два треугольника
  Ctx.prototype.shards = function (cols, rows) {
    var w = this.w, h = this.h, g = [], i, j, out = [];
    for (j = 0; j <= rows; j++) { g[j] = []; for (i = 0; i <= cols; i++) g[j][i] = [w * i / cols + (i && i < cols ? r(-w / cols * .35, w / cols * .35) : 0), h * j / rows + (j && j < rows ? r(-h / rows * .3, h / rows * .3) : 0)]; }
    for (j = 0; j < rows; j++) for (i = 0; i < cols; i++) {
      var a = g[j][i], b = g[j][i + 1], c = g[j + 1][i + 1], d = g[j + 1][i];
      if (Math.random() < .5) { out.push([a, b, c]); out.push([a, c, d]); } else { out.push([a, b, d]); out.push([b, c, d]); }
    }
    return out;
  };
  // вспышка поверх строки
  Ctx.prototype.flash = function (color, peak, delay, dur, grow) {
    var n = this.node('fxf-flash', 'background:' + color + ';' + (grow ? 'inset:' + (-grow) + 'px;border-radius:var(--fx-round, 12px)' : ''));
    this.anim(n, [{opacity: 0}, {opacity: peak, offset: .15}, {opacity: 0}], {delay: delay, dur: dur});
    return n;
  };
  Ctx.prototype.ring = function (x, y, size, color, delay, dur) {
    if (size <= this.w * .4) size *= this.z || 1;                                 // большое кольцо считается от ширины строки
    var n = this.node('fxf-ring', 'left:' + x + 'px;top:' + y + 'px;width:' + size + 'px;height:' + size + 'px;border-color:' + color + ';color:' + color);
    this.anim(n, [{opacity: .9, transform: 'translate(-50%,-50%) scale(.1)'}, {opacity: 0, transform: 'translate(-50%,-50%) scale(1)'}], {delay: delay, dur: dur || .7});
    return n;
  };
  // частицы: n штук из точки (x,y), o: color, size, dist, gravity, dur, delay, up (летят вверх), shape ('round' | 'rect' | 'flake')
  Ctx.prototype.spray = function (x, y, n, o) {
    o = o || {};
    if (this.next) return this.spray2(x, y, n, o);
    var i;
    for (i = 0; i < n; i++) {
      var z = this.z || 1, s = (o.size || 5) * z * r(.6, 1.4), a = o.a0 != null ? r(o.a0, o.a1) : o.up ? r(-2.4, -.7) : r(0, Math.PI * 2), d = (o.dist || 60) * (1 + (z - 1) * .5) * r(.4, 1), dx = Math.cos(a) * d, dy = Math.sin(a) * d, g = (o.gravity || 0) * (1 + (z - 1) * .5) * r(.7, 1.2);
      var p = this.node('fxf-bit ' + (o.shape || 'round'), 'left:' + (x + r(-(o.spread || 0), o.spread || 0)).toFixed(1) + 'px;top:' + y.toFixed(1) + 'px;width:' + s.toFixed(1) + 'px;height:' + (o.shape === 'rect' ? s * 1.8 : s).toFixed(1) + 'px;background:' + (Array.isArray(o.color) ? pick(o.color) : o.color || '#fff') +
        (o.glow ? ';box-shadow:0 0 6px ' + (Array.isArray(o.color) ? o.color[0] : o.color) : ''));
      var rot = r(-360, 360);
      this.anim(p, [{opacity: 0, transform: 'translate(0,0) rotate(0) scale(.5)'}, {opacity: 1, offset: .12}, {opacity: 1, offset: .65, transform: 'translate(' + dx * .8 + 'px,' + (dy * .8 + g * .25) + 'px) rotate(' + rot * .6 + 'deg) scale(1)'},
        {opacity: 0, transform: 'translate(' + dx + 'px,' + (dy + g) + 'px) rotate(' + rot + 'deg) scale(.7)'}], {delay: (o.delay || 0) + r(0, o.jitter || 0), dur: (o.dur || 1.2) * r(.8, 1.2)});
    }
  };
  // дрожь всего списка рядом (соседние строки): ступень «круче»
  Ctx.prototype.shakeList = function (amp, dur, delay) {
    var list = this.el.closest('table, ol, ul');
    if (!list || H.reduced()) return;
    var f = [], i, n = Math.max(4, Math.round(dur * 14));
    for (i = 0; i < n; i++) f.push({transform: 'translate(' + r(-amp, amp).toFixed(1) + 'px,' + r(-amp * .5, amp * .5).toFixed(1) + 'px)'});
    f.push({transform: 'none'});
    this.anim(list, f, {delay: delay || 0, dur: dur, ease: 'linear'});
  };
  Ctx.prototype.sound = function (kind) { H.sound(kind, false, ['light', 'normal', 'heavy'][this.tier]); };
  Ctx.prototype.svg = function () {
    var s = doc.createElementNS('http://www.w3.org/2000/svg', 'svg');
    s.setAttribute('class', 'fxf-svg'); s.setAttribute('width', this.w); s.setAttribute('height', this.h); s.setAttribute('viewBox', '0 0 ' + this.w + ' ' + this.h);
    this.box.appendChild(s);
    return s;
  };
  Ctx.prototype.stroke = function (svg, d, color, width, delay, dur, hold) {       // линия, которая прочерчивается и держится hold секунд
    if (this.boost) width = Math.max(+width * 1.4, 2.6);                          // прежние сценарии в новой версии: росчерки толще и со следом
    var thin = +width; width = thin * (this.z || 1);
    var p = doc.createElementNS('http://www.w3.org/2000/svg', 'path');
    p.setAttribute('d', d); p.setAttribute('pathLength', '1'); p.setAttribute('fill', 'none'); p.setAttribute('stroke', color); p.setAttribute('stroke-width', width);
    p.setAttribute('stroke-linecap', 'round'); p.setAttribute('stroke-dasharray', '1 1'); svg.appendChild(p);
    var m = this.boost && /^M\s*(-?[\d.]+)[\s,]+(-?[\d.]+)\s*L\s*(-?[\d.]+)[\s,]+(-?[\d.]+)\s*$/.exec(d);     // прямой росчерк: поверх — светящийся след клинка
    if (m) this.swipe(+m[1], +m[2], +m[3], +m[4], color, thin, delay, dur);      // след увеличит сам add()
    this.anim(p, [{strokeDashoffset: 1, opacity: 0}, {strokeDashoffset: 1, opacity: 1, offset: .01}, {strokeDashoffset: 0, opacity: 1, offset: dur / (dur + hold)}, {strokeDashoffset: 0, opacity: 0}], {delay: delay, dur: dur + hold, ease: 'linear'});
    return p;
  };
  // растворение с горящей кромкой (SVG-фильтр): возвращает {apply(узел), run(сек, onFrame)}; нет поддержки — null
  Ctx.prototype.dissolve = function (fire, char) {
    if (!window.SVGFEFuncAElement || H.reduced()) return null;
    var id = 'fxfd' + (++uid), ns = 'http://www.w3.org/2000/svg', holder = doc.createElementNS(ns, 'svg');
    holder.setAttribute('width', 0); holder.setAttribute('height', 0); holder.style.cssText = 'position:absolute;left:0;top:0';
    holder.innerHTML = '<filter id="' + id + '" x="-6%" y="-30%" width="112%" height="160%" color-interpolation-filters="sRGB"><feTurbulence type="fractalNoise" baseFrequency=".045 .07" numOctaves="2" seed="' + Math.floor(r(1, 99)) + '" result="t"/>' +
      '<feColorMatrix in="t" type="matrix" values="0 0 0 0 0  0 0 0 0 0  0 0 0 0 0  1 0 0 0 0" result="n"/>' +
      ['a', 'b', 'c'].map(function (k) { return '<feComponentTransfer in="n" result="m' + k + '"><feFuncA id="' + id + k + '" type="linear" slope="14" intercept="0"/></feComponentTransfer>'; }).join('') +
      '<feComposite in="ma" in2="mb" operator="out" result="fireB"/><feComposite in="mb" in2="mc" operator="out" result="charB"/>' +
      '<feFlood flood-color="' + fire + '" result="ff"/><feComposite in="ff" in2="fireB" operator="in" result="fireC"/><feComposite in="fireC" in2="SourceAlpha" operator="in" result="fireS"/>' +
      '<feFlood flood-color="' + char + '" result="fc"/><feComposite in="fc" in2="charB" operator="in" result="charC"/><feComposite in="charC" in2="SourceAlpha" operator="in" result="charS"/>' +
      '<feComposite in="SourceGraphic" in2="mc" operator="in" result="body"/><feMerge><feMergeNode in="body"/><feMergeNode in="charS"/><feMergeNode in="fireS"/></feMerge></filter>';
    this.box.appendChild(holder);
    var fa = holder.querySelector('#' + id + 'a'), fb = holder.querySelector('#' + id + 'b'), fcc = holder.querySelector('#' + id + 'c'), self = this;
    function set(p) {                                 // p 0..1: порог шума растёт, кромка огня идёт впереди
      var th = -.05 + p * 1.1, w = .09;
      fa.setAttribute('intercept', -14 * th); fb.setAttribute('intercept', -14 * (th + w)); fcc.setAttribute('intercept', -14 * (th + 2 * w));
    }
    set(0);
    return {
      apply: function (node) { node.style.filter = 'url(#' + id + ')'; },
      run: function (sec, delay, onFrame) {
        var t0 = null, total = S(sec), wait = S(delay), stop = false;
        function frame(now) {
          if (stop) return;
          if (t0 === null) t0 = now + wait;
          var p = Math.max(0, Math.min(1, (now - t0) / total));
          set(p); if (onFrame) onFrame(p);
          if (p < 1) { var id2 = requestAnimationFrame(frame); self.raf.push(id2); }
        }
        var id1 = requestAnimationFrame(frame); self.raf.push(id1);
        return function () { stop = true; };
      }
    };
  };
  Ctx.prototype.destroy = function () {
    this.timers.forEach(clearTimeout); this.raf.forEach(cancelAnimationFrame); if (this._cvRaf) cancelAnimationFrame(this._cvRaf); if (this._follow) cancelAnimationFrame(this._follow);
    (this.extra || []).forEach(function (n) { if (n.parentNode) n.parentNode.removeChild(n); });
    this.anims.forEach(function (a) { try { a.cancel(); } catch (e) { /* уже снято */ } });
    if (this.root.parentNode) this.root.parentNode.removeChild(this.root);
  };

  /* ---------- новая версия (по умолчанию): частицы на canvas, след клинка, момент удара, последний вздох ----------
     Рецепты не меняются: в новой версии c.spray рисует частицы на общем canvas с тяжестью, вращением и светящимися хвостами,
     прямые росчерки c.stroke получают светящийся след, перед рецептом — момент удара, в конце — дымок «последнего вздоха».
     Лаборатория может включить прежнюю версию: FX.finishPick = 'old'. */
  FX.finishPick = FX.finishPick || null;
  FX.finishVersion = function () { return FX.finishPick === 'old' ? 'old' : 'new'; };
  var PAD = {l: 90, r: 90, t: 170, b: 190};
  // Размер финала. Форма эффекта (где режет, куда падают куски) берётся от строки, а частицы, кольца и толщина линий заданы в пикселях.
  // Телевизор смотрят с дивана, поэтому там мелочь (искры, капли, малые кольца, толщина линий) крупнее в FX.FIN_TV раз. Крупное — ударная волна,
  // клубы взрыва, поток дыхания — уже рассчитано от строки: его не увеличиваем, иначе оно закрывает соседние строки (grown ниже).
  FX.FIN_TV = 1.8;
  FX.finZoom = function (el) { return el && el.closest && el.closest('.tv-body') ? FX.FIN_TV : 1; };
  // цвет удара: [основной, искры] — свой у записи (acc), иначе по семейству финала, без семейства — по типу урона
  var ACC = {
    claws: ['#ff4a3a', '#ffd0c0'], cut: ['#dfe9ff', '#ffffff'], chop: ['#dfe9ff', '#ffd9a8'], strips: ['#ff6a4a', '#ffe0d0'], pierce: ['#dfe9ff', '#ffffff'], impale: ['#dfe9ff', '#ffffff'],
    rubble: ['#e0c89a', '#fff3d0'], squash: ['#e0c89a', '#fff3d0'], launch: ['#ffe9a0', '#ffffff'], pixels: ['#9fffc0', '#ffffff'], glass: ['#cfe6ff', '#ffffff'],
    bite: ['#ff4a3a', '#ffd0c0'], squeeze: ['#ff4a3a', '#ffd0c0'], drag: ['#7ad0c0', '#e0fff8'], bleed: ['#d0262d', '#ffb0a0'],
    ash: ['#ff8a2a', '#ffd27a'], explode: ['#ff7a1a', '#ffe08a'], crater: ['#ff6a1a', '#ffd27a'], holes: ['#b46cff', '#f0e2ff'],
    charred: ['#7fc8ff', '#ffffff'], storm: ['#7fc8ff', '#ffffff'], blast: ['#cfe0ff', '#ffffff'], melt: ['#b6e63a', '#eaffb0'], wilt: ['#7bc96f', '#d8ffb0'],
    wither: ['#b378e8', '#e6d2ff'], radiate: ['#ffe48a', '#fffbe0'], implode: ['#c58bff', '#f0e2ff'], crt: ['#ff7ad9', '#7affff'], hush: ['#b8b8c8', '#ffffff'],
    flense: ['#ff4a34', '#ffd9c4'], twin: ['#ffcf74', '#e6eeff'], buckshot: ['#ffb45a', '#fff0d0'],
    sink: ['#8ab0ff', '#e0ecff'], rainbow: ['#ffffff', '#ffe0ff'], shatter: ['#9fe3ff', '#ffffff']
  };
  var BYTYPE = {fire: 'ash', cold: 'shatter', lightning: 'charred', thunder: 'blast', acid: 'melt', poison: 'wilt', necrotic: 'wither', radiant: 'radiate',
    force: 'implode', psychic: 'crt', slash: 'cut', pierce: 'pierce', bludg: 'squash'};
  function accentOf(recipe, hit) {
    var f = recipe && recipe.fam, own = recipe && recipe.opts && recipe.opts.acc;
    if (own) return own;
    if (!f || !ACC[f]) f = BYTYPE[(hit && hit.t && hit.t[0]) || ''] || 'claws';
    return ACC[f];
  }
  // общий canvas финала: больше строки (частицы летят за её края), координаты — в пикселях строки
  Ctx.prototype.cv = function () {
    if (this._cv) return this._cv;
    // запас вокруг строки — не дальше краёв экрана и конца страницы, иначе на телефоне появится прокрутка вбок
    var self = this, rc = this.el.getBoundingClientRect(), de = doc.documentElement, sy = window.pageYOffset || 0;
    var z = this.z || 1, pl = Math.max(0, Math.min(PAD.l * z, rc.left)), pr = Math.max(0, Math.min(PAD.r * z, de.clientWidth - rc.right)), pt = Math.max(0, Math.min(PAD.t * z, rc.top + sy));
    var pb = Math.max(0, Math.min(PAD.b * z, de.scrollHeight - (rc.bottom + sy)));
    if (this.pad) {                               // обычный удар: canvas чуть больше карточки, а не на весь экран
      pl = Math.max(0, Math.min(this.pad.l, rc.left)); pr = Math.max(0, Math.min(this.pad.r, de.clientWidth - rc.right)); pt = Math.max(0, Math.min(this.pad.t, rc.top + sy)); pb = Math.max(0, Math.min(this.pad.b, de.scrollHeight - (rc.bottom + sy)));
    } else if (z !== 1) { pl = Math.max(0, rc.left); pr = Math.max(0, de.clientWidth - rc.right); }      // на телевизоре — до краёв экрана: у волны и пламени не срезаны бока
    var cv = doc.createElement('canvas'), dpr = Math.min(window.devicePixelRatio || 1, 2), W = this.w + pl + pr, HH = this.h + pt + pb;
    cv.className = 'fxf-cv'; cv.width = Math.round(W * dpr); cv.height = Math.round(HH * dpr);
    cv.style.cssText = 'left:' + (-pl) + 'px;top:' + (-pt) + 'px;width:' + W + 'px;height:' + HH + 'px';
    this.box.appendChild(cv);
    var g = cv.getContext('2d'), st = this._cv = {parts: [], t: 0}, last = performance.now();
    function step(dt) {
      st.t += dt;
      st.parts.forEach(function (p) {
        if (p.wait > 0) { p.wait -= dt; return; }
        p.age += dt;
        if (p.upd) { p.upd(p, dt); return; }                 // своё движение (затягивание в точку и т. п.)
        if (p.k) { var e = Math.exp(-p.k * dt); p.vx *= e; p.vy *= e; }
        p.vy += (p.g || 0) * dt;
        p.x += (p.vx + (p.wob ? Math.sin(p.age * 5 + p.ph) * p.wob : 0)) * dt; p.y += p.vy * dt;
        if (p.spinV) p.spin += p.spinV * dt;
        if (p.grow) p.s += p.grow * dt;
      });
      st.parts = st.parts.filter(function (p) { return p.wait > 0 || p.age < p.life; });
    }
    function alpha(p, k) { return (p.a == null ? 1 : p.a) * Math.min(1, k / .08) * (k > .62 ? Math.max(0, (1 - k) / .38) : 1); }
    function shape(p) {
      var k = p.age / p.life, a = alpha(p, k), sp = Math.sqrt(p.vx * p.vx + p.vy * p.vy), q, e, gr;
      if (a <= 0) return;
      g.globalAlpha = a; g.fillStyle = g.strokeStyle = p.color;
      switch (p.shape) {
        case 'ring':                                   // ударная волна: вытянутый эллипс
          e = 1 - Math.pow(1 - k, 3); g.globalAlpha = (1 - k) * (p.a || 1); g.lineWidth = p.w * (1 - k * .6);
          g.shadowColor = p.color; g.shadowBlur = 14;
          g.beginPath(); g.ellipse(p.x, p.y, p.r0 + (p.r1 - p.r0) * e, (p.r0 + (p.r1 - p.r0) * e) * p.ry, 0, 0, 7); g.stroke(); g.shadowBlur = 0; break;
        case 'swipe':                                  // след клинка: яркая голова, сужающийся хвост
          var hp = Math.min(1, k / .35), head = 1 - Math.pow(1 - hp, 3), tail = Math.max(0, head - .55 + Math.max(0, k - .35) * 1.4);
          if (tail >= head) return;
          var x0 = p.x + (p.x1 - p.x) * tail, y0 = p.y + (p.y1 - p.y) * tail, x1 = p.x + (p.x1 - p.x) * head, y1 = p.y + (p.y1 - p.y) * head;
          gr = g.createLinearGradient(x0, y0, x1, y1); gr.addColorStop(0, 'rgba(255,255,255,0)'); gr.addColorStop(.7, p.color); gr.addColorStop(1, '#fff');
          g.globalAlpha = Math.min(1, (1 - k) * 1.6); g.strokeStyle = gr; g.lineCap = 'round';
          g.lineWidth = p.w * 3.2; g.globalAlpha *= .35; g.beginPath(); g.moveTo(x0, y0); g.lineTo(x1, y1); g.stroke();
          g.globalAlpha = Math.min(1, (1 - k) * 1.6); g.lineWidth = p.w; g.stroke(); break;
        case 'paint':                                  // свой рисунок рецепта: молния, щупальце, клинок, звезда удара
          g.globalAlpha = 1; g.save(); p.draw(g, p.age, p); g.restore(); break;
        case 'flame':
          e = p.s * (1 - k * .6); gr = g.createRadialGradient(p.x, p.y, 0, p.x, p.y, e);
          gr.addColorStop(0, p.c0); gr.addColorStop(.45, p.color); gr.addColorStop(1, 'rgba(0,0,0,0)');
          g.globalAlpha = (p.a || 1) * (1 - k) * Math.min(1, k / .1); g.fillStyle = gr; g.beginPath(); g.arc(p.x, p.y, e, 0, 7); g.fill(); break;
        case 'smoke':
          gr = g.createRadialGradient(p.x, p.y, 0, p.x, p.y, p.s);
          gr.addColorStop(0, 'rgba(' + p.rgb + ',' + (.9 * a).toFixed(3) + ')'); gr.addColorStop(1, 'rgba(' + p.rgb + ',0)');
          g.globalAlpha = 1; g.fillStyle = gr; g.beginPath(); g.arc(p.x, p.y, p.s, 0, 7); g.fill(); break;
        case 'rect':                                   // обломок: вращается, светлая грань сверху
          g.save(); g.translate(p.x, p.y); g.rotate(p.spin); g.fillRect(-p.s / 2, -p.s * .9, p.s, p.s * 1.8);
          g.fillStyle = 'rgba(255,255,255,.28)'; g.fillRect(-p.s / 2, -p.s * .9, p.s, p.s * .5); g.restore(); break;
        case 'flake':                                  // хлопья пепла, снега: переворачиваются в полёте
          g.save(); g.translate(p.x, p.y); g.rotate(p.spin); g.scale(1, Math.abs(Math.cos(p.spin * 1.3)) * .8 + .2);
          g.beginPath(); g.ellipse(0, 0, p.s * .8, p.s * .55, 0, 0, 7); g.fill(); g.restore(); break;
        default:
          if (p.glow && sp > 160) {                    // искра: светящийся росчерк по скорости
            q = Math.min(.06, 14 / sp); g.lineCap = 'round'; g.lineWidth = Math.max(1, p.s * .75);
            g.beginPath(); g.moveTo(p.x - p.vx * q, p.y - p.vy * q); g.lineTo(p.x, p.y); g.stroke();
            g.globalAlpha = a * .35; g.lineWidth = p.s * 2.2; g.stroke();
          } else if (sp > 140 && !p.glow) {             // капля: вытягивается вдоль полёта
            g.save(); g.translate(p.x, p.y); g.rotate(Math.atan2(p.vy, p.vx)); g.beginPath(); g.ellipse(0, 0, p.s * .5 * (1 + Math.min(1.6, sp / 500)), p.s * .42, 0, 0, 7); g.fill(); g.restore();
          } else {
            if (p.glow) { g.shadowColor = p.color; g.shadowBlur = 8; }
            g.beginPath(); g.arc(p.x, p.y, p.s * .5, 0, 7); g.fill(); g.shadowBlur = 0;
          }
      }
    }
    function frame(now) {
      var dt = Math.min(.05, (now - last) / 1000) * (FX.speed || 1); last = now;
      step(dt);
      g.setTransform(dpr, 0, 0, dpr, 0, 0); g.clearRect(0, 0, W, HH); g.translate(pl, pt);
      [false, true].forEach(function (add) {
        g.globalCompositeOperation = add ? 'lighter' : 'source-over';
        st.parts.forEach(function (p) { if (p.wait <= 0 && !!p.add === add) shape(p); });
      });
      g.globalAlpha = 1; g.globalCompositeOperation = 'source-over';
      self._cvRaf = requestAnimationFrame(frame);
    }
    this._cvRaf = requestAnimationFrame(frame);
    return st;
  };
  Ctx.prototype.add = function (p) {
    p.age = 0; p.wait = p.wait || 0; p.vx = p.vx || 0; p.vy = p.vy || 0; p.spin = p.spin || 0; p.ph = p.ph == null ? r(0, 6) : p.ph;
    if ((this.z || 1) !== 1) grown(p, this.z, this.w);
    this.cv().parts.push(p); return p;
  };
  // частица для телевизора: чем она мельче, тем сильнее увеличена; точка вылета — та же
  function grown(p, z, w) {
    function mul(f, keys) { keys.forEach(function (k) { if (typeof p[k] === 'number') p[k] *= f; }); }
    var some = 1 + (z - 1) * .4, size, fly;
    if (p.shape === 'paint') return;
    if (p.shape === 'ring') { if (Math.max(p.r0, p.r1) <= w * .2) mul(z, ['r0', 'r1']); mul(z, ['w']); return; }      // широкая волна — от ширины строки: только толще
    if (p.shape === 'swipe') { mul(some, ['w']); return; }
    size = 1 + (z - 1) * Math.max(0, Math.min(1, (48 - (p.s || 0)) / 36));      // до 12 px — полностью, от 48 px — как есть
    if (p.shape === 'smoke') size = Math.min(size, some);                        // дым не должен закрывать таблицу
    mul(size, ['s', 'grow']);
    if (p.upd || (Math.hypot(p.vx, p.vy) > 400 && !(p.k > 1.5))) return;        // летит в рассчитанное место (поток дыхания, град, затягивание в точку)
    fly = Math.min(size, 1 + (z - 1) * .5);
    mul(fly, ['vx', 'vy', 'g', 'wob']);
  }
  // те же параметры, что у DOM-частиц: долетают примерно на dist за dur, тяжесть сносит на gravity пикселей; частиц больше
  Ctx.prototype.spray2 = function (x, y, n, o) {
    var N = Math.min(140, Math.round(n * 1.6)), i;
    for (i = 0; i < N; i++) {
      var s = (o.size || 5) * r(.6, 1.4), a = o.a0 != null ? r(o.a0, o.a1) : o.up ? r(-2.4, -.7) : r(0, Math.PI * 2), d = (o.dist || 60) * r(.4, 1), dur = (o.dur || 1.2) * r(.8, 1.2), k = 3.2;
      var v = d * k / (1 - Math.exp(-k * dur * .7)), shp = o.shape || 'round', glow = !!o.glow;
      this.add({x: x + r(-(o.spread || 0), o.spread || 0), y: y, vx: Math.cos(a) * v, vy: Math.sin(a) * v, k: k, g: 2 * (o.gravity || 0) * r(.7, 1.2) / (dur * dur),
        life: dur, wait: (o.delay || 0) + r(0, o.jitter || 0), s: s, shape: shp, glow: glow, add: glow, spinV: r(-12, 12), wob: shp === 'flake' ? 26 : 0,
        color: Array.isArray(o.color) ? pick(o.color) : o.color || '#fff'});
    }
  };
  Ctx.prototype.paint = function (draw, o) { o = o || {}; return this.add({shape: 'paint', draw: draw, x: 0, y: 0, life: o.life || 1, wait: o.wait || 0, add: !!o.add}); };
  Ctx.prototype.swipe = function (x0, y0, x1, y1, color, w, delay, dur) {
    var ex = (x1 - x0) * .08, ey = (y1 - y0) * .08;                 // след чуть длиннее линии
    this.add({shape: 'swipe', x: x0 - ex, y: y0 - ey, x1: x1 + ex, y1: y1 + ey, color: color, w: Math.max(2, w || 3) * 1.4, life: Math.max(.45, (dur || .15) + .4), wait: delay || 0, add: true});
  };
  // язык пламени (новая версия): вместо маленького DOM-огонька — несколько светящихся клубов, поднимающихся с кромки горения
  Ctx.prototype.flame = function (x, y, size) {
    var mid = (this.acc || ACC.ash)[0], i, k = size / 20;
    for (i = 0; i < 8; i++) this.add({shape: 'flame', x: x + r(-11, 11) * k, y: y + r(-2, 4), vx: r(-14, 14), vy: -r(70, 170) * k, wob: 24, k: .6, s: r(12, 24) * k,
      life: r(.35, .7), c0: '#fff4c8', color: mid, add: true, a: .75});
    if (Math.random() < .5) this.add({x: x, y: y, vx: r(-30, 30), vy: -r(90, 200), k: .8, g: -40, wob: 40, s: r(1.6, 2.6), life: r(.8, 1.4), color: '#ffc46a', glow: true, add: true});
  };
  Ctx.prototype.cvRing = function (x, y, r0, r1, ry, color, delay, life, w) { this.add({shape: 'ring', x: x, y: y, r0: r0, r1: r1, ry: ry, color: color, wait: delay || 0, life: life || .6, w: w || 3, add: true}); };
  // момент удара: вспышка по краю строки, толчок, волна вдоль строки, сноп искр, затемнение экрана цветом удара
  Ctx.prototype.impact = function (acc, plain, own) {                  // plain — без волн вдоль строки: сценарий рисует свой взмах, овалы ему мешают; own — и без общих искр
    var x = this.hitX != null ? this.hitX : this.w * r(.35, .65), y = this.h / 2, i, vig;      // hitX — куда пришёлся удар: ставит сценарий со своим impactAt
    var edge = this.node('fxf-edge', '--fx-c:' + acc[0]);
    this.anim(edge, [{opacity: 0}, {opacity: 1, offset: .1}, {opacity: 0}], {dur: .55});
    this.anim(this.box, [{translate: '0 0'}, {translate: '-7px 2px', offset: .12}, {translate: '6px -2px', offset: .3}, {translate: '-3px 1px', offset: .5}, {translate: '2px 0', offset: .7}, {translate: '0 0'}], {dur: .34, ease: 'linear'});
    vig = doc.createElement('div'); vig.className = 'fxf-vig'; vig.style.setProperty('--fx-c', acc[0]); doc.body.appendChild(vig); (this.extra = this.extra || []).push(vig);
    this.anim(vig, [{opacity: 0}, {opacity: 1, offset: .12}, {opacity: 0}], {dur: .75});
    if (!plain) this.cvRing(x, y, 8, Math.max(this.w * .55, 140), Math.min(.35, this.h * 1.4 / Math.max(this.w * .55, 140)), acc[1], 0, .6, 3);
    if (!plain) this.cvRing(x, y, 4, Math.max(this.w * .3, 90), .3, acc[0], .07, .55, 2);
    for (i = 0; i < 26 && !own; i++) {
      var a = r(0, Math.PI * 2), v = r(380, 1100);
      this.add({x: x, y: y, vx: Math.cos(a) * v, vy: Math.sin(a) * v * .55 - r(40, 160), k: 4.5, g: 520, life: r(.35, .7), s: r(1.6, 3), color: i % 3 ? acc[1] : acc[0], glow: true, add: true});
    }
  };
  // последний вздох: из того места, где была строка, тихо поднимается дымок и несколько бледных искорок
  Ctx.prototype.breath = function () {
    var i;
    for (i = 0; i < 9; i++) this.add({shape: 'smoke', x: this.w * r(.3, .7), y: this.h * r(.3, .7), vx: r(-12, 12), vy: -r(22, 46), wob: 10, s: r(14, 26), grow: 16, life: r(1.6, 2.3), wait: i * .09, rgb: '170,165,160', a: .22, k: .4});
    for (i = 0; i < 7; i++) this.add({x: this.w * r(.35, .65), y: this.h * .5, vx: r(-10, 10), vy: -r(30, 70), wob: 16, s: r(2, 3.2), life: r(1.4, 2), wait: .2 + i * .12, color: 'rgba(235,235,245,.9)', glow: true, add: true});
  };

  /* ---------- запуск ---------- */
  function lookup(hit) {
    var keys = [], F = FX.FINALS;
    if (hit && hit.s) keys.push(hit.k + ':' + hit.s);
    if (hit && hit.k !== 'n') (hit.t || []).forEach(function (t) { keys.push('type:' + t); });
    if (hit && hit.k === 's' && FX.DMG && FX.DMG.spellType) (FX.DMG.spellType(hit.s) || []).forEach(function (t) { keys.push('type:' + t); });   // заклинание без своего финала — по его типу урона
    for (var i = 0; i < keys.length; i++) if (F[keys[i]]) return F[keys[i]];
    return F.claws;
  }
  FX.finalRecipe = lookup;
  // в новой версии у семейства может быть свой, перерисованный сценарий (FX.FINALS_NEXT[семейство](c, параметры семейства))
  FX.FINALS_NEXT = FX.FINALS_NEXT || {};
  FX.finalRun = function (c, recipe) {
    var nx = c.next && recipe && recipe.fam && FX.FINALS_NEXT[recipe.fam];
    c.boost = c.next && !nx;
    return nx ? function (cc) { nx(cc, recipe.opts || {}); } : recipe;
  };

  FX.finish = function (el, hit, o) {
    o = o || {};
    var tier = 1, recipe = o.recipe ? FX.FINALS[o.recipe] : lookup(hit);
    var c = new Ctx(el, hit, tier), done = false;
    c.next = FX.finishVersion() === 'new';
    if (c.next) c.box.classList.add('next');
    el.classList.add('fx-gone');
    function end() {
      if (done) return; done = true;
      c.anim(c.root, [{opacity: 1}, {opacity: 0}], {dur: .35, ease: 'linear'});
      setTimeout(function () { c.destroy(); el.classList.remove('fx-gone'); if (o.onDone) o.onDone(); }, S(.4));
    }
    if (H.reduced()) {                                                     // «уменьшить движение»: короткое затухание и вспышка
      c.flash('rgba(255,255,255,.35)', .8, 0, .3);
      c.anim(c.piece(), [{opacity: 1}, {opacity: 0}], {dur: .3});
      c.later(.35, end);
      return {end: end};
    }
    var run = FX.finalRun(c, recipe), nx = c.next && recipe.fam && FX.FINALS_NEXT[recipe.fam], late = (nx && ((recipe.opts && recipe.opts.hitAt) || nx.impactAt)) || 0, plain = !!nx && nx.rings === false, own = !!nx && !!nx.own;   // снаряд летит — вспышка удара в миг попадания
    if (c.next) { c.acc = accentOf(recipe, hit); if (recipe.fam !== 'hush') { if (late) c.later(late, function () { c.impact(c.acc, plain, own); }); else c.impact(c.acc, plain, own); } }      // «тишина» — без вспышки и звона
    try { run(c); } catch (e) { c.destroy(); el.classList.remove('fx-gone'); if (o.throwErrors) throw e; if (o.onDone) o.onDone(); return {end: function () {}}; }
    if (c.next && recipe.fam !== 'hush') c.later(Math.max(1.2, c.len - 2.6), function () { c.breath(); });
    c.later(c.len, end);
    return {end: end, ctx: c};
  };

  /* ---------- образцы рецептов: когти, разрез, пепел, раскол льда (остальные — шаг 10 плана) ---------- */
  var T = FX.TUNES;
  function tn(a, f, at, d, type, v, slide) { FX.tone(a, f, at, d, type, v, slide); }
  var DUSTS = ['rgba(210,205,195,.8)', 'rgba(170,165,155,.8)'];

  // когти: три-семь косых полос с красными кромками отваливаются и падают
  FX.FINALS.claws = function (c) {
    var n = c.by(3, 5, 7), slant = c.h * .6, bands = c.bands(n, slant), svg = c.svg(), i;
    c.sound('fin-claws');
    for (i = 0; i < c.by(3, 4, 5); i++) {
      var x = c.w * (.18 + i * .16) + r(-8, 8);
      c.stroke(svg, 'M' + (x + slant) + ' -4 L' + (x - slant) + ' ' + (c.h + 4), i % 2 ? '#ff4a3a' : '#ffffff', c.by(2.2, 3, 3.6), i * .06, .16, c.len - 1.4);
    }
    c.flash('rgba(200,30,30,.55)', .8, 0, .6);
    bands.forEach(function (poly, k) {
      var p = c.piece(poly), cc = p._c, dir = k % 2 ? 1 : -1, delay = .3 + k * .13 + r(0, .05), dist = r(60, 110) * c.by(1, 1.15, 1.3);
      c.anim(p, [{transform: 'none', opacity: 1}, {transform: 'translate(' + (dir * 5) + 'px,2px) rotate(' + dir + 'deg)', opacity: 1, offset: .15},
        {transform: 'translate(' + (dir * r(10, 40)) + 'px,' + dist + 'px) rotate(' + (dir * r(10, 24)) + 'deg)', opacity: 0}], {delay: delay, dur: c.by(1.9, 2.1, 2.4), ease: 'cubic-bezier(.5,0,.9,.6)'});
      c.spray(cc[0], cc[1], c.by(2, 3, 4), {color: '#c0262d', size: 4, dist: 50, gravity: 60, dur: 1.1, delay: delay + .1});
    });
    c.spray(c.w / 2, c.h / 2, c.by(8, 14, 22), {color: ['#c0262d', '#ff5a4a'], size: 5, dist: c.h * 1.4, gravity: 70, dur: 1.2, delay: .08, shape: 'rect'});
    if (c.tier >= 1) {                                                      // вторая волна: обрывки падают отдельно, кровь стекает
      c.later(2.2, function () { c.spray(c.w / 2, c.h * .6, 12, {color: DUSTS, size: 5, dist: c.w * .4, gravity: 80, dur: 2.2, spread: c.w * .3, shape: 'rect'}); });
      c.spray(c.w / 2, c.h / 2, 10, {color: '#9a1a20', size: 4, dist: 40, gravity: 90, dur: 2.4, delay: 2.0, spread: c.w * .3});
    }
    if (c.tier >= 2) {                                                      // кульминация: красная вспышка, тряска списка, большой всплеск и осыпь
      c.flash('rgba(210,30,30,.5)', .9, 4.6, .9, 10); c.shakeList(4, .7, 4.6);
      c.spray(c.w / 2, c.h / 2, 30, {color: ['#c0262d', '#ff4a3a', '#7a1015'], size: 6, dist: c.w * .5, gravity: 120, dur: 2.2, delay: 4.7, shape: 'rect'});
      c.spray(c.w / 2, c.h * .9, 24, {color: DUSTS, size: 4, dist: 50, gravity: -30, dur: 3.4, delay: 5.2, spread: c.w * .45, up: true});
    }
  };

  // разрез: линия по диагонали, части сдвигаются и падают в разные стороны
  FX.FINALS.cut = function (c) {
    var ang = r(-.5, -.25), lines = [], k = c.by(1, 2, 3), i, svg = c.svg();
    for (i = 0; i < k; i++) {
      var y0 = c.h * (.5 + (i - (k - 1) / 2) * .3), dx = c.w * .6, a = ang * (i % 2 ? -1 : 1);
      lines.push([[c.w / 2 - dx, y0 + Math.tan(a) * -dx], [c.w / 2 + dx, y0 + Math.tan(a) * dx]]);
    }
    c.sound('fin-cut');
    lines.forEach(function (ln, j) { c.stroke(svg, 'M' + ln[0][0] + ' ' + ln[0][1] + ' L' + ln[1][0] + ' ' + ln[1][1], '#ffffff', c.by(3, 4, 5), j * .14, .12, .5); });
    c.flash('rgba(255,255,255,.55)', .8, 0, .35);
    c.cut(lines).forEach(function (poly, j) {
      var p = c.piece(poly), cc = p._c, sx = cc[0] - c.w / 2, sy = cc[1] - c.h / 2, gone = Math.sign(sx || 1), delay = .22 + j * .05;
      c.anim(p, [{transform: 'none', opacity: 1}, {transform: 'translate(' + sx * .06 + 'px,' + sy * .06 + 'px)', opacity: 1, offset: .22},
        {transform: 'translate(' + (gone * r(30, 80)) + 'px,' + r(70, 130) + 'px) rotate(' + (gone * r(10, 28)) + 'deg)', opacity: 0}], {delay: delay, dur: c.by(1.8, 2.1, 2.5), ease: 'cubic-bezier(.4,0,.9,.6)'});
    });
    c.spray(c.w / 2, c.h / 2, c.by(8, 14, 22), {color: ['#ffffff', '#cfd6df'], size: 3, dist: c.w * .3, gravity: 50, dur: 1.5, delay: .1, glow: true, spread: c.w * .3});
    c.spray(c.w / 2, c.h / 2, c.by(2, 5, 9), {color: '#c0262d', size: 4, dist: 50, gravity: 70, dur: 1.2, delay: .12});
    if (c.tier >= 1) c.spray(c.w / 2, c.h * .8, 14, {color: DUSTS, size: 4, dist: c.w * .3, gravity: 60, dur: 2.6, delay: 2.0, spread: c.w * .4, shape: 'rect'});
    if (c.tier >= 2) { c.flash('rgba(255,255,255,.6)', .9, 4.5, .8, 10); c.shakeList(5, .6, 4.5); c.spray(c.w / 2, c.h / 2, 28, {color: ['#ffffff', '#cfd6df', '#c0262d'], size: 4, dist: c.w * .5, gravity: 90, dur: 2.6, delay: 4.6, glow: true, spread: c.w * .3}); }
  };

  // пепел: строка сгорает снизу вверх с горящей кромкой, затем оседает пепел
  FX.FINALS.ash = function (c) {
    var burn = c.by(1.8, 3.4, 5.2), d = c.dissolve('#ff9a2a', '#2a1a10'), p = c.piece(), flames = c.node('fxf-flames'), last = 0;
    c.sound('fin-ash');
    c.flash('rgba(255,150,40,.5)', .7, 0, .6);
    if (d) d.apply(p);
    function frame(prog) {                         // «фронт» огня идёт снизу вверх; ниже него строка уже стёрта
      var front = Math.min(1, prog * 1.25);
      p.style.webkitMaskImage = p.style.maskImage = 'linear-gradient(to top, transparent ' + Math.max(0, front * 100 - 14) + '%, #000 ' + (front * 100) + '%)';
      if (prog - last > .045 && prog < 1) {
        last = prog;
        var y = c.h * (1 - front) + 4;
        [r(.05, .95), r(.05, .95)].forEach(function (fx) {
          var f = c.node('fxd-flame', 'left:' + (fx * c.w).toFixed(0) + 'px;top:' + y.toFixed(0) + 'px;bottom:auto;--s:' + Math.round(r(16, 30) * c.by(1, 1.2, 1.4)) + 'px;animation:none', flames);
          c.anim(f, [{opacity: 0, transform: 'translate(-50%,0) scale(.4)'}, {opacity: 1, offset: .25, transform: 'translate(-50%,-6px) scale(1)'}, {opacity: 0, transform: 'translate(-50%,-34px) scale(.5)'}], {dur: .9});
        });
        c.spray(r(0, c.w), y, 1, {color: ['#ffb23a', '#ff6a1a'], size: 3, dist: 30, gravity: -40, dur: 1.4, glow: true, up: true});
      }
    }
    if (d) d.run(burn, .35, frame);
    else c.anim(p, [{opacity: 1}, {opacity: 0}], {delay: .35, dur: burn});
    c.later(burn + .3, function () { c.spray(c.w / 2, c.h * .7, c.by(14, 26, 40), {color: ['rgba(60,50,45,.85)', 'rgba(110,100,92,.8)', 'rgba(35,30,28,.8)'], size: 4, dist: 26, gravity: c.h * 1.2, dur: c.by(1.4, 2.4, 3.2), spread: c.w * .45, shape: 'flake'}); });
    if (c.tier >= 1) c.spray(c.w / 2, c.h, 10, {color: 'rgba(90,85,80,.45)', size: 16, dist: 20, gravity: -60, dur: 2.6, delay: burn * .6, spread: c.w * .4, up: true});
    if (c.tier >= 2) {                                                     // огненный вихрь: подсветка вспышками, искры, оседающий пепел до конца
      [burn * .4, burn * .7, burn].forEach(function (t, i) { c.flash('rgba(255,140,30,.45)', .8, t, .8, 14 + i * 4); });
      c.shakeList(3, .8, burn * .7);
      c.spray(c.w / 2, c.h * .8, 36, {color: ['#ffd27a', '#ff8a2a'], size: 3, dist: 70, gravity: -90, dur: 2.2, delay: burn * .5, glow: true, up: true, spread: c.w * .4, jitter: 1.5});
      c.later(burn + 1.8, function () { c.spray(c.w / 2, c.h * .8, 28, {color: ['rgba(60,50,45,.8)', 'rgba(110,100,92,.7)'], size: 4, dist: 18, gravity: c.h * 1.1, dur: 3.4, spread: c.w * .5, shape: 'flake', jitter: 1.2}); });
    }
  };

  // раскол льда: строка замерзает, замирает и рассыпается осколками
  FX.FINALS.shatter = function (c) {
    var freeze = c.by(.5, .7, .9), p = c.piece(), frost = c.node('fxf-frost'), cols = c.by(5, 6, 7), shards = c.shards(cols, 2);
    c.sound('fin-shatter');
    c.anim(frost, [{opacity: 0}, {opacity: 1, offset: .7}, {opacity: 1}], {dur: freeze});
    c.anim(p, [{filter: 'none'}, {filter: 'brightness(1.4) saturate(.5) hue-rotate(160deg)'}], {dur: freeze});
    c.flash('rgba(190,235,255,.5)', .8, 0, freeze + .3);
    c.anim(p, [{transform: 'translateX(-1px)'}, {transform: 'translateX(1px)'}], {delay: freeze * .5, dur: .06, iter: 12, ease: 'linear'});
    c.spray(c.w / 2, c.h / 2, c.by(6, 12, 20), {color: ['#ffffff', '#bfeaff'], size: 3, dist: c.w * .3, gravity: 10, dur: freeze + .6, glow: true, spread: c.w * .4, shape: 'rect'});
    var t = freeze + .25;
    c.later(t, function () {
      p.style.visibility = 'hidden'; frost.style.visibility = 'hidden';      // opacity держит анимация с fill: both — прячем видимостью
      c.sound('fin-shatter-2');
    });
    shards.forEach(function (poly, k) {
      var s = c.piece(poly), cc = s._c, dx = (cc[0] - c.w / 2) * r(.25, .6) + r(-20, 20), dy = r(60, 140) * c.by(1, 1.15, 1.3), rot = r(-100, 100);
      s.style.visibility = 'hidden';
      c.later(t, function () { s.style.visibility = 'visible'; });
      c.anim(s, [{transform: 'none', opacity: 1, filter: 'brightness(1.4) saturate(.5) hue-rotate(160deg)'}, {transform: 'translate(' + dx * .5 + 'px,' + (-10) + 'px) rotate(' + rot * .3 + 'deg)', opacity: 1, offset: .3, filter: 'brightness(1.4) saturate(.5) hue-rotate(160deg)'},
        {transform: 'translate(' + dx + 'px,' + dy + 'px) rotate(' + rot + 'deg)', opacity: 0, filter: 'brightness(1.4) saturate(.5) hue-rotate(160deg)'}], {delay: t, dur: c.by(1.6, 2.1, 2.6), ease: 'cubic-bezier(.4,0,.9,.6)'});
    });
    c.spray(c.w / 2, c.h / 2, c.by(10, 18, 30), {color: ['#ffffff', '#9fe3ff'], size: 4, dist: c.w * .35, gravity: 90, dur: 1.8, delay: t, glow: true, spread: c.w * .3, shape: 'rect'});
    if (c.tier >= 1) c.spray(c.w / 2, c.h * .8, 24, {color: ['#ffffff', '#cfeaff'], size: 3, dist: 40, gravity: 50, dur: 3, delay: t + 1.4, spread: c.w * .45, shape: 'flake'});
    if (c.tier >= 2) { c.flash('rgba(190,235,255,.5)', .9, t + 1.2, .9, 12); c.shakeList(3, .5, t + 1.2); c.spray(c.w / 2, c.h * .5, 40, {color: ['#ffffff', '#bfeaff'], size: 3, dist: c.w * .5, gravity: 40, dur: 4, delay: t + 2.4, spread: c.w * .45, shape: 'flake', jitter: 2.5}); }
  };
  // пока только образцы: подбор по виду удара (полный каталог — шаг 10 плана)
  FX.FINALS['type:slash'] = FX.FINALS.cut; FX.FINALS['type:fire'] = FX.FINALS.ash; FX.FINALS['type:cold'] = FX.FINALS.shatter;

  /* ---------- звук: удар + хвост под степень (3 / 7 / 11 с) ---------- */
  function tail(t) { return t === 'light' ? 3 : t === 'normal' ? 7 : 11; }
  function v(t) { return t === 'light' ? .8 : t === 'normal' ? 1 : 1.25; }
  T['fin-claws'] = function (a, t) { var k = v(t), i; FX.nz(a, 0, .18, .3 * k, 2800, 900); FX.noise(a, .05, .08, .3 * k, 1500); for (i = 0; i < 4; i++) FX.nz(a, .3 + i * .13, .35, .1 * k, 1800, 600); FX.tone(a, 90, .25, .4, 'sine', .35 * k, 45); if (t !== 'light') FX.nz(a, 2.2, .8, .06, 600, 300); if (t === 'heavy') { FX.tone(a, 70, 4.6, .6, 'sine', .5, 35); FX.nz(a, 4.6, .9, .25, 900, 200, 'lowpass'); } };
  T['fin-cut'] = function (a, t) { var k = v(t), i; FX.nz(a, 0, .14, .3 * k, 3400, 900); FX.noise(a, .1, .04, .2 * k, 5200); for (i = 0; i < (t === 'light' ? 1 : t === 'normal' ? 2 : 3); i++) FX.tone(a, 1700 - i * 200, .28 + i * .14, .5, 'sine', .04 * k); FX.tone(a, 110, .3, .3, 'sine', .3 * k, 50); if (t === 'heavy') { FX.tone(a, 65, 4.5, .7, 'sine', .45, 32); FX.noise(a, 4.5, .15, .3, 3000); } };
  T['fin-ash'] = function (a, t) { var k = v(t), L = tail(t) * .55, i; FX.nz(a, 0, .35, .4 * k, 200, 1800, 'lowpass'); for (i = 0; i < 12 * (t === 'light' ? 1 : t === 'normal' ? 2 : 3); i++) FX.noise(a, .2 + Math.random() * L, .03 + Math.random() * .04, .1 * k, 2500 + Math.random() * 2500); FX.nz(a, L * .4, L * .7, .05 * k, 6000, 4000, 'highpass'); FX.tone(a, 90, 0, .3, 'sine', .25 * k, 60); if (t === 'heavy') FX.nz(a, 2, 2.5, .12, 300, 120, 'lowpass'); };
  T['fin-shatter'] = function (a, t) { var k = v(t); FX.tone(a, 2400, 0, .3, 'sine', .05 * k, 3200); FX.nz(a, 0, .3, .1 * k, 7000, 6000, 'highpass'); };
  T['fin-shatter-2'] = function (a, t) { var k = v(t), i; FX.noise(a, 0, .08, .35 * k, 4500); for (i = 0; i < (t === 'light' ? 8 : t === 'normal' ? 14 : 22); i++) FX.tone(a, 2200 + Math.random() * 3500, Math.random() * (tail(t) * .5), .1, 'sine', .035 * k); if (t === 'heavy') { FX.tone(a, 60, 1.2, .6, 'sine', .35, 35); } };
})();
