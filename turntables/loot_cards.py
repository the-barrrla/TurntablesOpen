"""Сундук с несколькими предметами — раскрытие по картам (static/fx-moments.js: сцена loot-cards).

Мастер кладёт в общую добычу два предмета и больше — вместо обычной сцены «Новая добыча!» у всех и на телевизоре
идёт раскрытие по картам: сундук ведёт себя по самой редкой вещи внутри, карты вылетают рубашкой вверх и
раскрываются по одной — от обычных к редким, лучшая последней. Один предмет — тот же сундук с одной картой: она раскрывается
сама, под фанфару «Новой добычи» (событие loot с полем item, static/fx-scenes.js).

Монеты — тоже карта (coin_card): чем больше сумма в пересчёте на золото, тем реже карта (COIN_TIERS) — от «Кошеля с монетами» до «Королевской казны». Только монеты — сундук с одной
такой картой; монеты вместе с предметами — карта среди остальных. Прежняя сцена «Новая добыча!» без карт осталась запасной.

Редкость: у предмета в добыче может быть data["rarity"] (common, uncommon, rare, veryrare, legendary) — её выбирает
Мастер в строке окна «В общую добычу». Если не выбрал: зелья лечения из справочника идут со своей редкостью,
магический предмет — «необычный», остальное — «обычный». Неопознанный предмет без выбранной редкости — «обычный»,
на карте только видимое название: свойства и проклятие карта не выдаёт.

Кто открывает карты (в окне «В общую добычу», «Карты открывает»): Мастер (по умолчанию), игрок выбранного героя
или никто — карты раскрываются сами. Мастер может открывать всегда. Нажатие на карту уходит на сервер (/fx/chest),
сервер проверяет, кто нажал, и пишет событие loot-card — по нему карта переворачивается у всех и на телевизоре.
Лучшая карта (редкая и выше) открывается только последней. Состояние раскрытия — сами события loot-card.

Подключение: install(app_module) в конце app.py.
"""
import json

from flask import request, url_for

RARITIES = (("common", "Обычный"), ("uncommon", "Необычный"), ("rare", "Редкий"), ("veryrare", "Очень редкий"),
            ("legendary", "Легендарный"))
RANK = {k: i for i, (k, _) in enumerate(RARITIES)}
CATALOG_RARITY = {"potion-healing": "common", "potion-greater-healing": "uncommon", "potion-superior-healing": "rare",
                  "potion-supreme-healing": "veryrare"}
PIC = lambda data: None     # noqa: E731 — картинка вещи: ставит turntables/item_pics.py
MAX_CARDS = 8           # больше карт на экране телефона не разобрать: остальные (самые простые) идут строкой «и ещё N»
KIND_NAMES = {"weapon": "Оружие", "armor": "Доспех", "shield": "Щит", "consumable": "Расходник", "ammo": "Боеприпасы",
              "magic": "Магический предмет", "tool": "Инструменты", "gear": "Снаряжение", "treasure": "Ценности", "other": "Находка",
              "coins": "Монеты"}
COIN_LABELS = (("pp", "пм"), ("gp", "зм"), ("ep", "эм"), ("sp", "см"), ("cp", "мм"))
COIN_GP = {"pp": 10, "gp": 1, "ep": .5, "sp": .1, "cp": .01}          # сколько золотых в одной монете
# от какой суммы (в золотых) какая карта: границы — как цены магических предметов той же редкости в «Руководстве Мастера»
COIN_TIERS = ((50000, 4, "Королевская казна"), (5000, 3, "Гора золота"), (500, 2, "Груда золота"), (100, 1, "Куча монет"), (0, 0, "Кошель с монетами"))


def clean_rarity(v):
    return v if v in RANK else ""


def rank_of(kind, data):
    """Редкость предмета числом 0–4."""
    if data.get("rarity") in RANK:
        return RANK[data["rarity"]]
    if data.get("unid"):
        return 0
    if data.get("srd") in CATALOG_RARITY:
        return RANK[CATALOG_RARITY[data["srd"]]]
    return 1 if data.get("magic") or kind == "magic" else 0


def _short(text, n=80):
    text = " ".join(str(text or "").split())
    return text if len(text) <= n else text[:n - 1].rstrip(" ,.;:") + "…"


def sub_of(kind, data):
    """Строка под названием на карте: что это за вещь, одним взглядом."""
    if data.get("unid"):
        return "Свойства неизвестны"
    if data.get("torn"):
        return "Кусок карты"
    if data.get("book") or data.get("sheet"):
        return "Книга" if data.get("book") else "Лист"
    if data.get("effect"):
        return _short(data["effect"])
    if kind == "weapon" and data.get("damage"):
        return _short(f"{data['damage']} {data.get('dtype') or ''}".strip() + (f" (+{data['magic_bonus']})" if data.get("magic_bonus") else ""))
    if kind == "armor" and data.get("ac"):
        return f"КД {data['ac']}"
    if kind == "shield" and data.get("ac"):
        return f"+{data['ac']} к КД"
    return _short(data.get("notes")) or KIND_NAMES.get(kind, "Находка")


def cards(rows):
    """Строки добычи [(name, kind, qty, weight, data)] → (карты от обычных к редким, сколько предметов осталось без карты)."""
    out = [{"n": name, "q": max(1, qty), "k": kind if kind in KIND_NAMES else "other", "r": rank_of(kind, data), "s": sub_of(kind, data)}
           for name, kind, qty, _weight, data in rows]
    for c, row in zip(out, rows):
        p = PIC(row[4])
        if p:
            c["p"] = p
    out.sort(key=lambda c: c["r"])
    more = max(0, len(out) - MAX_CARDS)
    return out[more:], more


def coin_gain(coins):
    """Полученные монеты {вид: сколько} — только известные виды и только прибавка."""
    out = {}
    for k, _label in COIN_LABELS:
        try:
            v = int((coins or {}).get(k) or 0)
        except (TypeError, ValueError, AttributeError):
            v = 0
        if v > 0:
            out[k] = v
    return out


def coin_card(coins):
    """Монеты, попавшие в добычу, — одна карта. Редкость и название растут с суммой: до 100 зм — обычный кошель, от 100 — необычная куча,
    от 500 — редкая груда, от 5000 — очень редкая гора, от 50 000 — легендарная казна (COIN_TIERS)."""
    got = coin_gain(coins)
    if not got:
        return None
    total = sum(COIN_GP[k] * v for k, v in got.items())
    rank, name = next((r, n) for least, r, n in COIN_TIERS if total >= least)
    return {"n": name, "q": 1, "k": "coins", "r": rank, "s": ", ".join(f"{got[k]} {label}" for k, label in COIN_LABELS if k in got)}


def one(rows, coins=None):
    """Поля события loot, если карта одна: предмет (деньги рядом строкой) или только монеты — кошель. Иначе {} — прежняя сцена.
    coins — {вид: сколько} или готовая строка (как раньше)."""
    if len(rows) == 1:
        text = coins if isinstance(coins, str) else ", ".join(f"+{v} {label}" for k, label in COIN_LABELS for v in [coin_gain(coins).get(k)] if v)
        return {"item": cards(rows)[0][0], "coins": text}
    purse = None if rows or isinstance(coins, str) else coin_card(coins)
    return {"item": purse, "coins": ""} if purse else {}


def install(a):
    app, get_db = a.app, a.get_db

    def opener(cid, form):
        """Кто открывает карты: ("gm" | "pc" | "auto", id героя, имя героя)."""
        v = (form.get("cards_by") if form is not None else "") or "gm"
        if v == "auto":
            return "auto", None, ""
        if v.startswith("pc:") and v[3:].isdigit():
            ch = get_db().execute("SELECT id, name FROM characters WHERE id = ? AND campaign_id = ? AND owner_id IS NOT NULL",
                                  (int(v[3:]), cid)).fetchone()
            if ch:
                return "pc", ch["id"], ch["name"]
        return "gm", None, ""

    def scene(cid, rows, what, coins="", form=None):
        """Событие сцены раскрытия по картам — если карт хотя бы две (монеты — тоже карта). Иначе False: пусть идёт «Новая добыча!» (см. one)."""
        purse = None if isinstance(coins, str) else coin_card(coins)
        if len(rows) + (1 if purse else 0) < 2:
            return False
        db = get_db()
        items, more = cards(rows)
        if purse:                                  # кошель встаёт первым среди карт своей редкости; если карт больше восьми — уходит самая простая вещь
            items = sorted([purse] + items, key=lambda c: c["r"])          # при равной редкости предмет важнее монет
            if len(items) > MAX_CARDS:
                items.pop(next(i for i, c in enumerate(items) if c["k"] != "coins"))
                more += 1
        coins = coins if isinstance(coins, str) else ""
        by, pc, who = opener(cid, form)
        data = {"items": items, "more": more, "coins": coins, "by": by, "pc": pc, "who": who}
        a.fx_event(cid, "loot-cards", **data)
        fid = db.execute("SELECT last_insert_rowid()").fetchone()[0]
        db.execute("UPDATE fx_events SET data = ? WHERE id = ?", (json.dumps(dict(data, id=fid), ensure_ascii=False), fid))
        a.notify_campaign(cid, "В общей добыче новые находки: " + what, url_for("party", cid=cid) + "#loot")
        return True

    a.loot_cards_scene, a.loot_card_one = scene, one
    app.jinja_env.globals["loot_rarities"] = RARITIES          # список «Редкость» в строке окна «В общую добычу»

    def chest(fid):
        """Событие сундука и его данные — или (None, None), если такого нет или кампания не своя."""
        row = get_db().execute("SELECT * FROM fx_events WHERE id = ? AND kind = 'loot-cards'", (fid or 0,)).fetchone()
        if row is None or not (a.is_admin() or row["campaign_id"] in a.member_campaign_ids()):
            return None, None
        return row, json.loads(row["data"] or "{}")

    def opened(row):
        got = set()
        for r in get_db().execute("SELECT data FROM fx_events WHERE campaign_id = ? AND kind = 'loot-card' AND id > ?",
                                  (row["campaign_id"], row["id"])):
            d = json.loads(r["data"] or "{}")
            if d.get("chest") == row["id"]:
                got.add(d.get("i"))
        return got

    def rights(row, d):
        """(может открывать карты, ведёт раскрытие)."""
        admin = a.is_admin()
        if d.get("by") == "gm":
            return admin, admin
        if d.get("by") == "pc":
            ch = get_db().execute("SELECT owner_id FROM characters WHERE id = ? AND campaign_id = ?", (d.get("pc") or 0, row["campaign_id"])).fetchone()
            lead = bool(ch) and ch["owner_id"] == a.current_user()["id"]
            return lead or admin, lead
        return False, False

    @app.route("/fx/chest", methods=["GET", "POST"])
    @a.login_required
    def fx_chest():
        """GET — что можно этому зрителю и какие карты уже открыты. POST card=N — открыть карту, all=1 — все оставшиеся."""
        src = request.form if request.method == "POST" else request.args
        row, d = chest(src.get("chest", type=int))
        if row is None:
            return {"ok": False}, 404
        can, lead = rights(row, d)
        done = opened(row)
        if request.method == "GET":
            return {"ok": True, "can": can, "lead": lead, "open": sorted(done)}
        if not can:
            return {"ok": False, "why": "who"}, 403
        n = len(d.get("items") or [])
        left = [i for i in range(n) if i not in done]
        if src.get("all"):
            todo = left
        else:
            i = src.get("card", type=int)
            if i is None or not 0 <= i < n:
                return {"ok": False}, 400
            if i in done:
                return {"ok": True, "fx": []}
            if i == n - 1 and len(left) > 1 and d["items"][i]["r"] >= 2:      # лучшая карта — последней
                return {"ok": False, "why": "last"}
            todo = [i]
        db, out = get_db(), []
        for i in todo:
            a.fx_event(row["campaign_id"], "loot-card", chest=row["id"], i=i)
            out.append({"key": f"fx-{db.execute('SELECT last_insert_rowid()').fetchone()[0]}", "kind": "loot-card",
                        "data": {"chest": row["id"], "i": i}})
        db.commit()
        return {"ok": True, "fx": out}
