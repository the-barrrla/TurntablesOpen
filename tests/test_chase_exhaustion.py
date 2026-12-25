"""Погоня и истощение: со второго уровня скорость вдвое меньше, на пятом — ноль (Книга игрока, с. 291).

Раньше сайт считал уровни и выводил из погони на пятом, а шаг «Ход» и «Рывок» оставался прежним на 2, 3 и 4 уровнях (RC-16).
Проверяется и погоня на «Отряде», и погоня на поле: у героя, который уже пришёл уставшим, и у существа, уставшего в погоне."""
import sys

from vtt_util import *
import seed  # noqa: F401

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from turntables import chase_rules as CR  # noqa: E402

ok([CR.tired(25, e) for e in range(7)] == [25, 25, 12, 12, 12, 0, 0], f"скорость 25 по уровням истощения: {[CR.tired(25, e) for e in range(7)]}")
ok(CR.pace({"speed": 30}) == 30 and CR.pace({"speed": 30, "exh": 3}) == 15, "шаг участника — его скорость с поправкой на истощение")
ok([m["ft"] for m in CR.modes({"ways": {"walk": 20, "fly": 40}, "mode": "walk", "exh": 2})] == [10, 20], "плитки «чем движется» показывают уже уменьшенные скорости")

gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/character/{torin}/track", data={"csrf_token": gm.t, "op": "exhaustion", "value": "2"})
st = lambda: json.loads(q("SELECT data FROM character_state WHERE character_id=?", (torin,))[0]["data"])      # noqa: E731
ok(st()["exhaustion"] == 2, f"Торин пришёл с истощением 2: {st()['exhaustion']}")

# ---------------------------------------------------------------- погоня на «Отряде»
chase = lambda: json.loads((q("SELECT data FROM chases WHERE campaign_id=?", (cid,)) or [{"data": "null"}])[0]["data"])      # noqa: E731
run = lambda name: next(r for r in chase()["runners"] if r["name"].startswith(name))      # noqa: E731
act = lambda name, action, **kw: gm.post(f"/campaign/{cid}/chase", data=dict({"csrf_token": gm.t, "action": action, "id": str(run(name)["id"])}, **kw))      # noqa: E731
gm.post(f"/campaign/{cid}/chase", data={"csrf_token": gm.t, "action": "start", "pc": str(torin), f"side_pc_{torin}": "quarry", "foe_name": ["Гоблин"], "foe_count": ["1"],
                                         "foe_side": ["pursuer"], "gap": "40", "terrain": "wild"})
t = run("Торин")
ok(t["speed"] == 25 and t["exh"] == 2 and CR.pace(t) == 12, f"скорость Торина 25, истощение 2 — шаг 12: {t['speed']}, {t['exh']}")
page = gm.get(f"/campaign/{cid}/party").get_data(as_text=True)
row = page.split("chase-list", 1)[1].split("Торин", 1)[1].split("</li>", 1)[0]
ok("Ход 12" in row and "Ход 25" not in row, "на кнопке Мастера — уже уменьшенный шаг: «Ход 12»")
ok("истощение 2: скорость вдвое меньше" in row, "и в строке сказано, почему")
mine = pl.get(f"/campaign/{cid}/party").get_data(as_text=True)
ok("истощение 2: скорость вдвое меньше" in mine, "игрок в своей строке видит то же")
act("Торин", "move")
ok(run("Торин")["pos"] == 40 + 12, f"«Ход» с истощением 2 — 12 футов: {run('Торин')['pos']}")
act("Торин", "dash")
ok(run("Торин")["pos"] == 40 + 12 + 24, f"«Рывок» — два таких шага, 24 фута: {run('Торин')['pos']}")
act("Торин", "exh", d="1")
act("Торин", "exh", d="1")
ok(run("Торин")["exh"] == 4 and not run("Торин")["out"] and st()["exhaustion"] == 4, "истощение 4: ещё бежит")
act("Торин", "move")
ok(run("Торин")["pos"] == 40 + 12 + 24 + 12, f"на 4 уровне шаг тот же, 12 футов: {run('Торин')['pos']}")
g = run("Гоблин")
ok(g["speed"] == 30 and g["exh"] == 0, "гоблин свеж: скорость 30")
act("Гоблин", "move")
act("Гоблин", "exh", d="1")
act("Гоблин", "move")
ok(run("Гоблин")["pos"] == 60, f"один уровень истощения шаг не меняет: {run('Гоблин')['pos']}")
act("Гоблин", "exh", d="1")
act("Гоблин", "move")
act("Гоблин", "dash")
ok(run("Гоблин")["pos"] == 60 + 15 + 30, f"с двумя уровнями гоблин идёт 15 и рвётся на 30: {run('Гоблин')['pos']}")
page = gm.get(f"/campaign/{cid}/party").get_data(as_text=True)
ok("Ход 15" in page.split("chase-list", 1)[1].split("Гоблин", 1)[1].split("</li>", 1)[0], "и у гоблина на кнопке «Ход 15»")
gm.post(f"/campaign/{cid}/chase", data={"csrf_token": gm.t, "action": "end"})
ok(chase() is None, "погоня закончена")

# ---------------------------------------------------------------- погоня на поле
mid = new_field(gm, cid, "Рынок", w=1400, h=980, name="Рынок 20x14.png", publish=True)
C = f"/map/{mid}/chase"
(hero,) = add(gm, mid, [["pc", torin]], x=175, y=175)
(thief,) = add(gm, mid, [["mon", "srd:goblin", 1]], x=420, y=175)
ch = lambda: state(gm, mid).get_json()["field"].get("chase")      # noqa: E731
R = lambda name: next(r for r in ch()["runners"] if r["name"].startswith(name))      # noqa: E731
j = J(gm, C, action="start", ids=json.dumps([hero, thief]), quarry=json.dumps([thief]), terrain="city", gap="60")
ok(j["ok"] and R("Торин")["speed"] == 25 and R("Торин")["exh"] == 4 and R("Торин")["pace"] == 12, f"на поле Торин с истощением 4: скорость 25, шаг 12: {R('Торин')}")
ok(R("Гоблин")["pace"] == 30, "гоблин на поле свеж: шаг 30")
J(gm, C, action="move", id=str(R("Торин")["id"]))
ok(R("Торин")["pos"] == 12, f"«Ход» на поле — 12 футов: {R('Торин')['pos']}")
J(gm, C, action="dash", id=str(R("Торин")["id"]))
ok(R("Торин")["pos"] == 12 + 24, f"«Рывок» на поле — 24 фута: {R('Торин')['pos']}")
gid = str(R("Гоблин")["id"])
for _ in range(2):
    J(gm, C, action="exh", id=gid, d="1")
J(gm, C, action="move", id=gid)
ok(R("Гоблин")["pace"] == 15 and R("Гоблин")["pos"] == 60 + 15, f"гоблин с двумя уровнями идёт 15 футов: {R('Гоблин')['pos']}")
J(gm, C, action="exh", id=gid, d="-1")
J(gm, C, action="move", id=gid)
ok(R("Гоблин")["pace"] == 30 and R("Гоблин")["pos"] == 60 + 15 + 30, "сняли уровень — снова полная скорость")
js = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "static", "vtt-chase.js"), encoding="utf-8").read()
ok("r.pace != null ? r.pace : r.speed" in js and "скорость вдвое меньше" in js, "окно погони на поле показывает шаг с истощением и подпись")
print("ALL OK")
