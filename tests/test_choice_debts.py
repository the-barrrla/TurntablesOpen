"""Раздел 9: «долги выбора» — повышение уровня считает положенное минус выбранное; лишнее не принимается,
недобор — только с отметкой «выберу позже» и остаётся на листе и в следующем повышении."""
import json
from common import *  # noqa: F401,F403
from turntables import dnd_data as D

gm = client("gm", admin=True)
cid = q("SELECT id FROM campaigns LIMIT 1")[0]["id"]


def spells(cls, level, n, skip=0):
    return [s["id"] for s in D.SPELLS if cls in s["classes"] and s["level"] == level][skip:skip + n]


def make(data):
    data = A.clean_character_data(dict({"race": "human", "background": "sage"}, **data))
    return x("INSERT INTO characters (campaign_id, owner_id, name, data, created_at, updated_at, updated_by)"
             " VALUES (?, 1, 'Долг', ?, ?, ?, 1)", (cid, json.dumps(data), A.now(), A.now()))


def levelup(ch, form):
    lvl = json.loads(q("SELECT data FROM characters WHERE id = ?", (ch,))[0]["data"])["level"]
    lid = x("INSERT INTO levelups (campaign_id, character_id, from_level, created_at) VALUES (?, ?, ?, ?)",
            (cid, ch, lvl, A.now()))
    r = gm.post(f"/levelup/{lid}", data={"csrf_token": gm.t, "hp_mode": "avg", **form})
    with gm.session_transaction() as s:
        flashes = [m for _c, m in s.pop("_flashes", [])]
    x("UPDATE levelups SET status = 'cancelled' WHERE id = ? AND status = 'pending'", (lid,))
    return r.status_code, json.loads(q("SELECT data FROM characters WHERE id = ?", (ch,))[0]["data"]), " ".join(flashes) + r.get_data(as_text=True)


def plan(ch):
    with A.app.test_request_context():
        A.session["uid"] = 1
        return A.levelup_plan(A.get_character(ch))


def problems(ch):
    with A.app.test_request_context():
        A.session["uid"] = 1
        return [p["text"] for p in A.character_problems(A.get_character(ch))]


# --- R02: волшебник 2 → 3 — заговоры и заклинания раздельно; 7 заклинаний вместо 2 не принимаются
base = spells("wizard", 0, 3) + spells("wizard", 1, 8)
wiz = make({"class": "wizard", "subclass": "evocation", "level": 2, "spell_ids": base})
p = plan(wiz)
ok(p["new_cantrips"] == 0 and p["new_spells"] == 2, "волшебник 2 → 3: заговоров 0, в книгу 2")
code, saved, html = levelup(wiz, {"spell": spells("wizard", 0, 3, 3) + spells("wizard", 1, 4, 8)})
ok(code == 200 and saved["level"] == 2 and "Выбрано 3 заговоров" in html and "Выбрано 4 заклинаний" in html,
   "R02: 3 заговора и 4 заклинания при положенных 0 и 2 — отклонено")

# --- R03: недобор без отметки не проходит; с отметкой — остаётся долгом в листе и в следующем повышении
code, saved, html = levelup(wiz, {})
ok(code == 200 and saved["level"] == 2 and "Не всё выбрано" in html, "R03: повышение без заклинаний и без «выберу позже» — отклонено")
code, saved, html = levelup(wiz, {"defer_choices": "1"})
ok(code == 302 and saved["level"] == 3, "R03: с «выберу позже» повышение проходит")
ok("Заклинания в книге: выбрано 8 из 10" in problems(wiz), "R03: долг виден в «Нужно выбрать» на листе")
p = plan(wiz)
ok(p["new_cantrips"] == 1 and p["new_spells"] == 4, "R03: следующее повышение 3 → 4 возвращает пропущенное — 1 заговор и 2 + 2 заклинания")
code, saved, _ = levelup(wiz, {"asi_mode": "plus2", "a1": "int", "spell": spells("wizard", 0, 1, 3) + spells("wizard", 1, 4, 8)})
ok(code == 302 and saved["level"] == 4 and not [t for t in problems(wiz) if "Заклинания" in t or "Заговоры" in t],
   "R03: долг закрыт на следующем повышении")
# книга волшебника сверх минимума — не ошибка, и два бесплатных заклинания всё равно положены
rich = make({"class": "wizard", "level": 2, "spell_ids": base + spells("wizard", 1, 3, 8)})
ok(plan(rich)["new_spells"] == 2 and not [t for t in problems(rich) if "книге" in t], "переписанные в книгу сверх минимума — не лишние")

# --- известные заклинания барда: 1 → 2 даёт одно заклинание, лишние не принимаются
bard = make({"class": "bard", "level": 1, "spell_ids": spells("bard", 0, 2) + spells("bard", 1, 4)})
ok(plan(bard)["new_spells"] == 1, "бард 1 → 2: одно известное заклинание")
code, saved, html = levelup(bard, {"spell": spells("bard", 1, 2, 4)})
ok(code == 200 and "Выбрано 2 заклинаний" in html, "бард: лишнее известное заклинание отклонено")

# --- компетентность плута 5 → 6 и инфузии изобретателя 5 → 6 — по долгу, лишнее отклоняется
rogue = make({"class": "rogue", "subclass": "thief", "level": 5, "expertise": ["stealth", "acrobatics"],
              "proficiency_choices": {"class:rogue:skills": ["skill:stealth", "skill:acrobatics", "skill:perception", "skill:deception"]}})
p = plan(rogue)
ok(p["expertise_n"] == 2, "плут 5 → 6: две новых компетентности")
code, saved, html = levelup(rogue, {"asi_mode": "plus2", "a1": "dex"})
ok(code == 200 and "компетентность 0 из 2" in html, "без компетентности и без «выберу позже» — отклонено")
code, saved, html = levelup(rogue, {"asi_mode": "plus2", "a1": "dex", "expertise": ["perception", "deception"]})
ok(code == 302 and set(saved["expertise"]) == {"stealth", "acrobatics", "perception", "deception"}, "компетентность выбрана")
art = make({"class": "artificer", "level": 5, "infusions": ["enhanced_defense", "enhanced_weapon", "homunculus", "repeating_shot"],
            "spell_ids": spells("artificer", 0, 2)})
p = plan(art)
ok(p["new_inf"] == 2, "изобретатель 5 → 6: две новых инфузии")
code, saved, html = levelup(art, {"infusion": ["mind_sharpener", "returning_weapon", "radiant_weapon"]})
ok(code == 200 and "Инфузий выбрано 3" in html, "лишняя инфузия отклонена")

# --- найдено проходом 1 → 20: заговор круга земли и тот же заговор в общем списке — нельзя дважды
land_c = spells("druid", 0, 1)
druid = make({"class": "druid", "level": 1, "spell_ids": spells("druid", 0, 1, 1)})   # второй заговор — долг
code, saved, html = levelup(druid, {"subclass": "land", "pick:land_cantrip": land_c, "spell": land_c})
ok(code == 200 and "Уже выбрано в другом блоке" in html, "одно заклинание не выбирается дважды за повышение")
# ловкачу 2 → 3 не предлагают Волшебную руку — её даёт подкласс
p = plan(make({"class": "rogue", "level": 2}))
at = next(x for x in p["sub_options"] if x["id"] == "arcane_trickster")["magic"]
ok("Mage Hand" not in {s["en"] for s in at["spells"]}, "Волшебная рука ловкача не предлагается в выборе заговоров")
# «Мастерство заклинателя» берёт заклинания из книги — книга от этого не «худеет»
w18 = spells("wizard", 0, 5) + [s["id"] for s in D.SPELLS if "wizard" in s["classes"] and s["level"] >= 1][:40]
mast = make({"class": "wizard", "level": 18, "spell_ids": w18, "choices": {"spell_mastery": [w18[5]]}})
ok(not [t for t in problems(mast) if "книге" in t], "заклинание «Мастерства заклинателя» остаётся в счёте книги")

# --- чек листа: компетентность без владения и сверх положенного
r2 = make({"class": "rogue", "level": 1, "expertise": ["stealth", "athletics", "history"],
           "proficiency_choices": {"class:rogue:skills": ["skill:stealth", "skill:acrobatics", "skill:perception", "skill:deception"]}})
pr = problems(r2)
ok(any(t.startswith("Компетентность без владения навыком") and "Атлетика" in t for t in pr), "компетентность без владения — ошибка")
ok("Компетентность: выбрано лишнее — 3 вместо 2" in pr, "компетентность сверх положенного — ошибка")
print("ALL OK")
