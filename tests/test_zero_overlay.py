"""Материалы Мастера поверх комнаты нулевой сессии (static/zero-room.js, static/tv.js, turntables/music.py).
Комната и сцена записок лежат в слое ниже материалов и заставок: Мастер показывает картинку, видео или записку —
она ложится поверх. Пока у материала идёт свой звук, музыка стихает на всех устройствах, а комната притихает."""
import io
import json
import os
import re

from common import *
import seed  # noqa: F401
from turntables import music as M
from turntables import zero_flow as Z

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
read = lambda p: open(os.path.join(ROOT, p), encoding="utf-8").read()
gm = client("gm", admin=True, create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
NAMES = ("Ярослава", "Доброгнев")
PICK = {"Ярослава": ("wizard", "elf", "wood"), "Доброгнев": ("fighter", "dwarf", "hill")}
P = {n: client(n) for n in NAMES}
ID = {n: q("SELECT id FROM users WHERE username = ?", (n,))[0]["id"] for n in P}
gm.post("/admin", data={"csrf_token": gm.t, "action": "create", "username": "Экран", "password": "secret12", "role": "spectator"})
tv = A.app.test_client()
tv.t = tok(tv.get("/login").get_data(as_text=True))
tv.post("/login", data={"csrf_token": tv.t, "username": "Экран", "password": "secret12"})
tv.t = re.search(r'csrf: "([^"]+)"', tv.get("/tv").get_data(as_text=True)).group(1)       # знак защиты экран берёт со своей страницы
URL = f"/campaign/{cid}/zero"
Z.SHUFFLE_MS = Z.REVEAL_STEP_MS = Z.LOT_MS = 0
PNG = (b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89"
       b"\x00\x00\x00\rIDATx\x9cc\xf8\x0f\x00\x00\x01\x01\x00\x05\x18\xd8N\x00\x00\x00\x00IEND\xaeB`\x82")


def act(action, **data):
    r = gm.post(URL + "/gm", data=dict(csrf_token=gm.t, action=action, **data))
    assert r.status_code == 200, (action, r.status_code, r.get_data(as_text=True)[:200])


def post(who, path, **data):
    return P[who].post(path, data=dict(csrf_token=P[who].t, **data))


def state():
    return tv.get("/tv/state").get_json()


def hold(c, on):
    return c.post("/music/hold", data=dict(csrf_token=getattr(c, "t", ""), on="1" if on else "0"))


def held(who):
    """Что устройство знает о звуке материала: tv — экран, gm — Мастер, иначе игрок."""
    if who == "tv":
        return state()["music"].get("hold")
    if who == "gm":
        return gm.get("/music/state").get_json().get("hold")
    return P[who].get("/live").get_json()["music"].get("hold")


print("== Комната на экране, Мастер показывает материал ==")
x("DELETE FROM characters WHERE campaign_id = ?", (cid,))
x("DELETE FROM campaign_members WHERE campaign_id = ?", (cid,))
x("UPDATE campaigns SET zero = ? WHERE id = ?",
  (json.dumps({"prologue": True, "class_repeat": False, "race_repeat": False, "mystery": False, "room": "masks"}), cid))
for n in NAMES:
    x("INSERT INTO campaign_members VALUES (?, ?)", (cid, ID[n]))
act("start")
gm.post(f"/campaign/{cid}/handouts", data={"csrf_token": gm.t, "title": "Письмо барона", "session_number": "0",
                                          "file": (io.BytesIO(PNG), "letter.png")}, content_type="multipart/form-data")
hid = q("SELECT id FROM handouts WHERE title = 'Письмо барона'")[0]["id"]
j = state()
ok(j["zero"]["phase"] == "class" and j["handout"] is None, "идут записки, материалов на экране нет")
gm.post(f"/handout/{hid}/show", data={"csrf_token": gm.t, "audience": "all", "seconds": "60", "countdown": "0"})
j = state()
ok(j["zero"]["phase"] == "class" and j["handout"] and j["handout"]["hid"] == hid, "материал показан всем — экран получает его вместе со сценой записок")
ok(tv.get(j["handout"]["src"]).status_code == 200, "файл материала экрану отдаётся")
sid = q("SELECT id FROM handout_shows ORDER BY id DESC LIMIT 1")[0]["id"]
gm.post(f"/handout/show/{sid}/end", data={"csrf_token": gm.t})
for n in NAMES:
    post(n, URL + "/slip", value=PICK[n][0])
act("shuffle"); act("accept_all"); act("next")
for n in NAMES:
    post(n, URL + "/slip", value=PICK[n][1], sub=PICK[n][2])
act("shuffle"); act("accept_all"); act("next")
j = state()
ok(j["zero"]["phase"] == "room" and j["handout"] is None, "на экране комната создания героев")
r = gm.post("/tv/remote", data=dict(csrf_token=gm.t, action="page", page="show", arg=str(hid)))
ok(r.status_code in (200, 302), "Мастер выбрал материал на пульте")
j = state()
ok(j["zero"]["phase"] == "room" and j["zero"]["players"] and j["handout"] and j["handout"]["key"] == f"tv-show-{hid}",
   "комната продолжается, материал приходит на экран поверх неё")
ok(j["screen"]["page"] == "show", "пульт показывает, что идёт показ")
gm.post("/tv/remote", data=dict(csrf_token=gm.t, action="page", page="party"))
j = state()
ok(j["zero"]["phase"] == "room" and j["handout"] is None, "Мастер убрал материал — комната на месте")

print("== Заставка «Пролог» поверх комнаты ==")
x("DELETE FROM sessions WHERE campaign_id = ? AND number = 0", (cid,))
r = gm.post(f"/campaign/{cid}/session/live", data=dict(csrf_token=gm.t, action="start", number="0", title="Дорога в Невервинтер", chapter_for="0"))
ok(r.status_code in (200, 302), "Мастер начал пролог, пока игроки сидят в комнате")
j = state()
start = [e["data"] for e in j["fx"] if e["kind"] in ("session-start", "tv-session-start")]
ok(start and start[0]["number"] == 0 and start[0]["title"] == "Дорога в Невервинтер", "экран получает сцену начала с номером 0 — по нему она пишет «Пролог»")
ok("Пролог" in read("static/fx-moments.js"), "сцена начала знает слово «Пролог»")
ok(j["zero"]["phase"] == "room" and len(j["zero"]["players"]) == len(NAMES), "комната под заставкой не сбрасывается: записки заново не открываются")

print("== Слои экрана ==")
z = lambda css, sel: int(re.search(re.escape(sel) + r"\s*\{[^}]*?z-index:\s*(\d+)", css).group(1))
zero_css, screens, fx_css, intro_css = read("static/zero-scene.css"), read("static/screens.css"), read("static/fx.css"), read("static/intro.css")
room, handout, scene, intro = z(zero_css, ".zero-tv"), z(screens, ".ho-overlay"), z(fx_css, ".fxs"), int(re.search(r"z-index:\s*(\d+)", intro_css).group(1))
ok(room < handout < scene < intro, "комната ниже материала, материал ниже заставок, вступление сессии выше всех")
ok(".zero-room" in zero_css and not re.search(r"\.zero-room[^{]*\{[^}]*z-index", zero_css), "у комнаты нет своего слоя: она там же, где записки")
tvjs, room_js = read("static/tv.js"), read("static/zero-room.js")
ok("'ho-overlay tv-ho'" in tvjs and "doc.body.appendChild(el)" in tvjs, "материал на экране — отдельным слоем поверх страницы, а не внутри неё")
ok("box.className = 'zero-tv zero-room'" in room_js, "комната открывается в слое нулевой сессии")

print("== Звук материала приглушает музыку ==")
ok(held("tv") is None and held("Ярослава") is None and held("gm") is None, "пока материал молчит, музыка играет как играла")
ok(hold(P["Ярослава"], True).status_code == 403 and held("tv") is None, "игрок приглушить музыку не может")
ok(tv.post("/music/hold", data={"on": "1"}).status_code in (400, 403) and held("tv") is None, "без знака защиты формы — тоже")
ok(hold(tv, True).get_json() == {"ok": True}, "экран сообщил: у материала пошёл звук")
h = held("tv")
ok(h and h["on"] is True and h["at"] > 0, "экран получает «звучит материал»")
ok(held("Ярослава") == h and held("gm") == h, "то же получают планшеты и Мастер: музыка стихает на всех устройствах")
hold(tv, True)
ok(held("tv") == h, "повторное подтверждение начало не сдвигает")
hold(tv, False)
e = held("tv")
ok(e and e["on"] is False and e["at"] >= h["at"], "звук смолк — музыка возвращается")
ok(held("Доброгнев") == e, "и на планшетах тоже")
hold(tv, False)
ok(held("tv") == e, "повторное «смолк» ничего не меняет")
tail, M.HOLD_TAIL = M.HOLD_TAIL, 0
ok(held("tv") is None, "через несколько секунд о материале в состоянии музыки уже ничего нет")
M.HOLD_TAIL = tail
hold(tv, True)
ttl, M.HOLD_TTL = M.HOLD_TTL, 0
lost = held("tv")
ok(lost and lost["on"] is False, "экран замолчал (закрыли посреди видео) — музыка возвращается сама")
M.HOLD_TTL = ttl
ok(hold(gm, True).status_code == 200 and held("tv")["on"] is True, "Мастер может сообщить о звуке и со своего окна")
hold(gm, False)

print("== Экран и комната ==")
music = read("static/music.js")
ok(music.count("* hold(d, t) *") == 3, "громкость музыки, фоновых слоёв и звука мест на поле учитывает звук материала")
ok("post('/music/hold'" in music and "role !== 'tv'" in music and "HOLD_BEAT" in music, "о звуке серверу сообщает экран и подтверждает, пока он идёт")
ok("el.closest('.ho-overlay')" in music and "'media:hold'" in music, "следим только за материалом Мастера; комната узнаёт о звуке событием")
ok("Math.min(holdK(d && d.hold, t), holdK(holdHere, t))" in music, "своё устройство стихает сразу, остальные — по состоянию с сервера")
ok("addEventListener('media:hold'" in room_js and "setTargetAtTime" in room_js and "hush();" in room_js, "комната притихает под звук материала и возвращается плавно")
ok("music_hold" in read("turntables/music.py").split("TV_OPEN_ENDPOINTS")[1].split("\n")[0], "экрану этот адрес открыт")
print("ALL OK")
