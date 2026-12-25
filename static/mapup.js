/* «Ещё дальше — в мир»: карта города или поле уже отдалены до края, а их отдаляют дальше — выходим на карту, где это место стоит.
   Общее для экрана «Карта» (static/campmap.js, mapdive.js) и поля боя (static/vtt.js). Адрес выхода — блок data-dip-up на странице. */
(() => {
  'use strict';
  const NEED = Math.log(1.6), LEAST = 350, esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);

  /* Усилие за пределом масштаба: три щелчка колеса, два нажатия кнопки или щипок. fresh — новым движением: разгон, с которым
     доехали до края, не считается, иначе быстрое колесо выбрасывало бы с карты. show(0…1) — сколько уже набрано. */
  function push(o) {
    let acc = 0, t = 0, since = 0, last = 0;
    const off = () => { clearTimeout(t); acc = since = 0; o.show(0, false); };
    return {
      off,
      add(f, held) {
        const now = performance.now(), run = now - Math.max(last, o.pz.zoomed) < 260;
        clearTimeout(t); t = setTimeout(off, 1400);
        if (o.fresh && run && !since) { last = now; o.show(0, true); return; }
        last = now; if (!since) since = now;
        const k = Math.abs(Math.log(f)); acc = held ? Math.max(acc, k) : acc + k;
        if (acc >= NEED && now - since >= LEAST) { off(); o.done(); return; }
        o.show(Math.min(0.94, acc / NEED), true);
      },
    };
  }

  /* Плашка внизу карты; возвращает обработчик для pasts / onPast */
  function out(stage, pz, title, done) {
    const el = Object.assign(document.createElement('div'), { className: 'dip-out', hidden: true, innerHTML: `<span>Ещё дальше — ${esc(title)}</span><i></i>` });
    el.setAttribute('aria-hidden', 'true'); stage.append(el);
    const p = push({ pz, done, fresh: true, show(k, on) { el.hidden = !on; el.style.setProperty('--k', k); } });
    return (f, x, y, held) => (f < 1 ? p.add(f, held) : p.off());
  }

  const box = document.querySelector('[data-dip-up]'), up = box && JSON.parse(box.textContent), go = () => { location.href = up.url; };
  window.MapUp = {
    push, out,
    field(api) {                             // поле: во время боя случайное отдаление никуда не выбрасывает
      if (!up || api.root.dataset.as === 'tv') return;
      const f = out(api.stage, api.pz, up.title, go);
      api.past = (z, x, y, held) => { if (!(api.S.combat && api.S.combat.map === api.S.field.id)) f(z, x, y, held); };
      if (!api.stage.querySelector('.vtt-planbar')) api.stage.insertAdjacentHTML('beforeend', `<nav class="vtt-ui vtt-planbar" aria-label="Карта мира"><a href="${esc(up.url)}">← ${esc(up.title)}</a></nav>`);
    },
  };
  if (up && window.CampMap) CampMap.pasts.push(out(CampMap.wrap.querySelector('.cm-stage'), CampMap.pz, up.title, go));
})();
