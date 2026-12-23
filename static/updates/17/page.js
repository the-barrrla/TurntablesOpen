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
  const strip = document.querySelector('.strip div'), links = new Map($$('.strip a').map(a => [a.hash.slice(1), a]));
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
