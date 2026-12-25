"""Простое открытие адреса ничего не создаёт (IN-06). «Черновик рекапа из лога» и «Подготовка сессии» заводили строку
сессии по GET. Такой адрес запрашивает и картинка: игрок пишет в журнал отряда ![](/campaign/1/log/recap/999999),
Мастер открывает журнал — и в кампании «сыграна» сессия № 999999. Теперь запись появляется только из отправленной
формы, а картинке из текста человека свой адрес разрешён, лишь если по нему лежит файл (turntables/md_images.py)."""
import re

from common import *
import seed
from turntables import md_images as M

gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
cid = seed.cid


def sessions():
    return [(r["number"], r["status"]) for r in q("SELECT number, status FROM sessions WHERE campaign_id = ? ORDER BY id", (cid,))]


def planned():
    return [r["id"] for r in q("SELECT id FROM sessions WHERE campaign_id = ? AND status = 'planned' ORDER BY id", (cid,))]


# ---------- сценарий находки: картинка в журнале отряда ----------
before = sessions()
body = f"Смотрите, что нашёл: ![карта](/campaign/{cid}/log/recap/999999) ![план](/campaign/{cid}/prep) ![архив](/admin/backup.zip)"
ok(pl.post(f"/campaign/{cid}/journal/new", data={"csrf_token": pl.t, "title": "Находка", "body": body}).status_code in (200, 302), "игрок написал в журнал")
page = gm.get(f"/campaign/{cid}/journal").get_data(as_text=True)
ok("Находка" in page, "Мастер открыл журнал, запись на месте")
ok(not re.findall(r'<img[^>]+src="/(?:campaign|admin)/', page), "адреса страниц сайта картинками не стали")
ok("карта" in page and "архив" in page, "от таких «картинок» остаётся подпись")
for src in (f"/campaign/{cid}/log/recap/999999", f"/campaign/{cid}/prep"):          # и прямой запрос ничего не создаёт
    r = gm.get(src)
    r.close()
ok(sessions() == before, f"сессий не прибавилось: {sessions()}")

# ---------- «Черновик рекапа сессии N» из лога ----------
r = gm.get(f"/campaign/{cid}/log/recap/7")
ok(r.status_code == 302 and r.location.endswith(f"/campaign/{cid}/session/new?number=7&draft=1"), f"сессии 7 ещё нет — открывается новая запись с этим номером: {r.location}")
page = gm.get(r.location).get_data(as_text=True)
ok(re.search(r'name="number"[^>]*value="7"', page) and sessions() == before, "номер подставлен, в базе ничего не появилось")
r = gm.post(f"/campaign/{cid}/session/new", data={"csrf_token": gm.t, "number": "7", "title": "Засада", "recap": "Было дело", "npcs": "", "date": ""})
ok(r.status_code == 302 and (7, "finished") in sessions(), "«Сохранить» создаёт запись о сессии 7")
sid7 = q("SELECT id FROM sessions WHERE campaign_id = ? AND number = 7", (cid,))[0]["id"]
r = gm.get(f"/campaign/{cid}/log/recap/7")
ok(r.status_code == 302 and r.location.endswith(f"/campaign/{cid}/session/{sid7}?draft=1"), "сессия 7 уже есть — открывается она")
ok(gm.get(f"/campaign/{cid}/session/new?number=99999&draft=1").status_code == 200, "номер не из разумных — обычная новая запись")
ok(gm.get("/campaign/99999999/log/recap/1").status_code == 404, "кампании нет — 404, а не сбой")
ok(pl.get(f"/campaign/{cid}/log/recap/7").status_code == 403, "игроку адрес закрыт, как и раньше")

# ---------- «Подготовка сессии» ----------
before = sessions()
r = gm.get(f"/campaign/{cid}/prep")
page = r.get_data(as_text=True)
ok(r.status_code == 200 and "Начать подготовку" in page and "пока нет" in page and sessions() == before, "подготовки нет: страница с кнопкой, в базе ничего не появилось")
num = int(re.search(r"подготовка сессии (\d+)", page).group(1))
ok(gm.post(f"/campaign/{cid}/prep", data={}).status_code == 400 and sessions() == before, "без токена формы кнопка не срабатывает")
r = gm.post(f"/campaign/{cid}/prep", data={"csrf_token": gm.t})
m = re.search(rf"/campaign/{cid}/session/(\d+)/prep$", r.location or "")
ok(r.status_code == 302 and m and sessions() == before + [(num, "planned")], f"кнопка заводит подготовку сессии {num}: {r.location}")
sid = int(m.group(1))
r = gm.get(f"/campaign/{cid}/prep")
ok(r.status_code == 302 and r.location.endswith(f"/session/{sid}/prep") and planned() == [sid], "подготовка есть — адрес ведёт к ней и новой не заводит")
r = gm.post(f"/campaign/{cid}/prep", data={"csrf_token": gm.t})
ok(r.status_code == 302 and r.location.endswith(f"/session/{sid}/prep") and planned() == [sid], "повторное нажатие кнопки второй подготовки не заводит")
r = gm.get(f"/campaign/{cid}/prep?ritual=1")
ok(r.location.endswith(f"/session/{sid}/prep?ritual=1#ritual"), "«с ритуалом сбора» — блок ритуала раскрыт")
ok(pl.get(f"/campaign/{cid}/prep").status_code == 403 and pl.post(f"/campaign/{cid}/prep", data={"csrf_token": pl.t}).status_code == 403, "игроку адрес закрыт")

# кнопки «Подготовка»: пока подготовки нет — форма, а не ссылка; есть — ссылка прямо на неё
x("DELETE FROM sessions WHERE id = ?", (sid,))
page = gm.get(f"/campaign/{cid}/party").get_data(as_text=True)
ok(re.search(rf'<form method="post" action="/campaign/{cid}/prep" id="prep-go" hidden><input type="hidden" name="csrf_token" value="[^"]+"></form>'
             rf'<button class="btn btn-ghost" form="prep-go">.{{0,200}}Подготовка</button>', page, re.S), "«Отряд»: кнопка «Подготовка» отправляет форму")
home = gm.get("/").get_data(as_text=True)
ok(re.search(rf'<form method="post" action="/campaign/{cid}/prep" class="gp-form">.{{0,300}}<button class="gp-tile">.{{0,300}}Подготовка сессии', home, re.S), "главная: плитка «Подготовка сессии» отправляет форму")
gm.post(f"/campaign/{cid}/prep", data={"csrf_token": gm.t})
sid = planned()[0]
page = gm.get(f"/campaign/{cid}/party").get_data(as_text=True)
ok(f'<a class="btn btn-ghost" href="/campaign/{cid}/session/{sid}/prep">' in page, "«Отряд»: подготовка есть — обычная ссылка на неё")
home = gm.get("/").get_data(as_text=True)
ok(f'<a class="gp-tile" href="/campaign/{cid}/session/{sid}/prep">' in home, "главная: подготовка есть — плитка-ссылка")

# ---------- картинка из текста человека: свой адрес — только файл ----------
with A.app.test_request_context("/", base_url="http://192.168.1.5:8080"):
    img = lambda src: "<img" in str(A.render_content(f"![альт]({src})"))
    for src in ("/uploads/pic.png", "/uploads/pic.png?v=1#x", "/media/f/abc.webp", "/static/img/logo.png", "/portraits/x.webp", "/art/file/a.webp",
                "https://example.org/a.png", "http://example.org/a.png", "//example.org/a.png", "http://192.168.1.5:8080/uploads/a.png",
                "http://192.168.1.77/pic.png"):
        ok(img(src), f"картинка остаётся картинкой: {src}")
    for src in ("/admin/backup.zip", f"/campaign/{cid}/log/recap/9", f"/campaign/{cid}/prep", "/logout", "/", "/uploads/../admin/backup.zip",
                "/uploads/%2e%2e/admin/backup.zip", "/uploads/..%2fadmin/backup.zip", "/uploads//a.png", "\\admin\\backup.zip", "/admin/backup%2Ezip",
                "../admin/backup.zip", "admin/backup.zip", "pic.png", "http:/admin/backup.zip", "http:admin/backup.zip", "///admin/backup.zip",
                "http://192.168.1.5:8080/admin/backup.zip", "HTTP://192.168.1.5:8080/admin/backup.zip", "//192.168.1.5:8080/admin/backup.zip",
                "\\\\192.168.1.5:8080\\admin\\backup.zip", "http://192.168.1.5/admin/backup.zip", "http://localhost:8080/admin/backup.zip",
                "http://127.0.0.1:8080/admin/backup.zip", "http://127.1:8080/admin/backup.zip", "http://2130706433:8080/admin/backup.zip",
                "http://0x7f.0.0.1:8080/admin/backup.zip", "http://0177.0.0.1/admin/backup.zip", "http://[::1]:8080/admin/backup.zip",
                "http://%6cocalhost:8080/admin/backup.zip", "http://ＬＯＣＡＬＨＯＳＴ:8080/admin/backup.zip", "http://user@localhost:8080/admin/backup.zip",
                "http://3232235781/admin/backup.zip", "mailto:a@example.org", "ftp://example.org/a.png"):
        ok(not img(src), f"не картинка: {src}")
    ok('<audio' in str(A.render_content("![тема](/uploads/a.mp3)")), "звук из своих файлов — плеером, как и раньше")
    ok(A.safe_link("/admin/backup.zip") and '<a href="/admin/backup.zip">' in str(A.render_content("[архив](/admin/backup.zip)")), "ссылкой свой адрес остаётся: щелчок — решение читателя")

# имя, под которым сайт уже открывали, тоже «свой сайт»
ok(M.name_of("Table.Example:443") == "table.example" and M.name_of("[::1]:5000") == "::1" and M.name_of("") == "", "имя сайта без порта")
ok(M.ip4("127.1") == "127.0.0.1" and M.ip4("0x7f000001") == "127.0.0.1" and M.ip4("1.2.3.4.") == "1.2.3.4" and M.ip4("08.1.1.1") is None
   and M.ip4("example.org") is None and M.ip4("256.1.1.1") is None and M.ip4("1.2.3.4.5") is None, "числовые имена читаются как адреса")
ctx = lambda: A.app.test_request_context("/", base_url="http://192.168.1.5:8080")
with ctx():
    ok(A.safe_image("https://table.example/admin/backup.zip"), "чужой сайт — любой адрес")
A.app.test_client().get("/login", base_url="http://junk.example")
ok("junk.example" not in M.HOSTS, "имя из запроса без входа не запоминается")
far = A.app.test_client()                                           # человек вошёл на сайт под именем table.example
t = tok(far.get("/login", base_url="https://table.example").get_data(as_text=True))
far.post("/login", base_url="https://table.example", data={"csrf_token": t, "username": "gm", "password": "secret12"})
ok(far.get("/account", base_url="https://table.example").status_code == 200 and "table.example" in M.HOSTS, "вход под другим именем сайта: имя запомнено")
with ctx():
    ok(not A.safe_image("https://table.example/admin/backup.zip") and A.safe_image("https://table.example/uploads/a.png"),
       "сайт открывали под именем table.example — теперь это свой сайт: только файлы")
print("ALL OK")
