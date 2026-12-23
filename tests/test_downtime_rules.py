"""Правила простоя (turntables/downtime_rules.py): цены, сроки, итоги бросков, жизнь по карману, счёт. Без базы."""
from common import *  # noqa: F401,F403
from turntables import downtime_rules as R
from turntables import inventory
from turntables import proficiencies as P

EQ, NAMES = (inventory.WEAPONS, inventory.ARMOR, inventory.GEAR), P.index()
B = {"sk:athletics": 5, "sk:acrobatics": 2, "sk:performance": 0, "sk:persuasion": 1, "sk:stealth": 2, "sk:investigation": 3, "sk:perception": 1,
     "sk:insight": 1, "sk:deception": -1, "sk:intimidation": 1, "sk:religion": 0, "ab:con": 2, "sv:con": 4, "tools": 3, "thief": 4}


def hero(**kw):
    return dict({"cp": 5000, "int": 1, "hd": 10, "b": dict(B), "own": set(), "weapon": None, "game": None, "spells": [], "ills": [], "works": []}, **kw)


def act(ident, mode="", free=14, h=None, days=None, **p):
    return R.make(h or hero(), ident, mode, p, EQ, NAMES, free, days)


def play(a, *dice, h=None, comp=10, dcs=None, die=0):
    h = h or hero()
    rs = R.rolls(h, a)
    a["r"] = {r["k"]: v for r, v in zip(rs, dice)}
    a["r"].update({r["k"] + "x": die for r in rs if r["die"]})
    a["comp"], a["dcs"] = comp, dcs
    ok(R.ready(h, a), f"{a['id']}: всё вписано")
    return R.resolve(h, a, EQ, NAMES)


for key, _ in R.SKILL.items():
    ok(R.SKILL[key][0] in B, f"бонус {key} берётся из известной проверки")

# ---------------------------------------------------------------- вещи и ремесло
kinds = {k: R.goods(EQ, k) for k, _ in R.CRAFT_KINDS if k not in ("magic", "own")}
ok(all(kinds.values()), "в каждом виде ремесла есть вещи: " + ", ".join(f"{k} {len(v)}" for k, v in kinds.items()))
ok(all(g["cp"] > 0 for v in kinds.values() for g in v), "у каждой вещи есть цена")
ok([g["id"] for g in kinds["potion"]] == list(R.POTIONS), "зелья лечения — все четыре, по силе")
ok("poison-basic" in [g["id"] for g in kinds["poison"]], "простой яд можно сделать")
a = act("craft", kind="armor", item="chain-mail")
ok((R.total_days(hero(), a, EQ), R.cost(hero(), a, EQ)) == (8, 3750), "кольчуга за 75 зм: 8 дней и 37 зм 5 см материалов")
ok(a["days"] == 8 and R.lacks(hero(), a, EQ), "дни — все сразу; без инструментов кузнеца — подсказка, а не запрет")
ok(not R.lacks(hero(own={"tool:smiths-tools"}), a, EQ), "с инструментами кузнеца подсказки нет")
a = act("craft", kind="poison", item="poison-basic", free=5)
ok((R.total_days(hero(), a, EQ), R.cost(hero(), a, EQ), a["days"]) == (10, 5000, 5), "простой яд за 100 зм: 10 дней, 50 зм; свободно пять — займёт пять")
ok(R.resolve(hero(), a, EQ, NAMES)["keep"] and not R.comp_roll(a), "не хватило дней: дело остаётся начатым")
ok(act("craft", kind="magic", name="Плащ", rar="rare", cons="1")["p"]["cons"] is True, "галочка расходуемой вещи принимается")
info = R.craft_info(act("craft", kind="magic", name="Плащ", rar="rare", cons="1"), EQ)
ok((info["days"], info["mat"], info["label"]) == (25, 100000, "Плащ"), "расходуемая редкая вещь: вдвое быстрее и дешевле")
ok(act("craft", kind="чепуха", item="нет такой")["p"]["kind"] == "weapon", "чужие значения полей отбрасываются")
long = act("craft", kind="magic", name="Щит", rar="rare", free=60)
ok(long["days"] == 50 and R.comp_roll(long), "долгое ремесло: бросок на осложнение каждые 25 дней")

# ---------------------------------------------------------------- недельные занятия
ok(R.why_not(hero(), "pit", 4) and not R.why_not(hero(), "pit", 5), "на неделю нужно пять свободных дней")
ok(R.why_not(hero(), "scroll", 9) == "Нет подготовленных заклинаний", "без заклинаний свиток не выбрать")
r = play(act("work", "week", how="ath"), 4)
ok(r["cover"] == 20 and "бедную" in r["t"], "работа 9: бедная жизнь")
ok(play(act("work", "week", how="ath"), 5)["cover"] == 100 and play(act("work", "week", how="ath"), 10)["cover"] == 200, "работа 10 и 15: скромная и комфортная")
ok(play(act("work", "week", how="ath"), 16)["gp"] == 2500, "работа 21: ещё 25 зм")
pit = play(act("pit"), 10, 10, 10, dcs=[10, 7, 14], die=3)
ok((pit["s"], pit["gp"]) == (2, 10000), "яма: 15 против 15 — успех, 12 против 12 — успех, 15 против 19 — нет; 100 зм")
ok(R.rolls(hero(weapon={"n": "Секира", "b": 7}), act("pit", h=hero(weapon={"n": "Секира", "b": 7}), swap="con"))[2]["b"] == 7, "проверку в яме можно заменить атакой")
ok(R.rolls(hero(game={"ins": 6, "dec": -2, "inti": 1}), act("gamble"))[0]["b"] == 6, "игровой набор: берётся, если выгоднее")
g = act("gamble", stake="100")
ok(R.cost(hero(), g, EQ) == 10000, "ставка уходит из кошелька сразу")
ok([play(dict(g), *[v] * 3, dcs=[10] * 3).get("gp", 0) for v in (1, 20)] == [0, 30000], "игры: всё потеряно или вернулась ставка и две сверху")
ok(play(dict(g), 1, 1, 1, dcs=[10] * 3)["debt"] == 10000, "ноль успехов — и долг")
crime = act("crime", dc="15", third="inv")
ok(crime["secret"] and not R.comp_roll(crime), "преступление по умолчанию тайное, осложнение — без к10")
ok(play(dict(crime), 1, 1, 1)["fine"] == 10000 and play(dict(crime), 20, 1, 1)["comp"], "поймали — штраф; один успех — осложнение")
ok(play(dict(crime), 20, 20, 1)["gp"] == 5000 and play(dict(crime), 20, 20, 20)["gp"] == 10000, "два успеха — половина, три — вся добыча")
ok(R.rolls(hero(), act("research", "week", extra="300"))[0]["b"] == 9, "исследование: +1 за каждые лишние 50 зм")
sick = hero(ills=[("heal:aff:5", "Болезнь"), ("adv:aff:5", "Болезнь"), ("adv:poisoned", "Отравление")])
rec = lambda mode, what: act("recover", mode, h=sick, what=what)      # noqa: E731
ok(play(rec("d3", "heal:aff:5"), 11)["rec"] == "heal" and play(rec("d3", "heal:aff:5"), 10)["t"] == "Не помогло", "восстановление: спасбросок против 15")
ok(play(rec("d3", "adv:aff:5"), 20)["rec"] == "adv" and "Болезнь" in play(rec("d3", "adv:aff:5"), 20)["note"], "или сутки преимущества от одной болезни")
ok("rec" not in play(rec("d3", ""), 20) and "решите с Мастером" in play(rec("d3", ""), 20)["note"], "другое решает Мастер")
ok([k for k, _ in R.options(R.fields(sick, rec("week", ""), EQ, NAMES)[0])] == ["heal:aff:5", ""] and rec("week", "adv:aff:5")["p"]["what"] == "heal:aff:5", "неделя: сутки преимущества не выбирают")
ok(R.make(hero(), "train", "", {"what": "language:elvish"}, EQ, NAMES, 14)["p"]["all"] == 45, "обучение: 10 недель минус модификатор Интеллекта")
ok(not any(k == "language:elvish" for k, _ in R.options(R.fields(hero(own={"language:elvish"}), {"id": "train", "mode": "", "p": {}}, EQ, NAMES)[0])), "знакомому языку не учат")
part = dict(act("pit"), days=3, part=True)
ok(not R.rolls(hero(), part) and R.resolve(hero(), part, EQ, NAMES)["keep"], "прерванная неделя: без бросков, дело сохраняется")

# ---------------------------------------------------------------- жизнь и счёт
ok(R.fit_life([{"l": "modest", "d": 5}, {"l": "wealthy", "d": 3}, {"l": "modest", "d": 1}], 11) == [{"l": "modest", "d": 5}, {"l": "wealthy", "d": 3}, {"l": "modest", "d": 3}],
   "пять скромно, три богато, ещё три скромно")
ok(R.fit_life([{"l": "нет"}], 7) == [{"l": "modest", "d": 7}] and R.fit_life([{"l": "poor", "d": 99}, {"l": "modest"}], 7) == [{"l": "poor", "d": 7}], "мусор и лишние дни отброшены")
ok(R.fit_life([{"l": "aristo", "d": 7, "cp": 100}], 7)[0]["cp"] == 1000, "аристократ платит не меньше 10 зм")
work = act("work", "days", days=5)
ok(R.life_cost(hero(), [{"l": "wealthy", "d": 2}, {"l": "modest", "d": 6}], [work]) == {"full": 1400, "cover": 500, "cp": 900}, "заработок идёт на самые дорогие дни")
ok(R.life_cost(hero(), [{"l": "modest", "d": 7}], [], paid=1)["cp"] == 600, "оплаченная ночь второй раз не списывается")
ok(R.cheaper([{"l": "modest", "d": 14}], 14, 600) == [{"l": "modest", "d": 4}, {"l": "poor", "d": 10}], "6 зм на 14 дней: четыре скромно, остальные бедно")
ok(R.cheaper([{"l": "modest", "d": 7}], 7, 0) == [{"l": "wretched", "d": 7}] and R.cheaper([{"l": "modest", "d": 7}], 7, -1) is None, "без гроша — улица; не хватает на занятия — дешевле некуда")
for have in range(0, 3000, 37):
    rows = R.cheaper([{"l": "wealthy", "d": 9}], 9, have)
    assert sum(x["d"] for x in rows) == 9 and R.life_cost(hero(), rows, [])["cp"] <= have, (have, rows)
ok(True, "«дешевле» всегда по карману")
b = R.bill(hero(cp=600), {"life": [{"l": "modest", "d": 7}], "acts": []}, EQ)
ok((b["need"], b["short"], b["left"]) == (700, 100, 0), "не хватает одного золотого")
o = dict(act("crime"), out={"t": "", "good": -1, "fine": 10000})
b = R.bill(hero(cp=5000), {"life": [{"l": "modest", "d": 5}], "acts": [o]}, EQ)
ok((b["need"], b["fine"], b["debt"], b["left"]) == (3000, 2000, 8000, 0), "штраф — сколько есть, остальное долг; в минус не уходит")
ok(R.clean_works([{"a": "нет", "p": {}}, 5, {"a": "craft", "p": {"kind": "own"}, "done": "3", "all": 9}]) ==
   [{"id": 1, "a": "craft", "n": "Ремесло", "done": 3, "all": 9, "mode": "", "p": {"kind": "own"}, "secret": False}], "начатые дела чистятся")
print("ALL OK")
