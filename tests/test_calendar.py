"""Игровой календарь: дата в мире, шаги времени, отдых двигает часы (и отменяется), отметки сессий, события, календари мира."""
from common import *
import seed  # noqa: F401  (Мастер gm, игроки pl и pl2 с героями Торин и Элара)
from turntables import world_calendar as C

cfg = C.load(None)
ok(C.year_days(cfg) == 365 and len(cfg["months"]) == 12, "календарь по умолчанию — земной: 12 месяцев, 365 дней")
t = C.join(cfg, 1024, 2, 14, 19, 30)
s = C.split(t, cfg)
ok((s["year"], s["month_name"], s["day"], s["hour"], s["minute"]) == (1024, "Март", 14, 19, 30) and s["season"] == "spring", "дата туда и обратно")
ok(C.date_text(t, cfg) == "14 Марта 1024 н. э." and C.time_text(t) == "19:30" and s["part"]["name"] == "вечер", "подпись даты, времени и времени суток")
ok(C.join(cfg, 1, 11, 31, 23, 59) + 1 == C.join(cfg, 2, 0, 1), "после 31 декабря наступает 1 января следующего года")
ok(C.span_text(3 * 1440 + 4 * 60, cfg) == "3 дня 4 часа" and C.span_text(45) == "45 минут" and C.span_text(365 * 1440 + 1440, cfg) == "1 год 1 день",
   "«сколько прошло» по-человечески")
ok([C.passed(x) for x in ("1 день", "2 дня", "21 день", "11 дней", "1 час 20 минут", "1 минута", "31 минута", "1 год 12 дней", "совсем немного")]
   == ["прошёл 1 день", "прошло 2 дня", "прошёл 21 день", "прошло 11 дней", "прошёл 1 час 20 минут", "прошла 1 минута", "прошла 31 минута", "прошёл 1 год 12 дней", "прошло совсем немного"],
   "«прошёл 1 день», а не «прошло 1 день»")
ok(C.parse_months("Луна — 30 — зима\nСолнце - 28") == [{"name": "Луна", "days": 30, "season": "winter"}, {"name": "Солнце", "days": 28, "season": ""}]
   and C.parse_months("Без дней") is None, "разбор месяцев из формы")

gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
page = gm.get(f"/campaign/{cid}/calendar").get_data(as_text=True)
ok("Время в мире ещё не задано" in page and 'name="month"' in page, "пока время не задано — Мастер видит форму начала")
ok(pl.post(f"/campaign/{cid}/time", data={"csrf_token": pl.t, "action": "set", "year": "1", "month": "0", "day": "1"}).status_code == 403,
   "задавать время может только Мастер")
gm.post(f"/campaign/{cid}/time", data={"csrf_token": gm.t, "action": "set", "year": "1024", "month": "2", "day": "14", "time": "19:30"})
wt = q("SELECT world_time FROM campaigns WHERE id = ?", (cid,))[0]["world_time"]
ok(wt == t, "Мастер задал 14 Марта 1024, 19:30")
gm.post(f"/campaign/{cid}/time", data={"csrf_token": gm.t, "action": "add", "minutes": str(8 * 60)})
ok(C.split(q("SELECT world_time FROM campaigns WHERE id = ?", (cid,))[0]["world_time"], cfg)["day"] == 15, "+8 часов — уже 15 Марта, 03:30")
party = pl.get(f"/campaign/{cid}/party").get_data(as_text=True)
ok("15 Марта" in party and "03:30" in party and "world-clock" in party, "игрок видит дату и время на «Отряде»")

# сессия запоминает время мира, долгий отдых двигает часы, отмена отдыха их возвращает
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
start = q("SELECT world_start FROM sessions WHERE number = 1 AND campaign_id = ?", (cid,))[0]["world_start"]
ok(start == t + 8 * 60, "начало сессии отмечено временем мира")
before = q("SELECT world_time FROM campaigns WHERE id = ?", (cid,))[0]["world_time"]
gm.post(f"/campaign/{cid}/rest", data={"csrf_token": gm.t, "kind": "long", "pc": [torin]})
gm.post(f"/rest/{q('SELECT MAX(id) i FROM rests')[0]['i']}/close", data={"csrf_token": gm.t})
ok(q("SELECT world_time FROM campaigns WHERE id = ?", (cid,))[0]["world_time"] == before + 8 * 60, "долгий отдых — +8 часов в мире")
ok(any("В мире прошло 8 часов" in r["text"] for r in q("SELECT text FROM log_entries")), "в логе отдыха — сколько прошло в мире")
gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})
ok(q("SELECT world_time FROM campaigns WHERE id = ?", (cid,))[0]["world_time"] == before, "отмена отдыха возвращает и часы")
gm.post(f"/campaign/{cid}/time", data={"csrf_token": gm.t, "action": "add", "minutes": str(2 * 1440)})
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "stop"})
ses = q("SELECT world_start, world_end FROM sessions WHERE number = 1 AND campaign_id = ?", (cid,))[0]
ok(ses["world_end"] - ses["world_start"] == 2 * 1440, "конец сессии отмечен: за сессию прошло 2 дня")
cal = pl.get(f"/campaign/{cid}/calendar").get_data(as_text=True)
ok("Сессии во времени мира" in cal and "2 дня" in cal, "хроника сессий: сколько прошло за сессию")

# события: видимые и тайные
day = C.split(q("SELECT world_time FROM campaigns WHERE id = ?", (cid,))[0]["world_time"], cfg)["absday"]
gm.post(f"/campaign/{cid}/calendar/event", data={"csrf_token": gm.t, "day": str(day + 1), "title": "Праздник Урожая"})
gm.post(f"/campaign/{cid}/calendar/event", data={"csrf_token": gm.t, "day": str(day + 2), "title": "Засада культистов", "gm_only": "1"})
ok(pl.post(f"/campaign/{cid}/calendar/event", data={"csrf_token": pl.t, "day": str(day), "title": "x"}).status_code == 403, "события ставит Мастер")
cal_pl, cal_gm = pl.get(f"/campaign/{cid}/calendar").get_data(as_text=True), gm.get(f"/campaign/{cid}/calendar").get_data(as_text=True)
ok("Праздник Урожая" in cal_pl and "Засада культистов" not in cal_pl and "Засада культистов" in cal_gm, "тайное событие видит только Мастер")
eid = q("SELECT id FROM calendar_events WHERE title = 'Праздник Урожая'")[0]["id"]
gm.post(f"/campaign/{cid}/calendar/event", data={"csrf_token": gm.t, "action": "delete", "id": str(eid)})
ok(not q("SELECT 1 FROM calendar_events WHERE id = ?", (eid,)), "событие удаляется")

# календари мира: несколько календарей, у кампании — свой
ok(pl.get("/calendars").status_code == 403 and pl.post("/calendars/save", data={"csrf_token": pl.t, "name": "x"}).status_code == 403,
   "календари мира правит только Мастер")
page = gm.get("/calendars").get_data(as_text=True)
ok("Земной календарь" in page and "основной" in page, "в галерее — основной календарь по умолчанию, перенесённый из прежнего")
ok("Январь" in gm.get("/calendars/new?tpl=earth").get_data(as_text=True), "новый календарь из заготовки «Как на Земле»")
ok("tpl=default" not in page and "default" not in C.TEMPLATES,
   "у основного календаря нет отдельной заготовки")

form = {"csrf_token": gm.t, "name": "Календарь Пепла",
        "season_key": ["cold", "warm"], "season_name": ["Стужа", "Зной"], "season_color": ["frost", "ember"],
        "month_name": ["Первый", "Второй"], "month_days": ["30", "40"], "month_season": ["cold", "warm"], "month_gen": ["", "Вторых"],
        "weekday": ["Раз", "Два", "Три", "Четыре", "Пять"],
        "era_name": ["Старая эпоха", "Эпоха Пепла"], "era_short": ["С.Э.", "Э.П."], "era_years": ["100", ""],
        "use": [str(cid)]}
r = gm.post("/calendars/save", data=form)
calid = q("SELECT id FROM calendars WHERE data LIKE '%Календарь Пепла%'")[0]["id"]
ok(r.status_code == 302 and q("SELECT calendar_id FROM campaigns WHERE id = ?", (cid,))[0]["calendar_id"] == calid,
   "Мастер создал свой календарь и отдал его кампании")
own = C.load(q("SELECT data FROM calendars WHERE id = ?", (calid,))[0]["data"])
ok([x["name"] for x in own["seasons"]] == ["Стужа", "Зной"] and own["seasons"][1]["color"] == "ember" and own["week"] == 5
   and own["weekdays"][0] == "Раз" and C.year_days(own) == 70 and own["months"][1].get("gen", C.gen("Второй")) == "Вторых",
   "свои сезоны с цветом, неделя из пяти дней, длина месяцев и форма «в дате»")
ok(C.era_of(own, 100) == (0, 100) and C.era_of(own, 101) == (1, 1) and own["eras"][-1]["years"] == 0
   and C.date_text(C.join(own, 101, 1, 3), own) == "3 Вторых 1 Э.П." and C.date_text(C.join(own, 100, 0, 1), own).endswith(" 100 С.Э."),
   "эпохи: прошла старая — счёт лет начат заново, последняя идёт сейчас")
cal = gm.get(f"/campaign/{cid}/calendar?y=101&m=1").get_data(as_text=True)
ok("Второй" in cal and "Зной" in cal and "Раз" in cal and "Календарь Пепла" in cal, "календарь кампании живёт по своему календарю")
gm.post(f"/campaign/{cid}/time", data={"csrf_token": gm.t, "action": "set", "era": "1", "year": "2", "month": "1", "day": "5", "time": "08:00"})
ok(q("SELECT world_time FROM campaigns WHERE id = ?", (cid,))[0]["world_time"] == C.join(own, 102, 1, 5, 8, 0),
   "дату задают годом внутри выбранной эпохи")
jump = gm.get(f"/campaign/{cid}/calendar?m=1&ey=37&era=0").get_data(as_text=True)
ok("<h2>Второй <span>37 С.Э.</span></h2>" in jump and 'name="ey" min="1" max="99999" value="37"' in jump
   and '<option value="0" selected>Старая эпоха (С.Э., 100 лет)</option>' in jump,
   "«Перейти к месяцу»: месяц, год и эпоха открывают нужный месяц, в окне перехода выбрано то же")
ok("<h2>Второй <span>100 С.Э.</span></h2>" in gm.get(f"/campaign/{cid}/calendar?m=1&ey=500&era=0").get_data(as_text=True),
   "год больше длины прошедшей эпохи — последний год этой эпохи, а не следующая эпоха")
ok("<h2>Первый <span>5 Э.П.</span></h2>" in pl.get(f"/campaign/{cid}/calendar?m=0&ey=5&era=1").get_data(as_text=True)
   and "<h2>Первый <span>3 Э.П.</span></h2>" in pl.get(f"/campaign/{cid}/calendar?m=0&ey=3").get_data(as_text=True),
   "игрок тоже может перейти к месяцу; без эпохи — год идущей эпохи")

bad = dict(form, id=str(calid), month_name=["", "Второй"], name="Календарь Пепла — правка")
r = gm.post("/calendars/save", data=bad)
txt = r.get_data(as_text=True)
ok(r.status_code == 400 and "Месяц 1: впишите название." in txt and "Календарь Пепла — правка" in txt
   and C.load(q("SELECT data FROM calendars WHERE id = ?", (calid,))[0]["data"])["months"][0]["name"] == "Первый",
   "ошибка в форме: календарь не меняется, вписанное остаётся на месте")

gm.post(f"/calendars/{calid}/copy", data={"csrf_token": gm.t})
copy = q("SELECT id FROM calendars WHERE data LIKE '%Копия: Календарь Пепла%'")[0]["id"]
ok(C.year_days(C.load(q("SELECT data FROM calendars WHERE id = ?", (copy,))[0]["data"])) == 70, "копия календаря")
# одинаковые имена нумеруются: «Имя 2», «Имя 3»…
def named(name):
    return [x["id"] for x in q("SELECT id, data FROM calendars") if C.load(x["data"])["name"] == name]


gm.post(f"/calendars/{calid}/copy", data={"csrf_token": gm.t})
gm.post(f"/calendars/{calid}/copy", data={"csrf_token": gm.t})
ok(named("Копия: Календарь Пепла 2") and named("Копия: Календарь Пепла 3"), "следующие копии получают номер: «Копия: Календарь Пепла 2», «… 3»")
ok('value="Лунный календарь"' in gm.get("/calendars/new?tpl=lunar").get_data(as_text=True), "имя из заготовки свободно — без номера")
ok('value="Земной календарь 2"' in gm.get("/calendars/new?tpl=earth").get_data(as_text=True),
   "«Земной календарь» уже занят основным — новый из этой заготовки получает номер")
twin = dict(form, name="Календарь Пепла", use=[])
r = gm.post("/calendars/save", data=twin)
ok(named("Календарь Пепла 2") and "добавлен номер" in gm.get(r.headers["Location"]).get_data(as_text=True),
   "новый календарь с занятым именем — «Календарь Пепла 2», и Мастеру сказано почему")
gm.post("/calendars/save", data=dict(twin, id=str(named("Календарь Пепла 2")[0]), name="Календарь Пепла 2"))
gm.post("/calendars/save", data=dict(form, id=str(calid)))
ok(named("Календарь Пепла 2") and named("Календарь Пепла") == [calid], "своё имя при сохранении не нумеруется")
gm.post("/calendars/save", data=dict(twin, name="Год 1024"))
gm.post("/calendars/save", data=dict(twin, name="Год 1024"))
ok(named("Год 1024") and named("Год 1024 2"), "число в конце имени — часть имени: вторая «Год 1024» становится «Год 1024 2»")
for k in named("Копия: Календарь Пепла 2") + named("Копия: Календарь Пепла 3") + named("Календарь Пепла 2") + named("Год 1024") + named("Год 1024 2"):
    gm.post(f"/calendars/{k}/delete", data={"csrf_token": gm.t})
old = q("SELECT id FROM calendars WHERE is_default = 1")[0]["id"]
free = [x["id"] for x in q("SELECT id FROM campaigns WHERE calendar_id IS NULL")]
gm.post(f"/calendars/{copy}/default", data={"csrf_token": gm.t})
ok(q("SELECT id FROM calendars WHERE is_default = 1")[0]["id"] == copy
   and all(q("SELECT calendar_id FROM campaigns WHERE id = ?", (k,))[0]["calendar_id"] == old for k in free),
   "новый основной календарь: прежние кампании остаются на своём")

r = gm.post(f"/campaign/{cid}/calendar/use", data={"csrf_token": gm.t, "calendar": str(old), "next": "//чужой.сайт/"})
ok(q("SELECT calendar_id FROM campaigns WHERE id = ?", (cid,))[0]["calendar_id"] == old and "чужой" not in r.headers["Location"],
   "кампанию можно перевести на другой календарь, возврат — только внутри сайта")
ok(gm.post(f"/campaign/{cid}/calendar/use", data={"csrf_token": gm.t, "calendar": "99999"}).status_code == 400, "несуществующий календарь не выбрать")

gm.post(f"/calendars/{old}/delete", data={"csrf_token": gm.t})
gm.post(f"/calendars/{calid}/delete", data={"csrf_token": gm.t})
ok(q("SELECT calendar_id FROM campaigns WHERE id = ?", (cid,))[0]["calendar_id"] is None
   and [x["id"] for x in q("SELECT id FROM calendars")] == [copy], "календари удаляются, их кампании живут по основному")
gm.post(f"/calendars/{copy}/delete", data={"csrf_token": gm.t})
ok([x["id"] for x in q("SELECT id FROM calendars")] == [copy], "единственный календарь не удалить")
# перенос прежнего единственного календаря (таблица world_calendar) в основной
import json, sqlite3  # noqa: E402
from turntables import calendars as CS  # noqa: E402
db = sqlite3.connect(":memory:")
db.executescript("CREATE TABLE campaigns (id INTEGER PRIMARY KEY); INSERT INTO campaigns VALUES (1);"
                 "CREATE TABLE world_calendar (id INTEGER PRIMARY KEY, data TEXT)")
db.execute("INSERT INTO world_calendar VALUES (1, ?)", (json.dumps({"era": "ЭП", "week": 5, "weekdays": ["Пн", "Вт", "Ср", "Чт", "Пт"],
           "months": [{"name": "Первый", "days": 30, "season": "spring"}, {"name": "Второй", "days": 31, "season": "autumn"}]}, ensure_ascii=False),))
CS.upgrade(db)
CS.upgrade(db)
rows = db.execute("SELECT data, is_default FROM calendars").fetchall()
moved = C.load(rows[0][0])
ok(len(rows) == 1 and rows[0][1] == 1 and [m["name"] for m in moved["months"]] == ["Первый", "Второй"] and moved["week"] == 5
   and moved["eras"][-1]["short"] == "ЭП" and moved["months"][0]["season"] in C.season_map(moved)
   and db.execute("SELECT calendar_id FROM campaigns").fetchone()[0] is None,
   "прежний календарь Мастера стал основным: месяцы, неделя, эпоха и сезоны на месте, повторный запуск ничего не дублирует")
ok(gm.get("/calendar/settings").status_code == 404, "прежнего текстового поля настроек больше нет")
print("ALL OK")
