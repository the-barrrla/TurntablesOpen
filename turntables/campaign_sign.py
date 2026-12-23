"""Знак кампании на сайте: тот же знак, что складывается из звёзд в финале ритуала сбора, стоит у заголовка «Отряда»
и в списке кампаний, на телевизоре, на обложке и сургучной печати летописи, в шапке сайта. Пока знака нет, на этих
местах прежние щит и мечи — заглушка.

Знак выбирают при создании кампании, в её настройках, нажатием на круг у «Отряда» и в ритуале сбора — это один и тот же
знак (campaigns.sign). Рисунок знака (линии и четыре звезды) считает библиотека static/ritual-signs.js: у готовых знаков
он заранее записан в turntables/sign_marks.json (node tools/sign_marks.cjs; tests/test_campaign_sign.py следит, чтобы
файл не отставал от библиотеки), начерченные Мастером присылают его из браузера после сохранения (ritual_sign.mark)."""
import json
import pathlib
import re

from flask import flash, redirect, request, url_for
from markupsafe import Markup, escape

from turntables.learn_marks import MARKS as LEARN
from turntables.ritual_live import drawn_mark, drawn_signs, sign_id

VIEWBOX = "-262 -252 524 500"           # рамка рисунка, как у RitualSigns.emblem
LIBRARY = json.loads(pathlib.Path(__file__).with_name("sign_marks.json").read_text(encoding="utf-8"))
DRAWN = re.compile(r"u\d{1,9}")


def upgrade(db):
    """campaigns.sign; при первом запуске знак, выбранный при прежних сборах (последний, не репетиция), становится знаком
    кампании. Сборы без выбранного знака не в счёт — у такой кампании будет заглушка. Вызывать после ritual_live.upgrade."""
    if "sign" not in {row[1] for row in db.execute("PRAGMA table_info(campaigns)")}:
        db.execute("ALTER TABLE campaigns ADD COLUMN sign TEXT DEFAULT ''")
        db.execute("UPDATE campaigns SET sign = COALESCE((SELECT r.sign FROM ritual_run r WHERE r.cid = campaigns.id"
                   " AND r.rehearsal = 0 AND r.sign != '' ORDER BY r.id DESC LIMIT 1), '')")


def mark_of(db, sid):
    """Рисунок знака по имени: готовый из библиотеки, учебной кампании или начерченный Мастером; None — знака нет или
    рисунок ещё не прислан."""
    if sid in LIBRARY or sid in LEARN:
        return LIBRARY.get(sid) or LEARN[sid]
    if sid and DRAWN.fullmatch(sid):
        row = db.execute("SELECT mark FROM ritual_sign WHERE id = ?", (int(sid[1:]),)).fetchone()
        return drawn_mark(row["mark"]) if row and row["mark"] else None
    return None


def known(db, sid):
    """Такой знак можно выбрать: он в библиотеке или среди начерченных. Знаки учебных кампаний не выбирают."""
    return sid in LIBRARY or bool(sid and DRAWN.fullmatch(sid)
                                  and db.execute("SELECT 1 FROM ritual_sign WHERE id = ?", (int(sid[1:]),)).fetchone())


def _num(v):
    return f"{v:g}"


def svg(made, cls=""):
    """Знак картинкой: линии и звёзды рисуются цветом текста (стили .camp-sign в static/components.css)."""
    if not made:
        return Markup("")
    body = "".join(f'<path d="{escape(d)}"/>' for d in made["paths"])
    body += "".join(f'<circle cx="{_num(x)}" cy="{_num(y)}" r="{_num(r)}"/>' for x, y, r in made["dots"])
    return Markup(f'<svg class="camp-sign{" " + escape(cls) if cls else ""}" viewBox="{VIEWBOX}" aria-hidden="true"'
                  f' focusable="false">{body}</svg>')


def install(a):
    app, get_db = a.app, a.get_db

    def sign_of(c):
        if c is None:
            return ""
        if isinstance(c, int):
            row = get_db().execute("SELECT sign FROM campaigns WHERE id = ?", (c,)).fetchone()
            return row["sign"] if row else ""
        try:
            return c["sign"] or ""
        except (KeyError, IndexError):
            return ""

    def mark(c):
        """Рисунок знака кампании (строка, словарь или номер) — для сцен летописи; None — у кампании нет знака."""
        return mark_of(get_db(), sign_of(c))

    def camp_sign(c, cls=""):
        """Знак кампании картинкой; пусто — знака нет, на его месте шаблон ставит заглушку."""
        return svg(mark(c), cls)

    def brand_sign(cls=""):
        """Знак в шапке сайта: кампании, на странице которой человек сейчас, иначе той, куда ведёт «Отряд»."""
        if not a.current_user():
            return Markup("")
        cid = (request.view_args or {}).get("cid")
        c = None
        if isinstance(cid, int) and request.path.startswith("/campaign/"):       # /character/<cid> — номер героя
            c = get_db().execute("SELECT * FROM campaigns WHERE id = ?", (cid,)).fetchone()
        return camp_sign(c if c is not None else a.preferred_campaign(), cls)

    def choose(cid, sid):
        """Новый знак кампании; подготовленный, но не начатый сбор этой кампании берёт его же."""
        db = get_db()
        db.execute("UPDATE campaigns SET sign = ? WHERE id = ?", (sid, cid))
        db.execute("UPDATE ritual_run SET sign = ? WHERE cid = ? AND phase = 'draft' AND rehearsal = 0", (sid, cid))

    a.campaign_sign_mark, a.campaign_sign_choose, a.campaign_sign_known = mark, choose, known
    app.jinja_env.globals.update(camp_sign=camp_sign, brand_sign=brand_sign, ritual_drawn=lambda: drawn_signs(get_db()))

    @app.post("/campaign/<int:cid>/sign")
    @a.admin_required
    def campaign_sign(cid):
        """Окно «Знак кампании» у «Отряда»: нажатая плитка сразу становится знаком; «Без знака» возвращает заглушку."""
        a.get_campaign(cid)
        raw = (request.form.get("sign") or "").strip()
        sid = sign_id(raw)
        if raw and not known(get_db(), sid):
            flash("Такого знака нет — выберите другой.", "error")
        else:
            choose(cid, sid)
            a.bump(cid)
            get_db().commit()
        return redirect(url_for("party", cid=cid))
