/* «Сцены за столом» (turntables/stage.py): появление врага, прибытие, отсчёт, часы беды, голос, небо павших, титры.
   Рисунок — холст (static/scene-kit.js; scenes-foe.js и foes-art*.js, scenes-arrive.js, scenes-table.js, scenes-savers.js), слова — обычным
   текстом поверх, шрифтом выбранного стиля. Все размеры — доли ширины сцены, поэтому окошко на странице Мастера (static/stage.js)
   показывает ровно то же, что телевизор.
     Stage.tv(st)               — сцена из /tv/state → stage; возвращает true, пока она на экране
     Stage.mount(host, st, o)   — сцена в своём окошке: {set(st), stop()}; без звука
   st: {key, kind, data, age, left, total, paused}. Сцена, открытая посреди показа, подхватывается с места age; только что включённая — с начала.
   «Меньше движения»: холст стоит на главном кадре, слова просто видны, титры листаются по разделам. */
(function () {
  'use strict';
  var K = window.SceneKit, doc = document; if (!K) return;
  var LAND = {foe: 2.95, arrive: 2.1, timer: .5, doom: 1.5, voice: 1.4};          // когда появляются слова, с
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]; }); }
  function el(cls, html, tag) { var e = doc.createElement(tag || 'div'); e.className = cls; if (html != null) e.innerHTML = html; return e; }
  function size(text, big, min, k) { return Math.max(min, Math.min(big, (k || 122) / Math.max(6, String(text).length))).toFixed(2); }      // длинное имя — мельче
  function wide(n) { return n.length > 12 && n.indexOf(' ') > 0 ? Math.max.apply(null, n.split(' ').map(function (x) { return x.length; }).concat(Math.ceil(n.length / 2) + 2)) : n.length; }      // длинное имя встаёт в две строки
  function mmss(s) { s = Math.max(0, Math.ceil(s - .05)); return Math.floor(s / 60) + ':' + ('0' + s % 60).slice(-2); }
  function sound(kind) { if (window.FX && FX.onSound) FX.onSound(kind); }

  /* ---------- слова каждой сцены; delay — от начала сцены ---------- */
  function at(t) { return 'style="--at:' + t.toFixed(2) + 's"'; }
  var TEXT = {
    foe: function (d) { return '<div class="stg-foe"><b class="stg-name" style="--fs:' + size(d.name, 7.6, 4.4) + ';--at:' + LAND.foe + 's">' + esc(d.name) + '</b><i class="stg-rule" ' + at(LAND.foe + .25) + '></i>' +
      (d.title ? '<span class="stg-sub" ' + at(LAND.foe + .7) + '>' + esc(d.title) + '</span>' : '') + '</div>'; },
    arrive: function (d) { return '<div class="stg-arr"><b class="stg-name" style="--fs:' + size(d.name, 6.4, 3.8) + ';--at:' + LAND.arrive + 's">' + esc(d.name) + '</b><i class="stg-rule" ' + at(LAND.arrive + .4) + '></i>' +
      (d.sub ? '<span class="stg-sub" ' + at(LAND.arrive + .9) + '>' + esc(d.sub) + '</span>' : '') + '</div>'; },
    timer: function (d) { return '<div class="stg-tm">' + (d.title ? '<span class="stg-ask" ' + at(.4) + '>' + esc(d.title) + '</span>' : '') + '<b class="stg-clock" ' + at(.7) + '></b><span class="stg-pause" hidden>Пауза</span><b class="stg-over" hidden>' + esc(d.last) + '</b></div>'; },
    doom: function (d) { var full = d.filled >= d.size;
      return '<div class="stg-doom' + (full ? ' full' : '') + '"><b class="stg-name" style="--fs:' + size(d.title, 4.8, 3) + ';--at:.5s">' + esc(d.title) + '</b>' +
        '<span class="stg-count" ' + at(full ? 3.4 : 2.6) + '>' + (full ? 'Свершилось' : d.filled + ' из ' + d.size) + '</span>' + (d.what ? '<span class="stg-sub" ' + at(full ? 4.2 : 3.2) + '>' + esc(d.what) + '</span>' : '') + '</div>'; },
    voice: function (d) { var n = 0, step = Math.min(.24, 5 / Math.max(1, d.text.split(/\s+/).length)), words = d.text.split('\n').map(function (line) {
        return line.split(' ').map(function (w) { return '<i ' + at(LAND.voice + step * n++) + '>' + esc(w) + '</i>'; }).join(' '); }).join('<br>');
      return '<div class="stg-voice t-' + esc(d.tone) + '"><p style="--fs:' + size(d.text, 5, 3.2, 210) + '">' + words + '</p>' + (d.who ? '<span class="stg-sub" ' + at(LAND.voice + step * n + .8) + '>' + esc(d.who) + '</span>' : '') + '</div>'; },
    fallen: function (d) { var P = window.TableScenes.spots(d.heroes.length);
      return d.heroes.map(function (h, i) { var p = P[i], w = Math.min(30, 86 / d.heroes.length); if (d.heroes.length > 4) w *= 1.7;
        return '<div class="stg-star" style="left:' + (p[0] / 16) + '%;top:' + ((p[1] + 98 * p[2]) / 9) + '%;--w:' + w.toFixed(1) + ';--fs:' + Math.min(2.7, 1.55 + p[2] * .75, w * 1.5 / Math.max(5, wide(h.name))).toFixed(2) + ';--at:' + (3.1 + i * 1.5).toFixed(1) + 's"><b>' + esc(h.name) + '</b>' + (h.note ? '<span>' + esc(h.note) + '</span>' : '') + '</div>'; }).join(''); },
    credits: function (d) {
      return '<div class="stg-cr"><div class="stg-roll" style="--roll:' + d.roll + 's"><section class="stg-cr-top"><span>' + esc(d.camp) + '</span><b>' + esc(d.title || d.ses) + '</b>' + (d.title ? '<span>' + esc(d.ses) + '</span>' : '') + '</section>' +
        d.blocks.map(function (b) { return '<section><h2>' + esc(b.h) + '</h2>' + b.rows.map(function (r) {
          return r[2] ? '<p class="three"><i>' + esc(r[0]) + '</i><b>' + esc(r[1]) + '</b><span>' + esc(r[2]) + '</span></p>' : r[1] ? '<p class="two"><i>' + esc(r[1]) + '</i><b>' + esc(r[0]) + '</b></p>' : '<p><b>' + esc(r[0]) + '</b></p>'; }).join('') + '</section>'; }).join('') +
        '</div></div><div class="stg-cr-end" ' + at(d.roll) + '><b>' + esc(d.end) + '</b>' + (d.next ? '<span>' + esc(d.next) + '</span>' : '') + '</div>'; }
  };
  var KINDS = {};                                        // сцены из других файлов: {вид: {scene, text(данные), sound(данные, играть, жива)}} — static/boss-tv.js
  function sceneOf(st) { return KINDS[st.kind] ? KINDS[st.kind].scene : {foe: 'foe', doom: 'doom', voice: 'voice', fallen: 'fallen', credits: 'credits'}[st.kind] || st.data.view; }

  /* ---------- одна сцена ---------- */
  function Show(host, st, o) {
    this.o = o = o || {}; this.kind = st.kind; this.key = st.key; this.t0 = performance.now() - (st.age || 0) * 1000; this.still = K.reduced() || o.still;
    var self = this, d = Object.assign({}, st.data), id = sceneOf(st);
    this.root = el('stg k-' + st.kind + (this.still ? ' still' : '')); this.box = el('stg-box'); this.cv = el('stg-cv'); this.root.appendChild(this.box); this.box.appendChild(this.cv);
    this.root.style.setProperty('--age', (st.age || 0).toFixed(2) + 's');
    if (st.kind === 'timer') { this.sync(st); this.said = Math.ceil(this.left()); d.last = d.over; d.k = function () { return 1 - Math.max(0, self.left()) / self.total; }; d.over = function () { var v = self.left(); return v > 0 ? -1 : -v; }; }
    this.data = d; this.text = el('stg-tx', TEXT[st.kind] ? TEXT[st.kind](d) : KINDS[st.kind] ? KINDS[st.kind].text(d) : ''); this.box.appendChild(this.text); host.appendChild(this.root);
    this.player = new K.Player(this.cv, {fps: o.fps || 30, quality: o.quality || 1}); this.player.play(id, {fade: 0, data: d, from: st.age || 0, still: this.still && st.kind !== 'timer'});
    if (st.kind === 'timer' || (st.kind === 'credits' && this.still)) { this.beat(); this.timer = setInterval(function () { self.beat(); }, 200); }
    if (o.sound && !st.age && KINDS[st.kind]) KINDS[st.kind].sound(d, sound, function () { return !self.gone; });
    else if (o.sound && !st.age) sound(st.kind === 'foe' ? 'stage-foe-' + voiceOf(d) : st.kind === 'voice' ? 'stage-voice-' + d.tone : st.kind === 'doom' && d.filled >= d.size ? 'stage-doom-full' : 'stage-' + st.kind);
  }
  Show.prototype.sync = function (st) {
    var was = this.at == null ? null : this.left(); this.total = Math.max(1, st.total); this.paused = !!st.paused;
    if (was === null || Math.abs(was - st.left) > .8 || this.paused) { this.base = st.left; this.at = performance.now(); }
  };
  Show.prototype.left = function () { return this.paused ? this.base : this.base - (performance.now() - this.at) / 1000; };
  Show.prototype.beat = function () {
    if (this.kind === 'credits') {                        // «меньше движения»: разделы сменяются, лента не едет
      var S = this.text.querySelectorAll('.stg-roll > section'), t = (performance.now() - this.t0) / 1000, n = Math.min(S.length - 1, Math.floor(t / (this.data.roll / S.length)));
      S.forEach(function (x, i) { x.classList.toggle('on', i === n && t < this.data.roll); }, this); this.root.classList.toggle('end', t >= this.data.roll); return;
    }
    var v = this.left(), c = this.text.querySelector('.stg-clock'), over = v <= 0, s = mmss(v), sec = Math.ceil(v);
    if (this.still) { this.player.layers.forEach(function (L) { K.SC[L.id].at = 6; this.player.draw(L); }, this); }
    if (c.textContent !== s) { c.textContent = s; if (!over && !this.paused && sec <= 10 && this.o.sound && this.said !== sec) { this.said = sec; sound('stage-tick'); } }
    c.classList.toggle('last', v <= 10 && !over); c.hidden = over; this.text.querySelector('.stg-pause').hidden = !this.paused || over; this.text.querySelector('.stg-over').hidden = !over;
    this.root.classList.toggle('lit', this.data.view === 'tm-dawn' && this.data.k() > .7);          // небо рассвело — слова темнеют
    if (over && !this.done) { this.done = true; if (this.o.sound && v > -3) sound('stage-over-' + String(this.data.view).slice(3)); }
    if (!over) this.done = false;
  };
  Show.prototype.close = function (fade) {
    this.gone = true; clearInterval(this.timer); var root = this.root, player = this.player; fade = fade == null ? .9 : fade;
    root.style.setProperty('--fade', fade + 's'); root.classList.add('out'); setTimeout(function () { player.clear(); root.remove(); }, fade * 1000 + 60);
  };

  /* Голос появления — по виду существа и облику: у дракона рёв, у нежити вой, у людей рог и барабаны. */
  var VOICE = {dragon: 'dragon', hydra: 'dragon', rex: 'beast', serpent: 'crawl', worm: 'crawl', spider: 'crawl', scorp: 'crawl', mantis: 'crawl', swarm: 'crawl', ooze: 'crawl', mimic: 'crawl', beholder: 'mind', kraken: 'deep', shark: 'deep', turtle: 'deep', longneck: 'deep', wave: 'deep',
    giant: 'giant', troll: 'giant', demon: 'fiend', imp: 'fiend', lich: 'dead', horde: 'dead', ghost: 'dead', vampire: 'dead', mummy: 'dead', skull: 'dead', angel: 'holy', sphinx: 'holy', fey: 'fey', wisp: 'fey', hag: 'fey', treant: 'fey', shambler: 'fey', fungus: 'fey', scarecrow: 'fey', medusa: 'fey', flayer: 'mind', brain: 'mind', star: 'mind', eyes: 'mind',
    golem: 'iron', cog: 'iron', engine: 'iron', blades: 'iron', flame: 'storm', storm: 'storm', band: 'folk', solo: 'folk', mage: 'folk', knight: 'folk', rider: 'folk', beast: 'beast', bird: 'beast'};
  function voiceOf(d) { return d.kin === 'undead' ? 'dead' : d.kin === 'fiend' ? 'fiend' : VOICE[d.look] || 'beast'; }

  /* ---------- телевизор ---------- */
  var cur = null, host = null;
  function tv(st) {
    if (!host) { host = el('stg-tv'); host.id = 'tv-stage'; host.setAttribute('aria-live', 'polite'); doc.body.appendChild(host); }
    if (!st) { if (cur) { cur.close(1.4); cur = null; doc.body.classList.remove('stage-on'); } return false; }
    if (cur && cur.key === st.key) { if (st.kind === 'timer') cur.sync(st); return true; }
    // телевизор узнаёт о сцене опросом, через секунду-три: только что включённая идёт с самого начала, иначе пропали бы глаза в темноте, а удар разошёлся бы со звуком
    if ((st.age || 0) < 6) st = Object.assign({}, st, {age: 0});
    var old = cur; cur = new Show(host, st, {sound: true}); if (old) old.close(.8); doc.body.classList.add('stage-on'); return true;
  }
  /* ---------- окошко на странице Мастера ---------- */
  function mount(box, st, o) {
    var show = new Show(box, st, Object.assign({quality: .6, fps: 24}, o || {}));
    return {set: function (next, keep) { var old = show; show = new Show(box, next, Object.assign({quality: .6, fps: 24}, o || {})); old.close(keep ? .25 : .5); }, sync: function (x) { show.sync(x); }, kind: function () { return show.kind; }, stop: function () { show.close(0); }};
  }
  window.Stage = {kinds: KINDS, tv: tv, mount: mount, voiceOf: voiceOf, busy: function () { return !!cur; }};
})();
