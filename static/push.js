/* Push «Ваш ход!»: сообщение на телефон или компьютер, когда наступил ход вашего героя, а вкладка закрыта
   или экран погас. Подписка — на этом устройстве: переключатель в «Оформление → Сигналы» ([data-push-toggle])
   и кнопка в карточке «Ваш ход!» ([data-push-offer]). Нужны HTTPS и разрешение на уведомления;
   на iPhone — только когда сайт установлен на экран «Домой». Сервер — app.py (push_*), шифрование — turntables/webpush.py. */
(function () {
  'use strict';
  var CSRF = (window.LIVE || {}).csrf || '';
  // во встроенном окне приложения для Android службы push нет, даже если окно о ней сообщает
  var ok = !window.TurntablesApp && 'serviceWorker' in navigator && 'PushManager' in window && 'Notification' in window && window.isSecureContext;

  function b64(s) {
    var p = '='.repeat((4 - s.length % 4) % 4), raw = atob((s + p).replace(/-/g, '+').replace(/_/g, '/')), out = new Uint8Array(raw.length);
    for (var i = 0; i < raw.length; i++) out[i] = raw.charCodeAt(i);
    return out;
  }
  function post(url, data) {
    var fd = new FormData(); fd.set('csrf_token', CSRF);
    Object.keys(data || {}).forEach(function (k) { fd.set(k, data[k]); });
    return fetch(url, {method: 'POST', body: fd, credentials: 'same-origin'}).then(function (r) { return r.json().catch(function () { return {}; }); });
  }
  function reg() { return navigator.serviceWorker.ready; }
  function current() { return ok ? reg().then(function (r) { return r.pushManager.getSubscription(); }) : Promise.resolve(null); }

  function enable() {
    if (!ok) return Promise.reject(new Error('unsupported'));
    return Notification.requestPermission().then(function (p) {
      if (p !== 'granted') throw new Error('denied');
      return Promise.all([reg(), fetch('/push/key', {credentials: 'same-origin'}).then(function (r) { return r.json(); })]);
    }).then(function (x) {
      return x[0].pushManager.getSubscription().then(function (s) {
        return s || x[0].pushManager.subscribe({userVisibleOnly: true, applicationServerKey: b64(x[1].key)});
      });
    }).then(function (sub) { return post('/push/subscribe', {sub: JSON.stringify(sub)}); });
  }
  function disable() {
    return current().then(function (s) {
      if (!s) return;
      return post('/push/unsubscribe', {endpoint: s.endpoint}).then(function () { return s.unsubscribe(); });
    });
  }

  function why(e) {
    var m = String(e && e.message || '');
    if (m === 'denied') return 'Браузер запретил уведомления для сайта. Разрешите их в настройках сайта (значок замка у адреса).';
    if (m === 'unsupported') return unsupportedText();
    return 'Не получилось подписаться: нет связи со службой уведомлений браузера. Проверьте интернет и попробуйте ещё раз.';
  }
  function unsupportedText() {
    if (window.TurntablesApp) return 'В приложении Turntables уведомления пока не приходят. Пока приложение открыто, «Ваш ход!» звучит и вибрирует; чтобы экран не гас, включите «Не гасить экран». Для уведомлений откройте сайт в браузере телефона по https://.';
    if (!window.isSecureContext) return 'Уведомления работают только на защищённом адресе (https://).';
    if (/iPhone|iPad/.test(navigator.userAgent)) return 'На iPhone уведомления работают, когда сайт добавлен на экран «Домой» (Поделиться → На экран «Домой»).';
    return 'Этот браузер не поддерживает уведомления.';
  }

  // предложение в карточке «Ваш ход!» — только в первые OFFER_MAX ходов, где его могли увидеть; дальше — переключатель в «Сигналах»
  var OFFER_MAX = 3, OFFER_KEY = 'tt-push-offer-turns';
  function offerTurn(key) {
    var seen = [];
    try { seen = JSON.parse(localStorage.getItem(OFFER_KEY) || '[]'); } catch (e) {}
    if (!key || seen.indexOf(key) >= 0) return true;
    if (seen.length >= OFFER_MAX) return false;
    seen.push(key);
    try { localStorage.setItem(OFFER_KEY, JSON.stringify(seen)); } catch (e) {}
    return true;
  }

  function paint() {
    current().then(function (s) {
      var on = !!s;
      document.querySelectorAll('[data-push-toggle]').forEach(function (i) { i.checked = on; i.disabled = !ok; });
      document.querySelectorAll('[data-push-test]').forEach(function (b) { b.hidden = !on; });
      document.querySelectorAll('[data-push-offer]').forEach(function (b) {
        b.hidden = on || !ok || Notification.permission === 'denied' || !offerTurn(b.getAttribute('data-push-offer'));
      });
      document.querySelectorAll('[data-push-status]').forEach(function (p) {
        p.textContent = !ok ? unsupportedText() : on ? 'Включено на этом устройстве: «Ваш ход!» придёт, даже если вкладка закрыта или экран погас.'
          : Notification.permission === 'denied' ? 'Уведомления для сайта запрещены в браузере. Разрешите их в настройках сайта.' : '';
      });
    }).catch(function () {});
  }
  function say(text, kind) { if (window.Toast) window.Toast[kind || 'ok'](text); }

  document.addEventListener('change', function (e) {
    var t = e.target.closest && e.target.closest('[data-push-toggle]'); if (!t) return;
    t.disabled = true;
    (t.checked ? enable() : disable()).then(function () {
      say(t.checked ? 'Готово: «Ваш ход!» будет приходить на это устройство.' : 'Уведомления на этом устройстве выключены.');
    }).catch(function (err) { t.checked = false; say(why(err), 'error'); }).then(function () { t.disabled = false; paint(); });
  });
  document.addEventListener('click', function (e) {
    var o = e.target.closest && e.target.closest('[data-push-offer]');
    if (o) { o.disabled = true; enable().then(function () { say('Готово: следующий «Ваш ход!» придёт и при погасшем экране.'); })
      .catch(function (err) { say(why(err), 'error'); }).then(function () { o.disabled = false; paint(); }); return; }
    var tb = e.target.closest && e.target.closest('[data-push-test]');
    if (tb) post('/push/test').then(function (j) { say(j.ok ? 'Пробное уведомление отправлено, оно появится через пару секунд.' : 'Нет подписанных устройств.', j.ok ? 'ok' : 'warn'); });
  });
  document.addEventListener('live:refreshed', paint);
  window.Push = {supported: ok, enable: enable, disable: disable, paint: paint};
  paint();
})();
