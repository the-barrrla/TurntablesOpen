"""Поле, фаза 6б: рисунки и метки — кому видны (всем, только мне, только Мастеру), срок «на минуту», игроки рисуют только
по разрешению, ластик и «убрать мои», метки со статьёй вики (секретная статья игроку не раскрывается), скрытая метка,
своя метка игрока, метка под туманом, материал у метки, права и утечки."""
import time

from vtt_util import *
import seed  # noqa: F401

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
x("UPDATE campaigns SET players_act = 1 WHERE id = ?", (cid,))
mid = new_field(gm, cid, "Зал", w=1400, h=980, name="Зал 20x14.png", publish=True)
D = f"/map/{mid}/draw"
tv = tv_client(gm)
P(gm, f"/map/{mid}/tv", action="show")


def st(c):
    return state(c, mid).get_json()


def ids(c, key="draws"):
    return {d["id"] for d in st(c)[key]}


def draw(c, t, g_, **kw):
    return P(c, D, action="add", t=t, g=json.dumps(g_), **kw)


# ---------- рисунки Мастера: всем, только Мастеру, на минуту ----------
a1 = draw(gm, "path", {"p": [[100, 100], [150, 120], [220, 110]]}, color="red", w="8").get_json()["id"]
a2 = draw(gm, "arrow", {"a": [300, 300], "b": [400, 300]}, vis="gm").get_json()["id"]
a3 = draw(gm, "circle", {"x": 500, "y": 500, "r": 60}, ttl="60").get_json()["id"]
a4 = draw(gm, "text", {"x": 700, "y": 200}, text="Обрыв 30 фт.", color="white").get_json()["id"]
g0 = {d["id"]: d for d in st(gm)["draws"]}
ok(set(g0) == {a1, a2, a3, a4} and g0[a1]["color"] == "red" and g0[a1]["w"] == 8 and g0[a2]["vis"] == "gm" and 50 < g0[a3]["left"] <= 60 and g0[a4]["text"] == "Обрыв 30 фт.",
   "Мастер нарисовал линию, стрелку «только мне», круг «на минуту» и надпись")
ok(ids(pl) == {a1, a3, a4} and ids(tv) == {a1, a3, a4} and "vis" not in json.dumps(st(pl)["draws"]), "игроки и телевизор видят общие рисунки; «только Мастеру» им не уходит")
ok(draw(gm, "path", {"p": [[1, 1]]}).status_code == 400 and draw(gm, "text", {"x": 5, "y": 5}).status_code == 400 and draw(gm, "circle", {"x": 5, "y": 5, "r": 1}).status_code == 400
   and draw(gm, "blob", {}).status_code == 400, "точка вместо линии, надпись без текста, крошечный круг, неизвестный вид — не принимаются")
f1 = draw(gm, "text", {"x": 300, "y": 640}, text="Склеп", font="kurale").get_json()["id"]
f2 = draw(gm, "text", {"x": 500, "y": 640}, text="Без шрифта", font="../../app").get_json()["id"]
f0 = [{d["id"]: d.get("font") for d in st(c)["draws"]} for c in (gm, pl, tv)]
ok(all(g_[f1]["id"] == "kurale" and "fam-kurale.css" in g_[f1]["href"] and not g_[f2] for g_ in f0), "шрифт надписи видят Мастер, игроки и телевизор; неизвестный не запоминается")
for i in (f1, f2):
    P(gm, D, action="del", id=i)
x("UPDATE vtt_shapes SET props = json_set(props, '$.exp', ?) WHERE id = ?", (time.time() - 5, a3))
ok(a3 not in ids(gm) and a3 not in ids(pl), "рисунок «на минуту» по истечении срока исчезает у всех")

# ---------- игроки рисуют только по разрешению ----------
r = draw(pl, "path", {"p": [[10, 10], [60, 60]]})
ok(r.status_code == 403 and r.get_json()["code"] == "gm_only" and st(pl)["field"]["rules"]["draw"] is False, "по умолчанию игроки на поле не рисуют")
x("UPDATE campaigns SET vtt = ? WHERE id = ?", (json.dumps({"draw_players": True}), cid))
b1 = draw(pl, "path", {"p": [[10, 10], [60, 60]]}).get_json()["id"]
b2 = draw(pl, "arrow", {"a": [10, 200], "b": [90, 200]}, vis="self").get_json()["id"]
ok(st(pl)["field"]["rules"]["draw"] is True and b1 in ids(pl2) and b1 in ids(tv) and b2 in ids(pl) and b2 not in ids(pl2) and b2 not in ids(tv) and b2 in ids(gm),
   "Мастер разрешил: рисунок игрока «всем» видят все, «только мне» — он сам и Мастер")
ok(next(d for d in st(pl)["draws"] if d["id"] == b2).get("mine") is True and next(d for d in st(gm)["draws"] if d["id"] == b2)["who"] == "Торин", "свой рисунок помечен; Мастер видит, чей он")
ok(P(pl2, D, action="del", id=b1).status_code == 403 and P(pl, D, action="del", id=a1).status_code == 403 and P(pl2, D, action="del", id=b2).status_code == 409,
   "чужой рисунок игрок не стирает (а чужой «только мне» для него не существует)")
ok(J(pl, D, action="del", id=b1)["ok"] and J(gm, D, action="del", id=b2)["ok"] and not ({b1, b2} & ids(gm)), "свой — стирает; Мастер стирает любой")
draw(pl, "circle", {"x": 100, "y": 600, "r": 30}); draw(pl, "circle", {"x": 200, "y": 600, "r": 30})
ok(J(pl, D, action="clear", scope="all")["ok"] and ids(gm) == {a1, a2, a4}, "«Убрать мои рисунки» у игрока убирает только его рисунки")
ok(J(gm, f"/map/{mid}/undo")["ok"] and len(ids(gm)) == 5, "отмена поля возвращает стёртое")
ok(J(gm, D, action="clear", scope="all")["ok"] and ids(gm) == set(), "Мастер: «Убрать все рисунки»")
x("UPDATE campaigns SET players_act = 0 WHERE id = ?", (cid,))
ok(draw(pl, "path", {"p": [[10, 10], [60, 60]]}).get_json()["code"] == "frozen", "игроки не вносят данные — рисунков и меток от них нет")
x("UPDATE campaigns SET players_act = 1, vtt = '{}' WHERE id = ?", (cid,))
ok(P(tv, D, action="add", t="path", g=json.dumps({"p": [[1, 1], [50, 50]]})).status_code in (302, 403), "телевизор не рисует")

# ---------- метки ----------
uid = q("SELECT id FROM users WHERE username = 'gm'")[0]["id"]
for title, secret in (("Алтарь Тьмы", 0), ("Тайна склепа", 1)):
    x("INSERT INTO articles (title, title_key, category, content, is_secret, created_by, created_at, updated_by, updated_at) VALUES (?, ?, '', ?, ?, ?, '2026-01-01', ?, '2026-01-01')",
      (title, A.key_of(title), "Древний алтарь из чёрного камня. " * 5, secret, uid, uid))
p1 = J(gm, D, action="pin_add", x="300", y="300", title="Алтарь", note="Пахнет серой", icon="danger", article="Алтарь Тьмы")["id"]
p2 = J(gm, D, action="pin_add", x="500", y="300", title="Засада", vis="gm")["id"]
p3 = J(gm, D, action="pin_add", x="700", y="300", title="Склеп", article="Тайна склепа")["id"]
gp = {p["id"]: p for p in st(gm)["pins"]}
pp = {p["id"]: p for p in st(pl)["pins"]}
ok(set(gp) == {p1, p2, p3} and gp[p1]["href"] and "Древний алтарь" in gp[p1]["excerpt"] and gp[p2]["vis"] == "gm" and gp[p3]["href"], "Мастер поставил три метки: со статьёй, скрытую и с секретной статьёй")
ok(set(pp) == {p1, p3} and pp[p1]["href"] and pp[p1]["note"] == "Пахнет серой" and "href" not in pp[p3] and "Тайна склепа" not in text_of(state(pl, mid)) and "Засада" not in text_of(state(pl, mid)),
   "игрок: скрытой метки нет; ссылка на обычную статью есть, секретная статья не раскрывается")
ok(set(p["id"] for p in st(tv)["pins"]) == {p1, p3}, "телевизор показывает общие метки")
ok(P(gm, D, action="pin_add", x="100", y="100", title="Х", article="Нет такой статьи").status_code == 400 and P(gm, D, action="pin_add", x="100", y="100", title="").status_code == 400
   and P(gm, D, action="pin_add", x="-50", y="100", title="Мимо").status_code == 400, "метка с несуществующей статьёй, без названия или вне поля не ставится")
q1 = J(pl, D, action="pin_add", x="200", y="700", title="Тут следы", vis="self")["id"]
q2 = J(pl, D, action="pin_add", x="260", y="700", title="Идём сюда")["id"]
ok(q1 in ids(pl, "pins") and q1 not in ids(pl2, "pins") and q1 in ids(gm, "pins") and q2 in ids(pl2, "pins") and q1 not in ids(tv, "pins"), "своя метка игрока: «только мне» видят он и Мастер, «всем» — все")
ok(P(pl, D, action="pin_add", x="300", y="700", title="Секрет", article="Тайна склепа").status_code == 400, "на секретную статью игрок сослаться не может")
ok(P(pl, D, action="pin_edit", id=p1, title="Моё").status_code == 403 and P(pl2, D, action="del", id=q2).status_code == 403, "чужие метки игрок не правит и не убирает")
ok(J(pl, D, action="pin_edit", id=q2, title="Идём туда", x="280", y="720")["ok"] and next(p for p in st(pl2)["pins"] if p["id"] == q2)["title"] == "Идём туда", "свою — правит и двигает")
ok(J(gm, D, action="del", id=q1)["ok"] and q1 not in ids(pl, "pins"), "Мастер убирает любую метку")
hid_ = gm.post(f"/campaign/{cid}/handouts", data={"csrf_token": gm.t, "title": "Письмо на столе", "kind": "text", "body": "Дорогой друг…"})
h = q("SELECT id FROM handouts WHERE campaign_id = ? ORDER BY id DESC LIMIT 1", (cid,))
if h:
    ok(J(gm, D, action="pin_edit", id=p1, handout=str(h[0]["id"]))["ok"] and next(p for p in st(gm)["pins"] if p["id"] == p1)["handout"]["title"] == "Письмо на столе"
       and "handout" not in next(p for p in st(pl)["pins"] if p["id"] == p1) and st(gm)["mats"][0]["title"] == "Письмо на столе", "к метке привязан материал: Мастеру — ссылка «показать», игроку про материал — ничего")
J(gm, f"/map/{mid}/fog", action="mode", mode="manual")
ok(p1 not in ids(pl, "pins") and q2 in ids(pl, "pins") and p1 in ids(gm, "pins"), "метка Мастера под туманом игрокам не уходит; свою метку игрок видит всегда")
print("ALL OK")
