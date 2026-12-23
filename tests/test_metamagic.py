"""Метамагия в окне «Действие»: единицы черты и чародея, один вариант на заклинание, что сайт делает сам (turntables/metamagic.py)."""
import json

from common import *
import seed  # noqa: F401

from turntables import dnd_data as D
from turntables import metamagic as MM

AB = {"str": 8, "dex": 14, "con": 14, "int": 10, "wis": 12, "cha": 16}
gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin, elara],
                                         "enemies": json.dumps([{"enemy_pick": "Гоблин", "enemy_count": "2", "hp_mode": "std"}])})
g1, g2 = [f"en:{r['id']}" for r in q("SELECT id FROM combatants WHERE kind='enemy' ORDER BY id")]
E_, T_ = f"pc:{elara}", f"pc:{torin}"
st = lambda ch: json.loads(q("SELECT data FROM character_state WHERE character_id=?", (ch,))[0]["data"])      # noqa: E731
left = lambda key: next((r["cur"] for r in st(elara).get("resources") or [] if r["key"] == key), None)      # noqa: E731
econ = lambda: json.loads(q("SELECT econ FROM combatants WHERE kind='pc' AND ref_id=?", (elara,))[0]["econ"] or "{}")      # noqa: E731
last = lambda n=6: " | ".join(r["text"] for r in q("SELECT text FROM log_entries ORDER BY id DESC LIMIT ?", (n,)))      # noqa: E731
saves = lambda: json.loads(q("SELECT data FROM group_saves ORDER BY id DESC LIMIT 1")[0]["data"])      # noqa: E731


def become(cls, lvl, know, feats=(), adept=(), spells=(), state=None):
    d = json.loads(q("SELECT data FROM characters WHERE id=?", (elara,))[0]["data"])
    d.update({"race": "human", "subrace": "standard", "class": cls, "subclass": "wild" if cls == "sorcerer" else "", "level": lvl, "abilities_base": AB,
              "feats": list(feats), "spell_ids": list(spells), "prepared_ids": list(spells), "react_off": []})
    d["choices"] = dict(d.get("choices") or {}, metamagic=list(know) + list(adept))
    x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), elara))
    x("INSERT OR IGNORE INTO character_state (character_id, data, updated_at) VALUES (?, '{}', '')", (elara,))
    x("UPDATE character_state SET data=? WHERE character_id=?", (json.dumps(state or {}), elara))
    x("UPDATE combatants SET econ='{}'")
    A._PROBLEM_CACHE.clear()
    with A.app.test_request_context():
        return A.get_character(elara)


def few(n, mx=17):
    return {"resources": [{"key": "sorcery", "name": "Единицы чародейства", "cur": n, "max": mx, "reset": "long"}]}


def cast(spell, *who, mm=(), page=False, **kw):
    sp = D.SPELLS_BY_ID[spell]
    x("UPDATE combatants SET econ='{}'")
    r = pl2.post(f"/campaign/{cid}/action", data=dict({"csrf_token": pl2.t, "actor": E_, "type": "spell", "src_sel": f"src-spell={spell}", "desc": sp["name"], "econ": "action",
                                                       "cast_way": "", "slot": str(sp["level"] or ""), "effect": "none", "target": list(who), "mm": list(mm)}, **kw), follow_redirects=page)
    return r.get_data(as_text=True) if page else r


# ---------------------------------------------------------------- какому заклинанию что подходит
fit = lambda s: set(MM.fits(D.SPELLS_BY_ID[s]))      # noqa: E731
ok({"careful", "heightened", "empowered", "transmuted"} <= fit("fireball") and not {"twinned", "extended", "seeking"} & fit("fireball"), f"огненный шар: {fit('fireball')}")
ok({"twinned", "extended"} <= fit("haste") and not {"careful", "heightened", "empowered"} & fit("haste"), f"ускорение: {fit('haste')}")
ok("seeking" in fit("fire-bolt") and "twinned" in fit("fire-bolt") and not {"twinned"} & (fit("bless") | fit("magic-missile") | fit("scorching-ray")), "удвоить можно только заклинание на одну цель")
ok("quickened" not in fit("shield") and "distant" not in fit("shield"), "«Щит» — реакция на себя: ускорять и удлинять нечего")

# ---------------------------------------------------------------- чародей: цена, один вариант, действие → бонусное
SPELLS = ["fireball", "haste", "fire-bolt", "hold-person", "mage-armor"]
ch = become("sorcerer", 17, ["quickened", "heightened", "empowered", "distant"], spells=SPELLS, state=few(5))
ok(MM.known(ch["calc"]) == ["distant", "empowered", "heightened", "quickened"], f"варианты героя прочитаны: {MM.known(ch['calc'])}")
page = pl2.get(f"/campaign/{cid}/action?actor={E_}").get_data(as_text=True)
ok('id="mm"' in page and "Осталось единиц: 5" in page and "Ускоренное" in page, "блок метамагии в окне заклинания")
cast("fire-bolt", g1, mm=["quickened"], effect="damage", amount="5", dtype="огонь")
ok(left("sorcery") == 3 and econ().get("bonus") and not econ().get("action"), f"«Ускоренное»: −2 единицы, бонусным действием: {last(3)}")
ok("Ускоренное заклинание" in last(3) and "Единицы чародейства −2" in last(3), "лог называет вариант и цену")
html = cast("fire-bolt", g1, mm=["quickened", "distant"], page=True)
ok("один вариант метамагии" in html and left("sorcery") == 3, "два обычных варианта сразу нельзя")
cast("fire-bolt", g1, mm=["distant", "empowered"], effect="damage", amount="5", dtype="огонь")
ok(left("sorcery") == 1 and "дальность 240 фт" in last(), f"«Усиленное» совмещается с другим: {last()}")
html = cast("fireball", g1, mm=["heightened"], page=True)
ok("На метамагию нужно единиц: 3, осталось 1" in html and left("sorcery") == 1 and not st(elara)["slots_used"].get("3"), "единиц не хватает — не тратится ни ячейка, ни единицы")

# ---------------------------------------------------------------- «Удвоенное»: цена по кругу ячейки
become("sorcerer", 9, ["twinned"], spells=SPELLS)
cast("haste", E_, T_, mm=["twinned"], slot="4")
ok(left("sorcery") == 5, f"«Удвоенное» 4 кругом — 4 единицы: {last(3)}")
html = cast("haste", E_, T_, g1, mm=["twinned"], page=True)
ok("ровно на две цели" in html and left("sorcery") == 5, "на три цели удвоить нельзя")
cast("fire-bolt", g1, g2, mm=["twinned"], effect="damage", amount="3", dtype="огонь")
ok(left("sorcery") == 4, "заговор удваивается за 1 единицу")

# ---------------------------------------------------------------- спасброски: свои прошли сами, одному — помеха
become("sorcerer", 9, ["careful", "heightened"], spells=SPELLS)
area = {"effect": "damage", "amount": "28", "dtype": "огонь", "gs_on": "1", "gs_ab": "dex", "gs_dc": "15", "gs_half": "1"}
cast("fireball", T_, g1, g2, mm=["careful"], **area)
rows = {r["key"]: r for r in saves()["rows"]}
ok(rows[T_]["ok"] is True and rows[g1]["ok"] is None, f"«Аккуратное»: герой прошёл спасбросок сам: {last(2)}")
ok(not [p for p in pl.get("/live").get_json()["prompts"] if p["type"] == "gsave"], "и окна «Спасбросок» у него нет")
gm.post(f"/gsave/{q('SELECT max(id) i FROM group_saves')[0]['i']}/gm", data={"csrf_token": gm.t, "action": "cancel"})
cast("fireball", g1, g2, mm=["heightened"], mm_high=g2, **area)
rows = {r["key"]: r for r in saves()["rows"]}
ok("с помехой" in rows[g2].get("dis", "") and not rows[g1].get("dis") and left("sorcery") == 9 - 1 - 3, "«Непреодолимое»: помеха выбранной цели")
ok("▼ Непреодолимое заклинание" in gm.get(f"/campaign/{cid}/party").get_data(as_text=True), "Мастер видит помеху в таблице спасбросков")
gm.post(f"/gsave/{q('SELECT max(id) i FROM group_saves')[0]['i']}/gm", data={"csrf_token": gm.t, "action": "cancel"})
cast("fireball", T_, g1, mm=["heightened"], **area)
rows = {r["key"]: r for r in saves()["rows"]}
ok(rows[g1].get("dis") and not rows[T_].get("dis"), "цель не выбрали — помеха врагу, а не своему")
gm.post(f"/gsave/{q('SELECT max(id) i FROM group_saves')[0]['i']}/gm", data={"csrf_token": gm.t, "action": "cancel"})

# ---------------------------------------------------------------- «Продлённое» и «Преобразованное»
become("sorcerer", 9, ["extended", "transmuted"], spells=SPELLS)
cast("haste", E_, mm=["extended"], conc="1", conc_spell="Ускорение", conc_rounds="10")
ok(st(elara)["conc"]["rounds"] == 20, f"концентрация вдвое дольше: {last()}")
cast("mage-armor", E_, mm=["extended"])
got = [e for e in st(elara).get("ac_effects") or [] if e["key"] == "mage-armor"] + [m for m in st(elara).get("marks") or [] if m.get("sp") == "mage-armor"]
ok(got and got[0]["rounds"] == 9600, f"«Доспехи мага» — 16 часов: {got} {last()}")
cast("fire-bolt", g1, mm=["transmuted"], mm_dt="cold", effect="damage", amount="4", dtype="огонь")
ok("(холод)" in last(), f"огонь стал холодом: {last(2)}")

# ---------------------------------------------------------------- «Адепт метамагии»: свои 2 единицы, у чародея тратятся первыми
become("wizard", 5, [], feats=["metamagic_adept"], adept=["distant", "quickened"], spells=SPELLS)
page = pl2.get(f"/campaign/{cid}/action?actor={E_}").get_data(as_text=True)
ok("Осталось единиц: 2" in page, "у волшебника с чертой — две единицы")
cast("fire-bolt", g1, mm=["quickened"], effect="damage", amount="5", dtype="огонь")
ok(left("metamagic_adept") == 0 and left("sorcery") is None, f"потрачены единицы черты: {last(3)}")
become("sorcerer", 5, ["heightened"], feats=["metamagic_adept"], adept=["distant"], spells=SPELLS)
page = pl2.get(f"/campaign/{cid}/action?actor={E_}").get_data(as_text=True)
ok("Осталось единиц: 7, из них 2 от «Адепта метамагии»" in page, "чародей видит общий запас")
cast("fireball", g1, mm=["heightened"], **area)
ok((left("metamagic_adept"), left("sorcery")) == (0, 4), f"сначала единицы черты, остаток — свои: {last(3)}")
gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})
ok(left("metamagic_adept") in (None, 2) and left("sorcery") in (None, 5), "«Отменить» возвращает единицы")
become("wizard", 5, [], spells=SPELLS)
ok('id="mm"' not in pl2.get(f"/campaign/{cid}/action?actor={E_}").get_data(as_text=True), "без метамагии блока нет")

print("ALL OK")
