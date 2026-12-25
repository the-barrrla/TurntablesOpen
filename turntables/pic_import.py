"""Картинки, которые браузер сам не покажет: PSD из Фотошопа, TIFF, BMP и AVIF. При загрузке карты или поля сайт превращает их в WebP,
слои при этом сложены в одну картинку. Текстовые слои PSD можно взять отдельно и сделать надписями карты: turntables/psd_text.py. SVG превращает в картинку сам браузер Мастера (static/mapimport.js): там же из файла достаются
названия. Картинку для обводки в редакторе карт отдаёт обратно /maps/convert."""
import io
import json
import struct

from flask import request, send_file

from . import psd_text

EXTRA = ("psd", "tif", "tiff", "bmp", "avif", "jfif")
ACCEPT = ",".join(["image/png", "image/jpeg", "image/webp", "image/gif", "image/svg+xml", ".svg", ".svgz", *("." + e for e in EXTRA)])
MAX_IN, SIDE, PIXELS = 150 * 1024 * 1024, 8192, 170_000_000       # файл на входе, длинная сторона на выходе, точек в исходнике
SVG = "Картинка SVG не подготовлена. Обновите страницу и выберите файл ещё раз."
FLAT = "В этом PSD нет готовой картинки, только слои. Сохраните его в Фотошопе с настройкой «Максимизировать совместимость» или выгрузите PNG."
DEEP = "В этом PSD 16 или 32 бита на канал. Переведите его в 8 бит (Изображение → Режим) или выгрузите PNG."


def no_picture(im):
    """PSD без сведённой картинки: об этом говорит сам файл."""
    return any(r[0] == 1057 and len(r[2]) > 4 and r[2][4] == 0 for r in getattr(im, "resources", []))


def rgb(im):
    """Цвета для экрана: печатные (CMYK, Lab) — по профилю из файла, 16 бит серого — в 8, прозрачность остаётся."""
    from PIL import Image, ImageCms
    if im.mode.startswith("I;16") or im.mode in ("I", "F"):
        lo, hi = im.getextrema()
        k = 255 / (65535 if im.mode != "F" and hi > 255 else max(hi, 1))
        return im.convert("F").point(lambda v: v * k + 0).convert("L").convert("RGB")
    if im.mode in ("CMYK", "LAB"):
        prof = im.info.get("icc_profile")
        try:
            src = ImageCms.ImageCmsProfile(io.BytesIO(prof)) if prof else ImageCms.createProfile("LAB")
            if prof or im.mode == "LAB":
                return ImageCms.profileToProfile(im, src, ImageCms.createProfile("sRGB"), outputMode="RGB")
        except (ImageCms.PyCMSError, OSError, ValueError):
            pass                                                   # профиль битый или не от этих красок — переводим по общему правилу
        return im.convert("RGB")
    if im.mode in ("RGBA", "LA", "PA") or "transparency" in im.info:
        im = im.convert("RGBA")
        lo, hi = im.getchannel("A").getextrema()
        return im.convert("RGB") if hi == 0 or lo == 255 else im   # сплошной ноль — в четвёртом канале лежало выделение, а не прозрачность
    return im.convert("RGB") if im.mode != "RGB" else im


def webp(im):
    from PIL import Image
    im.thumbnail((SIDE, SIDE), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "WEBP", quality=93, method=3)
    return buf.getvalue()


def convert(data, ext, text=False):
    """(webp, ошибка). text — достать названия из PSD: если они есть, вместо webp посылка pack()."""
    from PIL import Image, ImageOps
    if ext == "psd" and (data[:4] != b"8BPS" or data[4:6] != b"\x00\x01"):
        return None, "Это не PSD или слишком большой его вид, PSB. Выгрузите карту в PNG или JPG."
    if ext == "psd" and data[22:24] not in (b"\x00\x08", b"\x00\x01"):
        return None, DEEP
    try:
        with Image.open(io.BytesIO(data)) as im:
            if im.width * im.height > PIXELS:
                return None, "Картинка слишком большая: больше 170 миллионов точек. Уменьшите её."
            if no_picture(im):
                return None, FLAT
            im.load()
            out = rgb(ImageOps.exif_transpose(im))
        if text and ext == "psd":
            try:
                rows, bare, long = psd_text.take(data, out, rgb)
            except Exception:                                      # слои не разобрались — карта всё равно откроется, картинкой
                rows, bare, long = [], None, 0
            if rows:
                return pack({"rows": rows, "long": long, "w": out.width, "h": out.height}, webp(out), webp(bare)), None
        return webp(out), None
    except Exception:
        return None, "Не получилось прочитать картинку."


def pack(head, full, bare):
    """Названия и две картинки одной посылкой: длина описания, описание (JSON), карта с текстом, карта без него."""
    head = json.dumps({**head, "full": len(full)}, ensure_ascii=False).encode()
    return struct.pack(">I", len(head)) + head + full + bare


def install(a):
    app = a.app

    def take(up, text=False):
        """Загруженная картинка, готовая для сайта: (данные, расширение, ошибка). Обычные картинки проходят как есть."""
        ext = up.filename.rsplit(".", 1)[-1].lower() if up and "." in up.filename else ""
        if ext in a.ALLOWED_IMAGE_EXT:
            return up.read(), ext, None
        if ext in ("svg", "svgz"):
            return None, ext, SVG
        if ext not in EXTRA:
            return None, ext, "Выберите картинку: PNG, JPG, WebP, GIF, SVG, PSD, TIFF, BMP или AVIF."
        data = up.read(MAX_IN + 1)
        if len(data) > MAX_IN:
            return None, ext, "Файл больше 150 МБ. Уменьшите картинку."
        out, err = convert(data, ext, text)
        return out, "webp" if err or out[:4] == b"RIFF" else "pack", err

    a.picture_in, a.PICTURE_EXTRA = take, EXTRA
    app.jinja_env.globals["PICTURE_ACCEPT"] = ACCEPT

    @app.route("/maps/convert", methods=["POST"])
    @a.admin_required
    def picture_convert():
        """Картинка для обводки: PSD, TIFF и другие браузер сам не откроет. С полем text — ещё и названия из PSD (static/mapimport.js)."""
        data, ext, err = take(request.files.get("file"), bool(request.form.get("text")))
        if err:
            return {"ok": False, "error": err}
        if ext == "pack":
            return send_file(io.BytesIO(data), mimetype="application/octet-stream")
        return send_file(io.BytesIO(data), mimetype=f"image/{'jpeg' if ext == 'jpg' else ext}")
