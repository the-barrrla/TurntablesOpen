"""Фото к статьям справочника и вики (turntables/media.py): альбом, «Видно игрокам», фишка существа на поле,
никаких заглушек у статей без фото, правка — только у Мастера, скрытое не утекает игрокам и на телевизор."""
import os
import re
from urllib.parse import quote

from vtt_util import *
import seed  # noqa: F401

gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
MEDIA = os.path.join(A.DATA_DIR, "media")


def up(c, target, *imgs, **kw):
    files = [(png(*i) if isinstance(i, tuple) else i, f"p{n}.png") for n, i in enumerate(imgs)]
    return c.post("/media/upload", data=dict(csrf_token=c.t, target=target, file=files, **kw), content_type="multipart/form-data", headers=FETCH)


def edit(c, mid, action, **kw):
    return P(c, f"/media/{mid}", action=action, **kw)


def ids(target):
    return [r["id"] for r in q("SELECT id FROM media WHERE target = ? ORDER BY pos, id", (target,))]


def base(mid):
    return q("SELECT base FROM media WHERE id = ?", (mid,))[0]["base"]


def get(c, url):
    r = c.get(url)
    r.close()
    return r.status_code


# ---------- без фото — ничего ----------
H = pl.get("/ref/spells/fireball?frag=1").get_data(as_text=True)
ok("md-box" not in H and "md-main" not in H and "data-md-add" not in H, "у игрока карточка без фото — без рамки, заглушки и кнопки")
G = gm.get("/ref/spells/fireball?frag=1").get_data(as_text=True)
ok("data-md-add" in G and "md-float" in G and "md-main" not in G and G.index("data-md-add") < G.index("ref-title"),
   "у Мастера на месте фото — рамка «+», справа сверху, над текстом карточки")
ok(">Фото</button>" not in G, "отдельной кнопки «Фото» в ряду инструментов нет")
ok("media.css" in pl.get("/ref/spells").get_data(as_text=True) and "media.js" in pl.get("/ref/spells").get_data(as_text=True), "стили и скрипт подключены")

# ---------- загрузка ----------
ok(up(pl, "ref:spells:fireball", (300, 200)).status_code in (302, 403), "игрок фото не загружает")
ok(up(gm, "ref:spells:nope", (300, 200)).status_code == 404 and up(gm, "zzz:1", (300, 200)).status_code == 404, "нет статьи — 404")
r = up(gm, "ref:spells:fireball", io.BytesIO(b"not an image"))
ok(r.status_code == 400 and "не картинка" in r.get_json()["error"], "не картинка — понятная ошибка")
r = up(gm, "ref:spells:fireball", (1200, 800, (200, 60, 30)), (600, 900, (30, 60, 200)), (400, 400))
j = r.get_json()
ok(r.status_code == 200 and j["ok"] and j["n"] == 3 and "Добавлено фото: 3" in j["st"], "три фото за раз")
ok("md-album" in j["gallery"] and "<b>1</b>/3" in j["gallery"] and j["manage"].count('data-md-id="') == 3 and "data-md-add" not in j["gallery"],
   "ответ: альбом с «1/3» вместо рамки «+» и список в окне")
a1, a2, a3 = ids("ref:spells:fireball")
b1 = base(a1)
ok(all(os.path.isfile(os.path.join(MEDIA, f"{b1}.{e}.webp")) for e in "fvs"), "три размера файла: просмотр, статья, миниатюра")
from PIL import Image
with Image.open(os.path.join(MEDIA, f"{b1}.s.webp")) as im:
    ok(im.size == (256, 256), "миниатюра — квадрат 256")
with Image.open(os.path.join(MEDIA, f"{b1}.f.webp")) as im:
    ok(im.size == (1200, 800), "большое фото не растягивается")

# ---------- что видит игрок ----------
H = pl.get("/ref/spells/fireball?frag=1").get_data(as_text=True)
ok(H.count('class="md-slide') == 3 and "md-album" in H and "md-float" in H, "игрок видит главное фото справа сверху и альбом")
ok("data-md-open" not in H and "md-edit" not in H and "md-dlg" not in H, "у игрока нет правки")
ok(get(pl, f"/media/f/{b1}.v.webp") == 200, "файл открытого фото игроку отдаётся")
ok(get(pl, "/media/f/../app.py") == 404 and get(pl, "/media/f/mzzzzzzzzzz.v.webp") == 404, "чужие имена — 404")

# ---------- скрыть от игроков ----------
j = edit(gm, a2, "visible").get_json()
ok(j["ok"] and j["st"] == "Скрыто от игроков." and "md-flag" in j["gallery"], "скрыть — у Мастера на фото значок «скрыто»")
H = pl.get("/ref/spells/fireball?frag=1").get_data(as_text=True)
ok(H.count('class="md-slide') == 2 and base(a2) not in H, "скрытое фото игрок не видит, даже имени файла")
ok(get(pl, f"/media/f/{base(a2)}.f.webp") == 404 and get(gm, f"/media/f/{base(a2)}.f.webp") == 200, "файл скрытого — только Мастеру")
P(gm, "/tv/remote", action="page", page="ref", arg="spells/fireball")
T = gm.get("/tv/frame").get_json()["html"]
ok(base(a1) in T and base(a2) not in T and "data-md-open" not in T and "md-dlg" not in T and "data-md-add" not in T, "телевизор: только открытые фото, без правки")
R = gm.get("/ref/spells/fireball/print").get_data(as_text=True)
ok(base(a1) in R and base(a2) not in R and "media.css" in R and "data-md-open" not in R, "печать: только открытые фото, без правки")

# ---------- порядок, подпись, удаление ----------
j = edit(gm, a3, "main").get_json()
ok(ids("ref:spells:fireball")[0] == a3 and j["st"] == "Теперь это главное фото.", "«Сделать главным» — фото встаёт первым")
edit(gm, a3, "down")
ok(ids("ref:spells:fireball")[:2] == [a1, a3], "↓ — на одно место позже")
j = edit(gm, a1, "caption", caption="  Шар   над  крепостью ").get_json()
ok(q("SELECT caption FROM media WHERE id = ?", (a1,))[0]["caption"] == "Шар над крепостью" and "Шар над крепостью" in j["gallery"], "подпись — без лишних пробелов, видна под фото")
ok(edit(gm, a1, "field").status_code == 400, "фишка на поле — только у существ")
ok(edit(pl, a1, "delete").status_code in (302, 403) and ids("ref:spells:fireball") == [a1, a3, a2], "игрок не удаляет")
b3 = base(a3)
j = edit(gm, a3, "delete").get_json()
ok(j["n"] == 2 and not os.path.exists(os.path.join(MEDIA, f"{b3}.v.webp")), "удаление стирает и файлы")

# ---------- снаряжение: раздел находится сам ----------
j = up(gm, "ref:equipment:wand-of-fireballs", (300, 300)).get_json()
ok(j["ok"] and q("SELECT target FROM media ORDER BY id DESC LIMIT 1")[0]["target"] == "ref:gear:wand-of-fireballs", "предмет: цель — его раздел справочника")
H = pl.get("/ref/gear/wand-of-fireballs?frag=1").get_data(as_text=True)
ok("md-main" in H and "md-album" not in H, "одно фото — без альбома")

# ---------- вики: тайная статья ----------
x("INSERT INTO articles (title, title_key, category, content, is_secret, created_at, updated_at) VALUES (?,?,?,?,?,?,?)",
  ("Крепость Кор", "крепость кор", "Места", "Старая крепость.", 1, A.now(), A.now()))
art = q("SELECT id FROM articles WHERE title = 'Крепость Кор'")[0]["id"]
W = gm.get("/wiki/" + quote("Крепость Кор")).get_data(as_text=True)
ok("data-md-add" in W and "ar-media" in W and "md-main" not in W, "вики без фото: у Мастера рамка «+» на месте фото")
j = up(gm, f"article:{art}", (800, 500), (500, 700)).get_json()
ba = base(ids(f"article:{art}")[0])
W = gm.get("/wiki/" + quote("Крепость Кор")).get_data(as_text=True)
ok("ar-media" in W and "md-main" in W and W.index("ar-body") < W.index("ar-media") < W.index("ar-side"), "вики: фото — колонкой справа, над оглавлением")
ok(get(pl, f"/media/f/{ba}.v.webp") == 404, "фото тайной статьи игроку не отдаётся")
x("UPDATE articles SET is_secret = 0 WHERE id = ?", (art,))
ok(get(pl, f"/media/f/{ba}.v.webp") == 200, "статья открыта — фото видно")
W = gm.get("/wiki/" + quote("Крепость Кор"), query_string={"as": "player"}).get_data(as_text=True)
ok("md-main" in W and "md-dlg" not in W and "md-edit" not in W, "«Как видят игроки» — фото без правки")

# ---------- существо: фишка на поле ----------
ok(up(gm, "bestiary:srd:nope", (300, 300)).status_code == 404, "неизвестное существо — 404")
j = up(gm, "bestiary:srd:goblin", (400, 400, (10, 120, 40)), (400, 400, (120, 10, 40))).get_json()
g1, g2 = ids("bestiary:srd:goblin")
ok('data-md-act="field"' in j["manage"] and 'data-md-act="visible"' not in j["manage"], "у существа — «Фишка на поле», без «Видно игрокам»")
ok(edit(gm, g1, "visible").status_code == 400, "«видно игрокам» у существа не ставится")
ok(get(pl, f"/media/f/{base(g1)}.s.webp") == 404, "фото существа игроку не отдаётся, пока оно не фишка")
mid = new_field(gm, cid, "Пещера", publish=True)
t1, t2 = add(gm, mid, [["mon", "srd:goblin", 2]], x=245, y=245)
ok(not tokens(gm, mid)[t1].get("img"), "пока фото не на поле — у фишки буква")
j = edit(gm, g1, "field").get_json()
ok(j["st"] == "Теперь это фишка существа на поле." and "md-flag-field" in j["gallery"], "«Фишка на поле» — значок на фото")
tk = tokens(gm, mid)
ok(base(g1) in tk[t1]["img"] and base(g1) in tk[t2]["img"], "одно фото на поле — у всех гоблинов")
edit(gm, g2, "field")
tk = tokens(gm, mid)
ok({base(g1) in tk[t1]["img"] or base(g2) in tk[t1]["img"], base(g1) in tk[t2]["img"] or base(g2) in tk[t2]["img"]} == {True}
   and tk[t1]["img"] != tk[t2]["img"], "два фото на поле — фишки чередуют их")
pt = tokens(pl, mid)
ok(pt[t1]["img"] == tk[t1]["img"] and get(pl, pt[t1]["img"]) == 200, "игрок видит фишку-фото, файл ему отдаётся")
edit(gm, g1, "field")
edit(gm, g2, "field")
ok(not tokens(gm, mid)[t1].get("img"), "сняли — снова буква")
ok(get(pl, f"/media/f/{base(g1)}.s.webp") == 404, "и файл снова только Мастеру")
B = gm.get("/bestiary/m/srd:goblin").get_data(as_text=True)
ok("md-main" in B and B.index("md-box") < B.index("mon-quick"), "бестиарий: фото над быстрыми цифрами")
print("ALL OK")
