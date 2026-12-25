"""Дорога по дням (turntables/journey.py, journey_rules.py): местность, чем идут, поиск дороги, встреча, день пути, «До ближайшего
события», ночёвки, отмена; права игрока; отряд сбился — этого нет ни у игрока, ни на телевизоре, ни в логе."""
import math
import sys

from vtt_util import *
import seed

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from turntables import journey_rules as R, party_rules as PR, rule_nums as RN  # noqa: E402

N = dict(RN.BOOK)
GEO = (1000, 1000, .1)                  # 100 миль на карту
leg = lambda x_, t="road", y_=0.0: {"x": x_, "y": y_, "label": f"т{x_}", "t": t}      # noqa: E731

# ---------- правила ----------
W = {"go": "walk:normal"}
ok(R.leg_rate(W, "road", N) == 3 and R.leg_rate(W, "forest", N) == 1.5 and R.leg_rate(W, "high", N) == .75 and R.leg_rate({"go": "walk:fast"}, "road", N) == 4,
   "темп: 3 мили в час, лес вдвое дольше, высокогорье вчетверо, быстрый — 4")
ok(R.leg_rate({"go": "ship-sail"}, "sea", N) == 2 and R.leg_rate({"go": "fly-griffon"}, "mountains", N) == 8 and R.leg_rate({"go": "own", "speed": "7,5"}, "forest", N) == 7.5,
   "судно, грифон и своя скорость местности не замечают")
ok(R.usual_hours("ship-sail", N) == 24 and R.usual_hours("ship-row", N) == 8 and R.usual_hours("walk:slow", N) == 8, "парусник плывёт круглые сутки, лодка и пешие — 8 часов")
ok(R.hours_of({"go": "walk:normal", "hours": 10}, N) == 10 and [s["dc"] for s in R.march({"go": "walk:normal", "hours": 10}, N)] == [11, 12]
   and R.march({"go": "ship-sail"}, N) == [] and R.march(W, N) == [], "лишние часы: Сл 11 и 12; на судне и в обычный день спасбросков нет")
ok(abs(R.day_hours({"go": "ride:normal", "gallop": 1}, N) * 3 - 29) < 1e-9 and R.day_hours({"go": "walk:normal", "gallop": 1}, N) == 8,
   "галоп: 8 миль за один час и 21 за остальные семь; пешком галопа нет")
ok(R.day_hours(W, N, lost=3) == 5 and R.day_hours(W, N, lost=3, slow=True) == 2.5 and R.day_hours(W, N, lost=20) == 0, "потерянные часы и непогода укорачивают день")
ok(R.nav_dc(W, "forest", N)[0] == 15 and R.nav_dc(W, "road-forest", N)[0] is None and R.nav_dc({"go": "walk:fast"}, "hills", N) == (15, ["холмы 10", "быстрый темп +5"])
   and R.nav_dc({"go": "walk:slow"}, "fields", N)[0] == 0 and R.nav_dc({"go": "fly-pegasus"}, "forest", N)[0] is None,
   "поиск дороги: лес 15, по дороге не нужен, быстрый темп +5 к Сл, медленный −5, с воздуха не нужен")
ok(R.nav_dc({"go": "ship-sail"}, "sea", N)[0] == 10 and R.nav_dc({"go": "ship-sail"}, "sea", N, True)[0] == 15, "море: Сл 10 при ясном небе, 15 в непогоду")
ok(R.distance_text("forest") == "2к8 × 10 фт." and R.distance_ft("forest", 9) == 90 and R.distance_ft("forest", 17) is None and R.distance_ft("sea", 9) is None
   and R.distance_text("under") == "по видимости", "расстояние встречи: лес 2к8 × 10, в море и под землёй — по видимости")
ok({t["name"]: R.distance_text(k) for k, t in R.TERRAIN.items()}["Горы"] == "4к10 × 10 фт." and R.distance_text("jungle") == "2к6 × 10 фт." and R.distance_text("arctic") == "6к6 × 10 фт.",
   "горы 4к10, джунгли 2к6, снега 6к6")
ok(R.numbers("12 4, 19") == [12, 4, 19] and R.numbers("") == [] and R.numbers("12 21") is None and R.numbers("к20") is None, "броски встреч вперёд: через пробел или запятую, только с к20")
ok(R.goes("чушь") == ("walk", "normal") and R.go_key("ride") == "ride:normal" and R.go_key("own") == "own", "неизвестный способ — пешком обычным темпом")
T_ = R.total((0, 0), [leg(.28), leg(.53, "forest"), leg(.75), leg(1.0, "mountains")], W, GEO, N)
ok(round(T_["miles"]) == 100 and T_["days"] == 7 and abs(T_["last"] - ((50 + 100) / 3 - 48)) < 1e-6, f"100 миль, половина вдвое дольше: 50 часов, 7 дней ({T_})")
r = R.go_along((0, 0), 0, [leg(.1), leg(.2, "forest")], 8, W, GEO, N)
ok(r["leg"] == 1 and [i for i, _ in r["passed"]] == [0] and abs(r["passed"][0][1] - 10 / 3) < 1e-9 and abs(r["at"][0] - .17) < 1e-9 and not r["done"],
   "день: 10 миль дороги за 3 ч 20 мин, остаток дня — 7 миль леса")
r = R.go_along((0, 0), 0, [leg(.1), leg(.2, "forest")], 8, W, GEO, N, stop=True)
ok(r["at"] == [.1, 0.0] and abs(r["used"] - 10 / 3) < 1e-9, "остановиться у первой точки")
D = {"legs": [leg(1.0, "forest")], "leg": 0, "at": [0, 0], "seen": [0, 0], "from": [0, 0], "go": "walk:normal"}
r = R.go_along(D["at"], 0, D["legs"], R.day_hours(D, N, 6), D, GEO, N)
ok(abs(r["at"][0] - .03) < 1e-9 and abs(R.seen_after(D, r, 8, GEO, N)[0] - .12) < 1e-9, "сбились на 6 часов: на деле 3 мили, а игроки думают, что 12")
D["seen"] = [.88, 0]
ok(abs(R.seen_after(D, r, 8, GEO, N)[0] - .9) < 1e-9, "фишка игроков не доходит до точки раньше отряда")
D["seen"] = [.9, 0]
ok(R.seen_after(D, r, 8, GEO, N) == [.9, 0], "и ждёт там, пока отряд не дойдёт")
ok(PR.rules_from("мусор") == PR.DEFAULTS and PR.rules_from('{"road": {"nav": "day", "show": "x", "jobs": 0}}')["road"] == dict(PR.DEFAULTS["road"], nav="day", jobs=False),
   "настройки: мусор и неизвестный выбор — по умолчанию")

# ---------- карта ----------
gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = seed.cid
with A.app.app_context():               # еда — в test_food.py: здесь у отряда пустые сумки, и голод останавливал бы дорогу каждую ночь
    A.get_db().execute("UPDATE campaigns SET party_rules = '{\"food\": {\"mode\": \"off\", \"water\": \"off\"}}' WHERE id = ?", (cid,))
    A.get_db().commit()
tv = tv_client(gm)
gm.post("/tv/remote", data={"csrf_token": gm.t, "action": "campaign", "campaign": str(cid)}, headers=FETCH)
gm.post(f"/campaign/{cid}/map/upload", data={"csrf_token": gm.t, "title": "Побережье", "file": (png(1000, 500), "m.png")}, content_type="multipart/form-data")
mid = q("SELECT id FROM campaign_maps WHERE kind = 'world'")[0]["id"]
START = 100 * 1440 + 8 * 60
x("UPDATE campaigns SET world_time = ? WHERE id = ?", (START, cid))
HERO = {r["name"]: r["id"] for r in q("SELECT id, name FROM characters")}


def J_(action, c=gm, **kw):
    return c.post(f"/map/{mid}/journey", data=dict(kw, action=action, csrf_token=c.t), headers=FETCH)


def do(action, **kw):
    r = J_(action, **kw)
    assert r.status_code == 200, (action, r.status_code, r.get_data(as_text=True)[:300])
    return r.get_json()


def road():
    return gm.get(f"/map/{mid}/data").get_json().get("journey")


def wt():
    return q("SELECT world_time FROM campaigns WHERE id = ?", (cid,))[0]["world_time"]


def err(r):
    return r.get_json()["error"] if r.status_code == 400 else ""


ok("отметьте, где отряд" in err(J_("add", x="0.5", y="0.5")), "без отряда на карте маршрут не начать")
gm.post(f"/map/{mid}/path", data={"csrf_token": gm.t, "x": "0.1", "y": "0.5", "label": "Порт"}, headers=FETCH)
gm.post(f"/map/{mid}/place", data={"csrf_token": gm.t, "action": "add", "x": "0.2", "y": "0.5", "title": "Застава"}, headers=FETCH)
do("add", x="0.205", y="0.502")
do("add", x="0.5", y="0.5")
j = road()
ok([p["label"] for p in j["legs"]] == ["Застава", "Точка 2"] and j["legs"][0]["x"] == .2 and j["status"] == "plan" and not j["scale"] and "total" not in j,
   "точка у отмеченного места берёт его имя и встаёт в него; без масштаба дней нет")
ok("Масштаб карты не задан" in err(J_("leave")), "без масштаба в путь не выйти")
gm.post(f"/map/{mid}/scale", data={"csrf_token": gm.t, "width": "240"}, headers=FETCH)          # 0.24 мили в пикселе: 24 мили и 72 мили
do("leg", i="1", t="forest", label="Перевал")
j = road()
ok([p["miles"] for p in j["legs"]] == ["24 мили", "72 мили"] and j["total"]["miles"] == "96 миль" and j["total"]["days"] == "7 дней" and j["legs"][1]["label"] == "Перевал",
   f"24 мили дороги и 72 леса: 7 дней ({j['total']})")
ok(j["leave"] == "now" and j["now"] == "08:00", "в восемь утра выходят сейчас")
do("set", go="ride:normal", gallop="1")
ok(road()["total"]["days"] == "6 дней", "верхом с галопом: 56 часов пути по 9 ч 40 мин в день — шесть дней")
do("set", go="ship-sail")
ok(road()["hours"] == 24, "на паруснике сутки пути в день")
do("set", go="walk:normal", hours="10")
ok(road()["hours"] == 10 and road()["total"]["days"] == "6 дней", "десять часов в день — шесть дней")
do("set", hours="8", scout=f"pc:{HERO['Торин']}")
ok(pl.get(f"/map/{mid}/data").status_code == 404, "карта ещё не открыта игрокам")
gm.post(f"/map/{mid}/edit", data={"csrf_token": gm.t, "action": "publish", "on": "1"})
jp = pl.get(f"/map/{mid}/data").get_json()
ok("journey" not in jp and jp["road"] is None, "пока маршрут собирается, игрок о нём не знает")
for act in ("add", "leave", "next", "run", "meet", "nav", "lost", "stop", "set"):
    ok(J_(act, c=pl).status_code == 403, f"«{act}» — только Мастеру")

# ---------- в путь ----------
def skies(**days):
    """Закрепить погоду дней пути: по умолчанию ясно, d6="storm" — буря на шестой."""
    row = q("SELECT id, data FROM journeys WHERE status = 'road'")[0]
    d = json.loads(row["data"])
    d["sky"] = {str(n): days.get(f"d{n}", "clear") for n in range(1, 30)}
    x("UPDATE journeys SET data = ? WHERE id = ?", (json.dumps(d, ensure_ascii=False), row["id"]))


do("leave")
skies()
j = road()
ok(j["status"] == "road" and j["day"] == 1 and j["days"] == 7 and "nav" not in j["rows"] and "march" not in j["rows"] and j["to"] == "Застава" and j["rows"]["meet"]["from"] == 18,
   "первый день: по дороге, искать путь не нужно")
ok("В маршруте" not in err(J_("add", x=".6", y=".5")) and "уже в пути" in err(J_("add", x=".6", y=".5")), "в пути маршрут не меняют")
r = do("next")
j = road()
ok(j["day"] == 2 and wt() == START + 1440 and j["legs"][0]["label"] == "Застава" and j["leg"] == 1 and "Нужно искать дорогу" in j["why"], "день прошёл: 24 мили, отряд у заставы, утро следующего дня, дальше лес")
last = q("SELECT * FROM map_path WHERE map_id = ? ORDER BY id DESC LIMIT 1", (mid,))[0]
ok(last["label"] == "Застава" and last["world_time"] == START + 480, "точка отмечена в пути отряда временем прихода: 16:00")
ok(q("SELECT COUNT(*) AS n FROM rests WHERE kind = 'long' AND status = 'closed'")[0]["n"] == 1 and len(q("SELECT 1 FROM rest_days WHERE status = 'open'")) >= 0, "ночь прошла спокойным долгим отдыхом")
log = [e["text"] for e in q("SELECT text FROM log_entries WHERE campaign_id = ? ORDER BY id DESC LIMIT 6", (cid,))]
ok(any(e.startswith("🥾 День 1 пути. Застава: отряд дошёл") for e in log), "в логе — день и точка")

# ---------- поиск дороги: игрок не знает ни Сл, ни итога ----------
SECRET = ("сбил", "потеря", "блужд", "lost", "nav_", '"nav":', "walked", '"at"', "Сл 15", '"dc"', "meet", "Встреч", '"days"')
do("nav")
reqs = q("SELECT * FROM roll_requests ORDER BY id DESC LIMIT 1")[0]
ok(reqs["dc"] is None and reqs["label"] and reqs["note"] == "Найти дорогу", "окно броска без Сл")
live = pl.get("/live", query_string={"cid": cid}).get_json()
one = next(r for r in live["rolls"] if r["url"].endswith(f"/roll/{reqs['id']}/{HERO['Торин']}"))
ok("15" not in json.dumps({k: v for k, v in one.items() if k not in ("url", "key", "hero_id", "bonus_n", "parts", "bonus")}, ensure_ascii=False), "в окне игрока Сл нет")
ok(road()["rows"]["nav"]["state"] == "ask" and road()["rows"]["nav"]["url"].endswith(f"/roll/{reqs['id']}/{HERO['Торин']}"), "Мастер ждёт ответа и может вписать сам")
r = pl.post(f"/roll/{reqs['id']}/{HERO['Торин']}", data={"csrf_token": pl.t, "die1": "3"}, headers=FETCH)
ok(r.get_json() == {"ok": True}, "ответ игроку — просто «принято»")
n = road()["rows"]["nav"]
ok(n["state"] == "lost" and n["dc"] == 15 and n["total"] < 15, "Мастер видит: не вышло")
ok("Впишите, сколько часов потеряно" in err(J_("next")), "дальше — только с потерянными часами")
do("lost", n="5")
before = road()


OWN = ('"at"', '"days"', '"nav":')      # чужие ключи: приглушение музыки, «дней прошло» в сцене пути, листание экрана с пульта


def leaks(name, text, skip=()):
    low = text.lower()
    bad = [s for s in SECRET if s.lower() in low and s not in skip]
    ok(not bad, f"{name}: ничего о потерянной дороге" + (f" — НАШЛОСЬ {bad}" if bad else ""))


def all_views(when):
    leaks(f"{when}, данные карты у игрока", text_of(pl.get(f"/map/{mid}/data")))
    page = pl.get(f"/campaign/{cid}/map?m={mid}").get_data(as_text=True)
    data = re.search(r'data-cm-json>(.*?)</script>', page, re.S).group(1)
    leaks(f"{when}, страница карты у игрока", json.dumps(json.loads(data), ensure_ascii=False))
    ok("journey-opts" not in page and "journey-gm.js" not in page, f"{when}: окон Мастера на странице игрока нет")
    leaks(f"{when}, /live игрока", json.dumps({k: v for k, v in pl.get("/live", query_string={"cid": cid}).get_json().items() if k != "rolls"}, ensure_ascii=False), OWN)
    logp = pl.get(f"/campaign/{cid}/log").get_data(as_text=True)
    ok("сбился" not in logp and "потеряно" not in logp, f"{when}: в логе игрока этого нет")
    party = pl.get(f"/campaign/{cid}/party").get_data(as_text=True)
    ok("сбился" not in party and "потеряно" not in party, f"{when}: на «Отряде» у игрока этого нет")
    gm.post("/tv/remote", data={"csrf_token": gm.t, "action": "page", "page": "map", "arg": str(mid)}, headers=FETCH)
    st = tv.get("/tv/state").get_json()
    leaks(f"{when}, состояние телевизора", json.dumps({k: v for k, v in st.items() if k in ("fx", "sky", "screen")}, ensure_ascii=False), OWN)
    fr = tv.get("/tv/frame").get_json()["html"]
    ok("Побережье" in fr and "сбил" not in fr and "потеря" not in fr and "days" not in fr, f"{when}: на экране телевизора этого нет")


all_views("утром")
do("next")
j = road()
walked = 24 + 3 * 1.5
ok(j["day"] == 3 and j["walked"] == round(walked) and j["at"][0] < j["seen"][0], f"прошли {j['walked']}, а игроки думают, что больше")
ok(any("отряд сбился, потеряно 5 часов" in e["text"] and e["gm_only"] for e in q("SELECT text, gm_only FROM log_entries ORDER BY id DESC LIMIT 5")), "строка о потерянной дороге — только Мастеру")
p = pl.get(f"/map/{mid}/data").get_json()["road"]
ok(abs(p["x"] - j["seen"][0]) < 1e-9 and p["day"] == 3 and p["goal"] == "Перевал" and len(p["route"]) == 1 and set(p) == {"status", "day", "x", "y", "goal", "route", "trail", "wx", "crew"} and p["trail"] == [],
   f"у игрока — день, место, цель, погода и дела, больше ничего ({sorted(p)})")
all_views("наутро")
scene = next(json.loads(e["data"]) for e in q("SELECT data FROM fx_events WHERE kind = 'travel' ORDER BY id DESC LIMIT 1"))
ok(abs(scene["b"][0] - j["seen"][0]) < 1e-9 and scene["to"] == "День 3", "сцена «Отряд в пути» ведёт туда, где отряд по мнению игроков")

# ---------- отмена ----------
gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})                            # строка Мастера о блужданиях отмены не держит
j = road()
ok(j["day"] == 2 and j["at"] == before["at"] and j["rows"]["nav"]["lost"] == 5 and wt() == START + 1440, "«Отменить» возвращает день, место, часы и бросок")
do("nav-set", v="ok")
ok(road()["rows"]["nav"]["state"] == "ok" and road()["rows"]["nav"]["lost"] is None, "Мастер решил сам: дорогу нашли")

# ---------- встреча ----------
ok("от 1 до 20" in err(J_("meet", n="25")), "к20 — от 1 до 20")
do("meet", n="17")
ok(not road()["rows"]["meet"]["hit"], "17 — спокойный день")
do("meet", n="18 3 4")
m_ = road()["rows"]["meet"]
ok(m_["hit"] and m_["next"] == [3, 4] and m_["dice"] == "2к8 × 10 фт." and m_["notice"]["rows"], "18 — встреча; остальные броски — на следующие дни")
ok("2к8" in err(J_("dist", n="17")), "сумма 2к8 не больше 16")
do("dist", n="9")
ok(road()["rows"]["meet"]["dist"] == 90, "9 на 2к8 — 90 футов")
grp = x("INSERT INTO vtt_groups (campaign_id, title, items, hidden, created_at) VALUES (?, 'Волки', ?, 0, '')",
        (cid, "[]"))
with A.app.app_context():
    wolf = next(p["ref"] for p in A.bestiary.picker(A.get_db()) if p["name"].strip().lower() == "волк")
x("UPDATE vtt_groups SET items = ? WHERE id = ?", (json.dumps([[wolf, 3]]), grp))
r = do("field", group=str(grp))
fid = int(r["url"].split("f=")[1])
f = q("SELECT * FROM campaign_maps WHERE id = ?", (fid,))[0]
toks = q("SELECT * FROM vtt_tokens WHERE map_id = ?", (fid,))
heroes, wolves = [t for t in toks if t["actor"].startswith("pc:")], [t for t in toks if t["monster"]]
gap = (sum(t["x"] for t in wolves) / 3 - sum(t["x"] for t in heroes) / len(heroes)) / f["grid_px"] * f["grid_ft"]
ok(f["title"] == "Лес, день 2" and len(heroes) == 2 and len(wolves) == 3 and all(t["hidden"] for t in wolves) and abs(gap - 90) <= 10 and not f["published"],
   f"новое поле: отряд слева, волки спрятаны в {gap:.0f} футах")
ok(road()["rows"]["meet"]["field"]["title"] == "Лес, день 2", "в окне дня — ссылка на поле")
do("field", field=str(fid))
ok(len(q("SELECT 1 FROM campaign_maps WHERE kind = 'field'")) == 1, "готовое поле берётся, новое не создаётся")

# ---------- до ближайшего события ----------
do("meet", n="5 3 4 19 2")
r = do("run")
j = road()
ok(j["day"] == 5 and j["why"] == ["Встреча"] and j["rows"]["meet"]["n"] == 19 and j["rows"]["meet"]["next"] == [2] and wt() == START + 4 * 1440,
   f"дни 2–4 прошли, на пятый встреча ({j['day']}, {j['why']})")
skies(d6="storm")
do("run")
j = road()
ok(j["day"] == 6 and len(j["why"]) == 1 and j["wx"]["hard"] and not j["wx"]["slow"], f"на шестой день буря — остановка ({j['why']})")
gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})
skies()
do("run")
j = road()
ok(j["day"] == 7 and j["why"] == ["Броски на встречи кончились"], f"вписанные броски кончились — остановка ({j['day']}, {j['why']})")
do("meet", n="")
r = do("run")
ok(r["done"] is True and "journey" in r["data"] or r["done"], "дошли")
ok(gm.get(f"/map/{mid}/data").get_json().get("journey") is None and q("SELECT status FROM journeys")[0]["status"] == "done", "маршрут закончен")
last = q("SELECT * FROM map_path WHERE map_id = ? ORDER BY id DESC LIMIT 1", (mid,))[0]
ok(last["label"] == "Перевал" and wt() == last["world_time"] == START + 6 * 1440 + 480, "прибытие на седьмой день к вечеру: 6 суток и 8 часов")
ok(tv.get("/tv/state").get_json()["sky"]["text"], "погода дня прибытия осталась на телевизоре")

# ---------- лишние часы: спасброски всем ----------
do("add", x="0.9", y="0.5")
do("set", hours="10", scout="")
do("leg", i="0", t="fields", label="Башня")
do("leave")
skies()
j = road()
ok(j["rows"]["march"]["saves"] == [{"hour": 9, "dc": 11}, {"hour": 10, "dc": 12}] and "Идут дольше 8 часов" in j["why"] and j["rows"]["nav"]["who"], "десять часов: два спасброска; проводник выбран сам — лучшее Выживание")
do("march")
rolls = q("SELECT r.id, r.dc, t.character_id FROM roll_requests r JOIN roll_request_to t ON t.request_id = r.id WHERE r.closed = 0 AND r.meta LIKE '%march%' ORDER BY r.id")
ok(len(rolls) == 4 and sorted({r["dc"] for r in rolls}) == [11, 12], "обоим героям по два броска")
mine = [r for r in rolls if r["character_id"] == HERO["Элара"]]
ok(pl.post(f"/roll/{mine[0]['id']}/{HERO['Элара']}", data={"csrf_token": pl.t, "die1": "20"}, headers=FETCH).status_code == 403, "за чужого героя бросок не вписать")
pl2.post(f"/roll/{mine[0]['id']}/{HERO['Элара']}", data={"csrf_token": pl2.t, "die1": "2"}, headers=FETCH)
gm.post(f"/roll/{mine[1]['id']}/{HERO['Элара']}", data={"csrf_token": gm.t, "die1": "20"}, headers=FETCH)
with A.app.test_request_context():
    exh = A.load_char_state(HERO["Элара"])["exhaustion"]
el = next(h for h in road()["rows"]["march"]["heroes"] if h["name"] == "Элара")
ok(exh == 1 and [x_["ok"] for x_ in el["rolls"]] == [False, True], "провал — истощение 1 само, успех — ничего")
do("hours", n="8")
ok("march" not in road()["rows"] and not q("SELECT 1 FROM roll_requests WHERE closed = 0 AND meta LIKE '%march%'"), "передумали идти дольше — окна у игроков закрылись")

# ---------- дела в пути ----------
r = J_("job", c=pl, key=f"pc:{HERO['Торин']}", job="track", row="front")
ok(r.status_code == 200, "игрок сам выбирает дело своего героя")
ok(J_("job", c=pl, key=f"pc:{HERO['Элара']}", job="map").status_code == 403, "чужому герою дело не выбрать")
crew = {p["name"]: p for p in r.get_json()["data"]["road"]["crew"]}
ok(crew["Торин"]["job"] == "track" and crew["Торин"]["row"] == "front" and crew["Торин"]["mine"] and not crew["Элара"]["mine"] and "pp" not in crew["Элара"], "дела видны всем, менять можно своё")
# НПС отряда в «Делах в пути»: игрокам и телевизору — как на «Отряде»: кого Мастер не показал, того нет; имя не открыто — «???» (NS-03)
NPCS = [x("INSERT INTO npcs (campaign_id, name, data, revealed, listed, companion, created_at, updated_at) VALUES (?, ?, '{}', ?, ?, 1, ?, ?)", (cid, n_, rev, lst, A.now(), A.now()))
        for n_, lst, rev in (("Зорг-Тайный", 0, "[]"), ("Мара-Безымянная", 1, "[]"), ("Рагнар", 1, '["name"]'))]
seen = [p["name"] for p in pl.get(f"/map/{mid}/data").get_json()["road"]["crew"]]
ok(seen.count("???") == 1 and "Рагнар" in seen and not {"Зорг-Тайный", "Мара-Безымянная"} & set(seen), f"НПС отряда в делах пути игроку: открытый по имени, без имени — «???», не показанного нет: {seen}")
gm.post("/tv/remote", data={"csrf_token": gm.t, "action": "page", "page": "map", "arg": str(mid)}, headers=FETCH)
onair = json.dumps([tv.get("/tv/state").get_json(), tv.get("/tv/frame").get_json(), tv.get(f"/map/{mid}/data").get_json()], ensure_ascii=False)
ok("Зорг-Тайный" not in onair and "Мара-Безымянная" not in onair, "телевизору имён неназванных НПС тоже нет")
ok({"Зорг-Тайный", "Мара-Безымянная", "Рагнар"} <= {p["name"] for p in road()["crew"]}, "Мастер видит всех по именам")
x("DELETE FROM npcs WHERE id IN (%s)" % ",".join(str(i) for i in NPCS))
do("scout", key=f"pc:{HERO['Элара']}")
do("meet", n="20")
nt = road()["rows"]["meet"]["notice"]
ok(nt["rows"] == [] and "Торин идёт по следу" in nt["busy"] and "Элара ищет дорогу" in nt["busy"], "кто занят, опасность не замечает")
J_("job", c=pl, key=f"pc:{HERO['Торин']}", job="watch", row="front")
ok(road()["rows"]["meet"]["notice"]["rows"][0]["who"] == "Торин", "следящий впереди — с его пассивным Восприятием")

# ---------- привал и бой ----------
r = do("camp")
ok(r["url"].endswith("/party#rest-long") and road()["out"], "«Встать лагерем»: дневной переход пройден, открывается «Отдых»")
t0 = wt()
ok(t0 % 1440 == 8 * 60 or (t0 % 1440) == 0, f"часы — у вечера, за восемь часов до утра ({t0 % 1440 // 60}:00)")
gm.post(f"/campaign/{cid}/rest", data={"csrf_token": gm.t, "kind": "long", "night": "over", "hours": "2", "pc": [str(i) for i in HERO.values()]})
ok(road()["rows"]["camp"]["state"] == "broken", "отдых сорван — день об этом знает")
rests = len(q("SELECT 1 FROM rests"))
do("meet", n="")
do("next")
ok(len(q("SELECT 1 FROM rests")) == rests and road()["day"] == 2, "второго отдыха за эту ночь сайт не добавил")
x("INSERT INTO combats (campaign_id, updated_at) VALUES (?, '')", (cid,))
ok("Идёт бой" in err(J_("next")), "в бою дорога стоит")
x("DELETE FROM combats")

# ---------- погода ----------
do("sky", kind="storm")
j = road()
ok(j["wx"]["hard"] and j["wx"]["kind"] == "storm" and not j["wx"]["slow"], "бурю поставил Мастер; сама она отряд не замедляет")
a0 = j["at"][0]
d_plain = R.go_along(j["at"], 0, [{"x": .9, "y": .5, "t": "fields"}], 8, W, (1000, 500, .24), N)["at"][0] - a0
do("slow", on="1")
do("nav-set", v="ok")
do("next")
j = road()
moved = (j["at"][0] if j else .9) - a0
ok(moved < d_plain * .75, f"с согласия Мастера — вдвое медленнее ({moved:.4f} против {d_plain:.4f})")
gm.post("/tv/remote", data={"csrf_token": gm.t, "action": "page", "page": "map", "arg": str(mid)}, headers=FETCH)
frame = tv.get("/tv/frame").get_json()["html"]
ok(tv.get("/tv/state").get_json()["screen"]["page"] == "map" and f"В пути, день {road()['day']}" in frame and "куда: Башня" in frame and "tvm-road" in frame and "tv-wx" in frame, "карта на телевизоре: день, цель, путь впереди и погода")
leaks("карта на телевизоре", frame)
ok(tv.get("/tv/state").get_json()["sky"]["text"] and pl.get(f"/map/{mid}/data").get_json()["road"]["wx"]["text"], "погоду видят телевизор и игроки")

# ---------- «Отряд сюда» посреди дороги и «Остановиться» ----------
gm.post(f"/map/{mid}/path", data={"csrf_token": gm.t, "x": "0.6", "y": "0.8", "label": "Овраг"}, headers=FETCH)
ok(road()["at"] == [.6, .8], "Мастер переставил отряд — маршрут продолжается отсюда")
do("stop")
ok(gm.get(f"/map/{mid}/data").get_json().get("journey") is None and q("SELECT status FROM journeys ORDER BY id DESC LIMIT 1")[0]["status"] == "stopped", "маршрут остановлен")

# ---------- настройки кампании ----------
form = gm.get(f"/campaign/{cid}/edit").get_data(as_text=True)
ok('name="pr_road_form"' in form and 'id="road-rules"' in form and form.count('name="pr_road_') == 9, "в настройках кампании есть раздел «Дорога»")
ok("Встречи в пути" in form and "meet_from" in form, "порог встречи — в «Числах правил»")
camp = q("SELECT name, number FROM campaigns WHERE id = ?", (cid,))[0]
gm.post(f"/campaign/{cid}/edit", data={"csrf_token": gm.t, "name": camp["name"], "number": camp["number"], "status": "current",
                                       "pr_road_form": "1", "pr_road_show": "path", "pr_road_nav": "day", "pr_road_rest": "ask"})
ok(json.loads(q("SELECT party_rules FROM campaigns WHERE id = ?", (cid,))[0]["party_rules"])["road"] == {"show": "path", "nav": "day", "rest": "ask", "jobs": False, "weather": False},
   "форма настроек сохраняет все пять пунктов")
gm.post(f"/campaign/{cid}/edit", data={"csrf_token": gm.t, "name": camp["name"], "number": camp["number"], "status": "current"})
ok('"path"' in q("SELECT party_rules FROM campaigns WHERE id = ?", (cid,))[0]["party_rules"], "старая страница без раздела настройки не сбрасывает")
do("add", x="0.9", y="0.5")
do("set", hours="8")
do("leave")
p = pl.get(f"/map/{mid}/data").get_json()["road"]
ok(set(p) == {"status", "day", "x", "y", "goal", "route", "trail"} and p["goal"] == "" and p["route"] == [], "«только пройденный путь»: цели, погоды и дел у игрока нет")
ok("Башня" not in " ".join(e["text"] for e in q("SELECT text FROM log_entries ORDER BY id DESC LIMIT 1")), "и в логе цель не названа")
rests = len(q("SELECT 1 FROM rests"))
do("run")
ok(road()["why"] == ["Вечер, пора вставать лагерем"] or road() is None or "отряд дошёл" in " ".join(road()["why"]), "ночёвки решает Мастер — остановка вечером")
ok(len(q("SELECT 1 FROM rests")) == rests, "и сам отдых не начинается")
ok(tv.get("/tv/state").get_json()["sky"] is None or not road(), "погода выключена — на телевизоре её нет")
ok(J_("job", c=pl, key=f"pc:{HERO['Торин']}", job="map").status_code == 403, "дела выключены — менять нечего")

# ---------- без календаря ----------
do("stop") if road() else None
x("UPDATE campaigns SET world_time = NULL, party_rules = '{}' WHERE id = ?", (cid,))
do("add", x="0.2", y="0.5")
ok("arrive" not in road()["total"] and road()["total"]["n"] > 0 and road()["leave"] == "", "без календаря — дни без даты прибытия")
do("leave")
d0 = road()["day"]
do("next")
ok(road() is None or road()["day"] == d0 + 1, "и день проходит без часов мира")
print("ALL OK")
