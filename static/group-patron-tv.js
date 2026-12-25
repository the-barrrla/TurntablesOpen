/* Покровитель отряда на телевизоре (turntables/group_patron.py) — сцена для static/tv-stage.js. Ночь, хребет, силуэты путников; над ними герб.
   way: in — герб загорается, отряд идёт к нему; out — герб гаснет, отряд уходит; betray — герб раскалывается, небо красное.
   Данные: {way, name, crest, colors: [#, #]} — только то, что знает отряд. */
(function () {
  'use strict';
  var K = window.SceneKit; if (!K || !window.Stage || !Stage.kinds) return;
  var LAND = 2, W = K.W, H = K.H, X = 800, Y = 285;                  // LAND, с: миг, когда герб загорелся, погас или раскололся
  var SAY = {in: 'Отряд на службе', out: 'Служба окончена', betray: 'Предательство'};
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]; }); }
  function rgb(hex) { var n = parseInt(String(hex || '#e0b35a').slice(1), 16); return [n >> 16 & 255, n >> 8 & 255, n & 255]; }
  function lit(c) { var m = Math.max(c[0], c[1], c[2], 1); return m < 130 ? c.map(function (v) { return v * 130 / m; }) : c; }
  function tone(d) {                                                  // уход — холодный вечер, чтобы красный герб не читался предательством
    var c = lit(rgb((d.colors || [])[0])), cold = [84, 112, 168];
    return d.way === 'betray' ? [226, 52, 40] : d.way === 'out' ? c.map(function (v, i) { return v * .2 + cold[i] * .8; }) : c;
  }
  function light(t, way) {                                            // сколько света от герба: 0…1
    if (way === 'in') return K.smooth((t - LAND + .5) / 1.1);
    if (way === 'out') return 1 - .88 * K.smooth((t - LAND) / 2.2);
    return t < LAND ? .9 : .5 + .12 * Math.sin(t * 2.1);
  }
  K.S('patron', {at: LAND + 5, vig: .72,
    back: function (c, d) {
      var A = tone(d);
      K.sky(c, [[0, '#03040b'], [.62, K.rgba(K.tint(A, -.84))], [1, '#04050a']], H);
    },
    live: function (c, t, d) {
      var A = tone(d), way = d.way, on = light(t, way), hit = t - LAND, pop = hit > 0 && way !== 'out' ? Math.exp(-hit * 1.6) : 0, warm = way === 'betray' ? [255, 96, 70] : [255, 220, 156];
      K.stars(c, 150, 620, 21, t, 1);
      K.fog(c, 560, 280, K.tint(A, -.25), .16 + .2 * on, 7, t, 6);
      K.glow(c, X, Y, 620, A, .42 * on + .25 * pop);
      K.glow(c, X, Y, 330, warm, .42 * on + .6 * pop);
      K.glow(c, X, 700, 520, warm, .2 * on, 150);                    // отсвет на земле под гербом
      if (hit > 0 && hit < 1.5 && way !== 'out') { c.strokeStyle = K.rgba(warm, .65 * (1 - hit / 1.5)); c.lineWidth = 5 * (1 - hit / 1.5) + .5; c.beginPath(); c.arc(X, Y, 170 + hit * 620, 0, K.TAU); c.stroke(); }
      K.ridge(c, 690, 90, 31, K.rgba(K.tint(A, -.86)), {f: .005});
      K.fog(c, 730, 150, K.tint(A, -.1), .12 + .14 * on, 9, t, 5);
      var rim = K.rgba(warm, .15 + .7 * on), f = K.ridge(c, 800, 34, 8, '#020308', {f: .0032, rim: K.rgba(warm, .08 + .3 * on), rimW: 2});
      var go = Math.min(t, 9) * (way === 'in' ? 13 : 17);             // медленный шаг: к свету или прочь от него
      [[0, 1], [74, .92], [142, 1.06], [216, .96]].forEach(function (p, i) {
        var x = way === 'in' ? 400 + p[0] + go : 900 + p[0] + go;
        K.traveler(c, x, f(x) + 5 - Math.abs(Math.sin(t * 2.3 + i * 1.3)) * (t < 9 ? 2.4 : 0), 1.05 * p[1], {col: '#020308', staff: i % 2 ? 0 : 1, rim: way === 'in' ? rim : null});
      });
      K.motes(c, 30, 12, warm, .6 * on, t, [360, 120, 880, 680], way === 'out' ? -10 : 14);
    }});
  function size(text) { return Math.max(3, Math.min(5.4, 118 / Math.max(6, String(text).length))).toFixed(2); }
  Stage.kinds.patron = {
    scene: 'patron',
    text: function (d) {
      function at(t) { return '--at:' + t.toFixed(2) + 's'; }
      var way = SAY[d.way] ? d.way : 'in', img = '<img src="' + esc(d.crest) + '" alt="">';
      return '<div class="gpt-tv ' + way + '"><span class="gpt-sign">' + (way === 'betray' ? img + img : img) + '</span><span class="stg-sub" style="' + at(LAND + .5) + '">' + SAY[way] + '</span>' +
        '<b class="stg-name" style="--fs:' + size(d.name) + ';' + at(LAND + .8) + '">' + esc(d.name) + '</b><i class="stg-rule" style="' + at(LAND + 1.3) + '"></i></div>';
    },
    sound: function (d, play, alive) { setTimeout(function () { if (alive()) play(d.way === 'betray' ? 'stage-doom' : d.way === 'out' ? 'session-end' : 'level'); }, (LAND - .1) * 1000); }
  };
})();
