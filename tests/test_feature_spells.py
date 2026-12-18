"""R31: заклинания от умений, воззваний и практик попадают в лист с подписью, как накладываются."""
from common import *  # noqa: F401,F403
from turntables import dnd_data as D


class _Tags(dict):
    """Подписи заклинаний листа по английскому названию без учёта регистра."""
    def __getitem__(self, k):
        return dict.__getitem__(self, k.lower())

    def __contains__(self, k):
        return dict.__contains__(self, k.lower())


def tags(data):
    return _Tags({s["en"].lower(): s["tag"] for s in D.compute(data)["spells"]})


# тотемный воин: ритуалы «Искателя духов» с 3 ур., «Гуляющий с духами» — с 10
t3, t10 = tags({"class": "barbarian", "subclass": "totem", "level": 3}), tags({"class": "barbarian", "subclass": "totem", "level": 10})
assert "только ритуалом" in t3["Beast Sense"] and "Speak with Animals" in t3 and "Commune with Nature" not in t3
assert "Гуляющий с духами" in t10["Commune with Nature"]

# колдун: Договор цепи и воззвания (аудит R31: Поиск фамильяра, Доспехи мага, Разговор с животными)
w = tags({"class": "warlock", "subclass": "fiend", "level": 11,
          "choices": {"pact": ["chain"], "invocation": ["armor_of_shadows", "beast_speech", "mire_the_mind"]}})
assert "ритуалом" in w["Find Familiar"] and "по желанию" in w["Mage Armor"] and "Speak with Animals" in w
assert "ячейкой договора" in w["Slow"]
# воззвание с требованием уровня не выдаёт заклинание до своего уровня (и не выбирается раньше)
low = tags({"class": "warlock", "level": 3, "choices": {"invocation": ["mire_the_mind"]}})
assert "Slow" not in low

# монах четырёх стихий: практики — за ци; Путь тени — четыре заклинания за 2 ци
m = tags({"class": "monk", "subclass": "four_elements", "level": 11, "choices": {"discipline": ["fist_four_thunders", "flames_phoenix"]}})
assert m["Thunderwave"].endswith("за 2 ци") and "4 ци" in m["Fireball"]
sh = tags({"class": "monk", "subclass": "shadow", "level": 3})
assert all("2 ци" in sh[n] for n in ("Darkness", "Darkvision", "Pass without Trace", "Silence")) and "Minor Illusion" in sh
assert "8 ци" in tags({"class": "monk", "level": 18})["Astral Projection"]

# теневой чародей: «Тьма» с 3 ур. — за единицы чародейства, не «всегда подготовлено»
assert "единицы чародейства" in tags({"class": "sorcerer", "subclass": "shadow", "level": 3})["Darkness"]
assert "Darkness" not in tags({"class": "sorcerer", "subclass": "shadow", "level": 2})

# алхимик: восстановления без ячейки (аудит R31)
a = tags({"class": "artificer", "subclass": "alchemist", "level": 15})
assert "Lesser Restoration" in a and "Greater Restoration" in a and "Heal" in a

# редактор получает заклинания от умений отдельно от «всегда подготовленных»
rows = D.client_picks()["barbarian"]["totem"]
granted = [r for r in rows if r.get("granted")]
assert granted and granted[0]["granted"]["3"]
dw = next(i for i in D.class_options.client_options(D.spell_fx)["tce_druid"]["items"] if i["id"] == "wild_companion")
assert dw["spells"]["granted"]["2"] == [D.spell_by_en("Find Familiar")["id"]]

# лист героя показывает подпись источника
import seed  # noqa: E402,F401  (Мастер gm, игроки pl и pl2 с героями)
gm = client("gm", admin=True, create=False)
ch = q("SELECT c.id FROM characters c JOIN users u ON u.id = c.owner_id WHERE u.username = 'pl' LIMIT 1")[0]
x("UPDATE characters SET data = json_set(data, '$.class', 'barbarian', '$.subclass', 'totem', '$.level', 3) WHERE id = ?",
  (ch["id"],))
html = gm.get(f"/character/{ch['id']}").get_data(as_text=True)
ok("Искатель духов — только ритуалом" in html, "в листе подпись: заклинание от умения и как накладывается")
print("ALL OK: заклинания от умений в листе")
print("ALL OK")
