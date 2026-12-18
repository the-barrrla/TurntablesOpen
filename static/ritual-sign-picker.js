/* Выбор знака кампании плитками, образец неба и знака, свои знаки: страница «Ритуал сбора», настройки кампании и окно
   «Знак кампании» у «Отряда» (шаблон _sign_picker.html). Сами знаки и расчёт неба — в ritual-signs.js, окно черчения —
   в ritual-sign-editor.js, файлы SVG — в ritual-sign-svg.js; здесь только страницы Мастера.
   Атрибуты набора плиток: data-submit — нажатая плитка сразу отправляет форму; data-blank — знака может не быть (на сайте
   тогда заглушка), ни одна плитка не нажата; data-shelf — куда сохранять свои знаки (иначе в адрес формы); data-local-drop —
   файлы SVG принимает только сам список, не вся страница; data-lazy — плитки строятся, когда окно с ними открыто. */
(function () {
  'use strict';
  const S = window.RitualSigns, E = window.RitualSignEditor, F = window.RitualSignSvg;
  if (!S) return;
  for (const def of window.RITUAL_DRAWN || []) { try { S.add(def); } catch { /* нечитаемый знак просто не показываем */ } }

  const now = document.querySelector('[data-sign-now]');
  if (now) {
    const id = S.has(now.dataset.signNow) ? now.dataset.signNow : S.DEFAULT;
    now.querySelector('.ritual-sign-prev').innerHTML = S.emblem(id);
    now.querySelector('b').textContent = S.name(id);
  }
  const box = document.querySelector('[data-sign-picker]');
  if (!box) return;
  const LATER = 'turntables.sign-notes';      // пояснения к файлам SVG, которые дождались новой страницы (см. load ниже)
  document.addEventListener('DOMContentLoaded', () => {
    try { const notes = JSON.parse(sessionStorage.getItem(LATER)) || []; sessionStorage.removeItem(LATER); notes.forEach(note => alert(note)); } catch { /* показывать нечего */ }
  });
  const dialog = box.hasAttribute('data-lazy') && box.closest('dialog');
  if (dialog && !dialog.open) {
    const watch = new MutationObserver(() => { if (dialog.open) { watch.disconnect(); picker(); } });
    watch.observe(dialog, {attributes: true, attributeFilter: ['open']});
  } else picker();

  function picker() {
  const form = box.form, input = box.querySelector('input[name=sign]'), tiles = box.querySelector('.lb-picker');
  const view = box.querySelector('.ritual-sign-view'), names = form.querySelector('[data-person-list]');
  const own = box.querySelector('[data-sign-own]'), edit = box.querySelector('[data-sign-edit]'), remove = box.querySelector('[data-sign-delete]');
  const submits = box.hasAttribute('data-submit'), blank = box.hasAttribute('data-blank');
  const shelf = E && E.server(box.dataset.shelf || form.getAttribute('action') || location.pathname, form.elements.csrf_token.value);
  const none = blank ? '' : S.DEFAULT;
  let current = S.has(input.value) ? input.value : none, buttons = {};
  // свои знаки, начерченные до того, как сайт стал показывать знак кампании, — их рисунок для сайта присылается здесь
  if (shelf) for (const def of window.RITUAL_DRAWN || []) if (def.marked === false && S.has(def.id)) shelf.mark(def);

  // Число участников: у готового сбора оно известно, при подготовке — сколько вписано имён.
  function count() {
    if (box.dataset.count) return Number(box.dataset.count);
    return names ? [...names.querySelectorAll('[data-person-name]')].filter(field => field.value.trim()).length : 0;
  }
  // Небо сбора и знак со звёздами для нынешнего числа участников.
  function show(id) {
    const made = S.sketch(count(), id), svg = view.querySelectorAll('svg');
    view.hidden = !made;
    if (!made) return;
    svg[0].innerHTML = made.sky;
    svg[1].innerHTML = made.sign;
  }
  const mine = () => S.list.find(s => s.id === current && s.drawn);
  function mark() {
    for (const id in buttons) buttons[id].setAttribute('aria-pressed', String(id === current));
    const sign = mine();
    own.hidden = !sign;
    if (!sign) return;
    edit.textContent = `Изменить знак «${sign.name}»`;
    remove.textContent = 'Удалить его';
  }
  function choose(id, submit) {
    current = input.value = id; mark(); show(current);
    input.dispatchEvent(new Event('change', {bubbles: true}));      // ссылка на репетицию узнаёт о новом выборе
    if (submit && submits) form.requestSubmit ? form.requestSubmit() : form.submit();
  }
  function tile(html, name, press) {
    const b = document.createElement('button');
    b.type = 'button'; b.className = 'lb-tile';
    b.innerHTML = `<span class="lb-prev ritual-sign-prev">${html}</span><span class="lb-name"></span>`;
    b.lastChild.textContent = name;
    b.addEventListener('click', press);
    tiles.appendChild(b);
    return b;
  }
  function build() {
    tiles.replaceChildren();
    buttons = {};
    // знака может не быть: первая плитка — «Без знака», на сайте тогда щит
    if (blank) {
      const b = buttons[''] = tile('<svg viewBox="-262 -252 524 500" aria-hidden="true" focusable="false"><path d="M0 -144L-128 -96V0C-128 64 -80 112 0 144C80 112 128 64 128 0V-96Z"/><path d="M-64 -32H64"/></svg>', 'Без знака', () => choose('', true));
      b.classList.add('ritual-sign-none');
      b.title = 'На сайте вместо знака будет щит';
    }
    for (const sign of S.list) {
      const b = buttons[sign.id] = tile(S.emblem(sign.id), sign.name, () => choose(sign.id, true));
      for (const type of ['pointerenter', 'focus']) b.addEventListener(type, () => show(sign.id));
      for (const type of ['pointerleave', 'blur']) b.addEventListener(type, () => show(current));
    }
    if (shelf) tile('<svg viewBox="-262 -252 524 500" aria-hidden="true" focusable="false"><path d="M0 -120V120M-120 0H120"/></svg>', 'Добавить свой знак', () => draw()).classList.add('ritual-sign-add');
    if (shelf && F) {
      const b = tile('<svg viewBox="-262 -252 524 500" aria-hidden="true" focusable="false"><path d="M0 110V-120M-90 -30L0 -120L90 -30M-130 60V170H130V60"/></svg>', 'Загрузить SVG', () => F.pick(load));
      b.classList.add('ritual-sign-add');
      b.title = 'Выберите один или несколько файлов SVG или перетащите их сюда: каждый станет новым знаком';
    }
    mark();
  }
  // Окно черчения: новый знак (за основу можно взять выбранный) или правка своего.
  function draw(sign) {
    E.open({
      count: count(), spare: E.spare(),
      name: sign && sign.name, strokes: sign && S.lines(sign.id), base: sign || !current ? null : {id: current, name: S.name(current)},
      async save(def) {
        const saved = await shelf.save({...def, id: sign && sign.id});
        S.add(saved);
        build(); choose(saved.id, !sign);
      }
    });
  }
  // Файлы SVG: каждый сразу становится знаком, выбранным остаётся последний. У готового сбора выбор тут же отправляется,
  // поэтому пояснения к файлам показываются уже на новой странице.
  async function load(files) {
    const {saved, notes} = await F.each(files, async def => { const made = await shelf.save(def); S.add(made); return made; });
    if (saved.length && submits && notes.length) { try { sessionStorage.setItem(LATER, JSON.stringify(notes)); } catch { /* пояснение просто не покажется */ } }
    else notes.forEach(note => alert(note));
    if (saved.length) { build(); choose(saved[saved.length - 1].id, true); }
  }
  if (shelf && F) {
    F.drop(tiles, load);
  }
  if (shelf && F && !box.hasAttribute('data-local-drop')) {
    const field = F.field(load);      // файл отпустили мимо списка: сайт спросит, что с ним сделать, и предложит знак
    field.dataset.dropTarget = 'Новый знак кампании|Линии файла станут знаком: в него сложатся звёзды в финале|u-download';
    document.body.append(field);
  }
  edit.addEventListener('click', () => draw(mine()));
  remove.addEventListener('click', async () => {
    const sign = mine();
    if (!sign || !confirm(`Удалить знак «${sign.name}»? Вернуть его будет нельзя.`)) return;
    try {
      await shelf.remove(sign.id);
      S.remove(sign.id);
      build(); choose(none, false);
    } catch (error) { alert(error.message); }
  });

  // Подготовка сбора: другая кампания — плитки показывают её знак (data-sign у пунктов списка кампаний).
  const camp = form.elements.cid;
  if (camp && camp.tagName === 'SELECT') camp.addEventListener('change', () => {
    const sign = camp.selectedOptions[0] && camp.selectedOptions[0].dataset.sign;
    choose(S.has(sign) ? sign : S.DEFAULT, false);
  });

  input.value = current;
  if (names) names.addEventListener('input', () => show(current));
  build(); show(current);
  }
})();
