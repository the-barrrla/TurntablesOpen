"""Поле, фаза 13: защита картинки плитками — под туманом игрок и телевизор не получают картинку целиком, а только плитки,
попадающие в открытое им (ручной туман и «по зрению»); Мастер получает всё; без тумана — как раньше; картинка для
приложения игрока с закрашенными закрытыми плитками."""
import io

from PIL import Image

from vtt_util import *
import seed  # noqa: F401

gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
mid = new_field(gm, cid, "Катакомбы", w=2048, h=1536, name="Катакомбы 32x24.png", publish=True)       # клетка 64 px
(hero,) = add(gm, mid, [["pc", torin]], x=96, y=96)
tv = tv_client(gm)
P(gm, f"/map/{mid}/tv", action="show")
F = f"/map/{mid}/fog"


def fld(c):
    return state(c, mid).get_json()["field"]


def tile(c, tx, ty):
    return c.get(f"/map/{mid}/tile/0/{tx}/{ty}.webp")


# ---------- без тумана — как раньше ----------
f0 = fld(pl)
ok("tiles" not in f0 and f0["src"]["full"] and pl.get(f"/map/{mid}/file").status_code == 200 and pl.get(f0["src"]["full"]).status_code == 200, "без тумана игрок получает картинку целиком, плиток нет")
r = tile(gm, 0, 0)
im = Image.open(io.BytesIO(r.data))
ok(r.status_code == 200 and r.mimetype == "image/webp" and im.size == (512, 512) and tile(pl, 3, 2).status_code == 200, "плитки существуют и без тумана (512 × 512), отдаются всем")
ok(tile(gm, 4, 0).status_code == 404 and tile(gm, 0, 3).status_code == 404 and gm.get(f"/map/{mid}/tile/1/0/0.webp").status_code == 404, "плиток за краем картинки и других масштабов нет")

# ---------- ручной туман: всё закрыто ----------
J(gm, F, action="mode", mode="manual")
J(gm, F, action="instant", on="1")
fp, ft, fg = fld(pl), fld(tv), fld(gm)
ok(fp["tiles"]["open"] == [] and (fp["tiles"]["cols"], fp["tiles"]["rows"], fp["tiles"]["size"]) == (4, 3, 512) and fp["src"] == {"full": "", "s2048": "", "s4096": "", "thumb": ""},
   "под туманом игроку — плитки вместо адресов картинки; пока ничего не открыто, открытых плиток нет")
ok(ft["tiles"]["open"] == [] and "tiles" not in fg and fg["src"]["full"], "телевизору — то же; Мастеру — картинка целиком")
ok(pl.get(f"/map/{mid}/file").status_code == 404 and pl.get(f"/map/{mid}/file?v=screen2048").status_code == 404 and tv.get(f"/map/{mid}/file").status_code in (403, 404) and gm.get(f"/map/{mid}/file").status_code == 200,
   "картинку целиком под туманом игрок и телевизор не получают")
ok(all(tile(pl, x_, y_).status_code == 403 for x_ in range(4) for y_ in range(3)) and tile(tv, 0, 0).status_code == 403 and tile(gm, 3, 2).status_code == 200, "все плитки закрыты игроку и телевизору, Мастеру — открыты")
ok("screen2048" not in text_of(state(pl, mid)) and "/file" not in text_of(state(pl, mid)), "в состоянии игрока нет адресов картинки")

# ---------- Мастер открыл угол ----------
J(gm, F, action="op", op="show", shape=json.dumps({"t": "rect", "x": 0, "y": 0, "w": 600, "h": 300}))
opened = fld(pl)["tiles"]["open"]
ok(opened == [0, 1] and fld(tv)["tiles"]["open"] == [0, 1], f"открыт прямоугольник 600 × 300 — открыты две плитки верхнего ряда: {opened}")
ok(tile(pl, 0, 0).status_code == 200 and tile(pl, 1, 0).status_code == 200 and tile(tv, 1, 0).status_code == 200 and tile(pl, 2, 0).status_code == 403 and tile(pl, 0, 1).status_code == 403,
   "открытые плитки отдаются игроку и телевизору, соседние закрытые — нет")
J(gm, F, action="op", op="show", shape=json.dumps({"t": "rect", "x": 1100, "y": 1100, "w": 200, "h": 200}))
ok(fld(pl)["tiles"]["open"] == [0, 1, 10] and tile(pl, 2, 2).status_code == 200, "ещё одно открытие — ещё одна плитка")
J(gm, F, action="op", op="hide", shape=json.dumps({"t": "rect", "x": 1000, "y": 1000, "w": 500, "h": 500}))
ok(fld(pl)["tiles"]["open"] == [0, 1] and tile(pl, 2, 2).status_code == 403, "Мастер закрыл обратно — новые зрители плитку не получат")

# ---------- картинка для приложения ----------
r = pl.get(f"/api/player/fields/{mid}/image.jpg")
im = Image.open(io.BytesIO(r.data)).convert("RGB")
a_, b_ = im.getpixel((100, 100)), im.getpixel((im.width - 50, im.height - 50))
info = pl.get(f"/api/player/campaigns/{cid}/field").get_json()["field"]
ok(r.status_code == 200 and im.size == (2048, 1536) and a_[1] > 50 and max(b_) < 20 and info["masked"] is True and info["image"].endswith("/image.jpg"),
   f"приложению — одна картинка: открытая часть как есть {a_}, закрытые плитки закрашены {b_}")

# ---------- туман «по зрению» ----------
J(gm, F, action="mode", mode="vision")
op = fld(pl)["tiles"]["open"]
ok(len(op) == 12 and tile(pl, 3, 2).status_code == 200, "по зрению, без стен и при ярком свете герой видит всё поле — открыты все плитки")
J(gm, f"/map/{mid}/wall", action="add", segs=json.dumps([[640, 0, 640, 1536]]), kind="wall")
J(gm, f"/map/{mid}/light", action="reset_explored")
op = fld(pl)["tiles"]["open"]
ok(set(op) == {0, 1, 4, 5, 8, 9} and tile(pl, 3, 0).status_code == 403 and tile(pl, 0, 2).status_code == 200, f"стена поперёк поля: открыты только плитки по эту сторону (стена идёт через второй столбец): {op}")

# ---------- туман сняли ----------
J(gm, F, action="mode", mode="none")
ok("tiles" not in fld(pl) and pl.get(f"/map/{mid}/file").status_code == 200 and pl.get(f"/api/player/campaigns/{cid}/field").get_json()["field"]["masked"] is False, "без тумана картинка снова целиком")
print("ALL OK")
