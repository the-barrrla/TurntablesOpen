"""Мастерская классов: аура на союзников (turntables/auras.py) — предпросмотр, спасброски, КД, инициатива, урон, сопротивление,
спасбросок от смерти. Расстояние берётся с поля боя, без поля сайт только подсказывает."""
from forge_kit import *  # noqa: F401,F403
from vtt_util import J, add, new_field

N = lambda n: {"k": "n", "plus": n}          # noqa: E731
pl2 = client("pl2", create=False)
guard = klass("Хранитель строя", feats=[
    feat(1, "Аура стойкости", b("aura", ft=10, save={"k": "wis", "plus": 0}, resist=["fire"], adv=["sk:stealth"])),
    feat(2, "Аура рвения", b("aura", who="ally", ft=10, dice="1к4", dt="излучение", ac=N(1), init=N(2))),
    feat(3, "Знамя", b("stance", econ="bonus", dur="10"), b("aura", name="Под знаменем", ft=30, save=N(1), save_ab=["str"], stance="f3.b1"))])
kind = F.clean("class", guard)[0]
flag = kind["feats"][2]
flag["blocks"][1]["stance"] = f"{flag['id']}.{flag['blocks'][0]['id']}"
got = [does("class", kind, 3, n) for n in ("Аура стойкости", "Аура рвения", "Знамя")]
ok(re.fullmatch(r"аура 10 фт\., вам и союзникам: \+\d к спасброскам; ▲ Скрытность; сопротивление: огонь", got[0][0]), f"предпросмотр: {got[0]}")
ok("союзникам: " in got[1][0] and "+2 к инициативе" in got[1][0] and "+1к4 к урону оружием раз в ход" in got[1][0], f"предпросмотр: {got[1]}")
ok(any("+1 к спасброскам СИЛ" in x_ for x_ in got[2]), f"предпросмотр: {got[2]}")
bad = F.clean("class", klass("Пустая", feats=[feat(1, "Ничего", b("aura"))]))[1]
ok(any("Аура: укажите" in str(e) for e in bad), f"пустую ауру форма не пропускает: {bad}")

hid = save("class", kind)
wear(tor, **{"class": hid, "level": 3})
wear(ela, **{"class": "wizard", "level": 3})
sword = x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, 'Рапира', 'weapon', 1, 2, ?, 0, ?)",
          (ela["id"], json.dumps({"equipped": True, "srd": "rapier", "damage": "1к8", "dtype": "колющий", "props": ["finesse"], "proficient": True}, ensure_ascii=False), A.now()))
T_, E_ = f"pc:{tor['id']}", f"pc:{ela['id']}"


def see(ch, key):
    with A.app.test_request_context():
        A.session["uid"] = q("SELECT id FROM users WHERE username='gm'")[0]["id"]
        return A.check_lookup(A.get_character(ch["id"]), key)


def armor(ch):
    with A.app.test_request_context():
        A.session["uid"] = q("SELECT id FROM users WHERE username='gm'")[0]["id"]
        return A.character_ac(A.get_character(ch["id"]))


def damage(ch, n, dt):
    r = post(f"/campaign/{cid_}/damage/preview", actor=E_, type="spell", amount=str(n), dtype=dt, target=f"pc:{ch['id']}").get_json()
    return r["rows"][f"pc:{ch['id']}"]


def chips():
    page = gm.get(f"/campaign/{cid_}/party").get_data(as_text=True)          # трекеры всего отряда
    return [re.sub(r"<[^>]+>|\s+", " ", m).strip() for m in re.findall(r'<span class="mark-chip[^>]*>(.*?)</span>', page, re.S)], page


base = {k: next(p for p in [see(ela, k)])["bonus_n"] for k in ("sv:wis", "sv:str", "init")}
# ---------------------------------------------------------------- 1. поля боя нет
own = see(tor, "sv:wis")
ok(("Аура стойкости", 3) in own["parts"], f"на самого героя действует всегда: {own['parts']}")
ok("Аура рвения" not in str(see(tor, "init")["parts"]) and armor(tor)["how"].count("Аура") == 0, "«только на союзников» — самому герою ничего")
his = see(ela, "sv:wis")
ok("Аура" not in str(his["parts"]) and any("Аура стойкости (Торин): +3, если вы не дальше 10 фт." == n for n in his["notes"]), f"союзнику — подсказка, число прежнее: {his['notes']}")
plain = armor(ela)
ok("ещё +1, если вы не дальше 10 фт.: Аура рвения (Торин)" in plain["how"], f"КД — тоже подсказка: {plain['how']}")
d = damage(ela, 10, "огонь")
ok(d["total"] == 10 and "«Аура стойкости (Торин)»: сопротивление, если цель не дальше 10 фт." in d["text"], f"урон прежний, Мастеру — оговорка: {d['text']}")
ok(damage(tor, 10, "огонь")["total"] == 5, "своё сопротивление работает и без поля")
with A.app.test_request_context():
    A.session["uid"] = q("SELECT id FROM users WHERE username='gm'")[0]["id"]
    ds = A.death_save_bonus(A.get_character(ela["id"]), [])
ok(ds["bonus"] == 3 and ds["parts"][0]["opt"], f"спасбросок от смерти: прибавка с отметкой, которую можно снять: {ds}")

# ---------------------------------------------------------------- 2. поле боя: рядом, далеко, без сознания
post(f"/campaign/{cid_}/session/live", action="start", number="1")
mid = new_field(gm, cid_, "Арена", w=1400, h=980, name="Арена 20x14.png", publish=True)          # клетка 70 px
C = lambda cx, cy: {"x": cx * 70 + 35, "y": cy * 70 + 35}          # noqa: E731
(t1,), (t2,), (t3,) = add(gm, mid, [["pc", tor["id"]]], **C(4, 5)), add(gm, mid, [["pc", ela["id"]]], **C(5, 5)), add(gm, mid, [["mon", "srd:goblin"]], **C(6, 5))
gob = q("SELECT actor FROM vtt_tokens WHERE id=?", (t3,))[0]["actor"]


def put(cx, cy):
    c = C(cx, cy)
    x("UPDATE vtt_tokens SET x=?, y=? WHERE id=?", (c["x"], c["y"], t2))


his = see(ela, "sv:wis")
ok(his["bonus_n"] == base["sv:wis"] + 3 and ("Аура стойкости (Торин)", 3) in his["parts"], f"рядом: прибавка в расчёте: {his['parts']}")
ok(see(ela, "sv:str")["bonus_n"] == base["sv:str"] + 3, "«Под знаменем» молчит, пока знамя не поднято")
ok(see(ela, "sk:stealth")["adv"] == ["Аура стойкости (Торин)"], "преимущество на Скрытность")
ok(see(ela, "init")["bonus_n"] == base["init"] + 2, "инициатива +2")
near = armor(ela)
ok(near["auto"] == plain["auto"] + 1 and "Аура рвения (Торин) +1" in near["how"], f"КД +1: {near['how']}")
ok(damage(ela, 10, "огонь")["total"] == 5 and damage(ela, 10, "холод")["total"] == 10, "огонь — вдвое меньше, холод — как был")
labels, page = chips()
ok(any(t.startswith("Аура стойкости (Торин): +3 к спасброскам") for t in labels) and 'data-mark-remove=""' not in page, f"в трекере видно, что действует: {labels}")
ok(not [t for t in labels if "(Элара)" in t or "Под знаменем" in t] and len([t for t in labels if "Аура" in t]) == 2, "у хозяина ауры лишних меток нет")
J(gm, f"/map/{mid}/combat", action="start", ids=json.dumps([t1, t2, t3]))
gob = q("SELECT actor FROM vtt_tokens WHERE id=?", (t3,))[0]["actor"]
ini = pl2.get("/live").get_json()["inis"][0]
ok(ini["bonus"] == D.fmt_mod(base["init"] + 2), f"окно инициативы — с прибавкой: {ini['bonus']}")
gm.post(f"/campaign/{cid_}/combat/initiative", data=dict({f"ini_{r['id']}": "20" if r["ref_id"] == ela["id"] else "10" for r in q("SELECT * FROM combatants")}, csrf_token=gm.t))


def strike(*picked):
    roll = post(f"/campaign/{cid_}/attack/roll", actor=E_, target=gob, src=f"src-weapon={sword}", d1="19", d2="18", picked="1").get_json()
    post(f"/campaign/{cid_}/action", actor=E_, type="attack", src_sel=f"src-weapon={sword}", desc="Удар: Рапира", econ="free", effect="damage", amount="1", dtype="колющий",
         atk_id=str(roll["id"]), target=gob, addon=list(picked))
    return next((a for a in roll["addons"] if "Аура рвения" in a["name"]), None)


add_ = strike()
ok(add_ and add_["ok"] and add_["dice"] == "1к4" and add_["cost"] == "раз в ход", f"добавка к урону союзника: {add_}")
strike(add_["id"])
ok("Аура рвения (Торин)" in log(5), f"в логе — чья: {log(3)}")
ok(strike()["why"] == "уже был в этот ход", "второй раз за ход — нельзя")
put(12, 5)
ok(see(ela, "sv:wis")["bonus_n"] == base["sv:wis"] and not see(ela, "sv:wis")["notes"] and armor(ela)["how"] == plain["how"].split("; ещё")[0], "дальше 10 фт. — ничего, даже подсказки")
ok(damage(ela, 10, "огонь")["total"] == 10 and strike() is None, "ни сопротивления, ни добавки")
put(5, 5)

# знамя: аура, пока действует облик
post(f"/campaign/{cid_}/action", actor=T_, type="feature", src_sel="src-feature=Знамя", mech_key=sheet(tor)["calc"]["fx"]["stance"][0]["key"], desc="Знамя", econ="free", effect="none")
ok(see(ela, "sv:str")["bonus_n"] == base["sv:str"] + 4 and see(ela, "sv:wis")["bonus_n"] == base["sv:wis"] + 3, "знамя поднято: +1 только к Силе, ауры с разными именами складываются")

# одноимённые ауры двух героев
wear(ela, **{"class": hid, "level": 3, "abilities_base": {**AB, "wis": 18}})
two = [p for p in see(ela, "sv:str")["parts"] if "Аура стойкости" in p[0]]
ok(two == [("Аура стойкости", 4)], f"одноимённые не складываются, действует большая: {two}")
two = [p for p in see(tor, "sv:str")["parts"] if "Аура стойкости" in p[0]]
ok(two == [("Аура стойкости (Элара)", 4)], f"и у соседа — большая: {two}")
wear(ela, **{"class": "wizard", "level": 3})

# хозяин ауры упал
st = state(tor)
with A.app.app_context():
    A.tracker._add_condition(st, "unconscious")
    A.save_char_state(tor["id"], st)
    A.get_db().commit()
ok(see(ela, "sv:wis")["bonus_n"] == base["sv:wis"] and "Аура" not in str(see(tor, "sv:wis")["parts"]) and "Аура" not in armor(ela)["how"], "хозяин без сознания — аура погасла")
x("DELETE FROM character_state WHERE character_id=?", (tor["id"],))
x("UPDATE characters SET status='dead' WHERE id=?", (tor["id"],))
ok(see(ela, "sv:wis")["bonus_n"] == base["sv:wis"], "и у погибшего тоже")
x("UPDATE characters SET status='alive' WHERE id=?", (tor["id"],))
print("ALL OK")
