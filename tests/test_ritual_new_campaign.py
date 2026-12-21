"""Новая кампания «С ритуалом сбора»: отметка есть только при создании; после «Создать» — подготовка первой сессии
с раскрытым блоком ритуала, где на выбор все игроки сайта. Без отметки — к списку кампаний, как раньше."""
import re

from common import client, ok, q

gm = client("master", admin=True)
anna = client("Анна", password="anna-pass")
ANNA = q("SELECT id FROM users WHERE username='Анна'")[0]["id"]
old = q("SELECT id FROM campaigns")[0]["id"]

page = gm.get("/campaign/new").text
ok("С ритуалом сбора" in page and ">Создать</button>" in page, "при создании — отметка «С ритуалом сбора» и кнопка «Создать»")
ok('name="ritual"' not in gm.get(f"/campaign/{old}/edit").text, "в настройках существующей кампании отметки нет")

r = gm.post("/campaign/new", data={"csrf_token": gm.t, "name": "Без ритуала", "number": "5"})
ok(r.status_code == 302 and r.location.endswith("/"), "без отметки — к списку кампаний")

r = gm.post("/campaign/new", data={"csrf_token": gm.t, "name": "Острова", "number": "6", "ritual": "1"})
new = q("SELECT id FROM campaigns WHERE name='Острова'")[0]["id"]
ok(r.status_code == 302 and f"/campaign/{new}/prep" in r.location and "ritual=1" in r.location, "с отметкой — подготовка первой сессии новой кампании")
r = gm.get(r.location)
ok(r.status_code == 302 and r.location.endswith("#ritual") and "ritual=1" in r.location, "блок ритуала раскрыт")
page = gm.get(r.location).text
ok('id="ritual-on" checked' in page, "ритуал включён сразу")
ok(re.search(rf'name="player" value="{ANNA}"(?! checked)', page), "в новой кампании на выбор любые игроки сайта, без отметок заранее")
print("ALL OK")
