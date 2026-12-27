"""Карта кампании (F-124): «Стереть путь отряда». Обычная отправка формы возвращает на карту, а не открывает страницу с
данными; запрос из скрипта карты по-прежнему получает данные."""
import io

from PIL import Image

from common import *
import seed  # noqa: F401

gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
cid = seed.cid
FETCH = {"X-Requested-With": "fetch"}


def png(w=300, h=200):
    buf = io.BytesIO()
    Image.new("RGB", (w, h), (40, 90, 130)).save(buf, "PNG")
    buf.seek(0)
    return buf


gm.post(f"/campaign/{cid}/map/upload", data={"csrf_token": gm.t, "title": "Побережье", "file": (png(), "m.png")}, content_type="multipart/form-data")
mid = q("SELECT id FROM campaign_maps")[0]["id"]
gm.post(f"/map/{mid}/edit", data={"csrf_token": gm.t, "action": "publish", "on": "1"})


def walk():
    for x_, name in ((".3", "Ривервью"), (".5", "Привал у реки")):
        ok(gm.post(f"/map/{mid}/path", data={"csrf_token": gm.t, "x": x_, "y": ".5", "label": name}, headers=FETCH).get_json()["ok"], f"шаг: {name}")


def steps():
    return q("SELECT COUNT(*) AS n FROM map_path WHERE map_id = ?", (mid,))[0]["n"]


# ---------- обычная форма из меню «⋯» ----------
walk()
h = gm.get(f"/campaign/{cid}/map?m={mid}").get_data(as_text=True)
ok("data-cm-clear" in h and 'name="action" value="clear"' in h and "Стереть путь отряда" in h, "в меню карты есть «Стереть путь отряда»")
r = gm.post(f"/map/{mid}/path", data={"csrf_token": gm.t, "action": "clear"})
ok(r.status_code == 302 and r.headers["Location"].endswith(f"/campaign/{cid}/map?m={mid}"), f"обычная отправка возвращает на эту карту: {r.status_code} {r.headers.get('Location')}")
ok(steps() == 0, "путь стёрт")
r = gm.get(r.headers["Location"])
ok(r.status_code == 200 and "Побережье" in r.get_data(as_text=True), "после стирания открывается сама карта")

# ---------- скрипт карты ----------
walk()
r = gm.post(f"/map/{mid}/path", data={"csrf_token": gm.t, "action": "clear"}, headers=FETCH)
ok(r.status_code == 200 and r.get_json()["ok"] and r.get_json()["data"]["path"] == [] and steps() == 0, "запросу из скрипта — данные карты с пустым путём")
ok(gm.post(f"/map/{mid}/path", data={"csrf_token": gm.t, "action": "clear"}, headers=FETCH).get_json()["ok"], "стирать пустой путь не ошибка")

# ---------- остальное как было ----------
walk()
d = gm.post(f"/map/{mid}/path", data={"csrf_token": gm.t, "action": "undo"}).get_json()
ok(d["ok"] and len(d["data"]["path"]) == 1, "отмена последней точки по-прежнему отвечает данными")
ok(pl.post(f"/map/{mid}/path", data={"csrf_token": pl.t, "action": "clear"}).status_code == 403 and steps() == 1, "игрок путь не стирает")
print("ALL OK")
