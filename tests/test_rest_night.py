"""Долгий отдых (turntables/rest_night.py): спокойный кончается сразу и отменяется одним нажатием; прерванный — стычка
(силы, часы и сцена — по «Завершить отдых») или отдых сорван; «Кто на страже» видит один Мастер; отмена на каждом шаге; заряды на рассвете — раз за ночь."""
import json
from common import *  # noqa: F401,F403
import seed
from turntables import tracker as T

gm, cid = seed.gm, seed.cid
pl, pl2 = client("pl", create=False), client("pl2", create=False)
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]
scout = q("SELECT id FROM npcs WHERE name='Гоблин-проводник'")[0]["id"]
x("UPDATE npcs SET companion = 1 WHERE id = ?", (scout,))
EVENING = 100 * 1440 + 20 * 60              # 20:00: восемь часов отдыха кончатся в 04:00, до рассвета


def post(url, **data):
    return gm.post(url, data={"csrf_token": gm.t, **data})


def rest(kind="long", pc=(torin, elara), night="fight", hours="0", **data):
    """По умолчанию — отдых со стычкой в самом начале: он остаётся идти, ничего ещё не случилось."""
    return post(f"/campaign/{cid}/rest", kind=kind, pc=[str(p) for p in pc], night=night, hours=hours, **data)


def night():
    r = q("SELECT * FROM rests WHERE campaign_id = ? AND kind = 'long' ORDER BY id DESC LIMIT 1", (cid,))
    return r[0] if r else None


def stop(how, hours, **data):
    return post(f"/rest/{night()['id']}/stop", how=how, hours=hours, **data)


def finish():
    return post(f"/rest/{night()['id']}/close")


def undo():
    return post(f"/campaign/{cid}/undo")


def st(chid):
    return T.normalize(json.loads((q("SELECT data FROM character_state WHERE character_id=?", (chid,)) or [{"data": "{}"}])[0]["data"]))


def put(chid, **kw):
    s = T.normalize({})
    s.update(kw)
    x("INSERT INTO character_state (character_id, data, updated_at) VALUES (?, ?, '') ON CONFLICT(character_id) DO UPDATE SET data=excluded.data",
      (chid, json.dumps(s, ensure_ascii=False)))


def clock():
    return q("SELECT world_time FROM campaigns WHERE id = ?", (cid,))[0]["world_time"]


def scenes(c=None):
    return [e["kind"] for e in (c or pl).get("/live").get_json()["fx"]]


def page(c, url=None):
    return c.get(url or f"/campaign/{cid}/party").get_data(as_text=True)


post(f"/campaign/{cid}/session/live", action="start", number="1")
x("UPDATE campaigns SET world_time = ?, log_public = 1 WHERE id = ?", (EVENING, cid))       # лог открыт игрокам: стража не должна попасть и туда
put(torin, hp=5, hd_used=2)
put(elara, hp=3, slots_used={"1": 2})

# ---------------------------------------------------------------- спокойный отдых: одно нажатие, одна отмена
ok("Как пройдёт отдых" in page(gm) and "Как пройдёт отдых" not in page(pl), "выбор «Как пройдёт отдых» — в окне у Мастера, у игрока его нет")
rest(night="calm", watch=[f"pc:{torin}"])
ok(night()["status"] == "closed" and st(torin)["hp"] is None and st(elara)["slots_used"] == {} and clock() == EVENING + 480, "спокойно: силы и часы — сразу")
ok(scenes().count("long-rest") == 1 and "Идёт долгий отдых" not in page(gm) + page(pl), "сцена показана, плашки нет ни у кого")
ok(len(q("SELECT 1 FROM log_entries WHERE kind = 'rest'")) == 1, "в логе одна запись")
undo()
ok(night() is None and st(torin)["hp"] == 5 and st(elara)["slots_used"] == {"1": 2} and clock() == EVENING, "одна отмена возвращает всё")
post(f"/campaign/{cid}/redo")
ok(night()["status"] == "closed" and st(torin)["hp"] is None and clock() == EVENING + 480, "повтор")
undo()
gm.post(f"/campaign/{cid}/rest", data={"csrf_token": gm.t, "kind": "long", "pc": [str(torin)]})
ok(night()["status"] == "closed", "выбора в запросе нет — отдых спокойный")
undo()
x("DELETE FROM fx_events")

# ---------------------------------------------------------------- прерван с самого начала
rest(night="over", hours="4")
ok(night()["status"] == "broken" and st(torin)["hp"] == 5 and clock() == EVENING + 240 and "rest-broken" in scenes(), "сорван: часы ушли, силы прежние, сцена «Отдых прерван»")
undo()
ok(night() is None and clock() == EVENING, "отмена — одним нажатием")
r = rest(hours="2,5", watch=[f"pc:{torin}"])
ok("enemies" in r.headers["Location"] and night()["status"] == "open" and clock() == EVENING + 150 and st(torin)["hp"] == 5
   and json.loads(night()["data"])["watch"] == [f"pc:{torin}"], "стычка: часы дошли до неё, открывается начало боя, отдых идёт")
undo()
ok(night() is None and clock() == EVENING, "и стычка отменяется одним нажатием")
for bad in ({"hours": "много"}, {"hours": ""}, {"night": "бред"}):
    rest(**bad)
ok(night() is None and clock() == EVENING, "не число или чужое слово — отдых не начат")
x("DELETE FROM fx_events")

# ---------------------------------------------------------------- начать: ничего ещё не случилось
ok('name="watch"' in page(gm) and f'value="npc:{scout}"' in page(gm), "в окне отдыха можно отметить стражу: герои и НПС отряда")
rest(watch=[f"pc:{torin}", f"npc:{scout}", "pc:99999"])
ok(night()["status"] == "open" and json.loads(night()["data"])["watch"] == [f"pc:{torin}", f"npc:{scout}"], "отдых начат, стража отмечена, чужой ключ отброшен")
ok(st(torin)["hp"] == 5 and st(elara)["slots_used"] == {"1": 2} and clock() == EVENING, "начали: хиты, ячейки и часы прежние")
ok("long-rest" not in scenes(), "сцены «Долгий отдых» ещё нет")
ok("Завершить отдых" in page(gm) and "Отдых прерван…" in page(gm) and "На страже: Торин, Гоблин-проводник" in page(gm), "после перезагрузки у Мастера плашка с обеими кнопками и стражей")
ok("Идёт долгий отдых" in page(pl), "игрок видит, что отдых идёт")


def leaks():
    out = []
    for who, c in (("Торин", pl), ("Элара", pl2)):
        for url in (f"/campaign/{cid}/party", f"/campaign/{cid}/log", f"/character/{torin}", f"/campaign/{cid}/combat"):
            if any(w in page(c, url).lower() for w in ("на страже", 'name="watch"', "спали:", "night-dialog", "night-hint")):
                out.append((who, url))
        if "страж" in json.dumps(c.get("/live").get_json(), ensure_ascii=False).lower():
            out.append((who, "/live"))
    return out


ok(not leaks(), f"стража не видна игрокам: {leaks()}")
ok(pl.post(f"/rest/{night()['id']}/stop", data={"csrf_token": pl.t, "how": "over", "hours": "1"}).status_code in (302, 403) and night()["status"] == "open",
   "игрок прервать отдых не может")
rest()
rest("short")
ok(len(q("SELECT 1 FROM rests")) == 1, "второй отдых поверх идущего не начать")

# ---------------------------------------------------------------- стычка: часы идут, отдых продолжается
r = stop("fight", "3", watch=[f"pc:{elara}"])
ok("enemies" in r.headers["Location"], "«Начать бой» ведёт сразу в окно боя")
ok(clock() == EVENING + 180 and night()["status"] == "open" and st(torin)["hp"] == 5, "стычка: прошло 3 часа, силы не вернулись, отдых идёт")
ok("На страже: Элара. Спали: Торин, Гоблин-проводник" in " ".join(page(gm).split()), "в окне начала боя Мастер видит, кто не спал")
post(f"/campaign/{cid}/combat", action="start", pc=[torin, elara], enemies=json.dumps([{"enemy_pick": "Гоблин", "enemy_count": "1", "hp_mode": "std"}]))
ok("Бой посреди отдыха" in page(gm) and "Идёт бой, отдых продолжится после него" in page(gm), "в самом бою подсказка остаётся")
ok(not leaks(), f"и в бою стража не видна игрокам: {leaks()}")
x("UPDATE combats SET round = 20 WHERE campaign_id = ?", (cid,))
post(f"/campaign/{cid}/combat", action="end")
ok(clock() == EVENING + 182 and night()["status"] == "open" and "Идёт долгий отдых" in page(gm), "бой кончился: отдых вернулся, часы ушли на длину боя")
stop("quiet", "1")
ok(json.loads(night()["data"])["passed"] == 180 and clock() == EVENING + 182, "меньше уже прошедшего вписать нельзя")
finish()
ok(clock() == EVENING + 8 * 60 + 2, f"завершён: 8 часов отдыха и 2 минуты боя — {clock() - EVENING}")
ok(st(torin)["hp"] is None and st(torin)["hd_used"] == 1 and st(elara)["slots_used"] == {}, "вот теперь силы вернулись")
ok(scenes().count("long-rest") == 1 and q("SELECT 1 FROM log_entries WHERE text LIKE '🌙 Долгий отдых: Торин, Элара%'"), "сцена и запись — при завершении")
finish()
ok(clock() == EVENING + 8 * 60 + 2 and scenes().count("long-rest") == 1, "второе нажатие «Завершить» ничего не меняет")

# ---------------------------------------------------------------- отмена на каждом шаге
undo()
ok(night()["status"] == "open" and st(torin)["hp"] == 5 and st(elara)["slots_used"] == {"1": 2} and clock() == EVENING + 182, "отмена завершения: отдых снова идёт, силы и часы прежние")
post(f"/campaign/{cid}/redo")
ok(night()["status"] == "closed" and st(torin)["hp"] is None and clock() == EVENING + 8 * 60 + 2, "повтор завершения")
x("UPDATE campaigns SET world_time = ? WHERE id = ?", (EVENING, cid))
put(torin, hp=5)
rest()
rid = night()["id"]
stop("quiet", "2,5")
ok(clock() == EVENING + 150, "часы вписываются и дробью")
undo()
ok(clock() == EVENING and json.loads(night()["data"])["passed"] == 0 and night()["id"] == rid, "отмена стычки: часы и отдых — как были")
undo()
ok(night()["id"] != rid and "Идёт долгий отдых" not in page(gm), "отмена начала: отдыха нет")

# ---------------------------------------------------------------- отдых сорван
rest(watch=[f"pc:{torin}"])
stop("over", "4", watch=[f"pc:{torin}"])
ok(night()["status"] == "broken" and clock() == EVENING + 240 and st(torin)["hp"] == 5, "сорван: часы ушли, никто ничего не восстановил")
ok("rest-broken" in scenes() and "Отдых прерван" in page(pl), "игроки видят «Отдых прерван»")
ok("Идёт долгий отдых" not in page(gm) and not leaks(), "плашки больше нет, стража не видна")
undo()
ok(night()["status"] == "open" and clock() == EVENING, "отмена: отдых снова идёт")
ok(stop("over", "много").status_code == 302 and night()["status"] == "open", "не число — ничего не случилось")
stop("over", "0")

# ---------------------------------------------------------------- 0 хитов в начале и без календаря
x("UPDATE campaigns SET world_time = NULL WHERE id = ?", (cid,))
put(torin, hp=0, death={"s": 3, "f": 0})
put(elara, hp=3, conditions=[{"key": "poisoned", "rounds": 600}, {"key": "charmed", "rounds": 3000}])
rest()
ok("силы не вернутся: Торин" in page(gm), "Мастер предупреждён: Торин начал отдых с 0 хитов")
s = st(torin); s["hp"], s["death"] = 4, {"s": 0, "f": 0}
put(torin, **s)
stop("quiet", "2")
ok([(c["key"], c["rounds"]) for c in st(elara)["conditions"]] == [("charmed", 1800)] and clock() is None, "без календаря сроки у отдыхающих идут")
finish()
ok(st(torin)["hp"] == 4 and st(elara)["hp"] is None and not st(elara)["conditions"], "начал с 0 хитов — отдых сил не дал, остальные восстановились")

# ---------------------------------------------------------------- заряды на рассвете — один раз за ночь, отмена убирает окна
x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, data, created_at) VALUES ('pc', ?, 'Жезл молний', 'magic', 1, ?, '')",
  (torin, json.dumps({"charges": 1, "charges_max": 7, "recharge": "1к6+1", "recharge_when": "dawn"}, ensure_ascii=False)))
prompts = lambda: len(q("SELECT 1 FROM item_prompts WHERE status = 'open'"))  # noqa: E731
x("UPDATE campaigns SET world_time = ? WHERE id = ?", (EVENING + 300, cid))          # 01:00
rest()
ok(prompts() == 0, "начали отдых — заряды ещё не вернулись")
stop("quiet", "6")                                                                     # 07:00
ok(prompts() == 1, "рассвет застал отряд посреди отдыха — окно зарядов")
finish()
ok(prompts() == 1, "за ту же ночь второй раз заряды не возвращаются")
undo()
undo()
ok(prompts() == 0, "отмена убирает и окно зарядов")
finish()
ok(prompts() == 1, "рассвело, когда отряд досыпал, — одно окно")
x("DELETE FROM item_prompts")
x("UPDATE campaigns SET world_time = ? WHERE id = ?", (EVENING, cid))                  # 20:00 → 04:00
rest()
finish()
ok(clock() == EVENING + 480 and prompts() == 0, "отдых кончился до рассвета — заряды «на рассвете» ещё не вернулись")
post(f"/campaign/{cid}/time", action="add", minutes="180")                             # 07:00
ok(prompts() == 1, "рассвет наступил по часам — вот теперь окно")
x("DELETE FROM item_prompts")
x("UPDATE campaigns SET world_time = NULL WHERE id = ?", (cid,))
rest()
finish()
ok(prompts() == 1, "без календаря рассвет — утро после отдыха")

# ---------------------------------------------------------------- «раз в день»: отметки снимает рассвет, у клинка Ахерона — сумерки
marked = [x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, data, created_at) VALUES ('pc', ?, 'Вещь', 'weapon', 1, ?, '')", (torin, json.dumps(d)))
          for d in ({"mid": "staff-of-thunder-and-lightning", "used": ["thunder"]}, {"mid": "acheron-blade", "used": ["dread"]})]
used = lambda: [json.loads(q("SELECT data FROM items WHERE id = ?", (i,))[0]["data"])["used"] for i in marked]  # noqa: E731
rest()
finish()
ok(used() == [[], []], "без календаря утро возвращает всё")
undo()
ok(used() == [["thunder"], ["dread"]], "отмена отдыха возвращает и отметки")
x("UPDATE campaigns SET world_time = ? WHERE id = ?", (EVENING - 180, cid))            # 17:00 → 01:00
finish()
ok(clock() == EVENING + 300 and used() == [["thunder"], []], "за отдых прошли сумерки, рассвета не было")

print("ALL OK")
