"""«Что дал отдых» (turntables/rest_day.py): окно игрока после долгого отдыха — что вернулось и что выбрать на сегодня; «Сделаю позже»
и строка на «Отряде»; заряды и утренний спасбросок не выскакивают своими окнами; отмена убирает окно. Привал: ячейки в сцене и строка
«Вернулось» только у своего игрока."""
import json
from common import *  # noqa: F401,F403
import seed
from turntables import rest_day as R, tracker as T

gm, cid = seed.gm, seed.cid
pl, pl2 = client("pl", create=False), client("pl2", create=False)
hid = lambda n: q("SELECT id FROM characters WHERE name=?", (n,))[0]["id"]
torin, elara = hid("Торин"), hid("Элара")
SP = ["shield", "magic-missile", "fireball", "mage-armor", "misty-step", "web"]


def sheet(chid, **kw):
    d = json.loads(q("SELECT data FROM characters WHERE id=?", (chid,))[0]["data"])
    d.update(kw)
    x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), chid))


def put(chid, **kw):
    s = T.normalize({})
    s.update(kw)
    x("INSERT INTO character_state (character_id, data, updated_at) VALUES (?, ?, '') ON CONFLICT(character_id) DO UPDATE SET data=excluded.data",
      (chid, json.dumps(s, ensure_ascii=False)))


def st(chid):
    return T.normalize(json.loads(q("SELECT data FROM character_state WHERE character_id=?", (chid,))[0]["data"]))


def post(c, url, fetch=False, **data):
    return c.post(url, data={"csrf_token": c.t, **data}, headers={"X-Requested-With": "fetch"} if fetch else {})


def rest(kind, *pc):
    return post(gm, f"/campaign/{cid}/rest", kind=kind, pc=[str(p) for p in pc], night="calm")


def live(c):
    return c.get("/live").get_json()


def days(c):
    return live(c)["rest_days"]


def do(c, day, what, **kw):
    return post(c, day["url"], True, do=what, **kw)


def rows(day):
    """Строка «что вернулось» по названию."""
    return {r.get("n") or r["k"]: r for r in day["back"]}


def todo(day):
    return {t["k"]: t for t in day["todo"]}


def party(c):
    return c.get(f"/campaign/{cid}/party").get_data(as_text=True)


sheet(elara, level=5, abilities_base={"str": 10, "dex": 14, "con": 12, "int": 16, "wis": 12, "cha": 10}, spell_ids=SP + ["fly", "sleep"], prepared_ids=SP)
sheet(torin, level=5)
x("UPDATE campaigns SET world_time=? WHERE id=?", (100 * 1440 + 22 * 60 + 10, cid))
wand = x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, 'Жезл огненных шаров', 'magic', 1, 1, ?, 0, ?)",
         (elara, json.dumps({"charges": 3, "charges_max": 7, "recharge": "1к6+1", "recharge_when": "dawn"}), A.now()))
SECRET = "Проклятие Мастера"
put(elara, hp=12, slots_used={"1": 3, "2": 2, "3": 1}, hd_used=4, exhaustion=2, temp=5, conc={"spell": "Полёт", "rounds": 100}, conditions=[{"key": "poisoned", "rounds": 100}],
    marks=[{"id": 1, "t": SECRET, "eye": "none", "end": "long"}], resources=[{"key": "arcane_recovery", "name": "Магическое восстановление", "max": 1, "cur": 0, "reset": "long"}])
put(torin, hp=18, hd_used=4, resources=[{"key": "second_wind", "name": "Второе дыхание", "max": 1, "cur": 0, "reset": "short"}])

# ---------- что вернулось ----------
rest("long", elara, torin)
e, t = days(pl2), days(pl)
ok(len(e) == 1 and len(t) == 1 and e[0]["name"] == "Элара" and t[0]["name"] == "Торин", "у каждого игрока — окно своего героя")
ok("rest_days" not in live(gm), "у Мастера окна нет: только общая сцена")
e, r = e[0], rows(e[0])
ok((e["from"], e["to"]) == ("22:10", "06:10"), "часы: когда легли и когда встали")
ok(r["hp"] == {"k": "hp", "a": 12, "b": 27, "max": 27}, f"хиты: {r['hp']}")
ok(r["slots"]["s"] == [[1, 4, 3], [2, 3, 2], [3, 2, 1]], "ячейки по кругам: сколько всего и сколько вернулось")
ok(r["Кости хитов"]["s"] == "1 → 3 из 5" and r["Кости хитов"]["d"] == "+2", "кости хитов — половина уровня")
ok(r["Истощение"]["s"] == "2 → 1" and r["Истощение"]["d"] == "−1", "истощение −1")
ok(r["Магическое восстановление"]["d"] == "+1", "умение вернулось")
ok(all(w in r["Закончилось"]["s"] for w in ("Полёт", "Отравленный", "Временные хиты")), f"закончилось: {r['Закончилось']['s']}")
ok(SECRET not in json.dumps(e, ensure_ascii=False), "метка, которую видит один Мастер, в окно не попала")
ok(not t[0]["todo"] and t[0]["left"] == 0 and "Второе дыхание" in rows(t[0]), "воину выбирать нечего — только список")
ok(pl.get(e["url"]).status_code == 403 and do(pl, e, "done").status_code == 403, "чужое окно не открыть")
ok(not q("SELECT 1 FROM toasts WHERE text LIKE '%долгий отдых%'"), "всплывашки с пересказом отдыха нет")

# ---------- на сегодня ----------
w = todo(e)
ok(e["left"] == 2 and w["prep"]["same"] and "и ещё 2" in w["prep"]["s"], f"заклинания на день: {w['prep']['s']}")
ok(w["item"]["f"] == "1к6 + 1" and w["item"]["s"] == "Зарядов 3 из 7", "заряды: формула и сколько есть")
ip = [p for p in live(pl2)["prompts"] if p["key"] == f"ip-{w['item']['id']}"]
ok(ip and ip[0]["quiet"], "отдельное окно зарядов не выскакивает")
post(pl2, w["item"]["url"], True, value="4")
e = days(pl2)[0]
ok(todo(e)["item"]["ok"] and todo(e)["item"]["s"] == "Зарядов 3 → 7 из 7" and e["left"] == 1, "вписали заряды — строка готова")

# ---------- «Сделаю позже» и строка на «Отряде» ----------
do(pl2, e, "later")
ok(not days(pl2), "отложили — само больше не открывается")
h = party(pl2)
ok("Осталось после отдыха" in h and f'data-rest-day="{e["url"]}"' in h and "<small>Заклинания на день</small>" in h, "на «Отряде» — что осталось")
ok("Осталось после отдыха" not in party(pl) and "Осталось после отдыха" not in party(gm), "другому игроку и Мастеру строки нет")
back = do(pl2, e, "open").get_json()["day"]
ok(back["left"] == 1 and len(days(pl2)) == 1, "«Открыть» возвращает окно")
same = do(pl2, back, "same").get_json()["day"]
ok(same["left"] == 0 and todo(same)["prep"]["s"] == "Подготовлено 6 из 8", "«Как вчера» — готово")
ok("Осталось после отдыха" not in party(pl2), "всё сделано — строки нет")
do(pl2, same, "done")
ok(not days(pl2) and do(pl2, same, "open").get_json()["day"] is None, "«В путь» закрывает окно насовсем")

# ---------- сохранили список на странице подготовки без перемен ----------
put(elara, hp=12, slots_used={"1": 1})
rest("long", elara)
ok(todo(days(pl2)[0])["prep"].get("ok") is None, "новое утро — новый список")
pl2.post(f"/character/{elara}/prepare", data={"csrf_token": pl2.t, "spell": SP})
ok(todo(days(pl2)[0])["prep"]["ok"], "сохранили тот же список — готово")
put(elara, hp=12, slots_used={"1": 1})
rest("long", elara)
ok(len(days(pl2)) == 1 and len(q("SELECT id FROM rest_days WHERE character_id=? AND status='open'", (elara,))) == 1, "вчерашнее окно закрылось само")
pl2.post(f"/character/{elara}/prepare", data={"csrf_token": pl2.t, "spell": SP[:5] + ["fly"]})
ok(todo(days(pl2)[0])["prep"]["ok"], "сменили список — готово")

# ---------- отмена отдыха ----------
x("UPDATE rest_days SET status='done'")
put(torin, hp=10)
rest("long", torin)
ok(len(days(pl)) == 1, "окно есть")
post(gm, f"/campaign/{cid}/undo")
ok(not days(pl) and st(torin)["hp"] == 10, "отдых отменили — окна нет")
post(gm, f"/campaign/{cid}/redo")
ok(len(days(pl)) == 1, "вернули отдых — вернулось и окно")

# ---------- 0 хитов ----------
put(torin, hp=0, hd_used=4, death={"s": 3, "f": 0})
rest("long", torin)
t = days(pl)[0]
ok(t["why"][0].startswith("В начале отдыха было 0 хитов") and t["why"][1] == "За ночь вы пришли в себя." and rows(t)["hp"]["b"] == 1, "стабилен с 0 хитов: 1 хит и почему без сил")
ok(rows(t)["Кости хитов"]["d"] == "как было" and not t["todo"], "кости как были, выбирать нечего")
put(torin, hp=0)
rest("long", torin)
ok("при смерти" in days(pl)[0]["why"][1], "не стабилен — всё ещё при смерти")
put(torin)
x("UPDATE rest_days SET status='done'")
rest("long", torin)
ok(not days(pl), "был полон сил, выбирать нечего — окна нет")

# ---------- выбор класса: фаза луны ----------
keep = q("SELECT data FROM characters WHERE id=?", (elara,))[0]["data"]
sheet(elara, **{"class": "sorcerer", "subclass": "lunar", "level": 6, "prepared_ids": [], "spell_ids": [], "choices": {"lunar_phase": ["new"]}})
put(elara, hp=5)
rest("long", elara)
e = days(pl2)[0]
p = todo(e)["pick"]
ok(p["was"] == "new" and p["on"] == "" and [o["n"] for o in p["opts"]] == ["Полнолуние", "Новолуние", "Полумесяц"] and p["note"], "фаза луны: вчерашняя отмечена, но не выбрана")
phase = lambda: json.loads(q("SELECT data FROM characters WHERE id=?", (elara,))[0]["data"])["choices"]["lunar_phase"]
ok(do(pl2, e, "set", row="lunar_phase", v="нет").status_code == 400 and do(pl2, e, "set", row="fighting_style", v="full").status_code == 400, "чужого варианта не записать")
e = do(pl2, e, "set", row="lunar_phase", v="full").get_json()["day"]
ok(phase() == ["full"] and todo(e)["pick"]["on"] == "full" and e["left"] == 0, "выбор записан в лист")
ok(not [r for r in q("SELECT text FROM log_entries WHERE private_to IS NULL ORDER BY id DESC LIMIT 3") if "Полнолуние" in r["text"]], "запись о выборе — только хозяину и Мастеру")
post(gm, f"/campaign/{cid}/undo")          # вне сессии «Отменить» есть только у Мастера
ok(phase() == ["new"] and days(pl2)[0]["left"] == 1, "отменили выбор — снова ждёт")
x("UPDATE characters SET data=? WHERE id=?", (keep, elara))

# ---------- утренний спасбросок от болезни ----------
x("UPDATE rest_days SET status='done'")
put(torin, hp=20)
aff = post(gm, f"/campaign/{cid}/afflictions/infect", True, ill="sewer-plague", how="now", hero=[torin], n="1")
a1 = q("SELECT id FROM afflictions ORDER BY id DESC LIMIT 1")
ok(aff.status_code == 200 and a1, "герой заражён")
post(gm, f"/affliction/{a1[0]['id']}/symptoms", True, feel="Знобит.", fx=["exh"], vis="all")
rest("long", torin)
post(gm, f"/campaign/{cid}/afflictions/day", True, ids=str(a1[0]["id"]))
t = days(pl)[0]
rl = [r for r in live(pl)["rolls"] if r["key"] == todo(t)["roll"]["key"]]
ok(rl and rl[0]["quiet"] and t["left"] == 1 and todo(t)["roll"]["n"] == "Спасбросок", "спасбросок — строкой в списке, без названия болезни")
do(pl, t, "later")
ok(not [r for r in live(pl)["rolls"] if r.get("quiet")], "отложили — просьба Мастера приходит обычным окном")
post(pl, rl[0]["url"], True, die1="15")
t = do(pl, t, "open").get_json()["day"]
ok(todo(t)["roll"]["ok"] and t["left"] == 0, "бросили — готово")

# ---------- привал: ячейки в сцене ----------
x("UPDATE rest_days SET status='done'")
put(elara, hp=12, slots_used={"1": 3, "2": 2, "3": 1})
put(torin, hp=18, resources=[{"key": "second_wind", "name": "Второе дыхание", "max": 1, "cur": 0, "reset": "short"}])
rest("short", elara, torin)
hero = lambda c, i: next(h for h in live(c)["rest"][0]["heroes"] if h["id"] == i)
rec = hero(pl2, elara)["rec"]
ok(rec["limit"] == 3 and rec["slots"] == [[1, 3], [2, 2], [3, 1]], "волшебнику предложены потраченные ячейки")
ok("rec" not in hero(pl, elara) and "rec" not in hero(gm, elara) and hero(pl, torin)["rec"] is None, "чужих ячеек не видно")
send = lambda c, **kw: post(c, rec["url"], True, **{"from": "scene"}, **kw)
ok("не больше 3" in send(pl2, slots="1,3").get_json()["error"] and send(pl, slots="1").status_code == 403, "лишнего не вернуть, чужое не трогать")
ok(send(pl2, slots="1,2").get_json() == {"ok": True, "back": ["ячейка 1 круга", "ячейка 2 круга"]}, "ячейки вернулись")
ok(st(elara)["slots_used"] == {"1": 2, "2": 1, "3": 1} and hero(pl2, elara)["rec"] is None, "раз в день: больше не предлагается")
ok(not send(pl2, slots="1").get_json()["ok"], "второй раз — нет")
post(gm, f"/campaign/{cid}/undo")          # вне сессии «Отменить» есть только у Мастера
ok(hero(pl2, elara)["rec"] and st(elara)["slots_used"]["1"] == 3, "отмена возвращает выбор")
send(pl2, slots="1,1")
rid = live(pl2)["rest"][0]["id"]
post(pl2, f"/rest/{rid}/{elara}", True, action="done", **{"from": "scene"})
post(pl, f"/rest/{rid}/{torin}", True, action="done", **{"from": "scene"})
done = lambda c: {h["name"]: h for h in next(f for f in live(c)["fx"] if f["kind"] == "rest-done" and f["data"]["rid"] == rid)["data"]["heroes"]}
a, b, m = done(pl2), done(pl), done(gm)
ok(a["Элара"]["back"] == ["ячейка 1 круга ×2"] and a["Элара"]["mine"] and "back" not in a["Торин"], "итог привала: своя строка — что вернулось")
ok(b["Торин"]["back"] == ["Второе дыхание"] and "back" not in b["Элара"], "второй игрок видит своё")
ok(not any(k in h for h in m.values() for k in ("back", "o", "mine")) and "o" not in a["Торин"], "Мастеру и чужим — только хиты и кости")

# ---------- мелочи ----------
ok(R.pretty("1к6+1") == "1к6 + 1" and R.pretty("2к4-1") == "2к4 − 1" and R.slots_back([2, 1, 2]) == ["ячейка 1 круга", "ячейка 2 круга ×2"], "формула и список ячеек")

print("ALL OK")
