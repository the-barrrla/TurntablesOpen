"""Загрузка героя из Long Story Short (LSS) — обратный путь к выгрузке «Для LSS» (turntables/print_export.py).

Игрок или Мастер выбирает файл, который LSS отдаёт по «Скачать .json»: «Мои персонажи» — список, лист одного героя —
один объект. У каждого персонажа обёртка и вложенный JSON строкой в «data». Сайт показывает, что нашлось в его
справочниках и что нет, и по кнопке создаёт нового героя у загрузившего. Уже существующих героев загрузка не трогает.
Работает без интернета: портрет LSS хранит по ссылке в сети — его не берём.

Как переносится:
  класс, подкласс, раса, предыстория, мировоззрение — по русским названиям (сокращения вроде «Гильд.» и «Хаотич.»,
    «ЗН» понимаются); уровень — как в LSS;
  характеристики — база сайта = число из LSS минус то, что сайт прибавит сам (раса, черты): итог совпадает с LSS;
    прибавки расы «на выбор» сайт не угадывает — они остаются не выбранными, итог всё равно как в LSS;
  навыки и компетентность — по отметкам LSS; владения и языки — из текста «Владения» по справочнику владений,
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

from turntables import classes_data
from turntables import dnd_data as D
from turntables import inventory as I
from turntables import proficiencies as P

MAX_BYTES = 4 * 1024 * 1024
MAX_HEROES = 200
LSS_SKILL = {"animal handling": "animal", "sleight of hand": "sleight"}
COINS = (("pp", "пм"), ("gp", "зм"), ("ep", "эм"), ("sp", "см"), ("cp", "мм"))
ABIL_SHORT = {a["id"]: a["short"] for a in D.ABILITIES}
ABIL_NAME = {a["id"]: a["name"] for a in D.ABILITIES}
SKILL_NAME = {s["id"]: s["name"] for s in D.SKILLS}
STOP = {"и", "с", "со", "для", "в", "во", "на", "из", "от", "по", "к", "а", "или", "the", "of", "a"}
VOWELS = set("аеиоуыэюяь")
TEXT_NOTES = {"notes": "Заметки", "allies": "Союзники и организации", "items": "Сокровища и прочее", "attacks": "Атаки",
              "quests": "Задания"}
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
        for name, _, obj in self.rows:
            self.exact.setdefault(_key(name), obj)

    def find(self, text):
        k = _key(text)
        if not k:
            return None
        if k in self.exact:
            return self.exact[k]
        ws = _words(text)
        return next((obj for _, names, obj in self.rows if _same(ws, names)), None)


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


def _str(v, limit=200):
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
        out.append({"wrap": w, "data": data})
    if not out:
        raise ValueError("В файле нет персонажей Long Story Short. Нужен файл, который LSS отдаёт по «Скачать .json».")
    return out


def hero_line(h):
    """Короткая строка для выбора героя: имя, класс и уровень, раса."""
    d = h["data"]
    info = d.get("info") or {}
    name = _str((d.get("name") or {}).get("value") if isinstance(d.get("name"), dict) else d.get("name"), 80)
    cls = _str(info.get("charClass"), 60)
    lvl = _int(_val(info.get("level")), 0, 0, 20)
    race = _str(info.get("race"), 60)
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

def match_class(text):
    """(класс, подсказка) по «Следопыт», «Следопыт 5», «Воин 3 / Плут 2» (берётся первый)."""
    parts = [p for p in re.split(r"[/,;+]", text or "") if p.strip()]
    main = re.sub(r"\d+|ур\.?|уровень", " ", parts[0] if parts else "")
    cls = _Index([(c["name"], c) for c in D.CLASSES] + [(c["id"], c) for c in D.CLASSES]).find(main)
    return cls, len(parts) > 1


def match_subclass(cls, text):
    """(подкласс, точно?) среди подклассов класса: «Охотник», «Путь берсерка», «Школа воплощения»."""
    if not cls or not _key(text):
        return None, False
    subs = cls.get("subclasses") or []
    hit = _Index([(s["name"], s) for s in subs]).find(text)
    if hit:
        return hit, True
    generic = {"путь", "коллегия", "домен", "круг", "клятва", "школа", "магия", "наследие", "архетип", "покровитель"}
    ws = [w for w in _words(text) if w[0] not in generic]
    for s in subs:
        names = [n for n in _words(s["name"]) if n[0] not in generic]
        if names and ws and (_within(ws, names) or _within(names, ws)):
            return s, False
    return None, False


def match_race(text):
    """(раса, разновидность, точно?) по «Полуэльф», «Лесной эльф», «Эльф (Лесной эльф)», «Дженази воздуха»,
    «Драконорождённый (красный)»; «Фьёрнский тифлинг» — тифлинг, не точно."""
    if not _key(text):
        return None, None, False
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


def parse_spells(text, wrap):
    """Заклинания из текста кругов и «pending» выгрузки сайта: (найденные [заклинание], не найденные [строка],
    текст, который не разобрался на названия)."""
    found, missing, rest, other = [], [], [], set()
    for key in sorted(text, key=lambda k: (len(k), k)):
        if not re.fullmatch(r"spells-level-\d+", key):
            continue
        for para in doc_paras(text[key]):
            frags = spell_frags(para)
            if not frags and not para.strip().endswith(":") and _key(para) not in ("", "или", "и"):
                rest.append(para)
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
            hits = [find_spell(f) for f in frags]
            if sum(1 for f, sp in zip(frags, hits) if sp and "[" in f) >= 2:      # строка-список, не упоминание в описании
                for sp in hits:
                    if sp and sp not in found:
                        found.append(sp)
                        other.add(key)
    for p in ((wrap.get("spells") or {}).get("pending") or []) if isinstance(wrap.get("spells"), dict) else []:
        sp = D.SPELLS_BY_ID.get(p.get("slug")) if isinstance(p, dict) else None
        if sp and sp not in found:
            found.append(sp)
    return found, list(dict.fromkeys(missing)), rest, sorted(other)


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
    hit = idx.find(name) or idx.find(re.sub(r"\bброн[а-яё]*", "доспех", name, flags=re.I))
    if hit or not _key(name):
        return hit
    low = _plain(name)
    for f in FILLERS:
        if low.startswith(_plain(f) + " "):
            hit = idx.find(name[len(f) + 1:])
            if hit:
                return hit
    ws = _words(name)
    if len(ws) == 1 and len(ws[0][0]) >= 5:
        cands = {id(obj): obj for _, names, obj in idx.rows if len(names) == 2 and _within(names, ws)}
        if len(cands) == 1:
            return next(iter(cands.values()))
    return None


def parse_equipment(paras):
    """Вещи из текста «Снаряжение»: [(название в LSS, предмет справочника | None, количество, заметка)] и строки,
    которые не похожи на вещи (длинные описания) — их сайт сохранит текстом."""
    items, rest = [], []
    for para in paras:
        p = re.sub(r"^[\s•·\-–—*+]+", "", para).strip()
        if not p:
            continue
        label, value = None, p
        m = re.match(r"^([^:]{1,60}):\s*(.*)$", p)
        if m and len(_words(m.group(1))) <= 5:
            label, value = m.group(1).strip(), m.group(2).strip()
            hit = _catalog(label)
            if hit:              # «Набор исследователя подземелий: включает рюкзак, …» — сам набор, состав — заметкой
                items.append((label, hit, 1, value[:1000]))
                continue
        head, dot, tail = value.partition(". ")
        if dot and _catalog(head):        # «Набор путешественника. Включает рюкзак, …» — сам набор, состав — заметкой
            items.append((head, _catalog(head), 1, tail[:1000]))
            continue
        m = re.match(r"^(.+?)\s+[-–—]\s+(.+)$", value)     # «Магическая фокусировка - кристалл»
        if m and not _catalog(value):
            whole = f"{m.group(1)}: {m.group(2)}"
            if _catalog(whole):
                items.append((value, _catalog(whole), 1, ""))
                continue
        frags = [f.strip() for f in re.split(r"[,;]\s*(?![^()]*\))", value) if f.strip()] if value else []
        if not frags and label:
            frags = [label]
            label = None
        for f in frags:
            name, qty = _qty(f.rstrip(". "))
            note = ""
            pm = re.match(r"^(.*?)\s*\((.+)\)\s*$", name)
            hit = _catalog(name)
            if not hit and pm:
                hit = _catalog(pm.group(1)) or _catalog(pm.group(2))
                note = pm.group(1) if hit and _catalog(pm.group(2)) is hit else pm.group(2) if hit else ""
            if not hit and label:
                hit = _catalog(f"{label} {name}")
            if hit or (len(name) <= 60 and len(_words(name)) <= 7):
                items.append((name, hit, qty, note))
            else:
                rest.append(f if not label else f"{label}: {f}")
    merged = {}
    for name, hit, qty, note in items:     # одна вещь в двух строках («Оружие: …» и «Снаряжение: …») — один раз
        k = hit["id"] if hit else _key(name)
        if k in merged:
            old = merged[k]
            merged[k] = (old[0], hit, max(old[2], qty), old[3] or note)
        else:
            merged[k] = (name, hit, qty, note)
    return list(merged.values()), rest


# ---------- владения ----------

def parse_prof(paras):
    """Владения из текста LSS: (найденные [(запись справочника владений, строка LSS)], строки-остатки [(вид, текст)],
    черты [черта]) — «Черты: Подвижный» в «Владениях» тоже бывает."""
    idx, found, rest, feats = _idx("prof"), [], [], []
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
        if kind == "feat":
            for f in re.split(r"[,;]", value):
                ft = _idx("feats").find(f.strip(" ."))
                if ft:
                    feats.append(ft)
                elif f.strip(" ."):
                    rest.append(("other", f"{label}: {f.strip(' .')}"))
            continue
        kinds = [kind] if kind else ["armor", "weapon", "tool", "language"]
        left = []
        for f in re.split(r"(?:[,;]|\s+и\s+)(?![^()]*\))", value):      # запятые в скобках — не разделители
            f = re.sub(r"\(.*?\)", " ", f).strip(" .")
            if not f or _plain(f) in ("нет", "-", "—", "none"):
                continue
            hit = None
            for k in kinds:
                hit = idx[k].find(f) or (label and idx[k].find(f"{f} {label}"))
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
            rest.append((kind or "other", (f"{label}: " if label else "") + ", ".join(left)))
    return found, rest, feats


# ---------- сборка героя ----------

def _feature_names(calc):
    """Названия умений, которые сайт показывает сам: класс и подкласс, раса, предыстория, черты."""
    names = set()
    cls, sub = calc.get("cls") or {}, calc.get("subclass") or {}
    if cls:
        names |= {_key(f[1]) for f in classes_data.features_up_to(cls["id"], sub.get("id"), calc["level"])}
    for src in (calc.get("race") or {}, calc.get("subrace") or {}):
        names |= {_key(t[0]) for t in src.get("traits") or [] if isinstance(t, (list, tuple)) and t}
    bg = calc.get("background") or {}
    if isinstance(bg.get("feature"), (list, tuple)) and bg["feature"]:
        names.add(_key(bg["feature"][0]))
    names |= {_key(f["name"]) for f in calc.get("feats") or []}
    return names - {""}


def _para_title(p):
    p = re.sub(r"^(умение предыстории|черта)\s*:\s*", "", p.strip(), flags=re.I)
    return re.split(r"\.\s|\s\(ур|\s[—–-]\s|:", p, maxsplit=1)[0]


def _item_form(name, hit, qty, note, weapon=None):
    """Поля формы предмета: из справочника (как «+ Предмет») или своя вещь; weapon — оружие LSS без справочника."""
    if hit:
        form = I.catalog_form(hit["name"]) or {"name": hit["name"], "kind": "other"}
        form["qty"] = str(qty)
        if note:
            form["notes"] = (note + ("\n" + form["notes"] if form.get("notes") else ""))[:1000]
        return form
    form = {"name": name[:80], "kind": "other", "qty": str(qty), "weight": "0", "notes": note[:1000]}
    if weapon:
        dm = re.match(r"^\s*(\d+\s*[кd]\s*\d+)\s*([+\-−]\s*\d+)?\s*([а-яё]+)?", str(weapon.get("dmg") or ""), re.I)
        form.update(kind="weapon", damage=re.sub(r"\s+", "", dm.group(1)).replace("d", "к") if dm else "",
                    dtype=dm.group(3) if dm and dm.group(3) else "", ability=weapon.get("ability") or "auto")
    return form


def build(h, clean, methods=("standard", "pointbuy", "manual"), pb_total=D.POINT_BUY_TOTAL):
    """Герой сайта из персонажа LSS (без базы): {"name", "data", "items", "coins", "report"}.
    clean — очистка листа, как у конструктора (app.clean_character_data)."""
    d, wrap = h["data"], h["wrap"]
    info, sub_info, text = d.get("info") or {}, d.get("subInfo") or {}, d.get("text") or {}
    rep = {"rows": [], "missing": [], "differs": [], "skipped": [], "texts": []}
    miss = rep["missing"]

    name = _str((d.get("name") or {}).get("value") if isinstance(d.get("name"), dict) else d.get("name"), 80)
    if not name:
        name = "Герой из LSS"
        miss.append(("Имя", "в файле пустое — герой назван «Герой из LSS», имя можно сменить в листе"))

    def row(label, lss, site, ok):
        rep["rows"].append({"label": label, "lss": lss or "—", "site": site or "—",
                            "state": "ok" if ok is True else "approx" if ok == "approx" else "miss" if lss else "none"})

    # класс, уровень, подкласс
    cls_text = _str(info.get("charClass"), 80)
    cls, multi = match_class(cls_text)
    row("Класс", cls_text, cls and cls["name"], bool(cls) or None)
    if cls_text and not cls:
        miss.append(("Класс", f"«{cls_text}» — такого класса на сайте нет, выберите класс в листе"))
    if multi:
        miss.append(("Класс", f"«{cls_text}» — мультикласс: на сайте один класс, взят первый"))
    lvl_raw = _val(info.get("level"))
    level = _int(lvl_raw, 0, 0, 20) or 1
    row("Уровень", str(lvl_raw or ""), str(level), True if _int(lvl_raw, 0) else None)
    sub_text = _str(info.get("charSubclass"), 80)
    sub, sub_ok = match_subclass(cls, sub_text)
    if sub_text or sub:
        row("Подкласс", sub_text, sub and sub["name"], True if sub_ok else "approx" if sub else None)
    if sub_text and not sub:
        miss.append(("Подкласс", f"«{sub_text}» — на сайте такого нет, выберите подкласс в листе"))

    race_text = _str(info.get("race"), 80)
    race, subrace, race_ok = match_race(race_text)
    race_name = race and (race["name"] + (f" ({subrace['name']})" if subrace and race["id"] != "human" else ""))
    row("Раса", race_text, race_name, True if race_ok else "approx" if race else None)
    if race_text and not race:
        miss.append(("Раса", f"«{race_text}» — такой расы на сайте нет, выберите расу в листе"))
    elif race and not race_ok:
        miss.append(("Раса", f"«{race_text}» — взята раса «{race['name']}», остальное проверьте в листе"))

    bg_text = _str(info.get("background"), 80)
    bg, bg_ok = match_background(bg_text)
    row("Предыстория", bg_text, bg and bg["name"], True if bg_ok else "approx" if bg else None)
    if bg_text and not bg:
        miss.append(("Предыстория", f"«{bg_text}» — такой предыстории на сайте нет, выберите в листе"))

    al_text = _str(info.get("alignment"), 40)
    al = match_alignment(al_text)
    row("Мировоззрение", al_text, al and al["name"], bool(al) or None)
    if al_text and not al:
        miss.append(("Мировоззрение", f"«{al_text}» — не разобрать, выберите в листе"))

    # характеристики (база подбирается так, чтобы итог совпал с LSS)
    stats = d.get("stats") or {}
    lss_scores, no_score = {}, []
    for a in D.ABILITY_IDS:
        v = _int((stats.get(a) or {}).get("score") if isinstance(stats.get(a), dict) else None, 0, 0, 30)
        lss_scores[a] = v or 10
        if not v:
            no_score.append(ABIL_NAME[a])
    if no_score:
        miss.append(("Характеристики", "нет в файле: " + ", ".join(no_score) + " — стоит 10"))

    # навыки и спасброски
    skills, expert = [], []
    for key, s in (d.get("skills") or {}).items():
        sid = LSS_SKILL.get(key, key)
        p = _int(s.get("isProf"), 0, 0, 2) if isinstance(s, dict) else 0
        if sid in SKILL_NAME and p:
            skills.append(sid)
            if p == 2:
                expert.append(sid)
    lss_saves = {a for a, s in (d.get("saves") or {}).items() if isinstance(s, dict) and s.get("isProf") and a in ABIL_NAME}

    # черты: «Черта: …» из выгрузки сайта и абзацы, озаглавленные названием черты
    feat_paras = doc_paras(text.get("features")) + doc_paras(text.get("traits"))
    feats = []
    for p in feat_paras:
        t = _para_title(p)
        f = _idx("feats").find(t) if (p.lower().startswith("черта") or _key(t) in _idx("feats").exact) else None
        if f and f["id"] not in feats:
            feats.append(f["id"])

    prof_found, prof_rest, prof_feats = parse_prof(doc_paras(text.get("prof")))
    feats += [f["id"] for f in prof_feats if f["id"] not in feats]
    spells, spells_missing, spells_rest, spells_other = parse_spells(text, wrap)

    raw = {"class": cls["id"] if cls else "", "subclass": sub["id"] if sub else "", "level": level,
           "race": race["id"] if race else "", "subrace": subrace["id"] if subrace else "",
           "background": bg["id"] if bg else "", "alignment": al["id"] if al else "",
           "abilities_base": dict(lss_scores), "abilities_extra": {a: 0 for a in D.ABILITY_IDS},
           "skills": skills, "expertise": expert, "feats": feats}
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
    extra = []
    for r, _f in prof_found:
        if r["id"] not in owned and r["id"] not in extra:
            extra.append(r["id"])
    cls_saves = set((cls or {}).get("saves") or [])
    extra += [f"save:{a}" for a in D.ABILITY_IDS if a in lss_saves and a not in cls_saves
              and f"save:{a}" not in owned]
    res = P.resolve(data0)
    choices = {}
    for c in res["choices"]:
        free = c["n"] - len(c.get("selected") or [])
        if c.get("key") == "skills" or free <= 0:
            continue
        take = [x for x in extra if x in c["pool"]][:free]
        if take:
            choices[c["id"]] = list(c.get("selected") or []) + take
            extra = [x for x in extra if x not in take]
    if choices:
        raw["proficiency_choices"] = {**(data0.get("proficiency_choices") or {}), **choices}
    raw["proficiency_ids"] = list(dict.fromkeys(list(data0.get("proficiency_ids") or []) + extra))
    known = P.index()
    rep["prof_added"] = [known[x]["name"] for x in [y for v in choices.values() for y in v] + extra if x in known]
    raw["languages"] = "\n".join(t for k, t in prof_rest if k == "language")[:2000]
    raw["proficiencies"] = "\n".join(t for k, t in prof_rest if k != "language")[:2000]
    for k, t in prof_rest:
        miss.append(("Владения", f"«{t}» — нет в справочнике владений, сохранено текстом"))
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
    rep["spells_other"] = [TEXT_NOTES.get(re.sub(r"-\d+$", "", k), k) for k in spells_other]
    for f in spells_missing:
        miss.append(("Заклинание", f"«{f}» — нет в справочнике заклинаний сайта"))
    if cls and cls["id"] == "wizard" and mine:
        rep["differs"].append("Волшебник: все заклинания легли в книгу — подготовленные на день отметьте в листе")

    # тексты
    pers = {"traits": "personality", "ideals": "ideals", "bonds": "bonds", "flaws": "flaws"}
    raw["personality"] = {k: "\n".join(doc_paras(text.get(src)))[:2000] for k, src in pers.items()}
    raw["backstory"] = "\n\n".join(doc_paras(text.get("background")))[:30000]
    raw["age"] = _str(sub_info.get("age"), 40)
    raw["appearance"] = {k: _str(sub_info.get(k), 40 if k in ("height", "weight") else 60)
                         for k in ("height", "weight", "eyes", "skin", "hair")}
    raw["appearance"]["description"] = "\n".join(doc_paras(text.get("appearance")))[:3000]
    for label, src in (("Черты характера", "personality"), ("Идеалы", "ideals"), ("Привязанности", "bonds"),
                       ("Слабости", "flaws"), ("История героя", "background"), ("Внешность", "appearance")):
        if doc_paras(text.get(src)):
            rep["texts"].append(label)
    if any(_str(sub_info.get(k)) for k in ("age", "height", "weight", "eyes", "skin", "hair")):
        rep["texts"].append("Возраст, рост, вес, глаза, кожа, волосы")
    # умения: то, что сайт знает сам, не повторяем
    calc_names = _feature_names(D.compute(clean(raw)))
    kept, known_n = [], 0
    for p in doc_paras(text.get("traits")) + doc_paras(text.get("features")):
        if _key(_para_title(p)) in calc_names:
            known_n += 1
        else:
            kept.append(p)
    raw["features"] = "\n".join(kept)[:8000]
    rep["features_known"], rep["features_kept"] = known_n, len(kept)
    if kept:
        rep["texts"].append("Умения и особенности — в «Выбранные умения»")

    # снаряжение
    eq_items, eq_rest = parse_equipment(doc_paras(text.get("equipment")))
    have = {(hit["id"] if hit else _key(nm)) for nm, hit, _q, _n in eq_items}
    weapons = [w for w in d.get("weaponsList") or [] if isinstance(w, dict) and _str(w.get("name"))
               and not re.match(r"(безоруж|рукопаш|unarmed)", _plain(_str(w.get("name"))))]
    wforms = []
    for w in weapons:
        wname, wqty = _qty(_str(w.get("name"), 80))
        pm = re.match(r"^(.*?)\s*\((.+)\)\s*$", wname)
        hit = _catalog(wname) or (pm and _catalog(pm.group(1)))
        notes = []
        if _str(w.get("mod")) not in ("", "+0", "0", "-0"):
            notes.append(f"В LSS: бонус атаки {_str(w.get('mod'))} сверх характеристики и мастерства")
        if _str(w.get("notes")):
            notes.append(_str(w.get("notes"), 400))
        if (hit["id"] if hit else _key(wname)) in have:
            continue
        have.add(hit["id"] if hit else _key(wname))
        wforms.append(_item_form(wname, hit, wqty, "; ".join(notes), weapon=None if hit else w))
    forms = [_item_form(nm, hit, q, n) for nm, hit, q, n in eq_items] + wforms
    for at in d.get("attunementsList") or []:
        nm = _str(at.get("value"), 80) if isinstance(at, dict) else ""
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
    for f in forms[:200]:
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
        if not it["catalog"]:
            miss.append(("Вещь", f"«{it['name']}» — нет в справочнике снаряжения, будет своей вещью"))
    coins_raw = d.get("coins") or {}
    coins = {c: _int(_val(coins_raw.get(c)), 0, 0, 10**7) for c, _ in COINS}
    rep["coins"] = [(label, coins[c]) for c, label in COINS if coins[c]]

    # заметки: прочие тексты LSS и то, что не разобралось
    notes = []
    for key in sorted(text):
        base_key = re.sub(r"-\d+$", "", key)
        if base_key in TEXT_NOTES:
            paras = doc_paras(text[key])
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
        raw["equipment"] = "\n".join(eq_rest)[:5000]
        rep["texts"].append("Описания из «Снаряжения» — в «Старый текстовый список снаряжения»")
    raw["notes"] = "\n\n".join(notes)[:8000]

    data = clean(raw)
    calc = D.compute(data)

    # хиты и КД: свои числа LSS — вручную, если сайт считает иначе
    vit = d.get("vitality") or {}
    hp_lss = _int(_val(vit.get("hp-max")), 0, 0, 999)
    if hp_lss and calc.get("hp_auto") and hp_lss != calc["hp_auto"]:
        data["hp_max"] = str(hp_lss)
        rep["differs"].append(f"Хиты: в LSS {hp_lss}, по правилам сайта {calc['hp_auto']} — записано {hp_lss} вручную")
    ac_lss = _int(_val(vit.get("ac")), 0, 0, 40)
    ac_auto, _how = I.armor_class(items, calc)
    if ac_lss and _int(ac_auto, 0) != ac_lss:
        data["ac"] = str(ac_lss)
        rep["differs"].append(f"КД: в LSS {ac_lss}, по надетым вещам сайт считает {ac_auto} — записано {ac_lss} вручную")
    speed_lss = _int(re.sub(r"\D.*", "", str(_val(vit.get("speed")))), 0, 0, 200)
    if speed_lss and calc.get("speed") and speed_lss != calc["speed"]:
        rep["differs"].append(f"Скорость: в LSS {speed_lss}, сайт считает {calc['speed']} по расе и классу")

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
    rep["title"] = ", ".join(x for x in (f"{calc['class_name']} {level} ур." if calc["class_name"] else f"{level} ур.",
                                          calc["race_name"], (calc.get("background") or {}).get("name", "")) if x)
    return {"name": name, "data": data, "items": items, "coins": coins, "report": rep}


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
        return cid if any(c["id"] == cid for c in campaigns) else campaigns[0]["id"]

    def zero_block(cid):
        """Игрок участвует в записках нулевой сессии: героя создают после них."""
        return not a.is_admin() and a.zero_waits(cid, a.current_user()["id"])

    def page(**kw):
        kw.setdefault("campaigns", a.allowed_campaigns())
        kw.setdefault("campaign_title", a.campaign_title)
        return render_template("lss_import.html", **kw)

    def result_for(hero, cid):
        rules = a.campaign_rules(cid)
        return build(hero, a.clean_character_data, rules["methods"], rules["pb_total"])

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
        return page(step="preview", campaign_id=cid, res=result_for(hero, cid), payload=one, many=len(heroes) > 1,
                    payload_all=whole if len(heroes) > 1 else "", rk=secrets.token_hex(12))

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
        raw = request.form.get("payload", "")
        if len(raw) > MAX_BYTES * 2:
            abort(413)
        try:
            hero = read_file(raw)[0]
        except ValueError as e:
            flash(str(e), "error")
            return redirect(url_for("character_import_lss", campaign=cid))
        res = result_for(hero, cid)
        data, name = res["data"], res["name"]
        if not a.is_admin():
            refusal = a.zero_hero_refusal(next(c for c in campaigns if c["id"] == cid), uid, data, True)
            if refusal:
                flash(refusal, "error")
                return redirect(url_for("character_import_lss", campaign=cid))
        db, ts = a.get_db(), a.now()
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
        a.add_character_revision(db, new_id, name, cid, uid, blob, "Загружен из Long Story Short")
        db.commit()
        flash(f"{name}: герой загружен из Long Story Short." + ("" if a.is_admin() or sandbox else
              " Это черновик: проверьте лист и отправьте Мастеру на согласование."), "ok")
        return redirect(url_for("character_view", cid=new_id))
