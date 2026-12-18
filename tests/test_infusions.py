"""R22: «Копия магического предмета» — повторяемая, с выбором предмета по уровню; замена инфузии при повышении."""
import json
from common import *  # noqa: F401,F403
from turntables import classes_data as C
from turntables import dnd_data as D

gm = client("gm", admin=True)
cid = q("SELECT id FROM campaigns LIMIT 1")[0]["id"]
cantrips = [s["id"] for s in D.SPELLS if "artificer" in s["classes"] and s["level"] == 0][:2]


def make(data):
    data = A.clean_character_data(dict({"race": "human", "class": "artificer", "subclass": "alchemist", "spell_ids": cantrips}, **data))
    return x("INSERT INTO characters (campaign_id, owner_id, name, data, created_at, updated_at, updated_by)"
             " VALUES (?, 1, 'Изобретатель', ?, ?, ?, 1)", (cid, json.dumps(data), A.now(), A.now()))


def plan(ch):
    with A.app.test_request_context():
        A.session["uid"] = 1
        return A.levelup_plan(A.get_character(ch))


def levelup(ch, form):
    lvl = json.loads(q("SELECT data FROM characters WHERE id = ?", (ch,))[0]["data"])["level"]
    lid = x("INSERT INTO levelups (campaign_id, character_id, from_level, created_at) VALUES (?, ?, ?, ?)", (cid, ch, lvl, A.now()))
    r = gm.post(f"/levelup/{lid}", data={"csrf_token": gm.t, "hp_mode": "avg", "defer_choices": "1", **form})
    x("UPDATE levelups SET status = 'cancelled' WHERE id = ? AND status = 'pending'", (lid,))
    return r.status_code, json.loads(q("SELECT data FROM characters WHERE id = ?", (ch,))[0]["data"]), r.get_data(as_text=True)


ok(len(C.REPLICATE_ITEMS) == 49 and C.infusion_info("replicate_item:bag_of_holding")["name"] == "Копия: Сумка хранения",
   "таблица копируемых предметов из статьи — 49 предметов")
ok(C.infusion_info("replicate_item:нет") is None and C.infusion_info("enhanced_weapon"), "неизвестная копия не принимается")

# аудит R22: изобретатель, уже знающий «Копию», снова видит её — для другого предмета
art = make({"level": 5, "infusions": ["enhanced_defense", "enhanced_weapon", "replicate_item:bag_of_holding",
                                      "replicate_item:goggles_of_night"]})
p = plan(art)
ids = {i["id"] for i in p["infusions"]}
ok("replicate_item:sending_stones" in ids and "replicate_item:bag_of_holding" not in ids, "копия: другие предметы доступны, уже выбранный — нет")
ok("replicate_item:boots_of_elvenkind" in ids and "replicate_item:boots_of_speed" not in ids, "копии — по уровню изобретателя (6 — да, 14 — нет)")
code, saved, _ = levelup(art, {"infusion": ["replicate_item:sending_stones", "replicate_item:boots_of_elvenkind"]})
ok(code == 302 and saved["infusions"].count("replicate_item:sending_stones") == 1 and len(saved["infusions"]) == 6,
   "R22: три копии разных предметов у одного изобретателя")
names = [C.infusion_info(x)["name"] for x in saved["infusions"]]
ok("Копия: Эльфийские сапоги" in names, "в листе копия называется по предмету")

# замена одной известной инфузии при повышении
p = plan(art)
ok(p["inf_swap_from"] and p["new_inf"] == 0, "изобретатель 6 → 7: новых инфузий нет, замена доступна")
code, saved, _ = levelup(art, {"swap_inf_from": "enhanced_weapon", "swap_inf_to": "repulsion_shield"})
ok(code == 302 and "enhanced_weapon" not in saved["infusions"] and "repulsion_shield" in saved["infusions"], "R22: инфузия заменена")
code, saved, html = levelup(art, {"swap_inf_from": "enhanced_defense", "swap_inf_to": "replicate_item:sending_stones"})
ok(code == 200 and "Замена инфузии" in html, "замена на уже известную — отклонена")

# старый лист с «Копией» без предмета — предупреждение
old = make({"level": 2, "infusions": ["replicate_item", "enhanced_weapon", "homunculus", "mind_sharpener"]})
with A.app.test_request_context():
    A.session["uid"] = 1
    pr = [p["text"] for p in A.character_problems(A.get_character(old))]
ok(any("не выбран предмет" in t for t in pr), "старая «Копия» без предмета — просьба уточнить предмет")
ok(any(i["id"].startswith("replicate_item:") for i in D.client_data()["infusions"]), "конструктор предлагает копии предметов")
print("ALL OK")
