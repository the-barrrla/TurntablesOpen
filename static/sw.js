/* Сервис-воркер Turntables: делает сайт устанавливаемым на телефон.
   Страницы и данные всегда берутся с сервера (игра живая), из кэша — только оформление и скрипты.
   Без связи с сервером показывается страница «Нет связи». */
var CACHE = 'turntables-static-v2';      // v2 (18.12.2026): выбросить застрявшие старые звуки
var OFFLINE = '/offline';

self.addEventListener('install', function (e) {
  e.waitUntil(caches.open(CACHE).then(function (c) { return c.add(OFFLINE); }).then(function () { return self.skipWaiting(); }));
});
self.addEventListener('activate', function (e) {
  e.waitUntil(caches.keys().then(function (keys) {
    return Promise.all(keys.filter(function (k) { return k !== CACHE; }).map(function (k) { return caches.delete(k); }));
  }).then(function () { return self.clients.claim(); }));
});
/* Push «Ваш ход!» (app.py → push_turn_check): уведомление и переход к бою по нажатию */
self.addEventListener('push', function (e) {
  var d = {};
  try { d = e.data ? e.data.json() : {}; } catch (x) { d = {body: e.data && e.data.text()}; }
  e.waitUntil(self.registration.showNotification(d.title || 'Ваш ход!', {
    body: d.body || '', tag: d.tag || 'turn', renotify: true, icon: '/static/icons/icon-192.png', badge: '/static/icons/icon-192.png',
    vibrate: [180, 90, 180, 90, 320], data: {url: d.url || '/'}
  }));
});
self.addEventListener('notificationclick', function (e) {
  e.notification.close();
  var url = new URL((e.notification.data && e.notification.data.url) || '/', self.location.origin).href;
  e.waitUntil(self.clients.matchAll({type: 'window', includeUncontrolled: true}).then(function (list) {
    for (var i = 0; i < list.length; i++) {
      var c = list[i];
      if (new URL(c.url).pathname === new URL(url).pathname && 'focus' in c) { if ('navigate' in c) c.navigate(url); return c.focus(); }
    }
    return self.clients.openWindow(url);
  }));
});

self.addEventListener('fetch', function (e) {
  var req = e.request, url = new URL(req.url);
  if (req.method !== 'GET' || url.origin !== location.origin) return;
  if (req.mode === 'navigate') {
    e.respondWith(fetch(req).catch(function () { return caches.match(OFFLINE); }));
    return;
  }
  if (url.pathname.indexOf('/static/') !== 0 || /\.json$/.test(url.pathname)) return;
  // оформление, скрипты, иконки с версией в адресе (?v=…): из кэша — новая версия файла приходит под новым адресом
  if (url.searchParams.has('v')) {
    e.respondWith(caches.open(CACHE).then(function (c) {
      return c.match(req).then(function (hit) {
        return hit || fetch(req).then(function (r) { if (r.status === 200) c.put(req, r.clone()).catch(function () {}); return r; });
      });
    }));
    return;
  }
  // файлы без версии — звуки (адрес собирает static/fx-picks.js), картинки из CSS: сначала с сервера, кэш — только без связи.
  // Раньше и они брались из кэша навсегда: пересобранные звуки не доходили до браузера, играли старые копии.
  e.respondWith(fetch(req).then(function (r) {
    if (r.status === 200) { var copy = r.clone(); caches.open(CACHE).then(function (c) { return c.put(req, copy); }).catch(function () {}); }
    return r;
  }).catch(function () {
    return caches.match(req).then(function (hit) { return hit || Response.error(); });
  }));
});
