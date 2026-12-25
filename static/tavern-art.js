/* Рисунки для игр в таверне: фигуры драконьих шахмат, карты «Ставки трёх драконов», крысы, напёрстки. Одни и те же на планшете
   (static/tavern-games-more.js) и на телевизоре (static/tavern-tv-more.js). Цвета свои: это вещи на столе, темой сайта они не красятся. */
(function () {
  'use strict';
  var BASE = 'M12 45h24l-2.500-5h-19Z';
  /* силуэт, вырез (тёмным поверх), глаз */
  var P = {
    S: ['M24 23C15 5 3 7 4 20C7 29 18 29 24 25C30 29 41 29 44 20C45 7 33 5 24 23ZM20 25h8l3.500 14h-15Z', 'M24 23v14', '', [24, 13, 5]],
    G: ['M14 39C12 27 14 17 21 12L19 3L28 9C35 10 38 14 38 18L44 25L36 26C31 26 29 28 31 32L35 39Z', 'M18 37c-1-8 1-14 6-19M23 38c-1-5 0-8 2-11', [31, 16]],
    R: ['M11 39C9 26 13 18 21 15L9 6L25 10L22 2L34 11C40 13 44 18 46 23L39 24L42 29L33 27C29 28 28 31 33 39Z', 'M15 37c-1-8 2-14 8-17M20 38c0-5 1-8 4-11', [32, 17]],
    W: ['M17 39C17 28 19 25 24 25C29 25 31 28 31 39ZM24 7C30 7 32 12 31.500 18L28 24H20L16.500 18C16 12 18 7 24 7Z M36 4L39 11H37.200V39H34.800V11H33Z', 'M18 16h12M24 16v7', ''],
    O: ['M16 10C5 5 1 22 9 31L15 27L18 30L19 39H29C30 39 30 36 28 35L30 30L33 27L39 31C47 22 43 5 32 10C28 7 20 7 16 10Z', 'M20 25l-1 6M28 25l1 6M14 14c-4 1-5 7-3 11M34 14c4 1 5 7 3 11', [20, 17], 0, [28, 17]],
    U: ['M13 39C12 27 16 17 23 13L33 0L30 13C36 16 41 23 43 29L38 33L29 28C27 31 29 35 33 39Z', 'M17 37c-1-9 2-15 8-19M22 38c-1-5 1-8 3-11', [31, 20]],
    H: ['M24 1L28.500 8V25H36V30H28.500V39H19.500V30H12V25H19.500V8Z', 'M24 8v17', ''],
    T: ['M24 4C36 9 38 21 37 39H11C10 21 12 9 24 4Z', '', [20.5, 23], 0, [27.5, 23], 'M24 13C31 13 33 20 31 27L24 33L17 27C15 20 17 13 24 13Z'],
    C: ['M24 3C35 11 36 21 33 29H15C12 21 13 11 24 3ZM16 31H32L34 39H14Z', 'M24 10v14M19 16h10', ''],
    M: ['M28 2L34 25L45 30Q24 39 3 30L14 25L20 12ZM16 34.500Q24 36.500 32 34.500L29 39H19Z', 'M14 25Q24 29 34 25', '', 0, 0, 'M24 13l1.500 3.500 3.700.3-2.800 2.500.9 3.700-3.300-2-3.300 2 .9-3.700-2.800-2.500 3.700-.3Z'],
    K: ['M22 1H26V5H30V9H26V13H22V9H18V5H22ZM8 14L16 23L24 14L32 23L40 14L36 34H12ZM13 36H35V39H13Z', 'M14 29h20', ''],
    P: ['M24 4L40 9C40 24 36 33 24 40C12 33 8 24 8 9Z', 'M24 11v21M15 18h18', ''],
    D: ['M13 18C5 17 3 9 6 4C8 9 11 11 15 11C19 6 29 6 33 11C37 11 40 9 42 4C45 9 43 17 35 18C37 30 31 36 24 40C17 36 11 30 13 18Z', 'M13 19h22M20 27q4 3 8 0M18 33l2 3M30 33l-2 3', [19, 23], 0, [29, 23]],
    B: ['M13 39C6 34 9 26 18 26C26 26 27 23 21 19C13 14 16 5 26 6L27 1L31 5L36 3L35 8C41 10 44 14 44 19L35 20L42 24C36 26 31 22 28 18C37 24 38 32 31 34C28 35 31 37 35 39Z', 'M16 34q7-4 13-1', [33, 12]],
    E: ['M24 2C28 12 38 15 37 28C36 35 31 40 24 40C17 40 11 35 11 27C11 20 16 18 17 10C21 13 22 17 22 20C25 15 25 9 24 2Z', 'M19 33q5 4 10 0', [19, 26], 0, [29, 26]],
    druid: ['M40 5C41 25 34 36 20 36L14 42L11 39L17 33C11 18 22 7 40 5Z', 'M16 36L33 13M22 28v-9M27 21v-8M22 28h9M27 21h8', ''],
    princess: ['M7 13L16 21L24 8L32 21L41 13L37 34H11ZM12 36H36V40H12Z', 'M14 29h20', '', 0, 0, 'M24 21l3 4-3 4-3-4Z'],
    fool: ['M24 12C15 3 6 9 4 21C9 17 13 18 14 28H34C35 18 39 17 44 21C42 9 33 3 24 12ZM13 30H35V36H13Z', 'M24 13v15', '', [4, 24, 3]]
  };
  function shape(key, fill, ink) {
    var p = P[key], o = '<path d="' + p[0] + '" fill="' + fill + '"/>';
    if (p[3]) o += '<circle cx="' + p[3][0] + '" cy="' + p[3][1] + '" r="' + p[3][2] + '" fill="' + fill + '"/>';
    if (key === 'fool') o += '<circle cx="44" cy="24" r="3" fill="' + fill + '"/><circle cx="24" cy="9" r="3" fill="' + fill + '"/>';
    if (p[5]) o += '<path d="' + p[5] + '" fill="' + ink + '" stroke="none"/>';
    if (p[1]) o += '<path d="' + p[1] + '" fill="none" stroke-width="1.800"/>';
    [p[2], p[4]].forEach(function (e) { if (e) o += '<circle cx="' + e[0] + '" cy="' + e[1] + '" r="2" stroke="none" fill="' + (key === 'T' ? '#ffe9b0' : ink) + '"/>'; });
    return o;
  }
  /* фигура: большая буква — золотые, маленькая — алые */
  function piece(p, cls) {
    var gold = p === p.toUpperCase(), fill = gold ? '#f6c445' : '#d23a30', ink = gold ? '#4a2c05' : '#2c0504';
    return '<svg class="' + (cls || 'tga-piece') + '" viewBox="-1 -1 50 48" aria-hidden="true"><g stroke="' + ink + '" stroke-width="2.200" stroke-linejoin="round" stroke-linecap="round">' + shape(p.toUpperCase(), fill, ink) + '<path d="' + BASE + '" fill="' + fill + '"/></g></svg>';
  }

  /* карта: [верх, низ, цвет фигуры, рисунок, короткое имя, светлый ли верх] */
  var C = {
    black: ['#4a4a58', '#17171f', '#c9ccdc', 'R', 'Чёрный'], blue: ['#3f78c9', '#16305f', '#d5e6ff', 'R', 'Синий'], green: ['#3f8a4e', '#143d22', '#d9f5cf', 'R', 'Зелёный'], red: ['#c8402f', '#5c120d', '#ffdfc4', 'R', 'Красный'],
    white: ['#eef4f8', '#9db4c4', '#2d4a5e', 'R', 'Белый', 1], brass: ['#d8a350', '#7a4b16', '#fff1cf', 'R', 'Латунный'], bronze: ['#a8713a', '#4a2a10', '#ffe3bd', 'R', 'Бронзовый'], copper: ['#cf6f43', '#6a2a12', '#ffe2d0', 'R', 'Медный'],
    gold: ['#f6cf56', '#b27b12', '#4f2f02', 'R', 'Золотой', 1], silver: ['#cfd6e0', '#76829a', '#1f2a40', 'R', 'Серебряный', 1], tiamat: ['#7a2f6e', '#200a24', '#ffc9ef', 'R', 'Тиамат'], bahamut: ['#e9eefb', '#8aa0d8', '#22346e', 'R', 'Бахамут', 1],
    dracolich: ['#46584f', '#10201a', '#d7ffe8', 'R', 'Драколич'], archmage: ['#6d55b8', '#271a55', '#eadfff', 'M', 'Архимаг'], slayer: ['#8c3f3f', '#2f1010', '#ffe0d8', 'H', 'Драконоборец'], thief: ['#4c5a6b', '#161e28', '#d8e6f5', 'T', 'Вор'],
    druid: ['#5f8a3c', '#22380f', '#ecffd6', 'druid', 'Друид'], priest: ['#b89a52', '#54400f', '#fffae0', 'C', 'Жрец'], princess: ['#c86a94', '#5c1f3d', '#ffe6f1', 'princess', 'Принцесса'], fool: ['#d07a2a', '#4d2370', '#fff0c8', 'fool', 'Шут']
  }, uid = 0;
  function card(c, cls) {
    var k = c.split(':')[0], n = c.split(':')[1], v = C[k], id = 'tga-' + (++uid), ink = v[5] ? '#1d1a24' : '#fff', dark = v[5] ? '#fff' : '#0c0a10', art = shape(v[3], v[2], v[5] ? '#fff' : v[1]);
    if (k === 'tiamat') art = [-40, 40, -20, 20, 0].map(function (a, i) { return '<g transform="rotate(' + a + ' 22 46) translate(' + a * .12 + ' ' + Math.abs(a) * .1 + ') scale(.92)">' + shape('R', ['#c9ccdc', '#7fb2ff', '#8fe08a', '#ff9d8a', '#fff'][i], v[1]) + '</g>'; }).join('');
    if (k === 'bahamut') art = '<circle cx="27" cy="19" r="21" fill="none" stroke="#fff" stroke-width="3" opacity=".9"/>' + art;
    if (k === 'dracolich') art += '<path d="M12 36l5-2M13 30l5-1M15 24l5 1" fill="none" stroke-width="2.200"/>';
    return '<svg class="' + (cls || 'tga-card') + '" viewBox="0 0 100 140" role="img" aria-label="' + v[4] + ' ' + n + '"><defs><linearGradient id="' + id + '" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="' + v[0] + '"/><stop offset="1" stop-color="' + v[1] + '"/></linearGradient></defs>' +
      '<rect x="1.500" y="1.500" width="97" height="137" rx="9" fill="url(#' + id + ')" stroke="#f3dca6" stroke-width="3"/><g transform="translate(13 38) scale(1.550)" stroke="' + (v[5] ? '#ffffffb0' : v[1]) + '" stroke-width="1.600" stroke-linejoin="round" stroke-linecap="round">' + art + '</g>' +
      '<text x="10" y="35" font-size="33" font-weight="700" fill="' + ink + '" stroke="' + dark + '" stroke-opacity=".35" stroke-width="3" paint-order="stroke" class="tga-num">' + n + '</text>' +
      '<path d="M3 112H97V130Q97 137 90 137H10Q3 137 3 130Z" fill="#14100ce0"/><text x="50" y="129" text-anchor="middle" font-size="' + (v[4].length > 10 ? 12.5 : 15) + (v[4].length > 9 ? '" textLength="88" lengthAdjust="spacingAndGlyphs' : '') + '" font-weight="600" fill="#fff6df">' + v[4] + '</text></svg>';
  }
  function back(cls) {
    return '<svg class="' + (cls || 'tga-card') + '" viewBox="0 0 100 140" aria-hidden="true"><rect x="1.500" y="1.500" width="97" height="137" rx="9" fill="#5a1e1e" stroke="#f3dca6" stroke-width="3"/><path d="M12 12H88V128H12Z" fill="none" stroke="#d9a94e" stroke-width="2"/><g transform="translate(16 38) scale(1.400)" stroke="#2c0a0a" stroke-width="1.600" stroke-linejoin="round">' + shape('R', '#d9a94e', '#2c0a0a') + '</g></svg>';
  }

  /* крыса бежит вправо; цвет — по месту за столом */
  var COATS = ['#8d7a66', '#d8cbb8', '#4f4a4a', '#b5713c', '#c9a24c', '#7f8b99', '#a5564a', '#6e8a5a'];
  function rat(i, cls) {
    var f = COATS[i % COATS.length];
    return '<svg class="' + (cls || 'tga-rat') + '" viewBox="0 0 120 60" aria-hidden="true"><path d="M30 40C14 44 10 30 2 34" fill="none" stroke="#d99a90" stroke-width="4" stroke-linecap="round"/><g fill="' + f + '" stroke="#1c120c" stroke-width="2.500" stroke-linejoin="round">' +
      '<path class="leg b" d="M38 44l-12 12h9l12-9Z"/><path class="leg f" d="M78 46l12 11h8l-10-14Z"/><path d="M28 42C26 20 50 10 72 18C80 12 90 16 90 22C102 26 112 34 116 41C108 48 92 48 82 47C64 54 34 54 28 42Z"/><path class="leg b2" d="M46 46l-8 12h9l9-10Z"/><path class="leg f2" d="M72 47l6 11h8l-5-12Z"/><circle cx="82" cy="17" r="8"/></g>' +
      '<circle cx="82" cy="17" r="4" fill="#d99a90"/><circle cx="99" cy="32" r="2.600" fill="#120b08"/><circle cx="115" cy="41" r="3" fill="#d99a90"/><path d="M106 41l12 6M106 38l13-3" stroke="#f5e8d5" stroke-width="1.200"/></svg>';
  }
  /* напёрсток-стаканчик; up — поднят, pea — под ним горошина */
  function cup(cls, up, pea) {
    return '<svg class="' + (cls || 'tga-cup') + '" viewBox="0 0 100 120" aria-hidden="true"><ellipse cx="50" cy="110" rx="42" ry="8" fill="#00000055"/>' + (pea ? '<circle cx="50" cy="103" r="9" fill="#8fd14a" stroke="#2f5212" stroke-width="2.500"/><circle cx="47" cy="100" r="2.500" fill="#e6ffc4"/>' : '') +
      '<g class="lid"' + (up ? ' transform="translate(6 -44) rotate(12 50 60)"' : '') + '><path d="M28 34Q28 26 36 26H64Q72 26 72 34L86 104Q50 116 14 104Z" fill="#b9783c" stroke="#3c1f0c" stroke-width="3" stroke-linejoin="round"/><path d="M26 44Q50 50 74 44L76 54Q50 60 24 54Z" fill="#6d3f1b"/><path d="M38 60L32 100" stroke="#f0c48a" stroke-width="4" stroke-linecap="round" opacity=".55"/></g></svg>';
  }
  window.TavernArt = {piece: piece, card: card, back: back, rat: rat, cup: cup, names: C};
})();
