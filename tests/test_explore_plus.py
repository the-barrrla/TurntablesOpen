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
to = {r["user_id"] for r in q("SELECT t.user_id FROM gm_message_to t JOIN gm_messages m ON m.id = t.message_id WHERE m.batch = ?", (f"secret-{cache}",))}
owners = {r["owner_id"] for r in q("SELECT owner_id FROM characters WHERE id IN (?, ?)", (torin, elara))}
ok(to == owners and json.loads(q("SELECT data FROM scene_secrets WHERE id=?", (cache,))[0]["data"])["told"], "текст сразу ушёл заметившим тайным посланием — без кнопки")
msg = pl.get("/live").get_json()["message"]
ok(msg and "Под половицей" in json.dumps(msg, ensure_ascii=False), "у игрока — окно тайного послания")
n_msg = len(q("SELECT id FROM gm_messages"))
r = gm.post(f"/campaign/{cid}/secret", data={"csrf_token": gm.t, "action": "tell", "id": str(cache)}, follow_redirects=True)
ok("Новых заметивших нет" in r.get_data(as_text=True) and len(q("SELECT id FROM gm_messages")) == n_msg, "повторно тем же не шлём")
ok('value="tell"' not in gm.get(f"/campaign/{cid}/party").get_data(as_text=True).split(f'name="id" value="{cache}"')[1].split("</form>")[0],
   "кнопки «Сообщить заметившим» нет, когда все заметившие уже знают")
# тайное не утекает: незаметившим игрокам и на ТВ текста нет
from vtt_util import tv_client, text_of  # noqa: E402
tv = tv_client(gm, "tvsecret")
hi_k = max(pp, key=pp.get)
lo_k = min(pp, key=pp.get)
gm.post(f"/campaign/{cid}/secret", data={"csrf_token": gm.t, "action": "add", "kind": "door", "title": "Дверь за гобеленом", "dc": str(pp[hi_k]),
                                          "text": "Сквозняк из-за гобелена."})
door = q("SELECT id FROM scene_secrets ORDER BY id DESC")[0]["id"]
to = {r["user_id"] for r in q("SELECT t.user_id FROM gm_message_to t JOIN gm_messages m ON m.id = t.message_id WHERE m.batch = ?", (f"secret-{door}",))}
hi_owner = q("SELECT owner_id FROM characters WHERE id=?", (hi_k,))[0]["owner_id"]
ok(hi_owner in to, "заметивший герой получил текст двери")
cl = {torin: pl, elara: pl2}
if pp[hi_k] != pp[lo_k]:
    ok(q("SELECT owner_id FROM characters WHERE id=?", (lo_k,))[0]["owner_id"] not in to
       and "Сквозняк" not in text_of(cl[lo_k].get("/live")), "не заметивший текста не получил")
ok("Сквозняк" not in text_of(tv.get("/live")) and "Сквозняк" not in tv.get("/tv").get_data(as_text=True), "на ТВ тайного текста нет")
ok("Сквозняк" in gm.get(f"/campaign/{cid}/party").get_data(as_text=True), "у Мастера текст есть (проверка не пустая)")
gm.post(f"/campaign/{cid}/secret", data={"csrf_token": gm.t, "action": "add", "kind": "other", "title": "Никто", "dc": "40", "text": "Невидимая метка."})
nobody = q("SELECT id FROM scene_secrets ORDER BY id DESC")[0]["id"]
ok(not q("SELECT id FROM gm_messages WHERE batch=?", (f"secret-{nobody}",)), "никто не заметил — посланий нет")
gm.post(f"/campaign/{cid}/secret", data={"csrf_token": gm.t, "action": "close", "id": str(door)})
gm.post(f"/campaign/{cid}/secret", data={"csrf_token": gm.t, "action": "close", "id": str(nobody)})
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

# ловушка без спасброска, Анализ, вторая строка урона, глубина ямы, состояние, опасность без Сл
TR = EX.TR
SEC = lambda **kw: gm.post(f"/campaign/{cid}/secret", data=dict({"csrf_token": gm.t}, **kw))
last = lambda: q("SELECT * FROM scene_secrets ORDER BY id DESC")[0]
gsave = lambda: json.loads(q("SELECT data FROM group_saves ORDER BY id DESC")[0]["data"])
row_of = lambda html, i: html.split(f'name="id" value="{i}"')[1].split("</form>")[0]
SEC(action="add", kind="trap", title="Яма с шипами", dc="15", find="inv", ab="none", dmg="2к10", dt="колющий", depth="25", cond="prone", note="Крышка проваливается под весом.")
pit = last()
pd = json.loads(pit["data"])
P = gm.get(f"/campaign/{cid}/party").get_data(as_text=True)
ok(pd["find"] == "inv" and pd["ab"] == "none" and "без спасброска, 2к10 колющего + 2к6 дробящего; состояние: сбитый с ног" in P, "яма: без спасброска, урон падения посчитан по глубине")
ok(all(f"({calc[k]['passive_investigation']})" in P.split("Яма с шипами")[1].split("secret-acts")[0] for k in (torin, elara)), "«Анализ»: сверяется пассивный Анализ, а не Восприятие")
ok('name="amount"' in row_of(P, pit["id"]) and 'name="amount2"' in row_of(P, pit["id"]) and "Крышка проваливается" in P, "у «Сработала» — поле на каждую строку урона; «Что происходит» видит Мастер")
SEC(action="trigger", id=str(pit["id"]), pc=[str(torin)], amount="8", amount2="5")
gd = gsave()
ok(gd["nosave"] and gd["rows"][0]["ok"] is False and gd["parts"] == [{"n": 8, "dt": "pierce"}, {"n": 5, "dt": "bludg"}] and gd["cond"] == "prone", "без спасброска: обе строки урона и состояние — сразу")
ok(not any(p["type"] == "gsave" for p in pl.get("/live").get_json()["prompts"] if "Яма" in p.get("label", "")), "игрока о спасброске не спрашивают")
P = gm.get(f"/campaign/{cid}/party").get_data(as_text=True)
ok("без спасброска" in P and "Отменить «Ловушка: Яма с шипами»?" in P, "карточка урона так и говорит: без спасброска")
gid = q("SELECT id FROM group_saves ORDER BY id DESC")[0]["id"]
gm.post(f"/gsave/{gid}/gm", data={"csrf_token": gm.t, "action": "apply"})
line = next(r["text"] for r in q("SELECT text FROM log_entries ORDER BY id DESC LIMIT 8") if "Ловушка: Яма с шипами" in r["text"])
ok("спасбросок" not in line and "провал" not in line and "13 урона" in line, "в журнале — урон без слов о спасброске")
SEC(action="close", id=str(pit["id"]))
SEC(action="add", kind="trap", title="Игла", dc="20", ab="con", save_dc="15", ok="full", dmg="1", dt="колющий", dmg2="2к10", dt2="яд", cond="poisoned", disarm="15", how="magic")
ndl = last()
P = gm.get(f"/campaign/{cid}/party").get_data(as_text=True)
ok("при успехе весь урон" in P and 'value="1"' in row_of(P, ndl["id"]), "игла: спасбросок только от отравления, постоянный урон уже вписан")
SEC(action="trigger", id=str(ndl["id"]), pc=[str(torin)], amount="1", amount2="9")
from turntables import group_saves as GS_  # noqa: E402
ok(GS_.outcome({"ok": True}, gsave())[0] == [{"n": 1, "dt": "pierce"}, {"n": 9, "dt": "poison"}] and not gsave()["half"], "успех не уменьшает урон иглы")
SEC(action="disarm", id=str(ndl["id"]), hero=str(torin))
ok("Магия" in q("SELECT label FROM roll_requests ORDER BY id DESC")[0]["label"], "магическую ловушку обезвреживают знанием магии")
SEC(action="close", id=str(ndl["id"]))
SEC(action="add", kind="hazard", title="Жёлтая плесень", dc="", ab="con", save_dc="15", ok="none", dmg="2к10", dt="яд", cond="poisoned")
hz = last()
P = gm.get(f"/campaign/{cid}/party").get_data(as_text=True)
ok(json.loads(hz["data"])["kind"] == "hazard" and "Жёлтая плесень" in P and "Заметили:" not in P.split("Жёлтая плесень")[1].split("secret-acts")[0], "опасность — без Сл обнаружения")
SEC(action="trigger", id=str(hz["id"]), pc=[str(torin)], amount="9")
ok(gsave()["label"] == "Опасность: Жёлтая плесень" and gsave()["dc"] == 15, "опасность тоже может сработать")
SEC(action="close", id=str(hz["id"]))
n = len(q("SELECT id FROM scene_secrets"))
r = gm.post(f"/campaign/{cid}/secret", data={"csrf_token": gm.t, "action": "add", "kind": "hazard", "ab": "con"}, follow_redirects=True)
ok("без спасброска" in r.get_data(as_text=True) and len(q("SELECT id FROM scene_secrets")) == n, "спасбросок без Сл не добавить")
x("DELETE FROM scene_secrets WHERE id IN (?, ?, ?)", (pit["id"], ndl["id"], hz["id"]))
ok(TR.dice("2d10 + 3") == "2к10+3" and TR.dice("много") is None and TR.fall_dice(500, EX.RN.BOOK) == "20к6" and TR.passive({"passive": 14, "passive_investigation": 12}, "inv", True) == 12, "кости, предел падения, быстрый темп не мешает Анализу")
ok(TR.on_ok({"half": True}) == "half" and TR.on_ok({"half": False}) == "none" and TR.on_ok({}) == "half", "прежние записи читаются как раньше")
ok(q("SELECT status FROM scene_secrets WHERE id=?", (sid,))[0]["status"] == "closed", "«убрать» — закрыто")
r = gm.post(f"/campaign/{cid}/secret", data={"csrf_token": gm.t, "action": "add", "kind": "door", "dc": ""}, follow_redirects=True)
ok("Укажите Сл обнаружения" in r.get_data(as_text=True), "без Сл — отказ")
ok(pl.post(f"/campaign/{cid}/secret", data={"csrf_token": pl.t, "action": "add", "kind": "door", "dc": "10"}).status_code in (302, 403)
   and q("SELECT COUNT(*) n FROM scene_secrets")[0]["n"] == 4, "игрок скрытое не добавляет")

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
gm.post(f"/campaign/{cid}/rolls", data={"csrf_token": gm.t, "hero": [torin], "check": "skill:sleight", "vs_names": "Гоблин ×2"})
ok(json.loads(q("SELECT meta FROM roll_requests ORDER BY id DESC")[0]["meta"]).get("vs") is None, "без «Скрытности» враги для сравнения не записываются")
rp = gm.get(f"/campaign/{cid}/rolls").get_data(as_text=True).split('class="roll-vs"', 1)[1].split("</details>", 1)[0]
ok('name="vs_names"' in rp and "data-suggest-src" in rp and "data-suggest-multi" in rp and "<datalist" not in rp, "«Ещё враги» — поиск по бестиарию через запятую")
pl.post(f"/roll/{rid}/{torin}", data={"csrf_token": pl.t, "die1": "2", "mode": ""})
live = gm.get(f"/campaign/{cid}/rolls?part=live").get_data(as_text=True)
ok("Замечены: Торин (замечен: " in live and "Часовой" in live.split("Замечены: Торин")[1][:120], "Торин замечен Часовым")
pl2.post(f"/roll/{rid}/{elara}", data={"csrf_token": pl2.t, "die1": "20", "mode": ""})
b = {r["character_id"]: r["bonus"] for r in q("SELECT * FROM roll_request_to WHERE request_id=?", (rid,))}
low = min(2 + b[torin], 20 + b[elara])
live = gm.get(f"/campaign/{cid}/rolls?part=live").get_data(as_text=True)
ok(f"Наименьший итог {low}" in live, f"наименьший итог {low} — во «Внезапность»")
ok(f'name="party_stealth" inputmode="numeric" placeholder="наименьший итог" value="{low}"' in gm.get(f"/campaign/{cid}/party").get_data(as_text=True),
   "в окне «Начать бой» Скрытность отряда уже вписана")

# отношения НПС
npc = x("INSERT INTO npcs (campaign_id, name, data, revealed, listed, in_scene, created_at, updated_at) VALUES (?, 'Трактирщик', ?, '[\"name\"]', 1, 1, ?, ?)",
        (cid, json.dumps({"attitude": "Нейтрально"}, ensure_ascii=False), A.now(), A.now()))
view = gm.get(f"/npc/{npc}").get_data(as_text=True)
ok("Отношение к героям" in view and "Всему отряду" in view and "Безразличен" in view, "в карточке НПС — отношение (из старого поля — безразличен)")
ok("Отношение к героям" not in pl.get(f"/npc/{npc}").get_data(as_text=True), "игрок блок отношений не видит")

# «Скрытность отряда против…» — НПС кампании: своё пассивное Восприятие или статблок бестиария
panel = lambda: gm.get(f"/campaign/{cid}/rolls?panel=1").get_data(as_text=True)
vs_html = lambda: panel().split("Скрытность отряда против", 1)[1].split("</details>", 1)[0]
ok(f'value="npc:{npc}"' in vs_html() and "Трактирщик" in vs_html() and "пассивное Восприятие 10" in vs_html(), "НПС в сцене — в выборе, без числа — 10")
scribe = x("INSERT INTO npcs (campaign_id, name, data, revealed, listed, in_scene, created_at, updated_at) VALUES (?, 'Писарь', '{}', '[]', 1, 0, ?, ?)",
           (cid, A.now(), A.now()))
ok(f'value="npc:{scribe}"' not in vs_html(), "НПС не в сцене и без числа — не в списке")
gm.post(f"/npc/{scribe}/perception", data={"csrf_token": gm.t, "pp": "", "statblock": "Гоблин"})
ok(f'value="npc:{scribe}"' in vs_html() and "статблок «Гоблин»" in vs_html() and "Писарь" in gm.get(f"/npc/{scribe}").get_data(as_text=True)
   and 'value="Гоблин"' in gm.get(f"/npc/{scribe}").get_data(as_text=True), "статблок из бестиария — Восприятие оттуда, НПС в списке")
h = gm.get(f"/npc/{scribe}").get_data(as_text=True)
ok('name="mode" value="stat" checked' in h and "data-suggest-src" in h and "<datalist" not in h.split('id="perception"', 1)[1].split("</section>", 1)[0],
   "карточка НПС: сначала «Из бестиария» — поиск по бестиарию в стиле сайта")
gm.post(f"/npc/{scribe}/perception", data={"csrf_token": gm.t, "mode": "own", "pp": "17", "statblock": "Гоблин"})
d = json.loads(q("SELECT data FROM npcs WHERE id=?", (scribe,))[0]["data"])
ok(d.get("pp") == 17 and "statblock" not in d and 'name="mode" value="own" checked' in gm.get(f"/npc/{scribe}").get_data(as_text=True), "«Своё число» — скрытый статблок не берётся")
gm.post(f"/npc/{scribe}/perception", data={"csrf_token": gm.t, "mode": "stat", "pp": "17", "statblock": "Гоблин"})
d = json.loads(q("SELECT data FROM npcs WHERE id=?", (scribe,))[0]["data"])
ok("pp" not in d and d.get("statblock"), "«Из бестиария» — скрытое число не берётся")
gm.post(f"/npc/{npc}/perception", data={"csrf_token": gm.t, "pp": "30", "statblock": ""})
ok(json.loads(q("SELECT data FROM npcs WHERE id=?", (npc,))[0]["data"])["pp"] == 30 and "пассивное Восприятие 30" in vs_html(), "своё число — 30")
r = gm.post(f"/npc/{npc}/perception", data={"csrf_token": gm.t, "pp": "99"}, follow_redirects=True)
ok("от 1 до 40" in r.get_data(as_text=True), "число вне 1–40 — отказ")
r = gm.post(f"/npc/{npc}/perception", data={"csrf_token": gm.t, "statblock": "Нетакогозверя"}, follow_redirects=True)
ok("нет «Нетакогозверя»" in r.get_data(as_text=True), "неизвестный статблок — отказ")
gm.post(f"/npc/{npc}/perception", data={"csrf_token": gm.t, "pp": "30"})
ok("Пассивное Восприятие" not in pl.get(f"/npc/{npc}").get_data(as_text=True).split("Сведения")[0], "игрок блок Восприятия не видит")
ok(pl.post(f"/npc/{npc}/perception", data={"csrf_token": pl.t, "pp": "1"}).status_code in (302, 403)
   and json.loads(q("SELECT data FROM npcs WHERE id=?", (npc,))[0]["data"])["pp"] == 30, "игрок Восприятие НПС не меняет")
gm.post(f"/campaign/{cid}/rolls", data={"csrf_token": gm.t, "hero": [torin], "check": "skill:stealth", "vs": [f"npc:{npc}"]})
rid = q("SELECT id FROM roll_requests ORDER BY id DESC")[0]["id"]
meta = json.loads(q("SELECT meta FROM roll_requests WHERE id=?", (rid,))[0]["meta"])
ok(meta["vs"] == [{"name": "Трактирщик", "pp": 30}], "НПС записан для сравнения")
pl.post(f"/roll/{rid}/{torin}", data={"csrf_token": pl.t, "die1": "2", "mode": ""})
live = gm.get(f"/campaign/{cid}/rolls?part=live").get_data(as_text=True)
ok("Замечены: Торин (замечен: Трактирщик)" in live, "Торин замечен Трактирщиком")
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
# правка НПС не стирает то, что хранится рядом с полями страницы: отношения к героям, их историю, Восприятие, существо
npc_data = lambda: json.loads(q("SELECT data FROM npcs WHERE id=?", (npc,))[0]["data"])
form = lambda **k: dict({"csrf_token": gm.t, "campaign_id": cid, "name": "Трактирщик", "listed": "1", "place": "scene"}, **k)
x("UPDATE npcs SET data=? WHERE id=?", (json.dumps(dict(npc_data(), statblock="srd:commoner", pal_pp=12), ensure_ascii=False), npc))
before = npc_data()
ok(gm.post(f"/npc/{npc}/edit", data=form(attitude="Дружелюбно", race="Полурослик", hp="9")).status_code == 302, "страница НПС сохраняется")
nd = npc_data()
ok(all(nd.get(k) == before[k] for k in ("attitudes", "attitude_log", "pp", "statblock", "pal_pp")), "правка НПС не стирает отношения, историю, Восприятие и существо")
ok(nd["race"] == "Полурослик" and nd["hp"] == "9", "сами поля записаны")
gm.post(f"/npc/{npc}/edit", data=form(attitude="Дружелюбно"))
ok(npc_data()["race"] == "" and npc_data()["pp"] == 30, "очищенное поле очищается, остальное на месте")
gm.post(f"/npc/{npc}/edit", data=form(attitude="Враждебно"))
nd = npc_data()
ok(nd["attitudes"] == {str(torin): "hostile"} and nd["attitude"] == "Враждебно", "новое слово об отряде заменяет прежнюю ступень, отношение к Торину остаётся")
ok("помочь хоть чем-то" in gm.get(f"/campaign/{cid}/rolls?panel=1").get_data(as_text=True), "и Сл просьб считается по новому слову")
gm.post(f"/npc/{npc}/attitude", data={"csrf_token": gm.t, "who": "all", "to": "friendly", "why": ""})
gm.post(f"/npc/{npc}/quick", data=form(attitude="Безразлично"))
nd = npc_data()
ok(nd["attitudes"] == {str(torin): "hostile"} and nd["attitude"] == "Безразлично" and nd["pp"] == 30, "быстрая правка из «Отряда» — по тем же правилам")
print("ALL OK")
