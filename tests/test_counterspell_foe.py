"""RC-06: «Контрзаклинание» врага против заклинания более высокого круга — проверка к20 + модификатор базовой
характеристики заклинателя. Раньше у существа из бестиария прибавка была 0, а вписать сумму в поле 1–20 нельзя."""
import json
import re

from common import *
import seed  # noqa: F401
from turntables import bestiary, monster_spells

gm, pl2 = client("gm", admin=True, create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]
E, ACT = f"pc:{elara}", f"/campaign/{cid}/action"
SP = ["counterspell", "fire-bolt", "fireball", "cone-of-cold"]
d = json.loads(q("SELECT data FROM characters WHERE id=?", (elara,))[0]["data"])
d.update({"class": "wizard", "level": 9, "abilities_base": {"str": 8, "dex": 14, "con": 14, "int": 18, "wis": 12, "cha": 10},
          "spell_ids": SP, "prepared_ids": SP})
x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), elara))

# --- модификатор из статблока
mage_sb = next(m for m in bestiary.SRD if m["name"] == "Маг")
ms = monster_spells.parse(mage_sb)
ok(ms["ability"] == "int" and ms["mod"] == 3, f"Маг: Интеллект 17 → модификатор +3: {ms['ability']} {ms['mod']}")
lich = monster_spells.parse(next(m for m in bestiary.SRD if m["name"] == "Лич"))
ok(lich["mod"] == 5, f"Лич: Интеллект 20 → +5: {lich['mod']}")
arc = monster_spells.parse(next(m for m in bestiary.SRD if m["name"] == "Арканалот"))
ok(arc["mod"] == 5, f"Арканалот: врождённое колдовство от Харизмы (+3), но «Контрзаклинание» — в списке от Интеллекта 20 → +5: {arc['mod']}")
cs = [(m["name"], p["mod"], p["attack"], m["pb"]) for m in bestiary.SRD for p in [monster_spells.parse(m)]
      if p and any(s["id"] == "counterspell" for s in p["spells"])]
ok(len(cs) >= 10, f"существ с «Контрзаклинанием» в бестиарии: {len(cs)}")
bad = [c for c in cs if c[2] and int(c[2]) - c[3] != c[1]]
ok(not bad, f"у каждого из них модификатор сходится с «+N к попаданию» минус бонус мастерства: {bad}")
own = {"ab": [10] * 6, "cr_n": 5, "traits": [{"n": "Использование заклинаний", "l": "(Сл спасброска от заклинания 15, +7 к попаданию атаками "
                                                 "заклинаниями). Заговоры (неограниченно): огненный снаряд; 3 уровень (2 ячейки): контрзаклинание"}]}
p = monster_spells.parse(own)
ok(p and p["ability"] == "" and p["mod"] == 4, f"свой враг без названной характеристики: +7 к попаданию при ПО 5 (бонус +3) → +4: {p and p['mod']}")
own["traits"][0]["l"] = own["traits"][0]["l"].replace(", +7 к попаданию атаками заклинаниями", "")
ok(monster_spells.parse(own)["mod"] == 4, "только Сл 15: 15 − 8 − 3 = +4")

# --- в бою
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
r = gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [elara], "enemies": json.dumps(
    [{"enemy_pick": "Маг", "enemy_count": "1", "hp_mode": "std"}, {"enemy_pick": "Гоблин", "enemy_count": "1", "hp_mode": "std"}])})
ok(r.status_code in (200, 302), "бой начат")
en = {re.sub(r"\s+\d+$", "", r["name"]): f"en:{r['id']}" for r in q("SELECT id, name FROM combatants WHERE kind='enemy'")}
mage, gob = en["Маг"], en["Гоблин"]
CS = {"src_sel": "src-spell=counterspell", "desc": "Контрзаклинание", "econ": "reaction", "effect": "none"}


def hp(k):
    return q("SELECT hp FROM combatants WHERE id=?", (k[3:],))[0]["hp"]


def last():
    return q("SELECT text FROM log_entries WHERE kind='action' ORDER BY id DESC LIMIT 1")[0]["text"]


def cone():
    x("UPDATE combatants SET hp = hp_max WHERE id = ?", (gob[3:],))
    s = json.loads(q("SELECT state FROM combatants WHERE id=?", (mage[3:],))[0]["state"] or "{}")
    s["slots_used"] = {}
    x("UPDATE combatants SET state = ?, econ = '{}' WHERE id = ?", (json.dumps(s, ensure_ascii=False), mage[3:]))
    x("UPDATE spell_casts SET status = 'old'")
    x("DELETE FROM character_state WHERE character_id = ?", (elara,))
    r = pl2.post(ACT, data={"csrf_token": pl2.t, "actor": E, "type": "spell", "econ": "free", "override": "1", "src_sel": "src-spell=cone-of-cold",
                            "desc": "Конус холода", "cast_way": "slot", "slot": "5", "effect": "damage", "amount": "3", "dtype": "холод", "target": gob})
    ok(r.status_code == 302, "Элара накладывает «Конус холода» ячейкой 5 круга")


def counter(d20):
    r = gm.post(ACT, data=dict({"csrf_token": gm.t, "actor": mage, "type": "spell", "override": "1", "slot": "3", "cs_d": str(d20)}, **CS))
    ok(r.status_code == 302, f"маг отвечает «Контрзаклинанием» ячейкой 3 круга, к20 = {d20}")
    return last()


h = gm.get(f"{ACT}?actor={mage}&ty=spell").get_data(as_text=True)
ok(re.search(r"chk: (-?\d+)", h).group(1) == "3", "в окне Мастера у мага прибавка к проверке «+ 3»")
h = pl2.get(f"{ACT}?actor={E}&ty=spell").get_data(as_text=True)
ok(re.search(r"chk: (-?\d+)", h).group(1) == "4", "у Элары (Интеллект 18) — «+ 4», как раньше")

full = hp(gob)
cone()
ok(hp(gob) == full - 3, "гоблин получил урон конуса")
line = counter(13)
ok("прервано: проверка 16 против Сл 15" in line, f"13 + 3 = 16 против Сл 15 — прервано: {line}")
ok(hp(gob) == full, "урон прерванного заклинания снят")

cone()
line = counter(11)
ok("не прервано: проверка 14 против Сл 15" in line, f"11 + 3 = 14 — не прервано: {line}")
ok(hp(gob) == full - 3, "урон остался")

print("ALL OK")
