/* Редактор карт: с чего начать (случайный мир сразу, виды суши, чистое море, картинка, файл), обводка картинки, файлы наружу.
   Холст и инструменты — editor.js (window.WM), обмен с azgaar.github.io — azgaar.js. */
(() => {
  'use strict';
  if (!window.WM) return;
  const { cfg, hooks } = WM,
    root = document.querySelector('[data-wm]'),
    $ = s => root.querySelector(s),
    { clamp, MW, MH, GW, GH, N } = MAP;
  const dlg = $('[data-wm-start]'),
    forms = $('[data-wm-forms]'),
    err = $('[data-wm-start-err]');
  let pick = 'one',
    worlds = {},
    first = false,
    draft = false, // случайный мир, который встретил Мастера: на сайте его ещё нет
    turn = 0,
    surface = null; // карта поверхности, под которой лежат эти пещеры

  /* ---------- «С чего начать» ---------- */
  const TILES = [...MAP.FORMS, ['sea', 'Чистое море', 'Другое']];
  forms.innerHTML =
    TILES.map(([k, n, part], i) => `${part === TILES[i - 1]?.[2] ? '' : `<h3>${part}</h3>`}<button type="button" role="radio" class="wm-tile" data-form="${k}" aria-checked="${k === pick}"><canvas width="400" height="250"></canvas><span>${n}</span></button>`).join('') +
    '<button type="button" class="wm-tile wm-tile-own" data-wm-pick="trace"><i><svg class="ic" aria-hidden="true"><use href="' + root.dataset.icons + '#u-image"/></svg></i><span>Обвести картинку</span></button>';
  const make = form => {
    if (form === 'under') return MAP.under((Math.random() * 1e6) | 0, surface);
    if (form !== 'sea') return MAP.random((Math.random() * 1e6) | 0, form);
    const w = new MAP.World();
    w.seed = (Math.random() * 1e6) | 0;
    w.title = 'Новые земли';
    return w;
  };
  async function roll() {
    const mine = ++turn;
    if (cfg.above && !surface) surface = await fetch(cfg.above).then(r => r.arrayBuffer()).then(MAP.unpack).catch(() => null);      // пещеры под картой: ходы — под её подземельями
    await MAPS.fonts('color');
    for (const [k] of TILES) {
      if (mine !== turn || !dlg.open) return;
      worlds[k] = make(k);
      const v = new MAPS.View(forms.querySelector(`[data-form="${k}"] canvas`), { S: 0.25, opt: { labels: 0, decor: 0 } });
      v.set(worlds[k], k === 'under' ? 'under' : 'color');
      if (k === pick) title();
      await new Promise(r => setTimeout(r, 0));
    }
  }
  const input = $('[data-wm-start-title]');
  let typed = false;
  input.addEventListener('input', () => (typed = !!input.value));
  const title = () => {
    if (!typed && worlds[pick]) input.value = ((first || draft) && cfg.name) || worlds[pick].title;
  };
  const oops = t => {
    err.textContent = t || '';
    err.hidden = !t;
  };
  function open(isFirst) {
    first = isFirst;
    typed = false;
    oops();
    dlg.showModal();
    if (!isFirst && !draft) {
      input.value = WM.w.title;
      typed = true;
      $('[data-wm-start-miles]').value = WM.w.miles;
    }
    if (!Object.keys(worlds).length || !isFirst) roll();
  }
  forms.addEventListener('click', e => {
    const b = e.target.closest('[data-form]');
    if (!b) return;
    pick = b.dataset.form;
    forms.querySelectorAll('[data-form]').forEach(q => q.setAttribute('aria-checked', q === b));
    title();
  });
  forms.addEventListener('dblclick', e => e.target.closest('[data-form]') && go());
  $('[data-wm-again]').onclick = roll;
  const miles = () => {
    const v = parseFloat($('[data-wm-start-miles]').value.replace(',', '.'));
    return v >= 1 && v <= 100000 ? v : 640;
  };
  async function begin(w, o = {}) {
    dlg.close();
    if (!!w.look.deep !== (WM.style === 'under')) o.style = w.look.deep ? 'under' : 'color';
    if (first || draft) {
      first = false;
      settle();
      await WM.start(w, { fresh: 1, ...o });
    } else {                                 // уже есть карта: новый мир ложится в неё, старый остаётся в отмене
      WM.keep();
      const ids = w.places.length ? Math.min(0, ...WM.w.places.map(p => p.id)) - 1 : 0, was = new Map(w.places.map((p, i) => [p.id, ids - i]));
      w.places.forEach(p => (p.id = was.get(p.id)));
      w.roads.forEach(r => ((r.a = was.get(r.a)), (r.b = was.get(r.b))));
      await WM.start(w, { keep: 1, ...o });
      WM.changed();
    }
  }
  async function go() {
    const w = worlds[pick] || make(pick);
    delete worlds[pick];
    w.title = input.value.trim() || w.title;
    w.miles = miles();
    await begin(w);
  }
  $('[data-wm-start-go]').onclick = go;

  /* ---------- новая карта встречает случайным миром ----------
     Пока его не тронули и не оставили, на сайте он не хранится: открыл, посмотрел, ушёл — лишней карты в кампании нет. */
  const bar = $('[data-wm-draft]'), status = $('[data-wm-state]');
  const settle = () => ((draft = false), (bar.hidden = true));
  async function greet() {
    const other = MAP.WHOLE.filter(k => k !== pick);
    pick = other[(Math.random() * other.length) | 0];
    forms.querySelectorAll('[data-form]').forEach(q => q.setAttribute('aria-checked', q.dataset.form === pick));
    $('[data-wm-draft-t]').textContent = MAP.FORMS.find(f => f[0] === pick)[1];
    await WM.start(make(pick));
    draft = true;
    bar.hidden = false;
  }
  new MutationObserver(() => draft && status.textContent && settle()).observe(status, { childList: true }); // первая же правка сохраняет мир
  $('[data-wm-reroll]').onclick = greet;
  $('[data-wm-kinds]').onclick = () => open(false);
  $('[data-wm-keep]').onclick = () => (WM.changed(), WM.save());
  $('[data-wm-start-no]').onclick = () => {
    if (first) location.href = cfg.back;
    else dlg.close();
  };
  dlg.addEventListener('cancel', e => {
    if (first) {
      e.preventDefault();
      location.href = cfg.back;
    }
  });
  dlg.addEventListener('click', e => {
    const k = e.target.closest('[data-wm-pick]')?.dataset.wmPick;
    if (k === 'trace') $('[data-wm-img]').click();
    if (k === 'file') $('[data-wm-file]').click();
  });

  /* ---------- из файла: свой .tmap или карта Azgaar ---------- */
  const unzip = async f => {
    const b = new Uint8Array(await f.arrayBuffer());
    return b[0] === 0x1f && b[1] === 0x8b ? new Response(new Blob([b]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer() : b.buffer;
  };
  /* карта Azgaar приехала: беды лежат не в файле мира, а на экране «Карта», поэтому новой карте они уходят отдельно и игрокам не видны */
  async function moved(w, fresh) {
    let woes = 0;
    for (const q of (fresh && cfg.mid && w.woes) || []) {
      const f = new FormData();
      for (const [k, v] of Object.entries({ csrf_token: cfg.csrf, act: 'add', k: q.k, n: q.n, show: 0, pts: JSON.stringify(q.pts) })) f.append(k, v);
      const j = await WM.post(cfg.picture.replace(/picture$/, 'woe'), f).catch(() => ({}));
      if (j.ok) woes++;
    }
    const n = w.roads.filter(r => r.sea).length;
    const list = [['мест', w.places.length], ['стран', w.lands.length], ['народов', w.folks.length], ['вер', w.faiths.length], ['дорог', w.roads.length - n], ['морских путей', n], ['бед', woes]].filter(q => q[1]).map(q => `${q[0]}: ${q[1]}`);
    WM.say(`Из файла — ${list.join(', ')}.${w.lands.some(l => l.r) ? ' Кто с кем враждует, появится после «Сделать фракциями» в «Странах».' : ''}`);
  }
  $('[data-wm-file]').addEventListener('change', async e => {
    const f = e.target.files[0];
    e.target.value = '';
    if (!f) return;
    oops();
    WM.wait('Читаю файл', 0.4);
    try {
      const buf = await unzip(f), own = new TextDecoder().decode(new Uint8Array(buf).slice(0, 5)) === 'TMAP1';
      const w = own ? MAP.unpack(buf) : await window.AZGAAR.read(new TextDecoder().decode(buf));
      w.title = w.title || f.name.replace(/\.\w+$/, '');
      if (own) {
        const was = new Map(w.places.map((p, i) => [p.id, -1 - i]));
        w.places.forEach(p => (p.id = was.get(p.id)));
        w.roads.forEach(r => ((r.a = was.get(r.a)), (r.b = was.get(r.b))));
      }
      const fresh = first || draft;
      await begin(w);
      if (!own) await moved(w, fresh);
    } catch (x) {
      if (dlg.open) oops(x.message || 'Файл не прочитался.');
      else WM.state(x.message || 'Файл не прочитался.', 1);
    }
    WM.wait(null);
  });

  /* ---------- обвести картинку: лежит поверх карты полупрозрачной; что с неё снять, решает trace.js ---------- */
  const img = $('.wm-trace');
  const PX = MW,
    PY = MH;
  async function picture(src, o = {}) {
    WM.wait('Открываю картинку', 0.4);
    img.src = src;
    const good = await img.decode().then(() => 1, () => 0);
    WM.wait(null);
    if (!good) return dlg.open ? oops('Картинка не открылась.') : WM.state('Картинка не открылась.', 1);
    const k = Math.min(MW / img.naturalWidth, MH / img.naturalHeight), w = img.naturalWidth * k, h = img.naturalHeight * k, x = (MW - w) / 2, y = (MH - h) / 2;
    const cv = Object.assign(document.createElement('canvas'), { width: PX, height: PY }), c = cv.getContext('2d', { willReadFrequently: true });
    c.drawImage(img, (x / MW) * PX, (y / MH) * PY, (w / MW) * PX, (h / MH) * PY);
    Object.assign(img.style, { inset: 'auto', left: x + 'px', top: y + 'px', width: w + 'px', height: h + 'px' });
    WM.trace.open({ px: c.getImageData(0, 0, PX, PY).data, img });
    if (dlg.open || draft) {
      const s = make('sea');
      s.title = input.value.trim() && typed ? input.value.trim() : o.title || 'Новая карта';
      s.miles = o.miles || miles();
      s.places = (o.places || []).map((p, i) => ({ ...p, id: -1 - i, x: x + p.x * w, y: y + p.y * h }));
      await begin(s);
    }
    WM.setGroup('land');
    WM.setTool('trace');
  }
  $('[data-wm-img]').addEventListener('change', async e => {
    const f = e.target.files[0], title = f && f.name.replace(/\.\w+$/, '').slice(0, 80);
    e.target.value = '';
    if (!f) return;
    try {
      WM.wait('Открываю картинку', 0.2);
      await picture(URL.createObjectURL(await MapImport.picture(f, cfg.csrf)), { title }); // SVG, PSD и TIFF — сперва в обычную картинку
    } catch (x) {
      WM.wait(null);
      dlg.open ? oops(x.message) : WM.state(x.message, 1);
    }
  });

  /* ---------- наружу: картинка, свой файл, файл для Azgaar ---------- */
  const give = (blob, ext) => {
    const a = Object.assign(document.createElement('a'), { href: URL.createObjectURL(blob), download: (WM.w.title || 'Карта').replace(/[\\/:*?"<>|]+/g, ' ').trim() + ext });
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 60000);
  };
  hooks.act = async k => {
    if (k === 'start') open(false);
    if (k === 'trace') WM.trace.on ? WM.setGroup('land') || WM.setTool('trace') : $('[data-wm-img]').click();
    if (k === 'file') give(new Blob([MAP.pack(WM.w)]), '.tmap');
    if (k === 'azgaar') give(new Blob([window.AZGAAR.write(WM.w)], { type: 'text/plain' }), '.map');
    if (k === 'png') {
      WM.wait('Рисую картинку', 0.02);
      const cv = await MAPS.picture(WM.w, WM.style, { S: 2.5, season: WM.season, onStep: p => WM.wait('Рисую картинку', p) });
      WM.wait(null);
      cv.toBlob(b => give(b, '.png'), 'image/png');
    }
  };
  /* ---------- новая карта из готовой: регион или пещеры под ней ---------- */
  async function grow() {
    const { how, world, box } = cfg.from;
    WM.wait(how === 'region' ? 'Увеличиваю кусок карты' : 'Копаю пещеры', 0.2);
    try {
      const up = MAP.unpack(await fetch(world).then(r => (r.ok ? r.arrayBuffer() : Promise.reject(new Error('Карта не открылась. Обновите страницу.')))));
      await new Promise(r => setTimeout(r, 30));
      let w;
      if (how === 'region') {
        w = MAP.region(up, box.map((v, i) => v * (i % 2 ? MH : MW)));
        const main = w.places.slice().sort((a, b) => (b.cap || 0) - (a.cap || 0) || (b.k === 'city') - (a.k === 'city')).find(p => !p.hidden), land = w.names.find(n => n.k !== 'sea');
        w.title = main ? main.t + ' и окрестности' : land ? land.t : up.title + ': край';
        const was = new Map(w.places.map((p, i) => [p.id, -1 - i]));
        w.places.forEach(p => (p.id = was.get(p.id)));
        w.roads.forEach(r => ((r.a = was.get(r.a)), (r.b = was.get(r.b))));
      } else {
        surface = up;
        w = MAP.under((Math.random() * 1e6) | 0, up, cfg.name);
      }
      WM.wait('Рисую', 0.7);
      await WM.start(w, { fresh: 1 });
      if (how === 'region') WM.say('Регион готов. Дорисуйте то, чего на большой карте не было видно.');
    } catch (x) {
      WM.state(x.message || 'Карта не открылась.', 1);
    }
    WM.wait(null);
  }

  if (cfg.mid) WM.load();
  else if (cfg.from) grow();
  else if (!cfg.trace && !cfg.link) greet();
  else {
    open(true);
    if (cfg.trace) picture(cfg.trace.src, cfg.trace);
  }
})();
