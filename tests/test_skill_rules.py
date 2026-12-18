"""R23: навыки и компетентность по правилам — лишние навыки и компетентность отмечены в чеке листа, предел ★ — в конструкторе."""
import json
from common import *  # noqa: F401,F403
from turntables import dnd_data as D

gm = client("gm", admin=True)
cid = q("SELECT id FROM campaigns LIMIT 1")[0]["id"]


def problems(data):
    ch = x("INSERT INTO characters (campaign_id, owner_id, name, data, created_at, updated_at, updated_by)"
           " VALUES (?, 1, 'Навыки', ?, ?, ?, 1)", (cid, json.dumps(A.clean_character_data(data)), A.now(), A.now()))
    with A.app.test_request_context():
        A.session["uid"] = 1
        return [p for p in A.character_problems(A.get_character(ch))]


# аудит R23: волшебник 1 — Скрытность, Атлетика, Акробатика (не из списка волшебника) и компетентность в двух из них
pr = problems({"race": "human", "class": "wizard", "level": 1, "background": "sage",
               "skills": ["stealth", "athletics", "acrobatics"], "expertise": ["stealth", "athletics"]})
texts = [p["text"] for p in pr]
extra = next(p for p in pr if p["text"].startswith("Навыки без источника"))
ok(extra["level"] == "warn" and "Скрытность" in extra["text"] and "Атлетика" in extra["text"], "R23: навыки не из выборов — отмечены")
ok("Компетентность: выбрано лишнее — 2 вместо 0" in texts, "R23: компетентность волшебнику не положена")
# плут: компетентность в пределах положенного — без замечаний
pr = problems({"race": "human", "class": "rogue", "level": 1, "background": "criminal", "expertise": ["stealth", "acrobatics"],
               "proficiency_choices": {"class:rogue:skills": ["skill:acrobatics", "skill:perception", "skill:insight", "skill:investigation"]}})
ok(not [p for p in pr if "Компетентность" in p["text"] or "без источника" in p["text"]], "плут 1: две компетентности — по правилам")
# конструктор знает предел компетентности по уровням
lv = D.client_data()["expertise_levels"]
ok(lv["rogue"] == [[1, 2], [6, 2]] and lv["bard"] == [[3, 2], [10, 2]] and lv["wizard"] == [], "предел ★ по уровням класса")
print("ALL OK")
