"""Нулевая сессия на телевизоре: сцена записок (turntables/zero_flow.py → tv_state, static/zero-scene.js, zero-tv.js).
До перемешивания экран знает только счёт; после — слова по местам, без авторов. Планшеты не опережают экран:
пока записки раскрываются и пока тянется жребий, игрок не узнаёт того, чего ещё нет на столе."""
import json
import os

from common import *
import seed  # noqa: F401
from turntables import zero_flow as Z

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
read = lambda p: open(os.path.join(ROOT, p), encoding="utf-8").read()
gm = client("gm", admin=True, create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
x("DELETE FROM characters WHERE campaign_id = ?", (cid,))
x("DELETE FROM campaign_members WHERE campaign_id = ?", (cid,))
x("UPDATE campaigns SET zero = ? WHERE id = ?", (json.dumps({"prologue": True, "class_repeat": False, "race_repeat": False, "mystery": False, "room": "masks"}), cid))
NAMES = ("Ярослава", "Доброгнев", "Светозар")
P = {n: client(n) for n in NAMES}
for n in NAMES:
    x("INSERT INTO campaign_members VALUES (?, ?)", (cid, q("SELECT id FROM users WHERE username = ?", (n,))[0]["id"]))
gm.post("/admin", data={"csrf_token": gm.t, "action": "create", "username": "Экран", "password": "secret12", "role": "spectator"})
tv = A.app.test_client()          # client() из common.py берёт CSRF со страницы аккаунта — наблюдателю она закрыта
tv.post("/login", data={"csrf_token": tok(tv.get("/login").get_data(as_text=True)), "username": "Экран", "password": "secret12"})
URL = f"/campaign/{cid}/zero"


def act(action, **data):
    r = gm.post(URL + "/gm", data=dict(csrf_token=gm.t, action=action, **data))
    assert r.status_code == 200, (action, r.status_code, r.get_data(as_text=True)[:200])
    return r.get_json()


def throw(name, value="", sub="", **data):
    r = P[name].post(URL + "/slip", data=dict(csrf_token=P[name].t, value=value, sub=sub, **data))
    assert r.status_code == 200, (name, value, r.status_code, r.get_data(as_text=True)[:200])


def screen():
    """Что телевизор знает о записках — и весь его ответ текстом (русские слова в JSON закодированы \\uXXXX)."""
    r = tv.get("/tv/state")
    data = r.get_json()
    return data["zero"], json.dumps(data, ensure_ascii=False)


me = lambda name: P[name].get(URL + "/state").get_json()["me"]

# ---------- экран подключён ----------
page = tv.get("/tv").get_data(as_text=True)
ok("zero-scene.css" in page and "zero-scene.js" in page and "zero-tv.js" in page and page.index("zero-scene.js") < page.index("zero-tv.js") < page.index("/static/tv.js"),
   "телевизор грузит сцену записок: стиль и скрипты — до своего опроса")
ok("ZeroTV.update(j.zero" in read("static/tv.js") and "ZeroScene.shows(state)" in read("static/zero-tv.js"), "опрос телевизора передаёт сцене состояние записок")
ok(screen()[0] is None, "нулевая сессия не идёт — сцены нет")

# ---------- сбор: экран знает только счёт ----------
act("start")
z, text = screen()
ok(z["phase"] == "class" and z["kind"] == "class" and (z["thrown"], z["total"]) == (0, 3) and z["round"] == 1 and "slips" not in z and z["strip"] == [],
   "записки открыты: на экране чаша и счёт «0 из 3»")
throw("Ярослава", "fighter"); throw("Доброгнев", "fighter")
z, text = screen()
ok(z["thrown"] == 2 and z["event"]["type"] == "throw" and set(z["event"]) == {"n", "type"}, "брошенная записка — событие без подробностей: упала, и всё")
ok("slips" not in z and not any(w in text for w in ("Воин", "fighter")) and not any(n in text for n in NAMES),
   "до перемешивания экран не знает ни слов, ни авторов")
throw("Светозар", "wizard")

# ---------- перемешали: слова по местам, без авторов; планшеты не опережают экран ----------
act("shuffle")
z, text = screen()
ok(z["phase"] == "class_open" and z["rows"] == [2, 1] and sorted(s["pos"] for s in z["slips"]) == [0, 1, 2] and z["forbid"]
   and all(set(s) == {"pos", "state", "label", "clash"} for s in z["slips"]) and sorted(s["label"] for s in z["slips"]) == ["Воин", "Воин", "Волшебник"],
   "после перемешивания экран получает слова по местам")
ok(0 <= z["since"] < 5000 and (z["shuffle_ms"], z["step_ms"], z["lot_ms"]) == (Z.SHUFFLE_MS, Z.REVEAL_STEP_MS, Z.LOT_MS) and len(z["groups"]) == 1
   and sum(s["clash"] for s in z["slips"]) == 2, "и часы раскрытия: по ним он открывает записки по одной; совпавшие отмечены")
ok(not any(n in text for n in NAMES) and '"uid"' not in text and "fighter" not in text, "авторов и внутренних названий в ответе экрана нет")
ok("Воин" in text, "(а слова на записках — есть: проверка выше не пустая)")
ok(me("Светозар")["blocked"] == {}, "пока экран раскрывает записки, планшет не показывает, что «занято»: чужих слов он ещё не знает")
Z.SHUFFLE_MS = Z.REVEAL_STEP_MS = 0
ok(me("Светозар")["blocked"] == {"fighter": "занято"} and screen()[0]["since"] >= 0, "раскрыто — занятое на планшете стало серым")

# ---------- жребий: планшеты узнают исход вместе со столом ----------
g = act("lot", value="fighter")
z, text = screen()
ev = z["event"]
ok(ev["type"] == "lot" and len(ev["pos"]) == 2 and ev["win"] in ev["pos"] and set(ev) == {"n", "type", "pos", "win"}
   and [s["pos"] for s in g["slips"] if s["label"] == "Воин"] == [ev["win"]], "экран получает жребий: какие места тянули и какое победило")
ok(sorted(s["state"] for s in z["slips"]) == ["accepted", "empty", "thrown"] and [s["label"] for s in z["slips"] if s["state"] == "empty"] == [""]
   and not any(n in text for n in NAMES), "сгоревшая записка — пустое место без слова и автора")
ok(me("Ярослава")["state"] == "thrown" and me("Доброгнев")["state"] == "thrown" and not me("Ярослава")["need"] and not me("Доброгнев")["need"],
   "пока экран тянет жребий, оба автора видят прежнее: исход планшет не выдаёт")
Z.LOT_MS = 0
ok(sorted(me(n)["state"] for n in ("Ярослава", "Доброгнев")) == ["accepted", "burnt"], "жребий доигран — победитель и проигравший узнали исход")
lost = next(n for n in ("Ярослава", "Доброгнев") if me(n)["state"] == "burnt")
z, text = screen()
ok(z["fold"] is True and not any(n in text for n in NAMES), "место пустует — складывают все: экран знает только это, без имён")
throw(lost, "rogue")
z, text = screen()
ok(z["event"]["type"] == "lot" and sorted(s["state"] for s in z["slips"]) == ["accepted", "empty", "thrown"] and "Плут" not in text,
   "новая записка сложена — на экран не легла, пока не сложили все")
for n in NAMES:
    if me(n).get("fold"):
        throw(n, action="fold")
z, text = screen()
ok(z["event"]["type"] == "land" and len(z["event"]["pos"]) == 1 and sorted(s["state"] for s in z["slips"]) == ["accepted", "thrown", "thrown"]
   and not z["fold"] and lost not in text, "сложили все — новая записка легла на пустое место, без имени")

# ---------- круг рас: полоса принятых классов ----------
act("accept_all"); act("next")
z, text = screen()
ok(z["phase"] == "race" and z["kind"] == "race" and z["strip"] == ["Воин", "Волшебник", "Плут"] and "slips" not in z and z["thrown"] == 0,
   "круг рас: принятые классы — полосой сверху, по алфавиту, без авторов")
throw("Ярослава", "elf", "wood"); throw("Доброгнев", "elf", "drow"); throw("Светозар", "dragonborn", "red")
act("shuffle")
z, text = screen()
ok(sorted(s["label"] for s in z["slips"]) == ["Драконорождённый (красный)", "Эльф (лесной)", "Эльф (тёмный, дроу)"] and len(z["groups"]) == 1 and len(z["groups"][0]) == 2,
   "расы на экране — с подрасой в скобках; два эльфа совпали по основной расе")
act("reroll")
z, text = screen()
ok(z["phase"] == "race" and z["round"] == 2 and z["thrown"] == 0 and z["event"]["type"] == "reroll" and "slips" not in z, "«Перебросить»: экран возвращается к пустой чаше, круг второй")
for n, (v, s) in {"Ярослава": ("elf", "wood"), "Доброгнев": ("tiefling", ""), "Светозар": ("dragonborn", "red")}.items():
    throw(n, v, s)
act("shuffle"); act("accept_all"); act("next")
z, text = screen()
ok(z["phase"] == "room" and "slips" not in z and "strip" not in z and "Эльф" not in text and "Воин" not in text,
   "записки разобраны — сцена записок с экрана уходит: дальше комната создания героев (tests/test_zero_room.py)")
act("finish")
ok(screen()[0] is None, "нулевая сессия окончена — экран свободен")

# ---------- сцена ----------
js = read("static/zero-scene.js")
ok("uid" not in js and "username" not in js and "player" not in js, "сцена записок авторов не знает")
ok("prefers-reduced-motion" in js and ".zs-calm" in read("static/zero-scene.css"), "без движения: записки встают на места сразу")
ok(".zero-tv { position: fixed; inset: 0; z-index: 930; }" in read("static/zero-scene.css") and "z-index: 940" in read("static/screens.css").split(".ho-overlay {", 1)[1][:200],
   "сцена записок лежит ниже материалов Мастера: материал виден поверх неё")
css = read("static/zero-scene.css")
ok("this.strip(s, true)" in js and "replace('is-wait', 'is-land')" in js and ".zs-strip b.is-wait" in css and ".zs-strip b.is-land" in css,
   "полоса «Классы отряда» встаёт сразу: принятые записки влетают в свои плашки, и каждая загорается, когда до неё долетела записка")
ok("calc(.9s" not in css.split(".zs-strip b {", 1)[1].split("}", 1)[0], "плашки полосы не ждут лишнюю секунду")
ok("s.fold ? 'Все складывают записки заново'" in js and "this.land(info, 420 * landed++)" in js,
   "пока складывают, экран так и пишет; сложили все — новые записки ложатся одна за другой")
print("ALL OK")
