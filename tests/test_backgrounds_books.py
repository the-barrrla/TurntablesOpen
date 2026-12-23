"""Предыстории из дополнений (turntables/backgrounds_data.py): состав по книгам, навыки, инструменты, языки, вещи и монеты —
по страницам 5e14.dnd.su; справочник, конструктор, новый герой, расширенные списки заклинаний."""
import json
from common import *  # noqa: F401,F403
import seed
from turntables import backgrounds_data as B
from turntables import class_options as CO
from turntables import dnd_data as D
from turntables import proficiencies as P
from turntables import reference
from turntables import starting_equipment as S

gm, pl, cid = seed.gm, client("pl"), seed.cid
R = P.rules()
MG, MA = P.MUSIC + P.GAMES, P.MUSIC + P.ARTISAN

# книга: {id: (навыки, (сколько навыков на выбор, из чего), инструменты, (сколько на выбор, из чего), (языков на выбор, из чего), монеты[, ещё выборы])}
BOOKS = {
    "SCAG": {
        "mercenary_veteran": (["athletics", "persuasion"], None, ["vehicles-land"], (1, P.GAMES), None, 10),
        "urban_bounty_hunter": ([], (2, ["deception", "insight", "stealth", "persuasion"]), [], (2, ["thieves-tools"] + P.GAMES + P.MUSIC), None, 20),
        "city_watch": (["insight"], (1, ["athletics", "investigation"]), [], None, (2, None), 10),
        "far_traveler": (["insight", "perception"], None, [], (1, MG), (1, None), 5),
        "waterdhavian_noble": (["history", "persuasion"], None, [], (1, MG), (1, None), 20),
        "clan_crafter": (["history", "insight"], None, [], (1, P.ARTISAN), (1, None), 5),
        "inheritor": (["survival"], (1, ["arcana", "history", "religion"]), [], (1, MG), (1, None), 15),
        "faction_agent": (["insight"], (1, [s["id"] for s in D.SKILLS if s["ability"] in ("int", "wis", "cha") and s["id"] != "insight"]),
                          [], None, (2, None), 15),
        "courtier": (["insight", "persuasion"], None, [], None, (2, None), 5),
        "knight_of_the_order": (["persuasion"], (1, ["arcana", "history", "nature", "religion"]), [], (1, MG), (1, None), 10),
        "uthgardt_tribe_member": (["athletics", "survival"], None, [], (1, MA), (1, None), 10),
        "cloistered_scholar": (["history"], (1, ["arcana", "nature", "religion"]), [], None, (2, None), 10),
    },
    "GGtR": {
        "azorius_functionary": (["insight", "intimidation"], None, [], None, (2, None), 10),
        "boros_legionnaire": (["athletics", "intimidation"], None, [], (1, P.GAMES), (1, ["celestial", "draconic", "goblin", "minotaur"]), 2),
        "dimir_operative": (["deception", "stealth"], None, ["disguise-kit"], None, (1, None), 0),
        "golgari_agent": (["nature", "survival"], None, ["poisoners-kit"], None, (1, ["giant", "elvish", "kraul"]), 10),
        "gruul_anarch": (["animal", "athletics"], None, ["herbalism-kit"], None, (1, ["giant", "goblin", "draconic", "sylvan"]), 10),
        "izzet_engineer": (["arcana", "investigation"], None, [], (1, P.ARTISAN), (1, ["vedalken", "goblin", "draconic"]), 5),
        "orzhov_representative": (["intimidation", "religion"], None, [], None, (2, None), {"pp": 1}),
        "rakdos_cultist": (["acrobatics", "performance"], None, [], (1, P.MUSIC), (1, ["abyssal", "giant"]), 10),
        "selesnya_initiate": (["nature", "persuasion"], None, [], (1, MA), (1, ["sylvan", "elvish", "loxodon"]), 5),
        "simic_scientist": (["arcana", "medicine"], None, [], None, (2, None), 10),
    },
    "AI": {
        "gambler": (["deception", "insight"], None, [], (1, P.GAMES), (1, None), 15),
        "plaintiff": (["medicine", "persuasion"], None, [], (1, P.ARTISAN), (1, None), 20),
        "failed_merchant": (["investigation", "persuasion"], None, [], (1, P.ARTISAN), (1, None), 10),
        "celebrity_adventurers_scion": (["perception", "performance"], None, ["disguise-kit"], None, (2, None), 30),
        "rival_intern": (["history", "investigation"], None, [], (1, P.ARTISAN), (1, None), 10),
    },
    "EGtW": {
        "volstrucker_agent": (["deception", "stealth"], None, ["poisoners-kit"], None, (1, None), 10),
        "grinner": (["deception", "performance"], None, ["thieves-tools"], (1, P.MUSIC), None, 15),
    },
    "VRGtR": {
        "investigator": ([], (2, ["insight", "investigation", "perception"]), ["disguise-kit", "thieves-tools"], None, None, 10),
        "haunted_one": ([], (2, ["arcana", "investigation", "religion", "survival"]), [], None, (1, None), {"sp": 1},
                        {"dark_language": (1, ["abyssal", "celestial", "deep-speech", "draconic", "infernal", "primordial", "sylvan", "undercommon"], "language:")}),
    },
    "MOoT": {
        "athlete": (["acrobatics", "athletics"], None, ["vehicles-land"], None, (1, None), 10),
    },
    "ERLW": {
        "house_agent": (["investigation", "persuasion"], None, [], None, None, 20),
    },
    "AAG": {
        "wildspacer": (["athletics", "survival"], None, ["navigators-tools", "vehicles-space"], None, None, 10),
        "astral_drifter": (["insight", "religion"], None, [], None, (2, None), 10),
    },
    "BMT": {
        "rewarded": (["insight", "persuasion"], None, [], (1, P.GAMES), (1, None), 18),
        "ruined": (["survival", "stealth"], None, [], (1, P.GAMES), (1, None), 13),
    },
    "BPGotG": {
        "giant_foundling": (["survival", "intimidation"], None, [], None, (1, None), 10),
        "rune_carver": (["perception", "history"], None, [], (1, P.ARTISAN), None, 10),
    },
    "SatO": {
        "planar_philosopher": (["arcana"], None, [], None, (2, None), 10),
        "gate_warden": (["survival", "persuasion"], None, [], None, (2, None), 10),
    },
}

extra = {b["id"]: b for b in D.BACKGROUNDS if b["src"] != "PHB"}
ok({src: {i for i, b in extra.items() if b["src"] == src} for src in BOOKS} == {src: set(v) for src, v in BOOKS.items()}
   and len(extra) == sum(map(len, BOOKS.values())) and set(B.BOOKS) == set(BOOKS), f"предысторий из дополнений — {len(extra)}, книг — {len(BOOKS)}")
names = [b["name"] for b in D.BACKGROUNDS]
ok(len(set(names)) == len(names) and len(D.BACKGROUNDS) == len(D.BACKGROUNDS_BY_ID) and D.BACKGROUNDS[0]["src"] == "PHB",
   "названия и id не повторяются, предыстории Книги игрока — первые")


def choice(src, key):
    return next((c for c in src["choices"] if c["key"] == key), None)


for src, rows in BOOKS.items():
    for bid, (skills, skill_pick, tools, tool_pick, langs, coins, *rest) in rows.items():
        b, r = extra[bid], R["bg:" + bid]
        assert b["skills"] == skills and [x[6:] for x in r["fixed"] if x.startswith("skill:")] == skills, (bid, "навыки")
        by_spec = {kind: all(any(x.startswith(kind) for x in one["fixed"] + [c["key"][:-1] + ":" for c in one["choices"]]) for one in b.get("spec_grants") or [{"fixed": [], "choices": []}])
                   for kind in ("skill:", "tool:")}                  # что даёт каждый вариант: Дом, фракция
        assert len(skills) + (skill_pick or (0,))[0] + by_spec["skill:"] == 2, (bid, "навыков всегда два")
        assert sorted(x[5:] for x in r["fixed"] if x.startswith("tool:")) == sorted(tools), (bid, "инструменты")
        more = rest[0] if rest else {}                       # выборы сверх обычных: {ключ: (сколько, из чего, вид)}
        assert {c["key"] for c in r["choices"]} <= {"skills", "tools", "languages", *more}, (bid, "лишний выбор")
        for key, want, kind in (("skills", skill_pick, "skill:"), ("tools", tool_pick, "tool:"), ("languages", langs, "language:"),
                                *((k, v[:2], v[2]) for k, v in more.items())):
            c = choice(r, key)
            assert bool(c) == bool(want), (bid, key)
            if want:
                assert c["n"] == want[0] and not c["optional"], (bid, key, "сколько")
                assert want[1] is None and len(c["pool"]) > 20 or want[1] and set(c["pool"]) == {kind + x for x in want[1]}, (bid, key, "из чего")
        assert [x[9:] for x in r["fixed"] if x.startswith("language:")] == (["giant"] if src == "BPGotG" else []), (bid, "постоянные языки")
        assert S.BACKGROUND_KIT[bid][0] == coins, (bid, "монеты")
        # подписи карточки говорят то же, что выдаёт сайт
        assert bool(b["tools"]) == bool(tools or tool_pick or by_spec["tool:"]) and bool(b["languages"]) == bool(langs or any(x.startswith("language:") for x in r["fixed"])), (bid, "подписи")
        assert bool(b.get("skills_text")) == bool(skill_pick or by_spec["skill:"]), (bid, "подпись навыков")
        listed = {x["name"] for x in D.SKILLS if x["name"] in b.get("skills_text", "")}      # навыки названы так же, как на сайте
        assert not skill_pick or len(skill_pick[1]) > 6 or listed == {x["name"] for x in D.SKILLS if x["id"] in skills + skill_pick[1]}, (bid, listed)
        assert b["source_url"].startswith("https://5e14.dnd.su/") and b["en"] and len(b["feature"][1]) > 40 and len(b["desc"]) > 80, bid
        for it in S.BACKGROUND_KIT[bid][1]:
            assert it in S.CATALOG if isinstance(it, str) else it.get("id", "pouch") in S.CATALOG and \
                ("pick" not in it or choice(r, it["pick"])), (bid, it)
    ok(True, f"{CO.SOURCES[src]}: навыки, инструменты, языки, вещи и монеты — как на странице книги ({len(rows)})")

# ---------------------------------------------------------------- герой с каждой предысторией: всё выбрано — всё в листе
AB = {"str": 15, "dex": 14, "con": 13, "int": 12, "wis": 10, "cha": 8}


def hero(bid, **kw):
    """Герой, у которого в каждом выборе предыстории взяты первые свободные варианты."""
    b = D.BACKGROUNDS_BY_ID[bid]
    kw.setdefault("choices", {f"bg_spec_{bid}": ["s0"]} if b.get("spec_required") else {})
    kw.setdefault("feats", (b.get("feats") or [])[:1])
    data = {"race": "human", "class": "fighter", "level": 1, "abilities_base": AB, "background": bid, "proficiency_version": 1,
            "proficiency_choices": {}, **kw}
    while True:
        res = P.resolve(data)
        c = next((c for c in res["choices"] if c["id"].startswith("bg:") and len(c["selected"]) < c["n"]), None)
        if not c:
            return data
        data["proficiency_choices"][c["id"]] = [x for x in c["pool"] if x not in res["owned"] or x in c["selected"]][:c["n"]]


for bid in extra:
    data = hero(bid)
    res, calc = P.resolve(data), D.compute(A.clean_character_data(data))
    assert not res["errors"] and not [p for p in res["pending"] if p["id"].startswith("bg:")], (bid, res["errors"], res["pending"])
    assert sum(1 for s in calc["skills"] if s["prof"]) == 2, (bid, "в листе два навыка предыстории")
ok(True, "у героя с любой из них — два навыка, выборы закрываются, ошибок нет")

# ---------------------------------------------------------------- гильдии Равники: список заклинаний класса шире
guilds = [extra[i] for i in BOOKS["GGtR"]]
for b in guilds:
    ids = {lvl: D._ids(names) for lvl, names in b["spells"].items()}
    text = b["more"][0][1]
    assert list(ids) == [0, 1, 2, 3, 4, 5] and all(len(ids[lvl]) == len(b["spells"][lvl]) for lvl in ids), (b["id"], "все заклинания есть на сайте")
    assert all(D.SPELLS_BY_ID[i]["level"] == lvl and D.SPELLS_BY_ID[i]["name"] in text for lvl in ids for i in ids[lvl]), (b["id"], "круг и название")
wiz = dict(hero("boros_legionnaire"), **{"class": "wizard"})
bolt, aid = D._ids(["Guiding Bolt"])[0], D._ids(["Aid"])[0]
ok({bolt, aid} <= set(D.compute(wiz)["expanded"]) and not {bolt, aid} & set(D.compute(dict(wiz, background="sage"))["expanded"]),
   "волшебник-легионер может взять «Направляющий снаряд» и «Подмогу», волшебник-мудрец — нет")
rows = D.client_extra_picks()["bg:boros_legionnaire"]
ok(any(bolt in (r.get("spells") or {}).get("expanded", r.get("expanded", [])) for r in rows), "конструктор показывает заклинания гильдии среди заклинаний класса")

# ---------------------------------------------------------------- Агент Дома: владения зависят от выбранного Дома
HOUSES = {"Каннит": ["alchemists-supplies", "tinkers-tools"], "Денейт": ["vehicles-land", P.GAMES], "Галланда": ["brewers-supplies", "cooks-utensils"],
          "Джораско": ["alchemists-supplies", "herbalism-kit"], "Кундарак": ["thieves-tools", "tinkers-tools"],
          "Лирандар": ["navigators-tools", "vehicles-air", "vehicles-water"], "Медани": ["disguise-kit", "thieves-tools"],
          "Ориен": ["vehicles-land", P.GAMES], "Фиарлан": ["disguise-kit", P.MUSIC], "Сивис": ["calligraphers-supplies", "forgery-kit"],
          "Тарашк": ["thieves-tools", P.GAMES], "Туранни": ["poisoners-kit", P.MUSIC], "Вадалис": ["herbalism-kit", "vehicles-land"]}
spec = CO.OPTIONS["bg_spec_house_agent"]
ok([i["name"] for i in spec["items"]] == ["Дом " + h for h in HOUSES] and not spec["optional"], "у Агента Дома 13 Домов, выбрать один обязательно")
for i, (house, want) in enumerate(HOUSES.items()):
    data = hero("house_agent", choices={"bg_spec_house_agent": [f"s{i}"]})
    got = [x[5:] for x in P.resolve(data)["owned"] if x.startswith("tool:")]
    assert len(got) == len(want) and all(w in got if isinstance(w, str) else set(w) & set(got) for w in want), (house, got)
    assert {x["name"] for x in P.catalog() if x["id"] in ["tool:" + w for w in want if isinstance(w, str)] and "транспорт" not in x["name"]} \
        <= {w[0].upper() + w[1:] for w in extra["house_agent"]["more"][0][1].split("\n")[i].rstrip(".").split(": ")[1].split(", ")}, (house, "таблица карточки")
ok(True, "инструменты и транспорт каждого Дома — по таблице книги")
ok(not [x for x in P.resolve(hero("house_agent", choices={}))["owned"] if x.startswith("tool:")], "Дом не выбран — инструментов ещё нет")

# ---------------------------------------------------------------- планарный философ: второй навык — от фракции
FACTIONS = {"Атар": "religion", "Мрачная Клика": "insight", "Стражи Судьбы": "nature", "Обречённые": "intimidation", "Братство Порядка": "history",
            "Руки Хаоса": "stealth", "Гармониум": "perception", "Вестники Праха": "medicine", "Убийцы Милосердия": "survival",
            "Око Разума": "persuasion", "Общество Восприятия": "performance", "Совершенный Орден": "athletics"}
spec = CO.OPTIONS["bg_spec_planar_philosopher"]
ok([i["name"] for i in spec["items"]][:-1] == list(FACTIONS) and len(spec["items"]) == 13 and not spec["optional"], "у планарного философа 12 фракций Сигила и своя")
for i, (name, skill) in enumerate(FACTIONS.items()):
    owned = P.resolve(hero("planar_philosopher", choices={"bg_spec_planar_philosopher": [f"s{i}"]}))["owned"]
    assert {x[6:] for x in owned if x.startswith("skill:")} == {"arcana", skill}, (name, owned)
    assert spec["items"][i]["desc"].startswith(f"Навык: {D.SKILLS_BY_ID[skill]['name']}."), (name, "подпись варианта")
    assert f"{name} ({D.SKILLS_BY_ID[skill]['name']})." in extra["planar_philosopher"]["more"][0][1], (name, "таблица карточки")
own = P.resolve(hero("planar_philosopher", choices={"bg_spec_planar_philosopher": ["s12"]}))
ok(sum(x.startswith("skill:") for x in own["owned"]) == 2 and not own["errors"], "навык — по фракции, у своей философии — любой")

# ---------------------------------------------------------------- черта от предыстории: сверх положенных, но только своя
BG_FEATS = {"wildspacer": ["tough"], "astral_drifter": ["magic_initiate"],
            "rewarded": ["lucky", "magic_initiate", "skilled"], "ruined": ["alert", "skilled", "tough"],
            "giant_foundling": ["strike_of_the_giants"], "rune_carver": ["rune_shaper"],
            "planar_philosopher": ["scion_of_the_outer_planes"], "gate_warden": ["scion_of_the_outer_planes"]}
ok({i: b["feats"] for i, b in extra.items() if b.get("feats")} == BG_FEATS and all(f in D.FEATS_BY_ID for fs in BG_FEATS.values() for f in fs),
   f"черту дают {len(BG_FEATS)} предысторий")


def feat_marks(bid, feats, **kw):
    """Что говорит о чертах проверка героя."""
    d = A.clean_character_data(hero(bid, feats=feats, **kw))
    ch = {"data": d, "calc": D.compute(d), "campaign_id": cid, "owner_id": 1, "name": "Проба", "approval": "draft"}
    with A.app.test_request_context():
        return [p["text"] for p in A.character_problems(ch) if "ерт" in p["text"]]


plain, own = D.feat_slots(hero("sage")), D.feat_slots(hero("wildspacer"))
ok(own["total"] == plain["total"] + 1 and own["free"] == plain["free"] and plain["bg"] == [] and own["bg_got"] == "tough", "место под черту предыстории — отдельное")
ok(not feat_marks("wildspacer", ["tough", "lucky"]), "«Крепкий» от предыстории и одна бесплатная — порядок")
ok(any("от предыстории не выбрана: «Крепкий»" in t for t in feat_marks("wildspacer", ["lucky"])), "нет черты предыстории — сайт напоминает какой")
ok(any("больше положенного" in t for t in feat_marks("wildspacer", ["alert", "lucky"])), "на её место другую черту не взять")
ok(any("0 из 1" in t for t in feat_marks("wildspacer", ["tough"])), "черта предыстории не заменяет бесплатную")
hp = lambda bid, feats: D.compute(hero(bid, feats=feats))["hp_auto"]      # noqa: E731
ok(hp("wildspacer", ["tough"]) == hp("sage", []) + 2, "«Крепкий» от предыстории добавляет хиты")
mi = lambda bid, c: D.compute(A.clean_character_data(hero(bid, feats=["magic_initiate"], choices={"mi_class": [c]})))["chosen"].get("mi_class")      # noqa: E731
ok(mi("astral_drifter", "cleric") == ["cleric"] and not mi("astral_drifter", "wizard") and mi("sage", "wizard") == ["wizard"],
   "астральный бродяга берёт «Посвящённого в магию» только как жрец")
ok(any("«Бдительный» или «Одарённый» или «Крепкий»" in t for t in feat_marks("ruined", ["lucky"])) and not feat_marks("ruined", ["lucky", "tough"]),
   "у «Разорённого» — любая из трёх черт")
for bid, own in BG_FEATS.items():                        # требование черты («предыстория …») своя предыстория выполняет
    assert not [t for f in own for t in feat_marks(bid, [f, "lucky" if f != "lucky" else "alert"], **{"class": "wizard"}) if "требован" in t], bid
ok(True, "своя черта предыстории не упирается в требования")

data = hero("inheritor", proficiency_choices={"bg:inheritor:tools": ["tool:lute"], "bg:inheritor:skills": ["skill:religion"]})
data["starting_equipment"] = S.choose("fighter", D.compute(data), __import__("random").Random(3))
r = gm.post("/character/new", data={"csrf_token": gm.t, "name": "Наследница", "campaign_id": cid, "data": json.dumps(data)})
hid = q("SELECT id FROM characters WHERE name = 'Наследница'")[0]["id"]
got = {i["name"] for i in q("SELECT name, data FROM items WHERE owner_kind = 'pc' AND owner_id = ?", (hid,)) if json.loads(i["data"]).get("from_background")}
coins = lambda h: json.loads(q("SELECT data FROM character_state WHERE character_id = ?", (h,))[0]["data"])["coins"]      # noqa: E731
gold = q("SELECT start_gold FROM campaigns WHERE id = ?", (cid,))[0]["start_gold"]
ok(r.status_code == 302 and got == {"Наследство", "Дорожная одежда", "Лютня", "Кошель"} and coins(hid)["gp"] == 15 + gold,
   "новый герой: выбранный инструмент, вещи и монеты предыстории — в инвентаре и кошельке")
sheet = gm.get(f"/character/{hid}").get_data(as_text=True)
ok("Предыстория: Наследник" in sheet and "готовая завязка для приключений" in sheet, "умение предыстории — в листе")

# ---------------------------------------------------------------- справочник и конструктор
ctx = dict(gm=True)
items = {i["id"]: i for i in reference.backgrounds_items(ctx)}
ok(items["inheritor"]["cols"] == ["SCAG"] and "src:SCAG" in items["inheritor"]["f"] and "sk:arcana" in items["inheritor"]["f"]
   and "inheritor" in items["inheritor"]["n"] and items["sage"]["cols"] == ["PHB"], "список: книга, фильтр по книге и по навыку «на выбор», поиск по-английски")
html = pl.get("/ref/backgrounds/inheritor").get_data(as_text=True)
ok("Sword Coast Adventurer&#39;s Guide" in html and "Выживание и один на выбор" in html and "Наследие" in html, "карточка: книга, навыки и умение")
html = pl.get("/ref/backgrounds/ruined").get_data(as_text=True)
ok(all(f'href="/ref/feats/{i}"' in html and pl.get(f"/ref/feats/{i}").status_code == 200 for i in ("alert", "skilled", "tough")), "карточка: черты предыстории — ссылками")
html = pl.get("/character/new").get_data(as_text=True)
ok("urban_bounty_hunter" in html and "Книга игрока" in html, "конструктор знает новые предыстории")
print("ALL OK")
