"""«Карта по кускам» (turntables/torn_map.py): разрыв, выдача, передача, права, утечки, сборка вдвоём, отмена, материал."""
import io
import json
import threading
import time

from PIL import Image

from common import *
import seed
from vtt_util import tv_client
from turntables import torn_map as TM

gm, cid = seed.gm, seed.cid
pl, pl2 = client("pl"), client("pl2")
out = client("stranger")
tv = tv_client(gm, "tvshow")
x("INSERT OR IGNORE INTO campaign_members VALUES (?, (SELECT id FROM users WHERE username='tvshow'))", (cid,))
H = {r["name"]: r["id"] for r in q("SELECT id, name FROM characters")}
UID = {r["username"]: r["id"] for r in q("SELECT id, username FROM users")}
MARK, PLACE, NOTE = "Здесь зарыт сундук", "За портретом в кабинете", "Ищи у вдовы"
FOLDER = os.path.join(A.DATA_DIR, "torn")


def pic(w=400, h=200, fmt="WEBP", color=(200, 160, 90, 255)):
    b = io.BytesIO()
    Image.new("RGBA", (w, h), color).save(b, fmt)
    return b.getvalue()


def text(r):
    j = r.get_json(silent=True)
    return json.dumps(j, ensure_ascii=False) if j is not None else r.get_data(as_text=True)


def geom(n=4, w=400, h=200):
    """n полос слева направо: соседи — только соседние."""
    s = w / n
    return [{"w": s, "h": h, "c": [s * (i + .5), h / 2], "nb": {str(k): [s * max(i, k), h / 2] for k in (i - 1, i + 1) if 0 <= k < n}} for i in range(n)]


def make(n=4, c=None, code=200, title="Карта контрабандистов", files=None, **over):
    body = dict({"title": title, "edge": "torn", "w": 400, "h": 200, "marks": [{"x": .7, "y": .4, "t": MARK}], "parts": geom(n)}, **over)
    c = c or gm
    data = {"csrf_token": c.t, "body": json.dumps(body, ensure_ascii=False), "whole": (io.BytesIO(pic()), "w.webp")}
    data.update({f"p{i}": (io.BytesIO(pic(100)), f"p{i}.webp") for i in range(len(body["parts"]))})
    data.update(files or {})
    r = c.post(f"/campaign/{cid}/torn", data=data, headers={"X-Requested-With": "fetch"}, content_type="multipart/form-data")
    assert r.status_code == code, (r.status_code, text(r)[:300])
    return int(r.get_json()["url"].rsplit("/", 1)[1]) if code == 200 else text(r)


def do(c, t, act, code=200, **body):
    r = c.post(f"/torn/{t}/act", data={"csrf_token": c.t, "act": act, "body": json.dumps(body, ensure_ascii=False)})
    assert r.status_code == code, (act, body, r.status_code, text(r)[:300])
    return r.get_json(silent=True)


def see(c, t):
    r = c.get(f"/torn/{t}/state")
    return r.get_json() if r.status_code == 200 else None


def uids(t):
    return [r["uid"] for r in q("SELECT uid FROM torn_pieces WHERE map_id = ? ORDER BY k", (t,))]


def spot(t, u):
    return q("SELECT * FROM torn_pieces WHERE uid = ?", (u,))[0]


def items(name):
    return q("SELECT name, json_extract(data, '$.torn') AS u FROM items WHERE owner_kind = 'pc' AND owner_id = ? AND data LIKE '%torn%'", (H[name],))


def undo():
    with A.app.app_context():
        said = dict(A.last_undoable(cid))["text"]
    res = gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})
    assert res.status_code in (200, 302), res.status_code
    return said


def place(c, t, u, want, off=(0, 0), r=0, code=200, act="drop", **kw):
    """Поставить кусок туда, где он встал бы, будь первый кусок (want) на своём месте."""
    a, b = spot(t, u), spot(t, want)
    ga, gb = json.loads(a["geom"])["c"], json.loads(b["geom"])["c"]
    dx, dy = TM.spin(ga[0] - gb[0], ga[1] - gb[1], b["r"])
    return do(c, t, act, code, u=u, x=b["x"] + dx + off[0], y=b["y"] + dy + off[1], r=b["r"] + r, **kw)


# ---------- создание и проверка присланного ----------
t = make()
U = uids(t)
ok(len(U) == 4 and all(os.path.exists(os.path.join(FOLDER, u + ".webp")) for u in U), "карта порвана на четыре куска, картинки на месте")
make(c=pl, code=403)
make(c=out, code=403)
before = len(os.listdir(FOLDER))
for bad, why in ((dict(title=" "), "Назовите карту"), (dict(edge="x"), "Выберите край"), (dict(marks=[{"x": .5, "y": .5, "t": ""}]), "Подпишите метку"), (dict(parts=geom(1)), "Кусков бывает"),
                 (dict(parts=geom(13)), "Кусков бывает"), (dict(w=100), "слишком маленькая"), (dict(w=float("nan")), "не разобрать"), (dict(marks=[{"x": "a", "y": 1, "t": "x"}]), "не разобрать")):
    ok(why in make(code=400, **bad), "отказ: " + why)
torn2 = geom(4)
torn2[1]["nb"].pop("2"); torn2[2]["nb"].pop("1")
ok("порвалась неудачно" in make(code=400, parts=torn2), "куски, из которых карта не собирается, не принимаются")
ok("не картинка" in make(code=400, files={"p2": (io.BytesIO(b"<svg onload=alert(1)>"), "p2.webp")}), "не картинка с картиночным именем отклонена")
ok("Нужна картинка" in make(code=400, files={"p2": (io.BytesIO(pic(fmt="PNG")), "p2.svg")}), "чужое расширение отклонено")
ok(len(os.listdir(FOLDER)) == before and len(q("SELECT id FROM torn_maps")) == 1, "после отказов ни файлов, ни строк не осталось")

# ---------- пока ничего не нашли, карты для игроков нет ----------
WHOLE = "/torn/pic/" + q("SELECT file FROM torn_maps WHERE id = ?", (t,))[0]["file"] + ".webp"
P = lambda u: f"/torn/pic/{u}.webp"  # noqa: E731
for c, who in ((pl, "игрок"), (out, "чужой"), (tv, "телевизор")):
    ok(all(c.get(u).status_code in ((302, 403, 404) if c is tv else (404,)) for u in (f"/torn/{t}", f"/torn/{t}/table", f"/torn/{t}/state", WHOLE, P(U[0]))), who + ": ни карты, ни стола, ни картинок")
    ok(c.post(f"/torn/{t}/act", data={"csrf_token": c.t if hasattr(c, "t") else "", "act": "grab", "body": "{}"}).status_code in (400, 403, 404), who + ": действовать нельзя")
ok("контрабандистов" not in text(pl.get(f"/campaign/{cid}/torn")) + text(pl.get(f"/campaign/{cid}/party")) + text(pl.get(f"/campaign/{cid}/log")), "игрок не знает, что карта порвана")
ok(gm.get(WHOLE).status_code == 200 and gm.get(f"/torn/{t}").status_code == 200, "Мастер видит всё")

# ---------- Мастер отдаёт обрывок ----------
do(gm, t, "note", u=U[0], place=PLACE, note=NOTE)
do(gm, t, "note", u=U[1], place="Второй тайник", note="Второй оборот")
do(gm, t, "give", u=U[0], to="hero", hero=H["Торин"])
ok(items("Торин") == [{"name": "Обрывок карты «Карта контрабандистов»", "u": U[0]}], "обрывок лежит у героя вещью")
new = pl.get("/live").get_json()["torn"]
ok(len(new) == 1 and new[0]["new"][0]["note"] == NOTE and new[0]["found"] == 1 and "total" not in new[0], "игроку приходит находка с надписью на обороте, но без общего числа")
ok(not pl2.get("/live").get_json()["torn"] and not out.get("/live").get_json()["torn"], "другим находка не приходит")
do(pl, t, "seen", u=U[0])
ok(not pl.get("/live").get_json()["torn"], "закрыл окно: второй раз не всплывёт")
SECRETS = [MARK, PLACE, "Второй тайник", "Второй оборот", WHOLE, '"nb"', '"geom"', U[1], U[2], U[3]]


def clean(c, *urls):
    got = "\n".join(text(c.get(u)) for u in urls)
    return [s for s in SECRETS if s in got]


PAGES = [f"/campaign/{cid}/party", f"/campaign/{cid}/torn", f"/campaign/{cid}/log", "/live"]
ok(not clean(pl, f"/torn/{t}/state", f"/torn/{t}/table", f"/character/{H['Торин']}", *PAGES), "у игрока с обрывком ничего тайного нет ни на одной странице")
s = see(pl, t)
ok(s["found"] == 1 and "total" not in s and "marks" not in s and "whole" not in s and len(s["bag"]) == 1, "игрок видит только свой обрывок и сколько найдено")
ok(pl.get(P(U[0])).status_code == 200 and pl.get(P(U[1])).status_code == 404 and pl.get(WHOLE).status_code == 404, "картинку своего видно, чужого и целой карты нет")
ok(pl2.get(P(U[0])).status_code == 404 and pl2.get(f"/torn/{t}/state").status_code == 404, "второй игрок по прямой ссылке ничего не получит")
ok(tv.get(P(U[0])).status_code == 404, "телевизору обрывок из сумки не показан")
h = pl.get(P(U[0])).headers
ok("private" in h["Cache-Control"] and h["X-Content-Type-Options"] == "nosniff", "картинка не оседает в общем кэше")
ok(pl.get("/torn/pic/..%2f..%2fapp.db.webp").status_code == 404, "чужой путь не открыть")
do(gm, t, "total", v=1)
ok(see(pl, t)["total"] == 4, "Мастер открыл число кусков")
do(gm, t, "total", v=0)

# ---------- вещь нельзя подделать обычной правкой ----------
iid = q("SELECT id FROM items WHERE data LIKE '%torn%'")[0]["id"]
with A.app.app_context():
    ok(A.book_locked({"torn": U[0]}) and not A.book_locked({}), "обычная правка вещи обрывок не трогает")

# ---------- передача ----------
do(pl2, t, "give", 404, u=U[0], to="hero", hero=H["Элара"])
do(pl, t, "give", 409, u=U[1], to="table")
do(pl, t, "give", 409, u=U[0], to="gm")
do(pl, t, "give", 409, u=U[0], to="hero", hero=9999)
for act in ("marks", "remove", "total", "note", "title", "tv"):
    do(pl, t, act, 403, marks=[], v=1, u=U[0], title="x")
do(pl, t, "give", u=U[0], to="hero", hero=H["Элара"])
ok(not items("Торин") and len(items("Элара")) == 1, "обрывок у другого героя")
ok(pl.get(P(U[0])).status_code == 404 and pl2.get(P(U[0])).status_code == 200, "видит его теперь только новый хозяин")
do(pl2, t, "give", u=U[0], to="loot")
ok(pl.get(P(U[0])).status_code == 200 and not items("Элара") and len(see(pl, t)["loot"]) == 1, "из общей добычи обрывок видят все")
ok("Обрывок" in text(pl.get(f"/campaign/{cid}/party")), "добыча с обрывком открывается")
lid = q("SELECT id FROM loot WHERE data LIKE '%torn%'")[0]["id"]
do(pl, t, "give", u=U[0], to="table")
ok(not q("SELECT id FROM loot WHERE id = ?", (lid,)) and see(pl2, t)["table"][0]["u"] == U[0], "из добычи обрывок лёг на стол")
do(gm, t, "give", u=U[0], to="hero", hero=H["Торин"])
ok(q("SELECT COUNT(*) AS n FROM items WHERE data LIKE '%torn%'")[0]["n"] == 1 and not see(gm, t)["table"], "копий обрывка не бывает")

# ---------- герой погиб ----------
x("UPDATE characters SET status = 'dead' WHERE id = ?", (H["Торин"],))
p0 = see(gm, t)["pieces"][0]
ok(p0["lost"] and p0["name"] == "Торин", "Мастер видит, что обрывок у погибшего")
do(gm, t, "give", u=U[0], to="gm")
ok(see(gm, t)["pieces"][0]["at"] == "gm", "и забирает его к себе")
x("UPDATE characters SET status = 'alive' WHERE id = ?", (H["Торин"],))

# ---------- неполный стол ----------
do(gm, t, "give", u=U[0], to="hero", hero=H["Торин"]); do(gm, t, "give", u=U[1], to="hero", hero=H["Элара"])
do(pl, t, "give", u=U[0], to="table"); do(pl2, t, "give", u=U[1], to="table")
s = see(pl, t)
ok(len(s["table"]) == 2 and s["found"] == 2 and not s["bag"] and all(d["r"] % 30 == 0 for d in s["table"]), "на столе два куска, повёрнуты кое-как")
SECRETS = [MARK, PLACE, "Второй тайник", WHOLE, '"nb"', '"geom"', U[2], U[3]]
ok(not clean(pl, f"/torn/{t}/state", f"/torn/{t}/table", *PAGES), "со стола не узнать, где кусок на карте и чего не хватает")
ok(next(d for d in s["table"] if d["u"] == U[0])["back"] and not next(d for d in s["table"] if d["u"] == U[1])["back"], "забрать со стола можно только своё")
do(pl2, t, "give", 409, u=U[0], to="back")
do(pl, t, "give", u=U[0], to="back")
ok(items("Торин") and len(see(pl, t)["table"]) == 1, "свой обрывок вернулся в сумку")
do(pl, t, "give", u=U[0], to="table")

# ---------- два планшета и один кусок ----------
do(pl, t, "grab", u=U[1])
j = do(pl2, t, "grab", 409, u=U[1])
ok("Торин" in j["error"] and j["state"]["table"], "кусок в чужих руках назван по герою, стол в ответе свежий")
do(pl2, t, "move", 409, u=U[1], x=1, y=1, r=0); do(pl2, t, "turn", 409, u=U[1], d=30); do(pl2, t, "join", 409, u=U[0], to=U[1])
do(pl2, t, "give", 409, u=U[1], to="back")
do(pl, t, "move", u=U[1], x=99999, y=-99999, r=725)
s = next(d for d in see(pl2, t)["table"] if d["u"] == U[1])
ok(0 < s["x"] < 1000 and 0 < s["y"] < 1000 and s["r"] == 5 and s["hold"] == {"me": False, "n": "Торин"}, "за край стола кусок не уедет")
x("UPDATE torn_pieces SET held_until = ? WHERE uid = ?", (time.time() - 1, U[1]))
do(pl2, t, "grab", u=U[1])
ok(spot(t, U[1])["held_by"] == UID["pl2"], "связь пропала: через шесть секунд кусок свободен")
do(pl2, t, "free", u=U[1])
res = []
gate = threading.Barrier(2)


def race(c):
    gate.wait()
    res.append(c.post(f"/torn/{t}/act", data={"csrf_token": c.t, "act": "grab", "body": json.dumps({"u": U[1]})}).status_code)


ths = [threading.Thread(target=race, args=(c,)) for c in (pl, pl2)]
[a.start() for a in ths]; [a.join() for a in ths]
ok(sorted(res) == [200, 409], f"двое схватили одновременно: достался одному ({res})")
x("UPDATE torn_pieces SET held_by = 0, held_until = 0")
do(pl, t, "drop", 409, u=U[1], x=float("nan"), y=0, r=0)

# ---------- края ----------
do(gm, t, "give", u=U[2], to="table"); do(gm, t, "give", u=U[3], to="hero", hero=H["Элара"])
x("UPDATE torn_pieces SET x = 300, y = 300, r = 60 WHERE uid = ?", (U[0],)); x("UPDATE torn_pieces SET x = 800, y = 800, r = 0 WHERE uid IN (?, ?)", (U[1], U[2]))
ok(place(pl, t, U[1], U[0], off=(5, 5), r=45)["joined"] == 0, "повёрнут не так: края не сходятся")
ok(place(pl, t, U[1], U[0], off=(90, 0))["joined"] == 0, "далеко: края не сходятся")
do(pl, t, "drop", u=U[1], x=800, y=800, r=70)
ok("не сходятся" in do(pl, t, "join", 409, u=U[2], to=U[0])["error"], "не соседи: отказ не объясняет, в чём дело")
ok(do(pl, t, "join", u=U[1], to=U[0])["joined"] == 1, "нажал кусок, нажал соседа: срослись без перетаскивания")
a, b = spot(t, U[0]), spot(t, U[1])
ga, gb = json.loads(a["geom"])["c"], json.loads(b["geom"])["c"]
dx, dy = TM.spin(gb[0] - ga[0], gb[1] - ga[1], a["r"])
ok(a["r"] == b["r"] == 60 and abs(b["x"] - a["x"] - dx) < .1 and abs(b["y"] - a["y"] - dy) < .1, "сросшиеся стоят край в край")
s = see(pl, t)["table"]
ok(len({d["g"] for d in s if d["g"]}) == 1 and sum(d["g"] > 0 for d in s) == 2, "группу видно на столе")
do(pl, t, "drop", u=U[0], x=500, y=500, r=0)
a, b = spot(t, U[0]), spot(t, U[1])
ok(abs(b["x"] - a["x"] - (gb[0] - ga[0])) < .1 and b["r"] == 0, "дальше они ходят вместе")
do(pl, t, "give", 409, u=U[0], to="back")
do(gm, t, "give", u=U[1], to="gm")
ok(not any(d["g"] for d in see(pl, t)["table"]), "Мастер забрал кусок из середины: остальные распались")
do(gm, t, "give", u=U[1], to="table")
place(pl, t, U[1], U[0]); place(pl2, t, U[2], U[1], off=(10, -8), r=9)
ok(sum(d["g"] > 0 for d in see(pl, t)["table"]) == 3 and see(pl, t)["status"] == "open", "три из четырёх срослись, карта не собрана")

# ---------- телевизор ----------
with A.app.test_request_context():
    A.tv_screen_set(campaign_id=cid, page="party", arg="", scroll=0)
st = tv.get("/tv/state").get_json()
ok(st["torn"] and st["torn"]["kind"] == "table", "стол на телевизоре, пока его трогают")
s = tv.get("/tv/torn").get_json()
ok(len(s["table"]) == 3 and not any(k in d for d in s["table"] for k in ("note", "back")), "телевизор видит тот же стол без надписей на обороте")
SECRETS = [MARK, PLACE, NOTE, "Второй оборот", WHOLE, U[3], '"nb"']
ok(not clean(tv, "/tv/torn", "/tv/state", "/tv"), "на телевизор тайное не уходит")
ok(tv.get(P(U[0])).status_code == 200 and tv.get(P(U[3])).status_code == 404 and tv.get(WHOLE).status_code == 404, "картинки телевизору: только то, что на столе")
ok(tv.get("/tv/torn?v=" + s["v"]).get_json() == {"same": True}, "без перемен ответ короткий")
do(gm, t, "tv", v=0)
ok(not tv.get("/tv/state").get_json()["torn"] and tv.get("/tv/torn").status_code == 404 and tv.get(P(U[0])).status_code == 404, "Мастер убрал стол с телевизора")
do(gm, t, "tv", v=1)

# ---------- последний кусок ----------
do(gm, t, "marks", marks=[{"x": .7, "y": .4, "t": MARK}, {"x": .2, "y": .8, "t": "Лодка"}])
do(gm, t, "title", title="Карта старого порта")
ok(items("Элара")[0]["name"] == "Обрывок карты «Карта старого порта»", "переименовали карту — переименован и обрывок")
do(pl2, t, "give", u=U[3], to="table")
ok(MARK not in text(pl.get(f"/torn/{t}/state")), "все куски на столе, но метка ещё тайна")
do(pl2, t, "join", 409, u=U[3], to=U[0])
x("UPDATE torn_pieces SET x = 900, y = 900 WHERE uid = ?", (U[3],))
do(pl2, t, "turn", u=U[3], d=spot(t, U[2])["r"] - spot(t, U[3])["r"] + 12)
j = do(pl2, t, "join", u=U[3], to=U[0])
ok(j["state"]["status"] == "done" and [m["t"] for m in j["state"]["whole"]["marks"]] == [MARK, "Лодка"], "последний край: карта собрана, метки проступили")
ok(pl.get(WHOLE).status_code == 200 and tv.get(WHOLE).status_code == 200 and out.get(WHOLE).status_code == 404, "целую карту видят отряд и телевизор, чужой — нет")
ok(tv.get("/tv/state").get_json()["torn"]["kind"] == "done", "телевизор показывает сборку")
hd = q("SELECT * FROM handouts")
pins = q("SELECT text, x, y, scope FROM handout_pins")
ok(len(hd) == 1 and hd[0]["title"] == "Карта старого порта" and NOTE in hd[0]["body"] and len(pins) == 2 and pins[0]["scope"] == "all", "карта в материалах, с метками и надписями на обороте")
ok("Карта старого порта" in text(pl.get(f"/campaign/{cid}/party")), "игрок находит её в материалах")
ok(any(r.get("done") for r in pl.get("/live").get_json()["torn"]) and not out.get("/live").get_json()["torn"], "тем, кто не за столом, приходит собранная карта")
do(pl, t, "grab", 409, u=U[0]); do(gm, t, "marks", 409, marks=[])

# ---------- отмена ----------
ok("собрана" in undo(), "отменяем сборку")
s = see(pl, t)
ok(s["status"] == "open" and "whole" not in s and len(s["table"]) == 4 and not q("SELECT id FROM handouts") and pl.get(WHOLE).status_code == 404, "карта снова в кусках, материала нет, целую не открыть")
ok(MARK not in text(pl.get(f"/torn/{t}/state")) + text(pl.get(f"/campaign/{cid}/party")) + text(pl.get(f"/campaign/{cid}/log")), "и метка снова тайна")
do(pl, t, "join", u=U[3], to=U[0])
ok(see(pl, t)["status"] == "done" and len(q("SELECT id FROM handouts")) == 1, "собрали второй раз: материал один")

# ---------- убрать карту и вернуть ----------
t2 = make(2, title="Вторая")
V = uids(t2)
do(gm, t2, "give", u=V[0], to="hero", hero=H["Торин"])
do(gm, t2, "remove")
ok(not items("Торин") and pl.get(P(V[0])).status_code == 404 and gm.get(f"/torn/{t2}").status_code == 404, "карту убрали вместе с обрывками")
undo()
ok(items("Торин") == [{"name": "Обрывок карты «Вторая»", "u": V[0]}] and see(gm, t2)["pieces"][0]["at"] == "hero", "отмена вернула и карту, и обрывок")
do(gm, t2, "give", u=V[1], to="loot")
undo()
ok(see(gm, t2)["pieces"][1]["at"] == "gm" and not q("SELECT id FROM loot WHERE data LIKE '%torn%'"), "выдача отменяется")
do(gm, t2, "give", u=V[1], to="table")
undo()
ok(not see(gm, t2)["table"], "кусок на столе отменяется")

# ---------- герой-загадка ----------
make_u = make(3, title="Третья")
W = uids(make_u)
do(gm, make_u, "give", u=W[0], to="hero", hero=H["Торин"]); do(gm, make_u, "give", u=W[1], to="hero", hero=H["Элара"])
ok(see(pl, make_u)["found"] == 2, "найдено два")
x("UPDATE characters SET veiled = 1 WHERE id = ?", (H["Элара"],))
ok(see(pl, make_u)["found"] == 1 and see(gm, make_u)["found"] == 2, "обрывок у загадочного героя другим не считается: число его не выдаёт")
do(pl2, make_u, "give", u=W[1], to="table"); do(pl2, make_u, "grab", u=W[1])
ok("Элара" not in text(pl.get(f"/torn/{make_u}/state")) + text(pl.get(f"/campaign/{cid}/party")), "и на столе имя загадочного героя не названо")
x("UPDATE characters SET veiled = 0 WHERE id = ?", (H["Элара"],))

# ---------- страницы и уборка ----------
for u in (f"/campaign/{cid}/torn", f"/campaign/{cid}/torn/new", f"/torn/{t}", f"/torn/{t}/table", f"/torn/{t2}/table", f"/campaign/{cid}/party", f"/character/{H['Торин']}"):
    ok(gm.get(u).status_code == 200, "Мастер: " + u)
for u in (f"/campaign/{cid}/torn", f"/torn/{t}/table", f"/torn/{t2}/table", f"/campaign/{cid}/party", f"/character/{H['Торин']}"):
    ok(pl.get(u).status_code == 200, "игрок: " + u)
ok(pl.get(f"/campaign/{cid}/torn/new").status_code == 403 and out.get(f"/campaign/{cid}/torn").status_code == 404, "страница разрыва только Мастеру")
open(os.path.join(FOLDER, "p" + "0" * 20 + ".webp"), "wb").close()
open(os.path.join(FOLDER, "чужое.txt"), "wb").close()
x("INSERT INTO torn_pieces (map_id, uid, k, geom) VALUES (9999, 'px', 0, '{}')")
with A.app.app_context():
    TM.upgrade(A.get_db(), A.DATA_DIR)
left = os.listdir(FOLDER)
ok("p" + "0" * 20 + ".webp" not in left and "чужое.txt" in left and W[0] + ".webp" in left and not q("SELECT id FROM torn_pieces WHERE uid = 'px'"), "уборка при запуске трогает только ничьи картинки и куски")
print("ALL OK")
