"""Свои шрифты для карт: какие файлы принимаются, имя и начертания, семейство из нескольких файлов, доступ игрока и телевизора,
удаление, надписи удалённым шрифтом, резервная копия. Запуск: python tests/test_own_fonts.py"""
import io
import json
import os
import struct
import zipfile
import zlib

from vtt_util import *
import seed

from turntables import own_fonts as OF

cid = seed.cid
gm, pl = client("gm", admin=True, create=False), client("pl", create=False)


def font(family="Сказ", style="Regular", weight=400, italic=0, axes=None, sig=b"\x00\x01\x00\x00", typo=None):
    """Маленький шрифт: только таблицы, по которым сайт узнаёт имя и начертание."""
    recs = [(1, family), (2, style)] + ([(16, typo), (17, style)] if typo else [])
    body, rows = b"", b""
    for nid, text in recs:
        t = text.encode("utf-16-be")
        rows += struct.pack(">6H", 3, 1, 0x409, nid, len(t), len(body))
        body += t
    name = struct.pack(">HHH", 0, len(recs), 6 + len(rows)) + rows + body
    os2 = struct.pack(">HHH", 4, 500, weight) + bytes(56) + struct.pack(">H", italic) + bytes(20)
    tabs = {b"name": name, b"OS/2": os2}
    if axes:
        tabs[b"fvar"] = struct.pack(">HHHHHHHH", 1, 0, 16, 2, 1, 20, 0, 4) + struct.pack(">4s3lHH", b"wght", axes[0] << 16, 400 << 16, axes[1] << 16, 0, 256)
    out, off, data = sig + struct.pack(">HHHH", len(tabs), 0, 0, 0), 12 + 16 * len(tabs), b""
    for tag, b in tabs.items():
        out += struct.pack(">4sLLL", tag, 0, off + len(data), len(b))
        data += b
    return out + data


def woff(raw):
    """Тот же шрифт в WOFF: таблицы сжаты по одной."""
    n = struct.unpack_from(">H", raw, 4)[0]
    head, data, off = b"", b"", 44 + 20 * n
    for k in range(n):
        tag, _, o, size = struct.unpack_from(">4sLLL", raw, 12 + 16 * k)
        z = zlib.compress(raw[o:o + size])
        z = z if len(z) < size else raw[o:o + size]
        head += struct.pack(">4sLLLL", tag, off + len(data), len(z), size, 0)
        data += z
    return b"wOFF" + raw[:4] + struct.pack(">LHHLHHLLLLL", 0, n, 0, 0, 1, 0, 0, 0, 0, 0, 0) + head + data


def add(raw, name="font.ttf", c=None, miss=""):
    c = c or gm
    return c.post("/fonts/own", data={"csrf_token": c.t, "miss": miss, "file": (io.BytesIO(raw), name)}, headers=FETCH, content_type="multipart/form-data")


def faces(fid):
    return [(f["w"], f["i"]) for f in json.loads(q("SELECT faces FROM own_fonts WHERE id = ?", (int(fid[1:]),))[0]["faces"])]


print("— какие файлы принимаются —")
folder = os.path.join(A.DATA_DIR, "fonts")
for raw, name, word in ((b"", "a.ttf", "Выберите"), (b"GIF89a" + bytes(90), "a.ttf", "не файл шрифта"), (b"PK\x03\x04" + bytes(90), "a.zip", "архив"), (b"ttcf" + bytes(90), "a.ttc", "сборник"), (b"OTTO" + bytes(OF.MAX_BYTES), "a.otf", "10 МБ")):
    j = add(raw, name).get_json()
    ok(not j["ok"] and word in j["error"], f"{name}: {j['error']}")
ok(add(font(), c=pl).status_code in (302, 403) and not os.listdir(folder), "игрок шрифты не загружает, лишних файлов нет")

print("— имя и начертания —")
j = add(font(), "skaz.ttf").get_json()
f = j["font"]
ok(j["ok"] and f["n"] == "Сказ" and f["k"] == "own" and f["css"].startswith(f"'own-{f['id']}'") and faces(f["id"]) == [("400", 0)], "обычный: имя из самого шрифта")
old = f["href"]
j = add(font(style="Bold Italic", weight=700, italic=1), "skaz-bi.ttf").get_json()
ok(j["font"]["id"] == f["id"] and len(j["fonts"]) == 1 and faces(f["id"]) == [("400", 0), ("700", 1)] and j["font"]["href"] != old, "жирный курсив того же семейства — в тот же шрифт, адрес стилей новый")
n = len(os.listdir(folder))
add(font(style="Bold Italic", weight=700, italic=1), "again.ttf")
ok(len(os.listdir(folder)) == n == 2 and len(faces(f["id"])) == 2, "то же начертание ещё раз — замена, старый файл убран")
ok(add(font("Руны Light", weight=300, typo="Руны")).get_json()["font"]["n"] == "Руны", "лёгкое начертание встаёт в своё семейство, а не отдельным шрифтом")
v = add(font("Ось", axes=(200, 900), sig=b"OTTO")).get_json()["font"]
ok(faces(v["id"]) == [("200 900", 0)], "переменный шрифт: насыщенность пределами")
w = add(woff(font("Вальс")), "x.woff").get_json()["font"]
ok(w["n"] == "Вальс", "WOFF: имя достаётся из сжатой таблицы")
w2 = add(b"wOF2" + bytes(200), "OldTimes-SemiBoldItalic.woff2").get_json()["font"]
ok(w2["n"] == "Old Times" and faces(w2["id"]) == [("600", 1)], "WOFF2: имя и начертание из названия файла")
bad = add(b"\x00\x01\x00\x00\xff\xff" + os.urandom(300), "Битый_шрифт.ttf").get_json()["font"]
ok(bad["n"] == "Битый шрифт", "побитые таблицы не роняют сайт")
ok(add(font("<b>'x'</b>")).get_json()["font"]["n"] == "bx/b", "разметка и кавычки в имени не проходят")
m = add(font("Latin"), miss="ЖЁя<script>Q").get_json()["font"]
ok(m["miss"] == "ЁЖя", "нехватка букв: только русские")

print("— выдача —")
css = pl.get(f["href"])
src = css.get_data(as_text=True)
ok(css.mimetype == "text/css" and src.count("@font-face") == 2 and "font-weight: 700" in src and "italic" in src, "стили: два начертания")
url = src.split("url('")[1].split("'")[0]
r = pl.get(url)
ok(r.status_code == 200 and r.mimetype == "font/ttf" and r.headers["X-Content-Type-Options"] == "nosniff" and r.data[:4] == b"\x00\x01\x00\x00", "игрок получает файл шрифта")
r.close()
ok(A.app.test_client().get(url).status_code == 302 and pl.get("/fonts/own/file/..%2f..%2fwiki.db").status_code == 404 and pl.get("/fonts/own/file/wiki.db").status_code == 404, "без входа — нет, чужие файлы — нет")
ok({"own_font_css", "own_font_file"} <= set(A.TV_OPEN_ENDPOINTS), "телевизору открыты")
j = gm.get("/fonts/maps").get_json()
ok(j["kinds"][0] == ["own", "Свои"] and j["fonts"][0]["k"] == "own" and pl.get("/fonts/maps").status_code in (302, 403), "в окне «Шрифт» свои — первыми; весь список только у Мастера")
with zipfile.ZipFile(io.BytesIO(gm.get("/admin/backup.zip").data)) as z:
    ok(sum(x.startswith("fonts") for x in z.namelist()) == len(os.listdir(folder)), "в резервной копии шрифты есть")

print("— надпись своим шрифтом и удаление —")
from PIL import Image
b = io.BytesIO()
Image.new("RGB", (400, 300), "#ddd").save(b, "PNG")
gm.post(f"/campaign/{cid}/map/upload", data={"csrf_token": gm.t, "title": "Край", "file": (io.BytesIO(b.getvalue()), "m.png")}, content_type="multipart/form-data")
mid = q("SELECT MAX(id) AS id FROM campaign_maps")[0]["id"]
put = lambda act, **k: gm.post(f"/map/{mid}/labels", data={"csrf_token": gm.t, "act": act, **{a: json.dumps(v) if a == "body" else v for a, v in k.items()}}, headers=FETCH).get_json()
d = put("add", body=[{"t": "Лес", "x": .5, "y": .5, "f": f["id"]}])["data"]["labels"]
ok(d["rows"][0]["f"] == f["id"] and any(x["id"] == f["id"] and x["href"] for x in d["fonts"]), "надпись помнит свой шрифт, описание приходит с картой")
gone = [x["file"] for x in json.loads(q("SELECT faces FROM own_fonts WHERE id = ?", (int(f["id"][1:]),))[0]["faces"])]
ok(pl.post(f"/fonts/own/{f['id'][1:]}/delete", data={"csrf_token": pl.t}).status_code in (302, 403), "игрок не удаляет")
j = gm.post(f"/fonts/own/{f['id'][1:]}/delete", data={"csrf_token": gm.t}, headers=FETCH).get_json()
ok(j["ok"] and all(x["id"] != f["id"] for x in j["fonts"]) and not any(os.path.exists(os.path.join(folder, x)) for x in gone), "удалили шрифт — файлов нет")
d = put("add", body=[{"t": "Гора", "x": .2, "y": .2, "f": f["id"]}])["data"]["labels"]
ok([x["f"] for x in d["rows"]] == ["alegreya", "alegreya"], "надписи удалённым шрифтом остаются и пишутся запасным")
print("ALL OK")
