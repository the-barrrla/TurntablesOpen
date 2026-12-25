"""Страна на нарисованной карте и фракция (turntables/faction_realms.py): герб, отношения, спорная граница и что из этого видят игроки."""
import io
import json
import re

from PIL import Image

import seed
from vtt_util import *
from world_util import *
from turntables import crests, faction_realms as FR

gm, pl, cid = client("gm", admin=True, create=False), client("pl", create=False), seed.cid


def realm(items, act="add", good=True, c=None, to=None):
    c = c or gm
    r = c.post(f"/campaign/{to or cid}/world/realm", data={"csrf_token": c.t, "action": act, "items": json.dumps(items)}, headers=FETCH)
    j = r.get_json() if r.is_json else {}
    ok(bool(j.get("ok")) is good, f"{act}: {r.status_code} {j.get('error') or ''}")
    return j


def fact(fid, **data):
    return gm.post(f"/faction/{fid}/edit", data={"csrf_token": gm.t, **data}, headers=FETCH).get_json()


LANDS = [{"id": 1, "t": "Северный предел", "c": "#c9584a"}, {"id": 2, "t": "Лунная марка", "c": "#4f86b8"}, {"id": 5, "t": "Вольные степи", "c": "#d6a23e"}]


def earth(marks=(), title="Мир"):
    """Суша 60–340 × 40–210: три страны полосами с запада на восток. marks — метки фракций."""
    raw = world(title, lands=[dict(l, **({"f": t} if t else {})) for l, t in zip(LANDS, list(marks) + [None] * 3)])
    head_, layers = WD.split(raw)
    own = bytes((1 if i < 150 else 2 if i < 250 else 5) if 60 < i < 340 and 40 < j < 210 else 0 for j in range(WD.GH) for i in range(WD.GW))
    return WD.join(head_, layers[:WD.N * 5] + own)


def data(c, m):
    return c.get(f"/map/{m}/data").get_json()


def dot(c, d, x, y):
    im = Image.open(io.BytesIO(c.get(d["lands"]["src"]).data))
    return im.getpixel((int(x * im.width), int(y * im.height)))


# --- фракции странам
j = realm([{"t": l["t"], "c": l["c"]} for l in LANDS])
marks, book = j["got"], {f["tag"]: f for f in j["list"]}
ids = [book[t]["id"] for t in marks]
ok(len(set(marks)) == 3 and [book[t]["name"] for t in marks] == [l["t"] for l in LANDS], "у каждой страны своя фракция с её названием")
specs = [q("SELECT crest FROM factions WHERE id = ?", (i,))[0]["crest"][2:] for i in ids]
ok(all(crests.clean(s) for s in specs) and [s.split(".")[2] for s in specs] == ["orange", "sky", "gold"], f"герб в цвет страны: {[s.split('.')[2] for s in specs]}")
ok(all(crests.light(s.split(".")[2]) != crests.light(s.split(".")[5]) for s in specs), "фигура на гербе не сливается с полем")
ok(realm([{"t": "лунная марка", "c": "#000000"}])["got"] == [marks[1]] and q("SELECT COUNT(*) n FROM factions WHERE campaign_id = ?", (cid,))[0]["n"] == 3, "фракция с таким названием уже есть — берётся она")
realm([[ids[0], ids[1], "war"], [ids[1], ids[2], "rival"], [ids[0], ids[2], "ally"]], "tie")
ok(sorted(t[2] for t in realm([], "tie")["ties"]) == ["ally", "rival", "war"], "отношения записаны")
db_note = "Спор за перевал"
fact_link = gm.post(f"/campaign/{cid}/factions/edit", data={"csrf_token": gm.t, "action": "link", "a": ids[0], "b": ids[1], "kind": "war", "note": db_note, "shown": "1"}, headers=FETCH).get_json()
ok(fact_link["ok"], "та же связь правится и на странице фракций")
realm([[ids[1], ids[0], "war"]], "tie")
r = q("SELECT note, shown FROM faction_links WHERE a = ? AND b = ?", (min(ids[:2]), max(ids[:2])))[0]
ok(r["note"] == db_note and r["shown"] == 1, "редактор карт не стирает пояснение и «видно игрокам»")
realm([["x", 1, "war"]], "tie", False)
realm([{"t": ""}], "add", False)
ok(pl.post(f"/campaign/{cid}/world/realm", data={"csrf_token": pl.t, "action": "add", "items": "[]"}, headers=FETCH).status_code in (302, 403), "игроку сюда нельзя")

# --- карта
j = send(gm, f"/campaign/{cid}/world", earth(marks), title="Мир", places=[], miles="640", style="color").get_json()
mid = j["mid"]
gm.post(f"/map/{mid}/edit", data={"csrf_token": gm.t, "action": "publish", "on": "1"})
gm.post(f"/map/{mid}/veil", data={"csrf_token": gm.t, "act": "mode", "mode": "open"}, headers=FETCH)
d = data(gm, mid)
pins = {p["title"]: p for p in d["lands"]["list"]}
ok(set(pins) == {l["t"] for l in LANDS} and all(p["country"] and p["own"]["quiet"] for p in pins.values()), "у Мастера три герба; отряд этих фракций ещё не знает")
ok(.15 < pins["Северный предел"]["x"] < .375 and .375 < pins["Лунная марка"]["x"] < .625 < pins["Вольные степи"]["x"] < .85, "герб стоит в своей стране")
ok([(t["kind"], t["name"]) for t in pins["Северный предел"]["ties"]] == [("ally", "Вольные степи"), ("war", "Лунная марка")], "на карточке — союз и вражда")
front, edge, deep, sea = dot(gm, d, .375, .5), dot(gm, d, .155, .5), dot(gm, d, .27, .5), dot(gm, d, .05, .5)
ok(front[3] > 120 and edge[3] > 90 and deep[3] < 40 and sea[3] == 0, f"граница видна, середина страны почти чистая, море не тронуто: {front} {edge} {deep} {sea}")
row = [dot(gm, d, .375, y / 100) for y in range(30, 70)]
ok(any(p[0] - p[1] > 100 for p in row) and any(p[0] - p[1] < 60 for p in row), "между врагами — красные полосы")

# --- игроки
ok("lands" not in data(pl, mid), "незнакомые фракции: игрокам на карте ничего")
for i in ids[:2]:
    fact(i, action="known", v="1")
p = data(pl, mid)
ok([x["title"] for x in p["lands"]["list"]] == ["Северный предел", "Лунная марка"], "узнали две — видят две")
ok([t["name"] for t in p["lands"]["list"][0]["ties"]] == ["Лунная марка"], "открытая вражда игрокам видна, тайный союз с третьей — нет")
ok("Вольные степи" not in json.dumps(p, ensure_ascii=False), "названия незнакомой страны в данных игрока нет")
realm([[ids[0], ids[1], "none"]], "tie")
realm([[ids[0], ids[1], "war"]], "tie")
p = data(pl, mid)
ok(not p["lands"]["list"][0]["ties"] and dot(pl, p, .375, .5) != front, "связь завели заново — она снова скрыта, и полос на границе у игроков нет")
gm.post(f"/map/{mid}/veil", data={"csrf_token": gm.t, "act": "mode", "mode": "walk"}, headers=FETCH)
p = data(pl, mid)
ok(not p.get("lands", {}).get("list"), "под туманом гербов нет")

# --- чужая кампания и чужой файл
other = q("SELECT id FROM campaigns WHERE id != ? ORDER BY id LIMIT 1", (cid,))
if other:
    far = other[0]["id"]
    gm.post(f"/map/{mid}/copy", data={"csrf_token": gm.t, "cid": far})
    twin = q("SELECT MAX(id) i FROM campaign_maps")[0]["i"]
    ok(twin != mid and "lands" not in data(gm, twin), "копия в другой кампании ни к какой фракции не прицепилась")
gm.post(f"/map/{mid}/copy", data={"csrf_token": gm.t, "cid": cid})
twin = q("SELECT MAX(id) i FROM campaign_maps")[0]["i"]
ok(len(data(gm, twin)["lands"]["list"]) == 3, "в копии той же кампании связь осталась")
with A.app.app_context():
    row = A.get_db().execute("SELECT 1").fetchone()
ok(FR.by_tag({}, marks[0]) is None and FR.by_tag({}, "7") is None and FR.by_tag({}, None) is None, "битая метка — не ошибка")
page = gm.get(f"/map/{mid}/draw").get_data(as_text=True)
cfg = json.loads(re.search(r"data-wm-cfg>(.*?)</script>", page, re.S)[1])
ok(len(cfg["realm"]["list"]) == 3 and cfg["realm"]["words"]["war"] == "Вражда", "редактор получает фракции и связи")
print("ALL OK")
