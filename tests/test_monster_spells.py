"""Заклинания врагов из статблока (turntables/monster_spells.py).

«Использование заклинаний» и «Врождённое колдовство» — у существ бестиария (список отдельной особенностью) и у своего
врага (всё одной строкой, заготовка в форме) — становятся заклинаниями врага в бою: в окне «Действие» они первыми во
вкладке «Заклинание», Сл и бонус атаки — из статблока, ячейки тратятся по кругам, «N/день» — счётчиком, заговоры и
«неограниченно» — без трат. Панель «Мой ход» показывает их с остатком. Форма своего врага подсказывает, что узнано,
и предлагает название из справочника при опечатке."""
import json
import re

from common import *
import seed  # noqa: F401

from turntables import monster_spells as MS
from turntables import tracker

SRD = {m["id"]: m for m in A.bestiary.SRD}

# 1. бестиарий
mage = MS.parse(SRD["mage"])
ok((mage["ability"], mage["dc"], mage["attack"], mage["level"]) == ("int", 14, "+6", 9), "маг: ИНТ, Сл 14, +6, заклинатель 9 уровня")
ok(mage["slots"] == {1: 4, 2: 3, 3: 3, 4: 3, 5: 1}, f"маг: ячейки по кругам {mage['slots']}")
fb = next(s for s in mage["spells"] if s["id"] == "fireball")
ok(fb["use"] == "slot" and fb["level"] == 3 and next(s for s in mage["spells"] if s["id"] == "fire-bolt")["use"] == "will",
   "огненный шар — ячейкой 3 круга, огненный снаряд — заговор")
dj = {s["id"]: s for s in MS.parse(SRD["djinni"])["spells"]}
ok(dj["thunderwave"]["use"] == "will" and dj["tongues"]["per_day"] == 3 and dj["plane-shift"]["per_day"] == 1, "джинн: неограниченно, 3/день и 1/день")
ok(dj["detect-evil-and-good"]["use"] == "will" and dj["create-food-and-water"]["per_day"] == 3, "«обнаружение зла и добра» — одно заклинание, не два")
me = MS.parse(SRD["ice-mephit"])
ok([(s["id"], s["use"], s["per_day"]) for s in me["spells"]] == [("fog-cloud", "day", 1)] and me["dc"] is None,
   "ледяной мефит: «Врождённое колдовство (1/день)» — туманное облако 1/день")
am = {s["id"]: s for s in MS.parse(SRD["archmage"])["spells"]}
ok(am["disguise-self"]["use"] == "will" and am["invisibility"]["use"] == "will" and am["time-stop"]["level"] == 9,
   "архимаг: «неограниченно накладывать маскировку и невидимость» и ячейки до 9 круга")
casters = [(mid, MS.parse(m)) for mid, m in SRD.items() if MS.spell_blocks(m)]
ok(len(casters) >= 36 and all(p and p["spells"] for _, p in casters), f"бестиарий: все {len(casters)} заклинателей разобраны")
ok(not [mid for mid, p in casters if p["unknown"]], "у существ бестиария все заклинания найдены в справочнике")

# 2. свой враг: одна строка, опечатки, второй блок
LINE = ("Использование заклинаний: Пепельный жрец является заклинателем 5-го уровня. Его базовой характеристикой является Мудрость "
        "(Сл спасброска от заклинания 13, +5 к попаданию атаками заклинаниями). Заговоры (неограниченно): священное пламя, свет; "
        "1 уровень (4 ячейки): лечение ран, щит веры; 3 уровень (2 ячейки): огненный шар, огненый шар")
INNATE = ("Врождённое колдовство: Базовой характеристикой существа является Харизма. Неограниченно: тьма; "
          "1/день каждое: туманный шаг, защита от добра и зла")
r = MS.form_report(LINE + "\n" + INNATE)
names = {s["name"]: s for s in r["spells"]}
ok((r["dc"], r["attack"], r["ability"], r["slots"]) == (13, "+5", "wis", {1: 4, 3: 2}), "своя строка: Сл 13, +5, МДР, ячейки 1 и 3 круга")
ok(names["Огненный шар"]["use"] == "slot" and names["Туманный шаг"]["per_day"] == 1 and names["Тьма"]["use"] == "will",
   "второй блок «Врождённое колдовство» тоже читается")
ok({"name": "огненый шар", "maybe": "Огненный шар"} in r["unknown"], "опечатка: «огненый шар» — может, «Огненный шар»?")
ok({"name": "защита от добра и зла", "maybe": "Защита от зла и добра"} in r["unknown"], "слова в другом порядке — подсказка названия")
ok(MS.form_report("Сопротивление магии: преимущество на спасброски от заклинаний.") is None, "без колдовства — ничего")

# 3. траты в состоянии врага
st = tracker.normalize({"slots_used": {"3": 1}})
sp, slots, sa = MS.cast_info(MS.parse({"traits": [{"n": "Использование заклинаний", "l": LINE.split(": ", 1)[1]},
                                                   {"n": "Врождённое колдовство", "l": INNATE.split(": ", 1)[1]}]}), st)
ok({x["level"]: (x["max"], x["used"]) for x in slots} == {1: (4, 0), 3: (2, 1)} and sa == {"ability": "Мудрость", "dc": 13, "attack": "+5"},
   "ячейки с потраченными и Сл/атака для окна")
byid = {x["id"]: x for x in sp}
ok(byid["fireball"]["note"] == "3 круг, свободно ячеек: 1" and byid["sacred-flame"]["note"] == "заговор" and byid["misty-step"]["note"] == "1/день, осталось 1",
   "подписи: «3 круг, свободно ячеек: 1», «заговор», «1/день, осталось 1»")
ok(MS.spend_day(st, byid["misty-step"])[0] and MS.spend_day(st, byid["misty-step"])[1] == "«Туманный шаг»: 1/день — на сегодня всё.",
   "«N/день»: второй раз — «на сегодня всё»")

# 4. бой
gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
rr = gm.post("/bestiary/spells-check", data={"csrf_token": gm.t, "traits": LINE})
ok(rr.get_json()["dc"] == 13 and rr.get_json()["unknown"] == [{"name": "огненый шар", "maybe": "Огненный шар"}], "проверка строки в форме своего врага")
ok(pl.post("/bestiary/spells-check", data={"csrf_token": pl.t, "traits": LINE}).status_code in (302, 403), "игроку проверка недоступна")

# «+ заклинание»: список для поиска — справочник на момент показа формы (свои заклинания Мастера меняют его на лету)
from turntables import bestiary, dnd_data
fb = next(x for x in bestiary.form_hints()["spell"] if x["v"] == "Огненный шар")
ok(fb == {"v": "Огненный шар", "a": ["Fireball"], "note": "3 круг", "lv": 3}, f"пункт списка: {fb}")
orig = dnd_data.SPELLS_BY_ID
dnd_data.SPELLS_BY_ID = dict(orig, **{"my-ash": {"id": "my-ash", "name": "Пепельный вихрь", "en": "", "aliases": [], "level": 0}})
try:
    ok(any(x["v"] == "Пепельный вихрь" and x["note"] == "заговор" for x in bestiary.form_hints()["spell"]), "своё заклинание Мастера — в списке")
finally:
    dnd_data.SPELLS_BY_ID = orig
h = gm.get("/bestiary/new").get_data(as_text=True)
names = [x["v"] for x in json.loads(re.search(r'id="mon-suggest">(.*?)</script>', h, re.S).group(1))["spell"]]
ok('class="mon-sp-toggle"' in h and 'data-suggest="spell"' in h and "Огненный шар" in names and len(names) > 300,
   f"в форме — «+ заклинание» и список справочника ({len(names)})")
gm.post("/bestiary/new", data={"csrf_token": gm.t, "name": "Пепельный жрец", "size": "Средний", "hp": "60", "ac": "13", "cr": "5",
                               "ab0": "10", "ab1": "12", "ab2": "14", "ab3": "10", "ab4": "16", "ab5": "12",
                               "traits": LINE.replace(", огненый шар", "") + "\n" + INNATE.replace(", защита от добра и зла", ""),
                               "actions": "Посох: Рукопашная атака оружием: +3 к попаданию, досягаемость 5 фт., одна цель. Попадание: 4 (1к6 + 1) дробящего урона."})
for sid in ("fireball", "fire-bolt"):           # числа заклинаний проверены Мастером — окно подставит их
    with A.app.app_context():
        auto = A.spell_numbers(sid)["auto"]
    x("INSERT OR REPLACE INTO spell_numbers (spell_id, data, checked, updated_at) VALUES (?, ?, 1, '')", (sid, json.dumps(auto)))
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin],
                                         "enemies": json.dumps([{"enemy_pick": "Пепельный жрец", "enemy_count": "1", "hp_mode": "std"},
                                                                {"enemy_pick": "Маг", "enemy_count": "1", "hp_mode": "std"}], ensure_ascii=False)})
E = {r_["name"]: r_["id"] for r_ in q("SELECT id, name FROM combatants WHERE kind='enemy'")}
priest, magus = E["Пепельный жрец"], E["Маг"]
en = f"en:{priest}"
with A.app.test_request_context():
    o = A.actor_options(f"en:{magus}", cid)
ok(o["spell_attack"]["dc"] == 14 and any(s_["id"] == "cone-of-cold" for s_ in o["spells"]) and o["slots"][-1] == {"level": 5, "max": 1, "used": 0},
   "Маг из бестиария в бою: Сл 14, «Конус холода», ячейка 5 круга")

h = gm.get(f"/campaign/{cid}/action?actor={en}").get_data(as_text=True)
ok(0 < h.find('data-sel="src-spell" data-v="fireball"') < h.find("<summary>Сайт применяет сам"), "во вкладке «Заклинание» — сначала заклинания существа")
ok(re.search(r'<option value="fireball"[^>]*>Огненный шар \(3 круг, свободно ячеек: 2\)</option>', h), "«Огненный шар (3 круг, свободно ячеек: 2)»")
ok(re.search(r'<option value="misty-step"[^>]*>Туманный шаг \(1/день, осталось 1\)</option>', h), "«Туманный шаг (1/день, осталось 1)»")
ok("Атака заклинанием +5 | Сл спасброска 13" in h and 'name="gs_dc" id="gs_dc" type="number" min="1" max="40" inputmode="numeric" value="13"' in h,
   "Сл и атака заклинаний жреца — в окне и в спасброске целей")
ok(re.search(r'<select name="slot" id="slot"[^>]*>\s*<option value="">не тратить</option>\s*<option value="1"[^>]*>1 круг \(свободно 4\)</option>\s*<option value="3"[^>]*>3 круг \(свободно 2\)</option>', h),
   "у врага — выбор ячейки его кругов")
spj = json.loads(re.search(r"SP = (\[.*?\]);", h).group(1))
fbj = next(s_ for s_ in spj if s_["id"] == "fireball")
ok(fbj["nums"] and fbj["nums"]["dmg"] == "8к6" and next(s_ for s_ in spj if s_["id"] == "misty-step")["ways"][0]["slot"] == "",
   "числа «Огненного шара» подставятся; «Туманный шаг» — без ячейки")
ok("clvl: 5," in h, "заговоры усиливаются по уровню заклинателя врага (5)")

tp = gm.get(f"/campaign/{cid}/turn/panel?actor={en}").get_json()
items = {x_["name"]: x_ for g in tp["groups"].values() for x_ in g}
ok(items["Огненный шар"]["sub"] == "3 круг, свободно ячеек: 2" and "ty=spell" in items["Огненный шар"]["href"] and items["Туманный шаг"]["ok"],
   "панель «Мой ход»: заклинания врага с остатком")

state = lambda: json.loads(q("SELECT state FROM combatants WHERE id=?", (priest,))[0]["state"] or "{}")
fire = {"csrf_token": gm.t, "actor": en, "type": "spell", "src_sel": "src-spell=fireball", "desc": "Огненный шар", "econ": "action",
        "slot": "3", "effect": "damage", "amount": "28", "dtype": "огонь", "gs_on": "1", "gs_ab": "dex", "gs_half": "1", "target": [f"pc:{torin}"]}
r = gm.post(f"/campaign/{cid}/action", data=fire)
gs = json.loads(q("SELECT data FROM group_saves ORDER BY id DESC")[0]["data"])
ok(r.status_code == 302 and state()["slots_used"] == {"3": 1} and gs["dc"] == 13, "«Огненный шар»: ячейка 3 круга потрачена, спасбросок Сл 13 из статблока")
line = q("SELECT text FROM log_entries WHERE kind='action' ORDER BY id DESC")[0]["text"]
ok("ячейка 3 круга" in line, f"в логе — трата ячейки: {line}")
gm.post(f"/gsave/{q('SELECT id FROM group_saves ORDER BY id DESC')[0]['id']}/gm", data={"csrf_token": gm.t, "action": "cancel"})
gm.post(f"/campaign/{cid}/action", data=dict(fire, gs_on=""))
n_log = len(q("SELECT id FROM log_entries WHERE kind='action'"))
r = gm.post(f"/campaign/{cid}/action", data=dict(fire, gs_on=""))
ok(state()["slots_used"] == {"3": 2} and len(q("SELECT id FROM log_entries WHERE kind='action'")) == n_log,
   "ячейки 3 круга кончились — третий «Огненный шар» не записан")

step = {"csrf_token": gm.t, "actor": en, "type": "spell", "src_sel": "src-spell=misty-step", "desc": "Туманный шаг", "econ": "bonus",
        "cast_way": "free", "effect": "none"}
gm.post(f"/campaign/{cid}/action", data=step)
res = {x_["key"]: x_ for x_ in state()["resources"]}
ok(res["msp:misty-step"]["cur"] == 0 and state()["slots_used"] == {"3": 2}, "«Туманный шаг» 1/день: счётчик 0, ячейки не тронуты")
n_log = len(q("SELECT id FROM log_entries WHERE kind='action'"))
gm.post(f"/campaign/{cid}/action", data=step)
ok(len(q("SELECT id FROM log_entries WHERE kind='action'")) == n_log, "второй раз за день — не записан")
gm.post(f"/campaign/{cid}/action", data={"csrf_token": gm.t, "actor": en, "type": "spell", "src_sel": "src-spell=sacred-flame",
                                         "desc": "Священное пламя", "econ": "action", "slot": "1", "effect": "damage", "amount": "4",
                                         "target": [f"pc:{torin}"]})
ok(state()["slots_used"] == {"3": 2}, "заговор не тратит ячейку, даже если она выбрана")
tp = gm.get(f"/campaign/{cid}/turn/panel?actor={en}").get_json()
items = {x_["name"]: x_ for g in tp["groups"].values() for x_ in g}
ok(not items["Туманный шаг"]["ok"] and items["Туманный шаг"]["why"] == "1/день — на сегодня всё" and not items["Огненный шар"]["ok"],
   "панель: «Туманный шаг» на сегодня всё, ячеек 3 круга нет")
print("ALL OK")
