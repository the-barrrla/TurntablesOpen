/* Планшет игрока в репетиции нулевой сессии: zero.html показывает zero-tablet.html в рамке телефона.
   Рисует настоящая страница игрока (static/zero-player.js); здесь только то, что на сайте даёт сервер:
   состояние (/zero/state) и записка (/zero/slip) приходят от движка репетиции — window.parent.ZeroLab.
   Адреса lab:… на странице — вместо конструктора героя и листа: нажатие — шаг игрока в комнате создания героев.
   Адрес: zero-tablet.html?uid=<номер игрока> */
(function () {
  'use strict';
  const uid = Number(new URLSearchParams(location.search).get('uid')) || 0;
  const lab = () => { try { return parent !== window ? parent.ZeroLab || null : null; } catch (e) { return null; } };
  const root = document.getElementById('zp'), stage = document.getElementById('zp-stage');
  const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
  const L = lab(), sim = L && L.sim;
  root.dataset.home = location.pathname + location.search;          // «на главную» — этот же планшет заново

  // всплывающая строка вместо уведомлений сайта
  function toast(text, error) {
    document.querySelectorAll('.zt-toast').forEach(el => el.remove());
    const el = document.createElement('p');
    el.className = 'zt-toast' + (error ? ' is-error' : '');
    el.setAttribute('role', error ? 'alert' : 'status');
    el.textContent = text;
    document.body.append(el);
    setTimeout(() => el.remove(), 3400);
  }
  window.Toast = {ok: t => toast(t), error: t => toast(t, true)};

  if (sim) {
    document.getElementById('zt-title').textContent = sim.opts.title;
    document.getElementById('zt-sign').innerHTML = sim.opts.sign;
  }
  // новый прогон — плюс «Создать героя» показывается заново, как у игрока, впервые открывшего страницу
  try {
    const run = sim ? sim.run + ':' + uid : '';
    if (sessionStorage.getItem('zero-lab-run') !== run) { sessionStorage.removeItem('zero-entered'); sessionStorage.setItem('zero-lab-run', run); }
  } catch (e) { /* без памяти вкладки */ }

  // записки не идут: планшет ждёт и сам откроет страницу игрока, когда Мастер их откроет
  if (!sim || !sim.phase || sim.phase === 'done') {
    const done = sim && sim.phase === 'done';
    stage.innerHTML = '<div class="zt-rest"><h2>' + (done ? 'Нулевая сессия окончена' : 'Записки ещё не открыты') + '</h2><p>' +
      esc(done ? 'Игрок на обычном сайте: его герой — во вкладке «Отряд».' : 'Когда Мастер откроет записки, здесь появится страница игрока — та же, что на сайте.') + '</p></div>';
    const wait = setInterval(() => {
      const s = lab() && lab().sim;
      if (s && s.phase && s.phase !== 'done') { clearInterval(wait); location.reload(); }
    }, 500);
    return;
  }

  window.ZERO = {state: sim.playerState(uid), options: L.options || sim.choicesForPage()};

  // вместо сервера: ответы движка в той же форме, что у /zero/state и /zero/slip
  const reply = (data, status) => ({ok: !status || status < 400, status: status || 200, redirected: false, url: '', json: async () => data});
  const real = window.fetch.bind(window);
  window.fetch = async (url, options = {}) => {
    const now = lab();
    if (url === 'lab:state') return now && now.sim ? reply(now.sim.playerState(uid)) : reply({}, 403);
    if (url === 'lab:slip') {
      if (!now) return reply({error: 'Репетиция закрыта.'}, 409);
      const r = now.tablet(uid, Object.fromEntries(new URLSearchParams(String(options.body || ''))));
      return r.ok ? reply(now.sim.playerState(uid)) : reply({error: r.error}, 409);
    }
    return real(url, options);
  };

  // конструктор и лист героя в репетиции не открываются: нажатие на них — шаг игрока
  document.addEventListener('click', e => {
    const a = e.target.closest('a[href^="lab:"]');
    if (!a) return;
    e.preventDefault();
    const now = lab();
    const r = now ? now.hero(uid, a.getAttribute('href')) : {ok: false, error: 'Репетиция закрыта.'};
    if (r.say) toast(r.say);
    if (!r.ok && r.error) toast(r.error, true);
    document.dispatchEvent(new Event('visibilitychange'));          // страница перечитывает состояние сразу
  }, true);
})();
