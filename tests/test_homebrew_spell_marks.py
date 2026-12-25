"""Что homebrew-заклинания делают сами (turntables/spell_marks_homebrew.py): метки со сроком, КД и доспех заклинания, спасброски,
урон по ходам, добавки к удару, удача на одну атаку, магия крови за кости хитов."""
from homebrew_fight import *  # noqa: F401,F403
from turntables import homebrew_spells as HS
from turntables import multiclass as MC
from turntables import spell_marks_homebrew as W
from turntables import spell_numbers as N

CASTER = f"pc:{T}"

# ---------------------------------------------------------------- таблица
ok(all(D.SPELLS_BY_ID.get(k, {}).get("hb") for k in [*W.MARKS, *W.HD]), "все строки — о homebrew-заклинаниях справочника")
odd = []
for k, e in W.MARKS.items():
    for m in [e["m"], e.get("self") or {}, e.get("then") or {}, *[o[2] for o in e.get("opts") or []]]:
        odd += [(k, t) for f in ("resist", "immune", "weak") for t in (m.get(f) or "").split("+") if t and t not in CR.DTYPE_RU]
        odd += [(k, m[f]) for f in ("hit", "hurt") if m.get(f) and (m[f].get("dt") or "slash") not in CR.DTYPE_RU]
        odd += [(k, c) for c in (m.get("cimm") or "").split(",") if c and c not in D.CONDITIONS_BY_ID]
        odd += [(k, m["link"])] if m.get("link") and m["link"] not in D.CONDITIONS_BY_ID else []
        odd += [(k, m["dot"])] if m.get("dot") and m["dot"].split()[1] not in CR.DTYPE_RU else []
    odd += [(k, "нет строки окна")] if not W.said(k) else []
    odd += [(k, "спасброска нет в числах")] if e.get("on") == "fail" and not (N.AUTO.get(k) or {}).get("save") else []
ok(not odd, f"виды урона, состояния и спасброски сходятся: {odd}")
ok(all(k in A.spell_hints for k in [*W.MARKS, *W.HD]), "окно «Действие» знает, что сделает сайт")
ok("▲" in W.said("slither") and "кроме магического" in W.said("slither") and "потратит 2 кости хитов" in W.said("wilting-smite"), W.said("slither"))


# ---------------------------------------------------------------- накладываем
def cast(sid, *targets, slot="", gs="", effect="none", amount="", clean=True, **kw):
    sp = D.SPELLS_BY_ID[sid]
    if clean:
        fresh()
    f = {"csrf_token": gm.t, "actor": CASTER, "type": "spell", "src_sel": f"src-spell={sid}", "desc": sp["name"], "econ": "free", "effect": effect, "amount": str(amount),
         "target": list(targets), "slot": str(slot), "override": "1", **kw}
    if sp.get("concentration"):
        f.update(conc="1", conc_spell=sp["name"])
    if gs:
        f.update(gs_on="1", gs_ab=gs, gs_dc="15", gs_half="1" if (N.AUTO.get(sid) or {}).get("half") else "")
    r = gm.post(f"/campaign/{cid}/action", data=f)
    page = gm.get(r.headers["Location"]).get_data(as_text=True) if r.status_code == 302 and "/action" in r.headers["Location"] else ""
    return r.status_code == 302 and "/action" not in r.headers["Location"], " ".join(re.findall(r'class="flash[^"]*"[^>]*>(.*?)</', page, re.S))


def judge(verdict):
    gid = q("SELECT id FROM group_saves ORDER BY id DESC")[0]["id"]
    gm.post(f"/gsave/{gid}/gm", data={"csrf_token": gm.t, "action": verdict, "row": OKEY})
    gm.post(f"/gsave/{gid}/gm", data={"csrf_token": gm.t, "action": "apply"})


of = lambda s, sid, k=None: [m for m in s.get("marks") or [] if m.get("sp") == sid and (not k or m["k"] == k)]      # noqa: E731
hero("wizard", "", 20)
miss = []
for sid, e in W.MARKS.items():
    on, sv = e.get("on", "cast"), (N.AUTO.get(sid) or {}).get("save")
    hurts = W._effect(sid) == "damage"
    if on in ("fail", "hurt") and sv:
        good, why = cast(sid, OKEY, gs=sv, effect="damage" if hurts or on == "hurt" else "none", amount=8 if hurts or on == "hurt" else "")
        if not good:
            miss.append((sid, "не записалось", why)); continue
        if of(foe(), sid):
            miss.append((sid, "легло до спасброска"))
        judge("fail")
        s = foe()
        if on == "fail":
            cast(sid, OKEY, gs=sv, effect="damage" if hurts else "none", amount=8 if hurts else "")
            judge("ok")
            if of(foe(), sid) or of(st(), sid) and not e.get("self"):
                miss.append((sid, "успех, а метка есть"))
    else:
        good, why = cast(sid, *([] if e["to"] == "me" else [OKEY]), effect="damage" if on == "hurt" else "none", amount=8 if on == "hurt" else "")
        if not good:
            miss.append((sid, "не записалось", why)); continue
        s = st() if e["to"] == "me" else foe()
    got, m = of(s, sid), W.spec(e, level=20, die=6)
    if not got:
        miss.append((sid, "метки нет", log(2))); continue
    head = got[0]
    if head["src"] != CASTER or e.get("mins") and head.get("rounds") != e["mins"] * 10 or e.get("until") and not head.get("until"):
        miss.append((sid, "срок или хозяин", head))
    for f in ("rf", "go", "spd", "pl", "dot", "uses"):
        if m.get(f) and f != "rf" and str(head.get(f)) != str(m[f]):
            miss.append((sid, f, head.get(f), m[f]))
        if f == "rf" and m.get("rf") and not set(m["rf"].split()) <= set((head.get("rf") or "").split()):
            miss.append((sid, "rf", head.get("rf")))
    if (m.get("resist") or m.get("immune")) and {t for x_ in of(s, sid, "resist") for t in x_["dt"].split("+")} != set((m.get("resist") or m["immune"]).split("+")):
        miss.append((sid, "защита", of(s, sid, "resist")))
    if (m.get("ac") or m.get("armor") or m.get("floor")) and not [x_ for x_ in s.get("ac_effects") or [] if x_["source"] == f"{CASTER}#{sid}"]:
        miss.append((sid, "КД", s.get("ac_effects")))
    if bool(head.get("conc")) != bool(D.SPELLS_BY_ID[sid].get("concentration")) and not (e.get("until") or "").startswith("own"):
        miss.append((sid, "концентрация", head))
ok(not miss, f"{len(W.MARKS)} заклинаний: метка на том, на ком надо, со своим сроком — {miss}")

# ---------------------------------------------------------------- КД
ac = lambda ch=T: ac_of(ch)["auto"]      # noqa: E731


def ac_of(ch):
    with A.app.test_request_context():
        A.session["uid"] = 1
        return A.character_ac(A.get_character(ch), A.load_char_state(ch))


fresh()
base = ac()
cast("robe-of-shards")
ok("Одеяние из осколков 14 + ЛОВ" in ac_of(T)["how"] and ac() > base, f"«Одеяние из осколков»: КД 14 + ЛОВ: {base} → {ac_of(T)['how']}")
cast("quintessence")
ok(ac() == 20 and "минимум 20" in ac_of(T)["how"], f"«Квинтэссенция»: КД не ниже 20: {ac_of(T)['how']}")
plain = {}
for slot in (1, 3, 5):
    cast("armored-shell", slot=slot)
    plain[slot] = next(e["key"] + str(e["value"]) for e in st()["ac_effects"])
ok(plain == {1: "spell-light12", 3: "spell-medium14", 5: "spell-heavy18"}, f"«Бронированный панцирь» крепнет с кругом: {plain}")
e0 = ac(E)
cast("veil-of-dusk", EKEY)
ok(ac(E) == e0 + 1, "«Вуаль сумерек»: союзнику КД +1")
gm.post(f"/campaign/{cid}/action", data={"csrf_token": gm.t, "actor": CASTER, "type": "spell", "src_sel": "src-spell=slither", "desc": "x", "econ": "free", "effect": "none", "target": [], "conc": "1",
                                         "conc_spell": D.SPELLS_BY_ID["slither"]["name"], "override": "1"})
ok(ac(E) == e0, "новая концентрация — и КД союзника прежний")


def foe_ac():
    with A.app.test_request_context():
        A.session["uid"] = 1
        return A.combat_creature(OKEY, cid)["ac"]


fresh()
a0 = foe_ac()
cast("undermine-armor", OKEY, gs="str"); judge("fail")
ok(foe_ac() == a0 - 2 and re.search(r'class="ac-tag"[^>]*>\s*<svg.*?</svg>\s*%d</span>' % (a0 - 2), gm.get(f"/campaign/{cid}/party").get_data(as_text=True), re.S), f"«Ослабление брони»: у врага КД {a0} → {foe_ac()}, и на ширме тоже")

# ---------------------------------------------------------------- урон, спасброски, варианты
cast("slither", clean=True)
hp = lambda: 500 - q("SELECT hp FROM combatants WHERE id=?", (OGRE,))[0]["hp"]      # noqa: E731
cast("energy-absorption", OKEY)
gm.post(f"/campaign/{cid}/action", data={"csrf_token": gm.t, "actor": EKEY, "type": "other", "desc": "огонь", "econ": "free", "effect": "damage", "amount": "10", "dtype": "огонь", "target": [OKEY], "override": "1"})
ok(hp() == 5, f"«Поглощение энергии»: огонь — вполовину: {hp()}")
cast("ringward", OKEY, go_opt="psychic")
ok([m["dt"] for m in of(foe(), "ringward", "resist")] == ["psychic"], "«Кольцо защиты»: вид урона — какой выбрали")
cast("afflict-line", OKEY, gs="con", go_opt="wis"); judge("fail")
ok("dis:sv:wis" in of(foe(), "afflict-line")[0]["rf"] and not of(foe(), "afflict-line")[0].get("rounds"), "«Проклятие рода»: выбранная характеристика, без срока")
cast("gremlins", OKEY, gs="wis", slot=6); judge("fail")
up = 6 - D.SPELLS_BY_ID["gremlins"]["level"]
ok(of(foe(), "gremlins")[0]["dot"] == f"{3 + up}к8 force", f"«Гремлины» выше кругом бьют сильнее: {of(foe(), 'gremlins')[0]['dot']}")
cast("mortality", OKEY, gs=N.AUTO["mortality"]["save"], effect="damage", amount=20); judge("fail")
ok(of(foe(), "mortality")[0].get("mhp") == -hp() < 0, f"«Смертность»: максимум хитов меньше на урон: {of(foe(), 'mortality')}")
cast("scale-rot", OKEY, gs="con"); judge("fail")
was = hp()
gm.post(f"/campaign/{cid}/action", data={"csrf_token": gm.t, "actor": EKEY, "type": "other", "desc": "лечение", "econ": "free", "effect": "heal", "amount": "10", "target": [OKEY], "override": "1"})
ok(hp() == was, "«Гниль чешуи»: вылечить нельзя")
cast("inspiring-speech", EKEY)
ok(of(st(E), "inspiring-speech")[0]["pl"] == "atk:+1", "«Вдохновляющая речь»: +1 к атакам союзника")
cast("bitter-chains", OKEY, man="miss")
ok(not of(foe(), "bitter-chains"), "промах — и цепей нет")


# ---------------------------------------------------------------- ход за ходом
dots = lambda: [json.loads(r["data"]) for r in q("SELECT data FROM group_saves ORDER BY id")]      # noqa: E731
cast("spinning-axes", OKEY, gs=N.AUTO["spinning-axes"]["save"], effect="damage", amount=9) if N.AUTO["spinning-axes"].get("save") else cast("spinning-axes", OKEY, effect="damage", amount=9)
if N.AUTO["spinning-axes"].get("save"):
    judge("fail")
x("DELETE FROM group_saves")
seen = []
for _ in range(len(rows)):
    gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})
    seen.append([g["label"] for g in dots()])
ok([g["label"] for g in dots()] == [f"{D.SPELLS_BY_ID['spinning-axes']['name']}: конец хода"], f"«Вращающиеся топоры»: кровь — в конце хода раненого: {seen}")

# ---------------------------------------------------------------- удача на одну атаку
cast("shifting-the-odds")


def swing():
    """Бросок атаки и запись удара: метка тратится вместе с записью."""
    r = pl.post(f"/campaign/{cid}/attack/roll", data={"csrf_token": pl.t, "actor": MKEY, "target": OKEY, "src": f"src-weapon={SWORD}", "d1": "12", "d2": "12"}).get_json()
    pl.post(f"/campaign/{cid}/action", data={"csrf_token": pl.t, "actor": MKEY, "type": "attack", "src_sel": f"src-weapon={SWORD}", "desc": "Удар", "econ": "free", "effect": "damage",
                                             "amount": "3", "dtype": "колющий", "target": OKEY, "atk_id": str(r["id"]), "override": "1"})
    return r["mode"]


ok(swing() == "adv" and "dis:atk" in of(st(), "shifting-the-odds")[0]["rf"], f"«Сдвиг вероятностей»: первая атака с преимуществом, дальше ждёт помеха: {of(st(), 'shifting-the-odds')}")
ok(swing() == "dis" and not of(st(), "shifting-the-odds"), "вторая — с помехой, и на этом всё")

# ---------------------------------------------------------------- магия крови
ok(W.hd_nums("theft-of-vitae", {}, {"cls": {"hit_die": 6, "id": "wizard"}, "level": 5})["dmg"] == "2к6", "кости заклинания — кости хитов этого героя")
ok(W.hd_nums("blood-rush", N.AUTO.get("blood-rush"), {"cls": {"hit_die": 10, "id": "fighter"}, "level": 5})["up"] == "1к10", "«Прилив крови»: ещё кость за круг")
sub = next((c.split("/") for c in ("wizard/sangromancer", "wizard/sanguine", "wizard/blood_magic") if any(s["id"] == c.split("/")[1] for s in S.SUBCLASSES["wizard"])), None)
if not sub:
    sub = ["wizard", next(s["id"] for s in S.SUBCLASSES["wizard"] if "crimson" in json.dumps(s, ensure_ascii=False, default=str).lower())]
hero(sub[0], sub[1], 11, choices={})
x("UPDATE characters SET data = json_set(data, '$.spell_ids', json(?), '$.prepared_ids', json(?)) WHERE id=?", (json.dumps(["theft-of-vitae", "blood-rush"]), json.dumps(["theft-of-vitae", "blood-rush"]), T))
with A.app.test_request_context():
    A.session["uid"] = 1
    has = {s["id"] for s in A.get_character(T)["calc"]["spells"]}
ok({"theft-of-vitae", "blood-rush"} <= has, f"маг крови знает свои заклинания: {sorted(i for i in has if i in W.HD)}")
lv = D.SPELLS_BY_ID["theft-of-vitae"]["level"]
good, why = cast("theft-of-vitae", OKEY, slot=lv, effect="damage", amount=7)
ok(good and st()["hd_used"] == 2 and st()["slots_used"][str(lv)] == 1 and "Кост" in log(4), f"«Кража жизни»: ячейка и две кости хитов: {st()['hd_used']} {log(2)} {why}")
good, why = cast("blood-rush", EKEY, slot=D.SPELLS_BY_ID["blood-rush"]["level"] + 2, effect="heal", amount=7)
ok(good and st()["hd_used"] == 3, f"«Прилив крови» двумя кругами выше: три кости: {st()['hd_used']}")
put_state(hd_used=10)
good, why = cast("theft-of-vitae", OKEY, slot=lv, effect="damage", amount=7, clean=False)
fresh(); put_state(hd_used=10)
good, why = cast("theft-of-vitae", OKEY, slot=lv, effect="damage", amount=7, clean=False)
ok(not good and st()["hd_used"] == 10 and not (st().get("slots_used") or {}).get(str(lv)) and hp() == 0, f"костей хитов мало — заклинание не записалось: {why}")
page = re.sub(r"\\u([0-9a-f]{4})", lambda m: chr(int(m[1], 16)), pl.get(f"/campaign/{cid}/action?actor={MKEY}").get_data(as_text=True))
ok("2к6" in page and "потратит 2 кости хитов" in page, "окно показывает кости героя и плату")
print("ALL OK")
