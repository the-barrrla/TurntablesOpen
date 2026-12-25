"""Слухи жильцов и связи между домами (turntables/town_talk.py, тексты — town_talk_data.py)."""
import json
import random
import re

from town_util import *
from turntables import town_folk as TF, town_talk as TT, town_talk_data as T

_q = q


def q(sql, *args):
    return _q(sql, args)


def data(c, mid):
    return c.get(f"/map/{mid}/data").get_json()


def talk(mid):
    return data(gm, mid)["town"]["talk"]


# ---------- тексты ----------
lines = T.ANY + T.WALLED + T.WATER + T.VILLAGE + T.CITY + T.WARD + T.PERSON + [x for L in T.HOUSE.values() for x in L] + [x for L in T.TIE_TALK.values() for x in L]
ok(len(lines) == len(set(lines)) and len(lines) > 130, f"слухов в запасе: {len(lines)}, повторов нет")
ok(all(re.fullmatch(r"[А-ЯЁ«{].*[.!?]", x) and len(x) < 140 and "  " not in x for x in lines), "каждый слух — целая фраза")
ok(set(T.HOUSE) == set(TF.KINDS) - TF.PRIVATE, "у каждого вида дома с вывеской есть свои слухи")
ok(all(x.startswith(("{n}: ", "«{t}»: ", "{w}: ", "{a} и {b}: ", "{a}: ")) for x in lines if "{" in x), "имена и вывески — в именительном падеже, перед двоеточием")
ok(set(T.TIES) == set(T.TIE_TALK) and all(len(v[1]) >= 5 for v in T.TIES.values()), "четыре вида связей, у каждой свои подробности")

# ---------- придуманное сразу ----------
folk = [{"id": i, "name": f"Жилец {i}", "who": "сын" if i % 3 == 0 else "ткач", "place_id": i // 3, "home": "Жилой дом" if i % 6 < 3 else f"Вывеска {i // 3}", "house": "house" if i % 6 < 3 else "tavern", "x": i / 90, "y": .5} for i in range(90)]
rng = random.Random(4)
ties = TT.bind(rng, set(range(90)), folk, [], 12)
by = {p["id"]: p for p in folk}
ok(len(ties) == 12 and all(by[t["a"]]["place_id"] != by[t["b"]]["place_id"] and "сын" not in (by[t["a"]]["who"], by[t["b"]]["who"]) for t in ties), "связи только между разными домами и только у взрослых")
ok(all(by[t["a"]]["house"] != "house" and by[t["b"]]["house"] != "house" for i in range(30) for t in TT.bind(random.Random(i), set(range(90)), folk, [], 12) if t["kind"] == "love"), "любовь — без тех, кто живёт семьёй")
place = {"wards": ["Рыбацкая сторона"], "wall": True, "water": True, "land": False}
got = [TT.invent(rng, folk[3 * (i % 30)], folk, ties, place, set()) for i in range(600)]
ok(all("{" not in t for t, _ in got) and not any(folk[3 * (i % 30)]["name"] + ":" in t or f"«{folk[3 * (i % 30)]['home']}»" in t for i, (t, _) in enumerate(got)), "о себе и своём доме жилец слухов не разносит")
ok(.55 < sum(t for _, t in got) / 600 < .8, "примерно две трети слухов — правда")
ok(not any(x in t for t, _ in [TT.invent(rng, folk[0], folk, [], {"wards": [], "wall": False, "water": False, "land": True}, set()) for _ in range(300)] for x in ("городской стене", "Ворота", "Рыбаки", "Гильдии")), "в деревне без стен и реки о воротах и рыбаках не говорят")

# ---------- город ----------
homes = [{"i": i, "p": box(60 + 34 * (i % 20), 40 + 40 * (i // 20)), "k": "tavern" if i % 5 == 0 else "house"} for i in range(1, 41)]
places = [{"id": -i, "x": .1 + .02 * (i % 20), "y": .1 + .05 * (i // 20), "title": f"Таверна {i}" if i % 5 == 0 else "Жилой дом", "kind": "poi", "hidden": int(i % 5 > 0), "spot": i, "house": "tavern" if i % 5 == 0 else "house",
           "people": [{"id": -100 * i - k, "name": f"Имя{i} {k}", "who": "ткач", "hidden": int(k > 0)} for k in range(3)]} for i in range(1, 41)]
j = send(gm, f"/campaign/{cid}/town", town(b=homes), title="Белоград", places=places).get_json()
mid = j["mid"]
gm.post(f"/map/{mid}/edit", data={"csrf_token": gm.t, "action": "publish", "on": "1"})
v = talk(mid)
U = f"/map/{mid}/talk"
ok(35 <= len(v["rumors"]) <= 46 and 10 <= len(v["ties"]) <= 14 and v["folk"] == 120, f"город построен: слухов {len(v['rumors'])} на 120 жильцов, связей {len(v['ties'])}")
ok({str(r["id"]): r["text"] for r in v["rumors"]} == {k: t[0] for k, t in j["rumors"].items()} and len(j["ties"]) == len(v["ties"]), "редактор узнаёт о них сразу")
raw = pl.get(f"/campaign/{cid}/map?m={mid}").get_data(as_text=True) + json.dumps(data(pl, mid), ensure_ascii=False)
ok("talk" not in data(pl, mid) and not any(r["text"] in raw for r in v["rumors"]), "игроки пока ничего не знают")
ok(do(pl, U, act="make").status_code in (302, 403) and do(gm, U, act="чужое").status_code == 400, "игрок слухи не раздаёт")

open_ = next(r for r in v["rumors"] if data(pl, mid) and r["home"].startswith("Таверна") and q("SELECT hidden FROM map_people WHERE id = ?", r["id"])[0]["hidden"] == 0)
shut = next(r for r in v["rumors"] if r["home"] == "Жилой дом")
do(gm, U, act="tell", id=open_["id"], on=1)
j = do(gm, U, act="tell", id=shut["id"], on=1).get_json()
ok(sum(r["told"] for r in j["data"]["town"]["talk"]["rumors"]) == 2, "два слуха отданы")
t = {x["text"]: x for x in data(pl, mid)["talk"]}
ok(t[open_["text"]]["from"] == f"{open_['name']}, {open_['home']}" and t[shut["text"]]["from"] == "" and t[shut["text"]]["place"] == 0, "откуда слух, игроки знают, только если дом и жилец им открыты")
ok("truth" not in json.dumps(data(pl, mid)) and "ties" not in json.dumps(data(pl, mid)), "правда это или ложь и кто с кем связан, игрокам не сказано")
rows = q("SELECT text FROM log_entries WHERE text LIKE '💬 Слух:%' ORDER BY id")
ok(len(rows) == 2 and rows[0]["text"].endswith(f"({open_['name']})") and shut["name"] not in rows[1]["text"], "в журнале оба, имя спрятанного жильца не названо")
do(gm, U, act="tell", id=shut["id"], on=0)
do(gm, U, act="tell", id=open_["id"], on=1)
ok(len(data(pl, mid)["talk"]) == 1 and len(q("SELECT 1 FROM log_entries WHERE text LIKE '💬 Слух:%'")) == 2, "забрали: у игроков один слух; повторно отданный второй раз в журнал не пишется")

# ---------- свои слухи и связи ----------
j = do(gm, U, act="roll", id=open_["id"]).get_json()
ok(j["text"] and j["truth"] in (0, 1) and next(r for r in talk(mid)["rumors"] if r["id"] == open_["id"])["text"] == open_["text"], "другой слух предложен, но ещё не записан")
do(gm, U, act="rumor", id=shut["id"], text="  Мост  рухнет.\n", truth=0)
r = next(r for r in talk(mid)["rumors"] if r["id"] == shut["id"])
ok(r["text"] == "Мост рухнет." and r["truth"] == 0, "свой слух записан")
do(gm, U, act="rumor", id=shut["id"], text="")
ok(not any(r["id"] == shut["id"] for r in talk(mid)["rumors"]), "слух убран")
people = {p["name"]: p["id"] for p in q("SELECT id, name FROM map_people WHERE map_id = ?", mid)}
one, two = people["Имя1 0"], people["Имя2 0"]
ok(all(do(gm, U, act="tie", **{"a": one, "b": two, "k": "debt", **bad}).status_code == 400 for bad in ({"b": one}, {"k": "чума"}, {"a": 999999})), "связь с самим собой, с чужим или неизвестного вида не проходит")
j = do(gm, U, act="tie", a=one, b=two, k="debt", note="40 зм").get_json()["data"]["town"]["talk"]["ties"][-1]
ok(j["a"]["name"] == "Имя1 0" and j["b"]["name"] == "Имя2 0" and j["note"] == "40 зм" and j["k"] == "debt", "долг записан: кто и кому")
do(gm, U, act="tie", id=j["id"], a=two, b=one, k="feud", note="драка")
u = next(t for t in talk(mid)["ties"] if t["id"] == j["id"])
ok(u["k"] == "feud" and u["a"]["id"] == two and do(gm, U, act="tie", id=999999, a=one, b=two, k="kin").status_code == 404, "связь изменена")

# ---------- редактор ----------
d, _ = read(gm, mid)
ok(any(t["id"] == j["id"] for t in d["ties"]) and all({"rumor", "truth"} <= set(p) for h in d["places"] for p in h["people"]), "редактор открывает город со слухами и связями")
n, pl_, known = len(talk(mid)["rumors"]), d.pop("places"), []
d.pop("ties")
known = [p["id"] for p in pl_]
rev = 1
home = next(p for p in pl_ if any(x["id"] == one for x in p["people"]))
stale = next(x for p in pl_ for x in p["people"] if x["id"] == open_["id"])
do(gm, U, act="rumor", id=open_["id"], text="Новое на карте.")
stale["rumor"] = "Старое из редактора."
r = send(gm, f"/map/{mid}/town", d, title="Белоград", rev=rev, places=pl_, known=known).get_json()
ok(r["ok"] and next(x for x in talk(mid)["rumors"] if x["id"] == open_["id"])["text"] == "Новое на карте." and len(talk(mid)["rumors"]) == n, "сохранение в редакторе не портит слух, изменённый за столом")
stale["re"] = 1
send(gm, f"/map/{mid}/town", d, title="Белоград", rev=2, places=pl_, known=known)
ok(next(x for x in talk(mid)["rumors"] if x["id"] == open_["id"])["text"] == "Старое из редактора.", "поправленный в редакторе слух записан")
rest = [p for p in pl_ if p is not home]
send(gm, f"/map/{mid}/town", d, title="Белоград", rev=3, places=rest, known=known)
ok(not any(t["id"] == j["id"] for t in talk(mid)["ties"]), "дом снесли — связь пропала")
send(gm, f"/map/{mid}/town", d, title="Белоград", rev=4, places=pl_, known=[p["id"] for p in rest])
u = [t for t in talk(mid)["ties"] if t["id"] == j["id"]]
ok(u and u[0]["b"]["name"] == "Имя1 0" and u[0]["b"]["id"] != one, "снос отменили — жилец вернулся, и связь с ним")

# ---------- копия, файл, старый город ----------
v = talk(mid)
do(gm, f"/map/{mid}/copy", cid=cid)
twin = q("SELECT MAX(id) AS id FROM campaign_maps")[0]["id"]
w = talk(twin)
ok(twin != mid and sorted(r["text"] for r in w["rumors"]) == sorted(r["text"] for r in v["rumors"]) and not any(r["told"] for r in w["rumors"]), "в копии города те же слухи, игроки их ещё не слышали")
ok(sorted((t["a"]["name"], t["b"]["name"], t["k"]) for t in w["ties"]) == sorted((t["a"]["name"], t["b"]["name"], t["k"]) for t in v["ties"]) and {t["a"]["id"] for t in w["ties"]}.isdisjoint({t["a"]["id"] for t in v["ties"]}), "и те же связи между своими жильцами")
file = json.loads(gzip.decompress(gm.get(f"/map/{mid}/town.json?file=1").data))
fp, ft = file.pop("places"), file.pop("ties")
for p in fp:
    p["id"] = -p["id"]
    for x_ in p["people"]:
        x_["id"] = -x_["id"]
r = send(gm, f"/campaign/{cid}/town", file, title="Из файла", places=fp, ties=[{**t, "a": -t["a"], "b": -t["b"]} for t in ft]).get_json()
w = talk(r["mid"])
ok(len(w["rumors"]) == len(v["rumors"]) and len(w["ties"]) == len(v["ties"]) and r["rumors"] == {}, "город из файла — со своими слухами и связями, лишнего не придумано")
x("UPDATE map_people SET rumor = '' WHERE map_id = ?", (mid,))
x("DELETE FROM map_ties WHERE map_id = ?", (mid,))
j = do(gm, U, act="make").get_json()["data"]["town"]["talk"]
ok(len(j["rumors"]) > 30 and len(j["ties"]) > 8, "старому городу слухи и связи придумываются кнопкой")
for _ in range(6):
    do(gm, U, act="make")
v = talk(mid)
ok(len(v["rumors"]) == TT.MAX and len(v["ties"]) <= TT.MAX and len({r["text"] for r in v["rumors"]}) == TT.MAX, f"больше {TT.MAX} сайт не придумывает, повторов нет")
bare = send(gm, f"/campaign/{cid}/town", town(), title="Пустой").get_json()["mid"]
ok(do(gm, f"/map/{bare}/talk", act="make").status_code == 400 and talk(bare)["folk"] == 0, "в пустом городе говорить некому")
do(gm, f"/map/{bare}/house", act="fill", spot=1)
ok(talk(bare)["folk"] > 0, "дом заселили за столом")
print("ALL OK")
