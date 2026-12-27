/* Окно «Действие», вид (templates/action.html): что показать, что свернуть, что сказать. Значения живут в полях формы —
   их заполняют static/action-form.js, attack.js, damage.js и metamagic.js; здесь они только читаются и показываются.
   Правила: ничего не выбрано за человека, кроме «Тратит»; выбрали чем и кого — оба списка складываются в строку; пишут
   выпавшее, прибавку прибавляет сайт; необязательное — под «Добавить». Пустой шаг не держит: главная кнопка подскажет,
   чего не хватает, а нажатая второй раз запишет как есть. */
(function () {
  'use strict';
  var F = window.ActionForm; if (!F) return;
  var f = F.f, D = F.D, $ = function (id) { return document.getElementById(id); }, esc = F.esc, ic = window.ic;
  var all = function (s, r) { return Array.prototype.slice.call((r || f).querySelectorAll(s)); };
  var AB = {str: 'СИЛ', dex: 'ЛОВ', con: 'ТЕЛ', int: 'ИНТ', wis: 'МДР', cha: 'ХАР'};
  var CRIT = f.dataset.crit || 'dice';
  var MANY = 8;                         // список длиннее складывается сразу, как выбрали; короткий — когда выбрана и цель
  var V = {}, busy = false, info = null, turnGone = {};
  function fresh() { V = {src: false, own: false, pick: '', x: {}, res: '', manual: false, diff: false, multi: false, allies: false, more: V.more, long: false, info: '', gs: false, ask: true, gsEdit: false, dn: {}, alt: 0, force: '', keepT: V.keepT}; }
  fresh();

  /* ---------- что выбрано ---------- */
  function boxes() { return all('input[name=target]'); }
  function picked() { return boxes().filter(function (i) { return i.checked && !i.closest('[hidden]'); }); }
  function nameOf(k) { var l = boxes().filter(function (i) { return i.value === k; })[0]; return l ? l.closest('label').querySelector('.t-name').textContent.trim() : ''; }
  function opt() { var s = F.srcSelect(); return s ? s.selectedOptions[0] : null; }
  function srcId() { var s = F.srcSelect(); return s ? s.id : ''; }
  // у существа действие со спасброском записывается как «Умение», а выбирают его на вкладке атак; у напарника есть и своя вкладка «Умение» (умения класса)
  function tab() { var t = F.type(), id = srcId(); return id === 'src-monster' || id === 'src-weapon' || (t === 'feature' && D.mon && !$('src-feature')) ? 'attack' : t; }
  function effect() { return (f.querySelector('input[name=effect]:checked') || {}).value || 'none'; }
  function spell() { return tab() === 'spell' && V.src && !V.own ? F.curSpell() : null; }
  function nums() { var s = spell(); return s && s.nums || null; }
  function saveAct() { var s = F.srcSelect(); return tab() === 'attack' && F.saveOf(s); }        // дыхание и всё со спасброском
  function plain() { var o = tab() === 'attack' && srcId() === 'src-monster' && opt(); return o && o.dataset.text || ''; }          // «Телепортация», «Обнаружение»: бросать нечего
  // «кто цель» заклинания: self | one | many | area; своё и незнакомое — сколько отметят
  function aim() { var s = spell(); return s ? s.aim || 'many' : 'many'; }
  // бросок атаки: оружием, приёмом, действием существа или заклинанием с проверкой попадания (лучи — каждый своим к20, за столом)
  function rolls() { var n = nums(); return tab() === 'attack' ? !V.own && !saveAct() && !plain() : !!(n && n.atk && !(F.rays(spell()) > 1)); }
  function hitting() { return tab() === 'attack' ? !saveAct() && !plain() : rolls(); }
  function contest() { return tab() === 'common' && /^(grapple|shove|disarm|overrun|tumble|climb|throw)$/.test(f.common.value); }
  function descOf() { var o = opt(); return o && o.dataset.desc || ''; }
  function kindItem() { var o = tab() === 'item' && opt(); return o ? JSON.parse(o.dataset.use) : null; }
  function mech() { var o = tab() === 'feature' && opt(); return o && o.dataset.mech ? JSON.parse(o.dataset.mech) : null; }
  function isTog() { var o = tab() === 'feature' && opt(); return o ? o.dataset.tog : ''; }

  // спросить «Что с хитами»: только там, где сайт этого не знает
  function askEff() {
    var t = tab(); if (V.x.eff) return true;
    if (t === 'other') return !srcId();
    if (plain()) return /\d+\s*к\s*\d+|хит(ы|ов|а)\b/i.test(plain());
    if (t === 'item') return V.own || !(kindItem() || {}).kind && !!V.x.eff;
    if (t === 'feature') return V.own || !mech() && !isTog() && /\d+\s*к\s*\d+|хит/i.test(descOf());
    return false;
  }
  function needT() {
    var t = tab(), s = spell();
    if (t === 'common') return false;
    if (V.rowsOnly) return true;
    if (V.x.aim || V.x.cond && !hitting() && t !== 'spell' || V.x.gs) return true;
    if (t === 'attack' && !plain()) return true;
    if (t === 'spell') return s ? s.id === 'shield' ? false : aim() !== 'self' || effect() !== 'none' && !!s.nums : effect() !== 'none';
    if (effect() !== 'none') return true;
    return t === 'feature' && !isTog() && !V.own && /существ|союзник|цел[ьи]\b/i.test(descOf()) && !/^Ярость$/.test((opt() || {}).value || '');
  }
  function wantT() {                    // без цели запись бессмысленна — об этом стоит напомнить
    var t = tab(), n = nums();
    if (n && n.when && effect() !== 'heal') return n.when === 'later' && picked().length > 0;        // сработает потом: цель сейчас не обязательна
    return t === 'attack' && !plain() || !!saveAct() || effect() !== 'none' || V.gs || !!f.elements.cond.value || !!(nums() && (nums().atk || nums().save));
  }
  function single() {
    if (V.multi || V.rowsOnly) return false;
    var t = tab();
    if (t === 'attack') return !V.own && !saveAct() && !plain();
    if (t === 'spell') return !!spell() && (rolls() || aim() === 'one');
    return t === 'item' && /heal|temp/.test((kindItem() || {}).kind || '');
  }
  function helpful() {
    var e = effect(), s = spell();
    return e === 'heal' || e === 'temp' || !!f.dataset.ackey || !!(s && s.side === 'ally') || tab() === 'other' && srcId() === 'src-env' || tab() === 'item' && !V.own && (kindItem() || {}).kind !== 'damage';
  }

  /* ---------- кости ---------- */
  // «2к6+1к4+3» → {dice: «2к6+1к4», mod: 3, lo, hi}
  function parse(t) {
    var out = {dice: '', mod: 0, lo: 0, hi: 0}, parts = [], m, rx = /([+−-]?)\s*(\d+)(?:\s*к\s*(\d+))?/g; t = String(t || '');
    while ((m = rx.exec(t))) {
      var sg = m[1] === '-' || m[1] === '−' ? -1 : 1;
      if (m[3]) { parts.push(m[2] + 'к' + m[3]); out.lo += +m[2]; out.hi += m[2] * m[3]; } else out.mod += sg * +m[2];
    }
    var sum = {}, order = [];               // «8к6+1к6» — это 9к6
    parts.forEach(function (p) { var q = p.split('к'); if (!(q[1] in sum)) { sum[q[1]] = 0; order.push(q[1]); } sum[q[1]] += +q[0]; });
    out.dice = order.map(function (d) { return sum[d] + 'к' + d; }).join('+');
    return out;
  }
  function twice(d) { return String(d || '').replace(/(\d+)к/g, function (m, n) { return n * 2 + 'к'; }); }
  function isCrit() { return !!f.elements.crit.checked && !f.elements.crit.disabled; }
  function alts() { return info && info.nums && tab() === 'attack' ? [{n: info.nums.alts.length && info.nums.alts[0].n === 'Двумя руками' ? 'Одной рукой' : info.nums.base, dice: info.nums.base}].concat(info.nums.alts) : []; }
  // другие кости по условию: «Погребальный звон» раненой цели — к12; растут с уровнем так же, как основные
  function altsSp() {
    var n = nums(), base = f.dataset.spdice; if (!n || !n.alt || !base) return [];
    var k = (parseInt(base, 10) || 1) / (parseInt(n.dmg, 10) || 1);
    return [{n: 'Цель цела', dice: base}].concat(n.alt.map(function (a) { return {n: a[0], dice: a[1].replace(/^\d+/, function (x) { return x * k; })}; }));
  }
  function spec() {                     // что бросать за урон или лечение
    var t = tab(), e = effect(), raw = '', add = 0, o = opt(), sv = saveAct();
    if (sv) raw = sv.dmg;
    else if (t === 'attack') { if (V.own) return parse(''); var A = alts(); raw = A.length ? (A[V.alt] || A[0]).dice : o && o.dataset.dmg || ''; }
    else if (t === 'spell' && nums()) { var A2 = altsSp(); raw = e === 'heal' ? f.dataset.heal || f.dataset.spdice : e === 'damage' || nums().ask ? A2.length && V.alt ? A2[V.alt].dice : f.dataset.spdice : ''; add = (+f.dataset.spmod || 0) + (picked().length < 2 && !beams() && !darts() ? oneAdd() : 0); }
    else if (t === 'item' && o) { var u = kindItem(); raw = u && u.kind === e ? u.dice : ''; if (raw && u.up && !f.use_item.disabled) for (var k = 1; k < (V.useOk ? +f.use_n.value : 1); k++) raw += '+' + u.up; }        // жезл: каждый лишний заряд — круг выше
    else if (t === 'feature') raw = f.dataset.mechdice || '';
    var p = parse(raw); p.mod += add;
    if (p.dice && e === 'damage' && isCrit() && CRIT === 'dice') { p.dice = twice(p.dice); p.lo *= 2; p.hi *= 2; }
    return p;
  }
  var S = parse('');
  function setNum(v) { $('aw-n').value = v; amount(); }
  function amount() {                   // «Сколько» в форму: выпавшее + прибавка
    var n = $('aw-n').value, v = n === '' || darts() ? '' : Math.max(0, +n + S.mod);          // стрелы: здесь число одной, в форму — сумма у каждой цели (rows)
    if (f.amount.value !== String(v)) { f.amount.value = v; busy = true; f.amount.dispatchEvent(new Event('input', {bubbles: true})); busy = false; }
  }
  // лучи («Мистический заряд», «Палящий луч»): сколько попало в каждого; «Удар стального ветра» — на каждую цель один
  function beams() { var s = spell(), n = nums(), k = n ? F.rays(s) : 0; return k > 1 ? k : 0; }
  // прибавка одной цели или одному лучу («Сияющая душа», «Родство со стихией»)
  function oneAdd() { return tab() === 'spell' && nums() ? +f.dataset.spone || 0 : 0; }
  function darts() { var s = spell(), n = nums(); return n && n.darts ? n.darts + Math.max(0, F.slotLevel(s) - s.level) * (n.dartup || 1) : 0; }

  /* ---------- показать ---------- */
  function show(el, on) { if (el) el.classList.toggle('nt', !on); }
  function text(el, t) { if (el.textContent !== t) el.textContent = t; }
  var LAY = {};
  function sync() {
    if (V.off) return;
    var t = tab(), P = picked(), nT = needT(), one = single(), o = opt(), direct = f.classList.contains('feat-direct'), con = contest(), ctv = con ? f.ct_target.value : '';
    var done = V.src && (!nT || !one || P.length === 1) && (!con || !!ctv);           // выбрано всё, что надо выбрать
    var longList = all('.aw-list[data-for="' + t + '"] [data-sel]').length > MANY || t !== 'attack';
    var srcOpen = !V.src || V.pick === 'src' || V.pick === 'all' || (!V.pick && !done && !longList);
    var tOpen = V.src && !direct && nT && V.pick !== 'src' && (!one || !P.length || V.pick === 't' || V.pick === 'all');
    var rest = V.src && !V.pick;
    f.dataset.tab = t; f.classList.toggle('is-src', V.src);
    all('.aw-tabs label').forEach(function (l) { var i = l.querySelector('input'); l.classList.toggle('on', i.value === t); });
    show($('repeat-last'), !V.src);
    all('.aw-list').forEach(function (l) { show(l, l.dataset.for === t && srcOpen); });
    all('[data-sel]').forEach(function (b) { b.setAttribute('aria-checked', String(V.src && isOn(b))); });
    show($('melee-field'), V.src && t === 'attack' && $('src-weapon').value === 'unarmed' && (srcOpen || !P.length)); $('melee-field').hidden = false;
    all('[data-melee]').forEach(function (b) { b.setAttribute('aria-checked', String(b.dataset.melee === $('src-melee').value)); });
    show($('own-weapon-field'), V.src && V.own && t === 'attack' && V.pick !== 'src'); $('own-weapon-field').hidden = false;
    show($('own-any-field'), V.src && V.own && t !== 'attack' && V.pick !== 'src'); $('own-any-field').hidden = false;
    $('own-any-field').firstElementChild.textContent = {spell: 'Какое заклинание', item: 'Что использует', feature: 'Какое умение', other: 'Что происходит'}[t] || 'Что делает';
    card(t, o, P, one, con, ctv, !srcOpen, tOpen);
    targets(t, P, one, tOpen);
    // шаги выбранного
    all('[data-need]').forEach(function (b) { show(b, rest && b.dataset.need.split(' ').indexOf(t) >= 0); });
    var sp = spell(), n = nums(), sl = $('aw-spell');
    if (sl && rest && t === 'spell') spellStep(sp);
    if (rest && t === 'feature') featStep(o);
    if (rest && t === 'item') useStep(o);
    if (t === 'common') commonStep(con, ctv);
    var hasT = !nT || P.length > 0 || !wantT();
    show($('eff-fs'), rest && askEff() && !direct);
    text($('aw-mtext'), plain()); show($('aw-mtext'), rest && !!plain());
    // бросок
    var hit = hitting(), rb = rest && hit && P.length > 0 && !direct;
    $('atk-box').classList.toggle('is-roll', rb);
    show($('atk-in'), rb);
    var man = rb && (V.manual || !rolls() || V.multi);
    $('atk-in').classList.toggle('is-man', man);
    $('atk-man').hidden = !man; all('#atk-man [data-v]').forEach(function (b) { b.setAttribute('aria-checked', String(V.res === b.dataset.v)); });
    $('atk-go').classList.toggle('btn-ghost', !!V.res);
    $('atk-manual').hidden = !rb || V.nf || !rolls() || V.multi || (!V.manual && !!V.res);
    text($('atk-manual'), V.manual ? 'Впишу к20' : 'Бросили без сайта: попал или промах');
    var e = effect(), dn = darts() || beams();
    var ask = !!(nums() && nums().ask);           // «Усыпление»: бросок решает, скольких оно возьмёт
    var amt = rest && !direct && t !== 'common' && (e !== 'none' || ask) && (hit ? rb && (V.res === 'hit' || V.res === 'crit') : hasT && (P.length > 0 || !nT));
    show($('aw-res'), rb && (!!V.res || !!f.querySelector('.atk-result').textContent) || amt); $('aw-res').className = 'aw-res' + ($('aw-res').classList.contains('nt') ? ' nt' : '') + (rb && V.res ? ' is-' + V.res : '');
    show($('amount-fs'), amt);
    numbers(amt, e, dn, P);
    saves(rest && !direct && (!hit && t !== 'common' && (t !== 'attack' || !!plain()) || hit && t === 'spell' && (V.res === 'hit' || V.res === 'crit')) || rest && !!saveAct(), P, e);          // «Луч болезни»: сперва попасть, потом спасбросок от яда
    oneTo(amt, P, e, dn);
    all('.dmg-part[data-dice]').forEach(function (r) { if (r.dataset.dice) text(r.querySelector('label span'), 'Выпало на ' + (isCrit() && CRIT === 'dice' ? twice(r.dataset.dice) : r.dataset.dice) + r.dataset.more); });
    rows(amt || rest && V.gs && !V.ask && P.length > 0, P, e, dn);
    flags(amt, e);
    blast(rb, P);
    adds(rest && !direct, t, P, e, hit);
    show($('aw-econ'), V.src && !direct); show($('rule-warns'), rest);
    say(P, e, ctv);
  }
  function isOn(b) {
    var s = $(b.dataset.sel); if (!s) return false;
    if (b.dataset.v === '') return V.own && s === $({attack: 'src-weapon', spell: 'src-spell', item: 'src-item', feature: 'src-feature', other: 'src-env'}[tab()]);
    return s.value === b.dataset.v && (b.dataset.sel !== 'src-common' || F.type() === 'common');
  }
  function tile() { return all('.aw-list [data-sel]').filter(function (b) { return isOn(b) && b.closest('.aw-list').dataset.for === tab(); })[0]; }

  function card(t, o, P, one, con, ctv, on, tOpen) {
    var c = $('aw-picked'); c.hidden = !(V.src && on); if (c.hidden) return;
    var tl = tile(), s = spell(), nm = '', meta = '', icon = {attack: 'u-combat', spell: 'u-spell', item: 'u-potion', feature: 'u-feature', common: 'u-action', other: 'u-edit'}[t];
    if (V.own) nm = {attack: D.mon ? 'Своё действие' : 'Своё оружие', spell: 'Своё заклинание', item: 'Своими словами', feature: 'Своими словами', other: 'Своими словами'}[t];
    else if (tl) nm = tl.dataset.n;
    var tm = tl && tl.querySelector(':scope > span:last-child:not(.aw-ip)');
    if (t === 'attack' && !V.own) {
      var sv = saveAct();
      if (srcId() === 'src-monster') { meta = tm ? tm.textContent : ''; if (o.dataset.dtype && !sv) meta += ' ' + o.dataset.dtype; if (sv && sv.dtype) meta += ' ' + sv.dtype; icon = sv ? 'u-aoe' : icon; }
      else if ($('src-weapon').value === 'unarmed') nm = $('src-melee').selectedOptions[0].dataset.name, meta = 'без оружия';
      else meta = o.dataset.dmg + (o.dataset.dtype ? ' ' + o.dataset.dtype : '');
    } else if (s) {
      meta = [s.level ? s.level + ' круг' : 'заговор', /бонусн/.test(s.time) ? 'бонусное' : /реакц/.test(s.time) ? 'реакция' : '', s.conc ? 'концентрация' : '', s.area || ''].filter(Boolean).join(' · ');
    } else if (t === 'item' && tm) meta = tm.textContent;
    else if (t === 'feature' && o) meta = o.dataset.meta;
    else if (t === 'common') { meta = $('src-common').selectedOptions[0].dataset.short; var ti = tl && tl.querySelector('use'); if (ti) icon = ti.getAttribute('href').split('#')[1]; }
    else if (t === 'other' && !V.own) { meta = 'окружение или ловушка'; icon = 'u-trap'; }
    var x2 = one && P.length === 1 && (t === 'attack' ? P[0].dataset.x2 : hitting() && P[0].dataset.x2s); if (x2) meta = (meta ? meta + ', ' : '') + x2 + ': сайт удвоит урон';          // снос или слабое место (turntables/break_tools.py)
    var pic = c.querySelector('.aw-pic'), own = t === 'item' && tl && tl.querySelector('.aw-ip');
    var html = own ? own.innerHTML : ic(icon); if (pic.dataset.h !== html) { pic.innerHTML = html; pic.dataset.h = html; }
    var tn = con ? (ctv && V.pick !== 't' ? nameOf(ctv) : '') : one && P.length === 1 && !tOpen ? nameOf(P[0].value) : '';
    text($('aw-p-src'), nm); $('aw-p-src').setAttribute('aria-label', 'Сменить: ' + nm);
    $('aw-p-t').hidden = c.querySelector('.aw-way i').hidden = !tn; text($('aw-p-t'), tn); $('aw-p-t').setAttribute('aria-label', 'Сменить цель: ' + tn);
    text($('aw-p-m'), meta || ''); $('aw-p-m').hidden = !meta;
    var rule = t === 'common' && $('common-rule').textContent !== meta; $('aw-p-q').hidden = !s && !rule; $('aw-p-q').dataset.v = rule ? 'rule' : 'spell'; $('aw-p-q').setAttribute('aria-label', 'Что это: ' + nm);
  }

  function targets(t, P, one, on) {
    var fs = $('targets-fs'); show(fs, on); if (!on) return;
    var good = helpful(), side = D.side, groups = all('.aw-tg:not(.raise-targets)'), first = groups.filter(function (g) { return (g.dataset.g === side) === good; }), rest = groups.filter(function (g) { return first.indexOf(g) < 0; });
    var self = !one || good, any = function (g) { return all('.aw-t', g).some(function (l) { return self || l.dataset.k !== f.actor.value; }); };
    var firstAny = first.some(any), open = V.allies || !firstAny || rest.some(function (g) { return all('input:checked', g).length; });
    first.forEach(function (g) { g.style.order = 0; show(g, any(g)); g.firstElementChild.classList.toggle('nt', !open && first.length < 2); });
    rest.forEach(function (g) { g.style.order = 1; show(g, open && any(g)); g.firstElementChild.classList.remove('nt'); });
    all('.aw-t', fs).forEach(function (l) { show(l, self || l.dataset.k !== f.actor.value); });
    all('.aw-t', fs).forEach(function (l) { l.style.order = good && l.dataset.k === f.actor.value ? -1 : ''; });          // лечат чаще всего себя: первым
    fs.classList.toggle('is-one', one); fs.toggleAttribute('data-one', one);          // метка у цели: круг — одна, квадрат — несколько
    text($('aw-th'), t === 'attack' ? (saveAct() ? 'Кто в области' : 'По кому') : $('raise-targets') && !$('raise-targets').hidden ? 'Кого вернуть' : good && effect() !== 'damage' ? 'Кому' : V.gs && aim() === 'area' ? 'Кто в области' : 'По кому');
    var b = fs.querySelector('[data-a=allies]'), restAny = rest.some(any); b.hidden = open || !restAny; text(b, (good ? 'Враги' : D.mon ? 'Остальные' : 'Свои') + '…');
    fs.querySelector('[data-a=multi]').hidden = !one;
  }

  /* ---------- заклинание ---------- */
  function spellStep(s) {
    var slot = $('slot'), row = $('aw-slot-row'), seg = $('aw-slot');
    row.hidden = !(slot && s && s.level && f.dataset.wayslot && !f.dataset.again) && !(slot && V.own);
    if (!row.hidden) {
      var html = Array.prototype.filter.call(slot.options, function (o) { return o.value && (!s || (o.value === 'pact' ? +o.dataset.level : +o.value) >= s.level); }).map(function (o) {
        return '<button type="button" role="radio" data-a="slot" data-v="' + o.value + '" aria-checked="' + (slot.value === o.value) + '"><span>' + (o.value === 'pact' ? 'Договор, ' + o.dataset.level : o.value) + ' круг<small>осталось ' + o.dataset.left + '</small></span></button>';
      }).join('') + '<button type="button" role="radio" data-a="slot" data-v="" aria-checked="' + !slot.value + '"><span>Не тратить</span></button>';
      if (seg.dataset.h !== html) { seg.innerHTML = html; seg.dataset.h = html; }
    }
    counter(s);
  }
  /* «Контрзаклинание» и «Рассеивание магии»: круг чужого заклинания против своей ячейки. Последнее чужое заклинание этого боя
     сайт знает сам (AWD.cast): этого раунда или прошлого. Удачное «Контрзаклинание» снимает то, что оно сделало.
     Если это чужое «Контрзаклинание», c.then говорит, что выйдет: заклинание, которое оно прервало, сработает. */
  function counter(s) {
    var box = $('cs-level-field'), on = !!s && /^(counterspell|dispel-magic)$/.test(s.id), cs = s && s.id === 'counterspell'; box.hidden = !on; if (!on) return;
    var c = cs ? D.cast : null, last = $('cs-last'), lv = f.cs_level, slot = F.slotLevel(s), l = lv.value === '' ? null : +lv.value;
    text($('cs-h'), cs ? 'Чьё заклинание' : 'Круг'); text($('cs-l'), cs ? 'Круг его заклинания' : 'Круг заклинания цели');
    last.hidden = !cs;
    if (cs) last.innerHTML = c ? ic('u-spell') + '<div><b>' + esc(c.who) + ': ' + esc(c.name) + '</b><small>' + esc([c.level === null ? '' : c.level ? c.level + ' круг' : 'заговор', c.when, c.did].filter(Boolean).join(' · ')) + '</small></div>'
      : '<p class="aw-note">В этом и прошлом раунде чужих заклинаний не было: отменять сайту нечего. Записать всё равно можно.</p>';
    if (c && c.level !== null && lv.value === '' && !V.csTouched) { lv.value = c.level; l = c.level; F.warnSoon(200); }
    var need = l !== null && l > slot, chk = $('cs-chk'); chk.hidden = !need; f.cs_d.disabled = !need;
    $('cs-op').textContent = (D.chk < 0 ? '− ' : '+ ') + Math.abs(D.chk || 0); var d = f.cs_d.value; $('cs-tot').textContent = d === '' ? '?' : +d + (D.chk || 0);
    V.cs = l === null ? '' : !need ? 'yes' : d === '' ? 'roll' : +d + (D.chk || 0) >= 10 + l ? 'yes' : 'no';
    var say = l === null ? 'Не выше вашей ячейки — ' + (cs ? 'прервётся' : 'закончится') + ' само. Выше — понадобится проверка.' : V.cs === 'roll' ? 'Нужно ' + (10 + l) + ' или больше.' : V.cs === 'no' ? 'Не вышло: нужно ' + (10 + l) + '.' : !cs ? 'Закончится само, без броска.' : c && c.then ? 'Прервано: ' + c.then + '.' : c ? 'Прервано. Сайт сам снимет урон и эффекты: «' + c.name + '».' : 'Прервано.';
    if (V.cs !== '' && V.cs !== 'roll' && !cs && need) say = V.cs === 'yes' ? 'Рассеяно.' : say;
    var n = $('cs-note'); n.className = 'aw-note' + (V.cs === 'yes' ? ' is-ok' : ''); text(n, say);
  }

  /* ---------- умение и предмет ---------- */
  function featStep(o) {
    var short = o ? o.dataset.short : '', full = descOf(), differs = full && full.replace(/\s+/g, ' ').trim() !== (short || '').replace(/\s+/g, ' ').trim();
    text($('feature-short'), short || full); $('feature-short').hidden = V.long || V.own;
    text($('feature-hint'), full); $('feature-hint').hidden = !V.long;
    $('aw-long').hidden = !differs; text($('aw-long'), V.long ? 'Коротко' : 'Полный текст');
    $('aw-totog').hidden = !isTog();
    var ds = o && o.dataset.does ? JSON.parse(o.dataset.does) : [], db = $('aw-fdoes'); db.hidden = !ds.length; db.querySelector('ul').innerHTML = ds.map(function (d) { return '<li>' + esc(d) + '</li>'; }).join('');
  }
  function useStep(o) {
    var row = $('aw-use-row'), seg = $('aw-use'); row.hidden = V.own || !o || !f.use_item; if (row.hidden) return;
    var ch = o.dataset.spend === 'charges', left = +o.dataset.left, n = f.use_item.value ? +f.use_n.value : 0, max = Math.min(left, ch ? 5 : o.dataset.spend === 'one' ? 1 : 1), list = [];
    row.hidden = !ch && o.dataset.spend === 'one' && !V.useOpen && n === 1;        // зелье уходит само: об этом скажет «Спишется»
    text($('aw-use-h'), ch ? 'Зарядов' : 'Уйдёт из сумки');
    for (var i = 1; i <= max; i++) list.push([i, ch ? i : '1 шт.']);
    if (ch && left > 5) list.push([left, 'все ' + left]);
    list.push([0, ch ? 'Не тратить' : 'Остаётся']);
    var html = list.map(function (x) { return '<button type="button" role="radio" data-a="use" data-v="' + x[0] + '" aria-checked="' + (V.useAsk && !V.useOk ? false : n === x[0]) + '"><span>' + x[1] + '</span></button>'; }).join('');
    if (seg.dataset.h !== html) { seg.innerHTML = html; seg.dataset.h = html; }
  }

  /* ---------- общие действия: выбор союзника и противника плашками ---------- */
  function chips(box, sel, good) {
    var opts = Array.prototype.filter.call(sel.options, function (o) { return o.textContent.trim(); }), mine = function (o) { return o.dataset.g === D.side; };
    opts.sort(function (a, b) { return (mine(b) === good) - (mine(a) === good); });
    if (sel.name === 'help_vs') opts = opts.filter(function (o) { return o.value; }).concat(opts.filter(function (o) { return !o.value; }));
    var html = opts.map(function (o) { return '<button type="button" role="radio" class="plate aw-chip" data-a="chip" data-v="' + esc(sel.name + '|' + o.value) + '" aria-checked="' + (sel.value === o.value && (sel.name !== 'help_vs' || V.vs)) + '">' + esc(o.textContent) + '</button>'; }).join('');
    if (box.dataset.h !== html) { box.innerHTML = html; box.dataset.h = html; }
  }
  function commonStep(con, ctv) {
    all('#aw-common [data-chips]').forEach(function (b) { chips(b, f.elements[b.dataset.chips], b.dataset.chips === 'help_ally'); });
    show($('ct-who'), con && (!ctv || V.pick === 't') && V.pick !== 'src');
    if (con && V.src && (!ctv || V.pick === 't')) show($('aw-common'), V.pick !== 'src');
    all('#aw-common .ca[data-ca~=grapple] > *:not(#ct-who):not([hidden])').forEach(function (x) { show(x, !!ctv && !V.pick); });
    text($('ct-wh'), f.common.value === 'disarm' ? 'У кого' : 'Кого');
  }

  /* ---------- число ---------- */
  function numbers(on, e, dn, P) {
    var was = S, t = tab(), ray = dn > 0 && beams() > 0, A = t === 'spell' ? altsSp() : alts(), alt = $('aw-alt'); S = spec();
    alt.hidden = !(on && !saveAct() && A.length > 1);
    if (!alt.hidden) { var h = A.map(function (a, i) { return '<button type="button" role="radio" data-a="alt" data-v="' + i + '" aria-checked="' + (i === V.alt) + '"><span>' + esc(a.n === a.dice ? a.dice : a.n) + (a.n === a.dice ? '' : '<small>' + esc(a.dice) + '</small>') + '</span></button>'; }).join(''); if (alt.dataset.h !== h) { alt.innerHTML = h; alt.dataset.h = h; } }
    text($('aw-ah'), dn ? ray ? 'Попадания' : 'Каждая стрела' : {damage: 'Урон', heal: 'Лечение', temp: 'Временные хиты', none: 'Хиты'}[e]);
    var flat = !S.dice && S.mod > 0, inp = $('aw-n');
    if (on && flat && inp.value === '' && !V.flat) { V.flat = true; S.flat = S.mod; }
    if (flat) { var fl = S.mod; S = parse(''); if (on && V.flat && inp.value === '') inp.value = fl; }        // «урон 5»: бросать нечего, число уже стоит
    text($('aw-nl'), S.dice ? 'Выпало на ' + S.dice : 'Сколько');
    var md = S.mod !== 0; $('aw-op').hidden = $('aw-eqs').hidden = !md;
    if (md) { text($('aw-op'), (S.mod < 0 ? '− ' : '+ ') + Math.abs(S.mod)); text($('aw-tot'), inp.value === '' ? '?' : String(Math.max(0, +inp.value + S.mod))); }
    $('aw-flat').hidden = !flat || !on; if (flat) text($('aw-flat'), 'Кости не нужны.');
    var bad = S.dice && inp.value !== '' && (+inp.value < S.lo || +inp.value > S.hi); $('aw-range').hidden = !bad;
    if (bad) text($('aw-range'), 'На ' + S.dice + ' выпадает от ' + S.lo + ' до ' + S.hi + '.' + (md ? ' ' + (S.mod < 0 ? '−' : '+') + Math.abs(S.mod) + ' сайт прибавит сам.' : ''));
    all('.dtype-field', $('amount-fs')).forEach(function (l) { l.hidden = e !== 'damage' || (dn > 0 || V.rowsOnly) && !!nums() && !!nums().dt; });
    $('aw-nf').hidden = ray || V.rowsOnly; if (ray || V.rowsOnly) { $('aw-op').hidden = $('aw-eqs').hidden = $('aw-range').hidden = true; }
    var pre = f.querySelector('.dmg-parts'); show(pre, e === 'damage');
    if (on) amount(); else if (was.mod !== S.mod) amount();
  }

  /* ---------- спасбросок целей ---------- */
  function saves(can, P, e) {
    var on = can && V.gs && P.length > 0, box = $('aw-gs'), gs = $('gs_on'); show(box, on);
    gs.checked = !!(V.gs && V.ask && can);
    if (!on) return;
    var roll = $('atk-box'), after = hitting() && tab() === 'spell';          // у заклинания с броском атаки спасбросок идёт после попадания
    if (after ? roll.nextElementSibling !== box : box.nextElementSibling !== roll) box.parentNode.insertBefore(box, after ? roll.nextElementSibling : roll);
    var dc = $('gs_dc').value, half = $('gs_half').value, dmg = e === 'damage', c = f.elements.cond, cn = c.value ? c.selectedOptions[0].textContent.toLowerCase() : '';
    $('gs-pills').innerHTML = '<span class="rq-bonus"><small>Бросают цели</small><b>' + AB[$('gs_ab').value] + (dc ? ', Сл ' + esc(dc) : '') + '</b></span>' +
      (dmg && (half !== 'all' || !cn) ? '<span class="rq-bonus"><small>Кто спасся</small><b>' + ({1: 'половина урона', all: 'весь урон'}[half] || 'ничего') + '</b></span>' : cn ? '<span class="rq-bonus"><small>Кто провалил</small><b>' + esc(cn) + '</b></span>' : '');
    all('input[name=gs_how]').forEach(function (i) { i.checked = (i.value === '1') === V.ask; });
    $('gs-fields').hidden = !V.gsEdit && !!dc; text($('gs-edit'), V.gsEdit ? 'Готово' : 'Изменить'); $('gs-edit').hidden = !dc;
  }

  /* ---------- прибавка одной из нескольких целей ---------- */
  function oneTo(on, P, e, dn) {
    var n = oneAdd(), box = $('aw-one'), keys = P.map(function (i) { return i.value; }); on = on && n > 0 && e === 'damage' && !dn && !V.diff && P.length > 1;
    box.hidden = !on; f.one_to.disabled = !on; if (!on) return;
    if (keys.indexOf(f.one_to.value) < 0) f.one_to.value = keys[0];
    text($('aw-oneh'), 'Кому +' + n);
    var L = $('aw-onet'), html = P.map(function (i) { return '<button type="button" role="radio" class="plate aw-chip" data-a="one" data-v="' + esc(i.value) + '" aria-checked="' + (i.value === f.one_to.value) + '">' + esc(nameOf(i.value)) + '</button>'; }).join('');
    if (L.dataset.h !== html) { L.innerHTML = html; L.dataset.h = html; }
  }
  /* ---------- строки целей: кто спасся, сколько каждому, стрелы и лучи ----------
     Лучу — свой бросок. Стрелы бьют разом, и бросок у них один на всех (Книга игрока, «Броски урона»): число стрелы × сколько их в цели. */
  function rows(on, P, e, dn) {
    var saved = V.gs && !V.ask, half = $('gs_half').value, base = f.amount.value === '' ? '' : +f.amount.value, keys = P.map(function (i) { return i.value; }), given = 0;
    keys.forEach(function (k) { given += V.dn[k] || 0; });
    var ray = dn > 0 && beams() > 0, lone = keys.filter(function (k) { return V.dn[k]; })[0], share = !dn && +f.dataset.eachplus || 0, dart = dn > 0 && !ray, hit1 = $('aw-n').value === '' ? '' : Math.max(0, +$('aw-n').value + S.mod), more = f.one_to.disabled ? 0 : oneAdd();
    all('.aw-row', $('aw-rows')).forEach(function (r) {
      var k = r.dataset.k, yes = on && keys.indexOf(k) >= 0, calc = !!r.querySelector('.dmg-calc'), amt = r.querySelector('.t-amt'), hb = r.querySelector('.aw-half'), hi = hb.querySelector('input'), st = r.querySelector('.aw-stp'), per = r.querySelector('.aw-per'), got = r.querySelector('.aw-got');
      r.hidden = !(yes && (saved || V.diff || dn || calc || V.rowsOnly));
      hb.hidden = !saved; hi.disabled = !yes; if (!saved && !(V.keepHalf)) hi.checked = false;
      var c = V.dn[k] || 0; st.hidden = !dn; per.hidden = !(ray ? c : share && yes);
      if (dn) { st.querySelector('output').textContent = c; var bt = st.querySelectorAll('button'); bt[0].disabled = !c; bt[1].disabled = given >= dn || nums().rays === 5 && c > 0; }
      if (dart) amt.value = !c ? (keys.length ? '0' : '') : hit1 === '' ? '' : hit1 * c + (k === lone ? oneAdd() : 0);
      else if (ray || share && yes) {
        var pi = per.querySelector('input'), d = ray ? F.times(parse(f.dataset.spdice).dice, c) : '', pm = ray ? (+f.dataset.spmod || 0) * c : share;
        if (ray && k === lone) { pm += oneAdd(); if (f.dataset.spdie) d = F.plus(d, f.dataset.spdie); }          // прибавка одному лучу — первому, что попал
        text(per.querySelector('label span'), ray ? 'Выпало на ' + d : 'Его доля'); text(per.children[1], '+ ' + pm);
        per.querySelector('b').textContent = pi.value === '' ? '?' : +pi.value + pm; per.children[1].hidden = per.children[2].hidden = !pm;
        amt.value = ray && !c ? (keys.length ? '0' : '') : pi.value === '' ? '' : +pi.value + pm;
      }
      amt.hidden = !(V.diff || V.rowsOnly) || !!dn || !!share; amt.disabled = !yes; if (!yes) { amt.value = ''; }
      var hurt = saved && hi.checked, val = amt.value !== '' ? +amt.value : base === '' ? '' : base + (k === f.one_to.value ? more : 0);
      if (hurt && val !== '' && half !== 'all') val = half ? Math.floor(val / 2) : 0;
      amt.placeholder = base === '' ? '—' : base; got.hidden = dart ? !c : ray || e === 'none' || !(saved || calc); text(got, val === '' ? '—' : String(val));
    });
    var each = $('aw-each'), say = '', hv = base === '' ? '' : Math.floor(base / 2);
    if (on && ray) say = given ? 'Попало: ' + given + ' из ' + dn + '.' : 'Сколько лучей попало в каждого — всего до ' + dn + '.';
    else if (on && dn) say = given < dn ? 'Раздайте: осталось ' + (dn - given) + ' из ' + dn + '.' : dn > 1 ? 'Все ' + dn + ' розданы.' : '';
    else if (on && V.gs && V.ask && base !== '') say = 'Кто провалит: ' + base + '. Кто спасётся: ' + (half === 'all' ? base : half ? hv : 'ничего') + '.';
    else if (on && base !== '' && keys.length > 1 && !saved && !V.diff && e !== 'none') say = 'Каждому по ' + base + '.';
    if (say && more && !dn) say += ' ' + nameOf(f.one_to.value) + ': ещё ' + more + '.';
    each.hidden = !say; text(each, say);
    $('aw-diff').hidden = !(on && !dn && !V.rowsOnly && keys.length > 1 && !(V.gs && V.ask) && e !== 'none'); text($('aw-diff'), V.diff ? 'Всем одинаково' : 'Кому-то другое число');
  }
  /* ---------- взрыв сверх удара («Ледяной кинжал»): цель удара и все рядом, попали или нет ---------- */
  function boom() { var n = nums(); return $('aw-boom') && n && n.burst || null; }
  function boomDice() { var b = boom(), s = spell(), k = s.level ? F.slotLevel(s) - s.level : 0; return b.up && k > 0 ? F.plus(b.dmg, F.times(b.up, k)) : b.dmg; }
  function boomed() { return boom() && V.res && !$('aw-boom').disabled ? all('[name=boom_t]').filter(function (i) { return i.checked; }) : []; }
  function blast(on, P) {
    var box = $('aw-boom'), b = boom(); if (!box) return;
    on = on && !!b && P.length > 0 && !!V.res; show(box, on); box.disabled = !on; if (!on) return;
    var first = P[0], side = first.closest('.aw-tg').dataset.g, rest = [], L = $('boom-t');
    if (V.bmFor !== first.value) {          // цель удара — первой и уже отмечена; остальные — сначала её сторона
      V.bmFor = first.value; V.bmAll = false;
      var ord = function (i) { return i === first ? 0 : i.closest('.aw-tg').dataset.g === side ? 1 : 2; };
      L.innerHTML = boxes().filter(function (i) { return !i.closest('.raise-targets'); }).sort(function (x, y) { return ord(x) - ord(y); }).map(function (i) {
        return '<label class="plate aw-chip" data-g="' + esc(i.closest('.aw-tg').dataset.g) + '"><input type="checkbox" name="boom_t" value="' + esc(i.value) + '"' + (i === first ? ' checked' : '') + '><span class="t-name">' + esc(nameOf(i.value)) + '</span></label>';
      }).join('');
    }
    all('.aw-tg:not(.raise-targets)').forEach(function (g) { if (g.dataset.g !== side && g.querySelector('.aw-t')) rest.push(g.firstElementChild.textContent.trim()); });
    all('label', L).forEach(function (l) { show(l, V.bmAll || l.dataset.g === side); });
    var more = box.querySelector('[data-a=boomall]'), d = parse(boomDice()), n = f.boom_n.value; more.hidden = V.bmAll || !rest.length; text(more, (rest.length === 1 ? rest[0] : 'Остальные') + '…');
    text($('boom-who'), 'Цель и все в ' + b.ft + ' футах'); text($('boom-nl'), 'Выпало на ' + d.dice);
    var bad = n !== '' && (+n < d.lo || +n > d.hi); $('boom-range').hidden = !bad; if (bad) text($('boom-range'), 'На ' + d.dice + ' выпадает от ' + d.lo + ' до ' + d.hi + '.');
    var dc = $('gs_dc').value, html = [['Бросают', AB[b.save] + (dc ? ', Сл ' + dc : '')], ['Провал', (n === '' ? d.dice : n) + ' ' + (D.dtin[b.dt] || '')], ['Успех', 'ничего']].map(function (x) { return '<span class="rq-bonus"><small>' + x[0] + '</small><b>' + esc(x[1]) + '</b></span>'; }).join('');
    if (L.dataset.p !== html) { $('boom-pills').innerHTML = html; L.dataset.p = html; }
  }

  function flags(on, e) {
    var t = tab(); all('#amount-fs [data-only]').forEach(function (l) { l.hidden = l.dataset.only !== t; });
    $('crit-row').hidden = !(on && e === 'damage' && !hitting() && (V.x.crit || isCrit()) && !f.elements.crit.disabled);
  }

  /* ---------- «Добавить» ---------- */
  function adds(on, t, P, e, hit) {
    if (plain()) t = 'feature';
    show($('aw-adds'), on); if (!on) return;
    var c = f.elements, act = t !== 'common' && !isTog(), n = nums(), hurt = act && e === 'damage' && P.length > 0 && (!hit || V.res === 'hit' || V.res === 'crit'), s = spell(), fixed = s && /^(counterspell)$/.test(s.id), out = {};
    // что уже заполнено — видно всегда: одной строкой, если это сделал сайт, полями — если открыл человек
    var brief = {
      cond: c.cond.value && V.res !== 'miss' ? c.cond.selectedOptions[0].textContent + (c.cond_dur.value !== 'rounds' ? ' ' + c.cond_dur.selectedOptions[0].textContent.trim() : c.cond_rounds.value ? ' на ' + rounds(+c.cond_rounds.value) : '') +
        (c.cond_save_ab.value ? ', спасбросок ' + AB[c.cond_save_ab.value] + (c.cond_save_dc.value ? ' Сл ' + c.cond_save_dc.value : '') + ' ' + {end: 'повторяется в конце хода цели', start: 'повторяется в начале хода цели', hurt: 'повторяется, когда цель получит урон'}[c.cond_save_when.value] : '') + '.' : '',
      conc: c.conc && c.conc.checked ? (c.conc_spell.value || 'без названия') + (c.conc_rounds.value ? ', ' + rounds(+c.conc_rounds.value) : '') + '.' : '',
      def: c.hitmod.value ? '' : '', res: spends(true), note: ''
    };
    all('.aw-x').forEach(function (x) {
      var k = x.dataset.x, st = V.x[k], b = brief[k], vis = !x.classList.contains('nt') && (st || (b && (k !== 'res' || t !== 'item'))) && (k === 'note' || act);
      x.hidden = !vis; var br = vis && st !== 'open' && !!b;
      x.classList.toggle('brief', br); x.querySelector('.aw-brief').hidden = !br; x.querySelector('.aw-xb').hidden = br;
      if (br) text(x.querySelector('.aw-brief span'), b);
    });
    if ($('f-slot')) show($('f-slot'), t !== 'spell' || $('aw-slot-row').hidden);          // кнопки «Ячейка» уже есть — второго списка не нужно
    var spend = all('.aw-x[data-x=res] .aw-f').some(function (l) { return !l.hidden && !l.classList.contains('nt'); });
    var miss = V.res === 'miss', have = {eff: act && !miss && e === 'none' && !askEff() && t !== 'attack' && !fixed, aim: act && !needT() && !fixed && t !== 'attack', gs: act && !V.gs && !/heal|temp/.test(e) && t !== 'attack' && !hit && P.length > 0 && !fixed, cond: act && !miss && !fixed && !brief.cond, conc: !!c.conc && act && t !== 'attack' && !brief.conc && !fixed,
      crit: hurt && !hit && !c.crit.disabled && !V.x.crit && !isCrit() && !V.gs, part: hurt && !darts() && !beams(), def: hurt, res: act && t !== 'item' && spend && !brief.res, note: true};
    var some = [];
    all('#aw-addrow [data-a=add]').forEach(function (b) { var k = b.dataset.v, y = !!have[k] && !(V.x[k] && k !== 'part'); b.hidden = !y; if (y) some.push(k); });
    var row = $('aw-addrow'); show(row, some.length > 0); row.classList.toggle('open', !!V.more); row.querySelector('.aw-all').setAttribute('aria-expanded', String(!!V.more));
    text(row.querySelector('.aw-all small'), some.length > 2 ? 'состояние, трату, подпись' : 'трату, подпись');
  }
  function rounds(n) {                  // «1 час», «10 минут», «3 раунда»
    if (n >= 600 && n % 600 === 0) { var hr = n / 600; return hr + (hr === 1 ? ' час' : hr < 5 ? ' часа' : ' часов'); }
    if (n >= 50 && n % 10 === 0) return n / 10 + ' минут';
    var d = n % 10, h = n % 100; return n + ' ' + (d === 1 && h !== 11 ? 'раунд' : d > 1 && d < 5 && (h < 12 || h > 14) ? 'раунда' : 'раундов'); }
  function spends(auto) {               // что спишется: ячейка, счётчик, вещь
    var c = f.elements, L = [], t = tab();
    if (!auto || t !== 'spell') if (c.slot && !c.slot.disabled && c.slot.value) L.push(c.slot.value === 'pact' ? 'ячейка договора' : 'ячейка ' + c.slot.value + ' круга');
    var hd = t === 'spell' && !auto && spell() && spell().name.toLowerCase() !== D.conc && (D.auto[spell().id] || {}).hd, lv = hd && c.slot ? (c.slot.value === 'pact' ? D.pact : +c.slot.value) || hd[2] : 0;
    if (hd) lv = hd[0] + hd[1] * Math.max(0, lv - hd[2]), L.push(lv + ' ' + (lv === 1 ? 'кость' : lv < 5 ? 'кости' : 'костей') + ' хитов');          // магия крови
    if (c.res_idx && !c.res_idx.disabled && c.res_idx.value) L.push(c.res_idx.selectedOptions[0].dataset.name + ' −' + (c.res_n.value || 1));
    if (c.use_item && !c.use_item.disabled && c.use_item.value) L.push(c.use_item.selectedOptions[0].dataset.name + ' −' + (c.use_n.value || 1));
    return L.join(', ') + (auto && L.length ? '.' : '');
  }

  /* ---------- «В лог», чего не хватает, главная кнопка ---------- */
  function todo(P, e, ctv) { return todoHit(P, e, ctv) || (boomed().length && f.boom_n.value === '' ? 'Впишите, сколько выпало на взрыв' : ''); }
  function thrown() { var a = $('atk-d1'), b = $('atk-d2'); return a.value !== '' && (b.value !== '' || !b.offsetParent); }          // к20 уже вписан (или встал «Знамением»), осталось нажать кнопку
  function todoHit(P, e, ctv) {
    var t = tab();
    if (!V.src) return {attack: D.mon ? 'Выберите действие' : 'Выберите, чем бить', spell: 'Выберите заклинание', item: 'Выберите предмет', feature: 'Выберите умение', common: 'Выберите действие', other: 'Выберите, что происходит'}[t];
    if (V.pick) return V.pick === 't' ? 'Выберите цель' : 'Выберите заново или то же самое';
    if (f.classList.contains('feat-direct')) return '';
    if (V.own && !(t === 'attack' ? $('own-weapon') : $('own-any')).value.trim() && !f.desc.value.trim()) return t === 'attack' ? 'Впишите, чем бьёте' : 'Впишите, что это';
    if (t === 'common') return contest() ? !ctv ? 'Выберите цель' : !f.ct_d1.value ? 'Впишите к20' : f.ct_d2 && !f.ct_d2.closest('label').hidden && !f.ct_d2.value ? 'Впишите второй к20' : '' : f.common.value === 'help' && !f.help_ally.value ? 'Выберите, кому помогаете' : f.common.value === 'ready' && !f.ready_what.value ? 'Впишите, что сделаете' : '';
    if (V.useAsk && !V.useOk) return 'Сколько зарядов потратить';
    var s = spell();
    if (s && s.id === 'counterspell') return V.cs === '' ? 'Впишите круг его заклинания' : V.cs === 'roll' ? 'Впишите к20' : '';
    if (wantT() && needT() && !P.length) return single() || t !== 'attack' && aim() !== 'area' && !V.gs ? 'Выберите цель' : 'Отметьте, кто в области';
    if (hitting()) { if (!V.res) return V.manual || !rolls() || V.multi ? 'Отметьте, попали или нет' : thrown() ? 'Нажмите «Бросить»' : 'Впишите к20'; if (V.res === 'miss') return ''; }
    if (e === 'none' && !(nums() && nums().ask) || nums() && nums().when && !P.length) return '';
    if (darts() || beams()) { var g = 0, bad = false; P.forEach(function (i) { g += V.dn[i.value] || 0; if (V.dn[i.value] && !(darts() ? $('aw-n') : f.querySelector('[data-per="' + i.value + '"]')).value) bad = true; }); return beams() && !g ? 'Отметьте, сколько попало' : g < darts() ? 'Раздайте, сколько в кого' : bad ? 'Впишите, сколько выпало' : ''; }
    if (f.amount.value === '' && !P.every(function (i) { return (f.elements['amt_' + i.value] || {}).value; })) return S.dice ? 'Впишите, сколько выпало' : 'Впишите, сколько';
    return '';
  }
  function up(t) { return t ? t.charAt(0).toUpperCase() + t.slice(1) : ''; }
  function say(P, e, ctv) {
    var td = todo(P, e, ctv), t = tab(), L = [], names = t === 'common' ? (contest() ? [ctv] : f.common.value === 'help' ? [f.help_ally.value] : []).filter(Boolean).map(nameOf) : needT() ? P.map(function (i) { return nameOf(i.value); }) : [];
    var direct = f.classList.contains('feat-direct'), dt = f.dtype.value, sub = $('action-submit'), res = '';
    if (V.src && !direct) {
      var parts = all('[name=part_n]').filter(function (i) { return i.value && !i.disabled; }), pt = 0; parts.forEach(function (i) { pt += +i.value; });
      if (hitting() && V.res) L.push({hit: 'попадание', crit: 'крит', miss: 'промах'}[V.res]);
      if (V.res !== 'miss' && e !== 'none' && t !== 'common' && P.length) {
        var w = {damage: 'урона', heal: 'хитов', temp: 'временных хитов'}[e];
        if (darts() || V.diff || V.rowsOnly) { var dl = P.map(function (i) { var a = f.elements['amt_' + i.value]; return a && a.value !== '' && a.value !== '0' ? nameOf(i.value) + ': ' + a.value : ''; }).filter(Boolean); if (dl.length) { L.push(dl.join(', ') + ' ' + w); res = L[L.length - 1]; } }
        else if (f.amount.value !== '' || pt) { L.push((+f.amount.value + pt) + ' ' + w + (e === 'damage' && dt && !pt ? ' (' + dt + ')' : '')); res = (+f.amount.value + pt) + ' ' + (e === 'damage' ? (pt ? 'урона' : dt || 'урона') : 'хитов'); }
      }
      if (!f.one_to.disabled && f.amount.value !== '' && V.res !== 'miss') L.push(nameOf(f.one_to.value) + ': ещё ' + oneAdd() + ' (' + f.dataset.sponame + ')');
      var bm = boomed(), bn = bm.length ? 'взрыв' + (f.boom_n.value === '' ? '' : ' ' + f.boom_n.value) : '';
      if (bn) L.push(bn + ' — ' + bm.map(function (i) { return nameOf(i.value); }).join(', ') + ', спасброски спросит сайт');
      if (f.ko.checked && !f.ko.disabled) L.push('оглушить, а не убить');
      if (V.gs && P.length && (!hitting() || V.res && V.res !== 'miss')) L.push(V.ask ? 'спасброски спросит сайт' : (function () { var g = P.filter(function (i) { return (f.elements['half_' + i.value] || {}).checked; }); return g.length ? 'спаслись: ' + g.map(function (i) { return nameOf(i.value); }).join(', ') : 'никто не спасся'; })());
      if (contest() && f.ct_d1.value && $('ct-tot').textContent !== '?') { L.push(f.querySelector('.ct-a-name').textContent + ' ' + $('ct-tot').textContent); res = L[L.length - 1]; }
      if (V.cs === 'yes' && spell()) L.push('заклинание прервано'); if (V.cs === 'no' && spell()) L.push('не вышло');
      if (f.elements.cond.value && t !== 'common' && P.length && V.res !== 'miss') L.push((V.gs ? 'провал — ' : '') + f.elements.cond.selectedOptions[0].textContent.toLowerCase());
    }
    var sp = V.src && !direct ? spends() : '', head = !V.src ? td : (f.desc.value || $('aw-p-src').textContent) + (names.length ? ' → ' + names.join(', ').replace(/ (\d+)(?=,|$)/g, '\u00a0$1') : '');
    text($('aw-sh'), head); text($('aw-sl'), [up(L.join(', ')), sp && 'Спишется: ' + sp].filter(Boolean).join('. '));
    if (V.force && V.force !== td) V.force = '';
    var line = $('aw-say'), html = td ? '<span class="todo">' + esc(V.force ? td + '. Или запишите так' : td) + '</span>' : '<b>' + esc(head) + '</b><span>' + esc([V.res === 'miss' ? 'промах' : res, bn, sp].filter(Boolean).join(' · ')) + '</span>';
    if (line.dataset.h !== html) { line.innerHTML = html; line.dataset.h = html; }
    var sum = $('aw-sl'); if (V.force && td) sum.innerHTML = '<span class="todo">' + esc(td) + '. Или запишите так.</span>'; else if (td && V.src) sum.innerHTML = esc(sum.textContent) + (sum.textContent ? '. ' : '') + '<span class="todo">' + esc(td) + '</span>';
    var hard = f.dataset.hard && !direct;
    text(sub.querySelector('span'), f.dataset.btn || (hard ? 'Всё равно записать' : V.force ? 'Записать так' : V.res === 'miss' && hitting() && !bn ? 'Записать промах' : rage() ? 'Войти в ярость' : 'Записать'));
    sub.classList.toggle('btn-warn', !!hard); sub.classList.toggle('is-todo', !!td && !V.force);
    sub.disabled = !V.src || !!V.pick || !!f.dataset.off;
    V.todo = td;
  }
  function rage() { var o = tab() === 'feature' && opt(); return !!o && o.value === 'Ярость'; }

  /* ---------- сброс ---------- */
  function clearNums() {
    ['aw-n', 'crit_max'].forEach(function (i) { $(i).value = ''; }); f.amount.value = ''; V.flat = false; if (f.boom_n) f.boom_n.value = '';
    all('.t-amt, [data-per]').forEach(function (i) { i.value = ''; }); all('[name^=half_]').forEach(function (i) { i.checked = false; });
    f.elements.crit.checked = f.ko.checked = false; $('atk-how').value = '';
    if (window.DamageParts && DamageParts.clear) DamageParts.clear();
    V.res = ''; V.diff = false; V.dn = {}; F.retally();
  }
  function clearExtra() {               // необязательное прежнего выбора к новому не переходит
    ['cond', 'cond_rounds', 'cond_save_ab', 'cond_save_dc', 'conc_spell', 'conc_rounds', 'slot', 'res_idx', 'use_item', 'note', 'cs_level', 'cs_d'].forEach(function (n) { if (f.elements[n]) f.elements[n].value = ''; });
    f.cond_dur.value = 'rounds'; f.cond_save_when.value = 'end'; if (f.res_n) f.res_n.value = 1; if (f.use_n) f.use_n.value = 1;
    if (f.elements.conc) f.elements.conc.checked = false;
    f.querySelector('input[name=hitmod][value=""]').checked = true; $('gs_on').checked = false; $('gs_half').value = '1'; $('gs_dc').value = D.spa.dc || '';
    ['bombard', 'overchannel'].forEach(function (i) { if ($(i)) $(i).checked = false; }); all('input[name=mm]').forEach(function (i) { i.checked = false; });
    F.setDt('');
  }
  function clearTargets() { boxes().forEach(function (i) { i.checked = false; }); $('atk-target').value = ''; }
  function clearSrc() { ['src-weapon', 'src-melee', 'src-monster', 'src-spell', 'src-item', 'src-feature', 'src-env'].forEach(function (i) { if ($(i)) $(i).value = ''; }); f.ct_target.value = ''; f.help_ally.value = ''; f.help_vs.value = ''; $('own-weapon').value = $('own-any').value = ''; f.desc.value = ''; }

  /* ---------- события ---------- */
  function onType() {                   // другая вкладка — с чистого листа
    var keep = V.keepT; fresh(); V.keepT = keep;
    clearSrc(); clearNums(); clearExtra(); if (!keep) clearTargets();
    F.econAuto(); F.showType();
    if (window.AttackBox) AttackBox.reload();
  }
  function onSrc(sel) {                 // выбрали чем (плиткой, с панели хода, из текста заклинания…)
    var P = picked(), was = V.pick, t = tab(), g = $('gs_on').checked;
    V.src = true; V.own = V.ownNext === true; V.ownNext = false; V.x = {}; V.manual = V.nf = false; V.multi = false; V.long = false; V.info = ''; V.allies = false; V.alt = 0; V.force = ''; V.gsEdit = false; V.cs = ''; V.csTouched = false; V.vs = false; V.bmFor = '';
    V.gs = g; V.ask = true; V.useOk = false;
    var n = nums(); V.rowsOnly = !!(n && (F.rays(spell()) > 1 || n.each));
    var o = opt(); V.useAsk = t === 'item' && !!o && o.dataset.spend === 'charges' && +o.dataset.left > 0; if (V.useAsk) f.use_item.value = '';
    if (t === 'attack' && V.own) V.manual = true;
    V.pick = was === 'all' && (single() || contest()) && (P.length || f.ct_target.value) ? 't' : '';
    if (!V.keepT && !(single() && t === 'attack' && P.length === 1)) clearTargets();
    if (single() && picked().length > 1) clearTargets();
    var so = $('src-feature') && F.type() === 'feature' ? $('src-feature').selectedOptions[0] : null, sm = so && so.dataset.mech ? JSON.parse(so.dataset.mech)[0] : null;
    if (sm && sm.self && !picked().length) boxes().forEach(function (i) { if (i.value === $('atk-box').dataset.actor) i.checked = true; });          // дар «на себя» (turntables/boons.py)
    if (V.keepT && !single()) V.keepT = false;
    if (single() && picked().length === 1) aimAt(picked()[0].value);
    if (window.AttackBox) AttackBox.reload();
  }
  function aimAt(k) { var a = $('atk-target'); if (a.value !== k) a.value = k; }
  function onTarget(i) {
    if (single()) {
      if (!i.checked) i.checked = true;                 // повторное нажатие на выбранную цель — просто «готово»
      boxes().forEach(function (x) { if (x !== i) x.checked = false; });
      var same = $('atk-target').value === i.value; V.pick = ''; V.keepT = false;
      if (!same) { clearNums(); aimAt(i.value); if (window.AttackBox && hitting()) AttackBox.reload(); }
    } else {
      if (!i.checked) { delete V.dn[i.value]; }
      if (hitting()) { var p = picked()[0]; aimAt(p ? p.value : ''); }
      V.pick = '';
    }
  }
  function setRes(v, by) {              // «Попал / Крит / Промах» руками или итог броска
    V.res = v; $('atk-how').value = by === 'man' && v === 'miss' ? 'miss' : '';
    if (by === 'man') { F.setRadio('effect', v === 'miss' ? 'none' : 'damage'); f.elements.crit.checked = v === 'crit'; }
    if (window.DamageParts) {
      DamageParts.drop('wpn');
      if (v && v !== 'miss' && info && info.nums && tab() === 'attack') info.nums.extra.forEach(function (x) { DamageParts.add(x.dt, v === 'crit' && CRIT === 'dice' ? twice(x.dice) : x.dice, 'wpn'); });
      DamageParts.crit();
    }
  }
  var ACT = {
    pick: function (v) { V.pick = V.pick === v ? '' : v; if (v === 'all' && !(single() || contest())) V.pick = 'src'; V.info = ''; },
    allies: function () { V.allies = true; }, multi: function () { V.multi = true; V.pick = ''; if (hitting()) { V.manual = true; V.res = ''; if (window.AttackBox) AttackBox.clear(); } },
    slot: function (v) { $('slot').value = v; F.fire($('slot')); }, use: function (v) { V.useOk = true; f.use_item.value = +v ? opt().value : ''; f.use_n.value = Math.max(1, +v); F.warnSoon(200); },
    chip: function (v) { var p = v.split('|'), s = f.elements[p[0]]; s.value = p[1]; if (p[0] === 'help_vs') V.vs = true; if (p[0] === 'ct_target') V.pick = ''; F.fire(s); },
    alt: function (v) { V.alt = +v; $('aw-n').value = ''; amount(); },
    manual: function () { V.manual = !V.manual; V.res = ''; setRes('', 'man'); if (V.manual && window.AttackBox) AttackBox.clear(); },
    man: function (v) { setRes(v, 'man'); },
    diff: function () { V.diff = !V.diff; all('.t-amt').forEach(function (i) { i.value = ''; }); },
    dart: function (v) { var i = v.lastIndexOf(':'), k = v.slice(0, i); V.dn[k] = Math.max(0, (V.dn[k] || 0) + +v.slice(i + 1)); f.querySelector('[data-per="' + k + '"]').value = ''; },
    one: function (v) { f.one_to.value = v; if (window.DamageParts) DamageParts.crit(); },
    boomall: function () { V.bmAll = true; },
    gsedit: function () { V.gsEdit = !V.gsEdit; },
    more: function () { V.more = !V.more; },
    add: function (v) {
      V.more = false; if (v === 'part') return;
      V.x[v] = 'open';
      if (v === 'eff') { if (effect() === 'none') F.setRadio('effect', 'damage'); }
      if (v === 'gs') { V.gs = true; V.ask = true; V.gsEdit = true; }
      if (v === 'crit') { f.elements.crit.checked = true; if (window.DamageParts) DamageParts.crit(); }
      if (v === 'conc') { f.elements.conc.checked = true; if (!f.conc_spell.value) f.conc_spell.value = f.desc.value.replace(/^Удар: /, ''); }
    },
    open: function (v) { V.x[v] = 'open'; },
    rm: function (v) {
      var x = f.querySelector('.aw-x[data-x=' + v + ']');
      all('select, input:not([type=hidden]):not([type=radio])', x).filter(function (i) { return !i.closest('.nt'); }).forEach(function (i) { if (i.type === 'checkbox') i.checked = false; else if (i.name === 'res_n' || i.name === 'use_n') i.value = 1; else if (i.name === 'desc') return; else if (i.tagName === 'SELECT') i.selectedIndex = 0; else i.value = ''; });
      if (v === 'def') f.querySelector('input[name=hitmod][value=""]').checked = true;
      F.fire(all('select, input', x).filter(function (i) { return !i.closest('.nt'); })[0]);          // ячейка заклинания выбрана кнопками выше: она остаётся
      delete V.x[v];                          // после события: на смену поля раздел раскрывается сам
    },
    long: function () { V.long = !V.long; },
    totog: function () {
      var k = isTog(); f.querySelector('input[name=type][value=attack]').checked = true; F.fire(f.querySelector('input[name=type][value=attack]'));
      if (window.AttackBox) AttackBox.want(k);
    },
    info: function (v) { about(v); }
  };
  f.addEventListener('click', function (e) {
    var t = e.target.closest('[data-sel], [data-melee], [data-cover], [data-a]'); if (!t || t.disabled || !f.contains(t)) return;
    if (t.dataset.sel) {
      var s = $(t.dataset.sel); V.ownNext = t.dataset.v === '';
      if (V.src && isOn(t) && !V.ownNext) { V.pick = V.pick === 'all' ? 't' : ''; if (V.pick && !single() && !contest()) V.pick = ''; sync(); return; }        // то же самое — просто закрыть список
      if (V.ownNext && $('src-monster')) $('src-monster').value = '';
      if (tab() === 'attack' && F.type() !== 'attack') { f.querySelector('input[name=type][value=attack]').checked = true; F.showType(); }
      clearNums(); clearExtra(); f.desc.value = ''; if (!V.ownNext) $('own-weapon').value = $('own-any').value = '';
      s.value = t.dataset.v; F.fire(s);
      if (V.own) { var i = tab() === 'attack' ? $('own-weapon') : $('own-any'); i.focus(); }
      return;
    }
    if (t.dataset.melee) { $('src-melee').value = t.dataset.melee; V.keep = true; F.fire($('src-melee')); return; }
    if (t.dataset.cover) { $('atk-cover').value = t.dataset.cover; all('[data-cover]').forEach(function (b) { b.setAttribute('aria-checked', String(b === t)); }); if (window.AttackBox) AttackBox.clear(); sync(); return; }
    ACT[t.dataset.a](t.dataset.v);
    sync();
    if (t.dataset.a === 'add') { var x = f.querySelector('.aw-x[data-x="' + t.dataset.v + '"]:not([hidden]) .aw-xb :is(.ps-btn, input)'); if (x) x.focus({preventScroll: true}); }
    if (t.dataset.a === 'pick') { var l = f.querySelector(V.pick === 't' ? '#targets-fs' : '.aw-list:not(.nt)'); if (l) l.scrollIntoView({block: 'nearest'}); }
  });
  var melee1 = false;
  f.addEventListener('change', function (e) {
    var el = e.target, id = el.id;
    if (el.name === 'type') onType();
    else if (/^src-(weapon|monster|spell|item|feature|common|env)$/.test(id)) onSrc(el);
    else if (id === 'src-melee') { if (!V.src) onSrc(el); clearNums(); if (window.AttackBox) AttackBox.reload(); }
    else if (el.name === 'target') onTarget(el);
    else if (id === 'atk-target') { boxes().forEach(function (i) { i.checked = i.value === el.value; }); V.res = ''; }
    else if (el.name === 'effect') { $('aw-n').value = ''; f.amount.value = ''; V.flat = false; if (el.value === 'none') V.x.eff = V.x.eff; }
    else if (el.name === 'gs_how') V.ask = el.value === '1';
    else if (el.name === 'mech_key' || el.name === 'mech_opt') V.gs = $('gs_on').checked;
    else if (id === 'slot' || id === 'cast_way') { V.dn = {}; if (nums()) V.rowsOnly = F.rays(spell()) > 1 || !!nums().each; all('[data-per]').forEach(function (i) { i.value = ''; }); if (rolls() && window.AttackBox) AttackBox.reload(); }
    else if (id === 'cond_save_ab' || el.name === 'cond_save_ab') { if (el.value && !f.cond_save_dc.value) f.cond_save_dc.value = $('gs_dc').value; }
    else if (el.name === 'mm' && el.value === 'twinned' && el.checked) V.multi = true;
    var xb = el.closest('.aw-x'); if (xb && !V.x[xb.dataset.x] && !(id === 'slot' && tab() === 'spell')) V.x[xb.dataset.x] = 'open';          // ячейку выбирают кнопками выше, «Трату» ради неё не раскрывать
    V.force = ''; sync();
  });
  f.addEventListener('input', function (e) {
    var el = e.target;
    if (el.tagName === 'SELECT' || el.type === 'radio' || el.type === 'checkbox') return;          // у них следом придёт change — там и разберёмся
    if (el.name === 'amount') { if (!busy) { $('aw-n').value = el.value === '' ? '' : Math.max(0, +el.value - S.mod); sync(); } return; }
    if (el.name === 'cs_level') V.csTouched = true;
    if (el.dataset.find !== undefined) { find(el); return; }
    if ((el.id === 'atk-d1' || el.id === 'atk-d2') && V.res) { if (window.AttackBox) AttackBox.clear(); }
    V.force = ''; sync();
  });
  function find(inp) {                  // поиск по плиткам: пустые группы уходят, свёрнутый список раскрывается
    var q = inp.value.trim().toLowerCase(), list = inp.closest('.aw-list'), any = false;
    all('[data-sel]', list).forEach(function (b) { if (b.dataset.v === '') return; var y = !q || b.textContent.toLowerCase().indexOf(q) >= 0; b.classList.toggle('nt', !y); any = any || y; });
    all('.aw-lv', list).forEach(function (g) { g.classList.toggle('nt', !g.querySelector('[data-sel]:not(.nt)')); });
    all('details', list).forEach(function (d) { d.open = !!q || d.dataset.o === '1'; });
    list.querySelector('.aw-none').hidden = any;
  }
  // стрелки ходят внутри «одно из нескольких», как у обычных переключателей
  f.addEventListener('keydown', function (e) {
    var b = e.target.closest && e.target.closest('button[role=radio]'); if (!b || !/^Arrow/.test(e.key)) return;
    var L = all('button[role=radio]', b.closest('[role=radiogroup]')).filter(function (x) { return !x.disabled && x.offsetParent; }), i = L.indexOf(b), n = L[(i + (/Right|Down/.test(e.key) ? 1 : L.length - 1)) % L.length];
    e.preventDefault(); if (n) { n.focus(); if (!b.dataset.sel) n.click(); }
  });
  /* итог броска — от attack.js */
  document.addEventListener('atk-info', function (e) {
    info = e.detail; V.alt = 0;
    if (info && $('atk-cover')) { var c = String(info.cover || 0), b = f.querySelector('[data-cover="' + c + '"]') || f.querySelector('[data-cover="0"]'); $('atk-cover').value = b.dataset.cover; all('[data-cover]').forEach(function (x) { x.setAttribute('aria-checked', String(x === b)); }); }
    sync();
  });
  document.addEventListener('atk-fail', function () { V.manual = V.nf = true; sync(); });          // сайту нечем посчитать бросок — остаётся отметить
  document.addEventListener('atk-outcome', function (e) { var v = e.detail; if (V.res === v) { sync(); return; } if (v === '' || v === 'miss') { $('aw-n').value = ''; f.amount.value = ''; } setRes(v, 'roll'); sync(); });
  document.addEventListener('damage-parts', function () { sync(); });
  document.addEventListener('action-repeat', function (e) {
    var L = e.detail, keys = [].concat(L.target || []);
    V.src = true; V.pick = ''; V.own = !L.src_sel && L.type !== 'common'; V.gs = $('gs_on').checked; V.useAsk = false; if (V.own && L.type === 'attack') V.manual = true;
    boxes().forEach(function (i) { i.checked = keys.indexOf(i.value) >= 0; });
    if (!single() || keys.length > 1) { V.multi = keys.length > 1; } else if (keys[0]) aimAt(keys[0]);
    ['cond', 'conc', 'res'].forEach(function (k) { delete V.x[k]; });
    if (effect() !== 'none' && !hitting()) V.x.eff = tab() === 'feature' || tab() === 'item' && !(kindItem() || {}).kind ? 'open' : V.x.eff;
    if (window.AttackBox && hitting()) AttackBox.reload();
    sync();
    var a = f.querySelector('#atk-d1:not(:disabled)'); a = a && a.offsetParent ? a : $('aw-n'); if (a.offsetParent) a.focus({preventScroll: true});
  });

  /* ---------- «?»: коротко сразу, полный текст правил — по кнопке ---------- */
  var KNOW = {};
  function about(v) {
    var own = f.querySelector('.aw-info[data-info="' + (v === 'rule' ? 'spell' : v) + '"]'), togs = !own || v === 'tog', box = togs ? f.querySelector('.aw-info[data-info=tog]') : own, key = v === 'spell' ? 'spell:' + (F.curSpell() || {}).id : v === 'rule' ? 'rule:' + $('src-common').value : v;
    var closing = !box.hidden && box.dataset.key === key;
    all('.aw-info').forEach(function (b) { b.hidden = true; }); all('.aw-q').forEach(function (b) { b.setAttribute('aria-expanded', 'false'); });
    if (closing) return;
    if (v === 'rule') { box = f.querySelector('.aw-info[data-info=spell]'); KNOW[key = 'rule:' + $('src-common').value] = {name: $('src-common').selectedOptions[0].textContent, short: '', full: $('common-rule').textContent, meta: ''}; }
    box.dataset.key = key; box.hidden = false; all('.aw-q[data-v="' + v + '"]').forEach(function (b) { b.setAttribute('aria-expanded', 'true'); });
    if (own && v !== 'spell' && v !== 'rule') return;
    var paint = function (j, long) {
      var full = long || !j.short, two = j.short && j.full && j.full !== j.short;
      box.innerHTML = '<b>' + esc(j.name) + '</b><button type="button" class="aw-rm" data-a="info" data-v="' + v + '" aria-label="Закрыть">' + ic('u-close') + '</button>' + (j.meta ? '<p class="m">' + esc(j.meta) + '</p>' : '') + '<p>' + esc(full ? j.full : j.short) + '</p>';
      if (two) { var b = document.createElement('button'); b.type = 'button'; b.className = 'linkbtn'; b.textContent = long ? 'Коротко' : 'Полный текст'; b.onclick = function () { paint(j, !long); }; box.appendChild(b); }
    };
    if (KNOW[key]) { paint(KNOW[key]); return; }
    box.innerHTML = '<p class="m">Открываю…</p>';
    fetch(f.dataset.about + '?actor=' + encodeURIComponent(f.actor.value) + '&kind=' + (v === 'spell' ? 'spell' : 'tog') + '&id=' + encodeURIComponent(v === 'spell' ? (F.curSpell() || {}).id : v), {credentials: 'same-origin'})
      .then(function (r) { return r.json(); }).then(function (j) { KNOW[key] = j; if (box.dataset.key === key) paint(j); }).catch(function () { box.innerHTML = '<p>Не удалось открыть: нет связи.</p>'; });
  }

  /* ---------- «Записать»: не хватает — сказать чего; нажали второй раз — записать как есть ---------- */
  f.addEventListener('submit', function (e) {
    if (e.submitter && e.submitter.hasAttribute('formaction') || e.defaultPrevented || f.classList.contains('feat-direct')) return;
    if (V.todo && V.force !== V.todo) {
      e.preventDefault(); V.force = V.todo; sync();
      var w = /Бросить/.test(V.todo) ? $('atk-go') : /к20/.test(V.todo) ? f.querySelector('#atk-d1, #cs-chk:not([hidden]) input') : /на взрыв/.test(V.todo) ? f.boom_n : /сколько/i.test(V.todo) ? $('aw-n') : null; if (contest() && /к20/.test(V.todo)) w = f.ct_d1.value ? f.ct_d2 : f.ct_d1;
      if (w && w.offsetParent) w.focus(); else { var b = f.querySelector('#targets-fs:not(.nt), #atk-man:not([hidden]), #aw-common:not(.nt)'); if (b) b.scrollIntoView({block: 'nearest'}); }
      return;
    }
    // спасся, а урона при успехе нет — цель не получает ничего, и состояние тоже
    all('input[name=saved]').forEach(function (i) { i.remove(); });
    if (V.gs && !V.ask) picked().forEach(function (i) { var h = f.elements['half_' + i.value]; if (h && h.checked && !$('gs_half').value) { h.checked = false; var x = document.createElement('input'); x.type = 'hidden'; x.name = 'saved'; x.value = i.value; f.appendChild(x); } else if (h && h.checked) { var y = document.createElement('input'); y.type = 'hidden'; y.name = 'saved'; y.value = i.value; f.appendChild(y); } });
  }, true);

  /* ---------- подсказки поля: расстояние, укрытие, причины — у целей с фишкой на том же поле ---------- */
  if (D.aimUrl) fetch(D.aimUrl + '?actor=' + encodeURIComponent(f.actor.value), {credentials: 'same-origin', cache: 'no-store'})
    .then(function (r) { return r.json(); }).then(function (j) {
      if (!j || !j.hints) return;
      boxes().forEach(function (i) { var t = j.hints[i.value], l = i.closest('label'); if (!t) return; var s = document.createElement('small'); s.className = 'field-hint'; s.textContent = t; l.appendChild(s); });
    }).catch(function () {});

  /* ---------- открыли с уже известным: область с поля, панель хода, следующая атака, удар вслед ---------- */
  window.ActionWin = {sync: sync, state: function () { return V; }};
  (function () {
    var q = new URLSearchParams(location.search), keys = (q.get('t') || '').split(',').filter(Boolean), ty = q.get('ty'), pick = window.actSrcFind(q.get('pick')), ec = q.get('econ'), dq = q.get('desc');
    if (ty === 'heal') ty = 'other';
    var r = ty && f.querySelector('input[name=type][value="' + ty + '"]');
    if (r && !r.checked) { r.checked = true; F.fire(r); }
    if (keys.length) { V.keepT = true; boxes().forEach(function (i) { if (keys.indexOf(i.value) >= 0) i.checked = true; }); $('atk-target').value = keys.length === 1 ? keys[0] : ''; if (ty === 'common' && keys.length === 1) f.ct_target.value = keys[0]; }
    if (pick) {
      if (/^src-(monster|weapon)$/.test(pick[0].id) && F.type() === 'feature') { f.querySelector('input[name=type][value=attack]').checked = true; F.showType(); }
      pick[0].value = pick[1]; F.fire(pick[0]);
    } else if (dq && F.type() !== 'common') {        // действие логова, легендарное действие без строки атаки — своими словами
      V.src = V.own = true; if (F.type() === 'attack') { $('own-weapon').value = dq; V.manual = true; } else $('own-any').value = dq;
    }
    if (dq) f.desc.value = dq;
    var er = ec && f.querySelector('input[name=econ][value="' + ec + '"]'); if (er) er.checked = true;          // панель «Мой ход»: чем тратится — уже выбрано
    sync();
    f.classList.add('is-ready');
  })();
})();
