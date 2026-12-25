/* «Новое звание» на телевизоре (turntables/faction_ranks.py) — сцена для static/tv-stage.js: тёмный зал, знамёна цветов фракции,
   луч сверху. Герб опускается в луч, вспышка, под ним герой и звание. Данные: {who, rank, name, crest, colors: [#, #]}. */
(function () {
  'use strict';
  var K = window.SceneKit; if (!K || !window.Stage || !Stage.kinds) return;
  var LAND = 1.9, W = K.W, H = K.H;                      // с: герб встал на место
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]; }); }
  function rgb(hex) { var n = parseInt(String(hex || '#e0b35a').slice(1), 16); return [n >> 16 & 255, n >> 8 & 255, n & 255]; }
  function lit(c) { var m = Math.max(c[0], c[1], c[2], 1); return m < 120 ? c.map(function (v) { return v * 120 / m; }) : c; }          // чёрный цвет щита светом не бывает
  function banner(c, x, w, h, col, t, i) {              // знамя: силуэт с раздвоенным низом, чуть дышит
    var s = Math.sin(t * .6 + i * 1.7) * 7, g = c.createLinearGradient(0, 0, 0, h);
    g.addColorStop(0, K.rgba(K.tint(col, -.82))); g.addColorStop(.55, K.rgba(K.tint(col, -.55))); g.addColorStop(1, K.rgba(K.tint(col, -.74)));
    c.fillStyle = g; c.beginPath(); c.moveTo(x - w / 2, -4); c.lineTo(x + w / 2, -4);
    c.quadraticCurveTo(x + w / 2 + s * .4, h * .5, x + w / 2 + s, h); c.lineTo(x + s, h - w * .42); c.lineTo(x - w / 2 + s, h);
    c.quadraticCurveTo(x - w / 2 + s * .4, h * .5, x - w / 2, -4); c.fill();
    c.fillStyle = 'rgba(0,0,0,.22)'; c.fillRect(x - w * .12, 0, w * .05, h * .8); c.fillRect(x + w * .24, 0, w * .04, h * .78);
  }
  K.S('rank', {at: LAND + 5, vig: .7,
    back: function (c, d) {
      var A = lit(rgb((d.colors || [])[0]));
      K.sky(c, [[0, '#05060b'], [.6, K.rgba(K.tint(A, -.88))], [1, '#030307']], H);
    },
    live: function (c, t, d) {
      var A = lit(rgb((d.colors || [])[0])), B = lit(rgb((d.colors || [])[1])), on = K.smooth(t / 1.2), hit = t - LAND, pop = hit > 0 ? Math.exp(-hit * 1.5) : 0;
      K.fog(c, 700, 260, K.tint(A, -.35), .3 * on, 5, t, 6);
      for (var i = 0; i < 3; i++) { var k = 1 - i * .2, x = 130 + i * 175; banner(c, x, 118 * k, 640 * k, i % 2 ? B : A, t, i); banner(c, W - x, 118 * k, 640 * k, i % 2 ? B : A, t, i + 3); }
      K.add(c, function () {                             // луч из-под свода
        var g = c.createLinearGradient(0, 0, 0, 780); g.addColorStop(0, K.rgba([255, 236, 200], .34 * on)); g.addColorStop(1, 'rgba(255,220,160,0)');
        c.fillStyle = g; c.beginPath(); c.moveTo(730, -10); c.lineTo(870, -10); c.lineTo(1120, 780); c.lineTo(480, 780); c.fill();
        if (hit > 0) for (var q = 0; q < 26; q++) {      // спицы света за гербом
          var a = q / 26 * K.TAU + t * .05, L = 250 + 70 * Math.sin(q * 2.4 + t * .7);
          c.save(); c.translate(800, 300); c.rotate(a);
          var s = c.createLinearGradient(70, 0, L + 200, 0); s.addColorStop(0, K.rgba([255, 226, 160], .2 * K.smooth(hit / .5) + .3 * pop)); s.addColorStop(1, 'rgba(255,210,130,0)');
          c.fillStyle = s; c.beginPath(); c.moveTo(70, -3); c.lineTo(L + 200, -15); c.lineTo(L + 200, 15); c.lineTo(70, 3); c.fill(); c.restore();
        }
      });
      K.glow(c, 800, 300, 420, [255, 214, 140], .32 * on + .6 * pop);
      K.glow(c, 800, 812, 700, K.tint(A, .1), .3 * on + .3 * pop, 90);
      if (hit > 0 && hit < 1.4) { c.strokeStyle = K.rgba([255, 232, 180], .7 * (1 - hit / 1.4)); c.lineWidth = 5 * (1 - hit / 1.4) + .5; c.beginPath(); c.ellipse(800, 300, 190 + hit * 620, 190 + hit * 620, 0, 0, K.TAU); c.stroke(); }
      K.motes(c, 34, 12, [255, 222, 160], .7 * on, t, [420, 80, 760, 700], 16);
    }});
  function size(text, big, min) { return Math.max(min, Math.min(big, 116 / Math.max(6, String(text).length))).toFixed(2); }
  Stage.kinds.rank = {
    scene: 'rank',
    text: function (d) {
      function at(t) { return '--at:' + t.toFixed(2) + 's'; }
      return '<div class="fct-rank"><img class="fct-crest" src="' + esc(d.crest) + '" alt="' + esc(d.name) + '"><span class="stg-sub" style="' + at(LAND + .5) + '">' + esc(d.name) + '</span>' +
        '<b class="stg-name" style="--fs:' + size(d.who, 5.6, 3.4) + ';' + at(LAND + .8) + '">' + esc(d.who) + '</b><i class="stg-rule" style="' + at(LAND + 1.2) + '"></i>' +
        '<b class="fct-title" style="--fs:' + size(d.rank, 3.8, 2.4) + ';' + at(LAND + 1.5) + '">' + esc(d.rank) + '</b>' + '</div>';
    },
    sound: function (d, play, alive) { setTimeout(function () { if (alive()) play('level'); }, (LAND - .1) * 1000); }          // мелодия нового уровня: удар приходится на герб
  };
})();
