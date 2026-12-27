"""Карта города на телевизоре (F-110): крупную картинку дома телевизор получает картинкой, а не перенаправлением на /tv.
Отдаётся она только телевизору, на котором сейчас эта карта, и Мастеру."""
import io
import json
import re

from PIL import Image

from town_util import *

places = [{"id": -1, "x": .26, "y": .21, "title": "Рыжее колесо", "kind": "poi", "hidden": 0, "spot": 2, "house": "tavern", "people": []}]
mid = send(gm, f"/campaign/{cid}/town", town(), title="Белоград", places=places).get_json()["mid"]
other = send(gm, f"/campaign/{cid}/town", town(), title="Старгород", places=places).get_json()["mid"]
gm.post(f"/map/{mid}/edit", data={"csrf_token": gm.t, "action": "publish", "on": "1"})
tv = tv_client(gm, "tvtown")
F = f"/map/{mid}/focus"
HOUSE = json.dumps([[[.25, .2], [.27, .2], [.27, .22], [.25, .22]]])


def pic(color):
    buf = io.BytesIO()
    Image.new("RGB", (640, 360), color).save(buf, "WEBP")
    buf.seek(0)
    return buf


def get(c, url):
    """Ответ и его тело; ответ с файлом закрываем сразу: на Windows открытый файл не даёт его удалить."""
    r = c.get(url)
    body = r.get_data()
    r.close()
    return r, body


place = next(p["id"] for p in gm.get(f"/map/{mid}/data").get_json()["places"] if p["title"] == "Рыжее колесо")
j = do(gm, F, act="on", x=.26, y=.21, z=4, spot=2, id=place, shape=HOUSE).get_json()
need = j["data"]["town"]["focus"]["need"]
ok(need, "телевизор летит к дому, нужна крупная картинка")
ok(get(tv, f"/map/{mid}/close")[0].status_code == 404, "картинки ещё нет — телевизору 404, а не перенаправление")
r = gm.post(F, data={"csrf_token": gm.t, "act": "pic", "sig": need, "file": (pic("red"), "m.webp")}, headers=FETCH, content_type="multipart/form-data")
ok(r.get_json()["ok"], "крупная картинка сохранена")

html = tv.get("/tv/frame").get_json()["html"]
src = re.search(r'/map/%d/close\?r=[^"\'&\s]+' % mid, html)
ok(src is not None and "tvm-close" in html, "в кадре телевизора — крупная картинка с адресом")
r, body = get(tv, src.group(0))
ok(r.status_code == 200 and r.mimetype == "image/webp" and len(body) > 100, f"телевизор получает картинку: {r.status_code} {r.mimetype} {r.headers.get('Location', '')}")
ok(Image.open(io.BytesIO(body)).size == (640, 360), "это та самая картинка")
r, body = get(gm, src.group(0))
ok(r.status_code == 200 and r.mimetype == "image/webp", "Мастер тоже")
ok(get(pl, src.group(0))[0].status_code == 403, "игроку крупный кусок не отдаём")
ok(get(tv, f"/map/{other}/close")[0].status_code == 403, "чужую карту телевизор не получает")

# на телевизоре уже другое — картинку этой карты он больше не получает
gm.post("/tv/remote", data={"csrf_token": gm.t, "action": "page", "page": "party"}, headers=FETCH)
ok(get(tv, src.group(0))[0].status_code == 403, "на телевизоре другая страница — картинку не отдаём")
# остальное зрителю по-прежнему закрыто
r = tv.get(f"/map/{mid}/data")
ok(r.status_code == 302 and r.headers["Location"].endswith("/tv"), "данные карты зрителю закрыты, как и раньше")
print("ALL OK")
