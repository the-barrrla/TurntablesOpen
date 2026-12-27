"""Загрузка героя из Long Story Short (LSS) — обратный путь к выгрузке «Для LSS» (turntables/print_export.py).

Игрок или Мастер выбирает файл, который LSS отдаёт по «Скачать .json»: «Мои персонажи» — список, лист одного героя —
один объект. У каждого персонажа обёртка и вложенный JSON строкой в «data». Сайт показывает, что нашлось в его
справочниках и что нет, и по кнопке создаёт нового героя у загрузившего. Уже существующих героев загрузка не трогает.
Работает без интернета: портрет LSS хранит по ссылке в сети — его не берём.

Как переносится:
  класс, подкласс, раса, предыстория, мировоззрение — по русским названиям (сокращения вроде «Гильд.» и «Хаотич.»,
    «ЗН» понимаются); уровень — как в LSS; поле подкласса в LSS часто пустое — тогда он узнаётся по тексту умений
    (guess_subclass) и помечен «похоже»;
  характеристики — база сайта = число из LSS минус то, что сайт прибавит сам (раса, черты): итог совпадает с LSS;
    прибавки расы «на выбор» сайт не угадывает — они остаются не выбранными, итог всё равно как в LSS;
  навыки и компетентность — по отметкам LSS; откуда навык, LSS не хранит: что дают раса и предыстория, вычитается,
    остальное раскладывается по выборам класса, подкласса, расы и черт (_share); владения и языки — из текста «Владения» по справочнику владений,
    лишние для сайта строки остаются текстом;
  заклинания — по названиям из текста кругов (у карточек LSS вид «Метка охотника [Hunter's Mark]» — английское имя
    точнее всего) и по списку «pending» выгрузки сайта; что сайт даёт сам (раса, класс) — не дублируется;
  вещи — из текста «Снаряжение» и оружия LSS: найденные в справочнике — как из справочника, остальные — своими
    вещами; первый доспех и щит надеваются; монеты — в кошелёк;
  тексты — черты характера, идеалы, привязанности, слабости, история, внешность; умения, которые сайт и так знает
    (класс, раса, предыстория), не повторяются; остальное — в «Выбранные умения» и «Заметки».
Хиты и КД сайт считает сам; если в LSS другое число, оно записывается вручную (и это видно в предпросмотре).

Страницы: /character/import-lss — файл → выбор героя, если их несколько → предпросмотр; /character/import-lss/create.
Подключение: install(app_module) в конце app.py.
"""
import json
import os
import re
import secrets
import unicodedata

from flask import abort, flash, redirect, render_template, request, url_for
from werkzeug.datastructures import MultiDict

from turntables import class_options
from turntables import classes_data
from turntables import dnd_data as D
from turntables import hero_limit
from turntables import inventory as I
from turntables import level_start
from turntables import lss_skills
from turntables import lss_spells
from turntables import lss_values
from turntables import multiclass as MC
from turntables import magic_items as MI
from turntables import proficiencies as P
from turntables import homebrew as HB

MAX_BYTES = 4 * 1024 * 1024
MAX_HEROES = 200
# Сколько сайт читает из одного листа. У настоящего героя это десятки строк, а файл в 4 МБ вмещает сотни тысяч «вещей»;
# каждая незнакомая строка сверяется со справочником, и без пределов один запрос занимал сервер на десятки минут (FZ-24).
MAX_TEXT = 60_000           # знаков одного текста — вдвое больше самого длинного поля героя (предыстория, 30 000)
MAX_PARAS = 1000            # абзацев одного текста
MAX_TEXTS = 60              # текстов в листе: у LSS их три десятка
MAX_ROWS = (("weaponsList", 100, "Строки оружия"), ("attunementsList", 50, "Строки настройки"), ("bonuses", 500, "Бонусы"))
MAX_MARKS = 100             # отметок навыков (навыков 18)
MAX_CARDS = 1000            # карточек в каждом списке книги заклинаний
MAX_ITEMS = 200             # вещей у героя из файла
MAX_SPELLS = 1000           # названий заклинаний в текстах листа: больше, чем заклинаний в справочнике
MAX_PROFS = 200             # названий во «Владениях»
LSS_SKILL = {"animal handling": "animal", "sleight of hand": "sleight"}
COINS = (("pp", "пм"), ("gp", "зм"), ("ep", "эм"), ("sp", "см"), ("cp", "мм"))
ABIL_SHORT = {a["id"]: a["short"] for a in D.ABILITIES}
ABIL_NAME = {a["id"]: a["name"] for a in D.ABILITIES}
SKILL_NAME = {s["id"]: s["name"] for s in D.SKILLS}
STOP = {"и", "с", "со", "для", "в", "во", "на", "из", "от", "по", "к", "а", "или", "the", "of", "a"}
VOWELS = set("аеиоуыэюяь")
TEXT_NOTES = {"notes": "Заметки", "allies": "Союзники и организации", "items": "Сокровища и прочее", "attacks": "Атаки",
              "quests": "Задания"}
TEXT_TITLES = {"equipment": "Снаряжение", "prof": "Владения", "traits": "Умения и особенности", "features": "Умения",
               "personality": "Черты характера", "ideals": "Идеалы", "bonds": "Привязанности", "flaws": "Слабости",
               "background": "Предыстория", "appearance": "Внешность"}
PROF_KIND = (("доспех", "armor"), ("брон", "armor"), ("щит", "armor"), ("оруж", "weapon"), ("инстр", "tool"),
             ("набор", "tool"), ("транспорт", "tool"), ("язык", "language"), ("спасбр", "save"), ("навык", "skill"),
             ("черт", "feat"), ("муз", "tool"))
PROF_ALIAS = (("Дварфский", "language:dwarvish"), ("Гномский", "language:gnomish"), ("Эльфский", "language:elvish"),
              ("Язык бездны", "language:abyssal"), ("Бездна", "language:abyssal"), ("Орчий", "language:orc"),
              ("Полуросликов", "language:halfling"), ("Халфлингский", "language:halfling"), ("Сильванский", "language:sylvan"),
              ("Глубинный", "language:deep-speech"), ("Все доспехи", "armor:heavy"), ("Средний доспех", "armor:medium"))
NUMBERS = {"два": 2, "две": 2, "пара": 2, "три": 3, "четыре": 4, "пять": 5, "шесть": 6, "семь": 7, "восемь": 8,
           "девять": 9, "десять": 10}
FILLERS = ("комплект", "пара", "поясной", "поясная", "набор из")
UNITS = ("фут", "фт", "фунт", "унц", "галл", "дн", "ден", "миль", "час", "минут", "см", "зм", "мм", "пм", "эм")


# ---------- текст и сравнение названий ----------

def _plain(s):
    """Строка без ударений и с «е» вместо «ё», «и» вместо «й», в нижнем регистре."""
    s = unicodedata.normalize("NFKD", str(s or "").replace("’", "'"))
    return "".join(c for c in s if not unicodedata.combining(c)).lower()


def _words(s):
    """Слова названия: [(слово, сокращение?)] без служебных; «Гильд.» — сокращение, сравнивается началом."""
    out = []
    for w, dot in re.findall(r"([a-zа-я0-9']+)(\.?)", _plain(s)):
        w = w.replace("'", "")
        if w and w not in STOP:
            out.append((w, bool(dot) and len(w) >= 3))
    return out


def _wm(a, b):
    """Одно и то же слово с точностью до окончания: «кинжала» = «кинжал», «шёлковой» = «шёлковая»."""
    (x, abbr), y = a, b[0]
    if x == y:
        return True
    if abbr and y.startswith(x):
        return True
    if x.isdigit() or y.isdigit() or min(len(x), len(y)) < 3:
        return False
    short, long_ = sorted((x, y), key=len)
    s = len(os.path.commonprefix([short, long_]))
    end = short[s:]
    ok_end = set(end) <= VOWELS or (len(end) == 2 and end[0] in VOWELS and end[1] in "хмв")     # «-ых», «-ов», «-ам»
    return s >= 3 and len(end) <= 2 and ok_end and len(long_) - s <= 3


def _same(ws, names):
    """Те же слова в любом порядке (каждое — с точностью до окончания)."""
    if not ws or len(ws) != len(names):
        return False
    rest = list(names)
    for w in ws:
        j = next((k for k, n in enumerate(rest) if _wm(w, n)), None)
        if j is None:
            return False
        rest.pop(j)
    return True


def _within(ws, names):
    """Все слова names есть среди ws (названия расы внутри «Фьёрнский тифлинг»)."""
    rest = list(ws)
    for n in names:
        j = next((k for k, w in enumerate(rest) if _wm(w, n)), None)
        if j is None:
            return False
        rest.pop(j)
    return bool(names)


def _key(s):
    return " ".join(w for w, _ in _words(s))


class _Index:
    """Поиск по названиям справочника: точное совпадение, потом те же слова с другими окончаниями."""

    def __init__(self, rows):
        self.rows = [(name, _words(name), obj) for name, obj in rows]
        self.exact = {}
        self.by = {}        # (сколько слов, начало слова) → строки по порядку: где искать, не перебирая весь справочник
        for row in self.rows:
            self.exact.setdefault(_key(row[0]), row[2])
            for k in {(len(row[1]), w[:3]) for w, _ in row[1]}:
                self.by.setdefault(k, []).append(row)

    def near(self, n, word):
        """Строки из n слов, где есть слово с тем же началом, что у word. Слово совпадает с другим (_wm), только если они
        равны или у них общие первые три буквы, — значит, все остальные строки можно не смотреть."""
        return self.by.get((n, word[:3]), ())

    def find(self, text):
        k = _key(text)
        if not k:
            return None
        if k in self.exact:
            return self.exact[k]
        ws = _words(text)
        rows = min((self.near(len(ws), w) for w, _ in ws), key=len)      # подходящая строка есть в списке каждого слова
        return next((obj for _, names, obj in rows if _same(ws, names)), None)


_IDX = {}


def _idx(name):
    if name not in _IDX:
        if name == "spells":
            _IDX[name] = _Index([(s["name"], s) for s in D.SPELLS])
        elif name == "items":
            src = [*I.WEAPONS.values(), *I.ARMOR.values(), *I.GEAR.values()]
            rows = [(x["name"], x) for x in src]
            # «Рационы (1 день)», «Верёвка пеньковая, 50 футов» — ещё и без пояснения
            rows += [(re.split(r"\s*[(,]", x["name"])[0], x) for x in src if re.search(r"[(,]", x["name"])]
            rows += [(x["en"], x) for x in src if x.get("en")]
            _IDX[name] = _Index(rows)
        elif name == "magic":               # магические предметы — готовыми названиями: «Длинный меч +1», «Плащ защиты»
            _IDX[name] = _Index(MI.lookup_rows())
        elif name == "prof":
            known = P.index()
            _IDX[name] = {k: _Index([(r["name"].replace("Спасброски: ", ""), r) for r in known.values() if r["kind"] == k]
                                    + [(alias, known[i]) for alias, i in PROF_ALIAS if known.get(i, {}).get("kind") == k])
                          for k in ("armor", "weapon", "tool", "language", "save", "skill")}
        elif name == "feats":
            _IDX[name] = _Index([(f["name"], f) for f in D.FEATS])
    return _IDX[name]


# ---------- чтение файла ----------

def _val(node, default=""):
    """Значение поля LSS: {"value": …} или само значение."""
    if isinstance(node, dict):
        return node.get("value", default)
    return default if node is None else node


def _int(v, default=0, lo=0, hi=10**7):
    try:
        n = int(str(v).strip().replace("−", "-").replace(" ", "").lstrip("+"))
    except (TypeError, ValueError):
        return default
    return max(lo, min(hi, n))


def _str(v, limit=240):
    return " ".join(str(_val(v) if isinstance(v, dict) else v if v is not None else "").split())[:limit]


def read_file(raw):
    """Персонажи из файла LSS: [{"wrap": обёртка, "data": вложенный лист}]. ValueError — понятной фразой."""
    if isinstance(raw, bytes):
        try:
            raw = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            raise ValueError("Файл не похож на выгрузку Long Story Short: это не текст JSON.")
    try:
        obj = json.loads(raw)
    except ValueError:
        raise ValueError("Файл не похож на выгрузку Long Story Short: не получилось прочитать JSON.")
    items = obj if isinstance(obj, list) else [obj]
    out = []
    for w in items[:MAX_HEROES]:
        if not isinstance(w, dict):
            continue
        data = w.get("data")
        if isinstance(data, str):
            try:
                data = json.loads(data)
            except ValueError:
                continue
        if not isinstance(data, dict) or (data.get("jsonType") or w.get("jsonType")) not in ("character", None):
            continue
        if not any(k in data for k in ("name", "info", "stats")):
            continue
        out.append({"wrap": w, "data": data, "cut": _fit(data, w)})
    if not out:
        raise ValueError("В файле нет персонажей Long Story Short. Нужен файл, который LSS отдаёт по «Скачать .json».")
    return out


def _num(n):
    return f"{n:,}".replace(",", " ")


def _text_title(key):
    """Как текст листа называется по-русски: «Снаряжение», «Заклинания, круг 3»; незнакомый — своим ключом."""
    m = re.fullmatch(r"spells-level-(\d+)", key)
    if m:
        return "Заговоры" if m.group(1) == "0" else f"Заклинания, круг {m.group(1)}"
    base = re.sub(r"-\d+$", "", key)
    return TEXT_NOTES.get(base) or TEXT_TITLES.get(base) or key


def _fit(data, wrap):
    """Обрезает лист до пределов (MAX_TEXT и остальные) — на месте. → [что не взято: строки для «Не переносится»]."""
    cut = []
    text = data.get("text")
    if isinstance(text, dict):
        if len(text) > MAX_TEXTS:       # сначала тексты, которые сайт знает, потом прочие
            known = lambda k: _text_title(k) != k          # noqa: E731
            keep = set(sorted(text, key=lambda k: (not known(k), len(k), k))[:MAX_TEXTS])
            cut.append(f"Тексты сверх {MAX_TEXTS} — в файле их {_num(len(text))}")
            text = data["text"] = {k: v for k, v in text.items() if k in keep}
        for key in text:
            paras = doc_paras(text[key])
            if len(paras) <= MAX_PARAS and sum(map(len, paras)) + len(paras) <= MAX_TEXT:
                continue
            kept, room = [], MAX_TEXT
            for p in paras[:MAX_PARAS]:
                if room <= 0:
                    break
                kept.append(p[:room])
                room -= len(p) + 1
            text[key] = "\n".join(kept)
            cut.append(f"Текст «{_text_title(key)}» дальше {_num(MAX_TEXT)} знаков или {_num(MAX_PARAS)} абзацев — сайт читает только начало")
    for key, top, what in MAX_ROWS:
        rows = data.get(key)
        if isinstance(rows, list) and len(rows) > top:
            cut.append(f"{what} сверх {top} — в файле их {_num(len(rows))}")
            data[key] = rows[:top]
    marks = data.get("skills")
    if isinstance(marks, dict) and len(marks) > MAX_MARKS:
        cut.append(f"Отметки навыков сверх {MAX_MARKS} — в файле их {_num(len(marks))}")
        data["skills"] = dict(list(marks.items())[:MAX_MARKS])
    box = wrap.get("spells")
    for k in ("prepared", "book", "granted", "pending") if isinstance(box, dict) else ():
        if isinstance(box.get(k), list) and len(box[k]) > MAX_CARDS:
            cut.append(f"Карточки заклинаний сверх {_num(MAX_CARDS)} в одном списке — в файле их {_num(len(box[k]))}")
            box[k] = box[k][:MAX_CARDS]
    return cut


def hero_line(h):
    """Короткая строка для выбора героя: имя, класс и уровень, раса."""
    d = h["data"]
    info = d.get("info") or {}
    name = _str((d.get("name") or {}).get("value") if isinstance(d.get("name"), dict) else d.get("name"), 100)
    cls = _str(info.get("charClass"), 75)
    lvl = _int(_val(info.get("level")), 0, 0, 20)
    race = _str(info.get("race"), 75)
    head = " ".join(x for x in (cls, f"{lvl} ур." if lvl else "") if x)
    return {"name": name or "Без имени", "sub": ", ".join(x for x in (head, race) if x), "empty": not (name or cls or race)}


def doc_paras(node):
    """Абзацы текста LSS (документ редактора ProseMirror) — строками."""
    v = _val(node, node)
    if isinstance(v, dict) and isinstance(v.get("data"), (dict, list)):
        v = v["data"]
    if isinstance(v, str):
        return [p.strip() for p in v.splitlines() if p.strip()]
    out = []

    def inline(n):
        if isinstance(n, list):
            return "".join(inline(c) for c in n)
        if not isinstance(n, dict):
            return ""
        if n.get("type") == "text":
            return str(n.get("text") or "")
        if n.get("type") == "hardBreak":
            return "\n"
        return inline(n.get("content") or [])

    def walk(n):
        if isinstance(n, list):
            for c in n:
                walk(c)
        elif isinstance(n, dict):
            if n.get("type") in ("paragraph", "heading", "codeBlock"):
                out.extend(p.strip() for p in inline(n.get("content") or []).split("\n") if p.strip())
            else:
                walk(n.get("content") or [])
    walk(v)
    return out


# ---------- справочники: класс, раса, предыстория, мировоззрение ----------

# Класс в LSS — одна свободная строка: пишут «Воин 3 / Плут 2», «Воин 3 Плут 2», «Воин-Плут», «Воин (Чемпион) 3, Плут 2».
CLASS_ALIAS = {"жрица": "cleric", "клирик": "cleric", "волшебница": "wizard", "маг": "wizard", "чернокнижник": "warlock",
               "чернокнижница": "warlock", "рейнджер": "ranger", "разбойник": "rogue", "разбойница": "rogue", "плутовка": "rogue",
               "бардесса": "bard", "артифайсер": "artificer", "артефактор": "artificer", "изобретательница": "artificer",
               "воительница": "fighter"}
ROMAN = {r: n for n, r in enumerate(("I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII", "XIII", "XIV", "XV",
                                     "XVI", "XVII", "XVIII", "XIX", "XX"), 1)}
LEVEL_WORD = re.compile(r"(?:ур|уров[а-яё]*|й|го|lvl|lv|levels?|класс|мультикласс|multiclass)$", re.I)


def _open():
    """Классы, которые можно узнать в файле: свой класс из архива мастерской — нет."""
    return [c for c in D.CLASSES if not c.get("off")]


def _names(rec):
    """Название и, если Мастер переименовал книжный класс, прежнее: в файлах он зовётся по книге."""
    return [n for n in (rec["name"], rec.get("book_name")) if n]


def class_word(raw):
    """Класс, названный одним словом: «Плут», «плута», «Wizard», «Чародейка»; «войны» — не воин."""
    low = raw.lower().replace("ё", "е")
    if low in CLASS_ALIAS:
        return D.CLASSES_BY_ID[CLASS_ALIAS[low]]
    return next((c for c in _open() if low == c["id"] or any(_wm((low, False), (n.lower().replace("ё", "е"), False)) for n in _names(c))), None)


def _subs_named():
    """[(слова полного названия, класс)] всех подклассов — русских и английских (id)."""
    if "subs" not in _IDX:
        _IDX["subs"] = [(ws, c) for c in _open() for s in c.get("subclasses") or [] if not s.get("off") for ws in [*map(_words, _names(s)), _words(s["id"].replace("_", " "))]]
    return _IDX["subs"]


def match_classes(text):
    """[(класс, уровень или 0, текст, подкласс из этой же строки)]: «Следопыт», «Воин 3 / Плут 2», «Воин 3 Плут 2», «3 Воин, 2 Плут»,
    «Воин (Чемпион) 3 — Плут II», «Вор 3 / Жрец 2» (подкласс вместо класса). Класс None — такого на сайте нет. Повтор класса
    складывается: «Воин 1 / Плут 3 / Воин 1» — воин 2."""
    text, toks, depth = text or "", [], 0
    for m in re.finditer(r"[A-Za-zА-Яа-яЁё'’]+|\d+|[^\s\w]", text):
        raw, kind, val = m[0], "word", None
        if raw in "([":
            depth += 1
            continue
        if raw in ")]":
            depth = max(0, depth - 1)
            continue
        if raw.isdigit() or raw in ROMAN:
            kind, val = "num", ROMAN.get(raw) or int(raw)
            if val > 20:
                continue
        elif raw in "/,;+&|\\" or raw.lower() in ("и", "and"):
            kind = "sep"
        elif not raw[0].isalpha() or LEVEL_WORD.match(raw):
            continue
        toks.append({"kind": kind, "raw": raw, "val": val, "deep": depth, "at": m.span()})
    words = [i for i, t in enumerate(toks) if t["kind"] == "word"]
    for size in (4, 3, 2, 1):               # названия подклассов целиком: в «Путь тотемного воина» класса «воин» нет
        for i in range(len(toks) - size + 1):
            part = toks[i:i + size]
            if any(t["kind"] != "word" for t in part) or (size == 1 and class_word(part[0]["raw"])):
                continue
            ws = _words(" ".join(t["raw"] for t in part))
            own = [c for names, c in _subs_named() if len(names) == len(ws) and _same(ws, names)]
            if own:
                for t in part:
                    t.update(kind="sub", own=own)
    for i in words:
        if toks[i]["kind"] == "word" and class_word(toks[i]["raw"]):
            toks[i].update(kind="cls", val=class_word(toks[i]["raw"]))
    if not any(t["kind"] == "cls" and not t["deep"] for t in toks):     # «(Воин 3 / Плут 2)» — всё в скобках
        for t in toks:
            t["deep"] = 0
    chunks = [[]]
    for t in toks:
        if t["kind"] == "sep" and not t["deep"]:
            chunks.append([])
        else:
            chunks[-1].append(t)
    out = []

    def said(part):
        ts = [t for t in part if t["kind"] in ("word", "sub")]
        return " ".join(text[ts[0]["at"][0]:ts[-1]["at"][1]].split()) if ts else ""

    def add(cls, level, txt, sub=""):
        old = next((r for r in out if cls and r[0] is cls), None)
        if old:
            old[1], old[3] = old[1] + level, old[3] or sub
        else:
            out.append([cls, level, txt, sub])

    for ch in (c for c in chunks if c):
        nums = [t["val"] for t in ch if t["kind"] == "num"]
        marks = [i for i, t in enumerate(ch) if t["kind"] == "cls" and not t["deep"]]
        whole = " ".join(text[ch[0]["at"][0]:ch[-1]["at"][1]].split())
        if not marks:
            last, level = out[-1] if out else None, nums[0] if nums else 0
            if last and last[0] and (not said(ch) or (not last[3] and match_subclass(last[0], said(ch))[0])):   # «Воин, 3 ур.», «Воин, Чемпион 3»
                last[1], last[3] = last[1] or level, last[3] or said(ch)
            elif said(ch):
                own = [t.get("own") for t in ch if t["kind"] in ("word", "sub")]
                add(own[0][0] if all(o and len(o) == 1 for o in own) and len({o[0]["id"] for o in own}) == 1 else None, level, whole,
                    said(ch) if all(own) else "")
            continue
        first = bool(nums) and ch[0]["kind"] == "num" and ch[-1]["kind"] != "num"      # «3 Воин 2 Плут»
        for n, i in enumerate(marks):
            before, after = ch[marks[n - 1] + 1 if n else 0:i], ch[i + 1:marks[n + 1] if n + 1 < len(marks) else len(ch)]
            lv = [t["val"] for t in (before if first else after) if t["kind"] == "num"]
            sub = said(after) or (said(before) if not n else "")
            add(ch[i]["val"], (lv[-1] if first else lv[0]) if lv else 0, ch[i]["raw"] if len(marks) > 1 else whole, sub)
    return [tuple(r) for r in out]


def split_levels(found, level, dice=None):
    """Уровни классов из файла: ([(класс, уровень)], угаданы ли). Названы у всех — как в файле. Не названы (или вместе не дают
    уровень героя) — по костям хитов мультикласса ({10: 4, 6: 3}), если они есть; иначе недостающие — по одному, остальное первому."""
    known = [[r[0], r[1]] for r in found if r[0]]
    blank = [r for r in known if not r[1]]
    if len(known) < 2:
        return [(c, n) for c, n in known], False
    if dice and set(dice) == {c["hit_die"] for c, _n in known} and (blank or (sum(n for _c, n in known) != level == sum(dice.values()))):
        got, sure = [], True
        for die, total in dice.items():
            same = [r for r in known if r[0]["hit_die"] == die]
            free = [r for r in same if not r[1]] or (same if len(same) == 1 else [])
            rest = total - sum(n for _c, n in same if [_c, n] not in free)
            if (not free and rest) or rest < len(free):
                break
            for r in free:
                got.append((r[0]["id"], rest - len(free) + 1 if r is free[0] else 1))
            sure = sure and len(free) < 2
        else:
            by = dict(got)
            return [(c, by.get(c["id"], n)) for c, n in known], not sure
    if not blank:
        return [(c, n) for c, n in known], False
    rest = max(len(blank), level - sum(n for _c, n in known))
    for r in blank[1:]:
        r[1] = 1
    blank[0][1] = rest - (len(blank) - 1)
    return [(c, n) for c, n in known], True


SUB_GENERIC = {"путь", "коллегия", "домен", "круг", "клятва", "школа", "магия", "наследие", "архетип", "покровитель"}


def match_subclass(cls, text):
    """(подкласс, точно?) среди подклассов класса: «Охотник», «Путь берсерка», «Школа воплощения»."""
    if not cls or not _key(text):
        return None, False
    subs = cls.get("subclasses") or []
    hit = _Index([(n, s) for s in subs for n in _names(s)] + [(s["id"].replace("_", " "), s) for s in subs]).find(text)
    if hit:
        return hit, True
    ws = [w for w in _words(text) if w[0] not in SUB_GENERIC]
    if ws and all(re.fullmatch(r"[a-z0-9']+", w) for w, _d in ws):          # «Life Domain», «Battle Master», «Path of the Berserker»
        solid = "".join(w for w, _d in ws)
        return next((s for s in subs if solid == s["id"].replace("_", "") or _within(ws, _words(s["id"].replace("_", " ")))), None), False
    for s in subs:
        names = [n for n in _words(s["name"]) if n[0] not in SUB_GENERIC]
        if names and ws and (_within(ws, names) or _within(names, ws)):
            return s, False
    return None, False


def read_subclasses(text, by_cls, inline=None):
    """Подклассы из поля LSS: ({класс: (подкласс, точно?)}, [что не узнано]). by_cls — классы героя; у нескольких поле делится:
    «Охотник / Воплощение», «Охотник и Воплощение», «Охотник Воплощение». inline — {класс: текст} из самой строки класса."""
    got, inline = {}, inline or {}
    if len(by_cls) < 2:
        parts = [text] if text else []
    else:
        parts = [x.strip() for x in re.split(r"[/,;+&|\\]|\s+и\s+|\s[-–—]\s", text or "") if x.strip()]
    left = list(parts)
    for exact in (True, False):             # «Дикая магия» — чародею, а не варвару с «Путём дикой магии»
        for c in by_cls:
            for t in [] if c["id"] in got else list(left):
                s, sure = match_subclass(c, t)
                if s and (sure or not exact):
                    got[c["id"]] = (s, sure)
                    left.remove(t)
                    break

    def rest():                             # слова поля, которые ещё никому не достались: «Охотник Воплощение» без знаков между
        used = [n for s, _sure in got.values() for n in _words(s["name"] + " " + s["id"].replace("_", " "))]
        return " ".join(w for w in re.findall(r"[\w'’-]+", text or "") if not all(any(_wm(x, n) for n in used) for x in _words(w)))

    for c in by_cls:
        for own in (True, False):
            t = "" if c["id"] in got else inline.get(c["id"]) if own else rest() if len(by_cls) > 1 else ""
            s, sure = match_subclass(c, t) if t else (None, False)
            if s:
                got[c["id"]] = (s, sure)
    names = " ".join(s["name"] + " " + s["id"].replace("_", " ") for s, _sure in got.values())
    left = [t for t in left if not all(any(_wm(w, n) for n in _words(names)) for w in _words(t))]
    return got, left + [t for k, t in inline.items() if t and k not in got and not any(_key(t) == _key(x) for x in left)]


def _sub_marks(cls):
    """{подкласс: [(уровень, слова названия, название)]} — умения, которые в этом классе есть только у одного подкласса."""
    owners, base = {}, {_key(f[1]) for f in classes_data.FEATURES.get(cls["id"], [])}
    rows = [(s["id"], f) for s in cls.get("subclasses") or [] for f in classes_data.SUBFEATURES.get((cls["id"], s["id"]), [])]
    for sid, f in rows:
        owners.setdefault(_key(f[1]), set()).add(sid)
    out = {}
    for sid, f in rows:
        name = re.sub(r"^божественный канал\s*:\s*", "", f[1], flags=re.I)
        if len(owners[_key(f[1])]) == 1 and _key(f[1]) not in base:
            out.setdefault(sid, []).append((f[0], _words(name), name[:1].upper() + name[1:]))
    return out


def guess_subclass(cls, level, paras):
    """Подкласс по тексту умений, когда поле в LSS пустое: (подкласс | None, [по каким словам узнан], неизвестное название).
    Признаки: он назван в заголовке («Путь тени:», «Архетип — Сумрачный охотник», «Способности архетипа (Фантом)») или
    есть умения, которых нет у других подклассов («Шёпот мёртвых»). Два подкласса наравне — не угадываем. Подкласс,
    названный в файле прямо, но неизвестный сайту («Подкласс — Коллегия Маэстро»), возвращается третьим."""
    if not cls or level < cls["subclass_level"]:
        return None, [], ""
    subs, marks = cls.get("subclasses") or [], _sub_marks(cls)
    score, why, unknown = {}, {}, ""
    nouns = {"подкласс", "архетип"} | ({w for s in subs for w, _ in _words(s["name"])[:1]}
                                       | {w for w, _ in _words(cls["subclass_label"])}) & (
        SUB_GENERIC - {"магия", "наследие"} | {"традиция", "происхождение", "специализация"})
    label_ws = [(w, False) for w in ("подкласс", "архетип")] + _words(cls["subclass_label"])

    def mark(s, points, text):
        if text not in why.setdefault(s["id"], []):
            why[s["id"]].append(text)
            score[s["id"]] = score.get(s["id"], 0) + points

    for para in paras:
        p = re.sub(r"^[\s•·*–—\-]+|^\d+[.)]\s*", "", para).strip()
        ws = _words(p)
        head = p if len(p) <= 90 else re.split(r"\.\s|:", p, maxsplit=1)[0]
        parts = [x.strip() for x in re.split(r"\s[–—-]+\s|[:(),.;]", head) if x.strip()] if len(head) <= 90 else []
        titled = bool(parts) and any(_wm(w, (n, False)) for w in _words(parts[0]) for n in nouns)      # «Архетип: …», «Способности архетипа (…)»
        hit = False
        for x in parts:
            for s in subs:
                full = _words(s["name"])
                core = [w for w in full if w[0] not in SUB_GENERIC]
                xs = [w for w in _words(x) if w[0] not in SUB_GENERIC]
                # «Чемпион», «Вор» — обычные слова: только отдельной строкой или после «Архетип»
                if (_same(_words(x), full) and (len(full) > 1 or titled or len(parts) == 1)) or \
                        (titled and x is not parts[0] and _same(xs, core)):
                    mark(s, 3, s["name"])
                    hit = True
        if titled and not hit and len(parts) > 1 and all(any(_wm(w, l) for l in label_ws) for w in _words(parts[0])) \
                and len(_words(parts[1])) <= 5:
            unknown = unknown or parts[1]
        for s in subs:
            for lvl, names, name in marks.get(s["id"], []):
                if lvl <= level and len(ws) >= len(names) and all(_wm(a, b) for a, b in zip(ws, names)) \
                        and (len(names) > 1 or len(_words(_para_title(p))) == 1):
                    mark(s, 1 if len(names) > 1 else 0.5, name)
    best = sorted(subs, key=lambda s: -score.get(s["id"], 0))
    top = score.get(best[0]["id"], 0) if best else 0
    if top < 1 or (len(best) > 1 and score.get(best[1]["id"], 0) == top):
        return None, [], unknown
    if unknown and top < 3:             # назван другой, своим именем, а совпало лишь умение — не подменяем
        return None, [], unknown
    return best[0], why[best[0]["id"]], ""


def match_race(text):
    """(раса, разновидность, точно?) по «Полуэльф», «Лесной эльф», «Эльф (Лесной эльф)», «Дженази воздуха»,
    «Драконорождённый (красный)»; «Фьёрнский тифлинг» — тифлинг, не точно."""
    if not _key(text):
        return None, None, False
    al = D.RACES_BY_ID.get(HB.alias_rid("race", text) or "")
    if al:                          # Мастер при прошлой загрузке сказал: «это то же, что …»
        return al, _default_sub(al), True
    main = re.sub(r"\(.*?\)", " ", text)
    paren = " ".join(dict.fromkeys(x.strip() for x in re.findall(r"\((.*?)\)", text)))   # «Эльф (Лесной эльф) (Лесной эльф)»
    ws = _words(text)
    for r in D.RACES:
        for s in r.get("subraces") or []:
            sw = _words(s["name"])
            if _same(ws, sw) or _same(ws, sw + [w for w in _words(r["name"]) if w not in sw]):
                return r, s, True
            if paren and _same(_words(paren), sw) and _same(_words(main), _words(r["name"])):
                return r, s, True
    for r in D.RACES:
        if _same(_words(main), _words(r["name"])) and not paren:
            return r, _default_sub(r), True
    for r in D.RACES:     # раса внутри строки: «Фьёрнский тифлинг», «Эльф (что-то своё)»
        if _within(ws, _words(r["name"])):
            sub = next((s for s in r.get("subraces") or [] if _within(ws, _words(s["name"]))), None)
            return r, sub or _default_sub(r), False
    return None, None, False


def _default_sub(r):
    """У человека без пометок — обычный человек; у остальных разновидность выбирают в листе."""
    return next((s for s in r.get("subraces") or [] if s["id"] == "standard"), None) if r["id"] == "human" else None


def match_background(text):
    if not _key(text):
        return None, False
    al = D.BACKGROUNDS_BY_ID.get(HB.alias_rid("background", text) or "")
    if al:
        return al, True
    hit = _Index([(b["name"], b) for b in D.BACKGROUNDS]).find(text)
    if hit:
        return hit, True
    ws = _words(text)
    return next(((b, False) for b in D.BACKGROUNDS if _within(ws, _words(b["name"]))), (None, False))


ALIGN_SHORT = {"зд": "lg", "нд": "ng", "хд": "cg", "зн": "ln", "н": "n", "нн": "n", "хн": "cn", "зз": "le", "нз": "ne",
               "хз": "ce", "lg": "lg", "ng": "ng", "cg": "cg", "ln": "ln", "tn": "n", "cn": "cn", "le": "le", "ne": "ne", "ce": "ce"}


def match_alignment(text):
    """«Нейтрально-добрый», «Хаотич. Нейтральный», «Истинно нейтральный», «ЗН», «Chaotic good» → id мировоззрения."""
    ws = [w for w, _ in _words(text)]
    if not ws:
        return None
    if len(ws) == 1 and ws[0] in ALIGN_SHORT:
        return D.ALIGNMENTS_BY_ID[ALIGN_SHORT[ws[0]]]

    def axis(w, pairs):
        return next((v for p, v in pairs if w.startswith(_plain(p))), None)      # «й» в словах — уже «и»
    law = axis(ws[0], (("закон", "l"), ("lawful", "l"), ("хаот", "c"), ("chaotic", "c"), ("нейтр", "n"), ("истин", "n"),
                       ("neutral", "n"), ("true", "n")))
    moral = axis(ws[1], (("добр", "g"), ("good", "g"), ("зл", "e"), ("evil", "e"), ("нейтр", "n"), ("neutral", "n"))) \
        if len(ws) > 1 else ("n" if law == "n" else None)
    if not law or not moral:
        return None
    return D.ALIGNMENTS_BY_ID.get("n" if law == moral == "n" else law + moral)


# ---------- заклинания ----------

def _slug(en):
    return re.sub(r"[^a-z0-9]+", "-", _plain(en).replace("'", "")).strip("-")


def find_spell(frag):
    """Заклинание сайта по «Метка охотника [Hunter's Mark]», «Метка охотника» или «Hunter's Mark»."""
    for en in re.findall(r"\[([^\]]+)\]", frag):
        sp = D.spell_by_en(en.strip()) or D.SPELLS_BY_ID.get(_slug(en))
        if sp and sp.get("own") and sp.get("status") != "ready":      # черновик своего заклинания файл по номеру не подставит
            sp = None
        if sp:
            return sp
    ru = re.sub(r"\[[^\]]*\]", " ", frag)
    return _idx("spells").find(ru) or D.spell_by_en(ru.strip())


def spell_frags(para):
    """Названия из строки текста кругов LSS: маркеры, «1: …», «5 заговоров: …», перечисления через запятую;
    заголовки вроде «От воззваний, без траты ячеек:» и «или» пропускаются."""
    p = para.replace("•", ",").replace("·", ",").strip()
    if not p or p.endswith(":"):
        return []
    m = re.match(r"^([^:\[]{0,40}):\s*(.+)$", p)
    if m and len(_words(m.group(1))) <= 4:
        p = m.group(2)
    out, depth, cur = [], 0, ""
    for ch in p:
        if ch in "[(":
            depth += 1
        elif ch in "])":
            depth -= 1
        if ch in ",;" and depth <= 0:
            out.append(cur)
            cur = ""
        else:
            cur += ch
    out.append(cur)
    frags = []
    for f in out:
        f = re.sub(r"\((?![^)]*\])[^)]*\)", " ", f)        # пометки «(тифлинг)», «(подг.)»
        f = re.sub(r"^[\s\-–—*+.\d)]+|[\s.,;:!]+$", "", f).strip()
        if f and _key(f) not in ("", "или", "и") and not f.isdigit():
            frags.append(f)
    return frags


def read_cards(wrap):
    """Карточки книги заклинаний LSS: {"found": [заклинание], "prepared": {id из них, что в «Подготовлено»}, "book": есть ли книга,
    "named": [название, которого нет на сайте], "lost": сколько карточек без названия}."""
    box, out, lost = wrap.get("spells"), {"found": [], "prepared": set(), "book": False, "named": []}, set()
    seen, named = set(), set()
    for k in ("prepared", "book", "granted", "pending") if isinstance(box, dict) else ():
        for x in box.get(k) if isinstance(box.get(k), list) else []:
            ref = str((x.get("slug") or x.get("id") or "") if isinstance(x, dict) else x or "").strip()
            if not ref:
                continue
            sp, name = lss_spells.card(ref)
            sp, where = sp or (find_spell(ref) if "[" in ref else None), x.get("list") if k == "pending" and isinstance(x, dict) else k
            out["book"] = out["book"] or where == "book"
            if sp:
                if sp["id"] not in seen:
                    seen.add(sp["id"])
                    out["found"].append(sp)
                if where == "prepared" and sp["level"]:
                    out["prepared"].add(sp["id"])
            elif name:
                if name not in named:
                    named.add(name)
                    out["named"].append(name)
            else:
                lost.add(ref)
    return dict(out, lost=len(lost))


def parse_spells(text, wrap, cut=None):
    """Заклинания из текста кругов и карточек книги: (найденные [заклинание], не найденные [строка],
    текст, который не разобрался на названия). Названий сверяется не больше MAX_SPELLS: остальные сайт не читает,
    а в cut (если дан) — строка об этом."""
    found, missing, rest, other = [], [], [], set()
    room, over = MAX_SPELLS, False
    for key in sorted(text, key=lambda k: (len(k), k)):
        if not re.fullmatch(r"spells-level-\d+", key):
            continue
        for para in doc_paras(text[key]):
            frags = spell_frags(para)
            if not frags and not para.strip().endswith(":") and _key(para) not in ("", "или", "и"):
                rest.append(para)
            over = over or len(frags) > room
            frags = frags[:room]
            room -= len(frags)
            for f in frags:
                sp = find_spell(f)
                if sp:
                    if sp not in found:
                        found.append(sp)
                elif len(_words(f)) <= 7:
                    missing.append(f)
                else:
                    rest.append(f)
    for key in sorted(text):
        if re.fullmatch(r"spells-level-\d+", key):
            continue
        for para in doc_paras(text[key]):
            if para.count("[") < 2:
                continue
            frags = spell_frags(para)
            over = over or len(frags) > room
            frags = frags[:room]
            room -= len(frags)
            hits = [find_spell(f) for f in frags]
            if sum(1 for f, sp in zip(frags, hits) if sp and "[" in f) >= 2:      # строка-список, не упоминание в описании
                for sp in hits:
                    if sp and sp not in found:
                        found.append(sp)
                        other.add(key)
    if over and cut is not None:
        cut.append(f"Названия заклинаний сверх {_num(MAX_SPELLS)} — дальше сайт их не читает")
    cards = read_cards(wrap)
    have = {sp["id"] for sp in found}
    found += [sp for sp in cards["found"] if sp["id"] not in have]
    return found, list(dict.fromkeys(missing + cards["named"])), rest, sorted(other)


# ---------- снаряжение ----------

def _qty(frag):
    """(название, количество) из «Стрелы × 20», «Стрелы x20», «Стрелы (20)», «2 кинжала», «10 факелов»."""
    f = frag.strip()
    m = re.match(r"^(.*?)\s*(?:[×xх*]\s*(\d+)|\((\d+)\s*(?:шт\.?)?\))\s*$", f, re.I)
    if m and m.group(1):
        return m.group(1).strip(), _int(m.group(2) or m.group(3), 1, 1, 9999)
    m = re.match(r"^(\d+)\s*(?:шт\.?|x|×)?\s+(.+)$", f, re.I)
    if m and not _plain(m.group(2)).startswith(UNITS):
        return m.group(2).strip(), _int(m.group(1), 1, 1, 9999)
    m = re.match(r"^(\S+)\s+(.+)$", f)
    if m and _plain(m.group(1)) in NUMBERS:
        return m.group(2).strip(), NUMBERS[_plain(m.group(1))]
    return f, 1


def _catalog(name):
    """Предмет справочника по названию (с точностью до окончаний) или None. «Кожаная броня» — «Кожаный доспех»,
    «комплект обычной одежды» — «Обычная одежда», «капкан» — единственный в справочнике «Охотничий капкан»."""
    idx = _idx("items")
    name = str(name or "").strip().rstrip(".").strip()
    rid = HB.alias_rid("item", name)
    if rid and (rid in I.WEAPONS or rid in I.ARMOR or rid in I.GEAR or rid in I.MAGIC):
        return I.WEAPONS.get(rid) or I.ARMOR.get(rid) or I.GEAR.get(rid) or I.MAGIC[rid]
    hit = idx.find(name) or idx.find(re.sub(r"\bброн[а-яё]*", "доспех", name, flags=re.I))
    if hit or not _key(name):
        return hit
    hit = _idx("magic").find(name)
    if hit:
        return hit
    low = _plain(name)
    for f in FILLERS:
        if low.startswith(_plain(f) + " "):
            hit = idx.find(name[len(f) + 1:])
            if hit:
                return hit
    ws = _words(name)
    if len(ws) == 1 and len(ws[0][0]) >= 5:
        cands = {id(obj): obj for _, names, obj in idx.near(2, ws[0][0]) if _within(names, ws)}
        if len(cands) == 1:
            return next(iter(cands.values()))
    return None


_PREP = r"(?:в|во|на|с|со|из|от|до|для|по|к|ко|у|за|под|над|при|о|об|про|без|через|перед|среди)"
# «…, в котором вы выросли», «…, на который вы не можете ответить», «…, такой как кроличья лапка», «…, полный монет»
_CLAUSE_START = re.compile(rf"^(?:{_PREP}\s+)?(?:котор|ч(?:ей|ь[яеёи])|где\b|куда\b|откуда\b|когда\b|что(?:бы)?\b)"
                           r"|^(?:так(?:ой|ая|ое|ие)\s+)?как\b|^(?:например|включая|в том числе|то есть)\b|^полн(?:ый|ая|ое|ые)\s", re.I)
_PARTICIPLE = re.compile(r"(?:[уюая]щ|вш|нн|т|[еиоё]м)(?:ий|ый|ой|ая|яя|ое|ее|ые|ие|ую|юю)$")
_OBLIQUE = re.compile(rf"^(?:{_PREP}|вам|вами|вас|ему|ей|им|ими|ним|ней|нему|мне|нам|тебе|себе|собой)$"
                      r"|^.{2,}(?:ами|ями|ими|ыми|ом|ем|ём|ой|ей|ёй|ым|им|ью)$")


def _continues(frag):
    """Кусок после запятой — пояснение к прошлой вещи, а не новая вещь: придаточное («в котором вы выросли»),
    «такой как …» или причастный оборот («битком набитый вашими молитвами» — причастие, за ним косвенный падеж;
    «сломанный клинок», «закалённый стальной меч» — вещь)."""
    f = frag.strip()
    if not f or f[0].isdigit():
        return False
    if _CLAUSE_START.match(f):
        return True
    ws = [w.lower() for w in re.findall(r"[а-яё]+", f, re.I)]
    for i in (0, 1):
        if len(ws) > i + 1 and len(ws[i]) >= 6 and _PARTICIPLE.search(ws[i]) and _OBLIQUE.match(ws[i + 1]):
            # «стальной» — и «соломой», и прилагательное при вещи: за прилагательным идёт сама вещь в именительном
            return not (ws[i + 1].endswith("ой") and len(ws) > i + 2 and not _OBLIQUE.match(ws[i + 2]))
    return False


_COIN_UNIT = (r"(?:зм|см|мм|пм|эм|gp|sp|cp|pp|ep|золот[а-яё]*|серебр[а-яё]*|медн[а-яё]*|платин[а-яё]*|электрум[а-яё]*)"
              r"\.?(?:\s+монет[а-яё]*)?")
_MONEY = re.compile(rf"\d+\s*{_COIN_UNIT}(?:\s*(?:и|\+)?\s*\d+\s*{_COIN_UNIT})*", re.I)
_MONEY_TAIL = re.compile(rf"^(.+?)\s+с\s+({_MONEY.pattern})$", re.I)     # «поясной кошель с 15 зм»
_COIN_CODE = {"з": "gp", "g": "gp", "с": "sp", "s": "sp", "м": "cp", "c": "cp", "п": "pp", "p": "pp", "э": "ep", "e": "ep"}


def _money(text):
    """{"gp": 15, …} из «15 зм», «5 золотых монет», «15 зм и 3 см»; None, если это не одни только деньги."""
    s = str(text or "").strip().rstrip(".").strip()
    if not _MONEY.fullmatch(s):
        return None
    out = {}
    for n, unit in re.findall(rf"(\d+)\s*({_COIN_UNIT})", s, re.I):
        c = _COIN_CODE[unit[0].lower()]
        out[c] = min(out.get(c, 0) + _int(n, 0, 0, 10**7), 10**7)
    return out


def parse_equipment(paras, cut=None):
    """Вещи из текста «Снаряжение»: [(название в LSS, предмет справочника | None, количество, заметка)], строки,
    которые не похожи на вещи (длинные описания) — их сайт сохранит текстом, — и деньги из текста ({"gp": 15}):
    «5 зм», «поясной кошель с 15 зм» — монеты, а не вещь «5 зм». Вещей берётся не больше MAX_ITEMS: остальной список
    уходит в текст, а в cut (если дан) — строка об этом."""
    items, rest, money = [], [], {}
    keys, over = set(), False             # keys — разные вещи: одна и та же в двух строках считается один раз

    def add_money(got):
        for c, v in got.items():
            money[c] = min(money.get(c, 0) + v, 10**7)

    def put(name, hit, qty, note):
        keys.add(hit["id"] if hit else _key(name))
        items.append((name, hit, qty, note))

    for para in paras:
        p = re.sub(r"^[\s•·\-–—*+]+", "", para).strip()
        if not p:
            continue
        if len(keys) >= MAX_ITEMS:           # дальше — текстом, без сверки со справочником
            over = True
            rest.append(p)
            continue
        label, value = None, p
        m = re.match(r"^([^:]{1,60}):\s*(.*)$", p)
        if m and len(_words(m.group(1))) <= 5:
            label, value = m.group(1).strip(), m.group(2).strip()
            hit = _catalog(label)
            if hit:              # «Набор исследователя подземелий: включает рюкзак, …» — сам набор, состав — заметкой
                got = _money(value)          # «Кошель: 15 зм» — кошель и монеты
                if got:
                    add_money(got)
                    value = ""
                put(label, hit, 1, value[:1200])
                continue
        head, dot, tail = value.partition(". ")
        if dot and _catalog(head):        # «Набор путешественника. Включает рюкзак, …» — сам набор, состав — заметкой
            put(head, _catalog(head), 1, tail[:1200])
            continue
        m = re.match(r"^(.+?)\s+[-–—]\s+(.+)$", value)     # «Магическая фокусировка - кристалл»
        if m and not _catalog(value):
            whole = f"{m.group(1)}: {m.group(2)}"
            if _catalog(whole):
                put(value, _catalog(whole), 1, "")
                continue
        frags = []
        parts = re.split(r"[,;]\s*(?![^()]*\))", value) if value else []
        room = (MAX_ITEMS - len(keys)) * 2           # кусков строки с запасом: часть из них — пояснения и деньги
        spill = [x.strip() for x in parts[room:] if x.strip()]       # что сверх предела — текстом, одной строкой
        for f in parts[:room]:
            f = f.strip()
            if f and frags and _continues(f) and not _catalog(f.rstrip(". ")):
                frags[-1][1].append(f.rstrip(". "))    # «Контейнер для свитков, битком набитый …» — одна вещь с заметкой
            elif f:
                frags.append((f, []))
        if not frags and label:
            frags = [(label, [])]
            label = None
        late = []
        for f, tail in frags:
            if len(keys) >= MAX_ITEMS:
                late += [f] + tail
                continue
            got = _money(f)
            if got:                           # «5 зм» — в монеты
                add_money(got)
                if tail:
                    rest.append(", ".join(tail))
                continue
            mt = _MONEY_TAIL.match(f.rstrip(". "))
            if mt:                            # «поясной кошель с 15 зм» — кошель, а 15 зм — в монеты
                add_money(_money(mt.group(2)))
                f = mt.group(1)
            name, qty = _qty(f.rstrip(". "))
            note = ""
            pm = re.match(r"^(.*?)\s*\((.+)\)\s*$", name)
            hit = _catalog(name)
            if not hit and pm:
                hit = _catalog(pm.group(1)) or _catalog(pm.group(2))
                note = pm.group(1) if hit and _catalog(pm.group(2)) is hit else pm.group(2) if hit else ""
            if not hit and label:
                hit = _catalog(f"{label} {name}")
            if tail:
                note = ", ".join(([note] if note else []) + tail)
                note = note[:1].upper() + note[1:]
            if hit or (len(name) <= 60 and len(_words(name)) <= 7):
                put(name, hit, qty, note)
            else:
                full = ", ".join([f] + tail)
                rest.append(full if not label else f"{label}: {full}")
        if late or spill:
            over = True
            rest.append((f"{label}: " if label else "") + ", ".join(late + spill))
    merged = {}
    for name, hit, qty, note in items:     # одна вещь в двух строках («Оружие: …» и «Снаряжение: …») — один раз
        k = hit["id"] if hit else _key(name)
        if k in merged:
            old = merged[k]
            merged[k] = (old[0], hit, max(old[2], qty), old[3] or note)
        else:
            merged[k] = (name, hit, qty, note)
    if over and cut is not None:
        cut.append(f"Вещи из «Снаряжения» сверх {MAX_ITEMS} — остальной список сохранён текстом")
    return list(merged.values()), rest, money


# ---------- владения ----------

def parse_prof(paras, cut=None):
    """Владения из текста LSS: (найденные [(запись справочника владений, строка LSS)],
    строки-остатки [(вид, текст, [незнакомые куски])], черты [черта]) — «Черты: Подвижный» в «Владениях» тоже бывает.
    Названий сверяется не больше MAX_PROFS: остальные сайт не читает, а в cut (если дан) — строка об этом."""
    idx, found, rest, feats = _idx("prof"), [], [], []
    known = P.index()
    room, over = MAX_PROFS, False
    for para in paras:
        p = re.sub(r"^[\s•·\-–—*+]+", "", para).strip()
        m = re.match(r"^([^:]{1,40}):\s*(.*)$", p) or re.match(r"^([^:]{1,40}?)\s+[-–—]+\s+(.*)$", p)
        label, value = (m.group(1).strip(), m.group(2)) if m and len(_words(m.group(1))) <= 3 else ("", p)
        lw = _plain(label)
        kind = next((k for stem, k in PROF_KIND if lw.startswith(_plain(stem))), None)
        if kind in ("save", "skill"):
            continue                     # спасброски и навыки — по отметкам LSS
        head, dot, _tail = value.partition(". ")
        if dot and "," not in head:      # «Набор травника. Владение этим набором позволяет…» — правило, не список
            value = head
        if room <= 0:                    # дальше сайт не читает
            over = over or bool(p)
            continue
        if kind == "feat":
            parts = re.split(r"[,;]", value)
            over = over or len(parts) > room
            parts = parts[:room]
            room -= len(parts)
            for f in parts:
                ft = _idx("feats").find(f.strip(" ."))
                if ft:
                    feats.append(ft)
                elif f.strip(" ."):
                    rest.append(("other", f"{label}: {f.strip(' .')}", [f.strip(" .")]))
            continue
        kinds = [kind] if kind else ["armor", "weapon", "tool", "language"]
        left = []
        parts = re.split(r"(?:[,;]|\s+и\s+)(?![^()]*\))", value)      # запятые в скобках — не разделители
        over = over or len(parts) > room
        parts = parts[:room]
        room -= len(parts)
        for f in parts:
            f = re.sub(r"\(.*?\)", " ", f).strip(" .")
            if not f or _plain(f) in ("нет", "-", "—", "none"):
                continue
            hit = None
            for k in kinds:
                al = k in ("language", "tool") and HB.alias_rid(k, f)
                hit = (al and known.get(f"{k}:{al}")) or idx[k].find(f) or (label and idx[k].find(f"{f} {label}"))
                if hit:
                    break
            words = f.split()
            if not hit and kind == "language" and len(words) > 1:     # «Общий Подземный» — без запятой
                each = [idx["language"].find(w) for w in words]
                if all(each):
                    found += [(e, w) for e, w in zip(each, words)]
                    continue
            if hit:
                found.append((hit, f))
            elif not kind and _idx("feats").find(f):      # «Подвижный» без подписи — черта
                feats.append(_idx("feats").find(f))
            else:
                left.append(f)
        if left:
            rest.append((kind or "other", (f"{label}: " if label else "") + ", ".join(left), left))
    if over and cut is not None:
        cut.append(f"Владения сверх {MAX_PROFS} названий — дальше сайт их не читает")
    return found, rest, feats


# ---------- сборка героя ----------

def _share(extra, data, calc):
    """Разложить владения сверх положенных по выборам героя: ({место: [id]}, {набор подкласса: [навык]}, остаток).
    Сначала обязательные места (класс, раса, предыстория, черты, замены повторов), затем навыки подкласса, затем
    необязательные («До двух языков носителя»)."""
    must, sets, may = [], [], []
    for c in P.resolve(data)["choices"]:
        free = c["n"] - len(c.get("selected") or [])
        (may if c.get("optional") else must).extend([(c["id"], c["pool"])] * max(0, free))
    expert = set(data.get("expertise") or [])
    for set_id, slot in (calc.get("slots") or {}).items():
        spec = class_options.OPTIONS.get(set_id) or {}
        if spec.get("type") != "skill" or set_id == "skilled_skills" or not slot.get("n"):
            continue                 # «Одарённый» — среди мест черты
        if spec["mode"] == "expert" and not spec.get("from"):
            continue                 # «Хитрец» удваивает уже известный навык, а не даёт новый
        pool = [s for s in spec.get("from") or D.ALL_SKILLS if spec["mode"] != "expert" or s in expert]
        (may if spec.get("optional") else sets).extend([("set:" + set_id, P.ids("skill", pool))] * slot["n"])
    got = P.distribute(extra, must + sets + may)
    used = {x for v in got.values() for x in v}
    return ({k: v for k, v in got.items() if not k.startswith("set:")},
            {k[4:]: [x[6:] for x in v] for k, v in got.items() if k.startswith("set:")},
            [x for x in extra if x not in used])


ABSENT_KIND = {"language": "Язык", "tool": "Инструмент"}


def _absent(data, lss_ids, rest, extra):
    """Языки и инструменты, которые сайт даёт сам, а в файле их нет: [{id, name, kind, source, drop}] — «Оставить» или
    «Убрать у героя». Только если в файле вообще перечислены языки (инструменты); тайные языки в LSS обычно не пишут.
    drop — по умолчанию «Убрать»: взамен расового в файле есть другое того же вида (не больше, чем таких других)."""
    kn, defs, out = P.index(), P.rules(), {}
    kinds = {i.split(":", 1)[0] for i in lss_ids} | {k for k, _t, _l in rest}
    spare = {k: sum(1 for x in extra if kn[x]["kind"] == k) + sum(len(left) for kind, _t, left in rest if kind == k)
             for k in ABSENT_KIND}
    for key in P.active_sources(data):
        src = defs.get(key) or {"fixed": []}
        for i in src["fixed"]:
            r = kn[i]
            if r["kind"] not in ABSENT_KIND or r["kind"] not in kinds or r.get("group") == "тайный" or i in lss_ids:
                continue
            row = out.setdefault(i, {"id": i, "name": r["name"], "kind": r["kind"], "sources": [], "race": True})
            row["sources"].append(src["name"])
            row["race"] = row["race"] and key.startswith(("race:", "sub:"))
    for row in out.values():
        row["drop"] = row.pop("race") and spare[row["kind"]] > 0
        spare[row["kind"]] -= row["drop"]
        row["source"] = "; ".join(row.pop("sources"))
    return list(out.values())


def read_drops(absent, form):
    """Что из rep["absent"] убрать у героя: {id}. Нет полей формы (старая страница) — ничего."""
    sent = {form.get(f"x{i}-k"): form.get(f"x{i}") for i in range(len(P.index())) if form.get(f"x{i}-k")}
    return {r["id"] for r in absent if sent.get(r["id"]) == "drop"}


def _feature_names(calc):
    """Названия умений, которые сайт показывает сам: класс и подкласс, раса, предыстория, черты."""
    names = set()
    for p in MC.parts(calc):
        if p.get("cls"):
            names |= {_key(f[1]) for f in classes_data.features_up_to(p["cls"]["id"], (p.get("subclass") or {}).get("id"), p["level"])}
    for src in (calc.get("race") or {}, calc.get("subrace") or {}):
        names |= {_key(t[0]) for t in src.get("traits") or [] if isinstance(t, (list, tuple)) and t}
    bg = calc.get("background") or {}
    if isinstance(bg.get("feature"), (list, tuple)) and bg["feature"]:
        names.add(_key(bg["feature"][0]))
    names |= {_key(f["name"]) for f in calc.get("feats") or []}
    return names - {""}


def _para_title(p):
    own = lss_skills.caps_title(p)              # «БОЖЕСТВЕННЫЙ КАНАЛ: СИЯНИЕ РАССВЕТА - …» — так пишет сам сайт
    if own:
        return own
    p = re.sub(r"^(умение предыстории|черта)\s*:\s*", "", p.strip(), flags=re.I)
    caps = re.match(r"^((?:[А-ЯЁ]{2,}[ -]?){2,})\s+(?:\d|[А-ЯЁ]?[а-яё])", p)      # «СЖАТИЕ МАГИИ При накладывании…» — заголовок без знака
    if caps:
        return caps.group(1).strip()
    return re.split(r"\.\s|\s\((?=ур|\d)|\s[—–-]\s|:", p, maxsplit=1)[0]        # «Могильные вопли (3к6)»


def _by_group(paras):
    """[(абзац, группа)]: группа — заголовок раздела, который сайт сам пишет в файл («Черты:», «Раса (Тифлинг):»), или ""."""
    out, group = [], ""
    for p in paras:
        if lss_skills.is_group_title(p):
            group = p.strip()
        else:
            out.append((p, group))
    return out


def drop_known(text, names, own=()):
    """«Выбранные умения» из файла без того, что у героя уже есть: names — названия его умений, own — его свои строки."""
    names, own = {_key(n) for n in names}, {_key(x) for x in own}
    return "\n".join(p for p in str(text or "").split("\n") if _key(p) not in own and _key(_para_title(p)) not in names)


def _item_form(name, hit, qty, note, weapon=None):
    """Поля формы предмета: из справочника (как «+ Предмет») или своя вещь; weapon — оружие LSS без справочника."""
    if hit:
        form = I.catalog_form(hit["name"]) or {"name": hit["name"], "kind": "other"}
        form["qty"] = str(qty)
        if note:
            form["notes"] = (note + ("\n" + form["notes"] if form.get("notes") else ""))[:1200]
        return form
    form = {"name": name[:100], "kind": "other", "qty": str(qty), "weight": "0", "notes": note[:1200]}
    if weapon:
        dm = re.match(r"^\s*(\d+\s*[кd]\s*\d+)\s*([+\-−]\s*\d+)?\s*([а-яё]+)?", _str(weapon.get("dmg")), re.I)
        form.update(kind="weapon", damage=re.sub(r"\s+", "", dm.group(1)).replace("d", "к") if dm else "",
                    dtype=dm.group(3) if dm and dm.group(3) else "", ability=_str(weapon.get("ability")) or "auto")
    return form


# строки, которые в «Атаки» файла пишет сам сайт (print_export.py) у героя с несколькими классами
OWN_LINES = re.compile(r"Кости хитов: \d+к\d+|[А-ЯЁа-яё ]+ \d+: Сл заклинаний \d+, атака")


def build(h, clean, methods=("standard", "pointbuy", "manual"), pb_total=D.POINT_BUY_TOTAL, multi=True):
    """Герой сайта из персонажа LSS (без базы): {"name", "data", "items", "coins", "report"}.
    clean — очистка листа, как у конструктора (app.clean_character_data)."""
    d, wrap = h["data"], h["wrap"]
    info, sub_info, text = d.get("info") or {}, d.get("subInfo") or {}, d.get("text") or {}
    rep = {"rows": [], "missing": [], "differs": [], "skipped": [], "texts": [], "unknown": []}
    miss, cut = rep["missing"], rep["skipped"]
    cut += h.get("cut") or []           # что файл держит сверх пределов (_fit) — видно в «Не переносится»
    val = lss_values.read(d)             # числа — как их показывает LSS: с бонусами, щитом и формулами
    speed_lss, lss_saves = val["speed"], val["saves"]

    def unk(kind, name, guess=None, rec=None, hint=""):
        """Незнакомое из файла: Мастер решит на шаге предпросмотра — в справочник, «то же, что…» или только у героя."""
        name = _str(name, 100).strip(" .,;")
        name = name[:1].upper() + name[1:]
        k = HB.key_of(name)
        if not k or any(u["kind"] == kind and u["key"] == k for u in rep["unknown"]):
            return
        if kind == "item" and any(u["kind"] == "tool" and u["key"] == k for u in rep["unknown"]):
            return                  # «Музыкальные ложки» и во владениях, и в снаряжении — одна запись: инструмент
        rep["unknown"].append({"kind": kind, "name": name, "key": k, "guess": guess,
                               "rec": dict(rec or {}, name=name), "hint": hint})

    name = _str((d.get("name") or {}).get("value") if isinstance(d.get("name"), dict) else d.get("name"), 100)
    if not name:
        name = "Герой из LSS"
        miss.append(("Имя", "в файле пустое — герой назван «Герой из LSS», имя можно сменить в листе"))

    def row(label, lss, site, ok):
        rep["rows"].append({"label": label, "lss": lss or "—", "site": site or "—",
                            "state": "ok" if ok is True else "approx" if ok == "approx" else "miss" if lss else "none"})

    # класс, уровень, подкласс
    cls_text = _str(info.get("charClass"), 200)
    found = match_classes(cls_text)
    cls_id = str(info["charClass"].get("id") or "") if isinstance(info.get("charClass"), dict) else ""
    if not any(r[0] for r in found) and cls_id in D.CLASSES_BY_ID:      # лист из мастера создания LSS помнит класс и по id
        found = [(D.CLASSES_BY_ID[cls_id], 0, cls_text, "")]
    dice = lss_values.dice(d)
    lvl_raw = _val(info.get("level"))
    level = _int(lvl_raw, 0, 0, 20) or 1
    mine_cls, split_guess = split_levels(found, level, dice)
    named = {class_word(w)["id"] for w in re.findall(r"[A-Za-zА-Яа-яЁё]+", cls_text) if class_word(w)}
    heads = [c for c, _n in mine_cls if set(c["saves"]) <= lss_saves]
    lead = heads[0] if len(mine_cls) > 1 and heads and heads[0] is not mine_cls[0][0] else None
    if lead:                    # спасброски даёт только самый первый класс: по ним видно, с какого герой начинал
        mine_cls.sort(key=lambda r: r[0] is not lead)
    whole = sum(n for _c, n in mine_cls)
    path = [c["id"] for c, n in mine_cls for _ in range(n)] if len(mine_cls) > 1 and whole <= MC.MAX_LEVEL else []
    if len(mine_cls) > 1 and not (multi and path):
        miss.append(("Класс", f"«{cls_text}» — " + ("мультикласс в кампании выключен" if path else "уровней больше 20")
                     + f": взят один класс — {mine_cls[0][0]['name'].lower()}, все уровни его"))
        path = []
    cls = mine_cls[0][0] if path else next((r[0] for r in found if r[0]), None)
    by_cls = [(c, n) for c, n in mine_cls] if path else [(cls, level)] if cls else []
    row("Класс", cls_text, MC.label([{"id": c["id"], "level": n} for c, n in by_cls]) if path else cls and cls["name"],
        ("approx" if split_guess or any(c["id"] not in named for c, _n in by_cls) else True) if cls else None)
    if cls_text and not cls:
        miss.append(("Класс", f"«{cls_text}» — такого класса на сайте нет, выберите класс в листе"))
    elif len(found) > 1:
        for t in (r[2] for r in found if not r[0]):
            miss.append(("Класс", f"«{t}» — такого класса на сайте нет"))
    if path and split_guess:
        rep["differs"].append("Уровни классов в файле не названы: " + MC.label([{"id": c["id"], "level": n} for c, n in by_cls])
                              + " — так разложил сайт, поправьте в листе")
    if path and [n for _c, n in mine_cls] != [r[1] for c, _n in mine_cls for r in found if r[0] is c] and not split_guess and all(r[1] for r in found if r[0]):
        rep["differs"].append(f"Уровни классов: в поле «класс» — «{cls_text}», а уровень героя и кости хитов в файле другие — взято по ним")
    if path and lead:
        rep["differs"].append(f"Первый класс — {lead['name'].lower()}: в файле отмечены его спасброски, а их даёт только первый")
    extra_dice = {k: n for k, n in dice.items() if k not in {c["hit_die"] for c, _n in mine_cls}}
    if extra_dice and cls:
        miss.append(("Класс", "кости хитов в файле — " + " + ".join(f"{n}к{k}" for k, n in sorted(dice.items(), reverse=True))
                     + ", а класса с костью " + " и ".join(f"к{k}" for k in sorted(extra_dice, reverse=True)) + " в поле «класс» нет"))
    if path:
        if _int(lvl_raw, 0) and whole != level:
            rep["differs"].append(f"Уровень: в LSS {level}, а у классов вместе {whole} — взято {whole}")
        level = whole
    row("Уровень", str(lvl_raw or ""), str(level), True if _int(lvl_raw, 0) == level else "approx" if path else None)
    sub_text = _str(info.get("charSubclass"), 150)
    got_subs, sub_left = read_subclasses(sub_text, [c for c, _n in by_cls], {r[0]["id"]: r[3] for r in found if r[0] and r[3]})
    subs, sub_exact = {k: s for k, (s, _sure) in got_subs.items()}, all(sure for _s, sure in got_subs.values())
    sub_said = sub_text or " / ".join(r[3] for r in found if r[3])
    guessed = []
    if not sub_said or path:            # поле пустое (или названы не все) — ищем в тексте умений
        said_all = [p for k in ("traits", "features", "attacks") for p in doc_paras(text.get(k))]
        for c, n in by_cls:
            if c["id"] in subs:
                continue
            s, by, own_sub = guess_subclass(c, n, said_all)
            if s:
                subs[c["id"]] = s
                guessed.append((s["name"], ", ".join(f"«{x}»" for x in by[:3])))
            elif own_sub and not path:
                sub_left.append(own_sub)
    if guessed:
        rep["guessed"] = {"name": " / ".join(n for n, _b in guessed), "by": ", ".join(b for _n, b in guessed)}
    sub = subs.get(cls["id"]) if cls else None
    sub_field, sub_said = bool(sub_said), sub_said or (sub_left[0] if sub_left else "")
    if sub_said or subs or any(n >= c["subclass_level"] for c, n in by_cls):
        row("Подкласс", "в тексте умений" if guessed and not sub_field else sub_said, " / ".join(subs[c["id"]]["name"] for c, _n in by_cls if c["id"] in subs),
            True if subs and sub_exact and not guessed and not sub_left else "approx" if subs else None)
    for t in sub_left:
        miss.append(("Подкласс", f"«{t}» — на сайте такого нет, выберите подкласс в листе"))

    race_text, sub_race = _str(info.get("race"), 100), _str(info.get("subrace"), 75)
    if sub_race and _key(sub_race) not in _key(race_text):          # мастер создания LSS пишет разновидность отдельно
        race_text = f"{race_text} ({sub_race})" if race_text else sub_race
    race, subrace, race_ok = match_race(race_text)
    race_name = race and (race["name"] + (f" ({subrace['name']})" if subrace and race["id"] != "human" else ""))
    row("Раса", race_text, race_name, True if race_ok else "approx" if race else None)
    if race_text and not race:
        sp = min(speed_lss, 120) if speed_lss else 30
        unk("race", race_text, rec={"speed": sp, "grants": {"fixed": [], "choices": []}},
            hint=f"своя раса, скорость {sp} фт.; особенности, языки и прибавки допишете в справочнике")
    elif race and not race_ok:
        unk("race", race_text, guess={"id": race["id"], "name": race["name"]},
            rec={"speed": race.get("speed") or 30, "grants": {"fixed": [], "choices": []}},
            hint=f"сейчас взята раса «{race['name']}»")

    bg_text = _str(info.get("background"), 100)
    bg, bg_ok = match_background(bg_text)
    row("Предыстория", bg_text, bg and bg["name"], True if bg_ok else "approx" if bg else None)
    if bg_text and not bg:
        unk("background", bg_text, rec={"grants": {"fixed": [], "choices": []}},
            hint="своя предыстория; владения и особенность допишете в справочнике")
    elif bg and not bg_ok:
        unk("background", bg_text, guess={"id": bg["id"], "name": bg["name"]},
            rec={"grants": {"fixed": [], "choices": []}}, hint=f"сейчас взята предыстория «{bg['name']}»")

    al_text = _str(info.get("alignment"), 50)
    al = match_alignment(al_text)
    row("Мировоззрение", al_text, al and al["name"], bool(al) or None)
    if al_text and not al:
        miss.append(("Мировоззрение", f"«{al_text}» — не разобрать, выберите в листе"))

    # характеристики (база подбирается так, чтобы итог совпал с LSS)
    lss_scores, no_score = {}, []
    for a in D.ABILITY_IDS:
        v = val["scores"].get(a, 0)
        lss_scores[a] = v or 10
        if not v:
            no_score.append(ABIL_NAME[a])
    if no_score:
        miss.append(("Характеристики", "нет в файле: " + ", ".join(no_score) + " — стоит 10"))

    # навыки и спасброски
    skills = [s for s, p in val["skills"].items() if s in SKILL_NAME and p]
    expert = [s for s in skills if val["skills"][s] == 2]

    # черты: «Черта: …» из выгрузки сайта и абзацы, озаглавленные названием черты
    feat_paras = doc_paras(text.get("features")) + [p for p, g in _by_group(doc_paras(text.get("traits"))) if g in ("", "Черты:")]
    feats = []
    for p in feat_paras:
        t = _para_title(p)
        f = _idx("feats").find(t) if (p.lower().startswith("черта") or _key(t) in _idx("feats").exact) else None
        if f and f["id"] not in feats:
            feats.append(f["id"])

    prof_found, prof_rest, prof_feats = parse_prof(doc_paras(text.get("prof")), cut)
    feats += [f["id"] for f in prof_feats if f["id"] not in feats]
    spells, spells_missing, spells_rest, spells_other = parse_spells(text, wrap, cut)

    raw = {"class": cls["id"] if cls else "", "subclass": sub["id"] if sub else "", "level": level,
           "race": race["id"] if race else "", "subrace": subrace["id"] if subrace else "",
           "background": bg["id"] if bg else "", "alignment": al["id"] if al else "",
           "abilities_base": dict(lss_scores), "abilities_extra": {a: 0 for a in D.ABILITY_IDS},
           "skills": [], "expertise": expert, "feats": feats, "proficiency_version": 1}      # навыки раздаст _share ниже
    if path:
        raw.update(class_path=path, subclasses={k: s["id"] for k, s in subs.items()})
    data0 = clean(raw)
    calc0 = D.compute(data0)
    # база = итог LSS − всё, что сайт прибавит сам (раса, черты, «Дикий чемпион»)
    for _ in range(2):
        scores = {a["id"]: a["score"] for a in calc0["abilities"]}
        if all(scores[a] == lss_scores[a] for a in D.ABILITY_IDS):
            break
        for a in D.ABILITY_IDS:
            raw["abilities_base"][a] = max(1, min(30, raw["abilities_base"][a] + lss_scores[a] - scores[a]))
        data0 = clean(raw)
        calc0 = D.compute(data0)
    base = raw["abilities_base"]
    raw["ability_method"] = "manual"
    if sorted(base.values()) == sorted(D.STANDARD_ARRAY) and "standard" in methods:
        raw["ability_method"] = "standard"
    elif all(8 <= v <= 15 for v in base.values()) and sum(D.POINT_BUY_COST[v] for v in base.values()) == pb_total \
            and "pointbuy" in methods:
        raw["ability_method"] = "pointbuy"
    rule, _, _ = D.race_asi_selection({}, race, subrace)
    rep["abilities"] = [{"id": a["id"], "short": a["short"], "lss": lss_scores[a["id"]], "base": base[a["id"]],
                         "plus": a["score"] - base[a["id"]]} for a in calc0["abilities"]]
    rep["abil_note"] = ("Прибавки расы на выбор сайт не угадывает: они не выбраны, итог — как в LSS. Если выберете их "
                        "в листе, уменьшите базу на столько же.") if rule else ""

    # владения: что сайт и так даёт (класс, раса, предыстория) — пропускаем; остальное — в выборы, потом сверх них
    owned = set(calc0["proficiencies"]["owned"])
    extra = [x for x in P.ids("skill", skills) if x not in owned]
    for r, _f in prof_found:
        if r["id"] not in owned and r["id"] not in extra:
            extra.append(r["id"])
    extra += [x for x in val["profs"] if x not in owned and x not in extra]        # галочки доспехов и оружия
    cls_saves = set((cls or {}).get("saves") or [])
    extra += [f"save:{a}" for a in D.ABILITY_IDS if a in lss_saves and a not in cls_saves
              and f"save:{a}" not in owned]
    res = P.resolve(data0)
    shared, sub_skills, extra = _share(extra, data0, calc0)
    choices = {c["id"]: list(c.get("selected") or []) + shared[c["id"]] for c in res["choices"] if c["id"] in shared}
    if sub_skills:
        raw["choices"] = {**(data0.get("choices") or {}), **sub_skills}
        doubled = {s for k, v in sub_skills.items() if class_options.OPTIONS[k]["mode"] == "expert" for s in v}
        raw["expertise"] = [s for s in expert if s not in doubled]       # компетентность даёт само умение («Благословение знаний»)
    no_src = [SKILL_NAME[x[6:]] for x in extra if x.startswith("skill:")]
    if no_src:
        why = "для них не хватило выборов класса, расы, предыстории и черт" if bg else \
            "класс и раса столько не дают; скорее всего, они от предыстории — выберите её"
        rep["differs"].append(f"Навыки без источника: {', '.join(no_src)}. Отмечены в LSS, но {why}. У героя они остались, "
                              f"проверка листа о них напомнит")
    # что сайт даёт сам, а в LSS этого нет, — решает тот, кто загружает: «Оставить» или «Убрать у героя»
    rep["absent"] = _absent(data0, {r["id"] for r, _f in prof_found}, prof_rest, extra)
    if choices:
        raw["proficiency_choices"] = {**(data0.get("proficiency_choices") or {}), **choices}
    raw["proficiency_ids"] = list(dict.fromkeys(list(data0.get("proficiency_ids") or []) + extra))
    known = P.index()
    rep["prof_added"] = [known[x]["name"] for x in [y for v in choices.values() for y in v] + extra
                         if x in known and not x.startswith("skill:")]
    raw["languages"] = "\n".join(t for k, t, _l in prof_rest if k == "language")[:2400]
    raw["proficiencies"] = "\n".join(t for k, t, _l in prof_rest if k != "language")[:2400]
    for k, t, left in prof_rest:
        if k == "language":
            for f in left:
                unk("language", f, rec={"group": "авторский"}, hint="свой язык; у героя — владение им")
        elif k == "tool":
            for f in left:
                low = _plain(f"{t} {f}")
                grp = "music" if "музык" in low else "games" if "игров" in low else "artisan" if "ремесл" in low else "kit"
                unk("tool", f, rec={"section": "gear", "kind": "tool", "tool_group": grp},
                    hint="свой " + {"music": "музыкальный инструмент", "games": "игровой набор", "artisan": "инструмент ремесленника",
                                    "kit": "инструмент"}[grp] + "; у героя — владение им")
        else:
            miss.append(("Владения", f"«{t}» — нет в справочнике владений, сохранено текстом у героя"))
    no_save = [ABIL_NAME[a] for a in D.ABILITY_IDS if a in cls_saves and a not in lss_saves]
    if lss_saves and no_save:
        rep["differs"].append(f"Спасброски: в LSS не отмечены {', '.join(no_save)} — сайт даёт их по классу")

    # заклинания: что сайт даёт сам (раса, умения класса), не дублируется
    auto = {sp["id"] for sp in calc0["spells"]}
    rep["spells_auto"] = [sp["name"] for sp in spells if sp["id"] in auto]
    mine = [sp for sp in spells if sp["id"] not in auto]
    raw["spell_ids"] = [sp["id"] for sp in mine]
    rep["spells"] = [{"name": sp["name"], "level": sp["level"]} for sp in sorted(mine, key=lambda x: (x["level"], x["name"]))]
    rep["spells_missing"] = spells_missing
    cards = read_cards(wrap)
    if cards["lost"]:
        named = len([sp for sp in spells if sp not in cards["found"]] + [x for x in spells_missing if x not in cards["named"]])     # что пришло не карточкой, а текстом листа
        miss.append(("Заклинания", f"не узнано карточек: {cards['lost']} — они не из основных правил, а в файле LSS у них только номер. "
                     + ("Скорее всего, эти заклинания уже взяты из текста листа — сверьте список" if named >= cards["lost"]
                        else "Добавьте эти заклинания в листе")))
    rep["spells_other"] = [TEXT_NOTES.get(re.sub(r"-\d+$", "", k), k) for k in spells_other]
    for f in spells_missing:
        miss.append(("Заклинание", f"«{f}» — нет в справочнике заклинаний сайта"))
    wizard = next((n for c, n in by_cls if c["id"] == "wizard"), 0)
    if wizard and mine:                 # в LSS у волшебника «Книга» и «Подготовлено» — разные списки карточек
        ready = [sp["id"] for sp in mine if sp["id"] in cards["prepared"]]
        limit = D.prepared_limit("wizard", wizard, {"int": lss_scores["int"] // 2 - 5})
        if ready and (cards["book"] or len(ready) <= limit):
            raw["prepared_ids"] = ready
        else:
            rep["differs"].append("Волшебник: все заклинания легли в книгу — подготовленные на день отметьте в листе")

    # тексты
    pers = {"traits": "personality", "ideals": "ideals", "bonds": "bonds", "flaws": "flaws"}
    raw["personality"] = {k: "\n".join(doc_paras(text.get(src)))[:2400] for k, src in pers.items()}
    raw["backstory"] = "\n\n".join(doc_paras(text.get("background")))[:30000]
    raw["age"] = _str(sub_info.get("age"), 50)
    raw["appearance"] = {k: _str(sub_info.get(k), 50 if k in ("height", "weight") else 75)
                         for k in ("height", "weight", "eyes", "skin", "hair")}
    raw["appearance"]["description"] = "\n".join(doc_paras(text.get("appearance")))[:3600]
    for label, src in (("Черты характера", "personality"), ("Идеалы", "ideals"), ("Привязанности", "bonds"),
                       ("Слабости", "flaws"), ("История героя", "background"), ("Внешность", "appearance")):
        if doc_paras(text.get(src)):
            rep["texts"].append(label)
    if any(_str(sub_info.get(k)) for k in ("age", "height", "weight", "eyes", "skin", "hair")):
        rep["texts"].append("Возраст, рост, вес, глаза, кожа, волосы")
    # умения: то, что сайт знает сам, не повторяем
    calc_names = _feature_names(D.compute(clean(raw)))
    kept, known_n = [], 0
    paras = [p for p, _g in _by_group(doc_paras(text.get("traits")))] + doc_paras(text.get("features"))
    titles = [_key(_para_title(p)) for p in paras]
    for i, p in enumerate(paras):
        # за умением идёт абзац без своего названия («Если вы потратите 1 минуту…») — его пояснение: не отрываем от заголовка
        tail = i + 1 < len(paras) and titles[i + 1] not in calc_names and len(titles[i + 1].split()) > 5 and not lss_skills.caps_title(p)
        if titles[i] in calc_names and not tail:
            known_n += 1
        else:
            kept.append(p)
    raw["features"] = "\n".join(kept)[:10000]
    rep["features_known"], rep["features_kept"] = known_n, len(kept)
    if kept:
        rep["texts"].append("Умения и особенности — в «Выбранные умения»")

    # снаряжение
    eq_items, eq_rest, eq_money = parse_equipment(doc_paras(text.get("equipment")), cut)
    have = {(hit["id"] if hit else _key(nm)) for nm, hit, _q, _n in eq_items}
    weapons = [w for w in d.get("weaponsList") or [] if isinstance(w, dict) and _str(w.get("name"))
               and not re.match(r"(безоруж|рукопаш|unarmed)", _plain(_str(w.get("name"))))]
    wforms = []
    for w in weapons:
        wname, wqty = _qty(_str(w.get("name"), 100))
        pm = re.match(r"^(.*?)\s*\((.+)\)\s*$", wname)
        hit = _catalog(wname) or (pm and _catalog(pm.group(1)))
        notes = []
        if _str(w.get("mod")) not in ("", "+0", "0", "-0"):
            notes.append(f"В LSS: бонус атаки {_str(w.get('mod'))} сверх характеристики и мастерства")
        if _str(w.get("notes")):
            notes.append(_str(w.get("notes"), 500))
        if (hit["id"] if hit else _key(wname)) in have:
            continue
        have.add(hit["id"] if hit else _key(wname))
        wforms.append(_item_form(wname, hit, wqty, "; ".join(notes), weapon=None if hit else w))
    forms = [_item_form(nm, hit, q, n) for nm, hit, q, n in eq_items] + wforms
    for at in d.get("attunementsList") or []:
        nm = _str(at.get("value"), 100) if isinstance(at, dict) else ""
        if not nm:
            continue
        f = next((x for x in forms if _key(x["name"]) == _key(nm)), None)
        if f is None:
            hit = _catalog(nm)
            f = _item_form(nm, hit, 1, "")
            f["kind"] = f["kind"] if hit else "magic"
            forms.append(f)
        f["attunement"] = "1"
        f["_attuned"] = bool(at.get("checked"))
    items, worn = [], set()
    if len(forms) > MAX_ITEMS:
        cut.append(f"Вещи сверх {MAX_ITEMS} — в файле их {len(forms)} вместе с оружием и настройкой")
    for f in forms[:MAX_ITEMS]:
        attuned = f.pop("_attuned", False)
        nm, kind, qty, weight, idata = I.clean_item(MultiDict({**f, "props": list(f.get("props") or [])}))
        if kind in ("armor", "shield") and kind not in worn:
            idata["equipped"] = True
            worn.add(kind)
        if attuned and idata.get("attunement"):
            idata["attuned"] = True
        items.append({"name": nm, "kind": kind, "qty": qty, "weight": weight, "data": idata,
                      "catalog": bool(idata.get("srd"))})
    rep["items"] = [{"name": it["name"], "qty": it["qty"], "catalog": it["catalog"], "worn": it["data"].get("equipped")}
                    for it in items]
    for it in items:
        if it["catalog"]:
            continue
        dat = it["data"]
        if it["kind"] == "weapon" and dat.get("damage"):
            dmg = " ".join(x for x in (dat.get("damage"), dat.get("dtype")) if x)
            unk("item", it["name"], rec={"section": "weapons", "damage": dat["damage"], "dtype": dat.get("dtype") or "",
                                         "ranged": bool(dat.get("ranged"))}, hint=f"своё оружие: {dmg}")
        else:
            gk = {"magic": "magic", "consumable": "consumable", "ammo": "ammo", "tool": "tool"}.get(it["kind"], "gear")
            unk("item", it["name"], rec={"section": "gear", "kind": gk, "weight": it.get("weight") or None},
                hint="своя вещь справочника" + (" (магический предмет)" if gk == "magic" else ""))
    coins_raw = d.get("coins") or {}
    coins = {c: _int(_val(coins_raw.get(c)), 0, 0, 10**7) for c, _ in COINS}
    if eq_money:     # «…, поясной кошель с 15 зм» в тексте: в монеты, если поля монет LSS пусты, — иначе их не удвоить
        said = ", ".join(f"{eq_money[c]} {label}" for c, label in COINS if eq_money.get(c))
        if any(coins.values()):
            rep["texts"].append(f"Деньги из текста «Снаряжение» ({said}) не добавлены: монеты взяты из полей LSS")
        else:
            coins = {c: eq_money.get(c, 0) for c, _ in COINS}
            rep["texts"].append(f"Монеты — из текста «Снаряжение»: {said}")
    rep["coins"] = [(label, coins[c]) for c, label in COINS if coins[c]]

    # заметки: прочие тексты LSS и то, что не разобралось
    notes = []
    for key in sorted(text):
        base_key = re.sub(r"-\d+$", "", key)
        if base_key in TEXT_NOTES:
            paras = [p for p in doc_paras(text[key]) if base_key != "attacks" or not OWN_LINES.match(p)]
            if paras:
                notes.append(TEXT_NOTES[base_key] + ":\n" + "\n".join(paras))
                rep["texts"].append(TEXT_NOTES[base_key] + " — в «Заметки»")
        elif base_key not in ("personality", "ideals", "bonds", "flaws", "background", "appearance", "traits",
                              "features", "prof", "equipment") and not key.startswith("spells-level-"):
            paras = doc_paras(text[key])
            if paras:
                notes.append(f"{key}:\n" + "\n".join(paras))
                rep["texts"].append(f"Текст «{key}» — в «Заметки»")
    if spells_missing or spells_rest:
        notes.append("Заклинания из LSS, которые сайт не узнал:\n" + "\n".join(spells_missing + spells_rest))
    if eq_rest:
        raw["equipment"] = "\n".join(eq_rest)[:6000]
        rep["texts"].append("Описания из «Снаряжения» — в «Старый текстовый список снаряжения»")
    raw["notes"] = "\n\n".join(notes)[:10000]

    data = clean(raw)
    calc = D.compute(data)

    # хиты и КД: свои числа LSS — вручную, если сайт считает иначе
    hp_lss = val["hp"]
    if hp_lss and calc.get("hp_auto") and hp_lss != calc["hp_auto"]:
        data["hp_max"] = str(hp_lss)
        rep["differs"].append(f"Хиты: в LSS {hp_lss}, по правилам сайта {calc['hp_auto']} — записано {hp_lss} вручную")
    ac_lss = val["ac"]
    ac_auto, _how = I.armor_class(items, calc)
    if ac_lss and _int(ac_auto, 0) != ac_lss:
        data["ac"] = str(ac_lss)
        rep["differs"].append(f"КД: в LSS {ac_lss}, по надетым вещам сайт считает {ac_auto} — записано {ac_lss} вручную")
    if speed_lss and calc.get("speed") and speed_lss != calc["speed"]:     # как хиты и КД: своё число героя (раздел «Свои числа»)
        data["own_nums"] = dict(data.get("own_nums") or {}, speed=speed_lss)
        rep["differs"].append(f"Скорость: в LSS {speed_lss}, по расе и классу сайт считает {calc['speed']} — записано {speed_lss} "
                              f"своим числом")

    if "2024" in (str(wrap.get("edition")), str(wrap.get("sheetEdition"))):
        rep["differs"].append("Лист LSS — по правилам 2024 года, сайт — по правилам 2014: проверьте класс, предысторию и умения")
    avatar = d.get("avatar")
    if avatar:
        rep["skipped"].append("Портрет — LSS хранит его в интернете; загрузите картинку в листе героя")
    if d.get("resources") or any(str(k).startswith("slots-") for k in d.get("spells") or {}):
        rep["skipped"].append("Ячейки заклинаний и счётчики умений — сайт считает их сам по классу и уровню")
    exp = _str(info.get("experience"), 20)
    if exp and exp != "0":
        rep["skipped"].append(f"Опыт ({exp}) — на сайте уровень повышает Мастер")
    rep["skills"] = [SKILL_NAME[s] for s in skills]
    rep["expertise"] = [SKILL_NAME[s] for s in expert]
    rep["feats"] = [D.FEATS_BY_ID[f]["name"] for f in data.get("feats") or [] if f in D.FEATS_BY_ID]
    rep["name"] = name
    rep["title"] = ", ".join(x for x in (MC.line(calc) if path else f"{calc['class_name']} {level} ур." if calc["class_name"] else f"{level} ур.",
                                          calc["race_name"], (calc.get("background") or {}).get("name", "")) if x)
    return {"name": name, "data": data, "items": items, "coins": coins, "report": rep}


# ---------- новое для сайта: решения Мастера ----------

UNK_KIND = {"race": "Раса", "background": "Предыстория", "language": "Язык", "tool": "Инструмент", "item": "Вещь"}
UNK_HB = {"race": "race", "background": "background", "language": "language", "tool": "item", "item": "item"}
UNK_KEEP = {"race": "Выбрать в листе", "background": "Выбрать в листе", "language": "Только у героя",
            "tool": "Только у героя", "item": "Только у героя"}
UNK_DONE = {"race": "раса", "background": "предыстория", "language": "язык", "tool": "инструмент", "item": "вещь"}
UNK_MANY = {"race": "расы", "background": "предыстории", "language": "языки", "tool": "инструменты", "item": "вещи"}


def unk_choices(u):
    """[(значение, подпись)] выбора для незнакомого: «похожее» нашлось — без «выбрать в листе»."""
    out = [("add", "В справочник"), ("alias", "То же, что…")]
    if u.get("guess"):
        return [out[1], out[0]]
    return out + [("keep", UNK_KEEP[u["kind"]])]


def unk_default(u):
    return "alias" if u.get("guess") else "add"


def alias_targets(kind):
    """{название: id} того, на что можно указать «это то же, что…» (без чужих предложений «ждёт Мастера»)."""
    if kind == "race":
        return {r["name"]: r["id"] for r in HB.seen("race", D.RACES)}
    if kind == "background":
        return {b["name"]: b["id"] for b in HB.seen("background", D.BACKGROUNDS)}
    if kind in ("language", "tool"):
        return {r["name"]: r["id"].split(":", 1)[1] for r in HB.seen_catalog(list(P.index().values())) if r["kind"] == kind}
    eq = HB.seen_equipment()
    return {**{x["name"]: x["id"] for x in HB.seen("item", I.MAGIC.values())},
            **{x["name"]: x["id"] for src in ("weapons", "armor", "gear") for x in eq[src]}}


def alias_lists():
    """Подсказки поля «То же, что…»: {вид: [{v, h}]}."""
    group = {"race": lambda r: D.RARITY.get(r.get("rarity"), ""), "background": lambda b: ""}
    out = {"race": [{"v": r["name"], "h": group["race"](r)} for r in HB.seen("race", D.RACES)],
           "background": [{"v": b["name"]} for b in HB.seen("background", D.BACKGROUNDS)]}
    for kind in ("language", "tool"):
        out[kind] = [{"v": r["name"], "h": r.get("group") or ""} for r in HB.seen_catalog(list(P.index().values()))
                     if r["kind"] == kind]
    eq = HB.seen_equipment()
    out["item"] = [{"v": x["name"], "h": h} for src, h in (("weapons", "оружие"), ("armor", "доспех"), ("gear", "снаряжение"))
                   for x in eq[src]] + [{"v": x["name"], "h": "магический предмет"} for x in HB.seen("item", I.MAGIC.values())]
    return out


def read_picks(unknown, form):
    """Решения из формы: ([{u, pick, to, to_name}], {номер: ошибка}). Нет полей формы — «только у героя»
    (как было до «Нового для сайта»): по умолчанию сайт ничего в справочник не добавляет."""
    picks, errs = [], {}
    for i, u in enumerate(unknown):
        sent = form.get(f"u{i}-k") == f"{u['kind']}:{u['key']}"
        pick = form.get(f"u{i}") if sent else None
        if pick not in [c for c, _ in unk_choices(u)]:
            pick = unk_default(u) if sent else "keep"
        to_name, to = "", None
        if pick == "alias":
            to_name = _str(form.get(f"u{i}-to") if sent else "", 100).strip() or (u.get("guess") or {}).get("name", "")
            targets = alias_targets(u["kind"])
            to = next((rid for n, rid in targets.items() if HB.key_of(n) == HB.key_of(to_name)), None)
            if not to:
                errs[i] = f"На сайте нет «{to_name}» — выберите из подсказок" if to_name else "Впишите, что это на сайте"
        picks.append({"u": u, "pick": pick, "to": to, "to_name": to_name})
    return picks, errs


def apply_picks(db, picks, uid, admin, hero_name):
    """В справочник — своя запись (у игрока — «ждёт Мастера»: её видят только Мастер и этот игрок, пока Мастер не
    примет в карточке героя); «то же, что…» — запоминается. Возвращает [(вид, название, новая?, id)] для сообщения."""
    done = []
    note = f"Из файла LSS героя «{hero_name}»"[:360]
    for p in picks:
        u = p["u"]
        if p["pick"] == "add":
            rid, new = HB.add_new(db, UNK_HB[u["kind"]], u["rec"], uid, "ready" if admin else "offer", note)
            if not new and u["kind"] in ("language", "tool"):
                HB.set_alias(db, u["kind"], u["name"], rid)      # то же название, другой вид — пусть найдётся
            done.append((u["kind"], u["name"], new, rid))
        elif p["pick"] == "alias" and p["to"]:
            HB.set_alias(db, u["kind"], u["name"], p["to"])
    return done


# ---------- страницы ----------

def install(a):
    app = a.app

    def camps_or_away():
        campaigns = a.allowed_campaigns()
        if not campaigns:
            flash("Мастер ещё не добавил вас ни в одну кампанию. Попросите его об этом." if a.all_campaigns()
                  else "Сначала Мастер должен создать кампанию.", "error")
        return campaigns

    def pick_campaign(campaigns, raw):
        cid = _int(raw, 0)
        if any(c["id"] == cid for c in campaigns):
            return cid
        full = hero_limit.full(a, campaigns)
        return next((c["id"] for c in campaigns if c["id"] not in full), campaigns[0]["id"])

    def limit_block(cid):
        """Предел героев на игрока (turntables/hero_limit.py) действует и для файла."""
        no = hero_limit.refusal(a, cid)
        if no:
            flash(hero_limit.SHORT, "error")
        return no

    def zero_block(cid):
        """Игрок участвует в записках нулевой сессии: героя создают после них."""
        return not a.is_admin() and a.zero_waits(cid, a.current_user()["id"])

    def page(**kw):
        kw.setdefault("campaigns", a.allowed_campaigns())
        kw.setdefault("campaign_title", a.campaign_title)
        kw.setdefault("heroes_full", hero_limit.full(a, kw["campaigns"]))
        return render_template("lss_import.html", **kw)

    def result_for(hero, cid):
        rules = a.campaign_rules(cid)
        return build(hero, a.clean_character_data, rules["methods"], rules["pb_total"],
                     multi=a.is_admin() or rules["multiclass"] != MC.OFF)

    def choices_for(u):
        """У игрока «В справочник» — «Предложить Мастеру»: запись ждёт его решения."""
        return [(v, "Предложить Мастеру" if v == "add" and not a.is_admin() else t) for v, t in unk_choices(u)]

    def hint_for(u):
        """У игрока справочник дописывает Мастер."""
        if a.is_admin():
            return u["hint"]
        return u["hint"].replace("допишете в справочнике", "допишет Мастер").replace("своя вещь справочника", "своя вещь")

    def refused(cid, data):
        """Почему игрок не создаст такого героя: записки нулевой сессии и «Мультикласс по правилам книги»."""
        camp = next(c for c in a.allowed_campaigns() if c["id"] == cid)
        return "" if a.is_admin() else a.zero_hero_refusal(camp, a.current_user()["id"], data, True) \
            or a.class_path_refusal(None, data, a.campaign_rules(cid)) or ""

    def levels_for(res):
        """Уровень героя из файла не тот, с которого начинает кампания: [{"cid", "level", "start", "kind", "steps", "baked"}] — по строке на
        кампанию, где он расходится. Мастеру и хозяину своей кампании предела нет."""
        data, out = res["data"], []
        if a.is_admin() or not data.get("class"):
            return out
        for c in a.allowed_campaigns():
            start, level = a.campaign_rules(c["id"])["start_level"], data["level"]
            if level != start and not c["sandbox_user"]:
                out.append({"cid": c["id"], "level": level, "start": start, "kind": "low" if level < start else "high",
                            "steps": " → ".join(str(n) for n in range(level, start + 1)), "baked": level_start.baked(data, start)})
        return out

    def preview(cid, hero, res, payload, **kw):
        kw.setdefault("picks", {})
        kw.setdefault("levels", levels_for(res))
        kw.setdefault("level_picks", {})
        kw.setdefault("refusal", refused(cid, res["data"]))
        return page(step="preview", campaign_id=cid, res=res, payload=payload, rk=secrets.token_hex(12),
                    unk_choices=choices_for, unk_hint=hint_for, unk_default=unk_default, unk_kind=UNK_KIND,
                    alias_lists=alias_lists() if res["report"]["unknown"] else {}, absent_kind=ABSENT_KIND, **kw)

    @app.route("/character/import-lss", methods=["GET", "POST"])
    @a.login_required
    def character_import_lss():
        campaigns = camps_or_away()
        if not campaigns:
            return redirect(url_for("index"))
        cid = pick_campaign(campaigns, request.values.get("campaign"))
        if zero_block(cid):
            flash("Сначала записки: героя создают после них.", "ok")
            return redirect(url_for("zero_page", cid=cid))
        if limit_block(cid):
            return redirect(url_for("my_characters"))
        if request.method == "GET":
            return page(step="file", campaign_id=cid)
        f = request.files.get("file")
        raw = None
        if f and f.filename:
            raw = f.stream.read(MAX_BYTES + 1)
            if len(raw) > MAX_BYTES:
                return page(step="file", campaign_id=cid, error=f"Файл слишком большой: больше {MAX_BYTES // (1024 * 1024)} МБ.")
        elif request.form.get("payload"):
            raw = request.form["payload"]
            if len(raw) > MAX_BYTES * 2:
                abort(413)
        if raw is None:
            return page(step="file", campaign_id=cid, error="Выберите файл, который LSS отдаёт по «Скачать .json».")
        try:
            heroes = read_file(raw)
        except ValueError as e:
            return page(step="file", campaign_id=cid, error=str(e))
        pick = request.form.get("pick", "")
        whole = raw.decode("utf-8-sig", "replace") if isinstance(raw, bytes) else raw
        if len(heroes) > 1 and not pick.isdigit():
            lines = [hero_line(h) for h in heroes]
            first = next((i for i, x in enumerate(lines) if not x["empty"]), 0)
            return page(step="pick", campaign_id=cid, heroes=lines, first=first, payload=whole)
        hero = heroes[min(int(pick or 0), len(heroes) - 1)]
        one = json.dumps({**hero["wrap"], "data": hero["data"]}, ensure_ascii=False)
        return preview(cid, hero, result_for(hero, cid), one, many=len(heroes) > 1,
                       payload_all=whole if len(heroes) > 1 else "")

    @app.route("/character/import-lss/create", methods=["POST"])
    @a.login_required
    def character_import_lss_create():
        campaigns = camps_or_away()
        if not campaigns:
            return redirect(url_for("index"))
        cid = pick_campaign(campaigns, request.form.get("campaign_id"))
        uid = a.current_user()["id"]
        if zero_block(cid):
            flash("Сначала записки: героя создают после них.", "ok")
            return redirect(url_for("zero_page", cid=cid))
        if limit_block(cid):
            return redirect(url_for("my_characters"))
        raw = request.form.get("payload", "")
        if len(raw) > MAX_BYTES * 2:
            abort(413)
        try:
            hero = read_file(raw)[0]
        except ValueError as e:
            flash(str(e), "error")
            return redirect(url_for("character_import_lss", campaign=cid))
        res = result_for(hero, cid)
        picks, pick_errs = read_picks(res["report"]["unknown"], request.form)
        if pick_errs:
            drops = read_drops(res["report"]["absent"], request.form)
            return preview(cid, hero, res, raw, picks={i: p for i, p in enumerate(picks)}, pick_errs=pick_errs, drops=drops,
                           level_picks={x["cid"]: request.form.get(f"lv{x['cid']}", "") for x in levels_for(res)}), 400
        refusal = refused(cid, res["data"])
        if refusal:
            flash(refusal, "error")
            return redirect(url_for("character_import_lss", campaign=cid))
        db, ts = a.get_db(), a.now()
        added = apply_picks(db, picks, uid, a.is_admin(), res["name"])
        if any(p["pick"] in ("add", "alias") for p in picks):
            db.commit()
            HB.sync(db)                 # своё и «то же, что…» — сразу в справочнике: собираем героя заново
            res = result_for(hero, cid)
        data, name = res["data"], res["name"]
        drops = read_drops(res["report"]["absent"], request.form)       # «Убрать у героя»: в файле этого нет
        if drops:
            data = a.clean_character_data({**data, "proficiency_removed": sorted(drops)})
        gap = next((x for x in levels_for(res) if x["cid"] == cid), None)       # уровень не стартовый: что выбрал игрок
        level_to = request.form.get(f"lv{cid}", "") if gap else ""
        if level_to == "down" and gap["kind"] == "high":
            data = a.clean_character_data(level_start.lowered(data, gap["start"]))
        blob = json.dumps(data, ensure_ascii=False)
        sandbox = db.execute("SELECT sandbox_user FROM campaigns WHERE id = ?", (cid,)).fetchone()[0]
        veiled, joined = a.hero_fresh(cid, uid, a.is_admin())
        new_id = db.execute(
            "INSERT INTO characters (campaign_id, owner_id, name, data, created_at, updated_at, updated_by, approval, veiled, joined)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (cid, uid, name, blob, ts, ts, uid, "approved" if a.is_admin() or sandbox else "draft", veiled, joined)).lastrowid
        calc = D.compute(data)
        for n, it in enumerate(res["items"]):
            idata = dict(it["data"])
            if idata.get("srd"):
                idata["proficient"] = I.proficient_with(idata["srd"], calc)
            db.execute("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at)"
                       " VALUES ('pc', ?, ?, ?, ?, ?, ?, ?, ?)",
                       (new_id, it["name"], it["kind"], it["qty"], it["weight"], json.dumps(idata, ensure_ascii=False), n, ts))
        if any(res["coins"].values()):
            st = a.load_char_state(new_id)
            st["coins"] = {**st.get("coins", {}), **{c: v for c, v in res["coins"].items() if v}}
            a.save_char_state(new_id, st)
        if a.is_admin():
            a.hero_created(new_id)
            a.zero_master_saved(cid, uid, data)
            a.own_allow(db, new_id, cid, data)          # убранное Мастером при загрузке — его решение
        a.add_character_revision(db, new_id, name, cid, uid, blob, "Загружен из Long Story Short" + (
            f", уровень {gap['level']} → {gap['start']}." + level_start.baked_text(gap["baked"]) if gap and data["level"] != gap["level"] else ""))
        if not a.is_admin():
            HB.link_offers(db, [rid for _k, _n, fresh, rid in added if fresh], new_id)   # Мастер решит в карточке героя
        db.commit()
        groups = {}
        for k, n, fresh, _rid in added:
            if fresh:
                groups.setdefault(k, []).append(f"«{n}»")
        new = [(UNK_DONE[k] if len(v) == 1 else UNK_MANY[k]) + " " + ", ".join(v) for k, v in groups.items()]
        if new and not a.is_admin():
            HB.sync(db)
            a.notify_admins(f"{name}: новое из файла ждёт вас — {'; '.join(new)}", url_for("character_view", cid=new_id) + "#ref-offers", cid)
            db.commit()
        up = level_to == "up" and gap["kind"] == "low" and a.level_begin(a.get_character(new_id), gap["start"])   # сразу первое повышение
        db.commit()
        if gap and data["level"] != gap["level"] and gap["baked"]:
            flash(level_start.baked_text(gap["baked"]).strip(), "info")
        flash(f"{name}: герой загружен из Long Story Short." + (f" Теперь повышение до {gap['start']} уровня." if up else "" if a.is_admin() or sandbox else
              " Это черновик: проверьте лист и отправьте Мастеру на согласование.")
              + ((f" В справочник добавлено: {'; '.join(new)}." if a.is_admin() else
                  f" Ждёт Мастера: {'; '.join(new)}. Пока он не примет, это видите только вы и Мастер.") if new else ""), "ok")
        return redirect(url_for("levelup", lid=up) if up else url_for("character_view", cid=new_id))
