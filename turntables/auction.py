"""Аукцион: лоты, ставки героев и соперников, «Раз, два, три», молоток и расчёт.

Мастер собирает лоты и соперников, открывает торги отряду, выставляет лот. Игроки ставят со своих экранов, за соперников ставит Мастер.
Отсчёт считает сервер: count_at — когда сказали «Раз»; прошло три счёта — лот продан при первом же запросе любого экрана (tick).

Как хранится. auctions — торги (draft | open | closed | gone), rev растёт от каждой ставки: по нему страницы понимают, что пора
перечитать себя. auction_lots — лот: name и data как у товара лавки, вместе с тайным; floor — тайный минимум продавца; round — который
раз лот выставлен, ставки прошлых раз не считаются. auction_bids — ставки и конверты, снятые помечены void. auction_foes — соперники
с тайным кошельком. auction_pools — складчины.

Тайна. Игроку и телевизору всё отдаёт public(): минимум, пределы, правда о лоте, чужие кошельки и доли туда не попадают.
Деньги уходят только при продаже (settle), одним действием с отменой в логе.

Подключение: install(app_module) в конце app.py, после лавки: берёт у неё товары, подсказки и сумку (a.shop_kit).
"""
import json
import time

from flask import abort, flash, g, redirect, render_template, request, url_for

from turntables import generators as G
from turntables import inventory, loot_cards, money
from turntables.shop import Stop, dumps, jload, price_of, read_price, secret, words

SCHEMA = """
CREATE TABLE IF NOT EXISTS auctions (              -- торги (turntables/auction.py)
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    gm_id       INTEGER,                           -- кто ведёт: на него пишется продажа, даже если молоток ударил по часам
    title       TEXT NOT NULL,
    host        TEXT NOT NULL DEFAULT '',          -- имя ведущего
    status      TEXT NOT NULL DEFAULT 'draft',     -- draft | open | closed | gone
    tv          INTEGER NOT NULL DEFAULT 1,
    catalog     INTEGER NOT NULL DEFAULT 1,        -- игроки видят список лотов заранее
    pace        INTEGER NOT NULL DEFAULT 3,        -- секунд на каждый счёт
    lot_id      INTEGER,                           -- лот, который сейчас на сцене
    count_at    REAL,                              -- когда начали считать, время сервера
    line        TEXT NOT NULL DEFAULT '',          -- своя фраза ведущего
    problem     TEXT NOT NULL DEFAULT '',          -- почему продажа не прошла: видит Мастер
    rev         INTEGER NOT NULL DEFAULT 1,
    created_at  TEXT NOT NULL,
    opened_at   TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS auctions_campaign ON auctions (campaign_id, status);
CREATE TABLE IF NOT EXISTS auction_lots (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    auction_id INTEGER NOT NULL REFERENCES auctions(id) ON DELETE CASCADE,
    sort       INTEGER NOT NULL DEFAULT 0,
    name       TEXT NOT NULL,                      -- как видят игроки
    kind       TEXT NOT NULL,                      -- вид вещи или deed — не вещь
    weight     REAL NOT NULL DEFAULT 0,
    qty        INTEGER NOT NULL DEFAULT 1,
    data       TEXT NOT NULL DEFAULT '{}',         -- вместе с тайным, игрокам только через public()
    base       INTEGER,                            -- цена справочника в медных
    start      INTEGER NOT NULL,
    step       INTEGER NOT NULL,
    floor      INTEGER,                            -- тайный минимум продавца
    mode       TEXT NOT NULL DEFAULT 'open',       -- open | sealed (конверты)
    seller_id  INTEGER,                            -- герой, чья это вещь
    item_id    INTEGER,
    pitch      TEXT NOT NULL DEFAULT '',           -- что говорит ведущий
    truth      TEXT NOT NULL DEFAULT '',           -- правда: видит только Мастер
    gift       TEXT NOT NULL DEFAULT '',           -- что узнает победитель
    hints      TEXT NOT NULL DEFAULT '{}',         -- {герой: что ему шепнул Мастер}
    round      INTEGER NOT NULL DEFAULT 0,
    revealed   INTEGER NOT NULL DEFAULT 0,         -- конверты вскрыты
    status     TEXT NOT NULL DEFAULT 'wait',       -- wait | live | sold | passed
    won        TEXT NOT NULL DEFAULT '{}'          -- чем кончилось
);
CREATE INDEX IF NOT EXISTS auction_lots_auction ON auction_lots (auction_id, sort);
CREATE TABLE IF NOT EXISTS auction_foes (          -- соперники, за них ставит Мастер
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    auction_id INTEGER NOT NULL REFERENCES auctions(id) ON DELETE CASCADE,
    name       TEXT NOT NULL,
    npc_id     INTEGER,
    look       TEXT NOT NULL DEFAULT 'hood',
    purse      INTEGER,                            -- деньги на весь вечер; NULL — без предела
    limits     TEXT NOT NULL DEFAULT '{}',         -- {лот: предел}
    out        TEXT NOT NULL DEFAULT ''            -- «лот:круг», на котором сказал «пас»
);
CREATE TABLE IF NOT EXISTS auction_bids (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    lot_id     INTEGER NOT NULL,
    round      INTEGER NOT NULL,
    kind       TEXT NOT NULL,                      -- pc | foe | pool
    who        INTEGER NOT NULL,
    cp         INTEGER NOT NULL,
    status     TEXT NOT NULL DEFAULT 'ok',         -- ok | void
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS auction_bids_lot ON auction_bids (lot_id, round);
CREATE TABLE IF NOT EXISTS auction_pools (         -- скинулись
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    lot_id     INTEGER NOT NULL,
    round      INTEGER NOT NULL,
    starter    INTEGER NOT NULL,
    shares     TEXT NOT NULL,                      -- [{"h": герой, "cp": не больше, "ok": согласен}]
    status     TEXT NOT NULL DEFAULT 'open'        -- open | ready | off
);
CREATE INDEX IF NOT EXISTS auction_pools_lot ON auction_pools (lot_id, round);
"""
UNDO_TABLES = ("auction_lots",)
LOOKS = [("hood", "Капюшон"), ("hat", "Широкая шляпа"), ("lady", "Дама"), ("beard", "Борода"), ("elf", "Острые уши"), ("mask", "Маска"), ("noble", "Вельможа"), ("bald", "Лысый")]
PACES = (2, 3, 4, 5, 6)
MAX_LOTS, MAX_FOES = 60, 12
DEED = "deed"
KINDS = inventory.KINDS + [(DEED, "Не вещь: карта, услуга, сведения")]
STEPS = ((100, 10), (1000, 100), (5000, 500), (10000, 1000), (50000, 2500), (200000, 5000), (500000, 10000))     # до какой цены — какой шаг, в медных
clock = time.time          # тесты подменяют


def auto_step(cp):
    """Шаг торгов по начальной цене: примерно двадцатая часть, круглым числом."""
    return next((s for top, s in STEPS if cp < top), 50000)


def split(shares, price):
    """Кто сколько платит в складчине: по долям, не больше своей. shares — [(герой, не больше)] с суммой не меньше цены."""
    total = sum(cp for _, cp in shares)
    pay = [[h, price * cp // total] for h, cp in shares]
    left = price - sum(cp for _, cp in pay)
    while left > 0:
        for row, (_, cap) in zip(pay, shares):
            if left and row[1] < cap:
                row[1], left = row[1] + 1, left - 1
    return [(h, cp) for h, cp in pay if cp]


def install(a):
    app, get_db, kit = a.app, a.get_db, a.shop_kit
    a.affliction_tables = tuple(a.affliction_tables) + UNDO_TABLES

    # ------------------------------------------------------------------ что лежит в базе
    def auction_of(aid):
        row = get_db().execute("SELECT * FROM auctions WHERE id = ? AND status != 'gone'", (aid,)).fetchone()
        if row is None:
            abort(404)
        a.get_campaign(row["campaign_id"])
        return row

    def opened(cid):
        return get_db().execute("SELECT * FROM auctions WHERE campaign_id = ? AND status = 'open' ORDER BY id DESC", (cid,)).fetchone()

    def lot_row(r):
        return dict(r, data=jload(r["data"]), hints=jload(r["hints"]), won=jload(r["won"]))

    def lots_of(aid):
        return [dict(lot_row(r), no=i) for i, r in enumerate(get_db().execute("SELECT * FROM auction_lots WHERE auction_id = ? ORDER BY sort, id", (aid,)), 1)]

    def lot_of(au, lid):
        lot = next((x for x in lots_of(au["id"]) if x["id"] == lid), None)
        if lot is None:
            raise Stop("Этого лота уже нет.")
        return lot

    def current(au, lots=None):
        """Лот на сцене: идёт сейчас или только что ушёл."""
        return next((x for x in (lots if lots is not None else lots_of(au["id"])) if x["id"] == au["lot_id"] and x["status"] != "wait"), None)

    def foes_of(aid):
        return [dict(r, limits=jload(r["limits"])) for r in get_db().execute("SELECT * FROM auction_foes WHERE auction_id = ? ORDER BY id", (aid,))]

    def bids_of(lot):
        """Живые ставки: последняя — лидер. У конвертов при равной сумме выше тот, кто положил раньше."""
        rows = [dict(r) for r in get_db().execute("SELECT * FROM auction_bids WHERE lot_id = ? AND round = ? AND status = 'ok'", (lot["id"], lot["round"]))]
        return sorted(rows, key=lambda b: (b["cp"], -b["id"]))

    def pools_of(lot, *statuses):
        rows = get_db().execute("SELECT * FROM auction_pools WHERE lot_id = ? AND round = ? ORDER BY id", (lot["id"], lot["round"]))
        return [dict(r, shares=json.loads(r["shares"])) for r in rows if not statuses or r["status"] in statuses]

    def in_pool(pool, chid):
        return any(s["h"] == chid for s in pool["shares"])

    def next_price(lot, bids):
        return bids[-1]["cp"] + lot["step"] if bids and lot["mode"] == "open" else lot["start"]

    def paused(cid):
        """Бой или перерыв: ставки не принимаются, отсчёт стоит."""
        if get_db().execute("SELECT 1 FROM combats WHERE campaign_id = ?", (cid,)).fetchone():
            return "Идёт бой, торги подождут."
        ses = a.running_session(cid)
        return "Перерыв, торги подождут." if ses and ses["break_until"] and ses["break_until"] > a.now() else ""

    def everyone(cid):
        """Все, кто может торговаться: живые согласованные герои, вместе с тайными. Для расчётов, не для показа."""
        if "auc_heroes" not in g:
            g.auc_heroes = {}
        if cid not in g.auc_heroes:
            g.auc_heroes[cid] = {ch["id"]: ch for ch in a.load_characters("c.campaign_id = ?", (cid,), everyone=True) if ch["status"] == "alive" and ch["approval"] == "approved"}
        return g.auc_heroes[cid]

    def purse(chid):
        return money.total(a.load_char_state(chid)["coins"])

    def touch(au, **cols):
        cols = {**cols, "rev": au["rev"] + 1}
        get_db().execute(f"UPDATE auctions SET {', '.join(k + ' = ?' for k in cols)} WHERE id = ?", (*cols.values(), au["id"]))

    def spent(foe, lots):
        return sum(x["won"].get("cp", 0) for x in lots if x["status"] == "sold" and x["won"].get("kind") == "foe" and x["won"].get("who") == foe["id"])

    def foe_limit(foe, lot, lots):
        """До скольких пойдёт соперник за этот лот; None — без предела."""
        have = [v for v in (foe["limits"].get(str(lot["id"])), None if foe["purse"] is None else max(0, foe["purse"] - spent(foe, lots))) if v is not None]
        return min(have) if have else None

    # ------------------------------------------------------------------ кто есть кто
    def face(chid):
        if "auc_faces" not in g:
            g.auc_faces = {}
        if chid not in g.auc_faces:
            g.auc_faces[chid] = kit.face(chid)
        return g.auc_faces[chid]

    def foe_face(foe):
        """Соперник глазами игроков: портрет НПС — только если Мастер его уже открыл."""
        src, mask = "", foe["id"] % 40
        if foe["npc_id"]:
            r = get_db().execute("SELECT portrait, portrait_mask, revealed FROM npcs WHERE id = ?", (foe["npc_id"],)).fetchone()
            if r and r["portrait"] and "portrait" in json.loads(r["revealed"] or "[]"):
                src = url_for("portrait_file", name=r["portrait"])
                mask = r["portrait_mask"] if r["portrait_mask"] >= 0 else mask
        return {"n": foe["name"], "src": src, "mask": mask, "look": foe["look"]}

    def person(kind, who, foes, pools):
        """Кто поставил — для всех. key одинаков у одного участника, по нему сцена узнаёт лидера."""
        out = {"key": f"{kind}-{who}", "kind": kind}
        if kind == "foe":
            foe = next((f for f in foes if f["id"] == who), None)
            return {**out, **(foe_face(foe) if foe else {"n": "Гость", "src": "", "mask": 0, "look": "hood"})}
        if kind == "pool":
            pool = next((p for p in pools if p["id"] == who), None)
            many = [face(s["h"]) for s in pool["shares"]] if pool else []
            return {**out, "n": ", ".join([f["n"] for f in many if f["n"]] + ["кто-то из отряда"] * any(not f["n"] for f in many)) or "Складчина", "src": "", "mask": many[0].get("mask", 0) if many else 0, "many": many}
        f = face(who)
        return {**out, **f, "n": f["n"] or "Кто-то из отряда"}

    def gm_name(kind, who, foes, pools):
        """То же для Мастера: тайный герой назван."""
        if kind == "foe":
            return next((f["name"] for f in foes if f["id"] == who), "Гость")
        ids = [s["h"] for p in pools if p["id"] == who for s in p["shares"]] if kind == "pool" else [who]
        rows = {r["id"]: r["name"] for r in get_db().execute(f"SELECT id, name FROM characters WHERE id IN ({', '.join('?' * len(ids))})", ids)} if ids else {}
        return ", ".join(rows.get(i, "Герой удалён") for i in ids) or "Складчина"

    # ------------------------------------------------------------------ что видят все: игроки и телевизор
    def pub_lot(x):
        d = a.item_public_data(x["data"])
        deed = x["kind"] == DEED
        look = {"name": x["name"], "kind": x["kind"], "data": d}
        return {"id": x["id"], "no": x["no"], "name": x["name"], "qty": x["qty"], "icon": "u-scroll" if deed else kit.icon_of(x), "pic": a.item_pic(d),
                "sum": "" if deed else "Свойства неизвестны" if d.get("unid") else inventory.summary(look), "notes": "" if d.get("unid") else d.get("notes") or "",
                "unid": bool(d.get("unid")), "magic": bool(not d.get("unid") and not deed and secret(x["kind"], d)), "pitch": x["pitch"],
                "mode": x["mode"], "start": x["start"], "start_t": G.price_text(x["start"]), "status": x["status"],
                "sold": G.price_text(x["won"]["cp"]) if x["status"] == "sold" else ""}

    def count_now(au):
        if au["count_at"] is None:
            return None
        return {"ms": max(0, int((clock() - au["count_at"]) * 1000)), "pace": au["pace"] * 1000}

    def host_line(au, lot, lead, price_t):
        """Что говорит ведущий: своя фраза Мастера или готовая. Имена не склоняются."""
        if au["line"]:
            return au["line"]
        if lot is None:
            return "Торги скоро начнутся"
        if lot["status"] == "sold":
            return f"Продано! {lead['n']}, {price_t}" if lead else "Продано!"
        if lot["status"] == "passed":
            return "Продавец не согласился на такую цену" if lot["won"].get("why") == "low" else "Ставок нет, лот снят" if lot["won"].get("why") == "none" else "Лот снят с торгов"
        if lot["mode"] == "sealed":
            return "Конверты вскрыты" if lot["revealed"] else "Кладите ставки в конверты"
        return f"{lead['n']}: {price_t}. Кто больше?" if lead else f"Начальная цена {price_t}. Кто начнёт?"

    def public(au):
        """Торги глазами любого игрока. Только отсюда данные уходят игрокам и на телевизор."""
        lots, foes = lots_of(au["id"]), foes_of(au["id"])
        lot = current(au, lots)
        out = {"id": au["id"], "rev": au["rev"], "title": au["title"], "host": au["host"], "count": count_now(au), "paused": paused(au["campaign_id"]), "lot": None, "lead": None, "bids": [], "envelopes": [],
               "catalog": [pub_lot(x) for x in lots] if au["catalog"] else [], "total": len(lots) if au["catalog"] else 0}
        lead = None
        if lot:
            bids, pools, shut = bids_of(lot), pools_of(lot), lot["mode"] == "sealed" and not lot["revealed"] and lot["status"] == "live"
            who = lambda b: person(b["kind"], b["who"], foes, pools)      # noqa: E731
            if shut:
                out["envelopes"] = [who(b) for b in sorted(bids, key=lambda b: b["id"])]
            elif lot["status"] != "passed" or lot["won"].get("why") != "off":
                out["bids"] = [{"id": b["id"], "who": who(b), "cp": b["cp"], "t": G.price_text(b["cp"])} for b in bids]
                lead = out["bids"][-1]["who"] if bids else None
            top = None if shut or not bids else bids[-1]["cp"]
            out.update(lead=lead, price=top if top is not None else lot["start"], price_t=G.price_text(top if top is not None else lot["start"]), next=next_price(lot, bids) if not shut else lot["start"],
                       lot=dict(pub_lot(lot), step=lot["step"], step_t=G.price_text(lot["step"]), revealed=bool(lot["revealed"]), round=lot["round"],
                                why=lot["won"].get("why", ""), key=f"{lot['id']}-{lot['round']}"))
            out["next_t"] = G.price_text(out["next"])
        out["line"] = host_line(au, lot, lead, out.get("price_t", ""))
        out["foes"] = [dict(foe_face(f), key=f"foe-{f['id']}", out=bool(lot and f["out"] == f"{lot['id']}:{lot['round']}")) for f in foes]
        return out

    seen = {}          # (торги, игрок) → когда его открытое окно спрашивало в последний раз

    def tell(au, ch, text, here=""):
        """Уведомление владельцу героя. Кто смотрит в зал, и так всё видит: плашка только закрыла бы ему кнопки."""
        if time.monotonic() - seen.get((au["id"], ch["owner_id"]), -99) < 4:
            g.setdefault("owner_toasts", {})[(ch["owner_id"], ch["id"])] = ("own", None)
        else:
            kit.tell(ch, text, here or url_for("auction", aid=au["id"], hero=ch["id"]))

    # ------------------------------------------------------------------ расчёт
    def finish(lot, status, won):
        get_db().execute("UPDATE auction_lots SET status = ?, won = ? WHERE id = ?", (status, dumps(won), lot["id"]))

    def void(au, bid, why):
        """Ставку снять, счёт остановить: цена возвращается к предыдущей, Мастер видит причину."""
        get_db().execute("UPDATE auction_bids SET status = 'void' WHERE id = ?", (bid["id"],))
        touch(au, count_at=None, line="", problem=why)

    def as_gm(au, lid):
        """Продажу пишем на ведущего: молоток мог ударить по запросу игрока или телевизора."""
        get_db().execute("UPDATE log_entries SET user_id = ? WHERE id = ?", (au["gm_id"], lid))

    def drop_lot(au, lot, why):
        finish(lot, "passed", {"why": why})
        touch(au, count_at=None, line="", problem="")
        as_gm(au, a.log_event(au["campaign_id"], f"Аукцион: «{lot['name']}» не продан", kind="info"))

    def settle(au, lot, force=False):
        """Молоток. Продаёт лидеру, снимает лот или, если лидер не может заплатить, снимает его ставку."""
        db, cid, bids = get_db(), au["campaign_id"], bids_of(lot)
        if not bids:
            return drop_lot(au, lot, "none")
        top, heroes = bids[-1], everyone(cid)
        if lot["floor"] and top["cp"] < lot["floor"] and not force:
            return drop_lot(au, lot, "low")
        foes, pools = foes_of(au["id"]), pools_of(lot)
        name, cp, pay, taker = gm_name(top["kind"], top["who"], foes, pools), top["cp"], [], None
        if top["kind"] == "pc":
            pay, taker = [(top["who"], cp)], top["who"]
        elif top["kind"] == "pool":
            pool = next((p for p in pools if p["id"] == top["who"]), None)
            if pool is None or sum(s["cp"] for s in pool["shares"]) < cp:
                return void(au, top, "Складчина распалась. Ставка снята.")
            pay, taker = split([(s["h"], s["cp"]) for s in pool["shares"]], cp), pool["starter"]
        for chid in dict.fromkeys([h for h, _ in pay] + ([taker] if taker else [])):
            if chid not in heroes:
                return void(au, top, f"{gm_name('pc', chid, [], [])}: герой больше не может торговаться. Ставка снята.")
        for chid, part in pay:
            if purse(chid) < part:
                return void(au, top, f"{heroes[chid]['name']}: денег уже не хватает. Ставка снята.")
        item = None
        if lot["seller_id"]:
            item = next((i for i in a.load_items(lot["seller_id"]) if i["id"] == lot["item_id"]), None) if lot["seller_id"] in heroes else None
            no = "вещи в сумке уже нет" if item is None or item["qty"] < lot["qty"] else kit.why_not(item["data"])
            if no:
                return touch(au, count_at=None, problem=f"«{lot['name']}» не продать: {no}.")
        # снимок: лот снова ждёт, деньги и вещи на прежних местах
        db.execute("UPDATE auction_lots SET status = 'wait', revealed = 0, won = '{}' WHERE id = ?", (lot["id"],))
        snap = a.Snapshot().row("auction_lots", lot["id"])
        for chid in dict.fromkeys([h for h, _ in pay] + [h for h in (taker, lot["seller_id"]) if h]):
            snap.char(chid)
        for chid, part in pay:
            st = a.load_char_state(chid)
            st["coins"] = {**st["coins"], **money.pay(st["coins"], part)}
            a.save_char_state(chid, st)
        if item:
            snap.item(item["id"])
            if item["qty"] == lot["qty"]:
                db.execute("DELETE FROM items WHERE id = ?", (item["id"],))
            else:
                db.execute("UPDATE items SET qty = qty - ? WHERE id = ?", (lot["qty"], item["id"]))
            st, back = a.load_char_state(lot["seller_id"]), cp
            for k in money.CHANGE:
                n, back = divmod(back, money.VALUE[k])
                st["coins"][k] = int(st["coins"].get(k, 0) or 0) + n
            a.save_char_state(lot["seller_id"], st)
        if taker and lot["kind"] != DEED:
            src = item or lot
            kit.add_item(heroes[taker], snap, {"name": src["name"], "kind": src["kind"], "weight": src["weight"], "data": src["data"]}, lot["qty"])
        finish(lot, "sold", {"kind": top["kind"], "who": top["who"], "cp": cp, "pay": pay, "taker": taker, "name": name})
        touch(au, count_at=None, line="", problem="")
        what = f"«{lot['name']}»" + (f" ×{lot['qty']}" if lot["qty"] > 1 else "")
        for chid, part in pay:
            tell(au, heroes[chid], f"{heroes[chid]['name']}: {what} куплено на аукционе, заплачено {G.price_text(part)}")
        if item:
            tell(au, heroes[lot["seller_id"]], f"{heroes[lot['seller_id']]['name']}: {what} продано на аукционе за {G.price_text(cp)}")
        text = f"Аукцион: {what} продано за {G.price_text(cp)}. Купили: {name}" if top["kind"] == "pool" else f"Аукцион: {what} продано за {G.price_text(cp)}. Покупатель: {name}"
        as_gm(au, a.log_event(cid, text + (f". Продавец: {heroes[lot['seller_id']]['name']}" if item else ""), kind="item", undo=snap.dump()))

    def due(au):
        return au["count_at"] is not None and clock() - au["count_at"] >= au["pace"] * 3

    def tick(aid):
        """Часы торгов: пора — ударить молотком; начался бой или перерыв — остановить счёт. Зовёт любой опрос, до чтения и до действия."""
        db = get_db()
        au = db.execute("SELECT * FROM auctions WHERE id = ?", (aid,)).fetchone()
        if au is None or au["count_at"] is None or not (due(au) or paused(au["campaign_id"])):
            return
        if not db.in_transaction:
            db.execute("BEGIN IMMEDIATE")
        au = db.execute("SELECT * FROM auctions WHERE id = ?", (aid,)).fetchone()       # пока ждали базу, молоток мог ударить другой запрос
        if au["count_at"] is not None:
            lot = current(au)
            if paused(au["campaign_id"]) or lot is None or lot["status"] != "live" or au["status"] != "open":
                touch(au, count_at=None)
            elif due(au):
                settle(au, lot)
            a.bump(au["campaign_id"])
        db.commit()
        g.pop("auc_heroes", None)

    # ------------------------------------------------------------------ ставки
    def live_lot(au, f):
        """Лот, по которому пришло действие: тот, что игрок видел, и он ещё идёт."""
        lot = current(au)
        if au["status"] != "open":
            raise Stop("Торги закрыты.")
        if lot is None or f"{lot['id']}-{lot['round']}" != f.get("lot"):
            raise Stop("Этот лот уже ушёл.")
        if lot["status"] != "live" or due(au):
            raise Stop("Молоток уже ударил.")
        stop = paused(au["campaign_id"])
        if stop:
            raise Stop(stop)
        return lot

    def bid(au, lot, kind, who, cp, top_up=None):
        """Записать ставку или конверт. top_up — сколько денег у ставящего (None — не проверяем)."""
        bids, db = bids_of(lot), get_db()
        if cp is None:
            raise Stop("Впишите сумму.")
        mine = next((b for b in bids if (b["kind"], b["who"]) == (kind, who)), None)
        if lot["mode"] == "sealed":
            if lot["revealed"]:
                raise Stop("Конверты уже вскрыты.")
            if cp < lot["start"]:
                raise Stop(f"Начальная цена {G.price_text(lot['start'])}.")
        else:
            if bids and mine is bids[-1]:
                if cp == mine["cp"]:
                    return              # двойное нажатие: эта ставка уже принята
                raise Stop("Ваша ставка и так первая.")
            low = next_price(lot, bids)
            if cp < low:
                raise Stop((f"{G.price_text(cp)} уже дали. " if bids and cp <= bids[-1]["cp"] else "") + f"Следующая ставка — от {G.price_text(low)}.")
        if top_up is not None and cp > top_up:
            raise Stop(f"Не хватает {G.price_text(cp - top_up)}.")
        if lot["mode"] == "sealed" and mine:
            db.execute("UPDATE auction_bids SET status = 'void' WHERE id = ?", (mine["id"],))
        db.execute("INSERT INTO auction_bids (lot_id, round, kind, who, cp, created_at) VALUES (?, ?, ?, ?, ?, ?)", (lot["id"], lot["round"], kind, who, cp, a.now()))
        touch(au, count_at=None, line="", problem="")

    def hero_bid(au, lot, chid, cp):
        if lot["seller_id"] == chid:
            raise Stop("Это ваш лот.")
        if any(in_pool(p, chid) for p in pools_of(lot, "ready")):
            raise Stop("Вы в складчине: ставьте вместе.")
        bid(au, lot, "pc", chid, cp, purse(chid))

    def pool_of(lot, f, *statuses):
        pool = next((p for p in pools_of(lot, *statuses) if p["id"] == f.get("pool", type=int)), None)
        if pool is None:
            raise Stop("Этой складчины уже нет.")
        return pool

    def leads(lot, kind, who):
        bids = bids_of(lot)
        return bool(bids) and (bids[-1]["kind"], bids[-1]["who"]) == (kind, who)

    def pool_new(au, lot, ch, f):
        """Предложить скинуться: у каждого — сколько он даёт самое большее. Пусто — не участвует."""
        heroes, shares = everyone(au["campaign_id"]), []
        for chid in heroes:
            cp = read_price(f.get(f"share_{chid}"))
            if cp:
                if chid != ch["id"] and face(chid)["n"] == "":
                    abort(403)
                shares.append({"h": chid, "cp": cp, "ok": chid == ch["id"]})
        mine = next((s for s in shares if s["h"] == ch["id"]), None)
        if mine is None:
            raise Stop("Впишите и свою долю.")
        if len(shares) < 2:
            raise Stop("Впишите, сколько даёт кто-то ещё.")
        if any(s["h"] == lot["seller_id"] for s in shares):
            raise Stop("Продавец не может покупать свой лот.")
        if mine["cp"] > purse(ch["id"]):
            raise Stop(f"У вас только {G.price_text(purse(ch['id']))}.")
        if any(in_pool(p, s["h"]) for p in pools_of(lot, "open", "ready") for s in shares):
            raise Stop("Кто-то из этих героев уже в другой складчине.")
        if sum(s["cp"] for s in shares) < next_price(lot, bids_of(lot)):
            raise Stop(f"Вместе получается {G.price_text(sum(s['cp'] for s in shares))}, а ставка уже от {G.price_text(next_price(lot, bids_of(lot)))}.")
        get_db().execute("INSERT INTO auction_pools (lot_id, round, starter, shares) VALUES (?, ?, ?, ?)", (lot["id"], lot["round"], ch["id"], json.dumps(shares)))
        for s in shares:
            if s["h"] != ch["id"]:
                kit.tell(heroes[s["h"]], f"{ch['name']}: предлагает скинуться на «{lot['name']}». Ваша доля до {G.price_text(s['cp'])}", url_for("auction", aid=au["id"], hero=s["h"]))
        touch(au)
        return "Предложение отправлено."

    def pool_answer(au, lot, ch, f):
        pool, yes = pool_of(lot, f, "open", "ready"), f.get("v") == "yes"
        mine = next((s for s in pool["shares"] if s["h"] == ch["id"]), None) or abort(403)
        if yes and mine["ok"]:
            return
        if not yes and leads(lot, "pool", pool["id"]):
            raise Stop("Ваша складчина сейчас первая. Выйти можно, когда её перебьют.")
        if yes and mine["cp"] > purse(ch["id"]):
            raise Stop(f"У вас только {G.price_text(purse(ch['id']))}.")
        mine["ok"] = yes
        status = "off" if not yes else "ready" if all(s["ok"] for s in pool["shares"]) else "open"
        db = get_db()
        db.execute("UPDATE auction_pools SET shares = ?, status = ? WHERE id = ?", (json.dumps(pool["shares"]), status, pool["id"]))
        if status == "off":           # конверт от складчины, которой больше нет, не считается
            db.execute("UPDATE auction_bids SET status = 'void' WHERE lot_id = ? AND round = ? AND kind = 'pool' AND who = ?", (lot["id"], lot["round"], pool["id"]))
        if status != "open":
            heroes = everyone(au["campaign_id"])
            for s in pool["shares"]:
                if s["h"] != ch["id"] and s["h"] in heroes:
                    tell(au, heroes[s["h"]], "Складчина собрана, можно ставить" if yes else f"{ch['name']}: не участвует в складчине")
        touch(au)

    def pool_bid(au, lot, ch, f):
        pool = pool_of(lot, f, "ready")
        if not in_pool(pool, ch["id"]):
            abort(403)
        bids = bids_of(lot)
        if lot["mode"] == "open" and bids and bids[-1]["kind"] == "pc" and in_pool(pool, bids[-1]["who"]):
            raise Stop("Ставка одного из вас и так первая.")
        for s in pool["shares"]:
            if purse(s["h"]) < s["cp"]:
                raise Stop("У кого-то из складчины уже нет таких денег.")
        bid(au, lot, "pool", pool["id"], read_price(f.get("cp_t")) if f.get("cp_t") else f.get("cp", type=int), sum(s["cp"] for s in pool["shares"]))

    def play(au, f):
        """Действие игрока за своего героя (или Мастера в окне игрока)."""
        ch = next((c for c in kit.heroes_of(au["campaign_id"]) if c["id"] == f.get("hero", type=int)), None) or abort(403)
        lot, act = live_lot(au, f), f.get("action")
        if act == "bid":
            hero_bid(au, lot, ch["id"], read_price(f.get("cp_t")) if f.get("cp_t") else f.get("cp", type=int))
        elif act == "pool":
            return pool_new(au, lot, ch, f)
        elif act == "pool_answer":
            return pool_answer(au, lot, ch, f)
        elif act == "pool_bid":
            pool_bid(au, lot, ch, f)
        else:
            abort(400)
        return None

    # ------------------------------------------------------------------ лоты и соперники
    def prices(f, base=None, qty=1):
        """Начальная цена, шаг, тайный минимум из формы. Пусто: половина цены справочника и круглый шаг."""
        start = read_price(f.get("start"))
        if start is None and base:
            start = max(1, base * qty // 2)
        if not start:
            raise Stop("Назовите начальную цену.")
        step = read_price(f.get("step")) or auto_step(start)
        floor = read_price(f.get("floor"))
        return {"start": start, "step": step, "floor": floor or None, "mode": "sealed" if f.get("mode") == "sealed" else "open",
                "pitch": (f.get("pitch") or "").strip()[:360], "truth": (f.get("truth") or "").strip()[:750], "gift": (f.get("gift") or "").strip()[:1200]}

    def count_of(f):
        n = words(f.get("qty")) or "1"
        if not (n.isdigit() and 1 <= int(n) <= 9999):
            raise Stop("Сколько штук: от 1 до 9999.")
        return int(n)

    def put_lot(au, x):
        db = get_db()
        have = db.execute("SELECT COUNT(*), COALESCE(MAX(sort), 0) FROM auction_lots WHERE auction_id = ?", (au["id"],)).fetchone()
        if have[0] >= MAX_LOTS:
            raise Stop(f"Лотов может быть {MAX_LOTS}.")
        x = dict(x, auction_id=au["id"], sort=have[1] + 1)
        db.execute(f"INSERT INTO auction_lots ({', '.join(x)}) VALUES ({', '.join('?' * len(x))})", tuple(x.values()))
        touch(au)

    def lot_add(au, f):
        name = words(f.get("name"))
        if not name:
            raise Stop("Впишите, что выставить.")
        n = count_of(f)
        if f.get("kind") == DEED:
            data = {}
            if (f.get("notes") or "").strip():
                data["notes"] = f["notes"].strip()[:1200]
            a.item_pic_take(f.get, data)
            return put_lot(au, {"name": name, "kind": DEED, "data": dumps(data), "qty": 1, **prices(f)})
        x = kit.make_good(au["campaign_id"], {**f.to_dict(), "price": "", "qty": ""})
        base = x["base"] // x["per"] if x["base"] else None
        put_lot(au, {**{k: x[k] for k in ("name", "kind", "weight", "data")}, "qty": n, "base": base, **prices(f, None if secret(x["kind"], jload(x["data"])) else base, n)})
        if jload(x["data"]).get("true_psn"):
            return f"Отряд этот яд не знает, поэтому видит «{x['name']}»."

    def lot_hero(au, f):
        """Вещь из сумки героя: до молотка остаётся у него."""
        iid = f.get("item", type=int)
        for ch in everyone(au["campaign_id"]).values():
            it = next((i for i in a.load_items(ch["id"]) if i["id"] == iid), None)
            if it:
                break
        else:
            raise Stop("Выберите вещь.")
        no, n = kit.why_not(it["data"]), count_of(f)
        if no:
            raise Stop(f"«{it['name']}» продать нельзя: {no}.")
        if n > it["qty"]:
            raise Stop(f"«{it['name']}»: в сумке {it['qty']}.")
        if any(x["item_id"] == iid and x["status"] != "sold" for x in lots_of(au["id"])):
            raise Stop(f"«{it['name']}» уже среди лотов.")
        put_lot(au, {"name": it["name"], "kind": it["kind"], "weight": it["weight"], "data": dumps(it["data"]), "qty": n, "seller_id": ch["id"], "item_id": iid, **prices(f)})
        kit.tell(ch, f"{ch['name']}: «{it['name']}» пойдёт на аукцион", url_for("character_view", cid=ch["id"]) + "#inventory")

    def lot_save(au, f):
        lot = lot_of(au, f.get("id", type=int))
        if lot["status"] in ("live", "sold"):
            raise Stop("Лот уже на торгах, его не поменять.")
        cols = prices(f)
        name = words(f.get("name")) or lot["name"]
        if not lot["seller_id"]:
            cols["name"] = name
        limits = {foe["id"]: read_price(f.get(f"lim_{foe['id']}")) for foe in foes_of(au["id"])}
        db = get_db()
        db.execute(f"UPDATE auction_lots SET {', '.join(k + ' = ?' for k in cols)} WHERE id = ?", (*cols.values(), lot["id"]))
        for foe in foes_of(au["id"]):
            v = {k: n for k, n in {**foe["limits"], str(lot["id"]): limits[foe["id"]]}.items() if n}
            db.execute("UPDATE auction_foes SET limits = ? WHERE id = ?", (json.dumps(v), foe["id"]))
        touch(au)
        return "Лот сохранён."

    def forget_redo(cid, lid):
        """«Повторить» отменённую продажу нельзя, когда лот снова в деле: деньги ушли бы второй раз."""
        get_db().execute("UPDATE log_entries SET redo = NULL WHERE campaign_id = ? AND undone = 1 AND redo LIKE ?", (cid, f'%"row:auction_lots:{lid}"%'))

    def foe_add(au, f):
        db = get_db()
        if len(foes_of(au["id"])) >= MAX_FOES:
            raise Stop(f"Соперников может быть {MAX_FOES}.")
        npc = db.execute("SELECT * FROM npcs WHERE id = ? AND campaign_id = ?", (f.get("npc", type=int), au["campaign_id"])).fetchone()
        name = words(f.get("name"), 75)
        if npc and not name:
            name = npc["name"] if "name" in json.loads(npc["revealed"] or "[]") else "Незнакомый гость"
        if not name:
            raise Stop("Впишите имя соперника или выберите НПС.")
        look = f.get("look") if f.get("look") in dict(LOOKS) else "hood"
        db.execute("INSERT INTO auction_foes (auction_id, name, npc_id, look, purse) VALUES (?, ?, ?, ?, ?)", (au["id"], name, npc["id"] if npc else None, look, read_price(f.get("purse"))))
        touch(au)

    # ------------------------------------------------------------------ действия Мастера
    def tv_on(au):
        scr = a.tv_screen()
        if scr["campaign_id"] == au["campaign_id"] and scr["page"] != "party":
            a.tv_screen_set(page="party", arg="", scroll=0)

    def off_stage(au):
        """Торги закрываются посреди лота: он возвращается в список."""
        get_db().execute("UPDATE auction_lots SET status = 'wait', won = '{}' WHERE auction_id = ? AND status = 'live'", (au["id"],))

    def edit(au, f):
        db, aid, cid, act = get_db(), au["id"], au["campaign_id"], f.get("action", "")
        foe = next((x for x in foes_of(aid) if x["id"] == f.get("foe", type=int)), None)
        if act.startswith("foe_") and act != "foe_add" and foe is None:
            raise Stop("Этого соперника уже нет.")
        if act == "set":
            k, v = f.get("k"), f.get("v")
            if k in ("title", "host"):
                touch(au, **{k: words(v, 150 if k == "title" else 75) or (au["title"] if k == "title" else "")})
            elif k == "pace" and v in map(str, PACES):
                touch(au, pace=int(v))
            elif k in ("tv", "catalog"):
                touch(au, **{k: int(v == "1")})
                if k == "tv" and v == "1" and au["status"] == "open":
                    tv_on(au)
            else:
                abort(400)
        elif act == "open":
            other = opened(cid)
            if other and other["id"] != aid:
                raise Stop(f"Сначала закройте «{other['title']}».")
            if not lots_of(aid):
                raise Stop("Добавьте хотя бы один лот.")
            touch(au, status="open", opened_at=a.now(), lot_id=None, count_at=None, line="", problem="")
            if au["tv"]:
                tv_on(au)
            a.notify_campaign(cid, f"Торги открыты: {au['title']}", url_for("auction", aid=aid))
            a.log_event(cid, f"Торги открыты: {au['title']}", kind="info")
        elif act in ("close", "remove"):
            off_stage(au)
            touch(au, status="closed" if act == "close" else "gone", lot_id=None, count_at=None, line="", problem="")
            if act == "remove":
                return url_for("auctions", cid=cid)
        elif act == "lot_add":
            return lot_add(au, f)
        elif act == "lot_hero":
            return lot_hero(au, f)
        elif act == "lot_save":
            return lot_save(au, f)
        elif act == "lot_del":
            lot = lot_of(au, f.get("id", type=int))
            if lot["status"] in ("live", "sold"):
                raise Stop("Лот уже на торгах, его не убрать.")
            forget_redo(cid, lot["id"])
            db.execute("DELETE FROM auction_lots WHERE id = ?", (lot["id"],))
            touch(au)
        elif act == "put":
            lot, now = lot_of(au, f.get("id", type=int)), current(au)
            if au["status"] != "open":
                raise Stop("Сначала откройте торги.")
            if now and now["status"] == "live":
                if now["id"] == lot["id"]:
                    return None
                raise Stop(f"Сначала закончите «{now['name']}».")
            if lot["status"] == "sold":
                raise Stop("Этот лот уже продан.")
            forget_redo(cid, lot["id"])
            db.execute("UPDATE auction_lots SET status = 'live', round = round + 1, revealed = 0, won = '{}' WHERE id = ?", (lot["id"],))
            touch(au, lot_id=lot["id"], count_at=None, line="", problem="")
        elif act == "whisper":
            lot, chid = lot_of(au, f.get("id", type=int)), f.get("hero", type=int)
            ch, text = everyone(cid).get(chid), (f.get("text") or "").strip()[:360]
            if ch is None:
                raise Stop("Выберите героя.")
            hints = {k: v for k, v in {**lot["hints"], str(chid): text}.items() if v}
            db.execute("UPDATE auction_lots SET hints = ? WHERE id = ?", (dumps(hints), lot["id"]))
            touch(au)
            if text and au["status"] == "open" and au["lot_id"] == lot["id"]:
                tell(au, ch, f"«{lot['name']}»: {text}")
            return "Видит только этот герой." if text else ""
        elif act == "foe_add":
            return foe_add(au, f)
        elif act == "foe_del":
            lot = current(au)
            if lot and lot["status"] == "live" and any((b["kind"], b["who"]) == ("foe", foe["id"]) for b in bids_of(lot)):
                raise Stop("У соперника есть ставка на этом лоте.")
            db.execute("DELETE FROM auction_foes WHERE id = ?", (foe["id"],))
            touch(au)
        elif act == "foe_purse":
            db.execute("UPDATE auction_foes SET purse = ? WHERE id = ?", (read_price(f.get("v")), foe["id"]))
            touch(au)
        elif act == "sell":           # ниже тайного минимума: продавец передумал
            lot = lot_of(au, f.get("id", type=int))
            if lot["status"] != "passed" or lot["won"].get("why") != "low" or lot["id"] != au["lot_id"]:
                raise Stop("Этот лот уже не продать.")
            settle(au, lot, force=True)
        elif act == "hammer" and not (current(au) and current(au)["status"] == "live"):
            return None               # второе нажатие: молоток уже ударил
        else:
            return stage(au, f, act, foe)
        return None

    def stage(au, f, act, foe):
        """Пульт: всё, что Мастер делает с лотом, который идёт."""
        db, lot = get_db(), live_lot(au, f)
        key, bids = f"{lot['id']}:{lot['round']}", bids_of(lot)
        shut = lot["mode"] == "sealed" and not lot["revealed"]
        if act == "count":
            if shut:
                raise Stop("Сначала вскройте конверты.")
            if au["count_at"] is None:
                touch(au, count_at=clock(), problem="")
        elif act == "stop":
            touch(au, count_at=None)
        elif act == "hammer":
            if shut:
                raise Stop("Сначала вскройте конверты.")
            settle(au, lot)
        elif act == "reveal":
            if not bids:
                raise Stop("Конвертов ещё нет.")
            db.execute("UPDATE auction_lots SET revealed = 1 WHERE id = ?", (lot["id"],))
            touch(au, line="")
        elif act == "drop":
            drop_lot(au, lot, "off")
        elif act == "line":
            touch(au, line=words(f.get("text"), 200))
        elif act == "unbid":
            if not bids:
                raise Stop("Ставок нет.")
            void(au, bids[-1], "")
        elif act == "foe_bid":
            bid(au, lot, "foe", foe["id"], read_price(f.get("cp_t")) if f.get("cp_t") else f.get("cp", type=int))
            db.execute("UPDATE auction_foes SET out = '' WHERE id = ?", (foe["id"],))
        elif act == "foe_pass":
            db.execute("UPDATE auction_foes SET out = ? WHERE id = ?", ("" if foe["out"] == key else key, foe["id"]))
            touch(au)
        elif act == "voice":
            kind, _, who = (f.get("who") or "").partition("-")
            cp = read_price(f.get("cp_t"))
            if kind == "pc" and who.isdigit() and int(who) in everyone(au["campaign_id"]):
                hero_bid(au, lot, int(who), cp)
            elif kind == "foe" and any(str(x["id"]) == who for x in foes_of(au["id"])):
                bid(au, lot, "foe", int(who), cp)
            else:
                raise Stop("Выберите, кто ставит.")
        elif act == "pool_off":
            pool = pool_of(lot, f, "open", "ready")
            db.execute("UPDATE auction_pools SET status = 'off' WHERE id = ?", (pool["id"],))
            db.execute("UPDATE auction_bids SET status = 'void' WHERE lot_id = ? AND round = ? AND kind = 'pool' AND who = ?", (lot["id"], lot["round"], pool["id"]))
            touch(au, count_at=None)
        else:
            abort(400)

    # ------------------------------------------------------------------ страницы
    QUIET = {"bid", "pool_bid", "foe_bid", "foe_pass", "voice", "unbid", "count", "stop", "line"}         # ставка — не повод перечитывать «Отряд» у всех

    def done(aid, fn, here):
        """Действие в одной транзакции: сперва часы, потом само действие. Ответ — JSON для fetch, иначе страница."""
        fetch, db = request.headers.get("X-Requested-With") == "fetch", get_db()
        if aid:
            tick(aid)
        db.execute("BEGIN IMMEDIATE")            # до чтения цены: из двух одинаковых ставок проходит одна
        try:
            cid, out = fn()
        except Stop as e:
            db.rollback()
            if fetch:
                return {"ok": False, "error": str(e)}, 409
            flash(str(e), "error")
            return redirect(here)
        if request.form.get("action") not in QUIET:
            a.bump(cid)
        db.commit()
        url = out if out and out.startswith("/") else here
        if fetch:
            return {"ok": True, "url": url, "text": "" if url == out else out or ""}
        return redirect(url)

    def ver(au):
        return f"{au['rev']}.{get_db().execute('SELECT live_version FROM campaigns WHERE id = ?', (au['campaign_id'],)).fetchone()[0]}"

    def lot_tip(x):
        """Строка тайного под названием лота: видит только Мастер."""
        if x["kind"] == DEED:
            return "не вещь"
        good = kit.gm_good(dict(x, price=None, per=1, sold=0, left=x["qty"]), 0)
        return good["tip"]

    def tv_note(au):
        if not au["tv"]:
            return ""
        if au["status"] != "open":
            return "Зал появится, когда торги откроются."
        scr = a.tv_screen()
        if scr["campaign_id"] != au["campaign_id"]:
            return "Телевизор сейчас показывает другую кампанию."
        return "" if scr["page"] == "party" else "Телевизор на другой странице. Торги идут на «Отряде»."

    def foe_view(foe, lot, lots, nxt):
        """Соперник у Мастера: сколько осталось и пойдёт ли он дальше."""
        lim = foe_limit(foe, lot, lots) if lot else None
        left = None if foe["purse"] is None else max(0, foe["purse"] - spent(foe, lots))
        over = lim is not None and lot is not None and nxt > lim
        if lot is None or lim is None:
            tip = "" if lot is None else "без предела"
        elif over:
            tip = f"дальше не пойдёт, предел {G.price_text(lim)}"
        elif lot["mode"] == "open" and nxt + lot["step"] > lim:
            tip = f"последняя ставка, предел {G.price_text(lim)}"
        else:
            tip = f"готов до {G.price_text(lim)}"
        npc = get_db().execute("SELECT name FROM npcs WHERE id = ?", (foe["npc_id"],)).fetchone() if foe["npc_id"] else None
        return dict(foe, face=foe_face(foe), over=over, tip=tip, lim=lim, lim_t=G.price_text(lim) if lim else "", left=G.price_text(left) if left is not None else "", purse_t=G.price_text(foe["purse"]) if foe["purse"] is not None else "",
                    npc_name=npc["name"] if npc and npc["name"] != foe["name"] else "", passed=bool(lot and foe["out"] == f"{lot['id']}:{lot['round']}"))

    def gm_page(c, au):
        lots, foes = lots_of(au["id"]), foes_of(au["id"])
        lot, heroes, pub = current(au, lots), everyone(c["id"]), public(au)
        names = {i: ch["name"] for i, ch in heroes.items()}
        for x in lots:
            x.update(pub=pub_lot(x), tip=lot_tip(x), start_t=G.price_text(x["start"]), step_t=G.price_text(x["step"]), floor_t=G.price_text(x["floor"]) if x["floor"] else "", seller=names.get(x["seller_id"], "Герой ушёл") if x["seller_id"] else "",
                     lims={f["id"]: G.price_text(f["limits"][str(x["id"])]) for f in foes if f["limits"].get(str(x["id"]))}, whispers=[(names.get(int(k), "?"), v) for k, v in x["hints"].items()],
                     won_t=f"{x['won'].get('name', '')}, {G.price_text(x['won'].get('cp', 0))}" if x["status"] == "sold" else "")
        desk = None
        if lot:
            bids, pools = bids_of(lot), pools_of(lot)
            nxt = next_price(lot, bids)
            top = bids[-1] if bids else None
            lot = next(x for x in lots if x["id"] == lot["id"])
            desk = {"lot": lot, "key": f"{lot['id']}-{lot['round']}", "live": lot["status"] == "live", "next": nxt, "next_t": G.price_text(nxt), "price_t": G.price_text(top["cp"] if top else lot["start"]),
                    "lead": gm_name(top["kind"], top["who"], foes, pools) if top else "", "low": bool(lot["floor"] and (not top or top["cp"] < lot["floor"])), "sealed": lot["mode"] == "sealed",
                    "bids": [{"n": gm_name(b["kind"], b["who"], foes, pools), "t": G.price_text(b["cp"])} for b in reversed(bids)],
                    "pools": [dict(p, rows=[{"n": names.get(s["h"], "?"), "t": G.price_text(s["cp"]), "ok": s["ok"]} for s in p["shares"]]) for p in pools if p["status"] in ("open", "ready")],
                    "envelopes": {(b["kind"], b["who"]): G.price_text(b["cp"]) for b in bids}}
        db = get_db()
        bags = [(ch["name"], [i for i in a.load_items(ch["id"]) if i["qty"] > 0 and not kit.why_not(i["data"])]) for ch in heroes.values()]
        return render_template("auction_gm.html", c=c, au=au, v=ver(au), lots=lots, desk=desk, pub=pub, foes=[foe_view(f, lot if desk and desk["live"] else None, lots, desk["next"] if desk else 0) for f in foes],
                               heroes=[dict(id=i, name=ch["name"], purse=G.price_text(purse(i))) for i, ch in heroes.items()], bags=[b for b in bags if b[1]], kinds=KINDS, rarities=loot_cards.RARITIES, looks=LOOKS, paces=PACES,
                               npcs=db.execute("SELECT id, name FROM npcs WHERE campaign_id = ? ORDER BY name COLLATE NOCASE", (c["id"],)).fetchall(), suggest=kit.suggest(c["id"]), tv_note=tv_note(au))

    def hero_page(c, au, hero, mine):
        """Окно игрока. Мастер видит его же, когда торгует за героя."""
        pub, lots = public(au), lots_of(au["id"])
        lot, me = current(au, lots), {"cp": 0}
        if hero:
            me["cp"] = purse(hero["id"])
            my_won = [dict(pub_lot(x), paid=G.price_text(sum(cp for h, cp in x["won"]["pay"] if h == hero["id"])), gift=x["gift"] if x["kind"] == DEED else "", taken=x["won"].get("taker") == hero["id"])
                      for x in lots if x["status"] == "sold" and any(h == hero["id"] for h, _ in x["won"].get("pay") or [])]
            me.update(won=my_won, sold=[pub_lot(x) for x in lots if x["status"] == "sold" and x["seller_id"] == hero["id"]])
        if hero and lot:
            bids, pools = bids_of(lot), pools_of(lot, "open", "ready")
            pool = next((p for p in pools if in_pool(p, hero["id"])), None)
            joint = bool(pool and pool["status"] == "ready")
            key = ("pool", pool["id"]) if joint else ("pc", hero["id"])
            top = bids[-1] if bids else None
            shut = lot["mode"] == "sealed" and not lot["revealed"]
            own = next((b for b in reversed(bids) if (b["kind"], b["who"]) == key), None)
            lead = bool(top) and not shut and (top["kind"], top["who"]) in (key, ("pc", hero["id"]))
            was = bool(own) or get_db().execute("SELECT 1 FROM auction_bids WHERE lot_id = ? AND round = ? AND kind = ? AND who = ? AND status = 'ok'", (lot["id"], lot["round"], *key)).fetchone()
            cap = sum(s["cp"] for s in pool["shares"]) if joint else me["cp"]
            me.update(lead=lead, beaten=bool(was) and not lead and not shut and lot["status"] == "live", own=G.price_text(own["cp"]) if own and shut else "", cap=cap, cap_t=G.price_text(cap), short=cap < next_price(lot, bids),
                      hint=lot["hints"].get(str(hero["id"]), ""), seller=lot["seller_id"] == hero["id"], won_now=lot["status"] == "sold" and any(h == hero["id"] for h, _ in lot["won"].get("pay") or []))
            if pool:
                part = next(s for s in pool["shares"] if s["h"] == hero["id"])
                me["pool"] = {"id": pool["id"], "ready": joint, "ok": part["ok"], "sum": G.price_text(sum(s["cp"] for s in pool["shares"])), "starter": face(pool["starter"])["n"] or "Кто-то из отряда",
                              "rows": [{"n": ("Вы" if s["h"] == hero["id"] else face(s["h"])["n"] or "Кто-то из отряда"), "t": G.price_text(s["cp"]), "ok": s["ok"]} for s in pool["shares"]]}
            busy = {s["h"] for p in pools for s in p["shares"]}
            me["mates"] = [] if me["seller"] or pool else [{"id": i, "n": ch["name"]} for i, ch in everyone(c["id"]).items() if i != hero["id"] and i != lot["seller_id"] and i not in busy and face(i)["n"]]
        return render_template("auction.html", c=c, au=au, v=ver(au), pub=pub, hero=hero, mine=mine, me=me)

    def may_enter(au):
        if not a.can_see_campaign(au["campaign_id"]) or a.is_spectator():
            abort(403)

    @app.route("/campaign/<int:cid>/auctions", methods=["GET", "POST"])
    @a.login_required
    def auctions(cid):
        """Мастер: все торги кампании и новые. Игрок: сразу в зал, если торги открыты."""
        c = a.get_campaign(cid)
        if not a.can_see_campaign(cid) or a.is_spectator():
            abort(403)
        if request.method == "POST":
            if not a.is_admin():
                abort(403)

            def make():
                aid = get_db().execute("INSERT INTO auctions (campaign_id, gm_id, title, host, created_at) VALUES (?, ?, ?, ?, ?)", (cid, a.current_user()["id"], words(request.form.get("title"), 150) or "Аукцион", words(request.form.get("host"), 75), a.now())).lastrowid
                return cid, url_for("auction", aid=aid)
            return done(None, make, url_for("auctions", cid=cid))
        live = opened(cid)
        if not a.is_admin():
            return redirect(url_for("auction", aid=live["id"])) if live else render_template("auctions.html", c=c, rows=[])
        rows = [{"a": r, "n": len(x), "sold": sum(i["status"] == "sold" for i in x)} for r in get_db().execute("SELECT * FROM auctions WHERE campaign_id = ? AND status != 'gone' ORDER BY status = 'open' DESC, id DESC", (cid,)).fetchall() for x in [lots_of(r["id"])]]
        return render_template("auctions.html", c=c, rows=rows)

    @app.route("/auction/<int:aid>")
    @a.login_required
    def auction(aid):
        """Зал торгов. Мастер — пульт, с ?hero= — окно этого героя; игрок — только пока торги открыты."""
        au = auction_of(aid)
        may_enter(au)
        tick(aid)
        au, c, want = auction_of(aid), a.get_campaign(au["campaign_id"]), request.args.get("hero", type=int)
        if a.is_admin() and not want:
            return gm_page(c, au)
        if au["status"] != "open":
            if a.is_admin():
                return redirect(url_for("auction", aid=aid))
            return render_template("auction.html", c=c, au=None, title=au["title"] if au["opened_at"] else "", v=ver(au), aid=aid)
        mine = kit.heroes_of(c["id"])
        return hero_page(c, au, next((ch for ch in mine if ch["id"] == want), mine[0] if mine else None), mine)

    @app.route("/auction/<int:aid>/state")
    @a.login_required
    def auction_state(aid):
        """Частый короткий опрос: номер версии и счёт. Сменилась версия — страница перечитывает себя."""
        au = auction_of(aid)
        may_enter(au)
        if not request.args.get("bg"):
            seen[(aid, a.current_user()["id"])] = time.monotonic()
        tick(aid)
        au = auction_of(aid)
        return {"v": ver(au), "count": count_now(au) if au["status"] == "open" else None}

    @app.route("/auction/<int:aid>/tv")
    @a.login_required
    def auction_tv(aid):
        """То же, что приходит в /tv/state, но чаще: пока идёт лот, телевизор спрашивает сам (static/auction-tv.js)."""
        a.tv_allowed()
        au = auction_of(aid)
        cid, scr = au["campaign_id"], a.tv_screen()
        here = scr["campaign_id"] == cid and scr["page"] == "party" and not get_db().execute("SELECT 1 FROM combats WHERE campaign_id = ?", (cid,)).fetchone()
        return {"auction": tv(cid) if here else None}

    @app.route("/auction/<int:aid>/edit", methods=["POST"])
    @a.admin_required
    def auction_edit(aid):
        def go():
            au = auction_of(aid)
            return au["campaign_id"], edit(au, request.form)
        return done(aid, go, url_for("auction", aid=aid))

    @app.route("/auction/<int:aid>/bid", methods=["POST"])
    @a.login_required
    def auction_bid(aid):
        """Герой: action = bid | pool | pool_answer | pool_bid. Можно владельцу героя и Мастеру."""
        def go():
            au = auction_of(aid)
            may_enter(au)
            return au["campaign_id"], play(au, request.form)
        return done(aid, go, url_for("auction", aid=aid, hero=request.form.get("hero", type=int)))

    # ------------------------------------------------------------------ «Отряд» и телевизор
    def party_view(cid):
        """Кнопка Мастера и плашка игроку на «Отряде»."""
        live = opened(cid)
        return {"open": live, "url": url_for("auction", aid=live["id"]) if live else url_for("auctions", cid=cid)}

    def tv(cid):
        """Телевизор: зал открытых торгов. Герои — только те, кого отряд знает."""
        au = opened(cid)
        if au is None:
            return None
        tick(au["id"])
        au = opened(cid)
        if au is None or not au["tv"]:
            return None
        out = public(au)
        out["heroes"] = [dict(face(i), key=f"pc-{i}") for i in everyone(cid) if face(i)["n"]][:8]
        out["foes"] = out["foes"][:8]
        out["bids"] = out["bids"][-8:]
        return out

    a.auction_tv = tv
    a.TV_OPEN_ENDPOINTS.add("auction_tv")
    app.jinja_env.globals.update(auction_party=party_view)
    a.HELP["auction"] = {
        "gm": "Откройте торги и нажмите у лота «Выставить». Игроки ставят со своих экранов, за соперников ставите вы.\n"
              "«Раз, два, три» запускает счёт. Любая ставка его сбрасывает, после «Три» молоток ударит сам.\n"
              "Деньги уходят у победителя только при продаже, вещь сразу ложится в сумку. Продажу можно отменить в логе отряда.\n"
              "Тайный минимум, деньги соперников и правду о лоте видите только вы."}
    a.HELP["auction_pool"] = {"pl": "Впишите, сколько каждый готов дать самое большее. Когда согласятся все, ставить может любой из вас.\n"
                                    "Заплатите по долям от настоящей цены. Вещь ляжет в сумку того, кто предложил."}
