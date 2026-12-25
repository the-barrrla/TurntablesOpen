"""Ссылки в текстах сайта на справочник: заклинания, классы и подклассы, расы, существа бестиария.

Где: описания заклинаний (фильтр spell_desc), умения классов и подклассов, черты, предыстории, варианты умений и
ширма (turntables/rules_text.render с links=…), черты рас, предметы и статблоки (фильтр reflinks), лист героя (фильтр
rules_links в rules_block с links=ref_own(calc): на свой класс, подкласс и расу героя не ссылаемся; ссылка открывает
окно поверх листа — static/ref-peek.js), экран создания героя (описания собирает браузер — места ссылок берёт с
/ref/links.json, item_links; окно то же). Окно повышения уровня — без ссылок: тексты там внутри <label> выбора.

Главное — ссылки обдуманные: лучше пропустить упоминание, чем сослаться не туда. Правила:
1. «русское название [english]» — точная ссылка на заклинание или существо: так размечено почти всё в описаниях
   заклинаний, умениях классов и статблоках. Английское название однозначно, поэтому «свет [light]» и «щит [shield]»
   — ссылки, а просто «свет» или «щит» в тексте — нет.
2. Заклинание без скобок — только в кавычках («огненный шар» у палочки) или многословное сразу после слов
   «заклинание», «заговор» («заклинанием волшебный замок»). Общие слова («Свет», «Щит», «Тьма», «Знак»…, STOP_SPELLS)
   и названия, которые на сайте значат ещё что-то (умение монаха «Дыхание дракона», доспех «Щит», черта, состояние,
   существо…), — только как «заклинание «…»».
3. Класс — только когда ясно, что речь о классе: «уровень колдуна», «в классе волшебника», «список заклинаний жреца»,
   «заговоры барда», «таблица «Бард»» (и перечисление за ним: «заклинаний барда, друида или жреца»). Просто «воин»,
   «плут», «монах», «волшебник» в обычном значении не ссылаются никогда.
4. Подкласс — по собственному названию с заглавной буквы, если оно само говорит, что это подкласс («Домен жизни»,
   «Клятвы мести», «Пути тени», «Школа воплощения»), или в кавычках после «архетип», «подкласс», «традиция»,
   «покровитель», «происхождение», «специализация» («архетип следопыта «повелитель зверей»»). Однословные («Вор»,
   «Нежить», «Исчадие», «Чемпион») и «Дикая магия» (это и таблица варвара) — только так.
5. Раса — в кавычках («Эльф»), после слова «раса» и в ячейке таблицы рас (таблица заклинания «Реинкарнация»).
   «Человек», «Кованый», «Манекен», «Кенку» — только после слова «раса».
6. Существо — только по английскому названию в скобках и только Мастеру: бестиарий закрыт игрокам, поэтому игрок видит
   название обычным текстом и не уходит на закрытую страницу. Скрытые Мастером записи справочника (hidden) игроку
   не ссылаются; черновики своих заклинаний в общий список не попадают и не ссылаются вовсе.

Своё название текста: если вещь или умение само определяет свойство с тем же именем («Раскат грома. Вы можете
действием…» у посоха), упоминание «Раскат грома» в этом тексте — о свойстве, а не о заговоре; такие слова не ссылаются.

Общее: страница не ссылается сама на себя (here — что открыто сейчас); в абзаце одно название — одна ссылка, повторы
остаются текстом; работаем с текстом абзаца, поэтому заголовки, жирные начала абзацев, кнопки, поля и готовые ссылки
не трогаются. На телевизоре и при печати ссылок нет (on=False).
"""
import re
from urllib.parse import quote

from flask import has_request_context, jsonify, request, url_for
from jinja2 import pass_context
from markupsafe import Markup, escape

from turntables import bestiary as B
from turntables import class_options as CO
from turntables import classes_data as CD
from turntables import dnd_data as D
from turntables import inventory as I
from turntables import multiclass
from turntables import rules_screen as RS
from turntables import rules_text
from turntables import subclasses_data as SD

# Однословные заклинания — обычные слова: даже в кавычках ссылка только после «заклинание»/«заговор».
STOP_SPELLS = {
    "свет", "тьма", "щит", "знак", "образ", "общение", "языки", "дружба", "паук", "прыжок", "тишина", "сообщение",
    "послание", "указание", "обет", "подмога", "сопротивление", "проклятие", "поражение", "распад", "двойник", "шипы",
    "ужас", "убежище", "врата", "дубинка", "фокусы", "церемония", "рассвет", "шквал", "смерч", "метель", "цунами",
    "водоворот", "мираж", "лабиринт", "силок", "катапульта", "героизм", "регенерация", "изгнание", "гадание",
    "наблюдение", "маскировка", "изоляция", "стражи", "запрет", "отражения", "подобие", "проекция", "сотворение",
}
# Расы — обычные слова или существа: только после слова «раса».
STOP_RACES = {"человек", "кованый", "манекен", "кенку"}
# Головные слова подклассов, по которым название с заглавной само говорит, что это подкласс, — с падежами.
SUB_HEADS = {
    "Путь": ("Путь", "Пути", "Путём", "Путем"), "Коллегия": ("Коллегия", "Коллегии", "Коллегию", "Коллегией"),
    "Домен": ("Домен", "Домена", "Домену", "Доменом", "Домене"), "Круг": ("Круг", "Круга", "Кругу", "Кругом", "Круге"),
    "Клятва": ("Клятва", "Клятвы", "Клятве", "Клятву", "Клятвой"), "Школа": ("Школа", "Школы", "Школе", "Школу", "Школой"),
    "Орден": ("Орден", "Ордена", "Ордену", "Орденом", "Ордене"), "Магия": ("Магия", "Магии", "Магию", "Магией"),
    "Наследие": ("Наследие", "Наследия", "Наследию", "Наследием"),
}
# Опечатки в английских названиях исходных текстов
EN_FIX = {"evard's black tentackles": "evard's black tentacles", "dissonant whisper": "dissonant whispers"}
_LOOKALIKE = str.maketrans("аеосрхуАЕОСРХКМТВН", "aeocpxyAEOCPXKMTBH")      # кириллица в английском: «Оtiluke’s»

_W = r"[\w’'/-]"
_BRACKET = re.compile(r"\[([^\]\n]{2,80})\]")
_WORDS = r"((?:" + _W + r"+[  ]+){%d})$"           # последние N слов перед скобкой
_QUOTE = re.compile(r"«([^«»\n]{2,60})»")
_LOCAL = re.compile(r"^(?:\*\*)?([А-ЯЁA-Z][^.\n«»*\[\]]{1,40}?)\.(?:\*\*)?(?:\s|$)", re.M)   # «Раскат грома. …»
_KIND_WORD = re.compile(r"(?<![\w-])(?:заклинани[еяюйи]\w*|заговор\w*)\s+")
_CTX = {
    "spell": re.compile(r"(?:заклинани\w*|заговор\w*)\s*$"),
    "class": re.compile(r"(?:класс\w*|таблиц\w*)\s*$"),
    "race": re.compile(r"(?<![\w-])рас(?:а|ы|е|у|ой)\s*$"),
    "sub": re.compile(r"(?:архетип|подкласс|традици|покровител|происхождени|специализаци)\w*(?:\s+[\w-]+){0,2}\s*$"),
}
_CLASS_CTX = (r"(?<![\w-])(?:класс(?:а|е|ом|у|ы|ов|ах)?|уровень|уровн(?:я|ю|ем|е|и|ей|ям|ями|ях)|"
              r"заклинани(?:е|я|ю|ем|и|й|ям|ями|ях)|заговор(?:а|у|ом|е|ы|ов|ам|ами|ах)?)\s+(?:в\s+классе\s+)?")
_TITLE = {"spell": "Заклинание", "class": "Класс", "sub": "Подкласс", "race": "Раса", "monster": "Бестиарий"}

_is_gm = None          # install(): кто смотрит — Мастер ли (a.is_admin)


def norm(s):
    return " ".join(str(s or "").replace("ё", "е").replace("Ё", "Е").lower().split())


def _low(s):
    """Строка в нижнем регистре и без «ё» той же длины — позиции совпадают с исходной."""
    return "".join(c.lower() if len(c.lower()) == 1 else c for c in s).replace("ё", "е")


def en_key(s):
    s = str(s or "").strip().replace("’", "'").replace("`", "'").replace("\ufffd", "'")
    if re.search(r"[A-Za-z]", s):
        s = s.translate(_LOOKALIKE)
    s = " ".join(s.lower().split())
    return EN_FIX.get(s, s)


def noun_forms(word):
    """Падежи существительного мужского рода (названия классов): единственное и множественное число."""
    w = word.lower()
    if w.endswith("ь"):
        return {w[:-1] + e for e in ("ь", "я", "ю", "ем", "е", "и", "ей", "ям", "ями", "ях")}
    if w.endswith("й"):
        return {w[:-1] + e for e in ("й", "я", "ю", "ем", "е", "и", "ев", "ям", "ями", "ях")}
    pl = "и" if w[-1] in "кгхжшчщ" else "ы"
    gpl = "ей" if w[-1] in "жшчщ" else "ов"
    return {w + e for e in ("", "а", "у", "ом", "е", pl, gpl, "ам", "ами", "ах")}


def _alt(words):
    return "|".join(re.escape(w) for w in sorted(set(words), key=len, reverse=True))


# --------------------------------------------------------------------------------------------------------------
# Словарь названий: собирается заново, когда справочник меняется (свои заклинания, правки Мастера)
# --------------------------------------------------------------------------------------------------------------
_cache = {"key": None, "idx": None}


def _sources():
    return (D.SPELLS, D.SPELLS_BY_EN, D.RACES, D.CLASSES, SD.SUBCLASSES, B.SRD_BY_EN, D.FEATS)


def index():
    key = tuple(id(x) for x in _sources())
    if _cache["key"] != key:
        _cache["idx"], _cache["key"] = _build(), key
    return _cache["idx"]


def _build():
    spells = {}
    for sp in D.SPELLS:                     # только готовые: черновики своих заклинаний сюда не попадают
        spells.setdefault(norm(sp["name"]), sp)
    classes = {c["id"]: c for c in D.CLASSES}
    subs = {}
    for cid, lst in SD.SUBCLASSES.items():
        for s in lst:
            subs[f"{cid}/{s['id']}"] = dict(s, cid=cid)
    # архетипы homebrew по умолчанию выключены: их названия не отнимают ссылки у книжных и сами ссылками не становятся
    book_subs = {key: s for key, s in subs.items() if not s.get("hb")}
    races = {r["id"]: r for r in D.RACES}

    # Все названия сайта и что они значат: совпадение с названием другого вида — повод не ссылаться без явного слова
    pool = {}

    def put(name, kind):
        if name:
            pool.setdefault(norm(name), set()).add(kind)
    for n in spells:
        put(n, "spell")
    for c in D.CLASSES:
        put(c["name"], "class")
        put(c.get("subclass_label"), "label")
    for s in book_subs.values():
        put(s["name"], "sub")
        for f in s.get("features") or []:
            put(f[1], "feature")
    for lst in CD.FEATURES.values():
        for f in lst:
            put(f[1], "feature")
    for r in D.RACES:
        put(r["name"], "race")
        for t in r.get("traits") or []:
            put(t[0], "trait")
        for s in r.get("subraces") or []:
            put(s["name"], "subrace")
    for m in B.SRD:
        put(m["name"], "monster")
        for part in ("traits", "actions", "reactions", "legendary"):
            for t in m.get(part) or []:
                put(t.get("n"), "mtrait")
    for key, spec in CO.OPTIONS.items():
        if key.startswith("hb_"):
            continue
        for it in spec.get("items") or []:
            put(it.get("name"), "option")
    for lst in (I.WEAPONS, I.ARMOR, I.GEAR):
        for e in (lst.values() if isinstance(lst, dict) else lst):
            put(e.get("name"), "item")
    for c in D.CONDITIONS:
        put(c["name"], "cond")
    for t in RS.GLOSSARY:
        put(t["term"], "gloss")
    for f in D.FEATS:
        put(f["name"], "feat")
    for b in D.BACKGROUNDS:
        put(b["name"], "bg")

    def ambiguous(name, kind):
        return bool(pool.get(norm(name), set()) - {kind})

    quoted = {}                             # «название» → [цель]
    for n, sp in spells.items():
        quoted.setdefault(n, []).append(("spell", sp["id"]))
    for c in D.CLASSES:
        quoted.setdefault(norm(c["name"]), []).append(("class", c["id"]))
    for key, s in book_subs.items():
        quoted.setdefault(norm(s["name"]), []).append(("sub", key))
    for r in D.RACES:
        quoted.setdefault(norm(r["name"]), []).append(("race", r["id"]))

    multi = {}                              # многословные заклинания по первому слову — после «заклинание»
    for n, sp in spells.items():
        if " " in n:
            multi.setdefault(n.split()[0], []).append((n, sp["id"]))
    for v in multi.values():
        v.sort(key=lambda x: -len(x[0]))

    class_form = {}
    for c in D.CLASSES:
        for f in noun_forms(c["name"]):
            class_form[f] = c["id"]
    forms = _alt(class_form)
    class_rx = re.compile(_CLASS_CTX + r"(" + forms + r")(?![\w-])")
    class_more = re.compile(r"(?:\s*,\s*|\s+(?:и|или)\s+)(" + forms + r")(?![\w-])")

    sub_form = {}                           # «Пути тени» → подкласс (с заглавной, головное слово — с падежами)
    for key, s in book_subs.items():
        head, _, rest = s["name"].partition(" ")
        if rest and head in SUB_HEADS and not ambiguous(s["name"], "sub"):
            for h in SUB_HEADS[head]:
                sub_form[h + " " + rest] = key
    sub_rx = re.compile(r"(?<![\w-])(" + _alt(sub_form) + r")(?![\w-])") if sub_form else None

    race_name = {norm(r["name"]): r["id"] for r in D.RACES}
    race_rx = re.compile(r"(?<![\w-])рас(?:а|ы|е|у|ой)\s+(" + _alt(race_name) + r")(?![\w-])")
    race_cell = re.compile(r"(?:(?<=\t)|^)(" + _alt(r["name"] for r in D.RACES) + r")(?=,|\t|\s*$)", re.M)

    return {"spells": spells, "spells_by_id": {sp["id"]: sp for sp in spells.values()}, "classes": classes, "subs": subs,
            "races": races, "ambiguous": ambiguous, "quoted": quoted, "multi": multi, "class_form": class_form,
            "class_rx": class_rx, "class_more": class_more, "sub_form": sub_form, "sub_rx": sub_rx,
            "race_name": race_name, "race_rx": race_rx, "race_cell": race_cell}


# --------------------------------------------------------------------------------------------------------------
# Поиск упоминаний
# --------------------------------------------------------------------------------------------------------------
def _url(endpoint, fallback, **kw):
    if has_request_context():
        try:
            return url_for(endpoint, **kw)
        except Exception:       # noqa: BLE001 — маршрут не зарегистрирован (проверки без приложения)
            pass
    return fallback


def _ref_url(sec, rid):
    return _url("ref_section", f"/ref/{sec}/{quote(rid)}", sec=sec, rid=rid)


class Linker:
    """Ссылки в текстах одной страницы. here — что открыто сейчас: {(вид, id)}, на это ссылок нет;
    gm — смотрит Мастер (None — спросить приложение); on=False — без ссылок (телевизор, печать);
    anchors=False — here не страница справочника, а «своё» (лист героя): подкласс — полной ссылкой, не якорем #sub-…."""

    def __init__(self, here=(), gm=None, on=True, anchors=True):
        self.here = set(here or ())
        self.on = on
        self.anchors = anchors
        self._gm = gm
        self.used = set()
        self.local = set()

    def scope(self, text):
        """Названия, которые текст определяет сам («Удар молнии. …», «**Песнь клинка.** …»): их упоминания не ссылаются."""
        self.local |= {norm(m.group(1)) for m in _LOCAL.finditer(str(text or ""))}
        return self

    @property
    def gm(self):
        if self._gm is None:
            self._gm = bool(_is_gm and has_request_context() and _is_gm())
        return self._gm

    def para(self):
        """Новый абзац: каждое название снова может стать ссылкой (один раз)."""
        self.used = set()
        return self

    # ---- цели ----
    def target(self, kind, oid):
        idx = index()
        if kind == "spell":
            sp = idx["spells_by_id"].get(oid)
            if not sp:
                return None
            return {"key": ("spell", oid), "url": _ref_url("spells", oid), "cls": "spell-ref",
                    "title": ("Заговор" if sp.get("level") == 0 else "Заклинание") + ": " + sp["name"]}
        if kind == "monster":
            m = B.SRD_BY_ID.get(oid)
            if not m:
                return None
            return {"key": ("monster", oid), "url": _url("bestiary_view", f"/bestiary/m/srd:{quote(oid)}", ref=f"srd:{oid}"),
                    "cls": "spell-ref monster-ref", "title": "Бестиарий: " + m["name"], "gm_only": True}
        if kind == "class":
            c = idx["classes"].get(oid)
            return c and {"key": ("class", oid), "url": _ref_url("classes", oid), "cls": "", "title": "Класс: " + c["name"]}
        if kind == "sub":
            s = idx["subs"].get(oid)
            if not s:
                return None
            cid, sid = s["cid"], s["id"]
            here_class = self.anchors and ("class", cid) in self.here
            c = idx["classes"].get(cid) or {}
            return {"key": ("sub", oid), "url": ("" if here_class else _ref_url("classes", cid)) + "#sub-" + sid, "cls": "",
                    "title": f"Подкласс: {s['name']}" + (f" ({c['name'].lower()})" if c else "")}
        if kind == "race":
            r = idx["races"].get(oid)
            if not r:
                return None
            return {"key": ("race", oid), "url": _ref_url("races", oid), "cls": "", "title": "Раса: " + r["name"],
                    "gm_only": bool(r.get("hidden"))}
        return None

    def _allowed(self, t):
        return t and not (t.get("gm_only") and not self.gm)

    # ---- кандидаты ----
    def _candidates(self, text):
        idx = index()
        low = _low(text)
        out = []                            # (начало, конец, цель или None — «занято, не ссылка», порядок)

        for m in _BRACKET.finditer(text):    # 1. «название [english]»
            en = en_key(m.group(1))
            sp = D.SPELLS_BY_EN.get(en)
            kind, obj = ("spell", sp) if sp and sp["id"] in idx["spells_by_id"] else (None, None)
            if not kind:
                mon = B.SRD_BY_EN.get(en)
                kind, obj = ("monster", mon) if mon else (None, None)
            if not kind:
                continue
            words = len(obj["name"].split())
            lo = max(0, m.start() - 160)
            cut = re.search(_WORDS % words, text[lo:m.start()])
            start = m.start() - len(cut.group(1)) if cut else m.start()
            out.append((start, m.end(), self.target(kind, obj["id"]), 0))

        for m in _QUOTE.finditer(text):      # 2. «название» в кавычках
            if text[m.end():m.end() + 2] == " [":
                continue
            inner = m.group(1)
            t = self._quoted(norm(inner), low[max(0, m.start() - 60):m.start()])
            if t:
                a = m.start(1) + len(inner) - len(inner.lstrip())
                out.append((a, a + len(inner.strip()), t, 1))

        for m in _KIND_WORD.finditer(low):    # 3. «заклинание волшебный замок» — многословное без кавычек
            pos = m.end()
            w = re.match(r"[\w-]+", low[pos:])
            for name, sid in idx["multi"].get(w.group(0) if w else "", ()):
                end = pos + len(name)
                if low.startswith(name, pos) and not re.match(r"[\w-]", low[end:end + 1]) and low[end:end + 2] != " [" \
                        and not idx["ambiguous"](name, "spell") and name not in self.local:
                    out.append((pos, end, self.target("spell", sid), 2))
                    break

        for m in idx["class_rx"].finditer(low):   # 4. «уровень колдуна», «список заклинаний жреца, барда или друида»
            out.append((m.start(1), m.end(1), self.target("class", idx["class_form"][m.group(1)]), 3))
            pos = m.end()
            while True:
                more = idx["class_more"].match(low, pos)
                if not more:
                    break
                out.append((more.start(1), more.end(1), self.target("class", idx["class_form"][more.group(1)]), 3))
                pos = more.end()

        if idx["sub_rx"]:                    # 5. «Домен жизни», «Пути тени»
            for m in idx["sub_rx"].finditer(text):
                if norm(m.group(1)) in self.local:
                    continue
                out.append((m.start(1), m.end(1), self.target("sub", idx["sub_form"][m.group(1)]), 3))

        for m in idx["race_rx"].finditer(low):    # 6. «расы тифлинг»
            out.append((m.start(1), m.end(1), self.target("race", idx["race_name"][m.group(1)]), 3))
        if "\t" in text:                     # таблица рас: «05-13	Дварф, холмовой»
            for m in idx["race_cell"].finditer(text):
                out.append((m.start(1), m.end(1), self.target("race", idx["race_name"][norm(m.group(1))]), 3))
        return out

    def _quoted(self, key, before):
        idx = index()
        if key in self.local:
            return None
        found = []
        for kind, oid in idx["quoted"].get(key, ()):
            ctx = bool(_CTX[kind].search(before))
            if kind == "spell":
                ok = ctx or (key not in STOP_SPELLS and not idx["ambiguous"](key, "spell"))
            elif kind == "class":
                ok = ctx or not idx["ambiguous"](key, "class")
            elif kind == "race":
                ok = ctx or (key not in STOP_RACES and not idx["ambiguous"](key, "race"))
            else:                           # подкласс: «архетип …», или название само говорит, что это подкласс
                head = idx["subs"][oid]["name"].split(" ")[0]
                ok = ctx or (" " in key and head in SUB_HEADS and not idx["ambiguous"](key, "sub"))
            if ok:
                found.append((ctx, kind, oid))
        with_ctx = [f for f in found if f[0]]
        pick = with_ctx if with_ctx else found
        if len(pick) != 1:                  # два разных смысла — лучше без ссылки
            return None
        return self.target(pick[0][1], pick[0][2])

    # ---- разбор текста ----
    def segments(self, text):
        """Текст → [(кусок, цель или None)]; куски вместе — исходный текст. Состояние абзаца (used) не сбрасывается."""
        text = str(text or "")
        if not self.on or not text:
            return [(text, None)] if text else []
        cands = sorted(self._candidates(text), key=lambda c: (c[0], c[3], c[0] - c[1]))
        out, pos = [], 0
        for start, end, t, _ in cands:
            if start < pos or end <= start:
                continue
            if start > pos:
                out.append((text[pos:start], None))
            link = t if self._allowed(t) and t["key"] not in self.here and t["key"] not in self.used else None
            if link:
                self.used.add(t["key"])
            out.append((text[start:end], link))
            pos = end
        if pos < len(text):
            out.append((text[pos:], None))
        return out

    def anchor(self, t, inner):
        """Готовая ссылка: inner — уже безопасный HTML куска."""
        cls = ("ref-link ref-link-" + t["key"][0] + (" " + t["cls"] if t["cls"] else "")).strip()
        return Markup('<a class="{}" href="{}" title="{}" data-ref-link>').format(cls, t["url"], t["title"]) + inner + Markup("</a>")

    def plain_segments(self, text):
        """Простой текст (абзацы по строкам) → [(кусок, цель или None)]; переводы строк — в кусках без цели."""
        self.scope(text)
        out, table = [], False
        for i, line in enumerate(str(text or "").split("\n")):
            if i:
                out.append(("\n", None))
            if not line.strip():
                out.append((line, None))
                continue
            if not (table and "\t" in line):     # строки одной таблицы — один абзац: «Эльф» ссылается один раз
                self.para()
            table = "\t" in line
            out += self.segments(line)
        return [x for x in out if x[0]]

    def html(self, text):
        """Простой текст (абзацы по строкам) → безопасный HTML со ссылками."""
        return Markup("").join(self.anchor(t, escape(part)) if t else escape(part) for part, t in self.plain_segments(text))


def linker(here=(), gm=None, on=True):
    return Linker(here, gm, on)


# --------------------------------------------------------------------------------------------------------------
# Фильтры шаблонов
# --------------------------------------------------------------------------------------------------------------
SEC_KIND = {"spells": "spell", "classes": "class", "races": "race"}


def here_of(ctx, here=None):
    """Что открыто: явное «вид:id» (spell:fireball, srd:zombie → существо), их список или запись справочника из sec/rid
    шаблона."""
    if here:
        out = set()
        for h in ([here] if isinstance(here, str) else here):
            kind, _, oid = str(h).partition(":")
            out.add(("monster" if kind == "srd" else kind, oid))
        return out
    sec, rid = ctx.get("sec"), ctx.get("rid")
    if sec in SEC_KIND and rid:
        return {(SEC_KIND[sec], str(rid))}
    return set()


@pass_context
def reflinks_filter(ctx, text, here=None, scope=None):
    """{{ текст|reflinks }} — простой текст со ссылками на справочник; на ТВ и при печати (tv) — без ссылок.
    scope — весь текст, если абзацы выводятся по одному: свои названия вещи ищутся в нём."""
    if isinstance(text, Markup):            # уже готовый HTML — не трогаем
        return text
    return Linker(here_of(ctx, here), on=not ctx.get("tv")).scope(scope).html(text)


@pass_context
def spell_desc_filter(ctx, text, here=None):
    """Описание заклинания со ссылками: «рассеиванием магии [dispel magic]» → заклинание справочника, «зомби [zombie]»
    → существо бестиария (только Мастеру), «огненный шар» в кавычках… — правила в начале модуля; английское в скобках
    остаётся частью ссылки."""
    return reflinks_filter(ctx, text, here)


def hero_own(calc):
    """Своё героя — класс, подкласс и раса («class:cleric», «sub:cleric/life», «race:dwarf»): на листе на них ссылок нет,
    иначе «уровень жреца» стал бы ссылкой в каждом умении."""
    k = calc or {}
    race, out = k.get("race") or {}, []
    for c in multiclass.of_calc(k):
        out.append("class:" + c["id"])
        if c["sub"]:
            out.append(f"sub:{c['id']}/{c['sub']}")
    if race.get("id"):
        out.append("race:" + race["id"])
    return out


@pass_context
def rules_links_filter(ctx, text, own=None):
    """{{ текст|rules_links(ref_own(calc)) }} — текст правил (абзацы, таблицы, значения — turntables/rules_text.py) со
    ссылками на справочник, для листа героя: на своё героя (hero_own) ссылок нет, подкласс — полной ссылкой."""
    return rules_text.render(text, Linker(here_of(ctx, own), on=not ctx.get("tv"), anchors=False))


# --------------------------------------------------------------------------------------------------------------
# Экран создания героя: описания собирает браузер (templates/character_edit.html) из dnd_data.client_data(), поэтому
# ссылки для открытого описания он берёт отдельно: /ref/links.json?k=race:elf → {ключ текста: места ссылок}.
# --------------------------------------------------------------------------------------------------------------
_CD_LISTS = {"race": "races", "class": "classes", "bg": "backgrounds", "feat": "feats", "inf": "infusions"}
_SKIP_KEYS = {"id", "name", "en", "src", "image", "url", "size", "primary", "armor", "weapons", "tools", "languages",
              "equipment", "subclass_label", "label", "rarity", "variant_of", "like", "kind", "req"}


def _strings(x, out, key=""):
    """Все тексты записи (описание, черты, умения, подрасы…), кроме названий и коротких значений."""
    if isinstance(x, dict):
        for k, v in x.items():
            if k not in _SKIP_KEYS:
                _strings(v, out, k)
    elif isinstance(x, (list, tuple)):
        for i, v in enumerate(x):
            if not (isinstance(x, (list, tuple)) and len(x) == 2 and i == 0 and isinstance(x[1], str)):   # [название, текст]
                _strings(v, out, key)
    elif isinstance(x, str) and len(x) >= 12:
        out.append(x)
    return out


def item_texts(key):
    """Тексты записи экрана создания и что не ссылается на себя: race:<id>, class:<id> (с подклассами), bg:<id>,
    feat:<id>, inf:<id> — из dnd_data.client_data(); spell:<id> — описание по абзацам, как их делит браузер."""
    kind, _, oid = str(key).partition(":")
    if kind == "spell":
        sp = D.SPELLS_BY_ID.get(oid)
        if not sp:
            return [], set()
        return [p for t in (sp.get("desc"), sp.get("higher")) if t for p in t.split("\n\n")], {("spell", oid)}
    coll = _CD_LISTS.get(kind)
    item = coll and next((x for x in D.client_data().get(coll) or [] if str(x.get("id")) == oid), None)
    if not item:
        return [], set()
    here = {"race": {("race", oid)}, "class": {("class", oid)}}.get(kind, set())
    return list(dict.fromkeys(_strings(item, []))), here


def text_key(t):
    """Короткий ключ текста — тот же, что считает браузер (rlKey в character_edit.html): FNV-1a по 16-битным
    единицам строки + её длина. Сам текст обратно не пересылается: ответ — только места ссылок."""
    b = t.encode("utf-16-le")
    h = 0x811C9DC5
    for i in range(0, len(b), 2):
        h = ((h ^ (b[i] | b[i + 1] << 8)) * 0x01000193) & 0xFFFFFFFF
    return f"{h:08x}{len(b) // 2:x}"


def item_links(key, gm=None):
    """{ключ текста: [[начало, конец, «<a …>»], …]} для текстов записи, где есть ссылки; места — в 16-битных единицах,
    как индексы строк в JS. Остальные тексты браузер выводит как было."""
    texts, here = item_texts(key)
    full = "\n".join(texts)
    out = {}
    for t in texts:
        lk, pos, marks = Linker(here, gm=gm, anchors=False).scope(full), 0, []
        for part, tg in lk.plain_segments(t):
            n = len(part.encode("utf-16-le")) // 2
            if tg:
                marks.append([pos, pos + n, str(lk.anchor(tg, ""))[:-4]])
            pos += n
        if marks:
            out[text_key(t)] = marks
    return out


def install(a):
    global _is_gm
    _is_gm = a.is_admin

    @a.app.route("/ref/links.json")
    @a.login_required
    def ref_links_json():
        """Ссылки для описания на экране создания героя (k=race:elf, class:cleric, bg:acolyte, feat:alert, spell:…)."""
        r = jsonify(links=item_links(request.args.get("k", "")[:120]))
        r.headers["Cache-Control"] = "no-store"         # у Мастера и игрока ссылки разные (существа, скрытое)
        return r
