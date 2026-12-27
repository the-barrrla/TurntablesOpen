/* Игры в таверне: стол на планшете игрока и у Мастера (turntables/tavern_games.py). Сервер присылает состояние, уже отфильтрованное под
   смотрящего; здесь оно только рисуется. Большие игры (карты, шахматы, бега, напёрстки, кулаки) — в static/tavern-games-more.js. S — состояние, U — то, что человек набрал и ещё не отправил (кости, ставка, открытая форма).
   Экран собран из частей (part): перерисовывается только та, что изменилась, введённое и фокус остаются. */
(function () {
  'use strict';
  var doc = document, root = doc.getElementById('tg-root');
  if (!root) return;
  var data = JSON.parse(doc.getElementById('tg-data').textContent), S = data.state, K = data.stat;
  var U = {f: {}, dice: [], cut: [], val: 0, card: '', cup: '', style: '', from: '', n: 0, face: 0, tool: '', sel: '', open: {}}, drawn = {}, sent = 0, sending = false, dirty = false, lastV = +root.dataset.v;
  var MONEY = [['зм', 100], ['см', 10], ['мм', 1]];

  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"]/g, function (c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]; }); }
  function ic(n) { return window.ic ? window.ic(n) : ''; }
  function money(cp) {
    var out = [];
    MONEY.forEach(function (m) { var n = Math.floor(cp / m[1]); cp -= n * m[1]; if (n) out.push(String(n).replace(/\B(?=(\d{3})+$)/g, '\u00a0') + '\u00a0' + m[0]); });
    return out.join(' ') || '0\u00a0мм';
  }
  function signed(n) { return n < 0 ? '−' + -n : '+' + n; }
  Object.keys(K.order).forEach(function (n) {            // JSON раскладывает ключи по алфавиту: вернуть порядок правил
    var was = K[n]; if (!was) return;
    K[n] = {}; K.order[n].forEach(function (x) { K[n][x] = was[x]; });
  });
  function game() { return K.games[S.game]; }
  function more() { return S.open && window.TavernMore[S.game]; }
  function seat(k) { return (S.seats || []).find(function (s) { return s.k === k; }); }
  function name(k) { var s = seat(k); return s ? s.name : S.last && S.last.shown[k] || 'Незнакомец'; }
  function own(k) { return S.own[k] || {hints: [], told: {}, ask: []}; }
  function has(list, k) { return (list || []).indexOf(k) >= 0; }
  function sig(kind) { if (window.liveSignal) window.liveSignal(kind); }

  /* ---------- кость: шесть граней точками, остальные числом ---------- */
  var PIPS = {1: [4], 2: [0, 8], 3: [0, 4, 8], 4: [0, 2, 6, 8], 5: [0, 2, 4, 6, 8], 6: [0, 2, 3, 5, 6, 8]};
  function die(v, cls) {
    return '<svg class="tg-die ' + (cls || '') + '" viewBox="0 0 40 40" role="img" aria-label="' + (v || 'пусто') + '"><rect x="1.5" y="1.5" width="37" height="37" rx="8"/>' +
      (v ? PIPS[v].map(function (i) { return '<circle cx="' + (10 + i % 3 * 10) + '" cy="' + (10 + Math.floor(i / 3) * 10) + '" r="3.6"/>'; }).join('') : '') + '</svg>';
  }
  function faces(max, on, act, off) {
    var out = '';
    for (var v = 1; v <= max; v++) out += '<button type="button" data-' + act + '="' + v + '"' + (on === v ? ' aria-pressed="true"' : '') + (off && off(v) ? ' disabled' : '') + ' aria-label="' + v + '">' + (max === 6 ? die(v) : v) + '</button>';
    return '<div class="tg-pad" data-max="' + max + '">' + out + '</div>';
  }

  /* ---------- связь ---------- */
  function key() { return Math.random().toString(36).slice(2) + Date.now().toString(36); }
  function post(d, again) {
    var fd = new FormData();
    Object.keys(d).forEach(function (k) { fd.append(k, d[k]); });
    fd.append('csrf_token', (window.LIVE || {}).csrf || '');
    return fetch(root.dataset.url, {method: 'POST', body: fd, credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}}).then(function (r) {
      return r.json().catch(function () { return {ok: false, error: r.status === 403 ? 'Это может только владелец героя или Мастер.' : 'Не получилось. Попробуйте ещё раз.'}; });
    }).catch(function () { return again ? {ok: false, error: 'Нет связи с сайтом.'} : post(d, true); });      // тот же op: дважды не засчитается
  }
  function send(d, done) {
    if (sending) return;
    sending = true; root.setAttribute('aria-busy', 'true');
    d.op = key();
    post(d).then(function (j) {
      sending = false; root.removeAttribute('aria-busy');
      sent += 1;
      if (j.ok && done) done();
      if (j.state) take(j.state);
      if (!j.ok && window.Toast) window.Toast.error(j.error || 'Не получилось.');
      if (dirty) { dirty = false; pull(); }
    });
  }
  function act(a, more, done) { send(Object.assign({'do': 'act', a: a, k: me(), n: S.n, party: S.party, round: S.round}, more), done || clear); }
  function pull() {
    if (sending) { dirty = true; return; }
    var mark = sent;
    fetch(root.dataset.url + '?json=1', {credentials: 'same-origin', cache: 'no-store'}).then(function (r) { return r.ok ? r.json() : Promise.reject(); }).then(function (j) {
      if (mark === sent && !sending) take(j);         // пока ждали, пришёл ответ на своё действие: он свежее
    }).catch(function () { lastV = -1; });
  }
  doc.addEventListener('live-data', function (e) {
    var v = e.detail && e.detail.v && e.detail.v[root.dataset.cid];
    if (v != null && v !== lastV) { lastV = v; pull(); }
  });

  function clear() { U.dice = []; U.cut = []; U.val = 0; U.card = ''; U.cup = ''; U.style = ''; U.from = ''; U.n = 0; U.face = 0; delete U.f.raw; }
  function take(next) {
    var old = S, waited = old.open && old.phase === 'play' ? mineWaits(old) : [];
    S = next;
    if (!S.open || !old.open || S.party !== old.party || S.round !== old.round || S.phase !== old.phase || (S.g || {}).stage !== (old.g || {}).stage || S.game !== old.game) { clear(); U.tool = ''; U.sel = ''; }
    else if (S.turn !== old.turn) { U.sel = ''; U.n = 0; U.face = 0; U.from = ''; }
    draw();
    if (!S.open || S.gm) return;
    if (mineWaits(S).length && !waited.length) sig('turn');
    if (S.phase === 'over' && old.phase === 'play' && mineKeys().some(function (k) { return has(S.res.win, k); })) sig('deal-seal');
    var fresh = 0;
    mineKeys().forEach(function (k) { fresh += own(k).hints.length && (!old.own || !old.own[k] || (old.own[k].hints.slice(-1)[0] || {}).i !== own(k).hints.slice(-1)[0].i) ? 1 : 0; });
    if (fresh) sig('message');
  }
  function mineKeys() { return Object.keys(S.own || {}); }
  function mineWaits(s) { return (s.waits || []).filter(function (k) { return s.own[k]; }); }

  /* За какое место сейчас ходят на этом экране: выбранное, иначе то, чьего хода ждут, иначе первое своё. У Мастера сначала НПС. */
  function me() {
    var ks = mineKeys().filter(function (k) { return seat(k) && !seat(k).gone; });
    if (U.sel && has(ks, U.sel)) return U.sel;
    var w = ks.filter(function (k) { return has(S.waits, k); });
    if (S.gm) return w.find(function (k) { return seat(k).t === 'npc'; }) || (S.phase === 'play' ? w[0] : '') || '';
    return w[0] || ks[0] || '';
  }

  /* ---------- места по кругу ---------- */
  function face(s, cls) {
    return s.src ? '<img class="tg-ava ' + (cls || '') + ' pm-' + s.mask + '" src="' + esc(s.src) + '" alt="">' : '<span class="tg-ava ' + (cls || '') + ' pm-' + s.mask + '">' + (s.name === 'Незнакомец' ? ic('u-user') : esc(s.name.slice(0, 1).toUpperCase())) + '</span>';
  }
  function status(s) {
    var k = s.k, g = S.g;
    if (S.phase === 'lobby') return s.on === '-' ? 'смотрит' : s.on ? 'ставит на: ' + name(s.on) : s.short ? 'не хватает монет' : 'играет';
    if (S.back[k]) return 'ставка на: ' + name(S.back[k]);
    if (s.gone && !S.out[k]) return 'вне игры';
    if (!has(S.play, k)) return 'смотрит';
    if (S.phase === 'over' && has(S.res.win, k)) return 'победа';
    if (S.out[k]) return S.out[k] === 'bust' ? 'перебор, ' + g.sum[k] : K.out[S.out[k]];
    if (more()) return S.phase === 'over' ? 'за столом' : more().status(T, k);
    if (S.game === 'twenty' && has(g.done, k)) return g.sum[k] === 21 ? 'ровно 21' : 'хватит';
    if (S.phase === 'play' && has(S.waits, k)) return S.turn === k ? 'ходит' : 'ждём';
    if (S.game === 'liar' && g.show) return g.show.loser === k ? 'минус кость' : 'за столом';
    if (S.game === 'poker' && g.show) return 'вскрытие';
    if (S.game === 'twenty' && g.host === k) return 'ведёт';
    if (has(g['in'], k)) return S.game === 'arm' || S.game === 'drink' ? 'готов' : 'под ладонью';
    return S.game === 'knives' && has(g.good, k) ? 'попадание' : 'за столом';
  }
  function mark(s) {                       // главное число места: у каждой игры своё
    var k = s.k, g = S.g;
    if (S.phase === 'lobby' || !has(S.play, k)) return '';
    if (more()) return more().mark(T, k);
    if (S.game === 'twenty') return '<b class="tg-num">' + (g.sum[k] || '—') + '</b>';
    if (S.game === 'knives') return '<span class="tg-dots" aria-label="Попаданий: ' + g.hits[k].filter(function (h) { return h.ok; }).length + '">' + g.hits[k].slice(-6).map(function (h) { return '<i class="' + (h.ok ? 'win' : 'on') + '"></i>'; }).join('') + '</span>';
    if (S.game === 'drink') return '<b class="tg-num">' + g.mugs[k] + '</b>';
    if (S.game === 'liar' && !S.out[k]) return '<small>костей: ' + g.left[k] + '</small>';
    if (S.game === 'poker' && S.stake) return '<b class="tg-put">' + money(S.put[k]) + '</b>';
    return '';
  }
  function hand(k) {                       // кости места: свои, все у Мастера, вскрытые у всех
    var g = S.g, open = g && g.show && (S.game === 'liar' ? g.show.dice[k] : g.show[k] && g.show[k].dice), d = open || own(k).dice;
    if (!d || !open && !S.gm) return '';
    return '<span class="tg-hand">' + d.map(function (v) { return die(v, S.game === 'liar' && open && (v === g.show.f || g.show.wild && v === 1) ? 'hit' : ''); }).join('') + '</span>' + (S.game === 'poker' && (open || S.gm) ? '<small>' + (open ? g.show[k].name : own(k).hand) + '</small>' : '');
  }
  function seats() {
    var cur = me();
    if (!S.seats.length) return '<p class="muted">За столом пока никого.</p>';
    return '<ul class="tg-seats">' + S.seats.map(function (s) {
      var k = s.k, on = S.phase === 'play' && has(S.waits, k), pick = S.gm || own(k).dice !== undefined && mineKeys().length > 1, tag = pick ? 'button type="button" data-sel="' + k + '" aria-pressed="' + (k === cur) + '"' : 'div';
      return '<li class="' + (on ? 'turn ' : '') + (S.out[k] || s.gone ? 'out ' : '') + (S.phase === 'over' && has(S.res.win, k) ? 'win ' : '') + (S.own[k] && !S.gm ? 'mine' : '') + '"><' + tag + ' class="tg-seat">' +
        face(s) + '<span class="tg-nm">' + esc(s.name) + '</span><small class="' + (s.short ? 'bad' : '') + '">' + esc(status(s)) + '</small>' + mark(s) + hand(k) +
        (S.gm ? '<small class="tg-gm">' + money(s.cash) + (s.net ? ', за вечер ' + (s.net < 0 ? '−' : '+') + money(Math.abs(s.net)) : '') + '</small>' : '') + '</' + (pick ? 'button' : 'div') + '></li>';
    }).join('') + '</ul>';
  }

  /* ---------- середина стола ---------- */
  function big(label, html) { return '<div class="tg-big"><small>' + label + '</small><b>' + html + '</b></div>'; }
  function mid() {
    var g = S.g, out = '', bank = big(S.stake ? 'Банк' : 'Без ставки', S.stake ? money(S.bank) : 'на интерес');
    if (S.phase === 'lobby') return '';
    if (more()) return more().mid(T);
    if (S.game === 'liar') {
      var b = g.show || g.bid;
      out = big(g.stage === 'roll' ? 'Кости' : b ? 'Названо' : 'На столе', g.stage === 'roll' ? g['in'].length + ' из ' + (g['in'].length + S.waits.length) : b ? b.n + ' × ' + die(b.f) : 'костей: ' + g.total);
      if (g.show) out += big('Нашлось', '<span class="' + (g.show.got >= g.show.n ? 'good' : 'bad') + '">' + g.show.got + '</span>');
      else if (b) out += big('Всего костей', g.total);
    } else if (S.game === 'poker') {
      out = big('Идёт', {roll: 'кости под ладонь', bet: 'круг ставок ' + g.lap + ' из ' + g.laps, swap: 'переброс', show: 'вскрытие'}[g.stage]);
      if (S.stake) out += big('Ставка сейчас', money(g.to));
    } else if (S.game === 'twenty') {
      out = big('Лучший счёт', Math.max.apply(null, [0].concat(S.play.filter(function (k) { return !S.out[k]; }).map(function (k) { return g.sum[k]; }))) || '—');
      out += big('Ведёт', esc(name(g.host)));
    } else if (S.game === 'arm') return arm(g) + '<div class="tg-bigs">' + bank + big('Сход', S.round) + '</div>';
    else if (S.game === 'drink') out = big('Круг', S.round) + big('Сложность', 'Сл ' + g.dc);
    else { var a = K.aims[g.lvl]; return '<div class="tg-aimrow">' + target() + '<div class="tg-bigs">' + bank + big('Круг', S.round) + big(a[0], 'КД ' + a[1]) + '</div></div>'; }
    return '<div class="tg-bigs">' + bank + out + '</div>';
  }
  function arm(g) {
    var a = S.play[0], b = S.play[1], cells = '';
    for (var i = 3; i >= -3; i--) cells += '<i class="' + (i === g.lean ? 'at' : '') + (Math.abs(i) === 3 ? ' end' : '') + '"></i>';
    var l = g.last;
    function side(k) { return '<span class="tg-side"><b>' + esc(name(k)) + '</b>' + (l ? '<small class="' + (l.by[k].ok ? 'good' : 'bad') + '">' + l.by[k].sum + ' против ' + l.by[k].dc + '</small>' : '') + '</span>'; }
    return '<div class="tg-arm">' + side(a) + '<div class="tg-scale" role="img" aria-label="Рука: ' + (g.lean ? 'перевес, ' + esc(name(g.lean > 0 ? a : b)) : 'посередине') + '">' + cells + '</div>' + side(b) + '</div>';
  }
  /* ножи: у каждого места свой угол, чтобы попадания не слипались */
  function target() {
    var out = '', ks = S.play, R = [40, 23, 7];
    ks.forEach(function (k, n) {
      (S.g.hits[k] || []).forEach(function (h, i) {
        var a = (n / ks.length + i * .31 / ks.length + .07) * Math.PI * 2, r = h.ok ? R[h.lvl] : 54;
        out += '<g transform="translate(' + (60 + Math.cos(a) * r).toFixed(1) + ' ' + (60 + Math.sin(a) * r).toFixed(1) + ') rotate(' + (a * 57.3 + 90).toFixed(0) + ')" class="' + (h.ok ? '' : 'wide') + '"><path d="M0 0L2.4 -6V-10H-2.4V-6Z"/><path class="grip" d="M-1.8 -10H1.8V-17H-1.8Z"/></g>';
      });
    });
    return '<svg class="tg-target" viewBox="-2 -2 124 124" role="img" aria-label="Мишень"><circle cx="60" cy="60" r="48"/><circle cx="60" cy="60" r="31" class="ring"/><circle cx="60" cy="60" r="14" class="bull"/>' + out + '</svg>';
  }

  /* ---------- итог партии ---------- */
  function result() {
    if (S.phase !== 'over') return '';
    var win = S.res.win, pay = S.res.pay, rows = Object.keys(pay).filter(function (k) { return pay[k]; }), mine = mineKeys().filter(function (k) { return pay[k] || has(win, k); });
    var title = !win.length ? 'Победителя нет' : win.length > 1 ? 'Ничья' : S.gm || !mine.length || mine[0] !== win[0] ? 'Победа: ' + esc(name(win[0])) : 'Вы выиграли';
    return '<div class="tg-res"><h2>' + ic('u-crown') + ' ' + title + '</h2>' + (rows.length ? '<ul>' + rows.map(function (k) { return '<li><span>' + esc(name(k)) + '</span><b>' + money(pay[k]) + '</b></li>'; }).join('') + '</ul>' : '') + '</div>';
  }

  /* ---------- «Моё»: одно действие крупно ---------- */
  function line(id, label, bonus, btn, note) {
    var v = U.f[id];
    return '<div class="tg-line"><div class="tg-f"><label for="tg-' + id + '">' + label + '</label><input id="tg-' + id + '" data-f="' + id + '" data-bonus="' + bonus + '" type="number" min="1" max="20" inputmode="numeric" autocomplete="off" value="' + esc(v || '') + '"></div>' +
      '<div class="tg-f"><span class="tg-lab">Итог (' + signed(bonus) + ')</span><output class="tg-out" for="tg-' + id + '">' + (v ? +v + bonus : '—') + '</output></div>' + btn + '</div>' + (note ? '<p class="tg-note">' + note + '</p>' : '');
  }
  function choice(cls, map, val, text) {
    return '<div class="tg-choice" role="group">' + Object.keys(map).map(function (x) { return '<button type="button" class="plate" data-pick="' + cls + '" data-v="' + x + '" aria-pressed="' + (val === x) + '">' + text(x, map[x]) + '</button>'; }).join('') + '</div>';
  }
  function entry(count) {
    var full = U.dice.length === count;
    return '<div class="tg-slots">' + Array.from({length: count}, function (_, i) { return '<button type="button" data-slot="' + i + '"' + (U.dice[i] ? '' : ' disabled') + ' aria-label="Убрать кость ' + (i + 1) + '">' + die(U.dice[i], U.dice[i] ? 'big' : 'big none') + '</button>'; }).join('') + '</div>' +
      faces(6, 0, 'face', function () { return full; }) + '<div class="tg-acts"><button type="button" class="btn" data-go="dice"' + (full ? '' : ' disabled') + '>Готово</button></div>';
  }
  function minBid() { var b = S.g.bid; return !b ? {n: 1, f: 0} : b.f < 6 ? {n: b.n, f: 0} : {n: Math.min(b.n + 1, S.g.total), f: 0}; }
  function legal(n, f) { var b = S.g.bid; return n >= 1 && n <= S.g.total && f && (!b || n > b.n || n === b.n && f > b.f); }
  function turnBox(k) {
    var g = S.g, o = own(k), s = seat(k), m = s.mods || {}, waits = has(S.waits, k), adv = !o.perk ? '' : S.game === 'arm' ? 'Соперник отвлёкся: бросок с преимуществом.' : 'Черта позади: бросок с преимуществом.';
    if (more()) return more().turn(T, k) + (o.perk && more().perk ? more().perk(T, k) : '');
    if (S.game === 'liar' || S.game === 'poker') {
      if (g.stage === 'roll' && (waits || U.open.fix)) return entry(S.game === 'liar' ? g.left[k] : 5);
      var dice = o.dice, cut = S.game === 'poker' && g.stage === 'swap' && waits, turn = o.perk && dice && g.stage !== 'show', html = '';
      if (dice) html = '<div class="tg-slots">' + dice.map(function (v, i) {
        var c = cut && has(U.cut, i), nv = c ? U.dice[U.cut.indexOf(i)] : v, on = turn && U.tool === 'swap' && U.n === i + 1;
        return cut || turn && U.tool === 'swap' ? '<button type="button" data-' + (cut ? 'cut' : 'which') + '="' + i + '" aria-pressed="' + (c || on) + '" aria-label="Кость ' + v + '">' + die(nv, c && !nv ? 'big none' : 'big') + '</button>' : '<span>' + die(v, 'big') + '</span>';
      }).join('') + (o.hand && !cut ? '<b class="tg-handname">' + o.hand + '</b>' : '') + '</div>';
      if (turn) html += U.tool === 'swap' ? faces(6, U.face, 'swapto', function () { return !U.n; }) + '<div class="tg-acts"><button type="button" class="btn" data-go="swap"' + (U.n && U.face ? '' : ' disabled') + '>Повернуть</button><button type="button" class="btn btn-ghost" data-tool="swap">Не сейчас</button></div>' : '<div class="tg-acts"><button type="button" class="btn btn-ghost" data-tool="swap">' + ic('u-hand') + ' Повернуть одну кость</button></div>';
      if (turn && U.tool === 'swap') return html;
      if (g.stage === 'roll') return html + '<div class="tg-acts"><button type="button" class="btn btn-ghost" data-fix>Исправить кости</button></div>';
      if (cut) return html + (U.cut.length ? faces(6, 0, 'face', function () { return U.dice.length === U.cut.length; }) : '<p class="tg-note">Нажмите на кости, которые перебрасываете.</p>') +
        '<div class="tg-acts"><button type="button" class="btn" data-go="reroll"' + (U.dice.length === U.cut.length ? '' : ' disabled') + '>' + (U.cut.length ? 'Готово' : 'Оставить всё') + '</button></div>';
      if (S.game === 'liar' && g.stage === 'show') return html + '<div class="tg-acts"><button type="button" class="btn" data-go="next">Новый круг</button></div>';
      if (!waits) return html;
      if (S.game === 'liar') {
        var low = minBid(), n = U.n || low.n;
        return html + '<div class="tg-bid"><div class="tg-f"><span class="tg-lab">Сколько костей</span><span class="stepper"><button type="button" data-n="-1" aria-label="Меньше"' + (n <= (g.bid ? g.bid.n : 1) ? ' disabled' : '') + '>−</button><output>' + n + '</output><button type="button" data-n="1" aria-label="Больше"' + (n >= g.total ? ' disabled' : '') + '>+</button></span></div>' +
          '<div class="tg-f"><span class="tg-lab">Какая грань</span>' + faces(6, U.face, 'bidface', function (v) { return !legal(n, v); }) + '</div></div>' +
          '<div class="tg-acts"><button type="button" class="btn" data-go="bid"' + (legal(n, U.face) ? '' : ' disabled') + '>' + (U.face ? 'Назвать ' + n + ' × ' + U.face : 'Назвать') + '</button>' + (g.bid ? '<button type="button" class="btn btn-danger" data-go="doubt">Не верю</button>' : '') + '</div>';
      }
      var owe = g.to - S.put[k], poor = s.cash < owe;
      return html + '<div class="tg-acts"><button type="button" class="btn" data-go="call">' + (!owe ? 'Дальше' : poor ? 'Всё, что есть: ' + money(s.cash) : 'Уравнять: ' + money(owe)) + '</button>' +
        (g.ups < g.max && s.cash >= owe + S.stake ? '<button type="button" class="btn btn-ghost" data-go="raise">Поднять: ' + money(owe + S.stake) + '</button>' : '') + '<button type="button" class="btn btn-danger-ghost" data-go="fold">Пас</button></div>';
    }
    if (S.game === 'twenty') {
      var list = g.rolls[k], v = U.val, sh = +(U.f.shift || 0), sum = '<div class="tg-slots">' + list.map(function (r) { return '<span>' + die(r, 'big') + '</span>'; }).join('') + '<b class="tg-handname">' + g.sum[k] + '</b></div>';
      if (g.stage === 'deal') return waits ? entry(3) : sum;
      if (!waits) return sum;
      return sum + '<div class="tg-f"><span class="tg-lab">Ещё одна к6</span>' + faces(6, v, 'val') + '</div>' +
        (o.perk && v ? '<div class="tg-f"><span class="tg-lab">Подтолкнуть кость</span><div class="seg">' + [-2, -1, 0, 1, 2].map(function (x) { return '<button type="button" data-shift="' + x + '" aria-pressed="' + (sh === x) + '"' + (v + x < 1 || v + x > 6 ? ' disabled' : '') + '>' + (x ? signed(x) : '0') + '</button>'; }).join('') + '</div></div>' : '') +
        '<div class="tg-acts"><button type="button" class="btn" data-go="roll"' + (v ? '' : ' disabled') + '>' + (v ? 'Ещё: будет ' + (g.sum[k] + v + (o.perk ? sh : 0)) : 'Ещё') + '</button><button type="button" class="btn btn-ghost" data-go="stop">Хватит</button></div>';
    }
    if (!waits) return o['in'] ? '<p class="tg-note">Итог ' + o['in'].sum + '. Ждём остальных.</p>' : '';
    if (S.game === 'arm') { var foe = seat(S.play[0] === k ? S.play[1] : S.play[0]); return line('raw', 'Атлетика, к20', m.ath, '<button type="button" class="btn" data-go="push">Жать</button>', adv || (foe.mods ? 'Сл ' + (10 + foe.mods.str) : 'Сл: 10 + модификатор Силы соперника.')); }
    if (S.game === 'drink') return line('raw', 'Спасбросок Телосложения, к20', m.con, '<button type="button" class="btn" data-go="save">Выпить</button>') + (o.perk ? '<div class="tg-acts"><button type="button" class="btn btn-ghost" data-go="spill">' + ic('u-hand') + ' Вылить под стол</button></div>' : '');
    return line('raw', 'На к20', m.thr, '<button type="button" class="btn" data-go="throw">Бросить</button>', adv);
  }
  function title(k) {
    if (S.phase === 'over') return '';
    var w = has(S.waits, k), g = S.g, own_ = !S.gm;
    if (S.out[k]) return own_ ? 'Вы вне игры: ' + K.out[S.out[k]] : K.out[S.out[k]];
    if (more()) { var h = more().title(T, k); if (h || w) return h || (own_ ? 'Ваш ход' : 'Ход'); }
    if (!w) return S.game === 'liar' && g.show ? (g.show.loser === k ? 'Минус кость' : 'Круг кончен') : S.turn ? 'Ходит: ' + esc(name(S.turn)) : 'Ждём остальных';
    if (S.game === 'liar' || S.game === 'poker') return g.stage === 'roll' ? (own_ ? 'Ваши кости' : 'Кости') : g.stage === 'swap' ? 'Переброс' : own_ ? 'Ваш ход' : 'Ход';
    if (S.game === 'drink') return 'Кружка залпом, Сл ' + g.dc;
    if (S.game === 'knives') return K.aims[g.lvl][0] + ', КД ' + K.aims[g.lvl][1];
    if (S.game === 'twenty' && g.stage === 'deal') return 'Первые три кости';
    return own_ ? 'Ваш ход' : 'Ход';
  }
  function mine() {
    var k = me();
    if (S.phase === 'lobby') return lobbyMine();
    if (!k) return S.gm ? (S.phase === 'play' ? '<p class="muted">Ждём игроков. Нажмите на место, чтобы сходить за него.</p>' : '') : sit('Партия идёт. Сядете сейчас, сыграете со следующей.');
    var s = seat(k), playing = has(S.play, k), h = title(k), html = '';
    if (S.gm || mineKeys().length > 1 || !playing) html += '<header class="tg-who">' + face(s, 'sm') + '<span><b>' + esc(s.name) + '</b>' + (S.gm && s.t === 'npc' ? '<small>' + esc(K.tempers[s.temper][0]) + (s.tell ? ', ' + esc(s.tell) : '') + '</small>' : '') + '</span></header>';
    if (S.gm && s.tip && S.phase === 'play') html += '<p class="tg-tip">' + ic('u-idea') + ' <span>' + esc(s.tip.t) + '</span><button type="button" class="btn btn-ghost" data-tip-do>Сделать так</button></p>';
    if (h && playing) html += '<h2 class="tg-h' + (has(S.waits, k) ? ' on' : '') + '">' + h + '</h2>';
    if (playing && !S.out[k]) html += S.phase === 'play' || own(k).dice ? S.phase === 'play' ? turnBox(k) : '' : '';
    own(k).hints.forEach(function (x) { html += '<p class="tg-hint" data-s="' + x.s + '">' + ic({ok: 'u-eye-off', no: 'u-hand', watch: 'u-eye', read: 'u-eye'}[x.s] || 'u-chat') + ' <span>' + esc(x.t) + '</span></p>'; });
    Object.keys(own(k).told).forEach(function (n) { if (own(k).told[n]) html += '<p class="tg-hint" data-s="read">' + ic('u-eye') + ' <span>' + esc(name(n)) + ': ' + esc(own(k).told[n]) + '</span></p>'; });
    return html + tools(k, s, playing);
  }

  /* ---------- за столом: схитрить, присмотреться, обвинить, встать ---------- */
  function tools(k, s, playing) {
    var o = own(k), live = playing && !S.out[k] && S.phase === 'play', npc = s.t === 'npc', c = K.cheats[S.game], t = U.tool, b = [];
    var foes = S.seats.filter(function (x) { return x.k !== k && has(S.play, x.k) && S.out[x.k] !== 'caught' && S.out[x.k] !== 'left'; }), npcs = S.seats.filter(function (x) { return x.t === 'npc' && !(x.k in o.told); });
    function btn(id, icon, text) { b.push('<button type="button" class="btn btn-ghost" data-tool="' + id + '" aria-expanded="' + (t === id) + '">' + ic(icon) + ' ' + text + '</button>'); }
    if (live && o.cheat && (npc || !o.tried)) btn('cheat', 'u-eye-off', 'Схитрить');
    if (!npc && npcs.length && !has(o.ask, 'read')) btn('read', 'u-eye', 'Присмотреться');
    if (!npc && foes.length && !S.acc && S.phase !== 'lobby') btn('accuse', 'u-gavel', 'Обвинить');
    b.push('<button type="button" class="btn btn-ghost" data-rise="' + k + '">' + ic('u-door') + ' ' + (S.gm ? 'Из-за стола' : 'Встать') + '</button>');
    var form = '';
    if (t === 'cheat' && live) form = '<p class="tg-note">' + c.n + '. ' + c.gives + '. ' + help('sly') + '</p>' + line('sly', c.skill + ', к20', s.mods[c.key], '<button type="button" class="btn" data-go="' + (npc ? 'sly' : 'cheat') + '">Схитрить</button>');
    if (t === 'read' && npcs.length) form = line('read', 'Проницательность, к20', s.mods.insight, pick('to', 'К кому', npcs) + '<button type="button" class="btn" data-go="read">Присмотреться</button>');
    if (t === 'accuse' && foes.length) form = '<div class="tg-line">' + pick('to', 'Кого', foes) + '<button type="button" class="btn btn-danger" data-go="accuse">Обвинить</button></div>';
    var spied = '';
    if (S.gm && npc && s.slysum) {
      var see = S.seats.filter(function (x) { return x.t === 'pc' && x.pas >= s.slysum; });
      spied = '<div class="tg-spy"><p>' + ic('u-eye-off') + ' <span>Хитрит, итог <b>' + s.slysum + '</b>. ' + (see.length ? 'Внимательности хватает:' : 'Никому из героев не заметить.') + '</span></p>' + (see.length ? '<div class="tg-acts">' + see.map(function (x) { return '<button type="button" class="btn btn-ghost" data-whisper="' + x.k + '" data-from="' + k + '">Шепнуть: ' + esc(x.name) + '</button>'; }).join('') + '</div>' : '') + '</div>';
    }
    var wait = has(o.ask, 'cheat') && !S.gm ? '<p class="tg-hint">' + ic('u-hourglass') + ' <span>Мастер решает, сошло ли с рук.</span></p>' : has(o.ask, 'read') && !S.gm ? '<p class="tg-hint">' + ic('u-hourglass') + ' <span>Присматриваетесь. Ответит Мастер.</span></p>' : '';
    return spied + wait + '<div class="tg-tools">' + b.join('') + '</div>' + (form ? '<div class="tg-form">' + form + '</div>' : '');
  }
  function pick(id, label, list) {
    var v = U.f[id];
    return '<div class="tg-f"><label for="tg-' + id + '">' + label + '</label><select id="tg-' + id + '" data-f="' + id + '">' + list.map(function (x) { return '<option value="' + x.k + '"' + (v === x.k ? ' selected' : '') + '>' + esc(x.name) + '</option>'; }).join('') + '</select></div>';
  }
  function help(k) { var t = doc.getElementById('tg-help-' + k); return t ? t.innerHTML : ''; }

  /* ---------- сбор: кто садится ---------- */
  function sit(note) {
    if (!S.mine.length) return note && !mineKeys().length ? '<p class="muted">' + note.split('.')[0] + '.</p>' : '';
    return (note ? '<p class="tg-note">' + note + '</p>' : '') + '<div class="tg-acts">' + S.mine.map(function (h) { return '<button type="button" class="btn' + (S.gm ? ' btn-ghost' : '') + '" data-sit="' + h.id + '">' + (S.mine.length > 1 || S.gm ? 'Посадить: ' + esc(h.name) : 'Сесть за стол') + '</button>'; }).join('') + '</div>';
  }
  function lobbyMine() {
    var html = '';
    if (S.gm) return '';
    mineKeys().forEach(function (k) {
      var s = seat(k), sp = S.seats.filter(function (x) { return !x.on && x.k !== k; });
      html += '<div class="tg-me"><p class="tg-purse"><span>' + (mineKeys().length > 1 ? esc(s.name) + ': в' : 'В') + ' кошельке</span> <b>' + money(s.cash) + '</b>' + (s.net ? '<small>за вечер ' + (s.net < 0 ? '−' : '+') + money(Math.abs(s.net)) + '</small>' : '') + '</p>' +
        (s.short ? '<p class="tg-hint" data-s="no">' + ic('u-warning') + ' <span>На ставку не хватает ' + money(S.stake - s.cash) + '.</span></p>' : '<p class="tg-note">Вы за столом. Партию начнёт Мастер.</p>');
      if (game().back) html += '<div class="tg-f"><label for="tg-on-' + k + '">Моё место</label><select id="tg-on-' + k + '" data-on="' + k + '"><option value="">Играю</option><option value="-"' + (s.on === '-' ? ' selected' : '') + '>Смотрю</option>' + sp.map(function (x) { return '<option value="' + x.k + '"' + (s.on === x.k ? ' selected' : '') + '>Ставлю на: ' + esc(x.name) + '</option>'; }).join('') + '</select></div>';
      html += '<div class="tg-tools"><button type="button" class="btn btn-ghost" data-rise="' + k + '">' + ic('u-door') + ' Встать</button></div></div>';
    });
    if (S.mine.length) html += (mineKeys().length ? '' : '<p class="tg-purse"><span>В кошельке</span> <b>' + money(S.mine[0].cash) + '</b></p>') + sit('');
    return html || '<p class="muted">Сесть может живой герой, которого согласовал Мастер. Посмотреть можно и так.</p>';
  }
  function last() {
    var l = S.last;
    if (S.phase !== 'lobby' || !l) return '';
    var who = l.win.map(function (k) { return esc(name(k)); }).join(', ');
    return '<p class="tg-last">' + ic('u-crown') + ' <span>Партия ' + l.party + ', ' + K.games[l.game].n + ': <b>' + (who || 'без победителя') + '</b>' + (l.bank ? ', банк ' + money(l.bank) : '') + '</span></p>';
  }

  /* ---------- Мастер ---------- */
  function games() {
    var cur = S.open ? S.game : U.f.game || 'liar';
    return '<div class="tg-games" role="radiogroup" aria-label="Игра">' + Object.keys(K.games).map(function (x) {
      var g = K.games[x];
      return '<label class="plate"><input type="radio" name="tg-game" value="' + x + '"' + (cur === x ? ' checked' : '') + '>' + ic(g.ic) + '<span><b>' + g.n + '</b><small>' + g.what + '</small></span></label>';
    }).join('') + '</div>';
  }
  function step(id, label, v, lo, hi, text) {
    return '<div class="tg-f"><span class="tg-lab">' + label + '</span><span class="stepper"><button type="button" data-tune="' + id + '" data-v="' + (v - 1) + '" aria-label="Меньше"' + (v <= lo ? ' disabled' : '') + '>−</button><output>' + (text || v) + '</output><button type="button" data-tune="' + id + '" data-v="' + (v + 1) + '" aria-label="Больше"' + (v >= hi ? ' disabled' : '') + '>+</button></span></div>';
  }
  function stake() {
    var v = U.f.stake != null ? U.f.stake : S.open ? S.stake ? money(S.stake).replace(/\u00a0/g, ' ') : '0' : '1 зм';
    return '<div class="tg-f"><label for="tg-stake">Ставка</label><input id="tg-stake" data-f="stake" maxlength="40" autocomplete="off" value="' + esc(v) + '" placeholder="на интерес"></div>';
  }
  function options() {                     // правила, которые Мастер выбирает между партиями
    var o = S.opts, g = S.game;
    if (g === 'liar') return step('dice', 'Костей у каждого', o.dice, 1, 5) + '<div class="tg-f"><span class="tg-lab">Единица за любую грань</span><div class="seg">' + [[1, 'Да'], [0, 'Нет']].map(function (x) { return '<button type="button" data-tune="wild" data-v="' + x[0] + '" aria-pressed="' + (o.wild === x[0]) + '">' + x[1] + '</button>'; }).join('') + '</div></div>';
    if (g === 'poker') return step('rolls', 'Бросков', o.rolls, 1, 3);
    if (g === 'ante') return step('gambits', 'Сколько гамбитов', o.gambits, 0, 9, o.gambits || 'до конца');
    if (g === 'twenty' || g === 'shell') return '<div class="tg-f"><label for="tg-host">Ведёт</label><select id="tg-host" data-host><option value="">Решит сайт</option>' + S.seats.map(function (x) { return '<option value="' + x.k + '"' + (o.host === x.k ? ' selected' : '') + '>' + esc(x.name) + '</option>'; }).join('') + '</select></div>';
    return '';
  }
  function setup() {
    if (!S.gm || S.open && S.phase !== 'lobby') return '';
    var html = '<h2 class="stage-h">Во что играют</h2>' + games() + '<div class="tg-opts">' + stake() + (S.open ? options() : '') + '</div>';
    return html;
  }
  function invite() {
    if (!S.gm || !S.open || S.phase !== 'lobby') return '';
    var r = S.ready;
    return '<h2 class="stage-h">Посадить за стол</h2>' + (S.mine.length ? '<div class="tg-acts tg-heroes">' + S.mine.map(function (h) { return '<button type="button" class="btn btn-ghost" data-sit="' + h.id + '">' + ic('u-plus') + ' ' + esc(h.name) + '</button>'; }).join('') + '</div>' : '') +
      '<div class="tg-folk">' + r.folk.map(function (x) { return '<button type="button" class="plate" data-folk="' + x.id + '"><b>' + esc(x.n) + '</b><small>' + esc(x.who) + '</small><small>' + K.tempers[x.temper][0] + ', ' + money(x.cash) + '</small></button>'; }).join('') + '</div>' +
      '<div class="tg-line tg-more">' + (r.npcs.length ? '<div class="tg-f"><label for="tg-npc">НПС кампании</label><select id="tg-npc" data-f="npc"><option value="">Выберите</option>' + r.npcs.map(function (x) { return '<option value="' + x.id + '"' + (U.f.npc === String(x.id) ? ' selected' : '') + '>' + esc(x.n) + '</option>'; }).join('') + '</select></div>' : '') +
      '<div class="tg-f"><label for="tg-name">' + (r.npcs.length ? 'Или новое имя' : 'Свой соперник') + '</label><input id="tg-name" data-f="name" maxlength="50" autocomplete="off" value="' + esc(U.f.name || '') + '"></div><button type="button" class="btn btn-ghost" data-go="npc">Посадить</button></div>';
  }
  function tuneSeat() {                    // Мастер между партиями: числа НПС, место героя
    var s = S.gm && S.open && S.phase === 'lobby' && U.sel && seat(U.sel);
    if (!s) return '';
    var sp = S.seats.filter(function (x) { return !x.on && x.k !== s.k; }), html = '<header class="tg-who">' + face(s, 'sm') + '<span><b>' + esc(s.name) + '</b>' + (s.masked ? '<small>Отряд видит: Незнакомец</small>' : s.who ? '<small>' + esc(s.who) + '</small>' : '') + '</span></header>';
    if (game().back) html += '<div class="tg-line"><div class="tg-f"><label for="tg-on-g">Место</label><select id="tg-on-g" data-on="' + s.k + '"><option value="">Играет</option><option value="-"' + (s.on === '-' ? ' selected' : '') + '>Смотрит</option>' + sp.map(function (x) { return '<option value="' + x.k + '"' + (s.on === x.k ? ' selected' : '') + '>Ставит на: ' + esc(x.name) + '</option>'; }).join('') + '</select></div></div>';
    function fv(id, v) { return esc(U.f['np' + id] != null ? U.f['np' + id] : v); }
    if (s.t === 'npc') html += '<div class="tg-npc"><div class="tg-f"><label for="tg-nptemper">Характер</label><select id="tg-nptemper" data-f="nptemper">' + Object.keys(K.tempers).map(function (x) { return '<option value="' + x + '"' + ((U.f.nptemper || s.temper) === x ? ' selected' : '') + '>' + K.tempers[x][0] + '</option>'; }).join('') + '</select></div>' +
      '<div class="tg-f"><label for="tg-npcash">В кармане</label><input id="tg-npcash" data-f="npcash" maxlength="40" autocomplete="off" value="' + fv('cash', money(s.cash).replace(/\u00a0/g, ' ')) + '"></div>' +
      '<div class="tg-f wide"><label for="tg-nptell">Примета, когда врёт</label><input id="tg-nptell" data-f="nptell" maxlength="100" autocomplete="off" value="' + fv('tell', s.tell) + '"></div>' +
      K.mods.map(function (m) { return '<div class="tg-f"><label for="tg-np' + m[0] + '">' + m[1] + '</label><input id="tg-np' + m[0] + '" data-f="np' + m[0] + '" inputmode="numeric" maxlength="3" autocomplete="off" value="' + fv(m[0], m[0] === 'pas' ? s.mods.pas : signed(s.mods[m[0]])) + '"></div>'; }).join('') + '</div>' +
      '<p class="tg-note">' + K.tempers[U.f.nptemper || s.temper][1] + '</p>';
    return '<div class="tg-box">' + html + '<div class="tg-acts">' + (s.t === 'npc' ? '<button type="button" class="btn" data-go="npcset">Сохранить</button>' : '') + '<button type="button" class="btn btn-ghost" data-rise="' + s.k + '">' + ic('u-door') + ' Из-за стола</button><button type="button" class="btn btn-ghost" data-sel="' + s.k + '">Свернуть</button></div></div>';
  }
  function asks() {
    if (!S.open) return '';
    var html = '';
    if (S.acc) {
      html += '<div class="tg-ask"><p>' + ic('u-gavel') + ' <span><b>' + esc(name(S.acc.by)) + '</b> обвиняет в жульничестве: <b>' + esc(name(S.acc.to)) + '</b>' + (S.gm ? '<small>' + (S.sly[S.acc.to] ? 'Хитрость в этой партии была' : 'В этой партии всё честно') + '</small>' : '') + '</span></p>' +
        (S.gm ? '<div class="tg-acts"><button type="button" class="btn btn-danger" data-verdict="1">Поймать за руку</button><button type="button" class="btn btn-ghost" data-verdict="0">Честная игра</button></div>' : '') + '</div>';
    }
    (S.asks || []).forEach(function (x) {
      var read = x.kind === 'read', to = read && seat(x.to), vs = read ? to ? [esc(to.name) + ': Обман ' + (10 + to.mods.dec)] : [] : S.seats.filter(function (z) { return z.k !== x.k; }).map(function (z) { return '<i class="' + (z.pas >= x.sum ? 'sees' : '') + '">' + esc(z.name) + ' ' + z.pas + '</i>'; });
      html += '<div class="tg-ask"><p>' + ic(read ? 'u-eye' : 'u-eye-off') + ' <span><b>' + esc(name(x.k)) + '</b>: ' + (read ? 'присматривается' : K.cheats[S.game].n.toLowerCase()) + '. ' + x.skill + ' <b>' + x.sum + '</b><small>' + (read ? '' : 'Внимательность: ') + vs.join(', ') + '</small></span></p><div class="tg-acts">' +
        (read ? [['ok', 'Видит примету', 'btn'], ['no', 'Ничего', 'btn btn-ghost']] : [['ok', 'Сошло с рук', 'btn'], ['no', 'Не вышло', 'btn btn-ghost'], ['caught', 'Поймать за руку', 'btn btn-danger-ghost']]).map(function (v) { return '<button type="button" class="' + v[2] + '" data-answer="' + v[0] + '" data-i="' + x.i + '">' + v[1] + '</button>'; }).join('') + '</div></div>';
    });
    return html;
  }
  function foot() {
    if (!S.gm) return '';
    if (!S.open) return '<button type="button" class="btn" data-go="open">Открыть стол</button><span class="tg-sum">Игроки получат приглашение</span>';
    var n = S.seats.filter(function (s) { return !(game().back && s.on); }).length, bet = S.seats.filter(function (s) { return !game().back || s.on !== '-'; }).length, html = '';
    if (S.phase === 'lobby') html = '<button type="button" class="btn" data-go="start"' + (n < 2 ? ' disabled' : '') + '>' + (S.party ? 'Ещё партию' : 'Начать партию') + '</button><span class="tg-sum">' + (n < 2 ? 'Нужно хотя бы двое' : S.stake ? 'В банк ляжет ' + money(S.stake * (S.game === 'shell' ? 2 * (bet - 1) : bet)) : 'Играют на интерес') + '</span>';
    else if (S.phase === 'over') html = '<button type="button" class="btn" data-go="pay">' + (S.bank ? 'Отдать банк' : 'Закончить партию') + '</button>' + (S.bank ? '<button type="button" class="btn btn-ghost" data-go="refund" data-sure="Вернуть всем ставки? Победа не засчитается." data-yes="Вернуть">Вернуть ставки</button>' : '');
    else html = (S.game === 'ante' ? '<button type="button" class="btn btn-ghost" data-final="' + (S.g.final ? 0 : 1) + '">' + (S.g.final ? 'Играть дальше' : S.g.stage === 'gap' ? 'Подвести итог' : 'Последний гамбит') + '</button>' : '') + '<button type="button" class="btn btn-ghost" data-go="refund" data-sure="Прервать партию? Ставки вернутся каждому." data-yes="Прервать">Прервать партию</button>';
    return html + '<label class="switch tg-tv"><input type="checkbox" data-tv' + (S.tv ? ' checked' : '') + '><span class="slider"></span> На телевизоре</label><button type="button" class="btn btn-ghost" data-go="close"' + (S.phase !== 'lobby' ? ' data-sure="Убрать стол? Ставки вернутся каждому." data-yes="Убрать"' : '') + '>Убрать стол</button>';
  }

  /* ---------- сбоку: ход партии и правила ---------- */
  function feed() {
    if (!S.open || S.phase === 'lobby' || !S.feed.length) return '';
    return '<h2 class="stage-h">Ход партии</h2><ol class="tg-feed">' + S.feed.slice().reverse().map(function (x) { return '<li data-s="' + x.s + '">' + (x.k ? '<b>' + esc(name(x.k)) + '</b>: ' : '') + esc(x.t) + '</li>'; }).join('') + '</ol>';
  }
  function rules() {
    var g = K.games[S.open ? S.game : U.f.game || 'liar'];
    return '<details class="tg-rules"' + (U.open.rules || !S.open || S.phase === 'lobby' ? ' open' : '') + '><summary>Правила: ' + g.n + '</summary><p class="muted">' + g.dice + '</p><ol>' + g.rules.map(function (r) { return '<li>' + r + '</li>'; }).join('') + '</ol><p class="tg-src">' + ic('u-book') + ' <span>' + g.src + '</span></p></details>';
  }
  function head() {
    var place = root.dataset.place;
    if (!S.open) return '<h1>' + ic('u-dice') + ' Игры в таверне</h1>';
    return '<h1>' + ic(game().ic) + ' ' + game().n + '</h1><p class="cw-meta"><span>' + (S.stake ? 'Ставка <b>' + money(S.stake) + '</b>' : 'Играют на интерес') + '</span>' + (S.phase !== 'lobby' ? '<span>Партия ' + S.party + '</span>' : '') + (place ? '<span>' + esc(place) + '</span>' : '') + '</p>';
  }

  /* ---------- перерисовка ---------- */
  function part(id, html) {
    if (drawn[id] === html) return;
    drawn[id] = html;
    var box = doc.getElementById('tg-' + id), a = doc.activeElement, f = a && box.contains(a) ? a.id || '' : '', at = f && a.selectionStart != null && a.type !== 'number' ? a.selectionStart : null;
    box.innerHTML = html; box.hidden = !html;
    if (f) { var el = doc.getElementById(f); if (el) { el.focus({preventScroll: true}); if (at != null) try { el.setSelectionRange(at, at); } catch (e) { /* поле без курсора */ } } }
  }
  function draw() {
    root.dataset.phase = S.open ? S.phase : 'closed';
    root.dataset.game = S.open ? S.game : '';
    part('head', head());
    part('asks', asks());
    if (!S.open) {
      part('seats', S.gm ? '' : '<p class="muted">Стол пуст. Когда Мастер соберёт игру, здесь можно будет сесть.</p>');
      ['mid', 'res', 'my', 'invite', 'last', 'tune'].forEach(function (x) { part(x, ''); });
      part('feed', S.gm ? rules() : '');
    } else {
      part('seats', seats()); part('mid', mid()); part('res', result()); part('my', mine()); part('invite', invite()); part('last', last()); part('tune', tuneSeat());
      part('feed', feed() + rules());
    }
    part('setup', setup());
    part('foot', foot());
  }
  function raw(id, lo, hi) {
    var v = parseInt(U.f[id], 10);
    if (v >= (lo || 1) && v <= (hi || 20)) return v;
    if (window.Toast) window.Toast.error('Впишите, что выпало на к20.');
    var el = doc.getElementById('tg-' + id); if (el) el.focus();
    return 0;
  }
  function val(id) { var el = doc.getElementById('tg-' + id); return el ? el.value : ''; }
  function drop(ids) { return function () { ids.forEach(function (x) { delete U.f[x]; }); U.tool = ''; clear(); }; }
  function need(ok, text) { if (!ok && window.Toast) window.Toast.error(text); return ok; }
  function go(a) {
    var r;
    if (a === 'dice') act('dice', {dice: U.dice.join(',')}, function () { U.open.fix = false; clear(); });
    else if (a === 'reroll') act('reroll', {idx: U.cut.join(','), dice: U.dice.join(',')});
    else if (a === 'swap') act('swap', {i: U.n - 1, face: U.face}, function () { U.tool = ''; clear(); });
    else if (a === 'bid') act('bid', {count: U.n || minBid().n, face: U.face});
    else if (a === 'roll') act('roll', {val: U.val, shift: own(me()).perk && +U.f.shift ? U.f.shift : ''}, function () { delete U.f.shift; clear(); });
    else if (a === 'push' || a === 'throw' || a === 'save' || a === 'hold' || a === 'run') { if ((r = raw('raw'))) act(a, {raw: r}); }
    else if (a === 'fsave') { if ((r = raw('raw'))) act('save', {raw: r}); }
    else if (a === 'hit') { if (need(U.style, 'Выберите, чем берёте.') && (r = raw('raw'))) act('hit', {style: U.style, raw: r}); }
    else if (a === 'hide') { if (need(U.cup, 'Выберите напёрсток.') && (r = raw('raw'))) act('hide', {cup: U.cup, raw: r}); }
    else if (a === 'look') { if ((r = raw('look'))) act('look', {raw: r}, function () { delete U.f.look; }); }
    else if (a === 'cup') act('pick', {cup: U.cup});
    else if (a === 'spill') act('save', {spill: 1});
    else if (a === 'cheat' || a === 'sly') { if ((r = raw('sly'))) send({'do': a, k: me(), raw: r}, drop(['sly'])); }
    else if (a === 'read') { if ((r = raw('read'))) send({'do': 'read', k: me(), raw: r, to: val('to')}, drop(['read', 'to'])); }
    else if (a === 'accuse') send({'do': 'accuse', k: me(), to: val('to')}, drop(['to']));
    else if (a === 'open') send({'do': 'open', game: U.f.game || 'liar', stake: val('stake')}, drop(['stake', 'game']));
    else if (a === 'npc') { if (need(val('npc') || val('name').trim(), 'Выберите НПС или впишите имя.')) send(val('name').trim() ? {'do': 'npc', name: val('name')} : {'do': 'npc', npc: val('npc')}, drop(['npc', 'name'])); }
    else if (a === 'npcset') { var d = {'do': 'npcset', k: U.sel}; ['temper', 'cash', 'tell'].concat(K.mods.map(function (m) { return m[0]; })).forEach(function (x) { d[x] = val('np' + x); }); send(d, dropNpc); }
    else if (a === 'start' || a === 'pay' || a === 'refund' || a === 'close') send({'do': a, n: S.n});
    else act(a, {});
  }
  function dropNpc() { Object.keys(U.f).forEach(function (x) { if (/^np/.test(x) && x !== 'npc') delete U.f[x]; }); U.sel = ''; }

  root.addEventListener('click', function (e) {
    var b = e.target.closest('button');
    if (!b || !root.contains(b)) return;
    var d = b.dataset, v;
    if (more() && more().click && more().click(T, d)) return;
    if ('face' in d) { U.dice.push(+d.face); draw(); }
    else if ('slot' in d) { U.dice.splice(+d.slot, 1); draw(); }
    else if ('cut' in d) { v = U.cut.indexOf(+d.cut); if (v >= 0) { U.cut.splice(v, 1); U.dice.splice(v, 1); } else U.cut.push(+d.cut); draw(); }
    else if ('which' in d) { U.n = +d.which + 1; draw(); }
    else if ('swapto' in d) { U.face = +d.swapto; draw(); }
    else if ('bidface' in d) { U.face = +d.bidface; draw(); }
    else if ('n' in d) { U.n = (U.n || minBid().n) + +d.n; if (!legal(U.n, U.face)) U.face = 0; draw(); }
    else if ('val' in d) { U.val = +d.val; delete U.f.shift; draw(); }
    else if ('shift' in d) { U.f.shift = d.shift; draw(); }
    else if ('pick' in d) { U[d.pick] = U[d.pick] === d.v && d.pick === 'card' ? '' : d.v; draw(); }
    else if ('send' in d) { var o = JSON.parse(d.send); sure(d.sure || '', d.yes).then(function (y) { if (y) act(o.a, o); }); }
    else if ('final' in d) send({'do': 'final', v: d['final']});
    else if ('fix' in d) { U.open.fix = true; U.dice = []; draw(); }
    else if ('tool' in d) { U.tool = U.tool === d.tool ? '' : d.tool; U.n = 0; U.face = 0; draw(); }
    else if ('sel' in d) { v = d.sel; var was = U.sel; dropNpc(); clear(); U.tool = ''; U.sel = was === v ? '' : v; draw(); }
    else if ('sit' in d) send({'do': 'sit', hero: d.sit});
    else if ('folk' in d) send({'do': 'npc', folk: d.folk});
    else if ('rise' in d) sure(S.phase === 'play' && has(S.play, d.rise) && !S.out[d.rise] && S.stake ? 'Встать сейчас? Ставка останется в банке.' : '', 'Встать').then(function (y) { if (y) send({'do': 'rise', k: d.rise}, dropNpc); });
    else if ('tune' in d) { var t = {'do': 'tune'}; t[d.tune] = d.v; send(t); }
    else if ('answer' in d) send({'do': 'answer', i: d.i, v: d.answer});
    else if ('verdict' in d) send({'do': 'verdict', v: d.verdict});
    else if ('whisper' in d) send({'do': 'whisper', k: d.from, to: d.whisper}, function () { if (window.Toast) window.Toast.ok('Шёпот дошёл: ' + name(d.whisper)); });
    else if ('tipDo' in d) tip();
    else if ('go' in d) sure(d.sure || '', d.yes).then(function (y) { if (y) go(d.go); });
  });
  function sure(text, yes) { return !text ? Promise.resolve(true) : window.sure ? window.sure(text, yes) : Promise.resolve(confirm(text)); }
  function tip() {                          // «Сделать так»: ход без костей уходит сразу, с костями — остаётся вписать выпавшее
    var x = seat(me()).tip['do'];
    if (more()) {
      var r = more().tip && more().tip(T, x);
      if (r === 'done') return;
      if (r) { if (S.game === 'ante') act(x.a, x); return; }
      if (x.style) U.style = x.style;
    } else if (x.a === 'roll') U.val = 0;
    else if (x.a === 'reroll') { U.cut = x.idx.slice(); U.dice = []; if (!x.idx.length) return go('reroll'); }
    else if (x.a === 'bid') { U.n = x.count; U.face = x.face; return go('bid'); }
    else return act(x.a, {});
    draw();
    var el = doc.getElementById('tg-raw'); if (el) el.focus();
  }
  root.addEventListener('input', function (e) {
    var el = e.target, f = el.dataset.f;
    if (!f) return;
    U.f[f] = el.value;
    if (el.dataset.bonus != null) { var o = el.closest('.tg-line').querySelector('output'); o.textContent = el.value ? +el.value + +el.dataset.bonus : '—'; }
  });
  root.addEventListener('change', function (e) {
    var el = e.target;
    if (el.name === 'tg-game') { if (S.open) send({'do': 'tune', game: el.value}); else { U.f.game = el.value; draw(); } }
    else if (el.id === 'tg-stake' && S.open) send({'do': 'tune', stake: el.value}, drop(['stake']));
    else if ('host' in el.dataset) send({'do': 'tune', host: el.value});
    else if ('tv' in el.dataset) send({'do': 'tv', v: el.checked ? 1 : 0});
    else if ('on' in el.dataset) send({'do': 'back', k: el.dataset.on, on: el.value});
    else if (el.id === 'tg-nptemper') draw();
  });
  root.addEventListener('keydown', function (e) {
    if (e.key !== 'Enter' || e.target.tagName !== 'INPUT') return;
    if (e.target.id === 'tg-stake') { e.target.blur(); return; }
    var box = e.target.closest('.tg-line, .tg-box'), b = box && box.querySelector('.btn[data-go]');
    if (b && !b.disabled) { e.preventDefault(); b.click(); }
  });
  root.addEventListener('toggle', function (e) { if (e.target.matches && e.target.matches('.tg-rules') && S.open && S.phase !== 'lobby') U.open.rules = e.target.open; }, true);
  /* приглашение «Садитесь играть» здесь лишнее: человек уже у стола */
  var stack = document.getElementById('toasts');
  function hush() { stack.querySelectorAll('.toast').forEach(function (t) { if (/^\s*Садитесь играть/.test(t.textContent)) t.querySelector('.toast-x').click(); }); }
  if (stack && !S.gm) { new MutationObserver(hush).observe(stack, {childList: true}); hush(); }
  /* что видят большие игры (static/tavern-games-more.js) */
  var T = {S: function () { return S; }, K: K, U: U, esc: esc, ic: ic, money: money, signed: signed, name: name, seat: seat, own: own, has: has, big: big, line: line, act: act, draw: draw, me: me, faces: faces, choice: choice,
    sq: function (c) { return (c.charCodeAt(0) - 49) * 96 + (c.charCodeAt(2) - 49) * 12 + 'abcdefghijkl'.indexOf(c[1]); }, mine: function (p, k) { return (p === p.toUpperCase()) === (S.g.gold === k); }};
  draw();
})();
