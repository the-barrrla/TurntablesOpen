"""R21: «Посвящённый в магию» и «Ритуальный заклинатель» — заклинания из списка одного выбранного класса,
характеристика заклинаний — этого класса."""
import json
from common import *  # noqa: F401,F403
from turntables import dnd_data as D

gm = client("gm", admin=True)
cid = q("SELECT id FROM campaigns LIMIT 1")[0]["id"]
sid = lambda en: D.spell_by_en(en)["id"]  # noqa: E731
fighter = {"race": "human", "class": "fighter", "level": 4, "feats": ["magic_initiate"], "choices": {"fstyle": ["defense"]}}

# выбор класса — первый в черте; пока класс не выбран, это долг
calc = D.compute(A.clean_character_data(fighter))
ok(calc["slots"]["mi_class"]["n"] == 1, "у черты есть выбор класса")
# варианты заговоров — только из списка выбранного класса
d = A.clean_character_data(dict(fighter, choices={"fstyle": ["defense"], "mi_class": ["wizard"]}))
c = D.compute(d)
opts = {o["id"] for o in A.pick_options("mi_cantrip", c["slots"]["mi_cantrip"], c, d)}
ok(sid("Fire Bolt") in opts and sid("Guidance") not in opts and sid("Eldritch Blast") not in opts,
   "волшебник: Огненный снаряд есть, Указание (жрец) и Мистический заряд (колдун) — нет")
rituals = {o["id"] for o in A.pick_options("rc_ritual", {"n": 2}, c, dict(d, choices={"rc_class": ["cleric"]}))}
ok(rituals and all("cleric" in D.SPELLS_BY_ID[i]["classes"] for i in rituals), "ритуалы — из списка выбранного класса")

# аудит R21: воин с Мистическим зарядом, Указанием и Лечащим словом — заклинания трёх классов
mixed = dict(fighter, choices={"fstyle": ["defense"], "mi_class": ["warlock"], "mi_cantrip": [sid("Eldritch Blast"), sid("Guidance")],
                               "mi_spell": [sid("Healing Word")]})
ch = x("INSERT INTO characters (campaign_id, owner_id, name, data, created_at, updated_at, updated_by)"
       " VALUES (?, 1, 'Посвящённый', ?, ?, ?, 1)", (cid, json.dumps(A.clean_character_data(mixed)), A.now(), A.now()))
with A.app.test_request_context():
    A.session["uid"] = 1
    pr = [p["text"] for p in A.character_problems(A.get_character(ch))]
ok(any("не из списка выбранного класса" in t and "Указание" in t for t in pr), "в чеке листа — заговор не того класса")
ok(any("не из списка выбранного класса" in t and "Лечащее слово" in t for t in pr), "в чеке листа — заклинание не того класса")

# характеристика заклинаний черты — по классу (у воина она раньше была пустой)
good = D.compute(A.clean_character_data(dict(fighter, choices={"fstyle": ["defense"], "mi_class": ["warlock"],
                                                               "mi_cantrip": [sid("Eldritch Blast"), sid("Minor Illusion")]})))
tag = next(s["tag"] for s in good["spells"] if s["en"] == "Eldritch Blast")
ok("колдун" in tag and "Харизма" in tag, "у заклинания черты подписаны класс и характеристика: " + tag)
ok(any("Харизма" in n for n in good["fx"].get("spell_notes", [])), "в заметках к заклинаниям — характеристика черты")
ok(D.client_data() and D.class_options.client_options()["mi_cantrip"]["class_from"] == "mi_class", "конструктор знает, что заговоры черты — по её классу")
print("ALL OK")
