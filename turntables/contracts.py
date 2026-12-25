"""Договор: Мастер пишет условия, игрок подписывает лист пальцем.

Таблицы: contracts — договор, contract_signers — кто подписывает и чем кончилось, contract_show — что на телевизоре.
Состояния: draft → open (на столе) → signed (скреплён) → done | broken | void | bought; gone — убран.
Договор от игрока: idea (пишет, видит он один) → wish (у Мастера) → open. Что отправлено, лежит в data.wish: пока лист у Мастера,
автор видит именно это, а не его правки. Отказ возвращает текст автора целиком, вместе с ним уходят и скрытые строки Мастера.
Выкуп: цена в data.buy, просьба в data.buyer. Монеты списываются, только когда Мастер принял.
rev — редакция текста: подпись стоит под редакцией, и правка на столе снимает все подписи.
ver — номер любого изменения: по нему экраны узнают, что лист пора перечитать.

Что кому отдавать, решает одна функция — sheet(). Скрытая строка мелкого шрифта не уходит с сервера никому, кроме
Мастера: подписанту приходит только dim («под текстом вязь»), остальным и телевизору — ничего. Тайного договора для
посторонних нет вовсе: ни в списке, ни в /live, ни в логе, а версия кампании от него не растёт.

Подключение: SCHEMA в init_db, install(app_module) в конце app.py.
"""
import json
import time

from flask import abort, flash, g, redirect, render_template, request, url_for

from turntables import contracts_data as D, generators as G, money, shop

SCHEMA = """
CREATE TABLE IF NOT EXISTS contracts (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    status      TEXT NOT NULL DEFAULT 'draft',
    look        TEXT NOT NULL DEFAULT 'guild',
    title       TEXT NOT NULL,
    party       TEXT NOT NULL DEFAULT '',
    secret      INTEGER NOT NULL DEFAULT 0,
    tv          INTEGER NOT NULL DEFAULT 1,
    term_kind   TEXT NOT NULL DEFAULT 'none',
    term_days   INTEGER NOT NULL DEFAULT 0,
    term_text   TEXT NOT NULL DEFAULT '',
    due         INTEGER,
    rev         INTEGER NOT NULL DEFAULT 0,
    ver         INTEGER NOT NULL DEFAULT 1,
    data        TEXT NOT NULL DEFAULT '{}',
    ev_kind     TEXT NOT NULL DEFAULT '',
    ev_at       REAL NOT NULL DEFAULT 0,
    sealed_day  TEXT NOT NULL DEFAULT '',
    created_at  TEXT NOT NULL,
    updated_at  TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS contracts_camp ON contracts (campaign_id, status);
CREATE TABLE IF NOT EXISTS contract_signers (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    contract_id  INTEGER NOT NULL REFERENCES contracts(id) ON DELETE CASCADE,
    character_id INTEGER REFERENCES characters(id) ON DELETE SET NULL,
    name         TEXT NOT NULL,
    state        TEXT NOT NULL DEFAULT 'wait',
    ink          TEXT NOT NULL DEFAULT '',
    rev          INTEGER NOT NULL DEFAULT 0,
    asks         TEXT NOT NULL DEFAULT '[]',
    note         TEXT NOT NULL DEFAULT '',
    peek         INTEGER NOT NULL DEFAULT 0,
    seen         TEXT NOT NULL DEFAULT '[]'
);
CREATE INDEX IF NOT EXISTS contract_signers_of ON contract_signers (contract_id);
CREATE INDEX IF NOT EXISTS contract_signers_ch ON contract_signers (character_id);
CREATE TABLE IF NOT EXISTS contract_show (
    campaign_id INTEGER PRIMARY KEY REFERENCES campaigns(id) ON DELETE CASCADE,
    n           INTEGER NOT NULL DEFAULT 0,
    contract_id INTEGER REFERENCES contracts(id) ON DELETE CASCADE,
    kind        TEXT NOT NULL DEFAULT '',
    started     REAL NOT NULL DEFAULT 0
);
"""
TABLES = ("contracts", "contract_signers")
DAY = 1440
FIELD = (1000, 300)                 # поле подписи: в этих долях хранятся штрихи
MAX_STROKES, MAX_POINTS, MIN_LEN = 60, 4000, 90
MAX_ITEMS, MAX_FINE = 8, 6
ENDS = ("done", "broken", "void")
CLOSED = ENDS + ("bought",)
DESK = ("idea", "wish", "draft")          # ещё не на столе: видят Мастер и автор
MAX_IDEAS = 5
EXTRA = {"buy": {}, "buyer": 0, "wish": {}, "reply": "", "author": 0, "touched": 0}          # data: выкуп и договор от игрока
HOLD = {"table": 40 * 60, "seal": 17, "done": 14, "broken": 16, "void": 11, "fine": 15, "bought": 14}         # сколько секунд держится на телевизоре
EV_TTL = 45                         # сцену, пропущенную больше чем на столько секунд, игроку уже не показываем
PEEK_WAIT, PEEK_NO = 1, 2


class Stop(Exception):
    """Действие невозможно: текст увидит человек."""


def words(text, limit):
    return " ".join(str(text or "").split())[:limit].strip()


def jload(text, empty):
    try:
        v = json.loads(text or "")
    except ValueError:
        return empty
    return v if isinstance(v, type(empty)) else empty


def dumps(v):
    return json.dumps(v, ensure_ascii=False)


def clean_ink(raw):
    """Росчерк с планшета → [[x, y, толщина ×10, x, y, …], …] целыми числами в поле 1000 × 300. Чужому вводу не верим."""
    strokes = raw if isinstance(raw, list) else jload(raw, [])
    out, total, length = [], 0, 0.0
    if len(strokes) > MAX_STROKES:
        raise Stop("Слишком много штрихов. Сотрите и распишитесь проще.")
    for s in strokes:
        if not isinstance(s, list) or len(s) % 3 or not all(isinstance(v, (int, float)) and not isinstance(v, bool) and v == v and abs(v) < 1e6 for v in s):
            raise Stop("Подпись не разобрать. Сотрите и попробуйте ещё раз.")
        pts = []
        for i in range(0, len(s), 3):
            x, y = max(0, min(FIELD[0], round(s[i]))), max(0, min(FIELD[1], round(s[i + 1])))
            if pts:
                length += ((x - pts[-3]) ** 2 + (y - pts[-2]) ** 2) ** .5
            pts += [x, y, max(5, min(200, round(s[i + 2])))]
        total += len(pts) // 3
        if total > MAX_POINTS:
            raise Stop("Подпись слишком длинная. Сотрите и распишитесь проще.")
        if pts:
            out.append(pts)
    if length < MIN_LEN:
        raise Stop("Подпись слишком короткая: проведите линию длиннее.")
    return out


def clean_buy(f):
    """Выкуп: монеты и условие словами. Пусто — выкупа нет."""
    try:
        cp = shop.read_price(f.get("buy_price")) or 0
    except shop.Stop as e:
        raise Stop(str(e))
    t = words(f.get("buy_text"), 120)
    return {"cp": cp, "t": t} if cp or t else {}


def buy_text(buy):
    return " и ".join(x for x in (G.price_text(buy["cp"]) if buy.get("cp") else "", buy.get("t") or "") if x)


def clean_fields(f):
    """Поля формы Мастера → чистые значения. Номера строк сохраняются: по ним видно, что изменилось."""
    def rows(name, top, limit=240):
        out, used = [], set()
        for x in (f.get(name) if isinstance(f.get(name), list) else [])[:top]:
            t = words(x.get("t"), limit) if isinstance(x, dict) else ""
            if not t:
                continue
            i = str(x.get("id") or "")[:8]
            if not i.isalnum() or i in used:
                i = ""
            used.add(i)
            out.append(dict(x, id=i, t=t))
        return out
    try:
        days = int(f.get("term_days") or 0)
    except (TypeError, ValueError):
        days = 0
    kind = f.get("term_kind") if f.get("term_kind") in ("none", "days", "event") else "none"
    text = words(f.get("term_text"), 120)
    buy = clean_buy(f)
    if kind == "days" and not 1 <= days <= 36500:
        raise Stop("Срок в днях: от 1 до 36500.")
    if kind == "event" and not text:
        raise Stop("Впишите, до какого события действует договор.")
    return {"title": words(f.get("title"), 80) or "Договор", "party": words(f.get("party"), 80), "intro": words(f.get("intro"), 300),
            "look": f.get("look") if f.get("look") in D.LOOK_KEYS else "guild",
            "gives": rows("gives", MAX_ITEMS), "takes": rows("takes", MAX_ITEMS), "breach": words(f.get("breach"), 300),
            "fine": [{"id": x["id"], "t": x["t"], "mode": x.get("mode") if x.get("mode") in dict(D.FINE_MODES) else "open", "hint": words(x.get("hint"), 90)}
                     for x in rows("fine", MAX_FINE)],
            "term_kind": kind, "term_days": days if kind == "days" else 0, "term_text": text if kind == "event" else "", "buy": buy}


def plural(n, one, few, many):
    return one if n % 10 == 1 and n % 100 != 11 else few if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14 else many


def days_text(n):
    return f"{n} {plural(n, 'день', 'дня', 'дней')}"


def install(a):
    app, get_db = a.app, a.get_db
    a.affliction_tables = tuple(a.affliction_tables) + TABLES          # что умеет возвращать «Отменить»
    a.TV_OPEN_ENDPOINTS = set(a.TV_OPEN_ENDPOINTS) | {"contract_tv"}

    # ------------------------------------------------------------------ чтение
    def signers_of(ct_id):
        rows = get_db().execute("SELECT s.*, h.owner_id, h.name AS now_name, h.veiled, h.joined FROM contract_signers s LEFT JOIN characters h ON h.id = s.character_id"
                                " WHERE s.contract_id = ? ORDER BY s.id", (ct_id,)).fetchall()
        return [dict(r, asks=jload(r["asks"], []), seen=jload(r["seen"], []), ink=jload(r["ink"], [])) for r in rows]

    def load(ct_id):
        r = get_db().execute("SELECT * FROM contracts WHERE id = ? AND status != 'gone'", (ct_id,)).fetchone()
        if r is None:
            return None
        d = jload(r["data"], {})
        return dict(r, **{k: d.get(k) or [] for k in ("gives", "takes", "fine", "cut")}, intro=d.get("intro") or "", breach=d.get("breach") or "",
                    chg=d.get("chg") or {}, dimchg=d.get("dimchg") or 0, nid=d.get("nid") or 0, signers=signers_of(r["id"]),
                    **{k: d.get(k) or v for k, v in EXTRA.items()})

    def me():
        u = a.current_user()
        return u["id"] if u else 0

    def member(cid):
        """Игрок этой кампании: участник или владелец героя. Наблюдатель (телевизор) листы не открывает."""
        return not a.is_spectator() and a.can_see_campaign(cid)

    def owner_of(chid):
        r = get_db().execute("SELECT owner_id FROM characters WHERE id = ?", (chid,)).fetchone()
        return r["owner_id"] if r and r["owner_id"] else -1

    def sent(ct):
        """Договор глазами автора: то, что он отправил. Правок Мастера, его мелкого шрифта и других подписантов здесь нет."""
        if ct["status"] == "idea":
            return dict(ct, fine=[])
        return dict(ct, **ct["wish"], status="wish", fine=[], cut=[], chg={}, dimchg=0, reply="", signers=[dict(s, state="wait", ink=[], asks=[], note="", peek=0) for s in ct["signers"] if s["character_id"] == ct["author"]])

    def role(ct):
        """Кем смотрящий приходится договору: gm, author (предложил, лист ещё не на столе), signer, party или '' — для него договора нет."""
        if a.is_admin():
            return "" if ct["status"] == "idea" else "gm"
        if a.is_spectator():
            return ""
        if ct["status"] in DESK:
            return "author" if ct["author"] and owner_of(ct["author"]) == me() else ""
        if any(s["owner_id"] == me() for s in ct["signers"]):
            return "signer"
        return "party" if not ct["secret"] and member(ct["campaign_id"]) else ""

    def get(ct_id):
        """Договор и роль смотрящего; чужой и тайный — 404, как несуществующий."""
        ct = load(ct_id)
        if ct is None:
            abort(404)
        a.get_campaign(ct["campaign_id"])
        who = role(ct)
        if not who:
            abort(404)
        return ct, who

    def hidden(x):
        return x["mode"] != "open" and not x.get("fired")

    def term_of(ct):
        if ct["term_kind"] == "days":
            return f"{days_text(ct['term_days'])} с подписания"
        return ct["term_text"] if ct["term_kind"] == "event" else ""

    def left_of(ct):
        """Сколько осталось по часам мира: (дней, текст) или None. Срок идёт только у скреплённого договора."""
        if ct["status"] != "signed" or ct["term_kind"] != "days":
            return None
        t = a.get_campaign(ct["campaign_id"])["world_time"]
        if ct["due"] is None or t is None:
            return {"n": None, "t": "срок пойдёт, когда вы заведёте часы мира"}
        n = -((t - ct["due"]) // DAY)
        return {"n": n, "t": "срок вышел" if t >= ct["due"] else f"осталось {days_text(max(1, n))}", "over": t >= ct["due"]}

    def sheet(ct, who, sid=None):
        """Лист для смотрящего. who: gm | signer | party (так же видит телевизор). Всё тайное отсекается здесь.
        sid — Мастер даёт расписаться на своём экране: лист такой, каким его видит этот подписант."""
        if who == "author":
            ct = sent(ct)
        gm, mine = who == "gm", who in ("signer", "author")
        mark = ct["rev"] if ct["status"] in ("draft", "open") and ct["rev"] > 1 else -1
        uid, seen = me() if mine else 0, set()
        rows = []
        for s in ct["signers"]:
            own = mine and (s["id"] == sid if sid else s["owner_id"] == uid)
            if own:
                seen |= set(s["seen"])
            veil = not gm and not own and s["character_id"] is not None and a.hero_secret(s)       # загадка: turntables/hero_veil.py
            row = {"id": s["id"], "name": "Неизвестный герой" if veil else s["now_name"] or s["name"], "state": s["state"], "ink": [] if veil else s["ink"], "me": own}
            if gm or own:
                row.update(asks=s["asks"], note=s["note"], peek=s["peek"], hero=s["character_id"])
            if gm:
                row["player"] = bool(s["owner_id"])
            if ct["status"] == "signed" and ct["buy"] and (gm or own):
                row.update(buy=ct["buyer"] == s["id"], cash=cash_of(s))
            rows.append(row)
        def item(x):
            out = {"id": x["id"], "t": x["t"], "st": x.get("st") or ""}
            if mark > 0 and x.get("chg") == mark:
                out["chg"] = True
            return out
        fine = []
        for x in ct["fine"]:
            if gm or not hidden(x) or (mine and x["id"] in seen):
                row = dict(item(x), fired=bool(x.get("fired") and x["mode"] != "open"))
                if gm:
                    row.update(mode=x["mode"], hint=x.get("hint") or "", secret=hidden(x))
                elif mine and hidden(x):
                    row["mine"] = True             # разобрали вы: остальные этой строки не видят
                fine.append(row)
        dark = [x for x in ct["fine"] if hidden(x) and x["id"] not in seen]
        out = {"id": ct["id"], "v": ct["ver"], "rev": ct["rev"], "status": ct["status"], "look": ct["look"], "title": ct["title"], "party": ct["party"],
               "intro": ct["intro"], "gives": [item(x) for x in ct["gives"]], "takes": [item(x) for x in ct["takes"]], "breach": ct["breach"], "term": term_of(ct), "buy": buy_text(ct["buy"]), "buylate": bool(ct["buy"].get("late")),
               "chg": [k for k, v in ct["chg"].items() if mark > 0 and v == mark], "fine": fine, "signers": rows, "day": ct["sealed_day"], "role": who,
               "cut": [x["t"] for x in ct["cut"] if mark > 0 and x.get("rev") == mark]}
        if mine and dark:
            out["dim"] = True
            if mark > 0 and ct["dimchg"] == mark:
                out["dimchg"] = True
        if gm:
            out.update(dim=bool(dark), tv=bool(ct["tv"]), left=left_of(ct), wish=author_name(ct) if ct["status"] == "wish" else "",
                       onair=bool((live_show(ct["campaign_id"]) or {}).get("id") == ct["id"]))
        elif left_of(ct) and left_of(ct)["n"] is not None:
            out["left"] = {"t": left_of(ct)["t"]}
        if gm or who == "author":
            out.update({k: ct[k] for k in ("term_kind", "term_days", "term_text")}, secret=bool(ct["secret"]), buy_price=G.price_text(ct["buy"]["cp"]) if ct["buy"].get("cp") else "", buy_text=ct["buy"].get("t") or "")
        if who == "author":
            out["reply"] = ct["reply"]
        return out

    def cash_of(s):
        cp = money.total(a.load_char_state(s["character_id"])["coins"]) if s["character_id"] else 0
        return G.price_text(cp) if cp else "пусто"

    def author_name(ct):
        r = get_db().execute("SELECT name FROM characters WHERE id = ?", (ct["author"],)).fetchone()
        return r["name"] if r else "Игрок"

    # ------------------------------------------------------------------ запись
    def store(ct, **kw):
        """Записать договор: столбцы из kw и строки из ct; ver растёт всегда."""
        data = {k: ct[k] for k in ("gives", "takes", "fine", "cut", "intro", "breach", "chg", "dimchg", "nid")}
        data.update({k: ct[k] for k in EXTRA if ct[k]})
        cols = dict(kw, data=dumps(data), updated_at=a.now(), ver=ct["ver"] + 1)
        get_db().execute("UPDATE contracts SET " + ", ".join(f"{k} = ?" for k in cols) + " WHERE id = ?", (*cols.values(), ct["id"]))
        ct.update(kw, ver=ct["ver"] + 1)

    def snap(ct):
        """Снимок для «Отменить». Договор первым: при возврате подписанты вписываются уже в существующий."""
        return snap_of(ct).dump()

    def snap_of(ct):
        s = a.Snapshot().row("contracts", ct["id"])
        for x in ct["signers"]:
            s.row("contract_signers", x["id"])
        return s

    def quiet(ct, fn):
        """Тайный договор не меняет версию кампании: иначе чужой планшет заметил бы, что что-то произошло."""
        db, cid = get_db(), ct["campaign_id"]
        v = db.execute("SELECT live_version FROM campaigns WHERE id = ?", (cid,)).fetchone()[0]
        out = fn()
        if ct["secret"]:
            db.execute("UPDATE campaigns SET live_version = ? WHERE id = ?", (v, cid))
        return out

    def log(ct, text, undo=None):
        return quiet(ct, lambda: a.log_event(ct["campaign_id"], text, "contract", gm_only=bool(ct["secret"]), undo=undo))

    def touch(ct):
        if not ct["secret"]:
            a.bump(ct["campaign_id"])

    def tell(ct, text, only=None):
        """Уведомление владельцам подписавших героев (кроме того, кто сам это сделал)."""
        for uid in {s["owner_id"] for s in ct["signers"] if s["owner_id"] and (only is None or s["id"] == only)} - {me()}:
            get_db().execute("INSERT INTO toasts (user_id, text, url, created_at) VALUES (?, ?, ?, ?)", (uid, text[:400], url_for("contract", ct_id=ct["id"]), a.now()))

    def tell_gm(ct, text):
        if not a.is_admin():
            a.notify_admins(text, url_for("contract", ct_id=ct["id"]), ct["campaign_id"])

    def heroes_of(cid):
        return [ch for ch in a.load_characters("c.campaign_id = ?", (cid,)) if ch["status"] == "alive"]

    def set_heroes(ct, ids):
        """Кто подписывает. Уже подписавших без причины не трогаем."""
        db, have = get_db(), {s["character_id"]: s for s in ct["signers"]}
        party = {ch["id"]: ch for ch in heroes_of(ct["campaign_id"])}
        want = [i for i in dict.fromkeys(ids) if i in party or i in have][:8]
        for chid, s in have.items():
            if chid not in want:
                db.execute("DELETE FROM contract_signers WHERE id = ?", (s["id"],))
        for chid in want:
            if chid not in have:
                db.execute("INSERT INTO contract_signers (contract_id, character_id, name) VALUES (?, ?, ?)", (ct["id"], chid, party[chid]["name"]))
        ct["signers"] = signers_of(ct["id"])

    def merge(ct, new, mark):
        """Наложить поля формы на договор и отметить изменённое редакцией mark. Возвращает: изменился ли текст листа."""
        dirty, dim = False, False
        for key in ("gives", "takes", "fine"):
            old = {x["id"]: x for x in ct[key]}
            rows = []
            for x in new[key]:
                was = old.pop(x["id"], None)
                if was is None:
                    ct["nid"] += 1
                    x = dict(x, id=f"{key[0]}{ct['nid']}")
                same = was is not None and was["t"] == x["t"] and (was.get("mode") == "open") == (x.get("mode") == "open")      # «после проверки» и «когда сработает» на листе одинаковы
                row = {"id": x["id"], "t": x["t"], "chg": was.get("chg", 0) if same else mark}
                if key == "fine":
                    row.update(mode=x["mode"], hint=x["hint"])
                    if not same:
                        dim = dim or x["mode"] != "open" or (was is not None and was["mode"] != "open")
                dirty = dirty or not same
                rows.append(row)
            for x in old.values():
                dirty = True
                if key == "fine" and x["mode"] != "open":
                    dim = True
                else:
                    ct["cut"].append({"t": x["t"], "rev": mark})
            ct[key] = rows
        cols = {}
        for key in ("title", "party", "term"):
            now = (new["term_kind"], new["term_days"], new["term_text"]) if key == "term" else new[key]
            was = (ct["term_kind"], ct["term_days"], ct["term_text"]) if key == "term" else ct[key]
            if now != was:
                dirty, ct["chg"][key] = True, mark
                cols.update(dict(zip(("term_kind", "term_days", "term_text"), now)) if key == "term" else {key: now})
        for key in ("intro", "breach"):
            if new[key] != ct[key]:
                dirty, ct[key], ct["chg"][key] = True, new[key], mark
        if buy_text(new["buy"]) != buy_text(ct["buy"]):
            dirty, ct["buy"], ct["chg"]["buy"] = True, new["buy"], mark
        if dim:
            ct["dimchg"] = mark
        ct["cut"] = [x for x in ct["cut"] if x["rev"] == mark]
        return dirty, cols

    def reset_signs(ct):
        """Текст изменился: подписи, отказы и просьбы относились к прежнему. Разобранные строки помним, если они те же."""
        keep = {x["id"] for x in ct["fine"] if x.get("chg") != ct["rev"]}
        for s in ct["signers"]:
            get_db().execute("UPDATE contract_signers SET state = 'wait', ink = '', rev = 0, asks = '[]', note = '', peek = 0, seen = ? WHERE id = ?",
                             (dumps([i for i in s["seen"] if i in keep]), s["id"]))

    def save(ct, f):
        if ct["status"] not in ("draft", "open", "wish"):
            raise Stop("Договор уже скреплён, текст менять нельзя.")
        new = clean_fields(f)
        mark = ct["rev"] + 1 if ct["rev"] else 0
        if ct["status"] == "draft" and not ct["rev"]:
            mark = 0
        dirty, cols = merge(ct, new, mark)
        secret, on_tv = bool(f.get("secret")), bool(f.get("tv"))
        cols.update(look=new["look"], secret=int(secret), tv=int(on_tv and not secret))
        if secret and not ct["secret"]:
            show_off(ct)
        if ct["status"] == "open" and dirty:
            cols["rev"] = ct["rev"] + 1
        if ct["status"] == "wish":
            ct["touched"] = 1
        if isinstance(f.get("heroes"), list):
            set_heroes(ct, [int(i) for i in f["heroes"] if str(i).isdigit()])
            if ct["status"] == "open" and not ct["signers"]:
                raise Stop("На столе должен остаться хотя бы один герой.")
        was_secret = ct["secret"]
        store(ct, **cols)
        if ct["status"] == "open" and dirty:
            reset_signs(ct)
            tell(ct, f"Условия договора «{ct['title']}» изменились")
        if ct["status"] == "open" and not (was_secret and ct["secret"]):
            a.bump(ct["campaign_id"])           # раскрыли или спрятали: у отряда список должен обновиться
        return dirty

    def event(ct, kind):
        ct.update(ev_kind=kind, ev_at=time.time())
        return {"ev_kind": kind, "ev_at": ct["ev_at"]}

    # ------------------------------------------------------------------ телевизор
    def show_on(ct, kind):
        """Вывести лист или сцену. Тайный договор на общий экран не попадает никогда."""
        if ct["secret"] or not ct["tv"]:
            return
        get_db().execute("INSERT INTO contract_show (campaign_id, n, contract_id, kind, started) VALUES (?, 1, ?, ?, ?) ON CONFLICT(campaign_id) DO UPDATE SET"
                         " n = n + 1, contract_id = excluded.contract_id, kind = excluded.kind, started = excluded.started", (ct["campaign_id"], ct["id"], kind, time.time()))
        scr = a.tv_screen()
        if scr["campaign_id"] != ct["campaign_id"] and any(c["id"] == ct["campaign_id"] for c in a.tv_campaigns()):
            a.tv_screen_set(campaign_id=ct["campaign_id"], page="party", arg="", scroll=0)

    def show_off(ct):
        get_db().execute("UPDATE contract_show SET kind = '', contract_id = NULL, n = n + 1 WHERE campaign_id = ? AND contract_id = ?", (ct["campaign_id"], ct["id"]))

    def live_show(cid):
        """Что сейчас на телевизоре: {id, key, kind, age, v} или None."""
        r = get_db().execute("SELECT w.*, c.ver, c.status, c.secret, c.tv FROM contract_show w JOIN contracts c ON c.id = w.contract_id WHERE w.campaign_id = ? AND w.kind != ''", (cid,)).fetchone()
        if r is None or r["secret"] or not r["tv"] or r["status"] in ("draft", "gone"):
            return None
        kind = "table" if r["status"] == "open" else r["kind"]          # «Отменить» вернуло лист на стол
        want = {"seal": "signed", "done": "done", "broken": "broken", "void": "void"}.get(kind)
        age = time.time() - r["started"]
        if (want and r["status"] != want) or age > HOLD[kind] or (kind == "table" and r["status"] == "signed" and r["kind"] != "table"):
            return None
        return {"id": r["contract_id"], "key": f"{cid}-{r['n']}-{kind}", "kind": kind, "age": round(age, 2), "v": r["ver"]}

    def tv(cid):
        out = live_show(cid)
        return dict(out, url=url_for("contract_tv", v=out["v"])) if out else None

    @app.route("/tv/contract")
    @a.login_required
    def contract_tv():
        """Лист для телевизора: только тот, что показан сейчас, и ровно то, что видит отряд."""
        a.tv_allowed()
        cid = a.tv_screen()["campaign_id"]
        now = live_show(cid) if cid else None
        if now is None:
            abort(404)
        return sheet(load(now["id"]), "party")

    # ------------------------------------------------------------------ действия Мастера
    def ready(ct):
        if ct["status"] != "open":
            raise Stop("Скрепить можно договор, который лежит на столе.")
        if not any(s["state"] == "signed" for s in ct["signers"]):
            raise Stop("Подписей пока нет.")
        wait = [s["now_name"] or s["name"] for s in ct["signers"] if s["state"] not in ("signed", "refused")]
        if wait:
            raise Stop("Ещё не решили: " + ", ".join(wait) + ".")

    def named(ct):
        return ", ".join(s["now_name"] or s["name"] for s in ct["signers"])

    def gm_act(ct, act, f):
        db, status, undo = get_db(), ct["status"], None
        name = f"Договор «{ct['title']}»"
        if act == "save":
            save(ct, f.get("fields") or {})
            return ""
        if act == "open":
            if status not in ("draft", "wish"):
                raise Stop("Договор уже на столе.")
            if f.get("fields"):
                save(ct, f["fields"])
            if not ct["signers"]:
                raise Stop("Выберите, кто подписывает.")
            if not (ct["gives"] or ct["takes"]):
                raise Stop("Впишите хотя бы одно условие.")
            undo = snap(ct)
            again = ct["rev"] > 0
            store(ct, status="open", rev=ct["rev"] + 1, **event(ct, "open"))
            if again:
                reset_signs(ct)
            show_on(ct, "table")
            log(ct, f"{name}: на столе. Подписывают: {named(ct)}", undo)
            return ""
        if act == "withdraw":
            if status != "open":
                raise Stop("Этого договора на столе нет.")
            undo = snap(ct)
            reset_signs(ct)
            store(ct, status="draft")
            show_off(ct)
            log(ct, f"{name}: убран со стола", undo)
            return ""
        if act == "seal":
            ready(ct)
            undo = snap(ct)
            for s in ct["signers"]:
                if s["state"] != "signed":
                    db.execute("DELETE FROM contract_signers WHERE id = ?", (s["id"],))
                else:
                    db.execute("UPDATE contract_signers SET name = ?, asks = '[]', note = '' WHERE id = ?", (s["now_name"] or s["name"], s["id"]))
            ct["signers"] = signers_of(ct["id"])
            c = a.get_campaign(ct["campaign_id"])
            clock = a.world_clock(c)
            due = c["world_time"] + ct["term_days"] * DAY if ct["term_kind"] == "days" and c["world_time"] is not None else None
            store(ct, status="signed", due=due, sealed_day=clock["date"] if clock else "", **event(ct, "seal"))
            show_on(ct, "seal")
            log(ct, f"{name} скреплён. Подписи: {named(ct)}" + (f". Вторая сторона: {ct['party']}" if ct["party"] else ""), undo)
            return ""
        if act == "sign_clear":
            s = next((x for x in ct["signers"] if x["id"] == f.get("signer")), None) or abort(404)
            if status != "open":
                raise Stop("Подпись под скреплённым договором не стирают.")
            db.execute("UPDATE contract_signers SET state = 'wait', ink = '', rev = 0 WHERE id = ?", (s["id"],))
            store(ct)
            touch(ct)
            return ""
        if act in ("peek_yes", "peek_no"):
            s = next((x for x in ct["signers"] if x["id"] == f.get("signer")), None) or abort(404)
            if status not in ("open", "signed"):
                raise Stop("Этот договор уже закрыт.")
            if act == "peek_no":
                db.execute("UPDATE contract_signers SET peek = ? WHERE id = ?", (PEEK_NO, s["id"]))
            else:
                dark = [x["id"] for x in ct["fine"] if hidden(x)]
                ids = [i for i in dark if i in f["ids"]] if isinstance(f.get("ids"), list) else dark
                if not ids:
                    raise Stop("Выберите строку, которую удалось разобрать.")
                db.execute("UPDATE contract_signers SET peek = 0, seen = ? WHERE id = ?", (dumps(sorted(set(s["seen"]) | set(ids))), s["id"]))
            store(ct)                            # только подписанту и Мастеру: отряд о мелком шрифте не узнаёт
            tell(ct, "Мелкий шрифт удалось разобрать" if act == "peek_yes" else "Мелкий шрифт не поддаётся", s["id"])
            return ""
        if act == "item":
            if status != "signed":
                raise Stop("Отмечать можно пункты действующего договора.")
            x = next((x for k in ("gives", "takes", "fine") for x in ct[k] if x["id"] == f.get("item")), None) or abort(404)
            st = f.get("v") if f.get("v") in ("done", "broken") else ""
            if (x.get("st") or "") == st:
                return ""
            undo, x["st"] = snap(ct), st
            store(ct)
            if x in ct["fine"] and hidden(x):    # о скрытой строке отряд из лога не узнаёт
                quiet(dict(ct, secret=1), lambda: a.log_event(ct["campaign_id"], f"{name}: «{x['t']}» — {'исполнено' if st == 'done' else 'нарушено' if st else 'отметка снята'}", "contract", gm_only=True, undo=undo))
            else:
                log(ct, f"{name}: «{x['t']}» — {'исполнено' if st == 'done' else 'нарушено' if st else 'отметка снята'}", undo)
            return ""
        if act == "fire":
            if status not in ("signed", "broken", "done"):
                raise Stop("Мелкий шрифт срабатывает в скреплённом договоре.")
            x = next((x for x in ct["fine"] if x["id"] == f.get("item") and hidden(x)), None)
            if x is None:
                raise Stop("Эту строку уже видно.")
            undo, x["fired"] = snap(ct), True
            store(ct, **event(ct, "fine"))
            show_on(ct, "fine")
            log(ct, f"{name}, мелкий шрифт: «{x['t']}»", undo)
            return ""
        if act == "decline":
            if status != "wish":
                raise Stop("Автор уже забрал этот договор.")
            undo = snap(ct)
            back_to_author(ct, words(f.get("note"), 200))
            quiet(dict(ct, secret=1), lambda: a.log_event(ct["campaign_id"], f"{name}: предложение вернулось. {author_name(ct)}", "contract", gm_only=True, undo=undo))
            tell(ct, f"Мастер вернул договор «{ct['title']}»" + (f": {ct['reply']}" if ct["reply"] else ""))
            return url_for("contracts", cid=ct["campaign_id"])
        if act == "price":
            if status != "signed":
                raise Stop("Здесь назначают выкуп действующего договора.")
            new = clean_buy(f)
            if buy_text(new) == buy_text(ct["buy"]):
                return ""
            undo, ct["buy"], ct["buyer"] = snap(ct), dict(new, late=1) if new else {}, 0
            store(ct)
            log(ct, f"{name}: " + (f"выкуп — {buy_text(new)}" if new else "выкупа больше нет"), undo)
            tell(ct, f"Договор «{ct['title']}»: " + (f"можно выкупить, {buy_text(new)}" if new else "выкупить больше нельзя"))
            return ""
        if act == "buy_no":
            s = next((x for x in ct["signers"] if x["id"] == ct["buyer"]), None)
            ct["buyer"] = 0
            store(ct)
            touch(ct)
            if s:
                tell(ct, f"Выкуп не принят. Договор «{ct['title']}»", s["id"])
            return ""
        if act == "bought":
            if status != "signed" or not ct["buy"]:
                raise Stop("Сначала назначьте выкуп действующему договору.")
            cp, sid = ct["buy"].get("cp") or 0, f.get("signer")
            s = next((x for x in ct["signers"] if x["id"] == sid), None)
            if sid and s is None:
                abort(404)
            shot = snap_of(ct)
            if s and cp:
                if not s["character_id"]:
                    raise Stop("Этого героя больше нет, списать не с кого.")
                st = a.load_char_state(s["character_id"])
                left = money.pay(st["coins"], cp)
                if left is None:
                    raise Stop(f"{s['now_name'] or s['name']}: не хватает {G.price_text(cp - money.total(st['coins']))}.")
                shot.char(s["character_id"])
                st["coins"] = {**st["coins"], **left}
                quiet(ct, lambda: a.save_char_state(s["character_id"], st))
            ct["buyer"] = 0
            store(ct, status="bought", **event(ct, "bought"))
            a.faction_contract(ct, "bought")
            show_on(ct, "bought")
            log(ct, f"{name} выкуплен: {buy_text(ct['buy'])}" + (f". Платит {s['now_name'] or s['name']}" if s and cp else ""), shot.dump())
            return ""
        if act in ENDS:
            if status != "signed":
                raise Stop("Закончить можно только действующий договор.")
            undo = snap(ct)
            store(ct, status=act, **event(ct, act))
            a.faction_contract(ct, act)          # вторая сторона — фракция: «Кому это важно?» (turntables/faction_trade.py)
            show_on(ct, act)
            log(ct, f"{name}: {D.STATUS[act]}" + (f". {ct['breach']}" if act == "broken" and ct["breach"] else ""), undo)
            return ""
        if act == "reveal":
            if not ct["secret"]:
                return ""
            undo = snap(ct)
            store(ct, secret=0)
            log(ct, f"{name} больше не тайна", undo)
            return ""
        if act == "tv":
            if ct["secret"]:
                raise Stop("Тайный договор на телевизор не выводится.")
            if status in DESK:
                raise Stop("Сначала положите договор перед героями.")
            if f.get("v"):
                store(ct, tv=1)
                show_on(ct, {"signed": "seal", "open": "table"}.get(status, status))
            else:
                store(ct)
                show_off(ct)
            a.bump(ct["campaign_id"])
            return ""
        if act == "copy":
            cur = db.execute("INSERT INTO contracts (campaign_id, look, title, party, secret, tv, term_kind, term_days, term_text, data, created_at, updated_at)"
                             " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                             (ct["campaign_id"], ct["look"], ct["title"], ct["party"], ct["secret"], ct["tv"], ct["term_kind"], ct["term_days"], ct["term_text"],
                              dumps({"intro": ct["intro"], "breach": ct["breach"], "nid": ct["nid"], "buy": {k: ct["buy"][k] for k in ("cp", "t") if k in ct["buy"]}, **{k: [{q: x[q] for q in ("id", "t", "mode", "hint") if q in x} for x in ct[k]] for k in ("gives", "takes", "fine")}}),
                              a.now(), a.now()))
            return url_for("contract", ct_id=cur.lastrowid)
        if act == "remove":
            if status == "wish":
                raise Stop("Это предложение игрока: положите его перед героями или верните автору.")
            undo = snap(ct)
            store(ct, status="gone")
            show_off(ct)
            draft = dict(ct, secret=1) if status == "draft" else ct          # о черновике отряд не знал — и о его удалении не узнает
            log(draft, f"{name} убран", undo)
            return url_for("contracts", cid=ct["campaign_id"])
        abort(400)

    # ------------------------------------------------------------------ договор от игрока
    FROZEN = ("title", "party", "intro", "look", "gives", "takes", "breach", "buy", "nid", "secret", "term_kind", "term_days", "term_text")

    def back_to_author(ct, reply=""):
        """Лист снова у автора и ровно такой, каким был отправлен: правки Мастера с ним не уходят."""
        was = ct["wish"]
        ct.update({k: was[k] for k in FROZEN}, fine=[], cut=[], chg={}, dimchg=0, touched=0, buyer=0, wish={}, reply=reply)
        set_heroes(ct, [ct["author"]])
        store(ct, status="idea", rev=0, tv=1, **{k: was[k] for k in ("title", "party", "look", "secret", "term_kind", "term_days", "term_text")})

    def my_heroes(cid):
        return [ch for ch in heroes_of(cid) if ch["owner_id"] == me() and ch["approval"] == "approved"]

    def author_act(ct, act, f):
        """Автор пишет, отправляет, забирает назад и убирает. Всё тихо: отряд о предложении не знает."""
        status = ct["status"]
        if act in ("save", "send") and status != "idea":
            raise Stop("Договор уже у Мастера.")
        if act in ("take", "drop") and (status == "draft" or status == "wish" and ct["touched"]):
            raise Stop("Мастер уже готовит этот лист.")
        if act == "save" or act == "send" and f.get("fields"):
            new = clean_fields(dict(f.get("fields") or {}, fine=[]))
            _, cols = merge(ct, new, 0)
            store(ct, **dict(cols, look=new["look"], secret=int(bool((f.get("fields") or {}).get("secret")))))
        if act == "send":
            if not (ct["gives"] or ct["takes"]):
                raise Stop("Впишите хотя бы одно условие.")
            ct.update(chg={}, cut=[], touched=0, reply="", wish={k: ct[k] for k in FROZEN})
            store(ct, status="wish", rev=1)
            tell_gm(ct, f"{author_name(ct)} предлагает договор «{ct['title']}»")
        elif act == "take" and status == "wish":
            back_to_author(ct)
        elif act == "drop":
            store(ct, status="gone")
            return url_for("contracts", cid=ct["campaign_id"])
        return ""

    # ------------------------------------------------------------------ действия подписанта
    def signer_act(ct, act, f, who):
        db = get_db()
        s = next((x for x in ct["signers"] if x["id"] == f.get("signer")), None)
        if s is None or not (who == "gm" or s["owner_id"] == me()):
            abort(403)
        name = s["now_name"] or s["name"]
        if act == "peek":
            if ct["status"] not in ("open", "signed"):
                raise Stop("Этот договор уже закрыт.")
            if not any(hidden(x) and x["id"] not in s["seen"] for x in ct["fine"]):
                raise Stop("Разбирать здесь больше нечего.")
            if s["peek"] != PEEK_WAIT:
                db.execute("UPDATE contract_signers SET peek = ? WHERE id = ?", (PEEK_WAIT, s["id"]))
                store(ct)
                tell_gm(ct, f"{name}: разбирает мелкий шрифт. Договор «{ct['title']}»")
            return
        if act in ("buy", "unbuy"):
            if ct["status"] != "signed" or not ct["buy"]:
                raise Stop("Выкупить этот договор нельзя.")
            if act == "unbuy":
                if ct["buyer"] == s["id"]:
                    ct["buyer"] = 0
                    store(ct)
                    touch(ct)
                return
            if ct["buyer"] and ct["buyer"] != s["id"]:
                raise Stop("Другой подписавший уже предложил выкуп.")
            if not s["character_id"]:
                raise Stop("Этого героя больше нет, платить некому.")
            short = (ct["buy"].get("cp") or 0) - money.total(a.load_char_state(s["character_id"])["coins"])
            if short > 0:
                raise Stop(f"Не хватает {G.price_text(short)}.")
            if not ct["buyer"]:
                ct["buyer"] = s["id"]
                store(ct)
                touch(ct)
                tell_gm(ct, f"{name}: выкуп договора «{ct['title']}», {buy_text(ct['buy'])}")
            return
        if ct["status"] == "signed" and act == "sign" and s["state"] == "signed":
            return                                # ответ потерялся в пути, а Мастер уже скрепил
        if ct["status"] != "open":
            raise Stop("Договор уже скреплён." if ct["status"] == "signed" else "Договор убрали со стола.")
        if act != "unsign" and f.get("rev") != ct["rev"]:
            raise Stop("Условия изменились. Прочитайте лист ещё раз.")
        if act == "sign":
            ink = clean_ink(f.get("ink"))
            if s["state"] == "signed" and s["ink"] == ink:
                return
            db.execute("UPDATE contract_signers SET state = 'signed', ink = ?, rev = ?, asks = '[]', note = '' WHERE id = ?", (dumps(ink), ct["rev"], s["id"]))
            tell_gm(ct, f"{name}: подпись стоит. Договор «{ct['title']}»")
        elif act == "unsign":
            db.execute("UPDATE contract_signers SET state = 'wait', ink = '', rev = 0 WHERE id = ?", (s["id"],))
        elif act == "refuse":
            db.execute("UPDATE contract_signers SET state = 'refused', ink = '', asks = '[]', note = '' WHERE id = ?", (s["id"],))
            tell_gm(ct, f"{name}: отказ. Договор «{ct['title']}»")
        elif act == "ask":
            known = {x["id"] for k in ("gives", "takes") for x in ct[k]} | {x["id"] for x in ct["fine"] if not hidden(x) or x["id"] in s["seen"]} | {"breach", "term", "buy"}
            asks, note = [i for i in f.get("items") or [] if i in known][:20], words(f.get("note"), 200)
            if not asks and not note:
                raise Stop("Отметьте строку или напишите, что изменить.")
            db.execute("UPDATE contract_signers SET state = 'ask', ink = '', asks = ?, note = ? WHERE id = ?", (dumps(asks), note, s["id"]))
            tell_gm(ct, f"{name}: просит изменить договор «{ct['title']}»")
        else:
            abort(400)
        store(ct)
        touch(ct)

    # ------------------------------------------------------------------ страницы
    def in_play(cid, uid=None, everyone=False):
        """Договоры кампании для списка: Мастеру все, игроку свои и открытые отряду."""
        rows = [load(r[0]) for r in get_db().execute("SELECT id FROM contracts WHERE campaign_id = ? AND status != 'gone' ORDER BY id DESC", (cid,))]
        return [(ct, role(ct)) for ct in rows if role(ct)]

    def needs(ct):
        """Что ждёт Мастера в этом договоре: список коротких строк."""
        if ct["status"] == "wish":
            return [f"{author_name(ct)}: предлагает договор"]
        if ct["status"] not in ("open", "signed"):
            return []
        out = [(s["now_name"] or s["name"]) + ": разбирает мелкий шрифт" for s in ct["signers"] if s["peek"] == PEEK_WAIT]
        if ct["status"] == "open":
            out += [(s["now_name"] or s["name"]) + ": просит изменить" for s in ct["signers"] if s["state"] == "ask"]
            if ct["signers"] and all(s["state"] in ("signed", "refused") for s in ct["signers"]):
                out.append("все решили, можно скрепить" if any(s["state"] == "signed" for s in ct["signers"]) else "все отказались")
        else:
            out += [(s["now_name"] or s["name"]) + ": предлагает выкуп" for s in ct["signers"] if s["id"] == ct["buyer"]]
            if (left_of(ct) or {}).get("over"):
                out.append("срок вышел")
        return out

    def card(ct, who):
        """Строка списка."""
        view = sheet(ct, who)
        mine = [s for s in view["signers"] if s.get("me")]
        return {"id": ct["id"], "url": url_for("contract", ct_id=ct["id"]), "title": view["title"], "party": view["party"], "look": view["look"], "status": view["status"], "reply": view.get("reply") or "",
                "secret": bool(ct["secret"]), "who": ", ".join(s["name"] for s in view["signers"]), "left": (left_of(ct) or {}).get("t") if who == "gm" else (view.get("left") or {}).get("t"),
                "needs": needs(ct) if who == "gm" else [], "wait": any(s["state"] in ("wait", "ask") for s in mine) and ct["status"] == "open", "mine": bool(mine)}

    @app.route("/campaign/<int:cid>/contracts", methods=["GET", "POST"])
    @a.login_required
    def contracts(cid):
        c = a.get_campaign(cid)
        if request.method == "POST":
            if not a.is_admin():
                ch = next((h for h in my_heroes(cid) if h["id"] == request.form.get("hero", type=int)), None)
                if ch is None or not request.form.get("wish"):
                    abort(403)
                mine = [ct for ct, who in in_play(cid) if who == "author" and ct["status"] != "draft"]
                if len(mine) >= MAX_IDEAS:
                    flash(f"Сначала закончите прежние предложения: их уже {len(mine)}.", "error")
                    return redirect(url_for("contracts", cid=cid))
                cur = get_db().execute("INSERT INTO contracts (campaign_id, status, look, title, data, created_at, updated_at) VALUES (?, 'idea', 'guild', 'Договор', ?, ?, ?)", (cid, dumps({"author": ch["id"]}), a.now(), a.now()))
                ct = load(cur.lastrowid)
                set_heroes(ct, [ch["id"]])
                get_db().commit()
                return redirect(url_for("contract", ct_id=ct["id"]))
            p = D.PRESET_BY.get(request.form.get("preset")) or abort(400)
            nid, rows = 0, {}
            for key in ("gives", "takes", "fine"):
                rows[key] = []
                for x in p[key]:
                    nid += 1
                    rows[key].append({"id": f"{key[0]}{nid}", "mode": x[0], "t": x[1], "hint": x[2]} if key == "fine" else {"id": f"{key[0]}{nid}", "t": x})
            kind, days, text = p["term"]
            cur = get_db().execute("INSERT INTO contracts (campaign_id, look, title, party, term_kind, term_days, term_text, data, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                                   (cid, p["look"], p["title"], p["party"], kind, days, text, dumps(dict(rows, intro=p["intro"], breach=p["breach"], nid=nid)), a.now(), a.now()))
            hero = request.form.get("hero", type=int)
            ct = load(cur.lastrowid)
            party = heroes_of(cid)
            set_heroes(ct, [hero] if hero else [ch["id"] for ch in party] if len(party) == 1 else [])
            get_db().commit()
            return redirect(url_for("contract", ct_id=ct["id"]))
        if not a.is_admin() and not member(cid):
            abort(404)
        rows = [card(ct, who) for ct, who in in_play(cid)]
        order = {"wish": 0, "open": 0, "idea": 1, "signed": 2, "draft": 3}
        rows.sort(key=lambda r: order.get(r["status"], 4))
        return render_template("contracts.html", c=c, live=[r for r in rows if r["status"] not in CLOSED], closed=[r for r in rows if r["status"] in CLOSED],
                               groups=D.PRESET_GROUPS, blank=D.BLANK, names=D.STATUS, hero=request.args.get("hero", type=int),
                               mine=[] if a.is_admin() else my_heroes(cid))

    @app.route("/contract/<int:ct_id>")
    @a.login_required
    def contract(ct_id):
        ct, who = get(ct_id)
        c = a.get_campaign(ct["campaign_id"])
        party = [{"id": ch["id"], "name": ch["name"]} for ch in heroes_of(c["id"]) if who == "gm" or ch["id"] == ct["author"]] if who in ("gm", "author") else []
        return render_template("contract.html", c=c, ct=ct, sheet=sheet(ct, who), who=who, party=party, looks=D.LOOK_GROUPS, modes=D.FINE_MODES, names=D.STATUS)

    @app.route("/contract/<int:ct_id>/print")
    @a.login_required
    def contract_print(ct_id):
        """Лист на бумагу. Мастеру два варианта: как у игрока (скрытые строки вязью) и полный; остальным — их собственный лист."""
        ct, who = get(ct_id)
        sheets = {"own": sheet(ct, who)}
        if who == "gm":
            sheets = {"player": sheet(ct, "signer", -1), "full": sheets["own"]}
        return render_template("contract_print.html", ct=ct, title=next(iter(sheets.values()))["title"], sheets=sheets, dark=any(hidden(x) for x in ct["fine"]) and who == "gm")

    @app.route("/contract/<int:ct_id>/data")
    @a.login_required
    def contract_data(ct_id):
        ct, who = get(ct_id)
        sid = request.args.get("as", type=int)
        if sid and who == "gm":
            return sheet(ct, "signer", sid) if any(s["id"] == sid for s in ct["signers"]) else abort(404)
        return sheet(ct, who)

    @app.post("/contract/<int:ct_id>/act")
    @a.login_required
    def contract_act(ct_id):
        """Все действия: JSON-поля в body, ответ — свежий лист. Отказ — 409 с текстом и тоже со свежим листом."""
        db = get_db()
        get(ct_id)
        db.execute("BEGIN IMMEDIATE")            # до чтения: подпись и правка текста не разъедутся
        ct, who = get(ct_id)
        f = jload(request.form.get("body"), {})
        act, url = request.form.get("act", ""), ""
        try:
            if who == "author":
                url = author_act(ct, act, f) if act in ("save", "send", "take", "drop") else abort(403)
            elif act in ("sign", "unsign", "refuse", "ask", "peek", "buy", "unbuy"):
                signer_act(ct, act, f, who)
            elif who != "gm":
                abort(403)
            else:
                url = gm_act(ct, act, f)
        except Stop as e:
            db.rollback()
            ct = load(ct_id)
            return {"ok": False, "error": str(e), "sheet": sheet(ct, role(ct)) if ct and role(ct) else None}, 409
        db.commit()
        ct = load(ct_id)
        return {"ok": True, "url": url, "sheet": sheet(ct, role(ct)) if ct and role(ct) else None}

    # ------------------------------------------------------------------ опрос страниц
    def live(cids, uid, admin):
        """/live: какие договоры видит человек и их номера изменений. Чужого тайного здесь нет ни строки."""
        if a.is_spectator() or not cids:
            return []
        db, marks, now = get_db(), ",".join("?" * len(cids)), time.time()
        fights = {x[0] for x in db.execute(f"SELECT campaign_id FROM combats WHERE campaign_id IN ({marks})", tuple(cids))}      # в бою лист сам не всплывает
        out = []
        for r in db.execute(f"SELECT id, campaign_id, status, secret, title, ver, rev, ev_kind, ev_at FROM contracts WHERE campaign_id IN ({marks}) AND status != 'gone'"
                            " AND (status IN ('open', 'signed') OR ev_at > ? OR json_extract(data, '$.author') > 0) ORDER BY id", (*cids, now - 600)).fetchall():
            if r["status"] in DESK and (r["status"] != "wish" if admin else role(load(r["id"])) != "author") or r["status"] in CLOSED and r["ev_at"] <= now - 600:
                continue
            row = {"id": r["id"], "cid": r["campaign_id"], "v": r["ver"], "st": r["status"], "url": url_for("contract_data", ct_id=r["id"])}
            if admin:
                row["n"] = len(needs(load(r["id"])))
                out.append(row)
                continue
            if r["status"] in DESK:                 # своё предложение: автору нужен только номер изменения
                out.append(dict(row, st="wish" if r["status"] == "draft" else r["status"]))
                continue
            mine = db.execute("SELECT s.state FROM contract_signers s JOIN characters h ON h.id = s.character_id WHERE s.contract_id = ? AND h.owner_id = ?", (r["id"], uid)).fetchall()
            if mine:
                row.update(mine=True, title=r["title"], rev=r["rev"], wait=r["status"] == "open" and any(s[0] == "wait" for s in mine),
                           fight=r["campaign_id"] in fights, open=not r["secret"])
                if r["ev_kind"] and now - r["ev_at"] < EV_TTL:
                    row["ev"] = {"key": f"{r['id']}-{int(r['ev_at'] * 10)}", "kind": r["ev_kind"], "age": round(now - r["ev_at"], 2)}
            elif r["secret"]:
                continue
            out.append(row)
        return out

    def party_view(cid):
        """«Отряд»: сколько ждёт Мастера; игроку — листы, которые ждут его подписи, и сколько договоров у героя."""
        rows = in_play(cid)
        if a.is_admin():
            return {"n": sum(1 for ct, _ in rows if needs(ct)), "wait": [], "url": url_for("contracts", cid=cid)}
        wait = [{"id": ct["id"], "title": ct["title"], "heroes": [s["character_id"] for s in ct["signers"] if s["owner_id"] == me() and s["state"] in ("wait", "ask")]}
                for ct, who in rows if who == "signer" and ct["status"] == "open"]
        return {"n": 0, "wait": [w for w in wait if w["heroes"]], "url": url_for("contracts", cid=cid), "any": bool(rows)}

    def hero_view(chid):
        """Лист героя: его скреплённые договоры — владельцу и Мастеру."""
        ids = [r[0] for r in get_db().execute("SELECT c.id FROM contracts c JOIN contract_signers s ON s.contract_id = c.id WHERE s.character_id = ? AND c.status != 'gone'"
                                              " ORDER BY c.id DESC", (chid,))]
        out = []
        for i in ids:
            ct = load(i)
            who = role(ct)
            if who in ("gm", "signer", "author") and not (who == "gm" and ct["status"] == "draft"):
                out.append(card(ct, who))
        return out

    def can_offer(ch):
        """Может ли смотрящий предложить договор от имени этого героя: игрок, свой живой согласованный герой в кампании."""
        return bool(ch["campaign_id"]) and not a.is_admin() and ch["owner_id"] == me() and ch["status"] == "alive" and ch["approval"] == "approved"

    # ------------------------------------------------------------------ часы мира
    def clock_moved(cid, old, new):
        """Срок: за день и в день — Мастеру. Сами часы договор не нарушают."""
        if new is None or (cid, old, new) in g.setdefault("contract_clock", set()):
            return
        g.contract_clock.add((cid, old, new))
        db = get_db()
        for r in db.execute("SELECT id, title, term_days, due, secret FROM contracts WHERE campaign_id = ? AND status = 'signed' AND term_kind = 'days'", (cid,)).fetchall():
            if r["due"] is None:
                db.execute("UPDATE contracts SET due = ?, ver = ver + 1 WHERE id = ?", (new + r["term_days"] * DAY, r["id"]))
                continue
            if old is None or new <= old:
                continue
            text = f"Договор «{r['title']}»: срок вышел" if old < r["due"] <= new else f"Договор «{r['title']}»: остался день" if r["term_days"] > 1 and old < r["due"] - DAY <= new else ""
            if text:
                db.execute("UPDATE contracts SET ver = ver + 1 WHERE id = ?", (r["id"],))
                a.log_event(cid, text, "contract", gm_only=True)
                a.notify_admins(text, url_for("contract", ct_id=r["id"]), cid)

    prev_moved, prev_passed = a.world_time_moved, a.clock_passed

    def moved(cid, old, new):
        clock_moved(cid, old, new)
        return prev_moved(cid, old, new)

    def passed(cid, old, new):
        clock_moved(cid, old, new)
        return prev_passed(cid, old, new)

    a.world_time_moved, a.clock_passed = moved, passed
    a.contracts_live, a.contracts_tv = live, tv
    app.jinja_env.globals.update(contract_party=party_view, contract_hero=hero_view, contract_can=can_offer, contract_names=D.STATUS)
    a.HELP["contract"] = {
        "gm": "Бумага — это вид листа, печать и то, как он погибнет, если договор нарушен. К любым условиям подойдёт любая.\n"
              "Правка текста на столе снимает все подписи: подписано то, что прочитано. После скрепления текст уже не изменить.\n"
              "Скрытые строки игрок видит как неразборчивую вязь, ещё до подписи. Нажмёт на неё — вам придёт просьба. Что там написано, он узнает, когда вы ответите «Разобрать» или строка сработает.\n"
              "Тайный договор видят вы и подписавшие. В отряде и на телевизоре его нет.\n"
              "Срок идёт по часам мира. Когда он выйдет, вы получите уведомление; нарушен ли договор, решаете вы.\n"
              "Игрок может предложить договор сам. Он придёт вам уведомлением: поправьте и положите перед героями или верните с ответом.\n"
              "Выкуп можно назначить и после подписания. Деньги спишутся с героя, только когда вы его примете.\n"
              "Дар, метку или долг выдайте герою сами: договор лист не меняет.",
        "pl": "Свой договор можно предложить: кнопка здесь и на листе героя. До отправки его видите только вы, после — вы и Мастер.\n"
              "Подпись можно стереть и поставить заново, пока Мастер не скрепил договор.\n"
              "Хотите другие условия — отметьте строки и договоритесь с Мастером. Когда текст изменится, лист придёт снова.\n"
              "Неразборчивая вязь внизу — мелкий шрифт. Нажмите на неё, и Мастер скажет, что нужно для проверки."}
