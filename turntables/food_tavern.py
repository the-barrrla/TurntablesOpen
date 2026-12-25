"""Меню таверны для игроков: свои блюда, цены, качество и сытость. Сама таверна (название, хозяин, слухи) —
turntables/generators.py; меню к ней собирает kitchen(), Мастер правит строки и открывает его. Игрок заказывает на «Отряде»: деньги
списываются из кошелька героя, съеденное идёт в сегодняшний день (turntables/food.py), «С собой» — в сумку.

Цены — правила этого сайта: простое блюдо 1–2 см, обычное 2–4, хорошее 4–8, отличное от 2 зм (Книга игрока, глава 5: скромная еда 3 см в день,
богатая 8 см); харчевня вдвое дешевле, гостиница втрое дороже. Сытость не зависит от цены: хороший обед — больше половины нормы.

Хранится: taverns.data — {"rows": [{"n", "i", "q", "cp", "pts", "days", "drink", "tag"}]}; days — сколько хранится с собой, 0 — с собой не дают.
"""
import json
import random
import re

from flask import abort, flash, jsonify, redirect, render_template, request, url_for

from turntables import food_rules as R
from turntables import money

SCHEMA = """
CREATE TABLE IF NOT EXISTS taverns (               -- меню таверн для игроков (turntables/food_tavern.py)
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    open INTEGER NOT NULL DEFAULT 0,
    data TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL
);
"""
# (блюдо, значок, качество, цена в медных обычной таверны, сытость, дней с собой, пометка)
KITCHEN = [
    ("Каша с салом и чесноком", "bowl", 1, 10, 5, 0, "Завтрак"), ("Яичница с луком", "egg", 2, 20, 4, 0, "Завтрак"),
    ("Блины со сметаной", "bowl", 2, 25, 5, 0, "Завтрак"), ("Творог с мёдом", "honey", 3, 40, 4, 0, "Завтрак"),
    ("Хлеб с сыром", "cheese", 1, 15, 4, 3, ""), ("Бобовая похлёбка", "soup", 1, 12, 5, 0, ""), ("Луковый суп с гренками", "soup", 2, 25, 4, 0, ""),
    ("Похлёбка из речной рыбы", "soup", 2, 25, 5, 0, ""), ("Тушёная капуста с колбасками", "sausage", 2, 30, 6, 0, ""),
    ("Жаркое из кабана с репой", "meat", 2, 40, 7, 0, ""), ("Мясной пирог", "pie", 2, 30, 6, 3, ""), ("Пирог с яблоками", "pie", 2, 25, 4, 4, ""),
    ("Кровяная колбаса", "sausage", 1, 20, 5, 4, ""), ("Курица на вертеле", "meat", 3, 50, 8, 0, ""), ("Щука, запечённая с травами", "fish", 3, 60, 6, 0, ""),
    ("Бараньи рёбра в пряностях", "meat", 3, 70, 8, 0, ""), ("Грибы в сливках", "mushroom", 3, 45, 4, 0, ""), ("Медовый пряник", "cake", 3, 40, 3, 20, ""),
    ("Оленина в винном соусе", "meat", 4, 200, 8, 0, ""), ("Фазан, запечённый в меду", "meat", 4, 220, 8, 0, ""), ("Форель с миндалём", "fish", 4, 200, 6, 0, ""),
    ("Торт с лесными ягодами", "cake", 4, 200, 5, 3, "")]
DRINKS = [("Кружка эля", "mug", 1, 4, 1), ("Кружка сидра", "mug", 2, 6, 1), ("Кувшин столового вина", "wine", 2, 20, 1), ("Травяной чай", "tea", 1, 2, 0),
          ("Козье молоко", "mug", 2, 3, 2), ("Горячее вино с пряностями", "wine", 3, 30, 1), ("Бокал выдержанного вина", "wine", 4, 200, 1)]
LEVEL_Q = {"poor": (1, 2), "normal": (1, 3), "rich": (2, 4)}                # какое качество подают
SIZE = {"poor": 4, "normal": 6, "rich": 7}
ICON_BY = [(re.compile(rx, re.I), i) for rx, i in (("пирог|лепёшк", "pie"), ("похлёбк|суп|рагу|уха", "soup"), ("каша", "bowl"), ("рыб|щук|форел", "fish"),
           ("гриб", "mushroom"), ("капуст|колбас", "sausage"), ("вин|настойк", "wine"), ("чай", "tea"), ("эль|сидр|медовух|квас|стаут|пиво|молоко", "mug"),
           ("сыр", "cheese"), ("хлеб", "bread"), ("торт|пряник", "cake"), ("яйц|яичн", "egg"), ("кур|жарк|мяс|кабан|олен|фазан|рёбр", "meat"))]
MONEY_RX = re.compile(r"(\d+(?:[.,]\d+)?)\s*(пм|зм|эм|см|мм)", re.I)
COIN = {"пм": 1000, "зм": 100, "эм": 50, "см": 10, "мм": 1}
MAX_ROWS = 40


def icon_of(name):
    return next((i for rx, i in ICON_BY if rx.search(name)), "bowl")


def cp_of(text):
    """«3 см 5 мм» → 35; просто число — медные; пусто или не цена — None."""
    text = " ".join(str(text or "").split())
    if text.isdigit():
        return min(10**7, int(text))
    got = MONEY_RX.findall(text)
    return min(10**7, round(sum(float(n.replace(",", ".")) * COIN[c.lower()] for n, c in got))) if got else None


def kitchen(level, seed, dish=None, drink=None):
    """Меню заведения: блюдо дня и напиток дома (их строки из таблиц таверны: (название, цена в медных)), дальше — кухня по качеству.
    Завтрак есть всегда; то же зерно — то же меню."""
    from turntables import generators as G
    rng, (lo, hi), pct = random.Random(f"kitchen{seed}"), LEVEL_Q[level], G.TAVERN_LEVEL[level][1]
    cost = lambda cp, q: cp if q >= R.FINE and pct > 0 else G.adjust(cp, pct)          # noqa: E731 — отличное и так стоит золотых
    out = []
    if dish:
        q = min(hi, max(lo, 1 if dish[1] <= 15 else 2 if dish[1] < 40 else 3))
        out.append({"n": dish[0], "i": icon_of(dish[0]), "q": q, "cp": cost(dish[1], q), "pts": 5 + q, "days": 0, "drink": 0, "tag": "Блюдо дня"})
    fit = [x for x in KITCHEN if lo <= x[2] <= hi]
    first = rng.choice([x for x in fit if x[6] == "Завтрак"])
    rest = [x for x in fit if x is not first]
    rng.shuffle(rest)
    rest.sort(key=lambda x: x[6] == "Завтрак")
    picked = [first] + rest[:SIZE[level] - 1]
    for n, i, q, cp, pts, days, tag in sorted(picked, key=lambda x: (x[6] != "Завтрак", x[3])):
        out.append({"n": n, "i": i, "q": q, "cp": cost(cp, q), "pts": pts, "days": days, "drink": 0, "tag": tag})
    if drink:
        q = min(hi, max(lo, 2 if drink[1] < 20 else 3))
        out.append({"n": drink[0], "i": icon_of(drink[0]) if icon_of(drink[0]) != "bowl" else "mug", "q": q, "cp": cost(drink[1], q), "pts": 1, "days": 0, "drink": 1, "tag": "Напиток дома"})
    pour = [x for x in DRINKS if lo <= x[2] <= hi]
    for n, i, q, cp, pts in sorted(rng.sample(pour, min(2, len(pour))), key=lambda x: x[3]):
        out.append({"n": n, "i": i, "q": q, "cp": cost(cp, q), "pts": pts, "days": 0, "drink": 1, "tag": ""})
    return out


def clean_rows(f):
    """Строки меню из формы (templates/_tavern_rows.html). → (строки, ошибка)."""
    out = []
    for k in f.getlist("row")[:MAX_ROWS]:
        name = " ".join((f.get(f"n{k}") or "").split())[:120]
        if not name:
            continue
        cp = cp_of(f.get(f"cp{k}"))
        if cp is None:
            return [], f"«{name}»: цена пишется так: 3 см 5 мм."
        ic = f.get(f"i{k}") or ""
        out.append({"n": name, "i": ic if re.fullmatch(r"[a-z0-9-]{1,40}", ic) else icon_of(name), "q": R._num(f.get(f"q{k}"), 1, 4, 2), "cp": cp, "pts": R._num(f.get(f"p{k}"), 0, 99),
                    "days": R._num(f.get(f"d{k}"), 0, 999), "drink": int(bool(f.get(f"w{k}"))), "tag": " ".join((f.get(f"t{k}") or "").split())[:40]})
    return out, "" if out else "В меню нет ни одного блюда."


def install(a):
    from turntables import generators as G
    app, get_db = a.app, a.get_db

    def rows_of(t):
        try:
            return json.loads(t["data"] or "{}").get("rows") or []
        except (ValueError, AttributeError):
            return []

    def get(tid):
        t = get_db().execute("SELECT * FROM taverns WHERE id = ?", (tid,)).fetchone()
        if t is None:
            abort(404)
        return t

    def opened(cid):
        """Открытая таверна кампании: она у отряда одна."""
        return get_db().execute("SELECT * FROM taverns WHERE campaign_id = ? AND open = 1 ORDER BY id DESC LIMIT 1", (cid,)).fetchone()

    def buyers(cid):
        """За кого можно заказать: игроку — свои живые герои, Мастеру — все."""
        me = a.current_user()["id"]
        return [ch for ch in a.load_characters("c.campaign_id = ?", (cid,), everyone=True) if ch["status"] == "alive" and (a.is_admin() or ch["owner_id"] == me)]

    def open_menu(t):
        get_db().execute("UPDATE taverns SET open = (id = ?) WHERE campaign_id = ?", (t["id"], t["campaign_id"]))
        for ch in a.load_characters("c.campaign_id = ?", (t["campaign_id"],), everyone=True):
            if ch["status"] == "alive" and ch["owner_id"] and ch["owner_id"] != a.current_user()["id"]:
                get_db().execute("INSERT INTO toasts (user_id, text, url, created_at) VALUES (?, ?, ?, ?)",
                                 (ch["owner_id"], f"{t['title']}: меню открыто", url_for("party", cid=t["campaign_id"]) + "#tavern", a.now()))

    # ------------------------------------------------------------------ Мастер
    @app.route("/campaign/<int:cid>/taverns", methods=["GET", "POST"])
    @a.admin_required
    def taverns(cid):
        """Меню таверн кампании; POST — новое (со страницы генератора или пустое)."""
        c = a.get_campaign(cid)
        if request.method == "GET":
            rows = get_db().execute("SELECT * FROM taverns WHERE campaign_id = ? ORDER BY open DESC, id DESC", (cid,)).fetchall()
            return render_template("taverns.html", c=c, taverns=[dict(t, n=len(rows_of(t))) for t in rows])
        rows, err = clean_rows(request.form)
        if err:
            flash(err, "error")
            return redirect(request.form.get("back") if (request.form.get("back") or "").startswith("/campaign/") else url_for("taverns", cid=cid))
        title = " ".join((request.form.get("title") or "").split())[:120] or "Таверна"
        tid = get_db().execute("INSERT INTO taverns (campaign_id, title, data, created_at) VALUES (?, ?, ?, ?)",
                               (cid, title, json.dumps({"rows": rows}, ensure_ascii=False), a.now())).lastrowid
        if request.form.get("open"):
            open_menu(get(tid))
            a.bump(cid)
            flash(f"{title}: меню открыто игрокам.", "ok")
        get_db().commit()
        return redirect(url_for("tavern_page", tid=tid))

    @app.route("/tavern/<int:tid>", methods=["GET", "POST"])
    @a.admin_required
    def tavern_page(tid):
        """Меню одной таверны: правка строк, открыть, закрыть, удалить."""
        t, db = get(tid), get_db()
        c = a.get_campaign(t["campaign_id"])
        if request.method == "GET":
            return render_template("tavern.html", c=c, t=t, rows=[dict(x, price=G.price_text(x["cp"])) for x in rows_of(t)])
        act = request.form.get("act") or "save"
        if act == "delete":
            db.execute("DELETE FROM taverns WHERE id = ?", (tid,))
            a.bump(c["id"])
            db.commit()
            return redirect(url_for("taverns", cid=c["id"]))
        if act == "close":
            db.execute("UPDATE taverns SET open = 0 WHERE id = ?", (tid,))
        else:
            rows, err = clean_rows(request.form)
            if err:
                flash(err, "error")
                return redirect(url_for("tavern_page", tid=tid))
            title = " ".join((request.form.get("title") or "").split())[:120] or t["title"]
            db.execute("UPDATE taverns SET title = ?, data = ? WHERE id = ?", (title, json.dumps({"rows": rows}, ensure_ascii=False), tid))
            if act == "open":
                open_menu(get(tid))
            flash(f"{title}: меню открыто игрокам." if act == "open" else "Меню сохранено.", "ok")
        a.bump(c["id"])
        db.commit()
        return redirect(url_for("tavern_page", tid=tid))

    # ------------------------------------------------------------------ игроки
    def table_of(cid):
        """(настройки еды, едоки по ключу, кого угощают): угощают тех, кто ест, кроме тайного героя."""
        c = a.food_ctx(cid)
        people = {e["key"]: e for e in a.food_eaters(c)}
        return c, people, [e for e in people.values() if not e["skip"] and not e.get("secret")]

    def payload(cid):
        t = opened(cid)
        if t is None:
            return {"open": False}
        c, people, guests = table_of(cid)
        heroes = []
        for ch in buyers(cid):
            e, st = people.get(f"pc:{ch['id']}"), a.load_char_state(ch["id"])
            cp = money.total(st["coins"])
            heroes.append({"id": ch["id"], "name": ch["name"], "cp": cp, "purse": G.price_text(cp) if cp else "пусто", "ate": e["ate"] if e else 0})
        icons = a.asset("item-icons.svg")
        counted = c.on and c.rules["mode"] != "rations"
        return {"open": True, "id": t["id"], "title": t["title"], "url": url_for("tavern_order", tid=t["id"]), "heroes": heroes, "guests": len(guests), "norm": c.norm if counted else 0,
                "quality": c.rules["quality"], "edit": url_for("tavern_page", tid=t["id"]) if a.is_admin() else "",
                "rows": [dict(x, i=f"{icons}#it-{x['i']}", price=G.price_text(x["cp"]) if x["cp"] else "даром", go=R.days_text(x["days"]) if x["days"] else "") for x in rows_of(t)]}

    @app.route("/campaign/<int:cid>/tavern.json")
    @a.login_required
    def tavern_json(cid):
        a.get_campaign(cid)
        if a.is_spectator() or not a.can_see_campaign(cid):
            abort(403)
        return jsonify(payload(cid))

    @app.route("/tavern/<int:tid>/order", methods=["POST"])
    @a.login_required
    def tavern_order(tid):
        """Заказ: row, n, cp, name — номер строки, сколько, цена и блюдо, которые видел игрок; go — номера «С собой»; treat — угостить отряд."""
        t, f = get(tid), request.form
        cid = t["campaign_id"]
        if a.is_spectator() or not a.can_see_campaign(cid):
            abort(403)
        ch = next((x for x in buyers(cid) if x["id"] == f.get("hero", type=int)), None)
        if ch is None:
            abort(403)

        def stop(text):
            get_db().rollback()
            return jsonify(ok=False, error=text, tavern=payload(cid)), 409

        if not t["open"]:
            return stop("Таверна уже закрыта.")
        try:
            cart = [(int(i), int(n), int(cp)) for i, n, cp in zip(f.getlist("row"), f.getlist("n"), f.getlist("cp"), strict=True)]
        except ValueError:
            abort(400)
        rows, treat, go = rows_of(t), bool(f.get("treat")), {int(x) for x in f.getlist("go") if x.isdigit()}
        if not cart or any(not 0 <= i < len(rows) or not 1 <= n <= 50 for i, n, _ in cart) or len({i for i, _, _ in cart}) != len(cart):
            return stop("Выберите, что заказать.")
        names = f.getlist("name") or [rows[i]["n"] for i, _, _ in cart]
        if any(rows[i]["cp"] != cp for i, _, cp in cart) or [rows[i]["n"] for i, _, _ in cart] != names:       # строки меню могли сдвинуться
            return stop("Меню изменилось. Проверьте заказ.")
        c, people, guests = table_of(cid)
        me = people.get(f"pc:{ch['id']}")
        eats = guests if treat else [me] if me else []
        total = sum(rows[i]["cp"] * n for i, n, _ in cart) * (len(eats) if treat else 1)
        st = a.load_char_state(ch["id"])
        left = money.pay(st["coins"], total)
        if left is None:
            return stop(f"Не хватает {G.price_text(total - money.total(st['coins']))}.")
        snap, notes = a.Snapshot().char(ch["id"]), []
        st["coins"] = {**st["coins"], **left}
        a.save_char_state(ch["id"], st)
        here = [(rows[i], n) for i, n, _ in cart if treat or i not in go or not rows[i]["days"]]
        away = [(rows[i], n) for i, n, _ in cart if not treat and i in go and rows[i]["days"]]
        pts, fine = sum(x["pts"] * n for x, n in here), sum(x["pts"] * n for x, n in here if x["q"] >= R.FINE)
        if c.on and pts and c.rules["mode"] != "rations":
            for e in eats:
                a.food_feed(c, e, pts, fine, snap, notes)
        elif c.on and pts >= c.norm / 2:                       # рационы по книге: обед в таверне — рацион этого дня
            for e in eats:
                a.food_feed(c, e, min(R.NORM, pts), 0, snap, notes)
        for x, n in away:
            data = {"food": {"pts": x["pts"], "days": x["days"], "q": x["q"]}, "ico": x["i"], c.made: int(c.now)}
            top = get_db().execute("SELECT COALESCE(MAX(sort), 0) + 1 FROM items WHERE owner_kind = 'pc' AND owner_id = ?", (ch["id"],)).fetchone()[0]
            iid = get_db().execute("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, ?, 'gear', ?, 0.5, ?, ?, ?)",
                                   (ch["id"], x["n"], n, json.dumps(data, ensure_ascii=False), top, a.now())).lastrowid
            snap._add(f"item:{iid}", None)
        what = ", ".join(x["n"] + (f" ×{n}" if n > 1 else "") for x, n in [(rows[i], n) for i, n, _ in cart])
        text = f"🍲 {ch['name']}: " + (f"угощение для отряда, {G.price_text(total)}. " if treat else f"заказ в таверне, {G.price_text(total)}. " if total else "заказ в таверне. ") + what
        secret = bool(me and me.get("secret"))
        a.log_event(cid, text, kind="item", undo=snap.dump(), private_to=ch["owner_id"] if secret else None, gm_only=secret and ch["owner_id"] is None)
        for line in notes:
            who = next((e for e in eats if line.startswith(e["name"] + ":")), None)
            a.log_event(cid, line, kind="item", private_to=who["owner"] if who else None, gm_only=not (who and who["owner"]))
        a.bump(cid)
        get_db().commit()
        return jsonify(ok=True, message="Угощение на столе." if treat else "Заказ на столе." if here else "С собой: в сумке.", tavern=payload(cid))

    def chip(cid):
        """Плашка у часов «Отряда»: таверна открыта."""
        t = opened(cid) if not a.is_spectator() else None
        return {"id": t["id"], "title": t["title"]} if t else None

    app.jinja_env.globals.update(tavern_chip=chip, tavern_quality=R.QUALITY)
