"""Раздел 23: легендарные действия и сопротивление (1.19), внезапность (1.20), действия логова (1.31), сложность боя и опыт (1.11)."""
import json

from common import *
import seed  # noqa: F401

from turntables import bestiary
from turntables import monsters_plus as MP
from turntables import vtt_prep as VP

drag = bestiary.SRD_BY_ID["adult-red-dragon"]
lo = MP.legend_options(drag)
ok([o["cost"] for o in lo] == [1, 1, 2] and lo[2]["name"] == "Атака крыльями", "легендарные действия дракона: стоимость из «(стоит 2 действия)»")
ok(MP.passive_perception(bestiary.SRD_BY_ID["goblin"]) == 9, "пассивное Восприятие гоблина — из статблока")
ok(MP.xp_next(1) == 300 and MP.xp_next(4) == 6500 and MP.xp_next(20) is None, "опыт до следующего уровня (Книга игрока)")

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]
x("UPDATE campaigns SET combat_rules=? WHERE id=?", (json.dumps({"xp": "award", "group_turns": False}), cid))
d = json.loads(q("SELECT data FROM characters WHERE id=?", (elara,))[0]["data"])
d.update({"feats": ["alert"]})
x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), elara))
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})

# сложность для окна «Начать бой»
j = gm.get(f"/campaign/{cid}/encounter?enemies=" + json.dumps([{"enemy_pick": "Гоблин", "enemy_count": "4"}]) + f"&pc={torin},{elara}").get_json()
ok(j["text"].startswith("Сложный") or j["text"].startswith("Смертельный") or "×" in j["text"], f"подсказка сложности: {j['text']}")
ok("Пороги отряда" in j["thresholds"] and "Начать бой" in gm.get(f"/campaign/{cid}/party").get_data(as_text=True), "пороги отряда")
ok("setup-difficulty" in gm.get(f"/campaign/{cid}/party").get_data(as_text=True), "в окне «Начать бой» — место для сложности (режим опыта включён)")
E = lambda foes, who: gm.get(f"/campaign/{cid}/encounter", query_string={"enemies": json.dumps(foes), "pc": ",".join(map(str, who))}).get_json()["scale"]
s = E([{"enemy_pick": "Гоблин", "enemy_count": "4"}, {"enemy_pick": "Атаман", "enemy_name": "Рваный"}], [torin, elara])
lv = s["levels"]
ok([x_["word"] for x_ in s["steps"]] == list(VP.LEVELS) and s["word"] == VP.LEVELS[s["rank"]] and s["mean"] and 0 <= s["at"] <= 1 and len(lv) == 2, "шкала: пять ступеней, нынешняя, место отметки")
ok(s["steps"][4]["from"] == VP.spaced(sum(VP.THRESHOLDS[x_][3] for x_ in lv)) and s["total"] == "200", "пороги шкалы — по уровням отмеченных героев")
ok(s["unknown"] == ["Рваный"], "враг не из бестиария назван отдельно, а не пропал из расчёта молча")
s = E([{"enemy_pick": "Атаман"}], [torin])
ok(s["word"] == "" and s["total"] == "0" and s["unknown"] == ["Атаман"], "одни неизвестные враги: слова нет, имена есть")
ok(E([{"enemy_pick": "Гоблин"}], [])["word"] == "" and E([], [torin]) is None, "без героев ступени нет, без врагов нет и шкалы")
ok(pl.get(f"/campaign/{cid}/encounter").status_code in (302, 403) and "setup-difficulty" not in pl.get(f"/campaign/{cid}/party").get_data(as_text=True), "шкалу видит только Мастер")
for raw, seen in (("", True), ('{"xp": "off"}', False), ('{"xp": "award"}', True)):
    x("UPDATE campaigns SET combat_rules=? WHERE id=?", (raw, cid))
    ok(("setup-difficulty" in gm.get(f"/campaign/{cid}/party").get_data(as_text=True)) is seen, f"настройка {raw or 'не тронута'}: шкала {'есть' if seen else 'выключена'}")
x("UPDATE campaigns SET combat_rules=? WHERE id=?", (json.dumps({"xp": "award", "group_turns": False}), cid))

# начало боя: Торин застигнут, Элара — Бдительная (галочка не действует), гоблины — по Скрытности отряда; логово
r = gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin, elara], "surprised": [f"pc:{torin}", f"pc:{elara}"],
                                             "party_stealth": "15", "lair": "1", "lair_text": "Обвал: камни с потолка\nТуман заполняет зал",
                                             "enemies": json.dumps([{"enemy_pick": "Гоблин", "enemy_count": "2", "hp_mode": "std"},
                                                                    {"enemy_pick": "Взрослый красный дракон", "enemy_count": "1", "hp_mode": "std"}])})
rows = {r_["name"]: r_ for r_ in q("SELECT * FROM combatants")}
ok(json.loads(rows["Торин"]["extra"] or "{}").get("surprised") and not json.loads(rows["Элара"]["extra"] or "{}").get("surprised"),
   "Торин застигнут; «Бдительная» Элара — нет")
ok(json.loads(rows["Гоблин 1"]["extra"])["surprised"] and not json.loads(rows["Взрослый красный дракон"]["extra"] or "{}").get("surprised"),
   "Скрытность отряда 15: гоблины (Восприятие 9) застигнуты, дракон (23) — нет")
ok(json.loads(rows["Торин"]["econ"]).get("reaction"), "у застигнутого реакция недоступна")
ok("Застигнуты врасплох: Торин" in q("SELECT text FROM log_entries WHERE text LIKE 'Застигнуты%'")[0]["text"], "в логе — кто застигнут")
lair = rows["Логово"]
lair_acts = json.loads(lair["extra"])["lair"]
ok(lair["initiative"] == 20 and lair_acts[:2] == ["Обвал: камни с потолка", "Туман заполняет зал"] and len(lair_acts) == 5
   and lair_acts[2].startswith("Магма вырывается"), "строка «Логово (20)»: свои действия и три действия логова красного дракона из бестиария")
ini = {"Торин": 22, "Элара": 18, "Гоблин 1": 12, "Гоблин 2": 11, "Взрослый красный дракон": 15}
gm.post(f"/campaign/{cid}/combat/initiative", data=dict({f"ini_{rows[n]['id']}": str(v) for n, v in ini.items()}, csrf_token=gm.t))
ok(not pl.get("/live").get_json()["turns"][0]["mine"], "застигнутому Торину «Ваш ход!» не приходит")
ok("Застигнут, пропускает ход" in pl.get(f"/campaign/{cid}/combat").get_data(as_text=True), "в строке — «Застигнут, пропускает ход»")
ok(f'name="target" value="en:{lair["id"]}"' not in gm.get(f"/campaign/{cid}/action?actor=pc:{torin}").get_data(as_text=True), "логово — не цель действия")
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})
t = json.loads(q("SELECT extra, econ FROM combatants WHERE id=?", (rows["Торин"]["id"],))[0]["extra"] or "{}")
ok(not t.get("surprised"), "после своего хода Торин больше не застигнут")
html = gm.get(f"/campaign/{cid}/combat").get_data(as_text=True)
ok("data-lair=\"0\"" in html and "Обвал" in html, "ход логова: у Мастера — список действий логова")
r = gm.post(f"/campaign/{cid}/combat/lair", data={"csrf_token": gm.t, "cb": lair["id"], "idx": "0"})
ok(r.status_code == 302 and "desc=" in r.headers["Location"] and (f"actor=en%3A{lair['id']}" in r.headers["Location"] or f"actor=en:{lair['id']}" in r.headers["Location"]), "выбор открывает форму действия с текстом эффекта")
r = gm.post(f"/campaign/{cid}/combat/lair", data={"csrf_token": gm.t, "cb": lair["id"], "idx": "0"})
ok("/party" in r.headers["Location"] and json.loads(q("SELECT extra FROM combatants WHERE id=?", (lair["id"],))[0]["extra"])["last"] == 0,
   "то же действие подряд — нельзя")

# легендарные действия: счётчики, трата по стоимости, восстановление в начале его хода
drg = rows["Взрослый красный дракон"]
html = gm.get(f"/campaign/{cid}/combat").get_data(as_text=True)
ok("ЛД 3/3" in html and "ЛС 3/3" in html and "Можно легендарное действие" in html, "у дракона: «ЛД 3/3», «ЛС 3/3», подсказка в чужой ход")
ok("ЛД 3/3" not in pl.get(f"/campaign/{cid}/combat").get_data(as_text=True), "игроки счётчиков не видят")
r = gm.post(f"/campaign/{cid}/combat/legend", data={"csrf_token": gm.t, "cb": drg["id"], "use": "2"})
ok(r.status_code == 302 and "pick=src-monster" in r.headers["Location"] and json.loads(q("SELECT extra FROM combatants WHERE id=?", (drg["id"],))[0]["extra"])["la_used"] == 2,
   "«Атака крыльями» (2) — ЛД 1/3 и форма действия с этим действием")
gm.post(f"/campaign/{cid}/combat/legend", data={"csrf_token": gm.t, "cb": drg["id"], "use": "2"})
ok(json.loads(q("SELECT extra FROM combatants WHERE id=?", (drg["id"],))[0]["extra"])["la_used"] == 2, "на «Атаку крыльями» не хватает — не тратится")
gm.post(f"/campaign/{cid}/combat/legend", data={"csrf_token": gm.t, "cb": drg["id"], "what": "lr", "d": "1"})
ok("ЛС 2/3" in gm.get(f"/campaign/{cid}/combat").get_data(as_text=True), "ЛС −1 вручную")
order = [r_["id"] for r_ in q("SELECT id FROM combatants ORDER BY initiative DESC, position, id")]
while q("SELECT turn FROM combats")[0]["turn"] != order.index(drg["id"]):
    gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})
ok(not json.loads(q("SELECT extra FROM combatants WHERE id=?", (drg["id"],))[0]["extra"]).get("la_used"), "в начале хода дракона ЛД восстановились")

# «Дать опыт» посреди боя (1.11): кнопка у Мастера в бою, после начисления — обратно к бою
html = gm.get(f"/campaign/{cid}/combat").get_data(as_text=True)
ok(f"/campaign/{cid}/xp?award=0" in html, "в идущем бою у Мастера есть «Дать опыт»")
ok(f"/campaign/{cid}/xp?award=0" not in pl.get(f"/campaign/{cid}/combat").get_data(as_text=True), "у игрока кнопки нет")
xp0 = int(json.loads(q("SELECT data FROM characters WHERE id=?", (elara,))[0]["data"]).get("xp") or 0)
r = gm.post(f"/campaign/{cid}/xp?award=0", data={"csrf_token": gm.t, "total": "20", "pc": [elara], "why": "ловкий ход"})
ok(r.headers["Location"].endswith("#combat") and json.loads(q("SELECT data FROM characters WHERE id=?", (elara,))[0]["data"])["xp"] == xp0 + 20,
   "опыт в бою начислен, Мастер вернулся к бою")
x("UPDATE characters SET data=json_set(data, '$.xp', ?) WHERE id=?", (xp0, elara))

# «Погиб N раундов назад» и опыт за бой
for n in ("Гоблин 1", "Гоблин 2"):
    gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": f"defeat:{rows[n]['id']}"})
st = json.loads((q("SELECT data FROM character_state WHERE character_id=?", (elara,)) or [{"data": "{}"}])[0]["data"])
st.update(hp=0, death={"s": 0, "f": 3})
x("INSERT OR REPLACE INTO character_state (character_id, data, updated_at) VALUES (?, ?, ?)", (elara, json.dumps(st), A.now()))
ok("Погиб 0 р. назад" in pl.get(f"/campaign/{cid}/combat").get_data(as_text=True), "павшая Элара: «Погиб 0 р. назад»")
r0 = q("SELECT round FROM combats")[0]["round"]
for _ in range(len(order)):
    gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})
html = pl.get(f"/campaign/{cid}/combat").get_data(as_text=True)
ago = q("SELECT round FROM combats")[0]["round"] - r0
ok(ago >= 1 and f"Погиб {ago} р. назад. «Возрождение» поможет ещё {10 - ago} р." in html, f"через {ago} р.: «Погиб {ago} р. назад · «Возрождение» поможет ещё {10 - ago} р.»")
r = gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "end"})
ok(r.status_code == 302 and r.headers["Location"].endswith(f"/campaign/{cid}/xp"), "«Завершить бой» — «Раздать опыт»")
aw = q("SELECT * FROM xp_awards")[0]
ok(aw["total"] == 100, "опыт побеждённых гоблинов: 2 × 50")
html = gm.get(f"/campaign/{cid}/xp").get_data(as_text=True)
ok("Раздать опыт за бой" in html and "Гоблин 1 (50)" in html, "окно раздачи опыта с врагами")
gm.post(f"/campaign/{cid}/xp", data={"csrf_token": gm.t, "total": "100", "pc": [torin, elara]})
ok(json.loads(q("SELECT data FROM characters WHERE id=?", (torin,))[0]["data"])["xp"] == 50, "каждому по 50")
gm.post(f"/campaign/{cid}/xp?award=0", data={"csrf_token": gm.t, "total": "300", "pc": [torin], "why": "задание"})
ok(json.loads(q("SELECT data FROM characters WHERE id=?", (torin,))[0]["data"])["xp"] == 350, "«Дать опыт» за задание — +300")
html = pl.get(f"/character/{torin}").get_data(as_text=True)
ok("Опыт 350" in html and "Готов к повышению" not in html, "в листе — полоса опыта")
d = json.loads(q("SELECT data FROM characters WHERE id=?", (torin,))[0]["data"])
d["xp"] = 2700
x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), torin))
ok("Готов к повышению" in gm.get(f"/character/{torin}").get_data(as_text=True), "опыта хватает — «Готов к повышению» с кнопкой у Мастера")
x("UPDATE campaigns SET combat_rules=? WHERE id=?", (json.dumps({"xp": "award", "xp_strict": True}), cid))
gm.post(f"/campaign/{cid}/levelup", data={"csrf_token": gm.t, "pc": [elara, torin]})
ok(q("SELECT character_id FROM levelups") == [{"character_id": torin}], "строгий режим: повышение только у того, кому хватает опыта")
print("ALL OK")
