"""Поле, фаза 12: погоня — начало с выделенными фишками (беглецы и преследователи, фора), ход и рывок, бесплатные рывки
(3 + модификатор Телосложения) и подсказка проверки, истощение и выбывание, осложнения по к20 (город и дикая местность),
раунды, что видят игроки и телевизор (без спрятанных фишек), права."""
import sys

from vtt_util import *
import seed  # noqa: F401

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from turntables import vtt_chase as VC  # noqa: E402

ok(len(VC.COMPLICATIONS["city"]) == 10 and len(VC.COMPLICATIONS["wild"]) == 10 and VC.complication("city", 1).startswith("Дорогу перегородила") and VC.complication("wild", 10).startswith("За бегущим")
   and VC.complication("city", 11) is None and VC.complication("wild", 20) is None, "таблицы осложнений: 1–10 — строка, 11–20 — без осложнений")
g = VC.gaps([{"id": 1, "pos": 0}, {"id": 2, "pos": 60}, {"id": 3, "pos": 25, "out": True}, {"id": 4, "pos": 40}])
ok([(r["id"], r["gap"]) for r in g] == [(2, None), (4, 20), (1, 40)], "расстояния считаются до бегущего впереди; выбывшие не в счёт")

gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
mid = new_field(gm, cid, "Рынок", w=1400, h=980, name="Рынок 20x14.png", publish=True)
C = f"/map/{mid}/chase"
tv = tv_client(gm)
P(gm, f"/map/{mid}/tv", action="show")
(hero,) = add(gm, mid, [["pc", torin]], x=175, y=175)
thief, spy = add(gm, mid, [["mon", "srd:goblin", 2]], x=420, y=175)
J(gm, f"/map/{mid}/token", action="edit", ids=json.dumps([spy]), hidden="1")


def ch(c=None):
    return state(c or gm, mid).get_json()["field"].get("chase")


def R(name):
    return next(r for r in ch()["runners"] if r["name"].startswith(name))


ok(ch() is None and P(gm, C, action="move", id="1").status_code == 409, "погоня не идёт")
ok(P(gm, C, action="start", ids=json.dumps([hero]), quarry="[]").status_code == 400 and P(gm, C, action="start", ids=json.dumps([hero, thief]), quarry=json.dumps([hero, thief])).status_code == 400,
   "нужны и беглец, и преследователь")
ok(P(pl, C, action="start", ids=json.dumps([hero, thief]), quarry=json.dumps([thief])).status_code in (302, 403), "погоню ведёт только Мастер")
j = J(gm, C, action="start", ids=json.dumps([hero, thief, spy]), quarry=json.dumps([thief, spy]), terrain="city", gap="60")
c0 = ch()
ok(j["ok"] and c0["round"] == 1 and c0["terrain"] == "city" and len(c0["runners"]) == 3 and R("Торин")["pos"] == 0 and R("Торин")["side"] == "pursuer" and R("Гоблин 1")["pos"] == 60 and R("Гоблин 1")["side"] == "quarry",
   "погоня началась: герой преследует, гоблины — беглецы с форой 60 футов")
hero_free, hero_speed = R("Торин")["free"], R("Торин")["speed"]
ok(hero_free >= 2 and hero_speed in (25, 30) and R("Гоблин 1")["speed"] == 30 and R("Гоблин 1")["free"] == 3, f"бесплатные рывки — 3 + модификатор Телосложения (у героя {hero_free}); скорость — из листа и бестиария")

# ---------- что видят игроки и телевизор ----------
cp, ct = ch(pl), ch(tv)
ok({r["name"] for r in cp["runners"]} == {"Торин", "Гоблин 1"} and {r["name"] for r in ct["runners"]} == {"Торин", "Гоблин 1"} and "Гоблин 2" not in text_of(state(pl, mid)),
   "игроки и телевизор видят дорожку без спрятанной фишки")
ok(all(set(r) == {"id", "name", "side", "pos", "out", "tok"} for r in cp["runners"]) and "notes" not in cp and "order" not in cp, "игрокам — только имена, стороны и расстояния")

# ---------- ход и рывок ----------
J(gm, C, action="move", id=str(R("Торин")["id"]))
ok(R("Торин")["pos"] == hero_speed and R("Торин")["dashes"] == 0, "«Ход» — на скорость")
notes = []
for _ in range(hero_free + 1):
    notes.append(J(gm, C, action="dash", id=str(R("Торин")["id"])).get("note", ""))
ok(R("Торин")["pos"] == hero_speed + 2 * hero_speed * (hero_free + 1) and R("Торин")["dashes"] == hero_free + 1 and not any(notes[:-1]) and "Сл 10" in notes[-1],
   "приёмка ТЗ: бесплатные рывки — без подсказки, следующий — проверка Телосложения Сл 10")
J(gm, C, action="move", id=str(R("Гоблин 1")["id"]), ft="45")
ok(R("Гоблин 1")["pos"] == 105 and ch()["order"][0] in (R("Торин")["id"], R("Гоблин 1")["id"]), "ход на своё число футов; порядок — от первого к последнему")

# ---------- истощение ----------
gid = str(R("Гоблин 1")["id"])
for _ in range(4):
    J(gm, C, action="exh", id=gid, d="1")
ok(R("Гоблин 1")["exh"] == 4 and R("Гоблин 1")["out"] is False, "четыре уровня истощения — ещё бежит")
j = J(gm, C, action="exh", id=gid, d="1")
ok(R("Гоблин 1")["out"] is True and "выбывает" in j["note"] and P(gm, C, action="dash", id=gid).status_code == 409, "пятый уровень — скорость 0, выбывает; выбывший не ходит")
J(gm, C, action="exh", id=gid, d="-1"); J(gm, C, action="out", id=gid, on="0")
ok(R("Гоблин 1")["out"] is False and R("Гоблин 1")["exh"] == 4, "ошибку можно поправить: вернуть в погоню")

# ---------- осложнения ----------
tid = str(R("Торин")["id"])
j = J(gm, C, action="comp", id=tid, to=tid, roll="5")
ok("Скользко" in j["note"] and ch()["last"]["who"] == "Торин" and ch()["last"]["roll"] == 5 and ch(pl)["last"]["text"].startswith("Скользко") and ch(tv)["last"]["n"] == 1, "приёмка ТЗ: осложнение по к20 показывается Мастеру, игрокам и на телевизоре")
ok(J(gm, C, action="comp", id=tid, to=tid, roll="17")["note"] == "Без осложнений." and ch()["last"]["n"] == 2 and P(gm, C, action="comp", id=tid, to=tid, roll="21").status_code == 400, "11–20 — без осложнений; к20 — от 1 до 20")
J(gm, C, action="terrain", terrain="wild")
ok("кустарник" in J(gm, C, action="comp", id=tid, to=tid, roll="1")["note"] and ch()["terrain_name"] == "Дикая местность", "в дикой местности — своя таблица")
sid = str(R("Гоблин 2")["id"])
J(gm, C, action="comp", id=sid, to=sid, roll="2")
ok(ch()["last"]["who"] == "Гоблин 2" and "last" not in ch(pl), "осложнение спрятанного участника игрокам не уходит")
# к20 бросает сходивший, осложнение — следующему по очереди (Руководство Мастера, с. 253)
gid1 = str(R("Гоблин 1")["id"])
for i in (sid, tid, gid1):
    J(gm, C, action="move", id=i, ft="5")
J(gm, C, action="move", id=sid, ft="5")
ok(ch()["ask"]["name"] == "Гоблин 2" and ch()["next"] == int(tid) and "ask" not in ch(pl) and "next" not in ch(pl), "сходил гоблин 2 — следующим Торин, как в прошлом раунде; игрокам очередь не уходит")
j = J(gm, C, action="comp", id=sid, roll="2", open="0")
ok(ch()["last"]["who"] == "Торин" and ch()["last"]["by"] == "Гоблин 2" and j["note"].startswith("Торин. ") and not ch()["ask"], "осложнение досталось следующему")
ok(set(ch(pl)["last"]) == {"who", "text", "n"} and "Гоблин 2" not in text_of(state(pl, mid)), "имя спрятанного, который бросал, игрокам не уходит")
# истощение героя — и в листе, отдельным счётом
J(gm, C, action="exh", id=tid, d="1")
with A.app.test_request_context():
    st_ = A.load_char_state(torin)
    ok(st_["exhaustion"] == 1 and st_["exh_chase"] == 1, "«+ истощ.» у героя — сразу в листе, с пометкой «от погони»")
J(gm, C, action="exh", id=tid, d="-1")
with A.app.test_request_context():
    ok(A.load_char_state(torin)["exhaustion"] == 0, "и обратно")
# окна осложнений у игрока (общий разбор с погоней без поля — turntables/chase_rules.py)
from turntables import chase_rules as CR  # noqa: E402
n_rq, n_gs = len(q("SELECT id FROM roll_requests")), len(q("SELECT id FROM group_saves"))
J(gm, C, action="comp", id=tid, to=tid, roll="1", open="0")
ok(len(q("SELECT id FROM roll_requests")) == n_rq and not ch()["last"].get("asked"), "open=0 — только текст строки")
j = J(gm, C, action="comp", id=tid, to=tid, roll="1")
rq = q("SELECT * FROM roll_requests ORDER BY id DESC")[0]
ok(len(q("SELECT id FROM roll_requests")) == n_rq + 1 and rq["dc"] == 10 and "Осложнение погони" in rq["note"] and ch()["last"]["asked"] == rq["label"] and rq["label"] in ("Атлетика", "Акробатика")
   and "У игрока окно" in j["note"] and "asked" not in ch(pl)["last"], f"проверка из осложнения — окном у игрока, лучший навык героя: {rq['label']}")
ok(any(p["type"] == "roll" for p in pl.get("/live").get_json().get("prompts", [])) or q("SELECT * FROM roll_request_to WHERE request_id=?", (rq["id"],)),
   "просьба о броске ушла герою")
J(gm, C, action="comp", id=tid, to=tid, roll="5", open="1")
gs = q("SELECT * FROM group_saves ORDER BY id DESC")
ok(len(gs) == n_gs + 1 and "Осложнение погони: Торин" in gs[0]["data"] and f"pc:{torin}" in gs[0]["data"] and ch()["last"]["asked"] == "спасбросок Телосложения",
   "спасбросок из осложнения — окном у игрока")
gid1 = str(R("Гоблин 1")["id"])
J(gm, C, action="comp", id=gid1, to=gid1, roll="1", open="1")
ok(len(q("SELECT id FROM roll_requests")) == n_rq + 1 and not ch()["last"].get("asked"), "у существа окна нет")
ok(CR.save_of(VC.COMPLICATIONS["city"][4]) == ("dex", 10) and CR.check_options(VC.COMPLICATIONS["city"][4]) is None
   and CR.check_options(VC.COMPLICATIONS["city"][6])[1] == 15, "общий разбор строк: спасбросок и проверка с вариантами")

# ---------- раунды, правка, конец ----------
ok(J(gm, C, action="round")["ok"] and ch()["round"] == 2 and ch(pl)["round"] == 2, "следующий раунд")
J(gm, C, action="edit", id=tid, pos="10", speed="40", free="5", side="quarry")
ok((R("Торин")["pos"], R("Торин")["speed"], R("Торин")["free"], R("Торин")["side"]) == (10, 40, 5, "quarry"), "участника можно поправить руками")
ok(J(gm, C, action="end")["ok"] and ch() is None and ch(pl) is None and P(gm, C, action="round").status_code == 409, "погоня закончена — дорожка убрана у всех")
(ogre,) = add(gm, mid, [["mon", "srd:ogre", 1]], 600, 175)
J(gm, C, action="start", ids=json.dumps([hero, ogre]), quarry=json.dumps([ogre]))
ok(R("Огр")["free"] == 6, "у огра (Телосложение 16) шесть бесплатных рывков, а не три")
J(gm, C, action="end")
(harpy,) = add(gm, mid, [["mon", "srd:harpy", 1]], 700, 175)
J(gm, C, action="start", ids=json.dumps([hero, harpy]), quarry=json.dumps([harpy]))
hid = str(R("Гарпия")["id"])
ok(R("Гарпия")["speed"] == 20 and [m["k"] for m in R("Гарпия")["modes"]] == ["walk", "fly"] and R("Торин")["modes"] == [], "у гарпии две скорости, у Торина выбирать нечего")
J(gm, C, action="mode", id=hid, mode="fly"); p0 = R("Гарпия")["pos"]; J(gm, C, action="move", id=hid)
ok(R("Гарпия")["speed"] == 40 and R("Гарпия")["pos"] == p0 + 40, "полетела — ход на 40 футов")
ok(P(gm, C, action="mode", id=hid, mode="burrow").status_code == 400, "копать гарпия не умеет")
J(gm, C, action="edit", id=hid, speed="50")
ok(next(m["ft"] for m in R("Гарпия")["modes"] if m["k"] == "fly") == 50, "правка скорости меняет ту, которой движется")
J(gm, C, action="end")
gm.post(f"/map/{mid}/token", data={"csrf_token": gm.t, "action": "mode", "ids": json.dumps([harpy]), "mode": "fly"})
J(gm, C, action="start", ids=json.dumps([hero, harpy]), quarry=json.dumps([harpy]))
ok((R("Гарпия")["mode"], R("Гарпия")["speed"]) == ("fly", 40), "фишка уже летит — погоню начинает в полёте")
J(gm, C, action="end")
h = gm.get(f"/campaign/{cid}/map?f={mid}").get_data(as_text=True)
ok('data-vtt-menu="chase"' in h and "vtt-chase.js" in h and "vtt-chase.js" in tv.get("/tv").get_data(as_text=True), "«Погоня» — в меню поля; модуль загружается и на телевизоре")
print("ALL OK")
