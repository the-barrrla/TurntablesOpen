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

# --- любой обычный магический предмет, кроме зелий и свитков ---
from turntables import homebrew as HB, inventory as I, magic_items as MI      # noqa: E402
every = C.infusion_choices()
common = [i for i in every if i["group"] == "common"]
want = {r["id"] for _s, r in MI.records() if "обычный" in MI.rarities_of(r) and MI.mtype_of(r) not in ("potion", "scroll")}
ok({i["card"] for i in common} == want and len(common) >= 75 and {i["level"] for i in common} == {2}, f"обычные предметы предлагаются все, со 2 уровня ({len(common)})")
ok(len({i["id"] for i in every}) == len(every) and not want & set(C.REPLICATE_BY_ID), "записи не повторяются и не путаются с таблицами")
ok(all(i["desc"] and i["full"] for i in every if i.get("replicate")), "у каждой копии сказано, что делает предмет, и есть полный текст")
ok(all(MI.entry(i["card"])[1] for i in every if i.get("replicate")), "каждая копия ведёт на карточку предмета")
info = lambda rid: C.infusion_info("replicate_item:" + rid)      # noqa: E731
ok(info("belt_of_hill_giant_strength")["desc"] == "Сила 21. Настройка.", "пояс из таблицы — холмового великана, а не любой")
ok(info("glamerweave")["name"] == "Копия: Чароткань (обычная)" and "призрачном" not in info("glamerweave")["desc"], "у предмета с видами разной редкости копируется обычный")
ok(info("hat-of-wizardry")["desc"].endswith("Настройка волшебником."), "чья нужна настройка, видно сразу")
ok(not any(map(info, ("potion-healing", "potion-climbing", "spell-scroll-0", "bag-of-holding", "ring-of-protection", "", "нет"))), "зелья, свитки и предметы дороже обычных так не взять")

clean = A.clean_character_data({"class": "artificer", "level": 2, "infusions": ["replicate_item:dread-helm", "replicate_item:potion-healing", "replicate_item:ring-of-protection", "homunculus"]})
ok(clean["infusions"] == ["replicate_item:dread-helm", "homunculus"], "конструктор: обычный предмет сохраняется, подставленные зелье и чужая редкость — нет")
page = gm.get(f"/character/{art}/edit").get_data(as_text=True)
ok('id="inf-q"' in page and '<option value="common">Копии обычной редкости</option>' in page, "в конструкторе — поиск и выбор группы")

two = make({"level": 5, "infusions": ["enhanced_defense", "homunculus", "replicate_item:dread-helm", "replicate_item:sending_stones"]})
p = plan(two)
ok([g for g, _t, _r in p["inf_groups"]] == ["own", "table", "common"] and sum(len(r) for _g, _t, r in p["inf_groups"]) == len(p["infusions"]), "повышение: три группы")
ok("replicate_item:dread-helm" not in {i["id"] for i in p["infusions"]}, "уже известная копия второй раз не предлагается")
code, saved, html = levelup(two, {"infusion": ["replicate_item:clockwork-amulet", "replicate_item:potion-healing"]})
ok("replicate_item:potion-healing" not in saved["infusions"], "повышение: зелье не взять и подставленной формой")
if code != 302:
    code, saved, html = levelup(two, {"infusion": ["replicate_item:clockwork-amulet"]})
ok("replicate_item:clockwork-amulet" in saved["infusions"], "повышение: обычный предмет выучен")
code, saved, _ = levelup(two, {"swap_inf_from": "homunculus", "swap_inf_to": "replicate_item:tankard-of-sobriety"})
ok(code == 302 and "homunculus" not in saved["infusions"] and "replicate_item:tankard-of-sobriety" in saved["infusions"], "повышение: замена на обычный предмет")
sheet = gm.get(f"/character/{two}").get_data(as_text=True)
ok("Копия: Кружка трезвости" in sheet and "/ref/magic/tankard-of-sobriety" in sheet, "лист: копия с действием и карточкой")
with A.app.test_request_context():
    A.session["uid"] = 1
    ok(not [x["text"] for x in A.character_problems(A.get_character(two)) if "нфузи" in x["text"] and "предмет" in x["text"]], "лист не жалуется на предмет")
card = gm.get("/ref/options/infusion/replicate_item?frag=1").get_data(as_text=True)
ok("/ref/magic?f=r:common" in card.replace("%3A", ":"), "из карточки «Копии» — список обычных предметов")

# свой предмет Мастера — сразу в списке, предложенный игроком — нет
base = dict(MI.entry("dread-helm")[1], own=True)
I.MAGIC["own-lamp"] = dict(base, id="own-lamp", name="Лампа болтуна", effect="", desc="Шепчет сплетни. Молчит в темноте.")
I.MAGIC["own-offer"] = dict(base, id="own-offer", name="Предложенная лампа", offer=True)
ids = {i["id"]: i for i in C.infusion_choices()}
ok(ids["replicate_item:own-lamp"]["desc"] == "Шепчет сплетни." and "replicate_item:own-offer" not in ids and info("own-offer") is None, "свой обычный предмет Мастера копируется, предложение игрока — ещё нет")
del I.MAGIC["own-lamp"], I.MAGIC["own-offer"]

# --- карандаш у копии в листе: правит сам предмет — в справочнике и у всех, у кого он есть ---
from turntables import full_texts as FT      # noqa: E402
key, url = "i:tankard-of-sobriety", "/ref/magic/tankard-of-sobriety"
ok(f'data-brief-edit="{key}"' in sheet and 'data-brief-edit="i:clockwork-amulet"' in sheet, "лист Мастера: у каждой копии карандаш")
pl = client("pl")
x("UPDATE characters SET owner_id = (SELECT id FROM users WHERE username = 'pl') WHERE id = ?", (two,))
mine = pl.get(f"/character/{two}").get_data(as_text=True)
ok("Копия: Кружка трезвости" in mine and "data-brief-edit" not in mine, "у игрока карандаша нет")
win = gm.get("/brief", query_string={"key": key}).get_json()
was = {f["id"]: f["value"] for f in win["fields"]}
ok(list(was) == ["summary", "full"] and all(was.values()) and win["name"] == "Кружка трезвости" and not win["changed"], "окно: кратко и полное описание предмета")
ok([f["limit"] for f in win["fields"]] == [120, 4000], "длиннее, чем хранит форма предмета, не вписать")
put = lambda **f: gm.post("/brief", data=dict({"csrf_token": gm.t, "key": key}, **f)).get_json()      # noqa: E731
j = put(summary="Пиво в ней как вода", full="Проверочное описание кружки.")
ok(j["full"] and j["changed"], "правка принята")
sheet = gm.get(f"/character/{two}").get_data(as_text=True)
ok("Пиво в ней как вода." in sheet and "Проверочное описание кружки." in sheet and "brf-pen is-changed" in sheet, "лист: новый текст и пометка на карандаше")
card = gm.get(url).get_data(as_text=True)
ok("Пиво в ней как вода" in card and "Проверочное описание кружки." in card and "Изменено Мастером" in card, "справочник: та же правка")
ok("Пиво в ней как вода" in gm.get(f"/character/{two}/edit").get_data(as_text=True), "и в выборе инфузий")
ok(put(summary="Пиво в ней как вода")["full"] is False, "то же самое ещё раз — не правка")
ok([f["default"] for f in gm.get("/brief", query_string={"key": key}).get_json()["fields"]] == list(was.values()), "«Сбросить» помнит справочное")
j = put(summary="", full="")
ok(j["full"] and not j["changed"] and "Пиво в ней как вода" not in gm.get(url).get_data(as_text=True), "стёрли — вернулся справочный текст, пометки нет")
with A.app.app_context():
    odd = [i["id"] for i in C.infusion_choices() if i.get("replicate") and not (FT.title("i:" + i["card"]) and FT.get("i:" + i["card"]))]
    ok(not odd, f"карандаш есть у любой копии ({odd})")
    ok([f["id"] for f in FT.fields("i:glamerweave")] == ["full"], "у предмета с видами краткой строки нет: она у каждого вида своя")
ok(FT.title("i:torch") is None and gm.get("/brief?key=i:нет").status_code == 404, "обычная вещь и неизвестный предмет — не сюда")
print("ALL OK")
