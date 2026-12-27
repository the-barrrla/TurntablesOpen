"""Таблицы вики — файлы Excel (.xlsx), таблицы плагина Sheet Plus для Obsidian (.univer.md, .sheet) и CSV.

Таблица — та же статья вики (таблица articles, kind = 'sheet'), как доска (turntables/boards.py): название, раздел,
видимость, история версий, ссылки и поиск у неё общие со статьями, а в content лежит JSON таблицы в нашем простом
виде (см. clean()). Здесь — разбор файлов, проверка JSON, HTML таблицы (страница, вставка ![[Таблица#Лист|A1:C5]]
в статью, телевизор), выгрузка обратно в .xlsx и маршруты; правит таблицу static/sheet.js (templates/sheet_edit.html).

Что решено здесь:
  * формулы сайт не считает: показан результат, который сохранили Excel или Sheet Plus; формула хранится, чтобы
    вернуться в Excel при выгрузке; если результата в файле нет — видна сама формула;
  * тайное в таблице — то, что скрыто в самом Excel: скрытые листы, строки и столбцы видит только Мастер;
    кроме того, как в статьях, — %%…%% в тексте ячейки;
  * цвета из файла смешаны с цветами темы (css_of), чтобы таблица читалась и в тёмной, и в светлой теме;
  * Sheet Plus хранит таблицу заметкой «Имя.univer.md» (большие — «Имя.sheet»): блок ```sheet с JSON книги Univer
    (https://github.com/ljcoder2015/obsidian-sheet-plus, src/services/utils.ts). Это не статья: импорт заметок
    такие файлы пропускает (claims()), их берёт import_sheets();
  * заметка и таблица с одним названием («Цены.md» и «Цены.xlsx») — таблица называется «Цены (таблица)».

Подключение: sheets.install(модуль app) в конце app.py.
"""
import csv
import io
import json
import math
import re
import warnings
import zipfile
from datetime import date, datetime, time, timedelta
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from flask import abort, flash, g, redirect, render_template, request, send_file, url_for
from markupsafe import Markup, escape

KIND = "sheet"
LABEL = "таблица"
EDIT_ENDPOINT = "sheet_edit"
SUFFIX = " (таблица)"                     # заметка и таблица с одним названием: таблица — «Название (таблица)»
# расширения файлов-таблиц; «.univer» — так Obsidian пишет ссылку на «Имя.univer.md» без «.md»
LINK_EXTS = (".univer.md", ".univer", ".xlsx", ".xlsm", ".csv", ".sheet")
UPLOAD_ACCEPT = ".xlsx,.xlsm,.csv,.sheet,.md"
IMPORT_EXTS = (".xlsx", ".xlsm", ".csv", ".sheet")      # что импорт из Obsidian берёт кроме заметок (.univer.md — заметка)
MAX_FILE = 15 * 1024 * 1024               # файл таблицы
MAX_UNZIPPED = 150 * 1024 * 1024          # .xlsx — это zip: распакованное содержимое
MAX_SHEET_XML = 30 * 1024 * 1024          # листы внутри .xlsx (openpyxl держит каждую ячейку в памяти, и читаем дважды)
MAX_CELLS = 200_000                       # ячеек во всей таблице
MAX_ROWS = 20_000
MAX_COLS = 300
MAX_SHEETS = 60
MAX_TEXT = 10_000                         # знаков в ячейке
MAX_STYLES = 4_000
MAX_MERGES = 10_000
MAX_BYTES = 24 * 1024 * 1024              # JSON таблицы из редактора
EMBED_ROWS = 300                          # вставка в статью — не больше строк, дальше ссылка на таблицу
COLOR_RE = re.compile(r"^#[0-9a-f]{6}$")
URL_RE = re.compile(r"(?i)^https?://[^\s<>\"]+$")
ISO_RE = re.compile(r"^\d{4}-\d{2}-\d{2}(?:T\d{2}:\d{2}(?::\d{2})?)?$")
NUM_RE = re.compile(r"-?\d{1,15}(?:[.,]\d+)?")
NAME_BAD_RE = re.compile(r"[\[\]|#^\\/:*?\n\r\t]")       # в названии листа — ни знаков вставки ![[…#Лист|A1]], ни запретных у Excel
RANGE_RE = re.compile(r"^\s*([A-Za-z]{1,3})(\d{1,6})(?::([A-Za-z]{1,3})(\d{1,6}))?")
BLOCK_RE = re.compile(r"```([^\r\n]*)\r?\n([\s\S]*?)\r?\n[ \t]*```(?=\r?\n|$)")   # блоки Sheet Plus, как в плагине
PLUGIN_KEY_RE = re.compile(rb"^excel-pro-plugin\s*:", re.M)
INLINE_RE = re.compile(r"(%%.*?%%)|(\[\[([^\[\]|]+?)(?:\\?\|([^\[\]]+?))?\]\])|(https?://[^\s<>\"]+)", re.S)
TRUE_TEXT, FALSE_TEXT = "ИСТИНА", "ЛОЖЬ"
# тема Office по умолчанию — в порядке номеров цветов темы Excel: lt1, dk1, lt2, dk2, accent1–6, hlink, folHlink
DEFAULT_THEME = ["#ffffff", "#000000", "#e7e6e6", "#44546a", "#4472c4", "#ed7d31", "#a5a5a5", "#ffc000", "#5b9bd5",
                 "#70ad47", "#0563c1", "#954f72"]
A = None                                  # модуль app: задаётся в install()


class SheetError(ValueError):
    """Файл не прочитать: текст — для Мастера."""


# ---------------------------------------------------------------------------------------------------------------------
# Наш вид таблицы и его проверка
# ---------------------------------------------------------------------------------------------------------------------
def empty():
    return {"sheets": [{"name": "Лист1", "rows": []}], "styles": []}


def clean(raw):
    """JSON таблицы → только наш формат, в разумных пределах (из файла, из редактора — всё проходит здесь):

    {"styles": [{b, i, u, st, wr: 1, c, bg: "#rrggbb", al: l|c|r, va: t|m|b, fs: кегль}],
     "sheets": [{"name": "Лист1", "hidden": 1 — скрыт от игроков, "rows": [[ячейка, …], …],
                 "merges": [[r0, c0, r1, c1]], "cols": [ширина в точках | null], "dw": ширина по умолчанию,
                 "hr": [скрытые строки], "hc": [скрытые столбцы], "freeze": [строк, столбцов]}]}

    Ячейка — null, строка или {"v": текст, как его видно, "n": число или true/false, "d": дата ISO, "f": "=формула",
    "s": номер стиля, "h": адрес ссылки http(s)}. Пустые строки и ячейки в конце обрезаются."""
    raw = raw if isinstance(raw, dict) else {}
    styles = [_style(s) for s in (raw.get("styles") if isinstance(raw.get("styles"), list) else [])[:MAX_STYLES]]
    out, names, budget = [], set(), MAX_CELLS
    for sh in (raw.get("sheets") if isinstance(raw.get("sheets"), list) else [])[:MAX_SHEETS]:
        if not isinstance(sh, dict):
            continue
        rows = []
        for row in (sh.get("rows") if isinstance(sh.get("rows"), list) else [])[:MAX_ROWS]:
            cells = [_cell(c, len(styles)) for c in (row if isinstance(row, list) else [])[:MAX_COLS]]
            while cells and cells[-1] is None:
                cells.pop()
            budget -= max(1, len(cells))
            if budget < 0:
                break
            rows.append(cells)
        merges, taken = [], set()
        for m in (sh.get("merges") if isinstance(sh.get("merges"), list) else [])[:MAX_MERGES]:
            if not (isinstance(m, list) and len(m) == 4 and all(isinstance(x, int) and not isinstance(x, bool) for x in m)):
                continue
            r0, c0, r1, c1 = m
            if not (0 <= r0 <= r1 < MAX_ROWS and 0 <= c0 <= c1 < MAX_COLS) or (r0 == r1 and c0 == c1):
                continue
            box = {(r, c) for r in range(r0, r1 + 1) for c in range(c0, c1 + 1)} if (r1 - r0 + 1) * (c1 - c0 + 1) <= 20_000 else None
            if box is None or box & taken:                 # слишком большое или налезает на другое объединение
                continue
            taken |= box
            merges.append([r0, c0, r1, c1])
        hr = sorted({x for x in _ints(sh.get("hr")) if 0 <= x < MAX_ROWS})
        hc = sorted({x for x in _ints(sh.get("hc")) if 0 <= x < MAX_COLS})
        while rows and not rows[-1]:
            rows.pop()
        need = max([len(rows)] + [m[2] + 1 for m in merges] + [x + 1 for x in hr])
        rows += [[] for _ in range(need - len(rows))]
        o = {"name": sheet_name(sh.get("name"), names, len(out) + 1), "rows": rows}
        if sh.get("hidden"):
            o["hidden"] = 1
        if merges:
            o["merges"] = merges
        cols = [(_int(w, 16, 2000) if w is not None else None) for w in (sh.get("cols") if isinstance(sh.get("cols"), list) else [])[:MAX_COLS]]
        while cols and cols[-1] is None:
            cols.pop()
        if cols:
            o["cols"] = cols
        dw = _int(sh.get("dw"), 16, 2000)
        if dw:
            o["dw"] = dw
        if hr:
            o["hr"] = hr
        if hc:
            o["hc"] = hc
        fr = sh.get("freeze")
        if isinstance(fr, list) and len(fr) == 2:
            fr = [_int(fr[0], 0, 50) or 0, _int(fr[1], 0, 20) or 0]
            if any(fr):
                o["freeze"] = fr
        out.append(o)
    if not out:
        out = empty()["sheets"]
    return {"sheets": out, "styles": styles}


def _int(v, lo, hi):
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        return None
    return max(lo, min(hi, int(round(v))))


def _ints(v):
    return [x for x in (v if isinstance(v, list) else []) if isinstance(x, int) and not isinstance(x, bool)]


def _style(s):
    s = s if isinstance(s, dict) else {}
    o = {k: 1 for k in ("b", "i", "u", "st", "wr") if s.get(k)}
    for k in ("c", "bg"):
        if isinstance(s.get(k), str) and COLOR_RE.match(s[k].lower()):
            o[k] = s[k].lower()
    if s.get("al") in ("l", "c", "r"):
        o["al"] = s["al"]
    if s.get("va") in ("t", "m", "b"):
        o["va"] = s["va"]
    fs = s.get("fs")
    if isinstance(fs, (int, float)) and not isinstance(fs, bool) and 6 <= fs <= 72 and fs != 11:
        o["fs"] = round(float(fs), 1)
    return o


def _cell(c, nstyles):
    if c is None or c == "":
        return None
    if isinstance(c, str):
        return c[:MAX_TEXT]
    if isinstance(c, bool):
        return {"v": TRUE_TEXT if c else FALSE_TEXT, "n": c}
    if isinstance(c, (int, float)):
        return {"v": general(c), "n": c} if math.isfinite(c) else None
    if not isinstance(c, dict):
        return None
    v = c.get("v")
    o = {"v": (v if isinstance(v, str) else "" if v is None else str(v))[:MAX_TEXT]}
    n = c.get("n")
    if isinstance(n, bool) or (isinstance(n, (int, float)) and math.isfinite(n)):
        o["n"] = n
    for k, ok in (("f", lambda x: x.startswith("=") and len(x) <= MAX_TEXT), ("h", lambda x: URL_RE.match(x) and len(x) <= 2000),
                  ("d", lambda x: ISO_RE.match(x))):
        if isinstance(c.get(k), str) and ok(c[k]):
            o[k] = c[k]
    s = c.get("s")
    if isinstance(s, int) and not isinstance(s, bool) and 0 <= s < nstyles:
        o["s"] = s
    if len(o) == 1:
        return o["v"] or None
    return o


def sheet_name(name, taken, n):
    """Название листа: без знаков, которые ломают вставку ![[Таблица#Лист|A1]], до 100 знаков, не повторяется."""
    base = " ".join(NAME_BAD_RE.sub(" ", name if isinstance(name, str) else "").split())[:100] or f"Лист{n}"
    name, i = base, 2
    while name.casefold() in taken:
        name, i = f"{base[:94]} ({i})", i + 1
    taken.add(name.casefold())
    return name


def loads(content):
    try:
        data = json.loads(content or "{}")
    except ValueError:
        data = {}
    return clean(data)


def dumps(data):
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"))


def count(n, one, few, many):
    return f"{n} {A.plural_filter(n, one, few, many)}"


def text_of(cell):
    if cell is None:
        return ""
    return cell if isinstance(cell, str) else cell.get("v", "")


def _ncols(sh):
    return max([len(r) for r in sh["rows"]] + [m[3] + 1 for m in sh.get("merges", [])] + [x + 1 for x in sh.get("hc", [])] + [0])


# ---------------------------------------------------------------------------------------------------------------------
# Числа и даты — как их показывает Excel (по-русски: «1 234,5», «12.03.2026»)
# ---------------------------------------------------------------------------------------------------------------------
def general(x):
    if isinstance(x, bool):
        return TRUE_TEXT if x else FALSE_TEXT
    if float(x).is_integer() and abs(x) < 1e15:
        return str(int(x))
    s = f"{x:.10g}"
    if "e" in s:
        mant, exp = s.split("e")
        s = f"{mant}E{exp[0]}{exp[1:].lstrip('0').rjust(2, '0')}"
    return s.replace(".", ",")


def _sections(fmt):
    out, cur, quote, i = [], "", False, 0
    while i < len(fmt):
        ch = fmt[i]
        if ch == '"':
            quote = not quote
        elif ch == "\\" and i + 1 < len(fmt):
            cur += fmt[i:i + 2]
            i += 2
            continue
        elif ch == ";" and not quote:
            out.append(cur)
            cur = ""
            i += 1
            continue
        cur += ch
        i += 1
    return out + [cur]


def _literal(p):
    """Шаблон числа → (шаблон с метками на месте текста, список текстов): кавычки, \\x, _x, *x, [$₽-419], [Red]."""
    out, lits, i = "", [], 0
    while i < len(p):
        ch = p[i]
        if ch == '"':
            j = p.find('"', i + 1)
            j = len(p) if j < 0 else j
            lits.append(p[i + 1:j])
            out += f"\x00{len(lits) - 1}\x01"
            i = j + 1
        elif ch == "\\" and i + 1 < len(p):
            lits.append(p[i + 1])
            out += f"\x00{len(lits) - 1}\x01"
            i += 2
        elif ch == "_" and i + 1 < len(p):
            lits.append(" ")
            out += f"\x00{len(lits) - 1}\x01"
            i += 2
        elif ch == "*" and i + 1 < len(p):
            i += 2
        elif ch == "[":
            j = p.find("]", i)
            j = len(p) if j < 0 else j
            inner = p[i + 1:j]
            if inner.startswith("$"):
                lits.append(inner[1:].split("-")[0])
                out += f"\x00{len(lits) - 1}\x01"
            i = j + 1
        else:
            out += ch
            i += 1
    return out, lits


def _unlit(s, lits):
    return re.sub(r"\x00(\d+)\x01", lambda m: lits[int(m.group(1))], s)


NUMCORE_RE = re.compile(r"[#0?][#0?,]*(?:\.[#0?]*)?(?:[Ee][+-][#0]+)?|\.[#0?]+")


def is_date_format(fmt):
    if not fmt or fmt in ("General", "@"):
        return False
    p, _ = _literal(_sections(fmt)[0])
    return bool(re.search(r"[dmyhs]", re.sub(r"\x00\d+\x01", "", p).lower()))


def fmt_number(x, fmt):
    """Число по шаблону Excel: знаки после запятой, разряды, проценты, валюта и подписи в кавычках.
    Даты по шаблону — fmt_date; дроби и прочая экзотика — как «Общий»."""
    if not fmt or fmt.lower() in ("general", "@"):
        return general(x)
    secs = _sections(fmt)
    neg = x < 0
    if neg and len(secs) > 1 and secs[1].strip():
        p, x = secs[1], -x                                  # своя запись отрицательных: знак или скобки — в самом шаблоне
        neg = False
    elif x == 0 and len(secs) > 2 and secs[2].strip():
        p = secs[2]
    else:
        p = secs[0]
    p, lits = _literal(p)
    if "?/" in p or "/?" in p:
        return general(-x if neg else x)
    m = NUMCORE_RE.search(p)
    if not m:
        return _unlit(p, lits).strip() or general(x)
    core = m.group(0)
    if "%" in p:
        x *= 100
    if "E" in core.upper():
        mant = core.upper().split("E")[0]
        dec = len(mant.split(".")[1]) if "." in mant else 0
        s = f"{abs(x):.{dec}E}"
        num, exp = s.split("E")
        s = f"{num.replace('.', ',')}E{exp[0]}{exp[1:].rjust(2, '0')}"
    else:
        ip, _, fp = core.partition(".")
        req, opt = fp.count("0"), fp.count("#") + fp.count("?")
        try:
            q = Decimal(repr(abs(x))).quantize(Decimal(1).scaleb(-(req + opt)), rounding=ROUND_HALF_UP)
        except InvalidOperation:
            return general(x)
        whole, _, frac = f"{q:f}".partition(".")
        frac = frac[:req + opt]
        while len(frac) > req and frac.endswith("0"):
            frac = frac[:-1]
        whole = whole.lstrip("0") or ""
        whole = whole.rjust(ip.count("0"), "0") or ("0" if not frac else "")
        if "," in ip and len(whole) > 3:
            whole = f"{int(whole):,}".replace(",", "\u00a0")
        s = whole + ("," + frac if frac else "")
        if not s:
            s = "0"
    out = p[:m.start()] + s + p[m.end():]
    out = _unlit(out.replace("\x02", ""), lits)
    return ("-" if neg and q_nonzero(s) else "") + out.strip()


def q_nonzero(s):
    return any(ch.isdigit() and ch != "0" for ch in s)


def excel_date(x):
    """Номер дня Excel → дата и время (отсчёт от 30.12.1899, как в Excel для Windows)."""
    try:
        return datetime(1899, 12, 30) + timedelta(days=float(x))
    except (OverflowError, ValueError):
        return None


def fmt_date(v, fmt):
    low = re.sub(r'"[^"]*"|\[[^\]]*\]', "", fmt or "").lower()
    with_time = "h" in low or "s" in low
    secs = ":%S" if "s" in low else ""
    if isinstance(v, timedelta):
        total = int(v.total_seconds())
        return f"{total // 3600}:{total % 3600 // 60:02d}" + (f":{total % 60:02d}" if secs else "")
    if isinstance(v, time):
        return v.strftime("%H:%M" + secs)
    if isinstance(v, datetime):
        if v.date() == date(1899, 12, 30) and with_time and not re.search(r"[dy]", low):
            return v.strftime("%H:%M" + secs)
        return v.strftime("%d.%m.%Y" + (" %H:%M" + secs if with_time else ""))
    if isinstance(v, date):
        return v.strftime("%d.%m.%Y")
    return str(v)


# ---------------------------------------------------------------------------------------------------------------------
# Разбор файлов
# ---------------------------------------------------------------------------------------------------------------------
def file_ext(name):
    """Расширение таблицы в имени файла или ссылке («Цены.xlsx», «Цены.univer.md», «Цены.univer») или ''."""
    low = (name or "").lower()
    return next((e for e in LINK_EXTS if low.endswith(e) and len(low) > len(e)), "")


def file_title(path):
    name = path.replace("\\", "/").split("/")[-1]
    ext = file_ext(name) or (".md" if name.lower().endswith(".md") else "")
    return " ".join(A.TITLE_BAD_RE.sub(" ", name[:len(name) - len(ext)] if ext else name).split())[:120]


def claims(path, data):
    """Этот файл — таблица (его берёт import_sheets, а не импорт заметок): Excel, CSV, Sheet Plus
    (.univer.md, .sheet и заметка с «excel-pro-plugin» в шапке)."""
    name = path.split("/")[-1]
    if file_ext(name) in (".univer.md", ".xlsx", ".xlsm", ".csv", ".sheet"):
        return True
    head = data[:600].lstrip(b"\xef\xbb\xbf")
    return name.lower().endswith(".md") and head.startswith(b"---") and bool(PLUGIN_KEY_RE.search(head))


def parse_file(name, data):
    """Файл таблицы → наш JSON. SheetError — если прочитать не вышло."""
    if len(data) > MAX_FILE:
        raise SheetError(f"файл больше {MAX_FILE // (1024 * 1024)} МБ")
    low = name.lower()
    if low.endswith((".xlsx", ".xlsm")):
        return from_xlsx(data)
    if low.endswith(".csv"):
        return from_csv(data)
    if low.endswith(".xls"):
        raise SheetError("старый формат Excel (.xls): откройте файл в Excel и сохраните как .xlsx")
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise SheetError("не похоже на таблицу: это не Excel (.xlsx), не CSV и не таблица Sheet Plus") from None
    return from_univer(text)


class _Styles:
    """Общий список стилей книги: одинаковые стили — один номер."""

    def __init__(self):
        self.items, self.index = [], {}

    def add(self, st):
        st = _style(st)
        if not st:
            return None
        key = json.dumps(st, sort_keys=True)
        if key not in self.index:
            if len(self.items) >= MAX_STYLES:
                return None
            self.index[key] = len(self.items)
            self.items.append(st)
        return self.index[key]


def _extent(cells):
    """Сколько строк и столбцов занимают ячейки с содержимым. Ячейки с одной заливкой дальше них выбрасываются:
    в Excel часто закрашен весь столбец до миллионной строки."""
    nr = nc = 0
    for (r, c), cell in cells.items():
        if cell.get("v") or "f" in cell or "h" in cell:
            nr, nc = max(nr, r + 1), max(nc, c + 1)
    for k in [k for k in cells if k[0] >= nr or k[1] >= nc]:
        del cells[k]
    return nr, nc


def _grid(cells, nrows, ncols, label):
    if nrows > MAX_ROWS or ncols > MAX_COLS or nrows * ncols > MAX_CELLS:
        raise SheetError(f"лист «{label}» слишком большой: {nrows} строк × {ncols} столбцов (можно до {MAX_ROWS} строк, "
                         f"{MAX_COLS} столбцов и {MAX_CELLS} ячеек)")
    rows = [[None] * ncols for _ in range(nrows)]
    for (r, c), cell in cells.items():
        rows[r][c] = cell
    return rows


def _tint(hexc, tint):
    """Оттенок цвета темы, как в Excel: светлее или темнее по яркости (HLS)."""
    if not hexc:
        return None
    if not tint:
        return hexc
    import colorsys
    h, l_, s_ = colorsys.rgb_to_hls(*(int(hexc[i:i + 2], 16) / 255 for i in (1, 3, 5)))
    l_ = l_ * (1 + tint) if tint < 0 else l_ * (1 - tint) + tint
    return "#" + "".join(f"{max(0, min(255, round(v * 255))):02x}" for v in colorsys.hls_to_rgb(h, l_, s_))


def _xl_theme(wb):
    """Цвета темы книги (в порядке номеров цветов темы Excel), иначе — тема Office по умолчанию."""
    raw = getattr(wb, "loaded_theme", None)
    try:
        text = raw.decode("utf-8", "replace") if isinstance(raw, bytes) else str(raw or "")
    except Exception:
        return DEFAULT_THEME
    scheme = re.search(r"<a:clrScheme[^>]*>(.*?)</a:clrScheme>", text, re.S)
    if not scheme:
        return DEFAULT_THEME
    found = {}
    for tag in ("dk1", "lt1", "dk2", "lt2", "accent1", "accent2", "accent3", "accent4", "accent5", "accent6", "hlink", "folHlink"):
        m = re.search(rf"<a:{tag}>(.*?)</a:{tag}>", scheme.group(1), re.S)
        val = m and re.search(r'(?:srgbClr val|lastClr)="([0-9A-Fa-f]{6})"', m.group(1))
        found[tag] = "#" + val.group(1).lower() if val else None
    order = ["lt1", "dk1", "lt2", "dk2", "accent1", "accent2", "accent3", "accent4", "accent5", "accent6", "hlink", "folHlink"]
    return [found[t] or DEFAULT_THEME[i] for i, t in enumerate(order)]


def _xl_color(col, theme):
    if col is None:
        return None
    try:
        if col.type == "rgb" and isinstance(col.rgb, str) and len(col.rgb) in (6, 8):
            return "#" + col.rgb[-6:].lower()
        if col.type == "theme" and isinstance(col.theme, int) and 0 <= col.theme < len(theme):
            return _tint(theme[col.theme], col.tint or 0)
        if col.type == "indexed" and isinstance(col.indexed, int) and col.indexed < 64:
            from openpyxl.styles.colors import COLOR_INDEX
            return "#" + COLOR_INDEX[col.indexed][-6:].lower()
    except (AttributeError, ValueError, IndexError):
        pass
    return None


def _xl_style(cell, theme):
    st = {}
    f = cell.font
    if f is not None:
        if f.b:
            st["b"] = 1
        if f.i:
            st["i"] = 1
        if f.u and f.u != "none":
            st["u"] = 1
        if f.strike:
            st["st"] = 1
        if f.sz:
            st["fs"] = float(f.sz)
        c = _xl_color(f.color, theme)
        if c and c != "#000000":
            st["c"] = c
    fill = cell.fill
    if fill is not None and fill.fill_type == "solid":
        bg = _xl_color(fill.fgColor, theme)
        if bg and bg != "#ffffff":
            st["bg"] = bg
    al = cell.alignment
    if al is not None:
        st["al"] = {"left": "l", "center": "c", "centerContinuous": "c", "right": "r"}.get(al.horizontal)
        st["va"] = {"top": "t", "center": "m"}.get(al.vertical)
        if al.wrap_text:
            st["wr"] = 1
    return st


def _xl_value(val, fmt):
    if isinstance(val, bool):
        return {"v": TRUE_TEXT if val else FALSE_TEXT, "n": val}
    if isinstance(val, datetime):
        return {"v": fmt_date(val, fmt), "d": val.isoformat(timespec="seconds")}
    if isinstance(val, date):
        return {"v": fmt_date(val, fmt), "d": val.isoformat() + "T00:00:00"}
    if isinstance(val, (time, timedelta)):
        return {"v": fmt_date(val, fmt)}
    if isinstance(val, (int, float)):
        return {"v": fmt_number(val, fmt), "n": val} if math.isfinite(val) else {"v": ""}
    return {"v": "" if val is None else str(val)[:MAX_TEXT]}


def from_xlsx(data):
    try:
        import openpyxl
        from openpyxl.utils.cell import coordinate_to_tuple
    except ImportError:
        raise SheetError("на сайте не установлена библиотека openpyxl, которая читает Excel (pip install openpyxl)") from None
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            infos = z.infolist()
            if (sum(i.file_size for i in infos) > MAX_UNZIPPED
                    or sum(i.file_size for i in infos if i.filename.startswith("xl/worksheets/")) > MAX_SHEET_XML):
                raise SheetError(f"файл Excel слишком большой: можно до {MAX_CELLS} ячеек")
    except zipfile.BadZipFile:
        raise SheetError("это не файл Excel (.xlsx); старый формат .xls пересохраните в Excel как .xlsx") from None
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            wf = openpyxl.load_workbook(io.BytesIO(data), data_only=False)     # формулы и оформление
            wv = openpyxl.load_workbook(io.BytesIO(data), data_only=True)      # результаты формул, сохранённые Excel
    except SheetError:
        raise
    except Exception:
        raise SheetError("не получилось прочитать файл Excel") from None
    theme, pool, sheets = _xl_theme(wf), _Styles(), []
    for wsf in wf.worksheets[:MAX_SHEETS]:
        wsv = wv[wsf.title] if wsf.title in wv.sheetnames else None
        vals = getattr(wsv, "_cells", {}) if wsv is not None else {}
        cells, nr, nc = {}, 0, 0
        for (r, c), cf in getattr(wsf, "_cells", {}).items():
            if type(cf).__name__ == "MergedCell" or r > MAX_ROWS or c > MAX_COLS:
                continue
            raw = cf.value
            formula = raw if isinstance(raw, str) and raw.startswith("=") else None
            if formula is None and isinstance(getattr(raw, "text", None), str):        # формула массива
                formula = "=" + raw.text.lstrip("=")
            cv = vals.get((r, c))
            val = cv.value if cv is not None else (None if formula else raw)
            st = _xl_style(cf, theme)
            link = getattr(cf.hyperlink, "target", None) if cf.hyperlink is not None else None
            if val is None and formula is None and not st.get("bg") and not link:
                continue
            cell = _xl_value(val, cf.number_format)
            if formula:
                cell["f"] = formula[:MAX_TEXT]
            sidx = pool.add(st)
            if sidx is not None:
                cell["s"] = sidx
            if isinstance(link, str) and URL_RE.match(link):
                cell["h"] = link
            cells[(r - 1, c - 1)] = cell
        nr, nc = _extent(cells)
        merges = []
        for mr in wsf.merged_cells.ranges:
            if mr.max_row <= MAX_ROWS and mr.max_col <= MAX_COLS and (mr.min_row - 1, mr.min_col - 1) in cells:
                merges.append([mr.min_row - 1, mr.min_col - 1, mr.max_row - 1, mr.max_col - 1])
                nr, nc = max(nr, mr.max_row), max(nc, mr.max_col)
        cols, hc = [None] * nc, []
        for key, dim in wsf.column_dimensions.items():
            lo = dim.min or coordinate_to_tuple(key + "1")[1]
            hi = min(dim.max or lo, nc)
            for c in range(lo, hi + 1):
                if dim.width:
                    cols[c - 1] = round(dim.width * 7 + 5)
                if dim.hidden:
                    hc.append(c - 1)
        hr = [r - 1 for r, dim in wsf.row_dimensions.items() if dim.hidden and r <= nr]
        fmt = wsf.sheet_format
        dw = getattr(fmt, "defaultColWidth", None) or (getattr(fmt, "baseColWidth", None) or 8) + 0.71
        sh = {"name": wsf.title, "rows": _grid(cells, nr, nc, wsf.title), "merges": merges, "cols": cols,
              "dw": round(dw * 7 + 5), "hr": hr, "hc": hc}
        if wsf.sheet_state != "visible":
            sh["hidden"] = 1
        if wsf.freeze_panes:
            try:
                fr, fc = coordinate_to_tuple(wsf.freeze_panes)
                sh["freeze"] = [fr - 1, fc - 1]
            except (ValueError, TypeError):
                pass
        sheets.append(sh)
    return {"sheets": sheets, "styles": pool.items}


def _css_color(v):
    if not isinstance(v, str):
        return None
    v = v.strip().lower()
    m = re.fullmatch(r"#([0-9a-f]{3})", v)
    if m:
        return "#" + "".join(ch * 2 for ch in m.group(1))
    if re.fullmatch(r"#[0-9a-f]{6}", v):
        return v
    m = re.fullmatch(r"rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)[^)]*\)", v)
    if m:
        return "#" + "".join(f"{min(255, int(x)):02x}" for x in m.groups())
    return None


def _univer_style(s):
    if not isinstance(s, dict):
        return {}
    st = {}
    if s.get("bl") == 1:
        st["b"] = 1
    if s.get("it") == 1:
        st["i"] = 1
    if isinstance(s.get("ul"), dict) and s["ul"].get("s") == 1:
        st["u"] = 1
    if isinstance(s.get("st"), dict) and s["st"].get("s") == 1:
        st["st"] = 1
    if isinstance(s.get("fs"), (int, float)):
        st["fs"] = s["fs"]
    c = _css_color((s.get("cl") or {}).get("rgb") if isinstance(s.get("cl"), dict) else None)
    if c and c != "#000000":
        st["c"] = c
    bg = _css_color((s.get("bg") or {}).get("rgb") if isinstance(s.get("bg"), dict) else None)
    if bg and bg != "#ffffff":
        st["bg"] = bg
    st["al"] = {1: "l", 2: "c", 3: "r"}.get(s.get("ht"))
    st["va"] = {1: "t", 2: "m"}.get(s.get("vt"))
    if s.get("tb") == 3:
        st["wr"] = 1
    return st


def _univer_cell(cell, styles_src, pool):
    s = cell.get("s")
    style = styles_src.get(s) if isinstance(s, str) else s if isinstance(s, dict) else None
    pattern = ((style or {}).get("n") or {}).get("pattern") if isinstance((style or {}).get("n"), dict) else None
    v, t, out = cell.get("v"), cell.get("t"), {}
    p = cell.get("p")
    if (v is None or v == "") and isinstance(p, dict):                  # текст с оформлением внутри ячейки
        body = p.get("body") if isinstance(p.get("body"), dict) else {}
        out["v"] = str(body.get("dataStream") or "").replace("\r\n", "\n").replace("\r", "\n").rstrip("\n")[:MAX_TEXT]
        for rng in body.get("customRanges") or []:
            url = ((rng or {}).get("properties") or {}).get("url") if isinstance(rng, dict) else None
            if isinstance(url, str) and URL_RE.match(url):
                out["h"] = url
                break
    elif t == 3 or isinstance(v, bool):
        b = v is True or v == 1 or str(v).upper() == "TRUE"
        out.update(v=TRUE_TEXT if b else FALSE_TEXT, n=b)
    elif t in (1, 4) or v is None:
        out["v"] = "" if v is None else str(v)[:MAX_TEXT]
    else:
        try:
            x = float(v)
        except (TypeError, ValueError):
            x = None
        if x is None or not math.isfinite(x):
            out["v"] = str(v)[:MAX_TEXT]
        elif pattern and is_date_format(pattern) and excel_date(x):
            dt = excel_date(x)
            out.update(v=fmt_date(dt, pattern), d=dt.isoformat(timespec="seconds"))
        else:
            num = int(x) if x.is_integer() and abs(x) < 1e15 else x
            out.update(v=fmt_number(num, pattern), n=num)
    if isinstance(cell.get("f"), str) and cell["f"].startswith("="):
        out["f"] = cell["f"][:MAX_TEXT]
    st = _univer_style(style)
    sidx = pool.add(st)
    if sidx is not None:
        out["s"] = sidx
    if not out.get("v") and "f" not in out and not st.get("bg") and "h" not in out:
        return None
    return out


def _num_keys(d):
    for k, v in (d.items() if isinstance(d, dict) else []):
        try:
            yield int(k), v
        except (TypeError, ValueError):
            continue


def from_univer(text):
    """Таблица Sheet Plus: «Имя.univer.md» или «Имя.sheet» — шапка «excel-pro-plugin: parsed» и блок ```sheet
    с JSON книги Univer; бывает и чистый JSON."""
    body = text.lstrip("\ufeff")
    wb = None
    try:
        if body.lstrip().startswith("{"):
            wb = json.loads(body)
        else:
            body = A.FRONTMATTER_RE.sub("", body, count=1)
            first = True
            for m in BLOCK_RE.finditer(body):
                kind = m.group(1).strip() or ("sheet" if first else "default")
                first = False
                if kind == "sheet":
                    wb = json.loads(m.group(2)) if m.group(2).strip() else {}
                    break
    except ValueError:
        wb = None
    if not isinstance(wb, dict):
        raise SheetError("не похоже на таблицу Sheet Plus")
    styles_src = wb.get("styles") if isinstance(wb.get("styles"), dict) else {}
    src = wb.get("sheets") if isinstance(wb.get("sheets"), dict) else {}
    order = [k for k in (wb.get("sheetOrder") or []) if k in src] or list(src)
    pool, sheets = _Styles(), []
    for sid in order[:MAX_SHEETS]:
        ws = src[sid] if isinstance(src[sid], dict) else {}
        cells, nr, nc = {}, 0, 0
        for r, row in _num_keys(ws.get("cellData")):
            for c, cell in _num_keys(row):
                if not (0 <= r < MAX_ROWS and 0 <= c < MAX_COLS) or not isinstance(cell, dict):
                    continue
                got = _univer_cell(cell, styles_src, pool)
                if got is not None:
                    cells[(r, c)] = got
        nr, nc = _extent(cells)
        merges = []
        for m in ws.get("mergeData") or []:
            try:
                box = [int(m["startRow"]), int(m["startColumn"]), int(m["endRow"]), int(m["endColumn"])]
            except (TypeError, KeyError, ValueError):
                continue
            if (box[0], box[1]) in cells and box[2] < MAX_ROWS and box[3] < MAX_COLS:
                merges.append(box)
                nr, nc = max(nr, box[2] + 1), max(nc, box[3] + 1)
        cols, hc = [None] * nc, []
        for c, cd in _num_keys(ws.get("columnData")):
            if 0 <= c < nc and isinstance(cd, dict):
                if isinstance(cd.get("w"), (int, float)):
                    cols[c] = round(cd["w"])
                if cd.get("hd") == 1:
                    hc.append(c)
        hr = [r for r, rd in _num_keys(ws.get("rowData")) if 0 <= r < nr and isinstance(rd, dict) and rd.get("hd") == 1]
        sh = {"name": ws.get("name"), "rows": _grid(cells, nr, nc, ws.get("name") or "Лист"), "merges": merges, "cols": cols,
              "hr": hr, "hc": hc}
        if isinstance(ws.get("defaultColumnWidth"), (int, float)):
            sh["dw"] = ws["defaultColumnWidth"]
        if ws.get("hidden") == 1:
            sh["hidden"] = 1
        fr = ws.get("freeze") if isinstance(ws.get("freeze"), dict) else {}
        if isinstance(fr.get("ySplit"), int) or isinstance(fr.get("xSplit"), int):
            sh["freeze"] = [max(0, fr.get("ySplit") or 0), max(0, fr.get("xSplit") or 0)]
        sheets.append(sh)
    return {"sheets": sheets, "styles": pool.items}


def from_csv(data):
    for enc in ("utf-8-sig", "cp1251"):
        try:
            text = data.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    else:
        raise SheetError("не получилось прочитать CSV")
    try:
        dialect = csv.Sniffer().sniff(text[:20_000], delimiters=",;\t")
    except csv.Error:
        first = text.split("\n", 1)[0]
        dialect = csv.excel_tab if first.count("\t") > max(first.count(";"), first.count(",")) else (
            csv.excel if first.count(",") >= first.count(";") else type("semi", (csv.excel,), {"delimiter": ";"}))
    try:
        return _csv_rows(text, dialect)
    except csv.Error:
        raise SheetError("не получилось прочитать CSV: в нём сломаны кавычки или слишком длинная ячейка") from None


def _csv_rows(text, dialect):
    rows, budget = [], MAX_CELLS
    for row in csv.reader(io.StringIO(text), dialect):
        if len(rows) >= MAX_ROWS:
            raise SheetError(f"в CSV больше {MAX_ROWS} строк")
        cells = []
        for x in row[:MAX_COLS]:
            x = x.strip()
            cells.append({"v": x[:MAX_TEXT], "n": float(x.replace(",", ".")) if "." in x or "," in x else int(x)}
                         if NUM_RE.fullmatch(x) else (x[:MAX_TEXT] or None))
        budget -= max(1, len(cells))
        if budget < 0:
            raise SheetError(f"в CSV больше {MAX_CELLS} ячеек")
        rows.append(cells)
    return {"sheets": [{"name": "Лист1", "rows": rows}], "styles": []}


# ---------------------------------------------------------------------------------------------------------------------
# Что видит игрок, поиск, ссылки
# ---------------------------------------------------------------------------------------------------------------------
def player_cell_text(text):
    return A.SECRET_COMMENT_RE.sub("", text)


def visible_sheets(data, admin):
    return [sh for sh in data["sheets"] if admin or not sh.get("hidden")]


def plain_text(data, admin):
    """Текст таблицы для поиска: игроку — без скрытых листов, строк, столбцов и %%…%%."""
    out = []
    for sh in visible_sheets(data, admin):
        hr, hc = set(sh.get("hr", [])), set(sh.get("hc", []))
        out.append(sh["name"])
        for r, row in enumerate(sh["rows"]):
            if not admin and r in hr:
                continue
            vals = [text_of(c) for i, c in enumerate(row) if admin or i not in hc]
            line = " ".join(v for v in vals if v)
            if line:
                out.append(line if admin else player_cell_text(line))
    return A.plain_links("\n".join(out))


def link_text(data):
    """Текст всех ячеек — из него app.save_links берёт [[ссылки]]."""
    return "\n".join(text_of(c) for sh in data["sheets"] for row in sh["rows"] for c in row if c)


def has_secrets(data):
    return any(sh.get("hidden") or sh.get("hr") or sh.get("hc") or
               any("%%" in text_of(c) for row in sh["rows"] for c in row if c) for sh in data["sheets"])


def summary(data):
    vis = [sh for sh in data["sheets"] if not sh.get("hidden")] or data["sheets"]
    n, rows = len(data["sheets"]), sum(len(sh["rows"]) for sh in vis)
    return f"Таблица: {count(n, 'лист', 'листа', 'листов')}, {count(rows, 'строка', 'строки', 'строк')}"


# те же вопросы app.py задаёт доске и таблице (app.special): по content
def summary_of(content):
    return summary(loads(content))


def links_of(content):
    return link_text(loads(content))


def search_of(content, admin):
    return plain_text(loads(content), admin)


def secrets_of(content):
    return has_secrets(loads(content))


def rename_in(content, old_title, new_title, repl):
    """Переименование статьи: ссылки [[Старое]] в ячейках."""
    data = loads(content)
    for sh in data["sheets"]:
        for row in sh["rows"]:
            for i, c in enumerate(row):
                if isinstance(c, str) and "[[" in c:
                    row[i] = A.WIKILINK_RE.sub(repl, c)
                elif isinstance(c, dict) and "[[" in c.get("v", ""):
                    c["v"] = A.WIKILINK_RE.sub(repl, c["v"])
    return dumps(data)


def sheet_title(name, known):
    """Название таблицы по ссылке «Имя.xlsx»: при совпадении с заметкой таблица называется «Имя (таблица)»."""
    name = " ".join(name.split())
    alt = name[:120 - len(SUFFIX)] + SUFFIX
    return alt if A.key_of(alt) in known else name


# ---------------------------------------------------------------------------------------------------------------------
# HTML таблицы
# ---------------------------------------------------------------------------------------------------------------------
def _lum(hexc):
    """Яркость цвета для глаза (0 — чёрный, 1 — белый), как в WCAG."""
    def lin(v):
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g_, b = (lin(int(hexc[i:i + 2], 16) / 255) for i in (1, 3, 5))
    return 0.2126 * r + 0.7152 * g_ + 0.0722 * b


def ink(c):
    """Цвет текста из файла в теме сайта: в светлой теме тёмный цвет почти как есть, светлый — ближе к цвету текста;
    в тёмной — наоборот. Так тёмно-синий из Excel не пропадает на тёмном фоне, а белый — на светлом."""
    lum = _lum(c)
    return (f"light-dark(color-mix(in srgb,{c} {round(82 - 50 * lum)}%,var(--text)),"
            f"color-mix(in srgb,{c} {round(25 + 60 * lum)}%,var(--text)))")


def fill(c):
    """Заливка из файла в теме сайта: в тёмной теме светлая заливка приглушена, чтобы не слепила и текст читался."""
    return (f"light-dark(color-mix(in srgb,{c} 45%,var(--panel)),"
            f"color-mix(in srgb,{c} {round(36 - 22 * _lum(c))}%,var(--panel)))")


def css_of(st):
    """Стиль ячейки → CSS; цвета — через ink() и fill()."""
    out = []
    if st.get("b"):
        out.append("font-weight:600")
    if st.get("i"):
        out.append("font-style:italic")
    deco = [x for k, x in (("u", "underline"), ("st", "line-through")) if st.get(k)]
    if deco:
        out.append("text-decoration:" + " ".join(deco))
    if st.get("c"):
        out.append("color:" + ink(st["c"]))
    if st.get("bg"):
        out.append("background:" + fill(st["bg"]))
    if st.get("al"):
        out.append("text-align:" + {"l": "left", "c": "center", "r": "right"}[st["al"]])
    if st.get("va"):
        out.append("vertical-align:" + {"t": "top", "m": "middle", "b": "bottom"}[st["va"]])
    if st.get("fs"):
        out.append(f"font-size:{max(.75, min(2.0, st['fs'] / 11)):.2f}em")
    return ";".join(out)


class _Ctx:
    """Что нужно для HTML ячеек: кто смотрит и какие статьи есть (для [[ссылок]])."""

    def __init__(self, admin, known=None):
        self.admin = admin
        self.known = known if known is not None else A.visible_articles_by_key()


def _link(page, label, ctx):
    page = page.partition("#")[0]
    target = A.link_target(" ".join(page.split()), ctx.known)
    label = (label or target).strip()
    art = ctx.known.get(A.key_of(target))
    if art and art["is_secret"] and not ctx.admin:
        return f'<span class="wikilink-hidden">{escape(label)}</span>'
    if art:
        cls = "wikilink secret" if art["is_secret"] else "wikilink"
        return f'<a class="{cls}" href="{url_for("article", title=art["title"])}">{escape(label)}</a>'
    if ctx.admin:
        return f'<a class="wikilink new" title="Статья ещё не создана" href="{url_for("edit", title=target)}">{escape(label)}</a>'
    return f'<span class="wikilink missing" title="Статья ещё не написана">{escape(label)}</span>'


def inline_html(text, ctx):
    """Текст ячейки: [[ссылки]] на статьи, адреса сайтов, %%тайное%% (игроку — убрано), переносы строк."""
    out, pos = [], 0
    for m in INLINE_RE.finditer(text):
        out.append(str(escape(text[pos:m.start()])))
        if m.group(1):
            if ctx.admin:
                out.append(f'<span class="gm-secret-inline" title="Видит только Мастер">{escape(m.group(1)[2:-2].strip())}</span>')
        elif m.group(2):
            out.append(_link(m.group(3), m.group(4), ctx))
        else:
            url = m.group(5).rstrip(".,;:)»")
            out.append(f'<a href="{escape(url)}" target="_blank" rel="noopener noreferrer">{escape(url)}</a>'
                       + str(escape(m.group(5)[len(url):])))
        pos = m.end()
    out.append(str(escape(text[pos:])))
    return "".join(out).replace("\n", "<br>")


def _cell_html(cell, ctx):
    if cell is None:
        return "", ""
    d = cell if isinstance(cell, dict) else {"v": cell}
    if not d.get("v") and d.get("f"):
        return f'<span class="xs-f" title="Результат посчитает Excel">{escape(d["f"])}</span>', ""
    html = inline_html(d.get("v", ""), ctx)
    if d.get("h") and "<a " not in html:
        html = f'<a href="{escape(d["h"])}" target="_blank" rel="noopener noreferrer">{html}</a>'
    kind = "xs-c" if isinstance(d.get("n"), bool) else "xs-n" if "n" in d or "d" in d else ""
    return html, kind


def col_letter(c):
    s = ""
    c += 1
    while c:
        c, m = divmod(c - 1, 26)
        s = chr(65 + m) + s
    return s


def _col_index(letters):
    n = 0
    for ch in letters.upper():
        n = n * 26 + ord(ch) - 64
    return n - 1


def parse_range(text):
    """«A1:C5» (как в Sheet Plus, дальше могут быть <высота> и {вид} — их не смотрим) → (r0, c0, r1, c1) или None."""
    m = RANGE_RE.match(text or "")
    if not m:
        return None
    r0, c0 = int(m.group(2)) - 1, _col_index(m.group(1))
    r1, c1 = (int(m.group(4)) - 1, _col_index(m.group(3))) if m.group(3) else (r0, c0)
    return min(r0, r1), min(c0, c1), max(r0, r1), max(c0, c1)


def table_html(sh, styles_css, ctx, rng=None, limit=None, more_url=None):
    """HTML листа (или его части rng). Игроку — без скрытых строк и столбцов; Мастер видит их бледными."""
    rows = sh["rows"]
    nrows, ncols = len(rows), _ncols(sh)
    if not nrows or not ncols:
        return Markup('<p class="muted small xs-empty">Пустой лист.</p>')
    r0, c0, r1, c1 = rng or (0, 0, nrows - 1, ncols - 1)
    r1, c1 = min(r1, nrows - 1), min(c1, ncols - 1)
    hr, hc = set(sh.get("hr", [])), set(sh.get("hc", []))
    vis_r = [r for r in range(r0, r1 + 1) if ctx.admin or r not in hr]
    vis_c = [c for c in range(c0, c1 + 1) if ctx.admin or c not in hc]
    cut = 0
    if limit and len(vis_r) > limit:
        cut, vis_r = len(vis_r) - limit, vis_r[:limit]
    if not vis_r or not vis_c:
        return Markup('<p class="muted small xs-empty">Здесь ничего не видно.</p>')
    vr, vc = set(vis_r), set(vis_c)
    span, covered = {}, set()
    for a, b, c, d in sh.get("merges", []):
        rs = [r for r in range(a, c + 1) if r in vr]
        cs = [x for x in range(b, d + 1) if x in vc]
        if not rs or not cs:
            continue
        shown = ctx.admin or (a not in hr and b not in hc)     # объединение, чья левая верхняя ячейка скрыта, игроку пустое
        span[(rs[0], cs[0])] = (len(rs), len(cs), (a, b) if shown else None)
        covered |= {(r, x) for r in rs for x in cs} - {(rs[0], cs[0])}
    fr, fc = (sh.get("freeze") or [0, 0]) if (r0, c0) == (0, 0) else (0, 0)
    widths = sh.get("cols") or []
    fixed = bool(widths) or bool(sh.get("dw"))
    dw = sh.get("dw") or 96
    out = []
    if fixed:                     # ширины столбцов — как в Excel; длинный текст переносится внутри столбца
        ws = [(widths[c] if c < len(widths) and widths[c] else dw) for c in vis_c]
        out.append(f'<table class="xs xs-fixed" style="width:{sum(ws)}px"><colgroup>'
                   + "".join(f'<col style="width:{w}px">' for w in ws) + "</colgroup><tbody>")
    else:
        out.append('<table class="xs"><tbody>')
    for r in vis_r:
        row = rows[r]
        out.append(f'<tr{" class=xs-hid" if r in hr else ""}{f" data-fr={r}" if r < fr else ""}>')
        for c in vis_c:
            if (r, c) in covered:
                continue
            attrs, src = "", (r, c)
            if (r, c) in span:
                rs, cs, src = span[(r, c)]
                attrs = (f' rowspan="{rs}"' if rs > 1 else "") + (f' colspan="{cs}"' if cs > 1 else "")
            cell = None
            if src is not None:
                sr, sc = src
                cell = rows[sr][sc] if sc < len(rows[sr]) else None
            html, kind = _cell_html(cell, ctx)
            cls = " ".join(x for x in (kind, "xs-hid" if c in hc else "", "xs-fc" if c < fc else "") if x)
            s = cell.get("s") if isinstance(cell, dict) else None
            style = styles_css[s] if s is not None and s < len(styles_css) and styles_css[s] else ""
            out.append(f'<td{f" class={chr(34)}{cls}{chr(34)}" if cls else ""}{attrs}'
                       f'{f" style={chr(34)}{style}{chr(34)}" if style else ""}>{html}</td>')
        out.append("</tr>")
    out.append("</tbody></table>")
    html = f'<div class="xs-wrap" tabindex="0">{"".join(out)}</div>'
    if cut:
        more = f' <a href="{escape(more_url)}">Открыть таблицу</a>' if more_url else ""
        html += f'<p class="muted small xs-more">И ещё {count(cut, 'строка', 'строки', 'строк')}.{more}</p>'
    return Markup(html)


def styles_css(data):
    return [css_of(st) for st in data["styles"]]


def view_sheets(data, admin, known=None):
    """Листы для страницы, версии и телевизора: [{name, hidden, html}]."""
    ctx, css = _Ctx(admin, known), styles_css(data)
    return [{"name": sh["name"], "hidden": bool(sh.get("hidden")), "html": table_html(sh, css, ctx)}
            for sh in visible_sheets(data, admin)]


def embed_target(target, known, admin):
    """Таблица, которую раскрыла бы вставка ![[Таблица#Лист|A1:C5]], или None: цель — не таблица либо скрыта от зрителя."""
    art = known.get(A.key_of(A.link_target(" ".join(target.partition("#")[0].split()), known)))
    return art if art is not None and art["kind"] == KIND and (admin or not art["is_secret"]) else None


def embed_html(target, rest, known, admin):
    """Вставка ![[Таблица#Лист|A1:C5]] в статью: (html, в строку ли) или None, если цель — не таблица.
    Одна ячейка («|B3») — её текст прямо в строке, как в Sheet Plus."""
    page, _, sheet = target.partition("#")
    page = " ".join(page.split())
    title = A.link_target(page, known)
    art = known.get(A.key_of(title))
    if art is None or art["kind"] != KIND:
        return None
    if art["is_secret"] and not admin:
        return f'<span class="wikilink-hidden">{escape(title)}</span>', True
    cache = g.setdefault("sheet_cache", {})
    if art["title_key"] not in cache:
        row = A.get_db().execute("SELECT content FROM articles WHERE title_key = ?", (art["title_key"],)).fetchone()
        cache[art["title_key"]] = loads(row["content"] if row else "")
    data = cache[art["title_key"]]
    sheets = visible_sheets(data, admin)
    name = " ".join(sheet.split()).casefold()
    sh = next((s for s in sheets if s["name"].casefold() == name), None) if name else (sheets[0] if sheets else None)
    url = url_for("article", title=art["title"], sheet=sh["name"] if sh and len(data["sheets"]) > 1 else None)
    if sh is None:
        return f'<a class="wikilink" href="{url}">{escape(title)}</a>', True
    rng = parse_range(rest)
    ctx = _Ctx(admin, known)
    if rng and rng[:2] == rng[2:]:
        r, c = rng[:2]
        hidden = not admin and (r in sh.get("hr", []) or c in sh.get("hc", []))
        cell = sh["rows"][r][c] if r < len(sh["rows"]) and c < len(sh["rows"][r]) and not hidden else None
        return f'<span class="xs-cell">{_cell_html(cell, ctx)[0]}</span>', True
    caption = f"{title} › {sh['name']}" if len(data["sheets"]) > 1 else title
    table = table_html(sh, styles_css(data), ctx, rng, limit=EMBED_ROWS, more_url=url)
    return (f'<figure class="xs-embed">{table}<figcaption class="muted small">{A.icon("u-grid")} '
            f'<a href="{url}">{escape(caption)}</a>{escape(" · " + rest.split("<")[0].split("{")[0].strip()) if rng else ""}'
            f'</figcaption></figure>'), False


# ---------------------------------------------------------------------------------------------------------------------
# Выгрузка в Excel
# ---------------------------------------------------------------------------------------------------------------------
def to_xlsx(data):
    import openpyxl
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    taken = set()
    styles = data["styles"]
    for sh in data["sheets"]:
        title = re.sub(r"[\[\]:*?/\\]", " ", sh["name"])[:31].strip() or "Лист"
        base, i = title, 2
        while title.casefold() in taken:
            title = f"{base[:27]} ({i})"
            i += 1
        taken.add(title.casefold())
        ws = wb.create_sheet(title)
        for r, row in enumerate(sh["rows"], 1):
            for c, cell in enumerate(row, 1):
                if cell is None:
                    continue
                d = cell if isinstance(cell, dict) else {"v": cell}
                x = ws.cell(row=r, column=c)
                if d.get("f"):
                    x.value = d["f"]
                elif d.get("d"):
                    x.value = datetime.fromisoformat(d["d"])
                    x.number_format = "dd.mm.yyyy hh:mm" if d["d"][11:] not in ("", "00:00:00") else "dd.mm.yyyy"
                elif "n" in d:
                    x.value = d["n"]
                else:
                    x.value = d.get("v", "")
                if d.get("h"):
                    x.hyperlink = d["h"]
                st = styles[d["s"]] if isinstance(d.get("s"), int) and d["s"] < len(styles) else None
                if st:
                    x.font = Font(bold=bool(st.get("b")), italic=bool(st.get("i")), underline="single" if st.get("u") else None,
                                  strike=bool(st.get("st")), size=st.get("fs"), color=st["c"][1:].upper() if st.get("c") else None)
                    if st.get("bg"):
                        x.fill = PatternFill("solid", fgColor=st["bg"][1:].upper())
                    if st.get("al") or st.get("va") or st.get("wr"):
                        x.alignment = Alignment(horizontal={"l": "left", "c": "center", "r": "right"}.get(st.get("al")),
                                                vertical={"t": "top", "m": "center", "b": "bottom"}.get(st.get("va")),
                                                wrap_text=bool(st.get("wr")))
        for a, b, c, d in sh.get("merges", []):
            ws.merge_cells(start_row=a + 1, start_column=b + 1, end_row=c + 1, end_column=d + 1)
        for c, w in enumerate(sh.get("cols", []), 1):
            if w:
                ws.column_dimensions[get_column_letter(c)].width = round((w - 5) / 7, 2)
        for c in sh.get("hc", []):
            ws.column_dimensions[get_column_letter(c + 1)].hidden = True
        for r in sh.get("hr", []):
            ws.row_dimensions[r + 1].hidden = True
        if sh.get("freeze"):
            ws.freeze_panes = f"{get_column_letter(sh['freeze'][1] + 1)}{sh['freeze'][0] + 1}"
        if sh.get("hidden"):
            ws.sheet_state = "hidden"
    if all(ws.sheet_state == "hidden" for ws in wb.worksheets):
        wb.worksheets[0].sheet_state = "visible"                 # Excel не откроет книгу без видимого листа
    wb.active = next(i for i, ws in enumerate(wb.worksheets) if ws.sheet_state == "visible")
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


# ---------------------------------------------------------------------------------------------------------------------
# Импорт из Obsidian (вызывается из app.import_vault после заметок и досок)
# ---------------------------------------------------------------------------------------------------------------------
def save_new(db, title, category, data, secret, source, comment):
    uid, ts, content = A.current_user()["id"], A.now(), dumps(data)
    aid = db.execute("INSERT INTO articles (title, title_key, category, content, is_secret, created_by, created_at,"
                     " updated_by, updated_at, source, kind) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                     (title, A.key_of(title), category, content, secret, uid, ts, uid, ts, source, KIND)).lastrowid
    A.add_revision(db, aid, title, category, content, secret, comment)
    A.save_links(db, aid, link_text(data))
    return aid


def import_sheets(files, report, overwrite):
    db, uid, ts = A.get_db(), A.current_user()["id"], A.now()
    seen = set()
    for p, b in files:
        if not claims(p, b):
            continue
        title = file_title(p)
        if not title:
            continue
        try:
            data = clean(parse_file(p.split("/")[-1], b))
        except SheetError as e:
            report["errors"].append(f"{p}: {e}")
            continue
        row = A.vault_article(db, p, title)
        if row is not None and row["kind"] != KIND:          # «Цены.md» и «Цены.xlsx»
            title = title[:120 - len(SUFFIX)] + SUFFIX
            row = db.execute("SELECT * FROM articles WHERE title_key = ?", (A.key_of(title),)).fetchone()
            if row is not None and row["kind"] != KIND:
                report["errors"].append(f"{p}: название «{title}» уже занято статьёй")
                continue
        if A.key_of(title) in seen:
            report["errors"].append(f"{p}: таблица «{title}» уже взята из другого файла с тем же именем")
            continue
        seen.add(A.key_of(title))
        content = dumps(data)
        category = A.vault_category(p.split("/")[:-1])
        if row is None:
            save_new(db, title, category, data, 1, p, "Импорт таблицы (скрыта)")
            report["created"].append(title)
            report["sheets"] += 1
        elif row["content"] == content:
            report["same"] += 1
        elif overwrite:
            cat = row["category"] or category
            db.execute("UPDATE articles SET content = ?, category = ?, updated_by = ?, updated_at = ?, source = ? WHERE id = ?",
                       (content, cat, uid, ts, p, row["id"]))
            A.add_revision(db, row["id"], row["title"], cat, content, row["is_secret"], "Импорт таблицы (обновление)")
            A.save_links(db, row["id"], link_text(data))
            report["updated"].append(row["title"])
            report["sheets"] += 1
        else:
            report["skipped"].append(row["title"])


# ---------------------------------------------------------------------------------------------------------------------
# Страницы (показ вызывается из app.article, app.revision и телевизора)
# ---------------------------------------------------------------------------------------------------------------------
def page(art):
    as_player = A.is_admin() and request.args.get("as") == "player"
    g.as_player = as_player
    admin = A.is_admin() and not as_player
    data = loads(art["content"])
    sheets = view_sheets(data, admin)
    want = (request.args.get("sheet") or "").casefold()
    active = next((i for i, s in enumerate(sheets) if s["name"].casefold() == want), 0)
    backlinks = A.get_db().execute(
        "SELECT a.title, a.is_secret FROM links l JOIN articles a ON a.id = l.from_id"
        " WHERE l.to_key = ?" + A.visible_filter() + " ORDER BY a.title", (art["title_key"],)).fetchall()
    return render_template("sheet.html", art=art, sheets=sheets, active=active, as_player=as_player,
                           secret_blocks=admin and has_secrets(data), backlinks=backlinks, accept=UPLOAD_ACCEPT)


def all_sheets_html(data, admin):
    parts = []
    for s in view_sheets(data, admin):
        head = f'<h2 class="xs-title">{escape(s["name"])}</h2>' if len(data["sheets"]) > 1 else ""
        parts.append(head + str(s["html"]))
    return Markup("".join(parts) or '<p class="muted">Таблица пустая.</p>')


def revision_page(rev):
    return render_template("revision.html", rev=rev, html=all_sheets_html(loads(rev["content"]), A.is_admin()),
                           what="таблицы")


def tv_ctx(art):
    """Таблица на телевизоре — глазами игроков (g.tv_view уже стоит: is_admin() — False)."""
    return {"title": art["title"], "category": art["category"], "html": all_sheets_html(loads(art["content"]), False)}


def check_title(title, aid=None):
    if not title:
        return "Укажите название таблицы."
    if len(title) > 120 or any(c in title for c in "[]|#/\\"):
        return "Название до 120 символов и без символов [ ] | # / \\"
    clash = A.get_db().execute("SELECT id FROM articles WHERE title_key = ?", (A.key_of(title),)).fetchone()
    if clash and clash["id"] != aid:
        return "Статья, доска или таблица с таким названием уже есть."
    return None


def categories():
    return sorted({r["category"] for r in A.all_categories()} | set(A.DEFAULT_CATEGORIES))


def install(a):
    global A
    A = a
    app = a.app

    def answer(error=None, code=400, **data):
        if error:
            return dict({"ok": False, "error": error}, **data), code
        return dict({"ok": True}, **data)

    def sheet_row(aid):
        row = a.get_db().execute("SELECT * FROM articles WHERE id = ?", (aid,)).fetchone()
        if row is None or row["kind"] != KIND:
            abort(404)
        return row

    def upload():
        """Файл таблицы из формы: (данные, имя файла) или (None, None); SheetError — если не прочитать."""
        up = request.files.get("file")
        if not up or not up.filename:
            return None, None
        raw = up.read(MAX_FILE + 1)
        name = up.filename.replace("\\", "/").split("/")[-1]
        return clean(parse_file(name, raw)), name

    @app.route("/sheet/new", methods=["GET", "POST"])
    @a.admin_required
    def sheet_new():
        """Новая таблица: пустая или из файла Excel, CSV, Sheet Plus."""
        form = {"title": request.args.get("title", ""), "category": request.args.get("category", ""), "is_secret": 1}
        if request.method == "POST":
            form = {"title": " ".join(request.form.get("title", "").split()),
                    "category": " ".join(request.form.get("category", "").split())[:120],
                    "is_secret": 1 if request.form.get("is_secret") else 0}
            try:
                data, name = upload()
            except SheetError as e:
                flash(f"Не получилось прочитать таблицу: {e}.", "error")
                return render_template("sheet_new.html", form=form, categories=categories(), accept=UPLOAD_ACCEPT)
            if data is None:
                data = empty()
            elif not form["title"]:
                form["title"] = file_title(name)
            error = check_title(form["title"])
            if error:
                flash(error, "error")
                return render_template("sheet_new.html", form=form, categories=categories(), accept=UPLOAD_ACCEPT)
            db = a.get_db()
            save_new(db, form["title"], form["category"], data, form["is_secret"], name or "",
                     "Создание таблицы" + (f" из файла {name}" if name else ""))
            db.commit()
            return redirect(url_for("article", title=form["title"]) if name else url_for("sheet_edit", title=form["title"]))
        return render_template("sheet_new.html", form=form, categories=categories(), accept=UPLOAD_ACCEPT)

    @app.get("/sheet/edit/<path:title>")
    @a.admin_required
    def sheet_edit(title):
        art = a.get_article(title)
        if art is None:
            return redirect(url_for("sheet_new", title=title))
        if art["kind"] != KIND:
            return redirect(url_for("edit", title=art["title"]))
        if art["title"] != title:
            return redirect(url_for("sheet_edit", title=art["title"]))
        data = loads(art["content"])
        cfg = {"urls": {"save": url_for("sheet_save", aid=art["id"]), "view": url_for("article", title=art["title"])},
               "base": art["updated_at"], "icons": a.asset("icons.svg")}
        return render_template("sheet_edit.html", art=art, data=data, cfg=cfg, categories=categories())

    @app.post("/sheet/<int:aid>/save")
    @a.admin_required
    def sheet_save(aid):
        db, row = a.get_db(), sheet_row(aid)
        f = request.files.get("sheet")
        raw = f.read(MAX_BYTES + 1) if f else request.form.get("sheet", "").encode("utf-8")
        if len(raw) > MAX_BYTES:
            return answer("Таблица слишком большая: больше 24 МБ.", 413)
        try:
            data = clean(json.loads(raw.decode("utf-8-sig")))
        except (UnicodeDecodeError, ValueError):
            return answer("Не получилось прочитать таблицу. Обновите страницу и попробуйте ещё раз.")
        title = " ".join(request.form.get("title", row["title"]).split())
        category = " ".join(request.form.get("category", row["category"]).split())[:120]
        secret = 1 if request.form.get("is_secret") else 0
        error = check_title(title, aid)
        if error:
            return answer(error)
        base = request.form.get("base", "")
        if base and base != row["updated_at"] and not request.form.get("force"):
            return answer("Таблицу уже сохранили в другом окне или на другом устройстве.", 409, conflict=True)
        content = dumps(data)
        updated = row["updated_at"]
        if (content, title, category, secret) != (row["content"], row["title"], row["category"], row["is_secret"]):
            updated, uid = a.now(), a.current_user()["id"]
            db.execute("UPDATE articles SET title = ?, title_key = ?, category = ?, content = ?, is_secret = ?, updated_by = ?,"
                       " updated_at = ? WHERE id = ?", (title, a.key_of(title), category, content, secret, uid, updated, aid))
            a.add_revision(db, aid, title, category, content, secret, "Правка таблицы")
            a.save_links(db, aid, link_text(data))
            if a.key_of(row["title"]) != a.key_of(title):
                a.rename_links(db, row["title"], title)
            db.commit()
        return answer(updated_at=updated, title=title, view=url_for("article", title=title),
                      edit=url_for("sheet_edit", title=title))

    @app.post("/sheet/<int:aid>/replace")
    @a.admin_required
    def sheet_replace(aid):
        """Новая версия таблицы из файла: поправили в Excel или Obsidian — загрузили поверх (старая — в истории)."""
        db, row = a.get_db(), sheet_row(aid)
        try:
            data, name = upload()
        except SheetError as e:
            flash(f"Не получилось прочитать таблицу: {e}.", "error")
            return redirect(url_for("article", title=row["title"]))
        if data is None:
            flash("Выберите файл таблицы.", "error")
            return redirect(url_for("article", title=row["title"]))
        content = dumps(data)
        if content != row["content"]:
            db.execute("UPDATE articles SET content = ?, updated_by = ?, updated_at = ? WHERE id = ?",
                       (content, a.current_user()["id"], a.now(), aid))
            a.add_revision(db, aid, row["title"], row["category"], content, row["is_secret"], f"Новая версия из файла {name}")
            a.save_links(db, aid, link_text(data))
            db.commit()
            flash(f"Таблица обновлена из файла {name}. Прошлая версия — в истории изменений.", "ok")
        else:
            flash("В файле та же таблица — ничего не изменилось.", "ok")
        return redirect(url_for("article", title=row["title"]))

    @app.get("/sheet/<int:aid>/xlsx")
    @a.admin_required
    def sheet_xlsx(aid):
        """Скачать таблицу файлом Excel (со скрытыми листами, строками и столбцами — как они были скрыты)."""
        row = sheet_row(aid)
        try:
            body = to_xlsx(loads(row["content"]))
        except ImportError:
            flash("На сайте не установлена библиотека openpyxl, которая пишет файлы Excel (pip install openpyxl).", "error")
            return redirect(url_for("article", title=row["title"]))
        return send_file(io.BytesIO(body), as_attachment=True, download_name=row["title"] + ".xlsx",
                         mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
