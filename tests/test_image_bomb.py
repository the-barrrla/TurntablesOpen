"""FZ-17: картинка-«бомба». Размер файла сайт ограничивал, а холст — нет: одноцветный PNG 13 370 × 13 370 весит 38 КБ,
а при разборе занимал до 2 ГБ памяти сервера на несколько секунд. Теперь холст проверяется по заголовку файла, до разбора:
картинка вещи, портрет героя, портрет черновика и фото статьи отвечают отказом сразу. JPEG разбирается уменьшенным."""
import io
import os
import time

from common import A, client, ok, q, x
import seed
from PIL import Image
from turntables import pic_safe as PS
seed.free_sheets()        # здесь проверяют другое: игрок правит своего героя сам

gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
uid = {r["username"]: r["id"] for r in q("SELECT id, username FROM users")}
hero = q("SELECT id FROM characters WHERE owner_id=?", (uid["pl"],))[0]["id"]
F = {"X-Requested-With": "fetch"}
Image.MAX_IMAGE_PIXELS = None        # сама проверка собирает большие холсты: предупреждения Pillow о них не нужны


def pic(w, h, fmt="PNG", mode="P"):
    b = io.BytesIO()
    Image.new(mode, (w, h)).save(b, fmt)
    return b.getvalue()


def files(folder):
    return sorted(os.listdir(folder)) if os.path.isdir(folder) else []


def flashes(c):
    with c.session_transaction() as s:
        return [m for _c, m in s.pop("_flashes", [])]


# ---------- сам файл из находки: 37,7 КБ, 178,8 млн точек
bomb = pic(13370, 13370)
ok(len(bomb) < 60_000, f"файл-«бомба» маленький: {len(bomb) / 1024:.1f} КБ")
big = pic(7000, 7000)                 # 49 млн точек — тоже больше допустимого
TEXT = "слишком большая: 13 370 × 13 370 точек. Подойдёт до 40 млн точек — уменьшите её."

# ---------- 1. картинка вещи (её шлёт игрок)
was = files(A.media_dir)
for name, data, words in (("big.png", big, "«big.png» слишком большая: 7 000 × 7 000 точек."), ("bomb.png", bomb, "«bomb.png» " + TEXT)):
    t = time.time()
    with pl.post("/item-pic", data={"csrf_token": pl.t, "file": (io.BytesIO(data), name)}, headers=F, content_type="multipart/form-data") as r:
        code, j = r.status_code, r.get_json(silent=True) or {}
    took = time.time() - t
    ok(code == 400 and words in j.get("error", ""), f"картинка вещи {name}: отказ с размерами — {code} {j.get('error')}")
    ok(took < 1.5, f"картинка вещи {name}: отказ сразу, без разбора — {took:.2f} с")
ok(files(A.media_dir) == was and not q("SELECT 1 FROM item_pics"), "файлов и записей от отказанных картинок не осталось")

# ---------- 2. портрет героя и портрет черновика
old = q("SELECT portrait FROM characters WHERE id = ?", (hero,))[0]["portrait"]
t = time.time()
with pl.post(f"/character/{hero}/portrait", data={"csrf_token": pl.t, "portrait": (io.BytesIO(bomb), "bomb.png")}, content_type="multipart/form-data") as r:
    code = r.status_code
took, said = time.time() - t, flashes(pl)
ok(code == 302 and any("Картинка " + TEXT in m for m in said), f"портрет героя: отказ с размерами — {code} {said}")
ok(took < 1.5 and q("SELECT portrait FROM characters WHERE id = ?", (hero,))[0]["portrait"] == old, f"портрет героя: сразу и без следа — {took:.2f} с")
t = time.time()
with pl.post("/character/draft/portrait", data={"csrf_token": pl.t, "portrait": (io.BytesIO(bomb), "bomb.png")}, content_type="multipart/form-data") as r:
    code = r.status_code
took = time.time() - t
ok(code == 413 and took < 1.5 and not os.path.isfile(A.draft_portrait_path(uid["pl"])), f"портрет черновика: отказ сразу, файл не сохранён — {code}, {took:.2f} с")

# ---------- 3. фото статьи и картинка расы (их шлёт Мастер): тот же отказ
with gm.post("/media/upload", data={"csrf_token": gm.t, "target": "ref:spells:fireball", "file": (io.BytesIO(bomb), "bomb.png")}, headers=F, content_type="multipart/form-data") as r:
    code, j = r.status_code, r.get_json(silent=True) or {}
ok("«bomb.png» " + TEXT in (j.get("error") or j.get("st") or ""), f"фото статьи: отказ с размерами — {code} {j.get('error') or j.get('st')}")
with gm.post("/admin/art", data={"csrf_token": gm.t, "kind": "races", "key": "dwarf", "action": "upload", "file": (io.BytesIO(bomb), "bomb.png")}, headers=F, content_type="multipart/form-data") as r:
    code, j = r.status_code, r.get_json(silent=True) or {}
ok(code == 400 and "Картинка " + TEXT == j.get("error"), f"картинка расы: отказ с размерами — {code} {j.get('error')}")

# ---------- 4. обычные картинки проходят как прежде
with pl.post("/item-pic", data={"csrf_token": pl.t, "file": (io.BytesIO(pic(1200, 800, "PNG", "RGB")), "sword.png")}, headers=F, content_type="multipart/form-data") as r:
    code, j = r.status_code, r.get_json(silent=True) or {}
ok(code == 200 and j.get("ok") and j.get("v"), f"обычная картинка вещи сохраняется: {code} {j}")
with Image.open(os.path.join(A.media_dir, j["v"] + ".f.webp")) as im:
    ok(im.size == (1200, 800), f"её размер прежний: {im.size}")
with pl.post(f"/character/{hero}/portrait", data={"csrf_token": pl.t, "portrait": (io.BytesIO(pic(3000, 2400, "PNG", "RGB")), "me.png")}, content_type="multipart/form-data") as r:
    code = r.status_code
name = q("SELECT portrait FROM characters WHERE id = ?", (hero,))[0]["portrait"]
ok(code == 302 and name and name != old and "Портрет обновлён." in flashes(pl), "обычный портрет сохраняется")
with Image.open(os.path.join(A.PORTRAIT_DIR, name)) as im:
    ok(max(im.size) == A.PORTRAIT_MAX_SIDE, f"портрет ужат до {A.PORTRAIT_MAX_SIDE}: {im.size}")

# ---------- 5. JPEG: большой снимок с камеры проходит и разбирается уже уменьшенным
photo = pic(9000, 6000, "JPEG", "RGB")          # 54 млн точек: PNG такого размера — отказ, снимок — нет
im = PS.open_image(io.BytesIO(photo), (1600, 1600))
ok(im.size == (4500, 3000), f"JPEG разбирается уменьшенным, с запасом вдвое к нужным 1600: {im.size}")
im.load()
with pl.post("/item-pic", data={"csrf_token": pl.t, "file": (io.BytesIO(photo), "photo.jpg")}, headers=F, content_type="multipart/form-data") as r:
    code, j = r.status_code, r.get_json(silent=True) or {}
ok(code == 200 and j.get("ok"), f"снимок 9 000 × 6 000 сохраняется: {code} {j}")
with Image.open(os.path.join(A.media_dir, j["v"] + ".f.webp")) as im:
    ok(im.size == (1600, 1067), f"снимок ужат до 1600 по длинной стороне: {im.size}")
try:
    PS.open_image(io.BytesIO(pic(11000, 10100, "JPEG", "L")))
    ok(False, "JPEG больше 110 млн точек должен быть отклонён")
except PS.TooBig as e:
    ok(str(e) == "Картинка слишком большая: 11 000 × 10 100 точек. Подойдёт до 110 млн точек — уменьшите её.", f"JPEG больше 110 млн точек — отказ: {e}")
try:
    PS.open_image(io.BytesIO(b"not a picture"))
    ok(False, "не картинка должна давать ошибку")
except PS.TooBig:
    ok(False, "не картинка — это не «слишком большая»")
except Exception:
    ok(True, "не картинка — обычная ошибка чтения, как раньше")
print("ALL OK")
