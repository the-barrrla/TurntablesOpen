/* Живой фон сайта (страница «Оформление» → «Живой фон»): «Точки», «Аврора», «Свет» и ещё 17 тихих фонов из static/livebg-more.js
   (файл подгружается только когда выбран один из них или открыт выбор фона). Рисуется на холсте позади страницы.
   — Точки: сетка точек, гаснущая к краям, мягко колышется волнами; от каждого касания по сетке расходится кольцо —
     точки на его пути вырастают, вспыхивают и чуть отталкиваются (по мотивам Dot Grid из ui-motion-prompts.pages.dev).
   — Аврора: светящиеся ленты северного сияния; от касания вспыхивают, вытягиваются и сдвигаются волной (Aurora Background).
   — Свет: мягкое пятно света с пружинкой плывёт к месту касания и подсвечивает линии сетки рядом (Spotlight Effect).
   Мышь, касания, перетаскивание пальцем и прокрутка собираются здесь в общий «указатель» P — им пользуются и новые фоны.
   На телефоне «Точки» включены по умолчанию и всегда приглушены — еле видны позади содержимого.
   Выбор хранится на этом устройстве (localStorage «ui:bg», сила — «ui:bg-k», ползунки каждого фона — «ui:bg-o»).
   При «меньше движения» фон неподвижен. Код свой. */
(function () {
  'use strict';
  var KEY = 'ui:bg', KKEY = 'ui:bg-k', OKEY = 'ui:bg-o', root = document.documentElement;
  var BUILTIN = {off: 1, dots: 1, aurora: 1, light: 1};
  var LEVELS = {quiet: .6, normal: 1, vivid: 1.45};
  var me = document.currentScript, moreSrc = (me && me.getAttribute('data-more')) || '/static/livebg-more.js', moreState = 0, moreWait = [];
  var phone = matchMedia('(max-width: 700px), (pointer: coarse) and (max-width: 1100px)');
  var rmq = matchMedia('(prefers-reduced-motion: reduce)');
  function reduced() { return rmq.matches || root.classList.contains('fx-reduced'); }
  function saved(k) { try { return localStorage.getItem(k || KEY); } catch (e) { return null; } }
  function kind() { return saved() || (phone.matches ? 'dots' : 'off'); }
  function level() { var v = saved(KKEY); return LEVELS[v] ? v : 'normal'; }

  var cv = null, g = null, W = 0, H = 0, dpr = 1, raf = 0, last = 0, cur = 'off', inst = null;
  var ripples = [], col = {a: [212, 160, 76], b: [240, 198, 116], ink: [212, 160, 76], dark: true};

  /* ---------- общий указатель: мышь, касание, палец при прокрутке, сама прокрутка ---------- */
  var P = {x: -1, y: -1, tgt: 0, until: 0, down: false, downAt: 0, scroll: 0};
  var lastScroll = window.scrollY || 0;

  /* ---------- цвета темы ---------- */
  function rgbOf(v) {
    var el = document.createElement('i'); el.style.cssText = 'position:absolute;visibility:hidden;color:var(' + v + ')';
    document.body.appendChild(el);
    var m = getComputedStyle(el).color.match(/[\d.]+/g) || [0, 0, 0]; el.remove();
    return [+m[0], +m[1], +m[2]];
  }
  function colors() {
    var bg = rgbOf('--bg');
    col = {a: rgbOf('--accent'), b: rgbOf('--accent2'), dark: (bg[0] * .299 + bg[1] * .587 + bg[2] * .114) < 140};
    // на светлых темах точки и линии темнее (ближе к цвету текста) — иначе золото на пергаменте почти не видно
    col.ink = col.dark ? col.a : mix(col.a, rgbOf('--text'), .45);
  }
  var rgba = function (c, a) { return 'rgba(' + c[0] + ',' + c[1] + ',' + c[2] + ',' + a + ')'; };
  var mix = function (p, q, k) { return [p[0] + (q[0] - p[0]) * k | 0, p[1] + (q[1] - p[1]) * k | 0, p[2] + (q[2] - p[2]) * k | 0]; };

  /* ---------- ещё 17 фонов: подгружаются по требованию ---------- */
  function more() { return window.LiveBGMore || null; }
  function loadMore(cb) {
    if (more()) { cb(); return; }
    moreWait.push(cb);
    if (moreState) return;
    moreState = 1;
    var s = document.createElement('script'); s.src = moreSrc; s.async = true;
    s.onload = function () { moreState = 2; var w = moreWait; moreWait = []; w.forEach(function (f) { f(); }); };
    s.onerror = function () { moreState = 0; moreWait = []; };
    document.head.appendChild(s);
  }
  // настройки каждого фона (ползунки): {id: {ключ: число}}
  function allOpts() { try { return JSON.parse(localStorage.getItem(OKEY) || '{}') || {}; } catch (e) { return {}; } }
  function saveOpts(a) { try { localStorage.setItem(OKEY, JSON.stringify(a)); } catch (e) { /* ничего */ } }
  var env = {
    P: P, rgb: rgbOf, reduced: reduced,
    phone: function () { return phone.matches; },
    k: function () { return LEVELS[level()]; },
    opts: function (id) { return allOpts()[id] || {}; }
  };

  /* ---------- холст ---------- */
  function size() {
    if (inst) { inst.resize(); if (reduced()) inst.frame(performance.now()); return; }
    if (!cv) return;
    dpr = Math.min(window.devicePixelRatio || 1, phone.matches ? 1.5 : 2);
    W = innerWidth; H = innerHeight;
    cv.width = W * dpr | 0; cv.height = H * dpr | 0; g.setTransform(dpr, 0, 0, dpr, 0, 0);
    AB.width = Math.max(40, Math.ceil(W / 8)); AB.height = Math.max(30, Math.ceil(H / 8));
    if (reduced()) draw(performance.now());
  }
  function stop() { cancelAnimationFrame(raf); raf = 0; }
  function dropInst() { if (inst) { inst.destroy(); inst = null; } }
  function dropCv() { if (cv) { cv.remove(); cv = null; } }
  function marks() {
    var lv = level();
    document.querySelectorAll('[data-motion-bg]').forEach(function (b) { b.setAttribute('aria-pressed', b.dataset.motionBg === cur ? 'true' : 'false'); });
    document.querySelectorAll('[data-motion-bg-k]').forEach(function (b) { b.setAttribute('aria-pressed', b.dataset.motionBgK === lv ? 'true' : 'false'); });
    panel();
  }

  /* ---------- ползунки выбранного фона (страница «Оформление», блок [data-lb-opts]) ---------- */
  function esc(t) { return String(t).replace(/[&<>"]/g, function (c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]; }); }
  function fmt(s, v) {
    var n = function (x) { return String(+(+x).toFixed(2)).replace('.', ',').replace('-', '−'); };
    if (s.f === 'x') return '×' + n(v);
    if (s.f === '%') return Math.round(v * 100) + '\u00a0%';
    if (s.f === 'px') return Math.round(v) + '\u00a0px';
    return n(v);
  }
  function panel() {
    var box = document.querySelector('[data-lb-opts]'); if (!box) return;
    if (BUILTIN[cur] || !cur) { box.hidden = true; box.innerHTML = ''; box.dataset.for = ''; return; }   // у встроенных фонов ползунков нет
    if (!more()) { loadMore(panel); return; }
    if (box.dataset.for === cur) return;
    var sc = more().schema(cur), mine = env.opts(cur), tile = document.querySelector('[data-motion-bg="' + cur + '"] .lb-name');
    var name = tile ? tile.textContent.replace(/\u00ad/g, '').trim() : '';
    var h = '<div class="lb-opts-head"><h3 class="lb-opts-title">Настройки фона «' + esc(name) + '»</h3>' +
      '<button type="button" class="btn btn-ghost btn-small" data-lb-opts-reset>Сбросить</button></div><div class="lb-opts-grid">';
    sc.forEach(function (s, i) {
      var v = isFinite(parseFloat(mine[s.k])) ? Math.min(s.max, Math.max(s.min, parseFloat(mine[s.k]))) : s.v;
      if (i && i === sc.length - 4) h += '<div class="lb-opts-sep" role="presentation"></div>';   // дальше — общие: скорость, яркость, отклик, центр
      h += '<label class="lb-opt"><span>' + esc(s.n) + '</span><output>' + fmt(s, v) + '</output>' +
        '<input type="range" min="' + s.min + '" max="' + s.max + '" step="' + s.step + '" value="' + v + '" data-lb-opt="' + s.k + '"></label>';
    });
    box.innerHTML = h + '</div>'; box.dataset.for = cur; box.hidden = false;
  }
  var optTimer = 0;
  function optsChanged() {
    if (inst) { inst.setOpts(); if (reduced()) inst.frame(performance.now()); }
    clearTimeout(optTimer);
    optTimer = setTimeout(function () {                // образец на плитке выбранного фона — с новыми настройками
      var c = document.querySelector('canvas[data-lb-thumb="' + cur + '"]'); if (c && more()) more().thumb(c, cur, env);
    }, 160);
  }
  document.addEventListener('input', function (e) {
    var r = e.target.closest && e.target.closest('[data-lb-opt]'); if (!r || BUILTIN[cur] || !more()) return;
    var a = allOpts(), k = r.dataset.lbOpt; (a[cur] || (a[cur] = {}))[k] = +r.value; saveOpts(a);
    var s = more().schema(cur).filter(function (x) { return x.k === k; })[0], out = r.parentNode.querySelector('output');
    if (s && out) out.textContent = fmt(s, +r.value);
    optsChanged();
  });
  document.addEventListener('click', function (e) {
    var b = e.target.closest && e.target.closest('[data-lb-opts-reset]'); if (!b) return;
    var a = allOpts(); delete a[cur]; saveOpts(a);
    var box = document.querySelector('[data-lb-opts]'); if (box) box.dataset.for = '';
    panel(); optsChanged();
  });
  function apply() {
    cur = kind(); marks();
    if (inst && inst.id !== cur) dropInst();
    if (cur === 'off') { dropCv(); stop(); return; }
    if (!BUILTIN[cur]) {
      dropCv();
      if (!more()) { stop(); loadMore(apply); return; }
      if (!inst) inst = more().mount(cur, env);
      if (!inst) { cur = 'dots'; marks(); } // нет такого фона или нет WebGL — тихо показываем «Точки»
      else {
        inst.theme();
        if (reduced()) { stop(); inst.frame(performance.now()); } else if (!raf) raf = requestAnimationFrame(loop);
        return;
      }
    }
    if (!cv) {
      cv = document.createElement('canvas'); cv.className = 'lb-canvas'; cv.setAttribute('aria-hidden', 'true');
      cv.style.cssText = 'position:fixed;inset:0;width:100%;height:100%;z-index:-1;pointer-events:none';
      document.body.insertBefore(cv, document.body.firstChild); g = cv.getContext('2d');
    }
    // сила фона: «Тише» приглушает и встроенные фоны (сильнее их не делаем — они и так настроены)
    cv.style.opacity = Math.min(1, LEVELS[level()]);
    colors(); size(); cv.classList.toggle('faint', phone.matches);
    if (reduced()) { stop(); draw(performance.now()); } else if (!raf) raf = requestAnimationFrame(loop);
  }
  function loop(t) {
    raf = 0;
    if (document.hidden) return;
    if (inst) {
      if (t - last >= 1000 / inst.fps - 3) { last = t; inst.frame(t); }
    } else {
      if (!cv) return;
      // на телефоне хватает 30 кадров в секунду
      if (!phone.matches || t - last > 30) { last = t; draw(t); }
    }
    raf = requestAnimationFrame(loop);
  }
  function draw(t) {
    g.clearRect(0, 0, W, H);
    if (cur === 'dots') dots(t); else if (cur === 'aurora') aurora(t); else if (cur === 'light') light(t);
  }

  /* ---------- Точки ---------- */
  var GAP = 24;
  function dots(t) {
    var still = reduced(), dim = phone.matches ? .5 : 1, base = (col.dark ? .42 : .62) * dim;
    var cx = W / 2, cy = H * .42, far = Math.hypot(W, H) * .62;
    var live = [];
    for (var i = ripples.length - 1; i >= 0; i--) {
      var r = ripples[i], age = t - r.t0;
      if (age > 1700) { ripples.splice(i, 1); continue; }
      live.push({x: r.x, y: r.y, R: age * .55, life: 1 - age / 1700});
    }
    var buckets = [[], [], [], [], [], []], hot = [];
    for (var y = GAP / 2; y < H + GAP; y += GAP) {
      for (var x = GAP / 2; x < W + GAP; x += GAP) {
        var w = still ? 0 : Math.sin(x * .017 + t * .0011) + Math.sin(y * .021 - t * .0008 + x * .006);   // −2…2: бегущие волны
        var px = x + (still ? 0 : Math.sin(y * .02 + t * .0009) * 2.2), py = y + w * 3.2;
        var v = 1 - Math.pow(Math.hypot(px - cx, py - cy) / far, 2);
        if (v <= .04) continue;
        var a = base * v * (.72 + .14 * w), boost = 0;
        for (var k = 0; k < live.length; k++) {
          var L = live[k], dx = px - L.x, dy = py - L.y, d = Math.hypot(dx, dy) || 1, b = Math.max(0, 1 - Math.abs(d - L.R) / 46) * L.life;
          if (b > 0) { px += dx / d * b * 7; py += dy / d * b * 7; if (b > boost) boost = b; }
        }
        if (boost > .02) hot.push([px, py, a, boost]);
        else buckets[Math.min(5, a * 12 | 0)].push(px, py, 1 + .25 * w);
      }
    }
    for (var q = 0; q < 6; q++) {
      var list = buckets[q]; if (!list.length) continue;
      g.fillStyle = rgba(col.ink, (q + .5) / 12 * (col.dark ? 1 : 1.2)); g.beginPath();
      for (var j = 0; j < list.length; j += 3) { g.moveTo(list[j] + list[j + 2], list[j + 1]); g.arc(list[j], list[j + 1], list[j + 2], 0, 6.2832); }
      g.fill();
    }
    for (var h = 0; h < hot.length; h++) {
      var p = hot[h], bo = p[3];
      g.fillStyle = rgba(mix(col.a, col.dark ? mix(col.b, [255, 255, 255], .35) : col.b, bo), Math.min(1, p[2] + bo * (phone.matches ? .5 : .85)));
      g.beginPath(); g.arc(p[0], p[1], 1.1 + bo * 2.4, 0, 6.2832); g.fill();
    }
  }

  /* ---------- Аврора ---------- */
  var AB = document.createElement('canvas'), ax = AB.getContext('2d');
  var BANDS = [
    {c: [64, 236, 186], y: .2, amp: .05, h: .26, k: 1.4, sp: .00012, ph: 0, s: .8},
    {c: [78, 168, 255], y: .3, amp: .06, h: .3, k: 1.9, sp: -.00009, ph: 2.1, s: .66},
    {c: [150, 104, 255], y: .4, amp: .07, h: .26, k: 1.15, sp: .00007, ph: 4.2, s: .55}
  ];
  BANDS.forEach(function (b) {
    var c = document.createElement('canvas'); c.width = 1; c.height = 64;
    var x = c.getContext('2d'), l = x.createLinearGradient(0, 0, 0, 64);
    l.addColorStop(0, rgba(b.c, 0)); l.addColorStop(.45, rgba(b.c, .12)); l.addColorStop(.7, rgba(b.c, .5)); l.addColorStop(.8, rgba(b.c, .95));
    l.addColorStop(.84, 'rgba(225,255,245,.8)'); l.addColorStop(.9, rgba(b.c, .35)); l.addColorStop(1, rgba(b.c, 0));
    x.fillStyle = l; x.fillRect(0, 0, 1, 64); b.spr = c;
  });
  var surge = 0, push = 0, pushV = 0;
  function aurora(t) {
    var w = AB.width, hh = AB.height, tt = reduced() ? 0 : t, alpha = (col.dark ? .55 : .4) * (phone.matches ? .55 : 1);
    surge *= .976; push += pushV; pushV *= .94;
    ax.clearRect(0, 0, w, hh); ax.globalCompositeOperation = 'lighter';
    BANDS.forEach(function (b) {
      var wv = 1 + surge * .9;
      for (var x = 0; x < w; x++) {
        var u = x / w;
        var yc = (b.y + b.amp * wv * Math.sin(u * 6.283 * b.k + tt * b.sp * 6 + b.ph + push) + b.amp * .45 * Math.sin(u * 6.283 * b.k * 2.3 - tt * b.sp * 9 + b.ph)) * hh;
        var ht = b.h * hh * (1 + surge * .6) * (.75 + .25 * Math.sin(u * 9 + tt * .0004 + b.ph));
        var st = .18 + .82 * Math.pow(.5 + .5 * Math.sin(u * 47 + tt * .0011 * (b.sp > 0 ? 1 : -1) + b.ph * 3), 2);
        ax.globalAlpha = Math.min(1, b.s * st * (.5 + .55 * surge));
        ax.drawImage(b.spr, x, yc - ht * .85, 1.4, ht);
      }
    });
    ax.globalCompositeOperation = 'source-over'; ax.globalAlpha = 1;
    g.save(); g.globalAlpha = alpha; g.globalCompositeOperation = col.dark ? 'lighter' : 'source-over';
    g.imageSmoothingEnabled = true; g.imageSmoothingQuality = 'high'; g.drawImage(AB, 0, 0, W, H); g.restore();
  }

  /* ---------- Свет ---------- */
  var spot = {x: -1, y: -1, vx: 0, vy: 0, tx: 0, ty: 0};
  function light(t) {
    if (spot.x < 0) { spot.x = spot.tx = W / 2; spot.y = spot.ty = H * .35; }
    if (!reduced()) {                                   // пружинка: доплывает с лёгким перелётом
      spot.vx = (spot.vx + (spot.tx - spot.x) * .05) * .82; spot.vy = (spot.vy + (spot.ty - spot.y) * .05) * .82;
      spot.x += spot.vx; spot.y += spot.vy;
    } else { spot.x = spot.tx; spot.y = spot.ty; }
    var dim = phone.matches ? .55 : 1, G = 44, x, y;
    var glow = g.createRadialGradient(spot.x, spot.y, 0, spot.x, spot.y, 320);
    glow.addColorStop(0, rgba(col.a, .17 * dim)); glow.addColorStop(1, rgba(col.a, 0));
    g.fillStyle = glow; g.fillRect(0, 0, W, H);
    g.beginPath();
    for (x = (W / 2) % G; x < W; x += G) { g.moveTo(x + .5, 0); g.lineTo(x + .5, H); }
    for (y = 0; y < H; y += G) { g.moveTo(0, y + .5); g.lineTo(W, y + .5); }
    g.lineWidth = 1; g.strokeStyle = rgba(col.ink, (col.dark ? .045 : .11) * dim); g.stroke();
    var lit = g.createRadialGradient(spot.x, spot.y, 0, spot.x, spot.y, 230);
    lit.addColorStop(0, rgba(col.b, .5 * dim)); lit.addColorStop(1, rgba(col.b, 0));
    g.strokeStyle = lit; g.stroke();
  }

  /* ---------- образцы в выборе фона (страница «Оформление») ---------- */
  function thumbBuiltin(c, id) {
    var r = c.getBoundingClientRect(); if (!r.width) return;
    var px = Math.min(window.devicePixelRatio || 1, 2), VS = 2;              // рисуем «экран» вдвое больше плитки и уменьшаем
    c.width = r.width * px | 0; c.height = r.height * px | 0;
    var sg = g, sW = W, sH = H, sSpot = spot, sR = ripples, sS = surge, sAw = AB.width, sAh = AB.height;
    g = c.getContext('2d'); W = r.width * VS; H = r.height * VS; ripples = []; surge = .5;
    g.setTransform(px / VS, 0, 0, px / VS, 0, 0); g.clearRect(0, 0, W, H);
    if (id === 'dots') { GAP = 12; dots(9000); GAP = 24; }
    else if (id === 'aurora') { AB.width = Math.ceil(W / 3); AB.height = Math.ceil(H / 3); aurora(26000); }
    else if (id === 'light') { spot = {x: W * .35, y: H * .4, vx: 0, vy: 0, tx: W * .35, ty: H * .4}; light(0); }
    g = sg; W = sW; H = sH; spot = sSpot; ripples = sR; surge = sS; AB.width = sAw; AB.height = sAh;
  }
  var thumbTimer = 0;
  function thumbs() {
    var list = document.querySelectorAll('canvas[data-lb-thumb]');
    if (!list.length) return;
    var savedCol = col; colors();
    var rest = [];
    list.forEach(function (c) { if (BUILTIN[c.dataset.lbThumb]) thumbBuiltin(c, c.dataset.lbThumb); else rest.push(c); });
    col = savedCol; if (cv) colors();
    if (rest.length) loadMore(function () { rest.forEach(function (c) { more().thumb(c, c.dataset.lbThumb, env); }); });
  }
  function thumbsSoon() { clearTimeout(thumbTimer); thumbTimer = setTimeout(thumbs, 120); }

  /* ---------- события ---------- */
  // мышь «присутствует», пока она над окном; касание — ещё полторы секунды после того, как палец отпустили
  function touchAt(x, y, hold, mouse) { P.x = x; P.y = y; P.tgt = 1; P.mouse = !!mouse; P.until = mouse ? Infinity : performance.now() + hold; }
  document.addEventListener('pointerdown', function (e) {
    if (reduced()) return;
    var t = performance.now();
    P.down = true; P.downAt = t; touchAt(e.clientX, e.clientY, 1800, e.pointerType === 'mouse');
    if (inst) { inst.tap(e.clientX, e.clientY); return; }
    if (!cv) return;
    if (cur === 'dots') { ripples.push({x: e.clientX, y: e.clientY, t0: t}); if (ripples.length > 6) ripples.shift(); }
    else if (cur === 'aurora') { surge = Math.min(1.6, surge + 1); pushV += (e.clientX < W / 2 ? 1 : -1) * .05; }
    else if (cur === 'light') { spot.tx = e.clientX; spot.ty = e.clientY; }
  }, {passive: true});
  function up() { if (P.down) { P.down = false; if (!P.mouse) P.until = Math.min(P.until, performance.now() + 1400); } }
  document.addEventListener('pointerup', up, {passive: true});
  document.addEventListener('pointercancel', up, {passive: true});
  document.addEventListener('pointermove', function (e) {
    if (e.pointerType === 'mouse' || e.pointerType === 'pen') touchAt(e.clientX, e.clientY, 1600, e.pointerType === 'mouse');
    if (cur === 'light' && e.pointerType === 'mouse') { spot.tx = e.clientX; spot.ty = e.clientY; }
  }, {passive: true});
  // палец, которым листают страницу на планшете, тоже «ведёт» фон
  document.addEventListener('touchmove', function (e) {
    var tc = e.touches && e.touches[0]; if (tc) touchAt(tc.clientX, tc.clientY, 1200);
  }, {passive: true});
  document.addEventListener('mouseout', function (e) { if (!e.relatedTarget) P.until = 0; }, {passive: true});
  window.addEventListener('scroll', function () {
    var y = window.scrollY || 0; P.scroll += y - lastScroll; lastScroll = y;
  }, {passive: true});
  document.addEventListener('click', function (e) {
    var b = e.target.closest && e.target.closest('[data-motion-bg], [data-motion-bg-k]'); if (!b) return;
    try {
      if (b.dataset.motionBgK) localStorage.setItem(KKEY, b.dataset.motionBgK); else localStorage.setItem(KEY, b.dataset.motionBg);
    } catch (er) { /* ничего */ }
    if (b.dataset.motionBgK && inst) dropInst();   // новая сила — пересобрать фон с ней
    apply();
  });
  window.addEventListener('resize', function () { size(); thumbsSoon(); });
  document.addEventListener('visibilitychange', function () { if (!document.hidden && (cv || inst) && !raf && !reduced()) raf = requestAnimationFrame(loop); });
  if (phone.addEventListener) phone.addEventListener('change', function () { dropInst(); apply(); });
  new MutationObserver(function () {
    if (inst) { inst.theme(); if (reduced()) inst.frame(performance.now()); }
    else if (cv) { colors(); if (reduced()) draw(performance.now()); }
    thumbsSoon();
  }).observe(root, {attributes: true, attributeFilter: ['data-theme', 'data-theme-base', 'data-style', 'style', 'class']});
  function start() { apply(); thumbs(); }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start); else start();
})();
