"""Метки на существе: правило со сроком, которое видно в бою и учитывается в окнах бросков.

«Уклоняется — до начала его хода», «Помощь: преимущество на первую атаку по орку — от Торина», «к8 Вдохновения, Лира»,
«Благословение (+к4) — пока Лира концентрируется», «Безрассудная атака — атаки по нему с преимуществом до его хода».

Метка живёт в состоянии трекера (st["marks"]) и снимается сама:
- until — в начале или конце чьего-то хода (как у состояний);
- rounds — по раундам боя;
- conc — вместе с концентрацией заклинателя (проверяет вызывающий: у него есть состояния других существ);
- ends — по часам мира (минуты календаря кампании);
- uses — после использования (чужой кубик, Помощь на первую атаку);
- on — вместе с состоянием: отравление прошло — и «2к4 в начале хода» от цепа тоже (tidy).

end — «hurt»: снимается, как только существо получит урон (свои облики Мастера, turntables/subclass_mech.py).
dot — урон в начале хода самого существа: «2к4 necrotic», в конце — «2к6 necrotic end» (turntables/item_powers.py).

Метки из таблиц случайностей (src «table:…»: травмы, безумие) отдых не снимает; у безумия срок — mins и ends.
Их правила: rf — помехи и преимущества бросков («dis:sk:perception dis:atk:ranged», «dis:ab:*», «adv:sk:intimidation»,
«dis:sv:str,dex»), spd — скорость («half» или «-5»), cnd — состояние, которое уходит вместе с меткой, nr — реакций нет.
У длительных травм (turntables/injuries.py) ещё frm — откуда рана, days — дней покоя, med — успехов Медицины, pr — протез.
У «Недугов» (turntables/afflictions.py, src «aff:N»): t — что видят все, me — что видят хозяин и Мастер, eye — «own»: чип только
у них, «none»: чипа нет, nt — срок не показываем (1 — чужим, 2 — и хозяину), pl — число к броску («atk:-1 sk:perception:-1»),
go — скорости (turntables/speeds.py: «fly:60h», «climb:w», «walk:+10»),
mhp — поправка к максимуму хитов, hdh — кости хитов лечат вполовину, nohp — долгий отдых без хитов, noexh — он не снимает истощение.
"""
import secrets

from turntables.speeds import clean_go

KINDS = {
    "dodge": "Уклонение", "reckless": "Безрассудная атака", "help": "Помощь", "ready": "Подготовка", "fired": "Сработало", "dash": "Рывок",
    "disengage": "Отход", "hide": "Прячется", "search": "Поиск", "die": "Кубик", "resist": "Сопротивление",
    "rage": "Ярость", "other": "Эффект", "mount": "Верхом", "spell": "Заклинание",
    "marked": "Помечен", "portent": "Знамение",                     # число прорицателя вместо следующего к20 (turntables/portents.py)
    "pass": "Путь сквозь врага", "cling": "Держится на враге",      # манёвры Руководства Мастера (turntables/stunts.py)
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
        for key, n in (("src", 40), ("src_name", 60), ("vs", 40), ("vs_name", 60), ("die", 8), ("dt", 120), ("note", 200), ("spell", 80), ("sid", 60),
                       ("sp", 40), ("ci", 80), ("cs", 160), ("rf", 160), ("spd", 8), ("cnd", 20), ("frm", 160), ("me", 160), ("eye", 4), ("pl", 80), ("on", 20), ("dot", 24), ("end", 8), ("sv", 16)):
            if m.get(key):
                x[key] = _s(m[key], n)
        if clean_go(m.get("go")):
            x["go"] = clean_go(m["go"])
        if m.get("scope") in SCOPES:
            x["scope"] = m["scope"]
        for key in ("rounds", "ends", "uses", "add", "mins", "nm", "imm", "neg", "nr", "days", "med", "pr", "nt", "vul", "wins", "fails", "lv", "mhp", "hdh", "nohp", "noexh", "tire", "tl", "long"):          # long — до долгого отдыха, короткий её не снимает; tire — истощение, когда кончится; tl — с ней пропадут временные хиты
            v = _int(m.get(key))
            if v is not None:
                x[key] = v
        u = m.get("until")
        if isinstance(u, dict) and u.get("when") in ("start", "end") and isinstance(u.get("who"), str):
            x["until"] = {"who": u["who"][:40], "when": u["when"], "skip": _int(u.get("skip"), 0, 1) or 0}
        c = m.get("conc")
        if isinstance(c, dict) and c.get("src") and c.get("spell"):
            x["conc"] = {"src": _s(c["src"], 40), "spell": _s(c["spell"], 80)}
        mote = m.get("mote")          # кость Вдохновения с «Частицей потенциала»: Сл и ХАР барда (turntables/roll_extras.py)
        if isinstance(mote, dict):
            x["mote"] = {"dc": _int(mote.get("dc"), 1, 40) or 10, "cha": _int(mote.get("cha"), -5, 15) or 0}
        out.append(x)
    return out


def tidy(st):
    """Снять метки, чьё состояние (on) уже прошло. Зовёт tracker.normalize."""
    if any(m.get("on") for m in st["marks"]):
        have = {c["key"] for c in st["conditions"]}
        st["marks"] = [m for m in st["marks"] if not m.get("on") or m["on"] in have]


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


def shadow(marks, m):
    """Сопротивление облика («Аура водоворота», «Непобедимый покоритель») — вторая метка под тем же именем: показываем и снимаем
    её вместе с самим обликом."""
    return m["k"] == "resist" and bool(m.get("sp")) and any(
        x["k"] in ("other", "spell") and x.get("sp") == m["sp"] and x.get("src") == m.get("src") for x in marks or ())


def remove(st, mid):
    was = st.get("marks") or []
    before = len(was)
    gone = [m for m in was if m["id"] == mid]
    gone += [m for m in was if m["id"] != mid and shadow(gone, m)]
    ids = {m["id"] for m in gone}
    st["marks"] = [m for m in was if m["id"] not in ids]
    drop_linked(st, gone)           # безумие: снята метка — снято и его состояние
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
    drop_linked(st, gone)
    return gone


def tick_time(st, world_minutes):
    """Часы мира дошли до world_minutes: снять метки с истёкшим сроком (и их состояния — безумие)."""
    keep, gone = [], []
    for m in st.get("marks") or []:
        if m.get("ends") is not None and world_minutes is not None and world_minutes >= m["ends"]:
            gone.append(m)
        else:
            keep.append(m)
    st["marks"] = keep
    drop_linked(st, gone)
    return gone


def drop_linked(st, gone):
    """Ушла метка с cnd — уходит и её состояние, если другая метка его не держит."""
    held = {m.get("cnd") for m in st.get("marks") or []}
    for m in gone:
        if m.get("cnd") and m["cnd"] not in held:
            st["conditions"] = [c for c in st.get("conditions") or [] if c.get("key") != m["cnd"]]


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
    keep, gone = [], []
    for m in st.get("marks") or []:
        if m["k"] == "mount" or m.get("long") and minutes < 240:
            keep.append(m)
        elif m.get("mins") and m["mins"] > minutes:
            m["mins"] -= minutes
            keep.append(m)
        elif from_table(m) and not m.get("mins") and not m.get("rounds") and not m.get("until"):
            keep.append(m)          # травма или безумие без срока — до лечения, снимает Мастер
        else:
            gone.append(m)
    st["marks"] = keep
    drop_linked(st, gone)


def from_table(m):
    """Метка держится, пока не вылечат: травмы и безумие из таблиц, болезни (aff:) и яды (psn:)."""
    return (m.get("src") or "").startswith(("table:", "aff:", "psn:"))


def _why(m):
    """«Травма: нет глаза» — начало текста метки для причины помехи."""
    return (m.get("t") or KINDS.get(m["k"], "")).split(" — ")[0]


def _flags(m):
    for tok in (m.get("rf") or "").split():
        side, _, rest = tok.partition(":")
        kind, _, lst = rest.partition(":")
        if side in ("adv", "dis") and kind:
            yield side, kind, set(lst.split(",")) if lst else {"*"}


def roll_flags(marks, key, ability=None):
    """Помехи и преимущества меток для проверки: key — «ab:dex», «init», «sv:str», «sk:perception»
    (ability — характеристика навыка: проверка навыка — это и проверка характеристики). → ([▲ причины], [▼ причины])."""
    kind, _, what = key.partition(":")
    if key == "init":
        kind, what = "ab", "dex"
    out = {"adv": [], "dis": []}
    for m in marks or ():
        for side, k, vals in _flags(m):
            hit = k == kind and ("*" in vals or what in vals) or kind == "sk" and k == "ab" and ("*" in vals or ability in vals)
            if hit and _why(m) not in out[side]:
                out[side].append(_why(m))
    return out["adv"], out["dis"]


def attack_flags(marks, melee=True, ranged=False, ability=""):
    """Помехи и преимущества меток для атак: [(сторона, причина)]. «atk» — все атаки, «atk:ranged» / «atk:melee» — только такие,
    «atk:str» — атаки от этой характеристики («Заражение»)."""
    out = []
    for m in marks or ():
        for side, k, vals in _flags(m):
            if k == "atk" and ("*" in vals or ranged and "ranged" in vals or melee and not ranged and "melee" in vals or ability and ability in vals):
                if (side, _why(m)) not in out:
                    out.append((side, _why(m)))
    return out


def plain_mods(marks, kind, what="", ability=None):
    """Числа меток к броску: [(причина, число)]. kind — «atk» или вид проверки («sk», «ab», «sv»), what — её id."""
    out = []
    for m in marks or ():
        for tok in (m.get("pl") or "").split():
            k, _, rest = tok.partition(":")
            ref, _, num = rest.rpartition(":")
            hit = k == kind and ref in ("", "*", what) or kind == "sk" and k == "ab" and ref in ("*", ability)
            if hit and num.lstrip("+-").isdigit() and int(num):
                out.append((_why(m), int(num)))
    return out


def no_reaction(marks):
    """Почему реакций сейчас нет («Массивный урон») — или ''."""
    m = next((m for m in marks or () if m.get("nr")), None)
    return _why(m) if m else ""


def speed_mods(marks):
    """Скорость из меток: [(«half» или число футов, причина)] — «нет ноги» вдвое, «хромота» −5."""
    out = []
    for m in marks or ():
        v = "" if m.get("pr") else m.get("spd") or ""           # с протезом нога не замедляет
        if v == "half":
            out.append(("half", _why(m)))
        elif v.lstrip("+-").isdigit():
            out.append((int(v), _why(m)))
    return out


def apply_speed(base, marks, lines=None):
    """Скорость с поправками меток: сначала футы, потом «вдвое». lines — разбор для подсказки хода."""
    for v, why in speed_mods(marks):
        if v != "half":
            base = max(0, base + v)
            if lines is not None:
                lines.append(f"{why}: {v:+d} → {base}" if v > -900 else f"{why} → 0")         # −999 — «скорость 0»
    for v, why in speed_mods(marks):
        if v == "half":
            base //= 2
            if lines is not None:
                lines.append(f"{why}: половина → {base}")
    return base


def left_minutes(rounds=None, mins=None):
    """Сколько минут осталось: остаток в минутах или раунды (10 раундов — минута); None — срока нет."""
    out = [x for x in (mins if mins and mins > 0 else None, -(-rounds // 10) if rounds and rounds > 0 else None) if x]
    return min(out) if out else None


def left_text(rounds=None, mins=None):
    """Остаток срока коротко: «7 р.» в бою (до 10 раундов), дальше — «12 мин», «5 ч 20 мин», «2 дн. 3 ч»; '' — без срока."""
    if rounds and 0 < rounds <= 10 and not (mins and mins > 1):
        return f"{rounds} р."
    n = left_minutes(rounds, mins)
    if not n:
        return ""
    days, rest = divmod(n, 24 * 60)
    hours, minutes = divmod(rest, 60)
    if days:
        return f"{days} дн." + (f" {hours} ч" if hours else "")
    if hours:
        return f"{hours} ч" + (f" {minutes} мин" if minutes else "")
    return f"{minutes} мин"


def pass_time(st, minutes):
    """Вне боя прошло minutes минут (часы мира, отдых): метки со сроком короче, истёкшие снимаются → [снятые].
    «До начала/конца хода» длится не дольше раунда — кончается от любой минуты. Метки без срока, «Верхом»,
    травмы и безумие без срока остаются; метки концентрации живут вместе с ней (prune_conc)."""
    rounds = minutes * 10
    keep, gone = [], []
    for m in st.get("marks") or []:
        done = bool(m.get("until"))
        if m.get("rounds") is not None:
            m["rounds"] -= rounds
            done = done or m["rounds"] <= 0
        if m.get("mins"):
            m["mins"] -= minutes
            done = done or m["mins"] <= 0
        (gone if done else keep).append(m)
    st["marks"] = keep
    drop_linked(st, gone)
    return gone


CHIPS = {"shock-daze": ("Нет реакций, ▼ атаки и проверки", "u-blocked"), "shock-noreact": ("Нет реакций", "u-blocked"),
         "inj-eye": ("Нет глаза", "u-skull"), "inj-arm": ("Нет руки", "u-skull"), "inj-leg": ("Нет ноги", "u-skull"), "inj-limp": ("Хромота", "u-skull"),
         "inj-internal": ("Внутренняя травма", "u-skull"), "inj-ribs": ("Сломаны рёбра", "u-skull"), "inj-scar": ("Ужасный шрам", "u-skull"),
         "inj-fester": ("Гноящаяся рана", "u-skull"), "inj-pain": ("Боль: нет реакций", "u-blocked")}


def seen(m, eye="other"):
    """Показывать ли чип метки: eye — кто смотрит: «gm», «own» (хозяин героя), «other»."""
    return m.get("eye") != "none" and (m.get("eye") != "own" or eye != "other")


AFF_ICONS = {"contagion": "u-ill", "contagion-try": "u-poison", "aff-ill": "u-ill", "aff-psn": "u-poison", "aff-mad": "u-mad", "aff-lyc": "u-moon"}


def view(m, eye="other"):
    """Метка для чипа: id, подпись целиком, вид; у последствий ран — ещё короткая подпись, значок и срок (их видно и на ТВ)."""
    out = {"id": m["id"], "label": label(m, eye), "k": m["k"]}
    if m["k"] == "fired":               # подготовленное заклинание сработало: ссылка в окно «Действие» (turntables/common_actions.py)
        out["sid"] = m.get("sid", "")
    short = CHIPS.get(m.get("sp"))
    if m["k"] == "marked":              # «Пометка» (turntables/marking.py): от кого и до конца чьего хода
        out.update(short=m.get("t", ""), icon="u-flag", tone="mark", by=m.get("src", ""),
                   left="до конца его след. хода" if (m.get("until") or {}).get("skip") else "до конца его хода",
                   label=f"{m.get('src_name', '')} бьёт вслед с преимуществом, если помеченный уйдёт из досягаемости без «Отхода». Реакция не тратится.")
    elif m["k"] in ("pass", "cling"):
        out.update(short=m.get("t", ""), icon="u-run" if m["k"] == "pass" else "u-climb", tone="mark", vs=m.get("vs", ""), left=tail_of(m).strip(" ()"),
                   label=(f"Один раз за этот ход можно пройти сквозь: {m.get('vs_name', '')}" if m["k"] == "pass" else
                          f"Держится на существе: {m.get('vs_name', '')}. Ездит с ним, атаки по нему с преимуществом"))
    elif short:
        out.update(short=short[0], icon=short[1], tone="bad", left=tail_of(m).strip(" ()"))
        if m["sp"].startswith("inj-"):          # длительная травма: чип коротко, эффекты — в подсказке и в листе
            out["inj"] = True
    elif m.get("sp") in AFF_ICONS:           # «Недуги»: коротко то, что видят все; своё — в подсказке
        out.update(short=_why(m)[:28], icon=AFF_ICONS[m["sp"]], tone="bad", left=tail_of(m, eye).strip(" ()"), inj=True, aff=m["sp"].startswith("aff-"),
                   prv=bool(m.get("eye")))
    return out


def label(m, eye="other"):
    """Строка для бейджа и подсказок хода."""
    return (eye != "other" and m.get("me") or m.get("t") or KINDS.get(m["k"], "")) + tail_of(m, eye)


def tail_of(m, eye="other"):
    """Срок метки: « (ещё 7 р.)», « (до конца хода)» или ''."""
    tail = ""
    if m.get("nt") and eye != "gm" and (eye == "other" or m["nt"] > 1):
        return tail                     # срок безумия другим не видно, а долгого — и самому герою
    left = left_text(m.get("rounds"), m.get("mins"))
    if left:
        tail = f" (ещё {left})"
    elif m.get("until"):
        tail = " (до " + ("начала" if m["until"]["when"] == "start" else "конца") + " хода)"
    elif m.get("conc"):
        tail = " (пока держится концентрация)"
    return tail
