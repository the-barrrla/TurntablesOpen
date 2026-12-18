"""Таблицы случайностей: свои таблицы Мастера, встроенные своими словами и заготовки.

Сайт не бросает: Мастер вписывает выпавшее, сайт подсвечивает строку и показывает её всем (карточка у игроков и на
телевизоре — сцена «table» в static/fx.js) или только Мастеру. У строки бывает действие: положить в добычу, поставить
состояние, добавить эффект герою, начать бой с врагами, открыть форму действия.

Встроенные таблицы — turntables/random_tables_data.py: их нельзя удалить, но можно скопировать и изменить.
Свои таблицы — общая библиотека Мастера (не привязана к кампании); результаты бросков — в кампании.
Окно «Бросок по таблице» из других мест (бой, путешествие) — static/rtables.js, атрибут data-rtable.

Подключение: install(app_module) в конце app.py; SCHEMA вызывает init_db.
"""
import json
import re

from flask import abort, flash, redirect, render_template, request, url_for
from werkzeug.datastructures import MultiDict

from turntables import dnd_data as D
from turntables import marks as M
from turntables import random_tables_data as RD
from turntables import tracker

SCHEMA = """
CREATE TABLE IF NOT EXISTS random_tables (      -- свои таблицы случайностей Мастера
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT NOT NULL,
    die         INTEGER NOT NULL DEFAULT 20,
    cat         TEXT NOT NULL DEFAULT '',
    note        TEXT NOT NULL DEFAULT '',
    rows        TEXT NOT NULL DEFAULT '[]',          -- [{lo, hi, text, act}]
    src         TEXT NOT NULL DEFAULT '',            -- ключ встроенной таблицы, с которой скопирована
    created_at  TEXT NOT NULL,
    updated_at  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS table_rolls (         -- записанные результаты: что выпало и кому показано
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    tkey        TEXT NOT NULL,
    name        TEXT NOT NULL,
    roll        INTEGER NOT NULL,
    text        TEXT NOT NULL DEFAULT '',
    shown       INTEGER NOT NULL DEFAULT 0,
    created_at  TEXT NOT NULL
);
"""
DICE = (4, 6, 8, 10, 12, 20, 100)
MAX_ROWS = 200
ACT_KINDS = {"": "Без действия", "loot": "В добычу", "cond": "Состояние", "mark": "Эффект герою",
             "combat": "Начать бой", "action": "Форма действия"}
ACT_TYPES = (("attack", "Атака"), ("spell", "Заклинание"), ("heal", "Лечение"), ("item", "Предмет"),
             ("feature", "Умение"), ("common", "Общее"), ("other", "Другое"))
COIN_WORDS = {"мм": "cp", "см": "sp", "эм": "ep", "зм": "gp", "пм": "pp"}
COIN_NAMES = {v: k for k, v in COIN_WORDS.items()}
DICE_RE = r"\d*\s*к\s*\d+(?:\s*[+−-]\s*\d+)?|\d+"


def _s(v, n=400):
    return " ".join(str(v or "").split())[:n]


def _int(v, d=None, lo=None, hi=None):
    try:
        x = int(str(v).strip())
    except (TypeError, ValueError):
        return d
    if lo is not None and x < lo or hi is not None and x > hi:
        return d
    return x


def label(lo, hi, die):
    """«01–05» для к100 (100 пишется «00»), «3–4» и «7» — для остальных костей."""
    def one(n):
        return ("00" if n == 100 else f"{n:02d}") if die == 100 else str(n)
    return one(lo) if lo == hi else f"{one(lo)}–{one(hi)}"


def row_for(rows, n):
    """Строка, в диапазон которой попадает выпавшее (первая из подходящих) или None."""
    return next((r for r in rows if r["lo"] <= n <= r["hi"]), None)


def check_rows(rows, die):
    """Что не так с диапазонами: непокрытые числа и числа, попавшие в несколько строк (тексты для Мастера)."""
    hits = [0] * (die + 1)
    for r in rows:
        for n in range(max(1, r["lo"]), min(die, r["hi"]) + 1):
            hits[n] += 1

    def spans(ns):
        out, start = [], None
        for i, n in enumerate(ns):
            if start is None:
                start = n
            if i + 1 == len(ns) or ns[i + 1] != n + 1:
                out.append(label(start, n, die))
                start = None
        return out
    gaps = spans([n for n in range(1, die + 1) if hits[n] == 0])
    twice = spans([n for n in range(1, die + 1) if hits[n] > 1])
    out = []
    if gaps:
        out.append("Ни в одну строку не попадают: " + ", ".join(gaps[:8]) + ("…" if len(gaps) > 8 else "") + ".")
    if twice:
        out.append("Попадают в несколько строк (сработает верхняя): " + ", ".join(twice[:8]) + ("…" if len(twice) > 8 else "") + ".")
    return out


def spread(n, die):
    """Диапазоны для n строк без номеров: поровну, если делится (10 строк на к100 — по 10), иначе по одной."""
    if n and die % n == 0 and n < die:
        step = die // n
        return [(i * step + 1, (i + 1) * step) for i in range(n)]
    return [(i + 1, i + 1) for i in range(n)]


LINE_RE = re.compile(r"^\s*(\d{1,3})\s*(?:[–—-]\s*(\d{1,3}))?\s*(?:[.:)|]\s*|\s+)(.+)$")


def parse_paste(text, die):
    """Список текстом → строки. «01–05: текст», «3-4 текст», «7. текст» — с номерами; без номеров — раскладка spread.
    «00» в к100 — это 100. Пустые строки и заголовки «к20 | Результат» пропускаются."""
    lines = [ln.strip() for ln in (text or "").replace("\r", "").split("\n")]
    lines = [ln.lstrip("•*-– ").strip() if not LINE_RE.match(ln) else ln for ln in lines if ln.strip()]
    lines = [ln for ln in lines if not re.fullmatch(r"(?i)к?\d*\s*[|:]?\s*(результат|эффект|что)?", ln)]

    def num(x):
        v = int(x)
        return 100 if v == 0 and die == 100 else v
    numbered = [LINE_RE.match(ln) for ln in lines]
    if lines and sum(1 for m in numbered if m) * 2 >= len(lines):
        out = []
        for ln, m in zip(lines, numbered):
            if m:
                lo = num(m.group(1))
                hi = num(m.group(2)) if m.group(2) else lo
                out.append({"lo": min(lo, hi), "hi": max(lo, hi), "text": _s(m.group(3), 600), "act": None})
            elif out:            # продолжение текста предыдущей строки
                out[-1]["text"] = _s(out[-1]["text"] + " " + ln, 600)
        return out[:MAX_ROWS]
    return [{"lo": lo, "hi": hi, "text": _s(t, 600), "act": None} for (lo, hi), t in zip(spread(len(lines[:MAX_ROWS]), die), lines)]


# ---------------- действия строк ----------------
COIN_RE = re.compile(r"^(?P<dice>" + DICE_RE + r")\s*(?:[×x*х]\s*(?P<mul>\d+))?\s*(?P<k>мм|см|эм|зм|пм)$", re.I)
QTY_RE = re.compile(r"^(?:(\d+)\s*[×x*х]?\s+)?(.+)$")


def clean_act(act):
    """Действие строки → допустимый вид или None."""
    if not isinstance(act, dict) or act.get("t") not in ACT_KINDS or not act.get("t"):
        return None
    t = act["t"]
    if t == "loot":
        coins = [{"dice": _s(c.get("dice"), 16) or "1", "mul": _int(c.get("mul"), 1, 1, 10 ** 6), "k": c.get("k")}
                 for c in act.get("coins") or [] if isinstance(c, dict) and c.get("k") in COIN_NAMES][:5]
        items = [_s(x, 80) for x in act.get("items") or [] if _s(x, 80)][:10]
        return {"t": t, "coins": coins, "items": items} if coins or items else None
    if t == "cond":
        if act.get("cond") not in D.CONDITIONS_BY_ID:
            return None
        return {"t": t, "cond": act["cond"], "rounds": _int(act.get("rounds"), None, 1, 999), "mark": _s(act.get("mark"), 160)}
    if t == "mark":
        return {"t": t, "text": _s(act.get("text"), 160)}
    if t == "combat":
        en = [{"name": _s(e.get("name"), 60), "count": _s(e.get("count"), 16) or "1"} for e in act.get("enemies") or []
              if isinstance(e, dict) and _s(e.get("name"), 60)][:6]
        return {"t": t, "enemies": en} if en else None
    if t == "action":
        return {"t": t, "ty": act.get("ty") if act.get("ty") in dict(ACT_TYPES) else "other"}
    return None


def parse_act(kind, param):
    """Поле «действие» редактора: вид и текст параметра → действие. Примеры параметра:
    В добычу — «Зелье лечения, 2 Факел; 2к6×10 зм, 15 см»; Начать бой — «1к4+1 Волк, Капитан бандитов»;
    Эффект герою — текст метки (пусто — текст строки); Состояние и Форма действия — значение списка."""
    param = _s(param, 300)
    if kind == "loot":
        coins, items = [], []
        for part in re.split(r"[;,]", param):
            part = part.strip()
            if not part:
                continue
            m = COIN_RE.match(part.replace(" ", " "))
            if m:
                coins.append({"dice": m.group("dice").replace(" ", ""), "mul": int(m.group("mul") or 1), "k": COIN_WORDS[m.group("k").lower()]})
            else:
                items.append(part)
        return clean_act({"t": "loot", "coins": coins, "items": items})
    if kind == "cond":
        return clean_act({"t": "cond", "cond": param})
    if kind == "mark":
        return clean_act({"t": "mark", "text": param})
    if kind == "combat":
        en = []
        for part in re.split(r"[;,]", param):
            m = re.match(r"^\s*(" + DICE_RE + r")?\s*(?:[×x*х]\s*)?(.+?)\s*$", part)
            if m and m.group(2):
                en.append({"name": m.group(2), "count": (m.group(1) or "1").replace(" ", "")})
        return clean_act({"t": "combat", "enemies": en})
    if kind == "action":
        return clean_act({"t": "action", "ty": param})
    return None


def act_param(act):
    """Обратно: действие → текст параметра для редактора."""
    if not act:
        return ""
    t = act["t"]
    if t == "loot":
        coins = [f"{c['dice']}{'×' + str(c['mul']) if c['mul'] != 1 else ''} {COIN_NAMES[c['k']]}" for c in act["coins"]]
        return ", ".join(act["items"]) + ("; " if act["items"] and coins else "") + ", ".join(coins)
    if t == "cond":
        return act["cond"]
    if t == "mark":
        return act["text"]
    if t == "combat":
        return ", ".join((e["count"] + " " if e["count"] != "1" else "") + e["name"] for e in act["enemies"])
    if t == "action":
        return act["ty"]
    return ""


def act_text(act):
    """Коротко, что сделает кнопка строки (подсказка в таблице)."""
    if not act:
        return ""
    t = act["t"]
    if t == "loot":
        parts = act["items"] + [f"{c['dice']}{' × ' + str(c['mul']) if c['mul'] != 1 else ''} {COIN_NAMES[c['k']]}" for c in act["coins"]]
        return "В добычу: " + ", ".join(parts)
    if t == "cond":
        return "Состояние: " + D.CONDITIONS_BY_ID[act["cond"]]["name"].lower()
    if t == "mark":
        return "Эффект герою" + (f": {act['text']}" if act["text"] else "")
    if t == "combat":
        return "Бой: " + ", ".join(f"{e['name']} × {e['count']}" for e in act["enemies"])
    if t == "action":
        return "Форма действия: " + dict(ACT_TYPES)[act["ty"]].lower()
    return ""


def clean_rows(raw, die):
    out = []
    for r in raw if isinstance(raw, list) else []:
        if not isinstance(r, dict):
            continue
        lo, hi = _int(r.get("lo"), None, 1, die), _int(r.get("hi"), None, 1, die)
        text = _s(r.get("text"), 600)
        if lo is None or not text:
            continue
        hi = lo if hi is None else hi
        out.append({"lo": min(lo, hi), "hi": max(lo, hi), "text": text, "act": clean_act(r.get("act"))})
    return out[:MAX_ROWS]


def dice_hint(s):
    """«2к6» → подсказка поля; «3» → готовое число (тогда поле уже заполнено)."""
    return int(s) if str(s).isdigit() else None


def install(a):
    app, get_db, now = a.app, a.get_db, a.now
    BUILT = {t["key"]: t for t in RD.tables()}

    # ---------------- таблицы ----------------
    def own(tid):
        r = get_db().execute("SELECT * FROM random_tables WHERE id = ?", (tid,)).fetchone()
        if r is None:
            abort(404)
        return r

    def own_dict(r):
        die = r["die"] if r["die"] in DICE else 20
        return {"key": str(r["id"]), "id": r["id"], "name": r["name"], "die": die, "cat": r["cat"], "note": r["note"],
                "rows": clean_rows(json.loads(r["rows"] or "[]"), die), "builtin": False, "src": r["src"]}

    def table(tkey):
        if tkey.isdigit():
            return own_dict(own(int(tkey)))
        t = BUILT.get(tkey)
        if t is None:
            abort(404)
        return t

    def all_tables():
        out = list(BUILT.values()) + [own_dict(r) for r in get_db().execute("SELECT * FROM random_tables ORDER BY cat, name COLLATE NOCASE")]
        cats = list(RD.CATS) + sorted({t["cat"] for t in out if t["cat"] and t["cat"] not in RD.CATS})
        return [(c, [t for t in out if (t["cat"] or "Свои") == c]) for c in cats + ["Свои"] if any((t["cat"] or "Свои") == c for t in out)]

    def payload(cid, t):
        """Таблица для окна броска (static/rtables.js): строки с подписями и всё, что нужно действиям."""
        rows = [dict(r, label=label(r["lo"], r["hi"], t["die"]), act_text=act_text(r["act"])) for r in t["rows"]]
        return {"key": t["key"], "name": t["name"], "die": t["die"], "note": t["note"], "rows": rows, "builtin": t["builtin"],
                "url": url_for("rtable_view", cid=cid, tkey=t["key"]), "roll": url_for("rtable_roll", cid=cid, tkey=t["key"]),
                "apply": url_for("rtable_apply", cid=cid, tkey=t["key"])}

    def context(cid):
        """Кто есть в кампании: герои для состояний и эффектов, участники для формы действия, идёт ли бой."""
        c = a.get_campaign(cid)
        heroes = [{"id": ch["id"], "name": ch["name"]} for ch in a.load_characters("c.campaign_id = ?", (cid,)) if ch["status"] != "dead"]
        parts = [{"key": p["key"], "name": p["name"], "group": p["group"]} for p in a.action_participants(c)]
        combat = bool(get_db().execute("SELECT 1 FROM combats WHERE campaign_id = ?", (cid,)).fetchone())
        return {"cid": cid, "heroes": heroes, "parts": parts, "combat": combat,
                "conds": [{"id": x["id"], "name": x["name"]} for x in D.CONDITIONS],
                "party": url_for("party", cid=cid), "action": url_for("action", cid=cid)}

    def recent(cid, n=12):
        return [dict(r) for r in get_db().execute("SELECT * FROM table_rolls WHERE campaign_id = ? ORDER BY id DESC LIMIT ?", (cid, n))]

    @app.route("/tables")
    @a.admin_required
    def rtables_home():
        """«Таблицы случайностей» из меню: открывается у текущей кампании."""
        c = next((c for c in a.all_campaigns() if c["status"] == "current" and not c["sandbox_user"]), None) or \
            next(iter(a.all_campaigns()), None)
        if c is None:
            flash("Сначала создайте кампанию.", "error")
            return redirect(url_for("index"))
        return redirect(url_for("rtables", cid=c["id"]))

    @app.route("/campaign/<int:cid>/tables")
    @a.admin_required
    def rtables(cid):
        c = a.get_campaign(cid)
        if request.args.get("format") == "json":
            return {"ok": True, "tables": [{"cat": cat, "items": [{"key": t["key"], "name": t["name"], "die": t["die"],
                                                                   "builtin": t["builtin"]} for t in ts]} for cat, ts in all_tables()]}
        return render_template("rtables.html", c=c, groups=all_tables(), recent=recent(cid), dice=DICE)

    @app.route("/campaign/<int:cid>/tables/<tkey>")
    @a.admin_required
    def rtable_view(cid, tkey):
        c, t = a.get_campaign(cid), table(tkey)
        data = payload(cid, t)
        if request.args.get("format") == "json":
            return {"ok": True, "table": data, "ctx": context(cid)}
        return render_template("rtable_view.html", c=c, t=t, data=data, ctx=context(cid), problems=check_rows(t["rows"], t["die"]),
                               recent=[r for r in recent(cid, 40) if r["tkey"] == t["key"]][:8])

    @app.route("/campaign/<int:cid>/tables/<tkey>/roll", methods=["POST"])
    @a.admin_required
    def rtable_roll(cid, tkey):
        """Записать выпавшее: «Показать всем» — строка в логе (она же в «Событиях» на ТВ) и уведомление игрокам; «Только мне» — строка для Мастера."""
        a.get_campaign(cid)
        t = table(tkey)
        n = _int(request.form.get("roll"), None, 1, t["die"])
        if n is None:
            return {"ok": False, "error": f"Впишите, что выпало: от 1 до {t['die']}."}, 400
        r = row_for(t["rows"], n)
        text = r["text"] if r else "Ни одна строка не подходит."
        everyone = request.form.get("show") == "all"
        get_db().execute("INSERT INTO table_rolls (campaign_id, tkey, name, roll, text, shown, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                         (cid, t["key"], t["name"], n, text, int(everyone), now()))
        a.log_event(cid, f"🎲 {t['name']} (к{t['die']}: {n}) — {text}", kind="check", gm_only=not everyone)
        if everyone:                            # без заставки: у игроков — уведомление, на телевизоре — строка в «Событиях»
            a.notify_campaign(cid, f"🎲 {t['name']} (к{t['die']}: {n}) — {text}", url_for("party", cid=cid))
        get_db().commit()
        return {"ok": True, "roll": n, "text": text, "shown": everyone}

    @app.route("/campaign/<int:cid>/tables/<tkey>/apply", methods=["POST"])
    @a.admin_required
    def rtable_apply(cid, tkey):
        """Действие строки, которое сайт делает сам: в добычу, состояние или эффект героям."""
        a.get_campaign(cid)
        t, f, db = table(tkey), request.form, get_db()
        r = row_for(t["rows"], _int(f.get("roll"), 0) or 0)
        act = r["act"] if r else None
        if not act or act["t"] not in ("loot", "cond", "mark"):
            return {"ok": False, "error": "У этой строки нет такого действия."}, 400
        snap = a.Snapshot()
        if act["t"] == "loot":
            added, delta, rows = [], [], []
            md = MultiDict([("row", str(i)) for i in range(len(act["items"]))] +
                           [(f"r{i}_name", nm) for i, nm in enumerate(act["items"])])
            for name, kind, qty, weight, data in a.loot_rows_from_form(md):
                lid = db.execute("INSERT INTO loot (campaign_id, name, kind, qty, weight, data, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                                 (cid, name, kind, max(1, qty), weight, json.dumps(data, ensure_ascii=False), now())).lastrowid
                snap._add(f"row:loot:{lid}", None)
                added.append(f"«{name}»" + (f" ×{qty}" if qty > 1 else ""))
                rows.append((name, kind, max(1, qty), weight, data))
            coins = a.loot_coins(cid)
            got = {}
            for i, cn in enumerate(act["coins"]):
                fixed = dice_hint(cn["dice"])
                v = _int(f.get(f"coin_{i}"), fixed, 0, 10 ** 6)
                if v is None:
                    return {"ok": False, "error": f"Впишите, что выпало на {cn['dice']} ({COIN_NAMES[cn['k']]})."}, 400
                got[cn["k"]] = got.get(cn["k"], 0) + v * cn["mul"]
            if any(got.values()):
                snap._add(f"lootc:{cid}", a.loot_raw(cid))
                for k, v in got.items():
                    coins[k] = coins.get(k, 0) + v
                a.save_loot_coins(cid, coins)
                delta = [f"+{v} {COIN_NAMES[k]}" for k, v in got.items() if v]
            if not added and not delta:
                return {"ok": False, "error": "Класть в добычу нечего."}, 400
            what = ", ".join(added + delta)
            a.log_event(cid, f"🎲 {t['name']}: в общую добычу — {what}", kind="item", undo=snap.dump())
            if not a.loot_cards_scene(cid, rows, what, got, f):          # карт две и больше (монеты — тоже карта) — сундук с картами
                a.fx_event(cid, "loot", sub=what, **a.loot_card_one(rows, got))
            db.commit()
            return {"ok": True, "done": "В добыче: " + what}
        ids = {int(x) for x in f.getlist("hero") if x.isdigit()}
        heroes = [ch for ch in a.load_characters("c.campaign_id = ?", (cid,)) if ch["id"] in ids]
        if not heroes:
            return {"ok": False, "error": "Отметьте, кому."}, 400
        lines = []
        rounds = _int(f.get("rounds"), act.get("rounds"), 1, 999) if act["t"] == "cond" else None
        text = (act.get("mark") if act["t"] == "cond" else act.get("text")) or r["text"]
        for ch in heroes:
            snap.char(ch["id"])
            st, ctx = a.load_char_state(ch["id"]), a.char_ctx(ch)
            notes = []
            if act["t"] == "cond":
                keep = [(x["key"], x["rounds"]) for x in st["conditions"] if x["key"] != act["cond"]]
                tracker.set_effects(st, ctx, keep + [(act["cond"], rounds)], None, notes)
                lines += notes or [f"{ch['name']}: {D.CONDITIONS_BY_ID[act['cond']]['name'].lower()}."]
            if act["t"] == "mark" or act.get("mark"):     # у безумия — ещё и метка с текстом строки
                M.add(st, "other", _s(text, 160), src=f"table:{t['key']}", same=False)
                lines.append(f"{ch['name']}: {_s(text, 160)}")
            a.save_char_state(ch["id"], st)          # владельцу придёт «Мастер изменил…» — от строки лога с отменой
        a.log_event(cid, [f"🎲 {t['name']}"] + lines, kind="action", undo=snap.dump())
        db.commit()
        return {"ok": True, "done": "Готово: " + ", ".join(ch["name"] for ch in heroes)}

    # ---------------- свои таблицы ----------------
    def rows_from_form(f, die):
        out = []
        for lo, hi, text, kind, param, pcond, pact in zip(f.getlist("lo"), f.getlist("hi"), f.getlist("text"), f.getlist("act"),
                                                           f.getlist("param"), f.getlist("pcond"), f.getlist("pact")):
            p = pcond if kind == "cond" else pact if kind == "action" else param
            out.append({"lo": lo, "hi": hi or lo, "text": text, "act": parse_act(kind, p)})
        return clean_rows(out, die)

    @app.route("/campaign/<int:cid>/tables/new", methods=["GET", "POST"], defaults={"tid": None})
    @app.route("/campaign/<int:cid>/tables/<int:tid>/edit", methods=["GET", "POST"])
    @a.admin_required
    def rtable_edit(cid, tid):
        c, db = a.get_campaign(cid), get_db()
        t = own_dict(own(tid)) if tid else {"key": "", "name": "", "die": 20, "cat": "", "note": "", "rows": [], "builtin": False, "src": ""}
        if request.method == "POST":
            f = request.form
            die = _int(f.get("die"), 20)
            die = die if die in DICE else 20
            name = _s(f.get("name"), 120)
            rows = rows_from_form(f, die)
            if not name:
                flash("Назовите таблицу.", "error")
            elif not rows:
                flash("Добавьте хотя бы одну строку с номером и текстом.", "error")
            else:
                vals = (name, die, _s(f.get("cat"), 40), f.get("note", "").strip()[:1000], json.dumps(rows, ensure_ascii=False), now())
                if tid:
                    db.execute("UPDATE random_tables SET name = ?, die = ?, cat = ?, note = ?, rows = ?, updated_at = ? WHERE id = ?", vals + (tid,))
                else:
                    tid = db.execute("INSERT INTO random_tables (name, die, cat, note, rows, updated_at, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                                     vals + (now(),)).lastrowid
                db.commit()
                for p in check_rows(rows, die):
                    flash(p, "info")
                flash(f"Таблица «{name}» сохранена.", "ok")
                return redirect(url_for("rtable_view", cid=cid, tkey=str(tid)))
            t = dict(t, name=name or t["name"], die=die, cat=_s(f.get("cat"), 40), note=f.get("note", ""), rows=rows)
        rows = [dict(r, kind=(r["act"] or {}).get("t", ""), param=act_param(r["act"])) for r in t["rows"]]
        cats = sorted(set(RD.CATS) | {r["cat"] for r in db.execute("SELECT DISTINCT cat FROM random_tables") if r["cat"]})
        return render_template("rtable_edit.html", c=c, t=t, rows=rows, dice=DICE, kinds=ACT_KINDS, act_types=ACT_TYPES,
                               conds=D.CONDITIONS, cats=cats)

    @app.route("/campaign/<int:cid>/tables/parse", methods=["POST"])
    @a.admin_required
    def rtable_parse(cid):
        """«Вставить списком»: текст → строки для редактора (ещё не сохраняются)."""
        die = _int(request.form.get("die"), 20)
        die = die if die in DICE else 20
        rows = parse_paste(request.form.get("text", ""), die)
        return {"ok": True, "rows": [{"lo": r["lo"], "hi": r["hi"], "text": r["text"]} for r in rows], "problems": check_rows(rows, die)}

    @app.route("/campaign/<int:cid>/tables/<tkey>/copy", methods=["POST"])
    @a.admin_required
    def rtable_copy(cid, tkey):
        """Скопировать таблицу (встроенную или свою) в свои — её можно править."""
        a.get_campaign(cid)
        t = table(tkey)
        tid = get_db().execute("INSERT INTO random_tables (name, die, cat, note, rows, src, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                               (t["name"] + " (своя)", t["die"], t["cat"], t["note"], json.dumps(t["rows"], ensure_ascii=False),
                                t["key"] if t["builtin"] else t.get("src", ""), now(), now())).lastrowid
        get_db().commit()
        flash("Копия готова. Поправьте её как нужно.", "ok")
        return redirect(url_for("rtable_edit", cid=cid, tid=tid))

    @app.route("/campaign/<int:cid>/tables/<int:tid>/delete", methods=["POST"])
    @a.admin_required
    def rtable_delete(cid, tid):
        r = own(tid)
        get_db().execute("DELETE FROM random_tables WHERE id = ?", (tid,))
        get_db().commit()
        flash(f"Таблица «{r['name']}» удалена.", "ok")
        return redirect(url_for("rtables", cid=cid))

    app.jinja_env.globals["rtable_label"] = label
