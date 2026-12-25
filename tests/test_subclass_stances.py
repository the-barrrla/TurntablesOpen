"""облик и стойка подкласса из данных умения (fx.stance, turntables/subclass_mech.py) — метка со сроком,
трата счётчика, ▲ на броски, сопротивления, временные хиты, прибавка к попаданию и крит с 19, концентрация; варианты
«Божественного канала» и «Звёздного облика»; без ярости «Бешенство» не включается."""
import json

from common import *
import seed  # noqa: F401

from turntables import classes_data as CD
from turntables import combat_rules as CR
from turntables import dnd_data as D
from turntables import marks as M
from turntables import subclass_mech as SM

AB = {"str": 16, "dex": 14, "con": 14, "int": 14, "wis": 14, "cha": 16}
calc = lambda cls, sub, lvl=3, **d: D.compute(dict({"race": "human", "level": lvl, "abilities_base": AB, "class": cls, "subclass": sub}, **d))

# ---------- данные ----------
st_ = SM.for_feature(calc("druid", "stars", 10), "Звёздный облик")
ok(len(st_) == 1 and [o[0] for o in st_[0]["opts"]] == ["archer", "chalice", "dragon"], "Звёздный облик: три варианта")
ok("2к8+2" in st_[0]["opts"][0][2] and "полёт 20 фт." in st_[0]["opts"][2][2], "с 10 уровня — 2к8 и полёт у дракона")
ok(not st_[0]["resist"] and SM.for_feature(calc("druid", "stars", 14), "Звёздный облик")[0]["resist"] == "slash+pierce+bludg",
   "с 14 уровня в облике — сопротивление дробящему, колющему и рубящему")
pub = SM.public(calc("druid", "stars", 2), {"wildshape": "Дикий облик"})["Звёздный облик"][0]
ok(pub["does"][:2] == ["метка «Звёздный облик» на 10 мин", "−1 Дикий облик"], f"окно: что сайт сделает сам — {pub['does']}")
ok(SM.public(calc("fighter", "rune_knight"))["Мощь великана"][0]["does"][-1] == "▲ проверки СИЛ; ▲ спасброски СИЛ", "▲ — словами")
ok(CD.activation("Мощь великана", "Бонусным действием на минуту…", {"fx": {"stance": [{"econ": "bonus"}]}}) == "bonus",
   "как применяется — из данных: Мощь великана — бонусным действием")
ok(CD.activation("Корона света", "Аура света 60 фт.", {"fx": {"stance": [{"econ": "action"}]}}) == "action", "Корона света — действием")
dev = SM.for_feature(calc("paladin", "devotion"), "Божественный канал")
ok([s["key"] for s in dev] == ["sacred_weapon", "turn_unholy"] and dev[0]["atk"] == 3, "Божественный канал преданности: Священное оружие, +ХАР к попаданию")
ok(SM.for_feature(calc("sorcerer", "shadow", 18), "Мрачная форма")[0]["resist"].count("+") == 10, "Мрачная форма: всё, кроме силового поля и излучения")

# ---------- в бою ----------
gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
d = json.loads(q("SELECT data FROM characters WHERE id=?", (torin,))[0]["data"])
d["abilities_base"] = AB
sword = x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, 'Длинный меч', 'weapon', 1, 3, ?, 0, ?)",
          (torin, json.dumps({"equipped": True, "srd": "longsword", "damage": "1к8", "dtype": "рубящий", "proficient": True}, ensure_ascii=False), A.now()))
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin],
                                         "enemies": json.dumps([{"enemy_pick": "Гоблин", "enemy_count": "1", "hp_mode": "std"}])})
rows = q("SELECT id, kind FROM combatants ORDER BY id")
gm.post(f"/campaign/{cid}/combat/initiative", data=dict({f"ini_{r['id']}": str(20 - i) for i, r in enumerate(rows)}, csrf_token=gm.t))
g1 = [r["id"] for r in rows if r["kind"] == "enemy"][0]
ME, SRC = f"pc:{torin}", f"src-weapon={sword}"
st = lambda: json.loads(q("SELECT data FROM character_state WHERE character_id=?", (torin,))[0]["data"] or "{}")
res = lambda key: next((r_ for r_ in st().get("resources") or [] if r_.get("key") == key), None)
mark = lambda sp: next((m for m in st().get("marks") or [] if m.get("sp") == sp and m["k"] == "other"), None)
last = lambda: q("SELECT text FROM log_entries WHERE kind='action' ORDER BY id DESC")[0]["text"]


def become(cls, sub, lvl):
    d.update({"class": cls, "subclass": sub, "level": lvl})
    x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), torin))
    gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})       # новый ход — бонусное действие свободно
    while q("SELECT turn FROM combats")[0]["turn"] != 0:
        gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})


def feature(name, **kw):
    return pl.post(f"/campaign/{cid}/action", data=dict({"csrf_token": pl.t, "actor": ME, "type": "feature", "src_sel": f"src-feature={name}",
                                                         "desc": name, "econ": kw.pop("econ", "bonus"), "effect": "none"}, **kw))


# Звёздный облик: окно, трата дикого облика, метка на минуту с вариантом
become("druid", "stars", 2)
page = pl.get(f"/campaign/{cid}/action?actor={ME}").get_data(as_text=True)
ok('id="feat-mech"' in page and "data-mech='" in page and "&#34;Лучник&#34;" not in page and "Лучник" in page,
   "в окне действия у «Звёздного облика» — data-mech и блок «Сайт сделает сам»")
feature("Звёздный облик", mech_opt="dragon")
m = mark("starry_form")
ok(m and m["t"] == "Звёздный облик: Дракон" and m["rounds"] == 100 and "считается 10" in m["note"], f"метка облика на 10 минут: {m}")
ok(res("wildshape")["cur"] == res("wildshape")["max"] - 1, "потрачен Дикий облик")
ok("Дикий облик −1" in last(), f"в логе — трата: {last()}")
feature("Звёздный облик", mech_opt="archer")
ok(len([m_ for m_ in st()["marks"] if m_.get("sp") == "starry_form"]) == 1 and mark("starry_form")["t"].endswith("Лучник"),
   "второй раз — облик сменился, метка одна")
ok(res("wildshape")["cur"] == 0, "дикий облик кончился")
feature("Звёздный облик", mech_opt="chalice")
ok(mark("starry_form")["t"].endswith("Лучник") and res("wildshape")["cur"] == 0, "без дикого облика — не включается")

# Мощь великана: ▲ СИЛ, добавка «После попадания» теперь доступна, счётчик — один раз
become("fighter", "rune_knight", 3)
roll = lambda d1="15": pl.post(f"/campaign/{cid}/attack/roll", data={"csrf_token": pl.t, "actor": ME, "target": f"en:{g1}", "src": SRC, "d1": d1}).get_json()
gmight = lambda: next(a_ for a_ in roll("20")["addons"] if a_["id"] == "fx:giants_might")
ok(not gmight()["ok"], "до Мощи великана добавки нет")
idx = next(i for i, r_ in enumerate(st().get("resources") or []) if r_.get("key") == "giants_might") if res("giants_might") else ""
feature("Мощь великана", res_idx=str(idx), res_n="1") if idx != "" else feature("Мощь великана")
ok(res("giants_might")["cur"] == res("giants_might")["max"] - 1, "Мощь великана: потрачена одна, а не две")
adv, dis = M.roll_flags(st()["marks"], "sv:str")
ok(adv == ["Мощь великана"] and not dis, "▲ на спасброски СИЛ")
ok(gmight()["ok"], "в Мощи великана — «+1к6» после попадания")

# Священное оружие: +ХАР к попаданию
become("paladin", "devotion", 3)
info = lambda: pl.get(f"/campaign/{cid}/attack/info?actor={ME}&target=en:{g1}&src={SRC}").get_json()
b0 = info()["bonus"]
feature("Божественный канал", mech_key="sacred_weapon", econ="action")
ok(info()["bonus"] == b0 + 3 and any("Священное оружие" in n for n in info()["notes"]), f"Священное оружие: {b0} → {info()['bonus']}")
ok(res("channel")["cur"] == res("channel")["max"] - 1, "потрачен Божественный канал")

# Скорость от облика (go, turntables/speeds.py): метка со скоростью, «Мой ход» её видит; вариант — своя; «до конца этого хода»; второй счётчик
fly = lambda: next((m_ for m_ in pl.get(f"/campaign/{cid}/turn/panel?actor={ME}").get_json()["econ"]["move"]["modes"] if m_["k"] == "fly"), None)
become("druid", "stars", 10)
if res("wildshape")["cur"] < 2:
    x("UPDATE character_state SET data=? WHERE character_id=?", (json.dumps(dict(st(), resources=[r_ for r_ in st()["resources"] if r_["key"] != "wildshape"]), ensure_ascii=False), torin))
ok(fly()["off"] and "Звёздный облик: Дракон" in fly()["why"], "до облика полёт виден, но не действует")
feature("Звёздный облик", mech_opt="archer")
ok(not mark("starry_form").get("go") and fly()["off"], "Лучник не летает")
feature("Звёздный облик", mech_opt="dragon")
ok(mark("starry_form")["go"] == "fly:20h" and fly()["ft"] == 20 and fly()["hover"] and not fly()["off"], "Дракон с 10 уровня: полёт 20 фт., парит")
become("fighter", "psi_warrior", 7)
ok(SM.public(calc("fighter", "psi_warrior", 7))["Адепт-телекинетик"][0]["does"][0] == "метка «Псионический прыжок» до конца этого хода", "срок — словами")
feature("Адепт-телекинетик", mech_key="psi_leap")
m = mark("psi_leap")
ok(m["go"] == "fly:2w" and m["until"]["when"] == "end" and not m["until"]["skip"], f"прыжок — до конца этого хода: {m}")
ok(fly()["ft"] == 2 * pl.get(f"/campaign/{cid}/turn/panel?actor={ME}").get_json()["econ"]["move"]["modes"][0]["ft"], "полёт — вдвое быстрее ходьбы")
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})
ok(not mark("psi_leap"), "ход кончился — прыжок тоже")
become("fighter", "psi_warrior", 7)
feature("Адепт-телекинетик", mech_key="psi_leap")
ok(mark("psi_leap") and res("psi_energy")["cur"] == res("psi_energy")["max"] - 1, "второй раз до отдыха — за кость псионики")
become("rogue", "phantom", 13)
feature("Призрачная походка")
ok(mark("ghost_walk")["go"] == "fly:10h" and M.roll_flags([mark("ghost_walk")], "atk:melee")[0] == [], "Призрачная походка: полёт 10 фт., парит")
become("fighter", "psi_warrior", 7)
feature("Адепт-телекинетик", mech_key="psi_leap")
become("paladin", "devotion", 3)

# Непобедимый покоритель: крит с 19 и сопротивление всему
become("paladin", "conquest", 20)
feature("Непобедимый покоритель", econ="action")
ok(info()["crit_from"] == 19, "Непобедимый покоритель — крит на 19–20")
# только рукопашным атакам оружием («Руководство Занатара», с. 49): из лука — как обычно, на 20
bow = x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, 'Длинный лук', 'weapon', 1, 2, ?, 0, ?)",
        (torin, json.dumps({"equipped": True, "srd": "longbow", "damage": "1к8", "dtype": "колющий", "proficient": True, "ranged": True}, ensure_ascii=False), A.now()))
shot = pl.get(f"/campaign/{cid}/attack/info?actor={ME}&target=en:{g1}&src=src-weapon={bow}").get_json()
ok(shot["ranged"] and shot["crit_from"] == 20, f"из лука в том же облике — крит только на 20: {shot['crit_from']}")
x("DELETE FROM items WHERE id = ?", (bow,))
dfn = CR.mark_defenses({"res": {"all": set(), "nonmagic": set()}, "imm": {"all": set(), "nonmagic": set()}, "why": {}}, st()["marks"])
ok({"fire", "slash", "force", "radiant"} <= dfn["res"]["all"], "сопротивление всем видам урона")

# Ужасающий облик: временные хиты костями — вписать выпавшее
become("warlock", "undead", 5)
r = feature("Ужасающий облик")
ok(not mark("form_dread"), "без выпавших временных хитов облик не включается")
feature("Ужасающий облик", mech_temp="12")
ok(mark("form_dread") and st()["temp"] == 12, f"Ужасающий облик: метка и 12 временных хитов (temp={st()['temp']})")

# Бешенство — только в ярости
become("barbarian", "berserker", 3)
feature("Бешенство", econ="free")
ok(not mark("frenzy"), "без ярости «Бешенство» не включается")
pl.post(f"/campaign/{cid}/toggle", data={"csrf_token": pl.t, "actor": ME, "key": "rage", "on": "1"})
feature("Бешенство", econ="free")
ok(mark("frenzy") and "истощение 1" in mark("frenzy")["note"], "в ярости — «Бешенство» с напоминанием об истощении")

# Горизонт событий: концентрация, метка живёт вместе с ней
become("wizard", "graviturgy", 14)
feature("Горизонт событий", econ="action")
ok((st().get("conc") or {}).get("spell") == "Горизонт событий" and mark("event_horizon").get("conc"), "Горизонт событий — концентрация")
print("ALL OK")
