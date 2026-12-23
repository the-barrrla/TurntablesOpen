/* Нулевая сессия на телевизоре: сцена записок.
   Чаша → перемешивание → записки плитками → раскрытие по одной → красная нить у совпавших → печать, жребий, возврат.
   Сцена рисует состояние: update(state) сверяет новое с прежним и доигрывает разницу, поэтому пропущенный опрос
   ничего не ломает. Авторов записок сцена не знает: записка известна ей только по месту на столе. */
(() => {
  'use strict';
  const SLIP = {class: 'class', class_open: 'class', race: 'race', race_open: 'race'};
  const OPENED = {class_open: 1, race_open: 1};
  const HEAD = {class: ['Записка первая', 'Класс'], race: ['Записка вторая', 'Раса']};
  const ASK = {class: 'Каждый пишет класс своего героя и бросает записку в чашу', race: 'Каждый пишет расу своего героя и бросает записку в чашу'};
  const TILT = [-1.6, 1.3, -.7, 1.9, -1.2, .8, -2, 1.1, -.5, 1.6, -1.4, .6];
  const NOTES = [392, 440, 523.25, 587.33, 659.25, 784, 880, 1046.5];     // пентатоника: каждая следующая записка — нотой выше
  const BOWL = 'M20 78A250 50 0 0 0 520 78C512 190 420 262 300 272L300 286C340 290 372 296 380 306L160 306C168 296 200 290 240 286L240 272C120 262 28 190 20 78Z';
  const TEMPLATE =
    '<div class="zs-bg" aria-hidden="true"><i class="zs-haze"></i><i class="zs-haze b"></i><i class="zs-light"></i><div class="zs-motes"></div></div>' +
    '<div class="zs-strip" data-zs="strip" hidden></div>' +
    '<header class="zs-head"><span class="zs-sign" data-zs="sign"></span><p class="zs-over" data-zs="over"></p><h2 class="zs-title" data-zs="title"></h2></header>' +
    '<svg class="zs-bowl zs-bowl-back" data-zs="bowl" viewBox="0 0 540 320" aria-hidden="true"><ellipse class="zs-bowl-in" cx="270" cy="78" rx="250" ry="50"/>' +
    '<ellipse class="zs-bowl-glow" cx="270" cy="86" rx="190" ry="32"/><path class="zs-bowl-rim back" d="M20 78A250 50 0 0 1 520 78"/></svg>' +
    '<svg class="zs-bowl zs-bowl-front" viewBox="0 0 540 320" aria-hidden="true"><path class="zs-bowl-body" d="' + BOWL + '"/>' +
    '<path class="zs-bowl-rim" d="M20 78A250 50 0 0 0 520 78"/></svg>' +
    '<p class="zs-count" data-zs="count"></p>' +
    '<svg class="zs-threads" data-zs="threads" aria-hidden="true"></svg>' +
    '<p class="zs-note" data-zs="note" role="status"></p>';
  const esc = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
  // «случай» по номеру: после перезагрузки экрана записки в чаше лежат так же
  const rnd = (i, k) => { const x = Math.sin((i + 1) * 127.1 + k * 311.7) * 43758.5453; return x - Math.floor(x); };

  /* Звуки сцены — тем же простым синтезом, что и у сайта (static/fx.js): короткие ноты с настроением, без шипения. */
  if (window.FX && FX.TUNES && FX.tone && FX.nz) {
    const tn = FX.tone, nz = FX.nz, note = i => NOTES[(i || 0) % NOTES.length];
    Object.assign(FX.TUNES, {
      'zero-drop': (a, i) => { nz(a, 0, .1, .06, 1700, 700, 'bandpass', .8); tn(a, note(i % 5), .02, .55, 'triangle', .05); },
      'zero-take': a => { tn(a, 523.25, 0, .3, 'triangle', .04, 392); },
      'zero-shuffle': a => { for (let i = 0; i < 9; i++) nz(a, i * .17, .16, .045, 1100 + i * 140, 600, 'bandpass', .7);
        NOTES.slice(0, 6).forEach((f, i) => tn(a, f, .9 + i * .17, .55, 'triangle', .04)); },
      'zero-open': (a, i) => { nz(a, 0, .16, .04, 1500, 3000, 'bandpass', .7); tn(a, note(i), .5, 1, 'triangle', .06); tn(a, note(i) * 2, .5, .8, 'sine', .022); },
      'zero-clash': a => { tn(a, 196, 0, .8, 'sawtooth', .04); tn(a, 207.65, .03, .8, 'sawtooth', .04); tn(a, 98, 0, 1, 'sine', .12); },
      'zero-seal': a => { tn(a, 95, 0, .3, 'sine', .4, 45); nz(a, 0, .07, .1, 400, 200, 'lowpass', 1); tn(a, 784, .05, 1, 'sine', .05); tn(a, 1175, .05, .8, 'sine', .022); },
      'zero-tick': (a, last) => { tn(a, last ? 880 : 660, 0, last ? .5 : .08, 'triangle', last ? .07 : .045); },
      'zero-burn': a => { nz(a, 0, 1.2, .07, 2200, 500, 'bandpass', .6); tn(a, 330, 0, 1.2, 'sine', .04, 110); },
      'zero-away': a => { tn(a, 440, 0, .35, 'triangle', .035, 294); },
      'zero-done': a => { [523.25, 659.25, 784, 1046.5].forEach((f, i) => tn(a, f, i * .11, .8, 'triangle', .06)); },
      'zero-fold': a => { nz(a, 0, .8, .04, 500, 2600, 'bandpass', .6); tn(a, 330, .1, .7, 'triangle', .03, 523.25); },
      'zero-rise': a => { tn(a, 196, 0, 2.4, 'sine', .05); [392, 523.25, 659.25, 784, 1046.5].forEach((f, i) => tn(a, f, .1 + i * .13, 1.8 - i * .15, 'sine', .04));
        tn(a, 1568, .75, 1.6, 'sine', .015); }
    });
  }

  class ZeroScene {
    /** Идёт ли у кампании то, что показывает эта сцена. */
    static shows(state) { return !!(state && SLIP[state.phase]); }

    constructor(root, opts = {}) {
      this.root = root;
      this.opts = opts;
      this.state = null;
      this.eventN = null;
      this.pile = [];            // сложенные записки в чаше
      this.cells = new Map();    // место на столе → записка
      this.holes = [];
      this.threads = new Map();
      this.timers = new Set();
      this.grid = null;
      this.revealed = this.lotBusy = this.returning = this.allDone = this.dead = false;
      this.calm = !!opts.calm || (window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches);
      root.classList.add('zs');
      root.classList.toggle('zs-calm', this.calm);
      root.innerHTML = TEMPLATE;
      this.el = {};
      root.querySelectorAll('[data-zs]').forEach(el => { this.el[el.dataset.zs] = el; });
      const motes = root.querySelector('.zs-motes');
      for (let i = 0; i < 16; i++) {
        const m = document.createElement('i');
        m.style.cssText = '--x:' + (4 + rnd(i, 11) * 92).toFixed(1) + '%;--y:' + (30 + rnd(i, 12) * 66).toFixed(1) + '%;--t:' + (9 + rnd(i, 13) * 9).toFixed(1) +
          's;--w:-' + (rnd(i, 14) * 18).toFixed(1) + 's';
        motes.append(m);
      }
      this.measure();
      this.onResize = () => { this.measure(); this.place(); };
      window.addEventListener('resize', this.onResize);
    }

    /* ---------- общее ---------- */
    sound(name, tier) {
      const fn = this.opts.sound || (window.FX && FX.onSound);
      if (fn) try { fn(name, tier); } catch (e) { /* без звука */ }
    }

    later(ms, fn) {
      if (ms <= 0) { fn(); return; }
      const id = setTimeout(() => { this.timers.delete(id); if (!this.dead) fn(); }, ms);
      this.timers.add(id);
    }

    /** Поле сцены: «клетка» u — шестнадцатая ширины или девятая высоты; от неё все размеры (1em = u / 4). */
    measure() {
      const W = this.root.clientWidth || 1, H = this.root.clientHeight || 1, u = Math.min(W / 16, H / 9);
      this.W = W; this.H = H; this.u = u;
      this.root.style.fontSize = (u / 4) + 'px';
      const w = 5.4 * u, top = H * .57 - w * 320 / 540 / 2;
      this.bowl = {cx: W / 2, rimY: top + w * 78 / 540, rx: w * 250 / 540, ry: w * 50 / 540};
      if (!this.grid) this.tile(4 * u, 2 * u);
    }

    tile(tw, th) {
      this.tw = tw; this.th = th;
      this.root.style.setProperty('--tw', tw + 'px');
      this.root.style.setProperty('--th', th + 'px');
    }

    put(slip) {
      slip.el.style.transform = 'translate(' + (slip.x - this.tw / 2).toFixed(1) + 'px,' + (slip.y - this.th / 2).toFixed(1) + 'px) rotate(' +
        slip.r.toFixed(2) + 'deg) scale(' + slip.s.toFixed(3) + ')';
    }

    move(slip, to, ms, ease) {
      Object.assign(slip, to);
      slip.el.style.transition = this.calm || !ms ? 'none' : 'transform ' + Math.round(ms) + 'ms ' + (ease || 'cubic-bezier(.25, .8, .3, 1)');
      this.put(slip);
    }

    make(label) {
      const el = document.createElement('div');
      el.className = 'zs-slip';
      el.innerHTML = '<div class="zs-slip-in"><i class="zs-half"></i><div class="zs-flap"><i></i><b></b></div><div class="zs-word"></div></div>';
      this.root.append(el);
      const slip = {el, label: '', state: 'thrown', pos: null, open: false, sealed: false, clash: false, x: 0, y: 0, r: 0, s: 1};
      if (label) this.write(slip, label);
      return slip;
    }

    /** Слово на записке — по буквам: чернила проступают одна за другой. Подраса — второй строкой. */
    write(slip, label) {
      slip.label = label;
      const m = /^(.*?)\s*(\(.*\))$/.exec(label), lines = m ? [m[1], m[2]] : [label];
      const step = Math.min(55, 900 / Math.max(label.replace(/\s/g, '').length, 1));
      let n = 0;
      slip.el.querySelector('.zs-word').innerHTML = lines.map((line, i) => '<span class="zs-line' + (i ? ' zs-sub' : '') + '">' +
        Array.from(line).map(ch => ch === ' ' ? ' ' : '<i style="--d:' + Math.round(n++ * step) + 'ms">' + esc(ch) + '</i>').join('') + '</span>').join('');
      this.fit(slip);
    }

    fit(slip) {
      const word = slip.el.querySelector('.zs-word');
      word.style.setProperty('--fit', 1);
      const wide = Math.max(1, ...Array.from(word.children).map(line => line.offsetWidth)), max = this.tw * .84;
      if (wide > max) word.style.setProperty('--fit', (max / wide).toFixed(3));
    }

    /* ---------- чаша ---------- */
    slot(i) {
      const b = this.bowl;
      return {x: b.cx + (rnd(i, 1) * 2 - 1) * b.rx * .5, y: b.rimY + b.ry * (.1 + rnd(i, 2) * .5), r: (rnd(i, 3) * 2 - 1) * 26, s: 2.1 * this.u / this.tw};
    }

    drop(i, quiet) {
      const slip = this.make(''), to = this.slot(i);
      slip.el.classList.add('in-bowl');
      this.pile.push(slip);
      if (quiet || this.calm) { this.move(slip, to, 0); return; }
      this.move(slip, {x: to.x + (rnd(i, 4) - .5) * 2 * this.u, y: -this.th, r: to.r + (rnd(i, 5) - .5) * 260, s: to.s}, 0);
      slip.el.getBoundingClientRect();        // записка встала над экраном — теперь падает
      this.move(slip, to, 1150, 'cubic-bezier(.45, 0, .85, .55)');
      this.later(1100, () => { this.sound('zero-drop', i); this.pulse(); });
    }

    takeOut() {
      const slip = this.pile.pop();
      if (!slip) return;
      this.sound('zero-take');
      this.move(slip, {x: slip.x, y: -this.th * 1.2, r: slip.r + 90, s: slip.s}, 800, 'cubic-bezier(.5, 0, .8, .4)');
      this.later(this.calm ? 0 : 820, () => slip.el.remove());
    }

    pulse() {
      const el = this.el.bowl;
      el.classList.remove('is-pulse');
      el.getBoundingClientRect();
      el.classList.add('is-pulse');
    }

    syncBowl(s, quiet) {
      if (this.returning) return;
      let wait = 0;
      for (let n = this.pile.length; n < s.thrown; n++) {
        if (quiet) this.drop(n, true);
        else { const i = n; this.later(wait, () => { if (this.pile.length === i) this.drop(i, false); }); wait += 380; }
      }
      while (this.pile.length > s.thrown) this.takeOut();
    }

    /* ---------- стол ---------- */
    setGrid(rows) {
      const W = this.W, H = this.H, u = this.u, strip = this.state && this.state.strip && this.state.strip.length;
      const top = H * (strip ? .26 : .22), bottom = H * .9, cols = Math.max(1, ...rows), gx = .55 * u, gy = .42 * u;
      const th = Math.min(2.1 * u, (bottom - top - gy * (rows.length - 1)) / rows.length, (W * .9 - gx * (cols - 1)) / cols / 2), tw = th * 2;
      const pts = [];
      rows.forEach((n, r) => {
        const y = (top + bottom) / 2 + (r - (rows.length - 1) / 2) * (th + gy);
        for (let i = 0; i < n; i++) pts.push({x: W / 2 + (i - (n - 1) / 2) * (tw + gx), y, r: TILT[pts.length % TILT.length]});
      });
      this.grid = {rows, pts};
      this.tile(tw, th);
      this.holes.forEach(h => h.remove());
      this.holes = pts.map(p => {
        const h = document.createElement('i');
        h.className = 'zs-hole';
        h.style.transform = 'translate(' + (p.x - tw / 2).toFixed(1) + 'px,' + (p.y - th / 2).toFixed(1) + 'px) rotate(' + p.r + 'deg)';
        this.root.append(h);
        return h;
      });
    }

    toCell(slip, ms) {
      const p = this.grid.pts[slip.pos];
      slip.landing = true;
      slip.el.classList.remove('in-bowl');
      this.move(slip, {x: p.x, y: p.y, r: p.r, s: 1}, ms);
    }

    open(slip, quiet, tone) {
      slip.open = true;
      if (quiet) {
        slip.el.classList.add('zs-snap', 'is-open');
        slip.el.getBoundingClientRect();
        slip.el.classList.remove('zs-snap');
      } else {
        slip.el.classList.add('is-open');
        this.sound('zero-open', tone);
      }
    }

    seal(slip, quiet) {
      if (slip.sealed) return;
      slip.sealed = true;
      const el = document.createElement('span');
      el.className = 'zs-seal' + (quiet || this.calm ? ' quiet' : '');
      el.innerHTML = this.signHtml || (window.ic ? window.ic('u-combat') : '');      // знак кампании; пока его нет — мечи
      slip.el.append(el);
      if (quiet) return;
      this.sound('zero-seal');
      slip.el.classList.add('is-pressed');
      this.later(450, () => slip.el.classList.remove('is-pressed'));
    }

    /** Чашу перемешали: записки вихрем вылетают из неё, ложатся плитками и раскрываются по одной — по часам сервера. */
    beginTable(s) {
      const since = Math.max(0, s.since || 0), k = (s.shuffle_ms || 0) / 5200, t0 = performance.now() - since;
      this.clearTable();
      this.returning = false;
      this.setGrid(s.rows);
      const live = s.slips.filter(i => i.state !== 'empty');
      while (this.pile.length > live.length) this.pile.pop().el.remove();
      while (this.pile.length < live.length) this.drop(this.pile.length, true);
      this.pile.forEach((slip, i) => this.move(slip, this.slot(i), 0));
      // какая записка из чаши куда ляжет — случай экрана: к авторам он отношения не имеет
      const stock = this.pile.splice(0).map(slip => [Math.random(), slip]).sort((a, b) => a[0] - b[0]).map(pair => pair[1]);
      live.forEach((info, i) => {
        const slip = stock[i];
        slip.pos = info.pos; slip.state = info.state;
        this.write(slip, info.label);
        this.cells.set(info.pos, slip);
      });
      const order = stock.slice().sort((a, b) => a.pos - b.pos);
      if (!this.calm && k > 0 && since < s.shuffle_ms - 500) {
        const at = (ms, fn) => this.later(t0 + ms * k - performance.now(), fn);
        this.root.classList.add('is-shake');
        this.sound('zero-shuffle');
        at(900, () => this.whirl(stock, t0 + 900 * k));
        at(2600, () => this.root.classList.add('is-table'));
        at(3000, () => { this.root.classList.remove('is-shake'); this.root.classList.add('bowl-away'); });
        stock.forEach((slip, i) => at(3000 + i * 110, () => this.toCell(slip, 850 * k)));
      } else {
        this.root.classList.add('is-table', 'bowl-away');
        stock.forEach(slip => { this.toCell(slip, 0); if (slip.state === 'accepted') this.seal(slip, true); });
      }
      order.forEach((slip, i) => {
        const ms = s.shuffle_ms + i * s.step_ms - since;
        if (ms <= 0) this.open(slip, true); else this.later(ms, () => this.open(slip, false, i));
      });
      const done = () => { this.revealed = true; this.marks(); this.note(this.state); };
      this.later(s.shuffle_ms + order.length * s.step_ms - since, done);
    }

    whirl(slips, t1) {
      const b = this.bowl, u = this.u;
      slips.forEach(slip => { slip.el.classList.remove('in-bowl'); slip.el.style.transition = 'none'; slip.from = {x: slip.x, y: slip.y, r: slip.r}; });
      const step = now => {
        if (this.dead || slips.every(slip => slip.landing)) return;
        const t = Math.max(0, now - t1) / 1000, rise = 1 - Math.pow(1 - Math.min(1, t / .9), 3);
        slips.forEach((slip, i) => {
          if (slip.landing) return;
          const a = i / slips.length * Math.PI * 2 + t * (3.2 + (i % 3) * .5), rad = (1.1 + .5 * Math.sin(t * 2 + i)) * u * rise;
          slip.x = slip.from.x + (b.cx + Math.cos(a) * rad * 1.7 - slip.from.x) * rise;
          slip.y = slip.from.y + (b.rimY - 2 * u + Math.sin(a) * rad * .42 - slip.from.y) * rise;
          slip.r = slip.from.r + t * 260 * (i % 2 ? 1 : -1);
          this.put(slip);
        });
        requestAnimationFrame(step);
      };
      requestAnimationFrame(step);
    }

    /** Красное у совпавших слов и нить между ними — только когда раскрыты все записки. */
    marks() {
      const s = this.state;
      if (!s || !OPENED[s.phase] || !this.revealed || this.lotBusy) return;
      let fresh = false;
      for (const info of s.slips) {
        const slip = this.cells.get(info.pos);
        if (!slip) continue;
        if (info.clash && !slip.clash) fresh = true;
        slip.clash = !!info.clash;
        slip.el.classList.toggle('is-clash', slip.clash);
      }
      const want = new Map();
      for (const g of (s.forbid && s.groups) || []) for (let i = 1; i < g.length; i++) want.set(g[i - 1] + '-' + g[i], [g[i - 1], g[i]]);
      for (const [key, g] of this.threads) {
        if (want.has(key)) continue;
        this.threads.delete(key);
        g.classList.add('is-gone');
        this.later(this.calm ? 0 : 500, () => g.remove());
      }
      for (const [key, pair] of want) if (!this.threads.has(key)) this.threads.set(key, this.thread(pair[0], pair[1]));
      if (fresh) this.sound('zero-clash');
    }

    thread(a, b) {
      const A = this.grid.pts[a], B = this.grid.pts[b], th = this.th, NS = 'http://www.w3.org/2000/svg';
      let p, q;
      if (Math.abs(B.y - A.y) < th * .5) { p = [A.x, A.y - th * .41]; q = [B.x, B.y - th * .41]; }     // в одном ряду: по верхнему краю, над словами
      else {                                                                                         // в разных рядах: от низа верхней к верху нижней
        const up = A.y < B.y ? A : B, down = up === A ? B : A;
        p = [up.x, up.y + th * .41]; q = [down.x, down.y - th * .41];
      }
      const sag = Math.min(.1 * th, Math.hypot(q[0] - p[0], q[1] - p[1]) * .06), f = v => v.toFixed(1);
      const g = document.createElementNS(NS, 'g');
      g.innerHTML = '<path pathLength="1" d="M' + f(p[0]) + ' ' + f(p[1]) + 'Q' + f((p[0] + q[0]) / 2) + ' ' + f((p[1] + q[1]) / 2 + sag) + ' ' + f(q[0]) + ' ' + f(q[1]) + '"/>' +
        [p, q].map(c => '<circle cx="' + f(c[0]) + '" cy="' + f(c[1]) + '" r="' + f(this.u * .045) + '"/>').join('');
      this.el.threads.append(g);
      return g;
    }

    /** Записка ушла со стола к автору: складывается и улетает вниз. */
    away(slip, delay) {
      this.later(delay || 0, () => {
        slip.el.classList.remove('is-open', 'is-clash');
        slip.el.classList.add('is-leaving');
        this.sound('zero-away');
        this.later(this.calm ? 0 : 520, () => {
          this.move(slip, {x: slip.x + (rnd(slip.pos || 0, 7) - .5) * 3 * this.u, y: this.H + this.th, r: slip.r + 40, s: .7}, 900, 'cubic-bezier(.5, 0, .9, .5)');
          this.later(this.calm ? 0 : 950, () => slip.el.remove());
        });
      });
    }

    /** Новая записка на пустое место: прилетает сложенной, раскрывается. Несколько разом (все сложили) — одна за другой. */
    land(info, delay) {
      const slip = this.make(info.label), p = this.grid.pts[info.pos];
      slip.pos = info.pos; slip.state = info.state;
      this.cells.set(info.pos, slip);
      this.move(slip, {x: p.x + (rnd(info.pos, 8) - .5) * 4 * this.u, y: this.H + this.th, r: p.r - 50, s: .7}, 0);
      slip.el.getBoundingClientRect();
      this.later(this.calm ? 0 : delay || 0, () => {
        this.move(slip, {x: p.x, y: p.y, r: p.r, s: 1}, 950);
        this.later(this.calm ? 0 : 1000, () => { this.open(slip, this.calm, info.pos); if (slip.state === 'accepted') this.seal(slip, true); });
      });
    }

    burn(slip, ms) {
      slip.el.classList.remove('is-lot', 'is-pick');
      slip.el.classList.add('is-burn');
      this.sound('zero-burn');
      for (let i = 0; i < 8; i++) {
        const e = document.createElement('s');
        e.className = 'zs-ember';
        e.style.cssText = '--x:' + (8 + rnd(i, 21) * 84).toFixed(0) + '%;--y:' + (20 + rnd(i, 22) * 70).toFixed(0) + '%;--dx:' + ((rnd(i, 23) - .5) * 3).toFixed(2) +
          'em;--w:' + (rnd(i, 24) * ms * .7).toFixed(0) + 'ms';
        slip.el.append(e);
      }
      const t0 = performance.now(), step = now => {
        const p = Math.min(1, (now - t0) / ms);
        slip.el.style.setProperty('--b', p.toFixed(3));
        if (p < 1 && !this.dead) requestAnimationFrame(step); else this.later(300, () => slip.el.remove());
      };
      requestAnimationFrame(step);
    }

    /** Жребий: свет перебирает совпавшие записки, замедляясь; победившая получает печать, остальные сгорают. */
    lot(ev, group) {
      const k = ((this.state && this.state.lot_ms) || 0) / 4200, win = group.findIndex(slip => slip.pos === ev.win);
      if (this.calm || !k || win < 0) {
        group.forEach(slip => { if (slip.fate === 'burn') slip.el.remove(); else this.seal(slip, this.calm); });
        return;
      }
      this.lotBusy = true;
      group.forEach(slip => slip.el.classList.add('is-lot'));
      const ticks = [];
      for (let t = 250, gap = 140; t < 2000; gap *= 1.16, t += gap) ticks.push(t);
      ticks.forEach((t, j) => this.later(t * k, () => {
        const idx = ((win - (ticks.length - 1 - j)) % group.length + group.length) % group.length;
        group.forEach((slip, i) => slip.el.classList.toggle('is-pick', i === idx));
        this.sound('zero-tick', j === ticks.length - 1 ? 1 : 0);
      }));
      this.later(2350 * k, () => {
        this.lotBusy = false;
        this.marks();
        this.seal(group[win]);
        group.forEach(slip => { if (slip.fate === 'burn') this.burn(slip, 1300 * k); });
        this.note(this.state);
      });
      this.later(3000 * k, () => group[win].el.classList.remove('is-lot', 'is-pick'));
    }

    syncTable(s, ev) {
      if (!this.grid || this.grid.pts.length !== s.slips.length) { this.beginTable(s); return; }      // экран пропустил шаг — раскладываем заново
      const lot = ev && ev.type === 'lot' && Array.isArray(ev.pos) ? ev : null;
      const group = lot ? lot.pos.map(pos => this.cells.get(pos)).filter(Boolean) : [];
      let wait = 0, landed = 0;
      for (const info of s.slips) {
        const slip = this.cells.get(info.pos), was = slip ? slip.state : 'empty';
        if (was === info.state) {
          if (slip && info.label && slip.label !== info.label) this.write(slip, info.label);
          continue;
        }
        if (info.state === 'empty') {
          this.cells.delete(info.pos);
          if (lot && group.includes(slip)) slip.fate = 'burn';        // её судьбу покажет жребий
          else { this.away(slip, wait); wait += 140; }
        } else if (was === 'empty') this.land(info, 420 * landed++);
        else {
          slip.state = info.state;
          if (info.state !== 'accepted') continue;
          if (lot && lot.win === info.pos && group.includes(slip)) slip.fate = 'win';
          else { this.later(wait, () => this.seal(slip)); wait += 260; }
        }
      }
      if (lot && group.length) this.lot(lot, group);
      this.marks();
    }

    clearTable() {
      for (const slip of this.cells.values()) slip.el.remove();
      this.cells.clear();
      for (const g of this.threads.values()) g.remove();
      this.threads.clear();
      this.holes.forEach(h => h.remove());
      this.holes = [];
      this.grid = null;
      this.revealed = this.lotBusy = this.allDone = false;
    }

    /** Со стола — снова к чаше: «Перебросить» (записки возвращаются авторам) или следующая записка (принятые уходят в полосу). */
    leaveTable(s, toStrip) {
      const slips = Array.from(this.cells.values()).sort((a, b) => a.pos - b.pos), n = slips.length;
      this.cells.clear();
      this.clearTable();
      this.returning = true;
      // полоса «Классы отряда» встаёт сразу, плашки ждут: каждая загорается, когда в неё влетает её записка
      const chips = toStrip ? this.strip(s, true) : [];
      slips.forEach((slip, i) => {
        if (!toStrip) { this.away(slip, i * 120); return; }
        const k = chips.findIndex(c => !c.taken && c.label === slip.label), chip = k >= 0 ? chips[k] : null;
        if (chip) chip.taken = true;
        const to = chip ? {x: chip.x, y: chip.y, r: 0, s: chip.w / this.tw} : {x: this.W / 2 + (i - (n - 1) / 2) * 1.5 * this.u, y: this.H * .035, r: 0, s: .2};
        this.later(this.calm ? 0 : i * 110, () => {
          slip.el.classList.add('is-leaving');
          this.move(slip, to, 900, 'cubic-bezier(.4, 0, .3, 1)');
          this.later(this.calm ? 0 : 820, () => { if (chip) chip.el.classList.replace('is-wait', 'is-land'); slip.el.classList.add('is-merged'); });
          this.later(this.calm ? 0 : 1100, () => slip.el.remove());
        });
      });
      chips.forEach(c => { if (!c.taken) c.el.classList.replace('is-wait', 'is-land'); });       // записки для неё на столе не было
      this.later(this.calm ? 0 : n * 120 + (toStrip ? 1000 : 1500), () => {
        this.returning = false;
        this.root.classList.remove('is-table', 'bowl-away');
        this.head(this.state);
        if (SLIP[this.state.phase] && !OPENED[this.state.phase]) this.syncBowl(this.state);
      });
    }

    /* ---------- финал: записки → знак → зал ---------- */
    /** Можно ли сыграть финал: на экране раскрытый стол рас. */
    canFinale() { return !this.dead && !this.finaleOn && !!this.state && this.state.phase === 'race_open' && !!this.grid; }

    /** Финал записок: принятые расы взлетают к полосе классов, обе полосы сворачиваются в сургучный знак кампании
        посередине экрана, знак разгорается, и из его света раскрывается комната — она уже стоит под сценой.
        open() — когда свету пора раскрыть комнату; обещание выполняется, когда сцену можно убирать. */
    finale(open) {
      this.finaleOn = true;
      const slips = Array.from(this.cells.values()), cx = this.W / 2, cy = this.H / 2;
      this.cells.clear();
      this.root.classList.add('is-finale');
      const big = document.createElement('div');
      big.className = 'zs-big-seal';
      big.setAttribute('aria-hidden', 'true');
      big.innerHTML = '<i class="zs-flare"></i><span class="zs-wax">' + (this.signHtml || (window.ic ? window.ic('u-combat') : '')) + '</span>';
      this.root.append(big);
      return new Promise(done => {
        if (this.calm) {            // без движения: знак встаёт сразу, комната сменяет его без вспышки
          slips.forEach(slip => slip.el.remove());
          this.el.strip.hidden = true;
          big.classList.add('is-on');
          this.later(1200, () => { open(); done(); });
          return;
        }
        // первые мгновения тихие: под сценой встаёт комната, её первый кадр может задержаться
        const t0 = 900, chips = this.stripRaces(slips.map(slip => slip.label).sort((a, b) => a.localeCompare(b, 'ru')));
        slips.sort((a, b) => a.pos - b.pos).forEach((slip, i) => {
          const chip = chips.find(c => !c.taken && c.label === slip.label);
          if (chip) chip.taken = true;
          const to = chip ? {x: chip.x, y: chip.y, r: 0, s: chip.w / this.tw} : {x: cx, y: this.H * .1, r: 0, s: .2};
          this.later(t0 + i * 110, () => {
            slip.el.classList.add('is-leaving');
            this.move(slip, to, 900, 'cubic-bezier(.4, 0, .3, 1)');
            this.later(820, () => { if (chip) chip.el.classList.replace('is-wait', 'is-land'); slip.el.classList.add('is-merged'); });
            this.later(1100, () => slip.el.remove());
          });
        });
        const t1 = t0 + slips.length * 110 + 1200;
        this.later(t1, () => this.foldStrip(cx, cy));
        this.later(t1 + 950, () => { big.classList.add('is-on'); this.sound('zero-seal'); });
        this.later(t1 + 1750, () => { big.classList.add('is-glow'); this.sound('zero-rise'); });
        this.later(t1 + 2600, () => { big.classList.add('is-melt'); open(); });
        this.later(t1 + 2850, () => this.opening(2100));
        this.later(t1 + 5050, done);
      });
    }

    /** Вторая строка полосы — «Расы отряда»: плашки ждут записки со стола; возвращает, где стоит каждая. */
    stripRaces(labels) {
      const box = this.el.strip;
      box.hidden = false;
      this.root.classList.add('has-strip');
      box.insertAdjacentHTML('beforeend', '<i class="zs-strip-br"></i><span>Расы отряда</span>' +
        labels.map((l, i) => '<b class="is-wait" style="--i:' + i + '">' + esc(l) + '</b>').join(''));
      return Array.from(box.querySelectorAll('b.is-wait')).map((el, i) => ({el, label: labels[i], w: el.offsetWidth, taken: false,
        x: box.offsetLeft + el.offsetLeft + el.offsetWidth / 2, y: box.offsetTop + el.offsetTop + el.offsetHeight / 2}));
    }

    /** Обе полосы сворачиваются к середине экрана: плашки стягиваются в одну точку — там встанет знак. */
    foldStrip(cx, cy) {
      const box = this.el.strip;
      this.sound('zero-fold');
      Array.from(box.children).forEach(el => {
        if (el.tagName !== 'B') { el.style.transition = 'opacity .4s ease-in'; el.style.opacity = '0'; return; }
        const x = box.offsetLeft + el.offsetLeft + el.offsetWidth / 2, y = box.offsetTop + el.offsetTop + el.offsetHeight / 2;
        const d = Math.round((1 - Math.min(1, Math.abs(x - cx) / (this.W / 2))) * 240);      // с краёв — раньше: полоса стягивается к середине
        el.style.animation = 'none';
        el.getBoundingClientRect();
        el.style.transition = 'transform .85s cubic-bezier(.55, 0, .7, .3) ' + d + 'ms, opacity .3s ease-in ' + (d + 560) + 'ms';
        el.style.transform = 'translate(' + (cx - x).toFixed(1) + 'px,' + (cy - y).toFixed(1) + 'px) scale(.3)';
        el.style.opacity = '0';
      });
    }

    /** Свет раскрывает комнату: в сцене от середины растёт прозрачный круг, под ним — комната. Край круга светится:
        кольцо лежит над сценой, вне её маски (в рамке сцены), поэтому не гаснет вместе с ней. */
    opening(ms) {
      const t0 = performance.now(), far = Math.hypot(this.W, this.H) / 2 + this.u * 2, frame = this.root.parentNode || this.root;
      const ring = document.createElement('i');
      ring.className = 'zs-ring';
      ring.style.fontSize = this.root.style.fontSize;
      frame.append(ring);
      this.root.classList.add('is-opening');
      const step = now => {
        if (this.dead) { ring.remove(); return; }
        const p = Math.min(1, (now - t0) / ms), e = p < .5 ? 4 * p * p * p : 1 - Math.pow(2 - 2 * p, 3) / 2;
        frame.style.setProperty('--hole', (e * far).toFixed(1) + 'px');
        ring.style.opacity = (1 - Math.max(0, p - .55) / .45).toFixed(3);
        if (p < 1) requestAnimationFrame(step); else ring.remove();
      };
      requestAnimationFrame(step);
    }

    /* ---------- надписи ---------- */
    head(s) {
      this.el.over.textContent = HEAD[s.kind][0] + (s.level > 1 ? ' · герои ' + s.level + ' уровня' : '');
      this.el.title.textContent = HEAD[s.kind][1];
      if (this.signHtml !== s.sign) {       // разметку знака собирает сервер; пока знака нет — мечи, как на странице игрока
        this.signHtml = s.sign || '';
        this.el.sign.innerHTML = this.signHtml || (window.ic ? window.ic('u-combat') : '');
      }
      this.strip(s, false);
    }

    /** Полоса «Классы отряда». wait — плашки пока пусты (в них летят записки со стола); возвращает, где стоит каждая. */
    strip(s, wait) {
      const labels = s.strip || [], key = labels.join('|');
      this.root.classList.toggle('has-strip', labels.length > 0);
      if (this.stripKey === key) return [];
      this.stripKey = key;
      this.el.strip.hidden = !labels.length;
      this.el.strip.innerHTML = '<span>Классы отряда</span>' + labels.map((l, i) => '<b' + (wait ? ' class="is-wait"' : '') + ' style="--i:' + i + '">' + esc(l) + '</b>').join('');
      if (!wait) return [];
      const box = this.el.strip;        // смещения — от поля сцены, как и у записок (рамка лаборатории масштабирует экран)
      return Array.from(box.querySelectorAll('b')).map((el, i) => ({el, label: labels[i], w: el.offsetWidth,
        x: box.offsetLeft + el.offsetLeft + el.offsetWidth / 2, y: box.offsetTop + el.offsetTop + el.offsetHeight / 2}));
    }

    note(s) {
      let text;
      if (!OPENED[s.phase]) text = s.round > 1 ? 'Новый круг: все выбирают заново' : ASK[s.kind];
      else if (!this.revealed) text = 'Чаша перемешана. Записки раскрываются';
      else {
        const empty = s.slips.filter(i => i.state === 'empty').length, left = s.slips.filter(i => i.state === 'thrown').length;
        const all = !empty && !left;
        text = this.lotBusy ? 'Жребий' : s.forbid && (s.groups || []).length ? 'Совпадение. Решает Мастер' : s.fold ? 'Все складывают записки заново' :
          empty ? (empty > 1 ? 'Ждём новые записки' : 'Ждём новую записку') :
          left ? 'Решает Мастер' : 'Все записки приняты';
        if (all && !this.allDone && this.seen) this.sound('zero-done');
        this.allDone = all;
      }
      this.el.count.innerHTML = 'В чаше <b>' + (+s.thrown || 0) + '</b> из <b>' + (+s.total || 0) + '</b>';
      if (this.el.note.textContent === text) return;
      this.el.note.textContent = text;
      this.el.note.classList.remove('is-new');
      this.el.note.getBoundingClientRect();
      this.el.note.classList.add('is-new');
    }

    /* ---------- жизнь сцены ---------- */
    update(s) {
      if (this.dead || !ZeroScene.shows(s)) return;
      const prev = this.state, open = !!OPENED[s.phase];
      const ev = prev && s.event && s.event.n !== this.eventN ? s.event : null;       // при первом показе старое событие не доигрываем
      this.eventN = s.event ? s.event.n : null;
      this.state = s;
      if (!prev) {
        this.head(s);
        if (open) this.beginTable(s); else this.syncBowl(s, true);
      } else if (open && prev.phase !== s.phase) {
        this.head(s);
        this.beginTable(s);
      } else if (open) this.syncTable(s, ev);
      else if (prev.phase !== s.phase) this.leaveTable(s, prev.kind !== s.kind);
      else { if (!this.returning) this.head(s); this.syncBowl(s); }
      this.holes.forEach((hole, pos) => hole.classList.toggle('is-free', this.revealed && !this.cells.has(pos)));
      this.note(s);
      this.seen = true;
    }

    place() {
      if (!this.state) return;
      if (this.grid) {
        this.setGrid(this.grid.rows);
        for (const slip of this.cells.values()) { this.toCell(slip, 0); this.fit(slip); }
        for (const g of this.threads.values()) g.remove();
        this.threads.clear();
        this.marks();
      }
      this.pile.forEach((slip, i) => this.move(slip, this.slot(i), 0));
    }

    /** Сцена гаснет; обещание выполняется, когда её можно убирать. */
    leave() {
      this.root.classList.add('is-gone');
      return new Promise(done => setTimeout(done, this.calm ? 0 : 900));
    }

    destroy() {
      this.dead = true;
      this.timers.forEach(clearTimeout);
      this.timers.clear();
      window.removeEventListener('resize', this.onResize);
      this.root.innerHTML = '';
      this.root.classList.remove('zs', 'zs-calm', 'is-table', 'bowl-away', 'is-shake', 'has-strip', 'is-gone');
    }
  }

  window.ZeroScene = ZeroScene;
})();
