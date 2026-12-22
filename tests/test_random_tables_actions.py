"""Таблицы случайностей: действия строк сверх простых (turntables/random_tables.py) — кому их можно дать,
спасброски, проверки и атаки из строк, вещи, состояния на выбор, механика травм и безумия."""
import json
from common import *
import seed  # noqa: F401  (Мастер gm, игроки pl и pl2 с героями Торин и Элара)
from turntables import random_tables as RT
from turntables import random_tables_data as RD

gm = client("gm", admin=True, create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
heroes = {r["name"]: r["id"] for r in q("SELECT id, name FROM characters")}


def state(name):
    rows = q("SELECT data FROM character_state WHERE character_id = ?", (heroes[name],))
    return json.loads(rows[0]["data"]) if rows else {}


def ctx(key="massive-damage"):
    return gm.get(f"/campaign/{cid}/tables/{key}?format=json").get_json()["ctx"]


# ---------- кому: только герои в отряде ----------
x("UPDATE characters SET status = 'left' WHERE id = ?", (heroes["Элара"],))
ok({h["name"] for h in ctx()["heroes"]} == {"Торин"}, "покинувшего отряд героя в списке нет")
x("UPDATE characters SET status = 'missing' WHERE id = ?", (heroes["Элара"],))
ok({h["name"] for h in ctx()["heroes"]} == {"Торин"}, "пропавшего без вести — тоже")
x("UPDATE characters SET status = 'alive' WHERE id = ?", (heroes["Элара"],))
ok({h["name"] for h in ctx()["heroes"]} == {"Торин", "Элара"}, "вернулся — снова в списке")

# ---------- цели: враги и НПС в бою ----------
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [heroes["Торин"], heroes["Элара"]],
                                         "enemies": json.dumps([{"enemy_pick": "Гоблин", "enemy_count": "3", "hp_mode": "std"}])})
E = {r["name"]: r["id"] for r in q("SELECT id, name FROM combatants WHERE kind='enemy'")}
g1, g2, g3 = E["Гоблин 1"], E["Гоблин 2"], E["Гоблин 3"]
tg = ctx()["targets"]
ok({"pc:%d" % heroes["Торин"], "en:%d" % g1} <= {t["key"] for t in tg} and next(t for t in tg if t["key"] == f"en:{g1}")["group"] != "Отряд",
   "в «кому» — и враги боя, отдельной группой")
cbrow = lambda i: q("SELECT hp, state, defeated FROM combatants WHERE id = ?", (i,))[0]
apply = lambda key, roll, *who: gm.post(f"/campaign/{cid}/tables/{key}/apply", data={"csrf_token": gm.t, "roll": str(roll), "who": list(who)})
r = apply("massive-damage", 1, f"en:{g1}")
ok(r.status_code == 200 and cbrow(g1)["hp"] == 0 and cbrow(g1)["defeated"], "«Хиты до 0» врагу — 0 хитов и «повержен»")
last = q("SELECT text, gm_only, undo FROM log_entries ORDER BY id DESC LIMIT 3")[::-1]
ok(all(l["gm_only"] for l in last) and last[0]["undo"] and "🎲" in last[0]["text"] and last[2]["text"] == "Гоблин 1 повержен",
   "о враге — строки только Мастеру, с отменой")
hp_g2 = cbrow(g2)["hp"]
r = apply("massive-damage", 2, f"en:{g2}")
st2 = json.loads(cbrow(g2)["state"] or "{}")
ok(cbrow(g2)["hp"] == 0 and any(c["key"] == "unconscious" for c in st2.get("conditions", [])) and json.loads(cbrow(g2)["defeated"])["k"] == "ko",
   "«…стабилизирован» врагу — без сознания, оглушён, а не убит")
gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})
ok(cbrow(g2)["hp"] == hp_g2 and not cbrow(g2)["defeated"], "«Отменить» возвращает врагу хиты и снимает «оглушён»")
apply("massive-damage", 2, f"en:{g2}")
r = apply("massive-damage", 4, f"en:{g3}", f"pc:{heroes['Торин']}")
st3 = json.loads(cbrow(g3)["state"] or "{}")
ok(any(c["key"] == "stunned" for c in st3.get("conditions", [])) and any(c["key"] == "stunned" for c in state("Торин")["conditions"]),
   "состояние — сразу врагу и герою")
logs = q("SELECT text, gm_only, undo FROM log_entries ORDER BY id DESC LIMIT 4")[::-1]
ok([l["gm_only"] for l in logs] == [0, 0, 1, 1] and "Торин" in logs[1]["text"] and "Гоблин 3" in logs[3]["text"]
   and logs[0]["undo"] and not logs[2]["undo"], "строки про героя — всем (с отменой обоих), про врага — только Мастеру")
ok(apply("massive-damage", 4, "en:999999").status_code == 400, "чужой ключ — «Отметьте, кому»")
r = gm.post(f"/campaign/{cid}/tables/massive-damage/apply", data={"csrf_token": gm.t, "roll": "4", "hero": str(heroes["Элара"])})
ok(r.status_code == 200 and any(c["key"] == "stunned" for c in state("Элара")["conditions"]), "прежняя форма «hero» тоже работает")

# ---------- спасброски, проверки, атаки и пассивное Восприятие из строк ----------
ROLLS = ("save", "check", "attack", "passive")
for t in RD.tables():
    for r in t["rows"]:
        if r["act"] and r["act"]["t"] in ROLLS:
            ok(RT.parse_act(r["act"]["t"], RT.act_param(r["act"])) == r["act"], f"«{t['name']}» {r['lo']}: действие переживает редактор")
ok(RT.parse_act("save", "ЛОВ 10; 1к6 за каждые 10 футов падения дробящего; ничком; половина при успехе; истощение 2; 3 раунда")
   == {"t": "save", "ab": "dex", "dc": 10, "half": True, "dmg": [{"dice": "1к6 за каждые 10 футов падения", "dt": "bludg"}],
       "cond": "prone", "rounds": 3, "exh": 2}, "спасбросок понимается из текста редактора")
ok(RT.parse_act("attack", "−2; 3к6 огня") == {"t": "attack", "bonus": -2, "dmg": [{"dice": "3к6", "dt": "fire"}]}, "атака с минусом и огнём")
ok(RT.parse_act("check", "Сл 12") is None and RT.parse_act("save", "2к6 огня") is None, "без характеристики — не действие")
torin, elara = f"pc:{heroes['Торин']}", f"pc:{heroes['Элара']}"
for nm in ("Торин", "Элара"):            # ошеломление с прошлых проверок — автоматический провал Ловкости, окна бы не было
    st_ = state(nm); st_["conditions"] = []
    x("UPDATE character_state SET data = ? WHERE character_id = ?", (json.dumps(st_, ensure_ascii=False), heroes[nm]))
x("UPDATE combatants SET state = '{}' WHERE id = ?", (g3,))
hp = lambda n: state(n).get("hp")
gsave = lambda: q("SELECT id, data, status FROM group_saves ORDER BY id DESC LIMIT 1")[0]
r = apply("chase-wild", 8, torin, f"en:{g3}")
ok(r.status_code == 400 and "1к4" in r.get_json()["error"], "спасбросок с уроном — без вписанного урона не открыть")
r = gm.post(f"/campaign/{cid}/tables/chase-wild/apply", data={"csrf_token": gm.t, "roll": "8", "who": [torin, f"en:{g3}"], "dmg_0": "3", "dmg_1": "2"}).get_json()
gs = json.loads(gsave()["data"])
ok(r["ok"] and gs["ab"] == "dex" and gs["dc"] == 10 and [p["n"] for p in gs["parts"]] == [3, 2] and {x["key"] for x in gs["rows"]} == {torin, f"en:{g3}"}
   and f"#gs-{gsave()['id']}" in r["url"], "спасбросок из строки — групповой, с уроном по частям и ссылкой на «Отряд»")
pl = client("pl", create=False)
ok(any(w.get("type") == "gsave" and w["row"] == torin and w["dc"] == 10 for w in pl.get("/live").get_json().get("prompts", [])),
   "у игрока Торина — окно спасброска Ловкости")
gid = gsave()["id"]
torin_hp = hp("Торин") if hp("Торин") is not None else None
for key in (torin, f"en:{g3}"):
    gm.post(f"/gsave/{gid}/gm", data={"csrf_token": gm.t, "action": "fail", "row": key})
gm.post(f"/gsave/{gid}/gm", data={"csrf_token": gm.t, "action": "apply"})
ok(gsave()["status"] == "applied" and cbrow(g3)["hp"] == 7 - 5, "«Применить» — урон врагу по провалу (3 + 2)")
r = gm.post(f"/campaign/{cid}/tables/enc-mountains/apply", data={"csrf_token": gm.t, "roll": "18", "who": [elara]}).get_json()
gid = gsave()["id"]
gm.post(f"/gsave/{gid}/gm", data={"csrf_token": gm.t, "action": "fail", "row": elara})
ex0 = state("Элара").get("exhaustion", 0)
gm.post(f"/gsave/{gid}/gm", data={"csrf_token": gm.t, "action": "apply"})
ok(state("Элара")["exhaustion"] == ex0 + 1, "«Ледяной ветер»: провал — истощение +1")
gm.post(f"/campaign/{cid}/tables/enc-mountains/apply", data={"csrf_token": gm.t, "roll": "18", "who": [elara]})
ok("при провале: истощение +1" in gm.get(f"/campaign/{cid}/party").get_data(as_text=True), "на «Отряде» у спасброска — «при провале: истощение +1»")
gm.post(f"/gsave/{gsave()['id']}/gm", data={"csrf_token": gm.t, "action": "cancel"})
gm.post(f"/campaign/{cid}/tables/chase-wild/apply", data={"csrf_token": gm.t, "roll": "5", "who": [elara]})
gid = gsave()["id"]
gm.post(f"/gsave/{gid}/gm", data={"csrf_token": gm.t, "action": "fail", "row": elara})
gm.post(f"/gsave/{gid}/gm", data={"csrf_token": gm.t, "action": "apply"})
bl = next((c for c in state("Элара")["conditions"] if c["key"] == "blinded"), None)
ok(bl and bl["rounds"] == 1, "песок в лицо: провал — ослеплён на 1 раунд")

n0 = len(q("SELECT 1 FROM roll_request_to"))
r = gm.post(f"/campaign/{cid}/tables/chase-city/apply", data={"csrf_token": gm.t, "roll": "2", "who": [torin, elara, f"en:{g3}"]}).get_json()
req = q("SELECT r.label, r.dc, t.character_id FROM roll_requests r JOIN roll_request_to t ON t.request_id = r.id ORDER BY r.id DESC LIMIT 2")
lab = {x["character_id"]: x["label"] for x in req}
ok(r["ok"] and len(q("SELECT 1 FROM roll_request_to")) == n0 + 2 and all(x["dc"] == 10 for x in req)
   and "Акробатика" in lab[heroes["Элара"]], "проверка — «Мастер просит бросок» героям (враг пропущен), Эларе — Акробатика, а не Атлетика")
ok(q("SELECT gm_only FROM log_entries ORDER BY id DESC LIMIT 1")[0]["gm_only"] == 1, "о проверке с Сл — только Мастеру")

atk = lambda roll, d20, dmg, *who: gm.post(f"/campaign/{cid}/tables/chase-city/apply",
                                         data={"csrf_token": gm.t, "roll": str(roll), "who": list(who), "d20": str(d20), "dmg_0": str(dmg)})
ok(atk(9, 10, 4, torin, elara).status_code == 400, "атака — по одной цели")
ok(atk(9, "", 4, torin).status_code == 400, "без к20 — нельзя")
x("UPDATE combatants SET hp = 7, defeated = '' WHERE id = ?", (g1,))
r = atk(9, 11, 4, f"en:{g1}").get_json()
ok(r["ok"] and "промах" in r["done"] and cbrow(g1)["hp"] == 7, "11 + 3 = 14 против КД 15 — промах")
r = atk(9, 12, 4, f"en:{g1}").get_json()
ok("попадание" in r["done"] and cbrow(g1)["hp"] == 3, "12 + 3 = 15 против КД 15 — попадание, урон 4")
before = state("Торин")
r = atk(9, 20, 6, torin).get_json()
after = state("Торин")
ok("критическое" in r["done"] and (after["hp"] if after["hp"] is not None else 99) < (before["hp"] if before.get("hp") is not None else 999),
   "20 — критическое попадание по герою, урон проходит")
last = q("SELECT gm_only, undo FROM log_entries WHERE undo IS NOT NULL ORDER BY id DESC LIMIT 1")[0]
ok(last["gm_only"] == 0, "атака по герою — строка всем, с отменой")
r = atk(9, 1, 6, torin).get_json()
ok("промах" in r["done"], "1 на к20 — всегда промах")

r = gm.post(f"/campaign/{cid}/tables/enc-city/apply", data={"csrf_token": gm.t, "roll": "1", "who": [torin, elara], "total": "0"}).get_json()
ok(r["ok"] and "заметили — " in r["done"] and "Торин" in r["done"] and "Элара" in r["done"], "низкий итог — заметили оба")
r = gm.post(f"/campaign/{cid}/tables/enc-city/apply", data={"csrf_token": gm.t, "roll": "1", "who": [torin], "total": "40"}).get_json()
ok("никто не заметил" in r["done"] and q("SELECT gm_only FROM log_entries ORDER BY id DESC LIMIT 1")[0]["gm_only"] == 1,
   "высокий итог — никто, строка только Мастеру")
ok(gm.post(f"/campaign/{cid}/tables/enc-city/apply", data={"csrf_token": gm.t, "roll": "1", "who": [torin]}).status_code == 400, "без итога — нельзя")

gm.post(f"/campaign/{cid}/tables/chase-wild/copy", data={"csrf_token": gm.t})
cp = q("SELECT * FROM random_tables WHERE src = 'chase-wild'")[0]
page = gm.get(f"/campaign/{cid}/tables/{cp['id']}/edit").get_data(as_text=True)
ok("Ловкость 10; 1к4 дробящий; 1к4 колющий" in page, "в редакторе копии — параметр спасброска текстом")

# ---------- безумие 56–65: ослеплён или оглох — на выбор ----------
gm.post(f"/campaign/{cid}/tables/madness-long/apply", data={"csrf_token": gm.t, "roll": "60", "who": [elara], "cond": "blinded", "dur": "2"})
ok(any(c["key"] == "blinded" for c in state("Элара")["conditions"]) and not any(c["key"] == "deafened" for c in state("Элара")["conditions"]),
   "выбрано «ослеплён» — ослеплён")
ok(any(m.get("me") == "Слепота" and m["t"] == "Не в себе" for m in state("Элара")["marks"]), "и метка с выбранным")
gm.post(f"/campaign/{cid}/tables/madness-long/apply", data={"csrf_token": gm.t, "roll": "60", "who": [torin], "dur": "2"})
ok(any(c["key"] == "deafened" for c in state("Торин")["conditions"]) and
   any(m.get("me") == "Глухота" for m in state("Торин")["marks"]), "без выбора — оглох (75%)")
gm.post(f"/campaign/{cid}/tables/madness-long/apply", data={"csrf_token": gm.t, "roll": "60", "who": [torin], "cond": "paralyzed", "dur": "2"})
ok(not any(c["key"] == "paralyzed" for c in state("Торин")["conditions"]), "чужое состояние не подставить")

# ---------- безделушки: вещь герою или в добычу ----------
ok(len(RD.TRINKET_NAMES_PHB) == len(RD.TRINKETS_PHB) and len(RD.TRINKET_NAMES) == len(RD.TRINKETS)
   and len(set(RD.TRINKET_NAMES_PHB)) == 100 and len(set(RD.TRINKET_NAMES)) == 50, "у каждой безделушки — своё короткое название")
ok(all(r["act"] and r["act"]["t"] == "item" for t in RD.tables() if t["key"] in ("trinkets", "trinkets-phb") for r in t["rows"]),
   "у всех строк обеих таблиц — действие «Вещь»")
ok(RT.parse_act("item", RT.act_param({"t": "item", "name": "Старый ключ"})) == {"t": "item", "name": "Старый ключ"}, "вещь переживает редактор")
items = lambda: q("SELECT name, data FROM items WHERE owner_kind = 'pc' AND owner_id = ?", (heroes["Элара"],))
n0 = len(items())
r = gm.post(f"/campaign/{cid}/tables/trinkets-phb/apply", data={"csrf_token": gm.t, "roll": "56", "to": "hero", "who": elara}).get_json()
got = items()
ok(r["ok"] and len(got) == n0 + 1 and got[-1]["name"] == "Старый ключ" and json.loads(got[-1]["data"])["notes"] == RD.TRINKETS_PHB[55],
   "«Выдать герою» — в инвентарь Элары «Старый ключ» с описанием строки")
ok(q("SELECT undo FROM log_entries WHERE undo IS NOT NULL ORDER BY id DESC LIMIT 1")[0]["undo"], "с отменой")
gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})
ok(len(items()) == n0, "«Отменить» забирает вещь")
ok(gm.post(f"/campaign/{cid}/tables/trinkets-phb/apply", data={"csrf_token": gm.t, "roll": "56", "to": "hero"}).status_code == 400, "без героя — нельзя")
r = gm.post(f"/campaign/{cid}/tables/trinkets/apply", data={"csrf_token": gm.t, "roll": "1", "to": "loot"}).get_json()
lt = q("SELECT name, data FROM loot WHERE campaign_id = ? ORDER BY id DESC LIMIT 1", (cid,))[0]
ok(r["ok"] and lt["name"] == RD.TRINKET_NAMES[0] and json.loads(lt["data"])["notes"] == RD.TRINKETS[0], "«В добычу» — в общую добычу с описанием")

# ---------- травмы и безумие: числа в расчётах ----------
from turntables import marks as M, tracker as TR, combat_rules as CR, turn_panel as TP
for nm in ("Торин", "Элара"):                 # чистый лист: без меток и состояний с прошлых проверок
    st_ = state(nm); st_.update(conditions=[], marks=[], exhaustion=0, hp=None, death={"s": 0, "f": 0})
    x("UPDATE character_state SET data = ? WHERE character_id = ?", (json.dumps(st_, ensure_ascii=False), heroes[nm]))


def sheet(name):
    with A.app.test_request_context():
        A.session["uid"] = 1
        ch = A.get_character(heroes[name])
        return {r["key"]: r for _, rows in A.check_sheet(ch, A.load_char_state(heroes[name]))["groups"] for r in rows}


def give(key, roll, who, **extra):
    return gm.post(f"/campaign/{cid}/tables/{key}/apply", data=dict({"csrf_token": gm.t, "roll": str(roll), "who": who}, **extra))


give("injuries", 1, torin)
m = next(m for m in state("Торин")["marks"] if m.get("sp") == "inj-eye")
ok(m["rf"] == "dis:sk:perception dis:atk:ranged" and m["src"] == "table:injuries", "травма «нет глаза» — метка с правилами")
sh = sheet("Торин")
ok("Травма: нет глаза" in sh["sk:perception"]["dis"] and "Травма: нет глаза" not in sh["sk:athletics"]["dis"], "окно проверки: помеха на Восприятие, не на Атлетику")
ok(M.attack_flags(state("Торин")["marks"], False, True) == [("dis", "Травма: нет глаза")] and not M.attack_flags(state("Торин")["marks"], True, False),
   "атака: помеха только дальнобойной")
reasons = CR.attack_reasons(set(), 0, set(), False, True, state("Торин")["marks"])
ok(any(r["side"] == "dis" and r["text"] == "Травма: нет глаза" for r in reasons), "в причинах окна атаки — «Травма: нет глаза»")
give("injuries", 1, torin)
ok(any(c["key"] == "blinded" for c in state("Торин")["conditions"]), "второй глаз — ослеплён")
give("injuries", 11, elara)
sh = sheet("Элара")
ok("Травма: ужасный шрам" in sh["sk:persuasion"]["dis"] and "Травма: ужасный шрам" in sh["sk:intimidation"]["adv"], "шрам: ▼ Убеждение, ▲ Запугивание")
give("madness-long", 70, elara, dur="3")
sh = sheet("Элара")
ok("Не в себе" in sh["sv:dex"]["dis"] and "Не в себе" in sh["ab:str"]["dis"] and "Не в себе" in sh["sk:acrobatics"]["dis"]
   and "Не в себе" not in sh["sv:wis"]["dis"], "дрожь: ▼ спасброски и проверки СИЛ и ЛОВ, не МДР")
dm = next(m for m in state("Элара")["marks"] if m.get("me") == "Дрожь")
ok(dm["mins"] == 1800, "долговременное безумие: 3 на 1к10 — 30 часов")
ok(give("madness-long", 70, elara).status_code == 400, "без срока безумие не дать")

# скорость: хромота −5, нет ноги — вдвое
give("injuries", 4, elara)
mv = TP.movement(30, [], set(), 0, state("Элара")["marks"])
ok(mv["ft"] == 25 and any("хромота" in ln for ln in mv["lines"]), "хромота: 30 → 25 фт. в ходе")
give("injuries", 3, elara)
ok(TP.movement(30, [], set(), 0, state("Элара")["marks"])["ft"] == 12, "и без ноги: (30 − 5) / 2 = 12")

# отдых: травмы остаются, кратковременное безумие уходит вместе с состоянием
gm.post(f"/campaign/{cid}/tables/madness-short/apply", data={"csrf_token": gm.t, "roll": "5", "who": [torin], "dur": "4"})
ok(any(c["key"] == "paralyzed" for c in state("Торин")["conditions"]), "кратковременное безумие: парализован")
st_ = state("Торин"); TR.short_rest(st_, TR.Ctx("Торин", hp_max=20, is_pc=True), [])
ok(not any(c["key"] == "paralyzed" for c in st_["conditions"]) and not any(m.get("sp") == "aff-mad" for m in st_["marks"])
   and any(m.get("sp") == "inj-eye" for m in st_["marks"]), "короткий отдых: безумие (4 мин.) прошло, травма осталась")
gm.post(f"/campaign/{cid}/tables/madness-short/apply", data={"csrf_token": gm.t, "roll": "5", "who": [torin], "dur": "9"})
st_ = state("Торин"); notes = []
TR.damage(st_, TR.Ctx("Торин", hp_max=40, is_pc=True), 3, notes)
ok(not any(c["key"] == "paralyzed" for c in st_["conditions"]) and any("в чувство" in n for n in notes), "урон приводит в чувство")
x("UPDATE campaigns SET world_time = 1000 WHERE id = ?", (cid,))
gm.post(f"/campaign/{cid}/tables/madness-short/apply", data={"csrf_token": gm.t, "roll": "95", "who": [torin], "dur": "2"})
mm = next(m for m in state("Торин")["marks"] if m.get("cnd") == "unconscious")
ok(mm["rounds"] == 20 and q("SELECT due FROM afflictions ORDER BY id DESC LIMIT 1")[0]["due"] == 1002, "2 минуты — 20 раундов; по часам мира закончится в 1002-ю минуту")
gm.post(f"/campaign/{cid}/time", data={"csrf_token": gm.t, "action": "add", "minutes": "2"})
ok(not any(c["key"] == "unconscious" for c in state("Торин")["conditions"]), "часы дошли — и состояние ушло")

# гноящаяся рана: −1 к максимуму на каждом долгом отдыхе, на 0 — смерть
give("injuries", 15, elara)
st_, cx = state("Элара"), TR.Ctx("Элара", hp_max=3, is_pc=True)
TR.long_rest(st_, cx, [])
ok(TR.max_hp(st_, cx) == 2, "долгий отдых: максимум 3 → 2")
TR.long_rest(st_, cx, []); notes = []
TR.long_rest(st_, cx, notes)
ok(st_["death"]["f"] == 3 and st_["hp"] == 0 and any("погибает" in n for n in notes), "максимум дошёл до 0 — смерть")

# напоминания в начале хода и после урона
give("injuries", 6, torin)
give("madness-long", 88, torin, dur="1")
hints = TR.turn_hints(state("Торин"), TR.Ctx("Торин", hp_max=40, is_pc=True), "start")["hints"]
ok(any("Внутренняя травма: перед действием" in h for h in hints), "в начале хода — «перед действием спасбросок ТЕЛ Сл 15»")
notes = []
TR.damage(state("Торин"), TR.Ctx("Торин", hp_max=40, is_pc=True), 2, notes)
ok(any("спасбросок Мудрости Сл 15" in n for n in notes), "урон — напоминание о спасброске МДР Сл 15 («Смятение»)")

# «×» Мастера на метке безумия снимает и состояние
gm.post(f"/campaign/{cid}/tables/madness-short/apply", data={"csrf_token": gm.t, "roll": "5", "who": [elara], "dur": "6"})
mm = next(m for m in state("Элара")["marks"] if m.get("cnd") == "paralyzed")
gm.post(f"/campaign/{cid}/mark/remove", data={"csrf_token": gm.t, "who": elara, "mark": mm["id"]}, headers={"X-Requested-With": "fetch"})
ok(not any(c["key"] == "paralyzed" for c in state("Элара")["conditions"]), "«×» на метке безумия снимает и «парализован»")
print("ALL OK")
