"""Метки игроков на карте мира (turntables/map_marks.py): кто ставит, кто видит, кто правит и удаляет."""
import seed
from vtt_util import *

gm, pl, p2, cid = client("gm", admin=True, create=False), client("pl", create=False), client("pl2"), seed.cid
uid = q("SELECT id FROM users WHERE username = 'pl2'")[0]["id"]
if q("SELECT 1 FROM sqlite_master WHERE name = 'campaign_members'"):
    x("INSERT OR IGNORE INTO campaign_members (campaign_id, user_id) VALUES (?, ?)", (cid, uid))
gm.post(f"/campaign/{cid}/map/upload", data={"csrf_token": gm.t, "title": "Карта", "file": (png(1200, 800), "m.png")}, content_type="multipart/form-data")
mid = q("SELECT id FROM campaign_maps ORDER BY id DESC LIMIT 1")[0]["id"]


def mark(c, **f):
    return c.post(f"/map/{mid}/marks", data={"csrf_token": c.t, **f}, headers=FETCH)


ok(mark(pl, action="add", x=".5", y=".5", text="Рано").status_code in (302, 403, 404), "карта скрыта: метку на ней не поставить")
gm.post(f"/map/{mid}/edit", data={"csrf_token": gm.t, "action": "publish", "on": "1"})
j = mark(pl, action="add", x=".5", y=".5", text="Тут был дым").get_json()
ok(j["ok"] and j["pins"][0]["mine"] and j["pins"][0]["text"] == "Тут был дым", "игрок ставит метку")
mark(pl, action="add", x=".2", y=".2", text="Мой тайник", scope="me")
see = lambda c: [p["text"] for p in c.get(f"/map/{mid}/marks").get_json()["pins"]]      # noqa: E731
ok(see(p2) == ["Тут был дым"] and see(gm) == see(pl) == ["Тут был дым", "Мой тайник"], "«только мне» видят автор и Мастер, остальное — все")
one = q("SELECT id FROM map_marks ORDER BY id")[0]["id"]
ok(mark(p2, action="edit", id=one, text="Чужое").status_code == 403 and mark(p2, action="delete", id=one).status_code == 403, "чужую метку игрок не правит и не удаляет")
ok(mark(pl, action="edit", id=one, text="Дым над лесом").get_json()["pins"][0]["text"] == "Дым над лесом", "свою правит")
ok(not mark(pl, action="add", x="2", y=".2", text="За краем").get_json()["ok"] and not mark(pl, action="add", x=".2", y=".2", text=" ").get_json()["ok"], "за краем карты и без подписи метки не бывает")
ok(mark(gm, action="delete", id=one).get_json()["ok"] and see(pl) == ["Мой тайник"], "Мастер удаляет любую")
page, page2 = pl.get(f"/campaign/{cid}/map?m={mid}").get_data(as_text=True), gm.get(f"/campaign/{cid}/map?m={mid}").get_data(as_text=True)
ok("data-cm-mark " in page and "data-cm-mark " not in page2 and "Метки игроков" in page2, "кнопка «Поставить метку» — у игрока, у Мастера список")
gm.post(f"/map/{mid}/edit", data={"csrf_token": gm.t, "action": "delete"})
ok(not q("SELECT 1 FROM map_marks"), "карту удалили — метки ушли с ней")
print("ALL OK")
