"""Свой класс с костью хитов к20 (F-053): бросок выше 12 при повышении уровня сохраняется как есть, хиты растут на выпавшее."""
import json

from forge_kit import *  # noqa: F401,F403

pl = client("pl", create=False)
big = save("class", klass("Громила", hit_die=20))
hero = tor["id"]
data = {**json.loads(tor["data"]), "race": "human", "class": big, "subclass": "", "level": 2, "choices": {}, "spell_ids": [], "prepared_ids": [], "hp_max": 0, "hp_rolls": {},
        "abilities_base": {"str": 15, "dex": 14, "con": 16, "int": 12, "wis": 10, "cha": 8}}
x("UPDATE characters SET data = ?, updated_at = ? WHERE id = ?", (json.dumps(data, ensure_ascii=False), A.now() + "1", hero))


def sheet():
    with A.app.test_request_context():
        ch = A.get_character(hero)
        return ch["data"], ch["calc"]


d0, c0 = sheet()
con = int(str(next(a["mod"] for a in c0["abilities"] if a["id"] == "con")).replace("+", "").replace("−", "-"))
ok(c0["cls"]["hit_die"] == 20 and c0["level"] == 2, f"герой — «Громила» 2 уровня, кость хитов к{c0['cls']['hit_die']}")
x("INSERT INTO levelups (campaign_id, character_id, from_level, created_at) VALUES (?, ?, ?, ?)", (cid_, hero, 2, A.now()))
lid = q("SELECT id FROM levelups ORDER BY id DESC LIMIT 1")[0]["id"]
page = pl.get(f"/levelup/{lid}")
ok(page.status_code == 200 and "к20" in page.get_data(as_text=True), "страница повышения открыта, на ней кость к20")
r = pl.post(f"/levelup/{lid}", data={"csrf_token": pl.t, "hp_mode": "roll", "hp_roll": "17"}, follow_redirects=True)
d1, c1 = sheet()
ok(c1["level"] == 3, f"уровень применён: {c1['level']} ({r.status_code})")
ok(d1["hp_rolls"].get("3") == 17, f"в листе записан выпавший бросок: {d1['hp_rolls']}")
ok(c1["hp"] - c0["hp"] == 17 + con, f"хиты выросли на выпавшее и Телосложение: {c0['hp']} → {c1['hp']} (ждали +{17 + con})")

# разбор листа: бросок не больше кости класса, который рос на этом уровне
ok(A.clean_character_data({**d1, "hp_rolls": {"2": 20, "3": 13}})["hp_rolls"] == {"2": 20, "3": 13}, "к20: броски 13–20 сохраняются")
ok(A.clean_character_data({**d1, "class": "fighter", "class_path": [], "classes": [], "hp_rolls": {"2": 20, "3": 9}})["hp_rolls"] == {"2": 10, "3": 9},
   "у воина (к10) бросок 20 по-прежнему срезается до кости")
ok(A.clean_character_data({**d1, "hp_rolls": {"2": 99, "3": 0}})["hp_rolls"] == {"2": 20, "3": 1}, "выше к20 и ниже 1 — в границы")
print("ALL OK")
