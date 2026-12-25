"""Мастерская классов: части механики, которые живут в бою, — облик вместе с яростью и «Диким обликом», добавка против видов
существ, траты Костей Хитов, ауры. От формы до боя."""
from forge_kit import *  # noqa: F401,F403

# ---------------------------------------------------------------- 1. вместе с яростью и «Диким обликом»
frost = {**F.new_subclass("barbarian"), "name": "Путь инея", "feats": [feat(3, "Ледяная шкура",
         b("stance", econ="rage", resist=["cold"], ac={"k": "n", "plus": 2}, temp={"k": "lvl", "plus": 0}, adv=["ab:dex"], dur="600", once=True))]}
fid = save("subclass", frost)
wear(tor, **{"class": "barbarian", "subclass": fid, "level": 5})
ch = sheet(tor)
s = ch["calc"]["fx"]["stance"][-1]
ok(s["with_"] == "rage" and not s.get("rounds") and not s.get("once") and not s.get("econ"), "сроки, нажатие и «один раз» у такого облика не хранятся")
ok("Ледяная шкура" not in A.subclass_mech.public(ch["calc"]), "в окне действия выбирать нечего")
got = does("subclass", frost, 5, "Ледяная шкура")
ok("метка «Ледяная шкура» пока длится ярость" in got and "+2 к КД" in got, f"предпросмотр: {got}")
rage = lambda on: post(f"/campaign/{cid_}/toggle", actor=f"pc:{tor['id']}", key="rage", on=on)          # noqa: E731
ok(rage("1").status_code == 200, "ярость включена")
st = state(tor)
ok("впадает в ярость" in log() and "Ледяная шкура" in log(), f"в логе: {log()}")
ok({m["t"] for m in st["marks"]} >= {"Ледяная шкура"} and st["temp"] == 5 and [e["value"] for e in st["ac_effects"]] == [2], "метка, временные хиты и КД появились сами")
ok(any(m["k"] == "resist" and m["dt"] == "cold" for m in st["marks"]), "сопротивление холоду — тоже")
rage("0")
st = state(tor)
ok(not st["marks"] and not st["ac_effects"], "ярость кончилась — облик снят целиком")
rage("1")
with A.app.test_request_context():
    st, c = A.load_char_state(tor["id"]), A.char_ctx(A.get_character(tor["id"]))
    ok(any(m["t"] == "Ледяная шкура" for m in st["marks"]), "вторая ярость — снова с обликом")
    for _ in range(10):
        A.tracker.tick_round(st, c, [])
    st = A.tracker.normalize(st)
ok(not st["marks"] and not st["ac_effects"], "минута ярости вышла сама — и облик с ней")

grove = {**F.new_subclass("druid"), "name": "Круг бури", "feats": [feat(2, "Гроза в крови", b("res", name="Искры", max={"k": "n", "plus": 1}, reset="long"),
         b("stance", econ="wild", use="u1.b1", resist=["lightning"], ac={"k": "n", "plus": 1}, atk={"k": "n", "plus": 2}))]}
gid = save("subclass", grove)
wear(ela, **{"class": "druid", "subclass": gid, "level": 4})
own = {r[0] for r in D.resource_presets(json.loads(q("SELECT data FROM characters WHERE id=?", (ela["id"],))[0]["data"]), sheet(ela)["calc"])}
ok(gm.post(f"/character/{ela['id']}/shape", data={"csrf_token": gm.t, "ref": "srd:wolf", "mode": "wild"}).status_code == 302, "Элара — волк")
st = state(ela)
ok(st["form"]["kind"] == "wild" and any(m["t"] == "Гроза в крови" for m in st["marks"]) and [e["value"] for e in st["ac_effects"]] == [1], f"облик пришёл вместе со зверем: {log()}")
with A.app.test_request_context():
    ac = A.character_ac(A.get_character(ela["id"]), st)
ok(ac["auto"] == st["form"]["ac"] + 1 and "Гроза в крови +1" in ac["how"], f"КД зверя выросла: {ac['how']}")
ok(next(r["cur"] for r in st["resources"] if r["name"] == "Искры") == 0, "и потратил свой счётчик")
ok(any("Гроза в крови" in n for n in A.subclass_mech.stance_attack(sheet(ela)["calc"], st["marks"], f"pc:{ela['id']}", {"bonus": 4})["notes"]), "прибавка к попаданию — и у когтей зверя")
post(f"/campaign/{cid_}/shape/end", who=f"pc:{ela['id']}")
ok(not state(ela)["marks"] and not state(ela)["ac_effects"], "вышли из облика — всё снято")
gm.post(f"/character/{ela['id']}/shape", data={"csrf_token": gm.t, "ref": "srd:wolf", "mode": "wild"})
ok(not state(ela)["marks"] and "не включается" in log(), f"счётчик пуст — зверь есть, облика нет: {log(2)}")

# ---------------------------------------------------------------- 2. против видов существ и за Кости Хитов — в бою
N = lambda n: {"k": "n", "plus": n}          # noqa: E731
hunter = klass("Охотник на нежить", feats=[
    feat(1, "Гроза могил", b("hit", when="weapon", per="hit", dice="1к6", dt="излучение", vs=["undead", "fiend"])),
    feat(2, "Своей кровью", b("hit", name="Кровавый удар", when="weapon", per="hit", dice="1к8", dt="некротический", use="hd"),
         b("act", name="Второе сердце", econ="bonus", effect="heal", dice="1к8", plus="con", use="hd", use_n=2)),
    feat(3, "Обет на крови", b("stance", econ="bonus", dur="10", ac=N(1), use="hd"), b("react", effect="reduce", on="me", dice="1к8", use="hd"))])
hid = save("class", dict(hunter, hit_die=8))
got = [does("class", hunter, 3, n) for n in ("Гроза могил", "Своей кровью", "Обет на крови")]
ok("только по исчадиям и нежити" in got[0][0], f"предпросмотр: {got[0]}")
ok("−1 Кость Хитов" in " ".join(got[1]) and "−2 Кость Хитов" in " ".join(got[1]), f"предпросмотр: {got[1]}")
wear(tor, **{"class": hid, "level": 4})
sword = x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, 'Рапира', 'weapon', 1, 2, ?, 0, ?)",
          (tor["id"], json.dumps({"equipped": True, "srd": "rapier", "damage": "1к8", "dtype": "колющий", "props": ["finesse"], "proficient": True}, ensure_ascii=False), A.now()))
page = gm.get(f"/character/{tor['id']}").get_data(as_text=True)
ok("по исчадиям и нежити" in page, "на листе у оружия — против кого добавка")
post(f"/campaign/{cid_}/session/live", action="start", number="1")
post(f"/campaign/{cid_}/combat", action="start", pc=[tor["id"]], enemies=json.dumps([{"enemy_pick": "Огр", "enemy_count": "1", "hp_mode": "std"}, {"enemy_pick": "Скелет", "enemy_count": "1", "hp_mode": "std"}]))
rows = q("SELECT id, kind, name FROM combatants ORDER BY id")
gm.post(f"/campaign/{cid_}/combat/initiative", data=dict({f"ini_{r['id']}": str(20 - i) for i, r in enumerate(rows)}, csrf_token=gm.t))
ogre, bones = [next(r["id"] for r in rows if n in (r["name"] or "")) for n in ("Огр", "Скелет")]
me, hero_ = next(r["id"] for r in rows if r["kind"] == "pc"), f"pc:{tor['id']}"


def strike(target, *picked):
    x("UPDATE combatants SET econ='{}' WHERE id=?", (me,))
    roll = post(f"/campaign/{cid_}/attack/roll", actor=hero_, target=f"en:{target}", src=f"src-weapon={sword}", d1="19", d2="18", picked="1").get_json()
    post(f"/campaign/{cid_}/action", actor=hero_, type="attack", src_sel=f"src-weapon={sword}", desc="Удар: Рапира", econ="action", effect="damage", amount="1", dtype="колющий",
         atk_id=str(roll["id"]), addon=list(picked))
    return {a["name"]: a for a in roll["addons"]}


adds = strike(ogre)
ok("Гроза могил" not in adds and adds["Кровавый удар"]["ok"], f"по огру добавки против нежити нет: {list(adds)}")
adds = strike(bones)
ok(adds["Гроза могил"]["ok"] and "только" not in adds["Гроза могил"]["cost"], "по скелету — есть, без оговорок")
strike(ogre, adds["Гроза могил"]["id"])
ok("действует только по исчадиям и нежити" in log(6), f"присланная вручную — не засчитана: {log(4)}")
calc = sheet(tor)["calc"]
row = next(r for r in A.combat_rules.data_addons(calc, {"weapon": True, "melee": True, "dmg": "1к8"}, {}, "", set(), {}) if r["name"] == "Гроза могил")
ok(row["ok"] and "только по исчадиям и нежити" in row["cost"], f"вид врага неизвестен — оговорка: {row['cost']}")
ok(state(tor)["hd_used"] == 0, "Кости Хитов целы")
strike(bones, adds["Кровавый удар"]["id"])
ok(state(tor)["hd_used"] == 1 and "Кость Хитов к8, осталось 3" in log(6), f"удар стоил кости: {log(4)}")
act = lambda feature, key, **kw: post(f"/campaign/{cid_}/action", actor=hero_, type="feature", src_sel="src-feature=" + feature, mech_key=key, desc=feature, **kw)          # noqa: E731
heart = next(s for s in calc["fx"]["act"] if s["name"] == "Второе сердце")
r = act("Своей кровью", heart["key"], econ="bonus", effect="heal", amount="7", target=hero_)
ok(state(tor)["hd_used"] == 3, f"лечение — две кости: {log(3)}")
x("UPDATE combatants SET econ='{}' WHERE id=?", (me,))
vow = calc["fx"]["stance"][0]
act("Обет на крови", vow["key"], econ="bonus", effect="none")
ok(state(tor)["hd_used"] == 4 and any(m["t"] == vow["name"] for m in state(tor)["marks"]), f"стойка — последняя кость: {log(2)}")
adds = strike(bones)
ok(not adds["Кровавый удар"]["ok"] and "Кость Хитов" in adds["Кровавый удар"]["why"], f"костей нет — строка серая: {adds['Кровавый удар']['why']}")
x("UPDATE combatants SET econ='{}' WHERE id=?", (me,))
r = act("Обет на крови", vow["key"], econ="bonus", effect="none")
again = r.get_data(as_text=True) + gm.get("/").get_data(as_text=True)
ok("Кости Хитов: осталось 0, нужно 1" in again and state(tor)["hd_used"] == 4, f"и стойку уже не включить: {r.status_code} {re.sub('<[^>]+>', ' ', r.get_data(as_text=True))[:200]}")

# реакция и мультикласс: своя кость класса уходит первой, хотя у воина она крупнее
wear(tor, **{"class": "fighter", "level": 8, "class_path": ["fighter"] * 4 + [hid] * 4, "subclasses": {"fighter": "champion"}})
x("UPDATE characters SET data=json_set(data, '$.react_off', json('[]')) WHERE id=?", (tor["id"],))
x("UPDATE combatants SET econ='{}'")
pl = client("pl", create=False)
x("UPDATE campaigns SET players_act=1 WHERE id=?", (cid_,))


def pools():
    with A.app.test_request_context():
        return {p["die"]: p["left"] for p in A.hit_dice_pools({"calc": sheet(tor)["calc"]}, state(tor))}


ok(pools() == {10: 4, 8: 4}, f"у мультикласса два вида костей: {pools()}")
post(f"/campaign/{cid_}/attack/roll", actor=f"en:{ogre}", target=hero_, src="src-monster=1", d1="19")
ask = [p for p in pl.get("/live").get_json()["prompts"] if p["type"] == "reaction"][-1]
offer = next(o for o in ask["offers"] if o["name"] == "Обет на крови")
ok("−1 Кость Хитов" in offer["text"], f"окно реакции говорит, чем платит: {offer['text']}")
r = pl.post(ask["url"], data={"csrf_token": pl.t, "choice": offer["id"], "d": "5"}, headers={"X-Requested-With": "fetch"}).get_json()
ok(pools() == {10: 4, 8: 3}, f"реакция взяла к8, а не к10 воина: {pools()} {r}")
strike(bones, "fx:" + next(h["key"] for h in sheet(tor)["calc"]["fx"]["on_hit"] if h["name"] == "Кровавый удар"))
ok(pools() == {10: 4, 8: 2}, f"и удар тоже: {pools()}")
print("ALL OK")
