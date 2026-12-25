"""«Новая глава» — сцена начала и конца сессии (turntables/chapter.py, static/fx-moments.js):
что вписывает Мастер в окнах «Начать сессию» и «Завершить сессию» и на странице подготовки, и что уходит в сцену."""
import json
import os

from common import *
import seed  # noqa: F401
from turntables import chapter as CH
from turntables import session_intro as I
from turntables import world_calendar as C

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
read = lambda p: open(os.path.join(ROOT, p), encoding="utf-8").read()
gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
gm.post("/admin", data={"csrf_token": gm.t, "action": "create", "username": "tvuser", "password": "secret12", "role": "spectator"})
tv = A.app.test_client()
tv.post("/login", data={"csrf_token": tok(tv.get("/login").get_data(as_text=True)), "username": "tvuser", "password": "secret12"})


def fx(c, kind):
    return [e["data"] for e in c.get("/live").get_json()["fx"] if e["kind"] == kind]


def tv_fx(kind):
    return [e["data"] for e in tv.get("/tv/state").get_json()["fx"] if e["kind"] == kind]


def live(action, **data):
    return gm.post(f"/campaign/{cid}/session/live", data=dict(csrf_token=gm.t, action=action, **data))


def chapter_of(number):
    return json.loads(q("SELECT chapter FROM sessions WHERE campaign_id = ? AND number = ?", (cid, number))[0]["chapter"])


# ---------- слова ----------
ok(CH.next_text("2026-12-19") == "в субботу, 19 декабря" and CH.next_text("2026-12-15") == "во вторник, 15 декабря" and CH.next_text("") == "",
   "день следующей встречи — словами: «в субботу, 19 декабря»")
ok(CH._day("19.12.2026") == "2026-12-19" and CH._day("2026-12-19") == "2026-12-19" and CH._day("скоро") == "" and CH._day("31.02.2026") == "",
   "дата читается и из поля даты, и из «Даты игры»; чего не бывает — отбрасывается")
ok(CH.clean({"n": "7", "date": "  14   Марта ", "epigraph": None, "next": "x", "teaser": "т" * 300})
   == {"n": 7, "date": "14 Марта", "epigraph": None, "next": "", "teaser": "т" * 200}, "записанное о главе всегда приводится к порядку")
ok(I.SPLASH_SEC == 6.4 and "dur: 6400" in read("static/fx-moments.js") and "dur = 6.4" in read("static/session-prep.js"),
   "заставка во вступлении длится столько же, сколько сама сцена")

# ---------- окно «Начать сессию» ----------
page = gm.get(f"/campaign/{cid}/party").get_data(as_text=True)
dlg = page.split('id="ses-dialog"', 1)[1].split("</dialog>", 1)[0]
ok(all(f'name="{n}"' in dlg for n in ("title", "chapter", "world_date", "epigraph", "chapter_for")), "в окне «Начать сессию» — название, глава, дата в мире и эпиграф")
ok("data-chapter-preview" in dlg and "chapter.js" in page and "календарь мира не задан" in dlg, "там же — «Показать на телевизоре»; без календаря дата не подставляется")

# календарь мира не задан: сцена без даты
live("start", number="1")
ok(fx(pl, "session-start") == [{"number": 1, "sub": "Начинаем!"}] and chapter_of(1)["n"] is None,
   "быстрый старт без названия — сцена покажет только «Глава 1»")
page = gm.get(f"/campaign/{cid}/party").get_data(as_text=True)
stop = page.split('id="stop-dialog"', 1)[1].split("</dialog>", 1)[0]
ok('name="next_day"' not in stop and 'name="teaser"' in stop and 'name="end_combat"' not in stop and 'data-sure="Завершить сессию' not in page,
   "«Завершить сессию» — всегда окно: фраза-тизер, без дня следующей встречи (про бой — только когда он идёт)")
live("stop")
ok(fx(pl, "session-end") == [{"number": 1}], "конец сессии без подробностей — «Конец главы 1» и «до встречи за столом»")
x("DELETE FROM fx_events")

# ---------- календарь задан: дата подставляется сама ----------
gm.post(f"/campaign/{cid}/time", data={"csrf_token": gm.t, "action": "set", "year": "1024", "month": "2", "day": "14", "time": "19:30"})
wt = q("SELECT world_time FROM campaigns WHERE id = ?", (cid,))[0]["world_time"]
row = q("SELECT data FROM calendars WHERE is_default = 1")
today = C.date_text(wt, C.load(row[0]["data"] if row else None))
dlg = gm.get(f"/campaign/{cid}/party").get_data(as_text=True).split('id="ses-dialog"', 1)[1].split("</dialog>", 1)[0]
ok(f'placeholder="{today}"' in dlg and 'name="chapter_for" value="2"' in dlg, "окно подсказывает сегодняшний день в мире и номер следующей сессии")

# предпросмотр на телевизоре: только телевизор, ничего не сохраняется
r = gm.post(f"/campaign/{cid}/session/chapter-preview", data={"csrf_token": gm.t, "number": "2", "title": "Тропа под корнями", "chapter": "", "world_date": "",
                                                              "epigraph": "Ранее: отряд нашёл карту."})
want = {"number": 2, "sub": "Тропа под корнями", "title": "Тропа под корнями", "date": today, "epigraph": "Ранее: отряд нашёл карту."}
ok(r.get_json() == {"ok": True} and tv_fx("tv-session-start") == [want], "«Показать на телевизоре» — сцена с вписанным уходит на телевизор")
ok(not fx(pl, "tv-session-start") and not fx(pl, "session-start") and not q("SELECT 1 FROM sessions WHERE campaign_id = ? AND number = 2", (cid,)),
   "игроки предпросмотр не видят, сессия не начинается и ничего не сохраняется")
ok(pl.post(f"/campaign/{cid}/session/chapter-preview", data={"csrf_token": pl.t, "number": "2"}).status_code == 403, "предпросмотр — только Мастеру")
x("DELETE FROM fx_events")

# начало сессии с названием и эпиграфом
live("start", number="2", chapter_for="2", title="  Тропа под корнями ", chapter="", world_date="", epigraph="Ранее: отряд нашёл карту.")
ok(fx(pl, "session-start") == [want] and tv_fx("session-start") == [want], "начало сессии: глава, название, дата из календаря и эпиграф — у всех и на телевизоре")
ok(q("SELECT title FROM sessions WHERE campaign_id = ? AND number = 2", (cid,))[0]["title"] == "Тропа под корнями"
   and chapter_of(2) == {"n": None, "date": "", "epigraph": "Ранее: отряд нашёл карту.", "next": "", "teaser": ""}, "название и эпиграф записаны у сессии")

# конец сессии: следующая встреча и тизер
live("stop", next_day="2026-12-19", teaser="Кто-то стучит в дверь таверны…")
ok(fx(pl, "session-end") == [{"number": 2, "title": "Тропа под корнями", "teaser": "Кто-то стучит в дверь таверны…"}],
   "конец сессии: «Продолжение следует… в субботу, 19 декабря» и фраза-тизер")
ok(chapter_of(2)["next"] == "2026-12-19" and chapter_of(2)["teaser"].startswith("Кто-то"), "они записаны у сессии")
x("DELETE FROM fx_events")

# продолжить старую сессию: окно было заполнено для другой — её название не трогаем
live("start", number="2", chapter_for="3", title="Чужое название", epigraph="")
d = fx(pl, "session-start")[0]
ok(d["title"] == "Тропа под корнями" and d["sub"] == "Тропа под корнями" and d["resumed"] is True and d["epigraph"].startswith("Ранее"),
   "продолжение прежней сессии: её название и эпиграф на месте, сцена знает, что это продолжение")
live("stop")
x("DELETE FROM fx_events")

# Мастер поправил номер главы и дату
live("start", number="3", chapter_for="3", title="Башня", chapter="9", world_date="3 Листопада 1024", epigraph="")
ok(fx(pl, "session-start") == [{"number": 3, "sub": "Башня", "title": "Башня", "chapter": 9, "date": "3 Листопада 1024"}],
   "поправленные глава и дата в мире идут в сцену вместо подставленных")
live("stop", next_day="", teaser="")
ok(fx(pl, "session-end") == [{"number": 3, "title": "Башня", "chapter": 9}], "конец той же сессии — с её номером главы")
x("DELETE FROM fx_events")

# ---------- страница подготовки и вступление ----------
gm.post(f"/campaign/{cid}/prep", data={"csrf_token": gm.t})
s4 = q("SELECT * FROM sessions WHERE campaign_id = ? AND status = 'planned' ORDER BY id DESC", (cid,))[0]
page = gm.get(f"/campaign/{cid}/session/{s4['id']}/prep").get_data(as_text=True)
ok('name="chapter"' in page and 'name="world_date"' in page and f'placeholder="{today}"' in page, "на странице подготовки — глава и дата в мире для заставки")
form = {"csrf_token": gm.t, "number": str(s4["number"]), "title": "Огни гавани", "date": "19.12.2026", "epigraph": "Ранее…", "ready": "1",
        "chapter": "12", "world_date": "", "order": "splash,highlight,song", "on_splash": "1", "splash_screen": "all", "frames": "[]"}
gm.post(f"/campaign/{cid}/session/{s4['id']}/prep", data=form)
ok(chapter_of(s4["number"])["n"] == 12 and chapter_of(s4["number"])["epigraph"] == "Ранее…", "подготовка сохраняет номер главы")
j = gm.post(f"/campaign/{cid}/session/{s4['id']}/preview", data=dict(form, title="Огни Серой гавани", where="here"), headers={"X-Requested-With": "fetch"}).get_json()
sp = j["run"]["steps"][0]
ok(sp["type"] == "splash" and sp["dur"] == 6.4 and (sp["title"], sp["chapter"], sp["date"], sp["epigraph"]) == ("Огни Серой гавани", 12, today, "Ранее…"),
   "предпросмотр вступления показывает заставку с тем, что сейчас в форме")
dlg = gm.get(f"/campaign/{cid}/party").get_data(as_text=True).split('id="ses-dialog"', 1)[1].split("</dialog>", 1)[0]
ok('value="Огни гавани"' in dlg and 'name="chapter" min="0" max="9999" value="12"' in dlg and 'value="Ранее…"' in dlg, "окно «Начать сессию» заполнено из подготовки")
live("start", number=str(s4["number"]), chapter_for=str(s4["number"]), title="Огни гавани", chapter="12", world_date="", epigraph="Ранее: шторм.")
run = json.loads(q("SELECT intro_run FROM sessions WHERE id = ?", (s4["id"],))[0]["intro_run"])
sp = run["steps"][0]
ok(not fx(pl, "session-start") and sp["type"] == "splash" and (sp["title"], sp["chapter"], sp["date"], sp["epigraph"]) == ("Огни гавани", 12, today, "Ранее: шторм."),
   "сессия со вступлением: заставку показывает вступление — с главой, датой и эпиграфом из окна")
ok(pl.get("/live").get_json()["intro"]["steps"][0]["title"] == "Огни гавани", "игрокам эти данные приходят вместе со вступлением")

# день следующей встречи подставляется из «Даты игры» запланированной сессии
gm.post(f"/campaign/{cid}/prep", data={"csrf_token": gm.t})
s5 = q("SELECT * FROM sessions WHERE campaign_id = ? AND status = 'planned' ORDER BY id DESC", (cid,))[0]
x("UPDATE sessions SET date = '26.12.2026' WHERE id = ?", (s5["id"],))
stop = gm.get(f"/campaign/{cid}/party").get_data(as_text=True).split('id="stop-dialog"', 1)[1].split("</dialog>", 1)[0]
ok("next_day" not in stop and "Следующая встреча" not in stop, "в окне «Завершить сессию» день следующей встречи не спрашивается")

# ---------- надпись на обложке летописи (одна на кампанию) и тизер заранее ----------
page = gm.get(f"/campaign/{cid}/party").get_data(as_text=True)
dlg = page.split('id="ses-dialog"', 1)[1].split("</dialog>", 1)[0]
ok('name="book_title"' in dlg and 'value=""' in dlg.split('name="book_title"', 1)[1].split(">", 1)[0], "в окне «Начать сессию» — надпись на обложке, по умолчанию пустая")
prep_page = gm.get(f"/campaign/{cid}/session/{s5['id']}/prep").get_data(as_text=True)
ok('name="book_title"' in prep_page and 'name="teaser"' in prep_page and 'name="next_day"' not in prep_page,
   "на странице подготовки — надпись на обложке и фраза-тизер для конца сессии")
form5 = {"csrf_token": gm.t, "number": str(s5["number"]), "title": "Шторм", "date": "26.12.2026", "epigraph": "", "ready": "1", "chapter": "", "world_date": "",
         "order": "", "splash_screen": "all", "frames": "[]", "book_title": "  Хроники   Перекрёстка ", "teaser": "Шаги на лестнице…", "next_day": "2027-01-09"}
gm.post(f"/campaign/{cid}/session/{s5['id']}/prep", data=form5)
ok(q("SELECT book_title FROM campaigns WHERE id = ?", (cid,))[0]["book_title"] == "Хроники Перекрёстка"
   and chapter_of(s5["number"])["teaser"] == "Шаги на лестнице…" and chapter_of(s5["number"])["next"] == "2027-01-09",
   "подготовка сохраняет надпись на обложке (для всей кампании), тизер и день следующей встречи")
x("UPDATE sessions SET chapter = json_set(chapter, '$.teaser', 'Кто там?') WHERE id = ?", (s4["id"],))
stop = gm.get(f"/campaign/{cid}/party").get_data(as_text=True).split('id="stop-dialog"', 1)[1].split("</dialog>", 1)[0]
ok('name="teaser" maxlength="200" value="Кто там?"' in stop, "окно «Завершить сессию» заполнено тизером, вписанным заранее")
x("DELETE FROM fx_events")
live("stop", next_day="", teaser="Кто там?")
ok(fx(pl, "session-end")[0].get("book") == "Хроники Перекрёстка", "конец сессии: на обложке — надпись кампании")
gm.post(f"/campaign/{cid}/session/chapter-preview", data={"csrf_token": gm.t, "number": "5", "title": "", "book_title": "Летопись Перекрёстка"})
ok(tv_fx("tv-session-start")[-1].get("book") == "Летопись Перекрёстка" and q("SELECT book_title FROM campaigns WHERE id = ?", (cid,))[0]["book_title"] == "Хроники Перекрёстка",
   "предпросмотр показывает вписанную надпись, но не сохраняет её")
gm.post(f"/campaign/{cid}/session/{s5['id']}/prep", data=dict(form5, book_title=""))
gm.post(f"/campaign/{cid}/session/chapter-preview", data={"csrf_token": gm.t, "number": "5"})
ok("book" not in tv_fx("tv-session-start")[-1], "надпись стёрли — на обложке только герб")
x("DELETE FROM fx_events")

# ---------- сама сцена и лаборатория ----------
js, css, lab = read("static/fx-moments.js"), read("static/fx-moments.css"), read("animation-lab/lab.js")
ok("FX.SCENES['session-start'] = {" in js and "FX.SCENES['session-end'] = {" in js and "sound: 'session'" in js and "sound: 'session-end'" in js,
   "сцены «Новая глава» заменяют прежнюю рамку; звуки — прежние события начала и конца сессии")
ok(".fxs-book-open" in css and ".fxs-book-close" in css and "Продолжение следует" in js, "летопись раскрывается и закрывается")
ok("title: 'Тропа под корнями', date:" in lab and "next: 'в субботу" not in lab and "Продолжение следует…</div>" in js, "обе сцены в лаборатории — с названием и датой; конец — без дня следующей встречи")
ok("title: st.title, date: st.date, epigraph: st.epigraph, book: st.book" in read("static/intro.js"), "вступление передаёт заставке название, дату, эпиграф и надпись на обложке")
ok("bookHTML(page, false, d.book, d.sign)" in js and "bookHTML(page, true, d.book, d.sign)" in js and ">Летопись<" not in js, "надпись на обложке — из данных сцены, «Летописи» по умолчанию больше нет")
print("ALL OK")
