"""«Своя на основе» предыстории и черты (turntables/homebrew.py): копия без правок даёт герою всё то же, что справочная, —
специализацию, владения, вещи и монеты; выборы, счётчики, КД, тумблеры боя, подсказки к проверкам и требование черты."""
import json
import re
from common import *  # noqa: F401,F403
import seed  # noqa: F401
from turntables import class_options as CO
from turntables import combat_rules as CR
from turntables import dnd_data as D
from turntables import explore_plus as EP
from turntables import homebrew as HB
from turntables import inventory as I
from turntables import proficiencies as P
from turntables import reference
from turntables import starting_equipment as S

gm = seed.gm
AB = {"str": 15, "dex": 16, "con": 13, "int": 12, "wis": 14, "cha": 13}
SECTION = {"background": "backgrounds", "feat": "feats"}
OWN = " (своя)"


def post(url, v):
    r = gm.post(url, data={"csrf_token": gm.t, "data": json.dumps(v, ensure_ascii=False)})
    assert r.status_code == 302, (url, r.status_code)
    return r


def form(url):
    """Что лежит в форме справочника: поля записи."""
    page = gm.get(url).get_data(as_text=True)
    return json.loads(re.search(r'id="hb-init">(.*?)</script>', page, re.S).group(1))["v"]


def copy_of(kind, rid, **changes):
    """«Своя на основе» через форму: id новой записи."""
    url = f"/ref/{SECTION[kind]}/new?from={rid}"
    before = set(HB.records(kind))
    post(url, dict(form(url), **changes))
    return (set(HB.records(kind)) - before).pop()


def same(x, rid, mine):
    """Результат строкой, где id и название копии заменены на справочные."""
    return json.dumps(x, ensure_ascii=False, sort_keys=True, default=lambda o: "f").replace(mine, rid).replace(OWN, "")


# ---------------------------------------------------------------- предыстории: копия без правок
BG = [b["id"] for b in D.BACKGROUNDS]
twins = {b: copy_of("background", b) for b in BG}


def hero(bg, **kw):
    data = {"race": "human", "class": "fighter", "level": 1, "abilities_base": AB, "background": bg, "proficiency_version": 1,
            "proficiency_choices": {}}
    for c in P.resolve(data)["choices"]:              # у каждого выбора — первые варианты
        if c["id"].startswith("bg:"):
            data["proficiency_choices"][c["id"]] = c["pool"][:c["n"]]
    data.update(kw)
    return data


def picture(bg, kind):
    """Всё, что герой получает от предыстории: лист, владения, выборы конструктора, вещи и монеты."""
    data = hero(bg, choices={f"bg_spec_{kind}": ["s1"]})
    calc = D.compute(dict(data))
    return {"лист": {k: v for k, v in calc.items() if k != "background"}, "владения": P.resolve(data),
            "выборы": D.client_extra_picks().get("bg:" + bg), "вещи": S.background_kit(bg, data)}


for b in BG:
    a, m = picture(b, b), picture(twins[b], b)
    for k in a:
        assert same(a[k], b, twins[b]) == same(m[k], b, twins[b]), (b, k, a[k], m[k])
SPEC = [b["id"] for b in D.BACKGROUNDS if b.get("spec") and not b.get("own")]
ok(len(BG) >= 18 and len(SPEC) >= 9, f"все {len(BG)} копий дают герою то же, что основа: владения, специализацию (у {len(SPEC)}), вещи и монеты")
ok(D.compute(hero(twins["sage"], choices={"bg_spec_sage": ["s1"]}))["chosen"]["bg_spec_sage"] == ["s1"], "специализация мудреца выбирается и у копии")

# ---------------------------------------------------------------- вещи и монеты в инвентаре нового героя
mine = twins["folk_hero"]
data = hero(mine)
data["proficiency_choices"] = {f"bg:{mine}:tools": ["tool:smiths-tools"]}
r = gm.post("/character/new", data={"csrf_token": gm.t, "name": "Копия героя", "campaign_id": seed.cid, "data": json.dumps(data)})
hid = q("SELECT id FROM characters WHERE name = 'Копия героя'")[0]["id"]
got = {i["name"] for i in q("SELECT name, data FROM items WHERE owner_kind = 'pc' AND owner_id = ?", (hid,)) if json.loads(i["data"]).get("from_background")}
ok(r.status_code == 302 and got == {"Инструменты кузнеца", "Лопата", "Железный котелок", "Обычная одежда", "Кошель"}, "вещи предыстории — в инвентаре героя с копией")
coins = json.loads(q("SELECT data FROM character_state WHERE character_id = ?", (hid,))[0]["data"])["coins"]
ok(coins["gp"] == 10 + q("SELECT start_gold FROM campaigns WHERE id = ?", (seed.cid,))[0]["start_gold"], "монеты из кошеля — тоже")

# ---------------------------------------------------------------- правки копии
v = form(f"/ref/backgrounds/{mine}/edit")
ok(v["like"] == "folk_hero", "форма помнит основу копии")
post(f"/ref/backgrounds/{mine}/edit", dict(v, equipment="Лопата и кошель"))
ok(S.background_kit(mine, data)[0] == 10, "правка текста «Снаряжение» выдачу вещей не меняет")
post(f"/ref/backgrounds/{mine}/edit", dict(v, equipment="", kit={"coins": {}, "items": []}))
ok(S.background_kit(mine, data) == (0, []), "убрали стартовые вещи и монеты — герой их не получает")
again = copy_of("background", twins["sage"], name="Летописец")
ok(D.BACKGROUNDS_BY_ID[again]["like"] == "sage" and D.client_extra_picks()["bg:" + again][0]["set"] == "bg_spec_sage", "копия копии: основа та же")

# ---------------------------------------------------------------- своя с нуля и справочная — как были
v = form("/ref/backgrounds/new")
ok("like" not in v, "своя предыстория с нуля — без основы")
fresh = copy_of("background", "", name="Пустынник")
ok(S.background_kit(fresh, hero(fresh)) == (0, []) and "bg:" + fresh not in D.client_extra_picks(), "и ничего лишнего не выдаёт")
post("/ref/backgrounds/sage/edit", dict(form("/ref/backgrounds/sage/edit"), desc="Другое описание.", like="noble"))
row = q("SELECT data FROM ref_edits WHERE kind = 'background' AND rid = 'sage'")[0]
ok(sorted(json.loads(row["data"])) == ["desc"] and "like" not in D.BACKGROUNDS_BY_ID["sage"], "правка справочной предыстории основу не получает")
post_bad = dict(form("/ref/backgrounds/new"), name="Чужая основа", like=["sage"])
before = set(HB.records("background"))
post("/ref/backgrounds/new", post_bad)
ok("like" not in HB.record("background", (set(HB.records("background")) - before).pop()), "неизвестная основа отбрасывается")
post("/ref/backgrounds/sage/reset", {})

# ================================================================ черты: копия без правок
FEATS = [f["id"] for f in D.FEATS]
twin = {f: copy_of("feat", f) for f in FEATS}
torin = q("SELECT id FROM characters WHERE name = 'Торин'")[0]["id"]
PICKS = {"mi_class": ["wizard"], "mi_cantrip": ["fire-bolt", "light"], "mi_spell": ["magic-missile"], "maneuver": ["riposte", "parry"],
         "elemental_type": ["fire"], "rc_class": ["wizard"], "rc_ritual": ["alarm", "detect-magic"], "sniper_cantrip": ["fire-bolt"],
         "weapon_master_w": ["longsword"]}
HALF_PLATE = [{"id": 1, "kind": "armor", "name": "Полулаты", "qty": 1,
               "data": {"equipped": True, "ac": 14, "armor_cat": "medium", "dex_max": -1, "stealth_dis": True, "srd": "half-plate"}}]
TWO = [{"id": n, "kind": "weapon", "name": str(n), "qty": 1, "data": {"equipped": True, "damage": "1к6", "props": ["finesse"]}} for n in (1, 2)]


def with_feat(fid, cls="fighter", **kw):
    kind = D.feat_kind(fid)
    data = {"race": "half-orc", "class": cls, "level": 5, "abilities_base": AB, "feats": [fid],
            "choices": dict(PICKS, **{f"asi_{fid}": (CO.FEAT_ASI.get(kind) or [])[:1]})}
    return dict(data, **kw)


def sheet(fid, cls="fighter"):
    """Всё, что сайт считает по черте."""
    data = with_feat(fid, cls)
    x("UPDATE characters SET data = ? WHERE id = ?", (json.dumps(data), torin))
    x("DELETE FROM character_state WHERE character_id = ?", (torin,))
    A._PROBLEM_CACHE.clear()
    c = D.compute(dict(data))
    weak = dict(c, abilities=[dict(a, score=8) for a in c["abilities"]], proficiencies={"owned": {}}, spells=[], max_spell_level=0)
    out = {"лист": {k: v for k, v in c.items() if k != "feats"}, "числа": D.feat_numbers(c), "КД": I.armor_class(HALF_PLATE, c),
           "КД с двумя клинками": I.armor_class(TWO, c), "требование": D.feat_requirement(fid, weak), "слабый": D.feat_req_kind(D.FEATS_BY_ID[fid]),
           "тумблеры": CR.toggles_for(c, {"melee": 1, "heavy": 1, "ranged": 1, "weapon": 1}, {}), "тело": EP.body_numbers(c, c["feat_ids"]),
           "ресурсы": D.resource_presets(data, c), "выборы": D.client_extra_picks().get("feat:" + fid) or [], "концентрация": A.conc_advantage(c),
           "справочник": {k: v for k, v in reference.record("feats", fid, {}).items() if k not in ("f", "book")}}
    with A.app.test_request_context():
        A.session["uid"] = seed.uid["gm"]
        ch = A.get_character(torin)
        out.update({"проверки": A.check_sheet(ch), "кости": A.roll_extras_of(ch), "чек": [p["text"] for p in A.character_problems(ch)]})
    return out


for f in FEATS:
    for cls in ("fighter", "wizard"):
        a, m = sheet(f, cls), sheet(twin[f], cls)
        for k in a:
            assert same(a[k], f, twin[f]) == same(m[k], f, twin[f]), (f, cls, k, same(a[k], f, twin[f])[:1500], same(m[k], f, twin[f])[:1500])
ok(len(FEATS) == len(D.FEATS_BY_ID) - len(twin) >= 42, "все копии дают герою то же, что основа")
ok(D.compute(with_feat(twin["resilient"]))["fx"]["saves"] == ["str"] and I.armor_class(TWO, D.compute(with_feat(twin["dual_wielder"])))[0]
   == I.armor_class(TWO, D.compute(with_feat("actor")))[0] + 1, "спасбросок «Устойчивого» и +1 к КД за два клинка — и у копий")

# ---------------------------------------------------------------- счётчик виден в форме: можно изменить и убрать
v = form(f"/ref/feats/{twin['lucky']}/edit")
ok(v["like"] == "lucky" and v["res"] == [{"key": "luck", "name": "Очки удачи", "max": 3, "reset": "long", "lvl": 1}], "счётчик удачи — в форме копии")


def luck(fid):
    data = with_feat(fid)
    x("UPDATE characters SET data = ? WHERE id = ?", (json.dumps(data), torin))
    x("DELETE FROM character_state WHERE character_id = ?", (torin,))
    with A.app.test_request_context():
        A.session["uid"] = seed.uid["gm"]
        return A.roll_extras_of(A.get_character(torin))["luck"], D.feat_numbers(D.compute(data)).get(fid)


v["res"][0].update(max=5, reset="short")
post(f"/ref/feats/{twin['lucky']}/edit", v)
ok(luck(twin["lucky"]) == ({"cur": 5, "max": 5}, ["очки удачи до короткого отдыха (счётчик в трекере)"]), "пять очков вместо трёх — и в окне броска")
post(f"/ref/feats/{twin['lucky']}/edit", dict(v, res=[]))
ok(luck(twin["lucky"]) == (None, None), "счётчик убрали — удачи в окне броска нет")
ok(luck("lucky") == ({"cur": 3, "max": 3}, ["3 очка удачи до долгого отдыха (счётчик в трекере)"]), "справочный «Везунчик» — как был")

# ---------------------------------------------------------------- числа, требование, владения, название
v = form(f"/ref/feats/{twin['alert']}/edit")
post(f"/ref/feats/{twin['alert']}/edit", dict(v, init_add=3))
c, plain = D.compute(with_feat(twin["alert"])), D.compute(with_feat("actor"))
ok(c["initiative_n"] - plain["initiative_n"] == 3 if "initiative_n" in c else D.feat_parts(c, "init_add") == [("Бдительный" + OWN, 3)], "инициатива — из копии")
ok(D.feat_numbers(c)[twin["alert"]] == ["+3 к инициативе (уже в листе)"], "и подпись в листе — её же")
weak = D.compute(with_feat("actor", abilities_base=dict(AB, dex=8)))
v = form(f"/ref/feats/{twin['skulker']}/edit")
ok(not D.feat_requirement(twin["skulker"], weak)[0], "требование копии проверяется")
post(f"/ref/feats/{twin['skulker']}/edit", dict(v, pre=""))
ok(D.feat_requirement(twin["skulker"], weak) == (True, ""), "требование убрали — проверять нечего")
post(f"/ref/feats/{twin['skulker']}/edit", dict(v, pre="Ловкость 15"))
ok(D.feat_requirement(twin["skulker"], weak) == (True, "Ловкость 15") and not D.feat_requirement("skulker", weak)[0], "своё требование проверяет Мастер, справочное — сайт")
page = json.loads(json.dumps(D.client_data()["feats"]))
req = {f["id"]: (f["kind"], f["req"]) for f in page}
ok(req[twin["skulker"]] == ("skulker", "") and req["skulker"] == ("skulker", "skulker") and req[twin["grappler"]] == ("grappler", "grappler"), "конструктор знает, чьё требование проверять")
v = form(f"/ref/feats/{twin['heavily_armored']}/edit")
post(f"/ref/feats/{twin['heavily_armored']}/edit", dict(v, grants={"fixed": ["armor:shield"], "choices": []}))
own = D.compute(with_feat(twin["heavily_armored"], "wizard"))["proficiencies"]["owned"]
ok("armor:shield" in own and "armor:heavy" not in own, "владения копии — те, что задал Мастер")
v = form(f"/ref/feats/{twin['sharpshooter']}/edit")
post(f"/ref/feats/{twin['sharpshooter']}/edit", dict(v, name="Глаз ястреба", resist=["огонь"]))
c = D.compute(with_feat(twin["sharpshooter"]))
ok(CR.toggles_for(c, {"ranged": 1, "weapon": 1}, {})[0]["name"] == "Глаз ястреба (−5 / +10)" and "(Глаз ястреба)" in json.dumps(c["fx"]["atk"], ensure_ascii=False)
   and "Меткий стрелок" not in json.dumps(c["fx"], ensure_ascii=False) and any("Глаз ястреба" in r for r in c["fx"]["resist"]), "в бою — название копии")
v = form(f"/ref/feats/{twin['dungeon_delver']}/edit")
post(f"/ref/feats/{twin['dungeon_delver']}/edit", dict(v, resist=["яд"]))
ok(len(D.compute(with_feat(twin["dungeon_delver"]))["fx"]["resist"]) == 2, "своё сопротивление не вытесняет сопротивление основы")
again = copy_of("feat", twin["gwm"], name="Рука великана")
ok(D.FEATS_BY_ID[again]["like"] == "gwm" and CR.toggles_for(D.compute(with_feat(again)), {"melee": 1, "heavy": 1}, {})[0]["name"] == "Рука великана (−5 / +10)", "копия копии: основа та же")

# ---------------------------------------------------------------- «Стихийный адепт»: копию тоже берут несколько раз
mine = twin["elemental_adept"]
d = with_feat(mine, "wizard", level=8, feats=[mine, mine], choices={"elemental_type": ["fire", "cold"]})
ok(A.clean_character_data(d)["feats"] == [mine, mine] and D.compute(d)["slots"]["elemental_type"]["n"] == 2, "копия берётся дважды, у каждой своя стихия")
ok(A.clean_character_data(dict(d, feats=[mine] * 4 + ["elemental_adept"] * 4 + ["alert", "alert", ["x"], 5]))["feats"].count("alert") == 1
   and len(A.clean_character_data(dict(d, feats=[mine] * 4 + ["elemental_adept"] * 4))["feats"]) == 5, "вместе с основой — не больше пяти")
x("UPDATE characters SET data = ? WHERE id = ?",
  (json.dumps(with_feat(mine, "fighter", race="tiefling", level=3, subclass="champion", choices={"elemental_type": ["fire"], "fstyle": ["defense"]})), torin))
with A.app.test_request_context():
    A.session["uid"] = seed.uid["gm"]
    ch = A.get_character(torin)
    nested = {n["parent"] for n in A.nested_picks(ch, A.levelup_plan(ch))}
ok({f"feat={twin['magic_initiate']}", "feat=magic_initiate"} <= nested and f"feat={mine}" not in nested, "повышение уровня: выборы копии открываются там же")
lid = x("INSERT INTO levelups (campaign_id, character_id, from_level, created_at) VALUES (?, ?, 3, ?)", (seed.cid, torin, A.now()))
page = gm.get(f"/levelup/{lid}").get_data(as_text=True)
opt = {m[0]: m[1] for m in re.findall(r'<option value="([\w-]+)"([^>]*data-asi[^>]*)>', page)}
ok("data-elem" in opt[mine] and "data-elem" in opt["elemental_adept"] and "data-elem" not in opt["alert"], "у копии «Стихийного адепта» спрашивают вид урона")
up = {"csrf_token": gm.t, "hp_mode": "avg", "asi_mode": "feat", "feat": mine}
page = gm.post(f"/levelup/{lid}", data=dict(up, feat_elem="fire")).get_data(as_text=True)
ok("выберите вид урона, который ещё не выбран" in page, "та же стихия второй раз не берётся")
r = gm.post(f"/levelup/{lid}", data=dict(up, feat_elem="cold"))
data = json.loads(q("SELECT data FROM characters WHERE id = ?", (torin,))[0]["data"])
ok(r.status_code == 302 and data["feats"] == [mine, mine] and data["choices"]["elemental_type"] == ["fire", "cold"], "копия взята второй раз — с другой стихией")

# ---------------------------------------------------------------- справочные и черты с нуля — как были
plain = lambda rules: json.dumps({k: [rules[k].get("picks") or [], rules[k].get("fx") or {}] for k in HB.FEAT_RULES_BASE}, default=lambda o: "f", sort_keys=True)  # noqa: E731
ok(plain(CO.FEAT_RULES) == plain(HB.FEAT_RULES_BASE), "правила справочных черт не тронуты")
v = form("/ref/feats/magic_initiate/edit")
ok("like" not in v and v["res"][0]["key"] == "magic_initiate", "у справочной черты счётчик тоже виден в форме")
post("/ref/feats/magic_initiate/edit", dict(v, resist=["огонь"], like="lucky"))
ok(json.loads(q("SELECT data FROM ref_edits WHERE rid = 'magic_initiate'")[0]["data"]) == {"resist": ["огонь"]}, "хранится только правка")
ok([r[0] for r in D.compute(with_feat("magic_initiate"))["fx"]["res"]] == ["magic_initiate"], "добавили сопротивление — счётчик заклинания остался")
v = form("/ref/feats/new")
ok("like" not in v and v["res"] == [], "своя черта с нуля — без основы")
fresh = copy_of("feat", "", name="Пустяк")
ok(fresh not in CO.FEAT_RULES and D.feat_numbers(D.compute(with_feat(fresh))) == {} and D.feat_requirement(fresh, weak) == (True, ""), "и без правил")

print("ALL OK")
