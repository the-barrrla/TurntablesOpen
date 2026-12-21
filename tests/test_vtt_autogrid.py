"""Поле: сетка по картинке (turntables/vtt_autogrid.py; загрузка поля и действия grid_find, grid_ok в turntables/vtt.py).

Картинки рисуются здесь же. С сеткой: пятнистый пол, бледные линии сетки с дробной клеткой и сдвигом, мебель и толстые
стены по линиям — сайт должен найти клетку так точно, чтобы на дальнем краю расхождение было меньше 2% клетки (приёмка
ТЗ 3.3). Без сетки: пол с досками, швы которых идут в одну сторону, и та же картинка, пережатая в JPEG, — сетки нет.
При загрузке найденная сетка ставится сама с пометкой «проверьте»; «Найти на картинке» в мастере ничего не пишет в базу;
«Верно» и сохранение сетки снимают пометку; название файла «25x17» главнее картинки; без библиотек поле всё равно
создаётся. Игроку нельзя."""
import io
import os
import random

import numpy as np
from PIL import Image, ImageDraw

from vtt_util import *
import seed  # noqa: F401
from turntables import vtt_autogrid as AG

gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]


def floor(w, h, seed_):
    rng = np.random.default_rng(seed_)
    import cv2
    f = cv2.GaussianBlur(rng.normal(0, 120, (h, w, 3)).astype(np.float32), (0, 0), 6) + 150
    return f + rng.normal(0, 6, (h, w, 3)).astype(np.float32)


def gridded(w, h, cell, ox, oy, seed_=3):
    """Пол с бледной сеткой (линии 1,5 px, сглаженные, на дробных местах), мебель и стены по линиям."""
    f = floor(w, h, seed_)
    ss = 3
    big = Image.new("L", (w * ss, h * ss), 0)
    d = ImageDraw.Draw(big)
    x = ox
    while x < w:
        d.line([(x * ss, 0), (x * ss, h * ss)], fill=255, width=4)
        x += cell
    y = oy
    while y < h:
        d.line([(0, y * ss), (w * ss, y * ss)], fill=255, width=4)
        y += cell
    f -= (np.asarray(big.resize((w, h), Image.BOX), np.float32) / 255)[..., None] * 14
    img = Image.fromarray(f.clip(0, 255).astype(np.uint8))
    d, rnd = ImageDraw.Draw(img), random.Random(seed_)
    for _ in range(int(w * h / cell / cell / 6)):
        x, y = rnd.uniform(0, w), rnd.uniform(0, h)
        d.rectangle([x, y, x + rnd.uniform(.3, 2) * cell, y + rnd.uniform(.3, 1.5) * cell], fill=tuple(rnd.randint(40, 200) for _ in range(3)),
                    outline=(20, 20, 20), width=2)
    for _ in range(int(w / cell)):
        x0, y0 = ox + rnd.randint(0, int(w / cell)) * cell, oy + rnd.randint(0, int(h / cell)) * cell
        end = (x0 + rnd.randint(2, 8) * cell, y0) if rnd.random() < .5 else (x0, y0 + rnd.randint(2, 8) * cell)
        d.line([(x0, y0), end], fill=(60, 60, 60), width=int(cell * .25))
    return img


def planks(w, h):
    f = floor(w, h, 5)
    for x in range(0, w, 23):
        f[:, x:x + 2] -= 25
    return Image.fromarray(f.clip(0, 255).astype(np.uint8))


def saved(img, fmt="PNG", **kw):
    buf = io.BytesIO()
    img.save(buf, fmt, **kw)
    buf.seek(0)
    return buf


def far_error(n, true_o, true_c, o, c):
    """На сколько найденная линия уходит от настоящей у краёв картинки, в долях клетки."""
    worst = 0
    for X in (0, n):
        t = true_o + round((X - true_o) / true_c) * true_c
        worst = max(worst, abs(o + round((t - o) / c) * c - t))
    return worst / true_c


def upload(img, name, fmt="PNG"):
    r = gm.post(f"/campaign/{cid}/fields", data={"csrf_token": gm.t, "file": (saved(img, fmt), name)}, content_type="multipart/form-data", headers=FETCH)
    j = r.get_json()
    assert r.status_code == 200 and j["ok"], r.get_data(as_text=True)[:300]
    return j["id"]


def row(mid):
    return q("SELECT * FROM campaign_maps WHERE id = ?", (mid,))[0]


# ---------- модуль ----------
W1, H1, C1, OX1, OY1 = 1700, 1150, 64.37, 20.5, 33.2
g1 = gridded(W1, H1, C1, OX1, OY1)
path = os.path.join(A.MAP_DIR, "_autogrid_test.png")
g1.save(path)
r = AG.detect(path)
ok(r is not None and r["py"] is None and abs(r["px"] - C1) < .1, f"сетка найдена: клетка {r and r['px']} (нарисована {C1})")
ok(r and far_error(W1, OX1, C1, r["ox"], r["px"]) < .02 and far_error(H1, OY1, C1, r["oy"], r["px"]) < .02,
   "линии лежат на нарисованных и у дальнего края карты — расхождение меньше 2% клетки")
g1.save(path[:-4] + ".jpg", quality=80)
r2 = AG.detect(path[:-4] + ".jpg")
ok(r2 is not None and abs(r2["px"] - C1) < .1, "и в пережатом JPEG")
planks(1500, 1000).save(path)
ok(AG.detect(path) is None, "доски пола (швы в одну сторону) — не сетка")
planks(1500, 1000).save(path[:-4] + ".jpg", quality=50)
ok(AG.detect(path[:-4] + ".jpg") is None, "квадраты сильного сжатия JPEG — не сетка")
Image.new("RGB", (900, 600), (60, 80, 60)).save(path)
ok(AG.detect(path) is None, "однотонная картинка — сетки нет")
for p in (path, path[:-4] + ".jpg"):
    os.remove(p)

# ---------- загрузка поля ----------
mid = upload(g1, "Склеп.png")
m, st = row(mid), json.loads(row(mid)["settings"])
ok(abs(m["grid_px"] - C1) < .1 and m["grid_px_y"] is None and abs(m["grid_ox"] - OX1) < 1.5 and abs(m["grid_oy"] - OY1) < 1.5,
   "при загрузке сетка с картинки ставится сама")
ok(st.get("grid_aligned") is True and st.get("grid_auto") is True, "поле не просит выравнивать, но помечено «сетка найдена по картинке»")
s = gm.get(f"/map/{mid}/state").get_json()
ok(s["field"]["grid_auto"] is True and s["field"]["aligned"] is True, "Мастер видит пометку «проверьте»")
P(gm, f"/map/{mid}/edit", action="publish", on="1")
ok("grid_auto" not in pl.get(f"/map/{mid}/state").get_json()["field"], "игроку пометка не уходит")

plain = upload(planks(1500, 1000), "Таверна.png")
st2 = json.loads(row(plain)["settings"])
ok(st2.get("grid_aligned") is False and "grid_auto" not in st2, "на картинке без сетки — как раньше: «сетка не выровнена»")

hint = upload(gridded(1600, 1088, 64, 0, 0), "Склеп 25x17.png")
st3 = json.loads(row(hint)["settings"])
ok(row(hint)["grid_px"] == 64 and "grid_auto" not in st3, "размер из названия файла главнее картинки")

# ---------- «Найти на картинке» в мастере выравнивания ----------
rev = row(plain)["rev"]
ok(P(pl, f"/map/{mid}/edit", action="grid_find").status_code == 403, "искать сетку может только Мастер")
r = P(gm, f"/map/{plain}/edit", action="grid_find")
ok(r.status_code == 409 and r.get_json()["code"] == "nogrid" and "не видно нарисованной сетки" in r.get_json()["error"], "нет сетки — так и сказано")
P(gm, f"/map/{plain}/edit", action="grid", px="80", ox="0", oy="0")
rev = row(plain)["rev"]
j = J(gm, f"/map/{mid}/edit", action="grid_find")
ok(j["ok"] and abs(j["grid"]["px"] - C1) < .1 and set(j["grid"]) == {"px", "py", "ox", "oy"}, "сетка найдена и отдана мастеру выравнивания")
rev_m = row(mid)["rev"]
J(gm, f"/map/{mid}/edit", action="grid_find")
ok(row(mid)["rev"] == rev_m and row(plain)["rev"] == rev, "поиск ничего не пишет в базу — сохраняет сам мастер")

# ---------- «Верно» и сохранение снимают пометку ----------
j = J(gm, f"/map/{mid}/edit", action="grid_ok")
ok(j["ok"] and j["data"]["field"]["grid_auto"] is False and "grid_auto" not in json.loads(row(mid)["settings"]), "«Верно» снимает пометку")
ok(abs(row(mid)["grid_px"] - C1) < .1, "сетка при этом не меняется")
mid2 = upload(g1, "Склеп-2.png")
ok(json.loads(row(mid2)["settings"]).get("grid_auto") is True, "второе поле снова с пометкой")
J(gm, f"/map/{mid2}/edit", action="grid", px=str(C1), ox=str(OX1), oy=str(OY1))
ok("grid_auto" not in json.loads(row(mid2)["settings"]), "сохранённая сетка — тоже проверена")
ok(P(pl, f"/map/{mid2}/edit", action="grid_ok").status_code == 403, "подтверждать сетку может только Мастер")

# ---------- без numpy и OpenCV ----------
orig = AG._np


def no_lib():
    raise ImportError("нет numpy")


AG._np = no_lib
try:
    nolib = upload(g1, "Склеп-3.png")
    st4 = json.loads(row(nolib)["settings"])
    ok(st4.get("grid_aligned") is False and "grid_auto" not in st4, "без библиотек поле создаётся, сетку Мастер выравнивает сам")
    r = P(gm, f"/map/{nolib}/edit", action="grid_find")
    ok(r.status_code == 409 and r.get_json()["code"] == "nolib" and "requirements.txt" in r.get_json()["error"], "кнопка поиска объясняет, чего не хватает")
finally:
    AG._np = orig

print("ALL OK")
