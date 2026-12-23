"""Раздел 9: вложенные выборы (R04) и выборы черты (R05) делаются в том же повышении уровня."""
import json
from common import *  # noqa: F401,F403
from turntables import dnd_data as D

gm = client("gm", admin=True)
cid = q("SELECT id FROM campaigns LIMIT 1")[0]["id"]


def spells(cls, level, n, skip=0):
    return [s["id"] for s in D.SPELLS if cls in s["classes"] and s["level"] == level and s["en"] != "Mage Hand"][skip:skip + n]


def make(data):
    data = A.clean_character_data(dict({"race": "human", "background": "sage"}, **data))
    return x("INSERT INTO characters (campaign_id, owner_id, name, data, created_at, updated_at, updated_by)"
             " VALUES (?, 1, 'Выбор', ?, ?, ?, 1)", (cid, json.dumps(data), A.now(), A.now()))


def levelup(ch, form, page=False):
    lvl = json.loads(q("SELECT data FROM characters WHERE id = ?", (ch,))[0]["data"])["level"]
    lid = x("INSERT INTO levelups (campaign_id, character_id, from_level, created_at) VALUES (?, ?, ?, ?)",
            (cid, ch, lvl, A.now()))
    html = gm.get(f"/levelup/{lid}").get_data(as_text=True) if page else ""
    r = gm.post(f"/levelup/{lid}", data={"csrf_token": gm.t, "hp_mode": "avg", **form})
    with gm.session_transaction() as s:
        flashes = " ".join(m for _c, m in s.pop("_flashes", []))
    x("UPDATE levelups SET status = 'cancelled' WHERE id = ? AND status = 'pending'", (lid,))
    return r.status_code, json.loads(q("SELECT data FROM characters WHERE id = ?", (ch,))[0]["data"]), flashes + r.get_data(as_text=True), html


# --- R04: колдун 2 → 3 с Договором гримуара — три заговора любых классов на том же повышении
eb = D.spell_by_en("Eldritch Blast")["id"]   # «Мучительный взрыв» требует знать Мистический заряд
wl = make({"class": "warlock", "subclass": "fiend", "level": 2, "spell_ids": [eb] + [s for s in spells("warlock", 0, 2) if s != eb][:1] + spells("warlock", 1, 3),
           "choices": {"invocation": ["agonizing_blast", "armor_of_shadows"]}})
new_spell = spells("warlock", 1, 1, 3)
code, saved, msg, html = levelup(wl, {"pick:pact": "tome", "spell": new_spell}, page=True)
ok('data-parent="pick:pact=tome"' in html, "на странице есть скрытый блок заговоров гримуара")
ok(code == 200 and saved["level"] == 2 and "Заговоры любых классов" in msg, "R04: гримуар без трёх заговоров — повышение отклонено")
tome = [s["id"] for s in D.SPELLS if s["level"] == 0 and "cleric" in s["classes"]][:3]
code, saved, msg, _ = levelup(wl, {"pick:pact": "tome", "pick:any_cantrip": tome, "spell": new_spell})
ok(code == 302 and saved["choices"]["pact"] == ["tome"] and saved["choices"]["any_cantrip"] == tome,
   "R04: Договор гримуара и три его заговора сохранены одним повышением")
calc = D.compute(saved)
ok(not calc["slots"]["any_cantrip"]["n"] - len(calc["chosen"]["any_cantrip"]), "R04: после сохранения заговоры гримуара не недобраны")

# --- R05: волшебник 3 → 4 берёт «Посвящённого в магию» — 2 заговора и заклинание 1 круга в том же повышении
wz = make({"class": "wizard", "subclass": "evocation", "level": 3, "spell_ids": spells("wizard", 0, 3) + spells("wizard", 1, 10)})
form = {"asi_mode": "feat", "feat": "magic_initiate", "spell": spells("wizard", 0, 1, 3) + spells("wizard", 1, 2, 10)}
code, saved, msg, html = levelup(wz, form, page=True)
ok('data-parent="feat=magic_initiate"' in html and 'data-parent="feat=martial_adept"' in html,
   "на странице — скрытые блоки выборов черт «Посвящённый в магию» и «Боевой адепт»")
ok(code == 200 and saved["level"] == 3 and "Посвящённый в магию" in msg, "R05: черта без её заговоров и заклинания — отклонено")
mi_c = [s["id"] for s in D.SPELLS if s["level"] == 0 and "cleric" in s["classes"]][:2]
mi_s = [s["id"] for s in D.SPELLS if s["level"] == 1 and "cleric" in s["classes"]][:1]
code, saved, msg, _ = levelup(wz, dict(form, **{"pick:mi_class": "cleric", "pick:mi_cantrip": mi_c, "pick:mi_spell": mi_s}))
ok(code == 302 and saved["feats"] == ["magic_initiate"] and saved["choices"]["mi_cantrip"] == mi_c
   and saved["choices"]["mi_spell"] == mi_s, "R05: «Посвящённый в магию» со своими заговорами и заклинанием сохранён")
# «Боевой адепт» на повышении воина — два приёма
ft = make({"class": "fighter", "subclass": "champion", "level": 3, "choices": {"fstyle": ["defense"]}})
code, saved, msg, _ = levelup(ft, {"asi_mode": "feat", "feat": "martial_adept", "pick:maneuver": ["riposte", "parry"]})
ok(code == 302 and saved["choices"]["maneuver"] == ["riposte", "parry"], "R05: «Боевой адепт» — приёмы выбраны в том же повышении")

# --- навык и инструмент от черты — сразу при повышении, а не потом в конструкторе
fighter = lambda: make({"class": "fighter", "subclass": "champion", "level": 3, "choices": {"fstyle": ["defense"]}})      # noqa: E731
ft = fighter()
form = {"asi_mode": "feat", "feat": "skill_expert", "feat_asi": "str"}
code, saved, msg, html = levelup(ft, form, page=True)
for fid in ("skill_expert", "squat_nimbleness", "artificer_initiate", "prodigy", "skilled", "linguist"):
    ok(f'data-parent="feat={fid}"' in html, f"на странице есть выбор владений черты {fid}")
ok('data-needs="skill:stealth"' in html, "компетентность — и в навыке, который даёт эта же черта")
ok(code == 200 and saved["level"] == 3 and "Навык эксперта: выберите ещё 1" in msg, "без навыка черта не сохраняется")
code, saved, msg, _ = levelup(ft, dict(form, **{"pick:prof:feat:skill_expert:skills": "skill:stealth", "pick:skill_expert_expert": "survival"}))
ok(code == 200 and saved["level"] == 3, "компетентность в навыке без владения — отклонено")
code, saved, msg, _ = levelup(ft, dict(form, **{"pick:prof:feat:skill_expert:skills": "skill:stealth", "pick:skill_expert_expert": "stealth"}))
sk = next(s for s in D.compute(saved)["skills"] if s["id"] == "stealth")
ok(code == 302 and saved["proficiency_choices"]["feat:skill_expert:skills"] == ["skill:stealth"] and sk["prof"] and sk["expert"], "навык и компетентность в нём взяты одним повышением")
ok("Навык эксперта: Скрытность" in q("SELECT text FROM log_entries ORDER BY id DESC")[0]["text"], "и записаны в журнал")
ft = fighter()
form = {"asi_mode": "feat", "feat": "skilled"}
code, saved, msg, _ = levelup(ft, dict(form, **{"pick:prof:feat:skilled:training": ["skill:stealth", "skill:history", "tool:thieves-tools"]}))
ok(code == 200, "навык, которым герой уже владеет (предыстория), не засчитывается")
code, saved, msg, _ = levelup(ft, dict(form, **{"pick:prof:feat:skilled:training": ["skill:stealth", "tool:lute", "tool:thieves-tools"]}))
ok(code == 302 and set(saved["proficiency_choices"]["feat:skilled:training"]) == {"skill:stealth", "tool:lute", "tool:thieves-tools"}, "«Одарённый»: навык и два инструмента")
print("ALL OK")
