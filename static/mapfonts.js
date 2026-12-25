/* Шрифты для карт: какие известны странице и как их загрузить. Список приходит вместе с картой (turntables/map_fonts.py), файл
   шрифта грузится, только когда им что-то написано. Холст и расчёт дуги сами шрифта не ждут, поэтому сначала load, потом рисуем.
     MapFonts.add([{id, n, css, href}])    — запомнить описания
     MapFonts.stack(id)                    — чем писать: "'Kurale', Georgia, serif"
     MapFonts.load([id, …]) → Promise      — подождать файлы; больше четырёх секунд не ждёт
     MapFonts.lacks(id, text)              — какие русские буквы текста шрифт не умеет: «Жж»; у шрифтов сайта пусто
     MapFonts.list() → Promise             — весь список с сайта, его видит только Мастер
   Нарисованные карты (static/worldmap/draw.js, static/townmap/draw.js) помнят только номера шрифтов:
     MapFonts.need([id, …]) → Promise      — узнать описания незнакомых и загрузить всё
     MapFonts.dress(холст, id)             — любой font этого холста получает семейство id; размер, наклон и жирность — от стиля карты
     MapFonts.pen(холст, id, рисовать)     — то же на одну подпись
   Свои шрифты Мастера (turntables/own_fonts.py) описаны так же, ещё с miss — буквами, которых в них нет. */
window.MapFonts = (() => {
  'use strict';
  const FIRST = 'alegreya', known = {}, wait = {};
  let every = null;
  const add = list => (list || []).forEach(f => { if (known[f.id] && known[f.id].href !== f.href) delete wait[f.id]; known[f.id] = f; });
  const drop = id => { delete known[id]; delete wait[id]; };
  const lacks = (id, text) => { const m = (get(id) || {}).miss; return m ? [...new Set(text)].filter(c => m.includes(c)).join('') : ''; };
  const get = id => known[id] || known[FIRST];
  const stack = id => (get(id) || { css: 'Georgia, serif' }).css;
  const name = id => (get(id) || { n: '' }).n;
  const sheet = href => new Promise(done => {
    if ([...document.styleSheets].some(s => s.href && s.href === new URL(href, location).href)) return done();
    const l = Object.assign(document.createElement('link'), { rel: 'stylesheet', href, onload: done, onerror: done });
    document.head.append(l);
  });
  function one(id) {
    const f = get(id);
    if (!f) return Promise.resolve();
    return (wait[f.id] ||= sheet(f.href).then(() => {
      const fam = f.css.split(',')[0];
      return Promise.allSettled(['', '700 ', 'italic '].map(w => document.fonts.load(`${w}30px ${fam}`, 'ЯжfgЁ09')));
    }));
  }
  const late = p => Promise.race([p, new Promise(r => setTimeout(r, 4000))]);
  const load = ids => late(Promise.all([...new Set(ids)].map(one)));
  const list = () => (every ||= fetch('/fonts/maps', { credentials: 'same-origin' }).then(r => r.json()).then(j => { add(j.fonts); return j; }).catch(e => { every = null; throw e; }));
  async function need(ids) {
    const mine = [...new Set(ids)].filter(Boolean);
    if (mine.some(i => !known[i])) await late(list().catch(() => 0));
    return load(mine.filter(i => known[i]));
  }

  /* ---------- холст нарисованной карты ---------- */
  const FONT = Object.getOwnPropertyDescriptor(CanvasRenderingContext2D.prototype, 'font');
  function put(v) {                                           // жирного в шрифте нет — пишем обычным: подделка выглядит грязно
    const f = known[this.mapFont];
    FONT.set.call(this, f ? String(v).replace(/(\d+(?:\.\d+)?px)\s.*$/, (_, s) => s + ' ' + f.css).replace(f.b ? /$^/ : /\b[5-9]00\s/, '') : v);
  }
  function dress(c, id) {
    c.mapFont = id || '';
    if (!Object.hasOwn(c, 'font')) Object.defineProperty(c, 'font', { configurable: true, get: FONT.get, set: put });
  }
  function pen(c, id, draw) {
    const was = c.mapFont;
    if (known[id]) dress(c, id);
    draw();
    c.mapFont = was;
  }
  return { FIRST, add, drop, get, stack, name, lacks, load, list, need, dress, pen, has: id => !!known[id] };
})();
