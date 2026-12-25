"""Поле: звук мест (turntables/vtt_sound.py) — водопад шумит на телевизоре, только пока герой рядом.
Громкость по расстоянию и стенам, кому приходит, кому отдаётся файл, правка и отмена, копия поля."""
import io

from vtt_util import *
import seed  # noqa: F401  (Мастер gm, игроки pl и pl2 с героями Торин и Элара)
from turntables import vtt_sound as VS

gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
hero = q("SELECT id FROM characters WHERE name = 'Торин'")[0]["id"]

# ---------------- счёт ----------------
ok(VS.level(0, 30) == 1 and abs(VS.level(30, 30) - VS.EDGE) < 1e-9 and VS.level(31, 30) == 0, "у центра громкость полная, у края четверть, дальше тишина")
ok(VS.level(29, 30, near=False) == 1 and VS.level(0, 30, wall=True) == VS.WALL, "без «громче ближе к центру» громкость ровная; за стеной вдвое тише")
ok(VS.level(5, 0) == 0, "нулевой радиус не звучит")

# ---------------- поставить ----------------
def track(name, kind="ambient"):
    j = gm.post("/music/upload", data={"csrf_token": gm.t, "kind": kind, "file": (io.BytesIO(b"ID3" + b"\0" * 64), name)},
                content_type="multipart/form-data", headers=FETCH).get_json()
    return j["added"][0]


water, bell, forge = track("Водопад.mp3"), track("Гонг.mp3", "sfx"), track("Кузница.mp3")
mid = new_field(gm, cid, "Ущелье", 1400, 1400, "Ущелье 20x20.png", publish=True)       # клетка 70 px, 5 фт. → 14 px на фут
URL = f"/map/{mid}/sound"
sounds = lambda c=gm: state(c, mid).get_json().get("sounds")
C0 = 10.5 * 70
j = J(gm, URL, action="add", x=C0, y=C0, t=water)
sid = j["id"]
s = sounds()[0]
ok(j["ok"] and (s["id"], s["x"], s["y"], s["r"], s["v"], s["name"], s["near"], s["wall"], s["on"]) == (sid, C0, C0, 30, 60, "Водопад", 1, 1, 1),
   "место со звуком стоит: радиус 30 фт., громкость 60, все галочки включены")
ok("sounds" in j["data"], "ответ на касание сразу несёт новый круг")
ok(P(gm, URL, action="add", x=10, y=10).status_code == 400 and P(gm, URL, action="add", x=10, y=10, t=bell).status_code == 400
   and P(gm, URL, action="add", x="nan", y=10, t=water).status_code == 400, "без звука, с разовым звуком и без точки не ставится")
ok(P(pl, URL, action="add", x=10, y=10, t=water).status_code in (302, 403) and len(sounds()) == 1, "игрок звуки не ставит")
ok("sounds" not in state(pl, mid).get_json() and "Водопад" not in text_of(state(pl, mid)), "игроку круги не приходят")

# ---------------- что слышно ----------------
tv = tv_client(gm)
for k, v in (("gm", "1"), ("tv", "1"), ("pl", "0")):
    P(gm, "/music/control", action="out", key=k, on=v)
heard = lambda c=tv, url="/tv/state": {p["id"]: p["v"] for p in c.get(url).get_json()["music"].get("places") or []}
FILE = f"/music/file/{water}"
def file_code(c):
    r = c.get(FILE); r.close(); return r.status_code


tid = add(gm, mid, [["pc", hero]], x=C0, y=C0)[0]
def put(cells, y=0):
    x("UPDATE vtt_tokens SET x = ?, y = ? WHERE id = ?", (C0 + cells * 70, C0 + y * 70, tid))


ok(heard() == {} and file_code(tv) == 403, "поле не на телевизоре: тихо, файл не отдаётся")
P(gm, f"/map/{mid}/tv", action="show")
ok(heard() == {sid: 60}, "герой в центре: полная громкость места")
ok(file_code(tv) == 200 and file_code(pl) == 403, "файл — только туда, куда идёт звук")
put(3); mid_v = heard()[sid]
put(6); edge_v = heard()[sid]
put(7); far = heard()
ok(60 > mid_v > edge_v == 60 * VS.EDGE and far == {}, "дальше от центра тише, за кругом тишина")
ok(file_code(tv) == 200, "звук только что затих: файл ещё доигрывает")
VS._heard.clear()
ok(file_code(tv) == 403, "давно не слышно — файл не отдаётся")
J(gm, URL, action="edit", id=sid, near="0"); put(6)
ok(heard() == {sid: 60}, "без «громче ближе к центру» — ровно")
put(3)
x("INSERT INTO vtt_walls (map_id, x1, y1, x2, y2, kind, door, src) VALUES (?, ?, ?, ?, ?, 'door', 'closed', '')", (mid, C0 + 100, C0 - 200, C0 + 100, C0 + 200))
ok(heard() == {sid: 60 * VS.WALL}, "за закрытой дверью глуше")
x("UPDATE vtt_walls SET door = 'open' WHERE map_id = ?", (mid,))
ok(heard() == {sid: 60}, "дверь открыли — громко")
x("UPDATE vtt_walls SET door = 'closed' WHERE map_id = ?", (mid,))
J(gm, URL, action="edit", id=sid, wall="0")
ok(heard() == {sid: 60}, "без «глуше за стеной» дверь не мешает")
x("UPDATE vtt_tokens SET hidden = 1 WHERE id = ?", (tid,))
ok(heard() == {}, "спрятанный герой не слушает")
x("UPDATE vtt_tokens SET hidden = 0, actor = 'npc:1' WHERE id = ?", (tid,))
ok(heard() == {}, "звук включает только герой")
x("UPDATE vtt_tokens SET actor = ? WHERE id = ?", (f"pc:{hero}", tid))
J(gm, URL, action="edit", id=sid, on="0")
ok(heard() == {} and sounds()[0]["on"] == 0, "выключенное место молчит")
J(gm, URL, action="edit", id=sid, on="1")
win = gm.get("/music/state").get_json()
ok({p["id"] for p in (win.get("places") or [])} == {sid}, "окно плеера Мастера слышит то же место")
ok(not (pl.get("/live").get_json().get("music") or {}).get("places"), "на телефоны звук не идёт: вывод игрокам выключен")

# ---------------- без телевизора — поле, открытое у Мастера ----------------
A.music_tv_live = lambda: False
x("UPDATE tv_screen SET page = 'party', arg = ''")
state(gm, mid)
ok({p["id"] for p in gm.get("/music/state").get_json()["places"]} == {sid}, "телевизора нет: звучит поле, открытое у Мастера")
VS._open["t"] = 0
ok(gm.get("/music/state").get_json()["places"] == [], "Мастер закрыл поле: тихо")
A.music_tv_live = lambda: True
state(gm, mid)
ok(gm.get("/music/state").get_json()["places"] == [], "телевизор показывает отряд: поле молчит")

# ---------------- правка, отмена, копия ----------------
J(gm, URL, action="edit", id=sid, r=9999, v=-5, t=forge, x=105, y=105)
s = sounds()[0]
ok((s["r"], s["v"], s["name"], s["x"], s["y"]) == (500, 0, "Кузница", 105, 105), "радиус и громкость в пределах, звук и место меняются")
J(gm, f"/map/{mid}/undo")
s = sounds()[0]
ok((s["r"], s["v"], s["name"], s["x"]) == (30, 60, "Водопад", C0), "отмена вернула круг как был")
J(gm, URL, action="del", id=sid)
ok(sounds() == [] and P(gm, URL, action="edit", id=sid, v=5).status_code == 409, "место убрано")
J(gm, f"/map/{mid}/undo")
ok([s["id"] for s in sounds()] == [sid], "и возвращается отменой")
n = q("SELECT COUNT(*) AS n FROM vtt_shapes WHERE layer = 'sound'")[0]["n"]
P(gm, f"/map/{mid}/edit", action="duplicate")
ok(q("SELECT COUNT(*) AS n FROM vtt_shapes WHERE layer = 'sound'")[0]["n"] == n + 1, "копия поля берёт звук мест с собой")
P(gm, f"/music/track/{water}/delete")
ok(sounds()[0]["name"] == "", "звук удалили из плеера: круг остался без имени")
P(gm, f"/map/{mid}/tv", action="show"); put(0)
ok(heard() == {}, "и молчит")
for i in range(VS.MAX_SOUNDS):
    r = P(gm, URL, action="add", x=10, y=10, t=forge)
ok(r.status_code == 400 and len(sounds()) == VS.MAX_SOUNDS, "мест со звуком на поле — не больше предела")
print("ALL OK")
