"""Полные тексты правил, которые Мастер правит карандашом: поправил в одном листе — изменилось в справочнике, у всех
героев, на печати, при создании героя и повышении уровня. Краткий пересказ рядом — turntables/briefs.py, окно правки
одно на двоих (static/briefs.js → /brief).

Где лежит правка:
  раса, черта, предыстория, магический предмет — в правках справочника (homebrew.save): там же «Изменено Мастером» и «Сбросить»;
  своё заклинание — в нём самом (own_spells);
  умения классов и подклассов, варианты на выбор, инфузии, заклинания книг — в таблице text_edits: у них формы нет.
У заклинаний и инфузий краткая строка — тоже поле этой таблицы (summary), а не пересказ из briefs.py.

Правила игры сайт по-прежнему считает по справочному тексту: original(текст) возвращает то, что было до правки.
Время, дистанция, компоненты и длительность заклинания — не текст, а данные: их правка действует и в игре (окно «Мой ход»,
концентрация и её срок, предупреждения о материале, фильтры справочника).

Ключи — те же, что у пересказов (c:, s:, t:, f:, o:, b:), и свои: n:<инфузия>, p:<заклинание>, i:<магический предмет>
(карандаш у «Копии» в листе изобретателя). Ключ особенности
расы — хеш её текста, поэтому у поправленной запоминается прежний ключ (brief_alias): с ним остаются пересказ и галочки
героев на странице «Умения».
"""
import json
import re
import sys
import threading
from datetime import datetime

from turntables import briefs
from turntables import class_edits as CE
from turntables import class_options as CO
from turntables import classes_data as CD
from turntables import dnd_data as D
from turntables import reference_texts as RT
from turntables import subclasses_data as SD

SCHEMA = """
CREATE TABLE IF NOT EXISTS text_edits (           -- полные тексты, которые поправил Мастер (turntables/full_texts.py)
    key        TEXT NOT NULL,                     -- ключ пересказа, n:<инфузия> или p:<заклинание>
    field      TEXT NOT NULL DEFAULT 'full',      -- full; у инфузий ещё summary, у заклинаний — summary, time, range, components, material, duration, higher
    text       TEXT NOT NULL DEFAULT '',          -- пусто — «Сбросить»: снова справочный текст
    rev        INTEGER NOT NULL DEFAULT 0,        -- номер правки: по нему sync видит изменения
    updated_by INTEGER,
    updated_at TEXT NOT NULL DEFAULT '',
    PRIMARY KEY (key, field)
);
CREATE TABLE IF NOT EXISTS brief_alias (          -- поправленная особенность расы → её прежний ключ пересказа
    key TEXT PRIMARY KEY,
    of  TEXT NOT NULL
);
-- до справочника инфузий (23.12.2026) их единственный текст был кратким, а правка лежала в поле full — один раз переносим
UPDATE OR IGNORE text_edits SET field = 'summary' WHERE field = 'full' AND key LIKE 'n:%'
    AND NOT EXISTS (SELECT 1 FROM wiki_seeds WHERE id = 'infusion-summary');
INSERT OR IGNORE INTO wiki_seeds (id) VALUES ('infusion-summary');
"""
LIMIT = 6000
FACTS = {"time": "Время", "range": "Дистанция", "components": "Компоненты", "material": "Материал", "duration": "Длительность"}
FIELDS = {"summary": "Кратко", **FACTS, "full": "Полное описание", "higher": "На больших уровнях"}       # порядок полей в окне
SPELL = {f: "desc" if f == "full" else f for f in FIELDS}      # поле окна → поле заклинания
INFUSION = {"summary": "desc", "full": "full"}                 # …и инфузии: desc у неё — краткая строка листа
ITEM = {"summary": "effect", "full": "desc"}                   # …и магического предмета
ITEM_LIMITS = {"summary": 120, "full": 4000}                   # длиннее форма предмета не хранит (homebrew.clean)
LIMITS = {"summary": 300, "time": 200, "range": 80, "components": 20, "material": 500, "duration": 80}

_lock = threading.Lock()
_state = {"sig": None, "ver": 0, "undo": [], "edits": {}, "was": {}, "ref": set()}


def clean(text):
    """Текст из окна: концы строк и пробелы в порядке, абзацы и таблицы на месте."""
    return "\n".join(x.rstrip() for x in str(text or "").replace("\r\n", "\n").replace("\r", "\n").split("\n")).strip()[:LIMIT]


def clean_fact(field, text):
    """Время, дистанция и прочее одной строкой, как в книге: по этим словам сайт узнаёт действие, реакцию, касание, срок."""
    t = " ".join(str(text or "").split())[:LIMITS[field]]
    if not t or field == "material":
        return t
    if field == "components":
        on = {x.strip().upper() for x in t.split(",")}
        return ", ".join(c for c in "ВСМ" if c in on) or "—"
    if field == "time" and re.match(r"(действи|бонусн|реакци|минут|час)", t, re.I):
        t = "1 " + t[0].lower() + t[1:]
    m = re.fullmatch(r"(\d[\d ]*?)\s*(?:фт\.?|фут\w*)?", t, re.I) if field == "range" else None
    return m.group(1) + " фт." if m else t[0].upper() + t[1:]


def concentrates(duration):
    return "концентрац" in (duration or "").lower()


def version():
    return _state["ver"]


def changed(key):
    """Мастер поправил эту запись: пересказ, полный текст или данные заклинания — для пометки «Изменено Мастером»."""
    return briefs.edited(key) or key in _state["ref"] or CE.changed(key)


def changed_fields(key):
    """Что поправлено, словами: «время, описание»."""
    out = ["кратко"] if briefs.edited(key) else []
    if key in _state["ref"]:
        out += [("описание" if f == "full" else FIELDS[f][0].lower() + FIELDS[f][1:]) for f in FIELDS if (key, f) in _state["edits"]]
    if CE.changed(key):
        out.append("в мастерской классов")
    return ", ".join(out)


def changed_class(cid):
    """Поправлено хоть одно умение класса или его подклассов."""
    return CE.changed_inside(cid) or any(k.startswith((f"c:{cid}:", f"s:{cid}/")) for k in [*_state["ref"], *briefs.edits()])


def changed_short(sec, rid):
    """Раса, черта, предыстория, у которой поправлен только пересказ: правки самой записи помечает homebrew.py."""
    if sec == "races":
        r = D.RACES_BY_ID.get(rid) if any(k[:1] == "t" for k in briefs.edits()) else None
        return bool(r) and any(briefs.edited(briefs.key_trait(t[0], t[1])) for src in [r] + list(r.get("subraces") or [])
                               for t in src.get("traits") or [] if len(t) > 1)
    return sec in ("feats", "backgrounds") and briefs.edited(f"{sec[0]}:{rid}")


def changed_sub(cid, sid):
    return CE.changed_place(cid, sid) or any(k.startswith(f"s:{cid}/{sid}:") for k in [*_state["ref"], *briefs.edits()])


# ---------- где лежит текст ----------

def _feature(key):
    """c:<класс>:<ур>:<умение>, s:<класс>/<подкласс>:<ур>:<умение> → (список умений, номер, раздел, приставка)."""
    kind, _, rest = key.partition(":")
    who, _, rest = rest.partition(":")
    lvl, _, name = rest.partition(":")
    if kind == "c":
        rows, dom = CD.FEATURES.get(who) or [], "classes"
    else:
        rows, dom = (SD.SUBCLASSES_BY_KEY.get(tuple(who.split("/", 1))) or {}).get("features") or [], "subclasses"
    i = next((n for n, f in enumerate(rows) if str(f[0]) == lvl and f[1] == name), None)
    return None if i is None else (rows, i, dom, who)


def _item(rid):
    """Магический предмет справочника в виде полей формы или None."""
    from turntables import homebrew as HB, magic_items as MI
    return HB.view("item", HB.record("item", rid)) if MI.entry(rid)[1] and HB.record("item", rid) else None


def _item_text(v, field):
    """Поле окна у предмета; «Кратко» — только где эффект записан словами: кости лечения и урона правят в форме предмета."""
    return None if not v or field not in ITEM or field == "summary" and v.get("use") != "text" else v[ITEM[field]]


def _holder(key):
    """Словарь с текстом: вариант на выбор, инфузия, заклинание, магический предмет."""
    kind, _, rest = key.partition(":")
    if kind == "i":
        return _item(rest)
    if kind == "o":
        set_id, _, oid = rest.partition("/")
        return ((CO.OPTIONS.get(set_id) or {}).get("by_id") or {}).get(oid)
    if kind == "n":
        return CD.INFUSIONS_BY_ID.get(rest)
    return D.SPELLS_BY_ID.get(rest) if kind == "p" else None


def _fields_of(key):
    """Поля окна → поля записи: у заклинаний и инфузий их несколько, у остальных — только полный текст."""
    return {"p": SPELL, "n": INFUSION, "i": ITEM}.get(key[:1]) or {"full": "desc"}


def _traits(races, key):
    """[(раса, подраса или None, номер особенности)] — где эта особенность стоит."""
    out = []
    for r in races:
        for s in [None] + list(r.get("subraces") or []):
            out += [(r, s, i) for i, t in enumerate((s or r).get("traits") or []) if len(t) > 1 and briefs.key_trait(t[0], t[1]) == key]
    return out


def _hb(key):
    """(вид записи справочника, id) — у черты и предыстории."""
    kind, _, rid = key.partition(":")
    return {"f": "feat", "b": "background"}.get(kind), rid


def get(key, field="full"):
    """Текст как он показан сейчас; None — такого нет."""
    kind = key[:1]
    if kind in "cs" and field == "full":
        at = _feature(key)
        return at[0][at[1]][2] if at else None
    if kind == "t" and field == "full":
        r, s, i = next(iter(_traits(D.RACES, key)), (None, None, 0))
        return (s or r)["traits"][i][1] if r else None
    if kind == "f" and field == "full":
        return (D.FEATS_BY_ID.get(key[2:]) or {}).get("desc")
    if kind == "b" and field == "full":
        feat = (D.BACKGROUNDS_BY_ID.get(key[2:]) or {}).get("feature") or []
        return feat[1] if len(feat) > 1 else None
    if kind == "i":
        return _item_text(_item(key[2:]), field)
    rec, names = _holder(key), _fields_of(key)
    return rec.get(names[field]) or "" if rec and field in names else None


def default(key, field="full"):
    """Справочный текст для «Сбросить»; None — сбрасывать не к чему (своё Мастера)."""
    from turntables import homebrew as HB
    kind = key[:1]
    if kind == "t":
        for r in HB.BASE["race"].values():
            for src in [r] + list(r.get("subraces") or []):
                for t in src.get("traits") or []:
                    if len(t) > 1 and briefs.raw_key(t[0], t[1]) == key:
                        return t[1]
        return None
    if kind in "fb":
        what, rid = _hb(key)
        base = HB.BASE[what].get(rid)
        return (base["desc"] if kind == "f" else (base.get("feature") or ["", ""])[1]) if base else None
    if kind == "i":
        return _item_text(HB.base_view("item", key[2:]), field)
    if kind == "p" and key[2:].startswith("own-"):
        return None
    if CE.changed(key):                         # класс изменён в мастерской: текст лежит в его записи
        return CE.book_text(key)
    return _state["was"].get((key, field), get(key, field))


def fields(key):
    """Поля окна правки: [{id, label, value, default, limit}]; у умений — только полный текст, пересказ добавит briefs."""
    from turntables import own_spells
    out = []
    for f in _fields_of(key):
        value = get(key, f)
        if value is None or f == "higher" and not value and not default(key, f):
            continue
        row = {"id": f, "label": "Описание" if key[:1] == "p" and f == "full" else FIELDS[f], "value": value,
               "default": default(key, f), "limit": (ITEM_LIMITS if key[:1] == "i" else LIMITS).get(f, LIMIT)}
        if f in FACTS:
            row.update(type="comps" if f == "components" else "line", hints=own_spells.HINTS.get(f) or [])
        out.append(row)
    return out


def title(key):
    """(название, откуда) — для ключей, которых нет в списке пересказов."""
    rec = _holder(key) if key[:1] in "npi" else None
    if not rec:
        return None
    if key[:1] == "n":
        return rec["name"], "инфузия изобретателя"
    if key[:1] == "i":
        return rec["name"], "магический предмет"
    return rec["name"], "заговор" if not rec.get("level") else f"заклинание, {rec['level']} круг"


# ---------- правки ----------

def _signature(db):
    rev, n = db.execute("SELECT COALESCE(MAX(rev), 0), COUNT(*) FROM text_edits").fetchone()
    al = db.execute("SELECT COALESCE(MAX(rowid), 0), COUNT(*) FROM brief_alias").fetchone()
    from turntables import class_forge, homebrew, own_spells
    return rev, n, tuple(al), homebrew.version(), own_spells.version(), class_forge.version()      # они подменяют списки целиком — правки кладутся заново


def sync(db):
    """Перед запросом: накладывает правки на списки сервера. Прежние тексты возвращаются на место, затем кладутся новые."""
    sig = _signature(db)
    if sig == _state["sig"]:
        return
    with _lock:
        if sig == _state["sig"]:
            return
        for undo in reversed(_state["undo"]):
            undo()
        undo, edits, back, old = [], {}, {}, {}

        def put(rec, name, value):
            was = rec.get(name)
            rec[name] = value
            undo.append(lambda: rec.__setitem__(name, was))
            return was or ""

        RT.EDITS.clear()
        briefs.set_aliases({r["key"]: r["of"] for r in db.execute("SELECT key, of FROM brief_alias")})
        for r in db.execute("SELECT key, field, text FROM text_edits WHERE text != ''").fetchall():
            key, field, text = r["key"], r["field"], r["text"]
            if key[:1] in "cs":
                at = _feature(key)
                if not at:
                    continue
                rows, i, dom, who = at
                was = rows[i]
                RT.EDITS[(dom, who, was[0], was[1])] = text
                rows[i] = (was[0], was[1], text, *was[3:])
                undo.append(lambda rows=rows, i=i, was=was: rows.__setitem__(i, was))
                back[text] = old[(key, field)] = was[2]
            else:
                rec = _holder(key)
                if not rec:
                    continue
                name = _fields_of(key).get(field)
                if not name:
                    continue
                was = put(rec, name, text)
                old[(key, field)] = was
                if field not in FACTS:
                    back[text] = was
                if field == "duration":
                    put(rec, "concentration", concentrates(text))
            edits[(key, field)] = text
        for key in {k for k, f in edits if f == "components"}:       # материал без «М» не показываем, а вернут «М» — вернётся и он
            rec = _holder(key)
            if "М" not in rec["components"] and rec.get("material"):
                was = put(rec, "material", "")
                old.setdefault((key, "material"), was)
        back.update(_race_originals())
        back.update(CE.originals())
        RT.set_originals(back)
        _state.update(undo=undo, edits=edits, was=old, sig=sig, ver=_state["ver"] + 1, ref={k for k, _f in edits} | _ref_changed())
        from turntables import homebrew
        homebrew._clear_caches()


def _race_originals():
    """Поправленные особенности рас: новый текст → справочный (по названию особенности в той же расе или подрасе)."""
    from turntables import homebrew as HB
    out = {}
    for r in D.RACES:
        base = HB.BASE["race"].get(r["id"]) if r.get("edited") else None
        subs = {s["id"]: s for s in (base or {}).get("subraces") or []}
        for now, was in ([(r, base)] + [(s, subs.get(s["id"])) for s in r.get("subraces") or []]) if base else ():
            old = {t[0]: t[1] for t in (was or {}).get("traits") or [] if len(t) > 1}
            out.update({t[1]: old[t[0]] for t in now.get("traits") or [] if len(t) > 1 and t[0] in old and old[t[0]] != t[1]})
    return out


def _ref_changed():
    """Ключи особенностей рас, черт и предысторий, у которых в правках справочника поменян именно этот текст."""
    from turntables import homebrew as HB
    out = set()
    for r in D.RACES:
        base = HB.BASE["race"].get(r["id"]) if r.get("edited") else None
        if base:
            known = {(t[0], t[1]) for src in [base] + list(base.get("subraces") or []) for t in src.get("traits") or [] if len(t) > 1}
            out |= {briefs.key_trait(t[0], t[1]) for src in [r] + list(r.get("subraces") or [])
                    for t in src.get("traits") or [] if len(t) > 1 and (t[0], t[1]) not in known}
    for kind, recs in (("f", D.FEATS), ("b", D.BACKGROUNDS)):
        for x in recs:
            key = f"{kind}:{x['id']}"
            if x.get("edited") and default(key) is not None and default(key) != get(key):
                out.add(key)
    for rid, x in HB.records("item").items():
        if x.get("edited") and any(default(f"i:{rid}", f) not in (None, get(f"i:{rid}", f)) for f in ITEM):
            out.add(f"i:{rid}")
    return out


def _save_race(db, key, text, uid):
    from turntables import homebrew as HB
    found = _traits(D.RACES, key)
    name = None
    for rid in dict.fromkeys(r["id"] for r, _s, _i in found):
        v = HB.view("race", HB.record("race", rid))
        for r, s, i in found:
            if r["id"] != rid:
                continue
            row = (next(x for x in v["subraces"] if x["id"] == s["id"]) if s else v)["traits"][i]
            row["text"], name = text, row["name"]
        HB.save(db, "race", rid, v, uid)
    new = briefs.raw_key(name, text) if name else key
    if new != key and new not in briefs.registry():
        db.execute("INSERT OR REPLACE INTO brief_alias (key, of) VALUES (?, ?)", (new, key))
    return bool(found)


def save(db, key, field, text, uid):
    """Правка полного текста; пусто или справочный текст — «Сбросить». True — текст на сайте изменился."""
    from turntables import homebrew as HB
    was = get(key, field)
    text = (clean_fact(field, text) if field in FACTS else clean(text)) or default(key, field) or ""
    if was is None or text == was or not text and field not in ("higher", "material"):
        return False
    kind = key[:1]
    from turntables import class_forge
    if kind in "cso" and class_forge.save_text(db, key, text):      # своё умение Мастера: правим саму запись мастерской
        return True
    if kind == "t":
        _save_race(db, key, text, uid)
    elif kind in "fb":
        what, rid = _hb(key)
        v = HB.view(what, HB.record(what, rid))
        if kind == "f":
            v["desc"] = text
        else:
            v["feature"]["text"] = text
        HB.save(db, what, rid, v, uid)
    elif kind == "i":
        if save_item(db, key[2:], {ITEM[field]: text}, uid):
            return False
    elif kind == "p" and key[2:].startswith("own-"):
        row = db.execute("SELECT data FROM own_spells WHERE id = ?", (int(key[6:]),)).fetchone()
        new = {"v": "В" in text, "s": "С" in text, "m": "М" in text} if field == "components" else {SPELL[field]: text}
        if field == "duration":
            new["concentration"] = concentrates(text)
        db.execute("UPDATE own_spells SET data = ?, updated_at = ? WHERE id = ?",
                   (json.dumps(dict(json.loads(row["data"] or "{}"), **new), ensure_ascii=False),
                    datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f"), int(key[6:])))
    else:
        value = "" if text == default(key, field) else text
        db.execute("INSERT INTO text_edits (key, field, text, rev, updated_by, updated_at)"
                   " VALUES (?, ?, ?, (SELECT COALESCE(MAX(rev), 0) + 1 FROM text_edits), ?, ?) ON CONFLICT (key, field) DO UPDATE SET"
                   " text = excluded.text, rev = excluded.rev, updated_by = excluded.updated_by, updated_at = excluded.updated_at",
                   (key, field, value, uid, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
    db.commit()
    HB.sync(db)
    from turntables import own_spells
    own_spells.sync(db)
    sync(db)
    return True


def take_place(db, cid, sid, uid):
    """Правки класса ушли в игру вместе с текстами из формы: карандашные правки этих умений больше не нужны, их текст — в записи мастерской."""
    head = CE.key_of(cid, sid, "", "")[:-1]
    keys = [r["key"] for r in db.execute("SELECT key FROM text_edits WHERE text != '' AND substr(key, 1, ?) = ?", (len(head), head))]
    for key in keys:
        db.execute("UPDATE text_edits SET text = '', rev = (SELECT COALESCE(MAX(rev), 0) + 1 FROM text_edits), updated_by = ?, updated_at = ? WHERE key = ?",
                   (uid, datetime.now().strftime("%Y-%m-%d %H:%M:%S"), key))
    return len(keys)


def install(a):
    app, get_db = a.app, a.get_db
    from flask import request

    @app.before_request
    def full_texts_fresh():
        if request.endpoint != "static":
            sync(get_db())

    app.jinja_env.globals.update(text_changed=changed, text_changed_fields=changed_fields, text_changed_short=changed_short)
    a.full_texts = sys.modules[__name__]
    return a.full_texts


# ---------- вещи: справочник и копии у героев ----------

def item_ref(data):
    """Запись справочника, с которой взята вещь героя, или None (своя вещь, неопознанная)."""
    from turntables import homebrew as HB
    rid = (data.get("mid") or "").split(":")[0] or data.get("srd")
    return None if data.get("unid") or not rid else HB.record("item", rid)


def item_note(rec):
    """Описание, которое вещь уносит с собой в сумку (inventory.catalog_form: длинное остаётся в справочнике)."""
    d = rec.get("desc") or ""
    return d if len(d) <= 1000 else ""


def item_texts(rid):
    """(название, описание в сумке) записи — до правки, чтобы потом разнести новое: spread_item."""
    from turntables import homebrew as HB
    rec = HB.record("item", rid)
    return (rec["name"], item_note(rec)) if rec else None


def spread_item(db, rid, was):
    """Вещь поправили в справочнике — меняем её у героев, в добыче и в лавках. Своё название и свою заметку не трогаем."""
    now = item_texts(rid)
    if not was or not now or was == now:
        return
    for table in ("items", "loot", "shop_goods", "auction_lots"):
        for r in db.execute(f"SELECT id, name, data FROM {table} WHERE data LIKE ?", (f'%"{rid}%',)).fetchall():
            try:
                d = json.loads(r["data"] or "{}")
            except ValueError:
                continue
            for pre in ("", "true_"):           # true_* — настоящее имя и описание неопознанной вещи
                if ((d.get(pre + "mid") or "").split(":")[0] or d.get(pre + "srd")) != rid:
                    continue
                if (d.get(pre + "notes") or "") == was[1] and was[1] != now[1]:
                    d[pre + "notes"] = now[1]
                if pre and d.get("true_name") == was[0]:
                    d["true_name"] = now[0]
            name = now[0] if r["name"] == was[0] and not d.get("unid") else r["name"]
            db.execute(f"UPDATE {table} SET name = ?, data = ? WHERE id = ?", (name, json.dumps(d, ensure_ascii=False), r["id"]))


def save_item(db, rid, new, uid):
    """Название и описание вещи в справочнике и у всех, у кого она есть. Возвращает ошибку или None."""
    from turntables import homebrew as HB
    was = item_texts(rid)
    if not new.get("desc", "-").strip():         # стёрли описание — вернулось справочное, как у умений; у своей вещи останется пустым
        base = HB.BASE["item"].get(rid)
        new = dict(new, desc=HB.view("item", base)["desc"] if base else "")
    v, errs = HB.clean("item", dict(HB.view("item", HB.record("item", rid)), **new), rid)
    if errs:
        return errs[0][1]
    HB.save(db, "item", rid, v, uid)
    HB.sync(db)
    spread_item(db, rid, was)
    db.commit()
    return None


def item_for_all(db, row, data, name, notes, uid):
    """Окно вещи в листе героя, отмечено «менять у всех»: название и описание, взятые из справочника, правим там.
    Своё название и своя заметка героя остаются только у него. Возвращает ошибку или None."""
    rec = item_ref(data)
    if not rec:
        return None
    new = {}
    if row["name"] == rec["name"] and name != row["name"]:
        new["name"] = name
    if item_note(rec) and (data.get("notes") or "") == item_note(rec) and notes and notes != data["notes"]:
        new["desc"] = notes
    return save_item(db, rec["id"], new, uid) if new else None


def spells_json(spells):
    """Список заклинаний для экрана создания героя — с правками Мастера."""
    ids = {k[2:] for k, _f in _state["edits"] if k[:1] == "p"}
    return [dict(sp, **{k: D.SPELLS_BY_ID[sp["id"]][k] for k in (*SPELL.values(), "concentration")}) if sp["id"] in ids else sp for sp in spells]
