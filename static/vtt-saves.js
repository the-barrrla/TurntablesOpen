/* Поле: спасброски от области — списком рядом с картой, только у Мастера (вызывается из static/vtt.js как VTTSaves(api)).
   Список рисует сервер (templates/_vtt_saves.html); здесь — взять его, когда что-то изменилось, не сбить ввод и отправить бросок.
   Пути — те же, что на «Отряде»: /gsave/<id>/roll и /gsave/<id>/gm (turntables/group_saves.py). */
window.VTTSaves = function (api) {
  'use strict';
  var root = api.root, S = api.S, U = api.urls;
  if (api.mode !== 'gm' || root.dataset.as === 'tv' || !U.saves) return;
  var box = document.createElement('div'); box.className = 'vtt-ui vtt-saves'; box.hidden = true;
  var side = root.querySelector('[data-vtt-side]'), narrow = window.matchMedia('(max-width: 820px)');
  function place() {                    // рядом с картой — в боковой панели; она закрыта или это телефон — поверх карты
    var to = side && !narrow.matches && !side.classList.contains('closed') ? side : api.stage;
    if (box.parentNode !== to) to.insertBefore(box, to === side ? side.firstChild : null);
  }
  place(); narrow.addEventListener('change', place);
  if (side) new MutationObserver(place).observe(side, {attributes: true, attributeFilter: ['class']});
  var key = '', ids = [], small = false, seq = 0, base = U.saves.replace(/map\/\d+\/saves.*$/, 'gsave/');

  function fields() { return Array.prototype.slice.call(box.querySelectorAll('input')); }
  function name(i) { return i.closest('.vg-card').dataset.gid + '|' + (i.dataset.vgRoll || 'need' + i.dataset.vgNeed); }
  function show(html) {                 // новое — поверх старого: недописанные числа, курсор и прокрутка остаются
    var kept = {}, at = document.activeElement && box.contains(document.activeElement) && document.activeElement.tagName === 'INPUT' ? name(document.activeElement) : null, top = box.scrollTop, had = !box.hidden;
    fields().forEach(function (i) { if (i.value !== '') kept[name(i)] = i.value; });
    var n = ids.length;
    box.innerHTML = html.trim() ? '<button type="button" class="vg-fold" data-vg="fold" aria-expanded="' + !small + '">' + api.ic('u-dice') + '<b>Спасброски' + (n > 1 ? ': ' + n : '') + '</b><span>' + (small ? 'Развернуть' : 'Свернуть') + '</span></button><div class="vg-body"' + (small ? ' hidden' : '') + '>' + html + '</div>' : '';
    box.hidden = !box.innerHTML;
    if (box.hidden) { glow(null); return; }
    fields().forEach(function (i) { if (kept[name(i)] != null) i.value = kept[name(i)]; });
    box.scrollTop = top;
    var f = fields(), go = at ? f.filter(function (i) { return name(i) === at; })[0] || f.filter(function (i) { return i.value === '' && i.dataset.vgRoll && i.placeholder === 'к20'; })[0] : null;
    if (go) go.focus({preventScroll: had});
  }
  function load() {
    var my = ++seq;
    if (!ids.length) { show(''); return; }
    fetch(U.saves, {credentials: 'same-origin', cache: 'no-store'}).then(function (r) { return r.ok ? r.text() : ''; }).then(function (h) { if (my === seq) show(h); }).catch(function () { key = ''; });
  }
  function send(gid, what, f) { return api.post(base + gid + '/' + what, f).then(function (j) { load(); return j; }); }

  function roll(i) {
    var v = i.value.trim(); if (!v || i.dataset.sent === v) return;
    i.dataset.sent = v;
    if (+v < 1 || +v > 20) { api.toast('error', 'Впишите число от 1 до 20.'); i.dataset.sent = ''; return; }
    send(i.closest('.vg-card').dataset.gid, 'roll', {row: i.dataset.vgRoll, d1: v});
  }
  box.addEventListener('keydown', function (e) {
    e.stopPropagation();                // клавиши инструментов поля в числа не лезут
    if (e.key !== 'Enter' || e.target.tagName !== 'INPUT') return;
    e.preventDefault();
    var f = fields().filter(function (i) { return i === e.target || i.value === '' && i.placeholder !== 'ждём'; }), next = f[f.indexOf(e.target) + 1];
    if (e.target.dataset.vgRoll) roll(e.target);
    if (next) next.focus();
  });
  box.addEventListener('change', function (e) { if (e.target.dataset.vgRoll) roll(e.target); });
  box.addEventListener('click', function (e) {
    var b = e.target.closest('[data-vg]'); if (!b) return;
    var k = b.dataset.vg, card = b.closest('.vg-card'), li = b.closest('.vg-row');
    if (k === 'fold') { small = !small; b.setAttribute('aria-expanded', !small); b.lastChild.textContent = small ? 'Развернуть' : 'Свернуть'; box.querySelector('.vg-body').hidden = small; return; }
    if (k === 'cancel' && !b.dataset.sure) { b.dataset.sure = '1'; b.textContent = 'Точно отменить?'; setTimeout(function () { if (b.isConnected) { delete b.dataset.sure; b.textContent = 'Отменить'; } }, 4000); return; }
    var f = {action: k, row: li ? li.dataset.key : ''};
    if (k === 'apply') {
      var no = null; card.querySelectorAll('[data-vg-need]').forEach(function (i) { f['need_' + i.dataset.vgNeed] = i.value; });
      no = card.querySelector('[data-vg-need]'); b.disabled = true;
      send(card.dataset.gid, 'gm', f).then(function (j) { b.disabled = false; if (j && !j.ok && no) no.focus(); });
      return;
    }
    if (k === 'omen') { send(card.dataset.gid, 'roll', {row: li.dataset.key, portent: b.dataset.omen}); return; }          // «Знамение»: число прорицателя вместо к20
    send(card.dataset.gid, 'gm', f);
  });
  function glow(k) { Object.keys(api.els).forEach(function (id) { api.els[id].classList.toggle('aoe-hit', !!k && (S.tokens[id] || {}).key === k); }); }
  box.addEventListener('pointerover', function (e) { var li = e.target.closest('.vg-row'); if (li) glow(li.dataset.key); });
  box.addEventListener('pointerleave', function () { glow(null); });

  function look(j) {
    if (!j || !j.gs) return;
    ids = j.gs;
    var k = ids.length ? ids.join(',') + ':' + S.lv : '';
    if (k === key) return;
    key = k; load();
  }
  api.on('state', function (ch, j) { look(j); });
  look(JSON.parse(root.querySelector('[data-vtt-json]').textContent));
};
