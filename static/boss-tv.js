/* «Фазы босса» на телевизоре (turntables/boss_phases.py): сцена смены облика и полоса босса.
   Сцена — вид «phase» для static/tv-stage.js: прежний силуэт стоит, идёт трещинами, лопается светом, и из темноты встаёт новый
   (рисует его static/scenes-foe.js). Полоса — в столбце боя (место [data-boss-bars]) или внизу поля; чисел в ней нет.
     BossTV.update(список) — из /tv/state → boss: [{id, name, pct, past, left, marks, say}] */
(function () {
  'use strict';
  var K = window.SceneKit, doc = document;
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]; }); }

  /* ---------- сцена ---------- */
  var TURN = 3, CRACK = 1.35, POP = 2.7, W = 1600, H = 900;          // с: новый облик — с TURN; трещины; вспышка
  if (K && window.Stage && Stage.kinds) {
    var hue = function (d) { return (window.FoeKit && FoeKit.HUES[d.hue]) || [240, 66, 60]; };
    var cracks = (function () {                          // ломаные от груди силуэта к краям, одинаковые каждый раз
      var r = K.rng(21), out = [];
      for (var k = 0; k < 13; k++) {
        var a = k / 13 * K.TAU + (r() - .5) * .4, x = 800, y = 430, line = [[x, y]], n = 7 + Math.floor(r() * 5);
        for (var i = 0; i < n; i++) { a += (r() - .5) * 1.1; var s = 26 + r() * 46; x += Math.cos(a) * s; y += Math.sin(a) * s * .9; line.push([x, y]); }
        out.push(line);
        if (k % 2) {                                     // отросток от середины
          var m = line[3], b = a + (r() < .5 ? -1 : 1) * (.6 + r() * .5), tw = [m]; x = m[0]; y = m[1];
          for (i = 0; i < 3; i++) { b += (r() - .5) * .9; x += Math.cos(b) * 34; y += Math.sin(b) * 30; tw.push([x, y]); }
          tw.late = .3; out.push(tw);
        }
      }
      return out;
    })();
    /* Картинка вместо силуэта (d.pic): фото во весь рост тает краями в месте сцены, широкое закрывает экран, вырезанная фигура стоит как есть.
       Собирается один раз; дальше кадр только двигает, освещает и гасит готовое. Не загрузилась — остаётся силуэт. */
    var PICS = {}, SLAM = 2.7;
    function photo(d, c) {
      if (!d.pic) return null;
      var p = PICS[d.pic];
      if (!p) { p = PICS[d.pic] = {img: new Image(), wait: []}; p.img.onload = function () { p.ok = true; p.wait.forEach(function (f) { f(); }); p.wait = []; }; p.img.onerror = function () { p.bad = true; p.wait.forEach(function (f) { f(); }); p.wait = []; }; p.img.src = d.pic; }
      if (!p.ok && !p.bad && c && K.reduced()) p.wait.push(function () { if (d._back) K.paint(c, 'phase', TURN + 7, d, d._back); });          // «меньше движения»: кадр один, перерисовать его самим
      return p.bad ? null : p;
    }
    function build(p, d) {                               // → холст с картинкой в свете сцены; cut — фигура без фона
      var im = p.img, iw = im.naturalWidth, ih = im.naturalHeight, L = hue(d), out = K.cv(W, H), x = out.getContext('2d'), t = K.cv(24, 24), y = t.getContext('2d', {willReadFrequently: true}), clear = 0;
      y.drawImage(im, 0, 0, 24, 24); var px = y.getImageData(0, 0, 24, 24).data;
      for (var i = 0; i < 24; i++) clear += (px[i * 4 + 3] < 40) + (px[i * 96 + 3] < 40) + (px[i * 96 + 95] < 40);
      if (clear > 36) {                                  // верх и бока прозрачны: вырезанная фигура
        var k0 = Math.min(1000 / iw, 640 / ih), w0 = iw * k0, h0 = ih * k0; x.drawImage(im, 800 - w0 / 2, 770 - h0, w0, h0);
        x.globalCompositeOperation = 'source-atop'; x.fillStyle = K.rgba(L, .16); x.fillRect(0, 0, W, H); return {cv: out, cut: true};
      }
      var cover = function (c, w, h, top) { var k = Math.max(w / iw, h / ih), a = iw * k, b = ih * k; c.drawImage(im, (w - a) / 2, (h - b) * top, a, b); };
      // светлый фон портрета светился бы лампой: к краям картинка темнеет цветом сцены, тем сильнее, чем светлее сама
      var lum = 0; for (i = 0; i < 24; i++) for (var j = 0; j < 24; j += 23) lum += (px[(i * 24 + j) * 4] + px[(i * 24 + j) * 4 + 1] + px[(i * 24 + j) * 4 + 2]) / 765 / 48;
      var wide = iw / ih >= 1.45, w = wide ? W : Math.min(W, H * iw / ih), dim = .25 + .75 * K.smooth((lum - .25) / .4), edge = L.map(function (v) { return Math.round(255 * (1 - dim) + v * .3 * dim); });
      if (wide) cover(x, W, H, .25); else x.drawImage(im, 800 - w / 2, 0, w, H);
      var oval = function (stops) { var g = x.createRadialGradient(0, 0, 0, 0, 0, 1); stops.forEach(function (q) { g.addColorStop(q[0], q[1]); }); x.save(); x.translate(800, 400); x.scale(wide ? 1000 : w * .56, wide ? 640 : 560); x.fillStyle = g; x.fillRect(-3, -3, 6, 6); x.restore(); };
      x.globalCompositeOperation = 'multiply'; oval([[0, '#fff'], [.3, '#fff'], [.78, 'rgb(' + edge + ')'], [1, 'rgb(' + edge + ')']]);
      if (!wide) { x.globalCompositeOperation = 'destination-in'; oval([[0, '#000'], [.62, '#000'], [.8, 'rgba(0,0,0,.55)'], [1, 'rgba(0,0,0,0)']]); }          // края уходят в место сцены
      x.globalCompositeOperation = 'source-atop'; x.fillStyle = K.rgba(L, .07); x.fillRect(0, 0, W, H);
      return {cv: out, cut: false};
    }
    function body(c, t, d) {                             // облик в миг t: картинка или силуэт
      var p = photo(d, c); if (!p) { K.SC.foe.live(c, t, d); return; }
      if (!p.ok) { c.fillStyle = 'rgb(0,0,2)'; c.fillRect(0, 0, W, H); return; }
      var key = '_pic'; if (!d[key]) d[key] = build(p, d);
      var L = hue(d), lit = K.smooth((t - 1.25) / 1.3), hit = Math.max(0, 1 - Math.abs(t - SLAM) * (t < SLAM ? 9 : 1.5)), sh = t > SLAM ? 11 * Math.exp(-(t - SLAM) * 5) : 0, z = 1.05 - .05 * K.smooth(t / 11) + hit * .015, cut = d[key].cut;
      c.save(); c.translate(800 + Math.sin(t * 71) * sh, 450 + Math.cos(t * 83) * sh * .7); c.scale(z, z); c.translate(-800, -450);
      if (cut) K.add(c, function () { K.glow(c, 800, 430, 620, L, .4 * lit + .3 * hit); });
      c.drawImage(d[key].cv, 0, 0);
      K.add(c, function () { K.glow(c, 800, 330, 520, K.tint(L, .3), .1 + .5 * hit); });
      c.restore();
      if (cut && FoeKit.PLACES[d.place] && FoeKit.PLACES[d.place].front) FoeKit.PLACES[d.place].front(c, {light: L, body: L.map(function (v) { return v * .035; })}, t);
      K.motes(c, 26, 7, K.tint(L, .3), .5 * lit, t, [200, 160, 1200, 620], 20);
      if (lit < 1) { c.fillStyle = 'rgba(0,0,2,' + (.985 * (1 - lit)).toFixed(3) + ')'; c.fillRect(-20, -20, W + 40, H + 40); }
      if (hit > .02) { c.fillStyle = K.rgba(K.tint(L, .5), .3 * hit * hit); c.fillRect(-20, -20, W + 40, H + 40); }
    }
    K.S('phase', {at: TURN + 7, vig: .75,
      back: function (c, d) { K.SC.foe.back(c, d); d._back = c.canvas; },
      live: function (c, t, d) {
        var foe = K.SC.foe, was = d.was;
        if (t >= TURN) { body(c, t - TURN, d); return; }
        photo(d);                                        // новая картинка грузится, пока стоит прежний облик
        if (!d._was) { d._was = K.cv(W, H); foe.back(d._was.getContext('2d'), was); }          // место прежнего облика: рисуется один раз
        var go = K.smooth((t - CRACK) / (POP - CRACK)), L = hue(d), sh = go * go * 9, pop = t > POP ? 1 - (t - POP) / (TURN - POP) : 0;
        c.drawImage(d._was, 0, 0, W, H);
        c.save(); c.translate(800 + Math.sin(t * 77) * sh, 450 + Math.cos(t * 91) * sh * .7); c.scale(1 + go * .035, 1 + go * .035); c.translate(-800, -450);
        body(c, 7 + t, was);
        K.add(c, function () {
          K.glow(c, 800, 430, 260 + 420 * go, L, .75 * go);
          c.lineCap = 'round'; c.lineJoin = 'round';
          cracks.forEach(function (line, i) {
            var p = K.cl(go * 1.5 - i * .02 - (line.late || 0)) * (line.length - 1); if (p <= 0) return;
            for (var j = 1; j <= Math.ceil(p); j++) { var q = Math.min(1, p - j + 1), a = line[j - 1], b = line[j], thin = (line.late ? .45 : 1) * (1 - .75 * j / line.length), ex = a[0] + (b[0] - a[0]) * q, ey = a[1] + (b[1] - a[1]) * q;
              c.beginPath(); c.moveTo(a[0], a[1]); c.lineTo(ex, ey);
              c.strokeStyle = K.rgba(L, .34 * go); c.lineWidth = 22 * go * thin; c.stroke();
              c.strokeStyle = K.rgba(K.tint(L, .75), .95 * go); c.lineWidth = 1 + 6 * go * thin; c.stroke(); }
          });
        });
        c.restore();
        if (go > .7) { c.fillStyle = K.rgba(K.tint(L, .7), .5 * K.smooth((go - .7) / .3)); c.fillRect(0, 0, W, H); }          // пересвет перед темнотой
        if (t > POP) { c.fillStyle = K.rgba([0, 0, 2], K.smooth(1 - pop)); c.fillRect(0, 0, W, H); }
      }});
    var fit = function (text, big, min) { return Math.max(min, Math.min(big, 122 / Math.max(6, String(text).length))).toFixed(2); };
    Stage.kinds.phase = {
      scene: 'phase',
      text: function (d) {
        var at = function (t) { return '--at:' + t.toFixed(2) + 's'; };
        return '<div class="stg-foe bph-old"><b class="stg-name" style="--fs:' + fit(d.was.name, 7.6, 4.4) + '">' + esc(d.was.name) + '</b></div>' +
          '<div class="stg-foe bph-new"><b class="stg-name" style="--fs:' + fit(d.name, 7.6, 4.4) + ';' + at(TURN + 2.95) + '">' + esc(d.name) + '</b><i class="stg-rule" style="' + at(TURN + 3.2) + '"></i>' +
          (d.title ? '<span class="stg-sub" style="' + at(TURN + 3.65) + '">«' + esc(d.title) + '»</span>' : '') + '</div>';
      },
      // голос нового облика начинается вместе с ним: его удар попадает в миг, когда силуэт встаёт
      sound: function (d, play, alive) { setTimeout(function () { if (alive()) play('stage-foe-' + Stage.voiceOf(d)); }, TURN * 1000); }
    };
  }

  /* ---------- полоса ---------- */
  var list = [], shown = {}, over = null;
  function slot() {
    var inCard = doc.querySelector('[data-boss-bars]'); if (inCard) { if (over) { over.remove(); over = null; } return inCard; }
    var field = doc.querySelector('.tv-field'); if (!field || !list.length) { if (over) { over.remove(); over = null; } return null; }
    if (!over || over.parentNode !== field) { if (over) over.remove(); over = doc.createElement('div'); over.className = 'boss-bars on-field'; field.appendChild(over); }
    return over;
  }
  function html(b, from) {
    var dots = ''; for (var i = 0; i < b.past; i++) dots += '<i class="on"></i>'; for (i = 0; i < b.left; i++) dots += '<i></i>';
    return '<div class="boss-bar" data-id="' + b.id + '"><div class="bb-name"><b>' + esc(b.name) + '</b>' + (dots ? '<span class="bb-dots" aria-hidden="true">' + dots + '</span>' : '') + '</div>' +
      '<div class="bb-track"><span class="bb-fill" style="width:' + from + '%"></span>' + b.marks.map(function (m) { return '<i class="bb-mark" style="left:' + m + '%"></i>'; }).join('') + '</div>' +
      (b.say ? '<p class="bb-say">«' + esc(b.say) + '»</p>' : '') + '</div>';
  }
  function draw() {
    var box = slot(); if (!box) return;
    var key = JSON.stringify(list); if (box.dataset.key === key) return; box.dataset.key = key;
    box.innerHTML = list.map(function (b) { return html(b, shown[b.id] == null ? b.pct : shown[b.id]); }).join('');
    void box.offsetWidth;                                // полоса едет от прежней доли к новой
    list.forEach(function (b) { shown[b.id] = b.pct; var f = box.querySelector('[data-id="' + b.id + '"] .bb-fill'); if (f) f.style.width = b.pct + '%'; });
  }
  function update(next) { list = next || []; draw(); }
  var root = doc.getElementById('tv-root');
  if (root) new MutationObserver(function () { draw(); }).observe(root, {childList: true, subtree: false});          // столбец боя перерисован — полоса на месте сразу
  window.BossTV = {update: update};
})();
