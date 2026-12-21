"""Поле: стены по картинке (turntables/vtt_autowalls.py, действия auto и auto_add в turntables/vtt_walls.py).

Картинка рисуется здесь же: дощатый пол с шумом, серые стены с тёмной обводкой, деревянная дверь в одной стене, пустой
проём в другой, стол. Касание стены → черновик: стены лежат на нарисованных, двери — в проёмах, стол не стена; база не
меняется. «Поставить» — одна запись отмены; повторный поиск уже стоящие стены не предлагает. Игроку нельзя."""
import io

import numpy as np
from PIL import Image, ImageDraw

from vtt_util import *
import seed  # noqa: F401

gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]

# ---------- картинка: 20×14 клеток по 70 px ----------
rng = np.random.default_rng(7)
W_, H_ = 1400, 980
floor = np.zeros((H_, W_, 3), np.float32) + (150, 118, 86)
floor += rng.normal(0, 9, (H_, W_, 1))
for y in range(0, H_, 35):                                  # доски
    floor[y:y + 2] -= 25
img = Image.fromarray(floor.clip(0, 255).astype(np.uint8))
d = ImageDraw.Draw(img)
WALLS = [(140, 140, 1260, 140), (1260, 140, 1260, 840), (140, 840, 1260, 840), (140, 140, 140, 840),
         (700, 140, 700, 420), (700, 490, 700, 840),                 # внутренняя стена с дверью 420–490
         (700, 490, 980, 490), (1050, 490, 1260, 490)]               # и стена с пустым проёмом 980–1050


def wall(x1, y1, x2, y2):
    a, b = (min(x1, x2), min(y1, y2)), (max(x1, x2), max(y1, y2))
    d.rectangle([a[0] - 10, a[1] - 10, b[0] + 10, b[1] + 10], fill=(28, 26, 24))          # обводка
    d.rectangle([a[0] - 7, a[1] - 7, b[0] + 7, b[1] + 7], fill=(112, 112, 118))          # камень


for s in WALLS:
    wall(*s)
d.rectangle([693, 420, 707, 490], fill=(110, 62, 24), outline=(40, 22, 8), width=2)     # деревянная дверь
d.rectangle([300, 300, 420, 360], fill=(70, 40, 20), outline=(20, 10, 5), width=3)      # стол
buf = io.BytesIO()
img.save(buf, "PNG")
buf.seek(0)
r = gm.post(f"/campaign/{cid}/fields", data={"csrf_token": gm.t, "title": "Дом", "file": (buf, "Дом 20x14.png")},
            content_type="multipart/form-data", headers=FETCH)
mid = r.get_json()["id"]
assert J(gm, f"/map/{mid}/fog", action="mode", mode="none")["ok"]
P(gm, f"/map/{mid}/edit", action="publish", on="1")
U = f"/map/{mid}/wall"
ok(q("SELECT grid_px FROM campaign_maps WHERE id = ?", (mid,))[0]["grid_px"] == 70, "клетка поля — 70 px (из имени файла)")


def segd(px, py, s):
    ax, ay, bx, by = s
    dx, dy = bx - ax, by - ay
    t = max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy or 1)))
    return ((px - ax - t * dx) ** 2 + (py - ay - t * dy) ** 2) ** .5


def pts(s, step=5):
    n = max(1, int(((s[2] - s[0]) ** 2 + (s[3] - s[1]) ** 2) ** .5 / step))
    return [(s[0] + (s[2] - s[0]) * i / n, s[1] + (s[3] - s[1]) * i / n) for i in range(n + 1)]


def covered(s, found, tol=9):
    p = pts(s)
    return sum(1 for x_, y_ in p if any(segd(x_, y_, f) < tol for f in found)) / len(p)


# ---------- черновик ----------
before = q("SELECT COUNT(*) n FROM vtt_walls WHERE map_id = ?", (mid,))[0]["n"]
rev = q("SELECT rev FROM campaign_maps WHERE id = ?", (mid,))[0]["rev"]
j = J(gm, U, action="auto", taps=json.dumps([[420, 141]]))
ok(j["ok"] and j["samples"] == 1 and j["taps"] == 1, "касание стены понято как образец")
found, doors = j["walls"], j["doors"]
cov = [round(covered(s, found + doors), 2) for s in WALLS]
ok(all(c >= .85 for c in cov), f"все нарисованные стены найдены (покрытие {cov})")
extra = [f for f in found if covered(f, [s for s in WALLS], 14) < .8]
ok(not extra, f"лишних стен нет — стол и доски пола не стены ({extra})")
ok(any(segd(700, 455, s) < 12 and segd(700, 430, s) < 12 and segd(700, 480, s) < 12 for s in doors), "деревянная дверь в стене — дверь")
ok(any(segd(1015, 490, s) < 12 for s in doors), "пустой проём в клетку — тоже дверь (Мастер уберёт, если это арка)")
ok(q("SELECT COUNT(*) n FROM vtt_walls WHERE map_id = ?", (mid,))[0]["n"] == before and q("SELECT rev FROM campaign_maps WHERE id = ?", (mid,))[0]["rev"] == rev,
   "поиск ничего не пишет в базу и не трогает ревизию поля")

j2 = J(gm, U, action="auto", taps=json.dumps([[560, 600]]))
ok(j2["ok"] is False and j2["code"] == "nowall", "касание пола, а не стены — понятный отказ")
ok(J(gm, U, action="auto", taps="[]")["ok"] is False and J(gm, U, action="auto", taps="мусор")["ok"] is False and
   J(gm, U, action="auto", taps=json.dumps([[-50, 10]]))["ok"] is False, "без касаний, с мусором и за краем картинки — отказ")
ok(P(pl, U, action="auto", taps=json.dumps([[420, 141]])).status_code == 403 and
   P(pl, U, action="auto_add", walls=json.dumps(found)).status_code == 403, "игроку поиск и постановка недоступны")

# ---------- «Поставить»: одна отмена ----------
j = J(gm, U, action="auto_add", walls=json.dumps(found), doors=json.dumps(doors))
ok(j["ok"] and len(j["ids"]) == len(found) + len(doors), "черновик поставлен целиком")
rows = q("SELECT * FROM vtt_walls WHERE map_id = ?", (mid,))
ok(all(r_["src"] == "auto" for r_ in rows) and sum(r_["kind"] == "door" for r_ in rows) == len(doors) and
   all(r_["door"] == "closed" for r_ in rows if r_["kind"] == "door") and all(r_["flags"] == 15 for r_ in rows if r_["kind"] == "wall"),
   "стены — обычные (все галочки), двери закрыты, помечены «по картинке»")
again = J(gm, U, action="auto", taps=json.dumps([[420, 141]]))
ok(again["ok"] and not again["walls"] and not again["doors"], "повторный поиск уже стоящие стены не предлагает")
ok(J(gm, U, action="auto_add", walls="[]", doors="[]")["ok"] is False and J(gm, U, action="auto_add", walls=json.dumps([[1, 1, 1.5, 1]]))["ok"] is False,
   "пустой или негодный черновик не ставится")
u = J(gm, f"/map/{mid}/undo")
ok(u["ok"] and q("SELECT COUNT(*) n FROM vtt_walls WHERE map_id = ?", (mid,))[0]["n"] == 0, "одна отмена убирает все поставленные стены")

print("ALL OK")
