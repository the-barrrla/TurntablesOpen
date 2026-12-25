"""Ночлег в поселении — лёгкий вариант образа жизни.

В окне долгого отдыха Мастер отмечает, что отряд ночует в поселении, и выбирает уровень; монеты списываются у отдыхающих
в начале отдыха, с разменом, и возвращаются с отменой. Есть ли поселение, подсказывает карта: последняя точка пути отряда
и место под ней (город, деревня — да; лагерь, подземелье, опасность, сокровище — нет; остальное решает Мастер).

У кого не хватает — решает Мастер по каждому: платит другой герой, уровень ниже или бесплатно. В минус не уходит никто:
правило целиком в plan().

Одна ночь — одна оплата. Ночь (от полудня до полудня) считается по часам мира: night_of(). У героя в состоянии остаётся
lodging = {"night": последняя оплаченная ночь, "n": сколько ночей подряд оплачено, "level"}; оплаченная ночь второй раз
не списывается. «Простой», когда появится, должен ставить ту же отметку на свои дни: mark(st, ночь, уровень, n).
Без календаря отметки нет.

LEVELS — единственный список уровней на сайте: его же показывает справочник (rules_screen.py). Цены — числа правил кампании
(turntables/rule_nums.py, life_…): levels(nums), price(nums); без nums — книга.
Подключение: install(app_module) в конце app.py, до rest_night.
"""
import json
import math

from turntables import money

# (ключ, название, цена за сутки в медных, что это)
LEVELS = [("wretched", "Нищенский", 0, "улица и подаяние"), ("squalid", "Убогий", 10, "угол в трущобах"),
          ("poor", "Бедный", 20, "общая комната, похлёбка"), ("modest", "Скромный", 100, "своя комната, простая еда"),
          ("comfortable", "Комфортный", 200, "хороший постоялый двор"), ("wealthy", "Богатый", 400, "лучшие комнаты, слуги"),
          ("aristo", "Аристократический", 1000, "особняк и приёмы")]
NAME = {k: n for k, n, _, _ in LEVELS}
PRICE = {k: cp for k, _, cp, _ in LEVELS}
SETTLED = {"city": True, "village": True, "port": True, "camp": False, "dungeon": False, "ruins": False, "danger": False, "treasure": False}   # остальные виды мест — неясно
NEAR = .04          # доля ширины карты: ближе — отряд в этом месте (то же число в static/campmap.js)


def levels(nums=None):
    """LEVELS с ценами кампании."""
    return LEVELS if nums is None else [(k, n, round(nums["life_" + k] * 100), s) for k, n, _, s in LEVELS]


def price(nums=None):
    return {k: cp for k, _, cp, _ in levels(nums)}


def cp_text(cp):
    """Цена словами: «1 зм 5 см»."""
    parts = [f"{n} {name}" for n, name in ((cp // 100, "зм"), (cp % 100 // 10, "см"), (cp % 10, "мм")) if n]
    return " ".join(parts) or "—"


def prices(nums=None):
    """[(число правил, цена словами)] — для таблицы ширмы."""
    return [("life_" + k, ("от " if k == "aristo" and cp else "") + cp_text(cp)) for k, _, cp, _ in levels(nums)]


def table(nums=None):
    """Уровни и цены для справочника: [("Убогий", "1 см"), …]."""
    return [(NAME[k[5:]], text) for k, text in prices(nums)]


def night_of(wt):
    """Номер ночи: сутки от полудня до полудня."""
    return None if wt is None else (wt - 720) // 1440


def paid(st, night):
    m = st.get("lodging")
    return bool(m and night is not None and m["night"] - m["n"] < night <= m["night"])


def mark(st, night, level, n=1):
    """Оплачены n ночей подряд, последняя — night."""
    if night is not None:
        st["lodging"] = {"night": night, "n": n, "level": level}


def install(a):
    get_db = a.get_db

    def place(cid):
        """Где отряд сейчас: {"title", "kind_name", "settled": True | False | None} или None — на карте не отмечен. Только для Мастера."""
        db = get_db()
        p = db.execute("SELECT p.*, m.w, m.h FROM map_path p JOIN campaign_maps m ON m.id = p.map_id WHERE m.campaign_id = ?"
                       " ORDER BY p.id DESC LIMIT 1", (cid,)).fetchone()
        if p is None:
            return None
        spots = db.execute("SELECT * FROM map_places WHERE map_id = ?", (p["map_id"],)).fetchall()
        dist = lambda s: math.hypot(s["x"] - p["x"], (s["y"] - p["y"]) * p["h"] / max(1, p["w"]))      # noqa: E731
        label = p["label"].strip().casefold()
        spot = next((s for s in spots if label and s["title"].strip().casefold() == label), None) \
            or min((s for s in spots if dist(s) < NEAR), key=dist, default=None)
        if spot is None:
            return {"title": p["label"], "kind_name": "", "settled": None} if p["label"] else None
        return {"title": spot["title"], "kind_name": a.MAP_KINDS.get(spot["kind"], a.MAP_KINDS["poi"])[0].lower(), "settled": SETTLED.get(spot["kind"])}

    def last_level(cid, title):
        """Уровень, который брали в этом же месте в прошлый раз."""
        for r in get_db().execute("SELECT data FROM rests WHERE campaign_id = ? AND kind = 'long' ORDER BY id DESC LIMIT 30", (cid,)):
            lod = json.loads(r["data"] or "{}").get("lodging") or {}
            if lod.get("place") == title and lod.get("level") in NAME:
                return lod["level"]
        return ""

    def view(cid, chars):
        """Строка «Ночлег» в окне отдыха."""
        wt = get_db().execute("SELECT world_time FROM campaigns WHERE id = ?", (cid,)).fetchone()["world_time"]
        where, heroes = place(cid), []
        for ch in chars:
            if ch["status"] == "alive":
                st = a.load_char_state(ch["id"])
                heroes.append({"id": ch["id"], "n": ch["name"], "cp": money.total(st["coins"]), "paid": paid(st, night_of(wt))})
        return {"place": where, "town": bool(where and where["settled"]), "last": last_level(cid, where["title"]) if where else "",
                "levels": [{"id": k, "n": n, "cp": cp, "s": s, "price": price_text(k, cp)} for k, n, cp, s in levels(a.campaign_rules(cid)["nums"])], "heroes": heroes}

    def price_text(level, cp):
        return "бесплатно" if not cp else ("от " if level == "aristo" else "") + a.coins_value_text(cp)

    def plan(cid, chars, form, snap):
        """Списывает ночлег с отдыхающих. → ({"level", "place"} для записи отдыха или None, строки лога, ошибка). Ошибка — не списано ничего."""
        level = form.get("lodging")
        if not form.get("town") or level not in NAME:
            return None, [], ""
        table_ = levels(a.campaign_rules(cid)["nums"])
        prices_ = {k: cp for k, _, cp, _ in table_}
        price = prices_[level]
        if level == "aristo":
            gp = str(form.get("aristo_gp") or "")
            price = max(price, min(10 ** 6, int(gp) if gp.isdecimal() else 0) * 100)
        wt = get_db().execute("SELECT world_time FROM campaigns WHERE id = ?", (cid,)).fetchone()["world_time"]
        night = night_of(wt)
        crowd = {ch["id"]: ch for ch in a.load_characters("c.campaign_id = ?", (cid,)) if ch["status"] == "alive"}
        states = {i: a.load_char_state(i) for i in {*crowd, *(ch["id"] for ch in chars)}}
        own, others, lines = [], [], []             # [(кто платит, за кого, уровень, цена)]
        for ch in chars:
            i, purse, how = ch["id"], money.total(states[ch["id"]]["coins"]), form.get(f"pay_{ch['id']}") or ""
            if paid(states[i], night):
                lines.append(f"{ch['name']}: ночлег уже оплачен")
            elif purse >= price:
                own.append((i, i, level, price))
            elif how == "free":
                own.append((i, i, level, 0))
            elif how.startswith("pc:") and how[3:].isdigit() and int(how[3:]) in crowd and int(how[3:]) != i:
                others.append((int(how[3:]), i, level, price))
            else:           # уровень ниже: выбранный или лучший, на который хватает
                fits = sorted((k for k, _, cp, _ in table_ if cp <= purse and cp < price), key=prices_.get)
                if not fits:            # в кампании нет ничего дешевле: эту ночь — бесплатно
                    own.append((i, i, level, 0))
                    continue
                lower = how[4:] if how.startswith("lvl:") and how[4:] in fits else fits[-1]
                own.append((i, i, lower, prices_[lower]))
        names, touched = {ch["id"]: ch["name"] for ch in [*crowd.values(), *chars]}, set()
        for payer, guest, lv, cp in own + others:
            left = money.pay(states[payer]["coins"], cp)
            if left is None:
                return None, [], f"{names[payer]}: не хватает монет на ночлег за других. Отдых не начат."
            states[payer]["coins"] = left
            if price:           # и бесплатный ночлег улажен: та же ночь второй раз ничего не попросит
                mark(states[guest], night, lv)
                touched |= {payer, guest}
            cost = a.coins_value_text(cp) if cp else ""
            lines.append(f"{names[payer]}: ночлег «{NAME[lv]}»" + (f" за другого героя ({names[guest]})" if payer != guest else "")
                         + (f", −{cost}" if cp else ", бесплатно"))
        for i in touched:
            snap.char(i)
            a.save_char_state(i, states[i])
        where = place(cid)
        return {"level": level, "place": where["title"] if where else ""}, lines, ""

    a.lodging_plan, a.lodging_place = plan, place
    a.app.jinja_env.globals.update(lodging_view=view, LODGING_NAME=NAME)
