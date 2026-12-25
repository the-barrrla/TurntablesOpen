/* Сцена вручения дара: ночь, место дарителя силуэтом, внизу фигура героя. Чары — искры сходятся в печать, благословение — с неба
   падает свет, эпический дар — звёзды складываются в корону. Одна и та же на планшете (static/boons.js) и на телевизоре (BoonTV).
   Главное движение — после 1,2 с: первые кадры полноэкранной сцены видеокарта может не показать. */
(function () {
  'use strict';
  const doc = document, TAU = Math.PI * 2;
  const COL = {charm: [150, 190, 255], blessing: [255, 217, 138], epic: [255, 158, 104]}, SOUND = {charm: 'heal', blessing: 'ui-online', epic: 'level'}, T0 = 1300;
  const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'})[c]);
  const still = () => matchMedia('(prefers-reduced-motion: reduce)').matches || !!(window.Calm && Calm.on());
  const ease = k => 1 - Math.pow(1 - Math.max(0, Math.min(1, k)), 3), clamp = k => Math.max(0, Math.min(1, k));
  function rnd(seed) { let a = seed | 0 || 7; return () => { a = a + 0x6D2B79F5 | 0; let t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }

  // силуэты: x — от −1 до 1, y — вверх от земли, в долях высоты экрана
  function land(c, W, H, gk, r) {
    const g = H * .9, X = x => W / 2 + x * W / 2, Y = y => g - y * H;
    const box = (x, y, w, h) => c.fillRect(X(x), Y(y + h), w * W / 2, h * H), tri = (...p) => { c.beginPath(); p.forEach((q, i) => c[i ? 'lineTo' : 'moveTo'](X(q[0]), Y(q[1]))); c.closePath(); c.fill(); };
    if (gk === 'god') [-.86, -.66, -.46, .4, .6, .8].forEach(x => { box(x, 0, .06, .46); box(x - .015, .46, .09, .025); box(x - .015, 0, .09, .02); }), box(-.92, .485, .56, .04), box(.34, .485, .58, .04), tri([-.94, .525], [-.64, .62], [-.34, .525]), tri([.32, .525], [.63, .62], [.94, .525]);
    else if (gk === 'spirit') for (let i = 0; i < 18; i++) { const x = (i % 2 ? 1 : -1) * (.36 + r() * .66), h = .28 + r() * .34, w = .05 + r() * .04; box(x - .007, 0, .014, h * .5); for (let k = 0; k < 4; k++) tri([x - w * (1.25 - k * .24), h * (.2 + k * .19)], [x, h * (.52 + k * .16)], [x + w * (1.25 - k * .24), h * (.2 + k * .19)]); }
    else if (gk === 'faction') [-.88, -.66, -.44, .44, .66, .88].forEach((x, i) => { box(x - .004, 0, .008, .56); tri([x, .54], [x + .1, .54], [x + .1, .24], [x + .05, .29], [x, .24]); box(x - .012, .56, .024, .015); });
    else if (gk === 'place') { [[-.9, .4], [-.74, .22], [-.5, .33], [.42, .3], [.7, .44], [.86, .18]].forEach(p => tri([p[0], 0], [p[0], p[1]], [p[0] + .03, p[1] - .04], [p[0] + .06, p[1] + .02], [p[0] + .075, p[1] - .07], [p[0] + .09, 0])); c.lineWidth = H * .035; c.strokeStyle = c.fillStyle; c.beginPath(); c.arc(X(-.62), Y(.2), W * .075, Math.PI, TAU * .96); c.stroke(); }
    else { tri([-1.1, 0], [-.8, .34], [-.52, .1], [-.3, 0]); tri([1.1, 0], [.76, .4], [.48, .12], [.28, 0]); }
    c.beginPath(); c.moveTo(0, H); c.lineTo(0, g - H * .05); c.bezierCurveTo(W * .3, g + H * .01, W * .4, g - H * .035, W / 2, g - H * .035); c.bezierCurveTo(W * .6, g - H * .035, W * .7, g + H * .01, W, g - H * .05); c.lineTo(W, H); c.fill();
  }
  function person(c, x, y, h) {          // фигура со спины: плащ, плечи, голова
    c.beginPath(); c.arc(x, y - h * .9, h * .085, 0, TAU); c.fill();
    c.beginPath(); c.moveTo(x - h * .05, y - h * .82); c.quadraticCurveTo(x - h * .2, y - h * .78, x - h * .18, y - h * .56); c.quadraticCurveTo(x - h * .2, y - h * .25, x - h * .27, y); c.lineTo(x + h * .27, y); c.quadraticCurveTo(x + h * .2, y - h * .25, x + h * .18, y - h * .56); c.quadraticCurveTo(x + h * .2, y - h * .78, x + h * .05, y - h * .82); c.fill();
  }

  function play(host, d, o) {
    o = o || {}; const el = doc.createElement('div'), quiet = still(), col = COL[d.kind] || COL.blessing, C = a => `rgba(${col}, ${a})`, r = rnd(d.id || String(d.name).length * 97);
    el.className = 'bns' + (o.tv ? ' tv' : ''); el.style.setProperty('--c', col.join(' '));
    const who = d.heroes ? d.heroes.join(', ') : d.hero, from = [d.giver, d.why].filter(Boolean).join(': ');
    el.innerHTML = `<canvas aria-hidden="true"></canvas><div class="bns-t"><p class="bns-w">${esc(who)} · ${esc(d.word)}</p><h2 class="bns-n">${esc(d.name)}</h2><p class="bns-l">${esc(d.line)}${d.uses ? `<br>${esc(d.uses)}` : ''}</p>${from ? `<p class="bns-g">${esc(from)}</p>` : ''}</div>${o.tv ? '' : `<div class="bns-a">${d.url ? `<a href="${esc(d.url)}">${d.pick ? 'Выбрать на листе' : 'На листе'}</a>` : ''}<button type="button">Закрыть</button></div>`}`;
    host.appendChild(el);
    const cv = el.querySelector('canvas'), c = cv.getContext('2d'); let W = 0, H = 0, raf = 0, dead = false, start = 0, back = null;
    const N = quiet ? 70 : 230, P = Array.from({length: N}, () => ({a: r() * TAU, d: .35 + r() * .9, s: .5 + r() * 1.6, v: r(), w: r()})), SK = Array.from({length: 130}, () => [r(), r() * .7, .4 + r() * 1.3, r() * TAU]);
    const crown = [[-.17, .02], [-.2, -.13], [-.1, -.05], [0, -.19], [.1, -.05], [.2, -.13], [.17, .02], [0, .045], [-.17, .02]];
    function size() {
      const k = Math.min(2, devicePixelRatio || 1); W = innerWidth; H = innerHeight; cv.width = W * k; cv.height = H * k; c.setTransform(k, 0, 0, k, 0, 0);
      back = doc.createElement('canvas'); back.width = W; back.height = H; const b = back.getContext('2d'), sky = b.createLinearGradient(0, 0, 0, H);
      sky.addColorStop(0, '#070a1c'); sky.addColorStop(.6, '#17203f'); sky.addColorStop(.9, '#2f3357'); b.fillStyle = sky; b.fillRect(0, 0, W, H);
      const hz = b.createRadialGradient(W / 2, H * .86, 0, W / 2, H * .86, Math.max(W, H) * .6); hz.addColorStop(0, C(.34)); hz.addColorStop(.5, C(.1)); hz.addColorStop(1, C(0)); b.fillStyle = hz; b.fillRect(0, 0, W, H);
      const fr = doc.createElement('canvas'); fr.width = W; fr.height = H; const f = fr.getContext('2d'); f.fillStyle = '#080a16'; land(f, W, H, d.gk, rnd(11)); f.fillStyle = '#04050b'; person(f, W / 2, H * .885, Math.min(H * .13, W * .2)); size.front = fr;
    }
    function draw(t) {
      const S = Math.min(W, H), cx = W / 2, cy = H * .25, k = ease((t - T0) / 1100), hit = Math.max(0, 1 - Math.max(0, t - T0 - 900) / 1300) * (t > T0 + 900 ? 1 : 0), br = quiet ? 1 : .92 + .08 * Math.sin(t / 700);
      c.globalCompositeOperation = 'source-over'; c.drawImage(back, 0, 0, W, H);
      SK.forEach(s => { c.fillStyle = `rgba(255, 255, 255, ${.3 + .35 * (quiet ? .5 : .5 + .5 * Math.sin(t / 900 + s[3]))})`; c.beginPath(); c.arc(s[0] * W, s[1] * H, s[2], 0, TAU); c.fill(); });
      c.globalCompositeOperation = 'lighter';
      if (k > 0) {
        const glow = c.createRadialGradient(cx, cy, 0, cx, cy, S * (.34 + .25 * hit)); glow.addColorStop(0, C((.5 + .4 * hit) * k * br)); glow.addColorStop(.4, C(.17 * k * br)); glow.addColorStop(1, C(0)); c.fillStyle = glow; c.fillRect(0, 0, W, H);
        // свет падает на героя: у благословения столпом, у остальных тонким лучом
        const w0 = S * (d.kind === 'blessing' ? .07 : .02), w1 = S * (d.kind === 'blessing' ? .3 : .13), y0 = d.kind === 'blessing' ? 0 : cy, y1 = y0 + (H * .9 - y0) * k, beam = c.createLinearGradient(0, y0, 0, H * .9);
        beam.addColorStop(0, C(.55 * br)); beam.addColorStop(1, C(.14 * br)); c.fillStyle = beam;
        for (let i = 0; i < 4; i++) { const q = 1 - i * .23; c.globalAlpha = .42; c.beginPath(); c.moveTo(cx - w0 * q, y0); c.lineTo(cx + w0 * q, y0); c.lineTo(cx + w0 * q + (w1 - w0) * q * k, y1); c.lineTo(cx - w0 * q - (w1 - w0) * q * k, y1); c.fill(); } c.globalAlpha = 1;
      }
      P.forEach((p, i) => {
        let x, y, a;
        if (d.kind === 'blessing') { const f = (p.v + (quiet ? 0 : t / (5200 + p.w * 5000))) % 1; x = cx + (p.a / TAU - .5) * S * (.16 + .5 * f); y = f * H * .88; a = k * (1 - f * .75); }
        else { const q = ease((t - 350 - p.w * 700) / 1500), R = S * (.07 + .09 * p.v), turn = p.a + (quiet ? 0 : t / 2600) + (1 - q) * 2.4, far = R + (1 - q) * S * p.d; x = cx + Math.cos(turn) * far; y = cy + Math.sin(turn) * far * .92; a = .25 + .75 * q; if (d.kind === 'epic') a *= .55; }
        c.fillStyle = i % 3 ? C(a) : `rgba(255, 255, 255, ${a})`; c.beginPath(); c.arc(x, y, p.s * (S / 760 + .35), 0, TAU); c.fill();
      });
      c.lineCap = c.lineJoin = 'round';
      if (d.kind === 'charm') { c.strokeStyle = C(.9 * k); c.lineWidth = S * .004; c.beginPath(); c.arc(cx, cy, S * .165, -Math.PI / 2, -Math.PI / 2 + TAU * k); c.stroke(); c.strokeStyle = C(.5 * k); c.beginPath(); for (let i = 0; i <= 7; i++) { const a = -Math.PI / 2 + i * 3 * TAU / 7; c[i ? 'lineTo' : 'moveTo'](cx + Math.cos(a) * S * .165, cy + Math.sin(a) * S * .165); } c.stroke(); }
      if (d.kind === 'blessing') { c.strokeStyle = C(.7 * k * br); c.lineWidth = S * .006; for (let i = 0; i < 16; i++) { const a = i * TAU / 16 + (quiet ? 0 : t / 9000), l = i % 2 ? .06 : .1; c.beginPath(); c.moveTo(cx + Math.cos(a) * S * .13, cy + Math.sin(a) * S * .13); c.lineTo(cx + Math.cos(a) * S * (.13 + l * k), cy + Math.sin(a) * S * (.13 + l * k)); c.stroke(); } }
      if (d.kind === 'epic') {
        const m = S * 1.05, pt = i => [cx + crown[i][0] * m, cy + .035 * m + crown[i][1] * m], n = crown.length - 1, len = k * n; c.strokeStyle = C(.75); c.lineWidth = S * .0035; c.beginPath();
        for (let i = 0; i < n && len > i; i++) { const a = pt(i), b = pt(i + 1), q = clamp(len - i); if (!i) c.moveTo(a[0], a[1]); c.lineTo(a[0] + (b[0] - a[0]) * q, a[1] + (b[1] - a[1]) * q); } c.stroke();
        for (let i = 0; i < n; i++) { if (len < i) break; const p = pt(i), R = S * (.013 + .012 * hit) * br; c.fillStyle = '#fff'; c.beginPath(); for (let j = 0; j < 8; j++) { const a = j * TAU / 8 - Math.PI / 2, q = j % 2 ? R * .3 : R * 1.5; c[j ? 'lineTo' : 'moveTo'](p[0] + Math.cos(a) * q, p[1] + Math.sin(a) * q); } c.fill(); }
      }
      c.globalCompositeOperation = 'source-over'; c.drawImage(size.front, 0, 0, W, H);
      if (hit > 0 && !quiet) { c.globalCompositeOperation = 'lighter'; c.strokeStyle = C(hit * .8); c.lineWidth = S * .008 * hit; c.beginPath(); c.arc(cx, cy, S * (.17 + .6 * (1 - hit)), 0, TAU); c.stroke(); }
    }
    // значок дара в середине печати или солнца
    const mark = doc.createElement('i'); mark.innerHTML = window.ic && d.kind !== 'epic' ? window.ic(d.icon) : ''; mark.setAttribute('aria-hidden', 'true');
    mark.style.cssText = `position:absolute;left:50%;top:25%;translate:-50% -50%;color:#fff;opacity:0;transition:opacity .8s ease;font-size:min(13vw,13vh);line-height:0;filter:drop-shadow(0 0 .12em rgb(${col}))`; const g = mark.firstElementChild; if (g) { g.style.width = g.style.height = '1em'; g.style.margin = 0; } el.appendChild(mark);
    const T = []; const at = (ms, f) => T.push(setTimeout(() => { if (!dead) f(); }, ms));
    function tick(now) { if (dead) return; if (!start) start = now; draw(now - start); raf = requestAnimationFrame(tick); }
    const on = () => { size(); if (quiet) draw(6000); }; addEventListener('resize', on); on();
    requestAnimationFrame(() => el.classList.add('in'));
    if (quiet) { el.classList.add('say'); mark.style.opacity = 1; }
    else { raf = requestAnimationFrame(tick); at(T0 + 700, () => { mark.style.opacity = 1; }); at(T0 + 900, () => { el.classList.add('say'); if (!o.mute && window.FX && FX.onSound) FX.onSound(SOUND[d.kind]); }); }
    at(o.tv ? 12500 : 30000, () => o.done && o.done());
    return {el, stop() { if (dead) return; dead = true; T.forEach(clearTimeout); cancelAnimationFrame(raf); removeEventListener('resize', on); el.classList.remove('in'); setTimeout(() => el.remove(), 460); }};
  }
  window.BoonScene = {play};

  // телевизор: /tv/state отдаёт сцену, пока она идёт; одну и ту же не повторяем
  let cur = null, last = '';
  function drop() { if (!cur) return false; const s = cur; cur = null; s.stop(); return true; }
  window.BoonTV = {busy: () => !!cur, update(d) {
    if (!d) return drop();
    if (d.key === last) return false; drop(); last = d.key;
    if (d.age > 8) return false;
    cur = play(doc.body, d, {tv: true, done: drop}); return true;
  }};
})();
