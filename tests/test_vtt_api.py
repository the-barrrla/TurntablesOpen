"""Поле, фаза 14: запросы поля для приложения игрока — какое поле у игрока, состояние глазами игрока, ход своей фишкой
и указка через общие обработчики сайта, белый список команд, закрыто для Мастера, телевизора и без входа."""
from vtt_util import *
import seed  # noqa: F401

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
x("UPDATE campaigns SET players_act = 1 WHERE id = ?", (cid,))
mid = new_field(gm, cid, "Зал", w=1400, h=980, name="Зал 20x14.png")
(hero,) = add(gm, mid, [["pc", torin]], x=175, y=175)
g_vis, g_hid = add(gm, mid, [["mon", "srd:goblin", 2]], x=700, y=490)
J(gm, f"/map/{mid}/token", action="edit", ids=json.dumps([g_hid]), hidden="1")
F = f"/api/player/campaigns/{cid}/field"

anon = A.app.test_client()
ok(anon.get(F).status_code == 401 and anon.get(f"/api/player/fields/{mid}/state").status_code == 401, "без входа запросы поля закрыты")
ok(gm.get(F).status_code == 401 and gm.get(f"/api/player/fields/{mid}/state").status_code == 401, "Мастеру запросы приложения игрока закрыты")
ok(pl.get(F).get_json() == {"field": None}, "поле не показано игрокам — у игрока поля нет")
ok(pl.get(f"/api/player/fields/{mid}/state").status_code == 404, "состояние скрытого поля не отдаётся")
P(gm, f"/map/{mid}/edit", action="publish", on="1")
f = pl.get(F).get_json()["field"]
ok(f["id"] == mid and f["title"] == "Зал" and (f["w"], f["h"]) == (1400, 980) and "move" in f["actions"] and "edit" not in f["actions"], "поле с героем игрока: размеры и список разрешённых команд")
ok(pl.get(f["image"]).status_code == 200 and pl2.get(F).get_json() == {"field": None}, "картинка поля открывается; у игрока без героя на поле — поля нет")

# ---------- состояние ----------
s = pl.get(f["state"]).get_json()
names = {t["name"] + (" " + t["label"] if t.get("label") else "") for t in s["tokens"]}
mine = [t for t in s["tokens"] if t.get("mine")]
ok(len(s["tokens"]) == 2 and len(mine) == 1 and mine[0]["id"] == hero and not any(t["id"] == g_hid for t in s["tokens"]), f"состояние глазами игрока: свой герой и видимый гоблин, спрятанного нет ({sorted(names)})")
ok(pl.get(f["state"], query_string={"since": s["rev"], "lv": s["lv"], "pg": s.get("pg", 0), "ts": s["tv"]["seq"], "sr": s.get("sr", ""), "rl": s.get("rl", ""), "fg": s.get("fg", "")}).status_code == 204,
   "повторный опрос без изменений — пустой ответ (как у сайта)")

# ---------- команды ----------
T = f["token"]
r = P(pl, T, action="move", ids=json.dumps([hero]), to=json.dumps({hero: [245, 175]}), base=str(mine[0]["rev"]))
ok(r.status_code == 200 and r.get_json()["ok"] and tokens(gm, mid)[hero]["x"] == 245, "игрок двигает свою фишку из приложения")
r = P(pl, T, action="move", ids=json.dumps([g_vis]), to=json.dumps({g_vis: [770, 490]}))
ok(r.status_code == 403 and tokens(gm, mid)[g_vis]["x"] != 770, "чужую фишку игрок не двигает")
ok(all(P(pl, T, action=a_, ids=json.dumps([hero])).status_code == 400 for a_ in ("edit", "del", "add", "reach", "")) and len(tokens(gm, mid)) == 3, "команды вне белого списка не проходят")
ok(P(gm, T, action="move", ids=json.dumps([hero]), to=json.dumps({hero: [175, 175]})).status_code == 401, "Мастер через адреса приложения не ходит")
ok(pl.post(T, data={"action": "move", "ids": json.dumps([hero]), "to": json.dumps({hero: [175, 175]})}).status_code == 400, "без CSRF команда не принимается")
r = P(pl, f["ping"], x="300", y="300")
ok(r.status_code == 200 and r.get_json()["ok"] and P(pl, f["ping"], x="300", y="300", kind="look").status_code == 400, "указка из приложения работает; «Смотрите сюда» — нет")
# ---------- туман картинкой ----------
from PIL import Image  # noqa: E402
import io as _io  # noqa: E402


def fog_img():
    r = pl.get(f["fog"])
    return r.status_code, (Image.open(_io.BytesIO(r.data)).convert("RGBA") if r.status_code == 200 else None)


ok(fog_img()[0] == 204, "без тумана картинки нет (пустой ответ)")
J(gm, f"/map/{mid}/fog", action="mode", mode="manual")
code, im = fog_img()
ok(code == 200 and im.getpixel((2, 2))[3] == 255 and im.getpixel((im.width // 2, im.height // 2))[3] == 255, "ручной туман: пока Мастер ничего не открыл — всё закрыто")
J(gm, f"/map/{mid}/fog", action="instant", on="1")           # мазки сразу видны игрокам, без черновика
J(gm, f"/map/{mid}/fog", action="op", op="show", shape=json.dumps({"t": "rect", "x": 0, "y": 0, "w": 700, "h": 490}))
code, im = fog_img()
k = im.width / 1400
ok(code == 200 and im.getpixel((int(100 * k), int(100 * k)))[3] == 0 and im.getpixel((int(1300 * k), int(900 * k)))[3] == 255, "открытая Мастером часть прозрачна, остальное закрыто")
J(gm, f"/map/{mid}/fog", action="mode", mode="vision")
ok(fog_img()[0] == 200 and gm.get(f["fog"]).status_code == 401, "туман «по зрению» — той же картинкой, что у сайта; Мастеру адрес закрыт")
tv = tv_client(gm)
ok(tv.get(F).status_code in (302, 401, 403), "телевизору запросы приложения закрыты")
print("ALL OK")
