/* Окно «Действие», поля формы (templates/action.html): что заполняется само, когда выбрали чем, — подпись, вид урона, ячейка,
   концентрация, спасбросок, числа заклинания, умения подклассов, состязания, предупреждения по правилам, «Как в прошлый раз».
   Источник правды — сами поля; что из них показать, решает static/action-win.js. Данные страницы — window.AWD. */
(function () {
  'use strict';
  var f = document.getElementById('action-form'); if (!f || !window.AWD) return;
  var D = window.AWD, SP = D.SP, OFF_TURN = D.off, CHAIN = D.chain, spells = {};
  SP.forEach(function (s) { spells[s.id] = s; });
  var $ = function (id) { return document.getElementById(id); };
  var esc = function (s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]; }); };
  function fire(el) { if (el) el.dispatchEvent(new Event('change', {bubbles: true})); }
  function type() { return f.querySelector('input[name=type]:checked').value; }
  // чем тратится ход, поставил сайт (setRadio) или человек: своё решение человека сайт не меняет
  var econByHand = false;
  function setRadio(name, v) {
    if (name === 'econ' && econByHand) return;
    if (CHAIN && name === 'econ' && v === 'action') v = 'attack';
    if (OFF_TURN && name === 'econ' && (v === 'action' || v === 'bonus')) v = 'reaction';
    var el = f.querySelector('input[name=' + name + '][value="' + v + '"]'); if (el) el.checked = true;
  }
  f.addEventListener('change', function (e) { if (e.target.name === 'econ' && e.isTrusted) econByHand = true; }, true);
  // вид урона: у чудовища и своей вещи он бывает не из списка («колющий и огонь») — тогда добавляется в список
  function setDt(v) {
    var s = f.elements.dtype; v = String(v || '').trim();
    if (v && !Array.prototype.some.call(s.options, function (o) { return o.value === v; })) { var o = document.createElement('option'); o.value = o.textContent = v; s.appendChild(o); }
    s.value = v;
  }
  /* ---------- вид действия: у каждого — только свои поля; чужие не отправляются ---------- */
  function showType() {
    var t = type();
    f.dataset.t = t;
    f.querySelectorAll('[data-show]').forEach(function (b) {
      var on = b.dataset.show.split(' ').indexOf(t) >= 0;
      b.classList.toggle('nt', !on);
      b.querySelectorAll('input, select').forEach(function (i) { i.disabled = !on; });
    });
    // общие действия хитов не меняют, а у «Помощи» и состязаний цель выбирается в своём поле: раздел им не нужен
    $('targets-fs').disabled = $('eff-fs').disabled = $('amount-fs').disabled = t === 'common';
    critFlag();
    setRadio('effect', t === 'attack' || t === 'spell' ? 'damage' : 'none');
  }
  // «критический удар» у заклинания — только когда в нём есть бросок атаки (turntables/spell_numbers.py can_crit)
  function critFlag() {
    var c = f.elements.crit, s = type() === 'spell' ? curSpell() : null, off = !!s && s.crit === false;
    c.disabled = off || type() === 'item' || type() === 'common';
    if (c.disabled) c.checked = false;
  }
  function curSpell() { return spells[($('src-spell') || {}).value]; }

  /* ---------- источник: какой список сейчас главный ---------- */
  var strike = $('src-weapon'), monSel = $('src-monster'), melee = $('src-melee'), unarmed = $('unarmed-opt'), own = $('own-weapon');
  function srcSelect() {
    var t = type(), ids = {attack: ['src-weapon', 'src-monster'], spell: ['src-spell'], item: ['src-item'], feature: ['src-monster', 'src-weapon', 'src-feature'], common: ['src-common'], other: ['src-env']}[t];
    for (var i = 0; i < ids.length; i++) {
      var s = $(ids[i]); if (!s || !s.value) continue;
      if (t === 'feature' && ids[i] !== 'src-feature' && !(s.selectedOptions[0] && s.selectedOptions[0].dataset.save || s.selectedOptions[0].dataset.text)) continue;      // удар — не умение
      return s;
    }
    return null;
  }
  // выбранный пункт списка → «src-weapon=3»; у «— без оружия —» адрес выбранного приёма в data-src («src-melee=punch»)
  function srcOf(s) { var o = s.selectedOptions[0]; return (o && o.dataset.src) || s.id + '=' + s.value; }
  window.actSrcNow = function () { var s = srcSelect(); return s ? srcOf(s) : ''; };
  // обратно: «src-melee=punch» → [список, значение пункта] — для «Как в прошлый раз» и выбора с панели хода
  window.actSrcFind = function (v) {
    var p = String(v || '').split('='), sel = $(p[0]), val = p.slice(1).join('=');
    return val && sel && sel.tagName === 'SELECT' && Array.prototype.some.call(sel.options, function (o) { return o.value === val; }) ? [sel, val] : null;
  };

  function contagionDoes() {          // «Заражение»: что делает выбранная болезнь
    var s = $('contagion'), t = $('contagion-does'); if (!s || !t) return;
    t.hidden = s.disabled; t.textContent = s.selectedOptions[0] ? s.selectedOptions[0].dataset.does + '.' : ''; t.textContent = t.textContent.charAt(0).toUpperCase() + t.textContent.slice(1);
  }
  // «Наложение рук»: тот же запас снимает болезнь или яд, 5 хитов за одно (turntables/cures.py)
  function laySync(el) {
    var ri = $('res_idx'), box = $('lay-field'); if (!ri || !box) return;
    var op = ri.selectedOptions[0], on = !ri.disabled && !!op && op.dataset.key === 'lay_on_hands', sel = box.querySelector('select');
    box.hidden = !on; sel.disabled = !on;
    if (el === sel || el === ri) {
      if (on && sel.value) { if (+f.res_n.value < 5) f.res_n.value = 5; setRadio('effect', 'none'); }
      else if (el === sel) setRadio('effect', 'heal');
    }
  }
  // «Возрождение», «Оживление», «Воскрешение»: среди целей появляются павшие герои (app.py RAISE_SPELLS)
  function raiseTargets() {
    var box = $('raise-targets'), sp = $('src-spell'); if (!box) return;
    var on = !!sp && type() === 'spell' && D.raise.indexOf(sp.value) >= 0;
    if (on && box.hidden) setTimeout(function () { setRadio('effect', 'none'); AW(); }, 0);     // воскрешению хиты не нужны: эффект «Без хитов»
    box.hidden = !on;
    if (!on) box.querySelectorAll('input[name=target]').forEach(function (i) { i.checked = false; });
  }
  function AW() { if (window.ActionWin) window.ActionWin.sync(); }

  // заклинания, которые сайт применяет сам (turntables/spell_effects.py): что он сделает, нужные поля, эффект
  function autoSpell() {
    var sp = $('src-spell'), h = $('spell-auto-hint'), box = $('spell-extra'); if (!h || !box || !sp) return;
    var on = type() === 'spell', a = on ? D.auto[sp.value] : null, s = on ? spells[sp.value] : null;
    h.hidden = !a; h.textContent = '';
    function say(t) { h.innerHTML = window.ic('u-feature') + '<span></span>'; h.lastChild.textContent = t; h.hidden = false; }
    if (a) say('Сайт сделает сам: ' + a.text);
    var rf = $('restore-field'), rs = $('restore'), pf = $('pe-field'), cg = $('contagion-field');
    rs.innerHTML = '';
    ((a && a.restore) || []).forEach(function (o) { var op = document.createElement('option'); op.value = o[0]; op.textContent = o[1]; rs.appendChild(op); });
    rf.hidden = !(a && a.restore); rs.disabled = rf.hidden;
    pf.hidden = !(a && a.energy); $('pe_dt').disabled = pf.hidden;
    cg.hidden = !(a && a.ills); $('contagion').disabled = cg.hidden; contagionDoes();
    box.hidden = rf.hidden && pf.hidden && cg.hidden;
    if (window.DamageParts) { DamageParts.drop('own-part'); if (a && a.part) DamageParts.add(a.part.dt, a.part.dice, 'own-part'); }    // второй вид урона своего заклинания
    var again = !!(s && s.conc && D.conc && s.name.toLowerCase() === D.conc);      // повтор под своей концентрацией — без ячейки
    f.dataset.again = again ? '1' : '';
    if (a || again) setTimeout(function () {
      if (a) { setRadio('effect', a.effect); if (a.amount && !f.amount.value) setAmount(a.amount); }
      if (again) {
        var slot = $('slot'), cc = $('conc');
        if (slot) slot.value = '';
        if (cc) cc.checked = false;
        if (sp.value === 'aura-of-vitality') setRadio('econ', 'bonus');
        say((a ? 'Сайт сделает сам: ' + a.text + ' ' : '') + 'Вы уже концентрируетесь на «' + s.name + '»: повтор без ячейки и без новой концентрации.');
      }
      AW();
    }, 0);
  }
  function setAmount(v) { f.amount.value = v; f.amount.dispatchEvent(new Event('input', {bubbles: true})); }

  /* Действие со спасброском («Дыхание», «Ужасающее присутствие», оружие дыхания героя): вид записи — «Умение», спасбросок
     с характеристикой, Сл и «половиной при успехе», вид урона, состояние с повторным спасброском и сроком — из текста
     (combat_rules.parse_monster_save). Урон бросается за столом. */
  var monFilled = false;
  function monSet(name, v) { var el = f.elements[name]; if (el && !(el instanceof RadioNodeList)) el.value = v; }
  function monsterSave(s, plain) {
    var ty = type();
    if (monFilled) {                       // прежняя подстановка не переходит на другое действие
      ['cond', 'cond_save_ab', 'cond_save_dc', 'cond_rounds'].forEach(function (n) { monSet(n, ''); });
      $('gs_on').checked = false;
      if (window.DamageParts) DamageParts.drop('mon-part');
      monFilled = false;
    }
    var want = s || plain ? 'feature' : ty === 'feature' && ((monSel && monSel.value) || strike.value) ? 'attack' : '';
    if (want && want !== ty) { f.querySelector('input[name=type][value="' + want + '"]').checked = true; showType(); }
    if (!s) return;
    monFilled = true;
    $('gs_on').checked = true; $('gs_ab').value = s.ab; $('gs_dc').value = s.dc; $('gs_half').value = s.half ? '1' : '';
    if (s.dmg) {
      setRadio('effect', 'damage'); setDt(s.dtype);
      (s.extra || []).forEach(function (x) { if (window.DamageParts) DamageParts.add(x.dtype, x.dice, 'mon-part'); });
    } else setRadio('effect', 'none');
    if (s.cond) {
      monSet('cond', s.cond);
      if (s.repeat) { monSet('cond_save_ab', s.ab); monSet('cond_save_dc', s.dc); monSet('cond_save_when', s.when || 'end'); }
      var dur = f.elements.cond_dur;
      dur.value = s.dur && Array.prototype.some.call(dur.options, function (o) { return o.value === s.dur; }) ? s.dur : 'rounds';
      if (s.rounds) monSet('cond_rounds', s.rounds);
    }
  }
  function saveOf(sel) { var o = sel && sel.value && sel.selectedOptions[0]; return o && o.dataset.save ? JSON.parse(o.dataset.save) : null; }

  /* «Чем»: «Своё» — рядом поле названия, оно уходит в лог («Удар: ножка стула»); «Без оружия» — рядом приёмы. Что вписал прошлый
     выбор (подпись, вид урона), снимается при смене выбора; подпись, поправленную руками, не трогаем.
     Оружие и действие существа — одно или другое: выбор в одном сбрасывает другое. */
  var ownAuto = '', srcAuto = null;
  function ownPrefix() { return OFF_TURN ? 'Атака по возможности: ' : 'Удар: '; }
  function meleeOn(on) {                    // «Приём» живёт, только пока выбрано «Без оружия»; иначе пуст — и не попадает в форму
    if (!on) { if (melee.value) melee.value = ''; delete unarmed.dataset.src; return; }
    if (!melee.value) melee.value = melee.options[1].value;
    unarmed.dataset.src = 'src-melee=' + melee.value;
  }
  function meleeFill() {                    // приём: дробящий, если вид урона не выбран руками
    var blunt = !f.dtype.value;
    f.desc.value = melee.selectedOptions[0].dataset.name; if (blunt) setDt('дробящий'); setRadio('effect', 'damage'); setRadio('econ', 'action');
    srcAuto = {desc: f.desc.value, dtype: blunt ? f.dtype.value : ''};
  }
  function monOff() { if (monSel && monSel.value) { monSel.value = ''; monsterSave(null); } }
  function ownDesc() {
    if ((f.desc.value && f.desc.value !== ownAuto) || type() !== 'attack') return;
    var n = own.value.trim();
    f.desc.value = ownAuto = n ? (D.mon ? '' : ownPrefix()) + n : '';
  }
  function dropAuto() {
    if (srcAuto && f.desc.value === srcAuto.desc) f.desc.value = '';
    if (srcAuto && srcAuto.dtype && f.dtype.value === srcAuto.dtype) setDt('');
    srcAuto = null;
  }
  own.addEventListener('input', ownDesc);
  [own, $('own-any')].forEach(function (i) { i.addEventListener('keydown', function (e) { if (e.key === 'Enter') { e.preventDefault(); i.blur(); } }); });     // Enter — не «Записать» недописанное
  $('own-any').addEventListener('input', function () { f.desc.value = this.value; });

  f.addEventListener('change', function (e) {
    var el = e.target, o = el.tagName === 'SELECT' && el.selectedOptions[0];
    if (/^src-/.test(el.id)) { econByHand = false; f.elements.crit.checked = false; }
    if (el.name === 'type') showType();
    if (el.id === 'src-spell' || el.name === 'type') { autoSpell(); raiseTargets(); }
    if (el.id === 'src-weapon') {
      dropAuto();
      if (o.value) monOff();
      meleeOn(o.value === 'unarmed');
      monsterSave(saveOf(el));
      if (o.value === 'unarmed') meleeFill();
      else if (o.value) {
        f.desc.value = (saveOf(el) ? '' : ownPrefix()) + o.dataset.name; setDt(o.dataset.dtype); setRadio('econ', o.dataset.econ || 'action');
        srcAuto = {desc: f.desc.value, dtype: f.dtype.value};
      } else ownDesc();
    }
    if (el.id === 'src-melee' && el.value) {        // другой приём — или приём пришёл из «Как в прошлый раз» и с панели хода
      dropAuto();
      if (strike.value !== 'unarmed') { strike.value = 'unarmed'; monOff(); monsterSave(null); }
      meleeOn(true); meleeFill();
    }
    if (el.id === 'src-env' && o.value) { f.desc.value = o.dataset.name; setDt(o.dataset.dtype); setRadio('effect', 'damage'); setRadio('econ', 'free'); }
    if (el.id === 'src-monster') {
      dropAuto();
      if (o.value && strike.value) { strike.value = ''; meleeOn(false); }          // бьёт действие существа, а не выбранное в «Чем»
      monsterSave(saveOf(el), !!(o.value && o.dataset.text));          // «Телепортация», «Обнаружение»: бросать нечего
      if (o.value) {
        if (o.dataset.text) setRadio('effect', 'none');
        f.desc.value = o.dataset.name.replace(/^(легендарное|реакция|бонусное): /, ''); if (o.dataset.dtype && !o.dataset.save) setDt(o.dataset.dtype); setRadio('econ', o.dataset.econ);
        srcAuto = {desc: f.desc.value, dtype: f.dtype.value};
      } else ownDesc();
    }
    if (el.id === 'src-spell') {
      var s = spells[el.value];
      setDt('');
      if (s) {
        f.desc.value = s.name + (s.ritual_only ? ' (ритуал из книги)' : '');
        setRadio('econ', timeEcon(s));
        fillWays(s);
        var conc = $('conc');
        if (conc) { conc.checked = !!s.conc; $('conc_spell').value = s.conc ? s.name : ''; $('conc_rounds').value = s.conc && s.rounds ? s.rounds : ''; }
      } else { f.desc.value = $('own-any').value; if ($('cast_way')) { $('cast_way').innerHTML = ''; $('cast-way-field').hidden = true; } if ($('slot')) $('slot').value = ''; if ($('conc')) $('conc').checked = false; }
    }
    if (el.id === 'src-feature') {
      var d = o.dataset.desc || '', cf = $('conc'), ri = $('res_idx');
      f.desc.value = o.value || $('own-any').value;
      if (cf) { cf.checked = false; f.conc_spell.value = f.conc_rounds.value = ''; }
      if (ri) ri.value = '';
      if (o.value) {
        setRadio('econ', /бонусн\S* действи/i.test(d) ? 'bonus' : /реакци/i.test(d) ? 'reaction' : 'action');
        var mj = o.dataset.mech ? JSON.parse(o.dataset.mech) : null;
        if (ri && !(mj && mj.some(function (m) { return m.res; }))) Array.prototype.forEach.call(ri.options, function (op) { if (op.value && op.text.toLowerCase().indexOf(o.value.toLowerCase()) === 0) ri.value = op.value; });
        if (o.dataset.tog) setRadio('econ', 'free');           // включается в броске атаки: сама запись хода не тратит
        if (mj && mj[0].econ) setRadio('econ', mj[0].econ === 'free' ? 'free' : mj[0].econ);
        if (cf && /концентрац/i.test(d)) { cf.checked = true; f.conc_spell.value = o.value; }
      }
    }
    if (el.id === 'src-item') {
      var ui = $('use_item'), keep = o.dataset.spend === 'keep';
      f.desc.value = o.dataset.name || $('own-any').value;
      if (ui) ui.value = keep ? '' : o.value;       // верёвка, доспех, инструменты остаются; зелье уходит, у жезла тратятся заряды
      if (f.use_n) f.use_n.value = 1;
      itemUse(o.value ? JSON.parse(o.dataset.use) : null);
      if (o.value) setRadio('econ', o.dataset.econ);
    }
    laySync(el);
    if (el.id === 'contagion') contagionDoes();
    if (el.id === 'cast_way') {
      var ws = curSpell(), was = f.dataset.wayEcon;
      applyWay(ws);
      if (was && !f.dataset.wayEcon) setRadio('econ', timeEcon(ws));          // ушли со способа, который тратил своё
    }
    if (el.id === 'src-common' || el.name === 'type') commonPick();
    if (el.id === 'ct_target' || el.id === 'dis_src' || el.id === 'dis_bonus' || el.id === 'dis_thrown') contestInfo();
    if (el.id === 'dis_hold') disHold();
    if (el.name === 'ct_r') disMode();
    if (el.id === 'src-spell' || el.id === 'slot' || el.id === 'cast_way') applyNums(curSpell());
    if (el.id === 'src-spell' || el.id === 'src-feature' || el.name === 'type') updateAcEffect();
    if (el.id === 'src-feature' || el.name === 'type' || el.closest('.feat-do')) featDirect();
    if (el.id === 'src-feature' || el.name === 'type' || el.name === 'mech_key' || el.name === 'mech_opt') featMech(el.name === 'mech_key' || el.name === 'mech_opt');
    if (el.classList.contains('conc-pick') && el.value) $('conc').checked = true;
  });
  // что делает вещь (turntables/action_win.py item_use): вид эффекта, вид урона, спасбросок
  function itemUse(u) {
    var on = $('gs_on');
    setDt(''); on.checked = false;
    if (!u || !u.kind) { setRadio('effect', 'none'); return; }
    setRadio('effect', u.kind);
    if (u.kind === 'damage' && u.dt) setDt(D.dt[u.dt]);
    if (u.ab) { on.checked = true; $('gs_ab').value = u.ab; $('gs_dc').value = u.dc; $('gs_half').value = u.half ? '1' : ''; }
  }
  // способ накладывания: ячейкой, за единицы чародейства или ци, своим счётчиком — трата привязана к заклинанию
  function fillWays(s) {
    var sel = $('cast_way'), box = $('cast-way-field'), ws = s.ways || [];
    sel.innerHTML = '';
    ws.forEach(function (w) {
      var o = document.createElement('option'); o.value = w.id; o.textContent = w.text;
      if (w.left !== null && w.left !== undefined && w.left < w.n) { o.disabled = true; o.textContent += ' (не хватает)'; }
      sel.appendChild(o);
    });
    var first = Array.prototype.find.call(sel.options, function (o) { return !o.disabled; });
    if (first) sel.value = first.value;
    var only = ws.length === 1 ? ws[0].id : '';
    box.hidden = !ws.length || only === 'slot' || only === 'free';
    applyWay(s);
  }
  // чем тратится ход: по времени накладывания заклинания, если способ не говорит своё («Туз в рукаве» — бонусным действием)
  function timeEcon(s) { return s.ritual_only ? 'free' : /бонусн/.test(s.time) ? 'bonus' : /реакц/.test(s.time) ? 'reaction' : /^1 действ/.test(s.time) ? 'action' : 'free'; }
  document.querySelectorAll('[data-hd-die]').forEach(function (d) {     // мультикласс: какую кость хитов тратить
    d.addEventListener('change', function () { f[d.dataset.hdDie].max = d.value; });
  });
  function applyWay(s) {
    var sel = $('cast_way'), slot = $('slot'), hint = $('cast-way-hint');
    var w = s && (s.ways || []).filter(function (x) { return x.id === sel.value; })[0];
    var manual = !w || w.slot === 'manual', bySlot = w && w.slot === 'any';
    var hd = $('hd-cast');       // «Искажённая метка»: поле — только когда заклинание идёт через метку
    if (hd) { hd.hidden = !w || w.res !== hd.dataset.res; if (hd.hidden) f.hd_cast.value = ''; }
    f.dataset.wayEcon = w && w.econ || '';
    f.dataset.wayslot = s && s.level > 0 && (bySlot || manual && !s.ritual_only) ? '1' : '';       // показывать ли «Ячейку»
    if (w && w.econ) setRadio('econ', w.econ);
    if (slot) {
      var best = Array.prototype.find.call(slot.options, function (op) { return /^\d$/.test(op.value) && +op.value >= s.level; });
      var pact = Array.prototype.some.call(slot.options, function (op) { return op.value === 'pact'; });
      if (w && w.slot === 'pact') slot.value = pact ? 'pact' : '';
      else if (bySlot || (manual && s.level > 0 && !s.ritual_only)) slot.value = best ? best.value : (pact ? 'pact' : '');
      else slot.value = '';
    }
    hint.hidden = !w || manual || bySlot;
    hint.textContent = !w ? '' : w.slot === 'pact' ? 'Спишутся ячейка договора и счётчик умения.' : w.left !== null && w.left !== undefined ? 'Ячейка не тратится, спишется счётчик: ' + w.n + '.' : 'Ячейка не тратится.';
  }

  /* ---------- числа заклинания (turntables/spell_numbers.py): кости с учётом ячейки и уровня, вид урона, состояние ---------- */
  // кости × k: «2к8» × 2 → «4к8», «1к4+1» × 2 → «2к4+2»; сложение: «8к6» и «2к6» → «10к6», разные кости — через плюс (как grow в spell_numbers.py)
  function grow(list) {
    var sum = {}, order = [], flat = 0;
    list.forEach(function (x) { String(x[0] || '').split('+').forEach(function (t) { var m = /^\s*(\d+)(?:к(\d+))?\s*$/.exec(t); if (!m) return; if (!m[2]) { flat += m[1] * x[1]; return; } if (!(m[2] in sum)) { sum[m[2]] = 0; order.push(m[2]); } sum[m[2]] += m[1] * x[1]; }); });
    return order.map(function (d) { return sum[d] + 'к' + d; }).concat(flat ? [flat] : []).join('+');
  }
  function times(d, k) { return k > 1 ? grow([[d, k]]) : d; }
  function plus(a, b) { return b ? grow([[a, 1], [b, 1]]) : a; }
  // данное Мастером заклинание (turntables/hero_gifts.py) — со своими Сл и атакой, если его не накладывают ячейкой класса
  // мультикласс (s.cls): ячейкой — с числами того класса, от которого заклинание
  function spellNums(s) {
    var way = ($('cast_way') || {}).value, gift = s && s.gift && way !== 'slot' && way !== 'ritual', own_ = gift || s && s.cls, A = gift ? s.gift : own_ ? s.cls : D.spa;
    var line = $('spa-line'), dc = $('gs_dc');
    if (line) line.textContent = A.dc ? 'Атака заклинанием ' + A.attack + ' | Сл спасброска ' + A.dc + (own_ ? ' (' + A.ability + ')' : '') : '';
    if (dc && dc.dataset.gift && !own_) { dc.value = D.spa.dc || ''; dc.dataset.gift = ''; }
    if (dc && own_) { dc.value = A.dc; dc.dataset.gift = '1'; }
    else if (dc && s && A.dc) dc.value = A.dc;
    return A;
  }
  // черты и умения, которые меняют выбранное заклинание (turntables/feat_hints.py)
  function spellTips(s) {
    var box = $('spell-feats'); if (!box) return;
    var n = s && s.nums || s && s.kind || {}, on = !s ? [] : JSON.parse(box.dataset.tips).filter(function (t) { return t.en ? s.en === t.en : t.dt ? n.dt === t.dt : !!n.atk; });
    box.innerHTML = on.map(function () { return '<p class="aw-does feat-tip">' + window.ic('u-feature') + ' <span></span></p>'; }).join('');
    box.querySelectorAll('.feat-tip span').forEach(function (e, i) { e.textContent = on[i].t; });
  }
  function DTIN(k) { return D.dtin[k] || ''; }
  function condName(k) { var o = f.querySelector('select[name=cond] option[value="' + k + '"]'); return o ? o.textContent.toLowerCase() : k; }
  var AB = {str: 'СИЛ', dex: 'ЛОВ', con: 'ТЕЛ', int: 'ИНТ', wis: 'МДР', cha: 'ХАР'};
  function slotLevel(s) { var v = ($('slot') || {}).value || ''; return /^\d$/.test(v) ? +v : v === 'pact' ? D.pact : s.level; }
  // сколько лучей: у «Палящего луча» — за круг ячейки, у «Мистического заряда» — с уровнем героя
  function rays(s) { var n = s && s.nums; if (!n || !n.rays) return 0; return n.rayup === 'level' ? 1 + (D.clvl >= 5) + (D.clvl >= 11) + (D.clvl >= 17) : n.rays + Math.max(0, slotLevel(s) - s.level) * (n.rayup || 0); }
  var numsCond = false;
  function applyNums(s) {
    spellNums(s); critFlag(); spellTips(s);
    f.spellPick = {spell: s, pact: D.pact}; document.dispatchEvent(new CustomEvent('spell-pick', {detail: f.spellPick}));       // метамагия (static/metamagic.js)
    f.dataset.spdice = ''; f.dataset.heal = '';                    // кости урона с учётом ячейки: для крита (static/damage.js)
    var h = $('spell-nums-hint'), cs = f.elements.cond; if (!h) return;
    h.textContent = ''; h.className = 'aw-note spell-nums-hint';
    if (numsCond) { numsCond = false; ['cond', 'cond_save_ab', 'cond_save_dc', 'cond_rounds'].forEach(function (n) { monSet(n, ''); }); f.elements.cond_dur.value = 'rounds'; }
    if (!s || !s.nums) { if ($('gs_on') && type() === 'spell') $('gs_on').checked = false; if (type() === 'spell') setRadio('effect', D.auto[(s || {}).id] ? D.auto[s.id].effect : 'none'); return; }
    var n = s.nums, slot = slotLevel(s), dmg = n.dmg || n.ask || '', heal = (n.heal || '').replace('+мод', ''), A = spellNums(s);
    if (n.cantrip && s.level === 0) dmg = times(dmg, 1 + (D.clvl >= 5) + (D.clvl >= 11) + (D.clvl >= 17));
    if (n.up && slot > s.level && s.level) { var ex = times(n.up, Math.floor((slot - s.level) / (n.step || 1))); if (Math.floor((slot - s.level) / (n.step || 1)) < 1) ex = ''; if (dmg) dmg = plus(dmg, ex); else if (heal) heal = plus(heal, ex); }
    var mod = n.mod === 'cast' ? +A.mod || 0 : +n.mod || 0;
    if ((n.heal || '').indexOf('+мод') >= 0) mod = +A.mod || 0;
    f.dataset.spdice = dmg; f.dataset.heal = heal; f.dataset.spmod = mod;
    h.className += ' ok';
    var dcT = A.dc ? ' Сл ' + A.dc : '', say = [], rn = rays(s);
    if (window.DamageParts) { DamageParts.drop('sp-part'); }
    if (n.when === 'hit') {              // «Громовая кара»: сработает вместе с ударом оружием, сейчас — только концентрация
      if (!n.note || n.note.indexOf(n.dmg) < 0) say.push('Сработает, когда попадёте оружием: ещё ' + dmg + (DTIN(n.dt) ? ' ' + DTIN(n.dt) : ' урона') + (n.save ? '. Спасбросок ' + AB[n.save] + dcT + (n.cond ? ', провал — ' + condName(n.cond) : '') : '') + '.');
      f.dataset.spdice = ''; setRadio('effect', 'none'); $('gs_on').checked = false;
      h.textContent = say.concat(n.note || []).join(' '); return;
    }
    if (rn > 1) say.push((n.rays === 5 ? 'До пяти целей' : 'Лучей: ' + rn) + '. Каждому свой к20 ' + (A.attack || '') + ', попал — ' + dmg + (mod ? sgn(mod) : '') + '. Впишите урон тем, в кого попали.');
    if (n.when === 'later' && (n.save || dmg) && !n.atk) say.push((n.note || 'Урон и спасбросок — кто окажется в области, на своём ходу.') + ' Отметьте, кого задело сейчас, или запишите без целей.');
    else if (n.note) say.push(n.note);
    h.textContent = say.join(' ');
    if (n.cond) {
      numsCond = true; monSet('cond', n.cond);
      if (n.again && (n.save || n.resave)) { monSet('cond_save_ab', n.resave || n.save); monSet('cond_save_dc', A.dc || ''); monSet('cond_save_when', n.again === true ? 'end' : n.again); }
      if (n.crounds) monSet('cond_rounds', n.crounds);
      else if (n.until && Array.prototype.some.call(f.elements.cond_dur.options, function (o) { return o.value === n.until; })) f.elements.cond_dur.value = n.until;
    }
    if (n.ask) setRadio('effect', D.auto[s.id] ? D.auto[s.id].effect : 'none');
    else if (dmg) { setRadio('effect', 'damage'); if (n.dt) setDt(D.dt[n.dt]); if (window.DamageParts) (n.parts || []).forEach(function (x) { DamageParts.add(D.dt[x[1]], x[0], 'sp-part'); }); }
    else if (heal) setRadio('effect', 'heal');
    else setRadio('effect', D.auto[s.id] ? D.auto[s.id].effect : 'none');
    document.dispatchEvent(new CustomEvent('spell-nums', {detail: {spell: s, nums: n, dmg: dmg, heal: heal}}));
  }
  // «Разрушительные заклинания» (чародей дикой магии, 18 уровень): отметка добавляет строку урона «ещё 1к6», раз в ход
  var bomb = $('bombard'), bombDie = '';
  function bombSync() {
    if (!bomb || !window.DamageParts) return;
    DamageParts.drop('bombard');
    if (bomb.checked) DamageParts.add(f.dtype.value, 'Ещё кость' + (bombDie ? ' ' + bombDie : ''), 'bombard');
  }
  if (bomb) bomb.addEventListener('change', bombSync);
  // «Перегрузка» (волшебник воплощения): урон по максимуму костей заклинания — число в «Сколько» подставит сайт
  var oc = $('overchannel'), ocDice = '';
  function diceMax(d) {
    var t = 0, ok = false, m, re = /(\d+)к(\d+)|([+-])\s*(\d+)(?![\dк])/g;
    while ((m = re.exec(d || ''))) { if (m[1]) { t += +m[1] * +m[2]; ok = true; } else t += (m[3] === '-' ? -1 : 1) * +m[4]; }
    return ok ? t : 0;
  }
  function ocSync() { var mx = oc && oc.checked ? diceMax(ocDice) + (+f.dataset.spmod || 0) : 0; if (mx) setAmount(mx); }
  if (oc) oc.addEventListener('change', ocSync);
  document.addEventListener('spell-nums', function (e) {
    var n = e.detail.nums, on = $('gs_on');
    if (bomb) {
      var m = /к(\d+)/.exec(e.detail.dmg || ''), t = bomb.closest('label').querySelector('.bombard-die');
      bombDie = m ? '1к' + m[1] : '';
      if (t) t.textContent = bombDie ? 'бросьте ещё ' + bombDie : 'бросьте её ещё раз';
      if (bomb.checked) bombSync();
    }
    ocDice = e.detail.dmg || ''; ocSync();
    on.checked = !!n.save;           // спасбросок из чисел заклинания: характеристика и урон при успехе («Луч болезни» — весь: спасбросок только от яда)
    if (n.save) $('gs_ab').value = n.save;
    $('gs_half').value = e.detail.spell.keep ? 'all' : n.half || !n.save ? '1' : '';
  });

  /* ---------- общие действия (turntables/common_actions.py): поля «Помощи», «Подготовки», состязания ---------- */
  function commonPick() {
    var sel = $('src-common'), k = sel.value, o = sel.selectedOptions[0];
    $('common-rule').textContent = o ? o.dataset.rule : '';
    f.querySelectorAll('.ca').forEach(function (b) { b.hidden = b.dataset.ca.split(' ').indexOf(k) < 0; });
    f.querySelector('.ca-shove').hidden = k !== 'shove';
    var dis = k === 'disarm';        // «Выбить оружие»: то же состязание, но ваш бросок — атака (turntables/disarm.py)
    f.querySelectorAll('.ca-dis').forEach(function (b) { b.hidden = !dis; });
    if (!dis && f.dis_item) { f.querySelector('.dis-item').hidden = true; if (f.dis_hold) f.querySelector('.dis-hold').hidden = true; }
    f.querySelector('.ct-foot').hidden = dis;
    f.querySelector('.ct-a-name').textContent = dis ? 'бросок атаки' : 'Атлетика';
    ctBonus(null); f.querySelector('.ct-info').textContent = '';
    if (type() !== 'common') return;
    f.desc.value = o ? o.textContent : ''; setRadio('econ', 'action');
    if (k === 'grapple' || k === 'shove' || dis) { contestExtras(dis ? 'atk' : 'check'); contestInfo(); }
  }
  function sgn(n) { return (n >= 0 ? '+' : '−') + Math.abs(n); }
  var ctB = f.querySelector('.ct-b'), ctA = null; ctB.dataset.say = ctB.textContent;
  // свой бонус состязания: «14 + 7 = 21» рядом с к20
  function ctBonus(n) { ctA = n; f.querySelector('.ct-a').textContent = n === null ? '?' : sgn(n); ctSum(); }
  function ctSum() {
    var a = +f.ct_d1.value, b = f.ct_d2 && !f.ct_d2.closest('label').hidden ? +f.ct_d2.value : 0, d = a, ex = +(f.ct_extra || {}).value || 0, on = ctA !== null;
    if (b) d = f.dataset.ctmode === 'dis' ? Math.min(a, b) : Math.max(a, b);
    $('ct-op').hidden = $('ct-eq').hidden = !on;
    if (on) { $('ct-op').textContent = (ctA + ex < 0 ? '− ' : '+ ') + Math.abs(ctA + ex); $('ct-tot').textContent = a ? d + ctA + ex : '?'; }
  }
  f.addEventListener('input', function (e) { if (e.target.name === 'ct_d1' || e.target.name === 'ct_d2') ctSum(); });
  var ctBusy = 0, disInfo = null;
  function contestInfo() {
    var t = $('ct_target').value, box = f.querySelector('.ct-info'), url = $('aw-common').dataset.contest;
    var dis = $('src-common').value === 'disarm', q = '', my = ++ctBusy;
    if (dis) {
      disShow(null);
      q = '&kind=disarm&src=' + encodeURIComponent(f.dis_src ? f.dis_src.value : '') + (f.dis_bonus ? '&bonus=' + encodeURIComponent(f.dis_bonus.value || 0) : '') + (f.dis_thrown.checked ? '&thrown=1' : '');
    }
    box.textContent = ''; ctB.textContent = ctB.dataset.say; ctBonus(null);
    if (!t) return;
    fetch(url + '?actor=' + encodeURIComponent(f.actor.value) + '&target=' + encodeURIComponent(t) + q, {credentials: 'same-origin'})
      .then(function (r) { return r.json(); }).then(function (j) {
        if (!j.ok || my !== ctBusy) return;
        if (dis) disShow(j);
        ctBonus(j.a_bonus);
        box.innerHTML = j.warn ? '<b class="bad">' + window.ic('u-warning') + ' ' + esc(j.warn) + '</b>' : '';
        if (j.t_ath !== undefined) ctB.textContent = 'Атлетика ' + sgn(j.t_ath) + ', Акробатика ' + sgn(j.t_acr);      // бонусы цели — только Мастеру
      }).catch(function () { box.textContent = 'Нет связи: бонус не посчитан, впишите к20 как есть.'; });
  }
  // «Выбить оружие»: причины ▲/▼, как в окне броска атаки; что держит цель — списком (только Мастеру)
  function disShow(j) {
    disInfo = j; f.ct_r_set.value = j ? '1' : '';
    f.querySelector('.dis-why .atk-reasons').innerHTML = !j ? '' : j.reasons.map(function (r) {
      return '<li><label class="plate aw-tick"><input type="checkbox" name="ct_r" value="' + esc(r.id) + '"' + (r.on ? ' checked' : '') + '><b class="atk-side ' + r.side + '">' + (r.side === 'adv' ? '▲' : '▼') + '</b><span>' + esc(r.text) + '</span></label></li>';
    }).join('');
    if (j || !$('ct_target').value) f.querySelector('.dis-thrown').hidden = !(j && j.thrown_ok);
    var h = f.dis_hold, hold = (j && j.hold) || [];
    if (h) {
      h.innerHTML = hold.map(function (x) { return '<option value="' + esc(x.id) + '">' + esc(x.name) + '</option>'; }).join('') + '<option value="">Другое</option>';
      f.querySelector('.dis-hold').hidden = !hold.length;
    }
    disHold();
    var t2 = f.querySelector('.ct-td2'), tm = f.querySelector('.ct-tmode'), m = j && j.t_mode;
    if (t2) {
      t2.hidden = tm.hidden = !m;
      tm.innerHTML = !m ? '' : '<b class="atk-side ' + m + '">' + (m === 'adv' ? '▲ Преимущество' : '▼ Помеха') + '</b>: ' + esc(j.t_why) + '.';
    }
  }
  function disHold() {           // двуручное — сразу с помехой; «Другое» — предмет вписывают словами
    var h = f.dis_hold, it = f.querySelector('.dis-item'), x = h && disInfo && disInfo.hold.filter(function (o) { return o.id === h.value; })[0];
    it.hidden = !!x;
    f.querySelector('.dis-item-l').textContent = h && !h.closest('label').hidden ? 'Что именно' : 'Что выбить';
    var two = f.querySelector('input[name=ct_r][value=d-two]'); if (two) two.checked = !!(x && x.two);
    disMode();
  }
  function disMode() {
    var adv = false, dis = false, p = f.querySelector('.ca-dis.atk-mode');
    if (disInfo) disInfo.reasons.forEach(function (r) { var b = f.querySelector('input[name=ct_r][value="' + r.id + '"]'); if (b && b.checked) { if (r.side === 'adv') adv = true; else dis = true; } });
    var two = adv !== dis;
    f.dataset.ctmode = two ? (adv ? 'adv' : 'dis') : '';
    p.innerHTML = !disInfo ? '' : adv && dis ? 'Обычный бросок: преимущество и помеха отменяют друг друга.' : adv ? '<b class="atk-side adv">▲ Преимущество</b>: берётся больший к20.' : dis ? '<b class="atk-side dis">▼ Помеха</b>: берётся меньший к20.' : '';
    f.querySelector('.ct-d2').hidden = !two;
    f.querySelector('.ct-d1-l').textContent = two ? 'Первый к20' : 'Выпало на к20';
    ctSum();
  }
  if (f.ct_r_set) f.addEventListener('submit', function (e) {
    var er = f.querySelector('.ct-err'); er.hidden = true;
    if (f.classList.contains('feat-direct') || type() !== 'common' || f.common.value !== 'disarm') return;
    var ok = function (i) { return +i.value >= 1 && +i.value <= 20; }, two = !f.querySelector('.ct-d2').hidden, bad = null, say = '';
    if (!f.ct_target.value) { bad = f.querySelector('.aw-t input'); say = 'Выберите, у кого выбить оружие.'; }
    else if (!ok(f.ct_d1)) { bad = f.ct_d1; say = 'Впишите, что выпало на к20 вашей атаки.'; }
    else if (two && !ok(f.ct_d2)) { bad = f.ct_d2; say = 'Впишите второй к20.'; }
    if (bad) { e.preventDefault(); er.textContent = say; er.hidden = false; bad.focus(); }
  });
  // «Подготовка» заклинания (1.5): ячейка — не ниже круга заклинания, что делает — имя заклинания
  var rs = $('ready_spell');
  if (rs) rs.addEventListener('change', function () {
    var o = rs.selectedOptions[0], lvl = +(o.dataset.level || 0), sf = $('ready-slot-f'), sl = $('ready_slot');
    sf.hidden = !rs.value || !lvl;
    if (sl) {
      Array.prototype.forEach.call(sl.options, function (op) { op.disabled = (op.value === 'pact' ? +op.dataset.level : +op.value) < lvl; });
      var first = Array.prototype.find.call(sl.options, function (op) { return !op.disabled; }); if (first) sl.value = first.value;
    }
    if (rs.value && !f.ready_what.value) f.ready_what.value = o.dataset.name;
  });
  // «Захват» и «Толчок»: «Везунчик», «Удачливый» и чужие кубики к своему к20 (1.35)
  var cxKind = '';
  function contestExtras(kind) {        // у «Выбить оружие» добавки те же, что у броска атаки («Благословение» — к атаке, а не к проверке)
    var cx = f.querySelector('.ct-extras'); if (!cx || !window.RollExtras || cxKind === kind) return;
    cxKind = kind; cx.innerHTML = ''; f.ct_extra.value = 0;
    RollExtras.mount(cx, {hero: cx.dataset.hero, kind: kind, label: kind === 'atk' ? 'выбить оружие' : 'захват или толчок', d1: function () { return f.ct_d1; },
      onSum: function (s) { f.ct_extra.value = s; ctSum(); }, onD1: function (v) { f.ct_d1.value = v; ctSum(); AW(); }});
  }

  /* «Источник магии», «Поток хаоса», «Подчинение удачи» (turntables/resources_plus.py): выбраны в «Умении» — у них свои поля,
     общие разделы окна скрыты (.feat-direct), а главная кнопка отправляет форму умения: feat-font, feat-tides, feat-bend. */
  var subBtn = $('action-submit');
  function featDirect() {
    var fs = $('src-feature'), name = type() === 'feature' && fs ? fs.value : '', on = null;
    Array.prototype.forEach.call(document.querySelectorAll('.feat-do'), function (b) { var m = !!name && b.dataset.feat === name; b.hidden = !m; if (m) on = b; });
    f.classList.toggle('feat-direct', !!on);
    if (on) {
      var brk = on.querySelector('input[name=action][value=break]'), op = brk && brk.checked ? 'break' : 'make';
      Array.prototype.forEach.call(on.querySelectorAll('[data-op]'), function (l) { l.hidden = l.dataset.op !== op; l.querySelector('select').disabled = l.hidden; });
      subBtn.setAttribute('form', on.dataset.form);
      f.dataset.btn = op === 'break' ? on.dataset.btnBreak : on.dataset.btn; f.dataset.off = on.hasAttribute('data-off') ? '1' : '';
      var rw = $('rule-warns'); if (rw) rw.innerHTML = '';
      f.dataset.hard = '';
    } else { subBtn.removeAttribute('form'); f.dataset.btn = f.dataset.off = ''; }
  }
  /* Облик и стойка подкласса (data-mech у пункта «Умения», turntables/subclass_mech.py): что сайт сделает сам; у умения с
     вариантами — «Что именно» (mech_key) и «Вариант» (mech_opt); временные хиты костями — поле «Временные хиты». */
  function featMech(keep) {
    var box = $('feat-mech'); if (!box) return;
    var fs = $('src-feature'), o = type() === 'feature' && fs && !srcMonster() && fs.selectedOptions[0], list = o && o.dataset.mech ? JSON.parse(o.dataset.mech) : null;
    box.hidden = !list;
    var which = $('mech-which'), wseg = which.querySelector('.aw-seg');
    if (!list) {
      wseg.innerHTML = ''; document.querySelector('#mech-opt .aw-seg').innerHTML = '';
      box.querySelectorAll('input[name=mech_temp], input[name=mech_roll], input[name=mech_n]').forEach(function (i) { i.required = false; i.disabled = true; });
      mechPreset(null);
      return;
    }
    var curKey = keep && (f.querySelector('input[name=mech_key]:checked') || {}).value;
    if (!keep || !curKey) wseg.innerHTML = list.length > 1 ? list.map(function (m, i) { return '<label><input type="radio" name="mech_key" value="' + esc(m.key) + '"' + (i ? '' : ' checked') + '><span>' + esc(m.name) + '</span></label>'; }).join('') : '';
    which.hidden = list.length < 2;
    var key = (f.querySelector('input[name=mech_key]:checked') || {}).value, m = list.filter(function (x) { return x.key === key; })[0] || list[0];
    var oseg = document.querySelector('#mech-opt .aw-seg'), curOpt = keep && (f.querySelector('input[name=mech_opt]:checked') || {}).value;
    if (!keep || !curOpt || !m.opts.some(function (x) { return x[0] === curOpt; })) oseg.innerHTML = m.opts.map(function (x, i) { return '<label><input type="radio" name="mech_opt" value="' + esc(x[0]) + '"' + (i ? '' : ' checked') + '><span>' + esc(x[1]) + '</span></label>'; }).join('');
    $('mech-opt').hidden = !m.opts.length;
    var opt = m.opts.filter(function (x) { return x[0] === (f.querySelector('input[name=mech_opt]:checked') || {}).value; })[0];
    var tp = $('mech-temp'), ti = tp.querySelector('input');
    tp.hidden = !m.temp_dice; ti.required = !!m.temp_dice; ti.disabled = !m.temp_dice;
    tp.querySelector('.feat-l').textContent = m.temp_dice ? 'Временные хиты (' + m.temp_dice + ')' : 'Временные хиты';
    var does = m.does.filter(function (d) { return d.indexOf('впишите') < 0; });
    box.querySelector('.mech-list').innerHTML = does.map(function (d) { return '<li>' + esc(d) + '</li>'; }).join('');
    box.querySelector('.mech-does').hidden = !does.length;
    var note = [m.note, opt && opt[2]].filter(Boolean).join('; '), np = box.querySelector('.mech-note');
    np.textContent = note ? 'Помнить: ' + note.replace(/\.$/, '') + '.' : ''; np.hidden = !note;
    var rp = $('mech-roll'), rin = rp.querySelector('input'), tb = m.table && m.table.length;
    rp.hidden = !tb; rin.required = !!tb; rin.disabled = !tb;
    if (tb) { rp.querySelector('.feat-l').textContent = 'Выпало на ' + (m.table_die || 'к6'); rin.max = m.table.length; }
    if (tb) np.textContent = [np.textContent, m.table.map(function (r) { return r[0] + ' — ' + r[1] + ': ' + r[2]; }).join('; ') + '.'].filter(Boolean).join(' ');
    if (tb) np.hidden = false;
    var npk = $('mech-n'), nin = npk.querySelector('input'), pk = m.n_max > 0;     // запас костей: сколько тратить
    npk.hidden = !pk; nin.required = pk; nin.disabled = !pk;
    f.dataset.mechdice = m.kind === 'act' ? m.dice || '' : '';
    if (pk) {
      nin.max = m.left != null ? Math.min(m.n_max, m.left) : m.n_max;
      npk.querySelector('.feat-l').textContent = 'Сколько ' + m.pick_die + ' (до ' + nin.max + ')';
      if (m.left != null) np.textContent = ['В запасе ' + m.left + ' ' + m.pick_die + '.', np.textContent].filter(Boolean).join(' '), np.hidden = false;
      nin.oninput = function () { f.dataset.mechdice = +nin.value > 0 ? nin.value + m.pick_die : ''; AW(); };        // «Выпало на 3к6»
      if (keep && +nin.value > 0) nin.oninput();
    }
    if (m.econ) setRadio('econ', m.econ);
    mechPreset(m.kind === 'act' ? m : null);
  }
  function srcMonster() { return type() === 'feature' && (monSel && monSel.value && saveOf(monSel) || strike.value && saveOf(strike)); }
  /* Заготовка умения-действия (fx.act): эффект, кости, вид урона, спасбросок целей с Сл, состояние со сроком и повторным
     спасброском. Смена умения на обычное возвращает поля, которые заготовка заполнила. */
  var presetOn = false, GS_DC = $('gs_dc').value || '';
  function mechPreset(m) {
    if (!m) f.dataset.mechdice = '';
    if (!m && !presetOn) return;
    var gs = $('gs_on');
    if (!m) {
      presetOn = false; setDt(''); gs.checked = false;
      ['cond', 'cond_rounds', 'cond_save_ab', 'cond_save_dc'].forEach(function (n) { monSet(n, ''); }); monSet('cond_dur', 'rounds');
      if (!srcMonster()) setRadio('effect', 'none');
      return;
    }
    presetOn = true;
    setRadio('effect', m.effect || 'none'); setDt(m.dt || '');
    gs.checked = !!m.save;
    if (m.save) { $('gs_ab').value = m.save; $('gs_dc').value = m.dc || GS_DC; $('gs_half').value = m.half ? '1' : ''; }
    monSet('cond', m.cond || '');
    var until = m.until && f.querySelector('select[name=cond_dur] option[value=' + m.until + ']') ? m.until : 'rounds';
    monSet('cond_dur', until); monSet('cond_rounds', until === 'rounds' && m.rounds ? m.rounds : (m.until && until === 'rounds' ? 1 : ''));
    monSet('cond_save_ab', m.resave ? m.save : ''); monSet('cond_save_dc', m.resave ? (m.dc || GS_DC) : '');
    monSet('cond_save_when', m.resave === 'hurt' ? 'hurt' : 'end');
  }

  /* ---------- предупреждения по правилам (turntables/rule_warnings.py): жёлтые плашки; не запрещают — «Всё равно записать» ---------- */
  var warnTimer = 0;
  function warnings() {
    var box = $('rule-warns'); if (!box || f.classList.contains('feat-direct')) return;
    var fd = new FormData(f);
    fd.set('src_sel', window.actSrcNow());
    fetch(box.dataset.url, {method: 'POST', body: fd, credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}})
      .then(function (r) { return r.json(); }).then(function (j) {
        if (f.classList.contains('feat-direct')) return;          // пока шёл запрос, выбрали умение чародея
        var ws = ((j && j.warnings) || []).filter(function (w) { return w.code !== 'high-level'; }), hard = ws.some(function (w) { return w.level === 'warn'; });
        box.innerHTML = ws.map(function (w) { return '<p class="rule-warn ' + w.level + '">' + window.ic(w.level === 'warn' ? 'u-warning' : 'u-info') + ' <span>' + esc(w.text) + '</span></p>'; }).join('');
        $('override').value = hard ? '1' : ''; f.dataset.hard = hard ? '1' : '';
        AW();
      }).catch(function () {});
  }
  function warnSoon(ms) { clearTimeout(warnTimer); warnTimer = setTimeout(warnings, ms); }
  f.addEventListener('change', function () { warnSoon(250); });
  f.addEventListener('input', function (e) { if (e.target.name === 'cs_level') warnSoon(350); });
  function updateAcEffect() {
    var t = type(), select = $(t === 'spell' ? 'src-spell' : t === 'feature' ? 'src-feature' : ''), key = select && select.selectedOptions[0] && select.selectedOptions[0].dataset.acKey;
    var need = !!key && ['defensive-flourish', 'combat-inspiration', 'evasive-footwork', 'bait-and-switch', 'warding-maneuver'].indexOf(key) >= 0;
    $('ac-roll-field').hidden = !need; $('ac_roll').required = need;
    $('ac-auto-hint').hidden = !key; f.dataset.ackey = key || '';
  }
  showType();
  updateAcEffect();
  commonPick();
  featMech();
  // Номер запроса (app.py → request_key_seen): два Enter подряд или повтор при плохой связи не запишут действие дважды.
  // Новый номер — при каждом показе окна (и при возврате кнопкой «Назад»); пока запрос в пути, второй не уходит.
  function freshKey() { f.elements.rk.value = window.RK ? RK.fresh() : ''; delete f.dataset.sent; }
  window.addEventListener('pageshow', freshKey);
  document.addEventListener('submit', function (e) {
    if (e.target !== f) return;
    if (f.dataset.sent) { e.preventDefault(); e.stopImmediatePropagation(); return; }
    setTimeout(function () {
      if (e.defaultPrevented) return;
      f.dataset.sent = '1';
      setTimeout(function () { delete f.dataset.sent; }, 15000);      // ответа нет 15 с — можно нажать снова: номер тот же, дважды не запишется
    }, 0);
  }, true);
  // какой пункт выбран в списке «чем» — чтобы повторить действие
  f.addEventListener('submit', function () { $('src_sel').value = window.actSrcNow(); });

  /* ---------- «Как в прошлый раз»: всё, кроме выпавших чисел ---------- */
  function setVal(name, v) {
    f.querySelectorAll('[name="' + name + '"]').forEach(function (el) {
      if (el.type === 'radio') el.checked = el.value === v;
      else if (el.type === 'checkbox') el.checked = Array.isArray(v) ? v.indexOf(el.value) >= 0 : !!v;
      else if (name === 'dtype') setDt(v);
      else if (el.tagName === 'SELECT' && !Array.prototype.some.call(el.options, function (o) { return o.value === v; })) return;
      else el.value = v;
    });
  }
  var LAST = D.last, rb = $('repeat-last');
  if (rb && LAST) rb.addEventListener('click', function () {
    var t = LAST.type === 'heal' ? 'other' : LAST.type || 'other';        // вкладки «Лечение» больше нет: лечат в «Другом»
    f.querySelector('input[name=type][value="' + t + '"]').checked = true; showType();
    var fs = LAST.src_sel && window.actSrcFind(LAST.src_sel);
    if (fs) { fs[0].value = fs[1]; fire(fs[0]); }
    Object.keys(LAST).forEach(function (k) { if (k !== 'type' && k !== 'src_sel') setVal(k, LAST[k]); });
    if (t === 'common') { commonPick(); Object.keys(LAST).forEach(function (k) { if (k !== 'type' && k !== 'src_sel') setVal(k, LAST[k]); }); if (LAST.ct_target) contestInfo(); }
    if (!LAST.conc) setVal('conc', false);
    var mo = LAST.type === 'attack' && !LAST.src_sel && /^(?:Удар|Атака по возможности): (.+)$/.exec(f.desc.value);
    if (mo) { own.value = mo[1]; f.desc.value = ownAuto = ''; ownDesc(); }       // прошлый раз било своё оружие — название снова в поле
    if (!fs && !mo) $('own-any').value = f.desc.value;
    document.dispatchEvent(new CustomEvent('action-repeat', {detail: LAST}));
  });

  window.ActionForm = {f: f, D: D, spells: spells, type: type, setRadio: setRadio, setDt: setDt, setAmount: setAmount, srcSelect: srcSelect, curSpell: curSpell, slotLevel: slotLevel, rays: rays, times: times, plus: plus, showType: showType,
    fire: fire, sgn: sgn, esc: esc, saveOf: saveOf, contestInfo: contestInfo, warnSoon: warnSoon, econAuto: function () { econByHand = false; }};
})();
