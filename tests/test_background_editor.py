"""Предыстория Мастера целиком (turntables/background_edit.py): своя с нуля со всеми видами прибавок, правка справочной и
сброс, копия со своими вариантами. Лист, конструктор, стартовые вещи и карточка считают по заданному в форме."""
import json
import re
from common import *  # noqa: F401,F403
import seed  # noqa: F401
from turntables import class_options as CO
from turntables import dnd_data as D
from turntables import homebrew as HB
from turntables import proficiencies as P
from turntables import starting_equipment as S

gm = seed.gm
AB = {"str": 15, "dex": 14, "con": 13, "int": 12, "wis": 10, "cha": 8}
text = lambda r: r.get_data(as_text=True)      # noqa: E731


def post(url, v):
    return gm.post(url, data={"csrf_token": gm.t, "data": json.dumps(v, ensure_ascii=False)})


def init(url):
    return json.loads(re.search(r'id="hb-init">(.*?)</script>', text(gm.get(url)), re.S).group(1))


def form(url):
    return init(url)["v"]


def make(url, v):
    before = set(HB.records("background"))
    r = post(url, v)
    assert r.status_code == 302, re.findall(r'data-hb-goto="\w+">(.*?)</a>', text(r))
    return (set(HB.records("background")) - before).pop()


def errors(url, v):
    r = post(url, v)
    return "" if r.status_code == 302 else " | ".join(re.findall(r'data-hb-goto="\w+">(.*?)</a>', text(r)))


def hero(bg, **kw):
    return dict({"race": "human", "subrace": "standard", "class": "fighter", "level": 3, "abilities_base": AB, "background": bg,
                 "proficiency_version": 1, "proficiency_choices": {}}, **kw)


# ---------------------------------------------------------------- форма без правок ничего не меняет
for b in [b["id"] for b in D.BACKGROUNDS]:
    v = form(f"/ref/backgrounds/{b}/edit")
    assert post(f"/ref/backgrounds/{b}/edit", v).status_code == 302
    assert not q("SELECT 1 FROM ref_edits WHERE kind = 'background' AND rid = ?", (b,)), b
ok(True, f"открыть и сохранить без правок: ни у одной из {len(D.BACKGROUNDS)} предысторий правок не появилось")
opts = init("/ref/backgrounds/new")["opts"]["bg"]
ok(len(opts["feats"]) >= len(D.FEATS_BY_ID) - 5 and any(s[0] == "mi_class" for f in opts["feats"] for s in f["sets"]) and len(opts["things"]) > 100,
   "в форме — список черт, их выборы и вещи справочника")

# ---------------------------------------------------------------- своя с нуля: всё сразу
sage_plain = D.compute(hero("sage"))
NONE = {"fixed": [], "choices": []}
FULL = dict(
    form("/ref/backgrounds/new"), name="Дитя бури", desc="Рождён в грозу.", feature={"name": "Голос грома", "text": "Вас слышно за версту."},
    more=[{"name": "Чутьё погоды", "text": "Знаете погоду на завтра."}],
    grants={"fixed": ["skill:nature", "language:elvish"], "choices": [{"key": "tools", "n": 1, "pool": ["artisan"], "label": "Ремесло", "optional": False}]},
    asi={"dex": 2}, asi_from=["wis", "cha"], speed_add=5, init_add=2, passive_add=3, hp_per_level=1, darkvision=60, resist=["электричество", "звук"],
    res=[{"key": "", "name": "Раскат грома", "max": "prof", "reset": "short", "lvl": 1}],
    magic=[{"lvl": 1, "spell": "Электрошок", "way": "long"}, {"lvl": 3, "spell": "Туманный шаг", "way": "long"}, {"lvl": 5, "spell": "Полёт", "way": "slot"}],
    cast="cha", feats={"ids": ["alert", "magic_initiate"], "only": {"mi_class": ["cleric", "druid"]}}, spells=["Волна грома", "Призыв молнии"],
    spec={"label": "Небо", "required": True, "count": 1, "options": [
        {"id": "", "name": "Север", "note": "", "grants": {"fixed": ["skill:survival"], "choices": []}},
        {"id": "", "name": "Юг", "note": "Жара нипочём", "grants": {"fixed": ["tool:navigators-tools"], "choices": []}}]},
    kit={"coins": {"gp": 12, "sp": 5}, "items": [{"id": "", "name": "Лопата", "qty": 1, "note": "", "pick": ""},
                                               {"id": "", "name": "Осколок молнии", "qty": 2, "note": "Тёплый", "pick": ""},
                                               {"id": "", "name": "", "qty": 1, "note": "", "pick": "tools"}]})
rid = make("/ref/backgrounds/new", FULL)
rec, key = D.BACKGROUNDS_BY_ID[rid], f"bg_spec_{rid}"
ok(rid.startswith("my-") and HB.view("background", rec)["spec"]["options"][1]["id"] == "s1", "своя предыстория создана, у вариантов — номера")
base = D.compute(hero("sage"))
calc = D.compute(hero(rid, choices={f"asi_bg_{rid}": ["wis"], key: ["s0"]}))
score = {a["id"]: a["score"] for a in calc["abilities"]}
ok(score["dex"] == 14 + 1 + 2 and score["wis"] == 10 + 1 + 1 and score["cha"] == 9, "характеристики: +2 сразу и +1 на выбор")
ok(calc["speed"] == base["speed"] + 5 and calc["darkvision"] == 60 and calc["initiative"] == "+5", "скорость, зрение, инициатива")
ok(calc["hp_auto"] == base["hp_auto"] + 3 and calc["passive"] == 10 + 1 + 3, "хиты за уровень и пассивное Восприятие")
fx = calc["fx"]
ok({x.split(" (")[0] for x in fx["resist"]} == {"электричество", "звук"}, "сопротивления в листе")
res = {r[1]: r[2:] for r in fx["res"]}
ok(res["Раскат грома"] == (2, "short") and "Дитя бури: Туманный шаг" in res and not any("Полёт" in n for n in res), "счётчики: ресурс и заклинание раз в долгий отдых")
nums = calc["race_spells"]
ok(nums["misty-step"]["ability"] == "Харизма" and nums["misty-step"]["dc"] == 8 + 2 - 1 and "fly" not in nums, "Сл и атака её заклинаний — от заданной характеристики")
ways = {s["id"]: [w["id"] for w in s["ways"]] for s in calc["spells"]}
ok(ways == {"shocking-grasp": ["free"], "misty-step": ["res:bg_sp_misty_step"]}, "заговор — сколько угодно, «Туманный шаг» — своим счётчиком, «Полёт» ждёт 5 уровня")
own = P.resolve(hero(rid, choices={key: ["s0"]}, proficiency_choices={f"bg:{rid}:tools": ["tool:smiths-tools"]}))["owned"]
ok({"skill:nature", "language:elvish", "skill:survival", "tool:smiths-tools"} <= set(own) and "tool:navigators-tools" not in own, "владения: сразу, на выбор и от варианта")
ok("tool:navigators-tools" in P.resolve(hero(rid, choices={key: ["s1"]}))["owned"], "другой вариант — другие владения")
rows = D.client_extra_picks()["bg:" + rid]
granted = {i for r in rows for v in (r.get("granted") or {}).values() for i in v}
ok({"shocking-grasp", "misty-step", "fly"} <= granted and {key, f"asi_bg_{rid}"} <= {r["set"] for r in rows} and any(r.get("hp_lvl") == [[0, 1]] for r in rows),
   "конструктор знает выборы, заклинания и хиты")
ok({"thunderwave", "call-lightning"} <= set(calc["expanded"]), "дополнительный список заклинаний")
coins, items = S.background_kit(rid, hero(rid, proficiency_choices={f"bg:{rid}:tools": ["tool:smiths-tools"]}))
ok(coins == {"gp": 12, "sp": 5} and len(items) == 3, "стартовые вещи и монеты")
r = gm.post("/character/new", data={"csrf_token": gm.t, "name": "Грозовой", "campaign_id": seed.cid, "data": json.dumps(
    hero(rid, level=1, choices={key: ["s0"]}, proficiency_choices={f"bg:{rid}:tools": ["tool:smiths-tools"]}, feats=["alert"]))})
hid = q("SELECT id FROM characters WHERE name = 'Грозовой'")[0]["id"]
got = {i["name"]: i["qty"] for i in q("SELECT name, qty, data FROM items WHERE owner_kind = 'pc' AND owner_id = ?", (hid,)) if json.loads(i["data"]).get("from_background")}
ok(got.get("Лопата") == 1 and got.get("Осколок молнии") == 2 and "Инструменты кузнеца" in got, "вещи — в инвентаре нового героя")
page = text(gm.get(f"/character/{hid}"))
ok(gm.get(f"/character/{hid}").status_code == 200 and "Чутьё погоды" in page and "Раскат грома" in page, "лист: ещё одна особенность и счётчик")
card = text(gm.get(f"/ref/backgrounds/{rid}"))
for part in ("+2 ЛОВ", "+1 на выбор", "Тёмное зрение", "+5 фт. к скорости", "электричество", "Раскат грома", "Туманный шаг", "Север", "Выживание", "12 зм", "Осколок молнии (2 шт.)", "только жрец"):
    assert part in card, (part, re.sub(r"<[^>]+>", " ", card)[card.find("Прибавки") - 200:][:1500])
ok(True, "карточка справочника перечисляет всё, что даёт предыстория")
ok(gm.get("/character/new").status_code == 200, "конструктор с такой предысторией открывается")

# ---------------------------------------------------------------- правка вариантов: номера не съезжают
v = form(f"/ref/backgrounds/{rid}/edit")
v["spec"]["options"] = [v["spec"]["options"][1], {"id": "", "name": "Запад", "note": "", "grants": NONE}]
post(f"/ref/backgrounds/{rid}/edit", v)
ok([(x["id"], x["name"]) for x in CO.OPTIONS[key]["items"]] == [("s1", "Юг"), ("s2", "Запад")], "убрали «Север» — у «Юга» прежний номер, новый вариант чужого не занял")
ok("tool:navigators-tools" in P.resolve(hero(rid, choices={key: ["s1"]}))["owned"], "и владения варианта остались за ним")

# ---------------------------------------------------------------- ошибки
v = form("/ref/backgrounds/new")
bad = errors("/ref/backgrounds/new", dict(v, name="Ошибки", magic=[{"lvl": 1, "spell": "Нет такого", "way": "long"}],
                                          spec={"label": "", "required": False, "count": 1, "options": [{"id": "", "name": "Один", "note": "", "grants": NONE}]},
                                          kit={"coins": {}, "items": [{"id": "", "name": "", "qty": 1, "note": "", "pick": "tools"}]}))
ok("Нет заклинания" in bad and "хотя бы два варианта" in bad and "нет такого выбора инструмента" in bad, "ошибки названы: заклинание, один вариант, инструмент без выбора")
ok("скорости" in errors("/ref/backgrounds/new", dict(v, name="Ошибки", speed_add=500)).lower() or errors("/ref/backgrounds/new", dict(v, name="Ошибки", speed_add=500)),
   "число за пределами — ошибка у поля")
junk = dict(v, name="Мусор", more="x", asi=[1], asi_from={"a": 1}, resist="огонь", res=5, magic={"a": 1}, cast=["int"], feats=[1], spells="x", spec=[], kit=7, darkvision="60")
ok(post("/ref/backgrounds/new", junk).status_code in (200, 302, 400), "мусор в полях страницу не роняет")

# ---------------------------------------------------------------- справочная: правка и сброс поля
url = "/ref/backgrounds/sage/edit"
v = dict(form(url), speed_add=10, resist=["огонь"])
v["spec"]["options"][0]["name"] = "Алхимик-самоучка"
post(url, v)
row = json.loads(q("SELECT data FROM ref_edits WHERE kind = 'background' AND rid = 'sage'")[0]["data"])
calc = D.compute(hero("sage", choices={"bg_spec_sage": ["s0"]}))
ok(sorted(row) == ["resist", "spec", "speed_add"] and calc["speed"] == sage_plain["speed"] + 10 and calc["chosen"]["bg_spec_sage"] == ["s0"],
   "правка справочной: хранится только изменённое, выбор героя на месте")
gm.post("/ref/backgrounds/sage/reset", data={"csrf_token": gm.t, "field": "speed_add"})
ok(D.compute(hero("sage"))["speed"] == sage_plain["speed"] and "resist" in D.BACKGROUNDS_BY_ID["sage"], "сброшено одно поле")
gm.post("/ref/backgrounds/sage/reset", data={"csrf_token": gm.t})
now = D.compute(hero("sage"))
ok(json.dumps(now["fx"], default=str) == json.dumps(sage_plain["fx"], default=str) and CO.OPTIONS["bg_spec_sage"]["by_id"]["s0"]["name"] == "Алхимик"
   and "gives" not in D.BACKGROUNDS_BY_ID["sage"], "сброшено всё — запись как в книге")

# ---------------------------------------------------------------- копия: свои варианты — свой набор, выбор героев переезжает
mine = make("/ref/backgrounds/new?from=house_agent", dict(form("/ref/backgrounds/new?from=house_agent"), name="Агент Дома (наш)"))
r = gm.post("/character/new", data={"csrf_token": gm.t, "name": "Агент", "campaign_id": seed.cid, "data": json.dumps(
    hero(mine, level=1, choices={"bg_spec_house_agent": ["s4"]}))})
aid = q("SELECT id FROM characters WHERE name = 'Агент'")[0]["id"]
chosen = lambda: json.loads(q("SELECT data FROM characters WHERE id = ?", (aid,))[0]["data"])["choices"]      # noqa: E731
ok(chosen()["bg_spec_house_agent"] == ["s4"], "копия без правок выбирает Дом из набора основы")
url = f"/ref/backgrounds/{mine}/edit"
v = form(url)
v["spec"]["options"][4]["grants"]["fixed"].append("skill:arcana")
post(url, v)
ok(chosen() == dict(chosen(), **{f"bg_spec_{mine}": ["s4"]}) and "bg_spec_house_agent" not in chosen(), "у копии изменили Дом — выбор героя перешёл в её набор")
ok("skill:arcana" in P.resolve(json.loads(q("SELECT data FROM characters WHERE id = ?", (aid,))[0]["data"]))["owned"]
   and "skill:arcana" not in P.resolve(hero("house_agent", choices={"bg_spec_house_agent": ["s4"]}))["owned"], "новое владение — только у копии")
print("ALL OK")
