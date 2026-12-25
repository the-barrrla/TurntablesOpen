/* Случайный мир: вид суши (FORMS), горы, климат, реки, первые места и дороги. Данные мира и кисти — world.js, пещеры — under.js.
   Подключается сразу после world.js и только в редакторе: экрану «Карта», печати и телевизору новые миры не нужны. */
(() => {
  'use strict';
  const { MW, MH, GW, GH, World, clamp, ss, rng, fbm, stroke, volcano, climate, rivers, roads } = MAP;

  /* ---------- названия ---------- */
  const SYL = [
    ['Вер', 'Мор', 'Кал', 'Тар', 'Ост', 'Гли', 'Рав', 'Сул', 'Бел', 'Дор', 'Лун', 'Эль', 'Хар', 'Вин', 'Ним'],
    ['а', 'е', 'о', 'и', ''],
    ['град', 'мар', 'дол', 'гард', 'вик', 'рин', 'тис', 'мир', 'нор', 'фелл', 'брод', 'стан'],
  ];
  const word = r => SYL[0][(r() * 15) | 0] + SYL[1][(r() * 5) | 0] + SYL[2][(r() * 12) | 0];

  /* ---------- виды суши ----------
     Вид — функция от случайных чисел. Она отвечает, где суша:
       at(x, y) — больше нуля суша, меньше — море (примерно −1…1);
       n: [клеток на изгиб, сила] — насколько изрезан берег;   warp — на сколько точек карты гнутся сами очертания;
       open: 1 — суша уходит за край карты;
       m: [хребтов, длина, ширина кисти] — горы;   volc: [x, y, r] — вулкан */
  const { hypot, abs, min, max, sin, cos, PI } = Math;
  const near = (L, x, y) => {
    let v = -1;
    for (const c of L) v = max(v, 1 - hypot(x - c[0], (y - c[1]) * 1.15) / c[2]);
    return v;
  };
  /* круги, которые не касаются друг друга: теснее — меньше круги */
  function spread(r, n, a, b, gap) {
    const L = [];
    for (let g = 0; L.length < n && g < 6000; g++) {
      const R = (a + r() ** 1.7 * (b - a)) * (1 - g / 15000), x = R * 0.75 + 70 + r() * (MW - R * 1.5 - 140), y = R * 0.7 + 60 + r() * (MH - R * 1.4 - 120);
      if (L.every(q => hypot(q[0] - x, q[1] - y) > (q[2] + R) * gap)) L.push([x, y, R]);
    }
    return L;
  }
  /* материк — не круг: к главному пятну прирастают два-три поменьше */
  const lumpy = (r, L) => L.flatMap(([x, y, R]) => [[x, y, R], ...Array.from({ length: 3 }, () => [x + cos((r.a = r() * 6.28)) * R * 0.62, y + sin(r.a) * R * 0.5, R * (0.5 + r() * 0.22)])]);
  const isles = (r, n, a, b, gap, m) => {
    const L = spread(r, n, a, b, gap);
    return { at: (x, y) => near(L, x, y), n: [18, 0.42], warp: 105, m };
  };
  /* расстояние до ломаной */
  const line = (p, x, y) => {
    let d = 1e9;
    for (let i = 1; i < p.length; i++) {
      const [ax, ay] = p[i - 1], bx = p[i][0] - ax, by = p[i][1] - ay, t = clamp(((x - ax) * bx + (y - ay) * by) / (bx * bx + by * by || 1));
      d = min(d, hypot(x - ax - bx * t, y - ay - by * t));
    }
    return d;
  };
  const LAND = {
    one: r => {
      const L = lumpy(r, [[800 + (r() - 0.5) * 80, 500 + (r() - 0.5) * 50, 470]]).concat([[520 + r() * 100, 500, 330], [1000 + r() * 100, 500, 330]]);
      return { at: (x, y) => near(L, x, y) };
    },
    few: r => {
      const L = lumpy(r, spread(r, 3, 225, 310, 1.12));
      return { at: (x, y) => near(L, x, y), n: [40, 0.42], m: [5, 7, 0.9] };
    },
    small: r => {
      const L = lumpy(r, spread(r, 6, 130, 220, 1.02));
      return { at: (x, y) => near(L, x, y), n: [30, 0.36], m: [7, 5, 0.75] };
    },
    neck: r => {
      const y0 = 420 + r() * 160, y1 = 420 + r() * 160, L = lumpy(r, [[430, y0, 330], [1180, y1, 330]]), p = [[560, y0], [800, (y0 + y1) / 2 + (r() - 0.5) * 160], [1060, y1]];
      return { at: (x, y) => max(near(L, x, y), 0.62 - line(p, x, y) / 95), n: [38, 0.42] };
    },
    cracked: r => {
      const L = [[800, 500, 560], [480, 500, 360], [1120, 500, 360]], a0 = r() * PI, cx = 740 + r() * 120, cy = 450 + r() * 100;
      const cuts = Array.from({ length: 4 }, (_, k) => {
        const a = a0 + (k / 4) * 2 * PI + (r() - 0.5) * 0.9, p = [[cx, cy]];
        for (let q = 1, b = a; q < 9; q++) p.push([p[q - 1][0] + cos((b += (r() - 0.5) * 0.7)) * 125, p[q - 1][1] + sin(b) * 100]);
        return p;
      });
      return { at: (x, y) => min(near(L, x, y) + 0.12, min(...cuts.map(p => line(p, x, y))) / 85 - 0.42), n: [26, 0.4], warp: 170, m: [6, 5, 0.85] };
    },
    many: r => isles(r, 15, 74, 160, 1, [9, 3, 0.62]),
    isles: r => isles(r, 46, 30, 104, 0.94, [8, 2, 0.5]),
    chain: r => {
      const a = r() < 0.5 ? 1 : -1, b = r() * 0.8, L = Array.from({ length: 13 }, (_, k) => {
        const t = k / 12;
        return [140 + t * 1320 + (r() - 0.5) * 30, 500 + a * sin(t * PI * 1.6 - b) * 250 + (r() - 0.5) * 110, k % 3 === 1 ? 88 + r() * 40 : 44 + r() * 26];
      });
      return { at: (x, y) => near(L, x, y), n: [18, 0.4], warp: 80, m: [9, 3, 0.55] };
    },
    ring: r => {
      const g = r() * 6.28, gx = 800 + cos(g) * 385, gy = 500 + sin(g) * 285, mid = [[800 + (r() - 0.5) * 120, 500 + (r() - 0.5) * 80, 70]];
      return { at: (x, y) => max(near(mid, x, y), min(1 - abs(hypot((x - 800) / 1.35, y - 500) - 285) / 135, line([[800 + (gx - 800) * 0.7, 500 + (gy - 500) * 0.7], [800 + (gx - 800) * 1.5, 500 + (gy - 500) * 1.5]], x, y) / 62 - 0.75)), n: [34, 0.4], warp: 130, m: [6, 6, 0.8] };
    },
    moon: r => {
      const a = r() * 6.28, bx = 800 + cos(a) * 300, by = 500 + sin(a) * 210, L = [[bx + cos(a) * 40, by + sin(a) * 30, 62], [bx + 90, by - 90, 44]];
      return { at: (x, y) => max(near(L, x, y), min(1 - hypot((x - 800) / 1.35, y - 500) / 440, (hypot((x - bx) / 1.35, y - by) / 285 - 1) * 1.1)), n: [36, 0.38], warp: 70, m: [5, 7, 0.9] };
    },
    volc: r => {
      const x0 = 760 + r() * 80, y0 = 470 + r() * 60, L = [[x0, y0, 330], ...Array.from({ length: 9 }, (_, k) => [x0 + cos(k * 0.7 + r() * 0.4) * (470 + r() * 120), y0 + sin(k * 0.7) * (330 + r() * 60), 34 + r() * 44])];
      return { at: (x, y) => near(L, x, y), n: [26, 0.36], m: [2, 3, 0.8], volc: [x0, y0, 92] };
    },
    strait: r => {
      const a = (r() - 0.5) * 1.1, s = r() * 99, L = Array.from({ length: 5 }, (_, k) => [800 + (r() - 0.5) * 120 - sin(a) * (k - 2) * 210, 500 + (k - 2) * 190, 36 + r() * 40]);
      return { open: 1, at: (x, y) => max(near(L, x, y), clamp((abs((x - 800) * cos(a) + (y - 500) * sin(a) + fbm(x / 420, y / 420, 2, s) * 190) - 185) / 260, -1, 1)), n: [44, 0.4], m: [6, 8, 1] };
    },
    gulf: r => {
      const side = (r() * 3) | 0, out = side ? [[800, 500], [side === 1 ? -60 : 1660, 380 + r() * 240]] : [[800, 500], [600 + r() * 400, 1060]], L = Array.from({ length: 5 }, () => [560 + r() * 480, 380 + r() * 240, 36 + r() * 52]);
      return { open: 1, at: (x, y) => max(near(L, x, y), clamp(min(hypot((x - 800) / 1.55, y - 500) - 275, line(out, x, y) - 62) / 190, -1, 1)), n: [42, 0.42], m: [6, 8, 1] };
    },
    cape: r => {
      const s = r() * 6, w = 190 + r() * 60, p = [[800, 0], [800 + sin(s) * 110, 330], [800 + sin(s + 1.3) * 190, 600], [800 + sin(s + 2.2) * 230, 800]], L = Array.from({ length: 4 }, () => [220 + r() * 1160, 640 + r() * 220, 38 + r() * 46]);
      return { open: 1, at: (x, y) => max(near(L, x, y), 1 - line(p, x, y) / (w * (1.15 - y / 2600)), clamp((130 - y) / 170, -1, 1)), n: [38, 0.4], m: [5, 8, 0.95] };
    },
    fjord: r => {
      const f = r() < 0.5 ? 1 : -1, X = x => (f > 0 ? x : MW - x), cuts = Array.from({ length: 10 }, (_, k) => {
        const y = 30 + k * 104 + (r() - 0.5) * 60, l = 60 + r() * 400;
        return [[1120, y], [960 - l * 0.4, y + (r() - 0.5) * 110], [960 - l, y + (r() - 0.5) * 220]];
      }), L = Array.from({ length: 9 }, (_, k) => [1050 + r() * 130, 60 + k * 108 + (r() - 0.5) * 90, 34 + r() ** 2 * 70]);
      return { open: 1, at: (x, y) => max(near(L, X(x), y), min(clamp((985 - X(x)) / 190, -1, 1), min(...cuts.map(p => line(p, X(x), y))) / 62 - 0.36)), n: [16, 0.3], warp: 100, m: [7, 8, 0.85] };
    },
    coast: () => {
      const L = [[1300, 180, 620], [1500, 620, 640], [1050, 60, 420], [1080, 900, 330]];
      return { open: 1, at: (x, y) => near(L, x, y) };
    },
    lakes: r => {
      const L = spread(r, 17, 44, 165, 1.08);
      return { open: 1, at: (x, y) => 0.55 - 1.5 * max(0, near(L, x, y) + 0.12), n: [20, 0.42], warp: 150, m: [4, 6, 0.75] };
    },
    inland: () => ({ open: 1, at: (x, y) => near([[800, 500, 2600]], x, y), m: [5, 9, 1] }),
  };
  /* вид, название, раздел окна «С чего начать» */
  const FORMS = [
    ['one', 'Один большой материк', 'Материки'],
    ['few', 'Несколько материков', 'Материки'],
    ['small', 'Малые материки', 'Материки'],
    ['neck', 'Перешеек', 'Материки'],
    ['many', 'Крупные острова', 'Острова'],
    ['isles', 'Россыпь островов', 'Острова'],
    ['chain', 'Гряда островов', 'Острова'],
    ['volc', 'Вулканический остров', 'Острова'],
    ['cracked', 'Расколотый материк', 'Необычная суша'],
    ['ring', 'Кольцо', 'Необычная суша'],
    ['moon', 'Полумесяц', 'Необычная суша'],
    ['gulf', 'Внутреннее море', 'Необычная суша'],
    ['strait', 'Два берега', 'Край материка'],
    ['cape', 'Полуостров', 'Край материка'],
    ['fjord', 'Фьорды', 'Край материка'],
    ['coast', 'Побережье', 'Край материка'],
    ['lakes', 'Озёрный край', 'Край материка'],
    ['inland', 'Глубина материка', 'Край материка'],
  ];
  const WHOLE = FORMS.filter(f => f[2] !== 'Край материка').map(f => f[0]);          // целый мир, а не кусок: с такого начинается новая карта

  /* ---------- мир ---------- */
  function random(seed, form = 'one') {
    const w = new World(), r = rng(seed);
    const name = (k, x, y) => MAP.names?.at(w, k, x, y, r) || word(r);
    w.seed = seed;
    w.title = word(r);
    const { at, n: [bend, rough] = [52, 0.55], m: [count, long, wide] = [4, 9, 1], warp = 90, open, volc } = (LAND[form] || LAND.one)(r);
    for (let j = 0; j < GH; j++)
      for (let i = 0; i < GW; i++) {
        const x = i * 4, y = j * 4;
        const dx = fbm(i / 36, j / 36, 3, seed + 301) * warp, dy = fbm(i / 36, j / 36, 3, seed + 302) * warp;
        const v = at(x + dx, y + dy) * 0.75 + fbm(i / bend, j / bend, 5, seed) * rough - 0.1 - (open ? 0 : ss(0.86, 1, max(abs(x - 800) / 800, abs(y - 500) / 500)) * 0.8);
        w.H[j * GW + i] = v < 0 ? max(-0.9, v * 0.9) : 0.03 + v * 0.22;
      }
    const ridge = [];
    for (let k = 0; k < count; k++) {
      let x = 0, y = 0, g = 400;
      do {
        x = 120 + r() * (MW - 240);
        y = 100 + r() * (MH - 200);
      } while (w.h(x, y) < 0.08 && --g);
      if (!g) continue;
      let a = r() * 6.28;
      const p = [[x, y]];
      for (let q = 0; q < long; q++) {
        a += (r() - 0.5) * 0.9;
        x += cos(a) * 52 * wide;
        y += sin(a) * 40 * wide;
        if (w.h(x, y) < 0.05) break;
        p.push([x, y]);
      }
      ridge.push(p.slice());
      stroke(w, 'hills', p, 110 * wide, 1);
      stroke(w, 'mount', p, 66 * wide, 0.95);
    }
    climate(w);
    if (volc) volcano(w, ...volc);
    for (let k = 0, g = 1600; k < 13 && g--;) {
      const x = 60 + r() * 1480, y = 60 + r() * 880;
      if (w.h(x, y) > 0.34 && w.rivers.every(q => hypot(q.x - x, q.y - y) > 80) && w.volcs.every(q => hypot(q.x - x, q.y - y) > q.r)) {
        w.rivers.push({ x, y });
        k++;
      }
    }
    rivers(w);
    w.rivers = w.rivers.filter(q => q.p);
    const riv = w.rivers.map(q => q.p[q.p.length - 6] || q.p[0]);
    for (let k = 0, g = 5000; k < 12 && g--;) {
      let x = 80 + r() * 1440, y = 80 + r() * 820;
      if (riv.length && r() < 0.5) {
        const m = riv[(r() * riv.length) | 0];
        x = m[0] + (r() - 0.5) * 40;
        y = m[1] + (r() - 0.5) * 40;
      }
      const h = w.h(x, y);
      if (h < 0.03 || h > 0.26 || w.at(w.B, x, y) === 5 || !w.places.every(q => hypot(q.x - x, q.y - y) > 120) || !w.volcs.every(q => hypot(q.x - x, q.y - y) > q.r * 1.3)) continue;
      w.places.push({ id: -1 - k, x, y, k: k < 3 ? 'city' : ['village', 'castle', 'village', 'tower', 'ruins', 'dungeon', 'village', 'temple', 'village'][k - 3], cap: k < 3 ? 1 : 0, t: '' });
      k++;
    }
    /* от столиц расходятся страны, у каждой свой язык названий */
    if (MAP.claim(w))
      for (const l of w.lands) {
        l.n = MAP.names?.lang(w, l);
        l.t = MAP.names?.fresh(w, l.n, 'land', r) || word(r);
      }
    for (const p of w.places) p.t = name(p.k, p.x, p.y);
    const P = w.places.filter(p => 'city village castle'.includes(p.k));
    P.slice(1).forEach((p, n) => {
      const q = P.slice(0, n + 1).sort((a, b) => hypot(a.x - p.x, a.y - p.y) - hypot(b.x - p.x, b.y - p.y))[0];
      if (hypot(q.x - p.x, q.y - p.y) < 480) w.roads.push({ a: q.id, b: p.id });
    });
    roads(w);
    /* имена морю и хребту */
    let sea = null, sb = -1e9;
    for (let y = 110; y < MH - 80; y += 30)
      for (let x = 230; x < MW - 220; x += 40) {
        let bad = 0;
        for (let a = -4; a <= 4; a++) for (const b of [-34, 0, 34]) if (w.h(x + a * 45, y + b) > -0.03) bad++;
        const q = -bad * 40 - abs(y - 820) * 0.2;
        if (q > sb) {
          sb = q;
          sea = [x, y];
        }
      }
    if (sea && sb > -200) w.names.push({ t: word(r) + 'ское море', x: sea[0], y: sea[1], len: 330, bend: 18, k: 'sea' });
    const p = ridge.sort((a, b) => b.length - a.length)[0];
    if (p && p.length > 3) {
      const a = p[0], b = p[p.length - 1], m = p[p.length >> 1];
      let g = Math.atan2(b[1] - a[1], b[0] - a[0]);
      if (g > PI / 2) g -= PI;
      if (g < -PI / 2) g += PI;
      const t = MAP.names ? name('mount', m[0], m[1]) : 'Хребет ' + word(r);
      w.names.push({ t, x: m[0], y: m[1], len: clamp(p.length * 40, 120, min(340, 40 + t.length * 20)), ang: clamp(g, -0.9, 0.9), bend: -10, k: 'mount' });
    }
    return w;
  }

  Object.assign(MAP, { word, random, FORMS, WHOLE });
})();
