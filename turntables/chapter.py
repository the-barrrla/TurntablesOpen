"""«Новая глава» — что показывает сцена начала и конца сессии (static/fx-moments.js: session-start, session-end).

Начало: летопись раскрывается, на странице — «Глава N», название сессии, дата в мире и эпиграф или «Ранее…».
Конец: книга закрывается под печать, под ней — фраза-тизер и «Продолжение следует…» (день следующей встречи с 12.12.2026
не показывается и не спрашивается: его обычно не знают; прежние записи next в sessions.chapter остаются, но никуда не идут).
На обложке — надпись, одна на всю кампанию (campaigns.book_title); по умолчанию пусто — только герб в рамке.

Что указывает Мастер. Начало: название сессии; номер главы и дату
в мире сайт подставляет сам (номер сессии и день из календаря кампании), их можно поправить; эпиграф — по желанию.
Заранее — на странице подготовки сессии, в день игры — в окне «Начать сессию», там же «Показать на телевизоре».
Конец: фраза-тизер — заранее на странице подготовки или в окне «Завершить сессию».
Надпись на обложке — в окне «Начать сессию» и на странице подготовки.

Хранится в sessions.chapter (JSON): n — номер главы, если Мастер его поправил; date — дата в мире, если поправил;
epigraph — эпиграф (None — не трогали: тогда берётся эпиграф из подготовки сессии); next — день следующей встречи
(ГГГГ-ММ-ДД); teaser — фраза-тизер.

Подключение: install(app_module) в конце app.py; upgrade(db) вызывает init_db.
"""
import datetime
import json
import re

from flask import request

from turntables import world_calendar as wcal

WEEKDAY_ON = ("в понедельник", "во вторник", "в среду", "в четверг", "в пятницу", "в субботу", "в воскресенье")
MONTH_GEN = ("января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября", "октября", "ноября", "декабря")


def upgrade(db):
    if "chapter" not in {r[1] for r in db.execute("PRAGMA table_info(sessions)")}:
        db.execute("ALTER TABLE sessions ADD COLUMN chapter TEXT NOT NULL DEFAULT '{}'")
    if "book_title" not in {r[1] for r in db.execute("PRAGMA table_info(campaigns)")}:
        db.execute("ALTER TABLE campaigns ADD COLUMN book_title TEXT NOT NULL DEFAULT ''")    # надпись на обложке летописи


def _text(v, n):
    return " ".join(str(v or "").split())[:n]


def _number(v):
    try:
        n = int(str(v).strip())
    except (TypeError, ValueError):
        return None
    return n if 0 <= n <= 9999 else None


def _day(v):
    """День следующей встречи: «ГГГГ-ММ-ДД» из поля даты (или «ДД.ММ.ГГГГ» из «Даты игры») → ГГГГ-ММ-ДД или ''."""
    s = str(v or "").strip()
    m = re.fullmatch(r"(\d{1,2})\.(\d{1,2})\.(\d{4})", s)
    if m:
        s = f"{m.group(3)}-{int(m.group(2)):02d}-{int(m.group(1)):02d}"
    try:
        return datetime.date.fromisoformat(s).isoformat()
    except ValueError:
        return ""


def clean(raw):
    r = raw if isinstance(raw, dict) else {}
    return {"n": _number(r.get("n")), "date": _text(r.get("date"), 100),
            "epigraph": None if r.get("epigraph") is None else _text(r.get("epigraph"), 360),
            "next": _day(r.get("next")), "teaser": _text(r.get("teaser"), 240)}


def load(row):
    try:
        raw = json.loads(row["chapter"] or "{}") if row is not None and "chapter" in row.keys() else {}
    except ValueError:
        raw = {}
    return clean(raw)


def next_text(day):
    """«2026-12-19» → «в субботу, 19 декабря»."""
    try:
        d = datetime.date.fromisoformat(day)
    except (TypeError, ValueError):
        return ""
    return f"{WEEKDAY_ON[d.weekday()]}, {d.day} {MONTH_GEN[d.month - 1]}"


def install(a):
    app, get_db = a.app, a.get_db

    def world_date(cid):
        """Сегодняшний день в мире кампании словами — или '', если календарь не задан."""
        row = get_db().execute("SELECT world_time FROM campaigns WHERE id = ?", (cid,)).fetchone()
        return wcal.date_text(row["world_time"], a.cal_cfg(cid)) if row and row["world_time"] is not None else ""

    def book_of(cid):
        """Надпись на обложке летописи — одна на кампанию; '' — без надписи."""
        row = get_db().execute("SELECT book_title FROM campaigns WHERE id = ?", (cid,)).fetchone()
        return _text(row["book_title"], 75) if row else ""

    def prep_epigraph(s):
        try:
            return _text((json.loads(s["prep"] or "{}") or {}).get("epigraph"), 360) if "prep" in s.keys() else ""
        except (ValueError, AttributeError):
            return ""

    def epigraph_of(s, ch):
        return ch["epigraph"] if ch["epigraph"] is not None else prep_epigraph(s)

    def save(sid, f):
        """Поля формы (подготовка, окна «Начать сессию» и «Завершить сессию») → sessions.chapter. Меняется только то, что есть в форме."""
        db = get_db()
        s = db.execute("SELECT * FROM sessions WHERE id = ?", (sid,)).fetchone()
        ch = load(s)
        if "chapter" in f:
            ch["n"] = _number(f.get("chapter"))
        if "world_date" in f:
            ch["date"] = _text(f.get("world_date"), 100)
        if "epigraph" in f:
            ch["epigraph"] = _text(f.get("epigraph"), 360)
        if "next_day" in f:
            ch["next"] = _day(f.get("next_day"))
        if "teaser" in f:
            ch["teaser"] = _text(f.get("teaser"), 240)
        db.execute("UPDATE sessions SET chapter = ? WHERE id = ?", (json.dumps(ch, ensure_ascii=False), sid))
        if "book_title" in f:
            db.execute("UPDATE campaigns SET book_title = ? WHERE id = ?", (_text(f.get("book_title"), 75), s["campaign_id"]))

    def start_data(cid, number, title, ch, epigraph, resumed=False, book=None):
        out = {"number": number, "sub": title or ("Продолжаем" if resumed else "Начинаем!")}      # sub — для прежней рамки из fx.js
        date = ch["date"] or world_date(cid)
        for key, value in (("title", title), ("chapter", ch["n"] if ch["n"] != number else None), ("date", date),
                           ("epigraph", epigraph), ("resumed", resumed), ("book", book_of(cid) if book is None else book)):
            if value or (key == "chapter" and value is not None):
                out[key] = value
        sign = a.campaign_sign_mark(cid)          # знак кампании на обложке (turntables/campaign_sign.py); без него — щит
        if sign:
            out["sign"] = sign
        return out

    def start_scene(cid, s, resumed=False, form=None):
        """Данные сцены начала сессии. form — несохранённые поля формы (предпросмотр на странице подготовки)."""
        ch = load(s)
        title, epi = s["title"], epigraph_of(s, ch)
        number, book = s["number"], None
        if form is not None:
            book = _text(form.get("book_title"), 75) if "book_title" in form else None
            title = _text(form.get("title", title), 240)
            number = a.int_field("number", number, 0, 9999)
            ch = dict(ch, n=_number(form.get("chapter")) if "chapter" in form else ch["n"],
                      date=_text(form.get("world_date"), 100) if "world_date" in form else ch["date"])
            epi = _text(form.get("epigraph"), 360) if "epigraph" in form else epi
        return start_data(cid, number, title, ch, epi, resumed, book)

    def end_scene(s):
        """Данные сцены конца сессии: к номеру добавляется только то, что есть."""
        ch = load(s)
        out = {"number": s["number"]}
        for key, value in (("title", s["title"]), ("chapter", ch["n"] if ch["n"] != s["number"] else None),
                           ("teaser", ch["teaser"]), ("book", book_of(s["campaign_id"]))):
            if value or (key == "chapter" and value is not None):
                out[key] = value
        sign = a.campaign_sign_mark(s["campaign_id"])        # знак на обложке и на сургучной печати
        if sign:
            out["sign"] = sign
        return out

    def form_values(cid, s=None):
        """Что подставить в поля: шаблоны party.html и session_prep.html."""
        ch = load(s)
        return {"title": s["title"] if s is not None else "", "n": "" if ch["n"] is None else ch["n"], "date": ch["date"],
                "date_auto": world_date(cid), "epigraph": epigraph_of(s, ch) if s is not None else "",
                "book": book_of(cid), "teaser": ch["teaser"], "next": ch["next"]}

    def next_day_default(cid, ses):
        """День следующей встречи по умолчанию — «Дата игры» ближайшей запланированной сессии, если она записана числом."""
        for r in get_db().execute("SELECT date FROM sessions WHERE campaign_id = ? AND status = 'planned' AND number > ?"
                                  " ORDER BY number, id", (cid, ses["number"])):
            day = _day(r["date"])
            if day:
                return day
        return ""

    a.chapter_save, a.chapter_start, a.chapter_end = save, start_scene, end_scene
    app.jinja_env.globals["chapter_form"] = form_values
    app.jinja_env.globals["chapter_next_day"] = next_day_default

    @app.route("/campaign/<int:cid>/session/chapter-preview", methods=["POST"])
    @a.admin_required
    def chapter_preview(cid):
        """«Показать на телевизоре» в окне «Начать сессию»: сцена с тем, что вписано, — только на телевизор; ничего не сохраняется."""
        a.get_campaign(cid)
        f = request.form
        ch = clean({"n": f.get("chapter"), "date": f.get("world_date")})
        data = start_data(cid, a.int_field("number", 1, 0, 9999), _text(f.get("title"), 240), ch, _text(f.get("epigraph"), 360),
                          book=_text(f.get("book_title"), 75) if "book_title" in f else None)
        a.fx_event(cid, "tv-session-start", **data)
        get_db().commit()
        return {"ok": True}
