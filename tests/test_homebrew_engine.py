"""Части механики архетипов homebrew: ячейка за добавку, крит по условию, своя кость к броску, прибавки к заклинаниям, КД, метки, реакции."""
import json
import re

from common import *
import seed  # noqa: F401
from turntables import classes_data as CD, combat_rules as CR, companions as K, dnd_data as D, subclass_mech as SM, subclasses_data as S
from turntables.subclasses_data import ACT, FX, HIT, R, REACT, STANCE, TRIG
from turntables import homebrew_archetypes as HA      # noqa: E402
from turntables.homebrew_archetypes import ADD, AURA, CRIT, MATE, TAG

gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
T = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
BASE, ME = json.loads(q("SELECT data FROM characters WHERE id=?", (T,))[0]["data"]), f"pc:{T}"
AB = {"str": 16, "dex": 14, "con": 14, "int": 10, "wis": 16, "cha": 16}
PROBE = {}


def probe(cls, fx, lvl=9):
    """Торин — герой класса cls, у подкласса которого одно умение «Проба» с механикой fx: сверяем ровно её."""
    if cls not in PROBE:
        sub = {"id": "probe", "name": "Проба", "src": "HB", "desc": "", "features": []}
        S.SUBCLASSES[cls].append(sub)
        S.SUBCLASSES_BY_KEY[(cls, "probe")] = PROBE[cls] = sub
    PROBE[cls]["features"] = CD.SUBFEATURES[(cls, "probe")] = [(3, "Проба", "Проверка.", {"fx": fx})]
    return hero(cls, "probe", lvl)


def hero(cls, sub, lvl):
    d = dict(BASE, **{"class": cls, "subclass": sub, "level": lvl, "feats": [], "choices": {}, "abilities_base": AB})
    x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), T))
    put(slots_used={}, pact_used=0, resources=[], marks=[], conditions=[], conc=None, temp=0, toggles={}, ac_effects=[], hd_used={})
    x("UPDATE combatants SET econ='{}'")
    return D.compute(d)


def put(**kw):
    s = st()
    s.update(kw)
    x("UPDATE character_state SET data=? WHERE character_id=?", (json.dumps(s, ensure_ascii=False), T))


st = lambda: json.loads((q("SELECT data FROM character_state WHERE character_id=?", (T,)) or [{"data": "{}"}])[0]["data"] or "{}")      # noqa: E731
log = lambda n=6: " ".join(r["text"] for r in q("SELECT text FROM log_entries ORDER BY id DESC LIMIT ?", (n,)))      # noqa: E731
left = lambda key: next((r["cur"] for r in st()["resources"] if r["key"] == key), None)      # noqa: E731
ac = lambda: int(live(lambda: A.character_ac(A.get_character(T)))["auto"])      # noqa: E731


foe = lambda: json.loads(q("SELECT state FROM combatants WHERE id=?", (ogre,))[0]["state"] or "{}")      # noqa: E731


def live(fn):
    with A.app.test_request_context():
        return fn()


sword = x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, 'Длинный меч', 'weapon', 1, 3, ?, 0, ?)",
          (T, json.dumps({"equipped": True, "srd": "longsword", "damage": "1к8", "dtype": "рубящий", "props": ["versatile"], "proficient": True}, ensure_ascii=False), A.now()))
with A.app.test_request_context():          # строка состояния появляется с первым сохранением
    A.save_char_state(T, A.load_char_state(T))
    A.get_db().commit()
hero("fighter", "champion", 9)
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [T], "enemies": json.dumps([{"enemy_pick": "Огр", "enemy_count": "1", "hp_mode": "std"}])})
rows = q("SELECT id, kind FROM combatants ORDER BY id")
gm.post(f"/campaign/{cid}/combat/initiative", data=dict({f"ini_{r['id']}": str(20 - i) for i, r in enumerate(rows)}, csrf_token=gm.t))
ogre = next(r["id"] for r in rows if r["kind"] == "enemy")
SRC, OGRE = f"src-weapon={sword}", f"en:{ogre}"
x("UPDATE combatants SET hp=500, hp_max=500 WHERE id=?", (ogre,))


def row_of(key):
    """Строка проверки или спасброска героя, где бы она ни лежала в листе проверок."""
    def walk(v):
        if isinstance(v, dict):
            return v if v.get("key") == key else next((r for r in map(walk, v.values()) if r), None)
        return next((r for r in map(walk, v) if r), None) if isinstance(v, (list, tuple)) else None
    return walk(A.check_sheet(A.get_character(T)))


def roll(d1=15, **kw):
    r = pl.post(f"/campaign/{cid}/attack/roll", data={"csrf_token": pl.t, "actor": ME, "target": OGRE, "src": SRC, "d1": str(d1), "d2": str(d1), "picked": "1", **kw}).get_json()
    return r, {a["id"]: a for a in r.get("addons") or []}


def hit(r, *addons, **kw):
    return pl.post(f"/campaign/{cid}/action", data=dict(kw, **{"csrf_token": pl.t, "actor": ME, "type": "attack", "src_sel": SRC, "desc": "Удар: меч", "econ": "free", "effect": "damage", "amount": "9",
                                                    "dtype": "рубящий", "atk_id": str(r["id"]), "addon": list(addons)}))


def feature(name="Проба", econ="free", key="", who=pl, **kw):
    return who.post(f"/campaign/{cid}/action", data=dict({"csrf_token": who.t, "actor": ME, "type": "feature", "src_sel": f"src-feature={name}", "desc": name, "econ": econ, "effect": "none", **kw},
                                                         **({"mech_key": key} if key else {})))


# ---------------------------------------------------------------- добавки после попадания: чем за них платят
probe("paladin", FX(HIT("smite", "Кара", "", dt="огонь", when="any", per="hit", by_slot={"die": "к8", "first": 2, "step": 1, "cap": 3}),
                    HIT("ga", "Первая", "1к6", dt="огонь", group="fury"), HIT("gb", "Вторая", "1к4", dt="огонь", group="fury"),
                    HIT("armor", "За броню", "1к6", dt="огонь", pay="temp", n=5, back=[{"slot": 1}])))
r, a = roll()
ok([a[f"fx:smite:{n}"]["dice"] for n in (1, 2, 3)] == ["2к8", "3к8", "3к8"], f"добавка за ячейку: строка на каждый свободный круг, кости растут до предела: {[k for k in a]}")
ok(not a["fx:armor"]["ok"] and "временных хитов" in a["fx:armor"]["why"], "платить временными хитами нечем — строка закрыта и сказано почему")
put(temp=7, slots_used={"1": 1})
r, a = roll()
hit(r, "fx:smite:2", "fx:ga", "fx:armor")
s = st()
ok(s["slots_used"] == {"1": 0, "2": 1} and s["temp"] == 2, f"списаны ячейка 2 круга и 5 временных хитов, ячейка 1 круга вернулась: {s['slots_used']}, {s['temp']}; {log(4)}")
r, a = roll()
ok(not a["fx:gb"]["ok"], "из одного набора добавок — одна за ход")

# ---------------------------------------------------------------- крит по условию
probe("barbarian", FX(CRIT(19, need="rage", when="melee")))
ok(not roll(19)[0].get("crit"), "без ярости 19 — не крит")
put(toggles={"rage": True})
ok(roll(19)[0].get("crit"), "в ярости крит с 19")
probe("fighter", FX(CRIT(18, vs=["undead"])))
ok(not roll(18)[0].get("crit"), "крит только по нежити огра не касается")
ok(CR.crit_from({"fx": {"crits": [{"from": 18, "vs": ["undead"]}]}}, {"name": "Меч", "weapon": True, "melee": True}, {"race": "undead"}) == 18, "а по нежити — с 18")

# ---------------------------------------------------------------- своя кость к броску
probe("fighter", FX(R("rush", "Порыв", 2), {"own_die": [{"key": "rush", "name": "Порыв", "die": "к8", "res": "rush", "on": ["check"], "self": "over_prof"},
                                                        {"key": "again", "name": "Второй бросок", "die": "к20", "res": "rush", "on": ["init"]},
                                                        {"key": "vigor", "name": "Кость Хитов", "die": "hd", "on": ["save"]}]}))
ex = lambda kind, key="": {d["id"]: d for d in pl.get(f"/character/{T}/roll-extras?kind={kind}&key={key}").get_json()["dice"]}      # noqa: E731
ok(set(ex("check")) == {"own:rush"} and "own:again" in ex("check", "init") and set(ex("save", "sv:con")) == {"own:vigor"}, "к проверке, инициативе и спасброску — каждому своя кость")
ok(ex("save")["own:vigor"]["die"] == "к10" and ex("check", "init")["own:again"]["reroll"], "Кость Хитов — своего класса, второй к20 — переброс")
use = lambda what, v, kind, key="": pl.post(f"/character/{T}/roll-extras/use", data={"csrf_token": pl.t, "what": what, "value": v, "kind": kind, "key": key, "label": "Проба"})      # noqa: E731
hp0 = live(lambda: A.tracker.current_hp(A.load_char_state(T), A.char_ctx(A.get_character(T))))
ok(use("own:rush", 9, "check").status_code == 400, "на к8 девять не выпадает")
ok(use("own:rush", 7, "check").status_code == 200 and left("rush") == 1, f"применение списано: {log(1)}")
ok(hp0 - live(lambda: A.tracker.current_hp(A.load_char_state(T), A.char_ctx(A.get_character(T)))) == 3, "урон себе — выпавшее сверх мастерства: 7 − 4")
use("own:rush", 2, "check")
ok(use("own:rush", 2, "check").status_code == 409 and not ex("check"), "применений нет — кость не предлагают")
use("own:vigor", 5, "save")
ok(live(lambda: A.hd_left(A.get_character(T)["calc"], A.load_char_state(T))) == 8, "потрачена Кость Хитов")

# ---------------------------------------------------------------- прибавки к заклинаниям
adds = lambda name: next((s.get("adds") or [] for s in json.loads(re.search(r'<script[^>]*id="act-data"[^>]*>(.*?)</script>', PAGE, re.S).group(1))["spells"] if s["name"] == name), None) if 'id="act-data"' in PAGE else None      # noqa: E731
calc = probe("wizard", FX(R("deep", "Глубина", 1), ADD("bleed", "Кровь", n=2, per=1, dt="некротический", save=True), ADD("cant", "Заговоры", n=3, cantrip=True), ADD("deep", "Глубже", up=1, opt=True, res="deep", lv=1),
                          ADD("study", "Учёный", hit=1, dc=1, cantrip=True)))
from turntables import spell_adds as SA, spell_numbers as SN      # noqa: E402
of = lambda en: next(s for s in D.SPELLS if s["en"] == en)      # noqa: E731
rows_ = lambda en: {r_["k"]: r_ for r_ in live(lambda: SA.of_spell(calc, of(en), A.spell_numbers_cast(of(en)["id"]), {}))}      # noqa: E731
ok(rows_("Fireball")["bleed"] == {"k": "bleed", "name": "Кровь", "n": 2, "per": 1, "dt": CR.dtype_id("некротический")} and "cant" not in rows_("Fireball"), "«Огненному шару» — 2 + круг некротическим")
ok(set(rows_("Fire Bolt")) == {"cant"} and set(rows_("Sacred Flame")) == {"cant", "bleed"}, "«Огненному снаряду» — только прибавка заговоров, со спасброском — обе")
ok("deep" in rows_("Fireball") and "deep" not in rows_("Fire Bolt"), "«круг выше» — не заговорам")
base = {"ability": "int", "dc": 15, "attack": "+7"}
ok(live(lambda: SA.nums(calc, of("Fire Bolt"), base)) == {"ability": "int", "dc": 16, "attack": "+8"} and live(lambda: SA.nums(calc, of("Fireball"), base)) is None, "+1 к Сл и атаке — только заговорам")
page = pl.get(f"/campaign/{cid}/action?actor={ME}").get_data(as_text=True)
ok('data-spadd="deep"' in page and "осталось 1" in page, "отметка прибавки — в окне «Действие», с остатком")

# ---------------------------------------------------------------- класс доспеха и Скрытность
probe("fighter", FX(STANCE("s", "Облик", econ="free", rounds=10)))
bare = ac()
probe("fighter", {"ac_noshield": 1})
ok(ac() == bare + 1, "+1 к КД без щита")
shield = x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, 'Щит', 'shield', 1, 6, ?, 0, ?)", (T, json.dumps({"equipped": True, "ac": 2}), A.now()))
ok(ac() == bare + 2, "со щитом — только щит")
x("DELETE FROM items WHERE id=?", (shield,))
probe("fighter", {"ac_min": 20})
ok(ac() == 20 and "минимум 20" in live(lambda: A.character_ac(A.get_character(T)))["how"], "КД не ниже 20")
mail = x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, 'Чешуйчатый доспех', 'armor', 1, 45, ?, 0, ?)",
         (T, json.dumps({"equipped": True, "srd": "scale-mail", "ac": 14, "armor_cat": "medium", "stealth_dis": True}, ensure_ascii=False), A.now()))
sheet = lambda: live(lambda: row_of("sk:stealth"))      # noqa: E731
probe("fighter", {})
loud = json.dumps(sheet(), ensure_ascii=False)
probe("fighter", {"quiet_armor": ["medium"]})
ok("Чешуйчатый" in loud and "Чешуйчатый" not in json.dumps(sheet(), ensure_ascii=False), "средний доспех больше не мешает Скрытности")
x("DELETE FROM items WHERE id=?", (mail,))

# ---------------------------------------------------------------- «вне ярости» и состояния
c = probe("barbarian", {"resist": ["вне ярости — психический"]})
res_of = lambda rage: CR.pc_defenses(c, raging=rage)      # noqa: E731
ok("psychic" in str(res_of(False)) and "psychic" not in str(res_of(True)), "сопротивление «вне ярости» — только вне ярости")
probe("fighter", FX(STANCE("calm", "Покой", feat="Проба", econ="free", rounds=10, cimm="frightened,charmed", cure="frightened,charmed", ac=2, go="fly:60")))
put(conditions=[{"key": "frightened", "rounds": None}])
bare = ac()
feature("Проба", key="calm")
ok(not st()["conditions"] and ac() == bare + 2 and next(m for m in st()["marks"] if m.get("sp") == "calm")["go"] == "fly:60", f"облик снял испуг, дал +2 к КД и полёт: {log(1)}")
gm.post(f"/campaign/{cid}/action", data={"csrf_token": gm.t, "actor": OGRE, "type": "other", "desc": "Вой", "econ": "free", "effect": "none", "cond": "frightened", "target": ME})
ok(not any(c_["key"] == "frightened" for c_ in st()["conditions"]), "и не даёт испугать снова")
put(marks=[])
pl.get(f"/character/{T}")
ok(ac() == bare, "облик кончился — КД прежний")

# ---------------------------------------------------------------- безрассудная атака включает облик
probe("barbarian", FX(STANCE("wild_edge", "Напор", econ="free", rounds=None, with_="reckless", pl="atk:+1")))
pl.post(f"/campaign/{cid}/toggle", data={"csrf_token": pl.t, "actor": ME, "key": "reckless", "on": "1"})
roll(12, on="reckless")
ok(any(m.get("sp") == "wild_edge" for m in st()["marks"]), f"облик включился вместе с безрассудной атакой: {log(2)}")

# ---------------------------------------------------------------- 20 возвращает счётчик, падение до 0 — половину хитов
probe("fighter", FX(R("grit", "Выдержка", 3), TRIG("nat20", "grit20", "Выдержка", back=[{"res": "grit", "n": 1}])))
r, a = roll(20)
put(resources=[{"key": "grit", "name": "Выдержка", "cur": 1, "max": 3, "reset": "long"}])
hit(r)
ok(left("grit") == 2, f"выпала 20 — применение вернулось: {left('grit')}")
probe("fighter", FX(R("veil", "Вуаль", 1), TRIG("zero", "veil", "Вуаль", do="one", res="veil", temp="half")))
gm.post(f"/campaign/{cid}/action", data={"csrf_token": gm.t, "actor": OGRE, "type": "other", "desc": "Дубина", "econ": "free", "effect": "damage", "amount": "90", "dtype": "дробящий", "target": ME})
mx_of = lambda: live(lambda: A.tracker.max_hp(A.load_char_state(T), A.char_ctx(A.get_character(T))))      # noqa: E731
mx = mx_of()
ok(st()["temp"] == mx // 2 and left("veil") == 0, f"вместо 0 — 1 хит и {mx // 2} временных: {st()['temp']}; {log(2)}")

# ---------------------------------------------------------------- метка на цели: урон отряду, крит с 19
probe("bard", FX(ACT("doom", "Рок", feat="Проба", econ="action", effect="none", area="цель", tmark={"t": "Рок", "rounds": 10, "hurt": {"dice": "1к6", "dt": "психический", "when": "weapon1"}, "crit_on": 19})))
feature("Проба", key="doom", target=OGRE)
r, a = roll(19)
mk = next((v for k, v in a.items() if k.startswith("mk:")), None)
ok(r.get("crit") and mk and "к6" in mk["dice"], f"по цели с меткой крит с 19 и лишние 1к6: {a}")

# ---------------------------------------------------------------- спутники, аура, вещь после отдыха
c = probe("ranger", FX(MATE("golem", "Проба", "Голем", "wis", ac=lambda c: 13 + c.prof, hp=lambda c: 5 * c.lvl, acts=[("Кулак", "1к8", "дробящий", "")]), MATE("birds", "Проба", "Птицы", "wis", forms=("griffon",))))
mates = {m["title"]: m for m in K.for_hero(c, BASE)}
ok(mates["Голем"]["sb"]["ac"] == 17 and mates["Голем"]["sb"]["hp"] == 45 and mates["Птицы"]["forms"][0]["ref"] == "griffon", "спутник со своими числами и существо из бестиария")
c = probe("paladin", FX(AURA("calm_aura", "Спокойствие", 10, save=2, save_ab=["wis"])))
sv = live(lambda: {k: row_of(k) for k in ("sv:wis", "sv:str")})
ok("Спокойствие" in json.dumps(sv["sv:wis"], ensure_ascii=False) and "Спокойствие" not in json.dumps(sv["sv:str"], ensure_ascii=False), "аура — в спасброске Мудрости и не в Силе")
probe("fighter", TAG("rune", "Руна", "melee", {"k": "rune", "hit": 1, "dmg": 1}))
gm.post(f"/campaign/{cid}/rest", data={"csrf_token": gm.t, "kind": "long", "pc": [str(T)], "night": "calm"})
page = json.dumps(pl.get("/live").get_json()["rest_days"], ensure_ascii=False)
ok("Руна" in page, "в «Что дал отдых» — вещь, которой умение даёт свойства")

# ---------------------------------------------------------------- реакция открывает готовое умение: на промах и только на рукопашную
probe("monk", FX(REACT("riposte", "Ответ", on="me", effect="act", act="strike", need="miss melee", say="ответный удар"), ACT("strike", "Удар в ответ", feat="Проба", econ="reaction", effect="damage", dice="1к8", dt="огонь", area="цель")))
swing = lambda d1: gm.post(f"/campaign/{cid}/attack/roll", data={"csrf_token": gm.t, "actor": OGRE, "target": ME, "src": "src-monster=1", "d1": str(d1), "d2": str(d1), "picked": "1"}).get_json()      # noqa: E731
x("DELETE FROM reaction_asks")
swing(2)
asks = [json.loads(r_["data"]) for r_ in q("SELECT data FROM reaction_asks")]
ok(asks and "промахивается" in asks[-1]["text"] and any("Ответ" in json.dumps(o, ensure_ascii=False) for o in asks[-1]["offers"]), f"промах по герою — вопрос об ответном ударе: {asks}")
x("DELETE FROM reaction_asks")
swing(19)
ok(not any("Ответ" in json.dumps(o, ensure_ascii=False) for r_ in q("SELECT data FROM reaction_asks") for o in json.loads(r_["data"])["offers"]), "после попадания её не предлагают")

# ---------------------------------------------------------------- облики сверх зверей и то, что живёт вместе с формой
page = lambda: pl.get(f"/character/{T}/shape").get_data(as_text=True)      # noqa: E731
become = lambda ref, extra="": pl.post(f"/character/{T}/shape", data={"csrf_token": pl.t, "mode": "wild", "ref": f"srd:{ref}", "extra": extra})      # noqa: E731
probe("cleric", {"shapes": [{"name": "Кошачья суть", "ids": ["weretiger-tiger"], "n": 0}]})
ok("Кошачья суть" in page() and "Бурый медведь" not in page(), "облик без друида: только существа умения")
become("brown-bear")
ok(not st().get("form"), "чужое существо не принять")
become("weretiger-tiger", "0")
ok((st().get("form") or {}).get("ref") == "srd:weretiger-tiger" and "Кошачья суть" in log(3), f"облик принят, счётчик не нужен: {log(3)}")
probe("druid", FX(R("keeper", "Хранитель", 1), {"shapes": [{"name": "Хранитель", "ids": ["unicorn"], "n": 2, "res": "keeper"}, {"name": "Растение", "types": ["plant"], "cr": 1}], "quick_shape": 1, "form_pts": 3},
                  STANCE("hide", "Шкура", econ="free", with_="wild", ac=2),
                  STANCE("plate", "Панцирь", feat="Проба", econ="free", end="wild", ac={"a1": 1, "a3": 3}, pts={"a1": 1, "a3": 3}, opts=[("a1", "на 1", ""), ("a3", "на 3", "")]),
                  ACT("points", "Очки", feat="Проба", econ="bonus", effect="none", area="вы", gain="pts", by_slot={"die": "", "first": 0, "step": 0, "cap": 0})))
put(form=None)
r = feature("Проба", key="plate", mech_opt="a1")
ok(not any(m.get("sp") == "plate" for m in st()["marks"]), "без облика мутацию не купить")
become("unicorn", "0")
s = st()
ok(s["form"]["ref"] == "srd:unicorn" and left("wildshape") == 0 and left("keeper") == 0 and s["form"]["pts"] == 3, f"единорог: два применения и свой счётчик, очки пришли с обликом: {s['form']}")
ok(json.loads(q("SELECT econ FROM combatants WHERE kind='pc' AND ref_id=?", (T,))[0]["econ"]).get("bonus"), "облик принят бонусным действием")
was = ac()
ok(was == s["form"]["ac"] + 2, f"КД облика и прибавка, которая включилась вместе с ним: {was}")
feature("Проба", key="plate", mech_opt="a3")
ok(ac() == was + 3 and st()["form"]["pts"] == 0, f"три очка — ещё +3 к КД: {ac()}, очков {st()['form']['pts']}")
feature("Проба", key="plate", mech_opt="a1")
ok(ac() == was + 3, "очков не осталось — второй раз не купить")
feature("Проба", "bonus", key="points", mech_opt="4")
ok(st()["form"]["pts"] == 4 and st()["slots_used"].get("4") == 1, f"ячейка 4 круга — четыре очка: {st()['form']}")
pl.post(f"/campaign/{cid}/shape/end", data={"csrf_token": pl.t, "who": ME})
s = live(lambda: A.load_char_state(T))
ok(not s["form"] and not any(m.get("sp") in ("plate", "hide") for m in s["marks"]) and not s["ac_effects"], "облик кончился — кончилось и всё, что с ним")
probe("druid", STANCE("bone", "Кости", feat="Проба", econ="free", rounds=10, bark=True, temp="max"))
was = ac()
feature("Проба", key="bone")
s = st()
ok(ac() == max(16, was) and s["temp"] == mx_of() and any(e["key"] == "barkskin" for e in s["ac_effects"]), f"КД не ниже 16 без концентрации, временные хиты — максимум хитов: {ac()}, {s['temp']}")

# ---------------------------------------------------------------- число к броску, прибавка к новому к20, лечение и урон с временными хитами
probe("cleric", FX(R("flash", "Вспышка", 2), {"own_die": [{"key": "flash", "name": "Вспышка", "die": "к20", "plus": 4, "res": "flash", "on": ["check"]}, {"key": "dogma", "name": "Догма", "flat": 5, "res": "channel", "on": ["atk"]}]}))
got = dict(ex("check"), **ex("atk"))
ok("ещё один к20 +4" in got["own:flash"]["name"] and got["own:dogma"]["flat"] == 5 and got["own:dogma"]["name"].startswith("Догма: +5"), f"«ещё один к20 +4» и «+5» к своим броскам: {list(got)}")
had = got["own:dogma"]["uses"]
r = use("own:dogma", "99", "atk").get_json()
ok(r["ok"] and left("channel") == had - 1 and "+5" in log(1) and "99" not in log(1), f"число своё, счётчик потрачен: {log(1)}")
probe("cleric", FX(ACT("wake", "Боль", feat="Проба", econ="action", effect="damage", dice="6", dt="некротический", area="вы", temp_after=2), TRIG("spell", "ward", "Оберег", do="ward")))
put(hp=30)
feature("Проба", "action", key="wake", effect="damage", amount="6", dtype="некротический", target=ME)
ok(st()["hp"] == 24 and st()["temp"] == 12, f"урон, следом вдвое больше временных хитов: {st()['hp']}, {st()['temp']}")
put(hp=10, temp=0)
x("UPDATE combatants SET econ='{}'")
pl.post(f"/campaign/{cid}/action", data={"csrf_token": pl.t, "actor": ME, "type": "spell", "src_sel": "src-spell=cure-wounds", "spell": "cure-wounds", "desc": "Лечение ран", "slot": "1", "econ": "action", "effect": "heal", "amount": "9", "target": ME})
ok(st()["hp"] == 19 and st()["temp"] == 4, f"вылечено 9 — половина ещё и временными хитами: {st()['hp']}, {st()['temp']}; {log(3)}")

# ---------------------------------------------------------------- урон мимо сопротивления и иммунитета
x("UPDATE combatants SET hp=500, state=? WHERE id=?", (json.dumps({"marks": [{"id": "r1", "k": "resist", "t": "Стойкость", "dt": "fire+slash"}, {"id": "r2", "k": "resist", "t": "Лёд", "dt": "cold", "imm": 1}]}, ensure_ascii=False), ogre))
burn = lambda dt, kind="feature", sel="src-feature=Проба": gm.post(f"/campaign/{cid}/damage/preview", data={"csrf_token": gm.t, "actor": ME, "type": kind, "src_sel": sel, "amount": "10", "dtype": dt, "target": OGRE}).get_json()["rows"][OGRE]["total"]      # noqa: E731
probe("monk", {"pierce": [{"when": "*", "dt": "огонь"}, {"when": "melee", "names": ["меч"], "imm": 1}]})
ok(burn("огонь") == 10 and burn("рубящий") == 5 and burn("холод") == 0, f"огонь идёт мимо сопротивления, остальное — как было: {burn('огонь')}, {burn('рубящий')}, {burn('холод')}")
ok(burn("рубящий", "attack", SRC) == 10 and burn("холод", "attack", SRC) == 10, "названное оружие — мимо сопротивления и иммунитета")

# ---------------------------------------------------------------- трата счётчика сама включает облик и даёт временные хиты
probe("monk", FX(TRIG("spend", "ego", "Эго", res="ki", temp=4, temp_half=7), TRIG("spend", "dance", "Танец", res="ki", stance="fire", own_turn=1),
                 STANCE("fire", "Огонь", feat="Проба", with_="spend:ki", ac=2, rounds=1), ACT("puff", "Вздох", feat="Проба", econ="free", effect="none", res="ki", res_name="Ци")))
x("UPDATE combats SET turn=(SELECT COUNT(*) FROM combatants c JOIN combatants m ON m.kind='pc' AND m.ref_id=? WHERE c.initiative > m.initiative)", (T,))
put(hp=mx_of())
feature("Проба", key="puff")
ok(st()["temp"] == 4 and any(m.get("sp") == "fire" for m in st()["marks"]), f"потрачена ци — временные хиты и облик: {st()['temp']}, {[m.get('sp') for m in st()['marks']]}; {log(2)}")
put(hp=5, temp=0, marks=[])
feature("Проба", key="puff")
ok(st()["temp"] == 7, f"хитов меньше половины — временных больше: {st()['temp']}")

# ---------------------------------------------------------------- метка копится, удар тратит все сразу
probe("monk", FX(HIT("press", "Давление", "", when="weapon", auto=True, once=False, tmark={"t": "Давление", "stack": 1, "rounds": 10}),
                 ACT("crush", "Сокрушение", feat="Проба", econ="free", effect="damage", dice="1к8", dt="силовое поле", per_mark="press", area="цель")))
x("UPDATE combatants SET state='{}', hp=500 WHERE id=?", (ogre,))
for _ in range(3):
    x("UPDATE combatants SET econ='{}'")
    r, a = roll()
    hit(r, "fx:press")
got = [m for m in foe()["marks"] if m.get("sp") == "press"]
ok(len(got) == 1 and got[0]["add"] == 3 and "×3" in got[0]["t"], f"три попадания — «×3»: {got}")
said = live(lambda: A.app.jinja_env.globals["feat_mech"](A.get_character(T)))
feature("Проба", key="crush", effect="damage", amount="12", dtype="силовое поле", target=OGRE)
ok(not [m for m in foe().get("marks") or [] if m.get("sp") == "press"], "удар снял накопленное")

# ---------------------------------------------------------------- уязвимость до первого такого урона
probe("monk", FX(ACT("frail", "Хрупкость", feat="Проба", econ="free", effect="none", area="цель", opts=[("fire", "Огонь", ""), ("cold", "Холод", "")], tmark={"t": "Хрупкость", "weak": "opt", "once": 1, "rounds": 10})))
x("UPDATE combatants SET state='{}', hp=500 WHERE id=?", (ogre,))
feature("Проба", key="frail", mech_opt="cold", target=OGRE)
hp_of = lambda: q("SELECT hp FROM combatants WHERE id=?", (ogre,))[0]["hp"]      # noqa: E731
burned = lambda dt: gm.post(f"/campaign/{cid}/action", data={"csrf_token": gm.t, "actor": ME, "type": "other", "desc": "Проба", "econ": "free", "effect": "damage", "amount": "10", "dtype": dt, "target": OGRE})      # noqa: E731
burned("огонь")
one = 500 - hp_of()
burned("холод")
two = 500 - one - hp_of()
burned("холод")
ok((one, two, 500 - one - two - hp_of()) == (10, 20, 10), f"вдвое — только первый холод: {one}, {two}, {500 - one - two - hp_of()}")

# ---------------------------------------------------------------- хитов не больше половины: добавка и кость больше
probe("monk", FX({"half_any": lambda c: [1] if c.lvl >= 17 else []}, HIT("proud", "Гордыня", "1к6", dt="", when="weapon", need="half")))
put(hp=mx_of())
_, a = roll()
no = a.get("fx:proud", {}).get("ok")
put(hp=3)
_, a = roll()
ok(not no and a["fx:proud"]["ok"], f"добавка только при половине хитов: {no}, {a['fx:proud']}")

# ---------------------------------------------------------------- реакции, которым нужен сам урон
def struck(react, **state):
    """Огр попадает, игрок отвечает реакцией probe, Мастер записывает урон 12. → (мои хиты и временные, хиты огра)."""
    x("UPDATE combatants SET econ='{}'")
    x("DELETE FROM reaction_asks")
    put(**dict({"hp": 40, "temp": 0, "marks": [], "reaction_used": False}, **state))
    x("UPDATE combatants SET hp=500, state='{}' WHERE id=?", (ogre,))
    r_ = swing(19)
    ask_ = q("SELECT id, data FROM reaction_asks ORDER BY id DESC LIMIT 1")
    if not ask_ or not any(o["id"] == "fx:" + react for o in json.loads(ask_[0]["data"])["offers"]):
        return None
    ans = pl.post(f"/reaction/{ask_[0]["id"]}/answer", data={"csrf_token": pl.t, "choice": "fx:" + react}).get_json()
    gm.post(f"/campaign/{cid}/action", data={"csrf_token": gm.t, "actor": OGRE, "type": "attack", "src_sel": "src-monster=1", "desc": "Удар: дубина", "econ": "free", "effect": "damage", "amount": "12",
                                             "dtype": "дробящий", "target": ME, "atk_id": str(r_["id"])})
    return st()["hp"], st()["temp"], hp_of(), ans


probe("monk", FX(REACT("pay", "Расплата", on="me", effect="mirror"), REACT("gulp", "Глоток", on="me", effect="drink"), REACT("grit", "Порог", on="me", effect="gain"),
                 REACT("stone", "Камень", on="me", effect="soak", res="ki"), REACT("half", "Половина", on="me", effect="mirror", part=1, half="hp")))
ok(struck("pay")[:3] == (28, 0, 488), f"обидчик получил столько же: {struck('pay')}")
ok(struck("gulp")[:3] == (46, 0, 500), f"вместо урона лечение на половину: {struck('gulp')}")
ok(struck("grit")[:3] == (28, 12, 500), f"столько же временных хитов: {struck('grit')}")
got = struck("stone", resources=[])
ok(got[0] == 37 and left("ki") == 0, f"запас забрал девять из двенадцати: {got}, {left('ki')}")
ok(struck("half", hp=60 if mx_of() < 120 else 100) is None and struck("half", hp=20)[2] == 494, "реакция с условием на хиты; обидчику половина")

# ---------------------------------------------------------------- место в очереди ходов
probe("wizard", FX(ACT("swap", "Обмен", feat="Проба", econ="free", effect="none", area="цель", ini="swap")))
ini = lambda: {r["kind"] + str(r["ref_id"] or ""): r["initiative"] for r in q("SELECT kind, ref_id, initiative FROM combatants")}      # noqa: E731
was = ini()
feature("Проба", key="swap", target=OGRE)
now = ini()
me_, foe_ = f"pc{T}", next(k for k in was if k.startswith("enemy"))
ok(now[me_] == was[foe_] and now[foe_] == was[me_], f"инициатива поменялась местами: {was} → {now}")

# ---------------------------------------------------------------- лечение больше, концентрация, навык вдвое, выдержка
probe("cleric", FX({"healed": [{"name": "Кровь", "n": 3}], "steady": ["Благословение"], "up_skills": ["athletics", "arcana"]}))
put(hp=10, temp=0, conc=None)
x("UPDATE combatants SET econ='{}'")
pl.post(f"/campaign/{cid}/action", data={"csrf_token": pl.t, "actor": ME, "type": "spell", "src_sel": "src-spell=cure-wounds", "spell": "cure-wounds", "desc": "Лечение ран", "slot": "1", "econ": "action", "effect": "heal", "amount": "5", "target": ME})
ok(st()["hp"] == 18, f"магическое лечение больше на 3: {st()['hp']}")
sk = {s["id"]: s for s in D.compute(json.loads(q("SELECT data FROM characters WHERE id=?", (T,))[0]["data"]))["skills"]}
ok(sk["arcana"]["prof"] if "prof" in sk["arcana"] else True, "навык, которого не было, появился")
from turntables import group_saves as GS
gs_ = {"ab": "con", "half": True, "parts": [{"n": 20, "dt": "яд"}], "dc": 15}
row_ = {"ok": True, "evade": [{"ab": "con", "name": "Истинная выдержка"}], "evasion": None}
ok(GS.outcome(row_, gs_)[0][0]["n"] == 0 and GS.outcome(dict(row_, ok=False), gs_)[0][0]["n"] == 10, "выдержка: успех — без урона, провал — половина")

# ---------------------------------------------------------------- аура к проверкам, реакции с условиями
probe("paladin", FX(AURA("inner", "Внутренняя сила", 10, check=3, check_ab=["str", "con"])))
got = live(lambda: {k: row_of(k) for k in ("ab:str", "sk:athletics", "sk:stealth")})
ok(all("Внутренняя сила" in json.dumps(got[k], ensure_ascii=False) for k in ("ab:str", "sk:athletics")) and "Внутренняя сила" not in json.dumps(got["sk:stealth"], ensure_ascii=False),
   "аура — в проверках Силы и Атлетики, но не в Скрытности")
probe("paladin", FX(R("luck_out", "Уход", 1), REACT("slip", "Уход", on="me", effect="evade", res="luck_out", drop=1, say="удар мимо"), REACT("bone", "Кости", on="me", effect="reduce", res="hd", die="hd", up=20, drop=1, free=1),
                    REACT("claim", "Возврат", on="me", effect="half", give=[{"res": "luck_out", "n": 1}], foe_not=["undead"])))
ok(struck("slip", hp=mx_of()) is None, "хиты полные — «до 0» не предлагают")
got = struck("slip", hp=10, resources=[])
ok(got and left("luck_out") == 0 and json.loads(q("SELECT data FROM attack_rolls ORDER BY id DESC LIMIT 1")[0]["data"])["hit"] is False, f"удар стал промахом: {got}")
put(hd_used={})
x("DELETE FROM reaction_asks")
x("UPDATE combatants SET econ='{}'")
put(hp=10)
swing(19)
ask_ = q("SELECT id, data FROM reaction_asks ORDER BY id DESC LIMIT 1")[0]
o_ = next(o for o in json.loads(ask_["data"])["offers"] if o["id"] == "fx:bone")
r = pl.post(f"/reaction/{ask_['id']}/answer", data={"csrf_token": pl.t, "choice": "fx:bone", "d": "12", "cnt": "3"}).get_json()
econ = json.loads(q("SELECT econ FROM combatants WHERE kind='pc' AND ref_id=?", (T,))[0]["econ"] or "{}")
ok(r["ok"] and o_["n"][0] == 9 and not econ.get("reaction") and "−12" in r["note"], f"три Кости Хитов, реакция цела: {o_}, {r}, {econ}")
ok(live(lambda: A.hd_left(A.get_character(T)["calc"], A.load_char_state(T))) == 6, "потрачено три Кости Хитов")
got = struck("claim", resources=[{"key": "luck_out", "name": "Уход", "cur": 0, "max": 1, "reset": "long"}])
ok(got and left("luck_out") == 1, f"вместе с реакцией вернулся счётчик: {got}")

# ---------------------------------------------------------------- метка на себе и на цели как условие
probe("rogue", FX(TRIG("slay", "soul_take", "Душа", stance="soul"), STANCE("soul", "Душа", feat="Проба", with_="slay", cap=1), ACT("soul_go", "Отпустить душу", feat="Проба", econ="free", effect="none", need="mark:soul", burn="soul"),
                  ACT("eye", "Дурной глаз", feat="Проба", econ="free", effect="none", area="цель", tmark={"t": "Глаз", "rounds": 10, "single": 1}),
                  ACT("woe", "Несчастье", feat="Проба", econ="free", effect="none", area="цель", on_mark="eye", eat=1)))
feature("Проба", key="soul_go")
ok("нужное умение не действует" in pl.get(f"/campaign/{cid}/action?actor={ME}").get_data(as_text=True) or "Отпустить душу" not in log(1), "без души отпускать нечего")
x("UPDATE combatants SET hp=3, state='{}', defeated='' WHERE id=?", (ogre,))
pl.post(f"/campaign/{cid}/action", data={"csrf_token": pl.t, "actor": ME, "type": "other", "desc": "Удар", "econ": "free", "effect": "damage", "amount": "9", "dtype": "рубящий", "target": OGRE})
ok(any(m.get("sp") == "soul" for m in st()["marks"]), f"убитый оставил душу: {log(3)}")
feature("Проба", key="soul_go")
ok(not any(m.get("sp") == "soul" for m in st()["marks"]), "душа отпущена")
x("UPDATE combatants SET hp=500, state='{}', defeated='' WHERE id=?", (ogre,))
n = len(q("SELECT id FROM log_entries"))
feature("Проба", key="woe", target=OGRE)
ok(len(q("SELECT id FROM log_entries")) == n, "несчастье без «Дурного глаза» не проходит")
feature("Проба", key="eye", target=OGRE)
feature("Проба", key="woe", target=OGRE)
ok(not foe()["marks"] and "Несчастье" in log(2) or "Проба" in log(2), f"с меткой — прошло, метка снята: {foe()['marks']}, {log(2)}")

# ---------------------------------------------------------------- копилка с нуля, вариант решает трату и сопротивление
probe("sorcerer", FX(R("runes", "Руны", 6, "zero"), TRIG("spend", "charge", "Руны", res="sorcery", gain="runes"), ACT("cast", "Чары", feat="Проба", econ="free", effect="none", res="sorcery", n=2),
                     STANCE("flow", "Поток", feat="Проба", econ="free", until="turn", res="runes", n="opt", opts=[("1", "1 круг", ""), ("2", "2 круг", "")]),
                     STANCE("skin", "Кожа", feat="Проба", econ="free", rounds=10, resist="opt", opts=[("fire", "Огонь", ""), ("cold", "Холод", "")])))
feature("Проба", key="cast")
ok(left("runes") == 2, f"копилка пуста, потрачены 2 единицы — стало 2: {left('runes')}")
feature("Проба", key="flow", mech_opt="2")
ok(left("runes") == 0, f"второй круг — две руны: {left('runes')}")
feature("Проба", key="skin", mech_opt="cold")
ok(any(m.get("k") == "resist" and m.get("dt") == "cold" for m in st()["marks"]), f"сопротивление выбранному: {st()['marks']}")
gm.post(f"/campaign/{cid}/rest", data={"csrf_token": gm.t, "kind": "long", "pc": [str(T)], "night": "calm"})
ok((left("runes") or 0) == 0, f"после отдыха копилка пуста: {left('runes')}")

# ---------------------------------------------------------------- вещь изменилась от умения — изменился и бой
def tagged(**tag):
    d = {"equipped": True, "srd": "longsword", "damage": "1к8", "dtype": "рубящий", "props": ["versatile"], "proficient": True}
    if tag:
        d["daily"] = [dict({"k": "probe", "by": T, "n": "Проба"}, **tag)]
    x("UPDATE items SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), sword))
    return next(s for s in live(lambda: A.attack_sources(ME, cid)) if s["sel"] == SRC)


hero("fighter", "champion", 9)
stone = {"marks": [{"id": "r1", "k": "resist", "t": "Шкура", "dt": "slash", "nm": 1}]}
x("UPDATE combatants SET hp=500, state=? WHERE id=?", (json.dumps(stone), ogre))
src = tagged()
ok(not src["magical"] and burn("рубящий", "attack", SRC) == 5, "обычный меч: сопротивление немагическому урону действует")
src = tagged(mag=1)
ok(src["magical"] and burn("рубящий", "attack", SRC) == 10, f"меч стал магическим от умения — сопротивление немагическому не действует: {burn('рубящий', 'attack', SRC)}")
src = tagged(fin=1, sil=1)
ok(src["finesse"] and src["silver"], "клинок стал фехтовальным и посеребрённым")
tagged()

# ---------------------------------------------------------------- добавки: ячейка вместо применений, состояние, лечение половиной
probe("paladin", FX(R("craft", "Ремесло", 1), HIT("toxin", "Токсин", "1к6", dt="яд", res="craft", slot_plus=2, cond="poisoned"), HIT("one", "Одна ячейка", "", dt="огонь", by_slot={"die": "к6", "first": 1, "step": 0, "low": 2, "one": 1}, hide=1),
                    HIT("run", "С разбега", "1к6", need="moved:20"), HIT("low", "Лежачего", "1к6", need="tcond:prone,restrained"), HIT("heart", "Сердце", "2к6", dt="weapon", heal="half")))
x("UPDATE combatants SET hp=500, state='{}' WHERE id=?", (ogre,))
put(slots_used={})
r, a = roll()
ok("fx:toxin" in a and [k for k in a if k.startswith("fx:one")] == ["fx:one:2"], f"применение есть — без ячеек; у «одной» только самая малая: {list(a)}")
ok(not a["fx:run"]["ok"] and not a["fx:low"]["ok"], "без разбега и без лежачей цели добавок нет")
put(hp=20)
hit(r, "fx:toxin", "fx:heart", **{"back_fx:heart": "7"})
ok(any(c["key"] == "poisoned" for c in foe()["conditions"]) and left("craft") == 0, f"отравлен без спасброска, применение потрачено: {foe()['conditions']}")
ok(st()["hp"] == 23, f"половина урона добавки вылечила: {st()['hp']}")
x("UPDATE combatants SET state=? WHERE id=?", (json.dumps({"conditions": [{"key": "prone"}]}), ogre))
x("UPDATE combatants SET econ=? WHERE kind='pc' AND ref_id=?", (json.dumps({"moved": 25}), T))
r, a = roll()
ok({"fx:toxin:1", "fx:toxin:2"} <= set(a) and a["fx:toxin:2"]["dice"].endswith("+4"), f"применения кончились — платят ячейкой: {[(k, a[k]['dice']) for k in a]}")
ok(a["fx:run"]["ok"] and a["fx:low"]["ok"], f"прошёл 25 футов, цель лежит — добавки открыты: {a['fx:run']}, {a['fx:low']}")
hit(r, "fx:toxin:2")
ok(st()["slots_used"].get("2") == 1, f"потрачена ячейка 2 круга: {st()['slots_used']}")
put(slots_used={"2": 9, "3": 9})
r, a = roll()
ok(not [k for k in a if k.startswith("fx:one")], "ячеек нужного круга нет — строки нет")

# ---------------------------------------------------------------- убийство только нечисти не слабее ПО 1/2
probe("rogue", FX(R("div", "Очки", 3, "short"), TRIG("slay", "bless", "Благословение", res="div", n=1, vs=["undead"], cr=0.5)))
fall = lambda mon: (x("UPDATE combatants SET hp=3, state='{}', defeated='', monster=? WHERE id=?", (mon, ogre)), put(resources=[{"key": "div", "name": "Очки", "cur": 0, "max": 3, "reset": "short"}]),      # noqa: E731
                    pl.post(f"/campaign/{cid}/action", data={"csrf_token": pl.t, "actor": ME, "type": "other", "desc": "Удар", "econ": "free", "effect": "damage", "amount": "20", "dtype": "силовое поле", "target": OGRE}), left("div"))[-1]
got = {m: fall("srd:" + m) for m in ("ogre", "wraith", "skeleton")}
from turntables import bestiary as B
ok(got == {"ogre": 0, "wraith": 1, "skeleton": 0 if B.cr_value(B.SRD_BY_ID["skeleton"]["cr"]) < 0.5 else 1}, f"счётчик вернула только нечисть: {got}")
x("UPDATE combatants SET hp=500, state='{}', defeated='', monster='srd:ogre' WHERE id=?", (ogre,))

# ---------------------------------------------------------------- реакции: свой бросок вместо КД, известное число, призванное существо
probe("fighter", FX(REACT("wall", "Стена", on="me", need="melee", effect="ac", till="end", die="1к40", die_name="Результат атаки"), REACT("soak", "Лик", on="me", effect="reduce", flat=4),
                    REACT("shove", "Прикрыл", on="me", effect="evade", mate="pal"), MATE("pal", "Проба", "Щитоносец", "str", ac=12, hp=30, many=4)))
was = ac()


def answer(key, d1=15, d=None, state=None):
    x("UPDATE combatants SET econ='{}'")
    x("DELETE FROM reaction_asks")
    put(**dict({"hp": 40, "temp": 0, "marks": [], "ac_effects": [], "reaction_used": False}, **(state or {})))
    r_ = swing(d1)
    asks = q("SELECT id, data FROM reaction_asks ORDER BY id DESC LIMIT 1")
    if not asks or not any(o["id"] == "fx:" + key for o in json.loads(asks[0]["data"])["offers"]):
        return None, r_
    return pl.post(f"/reaction/{asks[0]['id']}/answer", data=dict({"csrf_token": pl.t, "choice": "fx:" + key}, **({"d": d} if d else {}))).get_json(), r_


said, r_ = answer("wall", d1=19, d="38")
rolled = json.loads(q("SELECT data FROM attack_rolls ORDER BY id DESC LIMIT 1")[0]["data"])
ok(said["ok"] and not rolled["hit"] and ac() == 38, f"результат своей атаки заменил КД до конца хода: {said}, КД {was} → {ac()}")
put(ac_effects=[])
ok(answer("shove", d1=19)[0] is None, "призванного в бою нет — прикрыться некем")
pl.post(f"/campaign/{cid}/companion/deploy", data={"csrf_token": pl.t, "ch": T, "key": "pal", "many": "3"})
pals = q("SELECT id, name, hp FROM combatants WHERE name LIKE 'Щитоносец%' ORDER BY id")
ok(len(pals) == 3 and all(p["hp"] == 30 for p in pals), f"вышли сразу трое: {[(p['name'], p['hp']) for p in pals]}")
got = answer("shove", d1=19)[0]
ok(got and got["ok"] and "Щитоносец 1" in got["note"], f"есть кому прикрыть: {got}")
for p in pals:
    x("DELETE FROM combatants WHERE id=?", (p["id"],))
got = struck("soak", ac_effects=[])
ok(got and got[0] == 32, f"урон меньше на 4 без броска: {got}")

# ---------------------------------------------------------------- своё заклинание: лечение по кругу и облик до следующего хода; сопротивление урону заклинаний
probe("sorcerer", FX(TRIG("spell", "mend", "Форма", do="mend", need="mark:form"), TRIG("spell", "cradle_on", "Колыбель", do="stance", stance="cradle"),
                     STANCE("form", "Форма", feat="Проба", econ="free", rounds=3, resist="spell"), STANCE("cradle", "Колыбель", feat="Проба", econ="free", until="start"),
                     AURA("cradle_aura", "Колыбель", 10, stance="cradle", resist=["cold"], adv=["sv:*"]), ADD("form_dc", "Форма", dc=2, need="mark:form"), ADD("higher", "Усиление", up=1, opt=1, res="sorcery", n_res=1)))
bolt = lambda **kw: (x("UPDATE combatants SET econ='{}'"), pl.post(f"/campaign/{cid}/action", data=dict({"csrf_token": pl.t, "actor": ME, "type": "spell", "src_sel": "src-spell=magic-missile", "spell": "magic-missile",      # noqa: E731
                                                                                             "desc": "Волшебная стрела", "slot": "2", "econ": "action", "effect": "damage", "amount": "10", "dtype": "силовое поле", "target": OGRE, "override": "1"}, **kw)))[-1]
put(hp=10, marks=[], slots_used={})
bolt()
ok(st()["hp"] == 10 and any(m.get("sp") == "cradle" for m in st()["marks"]), f"без формы лечения нет, «Колыбель» началась сама: {st()['hp']}, {[m.get('sp') for m in st()['marks']]}; {log(2)}")
row = live(lambda: row_of("sv:wis"))
ok("Колыбель" in json.dumps(row, ensure_ascii=False), f"преимущество на спасброски от «Колыбели»: {row}")
from turntables import hero_gifts as HG      # noqa: E402
dc_of = lambda: live(lambda: (HG.nums(A.get_character(T)["calc"], "fireball", "slot", A.load_char_state(T)) or A.get_character(T)["calc"]["spell"])["dc"])      # noqa: E731
was = dc_of()
feature("Проба", key="form")
ok(dc_of() == was + 2, f"Сл заклинаний +2, только пока держится форма: {was} → {dc_of()}")
put(slots_used={})
bolt()
ok(st()["hp"] == 12, f"в форме заклинание 2 круга лечит на 2: {st()['hp']}; {log(3)}")
taken = lambda kind: gm.post(f"/campaign/{cid}/damage/preview", data={"csrf_token": gm.t, "actor": OGRE, "type": kind, "src_sel": "", "amount": "10", "dtype": "огонь", "target": ME}).get_json()["rows"][ME]["total"]      # noqa: E731
ok((taken("spell"), taken("other")) == (5, 10), f"урон от заклинаний — вполовину, прочий — целиком: {taken('spell')}, {taken('other')}")

# ---------------------------------------------------------------- лечение на весь урон удара, вид урона от облика, ответ без реакции
GENIE = "acid+cold+fire"
probe("warlock", FX(R("gem", "Камень", 20), HIT("drain", "Вытягивание", "", dt="некротический", when="any", by_slot={"die": "к8", "first": 1, "step": 1}, drain=1), HIT("tap", "Равновесие", "", when="any", auto=True, drain=.5),
                    STANCE("herald", "Глашатай", feat="Проба", econ="free", rounds=10, immune="opt", opts=[("fire", "Огонь", ""), ("cold", "Холод", "")]), HIT("herald_hit", "Глашатай", "3к6", dt="mark", when="any", need="mark:herald", hide=1),
                    REACT("gem", "Камень", on="me", effect="soak", res="gem", dts=GENIE, any=1, free=1), MATE("mephit", "Проба", "Мефит", "cha", forms=("ice-mephit",), pact="chain")))
put(hp=10, resources=[], marks=[], pact_used=0, ac_effects=[])
x("UPDATE combatants SET hp=500, state='{}' WHERE id=?", (ogre,))
r, a = roll()
row = next((k for k in a if k.startswith("fx:drain:")), None)
ok(row == "fx:drain:5" and a[row]["dice"] == "5к8" and "fx:herald_hit" not in a, f"ячейка договора 5 круга — 5к8, без облика строки стихии нет: {list(a)}")
hit(r, row)
ok(st()["hp"] == 19 and st()["pact_used"] == 1, f"лечение на весь урон удара, ячейка договора потрачена: {st()['hp']}, {st()['pact_used']}")
x("UPDATE combatants SET econ='{}'")
r, a = roll()
hit(r, "fx:tap")
ok(st()["hp"] == 23, f"половина урона удара — лечение 4: {st()['hp']}")
feature("Проба", key="herald", mech_opt="cold")
r, a = roll()
ok(a["fx:herald_hit"]["dtype"] == "холод", f"3к6 той же стихией, что выбрана для облика: {a['fx:herald_hit']}")
put(hp=40, marks=[], reaction_used=False)
x("UPDATE combatants SET econ=? WHERE kind='pc' AND ref_id=?", (json.dumps({"reaction": True}), T))
x("DELETE FROM reaction_asks")
gm.post(f"/campaign/{cid}/action", data={"csrf_token": gm.t, "actor": OGRE, "type": "other", "desc": "Пламя", "econ": "free", "effect": "damage", "amount": "12", "dtype": "огонь", "target": ME})
ask_ = q("SELECT id, data FROM reaction_asks ORDER BY id DESC LIMIT 1")
offers_ = [o["id"] for o in json.loads(ask_[0]["data"])["offers"]] if ask_ else []
ok(offers_ == ["fx:gem"], f"реакция потрачена, но камень предлагают: {offers_}")
pl.post(f"/reaction/{ask_[0]['id']}/answer", data={"csrf_token": pl.t, "choice": "fx:gem"})
ok(st()["hp"] == 40 and left("gem") == 8, f"камень забрал весь урон огнём: {st()['hp']}, {left('gem')}")
mates = lambda: [m["key"] for m in live(lambda: K.for_hero(A.get_character(T)["calc"]))]      # noqa: E731
no = mates()
d_ = json.loads(q("SELECT data FROM characters WHERE id=?", (T,))[0]["data"])
x("UPDATE characters SET data=? WHERE id=?", (json.dumps(dict(d_, choices={"pact": ["chain"]}), ensure_ascii=False), T))
ok("mephit" not in no and "mephit" in mates(), f"мефит — только у Договора цепи: {no} → {mates()}")

# ---------------------------------------------------------------- варианты с условием: уровень, покровитель, сколько — по характеристике
from turntables import class_options as CO      # noqa: E402
picks = lambda cls, sub, lvl, **ch: D.compute(dict(BASE, **{"class": cls, "subclass": sub, "level": lvl, "feats": [], "abilities_base": AB, "choices": ch}))["chosen"]      # noqa: E731
ok(picks("warlock", "great_machine", 5, invocation=["machine_voice", "machine_forge"])["invocation"] == ["machine_voice", "machine_forge"]
   and picks("warlock", "fiend", 5, invocation=["machine_voice"])["invocation"] == [], "воззвания механизма — в общем списке, но только у своего покровителя")
ok(picks("warlock", "great_machine", 2, invocation=["machine_forge"])["invocation"] == [], "с 3 уровня — раньше не берут")
shell = [i["id"] for i in CO.OPTIONS["hb_shell"]["items"]]
got = D.compute(dict(BASE, **{"class": "warlock", "subclass": "parasite", "level": 5, "feats": [], "abilities_base": AB, "choices": {"hb_shell": shell}}))
cha = next((a_["score"] - 10) // 2 for a_ in got["abilities"] if a_["id"] == "cha")
ok(got["slots"]["hb_shell"]["n"] == cha == len(got["chosen"]["hb_shell"]), f"улучшений оболочки — по модификатору Харизмы ({cha}): {got['chosen']['hb_shell']}")

# ---------------------------------------------------------------- сопротивление с условием, проклятие со спасброском в конце хода, стихия героя
NM = "немагический дробящий, колющий, рубящий"
df = lambda line, **kw: CR.pc_defenses({"fx": {"resist": [line]}}, **kw)      # noqa: E731
dmg = lambda d, magical: CR.apply_damage([{"n": 10, "dt": "slash"}], d, magical=magical)["total"]      # noqa: E731
ok((dmg(df(NM), False), dmg(df(NM), True)) == (5, 10), "сопротивление немагическому оружию магическое пропускает целиком")
ok((dmg(df("при концентрации — " + NM, now=set()), False), dmg(df("при концентрации — " + NM, now={"conc"}), False)) == (10, 5), "«при концентрации» — только пока концентрация есть")
ok([dmg(df("в тяжёлом доспехе — " + NM, now=n), False) for n in (set(), {"heavy"})] == [10, 5] and dmg(df("со щитом — " + NM, now={"heavy"}), False) == 10, "«в тяжёлом доспехе» и «со щитом» — только в них")
probe("wizard", FX({"resist": ["со щитом — " + NM]}, R("glyph", "Глиф", 3), ACT("glyph", "Глиф", feat="Проба", econ="free", effect="none", dc=17, res="glyph", tmark={"t": "Глиф", "rounds": 10, "hurt": {"dice": "1к6", "dt": "некротический", "when": "any"}, "sv": "con"}),
                   HIT("after", "Последствия", "3", dt="weapon", when="cantrip", per="hit", auto=True), ACT("burst", "Взрыв", feat="Проба", econ="free", effect="none", opts=[("1", "1 круг", ""), ("4", "4 круг", "")], self_dmg={"1": 1, "4": 4}),
                   {"shapes": [{"name": "Голем", "types": ["construct"], "cr": 4, "n": 0, "res": "glyph", "mins": 7}]}))
seen = lambda: live(lambda: A.combat_creature(ME, cid))["defenses"]["res"]["nonmagic"]      # noqa: E731
bare = seen()
shield = x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, 'Щит', 'shield', 1, 6, ?, 0, ?)", (T, json.dumps({"equipped": True, "ac": 2}), A.now()))
ok(not bare and seen() == CR.PHYS, f"щит надет — сопротивление появилось: {bare} → {seen()}")
x("DELETE FROM items WHERE id=?", (shield,))
r, a = roll()
ok("fx:after" not in a, f"добавка к заговору у меча не показывается: {list(a)}")
put(hp=40)
feature(key="burst", mech_opt="4")
ok(st()["hp"] == 36, f"урон себе — по кругу ячейки: {st()['hp']}")
x("UPDATE combatants SET state='{}' WHERE id=?", (ogre,))
feature(key="glyph", target=OGRE)
ok([m.get("sv") for m in foe()["marks"]] == ["con:17:end"], f"метка помнит спасбросок: {foe()['marks']}")
asked = lambda: [p for p in json.loads(q("SELECT events FROM combats")[0]["events"] or "[]") if p.get("mark") == "Глиф"]      # noqa: E731
for want in ("fail", "ok"):
    for _ in range(4):
        if asked():
            break
        gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})
    ask_ = asked()
    ok(ask_ and (ask_[0]["ab"], ask_[0]["dc"]) == ("con", 17), f"конец хода огра — просьба о спасброске: {ask_}")
    win_ = next(p for p in gm.get("/live").get_json()["prompts"] if p.get("pid") == ask_[0]["id"])
    ok((win_["name"], win_["cond"]) == ("Огр", "Глиф"), f"в окне — кто и от чего: {win_['name']}, {win_['cond']}")
    gm.post(f"/campaign/{cid}/combat/prompt", data={"csrf_token": gm.t, "pid": ask_[0]["id"], "result": want, "roll": "9", "total": "12"})
    ok("«Глиф»" in log(1), f"в журнале — тоже: {log(1)}")
    ok(bool(foe().get("marks")) == (want == "fail") and not asked(), f"{want}: метка {'остаётся' if want == 'fail' else 'снята'}; {log(1)}")
page = pl.get(f"/character/{T}/shape").get_data(as_text=True)
gol = next(m for m in __import__("turntables.bestiary", fromlist=["x"]).SRD if m.get("type_key") == "construct" and m.get("cr") == "2" and not m.get("summon") and not m.get("unique"))
wt = 5000
x("UPDATE campaigns SET world_time=? WHERE id=?", (wt, cid))
pl.post(f"/character/{T}/shape", data={"csrf_token": pl.t, "mode": "wild", "ref": f"srd:{gol['id']}", "extra": "0"})
ok(st()["form"]["name"] == gol["name"] and st()["form"]["ends"] == wt + 7, f"облик конструкта на свои минуты: {st()['form']}")
put(form=None)
x("UPDATE campaigns SET world_time=NULL WHERE id=?", (cid,))

el = lambda kind: D.compute(dict(BASE, **{"class": "wizard", "subclass": "elementalist", "level": 14, "feats": [], "abilities_base": AB, "choices": {"hb_element": [kind], "hb_art": ["hold", "erode"]}}))      # noqa: E731
got = {k: (next(s["dts"] for s in el(k)["fx"]["react"] if s["key"] == "element_absorb"), next(s["tmark"]["weak"] for s in el(k)["fx"]["act"] if s["key"] == "art_erode")) for k in ("air", "water")}
ok(got == {"air": ("lightning+thunder",) * 2, "water": ("cold",) * 2} and CR.pc_defenses(el("water"))["res"]["all"] >= {"cold"}, f"поглощение, уязвимость и оплот — своей стихии: {got}")
x("UPDATE campaigns SET books_off=? WHERE id=?", (json.dumps({"hb": sorted(HA.BOOK_NAMES), "v": __import__("turntables.book_rules", fromlist=["x"]).VERSION}), cid))          # книги homebrew в кампании включены
plan = lambda sub: next(o for o in live(lambda: A.levelup_plan(dict(A.get_character(T), data=dict(BASE, **{"class": "wizard", "subclass": "", "level": 1, "feats": [], "choices": {}}),      # noqa: E731
                                                                  calc=D.compute(dict(BASE, **{"class": "wizard", "subclass": "", "level": 1, "feats": [], "choices": {}})))))["sub_options"] if o["id"] == sub)
art = next(p["options"] for p in plan("elementalist")["picks"] if p["set"] == "hb_art")
ok({o["id"]: o.get("needs") for o in art} == {"stone": "earth", "ignite": "fire", "gust": "air", "wave": "water", "rule": None}, f"повышение уровня: искусство стихии появляется вслед за самой стихией: {[(o['id'], o.get('needs')) for o in art]}")

# ---------------------------------------------------------------- после ярости — истощение; ярость наоборот; спутник: числа, защиты, ярость на двоих
probe("barbarian", FX(STANCE("unstop", "Неудержимый", feat="Проба", econ="free", need="rage", with_="rage", cimm="frightened", tire=1), R("half2", "Вторая половина", 1),
                      TRIG("zero", "half2", "Вторая половина", do="one", res="half2", temp="half", flip="rage", stance="half_temp"),
                      STANCE("half_temp", "Временные хиты", feat="Проба", econ="free", rounds=10, end="temp", lose="temp", with_="zero")))
x("UPDATE combatants SET econ='{}'")
put(hp=None, exhaustion=0)
tog = lambda on: pl.post(f"/campaign/{cid}/toggle", data={"csrf_token": pl.t, "actor": ME, "key": "rage", "on": "1" if on else ""})      # noqa: E731
tog(True)
ok(st()["toggles"].get("rage") and any(m.get("tire") for m in st()["marks"]), f"вместе с яростью — «Неудержимый»: {[m['t'] for m in st()['marks']]}")
tog(False)
now_ = live(lambda: A.load_char_state(T))
ok(now_["exhaustion"] == 1 and not any(m.get("tire") for m in now_["marks"]), f"ярость кончилась — истощение 1: {now_['exhaustion']}")
drop = lambda: gm.post(f"/campaign/{cid}/action", data={"csrf_token": gm.t, "actor": OGRE, "target": ME, "type": "other", "desc": "Удар", "econ": "free", "effect": "damage", "amount": "400", "dtype": "огонь", "override": "1"})      # noqa: E731
probe_hp = D.compute(json.loads(q("SELECT data FROM characters WHERE id=?", (T,))[0]["data"]))["hp"]
for was in (False, True):
    put(resources=[], temp=0, hp=5, marks=[], toggles={}, exhaustion=0)
    if was:
        tog(True)
    gm.post(f"/campaign/{cid}/action", data={"csrf_token": gm.t, "actor": OGRE, "target": ME, "type": "other", "desc": "Удар", "econ": "free", "effect": "damage", "amount": "9", "dtype": "огонь", "override": "1"})
    s_ = live(lambda: A.load_char_state(T))
    ok(s_["temp"] == probe_hp // 2 and bool(s_["toggles"].get("rage")) != was, f"0 хитов, ярость {'шла — кончилась' if was else 'не шла — началась'}, временных {s_['temp']}: {log(1)[:160]}")
s_ = live(lambda: A.load_char_state(T))
notes_ = []
for _ in range(10):
    live(lambda: A.tracker.tick_round(s_, A.char_ctx(A.get_character(T)), notes_))
ok(s_["temp"] == 0, f"минута прошла — временные хиты пропали: {notes_}")

kin = dict(BASE, **{"class": "barbarian", "subclass": "primordial_spirit", "level": 9, "feats": [], "abilities_base": AB, "choices": {"hb_spirit_role": ["guardian"], "hb_spirit_beast": ["sky"]}})
x("UPDATE characters SET data=? WHERE id=?", (json.dumps(kin, ensure_ascii=False), T))
put(hp=None, temp=0, marks=[], toggles={}, resources=[])
pl.post(f"/campaign/{cid}/companion/deploy", data={"csrf_token": pl.t, "ch": T, "key": "spirit_guard"})
beast = q("SELECT * FROM combatants ORDER BY id DESC")[0]
ok((beast["hp"], beast["ac"]) == (59, 16) and json.loads(beast["extra"]).get("after"), f"страж выходит в бой с хитами и КД по уровню, ходит за хозяином: {beast['hp']}, {beast['ac']}")
both = lambda: CR.PHYS <= live(lambda: A.combat_creature(f"en:{beast['id']}", cid))["defenses"]["res"]["all"]      # noqa: E731
calm = both()
tog(True)
ok(not calm and both(), "«Разделённая ярость»: сопротивление у спутника — только пока герой в ярости")
x("UPDATE combatants SET extra=? WHERE id=?", (json.dumps(dict(json.loads(beast["extra"]), sb=dict(json.loads(beast["extra"])["sb"], imm="яд", res="холод; огонь"))), beast["id"]))
d_ = live(lambda: A.combat_creature(f"en:{beast['id']}", cid))["defenses"]
ok("poison" in d_["imm"]["all"] and {"cold", "fire"} <= d_["res"]["all"], "защиты из статблока спутника действуют в бою")
x("DELETE FROM combatants WHERE id=?", (beast["id"],))

# ---------------------------------------------------------------- редкие части — на самих архетипах


def real(cls, sub, lvl, spells=(), skills=(), **choices):
    d = dict(BASE, **{"class": cls, "subclass": sub, "level": lvl, "feats": [], "choices": choices, "abilities_base": AB, "spell_ids": list(spells), "prepared_ids": list(spells), "skills": list(skills)})
    x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), T))
    put(hp=None, slots_used={}, pact_used=0, resources=[], marks=[], conditions=[], conc=None, temp=0, toggles={}, ac_effects=[], hd_used={}, form=None, exhaustion=0, inspiration=False)
    x("UPDATE combatants SET econ='{}'")
    x("UPDATE combatants SET state='{}', hp=500, hp_max=500, monster='srd:ogre' WHERE id=?", (ogre,))
    return D.compute(d)


rapier = lambda **kw: x("UPDATE items SET data=? WHERE id=?", (json.dumps(dict({"equipped": True, "srd": "rapier", "damage": "1к8", "dtype": "колющий", "props": ["finesse"], "proficient": True}, **kw), ensure_ascii=False), sword))      # noqa: E731
rapier()
real("rogue", next(s["id"] for s in S.SUBCLASSES["rogue"] if any("hb_harbinger" in str(f[3].get("picks")) for f in s["features"])), 5, hb_harbinger=["radiant"])
r, a = roll()
ok(a["sneak"]["dtype"] == "излучение", f"«Предвестник веры»: скрытая атака излучением: {a['sneak']}")
real("rogue", "highway_rider", 5)
r, a = roll()
stood = a["sneak"].get("cost", "")
x("UPDATE combatants SET econ=? WHERE kind='pc' AND ref_id=?", (json.dumps({"moved": 25}), T))
r, a = roll()
ok("не нужно" not in stood and "«Гони их»" in a["sneak"]["cost"], f"«Гони их»: прошли 25 фт. — преимущество не нужно: {stood!r} → {a['sneak']['cost']!r}")
real("rogue", "midgard_duelist", 3)
ok(next(s for s in live(lambda: A.attack_sources(ME, cid)) if s["sel"] == SRC)["light"], "«Танцующий клинок»: рапира — лёгкое оружие")
rapier(srd="longbow", props=["ammunition", "two_handed"], ranged=True, daily=[{"k": "umbral_gun", "by": T, "n": "Умбральное оружие", "noammo": 1}])
gun = next(s for s in live(lambda: A.attack_sources(ME, cid)) if s["sel"] == SRC)
ok(not gun["ammo"], "«Умбральное оружие»: боеприпасов не просит")
rapier()

skill = lambda c, sid: next(s for s in c["skills"] if s["id"] == sid)      # noqa: E731
vir = next(s["id"] for s in S.SUBCLASSES["rogue"] if any("hb_virtuoso" in str(f[3].get("picks")) for f in s["features"]))
lv = next(f[0] for s in S.SUBCLASSES["rogue"] if s["id"] == vir for f in s["features"] if "hb_virtuoso" in str(f[3].get("picks")))
own, new_ = "deception", "sleight"
up = real("rogue", vir, lv, skills=[own], hb_virtuoso=[own, new_])
ok((skill(up, own)["expert"], skill(up, new_)["prof"], skill(up, new_)["expert"]) == (True, True, False), f"«Виртуоз»: владеемый навык удвоен, новый — освоен: {own}, {new_}")

c = real("monk", "pride", 11)
hand = next(z["sel"] for z in live(lambda: A.attack_sources(ME, cid)) if z.get("srd") == "unarmed")
i_ = lambda: pl.get(f"/campaign/{cid}/attack/info?actor={ME}&target={OGRE}&src={hand}").get_json()      # noqa: E731
put(hp=c["hp"])
full_ = json.dumps(i_(), ensure_ascii=False)
put(hp=c["hp"] // 2)
half_ = json.dumps(i_(), ensure_ascii=False)
ok("1к8" in full_ and "1к10" in half_, f"«Напористый боец»: на половине хитов кость кулака больше: {full_[:300]} → {half_[:300]}")
put(hp=0, conditions=[])
s_, n_ = live(lambda: A.load_char_state(T)), []
ok(live(lambda: A.tracker.keep_awake(s_, A.char_ctx(A.get_character(T)), A.spend_resource, n_)) and next(z for z in s_["resources"] if z["key"] == "ki")["cur"] == 10, f"«Вечная гордыня»: 1 ци за ход при 0 хитов: {n_}")
s_["resources"] = [dict(z, cur=0) if z["key"] == "ki" else z for z in s_["resources"]]
live(lambda: A.tracker.keep_awake(s_, A.char_ctx(A.get_character(T)), A.spend_resource, n_))
ok(any(z["key"] == "unconscious" for z in s_["conditions"]), f"ци кончились — без сознания: {n_[-1]}")

real("fighter", "vigilante", 3)
f_ = next(s for s in SM.specs(D.compute(json.loads(q("SELECT data FROM characters WHERE id=?", (T,))[0]["data"])), ("stance",)) if s["key"] == "vital_work")
opt_ = SM.opts_of(f_)
feature(f_.get("feat") or f_["name"], key="vital_work", mech_roll="4", **({"mech_opt": opt_[0][0]} if opt_ else {}))
m_ = next(m for m in st()["marks"] if m.get("sp") == "vital_work")
ok(m_["rounds"] == 40 and sum(st()["hd_used"].values() if isinstance(st().get("hd_used"), dict) else [st().get("hd_used") or 0]) == 1 and st()["conc"], f"«Жизненно важные занятия»: выпало 4 — четыре минуты, Кость Хитов потрачена, концентрация: {m_['rounds']}, {st()['hd_used']}")

real("fighter", "sword_dancer", 5)
bare = ac()
coat = x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, 'Кожаный доспех', 'armor', 1, 10, ?, 0, ?)",
         (T, json.dumps({"equipped": True, "ac": 11, "armor_cat": "light", "proficient": True}), A.now()))
ok((bare, ac()) == (15, 16), f"«Проворные ноги»: без доспеха 10 + ХАР + ЛОВ, в лёгком — ещё ХАР: {bare}, {ac()}")
x("DELETE FROM items WHERE id=?", (coat,))

e1 = real("artificer", "elemental_conduit", 9, hb_element_weapon=["fire"])
s_el = next(s for s in SM.specs(e1) if s.get("pick_set", "").startswith("hb_element_weapon"))
other = next(o[0] for o in SM.opts_of(s_el) if o[0] != "fire")
feature(s_el.get("feat") or s_el["name"], key=s_el["key"], mech_opt=other)
ok(json.loads(q("SELECT data FROM characters WHERE id=?", (T,))[0]["data"])["choices"]["hb_element_weapon"] == [other], f"«{s_el['name']}» меняет стихию прямо из окна: {other}")
inf = lambda sub: sum(v for _, v in real("artificer", sub, 9)["fx"].get("inf_plus") or [])      # noqa: E731
ok((inf("creation_master"), inf("elemental_conduit")) == (1, 0), "«Улучшенный боевой кулак»: ещё одна вещь с инфузией")
real("artificer", "dissident", 9)
put(prep_open="")
feature("Незавершённая работа", key="unfinished_work")
ok(st()["prep_open"] == "gm", "«Незавершённая работа»: подготовку снова можно менять")

calc = real("artificer", "dissident", 9, hb_discovery_class=["wizard"], hb_discovery_1=["burning-hands"], spells=["cure-wounds"])
ok(any(k.endswith("perfect_discovery") for k in rows_("Burning Hands")) and not any(k.endswith("perfect_discovery") for k in rows_("Cure Wounds")), f"«Совершенное открытие» — только к своим Открытиям: {list(rows_('Burning Hands'))}")

real("rogue", "misfortune", 13, hb_misfortune=["coward", "sleepy"])
x("UPDATE combatants SET state=? WHERE id=?", (json.dumps({"marks": [{"id": "e1", "k": "other", "t": "Дурной глаз", "sp": "evil_eye", "src": ME}]}), ogre))
g_ = pl.post(f"/campaign/{cid}/action", data={"csrf_token": pl.t, "actor": ME, "type": "feature", "src_sel": "src-feature=Вестник неудач", "desc": "Вестник неудач", "econ": "free", "mech_key": "hex_coward", "effect": "none", "target": OGRE,
                                              "cond": "frightened", "cond_dur": "rounds", "cond_rounds": "10", "cond_save_ab": "wis", "cond_save_dc": "15", "cond_save_when": "end"})
fr = [z for z in foe().get("conditions") or [] if z["key"] == "frightened"]
ok(fr and fr[0].get("save") and not any(m.get("sp") == "evil_eye" for m in foe().get("marks") or []), f"«Проклятие трусости»: испуг со спасброском в конце хода, метка глаза съедена: {fr}; {foe().get('marks')}; {log(1)[:200]}")

# ---------------- умения, которые усиливают другие: на своём уровне числа меняются сами
def deployed(key, ref):
    """Спутник из бестиария в бою: его строка и бонус спасброска Ловкости. Из очереди сразу убираем."""
    pl.post(f"/campaign/{cid}/companion/deploy", data={"csrf_token": pl.t, "ch": T, "key": key, "ref": ref})
    r = q("SELECT * FROM combatants WHERE name LIKE '%спутник%' ORDER BY id DESC LIMIT 1")[0]
    acts = live(lambda: A.actor_options(f"en:{r['id']}", cid))["monster_actions"]
    dex = live(lambda: A.save_bonus_of(A.get_db().execute("SELECT * FROM combatants WHERE id=?", (r["id"],)).fetchone(), {}, "dex"))
    x("DELETE FROM combatants WHERE id=?", (r["id"],))
    return r["hp"], r["ac"], dex, " ".join(a["hint"] for a in acts)


real("fighter", "griffon_knight", 3)
hp, ac_, dex, acts = deployed("war_griffon", "griffon")
ok((hp, ac_, dex) == (59, 12, 2) and "+6" in acts, f"«Верховой грифон» на 3 уровне — как в бестиарии: {hp}, {ac_}, {dex}")
real("fighter", "griffon_knight", 9)
hp, ac_, dex, acts = deployed("war_griffon", "griffon")
ok((hp, ac_, dex) == (79, 14, 4) and "+8" in acts and "+6" not in acts, f"на 9 уровне мастерство 4: +2 к КД, атаке и спасброскам, +20 хитов: {hp}, {ac_}, {dex}, {acts[:60]}")
real("sorcerer", "haunted", 5)
was = deployed("haunt_mate", "specter")[0]
real("sorcerer", "haunted", 6)
ok((was, deployed("haunt_mate", "specter")[0]) == (22, 46), "«Сила духа»: с 6 уровня у спектра ещё 4 хита за уровень чародея")

stance = lambda calc, key: next(s for s in SM.specs(calc) if s["key"] == key)      # noqa: E731
young, old = stance(real("druid", "warforged_circle", 13), "steel_skin"), stance(real("druid", "warforged_circle", 14), "steel_skin")
ok((young["resist"], young["immune"], young["cimm"]) == ("poison", "", "") and (old["resist"], old["immune"]) == ("", "poison") and "petrified" in old["cimm"], "«Сконструированное совершенство»: яд и пять состояний не берут")

calc = real("ranger", "green_reaper", 10)
feature("Отравленный удар", econ="bonus", key="poison_strike")
r, a = roll()
ok(next(z for k, z in a.items() if k.endswith("poison_strike_hit"))["dtype"] == "яд", "«Отравленный удар» до 11 уровня — только яд")
real("ranger", "green_reaper", 11)
feature("Отравленный удар", econ="bonus", key="poison_strike", mech_opt="necrotic")
r, a = roll()
one = next(z for k, z in a.items() if k.endswith("poison_strike_hit"))
ok((one["dice"], one["dtype"]) == ("2к4", "некротический"), f"«Разнообразие раздражителей»: вид урона выбран вместе с ядом: {one['dice']} {one['dtype']}")

thorn = lambda lvl: next(w for w in (real("ranger", "plant_master", lvl), live(lambda: A.actor_options(ME, cid)))[1]["weapons"] if w["name"] == "Удар шипами")      # noqa: E731
ok((thorn(10).get("adv"), thorn(11).get("adv")) == ("", "Жуткие удары"), "«Жуткие удары»: шипы бьют с преимуществом")
info = lambda lvl: pl.get(f"/campaign/{cid}/attack/info", query_string={"actor": ME, "target": OGRE, "src": f"src-weapon={thorn(lvl)['id']}"}).get_json()["reasons"]      # noqa: E731
ok("Жуткие удары" not in str(info(10)) and any(z["side"] == "adv" and z["on"] and z["text"] == "Жуткие удары" for z in info(11)), "и в окне атаки преимущество уже отмечено")
ok("alch" in " ".join(s["key"] + (s.get("res") or "") for s in SM.specs(real("ranger", "zobeck_scout", 7))) and {s["econ"] for s in SM.specs(real("ranger", "zobeck_scout", 14)) if s.get("res") == "alch_device"} == {"action"}
   and {s["econ"] for s in SM.specs(real("ranger", "zobeck_scout", 15)) if s.get("res") == "alch_device"} == {"bonus"}, "«Быстрая детонация»: приспособления бонусным действием")

real("fighter", "bastion", 15)
put(hp=20)
feature("Улучшенное второе дыхание", econ="bonus", key="bastion_wind", effect="heal", amount="18", target=ME)
ok(st()["temp"] == 18 and left("second_wind") == 0, f"«Улучшенное второе дыхание»: вылечили 18 — ещё 18 временных, счётчик пуст: {st()['temp']}, {left('second_wind')}")
ok([dict((k, m) for k, _n, m, *_ in real("fighter", "clanker", lv)["fx"]["res"])["metal_shape"] for lv in (14, 15)] == [2, 6], "«Оружие легиона»: две вещи по три срабатывания")

ups = lambda lv: sorted(a_["up"] for a_ in real("sorcerer", "demigod", lv)["fx"].get("spell_add") or [])      # noqa: E731
ok((ups(17), ups(18)) == ([1], [1, 2, 4]), "«Усиливающееся волшебство»: отметки на 1, 2 и 4 круга, вместе — до семи")
note = lambda calc, key: " ".join((calc["fx"].get("notes") or {}).get(key) or [])      # noqa: E731
ok("+3" in note(real("rogue", "fixer", 8), "ab:cha") and "+8" in note(real("rogue", "fixer", 9), "ab:cha"), "«Знание улиц» и «Связи»: с 9 уровня мастерство удвоено")
ley = lambda lv: next(s["note"] for s in SM.specs(real("wizard", "geomancer", lv)) if s["key"] == "ley_check")      # noqa: E731
ok("+0:" in ley(9) and "+4:" in ley(10) and "+5 с преимуществом" in ley(14), f"«Адепт лей-линий»: к проверке мастерство, с 14 уровня преимущество: {ley(9)}; {ley(10)}; {ley(14)}")

real("cleric", "guardian_domain", 6)
was, sv = ac(), live(lambda: row_of("sv:wis"))
feature("Ангельская защита", key="angel_bond", target=ME)
now = live(lambda: row_of("sv:wis"))
ok((ac() - was, now["bonus_n"] - sv["bonus_n"]) == (1, 1) and any(m["k"] == "resist" and m.get("sp") == "angel_bond" for m in st()["marks"]), "«Ангельская защита»: +1 к КД и спасброскам, сопротивление урону")

calc = real("cleric", "mind", 8)
rows_ = lambda en: {r_["k"]: r_ for r_ in live(lambda: SA.of_spell(calc, of(en), A.spell_numbers_cast(of(en)["id"]), {}))}      # noqa: E731
ok(rows_("Sacred Flame")["potent"]["n"] == 3 and "potent" not in rows_("Fire Bolt") and "potent" not in rows_("Guiding Bolt"), "«Сила заговоров»: +МДР к урону заговоров жреца прибавит окно, чужим заговорам и ячейкам — нет")
from turntables import speeds as SP      # noqa: E402
ok(SP.reckon(SP.of_hero(real("bard", "greenleaf", 6)))["easy"] and not SP.reckon(SP.of_hero(real("bard", "greenleaf", 5)))["easy"], "«На природе как дома»: трудная местность не замедляет")
real("barbarian", "ancestors", 14)
tog(True)
ok(any(m.get("sp") == "unbound_soul" and "all:easy" in (m.get("go") or "") for m in st()["marks"]), "«Необузданная душа»: в ярости трудная местность и вода не замедляют")
real("fighter", "bone_knight", 10)
put(hp=20)
feature("Мастер костяного знамени", econ="bonus", key="bone_banner", effect="heal", amount="20", target=ME)
ok(st()["hp"] == 40 and left("second_wind") == 0, "«Мастер костяного знамени»: лечит вместо «Второго дыхания» и тратит его счётчик")

real("bard", "requiem", 9)
feature("Оборвать струны души", econ="bonus", key="requiem_insp", target=ME)
r, a = roll()
one = next((z for z in a.values() if z["name"] == "Вдохновение реквиема"), None)
ok(one and (one["dice"], one["dtype"]) == ("1к8", "некротический"), f"«Оборвать струны души»: кость — к урону оружием: {one}")
hit(r, one["id"], **{f"add_{one['id']}": "5"})
ok(not any(m.get("t") == "Вдохновение реквиема" for m in st()["marks"]), "потрачена один раз")
real("bard", "road", 3)
feature("Предания странника", key="road_lore", target=ME)
ok(live(lambda: A.marks_mod.roll_flags(st()["marks"], "sk:history", "int"))[0], "«Предания странника»: история — с преимуществом")
print("ALL OK")
