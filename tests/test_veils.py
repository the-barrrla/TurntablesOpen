"""«Скрыть название от игроков» (turntables/veils.py): карта по кускам, книга, карта мира, город, поле.

Главное — утечки: пока название скрыто, его нет ни в одном ответе игроку и телевизору — ни в логе, ни в сумке, ни после «Отменить»."""
import io
import json
from html import unescape

from PIL import Image

from common import *
import seed
from veil_util import send, town
from vtt_util import tv_client

gm, cid = seed.gm, seed.cid
pl, pl2, tv = client("pl"), client("pl2"), tv_client(gm, "tvshow")
x("INSERT OR IGNORE INTO campaign_members VALUES (?, (SELECT id FROM users WHERE username='tvshow'))", (cid,))
H = {r["name"]: r["id"] for r in q("SELECT id, name FROM characters")}
REAL = "Гробница Аргуса"
MAIN = [f"/campaign/{cid}/{p}" for p in ("party", "torn", "map", "map?tab=fields")] + ["/live", "/"] + [f"/character/{h}" for h in H.values()]
TV = ["/tv", "/tv/state", "/tv/frame"]


def text(r):
    j = r.get_json(silent=True)
    return json.dumps(j, ensure_ascii=False) if j is not None else unescape(r.get_data(as_text=True))


def leaks(*more, word=REAL):
    """Где игрок или телевизор видит настоящее название."""
    out = [f"{n}: {u}" for n, c in (("pl", pl), ("pl2", pl2)) for u in [*MAIN, *more] if word in text(c.get(u, follow_redirects=True))]
    out += [f"tv: {u}" for u in [*TV, *more] if word in text(tv.get(u, follow_redirects=True))]
    return out + [t["text"] for t in q("SELECT text FROM toasts WHERE user_id IN (SELECT id FROM users WHERE username IN ('pl', 'pl2'))") if word in t["text"]]


def png(w=400, h=200, fmt="PNG"):
    b = io.BytesIO()
    Image.new("RGB", (w, h), (90, 120, 80)).save(b, fmt)
    b.seek(0)
    return b


def undo(redo=False):
    r = gm.post(f"/campaign/{cid}/{'redo' if redo else 'undo'}", data={"csrf_token": gm.t})
    assert r.status_code in (200, 302), r.status_code


def names(like):
    return [r["name"] for r in q("SELECT name FROM items WHERE data LIKE ? ORDER BY id", (f"%{like}%",))]


gm.post(f"/campaign/{cid}/log/public", data={"csrf_token": gm.t, "public": "1", "on": "1"})
bad = [u for u in MAIN if pl.get(u, follow_redirects=True).status_code != 200] + [u for u in TV if tv.get(u).status_code != 200]
ok(not bad, f"страницы, где ищем утечки, открываются: {bad}")


# ---------- карта по кускам ----------
def tear(**over):
    s = 100
    parts = [{"w": s, "h": 200, "c": [s * (i + .5), 100], "nb": {str(k): [s * max(i, k), 100] for k in (i - 1, i + 1) if 0 <= k < 4}} for i in range(4)]
    body = dict({"title": REAL, "edge": "torn", "w": 400, "h": 200, "marks": [], "parts": parts}, **over)
    data = {"csrf_token": gm.t, "body": json.dumps(body, ensure_ascii=False), "whole": (png(fmt="WEBP"), "w.webp")}
    data.update({f"p{i}": (png(100, fmt="WEBP"), f"p{i}.webp") for i in range(4)})
    r = gm.post(f"/campaign/{cid}/torn", data=data, headers={"X-Requested-With": "fetch"}, content_type="multipart/form-data")
    assert r.status_code == 200, text(r)[:300]
    return int(r.get_json()["url"].rsplit("/", 1)[1])


def do(c, t, act, code=200, **body):
    r = c.post(f"/torn/{t}/act", data={"csrf_token": c.t, "act": act, "body": json.dumps(body, ensure_ascii=False)})
    assert r.status_code == code, (act, r.status_code, text(r)[:300])
    return r.get_json(silent=True)


t = tear(hide=True)
U = [r["uid"] for r in q("SELECT uid FROM torn_pieces WHERE map_id = ? ORDER BY k", (t,))]
T = [f"/torn/{t}/table", f"/torn/{t}/state"]
do(gm, t, "give", u=U[0], to="hero", hero=H["Торин"])
do(gm, t, "give", u=U[1], to="loot")
ok(names("torn") == ["Обрывок неизвестной карты"] and q("SELECT name FROM loot WHERE data LIKE '%torn%'")[0]["name"] == "Обрывок неизвестной карты", "вещь в сумке и в добыче названия не выдаёт")
ok("Неизвестная карта" in text(pl.get("/live")) and not leaks(*T), f"находка пришла без названия: {leaks(*T)}")
do(pl, t, "seen", u=U[0])
do(pl, t, "give", u=U[0], to="table")
do(gm, t, "give", u=U[2], to="hero", hero=H["Элара"]); do(gm, t, "give", u=U[2], to="gm")
do(gm, t, "tv", on=True)
ok(not leaks(*T) and "Неизвестная карта" in text(pl.get(T[0])), f"стол, лог и телевизор молчат: {leaks(*T)}")
s = gm.get(T[1]).get_json()
ok(s["title"] == REAL and s["hid"] and REAL in text(gm.get(f"/torn/{t}")) and REAL in text(gm.get(f"/campaign/{cid}/torn")), "Мастер видит настоящее название")
do(pl, t, "veil", v=0, code=403)
do(gm, t, "title", title=REAL + " II")
ok(not leaks(*T) and names("torn") == [], "переименование скрытой карты игрокам ничего не говорит")
do(gm, t, "title", title=REAL)

do(gm, t, "veil", v=True, name="Старый пергамент")
do(gm, t, "give", u=U[3], to="hero", hero=H["Торин"])
ok(names("torn") == ["Обрывок карты «Старый пергамент»"] and "Старый пергамент" in text(pl.get(T[1])) and not leaks(*T), "вместо названия видно то, что вписал Мастер")

# отмена: вещь, взятая до скрытия, не возвращает настоящее имя
o = tear(title="Клад Орсо")
V = [r["uid"] for r in q("SELECT uid FROM torn_pieces WHERE map_id = ? ORDER BY k", (o,))]
do(gm, o, "give", u=V[0], to="hero", hero=H["Элара"])
ok(names(V[0]) == ["Обрывок карты «Клад Орсо»"], "без галочки всё как раньше")
do(gm, o, "give", u=V[0], to="gm")
do(gm, o, "veil", v=True)
undo()
ok(names(V[0]) == ["Обрывок неизвестной карты"], f"«Отменить» вернуло вещь, но не название: {names(V[0])}")
undo(True); undo()
ok(names(V[0]) == ["Обрывок неизвестной карты"], "и после «Повторить» с «Отменить» — тоже")
ok("Клад Орсо" not in text(pl2.get(f"/torn/{o}/state")) + text(pl2.get(f"/character/{H['Элара']}")), "на листе и на столе названия нет")

# карта собрана: материал тоже без названия, пока Мастер его не откроет
for u in U:
    if next(p for p in gm.get(T[1]).get_json()["pieces"] if p.get("u", p.get("uid")) == u)["at"] != "table":
        do(gm, t, "give", u=u, to="table")
g0 = {r["uid"]: json.loads(r["geom"])["c"] for r in q("SELECT uid, geom FROM torn_pieces WHERE map_id = ?", (t,))}
with A.app.app_context():
    from turntables import torn_map as TM
x("UPDATE torn_pieces SET x = 200, y = 400, r = 0 WHERE uid = ?", (U[0],))      # подальше от края стола
for i, u in enumerate(U):
    if q("SELECT status FROM torn_maps WHERE id = ?", (t,))[0]["status"] == "done":
        break
    a, b = q("SELECT * FROM torn_pieces WHERE uid = ?", (u,))[0], q("SELECT * FROM torn_pieces WHERE uid = ?", (U[0],))[0]
    dx, dy = TM.spin(g0[u][0] - g0[U[0]][0], g0[u][1] - g0[U[0]][1], b["r"])
    do(pl, t, "grab", u=u); do(pl, t, "drop", u=u, x=b["x"] + dx, y=b["y"] + dy, r=b["r"])
row = q("SELECT * FROM torn_maps WHERE id = ?", (t,))[0]
ok(row["status"] == "done" and row["handout_id"], "карта собрана")
HO = lambda: q("SELECT title FROM handouts WHERE id = ?", (row["handout_id"],))[0]["title"]  # noqa: E731
ok(HO() == "Старый пергамент" and not leaks(*T), f"собрана, а название всё ещё тайна: {leaks(*T)}")
do(gm, t, "veil", v=False)
ok(HO() == REAL and REAL in text(pl.get(T[1])) and f"Известно название карты: «{REAL}»" in text(pl.get(f"/campaign/{cid}/party")), "Мастер открыл название: стол, материал и лог")
do(gm, t, "tv", on=False)
do(gm, t, "veil", v=True)
x("DELETE FROM log_entries")

# ---------- книга ----------
def act(c, what, code=200, **m):
    r = c.post(f"/campaign/{cid}/books/act", data={"csrf_token": c.t, "do": what, "data": json.dumps(m)})
    assert r.status_code == code, (what, r.status_code, text(r)[:300])
    return r.get_json(silent=True) or {}


REAL = "Завещание лича"
AUTHOR = "Вальтазар"
b = act(gm, "newBook")["made"]["id"]
act(gm, "bookSet", book=b, set={"title": REAL, "author": AUTHOR, "hide": True, "alias": "", "access": "holder", "tear": 1})
act(gm, "addPages", book=b, items=[{"t": "Раз", "text": "Первая"}, {"t": "Два", "text": "Вторая"}])
j = gm.get(f"/campaign/{cid}/books/state?full={b}").get_json()["full"][str(b)]
ok(j["title"] == REAL and j["author"] == AUTHOR and j["hid"], "у Мастера книга с настоящим названием")
act(gm, "move", book=b, loc={"k": "hero", "id": H["Торин"]})
B = [f"/books/{b}.json", f"/campaign/{cid}/books/state"]
ok(names('"book"') == ["Книга без названия"] and pl.get(B[0]).get_json()["title"] == "Книга без названия", "у героя «Книга без названия»")
ok(not leaks(*B) and not leaks(*B, word=AUTHOR), f"ни названия, ни автора: {leaks(*B)} {leaks(*B, word=AUTHOR)}")
act(gm, "move", book=b, loc={"k": "loot"})
act(gm, "move", book=b, loc={"k": "hero", "id": H["Элара"]})
act(gm, "bookSet", book=b, set={"access": "party"})
act(gm, "page", book=b, page=j["pages"][0]["id"], set={"st": "hidden"}); act(gm, "page", book=b, page=j["pages"][0]["id"], set={"st": "open"})
ok(not leaks(*B) and not leaks(*B, word=AUTHOR), f"передача, добыча, показ отряду, новая страница: {leaks(*B)}")
act(gm, "bookSet", book=b, set={"title": REAL + " I"})
ok(names('"book"') == ["Книга без названия"], "правка без галочки скрытие не снимает")
act(gm, "bookSet", book=b, set={"title": REAL, "hide": True, "alias": "Чёрная тетрадь"})
ok(names('"book"') == ["Чёрная тетрадь"] and pl.get(B[0]).get_json()["title"] == "Чёрная тетрадь" and not leaks(*B), "вместо названия — вписанное Мастером")
act(gm, "bookSet", book=b, set={"hide": False})
ok(names('"book"') == [REAL] and pl.get(B[0]).get_json()["author"] == AUTHOR, "открыто: название и автор на месте")

# ---------- карта мира и город ----------
REAL = "Остров Черепа"
gm.post(f"/campaign/{cid}/map/upload", data={"csrf_token": gm.t, "title": REAL, "file": (png(), "m.png")}, content_type="multipart/form-data")
m = q("SELECT id FROM campaign_maps ORDER BY id DESC")[0]["id"]


def edit(mid, code=(200, 302), **f):
    r = gm.post(f"/map/{mid}/edit", data=dict({"csrf_token": gm.t}, **f))
    assert r.status_code in code, (f, r.status_code)


W = [f"/map/{m}/data", f"/campaign/{cid}/map?m={m}", f"/map/{m}/print"]
edit(m, action="rename", title=REAL, veil=1, hide=1, alias="")
edit(m, action="publish", on=1)
edit(m, action="tv")
ok(pl.get(W[0]).get_json()["title"] == "Неизвестная карта" and not leaks(*W), f"карта мира показана без названия: {leaks(*W)}")
ok(gm.get(W[0]).get_json()["title"] == REAL and REAL in text(gm.get(W[1])), "Мастер видит настоящее")
edit(m, action="rename", title=REAL)
ok(not leaks(*W), "переименование из другого места скрытие не снимает")
gm.post(f"/map/{m}/copy", data={"csrf_token": gm.t, "cid": cid})
c2 = q("SELECT id FROM campaign_maps ORDER BY id DESC")[0]["id"]
ok(c2 != m, "карта скопирована")
edit(c2, action="publish", on=1)
ok(not leaks(*W, f"/map/{c2}/data"), "копия скрытой карты тоже без названия")
x("DELETE FROM campaign_maps WHERE id = ?", (c2,))
edit(m, action="rename", title=REAL, veil=1, alias="")
ok(pl.get(W[0]).get_json()["title"] == REAL and f"Известно название карты: «{REAL}»" in text(pl.get(f"/campaign/{cid}/party")), "название открыто, в логе строка")

REAL = "Проклятый Подхолм"
j = send(gm, f"/campaign/{cid}/town", town(), title=REAL, style="ink", places=[]).get_json()
tid = j["mid"]
sig = gm.get(f"/map/{tid}/data").get_json()["town"]["sig"]
edit(tid, action="rename", title=REAL, veil=1, hide=1, alias="Городок у реки")
edit(tid, action="publish", on=1)
d = gm.get(f"/map/{tid}/data").get_json()["town"]
import gzip
raw = gm.get(f"/map/{tid}/town.json").get_data()
raw = json.loads(gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw)
ok(d["sig"] != sig and d["stale"] == 1 and raw["veil"] == 1 and raw["title"] == REAL, "картинку города сайт просит нарисовать заново, без таблички")
gm.post(f"/map/{m}/place", data={"csrf_token": gm.t, "x": ".3", "y": ".4", "title": "Туман", "kind": "city", "goto": f"map:{tid}"})
N = [f"/map/{tid}/data", f"/campaign/{cid}/map?m={tid}", f"/map/{m}/data", f"/campaign/{cid}/map?m={m}"]
ok(not leaks(*N) and "Городок у реки" in text(pl.get(N[0])), f"ни в городе, ни в переходе с карты мира: {leaks(*N)}")

# ---------- поле ----------
REAL = "Логово дракона"
r = gm.post(f"/campaign/{cid}/fields", data={"csrf_token": gm.t, "mode": "empty", "title": REAL, "cols": 10, "rows": 10}, headers={"X-Requested-With": "fetch"})
f = r.get_json()["id"]
E = f"/campaign/{cid}/map?f={f}"
api = f"/map/{f}/state"
r = gm.post(f"/map/{f}/edit", data={"csrf_token": gm.t, "action": "rename", "title": REAL, "veil": 1, "hide": 1, "alias": ""}, headers={"X-Requested-With": "fetch"})
ok(r.status_code == 200, "поле: галочка принята")
gm.post(f"/map/{f}/edit", data={"csrf_token": gm.t, "action": "publish", "on": 1}, headers={"X-Requested-With": "fetch"})
gm.post(f"/map/{f}/tv", data={"csrf_token": gm.t, "action": "show"})
ok(pl.get(E).status_code == 200 and "Неизвестное место" in text(pl.get(E)) and not leaks(E, api), f"поле показано без названия: {leaks(E, api)}")
ok(REAL in text(gm.get(E)), "Мастер видит настоящее")

# ---------- уборка ----------
x("INSERT INTO name_veils VALUES ('book', 9999, '')")
with A.app.app_context():
    from turntables import veils
    veils.upgrade(A.get_db())
ok(not q("SELECT 1 FROM name_veils WHERE ref = 9999") and q("SELECT 1 FROM name_veils WHERE kind = 'map' AND ref = ?", (f,)), "записи удалённых карт и книг убираются")
print("ALL OK")
