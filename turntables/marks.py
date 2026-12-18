"""Метки на существе: правило со сроком, которое видно в бою и учитывается в окнах бросков.

«Уклоняется — до начала его хода», «Помощь: преимущество на первую атаку по орку — от Торина», «к8 Вдохновения от Лиры»,
«Благословение (+к4) — пока Лира концентрируется», «Безрассудная атака — атаки по нему с преимуществом до его хода».

Метка живёт в состоянии трекера (st["marks"]) и снимается сама:
- until — в начале или конце чьего-то хода (как у состояний);
- rounds — по раундам боя;
- conc — вместе с концентрацией заклинателя (проверяет вызывающий: у него есть состояния других существ);
- ends — по часам мира (минуты календаря кампании);
- uses — после использования (чужой кубик, Помощь на первую атаку).
"""
import secrets

KINDS = {
    "dodge": "Уклонение", "reckless": "Безрассудная атака", "help": "Помощь", "ready": "Подготовка", "dash": "Рывок",
    "disengage": "Отход", "hide": "Прячется", "search": "Поиск", "die": "Кубик", "resist": "Сопротивление",
    "rage": "Ярость", "other": "Эффект", "mount": "Верхом", "spell": "Заклинание",
}
SCOPES = ("any", "atk", "save", "check", "atk-save")
MAX = 40


def _int(v, lo=-9999, hi=10**12):
    try:
        return max(lo, min(hi, int(v)))
    except (TypeError, ValueError):
        return None


def _s(v, n=120):
    return " ".join(str(v or "").split())[:n]


def clean(raw):
    out = []
    for m in (raw if isinstance(raw, list) else [])[:MAX]:
        if not isinstance(m, dict) or m.get("k") not in KINDS:
            continue
        x = {"id": _s(m.get("id"), 12) or secrets.token_hex(3), "k": m["k"], "t": _s(m.get("t"), 160)}
        for key, n in (("src", 40), ("src_name", 60), ("vs", 40), ("vs_name", 60), ("die", 8), ("dt", 40), ("note", 200), ("spell", 80),
                       ("sp", 40), ("ci", 80), ("cs", 160)):
            if m.get(key):
                x[key] = _s(m[key], n)
        if m.get("scope") in SCOPES:
            x["scope"] = m["scope"]
        for key in ("rounds", "ends", "uses", "add", "mins", "nm", "imm", "neg"):
            v = _int(m.get(key))
            if v is not None:
                x[key] = v
        u = m.get("until")
        if isinstance(u, dict) and u.get("when") in ("start", "end") and isinstance(u.get("who"), str):
            x["until"] = {"who": u["who"][:40], "when": u["when"], "skip": _int(u.get("skip"), 0, 1) or 0}
        c = m.get("conc")
        if isinstance(c, dict) and c.get("src") and c.get("spell"):
            x["conc"] = {"src": _s(c["src"], 40), "spell": _s(c["spell"], 80)}
        out.append(x)
    return out


def add(st, kind, text, **kw):
    """Добавить метку. same=True — заменить метку того же вида от того же источника (Уклонение не копится)."""
    same = kw.pop("same", True)
    m = dict(kw, k=kind, t=text, id=secrets.token_hex(3))
    marks = st.setdefault("marks", [])
    if same:
        marks[:] = [x for x in marks if not (x["k"] == kind and x.get("src") == m.get("src") and x.get("vs") == m.get("vs")
                                              and x.get("die") == m.get("die"))]
    marks.append(m)
    st["marks"] = clean(marks)
    return st["marks"][-1]


def remove(st, mid):
    before = len(st.get("marks") or [])
    st["marks"] = [m for m in st.get("marks") or [] if m["id"] != mid]
    return len(st["marks"]) < before


def find(st, mid):
    return next((m for m in st.get("marks") or [] if m["id"] == mid), None)


def of_kind(st, *kinds):
    return [m for m in st.get("marks") or [] if m["k"] in kinds]


def use(st, mid):
    """Использовать метку: с uses — уменьшить, на нуле снять; без uses — оставить (Благословение действует, пока идёт)."""
    m = find(st, mid)
    if m is None:
        return None
    if m.get("uses") is not None:
        m["uses"] -= 1
        if m["uses"] <= 0:
            remove(st, mid)
    return m


def turn_event(st, who, when):
    """Начало или конец чьего-то хода: снять метки «до начала/конца хода»; вернуть снятые."""
    keep, gone = [], []
    for m in st.get("marks") or []:
        u = m.get("until")
        if u and u["who"] == who and u["when"] == when:
            if u.get("skip"):
                u["skip"] -= 1
            else:
                gone.append(m)
                continue
        keep.append(m)
    st["marks"] = keep
    return gone


def tick_round(st):
    keep, gone = [], []
    for m in st.get("marks") or []:
        if m.get("rounds") is not None:
            m["rounds"] -= 1
            if m["rounds"] <= 0:
                gone.append(m)
                continue
        keep.append(m)
    st["marks"] = keep
    return gone


def tick_time(st, world_minutes):
    """Часы мира дошли до world_minutes: снять метки с истёкшим сроком."""
    keep, gone = [], []
    for m in st.get("marks") or []:
        if m.get("ends") is not None and world_minutes is not None and world_minutes >= m["ends"]:
            gone.append(m)
        else:
            keep.append(m)
    st["marks"] = keep
    return gone


def prune_conc(st, conc_of):
    """Снять метки, чья концентрация кончилась. conc_of(ключ существа) → название заклинания, на котором оно
    концентрируется, или None."""
    keep, gone = [], []
    for m in st.get("marks") or []:
        c = m.get("conc")
        if c and (conc_of(c["src"]) or "").lower() != c["spell"].lower():
            gone.append(m)
        else:
            keep.append(m)
    st["marks"] = keep
    return gone


def end_rest(st, minutes=0):
    """Отдых: снять метки боя и кубики (вдохновение барда держится 10 минут — отдых его тоже заканчивает).
    Долгие заклинания («Подмога», «Защита от смерти», «Пир героев»…) хранят остаток в минутах (mins): отдых
    в minutes минут его уменьшает, и метка снимается, только когда срок вышел."""
    keep = []
    for m in st.get("marks") or []:
        if m["k"] == "mount":
            keep.append(m)
        elif m.get("mins") and m["mins"] > minutes:
            m["mins"] -= minutes
            keep.append(m)
    st["marks"] = keep


def label(m):
    """Строка для бейджа и подсказок хода."""
    t = m.get("t") or KINDS.get(m["k"], "")
    tail = ""
    if m.get("rounds"):
        tail = f" · ещё {m['rounds']} р."
    elif m.get("until"):
        tail = " · до " + ("начала" if m["until"]["when"] == "start" else "конца") + " хода"
    elif m.get("conc"):
        tail = " · пока держится концентрация"
    return t + tail
