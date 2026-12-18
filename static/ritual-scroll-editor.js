/* Настройка свитков-приглашений: тексты, рисунок, что показывать на свитке и свои надписи, которые ставятся куда угодно.
   Страница печати — templates/ritual_invites.html, хранит и проверяет настройку сервер (turntables/ritual_live.py,
   scroll_clean). Рисунок «кусочек знака» и слова заставки — static/ritual-scrolls.js, знак кампании — ritual-signs.js.

   RitualScrollEditor.start(cfg) — применить настройку ко всем свиткам и, если на странице есть панель, оживить её.
   cfg: {scroll: настройка с сервера, intro, sign, rid, csrf, save: адрес сохранения}. */
(function () {
  'use strict';
  const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));
  const round2 = v => Math.round(v * 100) / 100;
  const TEXTS = ['title', 'lead', 'caption', 'foot'];
  const SHOW = ['creds', 'qr', 'addr', 'number'];
  const MAX_BOXES = 24;
  const SIGN_CAPTION = 'Знак отряда';

  function start(cfg) {
    const R = window.RitualScrolls, S = window.RitualSigns;
    const cards = [...document.querySelectorAll('.scroll')];
    if (!cards.length || !R) return;
    const st = cfg.scroll, scene = R.get(cfg.intro);
    // обычные тексты — как свиток пришёл с сервера, до настройки
    const plain = {title: cards[0].querySelector('header h1').textContent, foot: cards[0].querySelector('.foot-text').textContent};
    const fallback = key => key === 'title' ? plain.title : key === 'foot' ? plain.foot : key === 'lead' ? scene.lead
      : st.picture === 'sign' ? SIGN_CAPTION : scene.caption;
    const text = key => st[key].text == null ? fallback(key) : st[key].text;
    let editing = false, picked = null;

    // ---- Свиток ------------------------------------------------------------------------------------------------------
    function picture(card) {
      const sky = card.querySelector('.sky'), seat = Number(card.dataset.seat);
      sky.hidden = st.picture === 'none';
      if (st.picture === 'none') return;
      if (st.picture === 'sign' && S) {
        sky.querySelector('svg').outerHTML = S.emblem(cfg.sign);
        const svg = sky.querySelector('svg');
        svg.classList.add('emblem');
        svg.removeAttribute('aria-hidden');
        svg.setAttribute('role', 'img');
        svg.setAttribute('aria-label', 'Знак кампании');
        return;
      }
      const h = S ? scene.draw(cards.length, cfg.sign, seat) : '';
      sky.querySelector('svg').outerHTML = `<svg viewBox="-330 -330 660 660" role="img" aria-label="${scene.label}">${h}</svg>`;
    }

    function paint(el, box) {
      Object.assign(el.style, {
        left: box.x + '%', top: box.y + '%', width: box.w + '%', fontSize: box.size + 'pt', textAlign: box.align,
        fontWeight: box.bold ? '700' : '400', fontStyle: box.italic ? 'italic' : 'normal'
      });
      el.querySelector('.note-text').textContent = box.text;
      el.classList.toggle('empty', !box.text.trim());
      el.classList.toggle('picked', !!picked && picked.id === box.id);
      el.tabIndex = editing ? 0 : -1;
      if (editing) {
        el.setAttribute('role', 'button');
        el.setAttribute('aria-label', 'Надпись «' + (box.text.trim() || 'пустая') + '»: стрелки двигают, Enter — править текст');
      } else {
        el.removeAttribute('role');
        el.removeAttribute('aria-label');
      }
    }

    function notes(card) {
      const uid = Number(card.dataset.uid), keep = new Set();
      for (const box of st.boxes) {
        if (box.seat != null && box.seat !== uid) continue;
        keep.add(box.id);
        let el = card.querySelector(`.note[data-id="${box.id}"]`);
        if (!el) {
          el = document.createElement('div');
          el.className = 'note';
          el.dataset.id = box.id;
          el.innerHTML = '<span class="note-text"></span><span class="grip" aria-hidden="true"></span>';
          card.append(el);
          if (panel) bind(el, card);
        }
        paint(el, box);
      }
      card.querySelectorAll('.note').forEach(el => { if (!keep.has(el.dataset.id)) el.remove(); });
    }

    function apply(card) {
      const h1 = card.querySelector('header h1'), lead = card.querySelector('header p'), cap = card.querySelector('.sky small');
      h1.textContent = text('title');
      h1.hidden = !st.title.on || !text('title');
      lead.textContent = text('lead');
      lead.hidden = !st.lead.on || !text('lead');
      card.querySelector('header').hidden = h1.hidden && lead.hidden;
      cap.textContent = text('caption');
      cap.hidden = !st.caption.on || !text('caption');
      const creds = card.querySelector('.creds');
      creds.querySelector('dl').hidden = !st.creds;
      creds.querySelector('.qrbox').hidden = !st.qr;
      creds.hidden = !st.creds && !st.qr;
      creds.classList.toggle('one', st.creds !== st.qr);
      card.classList.toggle('no-pic', st.picture === 'none');
      card.classList.toggle('no-creds', creds.hidden);
      const foot = card.querySelector('.foot-text'), addr = card.querySelector('.addr'), num = card.querySelector('.seat');
      foot.textContent = text('foot');
      foot.hidden = !st.foot.on || !text('foot');
      addr.hidden = !st.addr;
      num.hidden = !st.number;
      card.querySelector('footer').hidden = foot.hidden && addr.hidden && num.hidden;
      notes(card);
    }

    const all = () => cards.forEach(apply);
    const panel = document.getElementById('scroll-editor');
    if (st.picture !== 'part') cards.forEach(picture);
    all();
    if (!panel) return;

    // ---- Сохранение: сразу после правки, без кнопки -------------------------------------------------------------------
    const status = panel.querySelector('[role=status]');
    let timer = 0, pending = false, saving = false;
    const say = (words, bad) => { status.textContent = words; status.classList.toggle('bad', !!bad); };
    const form = () => {
      const f = new FormData();
      f.append('csrf_token', cfg.csrf);
      f.append('action', 'scroll');
      f.append('rid', cfg.rid);
      f.append('scroll', JSON.stringify(st));
      return f;
    };
    function changed() {
      pending = true;
      say('Сохраню через миг…');
      clearTimeout(timer);
      timer = setTimeout(save, 600);
    }
    async function save() {
      if (saving) { timer = setTimeout(save, 300); return; }
      saving = true;
      pending = false;
      say('Сохраняю…');
      try {
        const r = await fetch(cfg.save, {method: 'POST', body: form(), credentials: 'same-origin'});
        if (!r.ok) throw new Error('save');
        say(pending ? 'Сохраню через миг…' : 'Сохранено');
      } catch (e) {
        pending = true;
        say('Не сохранилось. Проверьте связь — попробую снова при следующей правке.', true);
      }
      saving = false;
    }
    addEventListener('pagehide', () => { if (pending) navigator.sendBeacon(cfg.save, form()); });

    // ---- Панель ------------------------------------------------------------------------------------------------------
    const toggle = document.querySelector('[data-edit-toggle]');
    function setEditing(on) {
      editing = on;
      panel.hidden = !on;
      document.body.classList.toggle('editing', on);
      toggle.setAttribute('aria-expanded', String(on));
      if (!on) picked = null;
      boxPanel();
      all();
      if (on) panel.querySelector('h2').focus();
    }
    toggle.hidden = false;
    toggle.addEventListener('click', () => setEditing(!editing));
    panel.querySelector('[data-close]').addEventListener('click', () => { setEditing(false); toggle.focus(); });

    const syncs = [];
    const sync = () => syncs.forEach(f => f());
    panel.querySelectorAll('[data-text]').forEach(row => {
      const key = row.dataset.text, on = row.querySelector('[data-on]'), input = row.querySelector('[data-value]'),
        reset = row.querySelector('[data-reset]');
      syncs.push(() => {
        on.checked = st[key].on;
        if (document.activeElement !== input) input.value = text(key);
        input.disabled = !st[key].on;
        reset.hidden = st[key].text == null;
      });
      on.addEventListener('change', () => { st[key].on = on.checked; sync(); all(); changed(); });
      input.addEventListener('input', () => { st[key].text = input.value; reset.hidden = false; all(); changed(); });
      reset.addEventListener('click', () => { st[key].text = null; input.value = text(key); sync(); all(); changed(); });
    });
    panel.querySelectorAll('input[name=ed-picture]').forEach(radio => {
      syncs.push(() => { radio.checked = radio.value === st.picture; });
      radio.addEventListener('change', () => {
        if (!radio.checked) return;
        st.picture = radio.value;
        cards.forEach(picture);
        sync();
        all();
        changed();
      });
    });
    panel.querySelectorAll('[data-show]').forEach(box => {
      const key = box.dataset.show, warn = panel.querySelector(`[data-warn="${key}"]`);
      syncs.push(() => { box.checked = st[key]; if (warn) warn.hidden = st[key]; });
      box.addEventListener('change', () => { st[key] = box.checked; sync(); all(); changed(); });
    });

    // ---- Свои надписи ------------------------------------------------------------------------------------------------
    const editor = panel.querySelector('[data-box]'), area = editor.querySelector('[data-box-text]'),
      size = editor.querySelector('[data-box-size]'), where = editor.querySelector('[data-box-seat]'),
      bold = editor.querySelector('[data-bold]'), italic = editor.querySelector('[data-italic]'),
      aligns = [...editor.querySelectorAll('[data-align]')], add = panel.querySelector('[data-add]');
    const find = id => st.boxes.find(b => b.id === id);
    const paintAll = box => document.querySelectorAll(`.note[data-id="${box.id}"]`).forEach(el => paint(el, box));
    const newId = () => { let id; do id = Math.random().toString(36).slice(2, 10); while (!/^[a-z0-9]{1,12}$/.test(id) || find(id)); return id; };
    for (const card of cards) {
      const opt = document.createElement('option');
      opt.value = card.dataset.uid;
      opt.textContent = 'Только на свитке № ' + (Number(card.dataset.seat) + 1);
      where.append(opt);
    }

    function boxPanel() {
      const box = picked && find(picked.id);
      editor.hidden = !box;
      add.disabled = st.boxes.length >= MAX_BOXES;
      document.querySelectorAll('[data-add-here]').forEach(b => { b.disabled = add.disabled; });
      if (!box) return;
      if (document.activeElement !== area) area.value = box.text;
      if (document.activeElement !== size) size.value = box.size;
      where.value = box.seat == null ? '' : String(box.seat);
      bold.setAttribute('aria-pressed', String(box.bold));
      italic.setAttribute('aria-pressed', String(box.italic));
      aligns.forEach(b => b.setAttribute('aria-pressed', String(b.dataset.align === box.align)));
    }
    function pick(id) {
      picked = id ? {id} : null;
      boxPanel();
      document.querySelectorAll('.note').forEach(el => el.classList.toggle('picked', !!picked && el.dataset.id === picked.id));
    }
    function addBox(seat) {
      if (st.boxes.length >= MAX_BOXES) { say(`Надписей не больше ${MAX_BOXES}.`, true); return; }
      // новая надпись встаёт в свободную полосу над нижней строкой, следующие — чуть ниже, чтобы не лечь друг на друга
      const n = st.boxes.length % 3;
      const box = {id: newId(), text: 'Новая надпись', x: 30, y: 69 + n * 6, w: 40, size: 14, align: 'center', bold: false, italic: false,
        seat: seat == null ? null : seat};
      st.boxes.push(box);
      all();
      pick(box.id);
      area.focus();
      area.select();
      changed();
    }
    add.addEventListener('click', () => addBox(null));
    area.addEventListener('input', () => { const box = find(picked.id); box.text = area.value.slice(0, 600); paintAll(box); changed(); });
    size.addEventListener('input', () => {
      const box = find(picked.id), v = Number(size.value);
      if (!Number.isFinite(v)) return;
      box.size = clamp(Math.round(v), 6, 40);
      paintAll(box);
      changed();
    });
    size.addEventListener('change', () => { size.value = find(picked.id).size; });
    aligns.forEach(b => b.addEventListener('click', () => { const box = find(picked.id); box.align = b.dataset.align; paintAll(box); boxPanel(); changed(); }));
    bold.addEventListener('click', () => { const box = find(picked.id); box.bold = !box.bold; paintAll(box); boxPanel(); changed(); });
    italic.addEventListener('click', () => { const box = find(picked.id); box.italic = !box.italic; paintAll(box); boxPanel(); changed(); });
    where.addEventListener('change', () => { const box = find(picked.id); box.seat = where.value ? Number(where.value) : null; all(); changed(); });
    editor.querySelector('[data-box-delete]').addEventListener('click', () => {
      st.boxes = st.boxes.filter(b => b.id !== picked.id);
      pick(null);
      all();
      changed();
      add.focus();
    });

    // надпись двигают мышью или пальцем, ширину меняют за правый край, стрелками — с клавиатуры
    function bind(el, card) {
      el.addEventListener('pointerdown', e => {
        if (!editing || e.button > 0) return;
        const box = find(el.dataset.id);
        if (!box) return;
        e.preventDefault();
        e.stopPropagation();
        el.focus({preventScroll: true});
        pick(box.id);
        const rect = card.getBoundingClientRect(), sizing = !!e.target.closest('.grip');
        const from = {x: e.clientX, y: e.clientY, bx: box.x, by: box.y, bw: box.w};
        let moved = false;
        el.setPointerCapture(e.pointerId);
        const move = ev => {
          if (!moved && Math.hypot(ev.clientX - from.x, ev.clientY - from.y) < 3) return;
          moved = true;
          const dx = (ev.clientX - from.x) / rect.width * 100, dy = (ev.clientY - from.y) / rect.height * 100;
          if (sizing) box.w = round2(clamp(from.bw + dx, 5, 100 - box.x));
          else {
            box.x = round2(clamp(from.bx + dx, 0, Math.min(95, 100 - box.w)));
            box.y = round2(clamp(from.by + dy, 0, 95));
          }
          paintAll(box);
        };
        const up = () => {
          el.removeEventListener('pointermove', move);
          el.removeEventListener('pointerup', up);
          el.removeEventListener('pointercancel', up);
          if (moved) changed();
        };
        el.addEventListener('pointermove', move);
        el.addEventListener('pointerup', up);
        el.addEventListener('pointercancel', up);
      });
      el.addEventListener('focus', () => { if (editing && (!picked || picked.id !== el.dataset.id)) pick(el.dataset.id); });
      el.addEventListener('keydown', e => {
        if (!editing) return;
        if (e.key === 'Enter') { e.preventDefault(); area.focus(); return; }
        const step = e.shiftKey ? 2 : .5, box = find(el.dataset.id);
        const d = {ArrowLeft: [-step, 0], ArrowRight: [step, 0], ArrowUp: [0, -step], ArrowDown: [0, step]}[e.key];
        if (!d || !box) return;
        e.preventDefault();
        box.x = round2(clamp(box.x + d[0], 0, Math.min(95, 100 - box.w)));
        box.y = round2(clamp(box.y + d[1], 0, 95));
        paintAll(box);
        changed();
      });
    }
    cards.forEach(card => {
      card.addEventListener('pointerdown', e => { if (editing && !e.target.closest('.note')) pick(null); });
      // над каждым свитком в режиме настройки — его номер и надпись только для него
      const bar = document.createElement('div');
      bar.className = 'edit-bar';
      bar.innerHTML = `<span>Свиток № ${Number(card.dataset.seat) + 1}</span><button type="button" data-add-here>＋ Надпись только на этом свитке</button>`;
      bar.querySelector('button').addEventListener('click', () => addBox(Number(card.dataset.uid)));
      card.before(bar);
    });

    const resetAll = panel.querySelector('[data-reset-all]'), resetWords = resetAll.textContent;
    resetAll.addEventListener('click', () => {
      if (!resetAll.dataset.sure) {
        resetAll.dataset.sure = '1';
        resetAll.textContent = 'Точно вернуть? Нажмите ещё раз';
        setTimeout(() => { delete resetAll.dataset.sure; resetAll.textContent = resetWords; }, 4000);
        return;
      }
      delete resetAll.dataset.sure;
      resetAll.textContent = resetWords;
      TEXTS.forEach(key => { st[key] = {on: true, text: null}; });
      SHOW.forEach(key => { st[key] = true; });
      st.picture = 'part';
      st.boxes = [];
      pick(null);
      cards.forEach(picture);
      sync();
      all();
      changed();
    });

    sync();
    boxPanel();
    say('Правки сохраняются сами');
  }

  window.RitualScrollEditor = {start};
})();
