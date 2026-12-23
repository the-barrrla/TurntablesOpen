/* Глоссарий правил в текстах.
   В контейнерах с data-gloss термины (состояния, действия, свойства оружия, «преимущество», «укрытие»…) становятся
   кнопками; нажатие открывает мини-карточку с коротким текстом и ссылкой в справочник. В каждом контейнере отмечается
   только первое упоминание термина — чтобы текст не пестрел. Новые тексты (подгруженная запись справочника, раздел
   ширмы) — событием document 'gloss:scan' с detail = элемент.
   Кнопка .gl-term с data-gl-card показывает свою готовую карточку — <template class="gl-card"> сразу после кнопки
   (пояснения к ресурсам трекера, templates/_tracker.html): тот же вид и то же поведение, без загрузки глоссария. */
(function () {
  var me = document.currentScript, url = me && me.dataset.url;
  if (!url) return;
  var terms = null, byId = {}, rx = null, forms = [], loading = null, pop = null, owner = null;
  var SKIP = 'a, button, summary, h1, h2, h3, h4, code, abbr, kbd, .gl-term, .rt-en, script, style, input, textarea, select, label, [data-gloss-skip]';

  function esc(s) { return s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'); }
  function load() {
    if (loading) return loading;
    var cached = null;
    try { cached = JSON.parse(sessionStorage.getItem('gloss:' + url) || 'null'); } catch (e) { cached = null; }
    loading = (cached ? Promise.resolve(cached) : fetch(url, { credentials: 'same-origin' }).then(function (r) { return r.json(); }).then(function (d) {
      try { sessionStorage.setItem('gloss:' + url, JSON.stringify(d)); } catch (e) { /* хранилище недоступно — не страшно */ }
      return d;
    })).then(function (d) {
      terms = d.terms; byId = {};
      terms.forEach(function (t) {
        byId[t.id] = t;
        t.forms.forEach(function (f) { forms.push({ f: f.replace(/=$/, ''), exact: /=$/.test(f), id: t.id }); });
      });
      forms.sort(function (a, b) { return b.f.length - a.f.length; });
      try {
        rx = new RegExp('(?<![\\p{L}])(?:' + forms.map(function (x) { return esc(x.f) + (x.exact ? '(?![\\p{L}])' : '\\p{L}*'); }).join('|') + ')', 'giu');
      } catch (e) { rx = null; }     // старый браузер без \p{L} и просмотра назад — без подсветки терминов
      return d;
    }).catch(function () { loading = null; });
    return loading;
  }

  function termOf(text) {
    var low = text.toLowerCase();
    for (var i = 0; i < forms.length; i++) {
      var x = forms[i];
      if (x.exact ? low === x.f : low.indexOf(x.f) === 0) return x.id;
    }
    return null;
  }

  function scan(box) {
    if (!rx || !box || box.hasAttribute('data-gloss-done')) return;
    box.setAttribute('data-gloss-done', '');
    var used = {}, walker = document.createTreeWalker(box, NodeFilter.SHOW_TEXT, {
      acceptNode: function (n) {
        if (!n.nodeValue.trim()) return NodeFilter.FILTER_REJECT;
        var p = n.parentElement;
        return p && p.closest(SKIP) && box.contains(p.closest(SKIP)) ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT;
      }
    });
    var nodes = [];
    while (walker.nextNode()) nodes.push(walker.currentNode);
    nodes.forEach(function (node) {
      var text = node.nodeValue, last = 0, m, frag = null;
      rx.lastIndex = 0;
      while ((m = rx.exec(text))) {
        var id = termOf(m[0]);
        if (!id || used[id]) continue;
        used[id] = true;
        frag = frag || document.createDocumentFragment();
        frag.appendChild(document.createTextNode(text.slice(last, m.index)));
        var b = document.createElement('button');
        b.type = 'button'; b.className = 'gl-term'; b.dataset.gl = id; b.textContent = m[0];
        b.setAttribute('aria-haspopup', 'dialog'); b.setAttribute('aria-expanded', 'false');
        frag.appendChild(b);
        last = m.index + m[0].length;
      }
      if (frag) { frag.appendChild(document.createTextNode(text.slice(last))); node.parentNode.replaceChild(frag, node); }
    });
  }

  function scanAll(scope) {
    var list = (scope || document).querySelectorAll ? (scope || document).querySelectorAll('[data-gloss]') : [];
    if (scope && scope.matches && scope.matches('[data-gloss]')) scan(scope);
    if (!list.length && !(scope && scope.matches && scope.matches('[data-gloss]'))) return;
    load().then(function () {
      if (scope && scope.matches && scope.matches('[data-gloss]')) scan(scope);
      Array.prototype.forEach.call(list, scan);
    });
  }

  function close(back) {
    if (!pop) return;
    pop.remove(); pop = null;
    if (owner) { owner.setAttribute('aria-expanded', 'false'); if (back) owner.focus(); }
    owner = null;
  }

  function cardOf(btn) {
    var tpl = btn.hasAttribute('data-gl-card') ? btn.nextElementSibling : null;
    return tpl && tpl.matches('template.gl-card') ? tpl : null;
  }

  function show(btn) {
    var card = cardOf(btn), t = card ? null : byId[btn.dataset.gl];
    if (!card && !t) return;
    if (owner === btn) { close(true); return; }
    close(false);
    owner = btn; btn.setAttribute('aria-expanded', 'true');
    pop = document.createElement('div');
    pop.className = 'gl-pop'; pop.setAttribute('role', 'dialog'); pop.setAttribute('aria-label', card ? btn.textContent.trim() : t.term);
    if (card) {
      pop.classList.add('gl-pop-card');
      pop.appendChild(card.content.cloneNode(true));
      pop.addEventListener('toggle', place, true);      // «Полный текст правил» раскрыли — карточка выросла
    } else {
      pop.innerHTML = '<p class="gl-pop-k"></p><p class="gl-pop-h"></p><p class="gl-pop-t"></p>' +
        '<p class="gl-pop-a"><a></a><button type="button" class="gl-pop-x" aria-label="Закрыть">×</button></p>';
      pop.querySelector('.gl-pop-k').textContent = t.group;
      pop.querySelector('.gl-pop-h').textContent = t.term;
      pop.querySelector('.gl-pop-t').textContent = t.text;
      var a = pop.querySelector('a');
      a.href = (terms && url.replace(/\.json.*$/, '')) + '/' + encodeURIComponent(t.id);
      a.textContent = 'В справочнике →';
    }
    pop.querySelector('.gl-pop-x').addEventListener('click', function () { close(true); });
    (btn.closest('dialog[open]') || document.body).appendChild(pop);
    place();
    (pop.querySelector('.gl-pop-a a') || pop.querySelector('.gl-pop-x')).focus({ preventScroll: true });
  }

  function place() {
    if (!pop || !owner) return;
    if (!owner.isConnected) { close(false); return; }     // трекер перерисовался — кнопки, к которой привязана карточка, больше нет
    var r = owner.getBoundingClientRect(), w = Math.min(pop.classList.contains('gl-pop-card') ? 360 : 320, window.innerWidth - 16);
    pop.style.width = w + 'px';
    var left = Math.max(8, Math.min(r.left, window.innerWidth - w - 8));
    pop.style.left = left + 'px';
    var h = pop.offsetHeight, below = r.bottom + 6;
    var top = below + h > window.innerHeight - 8 && r.top - h - 6 > 8 ? r.top - h - 6 : below;
    pop.style.top = Math.max(8, Math.min(top, window.innerHeight - h - 8)) + 'px';     // не ниже края экрана
  }

  document.addEventListener('click', function (e) {
    var b = e.target.closest('.gl-term');
    if (b) { e.preventDefault(); if (cardOf(b)) show(b); else load().then(function () { show(b); }); return; }
    if (pop && !pop.contains(e.target)) close(false);
  });
  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape' && pop) { e.stopPropagation(); e.preventDefault(); close(true); }
  }, true);
  window.addEventListener('resize', function () { close(false); });
  window.addEventListener('scroll', function () { if (pop) place(); }, true);
  document.addEventListener('gloss:scan', function (e) { scanAll(e.detail); });
  document.addEventListener('screen:saved', function (e) {       // Мастер поправил текст: подсказки берём заново
    if (!e.detail.gloss) return;
    close(false); url = e.detail.gloss; loading = null; forms = []; rx = null;
  });
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', function () { scanAll(); });
  else scanAll();
})();
