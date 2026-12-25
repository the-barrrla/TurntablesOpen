"""Дорога по дням: правила и расчёт без базы (Книга игрока, с. 181–183; Руководство Мастера, с. 106–112, 117–119).

Маршрут — точки на карте мира; у каждого отрезка своя местность: во сколько раз дольше, какая Сл поиска дороги и с какого
расстояния начинается встреча. День пути — столько часов, сколько Мастер поставил, минус потерянные, если отряд сбился.
Числа (темп, часы в день, Сл, множители, с какого числа встреча) — числа правил кампании (turntables/rule_nums.py).

Работу с базой, права и ответы игрокам смотрите в turntables/journey.py.
"""
import math

from . import rule_nums as RN
from . import travel as T
from . import world_calendar as wcal

# местность отрезка: название, цвет линии, во сколько раз дольше ('' | rough | high), Сл поиска дороги (nav1–nav3, '' — по дороге
# не сбиться), кости расстояния встречи (сколько, граней, на сколько умножить; None — по видимости), узор пустого поля
TERRAINS = [
    ("road", "Дорога", "#ffdc82", "", "", (6, 6, 10), "grass"),
    ("road-forest", "Дорога через лес", "#cfe08a", "", "", (2, 8, 10), "grass"),
    ("road-hills", "Дорога через холмы", "#f0cf8a", "", "", (2, 10, 10), "grass"),
    ("road-mountains", "Дорога через горы", "#ffb98a", "", "", (4, 10, 10), "stone"),
    ("road-swamp", "Дорога через болото", "#b9d0a0", "", "", (2, 8, 10), "grass"),
    ("fields", "Поля и луга", "#bfe07a", "", "nav1", (6, 6, 10), "grass"),
    ("hills", "Холмы", "#e0b765", "", "nav2", (2, 10, 10), "grass"),
    ("waste", "Пустоши", "#d3a07c", "", "nav2", (2, 10, 10), "sand"),
    ("desert", "Пустыня", "#f2d06b", "", "nav2", (6, 6, 10), "sand"),
    ("arctic", "Снега и льды", "#bfe3ff", "rough", "nav2", (6, 6, 10), "parchment"),
    ("forest", "Лес", "#7fd69a", "rough", "nav3", (2, 8, 10), "grass"),
    ("jungle", "Джунгли", "#4fcf8f", "rough", "nav3", (2, 6, 10), "grass"),
    ("swamp", "Болото", "#9bbf7f", "rough", "nav3", (2, 8, 10), "grass"),
    ("mountains", "Горы", "#ff9c73", "rough", "nav3", (4, 10, 10), "stone"),
    ("high", "Высокогорье", "#ff8080", "high", "nav3", (4, 10, 10), "stone"),
    ("sea", "Море", "#74c0ff", "", "sea", None, "parchment"),
    ("under", "Подземье", "#c3a2ff", "", "nav3", None, "dark"),
]
TERRAIN = {t[0]: {"id": t[0], "name": t[1], "color": t[2], "slow": t[3], "nav": t[4], "dice": t[5], "pattern": t[6]} for t in TERRAINS}
ROADS = [t[0] for t in TERRAINS if t[0].startswith("road")]
# какую местность построить для стычки (static/plan/wild.js; под землёй — пещеру)
WILD = {"road": "road", "road-forest": "forest", "road-hills": "road", "road-mountains": "mountain", "road-swamp": "swamp", "fields": "field", "hills": "cross", "waste": "desert", "desert": "desert",
        "arctic": "snow", "forest": "forest", "jungle": "forest", "swamp": "swamp", "mountains": "mountain", "high": "gorge", "sea": "coast", "under": "cave"}

# чем идут: ключ → (название, миль в час или None — темпом отряда, часов в день или None — как обычно, вид)
# вид: walk — пешком, ride — верхом или в повозке, ship — судно, fly — по воздуху, own — своя скорость
RIDES = [
    ("ship-air", "Воздушный корабль", 8, 24, "fly"), ("ship-galley", "Галера", 4, 24, "ship"), ("ship-long", "Ладья", 3, 24, "ship"),
    ("ship-war", "Военный корабль", 2.5, 24, "ship"), ("ship-sail", "Парусный корабль", 2, 24, "ship"),
    ("ship-row", "Гребная лодка", 1.5, None, "ship"), ("ship-keel", "Килевая лодка", 1, None, "ship"),
    ("fly-pegasus", "Пегас", 9, None, "fly"), ("fly-griffon", "Грифон", 8, None, "fly"), ("fly-hippogriff", "Гиппогриф", 6, None, "fly"),
]
RIDE = {r[0]: {"id": r[0], "name": r[1], "mph": r[2], "hours": r[3], "kind": r[4]} for r in RIDES}
PACE_WORD = {"slow": "медленный", "normal": "обычный", "fast": "быстрый"}

JOBS = [("watch", "Следит за опасностью", "u-eye"), ("nav", "Ищет дорогу", "u-compass"), ("food", "Ищет еду", "u-leaf"), ("map", "Рисует карту", "u-map"),
        ("track", "Идёт по следу", "u-footprints"), ("other", "Занимается своим", "u-user")]
JOB = {k: {"id": k, "name": n, "icon": i} for k, n, i in JOBS}
ROWS = [("front", "Впереди"), ("mid", "В середине"), ("back", "Сзади")]
ROW = dict(ROWS)

HARD_SKY = ("fog", "heavy", "storm")          # из-за такой погоды «До ближайшего события» останавливается
SKY_ICON = {"clear": "u-sun", "clouds": "u-sun", "overcast": "u-weather", "fog": "u-fog", "light": "u-weather", "heavy": "u-weather", "storm": "u-weather"}
MAX_LEGS, MAX_DAYS = 24, 400


# ---------------------------------------------------------------- чем и с какой скоростью
def goes(go):
    """Как идут: ключ из формы → (вид, темп). Неизвестное — пешком обычным темпом."""
    kind, _, pace = str(go or "").partition(":")
    if kind in ("walk", "ride"):
        return kind, pace if pace in PACE_WORD else "normal"
    if kind == "own" or kind in RIDE:
        return kind, "normal"
    return "walk", "normal"


def go_key(go):
    kind, pace = goes(go)
    return f"{kind}:{pace}" if kind in ("walk", "ride") else kind


def on_foot(go):
    """Пешком, верхом или в повозке: действуют темп, местность и долгие переходы."""
    return goes(go)[0] in ("walk", "ride")


def flying(go):
    return RIDE.get(goes(go)[0], {}).get("kind") == "fly"


def go_name(go, speed=None):
    kind, pace = goes(go)
    if kind == "own":
        return "Своя скорость" + (f", {T.miles_text(speed)} в час" if speed else "")
    if kind in RIDE:
        return RIDE[kind]["name"]
    return ("Пешком" if kind == "walk" else "Верхом или в повозке") + f", {PACE_WORD[pace]} темп"


def go_groups():
    """Списки для выбора «Идут»: [(заголовок, [(ключ, название)])]."""
    paces = [(p, f"{PACE_WORD[p]} темп") for p in ("normal", "fast", "slow")]
    speed = lambda r: f"{r['name']}, {T.miles_text(r['mph'])}/ч"      # noqa: E731
    return [("Пешком", [("walk:" + p, "Пешком, " + t) for p, t in paces]), ("Верхом или в повозке", [("ride:" + p, "Верхом, " + t) for p, t in paces]),
            ("Суда", [(r["id"], speed(r)) for r in RIDE.values() if r["id"].startswith("ship")]),
            ("Летают", [(r["id"], speed(r)) for r in RIDE.values() if r["id"].startswith("fly")]), ("Другое", [("own", "Своя скорость")])]


def usual_hours(go, nums):
    """Сколько часов в день идут, если Мастер не поставил своё: судно с командой плывёт круглые сутки."""
    return RIDE.get(goes(go)[0], {}).get("hours") or nums["day_hours"]


def leg_rate(d, terrain, nums):
    """Миль в час по этой местности."""
    kind, pace = goes(d.get("go"))
    if kind == "own":
        return T.speed_of(d.get("speed")) or nums["pace_normal"]
    if kind in RIDE:
        return RIDE[kind]["mph"]
    t = TERRAIN.get(terrain, TERRAIN["road"])
    mul = 1.0
    if t["slow"]:
        mul *= nums["rough_mul"]
    if t["slow"] == "high":
        mul *= nums["high_mul"]
    return nums["pace_" + pace] / mul


def hours_of(d, nums):
    return max(1, min(24, int(d.get("hours") or usual_hours(d.get("go"), nums))))


def day_hours(d, nums, lost=0, slow=False):
    """Часов настоящего пути за день: без потерянных; галоп прибавляет час быстрого темпа, непогода — вдвое медленнее."""
    left = max(0.0, hours_of(d, nums) - (lost or 0))
    if goes(d.get("go"))[0] == "ride" and d.get("gallop") and left >= 1:
        pace = nums["pace_" + goes(d["go"])[1]]
        left += (2 * nums["pace_fast"] - pace) / pace             # час галопа — вдвое дальше быстрого темпа (Книга игрока, с. 181)
    return left / 2 if slow else left


def times_word(terrain, nums):
    """«вдвое дольше» у местности в списке; без замедления — пусто."""
    t = TERRAIN[terrain]
    if not t["slow"]:
        return ""
    k = nums["rough_mul"] * (nums["high_mul"] if t["slow"] == "high" else 1)
    if k == 1:
        return ""
    return {2: "вдвое", 3: "втрое", 4: "вчетверо"}.get(k, "в " + RN.count_text(k, "раз", "раза", "раз")) + " дольше"


def terrain_options(nums):
    """[(заголовок, [(ключ, «Лес, вдвое дольше»)])] для выбора местности отрезка."""
    name = lambda k: TERRAIN[k]["name"] + (", " + times_word(k, nums) if times_word(k, nums) else "")      # noqa: E731
    return [("По дороге", [(k, name(k)) for k in ROADS]), ("Без дороги", [(k, name(k)) for k in TERRAIN if k not in ROADS])]


# ---------------------------------------------------------------- поиск дороги и встречи
def nav_dc(d, terrain, nums, rough_sea=False):
    """Сл поиска дороги для отрезка с учётом темпа: (Сл, [строки, из чего]) или (None, []) — сбиться нельзя.
    Темп меняет Сл, а не бросок: у игрока в окне бонус из листа, и числа у всех одинаковые."""
    t = TERRAIN.get(terrain, TERRAIN["road"])
    if not t["nav"] or flying(d.get("go")):
        return None, []
    key = ("nav3" if rough_sea else "nav2") if t["nav"] == "sea" else t["nav"]
    dc, why = nums[key], [t["name"].lower() + (", непогода" if key == "nav3" and t["nav"] == "sea" else "") + f" {nums[key]}"]
    if on_foot(d.get("go")) and nums["nav_pace"]:
        pace = goes(d["go"])[1] if d.get("go") else "normal"
        if pace != "normal":
            step = nums["nav_pace"] if pace == "fast" else -nums["nav_pace"]
            dc += step
            why.append(f"{PACE_WORD[pace]} темп {'+' if step > 0 else '−'}{abs(step)}")
    return dc, why


def distance_text(terrain):
    dice = TERRAIN.get(terrain, TERRAIN["road"])["dice"]
    return f"{dice[0]}к{dice[1]} × {dice[2]} фт." if dice else "по видимости"


def distance_ft(terrain, rolled):
    """Выпавшее на костях → футы между сторонами; не влезает в кости — None."""
    dice = TERRAIN.get(terrain, TERRAIN["road"])["dice"]
    if dice is None or not isinstance(rolled, int) or not dice[0] <= rolled <= dice[0] * dice[1]:
        return None
    return rolled * dice[2]


def march(d, nums):
    """Спасброски за часы сверх обычных: [{"hour", "dc"}]. Судам и летунам не нужны."""
    if not on_foot(d.get("go")):
        return []
    usual = nums["day_hours"]
    return [{"hour": h, "dc": nums["march_dc"] + (h - usual) * nums["march_step"]} for h in range(usual + 1, hours_of(d, nums) + 1)]


# ---------------------------------------------------------------- путь
def dist(a, b, geo):
    """Миль между точками (доли картинки). geo — (ширина, высота, миль в пикселе)."""
    w, h, mpp = geo
    return math.hypot((b[0] - a[0]) * w, (b[1] - a[1]) * h) * mpp


def way(at, leg, geo):
    """Ломаная от точки at до конца отрезка: прямая или остаток нарисованной дороги (leg["via"] — её точки от начала отрезка)."""
    end, via = (leg["x"], leg["y"]), [tuple(p) for p in leg.get("via") or []]
    if not via:
        return [tuple(at), end]
    line, best, k = via + [end], None, 0
    for i in range(len(line) - 1):
        (ax, ay), (bx, by) = line[i], line[i + 1]
        ux, uy = (bx - ax) * geo[0], (by - ay) * geo[1]
        t = min(1.0, max(0.0, ((at[0] - ax) * geo[0] * ux + (at[1] - ay) * geo[1] * uy) / (ux * ux + uy * uy or 1)))
        far = math.hypot((at[0] - ax) * geo[0] - ux * t, (at[1] - ay) * geo[1] - uy * t)
        if best is None or far < best - 1e-9:
            best, k = far, i + 1
    return [tuple(at)] + line[k:]


def length(line, geo):
    return sum(dist(p, q, geo) for p, q in zip(line, line[1:]))


def cut(line, far, geo):
    """Первые far миль ломаной: её точки, последняя — где остановились."""
    out = [line[0]]
    for p, q in zip(line, line[1:]):
        step = dist(p, q, geo)
        if step >= far:
            k = far / step if step else 0
            return out + [(p[0] + (q[0] - p[0]) * k, p[1] + (q[1] - p[1]) * k)]
        far -= step
        out.append(q)
    return out


def gone(at, leg, geo):
    """Пройденная часть отрезка вдоль дороги: точки между его началом и at (для следа отряда)."""
    if not leg.get("via"):
        return []
    rest = len(way(at, leg, geo)) - 1                        # столько точек дороги ещё впереди, вместе с концом
    return [list(p) for p in (leg["via"] + [[leg["x"], leg["y"]]])[1:len(leg["via"]) + 1 - rest]]


def leg_miles(start, legs, geo):
    """Мили каждого отрезка маршрута от точки start."""
    out, at = [], start
    for leg in legs:
        out.append(length(way(at, leg, geo), geo))
        at = (leg["x"], leg["y"])
    return out


def go_along(at, leg, legs, hours, d, geo, nums, stop=False):
    """Пройти hours часов от точки at, идя к концу отрезка leg; stop — остановиться у первой же точки маршрута.
    → {"at", "leg", "miles", "used" — часов ушло, "passed" — [(номер пройденной точки, на каком часу)], "done"}."""
    at, left, miles, passed = tuple(at), max(0.0, hours), 0.0, []
    while leg < len(legs):
        end, line = (legs[leg]["x"], legs[leg]["y"]), way(at, legs[leg], geo)
        rate, far = leg_rate(d, legs[leg]["t"], nums), length(line, geo)
        need = far / rate if rate else 0.0
        if need <= left + 1e-9:                       # дошли до точки
            left, miles, at = max(0.0, left - need), miles + far, end
            passed.append((leg, max(0.0, hours) - left))
            leg += 1
            if stop:
                break
            continue
        if left > 0:
            k = left / need
            at = cut(line, far * k, geo)[-1]
            miles, left = miles + far * k, 0.0
        break
    return {"at": [at[0], at[1]], "leg": leg, "miles": miles, "used": max(0.0, hours) - left, "passed": passed, "done": leg >= len(legs)}


def left_days(at, leg, legs, d, geo, nums):
    """Сколько ещё дней идти, если ничего не случится: (дней, часов в последний день)."""
    days, hours = 0, day_hours(d, nums)
    if hours <= 0:
        return 0, 0.0
    while leg < len(legs) and days < MAX_DAYS:
        r = go_along(at, leg, legs, hours, d, geo, nums)
        at, leg, days = r["at"], r["leg"], days + 1
        if r["done"]:
            return days, r["used"] / hours * hours_of(d, nums)
    return days, float(hours_of(d, nums))


def total(start, legs, d, geo, nums):
    """Итог маршрута для окна «Маршрут»: мили, дни, часы последнего дня, минуты до прибытия."""
    miles = sum(leg_miles(start, legs, geo))
    days, last = left_days(start, 0, legs, d, geo, nums)
    return {"miles": miles, "days": days, "last": last, "minutes": int(round(((days - 1) * 24 + last) * 60)) if days else 0}


def seen_after(d, r, hours, geo, nums):
    """Где отряд по мнению игроков после дня пути r (ответ go_along). Сбился отряд или нет, знает только Мастер: фишка
    у игроков проходит обычный день, но не дальше девяти десятых отрезка, пока отряд и правда не дошёл до точки."""
    if r["passed"] or r["done"]:
        return list(r["at"])
    legs, leg, seen = d["legs"], d["leg"], d.get("seen") or d["at"]
    start = d.get("from") or seen
    s = go_along(seen, leg, legs, hours, d, geo, nums)
    near = length(way(start, legs[leg], geo), geo) * .1
    if s["leg"] > leg or length(way(s["at"], legs[leg], geo), geo) < near:
        line = way(seen, legs[leg], geo)
        have = length(line, geo)
        return list(seen) if have <= near or have <= 0 else list(cut(line, have - near, geo)[-1])
    return s["at"]


# ---------------------------------------------------------------- слова
def miles(m):
    """Мили без дробей, а короткие — с десятыми."""
    return T.miles_text(m if 0 < m < 10 and abs(m - round(m)) > .05 else round(m))


def days(n):
    return T.days_text(n)


def sky_word(wx):
    """«ливень» по прогнозу генератора погоды; ясную погоду тоже называем."""
    names = {"clear": "ясно", "clouds": "облачно", "overcast": "пасмурно", "fog": "туман"}
    return names.get(wx["kind"]) or wx["sky_text"].lower()


def sky_short(wx, deep_snow=False):
    """Чем погода мешает — в несколько слов; правила целиком — под «?» в окне дня."""
    out = []
    if wx["kind"] == "fog":
        out.append("почти ничего не видно")
    elif wx["kind"] in ("heavy", "storm"):
        out.append("Восприятие по зрению с помехой")
    if wx["wind"] == "strong":
        out.append("слух и стрельба с помехой")
    if deep_snow:
        out.append("глубокий снег")
    out += ["опасный холод"] if any("холод:" in r for r in wx["rules"]) else ["опасная жара"] if any("жара:" in r for r in wx["rules"]) else []
    return ", ".join(out)


def hours_word(h):
    h = round(h, 1)
    return RN.count_text(int(h) if h == int(h) else h, "час", "часа", "часов")


def date_day(t, cfg):
    return wcal.date_text(t, cfg, year=False)


def numbers(text, lo=1, hi=20, most=40):
    """Числа из поля «12 4, 19»: список или None, если есть не число или число не с той кости."""
    raw = str(text or "").replace(",", " ").replace(";", " ").split()
    if not all(x.isdigit() and lo <= int(x) <= hi for x in raw):
        return None
    return [int(x) for x in raw[:most]]
