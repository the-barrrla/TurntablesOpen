"""Поле: полёт, плавание, лазание, копание — скорости героя те же, что в «Моём ходе»; летящему не мешают местность, низкие преграды,
стоящие на земле и ловушки; плавание и лазание без своей скорости — фут за два; падение; «летит» видят все, а футы врага — только Мастер."""
from vtt_util import *
import seed

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
x("UPDATE campaigns SET combat_rules = ? WHERE id = ?", ('{"group_turns": false}', cid))
uid = {r["username"]: r["id"] for r in q("SELECT id, username FROM users")}
AB = {"str": 10, "dex": 14, "con": 14, "int": 10, "wis": 14, "cha": 10}
bird = seed.char("Аэль", uid["pl"], {"class": "rogue", "level": 3, "race": "aarakocra", "abilities_base": AB})          # ходьба 25, полёт 50
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]                                                       # эльф: 30, своих других скоростей нет
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
x("UPDATE campaigns SET players_act = 1 WHERE id = ?", (cid,))
mid = new_field(gm, cid, "Ущелье", w=1400, h=980, name="Ущелье 20x14.png", publish=True)
C = lambda cx, cy: [cx * 70 + 35, cy * 70 + 35]  # noqa: E731
b, e = add(gm, mid, [["pc", bird]], *C(2, 2)) + add(gm, mid, [["pc", elara]], *C(2, 12))
(gob,) = add(gm, mid, [["mon", "srd:goblin"]], *C(17, 12))
(harpy,) = add(gm, mid, [["mon", "srd:harpy"]], *C(17, 10))
KEY, TOK = f"pc:{bird}", f"/map/{mid}/token"


def T(tid, c=None):
    return tokens(c or gm, mid)[tid]


def mv(c, tid, cell, path=None, **kw):
    return P(c, TOK, action="move", ids=json.dumps([tid]), to=json.dumps({tid: C(*cell)}), path=json.dumps([C(*p) for p in (path or [])]), base=str(T(tid)["rev"]), **kw)


def act(c, tid, what, **kw):
    return P(c, TOK, action=what, ids=json.dumps([tid]), **kw)


def way(tid, k):
    return next((w for w in T(tid)["mv"]["ways"] if w["k"] == k), None)


def panel():
    return pl.get(f"/campaign/{cid}/turn/panel?actor={KEY}").get_json()["econ"]["move"]


def put(tid, cell):
    assert mv(gm, tid, cell, free="1").status_code == 200


def label():
    return q("SELECT label FROM vtt_ops WHERE map_id = ? AND kind IN ('move','edit') ORDER BY id DESC LIMIT 1", (mid,))[0]["label"]


def prone(on):
    gm.post(f"/character/{bird}/track", data={"csrf_token": gm.t, "op": "effects", "cond": ["prone"] if on else []})


def turn():
    """Крутит бой до нового хода Аэля: потраченное — с нуля."""
    for _ in range(4):
        gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})
        if T(b)["mv"]["turn"]:
            return


# ---------- какие скорости видит герой ----------
m = T(b)["mv"]
ok((m["mode"], m["speed"], m["modes"]) == ("walk", 25, ["walk", "fly"]) and way(b, "fly")["ft"] == 50, "на поле у героя все его скорости: ходьба 25, полёт 50")
ok((way(b, "swim")["cost"], way(b, "climb")["cost"], way(b, "burrow")) == (2, 2, None), "плыть и лезть может каждый — фут за два; копать нечем")
ok(T(e)["mv"]["modes"] == ["walk"] and "air" not in T(e), "кто только ходит — одна своя скорость")

# ---------- бой: полёт по местности ----------
J(gm, f"/map/{mid}/combat", action="start", ids=json.dumps([b, e, gob]))
rows = {r["name"]: r["id"] for r in q("SELECT * FROM combatants")}
gm.post(f"/campaign/{cid}/combat/initiative", data={"csrf_token": gm.t, f"ini_{rows['Аэль']}": "20", f"ini_{rows['Элара']}": "15", f"ini_{rows['Гоблин']}": "9"})
for kind, col in (("difficult", 4), ("water", 5), ("ice", 6), ("pit", 7), ("deep", 8)):
    J(gm, f"/map/{mid}/shape", action="terrain", kind=kind, add=json.dumps([[col, y] for y in range(10)]))
ok(mv(pl, b, (3, 2)).get_json()["move"]["ft"] == 5 and T(b)["mv"]["left"] == 20, "шаг пешком — 5 фт.")
ok(act(pl, b, "mode", mode="fly").status_code == 200 and (T(b)["mv"]["left"], T(b)["mv"]["max"]) == (45, 50), "взлетел посреди хода: из полёта вычтено уже пройденное")
ok(T(b)["air"] == "fly" and T(b, pl2)["air"] == "fly", "«летит» видят все")
ok(panel()["mode"] == "fly" and panel()["ft"] == 45, "и в «Моём ходе» — тот же полёт и тот же остаток")
r = mv(pl, b, (9, 2))
ok(r.get_json()["move"]["ft"] == 30 and T(b)["mv"]["left"] == 15, "над грязью, водой, льдом, обрывом и глубиной — просто 6 клеток, 30 фт.")
ok("⚠" not in label(), f"летящему ни льда, ни обрыва, ни воды: {label()}")
ok(panel()["moved"] == 35, "«Мой ход» знает все 35 потраченных футов")
ok(J(pl, f"/map/{mid}/undo")["ok"] and T(b)["mv"]["left"] == 45 and panel()["moved"] == 5, "отмена шага возвращает футы и на поле, и в панель")
act(pl, b, "mode", mode="walk")
j = mv(gm, b, (9, 2)).get_json()["move"]
ok(j["ft"] == 50 and len(j["hints"]) == 3, f"пешком там же: грязь, вода, лёд и глубина стоят вдвое — 50 фт.; лёд, обрыв и глубина — подсказками: {j}")
J(gm, f"/map/{mid}/undo")
r = P(pl, f"/campaign/{cid}/turn/move", actor=KEY, op="mode", mode="fly")
ok(r.status_code == 200 and T(b)["mv"]["mode"] == "fly" and T(b)["air"] == "fly", "полёт, выбранный в «Моём ходе», виден на поле")

# ---------- подсветка «куда дойдёт» считается отдельно от хода: сверяем их у каждого способа ----------
def lit():
    return {tuple(z) for z in pl.get(f"/map/{mid}/reach?t={b}").get_json()["near"]}


def cost(cell):
    ft = mv(gm, b, cell).get_json()["move"]["ft"]
    J(gm, f"/map/{mid}/undo")
    return ft


areas = {}
for k in ("walk", "swim", "climb", "fly"):
    s0 = state(pl, mid).get_json()
    P(pl, f"/campaign/{cid}/turn/move", actor=KEY, op="mode", mode=k)
    s1, left, areas[k] = state(pl, mid).get_json(), T(b)["mv"]["left"], lit()
    ok((s0["rev"], s0["lv"]) != (s1["rev"], s1["lv"]), f"{k}: смена способа доходит до поля — подсветка спросит клетки заново")
    cells = [(cx, cy) for cy in ((2, 5, 11) if k == "fly" else (2,)) for cx in range(20) if (cx, cy) != (3, 2)]
    wrong = [(z, ft) for z in cells for ft in [cost(z)] if (ft <= left) != (z in areas[k])]
    ok(not wrong, f"{k}: подсвечено ровно то, на что хватает {left} фт.: {wrong}")
ok((12, 2) in areas["fly"] and (12, 2) not in areas["walk"] and len(areas["swim"]) < len(areas["walk"]) < len(areas["fly"]), "полёт достаёт за грязь, воду и обрыв, вплавь по суше — ближе, чем пешком")

# ---------- плавание: своё и «фут за два» ----------
turn()
put(b, (8, 2))
act(pl, b, "mode", mode="swim")
ok((T(b)["mv"]["speed"], T(b)["mv"]["extra"], T(b)["air"]) == (25, 1, "swim"), "плыть без своей скорости: ходьба, фут за два")
ok(mv(pl, b, (8, 3)).get_json()["move"]["ft"] == 10, "клетка глубокой воды вплавь — 10 фт., а не 15")
act(pl, b, "mode", mode="walk")
ok(mv(pl, b, (8, 4)).get_json()["move"]["ft"] == 10, "и пешком в глубокую воду — те же 10")
ok(act(pl, b, "mode", mode="burrow").status_code == 400, "копать не умеет — отказ")

# ---------- существа: над стоящими — свободно, с летящим — тесно ----------
turn()
put(b, (11, 11)), put(gob, (12, 11))
ok(mv(pl, b, (13, 11)).get_json()["code"] == "blocked", "пешком сквозь врага не пройти")
act(pl, b, "mode", mode="fly")
ok(mv(pl, b, (12, 11)).get_json()["code"] == "occupied", "но и летящий не может встать в занятую клетку")
ok(mv(pl, b, (13, 11)).get_json()["move"]["ft"] == 10, "а пролететь над врагом — можно, без доплаты")
put(b, (11, 11)), put(gob, (17, 12)), put(harpy, (12, 11))
act(gm, harpy, "mode", mode="fly")
ok(mv(pl, b, (13, 11)).get_json()["code"] == "blocked", "враг тоже летит — мешает, как на земле")
seen = T(harpy, pl)
ok(seen["air"] == "fly" and "mv" not in seen and "speed" not in seen, "игрок видит, что враг летит, но не его футы")
put(harpy, (17, 10))

# ---------- низкая преграда и ловушка ----------
turn()
put(b, (11, 5))
(low,) = J(gm, f"/map/{mid}/wall", action="add", segs=json.dumps([[12 * 70, 5 * 70, 12 * 70, 6 * 70]]))["ids"]
J(gm, f"/map/{mid}/wall", action="edit", ids=json.dumps([low]), kind="low")
trap = J(gm, f"/map/{mid}/secret", action="add", kind="trap", cells=json.dumps([[13, 5]]), name="Плита", dc="40", effect="2к10")["id"]
armed = lambda: next(o for o in state(gm, mid).get_json()["secrets"] if o["id"] == trap)["state"] == "armed"  # noqa: E731
r = mv(pl, b, (14, 5)).get_json()
ok(r["move"] == {"ft": 15, "left": 35, "over": 0} and armed(), f"через парапет и над ловушкой: 15 фт., ловушка цела, игроку ни слова: {r['move']}")
ok("«Плита» внизу: пролетает над ней" in label(), "а Мастеру — подсказка")
turn()
put(b, (11, 5))
act(pl, b, "mode", mode="walk")
r = mv(pl, b, (14, 5)).get_json()
ok(r["move"].get("trap") == "Плита" and r["move"]["ft"] == 15 and not armed(), "пешком: через парапет — вдвое, а ловушка сработала")

# ---------- падение ----------
turn()
put(b, (11, 8))
act(pl, b, "mode", mode="fly")
ok(T(b)["mv"]["fall"] == "", "летит — не падает")
prone(True)
m = T(b)["mv"]
ok(m["fall"] == "сбили с ног" and (m["mode"], m["extra"]) == ("walk", 1) and "air" not in T(b), "сбили с ног в воздухе — падает, дальше ползком")
pan = panel()
ok((pan["lost"], pan["mode"]) == ("сбили с ног", "walk") and all(w["left"] == way(b, w["k"])["left"] for w in pan["modes"] if not w["off"]), "«Мой ход» говорит то же, и числа на плитках те же")
ok(m["stand"] == 12 and act(pl, b, "stand").status_code == 200, "встать — половина ходьбы, не полёта")
m = T(b)["mv"]
ok((m["mode"], m["left"], m["fall"]) == ("walk", 13, ""), "встал уже на земле")
act(pl, b, "mode", mode="fly")
s0 = state(gm, mid).get_json()
act(pl, b, "prone")
ok((T(b)["mv"]["mode"], T(b)["mv"]["fall"]) == ("walk", ""), "упал сам — на земле")
ok(any("летел и упал" in al for al in state(gm, mid, **poll(s0)).get_json().get("alerts", [])), "Мастеру — напоминание об уроне от падения")
prone(False)
act(pl, b, "mode", mode="fly")
gm.post(f"/character/{bird}/track", data={"csrf_token": gm.t, "op": "effects", "cond": ["grappled"]})
m = T(b)["mv"]
ok((m["max"], m["reason"], m["fall"]) == (0, "схвачен", "схвачен"), "схватили в воздухе — скорость 0 и падение")
ok(act(gm, b, "mode", mode="walk").status_code == 200 and T(b)["mv"]["fall"] == "", "«Уже на земле» убирает предупреждение")
gm.post(f"/character/{bird}/track", data={"csrf_token": gm.t, "op": "effects"})

# ---------- полёт на время: пришёл и кончился ----------
hand = lambda **kw: P(gm, f"/campaign/{cid}/turn/move", actor=f"pc:{elara}", **kw)  # noqa: E731
ok(hand(op="give", kind="fly", ft="60", mins="10").status_code == 200 and way(e, "fly")["ft"] == 60, "зелье дало полёт — он сразу есть и на поле")
act(gm, e, "mode", mode="fly")
ok(T(e)["air"] == "fly" and T(e)["mv"]["speed"] == 60, "летит на 60")
hand(op="drop", sp="hand:fly")
ok(T(e)["mv"]["fall"] == "полёт закончился" and T(e)["mv"]["mode"] == "walk" and "air" not in T(e), "зелье кончилось — «падает: полёт закончился»")
ok(gm.get(f"/campaign/{cid}/turn/panel?actor=pc:{elara}").get_json()["econ"]["move"]["lost"] == "полёт закончился", "и в «Моём ходе»")
ok(act(gm, e, "mode", mode="walk").status_code == 200 and T(e)["mv"]["fall"] == "", "отметили, что на земле")

# ---------- «Свобода передвижения» ----------
with A.app.test_request_context():
    s = A.load_char_state(elara)
    s.setdefault("marks", []).append({"k": "other", "t": "«Свобода передвижения»", "go": "all:easy", "rounds": 100})
    A.save_char_state(elara, s)
    A.bump(cid)
    A.get_db().commit()
put(e, (3, 4))
ok(T(e)["mv"]["easy"] is True and mv(gm, e, (7, 4)).get_json()["move"]["ft"] == 20, "«Свобода передвижения»: по грязи, воде и льду — без доплаты")

# ---------- кто не ходит вовсе ----------
(arch,) = add(gm, mid, [["mon", "srd:lantern-archon"]], *C(18, 3))
t = T(arch)
ok((t["mv"]["mode"], t["mv"]["speed"], t["air"], way(arch, "fly")["hover"]) == ("fly", 60, "fly", True), "архонт-светоч только летает — и летит с самого начала, парит")
ok(T(arch, pl)["air"] == "fly" and '"ways"' not in json.dumps({k: v for k, v in tokens(pl, mid).items() if v["kind"] != "pc"}), "игрок видит полёт, но не скорости врагов")
tv = tv_client(gm)
ok(T(arch, tv)["air"] == "fly", "на ТВ тоже летит")
print("ALL OK")
