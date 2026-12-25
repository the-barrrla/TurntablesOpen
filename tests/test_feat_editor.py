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
    assert not (v["magic"] or v["hits"] or v["reacts"] or v["acts"] or v["need"] or v["cast"]), f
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
    {"name": "Искра", "effect": "back", "on": "me", "dice": "1к8", "plus": "prof", "dt": "электричество", "save": "dex", "half": True, "any": True},
    {"name": "Плащ", "effect": "ac", "on": "me ally", "add": "prof"}, {"name": "Заслон", "effect": "reduce", "on": "ally", "dice": "1к10", "plus": "con"}])
c = D.compute(hero(rea))
re_ = {s["name"]: s for s in SM.specs(c, ("react",))}
ok(re_["Искра"]["dice"] == "1к8+3" and re_["Искра"]["dc"] == 8 + 3 + 2 and re_["Плащ"]["add"] == 3 and re_["Заслон"]["die"] == "1к10+2",
   "кости, КД и Сл реакций посчитаны от мастерства и характеристик")
ok(re_["Отвод"]["dts"] == "lightning" and re_["Отвод"]["any"] and re_["Отвод"]["res"], "сопротивление электричеству — и от заклинаний, со счётчиком")
ok(re_["Искра"]["any"] and not re_["Заслон"].get("any"), "«и от урона без броска атаки» задаётся у каждой реакции, не только у сопротивления")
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

# ---------------------------------------------------------------- свои действия
dyh = {"name": "Огненное дыхание", "econ": "action", "effect": "damage", "dice": "2d6", "plus": "prof", "dt": "огонь", "save": "dex", "half": True,
       "cond": "blinded", "dur": "10", "again": "end", "area": "все в конусе 15 фт.", "uses": "prof", "reset": "long"}
act_ = make(name="Сердце дракона", desc="Внутри вас огонь.", asi_from=["con"], cast="con", acts=[
    dyh, {"name": "Согреть", "econ": "bonus", "effect": "heal", "dice": "1к8", "plus": "wis", "dt": "огонь", "save": "dex", "half": True, "uses": 1, "reset": "short"},
    {"name": "Дымка", "econ": "free", "effect": "none", "cond": "invisible", "dur": "end", "again": "end", "note": "до первой атаки"}])
key = lambda n: f"hb_{act_.replace('-', '_')}_a{n}"      # noqa: E731
c = D.compute(hero(act_))
s_ = {s["name"]: s for s in SM.specs(c, ("act",))}
b = s_["Огненное дыхание"]
ok((b["dice"], b["dt"], b["save"], b["dc"], b["half"], b["cond"], b["rounds"], b["resave"], b["res"]) ==
   ("2к6+3", "огонь", "dex", 8 + 3 + 2, True, "blinded", 10, "end", key(1)), f"кости с мастерством, Сл от Телосложения, срок и счётчик: {b}")
ok(s_["Согреть"]["dice"] == "1к8+1" and "save" not in s_["Согреть"] and "dt" not in s_["Согреть"], "у лечения нет спасброска и вида урона")
ok(s_["Дымка"]["until"] == "end" and "resave" not in s_["Дымка"] and "res" not in s_["Дымка"], "состояние до конца хода — без повторного спасброска")
presets = {p[0]: (p[2], p[3]) for p in D.resource_presets(hero(act_), c)}
ok(presets[key(1)] == (3, "long") and presets[key(2)] == (1, "short"), f"счётчики действий: {presets}")
ok(any("Сл спасброска 13" in t for t in D.feat_numbers(c)[act_]), "в числах черты — Сл 13")
gives = D.FEATS_BY_ID[act_]["gives"]
ok([g[0] for g in gives] == ["Действие", "Бонусное действие", "Умение"] and "2к6 + бонус мастерства огнём, спасбросок ЛОВ, при успехе половина, при провале — " in gives[0][1]
   and "все в конусе 15 фт." in gives[0][1], f"справочник: {gives}")

d["feats"] = [act_]
x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), torin))
x("UPDATE reaction_asks SET status='skipped' WHERE status='wait'")
A._PROBLEM_CACHE.clear()
page = re.sub(r"\\u([0-9a-f]{4})", lambda m: chr(int(m[1], 16)), text(pl.get(f"/campaign/{cid}/action?actor=pc:{torin}")))
opt = re.search(r'<option value="Сердце дракона"[^>]*>', page).group(0)
ok('data-econ="action"' in opt and all(w in opt for w in ("Огненное дыхание", "Согреть", "Дымка", "2к6+", "спасбросок ЛОВ Сл")), "окно действия: черта с тремя действиями")
hero_st = lambda: json.loads(q("SELECT data FROM character_state WHERE character_id=?", (torin,))[0]["data"])      # noqa: E731
left = lambda n: next((r["cur"] for r in hero_st().get("resources") or [] if r["key"] == key(n)), None)      # noqa: E731
use = lambda n, **kw: pl.post(f"/campaign/{cid}/action", data=dict({"csrf_token": pl.t, "actor": f"pc:{torin}", "type": "feature", "src_sel": "src-feature=Сердце дракона", "desc": "Сердце дракона",      # noqa: E731
                                                                 "mech_key": key(n), "econ": "action"}, **kw))
use(1, effect="damage", amount="9", dtype="огонь", target=f"en:{gob}", gs_on="1", gs_ab="dex", gs_dc=str(b["dc"]), gs_half="1", cond="blinded", cond_dur="rounds",
    cond_rounds="10", cond_save_ab="dex", cond_save_dc=str(b["dc"]))
ok([json.loads(r["data"])["label"] for r in q("SELECT data FROM group_saves WHERE status='open' ORDER BY id")][0] == "Искра (Торин)", "ответный урон реакции сразу стал карточкой Мастера")
gs_ = json.loads(q("SELECT data FROM group_saves WHERE status='open' ORDER BY id DESC")[0]["data"])
mast = int(D.compute(d)["prof"])
ok(gs_["dc"] == b["dc"] and gs_["half"] and gs_["cond"] == "blinded" and left(1) == mast - 1, f"дыхание: спасбросок гоблина с Сл {gs_['dc']}, счётчик {left(1)} из {mast}")
x("UPDATE character_state SET data=json_set(data, '$.hp', 5) WHERE character_id=?", (torin,))
use(2, econ="bonus", effect="heal", amount="6", target=f"pc:{torin}")
ok(hero_st()["hp"] == 11 and left(2) == 0, f"бонусным действием — лечение на 6: {hero_st()['hp']}, счётчик пуст")
use(2, econ="bonus", effect="heal", amount="6", target=f"pc:{torin}")
ok(hero_st()["hp"] == 11, "счётчик пуст — второй раз не лечит")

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
ok("кости или число" in errors(acts=[{"name": "Пусто", "effect": "damage"}]) and "укажите, что оно делает" in errors(acts=[{"name": "Пусто", "effect": "none"}])
   and "при провале" in errors(acts=[{"name": "Пусто", "effect": "none", "save": "con"}]), "действие без костей, состояния и пояснения — ошибка")
ok("хотя бы один" in errors(need=[{"kind": "race", "ids": ["нет-такой"]}]), "условие без вариантов — ошибка")

# ---------------------------------------------------------------- справочник
page = text(gm.get(f"/ref/feats/{fid}"))
ok("Ещё даёт" in page and "дальше ячейками" in page, "в справочнике видно, что черта даёт")
ok(gm.get("/ref/feats/new").status_code == 200 and gm.get(f"/character/{torin}").status_code == 200, "форма и лист открываются")
print("ALL OK")
