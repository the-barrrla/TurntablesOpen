"""Путешествие по карте мира.

Масштаб карты — «миль в пикселе» (настройки карты, ключ mpp): задаётся шириной всей карты в милях или расстоянием между
двумя местами. Переход — от места, где отряд сейчас (последний шаг пути), до точки, куда Мастер ставит отряд: расстояние
по прямой, темп (быстрый 4 мили в час, обычный 3, медленный 2), часов пути в день (8 — обычный день; больше — форсированный
марш), труднопроходимая местность и высокогорье (вдвое дольше каждое). Итог — дни пути и время прибытия по календарю мира;
«Отряд сюда» с отметкой «перевести время» сдвигает часы мира и отмечает шаг пути временем прибытия.

Сайт только считает и подсказывает: спасброски форсированного марша, навигацию и встречи Мастер ведёт сам.

Подключается из app.py: install(app_module).
"""
import json
import math

from flask import flash, redirect, request, url_for

from . import world_calendar as wcal

PACES = {"fast": ("быстрый", 4, "−5 к пассивному Восприятию"), "normal": ("обычный", 3, ""), "slow": ("медленный", 2, "можно двигаться скрытно")}
DAY_HOURS = 8


def miles_text(m):
    n = round(m, 1)
    s = str(int(n)) if n == int(n) else str(n).replace(".", ",")
    return s + " " + (wcal.plural(int(n), "миля", "мили", "миль") if n == int(n) else "мили")


def plan(miles, pace="normal", hours=DAY_HOURS, difficult=False, high=False):
    """Расчёт перехода: часы пути, дни, минуты до прибытия (с ночёвками), спасброски форсированного марша."""
    pace = pace if pace in PACES else "normal"
    hours = max(1, min(24, int(hours or DAY_HOURS)))
    t = max(0.0, miles) / PACES[pace][1] * (2 if difficult else 1) * (2 if high else 1)        # часов в пути
    days = int(math.ceil(t / hours - 1e-9)) if t > 0 else 0
    last = t - (days - 1) * hours if days else 0.0                                              # часов пути в последний день
    minutes = int(round(((days - 1) * 24 + last) * 60)) if days else 0
    saves = [{"hour": h, "dc": 10 + h - DAY_HOURS} for h in range(DAY_HOURS + 1, hours + 1)]      # в каждый полный день марша
    return {"miles": round(miles, 1), "pace": pace, "hours": hours, "time": round(t, 2), "days": days, "last": round(last, 2),
            "minutes": minutes, "nights": max(0, days - 1), "saves": saves, "difficult": bool(difficult), "high": bool(high)}


def notes(p):
    """Подсказки правил к расчёту — строки для Мастера."""
    out = []
    if PACES[p["pace"]][2]:
        out.append(f"{PACES[p['pace']][0].capitalize()} темп: {PACES[p['pace']][2]}.")
    # форсированный марш: в полный день пути — все часы сверх восьми; если весь путь — один неполный день, только пройденные
    sv = p["saves"] if p["days"] > 1 else [s for s in p["saves"] if s["hour"] <= math.ceil(p["last"] - 1e-9)]
    if sv:
        out.append("Форсированный марш: спасбросок Телосложения " + ", ".join(f"Сл {s['dc']} после {s['hour']}-го часа" for s in sv)
                   + (" (в каждый полный день пути)" if p["days"] > 1 else "") + "; при провале уровень истощения.")
    if p["difficult"]:
        out.append("Труднопроходимая местность: темп вдвое ниже.")
    if p["high"]:
        out.append("Высокогорье (от 10 000 фт.): каждый час пути считается за два.")
    if p["nights"]:
        out.append(f"В пути {nights_text(p['nights'])}: столько же долгих отдыхов?")
    out.append("Навигация, Мудрость (Выживание). Сл 5: луга и поля; Сл 10: арктика, пустыня, холмы, море при ясном небе; Сл 15: лес, джунгли, болото, горы, море в непогоду.")
    return out


def nights_text(n):
    return f"{n} {wcal.plural(n, 'ночь', 'ночи', 'ночей')}"


def days_text(n):
    return f"{n} {wcal.plural(n, 'день', 'дня', 'дней')}"


def summary(p, arrival=""):
    if not p["days"]:
        return "Отряд уже здесь."
    span = days_text(p["days"]) if p["time"] >= p["hours"] or p["days"] > 1 else span_hours(p["time"])
    return f"{miles_text(p['miles'])}, {PACES[p['pace']][0]} темп: {span}" + (f"; прибытие {arrival}" if arrival else "")


def span_hours(t):
    h, m = int(t), int(round((t - int(t)) * 60))
    if m == 60:
        h, m = h + 1, 0
    return (f"{h} ч" if h else "") + (" " if h and m else "") + (f"{m} мин" if m else "") or "меньше минуты"


def install(a):
    app, get_db = a.app, a.get_db

    def settings(m):
        try:
            d = json.loads(m["settings"] or "{}")
        except (TypeError, ValueError):
            d = {}
        return d if isinstance(d, dict) else {}

    def mpp(m):
        v = settings(m).get("mpp")
        return float(v) if isinstance(v, (int, float)) and v > 0 else None

    def last_point(mid):
        return get_db().execute("SELECT * FROM map_path WHERE map_id = ? ORDER BY id DESC LIMIT 1", (mid,)).fetchone()

    def distance(m, x, y):
        """Миль от места, где отряд сейчас, до точки (доли картинки) — или None, если нет масштаба или отряда на карте."""
        scale, last = mpp(m), last_point(m["id"])
        if scale is None or last is None:
            return None
        return math.hypot((x - last["x"]) * m["w"], (y - last["y"]) * m["h"]) * scale

    def compute(m, c, f, x, y):
        """Расчёт перехода в точку (x, y) по полям формы f; None — считать нечем."""
        d = distance(m, x, y)
        if d is None:
            return None
        p = plan(d, f.get("pace") or "normal", f.get("hours", type=int) or DAY_HOURS, f.get("difficult") == "1", f.get("high") == "1")
        wt = c["world_time"]
        cfg = a.cal_cfg(c["id"])
        if wt is not None and p["days"]:
            at = wt + p["minutes"]
            p["arrival"] = wcal.date_text(at, cfg, year=False) + ", к " + wcal.time_text(at)
        p["text"] = summary(p, p.get("arrival", ""))
        p["notes"] = notes(p)
        p["clock"] = wt is not None
        return p

    a.travel_compute = compute
    a.travel_scale = mpp

    @app.route("/map/<int:mid>/travel")
    @a.admin_required
    def map_travel(mid):
        m = a.get_map(mid)
        c = a.get_campaign(m["campaign_id"])
        x, y = a._frac(request.args.get("x")), a._frac(request.args.get("y"))
        if x is None or y is None:
            return {"ok": False, "error": "Не удалось определить место на карте."}, 400
        if mpp(m) is None:
            return {"ok": True, "scale": False, "text": "Масштаб карты не задан. Задайте его в меню «⋯» (поле «Масштаб»), и сайт посчитает дни пути."}
        if last_point(mid) is None:
            return {"ok": True, "scale": True, "first": True, "text": "Отряда на карте ещё нет. Это будет первая точка пути."}
        return dict(compute(m, c, request.args, x, y), ok=True, scale=True)

    @app.route("/map/<int:mid>/scale", methods=["POST"])
    @a.admin_required
    def map_scale(mid):
        m = a.get_map(mid)
        if m["kind"] != "world":
            a.abort(404)
        db, f = get_db(), request.form
        st, err, done = settings(m), "", ""

        def num(v):
            try:
                x = float(str(v or "").replace(",", ".").replace(" ", ""))
            except ValueError:
                return None
            return x if math.isfinite(x) and x > 0 else None
        if f.get("clear") == "1":
            st.pop("mpp", None)
            done = "Масштаб карты убран."
        elif f.get("mode") == "places":
            ids = [f.get("a", type=int), f.get("b", type=int)]
            pts = [db.execute("SELECT x, y FROM map_places WHERE id = ? AND map_id = ?", (i or 0, mid)).fetchone() for i in ids]
            miles = num(f.get("miles"))
            if None in pts or ids[0] == ids[1]:
                err = "Выберите два разных места на этой карте."
            elif miles is None or miles > 100000:
                err = "Впишите расстояние между местами в милях."
            else:
                px = math.hypot((pts[0]["x"] - pts[1]["x"]) * m["w"], (pts[0]["y"] - pts[1]["y"]) * m["h"])
                if px < 2:
                    err = "Эти места стоят в одной точке, выберите другие."
                else:
                    st["mpp"] = miles / px
        else:
            width = num(f.get("width"))
            if width is None or width > 1000000:
                err = "Впишите ширину всей карты в милях."
            else:
                st["mpp"] = width / m["w"]
        if not err:
            db.execute("UPDATE campaign_maps SET settings = ? WHERE id = ?", (json.dumps(st, ensure_ascii=False), mid))
            a.bump(m["campaign_id"])
            db.commit()
            done = done or f"Масштаб задан: ширина всей карты {miles_text(st['mpp'] * m['w'])}."
        if request.headers.get("X-Requested-With") == "fetch":
            return ({"ok": False, "error": err}, 400) if err else {"ok": True, "mpp": st.get("mpp"), "text": done}
        flash(err or done, "error" if err else "ok")
        return redirect(url_for("campaign_map", cid=m["campaign_id"], m=mid))
