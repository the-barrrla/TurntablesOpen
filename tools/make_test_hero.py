"""Тестовый персонаж «на максимум» для проверки интерфейса: волшебник 20 ур. (прорицание), все заклинания волшебника,
черты, магические предметы, ресурсы класса и свои, а в живом состоянии — неполные хиты, временные хиты, концентрация,
три состояния, истощение, вдохновение, потраченные ячейки и кости хитов.
Повторный запуск пересоздаёт его с тем же именем (предметы заменяются).

    python tools/make_test_hero.py [путь к wiki.db] [логин владельца] [id кампании]
    по умолчанию: data/wiki.db test 1
"""
import json, os, sqlite3, sys
from datetime import datetime
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from turntables import dnd_data as D

args = sys.argv[1:] + [None] * 3
db_path = args[0] or os.path.join(ROOT, "data", "wiki.db")
owner, cid = args[1] or "test", int(args[2] or 1)
NAME = "Тестовый Максимус"
db = sqlite3.connect(db_path); db.row_factory = sqlite3.Row
uid = db.execute("SELECT id FROM users WHERE username = ?", (owner,)).fetchone()["id"]
db.execute("INSERT OR IGNORE INTO campaign_members VALUES (?, ?)", (cid, uid))
now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

spells = [s["id"] for s in D.SPELLS if "wizard" in s["classes"]]
data = {
    "race": "elf", "subrace": "", "class": "wizard", "subclass": "divination", "background": "sage", "alignment": "ng",
    "ability_method": "standard", "ac": "", "hp_max": "", "level": 20,
    "abilities_base": {"str": 10, "dex": 15, "con": 14, "int": 15, "wis": 13, "cha": 12},
    "abilities_extra": {"str": 0, "dex": 2, "con": 2, "int": 3, "wis": 1, "cha": 0},
    "race_ability_choices": ["dex", "int"], "skills": ["arcana", "history"],
    "feats": ["war_caster", "alert", "lucky", "observant", "tough", "resilient", "keen_mind"],
    "expertise": [], "infusions": [], "hp_rolls": {}, "spell_ids": spells, "choices": {},
    "languages": "Общий, эльфийский, драконий, бездны", "proficiencies": "",
    "equipment": "", "spells": "", "features": "", "notes": "Персонаж для проверки интерфейса: у него есть всё.",
    "backstory": "Создан, чтобы ломать интерфейс.", "age": "312",
    "appearance": {"gender": "мужской", "height": "180 см", "weight": "70 кг", "eyes": "серые", "hair": "белые", "skin": "бледная",
                   "description": "Мантия в рунах, на поясе — десяток свитков."},
    "personality": {"traits": "Проверяет всё дважды.", "ideals": "Знание.", "bonds": "Библиотека.", "flaws": "Не умеет отдыхать."},
}
row = db.execute("SELECT id FROM characters WHERE campaign_id = ? AND name = ?", (cid, NAME)).fetchone()
if row:
    chid = row["id"]
    db.execute("UPDATE characters SET owner_id = ?, data = ?, updated_at = ? WHERE id = ?", (uid, json.dumps(data, ensure_ascii=False), now, chid))
    db.execute("DELETE FROM items WHERE owner_kind = 'pc' AND owner_id = ?", (chid,))
else:
    chid = db.execute("INSERT INTO characters (campaign_id, owner_id, name, data, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
                      (cid, uid, NAME, json.dumps(data, ensure_ascii=False), now, now)).lastrowid

calc = D.compute(data)
res = [{"key": k, "name": n, "max": m, "cur": max(0, m - 1) if m < 99 else m, "reset": r} for k, n, m, r in D.resource_presets(data, calc)]
res += [{"key": None, "name": "Зелья лечения", "max": 5, "cur": 3, "reset": "none"},
        {"key": None, "name": "Заряды посоха силы", "max": 20, "cur": 14, "reset": "long"},
        {"key": None, "name": "Перо Кватала", "max": 1, "cur": 0, "reset": "short"}]
hp_max = calc.get("hp") or 100
state = {
    "hp": max(1, int(hp_max * 0.45)), "temp": 12, "death": {"s": 0, "f": 0},
    "conditions": [{"key": "poisoned", "rounds": 3}, {"key": "frightened", "rounds": None}, {"key": "prone", "rounds": None}],
    "exhaustion": 2, "conc": {"spell": "Ускорение", "rounds": 10}, "conc_check": None, "conc_check_id": 0,
    "inspiration": True, "slots_used": {"1": 2, "2": 1, "3": 3, "5": 1, "9": 1}, "pact_used": 0, "slots_pick": {},
    "hd_used": 7, "resources": res, "coins": {"pp": 12, "gp": 1534, "ep": 7, "sp": 88, "cp": 230},
    "roll": None, "hit": None, "ac_effects": [],
}
db.execute("INSERT OR REPLACE INTO character_state (character_id, data, updated_at) VALUES (?, ?, ?)",
           (chid, json.dumps(state, ensure_ascii=False), now))

def item(name, kind, qty, weight, **kw):
    base = {"srd": "", "damage": "", "dtype": "", "versatile": "", "props": [], "range": "", "ranged": False, "ability": "auto",
            "proficient": False, "ac": 0, "armor_cat": "", "dex_max": -1, "str_min": 0, "stealth_dis": False, "magic": False,
            "magic_bonus": 0, "attack_bonus": 0, "damage_bonus": 0, "extra_damage": "", "ac_bonus": 0, "attunement": False,
            "effect": "", "action": "action", "notes": "", "equipped": False, "attuned": False}
    base.update(kw)
    return (name, kind, qty, weight, base)
items = [
    item("Посох силы", "weapon", 1, 5, srd="quarterstaff", damage="1к6", dtype="дробящий", versatile="1к8", props=["versatile"], proficient=True,
         magic=True, magic_bonus=2, attunement=True, attuned=True, equipped=True, ac_bonus=2, effect="+2 к КД и спасброскам; 20 зарядов"),
    item("Кинжал", "weapon", 2, 1, srd="dagger", damage="1к4", dtype="колющий", props=["finesse", "light", "thrown"], range="20/60", proficient=True, equipped=True),
    item("Лёгкий арбалет", "weapon", 1, 5, srd="crossbow-light", damage="1к8", dtype="колющий", props=["ammunition", "loading", "two-handed"], range="80/320", ranged=True, proficient=True),
    item("Плащ защиты", "magic", 1, 1, magic=True, attunement=True, attuned=True, equipped=True, ac_bonus=1, effect="+1 к КД и спасброскам"),
    item("Кольцо защиты", "magic", 1, 0, magic=True, attunement=True, attuned=True, equipped=True, ac_bonus=1, effect="+1 к КД и спасброскам"),
    item("Зелье лечения", "consumable", 3, 0.5, srd="potion-healing", magic=True, effect="2к4+2 лечения"),
    item("Зелье большого лечения", "consumable", 1, 0.5, magic=True, effect="4к4+4 лечения"),
    item("Свиток «Огненный шар»", "consumable", 2, 0, magic=True, effect="Заклинание 3 круга"),
    item("Книга заклинаний", "gear", 1, 3),
    item("Мешочек с компонентами", "gear", 1, 2, equipped=True),
    item("Алмаз (300 зм)", "treasure", 2, 0),
]
for i, (n, k, q, w, d) in enumerate(items):
    db.execute("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, ?, ?, ?, ?, ?, ?, ?)",
               (chid, n, k, q, w, json.dumps(d, ensure_ascii=False), i + 1, now))
db.commit()
print("ok", chid, "hp", state["hp"], "/", hp_max, "spells", len(spells), "resources", [r["name"] for r in res])
