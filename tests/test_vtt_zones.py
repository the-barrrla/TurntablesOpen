"""Поле: зоны срабатывают сами (turntables/vtt_zones.py). Вход считается раз за ход, начало и конец хода спрашивают по карточке
заклинания, «Шипы» считают футы, «Духовные стражи» не трогают своих; сдвинутая зона — не вход. Просьба — обычный спасбросок
рядом с картой; отмена хода убирает и её. Круг ячейки, срок в раундах, правка Мастера, высота, выключатель."""
from vtt_util import *
import seed  # noqa: F401
from turntables import dnd_data as D
from turntables import vtt_zones as Z

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin, elara = (q("SELECT id FROM characters WHERE name = ?", (n,))[0]["id"] for n in ("Торин", "Элара"))
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
x("UPDATE campaigns SET players_act = 1 WHERE id = ?", (cid,))
SPL = ["moonbeam", "cloud-of-daggers", "spike-growth", "spirit-guardians", "hunger-of-hadar", "black-tentacles", "grease", "web", "fly"]
d = json.loads(q("SELECT data FROM characters WHERE id = ?", (elara,))[0]["data"])
d.update({"class": "wizard", "level": 9, "spell_ids": SPL, "prepared_ids": SPL})
x("UPDATE characters SET data = ? WHERE id = ?", (json.dumps(d, ensure_ascii=False), elara))
mid = new_field(gm, cid, "Зал", w=1400, h=980, name="Зал 20x14.png", publish=True)          # клетка 70 px
C = lambda cx, cy: [cx * 70 + 35, cy * 70 + 35]  # noqa: E731
AOE, TOK = f"/map/{mid}/aoe", f"/map/{mid}/token"
(h1,) = add(gm, mid, [["pc", torin]], *C(2, 6))
(h2,) = add(gm, mid, [["pc", elara]], *C(18, 12))
(g1,) = add(gm, mid, [["mon", "srd:goblin"]], *C(15, 2))
(g2,) = add(gm, mid, [["mon", "srd:goblin"]], *C(17, 2))
J(gm, f"/map/{mid}/combat", action="start", ids=json.dumps([h1, h2, g1, g2]))
rows = {r["name"]: r["id"] for r in q("SELECT * FROM combatants")}
n1, n2 = tokens(gm, mid)[g1]["name"], tokens(gm, mid)[g2]["name"]
G1, G2, T, E = f"en:{rows[n1]}", f"en:{rows[n2]}", f"pc:{torin}", f"pc:{elara}"
gm.post(f"/campaign/{cid}/combat/initiative", data={"csrf_token": gm.t, f"ini_{rows['Торин']}": "18", f"ini_{rows['Элара']}": "15", f"ini_{rows[n1]}": "9", f"ini_{rows[n2]}": "5"})
with A.app.test_request_context():
    DC = A.load_characters("c.id = ?", (elara,))[0]["calc"]["spell"]["dc"]

aoes = lambda c=gm: {o["id"]: o for o in state(c, mid).get_json()["aoes"]}  # noqa: E731
turn = lambda **f: gm.post(f"/campaign/{cid}/combat", data=dict({"csrf_token": gm.t, "action": "next"}, **f))  # noqa: E731
now = lambda: (lambda c: (c["round"], c["turn"]))(q("SELECT * FROM combats")[0])  # noqa: E731
conc = lambda sp, **k: gm.post(f"/character/{elara}/track", data={"csrf_token": gm.t, "op": "conc_start", "spell": sp, "rounds": "10"})  # noqa: E731


def asked():
    """Открытые просьбы зон: [(подпись, кто, спасбросок, Сл, урон)]."""
    out = []
    for r in q("SELECT * FROM group_saves WHERE status = 'open' ORDER BY id"):
        z = json.loads(r["data"])
        if z.get("zone"):
            out.append((z["label"], [w["key"] for w in z["rows"]], "" if z.get("nosave") else z["ab"], z["dc"], [n["dice"] for n in z.get("need") or []]))
    return out


def clear():
    x("UPDATE group_saves SET status = 'applied' WHERE status = 'open'")


def to_turn(i):
    """Новый ход участника номер i по инициативе; просьбы по дороге не считаются."""
    for _ in range(8):
        turn()
        if now()[1] == i:
            break
    assert now()[1] == i, now()
    clear()
    x("UPDATE combatants SET econ = '{}'")


def held(on):
    """Торин опутан."""
    with A.app.test_request_context():
        s = A.load_char_state(torin)
        s["conditions"] = [{"key": "restrained", "rounds": None}] if on else []
        A.save_char_state(torin, s)
        A.bump(cid)
        A.get_db().commit()


def put(tid, *c):
    t = tokens(gm, mid)[tid]
    assert J(gm, TOK, action="move", ids=json.dumps([tid]), to=json.dumps({tid: C(*c)}), free="1", base=str(t["rev"]))["ok"]


def mv(c, tid, *to, **kw):
    t = tokens(gm, mid)[tid]
    return J(c, TOK, action="move", ids=json.dumps([tid]), to=json.dumps({tid: C(*to)}), path="[]", base=str(t["rev"]), **kw)


def zone(sp, t="sphere", cx=6, cy=6, size=5, **kw):
    """Зона Элары у клетки (cx, cy): сфера — от пересечения справа снизу от неё."""
    return J(gm, AOE, action="add", sp=sp, t=t, x=str(cx * 70 + 70), y=str(cy * 70 + 70), size=str(size), actor=E, **kw)["id"]


# ---------- таблица срабатываний совпадает с текстом карточек ----------
bad = [s for s in Z.RULES if s not in D.SPELLS_BY_ID or not set(Z.RULES[s]["when"]) <= set(Z.WHEN)]
ok(not bad, f"все заклинания таблицы есть в справочнике: {bad}")
off = {s: (Z.RULES[s]["when"], Z.derive(D.SPELLS_BY_ID[s]["desc"])) for s in Z.RULES if set(Z.RULES[s]["when"]) != set(Z.derive(D.SPELLS_BY_ID[s]["desc"]))}
ok(not off, f"моменты в таблице те же, что в описаниях: {off}")

# ---------- «Лунный луч»: вход и начало хода ----------
conc("Лунный луч")
to_turn(0)
mb = zone("moonbeam", "cylinder")
ok(asked() == [], "зону поставили — это не вход")
r = J(gm, AOE, action="targets", id=mb)["rule"]
ok(r["when"] == ["enter", "start"] and (r["ab"], r["dc"], r["dice"], r["dt"], r["half"]) == ("con", DC, "2к10", "radiant", True)
   and r["line"] == f"вход и начало хода · ТЕЛ, Сл {DC} · 2к10 излучением, спасся — половина", f"плашка: {r}")
ok("rule" not in J(pl, AOE, action="targets", id=mb), "игроку чисел зоны не отдают")
j = mv(pl, h1, 6, 6)
ok(j["ok"] and asked() == [("Лунный луч: вход", [T], "con", DC, ["2к10"])], f"герой вошёл — просьба о спасброске: {asked()}")
ok(j["move"]["zones"] == [{"name": "Лунный луч", "dmg": ""}] and not j["move"].get("hints"), "игроку сказано, что это за зона")
w = [p for p in pl.get("/live").get_json()["prompts"] if p.get("type") == "gsave"]
ok(len(w) == 1 and w[0]["dc"] == DC and w[0]["label"] == "Лунный луч: вход", "у героя окно спасброска")
ok("2к10" in gm.get(f"/map/{mid}/saves").get_data(as_text=True), "у Мастера строка в списке с полем урона")
mv(pl, h1, 4, 6), mv(pl, h1, 6, 6)
ok(len(asked()) == 1, "вышел и вошёл в тот же ход — второй раз не считается")
turn()
ok(len(asked()) == 1, "конец хода «Лунный луч» не волнует")
clear()
to_turn(3)
turn()
ok([a_[0] for a_ in asked()] == ["Лунный луч: начало хода"], f"начал ход внутри — спросили снова: {asked()}")
n = now()
gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})
ok(now() != n and asked() == [], "«Отменить» смену хода убирает и просьбу")
gm.post(f"/campaign/{cid}/redo", data={"csrf_token": gm.t})
ok(now() == n and len(asked()) == 1, "повтор её возвращает")

# ---------- отмена хода фишки ----------
clear()
put(h1, 2, 6)
ok(asked() == [], "Мастер переставил фишку в сторону — тихо")
to_turn(0)
mv(pl, h1, 6, 6)
ok(len(asked()) == 1 and J(pl, f"/map/{mid}/undo")["ok"] and asked() == [], "игрок отменил свой ход — просьбы нет")
ok(J(gm, f"/map/{mid}/redo")["ok"] and len(asked()) == 1, "повторили ход — просьба вернулась")

# ---------- толчок и телепорт («Без счёта»), ход по заявке ----------
clear()
put(h1, 2, 6)
to_turn(3)
t = tokens(gm, mid)[h1]
j = J(gm, TOK, action="move", ids=json.dumps([h1]), to=json.dumps({h1: C(10, 6)}), free="1", base=str(t["rev"]))
ok(asked() == [], "телепорт через луч насквозь — не вход")
j = mv(gm, h1, 6, 6, free="1")
ok([(a_[0], a_[1]) for a_ in asked()] == [("Лунный луч: вход", [T])] and not j["move"].get("hints"), f"втолкнули в луч — вход: {asked()}")
clear()
x("UPDATE campaigns SET vtt = ? WHERE id = ?", (json.dumps({"player_moves": "request"}), cid))
put(h1, 2, 6)
to_turn(0)
rid = mv(pl, h1, 6, 6)["request"]
ok(asked() == [], "заявка на ход — ещё не вход")
J(gm, f"/map/{mid}/request", action="ok", id=str(rid))
ok([a_[0] for a_ in asked()] == ["Лунный луч: вход"], f"Мастер принял заявку — вошёл: {asked()}")
ok(J(gm, f"/map/{mid}/undo")["ok"] and asked() == [], "отмена принятого хода убирает просьбу")
x("UPDATE campaigns SET vtt = '{}' WHERE id = ?", (cid,))

# ---------- сдвинули зону; зона уехала ----------
clear()
J(gm, AOE, action="edit", id=mb, x=str(15 * 70 + 70), y=str(2 * 70 + 70))
ok(asked() == [], "зону сдвинули на гоблинов — это не вход")
to_turn(0)
turn(), turn()
ok([(a_[0], a_[1]) for a_ in asked()] == [("Лунный луч: начало хода", [G1])], f"первый гоблин начал в ней ход: {asked()}")
clear()
put(g1, 10, 2), put(g2, 11, 2)
j = J(gm, TOK, action="move", ids=json.dumps([g1, g2]), to=json.dumps({g1: C(15, 2), g2: C(16, 2)}))
ok(len(asked()) == 1 and set(asked()[0][1]) == {G1, G2}, f"вошли двое сразу — одна просьба на двоих: {asked()}")
clear()

# ---------- круг ячейки: урон растёт ----------
with A.app.test_request_context():
    s = A.load_char_state(elara)
    s["conc"]["lvl"] = 4
    A.save_char_state(elara, s)
    A.get_db().commit()
ok(J(gm, AOE, action="targets", id=mb)["rule"]["dice"] == "4к10", "«Лунный луч» четвёртым кругом — 4к10")
gm.post(f"/campaign/{cid}/action", data={"csrf_token": gm.t, "actor": E, "type": "spell", "src_spell": "moonbeam", "src_sel": "src-spell=moonbeam", "slot": "3", "econ": "action", "effect": "none",
                                         "conc": "1", "conc_spell": "Лунный луч", "conc_rounds": "10"})
with A.app.test_request_context():
    ok(A.load_char_state(elara)["conc"].get("lvl") == 3, "«Действие» запоминает круг ячейки вместе с концентрацией")
ok(J(gm, AOE, action="targets", id=mb)["rule"]["dice"] == "3к10", "и зона считает по нему")

# ---------- «Облако кинжалов»: урон без спасброска ----------
conc("Облако кинжалов")
ok(mb not in aoes(), "концентрация ушла — луч погас")
put(h1, 2, 6)
to_turn(0)
cd = J(gm, AOE, action="add", sp="cloud-of-daggers", t="cube", x=str(6 * 70), y=str(6 * 70 + 35), size="5", a="0", actor=E)["id"]
j = mv(pl, h1, 6, 6)
ok(asked() == [("Облако кинжалов: вход", [T], "", 0, ["4к4"])] and j["move"]["zones"] == [{"name": "Облако кинжалов", "dmg": "4к4 рубящего"}], f"спасброска нет, урон впишет Мастер: {asked()} {j['move']}")
ok(not [p for p in pl.get("/live").get_json()["prompts"] if p.get("type") == "gsave"], "у героя окна спасброска нет")
gid = q("SELECT id FROM group_saves WHERE status = 'open'")[0]["id"]
hp0 = json.loads(q("SELECT data FROM character_state WHERE character_id = ?", (torin,))[0]["data"]).get("hp")
P(gm, f"/gsave/{gid}/gm", action="apply", need_0="7")
hp1 = json.loads(q("SELECT data FROM character_state WHERE character_id = ?", (torin,))[0]["data"]).get("hp")
ok(asked() == [] and hp1 is not None and (hp0 is None or hp0 - hp1 == 7) and cd in aoes(), f"урон прошёл, зона осталась: {hp0} → {hp1}")

# ---------- «Шипы»: футы ----------
conc("Шипы")
put(h1, 2, 6)
to_turn(0)
sg = zone("spike-growth", size=10)
j = mv(pl, h1, 6, 6)
ok(asked() == [("Шипы: 10 фт. внутри", [T], "", 0, ["4к4"])], f"две клетки внутри — 4к4: {asked()}")
clear()
j = mv(pl, h1, 7, 6)
ok(asked() == [("Шипы: 5 фт. внутри", [T], "", 0, ["2к4"])], "ещё шаг внутри — ещё 2к4")
clear()
J(gm, AOE, action="del", id=sg)

# ---------- «Духовные стражи»: только враги, заклинателя не трогают ----------
conc("Духовные стражи")
sg = next(i for i, o in aoes().items() if o["name"] == "Духовные стражи")
put(h1, 2, 6), put(g1, 2, 2)
to_turn(0)
mv(gm, h1, 6, 6)
put(h2, 10, 6)
clear()
mv(gm, h1, 7, 6)
ok(asked() == [], "союзник в круге — тихо")
to_turn(1)
ok(asked() == [], "и сам заклинатель не задет")
to_turn(2)
mv(gm, g1, 8, 4)
ok([(a_[0], a_[1], a_[2]) for a_ in asked()] == [("Духовные стражи: вход", [G1], "wis")], f"враг вошёл в круг: {asked()}")
clear()

# ---------- «Голод Хадара»: у начала и конца хода свои числа ----------
conc("Голод Хадара")
put(h2, 18, 12), put(h1, 6, 6), put(g1, 2, 2)
to_turn(3)
hh = zone("hunger-of-hadar", size=10)
r = J(gm, AOE, action="targets", id=hh)["rule"]
ok(r["when"] == ["start", "end"] and r["split"], "у «Голода Хадара» два разных срабатывания")
turn()
ok(asked() == [("Голод Хадара: начало хода", [T], "", 0, ["2к6"])], f"начало хода — 2к6 холодом без спасброска: {asked()}")
clear()
turn()
ok(asked() == [("Голод Хадара: конец хода", [T], "dex", DC, ["2к6"])], f"конец хода — спасбросок Ловкости: {asked()}")
clear()

# ---------- «Чёрные щупальца»: опутанный спасбросок не бросает ----------
conc("Эвардовы чёрные щупальца")
bt = J(gm, AOE, action="add", sp="black-tentacles", t="cube", x=str(5 * 70), y=str(6 * 70 + 35), size="20", a="0", actor=E)["id"]
to_turn(3)
turn()
z = json.loads(q("SELECT data FROM group_saves WHERE status = 'open'")[0]["data"])
ok(z["ab"] == "dex" and z["cond"] == "restrained" and not z.get("nosave"), "свободный — спасбросок и «Опутанный» при провале")
clear()
held(True)
to_turn(3)
turn()
ok(asked() == [("Эвардовы чёрные щупальца: начало хода", [T], "", 0, ["3к6"])], f"уже опутанный — сразу урон: {asked()}")
clear()
held(False)
J(gm, AOE, action="del", id=bt)

# ---------- срок в раундах: «Скольжение» — 10, у своей зоны — сколько задал Мастер ----------
to_turn(0)
gr = J(gm, AOE, action="add", sp="grease", t="cube", x=str(10 * 70), y=str(10 * 70 + 35), size="10", a="0", actor=E)["id"]
ok(aoes()[gr]["zone"]["left"] == 10 and aoes(pl)[gr]["zone"] == {"left": 10}, "«Скольжение» — 10 раундов, видно всем")
fire = J(gm, AOE, action="add", t="sphere", x="700", y="420", size="10", name="Горящее масло")["id"]
do = {"when": ["enter", "end"], "ab": "", "dice": "2d6", "dt": "fire", "half": 0, "cond": "", "dc": ""}
ok(J(gm, AOE, action="edit", id=fire, zone="1", rounds="2", do=json.dumps(do))["ok"] and aoes()[fire]["zone"]["left"] == 2, "нарисованной зоне Мастер задал срок и урон")
r = J(gm, AOE, action="targets", id=fire)["rule"]
ok(r["line"] == "вход и конец хода · без спасброска · 2к6 огнём" and r["ok"], f"словами: {r['line']}")
ok(P(gm, AOE, action="edit", id=fire, zone="1", do=json.dumps(dict(do, dice="много"))).status_code == 400 and P(gm, AOE, action="edit", id=fire, zone="1", rounds="500").status_code == 400, "ерунду не принимает")
put(h1, 9, 5)
clear()
turn()
ok(asked() == [("Горящее масло: конец хода", [T], "", 0, ["2к6"])], f"закончил ход в огне: {asked()}")
clear()
turn(), turn(), turn()
ok(aoes()[fire]["zone"]["left"] == 1 and aoes()[gr]["zone"]["left"] == 9, "прошёл раунд — осталось 1 и 9")
s0 = state(gm, mid).get_json()
n = 0
while fire in aoes() and n < 6:
    turn()
    n += 1
ok(n == 4 and gr in aoes() and now()[1] == 0, f"ещё раунд — огонь погас к ходу, на котором зажжён ({n})")
gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})
ok(aoes()[gr]["zone"]["left"] == 9, "отмена хода возвращает и срок")
gm.post(f"/campaign/{cid}/redo", data={"csrf_token": gm.t})
clear()

# ---------- правка Мастера поверх заклинания ----------
conc("Лунный луч")
put(h1, 2, 6)
to_turn(0)
mb = zone("moonbeam", "cylinder")
J(gm, AOE, action="edit", id=mb, zone="1", do=json.dumps({"when": ["enter"], "ab": "con", "dc": 20, "dice": "3к10", "dt": "radiant", "half": 1, "cond": ""}))
p = json.loads(q("SELECT props FROM vtt_shapes WHERE id = ?", (mb,))[0]["props"])["zone"]["do"]
ok(p == {"when": ["enter"], "dc": 20, "dice": "3к10"}, f"хранится только отличие от заклинания: {p}")
mv(pl, h1, 6, 6)
ok(asked() == [("Лунный луч: вход", [T], "con", 20, ["3к10"])], "спрашивает по правке")
clear()
to_turn(3)
turn()
ok(asked() == [], "«начало хода» Мастер снял — тихо")

# ---------- высота ----------
put(h1, 2, 6)
J(gm, TOK, action="high", ids=json.dumps([h1]), elev="60")
put(h1, 6, 6)
ok(asked() == [], "над лучом (40 фт.) — не задет")
J(gm, TOK, action="high", ids=json.dumps([h1]), elev="20")
ok([a_[0] for a_ in asked()] == ["Лунный луч: вход"], f"опустился в луч — вошёл: {asked()}")
ok(J(gm, f"/map/{mid}/undo")["ok"] and asked() == [], "отмена высоты убирает и просьбу")
J(gm, TOK, action="high", ids=json.dumps([h1]), elev="0")
clear()

# ---------- Сл неизвестна; выключатель ----------
J(gm, AOE, action="del", id=mb)
put(h1, 2, 6)
to_turn(0)
raw = J(gm, AOE, action="add", sp="moonbeam", t="cylinder", x="490", y="490", size="5")["id"]
ok("Сл не указана" in J(gm, AOE, action="targets", id=raw)["rule"]["line"] and not J(gm, AOE, action="targets", id=raw)["rule"]["ok"], "без заклинателя Сл неизвестна")
j = mv(gm, h1, 6, 6)
ok(asked() == [] and any("вошёл в зону «Лунный луч»" in h for h in j["move"].get("hints", [])), "тогда — подсказка словами, как раньше")
J(gm, AOE, action="del", id=raw)
put(h1, 2, 6)
x("UPDATE campaigns SET vtt = ? WHERE id = ?", (json.dumps({"zones_auto": False}), cid))
mb = zone("moonbeam", "cylinder")
j = mv(gm, h1, 6, 6)
ok(asked() == [] and any("вошёл в зону «Лунный луч», " in h for h in j["move"].get("hints", [])), "выключено в настройках — только подсказка")
turn(), turn(), turn(), turn()
ok(asked() == [], "и ходы молчат")
x("UPDATE campaigns SET vtt = '{}' WHERE id = ?", (cid,))
print("ALL OK")
