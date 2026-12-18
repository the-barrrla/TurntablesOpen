"""Поле, фаза 9: телевизор, лежащий на столе.

Вид «На столе»: клетка поля на экране — ровно дюйм (под миниатюры), масштаб и плавная прокрутка выключены, поле сдвигается
только целыми клетками. Калибровка — «пикселей на дюйм» этого телевизора: подгонка по линейке или банковской карте
(±1 и ±5 мм на 20 см) либо измеренная ширина картинки в сантиметрах; поля по краям (если телевизор обрезает картинку)
и поворот (какой край стола «север»). Профилей калибровки может быть несколько; хранятся в tv_screen.calib, вид — в
tv_screen.view (mode, ox, oy, edges, shift, calibrate).

Здесь только расчёты и разбор действий; маршрут и хранение — в turntables/vtt.py (vtt_tv, tv_block).
"""
import math

DEF_NAME, DEF_PPI = "Телевизор", 40.0
PPI_MIN, PPI_MAX = 15.0, 300.0
ROTS = (0, 90, 180, 270)
MAX_PROFILES, MAX_SHIFT, MAX_MARGIN = 12, 50, 300
ACTIONS = ("mode", "edges", "shift", "center", "calib_show", "calib_adj", "calib_ppi", "calib_width", "calib_margin", "calib_rot",
           "calib_save", "calib_pick", "calib_del")


def _num(v):
    try:
        x = float(str(v).replace(",", "."))
    except (TypeError, ValueError):
        return None
    return x if math.isfinite(x) else None


def _int(v):
    x = _num(v)
    return int(x) if x is not None and x == int(x) else None


def profile(p=None):
    """Профиль калибровки с проверенными значениями."""
    p = p if isinstance(p, dict) else {}
    ppi = _num(p.get("ppi")) or DEF_PPI
    m = p.get("m") if isinstance(p.get("m"), list) and len(p.get("m")) == 4 else [0, 0, 0, 0]
    return {"ppi": round(max(PPI_MIN, min(PPI_MAX, ppi)), 2), "m": [max(0, min(MAX_MARGIN, int(_num(x) or 0))) for x in m],
            "rot": p.get("rot") if p.get("rot") in ROTS else 0, "done": bool(p.get("done"))}


def current(cal):
    """(имя, профиль) выбранной калибровки; пустое хранилище получает профиль по умолчанию (не откалиброван)."""
    profs = cal.get("profiles") if isinstance(cal.get("profiles"), dict) else {}
    profs = {str(k)[:40]: profile(v) for k, v in list(profs.items())[:MAX_PROFILES]}
    if not profs:
        profs = {DEF_NAME: profile()}
    name = cal.get("cur") if cal.get("cur") in profs else next(iter(profs))
    cal["profiles"], cal["cur"] = profs, name
    return name, profs[name]


def cells(p, win):
    """Сколько клеток-дюймов помещается на экране: (столбцы, ряды) с учётом полей и поворота."""
    w, h = (win.get("w") or 1920), (win.get("h") or 1080)
    t, r, b, l = p["m"]
    uw, uh = max(50, w - l - r), max(50, h - t - b)
    if p["rot"] in (90, 270):
        uw, uh = uh, uw
    return uw / p["ppi"], uh / p["ppi"]


def block(cal, win):
    """Что нужно экрану телевизора и рамке у Мастера: дюйм в пикселях, поля, поворот, размер экрана в клетках."""
    name, p = current(cal)
    cols, rows = cells(p, win)
    return {"name": name, "ppi": p["ppi"], "m": p["m"], "rot": p["rot"], "done": p["done"], "cols": round(cols, 2), "rows": round(rows, 2),
            "known": bool(win.get("w"))}


def gm_block(cal):
    name, _ = current(cal)
    return {"profiles": list(cal["profiles"]), "cur": name}


def field_cells(m, grid):
    px, py, ox, oy = grid
    return max(1, math.ceil((m["w"] - ox) / px - 1e-6)), max(1, math.ceil((m["h"] - oy) / py - 1e-6))


def action(act, f, view, cal, m, win, grid):
    """Действие «ТВ на столе» из формы f: меняет view и cal на месте; возвращает текст ошибки или None."""
    name, p = current(cal)
    if act == "mode":
        if f.get("mode") not in ("wall", "table"):
            return "Вид телевизора: «На стене» или «На столе»."
        view["mode"] = f.get("mode")
        if view["mode"] == "table":
            view.setdefault("ox", 0)
            view.setdefault("oy", 0)
        else:
            view.pop("calibrate", None)
    elif act == "edges":
        view["edges"] = 2 if f.get("n") == "2" else 1
    elif act in ("shift", "center"):
        if view.get("mode") != "table":
            return "Сдвиг целыми клетками есть только у телевизора на столе."
        cols, rows = (max(1, int(v)) for v in cells(p, win))
        fc, fr = field_cells(m, grid)
        ox, oy = int(view.get("ox") or 0), int(view.get("oy") or 0)
        if act == "center":
            nx, ny = round((fc - cols) / 2), round((fr - rows) / 2)
        else:
            dx, dy = _int(f.get("dx") or 0), _int(f.get("dy") or 0)
            if dx is None or dy is None or not (dx or dy) or abs(dx) > MAX_SHIFT or abs(dy) > MAX_SHIFT:
                return "Сдвиг: целое число клеток, не больше 50."
            nx, ny = ox + dx, oy + dy
        nx, ny = max(1 - cols, min(fc - 1, nx)), max(1 - rows, min(fr - 1, ny))      # хотя бы один ряд клеток поля остаётся на экране
        if (nx, ny) == (ox, oy):
            return "Поле уже стоит по центру." if act == "center" else "Дальше края поля не сдвинуть."
        view.update(ox=nx, oy=ny, shift={"dx": nx - ox, "dy": ny - oy, "n": int((view.get("shift") or {}).get("n") or 0) + 1})
    elif act == "calib_show":
        view["calibrate"] = f.get("on") == "1"
        if not view["calibrate"]:
            view.pop("calibrate")
    elif act == "calib_adj":
        mm = _int(f.get("mm"))
        if mm not in (-5, -1, 1, 5):
            return "Подгонка: на 1 или 5 миллиметров."
        p["ppi"] = round(max(PPI_MIN, min(PPI_MAX, p["ppi"] * (200 + mm) / 200)), 2)      # линейка на экране — 20 см
        p["done"] = True
    elif act == "calib_ppi":
        v = _num(f.get("ppi"))
        if v is None or not (PPI_MIN <= v <= PPI_MAX):
            return "Пикселей на дюйм: от 15 до 300."
        p["ppi"], p["done"] = round(v, 2), True
    elif act == "calib_width":
        cm = _num(f.get("cm"))
        if cm is None or not (20 <= cm <= 400):
            return "Ширина картинки: от 20 до 400 сантиметров."
        if not win.get("w"):
            return "Телевизор ещё не сообщил размер экрана. Откройте на нём страницу телевизора и подождите пару секунд."
        v = win["w"] / (cm / 2.54)
        if not (PPI_MIN <= v <= PPI_MAX):
            return "С такой шириной клетка получается слишком мелкой или слишком крупной. Проверьте число."
        p["ppi"], p["done"] = round(v, 2), True
    elif act == "calib_margin":
        vals = [_int(f.get(k) or 0) for k in ("t", "r", "b", "l")]
        if any(v is None or not (0 <= v <= MAX_MARGIN) for v in vals):
            return "Поля по краям: от 0 до 300 пикселей."
        p["m"] = vals
    elif act == "calib_rot":
        rot = _int(f.get("rot"))
        if rot not in ROTS:
            return "Поворот: 0, 90, 180 или 270 градусов."
        p["rot"] = rot
    elif act == "calib_save":
        new = " ".join((f.get("name") or "").split())[:40]
        if not new:
            return "Назовите калибровку, например «Гостиная, 55″»."
        if new not in cal["profiles"] and len(cal["profiles"]) >= MAX_PROFILES:
            return "Калибровок слишком много, удалите лишние."
        cal["profiles"][new] = dict(p, m=list(p["m"]))
        cal["cur"] = new
    elif act == "calib_pick":
        if f.get("name") not in cal["profiles"]:
            return "Такой калибровки нет."
        cal["cur"] = f.get("name")
    elif act == "calib_del":
        if f.get("name") not in cal["profiles"]:
            return "Такой калибровки нет."
        del cal["profiles"][f.get("name")]
        current(cal)
    else:
        return "Неизвестное действие."
    return None
