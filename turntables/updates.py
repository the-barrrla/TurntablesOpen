"""Обновления сайта: страница /updates и окно «Что нового» после обновления.

Что было в каждой версии — turntables/updates.json (новые сверху; пункты согласуются перед каждым выпуском).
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

MONTHS = ("января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября", "октября", "ноября", "декабря")
PRE_WINDOW = 9          # последняя версия без окна: базу, заведённую до неё, считаем обновлённой с 9


def _num(v):
    try:
        return int(str(v).strip())
    except (TypeError, ValueError):
        return 0


def _date_text(iso):
    try:
        d = datetime.date.fromisoformat(iso)
    except (TypeError, ValueError):
        return ""
    return f"{d.day} {MONTHS[d.month - 1]} {d.year}"


def item(it):
    """Пункт «Что нового»: строка или {"text": …, "more": [подробности], "about": пояснение, "media": [картинки]}.
    "more" — подробности общего пункта при наведении («Исправление анимаций», «Косметические изменения»);
    "about" — что именно и где сделано, раскрывается нажатием на пункт: абзацы через пустую строку, ссылки
    [надпись](/адрес) — «~» в адресе заменяется кампанией человека (/campaign/~/generators);
    "media" — картинки и ролики из static/updates/: {"src": "14/x.webp", "w", "h", "alt", "caption", "poster"}.
    Всегда отдаёт {"text", "more", "about", "media"}."""
    if isinstance(it, dict):
        return {"text": str(it.get("text") or ""), "more": [str(m) for m in it.get("more") or [] if m],
                "about": str(it.get("about") or "").strip(),
                "media": [m for m in (_media(x) for x in it.get("media") or []) if m]}
    return {"text": str(it), "more": [], "about": "", "media": []}


SAFE_SRC = re.compile(r"^(?!.*\.\.)[\w-]+(?:/[\w.-]+)+$")
LINK = re.compile(r"\[([^\]\n]+)\]\((/[\w\-./~?=&;%#]*)\)")


def _media(m):
    """Картинка или ролик пункта: только файлы из static/updates/, размеры — числами (место под картинку держится заранее)."""
    if not isinstance(m, dict) or not SAFE_SRC.match(str(m.get("src") or "")):
        return None
    src = str(m["src"])
    poster = str(m.get("poster") or "")
    try:
        w, h = int(m.get("w") or 0), int(m.get("h") or 0)
    except (TypeError, ValueError):
        w = h = 0
    return {"src": src, "video": src.lower().endswith((".webm", ".mp4")), "w": w, "h": h,
            "alt": str(m.get("alt") or ""), "caption": str(m.get("caption") or ""),
            "poster": poster if SAFE_SRC.match(poster) else ""}


def rich(text, cid=None):
    """Пояснение пункта в HTML: текст экранируется, абзацы — через пустую строку, [надпись](/адрес) — ссылка.
    «~» в адресе — кампания человека; кампании нет — ссылка ведёт на главную."""
    def link(m):
        href = m.group(2)
        if "~" in href:
            href = href.replace("~", str(cid)) if cid else "/"
        return f'<a href="{href}">{m.group(1)}</a>'
    paras = [p.strip() for p in re.split(r"\n\s*\n", str(text or "")) if p.strip()]
    return Markup("".join(f"<p>{LINK.sub(link, str(escape(p)))}</p>" for p in paras))


def load(path):
    with open(path, encoding="utf-8") as f:
        raw = json.load(f)
    out = [{"version": str(e["version"]), "n": _num(e["version"]), "date": _date_text(e.get("date")),
            "items": [item(i) for i in e.get("items") or []]} for e in raw]
    out.sort(key=lambda e: e["n"], reverse=True)
    return out


def installed_version(base_dir, releases):
    try:
        with open(os.path.join(base_dir, "VERSION"), encoding="ascii") as f:
            v = _num(f.read())
    except OSError:
        v = 0
    return v or (releases[0]["n"] if releases else 0)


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
    version, frm = (_num(state.get("version")), _num(state.get("from"))) if state else (0, 0)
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
                json.dump({"version": current, "from": frm}, f)
        except OSError:
            pass
    return frm


def install(a):
    app = a.app
    releases = load(os.path.join(os.path.dirname(os.path.abspath(__file__)), "updates.json"))
    current = installed_version(a.BASE_DIR, releases)
    shown = [r for r in releases if r["n"] <= current] or releases
    updated_from = remember(a.DATA_DIR, current, a.DB_PATH)

    @app.template_filter("upd_rich")
    def _upd_rich(text):
        pick = getattr(a, "preferred_campaign", None)
        try:
            c = pick() if pick and a.current_user() else None
        except Exception:      # нет базы или кампаний — ссылки на кампанию ведут на главную
            c = None
        return rich(text, c["id"] if c else None)

    @app.context_processor
    def _updates_ctx():
        return {"updates_list": shown, "updates_current": current,
                "updates_popup": updated_from < current and bool(a.current_user()) and not a.g.get("tv_view")}

    @app.route("/updates")
    @a.login_required
    def updates_page():
        """Обновления: что нового в каждой версии; переключатель — наверху, по умолчанию самая новая."""
        want = a.request.args.get("v", "")
        pick = next((r["version"] for r in shown if r["version"] == want), shown[0]["version"] if shown else "")
        return a.render_template("updates.html", pick=pick)
