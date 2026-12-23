"""Таблицы случайностей: свои таблицы Мастера, встроенные своими словами и заготовки.

Сайт не бросает: Мастер вписывает выпавшее, сайт подсвечивает строку и показывает её всем (карточка у игроков и на
телевизоре — сцена «table» в static/fx.js) или только Мастеру. У строки бывает действие: положить в добычу, поставить
состояние, добавить эффект герою, уронить хиты героя до 0 (или до 0 и стабилизировать), начать бой с врагами,
открыть форму действия.

Встроенные таблицы — turntables/random_tables_data.py: их нельзя удалить, но можно скопировать и изменить.
Свои таблицы — общая библиотека Мастера (не привязана к кампании); результаты бросков — в кампании.
Окно «Бросок по таблице» из других мест (бой, путешествие) — static/rtables.js, атрибут data-rtable.

Подключение: install(app_module) в конце app.py; SCHEMA вызывает init_db.
"""
import json
import re
import time

from flask import abort, flash, redirect, render_template, request, url_for
from werkzeug.datastructures import MultiDict

from turntables import chase_rules as CH
from turntables import combat_rules as CR
from turntables import dnd_data as D
from turntables import marks as M
from turntables import packs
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
    chase       INTEGER NOT NULL DEFAULT 0,          -- «Для погони»: есть в выборе местности (turntables/chase_tables.py)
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
             "hp0": "Хиты до 0", "hp0-stable": "Хиты до 0, стабилен", "save": "Спасбросок", "check": "Проверка",
             "attack": "Атака", "passive": "Пассивное Восприятие", "item": "Вещь", "combat": "Начать бой", "action": "Форма действия"}
ZERO = ("hp0", "hp0-stable")          # хиты героя до 0: без сознания и спасброски от смерти — или сразу стабилен
AB_KEYS = ("str", "dex", "con", "int", "wis", "cha")
AB_RU = {v: k for k, v in CH.AB_NOM.items()}                 # «Ловкость»
AB_STEMS = (("сил", "str"), ("лов", "dex"), ("тел", "con"), ("инт", "int"), ("мудр", "wis"), ("мдр", "wis"), ("хар", "cha"))
SKILL_RU = {x["id"]: x["name"] for x in D.SKILLS}             # «Акробатика»
SKILL_ID = {v.lower(): k for k, v in SKILL_RU.items()}
# состояние в тексте параметра: «сбитый с ног», «ничком», «опутан»…
COND_STEMS = [(c["name"].lower()[:5], c["id"]) for c in D.CONDITIONS] + [("ничком", "prone"), ("сбит", "prone"),
                                                                        ("без сознания", "unconscious")]
ACT_TYPES = (("attack", "Атака"), ("spell", "Заклинание"), ("heal", "Лечение"), ("item", "Предмет"),
             ("feature", "Умение"), ("common", "Общее"), ("other", "Другое"))
COIN_WORDS = {"мм": "cp", "см": "sp", "эм": "ep", "зм": "gp", "пм": "pp"}
COIN_NAMES = {v: k for k, v in COIN_WORDS.items()}
DICE_RE = r"\d*\s*к\s*\d+(?:\s*[+−-]\s*\d+)?|\d+"


CHASE_SRC = ("chase-city", "chase-wild")      # копии этих встроенных таблиц сразу «Для погони»


def upgrade(db):
    db.executescript(SCHEMA)
    if "chase" not in {r[1] for r in db.execute("PRAGMA table_info(random_tables)")}:
        db.execute("ALTER TABLE random_tables ADD COLUMN chase INTEGER NOT NULL DEFAULT 0")
        db.execute("UPDATE random_tables SET chase = 1 WHERE src IN (?, ?)", CHASE_SRC)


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


def check_rows(rows, die, chase=False):
    """Что не так с диапазонами: непокрытые числа и числа, попавшие в несколько строк (тексты для Мастера).
    У таблицы «Для погони» непокрытые числа — это «без осложнений»."""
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
        out.append(("Без осложнений: " if chase else "Ни в одну строку не попадают: ") + ", ".join(gaps[:8]) + ("…" if len(gaps) > 8 else "") + ".")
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
        out = {"t": t, "cond": act["cond"], "rounds": _int(act.get("rounds"), None, 1, 999), "mark": _s(act.get("mark"), 160)}
        alt = [x for x in act.get("alt") or [] if x in D.CONDITIONS_BY_ID and x != act["cond"]][:4]
        if alt:             # другие состояния на выбор: «ослеплён (25%) или оглох (75%)»
            out["alt"] = list(dict.fromkeys(alt))
        if _s(act.get("sp"), 40):
            out["sp"] = _s(act["sp"], 40)
        return out
    if t == "mark":         # правила метки — см. turntables/marks.py (rf, spd) и random_tables_data._mark
        out = {"t": t, "text": _s(act.get("text"), 160)}
        for k, n in (("rf", 160), ("spd", 8), ("sp", 40), ("note", 200)):
            if _s(act.get(k), n):
                out[k] = _s(act[k], n)
        if _int(act.get("rounds"), None, 1, 99):
            out["rounds"] = _int(act["rounds"], None, 1, 99)
        if act.get("nr"):
            out["nr"] = 1
        return out
    if t == "combat":
        en = [{"name": _s(e.get("name"), 60), "count": _s(e.get("count"), 16) or "1"} for e in act.get("enemies") or []
              if isinstance(e, dict) and _s(e.get("name"), 60)][:6]
        return {"t": t, "enemies": en} if en else None
    if t == "action":
        return {"t": t, "ty": act.get("ty") if act.get("ty") in dict(ACT_TYPES) else "other"}
    if t in ZERO:
        return {"t": t}
    if t == "save":
        dc, cond = _int(act.get("dc"), None, 1, 40), act.get("cond") if act.get("cond") in D.CONDITIONS_BY_ID else ""
        if act.get("ab") not in AB_KEYS or dc is None:
            return None
        return {"t": t, "ab": act["ab"], "dc": dc, "half": bool(act.get("half")), "dmg": _clean_dmg(act.get("dmg")), "cond": cond,
                "rounds": _int(act.get("rounds"), None, 1, 999) if cond else None, "exh": _int(act.get("exh"), 0, 0, 6)}
    if t == "check":
        opts = [[o[0], o[1] if o[1] in SKILL_RU else None] for o in act.get("opts") or []
                if isinstance(o, (list, tuple)) and len(o) == 2 and o[0] in AB_KEYS][:4]
        dc = _int(act.get("dc"), None, 1, 40)
        return {"t": t, "opts": opts, "dc": dc} if opts and dc else None
    if t == "attack":
        bonus, dmg = _int(act.get("bonus"), None, -10, 30), _clean_dmg(act.get("dmg"))
        return {"t": t, "bonus": bonus, "dmg": dmg} if bonus is not None and dmg else None
    if t == "passive":
        return {"t": t}
    if t == "item":
        return {"t": t, "name": _s(act.get("name"), 80)} if _s(act.get("name"), 80) else None
    return None


def _clean_dmg(raw):
    """Части урона строки: [{dice: «2к6», dt: «bludg»}] — кости бросает Мастер и вписывает выпавшее."""
    return [{"dice": _s(p.get("dice"), 40), "dt": p.get("dt") if p.get("dt") in CR.DTYPE_RU else ""}
            for p in raw or [] if isinstance(p, dict) and _s(p.get("dice"), 40)][:3]


def _dmg_of(part):
    """«2к6 дробящего» → {dice: «2к6», dt: «bludg»}; без костей — None."""
    if not re.search(r"\d\s*к\s*\d", part):
        return None
    words = part.split()
    dt = next((CR.types_all(w)[0] for w in words if CR.types_all(w)), "")
    return {"dice": " ".join(w for w in words if not CR.types_all(w)), "dt": dt}


def _cond_of(low):
    return next((cid for stem, cid in COND_STEMS if stem in low), "")


def _dmg_text(p):
    return (p["dice"] + " " + CR.DTYPE_RU.get(p["dt"], "")).strip()


def _check_text(act):
    return " или ".join(f"{AB_RU[ab]} ({SKILL_RU[sk]})" if sk else AB_RU[ab] for ab, sk in act["opts"])


def save_text(act):
    """«Спасбросок Ловкости Сл 12; провал — 2к6 дробящий, сбитый с ног, истощение +1»."""
    fail = [_dmg_text(p) for p in act["dmg"]] + \
        ([D.CONDITIONS_BY_ID[act["cond"]]["name"].lower() + (f" ({act['rounds']} р.)" if act["rounds"] else "")] if act["cond"] else []) + \
        ([f"истощение +{act['exh']}"] if act["exh"] else [])
    return f"Спасбросок {CH.AB_GEN[act['ab']]} Сл {act['dc']}" + ("; провал — " + ", ".join(fail) if fail else "") + \
        ("; успех — половина урона" if act["half"] and act["dmg"] else "")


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
    if kind in ZERO:
        return clean_act({"t": kind})
    parts = [x.strip() for x in re.split(r"[;,]", param) if x.strip()]
    if kind == "save":         # «Ловкость 12; 2к6 дробящий; сбитый с ног; 1 раунд; половина при успехе; истощение 1»
        act = {"t": "save", "ab": None, "dc": None, "half": False, "dmg": [], "cond": "", "rounds": None, "exh": 0}
        for part in parts:
            low = part.lower()
            m = re.match(r"^(?:спасбросок\s+)?([а-яё]+)\s*(?:сл\s*)?(\d+)$", low)
            ab = m and next((k for stem, k in AB_STEMS if m.group(1).startswith(stem)), None)
            if ab and act["ab"] is None:
                act["ab"], act["dc"] = ab, int(m.group(2))
            elif "половин" in low:
                act["half"] = True
            elif "истощ" in low:
                act["exh"] = _int(re.sub(r"\D", "", low), 1) or 1
            elif re.match(r"^\d+\s*раунд", low):
                act["rounds"] = int(re.match(r"^(\d+)", low).group(1))
            elif _dmg_of(part):
                act["dmg"].append(_dmg_of(part))
            elif _cond_of(low):
                act["cond"] = _cond_of(low)
        return clean_act(act)
    if kind == "check":        # «Сила (Атлетика) или Ловкость (Акробатика); Сл 10»
        nums = re.findall(r"\d+", param)
        opts = [[CH.AB_NOM[ab], SKILL_ID.get(sk.strip().lower()) if sk else None] for ab, sk in CH.OPTION_RX.findall(param)]
        return clean_act({"t": "check", "opts": opts, "dc": nums[-1] if nums else None})
    if kind == "attack":       # «+3; 1к6+1 колющий»
        m = re.match(r"^\s*([+−-]?\s*\d+)\s*$", parts[0]) if parts else None
        return clean_act({"t": "attack", "bonus": m.group(1).replace("−", "-").replace(" ", "") if m else None,
                          "dmg": [d for d in map(_dmg_of, parts[1:] if m else parts) if d]})
    if kind == "passive":
        return clean_act({"t": "passive"})
    if kind == "item":
        return clean_act({"t": "item", "name": param})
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
    if t == "save":
        return "; ".join([f"{AB_RU[act['ab']]} {act['dc']}"] + [_dmg_text(p) for p in act["dmg"]] +
                         ([D.CONDITIONS_BY_ID[act["cond"]]["name"].lower()] if act["cond"] else []) +
                         ([f"{act['rounds']} раунд"] if act["rounds"] else []) + (["половина при успехе"] if act["half"] else []) +
                         ([f"истощение {act['exh']}"] if act["exh"] else []))
    if t == "check":
        return f"{_check_text(act)}; Сл {act['dc']}"
    if t == "attack":
        return "; ".join([f"{act['bonus']:+d}"] + [_dmg_text(p) for p in act["dmg"]])
    if t == "item":
        return act["name"]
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
        return "Состояние: " + " или ".join(D.CONDITIONS_BY_ID[c]["name"].lower() for c in [act["cond"]] + act.get("alt", []))
    if t == "mark":
        return "Эффект герою" + (f": {act['text']}" if act["text"] else "")
    if t == "combat":
        return "Бой: " + ", ".join(f"{e['name']} × {e['count']}" for e in act["enemies"])
    if t == "action":
        return "Форма действия: " + dict(ACT_TYPES)[act["ty"]].lower()
    if t in ZERO:
        return "Хиты до 0" + (", стабилизирован" if t == "hp0-stable" else "")
    if t == "save":
        return save_text(act)
    if t == "check":
        return f"Проверка: {_check_text(act)}, Сл {act['dc']}"
    if t == "attack":
        return f"Атака {act['bonus']:+d}, урон " + " + ".join(_dmg_text(p) for p in act["dmg"])
    if t == "passive":
        return "Пассивное Восприятие героев"
    if t == "item":
        return f"Вещь: {act['name']}"
    return ""


def drop_to_zero(st, ctx, stable, notes):
    """«Хиты падают до 0» (массивный урон) без подсчёта урона: герой без сознания, спасброски от смерти с нуля —
    или сразу стабилен. Временные хиты не трогаются. В облике («Дикий облик», «Превращение») до 0 падают хиты формы:
    облик спадает, хиты героя прежние. «Защита от смерти» оставляет 1 хит."""
    if ctx.dead:
        notes.append(f"{ctx.name}: погиб — хиты не меняются.")
        return
    form = st.get("form")
    if form:
        st["form"] = None
        st["form_end"] = int(time.time())          # сцена «Облик спал» (app.save_char_state)
        notes.append(f"{ctx.name}: хиты формы «{form.get('name')}» падают до 0 — облик спал, хиты героя прежние.")
        return
    cur = tracker.current_hp(st, ctx)
    if not ctx.is_pc:                   # враг или НПС: спасбросков от смерти нет; «стабилизирован» — без сознания, но жив
        if cur == 0 and not stable:
            notes.append(f"{ctx.name}: уже на 0 хитов.")
            return
        if cur and tracker.death_ward(st, ctx, notes):
            st["hp"] = 1
            return
        st["hp"] = 0
        if stable:
            tracker._add_condition(st, "unconscious")
        notes.append(f"{ctx.name}: хиты падают до 0" + (" — без сознания, но жив." if stable else "."))
        tracker._end_conc(st, ctx, "хиты упали до 0", notes)
        return
    if cur == 0:
        if stable and st["death"]["s"] < 3:
            st["death"] = {"s": 3, "f": 0}
            notes.append(f"{ctx.name}: уже на 0 хитов — теперь стабилизирован, спасброски от смерти не нужны.")
        else:
            notes.append(f"{ctx.name}: уже на 0 хитов.")
        return
    if tracker.death_ward(st, ctx, notes):
        st["hp"] = 1
        return
    st["hp"] = 0
    tracker._add_condition(st, "unconscious")
    st["death"] = {"s": 3 if stable else 0, "f": 0}
    notes.append(f"{ctx.name}: хиты падают до 0. " + ("Без сознания, но стабилизирован: спасброски от смерти не нужны, "
                                                      "через 1к4 часа придёт в себя с 1 хитом." if stable else
                                                      "Без сознания, начинаются спасброски от смерти."))
    tracker._end_conc(st, ctx, "хиты упали до 0", notes)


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


def mins_text(mins):
    """Срок безумия для лога: «7 мин.», «40 ч»."""
    return f"{mins} мин." if mins < 60 else f"{mins // 60} ч" + (f" {mins % 60} мин." if mins % 60 else "")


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
                "rows": clean_rows(json.loads(r["rows"] or "[]"), die), "builtin": False, "src": r["src"], "chase": bool(r["chase"]),
                "dur": (BUILT.get(r["src"]) or {}).get("dur")}         # копия таблицы безумия — со сроком, как у встроенной

    def table(tkey):
        if tkey.isdigit():
            return own_dict(own(int(tkey)))
        t = BUILT.get(tkey)
        if t is None:
            abort(404)
        return t

    a.rtable = table

    def all_tables():
        out = list(BUILT.values()) + [own_dict(r) for r in get_db().execute("SELECT * FROM random_tables ORDER BY cat, name COLLATE NOCASE")]
        cats = list(RD.CATS) + sorted({t["cat"] for t in out if t["cat"] and t["cat"] not in RD.CATS})
        return [(c, [t for t in out if (t["cat"] or "Свои") == c]) for c in cats + ["Свои"] if any((t["cat"] or "Свои") == c for t in out)]

    def payload(cid, t):
        """Таблица для окна броска (static/rtables.js): строки с подписями и всё, что нужно действиям."""
        rows = [dict(r, label=label(r["lo"], r["hi"], t["die"]), act_text=act_text(r["act"]),
                     act_dmg=[_dmg_text(p) for p in (r["act"] or {}).get("dmg") or []]) for r in t["rows"]]
        return {"key": t["key"], "name": t["name"], "die": t["die"], "note": t["note"], "rows": rows, "builtin": t["builtin"], "dur": t.get("dur"),
                "url": url_for("rtable_view", cid=cid, tkey=t["key"]), "roll": url_for("rtable_roll", cid=cid, tkey=t["key"]),
                "apply": url_for("rtable_apply", cid=cid, tkey=t["key"])}

    def context(cid):
        """Кто есть в кампании: герои (вещи — только им), цели действий строк (герои, спутники, НПС в сцене, враги и НПС
        в бою), участники для формы действия, идёт ли бой."""
        c = a.get_campaign(cid)
        heroes = [{"id": ch["id"], "name": ch["name"]} for ch in a.load_characters("c.campaign_id = ?", (cid,))
                  if ch["status"] == "alive"]        # погибших, покинувших отряд и пропавших без вести — нет
        parts = [{"key": p["key"], "name": p["name"], "group": p["group"]} for p in a.action_participants(c)]
        targets = [{"key": f"pc:{h['id']}", "name": h["name"], "group": "Отряд"} for h in heroes] + \
                  [p for p in parts if not p["key"].startswith("pc:")]
        combat = bool(get_db().execute("SELECT 1 FROM combats WHERE campaign_id = ?", (cid,)).fetchone())
        return {"cid": cid, "heroes": heroes, "targets": targets, "parts": parts, "combat": combat,
                "conds": [{"id": x["id"], "name": x["name"]} for x in D.CONDITIONS], "crit": a.combat_rules_of(cid)["crit"],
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
        return render_template("rtable_view.html", c=c, t=t, data=data, ctx=context(cid), problems=check_rows(t["rows"], t["die"], t.get("chase")),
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

    def row_label(text):
        """Начало строки для заголовков: «Камнепад!», «Скользко», «Карманник в толпе»."""
        return _s(re.split(r"\s*[:—]\s*|(?<=[!.])\s", text)[0], 60)

    def dmg_rolled(f, act):
        """Что Мастер вписал на костях урона строки: ([{n, dt}], текст ошибки)."""
        parts = []
        for i, p in enumerate(act["dmg"]):
            n = _int(f.get(f"dmg_{i}"), dice_hint(p["dice"]), 0, 999)
            if n is None:
                return None, f"Впишите, что выпало на {p['dice']}."
            parts.append({"n": n, "dt": p["dt"]})
        return parts, ""

    def roll_act(cid, t, r, act, keys, snap):
        """Спасбросок, проверка, атака и пассивное Восприятие из строки: окна у игроков и расчёт сайта."""
        f, db, head = request.form, get_db(), f"🎲 {t['name']}"
        heroes = {f"pc:{ch['id']}": ch for ch in a.load_characters("c.campaign_id = ?", (cid,)) if ch["status"] == "alive"}
        if act["t"] == "passive":           # итог Ловкости рук карманника против пассивного Восприятия: заметил, если оно выше
            total = _int(f.get("total"), None, -10, 60)
            if total is None:
                return {"ok": False, "error": "Впишите итог его проверки."}, 400
            got = [(heroes[k]["name"], int(heroes[k]["calc"].get("passive") or 10)) for k in keys if k in heroes]
            if not got:
                return {"ok": False, "error": "Отметьте героев."}, 400
            seen = [f"{n} ({pp})" for n, pp in got if pp > total]
            missed = [f"{n} ({pp})" for n, pp in got if pp <= total]
            line = f"{row_label(r['text'])}, итог {total} против пассивного Восприятия: " + \
                ("заметили — " + ", ".join(seen) if seen else "никто не заметил") + ("; не заметили — " + ", ".join(missed) if seen and missed else "")
            a.log_event(cid, [head, line], kind="scene", gm_only=True)
            db.commit()
            return {"ok": True, "done": line}
        if act["t"] == "check":             # «Мастер просит бросок» у игроков: лучший из вариантов для героя, Сл им не видна
            asked, alone = [], []
            for k in keys:
                ch = heroes.get(k)
                if not ch:
                    continue
                cand = [("skill", sk) if sk else ("ability", ab) for ab, sk in act["opts"]]
                best = max(cand, key=lambda kr: (a.roll_spec(ch["calc"], *kr) or ("", -99))[1])
                lab = CH.ask_roll(a, cid, ch, *best, act["dc"], f"{t['name']}: {r['text']}", {"table": t["key"]})
                (asked.append(f"{ch['name']} — {lab}") if lab else alone.append(ch["name"]))
            if not asked and not alone:
                return {"ok": False, "error": "Отметьте героев."}, 400
            lines = [head, f"{row_label(r['text'])}: просим бросок (Сл {act['dc']}) — " + (", ".join(asked) or "некому")]
            if alone:
                lines.append("Без игрока — бросает Мастер: " + ", ".join(alone))
            a.log_event(cid, lines, kind="scene", gm_only=True)
            db.commit()
            return {"ok": True, "done": " ".join(lines[1:]) + ". Ответы придут в лог.", "url": url_for("gm_rolls", cid=cid),
                    "url_text": "Просьбы о бросках"}
        parts, err = dmg_rolled(f, act)
        if err:
            return {"ok": False, "error": err}, 400
        targets = [k for k in keys if a.combat_creature(k, cid)]
        if act["t"] == "save":              # групповой спасбросок: окна у игроков, «Применить» — у Мастера на «Отряде»
            if not targets:
                return {"ok": False, "error": "Отметьте, кому."}, 400
            dtype = ", ".join(CR.DTYPE_RU[p["dt"]] for p in act["dmg"] if p["dt"])
            gid, text = a.group_save_create(cid, "", t["name"], row_label(r["text"]), act["ab"], act["dc"], act["half"], parts, dtype,
                                            act["cond"], targets, False,
                                            cond_opt=(act["rounds"], None, None) if act["cond"] and act["rounds"] else None, exh=act["exh"])
            a.log_event(cid, [head, f"{row_label(r['text'])}: {text}"], kind="combat", gm_only=True)
            db.commit()
            return {"ok": True, "done": f"Открыт {text}. Игроки бросают в своих окнах; врагам впишите к20 сами, затем «Применить».",
                    "url": url_for("party", cid=cid) + f"#gs-{gid}", "url_text": "К спасброску на «Отряде»"}
        # атака по одной цели: к20 + бонус против КД, урон — с её сопротивлениями
        if len(targets) != 1:
            return {"ok": False, "error": "Отметьте одну цель."}, 400
        d20 = _int(f.get("d20"), None, 1, 20)
        if d20 is None:
            return {"ok": False, "error": "Впишите, что выпало на к20."}, 400
        key, c = targets[0], a.combat_creature(targets[0], cid)
        if c["ac"] is None and d20 not in (1, 20):
            return {"ok": False, "error": "У цели не указан КД."}, 400
        if key.startswith("en:"):
            snap.combat(cid)
        st, ctx, save, is_gm, who, t_cb = a.subject_by_key(key, cid, snap)
        total, crit = d20 + act["bonus"], d20 == 20
        hit = crit or (d20 != 1 and total >= c["ac"])
        line = f"{row_label(r['text'])}: атака по {who} — {d20} {act['bonus']:+d} = {total}" + \
            (f" против КД {c['ac']}" if c["ac"] is not None else "") + " — " + ("критическое попадание" if crit else "попадание" if hit else "промах")
        notes = []
        if crit:             # правило крита кампании: «максимум + бросок» и «удвоить итог» считает сайт
            mode = a.combat_rules_of(cid)["crit"]
            parts = [dict(p, n=CR.crit_total(p["n"], mode, CR.crit_max(act["dmg"][i]["dice"]))) for i, p in enumerate(parts)]
        if hit:
            d = a.target_damage(cid, key, [dict(p, dts=[p["dt"]], ru="") for p in parts], False)
            amount = d["total"] if d else sum(p["n"] for p in parts)
            line += f", урон {amount}" + (f" ({d['text']})" if d and d["changed"] else "")
            if amount:
                types = [p["dt"] for p in parts if p["dt"]]
                if types:
                    tracker.mark_hit(st, "e", types[0], "+".join(types[:2]), crit, (d or {}).get("mod", ""))
                tracker.apply(st, ctx, a._OpForm(op="damage", n=amount), notes)
            save()
            cb = db.execute("SELECT * FROM combats WHERE campaign_id = ?", (cid,)).fetchone()
            if amount and t_cb and cb is not None and a.check_defeat(db, cb, t_cb, st, ctx, amount):
                notes.append(f"{who} повержен")
        a.log_event(cid, [head, line] + notes, kind="action", gm_only=is_gm, undo=snap.dump() if hit else None)
        db.commit()
        return {"ok": True, "done": " ".join([line] + notes)}

    @app.route("/campaign/<int:cid>/tables/<tkey>/apply", methods=["POST"])
    @a.admin_required
    def rtable_apply(cid, tkey):
        """Действие строки, которое сайт делает сам: в добычу; состояние, эффект или хиты до 0 — героям, спутникам, НПС
        в сцене, врагам и НПС в бою (о врагах и НПС строки лога видит только Мастер)."""
        a.get_campaign(cid)
        t, f, db = table(tkey), request.form, get_db()
        r = row_for(t["rows"], _int(f.get("roll"), 0) or 0)
        act = r["act"] if r else None
        if not act or act["t"] not in ("loot", "cond", "mark", "save", "check", "attack", "passive", "item") + ZERO:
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
        if act["t"] == "item":          # безделушка: вещь с описанием — текстом строки — герою в инвентарь или в общую добычу
            row = a.loot_rows_from_form(MultiDict([("row", "0"), ("r0_name", act["name"]), ("r0_notes", r["text"])]))[0]
            name, kind, qty, weight, data = row
            if f.get("to") == "loot":
                lid = db.execute("INSERT INTO loot (campaign_id, name, kind, qty, weight, data, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                                 (cid, name, kind, max(1, qty), weight, json.dumps(data, ensure_ascii=False), now())).lastrowid
                snap._add(f"row:loot:{lid}", None)
                what = f"«{name}»"
                a.log_event(cid, f"🎲 {t['name']}: в общую добычу — {what}", kind="item", undo=snap.dump())
                if not a.loot_cards_scene(cid, [row], what, {}, f):
                    a.fx_event(cid, "loot", sub=what, **a.loot_card_one([row], {}))
                db.commit()
                return {"ok": True, "done": "В добыче: " + what}
            key = f.get("who") or ""
            ch = next((x for x in a.load_characters("c.campaign_id = ?", (cid,))
                       if x["status"] == "alive" and key == f"pc:{x['id']}"), None)
            if ch is None:
                return {"ok": False, "error": "Отметьте героя."}, 400
            snap.char(ch["id"])
            sort = (db.execute("SELECT MAX(sort) FROM items WHERE owner_kind = 'pc' AND owner_id = ?", (ch["id"],)).fetchone()[0] or 0) + 1
            iid = db.execute("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at)"
                             " VALUES ('pc', ?, ?, ?, ?, ?, ?, ?, ?)",
                             (ch["id"], name, kind, max(1, qty), weight, json.dumps(data, ensure_ascii=False), sort, now())).lastrowid
            snap._add(f"item:{iid}", None)
            a.log_event(cid, f"🎲 {t['name']}: {ch['name']} получает «{name}»", kind="item", undo=snap.dump())
            a.notify_owner(ch, f"выдано: «{name}»" + packs.hint([name]), url_for("character_view", cid=ch["id"]) + "#inventory")
            db.commit()
            return {"ok": True, "done": f"{ch['name']} получает «{name}»"}
        # кому: «who» — ключи участников (pc:ID, npc:ID, en:ID); «hero» — id героев (прежняя форма)
        keys = list(dict.fromkeys([f"pc:{x}" for x in f.getlist("hero") if x.isdigit()] +
                                  [k for k in f.getlist("who") if re.fullmatch(r"(pc|npc|en):\d+", k)]))
        if act["t"] in ("save", "check", "attack", "passive"):
            return roll_act(cid, t, r, act, keys, snap)
        if any(k.startswith("en:") for k in keys):
            snap.combat(cid)
        cb = db.execute("SELECT * FROM combats WHERE campaign_id = ?", (cid,)).fetchone()
        pub, gm, names = [], [], []
        rounds = _int(f.get("rounds"), act.get("rounds"), 1, 999) if act["t"] == "cond" else None
        cond = act.get("cond")
        if act["t"] == "cond" and f.get("cond") in act.get("alt", []):          # Мастер выбрал другое состояние строки
            cond = f["cond"]
        text = (act.get("mark") if act["t"] == "cond" else act.get("text")) or r["text"]
        if cond:
            text = text.replace("{cond}", D.CONDITIONS_BY_ID[cond]["name"].lower())
        kw = {k: act[k] for k in ("rf", "spd", "sp", "note", "rounds", "nr") if act["t"] == "mark" and act.get(k)}
        if act.get("sp"):
            kw["sp"] = act["sp"]
        dur, mins = t.get("dur"), None
        if dur and (act["t"] == "mark" or act.get("mark")):        # безумие: срок — выпавшее на 1к10, снимут часы мира
            v = _int(f.get("dur"), None, 1, 100)
            if v is None:
                return {"ok": False, "error": f"Впишите, сколько выпало на {dur['dice']}: это срок безумия."}, 400
            mins = v * dur["min"]
            wt = db.execute("SELECT world_time FROM campaigns WHERE id = ?", (cid,)).fetchone()["world_time"]
            kw.update(mins=mins, **({"ends": wt + mins} if wt is not None else {}))
            if act["t"] == "cond" and mins * 10 <= 999 and not f.get("rounds"):
                rounds = mins * 10              # в бою — столько раундов, вне боя состояние уйдёт вместе с меткой
        if act["t"] == "cond" and act.get("mark"):
            kw["cnd"] = cond                    # состояние безумия держится, пока есть метка
        kin = (t["key"] if t["builtin"] else t.get("src")) or ""
        if kin.startswith("madness-"):          # безумие героя: карточка у игрока и «Не в себе» (turntables/madness.py)
            names = [n for n in (a.mad["from_table"](cid, t, r, f, k[3:]) for k in keys if k.startswith("pc:")) if n]
            keys = [k for k in keys if not k.startswith("pc:")]
            if names and not keys:
                db.commit()
                return {"ok": True, "done": "; ".join(f"{n}: " + ("новая слабость" if kin == "madness-forever" else "не в себе") for n in names) + ". Карточка у игрока."}
        for key in keys:
            subj = a.subject_by_key(key, cid, snap)
            if not subj:
                continue
            st, ctx, save, is_gm, who, t_cb = subj
            lines, notes = gm if is_gm else pub, []             # о врагах и НПС — только Мастеру
            names.append(who)
            if act["t"] in ZERO:
                drop_to_zero(st, ctx, act["t"] == "hp0-stable", notes)
                lines += notes
            if act["t"] == "cond":
                keep = [(x["key"], x["rounds"]) for x in st["conditions"] if x["key"] != cond]
                tracker.set_effects(st, ctx, keep + [(cond, rounds)], None, notes)
                lines += notes or [f"{who}: {D.CONDITIONS_BY_ID[cond]['name'].lower()}."]
            if act["t"] == "mark" or act.get("mark"):     # у безумия — ещё и метка с текстом строки
                second_eye = kw.get("sp") == "inj-eye" and any(m.get("sp") == "inj-eye" for m in st.get("marks") or [])
                M.add(st, "other", _s(text, 160), src=f"table:{t['key']}", same=False, **kw)
                lines.append(f"{who}: {_s(text, 160)}" + (f" ({mins_text(mins)})" if mins else ""))
                if second_eye:              # «Без второго глаза — ослеплён»
                    lines.append(f"{who}: нет и второго глаза — ослеплён.")
                    tracker.add_condition(st, ctx, "blinded", None, None, [])
            save()                  # герою: владельцу придёт «Мастер изменил…» — от строки лога с отменой
            if act["t"] in ZERO and t_cb and cb is not None and \
                    a.check_defeat(db, cb, t_cb, st, ctx, None, {"k": "ko", "s": "", "t": "", "c": False} if act["t"] == "hp0-stable" else None):
                lines.append(f"{who} " + ("оглушён" if act["t"] == "hp0-stable" else "повержен"))
        if not names:
            return {"ok": False, "error": "Отметьте, кому."}, 400
        if pub:
            a.log_event(cid, [f"🎲 {t['name']}"] + pub, kind="action", undo=snap.dump())
        if gm:
            a.log_event(cid, [f"🎲 {t['name']}"] + gm, kind="action", gm_only=True, undo=None if pub else snap.dump())
        db.commit()
        if act["t"] in ZERO:            # что именно вышло: «уже на 0», «облик спал», «Защита от смерти»…
            return {"ok": True, "done": " ".join(pub + gm)}
        return {"ok": True, "done": "Готово: " + ", ".join(names)}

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
        t = own_dict(own(tid)) if tid else {"key": "", "name": "", "die": 20, "cat": "", "note": "", "rows": [], "builtin": False, "src": "",
                                                "chase": request.args.get("chase") == "1"}
        if not tid and t["chase"]:
            t["cat"] = "Погоня"
        if request.method == "POST":
            f = request.form
            die = _int(f.get("die"), 20)
            die = die if die in DICE else 20
            name = _s(f.get("name"), 120)
            rows, chase = rows_from_form(f, die), f.get("chase") == "1"
            if not name:
                flash("Назовите таблицу.", "error")
            elif not rows:
                flash("Добавьте хотя бы одну строку с номером и текстом.", "error")
            else:
                vals = (name, die, _s(f.get("cat"), 40), f.get("note", "").strip()[:1000], json.dumps(rows, ensure_ascii=False), int(chase), now())
                if tid:
                    db.execute("UPDATE random_tables SET name = ?, die = ?, cat = ?, note = ?, rows = ?, chase = ?, updated_at = ? WHERE id = ?", vals + (tid,))
                else:
                    tid = db.execute("INSERT INTO random_tables (name, die, cat, note, rows, chase, updated_at, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                                     vals + (now(),)).lastrowid
                db.commit()
                for p in check_rows(rows, die, chase):
                    flash(p, "info")
                flash(f"Таблица «{name}» сохранена.", "ok")
                return redirect(url_for("rtable_view", cid=cid, tkey=str(tid)))
            t = dict(t, name=name or t["name"], die=die, cat=_s(f.get("cat"), 40), note=f.get("note", ""), rows=rows, chase=chase)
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
        chase = t["key"] in CHASE_SRC or bool(t.get("chase"))
        tid = get_db().execute("INSERT INTO random_tables (name, die, cat, note, rows, src, chase, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                               (t["name"] + " (своя)", t["die"], t["cat"], t["note"], json.dumps(t["rows"], ensure_ascii=False),
                                t["key"] if t["builtin"] else t.get("src", ""), int(chase), now(), now())).lastrowid
        get_db().commit()
        flash("Копия готова. Поправьте её как нужно." + (" Она уже есть в выборе местности для погони." if chase else ""), "ok")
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
