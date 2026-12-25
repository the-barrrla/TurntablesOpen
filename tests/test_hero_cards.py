"""Карточки героев на телевизоре (turntables/hero_cards.py → /tv/state → cards, static/hero-cards.js).
Финал комнаты выкладывает отряд колодой: открытые герои — в порядке согласования, при загадке — безымянные «?»
вперемешку. После нулевой сессии карточка нового героя вылетает сразу; раскрытие — отдельной карточкой.
О тайном герое карточка не говорит ничего."""
import json
import os

from common import *
import seed  # noqa: F401
from turntables import hero_cards as HC
from turntables import session_zero as SZ
from turntables import zero_flow as Z

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
read = lambda p: open(os.path.join(ROOT, p), encoding="utf-8").read()
gm = client("gm", admin=True, create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
NAMES = ("Ярослава", "Доброгнев", "Светозар")
PICK = {"Ярослава": ("wizard", "elf", "wood"), "Доброгнев": ("fighter", "dwarf", "hill"), "Светозар": ("rogue", "halfling", "lightfoot"),
        "Опоздавший": ("bard", "human", "variant")}
HERO = {"Ярослава": "Велимудра Затаённая", "Доброгнев": "Громобой", "Светозар": "Тихомир", "Опоздавший": "Зоряна"}
P = {n: client(n) for n in NAMES + ("Опоздавший",)}
ID = {n: q("SELECT id FROM users WHERE username = ?", (n,))[0]["id"] for n in P}
gm.post("/admin", data={"csrf_token": gm.t, "action": "create", "username": "Экран", "password": "secret12", "role": "spectator"})
tv = A.app.test_client()
tv.post("/login", data={"csrf_token": tok(tv.get("/login").get_data(as_text=True)), "username": "Экран", "password": "secret12"})
URL = f"/campaign/{cid}/zero"
Z.SHUFFLE_MS = Z.REVEAL_STEP_MS = Z.LOT_MS = 0
A.problems_of = lambda ch: []


def fresh(mystery):
    """Кампания заново: без героев, записки пройдены, на экране комната."""
    x("DELETE FROM characters WHERE campaign_id = ?", (cid,))
    x("DELETE FROM hero_show WHERE campaign_id = ?", (cid,))
    x("DELETE FROM campaign_members WHERE campaign_id = ?", (cid,))
    for table in ("zero_slip", "zero_stage", "zero_run"):
        x(f"DELETE FROM {table} WHERE cid = ?", (cid,))
    x("UPDATE campaigns SET zero = ? WHERE id = ?",
      (json.dumps({"prologue": True, "class_repeat": False, "race_repeat": False, "mystery": mystery, "room": "masks"}), cid))
    for n in NAMES:
        x("INSERT INTO campaign_members VALUES (?, ?)", (cid, ID[n]))
    act("start")
    for n in NAMES:
        post(n, URL + "/slip", value=PICK[n][0])
    act("shuffle"); act("accept_all"); act("next")
    for n in NAMES:
        post(n, URL + "/slip", value=PICK[n][1], sub=PICK[n][2])
    act("shuffle"); act("accept_all"); act("next")


def act(action, **data):
    r = gm.post(URL + "/gm", data=dict(csrf_token=gm.t, action=action, **data))
    assert r.status_code == 200, (action, r.status_code, r.get_data(as_text=True)[:200])


def post(who, path, **data):
    return P[who].post(path, data=dict(csrf_token=P[who].t, **data))


def hero(name):
    cls, race, sub = PICK[name]
    r = post(name, "/character/new", name=HERO[name], campaign_id=cid, data=json.dumps({"level": 1, "class": cls, "race": race, "subrace": sub}))
    assert r.status_code == 302, (name, r.status_code)
    return q("SELECT id FROM characters WHERE owner_id = ? ORDER BY id DESC", (ID[name],))[0]["id"]


def approve(name, hid):
    for c, action in ((P[name], "submit"), (gm, "approve")):
        assert c.post(f"/character/{hid}/approval", data=dict(csrf_token=c.t, action=action)).status_code == 302


def screen():
    """Что телевизор получил в опросе: карточки, фаза нулевой сессии и весь ответ текстом."""
    j = tv.get("/tv/state").get_json()
    return j.get("cards"), (j.get("zero") or {}).get("phase"), json.dumps(j, ensure_ascii=False)


def reveal(hid, kind="reveal"):
    with A.app.test_request_context():
        A.g.user = A.get_db().execute("SELECT * FROM users WHERE username = 'gm'").fetchone()
        A.hero_reveal(hid, kind)
        A.get_db().commit()


def cards_ms():
    with A.app.app_context():
        r = A.zero_run(cid)
        return A.hero_cards_deck_ms(cid, r)


# ---------- открытые герои: колода после финала комнаты ----------
fresh(False)
x("UPDATE tv_screen SET page = 'log' WHERE id = 1")
hid = {}
for n in ("Светозар", "Ярослава"):
    hid[n] = hero(n)
    approve(n, hid[n])
cards, phase, text = screen()
ok(phase == "room" and cards is None, "комната ещё идёт: карточки согласованных героев ждут финала")
ok(q("SELECT COUNT(*) AS n FROM hero_show WHERE campaign_id = ? AND kind = 'join' AND face = 'open'", (cid,))[0]["n"] == 2, "(события о вошедших при этом записаны)")
hid["Доброгнев"] = hero("Доброгнев")
approve("Доброгнев", hid["Доброгнев"])
cards, phase, text = screen()
ok(phase == "cards" and cards and [c["hero"]["name"] for c in cards["list"]] == [HERO["Светозар"], HERO["Ярослава"], HERO["Доброгнев"]],
   "согласованы все — экран получает колоду: герои в порядке согласования")
first = cards["list"][0]
ok(set(first) == {"key", "kind", "veil", "cell", "hero"} and first["kind"] == "join" and first["cell"] == f"tv-pc-{hid['Светозар']}"
   and set(first["hero"]) == {"name", "race", "cls", "img", "letter"}
   and (first["hero"]["race"], first["hero"]["cls"], first["hero"]["letter"]) == ("Полурослик (Легконогий)", "Плут", "Т"),
   "карточка открытого героя: имя, раса с подрасой, класс, портрет — и ячейка отряда, куда ей лететь")
ok("<svg" in cards["sign"], "рубашке карточки приходит знак кампании (своего нет — мечи)")
ok(cards["back"] in SZ.BACKS and screen()[0]["back"] == cards["back"], "рубашка «Случайно» — одна на всю кампанию, между опросами не меняется")
ok(not any(w in json.dumps(cards, ensure_ascii=False) for w in ("Ярослава", "Светозар", "Доброгнев", "owner", "level", "hp")),
   "ни игрока, ни характеристик на карточке нет")
ok(q("SELECT page FROM tv_screen WHERE id = 1")[0]["page"] == "party", "к финалу экран сам возвращается к отряду: карточкам есть куда лететь")
ok(cards_ms() == HC.ROOM_FADE_MS + 3 * HC.CARD_MS + HC.DECK_TAIL_MS, "фаза держится, пока экран покажет все карточки по одной")
ok(screen()[1] == "cards" and [c["key"] for c in screen()[0]["list"]] == [c["key"] for c in cards["list"]], "пока колода на экране, она приходит та же — ключи не меняются")
keep = Z.ROOM_OUT_MS, HC.ROOM_FADE_MS, HC.CARD_MS, HC.DECK_TAIL_MS
Z.ROOM_OUT_MS = HC.ROOM_FADE_MS = HC.CARD_MS = HC.DECK_TAIL_MS = 0
cards, phase, text = screen()
ok(phase is None and cards is None and q("SELECT phase FROM zero_run WHERE cid = ?", (cid,))[0]["phase"] == "done",
   "экран доиграл — нулевая сессия окончена, сыгранную колоду заново не показывают")
Z.ROOM_OUT_MS, HC.ROOM_FADE_MS, HC.CARD_MS, HC.DECK_TAIL_MS = keep

# ---------- опоздавший: карточка сразу ----------
x("INSERT INTO campaign_members VALUES (?, ?)", (cid, ID["Опоздавший"]))
late = hero("Опоздавший")
ok(screen()[0] is None, "герой опоздавшего ещё не согласован — карточки нет")
approve("Опоздавший", late)
cards = screen()[0]
ok(cards and len(cards["list"]) == 1 and cards["list"][0]["key"].startswith("hs-") and cards["list"][0]["hero"]["name"] == HERO["Опоздавший"]
   and cards["list"][0]["kind"] == "join", "после нулевой сессии карточка нового героя вылетает сразу, как Мастер его согласовал")
x("UPDATE hero_show SET at = at - ? WHERE campaign_id = ?", (HC.TTL + 5, cid))
ok(screen()[0] is None, "через полторы минуты событие устаревает: открытый позже экран его не повторит")

# ---------- загадка: безымянные «?» вперемешку ----------
fresh(True)
hid = {n: hero(n) for n in NAMES}
for n in NAMES:
    approve(n, hid[n])
cards, phase, text = screen()
ok(phase == "cards" and len(cards["list"]) == 3 and all(c["hero"] is None and c["cell"] is None and c["kind"] == "join" for c in cards["list"]),
   "загадка: в колоде три карточки без героя и без ячейки героя")
with A.app.app_context():
    veils = {A.hero_key(h) for h in hid.values()}
ok({c["veil"] for c in cards["list"]} == veils and all(c["key"].endswith(c["veil"]) for c in cards["list"]), "у «?» только ключ ячейки — тот же, что в отряде на экране")
ok(not any(w in text for w in list(HERO.values()) + ["Волшебник", "Эльф", "Воин", "Дварф", "Плут", "Полурослик"])
   and not any(f"tv-pc-{h}" in text for h in hid.values()), "ни имён, ни рас и классов, ни номеров героев экран при загадке не получает")
ok([c["key"] for c in screen()[0]["list"]] == [c["key"] for c in cards["list"]], "порядок случайный, но один и тот же на каждый опрос")
frame = tv.get("/tv/frame").get_json()["html"]
ok(all(f'data-veil="{v}"' in frame for v in veils) and "Ещё не раскрыт" in frame, "в отряде на экране стоят ячейки «?» с теми же ключами")

# ---------- раскрытие: отдельная карточка ----------
reveal(hid["Ярослава"])
cards = screen()[0]["list"]
shown = [c for c in cards if c["kind"] == "reveal"]
ok(len(shown) == 1 and shown[0]["hero"]["name"] == HERO["Ярослава"] and shown[0]["cell"] == f"tv-pc-{hid['Ярослава']}"
   and shown[0]["veil"] in veils, "«Показать столу»: карточка с героем — ключ прежней «?» и ячейка, куда герой встанет")
deck = [c for c in cards if c["kind"] == "join"]
ok(sum(1 for c in deck if c["hero"]) == 1 and sum(1 for c in deck if not c["hero"]) == 2, "в колоде финала раскрытый уже лежит героем, остальные — «?»")
text = screen()[2]
ok(HERO["Доброгнев"] not in text and HERO["Светозар"] not in text, "остальных раскрытие не выдаёт")
Z.ROOM_OUT_MS = HC.ROOM_FADE_MS = HC.CARD_MS = HC.DECK_TAIL_MS = 0
screen()
Z.ROOM_OUT_MS, HC.ROOM_FADE_MS, HC.CARD_MS, HC.DECK_TAIL_MS = keep
x("UPDATE hero_show SET at = at - ? WHERE campaign_id = ?", (HC.TTL + 5, cid))
r = gm.post(f"/campaign/{cid}/combat", data=dict(csrf_token=gm.t, action="start", pc=str(hid["Светозар"])))
assert r.status_code in (200, 302), r.status_code
cards = screen()[0]["list"]
ok([c["kind"] for c in cards] == ["fight"] and cards[0]["hero"]["name"] == HERO["Светозар"], "бой раскрывает своего участника: его карточка — и только его")
ok(HERO["Доброгнев"] not in screen()[2], "кто в бою не участвует, остаётся «?»")
gm.post(f"/campaign/{cid}/combat", data=dict(csrf_token=gm.t, action="end"))

# ---------- сцена на экране ----------
page = tv.get("/tv").get_data(as_text=True)
ok("hero-cards.css" in page and page.index("fx.js") < page.index("hero-cards.js") < page.index("/tv.js"), "телевизор грузит сцену карточек после заставок и до своего опроса")
js, css, tvjs = read("static/hero-cards.js"), read("static/hero-cards.css"), read("static/tv.js")
times = dict(part.split(": ") for part in js.split("const T = {", 1)[1].split("}", 1)[0].split(", "))
ok(sum(int(v) for v in times.values()) == HC.CARD_MS and int(times["hold"]) == 4000, "одна карточка: вылет, переворот, четыре секунды лицом и полёт в отряд — столько же держит фазу сервер")
ok("FX.SCENES['hero-cards']" in js and "hold: true" in js and tvjs.index("HeroCards.tv(") < tvjs.index("FX.scene('combat-start'"),
   "карточки стоят в общей очереди заставок раньше «Бой!»: бой раскрывает участников до вступления")
ok("HeroCards.dress()" in tvjs and ".tv-hero.hc-await" in css and ".tv-hero.hc-masked" in css, "пока карточка в пути, её ячейка в отряде пуста или остаётся «?» — и после перерисовки экрана")
ok("H.reduced()" in js and "prefers-reduced-motion" in css, "без движения: карточка появляется лицом, без полётов и переворота")
ok("data-fx-name" not in js and "owner" not in js, "сцена не знает ни игроков, ни чужих имён — только то, что прислал сервер")

print("ALL OK")
