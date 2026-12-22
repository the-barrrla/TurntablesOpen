"""Поле, фаза 11: атмосфера — погода на поле и тонировка дня и ночи.

Погода — своя у каждого поля (настройки поля, ключ weather): вид, сила (1–3) и «сильный ветер». Экран рисует частицы поверх
карты (static/vtt-weather.js); при «меньше движения» и в «Тихой сессии» (настройка кампании) вместо частиц — лёгкая
тонировка. Правила погоды (Руководство Мастера, с. 110) сайт только подсказывает: Мастеру — в окне погоды и плашкой на
поле, в подсказках атаки — помеха дальнобойным атакам оружием при сильном ветре. Ничего само не меняется.

Тонировка дня и ночи — для полей с общим светом «По календарю»: рассвет и вечер — тёплая, ночь — синяя.

Подключается из turntables/vtt.py: install(a, K).
"""
import json

from flask import request

# вид → (название, значок-эмодзи для плашки, ветер по умолчанию)
KINDS = {"": ("Ясно", "", False), "rain": ("Дождь", "🌦", False), "storm": ("Ливень", "🌧", False), "snow": ("Снег", "🌨", False),
         "blizzard": ("Метель", "❄", True), "fog": ("Туман", "🌫", False), "ash": ("Пепел", "🌋", False), "sparks": ("Искры", "✨", False),
         "leaves": ("Листопад", "🍂", False), "sand": ("Песчаная буря", "🏜", True)}
RULES = {
    "storm": "Ливень: всё слегка заслонено — помеха на проверки Восприятия по зрению и по слуху; гасит открытое пламя.",
    "blizzard": "Сильный снегопад: всё слегка заслонено — помеха на проверки Восприятия по зрению.",
    "fog": "Туман: местность слегка или сильно заслонена — на ваше усмотрение (сильно заслонено — существа в нём фактически ослеплены).",
    "sand": "Песчаная буря: всё слегка заслонено — помеха на проверки Восприятия по зрению.",
}
WIND = ("Сильный ветер: помеха на дальнобойные атаки оружием и на проверки Восприятия по слуху; гасит открытое пламя и разгоняет туман; "
        "немагический полёт почти невозможен — в конце хода приземлиться или упасть.")


def clean(w):
    """Погода из настроек поля → {k, p, wind} или None («ясно»)."""
    if not isinstance(w, dict) or w.get("k") not in KINDS or not (w.get("k") or w.get("wind")):
        return None
    p = w.get("p")
    return {"k": w["k"], "p": p if p in (1, 2, 3) else 2, "wind": bool(w.get("wind"))}


def rules_of(w):
    """Подсказки правил для этой погоды — строки для Мастера."""
    if not w:
        return []
    return ([RULES[w["k"]]] if w["k"] in RULES else []) + ([WIND] if w["wind"] else [])


def title_of(w):
    if not w:
        return "Ясно"
    name = KINDS[w["k"]][0] if w["k"] else ""
    return (name + (", сильный ветер" if w["wind"] and name else "")) or "Сильный ветер"


def tint_of(light, wt):
    """Тонировка поля под открытым небом по времени мира: dawn | dusk | night | ''."""
    if light != "calendar" or wt is None:
        return ""
    hour = (wt // 60) % 24
    return "dawn" if hour in (5, 6) else "dusk" if hour in (18, 19, 20) else "night" if hour >= 21 or hour < 5 else ""


def install(a, K):
    app, get_db, jload = a.app, a.get_db, K.jload

    def view(m, c, role):
        """Блок погоды в состоянии поля (всем ролям одинаковый; подсказки правил — только Мастеру)."""
        st = jload(m["settings"])
        w = clean(st.get("weather"))
        tint = tint_of(st.get("light", "bright"), c["world_time"] if c is not None and "world_time" in c.keys() else None)
        if not w and not tint:
            return None
        d = dict(w or {"k": "", "p": 0, "wind": False}, tint=tint)
        if w:
            d.update(title=title_of(w), icon=KINDS[w["k"]][1] or "💨")
            if K.vtt_rules(c).get("quiet"):
                d["quiet"] = True                  # «Погода без частиц»: без движения, только лёгкая тонировка
            if role == "gm":
                d["rules"] = rules_of(w)
        return d

    K.weather_view = view

    def hints(m):
        """Подсказки для окна атаки и прицела: погода, влияющая на бросок атаки."""
        w = clean(jload(m["settings"]).get("weather"))
        if w and w["wind"]:
            return [{"k": "wind", "sign": "dis", "ranged": True, "text": "сильный ветер — помеха дальнобойным атакам оружием"}]
        return []

    K.weather_hints = hints

    def set_weather(m, w):
        """Поставить полю погоду (w — после clean(); None — «ясно»). Та же погода — ничего не пишем. True — погода сменилась."""
        st = jload(m["settings"])
        if w == clean(st.get("weather")):
            return False
        if w:
            st["weather"] = w
        else:
            st.pop("weather", None)
        get_db().execute("UPDATE campaign_maps SET settings = ? WHERE id = ?", (json.dumps(st, ensure_ascii=False), m["id"]))
        K.write_op(m, "field", [], label="Погода: " + title_of(w).lower())
        return True

    a.vtt_set_weather = set_weather          # генератор погоды (turntables/gen_weather.py) ставит погоду на поле

    @app.route("/map/<int:mid>/weather", methods=["POST"])
    @a.admin_required
    def vtt_weather(mid):
        m, c = K.gm_field(mid)
        f = request.form
        kind = f.get("kind", "")
        if kind not in KINDS:
            return K.fail("Такой погоды нет.")
        p = f.get("power", type=int)
        wind = f.get("wind") == "1" if f.get("wind") in ("0", "1") else KINDS[kind][2]
        set_weather(m, clean({"k": kind, "p": p if p in (1, 2, 3) else 2, "wind": wind}))
        return K.done(m, c, f.get("since", type=int))
