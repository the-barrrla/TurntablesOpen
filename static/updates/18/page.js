/* Патчноут: ролики играют, пока видны; слайдер «было и стало»; снимок крупно; строка глав показывает, где вы. */
{
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const calm = matchMedia('(prefers-reduced-motion: reduce)').matches;

  // ролики
  const vids = $$('video');
  if (calm || !('IntersectionObserver' in window)) vids.forEach(v => { v.controls = true; });
  else {
    const watch = new IntersectionObserver(es => es.forEach(e => {
      const v = e.target;
      if (!e.isIntersecting) { v.pause(); return; }
      const p = v.play(); if (p) p.catch(() => { v.controls = true; });
    }), {threshold: .3});
    vids.forEach(v => watch.observe(v));
  }

  // слайдеры
  $$('.cbox').forEach(b => {
    const r = b.querySelector('input'), set = () => b.style.setProperty('--p', r.value + '%');
    r.addEventListener('input', set); set();
  });

  // крупно
  const z = document.getElementById('zoom'), big = z.querySelector('img');
  document.addEventListener('click', e => {
    const i = e.target.closest('.im img'); if (!i) return;
    big.src = i.currentSrc || i.src; big.alt = i.alt; big.classList.toggle('tall', i.naturalHeight > i.naturalWidth * 1.15); z.showModal(); z.scrollTo(0, 0);
  });
  z.addEventListener('click', () => z.close());

  // где вы сейчас
  const strip = document.querySelector('.strip .rail'), links = new Map($$('.strip a').map(a => [a.hash.slice(1), a]));
  // края ленты тускнеют только там, где дальше есть главы
  const go = $$('.strip button'), ends = () => {
    const x = strip.scrollLeft, m = strip.scrollWidth - strip.clientWidth, l = x > 2, r = x < m - 2;
    strip.style.setProperty('--l', l ? '2.5rem' : '0rem'); strip.style.setProperty('--r', r ? '2.5rem' : '0rem'); go[0].disabled = !l; go[1].disabled = !r;
  };
  go.forEach(b => b.addEventListener('click', () => strip.scrollBy({left: b.dataset.go * strip.clientWidth * .8, behavior: calm ? 'auto' : 'smooth'})));
  strip.addEventListener('scroll', ends, {passive: true}); addEventListener('resize', ends); ends();
  let now = null;
  const mark = id => {
    if (id === now) return; now = id;
    links.forEach((a, k) => k === id ? a.setAttribute('aria-current', 'true') : a.removeAttribute('aria-current'));
    const a = links.get(id); if (a) strip.scrollTo({left: a.offsetLeft - strip.clientWidth / 2 + a.offsetWidth / 2, behavior: calm ? 'auto' : 'smooth'});
  };
  const secs = $$('main > section');
  let tick = 0;
  const where = () => { tick = 0; const y = innerHeight * .4; let id = null; for (const s of secs) if (s.getBoundingClientRect().top < y) id = s.id; mark(id); };
  addEventListener('scroll', () => { if (!tick) tick = requestAnimationFrame(where); }, {passive: true});
  where();
}
