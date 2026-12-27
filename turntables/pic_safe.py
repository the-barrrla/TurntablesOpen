"""Присланная картинка: открыть так, чтобы маленький файл не занял гигабайты памяти сервера.

Размер файла сайт ограничивает, а холст — нет: одноцветный PNG 13 370 × 13 370 весит 38 КБ, а при разборе занимает
около 0,7 ГБ на каждую копию (охота за багами, FZ-17). Холст записан в заголовке файла и известен до разбора:
слишком большой — отказ сразу. JPEG разбирается уже уменьшенным, поэтому ему можно больше — снимок с камеры проходит.

Подключение: open_image вместо Image.open там, где картинку прислал человек (портрет, картинка вещи, фото статьи)."""

MAX_PIXELS = 40_000_000           # PNG, WebP, GIF разбираются целиком: до ~160 МБ на копию
MAX_JPEG_PIXELS = 110_000_000     # JPEG разбирается уменьшенным (draft); столько точек даёт камера в 108 Мп


def _num(n):
    return f"{n:,}".replace(",", " ")


class TooBig(ValueError):
    """Холст больше допустимого. Текст — для человека; text(имя файла) — с названием файла."""

    def __init__(self, w, h, cap):
        self.w, self.h, self.cap = w, h, cap
        super().__init__(self.text())

    def text(self, name=""):
        who = f"«{name}»" if name else "Картинка"
        return f"{who} слишком большая: {_num(self.w)} × {_num(self.h)} точек. Подойдёт до {self.cap // 1_000_000} млн точек — уменьшите её."


def open_image(source, fit=None):
    """Image.open с проверкой холста до разбора. fit — (ширина, высота), крупнее которых картинка не понадобится: JPEG
    тогда разбирается сразу уменьшенным — с тем же запасом вдвое, с каким уменьшает сама Pillow (Image.thumbnail)."""
    from PIL import Image
    im = Image.open(source)
    w, h = im.size
    cap = MAX_JPEG_PIXELS if im.format == "JPEG" else MAX_PIXELS
    if w * h > cap:
        raise TooBig(w, h, cap)
    k = min(fit[0] / w, fit[1] / h) if fit and im.format == "JPEG" else 1
    if k < 1:                       # размер, до которого картинку ужмут (в рамку fit, пропорции те же), и вдвое про запас
        im.draft(None, (max(1, int(w * k * 2)), max(1, int(h * k * 2))))
    return im
