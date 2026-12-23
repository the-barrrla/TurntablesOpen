"""Заклинания не из списка класса: взятое через «Все заклинания» в конструкторе («Кодировка мыслей» нет ни в
одном списке, «Лечение ран» у волшебника) — «не по правилам», игрок видит сам и отправляет Мастеру «На решение».
Своё не помечается: список класса, открытые умениями списки (Божественная душа), выданное умениями (Тайны магии),
список волшебника у мистического рыцаря."""
import json

from common import *  # noqa: F401,F403
import seed  # noqa: F401
seed.free_sheets()        # здесь проверяют другое: игрок правит своего героя сам

from turntables import rulings as R

pl2 = client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]
sheet = lambda: json.loads(q("SELECT data FROM characters WHERE id=?", (elara,))[0]["data"])  # noqa: E731
HEAD = "Заклинания не из списка класса"

base = sheet()
base.update({"spell_ids": ["fire-bolt", "mage-hand", "light", "burning-hands", "magic-missile", "shield", "detect-magic",
                           "feather-fall", "identify"], "prepared_ids": []})
x("UPDATE characters SET data=?, updated_at=? WHERE id=?", (json.dumps(base, ensure_ascii=False), A.now() + "o", elara))


def offlist(data):
    """Пометка «не из списка класса» для героя с такими данными листа (или None)."""
    with A.app.test_request_context():
        A.g.user = None
        ch = A.load_characters("c.id = ?", (elara,))[0]
        return next((p for p in A.character_problems(R.hypothetical(ch, data)) if p["text"].startswith(HEAD)), None)


def check(data):
    return pl2.post(f"/character/{elara}/rules-check", data={"csrf_token": pl2.t, "data": json.dumps(data)}).get_json()


ok(offlist(base) is None and check(base)["items"] == [], "волшебница со своими заклинаниями — без пометки")

# заговор, которого нет ни в одном списке, и заклинание чужого класса
enc = dict(base, spell_ids=["fire-bolt", "mage-hand", "encode-thoughts"] + base["spell_ids"][3:])
p = offlist(enc)
ok(p and p["level"] == "warn" and p["sec"] == "spells" and "Кодировка мыслей" in p["text"] and "согласуйте с Мастером" in p["text"],
   "«Кодировка мыслей» — «не из списка класса», согласовать с Мастером")
ok(R.is_rule(p["text"]), "это нарушение, а не долг выбора — идёт «На решение»")
cure = dict(enc, spell_ids=enc["spell_ids"] + ["cure-wounds"])
ok("Кодировка мыслей, Лечение ран" in offlist(cure)["text"], "заклинание жреца у волшебницы — в том же списке")
j = check(enc)
ok(len(j["items"]) == 1 and j["items"][0]["text"].startswith(HEAD) and j["mode"] == "a", "игрок видит сам до сохранения")

r = pl2.post(f"/character/{elara}/edit", data={"csrf_token": pl2.t, "name": "Элара", "campaign_id": cid,
                                              "data": json.dumps(enc, ensure_ascii=False), "rules_ack": "1"})
ok(r.status_code == 302 and "encode-thoughts" in sheet()["spell_ids"], "«Отправить Мастеру» — сохранено")
pend = q("SELECT * FROM rulings WHERE status='pending' AND character_id=?", (elara,))
ok(len(pend) == 1 and "Кодировка мыслей" in pend[0]["items"], "вопрос «На решение» у Мастера")

# своё не помечается
ok(offlist(dict(base, **{"class": "sorcerer", "subclass": "divine_soul", "spell_ids": ["fire-bolt", "light", "mage-hand", "message",
                                                                                         "cure-wounds", "shield"]})) is None,
   "Божественная душа: список жреца открыт умением")
ok(offlist(dict(base, **{"class": "bard", "level": 10, "subclass": "lore", "choices": {"magic_secrets": ["fireball", "counterspell"]},
                         "spell_ids": ["vicious-mockery", "fireball"]})) is None, "Тайны магии — выданное умением")
ek = dict(base, **{"class": "fighter", "level": 3, "subclass": "eldritch", "spell_ids": ["fire-bolt", "light", "shield", "magic-missile"]})
ok(offlist(ek) is None, "мистический рыцарь — по списку волшебника")
ok("Лечение ран" in offlist(dict(ek, spell_ids=ek["spell_ids"] + ["cure-wounds"]))["text"], "у рыцаря заклинание жреца — пометка")
ok("Огненный снаряд" in offlist(dict(base, **{"class": "fighter", "level": 1, "spell_ids": ["fire-bolt"]}))["text"],
   "у воина без заклинаний — пометка")
print("ALL OK")
