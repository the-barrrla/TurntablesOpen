"""Поле: фонарь «бычий глаз» светит лучом, луч поворачивают и он смотрит туда, куда идут; заслонка фонаря; свои радиусы света
(turntables/vtt_vision.py)."""
import io
import json
import sqlite3
import sys

from PIL import Image

from vtt_util import *
import seed  # noqa: F401  (Мастер gm, игроки pl и pl2 с героями Торин и Элара)

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
x("UPDATE campaigns SET players_act = 1, live_version = live_version + 1")
hero, other = (q("SELECT id FROM characters WHERE name = ?", (n,))[0]["id"] for n in ("Торин", "Элара"))
mid = new_field(gm, cid, "Пещера", 2100, 2100, "Пещера 30x30.png", publish=True)       # клетка 70 px = 5 фт.
L, TOK = f"/map/{mid}/light", f"/map/{mid}/token"
J(gm, f"/map/{mid}/fog", action="mode", mode="vision")
J(gm, L, action="global", ambient="dark")
at = lambda c: ((c[0] + .5) * 70, (c[1] + .5) * 70)
h1 = add(gm, mid, [["pc", hero]], x=at((15, 15))[0], y=at((15, 15))[1])[0]


def lit(cell, kind="light"):
    state(gm, mid)
    img = Image.open(io.BytesIO(q("SELECT data FROM vtt_masks WHERE map_id = ? AND kind = ?", (mid, kind))[0]["data"])).convert("L")
    k = img.width / 2100
    px, py = at(cell)
    return img.getpixel((int(px * k), int(py * k)))


light = lambda c=gm: tokens(c, mid)[h1].get("light")

# ---------------- луч ----------------
ok(J(gm, L, action="token", ids=json.dumps([h1]), preset="bullseye")["ok"] and light() == {"name": "Фонарь «бычий глаз»", "b": 60, "d": 60, "dark": False, "cone": 53},
   "«бычий глаз»: 60 + 60 футов, луч 53 градуса")
ok((lit((20, 15)), lit((28, 15)), lit((10, 15)), lit((15, 20))) == (255, 128, 0, 0), "луч вправо: впереди ярко, дальше 60 футов сумрак, сбоку и сзади темно")
ok(lit((20, 17)) == 255 and lit((20, 19)) == 0, "ширина луча по книге: в 25 футах — 25 футов")
ok(lit((15, 15)) == 128, "сам фонарщик — в отсвете")
ok(J(gm, L, action="aim", ids=json.dumps([h1]), dir=90)["ok"] and light()["dir"] == 90 and (lit((15, 20)), lit((20, 15))) == (255, 0), "повернули вниз: светло внизу, справа темно")
J(gm, f"/map/{mid}/undo")
ok("dir" not in light() and lit((20, 15)) == 255, "поворот отменяется")
x("INSERT INTO vtt_walls (map_id, x1, y1, x2, y2, kind, flags) VALUES (?, ?, ?, ?, ?, 'wall', 15)", (mid, 19 * 70, 0, 19 * 70, 2100))
ok(lit((18, 15)) == 255 and lit((21, 15)) == 0, "стена луч не пропускает")
x("DELETE FROM vtt_walls WHERE map_id = ?", (mid,))

# ---------------- идёт — светит вперёд ----------------
def go(who, cell, path=(), **kw):
    px, py = at(cell)
    return J(who, TOK, action="move", to=json.dumps({h1: [px, py]}), path=json.dumps([list(at(c)) for c in path]), **kw)


ok(go(gm, (15, 12))["ok"] and light()["dir"] == 270 and lit((15, 8)) == 255, "пошёл вверх — светит вверх")
ok(go(gm, (18, 9), path=[(15, 9)])["ok"] and light().get("dir", 0) == 0, "свернул за угол — луч по последнему шагу")
J(gm, f"/map/{mid}/undo")
ok(light()["dir"] == 270, "отмена хода вернула и луч")
ok(go(gm, (15, 20), free="1")["ok"] and light()["dir"] == 270, "перестановка без счёта луч не крутит")
r = go(pl, (12, 20))
ok(r["ok"] and light()["dir"] == 180, "ход игрока — то же самое")

x("UPDATE campaigns SET vtt = ?, live_version = live_version + 1 WHERE id = ?", (json.dumps({"player_moves": "request"}), cid))
r = go(pl, (12, 23))
ok(r["ok"] and r.get("request") and light()["dir"] == 180, "ход по заявке: пока Мастер не ответил, луч на месте")
ok(J(gm, f"/map/{mid}/request", action="ok", id=str(r["request"]))["ok"] and light()["dir"] == 90, "Мастер разрешил — фишка пошла вниз, луч тоже")
x("UPDATE campaigns SET vtt = '{}', live_version = live_version + 1 WHERE id = ?", (cid,))

# ---------------- игрок ----------------
ok(J(pl, L, action="aim", ids=json.dumps([h1]), dir=725)["ok"] and light()["dir"] == 5, "игрок поворачивает свой фонарь; градусы по кругу")
ok(P(pl2, L, action="aim", ids=json.dumps([h1]), dir=10).status_code == 403, "чужой — нет")
ok(P(pl, L, action="aim", ids=json.dumps([h1]), dir="nan").status_code == 409, "мусор вместо угла не проходит")
ok(tokens(pl, mid)[h1]["light"]["dir"] == 5, "игроку луч приходит вместе со светом")
ok(J(pl, L, action="token", ids=json.dumps([h1]), preset="torch")["ok"] and "cone" not in light(), "факел — снова круг")
ok(P(pl, L, action="aim", ids=json.dumps([h1]), dir=10).status_code == 409, "факел не поворачивают")
ok(J(pl, L, action="token", ids=json.dumps([h1]), preset="bullseye")["ok"], "зажёг фонарь")
ok(light().get("dir", 0) == 0, "после факела луч смотрит вправо, пока фишка не пойдёт")

# ---------------- заслонка ----------------
x("UPDATE campaigns SET world_time = 600, live_version = live_version + 1")
J(pl, L, action="token", ids=json.dumps([h1]), preset="lantern")
until = lambda: json.loads(q("SELECT data FROM vtt_tokens WHERE id = ?", (h1,))[0]["data"])["light"]["until"]
u0 = until()
ok(light()["lid"] == "open" and u0 == 600 + 360, "фонарь с заслонкой открыт, масла на 6 часов")
x("UPDATE campaigns SET world_time = 700, live_version = live_version + 1")
J(pl, L, action="token", ids=json.dumps([h1]), preset="shut")
ok(light()["lid"] == "shut" and (light()["b"], light()["d"]) == (0, 5) and until() == u0, "прикрыт: тусклые 5 футов, масло то же")
J(pl, L, action="token", ids=json.dumps([h1]), preset="lantern")
ok(light()["b"] == 30 and until() == u0, "открыли снова — масло то же")

# ---------------- свои радиусы ----------------
J(gm, L, action="token", ids=json.dumps([h1]), off="1")
j = J(gm, L, action="add", x=at((5, 5))[0], y=at((5, 5))[1], b=10, d=15, cone=180, name="Окно")
get = lambda: [z for z in state(gm, mid).get_json()["fog"]["lights"] if z["id"] == j["id"]][0]
ok({k: get()[k] for k in ("b", "d", "cone", "dir", "name")} == {"b": 10, "d": 15, "cone": 180, "dir": 0, "name": "Окно"}, "свой источник: 10 + 15 футов, полукруг")
ok((lit((6, 5)), lit((9, 5)), lit((3, 5))) == (255, 128, 0), "полукруг светит в одну сторону")
J(gm, L, action="edit", id=j["id"], dir=180)
ok(lit((3, 5)) == 255 and lit((7, 5)) == 0, "источник повернули")
J(gm, L, action="edit", id=j["id"], b=20, d=0, cone=0, name="Окно")
ok((get()["b"], get()["d"], get()["cone"], get()["name"]) == (20, 0, 0, "Окно") and lit((8, 5)) == 255, "радиусы и форму поменяли, имя осталось")
J(gm, L, action="edit", id=j["id"], cone=5)
ok(get()["cone"] == 10 and get()["b"] == 20, "одна форма меняется без радиусов; уже 10 градусов луч не бывает")
J(gm, f"/map/{mid}/undo")
ok(get()["cone"] == 0, "и отменяется")
J(gm, L, action="edit", id=j["id"], cone=90)
P(gm, f"/map/{mid}/edit", action="duplicate")
ok(q("SELECT cone FROM vtt_lights ORDER BY id DESC LIMIT 1")[0]["cone"] == 90, "копия поля берёт форму света с собой")

# ---------------- база прежней версии и старая отмена ----------------
V = sys.modules["turntables.vtt_vision"]
db = sqlite3.connect(A.DB_PATH)
db.row_factory = sqlite3.Row
for col in ("cone", "dir"):
    db.execute(f"ALTER TABLE vtt_lights DROP COLUMN {col}")
sys.modules["turntables.vtt"].upgrade(db)
db.commit()
ok({"cone", "dir"} <= {r[1] for r in db.execute("PRAGMA table_info(vtt_lights)")} and get()["cone"] == 0, "база прежней версии получает столбцы луча, свет на месте")
db.close()
J(gm, L, action="del", id=j["id"])
op = q("SELECT id, before FROM vtt_ops WHERE map_id = ? ORDER BY id DESC LIMIT 1", (mid,))[0]
was = json.loads(op["before"])
for r in was.values():
    r.pop("cone"), r.pop("dir")
x("UPDATE vtt_ops SET before = ? WHERE id = ?", (json.dumps(was), op["id"]))
ok(J(gm, f"/map/{mid}/undo")["ok"] and get()["cone"] == 0, "отмена, записанная прежней версией, возвращает источник")
print("ALL OK")
