"""R18: замена известного заклинания при повышении уровня; особое правило Аберрантного разума и Заводной души."""
import json
from common import *  # noqa: F401,F403
from turntables import dnd_data as D

gm = client("gm", admin=True)
cid = q("SELECT id FROM campaigns LIMIT 1")[0]["id"]
sid = lambda en: D.spell_by_en(en)["id"]  # noqa: E731


def spells(cls, level, n, skip=0):
    return [s["id"] for s in D.SPELLS if cls in s["classes"] and s["level"] == level][skip:skip + n]


def make(data):
    data = A.clean_character_data(dict({"race": "human"}, **data))
    return x("INSERT INTO characters (campaign_id, owner_id, name, data, created_at, updated_at, updated_by)"
             " VALUES (?, 1, 'Замена', ?, ?, ?, 1)", (cid, json.dumps(data), A.now(), A.now()))


def plan(ch):
    with A.app.test_request_context():
        A.session["uid"] = 1
        return A.levelup_plan(A.get_character(ch))


def levelup(ch, form):
    lvl = json.loads(q("SELECT data FROM characters WHERE id = ?", (ch,))[0]["data"])["level"]
    lid = x("INSERT INTO levelups (campaign_id, character_id, from_level, created_at) VALUES (?, ?, ?, ?)", (cid, ch, lvl, A.now()))
    r = gm.post(f"/levelup/{lid}", data={"csrf_token": gm.t, "hp_mode": "avg", **form})
    x("UPDATE levelups SET status = 'cancelled' WHERE id = ? AND status = 'pending'", (lid,))
    return r.status_code, json.loads(q("SELECT data FROM characters WHERE id = ?", (ch,))[0]["data"]), r.get_data(as_text=True)


# --- аудит R18: чародей 11 → 12 — прироста известных нет, но одно заклинание можно заменить
known = spells("sorcerer", 0, 6) + spells("sorcerer", 1, 4) + spells("sorcerer", 2, 4) + spells("sorcerer", 3, 4)
sor = make({"class": "sorcerer", "subclass": "draconic", "level": 11, "spell_ids": known, "choices": {"metamagic": ["quickened", "twinned", "careful"], "dragon_ancestor": ["red"]}})
p = plan(sor)
ok(p["new_spells"] == 0 and len(p["swap_from"]) == 12 and p["swap_to"], "R18: чародей 11 → 12 — замена доступна без новых заклинаний")
old, new = spells("sorcerer", 1, 1)[0], spells("sorcerer", 6, 1)[0]
code, saved, html = levelup(sor, {"asi_mode": "plus2", "a1": "cha", "swap_spell_from": old, "swap_spell_to": new})
ok(code == 302 and old not in saved["spell_ids"] and new in saved["spell_ids"] and len(saved["spell_ids"]) == len(known),
   "R18: известное заклинание 1 круга заменено на заклинание 6 круга")
ok(not [s for s in p["swap_to"] if s["level"] > 6], "замена — не выше доступного круга")

# волшебнику замена не положена (у него книга)
wz = make({"class": "wizard", "level": 4, "spell_ids": spells("wizard", 0, 4) + spells("wizard", 1, 12)})
ok(not plan(wz)["swap_from"], "у волшебника нет замены известных")

# рыцарь: замена на заклинание вне школ, когда свободный выбор уже занят, — отклонена
ek_known = [sid("Shield"), sid("Magic Missile"), sid("Sleep")]   # Усыпление — свободный выбор 3 ур.
ek = make({"class": "fighter", "subclass": "eldritch", "level": 3, "choices": {"fstyle": ["defense"]},
           "spell_ids": [sid("Fire Bolt"), sid("Light")] + ek_known})
p = plan(ek)
ok(any(s["exception"] for s in p["swap_to"]), "рыцарю предлагаются и заклинания вне школ (с пометкой)")
code, saved, html = levelup(ek, {"asi_mode": "plus2", "a1": "str", "spell": [sid("Thunderwave")], "swap_spell_from": sid("Shield"), "swap_spell_to": sid("Charm Person")})
ok(code == 200 and sid("Shield") in saved["spell_ids"] and "вне школ подкласса" in html, "R18: рыцарь — второе заклинание вне школ не принято")
code, saved, html = levelup(ek, {"asi_mode": "plus2", "a1": "str", "spell": [sid("Thunderwave")], "swap_spell_from": sid("Sleep"), "swap_spell_to": sid("Charm Person")})
ok(code == 302 and sid("Charm Person") in saved["spell_ids"] and sid("Sleep") not in saved["spell_ids"],
   "R18: рыцарь заменил свободное заклинание другим вне школ")

# --- Аберрантный разум 6 → 7: заклинание подкласса — на прорицание/очарование того же круга
ab = make({"class": "sorcerer", "subclass": "aberrant_mind", "level": 6,
           "spell_ids": spells("sorcerer", 0, 5) + spells("sorcerer", 1, 7), "choices": {"metamagic": ["quickened", "twinned"]}})
p = plan(ab)
ok({s["en"] for s in p["sub_swap_from"]} >= {"Arms of Hadar", "Calm Emotions"} and p["sub_swap_to"]
   and all(s["school"] in ("Прорицание", "Очарование") for s in p["sub_swap_to"]), "аберрантный разум: что и на что можно заменить")
code, saved, html = levelup(ab, {"spell": spells("sorcerer", 1, 1, 7), "swap_sub_from": sid("Arms of Hadar"), "swap_sub_to": sid("Fireball")})
ok(code == 200 and "того же круга" in html, "на заклинание другой школы и круга — нельзя")
code, saved, html = levelup(ab, {"spell": spells("sorcerer", 1, 1, 7), "swap_sub_from": sid("Arms of Hadar"), "swap_sub_to": sid("Hideous Laughter")})
ok(code == 302 and saved["subclass_swaps"] == {sid("Arms of Hadar"): sid("Hideous Laughter")}, "замена заклинания подкласса сохранена")
sheet = {s["en"]: s["tag"] for s in D.compute(saved)["spells"]}
ok("Arms of Hadar" not in sheet and "вместо «Руки Хадара»" in sheet["Hideous Laughter"], "в листе — новое заклинание с пометкой, старого нет")
print("ALL OK")
