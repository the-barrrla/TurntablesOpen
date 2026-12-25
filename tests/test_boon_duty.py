"""Дары: сайт сам стабилизирует в начале хода, а дела Мастера видны полосами на его ширме и нигде больше (turntables/boon_duty.py)."""
import json

from common import *
import seed

gm, cid = seed.gm, seed.cid
pl = client("pl")
T, E = (q("SELECT id FROM characters WHERE name=?", (n,))[0]["id"] for n in ("Торин", "Элара"))


def html(c, url):
    return c.get(url).get_data(as_text=True)


def give(key, hero=T, **kw):
    r = gm.post(f"/campaign/{cid}/boons/act", data={"csrf_token": gm.t, "act": "give", "body": json.dumps(dict(kw, key=key, heroes=[hero]))})
    assert r.status_code == 200, r.get_data(as_text=True)
    return q("SELECT MAX(id) i FROM boons")[0]["i"]


def state(hero):
    r = q("SELECT data FROM character_state WHERE character_id=?", (hero,))
    return json.loads(r[0]["data"]) if r else {}


def put(hero, **kw):
    with A.app.test_request_context():
        with A.app.app_context():
            st = A.load_char_state(hero)
            st.update(kw)
            A.save_char_state(hero, st)
            A.get_db().commit()


def log(gm_only=0):
    return [r["text"] for r in q("SELECT text FROM log_entries WHERE gm_only=? ORDER BY id DESC LIMIT 12", (gm_only,))]


def turn():
    return gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})


def prompts():
    return [p for p in json.loads(q("SELECT events FROM combats")[0]["events"] or "[]") if p["type"] == "death"]


# ---------- стабилизация ----------
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [T, E]})
row = {r["ref_id"]: r["id"] for r in q("SELECT id, ref_id FROM combatants")}
gm.post(f"/campaign/{cid}/combat/initiative", data={"csrf_token": gm.t, f"ini_{row[E]}": "15", f"ini_{row[T]}": "10"})
w = give("wound")
down = {"hp": 0, "death": {"s": 0, "f": 1}, "conditions": [{"key": "unconscious", "rounds": None}]}
put(T, **down)
turn()
ok(state(T)["death"] == {"s": 3, "f": 0} and state(T)["hp"] == 0, "умирал в начале своего хода: стабилизирован")
ok(not prompts(), "окна спасброска от смерти нет")
ok("Торин: стабилизирован. Причина: «Благословение затягивающихся ран»" in log(), "в журнале — кто и почему")
gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})
ok(state(T)["death"] == {"s": 0, "f": 1}, "«Отменить» вернуло и ход, и героя")
ok(q("SELECT turn FROM combats")[0]["turn"] == 0, "ход снова прежний")
put(E, **down)
turn(); turn()
ok(state(E)["death"] == {"s": 0, "f": 1} and len(prompts()) == 1, "без дара: обычный спасбросок")
put(T, hp=0, death={"s": 0, "f": 3})
x("UPDATE characters SET status='alive' WHERE id=?", (T,))
turn()
ok(state(T)["death"]["f"] == 3, "три провала: погибшего дар не поднимает")
x("UPDATE boons SET secret=1 WHERE id=?", (w,))
put(T, **down)
x("UPDATE characters SET status='alive' WHERE id=?", (T,))
turn(); turn()
ok(state(T)["death"]["s"] == 3 and log()[0] != "" and any(t == "Торин: стабилизирован" for t in log()), "тайный дар: всем — только исход")
ok(any("Причина" in t for t in log(1)), "тайный дар: причина — Мастеру")
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "end"})

# ---------- полосы на ширме ----------
party = f"/campaign/{cid}/party"
party = party if gm.get(party).status_code == 200 else f"/campaign/{cid}"
WORDS = {"feather": "урон от падения не считается", "undetect": "магические сенсоры его не находят", "immortality": "состарить нельзя"}
ids = {k: give(k) for k in WORDS}
page = html(gm, party)
ok(all(w_ in page for w_ in WORDS.values()) and "Дары: помните за столом" in page, "постоянные дары — строками на ширме")
n = give("night")
NIGHT = "невидимость до действия или реакции"
ok(NIGHT not in html(gm, party), "ночной дух: пока герой виден, строки нет")
pl.post(f"/campaign/{cid}/action", data={"csrf_token": pl.t, "actor": f"pc:{T}", "type": "feature", "src_sel": "src-feature=Дар ночного духа", "econ": "action", "effect": "none"})
put(T, hp=None, death={"s": 0, "f": 0}, conditions=[], marks=[{"k": "other", "t": "Дар ночного духа", "sp": f"boon_{n}", "src": f"pc:{T}"}])
ok("Торин: " + NIGHT in html(gm, party), "ночной дух: невидим — строка есть")
v = give("vitality")
VIT = "Торин: чары живучести"
ok(VIT not in html(gm, party), "чары живучести: пока не потрачены, просить нечего")
with A.app.test_request_context():
    s2 = A.load_char_state(T)
    s2["resources"] = [r for r in s2["resources"] if r.get("key") != f"boon_{v}"] + [{"key": f"boon_{v}", "name": "Чары живучести", "cur": 0, "max": 1, "reset": "none"}]
    A.save_char_state(T, s2)
    A.get_db().commit()
page = html(gm, party)
ok(VIT in page and "Снимите болезнь" in page, "чары живучести потрачены: просьба на ширме")
f = give("feat")
ok("Торин: новая черта" in html(gm, party), "черта не выбрана: просьба на ширме")

# ---------- никто, кроме Мастера ----------
SECRET = [*WORDS.values(), NIGHT, "Снимите болезнь", "Дары: помните за столом", "aff-strip"]
for c, url in ((pl, party), (client("pl2"), party), (pl, "/live"), (A.app.test_client(), "/tv"), (A.app.test_client(), "/tv/state")):
    t = html(c, url)
    ok(not any(w_ in t for w_ in SECRET), f"игрокам и телевизору полос нет: {url}")
ok(pl.post(f"/boon/{v}/noted", data={"csrf_token": pl.t}).status_code in (302, 403), "«Готово» — только Мастеру")
ok(not q("SELECT noted FROM boons WHERE id=?", (v,))[0]["noted"], "игрок ничего не отметил")

# ---------- «Готово» и сами уходят ----------
ok(gm.post(f"/boon/{v}/noted", data={"csrf_token": gm.t}).get_json()["ok"], "«Готово»")
ok(VIT not in html(gm, party), "после «Готово» полосы нет")
x("UPDATE boons SET noted=0, used_at=100 WHERE id=?", (v,)); x("UPDATE campaigns SET world_time=? WHERE id=?", (100 + 1439, cid))
ok(VIT in html(gm, party), "сутки ещё идут")
x("UPDATE campaigns SET world_time=? WHERE id=?", (100 + 1440, cid))
ok(VIT not in html(gm, party), "сутки прошли: полоса ушла сама")
gm.post(f"/campaign/{cid}/boons/act", data={"csrf_token": gm.t, "act": "take", "body": json.dumps({"id": ids["feather"]})})
ok(WORDS["feather"] not in html(gm, party), "дар забрали: строки нет")
print("ALL OK")
