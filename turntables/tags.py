"""Метки статей вики, как в Obsidian: «#метка» в тексте и «tags:» в шапке ---.

Метка-кнопка ведёт на список статей с этой меткой (/articles?tag=…), вложенные метки «нпс/маги» входят
в «нпс». Облако меток — на главной вики и на странице /tags; «#метка» в поиске открывает тот же список.
Игрок видит метки только открытых статей, без тайных кусков текста и тайных свойств — как в базах."""
import re
import threading

from flask import render_template, url_for

from turntables import bases

A = None

TAG_RE = bases.TAG_RE
# «#метка» в разметке статьи. Перед ней не буква, не «#», не «/», не «&», не «[» и не «\» (\#метка — просто текст);
# \x07 — пометка от _ObsidianPre: «#метка» в начале строки, которую Python-Markdown иначе счёл бы заголовком
INLINE_RE = "\x07?" + TAG_RE.pattern.replace(r"(?<![\w#/&\[])", r"(?<![\w#/&\[\\])", 1)
assert INLINE_RE != "\x07?" + TAG_RE.pattern
MARK = "\x07"

_CACHE = {}
_LOCK = threading.Lock()


def clean(tag):
    """«#Нпс/маги/» → «Нпс/маги»; пусто — не метка."""
    t = str(tag or "").strip().lstrip("#").strip("/")
    return t if t and TAG_RE.fullmatch("#" + t) else ""


def key(tag):
    return clean(tag).casefold()


def under(tag_key, wanted_key):
    """Метка «нпс/маги» лежит и под «нпс»."""
    return tag_key == wanted_key or tag_key.startswith(wanted_key + "/")


def url(tag):
    return url_for("article_list", tag=clean(tag))


def index(admin):
    """{"by": {название статьи: [ключи меток]}, "names": {ключ: как пишется}, "count": {ключ: статей}}.
    Пересчитывается, только когда статьи менялись (число, последняя правка, последний номер)."""
    db = A.get_db()
    where = "" if admin else " WHERE is_secret = 0"
    stamp = tuple(db.execute(f"SELECT COUNT(*), MAX(updated_at), MAX(id), SUM(is_secret) FROM articles{where}").fetchone())
    with _LOCK:
        hit = _CACHE.get(admin)
        if hit and hit[0] == stamp:
            return hit[1]
    rows = db.execute("SELECT id, title, category, content, kind, is_secret, created_at, updated_at FROM articles"
                      + where).fetchall()
    by, names, count = {}, {}, {}
    for r in rows:
        if r["kind"]:
            continue
        keys = []
        for t in bases.Item(r, admin).tags:
            t = clean(t)
            k = t.casefold()
            if not t or k in keys:
                continue
            keys.append(k)
            names.setdefault(k, t)
            count[k] = count.get(k, 0) + 1
        if keys:
            by[r["title"]] = keys
    data = {"by": by, "names": names, "count": count}
    with _LOCK:
        _CACHE[admin] = (stamp, data)
    return data


def display(tag, admin):
    """Как метку пишут в статьях: «НПС/маги» из адреса → «нпс/маги»; у предков — по их же написанию."""
    k, names = key(tag), index(admin)["names"]
    if k in names:
        return names[k]
    found = next((n for kk, n in names.items() if kk.startswith(k + "/")), None)
    return found[:len(k)] if found else clean(tag)


def titles_with(tag, admin):
    """Названия статей с меткой (и с её вложенными метками)."""
    k = key(tag)
    return {title for title, keys in index(admin)["by"].items() if any(under(t, k) for t in keys)} if k else set()


def children(tag, admin):
    """Вложенные метки на ступень ниже: «нпс» → нпс/маги, нпс/торговцы — со своим числом статей."""
    k, data = key(tag), index(admin)
    out = {}
    for t, n in data["count"].items():
        if t.startswith(k + "/"):
            head = t[:len(k) + 1 + len(t[len(k) + 1:].split("/", 1)[0])]
            out.setdefault(head, set()).update(ti for ti, keys in data["by"].items() if any(under(x, head) for x in keys))
    return sorted(({"tag": data["names"].get(h, h), "n": len(s)} for h, s in out.items()), key=lambda c: c["tag"].casefold())


def cloud(admin, limit=None):
    """Метки со статьями: [{"tag", "n"}] — по алфавиту; с limit — самые частые."""
    data = index(admin)
    items = sorted(data["count"].items(), key=lambda kv: (-kv[1], kv[0]))
    if limit:
        items = items[:limit]
    return sorted(({"tag": data["names"][k], "n": n} for k, n in items), key=lambda c: c["tag"].casefold())


def find(query, admin, limit=6):
    """Подсказки к «#нп…» в поиске."""
    q = key(query) if query.strip().lstrip("#") else ""
    data = index(admin)
    hits = [(0 if k.startswith(q) else 1, k) for k in data["count"] if q and q in k]
    return [{"tag": data["names"][k], "n": data["count"][k]} for _, k in sorted(hits)[:limit]]


def install(a):
    global A
    A = a

    @a.app.route("/tags")
    @a.login_required
    def tags_page():
        admin = a.is_admin() and not a.g.get("as_player")
        return render_template("tags.html", tags=cloud(admin))

    @a.app.template_global()
    def tag_url(tag):
        return url(tag)

    @a.app.template_global()
    def tag_cloud(limit=None):
        return cloud(a.is_admin() and not a.g.get("as_player"), limit)

    return tags_page


def query_tag(q):
    """«#нпс» или «tag:нпс» в строке поиска → «нпс», иначе None."""
    m = re.fullmatch(r"\s*(?:#|tag:\s*#?)(\S+)\s*", q or "", re.I)
    return (clean(m.group(1)) or None) if m else None

