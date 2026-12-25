"""умение-действие с заготовкой (fx.act, turntables/subclass_mech.py) — счётчик, кости, вид урона,
спасбросок с Сл, состояние; лечение «не выше половины хитов» и запас «на всех»; метка на цели сразу («Обет вражды»,
«Тревожащие слова», «Благословение бога войны») или при проваленном спасброске («Изгнание нечистого»);
«Направленный удар» — +10 на одну атаку; «Экспериментальный эликсир» — исход по таблице в лог."""
import os
import json

from common import *
import seed  # noqa: F401

from turntables import dnd_data as D
from turntables import subclass_mech as SM

AB = {"str": 16, "dex": 14, "con": 14, "int": 14, "wis": 14, "cha": 16}
calc = lambda cls, sub, lvl=3, **d: D.compute(dict({"race": "human", "level": lvl, "abilities_base": AB, "class": cls, "subclass": sub}, **d))

# ---------- данные ----------
ven = SM.for_feature(calc("paladin", "vengeance"), "Божественный канал")
ok([s["key"] for s in ven] == ["abjure_enemy", "vow_enmity"], "Божественный канал мести: два варианта, а не один")
ok([s["key"] for s in SM.for_feature(calc("paladin", "devotion"), "Божественный канал")] == ["sacred_weapon", "turn_unholy"],
   "у преданности — Священное оружие и Изгнание нечистого")
pl_ = SM.public(calc("cleric", "life", 2))["Божественный канал: сохранение жизни"][0]
ok(pl_["kind"] == "act" and pl_["effect"] == "heal" and pl_["dice"] == "10", f"Сохранение жизни: лечение 5 × уровень — {pl_['dice']}")
ok("каждой цели — не выше половины её хитов" in pl_["does"], f"окно: не выше половины — {pl_['does']}")
dr = SM.public(calc("monk", "ascendant_dragon"))["Дыхание дракона"][0]
ok(dr["save"] == "dex" and dr["dc"] == 12 and dr["half"] and dr["dice"] == "2к4", f"Дыхание дракона: ЛОВ Сл 8 + мастерство + МДР, 2к4 — {dr}")
ok(SM.public(calc("monk", "ascendant_dragon", 11))["Дыхание дракона"][0]["dice"] == "3к8", "с 11 уровня Дыхание дракона — три кости (3к8)")
ok(dr["econ"] == "free" and "вместо одной атаки" in dr["note"], "дыхание заменяет одну атаку действия «Атака», а не всё действие")
va = SM.public(calc("wizard", "graviturgy", 10))["Агрессивное притяжение"]
ok([(v["name"], v["dice"]) for v in va] == [("Атака оружием", "1к10"), ("Падение", "2к10")], f"Агрессивное притяжение: оружие 1к10, падение 2к10 — {va}")
ok(all(v["res"] == "violent_attraction" for v in va) and "60 фт. от вас" in va[0]["does"][-1], "одни использования; 60 фт. — до попавшего")
bp = SM.public(calc("cleric", "peace", 2, abilities_base=dict(AB, wis=10)))["Божественный канал: бальзам мира"][0]
ok(bp["dice"] == "2к6" and "не меньше 1 хита" in bp["note"], f"Бальзам мира с МДР 10: 2к6, минимум 1 — у итога — {bp['dice']}")
tt = SM.for_feature(calc("paladin", "crown"), "Божественный канал")
tt = next(s for s in tt if s["key"] == "turn_tide")
ok("слышат" in tt["area"] and tt["dice"] == "1к6+3", f"Повернуть вспять: кто вас слышит, 1к6 + ХАР — {tt}")
cu = next(s for s in SM.for_feature(calc("paladin", "oathbreaker"), "Божественный канал") if s["key"] == "control_undead")
ok(cu["area"].startswith("одна нежить") and "до следующего" in cu["tmark"]["note"], f"Контроль нежити: одна цель, до следующего раза — {cu}")
rd = SM.public(calc("cleric", "light", 2))["Божественный канал: сияние рассвета"][0]
ok(rd["dice"] == "2к10+2" and rd["dt"] == "излучение" and rd["save"] == "con" and rd["dc"] is None,
   "Сияние рассвета: 2к10 + уровень излучением, ТЕЛ, Сл — заклинаний (подставит окно)")
dread = SM.public(calc("paladin", "oathbreaker"))["Божественный канал"][1]
ok(dread["cond"] == "frightened" and dread["rounds"] == 10 and dread["resave"], "Жуткий вид: испуг на минуту, повторный спасбросок")
ok(SM.public(calc("wizard", "chronurgy", 6))["Кратковременный стазис"][0]["until"] == "end", "Стазис — до конца вашего следующего хода")
tales = SM.public(calc("bard", "spirits", 6))["Истории с того света"][0]
ok(tales["table_die"] == "к8" and len(tales["table"]) == 8, "Истории с того света: таблица по кости вдохновения — к8, 8 историй")
ok([s["key"] for s in SM.for_feature(calc("sorcerer", "lunar", 18), "Лунный феномен")] == ["crescent_moon", "full_moon", "new_moon"],
   "Лунный феномен: три фазы")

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
ME, GOB, SRC = f"pc:{torin}", f"en:{g1}", f"src-weapon={sword}"
st = lambda: json.loads(q("SELECT data FROM character_state WHERE character_id=?", (torin,))[0]["data"] or "{}")
gst = lambda: json.loads(q("SELECT state FROM combatants WHERE id=?", (g1,))[0]["state"] or "{}")
res = lambda key: next((r_ for r_ in st().get("resources") or [] if r_.get("key") == key), None)
spent = lambda key: (lambda r_: r_["max"] - r_["cur"] if r_ else 0)(res(key))
recent = lambda: " | ".join(r_["text"] for r_ in q("SELECT text FROM log_entries ORDER BY id DESC LIMIT 4"))
last = lambda: q("SELECT text FROM log_entries WHERE kind='action' ORDER BY id DESC")[0]["text"]
info = lambda: pl.get(f"/campaign/{cid}/attack/info?actor={ME}&target={GOB}&src={SRC}").get_json()


def become(cls, sub, lvl):
    d.update({"class": cls, "subclass": sub, "level": lvl})
    x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), torin))
    if q("SELECT 1 FROM character_state WHERE character_id=?", (torin,)):
        s = st()
        s["resources"] = []    # новый класс — счётчики с нуля (у жреца и паладина один ключ «channel»)
        x("UPDATE character_state SET data=? WHERE character_id=?", (json.dumps(s, ensure_ascii=False), torin))
    gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})
    while q("SELECT turn FROM combats")[0]["turn"] != 0:
        gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})


def feature(name, **kw):
    return pl.post(f"/campaign/{cid}/action", data=dict({"csrf_token": pl.t, "actor": ME, "type": "feature", "src_sel": f"src-feature={name}",
                                                         "desc": name, "econ": kw.pop("econ", "action"), "effect": kw.pop("effect", "none")}, **kw))


def set_hp(n):
    s = st()
    s["hp"] = n
    x("UPDATE character_state SET data=? WHERE character_id=?", (json.dumps(s, ensure_ascii=False), torin))


# Сохранение жизни: запас 10 на всех, каждой — не выше половины хитов
become("cleric", "life", 2)
page = pl.get(f"/campaign/{cid}/action?actor={ME}").get_data(as_text=True)
ok('id="mech-roll"' in page and "function mechPreset" in open(os.path.join(os.path.dirname(A.__file__), "static", "action-form.js"), encoding="utf-8").read(), "в окне действия — поле «Выпало» и подстановка заготовки")
hpmax = D.compute(d)["hp"] + int(st().get("hp_max_mod") or 0)
set_hp(2)
feature("Божественный канал: сохранение жизни", effect="heal", amount="11", target=[ME])
ok(st()["hp"] == 2 and spent("channel") == 0, "11 хитов при запасе 10 — не записано, канал не потрачен")
feature("Божественный канал: сохранение жизни", effect="heal", amount="10", target=[ME])
half = hpmax // 2
ok(st()["hp"] == half, f"лечение не выше половины хитов: {st()['hp']} (половина — {half})")
ok(spent("channel") == 1, "потрачен Божественный канал")
ok("лечит не выше половины хитов" in recent(), f"в логе — почему меньше: {recent()}")

# Обет вражды: метка на цели, атаки по ней — с преимуществом
become("paladin", "vengeance", 3)
feature("Божественный канал", mech_key="vow_enmity", econ="bonus", target=[GOB])
vow = next((m for m in gst().get("marks") or [] if m.get("sp") == "vow_enmity"), None)
ok(vow and vow["src"] == ME and vow["rounds"] == 10, f"на гоблине — «Обет вражды» на минуту: {vow}")
why = [r_ for r_ in info()["reasons"] if r_["side"] == "adv" and "Обет вражды" in r_["text"]]
ok(why and why[0]["on"], f"в окне атаки — ▲ «Обет вражды»: {info()['reasons']}")

# Изгнание нечистого: спасбросок группы, при провале — метка «Изгнан»
become("paladin", "devotion", 3)
feature("Божественный канал", mech_key="turn_unholy", gs_on="1", gs_ab="wis", gs_dc="13", target=[GOB])
gid = q("SELECT id FROM group_saves ORDER BY id DESC")[0]["id"]
ok(json.loads(q("SELECT data FROM group_saves WHERE id=?", (gid,))[0]["data"]).get("mark", {}).get("t") == "Изгнан",
   "в спасброске группы — метка на случай провала")
ok(not any(m.get("t") == "Изгнан" for m in gst().get("marks") or []), "до спасброска метки нет")
gm.post(f"/gsave/{gid}/gm", data={"csrf_token": gm.t, "action": "all_fail"})
gm.post(f"/gsave/{gid}/gm", data={"csrf_token": gm.t, "action": "apply"})
tm = next((m for m in gst().get("marks") or [] if m.get("t") == "Изгнан"), None)
ok(tm and tm["rounds"] == 10 and "Рывок" in tm["note"], f"провал — гоблин изгнан на минуту: {tm}")

# Тревожащие слова: кость вдохновения вычитается из следующего спасброска цели
become("bard", "eloquence", 3)
feature("Тревожащие слова", econ="bonus", target=[GOB])
uw = next((m for m in gst().get("marks") or [] if m.get("sp") == "unsettling_words"), None)
ok(uw and uw["k"] == "die" and uw["die"] == "к6" and uw.get("neg") and uw.get("scope") == "save" and uw.get("uses") == 1,
   f"на цели — −к6 к одному спасброску: {uw}")
ok(spent("inspiration") == 1, "потрачено Вдохновение барда")
# кость ждёт спасброска только до начала следующего хода барда («Котёл Таши», с. 30), а не минуту
ok((uw.get("until") or {}).get("when") == "start" and not uw.get("rounds"), f"метка — до начала следующего хода барда: {uw}")
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})
ok(any(m.get("sp") == "unsettling_words" for m in gst().get("marks") or []), "в ход цели метка ещё на ней")
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})
ok(q("SELECT turn FROM combats")[0]["turn"] == 0 and not any(m.get("sp") == "unsettling_words" for m in gst().get("marks") or []),
   f"начался ход барда, спасброска не было — кость сгорела: {gst().get('marks')}")

# Направленный удар: +10 к одной атаке, после броска метка снята
become("cleric", "war", 6)
b0 = info()["bonus"]
feature("Божественный канал: направленный удар", econ="free")
ok(info()["bonus"] == b0 + 10, f"Направленный удар: {b0} → {info()['bonus']}")
j = pl.post(f"/campaign/{cid}/attack/roll", data={"csrf_token": pl.t, "actor": ME, "target": GOB, "src": SRC, "d1": "12", "d2": "5"}).get_json()   # ▲ — обет вражды ещё на гоблине
pl.post(f"/campaign/{cid}/action", data={"csrf_token": pl.t, "actor": ME, "type": "attack", "src_sel": SRC, "desc": "Удар: Длинный меч",
                                         "econ": "action", "effect": "damage", "amount": "1", "dtype": "рубящий", "atk_id": str(j["id"])})
ok(info()["bonus"] == b0 and not any(m.get("sp") == "guided_strike" for m in st().get("marks") or []), "после атаки +10 больше нет")

# Благословение бога войны: союзнику +10 к атаке (здесь — себе, механика та же)
become("cleric", "war", 6)
feature("Божественный канал: благословение бога войны", econ="reaction", target=[ME])
ok(info()["bonus"] == b0 + 10 and any("Благословение бога войны" in n for n in info()["notes"]), "Благословение бога войны: +10 к атаке")

# Экспериментальный эликсир: без выпавшего не тратится, с выпавшим — исход в лог
become("artificer", "alchemist", 3)
feature("Экспериментальный эликсир")
ok(spent("elixir") == 0, "без выпавшего на к6 — эликсир не потрачен")
feature("Экспериментальный эликсир", mech_roll="3")
ok(spent("elixir") == 1 and "выпало 3: Устойчивость — +1 к КД" in recent(), f"эликсир: {recent()}")
print("ALL OK")
