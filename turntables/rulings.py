"""«Не по правилам» — решает Мастер.

Сайт не запрещает молча и не пропускает молча. Игрок сохраняет лист, повышение уровня или подготовку заклинаний —
общая проверка листа (app.character_problems) ищет, какие нарушения правил появились этим сохранением. «Долги выбора»
(недобранное) сюда не входят: они и так видны в «Нужно выбрать». Если нарушение появилось, игрок сначала видит его сам
у кнопки сохранения: «Исправить» или «Отправить Мастеру». Отправленное становится вопросом в очереди Мастера:
  (а) изменение применено сразу, в листе метка «на рассмотрении»; отклонение откатывает изменённое;
  (б) изменение не применено, пока Мастер не примет.
У согласованного героя любая правка игрока ждёт Мастера, даже по правилам (turntables/hero_lock.py): тогда режим — всегда
(б). Мастер может это выключить в настройках кампании, «Согласованный герой»; тогда спрашивают только о нарушениях, а
режим выбирают отдельно для сессии и для времени между сессиями. Повышение уровня всегда применяется сразу: откатывать
его целиком из-за одного пункта нельзя, такой вопрос можно только вернуть на исправление.

Мастер видит счётчик «⚠ N» у своего имени (живой, через /live), одну панель «На решение» (/rulings) и один тост на
пачку вопросов (static/rulings.js; в бою — тишина, после боя — «Пока шёл бой: N вопросов»). «Принять» — хоумрул: пункт
больше не всплывает, в листе он в «Разрешено Мастером», отозвать можно там же или во вкладке «Все хоумрулы».
«Вернуть на исправление» — лист не трогаем, игрок правит сам. «Отклонить и откатить» — изменённое возвращается.
Решение пишется в лог (Мастеру и игроку), в историю листа и одним уведомлением игроку. Записанное в бою вопреки
предупреждению («Всё равно записать») тоже приходит сюда — как вопрос без отката (действие отменяется в логе).

Подключение: install(app_module) в конце app.py; SCHEMA и upgrade(db) вызывает init_db.
"""
import json
import re
import sys

from flask import abort, flash, g, redirect, render_template, request, url_for

from turntables import hero_lock

SCHEMA = """
CREATE TABLE IF NOT EXISTS rulings (             -- «Не по правилам» — вопросы Мастеру
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id  INTEGER REFERENCES campaigns(id) ON DELETE CASCADE,
    character_id INTEGER REFERENCES characters(id) ON DELETE CASCADE,
    user_id      INTEGER,                         -- кто отправил
    kind         TEXT NOT NULL DEFAULT 'sheet',   -- sheet, levelup, prepare, ask (из листа), action (запись в бою)
    mode         TEXT NOT NULL DEFAULT 'a',       -- a: уже в листе; b: ждёт решения; '' — откатывать нечего
    place        TEXT NOT NULL DEFAULT '',        -- где: «Лист героя», «Повышение до 5 уровня»…
    items        TEXT NOT NULL DEFAULT '[]',      -- [{text, sec}] — что не по правилам
    before       TEXT,                            -- лист до (JSON) — для отката
    after        TEXT,                            -- лист после (JSON) — для применения в режиме b
    name_before  TEXT,
    name_after   TEXT,
    status       TEXT NOT NULL DEFAULT 'pending', -- pending, accepted, returned, rejected, withdrawn
    comment      TEXT NOT NULL DEFAULT '',
    created_at   TEXT NOT NULL,
    decided_at   TEXT,
    decided_by   INTEGER
);
CREATE INDEX IF NOT EXISTS rulings_status ON rulings(status, campaign_id);
CREATE TABLE IF NOT EXISTS rule_allowances (     -- хоумрулы: что Мастер разрешил герою
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    character_id INTEGER NOT NULL REFERENCES characters(id) ON DELETE CASCADE,
    campaign_id  INTEGER,
    text         TEXT NOT NULL,
    ruling_id    INTEGER,
    created_at   TEXT NOT NULL,
    created_by   INTEGER,
    once         INTEGER NOT NULL DEFAULT 0,      -- 1 — разово: ровно этот пункт; 0 — навсегда: и «столько же лишнего» дальше
    UNIQUE(character_id, text)
);
"""

def upgrade(db):
    if "rulings_mode" not in {r[1] for r in db.execute("PRAGMA table_info(campaigns)")}:
        db.execute("ALTER TABLE campaigns ADD COLUMN rulings_mode TEXT NOT NULL DEFAULT ''")    # «a:b» — сессия : между
    if "once" not in {r[1] for r in db.execute("PRAGMA table_info(rule_allowances)")}:
        db.execute("ALTER TABLE rule_allowances ADD COLUMN once INTEGER NOT NULL DEFAULT 0")     # разово: только этот текст


MODES = ("a", "b")
MODE_NAMES = {"a": "уже в листе, на рассмотрении", "b": "ждёт Мастера, ещё не в листе", "": ""}
KIND_NAMES = {"sheet": "Лист героя", "levelup": "Повышение уровня", "prepare": "Подготовка заклинаний",
              "ask": "Вопрос из листа", "action": "Запись в бою", "ref": "Ошибка в справочнике",
              "edit": "Правка листа", "portrait": "Портрет", "item": "Вещи и деньги",      # последние три — turntables/hero_lock.py
              "pal": "Напарник",                          # выборы уровня — turntables/sidekicks.py
              "tool": "Инструмент"}                       # ремонт предмета — turntables/break_tools.py
STATUS_NAMES = {"pending": "ждёт Мастера", "accepted": "принято", "returned": "возвращено на исправление",
                "rejected": "отклонено", "withdrawn": "отозвано игроком"}
ROLLBACK_KINDS = ("sheet", "prepare")          # где «Отклонить и откатить» возвращает изменённое
HELD_KINDS = ROLLBACK_KINDS + ("edit", "portrait")     # отложенная правка у героя одна: новая заменяет прежнюю
REPLACED = "заменено новой правкой"            # так помечена прежняя просьба: игрок её не отзывал, её содержание перешло в новую
ALLOW_KINDS = ("sheet", "levelup", "prepare", "ask", "edit")   # где «Принять» становится хоумрулом

# «Долги выбора» — недобранное, а не нарушение: им место в «Нужно выбрать», а не в вопросах Мастеру
DEBT = re.compile(r"[Нн]е выбран|[Нн]е распределён|[Нн]е потрачено|[Нн]е вписано|выбрано \d+ из \d+|нет игрока-владельца")
NUM = re.compile(r"\d+")
EXCESS = re.compile(r"(\d+) (?:вместо|из) (\d+)")


def is_rule(text):
    """Нарушение правил (лишнее, без требования, не из списка, запрещено), а не недобранный выбор."""
    return not DEBT.search(text or "")


def _excess(t):
    m = EXCESS.search(t)
    return int(m.group(1)) - int(m.group(2)) if m else None


def _items(t):
    """«Навыки без источника: Атлетика, Скрытность — уберите…» → («Навыки без источника», {Атлетика, Скрытность})."""
    head, sep, tail = t.partition(": ")
    if not sep:
        return None, None
    names = {s.strip() for s in tail.split(" — ")[0].split(",") if s.strip()}
    return head, names or None


def covered(text, pool):
    """Покрыт ли пункт уже известным: тот же текст; то же «лишнее» не больше прежнего («5 вместо 4» при «4 вместо 3»);
    тот же список без новых имён. Так разрешённое Мастером не всплывает при следующих сохранениях и повышениях."""
    if not text:
        return True
    if text in pool:
        return True
    ex = _excess(text)
    if ex is not None:
        shape = NUM.sub("#", text)
        return any(NUM.sub("#", o) == shape and _excess(o) is not None and ex <= _excess(o) for o in pool)
    head, names = _items(text)
    if names:
        for o in pool:
            h2, n2 = _items(o)
            if h2 == head and n2 and names <= n2:
                return True
    return False


def mode_from(text):
    """Строка настройки кампании «a:b:free» → {"live": режим во время сессии, "idle": между сессиями, "free": игрок правит
    согласованного героя сам}. Без «free» любая правка согласованного героя ждёт Мастера (turntables/hero_lock.py)."""
    live, idle, free = ((text or "").split(":") + ["", "", ""])[:3]
    return {"live": live if live in MODES else "a", "idle": idle if idle in MODES else "a", "free": free == "free"}


def mode_text(form):
    return f"{form.get('rul_live') if form.get('rul_live') in MODES else 'a'}:{form.get('rul_idle') if form.get('rul_idle') in MODES else 'a'}" \
        + (":free" if form.get("hero_lock") == "free" else "")


def jload(s, default):
    try:
        v = json.loads(s) if s else default
    except (TypeError, ValueError):
        return default
    return default if v is None else v


_A = None          # модуль приложения (app.py) — после install()


# ---------------------------------------------------------------- состояние на время запроса
def _state():
    """Разрешения и открытые вопросы всех героев — один раз за запрос (для листа, вкладки и «Отряда»)."""
    st = getattr(g, "_rulings", None)
    if st is None:
        db = _A.get_db()
        allow, once, pend = {}, {}, {}
        for r in db.execute("SELECT character_id, text, once FROM rule_allowances"):
            (once if r["once"] else allow).setdefault(r["character_id"], []).append(r["text"])
        for r in db.execute("SELECT id, character_id, mode, items FROM rulings WHERE status = 'pending' AND character_id IS NOT NULL"):
            pend.setdefault(r["character_id"], []).append((r["mode"], [p.get("text", "") for p in jload(r["items"], [])], r["id"]))
        st = g._rulings = {"allow": allow, "once": once, "pending": pend}
    return st


def _drop_state():
    g.pop("_rulings", None)


def applies(ch, campaign_id=None):
    """Очередь работает для согласованных героев игроков; правка Мастера — его решение. В учебной кампании — только если
    глава обучения сама её включила (режимом очереди): в остальных главах спрашивать некого."""
    if not ch or _A.is_admin() or ch.get("approval", "approved") != "approved":
        return False
    cid = campaign_id or ch.get("campaign_id")
    if not cid:
        return False
    row = _A.get_db().execute("SELECT sandbox_user, rulings_mode FROM campaigns WHERE id = ?", (cid,)).fetchone()
    return bool(row) and (row["sandbox_user"] is None or bool(row["rulings_mode"]))


def _ours():
    """Условие SQL: кампания настоящая или учебная самого Мастера (чужое обучение к нему в очередь не попадает)."""
    return f"(c.sandbox_user IS NULL OR c.sandbox_user = {int(_A.current_user()['id'])})"


def mode_for(cid):
    """Режим кампании сейчас: (а) применять сразу или (б) ждать — по тому, идёт ли сессия. Герои закрыты — всегда (б)."""
    if hero_lock.on(cid):
        return "b"
    m = _A.campaign_rules(cid).get("rulings") or mode_from("")
    return m["live"] if _A.running_session(cid) else m["idle"]


def visible(ch, problems):
    """Чек готовности для листа: разрешённое Мастером убрано; то, что на рассмотрении, — жёлтым с меткой.
    У каждого пункта rule=True, если это нарушение правил (его можно отправить Мастеру), а не недобранный выбор."""
    if _A is None or not problems:
        return problems
    try:
        st = _state()
    except RuntimeError:          # вне запроса (скрипты) — как есть
        return problems
    allow, once = st["allow"].get(ch["id"], []), st["once"].get(ch["id"], [])
    pend = st["pending"].get(ch["id"], [])
    out = []
    for p in problems:
        rule = is_rule(p["text"])
        if rule and (p["text"] in once or (allow and covered(p["text"], allow))):
            continue
        q = dict(p, rule=rule)
        for mode, texts, rid in pend:
            if mode != "b" and covered(p["text"], texts):        # отложенное (б) в листе не применено — не метим
                q.update(pending=mode or "a", ruling=rid, level="warn")
                break
        out.append(q)
    return out


def rule_problems(ch):
    return [p for p in _A.character_problems(ch) if is_rule(p["text"])]


def hypothetical(ch, data, campaign_id=None, name=None):
    """Герой с новыми данными листа — для проверки до сохранения."""
    calc = _A.dnd_data.compute(data)
    return dict(ch, data=data, calc=calc, campaign_id=campaign_id or ch["campaign_id"], name=name or ch["name"],
                race_name=calc["race_name"], class_name=calc["class_name"])


def new_problems(ch, data, campaign_id=None):
    """Нарушения правил, которые появятся, если сохранить data: их не было до правки, Мастер их не разрешал и не
    рассматривает. Пусто — сохранять можно как обычно (или очередь к этому герою неприменима)."""
    if not applies(ch, campaign_id):
        return []
    st = _state()
    once = st["once"].get(ch["id"], [])
    # разрешённое разово покрывает только себя — не «столько же лишнего» после повышения
    before = [p["text"] for p in rule_problems(ch) if p["text"] not in once]
    # уже рассматриваемое не спрашиваем снова; отложенное (б) в лист не попало — новая правка спрашивается заново
    known = before + st["allow"].get(ch["id"], []) + [t for mode, texts, _ in st["pending"].get(ch["id"], []) if mode != "b" for t in texts]
    seen, out = set(), []
    for p in rule_problems(hypothetical(ch, data, campaign_id)):
        if p["text"] not in seen and p["text"] not in once and not covered(p["text"], known):
            seen.add(p["text"])
            out.append({"text": p["text"], "sec": p.get("sec", "")})
    return out


def submit(ch, items, kind, place, mode, before=None, after=None, name_before=None, name_after=None):
    """Вопрос Мастеру. Режим b у одного героя один: новая отложенная правка заменяет прежнюю, ещё не решённую."""
    db = _A.get_db()
    me = _A.current_user()
    cid = ch.get("campaign_id")
    if mode == "b" and kind in HELD_KINDS:
        db.execute("UPDATE rulings SET status = 'withdrawn', decided_at = ?, comment = ?"
                   " WHERE character_id = ? AND status = 'pending' AND mode = 'b' AND kind = ?", (_A.now(), REPLACED, ch["id"], kind))
    rid = db.execute(
        "INSERT INTO rulings (campaign_id, character_id, user_id, kind, mode, place, items, before, after, name_before, name_after,"
        " created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (cid, ch.get("id"), me["id"] if me else None, kind, mode, place[:120],
         json.dumps([{"text": p["text"][:400], "sec": p.get("sec", "")} for p in items][:60 if kind == "item" else 20], ensure_ascii=False),
         json.dumps(before, ensure_ascii=False) if before is not None else None,
         json.dumps(after, ensure_ascii=False) if after is not None else None, name_before, name_after, _A.now())).lastrowid
    if cid and kind == "ref":           # «Сообщить Мастеру об ошибке» в справочнике (turntables/ref_marks.py)
        _A.log_event(cid, f"✎ Ошибка в справочнике — сообщение Мастеру от {ch.get('name', '')}: {place}: "
                     + "; ".join(p["text"] for p in items), kind="info", gm_only=True)
    elif cid and kind in hero_lock.KINDS:       # правка согласованного героя
        who = ch.get("name", "") + (f" ({ch['owner']})" if ch.get("owner") else "")
        said = "; ".join(head_of(rid))
        _A.log_event(cid, f"✎ {who}: {KIND_NAMES[kind].lower()} ждёт решения Мастера: {said[:300]}", kind="info", gm_only=True)
    elif cid and kind == "pal":
        _A.log_event(cid, f"✎ Напарник {ch.get('name', '')}" + (f" ({ch['owner']})" if ch.get("owner") else "") + ": ждёт решения Мастера: "
                     + "; ".join(p["text"] for p in items)[:300], kind="info", gm_only=True)
    elif cid and kind == "tool":
        _A.log_event(cid, f"✎ {ch.get('name', '')}: ждёт решения Мастера: " + "; ".join(p["text"] for p in items)[:300], kind="info", gm_only=True)
    elif cid and kind != "action":        # запись в бою уже оставила такую строку в логе (app.action)
        who = ch.get("name", "") + (f" ({ch['owner']})" if ch.get("owner") else "")
        _A.log_event(cid, f"⚠ Не по правилам — на решение Мастеру: {who}: " + "; ".join(p["text"] for p in items)
                     + (" (изменение ждёт решения)" if mode == "b" else ""), kind="info", gm_only=True)
    _drop_state()
    return rid


def submit_action(cid, ch, actor_name, texts):
    """Записано в бою вопреки предупреждению («Всё равно записать») — вопрос без отката."""
    hero = dict(ch) if ch else {"id": None, "name": actor_name, "campaign_id": cid}
    hero["campaign_id"] = cid
    return submit(hero, [{"text": f"{actor_name}: {t}"} for t in texts if t], "action", "Запись в бою", "")


def live(admin):
    """Для /live: у Мастера — сколько вопросов ждёт, их номера (тост пачкой) и идёт ли бой (тогда без тостов)."""
    if not admin:
        return None
    db = _A.get_db()
    ids = [r["id"] for r in db.execute("SELECT r.id FROM rulings r JOIN campaigns c ON c.id = r.campaign_id"
                                       f" WHERE r.status = 'pending' AND {_ours()} ORDER BY r.id")]
    combat = db.execute("SELECT 1 FROM combats cb JOIN campaigns c ON c.id = cb.campaign_id"
                        f" WHERE {_ours()} LIMIT 1").fetchone() is not None
    return {"n": len(ids), "ids": ids[-200:], "combat": combat, "url": url_for("rulings_page")}


def pending_count():
    if _A is None or not _A.is_admin():
        return 0
    return _A.get_db().execute("SELECT COUNT(*) FROM rulings r JOIN campaigns c ON c.id = r.campaign_id"
                               f" WHERE r.status = 'pending' AND {_ours()}").fetchone()[0]


def pending_chars():
    """{id героя: число открытых вопросов} — для маленького ⚠ у имени на «Отряде» и в «Персонажах» (только Мастеру)."""
    if _A is None or not _A.is_admin():
        return {}
    return {k: len(v) for k, v in _state()["pending"].items()}


# ---------------------------------------------------------------- было → стало
LABELS = {"race": "Раса", "subrace": "Разновидность расы", "class": "Класс", "subclass": "Подкласс", "background": "Предыстория",
          "level": "Уровень", "alignment": "Мировоззрение", "ability_method": "Способ характеристик", "skills": "Навыки",
          "feats": "Черты", "expertise": "Компетентность", "infusions": "Инфузии", "spell_ids": "Заклинания",
          "prepared_ids": "Подготовленные", "abilities_base": "Характеристики", "abilities_extra": "Прибавки к характеристикам",
          "choices": "Выборы", "race_ability_choices": "Бонус расы", "hp_max": "Максимум хитов", "ac": "КД",
          "subclass_swaps": "Замены заклинаний подкласса", "proficiency_choices": "Владения", "proficiency_ids": "Владения сверх правил",
          "proficiency_removed": "Убранные владения", "class_path": "Уровни по классам", "subclasses": "Подклассы"}
QUIET = {"backstory", "notes", "features", "appearance", "personality", "equipment", "age", "proficiency_version",
         "proficiency_skills_snapshot", "hp_rolls", "asi_picks", "spells_by", "prepared_by"}


def _name(key, x):
    D = _A.dnd_data
    if key in ("spell_ids", "prepared_ids"):
        return D.SPELLS_BY_ID.get(x, {}).get("name", x)
    if key == "feats":
        return D.FEATS_BY_ID.get(x, {}).get("name", x)
    if key in ("skills", "expertise"):
        return D.SKILLS_BY_ID.get(x, {}).get("name") or (D.TOOL_EXPERTISE.get(x) or (None, x))[1]
    if key in ("proficiency_ids", "proficiency_removed"):
        return (_A.proficiencies.index().get(x) or {}).get("name", x)
    if key == "infusions":
        return (_A.classes_data.infusion_info(x) or {}).get("name", x)
    if key == "class":
        return D.CLASSES_BY_ID.get(x, {}).get("name", x)
    if key == "subclass":
        return next((s["name"] for c in D.CLASSES for s in c["subclasses"] if s["id"] == x), x)
    if key == "race":
        return D.RACES_BY_ID.get(x, {}).get("name", x)
    if key == "subrace":
        return next((s["name"] for r in D.RACES for s in r["subraces"] if s["id"] == x), x)
    if key == "background":
        return D.BACKGROUNDS_BY_ID.get(x, {}).get("name", x)
    if key == "alignment":
        return next((a["name"] for a in D.ALIGNMENTS if a["id"] == x), x)
    if key == "race_ability_choices":
        return next((a["name"] for a in D.ABILITIES if a["id"] == x), x)
    if key == "ability_method":
        return {"standard": "стандартный набор", "pointbuy": "покупка очков", "manual": "вручную"}.get(x, x)
    return str(x)


def _values(d):
    """Значения словаря выборов одним списком: {набор: [варианты]} → [вариант, …]."""
    return [x for v in (d or {}).values() for x in (v if isinstance(v, list) else [v])]


def changes(before, after, limit=10):
    """Человеческое «было → стало» по ключам листа (до limit строк)."""
    if not isinstance(before, dict) or not isinstance(after, dict):
        return []
    try:        # обе стороны — в одной форме (старый лист мог храниться без значений по умолчанию)
        before, after = _A.clean_character_data(before), _A.clean_character_data(after)
    except Exception:  # noqa: BLE001 — это только подпись «было → стало»
        pass
    out = []
    abil = {a["id"]: a.get("short") or a["name"][:3].upper() for a in _A.dnd_data.ABILITIES}
    for k in list(LABELS) + sorted(set(before) | set(after)):
        if k in QUIET or k in [c[0] for c in out]:
            continue
        b, a = before.get(k), after.get(k)
        if b == a or (not b and not a):
            continue
        label = LABELS.get(k, k)
        if k == "class_path":
            text = lambda d: _A.multiclass.label(_A.multiclass.classes(d)) or "—"  # noqa: E731
            out.append((k, f"{label}: {text(before)} → {text(after)}"))
            continue
        if isinstance(a, list) or isinstance(b, list):
            b, a = b or [], a or []
            plus = [_name(k, x) for x in a if x not in b]
            minus = [_name(k, x) for x in b if x not in a]
            if plus or minus:
                out.append((k, f"{label}: " + "; ".join(([("+ " + ", ".join(plus))] if plus else [])
                                                        + ([("− " + ", ".join(minus))] if minus else []))))
        elif k in ("abilities_base", "abilities_extra") and isinstance(a, dict) and isinstance(b, dict):
            diff = [f"{abil.get(x, x)} {b.get(x)} → {a.get(x)}" for x in a if a.get(x) != b.get(x)]
            if diff:
                out.append((k, f"{label}: " + ", ".join(diff)))
        elif k == "choices" and isinstance(a, dict) and isinstance(b, dict):
            for set_id in sorted(set(a) | set(b)):
                va, vb = a.get(set_id) or [], b.get(set_id) or []
                plus = [_A.option_name(_A.multiclass.base_key(set_id), x)["name"] for x in va if x not in vb]
                minus = [_A.option_name(_A.multiclass.base_key(set_id), x)["name"] for x in vb if x not in va]
                if plus or minus:
                    base, _, of = set_id.partition("@")          # "fstyle@paladin" — выбор второго класса
                    spec = _A.class_options.OPTIONS.get(base, {})
                    of = (_A.dnd_data.CLASSES_BY_ID.get(of) or {}).get("name", "").lower()
                    out.append((k, f"{spec.get('name', base)}{f' ({of})' if of else ''}: " + "; ".join(([("+ " + ", ".join(plus))] if plus else [])
                                                                             + ([("− " + ", ".join(minus))] if minus else []))))
        elif k in ("proficiency_choices", "subclasses"):
            one = "subclass" if k == "subclasses" else "proficiency_ids"
            va, vb = _values(a), _values(b)
            plus, minus = [_name(one, x) for x in va if x not in vb], [_name(one, x) for x in vb if x not in va]
            if plus or minus:
                out.append((k, f"{label}: " + "; ".join(([("+ " + ", ".join(plus))] if plus else []) + ([("− " + ", ".join(minus))] if minus else []))))
        elif isinstance(a, dict) or isinstance(b, dict):
            out.append((k, f"{label}: изменено"))
        else:
            out.append((k, f"{label}: {_name(k, b) if b not in (None, '') else '—'} → {_name(k, a) if a not in (None, '') else '—'}"))
    return [t for _, t in out][:limit]


# ---------------------------------------------------------------- применение и откат по ключам листа
def _move(cid, frm, to, name_from=None, name_to=None, note=""):
    """Переводит изменённые ключи листа из состояния frm в to — только там, где лист с тех пор не меняли.
    Возвращает (сколько ключей изменено, названия пропущенных)."""
    db = _A.get_db()
    row = db.execute("SELECT * FROM characters WHERE id = ?", (cid,)).fetchone()
    if row is None or not isinstance(frm, dict) or not isinstance(to, dict):
        return 0, []
    cur = _A.dnd_data.split_prepared(jload(row["data"], {}))
    done, skipped = 0, []
    for k in sorted(set(frm) | set(to)):
        if frm.get(k) == to.get(k):
            continue
        if cur.get(k) == frm.get(k):
            if k in to:
                cur[k] = to[k]
            else:
                cur.pop(k, None)
            done += 1
        elif cur.get(k) != to.get(k):
            skipped += [t for t in [LABELS.get(k, k)] if t not in skipped]
    name = row["name"]
    if name_to and name_from and name_from != name_to and row["name"] == name_from:
        name, done = name_to, done + 1
    if not done:
        return 0, skipped
    blob = json.dumps(_A.clean_character_data(cur), ensure_ascii=False)
    db.execute("UPDATE characters SET name = ?, data = ?, updated_at = ?, updated_by = ? WHERE id = ?",
               (name, blob, _A.now(), _A.current_user()["id"], cid))
    _A.add_character_revision(db, cid, name, row["campaign_id"], row["owner_id"], blob, note=note[:240])
    return done, skipped


def view(r, chars=None, users=None):
    """Вопрос для панели и листа: тексты, где, «было → стало», что можно сделать."""
    items = jload(r["items"], [])
    before, after = jload(r["before"], None), jload(r["after"], None)
    d = dict(r)
    d.update(pts=items, texts=[p.get("text", "") for p in items], kind_name=KIND_NAMES.get(r["kind"], r["kind"]),
             mode_name=MODE_NAMES.get(r["mode"], ""), status_name=STATUS_NAMES.get(r["status"], r["status"]),
             changes=changes(before, after) if before is not None and after is not None else [],
             can_rollback=r["kind"] in ROLLBACK_KINDS and r["mode"] == "a" and before is not None,
             held=r["mode"] == "b" or r["kind"] == "pal", allows=r["kind"] in ALLOW_KINDS and bool(items), lock=r["kind"] in hero_lock.KINDS)
    d["head"] = d["texts"]
    if r["status"] == "withdrawn" and r["comment"] == REPLACED:
        d.update(status_name=REPLACED, comment="")
    if d["lock"]:
        return hero_lock.describe(r, d)
    if r["kind"] == "action" and r["status"] == "returned":
        d["status_name"] = "не разрешено"
    if r["name_before"] and r["name_after"] and r["name_before"] != r["name_after"]:
        d["changes"] = [f"Имя: {r['name_before']} → {r['name_after']}"] + d["changes"]
    return d


def head_of(rid):
    """О чём вопрос — короткими строками (для лога и уведомлений)."""
    return view(_A.get_db().execute("SELECT * FROM rulings WHERE id = ?", (rid,)).fetchone())["head"]


def safe_next(default):
    """Куда вернуться после решения: только свой адрес (не чужой сайт)."""
    n = request.form.get("next") or ""
    return n if _A.own_path(n) else default


def install(a):
    global _A
    _A = a
    hero_lock.install(a, sys.modules[__name__])
    app, get_db = a.app, a.get_db
    app.jinja_env.globals.update(rulings_count=pending_count, rulings_pending_chars=pending_chars,
                                 rulings_mode_names=MODE_NAMES)

    def owner_toast(owner_id, text, url):
        if owner_id:
            get_db().execute("INSERT INTO toasts (user_id, text, url, created_at) VALUES (?, ?, ?, ?)",
                             (owner_id, text[:400], url, a.now()))

    def sheet_info(ch):
        """Для листа: разрешённое Мастером, вопросы героя (открытые и решённые за две недели)."""
        db = get_db()
        allow = [dict(r) for r in db.execute("SELECT * FROM rule_allowances WHERE character_id = ? ORDER BY id", (ch["id"],))]
        qs = [view(r) for r in db.execute(
            "SELECT * FROM rulings WHERE character_id = ? AND (status = 'pending' OR decided_at >= datetime('now', 'localtime', '-14 days'))"
            " ORDER BY status != 'pending', id DESC LIMIT 8", (ch["id"],))]
        return {"allow": allow, "questions": qs, "on": applies(ch) or bool(allow or qs),
                "can_ask": applies(ch) and ch.get("owner_id") == (a.current_user() or {"id": -1})["id"]}

    app.jinja_env.globals["rulings_for"] = sheet_info

    # ---------------- игрок: проверка до сохранения, вопрос из листа, отзыв отложенной правки
    @app.route("/character/<int:cid>/rules-check", methods=["POST"])
    @a.login_required
    def rules_check(cid):
        """Что из нарушений появится, если сохранить форму редактора (кнопка «Сохранить» спрашивает до отправки)."""
        ch = a.get_character(cid)
        if not a.can_edit(ch):
            abort(403)
        try:
            raw = json.loads(request.form.get("data", "{}"))
        except ValueError:
            raw = {}
        data = a.clean_character_data(raw)
        camp = request.form.get("campaign_id", type=int) or ch["campaign_id"]
        if camp not in {c["id"] for c in a.allowed_campaigns(ch["campaign_id"])}:
            camp = ch["campaign_id"]
        items = new_problems(ch, data, camp)
        return {"items": items, "mode": mode_for(camp) if items else ""}

    @app.route("/character/<int:cid>/rulings/ask", methods=["POST"])
    @a.login_required
    def rulings_ask(cid):
        """«Отправить Мастеру на решение» из чека листа: то, что уже в листе не по правилам и ещё не спрошено."""
        ch = a.get_character(cid)
        if ch["owner_id"] != a.current_user()["id"] or not applies(ch):
            abort(403)
        items = [{"text": p["text"], "sec": p.get("sec", "")} for p in visible(ch, a.problems_of(ch))
                 if p.get("rule") and not p.get("pending")]
        if items:
            submit(ch, items, "ask", "Вопрос из листа", "")
            get_db().commit()
            flash("Отправлено Мастеру на решение: " + "; ".join(p["text"] for p in items), "ok")
        else:
            flash("Спрашивать нечего: всё по правилам или уже ждёт Мастера.", "info")
        return redirect(url_for("character_view", cid=cid) + "#rulings")

    @app.route("/rulings/<int:rid>/withdraw", methods=["POST"])
    @a.login_required
    def ruling_withdraw(rid):
        db = get_db()
        r = db.execute("SELECT * FROM rulings WHERE id = ?", (rid,)).fetchone()
        if r is None:
            abort(404)
        ch = a.get_character(r["character_id"]) if r["character_id"] else None
        if not ch or ch["owner_id"] != a.current_user()["id"]:
            abort(403)
        if r["status"] == "pending":
            db.execute("UPDATE rulings SET status = 'withdrawn', decided_at = ? WHERE id = ?", (a.now(), rid))
            if r["campaign_id"]:
                a.log_event(r["campaign_id"], f"{ch['name']}: игрок отозвал вопрос Мастеру: " + "; ".join(head_of(rid))[:300], kind="info", gm_only=True)
            hero_lock.drop(r)
            if r["kind"] == "tool":
                a.break_refuse(r)
            db.commit()
            if request.headers.get("X-Requested-With") == "fetch":
                return {"ok": True, "text": "Просьба отозвана."}
            flash("Вопрос отозван." + (" Отложенные изменения не применены." if r["mode"] == "b" else ""), "ok")
        return redirect(url_for("character_view", cid=ch["id"]) + "#rulings")

    # ---------------- Мастер: панель «На решение»
    @app.route("/rulings")
    @a.admin_required
    def rulings_page():
        db = get_db()
        tab = request.args.get("tab") if request.args.get("tab") in ("rules", "done") else "open"
        camps = {c["id"]: c for c in db.execute(f"SELECT id, name, number FROM campaigns c WHERE {_ours()}")}
        chars = {c["id"]: c for c in db.execute("SELECT c.id, c.name, c.owner_id, c.campaign_id, c.portrait, c.portrait_mask,"
                                                " u.username AS owner FROM characters c LEFT JOIN users u ON u.id = c.owner_id")}
        users = {u["id"]: u["username"] for u in db.execute("SELECT id, username FROM users")}

        def grouped(rows):
            groups = {}
            for r in rows:
                if r["campaign_id"] not in camps:
                    continue
                ch = chars.get(r["character_id"])
                pal = r["name_after"] if r["kind"] == "pal" else ""          # напарник: своя группа под его именем
                key = (r["campaign_id"], r["character_id"] or -(r["user_id"] or 0), pal)
                grp = groups.setdefault(key, {"campaign": camps[r["campaign_id"]], "hero": ch,
                                              "hero_name": ch["name"] if ch else pal or "Без героя",
                                              "player": (ch["owner"] if ch else users.get(r["user_id"])) or "—",
                                              "player_id": ch["owner_id"] if ch else r["user_id"], "qs": []})
                grp["qs"].append(view(r))
            return list(groups.values())

        open_rows = [r for r in db.execute("SELECT * FROM rulings WHERE status = 'pending' ORDER BY id") if r["campaign_id"] in camps]
        groups = grouped(open_rows)
        done = grouped(db.execute("SELECT * FROM rulings WHERE status != 'pending' ORDER BY id DESC LIMIT 60").fetchall()) \
            if tab == "done" else []
        rules = []
        if tab == "rules":
            for r in db.execute("SELECT * FROM rule_allowances ORDER BY character_id, id"):
                ch = chars.get(r["character_id"])
                if ch and ch["campaign_id"] in camps:
                    rules.append(dict(r, hero=ch, campaign=camps[ch["campaign_id"]], by=users.get(r["created_by"], "")))
        return render_template("rulings.html", tab=tab, groups=groups, done=done, rules=rules, ids=[r["id"] for r in open_rows],
                               n_open=sum(len(gr["qs"]) for gr in groups), many_camps=len({gr["campaign"]["id"] for gr in groups}) > 1,
                               n_rules=db.execute("SELECT COUNT(*) FROM rule_allowances").fetchone()[0])

    def decide(r, action, comment, once=False):
        """Решение по одному вопросу. Возвращает текст для flash."""
        db = get_db()
        rv = view(r)
        ch = a.get_character(r["character_id"]) if r["character_id"] else None
        texts = "; ".join(rv["texts"] or rv["head"])
        if rv["lock"] and len(texts) > 300:
            texts = texts[:300].rstrip() + "…"
        hero = ch["name"] if ch else ""
        url = url_for("character_view", cid=ch["id"]) + "#rulings" if ch else (url_for("party", cid=r["campaign_id"]) + "#log")
        if r["kind"] == "ref" and rv["pts"] and "/" in (rv["pts"][0].get("sec") or ""):     # ошибка в справочнике — к карточке
            sec, _, rid_ = rv["pts"][0]["sec"].partition("/")
            url = url_for("ref_section", sec=sec, rid=rid_)
        if r["kind"] == "pal":
            hero, url = r["name_after"] or "", url_for("pal_sheet", nid=jload(r["after"], {}).get("npc") or 0)
        elif r["kind"] == "tool":
            url = url_for("party", cid=r["campaign_id"]) + "#breakables"
        tail = f" Комментарий Мастера: {comment}" if comment else ""
        extra = ""
        if r["kind"] == "tool" and action != "accept":          # чинить или нет — «вернуть на исправление» тут нечего
            action = "reject"
        if action == "accept":
            if rv["allows"] and ch:
                for t in rv["texts"]:
                    db.execute("INSERT OR REPLACE INTO rule_allowances (character_id, campaign_id, text, ruling_id, created_at, created_by, once)"
                               " VALUES (?, ?, ?, ?, ?, ?, ?)", (ch["id"], ch["campaign_id"], t, r["id"], a.now(), a.current_user()["id"], int(once)))
            if r["kind"] in ("portrait", "item"):
                extra = hero_lock.accept(r, ch)
            elif r["kind"] == "pal":
                extra = a.pal_decide(r, True)
            elif r["kind"] == "tool":
                extra = a.break_allow(r)
            elif r["mode"] == "b" and ch:
                done, skipped = _move(ch["id"], jload(r["before"], {}), jload(r["after"], {}), r["name_before"], r["name_after"],
                                      note="Принято Мастером: " + texts)
                extra = " Изменения применены." if done else ""
                if skipped:
                    extra += " Не применено (лист с тех пор менялся): " + ", ".join(skipped) + "."
            elif ch and rv["allows"]:
                a.add_character_revision(db, ch["id"], ch["name"], ch["campaign_id"], ch["owner_id"],
                                         json.dumps(ch["data"], ensure_ascii=False), note="Разрешено Мастером: " + texts[:180])
            status, word = "accepted", ("разрешил разово" if once else "разрешил") if rv["allows"] else "разрешил"
            if rv["lock"]:
                word = "принял"
            if r["kind"] == "ref":
                word = "принял сообщение об ошибке и поправит"
        elif action == "reject" and (rv["can_rollback"] or rv["held"]):
            if r["kind"] == "pal":
                a.pal_decide(r, False)
            elif r["kind"] == "tool":
                a.break_refuse(r)
            if rv["can_rollback"] and ch:
                done, skipped = _move(ch["id"], jload(r["after"], {}), jload(r["before"], {}), r["name_after"], r["name_before"],
                                      note="Откат по решению Мастера: " + texts)
                extra = " Изменение откатано." if done else " Откатывать нечего: лист уже другой."
                if skipped and done:
                    extra += " Не тронуто (лист с тех пор менялся): " + ", ".join(skipped) + "."
            else:
                extra = "" if rv["lock"] or r["kind"] == "tool" else " Изменение не применено."
                hero_lock.drop(r)
            status, word = "rejected", "отклонил"
        elif r["kind"] == "ref":
            status, word = "returned", "ответил: это не ошибка"
        else:
            status, word = "returned", "не разрешил" if r["kind"] == "action" else "вернул на исправление"
            hero_lock.drop(r)
            if rv["held"]:
                extra = " Изменение не применено. Исправьте лист и сохраните заново."
        db.execute("UPDATE rulings SET status = ?, comment = ?, decided_at = ?, decided_by = ? WHERE id = ?",
                   (status, comment, a.now(), a.current_user()["id"], r["id"]))
        if r["campaign_id"]:
            a.log_event(r["campaign_id"], f"⚖ Мастер {word}" + (f" ({hero})" if hero else "") + f": {texts}.{extra}{tail}",
                        kind="info", private_to=ch["owner_id"] if ch else r["user_id"])
        owner_toast(ch["owner_id"] if ch else r["user_id"], f"⚖ Мастер {word}" + (f" ({hero})" if hero else "") + f": {texts}.{extra}{tail}", url)
        _drop_state()
        return f"{hero + ': ' if hero else ''}{STATUS_NAMES[status]}.{extra}"

    @app.route("/rulings/<int:rid>/decide", methods=["POST"])
    @a.admin_required
    def ruling_decide(rid):
        db = get_db()
        r = db.execute("SELECT * FROM rulings WHERE id = ?", (rid,)).fetchone()
        if r is None:
            abort(404)
        if r["status"] != "pending":
            flash("По этому вопросу уже решено.", "info")
        else:
            action = request.form.get("action")
            comment = " ".join((request.form.get("comment") or "").split())[:500]
            once = action == "accept_once"
            action = "accept" if once else action
            flash(decide(r, action if action in ("accept", "return", "reject") else "return", comment, once), "ok")
            db.commit()
        return redirect(safe_next(url_for("rulings_page")))

    @app.route("/rulings/accept-all", methods=["POST"])
    @a.admin_required
    def rulings_accept_all():
        """«Принять всё от этого игрока» — его открытые вопросы в этой кампании."""
        db = get_db()
        uid, cid = request.form.get("user_id", type=int), request.form.get("campaign_id", type=int)
        rows = db.execute("SELECT r.* FROM rulings r LEFT JOIN characters c ON c.id = r.character_id WHERE r.status = 'pending'"
                          " AND r.campaign_id = ? AND COALESCE(c.owner_id, r.user_id) = ? ORDER BY r.id", (cid, uid)).fetchall()
        for r in rows:
            decide(r, "accept", "")
        db.commit()
        flash(f"Принято вопросов: {len(rows)}.", "ok")
        return redirect(url_for("rulings_page"))

    @app.route("/rulings/allow/<int:aid>/revoke", methods=["POST"])
    @a.admin_required
    def rule_allow_revoke(aid):
        """Мастер передумал: разрешение снято, пункт снова виден в чеке листа как «не по правилам»."""
        db = get_db()
        r = db.execute("SELECT * FROM rule_allowances WHERE id = ?", (aid,)).fetchone()
        if r is None:
            abort(404)
        ch = a.get_character(r["character_id"])
        db.execute("DELETE FROM rule_allowances WHERE id = ?", (aid,))
        if ch["campaign_id"]:
            a.log_event(ch["campaign_id"], f"⚖ Мастер отозвал разрешение ({ch['name']}): {r['text']}", kind="info", private_to=ch["owner_id"])
        owner_toast(ch["owner_id"], f"⚖ Мастер отозвал разрешение ({ch['name']}): {r['text']}",
                    url_for("character_view", cid=ch["id"]) + "#readiness")
        db.commit()
        _drop_state()
        flash(f"Разрешение снято ({ch['name']}): {r['text']}", "ok")
        return redirect(safe_next(url_for("rulings_page", tab="rules")))
