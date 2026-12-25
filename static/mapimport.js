/* Карта из векторного файла (SVG) или из Фотошопа (PSD). Названия, если они сохранены текстом, достаются отдельно и становятся надписями
   карты: их можно двигать, править и писать другим шрифтом (static/maplabels.js). SVG разбирает сам браузер, PSD — сайт (turntables/psd_text.py).
     <input type="file" data-svg="labels"> — окно с картой и выбором, что делать с названиями
     <input type="file" data-svg="pic">    — сразу картинка, названия остаются на ней
     MapImport.picture(file, csrf) → Promise<File> — SVG, PSD, TIFF, BMP картинкой, которую браузер покажет; остальные файлы как есть
   Файл чужой, поэтому открывается в рамке без скриптов и без сети. TIFF и BMP читает сайт: turntables/pic_import.py. */
window.MapImport = (() => {
  'use strict';
  const LONG = 4096, MOST = 1000, W = 1000, UNIT = { px: 1, pt: 4 / 3, pc: 16, mm: 96 / 25.4, cm: 96 / 2.54, in: 96 };
  const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
  const ic = n => `<svg class="ic" aria-hidden="true"><use href="${(window.MUSIC && MUSIC.icons) || '/static/icons.svg'}#${n}"/></svg>`;
  const plural = (n, a, b, c) => (n % 10 === 1 && n % 100 !== 11 ? a : n % 10 > 1 && n % 10 < 5 && (n % 100 < 12 || n % 100 > 14) ? b : c);
  const deg = r => (r * 180) / Math.PI, turn = d => ((((d + 180) % 360) + 360) % 360) - 180, len = v => { const m = /^\s*([\d.]+)\s*([a-z]*)\s*$/i.exec(v || ''); return m && (UNIT[m[2].toLowerCase() || 'px'] || 0) * m[1]; };
  const isSvg = f => /\.svgz?$/i.test(f.name) || f.type === 'image/svg+xml';
  const isPsd = f => /\.psd$/i.test(f.name);
  const isRaw = f => /\.(psd|tiff?|bmp|avif|jfif)$/i.test(f.name);

  /* ---------- файл → дерево SVG без скриптов ---------- */
  async function parse(file) {
    let raw = await file.arrayBuffer(), b = new Uint8Array(raw);
    if (b[0] === 0x1f && b[1] === 0x8b) b = new Uint8Array(await new Response(new Blob([raw]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer());
    const head = String.fromCharCode(...b.slice(0, 200)), code = b[0] === 0xff && b[1] === 0xfe ? 'utf-16le' : b[0] === 0xfe && b[1] === 0xff ? 'utf-16be' : (/encoding=["']([\w-]+)/.exec(head) || [])[1] || 'utf-8';
    let text;
    try { text = new TextDecoder(code).decode(b); } catch { text = new TextDecoder().decode(b); }
    let root = new DOMParser().parseFromString(text, 'image/svg+xml').documentElement;
    if (root.localName !== 'svg' || root.querySelector('parsererror')) root = new DOMParser().parseFromString(text, 'text/html').querySelector('svg');      // мелкие ошибки разметки страница прощает, а строгий разбор нет
    if (!root) throw new Error('Не получилось прочитать SVG.');
    root.querySelectorAll('script, foreignObject, iframe, object, embed, audio, video').forEach(n => n.remove());
    for (const n of [root, ...root.querySelectorAll('*')]) for (const a of [...n.attributes]) if (/^on/i.test(a.name)) n.removeAttribute(a.name);
    const lost = [...root.querySelectorAll('image')].filter(n => !/^data:/i.test((n.getAttribute('href') || n.getAttributeNS('http://www.w3.org/1999/xlink', 'href') || '').trim())).length;
    const box = (root.getAttribute('viewBox') || '').trim().split(/[\s,]+/).map(Number), own = [len(root.getAttribute('width')), len(root.getAttribute('height'))];
    if (box.length !== 4 || !box.every(Number.isFinite) || !(box[2] > 0 && box[3] > 0)) {
      if (!own[0] || !own[1]) throw new Error('В этом SVG не указан размер карты. Сохраните его заново или выгрузите PNG.');
      root.setAttribute('viewBox', `0 0 ${own[0]} ${own[1]}`);
      box.splice(0, 9, 0, 0, own[0], own[1]);
    }
    root.setAttribute('preserveAspectRatio', 'none');
    return { root, lost, ratio: box[3] / box[2], size: Math.max(own[0] || 0, own[1] || 0, box[2], box[3]) };
  }

  /* ---------- картинка ---------- */
  async function raster(s, long = Math.min(8192, Math.max(LONG, s.size))) {
    const w = Math.round(s.ratio > 1 ? long / s.ratio : long), h = Math.round(w * s.ratio), one = s.root.cloneNode(true);
    one.setAttribute('width', w); one.setAttribute('height', h);
    const url = URL.createObjectURL(new Blob([new XMLSerializer().serializeToString(one)], { type: 'image/svg+xml' })), im = new Image(w, h), cv = document.createElement('canvas');
    try { im.src = url; await im.decode(); } catch { throw new Error('Браузер не смог нарисовать этот SVG. Выгрузите карту в PNG.'); } finally { setTimeout(() => URL.revokeObjectURL(url), 1000); }
    cv.width = w; cv.height = h;
    const c = cv.getContext('2d'); c.fillStyle = '#fff'; c.fillRect(0, 0, w, h); c.drawImage(im, 0, 0, w, h);
    return cv;
  }
  async function toFile(cv, name) {
    const b = await new Promise(r => cv.toBlob(r, 'image/webp', 0.93)), ext = b.type === 'image/webp' ? 'webp' : 'png';
    return new File([b], name.replace(/\.\w+$/, '') + '.' + ext, { type: b.type });
  }

  /* ---------- названия: где стоит каждая буква, говорит сам браузер ---------- */
  async function frame(s) {
    const f = document.createElement('iframe');
    f.setAttribute('sandbox', 'allow-same-origin'); f.setAttribute('aria-hidden', 'true'); f.tabIndex = -1;
    f.style.cssText = `position: fixed; left: -${W * 3}px; top: 0; width: ${W}px; height: ${Math.ceil(W * s.ratio)}px; border: 0`;
    f.srcdoc = `<!doctype html><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; img-src data:; font-src data:"><body style="margin: 0">`;
    await new Promise(r => { f.onload = r; document.body.append(f); });
    const d = f.contentDocument, svg = d.importNode(s.root, true);
    svg.setAttribute('width', W); svg.setAttribute('height', W * s.ratio); svg.style.cssText += '; display: block; position: static; width: auto; height: auto; max-width: none';
    d.body.append(svg);
    await Promise.race([d.fonts ? d.fonts.ready : 0, new Promise(r => setTimeout(r, 2000))]);
    return { f, svg, win: f.contentWindow };
  }
  /* буквы текста в том порядке, в каком их считает браузер: лишние пробелы он выбрасывает */
  function letters(t, n) {
    const all = [], walk = d => { for (const k of d.childNodes) k.nodeType === 3 || k.nodeType === 4 ? all.push(...[...Array(k.data.length).keys()].map(i => [k.data[i], d])) : k.nodeType === 1 && !/^(title|desc|metadata)$/.test(k.localName) && walk(k); };
    walk(t);
    const trim = L => { const o = []; for (const [c, d] of L) { const g = /\s/.test(c) ? ' ' : c; if (g === ' ' && (!o.length || o[o.length - 1][0] === ' ')) continue; o.push([g, d]); } while (o.length && o[o.length - 1][0] === ' ') o.pop(); return o; };
    const ways = [trim(all), trim(all.filter(q => !/[\r\n]/.test(q[0]))), all.filter(q => !/[\r\n]/.test(q[0])), all.map(([c, d]) => [/\s/.test(c) ? ' ' : c, d])];
    return ways.find(w => w.length === n) || ways.find(w => w.length > n)?.slice(0, n) || ways[0];
  }
  const hex = (v, d) => { const m = /rgba?\(([^)]+)\)/.exec(v || ''); if (!m) return d; const q = m[1].split(/[\s,/]+/).map(parseFloat); return q[3] === 0 ? d : '#' + q.slice(0, 3).map(x => Math.round(x).toString(16).padStart(2, '0')).join(''); };
  function words(fr) {
    const { svg, win } = fr, runs = [];
    let run = null, prev = null;
    [...svg.querySelectorAll('text')].forEach((t, k) => {
      prev = prev && { ...prev, far: 1 };
      if (t.closest('defs, symbol, pattern, marker, mask, clipPath') || !t.getClientRects().length) return;
      let n = 0, M = null, dim = 1;
      try { n = t.getNumberOfChars(); M = t.getScreenCTM(); } catch { return; }
      for (let e = t; e && e !== svg.parentNode; e = e.parentElement) { const c = win.getComputedStyle(e); dim *= +c.opacity; if (c.display === 'none') dim = 0; }
      if (!n || !M || dim < 0.06) return;
      const L = letters(t, n), lift = Math.atan2(M.b, M.a), zoom = Math.sqrt(Math.abs(M.a * M.d - M.b * M.c)), to = p => [M.a * p.x + M.c * p.y + M.e, M.b * p.x + M.d * p.y + M.f], styles = new Map();
      for (let i = 0; i < Math.min(n, L.length); i++) {
        const [ch, own] = L[i];
        if (!styles.has(own)) styles.set(own, win.getComputedStyle(own));
        const cs = styles.get(own);
        if (cs.visibility === 'hidden') continue;
        let A, B, r;
        try { A = to(t.getStartPositionOfChar(i)); B = to(t.getEndPositionOfChar(i)); r = lift + (t.getRotationOfChar(i) * Math.PI) / 180; } catch { continue; }
        const s = parseFloat(cs.fontSize) * zoom, q = { ch, A, B, r, s, cs, k, dim };
        if (!(s > 0)) continue;
        if (prev) {                                            // та же строка? Между соседними текстами мерка строже: так склеиваются буквы, разложенные поодиночке
          const dx = A[0] - prev.B[0], dy = A[1] - prev.B[1], u = [Math.cos(prev.r), Math.sin(prev.r)], on = (dx * u[0] + dy * u[1]) / prev.s, off = Math.abs(dx * u[1] - dy * u[0]) / prev.s, f = prev.far, air = (parseFloat(cs.letterSpacing) || 0) / (parseFloat(cs.fontSize) || 1);
          const same = f ? off < 0.12 && on > -0.4 && on < 0.45 && Math.abs(s / prev.s - 1) < 0.05 && prev.cs.fill === cs.fill && prev.cs.fontFamily === cs.fontFamily && Math.abs(turn(deg(r - prev.r))) < 25 : off < 0.5 && on > -0.6 && on < 2.2 + air;
          if (!same) run = null;
          else if (on > (f ? 0.16 : 0.45) + Math.max(0, air) && ch !== ' ' && prev.ch !== ' ') run.push({ ...prev, ch: ' ', A: prev.B, B: A });
        }
        if (!run) runs.push((run = []));
        run.push(q); prev = q;
      }
    });
    return runs.map(r => { while (r.length && r[0].ch === ' ') r.shift(); while (r.length && r[r.length - 1].ch === ' ') r.pop(); return r; }).filter(r => r.length && r.some(q => /[\p{L}\p{N}]/u.test(q.ch)));
  }
  /* строка букв → надпись карты: середина, наклон, изгиб, размер, цвет, обводка */
  function label(r, H) {
    const s = r.map(q => q.s).sort((a, b) => a - b)[r.length >> 1], main = r.find(q => Math.abs(q.s - s) < 0.01) || r[0], cs = main.cs, up = cs.textTransform, A = r[0].A, B = r[r.length - 1].B;
    let t = r.map(q => q.ch).join('').replace(/\s+/g, ' ').normalize('NFC');
    if (up === 'uppercase') t = t.toUpperCase(); else if (up === 'lowercase') t = t.toLowerCase(); else if (up === 'capitalize') t = t.replace(/(^|\s)(\S)/g, (_, a, b) => a + b.toUpperCase());
    const n = r.length, chord = Math.hypot(B[0] - A[0], B[1] - A[1]) || s * 0.5, a = n > 1 || chord > s * 0.1 ? Math.atan2(B[1] - A[1], B[0] - A[0]) : r[0].r;
    let b = n > 2 ? (turn(deg(r[n - 1].r - r[0].r)) * n) / (n - 1) : 0;
    if (Math.abs(b) < 4) b = 0;
    const half = (Math.abs(b) * Math.PI) / 360, R = half ? chord / 2 / Math.sin(half) : 0, sag = half ? R * (1 - Math.cos(half)) * Math.sign(b) : 0, drop = 0.34 * s, n0 = [Math.sin(a), -Math.cos(a)];
    const x = (A[0] + B[0]) / 2 + n0[0] * (sag + drop), y = (A[1] + B[1]) / 2 + n0[1] * (sag + drop), fill = hex(cs.fill), stroke = parseFloat(cs.strokeWidth) > 0 && +cs.strokeOpacity > 0.1 ? hex(cs.stroke) : undefined, thick = ((parseFloat(cs.strokeWidth) || 0) / (parseFloat(cs.fontSize) || 1)) * 100;
    return { t: t.slice(0, 80), x: x / W, y: y / H, s, a: turn(deg(a)), b, long: half ? R * half * 2 : chord, c: fill || stroke || '#2b1b0c', h: fill && stroke && stroke !== fill ? stroke : '', hw: Math.min(60, thick), w: +cs.fontWeight >= 600 ? 1 : 0, i: /italic|oblique/.test(cs.fontStyle) ? 1 : 0, o: Math.max(15, Math.round(100 * main.dim * (+cs.fillOpacity || 1))), sp: 0, fam: cs.fontFamily, ks: [...new Set(r.map(q => q.k))] };
  }
  /* обводку часто делают вторым текстом под первым: такая пара — одна надпись */
  function pairs(rows, H) {
    const out = [];
    for (const l of rows) {
      const low = out.find(q => q.t === l.t && Math.hypot((q.x - l.x) * W, (q.y - l.y) * H) < q.s * 0.35 && Math.abs(q.s / l.s - 1) < 0.1);
      if (!low) { out.push(l); continue; }
      const halo = low.h || (low.c !== l.c ? low.c : ''), hw = low.h || low.hw > 2 ? low.hw : 14;
      Object.assign(low, l, { h: l.h || halo, hw: l.h ? l.hw : halo ? Math.max(8, Math.min(60, hw)) : 0, ks: [...low.ks, ...l.ks] });
    }
    return out;
  }

  /* ---------- шрифты ---------- */
  const plain = s => s.toLowerCase().replace(/["']/g, '').trim(), tight = s => plain(s).replace(/[-_ ]?(regular|bold|italic|medium|light|semibold|black|roman|book|mt|ps)+$/g, '').replace(/[^a-zа-яё0-9]/g, '');
  const LIKE = [[/script|hand|brush|calli|cursive|comic|marker|segoe ?print|ink ?free|mistral|pacifico|lobster/, 'caveat'], [/gothic ?(?!sans)|fraktur|blackletter|uncial|medieval|textur|old ?english|luminari|pirata/, 'ruslandisplay'], [/trajan|cinzel|imprint|capitals|small ?caps/, 'cormorantsc'],
    [/mono|courier|consol/, 'ptmono'], [/arial|helvet|sans|roboto|verdana|calibri|tahoma|segoe|myriad|lato|futura|gill|univers|frutiger|trebuchet|candara|corbel|impact/, 'ptsans'], [/times|georgia|garamond|caslon|baskerville|minion|palatino|book ?antiqua|cambria|constantia|serif/, 'ptserif']];
  function match(fam, text, all) {
    const names = fam.split(',').map(plain).filter(Boolean), can = f => f && !MapFonts.lacks(f.id, text);
    for (const n of names) { const f = all.find(q => tight(q.n) === tight(n)); if (can(f)) return f.id; }
    for (const n of names) { const g = LIKE.find(q => q[0].test(n) && all.some(f => f.id === q[1])); if (g) return g[1]; }
    return MapFonts.FIRST;
  }
  /* шрифт другой, а место на карте то же: надпись растягиваем разрядкой или чуть уменьшаем */
  function fit(l) {
    const o = { ...l, s: l.s0, sp: 0 }, n = [...l.t].length, w = MapLabels.box({ ...o, b: 0 }, W).w;
    if (w > l.long * 1.1) o.s = Math.max(3, (l.s0 * l.long * 1.1) / w); else if (n > 1 && w < l.long * 0.9) o.sp = Math.min(200, ((l.long - w) / (n - 1) / l.s0) * 100);
    return o;
  }

  async function read(file) {
    const s = await parse(file), H = W * s.ratio, src = [...s.root.querySelectorAll('text')], fr = await frame(s);
    let rows = [];
    try { rows = pairs(words(fr).map(r => label(r, H)), H).filter(l => l.x > -0.02 && l.x < 1.02 && l.y > -0.02 && l.y < 1.02 && l.s >= 1); } finally { fr.f.remove(); }
    if (rows.length) await MapFonts.list().catch(() => 0);
    if (rows.length > MOST) { const min = rows.map(l => l.s).sort((a, b) => b - a)[MOST]; rows = rows.filter(l => l.s > min).slice(0, MOST); }      // мелочь сверх тысячи останется на картинке
    rows.forEach(l => (l.s0 = Math.max(3, l.s)));
    return { ...s, H, src, rows };
  }
  /* PSD: сайт присылает названия и карту без букв. Текста в файле нет — просто картинку */
  async function readPsd(file, csrf) {
    const r = await send(file, csrf, 1), b = await r.blob();
    if (!/octet-stream/.test(r.headers.get('content-type') || '')) return { pic: b };
    const n = new DataView(await b.slice(0, 4).arrayBuffer()).getUint32(0), d = JSON.parse(await b.slice(4, 4 + n).text()), at = 4 + n, pic = (x, y) => b.slice(x, y, 'image/webp');
    await MapFonts.list().catch(() => 0);
    d.rows.forEach(l => { l.sp = 0; l.t = l.t.normalize('NFC'); l.s0 = Math.max(3, l.s); });
    return { rows: d.rows, long: d.long, ratio: d.h / d.w, lost: 0, full: pic(at, at + d.full), clean: pic(at + d.full) };
  }
  async function small(blob) {
    const im = await createImageBitmap(blob), k = Math.min(1, 1600 / Math.max(im.width, im.height)), cv = document.createElement('canvas');
    cv.width = Math.round(im.width * k); cv.height = Math.round(im.height * k);
    const c = cv.getContext('2d'); c.imageSmoothingQuality = 'high'; c.drawImage(im, 0, 0, cv.width, cv.height); im.close();
    return cv;
  }
  /* та же карта без текстов, которые стали надписями; текст, из которого взято не всё, остаётся как был */
  function bare(s) {
    const gone = new Set(s.rows.flatMap(l => l.ks)), one = s.root.cloneNode(true);
    [...one.querySelectorAll('text')].forEach((t, k) => gone.has(k) && t.remove());
    return { ...s, root: one };
  }

  /* ---------- окно ---------- */
  let dlg = null, now = null;
  function make() {
    dlg = document.createElement('dialog');
    dlg.className = 'modal modal-lg mi-dlg';
    dlg.setAttribute('aria-labelledby', 'mi-t');
    document.body.append(dlg);
    dlg.addEventListener('click', e => {
      const m = e.target.closest('[data-mi]');
      if (m) { now.mode = m.dataset.mi; draw(); }
      if (e.target.closest('[data-mf-font]')) MapFontPick.open({ value: now.font, text: now.s.rows[0].t, none: 'Похожие на шрифты файла', done: async id => { now.font = id; await dress(); draw(); } });
      if (e.target.closest('[data-mi-go]')) go(e.target.closest('button'));
    });
    dlg.addEventListener('close', () => { const n = now; now = null; if (n && !n.sent) { n.input.value = ''; n.input.dispatchEvent(new Event('change', { bubbles: true })); } });
  }
  async function dress() {
    const all = (await MapFonts.list()).fonts;
    now.s.rows.forEach(l => (l.f = now.font || match(l.fam, l.t, all)));
    now.site = new Set(all.map(f => tight(f.n)));
    await MapLabels.ready(now.s.rows);
    now.rows = now.s.rows.map(fit);
  }
  function draw() {
    const { s, mode, font } = now, n = s.rows.length, fams = [...new Set(s.rows.map(l => l.fam.split(',')[0].replace(/["']/g, '').trim()))].slice(0, 6), can = mode === 'labels', bad = can ? s.rows.filter(l => MapFonts.lacks(l.f, l.t)).length : 0;
    const away = font ? [] : fams.filter(n => !/^(sans-)?serif$|^monospace$/i.test(n) && !now.site.has(tight(n)));
    const way = (k, t, note) => `<button type="button" role="radio" class="plate" data-mi="${k}" aria-checked="${mode === k}"><b>${t}</b><small>${note}</small></button>`;
    dlg.innerHTML = `<h2 id="mi-t">Карта из ${s.clean ? 'PSD' : 'SVG'}</h2><div class="mi-in"><canvas class="mi-pic" role="img" aria-label="Как будет выглядеть карта"></canvas><div class="mi-side"><p class="mi-num"><b>${n}</b> ${plural(n, 'название', 'названия', 'названий')} в файле</p>
      <div class="mi-ways" role="radiogroup" aria-label="Что сделать с названиями">${way('labels', 'Сделать надписями', 'Можно двигать, править и менять шрифт')}${way('pic', 'Оставить на картинке', 'Как в файле, поправить нельзя')}</div>
      ${can ? `<div class="ml-l"><span>Шрифт надписей</span><button type="button" class="ml-font" data-mf-font><b${font ? ` style="font-family: ${esc(MapFonts.stack(font))}">${esc(MapFonts.name(font))}` : ' class="mf-none">Похожие на шрифты файла'}</b>${ic('u-chev-r')}</button><small class="mi-fams">В файле: ${esc(fams.join(', '))}.${away.length ? `<br>${away.length === fams.length ? 'На сайте таких нет' : `Нет на сайте: ${esc(away.join(', '))}`}, взяты похожие. Свой шрифт можно добавить кнопкой выше.` : ''}</small></div>${bad ? `<p class="ml-lack">${ic('u-warning')}В этом шрифте не все буквы.</p>` : ''}` : ''}
      ${s.long ? `<p class="mi-note">${s.long} ${plural(s.long, 'длинный текст останется', 'длинных текста останутся', 'длинных текстов останутся')} на картинке.</p>` : ''}
      ${s.lost ? `<p class="ml-lack">${ic('u-warning')}Картинок отдельно от файла: ${s.lost}. На карту они не попадут.</p>` : ''}</div></div>
      <div class="row cm-dlg-foot"><button type="button" class="btn btn-ghost" data-close-dialog>Отмена</button><button type="button" class="btn" data-mi-go>Загрузить</button></div>`;
    const cv = dlg.querySelector('.mi-pic'), base = can ? now.clean : now.full, c = cv.getContext('2d');
    cv.width = base.width; cv.height = base.height; c.drawImage(base, 0, 0);
    if (can) MapLabels.paint(c, now.rows, cv.width, cv.height);
  }
  async function go(b) {
    const { s, mode, input, name } = now, form = input.form, can = mode === 'labels';
    b.disabled = true; b.textContent = 'Рисую…';
    try {
      const file = s.clean ? webpFile(can ? s.clean : s.full, name) : await toFile(await raster(can ? bare(s) : s), name);
      put(input, file);
      let h = form.querySelector('input[name=labels]');
      if (!h) form.append((h = Object.assign(document.createElement('input'), { type: 'hidden', name: 'labels' })));
      h.value = can ? JSON.stringify(now.rows.map(({ t, x, y, s, a, b, sp, c, h, hw, w, i, o, f }) => ({ t, x, y, s, a, b, sp, c, h, hw, w, i, o, f }))) : '';
      named(form, name);
      now.sent = 1; dlg.close(); form.requestSubmit();
    } catch (x) { b.disabled = false; b.textContent = 'Загрузить'; window.Toast && Toast.error(x.message); }
  }
  const named = (form, name) => { const t = form.elements.title; if (t && !t.value.trim()) t.value = name.replace(/\.\w+$/, '').replace(/[_]+/g, ' ').slice(0, 80); };
  function put(input, file) { const d = new DataTransfer(); d.items.add(file); input.files = d.files; }

  /* ---------- выбор файла ---------- */
  document.addEventListener('change', async e => {
    const input = e.target, f = input.matches && input.matches('input[type=file][data-svg]') && input.files[0];
    if (!f) return;
    const old = input.form && input.form.querySelector('input[name=labels]'); if (old) old.value = '';
    const psd = isPsd(f) && input.dataset.svg === 'labels' && input.form;
    if (!isSvg(f) && !psd) return;
    const zone = input.closest('.dz') || input, size = zone.querySelector('.dz-size'); zone.classList.add('busy'); zone.setAttribute('aria-busy', 'true'); if (size) size.textContent = 'читаю…';
    try {
      const s = psd ? await readPsd(f, input.form.elements.csrf_token.value) : input.dataset.svg === 'labels' ? await read(f) : await parse(f);
      if (s.rows && s.rows.length) {
        if (!dlg) make();
        now = { s, input, name: f.name, mode: 'labels', font: '' };
        [now.full, now.clean] = psd ? [await small(s.full), await small(s.clean)] : [await raster(s, 1600), await raster(bare(s), 1600)];
        await dress(); draw(); dlg.showModal();
      } else {
        put(input, psd ? webpFile(s.pic, f.name) : await toFile(await raster(s), f.name));
        if (input.form) named(input.form, f.name);
        if (s.lost && window.Toast) Toast.info('Картинки, которые лежат отдельно от файла, на карту не попали.');
        input.dispatchEvent(new Event('change', { bubbles: true }));
      }
    } catch (x) { input.value = ''; input.dispatchEvent(new Event('change', { bubbles: true })); window.Toast && Toast.error(x.message || 'Не получилось прочитать файл.'); }
    zone.classList.remove('busy'); zone.removeAttribute('aria-busy');
  });

  const webpFile = (blob, name) => new File([blob], name.replace(/\.\w+$/, '') + '.webp', { type: 'image/webp' });
  async function send(file, csrf, text) {
    const d = new FormData(); d.set('csrf_token', csrf); if (text) d.set('text', '1'); d.set('file', file);
    const r = await fetch('/maps/convert', { method: 'POST', body: d, credentials: 'same-origin', headers: { 'X-Requested-With': 'fetch' } });
    if (/json/.test(r.headers.get('content-type') || '')) throw new Error((await r.json()).error);
    if (!r.ok) throw new Error('Картинка не открылась.');
    return r;
  }
  async function picture(file, csrf) {
    if (isSvg(file)) return toFile(await raster(await parse(file)), file.name);
    if (!isRaw(file)) return file;
    return webpFile(await (await send(file, csrf)).blob(), file.name);
  }
  return { read, raster, bare, picture };
})();
