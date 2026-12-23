"""«Критический удар» в настройках кампании: кости дважды (по умолчанию), «максимум + бросок», «удвоить итог».

Сайт кости не бросает: в двух последних вариантах человек вписывает обычный бросок, максимум или удвоение считает сервер —
до сопротивлений цели, одинаково в окне «Действие», в предпросмотре Мастера и в атаках из таблиц случайностей."""
import json

from common import *
import seed  # noqa: F401

from turntables import combat_rules as CR
from turntables import turn_panel as TP

# ---------- правила без базы ----------
ok(CR.crit_max("1к4+4") == 4 and CR.crit_max("2к6 огонь + 1к8") == 20 and CR.crit_max("7") == 0, "максимум костей — без модификатора")
ok([CR.crit_total(7, m, 4) for m in TP.CRIT_MODES] == [7, 11, 14], "кинжал: выпало 3, мод. +4 → 7 готовое, 7 + 4 = 11, 7 × 2 = 14")
ok(TP.rules_from("{}")["crit"] == "dice" and TP.rules_from('{"crit": "x"}')["crit"] == "dice" and TP.rules_from('{"crit": true}')["crit"] == "dice",
   "по умолчанию и при мусоре — по правилам")

gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
c0 = q("SELECT * FROM campaigns WHERE id=?", (cid,))[0]
dagger = x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, 'Кинжал', 'weapon', 1, 1, ?, 0, ?)",
           (torin, json.dumps({"equipped": True, "srd": "dagger", "damage": "1к4", "dtype": "колющий", "props": ["finesse", "light", "thrown"]},
                              ensure_ascii=False), A.now()))


def mode(m):
    r = gm.post(f"/campaign/{cid}/edit", data={"csrf_token": gm.t, "name": c0["name"], "number": str(c0["number"]), "status": "current",
                                               "combat_rules_form": "1", "cb_ask_reactions": "1", "cb_crit": m})
    ok(r.status_code == 302 and json.loads(q("SELECT combat_rules FROM campaigns WHERE id=?", (cid,))[0]["combat_rules"])["crit"] == m, f"настройка сохраняется: {m}")


gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin],
                                         "enemies": json.dumps([{"enemy_pick": "Гоблин", "enemy_count": "1", "hp_mode": "std"}])})
g1 = q("SELECT id FROM combatants WHERE kind='enemy'")[0]["id"]
x("UPDATE combatants SET hp=500, hp_max=500 WHERE id=?", (g1,))
ACT = f"/campaign/{cid}/action"


def hp():
    return q("SELECT hp FROM combatants WHERE id=?", (g1,))[0]["hp"]


def roll(d1):
    j = pl.post(f"/campaign/{cid}/attack/roll", data={"csrf_token": pl.t, "actor": f"pc:{torin}", "target": f"en:{g1}", "src": f"src-weapon={dagger}",
                                                      "d1": d1}).get_json()
    ok(j["ok"] and j["hit"], f"попадание, к20 {d1}")
    return j


def hit(j, c=pl, **kw):
    """Сколько хитов сняла запись действия."""
    was = hp()
    d = {"csrf_token": c.t, "actor": f"pc:{torin}", "type": "attack", "src_sel": f"src-weapon={dagger}", "desc": "Удар: Кинжал", "econ": "free",
         "effect": "damage", "dtype": "колющий"}
    if j:
        d["atk_id"] = str(j["id"])
    d.update(kw)
    ok(c.post(ACT, data=d).status_code == 302, "записано")
    return was - hp()


# ---------- по умолчанию: всё как было ----------
page = pl.get(f"{ACT}?actor=pc:{torin}").get_data(as_text=True)
ok('data-crit="dice"' in page, "окно «Действие» знает правило кампании")
j = roll("20")
ok(j["crit"] and j["dmg"].startswith("Удвойте кости: 1к4") and "2к4" in j["dmg"], "по правилам: подсказка «удвойте кости»")
ok(hit(j, amount="9", crit="1", crit_max="4") == 9, "по правилам: число готовое, сайт его не меняет")
ok("Критический удар:" not in "\n".join(r["text"] for r in q("SELECT text FROM log_entries")), "лишней строки в логе нет")

# ---------- максимум + бросок ----------
mode("max")
ok('data-crit="max"' in pl.get(f"{ACT}?actor=pc:{torin}").get_data(as_text=True), "окно «Действие» — с новым правилом")
i = pl.get(f"/campaign/{cid}/attack/info?actor=pc:{torin}&target=en:{g1}&src=src-weapon={dagger}").get_json()
ok(i["crit"] == {"mode": "max", "max": 4, "extra": 0, "vers": 0}, "сведения об атаке: максимум костей кинжала — 4")
j = roll("20")
ok(j["crit"] and "Удвойте" not in j["dmg"] and "максимум костей" in j["dmg"] and "2к4" not in j["dmg"], f"подсказка: {j['dmg']}")
ok(hit(j, amount="7", crit="1", crit_max="4") == 11, "7 + 4 = 11")
ok("Критический удар: 7 + 4 (максимум костей) = 11." in q("SELECT text FROM log_entries WHERE gm_only=1 ORDER BY id DESC")[0]["text"], "Мастеру — расчёт")
ok(hit(roll("20"), amount="7", crit="1", crit_max="4", part_n="10", part_cm="18", part_dt="колющий") == 7 + 4 + 10 + 18, "Скрытая атака 3к6: свой максимум")
ok(hit(roll("15"), amount="7", crit_max="4") == 7, "обычное попадание — без прибавки")
ok(hit(None, amount="7", crit="1", crit_max="4", target=f"en:{g1}") == 11, "без броска, галочкой «критический удар» — так же")
ok(hit(None, target=f"en:{g1}", crit="1", crit_max="4", **{f"amt_en:{g1}": "5"}) == 9, "своё число у цели — тоже с максимумом")
ok(hit(None, amount="7", crit="1", crit_max="4", part_n="", part_cm="18", part_dt="яд", target=f"en:{g1}") == 11, "пустая строка урона максимума не даёт")

# ---------- удвоить итог ----------
mode("double")
j = roll("20")
ok("удвоит итог" in j["dmg"], f"подсказка: {j['dmg']}")
ok(hit(j, amount="7", crit="1") == 14, "7 × 2 = 14")
ok(hit(roll("20"), amount="7", part_n="3", part_cm="", part_dt="огонь", crit="1") == 20, "удваиваются все виды урона")
ok(hit(None, target=f"en:{g1}", crit="1", type="feature", amount="6") == 12, "умение с галочкой крита — так же")
ok(hit(roll("15"), amount="7") == 7, "обычное попадание не удваивается")
d = {"csrf_token": gm.t, "actor": f"pc:{torin}", "type": "attack", "effect": "damage", "amount": "7", "dtype": "колющий", "crit": "1",
     "target": f"en:{g1}", "src_sel": f"src-weapon={dagger}"}
ok(gm.post(f"/campaign/{cid}/damage/preview", data=d).get_json()["rows"][f"en:{g1}"]["total"] == 14, "предпросмотр Мастера считает так же")

# сопротивление цели — после крита
x("UPDATE character_state SET data=json_set(data, '$.toggles', json(?)) WHERE character_id=?", ('{"rage": true}', torin))
r = gm.post(f"/campaign/{cid}/damage/preview", data=dict(d, actor=f"en:{g1}", target=f"pc:{torin}", src_sel="")).get_json()["rows"][f"pc:{torin}"]
ok(r["total"] == 7, f"7 × 2 = 14, сопротивление → 7: {r['text']}")

# ---------- «Откуда это число», ширма, таблицы ----------
sheet = pl.get(f"/character/{torin}").get_data(as_text=True)
ok("итог удваивается (правило кампании)" in sheet, "лист: в объяснении урона — как считать крит")
ok("итог удваивается вместе с модификатором" in gm.get("/ref/rules/attack").get_data(as_text=True), "ширма: пометка о правиле кампании")
ok('crit: "double"' in pl.get(f"/campaign/{cid}/party").get_data(as_text=True), "окно броска по тексту знает правило")

mode("max")
from turntables import random_tables_data as RD  # noqa: E402
found = next(((t["key"], r) for t in RD.tables() for r in t["rows"] if (r["act"] or {}).get("t") == "attack"), None)
ok(found is not None, "есть строка таблицы с атакой")
key, row = found
dm = row["act"]["dmg"]
was = json.loads(q("SELECT state FROM combatants WHERE id=?", (g1,))[0]["state"] or "{}") and hp()
r = gm.post(f"/campaign/{cid}/tables/{key}/apply", data=dict({"csrf_token": gm.t, "roll": str(row["lo"]), "who": f"en:{g1}", "d20": "20"},
                                                             **{f"dmg_{i}": "3" for i in range(len(dm))})).get_json()
want = sum(3 + CR.crit_max(p["dice"]) for p in dm)
ok(r["ok"] and hp() == was - want, f"атака из таблицы, крит: {r.get('done') or r}")

# ---------- заклинание с броском атаки: та же галочка ----------
import re  # noqa: E402

elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]
hero = json.loads(q("SELECT data FROM characters WHERE id=?", (elara,))[0]["data"])
hero.update({"level": 5, "spell_ids": ["fire-bolt", "booming-blade", "fireball", "ray-of-sickness"], "prepared_ids": ["fireball", "ray-of-sickness"]})
x("UPDATE characters SET data=? WHERE id=?", (json.dumps(hero, ensure_ascii=False), elara))
gm.post("/spell/fire-bolt/numbers", data={"csrf_token": gm.t, "action": "check"})
html = gm.get(f"{ACT}?actor=pc:{elara}").get_data(as_text=True)
can = {s["id"]: s["crit"] for s in json.loads(re.search(r"\bSP = (\[.*?\]);\n", html).group(1))}
ok(can["fire-bolt"] and can["ray-of-sickness"] and can["booming-blade"] and not can["fireball"],
   f"крит — у заклинаний с броском атаки, у «Огненного шара» его нет: {can}")
ok('<input type="checkbox" name="crit" value="1"><span>Критический удар</span>' in html, "крит можно отметить и у заклинаний")
bolt = {"actor": f"pc:{elara}", "type": "spell", "src_sel": "src-spell=fire-bolt", "desc": "Огненный снаряд", "dtype": "огонь", "target": f"en:{g1}"}
ok(hit(None, gm, **bolt, amount="6", crit="1", crit_max="10") == 16, "максимум + бросок: 6 + 10 = 16")
ok(hit(None, gm, **bolt, amount="6") == 6, "без галочки — просто урон")
mode("double")
ok(hit(None, gm, **bolt, amount="6", crit="1") == 12, "удвоить итог: 6 × 2 = 12")
mode("dice")
ok(hit(None, gm, **bolt, amount="11", crit="1") == 11, "по правилам: число готовое")

ok("правило кампании" not in pl.get(f"/character/{torin}").get_data(as_text=True), "по правилам — лист без пометок")
print("ALL OK")
