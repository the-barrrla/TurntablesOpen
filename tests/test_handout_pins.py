"""Метки на картах-раздатках: ставит кто угодно; «для всех» и «только мне»; править и удалять — автор, Мастер может удалить любую; доступ — пока карта открыта."""
import io
from common import *
import seed  # noqa: F401
gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
uid = {r["username"]: r["id"] for r in q("SELECT id, username FROM users")}
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
png = (b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89"
       b"\x00\x00\x00\rIDATx\x9cc\xf8\x0f\x00\x00\x01\x01\x00\x05\x18\xd8N\x00\x00\x00\x00IEND\xaeB`\x82")
gm.post(f"/campaign/{cid}/handouts", data={"csrf_token": gm.t, "title": "Карта пещер", "file": (io.BytesIO(png), "map.png")}, content_type="multipart/form-data")
gm.post(f"/campaign/{cid}/handouts", data={"csrf_token": gm.t, "title": "Письмо", "body": "Текст"})
hid = q("SELECT id FROM handouts WHERE title='Карта пещер'")[0]["id"]
letter = q("SELECT id FROM handouts WHERE title='Письмо'")[0]["id"]


def pins(c, h=hid):
    return c.get(f"/handout/{h}/pins").get_json()["pins"]


# пока карта не показана, игроку метки и страница недоступны
ok(pl.get(f"/handout/{hid}/pins").status_code == 403 and pl.get(f"/handout/{hid}/map").status_code == 403, "до показа метки игроку закрыты")
ok(gm.get(f"/handout/{letter}/pins").status_code == 403, "метки только у картинок")
ok(gm.get(f"/handout/{hid}/map").status_code == 200, "Мастер открывает карту")
ok(f"/handout/{hid}/map" in gm.get(f"/campaign/{cid}/party").get_data(as_text=True), "в «Материалах» у картинки есть кнопка «Метки»")

# Мастер ставит общую метку и показывает карту всем
r = gm.post(f"/handout/{hid}/pins", data={"csrf_token": gm.t, "action": "add", "x": "0.25", "y": "0.5", "text": "Вход в пещеру", "scope": "all"}).get_json()
ok(r["ok"] and len(r["pins"]) == 1 and r["pins"][0]["author"] == "Мастер", "общая метка Мастера")
gm.post(f"/handout/{hid}/show", data={"csrf_token": gm.t, "audience": "all", "until_closed": "1"})
ok([p["text"] for p in pins(pl)] == ["Вход в пещеру"] and not pins(pl)[0]["can_edit"], "игрок видит общую метку, но не может её править")

# игрок ставит свою метку — «для всех» и «только мне»
r = pl.post(f"/handout/{hid}/pins", data={"csrf_token": pl.t, "action": "add", "x": "0.8", "y": "0.2", "text": "Тут ловушка", "scope": "all"}).get_json()
ok(r["ok"] and r["pins"][-1]["mine"] and r["pins"][-1]["can_edit"], "игрок ставит метку для всех")
pl.post(f"/handout/{hid}/pins", data={"csrf_token": pl.t, "action": "add", "x": "0.5", "y": "0.5", "text": "Моя догадка", "scope": "me"})
ok(len(pins(pl)) == 3, "игрок видит три метки")
ok([p["text"] for p in pins(pl2)] == ["Вход в пещеру", "Тут ловушка"], "другой игрок личной метки не видит")
ok(len(pins(gm)) == 3, "Мастер видит все метки")

# проверка ввода
bad = pl.post(f"/handout/{hid}/pins", data={"csrf_token": pl.t, "action": "add", "x": "2", "y": "0.2", "text": "x"}).get_json()
ok(not bad["ok"], "место за пределами карты не принимается")
bad = pl.post(f"/handout/{hid}/pins", data={"csrf_token": pl.t, "action": "add", "x": "0.2", "y": "0.2", "text": "  "}).get_json()
ok(not bad["ok"], "пустая заметка не принимается")

# правка и удаление
mine = [p for p in pins(pl) if p["text"] == "Тут ловушка"][0]["id"]
r = pl.post(f"/handout/{hid}/pins", data={"csrf_token": pl.t, "action": "edit", "id": mine, "text": "Тут ловушка с иглами", "scope": "all"}).get_json()
ok(any(p["text"] == "Тут ловушка с иглами" for p in r["pins"]), "автор правит свою метку")
master_pin = pins(gm)[0]["id"]
ok(pl.post(f"/handout/{hid}/pins", data={"csrf_token": pl.t, "action": "edit", "id": master_pin, "text": "взлом"}).status_code == 403, "чужую метку править нельзя")
ok(pl.post(f"/handout/{hid}/pins", data={"csrf_token": pl.t, "action": "delete", "id": master_pin}).status_code == 403, "чужую метку удалять нельзя")
ok(len(gm.post(f"/handout/{hid}/pins", data={"csrf_token": gm.t, "action": "delete", "id": mine}).get_json()["pins"]) == 2, "Мастер удаляет любую метку")
ok(pl.get(f"/handout/{hid}/map").status_code == 200, "во время показа игрок открывает карту")
gm.post(f"/handout/{hid}/delete", data={"csrf_token": gm.t})
ok(not q("SELECT 1 FROM handout_pins"), "метки уходят вместе с картой")
print("ALL OK")
