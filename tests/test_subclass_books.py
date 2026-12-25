"""Умения подклассов сверены с книгами: «Котёл Таши», «Руководство Занатара», Книга игрока. Что считает сайт — по расчёту героя;
как это работает в бою — в test_subclass_last.py, test_subclass_acts.py и test_subclass_stances.py."""
from common import *
import seed  # noqa: F401
from turntables import briefs
from turntables import class_options as CO
from turntables import combat_rules as CR
from turntables import dnd_data as D
from turntables import subclass_mech as SM

AB = {"str": 10, "dex": 14, "con": 14, "int": 10, "wis": 10, "cha": 10}


def calc(cls, sub, lvl, ab=None, choices=None):
    data = {"race": "human", "class": cls, "subclass": sub, "level": lvl, "background": "sage", "abilities_base": dict(AB, **(ab or {})), "choices": choices or {}}
    with A.app.test_request_context():
        return D.compute(A.clean_character_data(data))


# --- SB-01. Путь милосердия («Котёл Таши», с. 49–50): вместо одного удара «Шквала ударов» лечение бесплатное с 3 уровня,
#     11 уровень разрешает заменить каждый удар; действием — за 1 ци
for lvl, how in ((3, "один удар"), (10, "один удар"), (11, "каждый удар")):
    acts = {r["key"]: r for r in calc("monk", "mercy", lvl, {"wis": 16, "dex": 16})["fx"]["act"]}
    free, paid = acts.get("flurry_healing"), acts["hand_of_healing"]
    ok(free and free["econ"] == "free" and not free.get("res") and free["effect"] == "heal" and free["dice"] == paid["dice"],
       f"монах милосердия {lvl}: лечение вместо удара шквала — без ци и без действия: {free}")
    ok(how in free["note"] and "без ци" in free["note"], f"монах милосердия {lvl}: в подсказке — «{how}»: {free['note']}")
    ok(paid["econ"] == "action" and paid["res"] == "ki" and "11 уровня" not in str(paid.get("note") or ""), f"монах милосердия {lvl}: действием — за 1 ци: {paid}")
    with A.app.test_request_context():
        rows = SM.public(calc("monk", "mercy", lvl, {"wis": 16, "dex": 16}))
    ok([m["key"] for m in rows.get("Исцеляющая рука") or []] == ["hand_of_healing", "flurry_healing"] and "Исцеляющая рука в Шквале" not in rows,
       f"монах милосердия {lvl}: в окне «Действие» оба способа — под строкой «Исцеляющая рука»: {list(rows)}")
ok([h["key"] for h in calc("monk", "mercy", 11, {"wis": 16})["fx"]["on_hit"]] == ["hand_of_harm", "flurry_harm"]
   and [h["key"] for h in calc("monk", "mercy", 10, {"wis": 16})["fx"]["on_hit"]] == ["hand_of_harm"], "«Повреждающая рука» без ци в шквале — по-прежнему с 11 уровня")

# --- SB-02. Бронник, модель «Страж» («Котёл Таши», с. 16): «Защитное поле» — столько раз за долгий отдых, каков бонус мастерства,
#     а не модификатор Интеллекта
for lvl, intel, want in ((3, 16, 2), (5, 8, 3), (9, 20, 4), (17, 12, 6)):
    c = calc("artificer", "armorer", lvl, {"int": intel}, {"armor_model": ["guardian"]})
    field = [r for r in c["fx"]["res"] if r[0] == "armorer_field"]
    ok(field == [("armorer_field", "Защитное поле", want, "long")] and want == c["prof_n"], f"бронник {lvl}, ИНТ {intel}: «Защитное поле» {field}, мастерство {c['prof_n']}")
guard = next(o for o in CO.ARMOR_MODEL if o["id"] == "guardian")
ok("равное вашему бонусу мастерства" in guard["desc"] and "ИНТ раз" not in guard["desc"], "в окне выбора модели — тоже по бонусу мастерства")

# --- SB-03. Коллегия красноречия («Котёл Таши», с. 30): «Тревожащие слова» вычитают кость из следующего спасброска цели
#     только до начала следующего хода барда — метка не висит минуту
words = next(r for r in calc("bard", "eloquence", 5, {"cha": 16})["fx"]["act"] if r["key"] == "unsettling_words")
ok(words["tmark"].get("until") == "start" and not words["tmark"].get("rounds") and words["tmark"]["uses"] == 1 and words["tmark"]["die"] == "к8",
   f"«Тревожащие слова»: метка до начала следующего хода барда, на один спасбросок: {words['tmark']}")
line = briefs.text(briefs.key_class("bard", "eloquence", 3, "Тревожащие слова"))
ok("до начала вашего следующего хода" in line, f"на листе сказано, до какого срока: {line}")

# --- SB-04. Клятва покорения («Руководство Занатара», с. 49): в «Непобедимом покорителе» на 19–20 критуют только рукопашные атаки
#     оружием, а лишняя атака входит в само действие «Атака» — бонусное действие свободно
pal, ME = calc("paladin", "conquest", 20, {"str": 18, "cha": 16}), "pc:1"
on = [{"k": "other", "sp": "invincible", "src": ME, "t": "Непобедимый покоритель"}]
low = lambda src, marks=on: SM.stance_attack(pal, marks, ME, dict(src)).get("crit_from")      # noqa: E731
ok(low({"weapon": True, "melee": True, "ranged": False, "name": "Длинный меч", "dmg": "1к8+4"}) == 19, "рукопашная атака оружием — крит на 19–20")
ok(low({"srd": "unarmed", "melee": True, "ranged": False, "name": "Безоружный удар", "dmg": "1+4"}) == 19, "безоружный удар — тоже рукопашная атака оружием")
ok(low({"weapon": True, "melee": False, "ranged": True, "name": "Длинный лук", "dmg": "1к8"}) is None, "дальнобойная атака оружием — крит только на 20")
ok(low({"weapon": True, "melee": False, "ranged": True, "thrown": True, "name": "Метательное копьё", "dmg": "1к6+4"}) is None, "брошенное оружие — тоже")
ok(low({"cast": True, "melee": True, "ranged": False, "name": "Леденящее прикосновение"}) is None and low({"cast": True, "melee": False, "ranged": True, "name": "Огненный снаряд"}) is None,
   "атака заклинанием, ближняя и дальняя, — крит только на 20")
ok(low({"weapon": True, "melee": True, "ranged": False, "name": "Длинный меч"}, []) is None, "облик не включён — крит как обычно")
inv = next(s for s in pal["fx"]["stance"] if s["key"] == "invincible")
ok("бонусным действием" not in inv["note"] and "в действии «Атака»" in inv["note"] and "рукопашным атакам оружием" in inv["note"], f"подсказка облика: {inv['note']}")

# --- SB-05. Школа очарования (Книга игрока, с. 119): у «Инстинктивного очарования» счётчика нет — реакцией хоть каждый раунд;
#     до долгого отдыха закрыт только тот нападающий, который преуспел в спасброске
ench = calc("wizard", "enchantment", 6, {"int": 18})
ok(not [r for r in ench["fx"].get("res") or [] if r[0] == "instinctive_charm"], f"счётчика «раз за долгий отдых» нет: {ench['fx'].get('res')}")
charm = next((r for r in ench["fx"]["act"] if r["key"] == "instinctive_charm"), None)
ok(charm and charm["econ"] == "reaction" and charm["save"] == "wis" and not charm.get("res") and not charm.get("dc"),
   f"в окне «Действие» — реакция, спасбросок МДР нападающего против Сл заклинаний, без траты: {charm}")
line = briefs.text(briefs.key_class("wizard", "enchantment", 6, "Инстинктивное очарование"))
ok("Кто преуспел" in line and "раз за долгий отдых" not in line, f"на листе — кто закрыт до отдыха: {line}")

# --- SB-06. Покровитель «Нежить»: «Затронутый могилой» делает урон некротическим раз в ход всегда; «Ужасающий облик» только
#     добавляет кость урона. В окне атаки строка одна: без облика — без кости, в облике — с костью
lich = calc("warlock", "undead", 6, {"cha": 18})
blade = {"weapon": True, "melee": True, "ranged": False, "name": "Длинный меч", "dmg": "1к8+3", "dtype": "рубящий", "ability": "str"}
grave = lambda marks, used=(): {a["id"]: a for a in CR.addons_for(lich, dict(blade), used=used, ctx={"marks": marks, "akey": "pc:1"}) if a["id"].startswith("fx:grave_touched")}      # noqa: E731
out = grave([])
ok(list(out) == ["fx:grave_touched"] and out["fx:grave_touched"]["ok"] and not out["fx:grave_touched"]["dice"] and out["fx:grave_touched"]["dtype"] == "некротический",
   f"без облика: замена вида урона есть, кости нет — {out}")
form = [{"k": "other", "sp": "form_dread", "src": "pc:1", "t": "Ужасающий облик"}]
out = grave(form)
ok(list(out) == ["fx:grave_touched_dread"] and out["fx:grave_touched_dread"]["ok"] and out["fx:grave_touched_dread"]["dice"] == "1к8"
   and out["fx:grave_touched_dread"]["dtype"] == "некротический", f"в облике: та же строка, но с костью урона оружия — {out}")
for marks, key in (([], "fx:grave_touched"), (form, "fx:grave_touched_dread")):
    row = grave(marks, used={"fx:g:grave_touched"})[key]
    ok(not row["ok"] and row["why"] == "уже был в этот ход", f"раз в ход на оба вида: {row}")
ok(CR._need_ok("no:mark:form_dread", {"marks": []}) and not CR._need_ok("no:mark:form_dread", {"marks": form}) and CR._need_ok("mark:form_dread", {"marks": form}),
   "условие «no:…» — наоборот")

# --- SB-08. Божественная душа («Руководство Занатара», с. 60): «Любимчик богов» прибавляет 2к4, а не 2к6
line = briefs.text(briefs.key_class("sorcerer", "divine_soul", 1, "Любимчик богов"))
ok("2к4" in line and "2к6" not in line, f"«Любимчик богов»: {line}")
ok([r for r in calc("sorcerer", "divine_soul", 1, {"cha": 16})["fx"]["res"] if r[0] == "favored_gods"] == [("favored_gods", "Любимчик богов", 1, "short")], "счётчик прежний: раз за короткий отдых")
print("ALL OK")
