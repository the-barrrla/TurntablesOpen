"""Черта Мастера целиком (turntables/feat_edit.py): заклинания, добавки «После попадания», реакции и условия, которые сайт
проверяет сам, — в листе, в бою, в конструкторе и при повышении уровня. Правка и копия черты книги её правил не теряют."""
import json
import re

from common import *  # noqa: F401,F403
import seed  # noqa: F401
from turntables import class_options as CO
from turntables import combat_rules as CR
from turntables import dnd_data as D
from turntables import homebrew as HB
from turntables import reactions as RE
from turntables import subclass_mech as SM

gm, pl = seed.gm, client("pl", create=False)
cid = seed.cid
AB = {"str": 15, "dex": 14, "con": 13, "int": 8, "wis": 12, "cha": 10}
text = lambda r: r.get_data(as_text=True)      # noqa: E731


def post(url, v=None):
    return gm.post(url, data={"csrf_token": gm.t, "data": json.dumps(v, ensure_ascii=False)})


def init(url):
    return json.loads(re.search(r'id="hb-init">(.*?)</script>', text(gm.get(url)), re.S).group(1))


def blank(**kw):
    return dict(HB.view("feat", HB.new_record("feat")), **kw)


def make(**kw):
    before = set(HB.records("feat"))
    r = post("/ref/feats/new", blank(**kw))
    assert r.status_code == 302, re.findall(r'data-hb-goto="\w+">(.*?)</a>', text(r))
    return (set(HB.records("feat")) - before).pop()


def errors(**kw):
    r = post("/ref/feats/new", blank(name="Ошибка", **kw))
    return "" if r.status_code == 302 else " | ".join(re.findall(r'data-hb-goto="\w+">(.*?)</a>', text(r)))


def hero(*feats, **kw):
    return dict({"race": "human", "subrace": "standard", "class": "fighter", "level": 5, "abilities_base": AB, "feats": list(feats),
                 "proficiency_version": 1, "proficiency_choices": {}}, **kw)


# ---------------------------------------------------------------- форма без правок ничего не меняет
for f in [f["id"] for f in D.FEATS]:
    v = init(f"/ref/feats/{f}/edit")["v"]
    assert not (v["magic"] or v["hits"] or v["reacts"] or v["need"] or v["cast"]), f
    assert post(f"/ref/feats/{f}/edit", v).status_code == 302 and not q("SELECT 1 FROM ref_edits WHERE kind = 'feat' AND rid = ?", (f,)), f
ok(True, f"открыть и сохранить без правок: ни у одной из {len(D.FEATS)} черт правок не появилось")

# ---------------------------------------------------------------- заклинания
fid = make(name="Дитя грозы", desc="Гром в крови.", asi_from=["con", "cha"], magic=[
    {"kind": "one", "spell": "Волна грома", "way": "long_slot", "lvl": 1}, {"kind": "one", "spell": "Полёт", "way": "short", "lvl": 9},
    {"kind": "one", "spell": "Свет", "way": "long", "lvl": 1}, {"kind": "pick", "n": 1, "level": 1, "cls": "druid", "way": "long", "lvl": 1}])
pick = next(p["set"] for p in CO.FEAT_RULES[fid]["picks"] if p["set"].startswith("hb_"))
c = D.compute(hero(fid, choices={f"asi_{fid}": ["cha"], pick: ["entangle"]}))
sp = {s["en"]: s for s in c["spells"]}
ways = lambda en: [(w["slot"], bool(w["res"])) for w in sp[en]["ways"]]      # noqa: E731
ok(ways("Thunderwave") == [(None, True), ("any", False)] and ways("Light") == [(None, False)] and "Fly" not in sp,
   "«Волна грома» — раз за отдых и ячейками, заговор — по желанию, «Полёт» — только с 9 уровня")
ok("Entangle" in sp and ways("Entangle") == [(None, True)], "выбранное заклинание друида — раз за долгий отдых")
n = c["race_spells"]["thunderwave"]
ok(n["ability"] == "Харизма" and n["dc"] == 8 + 3 + 1 and c["race_spells"]["entangle"]["dc"] == 12, f"Сл заклинаний — от поднятой Харизмы {n}")
presets = {p[1]: p[2] for p in D.resource_presets(hero(fid, choices={pick: ["entangle"]}), c)}
ok(any("Волна грома" in k and v == 1 for k, v in presets.items()), f"счётчик «раз за отдых» в трекере {list(presets)}")
ok("Fly" in {s["en"] for s in D.compute(hero(fid, level=9))["spells"]}, "на 9 уровне «Полёт» появился")
o = CO.OPTIONS[pick]
ok(o["classes"] == ["druid"] and o["level"] == 1, "выбор — из списка друида, 1 круг")

# ---------------------------------------------------------------- после попадания
hit = make(name="Раскат", desc="Гром.", cast="con", hits=[
    {"name": "Удар грома", "when": "melee", "per": "turn", "dice": "1d6 + 1", "plus": "prof", "dt": "звук", "uses": "prof", "reset": "short",
     "save": "str", "cond": "prone", "until": "", "fail": "", "gate": False},
    {"name": "Добивание", "when": "weapon", "per": "hit", "crit": True, "dice": "2к6", "dt": "weapon", "uses": ""}])
c = D.compute(hero(hit))
sword = {"weapon": True, "melee": True, "dtype": "рубящий", "name": "Меч"}
rows = {r["name"]: r for r in CR.data_addons(c, sword, {f"hb_{hit.replace('-', '_')}_h1": 2}, "", set(), {})}
r = rows["Удар грома"]
ok(list(rows) == ["Удар грома"] and r["dice"] == "1к6+4" and r["dtype"] == "звук" and r["ok"], f"1к6+1 и мастерство: {r['dice']} звуком; критической строки нет")
ok("Добивание" in {x["name"] for x in CR.data_addons(c, sword, {}, "", set(), {"crit": True})}, "на крите — и вторая добавка")
bow = CR.data_addons(c, dict(sword, melee=False, ranged=True), {}, "", set(), {})
ok(not bow[0]["ok"] and "рукопашная" in bow[0]["why"], "из лука — нельзя, причина видна")
spec = next(h for h in c["fx"]["on_hit"] if h["name"] == "Удар грома")
ok(spec["save"]["dc"] == 8 + 3 + 2 and spec["save"]["cond"] == "prone" and spec["save"]["ab"] == "str", "Сл спасброска — от Телосложения: 13")
ok(sum("Удар грома" in t or "Добивание" in t for _c, t in c["fx"]["atk"]["extra"]) == 2, "обе добавки подписаны у оружия")
ok(any("Сл спасброска 13" in t for t in D.feat_numbers(c)[hit]), "в числах черты — Сл 13")

# ---------------------------------------------------------------- реакции
rea = make(name="Громоотвод", desc="Искры.", cast="dex", reacts=[
    {"name": "Отвод", "effect": "resist", "on": "me", "dts": ["электричество"], "any": True, "uses": 1, "reset": "long"},
    {"name": "Искра", "effect": "back", "on": "me", "dice": "1к8", "plus": "prof", "dt": "электричество", "save": "dex", "half": True},
    {"name": "Плащ", "effect": "ac", "on": "me ally", "add": "prof"}, {"name": "Заслон", "effect": "reduce", "on": "ally", "dice": "1к10", "plus": "con"}])
c = D.compute(hero(rea))
re_ = {s["name"]: s for s in SM.specs(c, ("react",))}
ok(re_["Искра"]["dice"] == "1к8+3" and re_["Искра"]["dc"] == 8 + 3 + 2 and re_["Плащ"]["add"] == 3 and re_["Заслон"]["die"] == "1к10+2",
   "кости, КД и Сл реакций посчитаны от мастерства и характеристик")
ok(re_["Отвод"]["dts"] == "lightning" and re_["Отвод"]["any"] and re_["Отвод"]["res"], "сопротивление электричеству — и от заклинаний, со счётчиком")
ok(len([1 for k, _n, _t in RE.owned(c) if k.startswith("fx:hb_")]) == 4, "все четыре — в «О каких реакциях спрашивать»")

# в бою: гоблин попал по герою — окно с реакцией черты, урон пойдёт обидчику
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
d = json.loads(q("SELECT data FROM characters WHERE id=?", (torin,))[0]["data"])
d["feats"] = [rea]
x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), torin))
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin],
                                         "enemies": json.dumps([{"enemy_pick": "Гоблин", "enemy_count": "1", "hp_mode": "std"}])})
gob = q("SELECT id FROM combatants WHERE kind='enemy'")[0]["id"]
j = gm.post(f"/campaign/{cid}/attack/roll", data={"csrf_token": gm.t, "actor": f"en:{gob}", "target": f"pc:{torin}", "src": "src-monster=1",
                                                  "d1": "19"}).get_json()
P_ = [p for p in pl.get("/live").get_json()["prompts"] if p["type"] == "reaction"]
got = {o["name"]: o for o in P_[0]["offers"]} if P_ else {}
ok(j["hit"] and {"Искра", "Плащ"} == set(got), f"попали — предложены реакции черты; «Отвод» молчит: в ударе нет электричества {list(got)}")
r = pl.post(P_[0]["url"], data={"csrf_token": pl.t, "choice": got["Искра"]["id"]}, headers={"X-Requested-With": "fetch"}).get_json()
note = gm.get(j["wait"]["url"]).get_json()["note"]
ok(r["ok"] and "Искра" in note and "спасбросок ЛОВ Сл" in note, f"ответ у Мастера: {note}")

# ---------------------------------------------------------------- условия
need = [{"kind": "lvl", "n": 5}, {"kind": "ability", "ids": ["int", "str"], "n": 13}, {"kind": "race", "ids": ["human", "elf"]},
        {"kind": "cls", "ids": ["fighter"]}, {"kind": "prof", "ids": ["armor:heavy"]}]
nid = make(name="Избранник", desc="Избран.", need=need)
f = D.FEATS_BY_ID[nid]
ok(f["pre"].startswith("5 уровень; Сила или Интеллект 13 или выше; раса: человек или эльф; класс: воин; владение: "), f["pre"])
req = lambda fid, lvl=None, **kw: D.feat_requirement(fid, D.compute(hero(**kw)), lvl)[0]      # noqa: E731
ok(req(nid) and not req(nid, level=4) and req(nid, 5, level=4), "5 уровень — да, 4 — нет, при повышении до 5 — да")
ok(not req(nid, race="dwarf") and not req(nid, **{"class": "wizard"}) and not req(nid, abilities_base=dict(AB, str=8)), "не та раса, класс, характеристика — нет")
view = init(f"/ref/feats/{nid}/edit")["v"]
ok(view["pre"] == "" and len(view["need"]) == 5, "в форме текст остался пустым, условия на месте")
two = make(name="Ученик", desc="Учится.", pre="Разрешение Мастера", need=[{"kind": "feat", "ids": [nid]}, {"kind": "cast"}])
ok(D.FEATS_BY_ID[two]["pre"] == "черта «Избранник»; магия класса; Разрешение Мастера", D.FEATS_BY_ID[two]["pre"])
wiz = {"class": "wizard"}
ok(not req(two, **wiz) and D.feat_requirement(two, D.compute(hero(nid, **wiz)))[0], "нужна другая черта и магия класса")
page = text(gm.get(f"/character/{torin}/edit"))
ok('"need_spec"' in page and '"race_ids"' in page, "конструктор получает условия для проверки")

# ---------------------------------------------------------------- правка и копия черты книги
v = init("/ref/feats/strike_of_the_giants/edit")["v"]
v["need"] = [{"kind": "lvl", "n": 8}]
v["hits"] = [{"name": "Обвал", "when": "melee", "per": "turn", "dice": "1к4", "dt": "weapon"}]
assert post("/ref/feats/strike_of_the_giants/edit", v).status_code == 302
c = D.compute(hero("strike_of_the_giants", choices={"giant_strike": ["fire"]}))
ok({h["key"] for h in c["fx"]["on_hit"]} >= {"giant_strike"} and len(c["fx"]["on_hit"]) == 2 and len(c["fx"]["atk"]["extra"]) == 2,
   "к удару великанов добавилась своя добавка, прежняя на месте")
ok(not req("strike_of_the_giants") and req("strike_of_the_giants", level=8) and not req("strike_of_the_giants", level=8, **wiz),
   "требование книги проверяется вместе с добавленным условием")
post("/ref/feats/strike_of_the_giants/reset")
ok(req("strike_of_the_giants") and "gives" not in D.FEATS_BY_ID["strike_of_the_giants"], "сброс вернул книжную черту")
base = next(f for f in D.FEATS if (CO.FEAT_RULES.get(f["id"]) or {}).get("by") and "gem_revenge" in str(CO.FEAT_RULES[f["id"]]["by"]("int", "x")))
v = dict(HB.view("feat", base), name="Мой дар", like=base["id"], reacts=[{"name": "Плащ", "effect": "ac", "on": "me", "add": 2}])
cp = make(**v)
ok({"gem_revenge", f"hb_{cp.replace('-', '_')}_r1"} <= {s["key"] for s in SM.specs(D.compute(hero(cp)), ("react",))}, "у копии — и реакция книги, и своя")

# ---------------------------------------------------------------- ошибки у полей
ok("Нет заклинания" in errors(magic=[{"kind": "one", "spell": "Абвгд"}]), "неизвестное заклинание — ошибка")
ok("укажите урон" in errors(hits=[{"name": "Пусто"}]), "добавка без урона и спасброска — ошибка")
ok("при провале" in errors(hits=[{"name": "Пусто", "save": "con"}]), "спасбросок без последствий — ошибка")
ok("кости или число" in errors(hits=[{"name": "Криво", "dice": "много"}]) and "кости" in errors(reacts=[{"effect": "reduce"}]), "кривые кости — ошибка")
ok("хотя бы один" in errors(need=[{"kind": "race", "ids": ["нет-такой"]}]), "условие без вариантов — ошибка")

# ---------------------------------------------------------------- справочник
page = text(gm.get(f"/ref/feats/{fid}"))
ok("Ещё даёт" in page and "дальше ячейками" in page, "в справочнике видно, что черта даёт")
ok(gm.get("/ref/feats/new").status_code == 200 and gm.get(f"/character/{torin}").status_code == 200, "форма и лист открываются")
print("ALL OK")
