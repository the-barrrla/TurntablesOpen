"""Одни часы для всех сроков (turntables/clock_effects.py, tracker.pass_time): часы мира, отдых и переход по карте
съедают эффекты КД, состояния, концентрацию и метки; остаток виден временем.
- «Действует сейчас» у Мастера на «Отряде».
- Отсчёт у долгого заклинания без своей механики.
- Конец боя двигает часы мира на длину боя (раунд — 6 с, до минут с округлением).
- Дата мира и время суток на телевизоре.
"""
import json
from common import *  # noqa: F401,F403
import seed  # noqa: F401  (Мастер gm, игроки pl и pl2: Торин — воин-дварф, Элара — волшебница-эльф)
from turntables import marks as M
from turntables import tracker as T
from turntables import world_calendar as C

gm, cid, uid = seed.gm, seed.cid, seed.uid
pl = client("pl", create=False)
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]
TK, EK = f"pc:{torin}", f"pc:{elara}"


def pst(chid):
    return T.normalize(json.loads((q("SELECT data FROM character_state WHERE character_id=?", (chid,)) or [{"data": "{}"}])[0]["data"]))


def put(chid, **kw):
    st = T.normalize({})
    st.update(kw)
    x("INSERT INTO character_state (character_id, data, updated_at) VALUES (?, ?, '') ON CONFLICT(character_id) DO UPDATE SET data=excluded.data",
      (chid, json.dumps(st, ensure_ascii=False)))


def clock(minutes):
    gm.post(f"/campaign/{cid}/time", data={"csrf_token": gm.t, "action": "add", "minutes": str(minutes)})


def log(n=6):
    return " | ".join(r["text"] for r in q("SELECT text FROM log_entries WHERE campaign_id=? ORDER BY id DESC LIMIT ?", (cid, n)))


def ac(chid, key):
    return next((e for e in pst(chid)["ac_effects"] if e["key"] == key), None)


def cast(spell, targets, effect="none", actor=EK, **extra):
    d = {"csrf_token": gm.t, "actor": actor, "type": "spell", "src_sel": f"src-spell={spell}", "desc": spell, "econ": "action",
         "effect": effect, "amount": "", "target": targets if isinstance(targets, list) else [targets]}
    d.update(extra)
    r = gm.post(f"/campaign/{cid}/action", data=d)
    ok(r.status_code == 302, f"{spell}: действие записано ({r.status_code})")


def timer(chid, sp):
    return next((m for m in pst(chid)["marks"] if m["k"] == "spell" and m.get("sp") == sp), None)


# ---------------------------------------------------------------- остаток срока по-человечески
ok([M.left_text(7), M.left_text(10), M.left_text(600), M.left_text(3200), M.left_text(None, 480), M.left_text(29400), M.left_text(None)]
   == ["7 р.", "10 р.", "1 ч", "5 ч 20 мин", "8 ч", "2 дн. 1 ч", ""], "остаток: раунды в бою, дальше минуты, часы, дни")
ok(M.label({"k": "spell", "t": "Подмога", "mins": 480}) == "Подмога (ещё 8 ч)" and M.label({"k": "spell", "t": "Прыжок", "rounds": 10, "mins": 1})
   == "Прыжок (ещё 10 р.)", "метка: остаток в минутах тоже виден, короткий срок — раундами")

# ---------------------------------------------------------------- часы мира съедают сроки
gm.post(f"/campaign/{cid}/time", data={"csrf_token": gm.t, "action": "set", "year": "1024", "month": "2", "day": "14", "time": "10:00"})
wt0 = q("SELECT world_time FROM campaigns WHERE id=?", (cid,))[0]["world_time"]
put(elara, ac_effects=[{"key": "mage-armor", "value": 0, "rounds": 4800, "label": "Доспехи мага", "source": EK}])
put(torin, conditions=[{"key": "frightened", "rounds": 100}], conc={"spell": "Благословение", "rounds": 10, "of": 10},
    marks=[{"id": "m1", "k": "spell", "t": "Псевдожизнь", "mins": 60}, {"id": "m2", "k": "other", "t": "Помеха", "rounds": 30},
           {"id": "m3", "k": "dodge", "t": "Уклоняется", "until": {"who": "cb:1", "when": "start"}},
           {"id": "m4", "k": "spell", "t": "Подмога", "mins": 480}])
x("DELETE FROM toasts")
clock(60)
e, t = pst(elara), pst(torin)
ok(ac(elara, "mage-armor")["rounds"] == 4200, f"+1 ч: «Доспехи мага» короче на 600 раундов — {ac(elara, 'mage-armor')}")
ok(not t["conditions"] and t["conc"] is None, "+1 ч: испуг на 10 минут и «Благословение» (концентрация на минуту) закончились")
ok([m["id"] for m in t["marks"]] == ["m4"] and t["marks"][0]["mins"] == 420, f"+1 ч: метки — часовая, раундовая и «до хода» сняты, «Подмога» — ещё 7 ч: {t['marks']}")
ok("Торин: закончились" in log() and "концентрация снята" in log(), f"в логе — что закончилось: {log()}")
ok(any("Торин" in r["text"] and "закончились" in r["text"] for r in q("SELECT text FROM toasts WHERE user_id=?", (uid["pl"],))),
   "игрок Торина получил уведомление")
clock(5 * 60)
ok(ac(elara, "mage-armor")["rounds"] == 1200, "+5 ч: «Доспехи мага» — ещё 2 часа")
page = gm.get(f"/campaign/{cid}/party").get_data(as_text=True)
ok("mark-ac" in page and "Доспехи мага" in page and ">2 ч<" in page, "в окне героя — плашка «Доспехи мага · 2 ч»")

# ---------------------------------------------------------------- «Действует сейчас» у Мастера (на тех же сроках)
ok("clock-timed" in page and "Действует" in page and "tl-row" in page, "у Мастера рядом с часами — «Действует сейчас»")
with A.app.test_request_context():
    te = A.app.jinja_env.globals["timed_effects"](A.get_campaign(cid))
ok([(r["who"], r["what"], r["left"]) for r in te] == [("Элара", "Доспехи мага", "2 ч"), ("Торин", "Подмога", "2 ч")] or
   [(r["who"], r["what"], r["left"]) for r in te] == [("Торин", "Подмога", "2 ч"), ("Элара", "Доспехи мага", "2 ч")],
   f"«Действует сейчас»: кто, что и сколько осталось — {te}")
ok("clock-timed" not in pl.get(f"/campaign/{cid}/party").get_data(as_text=True), "у игрока «Действует сейчас» нет")

# ---------------------------------------------------------------- часы идут дальше
clock(3 * 60)
ok(ac(elara, "mage-armor") is None and not pst(torin)["marks"], "ещё +3 ч: «Доспехи мага» и «Подмога» кончились")
clock(-60)
ok(pst(elara)["ac_effects"] == [], "часы назад ничего не возвращают и не продлевают")

# ---------------------------------------------------------------- концентрация кончилась — держащееся ею у других тоже
put(elara, conc={"spell": "Щит веры", "rounds": 100, "of": 100})
put(torin, ac_effects=[{"key": "shield-of-faith", "value": 2, "rounds": 0, "label": "Щит веры", "source": EK}],
    marks=[{"id": "b1", "k": "spell", "t": "Благословение (+к4)", "sp": "bless", "conc": {"src": EK, "spell": "Щит веры"}}])
clock(5)
ok(pst(elara)["conc"]["rounds"] == 50 and ac(torin, "shield-of-faith"), "+5 мин: концентрация Элары ещё держится, «Щит веры» на Торине — тоже")
clock(10)
ok(pst(elara)["conc"] is None and ac(torin, "shield-of-faith") is None and not pst(torin)["marks"],
   "+10 мин: концентрация кончилась — «Щит веры» и метка на Торине сняты")
ok("больше не действует" in log(), f"в логе — почему снято: {log()}")

# ---------------------------------------------------------------- отдых: отдыхавшие срок прожили один раз, остальные — по часам
put(elara, ac_effects=[{"key": "mage-armor", "value": 0, "rounds": 1200, "label": "Доспехи мага", "source": EK}])
put(torin, conditions=[{"key": "poisoned", "rounds": 900}], marks=[{"id": "p1", "k": "spell", "t": "Сокрытие разума", "mins": 600}])
gm.post(f"/campaign/{cid}/rest", data={"csrf_token": gm.t, "kind": "short", "pc": [torin]})
ok(pst(torin)["conditions"][0]["rounds"] == 300, f"короткий отдых Торина: отравление короче на час один раз — {pst(torin)['conditions']}")
ok(ac(elara, "mage-armor")["rounds"] == 600, "Элара не отдыхала, но час прошёл и у неё")
for r in q("SELECT id FROM rests WHERE campaign_id=? AND status='open'", (cid,)):
    gm.post(f"/rest/{r['id']}/close", data={"csrf_token": gm.t})
gm.post(f"/campaign/{cid}/rest", data={"csrf_token": gm.t, "kind": "long", "pc": [torin]})
gm.post(f"/rest/{q('SELECT MAX(id) i FROM rests')[0]['i']}/close", data={"csrf_token": gm.t})
t = pst(torin)
ok(not t["conditions"] and [m.get("mins") for m in t["marks"]] == [60], f"короткий и долгий отдых: отравление прошло, «Сокрытие разума» (10 ч) — ещё 1 ч, без двойного счёта: {t['marks']}")
ok(ac(elara, "mage-armor") is None, "у Элары за 8 часов «Доспехи мага» кончились")
gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})
ok(ac(elara, "mage-armor") and ac(elara, "mage-armor")["rounds"] == 600 and [m.get("mins") for m in pst(torin)["marks"]] == [540],
   "«Отменить» долгий отдых: у Элары «Доспехи мага» вернулись, у Торина — срок до отдыха")
gm.post(f"/campaign/{cid}/rest", data={"csrf_token": gm.t, "kind": "long", "pc": [torin]})
ok(ac(elara, "mage-armor") is None and [m.get("mins") for m in pst(torin)["marks"]] == [60], "долгий отдых снова — как в первый раз")

# ---------------------------------------------------------------- НПС и враги в бою
npc = q("SELECT id FROM npcs WHERE campaign_id=? ORDER BY id LIMIT 1", (cid,))[0]["id"]
x("INSERT INTO npc_state (npc_id, data, updated_at) VALUES (?, ?, '') ON CONFLICT(npc_id) DO UPDATE SET data=excluded.data",
  (npc, json.dumps({"conditions": [{"key": "charmed", "rounds": 50}]})))
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin, elara],
                                         "enemies": json.dumps([{"enemy_pick": "Гоблин", "enemy_count": "1", "hp_mode": "std"}])})
gob = q("SELECT id FROM combatants WHERE kind='enemy'")[0]["id"]
x("UPDATE combatants SET state=? WHERE id=?", (json.dumps({"conditions": [{"key": "restrained", "rounds": 30}]}), gob))
clock(10)
ok(not T.normalize(json.loads(q("SELECT data FROM npc_state WHERE npc_id=?", (npc,))[0]["data"]))["conditions"], "НПС: очарование на 5 минут прошло за 10")
ok(not T.normalize(json.loads(q("SELECT state FROM combatants WHERE id=?", (gob,))[0]["state"]))["conditions"], "враг в бою: опутывание прошло")

# ---------------------------------------------------------------- отсчёт у долгого заклинания без своей механики
put(torin)
put(elara)
cast("longstrider", TK)
m = timer(torin, "longstrider")
ok(m and m["rounds"] == 600 and m["mins"] == 60 and M.label(m) == "Скороход (ещё 1 ч)", f"«Скороход» на Торина — метка на час: {m}")
ok("«Скороход» — ещё 1 ч" in log(3), "в логе — сколько продержится")
x("UPDATE characters SET data = json_set(data, '$.spell_ids', json('[\"mage-armor\", \"light\", \"longstrider\"]'),"
  " '$.prepared_ids', json('[\"mage-armor\", \"longstrider\"]')) WHERE id=?", (elara,))     # в листе: «Доспехи мага» применит сайт
cast("mage-armor", EK)
ok(ac(elara, "mage-armor") and not timer(elara, "mage-armor"), "«Доспехи мага» сайт применяет сам — лишней метки нет")
cast("spiritual-weapon", f"en:{gob}", effect="damage", amount="5")
ok(timer(elara, "spiritual-weapon") and not [m for m in json.loads(q("SELECT state FROM combatants WHERE id=?", (gob,))[0]["state"] or "{}").get("marks", [])
                                             if m.get("sp") == "spiritual-weapon"], "урон с длительностью — отсчёт у заклинателя, не на враге")
cast("bless", [TK, EK])
ok(not timer(torin, "bless"), "заклинание с концентрацией — без метки: срок у концентрации")
cast("blindness-deafness", f"en:{gob}", cond="blinded", cond_dur="rounds", cond_rounds="10")
ok(not timer(elara, "blindness-deafness"), "наложено состояние — у него свой срок, метки нет")
cast("light", [])
ok(timer(elara, "light"), "«Свет» без целей — отсчёт у заклинателя")
cast("longstrider", TK)
ok(len([m for m in pst(torin)["marks"] if m.get("sp") == "longstrider"]) == 1, "повтор «Скорохода» обновляет срок, а не копит метки")
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "end"})
clock(30)
ok(M.label(timer(torin, "longstrider")) == "Скороход (ещё 30 мин)", "через полчаса — «ещё 30 мин»")
clock(30)
ok(not timer(torin, "longstrider") and not timer(elara, "light"), "через час «Скороход» и «Свет» кончились")

# ---------------------------------------------------------------- конец боя: его время — в часах мира
def fight(rounds):
    """Бой Торина с гоблином на столько-то раундов; у Торина (в бою), Элары и НПС (вне боя) — отравление на минуту."""
    put(torin, conditions=[{"key": "poisoned", "rounds": 10}])
    put(elara, conditions=[{"key": "poisoned", "rounds": 10}])
    x("UPDATE npc_state SET data=? WHERE npc_id=?", (json.dumps({"conditions": [{"key": "charmed", "rounds": 10}]}), npc))
    gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin],
                                             "enemies": json.dumps([{"enemy_pick": "Гоблин", "enemy_count": "1", "hp_mode": "std"}])})
    x("UPDATE combats SET round=? WHERE campaign_id=?", (rounds, cid))
    before = q("SELECT world_time FROM campaigns WHERE id=?", (cid,))[0]["world_time"]
    gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "end"})
    return q("SELECT world_time FROM campaigns WHERE id=?", (cid,))[0]["world_time"] - before


def npc_conds():
    return T.normalize(json.loads(q("SELECT data FROM npc_state WHERE npc_id=?", (npc,))[0]["data"]))["conditions"]


ok(fight(5) == 1, "бой в 5 раундов (30 с) — часы мира +1 мин")
ok(not pst(elara)["conditions"] and not npc_conds(), "у Элары и НПС вне боя минутное отравление прошло")
ok(pst(torin)["conditions"][0]["rounds"] == 10, "у Торина в бою срок шёл раундами — второй раз не вычитается")
lines = [r["text"] for r in q("SELECT text FROM log_entries WHERE campaign_id=? ORDER BY id DESC LIMIT 4", (cid,))][::-1]
ok(lines[0].endswith("Бой завершён (раундов: 5)") and lines[1].startswith("🕯 Время в мире: +1 минута")
   and any(x.startswith("Элара: закончилось") for x in lines[2:]), f"в логе по порядку: бой завершён, сколько прошло, что закончилось — {lines}")
wt0 = q("SELECT world_time FROM campaigns WHERE id=?", (cid,))[0]["world_time"]
gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})
ok(q("SELECT world_time FROM campaigns WHERE id=?", (cid,))[0]["world_time"] == wt0 - 1 and pst(elara)["conditions"] and npc_conds()
   and q("SELECT id FROM combats WHERE campaign_id=?", (cid,)), "«Отменить» конец боя: часы назад, отравление Элары и НПС вернулось, бой снова идёт")
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "end"})
ok(fight(4) == 0 and pst(elara)["conditions"], "бой в 4 раунда (24 с) — часы не двигаются")
ok(fight(14) == 1 and fight(15) == 2, "14 раундов (1,4 мин) — +1 мин, 15 раундов (1,5 мин) — +2 мин")
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin],
                                         "enemies": json.dumps([{"enemy_pick": "Гоблин", "enemy_count": "1", "hp_mode": "std"}])})
x("UPDATE combats SET round=5 WHERE campaign_id=?", (cid,))
wt0 = q("SELECT world_time FROM campaigns WHERE id=?", (cid,))[0]["world_time"]
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "stop", "end_combat": "1"})
wt1 = q("SELECT world_time FROM campaigns WHERE id=?", (cid,))[0]["world_time"]
ses = q("SELECT world_end, status FROM sessions WHERE campaign_id=? ORDER BY id DESC LIMIT 1", (cid,))[0]
ok(wt1 == wt0 + 1 and ses["status"] == "finished" and ses["world_end"] == wt1 and not q("SELECT id FROM combats WHERE campaign_id=?", (cid,)),
   f"«Завершить сессию» вместе с боем: часы тоже +1 мин, сессия кончилась в это время мира ({wt0} → {wt1}, {dict(ses)})")

# ---------------------------------------------------------------- телевизор: дата мира и время суток
gm.post("/admin", data={"csrf_token": gm.t, "action": "create", "username": "Экран", "password": "secret12", "role": "spectator"})
tv = A.app.test_client()
tv.post("/login", data={"csrf_token": tok(tv.get("/login").get_data(as_text=True)), "username": "Экран", "password": "secret12"})
wt = q("SELECT world_time FROM campaigns WHERE id=?", (cid,))[0]["world_time"]
s = C.split(wt, C.load(None))
html = tv.get("/tv/frame").get_json()["html"]
ok("tv-world" in html and f'data-sky="{s["part"]["key"]}"' in html and C.time_text(wt) in html, f"телевизор: часы мира и время суток ({s['part']['key']})")
page = tv.get("/tv").get_data(as_text=True)
ok('id="tv-sky"' in page and "ts-night" in page, "телевизор: слой неба за содержимым")
gm.post(f"/campaign/{cid}/time", data={"csrf_token": gm.t, "action": "clear"})
ok("tv-world" not in tv.get("/tv/frame").get_json()["html"], "без календаря часов мира на телевизоре нет")

# ---------------------------------------------------------------- конец
print("ALL OK")
