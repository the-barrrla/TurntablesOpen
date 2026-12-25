"""Ауры для всех своих (turntables/auras.py): книжные ауры паладина и варвара действуют на героев, НПС отряда и спутников, врагам — ничего.
Поля боя нет — расстояние говорят кнопкой «Торин рядом»."""
from forge_kit import *  # noqa: F401,F403
from turntables import auras as AU
from vtt_util import J, add, new_field

pl, pl2 = client("pl", create=False), client("pl2", create=False)
HERO = dict(AB, cha=16)          # человек: +1 → 17, модификатор +3
wear(tor, **{"class": "paladin", "subclass": "devotion", "level": 10, "abilities_base": HERO})
wear(ela, **{"class": "wizard", "level": 7, "spell_ids": ["summon-beast", "find-familiar", "fly"], "prepared_ids": ["summon-beast", "find-familiar", "fly"]})
hand = x("INSERT INTO npcs (campaign_id, name, data, revealed, listed, companion, created_at, updated_at) VALUES (?, 'Рагнар', '{\"ac\": \"14\", \"hp\": \"20\"}', '[\"name\"]', 1, 1, ?, ?)",
         (cid_, A.now(), A.now()))
lone = x("INSERT INTO npcs (campaign_id, name, data, revealed, listed, companion, created_at, updated_at) VALUES (?, 'Трактирщик', '{}', '[\"name\"]', 1, 0, ?, ?)",
         (cid_, A.now(), A.now()))
T_, E_, H_ = f"pc:{tor['id']}", f"pc:{ela['id']}", f"npc:{hand}"
post(f"/campaign/{cid_}/session/live", action="start", number="1")
post(f"/campaign/{cid_}/players-act")


def ask(fn):
    """Вызов функции сайта глазами Мастера, как внутри запроса."""
    with A.app.test_request_context():
        A.session["uid"] = q("SELECT id FROM users WHERE username='gm'")[0]["id"]
        return fn()


see = lambda ch, key: ask(lambda: A.check_lookup(A.get_character(ch["id"]), key))          # noqa: E731
sv = lambda key, ab: ask(lambda: AU.save(AU.mate(cid_, key), ab))          # noqa: E731
foe = lambda key: ask(lambda: A.combat_creature(key, cid_))          # noqa: E731
near = lambda c, key, on=1, who=None: c.post(f"/campaign/{cid_}/aura/near", data={"csrf_token": c.t, "who": key, "owner": who or tor["id"], "on": str(on)}).status_code          # noqa: E731


def scare(key, cond="frightened"):
    """Наложить состояние → (легло ли, что записано)."""
    def run():
        snap = A.Snapshot()
        st, ctx, put_, *_ = A.subject_by_key(key, cid_, snap)
        st["conditions"], notes = [], []
        A.tracker.add_condition(st, ctx, cond, None, None, notes)
        return any(c["key"] == cond for c in st["conditions"]), " ".join(notes)
    return ask(run)


# ---------------------------------------------------------------- 1. поля боя нет: подсказка и кнопка «Торин рядом»
base = see(ela, "sv:wis")
own = see(tor, "sv:wis")
ok(sum("Аура защиты" in str(p) for p in own["parts"]) == 1, f"у самого паладина аура посчитана один раз: {own['parts']}")
ok("Аура" not in str(base["parts"]) and "Аура защиты (Торин): +3, если вы не дальше 10 фт." in base["notes"], f"союзнику — подсказка, число прежнее: {base['notes']}")
got = scare(E_)
ok(got[0] and "Аура храбрости (Торин)" in got[1] and "если вы не дальше 10 фт." in got[1], f"далеко или рядом, неизвестно: испуг лёг, с оговоркой: {got[1]}")
ok(not scare(T_)[0] and not scare(T_, "charmed")[0], "сам паладин испуга и очарования не боится")
ok(near(pl, E_) == 403 and near(pl2, T_) == 403 and near(pl2, H_) == 403, "за чужих «Рядом» не нажать")
ok(near(gm, f"npc:{lone}") == 404 and near(gm, E_, who=ela["id"]) == 404, "трактирщик не в отряде, у Элары ауры нет — отказ")
btn = lambda c, key: re.findall(rf'data-aura-near="(\d+)" data-on="(\d)" data-who="{key}"[^>]*>([^<]+)<', c.get(f"/campaign/{cid_}/party").get_data(as_text=True))          # noqa: E731
ok(set(btn(pl2, E_)) == {(str(tor["id"]), "1", "Торин рядом")} and not btn(pl, E_), f"у хозяйки героя — одна кнопка на все ауры паладина: {btn(pl2, E_)}")
ok(near(pl2, E_) == 200, "хозяйка героя нажала «Рядом»")
his = see(ela, "sv:wis")
ok(his["bonus_n"] == base["bonus_n"] + 3 and ("Аура защиты (Торин)", 3) in his["parts"], f"прибавка в расчёте: {his['parts']}")
got = scare(E_)
ok(not got[0] and "испуганный" in got[1] and "не действует — Аура храбрости (Торин)" in got[1], f"испуг не ложится: {got[1]}")
ok(not scare(E_, "charmed")[0] and scare(E_, "poisoned")[0], "«Аура преданности» — от очарования, отравление ложится как обычно")
ok(set(btn(pl2, E_)) == {(str(tor["id"]), "0", "Торин далеко")}, "теперь кнопка — «Торин далеко»")
ok(near(pl2, E_, 0) == 200 and see(ela, "sv:wis")["bonus_n"] == base["bonus_n"], "отошла — прибавки нет")
ok(sv(H_, "wis")["n"] == 0 and sv(H_, "wis")["notes"] == ["Аура защиты (Торин): +3, если не дальше 10 фт."], f"НПС отряда — та же подсказка: {sv(H_, 'wis')}")
ok(near(gm, H_) == 200 and sv(H_, "wis")["n"] == 3 and not scare(H_)[0], "Мастер сказал «Рядом» — НПС отряда под аурой")
ok(btn(gm, H_) and "Аура защиты (Торин): +3 к спасброскам</span>" in re.sub(r"\s+(?=</span>)", "", gm.get(f"/campaign/{cid_}/party").get_data(as_text=True)), "в трекере НПС видно, что на нём действует")
ok(ask(lambda: AU.mate(cid_, f"npc:{lone}")) is None and scare(f"npc:{lone}")[0], "трактирщику ауры не помогают")
near(gm, H_, 0)

# ---------------------------------------------------------------- 2. поле боя: расстояние считает сайт, спутники и враг
mid = new_field(gm, cid_, "Арена", w=1400, h=980, name="Арена 20x14.png", publish=True)          # клетка 70 px = 5 фт.
C = lambda cx, cy: {"x": cx * 70 + 35, "y": cy * 70 + 35}          # noqa: E731
(t1,), (t2,), (t3,), (t4,) = (add(gm, mid, [["pc", tor["id"]]], **C(4, 5)), add(gm, mid, [["pc", ela["id"]]], **C(5, 5)), add(gm, mid, [["mon", "srd:goblin"]], **C(3, 5)),
                              add(gm, mid, [["npc", hand]], **C(4, 6)))
J(gm, f"/map/{mid}/combat", action="start", ids=json.dumps([t1, t2, t3, t4]))
pl2.post(f"/campaign/{cid_}/companion/deploy", data={"csrf_token": pl2.t, "ch": ela["id"], "key": "summon-beast"})
pl2.post(f"/campaign/{cid_}/companion/deploy", data={"csrf_token": pl2.t, "ch": ela["id"], "key": "familiar", "ref": "raven"})
beast, raven = q("SELECT * FROM combatants WHERE extra LIKE '%owner%' ORDER BY id")
gm.post(f"/campaign/{cid_}/combat/initiative", data=dict({f"ini_{r['id']}": str(20 - n) for n, r in enumerate(q("SELECT id FROM combatants ORDER BY id"))}, csrf_token=gm.t))
(t5,), (t6,) = add(gm, mid, [["cb", beast["id"]]], **C(5, 6)), add(gm, mid, [["cb", raven["id"]]], **C(4, 7))
B_, R_, G_ = f"en:{beast['id']}", f"en:{raven['id']}", q("SELECT actor FROM vtt_tokens WHERE id=?", (t3,))[0]["actor"]


def put(tid, cx, cy):
    c = C(cx, cy)
    x("UPDATE vtt_tokens SET x=?, y=? WHERE id=?", (c["x"], c["y"], tid))


ok(see(ela, "sv:wis")["bonus_n"] == base["bonus_n"] + 3, "на поле рядом — без кнопки")
ok([sv(k, "wis")["n"] for k in (H_, B_, R_)] == [3, 3, 3], "НПС отряда, призванный зверь и фамильяр — под аурой")
ok(ask(lambda: AU.mate(cid_, G_)) is None and scare(G_)[0], "врагу аура ничего не даёт, хоть он и рядом")
ok(not scare(B_)[0] and not scare(H_)[0], "зверь и НПС испуга не получают")
put(t5, 15, 6)
ok(sv(B_, "wis")["n"] == 0 and not sv(B_, "wis")["notes"] and scare(B_)[0], "зверь ушёл далеко — ауры нет, и подсказки нет")
put(t5, 5, 6)

# спасбросок по области: бонусы готовы, у НПС без характеристик — «?» и прибавка отдельно
post(f"/campaign/{cid_}/action", actor=G_, type="spell", desc="Ужас", econ="free", effect="damage", amount="10", dtype="психическая энергия", gs_on="1", gs_ab="wis", gs_dc="13",
     gs_half="1", cond="frightened", target=[E_, H_, B_, T_])
gs = q("SELECT * FROM group_saves ORDER BY id DESC LIMIT 1")[0]
rows = {r["key"]: r for r in json.loads(gs["data"])["rows"]}
plain = ask(lambda: A.bestiary.save_bonus(A.combat_creature(B_, cid_)["sb"], "wis"))
ok(rows[B_]["bonus"] == plain + 3, f"зверь: {plain} из статблока и +3 от ауры: {rows[B_]['bonus']}")
ok(rows[H_]["bonus"] is None and rows[H_]["plus"] == 3 and "Аура защиты (Торин) +3" in rows[H_]["hint"], f"НПС: свой бонус неизвестен, аура — отдельно: {rows[H_]}")
ok("? +3" in gm.get(f"/campaign/{cid_}/party").get_data(as_text=True), "в таблице спасбросков — «? +3»")
gm.post(f"/gsave/{gs['id']}/roll", data={"csrf_token": gm.t, "row": H_, "d1": "10"}, headers={"X-Requested-With": "fetch"})
r = {r["key"]: r for r in json.loads(q("SELECT data FROM group_saves WHERE id=?", (gs["id"],))[0]["data"])["rows"]}[H_]
ok(r["ok"] is True, f"НПС: 10 + 3 = 13 против Сл 13 — успех: {r}")
gm.post(f"/gsave/{gs['id']}/gm", data={"csrf_token": gm.t, "action": "cancel"})

# скорость, сопротивление урону заклинаний, инициатива — другие клятвы
wear(tor, **{"class": "paladin", "subclass": "ancients", "level": 7, "abilities_base": HERO})


def hurt(key, kind="spell", dt="огонь"):
    j = post(f"/campaign/{cid_}/damage/preview", actor=G_, type=kind, amount="10", dtype=dt, target=key).get_json()
    return j["rows"][key]["total"]


ok([hurt(k) for k in (E_, H_, B_, T_)] == [5, 5, 5, 5], f"«Аура опеки»: урон заклинания вдвое меньше: {[hurt(k) for k in (E_, H_, B_, T_)]}")
ok(hurt(E_, "attack") == 10 and hurt(G_) == 10, "удар оружием и враг — без изменений")
put(t5, 15, 6)
ok(hurt(B_) == 10, "далеко — урон полный")
put(t5, 5, 6)
wear(tor, **{"class": "paladin", "subclass": "watchers", "level": 7, "abilities_base": HERO})
ini = ask(lambda: AU.initiative(A.get_character(ela["id"])))
ok(int(ini) == int(sheet(ela)["calc"]["initiative"]) + 3, f"«Аура стража»: инициатива союзника +3: {ini}")
ok(ask(lambda: AU.initiative(A.get_character(tor["id"]))) == sheet(tor)["calc"]["initiative"], "у самого стража прибавка уже в листе")
wear(tor, **{"class": "paladin", "subclass": "glory", "level": 7, "abilities_base": HERO})


def turn_of(key):
    for _ in range(12):
        gm.post(f"/campaign/{cid_}/combat", data={"csrf_token": gm.t, "action": "next"})
        if gm.get(f"/map/{mid}/state").get_json()["combat"]["turn"] == key:
            return True
    return False


ok(turn_of(E_), "ход дошёл до Элары")
mark = [m for m in state(ela)["marks"] if m.get("sp") == "aura-speed"]
ok(len(mark) == 1 and mark[0]["go"] == "walk:+10" and "Аура рвения (Торин): +10 фт. к скорости" in mark[0]["t"], f"«Аура рвения»: ход начат рядом — +10 фт.: {state(ela)['marks']}")
turn_of(T_)
ok(not [m for m in state(ela)["marks"] if m.get("sp") == "aura-speed"], "ход закончился — прибавки нет")

# без сознания — ауры нет
wear(tor, **{"class": "paladin", "subclass": "devotion", "level": 10, "abilities_base": HERO})
with A.app.app_context():
    s = A.load_char_state(tor["id"])
    s["conditions"] = [{"key": "unconscious", "rounds": None}]
    A.save_char_state(tor["id"], s)
    A.get_db().commit()
ok(see(ela, "sv:wis")["bonus_n"] == base["bonus_n"] and sv(H_, "wis")["n"] == 0 and scare(E_)[0], "паладин без сознания — ауры нет ни у кого")

# варвар, Путь буревестника: сопротивление союзникам по среде и только в ярости
wear(tor, **{"class": "barbarian", "subclass": "storm_herald", "level": 10, "choices": {"storm_env": ["desert"]}})
calm = hurt(E_, "attack")
with A.app.app_context():
    s = A.load_char_state(tor["id"])
    s["toggles"] = {"rage": True}
    A.save_char_state(tor["id"], s)
    A.get_db().commit()
ok(calm == 10 and hurt(E_, "attack") == 5 and hurt(E_, "attack", "холод") == 10, f"«Ограждающая буря»: в ярости союзнику — сопротивление огню: {calm}, {hurt(E_, 'attack')}")

# два паладина: одноимённые ауры не складываются
wear(tor, **{"class": "paladin", "level": 6, "abilities_base": HERO})
wear(ela, **{"class": "paladin", "level": 6, "abilities_base": dict(AB, cha=19)})          # +1 → 20, модификатор +5
one, two = see(tor, "sv:str"), see(ela, "sv:str")
ok(("Аура защиты (Элара) сверх своей", 2) in one["parts"] and sum(v for n, v in one["parts"] if "Аура" in n) == 5, f"у слабого своя +3 и ещё +2 от сильного: {one['parts']}")
ok(sum(v for n, v in two["parts"] if "Аура" in n) == 5, f"у сильного — только своя: {two['parts']}")
ok(sv(H_, "wis")["n"] == 5, "НПС отряда — большая из двух")

# ---------------------------------------------------------------- 3. свой класс: новые поля части «Аура», добавка к урону спутника
own_c = klass("Знаменосец", feats=[feat(1, "Боевой клич", b("aura", who="ally", ft=10, dice="1к4", dt="излучение", conds=["poisoned"], resist=["spell"], speed=5))])
got = does("class", own_c, 1, "Боевой клич")[0]
ok(all(w in got for w in ("+5 фт. к скорости тому, кто начал ход рядом", "сопротивление: урон заклинаний", "иммунитет: отравленный", "+1к4 к урону оружием")), f"предпросмотр: {got}")
wear(tor, **{"class": save("class", own_c), "level": 1})
wear(ela, **{"class": "wizard", "level": 7})
ok(not scare(B_, "poisoned")[0] and scare(tor and T_, "poisoned")[0] and hurt(B_) == 5, "зверь под кличем не отравлен, урон заклинаний вдвое меньше; самому хозяину ничего")
put(t3, 5, 7)
roll = post(f"/campaign/{cid_}/attack/roll", actor=R_, target=G_, src="src-monster=1", d1="19", d2="18", picked="1").get_json()
more = [a for a in roll.get("addons") or [] if "Боевой клич" in a["name"]]
ok(len(more) == 1 and more[0]["dice"] == "1к4" and more[0]["ok"], f"удар ворона: добавка от клича: {more or roll}")
post(f"/campaign/{cid_}/action", actor=R_, type="attack", src_sel="src-monster=1", desc="Клюв", econ="free", effect="damage", amount="1", dtype="колющий",
     atk_id=str(roll["id"]), target=G_, addon=[more[0]["id"]])
ok("Боевой клич (Торин)" in log(6), f"в логе — чья: {log(4)}")

# ---------------------------------------------------------------- 4. окно концентрации: бонус героя — вместе с аурой
wear(tor, **{"class": "paladin", "subclass": "devotion", "level": 10, "abilities_base": HERO})
con = sheet(ela)["calc"]["con_save_n"]
with A.app.app_context():
    s = A.load_char_state(ela["id"])
    s.update(conc={"spell": "Полёт", "rounds": None}, conc_check=10)
    A.save_char_state(ela["id"], s)
    A.get_db().commit()
win = next(c for c in pl2.get("/live").get_json()["checks"] if c.get("hero_id") == ela["id"])
ok(win["bonus"] == con + 3 and win["hint"] == "", f"концентрация: {con} и +3 от ауры: {win['bonus']}")
give = lambda: [f["name"] for f in pl2.get(f"/character/{ela['id']}/roll-extras?kind=save&key=conc").get_json()["flat"]]          # noqa: E731
ok(give() == [], f"и второй раз ту же ауру не предлагают: {give()}")
put(t2, 15, 5)
ok(next(c for c in pl2.get("/live").get_json()["checks"] if c.get("hero_id") == ela["id"])["bonus"] == con, "отошла — бонус свой")
put(t2, 5, 5)
print("ALL OK")
