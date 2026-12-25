"""Нулевая сессия: репетиция в лаборатории (animation-lab/zero.html). Всю сессию можно прогнать на вымышленных игроках:
записки обоих раундов, совпадения и три кнопки Мастера, комната, финал, карточки, раскрытие. Экран репетиции играет
настоящие сцены сайта, а состояние ему даёт движок zero-sim.js — здесь его форма сверяется с настоящим сервером."""
import json
import os
import pathlib
import re
import shutil
import subprocess

from common import *
import seed  # noqa: F401
from turntables import hero_cards as HC
from turntables import zero_flow as Z

ROOT = pathlib.Path(__file__).resolve().parent.parent
LAB = ROOT / "animation-lab"
read = lambda p: (ROOT / p).read_text(encoding="utf-8")
REAL = {"shuffle": Z.SHUFFLE_MS, "step": Z.REVEAL_STEP_MS, "lot": Z.LOT_MS, "roomOut": Z.ROOM_OUT_MS, "card": HC.CARD_MS,
        "roomFade": HC.ROOM_FADE_MS, "deckTail": HC.DECK_TAIL_MS, "ttl": HC.TTL * 1000}        # до того, как тест уберёт ожидания

gm = client("gm", admin=True, create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]


def page(name, c=gm):
    r = c.get("/lab/" + name)
    text = r.get_data(as_text=True) if r.status_code == 200 else ""
    code = r.status_code
    r.close()          # на Windows незакрытый ответ с файлом держит его открытым
    return code, text


# ---------- страницы лаборатории ----------
code, html = page("zero.html")
ok(code == 200 and "window.LAB_UI" in html and 'id="screen" src="zero-screen.html"' in html, "страница репетиции отдаётся, экран в ней — отдельной рамкой")
ok(all(f in html for f in ("zero-sim.js", "zero-lab.js", "zero-lab.css", "ritual-lab.css", "chrome.js")), "движок, пульт и стили подключены")
ok(all(f'id="{i}"' in html for i in ("count", "rule-class", "rule-race", "rule-heroes", "step", "choice", "reset", "full", "sound", "gm", "players", "phases")),
   "правила, главная кнопка, три кнопки совпадения, стол Мастера и игроки — на странице")
ok([m for m in re.findall(r'data-phase="(\w+)"', html)] == ["class", "race", "room", "cards", "done"], "ход репетиции: классы, расы, комната, карточки, отряд")
code, screen = page("zero-screen.html")
ok(code == 200 and "chrome.js" not in screen and 'class="tv-html"' in screen, "экран репетиции — без шапки лаборатории, с размерами телевизора")
files = re.findall(r'["\']/static/([^"\'?#]+)\?v=', screen)
ok(len(files) > 20 and all((ROOT / "static" / f).is_file() for f in files) and "../static/" not in screen.replace("../static/icons.svg", ""),
   "файлы сайта на экране — с версией, как на сайте, и все существуют")
order = [f for f in files if f.endswith(".js")]
ok(all(f in order for f in ("fx.js", "scene-kit.js", "zero-words.js", "zero-vessels.js", "zero-scene.js", "zero-tv.js", "hero-cards.js", "ritual.js", "ritual-room-masks.js", "zero-room.js")),
   "на экране работают настоящие сцены: записки, комната «Маски», карточки героев")
ok(order.index("scene-kit.js") < order.index("zero-vessels.js") < order.index("zero-scene.js") and order.index("fx.js") < order.index("zero-scene.js") < order.index("zero-tv.js") and order.index("fx.js") < order.index("hero-cards.js")
   and order.index("ritual.js") < order.index("zero-room.js") and screen.index("zero-room.js") < screen.index("zero-screen.js"), "порядок загрузки: общее раньше сцен, сцены раньше экрана")
ok(all(f in files for f in ("tv.css", "zero-scene.css", "hero-cards.css", "ritual.css", "ritual-rooms.css", "fx.css")), "стили телевизора и сцен подключены")
tv_html = read("templates/tv.html")
ok(all(f"asset('{f}')" in tv_html for f in files if f not in ("ritual-room-masks.js",)), "экран репетиции берёт только то, что есть на настоящем телевизоре")
for name in ("zero-sim.js", "zero-lab.js", "zero-screen.js", "zero-lab.css", "zero-clock.js", "zero-tablet.js"):
    ok(page(name)[0] == 200, f"{name} отдаётся")
ui = json.loads(html.split("window.LAB_UI = ", 1)[1].split(";</script>", 1)[0])
ok(ui.get("zero_options") == json.loads(json.dumps(Z.options(), ensure_ascii=False)), "классы и расы репетиции — те же, что на странице записок игрока")
ok(all(f'id="{i}"' in html for i in ("speed", "speed-out", "tablet", "tablet-who", "device")) and html.index("zero-clock.js") < html.index("zero-sim.js"),
   "скорость и планшет игрока — на странице, часы подключены раньше движка")
ok([m for m in re.findall(r'data-go="(\w+)"', html)] == ["class", "race", "room", "cards", "done"], "каждый шаг хода — кнопка: репетиция начинается с него")
ok('src="zero-clock.js" data-install' in screen and screen.index("zero-clock.js") < screen.index("fx.js"), "на экране часы подменяют время окна раньше, чем загрузятся сцены")
code, tab = page("zero-tablet.html")
tpl = read("templates/zero_player.html")
ok(code == 200 and all(f in tab for f in ("session-zero.css", "zero-player.js", "zero-tablet.js")) and tab.index('<script src="zero-tablet.js">') < tab.index("/static/zero-player.js?v="),
   "планшет — настоящая страница игрока: её стили и скрипт, ответы вместо сервера подключены раньше")
ok(all(f'id="{i}"' in tab and f'id="{i}"' in tpl for i in ("zp", "zp-stage", "zp-live")) and all(c in tab and c in tpl for c in ("zp-head", "zp-eyebrow", "zp-title", "zp-foot")),
   "разметка планшета — та же, что у страницы записок на сайте")
need = set(re.findall(r"getElementById\('([\w-]+)'\)", read("static/zero-player.js")))
ok(need and all(f'id="{i}"' in tab and f'id="{i}"' in tpl for i in need), "на планшете репетиции есть все места, которые заполняет страница игрока")
tab_js = read("animation-lab/zero-tablet.js")
ok("lab:state" in tab_js and "lab:slip" in tab_js and "now.tablet(" in tab_js and "XMLHttpRequest" not in tab_js,
   "записка с планшета уходит движку репетиции, а не на сервер")
anon = A.app.test_client()
r = anon.get("/lab/zero.html")
ok(r.status_code == 302 and "/login" in r.headers["Location"], "без входа лаборатория закрыта")
r.close()
pl = client("pl", create=False)
ok(page("zero.html", pl)[0] == 200, "игроку репетиция тоже открыта: в ней нет ничего из кампании")
ok("['zero.html', 'Нулевая сессия']" in read("animation-lab/chrome.js"), "вкладка есть в шапке лаборатории")
r = gm.get(f"/campaign/{cid}/edit")
ok("lab/zero.html" in r.get_data(as_text=True), "из настроек кампании есть ссылка на репетицию")
r.close()

# ---------- пульт и экран: что обещает код ----------
lab, scr, sim_js = read("animation-lab/zero-lab.js"), read("animation-lab/zero-screen.js"), read("animation-lab/zero-sim.js")
ok(all(f"'{w}'" in lab for w in ("Перебросить", "Жребий", "Принять всё равно", "Перемешать и раскрыть", "Принять все", "Показать столу", "Начать бой")),
   "кнопки Мастера названы так же, как на странице нулевой сессии")
ok(all(f"'{w}'" in read("static/zero-gm.js") for w in ("Перебросить", "Жребий", "Принять всё равно", "Перемешать и раскрыть", "Принять все")), "(слова сверены с настоящей страницей)")
ok("ZeroTV.update(" in scr and "HeroCards.tv(" in scr and "HeroCards.dress()" in scr and "fetch(" not in scr + lab + sim_js and "XMLHttpRequest" not in scr + lab + sim_js,
   "экран отдаёт состояние настоящим сценам, а серверу репетиция не пишет ничего")
ok("data-veil" in scr and "data-fx-key=\"tv-pc-" in scr and all(c in read("templates/_tv_body.html") for c in ('data-veil="', "tv-pc-", "tv-veiled")),
   "ячейки отряда на экране репетиции размечены как на телевизоре: карточка находит свою")
ok("tv:hc:lab" in scr and "'lab'" in sim_js, "карточки репетиции помечены: память экрана о сыгранных карточках чистится и настоящих не задевает")
ok("@media (max-width: 600px)" in read("animation-lab/zero-lab.css") and "prefers-reduced-motion" in read("animation-lab/zero-lab.css")
   and not re.search(r"#[0-9a-fA-F]{3,8}\b", read("animation-lab/zero-lab.css")), "стили пульта: телефон, уменьшенное движение, цвета только из тем")

# ---------- движок: вся сессия в Node ----------
if not shutil.which("node"):
    print("  (Node не найден: сверка движка с сервером пропущена)")
    print("ALL OK")
    raise SystemExit
opts_file = pathlib.Path(os.environ.get("DND_DATA_DIR") or ROOT) / "zero_lab_options.json"
opts_file.write_text(json.dumps(Z.options(), ensure_ascii=False), encoding="utf-8")
run = subprocess.run(["node", str(pathlib.Path(__file__).with_name("zero_lab.cjs")), str(opts_file)], capture_output=True, text=True, encoding="utf-8")
opts_file.unlink()
ok(run.returncode == 0, "движок проходит всю сессию: записки, совпадения, три кнопки, комната, колода, раскрытие, бой, опоздавший" + ("" if run.returncode == 0 else "\n" + run.stderr[-1500:]))
S = json.loads(run.stdout)

# ---------- таблицы движка — те же, что у сервера ----------
ok(S["T"] == REAL, "время сцен: перемешивание, раскрытие, жребий, финал комнаты, карточка — как на сервере")
ok(tuple(S["STAGES"]) == Z.STAGES and S["DIVISIONS"] == Z.DIVISIONS and S["rows"] == [Z.rows_for(n) for n in range(1, 13)], "этапы пути, деления и раскладка записок — как на сервере")
ok(all(S["WORK"][i] in {text for at, text in Z.SECTIONS.values() if at == i} for i in range(len(Z.STAGES))), "подписи «чем занят игрок» — настоящие разделы конструктора")
classes = {c["name"] for c in Z.dnd_data.CLASSES}
races = {r["name"] for r in Z.dnd_data.RACES} | {Z.label("race", r["id"], s["id"]) for r in Z.dnd_data.RACES for s in r["subraces"]}
ok(all(w in classes for p in S["cast"] for w in p["cls"]) and set(S["POOL"]["class"]) == classes, "классы на записках — настоящие классы сайта")
ok(all(w in races for p in S["cast"] for w in p["race"]) and all(w in races for w in S["POOL"]["race"]), "расы на записках написаны так же, как их пишет сайт")
ok(S["bowl"]["title"] and "<svg" in S["bowl"]["sign"], "у вымышленной кампании есть название и знак для чаши")

# ---------- настоящая нулевая сессия: форма ответов та же ----------
x("DELETE FROM characters WHERE campaign_id = ?", (cid,))
x("DELETE FROM campaign_members WHERE campaign_id = ?", (cid,))
x("UPDATE campaigns SET zero = ? WHERE id = ?", (json.dumps({"prologue": True, "class_repeat": False, "race_repeat": False, "mystery": True, "room": "masks",
                                                                 "vessel": "bowl", "back": "moons"}), cid))
NAMES = ("Ярослава", "Доброгнев", "Светозар")
PICK = {"Ярослава": ("fighter", "elf", "wood"), "Доброгнев": ("fighter", "dwarf", "hill"), "Светозар": ("rogue", "elf", "high")}
P = {n: client(n) for n in NAMES}
ID = {n: q("SELECT id FROM users WHERE username = ?", (n,))[0]["id"] for n in P}
for n in NAMES:
    x("INSERT INTO campaign_members VALUES (?, ?)", (cid, ID[n]))
gm.post("/admin", data={"csrf_token": gm.t, "action": "create", "username": "Экран", "password": "secret12", "role": "spectator"})
tv = A.app.test_client()
tv.post("/login", data={"csrf_token": tok(tv.get("/login").get_data(as_text=True)), "username": "Экран", "password": "secret12"})
URL = f"/campaign/{cid}/zero"
Z.SHUFFLE_MS = Z.REVEAL_STEP_MS = Z.LOT_MS = 0
A.problems_of = lambda ch: []


def act(action, **data):
    r = gm.post(URL + "/gm", data=dict(csrf_token=gm.t, action=action, **data))
    assert r.status_code == 200, (action, r.status_code, r.get_data(as_text=True)[:200])


def post(who, path, **data):
    return P[who].post(path, data=dict(csrf_token=P[who].t, **data))


state = lambda: tv.get("/tv/state").get_json()
same = lambda mine, real, what: ok(set(mine) == set(real), f"{what}: те же поля, что у сервера" + ("" if set(mine) == set(real) else f" — {sorted(set(mine) ^ set(real))}"))

player = lambda n: P[n].get(URL + "/state").get_json()
act("start")
same(S["playerPick"], player("Ярослава"), "планшет: выбор записки")
same(S["playerPick"]["me"], player("Ярослава")["me"], "планшет: своя записка")
post("Ярослава", URL + "/slip", value="fighter")
same(S["playerBowl"], player("Ярослава"), "планшет: записка в чаше")
same(S["playerBowl"]["me"], player("Ярослава")["me"], "планшет: своя записка в чаше")
same(S["bowl"], state()["zero"], "чаша")
ok(S["bowl"]["vessel"] == state()["zero"]["vessel"] == "bowl", "место для записок — то, что задано")
same(S["bowl"]["event"], state()["zero"]["event"], "событие «записка упала»")
for n in NAMES[1:]:
    post(n, URL + "/slip", value=PICK[n][0])
act("shuffle")
real = state()["zero"]
same(S["open"], real, "записки на столе")
same(S["open"]["slips"][0], real["slips"][0], "записка")
ok(real["groups"] and len(real["groups"][0]) == 2 and real["forbid"] is True and real["rows"] == S["open"]["rows"], "(у сервера то же совпадение двух воинов и та же раскладка)")
same(S["playerTable"], player("Светозар"), "планшет: записки на столе")
act("accept_all")          # как в движке: сперва принята записка без совпадения
act("lot", value="fighter")
real = state()["zero"]
same(S["lot"]["event"], real["event"], "событие «жребий»")
ok(sorted(s["state"] for s in real["slips"]) == sorted(s["state"] for s in S["lot"]["slips"]), "после жребия на столе то же: две принятых и пустое место")
burnt = next(n for n in ("Ярослава", "Доброгнев") if player(n)["me"]["state"] == "burnt")
same(S["playerBurnt"], player(burnt), "планшет: записка сгорела")
same(S["playerBurnt"]["me"], player(burnt)["me"], "планшет: что сгорело и что закрыто")
ids = {c["id"] for c in Z.dnd_data.CLASSES}
ok(set(S["playerBurnt"]["me"]["blocked"]) <= ids and set(player(burnt)["me"]["blocked"]) <= ids
   and S["playerBurnt"]["me"]["blocked"].get("fighter") == player(burnt)["me"]["blocked"].get("fighter") == "занято",
   "(закрытое на планшете — id классов сайта, как у сервера)")
same(S["playerFold"], player("Светозар"), "планшет: складывают все")
same(S["playerFold"]["me"], player("Светозар")["me"], "планшет: своя записка, которую складывают ещё раз")
same(S["playerFold"]["fold"], player("Светозар")["fold"], "планшет: счёт складывания")
loser = burnt
ok(post(loser, URL + "/slip", value="paladin").status_code == 200, "(проигравший сложил новую записку)")
same(S["playerFolded"], player(loser), "планшет: новая записка сложена")
same(S["playerFolded"]["me"], player(loser)["me"], "планшет: что на сложенной записке")
same(S["folding"], state()["zero"], "экран: складывают все")
ok(state()["zero"]["fold"] is True and S["folding"]["fold"] is True, "(и у сервера экран знает, что складывают)")
for n in NAMES:
    if player(n)["me"].get("fold"):
        post(n, URL + "/slip", action="fold")
ok(state()["zero"]["event"]["type"] == "land" and not state()["zero"]["fold"], "(у сервера сложили все — новая записка легла)")
act("accept_all"); act("next")
same(S["race"], state()["zero"], "чаша рас")
same(S["playerRace"], player("Светозар"), "планшет: записка расы")
same(S["playerRace"]["sealed"]["class"], player("Светозар")["sealed"]["class"], "планшет: печать принятого класса")
ok(len(state()["zero"]["strip"]) == 3, "(полоска принятых классов есть и у сервера)")
for n in NAMES:
    post(n, URL + "/slip", value=PICK[n][1], sub=PICK[n][2])
act("shuffle")
ok(len(state()["zero"]["groups"]) == 1, "лесной и высший эльф у сервера тоже совпали")
act("force", value="elf"); act("accept_all"); act("next")
same(S["playerRoom"], player("Светозар"), "планшет: создание героя")
same(S["playerRoom"]["hero"], player("Светозар")["hero"], "планшет: герой ещё не начат")
real = state()["zero"]
same(S["room"], real, "комната")
same(S["room"]["players"][0], real["players"][0], "место игрока")
ok([p["id"] for p in real["players"]] == [p["id"] for p in S["room"]["players"]] and real["divisions"] == S["room"]["divisions"] and real["room"] == S["room"]["room"],
   "места, деления и комната «Маски» — как у сервера")

hid = {}
for n in NAMES:
    cls = "paladin" if n == loser else PICK[n][0]
    r = post(n, "/character/new", name="Герой " + n, campaign_id=cid, data=json.dumps({"level": 1, "class": cls, "race": PICK[n][1], "subrace": PICK[n][2]}))
    assert r.status_code == 302, (n, r.status_code)
    hid[n] = q("SELECT id FROM characters WHERE owner_id = ? ORDER BY id DESC", (ID[n],))[0]["id"]
    r = post(n, f"/character/{hid[n]}/approval", action="submit")
    assert r.status_code == 302, (n, r.status_code)
for n in NAMES:
    r = gm.post(f"/character/{hid[n]}/approval", data=dict(csrf_token=gm.t, action="approve"))
    assert r.status_code == 302, (n, r.status_code)
real = state()
same(S["cardsRoom"], real["zero"], "финал комнаты")
same(S["deck"], real["cards"], "колода")
ok(S["deck"]["back"] == real["cards"]["back"] == "moons", "и рубашка карточек тоже")
same(S["deck"]["list"][0], real["cards"]["list"][0], "карточка «?»")
ok(all(c["kind"] == "join" and c["hero"] is None and c["cell"] is None for c in real["cards"]["list"]), "(у сервера при загадке карточки тоже без героя)")
ok(real["zero"]["out_ms"] == REAL["roomOut"] == S["cardsRoom"]["out_ms"], "финал комнаты длится столько же")
Z.ROOM_OUT_MS = HC.ROOM_FADE_MS = HC.CARD_MS = HC.DECK_TAIL_MS = 0          # финал отыгран
real = state()
ok(real["zero"] is None and real["cards"] is None and S["done"] is None, "после финала сервер молчит так же, как движок: ни записок, ни комнаты, ни карточек")
r = gm.post(f"/character/{hid['Ярослава']}/show", data=dict(csrf_token=gm.t))
assert r.status_code == 302, r.status_code
card = state()["cards"]["list"][-1]
same(S["reveal"]["list"][0], card, "карточка раскрытого героя")
same(S["reveal"]["list"][0]["hero"], card["hero"], "лицо карточки")
ok(card["kind"] == "reveal" and card["cell"] == f"tv-pc-{hid['Ярослава']}" and S["reveal"]["list"][0]["cell"].startswith("tv-pc-"), "раскрытый герой садится в свою ячейку отряда")

print("ALL OK")
