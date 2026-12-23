"""Общие тестовые данные: Мастер gm, игроки pl и pl2 с героями Торин (воин) и Элара (волшебница), два НПС.
Импортируется в начале проверки: import seed."""
import json
from common import *
gm = client("gm", admin=True); client("pl"); client("pl2")
uid = {r["username"]: r["id"] for r in q("SELECT id, username FROM users")}
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
for u in ("pl", "pl2"): x("INSERT OR IGNORE INTO campaign_members VALUES (?, ?)", (cid, uid[u]))
def char(name, owner, data):
    base = {"race": "human", "level": 3, "abilities_base": {"str": 15, "dex": 14, "con": 13, "int": 12, "wis": 10, "cha": 8},
            "hp_max": "", "ac": ""}
    base.update(data)
    return x("INSERT INTO characters (campaign_id, owner_id, name, data, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
             (cid, owner, name, json.dumps(base, ensure_ascii=False), A.now(), A.now()))
char("Торин", uid["pl"], {"class": "fighter", "race": "dwarf"})
char("Элара", uid["pl2"], {"class": "wizard", "race": "elf", "abilities_base": {"str": 8, "dex": 14, "con": 13, "int": 16, "wis": 12, "cha": 10},
                          "spell_ids": []})
for n, d in (("Гоблин-проводник", {"hp": "7", "race": "Гоблин", "occupation": "проводник"}), ("Старый мудрец", {"race": "Человек"})):
    x("INSERT INTO npcs (campaign_id, name, data, revealed, listed, created_at, updated_at) VALUES (?, ?, ?, ?, 1, ?, ?)",
      (cid, n, json.dumps(d, ensure_ascii=False), json.dumps(["name", "race"]), A.now(), A.now()))


def free_sheets():
    """Настройка кампании «Игрок правит сам»: для проверок, где игрок меняет согласованного героя без Мастера (замок — test_hero_lock.py)."""
    x("UPDATE campaigns SET rulings_mode = 'a:a:free' WHERE sandbox_user IS NULL")
