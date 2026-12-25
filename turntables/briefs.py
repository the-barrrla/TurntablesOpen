"""Краткие пересказы умений: класс, подкласс, раса, черты, варианты на выбор, предыстория.

Готовые тексты — turntables/briefs_data.py (а без чисел героя — classes_data.BRIEF). Мастер правит любой пересказ
карандашом в листе, в справочнике или в окне «Умения для LSS»: правка лежит в таблице brief_edits и действует у всех
героев, во всех кампаниях; «Сбросить» возвращает готовый текст. В том же окне — полный текст (turntables/full_texts.py). sync(db) перед запросом подхватывает изменения.

Числа героя стоят в тексте в фигурных скобках ({кость вдохновения}, {ХАР}, {Сл}…), их подставляет fill(); язык
скобок описан в briefs_data.py. Без героя (справочник) вместо числа остаются слова.

Ключ пересказа: c:<класс>:<ур>:<умение>, s:<класс>/<подкласс>:<ур>:<умение>, t:<особенность>:<хеш текста>
(одинаковая особенность разных рас правится сразу), f:<черта>, o:<набор>/<вариант>, b:<предыстория>.
"""
import hashlib
import math
import re
import sys
import threading
from datetime import datetime

from turntables import briefs_data as BD
from turntables import class_links
from turntables import class_options as CO
from turntables import classes_data as CD
from turntables import dnd_data as D
from turntables import multiclass as MC

SCHEMA = """
CREATE TABLE IF NOT EXISTS brief_edits (          -- пересказы умений, которые поправил Мастер (turntables/briefs.py)
    key        TEXT PRIMARY KEY,
    text       TEXT NOT NULL DEFAULT '',          -- пусто — «Сбросить»: снова готовый текст
    rev        INTEGER NOT NULL DEFAULT 0,        -- номер правки: по нему sync видит изменения
    updated_by INTEGER,
    updated_at TEXT NOT NULL DEFAULT ''
);
"""
LIMIT = 600             # знаков в пересказе
SHORT = 150             # особенность не длиннее — сама себе пересказ
ABIL = {"СИЛ": "str", "ЛОВ": "dex", "ТЕЛ": "con", "ИНТ": "int", "МДР": "wis", "ХАР": "cha"}
SHORT_OF = {v: k for k, v in ABIL.items()}

_lock = threading.Lock()
_aliases = {}           # поправленная особенность расы → её прежний ключ
_state = {"rev": None, "edits": {}, "reg": None, "reg_of": None}


def _low(s):
    return " ".join(str(s or "").lower().replace("ё", "е").split())


def _squash(s):
    return " ".join(str(s or "").split())


# ---------- ключи ----------

def key_class(cid, sid, lvl, name):
    cid = class_links.HOME.get((cid, sid), cid)         # книжный подкласс у своего класса: текст и правка — книжные
    return f"s:{cid}/{sid}:{lvl}:{name}" if sid else f"c:{cid}:{lvl}:{name}"


def raw_key(name, text):
    return f"t:{name}:{hashlib.sha1((name + '|' + _squash(text)).encode()).hexdigest()[:8]}"


def key_trait(name, text):
    """Ключ особенности; у поправленной Мастером (turntables/full_texts.py) — прежний."""
    k = raw_key(name, text)
    return _aliases.get(k, k)


def set_aliases(m):
    global _aliases
    if m != _aliases:
        _aliases, _state["reg_of"] = m, None


def key_feat(fid):
    return f"f:{fid}"


def key_option(set_id, x):
    return f"o:{set_id}/{x}"


def key_background(bid):
    return f"b:{bid}"


# ---------- готовые тексты ----------

def cut(text):
    """Начало длинного текста, для которого пересказа ещё нет (своя раса, своя черта): целые предложения."""
    text = _squash(re.sub(r"[*_#>|]+", "", str(text or "")))
    if len(text) <= SHORT:
        return text
    out = ""
    for s in re.split(r"(?<=[.!?])\s+", text):
        if out and len(out) + len(s) + 1 > SHORT:
            break
        out = (out + " " + s).strip()
    return out if len(out) <= SHORT * 1.4 else out[:SHORT].rsplit(" ", 1)[0].rstrip(",:;—- ") + "…"


def _race_sources():
    for r in D.RACES:
        yield r["name"], r
        for s in r.get("subraces") or []:
            yield f"{r['name']}/{s['name']}", s


def _trait_default(name, body):
    """Пересказ особенности, для которой хватает правила: тёмное зрение, заклинания метки; остальное — сам текст."""
    if name == "Тёмное зрение":
        m = re.search(r"(\d+)\s*(?:фут|фт)", str(body))
        if m:
            return f"В темноте видите на {m.group(1)} фт."
    if name == "Заклинания метки":
        found = re.findall(r"«([^»]+)»", str(body))
        if found:
            return "В списке заклинаний класса ещё: " + ", ".join(x[:1].lower() + x[1:] for x in found) + "."
    return cut(body)


# особенность справочника → её пересказ: по тексту, поэтому у своей копии расы он тот же
TRAITS = {key_trait(t[0], t[1]): BD.RACE[(label, t[0])] for label, src in _race_sources() for t in src.get("traits") or []
          if (label, t[0]) in BD.RACE}
FEAT_DESC = {f["id"]: _squash(f.get("desc")) for f in D.FEATS}


def _feat_default(f):
    like = f.get("like")
    if f["id"] in BD.FEAT:
        return BD.FEAT[f["id"]]
    return BD.FEAT[like] if like in BD.FEAT and FEAT_DESC.get(like) == _squash(f.get("desc")) else cut(f.get("desc"))


def _build():
    from turntables import class_edits as CE
    reg = {}

    def put(key, name, where, tpl, plain=None):
        reg.setdefault(key, {"key": key, "name": name, "where": where, "tpl": tpl, "plain": plain})

    cls = {c["id"]: c for c in D.CLASSES}
    for (cid, sid, lvl, name), brief in CD.BRIEF.items():
        c = cls.get(cid) or {}
        sub = next((s["name"] for s in c.get("subclasses") or [] if s["id"] == sid), "") if sid else ""
        own = None if CE.fresh(cid, sid, lvl, name) else BD.CLASS.get((f"{cid}/{sid}:{lvl}" if sid else f"{cid}:{lvl}", name))
        put(key_class(cid, sid, lvl, name), name, f"{sub or c.get('name', '')}, {lvl} уровень", own or brief, brief)
    for label, src in _race_sources():
        for t in src.get("traits") or []:
            k = key_trait(t[0], t[1])
            put(k, t[0], label.replace("/", ", "), TRAITS.get(k) or _trait_default(t[0], t[1]))
    for f in D.FEATS:
        put(key_feat(f["id"]), f["name"], "черта", _feat_default(f))
    for set_id, spec in CO.OPTIONS.items():
        for it in spec.get("items") or [] if spec.get("type") == "opt" else []:
            put(key_option(set_id, it["id"]), it["name"], spec["name"], BD.OPTION.get(f"{set_id}/{it['id']}") or cut(it.get("desc")))
    same = {_squash(b["feature"][1]): BD.BACKGROUND[b["id"]] for b in D.BACKGROUNDS if b["id"] in BD.BACKGROUND and b.get("feature")}
    for b in D.BACKGROUNDS:
        feat = b.get("feature")
        if isinstance(feat, (list, tuple)) and len(feat) >= 2 and feat[0]:
            tpl = BD.BACKGROUND.get(b["id"]) or same.get(_squash(feat[1]))       # у шпиона то же умение, что у преступника
            put(key_background(b["id"]), feat[0], f"предыстория «{b['name']}»", tpl or cut(feat[1]))
    return reg


def registry():
    """{ключ: {name, where, tpl — готовый текст, plain — он же без чисел героя}}; пересобирается после правок справочника."""
    from turntables import full_texts
    of = (id(D.RACES), id(D.FEATS), id(D.BACKGROUNDS), full_texts.version())      # homebrew.sync подменяет эти списки целиком
    if _state["reg_of"] != of:
        _state["reg"], _state["reg_of"] = _build(), of
    return _state["reg"]


def edited(key):
    return key in _state["edits"]


def edits():
    return list(_state["edits"])


def template(key):
    """Текст с фигурными скобками: правка Мастера или готовый."""
    return _state["edits"].get(key) or (registry().get(key) or {}).get("tpl") or ""


def text(key, nums=None):
    """Пересказ для показа: с числами героя, а без героя — словами."""
    if nums is None and not edited(key):
        plain = (registry().get(key) or {}).get("plain")
        if plain is not None:
            return plain
    return fill(template(key), nums)


# ---------- числа героя ----------

def numbers(calc):
    """Числа героя для fill()."""
    if not calc:
        return None
    lvl = int(calc.get("level") or 1)
    score = {a["id"]: a["score"] for a in calc["abilities"]}
    mods = {a: D.mod(score.get(a, 10)) for a in SHORT_OF}
    names = {}
    for c in reversed(MC.of_calc(calc)):          # у мультикласса — числа всех классов, при совпадении названий — первого
        names.update({_low(n): v for n, v in CD.scaling(c["id"], c["sub"] or None, c["level"], mods, MC.hero_level(calc))})
    names["кость превосходства"] = (names.get("кости превосходства") or "× к6").split("× ")[-1]
    spell = calc.get("spell") or calc.get("race_spell") or {}
    return {"lvl": lvl, "prof": int(calc.get("prof_n") or 2 + (lvl - 1) // 4), "mods": mods, "names": names,
            "dc": spell.get("dc"), "atk": spell.get("attack")}


def with_feat(nums, feat, calc):
    """Те же числа, но {Сл черты} — от характеристики этой черты."""
    return dict(nums, feat=D.feat_ability(feat, calc.get("chosen"), nums["mods"])) if nums and feat else nums


_NAMES = None


def known_names():
    """Названия всех «Чисел по уровню» — чтобы отличить их в тексте от опечатки."""
    global _NAMES
    if _NAMES is None:
        subs = {c["id"]: [None] + [s["id"] for s in c.get("subclasses") or []] for c in D.CLASSES}
        _NAMES = {_low(n): n for c, ss in subs.items() for s in ss for n, _v in CD.scaling(c, s, 20, {a: 0 for a in SHORT_OF})}
        _NAMES["кость превосходства"] = "Кость превосходства"
    return _NAMES


_TOKEN = re.compile(r"\s*(\d+|СИЛ|ЛОВ|ТЕЛ|ИНТ|МДР|ХАР|мастерство|уровень|[+\-−*×/])", re.I)


def _expr(s, nums):
    """«уровень / 2 + ХАР мин 1» → число (nums) или слова (без героя); None — не выражение."""
    m = re.match(r"^(.*?)(\s+вверх)?(?:\s+мин\s+(\d+))?(\s+вверх)?$", s.strip(), re.I)
    body, up, low = m.group(1), bool(m.group(2) or m.group(4)), m.group(3)
    toks, pos = [], 0
    while pos < len(body.rstrip()):
        t = _TOKEN.match(body, pos)
        if not t:
            return None
        toks.append(t.group(1))
        pos = t.end()
    if not toks or len(toks) % 2 == 0 or any((x in "+-−*×/") != bool(i % 2) for i, x in enumerate(toks)):
        return None
    if nums is None:
        if toks == ["1"] or len(toks) == 1 and toks[0].isdigit():
            return toks[0]
        words = {"мастерство": "бонус мастерства", "уровень": "ваш уровень"}
        if len(toks) == 3 and toks[1] in "*×" and toks[2].isdigit():
            toks = [toks[2], "×", toks[0]]
        out = " ".join({"*": "×", "-": "−"}.get(x) or words.get(x.lower()) or (x.upper() if x.upper() in ABIL else x) for x in toks)
        out = out.replace("ваш уровень / 2", "половина уровня").replace("бонус мастерства / 2", "половина бонуса мастерства")
        return out + (f" (минимум {low})" if low else "")

    def val(x):
        return nums["mods"][ABIL[x.upper()]] if x.upper() in ABIL else nums["prof"] if x.lower() == "мастерство" \
            else nums["lvl"] if x.lower() == "уровень" else int(x)
    terms, sign, cur = [], 1, val(toks[0])
    for op, x in zip(toks[1::2], toks[2::2]):
        v = val(x)
        if op in "*×":
            cur *= v
        elif op == "/":
            cur = math.ceil(cur / v) if up else math.floor(cur / v)
        else:
            terms.append(sign * cur)
            sign, cur = 1 if op == "+" else -1, v
    n = sum(terms) + sign * cur
    return max(n, int(low)) if low else n


def _times(n):
    return "раз" if n == 1 else f"{n} раза" if n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14) else f"{n} раз"


def _split(s, sep="|"):
    """Делит по sep, не заходя внутрь вложенных скобок."""
    out, depth, cur = [], 0, ""
    for ch in s:
        depth += (ch == "{") - (ch == "}")
        if ch == sep and not depth:
            out.append(cur)
            cur = ""
        else:
            cur += ch
    return out + [cur]


def _ladder(parts, nums, show):
    """«2к6|6:3к6|11:4к6»: значение по уровню героя, без героя — все ступени."""
    steps = [(int(m.group(1)), m.group(2)) for p in parts[1:] for m in [re.match(r"^(\d+):(.*)$", p, re.S)] if m]
    if not steps:
        return show(parts[0])
    if nums is not None:
        return show(([parts[0]] + [t for lv, t in steps if nums["lvl"] >= lv])[-1])
    if not parts[0]:
        return "".join(f"{show(t)} (с {lv} ур.)" for lv, t in steps)
    return show(parts[0]) + " (" + ", ".join(f"{show(t)} с {lv} ур." for lv, t in steps) + ")"


def _token(s, nums):
    s = s.strip("\n")
    times = re.match(r"^\s*раз\s+(.*)$", s, re.S)
    if times:
        def show(x):
            n = _expr(_fill(x, nums), nums)
            if n is None:
                return "раз"
            if nums is None and not str(n).isdigit():
                base = re.sub(r"^бонус мастерства", "бонусу мастерства", str(n))
                base = re.sub(r"^половина", "половине", re.sub(r"^(СИЛ|ЛОВ|ТЕЛ|ИНТ|МДР|ХАР)\b", r"модификатору \1", base))
                return f"число раз, равное {base},"
            return _times(max(1, int(n)))
        return _ladder(_split(times.group(1)), nums, show)
    parts = _split(s)
    if len(parts) > 1 and all(re.match(r"^\d+:", p) for p in parts[1:]):
        return _ladder(parts, nums, lambda x: _fill(x, nums))
    name = _low(s)
    if nums is not None and name in nums["names"]:
        return nums["names"][name]
    if name in known_names():
        return known_names()[name][:1].lower() + known_names()[name][1:]
    if name == "сл":
        return f"Сл {nums['dc']}" if nums and nums.get("dc") else "Сл ваших заклинаний"
    if name == "атака":
        return str(nums["atk"]) if nums and nums.get("atk") else "с бонусом атаки заклинаний"
    dc = re.match(r"^сл\s+(.+)$", name)
    if dc:
        if dc.group(1) == "черты":
            if nums is None:
                return "Сл 8 + мастерство + характеристика черты"
            return f"Сл {8 + nums['prof'] + (nums['mods'][nums['feat']] if nums.get('feat') else max(nums['mods'].values()))}"
        abils = [ABIL[x.upper()] for x in dc.group(1).split() if x.upper() in ABIL]
        if abils and len(abils) == len(dc.group(1).split()):
            if nums is None:
                return "Сл 8 + мастерство + " + " или ".join(SHORT_OF[a] for a in abils)
            return f"Сл {8 + nums['prof'] + max(nums['mods'][a] for a in abils)}"
    n = _expr(s, nums)
    return _fill(s, nums) if n is None else str(n)      # незнакомое слово остаётся словом


def _fill(s, nums):
    out, i = "", 0
    while i < len(s):
        if s[i] != "{":
            out += s[i]
            i += 1
            continue
        depth, j = 1, i + 1
        while j < len(s) and depth:
            depth += (s[j] == "{") - (s[j] == "}")
            j += 1
        if depth:                       # скобку не закрыли
            out += s[i + 1:]
            break
        tok = _token(s[i + 1:j - 1], nums)
        if re.match(r"\s*раз\s", s[i + 1:j - 1]) and re.search(r"(^|[.!?] )$", out):       # «…в 30 фт. {раз МДР} за долгий отдых»
            tok = tok[:1].upper() + tok[1:]
        out += tok
        i = j
    return out


# слово после числа: 1, 2–4 и «до 1»; само слово — для 5 и больше
_WORDS = {
    "временных хитов": ("временный хит", "временных хита", "временного хита"), "хитов": ("хит", "хита", "хита"),
    "костей": ("кость", "кости", "кости"), "существ": ("существо", "существа", "существа"), "заклинаний": ("заклинание", "заклинания", "заклинания"),
    "существами": ("существом", "существами", "существами"), "союзникам": ("союзнику", "союзникам", "союзнику"),
    "слушателей": ("слушатель", "слушателя", "слушателя"), "предметов": ("предмет", "предмета", "предмета"), "рун": ("руна", "руны", "руны"),
    "доз": ("доза", "дозы", "дозы"), "угощений": ("угощение", "угощения", "угощения"), "кругов": ("круг", "круга", "круга"),
    "всплесков": ("всплеск", "всплеска", "всплеска"), "союзников": ("союзник", "союзника", "союзника"),
}
_COUNT = re.compile(r"(до |не меньше |больше |меньше |[+\-−×*кК] ?|\d)?(?<!\d)(\d+) (" + "|".join(sorted(_WORDS, key=len, reverse=True)) + r")\b")


def _agree(m):
    pre, n, word = m.group(1) or "", int(m.group(2)), m.group(3)
    one, few, gen = _WORDS[word]
    if pre and not pre[0].isalpha() or pre in ("к", "К", "к ", "К "):
        return m.group(0)                # «1к6 + 3 временных хитов» — это уже сумма
    if n % 10 == 1 and n % 100 != 11:
        word = gen if pre else one
    elif n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14) and not pre:
        word = few
    return f"{pre}{n} {word}"


def fill(tpl, nums=None):
    """Пересказ с подставленными числами героя (nums — numbers(calc)); без героя — словами."""
    s = _fill(str(tpl or ""), nums)
    s = re.sub(r"\+\s*\+", "+", s)
    s = re.sub(r"\+ -(\d)", r"- \1", s)
    s = re.sub(r"\+-(\d)", r"-\1", s)
    s = re.sub(r" [+−-] 0(?![\dк])", "", s)
    s = _COUNT.sub(_agree, s)
    s = re.sub(r"(?<!\.)\.\.(?!\.)", ".", s)
    s = re.sub(r"(^|[.!?] )([а-яё])", lambda m: m.group(1) + m.group(2).upper() if not re.search(r"(фт|ур|зм|ч|мин)\. $", s[:m.start(2)]) else m.group(0), s)
    return _squash(s)


def tokens(nums=None, cid=None):
    """Кнопки «Вставить число героя»: [{"t": что вставить, "v": значение у героя}]; cid — класс, когда героя нет."""
    out = []
    if nums is not None:
        names = [(known_names().get(k) or k, v) for k, v in nums["names"].items()
                 if k != "кость превосходства" or "кости превосходства" in nums["names"]]      # к6 есть у каждого только на случай черты
    else:
        subs = [None] + [s["id"] for s in (D.CLASSES_BY_ID.get(cid) or {}).get("subclasses") or []] if cid else []
        names = [(n, "") for n in dict.fromkeys(n for s in subs for n, _v in CD.scaling(cid, s, 20, {a: 0 for a in SHORT_OF}))]
    if not cid or nums is not None or cid in CD.CANTRIPS or cid in CD.KNOWN_REGULAR or cid in D.PREPARED_CLASSES:
        out += [{"t": "Сл", "v": str((nums or {}).get("dc") or "")}, {"t": "атака", "v": str((nums or {}).get("atk") or "")}]
    out += [{"t": k, "v": D.fmt_mod(nums["mods"][a]) if nums else ""} for k, a in ABIL.items()]
    out += [{"t": "мастерство", "v": f"+{nums['prof']}" if nums else ""}, {"t": "уровень", "v": str(nums["lvl"]) if nums else ""}]
    skip = ("Бонус мастерства",)
    mine = [{"t": n[:1].lower() + n[1:], "v": v} for n, v in names if n not in skip and "(" not in n and ":" not in n and len(v) <= 40]
    return [x for x in mine if x["v"] or nums is None] + [x for x in out if x["v"] or nums is None]


# ---------- «сколько раз» рядом со счётчиком ----------

_REST = r"за (?:короткий|долгий)(?: или долгий)? отдых(?: или бой)?"
_USES = re.compile(r"(?:(?<=^)|(?<=[.!?] ))(?:[\w+/]+ ){0,4}?(?:раза?|костей|кости) " + _REST + r"(?:\.|$|(?=, ещё — ))", re.I)
_USES_IN = re.compile(r"(?:, | \()(?:[\w+]+ ){0,2}?раза? " + _REST + r"\)?(?=[.;]|$)", re.I)


def drop_uses(s):
    """Убирает «Раз за долгий отдых»: рядом стоит счётчик, он говорит то же самое."""
    s = _USES.sub("", s)
    s = _USES_IN.sub(lambda m: "" if m.group(0).startswith(", ") or m.group(0).endswith(")") else m.group(0), s)
    s = re.sub(r"(^|[.!?] )\s*, ещё — ", r"\1Ещё — ", s)
    return _squash(s)


# ---------- правки Мастера ----------

def sync(db):
    rev = db.execute("SELECT COALESCE(MAX(rev), 0) FROM brief_edits").fetchone()[0]
    if rev == _state["rev"]:
        return
    with _lock:
        _state["edits"] = {r["key"]: r["text"] for r in db.execute("SELECT key, text FROM brief_edits WHERE text != ''")}
        _state["rev"] = rev


def save(db, key, value, uid):
    """Правка пересказа; пусто или готовый текст — «Сбросить»."""
    value = _squash(value)[:LIMIT]
    if value == _squash((registry().get(key) or {}).get("tpl")):
        value = ""
    db.execute("INSERT INTO brief_edits (key, text, rev, updated_by, updated_at) VALUES (?, ?, (SELECT COALESCE(MAX(rev), 0) + 1 FROM brief_edits), ?, ?)"
               " ON CONFLICT (key) DO UPDATE SET text = excluded.text, rev = excluded.rev, updated_by = excluded.updated_by, updated_at = excluded.updated_at",
               (key, value, uid, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
    db.commit()
    sync(db)


def install(a):
    app, get_db = a.app, a.get_db
    from flask import abort, jsonify, request

    from turntables import full_texts as FT, lss_skills

    @app.before_request
    def briefs_fresh():
        if request.endpoint != "static":
            sync(get_db())

    def hero_nums(cid, key):
        """Числа героя, в чьём листе открыли карандаш; черта — со своей характеристикой."""
        if not cid:
            return None
        ch = a.get_character(cid)
        if not a.sees_all(ch):
            abort(403)
        nums = numbers(ch["calc"])
        feat = next((f for f in ch["calc"].get("feats") or [] if key == key_feat(f["id"])), None)
        return with_feat(nums, feat, ch["calc"])

    def answer(key, nums):
        full = text(key, nums)
        return {"key": key, "text": full, "short": drop_uses(full), "tpl": template(key), "edited": edited(key)}

    @app.route("/brief", methods=["GET", "POST"])
    @a.admin_required
    def brief_edit():
        """Карандаш: GET — что править, POST — сохранить (пусто — сбросить). char — герой, чьи числа показать."""
        key = request.values.get("key") or ""
        rec, other = registry().get(key), FT.title(key)       # other — инфузия или заклинание: пересказа с числами у них нет
        if not rec and not other:
            abort(404)
        nums = hero_nums(request.values.get("char", type=int), key) if rec else None
        if request.method == "POST":
            uid = a.current_user()["id"]
            full = [f for f in FT.FIELDS if f in request.form and FT.save(get_db(), key, f, request.form[f], uid)]
            if rec and "text" in request.form:
                save(get_db(), key, request.form.get("text"), uid)
            return jsonify(dict(answer(key, nums) if rec else {"key": key}, full=bool(full), changed=FT.changed(key)))
        rows, mark = FT.fields(key), FT.changed(key)
        if not rec:
            return jsonify({"key": key, "name": other[0], "where": other[1], "fields": rows, "changed": mark})
        cid = re.match(r"^[cs]:([a-z]+)", key)
        out = dict(answer(key, nums), name=rec["name"], where=rec["where"], default=rec["tpl"], limit=LIMIT,
                   tokens=tokens(nums, cid.group(1) if cid else None))
        if key[:1] == "t" and not lss_skills.has_brief(rec["name"]):      # возраст, размер, языки: пересказа на листах нет
            return jsonify({"key": key, "name": rec["name"], "where": rec["where"], "fields": rows, "changed": mark})
        return jsonify(dict(out, changed=mark, fields=[{"id": "text", "label": "Кратко", "value": out["tpl"], "default": rec["tpl"], "limit": LIMIT}] + rows))

    @app.route("/brief/preview", methods=["POST"])
    @a.admin_required
    def brief_preview():
        nums = hero_nums(request.form.get("char", type=int), request.form.get("key") or "")
        return jsonify({"text": fill((request.form.get("text") or "")[:LIMIT], nums)})

    app.jinja_env.globals.update(brief_text=text, brief_edited=edited, brief_key_trait=key_trait, brief_key_feat=key_feat,
                                 brief_key_option=key_option, brief_key_background=key_background,
                                 brief_known=lambda key: key in registry() or bool(FT.title(key)))
    a.briefs = sys.modules[__name__]
    return a.briefs
