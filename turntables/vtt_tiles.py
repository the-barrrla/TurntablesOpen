"""Поле, фаза 13: защита картинки поля — плитки.

Пока на поле есть туман, игрок и телевизор не получают картинку целиком: её нельзя вытащить из браузера и увидеть
неразведанное. Вместо неё экран собирает карту из плиток 512 × 512 (режутся из экранной копии поля), и сервер отдаёт
только те плитки, которые хоть краем попадают в открытое этому зрителю: открытое Мастером вручную, видимое и
«исследованное» по зрению (у телевизора в режиме «Один герой» — своё). Остальные плитки — отказ 403. Внутри открытой
плитки закрытую часть прячет обычный туман на экране. Мастер по-прежнему получает картинку целиком.

Для приложения игрока — та же защита одной картинкой: закрытые плитки на ней закрашены (K.tiles_composite).

Подключается из turntables/vtt.py: install(a, K).
"""
import hashlib
import io
import math
import os

from flask import Response, abort, g, request, url_for
from PIL import Image

TILE = 512
_dims = {}        # файл → (ширина, высота)
_cache = {}       # (файл, x, y) → байты плитки
_open = {}        # ключ тумана → множество открытых плиток
_comp = {}        # ключ тумана → картинка для приложения


def install(a, K):
    app, jload = a.app, K.jload

    def protected(m):
        """Картинку поля прячем от игроков и телевизора, пока на поле есть туман."""
        return K.fog_mode(m) != "none"

    def source(m):
        """Откуда режем плитки: экранная копия (4096, затем 2048), иначе сама картинка. → (имя, путь, ширина, высота)"""
        files = jload(m["files"])
        for name in (files.get("s4096"), files.get("s2048"), m["file"]):
            if name and os.path.isfile(os.path.join(a.MAP_DIR, name)):
                if name not in _dims:
                    with Image.open(os.path.join(a.MAP_DIR, name)) as im:
                        _dims[name] = im.size
                return name, os.path.join(a.MAP_DIR, name), _dims[name][0], _dims[name][1]
        abort(404)

    def open_mask(m, c, role):
        """(ключ, картинка «белое — открыто зрителю») в масштабе масок поля."""
        mp, mw, mh = K.mask_scale(m)
        st = jload(m["settings"])
        if K.fog_mode(m) == "manual":
            return (m["id"], "manual", st.get("fog_pub", 0), st.get("fog_seq", 0)), lambda: K.manual_mask(m, (mw, mh), mp)
        m2 = K.vision_refresh(m, c)
        png = K.fog_png(m2, role)                       # та же картинка тумана, что у экрана: непрозрачное — закрыто
        return (m["id"], "vision", hash(png)), lambda: Image.open(io.BytesIO(png)).getchannel("A").point([255] * 250 + [0] * 6)

    def open_tiles(m, c, role):
        """Номера плиток (ряд * столбцы + столбец), которые хоть краем попадают в открытое зрителю."""
        _, _, sw, sh = source(m)
        cols, rows = math.ceil(sw / TILE), math.ceil(sh / TILE)
        key, make = open_mask(m, c, role)
        key = key + (sw, sh)
        if key not in _open:
            mask = make()
            kx, ky = mask.width / sw, mask.height / sh
            out = set()
            for ty in range(rows):
                for tx in range(cols):
                    box = (max(0, int(tx * TILE * kx) - 1), max(0, int(ty * TILE * ky) - 1),
                           min(mask.width, int(math.ceil((tx + 1) * TILE * kx)) + 1), min(mask.height, int(math.ceil((ty + 1) * TILE * ky)) + 1))
                    if mask.crop(box).getextrema()[1] > 0:
                        out.add(ty * cols + tx)
            for k in [k for k in _open if k[0] == m["id"]][:-6]:          # старые ключи тумана этого поля больше не нужны
                _open.pop(k, None)
            _open[key] = out
        return _open[key], cols, rows, sw, sh, key

    def view(m, c, role, d):
        """Блок поля для игрока и телевизора: вместо адресов картинки — плитки и список открытых."""
        if role == "gm" or not protected(m):
            return
        name, _, sw, sh = source(m)
        opened, cols, rows, _, _, _ = open_tiles(m, c, role)
        d["src"] = {"full": "", "s2048": "", "s4096": "", "thumb": ""}
        d["tiles"] = {"size": TILE, "cols": cols, "rows": rows, "w": sw, "h": sh, "open": sorted(opened),
                      "url": url_for("vtt_tile", mid=m["id"], z=0, tx=0, ty=0).rsplit("/", 2)[0], "v": hashlib.md5(name.encode()).hexdigest()[:8]}

    K.tiles_view, K.tiles_protected = view, protected

    def tile_bytes(m, tx, ty):
        name, path, sw, sh = source(m)
        key = (name, tx, ty)
        if key not in _cache:
            with Image.open(path) as im:
                part = im.convert("RGB").crop((tx * TILE, ty * TILE, min(sw, (tx + 1) * TILE), min(sh, (ty + 1) * TILE)))
            buf = io.BytesIO()
            part.save(buf, "WEBP", quality=84)
            if len(_cache) > 400:
                for k in list(_cache)[:100]:
                    _cache.pop(k, None)
            _cache[key] = buf.getvalue()
        return _cache[key]

    @app.route("/map/<int:mid>/tile/<int:z>/<int:tx>/<int:ty>.webp")
    @a.login_required
    def vtt_tile(mid, z, tx, ty):
        if request.args.get("as") == "tv" and a.is_admin():
            g.tv_view = True
        m, c, role = K.get_field(mid)
        _, _, sw, sh = source(m)
        cols, rows = math.ceil(sw / TILE), math.ceil(sh / TILE)
        if z != 0 or not (0 <= tx < cols and 0 <= ty < rows):
            abort(404)
        if role != "gm" and protected(m) and ty * cols + tx not in open_tiles(m, c, role)[0]:
            abort(403)                          # плитка целиком под туманом — этому зрителю её не отдаём
        return Response(tile_bytes(m, tx, ty), mimetype="image/webp", headers={"Cache-Control": "private, max-age=86400"})

    def composite(m, c, role):
        """Картинка поля для приложения игрока: закрытые плитки закрашены. → байты JPEG"""
        name, path, sw, sh = source(m)
        if not protected(m):
            key, opened, cols = (m["id"], "open", name), None, 0
        else:
            opened, cols, _, _, _, key = open_tiles(m, c, role)
        if key not in _comp:
            with Image.open(path) as im:
                img = im.convert("RGB")
            if opened is not None:
                black = Image.new("RGB", (TILE, TILE), (7, 6, 10))
                for i in range(cols * math.ceil(sh / TILE)):
                    if i not in opened:
                        img.paste(black, ((i % cols) * TILE, (i // cols) * TILE))
            if max(img.size) > 2048:
                img.thumbnail((2048, 2048))
            buf = io.BytesIO()
            img.save(buf, "JPEG", quality=85)
            for k in [k for k in _comp if k[0] == m["id"]][:-2]:
                _comp.pop(k, None)
            _comp[key] = buf.getvalue()
        return _comp[key]

    K.tiles_composite = composite
