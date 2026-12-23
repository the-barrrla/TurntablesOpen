"""Действия существ со спасброском («Дыхание», «Ужасающее присутствие», «Атака крыльями») в окне «Действие».

Разбор текста — combat_rules.parse_monster_save: характеристика, Сл, «половина при успехе», урон с видом, состояние,
повторный спасбросок и срок. Окно «Действие» показывает такие действия и во вкладке «Умение» и само включает
спасбросок по области; панель хода и легендарные действия открывают окно сразу на «Умении». Спасбросок по области
накладывает состояние со сроком и повторным спасброском, которые задал Мастер (раньше — бессрочно)."""
import os
import json
import re

from common import *
import seed  # noqa: F401

from turntables import combat_rules as CR

# 1. разбор текста
BREATH = ("Огненное дыхание (перезарядка 5–6): Дракон выдыхает огонь 60-футовым конусом. Каждое существо в этой области "
          "должно совершить спасбросок Ловкости Сл 21, получая 63 (18к6) урона огнём при провале или половину этого урона при успехе.")
p = CR.parse_monster_save(BREATH)
ok(p and (p["ab"], p["dc"], p["half"], p["dmg"], p["avg"], p["dtype"], p["cond"]) == ("dex", 21, True, "18к6", 63, "огонь", ""),
   "дыхание: ЛОВ Сл 21, 18к6 огнём, половина при успехе")
FEAR = ("Все существа на выбор дракона в пределах 120 фт. должны преуспеть в спасброске Мудрости Сл 19, иначе станут испуганными "
        "на 1 минуту. Существо может повторять этот спасбросок в конце каждого своего хода, оканчивая эффект на себе при успехе.")
p = CR.parse_monster_save(FEAR)
ok((p["ab"], p["dc"], p["half"], p["dmg"], p["cond"], p["repeat"], p["dur"], p["rounds"]) == ("wis", 19, False, "", "frightened", True, "rounds", 10),
   "ужасающее присутствие: МДР Сл 19, испуган на 10 раундов, повторный спасбросок")
p = CR.parse_monster_save("Все существа в пределах 15 фт. должны преуспеть в спасброске Ловкости Сл 22, иначе получат дробящий урон "
                          "15 (2к6 + 8) и будут сбиты с ног.")
ok((p["dmg"], p["avg"], p["dtype"], p["half"], p["cond"]) == ("2к6+8", 15, "дробящий", False, "prone"), "атака крыльями: урон перед числом, сбит с ног")
ok(not CR.parse_monster_save("Все существа должны преуспеть в спасброске Ловкости Сл 19, иначе получат дробящий урон 13 (2к6 + 6) и будут сбиты "
                             "с ног. Затем дракон может взлететь на расстояние, не превышающее половину скорости полёта.")["half"],
   "«половину скорости полёта» — не «половина урона при успехе»")
p = CR.parse_monster_save("Цель должна преуспеть в спасброске Телосложения Сл 16, иначе станет ошеломлённой до конца следующего хода мумии.")
ok((p["cond"], p["dur"]) == ("stunned", "end"), "«до конца следующего хода» — срок до хода самого существа")
p = CR.parse_monster_save("Все существа в этой области должны преуспеть в спасброске Телосложения Сл 18, иначе потеряют сознание на 10 минут.")
ok((p["cond"], p["rounds"]) == ("unconscious", 100), "«потеряют сознание на 10 минут» — без сознания, 100 раундов")
p = CR.parse_monster_save("Цель должна совершить спасбросок Телосложения Сл 15, получая 32 (5к10 + 5) урона психической энергией при провале "
                          "или половину этого урона при успехе. Максимум хитов цели уменьшается на количество, равное полученному урону.")
ok((p["dmg"], p["dtype"], p["extra"]) == ("5к10+5", "психический", []), "психическая энергия — вид урона; уменьшение максимума хитов — не урон")
p = CR.parse_monster_save("Каждый в этой области — спасбросок Ловкости Сл 18: 31 (7к8) урона огнём плюс 5 (1к10) урона ядом при провале, половина урона при "
                          "успехе. Проваливший горит: в начале каждого своего хода 5 (1к10) урона огнём.")
ok((p["dmg"], [x["dice"] for x in p["extra"]]) == ("7к8", ["1к10"]), "урон из следующих фраз (горение, проглоченные) к броску не прибавляется")
ok(CR.parse_monster_save("Укус: Рукопашная атака оружием: +5 к попаданию, досягаемость 5 фт., одна цель. Попадание: 7 (1к10 + 2) колющего "
                         "урона, и цель должна преуспеть в спасброске Телосложения Сл 11, иначе станет отравленной.") is None,
   "атака со спасброском после попадания — это атака, а не спасбросок по области")
ok(CR.parse_monster_save("Скимитар: +4 к попаданию") is None and CR.parse_monster_save("") is None, "без спасброска — ничего")

# все существа бестиария: у действий со спасброском всегда есть характеристика и Сл, у урона — вид.
# Вид по выбору («урона выбранного вида») разбор не угадывает: поле остаётся пустым, его впишет Мастер
pairs = [(CR.parse_monster_save(a.get("l")), a.get("l") or "") for m in A.bestiary.SRD for part in ("actions", "legendary", "reactions") for a in m.get(part) or []]
pairs = [(s, l) for s, l in pairs if s]
saves = [s for s, _ in pairs]
ok(len(saves) >= 160 and all(s["ab"] and 8 <= s["dc"] <= 30 for s in saves), f"бестиарий: {len(saves)} действий со спасброском разобраны")
ok(all(set(s) == set(CR.parse_monster_save(FEAR)) for s in saves), "у каждого разбора — все поля, даже без урона")
dmg = [(s, l) for s, l in pairs if s["dmg"]]
ok(len(dmg) >= 80 and all(bool(s["dtype"]) != ("урона выбранного вида" in l) for s, l in dmg), f"у {len(dmg)} из них урон — и у каждого вид урона, кроме вида по выбору")
ok(sum(bool(s["cond"]) for s in saves) >= 80, "состояния найдены")

# 2. свой враг в бою: окно «Действие», панель хода, легендарное действие
gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
gm.post("/bestiary/new", data={
    "csrf_token": gm.t, "name": "Пепельный змей", "size": "Большой", "hp": "90", "ac": "16", "cr": "6",
    "ab0": "18", "ab1": "12", "ab2": "16", "ab3": "8", "ab4": "12", "ab5": "14",
    "traits": "Легендарное сопротивление (1/день): Если змей проваливает спасбросок, он может вместо этого преуспеть.",
    "actions": "Укус: Рукопашная атака оружием: +7 к попаданию, досягаемость 10 фт., одна цель. Попадание: 15 (2к10 + 4) колющего урона.\n"
               "Дыхание (перезарядка 5–6): Змей выдыхает пепел 30-футовым конусом. Каждое существо в этой области совершает спасбросок "
               "Ловкости Сл 14, получая 35 (10к6) урона огнём при провале или половину этого урона при успехе.\n"
               "Ужасающее присутствие: Все существа в пределах 60 фт. должны преуспеть в спасброске Мудрости Сл 13, иначе станут испуганными "
               "на 1 минуту. Существо может повторять этот спасбросок в конце каждого своего хода.",
    "legendary": "Удар хвостом (стоит 2 действия): Все существа в пределах 10 фт. должны преуспеть в спасброске Ловкости Сл 15, иначе получат "
                 "дробящий урон 11 (2к6 + 4) и будут сбиты с ног."})
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin],
                                         "enemies": json.dumps([{"enemy_pick": "Пепельный змей", "enemy_count": "1", "hp_mode": "std"}],
                                                               ensure_ascii=False)})
snake = q("SELECT id FROM combatants WHERE kind='enemy'")[0]["id"]
en = f"en:{snake}"
with A.app.test_request_context():
    acts = A.actor_options(en, cid)["monster_actions"]
names = [a_["name"] for a_ in acts]
ok(names[:3] == ["Укус", "Дыхание (перезарядка 5–6)", "Ужасающее присутствие"] and not acts[0]["save"] and acts[1]["save"]["dc"] == 14,
   "у действий существа — разобранный спасбросок (у укуса — нет)")

h = gm.get(f"/campaign/{cid}/action?actor={en}").get_data(as_text=True)
ok('data-sel="src-monster" data-v="2"' in h and 'id="src-monster"' in h and "<b>Действия</b>" in h, "действия существа — плитками на одной вкладке «Действия», вместе с «Дыханием»")
opt = re.search(r'<option value="2"[^>]*data-save=\'([^\']+)\'[^>]*>Дыхание \(перезарядка 5–6\) \(спасбросок\)</option>', h)
ok(opt and json.loads(opt.group(1).replace("&#34;", '"'))["dmg"] == "10к6", "у «Дыхания» в списке — пометка «(спасбросок)» и числа для подстановки")
ok("function monsterSave" in open(os.path.join(os.path.dirname(A.__file__), "static", "action-form.js"), encoding="utf-8").read(), "окно само заполняет спасбросок")
ok(re.search(r'<option value="1"[^>]*data-hint="[^"]*"\s*>Укус</option>', h), "у укуса — обычная атака, без спасброска")

tp = gm.get(f"/campaign/{cid}/turn/panel?actor={en}").get_json()
links = {x_["name"]: x_["href"] for g in tp["groups"].values() for x_ in g if x_.get("href")}
ok("ty=feature" in links["Дыхание (перезарядка 5–6)"] and "ty=attack" in links["Укус"],
   "панель хода: «Дыхание» открывает «Умение», «Укус» — «Атаку»")

r = gm.post(f"/campaign/{cid}/combat/legend", data={"csrf_token": gm.t, "cb": snake, "use": "0"})
loc = r.headers.get("Location", "")
ok(r.status_code == 302 and "ty=feature" in loc and ("pick=src-monster%3D4" in loc or "pick=src-monster=4" in loc),
   "легендарный «Удар хвостом» со спасброском — окно на «Умении»: " + loc[:160])

# 3. запись: дыхание — урон после спасбросков; ужасающее присутствие — испуган на 10 раундов с повторным спасброском
hp_t = lambda: json.loads((q("SELECT data FROM character_state WHERE character_id=?", (torin,)) or [{"data": "{}"}])[0]["data"])
r = gm.post(f"/campaign/{cid}/action", data={"csrf_token": gm.t, "actor": en, "type": "feature", "src_sel": "src-monster=2",
                                            "desc": "Дыхание (перезарядка 5–6)", "econ": "action", "effect": "damage", "amount": "35",
                                            "dtype": "огонь", "gs_on": "1", "gs_ab": "dex", "gs_dc": "14", "gs_half": "1", "target": [f"pc:{torin}"]})
gid = q("SELECT id FROM group_saves ORDER BY id DESC")[0]["id"]
gs = json.loads(q("SELECT data FROM group_saves WHERE id=?", (gid,))[0]["data"])
ok(r.status_code == 302 and gs["ab"] == "dex" and gs["dc"] == 14 and gs["half"] and gs["parts"][0]["n"] == 35 and "cond_opt" not in gs,
   "дыхание записано как спасбросок ЛОВ Сл 14 с уроном 35 огнём")
gm.post(f"/gsave/{gid}/gm", data={"csrf_token": gm.t, "action": "fail", "row": f"pc:{torin}"})
gm.post(f"/gsave/{gid}/gm", data={"csrf_token": gm.t, "action": "apply"})
ok(q("SELECT status FROM group_saves WHERE id=?", (gid,))[0]["status"] == "applied", "Мастер отметил провал и применил")

r = gm.post(f"/campaign/{cid}/action", data={"csrf_token": gm.t, "actor": en, "type": "feature", "src_sel": "src-monster=3",
                                            "desc": "Ужасающее присутствие", "econ": "action", "effect": "none",
                                            "gs_on": "1", "gs_ab": "wis", "gs_dc": "13", "cond": "frightened", "cond_dur": "rounds",
                                            "cond_rounds": "10", "cond_save_ab": "wis", "cond_save_dc": "13", "cond_save_when": "end",
                                            "target": [f"pc:{torin}"]})
gid = q("SELECT id FROM group_saves ORDER BY id DESC")[0]["id"]
gs = json.loads(q("SELECT data FROM group_saves WHERE id=?", (gid,))[0]["data"])
ok(gs["cond"] == "frightened" and gs["cond_opt"]["rounds"] == 10 and gs["cond_opt"]["save"] == {"ab": "wis", "dc": 13, "when": "end"},
   "у спасброска по области запомнены срок состояния и повторный спасбросок")
gm.post(f"/gsave/{gid}/gm", data={"csrf_token": gm.t, "action": "fail", "row": f"pc:{torin}"})
gm.post(f"/gsave/{gid}/gm", data={"csrf_token": gm.t, "action": "apply"})
c = next((x_ for x_ in hp_t().get("conditions") or [] if x_["key"] == "frightened"), None)
ok(c and c.get("rounds") == 10 and (c.get("save") or {}).get("dc") == 13, f"Торин испуган на 10 раундов, повторный спасбросок МДР Сл 13: {c}")

# 4. срок «до конца следующего хода существа» через спасбросок по области
r = gm.post(f"/campaign/{cid}/action", data={"csrf_token": gm.t, "actor": en, "type": "feature", "desc": "Оглушающий рёв", "econ": "action",
                                            "effect": "none", "gs_on": "1", "gs_ab": "con", "gs_dc": "13", "cond": "stunned", "cond_dur": "end",
                                            "target": [f"pc:{torin}"]})
gid = q("SELECT id FROM group_saves ORDER BY id DESC")[0]["id"]
gm.post(f"/gsave/{gid}/gm", data={"csrf_token": gm.t, "action": "fail", "row": f"pc:{torin}"})
gm.post(f"/gsave/{gid}/gm", data={"csrf_token": gm.t, "action": "apply"})
c = next((x_ for x_ in hp_t().get("conditions") or [] if x_["key"] == "stunned"), None)
ok(c and (c.get("until") or {}).get("who") == f"cb:{snake}" and c["until"]["when"] == "end", f"ошеломлён до конца следующего хода змея: {c}")

# 5. анимация: «Дыхание», записанное «Умением», — ролик дыхания существа
from turntables import fx_hits  # noqa: E402
ok(fx_hits.resolve("src-monster=2", "feature", "огонь", monster_names=names)[:2] == ("n", "breath"), "«Дыхание» умением — ролик дыхания")
print("ALL OK")
