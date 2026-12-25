"""RC-17: состояние, наложенное заклинанием с концентрацией, держится, пока держится концентрация (Книга игрока, с. 203: потерял
концентрацию — заклинание оканчивается). Раньше паралич от «Удержания личности» жил все свои раунды, хотя заклинатель уже не концентрировался,
а когда цель выдерживала повторный спасбросок, концентрация на заклинании без цели висела дальше.

Проверено: провал проверки концентрации, новое заклинание с концентрацией, то же заклинание заново на другую цель, «Снять концентрацию»,
заклинатель упал до 0 хитов, состояние на самом заклинателе, спасброски по области, «Отменить», успех цели в повторном спасброске."""
import json

from common import *  # noqa: F401,F403
import seed  # noqa: F401
from turntables import conc_holds as CH, dnd_data as D, spell_numbers as SN

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin, elara = [q("SELECT id FROM characters WHERE name=?", (n,))[0]["id"] for n in ("Торин", "Элара")]
T, E, ACT = f"pc:{torin}", f"pc:{elara}", f"/campaign/{cid}/action"
HOLD = "Удержание личности"

# ---------------------------------------------------------------- какие заклинания кончаются вместе с последней целью
ok(CH.same({"spell": "Паутина", "id": "a1"}, {"spell": "паутина", "id": "a1"}) and not CH.same({"spell": "Паутина", "id": "a1"}, {"spell": "Паутина", "id": "b2"}),
   "та же концентрация — то же название и та же метка: заклинание, наложенное заново, уже другое")
ok(CH.same({"spell": "Паутина"}, {"spell": "Паутина", "id": "b2"}) and not CH.same({"spell": "Паутина"}, None) and not CH.same(None, None),
   "без метки (старые записи) сверяется одно название; пустая концентрация ни с чем не совпадает")
for sid in ("hold-person", "hold-monster", "hideous-laughter", "crown-of-madness", "dominate-person", "phantasmal-killer", "cause-fear", "lock-armor"):
    ok(CH.ends_with_target(sid), f"«{D.SPELLS_BY_ID[sid]['name']}» кончается, когда цель освободилась")
for sid in ("watery-sphere", "eyebite", "wall-of-light", "flesh-to-stone", "summon-star", "quintessence", "web", "entangle", "fear", "telekinesis", "invisibility", "fire-bolt", "", "нет-такого"):
    ok(not CH.ends_with_target(sid), f"«{(D.SPELLS_BY_ID.get(sid) or {}).get('name', sid)}»: цель свободна, а концентрация остаётся")
again = {sid for sid, n in SN.AUTO.items() if n.get("cond") and n.get("again") and not D.SPELLS_BY_ID[sid].get("own")
         and ("онцентрац" in (D.SPELLS_BY_ID[sid].get("duration") or "") or D.SPELLS_BY_ID[sid].get("concentration"))}
ENDS = set("""blinding-smite cause-fear crown-of-madness dominate-beast dominate-monster dominate-person hideous-laughter hold-monster hold-person incite-greed
phantasmal-killer weird icy-grasp-of-the-void lock-armor night-terrors""".split())
ok(again == ENDS | CH.HOLDS_ON, f"все заклинания с концентрацией и повторным спасброском разобраны по одному: лишние {sorted(again - ENDS - CH.HOLDS_ON)}, "
                                f"пропали {sorted((ENDS | CH.HOLDS_ON) - again)}")
ok({sid for sid in again if CH.ends_with_target(sid)} == ENDS, "кончаются с последней целью ровно те, что в списке")

# ---------------------------------------------------------------- трекер: ссылка у состояния
tr = A.tracker
st0, ctx0 = tr.normalize({}), tr.Ctx("Гоблин", hp_max=7, is_pc=False)
ln = {"src": "pc:2", "spell": HOLD, "id": "ab12cd34", "last": 1}
tr.add_condition(st0, ctx0, "paralyzed", 10, None, [], {"ab": "wis", "dc": 13, "when": "end"}, None, ln)
ok(st0["conditions"][0]["conc"] == ln, "состояние помнит, чья концентрация его держит")
ok(tr.normalize(json.loads(json.dumps(st0)))["conditions"][0]["conc"] == ln, "и после записи с чтением тоже")
ok("conc" not in tr.normalize({"conditions": [{"key": "prone", "rounds": None, "conc": {"src": 5, "spell": ""}}]})["conditions"][0], "мусор вместо ссылки отброшен")
tr.set_effects(st0, ctx0, [("paralyzed", 5)], None, [])
ok(st0["conditions"][0]["rounds"] == 5 and st0["conditions"][0]["conc"] == ln, "срок поправили руками — ссылка осталась")
st1 = tr.normalize({"conditions": [{"key": "restrained", "rounds": None}]})
tr.add_condition(st1, ctx0, "restrained", None, None, [], None, None, ln)
ok("conc" not in st1["conditions"][0], "опутан сетью, сверху «Паутина» без срока: прежнее состояние осталось как было, и концентрация его не держит")
tr.add_condition(st1, ctx0, "restrained", 10, None, [], None, None, ln)
ok(st1["conditions"][0].get("conc") == ln, "со сроком состояние кладётся заново — теперь оно от заклинания")
st2 = tr.normalize({})
tr.start_concentration(st2, ctx0, "Паутина", 10, [])
first = st2["conc"]["id"]
tr.start_concentration(st2, ctx0, "Паутина", 10, [])
ok(first and st2["conc"]["id"] != first and tr.normalize(json.loads(json.dumps(st2)))["conc"]["id"] == st2["conc"]["id"], "у каждой концентрации своя метка, запись её хранит")

# ---------------------------------------------------------------- за столом
x("UPDATE campaigns SET combat_rules=? WHERE id=?", (json.dumps({"xp": "award", "group_turns": False}), cid))
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin, elara], "enemies": json.dumps(
    [{"enemy_pick": "Маг", "enemy_count": "1", "hp_mode": "std"}, {"enemy_pick": "Гоблин", "enemy_count": "2", "hp_mode": "std"}])})
rows = q("SELECT id, kind, ref_id, name FROM combatants ORDER BY id")
mage = next(f"en:{r['id']}" for r in rows if r["name"] == "Маг")
G1, G2 = [f"en:{r['id']}" for r in rows if r["name"].startswith("Гоблин")]
cb = {r["ref_id"]: r["id"] for r in rows if r["kind"] == "pc"}
gm.post(f"/campaign/{cid}/combat/initiative", data={"csrf_token": gm.t, f"ini_{cb[elara]}": "20", f"ini_{G1[3:]}": "15", f"ini_{G2[3:]}": "12", f"ini_{cb[torin]}": "5",
                                                     f"ini_{mage[3:]}": "3"})


def st(key):
    if key.startswith("pc:"):
        r = q("SELECT data FROM character_state WHERE character_id=?", (key[3:],))
        return tr.normalize(json.loads(r[0]["data"]) if r else {})
    return tr.normalize(json.loads(q("SELECT state FROM combatants WHERE id=?", (key[3:],))[0]["state"] or "{}"))


def cnd(key):
    return [c["key"] for c in st(key)["conditions"]]


def conc(key=E):
    return (st(key)["conc"] or {}).get("spell")


def fresh():
    """Новый ход: действия и ячейки целы."""
    x("UPDATE combatants SET econ = '{}'")
    r = q("SELECT data FROM character_state WHERE character_id=?", (elara,))
    if r:
        cur = json.loads(r[0]["data"])
        cur["slots_used"] = {}
        x("UPDATE character_state SET data=? WHERE character_id=?", (json.dumps(cur, ensure_ascii=False), elara))


def cast(c, actor, targets, spell=HOLD, sid="hold-person", cond="paralyzed", **kw):
    fresh()
    data = dict({"csrf_token": c.t, "actor": actor, "override": "1", "type": "spell", "src_sel": f"src-spell={sid}" if sid else "", "desc": "" if sid else spell,
                 "econ": "action", "slot": "2" if actor == E else "", "effect": "none", "cond": cond, "cond_dur": "rounds", "cond_rounds": "10", "cond_save_ab": "wis",
                 "cond_save_dc": "13", "cond_save_when": "end", "conc": "1", "conc_spell": spell, "conc_rounds": "10", "target": targets}, **kw)
    return c.post(ACT, data=data)


def track(c, hid, **kw):
    return c.post(f"/character/{hid}/track", data=dict({"csrf_token": c.t}, **kw))


def logs(n=8):
    return [(r["text"], r["gm_only"]) for r in q("SELECT text, gm_only FROM log_entries ORDER BY id DESC LIMIT ?", (n,))]


def said(part, n=8):
    return next(((t, g) for t, g in logs(n) if part in t), None)


def undo():
    return gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})


# 1. Провал проверки концентрации
cast(pl2, E, G1)
held = st(G1)["conditions"][0]
ok(cnd(G1) == ["paralyzed"] and conc() == HOLD, "«Удержание личности»: гоблин парализован, Элара концентрируется")
ok(held["conc"] == {"src": E, "spell": HOLD, "id": st(E)["conc"]["id"], "last": 1}, f"паралич помнит, чья концентрация его держит: {held.get('conc')}")
ok(f"пока держится «{HOLD}»" in gm.get(f"/campaign/{cid}/party").get_data(as_text=True), "в подсказке состояния у Мастера сказано, что его держит")
track(gm, elara, op="damage", n="12")
ok(st(E)["conc_check"] and cnd(G1) == ["paralyzed"], "урон — ждём проверку, паралич пока на месте")
track(gm, elara, op="conc_fail")
ok(conc() is None and cnd(G1) == [], f"проверка провалена — концентрации нет, и гоблин больше не парализован: {cnd(G1)}")
line = said(f"больше не парализованный — концентрация на «{HOLD}» кончилась")
ok(line and line[0].startswith("Гоблин 1:") and line[1] == 1, f"в логе сказано, что и почему снято; про врага — только Мастеру: {logs(4)}")
undo()
ok(conc() == HOLD and cnd(G1) == ["paralyzed"], f"«Отменить» возвращает и концентрацию, и паралич: {conc()}, {cnd(G1)}")

# 2. Новое заклинание с концентрацией
cast(pl2, E, E, spell="Размытый образ", sid="blur", cond="", cond_save_ab="")
ok(conc() == "Размытый образ" and cnd(G1) == [], f"начато другое заклинание с концентрацией — первое кончилось, паралич снят: {cnd(G1)}")
ok(said("Гоблин 1: больше не парализованный"), "и об этом есть строка")

# 3. То же заклинание заново, на другую цель
cast(pl2, E, G1)
one = st(E)["conc"]["id"]
cast(pl2, E, G2)
ok(cnd(G1) == [] and cnd(G2) == ["paralyzed"] and st(E)["conc"]["id"] != one, f"«Удержание личности» наложено заново: прежняя цель свободна, новая парализована: {cnd(G1)}, {cnd(G2)}")

# 4. «Снять концентрацию» и ячейка выше: две цели одного заклинания
cast(pl2, E, [G1, G2])
ok(cnd(G1) == cnd(G2) == ["paralyzed"], "ячейкой выше — двое парализованных")
track(pl2, elara, op="conc_end")
ok(cnd(G1) == cnd(G2) == [] and conc() is None, "концентрацию сняли — свободны оба")

# 5. Цель выдержала повторный спасбросок
x("UPDATE combats SET turn = 0")
cast(pl2, E, [G1, G2])


def answer(result, roll):
    """Ход дошёл до конца хода гоблина: ждущий повторный спасбросок и ответ на него."""
    gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})
    ps = [p for p in json.loads(q("SELECT events FROM combats")[0]["events"] or "[]") if p.get("type") == "save"]
    ok(len(ps) == 1, f"повторный спасбросок ждёт: {ps}")
    gm.post(f"/campaign/{cid}/combat/prompt", data={"csrf_token": gm.t, "pid": ps[0]["id"], "result": result, "roll": roll})


gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})          # ход гоблина 1
answer("ok", "18")          # конец его хода
ok(cnd(G1) == [] and cnd(G2) == ["paralyzed"] and conc() == HOLD, f"первый гоблин вырвался, второго заклинание ещё держит — концентрация идёт: {conc()}")
answer("fail", "3")
ok(cnd(G2) == ["paralyzed"] and conc() == HOLD, "второй провалил — всё по-прежнему")
x("UPDATE combats SET turn = 2")          # снова ход второго гоблина
answer("ok", "19")
ok(cnd(G2) == [] and conc() is None, f"вырвался и второй — заклинание больше никого не держит, концентрация кончилась: {conc()}")
line = said("заклинание больше никого не держит")
ok(line and line[0].startswith("Элара: концентрация на «Удержание личности» окончена") and line[1] == 0, f"игрок видит, что концентрации больше нет: {logs(4)}")
undo()
ok(cnd(G2) == ["paralyzed"] and conc() == HOLD, f"«Отменить» возвращает паралич и концентрацию: {cnd(G2)}, {conc()}")
track(pl2, elara, op="conc_end")

# 6. Заклинание, которое живёт и без цели: сфера остаётся
x("UPDATE combats SET turn = 0")
cast(pl2, E, G1, spell="Водяная сфера", sid="watery-sphere", cond="restrained", slot="2", cond_save_ab="str")
ok(cnd(G1) == ["restrained"] and "last" not in st(G1)["conditions"][0]["conc"], "«Водяная сфера»: опутан, пока держится концентрация")
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})
answer("ok", "17")
ok(cnd(G1) == [] and conc() == "Водяная сфера", f"цель вырвалась из сферы, а сфера осталась — концентрация идёт: {conc()}")
track(pl2, elara, op="conc_end")

# 7. Мастер снял состояние руками — концентрация остаётся заклинателю
cast(pl2, E, G1)
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": f"fx:{G1[3:]}",          # окно «Эффекты»: галочку с состояния сняли
                                         "was": json.dumps({"conds": {"paralyzed": 10}, "exhaustion": 0, "temp": 0, "conc": None})})
ok(cnd(G1) == [] and conc() == HOLD, "состояние сняли руками — концентрацию за заклинателя никто не трогает")
track(pl2, elara, op="conc_end")

# 8. Состояние на самом заклинателе
cast(pl2, E, E, spell="Невидимость", sid="invisibility", cond="invisible", cond_save_ab="")
ok(cnd(E) == ["invisible"] and st(E)["conditions"][0]["conc"]["src"] == E, "«Невидимость» на себе держит своя же концентрация")
track(pl2, elara, op="conc_end")
ok(cnd(E) == [] and said("Элара: больше не невидимый")[1] == 0, f"сняли концентрацию — невидимости нет, строка видна всем: {logs(3)}")

# 9. Спасброски по области: состояние ложится после бросков и тоже привязано
x("UPDATE group_saves SET status = 'cancelled' WHERE status = 'open'")
cast(pl2, E, [G1, G2], spell="Паутина", sid="web", cond="restrained", cond_save_ab="", gs_on="1", gs_ab="dex", gs_dc="13")
gid = q("SELECT id FROM group_saves WHERE status = 'open' ORDER BY id DESC")[0]["id"]
gm.post(f"/gsave/{gid}/gm", data={"csrf_token": gm.t, "action": "fail", "row": G1})
gm.post(f"/gsave/{gid}/gm", data={"csrf_token": gm.t, "action": "ok", "row": G2})
gm.post(f"/gsave/{gid}/gm", data={"csrf_token": gm.t, "action": "apply"})
ok(cnd(G1) == ["restrained"] and cnd(G2) == [] and st(G1)["conditions"][0].get("conc", {}).get("src") == E, f"«Паутина»: провалил — опутан, пока держится концентрация: {st(G1)['conditions']}")
ok("last" not in st(G1)["conditions"][0]["conc"], "паутина остаётся и без пойманных: концентрацию за заклинателя сайт не снимает")
track(gm, elara, op="damage", n="99")
ok(conc() is None and cnd(G1) == [], f"Элара упала до 0 хитов — концентрации нет, гоблин больше не опутан: {cnd(G1)}")
undo()

# 10. Испуганный сам свалил того, кто его пугал: своё состояние он прочитал раньше, чем кончилась концентрация, а записал позже
fresh()
track(gm, elara, op="heal", n="99")
r = gm.post(ACT, data={"csrf_token": gm.t, "actor": mage, "override": "1", "type": "spell", "src_sel": "", "desc": "Ужас", "econ": "action", "effect": "none", "cond": "frightened",
                       "cond_dur": "rounds", "cond_rounds": "10", "conc": "1", "conc_spell": "Ужас", "conc_rounds": "10", "target": [T, E]})
ok(cnd(T) == cnd(E) == ["frightened"] and conc(mage) == "Ужас" and st(E)["conditions"][0]["conc"]["src"] == mage, f"маг пугает обоих героев и держит концентрацию: {st(E)['conditions']}")
fresh()
pl2.post(ACT, data={"csrf_token": pl2.t, "actor": E, "override": "1", "type": "spell", "src_sel": "src-spell=magic-missile", "econ": "action", "slot": "1", "effect": "damage",
                    "amount": "200", "dtype": "силовое поле", "target": mage})
ok(st(E)["slots_used"], f"ячейка Элары потрачена — её состояние записано после удара: {st(E)['slots_used']}")
ok(cnd(E) == [] and cnd(T) == [], f"маг упал — герои больше не испуганы, и та, чьё действие это было, тоже: {st(E)['conditions']}, {st(T)['conditions']}")
ok(said("Торин: больше не испуганный")[1] == 0 and said("Элара: больше не испуганный")[1] == 0, f"строки про героев видны всем: {logs(5)}")

# 11. То же в общем виде: состояние цели прочитано до конца концентрации, а записано после — снятое не возвращается
cast(pl2, E, G1)
ok(cnd(G1) == ["paralyzed"], "гоблин снова парализован")
with A.app.test_request_context("/"):
    stale = A.subject_by_key(G1, cid, A.Snapshot())          # так держит цель любое окно, которое её потом запишет
    mine = A.load_char_state(elara)
    mine["conc"] = None
    A.save_char_state(elara, mine)
    A.get_db().commit()
    ok(cnd(G1) == [], "концентрация кончилась — в записи гоблина паралича уже нет")
    ok(stale[0]["conditions"], "а в прочитанной раньше копии он ещё есть")
    stale[2]()
    A.get_db().commit()
ok(cnd(G1) == [], f"копию записали поверх — паралич не вернулся: {st(G1)['conditions']}")
print("ALL OK")
