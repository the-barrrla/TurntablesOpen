"""Раздел 23: «Кто заметил» и ловушки без поля (1.14), групповые проверки (1.38), блок «Тело» (1.39), отношения НПС (1.24)."""
import json

from common import *
import seed  # noqa: F401

from turntables import explore_plus as EX

ok(EX.attitude_from_text("Недружелюбно") == "hostile" and EX.attitude_from_text("Доверительно") == "friendly"
   and EX.attitude_from_text("Нейтрально") == "indifferent" and EX.attitude_from_text("") == "", "старое поле «Отношение к отряду» → ступень")
vs = EX.parse_vs("Гоблин ×2, Часовой 14; Дракон", lambda n: {"Гоблин": 9}.get(n))
ok(vs == [{"name": "Гоблин 1", "pp": 9}, {"name": "Гоблин 2", "pp": 9}, {"name": "Часовой", "pp": 14}],
   "«Гоблин ×2, Часовой 14» — из бестиария и с числом; неизвестный пропущен")
ok(EX.group_result([True, True, False, False])["success"] and not EX.group_result([True, False, False])["success"]
   and not EX.group_result([True, True, None])["success"], "групповая: хотя бы половина справилась и все бросили")

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
with A.app.test_request_context():
    calc = {ch["id"]: ch["calc"] for ch in A.load_characters("c.id IN (?, ?)", (torin, elara))}
pp = {k: int(v["passive"]) for k, v in calc.items()}
last_log = lambda: q("SELECT text FROM log_entries ORDER BY id DESC")[0]["text"]

# «Тело» в листе
nums = {n: (v, e) for n, v, e in EX.body_numbers(calc[torin], calc[torin]["feat_ids"])}
st = next(a_["score"] for a_ in calc[torin]["abilities"] if a_["id"] == "str")
ok(nums["Прыжок в длину"][0] == f"{st} фт. с разбега, {st // 2} фт. с места" and nums["Грузоподъёмность"][0] == f"{st * 15} фнт.",
   "прыжок в длину = Сила, грузоподъёмность = Сила × 15")
ok("Атлет" in json.dumps(EX.body_numbers(calc[torin], ["athlete"]), ensure_ascii=False), "с «Атлетом» — разбег 5 фт.")
ok(nums["Падение"][0].startswith("1к6 за каждые 10 фт.") and nums["Прыжок в длину"][1]["n"], "падение и подсказка про «Прыжок»")
page = pl.get(f"/character/{torin}").get_data(as_text=True)
ok("Тело" in page and "Задержка дыхания" in page and "Откуда" not in page.split('id="body"')[0][-10:], "в листе — блок «Тело»")

# «Скрытое в сцене»
dc = min(pp.values()) + 1     # один заметит, другой нет (если пассивное Восприятие у них разное)
gm.post(f"/campaign/{cid}/secret", data={"csrf_token": gm.t, "action": "add", "kind": "trap", "title": "Плита у алтаря", "dc": str(dc),
                                          "text": "Плитка чуть выше соседних.", "disarm": "15", "ab": "dex", "save_dc": "13", "dmg": "2к10",
                                          "dt": "колющий", "half": "1"})
sid = q("SELECT id FROM scene_secrets ORDER BY id DESC")[0]["id"]
party = gm.get(f"/campaign/{cid}/party").get_data(as_text=True)
seen = [n for k, n in ((torin, "Торин"), (elara, "Элара")) if pp[k] >= dc]
ok("Скрытое в сцене" in party and "Плита у алтаря" in party and "Заметили:" in party, "у Мастера на «Отряде» — скрытое и кто заметил")
ok(all(f"<b>{n}</b> ({pp[k]})" in party for k, n in ((torin, "Торин"), (elara, "Элара")) if pp[k] >= dc), "заметившие — с пассивным Восприятием")
ok("Скрытое в сцене" not in pl.get(f"/campaign/{cid}/party").get_data(as_text=True), "игроки скрытого не видят")
gm.post(f"/campaign/{cid}/secret", data={"csrf_token": gm.t, "action": "add", "kind": "cache", "title": "Тайник", "dc": "1", "fast": "1", "text": "Под половицей — мешочек."})
cache = q("SELECT id FROM scene_secrets ORDER BY id DESC")[0]["id"]
gm.post(f"/campaign/{cid}/secret", data={"csrf_token": gm.t, "action": "tell", "id": str(cache)})
to = {r["user_id"] for r in q("SELECT t.user_id FROM gm_message_to t JOIN gm_messages m ON m.id = t.message_id WHERE m.batch = ?", (f"secret-{cache}",))}
owners = {r["owner_id"] for r in q("SELECT owner_id FROM characters WHERE id IN (?, ?)", (torin, elara))}
ok(to == owners and json.loads(q("SELECT data FROM scene_secrets WHERE id=?", (cache,))[0]["data"])["told"], "«Сообщить заметившим» — тайное послание им")
msg = pl.get("/live").get_json()["message"]
ok(msg and "Под половицей" in json.dumps(msg, ensure_ascii=False), "у игрока — окно тайного послания")
gm.post(f"/campaign/{cid}/secret", data={"csrf_token": gm.t, "action": "trigger", "id": str(sid), "pc": [str(torin)], "amount": "11"})
gs = q("SELECT * FROM group_saves ORDER BY id DESC")[0]
gd = json.loads(gs["data"])
ok("Ловушка: Плита у алтаря" in gs["data"] and f"pc:{torin}" in gs["data"] and f"pc:{elara}" not in gs["data"], "«Сработала» — спасбросок для отмеченных")
ok("13" in gs["data"] and "колющ" in gs["data"], "Сл 13 и колющий урон ловушки")
ok(any(p["type"] == "gsave" for p in pl.get("/live").get_json()["prompts"]), "у игрока — окно спасброска от ловушки")
gm.post(f"/campaign/{cid}/secret", data={"csrf_token": gm.t, "action": "disarm", "id": str(sid), "hero": str(torin)})
rq = q("SELECT * FROM roll_requests ORDER BY id DESC")[0]
rt = q("SELECT * FROM roll_request_to WHERE request_id=?", (rq["id"],))
bonus, how = EX.disarm_bonus(calc[torin])
ok(rq["dc"] == 15 and "Обезвредить «Плита у алтаря»" in rq["note"] and [r["character_id"] for r in rt] == [torin] and rt[0]["bonus"] == bonus,
   f"«Обезвредить» — проверка Ловкости Сл 15 у Торина ({how})")
ok(EX.disarm_bonus({"abilities": [{"id": "dex", "score": 16}], "prof": 2, "proficiencies": {"owned": {"tool:thieves-tools": ["Плут"]}},
                    "tool_expertise": [{"id": "tool:thieves-tools"}]})[0] == 7, "плут с компетентностью: 3 + 2 × 2")
ok(any(r["key"] == f"roll-{rq['id']}-{torin}" for r in pl.get("/live").get_json()["rolls"]), "у игрока — окно проверки")
gm.post(f"/campaign/{cid}/secret", data={"csrf_token": gm.t, "action": "close", "id": str(sid)})
ok(q("SELECT status FROM scene_secrets WHERE id=?", (sid,))[0]["status"] == "closed", "«убрать» — закрыто")
r = gm.post(f"/campaign/{cid}/secret", data={"csrf_token": gm.t, "action": "add", "kind": "door", "dc": ""}, follow_redirects=True)
ok("Укажите Сл обнаружения" in r.get_data(as_text=True), "без Сл — отказ")
ok(pl.post(f"/campaign/{cid}/secret", data={"csrf_token": pl.t, "action": "add", "kind": "door", "dc": "10"}).status_code in (302, 403)
   and q("SELECT COUNT(*) n FROM scene_secrets")[0]["n"] == 2, "игрок скрытое не добавляет")

# групповая проверка
panel = gm.get(f"/campaign/{cid}/rolls?panel=1").get_data(as_text=True)
ok("Групповая проверка" in panel and "Скрытность отряда против" in panel, "в «Броске» — «Групповая» и «Скрытность отряда против…»")
gm.post(f"/campaign/{cid}/rolls", data={"csrf_token": gm.t, "hero": [torin, elara], "check": "skill:athletics", "dc:skill:athletics": "5", "group": "1"})
rid = q("SELECT id FROM roll_requests ORDER BY id DESC")[0]["id"]
ok(q("SELECT grp FROM roll_requests WHERE id=?", (rid,))[0]["grp"] == 1, "просьба отмечена групповой")
pl.post(f"/roll/{rid}/{torin}", data={"csrf_token": pl.t, "die1": "15", "mode": ""})
live = gm.get(f"/campaign/{cid}/rolls?part=live").get_data(as_text=True)
ok("ответили 1 из 2" in live, "пока ответили не все — «ответили 1 из 2»")
pl2.post(f"/roll/{rid}/{elara}", data={"csrf_token": pl2.t, "die1": "1", "mode": ""})
live = gm.get(f"/campaign/{cid}/rolls?part=live").get_data(as_text=True)
b = {r["character_id"]: r["bonus"] for r in q("SELECT * FROM roll_request_to WHERE request_id=?", (rid,))}
okn = int(15 + b[torin] >= 5) + int(1 + b[elara] >= 5)
ok(f"Успех: справились {okn} из 2" in live, f"групповая: «Успех: справились {okn} из 2»")

# «Скрытность отряда против…» — кто замечен, итог во «Внезапность»
gm.post(f"/campaign/{cid}/rolls", data={"csrf_token": gm.t, "hero": [torin, elara], "check": "skill:stealth", "vs_names": "Гоблин ×2, Часовой 30"})
rid = q("SELECT id FROM roll_requests ORDER BY id DESC")[0]["id"]
meta = json.loads(q("SELECT meta FROM roll_requests WHERE id=?", (rid,))[0]["meta"])
ok([v["name"] for v in meta["vs"]] == ["Гоблин 1", "Гоблин 2", "Часовой"] and meta["vs"][2]["pp"] == 30, "враги для сравнения записаны")
pl.post(f"/roll/{rid}/{torin}", data={"csrf_token": pl.t, "die1": "2", "mode": ""})
live = gm.get(f"/campaign/{cid}/rolls?part=live").get_data(as_text=True)
ok("Замечены: Торин (замечен: " in live and "Часовой" in live.split("Замечены: Торин")[1][:120], "Торин замечен Часовым")
pl2.post(f"/roll/{rid}/{elara}", data={"csrf_token": pl2.t, "die1": "20", "mode": ""})
b = {r["character_id"]: r["bonus"] for r in q("SELECT * FROM roll_request_to WHERE request_id=?", (rid,))}
low = min(2 + b[torin], 20 + b[elara])
live = gm.get(f"/campaign/{cid}/rolls?part=live").get_data(as_text=True)
ok(f"наименьший итог {low}" in live, f"наименьший итог {low} — во «Внезапность»")
ok(f'name="party_stealth" inputmode="numeric" placeholder="наименьший итог" value="{low}"' in gm.get(f"/campaign/{cid}/party").get_data(as_text=True),
   "в окне «Начать бой» Скрытность отряда уже вписана")

# отношения НПС
npc = x("INSERT INTO npcs (campaign_id, name, data, revealed, listed, in_scene, created_at, updated_at) VALUES (?, 'Трактирщик', ?, '[\"name\"]', 1, 1, ?, ?)",
        (cid, json.dumps({"attitude": "Нейтрально"}, ensure_ascii=False), A.now(), A.now()))
view = gm.get(f"/npc/{npc}").get_data(as_text=True)
ok("Отношение к героям" in view and "Всему отряду" in view and "Безразличен" in view, "в карточке НПС — отношение (из старого поля — безразличен)")
ok("Отношение к героям" not in pl.get(f"/npc/{npc}").get_data(as_text=True), "игрок блок отношений не видит")
gm.post(f"/npc/{npc}/attitude", data={"csrf_token": gm.t, "who": "all", "to": "friendly", "why": "спасли его дочь"})
gm.post(f"/npc/{npc}/attitude", data={"csrf_token": gm.t, "who": str(torin), "to": "hostile", "why": "Торин разбил бочку"})
nd = json.loads(q("SELECT data FROM npcs WHERE id=?", (npc,))[0]["data"])
ok(nd["attitudes"] == {"all": "friendly", str(torin): "hostile"} and nd["attitude"] == "Дружелюбно", "к отряду — дружелюбен, к Торину — враждебен")
ok([e["why"] for e in nd["attitude_log"]] == ["спасли его дочь", "Торин разбил бочку"] and nd["attitude_log"][0]["session"] == 1
   and nd["attitude_log"][0]["from"] == "", "история с причиной и номером сессии")
ok("Трактирщик: отношение к Торин — враждебен (Торин разбил бочку)" in last_log(), "изменение — в логе Мастера")
view = gm.get(f"/npc/{npc}").get_data(as_text=True)
ok("История изменений (2)" in view and "(как к отряду)" in view, "в карточке — история; у Элары — «как к отряду»")
ok(gm.post(f"/npc/{npc}/attitude", data={"csrf_token": gm.t, "who": "all", "to": "злой"}).status_code == 400, "неизвестная ступень — отказ")
panel = gm.get(f"/campaign/{cid}/rolls?panel=1").get_data(as_text=True)
ok("Сл просьб у НПС в сцене" in panel and "Трактирщик" in panel and "Торин: враждебен" in panel, "в «Броске» — Сл просьб у НПС в сцене")
ok("небольшой риск или жертва — <b>Сл 10</b>" in panel, "дружелюбен: небольшой риск — Сл 10")
print("ALL OK")
