"""Герой не на стартовом уровне кампании (turntables/level_start.py): цепочка повышений, понижение, проверка листа."""
import json
import re
from common import *
import seed
from turntables import level_start as LS

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]


def camp(level, **kw):
    x("UPDATE campaigns SET start_level = ? WHERE id = ?", (level, cid))
    for k, v in kw.items():
        x(f"UPDATE campaigns SET {k} = ? WHERE id = ?", (v, cid))
    A._PROBLEM_CACHE.clear()


def hero(name, who="pl", approval="draft", **data):
    ch = seed.char(name, seed.uid[who], {"class": "fighter", "subclass": "champion", "level": 5, "choices": {"fstyle": ["defense"]}, **data})
    x("UPDATE characters SET approval = ? WHERE id = ?", (approval, ch))
    return ch


def data_of(ch):
    return json.loads(q("SELECT data FROM characters WHERE id = ?", (ch,))[0]["data"])


def problems(ch):
    A._PROBLEM_CACHE.clear()
    with A.app.test_request_context():
        A.g.user = None
        return [(p["level"], p["text"]) for p in A.character_problems(A.load_characters("c.id = ?", (ch,), everyone=True)[0])]


def about(ch):
    return [p for p in problems(ch) if "стартового" in p[1]]


def page(ch, who=pl):
    return who.get(f"/character/{ch}").get_data(as_text=True)


def start(ch, who=pl, act="up", **kw):
    return who.post(f"/character/{ch}/to-start", data={"csrf_token": who.t, "action": act, **kw})


def pending(ch):
    return q("SELECT * FROM levelups WHERE character_id = ? AND status = 'pending' ORDER BY id", (ch,))


# ---------- кого касается ----------
camp(8)
low = hero("Пятый")
ok(about(low) == [("warn", "Уровень героя ниже стартового: кампания начинается с 8")], "герой 5 уровня в кампании с 8: предупреждение в проверке листа")
high = hero("Девятый", level=9, abilities_extra={"str": 4})
ok(about(high) == [("warn", "Уровень героя выше стартового: кампания начинается с 8")], "герой 9 уровня: тоже предупреждение, не запрет")
ok(not about(hero("Согласован", approval="approved")), "согласованного героя уровень кампании не касается")
ok(not about(hero("Ровно", level=8)), "герой на стартовом уровне: молчим")
html = page(low)
ok('id="level-start"' in html and "Повысить до 8" in html, "на листе героя: оба числа и «Повысить до 8»")
ok("Понизить до 8" in page(high) and 'id="level-start"' in page(high, gm), "у героя выше — «Понизить до 8»; Мастер видит разницу при согласовании")
ok(start(low, pl2).status_code in (403, 404), "чужого героя не повысить")
ok(start(high).status_code == 302 and not pending(high) and data_of(high)["level"] == 9, "«повысить» героя выше стартового — ничего не меняет")

now = lambda ch: "стартового" in page(ch, gm).split('id="readiness"')[1].split("</section>")[0]
ok(now(high) and "решить выше" in page(high), "предупреждение на листе ведёт к блоку, где это решают")
x("UPDATE characters SET approval = 'pending' WHERE id = ?", (high,))
gm.post(f"/character/{high}/approval", data={"csrf_token": gm.t, "action": "approve"})
ok(not now(high), "согласовали как есть — предупреждения нет")
x("UPDATE characters SET approval = 'draft' WHERE id = ?", (high,)); A._PROBLEM_CACHE.clear()

# ---------- цепочка повышений ----------
r = start(low)
p = pending(low)
ok(len(p) == 1 and p[0]["from_level"] == 5 and p[0]["target"] == 8 and r.headers["Location"].endswith(f"/levelup/{p[0]['id']}"), "открылось обычное повышение 5 → 6 с целью 8")
html = pl.get(f"/levelup/{p[0]['id']}").get_data(as_text=True)
ok("Уровень 1 из 3 до стартового" in html and 'data-hp-throw="' in html, "на странице повышения виден ход: 1 из 3; кость можно бросить здесь")
live = json.loads(pl.get("/live").get_data(as_text=True))
note = [n for n in live.get("notices", []) if n["title"] == "Повышение до 8 уровня"]
ok(note and "fx" not in note[0], "окно напоминания одно на всю цепочку")
first = p[0]["id"]


def step(ch, **form):
    lid = pending(ch)[0]["id"]
    r = pl.post(f"/levelup/{lid}", data={"csrf_token": pl.t, "hp_mode": "roll", "hp_roll": "7", "rules_ack": "1", **form})
    return r


r = step(low, asi_mode="plus2", a1="str")
p = pending(low)
ok(data_of(low)["level"] == 6 and p[0]["from_level"] == 6 and p[0]["target"] == 8 and r.headers["Location"].endswith(f"/levelup/{p[0]['id']}"), "6 уровень применён — сразу открыт следующий")
ok("Уровень 2 из 3 до стартового" in pl.get(f"/levelup/{p[0]['id']}").get_data(as_text=True), "ход: 2 из 3")
ok(start(low).headers["Location"].endswith(f"/levelup/{p[0]['id']}") and len(pending(low)) == 1, "нажали «Повысить» ещё раз — второй заявки нет")
step(low)
r = step(low, asi_mode="plus11", a1="str", a2="con")
d = data_of(low)
ok(d["level"] == 8 and not pending(low) and "/done" in r.headers["Location"], "8 уровень: дошли, открылся итог")
ok(d["hp_rolls"] == {"6": 7, "7": 7, "8": 7} and d["abilities_extra"]["str"] == 3 and d["abilities_extra"]["con"] == 1, "хиты и повышения записаны за каждый уровень")
ok(d["asi_picks"] == {"fighter:4": {"m": "old"}, "fighter:6": {"m": "2", "a": ["str"]}, "fighter:8": {"m": "11", "a": ["str", "con"]}}, "4 уровень — как был, 6 и 8 — выбраны")
ok(not about(low), "предупреждения больше нет")
html = pl.get(r.headers["Location"]).get_data(as_text=True)
ok("Прежние уровни" in html and f"/levelup/{first}/done" in html, "в итоге — ссылки на прошлые уровни цепочки")

# обычное повышение — по-прежнему на один уровень
x("UPDATE characters SET approval='approved' WHERE id=?", (low,))
gm.post(f"/campaign/{cid}/levelup", data={"csrf_token": gm.t, "pc": [low]})
lid = pending(low)[0]["id"]
html = pl.get(f"/levelup/{lid}").get_data(as_text=True)
ok("до стартового" not in html and 'data-hp-throw="' not in html, "повышение от Мастера: без цепочки и без броска на сайте")
r = step(low)
ok(not pending(low) and "/done" in r.headers["Location"] and data_of(low)["level"] == 9, "и заканчивается одним уровнем")

# ---------- мультикласс ----------
camp(6, multiclass="free")
mc = hero("Двойной", level=4, **{"class_path": ["fighter"] * 3 + ["rogue"], "subclasses": {"fighter": "champion"}})
start(mc)
lid = pending(mc)[0]["id"]
r = pl.post(f"/levelup/{lid}", data={"csrf_token": pl.t, "as": "fighter", "hp_mode": "avg", "asi_mode": "plus2", "a1": "dex", "rules_ack": "1"})
d = data_of(mc)
ok(d["class_path"] == ["fighter"] * 3 + ["rogue", "fighter"] and pending(mc)[0]["from_level"] == 5, "мультикласс: на каждом шаге выбирают, какой класс растёт")

# ---------- выше стартового: понизить ----------
camp(8, multiclass="off")
x("UPDATE characters SET data = json_set(data, '$.hp_max', '99') WHERE id = ?", (high,))
revs = len(q("SELECT 1 FROM character_revisions WHERE character_id = ?", (high,)))
start(high, act="down")
d = data_of(high)
ok(d["level"] == 8 and d["hp_max"] == "", "«Понизить до 8»: уровень 8, вписанный максимум хитов сброшен — считает сайт")
ok(len(q("SELECT 1 FROM character_revisions WHERE character_id = ?", (high,))) == revs + 1, "версия листа записана в историю")
ok(not about(high), "и вопрос снят")
camp(4, multiclass="free")
two = hero("Трое", level=6, **{"class_path": ["fighter"] * 4 + ["rogue"] * 2, "subclasses": {"fighter": "champion"}})
start(two, act="down")
d = data_of(two)
ok(d["level"] == 4 and d["class"] == "fighter" and not d.get("class_path"), "мультикласс: уходят последние уровни пути")
young = LS.lowered({"class": "fighter", "subclass": "champion", "level": 5}, 2)
ok(young["subclass"] == "" and young["level"] == 2, "на уровне без подкласса подкласса нет")
approved = hero("Уже в игре", approval="approved", level=9)
start(approved, gm, act="down")
ok(data_of(approved)["level"] == 9, "согласованного героя кнопка не понижает и у Мастера")

# ---------- Мастер поднимает героя ----------
camp(7)
late = hero("Отстал", approval="approved", level=6)
ok(start(late).status_code == 302 and not pending(late), "игрок согласованного героя сам не поднимет")
r = gm.post(f"/character/{late}/to-start", data={"csrf_token": gm.t, "action": "up"}, headers={"X-Requested-With": "fetch"})
ok(r.get_json()["ok"] and pending(late)[0]["target"] == 7, "а Мастер — поднимет: игроку придёт окно")
ok("6&nbsp;→&nbsp;7" in gm.get(f"/campaign/{cid}/party").get_data(as_text=True), "у Мастера заявка видна в «Отряде»")

# отмена шага цепочки не плодит заявок
camp(8)
back = hero("Отмена", level=6)
start(back)
step(back)
nxt = pending(back)[0]["id"]
x("UPDATE characters SET data = json_set(data, '$.level', 6) WHERE id = ?", (back,))
x("UPDATE levelups SET status = 'pending' WHERE character_id = ? AND from_level = 6", (back,))
step(back)
ok([p["id"] for p in pending(back)] == [nxt], "отменили и прошли уровень снова — следующая заявка та же")
print("ALL OK")
