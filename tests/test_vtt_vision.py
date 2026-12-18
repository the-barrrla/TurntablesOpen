"""Поле, фаза 5: свет и зрение — многоугольник обзора (и его скорость), факел «как в книге», свет и взгляд не проходят сквозь
стены и закрытые двери, тёмное зрение, магическая тьма и «Дьявольское зрение», общий свет и «по календарю», предел обзора,
туман «по зрению»: существо за стеной игрокам не уходит, исследованное запоминается без существ, ослеплённый герой не видит,
телевизор «Один герой», «по зрению + ручной», свет догорает по времени мира, игрок зажигает свой факел, источники игрокам не уходят."""
import time

from PIL import Image

from vtt_util import *
import seed  # noqa: F401
from turntables import vtt_geom as G
from turntables import vtt_vision as V

# ---------- многоугольник обзора ----------
box = [(100, 100, 500, 100), (500, 100, 500, 400), (500, 400, 100, 400), (100, 400, 100, 100)]
poly = {"t": "poly", "p": [list(p) for p in V.vis_polygon(300, 250, box, 2000)]}
ok(G.in_shape(poly, 480, 380) and G.in_shape(poly, 120, 120) and not G.in_shape(poly, 520, 250) and not G.in_shape(poly, 300, 90), "в закрытой комнате видно только комнату")
gap = box[:1] + [(500, 100, 500, 200), (500, 300, 500, 400)] + box[2:]
poly = {"t": "poly", "p": [list(p) for p in V.vis_polygon(300, 250, gap, 2000)]}
ok(G.in_shape(poly, 900, 250) and not G.in_shape(poly, 900, 700) and not G.in_shape(poly, 600, 120), "в проём видно наружу — конусом, а за стеной рядом с проёмом — нет")
import random
rnd = random.Random(5)
many = []
for _ in range(700):
    x0, y0 = rnd.uniform(0, 4000), rnd.uniform(0, 3000)
    many.append((x0, y0, x0 + rnd.uniform(-150, 150), y0 + rnd.uniform(-150, 150)))
t0 = time.time()
pts = V.vis_polygon(2000, 1500, many, 5000)
dt = time.time() - t0
ok(len(pts) > 100 and dt < 1.5, f"700 стен: многоугольник обзора за {dt * 1000:.0f} мс (предел — 1,5 с)")

# ---------- поле ----------
gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
x("UPDATE campaigns SET players_act = 1 WHERE id = ?", (cid,))
mid = new_field(gm, cid, "Катакомбы", w=1400, h=980, name="Катакомбы 20x14.png", publish=True)          # клетка 70 px
C = lambda cx, cy: [cx * 70 + 35, cy * 70 + 35]  # noqa: E731
L, FOG, TOK = f"/map/{mid}/light", f"/map/{mid}/fog", f"/map/{mid}/token"
(h1,) = add(gm, mid, [["pc", torin]], *C(2, 6))
(h2,) = add(gm, mid, [["pc", elara]], *C(2, 2))
J(gm, L, action="senses", ids=json.dumps([h1]), darkvision="60")
J(gm, L, action="senses", ids=json.dumps([h2]), darkvision="0")            # Элара — «человек»: без тёмного зрения
MP = 8 / 70


def mask(kind, cell):
    state(gm, mid)                                  # любой запрос состояния пересчитывает маски, если что-то изменилось
    r = q("SELECT data FROM vtt_masks WHERE map_id = ? AND kind = ?", (mid, kind))
    if not r:
        return None
    px, py = C(*cell)
    return Image.open(io.BytesIO(r[0]["data"])).convert("L").getpixel((int(px * MP), int(py * MP)))


def fog_alpha(c, cell):
    s = state(c, mid).get_json()
    r = c.get(s["fog"]["vis"]["url"])
    assert r.status_code == 200, r.status_code
    px, py = C(*cell)
    return Image.open(io.BytesIO(r.data)).convert("RGBA").getpixel((int(px * MP), int(py * MP)))[3]


def put(tid, cell):
    t = tokens(gm, mid)[tid]
    assert J(gm, TOK, action="move", ids=json.dumps([tid]), to=json.dumps({tid: C(*cell)}), free="1", base=str(t["rev"]))["ok"]


def seen(c):
    return set(tokens(c, mid))


ok(J(gm, FOG, action="mode", mode="vision")["ok"] and state(gm, mid).get_json()["fog"]["mode"] == "vision", "туман «По зрению» включён")
ok(J(gm, FOG, action="all")["ok"] is False and P(gm, FOG, action="all").get_json()["code"] == "vision", "в режиме «По зрению» вручную туман не открыть — подсказка про «+ ручной»")
ok(mask("party", (10, 2)) == 255 and mask("light", (10, 2)) == 255, "общий свет «Ярко», стен нет — отряд видит поле")

# ---------- факел «как в книге» ----------
ok(J(gm, L, action="global", ambient="dark")["ok"] and state(gm, mid).get_json()["fog"]["light"] == {"ambient": "dark", "now": "dark", "limit": 0, "explore": True}, "общий свет — «Темно»")
ok(mask("h%d" % h2, (3, 2)) == 0, "в темноте без света и тёмного зрения герой не видит даже соседнюю клетку")
ok(J(gm, L, action="token", ids=json.dumps([h2]), preset="torch")["ok"] and tokens(gm, mid)[h2]["light"] == {"name": "Факел", "b": 20, "d": 20, "dark": False}, "факел на фишке: яркий 20 + тусклый ещё 20")
ok((mask("light", (5, 2)), mask("light", (9, 2)), mask("light", (11, 2))) == (255, 128, 0), "факел: в 15 фт. — ярко, в 35 фт. — сумрак, в 45 фт. — темно (общий свет)")
ok((mask("h%d" % h2, (5, 2)), mask("h%d" % h2, (9, 2)), mask("h%d" % h2, (11, 2))) == (255, 128, 0), "герой с факелом видит ровно освещённое")
put(h1, (2, 8))            # 30 фт. от факела — в сумраке
ok(tokens(gm, mid)[h2]["lum"] == "bright" and tokens(gm, mid)[h1]["lum"] == "dim" and tokens(gm, mid)[h1]["sense"] == {"darkvision": 60}, "Мастеру у фишки — освещённость («ярко», «в сумраке») и чувства")
put(h1, (2, 6))

# ---------- тёмное зрение ----------
J(gm, L, action="token", ids=json.dumps([h2]), off="1")
ok((mask("h%d" % h1, (7, 6)), mask("h%d" % h1, (13, 6)), mask("h%d" % h1, (15, 6))) == (128, 128, 0), "тёмное зрение 60 фт.: темнота видна как сумрак (серым), дальше 60 фт. — ничего")
ok(mask("h%d" % h2, (3, 2)) == 0 and mask("party", (7, 6)) == 128, "человек без света не видит; отряд видит то, что видит дварф")
(gob,) = add(gm, mid, [["mon", "srd:goblin"]], *C(8, 6))
(far,) = add(gm, mid, [["mon", "srd:goblin"]], *C(18, 12))
ok(gob in seen(pl) and far not in seen(pl) and far in seen(gm), "гоблин в 30 фт. от дварфа виден игрокам, гоблин в темноте вдали — нет (Мастер видит обоих)")

# ---------- стена и дверь: ни свет, ни взгляд ----------
J(gm, f"/map/{mid}/wall", action="add", segs=json.dumps([[420, 0, 420, 980]]))
(w1,) = [w["id"] for w in state(gm, mid).get_json()["walls"]]
door = next(w for w in J(gm, f"/map/{mid}/wall", action="door_here", id=w1, x="420", y=str(C(0, 6)[1]))["data"]["walls"] if w["k"] == "door")
ok(mask("party", (7, 6)) == 0 and gob not in seen(pl), "за стеной с закрытой дверью — не видно: гоблин игрокам больше не уходит")
ok("Гоблин" not in text_of(state(pl, mid)) and "walls" not in state(pl, mid).get_json(), "в ответе игроку нет ни гоблина, ни стен")
J(gm, L, action="add", x=str(C(7, 6)[0]), y=str(C(7, 6)[1]), preset="torch")
ok(mask("light", (7, 5)) == 255 and mask("light", (4, 6)) == 0 and mask("party", (7, 6)) == 0, "факел за закрытой дверью светит только в своей комнате — свет сквозь дверь не идёт")
ps = state(pl, mid).get_json()
ok("lights" not in ps["fog"] and "light" not in ps["fog"] and "Факел" not in text_of(state(pl, mid)) and len(state(gm, mid).get_json()["fog"]["lights"]) == 1, "список источников света игрокам не уходит (Мастеру — уходит)")
J(gm, L, action="reset_explored")             # пока было «Ярко» и без стен, отряд успел увидеть всё поле — забываем
J(gm, f"/map/{mid}/wall", action="door", id=door["id"], state="open")
ok(mask("light", (4, 6)) == 255 and mask("party", (7, 6)) == 255 and gob in seen(pl), "дверь открыта — свет и взгляд проходят: гоблин появился у игроков")
a_seen, a_never = fog_alpha(pl, (7, 6)), fog_alpha(pl, (15, 1))
ok(a_seen < 30 and a_never > 240, f"картинка тумана: видимое прозрачно ({a_seen}), невиданное закрыто ({a_never})")

# ---------- исследованное: память без существ ----------
J(gm, f"/map/{mid}/wall", action="door", id=door["id"], state="closed")
a_mem = fog_alpha(pl, (8, 6))
ok(gob not in seen(pl) and 120 < a_mem < 220, f"дверь закрыта: комната осталась «исследованной» (приглушена, {a_mem}), а гоблина игроки не видят")
J(gm, f"/map/{mid}/shape", action="terrain", kind="water", add=json.dumps([[9, 6], [15, 12]]))
ok(state(pl, mid).get_json()["terrain"]["zones"]["water"]["cells"] == [[9, 6]], "местность в исследованной комнате игрок помнит, в невиданной — не получает")
ok(J(gm, L, action="reset_explored")["ok"] and fog_alpha(pl, (8, 6)) > 240, "«Сбросить исследованное» — комната снова закрыта")
J(gm, f"/map/{mid}/wall", action="door", id=door["id"], state="open")
J(gm, f"/map/{mid}/wall", action="door", id=door["id"], state="closed")
ok(J(gm, L, action="global", explore="0")["ok"] and fog_alpha(pl, (8, 6)) > 240 and "water" not in state(pl, mid).get_json()["terrain"]["zones"], "«Помнить исследованное» выключено — невидимое сейчас закрыто полностью")
J(gm, L, action="global", explore="1")

# ---------- магическая тьма и «Дьявольское зрение» ----------
dk = J(gm, L, action="add", x=str(C(4, 9)[0]), y=str(C(4, 9)[1]), preset="darkness")["id"]
put(h1, (0, 9))            # вне сферы тьмы (она — 15 фт. вокруг клетки 4,9)
ok(mask("h%d" % h1, (4, 9)) == 0 and mask("h%d" % h1, (0, 11)) == 128, "в магическую тьму тёмное зрение не видит (а рядом — видит)")
J(gm, L, action="add", x=str(C(4, 10)[0]), y=str(C(4, 10)[1]), preset="torch")
ok(mask("light", (4, 10)) == 0 and mask("light", (4, 13)) == 255, "факел внутри «Тьмы» её не освещает (за её пределами — светит)")
J(gm, L, action="senses", ids=json.dumps([h1]), devil="1")
ok(mask("h%d" % h1, (4, 9)) == 255, "«Дьявольское зрение» видит и в магической тьме")
J(gm, L, action="senses", ids=json.dumps([h1]), devil="0")
ok(J(gm, L, action="del", id=dk)["ok"] and mask("h%d" % h1, (4, 9)) == 255, "источник тьмы убран — факел снова светит")
ok(J(gm, f"/map/{mid}/undo")["ok"] and mask("h%d" % h1, (4, 9)) == 0, "отмена поля возвращает источник")
J(gm, L, action="del", id=dk)

# ---------- ослеплённый и без сознания ----------
put(h1, (2, 6))
J(gm, f"/map/{mid}/wall", action="door", id=door["id"], state="open")
ok(gob in seen(pl), "(дверь открыта: дварф видит гоблина)")
gm.post(f"/character/{torin}/track", data={"csrf_token": gm.t, "op": "effects", "cond": ["blinded"]})
ok(mask("h%d" % h1, (3, 6)) == 0 and gob not in seen(pl), "ослеплённый герой ничего не добавляет в видимость отряда")
gm.post(f"/character/{torin}/track", data={"csrf_token": gm.t, "op": "effects", "cond": []})
ok(gob in seen(pl), "ослепление снято — снова видит")

# ---------- телевизор: «Весь отряд» и «Один герой» ----------
tv = tv_client(gm)
P(gm, f"/map/{mid}/tv", action="show")
ts = state(tv, mid).get_json()
ok(ts["fog"]["vis"]["eye"] == "party" and gob in seen(tv) and tv.get(ts["fog"]["vis"]["url"]).status_code == 200 and "lights" not in ts["fog"], "ТВ «Весь отряд»: видит то же, что отряд; картинка тумана ему доступна")
ok(J(gm, f"/map/{mid}/tv", action="vision", who=f"pc:{elara}")["ok"], "Мастер переключил ТВ на «Один герой»")
ts = state(tv, mid).get_json()
ok(ts["fog"]["vis"]["eye"] == f"h{h2}" and gob not in seen(tv) and gob in seen(pl), "ТВ глазами Элары (без света и тёмного зрения): гоблина нет; у игроков — общая видимость")
J(gm, f"/map/{mid}/tv", action="vision", who="party")

# ---------- «По зрению + ручной» ----------
ok(far not in seen(pl) and J(gm, FOG, action="mode", mode="both")["ok"], "режим «По зрению + ручной»")
J(gm, FOG, action="instant", on="1")
ok(J(gm, FOG, action="op", op="show", shape=json.dumps({"t": "rect", "x": 17 * 70, "y": 11 * 70, "w": 210, "h": 210}))["ok"] and far in seen(pl) and fog_alpha(pl, (18, 12)) < 30,
   "Мастер открыл вручную то, чего герои не видят: гоблин вдали появился, место на картинке открыто")
J(gm, FOG, action="mode", mode="vision")
ok(far not in seen(pl), "обратно «По зрению» — ручное открытие не действует")

# ---------- предел обзора и «по календарю» ----------
J(gm, L, action="global", ambient="bright")
ok(mask("party", (4, 12)) == 255 and mask("party", (12, 2)) == 0, "«Ярко»: по эту сторону стены видно далеко, за стеной — нет")
J(gm, L, action="global", limit="20")
ok(mask("h%d" % h2, (5, 2)) == 255 and mask("h%d" % h2, (2, 12)) == 0, "предел обзора 20 фт. (туман, метель): дальше — не видно")
J(gm, L, action="global", limit="0", ambient="calendar")
for hh, want in ((12, "bright"), (21, "dark"), (18, "dim"), (5, "dim"), (3, "dark")):
    x("UPDATE campaigns SET world_time = ?, live_version = live_version + 1 WHERE id = ?", (10 * 1440 + hh * 60, cid))
    ok(state(gm, mid).get_json()["fog"]["light"]["now"] == want, f"«По календарю»: в {hh}:00 — {V.AMBIENT[want].lower()}")
ok(mask("light", (18, 1)) == 0 and mask("light", (7, 5)) == 255, "ночью по календарю поле тёмное — светят только факелы")

# ---------- свет догорает; игрок зажигает свой факел ----------
r = P(pl2, L, action="token", ids=json.dumps([h2]), preset="torch")
ok(r.status_code == 200 and tokens(pl2, mid)[h2]["light"]["name"] == "Факел" and mask("light", (3, 2)) == 255, "игрок зажёг факел на своей фишке")
ok(P(pl2, L, action="token", ids=json.dumps([h1]), preset="torch").status_code == 403 and P(pl2, L, action="add", x="100", y="100", preset="torch").status_code == 403
   and P(pl2, L, action="global", ambient="bright").status_code == 403, "чужой фишке свет не зажечь; источники и общий свет — только Мастер")
s0 = state(gm, mid).get_json()
x("UPDATE campaigns SET world_time = world_time + 59, live_version = live_version + 1 WHERE id = ?", (cid,))
ok("light" in tokens(gm, mid)[h2], "через 59 минут мира факел ещё горит")
s0 = state(gm, mid).get_json()
x("UPDATE campaigns SET world_time = world_time + 2, live_version = live_version + 1 WHERE id = ?", (cid,))
s1 = state(gm, mid, **poll(s0)).get_json()
ok("light" not in tokens(gm, mid)[h2] and any("догорел" in al for al in s1.get("alerts", [])) and mask("light", (3, 2)) == 0, "через час мира факел догорел: свет погас, Мастеру — предупреждение")
ok(J(pl2, L, action="token", ids=json.dumps([h2]), off="1")["ok"], "«Погасить» на своей фишке")

# ---------- Universal VTT: свет из файла ----------
import base64
raw = json.dumps({"format": 0.3, "resolution": {"map_origin": {"x": 0, "y": 0}, "map_size": {"x": 10, "y": 7}, "pixels_per_grid": 70},
                  "line_of_sight": [], "portals": [], "environment": {"ambient_light": "ff101018"},
                  "lights": [{"position": {"x": 2, "y": 2}, "range": 8, "intensity": 1, "color": "ffeccd8b", "shadows": True}],
                  "image": base64.b64encode(png(700, 490).getvalue()).decode()}).encode()
r = gm.post(f"/campaign/{cid}/fields", data={"csrf_token": gm.t, "mode": "uvtt", "title": "Грот", "file": (io.BytesIO(raw), "g.dd2vtt")}, content_type="multipart/form-data", headers=FETCH)
fg = state(gm, r.get_json()["id"]).get_json()["fog"]
ok(fg["mode"] == "vision" and fg["light"]["ambient"] == "dark" and [(z["x"], z["y"], z["b"], z["d"]) for z in fg["lights"]] == [(140, 140, 20, 20)],
   "Universal VTT: туман по зрению, тёмный общий свет из файла, радиус 8 клеток — яркий 20 + тусклый ещё 20")
print("ALL OK")
