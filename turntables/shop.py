"""Лавка торговца: окно Мастера, окно игрока и витрина на телевизоре.

Мастер собирает лавку вручную, наполняет из справочника или переносит из генератора (generators.py → gen_shop), ставит цены и
открывает отряду. Игрок складывает корзину и платит с разменом (money.py), вещи ложатся в сумку. Продажа: игрок предлагает вещь,
Мастер называет цену и принимает или отказывает; до согласия вещь остаётся у героя. Торгуются словами: Мастер просто меняет цену.
Случайный магический предмет: Мастер вписывает к100, видит, что выпало (?roll= в адресе окна), и только «Положить» ставит его на прилавок.

Как хранится. shops — лавка (draft | open | closed | gone; удаление мягкое, иначе «Отменить» не вернула бы продажу).
shop_goods — товар: base — цена справочника, price — цена, которую поставил Мастер (наценка её не меняет), qty — сколько было
выставлено (NULL — без счёта), per — сколько штук в одной покупке (стрелы по 20). shop_sales — проданное и купленное, строка на
товар. Остаток = qty − продано, поэтому отмена покупки убирает строку продажи и не трогает цену, которую Мастер поменял позже.
shop_offers — что игроки предлагают торговцу.

Цена магического и неопознанного (решение Мастера 20.12.2026): игрок видит её, только если её поставил Мастер (price); иначе «цену
назовёт торговец» и купить нельзя. Всё, что уходит игрокам и на телевизор, собирает pub() — из item_public_data, без цен книги.

Подключение: install(app_module) в конце app.py, после afflictions и poisons (яды на прилавке).
"""
import json
import re
from datetime import datetime
from types import SimpleNamespace

from flask import abort, flash, g, redirect, render_template, request, url_for
from werkzeug.datastructures import MultiDict

from turntables import generators as G
from turntables import inventory, items_plus, loot_cards, magic_items, magic_prices, money, packs
from turntables import poisons_data as P

SCHEMA = """
CREATE TABLE IF NOT EXISTS shops (                 -- лавка торговца
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    title       TEXT NOT NULL,
    status      TEXT NOT NULL DEFAULT 'draft',     -- draft | open | closed | gone
    markup      INTEGER NOT NULL DEFAULT 0,        -- наценка на всё, %
    tv          INTEGER NOT NULL DEFAULT 1,        -- показывать на телевизоре, пока открыта
    created_at  TEXT NOT NULL,
    opened_at   TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS shops_campaign ON shops (campaign_id, status);
CREATE TABLE IF NOT EXISTS shop_goods (            -- товар на прилавке
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    shop_id INTEGER NOT NULL REFERENCES shops(id) ON DELETE CASCADE,
    name    TEXT NOT NULL,                         -- как видят игроки
    kind    TEXT NOT NULL,
    weight  REAL NOT NULL DEFAULT 0,
    data    TEXT NOT NULL DEFAULT '{}',            -- как у предмета: вместе с тайным, игрокам только через pub()
    base    INTEGER,                               -- цена справочника в медных
    price   INTEGER,                               -- цена, которую поставил Мастер
    per     INTEGER NOT NULL DEFAULT 1,
    qty     INTEGER,                               -- выставлено; NULL — без счёта
    sort    INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS shop_goods_shop ON shop_goods (shop_id, sort);
CREATE TABLE IF NOT EXISTS shop_sales (            -- купленное у торговца и проданное ему
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    shop_id      INTEGER NOT NULL,
    deal         TEXT NOT NULL,                    -- одна покупка — одна метка на все строки
    kind         TEXT NOT NULL,                    -- buy | sell
    good_id      INTEGER,
    character_id INTEGER,
    name         TEXT NOT NULL,
    qty          INTEGER NOT NULL,
    cp           INTEGER NOT NULL,
    created_at   TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS shop_sales_shop ON shop_sales (shop_id, good_id);
CREATE TABLE IF NOT EXISTS shop_offers (           -- вещь, которую герой предлагает торговцу
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    shop_id      INTEGER NOT NULL,
    character_id INTEGER NOT NULL,
    item_id      INTEGER NOT NULL,
    name         TEXT NOT NULL,
    qty          INTEGER NOT NULL,
    status       TEXT NOT NULL DEFAULT 'open',     -- open | sold | refused | withdrawn
    cp           INTEGER,
    created_at   TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS shop_offers_shop ON shop_offers (shop_id, status);
"""
UNDO_TABLES = ("shop_sales", "shop_offers")        # что «Отменить» умеет возвращать (app.restore_snapshot)
MARKUP = (-90, 500)
MAX_CP = 10 ** 9
MAX_GOODS = 400
TV_FEED = 6 * 60          # сколько секунд покупка держится в строке на телевизоре
TS = "%Y-%m-%d %H:%M:%S"
VEIL = "Мутный флакон"    # под каким именем яд, которого отряд не знает, ложится на прилавок
GROUPS = [("special", "Особые товары", "u-magic"), ("weapon", "Оружие", "u-combat"), ("armor", "Доспехи и щиты", "u-shield"), ("ammo", "Боеприпасы", "u-combat"),
          ("consumable", "Зелья и расходники", "u-potion"), ("tool", "Инструменты", "u-wrench"), ("gear", "Снаряжение", "u-backpack"),
          ("treasure", "Ценности", "u-gem"), ("other", "Другое", "u-chest")]
ICONS = {**packs.ICONS, "other": "u-chest"}
# значок по названию: иначе вся полка снаряжения — одинаковые рюкзаки. Первое совпадение с начала слова
LOOKS = [(re.compile(r"\b(?:" + rx + ")", re.I), ic) for rx, ic in (
    ("игральн|шахмат|ставка", "u-dice"), ("вер[её]вк", "u-swirl"), ("книг|футляр", "u-book"), ("бумага|пергамент|свит|карт[аы]", "u-scroll"), ("чернил|перо|каллиграф|фальсиф|мел\\b|сургуч", "u-quill"),
    ("факел|свеч|ламп|фонар", "u-torch"), ("трутниц|масло|алхимический огонь|котел", "u-flame"), ("замок|кандал|цеп[ьи]", "u-lock"), ("воровск", "u-door"),
    ("бочк|сундук|корзин|ведро", "u-chest"), ("колокол|свист", "u-bell"), ("костюм|одежд|ряса|грим", "u-user"), ("спальник|одеяло", "u-moon"), ("палатк", "u-home"),
    ("лестниц|лазан|кошка|блок и", "u-elevation"), ("шест|весы|сч[её]ты|плотник", "u-ruler"), ("капкан|колючк|шип", "u-trap"), ("песочн", "u-hourglass"), ("подзорн|увелич|зеркал", "u-eye"),
    ("бутыл|фляг|кувшин|бурдюк|флакон|духи|пивовар|алхимик|стеклодув", "u-potion"), ("отравит", "u-poison"), ("целит|травник", "u-heart"), ("рацион|столов|повар|рыбол", "u-rest-short"),
    ("друид|травник", "u-leaf"), ("священн|фокусиров|компонент", "u-magic"), ("ювелир|печатк", "u-gem"), ("картограф|навигатор|исследоват|путешест", "u-compass"),
    ("волынк|барабан|цимбал|флейт|лютн|лир[аы]|рожок|шалме|виол", "u-sound"), ("художник", "u-palette"), ("молот|кирк|лом|лопат|шлямбур|таран|точил", "u-wrench"), ("кошель|металлическ", "u-coins"))]
PRICE_RX = re.compile(r"(\d[\d\s]*(?:[.,]\d+)?)\s*(пм|зм|эм|см|мм)?", re.I)
WORTH_RX = re.compile(r"(\d[\d\s]*)\s*зм")


class Stop(Exception):
    """Действие нельзя выполнить; текст — человеку."""


def jload(raw):
    try:
        d = json.loads(raw or "{}")
    except (TypeError, ValueError):
        d = {}
    return d if isinstance(d, dict) else {}


def dumps(d):
    return json.dumps(d, ensure_ascii=False)


def words(v, n=100):
    return " ".join(str(v or "").split())[:n]


def read_price(text):
    """«12 зм 5 см», «0,5», «300» (число без монеты — золотые) → медные; пусто — None; непонятное — Stop."""
    text = words(text, 60)
    if not text:
        return None
    left, cp = text, 0
    for m in PRICE_RX.finditer(text):
        cp += float("".join(m[1].split()).replace(",", ".")) * G.CP[(m[2] or "зм").lower()]
        left = left.replace(m[0], "", 1)
    if left.strip(" ,.+и") or not 0 <= cp <= MAX_CP:
        raise Stop(f"Не понимаю цену «{text}». Напишите, например: 12 зм 5 см.")
    return int(cp + .5)


def secret(kind, data):
    """Цену такой вещи игрок узнаёт только от Мастера: магическая или неопознанная. Проклятие сюда не входит: иначе оно выдало бы себя."""
    srd = data.get("srd")
    entry = inventory.GEAR.get(srd) or inventory.WEAPONS.get(srd) or inventory.ARMOR.get(srd) if srd else None
    return bool(data.get("unid") or data.get("magic") or data.get("rarity") or kind == "magic" or magic_prices.is_magic(entry))


def price_of(good, markup):
    """Цена за одну покупку в медных или None — «цену назовёт торговец»."""
    if good["price"] is not None:
        return good["price"]
    if good["base"] is None or secret(good["kind"], good["data"]):
        return None
    return G.adjust(good["base"], markup) if markup else good["base"]


def for_sum(cp):
    return f" за {G.price_text(cp)}" if cp else " бесплатно"


def book_cost(name):
    """Цена и размер покупки по справочнику: (медные | None, штук, вилка текстом)."""
    low = words(name).casefold()
    entry = next((x for src in (inventory.WEAPONS, inventory.ARMOR, inventory.GEAR) for x in src.values() if x["name"].casefold() == low), None)
    cost = G.parse_cost((entry or {}).get("cost"))
    return (cost["lo"], cost["per"] or 1, G.cost_text(cost) if cost["hi"] else "") if cost else (None, 1, "")


def disguise(name, data, shown):
    """Неопознанный товар: видимое название, остальное — тайна Мастера (те же поля, что в общей добыче)."""
    data.update(unid=True, true_name=name, true_notes=data.get("notes", ""), true_srd=data.get("srd", ""), true_effect=data.get("effect", ""))
    if data.get("psn"):
        data["true_psn"] = data.pop("psn")
    items_plus.veil(data)
    data.update(notes="", srd="", effect="")
    return shown


def sell_start(item):
    """С какой цены начать торг за вещь героя: (медные | None, пояснение Мастеру). Обычное — полцены, камни и искусство — полная."""
    d, qty = item["data"], item["qty"]
    name = d.get("true_name") or item["name"]
    if item["kind"] == "treasure":
        m = WORTH_RX.search(d.get("notes") or "") or WORTH_RX.search(name)
        return (int("".join(m[1].split())) * 100 * qty, "ценность, берут за полную цену") if m else (None, "ценность, берут за полную цену")
    srd = d.get("srd") or d.get("true_srd")
    if secret(item["kind"], d):
        tip = magic_prices.for_loot(item["kind"], dict(d, srd=srd))
        return None, "магическая вещь" + (f", ориентир {tip}" + (" за штуку" if qty > 1 and tip.startswith("~") else "") if tip else "") if not d.get("unid") else f"на самом деле: {name}"
    psn = P.of_item(d, name)
    base, per, _ = (psn["price"] * 100, 1, "") if psn and psn.get("price") and not srd else book_cost(next(
        (src[srd]["name"] for src in (inventory.WEAPONS, inventory.ARMOR, inventory.GEAR) if srd in src), name))
    if base is None:
        return None, "цены в справочнике нет"
    return max(1, base * qty // per // 2), f"полцены от {G.price_text(base * qty // per)}"


def install(a):
    app, get_db = a.app, a.get_db
    a.affliction_tables = tuple(a.affliction_tables) + UNDO_TABLES

    # ------------------------------------------------------------------ что лежит в базе
    def shop_of(sid):
        row = get_db().execute("SELECT * FROM shops WHERE id = ? AND status != 'gone'", (sid,)).fetchone()
        if row is None:
            abort(404)
        a.get_campaign(row["campaign_id"])
        return row

    def goods_of(sid):
        """Товары с остатком: left — сколько осталось (None — без счёта)."""
        sold = {r["good_id"]: r["n"] for r in get_db().execute("SELECT good_id, SUM(qty) AS n FROM shop_sales WHERE shop_id = ? AND kind = 'buy' GROUP BY good_id", (sid,))}
        out = []
        for r in get_db().execute("SELECT * FROM shop_goods WHERE shop_id = ? ORDER BY sort, id", (sid,)):
            x = dict(r, data=jload(r["data"]), sold=sold.get(r["id"], 0))
            x["left"] = None if r["qty"] is None else max(0, r["qty"] - x["sold"])
            out.append(x)
        return out

    def open_shops(cid):
        return get_db().execute("SELECT * FROM shops WHERE campaign_id = ? AND status = 'open' ORDER BY opened_at DESC, id DESC", (cid,)).fetchall()

    def group_of(x):
        if secret(x["kind"], x["data"]):
            return "special"
        return "armor" if x["kind"] == "shield" else x["kind"] if x["kind"] in ICONS else "other"

    def icon_of(x):
        d = x["data"]
        if d.get("psn") and not d.get("unid"):
            return "u-poison"
        if x["kind"] in ("gear", "tool", "consumable", "other"):
            look = next((ic for rx, ic in LOOKS if rx.search(x["name"])), None)
            if look:
                return look
        return "u-scroll" if x["name"].startswith("Свиток") else ICONS.get(x["kind"], "u-chest")

    def pub(x, markup):
        """Товар глазами игрока и телевизора: без тайного, без цены книги."""
        d = a.item_public_data(x["data"])
        cp = price_of(x, markup)
        look = {"name": x["name"], "kind": x["kind"], "data": d}
        return {"id": x["id"], "name": x["name"], "icon": icon_of(x), "group": group_of(x), "per": x["per"], "left": x["left"], "cp": cp, "price": (G.price_text(cp) if cp else "бесплатно") if cp is not None else "",
                "sum": "Свойства неизвестны" if d.get("unid") else inventory.summary(look), "notes": d.get("notes") or "",
                "unid": bool(d.get("unid")), "magic": bool(not d.get("unid") and secret(x["kind"], d)), "data": d, "pic": a.item_pic(d)}

    def grouped(goods):
        return [(k, n, ic, rows) for k, n, ic in GROUPS for rows in [[x for x in goods if x["group"] == k]] if rows]

    # ------------------------------------------------------------------ яды на прилавке
    def known_poisons(cid):
        """Какие яды отряд знает по имени: простой, рассказанные Мастером и те, что уже лежат в сумках опознанными."""
        if a.aff_knob(cid, "af_list") == "all":
            return {p["name"].casefold() for p in P.POISONS}
        out = {"простой яд", "яд, простой (флакон)"}
        for x in a.aff_rows(cid, ("known", "cured", "past"), kind="psn"):
            told = x["d"].get("told") or {}
            if told.get("name") and (x["d"].get("tv") or x["d"].get("who")):
                out.add(a.aff_told(x)["name"].casefold())
        for r in get_db().execute("SELECT i.name, i.data FROM items i JOIN characters c ON c.id = i.owner_id WHERE i.owner_kind = 'pc' AND c.campaign_id = ? AND i.data LIKE '%\"psn\"%'", (cid,)):
            if not jload(r["data"]).get("unid"):
                out.add(r["name"].casefold())
        return out

    def poison_named(cid, name):
        low = name.casefold()
        return next((p for p in a.psn_all(cid) if p["name"].casefold() == low), None)

    # ------------------------------------------------------------------ товар из формы Мастера
    def make_good(cid, f):
        """Поля формы → строка shop_goods. Яд, которого отряд не знает, без видимого имени становится «мутным флаконом»."""
        name = words(f.get("name"))
        if not name:
            raise Stop("Впишите, что положить на прилавок.")
        shown, price, psn = words(f.get("shown")), read_price(f.get("price")), poison_named(cid, name)
        base, per, _ = book_cost(name)
        cat = inventory.catalog_form(name)
        if psn and not cat:
            p = {k: v for k, v in psn.items() if k != "own"}
            name, kind, weight, data = p["name"], "consumable", 0, a.poison_flask_data(p)
            base = int(p["price"]) * 100 if str(p.get("price") or "").isdigit() else None
            if not shown and f.get("named") != "1" and name.casefold() not in known_poisons(cid):
                shown = VEIL
        elif cat:
            name, kind, _, weight, data = inventory.clean_item(MultiDict(cat))
        else:
            own = MultiDict({k: f.get(k) or "" for k in ("name", "kind", "weight")})
            own["kind"] = own["kind"] or "gear"
            name, kind, _, weight, data = inventory.clean_item(own)
        if (f.get("notes") or "").strip():
            data["notes"] = f["notes"].strip()[:1200]
        if f.get("magic"):
            data["magic"] = True
        if loot_cards.clean_rarity(f.get("rarity")):
            data["rarity"] = f["rarity"]
        if f.get("cursed"):
            data["cursed"] = True
        if shown and shown.casefold() != name.casefold():
            name = disguise(name, data, shown)
        a.item_pic_take(f.get, data)
        n = words(f.get("qty"))
        if n and not (n.isdigit() and 1 <= int(n) <= 9999):
            raise Stop("Сколько товара: от 1 до 9999. Пусто — без счёта.")
        return {"name": name, "kind": kind, "weight": weight, "data": dumps(data), "base": base, "price": price, "per": per, "qty": int(n) if n else None}

    def put_goods(sid, rows):
        db = get_db()
        have = db.execute("SELECT COUNT(*), COALESCE(MAX(sort), 0) FROM shop_goods WHERE shop_id = ?", (sid,)).fetchone()
        if have[0] + len(rows) > MAX_GOODS:
            raise Stop(f"На прилавок помещается {MAX_GOODS} товаров.")
        for i, x in enumerate(rows, have[1] + 1):
            x = dict(x, shop_id=sid, sort=i)
            db.execute(f"INSERT INTO shop_goods ({', '.join(x)}) VALUES ({', '.join('?' * len(x))})", tuple(x.values()))

    def rolled_good(cid, name, src, price, qty, rarity):
        """Магический товар по броску к100 (generators.shop_magic) → строка shop_goods. src — что назвала таблица: по нему находится свиток, для которого Мастер выбрал заклинание."""
        cat = src if src.startswith("Свиток") and inventory.catalog_form(src) else name
        return dict(make_good(cid, {"name": cat, "price": price, "qty": qty, "rarity": rarity, "magic": "1", "kind": "magic"}), name=name)

    def roll_magic(shop, v):
        """Что выпало на к100: строка генератора, цена уже с наценкой лавки."""
        return G.shop_magic([v], shop["markup"], [k for h in heroes_of(shop["campaign_id"]) for k in h["data"].get("class_path") or [h["data"].get("class")]])[0]

    def stock(cid, kind, size, magic=False, priced=False):
        """Товары справочника для лавки этого вида и размера. priced — перенос из генератора: цену зелий Мастер там уже видел."""
        out = []
        for x in G.shop_goods(kind, G.SIZE_BY[size][1], magic):
            row = make_good(cid, {"name": x["name"]})
            if priced and secret(row["kind"], jload(row["data"])):
                row["price"] = row["base"]
            out.append(row)
        return out

    def new_shop(cid, title):
        return get_db().execute("INSERT INTO shops (campaign_id, title, created_at) VALUES (?, ?, ?)", (cid, words(title, 150) or "Лавка", a.now())).lastrowid

    # ------------------------------------------------------------------ герои
    def heroes_of(cid):
        """Кто может торговать: живые согласованные герои — свои у игрока, все у Мастера."""
        me = a.current_user()["id"]
        return [ch for ch in a.load_characters("c.campaign_id = ?", (cid,)) if ch["status"] == "alive" and ch["approval"] == "approved" and (a.is_admin() or ch["owner_id"] == me)]

    def trader(shop, chid):
        ch = next((c for c in heroes_of(shop["campaign_id"]) if c["id"] == chid), None)
        if ch is None:
            abort(403)
        return ch

    def bare(d):
        """Свойства вещи без того, что меняется в руках героя: одинаковые вещи складываются в одну строку."""
        return {k: v for k, v in d.items() if k not in ("equipped", "attuned", "proficient") and v not in (None, "", [], False, 0, -1)}

    def add_item(ch, snap, x, n):
        db, d = get_db(), dict(x["data"], equipped=False, attuned=False)
        if d.get("srd") in inventory.WEAPONS:
            d["proficient"] = inventory.proficient_with(d["srd"], ch["calc"])
        same = next((i for i in a.load_items(ch["id"]) if x["kind"] in packs.MERGE_KINDS and i["kind"] == x["kind"] and i["name"] == x["name"]
                     and (d.get("srd") and packs._mergeable(i, d["srd"], x["name"], x["kind"]) or bare(i["data"]) == bare(d))), None)
        if same:
            snap.item(same["id"])
            db.execute("UPDATE items SET qty = qty + ? WHERE id = ?", (n, same["id"]))
            return
        top = db.execute("SELECT COALESCE(MAX(sort), 0) + 1 FROM items WHERE owner_kind = 'pc' AND owner_id = ?", (ch["id"],)).fetchone()[0]
        iid = db.execute("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, ?, ?, ?, ?, ?, ?, ?)",
                         (ch["id"], x["name"], x["kind"], n, x["weight"], dumps(d), top, a.now())).lastrowid
        snap._add(f"item:{iid}", None)

    def sale(shop, snap, deal, kind, good_id, chid, name, qty, cp):
        rid = get_db().execute("INSERT INTO shop_sales (shop_id, deal, kind, good_id, character_id, name, qty, cp, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                               (shop["id"], deal, kind, good_id, chid, name, qty, cp, a.now())).lastrowid
        snap._add(f"row:shop_sales:{rid}", None)

    def tell(ch, text, url):
        """Своё уведомление владельцу вместо «Мастер изменил — …» (app.notify_owner: одно о герое за действие)."""
        if ch["owner_id"] and ch["owner_id"] != a.current_user()["id"]:
            tid = get_db().execute("INSERT INTO toasts (user_id, text, url, created_at) VALUES (?, ?, ?, ?)", (ch["owner_id"], text[:400], url, a.now())).lastrowid
            g.setdefault("owner_toasts", {})[(ch["owner_id"], ch["id"])] = ("own", tid)

    # ------------------------------------------------------------------ покупка
    def buy(shop, f):
        """Вся корзина разом или ничего. good, n, p — номер товара, сколько покупок и цена, которую игрок видел."""
        ch = trader(shop, f.get("hero", type=int))
        try:
            cart = [(int(i), int(n), int(p)) for i, n, p in zip(f.getlist("good"), f.getlist("n"), f.getlist("p"), strict=True)]
        except ValueError:
            abort(400)
        if not cart:
            raise Stop("Корзина пуста.")
        if len({i for i, _, _ in cart}) != len(cart) or any(not 1 <= n <= 999 for _, n, _ in cart):
            abort(400)
        goods, total, lines = {x["id"]: x for x in goods_of(shop["id"])}, 0, []
        for i, n, seen in cart:
            x = goods.get(i)
            if x is None:
                raise Stop("Один из товаров торговец уже убрал с прилавка.")
            cp = price_of(x, shop["markup"])
            if x["left"] == 0:
                raise Stop(f"«{x['name']}» уже нет: разобрали.")
            if x["left"] is not None and n > x["left"]:
                raise Stop(f"«{x['name']}»: осталось только {x['left']}.")
            if cp is None:
                raise Stop(f"«{x['name']}»: цену назовёт торговец.")
            if cp != seen:
                raise Stop(f"Цена изменилась. «{x['name']}» теперь стоит {G.price_text(cp)}.")
            total += cp * n
            lines.append((x, n, cp * n))
        st = a.load_char_state(ch["id"])
        left = money.pay(st["coins"], total)
        if left is None:
            raise Stop(f"Не хватает {G.price_text(total - money.total(st['coins']))}.")
        snap = a.Snapshot().char(ch["id"])
        st["coins"] = {**st["coins"], **left}
        a.save_char_state(ch["id"], st)
        deal = f"{shop['id']}-{datetime.now().timestamp():.6f}"
        for x, n, cp in lines:
            add_item(ch, snap, x, n * x["per"])
            sale(shop, snap, deal, "buy", x["id"], ch["id"], x["name"], n, cp)
        what = ", ".join(x["name"] + (f" ×{n * x['per']}" if n * x["per"] > 1 else "") for x, n, _ in lines)
        text = f"{ch['name']}: куплено у торговца{for_sum(total)}. {what}"
        tell(ch, text, url_for("character_view", cid=ch["id"]) + "#inventory")
        a.log_event(shop["campaign_id"], text, kind="item", undo=snap.dump())
        return f"Куплено{for_sum(total)}. Вещи в сумке."

    # ------------------------------------------------------------------ продажа
    def why_not(d):
        """Почему вещь нельзя предложить торговцу, или ''."""
        if d.get("equipped"):
            return "надето"
        if d.get("attuned"):
            return "настроено"
        if d.get("torn"):
            return "обрывок карты нужен отряду"
        return "книги отдают Мастеру" if a.book_locked(d) else ""

    def offer(shop, f):
        ch, db = trader(shop, f.get("hero", type=int)), get_db()
        it = next((i for i in a.load_items(ch["id"]) if i["id"] == f.get("item", type=int)), None)
        if it is None:
            raise Stop("Этой вещи в сумке уже нет.")
        no, n = why_not(it["data"]), f.get("n", type=int) or 0
        if no:
            raise Stop(f"«{it['name']}» продать нельзя: {no}.")
        if not 1 <= n <= it["qty"]:
            raise Stop(f"«{it['name']}»: в сумке {it['qty']}.")
        db.execute("UPDATE shop_offers SET status = 'withdrawn' WHERE item_id = ? AND character_id = ? AND status IN ('open', 'refused')", (it["id"], ch["id"]))
        db.execute("INSERT INTO shop_offers (shop_id, character_id, item_id, name, qty, created_at) VALUES (?, ?, ?, ?, ?, ?)", (shop["id"], ch["id"], it["id"], it["name"], n, a.now()))
        if not a.is_admin():
            a.notify_admins(f"{ch['name']}: предлагает торговцу «{it['name']}»" + (f" ×{n}" if n > 1 else ""), url_for("shop", sid=shop["id"]), shop["campaign_id"])
        return "Торговец смотрит вещь. Она пока у вас."

    def take_back(shop, f):
        row = get_db().execute("SELECT * FROM shop_offers WHERE id = ? AND shop_id = ?", (f.get("offer", type=int), shop["id"])).fetchone() or abort(404)
        trader(shop, row["character_id"])
        if row["status"] != "open":
            raise Stop("Торговец уже ответил.")
        get_db().execute("UPDATE shop_offers SET status = 'withdrawn' WHERE id = ?", (row["id"],))

    def answer(shop, f):
        """Мастер: взять вещь за названную цену или отказать."""
        db = get_db()
        row = db.execute("SELECT * FROM shop_offers WHERE id = ? AND shop_id = ?", (f.get("offer", type=int), shop["id"])).fetchone() or abort(404)
        if row["status"] != "open":
            raise Stop("Это предложение уже закрыто.")
        ch, here = a.get_character(row["character_id"]), url_for("shop", sid=shop["id"], hero=row["character_id"], tab="sell")
        if f.get("v") == "refuse":
            db.execute("UPDATE shop_offers SET status = 'refused' WHERE id = ?", (row["id"],))
            tell(ch, f"Торговец не берёт «{row['name']}».", here)
            return ""
        cp = read_price(f.get("price"))
        if not cp:
            raise Stop("Назовите цену.")
        it = next((i for i in a.load_items(ch["id"]) if i["id"] == row["item_id"]), None)
        if it is None or it["qty"] < row["qty"]:
            raise Stop(f"«{row['name']}»: в сумке героя этого уже нет.")
        no = why_not(it["data"])
        if no:
            raise Stop(f"«{it['name']}» продать нельзя: {no}.")
        snap = a.Snapshot().char(ch["id"]).item(it["id"]).row("shop_offers", row["id"])
        if it["qty"] == row["qty"]:
            db.execute("DELETE FROM items WHERE id = ?", (it["id"],))
        else:
            db.execute("UPDATE items SET qty = qty - ? WHERE id = ?", (row["qty"], it["id"]))
        st, back = a.load_char_state(ch["id"]), cp
        for k in money.CHANGE:
            n, back = divmod(back, money.VALUE[k])
            st["coins"][k] = int(st["coins"].get(k, 0) or 0) + n
        a.save_char_state(ch["id"], st)
        db.execute("UPDATE shop_offers SET status = 'sold', cp = ? WHERE id = ?", (cp, row["id"]))
        sale(shop, snap, f"o{row['id']}", "sell", None, ch["id"], it["name"], row["qty"], cp)
        what = it["name"] + (f" ×{row['qty']}" if row["qty"] > 1 else "")
        tell(ch, f"Продано за {G.price_text(cp)}: {what}", here)
        a.log_event(shop["campaign_id"], f"{ch['name']}: продано торговцу за {G.price_text(cp)}. {what}", kind="item", undo=snap.dump())
        return ""

    # ------------------------------------------------------------------ правка лавки Мастером
    def tv_only(shop):
        """На телевизоре одна лавка: включили эту — остальные убраны."""
        get_db().execute("UPDATE shops SET tv = 0 WHERE campaign_id = ? AND id != ? AND status = 'open'", (shop["campaign_id"], shop["id"]))
        scr = a.tv_screen()
        if scr["campaign_id"] == shop["campaign_id"] and scr["page"] != "party":
            a.tv_screen_set(page="party", arg="", scroll=0)

    def edit(shop, f):
        db, sid, cid, act = get_db(), shop["id"], shop["campaign_id"], f.get("action", "")
        good = db.execute("SELECT * FROM shop_goods WHERE id = ? AND shop_id = ?", (f.get("good", type=int), sid)).fetchone()
        if act in ("price", "left", "del") and good is None:
            raise Stop("Этого товара на прилавке уже нет.")
        if act == "title":
            db.execute("UPDATE shops SET title = ? WHERE id = ?", (words(f.get("title"), 150) or shop["title"], sid))
        elif act == "markup":
            v = f.get("v", type=int)
            if v is None or not MARKUP[0] <= v <= MARKUP[1]:
                raise Stop(f"Наценка: от −{-MARKUP[0]} до {MARKUP[1]}%.")
            db.execute("UPDATE shops SET markup = ? WHERE id = ?", (v, sid))
        elif act == "faction":
            a.faction_shop_set(shop, f)              # чья лавка: turntables/faction_trade.py
        elif act == "open":
            db.execute("UPDATE shops SET status = 'open', opened_at = ? WHERE id = ?", (a.now(), sid))
            if shop["tv"]:
                tv_only(shop)
            a.notify_campaign(cid, f"Торговец ждёт: {shop['title']}", url_for("shop", sid=sid))
            a.log_event(cid, f"Торговец ждёт: {shop['title']}", kind="info")
        elif act == "close":
            db.execute("UPDATE shops SET status = 'closed' WHERE id = ?", (sid,))
            db.execute("UPDATE shop_offers SET status = 'withdrawn' WHERE shop_id = ? AND status = 'open'", (sid,))
        elif act == "tv":
            on = f.get("v") == "1"
            db.execute("UPDATE shops SET tv = ? WHERE id = ?", (int(on), sid))
            if on and shop["status"] == "open":
                tv_only(shop)
        elif act == "remove":
            db.execute("UPDATE shops SET status = 'gone', tv = 0 WHERE id = ?", (sid,))
            db.execute("UPDATE shop_offers SET status = 'withdrawn' WHERE shop_id = ? AND status = 'open'", (sid,))
            return url_for("shops", cid=cid)
        elif act == "add":
            row = make_good(cid, f)
            put_goods(sid, [row])
            if jload(row["data"]).get("true_psn"):
                return f"Отряд этот яд не знает, поэтому видит «{row['name']}»."
        elif act == "roll":
            v, name = G.d100(f.get("roll")), words(f.get("name"))
            if not v:
                raise Stop("На к100 выпадает от 1 до 100.")
            if not name:
                raise Stop("Выберите предмет или впишите свой.")
            row = roll_magic(shop, v)
            put_goods(sid, [rolled_good(cid, name, row["name"], f.get("price"), f.get("qty"), row["rarity"])])
        elif act == "fill":
            kind = f.get("kind") if f.get("kind") in G.SHOP_NAMES else "general"
            have = {x["name"] for x in goods_of(sid)}
            put_goods(sid, [x for x in stock(cid, kind, f.get("size") if f.get("size") in G.SIZE_BY else "shop") if x["name"] not in have])
        elif act == "price":
            db.execute("UPDATE shop_goods SET price = ? WHERE id = ?", (read_price(f.get("v")), good["id"]))
        elif act == "left":
            raw = (f.get("v") or "").strip()
            if raw and not (raw.isdigit() and int(raw) <= 9999):
                raise Stop("Сколько осталось: число до 9999. Пусто — без счёта.")
            sold = next(x["sold"] for x in goods_of(sid) if x["id"] == good["id"])
            db.execute("UPDATE shop_goods SET qty = ? WHERE id = ?", (int(raw) + sold if raw else None, good["id"]))
        elif act == "del":
            db.execute("DELETE FROM shop_goods WHERE id = ?", (good["id"],))
        else:
            abort(400)
        return None

    # ------------------------------------------------------------------ страницы
    def done(fn, here):
        """Выполнить действие в одной транзакции и ответить: JSON для fetch, иначе — страницей."""
        fetch, db = request.headers.get("X-Requested-With") == "fetch", get_db()
        db.execute("BEGIN IMMEDIATE")           # до чтения остатка: последняя вещь достаётся одному
        try:
            shop, out = fn()
        except Stop as e:
            db.rollback()
            if fetch:
                return {"ok": False, "error": str(e)}, 409
            flash(str(e), "error")
            return redirect(here)
        a.bump(shop["campaign_id"])
        db.commit()
        url = out if out and out.startswith("/") else here
        if fetch:
            return {"ok": True, "url": url, "text": "" if url == out else out or ""}
        if out and url != out:
            flash(out, "ok")
        return redirect(url)

    def suggest(cid):
        """Подсказки «что положить»: справочник (вместе со своими вещами) и яды. Видит только Мастер."""
        out, seen = [], set()
        for src in (inventory.WEAPONS, inventory.ARMOR, inventory.GEAR):
            for x in src.values():
                if x["name"] not in seen and not magic_items.is_magic(x):
                    seen.add(x["name"])
                    out.append({"v": x["name"], "note": x.get("cost") or "", "f": {"shown": ""}})
        rar = dict(loot_cards.RARITIES)
        for x in magic_items.ready_names():         # магические предметы справочника и свои
            if x["n"] not in seen:
                seen.add(x["n"])
                kind = magic_items.MTYPE[x["t"]].lower()
                out.append({"v": x["n"], "note": f"{kind}, {rar[x['r']].lower()}" if x["r"] in rar else kind, "f": {"shown": ""}})
        known = known_poisons(cid)
        for p in a.psn_all(cid):
            if p["name"] not in seen and p.get("id") != "poison-basic":
                out.append({"v": p["name"], "a": ["яд " + p["name"]], "note": f"яд{', ' + str(p['price']) + ' зм' if p.get('price') else ''}" + ("" if p["name"].casefold() in known else ", отряд не знает"),
                            "f": {"shown": "" if p["name"].casefold() in known else VEIL}})
        return sorted(out, key=lambda x: x["v"].casefold())

    def gm_good(x, markup):
        """Строка товара у Мастера: с настоящим названием, ценой книги и тем, что видят игроки."""
        d, cp = x["data"], price_of(x, markup)
        srd = d.get("srd") or d.get("true_srd")
        entry = inventory.GEAR.get(srd) or inventory.WEAPONS.get(srd) or inventory.ARMOR.get(srd) if srd else None
        rarity = d.get("rarity") or d.get("true_rarity")
        tip = []
        if d.get("unid"):
            tip.append(f"на самом деле: {d.get('true_name')}")
        if d.get("cursed"):
            tip.append("проклято")
        if x["base"] is not None:
            _, _, fork = book_cost(d.get("true_name") or x["name"])
            tip.append(f"в справочнике {fork or G.price_text(x['base'])}" + (f" за {x['per']}" if x["per"] > 1 else ""))
        elif secret(x["kind"], d):
            guide = magic_prices.for_entry(entry) or magic_prices.price(rarity or "uncommon", x["kind"] == "consumable")
            tip.append(f"по книге {guide['dmg']}" if guide and not d.get("true_psn") else "цены в справочнике нет")
        else:
            tip.append("цены в справочнике нет")
        return dict(x, icon=icon_of(x), group=group_of(x), cp=cp, own=G.price_text(x["price"]) if x["price"] is not None else "",
                    auto=G.price_text(cp) if cp is not None else "не назначена", tip=", ".join(tip), wait=cp is None)

    def tv_note(shop):
        """Что сейчас с показом на телевизоре — одной строкой у переключателя."""
        if shop["status"] != "open":
            return "Витрина появится, когда лавка откроется." if shop["tv"] else ""
        if not shop["tv"]:
            return ""
        if a.tv_screen()["campaign_id"] != shop["campaign_id"]:
            return "Телевизор сейчас показывает другую кампанию."
        if get_db().execute("SELECT 1 FROM combats WHERE campaign_id = ?", (shop["campaign_id"],)).fetchone():
            return "Идёт бой, витрина вернётся после него."
        return "" if a.tv_screen()["page"] == "party" else "Телевизор на другой странице. Витрина идёт на «Отряде»."

    def offers_view(shop):
        out = []
        for r in get_db().execute("SELECT * FROM shop_offers WHERE shop_id = ? AND status = 'open' ORDER BY id", (shop["id"],)):
            ch = next((c for c in a.load_characters("c.id = ?", (r["character_id"],))), None)
            it = next((i for i in a.load_items(r["character_id"]) if i["id"] == r["item_id"]), None)
            if ch is None:
                continue
            cp, tip = sell_start(dict(it, qty=r["qty"])) if it else (None, "вещи в сумке уже нет")
            out.append({"id": r["id"], "ch": ch, "name": r["name"], "qty": r["qty"], "start": G.price_text(cp) if cp else "", "tip": tip, "gone": it is None})
        return out

    def gm_page(c, shop):
        goods = [gm_good(x, shop["markup"]) for x in goods_of(shop["id"])]
        raw = words(request.args.get("roll"), 10)
        v = G.d100(raw)
        roll = {"raw": raw, "bad": bool(raw) and not v, "row": roll_magic(shop, v) if v else None}
        return render_template("shop_gm.html", c=c, shop=shop, groups=grouped(goods), count=len(goods), waiting=sum(x["wait"] for x in goods), offers=offers_view(shop), suggest=suggest(c["id"]),
                               kinds=inventory.KINDS, rarities=loot_cards.RARITIES, stocks=G.SHOPS, sizes=G.SIZES, heroes=heroes_of(c["id"]), tv_note=tv_note(shop), markup=MARKUP, roll=roll)

    def hero_page(c, shop, hero, mine):
        """Окно игрока. Мастер видит его же, когда торгует за героя."""
        tab = "sell" if request.args.get("tab") == "sell" else "buy"
        goods = [pub(x, shop["markup"]) for x in goods_of(shop["id"])]
        coins = a.load_char_state(hero["id"])["coins"] if hero else {}
        offers, bag = {}, []
        if hero:
            for r in get_db().execute("SELECT * FROM shop_offers WHERE shop_id = ? AND character_id = ? AND status IN ('open', 'refused') AND created_at >= ? ORDER BY id",
                                      (shop["id"], hero["id"], shop["opened_at"])):
                offers[r["item_id"]] = dict(r)
            for i in a.load_items(hero["id"]):
                if i["qty"] > 0:
                    d = a.item_public_data(i["data"])
                    bag.append({"id": i["id"], "name": i["name"], "qty": i["qty"], "icon": icon_of(i), "sum": "Свойства неизвестны" if d.get("unid") else inventory.summary(dict(i, data=d)),
                                "no": why_not(i["data"]), "offer": offers.get(i["id"]), "data": d})
            bag.sort(key=lambda i: (not (i["offer"] and i["offer"]["status"] == "open"), bool(i["no"])))
        return render_template("shop.html", c=c, shop=shop, hero=hero, mine=mine, tab=tab, groups=grouped(goods), count=len(goods), cp=money.total(coins), bag=bag, waiting=sum(1 for o in offers.values() if o["status"] == "open"),
                               coins=[(label, coins.get(k) or 0) for k, label in a.COINS if coins.get(k)])

    @app.route("/campaign/<int:cid>/shops", methods=["GET", "POST"])
    @a.login_required
    def shops(cid):
        """Мастер: все лавки кампании и новая. Игрок: открытые; если открыта одна — сразу в неё."""
        c = a.get_campaign(cid)
        if not a.can_see_campaign(cid) or a.is_spectator():
            abort(403)
        if request.method == "POST":
            if not a.is_admin():
                abort(403)
            f = request.form
            kind = f.get("kind") if f.get("kind") in G.SHOP_NAMES else ""

            def make():
                sid = new_shop(cid, f.get("title") or G.SHOP_NAMES.get(kind))
                if kind:
                    put_goods(sid, stock(cid, kind, f.get("size") if f.get("size") in G.SIZE_BY else "shop"))
                return {"campaign_id": cid}, url_for("shop", sid=sid)
            return done(make, url_for("shops", cid=cid))
        live = open_shops(cid)
        if not a.is_admin():
            if len(live) == 1:
                return redirect(url_for("shop", sid=live[0]["id"]))
            return render_template("shops.html", c=c, rows=[{"s": s} for s in live])
        rows = [{"s": s, "n": get_db().execute("SELECT COUNT(*) FROM shop_goods WHERE shop_id = ?", (s["id"],)).fetchone()[0],
                 "offers": get_db().execute("SELECT COUNT(*) FROM shop_offers WHERE shop_id = ? AND status = 'open'", (s["id"],)).fetchone()[0]}
                for s in get_db().execute("SELECT * FROM shops WHERE campaign_id = ? AND status != 'gone' ORDER BY status = 'open' DESC, id DESC", (cid,))]
        return render_template("shops.html", c=c, rows=rows, stocks=G.SHOPS, sizes=G.SIZES)

    @app.route("/shop/<int:sid>")
    @a.login_required
    def shop(sid):
        """Окно лавки. Мастер — прилавок, с ?hero= — окно этого героя; игрок — только пока лавка открыта."""
        s = shop_of(sid)
        c = a.get_campaign(s["campaign_id"])
        if not a.can_see_campaign(c["id"]) or a.is_spectator():
            abort(403)
        want = request.args.get("hero", type=int)
        if a.is_admin() and not want:
            return gm_page(c, s)
        if s["status"] != "open":
            if a.is_admin():
                return redirect(url_for("shop", sid=sid))
            return render_template("shop.html", c=c, shop=None, title=s["title"] if s["opened_at"] else "")
        mine = heroes_of(c["id"])
        return hero_page(c, s, next((ch for ch in mine if ch["id"] == want), mine[0] if mine else None), mine)

    @app.route("/shop/<int:sid>/edit", methods=["POST"])
    @a.admin_required
    def shop_edit(sid):
        def go():
            s = shop_of(sid)
            return s, answer(s, request.form) if request.form.get("action") == "answer" else edit(s, request.form)
        return done(go, url_for("shop", sid=sid))

    @app.route("/shop/<int:sid>/deal", methods=["POST"])
    @a.login_required
    def shop_deal(sid):
        """Герой торгует: action = buy | offer | withdraw. Можно владельцу героя и Мастеру, пока лавка открыта."""
        acts = {"buy": buy, "offer": offer, "withdraw": take_back}
        fn = acts.get(request.form.get("action")) or abort(400)

        def go():
            s = shop_of(sid)
            if not a.can_see_campaign(s["campaign_id"]) or a.is_spectator():
                abort(403)
            if s["status"] != "open":
                raise Stop("Лавка закрылась.")
            return s, fn(s, request.form)
        return done(go, url_for("shop", sid=sid, hero=request.form.get("hero", type=int)))

    @app.route("/campaign/<int:cid>/generators/shop/open", methods=["POST"])
    @a.admin_required
    def shop_from_gen(cid):
        """Из генератора — в окно лавки: товары справочника, магия с ценами из формы."""
        a.get_campaign(cid)
        f = request.form
        kind = f.get("kind") if f.get("kind") in G.SHOP_NAMES else "general"
        size = f.get("size") if f.get("size") in G.SIZE_BY else "shop"

        def make():
            special = []
            for i in f.getlist("mrow")[:10]:
                name = words(f.get(f"m{i}_name"))
                if not name:
                    continue
                try:
                    price = f.get(f"m{i}_price") if read_price(f.get(f"m{i}_price")) else ""
                except Stop:
                    price = ""          # «по договорённости» — цену Мастер поставит в окне лавки
                special.append(rolled_good(cid, name, words(f.get(f"m{i}_src")), price, f.get(f"m{i}_qty", type=int) or 1, f.get(f"m{i}_rar")))
            sid = new_shop(cid, f.get("title") or G.SHOP_NAMES[kind])
            taken = {x["name"] for x in special}
            put_goods(sid, special + [x for x in stock(cid, kind, size, f.get("magic") != "none", True) if x["name"] not in taken])
            return {"campaign_id": cid}, url_for("shop", sid=sid)
        return done(make, url_for("gen_shop", cid=cid))

    # ------------------------------------------------------------------ «Отряд» и телевизор
    def party_view(cid):
        """Кнопка и плашка на «Отряде»: открытые лавки и (Мастеру) сколько вещей ждут ответа."""
        live = open_shops(cid)
        wait = get_db().execute("SELECT COUNT(*) FROM shop_offers o JOIN shops s ON s.id = o.shop_id WHERE s.campaign_id = ? AND s.status = 'open' AND o.status = 'open'", (cid,)).fetchone()[0] if live and a.is_admin() else 0
        return {"open": live, "wait": wait, "url": url_for("shop", sid=live[0]["id"]) if len(live) == 1 else url_for("shops", cid=cid)}

    def face(chid):
        """Кто торгует — для телевизора. Тайный герой безымянен."""
        ch = next(iter(a.load_characters("c.id = ?", (chid,), everyone=True)), None)
        if ch is None or ch["veiled"]:
            return {"n": "", "src": "", "mask": 0}
        return {"n": ch["name"], "src": url_for("portrait_file", name=ch["portrait"]) if ch["portrait"] else "",
                "mask": ch["portrait_mask"] if ch["portrait_mask"] is not None and ch["portrait_mask"] >= 0 else ch["id"] % 40}

    def tv(cid):
        """Телевизор: витрина открытой лавки и последние сделки. Только то, что видят все игроки."""
        s = next((s for s in open_shops(cid) if s["tv"]), None)
        if s is None:
            return None
        goods = [pub(x, s["markup"]) for x in goods_of(s["id"])]
        per = {x["id"]: x["per"] for x in goods}
        order = {k: i for i, (k, _, _) in enumerate(GROUPS)}
        goods.sort(key=lambda x: (order[x["group"]], x["name"].casefold()))
        deals = {}
        for r in get_db().execute("SELECT * FROM shop_sales WHERE shop_id = ? AND created_at >= datetime('now', 'localtime', ?) ORDER BY id DESC LIMIT 40", (s["id"], f"-{TV_FEED} seconds")).fetchall()[::-1]:
            d = deals.setdefault(r["deal"], {"key": f"{r['deal']}-{r['id']}", "kind": r["kind"], "who": r["character_id"], "cp": 0, "items": [], "goods": []})
            d["cp"] += r["cp"]
            n = r["qty"] * per.get(r["good_id"], 1)
            d["items"].append(r["name"] + (f" ×{n}" if n > 1 else ""))
            if r["good_id"]:
                d["goods"].append(r["good_id"])
        return {"id": s["id"], "title": s["title"], "goods": [{k: x[k] for k in ("id", "name", "icon", "pic", "per", "left", "price", "magic", "unid")} for x in goods],
                "deals": [{"key": d["key"], "kind": d["kind"], "items": d["items"], "goods": d["goods"], "who": face(d["who"]), "sum": G.price_text(d["cp"]) if d["cp"] else ""} for d in list(deals.values())[-5:]]}

    a.shop_tv = tv
    a.shop_kit = SimpleNamespace(make_good=make_good, gm_good=gm_good, suggest=suggest, add_item=add_item, tell=tell, face=face, icon_of=icon_of, why_not=why_not, heroes_of=heroes_of)      # тем же торгует аукцион (turntables/auction.py)
    app.jinja_env.globals.update(shop_party=party_view)
    app.jinja_env.filters["shop_money"] = G.price_text
    a.HELP["shop"] = {
        "gm": "Наценка меняет цены из справочника. Цену, которую вы вписали сами, она не трогает: чтобы вернуть цену по наценке, сотрите свою.\n"
              "Цены магических и неопознанных вещей игроки не видят, пока вы их не поставите. До этого у них «цену назовёт торговец», и купить вещь нельзя.\n"
              "Случайный магический предмет: впишите бросок к100. Вы увидите, что выпало, с ценой уже по наценке. На прилавок предмет ляжет, только когда вы нажмёте «Положить».\n"
              "Торгуются за столом. Договорились о цене — впишите её, у игроков она сразу сменится.\n"
              "Покупки и продажи попадают в лог отряда, там их можно отменить."}
    a.HELP["shop_sell"] = {"pl": "Торговец посмотрит вещь и назовёт цену. Пока он не согласился, вещь остаётся у героя, и её можно забрать.\n"
                                 "Обычные вещи берут за полцены, драгоценные камни и произведения искусства — за полную."}
