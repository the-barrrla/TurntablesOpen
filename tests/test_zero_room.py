"""Нулевая сессия: комната создания героев на телевизоре (turntables/zero_flow.py → room_state, static/zero-room.js).
У каждого игрока место, деления — этапы пути героя, «готов» — герой согласован. Согласованы все — комната играет
финал, и нулевая сессия кончается сама. Место не называет ни героя, ни записок игрока."""
import json
import os

from common import *
import seed  # noqa: F401
from turntables import hero_cards as HC
from turntables import zero_flow as Z

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
read = lambda p: open(os.path.join(ROOT, p), encoding="utf-8").read()
gm = client("gm", admin=True, create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
x("DELETE FROM characters WHERE campaign_id = ?", (cid,))
x("DELETE FROM campaign_members WHERE campaign_id = ?", (cid,))


def rules(**changes):
    z = dict({"prologue": True, "class_repeat": False, "race_repeat": False, "mystery": False, "room": "masks"}, **changes)
    x("UPDATE campaigns SET zero = ? WHERE id = ?", (json.dumps(z), cid))


rules()
NAMES = ("Ярослава", "Доброгнев", "Светозар")
PICK = {"Ярослава": ("wizard", "elf", "wood"), "Доброгнев": ("fighter", "dwarf", "hill"), "Светозар": ("rogue", "halfling", "lightfoot")}
P = {n: client(n) for n in NAMES + ("Опоздавший",)}
ID = {n: q("SELECT id FROM users WHERE username = ?", (n,))[0]["id"] for n in P}
for n in NAMES:
    x("INSERT INTO campaign_members VALUES (?, ?)", (cid, ID[n]))
gm.post("/admin", data={"csrf_token": gm.t, "action": "create", "username": "Экран", "password": "secret12", "role": "spectator"})
tv = A.app.test_client()          # client() из common.py берёт CSRF со страницы аккаунта — наблюдателю она закрыта
tv.post("/login", data={"csrf_token": tok(tv.get("/login").get_data(as_text=True)), "username": "Экран", "password": "secret12"})
URL = f"/campaign/{cid}/zero"
Z.SHUFFLE_MS = Z.REVEAL_STEP_MS = Z.LOT_MS = 0
A.problems_of = lambda ch: []       # чек готовности здесь не проверяется: герои условные


def act(action, **data):
    r = gm.post(URL + "/gm", data=dict(csrf_token=gm.t, action=action, **data))
    assert r.status_code == 200, (action, r.status_code, r.get_data(as_text=True)[:200])
    return r.get_json()


def post(who, path, **data):
    return P[who].post(path, data=dict(csrf_token=P[who].t, **data))


def stage(name, sec):
    return post(name, URL + "/stage", sec=sec)


def hero(name, title):
    cls, race, sub = PICK[name]
    r = post(name, "/character/new", name=title, campaign_id=cid, data=json.dumps({"level": 1, "class": cls, "race": race, "subrace": sub}))
    assert r.status_code == 302, (name, r.status_code)
    return q("SELECT id FROM characters WHERE owner_id = ? ORDER BY id DESC", (ID[name],))[0]["id"]


def approval(who, hid, action, **data):
    c = gm if who == "gm" else P[who]
    r = c.post(f"/character/{hid}/approval", data=dict(csrf_token=c.t, action=action, **data))
    assert r.status_code == 302, (who, action, r.status_code)


def screen():
    """Комната глазами телевизора — и вся его нулевая сессия текстом (русские слова в JSON закодированы \\uXXXX)."""
    z = tv.get("/tv/state").get_json()["zero"]
    return z, json.dumps(z, ensure_ascii=False)


seats = lambda z: {p["name"]: p for p in z["players"]}
zero_js = lambda name: json.loads(P[name].get(f"/character/new?campaign={cid}").get_data(as_text=True).split("const ZERO = ", 1)[1].split(";\n", 1)[0].split(";\r", 1)[0])

# ---------- до комнаты ----------
act("start")
ok(stage("Ярослава", "race").get_json() == {"ok": False}, "пока идут записки, этапы героя никто не ведёт")
for n in NAMES:
    post(n, URL + "/slip", value=PICK[n][0])
act("shuffle"); act("accept_all"); act("next")
for n in NAMES:
    post(n, URL + "/slip", value=PICK[n][1], sub=PICK[n][2])
act("shuffle"); act("accept_all")
ok("players" not in screen()[0], "записки ещё на столе — комнаты на экране нет")
act("next")

# ---------- комната: места ----------
z, text = screen()
ok(z["phase"] == "room" and z["room"] == "masks" and z["divisions"] == 6 and [p["name"] for p in z["players"]] == ["Доброгнев", "Светозар", "Ярослава"]
   and [p["id"] for p in z["players"]] == ["s0", "s1", "s2"], "комната на экране: места игроков по алфавиту — порядок не выдаёт записок")
ok(all(set(p) == {"id", "name", "gender", "step", "icon", "done", "ready"} for p in z["players"])
   and all((p["step"], p["done"], p["ready"]) == ("Собирается с мыслями", 0, False) for p in z["players"])
   and seats(z)["Ярослава"]["gender"] == "f" and seats(z)["Светозар"]["gender"] == "m", "героя ещё никто не начал: делений нет; пол — для «готов» и «готова»")
ok(not any(w in text for w in ("Волшебник", "wizard", "Эльф", "elf", "Воин", "Плут")) and '"uid"' not in text, "классов и рас игроков комната не знает")
x("INSERT INTO campaign_members VALUES (?, ?)", (cid, ID["Опоздавший"]))
ok("Опоздавший" not in screen()[1] and stage("Опоздавший", "race").get_json() == {"ok": False}, "опоздавший создаёт героя обычным путём: места в комнате у него нет")

# ---------- этапы пути ----------
ok(zero_js("Ярослава")[str(cid)]["stage"] == URL + "/stage" and "stage" not in zero_js("Опоздавший").get(str(cid), {}),
   "конструктор участника знает, куда сообщать раздел; опоздавшему сообщать некуда")
ok(stage("Ярослава", "нет такого").status_code == 400 and stage("Ярослава", "").status_code == 400, "неизвестный раздел не принимается")
ok(stage("Ярослава", "spells").get_json() == {"ok": True}, "раздел принят")
s = seats(screen()[0])["Ярослава"]
ok((s["step"], s["icon"], s["done"]) == ("Выбирает заклинания", "loot", 3), "герои открыты: подпись называет дело, пройдено три этапа")
stage("Ярослава", "background")
s = seats(screen()[0])["Ярослава"]
ok((s["step"], s["icon"], s["done"]) == ("Выбирает предысторию", "world", 3), "вернулась к началу: подпись новая, деления назад не гаснут")
rules(mystery=True)
stage("Доброгнев", "spells")
z, text = screen()
ok(seats(z)["Доброгнев"]["step"] == "Магия и снаряжение" and seats(z)["Ярослава"]["step"] == "Происхождение" and "заклинани" not in text and "предыстори" not in text,
   "загадка: подпись называет только этап — «выбирает заклинания» выдало бы заклинателя")
rules()
ok("заклинани" in screen()[1], "(а при открытых героях дело названо: проверка выше не пустая)")
ok(set(Z.SECTIONS) == set(__import__("re").findall(r"call sec\('(\w+)'", read("templates/character_edit.html"))) and len(Z.STAGES) == read("templates/character_edit.html").count('class="cw-stage"'),
   "этапы и разделы комнаты — те же, что в конструкторе героя")
ok("stageReport()" in read("templates/character_edit.html") and "zeroNow().stage" in read("templates/character_edit.html"), "конструктор сообщает раздел, который игрок читает")

# ---------- лист сохранён, отправлен, возвращён, согласован ----------
hid = {"Ярослава": hero("Ярослава", "Мелиан Тайная")}
z, text = screen()
s = seats(z)["Ярослава"]
ok((s["step"], s["icon"], s["done"], s["ready"]) == ("Перечитывает лист", "journal", 5, False), "лист сохранён, но не отправлен: пройдены все пять этапов конструктора")
ok("Мелиан" not in text, "имени героя комната не называет")
approval("Ярослава", hid["Ярослава"], "submit")
s = seats(screen()[0])["Ярослава"]
ok((s["step"], s["icon"], s["done"], s["ready"]) == ("Ждёт Мастера", "scroll", 6, False), "отправлен Мастеру: все деления, но ещё не «готов»")
approval("gm", hid["Ярослава"], "rework", note="Допишите предысторию")
z, text = screen()
s = seats(z)["Ярослава"]
ok((s["step"], s["icon"], s["done"], s["ready"]) == ("Переделывает", "redo", 5, False) and "Допишите" not in text, "на переделке: деление откатилось, замечание Мастера на экран не попало")
approval("Ярослава", hid["Ярослава"], "submit"); approval("gm", hid["Ярослава"], "approve")
z, text = screen()
s = seats(z)["Ярослава"]
ok((s["step"], s["done"], s["ready"]) == ("", 6, True) and z["phase"] == "room" and "Мелиан" not in text, "согласован: место готово; остальные ещё создают — комната ждёт")
ok(P["Ярослава"].get(URL + "/state").get_json()["hero"]["state"] == "approved", "игрок видит: согласован, ждём остальных")

# ---------- согласованы все: финал комнаты и конец нулевой сессии ----------
for n in ("Доброгнев", "Светозар"):
    hid[n] = hero(n, "Герой " + n)
    approval(n, hid[n], "submit")
approval("gm", hid["Доброгнев"], "approve")
ok(screen()[0]["phase"] == "room", "один герой ещё у Мастера — комната ждёт")
approval("gm", hid["Светозар"], "approve")
z, text = screen()
ok(z["phase"] == "cards" and all(p["ready"] for p in z["players"]) and 0 <= z["since"] < 5000 and z["out_ms"] == Z.ROOM_OUT_MS,
   "согласованы все (опоздавший не в счёт) — комната играет финал")
ok(P["Ярослава"].get(URL + "/state").get_json()["phase"] == "cards" and gm.get(URL + "/state").get_json()["phase"] == "cards", "игроки и Мастер видят: отряд собран")
ok(stage("Ярослава", "race").get_json() == {"ok": False} and "stage" not in zero_js("Опоздавший").get(str(cid), {}), "после комнаты этапы больше не ведутся")
Z.ROOM_OUT_MS, cards_keep = 0, (HC.ROOM_FADE_MS, HC.CARD_MS, HC.DECK_TAIL_MS)
HC.ROOM_FADE_MS = HC.CARD_MS = HC.DECK_TAIL_MS = 0        # и карточки отряда после финала (tests/test_hero_cards.py)
ok(screen()[0] is None and q("SELECT phase FROM zero_run WHERE cid = ?", (cid,))[0]["phase"] == "done", "экран доиграл — нулевая сессия кончилась сама")
ok(P["Ярослава"].get(URL + "/state").get_json()["phase"] == "done" and P["Ярослава"].get(URL).status_code == 302, "игроки уходят на обычный сайт")
Z.ROOM_OUT_MS = 6400
HC.ROOM_FADE_MS, HC.CARD_MS, HC.DECK_TAIL_MS = cards_keep

# ---------- заново: этапы прошлой комнаты стёрты ----------
ok(q("SELECT COUNT(*) AS n FROM zero_stage WHERE cid = ?", (cid,))[0]["n"] == 2, "(этапы прошлой комнаты до нового начала лежат в базе)")
act("start")
ok(not q("SELECT 1 FROM zero_stage WHERE cid = ?", (cid,)), "новая нулевая сессия начинается с чистых мест")
act("finish")

# ---------- экран ----------
page = tv.get("/tv").get_data(as_text=True)
ok("zero-room.js" in page and page.index("ritual.js") < page.index("zero-room.js"), "телевизор грузит комнату создания героев после сцены ритуала")
room_js, ritual_js = read("static/zero-room.js"), read("static/ritual.js")
ok("roomOnly: true" in room_js and "scene.openRoom()" in room_js and "openRoom() {" in ritual_js and "options.roomOnly ?" in ritual_js,
   "комната открывается без сбора — и для двух-трёх игроков тоже")
ok(all(f"{icon}: '" in ritual_js for icon in set(Z.STAGE_ICONS) | {"scroll", "redo", "journal", "world"}), "у каждого этапа есть значок в сцене")
tv_js, scene_js, scene_css = read("static/zero-tv.js"), read("static/zero-scene.js"), read("static/zero-scene.css")
ok("ZeroRoom.update(state" in tv_js and ".zero-room {" in scene_css, "сцена записок передаёт экран комнате; комната лежит в слое записок — ниже материалов Мастера")
ok("scene.canFinale()" in tv_js and "ZeroRoom.release()" in tv_js and "release()" in room_js and "insertBefore(box, under)" in room_js
   and "finale(open)" in scene_js and "is-under" in scene_css,
   "со стола рас — знак кампании, из его света раскрывается комната: она заранее встаёт под сценой записок и ждёт света")
ok("if (this.calm)" in scene_js.split("finale(open)")[1].split("stripRaces(labels)")[0] and ".zero-room.is-dawn::after { display: none; }" in scene_css,
   "без движения переход — просто знак и смена кадра, без вспышки")
ok("if (finale) close();" in tv_js and "if (scene && held && !under) this.release();" in room_js,
   "вернули стол посреди перехода — сцена начинается заново; сцена ушла раньше света — комната встаёт сама")
ok("uid" not in room_js and "hero" not in room_js.lower().replace("героев", "").replace("героя", "").replace("герой", "").replace("герои", ""), "сцена комнаты не знает ни героев, ни номеров игроков")
print("ALL OK")
