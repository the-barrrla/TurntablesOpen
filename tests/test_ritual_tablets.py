"""Ритуал сбора, планшеты: тихий режим (звук только с телевизора), вход запоминается, страница годится как приложение."""
import re
from common import A, client, ok, q, tok, x

gm = client("master", admin=True)
cid = q("SELECT id FROM campaigns")[0]["id"]


def manage(action, **values):
    return gm.post("/admin/ritual", data=dict(action=action, csrf_token=gm.t, **values))


def tickets():
    return re.findall(r'<code>(r-[a-z0-9]+)</code>.*?<code>([a-z0-9-]+)</code>', gm.get("/admin/ritual").text, re.S)


def enter(alias, password):
    c = A.app.test_client()
    r = c.post("/login", data=dict(csrf_token=tok(c.get("/login").text), username=alias, password=password))
    return c, r


manage("prepare", cid=cid, names="Федя\nТоня\nЗоя\nНина")
rid = q("SELECT id FROM ritual_run")[0]["id"]
ok('name="quiet"' in gm.get("/admin/ritual").text, "перед стартом Мастер может выбрать тихие планшеты")
tk = tickets()
manage("start", rid=rid, quiet="1")
c, r = enter(*tk[0])
cookie = next(h for h in r.headers.getlist("Set-Cookie") if h.startswith("session="))
ok("Expires=" in cookie, "вход участника запоминается: закрытый браузер планшета не выбрасывает из сбора")
page = c.get("/ritual").text
ok('data-quiet="1"' in page and c.get("/ritual/state").json["quiet"] is True, "тихий режим: планшету сказано молчать")
ok('rel="manifest"' in page and 'mobile-web-app-capable' in page, "страница ожидания — как приложение на весь экран")
ok(c.get("/manifest.webmanifest").status_code == 200, "манифест приложения участнику отдаётся, а не уводит на страницу ритуала")
login_page = A.app.test_client().get("/login").text
ok('rel="manifest"' in login_page and "requestFullscreen" in login_page and "pointer: coarse" in login_page,
   "вход на планшете разворачивается на весь экран, на компьютере — нет")
manage("quiet", rid=rid)
ok(c.get("/ritual/state").json["quiet"] is False and 'data-quiet="0"' in c.get("/ritual").text, "Мастер включил звук на планшетах на ходу")
ok("Планшеты: звук включён" in gm.get("/admin/ritual").text, "состояние звука видно Мастеру")
x("UPDATE tv_screen SET common_sound_only=1 WHERE id=1") if q("SELECT 1 FROM tv_screen WHERE id=1") else x("INSERT INTO tv_screen (id, common_sound_only) VALUES (1, 1)")
ok(c.get("/ritual/state").json["quiet"] is True, "на сайте включено «звук только на телевизоре» — планшеты молчат")
ok("планшеты молчат в любом случае" in gm.get("/admin/ritual").text, "Мастеру это объяснено")
x("UPDATE tv_screen SET common_sound_only=0 WHERE id=1")

# обычный вход без «Запомнить меня» по-прежнему не запоминается
plain = client("plain")
p = A.app.test_client()
manage("cancel", rid=rid)
r = p.post("/login", data=dict(csrf_token=tok(p.get("/login").text), username="plain", password="secret12"))
ok("Expires=" not in next(h for h in r.headers.getlist("Set-Cookie") if h.startswith("session=")), "обычный вход без галочки не запоминается")

# скрипт планшета: тишина, экран не гаснет, мягкий финал при «меньше движения»
js = open(A.os.path.join(A.app.static_folder, "ritual-player.js"), encoding="utf-8").read()
ok("if(quiet)return" in js and "wakeLock" in js and "d.quiet" in js, "скрипт планшета: тихий режим и «не гасить экран»")
print("ALL OK")
