"""Загрузка PSD, TIFF, BMP и AVIF картой или полем (turntables/pic_import.py) и названия из SVG надписями (POST labels).
Запуск: python tests/test_pic_import.py"""
import io
import json
import struct

from vtt_util import *
import numpy as np
import psd_make
import seed
from PIL import Image
from turntables import pic_import, psd_text

gm, player, cid = client("gm", admin=True, create=False), client("pl", create=False), seed.cid
W, H = 60, 40


def psd(planes, mode=3, bits=8, merged=1):
    """Файл Фотошопа: заголовок, раздел 1057 (есть ли сведённая картинка) и сама картинка без сжатия."""
    body = struct.pack(">IB", 1, merged) + b"\0" * 11
    res = b"8BIM" + struct.pack(">H", 1057) + b"\0\0" + struct.pack(">I", len(body)) + body
    return (b"8BPS" + struct.pack(">H6xHIIHH", 1, len(planes), H, W, bits, mode) + struct.pack(">I", 0) + struct.pack(">I", len(res)) + res
            + struct.pack(">I", 0) + struct.pack(">H", 0) + b"".join(planes))


def flat(*v):
    return [bytes([x]) * (W * H) for x in v]


def saved(im, fmt, **o):
    b = io.BytesIO()
    im.save(b, fmt, **o)
    return b.getvalue()


def up(data, name, url=None, **f):
    r = gm.post(url or f"/campaign/{cid}/map/upload", data={"csrf_token": gm.t, "title": f.pop("title", name), "file": (io.BytesIO(data), name), **f}, content_type="multipart/form-data",
                headers={"X-Requested-With": "fetch"} if url else {})
    r.close()
    return r


def last(kind="world"):
    return q("SELECT * FROM campaign_maps WHERE kind = ? ORDER BY id DESC LIMIT 1", (kind,))[0]


def look(m):
    r = gm.get(f"/map/{m['id']}/file")
    data = r.data
    r.close()
    return Image.open(io.BytesIO(data))


print("— картой —")
for name, data, want in [
    ("Остров.psd", psd(flat(200, 60, 30)), (200, 60, 30)),
    ("Серый.psd", psd(flat(120), mode=1), (120, 120, 120)),
    ("Скан.tif", saved(Image.new("RGB", (W, H), (20, 140, 60)), "TIFF"), (20, 140, 60)),
    ("Старая.bmp", saved(Image.new("RGB", (W, H), (10, 20, 200)), "BMP"), (10, 20, 200)),
    ("Новая.avif", saved(Image.new("RGB", (W, H), (90, 90, 200)), "AVIF", quality=95), (90, 90, 200)),
    ("Глубокая.tiff", saved(Image.new("I;16", (W, H), 40000), "TIFF"), (156, 156, 156)),
]:
    up(data, name)
    m = last()
    im = look(m)
    px = im.convert("RGB").getpixel((30, 20))
    ok(m["title"] == name and m["file"].endswith(".webp") and (m["w"], m["h"]) == (W, H) and im.format == "WEBP" and max(abs(a - b) for a, b in zip(px, want)) < 8, f"{name}: картинка на месте, цвет верный {px}")
up(psd(flat(0, 255, 255, 255), mode=4), "Печатная.psd")
px = look(last()).convert("RGB").getpixel((5, 5))
ok(px[0] < 60 or px != (0, 255, 255), f"печатные краски переведены в экранные {px}")
up(psd([*flat(200, 60, 30), bytes([255, 0] * (W * H // 2))]), "Прозрачная.psd")
ok(look(last()).mode == "RGBA", "прозрачность остаётся")
up(psd(flat(200, 60, 30, 0)), "Выделение.psd")
ok(look(last()).convert("RGB").getpixel((5, 5))[0] > 190 and look(last()).mode == "RGB", "сохранённое выделение картинку не прячет")
big = up(saved(Image.new("RGB", (9000, 300), (9, 9, 9)), "TIFF", compression="tiff_lzw"), "Длинная.tif")
ok(last()["w"] == 8192, "длинная сторона не больше 8192")

print("— что не подходит —")
n = q("SELECT COUNT(*) AS n FROM campaign_maps")[0]["n"]


def why(data, name):
    up(data, name)
    return gm.get(f"/campaign/{cid}/map").get_data(as_text=True)


ok("Максимизировать совместимость" in why(psd(flat(255, 255, 255), merged=0), "Слои.psd"), "PSD из одних слоёв: сказано, как сохранить")
ok("16 или 32 бита" in why(psd([b"\0\0" * (W * H)] * 3, bits=16), "Шестнадцать.psd"), "16 бит на канал: сказано, что сделать")
ok("PSB" in why(b"8BPS\x00\x02" + b"\0" * 40, "Большой.psd"), "PSB узнан")
ok("Не получилось прочитать" in why(b"8BPS\x00\x01" + b"\0" * 16 + b"\x00\x08\x00\x03", "Битый.psd"), "битый файл не роняет сайт")
ok("Обновите страницу" in why(b"<svg/>", "Карта.svg"), "SVG без браузера не принимается")
ok("Выберите картинку" in why(b"x", "Карта.exe"), "посторонний файл не принимается")
ok(q("SELECT COUNT(*) AS n FROM campaign_maps")[0]["n"] == n, "лишних карт не появилось")

print("— полем и обводкой —")
F = f"/campaign/{cid}/vtt"
url = next(r.rule for r in A.app.url_map.iter_rules() if r.endpoint == "vtt_fields").replace("<int:cid>", str(cid))
r = up(psd(flat(200, 60, 30)), "Склеп.psd", url=url, mode="image", title="")
ok(r.get_json()["ok"] and last("field")["title"] == "Склеп" and last("field")["file"].endswith(".webp"), "PSD становится полем боя, название — из файла")
r = up(psd(flat(1, 1, 1), merged=0), "Слои.psd", url=url, mode="image")
ok(not r.get_json()["ok"] and "совместимость" in r.get_json()["error"], "ошибка остаётся в окне")
r = gm.post("/maps/convert", data={"csrf_token": gm.t, "file": (io.BytesIO(psd(flat(200, 60, 30))), "к.psd")}, content_type="multipart/form-data")
ok(r.mimetype == "image/webp" and Image.open(io.BytesIO(r.data)).size == (W, H), "для обводки приходит готовая картинка")
r = player.post("/maps/convert", data={"csrf_token": player.t, "file": (io.BytesIO(b"x"), "к.psd")}, content_type="multipart/form-data")
ok(r.status_code in (302, 403), "игроку это недоступно")

print("— названия из PSD —")
data, bare = psd_make.world()
send = lambda c, **f: c.post("/maps/convert", data={"csrf_token": c.t, "file": (io.BytesIO(data), "Мир.psd"), **f}, content_type="multipart/form-data")
r = send(gm, text="1")
n = struct.unpack(">I", r.data[:4])[0]
d = json.loads(r.data[4:4 + n])
full, clean = (Image.open(io.BytesIO(x)).convert("RGB") for x in (r.data[4 + n:4 + n + d["full"]], r.data[4 + n + d["full"]:]))
L = {x["t"]: x for x in d["rows"]}
near = lambda x, y, dx=.006, dy=.012: abs(x[0] - y[0]) < dx and abs(x[1] - y[1]) < dy
ok(set(L) == {"Железные горы", "Северный край", "Залив Туманов", "Остров Ветров", "ПОРТ", "Великая степь", "кочевых народов"}, f"тексты верные: абзац по строкам, прописные из настроек слоя, спрятанное и под маской не взято {sorted(L)}")
a = L["Железные горы"]
ok(near((a["x"], a["y"]), (.219, (150 - 13.6) / 800)) and abs(a["s"] - 40 / 1.2) < .5 and a["a"] == 0 and a["b"] == 0 and a["c"] == "#2b1b0c" and a["h"] == "" and a["fam"] == "ArialMT", "место, размер, цвет и шрифт — как в файле")
a = L["Северный край"]
ok(abs(a["a"] + 15) < .5 and abs(a["s"] - 32.5) < .5 and a["c"] == "#96281e" and a["h"] == "#fff4d8" and 12 < a["hw"] < 19, "наклон, растянутая рамка и обводка")
a = L["Залив Туманов"]
ok(55 < a["b"] < 80 and abs(a["a"]) < 2 and a["i"] == 1, f"дуга осталась дугой: {a['b']:.0f}°")
ok(L["Остров Ветров"]["h"] == "#000000" and 5 < L["Остров Ветров"]["hw"] < 10, "вместо тени — тонкая обводка")
ok(L["Остров Ветров"]["o"] == 78 and L["Остров Ветров"]["w"] == 1 and L["Великая степь"]["y"] < L["кочевых народов"]["y"], "прозрачность папки, жирный шрифт, порядок строк")
want, got = (np.asarray(im).astype(int) for im in (Image.open(io.BytesIO(pic_import.webp(bare))).convert("RGB"), clean))      # сжатие WebP у обеих одно
diff = np.abs(want - got).max(2)
ok(clean.size == bare.size == full.size and diff.mean() < 1 and (diff > 40).mean() < .0002, f"под буквами — то, что было под ними в слоях: разница {diff.mean():.1f}, резких точек {(diff > 40).mean():.5f}")
ok((np.abs(np.asarray(full).astype(int) - want).max(2) > 40).mean() > .01, "на другой картинке тексты остались")
ok(send(gm).mimetype == "image/webp", "под обводку PSD приходит обычной картинкой")
r = gm.post("/maps/convert", data={"csrf_token": gm.t, "text": "1", "file": (io.BytesIO(psd(flat(200, 60, 30))), "к.psd")}, content_type="multipart/form-data")
ok(r.mimetype == "image/webp", "без текста — сразу картинка")
real = psd_text.take
psd_text.take = lambda *a: 1 / 0
ok(send(gm, text="1").mimetype == "image/webp", "слои не разобрались — карта всё равно открывается картинкой")
psd_text.take = real

print("— названия из SVG —")
png = saved(Image.new("RGB", (W, H), (240, 230, 200)), "PNG")
rows = [{"t": "Северные горы", "x": .4, "y": .3, "s": 30, "a": -12, "b": 25, "c": "#112233", "h": "", "f": "kurale", "sp": 14}, {"t": "  ", "x": .1, "y": .1}, {"t": "Порт", "x": 5, "y": -1, "f": "нет такого"}]
up(png, "Из файла.png", labels=json.dumps(rows))
got = gm.get(f"/map/{last()['id']}/data").get_json()["labels"]["rows"]
ok([x["t"] for x in got] == ["Северные горы", "Порт"] and got[0]["f"] == "kurale" and got[0]["b"] == 25 and got[0]["h"] == "" and got[1]["x"] == 1 and got[1]["f"] == "alegreya", "названия легли надписями, пустые и неверные значения отброшены")
up(png, "Без названий.png", labels="{битый")
ok(gm.get(f"/map/{last()['id']}/data").get_json()["labels"]["rows"] == [], "испорченный список карте не мешает")
print("ALL OK")
