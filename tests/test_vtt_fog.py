"""Поле: ручной туман — поле начинается закрытым, черновик и «Открыть игрокам», «Открывать сразу», комнаты, фигуры и кисть,
«Открыть всё / Закрыть всё», отмена; существа, местность и миниатюра под туманом не уходят игрокам и телевизору (герои видны
всегда); участник боя под туманом не виден в порядке ходов."""
from vtt_util import *
import seed  # noqa: F401

gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
mid = new_field(gm, cid, "Логово", w=1400, h=980, name="Логово 20x14.png", publish=True, fog=True)          # клетка 70 px
C = lambda cx, cy: [cx * 70 + 35, cy * 70 + 35]  # noqa: E731
F = lambda **kw: P(gm, f"/map/{mid}/fog", **kw)  # noqa: E731
rect = lambda x, y, w, h: json.dumps({"t": "rect", "x": x * 70, "y": y * 70, "w": w * 70, "h": h * 70})  # noqa: E731  прямоугольник в клетках
(hero,) = add(gm, mid, [["pc", torin]], *C(2, 2))
(g_hall,) = add(gm, mid, [["mon", "srd:goblin"]], *C(4, 3))
(g_crypt,) = add(gm, mid, [["mon", "srd:goblin"]], *C(12, 3))
(ogre,) = add(gm, mid, [["mon", "srd:ogre"]], 16 * 70, 9 * 70)
J(gm, f"/map/{mid}/shape", action="terrain", add=json.dumps([[4, 4], [12, 4]]))


def seen(c):
    return {t["id"] for t in state(c, mid).get_json()["tokens"]}


# ---------- новое поле закрыто целиком ----------
g = state(gm, mid).get_json()
p = state(pl, mid).get_json()
ok(g["fog"]["mode"] == "manual" and g["fog"]["ops"] == [] and g["fog"]["drafts"] == 0 and g["fog"]["instant"] is False and g["fog"]["rooms"] == [],
   "новое поле из картинки — под ручным туманом, черновик включён")
ok(p["fog"] == {"mode": "manual", "ops": []} and seen(pl) == {hero} and p["terrain"]["cells"] == [], "игрок видит только героя: существа и местность под туманом не приходят")
ok(len(g["tokens"]) == 4 and len(g["terrain"]["cells"]) == 2, "Мастер видит всё")
ok(pl.get(f"/map/{mid}/file?v=thumb").status_code == 404 and gm.get(f"/map/{mid}/file?v=thumb").status_code == 200, "миниатюру закрытого поля игрок не получает")
lib = pl.get(f"/campaign/{cid}/fields").get_json()["fields"][0]
ok(lib["thumb"] == "" and lib["fog"] is True, "в библиотеке игрока у поля под туманом нет миниатюры")
empty = J(gm, f"/campaign/{cid}/fields", mode="empty", cols="10", rows="8")["id"]
ok(state(gm, empty).get_json()["fog"]["mode"] == "none", "пустое поле (внезапный бой) — без тумана")
ok(P(pl, f"/map/{mid}/fog", action="all").status_code == 403, "туманом управляет только Мастер")
ok(P(gm, f"/map/{empty}/fog", action="op", op="show", shape=rect(0, 0, 2, 2)).status_code == 409, "на поле без тумана открывать нечего")

# ---------- черновик и «Открыть игрокам» ----------
s0 = state(pl, mid).get_json()
j = F(action="op", op="show", shape=rect(0, 0, 7, 7)).get_json()
ok(j["ok"] and j["data"]["fog"]["drafts"] == 1 and j["data"]["fog"]["ops"][0].get("draft") is True, "Мастер открыл зал — пока в черновике")
d = state(pl, mid, **poll(s0)).get_json()
ok("fog" not in d and d["tokens"] == [] and seen(pl) == {hero} and "draft" not in text_of(state(pl, mid)), "черновик игрокам не уходит: ни фигуры, ни фишки")
ok(F(action="send").get_json()["data"]["fog"]["drafts"] == 0, "«Открыть игрокам» отправляет черновик")
d = state(pl, mid, **poll(s0)).get_json()
ok(d.get("full") and len(d["fog"]["ops"]) == 1 and {t["id"] for t in d["tokens"]} == {hero, g_hall} and d["terrain"]["cells"] == [[4, 4]],
   "после отправки игрок получает туман, гоблина из зала и местность в открытой части — полным состоянием")
ok(F(action="send").status_code == 409, "пустой черновик не отправляется")
F(action="op", op="show", shape=rect(10, 0, 5, 7))
F(action="discard")
ok(state(gm, mid).get_json()["fog"]["drafts"] == 0 and len(state(gm, mid).get_json()["fog"]["ops"]) == 1 and seen(pl) == {hero, g_hall}, "черновик можно отменить целиком")

# ---------- «Открывать сразу», закрыть, фигуры ----------
ok(F(action="instant", on="1").get_json()["data"]["fog"]["instant"] is True, "режим «Открывать сразу»")
F(action="op", op="show", shape=json.dumps({"t": "circle", "x": C(12, 3)[0], "y": C(12, 3)[1], "r": 100}))
ok(seen(pl) == {hero, g_hall, g_crypt}, "в режиме «сразу» круг открылся игрокам без кнопки")
F(action="op", op="hide", shape=rect(11, 2, 3, 3))
ok(seen(pl) == {hero, g_hall}, "закрытая заново область снова прячет существо")
F(action="op", op="show", shape=json.dumps({"t": "poly", "p": [[770, 140], [980, 140], [980, 350], [770, 350]]}))
ok(g_crypt in seen(pl), "многоугольник открывает")
F(action="op", op="hide", shape=json.dumps({"t": "cells", "px": 70, "py": 70, "ox": 0, "oy": 0, "c": [[12, 3], [12, 2], [11, 3], [13, 3], [12, 4], [11, 2], [13, 2], [11, 4], [13, 4]]}))
ok(g_crypt not in seen(pl), "ластик (кисть по клеткам) закрывает")
ok(ogre not in seen(pl), "огр в неоткрытой части не виден")
F(action="op", op="show", shape=rect(16, 9, 1, 1))
ok(ogre in seen(pl), "Большое существо видно, если открыт хотя бы край его пространства")
F(action="op", op="hide", shape=rect(16, 9, 1, 1))
for bad in ('{"t":"rect","x":0,"y":0,"w":0,"h":5}', '{"t":"poly","p":[[0,0],[1,1]]}', '{"t":"blob"}', "не json", '{"t":"circle","x":"a","y":0,"r":5}'):
    ok(F(action="op", op="show", shape=bad).status_code == 400, f"плохая фигура отклоняется: {bad[:24]}")
ok(F(action="op", op="burn", shape=rect(0, 0, 1, 1)).status_code == 400, "неизвестная операция отклоняется")

# ---------- комнаты ----------
j = F(action="room_add", name="Тайный склеп", shape=rect(10, 0, 5, 7)).get_json()
room = j["data"]["fog"]["rooms"][0]
ok(room["name"] == "Тайный склеп" and "Тайный склеп" not in text_of(state(pl, mid)) and "rooms" not in state(pl, mid).get_json()["fog"], "комната обведена; её название игрокам не уходит")
F(action="room", id=str(room["id"]))
ok(g_crypt in seen(pl), "касание комнаты открывает её целиком")
F(action="room", id=str(room["id"]))
ok(g_crypt not in seen(pl), "повторное касание закрывает")
ok("«Тайный склеп» — закрыто" in gm.get(f"/map/{mid}/history").get_json()["ops"][0]["label"], "в истории поля — какая комната открыта или закрыта")
F(action="instant", on="0")
F(action="room", id=str(room["id"]))
ok(g_crypt not in seen(pl) and state(gm, mid).get_json()["fog"]["drafts"] == 1, "с черновиком комната открывается сначала только у Мастера")
F(action="send")
ok(g_crypt in seen(pl), "…и у игроков — после «Открыть игрокам»")

# ---------- отмена поля ----------
J(gm, f"/map/{mid}/undo")
ok(g_crypt not in seen(pl) and state(gm, mid).get_json()["fog"]["drafts"] == 1, "отмена поля возвращает отправленное в черновик — у игроков комната снова закрыта")
J(gm, f"/map/{mid}/redo")
ok(g_crypt in seen(pl), "повтор снова открывает")
ok(F(action="room_del", id=str(room["id"])).get_json()["data"]["fog"]["rooms"] == [] and g_crypt in seen(pl), "комнату можно убрать — туман при этом не меняется")

# ---------- бой: участник под туманом ----------
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
J(gm, f"/map/{mid}/combat", action="start", ids=json.dumps([hero, g_hall, ogre]))
order = [o["name"] for o in state(pl, mid).get_json()["combat"]["order"]]
ok(order == ["Торин", "Гоблин 1"] or order == ["Торин", "Гоблин"], f"участник боя под туманом (огр) игрокам в порядке ходов не виден: {order}")
ok("Огр" in [o["name"] for o in state(gm, mid).get_json()["combat"]["order"]] and "Огр" not in pl.get(f"/campaign/{cid}/combat").get_data(as_text=True), "Мастер его видит; в блоке боя у игрока его нет")
F(action="instant", on="1")
F(action="op", op="show", shape=rect(15, 8, 3, 3))
ok("Огр" in [o["name"] for o in state(pl, mid).get_json()["combat"]["order"]], "туман открыли — огр появился в порядке ходов")
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "end"})

# ---------- открыть всё, закрыть всё, без тумана ----------
n = len(q("SELECT id FROM vtt_fog_ops WHERE map_id = ?", (mid,)))
F(action="all")
ok(n > 3 and len(q("SELECT id FROM vtt_fog_ops WHERE map_id = ?", (mid,))) == 1 and seen(pl) == {hero, g_hall, g_crypt, ogre}, "«Открыть всё»: видно всё, прежние мазки больше не хранятся")
J(gm, f"/map/{mid}/undo")
ok(len(q("SELECT id FROM vtt_fog_ops WHERE map_id = ?", (mid,))) == n and ogre in seen(pl) and g_crypt in seen(pl), "«Открыть всё» отменяется: прежний туман на месте")
F(action="none")
ok(seen(pl) == {hero}, "«Закрыть всё» — снова только герой")
tv = tv_client(gm)
P(gm, f"/map/{mid}/tv", action="show")
t = state(tv, mid).get_json()
ok({k["id"] for k in t["tokens"]} == {hero} and t["fog"]["mode"] == "manual" and tv.get(f"/map/{mid}/file?v=thumb").status_code == 404, "телевизор под туманом видит то же, что игроки")
ok(F(action="mode", mode="none").get_json()["data"]["fog"]["mode"] == "none" and seen(pl) == {hero, g_hall, g_crypt, ogre} and pl.get(f"/map/{mid}/file?v=thumb").status_code == 200,
   "«Без тумана» — поле видно целиком")
F(action="mode", mode="manual")
ok(seen(pl) == {hero}, "туман включили обратно — закрытое осталось закрытым")

# ---------- копия поля ----------
F(action="room_add", name="Зал", shape=rect(0, 0, 7, 7))
j = J(gm, f"/map/{mid}/edit", action="duplicate", tokens="1")
dup = q("SELECT id FROM campaign_maps ORDER BY id DESC LIMIT 1")[0]["id"]
df = state(gm, dup).get_json()["fog"]
ok(df["mode"] == "manual" and df["ops"] == [] and [r["name"] for r in df["rooms"]] == ["Зал"], "в копию поля переходят комнаты; сам туман — заново закрыт")
print("ALL OK")
