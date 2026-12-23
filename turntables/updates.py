"""Обновления сайта: страница /updates, полный патчноут /updates/<версия> и окно «Что нового» после обновления.

Что было в каждой версии — turntables/updates.json (новые сверху; пункты согласуются перед каждым выпуском).
У версии три уровня подробности:
  1) "items" — очень короткие пункты, по одному на тему;
  2) "more" у пункта — по пунктам, что и где сделано (раскрывается нажатием на пункт);
  3) "page" — полный патчноут отдельной страницей: разделы с текстом, картинками, роликами без звука и «было / стало».
Номер версии — целый (16) или с точкой для небольшого обновления (16.1); порядок: 16, 16.1, 16.2, … 16.10, 17.
Номер стоящей версии — файл VERSION рядом с app.py (его кладёт в архив tools/build_release.py); без него
(сайт запущен из папки с кодом) версией считается самая новая из списка.

Окно показывается только тем, у кого сайт обновлялся: при запуске сайт записывает в data/updates_state.json,
с какой версии он обновился («from»). Свежая установка («from» = своя версия) окна не показывает. Какую версию
человек уже видел, браузер помнит сам (localStorage, static/updates.js).
"""
import datetime
import json
import os
import re
import sqlite3

from markupsafe import Markup, escape

from .site_update import parse_version

MONTHS = ("января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября", "октября", "ноября", "декабря")
PRE_WINDOW = (9, 0)     # последняя версия без окна: базу, заведённую до неё, считаем обновлённой с 9


def _num(v):
    """Номер версии для сравнения: «16» → (16, 0), «16.1» → (16, 1); не номер и старые выпуски-даты — (), меньше любого."""
    n = parse_version(v)
    return n if n and n[0] < 2000 else ()


def _text(n):
    """Обратно в надпись: (16, 0) → «16», (16, 1) → «16.1», () → пустая строка."""
    return ".".join(str(p) for p in (n[:1] if n[1:] == (0,) else n))


def _date_text(iso):
    try:
        d = datetime.date.fromisoformat(iso)
    except (TypeError, ValueError):
        return ""
    return f"{d.day} {MONTHS[d.month - 1]} {d.year}"


def item(it):
    """Пункт «Что нового»: строка или {"text": …, "more": [что и где сделано], "about": пояснение, "media": [картинки]}.
    "more" — второй уровень: по пунктам, что и где сделано; раскрывается нажатием на пункт (и вложенным списком на GitHub);
    "about" — пояснение абзацами (так писались пункты версии 14): ссылки [надпись](/адрес) — «~» в адресе заменяется
    кампанией человека (/campaign/~/generators);
    "media" — картинки и ролики из static/updates/: {"src": "14/x.webp", "w", "h", "alt", "caption", "poster"}.
    "soon" — пометка «готовится» у пункта, который ещё доделывается (в черновике патчноута до выпуска).
    Всегда отдаёт {"text", "more", "about", "media", "soon"}."""
    if isinstance(it, dict):
        return {"text": str(it.get("text") or ""), "more": [str(m) for m in it.get("more") or [] if m],
                "about": str(it.get("about") or "").strip(),
                "media": [m for m in (_media(x) for x in it.get("media") or []) if m], "soon": str(it.get("soon") or "")}
    return {"text": str(it), "more": [], "about": "", "media": [], "soon": ""}


SAFE_SRC = re.compile(r"^(?!.*\.\.)[\w-][\w.-]*(?:/[\w.-]+)+$")
LINK = re.compile(r"\[([^\]\n]+)\]\((/[\w\-./~?=&;%#]*)\)")
BOLD = re.compile(r"\*\*([^*\n]+)\*\*")
SAFE_ID = re.compile(r"^[a-z0-9][a-z0-9-]{0,40}$")
OWN_PAGE = re.compile(r"^updates_\d+(?:_\d+)?\.html$")


def _src(v):
    v = str(v or "")
    return v if SAFE_SRC.match(v) else ""


def _size(m):
    try:
        return int(m.get("w") or 0), int(m.get("h") or 0)
    except (TypeError, ValueError):
        return 0, 0


def _max(m):
    """Наибольшая ширина на странице в CSS-пикселях; 0 — не задана."""
    try:
        return max(0, min(int(m.get("max") or 0), 2000))
    except (TypeError, ValueError):
        return 0


def _start(c):
    """Где стоит черта слайдера сначала, в процентах; посередине, если не сказано иное."""
    try:
        return max(5, min(int(c.get("start") or 50), 95))
    except (TypeError, ValueError):
        return 50


def _media(m):
    """Картинка или ролик: только файлы из static/updates/, размеры — числами (место под картинку держится заранее);
    max — наибольшая ширина на странице в CSS-пикселях (мелкий ролик не растягивается), phone — снимок телефона."""
    if not isinstance(m, dict) or not _src(m.get("src")):
        return None
    src = str(m["src"])
    w, h = _size(m)
    return {"src": src, "video": src.lower().endswith((".webm", ".mp4")), "w": w, "h": h,
            "alt": str(m.get("alt") or ""), "caption": str(m.get("caption") or ""), "poster": _src(m.get("poster")),
            "phone": bool(m.get("phone")), "max": _max(m)}


def _block(b):
    """Кусок раздела полного патчноута:
    {"text": абзацы со ссылками} · {"list": [строки]} · {"note": короткая плашка «где искать»} ·
    {"media": картинка или ролик} · {"row": [картинки и ролики рядом — например, экраны телефона]} ·
    {"compare": {"before": src, "after": src, "w", "h", "alt", "caption", "labels": ["Было", "Стало"], "phone": bool}} — слайдер «было / стало»
    (phone — снимок телефона: слайдер узкий, по центру; "max" — наибольшая ширина, "start" — где черта сначала, в процентах)."""
    if not isinstance(b, dict):
        return None
    if b.get("text"):
        return {"type": "text", "text": str(b["text"])}
    if b.get("list"):
        rows = [str(x) for x in b["list"] if x]
        return {"type": "list", "items": rows} if rows else None
    if b.get("note"):
        return {"type": "note", "text": str(b["note"])}
    if isinstance(b.get("media"), dict):
        m = _media(b["media"])
        return {"type": "media", "m": m} if m else None
    if isinstance(b.get("row"), list):
        ms = [m for m in (_media(x) for x in b["row"]) if m]
        return {"type": "row", "items": ms, "caption": str(b.get("caption") or "")} if ms else None
    c = b.get("compare")
    if isinstance(c, dict) and _src(c.get("before")) and _src(c.get("after")):
        w, h = _size(c)
        labels = [str(x) for x in (c.get("labels") or [])][:2]
        return {"type": "compare", "before": str(c["before"]), "after": str(c["after"]), "w": w, "h": h,
                "alt": str(c.get("alt") or ""), "caption": str(c.get("caption") or ""),
                "labels": labels if len(labels) == 2 else ["Было", "Стало"], "phone": bool(c.get("phone")), "max": _max(c), "start": _start(c)}
    return None


def page(p):
    """Полный патчноут версии: {"title", "lead", "cover": [до трёх картинок для кнопки], "sections": [
    {"id", "tag", "title", "lead", "soon": "пометка «Готовится»", "blocks": [...]}]}. Нет разделов — нет страницы (None).
    Или своя страница целиком: {"template": "updates_17.html", "chapters": 17, "clips": 6, "compares": true} — шаблон из templates/."""
    if not isinstance(p, dict):
        return None
    if OWN_PAGE.match(str(p.get("template") or "")):
        n = lambda k: int(p[k]) if isinstance(p.get(k), int) else 0      # noqa: E731
        return {"title": str(p.get("title") or ""), "lead": "", "sections": [], "template": p["template"], "chapters": n("chapters"),
                "cover": [c for c in (_src(x) for x in (p.get("cover") or [])[:3]) if c], "clips": n("clips"), "compares": n("compares")}
    secs = []
    for i, s in enumerate(p.get("sections") or []):
        if not isinstance(s, dict) or not s.get("title"):
            continue
        sid = str(s.get("id") or "")
        blocks = [x for x in (_block(b) for b in s.get("blocks") or []) if x]
        secs.append({"id": sid if SAFE_ID.match(sid) else f"s{i + 1}", "tag": str(s.get("tag") or ""),
                     "title": str(s["title"]), "lead": str(s.get("lead") or ""), "soon": str(s.get("soon") or ""),
                     "blocks": blocks})
    if not secs:
        return None
    media = [b for s in secs for b in s["blocks"]]
    clips = sum(1 for b in media if b["type"] == "media" and b["m"]["video"]) + \
        sum(1 for b in media if b["type"] == "row" for m in b["items"] if m["video"])
    return {"title": str(p.get("title") or ""), "lead": str(p.get("lead") or ""), "sections": secs,
            "cover": [c for c in (_src(x) for x in (p.get("cover") or [])[:3]) if c],
            "clips": clips, "compares": sum(1 for b in media if b["type"] == "compare")}


def rich(text, cid=None):
    """Пояснение в HTML: текст экранируется, абзацы — через пустую строку, [надпись](/адрес) — ссылка, **так** — жирным.
    «~» в адресе — кампания человека; кампании нет — ссылка ведёт на главную."""
    def link(m):
        href = m.group(2)
        if "~" in href:
            href = href.replace("~", str(cid)) if cid else "/"
        return f'<a href="{href}">{m.group(1)}</a>'
    paras = [p.strip() for p in re.split(r"\n\s*\n", str(text or "")) if p.strip()]
    return Markup("".join(f"<p>{BOLD.sub(r'<strong>\1</strong>', LINK.sub(link, str(escape(p))))}</p>" for p in paras))


def inline(text, cid=None):
    """То же, но одной строкой без абзаца — для пунктов списка и плашек."""
    s = str(rich(text, cid))
    return Markup(s[3:-4] if s.startswith("<p>") and s.endswith("</p>") and s.count("<p>") == 1 else s)


def load(path):
    with open(path, encoding="utf-8") as f:
        raw = json.load(f)
    out = [{"version": str(e["version"]), "n": _num(e["version"]), "date": _date_text(e.get("date")),
            "items": [item(i) for i in e.get("items") or []], "page": page(e.get("page"))} for e in raw]
    out.sort(key=lambda e: e["n"], reverse=True)
    return out


def installed_version(base_dir, releases):
    try:
        with open(os.path.join(base_dir, "VERSION"), encoding="ascii") as f:
            v = _num(f.read())
    except OSError:
        v = ()
    return v or (releases[0]["n"] if releases else ())


def _had_users(db_path):
    """Были ли на сайте люди до этого запуска (база, заведённая версией без окна)."""
    if not os.path.exists(db_path):
        return False
    try:
        con = sqlite3.connect(db_path)
        try:
            return con.execute("SELECT 1 FROM users LIMIT 1").fetchone() is not None
        finally:
            con.close()
    except sqlite3.Error:
        return False


def remember(data_dir, current, db_path):
    """Запоминает в data/updates_state.json, с какой версии сайт обновился («from»), и возвращает её.

    Окно запуска на свежей установке кладёт туда {"fresh": true}: окна не будет, пока сайт не обновится.
    Файла нет, а люди в базе есть — база заведена версией без окна: обновились с PRE_WINDOW."""
    path = os.path.join(data_dir, "updates_state.json")
    try:
        with open(path, encoding="utf-8") as f:
            state = json.load(f)
    except (OSError, ValueError):
        state = None
    if not isinstance(state, dict):
        state = None
    version, frm = (_num(state.get("version")), _num(state.get("from"))) if state else ((), ())
    if state is None:
        frm = min(PRE_WINDOW, current) if _had_users(db_path) else current
    elif not version:                    # {"fresh": true} или испорченный файл
        frm = current
    elif version != current:             # с прошлого запуска поставили другую версию
        frm = version
    if version != current:
        try:
            os.makedirs(data_dir, exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                json.dump({"version": _text(current), "from": _text(frm)}, f)
        except OSError:
            pass
    return frm


def install(a):
    app = a.app
    releases = load(os.path.join(os.path.dirname(os.path.abspath(__file__)), "updates.json"))
    current = installed_version(a.BASE_DIR, releases)
    shown = [r for r in releases if r["n"] <= current] or releases
    updated_from = remember(a.DATA_DIR, current, a.DB_PATH)

    def _cid():
        pick = getattr(a, "preferred_campaign", None)
        try:
            c = pick() if pick and a.current_user() else None
        except Exception:      # нет базы или кампаний — ссылки на кампанию ведут на главную
            c = None
        return c["id"] if c else None

    @app.template_filter("upd_rich")
    def _upd_rich(text):
        return rich(text, _cid())

    @app.template_filter("upd_inline")
    def _upd_inline(text):
        return inline(text, _cid())

    @app.context_processor
    def _updates_ctx():
        return {"updates_list": shown, "updates_current": _text(current),
                "updates_popup": updated_from < current and bool(a.current_user()) and not a.g.get("tv_view")}

    @app.route("/updates")
    @a.login_required
    def updates_page():
        """Обновления: что нового в каждой версии; переключатель — наверху, по умолчанию самая новая."""
        want = a.request.args.get("v", "")
        pick = next((r["version"] for r in shown if r["version"] == want), shown[0]["version"] if shown else "")
        return a.render_template("updates.html", pick=pick)

    @app.route("/updates/<version>")
    @a.login_required
    def updates_full(version):
        """Полный патчноут версии отдельной страницей; соседние версии с патчноутом — ссылками внизу."""
        with_page = [r for r in shown if r["page"]]
        r = next((x for x in with_page if x["version"] == version), None)
        if not r:
            a.abort(404)
        i = with_page.index(r)
        newer = with_page[i - 1] if i > 0 else None
        older = with_page[i + 1] if i + 1 < len(with_page) else None
        return a.render_template(r["page"].get("template") or "updates_full.html", r=r, p=r["page"], newer=newer, older=older)
