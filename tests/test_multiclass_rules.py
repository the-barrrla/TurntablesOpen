"""Мультикласс: правила книги (Книга игрока, стр. 163–165; изобретатель — «Таша»). Ячейки, требования, владения, хиты и пары классов,
на которых легко ошибиться. Здесь же страж: прямое сравнение «класс такой-то и уровень героя больше N» в коде сайта."""
import json
import re
from pathlib import Path

from common import *  # noqa: F401,F403
import seed
from turntables import book_rules as BR, combat_rules as CR, dnd_data as D, inventory as I, multiclass as M, shapes as SH

cid = seed.cid
AB = {"str": 15, "dex": 15, "con": 14, "int": 14, "wis": 15, "cha": 16}


def make(*pairs, **extra):
    """make(("fighter", 5, "champion"), ("rogue", 2)) → (данные героя, расчёт)."""
    p = [c for c, n, *_ in pairs for _i in range(n)]
    data = A.clean_character_data(dict({"class": p[0], "class_path": p, "level": len(p), "subclasses": {c: s[0] for c, _n, *s in pairs if s}, "race": "human",
                                        "abilities_base": AB, "background": "sage", "choices": {}, "feats": []}, **extra))
    return data, D.compute(data)


res = lambda pair: {k: m for k, _n, m, _r in D.resource_presets(*pair)}          # noqa: E731
slots = lambda *pairs: M.slots(make(*pairs)[1])                                  # noqa: E731

# ---------- ячейки ----------
ok(all(slots(("wizard", a), ("cleric", n - a))[0] == D.FULL_CASTER_SLOTS[n - 1] for n in range(2, 21) for a in (1, n // 2, n - 1) if 0 < a < n),
   "волшебник и жрец: уровни складываются целиком, вся таблица до 20 уровня")
ok(slots(("ranger", 4, "hunter"), ("wizard", 3, "evocation")) == ([4, 3, 2], None), "пример книги: следопыт 4 / волшебник 3 — ячейки 5 уровня: 4, 3 и 2")
ok(slots(("paladin", 5, "devotion"), ("fighter", 3, "champion"))[0] == D.spell_slots("paladin", "devotion", 5)[0], "колдует один класс — его собственная таблица")
ok(slots(("fighter", 5, "eldritch"), ("wizard", 5, "evocation"))[0] == D.FULL_CASTER_SLOTS[5], "мистический рыцарь 5 / волшебник 5: 1 + 5")
ok(slots(("artificer", 3, "alchemist"), ("wizard", 2, "evocation"))[0] == D.FULL_CASTER_SLOTS[3], "изобретатель 3 / волшебник 2: половина вверх, 2 + 2")
ok(slots(("ranger", 1), ("druid", 1))[0] == D.FULL_CASTER_SLOTS[0], "следопыт 1 уровня ещё не колдует и ячеек не добавляет")
ok(slots(("sorcerer", 3, "draconic"), ("warlock", 3, "fiend")) == (D.FULL_CASTER_SLOTS[2], D.spell_slots("warlock", "fiend", 3)[1]), "договор колдуна — отдельно от общих ячеек")
ok(slots(("paladin", 5, "devotion"), ("warlock", 2, "fiend")) == (D.spell_slots("paladin", "devotion", 5)[0], (2, 1)), "паладин и колдун: таблица паладина и две ячейки договора")

# ---------- требования ----------
low = {"str": 12, "dex": 13, "con": 10, "int": 12, "wis": 13, "cha": 13}
ok(not M.missing("rogue", low) and M.missing("fighter", low) == [] and M.missing("wizard", low), "воину хватает Силы или Ловкости, волшебнику — только Интеллект")
ok(M.missing("paladin", low) and not M.missing("monk", low), "паладину нужны обе: Сила и Харизма; монаху — Ловкость и Мудрость")
ok(set(M.REQ) == {c["id"] for c in D.CLASSES} == set(M.PROF), "требования и владения есть у каждого класса")

# ---------- хиты, мастерство, кости, черты ----------
d, c = make(("fighter", 5, "champion"), ("rogue", 2), hp_rolls={})
con = next(a["score"] for a in c["abilities"] if a["id"] == "con")
ok(c["hp"] == 10 + 4 * 6 + 2 * 5 + 7 * D.mod(con), f"хиты: кость целиком только на 1 уровне героя, плут — среднее к8 ({c['hp']})")
ok(c["prof"] == "+3" and M.dice_text(M.calc_dice(c)) == "5к10 + 2к8", "мастерство — от уровня героя, кости хитов разные")
ok(len(M.calc_dice(make(("fighter", 3, "champion"), ("paladin", 2))[1])) == 1, "воин и паладин: одна строка к10")
ok(D.feat_slots(make(("fighter", 3, "champion"), ("rogue", 3, "thief"))[0])["asi"] == [] and D.feat_slots(make(("fighter", 4, "champion"), ("rogue", 4, "thief"))[0])["asi"] == [4, 4],
   "повышение характеристик — по уровню класса, а не героя")
saves = lambda c_: {s["id"] for s in c_["saves"] if s["prof"]}                    # noqa: E731
ok(saves(make(("wizard", 1), ("fighter", 1))[1]) == set(D.CLASSES_BY_ID["wizard"]["saves"]), "спасброски — только от первого класса")

# ---------- пары, на которых легко ошибиться ----------
ok(CR.attacks_per_action(make(("paladin", 5, "devotion"), ("fighter", 5, "champion"))[1]) == 2 and CR.attacks_per_action(make(("fighter", 4, "champion"), ("paladin", 4, "devotion"))[1]) == 1,
   "«Дополнительная атака» двух классов не складывается, а уровни классов — тем более")
ok(CR.attacks_per_action(make(("fighter", 11, "champion"), ("rogue", 1))[1]) == 3, "три атаки — у воина 11 уровня")
ok(res(make(("cleric", 6, "life"), ("paladin", 3, "devotion")))["channel"] == 2 and res(make(("cleric", 2, "life"), ("paladin", 3, "devotion")))["channel"] == 1,
   "«Божественный канал» один на двоих: столько, сколько даёт больший")
r = res(make(("fighter", 3, "psi_warrior"), ("rogue", 3, "soulknife")))
ok(r.get("psi_energy") and r.get("psi_energy@rogue"), "воин-пси и клинок души: два отдельных запаса костей")
r = res(make(("barbarian", 5, "berserker"), ("monk", 5, "open_hand")))
ok(r["rage"] == 3 and r["ki"] == 5, "ярость и ци — по уровню своего класса")
ok(SH.wild_limit(make(("barbarian", 7, "berserker"), ("druid", 2, "land"))[1]) == SH.wild_limit(make(("druid", 2, "land"))[1]), "дикий облик — только от уровней друида")
jack = [s for s in make(("bard", 2), ("rogue", 1))[1]["skills"] if s["jack"]]
ok(jack and not [s for s in make(("bard", 1), ("rogue", 2))[1]["skills"] if s["jack"]], "«Мастер на все руки» — со 2 уровня барда, а не героя")

ac = lambda *pairs: I.armor_class([], make(*pairs, abilities_base=dict(AB, dex=14, con=12, wis=18))[1])[0]       # noqa: E731
b, m = ac(("barbarian", 5, "berserker"), ("monk", 2)), ac(("monk", 5, "open_hand"), ("barbarian", 2))
ok((b, m) == (13, 16), f"«Защита без доспехов» — та, что получена первой: варвар {b}, монах {m}")

# ---------- боевой стиль: у воина и паладина разный ----------
_d, c = make(("fighter", 1), ("paladin", 2), choices={"fstyle": ["defense"], "fstyle@paladin": ["dueling"]})
ok({"fstyle", "fstyle@paladin"} <= set(c["slots"]) and c["chosen"]["fstyle"] == ["defense"] and c["chosen"]["fstyle@paladin"] == ["dueling"], "у каждого класса свой выбор стиля")

# ---------- запреты кампании ----------
with A.app.test_request_context("/"):
    rules = A.rules_of(A.get_campaign(cid))
rules = dict(rules, subs_banned={"rogue/thief"})
two = make(("fighter", 3, "champion"), ("rogue", 3, "thief"))[0]
ok("Вор" in BR.refusal(rules, two) and not BR.refusal(rules, two, old=two), "запрет подкласса действует и на второй класс, а у готового героя сохранить лист не мешает")

# ---------- страж: класс рядом с уровнем героя ----------
ROOT = Path(A.__file__).parent
CLS = r"""(?:cls|class|cid_?|klass)["'\]\)\w.]{0,12}\s*==\s*["'][a-z]+["']"""
LVL = r"""(?:level|lvl)["'\]\)]{0,3}\s*(?:>=|<=|<|>|//)\s*\d"""
LINE = re.compile(f"{CLS}[^\\n]{{0,90}}{LVL}|{LVL}[^\\n]{{0,90}}{CLS}")
PER_CLASS = {("companions.py", "_of_class"), ("dnd_data.py", "class_resources"), ("dnd_data.py", "prepared_limit")}     # им передают уже один класс и его уровень
bad = []
for f in [ROOT / "app.py", *sorted((ROOT / "turntables").glob("*.py")), *sorted((ROOT / "templates").glob("*.html"))]:
    inside = ""
    for i, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
        inside = (re.match(r"\s*def (\w+)", line) or [None, inside])[1]
        if LINE.search(line) and (f.name, inside) not in PER_CLASS:
            bad.append(f"{f.name}:{i}: {line.strip()[:110]}")
ok(not bad, "уровень класса берут из multiclass.lv, а не из уровня героя" + "".join("\n   " + b_ for b_ in bad))
print("ALL OK")
