/* Окно «Шрифт»: все шрифты сайта образцами по группам и свои шрифты Мастера. Образец — сам текст надписи. Общее для надписей поверх
   карты (static/maplabels-edit.js) и редакторов миров и городов.
     MapFontPick.open({value, text, none, done(id, f)}) — none: строка «как у стиля карты», тогда done('')
     MapFontPick.button(id, none)                       — кнопка поля «Шрифт» с образцом
   Свой шрифт до отправки проверяет браузер: читается ли файл и есть ли в нём русские буквы. Хранит turntables/own_fonts.py. */
window.MapFontPick = (() => {
  'use strict';
  const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
  const ic = n => `<svg class="ic" aria-hidden="true"><use href="${(window.MUSIC && MUSIC.icons) || '/static/icons.svg'}#${n}"/></svg>`;
  const RUS = 'АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯабвгдеёжзийклмнопрстуфхцчшщъыьэюя', MAX = 10 * 1024 * 1024;
  let dlg = null, all = null, now = null, css = null, fresh = '';
  const list = () => MapFonts.list().then(j => (all = j));
  const csrf = () => { const i = document.querySelector('[data-csrf]'), h = document.querySelector('input[name=csrf_token]'); return (i && i.dataset.csrf) || (h && h.value) || ''; };
  const post = (url, f) => { const d = new FormData(); d.set('csrf_token', csrf()); for (const k in f) d.set(k, f[k]); return fetch(url, { method: 'POST', body: d, credentials: 'same-origin', headers: { 'X-Requested-With': 'fetch' } }).then(r => r.json()); };
  const say = (k, t) => window.Toast && Toast[k](t);
  function make() {
    dlg = document.createElement('dialog');
    dlg.className = 'modal modal-lg mf-dlg';
    dlg.setAttribute('aria-labelledby', 'mf-t');
    dlg.innerHTML = `<h2 id="mf-t">Шрифт</h2><div class="mf-list" data-mf-list></div><div class="row cm-dlg-foot"><button type="button" class="btn btn-ghost" data-close-dialog>Отмена</button><label class="btn btn-ghost mf-add">${ic('u-plus')} <span>Добавить свой шрифт</span><input type="file" class="sr-only" accept=".ttf,.otf,.woff,.woff2" multiple data-native></label><span class="help-wrap"><button type="button" class="help-q" aria-label="Подробнее" aria-expanded="false">?</button><span class="help-pop" role="note" hidden>TTF, OTF, WOFF или WOFF2, до 10 МБ. Жирный и курсив того же семейства встанут в один шрифт с обычным.</span></span></div>`;
    document.body.append(dlg);
    dlg.addEventListener('click', e => {
      const x = e.target.closest('[data-mf-del]'), b = e.target.closest('[data-mf]');
      if (x) return remove(x.dataset.mfDel);
      if (!b) return;
      const id = b.dataset.mf, done = now.done;
      dlg.close();
      done(id, id ? MapFonts.get(id) : null);
    });
    dlg.querySelector('input[type=file]').addEventListener('change', e => { const f = [...e.target.files]; e.target.value = ''; upload(f); });
  }
  const note = f => (!f.miss ? '' : f.miss.length > 40 ? 'русских букв нет' : 'нет букв: ' + f.miss.slice(0, 12).split('').join(' ') + (f.miss.length > 12 ? '…' : ''));
  function tile(f, text) {
    const own = f.k === 'own', sample = own && f.miss.length > 40 && /[а-яё]/i.test(text) ? 'Northern Mountains' : text;
    const b = `<button type="button" class="mf-tile${f.id === fresh ? ' fresh' : ''}" data-mf="${esc(f.id)}" aria-pressed="${f.id === now.value}"><span class="mf-s" style="font-family: ${esc(f.css)}">${esc(sample)}</span><small>${esc(f.n)}${note(f) ? ` <em>${ic('u-warning')}${esc(note(f))}</em>` : ''}</small></button>`;
    return own ? `<div class="mf-own">${b}<button type="button" class="icon-btn" data-mf-del="${esc(f.id)}" aria-label="Удалить шрифт" data-tip="Удалить шрифт">${ic('u-trash')}</button></div>` : b;
  }
  function fill() {
    const text = (now.text || '').trim().slice(0, 40) || 'Северные горы', box = dlg.querySelector('[data-mf-list]');
    MapFonts.load(all.fonts.filter(f => f.k === 'own').map(f => f.id));
    box.innerHTML = (now.none ? `<div class="mf-grid"><button type="button" class="mf-tile" data-mf="" aria-pressed="${!now.value}"><span class="mf-s mf-none">${esc(now.none)}</span></button></div>` : '') +
      all.kinds.map(([k, t]) => { const list = all.fonts.filter(f => f.k === k); return list.length ? `<h3>${esc(t)}</h3><div class="mf-grid">${list.map(f => tile(f, text)).join('')}</div>` : ''; }).join('');
  }

  /* ---------- свои шрифты ---------- */
  const own = list => { MapFonts.add(list); all.fonts = [...list, ...all.fonts.filter(f => f.k !== 'own')]; };
  /* каких русских букв нет: такую букву браузер берёт из запасного шрифта, и с разными запасными её ширина разная */
  function missing(fam) {
    const c = document.createElement('canvas').getContext('2d'), wide = (f, ch) => { c.font = `200px ${f}`; return c.measureText(ch).width; };
    return [...RUS].filter(ch => Math.abs(wide(`"${fam}", monospace`, ch) - wide(`"${fam}", serif`, ch)) > 0.01).join('');
  }
  async function check(file) {
    const fam = 'mf-check-' + Math.random().toString(36).slice(2), face = new FontFace(fam, await file.arrayBuffer());
    await face.load();
    document.fonts.add(face);
    try { return missing(fam); } finally { document.fonts.delete(face); }
  }
  async function upload(files) {
    if (!files.length) return;
    const b = dlg.querySelector('.mf-add'), bad = [], got = new Map();
    b.classList.add('busy'); b.setAttribute('aria-busy', 'true');
    for (const f of files) {
      let miss = '', j;
      if (f.size > MAX) { bad.push(`${f.name}: больше 10 МБ`); continue; }
      const head = new TextDecoder('latin1').decode(await f.slice(0, 4).arrayBuffer());
      if (['\0\x01\0\0', 'true', 'OTTO', 'wOFF', 'wOF2'].includes(head)) { try { miss = await check(f); } catch (e) { bad.push(`${f.name}: браузер не смог прочитать этот шрифт`); continue; } }
      try { j = await post('/fonts/own', { file: f, miss }); } catch (e) { j = { error: 'нет связи с сайтом' }; }
      if (j.ok) { own(j.fonts); got.set(j.font.id, j.font); } else bad.push(`${f.name}: ${j.error || 'не загрузился'}`);
    }
    b.classList.remove('busy'); b.removeAttribute('aria-busy');
    if (got.size) {
      const last = [...got.values()].pop(), lame = [...got.values()].filter(f => f.miss);
      fresh = last.id; fill();
      dlg.querySelector(`[data-mf="${last.id}"]`).scrollIntoView({ block: 'center', behavior: 'instant' });
      if (lame.length) say('info', `${lame.map(f => `«${f.n}»: ${note(f)}`).join('; ')}. Их место займёт шрифт «Georgia».`); else say('ok', got.size > 1 ? `Добавлено шрифтов: ${got.size}` : `Шрифт «${last.n}» добавлен.`);
    }
    if (bad.length) say('error', bad.join('. ').replace(/\.\.$/, '.'));
  }
  async function remove(id) {
    const f = MapFonts.get(id), q = `Удалить шрифт «${f.n}»? Надписи, сделанные им, останутся и запишутся шрифтом «${MapFonts.name(MapFonts.FIRST)}».`;
    if (!(await (window.sure ? window.sure(q, 'Удалить') : Promise.resolve(confirm(q))))) return;
    const j = await post(`/fonts/own/${id.slice(1)}/delete`, {}).catch(() => null);
    if (!j || !j.ok) return say('error', 'Нет связи с сайтом. Шрифт не удалён.');
    MapFonts.drop(id); own(j.fonts);
    if (now.value === id) { now.value = MapFonts.FIRST; now.done(MapFonts.FIRST, MapFonts.get(MapFonts.FIRST)); }
    fill();
  }

  async function open(o) {
    now = { ...o }; fresh = '';
    if (!dlg) make();
    try { await list(); } catch (e) { return say('error', 'Список шрифтов не загрузился. Попробуйте ещё раз.'); }
    if (!css) document.head.append((css = Object.assign(document.createElement('link'), { rel: 'stylesheet', href: all.all })));
    fill();
    dlg.showModal();
    const on = dlg.querySelector('[aria-pressed=true]');
    if (on) on.scrollIntoView({ block: 'center', behavior: 'instant' });
  }

  /* ---------- подпись на нарисованной карте: шрифт, цвет и обводка ----------
     fields(o) — разметка для карточки; wire(карточка, {get, text, edit, done}) — нажатия. В подписи: f — шрифт, ink — цвет букв,
     halo — цвет обводки ('' — без неё); чего нет, то решает стиль карты */
  const INKS = [['#2b1b0c', 'Чернила'], ['#ffffff', 'Белый'], ['#fff1c9', 'Кремовый'], ['#9c1f1f', 'Красный'], ['#1f4f78', 'Синий'], ['#23522c', 'Зелёный'], ['#8a5a12', 'Охра']];
  const HALOS = [['', 'Без обводки'], ['#fff4d8', 'Кремовая'], ['#ffffff', 'Белая'], ['#1a1208', 'Тёмная'], ['#dcecf5', 'Голубая'], ['#e4f0d2', 'Светло-зелёная']];
  const button = (id, none) => `<button type="button" class="ml-font" data-mf-font aria-label="Шрифт: ${esc(id && MapFonts.has(id) ? MapFonts.name(id) : none)}"><b${id && MapFonts.has(id) ? ` style="font-family: ${esc(MapFonts.stack(id))}">${esc(MapFonts.name(id))}` : ` class="mf-none">${esc(none)}`}</b>${ic('u-chev-r')}</button>`;
  function row(k, t, list, v) {
    const own = v && !list.some(q => q[0] === v), dot = (val, name, more, inner = '') => `<button type="button" class="ml-sw${more}" data-mf-c="${k}:${val}" style="--sw: ${val || 'transparent'}" aria-label="${name}" data-tip="${name}" aria-pressed="${val === 'auto' ? v === undefined : v === val}">${inner}</button>`;
    return `<div class="ml-c"><span>${t}</span><div class="ml-sws" role="group" aria-label="${t}">${dot('auto', 'Как у стиля карты', ' auto', 'А')}${list.map(([c, n]) => dot(c, n, c ? '' : ' none')).join('')}<label class="ml-sw own${own ? ' on' : ''}" data-tip="Свой цвет" style="--sw: ${own ? esc(v) : 'transparent'}">${ic('u-palette')}<input type="color" data-mf-c="${k}" value="${esc(v || '#ffffff')}" aria-label="Свой цвет"></label></div></div>`;
  }
  const lack = o => { const no = MapFonts.has(o.f) ? MapFonts.lacks(o.f, o.t || '') : ''; return no ? `<p class="ml-lack">${ic('u-warning')}${no.length > 6 ? 'В этом шрифте нет русских букв.' : 'Нет букв: ' + [...no].join(' ')}</p>` : ''; };
  const fields = o => `<div class="mf-card" data-mf-card><div class="ml-l"><span>Шрифт</span>${button(o.f, 'Как у карты')}</div>${lack(o)}${row('ink', 'Цвет', INKS, o.ink)}${row('halo', 'Обводка', HALOS, o.halo)}</div>`;
  function wire(el, h) {
    const again = () => { const c = el.querySelector('[data-mf-card]'), o = h.get(); if (c && o) c.outerHTML = fields(o); };
    const set = (o, k, v) => { h.edit(); if (v === undefined) delete o[k]; else o[k] = v; h.done(k === 'f' ? 0 : 60); };
    el.addEventListener('click', e => {
      const o = h.get(), f = e.target.closest('[data-mf-card] [data-mf-font]'), c = e.target.closest('button[data-mf-c]');
      if (!o) return;
      if (f) open({ value: o.f && MapFonts.has(o.f) ? o.f : '', text: o.t, none: 'Как у карты', done: async id => { await MapFonts.need([id]); set(o, 'f', id || undefined); again(); } });
      if (c) { const [k, v] = c.dataset.mfC.split(':'); set(o, k, v === 'auto' ? undefined : v); again(); }
    });
    el.addEventListener('input', e => { const o = h.get(); if (o && e.target.matches('input[data-mf-c]')) { set(o, e.target.dataset.mfC, e.target.value); const l = e.target.parentNode; l.classList.add('on'); l.style.setProperty('--sw', e.target.value); l.parentNode.querySelectorAll('[aria-pressed]').forEach(b => b.setAttribute('aria-pressed', false)); } });
  }
  /* шрифт всей карты: строка для боковой панели */
  const whole = id => `<div class="ml-l"><span>Шрифт названий</span>${button(id, 'Как у стиля')}</div>`;
  return { open, list, upload, fields, wire, whole, button };
})();
