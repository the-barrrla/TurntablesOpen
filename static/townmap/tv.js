/* Телевизор: карта города подлетает к дому, который показал Мастер (turntables/town_focus.py), и возвращается обратно.
   Разметку экрана при каждом изменении меняют целиком (static/tv.js), поэтому камера живёт здесь: полёт продолжается и на новой разметке.
   Путь камеры — плавное приближение ван Вейка: между двумя домами карта сперва отъезжает, потом снова подъезжает. */
(() => {
  'use strict';
  const FULL = { x: 0.5, y: 0.5, z: 1 }; let cam = { ...FULL }, key = '', goal = '', fly = null, raf = 0;
  const still = () => matchMedia('(prefers-reduced-motion: reduce)').matches || document.documentElement.classList.contains('fx-reduced') || !!(window.Calm && Calm.on && Calm.on());
  /* путь от вида a к виду b: функция доли 0…1 и длина пути; w — сколько карты видно по ширине */
  function path(a, b, ar) {
    const R = 1.35, w0 = 1 / a.z, w1 = 1 / b.z, dx = b.x - a.x, dy = (b.y - a.y) / ar, d = Math.hypot(dx, dy);
    if (d < 1e-4) { const S = Math.log(w1 / w0) / R; return { S: Math.abs(S), at: t => ({ x: a.x + (b.x - a.x) * t, y: a.y + (b.y - a.y) * t, z: 1 / (w0 * Math.exp(R * t * S)) }) }; }
    const R2 = R * R, b0 = (w1 * w1 - w0 * w0 + R2 * R2 * d * d) / (2 * w0 * R2 * d), b1 = (w1 * w1 - w0 * w0 - R2 * R2 * d * d) / (2 * w1 * R2 * d);
    const r0 = Math.log(Math.sqrt(b0 * b0 + 1) - b0), r1 = Math.log(Math.sqrt(b1 * b1 + 1) - b1), S = (r1 - r0) / R;
    return { S: Math.abs(S), at: t => { const s = t * S, u = (w0 / (R2 * d)) * (Math.cosh(r0) * Math.tanh(R * s + r0) - Math.sinh(r0)); return { x: a.x + u * (b.x - a.x), y: a.y + u * (b.y - a.y), z: Math.cosh(R * s + r0) / (w0 * Math.cosh(r0)) }; } };
  }
  /* поставить карту: точка камеры в середине экрана, но край карты внутрь экрана не заходит */
  function put(box) {
    const st = box.parentNode, W = st.clientWidth, H = st.clientHeight, bw = box.offsetWidth, bh = box.offsetHeight, z = Math.max(1, cam.z), near = z > 1.001;
    st.classList.toggle('close', near); box.style.setProperty('--tz', z); if (!near) { box.style.transform = ''; return; }
    const k = Math.min(1, (z - 1) / 0.6), hold = (c, half) => (half >= 0.5 ? 0.5 : Math.min(1 - half, Math.max(half, c))), x = hold(cam.x, W / bw / z / 2), y = hold(cam.y, H / bh / z / 2);
    const u = cam.x + (x - cam.x) * k, v = cam.y + (y - cam.y) * k, full = [box.offsetLeft, box.offsetTop], to = [W / 2 - u * bw * z, H / 2 - v * bh * z];
    box.style.transform = `translate(${(to[0] - full[0]).toFixed(2)}px, ${(to[1] - full[1]).toFixed(2)}px) scale(${z})`;
  }
  const box = () => document.querySelector('.tv-map-box[data-map]');
  function step(now) {
    raf = 0; const b = box(); if (!b || !fly) return;
    const t = Math.min(1, Math.max(0, (now - fly.t0) / fly.ms)), e = t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2; cam = fly.way.at(e); put(b);
    if (t < 1) { raf = requestAnimationFrame(step); return; }
    cam = fly.to; fly = null; put(b); b.classList.remove('fly'); arrive(b);
  }
  function arrive(b) {
    const s = b.querySelector('.tvm-spot'), m = b.querySelector('.tvm-mark'); if (still() || !s) return;
    s.animate([{ opacity: 0, translate: '0 .8rem' }, { opacity: 1, translate: '0 0' }], { duration: 520, easing: 'cubic-bezier(.2,.8,.2,1)' }); if (m) m.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 700, easing: 'ease-out' });
  }
  /* сменилась сама карта (стемнело, начался пожар): прежняя тает поверх новой */
  let base = '';
  function melt(b, same) {
    const im = b.querySelector('img'), was = base; base = im.src; if (!was || was === base || !same || still()) return;
    const old = new Image(); old.src = was; old.alt = ''; old.className = 'tvm-old'; im.after(old); old.animate([{ opacity: 1 }, { opacity: 0 }], { duration: 1400, easing: 'ease-in-out', fill: 'forwards' }).onfinish = () => old.remove();
  }
  const seen = new Set();                    // крупные картинки, которые уже проявились
  function mount() {
    const b = box(); if (!b) { key = goal = ''; fly = null; cam = { ...FULL }; return; }
    const to = b.dataset.focus ? JSON.parse(b.dataset.focus) : { ...FULL }, g = JSON.stringify(to), fresh = b.dataset.map !== key;
    melt(b, !fresh);
    if (fresh) { key = b.dataset.map; goal = ''; cam = { ...FULL }; fly = null; }
    if (g !== goal) {
      const quick = still() || (fresh && !b.dataset.focus); goal = g;
      if (quick) { cam = to; fly = null; } else { const way = path(cam, to, b.offsetWidth / b.offsetHeight); fly = { way, to, t0: performance.now() + (fresh ? 1100 : 0), ms: Math.min(3600, Math.max(1500, way.S * 1150)) }; }
    }
    const pic = b.querySelector('.tvm-close');
    if (pic && !seen.has(pic.src)) { const id = pic.src; pic.style.opacity = 0; pic.decode().catch(() => {}).then(() => { seen.add(id); pic.style.opacity = ''; if (!still()) pic.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 600, easing: 'ease-out' }); }); }
    b.classList.toggle('fly', !!fly); put(b); if (fly && !raf) raf = requestAnimationFrame(step);
  }
  window.TownTV = { mount, state: () => ({ ...cam, fly: !!fly }) };
  document.addEventListener('live:refreshed', mount); addEventListener('resize', () => { const b = box(); if (b) put(b); }); mount();
})();
