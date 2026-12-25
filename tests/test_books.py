"""Книги для игроков: кто что читает, вырванные и скрытые страницы, листы, полки, показ отряду, телевизор, картинки.

Главное — утечки: игрок не узнаёт ни о скрытых страницах, ни о том, сколько листов вырвано и что в них."""
import io
import json
import re
import sqlite3
from html import unescape

from PIL import Image

from common import *
import seed
from turntables import books as BK

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
out, tv = client("out"), client("tvset")
x("UPDATE users SET role = 'spectator' WHERE username = 'tvset'")
cid, uid = seed.cid, seed.uid
torin = q("SELECT id FROM characters WHERE name = 'Торин'")[0]["id"]
elara = q("SELECT id FROM characters WHERE name = 'Элара'")[0]["id"]


def act(c, do, _cid=None, **m):
    r = c.post(f"/campaign/{_cid or cid}/books/act", data={"csrf_token": c.t, "do": do, "data": json.dumps(m)})
    return r.status_code, (r.get_json(silent=True) or {})


def gmdo(do, **m):
    code, j = act(gm, do, **m)
    assert code == 200, (do, code, j)
    return j


def book(c, bid):
    r = c.get(f"/books/{bid}.json")
    return r.status_code, (r.get_json(silent=True) or {})


def toasts(name):
    return q("SELECT text, url FROM toasts WHERE user_id = ? AND dismissed = 0 ORDER BY id", (uid[name],))


def full(bid):
    return gm.get(f"/campaign/{cid}/books/state?full={bid}").get_json()["full"][str(bid)]


def png(w=600, h=800, color=(120, 80, 40)):
    b = io.BytesIO()
    Image.new("RGB", (w, h), color).save(b, "PNG")
    b.seek(0)
    return b


def upload(c, name="Лист 7.png", data=None):
    r = c.post(f"/campaign/{cid}/books/upload", data={"csrf_token": c.t, "image": (data or png(), name)}, content_type="multipart/form-data")
    return r.status_code, (r.get_json(silent=True) or {})


def code(c, url):
    r = c.get(url)
    n = r.status_code
    r.close()
    return n


uid.update({r["username"]: r["id"] for r in q("SELECT id, username FROM users")})

# --- новая книга лежит у Мастера, игроки её не видят ---
bid = gmdo("newBook")["made"]["id"]
gmdo("bookSet", book=bid, set={"title": "Дневник смотрителя", "author": "Орсо", "cover": {"c": "ink", "ic": "u-eye"}})
for col in ("#c8a24b", "violet"):
    gmdo("bookSet", book=bid, set={"cover": {"c": col}})
    ok(q("SELECT color FROM books WHERE id = ?", (bid,))[0]["color"] == col, "цвет обложки сохранён: " + col)
for col in ("#fff", "#12345G", '#123456"><b>', "red;x", 5):
    gmdo("bookSet", book=bid, set={"cover": {"c": col}})
    ok(q("SELECT color FROM books WHERE id = ?", (bid,))[0]["color"] == "violet", f"чужое вместо цвета не принимается: {col}")
gmdo("bookSet", book=bid, set={"cover": {"c": "ink", "ic": "u-eye"}})
c1, im = upload(gm)
ok(c1 == 200 and BK.IMG.match(im["img"]) and im["t"] == "Лист 7", "картинка страницы загружена, имя файла стало названием")
ITEMS = [{"t": "Начало", "text": "ОТКРЫТОЕ-1"}, {"t": "ВЫРВАНО-А", "text": "СЕКРЕТ-А", "st": "torn"}, {"t": "ВЫРВАНО-Б", "text": "СЕКРЕТ-Б", "st": "torn"},
         {"t": "СКРЫТО-В", "text": "СЕКРЕТ-В", "st": "hidden"}, {"t": "ВЫРВАНО-Г", "text": "СЕКРЕТ-Г", "st": "torn"}, {"t": "Рисунок", "img": im["img"]}]
gmdo("addPages", book=bid, items=ITEMS)
P = {p["t"]: p["id"] for p in full(bid)["pages"]}
ok([p["st"] for p in full(bid)["pages"]] == ["on", "torn", "torn", "hidden", "torn", "on"], "у книги «у Мастера» новые страницы сразу открыты, остальные — как заданы")
ok([book(c, bid)[0] for c in (pl, pl2, out, tv)] == [403] * 4 and book(gm, bid)[0] == 200, "книга у Мастера: игрокам отказ, Мастеру — «Как видит игрок»")
gmdo("bookSet", book=bid, set={"access": "party"})
ok(book(pl, bid)[0] == 403 and not toasts("pl"), "«Весь отряд» не открывает книгу, пока она у Мастера")
gmdo("bookSet", book=bid, set={"access": "owner"})

# --- у героя: читает хозяин, лишнего не знает ---
gmdo("move", book=bid, loc={"k": "hero", "id": torin})
t = toasts("pl")
ok(len(t) == 1 and "Дневник смотрителя" in t[0]["text"] and t[0]["url"].endswith(f"#tome-read-{bid}"), "хозяину — одно уведомление со ссылкой на книгу")
ok(not toasts("pl2"), "остальным о книге не сообщаем")
c1, b = book(pl, bid)
ok(c1 == 200 and [bool(v.get("torn")) for v in b["leaves"]] == [False, True, False], "вырванные подряд (и вокруг скрытой) слиты в один рваный край")
raw = json.dumps(b, ensure_ascii=False)
ok("ОТКРЫТОЕ-1" in raw and not re.search("ВЫРВАНО|СКРЫТО|СЕКРЕТ", raw), "в ответе игроку нет ни текста, ни названий вырванных и скрытых")
ok(not {"pages", "n", "on", "loc", "access"} & set(b) and P["СКРЫТО-В"] not in raw and P["ВЫРВАНО-Б"] not in raw and P["ВЫРВАНО-Г"] not in raw,
   "нет числа страниц и номеров скрытых листов")
ok(book(pl2, bid)[0] == 403 and book(out, bid)[0] == 403, "чужая книга с доступом «у кого она» — отказ")
ok(all(re.fullmatch(r"p[0-9a-f]{16}", p) for p in P.values()), "номера страниц случайные")
page = unescape(pl.get(f"/campaign/{cid}/party").get_data(as_text=True))
ok(not re.search("ВЫРВАНО|СКРЫТО|СЕКРЕТ", page), "и на странице отряда их нет")
live = pl.get(f"/live?cid={cid}").get_json()
ok(str(cid) in live["books"] and "tv" not in live["books"][str(cid)] and not re.search("ВЫРВАНО|СКРЫТО|СЕКРЕТ", json.dumps(live, ensure_ascii=False)), "в /live игроку — только номер правки")

# --- правка и разделы Мастера игроку закрыты ---
for url in (f"/campaign/{cid}/books", f"/campaign/{cid}/books/state"):
    ok(code(pl, url) in (302, 403), f"{url}: игроку закрыто")
for do in ("page", "addPages", "movePage", "delPage", "giveSheet", "bookSet", "move", "newBook", "copyBook", "delBook", "newShelf", "shelfSet", "shelfTake", "delShelf", "tv", "tvgo", "tvmode"):
    assert act(pl, do, book=bid, page=P["СКРЫТО-В"], set={"st": "on"})[0] == 403, do
ok(full(bid)["pages"][3]["st"] == "hidden", "действия Мастера игроку запрещены")
ok(upload(pl)[0] in (302, 403), "и загрузка картинок тоже")
ok(gm.post(f"/campaign/{cid}/books/act", data={"do": "newBook", "data": "{}"}).status_code == 400, "без CSRF — отказ")
ok(act(out, "read", book=bid, page="cover")[0] == 403, "посторонний ничего не сделает")

# --- новая страница ---
gmdo("page", book=bid, page=P["СКРЫТО-В"], set={"st": "on"})
gmdo("page", book=bid, page=P["ВЫРВАНО-Г"], set={"st": "hidden"})
t = [r for r in toasts("pl") if "новая страница" in r["text"]]
ok(len(t) == 1 and t[0]["url"].endswith(f"#tome-read-{bid}-{P['СКРЫТО-В']}") and "СКРЫТО" not in t[0]["text"], "хозяину: «новая страница»")
ok(len([r for r in toasts("pl") if f"#tome-read-{bid}" in r["url"]]) == 1, "прежнее уведомление об этой книге заменено, а не добавлено")
b = book(pl, bid)[1]
ok([v.get("new") for v in b["leaves"] if not v.get("torn")] == [False, True, False], "отметка «новая» — на открытой странице")
act(pl, "read", book=bid, page=P["СКРЫТО-В"], seen=[P["СКРЫТО-В"]])
b = book(pl, bid)[1]
ok(not any(v.get("new") for v in b["leaves"]) and b["mark"] == P["СКРЫТО-В"], "увидел — отметка снята, место запомнено")
rd = gm.get(f"/live?cid={cid}").get_json()["books"][str(cid)]["reading"]
ok(len(rd) == 1 and rd[0]["name"] == "Торин" and rd[0]["t"] == "СКРЫТО-В", "Мастер видит, кто и где читает")
act(pl, "close", book=bid)
ok(gm.get(f"/live?cid={cid}").get_json()["books"][str(cid)]["reading"] == [], "закрыл — больше не читает")
log = json.dumps(q("SELECT * FROM log_entries" if q("SELECT 1 FROM sqlite_master WHERE name = 'log_entries'") else "SELECT * FROM log"), ensure_ascii=False)
gmdo("page", book=bid, page=P["СКРЫТО-В"], set={"st": "hidden"})
gmdo("addPages", book=bid, items=[{"t": "Позже", "text": "СЕКРЕТ-Д"}])
ok(full(bid)["pages"][-1]["st"] == "hidden" and "СЕКРЕТ" not in json.dumps(book(pl, bid)[1], ensure_ascii=False), "новая страница в книге, что уже у игрока, сперва скрыта")

# --- картинка: только тому, кто читает страницу ---
url = f"/books/img/{im['img']}.webp"
ok([code(c, url) for c in (gm, pl, pl2, out, tv)] == [200, 200, 404, 404, 404], "картинка страницы: Мастеру и хозяину")
gmdo("page", book=bid, page=P["Рисунок"], set={"st": "hidden"})
ok(code(pl, url) == 404 and code(pl, url.replace(".webp", "-s.webp")) == 404, "страницу скрыли — картинка закрыта, миниатюра тоже")
gmdo("page", book=bid, page=P["Рисунок"], set={"st": "on"})
ok(code(pl, "/books/img/..%2f..%2fapp.py") == 404 and upload(gm, "x.png", io.BytesIO(b"not an image"))[0] == 400, "чужие имена и не картинки — отказ")

# --- лист отдельной вещью ---
A1 = P["ВЫРВАНО-А"]
gmdo("giveSheet", book=bid, page=A1, loc={"k": "loot"})
r = pl2.get(f"/books/sheet/{A1}.json")
j = r.get_json()
ok(r.status_code == 200 and j["leaves"][0]["text"] == "СЕКРЕТ-А" and "Дневник" not in json.dumps(j, ensure_ascii=False) and j["id"] is None, "лист в общей добыче читают все; из какой он книги — не сказано")
ok(code(out, f"/books/sheet/{A1}.json") == 403, "постороннему лист закрыт")
ok(all(v.get("put") is None for v in book(pl, bid)[1]["leaves"] if v.get("torn")), "пока лист не в своей сумке, вложить нельзя")
lid = q("SELECT id FROM loot WHERE data LIKE '%sheet%'")[0]["id"]
gmdo("giveSheet", book=bid, page=A1, loc={"k": "hero", "id": elara})
ok(not q("SELECT 1 FROM loot WHERE id = ?", (lid,)) and code(pl, f"/books/sheet/{A1}.json") == 403 and code(pl2, f"/books/sheet/{A1}.json") == 200, "лист в одном месте: у героя — читает он один")
ok(act(pl2, "insert", page=A1)[0] == 400, "книги нет — вложить некуда")
ok(act(pl, "insert", page=A1)[0] == 400, "чужой лист не вложить")
ok(act(pl2, "give", sheet=A1, loc={"k": "hero", "id": torin})[0] == 200 and any("лист из книги" in r["text"] for r in toasts("pl")), "лист отдан другому герою")
torn = [v for v in book(pl, bid)[1]["leaves"] if v.get("torn")][0]
ok(torn["put"] == {"id": A1, "t": "ВЫРВАНО-А"}, "у рваного края — «Вложить лист»")
ok(act(pl, "insert", page=A1)[0] == 200, "лист вложен")
b = book(pl, bid)[1]
ok([v["t"] for v in b["leaves"] if not v.get("torn")] == ["Начало", "ВЫРВАНО-А", "Рисунок"] and sum(bool(v.get("torn")) for v in b["leaves"]) == 1, "страница на месте, рваный край остался от соседней")
ok(not q("SELECT 1 FROM items WHERE data LIKE '%sheet%'") and any("лист вложен" in r["text"] for r in toasts("gm")), "листа в сумке больше нет, Мастер знает")

# --- вырвать ---
ok(act(pl2, "tear", book=bid, page=P["Начало"])[0] == 400, "из чужой книги не вырвать")
gmdo("bookSet", book=bid, set={"tear": False})
ok(act(pl, "tear", book=bid, page=P["Начало"])[0] == 400 and not book(pl, bid)[1]["tear"], "Мастер запретил вырывать — отказ")
gmdo("bookSet", book=bid, set={"tear": True})
ok(act(pl, "tear", book=bid, page=P["СКРЫТО-В"])[0] == 400, "скрытую не вырвать и о ней не узнать")
ok(act(pl, "tear", book=bid, page=P["Начало"])[0] == 200 and len(q("SELECT 1 FROM items WHERE owner_id = ? AND data LIKE '%sheet%'", (torin,))) == 1, "лист вырван и лежит в сумке")
ok([r["text"] for r in toasts("gm")][-1] == "Торин: вырван лист «Начало» из «Дневник смотрителя»", "Мастеру — что вырвано")

# --- отмена и повтор через лог ---
def step(what):
    return gm.post(f"/campaign/{cid}/{what}", data={"csrf_token": gm.t}).status_code


def torn_sheet():
    """Страница «Начало» вырвана, а лист из неё лежит в сумке."""
    st = {p["id"]: p["st"] for p in full(bid)["pages"]}[P["Начало"]]
    return st, len(q("SELECT 1 FROM items WHERE data LIKE ?", (f"%{P['Начало']}%",)))


v0 = q("SELECT v FROM book_rev WHERE campaign_id = ?", (cid,))[0]["v"]
ok(torn_sheet() == ("torn", 1) and step("undo") in (200, 302) and torn_sheet() == ("on", 0), "отмена: страница снова в книге, листа нет")
ok(q("SELECT v FROM book_rev WHERE campaign_id = ?", (cid,))[0]["v"] > v0, "открытая книга узнаёт об отмене")
ok(step("redo") in (200, 302) and torn_sheet() == ("torn", 1), "повтор: лист опять вырван")

# --- отдать книгу, доступ отряда ---
iid = q("SELECT id FROM items WHERE data LIKE ?", (f'%"book": {bid}%',))[0]["id"]
r = pl.post(f"/item/{iid}/edit", data={"csrf_token": pl.t, "action": "save", "name": "Моя", "kind": "gear", "qty": 5})
ok(q("SELECT name, qty FROM items WHERE id = ?", (iid,))[0] == {"name": "Дневник смотрителя", "qty": 1}, "книгу как обычную вещь не переписать")
gmdo("bookSet", book=bid, set={"access": "party"})
ok(book(pl2, bid)[0] == 200 and not book(pl2, bid)[1]["own"] and not book(pl2, bid)[1]["tear"] and any("Можно читать" in r["text"] for r in toasts("pl2")), "доступ отряду: читают все, вырывать — только хозяин")
ok(book(out, bid)[0] == 403, "посторонний — нет")
ok("Дневник смотрителя" in unescape(pl2.get(f"/campaign/{cid}/party").get_data(as_text=True)), "и книга видна у других в «Рядом»")
gmdo("bookSet", book=bid, set={"access": "owner"})
ok(act(pl2, "give", book=bid, loc={"k": "hero", "id": elara})[0] == 400, "чужую книгу не забрать")
ok(act(pl, "give", book=bid, loc={"k": "loot"})[0] == 200 and book(pl2, bid)[0] == 200 and book(out, bid)[0] == 403, "в общей добыче книгу читает отряд")
ok(act(pl, "give", book=bid, loc={"k": "shelf", "id": 1})[0] == 400, "игрок не ставит книги на полки")
lid = q("SELECT id FROM loot WHERE data LIKE ?", (f'%"book": {bid}%',))[0]["id"]

# --- полка ---
sid = gmdo("newShelf")["made"]["id"]
gmdo("shelfSet", id=sid, set={"name": "Кабинет мага", "place": "Пыльный стол"})
gmdo("move", book=bid, loc={"k": "shelf", "id": sid})
ok(not q("SELECT 1 FROM loot WHERE id = ?", (lid,)) and book(pl, bid)[0] == 403 and code(pl, f"/books/shelf/{sid}.json") == 404, "закрытая полка: ни полки, ни книги")
ok("Кабинет мага" not in unescape(pl.get(f"/campaign/{cid}/party").get_data(as_text=True)), "и на странице отряда её нет")
ok(act(pl, "take", book=bid)[0] == 400, "с закрытой полки не взять")
gmdo("shelfSet", id=sid, set={"open": True})
sh = pl2.get(f"/books/shelf/{sid}.json").get_json()
ok(sh["name"] == "Кабинет мага" and [x_["title"] for x_ in sh["books"]] == ["Дневник смотрителя"] and book(pl2, bid)[0] == 200, "открытую полку видит отряд и читает с неё")
ok(any("Кабинет мага" in r["text"] for r in toasts("pl")) and code(out, f"/books/shelf/{sid}.json") == 404, "отряду сказано, посторонним нет")
act(pl2, "read", book=bid, page="cover")
ok(pl.get(f"/books/shelf/{sid}.json").get_json()["books"][0]["who"] == ["Элара"], "видно, кто читает книгу с полки")
x("UPDATE characters SET veiled = 1 WHERE id = ?", (elara,))
ok("Элара" not in json.dumps(pl.get(f"/books/shelf/{sid}.json").get_json(), ensure_ascii=False) and "Элара" not in json.dumps(pl.get(f"/live?cid={cid}").get_json()["books"], ensure_ascii=False),
   "тайного героя не называем")
x("UPDATE characters SET veiled = 0 WHERE id = ?", (elara,))
gmdo("shelfTake", id=sid, book=bid, take=False)
ok(act(pl, "take", book=bid)[0] == 400, "«остаётся на полке» — забрать нельзя")
gmdo("shelfTake", id=sid, book=bid, take=True)
ok(act(pl, "take", book=bid, hero=torin)[0] == 200 and act(pl2, "take", book=bid)[0] == 400, "взял первый — второму уже нечего")
ok(step("undo") in (200, 302) and [b_["id"] for b_ in pl.get(f"/books/shelf/{sid}.json").get_json()["books"]] == [bid] and not q("SELECT 1 FROM items WHERE data LIKE ?", (f'%"book": {bid}%',)), "отмена: книга снова на полке")
ok(step("redo") in (200, 302), "и снова у героя")
ok(book(pl2, bid)[0] == 403 and pl.get(f"/books/shelf/{sid}.json").get_json()["books"] == [], "книга теперь у героя, на полке пусто")

# --- показать лист отряду ---
ok(act(pl2, "show", page=P["Рисунок"])[0] == 400, "показать можно только то, что читаешь сам")
ok(act(pl, "show", page=P["СКРЫТО-В"])[0] == 400, "скрытую не показать")
ok(act(pl, "show", page=P["Рисунок"], hero=torin)[0] == 200, "лист показан")
t = [r for r in toasts("pl2") if "tome-shown" in r["url"]]
sid2 = t[0]["url"].rsplit("-", 1)[1]
j = pl2.get(f"/books/shown/{sid2}.json").get_json()
ok(j["by"] == "Торин" and len(j["leaves"]) == 1 and code(pl2, url) == 200 and book(pl2, bid)[0] == 403, "отряд видит один лист и его картинку, но не книгу")
ok(code(out, f"/books/shown/{sid2}.json") == 404 and code(out, url) == 404, "посторонний — нет")
x("UPDATE book_shows SET created_at = '2020-01-01 00:00:00'")
ok(code(pl2, f"/books/shown/{sid2}.json") == 404 and code(pl2, url) == 404, "показ со временем закрывается")

# --- телевизор ---
ok(code(tv, f"/books/{bid}.json?tv=1") == 403, "экрану книга закрыта, пока её не отправили")
gmdo("tv", book=bid)
st = tv.get("/tv/state").get_json()["book"]
ok(st["b"] == bid and st["mode"] == "img" and code(tv, st["url"]) == 200, "книга на экране")
raw = json.dumps(tv.get(st["url"]).get_json(), ensure_ascii=False)
ok(not re.search("СКРЫТО|СЕКРЕТ-[БВГД]", raw), "и на экране нет скрытого и вырванного")
ok(code(tv, url) == 200, "картинку страницы экран получает")
gmdo("tvgo", dir=1)
ok(tv.get("/tv/state").get_json()["book"]["step"] == 1, "Мастер листает")
r = tv.post("/tv/book/pos", data={"csrf_token": tv.t, "book": bid, "leaf": P["Рисунок"], "part": 0, "step": 1, "label": "Рисунок", "start": 0, "end": 1})
ts = gm.get(f"/live?cid={cid}").get_json()["books"][str(cid)]["tv"]
ok(r.get_json()["ok"] and ts["label"] == "Рисунок" and ts["end"] and ts["on"], "Мастер видит, что сейчас на экране")
ok(pl.post("/tv/book/pos", data={"csrf_token": pl.t, "book": bid, "leaf": "cover"}).status_code in (302, 403), "игрок экраном не управляет")
gmdo("tv", book=None)
ok(tv.get("/tv/state").get_json()["book"] is None and code(tv, url) == 404, "убрали с экрана — закрыто")

page = tv.get("/tv")
ok("books-tv.js" in page.get_data(as_text=True) and "books.css" in page.get_data(as_text=True), "экран загружает книгу: своя страница телевизора знает о ней")

# --- раздел «Книги» и чужие глаза на листе героя ---
r = gm.get(f"/campaign/{cid}/books")
page = unescape(r.get_data(as_text=True))
ok(r.status_code == 200 and 'id="tome-state"' in page and "books-gm.js" in page, "раздел «Книги» открывается у Мастера")
ok(pl.get(f"/campaign/{cid}/books").status_code in (302, 403) and pl.get(f"/campaign/{cid}/books/state?full={bid}").status_code in (302, 403), "игроку раздел закрыт")
ok("books-gm.js" not in pl.get(f"/campaign/{cid}/party").get_data(as_text=True), "игрок не загружает правку книг")
ok(f"/campaign/{cid}/books" in gm.get(f"/campaign/{cid}/party").get_data(as_text=True) and f"/campaign/{cid}/books\"" not in pl.get(f"/campaign/{cid}/party").get_data(as_text=True), "кнопка «Книги» — только за ширмой")
secret = gmdo("newBook")["made"]["id"]
c2, im2 = upload(gm, "Обложка тайной.png", png(color=(9, 9, 99)))
gmdo("bookSet", book=secret, set={"title": "Личный дневник", "access": "owner", "cover": {"c": "ink", "ic": "u-eye", "img": im2["img"]}})
gmdo("addPages", book=secret, items=[{"t": "ЛИСТ-ИЗ-ДНЕВНИКА", "text": "СЕКРЕТ-Е"}, {"t": "ВТОРАЯ-ЗАПИСЬ", "text": "СЕКРЕТ-Ж"}])
gmdo("giveSheet", book=secret, page=full(secret)["pages"][0]["id"], loc={"k": "hero", "id": torin})
gmdo("move", book=secret, loc={"k": "hero", "id": torin})
x("UPDATE characters SET hide_sheet = 0 WHERE id = ?", (torin,)) if "hide_sheet" in {r["name"] for r in q("PRAGMA table_info(characters)")} else None
own_id = {q("SELECT owner_id FROM characters WHERE id = ?", (torin,))[0]["owner_id"]: 1}
owner, other = (pl, pl2) if uid["pl"] in own_id else (pl2, pl)
leak = re.compile("ЛИСТ-ИЗ-ДНЕВНИКА|ВТОРАЯ-ЗАПИСЬ|СЕКРЕТ-|" + im2["img"])
for where_, url_ in (("лист героя", f"/character/{torin}"), ("страница отряда", f"/campaign/{cid}/party"), ("опрос", f"/live?cid={cid}")):
    r = other.get(url_)
    t = r.get_data(as_text=True)
    t = json.dumps(r.get_json(), ensure_ascii=False) if r.is_json else unescape(t)
    ok(not leak.search(t), f"другой игрок, {where_}: ни названий листов, ни текста, ни картинки обложки")
t = unescape(owner.get(f"/character/{torin}").get_data(as_text=True))
ok("ЛИСТ-ИЗ-ДНЕВНИКА" in t and 'data-tome="read"' in t, "хозяин видит на листе свою книгу и свой лист")
gmdo("delBook", book=secret)

# --- копия, «Придумать», удаление ---
cp = gmdo("copyBook", book=bid)["made"]["id"]
ok(len(full(cp)["pages"]) == len(full(bid)["pages"]) and not {p["id"] for p in full(cp)["pages"]} & {p["id"] for p in full(bid)["pages"]}, "копия — со своими страницами")
# --- копия в другую кампанию: лежит у Мастера, игроки не видят, исходная не меняется ---
x("INSERT INTO campaigns (name, number, created_at) VALUES ('Вторая', 902, '2026-12-23')")
c2 = q("SELECT id FROM campaigns WHERE number = 902")[0]["id"]
gmdo("bookSet", book=bid, set={"access": "party"})
before = full(bid)
j = gmdo("copyBook", book=bid, to=c2)
away, st2 = j["made"]["id"], gm.get(f"/campaign/{c2}/books/state?full={j['made']['id']}").get_json()
there = st2["full"][str(away)]
ok(c2 in [c["id"] for c in j["state"]["camps"]] and c2 not in [c["id"] for c in st2["camps"]], "куда копировать: все кампании, кроме этой")
ok(str(away) not in j["state"]["books"] and full(bid) == before, "исходная книга осталась как была, лишней рядом нет")
ok([(p["t"], p["text"], p["img"], p["st"]) for p in there["pages"]] == [(p["t"], p["text"], p["img"], p["st"]) for p in before["pages"]]
   and (there["title"], there["author"], there["cover"], there["tear"]) == (before["title"], before["author"], before["cover"], before["tear"]), "страницы, их состояния и обложка перенеслись")
ok(there["loc"]["k"] == "gm" and there["access"] == "owner" and book(pl, away)[0] == 403, "в новой кампании книга у Мастера, игрок её не откроет")
ok(all(act(gm, "copyBook", book=bid, to=t)[0] == 400 for t in (cid, 999999, "x")), "в эту же или несуществующую кампанию — отказ")
ok(act(pl, "copyBook", book=bid, to=c2)[0] == 403, "игрок копировать не может")
act(gm, "delBook", _cid=c2, book=away)
gmdo("bookSet", book=bid, set={"access": before["access"] if before["access"] != "party" else "owner"})
for _ in range(25):
    n = gmdo("newBook", gen=True)["made"]["id"]
    f = full(n)
    assert f["title"] and len(f["pages"]) == 1 and f["pages"][0]["text"] and f["loc"]["k"] == "gm", f
ok(True, "придуманные книги: название, обложка и страница текста")
gmdo("delShelf", id=sid)
gmdo("delBook", book=bid)
ok(not q("SELECT 1 FROM items WHERE data LIKE '%\"book\"%' OR data LIKE '%\"sheet\"%'") and book(pl, bid)[0] == 404, "удалённая книга уходит из сумки вместе с листами")
ok(pl.get(f"/campaign/{cid}/party").status_code == 200 and gm.get(f"/campaign/{cid}/party").status_code == 200, "страница отряда жива")

# --- уборка картинок ---
n0 = set(os.listdir(os.path.join(DATA, "books")))
gmdo("delBook", book=cp)
with A.app.app_context():
    db = sqlite3.connect(A.DB_PATH)
    BK.upgrade(db, DATA)
    db.close()
ok(im["img"] + ".webp" in n0 and not os.listdir(os.path.join(DATA, "books")), "картинки без книг убираются при запуске")
print("ALL OK")
