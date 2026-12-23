"""Стартовый уровень в нулевой сессии: Мастер ставит его в пульте, игроки видят до выбора класса; смена на ходу."""
import json
from common import *
import seed  # noqa: F401
from turntables import zero_flow as Z

gm = client("gm", admin=True, create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
x("DELETE FROM characters WHERE campaign_id = ?", (cid,))
x("DELETE FROM campaign_members WHERE campaign_id = ?", (cid,))
x("UPDATE campaigns SET zero = ?, start_level = 1 WHERE id = ?",
  (json.dumps({"prologue": True, "class_repeat": True, "race_repeat": True, "mystery": False, "room": "masks"}), cid))
P = {n: client(n) for n in ("Ярослава", "Доброгнев")}
ID = {n: q("SELECT id FROM users WHERE username = ?", (n,))[0]["id"] for n in P}
for n in P:
    x("INSERT INTO campaign_members VALUES (?, ?)", (cid, ID[n]))
URL = f"/campaign/{cid}/zero"
Z.SHUFFLE_MS = Z.REVEAL_STEP_MS = Z.LOT_MS = 0
checks = A.problems_of
A.problems_of = lambda ch: []


def act(action, code=200, **data):
    r = gm.post(URL + "/gm", data=dict(csrf_token=gm.t, action=action, **data))
    assert r.status_code == code, (action, r.status_code, r.get_data(as_text=True)[:200])
    return r.get_json()


def me(n):
    return P[n].get(URL + "/state").get_json()


def level():
    return q("SELECT start_level FROM campaigns WHERE id = ?", (cid,))[0]["start_level"]


def save(n, lv, seen=None, **data):
    form = {"csrf_token": P[n].t, "name": "Герой " + n[0], "campaign_id": cid, "data": json.dumps({"level": lv, "class": "fighter", "race": "elf", "subrace": "wood", **data})}
    if seen is not None:
        form["level_seen"] = seen
    return P[n].post("/character/new", data=form)


def hero(n):
    return q("SELECT * FROM characters WHERE owner_id = ? ORDER BY id DESC", (ID[n],))[0]


# ---------- до начала и во время записок ----------
page = gm.get(URL).get_data(as_text=True)
ok('id="zg-level"' in page and act("level", level=5)["level"] == 5 and level() == 5, "до записок: уровень задан в пульте, он же — в настройках кампании")
ok('name="start_level"' in gm.get(f"/campaign/{cid}/edit").get_data(as_text=True), "(поле настроек кампании на месте)")
act("level", code=400, level=0); act("level", code=400, level=21); act("level", code=400, level="много")
ok(level() == 5, "уровень вне 1–20 не принят")
ok(P["Ярослава"].post(URL + "/gm", data={"csrf_token": P["Ярослава"].t, "action": "level", "level": 9}).status_code in (302, 403) and level() == 5, "игрок уровень не меняет")
act("start")
s = me("Ярослава")
ok(s["phase"] == "class" and s["me"]["state"] == "none" and s["level"] == 5, "игрок видит уровень до выбора класса")
ok('id="zp-level"' in P["Ярослава"].get(URL).get_data(as_text=True), "и место для него есть на странице")
rev = s["rev"]
act("level", level=8)
s = me("Ярослава")
ok(s["level"] == 8 and s["rev"] > rev and s["phase"] == "class", "сменили во время записок: страницы игроков обновятся, записки целы")
rev = s["rev"]
act("level", level=8)
ok(me("Ярослава")["rev"] == rev, "то же число — ничего не происходит")

# ---------- комната: героев уже собирают ----------
for n in P:
    P[n].post(URL + "/slip", data={"csrf_token": P[n].t, "value": "fighter"})
act("shuffle"); act("accept_all"); act("next")
for n in P:
    P[n].post(URL + "/slip", data={"csrf_token": P[n].t, "value": "elf", "sub": "wood"})
act("shuffle"); act("accept_all")
ok(act("next")["phase"] == "room", "(записки разобраны)")
html = P["Ярослава"].get(f"/character/new?campaign={cid}").get_data(as_text=True)
ok('name="level_seen"' in html and '"start_level": 8' in html, "конструктор открылся на 8 уровне и помнит, какой уровень видел игрок")
act("level", level=6)
r = save("Ярослава", 8, seen=8)
html = r.get_data(as_text=True)
ok(r.status_code == 200 and "было 8, теперь 6" in html and not q("SELECT 1 FROM characters WHERE owner_id = ?", (ID["Ярослава"],)), "уровень сменили при открытом листе: герой не сохранён, игроку сказали")
ok('"level": 6' in html, "форма вернулась уже с новым уровнем")
ok(save("Ярослава", 6, seen=6).status_code == 302 and json.loads(hero("Ярослава")["data"])["level"] == 6, "второй раз — сохранён, 6 уровень")
ok(save("Доброгнев", 3).status_code == 302 and json.loads(hero("Доброгнев")["data"])["level"] == 6, "без отметки об уровне — как раньше: герой подогнан под кампанию")

# ---------- собранные герои и новый уровень ----------
g = act("level", level=8)["heroes"]
ok(all(h["gap"]["kind"] == "low" and h["gap"]["level"] == 6 and h["gap"]["start"] == 8 and not h["gap"]["up"] for h in g), "у собранных героев виден разрыв: 6 против 8")
to = {h["player"]: h["gap"]["to"] for h in g}
A.problems_of = checks
sheet = lambda: P["Доброгнев"].get(f"/character/{hero('Доброгнев')['id']}").get_data(as_text=True)
ok("кампания начинается с 8" in sheet(), "и в проверке листа — тоже")
act("level", level=6)
ok("кампания начинается с" not in sheet(), "вернули 6 — проверка листа пересчитана сразу, хотя героя не правили")
act("level", level=8)
x("UPDATE characters SET approval = 'approved' WHERE id = ?", (hero("Ярослава")["id"],))
j = gm.post(to["Ярослава"], data={"csrf_token": gm.t, "action": "up"}, headers={"X-Requested-With": "fetch"}).get_json()
ok(j["ok"] and me("Ярослава")["hero"]["gap"]["up"] == f"/levelup/{j['lid']}", "«Поднять»: игроку на его странице — повышение, даже если герой уже согласован")
ok([h["gap"]["up"] for h in gm.get(URL + "/state").get_json()["heroes"]] == [False, True], "Мастер видит, что игрок повышает")
g = act("level", level=4)["heroes"]
ok({h["gap"]["kind"] for h in g} == {"high"}, "уровень опустили: герои выше стартового")
for n in P:
    j = gm.post(to[n], data={"csrf_token": gm.t, "action": "down"}, headers={"X-Requested-With": "fetch"}).get_json()
    ok(j.get("ok") and json.loads(hero(n)["data"])["level"] == 4, f"«Понизить до 4»: {hero(n)['approval']}")
ok(not q("SELECT 1 FROM levelups WHERE status = 'pending'"), "открытое повышение при этом снято")
ok(all(h["gap"] is None for h in gm.get(URL + "/state").get_json()["heroes"]) and "gap" not in me("Ярослава")["hero"], "разрыва больше нет")

act("finish")
ok(act("level", level=1)["level"] == 1, "после нулевой сессии число по-прежнему одно с настройками")
print("ALL OK")
