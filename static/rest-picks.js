/* Строки выбора в окне «Что дал отдых» (static/rest-day.js; данные — turntables/rest_choices.py; стили — static/rest-day.css).

   pick — плитки с рисунком (фаза луны, стихия, время года), dice — выпавшее на костях («Знамение», эликсиры), form — выбрать из
   списка (оружие, заклинание, навык), many — отметить союзников. Здесь только вид: нажатия ловит rest-day.js.
   ui — что игрок раскрыл: ui.open[строка], ui.list = {row, part, opts, q}; переживает перерисовку. */
(function () {
  'use strict';
  // где переносить длинное слово в узкой плитке и рядом с кнопкой
  var SHY = {'Некротический': 'Некроти-ческий', 'Электричество': 'Электри-чество', 'Психический': 'Психи-ческий', 'Экспериментальный': 'Эксперимен-тальный', 'огнестрельное': 'огне-стрельное', 'Благословение': 'Благо-словение', 'сопротивление': 'сопротив-ление'};
  function soft(s) { return esc(s).split(' ').map(function (w) { return SHY[w] ? SHY[w].replace('-', '\u00ad') : w; }).join(' '); }
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]; }); }
  function ic(n) { return window.ic ? window.ic(n) : ''; }
  function rays(n, r1, r2, w, col) { var s = ''; for (var i = 0; i < n; i++) s += '<path d="M17 ' + (17 - r1) + 'V' + (17 - r2) + '" stroke="' + col + '" stroke-width="' + w + '" stroke-linecap="round" transform="rotate(' + (360 / n * i) + ' 17 17)"/>'; return s; }
  function spin(n, d, fill, extra) { var s = ''; for (var i = 0; i < n; i++) s += '<path d="' + d + '" fill="' + fill + '" transform="rotate(' + (360 / n * i) + ' 17 17)"' + (extra || '') + '/>'; return s; }
  var FLAKE = '<g fill="none" stroke="#bfeaff" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">' + [0, 60, 120].map(function (a) {
    return '<path transform="rotate(' + a + ' 17 17)" d="M17 4v26M13.6 6.4 17 9.8l3.4-3.4M13.6 27.6 17 24.2l3.4 3.4"/>'; }).join('') + '</g><circle cx="17" cy="17" r="2.2" fill="#eefaff"/>';
  var SUN = '<circle cx="17" cy="17" r="6.6" fill="#ffd76a"/><circle cx="15.4" cy="15.2" r="3" fill="#fff1bd" opacity=".8"/>' + rays(8, 10, 13.6, 2.2, '#ffc04a');

  /* рисунки плиток, 34×34 */
  var ART = {
    // фаза луны
    full: '<circle cx="17" cy="17" r="12" fill="#f6f1d8"/><g fill="#d9d1ac" opacity=".75"><circle cx="13" cy="13" r="2.6"/><circle cx="20.6" cy="19" r="3.4"/><circle cx="13.4" cy="21.4" r="1.6"/></g>',
    'new': '<circle cx="17" cy="17" r="11.5" fill="#0d0b26" stroke="#8f88b8" stroke-width="1.5"/>',
    crescent: '<path d="M21 5.6a12 12 0 1 0 0 22.8a9.5 12 0 0 1 0-22.8z" fill="#f6f1d8"/>',
    // модель доспеха
    guardian: '<path d="M17 4c4 2.4 7.6 3.2 11 3.3 0 11.300-3 18.700-11 22.700C9 26 6 18.600 6 7.300 9.400 7.200 13 6.400 17 4z" fill="#7f8fb4"/><path d="M17 4v26C9 26 6 18.600 6 7.300 9.400 7.200 13 6.400 17 4z" fill="#a9b8da"/><path d="M17 9.600l2 4.800 5 .4-3.800 3.300 1.200 5-4.400-2.700-4.400 2.700 1.200-5-3.800-3.300 5-.4z" fill="#ffd27a"/>',
    infiltrator: '<path d="M17 3.600c6.200 0 10.400 4.800 10.400 11.800 0 6-2.600 11.400-5 14.600H11.600c-2.400-3.200-5-8.600-5-14.600C6.600 8.400 10.800 3.600 17 3.600z" fill="#3a4468"/><path d="M17 9.400c3.800 0 6.200 2.800 6.200 6.600 0 4-1.800 7.600-3.200 10h-6c-1.400-2.400-3.200-6-3.200-10 0-3.800 2.400-6.600 6.200-6.600z" fill="#151a33"/><path d="M12.600 16.400l3.200 1.400-3 .8zM21.400 16.400l-3.200 1.400 3 .8z" fill="#8fe4ff"/><path d="M27 20.500l-4.600 5.200h3l-2.800 5 6.600-6.600h-3.200l3-3.600z" fill="#ffd27a"/>',
    // первичный спутник
    land: '<g fill="#d8a56b"><ellipse cx="17" cy="21.600" rx="6.800" ry="5.800"/><ellipse cx="8.400" cy="15.600" rx="2.500" ry="3.500" transform="rotate(-24 8.400 15.600)"/><ellipse cx="13.700" cy="10.400" rx="2.600" ry="3.800" transform="rotate(-8 13.700 10.400)"/><ellipse cx="20.300" cy="10.400" rx="2.600" ry="3.800" transform="rotate(8 20.300 10.400)"/><ellipse cx="25.600" cy="15.600" rx="2.500" ry="3.500" transform="rotate(24 25.600 15.600)"/></g><ellipse cx="17" cy="22.400" rx="3.600" ry="2.700" fill="#8a5a2e"/>',
    sea: '<path d="M5 17c4.400-6.400 12.600-7.800 18.200-1.800L29.600 10c-.9 4.700-.9 9.300 0 14l-6.400-5.200C17.600 24.800 9.400 23.400 5 17z" fill="#63b7e6"/><path d="M5 17c4.400-6.400 12.600-7.800 18.200-1.800C17.400 14.800 10.800 15.400 5 17z" fill="#a8e0fa"/><circle cx="10.800" cy="15.800" r="1.500" fill="#0f1f38"/><path d="M15.600 13.200c1.600 2.500 1.600 5.100 0 7.600" fill="none" stroke="#2f7fb0" stroke-width="1.500" stroke-linecap="round"/>',
    sky: '<path d="M17 12.200C13 6.600 8 5.200 2.600 6.600c1 5 4.200 8.400 9 9.600-1.900.7-3.600.8-5.300.4 2 3.700 5.300 5.100 8.700 4.500L12.400 28l4.600-2.400 4.600 2.400-2.600-6.900c3.400.6 6.700-.8 8.700-4.500-1.700.4-3.400.3-5.300-.4 4.800-1.200 8-4.600 9-9.600C26 5.200 21 6.600 17 12.200z" fill="#e6d3b0"/><path d="M17 12.200C21 6.600 26 5.200 31.400 6.600c-5 .7-9.900 3.600-12.600 9.400L17 21z" fill="#b79a6d"/><path d="M15.600 12.600L17 9l1.400 3.600L17 15z" fill="#f0a03c"/>',
    // звериная душа
    swim: '<path d="M4.500 13.500c3.400 0 3.400-3 6.300-3s3 3 6.200 3 3.300-3 6.200-3 2.900 3 6.300 3" fill="none" stroke="#a8e0fa" stroke-width="2.200" stroke-linecap="round"/><path d="M7 21.500c3-4.200 9-5 12.800-1l4.600-3.500c-.6 3-.6 6 0 9l-4.600-3.500C16 26.500 10 25.700 7 21.500z" fill="#63b7e6"/><circle cx="11" cy="20.800" r="1.200" fill="#0f1f38"/>',
    climb: '<g fill="none" stroke="#ffcf8f" stroke-width="2.700" stroke-linecap="round"><path d="M9 6c-.6 7 .4 13.400 3 19"/><path d="M15.700 5c-.6 7.800.4 15 3 21.500"/><path d="M22.400 6c-.4 7 .6 13.400 3.200 19"/></g><g fill="#fff1d6"><circle cx="9" cy="6" r="1.500"/><circle cx="15.700" cy="5" r="1.500"/><circle cx="22.400" cy="6" r="1.500"/></g>',
    jump: '<path d="M5 27.500C8 12.500 20 8 27 15" fill="none" stroke="#b8f29c" stroke-width="2.200" stroke-linecap="round" stroke-dasharray="1 4.400"/><path d="M29.500 19.800l-7-2.600 5.800-5.400z" fill="#b8f29c"/><path d="M4 30h9M21 30h9" stroke="#8a7a5c" stroke-width="2.400" stroke-linecap="round"/>',
    // космическое знамение
    weal: '<circle cx="17" cy="17" r="13" fill="#ffd76a" opacity=".16"/>' + spin(4, 'M17 3l3 11.400h-6z', '#ffe08a') + spin(4, 'M17 8.600l2 6h-4z', '#fff3c9', '').replace(/rotate\(/g, 'rotate(45 17 17) rotate(') + '<circle cx="17" cy="17" r="4.200" fill="#fff8df"/>',
    woe: '<circle cx="17" cy="17" r="12.600" fill="#1a0f2e"/><circle cx="17" cy="17" r="8.600" fill="#0a0616" stroke="#c23b52" stroke-width="2"/>' + rays(12, 10.800, 13.800, 1.500, '#e2596c'),
    // время года
    spring: spin(5, 'M17 17c-4.300-2.600-4.700-8.400 0-11.800 4.700 3.400 4.300 9.200 0 11.800z', '#ffb3cd') + spin(5, 'M17 16c-1.500-1.600-1.500-4.200 0-6.400 1.500 2.200 1.500 4.800 0 6.400z', '#ff86ac') + '<circle cx="17" cy="17" r="2.800" fill="#ffe08a"/>',
    summer: SUN,
    autumn: '<path d="M17 3.500l2.500 5.200 3.600-1.500-.6 5.300 6-1.300-2 4.300 3.400 1.900-5.800 4.200.9 3-6.700-1.100L17 31l-1.300-7.500L9 24.600l.9-3-5.800-4.200 3.400-1.900-2-4.300 6 1.300-.6-5.300 3.600 1.500z" fill="#ee8a35"/><path d="M17 8v20M17 17l5.500-4M17 17l-5.500-4M17 21.500l5.500-3M17 21.500l-5.500-3" fill="none" stroke="#a84a14" stroke-width="1.300" stroke-linecap="round"/>',
    winter: FLAKE,
    // виды урона
    acid: '<path d="M14 4.500c4.600 6 7 9.700 7 13.300a7 7 0 0 1-14 0c0-3.600 2.400-7.300 7-13.300z" fill="#a8dc28"/><path d="M10.200 17.300c.2 2 1.300 3.300 3 3.900" fill="none" stroke="#f0ffb0" stroke-width="1.800" stroke-linecap="round"/><path d="M25 17c2.300 3 3.500 4.900 3.500 6.700a3.500 3.500 0 0 1-7 0c0-1.800 1.200-3.700 3.500-6.700z" fill="#c9ee6a"/>',
    cold: FLAKE,
    fire: '<path d="M18 3c1 5.200 8.400 8.800 8.400 17A9.400 9.400 0 0 1 17 30a9.400 9.400 0 0 1-9.400-10c0-4.400 2.600-6.800 4-9.800 1.500 1.200 2.200 2.600 2.300 4.300C16.800 11.800 18.200 8 18 3z" fill="#ff7a1a"/><path d="M17.500 14.500c.8 3.300 4.500 4.700 4.500 9a5 5 0 0 1-10 .2c0-2.500 1.400-3.700 2.200-5.300 1 .7 1.400 1.400 1.500 2.300 1.300-1.500 2-3.500 1.800-6.200z" fill="#ffe08a"/>',
    lightning: '<path d="M19.500 3L7.500 19h7L12 31l14.500-17.500h-7.700L23.500 3z" fill="#ffe45c"/><path d="M19.500 3L7.500 19h3.700L22 3z" fill="#fff7c4"/>',
    thunder: '<path d="M6 13.500h4.600L17 8v18l-6.400-5.500H6z" fill="#b9c8e6"/><g fill="none" stroke="#dfe8fb" stroke-width="2.200" stroke-linecap="round"><path d="M20.500 13c1.800 2.400 1.800 5.600 0 8"/><path d="M24 9.800c3.500 4.300 3.500 10.100 0 14.400"/><path d="M27.500 6.800c5 6.200 5 14.200 0 20.400" opacity=".6"/></g>',
    poison: '<path d="M13.500 4h7v2.600h-1.200v5.200c4.700 1.600 7.200 5 7.200 9.200a9.500 9.500 0 0 1-19 0c0-4.200 2.500-7.600 7.200-9.200V6.600h-1.200z" fill="#2c4a36" stroke="#8fd6a0" stroke-width="1.400"/><path d="M8.600 20.500c3-1.600 5.500.8 8.400 0s5.400-1.600 8.400 0c0 5-3.700 8.800-8.400 8.800s-8.400-3.800-8.400-8.800z" fill="#63cf6a"/><circle cx="14" cy="24" r="1.400" fill="#d5ffd2"/><circle cx="19.600" cy="25.600" r="1" fill="#d5ffd2"/>',
    necrotic: '<path d="M17 4.500c6.600 0 11 4.400 11 10.400 0 3.700-1.700 6-4 7.600v4c0 1.500-1.200 2.700-2.700 2.700h-8.600c-1.500 0-2.700-1.200-2.700-2.700v-4c-2.300-1.600-4-3.900-4-7.600 0-6 4.400-10.400 11-10.400z" fill="#b79be8"/><g fill="#1d1033"><ellipse cx="12.600" cy="16" rx="3" ry="3.400"/><ellipse cx="21.400" cy="16" rx="3" ry="3.400"/><path d="M17 19.400l1.500 3h-3z"/><path d="M14.200 25.300h1.300v3.900h-1.300zM18.500 25.300h1.300v3.900h-1.300z"/></g>',
    radiant: '<circle cx="17" cy="17" r="12.600" fill="#ffe9a8" opacity=".18"/>' + spin(8, 'M17 3.500l1.700 9h-3.400z', '#ffe08a') + '<circle cx="17" cy="17" r="5" fill="#fff8df"/>',
    psychic: '<g fill="none" stroke="#ff9ad5" stroke-width="2.300" stroke-linecap="round"><path d="M17 17c0-1.700 2.600-1.700 2.600.6 0 3-5.800 3.200-5.800-1 0-5 8.800-5.200 9.200.8.4 6.800-12.600 7.200-12.800-.8C10 9 22 6.500 25.600 13.500"/></g><circle cx="27" cy="17.500" r="1.500" fill="#ffd3ec"/><circle cx="7.500" cy="21" r="1.500" fill="#ffd3ec"/>',
    force: '<path d="M17 3.500l11.700 6.700v13.600L17 30.500 5.300 23.800V10.200z" fill="#5a4bb0" opacity=".45" stroke="#b9a8ff" stroke-width="1.600" stroke-linejoin="round"/><path d="M17 9.500l6.500 3.700v7.600L17 24.500l-6.500-3.700v-7.600z" fill="#b9a8ff"/><path d="M17 9.500V17l-6.500 3.800v-7.600z" fill="#e8e2ff"/>',
    bludg: '<path d="M15.200 13.500h3.600V31h-3.600z" fill="#9a6a3c"/><rect x="6.500" y="4.500" width="21" height="11" rx="2" fill="#a9b3c6"/><path d="M6.500 6.500a2 2 0 0 1 2-2h17a2 2 0 0 1 2 2V8h-21z" fill="#dfe6f2"/><path d="M10.500 4.500v11M23.500 4.500v11" stroke="#6f7b94" stroke-width="1.300"/>',
    pierce: '<path d="M29.500 4.500l-3 9-2.500-1.600L8 28l-2-2 16.100-16-1.600-2.500z" fill="#a9b3c6"/><path d="M29.500 4.500l-9 3 1.600 2.500 2 1.900z" fill="#eef3fb"/><path d="M8 28l-2-2-2 .600-.5 3.400 3.900-.4z" fill="#c9863c"/>',
    slash: '<path d="M27.500 3.500c1.600 10.500-5 19.500-15.500 21.500L10 23C18.500 19.500 24 12.500 27.500 3.500z" fill="#dfe6f2"/><path d="M27.500 3.500c-1.500 9-7.500 16.500-16.500 20.500L10 23C18.500 19.500 24 12.500 27.500 3.500z" fill="#97a4bd"/><path d="M8 20.500l6 6-1.800 1.800-1.900-1.900-3.500 3.600-2.500-2.500 3.600-3.500L6.200 22.300z" fill="#c9863c"/>'
  };
  var VIAL = {1: '#ff6b6b', 2: '#ffd35c', 3: '#8fb7ff', 4: '#ff9a4a', 5: '#9be8ff', 6: '#b98cff'};
  var DIE = {
    20: '<path d="M32 3l25 14.500v29L32 61 7 46.500v-29z"/><path class="ln" d="M32 3l-15 38h30zM7 17.500L17 41M57 17.500L47 41M7 46.500l10-5.500M57 46.500L47 41M32 61L17 41M32 61l15-20"/>',
    6: '<rect x="8" y="8" width="48" height="48" rx="9"/>', 4: '<path d="M32 5l28 49H4z"/>'
  };
  function die(n) { return '<svg class="rsm-dv" viewBox="0 0 64 64" aria-hidden="true">' + (DIE[n] || DIE[6]) + '</svg>'; }
  function vial(v) {
    return '<svg class="rsm-vv" viewBox="0 0 34 44" aria-hidden="true"' + (VIAL[v] ? ' style="--c:' + VIAL[v] + '"' : '') + '><path class="gl" d="M12.500 5h9v10.500c5 1.900 8 6 8 11.300C29.500 34.600 24 40 17 40S4.500 34.600 4.500 26.800c0-5.300 3-9.400 8-11.300z"/>' +
      (v ? '<path class="lq" d="M6.400 25.500c3.500-2 7 1 10.600 0s7-2 10.600 0c.7 7.300-4.300 12.600-10.600 12.600S5.700 32.800 6.400 25.500z"/><circle class="bb" cx="13" cy="30" r="1.700"/><circle class="bb" cx="20" cy="33" r="1.200"/><circle class="bb" cx="21.500" cy="28.600" r="1"/>' : '') +
      '<path class="ck" d="M13.500 1.500h7V6h-7z"/></svg>';
  }
  function art(id, cls) { return '<svg' + (cls ? ' class="' + cls + '"' : '') + ' viewBox="0 0 34 34" aria-hidden="true">' + ART[id] + '</svg>'; }
  function pic(p) {
    if (!p) return '';
    return '<span class="rsm-pic">' + (p.i ? '<svg aria-hidden="true"><use href="' + esc(p.i) + '"></use></svg>' : '<img src="' + esc(p.s || p.v || p.f) + '" alt="">') + '</span>';
  }

  /* ---------- плитки ---------- */
  function pick(t) {
    var many = t.opts.length > 4;
    return '<div class="rsm-opts' + (many ? ' many' : '') + '" style="--n:' + t.opts.length + '" role="group" aria-label="' + esc(t.n) + '">' + t.opts.map(function (o) {
      return '<button type="button" class="rsm-opt' + (o.id === t.on ? ' on' : !t.on && o.id === t.was ? ' was' : '') + '" data-set data-v="' + esc(o.id) + '" data-f="v-' + esc(o.id) + '" aria-pressed="' + (o.id === t.on) + '">' +
        (ART[o.art || o.id] ? art(o.art || o.id) : ic(o.icon || 'u-feature')) + '<b>' + soft(o.n) + '</b></button>';
    }).join('') + '</div>' + (t.note ? '<p class="rsm-note">' + esc(t.note) + '</p>' : '');
  }

  /* ---------- кости ---------- */
  function dice(t) {
    var one = t.count === 1, s = '';
    for (var i = 0; i < t.count; i++) {
      s += '<label class="rsm-die"><span>' + (one ? 'Выпало' : (i + 1) + '-й') + ' (к' + t.die + ')</span><span class="rsm-db">' + die(t.die) + '<input name="v' + i + '" data-f="v' + i + '" type="number" min="1" max="' + t.die + '" inputmode="numeric" autocomplete="off" value="' + esc(t.v[i] || '') + '"></span>' +
        (t.names['1'] ? '<small class="rsm-el" data-names="' + esc(JSON.stringify(t.names)) + '">' + elixir(t.v[i], t.names) + '</small>' : '') + '</label>';
    }
    return '<form class="rsm-dice" data-dice novalidate><div class="rsm-dies' + (t.names['1'] ? ' el' : '') + '">' + s + '</div><button class="rsm-btn" data-f="ok">Записать</button></form>';
  }
  function elixir(v, names) { return vial(names[v] ? v : 0) + '<b>' + esc(names[v] || '') + '</b>'; }
  function thrown(t) {
    return '<div class="rsm-toks">' + t.v.map(function (v) {
      return t.names[v] ? '<span class="rsm-tok el">' + vial(v) + '<b>' + esc(t.names[v]) + '</b></span>' : '<span class="rsm-tok">' + die(t.die) + '<b>' + v + '</b></span>';
    }).join('') + '</div>';
  }

  /* ---------- выбор из списка ---------- */
  function part(t, p, ui) {
    var l = ui.list && ui.list.row === t.id && ui.list.part === p.id ? ui.list : null;
    if (p.make) {            // инфузия, которая сама создаёт вещь
      return '<div class="rsm-part mk' + (p.v ? ' on' : '') + '"><div class="rsm-mk"><b>' + esc(p.n) + '</b><small>' + esc(p.s) + '</small></div>' +
        '<button type="button" class="rsm-btn sm" data-set data-part="' + esc(p.id) + '" data-v="' + (p.v ? '' : 'make') + '" data-f="p-' + esc(p.id) + '">' + (p.v ? 'Убрать' : esc(p.make)) + '</button></div>';
    }
    return '<div class="rsm-part' + (p.sub ? ' sub' : '') + '"><span class="rsm-lab">' + esc(p.n) + '</span>' +
      '<button type="button" class="rsm-sel' + (p.v ? ' on' : '') + '" data-list="' + esc(p.id) + '" data-f="p-' + esc(p.id) + '" aria-expanded="' + !!l + '"' + (p.off ? ' disabled' : '') + '>' +
      (p.v && ART[p.v] ? '<span class="rsm-pic">' + art(p.v) + '</span>' : pic(p.p)) + '<span class="rsm-st"><b>' + esc(p.t || 'Выбрать') + '</b></span>' +
      '<svg class="rsm-ch" viewBox="0 0 24 24" aria-hidden="true"><path d="M6 9l6 6 6-6"/></svg></button>' + (p.s ? '<small class="rsm-ps">' + esc(p.s) + '</small>' : '') + (l ? list(p, l) : '') + '</div>';
  }
  function list(p, l) {
    if (!l.opts) return '<div class="rsm-list wait"><p>Загружаем…</p></div>';
    if (!l.opts.length && !p.clear) return '<div class="rsm-list wait"><p>Подходящего в сумке нет.</p></div>';
    if (l.opts.length && l.opts.every(function (o) { return o.d; })) {
      return '<div class="rsm-opts many">' + l.opts.map(function (o) {
        return '<button type="button" class="rsm-opt' + (o.id === p.v ? ' on' : '') + '" data-set data-part="' + esc(p.id) + '" data-v="' + esc(o.id) + '" data-f="v-' + esc(o.id) + '" aria-pressed="' + (o.id === p.v) + '">' + art(o.d) + '<b>' + soft(o.n) + '</b></button>';
      }).join('') + '</div>';
    }
    return (l.opts.length > 12 ? '<label class="rsm-find"><span class="sr-only">Найти</span><input type="search" data-find data-f="find" placeholder="Найти" autocomplete="off" value="' + esc(l.q || '') + '"></label>' : '') +
      '<div class="rsm-list" role="group" aria-label="' + esc(p.n) + '">' + (p.clear ? '<button type="button" class="rsm-li off" data-set data-part="' + esc(p.id) + '" data-v="" data-f="v-">Снять инфузию</button>' : '') + lines(p, l) + '</div>';
  }
  function lines(p, l) {
    var q = (l.q || '').trim().toLowerCase().replace(/ё/g, 'е'), g = '', shown = l.opts.filter(function (o) { return !q || (o.n + ' ' + (o.s || '')).toLowerCase().replace(/ё/g, 'е').indexOf(q) >= 0; });
    if (!shown.length && q) return '<p class="rsm-no">Ничего не нашлось.</p>';
    return shown.map(function (o) {
      var h = o.g && o.g !== g ? '<h4>' + esc(g = o.g) + '</h4>' : '';
      return h + '<button type="button" class="rsm-li' + (o.id === p.v ? ' on' : '') + '" data-set data-part="' + esc(p.id) + '" data-v="' + esc(o.id) + '" data-f="v-' + esc(o.id) + '"' + (o.off ? ' disabled' : '') + (o.id === p.v ? ' aria-current="true"' : '') + '>' +
        pic(o.p) + '<span><b>' + esc(o.n) + '</b>' + (o.s ? '<small>' + esc(o.s) + '</small>' : '') + '</span></button>';
    }).join('');
  }
  function form(t, ui) {
    return '<div class="rsm-parts">' + t.parts.map(function (p) { return part(t, p, ui); }).join('') + '</div>' +
      (t.same ? '<div class="rsm-act"><button type="button" class="rsm-btn" data-same-row data-f="same">Как вчера</button></div>' : '');
  }

  /* ---------- союзники ---------- */
  function many(t, ui) {
    var off = (ui.off || {})[t.id] || {}, n = 0;
    return '<div class="rsm-who" role="group" aria-label="' + esc(t.n) + '">' + t.who.map(function (w) {
      var on = off[w.id] == null ? !!w.on : !off[w.id];
      if (on) n++;
      return '<button type="button" class="rsm-man' + (on ? ' on' : '') + '" data-man="' + esc(w.id) + '" data-f="m-' + esc(w.id) + '" aria-pressed="' + on + '"><span class="rsm-av">' + (w.av ? '<img src="' + esc(w.av) + '" alt="">' : '<u>' + esc(w.n.charAt(0)) + '</u>') + '</span>' + esc(w.n) + '</button>';
    }).join('') + '</div><div class="rsm-act"><button type="button" class="rsm-btn main" data-give data-f="give"' + (n && n <= t.top ? '' : ' disabled') + '>Раздать</button></div>';
  }

  /* ---------- строка ---------- */
  function said(t) {         // что выбрано — одной строкой
    if (t.k === 'form') return t.parts.filter(function (p) { return p.v; }).reduce(function (s, p) { return p.sub ? s + ' (' + p.t.toLowerCase() + ')' : s + (s && ', ') + p.t; }, '');
    return t.s;
  }
  function small(t) { return t.k === 'pick' && t.opts.length > 4 || t.k === 'dice' || t.k === 'form'; }          // сделанное складывается в строку
  function can(t) { return !t.final && (t.k !== 'dice' || t.v.length); }
  function face(t) { return t.k === 'pick' && (t.on || t.was) && ART[t.on || t.was] ? art(t.on || t.was, 'rsm-face') : ''; }
  function row(t, ui) {
    var open = ui.open[t.id], fold = (t.more || t.ok && small(t)) && !open, body = '', sub = t.s;
    if (t.none) return {sub: t.none, body: ''};
    if (t.k === 'dice') body = t.ok && !open ? thrown(t) : dice(t);
    else if (fold || t.k === 'many' && t.ok) body = '';
    else body = t.k === 'pick' ? pick(t) : t.k === 'form' ? form(t, ui) : t.k === 'work' ? (t.final || !window.ToolWork ? '' : window.ToolWork.html(t.work, 'day')) : many(t, ui);
    if (t.k === 'dice' && t.ok && !open && t.v.length && !t.wait) sub = t.names['1'] || t.die === 20 ? '' : t.s;
    if (fold && t.k === 'form') sub = said(t) || t.s;
    if (fold && t.more && t.k === 'pick') sub = (t.opts.filter(function (o) { return o.id === (t.on || t.was); })[0] || {}).n || t.s;
    return {sub: sub, body: body, face: fold || t.ok && small(t) ? face(t) : '',
      btn: (t.more || t.ok && small(t)) && can(t) ? {t: open ? 'Свернуть' : t.k === 'work' ? 'Выбрать' : t.more && !t.ok ? 'Сменить' : 'Изменить', open: !!open} : null};
  }
  window.RestPicks = {row: row, soft: soft, lines: lines, elixir: elixir, has: function (t) { return /^(pick|dice|form|many|work)$/.test(t.k); }, art: art, ART: ART};
})();
