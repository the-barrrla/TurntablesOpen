/* Лавка (turntables/shop.py): окно Мастера и окно игрока. Цены, остаток и деньги считает сервер; любое действие — POST, после него
   страница перечитывает себя и подменяет #shp-root. Корзина живёт в sessionStorage этой вкладки: по лавке и герою. */
(function () {
  'use strict';
  var doc = document, root = doc.getElementById('shp-root');
  if (!root) return;
  var busy = null, again = false, last = root.innerHTML, find = '', lines = false;
  var MONEY = [['зм', 100], ['см', 10], ['мм', 1]];

  function $(s, el) { return (el || root).querySelector(s); }
  function all(s, el) { return Array.prototype.slice.call((el || root).querySelectorAll(s)); }
  function csrf() { return (window.LIVE || {}).csrf || ''; }
  function clamp(v, lo, hi) { return Math.max(lo, Math.min(hi, v)); }
  function low(s) { return s.trim().toLowerCase().replace(/ё/g, 'е'); }
  function sure(b) { return !b.dataset.sure ? Promise.resolve(true) : window.sure ? window.sure(b.dataset.sure, b.dataset.sureYes) : Promise.resolve(confirm(b.dataset.sure)); }
  function money(cp) {
    var out = [];
    MONEY.forEach(function (m) { var n = Math.floor(cp / m[1]); cp -= n * m[1]; if (n) out.push(String(n).replace(/\B(?=(\d{3})+$)/g, '\u00a0') + '\u00a0' + m[0]); });
    return out.join(' ') || '0\u00a0мм';
  }

  function post(data) {
    var fd = data instanceof FormData ? data : new FormData();
    if (fd !== data) Object.keys(data).forEach(function (k) { [].concat(data[k]).forEach(function (v) { fd.append(k, v); }); });
    fd.set('csrf_token', csrf());
    return fetch(root.dataset.url, {method: 'POST', body: fd, credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}}).then(function (r) {
      return r.json().catch(function () { return {ok: false, error: r.status === 403 ? 'Это может только владелец героя или Мастер.' : 'Не получилось. Попробуйте ещё раз.'}; });
    }).catch(function () { return {ok: false, error: 'Нет связи с сайтом.'}; });
  }
  function say(text, id) {         // ошибка — в своей форме, а если её нет — всплывашкой
    var box = id && doc.getElementById(id), e = box && $('.shp-err', box);
    if (e) e.textContent = text || '';
    else if (text && window.Toast) Toast.error(text);
  }
  function send(data, id, b, done) {
    if (b) {
      if (b.getAttribute('aria-busy')) return Promise.resolve({ok: false});
      b.setAttribute('aria-busy', 'true');
    }
    return post(data).then(function (j) {
      if (b) b.removeAttribute('aria-busy');
      if (j.ok && done) done();
      return refresh().then(function () {
        say(j.ok ? '' : j.error || 'Не получилось.', id);
        if (j.ok && j.text && window.Toast) Toast.ok(j.text);
        return j;
      });
    });
  }

  /* ---------- перечитать себя: введённое, но не отправленное, и раскрытые описания остаются ---------- */
  function refresh() {
    if (busy) { again = true; return busy; }
    busy = fetch(location.href, {credentials: 'same-origin', cache: 'no-store'}).then(function (r) { return r.ok ? r.text() : Promise.reject(r.status); }).then(function (html) {
      var next = new DOMParser().parseFromString(html, 'text/html').getElementById('shp-root');
      if (!next) { location.reload(); return; }
      ['v', 'cp', 'hero', 'sid', 'url'].forEach(function (k) { if (next.dataset[k] === undefined) delete root.dataset[k]; else root.dataset[k] = next.dataset[k]; });
      if (next.innerHTML !== last) swap(next);
    }).catch(function () { /* следующее обновление попробует снова */ }).then(function () {
      busy = null;
      if (again) { again = false; return refresh(); }
    });
    return busy;
  }
  function roll(v) {               // бросок к100 живёт в адресе: окно перечитывает себя по нему
    var u = new URL(location.href);
    if (v) u.searchParams.set('roll', v); else u.searchParams.delete('roll');
    history.replaceState(history.state, '', u);
  }
  function dirty(el) {
    if (el.type === 'checkbox') return el.checked !== el.defaultChecked;
    if (el.tagName === 'SELECT') return !el.options[el.selectedIndex] || !el.options[el.selectedIndex].defaultSelected && el.selectedIndex > 0;
    return el.value !== el.defaultValue;
  }
  function swap(next) {
    var keep = {}, open = all('details[open][id]').map(function (d) { return d.id; }), act = doc.activeElement, focus = act && root.contains(act) ? act.id : '', y = window.scrollY;
    all('input[id], textarea[id], select[id]').forEach(function (el) {
      if (!/^shb-|^shp-find$/.test(el.id) && !('sent' in el.dataset) && dirty(el)) keep[el.id] = el.type === 'checkbox' ? el.checked : el.value;
    });
    last = next.innerHTML;
    root.innerHTML = last;
    Object.keys(keep).forEach(function (id) {
      var el = doc.getElementById(id);
      if (el && root.contains(el)) { if (el.type === 'checkbox') el.checked = keep[id]; else el.value = keep[id]; }
    });
    open.forEach(function (id) { var d = doc.getElementById(id); if (d) d.open = true; });
    ready();
    if (window.ItemPic) window.ItemPic.paint(root);
    var f = focus && doc.getElementById(focus);
    if (f && !f.disabled) f.focus({preventScroll: true});
    if (Math.abs(window.scrollY - y) > 1) window.scrollTo({left: window.scrollX, top: y, behavior: 'instant'});
  }

  /* ---------- корзина игрока ---------- */
  function key() { return 'shop-' + root.dataset.sid + '-' + root.dataset.hero; }
  function read() { try { return JSON.parse(sessionStorage.getItem(key())) || {}; } catch (e) { return {}; } }
  function write(c) { try { sessionStorage.setItem(key(), JSON.stringify(c)); } catch (e) { /* без хранилища корзина живёт до обновления */ } }
  function counts() { return all('li[data-good] input[type=number]'); }
  function cart() {
    var box = $('#shp-cart');
    if (!box) return;
    var sum = 0, n = 0, rows = [], have = +root.dataset.cp || 0;
    counts().forEach(function (i) {
      var li = i.closest('li'), v = +i.value || 0, per = +li.dataset.per;
      li.classList.toggle('in', v > 0);
      if (!v) return;
      sum += v * li.dataset.p; n += 1;
      rows.push([li.dataset.name + (per > 1 ? ', ' + per * v + '\u00a0шт.' : v > 1 ? ' ×' + v : ''), v * li.dataset.p]);
    });
    box.hidden = !n;
    $('[data-c=n]', box).textContent = n;
    $('[data-c=sum]', box).textContent = money(sum);
    var left = $('[data-c=left]', box), lack = sum > have;
    left.textContent = lack ? 'не хватает ' + money(sum - have) : 'останется ' + money(have - sum);
    left.classList.toggle('bad', lack);
    $('[data-shp-buy]', box).disabled = lack;
    var ul = $('#shp-lines');
    ul.textContent = '';
    rows.forEach(function (r) {
      var li = doc.createElement('li'), s = doc.createElement('span'), b = doc.createElement('b');
      s.textContent = r[0]; b.textContent = money(r[1]);
      li.append(s, b); ul.appendChild(li);
    });
    ul.hidden = !lines;
    $('[data-shp-lines]', box).setAttribute('aria-expanded', String(lines));
  }
  function save() {
    var c = {};
    counts().forEach(function (i) { if (+i.value > 0) c[i.closest('li').dataset.good] = +i.value; });
    write(c);
    cart();
  }
  function restore() {        // товар разобрали или его стало меньше — корзина ужимается сама
    if (!$('#shp-cart')) return;
    var c = read();
    counts().forEach(function (i) { i.value = clamp(+c[i.closest('li').dataset.good] || 0, 0, +i.max); });
    save();
  }
  function filter() {
    var q = low(find), any = false;
    all('[data-group]').forEach(function (g) {
      var some = false;
      all('li[data-good]', g).forEach(function (li) { var ok = !q || low(li.dataset.name).indexOf(q) >= 0; li.hidden = !ok; some = some || ok; });
      g.hidden = !some; any = any || some;
    });
    var none = $('#shp-none');
    if (none) none.hidden = any || !q;
  }
  function ready() {
    var f = $('#shp-find');
    if (f) { f.value = find; filter(); }
    restore();
  }

  /* ---------- нажатия ---------- */
  root.addEventListener('click', function (e) {
    var b = e.target.closest('button');
    if (!b) return;
    var d = b.dataset, li = b.closest('li'), hero = root.dataset.hero;
    if (d.shpMark) { send({action: 'markup', v: d.shpMark}); return; }          // наценка по отношению фракции
    if (d.shpStep) {
      var i = b.parentNode.querySelector('input'), v = clamp((parseInt(i.value, 10) || 0) + (+d.shpStep), +i.min, +i.max);
      if (String(v) === i.value) return;
      i.value = v;
      i.dispatchEvent(new Event('input', {bubbles: true}));
      if (i.dataset.shpSet) { clearTimeout(i._t); i._t = setTimeout(function () { set(i); }, 450); }
    } else if ('shpLines' in d) { lines = !lines; cart(); }
    else if ('shpBuy' in d) {
      var goods = all('li[data-good].in');
      send({action: 'buy', hero: hero, good: goods.map(function (x) { return x.dataset.good; }), n: goods.map(function (x) { return $('input[type=number]', x).value; }),
        p: goods.map(function (x) { return x.dataset.p; })}, 'shp-cart', b).then(function (j) { if (j.ok) { lines = false; write({}); restore(); } });
    } else if ('shpOfferit' in d) {
      var n = $('input[type=number]', li);
      send({action: 'offer', hero: hero, item: li.dataset.item, n: n ? n.value : 1}, '', b);
    } else if (d.shpBack) send({action: 'withdraw', hero: hero, offer: d.shpBack}, '', b);
    else if ('shpNoroll' in d) { roll(''); $('#shr-v').value = $('#shr-v').defaultValue; refresh(); }
    else if ('shpRefuse' in d) send({action: 'answer', v: 'refuse', offer: b.closest('form').dataset.shpOffer}, b.closest('form').id, b);
    else if ('shpDel' in d) send({action: 'del', good: li.dataset.good}, '', b);
    else if (d.shpAct) {
      sure(b).then(function (ok) {
        if (ok && d.shpAct === 'remove') post({action: 'remove'}).then(function (j) { if (j.ok) location.href = j.url; else say(j.error); });
        else if (ok) send({action: d.shpAct}, '', b);
      });
    }
  });

  // поле у Мастера сохраняется само: по уходу из поля, Enter или шагу
  function set(el) {
    var li = el.closest('li'), act = el.dataset.shpSet, data = {action: act, good: li ? li.dataset.good : ''};
    data[act === 'title' ? 'title' : 'v'] = el.type === 'checkbox' ? (el.checked ? '1' : '') : el.value;
    el.dataset.sent = '';
    send(data).then(function (j) {
      var now = doc.getElementById(el.id);
      if (!now) return;
      delete now.dataset.sent;
      if (j.ok) now.defaultValue = now.value;
      else now.focus();
    });
  }
  root.addEventListener('change', function (e) {
    var el = e.target;
    if (el.dataset.shpSet) { clearTimeout(el._t); set(el); }
    else if (el.closest('.shp-step')) { el.value = clamp(parseInt(el.value, 10) || 0, +el.min, +el.max); if (el.closest('li[data-good]')) save(); }
  });
  root.addEventListener('input', function (e) {
    var el = e.target;
    if (el.id === 'shp-find') { find = el.value; filter(); }
    else if (el.type === 'number' && el.closest('li[data-good]')) { say('', 'shp-cart'); save(); }
  });
  root.addEventListener('keydown', function (e) { if (e.key === 'Enter' && e.target.dataset.shpSet && e.target.type !== 'checkbox') e.target.blur(); });
  root.addEventListener('suggest-pick', function (e) {       // яд, которого отряд не знает: видимое имя подставлено; сотрут — игроки увидят настоящее
    var f = e.target.form, veil = ((e.detail || {}).f || {}).shown;
    f.dataset.veil = veil ? '1' : '';
    if (veil) $('#sha-more').open = true;
  });
  root.addEventListener('submit', function (e) {
    var f = e.target, fd = new FormData(f);
    if (f.method === 'post') return;            // новая лавка — обычная форма
    e.preventDefault();
    if (f.dataset.shpOffer) {
      fd.set('action', 'answer'); fd.set('offer', f.dataset.shpOffer);
      send(fd, f.id, e.submitter);
      return;
    }
    if (f.id === 'shp-roll') { roll(f.elements.roll.value.trim()); refresh(); return; }
    if (f.id === 'shp-got') {
      fd.set('action', 'roll'); fd.set('roll', f.dataset.roll);
      send(fd, f.id, e.submitter, function () { roll(''); $('#shr-v').value = $('#shr-v').defaultValue; });
      return;
    }
    var add = f.id === 'shp-add', veil = f.dataset.veil;
    fd.set('action', add ? 'add' : 'fill');
    if (veil && !f.elements.shown.value.trim()) fd.set('named', '1');
    send(fd, f.id, $('button:not([type=button])', f)).then(function (j) {
      if (!add) return;
      var now = doc.getElementById('shp-add');
      if (!j.ok) { now.dataset.veil = veil || ''; return; }
      now.reset();
      all('select', now).forEach(function (s) { s.dispatchEvent(new Event('change', {bubbles: true})); });
      $('#sha-more').open = false;
      $('#sha-n').focus();
    });
  });

  doc.addEventListener('item-pic:saved', function (e) { e.preventDefault(); refresh(); });      // картинку товара сменили (static/item-pic.js)
  doc.addEventListener('live-data', function (e) {
    var v = ((e.detail || {}).v || {})[root.dataset.cid];
    if (v !== undefined && String(v) !== root.dataset.v) refresh();
  });
  ready();
})();
