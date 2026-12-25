/* Печать карты (templates/map_print.html): раскладывает картинку на один лист или на плакат. Нарисованную карту рисует заново —
   крупнее, чем на экране, и в выбранном стиле; загруженную печатает как есть, с подписями мест поверх. */
(() => {
  'use strict';
  const B = document.body.dataset, $ = s => document.querySelector(s), main = $('[data-sheets]'), state = $('[data-state]'), go = $('[data-go]');
  const labels = JSON.parse($('[data-labels]').textContent), spots = JSON.parse($('[data-spots]').textContent), SIZE = { A4: [297, 210], A3: [420, 297] }, EDGE = 8, LAP = 6; // мм: поле листа и нахлёст плаката
  const W = +B.w, H = +B.h, land = W >= H, V = s => ($(s) ? $(s).value : '');
  let pic = B.src, made = {}, turn = 0, world = null;

  MapFonts.add([...labels.all.fonts, ...(labels.eyes ? labels.eyes.fonts : [])]);
  const words = () => (V('[data-eyes-on]') && labels.eyes ? labels.eyes : labels.all).rows;
  function lay() {
    const paper = SIZE[V('[data-paper]')], [pw, ph] = land ? paper : [paper[1], paper[0]], n = +V('[data-n]'), iw = pw - 2 * EDGE, ih = ph - 2 * EDGE;
    const full = [iw * n - LAP * (n - 1), ih * n - LAP * (n - 1)], k = Math.min(full[0] / W, full[1] / H), w = W * k, h = H * k, ox = (full[0] - w) / 2, oy = (full[1] - h) / 2;
    $('#pagesize').textContent = `@page { size: ${V('[data-paper]')} ${land ? 'landscape' : 'portrait'}; margin: 0; }`;
    main.innerHTML = '';
    main.style.setProperty('--n', n);
    const px = (pw / 25.4) * 96;                                            // на экране плакат показываем целиком, на бумаге — в полный размер
    main.style.setProperty('--z', Math.min(1, (document.documentElement.clientWidth - 48 - 16 * (n - 1)) / (n * px)).toFixed(3));
    for (let j = 0; j < n; j++)
      for (let i = 0; i < n; i++) {
        const s = document.createElement('section'), win = document.createElement('div'), im = new Image();
        s.className = 'mpr-sheet';
        s.style.cssText = `width:${pw}mm;height:${ph - 0.2}mm`;
        win.className = 'mpr-win';
        win.style.cssText = `left:${EDGE}mm;top:${EDGE}mm;width:${iw}mm;height:${ih}mm`;
        im.src = pic; im.alt = B.title;
        const x = ox - i * (iw - LAP), y = oy - j * (ih - LAP);
        im.style.cssText = `left:${x}mm;top:${y}mm;width:${w}mm;height:${h}mm`;
        win.append(im);
        if (words().length) {                                             // надписи Мастера: на бумаге они такие же чёткие, как на экране
          const g = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
          g.setAttribute('viewBox', `0 0 ${W} ${H}`); g.style.cssText = `position:absolute;overflow:visible;left:${x}mm;top:${y}mm;width:${w}mm;height:${h}mm`;
          win.append(g); MapLabels.show(g, words(), W, H);
        }
        if (!made.own) spots.forEach(p => { const t = document.createElement('span'); t.className = 'mpr-spot'; t.style.cssText = `left:${x + p.x * w}mm;top:${y + p.y * h}mm`; t.textContent = p.title; win.append(t); });
        s.append(win);
        if (n > 1) { const t = document.createElement('small'); t.className = 'mpr-n'; t.textContent = `${B.title}: ряд ${j + 1}, лист ${i + 1}`; s.append(t); }
        main.append(s);
      }
  }
  async function paint() {
    const eyes = V('[data-eyes-on]'), style = V('[data-style]'), now = ++turn;
    if ($('[data-style]')) $('[data-style]').disabled = !!eyes;
    if (eyes || !B.world) { pic = eyes ? B.eyes : B.src; made.own = !!B.world; return lay(); }
    const S = +V('[data-n]') > 1 ? 4 : 3, key = style + S;
    if (!made[key]) {
      go.disabled = true;
      state.textContent = 'Рисую карту для печати…';
      if (!world) {
        world = MAP.unpack(await (await fetch(B.world, { credentials: 'same-origin' })).arrayBuffer());
        world.roads = world.roads.filter(q => world.place(q.a) && world.place(q.b));
        MAP.roads(world);
      }
      await MAPS.fonts(style, world);
      const cv = await MAPS.picture(world, style, { S, season: B.season, onStep: p => (state.textContent = `Рисую карту для печати: ${Math.round(p * 100)} %`), stop: () => now !== turn });
      if (!cv) return;
      made[key] = URL.createObjectURL(await new Promise(ok => cv.toBlob(ok, 'image/jpeg', 0.94)));
    }
    if (now !== turn) return;
    pic = made[key]; made.own = true;
    state.textContent = ''; go.disabled = false;
    lay();
  }
  document.querySelector('.mpr-top').addEventListener('change', e => (e.target.matches('[data-paper]') ? lay() : paint().catch(() => { state.textContent = 'Карта не нарисовалась. Обновите страницу.'; })));
  go.onclick = async () => { await MapLabels.ready(words()); await Promise.all([...main.querySelectorAll('img')].map(i => i.decode().catch(() => 0))); print(); };
  addEventListener('resize', lay);
  lay();
  paint().catch(() => { state.textContent = 'Печатается картинка с экрана: крупная не нарисовалась.'; go.disabled = false; });
})();
