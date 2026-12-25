"""Поле: видео-карта — загрузка, первый кадр, кому отдаётся под туманом, видео к готовому полю, копия, «Убрать»."""
import os
import re

import cv2
import numpy as np

from vtt_util import *
import seed  # noqa: F401  (Мастер gm, игроки pl и pl2 с героями Торин и Элара)

gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
DARK = 6


def clip(name, w=560, h=420, n=20, code="VP80", dark=0):
    """Маленький ролик: зелёный фон, по нему едет круг; первые dark кадров чёрные. → байты"""
    path = os.path.join(A.DATA_DIR, "_" + name)
    vw = cv2.VideoWriter(path, cv2.VideoWriter_fourcc(*code), 10, (w, h))
    assert vw.isOpened(), "OpenCV не смог записать ролик для проверки"
    for i in range(n):
        im = np.full((h, w, 3), (60, 110, 70) if i >= dark else (0, 0, 0), np.uint8)
        if i >= dark:
            cv2.circle(im, (w * i // n, h // 2), 30, (240, 180, 60), -1)
        vw.write(im)
    vw.release()
    with open(path, "rb") as fh:
        data = fh.read()
    os.remove(path)
    return data


def send(c, url, data, name, **kw):
    return c.post(url, data=dict(kw, csrf_token=c.t, file=(io.BytesIO(data), name)), content_type="multipart/form-data", headers=FETCH)


def row(mid):
    return q("SELECT * FROM campaign_maps WHERE id = ?", (mid,))[0]


def files(mid):
    return json.loads(row(mid)["files"])


def there(mid):
    return os.path.isfile(os.path.join(A.MAP_DIR, files(mid).get("video") or "нет"))


def src(c, mid, **kw):
    return state(c, mid, **kw).get_json()["field"]["src"]


def leftovers():
    return [x for x in os.listdir(A.MAP_DIR) if x.startswith("_video")]


webm = clip("a.webm")

# ---------- новое поле из видео ----------
r = send(gm, f"/campaign/{cid}/fields", webm, "Пристань 8x6.webm", title="Пристань")
j = r.get_json()
ok(r.status_code == 200 and j["ok"], "поле создаётся из видео")
mid = j["id"]
m = row(mid)
ok((m["w"], m["h"], m["grid_px"]) == (560, 420, 70) and m["file"].endswith(".jpg"), "картинка поля — первый кадр, сетка из названия файла «8x6»")
ok(there(mid) and "thumb" in files(mid) and not leftovers(), "видео лежит в папке поля, есть миниатюра, временных файлов не осталось")
with A.app.app_context():
    from PIL import Image
    ok(Image.open(os.path.join(A.MAP_DIR, m["file"])).getpixel((300, 20))[1] > 90, "первый кадр — с карты, не пустой")

url = src(gm, mid)["video"]
info = state(gm, mid).get_json()["field"]["video"]
ok(url and (info["w"], info["h"], info["name"]) == (560, 420, "Пристань 8x6.webm"), "Мастер получает адрес видео и сведения о файле")
r = gm.get(url, headers={"Range": "bytes=0-99"})
ok(r.status_code == 206 and r.mimetype == "video/webm" and r.data == webm[:100], "видео отдаётся частями (без этого его не покажет Safari)")
r.close()
lib = gm.get(f"/campaign/{cid}/fields").get_json()["fields"]
ok([x["video"] for x in lib if x["id"] == mid] == [True], "в библиотеке у поля отметка «видео»")

r = send(gm, f"/campaign/{cid}/fields", clip("b.webm", dark=DARK), "Затемнение.webm")
frame = Image.open(os.path.join(A.MAP_DIR, row(r.get_json()["id"])["file"]))
ok(frame.getpixel((300, 20))[1] > 90, "ролик начинается с черноты — картинкой берётся первый светлый кадр")

# ---------- кому видно под туманом ----------
P(gm, f"/map/{mid}/edit", action="publish", on="1")
P(gm, f"/map/{mid}/tv", action="show")
tv = tv_client(gm)
ok(row(mid)["settings"] and state(gm, mid).get_json()["fog"]["mode"] != "none", "новое поле начинается под туманом")
ok(not src(pl, mid).get("video") and pl.get(url).status_code == 404, "под туманом игрок не получает ни адреса, ни самого видео")
r = tv.get(url)
ok(src(tv, mid).get("video") and r.status_code == 200, "на телевизоре видео идёт и под туманом")
r.close()
ok("video-" not in text_of(state(pl, mid)) and "Пристань 8x6" not in text_of(state(pl, mid)), "у игрока нет и сведений о файле")
P(gm, f"/map/{mid}/fog", action="mode", mode="none")
r = pl.get(url)
ok(src(pl, mid).get("video") and r.status_code == 200, "без тумана видео видит и игрок")
r.close()
P(gm, f"/map/{mid}/edit", action="publish", on="0")
ok(pl.get(url).status_code == 404, "спрятанное поле видео не отдаёт")
ok(send(pl, f"/map/{mid}/video", webm, "x.webm").status_code in (403, 404), "игрок видео не загружает")
ok(send(tv, f"/map/{mid}/video", webm, "x.webm").status_code in (302, 403) and there(mid), "телевизор — тоже")

# ---------- видео к готовому полю ----------
mid2 = new_field(gm, cid, "Мост", 1120, 840)
P(gm, f"/map/{mid2}/wall", action="add", walls=json.dumps([[0, 0, 100, 0]]), kind="wall")
was = row(mid2)
walls = len(q("SELECT id FROM vtt_walls WHERE map_id = ?", (mid2,)))
rev = state(gm, mid2).get_json()["rev"]
r = send(gm, f"/map/{mid2}/video", webm, "мост.webm", since=str(rev))
j = r.get_json()
ok(r.status_code == 200 and j["data"]["field"]["src"]["video"], "видео добавлено к готовому полю, экран сразу его получает")
now_ = row(mid2)
ok((now_["file"], now_["w"], now_["h"], now_["grid_px"]) == (was["file"], 1120, 840, was["grid_px"]) and len(q("SELECT id FROM vtt_walls WHERE map_id = ?", (mid2,))) == walls,
   "картинка, размер, сетка и стены поля остались прежними")
r = send(gm, f"/map/{mid2}/video", clip("c.webm", 420, 420), "квадрат.webm")
ok(r.status_code == 409 and "другой формы" in r.get_json()["error"] and there(mid2) and not leftovers(), "видео других пропорций не ложится, прежнее остаётся")
first = files(mid2)["video"]
ok(send(gm, f"/map/{mid2}/video", webm, "мост2.webm").status_code == 200 and files(mid2)["video"] != first, "видео можно заменить")
ok(not os.path.exists(os.path.join(A.MAP_DIR, first)), "прежний файл удалён")

# ---------- что не годится ----------
r = send(gm, f"/map/{mid2}/video", clip("d.mp4", code="mp4v"), "старый.mp4")
ok(r.status_code == 400 and "MPEG-4" in r.get_json()["error"] and "H.264" in r.get_json()["error"], "кодек, который браузеры не покажут, — понятный отказ")
r = send(gm, f"/map/{mid2}/video", b"not a video at all", "x.webm")
ok(r.status_code == 400 and "прочитать видео" in r.get_json()["error"], "не видео — отказ")
ok(send(gm, f"/map/{mid2}/video", webm, "x.avi").status_code == 400, "другой вид файла — отказ")
from turntables import vtt_video as VV
keep, VV.MAX_BYTES = VV.MAX_BYTES, 1000
r = send(gm, f"/map/{mid2}/video", webm, "x.webm")
r2 = send(gm, f"/campaign/{cid}/fields", webm, "x.webm")
VV.MAX_BYTES = keep
ok(r.status_code == r2.status_code == 400 and "150 МБ" in r.get_json()["error"] and not leftovers(), "слишком большой файл — отказ, временных файлов не осталось")

# ---------- копия, «Убрать», удаление ----------
j = J(gm, f"/map/{mid2}/edit", action="duplicate")
copy = int(re.search(r"f=(\d+)", j["url"]).group(1))
ok(there(copy) and files(copy)["video"] != files(mid2)["video"], "у копии поля своё видео")
ok(P(gm, f"/map/{mid2}/video", off="1").status_code == 200 and "video" not in files(mid2) and not src(gm, mid2).get("video"), "«Убрать видео»: осталась картинка")
ok(P(gm, f"/map/{mid2}/video", off="1").status_code == 409, "убирать больше нечего")
ok(gm.get(f"/map/{mid2}/video").status_code == 404 and there(copy), "видео копии на месте")
path = os.path.join(A.MAP_DIR, files(copy)["video"])
J(gm, f"/map/{copy}/edit", action="delete")
ok(not os.path.exists(path), "поле удалено вместе с видео")
page = gm.get(f"/campaign/{cid}/map?tab=fields").get_data(as_text=True)
ok("Из картинки или видео" in page and "video/mp4" in page, "окно «Новое поле» принимает видео")
print("ALL OK")
