"""Повтор заклинания под своей концентрацией («Пылающий шар» на следующем ходу): ячейка и счётчик второй раз не тратятся,
а урон и лечение — по кругу, которым наложили (turntables/spell_adds.py: held, held_level)."""
import json
import re

from common import *
import seed
from turntables import dnd_data as D, spell_adds as SA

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


page = lambda: pl.get(f"{ACT}?actor={ME}").get_data(as_text=True)      # noqa: E731
held = lambda: int(re.search(r"conclv: (\d+)", page())[1])      # noqa: E731
base = lambda en, slot="": pl.get(f"/campaign/{cid}/attack/info?actor={ME}&target={o1}&src=src-spell={of(en)['id']}&slot={slot}&way=slot").get_json()["nums"]["base"]      # noqa: E731

# ---------------------------------------------------------------- круг и плата
hero("wizard", "evocation", 9, "Flaming Sphere", "Fireball", "Vampiric Touch", "Witch Bolt")
ok(held() == 0, "концентрации нет — и круга нет")
first("Flaming Sphere", "4")
ok((state()["conc"].get("lvl"), state()["slots_used"]) == (4, {"4": 1}) and held() == 4, "«Пылающий шар» 4 кругом: ячейка ушла, окно знает круг")
was = hp()
cast("Flaming Sphere", [o1], effect="damage", amount="14", dtype="огонь")
ok(was - hp() == 14 and state()["slots_used"] == {"4": 1} and state()["conc"]["lvl"] == 4, f"следующий ход: урон записан, ячейка второй раз не ушла: {was - hp()}, {state()['slots_used']}")
r = cast("Fireball", [o1], effect="damage", amount="20", dtype="огонь")
ok(was - hp() == 14 and state()["slots_used"] == {"4": 1}, "другое заклинание без ячейки под чужой концентрацией не пройдёт")
cast("Fireball", [o1], effect="damage", amount="20", dtype="огонь", slot="3")
ok(was - hp() == 34 and state()["slots_used"] == {"4": 1, "3": 1}, "со своей ячейкой — как обычно")
first("Flaming Sphere", "2")
ok(held() == 2 and state()["slots_used"]["2"] == 1, "наложили заново 2 кругом — круг новый")

# ---------------------------------------------------------------- бросок атаки заклинанием
first("Vampiric Touch", "5")
ok((base("Vampiric Touch"), base("Vampiric Touch", "3")) == ("5к6", "3к6"), f"«Прикосновение вампира» 5 кругом: на следующем ходу тоже 5к6: {base('Vampiric Touch')}")
first("Witch Bolt", "3")
ok(state()["conc"]["lvl"] == 3 and held() == 0 and base("Witch Bolt") == "1к12", "«Ведьмин снаряд»: круг усиливает только первый урон, дальше 1к12")

# ---------------------------------------------------------------- лечение: круг считает и сервер
hero("cleric", "life", 17, "Healing Spirit", "Cure Wounds")
first("Healing Spirit", "4")
state(hp=5)
cast("Healing Spirit", [ME], effect="heal", amount="3")
ok(state()["hp"] == 5 + 18 + 6, f"«Исцеляющий дух» 4 кругом: 3к6 по максимуму и 2 + 4 «Последователя жизни»: {state()['hp'] - 5}")

# ---------------------------------------------------------------- своим счётчиком (раз в день): второй раз не берёт
hero("wizard", "evocation", 9, "Flaming Sphere", race="tiefling")
cast("Darkness", cast_way="res:infernal_darkness", conc="1", conc_spell=of("Darkness")["name"], conc_rounds="100")
used = state()["resources"]
n0 = len(q("SELECT id FROM log_entries"))
cast("Darkness", cast_way="res:infernal_darkness")
ok(used and state()["resources"] == used and len(q("SELECT id FROM log_entries")) > n0, f"«Тьма» тифлинга: повтор записан, счётчик тот же: {used}")

# ---------------------------------------------------------------- подготовленное заклинание: ячейка ушла сразу, круг запомнен
hero("wizard", "evocation", 9, "Flaming Sphere")
pl.post(ACT, data={"csrf_token": pl.t, "actor": ME, "type": "common", "common": "ready", "econ": "free", "ready_when": "дверь откроется", "ready_what": "", "ready_spell": of("Flaming Sphere")["id"], "ready_slot": "5"})
ok(state()["slots_used"] == {"5": 1} and held() == 5, f"подготовили 5 кругом — сработает 5 кругом: {state()['conc']}")
st = {"conc": {"spell": "ПЫЛАЮЩИЙ ШАР", "lvl": 3}}
ok((SA.held_level(st, of("Flaming Sphere")), SA.held_level(st, of("Fireball")), SA.held_level({}, of("Fireball")), SA.held_level(None, None)) == (3, 0, 0, 0), "сверяем по имени, без учёта регистра")
print("ALL OK")
