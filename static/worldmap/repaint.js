/* Экран «Карта» у Мастера: картинка нарисованной карты устарела (подвинули место, наступила осень) — рисуем её заново здесь же
   и отдаём на сайт. Рисование — те же файлы, что у редактора; они грузятся, только когда понадобились. */
(() => {
  'use strict';
  const wrap = document.querySelector('[data-cm][data-paint]');
  if (!wrap || !window.CampMap) return;
  const P = JSON.parse(wrap.dataset.paint);
  const idle = ms => new Promise(r => setTimeout(r, ms));
  let loaded = null, busy = false, tried = '';
  const load = () =>
    (loaded ||= (async () => {
      P.css.forEach(h => document.head.append(Object.assign(document.createElement('link'), { rel: 'stylesheet', href: h })));
      for (const src of P.js) await new Promise((ok, no) => document.head.append(Object.assign(document.createElement('script'), { src, onload: ok, onerror: no })));
    })());
  const world = async (url = CampMap.data().drawn.world) => {
    await load();
    const r = await fetch(url, { credentials: 'same-origin' });
    if (!r.ok) return null;
    const w = MAP.unpack(await r.arrayBuffer());
    w.roads = w.roads.filter(q => w.place(q.a) && w.place(q.b));
    MAP.roads(w);
    return w;
  };
  window.WorldPaint = { world };                                            // этим же рисованием пользуется обрывок карты (static/mapscrap.js)
  async function run() {
    const d = CampMap.data().drawn;
    if (busy || !d || !d.need.length || document.hidden || tried === d.sig + d.need[0]) return;
    busy = true;
    try {
      await idle(d.need[0] === d.season ? 1200 : 5000);                    // подряд двигают несколько мест — рисуем один раз
      const now = CampMap.data().drawn, season = now.need[0];
      if (season === undefined) return;
      tried = now.sig + season;
      const w = await world(now.world);
      if (!w) return;
      await MAPS.fonts(now.style, w);
      const cv = await MAPS.picture(w, now.style, { S: 2, season, stop: () => CampMap.data().drawn.sig !== now.sig });
      if (!cv) return;
      const f = new FormData();
      f.append('csrf_token', wrap.dataset.csrf);
      f.append('sig', now.sig);
      f.append('season', season);
      f.append('file', await new Promise(ok => cv.toBlob(ok, 'image/webp', 0.93)), 'map');
      const j = await (await fetch(now.picture, { method: 'POST', body: f, headers: { 'X-Requested-With': 'fetch' } })).json();
      if (j.ok) CampMap.set(await (await fetch(JSON.parse(wrap.dataset.urls).data, { credentials: 'same-origin', cache: 'no-store' })).json());
    } catch (_) {
      /* нет связи: попробуем, когда карта изменится снова */
    } finally {
      busy = false;
    }
  }
  setInterval(run, 1000);
})();
