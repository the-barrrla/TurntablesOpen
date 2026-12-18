"""Сцены за столом с данными сайта (turntables/fx_table.py, static/fx-table.js): «Бой!» ждёт инициативу всех и показывает
порядок ходов, конец боя с итогами, привал — кто ещё тратит кости и итог у каждого, путь отряда по карте. Главное — что
игрокам и телевизору не уходит лишнего: спрятанные участники, урон по врагам со скрытыми хитами, неоткрытые карты."""
from vtt_util import *
import seed  # noqa: F401  (Мастер gm, игроки pl и pl2 с героями)

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin, elara = (q("SELECT id FROM characters WHERE name = ?", (n,))[0]["id"] for n in ("Торин", "Элара"))
x("UPDATE campaigns SET world_time = 543210, players_act = 1 WHERE id = ?", (cid,))
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
tv = tv_client(gm)


def live(c):
    return c.get(f"/live?cid={cid}").get_json()


def tvs():
    return tv.get("/tv/state").get_json()


def ev(j, kind):
    return [e for e in j["fx"] if e["kind"] == kind]


def combat(**kw):
    return P(gm, f"/campaign/{cid}/combat", **kw)


def start(n=2):
    combat(action="start", pc=[torin, elara], enemies=json.dumps([{"enemy_pick": "Гоблин", "enemy_count": str(n), "hp_mode": "std"}]))
    return {r["name"]: r["id"] for r in q("SELECT c.id, c.name FROM combatants c WHERE c.combat_id = (SELECT MAX(id) FROM combats)")}


# ---------- «Бой!» ждёт инициативу ----------
ids = start()
jg, jp, jt = live(gm), live(pl), tvs()
for who, j in (("Мастер", jg), ("игрок", jp), ("телевизор", jt)):
    ok(len(j["combat_start"]) == 1 and len(j["combat_start"][0]["rows"]) == 4 and all(r["ini"] is None for r in j["combat_start"][0]["rows"])
       and j["ini_wait"][0]["key"] == j["combat_start"][0]["key"], f"{who}: сцена «Бой!» знает, кого ждёт")
ok([r["name"] for r in jp["inis"]] == ["Торин"] and jp["inis"][0]["can_enter"] and not jp["inis"][0].get("gm"), "игрок вписывает только своего героя")
ok(len(jg["inis"][0]["rows"]) == 4, "Мастер может вписать за всех")
h = pl.get(f"/campaign/{cid}/party").get_data(as_text=True)
ok("вписать свою" in h and "вписать всем" not in h, "скрыл окно — вернуть можно из карточки боя")
x("UPDATE campaigns SET players_act = 0 WHERE id = ?", (cid,))
ok("вписать свою" not in pl.get(f"/campaign/{cid}/party").get_data(as_text=True) and not live(pl)["inis"][0]["can_enter"], "данные вносит только Мастер — кнопки у игрока нет")
x("UPDATE campaigns SET players_act = 1 WHERE id = ?", (cid,))

url_p, url_g = jp["inis"][0]["url"], jg["inis"][0]["url"]
P(pl, url_p, **{f"ini_{ids['Торин']}": "18", f"roll_{ids['Торин']}": "16"})
rows = {r["name"]: r["ini"] for r in live(pl2)["ini_wait"][0]["rows"]}
ok(rows["Торин"] == 18 and rows["Элара"] is None and not ev(live(gm), "initiative"), "вписанное видно остальным, порядка ходов ещё нет")
P(gm, url_g, **{f"ini_{ids['Гоблин 1']}": "12", f"ini_{ids['Гоблин 2']}": "7"})
P(pl2, live(pl2)["inis"][0]["url"], **{f"ini_{ids['Элара']}": "10", f"roll_{ids['Элара']}": "7"})
for who, j in (("Мастер", live(gm)), ("игрок", live(pl)), ("телевизор", tvs())):
    e = ev(j, "initiative")
    ok(not j["ini_wait"] and len(e) == 1 and [o["name"] for o in e[0]["data"]["order"]] == ["Торин", "Гоблин 1", "Элара", "Гоблин 2"]
       and [o["init"] for o in e[0]["data"]["order"]] == [18, 12, 10, 7], f"{who}: вписали все — порядок ходов")

# ---------- спрятанный Мастером участник: игрокам и телевизору о нём — ничего ----------
mid = new_field(gm, cid, publish=True)
J(gm, f"/map/{mid}/combat", action="place", x="350", y="245")
tid = q("SELECT id FROM vtt_tokens WHERE map_id = ? AND actor = ?", (mid, f"en:{ids['Гоблин 2']}"))[0]["id"]
J(gm, f"/map/{mid}/token", action="edit", ids=json.dumps([tid]), hidden="1")        # засада
for who, j in (("игрок", live(pl)), ("телевизор", tvs())):
    ok([o["name"] for o in ev(j, "initiative")[0]["data"]["order"]] == ["Торин", "Гоблин 1", "Элара"], f"{who} не видит спрятанного в порядке ходов")
ok(len(ev(live(gm), "initiative")[0]["data"]["order"]) == 4, "Мастер видит всех")
x("UPDATE combatants SET initiative = NULL WHERE id = ?", (ids["Элара"],))
ok({r["name"] for r in live(pl)["ini_wait"][0]["rows"]} == {"Торин", "Гоблин 1", "Элара"}, "и в списке «кого ждём» спрятанного нет")
x("UPDATE combatants SET initiative = 10 WHERE id = ?", (ids["Элара"],))
J(gm, f"/map/{mid}/token", action="edit", ids=json.dumps([tid]), hidden="0")

# ---------- конец боя ----------
def act(actor, target, effect, amount, **extra):
    return P(gm, f"/campaign/{cid}/action", actor=actor, type="attack", desc="Удар", effect=effect, econ="action", target=target, amount=str(amount), **extra)


act(f"pc:{elara}", f"en:{ids['Гоблин 1']}", "damage", 4)
act(f"pc:{torin}", f"en:{ids['Гоблин 1']}", "damage", q("SELECT hp FROM combatants WHERE id = ?", (ids["Гоблин 1"],))[0]["hp"] or 1, crit="1")
best = max(4, q("SELECT MAX(amount) AS n FROM combat_events WHERE effect = 'damage'")[0]["n"])
total = q("SELECT SUM(amount) AS n FROM combat_events WHERE effect = 'damage' AND target_side = 'enemy'")[0]["n"]
x("UPDATE campaigns SET enemy_hp_vis = 'hidden' WHERE id = ?", (cid,))
combat(action="end")
g, p, t = (ev(j, "combat-end")[0]["data"] for j in (live(gm), live(pl), tvs()))
ok(g["damage"] == total and g["best"]["n"] == best and g["kills"] == 1 and (g["standing"], g["total"]) == (2, 2) and g["rounds"] >= 1, "Мастеру — урон, лучший удар, поверженные")
for who, d in (("игроку", p), ("телевизору", t)):
    ok("damage" not in d and "n" not in d["best"] and "gm" not in d and d["best"]["who"] and d["kills"] == 1, f"{who} при скрытых хитах — без чисел урона")
ok(not ev(live(pl), "initiative"), "бой кончился — порядок ходов больше не приходит")
x("DELETE FROM fx_events")

# ---------- привал ----------
for ch, n in ((torin, 14), (elara, 9)):
    P(gm, f"/character/{ch}/track", op="damage", n=str(n))
gm.post(f"/campaign/{cid}/rest", data={"csrf_token": gm.t, "kind": "short", "pc": [torin, elara]})
jp, jg, jt = live(pl), live(gm), tvs()
mine = {r["name"]: r for r in jp["rest"][0]["heroes"]}
ok(ev(jp, "short-rest")[0]["data"]["rid"] == jp["rest"][0]["id"] and mine["Торин"]["url"] and "url" not in mine["Элара"] and "left" not in mine["Элара"],
   "игрок тратит кости только своего героя")
ok(jg["rest"][0]["gm"] and jg["rest"][0]["close"] and not jp["rest"][0]["close"] and not jt["rest"][0]["close"], "завершить привал может только Мастер")
url, left = mine["Торин"]["url"], mine["Торин"]["left"]


def scene(c, u, **kw):
    return P(c, u, **dict(kw, **{"from": "scene"})).get_json()


ok(not scene(pl, url, action="spend", value="99")["ok"] and "от 1 до" in scene(pl, url, action="spend", value="0")["error"], "невозможное число не принимается")
hp0 = live(pl) and q("SELECT hp0 FROM rest_dice WHERE character_id = ?", (torin,))[0]["hp0"]
r = scene(pl, url, action="spend", value="6")
ok(r["ok"] and r["left"] == left - 1 and r["heal"] == 6 + mine["Торин"]["con"], "кость потрачена: выпавшее + Телосложение")
ok(P(pl2, url, action="spend", value="6", **{"from": "scene"}).status_code == 403, "чужую кость не потратить")
ok(scene(pl, url, action="done")["ok"] and not scene(pl, url, action="spend", value="3")["ok"], "«Хватит» — дальше кости не тратятся")
ok({h_["name"]: h_["done"] for h_ in live(pl2)["rest"][0]["heroes"]} == {"Торин": True, "Элара": False} and not ev(live(pl2), "rest-done"), "остальные видят, кто уже закончил")
url2 = [h_ for h_ in live(pl2)["rest"][0]["heroes"] if h_["name"] == "Элара"][0]["url"]
scene(pl2, url2, action="done")
j = live(pl)
done = {h_["name"]: h_ for h_ in ev(j, "rest-done")[0]["data"]["heroes"]}
ok(not j["rest"] and done["Торин"]["hp1"] - done["Торин"]["hp0"] == r["heal"] and len(done["Торин"]["dice"]) == 1 and done["Элара"]["dice"] == [], "отдохнули все — привал закрылся сам, у каждого свой итог")
ok(len(ev(tvs(), "rest-done")) == 1 and scene(pl, url, action="spend", value="3").get("closed"), "итог виден на телевизоре, после привала кости не тратятся")
x("DELETE FROM fx_events")
gm.post(f"/campaign/{cid}/rest", data={"csrf_token": gm.t, "kind": "short", "pc": [torin, elara]})
close = live(gm)["rest"][0]["close"]
ok(P(pl, close).status_code in (302, 403) and live(gm)["rest"], "игрок привал не завершает")
ok(P(gm, close).get_json()["ok"] and len(ev(live(pl), "rest-done")) == 1 and not live(pl)["rest"], "Мастер завершает привал за всех")
x("DELETE FROM fx_events")

# ---------- путь по карте ----------
gm.post(f"/campaign/{cid}/map/upload", data={"csrf_token": gm.t, "title": "Побережье", "file": (png(), "m.png")}, content_type="multipart/form-data")
mid = q("SELECT id FROM campaign_maps WHERE kind = 'world'")[0]["id"]
P(gm, f"/map/{mid}/scale", width="700")
P(gm, f"/map/{mid}/path", x="0.1", y="0.5", label="Ривервью")
P(gm, f"/map/{mid}/path", x="0.2", y="0.5", label="Тайник", travel="1")
ok(not ev(live(gm), "travel") and tv.get(f"/map/{mid}/file?v=screen2048").status_code in (302, 403, 404), "карта не открыта игрокам — сцены пути нет, телевизор карту не получит")
P(gm, f"/map/{mid}/edit", action="publish", on="1")
P(gm, f"/map/{mid}/path", x="0.302", y="0.5", label="Старая шахта", travel="1")
e = ev(live(pl), "travel")
d = e[0]["data"] if e else {}
ok(len(e) == 1 and (d["from"], d["to"]) == ("Тайник", "Старая шахта") and d["days"] == 3 and len(d["date"]) == 3 and d["a"] == [0.2, 0.5], "переход: откуда, куда и даты трёх дней пути")
ok(len(ev(tvs(), "travel")) == 1 and tv.get(d["src"]).status_code == 200, "телевизор показывает путь на той же карте")

# ---------- подключение ----------
for page, html in (("сайт", pl.get("/").get_data(as_text=True)), ("ТВ", open(A.os.path.join(A.BASE_DIR, "templates", "tv.html"), encoding="utf-8").read())):
    ok(0 < html.find("fx-scenes.js") < html.find("fx-table.js") and "fx-table.css" in html, page + " подключает сцены с данными")
print("ALL OK")
