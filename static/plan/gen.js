/* Подземелья и пещеры: сайт строит их сам. PLAN.dungeon(настройки) и PLAN.cave(настройки) возвращают план (plan.js).
   Порядок: комнаты без наложений → короткая сеть ходов и несколько лишних, чтобы были обходы → двери → чем занята каждая комната →
   лестницы между этажами → главный враг дальше всех от входа и сокровищница за его спиной → вода, обвалы, обстановка, свет, кто и что ждёт героев.
   Темы (THEMES) решают, какие комнаты бывают; обстановку каждой ставит FURNISH. */
(() => {
  'use strict';
  const P = window.PLAN, { rand, clamp } = P, H2 = Math.PI / 2;
  const WARM = '#ffb45e', COLD = '#7fc4e8', RED = '#ff6a4e', GREEN = '#6fe0b4', VIOLET = '#b48cff', PALE = '#cfd8ff';
  P.SIZES = { small: ['Маленькое', 38, 26, 7], medium: ['Среднее', 50, 32, 11], large: ['Большое', 60, 40, 16], huge: ['Огромное', 78, 50, 26] };

  /* ---------- чем занята комната: название, свет, обстановка ---------- */
  const T = (P.TYPES = {
    enter: ['Вход', WARM], down: ['Спуск', WARM], hall: ['Зал', WARM], guard: ['Караульная', WARM], barracks: ['Спальня стражи', WARM], store: ['Кладовая', 0], dining: ['Трапезная', WARM], kitchen: ['Кухня', WARM],
    library: ['Библиотека', WARM], study: ['Кабинет', WARM], lab: ['Лаборатория', GREEN], forge: ['Кузня', RED], well: ['Колодец', WARM], pool: ['Бассейн', COLD], statues: ['Зал статуй', WARM], empty: ['Пустая комната', 0],
    crypt: ['Усыпальница', 0], tomb: ['Гробница', PALE], bones: ['Костница', 0], embalm: ['Бальзамировочная', GREEN], shrine: ['Алтарь', RED], pews: ['Молельня', WARM], cells: ['Келья', WARM], choir: ['Хоры', WARM],
    prison: ['Камеры', 0], torture: ['Пыточная', RED], office: ['Комната надзирателя', WARM], face: ['Забой', WARM], ore: ['Рудный двор', WARM], crystal: ['Кристальный грот', VIOLET], fungus: ['Грибной грот', GREEN],
    den: ['Лежбище', 0], web: ['Паучий угол', 0], midden: ['Свалка костей', 0], pit: ['Провал', 0], flood: ['Затопленный зал', COLD], throne: ['Тронный зал', WARM], boss: ['Логово', RED], vault: ['Сокровищница', 0], captive: ['Темница', 0], relic: ['Реликварий', PALE], exit: ['Тайный выход', 0], cache: ['Тайник', 0], cave: ['Грот', 0],
  });
  P.THEMES = {
    mix: { t: 'Старые залы', rooms: 'guard store dining library statues pool well barracks crypt lab forge study kitchen shrine', boss: ['throne', 'Тронный зал'], dark: 0.2 },
    crypt: { t: 'Склеп', rooms: 'crypt tomb bones crypt embalm shrine statues crypt pews tomb bones pit', boss: ['tomb', 'Гробница владыки'], dark: 0.55 },
    prison: { t: 'Тюрьма', rooms: 'prison guard prison torture office barracks store prison kitchen well prison pit', boss: ['office', 'Покои коменданта'], dark: 0.35 },
    temple: { t: 'Храм', rooms: 'pews cells shrine statues library pool cells dining choir store embalm cells', boss: ['shrine', 'Святилище'], dark: 0.15 },
    mine: { t: 'Шахта', rooms: 'face ore store face crystal barracks face forge kitchen fungus pit ore', boss: ['ore', 'Главная жила'], dark: 0.45, rough: 0.7, way: 1 },
    lair: { t: 'Логово', rooms: 'den midden web fungus den store midden crystal pit den web prison', boss: ['boss', 'Логово'], dark: 0.5, rough: 1, way: 1, wide: 1 },
  };

  P.BOSS = { deep: 'В самой глубине', mid: 'В середине', none: 'Без него' };
  P.GUARDS = { vault: 'Сокровищницу', captive: 'Пленника', relic: 'Реликвию', exit: 'Тайный выход', none: 'Ничего' };

  /* ---------- обстановка ---------- */
  const F = (P.FURNISH = {
    enter(o) { o.rub(1); if (o.w > 6) { o.add('statue', o.x + 1, o.y + 1); o.add('statue', o.x + o.w - 1, o.y + 1); } },
    down(o) { o.rub(1); o.add('barrel', o.x + 0.8, o.y + o.h - 0.8); },
    hall(o) { o.pillars(); }, empty(o) { o.rub(2); if (o.R() < 0.5) o.add('bones', o.x + 1.2, o.y + o.h - 1.2, o.R() * 6); },
    guard(o) { o.add('table', o.cx, o.cy, 0, 0.8); o.add('rack', o.x + 0.5, o.cy, H2); o.add('rack', o.cx, o.y + 0.5); o.add('barrel', o.x + o.w - 0.7, o.y + o.h - 0.7); },
    barracks(o) { for (let i = 0.9; i < o.w - 0.5; i += 1.7) { o.add('bed', o.x + i, o.y + 1.2); if (o.h > 5) o.add('bed', o.x + i, o.y + o.h - 1.2, Math.PI); } o.add('chest', o.x + o.w - 0.9, o.cy, H2); },
    store(o) { for (let i = 0; i < 6 + o.w; i++) { const top = o.R() < 0.5; o.add(o.R() < 0.55 ? 'crate' : 'barrel', o.x + 0.7 + o.R() * (o.w - 1.4), top ? o.y + 0.7 : o.y + o.h - 0.7, o.R() * 0.6 - 0.3); } o.add('sack', o.x + 0.8, o.cy); o.add('sack', o.x + 1.2, o.cy + 0.6); },
    dining(o) { const v = o.w < o.h; o.add('table', o.cx, o.cy, v ? H2 : 0, Math.min(1.7, Math.max(o.w, o.h) / 5)); if (Math.max(o.w, o.h) > 8) o.add('table', v ? o.cx : o.x + 2.2, v ? o.y + 2.2 : o.cy, v ? H2 : 0, 0.9); o.add('hearth', o.cx, o.y + 0.5); o.fire(o.cx, o.y + 0.8); },
    kitchen(o) { o.add('hearth', o.cx, o.y + 0.5); o.fire(o.cx, o.y + 0.8); o.add('table', o.cx, o.cy + 0.6, 0, 0.8); o.add('cauldron', o.cx + 1.8, o.y + 1.2); for (let i = 0; i < 4; i++) o.add(i % 2 ? 'barrel' : 'crate', o.x + 0.7 + i * 0.95, o.y + o.h - 0.7, 0.1 * i); o.add('shelf', o.x + 0.5, o.cy, H2); },
    library(o) { for (let i = 1.1; i < o.w - 0.6; i += 2) { o.add('shelf', o.x + i, o.y + 0.5); if (o.h > 4) o.add('shelf', o.x + i, o.y + o.h - 0.5, Math.PI); } if (o.w > 6 && o.h > 5) { o.add('desk', o.cx, o.cy); } },
    study(o) { o.add('rug', o.cx, o.cy, 0, Math.min(o.w, o.h) * 0.8); o.add('desk', o.cx, o.cy); o.add('shelf', o.cx - 1.2, o.y + 0.5); o.add('shelf', o.cx + 1.2, o.y + 0.5); o.add('chest', o.x + o.w - 0.9, o.y + o.h - 0.8); },
    lab(o) { o.add('cauldron', o.cx, o.cy, 0, 1.3); o.add('desk', o.cx, o.y + 0.9); o.add('vat', o.x + 1, o.y + o.h - 1); o.add('vat', o.x + 2.6, o.y + o.h - 1); o.add('shelf', o.x + o.w - 0.5, o.cy, H2); o.add('circle', o.cx, o.cy, 0, Math.min(o.w, o.h) * 0.34); },
    forge(o) { o.add('forge', o.cx, o.y + 0.8); o.fire(o.cx, o.y + 0.9); o.add('anvil', o.cx, o.cy + 0.4); o.add('rack', o.x + 0.5, o.cy, H2); o.add('barrel', o.x + o.w - 0.8, o.y + 0.8); o.add('crate', o.x + o.w - 0.8, o.y + o.h - 0.8, 0.2); },
    well(o) { o.add('well', o.cx, o.cy); o.rub(1); }, pool(o) { o.add('pool', o.cx, o.cy, 0, Math.min(o.w, o.h) * 0.32); },
    statues(o) { for (let i = 1.2; i < o.w - 0.6; i += 2.4) { o.add('statue', o.x + i, o.y + 1); if (o.h > 5) o.add('statue', o.x + i, o.y + o.h - 1); } },
    crypt(o) { for (let i = 1; i < o.w - 0.5; i += 2) { o.add('coffin', o.x + i, o.y + 1.4); if (o.h > 5) o.add('coffin', o.x + i, o.y + o.h - 1.4, Math.PI); } },
    tomb(o) { const v = o.h > o.w; o.add('sarcophagus', o.cx, o.cy, v ? 0 : H2, 1.25); for (const [a, b] of [[1, 1], [-1, 1], [1, -1], [-1, -1]]) o.add(o.w > 6 ? 'statue' : 'candles', o.cx + a * (o.w / 2 - 1), o.cy + b * (o.h / 2 - 1)); o.add('candles', o.cx - 1.7, o.cy); o.add('candles', o.cx + 1.7, o.cy); },
    bones(o) { for (let i = 0; i < 4 + o.w / 2; i++) o.add('bones', o.x + 0.9 + o.R() * (o.w - 1.8), o.y + 0.9 + o.R() * (o.h - 1.8), o.R() * 6); for (let i = 1; i < o.w - 0.5; i += 2) o.add('skulls', o.x + i, o.y + 0.45); },
    embalm(o) { o.add('slab', o.cx - 1.3, o.cy); o.add('slab', o.cx + 1.3, o.cy); o.add('shelf', o.cx, o.y + 0.5); o.add('vat', o.x + 0.9, o.y + o.h - 0.9); o.add('vat', o.x + o.w - 0.9, o.y + o.h - 0.9); },
    shrine(o) { o.add('circle', o.cx, o.cy + 0.5, 0, Math.min(o.w, o.h) * 0.3); o.add('altar', o.cx, o.y + 1.2); o.add('candles', o.cx - 1.8, o.y + 1.2); o.add('candles', o.cx + 1.8, o.y + 1.2); if (o.big) o.pillars(); },
    pews(o) { o.add('altar', o.cx, o.y + 1); for (let y = 2.6; y < o.h - 0.7; y += 1.2) { o.add('bench', o.cx - Math.min(2.2, o.w / 4), o.y + y, 0, Math.min(1.5, o.w / 6)); o.add('bench', o.cx + Math.min(2.2, o.w / 4), o.y + y, 0, Math.min(1.5, o.w / 6)); } },
    choir(o) { o.add('organ', o.cx, o.y + 0.7); for (let y = 2.8; y < o.h - 0.7; y += 1.3) o.add('bench', o.cx, o.y + y, 0, Math.min(2, o.w / 4)); },
    cells(o) { o.add('bed', o.x + 0.9, o.y + 1.2); o.add('desk', o.x + o.w - 1.3, o.y + 0.9); o.add('candles', o.x + o.w - 0.7, o.y + o.h - 0.8); o.add('chest', o.x + 0.8, o.y + o.h - 0.7); },
    prison(o) { for (let i = 1; i < o.w - 0.2; i += 2) { o.add('cage', o.x + i, o.y + 1); if (o.h > 6) o.add('cage', o.x + i, o.y + o.h - 1, Math.PI); } o.add('bones', o.x + 1, o.y + 1, 1); },
    torture(o) { o.add('stretch', o.cx, o.cy); o.add('cage', o.x + 1, o.y + 1); o.add('rack', o.cx, o.y + 0.4); o.add('chains', o.x + o.w - 0.5, o.cy, H2); o.add('blood', o.cx + 0.6, o.cy + 1.2, o.R() * 6); o.add('barrel', o.x + 0.8, o.y + o.h - 0.8); },
    office(o) { o.add('rug', o.cx, o.cy, 0, Math.min(o.w, o.h) * 0.85); o.add('desk', o.cx, o.cy - 0.6); o.add('chest', o.x + 0.9, o.y + 0.8); o.add('shelf', o.cx + 1.6, o.y + 0.5); o.add('rack', o.x + o.w - 0.5, o.cy, H2); o.add('bed', o.x + 0.9, o.y + o.h - 1.2, Math.PI); if (o.big) o.pillars(); },
    face(o) { for (let i = 0; i < 6; i++) o.add('ore', o.x + 0.8 + o.R() * (o.w - 1.6), o.y + (o.R() < 0.6 ? 0.8 : o.h - 0.8), o.R() * 6); o.add('cart', o.cx, o.cy, o.R() < 0.5 ? 0 : H2); o.add('crate', o.x + 1, o.y + o.h - 1, 0.3); o.rub(2); },
    ore(o) { o.add('cart', o.cx - 1.6, o.cy); o.add('cart', o.cx + 1.4, o.cy + 0.6, 0.3); o.add('winch', o.x + o.w - 1.3, o.y + 1.3); for (let i = 0; i < 5; i++) o.add('ore', o.x + 0.9 + o.R() * (o.w - 1.8), o.y + o.h - 0.9, o.R() * 6); o.add('crate', o.x + 0.9, o.y + 0.9, 0.2); o.add('crate', o.x + 1.9, o.y + 0.9, -0.1); },
    crystal(o) { for (let i = 0; i < 7; i++) o.add('crystal', o.x + 0.8 + o.R() * (o.w - 1.6), o.y + 0.8 + o.R() * (o.h - 1.6), o.R() * 6, 0.7 + o.R() * 0.7); },
    fungus(o) { for (let i = 0; i < 12; i++) o.add('fungus', o.x + 0.7 + o.R() * (o.w - 1.4), o.y + 0.7 + o.R() * (o.h - 1.4), o.R() * 6, 0.7 + o.R() * 0.8); },
    den(o) { o.add('nest', o.cx, o.cy, o.R() * 6, 1); if (o.w > 7) o.add('nest', o.x + 1.6, o.y + o.h - 1.6, 2, 0.7); for (let i = 0; i < 4; i++) o.add('bones', o.x + 1 + o.R() * (o.w - 2), o.y + 1 + o.R() * (o.h - 2), o.R() * 6); },
    web(o) { o.add('web', o.x + 1.2, o.y + 1.2, 0, 1.5); o.add('web', o.x + o.w - 1.2, o.y + o.h - 1.2, Math.PI, 1.6); o.add('cocoon', o.cx, o.cy, o.R() * 6); o.add('cocoon', o.x + o.w - 1.6, o.y + 1.4, 1); },
    midden(o) { for (let i = 0; i < 9; i++) o.add(i % 3 ? 'bones' : 'rubble', o.x + 1 + o.R() * (o.w - 2), o.y + 1 + o.R() * (o.h - 2), o.R() * 6); },
    pit(o) { const r = Math.min(o.w, o.h) / 2 - 1.3, c = []; for (let y = 0; y < o.h; y++) for (let x = 0; x < o.w; x++) if (Math.hypot(o.x + x + 0.5 - o.cx, o.y + y + 0.5 - o.cy) < r) c.push(o.x + x, o.y + y); o.zone('pit', c); o.rub(2); },
    flood(o) { o.pillars(); },
    throne(o) { const side = [[o.cx, o.y + 1, 0], [o.x + 1, o.cy, -H2], [o.x + o.w - 1, o.cy, H2], [o.cx, o.y + o.h - 1, Math.PI]].find(q => o.add('throne', ...q)); o.add('rug', o.cx, o.cy, side ? side[2] : 0, side && side[2] % Math.PI ? o.w : o.h); for (let i = 1.5; i < o.w; i += 3) { o.add('pillar', o.x + i, o.y + 1.6); o.add('pillar', o.x + i, o.y + o.h - 1.6); } },
    boss(o) { o.add('nest', o.cx, o.cy, 0, 1.6); for (let i = 0; i < 8; i++) o.add('bones', o.x + 1 + o.R() * (o.w - 2), o.y + 1 + o.R() * (o.h - 2), o.R() * 6); o.add('coins', o.cx + 1.8, o.cy + 1.4); o.add('coins', o.cx - 2, o.cy + 1); },
    vault(o) { o.add('chest', o.cx - 0.8, o.cy); o.add('chest', o.cx + 0.8, o.cy); o.add('coins', o.cx, o.cy + 1); },
    captive(o) { o.add('cage', o.cx, o.y + 1); o.add('bed', o.x + 0.8, o.y + o.h - 1); o.add('chains', o.x + o.w - 0.7, o.cy); o.add('bones', o.x + o.w - 0.9, o.y + o.h - 0.8, 1); },
    relic(o) { o.add('circle', o.cx, o.cy, 0, 1.5); o.add('altar', o.cx, o.y + 0.9); o.add('idol', o.cx, o.cy); o.add('candles', o.x + 0.7, o.y + 0.7); o.add('candles', o.x + o.w - 0.7, o.y + 0.7); },
    exit(o) { o.rub(2); o.add('crate', o.x + 0.7, o.y + 0.7); },
    cache(o) { o.add('chest', o.cx, o.cy); o.add('bones', o.x + 0.8, o.y + o.h - 0.8, 2); },
  });
  /* обставить кусок пола: старое убирает вызывающий. Дверные проёмы и лестницы не загромождаем */
  P.furnish = (f, a, R, own) => {
    const b = P.box(a.s), loose = a.r || a.s.t === 'cells' || a.s.t === 'poly', m = loose ? P.mid(a.s) : [(b[0] + b[2]) / 2, (b[1] + b[3]) / 2], set = loose ? new Set(P.cells(a.s).map(q => q[1] * 1000 + q[0])) : null;
    const gates = f.doors.filter(d => d.k !== 'window' && d.x > b[0] - 0.6 && d.x < b[2] + 0.6 && d.y > b[1] - 0.6 && d.y < b[3] + 0.6), soft = new Set(['rug', 'circle', 'coins', 'bones', 'blood', 'web', 'rubble', 'fungus']);
    const inside = (x, y) => (set ? set.has(Math.floor(y) * 1000 + Math.floor(x)) : a.s.t === 'round' ? Math.hypot(x - a.s.x, y - a.s.y) < a.s.r - 0.4 : x > b[0] + 0.2 && y > b[1] + 0.2 && x < b[2] - 0.2 && y < b[3] - 0.2);
    const o = {
      f, a, x: b[0], y: b[1], w: b[2] - b[0], h: b[3] - b[1], cx: m[0], cy: m[1], R, big: (b[2] - b[0]) * (b[3] - b[1]) > 60,
      add(k, x, y, an = 0, s = 1) {
        if (!inside(x, y)) return false; if (!soft.has(k) && (gates.some(d => Math.hypot(d.x - x, d.y - y) < 1.25 + (k === 'table' ? 0.6 : 0)) || f.stairs.some(q => x > q.x - 0.6 && x < q.x + q.w + 0.6 && y > q.y - 0.6 && y < q.y + q.h + 0.6))) return false;
        if (P.BULKY.has(k) && f.things.some(t => t.a0 === a.i && P.BULKY.has(t.k) && Math.hypot(t.x - x, t.y - y) < 0.62)) return false;
        f.things.push({ k, x: Math.round(x * 100) / 100, y: Math.round(y * 100) / 100, a: Math.round(an * 100) / 100, s: Math.round(s * 100) / 100, a0: a.i }); return true;
      },
      rub(n) { for (let i = 0; i < n; i++) o.add('rubble', R() < 0.5 ? o.x + 0.9 : o.x + o.w - 0.9, R() < 0.5 ? o.y + 0.9 : o.y + o.h - 0.9, R() * 6); },
      pillars() { if (o.w < 7 || o.h < 6) return; for (let i = 1.5; i < o.w; i += Math.max(3, (o.w - 3) / Math.floor((o.w - 3) / 3))) { o.add('pillar', o.x + i, o.y + 1.5); o.add('pillar', o.x + i, o.y + o.h - 1.5); } },
      fire(x, y) { f.lights.push({ i: P.next(f), x, y, r: 6, c: WARM, a0: a.i, h: 1 }); },
      zone(k, c) { (f.zones[k] = f.zones[k] || []).push(...c.filter((v, i) => { const x = i % 2 ? c[i - 1] : v, y = i % 2 ? v : c[i + 1]; return inside(x + 0.5, y + 0.5); })); },
    };
    (own?.[a.t] || F[a.t] || F.empty)(o);
  };
  /* свет комнаты: факелы у верхней стены, в неровных гротах — один посередине */
  P.lamps = (f, a, col) => {
    const b = P.box(a.s), w = b[2] - b[0], h = b[3] - b[1], r = clamp(Math.max(w, h) * 0.85, 4, 12), put = (x, y, k) => f.lights.push({ i: P.next(f), x, y, r: Math.round(k * 10) / 10, c: col, a0: a.i });
    if (a.r || a.s.t !== 'rect') { const m = P.mid(a.s); return put(m[0], m[1], r); }
    if (w < 6) return put(b[0] + 0.45, b[1] + 0.45, r);
    put(b[0] + 0.45, b[1] + 0.45, r); put(b[2] - 0.45, b[1] + 0.45, r); if (h > 7) { put(b[0] + 0.45, b[3] - 0.45, r); put(b[2] - 0.45, b[3] - 0.45, r); }
  };

  /* ---------- сеть ходов ---------- */
  const DIR = [[1, 0], [0, 1], [-1, 0], [0, -1]];
  function heap() { const a = []; return { get n() { return a.length; }, push(v) { let i = a.push(v) - 1; while (i) { const p = (i - 1) >> 1; if (a[p][0] <= a[i][0]) break; [a[p], a[i]] = [a[i], a[p]]; i = p; } }, pop() { const r = a[0], l = a.pop(); if (a.length) { a[0] = l; let i = 0; for (;;) { let c = 2 * i + 1; if (c >= a.length) break; if (c + 1 < a.length && a[c + 1][0] < a[c][0]) c++; if (a[i][0] <= a[c][0]) break; [a[c], a[i]] = [a[i], a[c]]; i = c; } } return r; } }; }
  function net(rooms, W, H, R, loops) {      // кто с кем соединён: самое короткое дерево и несколько колец
    const D = (a, b) => Math.abs(a.cx - b.cx) + Math.abs(a.cy - b.cy), T0 = new Set([0]), E = [];
    while (T0.size < rooms.length) { let best = null; for (const i of T0) rooms.forEach((r, j) => { if (!T0.has(j)) { const d = D(rooms[i], r); if (!best || d < best[0]) best = [d, i, j]; } }); T0.add(best[2]); E.push([best[1], best[2]]); }
    const has = (a, b) => E.some(e => (e[0] === a && e[1] === b) || (e[0] === b && e[1] === a)), more = []; rooms.forEach((a, i) => rooms.forEach((b, j) => { if (i < j && !has(i, j)) more.push([D(a, b), i, j]); })); more.sort((a, b) => a[0] - b[0]);
    more.slice(0, Math.ceil(rooms.length * 0.7)).forEach(m => { if (R() < loops) E.push([m[1], m[2]]); }); return E;
  }
  function dig(rooms, E, W, H) {             // прокопать ходы: дешевле по готовым и прямо, дорого — сквозь чужие комнаты
    const id = new Int16Array(W * H).fill(-1), way = new Uint8Array(W * H), doors = [];
    rooms.forEach((r, i) => { for (const [x, y] of P.cells(r.s)) if (x >= 0 && y >= 0 && x < W && y < H) id[y * W + x] = i; });
    const cost = new Float32Array(W * H * 4), from = new Int32Array(W * H * 4);
    for (const [a, b] of E) {
      const A = rooms[a], B = rooms[b], O = heap(); cost.fill(1e9); from.fill(-1); const s = (A.cy * W + A.cx) * 4; cost[s] = 0; O.push([0, s]); let end = -1;
      while (O.n) {
        const [c, k] = O.pop(), n = k >> 2, d = k & 3, x = n % W, y = (n / W) | 0; if (x === B.cx && y === B.cy) { end = k; break; } if (c > cost[k] + 1e-6) continue;
        DIR.forEach(([dx, dy], nd) => {
          const X = x + dx, Y = y + dy; if (X < 1 || Y < 1 || X > W - 2 || Y > H - 2) return; const m = Y * W + X, q = id[m], was = id[n];
          let v = q === a || q === b ? 0.3 : q >= 0 ? 30 : way[m] ? 0.45 : DIR.some(([i, j]) => id[(Y + j) * W + X + i] >= 0) ? 2.6 : 1;
          if (q !== was) { const r = rooms[q >= 0 ? q : was]; if (r && r.round && (dx ? y !== r.cy : x !== r.cx)) v += 40; }
          v += c + (nd !== d ? 1.1 : 0); const t = m * 4 + nd; if (v < cost[t]) { cost[t] = v; from[t] = k; O.push([v, t]); }
        });
      }
      const path = []; for (let k = end; k >= 0; k = from[k]) path.push(k >> 2); path.reverse();
      path.forEach((n, i) => {
        if (id[n] < 0) way[n] = 1; if (!i) return; const p = path[i - 1], u = id[p], v = id[n]; if (u >= 0 === v >= 0) return;
        const x = n % W, y = (n / W) | 0, px = p % W, py = (p / W) | 0, dx = (px + x + 1) / 2, dy = (py + y + 1) / 2, rm = u >= 0 ? u : v;
        if (!doors.some(e => Math.hypot(e.x - dx, e.y - dy) < 1.5)) doors.push({ x: dx, y: dy, a: px !== x ? H2 : 0, w: 1, k: 'door', rm });
      });
    }
    return { id, way, doors };
  }
  /* сколько шагов от точки до каждой клетки */
  P.steps = (f, x0, y0, stop) => { const g = P.grid(f), W = f.W, d = new Int32Array(g.length).fill(-1), q = [y0 * W + x0]; d[q[0]] = 0; for (let h = 0; h < q.length; h++) { const n = q[h], x = n % W, y = (n / W) | 0; for (const [i, j] of DIR) { const X = x + i, Y = y + j, m = Y * W + X; if (X >= 0 && Y >= 0 && X < W && Y < f.H && g[m] >= 0 && d[m] < 0 && !(stop && stop(x, y, X, Y))) { d[m] = d[n] + 1; q.push(m); } } } return d; };

  function blob(x, y, w, h, R) {             // неровный зал: эллипс, у которого край гуляет
    const c = [], n = P.noise((R() * 1e6) | 0); for (let j = 0; j < h; j++) for (let i = 0; i < w; i++) { const u = (i + 0.5 - w / 2) / (w / 2), v = (j + 0.5 - h / 2) / (h / 2); if (u * u + v * v < 0.72 + n(i / 1.7, j / 1.7) * 0.62) c.push(x + i, y + j); } return { t: 'cells', c };
  }

  /* ---------- один этаж подземелья ---------- */
  function level(o, R, n, last, at) {
    const th = P.THEMES[o.theme] || P.THEMES.mix, [, W, H, want] = P.SIZES[o.size] || P.SIZES.medium, rooms = [], rough = () => R() < (th.rough || 0);
    const put = (x, y, w, h, kind) => {
      if (x < 2 || y < 2 || x + w > W - 2 || y + h > H - 2 || rooms.some(r => x < r.x + r.w + 3 && x + w + 3 > r.x && y < r.y + r.h + 3 && y + h + 3 > r.y)) return null;
      const round = kind === 'round', r = { x, y, w, h, round, rough: kind === 'rough', cx: x + (w >> 1), cy: y + (h >> 1), s: round ? { t: 'round', x: x + w / 2, y: y + h / 2, r: w / 2 } : kind === 'rough' ? blob(x, y, w, h, R) : { t: 'rect', x, y, w, h } };
      if (kind === 'rough' && !P.has(r.s, r.cx + 0.5, r.cy + 0.5)) { const m = P.mid(r.s); r.cx = Math.floor(m[0]); r.cy = Math.floor(m[1]); } rooms.push(r); return r;
    };
    const first = () => { const w = R.int(5, 7), h = 5; return at ? put(clamp(Math.round(at[0] - w / 2), 2, W - w - 3), clamp(Math.round(at[1] - h / 2), 2, H - h - 3), w, h) : put(R.int(2, 4), R.int(3, H - h - 4), w, h); };
    first(); const hall = last ? [R.int(10, 12), R.int(8, 9)] : null;
    if (hall) for (let t = 0; t < 60 && rooms.length < 2; t++) { const x = R.int(2, W - hall[0] - 3), y = R.int(2, H - hall[1] - 3); const far = Math.hypot(x - rooms[0].x, y - rooms[0].y); if (o.boss === 'mid' ? far > W * 0.2 && far < W * 0.42 + t * 0.2 : far > W * 0.45 - t * 0.2) put(x, y, hall[0], hall[1], rough() ? 'rough' : ''); }
    for (let t = 0; t < 700 && rooms.length < want; t++) { const g = rough(), round = !g && R() < 0.17, w = round ? R.pick([5, 7, 7, 9]) : g ? R.int(6, 11) : R.int(4, 10), h = round ? w : g ? R.int(5, 8) : R.int(4, 7); put(R.int(2, W - w - 3), R.int(2, H - h - 3), w, h, g ? 'rough' : round ? 'round' : ''); }
    const E = net(rooms, W, H, R, 0.4), { id, way, doors } = dig(rooms, E, W, H), f = P.floor({ W, H, seed: 1 + ((R() * 1e6) | 0) });
    rooms.forEach((r, i) => { r.i = i + 1; r.gates = doors.filter(d => d.rm === i); });
    /* роли */
    const hop = rooms.map(() => 1e9); hop[0] = 0; for (let k = 0; k < rooms.length; k++) for (const [a, b] of E) { const d = Math.hypot(rooms[a].cx - rooms[b].cx, rooms[a].cy - rooms[b].cy); hop[a] = Math.min(hop[a], hop[b] + d); hop[b] = Math.min(hop[b], hop[a] + d); }
    rooms[0].t = 'enter'; const rest = rooms.slice(1), idx = r => rooms.indexOf(r); let boss = null, vault = null;
    if (last) { const half = Math.max(...hop.filter(v => v < 1e9)) / 2, grade = r => (o.boss === 'mid' ? -Math.abs(hop[idx(r)] - half) : hop[idx(r)]) + r.w * r.h * 0.5; boss = o.boss === 'none' ? null : rest.slice().sort((a, b) => grade(b) - grade(a))[0]; if (boss) { boss.t = th.boss[0]; boss.n = th.boss[1]; } } else { const far = rest.filter(r => r.w > 3 && r.h > 3).sort((a, b) => hop[idx(b)] - hop[idx(a)])[0]; if (far) far.t = 'down'; }
    if (boss && o.guard !== 'none') {        // за спиной главного врага — то, что он стережёт: сокровищница, пленник, реликвия или выход
      const g = 2, S = 4, L = R.mix([0, 1, 2, 3]);
      for (const d of L) {
        const x = d === 0 ? boss.x + boss.w + g : d === 2 ? boss.x - g - S : boss.cx - 2, y = d === 1 ? boss.y + boss.h + g : d === 3 ? boss.y - g - S : boss.cy - 2; if (x < 2 || y < 2 || x + S > W - 2 || y + S > H - 2) continue;
        let ok = true; for (let j = -1; j <= S && ok; j++) for (let i = -1; i <= S && ok; i++) { const m = (y + j) * W + x + i; if (way[m] || (id[m] >= 0 && id[m] !== idx(boss))) ok = false; } if (!ok || boss.rough) continue;
        const px = d === 0 ? boss.x + boss.w : d === 2 ? boss.x - 1 : boss.cx, py = d === 1 ? boss.y + boss.h : d === 3 ? boss.y - 1 : boss.cy, [dx, dy] = DIR[d], cells = []; for (let k = 0; k < g; k++) cells.push([px + dx * k, py + dy * k]); if (cells.some(([a, b]) => way[b * W + a] || id[b * W + a] >= 0)) continue;
        vault = { x, y, w: S, h: S, cx: x + 2, cy: y + 2, s: { t: 'rect', x, y, w: S, h: S }, t: o.guard, gates: [], i: rooms.length + 1 }; rooms.push(vault); cells.forEach(([a, b]) => (way[b * W + a] = 1));
        const dr = (k, kind) => { const q = { x: dx ? px + (dx > 0 ? k : 1 - k) : px + 0.5, y: dy ? py + (dy > 0 ? k : 1 - k) : py + 0.5, a: dx ? H2 : 0, w: 1, k: kind, rm: k ? rooms.length - 1 : idx(boss) }; doors.push(q); return q; };
        vault.gates.push(dr(g, 'lock')); if (R() < 0.6) dr(0, 'secret'); break;
      }
    }
    const leaf = R.mix(rest.filter(r => !r.t && r.gates.length === 1 && !r.rough)).sort((a, b) => a.w * a.h - b.w * b.h)[0]; if (leaf && leaf.w * leaf.h < 40) { leaf.t = 'cache'; leaf.gates[0].k = 'secret'; }
    let bag = []; const kinds = th.rooms.split(' '), deal = () => { if (!bag.length) bag = R.mix(kinds); return bag.pop(); }, fits = (t, r) => !(t === 'pool' && Math.min(r.w, r.h) < 6) && !(t === 'pit' && (Math.min(r.w, r.h) < 5 || r.gates.length > 2)) && !(t === 'cells' && r.w * r.h > 36) && !((t === 'pews' || t === 'choir') && (r.h < 5 || r.w < 5)) && !(r.round && !['pool', 'well', 'statues', 'tomb', 'shrine', 'lab', 'crystal', 'fungus', 'den', 'web'].includes(t));
    rest.forEach(r => { if (r.t) return; let t = deal(); for (let k = 0; k < 14 && !fits(t, r); k++) t = deal(); r.t = fits(t, r) ? t : r.round ? 'well' : 'empty'; });
    if (o.water) R.mix(rest.filter(r => !['down', 'cache'].includes(r.t) && r !== vault && r !== boss && r.w * r.h > 24)).slice(0, rooms.length > 12 ? 2 : 1).forEach(r => { r.t = 'flood'; });
    /* в данные плана */
    const used = {}; rooms.forEach(r => { const nm = r.n || T[r.t][0]; used[nm] = (used[nm] || 0) + 1; r.nm = used[nm] > 1 ? `${nm} ${used[nm]}` : nm; const a = { i: r.i, k: 'room', s: r.s, n: r.nm, t: r.t }; if (r.rough) a.r = 1; f.areas.push(a); r.a = a; });
    const run = []; for (let k = 0; k < way.length; k++) if (way[k] && id[k] < 0) run.push(k % W, (k / W) | 0); const wayI = rooms.length + 1; if (run.length) f.areas.push(Object.assign({ i: wayI, k: 'way', s: { t: 'cells', c: run }, n: 'Ход', t: '' }, th.way ? { r: 1 } : {}));
    let nx = wayI + 1; doors.forEach(d => { const r = rooms[d.rm]; if (d.k === 'door') d.k = r.rough || (th.way && R() < 0.5) ? 'arch' : R() < 0.13 ? 'lock' : R() < 0.16 ? 'arch' : R() < 0.1 && ['prison', 'cells'].includes(r.t) ? 'grate' : 'door'; f.doors.push({ i: nx++, x: d.x, y: d.y, a: d.a, w: 1, k: d.k }); });
    const stair = (r, d, to) => { const w = 2, h = 2; f.stairs.push({ i: nx++, x: clamp(r.cx - 1, r.x, r.x + r.w - w), y: clamp(r.cy - 1, r.y, r.y + r.h - h), w, h, to, d }); }; stair(rooms[0], 'up', n - 1); const dn = rooms.find(r => r.t === 'down'); if (dn) stair(dn, 'down', n + 1); if (o.guard === 'exit' && boss) { if (vault) stair(vault, 'up', -1); else { const q = nook(f, boss, 2); if (q) f.stairs.push({ i: nx++, x: q[0], y: q[1], w: 2, h: 2, to: -1, d: 'up' }); } }
    f.start = P.cells(rooms[0].s).filter(([x, y]) => !f.stairs.some(q => x >= q.x && x < q.x + q.w && y >= q.y && y < q.y + q.h)).slice(0, 24);
    dress(f, rooms, way, id, R, o, th, boss, vault);
    return { f, exit: dn ? [dn.cx, dn.cy] : null };
  }

  /* ---------- вода, обвалы, обстановка, свет, обитатели ---------- */
  function dress(f, rooms, way, id, R, o, th, boss, vault) {
    const W = f.W, H = f.H, wayC = []; for (let k = 0; k < way.length; k++) if (way[k] && id[k] < 0) wayC.push([k % W, (k / W) | 0]);
    rooms.forEach(r => {
      const a = r.a, c = P.cells(a.s); P.furnish(f, a, R);
      if (r.t === 'flood') { (f.zones.water = f.zones.water || []).push(...P.flat(c)); const deep = c.filter(([x, y]) => Math.hypot((x + 0.5 - r.x - r.w / 2) / (r.w / 2), (y + 0.5 - r.y - r.h / 2) / (r.h / 2)) < 0.42); if (r.w * r.h > 40) (f.zones.deep = f.zones.deep || []).push(...P.flat(deep)); }
      const col = r === boss ? T[r.t][1] || WARM : T[r.t][1]; if (col && (R() > th.dark || r === boss || ['enter', 'down', 'crystal', 'fungus', 'flood', 'forge'].includes(r.t)) && !f.lights.some(l => l.a0 === a.i && r.t === 'kitchen')) P.lamps(f, a, col);
      else if (r.rough && !col && R() < 0.5) { const free = R.mix(c.filter(([x, y]) => !f.things.some(t => Math.hypot(t.x - x - 0.5, t.y - y - 0.5) < 1.6)))[0]; if (free) glow(f, free, R, a.i); }
    });
    f.doors.forEach((d, i) => { if (i % 3 || ['secret', 'arch'].includes(d.k) || R() <= th.dark) return;      // факел у двери, со стороны комнаты
      const s = [1, -1].flatMap(u => [0.9, -0.9].map(v => (d.a ? [d.x + u * 0.3, d.y + v] : [d.x + v, d.y + u * 0.3]))).find(([x, y]) => id[Math.floor(y) * W + Math.floor(x)] >= 0); if (s) f.lights.push({ i: P.next(f), x: s[0], y: s[1], r: 3.4, c: WARM }); });
    f.lights = f.lights.filter(q => { const x = Math.floor(q.x), y = Math.floor(q.y); return id[y * W + x] >= 0 || way[y * W + x]; });
    if (o.theme === 'mine') rails(f, wayC, rooms, R);
    const straight = wayC.filter(([x, y]) => { const e = (i, j) => way[(y + j) * W + x + i] || id[(y + j) * W + x + i] >= 0; return (e(1, 0) && e(-1, 0) && !e(0, 1) && !e(0, -1)) || (e(0, 1) && e(0, -1) && !e(1, 0) && !e(-1, 0)); }), clear = (x, y, d = 2.2) => !f.doors.some(q => Math.hypot(q.x - x - 0.5, q.y - y - 0.5) < d);
    if (o.rubble) {
      const z = (f.zones.rough = f.zones.rough || []), n = Math.max(2, Math.round(rooms.length / 4)), pick = R.mix(straight.filter(([x, y]) => clear(x, y))).slice(0, n);
      pick.forEach(([x, y]) => { for (const [i, j] of [[0, 0], [1, 0], [-1, 0], [0, 1], [0, -1]]) { const k = (y + j) * W + x + i; if (way[k] && id[k] < 0) { z.push(x + i, y + j); f.things.push({ k: 'rubble', x: x + i + 0.3 + R() * 0.4, y: y + j + 0.3 + R() * 0.4, a: R() * 6, s: 1.2 }); } } });
      R.mix(rooms.filter(r => r !== boss && r !== vault && !r.round && !r.rough && r.w > 5 && r.h > 4 && !['enter', 'down', 'cache', 'flood'].includes(r.t))).slice(0, Math.ceil(n / 2)).forEach(r => {      // обвалился угол комнаты
        const L = R.mix([[0, 0], [1, 0], [0, 1], [1, 1]]).find(([i, j]) => !f.doors.some(d => Math.hypot(d.x - (r.x + i * r.w), d.y - (r.y + j * r.h)) < 3.6)); if (!L) return; const [i, j] = L, sx = i ? -1 : 1, sy = j ? -1 : 1, x0 = i ? r.x + r.w - 1 : r.x, y0 = j ? r.y + r.h - 1 : r.y;
        for (const [a, b] of [[0, 0], [1, 0], [0, 1]]) f.cut.push(x0 + sx * a, y0 + sy * b); const near = [[2, 0], [1, 1], [0, 2], [2, 1], [1, 2]]; near.forEach(([a, b]) => { const x = x0 + sx * a, y = y0 + sy * b; if (P.has(r.s, x + 0.5, y + 0.5)) { z.push(x, y); f.things.push({ k: 'rubble', x: x + 0.5, y: y + 0.5, a: R() * 6, s: 1.25 }); } });
        f.things = f.things.filter(t => t.k === 'rubble' || !(Math.abs(t.x - x0 - 0.5) < 2.4 && Math.abs(t.y - y0 - 0.5) < 2.4 && t.a0 === r.i && Math.abs(t.x - x0) + Math.abs(t.y - y0) < 3.4));
      });
    }
    tidy(f);
    /* кто и что ждёт героев: сами существа, клад и ловушки подбирает сайт (turntables/plan_stock.py) */
    let i = P.next(f); const spot = (k, r, v, x, y, c) => f.spots.push(Object.assign({ i: i++, k, a: r ? r.i : 0, v, x: x ?? r.cx + 0.5, y: y ?? r.cy + 0.5 }, c ? { c } : {})), chest = r => f.things.find(t => t.a0 === r.i && t.k === 'chest');
    const calm = new Set(['enter', 'down', 'vault', 'captive', 'relic', 'exit', 'cache']); let quiet = 0;
    rooms.forEach(r => { if (calm.has(r.t) || r === boss) return; if (R() < 0.5 + quiet * 0.25) { quiet = 0; const u = R(); spot('foe', r, u < 0.5 ? 1 : u < 0.86 ? 2 : 3); } else quiet++; });
    if (boss) spot('boss', boss, 3); const put = (r, v) => { let c = chest(r); if (!c) { P.furnish(Object.assign(f), r.a, R); c = chest(r); } const x = c ? c.x : r.cx + 0.5, y = c ? c.y : r.cy + 0.5; spot('cache', r, v, x, y); };
    const rich = o.guard === 'vault' || o.guard === 'relic'; if (vault && rich) { if (o.guard === 'relic') f.things.push({ k: 'chest', x: vault.x + vault.w - 0.8, y: vault.y + vault.h - 0.8, a: 0, s: 1, a0: vault.i }); put(vault, 3); } else if (boss) { const q = o.guard === 'captive' && !vault && nook(f, boss, 1); if (q) f.things.push({ k: 'cage', x: q[0] + 0.5, y: q[1] + 0.5, a: 0, s: 1, a0: boss.i }); if (!chest(boss)) f.things.push({ k: 'chest', x: boss.cx + 0.5, y: boss.cy + 1.8, a: 0, s: 1, a0: boss.i }); put(boss, rich ? 3 : 2); }
    rooms.filter(r => r.t === 'cache').forEach(r => put(r, 2)); R.mix(rooms.filter(r => r !== boss && !calm.has(r.t) && chest(r))).slice(0, 2).forEach(r => put(r, 1));
    const nT = Math.max(1, Math.round(rooms.length / 4)), hall = R.mix(straight.filter(([x, y]) => clear(x, y, 1.4) && !(f.zones.rough || []).some((v, k, z) => !(k % 2) && v === x && z[k + 1] === y))).slice(0, Math.ceil(nT * 0.6)); hall.forEach(([x, y]) => spot('trap', null, 1, x + 0.5, y + 0.5, [[x, y]]));
    if ((vault && rich) || rooms.some(r => r.t === 'cache')) { const r = (rich && vault) || rooms.find(q => q.t === 'cache'), c = chest(r); if (c) spot('trap', r, 2, c.x, c.y, [[Math.floor(c.x), Math.floor(c.y) + (P.has(r.s, c.x, c.y + 1) ? 1 : 0)]]); }
    R.mix(rooms.filter(r => !calm.has(r.t) && r !== boss && r.t !== 'flood')).slice(0, Math.floor(nT * 0.4)).forEach(r => { const d = r.gates[0]; if (!d) return; const x = d.x + (d.a ? (d.x < r.cx ? 0.5 : -0.5) : 0), y = d.y + (d.a ? 0 : d.y < r.cy ? 0.5 : -0.5); if (P.has(r.s, x, y)) spot('trap', r, 1, x, y, [[Math.floor(x), Math.floor(y)]]); });
  }
  /* свободный угол комнаты в n клеток: подальше от середины и от дверей */
  function nook(f, r, n) { const s = new Set(P.cells(r.s).map(q => q[1] * 1000 + q[0])), all = (x, y) => { for (let j = 0; j < n; j++) for (let i = 0; i < n; i++) if (!s.has((y + j) * 1000 + x + i)) return false; return !f.doors.some(d => Math.hypot(d.x - x - n / 2, d.y - y - n / 2) < n / 2 + 1) && !f.stairs.some(q => x < q.x + q.w && x + n > q.x && y < q.y + q.h && y + n > q.y); }; return P.cells(r.s).filter(q => all(q[0], q[1])).sort((a, b) => Math.hypot(b[0] + n / 2 - r.cx - 0.5, b[1] + n / 2 - r.cy - 0.5) - Math.hypot(a[0] + n / 2 - r.cx - 0.5, a[1] + n / 2 - r.cy - 0.5))[0]; }
  /* что оказалось в камне — убрать */
  function tidy(f) { const g = P.grid(f), ok = q => g[Math.floor(q.y) * f.W + Math.floor(q.x)] >= 0; f.lights = f.lights.filter(ok); f.things = f.things.filter(ok); }
  /* горсть светящихся грибов: и вещь, и свет */
  function glow(f, [x, y], R, a0) { for (let k = 0; k < 5; k++) f.things.push({ k: 'fungus', x: x + 0.5 + Math.cos(k * 2.4) * (0.3 + k * 0.16), y: y + 0.5 + Math.sin(k * 2.4) * (0.3 + k * 0.16), a: 0, s: 0.6 + R() * 0.6, a0 }); f.lights.push({ i: P.next(f), x: x + 0.5, y: y + 0.5, r: 5 + R() * 3, c: GREEN, h: 1, a0 }); }
  function rails(f, wayC, rooms, R) {        // рельсы: от входа по ходам к дальнему забою
    const ends = rooms.filter(r => ['ore', 'face'].includes(r.t)); if (!ends.length) return; const s = rooms[0], g = P.grid(f), W = f.W;
    ends.slice(0, 3).forEach(e => { const d = P.steps(f, e.cx, e.cy); let x = s.cx, y = s.cy; if (d[y * W + x] < 0) return; const p = [[x, y]]; let guard = 0; while (d[y * W + x] > 0 && guard++ < 400) { const pv = p.length > 1 ? [p[p.length - 1][0] - p[p.length - 2][0], p[p.length - 1][1] - p[p.length - 2][1]] : [0, 0], n = [pv, ...DIR].find(([i, j]) => (i || j) && g[(y + j) * W + x + i] >= 0 && d[(y + j) * W + x + i] === d[y * W + x] - 1); x += n[0]; y += n[1]; p.push([x, y]); } f.things.unshift({ k: 'rail', x: s.cx + 0.5, y: s.cy + 0.5, a: 0, s: 1, p: P.slim(p.slice(2).map(q => [q[0] + 0.5, q[1] + 0.5]), 0.05) }); });
  }

  P.dungeon = o => {
    o = Object.assign({ theme: 'mix', size: 'medium', floors: 1, water: 1, rubble: 1, boss: 'deep', guard: 'vault', seed: 1 }, o); const R = rand(o.seed * 7919 + 13), floors = [], N = clamp(o.floors, 1, 5); let at = null;
    for (let n = 0; n < N; n++) { let L = null; for (let t = 0; t < 8 && !L; t++) { const q = level(o, R, n, n === N - 1, at); if (q.f.areas.length > 4) L = q; } if (!L) throw new Error('не построилось'); L.f.name = N > 1 ? `Этаж ${n + 1}` : ''; floors.push(L.f); at = L.exit; }
    return { v: 1, kind: 'dungeon', theme: o.theme, look: 'color', seed: o.seed, o, floors };
  };

  /* один этаж под готовым: at — где над ним лестница (для «Добавить этаж», ops.js) */
  P.below = (kind, o, seed, n, at) => { const R = rand(seed * 6151 + 7); o = Object.assign({ theme: 'mix', size: 'medium', water: 1, rubble: 1, boss: 'deep', guard: 'vault' }, o); for (let t = 0; t < 8; t++) { const L = kind === 'cave' ? grotto(o, R, n, true, at) : level(o, R, n, true, at); if (kind === 'cave' || L.f.areas.length > 4) return L.f; } return null; };

  /* ---------- пещера ---------- */
  P.cave = o => {
    o = Object.assign({ size: 'medium', floors: 1, water: 1, rubble: 1, boss: 'deep', guard: 'vault', seed: 1 }, o); const R = rand(o.seed * 104729 + 5), N = clamp(o.floors, 1, 5), floors = []; let at = null;
    for (let n = 0; n < N; n++) { const L = grotto(o, R, n, n === N - 1, at); L.f.name = N > 1 ? `Уровень ${n + 1}` : ''; floors.push(L.f); at = L.exit; }
    return { v: 1, kind: 'cave', theme: 'cave', look: 'color', seed: o.seed, o, floors };
  };
  function grotto(o, R, n, last, at) {
    const [, W, H] = P.SIZES[o.size] || P.SIZES.medium; let g, big;
    for (let t = 0; t < 12; t++) {
      g = new Uint8Array(W * H); for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) { const e = Math.min(x, y, W - 1 - x, H - 1 - y); g[y * W + x] = e < 2 ? 1 : R() < 0.44 + 0.035 * Math.max(0, 6 - e) ? 1 : 0; } const nb = (x, y) => { let s = 0; for (let j = -1; j < 2; j++) for (let i = -1; i < 2; i++) s += x + i < 0 || y + j < 0 || x + i >= W || y + j >= H ? 1 : g[(y + j) * W + x + i]; return s; };
      for (let k = 0; k < 5; k++) { const h = g.slice(); for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) h[y * W + x] = nb(x, y) >= 5 ? 1 : 0; g = h; }
      if (at) for (let j = -2; j < 3; j++) for (let i = -2; i < 3; i++) if (Math.hypot(i, j) < 2.6) g[clamp(at[1] + j, 2, H - 3) * W + clamp(at[0] + i, 2, W - 3)] = 0;
      const seen = new Uint8Array(W * H), parts = []; for (let k = 0; k < g.length; k++) if (!g[k] && !seen[k]) { const q = [k]; seen[k] = 1; for (let h = 0; h < q.length; h++) for (const d of [1, -1, W, -W]) if (!g[q[h] + d] && !seen[q[h] + d]) { seen[q[h] + d] = 1; q.push(q[h] + d); } parts.push(q); }
      parts.sort((a, b) => b.length - a.length); big = parts.filter(q => q.length >= 14); parts.filter(q => q.length < 14).forEach(q => q.forEach(k => (g[k] = 1)));
      for (let i = 1; i < big.length; i++) { let b = [1e9]; for (const p of big[i]) for (const q of big[0]) { const d = Math.hypot((p % W) - (q % W), ((p / W) | 0) - ((q / W) | 0)); if (d < b[0]) b = [d, p, q]; } const [d, p, q] = b, wob = R() * 6; for (let t2 = 0; t2 <= 1; t2 += 0.4 / d) { const x = clamp(Math.round((p % W) + ((q % W) - (p % W)) * t2 + Math.sin(t2 * 5 + wob) * 0.8), 2, W - 3), y = clamp(Math.round(((p / W) | 0) + (((q / W) | 0) - ((p / W) | 0)) * t2), 2, H - 3); for (const k of [y * W + x, y * W + x + 1, (y + 1) * W + x]) if (g[k] && k % W < W - 2 && k < (H - 2) * W) { g[k] = 0; big[0].push(k); } } big[0].push(...big[i]); }
      if (big.length && big[0].length > W * H * 0.3) break;
    }
    const c = []; for (let k = 0; k < g.length; k++) if (!g[k]) c.push(k % W, (k / W) | 0); const f = P.floor({ W, H, seed: 1 + ((R() * 1e6) | 0) }), cells = P.cells({ t: 'cells', c }); f.areas.push({ i: 1, k: 'cave', s: { t: 'cells', c }, n: 'Грот', t: 'cave', r: 1 });
    const room = ([x, y]) => { let s = 0; for (let j = -1; j < 2; j++) for (let i = -1; i < 2; i++) s += g[(y + j) * W + x + i]; return s === 0; }, open = cells.filter(room), far = (list, L) => list.reduce((m, q) => { const d = Math.min(...L.map(s => Math.hypot(s[0] - q[0], s[1] - q[1]))); return d > m[0] ? [d, q] : m; }, [-1, list[0]])[1];
    const start = at ? open.reduce((m, q) => { const d = Math.hypot(q[0] - at[0], q[1] - at[1]); return d < m[0] ? [d, q] : m; }, [1e9, open[0]])[1] : open.reduce((m, q) => (q[0] < m[0] ? q : m), open[0]);
    let i = 2; const steps = P.steps(f, start[0], start[1]), end = open.slice().sort((a, b) => steps[b[1] * W + b[0]] - steps[a[1] * W + a[0]])[0];
    f.stairs.push({ i: i++, x: start[0] - 1, y: start[1], w: 2, h: 2, to: n - 1, d: 'up' }); if (!last) f.stairs.push({ i: i++, x: end[0] - 1, y: end[1], w: 2, h: 2, to: n + 1, d: 'down' });
    f.stairs.forEach(q => { for (const [x, y] of P.cells({ t: 'rect', x: q.x, y: q.y, w: 2, h: 2 })) if (g[y * W + x]) { g[y * W + x] = 0; f.areas[0].s.c.push(x, y); } });
    if (o.water) {                           // река: вброд по колено, на плёсах глубоко
      const wet = new Set(), deep = new Set(), a = [0, H * (0.2 + R() * 0.6)], b = [W, H * (0.2 + R() * 0.6)], m = [W * (0.35 + R() * 0.3), H * (0.3 + R() * 0.4)], w1 = R() * 6, on = (x, y, r, S) => { for (let j = Math.floor(y - r); j <= y + r; j++) for (let k = Math.floor(x - r); k <= x + r; k++) if (Math.hypot(k + 0.5 - x, j + 0.5 - y) < r && k > 0 && j > 0 && k < W && j < H && !g[j * W + k]) S.add(j * W + k); };
      for (let t = 0; t <= 1; t += 0.004) { const u = 1 - t, x = u * u * a[0] + 2 * u * t * m[0] + t * t * b[0], y = u * u * a[1] + 2 * u * t * (m[1] * 2 - (a[1] + b[1]) / 2) + t * t * b[1] + Math.sin(t * 14 + w1) * 1.6; on(x, y, 1.35, wet); if (Math.sin(t * 22 + w1) > 0.25) on(x, y, 0.75, deep); }
      on(m[0], m[1], 4.2, wet); on(m[0], m[1], 2.8, deep); const near = k => f.stairs.some(q => Math.hypot((k % W) - q.x - 0.5, ((k / W) | 0) - q.y - 0.5) < 2.4), out = S => [...S].filter(k => !near(k)).flatMap(k => [k % W, (k / W) | 0]); f.zones.water = out(wet); f.zones.deep = out(deep);
    }
    const wet = new Set(); (f.zones.water || []).forEach((v, k, z) => { if (!(k % 2)) wet.add(z[k + 1] * W + v); }); const dry = R.mix(open.filter(q => !wet.has(q[1] * W + q[0]) && !f.stairs.some(s => Math.hypot(s.x + 1 - q[0] - 0.5, s.y + 1 - q[1] - 0.5) < 2.5))), some = k => dry.splice(0, Math.min(k, dry.length)), add = (k, q, s = 1) => f.things.push({ k, x: q[0] + 0.3 + R() * 0.4, y: q[1] + 0.3 + R() * 0.4, a: R() * 6, s });
    const area = open.length / 400, z = (f.zones.rough = []); some(Math.round(16 * area)).forEach(q => add('rubble', q)); some(Math.round(9 * area)).forEach(q => add('stalagmite', q, 0.7 + R() * 0.8)); some(Math.round(5 * area)).forEach(q => add('bones', q));
    if (o.rubble) some(Math.round(4 * area)).forEach(q => { for (const [x, y] of [[0, 0], [1, 0], [0, 1], [-1, 0], [0, -1]]) if (!g[(q[1] + y) * W + q[0] + x] && !wet.has((q[1] + y) * W + q[0] + x)) { z.push(q[0] + x, q[1] + y); add('rubble', [q[0] + x, q[1] + y], 1.2); } });
    i = P.next(f); some(Math.round(7 * area)).forEach(q => glow(f, q, R, 1)); i = P.next(f);
    some(Math.round(4 * area)).forEach(q => { add('crystal', q, 1.1); f.lights.push({ i: i++, x: q[0] + 0.5, y: q[1] + 0.5, r: 5, c: VIOLET, h: 1 }); });
    f.start = P.cells({ t: 'round', x: start[0] + 0.5, y: start[1] + 1, r: 3.2 }).filter(([x, y]) => g[y * W + x] === 0 && !f.stairs.some(s => x >= s.x && x < s.x + 2 && y >= s.y && y < s.y + 2));
    f.lights.push({ i: i++, x: start[0] + 0.5, y: start[1] + 0.5, r: 7, c: WARM });
    i = P.next(f); const seeds = [start]; for (let k = 0; k < Math.round(5 * area) + 2; k++) seeds.push(far(open, seeds)); const den = end; if (last && o.boss !== 'none') { const rich = o.guard === 'vault' || o.guard === 'relic', by = [[-1, 1], [1, -1], [-1, -1], [1, 1], [0, 2], [2, 0], [-2, 0], [0, -2]].map(q => [den[0] + q[0], den[1] + q[1]]).find(q => g[q[1] * W + q[0]] === 0 && !(q[0] === den[0] + 1 && q[1] === den[1])); f.spots.push({ i: i++, k: 'boss', a: 1, v: 3, x: den[0] + 0.5, y: den[1] + 0.5 }, { i: i++, k: 'cache', a: 1, v: rich ? 3 : 2, x: den[0] + 1.5, y: den[1] + 0.5 }); if (by && o.guard === 'captive') f.things.push({ k: 'cage', x: by[0] + 0.5, y: by[1] + 0.5, a: 0, s: 1 }); if (by && o.guard === 'relic') f.things.push({ k: 'idol', x: by[0] + 0.5, y: by[1] + 0.5, a: 0, s: 1 }); if (o.guard === 'exit') { const q = open.filter(q => Math.hypot(q[0] - den[0], q[1] - den[1]) > 3 && Math.hypot(q[0] - den[0], q[1] - den[1]) < 9 && !f.stairs.some(s => Math.hypot(s.x - q[0], s.y - q[1]) < 3) && !f.lights.some(s => Math.hypot(s.x - q[0], s.y - q[1]) < 1.6)).sort((a, b) => Math.hypot(a[0] - den[0], a[1] - den[1]) - Math.hypot(b[0] - den[0], b[1] - den[1]))[0]; if (q) f.stairs.push({ i: i++, x: q[0], y: q[1], w: 2, h: 2, to: -1, d: 'up' }); } f.things.push({ k: 'nest', x: den[0] + 0.5, y: den[1] + 0.5, a: 0, s: 1.3 }, { k: 'chest', x: den[0] + 1.5, y: den[1] + 0.5, a: 0, s: 1 }, { k: 'coins', x: den[0] + 0.6, y: den[1] + 1.4, a: 0, s: 1 }); f.lights.push({ i: i++, x: den[0] + 0.5, y: den[1] + 0.5, r: 7, c: RED }); }
    seeds.slice(1).filter(q => Math.hypot(q[0] - den[0], q[1] - den[1]) > 6).forEach(q => { if (R() < 0.7) f.spots.push({ i: i++, k: 'foe', a: 1, v: R() < 0.6 ? 1 : 2, x: q[0] + 0.5, y: q[1] + 0.5 }); });
    some(Math.max(1, Math.round(2 * area))).forEach(q => f.spots.push({ i: i++, k: 'trap', a: 1, v: 1, x: q[0] + 0.5, y: q[1] + 0.5, c: [[q[0], q[1]]] }));
    tidy(f); return { f, exit: last ? null : end };
  }

  /* ---------- что умеет строить окно начала (start.js): настройки, переключатели, названия. Соседние файлы дописывают свои места ---------- */
  const list = o => Object.entries(o).map(([k, v]) => [k, Array.isArray(v) ? v[0] : v.t || v]), LEVELS = [1, 2, 3, 4, 5].map(n => [n, String(n)]), GUARD = [['boss', 'Главный враг', list(P.BOSS)], ['guard', 'Что он стережёт', list(P.GUARDS), o => o.boss !== 'none']];
  P.KINDS = {
    dungeon: {
      t: 'Подземелье', make: P.dungeon, def: { theme: 'mix', size: 'medium', floors: 1, boss: 'deep', guard: 'vault', rubble: 1, water: 1 }, sw: [['rubble', 'Обвалы'], ['water', 'Затопленные залы']],
      set: [['theme', 'Чем было', list(P.THEMES)], ['size', 'Размер', list(P.SIZES)], ['floors', 'Этажей', LEVELS], ...GUARD],
      name: o => ({ mix: ['Старые залы', 'Забытая крепость', 'Дом под холмом', 'Нижние палаты', 'Зал семи колонн'], crypt: ['Склеп Серых сестёр', 'Костяной двор', 'Усыпальница трёх королей', 'Тихие ниши', 'Гробница без имени'], prison: ['Каменный мешок', 'Яма Должника', 'Чёрные камеры', 'Застенок старой стражи', 'Железная тишина'], temple: ['Храм Потухшей свечи', 'Обитель Немых', 'Святилище под водой', 'Дом Солнца-в-камне', 'Часовня Двух лиц'], mine: ['Кривой забой', 'Медная глотка', 'Шахта Последнего фонаря', 'Штольня Рыжей жилы', 'Заваленный ярус'], lair: ['Паучья нора', 'Логово под корнями', 'Волчья яма', 'Смрадные норы', 'Дыра за водопадом'] })[o.theme],
    },
    cave: {
      t: 'Пещеры', make: P.cave, def: { size: 'medium', floors: 1, boss: 'deep', guard: 'vault', water: 1, rubble: 1 }, sw: [['water', 'Подземная река'], ['rubble', 'Завалы']],
      set: [['size', 'Размер', list(P.SIZES)], ['floors', 'Уровней', LEVELS], ['boss', 'Главный враг', [['deep', P.BOSS.deep], ['none', P.BOSS.none]]], GUARD[1]],
      name: () => ['Гулкие гроты', 'Сырая пасть', 'Пещеры Белой воды', 'Каменный лес', 'Звонкая расселина', 'Нижнее русло'],
    },
  };
})();
