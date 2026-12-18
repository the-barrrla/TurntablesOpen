"""Поле, фаза 4: стены и двери (не пускают фишки, углы не срезаются, игрокам не уходят), «Дверь здесь», двери у игроков
(рядом, запертая — заявка Мастеру, настройка кампании), тайная дверь, двери под туманом, виды преград, большие существа,
стены из комнат тумана, отмена; Universal VTT — импорт, ошибки, выгрузка и обратный импорт; зоны местности и стартовая зона."""
import base64

from vtt_util import *
import seed  # noqa: F401

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
x("UPDATE campaigns SET players_act = 1 WHERE id = ?", (cid,))
mid = new_field(gm, cid, "Склеп", w=1400, h=980, name="Склеп 20x14.png", publish=True)          # клетка 70 px
C = lambda cx, cy: [cx * 70 + 35, cy * 70 + 35]  # noqa: E731
(h1,) = add(gm, mid, [["pc", torin]], *C(2, 2))
W = f"/map/{mid}/wall"


def mv(c, tid, cell, path=None, **kw):
    t = tokens(gm, mid)[tid]
    return P(c, f"/map/{mid}/token", action="move", ids=json.dumps([tid]), to=json.dumps({tid: C(*cell)}),
             path=json.dumps([C(*p) for p in (path or [])]), base=str(t["rev"]), **kw)


def walls():
    return {w["id"]: w for w in state(gm, mid).get_json()["walls"]}


def put(cell):
    """Мастер переставляет героя без счёта и проверок."""
    assert mv(gm, h1, cell, free="1").status_code == 200


# ---------- стена: Мастер рисует, игроки её не получают ----------
j = J(gm, W, action="add", segs=json.dumps([[280, 0, 280, 280]]))
(w1,) = j["ids"]
ok(j["ok"] and walls()[w1]["s"] == [280, 0, 280, 280] and walls()[w1]["k"] == "wall" and walls()[w1]["f"] == 15, "Мастер поставил стену: вид «стена», все четыре галочки")
ps = state(pl, mid)
ok("walls" not in ps.get_json() and ps.get_json()["doors"] == [] and "280" not in json.dumps(ps.get_json().get("doors")), "игроку стены не уходят — только список видимых дверей (пуст)")
ok(P(pl, W, action="add", segs=json.dumps([[0, 0, 70, 0]])).status_code == 403 and P(pl, W, action="clear").status_code == 403, "игрок стены не рисует и не убирает")
ok(J(gm, W, action="add", segs=json.dumps([[5, 5, 5.5, 5]]))["ok"] is False, "слишком короткая стена не ставится")

# ---------- стена не пускает; угол не срезается; в обход — можно ----------
r = mv(pl, h1, (5, 2))
ok(r.status_code == 409 and r.get_json()["code"] == "wall" and tokens(gm, mid)[h1]["x"] == C(2, 2)[0], "игрок не проходит сквозь стену: отказ, фишка на месте")
ok("стен" not in text_of(r), "в отказе нет слова «стена» — только «преграда»")
r = mv(pl, h1, (5, 2), path=[(2, 4), (5, 4)])
ok(r.status_code == 200 and tokens(gm, mid)[h1]["x"] == C(5, 2)[0], "в обход стены — проходит")
put((3, 3))
ok(mv(pl, h1, (4, 4)).get_json().get("code") == "wall", "диагональ через конец стены (срезать угол) — нельзя")
ok(mv(pl, h1, (4, 4), path=[(3, 4)]).status_code == 200, "тот же угол в два шага — можно")
put((2, 2))
j = mv(gm, h1, (5, 2)).get_json()
ok(j["ok"] and j["move"].get("wall") == "стену" and tokens(gm, mid)[h1]["x"] == C(5, 2)[0], "Мастеру стена не мешает: фишка встаёт, в ответе — «сквозь стену»")
put((2, 2))

# ---------- «Дверь здесь» ----------
j = J(gm, W, action="door_here", id=w1, x="281", y="100")
ws = walls()
door = next(w for w in ws.values() if w["k"] == "door")
ok(j["ok"] and len(ws) == 3 and w1 not in ws and door["s"] == [280, 70, 280, 140] and door["d"] == "closed", "«Дверь здесь» режет стену: стена, дверь в клетку, стена; дверь закрыта")
did = door["id"]
d = state(pl, mid).get_json()["doors"]
ok(d == [{"id": did, "s": [280, 70, 280, 140], "open": False}], "игрок получает дверь (без «заперта» и прочего) — и только её")

# ---------- игрок и дверь ----------
r = P(pl, W, action="door", id=did)
ok(r.status_code == 409 and r.get_json()["code"] == "far", "издалека дверь не открыть")
put((3, 1))
r = mv(pl, h1, (4, 1))
ok(r.status_code == 409 and "Дверь закрыта" in text_of(r), "закрытая дверь не пускает: «Дверь закрыта»")
j = J(pl, W, action="door", id=did)
ok(j["ok"] and j["door"] == "open" and walls()[did]["d"] == "open" and state(pl, mid).get_json()["doors"][0]["open"] is True, "стоя рядом, игрок открывает дверь")
ok(mv(pl, h1, (4, 1)).status_code == 200, "в открытую дверь — проходит")
ok(J(pl, W, action="door", id=did)["door"] == "closed" and mv(pl, h1, (3, 1)).status_code == 409, "закрыл за собой — обратно не пройти")
ok(P(pl2, W, action="door", id=did).get_json()["code"] == "foreign", "игрок без фишки на поле двери не трогает")

# ---------- запертая дверь: заявка Мастеру ----------
ok(J(gm, W, action="door", id=did, state="locked")["ok"] and walls()[did]["d"] == "locked", "Мастер запер дверь")
ok(state(pl, mid).get_json()["doors"][0] == {"id": did, "s": [280, 70, 280, 140], "open": False} and "locked" not in text_of(state(pl, mid)), "игрок не знает, что дверь заперта, пока не попробует")
j = J(pl, W, action="door", id=did)
ok(j["ok"] and j.get("locked") is True and walls()[did]["d"] == "locked", "игрок пробует — «Заперто», дверь остаётся запертой")
reqs = state(gm, mid).get_json()["requests"]
ok(len(reqs) == 1 and reqs[0].get("door") == did and reqs[0]["who"] == "Торин", "Мастеру приходит заявка «Торин пробует дверь»")
ok(state(pl, mid).get_json()["requests"] == [] and state(pl2, mid).get_json()["requests"] == [], "игрокам эта заявка не показывается")
ok(P(pl, f"/map/{mid}/request", action="ok", id=reqs[0]["id"]).status_code == 403, "игрок сам себе запертую дверь не открывает")
ok(J(gm, f"/map/{mid}/request", action="ok", id=reqs[0]["id"])["ok"] and walls()[did]["d"] == "open" and state(gm, mid).get_json()["requests"] == [], "Мастер принял — дверь открыта, заявка ушла")
x("UPDATE campaigns SET vtt = ? WHERE id = ?", (json.dumps({"doors_players": False}), cid))
r = P(pl, W, action="door", id=did)
ok(r.status_code == 403 and r.get_json()["code"] == "gm_only" and state(pl, mid).get_json()["field"]["rules"]["doors"] is False, "настройка кампании «Игроки открывают двери» выключена — двери открывает Мастер")
x("UPDATE campaigns SET vtt = '{}' WHERE id = ?", (cid,))
ok(J(gm, W, action="door", id=did)["ok"] and walls()[did]["d"] == "closed", "касание Мастера переключает дверь: открыта → закрыта")

# ---------- отмена и повтор ----------
before = walls()
ok(J(gm, f"/map/{mid}/undo")["ok"] and walls()[did]["d"] == "open", "отмена поля возвращает дверь в прежнее состояние")
ok(J(gm, f"/map/{mid}/redo")["ok"] and walls() == before, "повтор — снова закрыта")
n_before = len(q("SELECT id FROM vtt_walls WHERE map_id = ?", (mid,)))
ok(J(gm, W, action="del", ids=json.dumps(list(before)))["ok"] and walls() == {}, "стены удалены")
ok(J(gm, f"/map/{mid}/undo")["ok"] and {k: (v["s"], v["k"], v["d"]) for k, v in walls().items()} == {k: (v["s"], v["k"], v["d"]) for k, v in before.items()} and len(before) == n_before,
   "отмена возвращает их с прежними номерами")

# ---------- тайная дверь ----------
(sec,) = J(gm, W, action="add", segs=json.dumps([[700, 0, 700, 70]]), kind="secret")["ids"]
ps = state(pl, mid).get_json()
ok(walls()[sec]["d"] == "closed" and all(dd["id"] != sec for dd in ps["doors"]) and "700" not in json.dumps(ps["doors"]), "тайная дверь игроку не уходит ни в каком виде")
put((9, 0))
ok(mv(pl, h1, (10, 0)).get_json().get("code") == "wall" and "Дверь" not in text_of(mv(pl, h1, (10, 0))), "для игрока тайная дверь — просто преграда")
ok(P(pl, W, action="door", id=sec).status_code == 409, "открыть тайную дверь игрок не может: для него её нет")
ok(J(gm, W, action="reveal", id=sec)["ok"] and walls()[sec]["k"] == "door" and any(dd["id"] == sec for dd in state(pl, mid).get_json()["doors"]), "«Показать игрокам» — тайная дверь становится обычной")

# ---------- виды преград ----------
(win, cur, low, grate) = J(gm, W, action="add", segs=json.dumps([[140, 420, 140, 490], [140, 490, 140, 560], [140, 560, 140, 630], [140, 630, 140, 700]]))["ids"]
for i, k in ((win, "window"), (cur, "curtain"), (low, "low"), (grate, "grate")):
    assert J(gm, W, action="edit", id=i, kind=k)["ok"]
ws = walls()
ok((ws[win]["f"], ws[cur]["f"], ws[low]["f"], ws[grate]["f"]) == (9, 6, 0, 1), "окно — не пройти и область; завеса — не видно и не светит; низкая — ничего; решётка — не пройти")
put((1, 6))
ok(mv(pl, h1, (2, 6)).get_json().get("code") == "wall", "окно не пускает фишку")
put((1, 7))
ok(mv(pl, h1, (2, 7)).status_code == 200, "завеса пропускает")
put((1, 8))
ok(mv(gm, h1, (2, 8)).get_json()["move"]["ft"] == 10, "шаг через низкую преграду — как по труднопроходимой: 10 фт.")
put((1, 9))
ok(mv(pl, h1, (2, 9)).get_json().get("code") == "wall", "решётка не пускает")
ok(J(gm, W, action="edit", id=grate, flags="0")["ok"] and mv(pl, h1, (2, 9)).status_code == 200, "Мастер снял галочку «не пройти» — проходит")
ok(J(gm, W, action="edit", id=win, pts=json.dumps({win: [140, 420, 210, 420]}))["ok"] and walls()[win]["s"] == [140, 420, 210, 420], "конец преграды можно перетащить")

# ---------- большое существо проверяется всем телом ----------
(ogre,) = add(gm, mid, [["mon", "srd:ogre"]], 140 + 700, 420)          # Большой: клетки 11..12 × 5..6
J(gm, W, action="add", segs=json.dumps([[910, 350, 910, 420]]))        # стена справа от верхней клетки огра
tg = tokens(gm, mid)[ogre]
j = J(gm, f"/map/{mid}/token", action="move", ids=json.dumps([ogre]), to=json.dumps({ogre: [tg["x"] + 70, tg["y"]]}))
ok(tg["size"] == "large" and j["move"].get("wall") == "стену", "огр задевает стену верхней клеткой — «сквозь стену»")
J(gm, f"/map/{mid}/undo")
put((12, 6))
ok("wall" not in mv(gm, h1, (13, 6)).get_json()["move"], "средний герой в нижнем ряду проходит рядом со стеной свободно")

# ---------- двери и туман ----------
ok(J(gm, f"/map/{mid}/fog", action="mode", mode="manual")["ok"] and state(pl, mid).get_json()["doors"] == [], "под туманом двери игроку не уходят")
J(gm, f"/map/{mid}/fog", action="instant", on="1")
J(gm, f"/map/{mid}/fog", action="op", op="show", shape=json.dumps({"t": "rect", "x": 0, "y": 0, "w": 280, "h": 280}))
ok([dd["id"] for dd in state(pl, mid).get_json()["doors"]] == [did], "открыта комната по одну сторону двери — дверь видна (а тайная за туманом — нет)")
tvc = tv_client(gm)
P(gm, f"/map/{mid}/tv", action="show")
ts = state(tvc, mid).get_json()
ok("walls" not in ts and [dd["id"] for dd in ts["doors"]] == [did] and P(tvc, W, action="door", id=did).status_code == 403, "телевизор: стен нет, видимая дверь есть, открывать не может")

# ---------- стены из комнат тумана ----------
J(gm, f"/map/{mid}/fog", action="room_add", name="Зал", shape=json.dumps({"t": "rect", "x": 700, "y": 700, "w": 280, "h": 210}))
n0 = len(walls())
j = J(gm, W, action="from_rooms")
ok(j["ok"] and len(j["ids"]) == 4 and len(walls()) == n0 + 4 and all(walls()[i]["src"] == "room" for i in j["ids"]), "«Стены из комнат» — четыре стены по контуру комнаты тумана")
ok(P(gm, W, action="from_rooms").status_code == 409, "второй раз те же стены не дублируются")
ok(J(gm, W, action="clear")["ok"] and walls() == {} and J(gm, f"/map/{mid}/undo")["ok"] and len(walls()) == n0 + 4, "«Убрать все стены» — и отмена возвращает")
J(gm, f"/map/{mid}/fog", action="mode", mode="none")

# ---------- копия поля ----------
j = P(gm, f"/campaign/{cid}/fields", mode="copy", src=mid, title="Копия").get_json()
ok(len(state(gm, j["id"]).get_json()["walls"]) == n0 + 4, "копия поля — со стенами и дверями")

# ---------- Universal VTT ----------
img = png(700, 490).getvalue()


def uvtt(**over):
    d = {"format": 0.3, "resolution": {"map_origin": {"x": 0, "y": 0}, "map_size": {"x": 10, "y": 7}, "pixels_per_grid": 70},
         "line_of_sight": [[{"x": 1, "y": 1}, {"x": 4, "y": 1}, {"x": 4, "y": 3}]], "objects_line_of_sight": [[{"x": 6, "y": 5}, {"x": 7, "y": 5}]],
         "portals": [{"position": {"x": 4, "y": 3.5}, "bounds": [{"x": 4, "y": 3}, {"x": 4, "y": 4}], "rotation": 1.5708, "closed": True, "freestanding": False},
                     {"position": {"x": 2.5, "y": 1}, "bounds": [{"x": 2, "y": 6}, {"x": 3, "y": 6}], "rotation": 0, "closed": False, "freestanding": False}],
         "environment": {"baked_lighting": True, "ambient_light": "ff575112"},
         "lights": [{"position": {"x": 2, "y": 2}, "range": 4, "intensity": 1, "color": "ffeccd8b", "shadows": True}],
         "image": base64.b64encode(img).decode()}
    d.update(over)
    return json.dumps(d).encode()


def imp(raw, name="Пещера.dd2vtt", title=""):
    return gm.post(f"/campaign/{cid}/fields", data={"csrf_token": gm.t, "mode": "uvtt", "title": title, "file": (io.BytesIO(raw), name)},
                   content_type="multipart/form-data", headers=FETCH)


r = imp(uvtt())
j = r.get_json()
ok(r.status_code == 200 and j["ok"] and "стен 3" in j["note"] and "дверей 2" in j["note"] and "света 1" in j["note"] and "10 × 7" in j["note"], "файл Universal VTT импортирован: сводка — стены, двери, свет, сетка")
um = j["id"]
s = state(gm, um).get_json()
got = sorted((w["s"], w["k"], w["d"], w["src"]) for w in s["walls"])
ok(got == sorted([([70, 70, 280, 70], "wall", "", "uvtt"), ([280, 70, 280, 210], "wall", "", "uvtt"), ([420, 350, 490, 350], "wall", "", "uvtt-obj"),
                  ([280, 210, 280, 280], "door", "closed", "uvtt"), ([140, 420, 210, 420], "door", "open", "uvtt")]),
   "стены и двери легли в пиксели картинки: клетки × размер клетки; закрытая и открытая двери; стены предметов помечены")
ok(s["field"]["grid"]["px"] == 70 and s["field"]["aligned"] is True and s["field"]["title"] == "Пещера" and s["fog"]["mode"] == "vision", "сетка взята из файла, выравнивать не нужно; туман — по зрению (вопрос 10)")
r = imp(uvtt(resolution={"map_origin": {"x": 2, "y": 1}, "map_size": {"x": 10, "y": 7}, "pixels_per_grid": 70},
             line_of_sight=[[{"x": 3, "y": 2}, {"x": 6, "y": 2}]], objects_line_of_sight=[], portals=[], lights=[]))
ok(state(gm, r.get_json()["id"]).get_json()["walls"][0]["s"] == [70, 70, 280, 70], "сдвиг начала карты (map_origin) учитывается")
for raw, name, msg in ((b"not json", "a.dd2vtt", "Это не файл Universal VTT"), (uvtt(image=""), "a.uvtt", "В файле нет картинки"),
                       (uvtt(image=base64.b64encode(b"junk").decode()), "a.df2vtt", "Картинка в файле повреждена"), (uvtt(), "a.json", "Выберите файл Universal VTT"),
                       (json.dumps({"image": "x"}).encode(), "a.dd2vtt", "Это не файл Universal VTT")):
    r = imp(raw, name)
    ok(r.status_code == 400 and msg in text_of(r), f"ошибка импорта: «{msg}»")
r = gm.get(f"/map/{um}/uvtt")
out = json.loads(r.get_data())
ok(r.status_code == 200 and out["resolution"]["pixels_per_grid"] == 70 and len(out["line_of_sight"]) == 2 and len(out["objects_line_of_sight"]) == 1
   and len(out["portals"]) == 2 and base64.b64decode(out["image"]) == img and len(out["lights"]) == 1 and "dd2vtt" in r.headers["Content-Disposition"],
   "выгрузка в Universal VTT: картинка, сетка, стены, двери и свет")
ok(sorted(p_["closed"] for p_ in out["portals"]) == [False, True] and out["lights"][0]["position"] == {"x": 2, "y": 2}, "двери выгружены с состоянием, свет — на своём месте")
r2 = imp(r.get_data(), "обратно.dd2vtt")
ok(sorted((w["s"], w["k"], w["d"]) for w in state(gm, r2.get_json()["id"]).get_json()["walls"]) == sorted((w["s"], w["k"], w["d"]) for w in s["walls"]), "выгруженный файл импортируется обратно тем же")
ok(pl.get(f"/map/{um}/uvtt").status_code == 403, "игрок поле не выгружает")

# ---------- зоны местности ----------
SH = f"/map/{mid}/shape"
J(gm, W, action="clear")
put((2, 12))
for kind, cells in (("water", [[3, 12]]), ("deep", [[4, 12]]), ("ice", [[5, 12]]), ("pit", [[6, 12]])):
    assert J(gm, SH, action="terrain", kind=kind, add=json.dumps(cells), **({"depth": "20"} if kind == "pit" else {}))["ok"]
z = state(gm, mid).get_json()["terrain"]["zones"]
ok(set(z) == {"water", "deep", "ice", "pit"} and z["pit"] == {"cells": [[6, 12]], "vis": "gm", "depth": 20} and z["ice"]["vis"] == "all", "зоны по видам; яма по умолчанию скрыта от игроков и помнит глубину")
pz_ = state(pl, mid).get_json()["terrain"]["zones"]
ok(set(pz_) == {"water", "deep", "ice"} and "depth" not in json.dumps(pz_), "игрок видит воду и лёд, скрытую яму — нет")
j = mv(gm, h1, (7, 12)).get_json()["move"]
ok(j["ft"] == 5 * 2 + 5 * 2 + 5 * 2 + 5 + 5 and len(j["hints"]) == 3 and "Акробатика" in j["hints"][0] and "обрыв 20 фт." in j["hints"][1] and "плывёт" in j["hints"][2],
   "вода, глубокая вода (не пловцу) и лёд стоят вдвое; Мастеру — подсказки: лёд, обрыв, глубокая вода")
put((2, 12))
s0 = state(gm, mid).get_json()
r = mv(pl, h1, (7, 12))
ok(r.status_code == 200 and "hints" not in r.get_json()["move"] and "обрыв" not in text_of(r), "игроку подсказки о скрытой яме не приходят")
al = state(gm, mid, **poll(s0)).get_json().get("alerts") or []
ok(len(al) == 1 and "⚠" in al[0] and "обрыв 20 фт." in al[0] and "Торин" in al[0], "Мастер получает предупреждение о ходе игрока: лёд, обрыв")
r = P(pl, f"/map/{mid}/undo")
ok(r.status_code == 200 and "обрыв" not in text_of(r), "отмена шага игроком не выдаёт яму")
other = new_field(gm, cid, "Этаж 2", publish=True)
ok(J(gm, SH, action="terrain", kind="portal", add=json.dumps([[9, 12]]), to=str(other))["ok"] and state(gm, mid).get_json()["terrain"]["zones"]["portal"]["title"] == "Этаж 2", "переход ведёт на другое поле кампании")
put((8, 12))
ok("переход на поле «Этаж 2»" in mv(gm, h1, (9, 12)).get_json()["move"]["hints"][0] and "to" not in state(pl, mid).get_json()["terrain"]["zones"].get("portal", {}), "встал на переход — подсказка Мастеру; игроку номер поля не уходит")
ok(J(gm, SH, action="terrain", kind="lava", add="[[1,1]]")["ok"] is False, "неизвестный вид местности не принимается")

# ---------- стартовая зона ----------
J(gm, SH, action="terrain", kind="start", add=json.dumps([[15, 2], [16, 2]]))
ok(state(pl2, mid).get_json()["terrain"]["zones"]["start"]["cells"] == [[15, 2], [16, 2]], "стартовую зону игроки видят")
E = lambda c_, cell: P(c_, f"/map/{mid}/token", action="enter", x=str(C(*cell)[0]), y=str(C(*cell)[1]))  # noqa: E731
r = E(pl2, (10, 10))
ok(r.status_code == 409 and r.get_json()["code"] == "zone", "вне стартовой зоны свою фишку не поставить")
r = E(pl2, (15, 2))
mine = [t for t in tokens(pl2, mid).values() if t.get("mine")]
ok(r.status_code == 200 and len(mine) == 1 and (mine[0]["x"], mine[0]["y"]) == tuple(C(15, 2)) and mine[0]["name"] == "Элара", "игрок сам поставил фишку своего героя в стартовую зону")
ok(E(pl2, (16, 2)).get_json()["code"] == "state" and E(pl, (16, 2)).get_json()["code"] == "state", "вторую фишку того же героя поставить нельзя")
J(gm, f"/map/{mid}/token", action="del", ids=json.dumps([mine[0]["id"]]))
put((15, 2))
ok(E(pl2, (15, 2)).get_json()["code"] == "occupied", "на занятую клетку — нельзя")
J(gm, f"/map/{mid}/edit", action="pause", on="1")
ok(E(pl2, (16, 2)).get_json()["code"] == "pause", "на паузе фишки не ставятся")
J(gm, f"/map/{mid}/edit", action="pause", on="0")
ok(J(gm, f"/map/{mid}/token", action="enter", x="1", y="1").get("ok") is not True, "Мастеру «войти в стартовую зону» не нужно — у него палитра")
print("ALL OK")
