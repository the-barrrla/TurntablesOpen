"""Разделы 9 и 16: сводка «было → стало» на странице повышения уровня — хиты, мастерство, ячейки, ресурсы, растущие
числа, новые умения, заклинания «сами» и то, что нужно выбрать."""
import json
from common import *  # noqa: F401,F403
import seed  # noqa: F401  (Мастер gm, игроки pl и pl2 с героями)
from turntables import classes_data as C
from turntables import dnd_data as D
from turntables import subclasses_data

gm = seed.gm
cid = seed.cid
hero = q("SELECT c.id FROM characters c JOIN users u ON u.id = c.owner_id WHERE u.username = 'pl' LIMIT 1")[0]["id"]


def summary(**data):
    data = dict({"race": "human", "abilities_base": {"str": 12, "dex": 16, "con": 14, "int": 14, "wis": 14, "cha": 14}}, **data)
    x("UPDATE characters SET data = ?, updated_at = ? WHERE id = ?", (json.dumps(data), A.now() + str(len(json.dumps(data))), hero))
    with A.app.test_request_context():
        A.session["uid"] = 1
        ch = A.get_character(hero)
        s = A.levelup_summary(ch, A.levelup_plan(ch))
    return s, {r["name"]: (r["old"], r["new"]) for r in s["rows"]}


s, rows = summary(**{"class": "monk", "level": 4})
ok(rows["Уровень"] == (4, 5) and rows["Бонус мастерства"] == ("+2", "+3") and rows["Кости хитов"] == ("4к8", "5к8"),
   "монах 4 → 5: уровень, бонус мастерства, кости хитов")
ok(rows["Ци"] == (4, 5) and "Дополнительная атака" in s["features"], "ресурс «Ци» 4 → 5, новое умение названо")
ok(rows["Максимум хитов"][0] == D.compute({"class": "monk", "level": 4, "abilities_base": {"con": 14}})["hp"] and s["hp"]["con"] == 2
   and s["hp"]["avg"] == 5, "хиты: нынешний максимум и данные для живого пересчёта")
ok(len(rows) == len(s["rows"]), "строки сводки не повторяются")

s, rows = summary(**{"class": "wizard", "level": 2, "spell_ids": []})
ok(rows["Ячейки 1 круга"] == (3, 4) and rows["Ячейки 2 круга"] == ("—", 2) and rows["Готовите заклинаний"] == (4, 5),
   "волшебник 2 → 3: ячейки и число подготовленных")
ok(any(c.startswith("заклинания") for c in s["choose"]), "что нужно выбрать — в сводке")

s, rows = summary(**{"class": "cleric", "subclass": "twilight", "level": 2})
ok({"Лунный луч", "Видение невидимого"} <= set(s["auto"]), "жрец сумерек 2 → 3: заклинания домена — в «сами»")
s, rows = summary(**{"class": "fighter", "level": 2})
ok(s["note"] and "воинский архетип" in " ".join(s["choose"]).lower(), "выбор подкласса на этом уровне назван, сводка — без его умений")
s, rows = summary(**{"class": "warlock", "level": 2})
ok(rows["Ячейки договора"] == ("2 × 1 круг", "2 × 2 круг"), "колдун 2 → 3: круг ячеек договора")
s, rows = summary(**{"class": "monk", "level": 5, "race": "tabaxi"})
ok(rows["Скорость"][1] == rows["Скорость"][0] + 5 and rows["Лазание"][1] == rows["Лазание"][0] + 5,
   f"табакси-монах 5 → 6: ходьба и врождённое лазание +5: {rows['Скорость']}, {rows.get('Лазание')}")
s, rows = summary(**{"class": "sorcerer", "subclass": "storm", "level": 17})
ok(rows.get("Полёт") == ("—", 60) and "Скорость" not in rows, f"штормовой чародей 17 → 18: появился полёт: {rows.get('Полёт')}")
s, rows = summary(**{"class": "barbarian", "level": 19})
ok(rows["Ярость"] == (6, "∞"), "варвар 19 → 20: ярость без ограничений")

# одно число — одна строка, и названа она так же, как в таблице класса
s, rows = summary(**{"class": "wizard", "level": 2, "spell_ids": []})
ok(rows["Заклинаний в книге (минимум)"] == (8, 10) and sum("подготовить" in n or "отовите" in n or "в книге" in n for n in rows) == 2,
   f"волшебник: книга и подготовка — по одной строке: {list(rows)}")
NAMES, wrong = {"Известных заговоров", "Известных заклинаний", "Заклинаний в книге (минимум)", "Готовите заклинаний"}, []
for c in D.CLASSES:
    for sub in [None] + [k for k in ("eldritch", "arcane_trickster") if (c["id"], k) in subclasses_data.SUBCLASSES_BY_KEY]:
        for lv in range(3 if sub else 1, 20):
            s, rows = summary(**dict({"class": c["id"], "level": lv}, **({"subclass": sub} if sub else {})))
            table = {n: (b, a) for n, b, a in C.scaling_diff(c["id"], sub, lv + 1, {"str": 1, "dex": 3, "con": 2, "int": 2, "wis": 2, "cha": 2}) if n in NAMES}
            mine = {n: tuple(map(str, v)) for n, v in rows.items() if n in NAMES or "известно" in n or n.startswith(("Можно", "Заклинаний"))}
            wrong += [(c["id"], sub, lv, mine, table)] if mine != table else []
ok(not wrong, f"все классы, уровни 2–20: заговоры, заклинания и подготовка — по строке, числа как в таблице класса: {wrong[:3]}")

x("INSERT INTO levelups (campaign_id, character_id, from_level, created_at) VALUES (?, ?, 19, ?)", (cid, hero, A.now()))
lid = q("SELECT id FROM levelups ORDER BY id DESC LIMIT 1")[0]["id"]
html = gm.get(f"/levelup/{lid}").get_data(as_text=True)
ok('id="lu-summary"' in html and "Было → стало" in html and 'data-sum="hp"' in html and 'data-sum="ab-con"' in html,
   "страница повышения: блок сводки с живыми строками хитов и характеристик")
print("ALL OK: сводка повышения")
print("ALL OK")
