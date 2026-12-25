"""Подготовленное заклинание («Подготовка») после «Сработало»: второй ячейки не просит, урон и лечение — по кругу потраченной.
«Сработало» оставляет метку fired (turntables/common_actions.py, ready_fire), окно «Действие» её узнаёт и снимает, когда запишет."""
import json
import re

from common import *
import seed
from turntables import dnd_data as D, marks as M

gm, pl = seed.gm, client("pl", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
T = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
ME, ACT = f"pc:{T}", f"/campaign/{cid}/action"
BASE = json.loads(q("SELECT data FROM characters WHERE id=?", (T,))[0]["data"])
AB = {"str": 10, "dex": 14, "con": 14, "int": 18, "wis": 16, "cha": 18}
of = lambda en: next(s for s in D.SPELLS if s["en"].lower() == en.lower())      # noqa: E731


def state(**kw):
    with A.app.test_request_context():
        st = A.load_char_state(T)
        if kw:
            st.update(kw)
            A.save_char_state(T, st)
            A.get_db().commit()
    return st


def hero(cls, sub, lvl, *spells, race="human", **kw):
    ids = [of(n)["id"] for n in spells]
    x("UPDATE characters SET data=? WHERE id=?", (json.dumps(dict(BASE, **{"class": cls, "subclass": sub, "level": lvl, "race": race, "subrace": "", "feats": [], "choices": {}, "abilities_base": AB,
                                                                         "own_nums": {}, "spell_ids": ids, "prepared_ids": ids, **kw}), ensure_ascii=False), T))
    state(conc=None, slots_used={}, resources={}, marks=[], hp=60, temp=0)


gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [T], "enemies": json.dumps([{"enemy_pick": "Огр", "enemy_count": "2", "hp_mode": "std"}])})
o1 = "en:%d" % q("SELECT id FROM combatants WHERE kind='enemy' ORDER BY id")[0]["id"]
x("UPDATE combatants SET hp=200, hp_max=200 WHERE kind='enemy'")
hp = lambda: q("SELECT hp FROM combatants WHERE id=?", (o1[3:],))[0]["hp"]      # noqa: E731


def cast(en, targets=(), **kw):
    """Как шлёт окно: cast_way — выбранный способ; повтор — без ячейки и без отметки «Концентрация»."""
    sp = of(en)
    return pl.post(ACT, data=dict({"csrf_token": pl.t, "actor": ME, "type": "spell", "econ": "free", "src_sel": f"src-spell={sp['id']}", "desc": sp["name"], "effect": "none", "cast_way": "slot",
                                   "target": list(targets), "man": "hit"}, **kw))


def first(en, slot, **kw):
    cast(en, slot=slot, conc="1", conc_spell=of(en)["name"], conc_rounds="10", **kw)


NEXT = lambda: gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})      # noqa: E731
last = lambda n=1: " | ".join(r["text"] for r in q("SELECT text FROM log_entries ORDER BY id DESC LIMIT ?", (n,)))      # noqa: E731
mark = lambda k: next((m for m in state()["marks"] if m["k"] == k), None)      # noqa: E731
base = lambda en: pl.get(f"/campaign/{cid}/attack/info?actor={ME}&target={o1}&src=src-spell={of(en)['id']}&slot=&way=slot").get_json()["nums"]["base"]      # noqa: E731


def my_turn():
    x("UPDATE combatants SET econ='{}'")
    me = q("SELECT id FROM combatants WHERE kind='pc' AND ref_id=?", (T,))[0]["id"]
    for _ in range(5):
        if turn() == me:
            return
        NEXT()
    raise SystemExit("ход героя не наступил")


def turn():
    with A.app.test_request_context():
        cb = q("SELECT id, turn FROM combats WHERE campaign_id=?", (cid,))[0]
        return A.combat_order(cb["id"])[cb["turn"]]["id"]


def ready(en, slot=""):
    pl.post(ACT, data={"csrf_token": pl.t, "actor": ME, "type": "common", "common": "ready", "econ": "free", "ready_when": "дверь откроется", "ready_what": "", "ready_spell": of(en)["id"], "ready_slot": slot})


def fire(who=pl):
    return who.post(f"/campaign/{cid}/ready/fire", data={"csrf_token": who.t, "who": ME, "mark": mark("ready")["id"]}, headers={"X-Requested-With": "fetch"}).get_json()


def seen(url):
    """Что окно знает о сработавшем заклинании: (круг, номер метки) или None."""
    h = pl.get(url).get_data(as_text=True)
    got, hid = re.search(r"fired: (\{.*?\}|null)", h)[1], re.search(r'name="fired" id="fired" value="(\w+)" disabled', h)
    return None if got == "null" else (json.loads(got)["lv"], hid[1])


# ---------------------------------------------------------------- «Огненный шар» 5 кругом
hero("wizard", "evocation", 9, "Fireball", "Fire Bolt", "Witch Bolt", "Chromatic Orb")
my_turn()
ready("Fireball", "5")
ok(state()["slots_used"] == {"5": 1} and mark("ready")["lv"] == 5, "подготовили: ячейка 5 круга ушла сразу")
NEXT()
go = fire()["go"]
f = mark("fired")
ok(state()["conc"] is None and mark("ready") is None and (f["sid"], f["lv"]) == ("fireball", 5) and "сработало подготовленное заклинание «Огненный шар», реакцией" in last(), f"сработало: концентрация снята, осталось записать: {last()}")
ok("src-spell%3Dfireball" in go and "econ=reaction" in go and seen(go) == (5, f["id"]), f"игроку сразу открывается окно, круг известен: {go}")
h = pl.get(f"/campaign/{cid}/combat").get_data(as_text=True)
ok(">Записать</a>" in h and ">Сработало</button>" not in h, "окно закрыли — на метке ссылка «Записать»")
was = hp()
cast("Fireball", [o1], effect="damage", amount="30", dtype="огонь", econ="reaction")
ok(hp() == was and mark("fired"), "обычное накладывание без ячейки не проходит и чужую оплату не берёт")
cast("Fireball", [o1], effect="damage", amount="30", dtype="огонь", econ="reaction", fired=f["id"])
ok((was - hp(), state()["slots_used"], mark("fired")) == (30, {"5": 1}, None), f"записалось: урон 30, ячейка одна, метка снята: {was - hp()}, {state()['slots_used']}")
cast("Fireball", [o1], effect="damage", amount="30", dtype="огонь", fired=f["id"])
ok(was - hp() == 30, "второй раз той же ячейкой — нет")
cast("Fireball", [o1], effect="damage", amount="30", dtype="огонь", slot="3")
ok(was - hp() == 60 and state()["slots_used"] == {"5": 1, "3": 1}, "со своей ячейкой — как обычно")

# ---------------------------------------------------------------- свой ход: подготовленное не путается с новым
my_turn(); ready("Fireball", "4"); NEXT(); fire()
own = f"{ACT}?actor={ME}&ty=spell"
ok(bool(seen(own)), "чужой ход: окно узнаёт сработавшее и без ссылки")
my_turn()
ok(seen(own) is None and seen(own + "&paid=1"), "свой ход: новый «Огненный шар» просит ячейку, по ссылке — записывает сработавший")
NEXT()
ok(mark("fired") is None and "заклинание «Огненный шар» сработало, но что вышло — не записано" in last(4), f"не записали до конца хода — метка ушла, в логе сказано: {last(4)}")

# ---------------------------------------------------------------- бросок атаки, заговор, концентрация
my_turn(); ready("Chromatic Orb", "3"); NEXT(); fire()
ok(base("Chromatic Orb") == "5к8", f"«Цветной шарик» 3 кругом: {base('Chromatic Orb')}")
my_turn(); ready("Fire Bolt"); NEXT(); go = fire()["go"]
ok(seen(go)[0] == 0 and mark("fired")["sid"] == "fire-bolt", "заговор: ячейки не было, окно открывается")
hero("wizard", "evocation", 9, "Witch Bolt")
my_turn(); ready("Witch Bolt", "3")
ok(state()["conc"]["rounds"] is None, "пока не сработало, срок не идёт")
NEXT(); go = fire()["go"]
c = state()["conc"]
ok((c["rounds"], c["of"], c["lvl"], seen(go)[0], base("Witch Bolt")) == (10, 10, 3, 3, "3к12"), f"«Ведьмин снаряд» 3 кругом: первый урон 3к12, минута пошла: {c}")
was = hp()
cast("Witch Bolt", [o1], effect="damage", amount="20", dtype="электричество", econ="reaction", fired=mark("fired")["id"])
ok((was - hp(), mark("fired"), base("Witch Bolt"), bool(state()["conc"])) == (20, None, "1к12", True), "записали: концентрация держится, дальше 1к12")

# ---------------------------------------------------------------- лечение, договор, нехватка ячеек, Мастер
hero("cleric", "life", 17, "Cure Wounds")
my_turn(); ready("Cure Wounds", "3"); NEXT(); fire()
state(hp=5)
cast("Cure Wounds", [ME], effect="heal", amount="1", econ="reaction", fired=mark("fired")["id"])
ok(state()["hp"] >= 5 + 24 + 5, f"«Лечение ран» 3 кругом у жреца жизни: 3к8 по максимуму, модификатор и 2 + 3: {state()['hp'] - 5}")
hero("warlock", "fiend", 5, "Fireball")
my_turn(); ready("Fireball", "pact"); NEXT()
ok(mark("ready")["lv"] == 3 and fire()["go"] and mark("fired")["lv"] == 3, "ячейкой договора — круг договора")
hero("wizard", "evocation", 9, "Fireball")
state(slots_used={"3": 3, "4": 3, "5": 1})
my_turn(); ready("Fireball", "3"); NEXT(); fire()
ok(mark("fired") is None, "свободной ячейки не было, ничего не списано — платить придётся, когда запишет")
state(slots_used={})
my_turn(); ready("Fireball", "3"); NEXT()
ok("go" not in fire(gm) and mark("fired"), "нажал Мастер — остаётся на месте, метка «Записать» есть")
# ---------------------------------------------------------------- отмена и запись с ошибкой
undo = lambda: gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})      # noqa: E731
hero("wizard", "evocation", 9, "Fireball")
my_turn(); ready("Fireball", "5"); NEXT(); fire(); undo()
ok(mark("ready")["lv"] == 5 and mark("fired") is None and state()["conc"]["spell"] == "Огненный шар", "отменили «Сработало» — подготовка и концентрация вернулись")
fire(); f, was = mark("fired"), hp()
state(resources=[{"name": "Пусто", "cur": 0, "max": 1, "reset": "long"}])
cast("Fireball", [o1], effect="damage", amount="30", dtype="огонь", econ="reaction", fired=f["id"], res_idx="0", res_n="1")
ok(hp() == was and mark("fired"), "запись не прошла — оплаченное не пропало")
cast("Fireball", [o1], effect="damage", amount="30", dtype="огонь", econ="reaction", fired=f["id"])
ok(was - hp() == 30 and mark("fired") is None, "со второй попытки записалось")
undo()
ok(hp() == was and mark("fired")["lv"] == 5 and state()["slots_used"] == {"5": 1}, "отменили запись — можно записать снова той же ячейкой")
print("ALL OK")
