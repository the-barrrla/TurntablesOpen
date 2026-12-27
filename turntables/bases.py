"""Базы вики — «Базы» Obsidian (файлы .base, Obsidian 1.9+): таблица, карточки или список статей, отобранных
по свойствам из шапки, меткам, разделам и ссылкам.

База — та же статья вики (таблица articles, kind = 'base'): название, раздел, видимость, история версий, а в content
лежит текст файла .base (YAML) как есть — его можно скачать обратно в Obsidian. Показывает базу page() (вкладки видов —
static/sheet.js, как листы таблицы), в статью её вставляют так же, как в Obsidian: ![[Книги.base]],
![[Книги.base#Вид]] или блоком ```base … ```.

Что решено здесь:
  * выражения фильтров и формул (file.hasTag("нпс"), status != "done", price * 2 …) разбирает свой маленький
    разборщик, без eval: только значения, сравнения, арифметика и известные функции; на расчёт есть предел шагов;
  * база видит только то, что видит зритель: игроку — только открытые статьи, без тайных свойств и без %%…%%;
  * заметка и база с одним названием («Книги.md» и «Книги.base») — база получает имя «Книги (база)».

Подключение: bases.install(модуль app) в конце app.py; app.special, render_content (вставки), import_vault.
"""
import datetime as dt
import functools
import io
import math
import os
import re

from flask import abort, flash, g, redirect, render_template, request, send_file, url_for
from markupsafe import Markup, escape
from werkzeug.utils import secure_filename

KIND = "base"
LABEL = "база"
EDIT_ENDPOINT = "base_edit"
SUFFIX = " (база)"
IMPORT_EXTS = (".base",)
MAX_FILE = 256 * 1024                      # текст базы
MAX_EXPR = 2000                            # знаков в одном выражении
MAX_VIEWS = 30
MAX_SHOWN = 1000                           # строк в одном виде (limit — меньше)
MAX_STEPS = 2_000_000                      # шагов расчёта на одну базу на странице
# …и на все базы страницы вместе: вставок и блоков ```base в текстах может быть много. В статье вики и на странице самой
# базы — столько же, сколько одной базе; в остальных текстах (журнал, предыстория — их пишут и игроки) — вдесятеро меньше.
PAGE_STEPS = {"article": MAX_STEPS, "text": 200_000}
MAX_TEXT = 100_000                         # длина строки, которую можно собрать в формуле
A = None                                   # модуль app: задаётся в install()

STARTER = """# База — таблица статей вики, отобранных по свойствам, как «Базы» в Obsidian.
# Свойства статей — это шапка между --- в начале статьи, например:
#   ---
#   раса: эльф
#   tags: [нпс, город]
#   ---
filters:
  and:
    - file.hasTag("нпс")
views:
  - type: table
    name: Таблица
    order:
      - file.name
      - note.раса
      - file.folder
  - type: cards
    name: Карточки
    image: note.портрет
"""


class BaseError(Exception):
    """Ошибка в тексте базы: понятное сообщение для Мастера."""


class Budget(Exception):
    """База считается слишком долго."""


PAGE_BUSY = "Базы на этой странице считаются слишком долго: эта не показана."


# ---------------------------------------------------------------------------------------------------------------------
# Выражения: разбор
# ---------------------------------------------------------------------------------------------------------------------
TOKEN_RE = re.compile(r"""\s*(?:(?P<num>\d+(?:\.\d+)?)|(?P<str>"(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*')|(?P<name>[^\W\d]\w*)
                          |(?P<op>==|!=|>=|<=|&&|\|\||[-+*/%<>!().,\[\]]))""", re.X)
BINARY = {"||": 1, "&&": 2, "==": 3, "!=": 3, "<": 4, ">": 4, "<=": 4, ">=": 4, "+": 5, "-": 5, "*": 6, "/": 6, "%": 6}
ESCAPES = {"n": "\n", "t": "\t"}


def tokens(src):
    out, pos, src = [], 0, src.rstrip()
    while pos < len(src):
        m = TOKEN_RE.match(src, pos)
        if not m or m.end() == pos:
            raise BaseError(f"непонятный знак «{src[pos:].strip()[:1]}»")
        kind = m.lastgroup
        val = m.group(kind)
        if kind == "str":
            val = re.sub(r"\\(.)", lambda e: ESCAPES.get(e.group(1), e.group(1)), val[1:-1], flags=re.S)
        out.append((kind, val))
        pos = m.end()
    return out


class Parser:
    def __init__(self, toks):
        self.t, self.i = toks, 0

    def peek(self):
        return self.t[self.i] if self.i < len(self.t) else (None, None)

    def expect(self, val):
        if self.peek() != ("op", val):
            got = self.peek()[1]
            raise BaseError(f"ожидался знак «{val}»" + (f", а стоит «{got}»" if got else ", а выражение кончилось"))
        self.i += 1

    def expr(self, min_prec=1, depth=0):
        left = self.unary(depth)
        while True:
            kind, val = self.peek()
            if kind != "op" or val not in BINARY or BINARY[val] < min_prec:
                return left
            self.i += 1
            left = ("bin", val, left, self.expr(BINARY[val] + 1, depth + 1))

    def unary(self, depth):
        if depth > 60:
            raise BaseError("слишком глубокое выражение")
        kind, val = self.peek()
        if kind == "op" and val in ("!", "-"):
            self.i += 1
            return ("un", val, self.unary(depth + 1))
        return self.postfix(self.primary(depth), depth)

    def primary(self, depth):
        kind, val = self.peek()
        self.i += 1
        if kind == "num":
            return ("lit", float(val) if "." in val else int(val))
        if kind == "str":
            return ("lit", val)
        if kind == "name":
            return {"true": ("lit", True), "false": ("lit", False), "null": ("lit", None)}.get(val, ("name", val))
        if val == "(":
            e = self.expr(1, depth + 1)
            self.expect(")")
            return e
        if val == "[":
            items = self.args("]", depth)
            return ("list", items)
        raise BaseError("выражение оборвалось" if kind is None else f"не на месте «{val}»")

    def args(self, close, depth):
        items = []
        if self.peek() == ("op", close):
            self.i += 1
            return items
        while True:
            items.append(self.expr(1, depth + 1))
            if self.peek() == ("op", ","):
                self.i += 1
                continue
            self.expect(close)
            return items

    def postfix(self, node, depth):
        while True:
            kind, val = self.peek()
            if kind != "op":
                return node
            if val == ".":
                self.i += 1
                k2, name = self.peek()
                if k2 != "name":
                    raise BaseError("после точки нужно имя")
                self.i += 1
                node = ("get", node, name)
            elif val == "(":
                self.i += 1
                node = ("call", node, self.args(")", depth))
            elif val == "[":
                self.i += 1
                idx = self.expr(1, depth + 1)
                self.expect("]")
                node = ("index", node, idx)
            else:
                return node


@functools.lru_cache(maxsize=2048)
def _compile(src):
    try:
        if len(src) > MAX_EXPR:
            raise BaseError(f"выражение длиннее {MAX_EXPR} знаков")
        p = Parser(tokens(src))
        if not p.t:
            raise BaseError("пустое выражение")
        node = p.expr()
        if p.i < len(p.t):
            raise BaseError(f"лишнее «{p.t[p.i][1]}»")
        return node, None
    except BaseError as e:
        return None, str(e)
    except RecursionError:
        return None, "слишком глубокое выражение"


def compile_expr(src, where):
    if isinstance(src, bool) or isinstance(src, (int, float)):
        return ("lit", src)
    if not isinstance(src, str):
        raise BaseError(f"{where}: ожидалось выражение в кавычках")
    node, err = _compile(src.strip())
    if err:
        raise BaseError(f"{where}: {err} — «{src.strip()[:80]}»")
    return node


# ---------------------------------------------------------------------------------------------------------------------
# Значения
# ---------------------------------------------------------------------------------------------------------------------
class Link:
    __slots__ = ("target", "label")

    def __init__(self, target, label=None):
        self.target, self.label = " ".join(str(target).split()), label

    def key(self):
        return A.key_of(A.link_name(self.target.split("#")[0]))


LINK_RE = re.compile(r"^\s*\[\[([^\[\]|]+?)(?:\\?\|([^\[\]]+?))?\]\]\s*$")
DT_RE = re.compile(r"^\s*(\d{4})-(\d{2})-(\d{2})(?:[T ](\d{2}):(\d{2})(?::(\d{2}))?)?")


def norm(v, depth=0):
    """Значение свойства из шапки → значение базы: «[[Статья]]» — ссылка, даты — datetime."""
    if depth > 20:
        return None
    if isinstance(v, str):
        m = LINK_RE.match(v)
        return Link(m.group(1), m.group(2)) if m else v
    if isinstance(v, list):
        if len(v) == 1 and isinstance(v[0], list) and len(v[0]) == 1 and isinstance(v[0][0], str):
            return Link(v[0][0])                     # [[Ссылка]] без кавычек — так её читает YAML
        return [norm(i, depth + 1) for i in v[:500]]
    if isinstance(v, dt.datetime):
        return v.replace(tzinfo=None)
    if isinstance(v, dt.date):
        return dt.datetime(v.year, v.month, v.day)
    if isinstance(v, dict):
        return {str(k): norm(x, depth + 1) for k, x in list(v.items())[:200]}
    return v


def to_dt(v):
    if isinstance(v, dt.datetime):
        return v.replace(tzinfo=None)
    if isinstance(v, dt.date):
        return dt.datetime(v.year, v.month, v.day)
    if isinstance(v, str):
        m = DT_RE.match(v)
        if m:
            try:
                return dt.datetime(*(int(x) for x in m.groups(default="0")))
            except ValueError:
                return None
    return None


def is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def truthy(v):
    if isinstance(v, float) and math.isnan(v):
        return False
    return not (v is None or v is False or v == 0 and is_num(v) or v == "" or v == [] or v == {})


def empty(v):
    return v is None or v == "" or v == [] or v == {}


def fmt_num(v):
    if isinstance(v, float):
        if math.isnan(v) or math.isinf(v):
            return ""
        if v.is_integer() and abs(v) < 1e15:
            return str(int(v))
        return f"{v:.10g}"
    return str(v)


def text(v):
    """Значение → строка (склейка «+», join, toString)."""
    if v is None:
        return ""
    if isinstance(v, bool):
        return "true" if v else "false"
    if is_num(v):
        return fmt_num(v)
    if isinstance(v, dt.datetime):
        return v.strftime("%Y-%m-%d") if (v.hour, v.minute, v.second) == (0, 0, 0) else v.strftime("%Y-%m-%d %H:%M")
    if isinstance(v, Link):
        return v.label or v.target
    if isinstance(v, Ref):
        return v.item.title if v.item else ""
    if isinstance(v, list):
        return ", ".join(text(i) for i in v)
    if isinstance(v, dict):
        return ", ".join(f"{k}: {text(x)}" for k, x in v.items())
    return str(v)


def key_of_value(v):
    """Ключ статьи для сравнения ссылок: [[X]], link("X"), file — один и тот же X."""
    if isinstance(v, Link):
        return v.key()
    if isinstance(v, Ref) and v.item:
        return A.key_of(v.item.title)
    if isinstance(v, str):
        m = LINK_RE.match(v)
        return A.key_of(A.link_name((m.group(1) if m else v).split("#")[0]))
    return None


def eq(a, b):
    if isinstance(a, (Link, Ref)) or isinstance(b, (Link, Ref)):
        ka, kb = key_of_value(a), key_of_value(b)
        return ka is not None and ka == kb
    if is_num(a) and is_num(b):
        return a == b
    if isinstance(a, bool) or isinstance(b, bool):
        return a is b
    if isinstance(a, dt.datetime) or isinstance(b, dt.datetime):
        da, db = to_dt(a), to_dt(b)
        return da is not None and da == db
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(eq(x, y) for x, y in zip(a, b))
    return type(a) is type(b) and a == b


def cmp(a, b):
    """-1, 0, 1 или None, если не сравнить."""
    if is_num(a) and is_num(b):
        return (a > b) - (a < b)
    if isinstance(a, dt.datetime) or isinstance(b, dt.datetime):
        da, db = to_dt(a), to_dt(b)
        return None if da is None or db is None else (da > db) - (da < db)
    if isinstance(a, (str, Link, Ref)) and isinstance(b, (str, Link, Ref)):
        sa, sb = text(a).casefold(), text(b).casefold()
        return (sa > sb) - (sa < sb)
    if isinstance(a, bool) and isinstance(b, bool):
        return (a > b) - (a < b)
    return None


# ---------------------------------------------------------------------------------------------------------------------
# Статьи как строки базы
# ---------------------------------------------------------------------------------------------------------------------
EXT = {"": "md", "board": "canvas", "sheet": "xlsx", "base": "base"}
TAG_RE = re.compile(r"(?<![\w#/&\[])#([^\s#!\"$%&'()*+,.:;<=>?@^`{|}~\[\]\\]*[^\W\d][^\s#!\"$%&'()*+,.:;<=>?@^`{|}~\[\]\\]*)")
CODE_RE = re.compile(r"```.*?```|~~~.*?~~~|`[^`\n]*`", re.S)


class Item:
    """Статья глазами зрителя: свойства, метки и ссылки считаются, когда понадобятся."""

    def __init__(self, row, admin):
        self.row, self.admin = row, admin
        self.title = row["title"]
        self._meta = self._tags = self._links = None

    @property
    def kind(self):
        return self.row["kind"] or ""

    @property
    def folder(self):
        return "/".join(p.strip() for p in (self.row["category"] or "").split(A.CATEGORY_SEP.strip()) if p.strip())

    @property
    def body(self):
        content = A.FRONTMATTER_RE.sub("", self.row["content"] or "", count=1) if not self.kind else ""
        return content if self.admin else A.player_text(content)

    @property
    def meta(self):
        if self._meta is None:
            raw = A.parse_meta(self.row["content"] or "")[0] if not self.kind else {}
            self._meta = {k: norm(v) for k, v in raw.items() if self.admin or not A.prop_secret(k)}
        return self._meta

    def prop(self, name):
        meta = self.meta
        if name in meta:
            return meta[name]
        low = str(name).casefold()
        return next((v for k, v in meta.items() if k.casefold() == low), None)

    @property
    def tags(self):
        if self._tags is None:
            out = []
            raw = self.meta.get("tags", self.meta.get("tag"))
            for t in (raw if isinstance(raw, list) else re.split(r"[,\s]+", raw) if isinstance(raw, str) else []):
                if isinstance(t, str) and t.strip().lstrip("#"):
                    out.append(t.strip().lstrip("#"))
            out += TAG_RE.findall(CODE_RE.sub(" ", self.body))
            self._tags = list(dict.fromkeys(out))
        return self._tags

    @property
    def links(self):
        if self._links is None:
            src = self.body if not self.kind else (A.special(self.kind).links_of(self.row["content"]) if self.admin else "")
            out = [Link(m.group(1).split("#")[0]) for m in A.WIKILINK_RE.finditer(src) if m.group(1).split("#")[0].strip()]

            def walk(v, depth=0):
                if isinstance(v, Link):
                    out.append(v)
                elif isinstance(v, list) and depth < 5:
                    for x in v:
                        walk(x, depth + 1)
            for v in self.meta.values():
                walk(v)
            self._links = out
        return self._links

    def file(self, name):
        r = self.row
        if name in ("name", "basename"):
            return self.title
        if name == "ext":
            return EXT.get(self.kind, "md")
        if name == "folder":
            return self.folder
        if name == "path":
            return (self.folder + "/" if self.folder else "") + self.title + "." + EXT.get(self.kind, "md")
        if name == "size":
            return len(((r["content"] or "") if self.admin else self.body).encode("utf-8"))
        if name == "ctime":
            return to_dt(r["created_at"])
        if name == "mtime":
            return to_dt(r["updated_at"])
        if name == "tags":
            return list(self.tags)
        if name == "links":
            return list(self.links)
        if name == "properties":
            return dict(self.meta)
        if name == "file":
            return FileRef(self)
        return None


class Ref:
    def __init__(self, item):
        self.item = item


class FileRef(Ref):
    """file.…: имя, раздел, метки, ссылки статьи."""


class NoteRef(Ref):
    """note.…: свойства из шапки."""


class ThisRef(Ref):
    """this — статья, в которую вставлена база (или сама база)."""


class FormulaRef:
    def __init__(self, ctx):
        self.ctx = ctx


# ---------------------------------------------------------------------------------------------------------------------
# Выражения: расчёт
# ---------------------------------------------------------------------------------------------------------------------
class Ctx:
    def __init__(self, base, item):
        self.base, self.item = base, item
        self.cache, self.stack = {}, set()

    def formula(self, name):
        if name in self.cache:
            return self.cache[name]
        node = self.base.formulas.get(name)
        if node is None or name in self.stack:             # нет такой формулы или формула ссылается сама на себя
            return None
        self.stack.add(name)
        try:
            v = ev(node, self)
        finally:
            self.stack.discard(name)
        self.cache[name] = v
        return v


def tick(ctx):
    ctx.base.steps -= 1
    if ctx.base.steps < 0:
        raise Budget()


def page_steps(spent=0):
    """Сколько шагов расчёта осталось всем базам страницы вместе; spent — сколько потратила очередная."""
    left = g.setdefault("_bases_steps", dict(PAGE_STEPS))
    left[A.embed_kind()] -= spent
    return left[A.embed_kind()]


def ev(node, ctx):
    tick(ctx)
    op = node[0]
    if op == "lit":
        return node[1]
    if op == "list":
        return [ev(x, ctx) for x in node[1]]
    if op == "name":
        name = node[1]
        if name == "file":
            return FileRef(ctx.item)
        if name == "note":
            return NoteRef(ctx.item)
        if name == "formula":
            return FormulaRef(ctx)
        if name == "this":
            return ThisRef(ctx.base.this)
        return ctx.item.prop(name)
    if op == "get":
        return member(ev(node[1], ctx), node[2], ctx)
    if op == "index":
        obj, idx = ev(node[1], ctx), ev(node[2], ctx)
        if isinstance(obj, list) and is_num(idx) and float(idx).is_integer() and -len(obj) <= int(idx) < len(obj):
            return obj[int(idx)]
        if isinstance(obj, str) and is_num(idx) and float(idx).is_integer() and -len(obj) <= int(idx) < len(obj):
            return obj[int(idx)]
        if isinstance(idx, str) and isinstance(obj, (Ref, FormulaRef, dict)):
            return member(obj, idx, ctx)
        return None
    if op == "call":
        callee, args = node[1], node[2]
        if callee[0] == "name":
            fn = FUNCS.get(callee[1])
            return fn(ctx, args) if fn else None
        if callee[0] == "get":
            recv = ev(callee[1], ctx)
            return method(recv, callee[2], [ev(a, ctx) for a in args], ctx)
        return None
    if op == "un":
        v = ev(node[2], ctx)
        if node[1] == "!":
            return not truthy(v)
        return -v if is_num(v) else None
    if op == "bin":
        o = node[1]
        if o == "&&":
            return truthy(ev(node[2], ctx)) and truthy(ev(node[3], ctx))
        if o == "||":
            return truthy(ev(node[2], ctx)) or truthy(ev(node[3], ctx))
        a, b = ev(node[2], ctx), ev(node[3], ctx)
        if o == "==":
            return eq(a, b)
        if o == "!=":
            return not eq(a, b)
        if o in ("<", ">", "<=", ">="):
            c = cmp(a, b)
            return c is not None and {"<": c < 0, ">": c > 0, "<=": c <= 0, ">=": c >= 0}[o]
        return arith(o, a, b)
    return None


def arith(o, a, b):
    if o == "+":
        if is_num(a) and is_num(b):
            return a + b
        if isinstance(a, list) and isinstance(b, list):
            return (a + b)[:5000]
        if isinstance(a, str) or isinstance(b, str):
            s = text(a) + text(b)
            return s if len(s) <= MAX_TEXT else s[:MAX_TEXT]
        return None
    if o == "-" and isinstance(a, dt.datetime) and isinstance(b, dt.datetime):
        return (a - b).total_seconds() * 1000          # как в Obsidian: разница дат — миллисекунды
    if not (is_num(a) and is_num(b)):
        return None
    try:
        if o == "-":
            return a - b
        if o == "*":
            r = a * b
        elif o == "/":
            r = a / b
        else:
            r = math.fmod(a, b) if isinstance(a, float) or isinstance(b, float) else a % b
    except (ZeroDivisionError, OverflowError, ValueError):
        return None
    if isinstance(r, int) and abs(r) > 10 ** 30:
        return float(r)
    if isinstance(r, float) and r.is_integer() and o == "/" and isinstance(a, int) and isinstance(b, int):
        return int(r)
    return r


def has_tag(item, wanted):
    tags = [t.casefold() for t in item.tags]
    for w in wanted:
        w = text(w).strip().lstrip("#").casefold()
        if w and any(t == w or t.startswith(w + "/") for t in tags):
            return True
    return False


def in_folder(item, folder):
    f = "/".join(p.strip() for p in re.split(r"[/\\]", text(folder)) if p.strip()).casefold()
    mine = item.folder.casefold()
    return bool(f) and (mine == f or mine.startswith(f + "/")) or not f and not mine


def member(obj, name, ctx):
    if isinstance(obj, FileRef):
        return obj.item.file(name) if obj.item else None
    if isinstance(obj, NoteRef):
        return obj.item.prop(name) if obj.item else None
    if isinstance(obj, ThisRef):
        if not obj.item:
            return None
        if name == "file":
            return FileRef(obj.item)
        if name == "note":
            return NoteRef(obj.item)
        return obj.item.prop(name)
    if isinstance(obj, FormulaRef):
        return obj.ctx.formula(name)
    if isinstance(obj, dict):
        return obj.get(name)
    if name == "length" and isinstance(obj, (str, list)):
        return len(obj)
    if isinstance(obj, dt.datetime):
        return {"year": obj.year, "month": obj.month, "day": obj.day, "hour": obj.hour, "minute": obj.minute,
                "second": obj.second}.get(name)
    return None


MOMENT_RE = re.compile(r"\[([^\]]*)\]|YYYY|YY|MMMM|MMM|MM|M|DD|D|HH|H|mm|ss")


def date_format(d, fmt):
    def tok(m):
        if m.group(1) is not None:
            return m.group(1)
        t = m.group(0)
        return {"YYYY": f"{d.year:04d}", "YY": f"{d.year % 100:02d}", "MMMM": A.MONTHS_FULL[d.month - 1],
                "MMM": A.MONTHS_FULL[d.month - 1][:3], "MM": f"{d.month:02d}", "M": str(d.month), "DD": f"{d.day:02d}",
                "D": str(d.day), "HH": f"{d.hour:02d}", "H": str(d.hour), "mm": f"{d.minute:02d}", "ss": f"{d.second:02d}"}[t]
    return MOMENT_RE.sub(tok, str(fmt)[:200])


def method(recv, name, args, ctx):
    a0 = args[0] if args else None
    # для любого значения
    if name == "isEmpty":
        return empty(recv)
    if name == "isTruthy":
        return truthy(recv)
    if name == "toString":
        return text(recv)
    if name == "isType":
        kinds = {"string": str, "number": (int, float), "boolean": bool, "list": list, "date": dt.datetime, "link": Link,
                 "file": FileRef, "object": dict, "null": type(None)}
        t = kinds.get(text(a0).lower())
        return bool(t) and isinstance(recv, t) and not (t == (int, float) and isinstance(recv, bool))
    if isinstance(recv, FileRef):
        item = recv.item
        if not item:
            return None
        if name == "hasTag":
            return has_tag(item, args)
        if name == "inFolder":
            return in_folder(item, a0)
        if name == "hasLink":
            k = key_of_value(a0)
            return k is not None and any(link.key() == k for link in item.links)
        if name == "hasProperty":
            return item.prop(text(a0)) is not None or text(a0) in item.meta
        if name == "asLink":
            return Link(item.title, text(a0) if a0 is not None else None)
        return None
    if isinstance(recv, Link):
        if name == "linksTo":
            return key_of_value(a0) == recv.key()
        return None
    if isinstance(recv, str):
        if name == "contains":
            return text(a0) in recv
        if name == "containsAll":
            return all(text(x) in recv for x in args)
        if name == "containsAny":
            return any(text(x) in recv for x in args)
        if name == "startsWith":
            return recv.startswith(text(a0))
        if name == "endsWith":
            return recv.endswith(text(a0))
        if name == "lower":
            return recv.lower()
        if name == "upper":
            return recv.upper()
        if name == "title":
            return recv.title()
        if name == "trim":
            return recv.strip()
        if name == "replace" and len(args) >= 2:
            s = recv.replace(text(args[0]), text(args[1])) if text(args[0]) else recv
            return s[:MAX_TEXT]
        if name == "slice":
            return recv[int(a0) if is_num(a0) else 0:int(args[1]) if len(args) > 1 and is_num(args[1]) else None]
        if name == "split":
            sep = text(a0)
            return (recv.split(sep) if sep else list(recv))[:5000]
        if name == "reverse":
            return recv[::-1]
        if name == "toNumber":
            return number(recv)
        return None
    if isinstance(recv, list):
        if name == "contains":
            return any(eq(x, a0) for x in recv)
        if name == "containsAll":
            return all(any(eq(x, w) for x in recv) for w in args)
        if name == "containsAny":
            return any(any(eq(x, w) for x in recv) for w in args)
        if name == "join":
            return (text(a0) if args else ", ").join(text(x) for x in recv)[:MAX_TEXT]
        if name == "reverse":
            return recv[::-1]
        if name == "unique":
            out = []
            for x in recv:
                if not any(eq(x, y) for y in out):
                    out.append(x)
            return out
        if name == "sort":
            return sorted(recv, key=functools.cmp_to_key(order_cmp))
        if name == "flat":
            return [y for x in recv for y in (x if isinstance(x, list) else [x])][:5000]
        if name == "slice":
            return recv[int(a0) if is_num(a0) else 0:int(args[1]) if len(args) > 1 and is_num(args[1]) else None]
        return None
    if is_num(recv):
        if name == "toFixed":
            n = int(a0) if is_num(a0) else 0
            return f"{recv:.{max(0, min(n, 20))}f}"
        if name == "round":
            n = int(a0) if is_num(a0) else 0
            r = round(recv, max(0, min(n, 20)))
            return int(r) if n <= 0 else r
        if name == "abs":
            return abs(recv)
        if name == "ceil":
            return math.ceil(recv) if math.isfinite(recv) else None
        if name == "floor":
            return math.floor(recv) if math.isfinite(recv) else None
        return None
    if isinstance(recv, dt.datetime):
        if name == "format":
            return date_format(recv, a0 if a0 is not None else "YYYY-MM-DD")
        if name == "date":
            return dt.datetime(recv.year, recv.month, recv.day)
        if name == "time":
            return recv.strftime("%H:%M:%S")
        return None
    return None


def number(v):
    if is_num(v):
        return v
    if isinstance(v, bool):
        return int(v)
    if isinstance(v, str):
        s = v.strip().replace(",", ".").replace("\u00a0", "").replace(" ", "")
        try:
            f = float(s)
        except ValueError:
            return None
        return int(f) if f.is_integer() and "." not in s and "e" not in s.lower() else f
    if isinstance(v, dt.datetime):
        return v.timestamp() * 1000
    return None


def _if(ctx, args):
    if not args:
        return None
    if truthy(ev(args[0], ctx)):
        return ev(args[1], ctx) if len(args) > 1 else None
    return ev(args[2], ctx) if len(args) > 2 else None


def _vals(ctx, args):
    return [ev(a, ctx) for a in args]


def _file(ctx, args):
    k = key_of_value(_vals(ctx, args[:1])[0] if args else None)
    return FileRef(ctx.base.by_key.get(k)) if k in ctx.base.by_key else None


FUNCS = {
    "if": _if,
    "now": lambda ctx, args: dt.datetime.now().replace(microsecond=0),
    "today": lambda ctx, args: dt.datetime.combine(dt.date.today(), dt.time()),
    "date": lambda ctx, args: to_dt(_vals(ctx, args[:1])[0]) if args else None,
    "link": lambda ctx, args: (lambda v: Link(text(v[0]), text(v[1]) if len(v) > 1 else None) if v and v[0] is not None
                               else None)(_vals(ctx, args[:2])),
    "list": lambda ctx, args: (lambda v: v if isinstance(v, list) else [] if v is None else [v])(ev(args[0], ctx)) if args else [],
    "number": lambda ctx, args: number(ev(args[0], ctx)) if args else None,
    "min": lambda ctx, args: min((x for x in _vals(ctx, args) if is_num(x)), default=None),
    "max": lambda ctx, args: max((x for x in _vals(ctx, args) if is_num(x)), default=None),
    "file": _file,
}


# ---------------------------------------------------------------------------------------------------------------------
# Текст базы (YAML) → настройки
# ---------------------------------------------------------------------------------------------------------------------
def prop_id(p):
    p = str(p).strip()
    if p.startswith(("file.", "note.", "formula.")):
        return p
    return "note." + p


def compile_filter(f, where, depth=0):
    """Фильтр: строка-выражение или {and: […], or: […], not: […]}."""
    if depth > 20:
        raise BaseError(f"{where}: слишком глубокие фильтры")
    if f is None:
        return None
    if isinstance(f, (str, bool)):
        return ("expr", compile_expr(f, where))
    if isinstance(f, dict):
        parts = []
        for k, v in f.items():
            if k not in ("and", "or", "not"):
                raise BaseError(f"{where}: в фильтрах бывает только and, or и not, а стоит «{k}»")
            items = v if isinstance(v, list) else [v]
            parts.append((k, [compile_filter(x, where, depth + 1) for x in items if x is not None]))
        return ("group", parts)
    raise BaseError(f"{where}: непонятный фильтр")


def check_filter(flt, ctx):
    if flt is None:
        return True
    if flt[0] == "expr":
        return truthy(ev(flt[1], ctx))
    for kind, items in flt[1]:
        res = [check_filter(x, ctx) for x in items]
        if kind == "and" and not all(res) or kind == "or" and items and not any(res) or kind == "not" and any(res):
            return False
    return True


def parse(content):
    """Текст базы → настройки; ошибка — BaseError."""
    if len(content or "") > MAX_FILE:
        raise BaseError(f"база больше {MAX_FILE // 1024} КБ")
    try:
        yaml, loader = A._meta_loader()
    except ImportError:
        raise BaseError("на сайте не установлена библиотека PyYAML (pip install PyYAML)")
    try:
        raw = yaml.load(content or "", Loader=loader)
    except Exception as e:                          # yaml.YAMLError, RecursionError
        mark = getattr(e, "problem_mark", None)
        raise BaseError("ошибка в тексте базы (YAML)" + (f", строка {mark.line + 1}" if mark else ""))
    raw = raw or {}
    if not isinstance(raw, dict):
        raise BaseError("база — это список настроек «ключ: значение» (YAML)")
    cfg = {"filters": compile_filter(raw.get("filters"), "фильтры базы"), "formulas": {}, "labels": {}, "views": []}
    formulas = raw.get("formulas") or {}
    if not isinstance(formulas, dict):
        raise BaseError("formulas — это список «имя: выражение»")
    for name, src in list(formulas.items())[:200]:
        cfg["formulas"][str(name)] = compile_expr(src, f"формула «{name}»")
    props = raw.get("properties") or {}
    if isinstance(props, dict):
        for pid, conf in props.items():
            if isinstance(conf, dict) and isinstance(conf.get("displayName"), (str, int, float)):
                cfg["labels"][prop_id(pid)] = str(conf["displayName"])[:120]
    views = raw.get("views")
    if views is None:
        views = [{"type": "table", "name": "Таблица"}]
    if not isinstance(views, list):
        raise BaseError("views — это список видов (каждый начинается с «- type: …»)")
    names = set()
    for i, v in enumerate(views[:MAX_VIEWS]):
        if not isinstance(v, dict):
            raise BaseError(f"вид №{i + 1}: ожидались настройки «ключ: значение»")
        name = " ".join(str(v.get("name") or f"Вид {i + 1}").split())[:80]
        while name.casefold() in names:
            name += " ·"
        names.add(name.casefold())
        where = f"вид «{name}»"
        order = v.get("order") or ["file.name"]
        if not isinstance(order, list):
            raise BaseError(f"{where}: order — это список свойств")
        sort = v.get("sort") or []
        sort = [sort] if isinstance(sort, dict) else sort if isinstance(sort, list) else []
        sorts = [(prop_id(s.get("property")), str(s.get("direction", "ASC")).upper() == "DESC")
                 for s in sort if isinstance(s, dict) and s.get("property")]
        group = v.get("groupBy")
        if isinstance(group, str):
            group = {"property": group}
        grp = (prop_id(group["property"]), str(group.get("direction", "ASC")).upper() == "DESC") \
            if isinstance(group, dict) and group.get("property") else None
        limit = v.get("limit")
        sums = v.get("summaries") if isinstance(v.get("summaries"), dict) else {}
        cfg["views"].append({
            "type": str(v.get("type") or "table").lower(), "name": name,
            "filters": compile_filter(v.get("filters"), where),
            "order": [prop_id(p) for p in order[:60] if isinstance(p, (str, int, float))],
            "sort": sorts, "group": grp,
            "limit": max(1, min(int(limit), MAX_SHOWN)) if is_num(limit) else MAX_SHOWN,
            "image": prop_id(v["image"]) if isinstance(v.get("image"), str) and v["image"].strip() else None,
            "summaries": {prop_id(k): str(s) for k, s in sums.items() if isinstance(s, str)},
        })
    if not cfg["views"]:
        cfg["views"].append({"type": "table", "name": "Таблица", "filters": None, "order": ["file.name"], "sort": [],
                             "group": None, "limit": MAX_SHOWN, "image": None, "summaries": {}})
    return cfg


# ---------------------------------------------------------------------------------------------------------------------
# Расчёт вида и HTML
# ---------------------------------------------------------------------------------------------------------------------
FILE_LABELS = {"name": "Название", "basename": "Название", "path": "Путь", "folder": "Раздел", "ext": "Тип",
               "size": "Размер", "ctime": "Создана", "mtime": "Изменена", "tags": "Метки", "links": "Ссылки",
               "properties": "Свойства"}
SUMMARY_LABELS = {"average": "Среднее", "avg": "Среднее", "sum": "Сумма", "min": "Наименьшее", "max": "Наибольшее",
                  "median": "Медиана", "range": "Разброс", "empty": "Пусто", "filled": "Заполнено", "unique": "Разных",
                  "earliest": "Раньше всех", "latest": "Позже всех", "checked": "Отмечено", "unchecked": "Не отмечено",
                  "count": "Всего", "stddev": "Отклонение"}


def label_of(cfg, pid):
    if pid in cfg["labels"]:
        return cfg["labels"][pid]
    kind, _, name = pid.partition(".")
    if kind == "file":
        return FILE_LABELS.get(name, name)
    return A.PROP_LABELS.get(name.strip().lower(), name)


def value_of(pid, ctx):
    kind, _, name = pid.partition(".")
    if kind == "file":
        return ctx.item.file(name)
    if kind == "formula":
        return ctx.formula(name)
    return ctx.item.prop(name)


def order_cmp(a, b):
    """Порядок строк: пустые в конце, затем числа, даты, текст."""
    if empty(a) or empty(b):
        return (empty(a) > empty(b)) - (empty(a) < empty(b))
    c = cmp(a, b)
    if c is not None:
        return c
    rank = lambda v: 0 if is_num(v) else 1 if isinstance(v, dt.datetime) else 3 if isinstance(v, bool) else 2  # noqa: E731
    return (rank(a) > rank(b)) - (rank(a) < rank(b))


class Run:
    """Одна база на странице: статьи зрителя, формулы, this, предел шагов."""

    def __init__(self, cfg, items, this_title, admin, known):
        self.cfg, self.items, self.admin, self.known = cfg, items, admin, known
        self.formulas = cfg["formulas"]
        self.by_key = {A.key_of(i.title): i for i in items}
        self.this = self.by_key.get(A.key_of(this_title)) if this_title else None
        self.steps = self.room = max(0, min(MAX_STEPS, page_steps()))      # что осталось странице после баз, показанных выше
        self._base_ok = {}

    def rows(self):
        """[(статья, ctx)] после общих фильтров базы — один раз на все виды."""
        if not hasattr(self, "_rows"):
            out = []
            for item in self.items:
                ctx = Ctx(self, item)
                if check_filter(self.cfg["filters"], ctx):
                    out.append(ctx)
            self._rows = out
        return self._rows

    def view(self, v):
        rows = [c for c in self.rows() if check_filter(v["filters"], c)]
        sorts = v["sort"] or [("file.name", False)]

        def key_cmp(x, y):
            for pid, desc in sorts:
                c = order_cmp(value_of(pid, x), value_of(pid, y))
                if c:
                    return -c if desc and not (empty(value_of(pid, x)) or empty(value_of(pid, y))) else c
            return 0
        rows.sort(key=functools.cmp_to_key(key_cmp))
        total = len(rows)
        rows = rows[:v["limit"]]
        groups = None
        if v["group"]:
            pid, desc = v["group"]
            buckets = {}
            for c in rows:
                val = value_of(pid, c)
                k = text(val).casefold()
                buckets.setdefault(k, [val, []])[1].append(c)
            groups = sorted(buckets.values(), key=functools.cmp_to_key(lambda p, q: order_cmp(p[0], q[0])))
            if desc:
                groups = [gr for gr in groups if not empty(gr[0])][::-1] + [gr for gr in groups if empty(gr[0])]
        return rows, groups, total

    # --- ячейки
    def cell(self, pid, val, ctx):
        if pid in ("file.name", "file.basename"):
            return self.title_link(ctx.item)
        if pid in ("file.tags", "note.tags", "note.tag"):
            return A.prop_value_html(val if isinstance(val, list) else text(val), self.known, self.admin, True)
        return self.value_html(val)

    def title_link(self, item):
        cls = "wikilink secret" if item.row["is_secret"] else "wikilink"
        return f'<a class="{cls}" href="{url_for("article", title=item.title)}">{escape(item.title)}</a>'

    def value_html(self, v, depth=0):
        if isinstance(v, Link):
            return A.wikilink_html(v.target, v.label, self.known, self.admin)
        if isinstance(v, FileRef):
            return self.title_link(v.item) if v.item else '<span class="prop-empty">—</span>'
        if isinstance(v, Ref):
            return '<span class="prop-empty">—</span>'
        if isinstance(v, dt.datetime):
            return str(escape(A.prop_date(v.date() if (v.hour, v.minute, v.second) == (0, 0, 0) else v)))
        if isinstance(v, list) and depth < 3:
            if not v:
                return '<span class="prop-empty">—</span>'
            return '<span class="prop-list">' + "".join(f'<span class="prop-item">{self.value_html(i, depth + 1)}</span>'
                                                        for i in v[:200]) + "</span>"
        if isinstance(v, float) and not math.isfinite(v):
            return '<span class="prop-empty">—</span>'
        if isinstance(v, (FormulaRef, list)):
            return str(escape(text(v)))
        return A.prop_value_html(v, self.known, self.admin)

    def summary(self, kind, vals):
        k = kind.strip().lower()
        nums = [x for x in vals if is_num(x)]
        dates = [x for x in vals if isinstance(x, dt.datetime)]
        r = None
        if k in ("sum",):
            r = sum(nums) if nums else None
        elif k in ("average", "avg", "mean"):
            r = sum(nums) / len(nums) if nums else None
        elif k == "min":
            r = min(nums) if nums else min(dates) if dates else None
        elif k == "max":
            r = max(nums) if nums else max(dates) if dates else None
        elif k == "median" and nums:
            s = sorted(nums)
            r = s[len(s) // 2] if len(s) % 2 else (s[len(s) // 2 - 1] + s[len(s) // 2]) / 2
        elif k == "range" and nums:
            r = max(nums) - min(nums)
        elif k == "stddev" and len(nums) > 1:
            m = sum(nums) / len(nums)
            r = math.sqrt(sum((x - m) ** 2 for x in nums) / len(nums))
        elif k == "empty":
            r = sum(1 for x in vals if empty(x))
        elif k == "filled":
            r = sum(1 for x in vals if not empty(x))
        elif k == "count":
            r = len(vals)
        elif k == "unique":
            r = len({text(x).casefold() for x in vals if not empty(x)})
        elif k == "earliest":
            r = min(dates) if dates else None
        elif k == "latest":
            r = max(dates) if dates else None
        elif k == "checked":
            r = sum(1 for x in vals if x is True)
        elif k == "unchecked":
            r = sum(1 for x in vals if x is False)
        else:
            return None
        if isinstance(r, float):
            r = round(r, 2)
        return SUMMARY_LABELS.get(k, kind), r

    # --- виды
    def table(self, v, rows, groups):
        cols = v["order"]
        head = "".join(f"<th scope=\"col\">{escape(label_of(self.cfg, p))}</th>" for p in cols)
        body = []

        def row_html(c):
            return "<tr>" + "".join(f"<td>{self.cell(p, value_of(p, c), c)}</td>" for p in cols) + "</tr>"
        for val, items in (groups or [(None, rows)]):
            if groups is not None:
                body.append(f'<tr class="bs-group"><th colspan="{len(cols)}" scope="rowgroup">'
                            f'{self.value_html(val) if not empty(val) else "Без значения"}'
                            f' <span class="muted">{len(items)}</span></th></tr>')
            body += [row_html(c) for c in items]
        foot = ""
        if v["summaries"]:
            cells = []
            for p in cols:
                got = self.summary(v["summaries"][p], [value_of(p, c) for c in rows]) if p in v["summaries"] else None
                cells.append(f'<td><span class="bs-sum-label">{escape(got[0])}</span> {self.value_html(got[1])}</td>'
                             if got else "<td></td>")
            foot = "<tfoot><tr>" + "".join(cells) + "</tr></tfoot>"
        return (f'<div class="bs-wrap"><table class="bs-table"><thead><tr>{head}</tr></thead>'
                f'<tbody>{"".join(body)}</tbody>{foot}</table></div>')

    def image_url(self, val):
        if isinstance(val, list):
            val = val[0] if val else None
        name = val.target if isinstance(val, Link) else text(val).strip() if isinstance(val, str) else ""
        if not name:
            return None
        if re.match(r"(?i)^https?://[^\s<>\"]+$", name):
            return name if A.safe_image(name) else None        # полный адрес нашего же сайта — только файл (turntables/md_images.py)
        if name.startswith("/uploads/"):
            name = name[len("/uploads/"):]
        name = name.split("/")[-1].split("#")[0]
        ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
        if ext not in A.ALLOWED_IMAGE_EXT:
            return None
        safe = secure_filename(name)
        if safe and os.path.isfile(os.path.join(A.UPLOAD_DIR, safe)):
            return url_for("uploaded", name=safe)
        found = uploads_index().get(f"{(secure_filename(name.rsplit('.', 1)[0]) or 'file')[:40]}.{ext}".casefold())
        return url_for("uploaded", name=found) if found else None

    def cards(self, v, rows, groups):
        props = [p for p in v["order"] if p not in ("file.name", "file.basename")]
        out = []
        for val, items in (groups or [(None, rows)]):
            if groups is not None:
                out.append(f'<p class="bs-group-title" role="heading" aria-level="4">'   # не h3: не в оглавление статьи
                           f'{self.value_html(val) if not empty(val) else "Без значения"} <span class="muted">{len(items)}</span></p>')
            cards = []
            for c in items:
                img = self.image_url(value_of(v["image"], c)) if v["image"] else None
                url = url_for("article", title=c.item.title)
                dl = "".join(f"<div><dt>{escape(label_of(self.cfg, p))}</dt><dd>{self.cell(p, value_of(p, c), c)}</dd></div>"
                             for p in props if not empty(value_of(p, c)))
                cards.append('<article class="bs-card">'
                             + (f'<a class="bs-card-img" href="{url}" tabindex="-1" aria-hidden="true">'
                                f'<img src="{escape(img)}" alt="" loading="lazy"></a>' if img else "")
                             + f'<h4 class="bs-card-title">{self.title_link(c.item)}</h4>'
                             + (f'<dl class="bs-card-props">{dl}</dl>' if dl else "") + "</article>")
            out.append(f'<div class="bs-cards">{"".join(cards)}</div>')
        return "".join(out)

    def listing(self, v, rows, groups):
        props = [p for p in v["order"] if p not in ("file.name", "file.basename")]
        out = []
        for val, items in (groups or [(None, rows)]):
            if groups is not None:
                out.append(f'<p class="bs-group-title" role="heading" aria-level="4">'   # не h3: не в оглавление статьи
                           f'{self.value_html(val) if not empty(val) else "Без значения"} <span class="muted">{len(items)}</span></p>')
            lis = []
            for c in items:
                extra = [self.cell(p, value_of(p, c), c) for p in props if not empty(value_of(p, c))]
                lis.append(f"<li>{self.title_link(c.item)}"
                           + (f'<span class="bs-list-props"> · {" · ".join(extra)}</span>' if extra else "") + "</li>")
            out.append(f'<ul class="bs-list">{"".join(lis)}</ul>')
        return "".join(out)

    def view_html(self, v):
        try:
            rows, groups, total = self.view(v)
            if not rows:
                return '<p class="muted bs-none">Под условия этого вида не подошла ни одна статья.</p>', 0
            note = ""
            if v["type"] not in ("table", "cards", "list"):
                note = f'<p class="muted small">Вид «{escape(v["type"])}» на сайте показан таблицей.</p>'
            html = (self.cards if v["type"] == "cards" else self.listing if v["type"] == "list" else self.table)(v, rows, groups)
            more = (f'<p class="muted small">Показано {len(rows)} из {total}.</p>' if total > len(rows) else "")
            return note + html + more, total
        except Budget:
            if self.room < MAX_STEPS:                  # самой базе шагов хватило бы: их потратили базы выше на этой странице
                return f'<p class="flash flash-error">{PAGE_BUSY}</p>', 0
            return '<p class="flash flash-error">База считается слишком долго: упростите фильтры или формулы.</p>', 0
        except RecursionError:
            return '<p class="flash flash-error">Слишком глубокие формулы.</p>', 0


def uploads_index():
    """Картинки импорта «obs-хэш-имя.png» по имени «имя.png» — для обложек карточек из свойств."""
    idx = g.get("_bases_uploads")
    if idx is None:
        idx = {}
        try:
            for f in os.listdir(A.UPLOAD_DIR):
                m = re.match(r"obs-[0-9a-f]{10}-(.+)$", f)
                if m:
                    idx.setdefault(m.group(1).casefold(), f)
        except OSError:
            pass
        g._bases_uploads = idx
    return idx


def items_for(admin):
    """Статьи, которые видит зритель (на запрос — один раз)."""
    cache = g.get("_bases_items")
    if cache is None:
        cache = g._bases_items = {}
    if admin not in cache:
        rows = A.get_db().execute("SELECT id, title, category, content, kind, is_secret, created_at, updated_at FROM articles"
                                  + ("" if admin else " WHERE is_secret = 0") + " ORDER BY title COLLATE NOCASE").fetchall()
        cache[admin] = [Item(r, admin) for r in rows]
    return cache[admin]


def views_html(content, admin, this_title=None, only=None, inline=False, active=None):
    """HTML базы: вкладки видов (или один вид only) — Markup; ошибка — плашка."""
    known = A.visible_articles_by_key()
    try:
        cfg = parse(content)
    except BaseError as e:
        return Markup(f'<p class="flash flash-error bs-error">{A.icon("u-warning")} База не прочитана: {escape(str(e))}.</p>')
    views = cfg["views"]
    if only is not None:
        pick = [v for v in views if v["name"].casefold() == only.casefold()]
        views = pick or views[:1]
    if page_steps() <= 0:
        return Markup(f'<p class="flash flash-error bs-error">{A.icon("u-warning")} {PAGE_BUSY}</p>')
    run = Run(cfg, items_for(admin), this_title, admin, known)
    parts = [run.view_html(v) for v in views]
    page_steps(run.room - max(run.steps, 0))
    if len(views) == 1:
        html, n = parts[0]
        return Markup(f'<div class="bs-view" data-count="{n}">{html}</div>')
    act = next((i for i, v in enumerate(views) if active and v["name"].casefold() == active.casefold()), 0)
    tabs = "".join(
        f'<button type="button" role="tab" class="xs-tab" aria-selected="{"true" if i == act else "false"}"'
        f' tabindex="{0 if i == act else -1}" data-sheet="{escape(v["name"])}">{escape(v["name"])}'
        f' <span class="muted">{parts[i][1]}</span></button>' for i, v in enumerate(views))
    secs = "".join(f'<section class="xs-sheet bs-view" role="tabpanel"{" hidden" if i != act else ""}>{h}</section>'
                   for i, (h, _) in enumerate(parts))
    return Markup(f'<div class="xs-book bs-book" data-xs-book{"=inline" if inline else ""}>'
                  f'<div class="xs-tabs" role="tablist" aria-label="Виды базы">{tabs}</div>'
                  f'<div class="xs-find" hidden><label class="xs-find-field">{A.icon("u-search")}'
                  f'<span class="sr-only">Найти в базе</span><input type="search" placeholder="Найти строки…" data-xs-find'
                  f' autocomplete="off"></label><span class="muted small" data-xs-found aria-live="polite"></span></div>'
                  f'{secs}</div>')


# ---------------------------------------------------------------------------------------------------------------------
# Вставки в статьи (render_content)
# ---------------------------------------------------------------------------------------------------------------------
BLOCK_RE = re.compile(r"^(`{3,}|~{3,})[ \t]*base[ \t]*\r?\n(.*?)^[ \t]*\1[ \t]*$", re.S | re.M | re.I)


def base_title(name, known):
    """Название базы по ссылке «Имя.base»: при совпадении с заметкой база называется «Имя (база)»."""
    name = " ".join(name.split())
    alt = name[:120 - len(SUFFIX)] + SUFFIX
    return alt if A.key_of(alt) in known else name


def embed_target(target, known, admin):
    """База, которую раскрыла бы вставка ![[Имя.base]], или None: такой базы нет либо она скрыта от зрителя."""
    row = known.get(A.key_of(base_title(target[:-5], known)))
    return row if row and row["kind"] == KIND and (admin or not row["is_secret"]) else None


def embed_html(target, view, known, admin):
    """![[Книги.base]] и ![[Книги.base#Вид]]: база в статье; скрытая от игрока — как недоступная ссылка."""
    title = base_title(target[:-5], known)
    row = known.get(A.key_of(title))
    if not row or row["kind"] != KIND or (row["is_secret"] and not admin):
        return f"<p>{A.wikilink_html(target, None, known, admin)}</p>"
    art = A.get_db().execute("SELECT title, content FROM articles WHERE title_key = ?", (A.key_of(title),)).fetchone()
    body = views_html(art["content"], admin, g.get("base_this"), only=view or None, inline=True)
    return (f'<figure class="bs-embed">{body}<figcaption>{A.icon("u-grid")} '
            f'<a href="{url_for("article", title=art["title"])}">{escape(art["title"])}</a>'
            f'{" · " + escape(view) if view else ""}</figcaption></figure>')


def block_html(src, admin):
    """```base … ``` прямо в статье."""
    return f'<div class="bs-embed">{views_html(src, admin, g.get("base_this"), inline=True)}</div>'


# ---------------------------------------------------------------------------------------------------------------------
# Те же вопросы, что app.py задаёт доске и таблице (app.special)
# ---------------------------------------------------------------------------------------------------------------------
def summary_of(content):
    try:
        n = len(parse(content)["views"])
    except BaseError:
        return "База: ошибка в тексте"
    return f"База: {n} {'вид' if n % 10 == 1 and n % 100 != 11 else 'вида' if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14 else 'видов'}"


def links_of(content):
    return content or ""


def search_of(content, admin):
    return content or ""


def secrets_of(content):
    return False


def rename_in(content, old_title, new_title, repl):
    """Переименование статьи: [[Старое]] и link("Старое") в тексте базы."""
    content = A.WIKILINK_RE.sub(repl, content or "")
    old = re.escape(old_title)
    return re.sub(r'(link\(\s*)(["\'])' + old + r'(?:\.md)?\2', lambda m: m.group(1) + m.group(2) + new_title + m.group(2),
                  content, flags=re.I)


def check_title(title, aid=None):
    if not title:
        return "Укажите название базы."
    if len(title) > 120 or any(c in title for c in "[]|#/\\"):
        return "Название до 120 символов и без символов [ ] | # / \\"
    clash = A.get_db().execute("SELECT id FROM articles WHERE title_key = ?", (A.key_of(title),)).fetchone()
    if clash and clash["id"] != aid:
        return "Статья с таким названием уже есть."
    return None


def file_title(path):
    name = path.replace("\\", "/").split("/")[-1]
    return " ".join(A.TITLE_BAD_RE.sub(" ", name[:-5]).split())[:120] if name.lower().endswith(".base") else ""


def import_bases(files, report, overwrite):
    """Файлы .base из хранилища Obsidian (вызывается из app.import_vault после заметок)."""
    db, uid, ts = A.get_db(), A.current_user()["id"], A.now()
    seen = set()
    for p, b in files:
        title = file_title(p)
        if not title:
            continue
        try:
            content = b.decode("utf-8-sig").replace("\r\n", "\n")
        except UnicodeDecodeError:
            report["errors"].append(f"{p}: не UTF-8")
            continue
        if len(content) > MAX_FILE:
            report["errors"].append(f"{p}: база больше {MAX_FILE // 1024} КБ")
            continue
        row = A.vault_article(db, p, title)
        if row is not None and row["kind"] != KIND:           # «Книги.md» и «Книги.base»
            title = title[:120 - len(SUFFIX)] + SUFFIX
            row = db.execute("SELECT * FROM articles WHERE title_key = ?", (A.key_of(title),)).fetchone()
            if row is not None and row["kind"] != KIND:
                report["errors"].append(f"{p}: название «{title}» уже занято статьёй")
                continue
        if A.key_of(title) in seen:
            report["errors"].append(f"{p}: база «{title}» уже взята из другого файла с тем же именем")
            continue
        seen.add(A.key_of(title))
        category = A.vault_category(p.replace("\\", "/").split("/")[:-1])
        if row is None:
            aid = db.execute("INSERT INTO articles (title, title_key, category, content, is_secret, created_by, created_at,"
                             " updated_by, updated_at, kind, source) VALUES (?, ?, ?, ?, 1, ?, ?, ?, ?, ?, ?)",
                             (title, A.key_of(title), category, content, uid, ts, uid, ts, KIND, p)).lastrowid
            A.add_revision(db, aid, title, category, content, 1, "Импорт базы (скрыта)")
            A.save_links(db, aid, content)
            report["created"].append(title)
            report["bases"] += 1
        elif row["content"] == content:
            report["same"] += 1
        elif overwrite:
            cat = row["category"] or category
            db.execute("UPDATE articles SET content = ?, category = ?, updated_by = ?, updated_at = ?, source = ? WHERE id = ?",
                       (content, cat, uid, ts, p, row["id"]))
            A.add_revision(db, row["id"], row["title"], cat, content, row["is_secret"], "Импорт базы (обновление)")
            A.save_links(db, row["id"], content)
            report["updated"].append(row["title"])
            report["bases"] += 1
        else:
            report["skipped"].append(row["title"])


# ---------------------------------------------------------------------------------------------------------------------
# Страницы
# ---------------------------------------------------------------------------------------------------------------------
def page(art):
    as_player = A.is_admin() and request.args.get("as") == "player"
    g.as_player = as_player
    admin = A.is_admin() and not as_player
    backlinks = A.get_db().execute(
        "SELECT a.title, a.is_secret FROM links l JOIN articles a ON a.id = l.from_id"
        " WHERE l.to_key = ?" + A.visible_filter() + " ORDER BY a.title", (art["title_key"],)).fetchall()
    html = views_html(art["content"], admin, art["title"], active=request.args.get("sheet"))
    return render_template("wiki_base.html", art=art, html=html, as_player=as_player, backlinks=backlinks)


def revision_page(rev):
    return render_template("revision.html", rev=rev, what="базы",
                           html=Markup(f'<pre><code class="language-yaml">{escape(rev["content"])}</code></pre>'))


def tv_ctx(art):
    """База на телевизоре — глазами игроков (g.tv_view уже стоит: is_admin() — False)."""
    return {"title": art["title"], "category": art["category"], "html": views_html(art["content"], False, art["title"])}


def categories():
    return sorted({r["category"] for r in A.all_categories()} | set(A.DEFAULT_CATEGORIES))


def install(a):
    global A
    A = a
    app = a.app

    def form_from(req, row=None):
        return {"title": " ".join(req.form.get("title", row["title"] if row else "").split()),
                "category": " ".join(req.form.get("category", row["category"] if row else "").split())[:120],
                "is_secret": 1 if req.form.get("is_secret") else 0,
                "content": req.form.get("content", "").replace("\r\n", "\n")}

    def check(form):
        if len(form["content"]) > MAX_FILE:
            return f"База больше {MAX_FILE // 1024} КБ."
        try:
            parse(form["content"])
        except BaseError as e:
            return f"База не прочитана: {e}."
        return None

    @app.route("/base/new", methods=["GET", "POST"])
    @a.admin_required
    def base_new():
        """Новая база: из файла .base или по образцу."""
        form = {"title": request.args.get("title", ""), "category": request.args.get("category", ""), "is_secret": 1,
                "content": STARTER}
        if request.method == "POST":
            form = form_from(request)
            up = request.files.get("file")
            if up and up.filename:
                raw = up.read(MAX_FILE + 1)
                try:
                    form["content"] = raw.decode("utf-8-sig").replace("\r\n", "\n") if len(raw) <= MAX_FILE else ""
                except UnicodeDecodeError:
                    form["content"] = ""
                if not form["content"]:
                    flash("Файл базы не прочитан: нужен текстовый файл .base до 256 КБ.", "error")
                    return render_template("wiki_base_edit.html", form=form, art=None, categories=categories())
                if not form["title"]:
                    form["title"] = file_title(up.filename) or "База"
            error = check_title(form["title"]) or check(form)
            if error:
                flash(error, "error")
                return render_template("wiki_base_edit.html", form=form, art=None, categories=categories())
            db, ts, uid = a.get_db(), a.now(), a.current_user()["id"]
            aid = db.execute("INSERT INTO articles (title, title_key, category, content, is_secret, created_by, created_at,"
                             " updated_by, updated_at, kind) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                             (form["title"], a.key_of(form["title"]), form["category"], form["content"], form["is_secret"],
                              uid, ts, uid, ts, KIND)).lastrowid
            a.add_revision(db, aid, form["title"], form["category"], form["content"], form["is_secret"], "Создание базы")
            a.save_links(db, aid, form["content"])
            db.commit()
            return redirect(url_for("article", title=form["title"]))
        return render_template("wiki_base_edit.html", form=form, art=None, categories=categories())

    @app.route("/base/edit/<path:title>", methods=["GET", "POST"])
    @a.admin_required
    def base_edit(title):
        art = a.get_article(title)
        if art is None:
            return redirect(url_for("base_new", title=title))
        if art["kind"] != KIND:
            return redirect(url_for("edit", title=art["title"]))
        if art["title"] != title:
            return redirect(url_for("base_edit", title=art["title"]))
        form = {"title": art["title"], "category": art["category"], "is_secret": art["is_secret"], "content": art["content"]}
        if request.method == "POST":
            form = form_from(request, art)
            error = check_title(form["title"], art["id"]) or check(form)
            if not error and request.form.get("base") and request.form.get("base") != art["updated_at"] \
                    and not request.form.get("force"):
                error = "Базу уже сохранили в другом окне. Скопируйте свой текст, обновите страницу и внесите правку снова."
            if error:
                flash(error, "error")
                return render_template("wiki_base_edit.html", form=form, art=art, categories=categories())
            new = (form["content"], form["title"], form["category"], form["is_secret"])
            if new != (art["content"], art["title"], art["category"], art["is_secret"]):
                db, uid = a.get_db(), a.current_user()["id"]
                db.execute("UPDATE articles SET title = ?, title_key = ?, category = ?, content = ?, is_secret = ?,"
                           " updated_by = ?, updated_at = ? WHERE id = ?",
                           (form["title"], a.key_of(form["title"]), form["category"], form["content"], form["is_secret"],
                            uid, a.now(), art["id"]))
                a.add_revision(db, art["id"], form["title"], form["category"], form["content"], form["is_secret"],
                               " ".join(request.form.get("comment", "").split())[:240] or "Правка базы")
                a.save_links(db, art["id"], form["content"])
                if a.key_of(art["title"]) != a.key_of(form["title"]):
                    a.rename_links(db, art["title"], form["title"])
                db.commit()
                flash("База сохранена.", "ok")
            return redirect(url_for("article", title=form["title"]))
        return render_template("wiki_base_edit.html", form=form, art=art, categories=categories())

    @app.get("/base/<int:aid>/file")
    @a.admin_required
    def base_file(aid):
        """Скачать базу файлом .base — открыть в Obsidian."""
        row = a.get_db().execute("SELECT * FROM articles WHERE id = ?", (aid,)).fetchone()
        if row is None or row["kind"] != KIND:
            abort(404)
        return send_file(io.BytesIO((row["content"] or "").encode("utf-8")), mimetype="text/yaml", as_attachment=True,
                         download_name=row["title"] + ".base")
