/* Поле: удар, лечение, состояние и гибель — роликами прямо на фишке; чужая фишка идёт по клеткам, которыми её провели.
   Вызывается из static/vtt.js как VTTFx(api), одинаково у Мастера, игрока и на телевизоре. Ролики общие (static/fx*.js): у каждой фишки
   здесь своя невидимая карточка в координатах экрана, FX.scan сравнивает её снимок (t.live.fx, turntables/vtt_fx.py) с прошлым и играет разницу,
   FX.finals разыгрывает добивание — на время финала сама фишка прячется, а в карточке стоит её копия. */
window.VTTFx = function (api) {
  'use strict';
  if (!(window.FX && window.FX.finals) && document.readyState !== 'complete' && !api.fxWait) {          // на странице поля движок роликов подключён после самого поля (base.html)
    api.fxWait = true; document.addEventListener('DOMContentLoaded', function () { window.VTTFx(api); }, {once: true}); return;
  }
  var FX = window.FX, S = api.S, root = api.root, stage = api.stage, TV = api.mode === 'tv' || root.dataset.as === 'tv', MINE = api.mode === 'player' && root.dataset.as !== 'tv';
  if (!FX || !FX.scan || !Element.prototype.animate) return;
  var box = document.createElement('div'); box.className = 'vtt-fx'; box.setAttribute('aria-hidden', 'true'); stage.appendChild(box);
  var cards = {}, hits = {}, loop = 0, until = 0;

  /* ---------- карточка фишки: где она на экране ---------- */
  var cs = getComputedStyle(root), vars = ['--vtt-ally', '--vtt-enemy', '--vtt-neutral', '--vtt-halo-dark', '--vtt-halo-light'].map(function (v) { return v + ':' + cs.getPropertyValue(v); }).join(';');
  function side(t, face) {              // ролики рассчитаны на строку боя: мельче ладони их не разобрать
    var px = (t.cells || 1) * S.field.grid.px * api.pz.z;
    if (face) return Math.round(Math.max(TV ? 130 : 76, Math.min(TV ? 340 : 240, px * 1.1)));          // финал: сама фишка, чуть крупнее настоящей
    return Math.round(Math.max(TV ? 190 : 120, Math.min(TV ? 460 : 300, px * 1.7)));
  }
  function put(id) {
    var t = S.tokens[id], c = cards[id], el = api.els[id]; if (!t || !c || !el) return;
    var a = el.getBoundingClientRect(), b = stage.getBoundingClientRect(), s = side(t, c._face);
    var p = c.parentNode.style;          // место держит обёртка: копия карточки в финале (FX.finish) своих координат иметь не должна
    p.width = s + 'px'; p.left = (a.left + a.width / 2 - b.left - s / 2) + 'px'; p.top = (a.top + a.height / 2 - b.top - s / 2) + 'px';
  }
  function follow() {                   // пока ролик играет, карточка держится за фишку: карту могли сдвинуть, фишка могла пойти
    loop = 0;
    Object.keys(cards).forEach(function (id) {
      var c = cards[id], el = api.els[id], dying = c.classList.contains('fx-gone');
      if (c.firstChild || dying) put(id);
      if (el) el.classList.toggle('fx-out', dying);
      if (c._face && !dying && c._played) { c.innerHTML = ''; c._face = c._played = false; put(id); }
      if (dying) { c._played = true; until = Math.max(until, Date.now() + 400); }          // финал может быть длиннее обычного ролика
    });
    if (Date.now() < until) loop = requestAnimationFrame(follow);
  }
  function run(ms) { until = Math.max(until, Date.now() + ms); if (!loop) loop = requestAnimationFrame(follow); }

  /* ---------- что изменилось ---------- */
  function fresh(fin) { var n = String(fin).split('.')[0]; try { return !localStorage.getItem('seen:final-' + n); } catch (e) { return true; } }
  function sync() {
    var any = false;
    Object.keys(cards).forEach(function (id) { if (!S.tokens[id]) { cards[id].parentNode.remove(); delete cards[id]; delete hits[id]; } });
    Object.keys(S.tokens).forEach(function (id) {
      var t = S.tokens[id], l = t.live || {}; if (!l.fx) return;
      var c = cards[id];
      if (!c) { c = cards[id] = document.createElement('div'); c.className = 'vfx-card'; c.dataset.fxKey = 'vt-' + (t.kind === 'mon' ? 't' + t.id : t.key); var w = document.createElement('div'); w.className = 'vfx-slot'; w.style.cssText = vars; w.appendChild(c); box.appendChild(w); }
      c.dataset.fxName = t.name; if (MINE && t.mine) c.setAttribute('data-fx-mine', '');
      if (c.dataset.fx !== l.fx) { any = true; c.dataset.fx = l.fx; }
      if (l.fin && c.dataset.fxFinal !== l.fin) {
        any = true; c.dataset.fxFinal = l.fin;
        var el = api.els[id];
        if (el && fresh(l.fin) && !c._face) {          // разлетается сама фишка: её копия — крупнее, чтобы удар было видно
          var f = el.cloneNode(true); f.className = 'vfx-face ' + f.className.replace(/\b(dead|down|prone|sel|turn|next|vt-in|fx-out)\b/g, ''); f.removeAttribute('style'); f.removeAttribute('data-id');
          f.querySelectorAll('.vt-skull, .vt-name, .vt-conds, .vt-marks, .vt-death, .vt-flag').forEach(function (x) { x.remove(); });
          c.innerHTML = ''; f.style.fontSize = side(t, true) * .3 + 'px'; c.appendChild(f); c._face = true;
        }
      } else if (!l.fin && c.dataset.fxFinal) delete c.dataset.fxFinal;
      put(id);
      blind(id, l);
    });
    if (any) { run(9000); FX.scan(box); }
  }
  // хиты врага игроку не видны — удар по нему всё равно виден, только без числа
  function blind(id, l) {
    var p = FX.parse(l.fx), n = p.hit ? p.hit.n : 0, was = hits[id]; hits[id] = n;
    if (was === undefined || was === n || !n || p.hp !== null || l.dead || p.hit.m === 'i') return;          // «иммунитет» FX.scan покажет сам
    FX.card(cards[id], 'damage', {hit: p.hit, bare: true}); run(3000);
  }

  /* ---------- путь ---------- */
  var walked = {};
  function walk(id) {
    var t = S.tokens[id], el = api.els[id], w = t && t.way; if (!w || !el || walked[id] === t.rev) return;
    walked[id] = t.rev;
    if (FX.h.reduced() || el.classList.contains('dragging') || Date.now() - (api.dragged[id] || 0) < 4000) return;
    var len = [0], i; for (i = 1; i < w.length; i++) len.push(len[i - 1] + Math.hypot(w[i][0] - w[i - 1][0], w[i][1] - w[i - 1][1]));
    var all = len[len.length - 1]; if (!all) return;
    var dur = Math.min(2600, 260 + all / S.field.grid.px * 150);
    el.style.transition = 'none';
    var an = el.animate(w.map(function (p, k) { return {left: p[0] + 'px', top: p[1] + 'px', offset: len[k] / all}; }), {duration: dur, easing: 'linear'});
    an.onfinish = an.oncancel = function () { el.style.transition = ''; };
    api.emit('walk', +id, {dur: dur, steps: w.map(function (p, k) { return {dx: p[0] - t.x, dy: p[1] - t.y, at: len[k] / all}; })});          // ауры и области идут с ней
  }

  api.on('state', function (ch) {
    ch.changed.forEach(walk);
    sync();
  });
  Object.keys(S.tokens).forEach(function (id) { walked[id] = S.tokens[id].rev; });
  sync();
};
