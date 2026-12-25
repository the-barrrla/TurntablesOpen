"""Погода кампании: какая она сейчас. Её ставит день пути (turntables/journey.py) и «Объявить всем» в генераторе погоды.

Видна на телевизоре: за карточками отряда и поверх карты идёт дождь, снег или туман (static/tv-weather.js), рядом с часами мира
стоит короткая подпись. На поле погоду ставит сам Мастер или встреча в пути. Держится сутки по часам мира; без календаря — пока её
не сменят или не уберут. Только показ: проверок и урона от погоды сайт не делает.

Лежит в campaigns.sky: {"k", "p", "wind" — вид, сила и ветер, как у поля; "text", "icon", "until" — минута мира, когда погода кончится}.
"""
import json

DAY = 24 * 60


def upgrade(db):
    if "sky" not in {r[1] for r in db.execute("PRAGMA table_info(campaigns)")}:
        db.execute("ALTER TABLE campaigns ADD COLUMN sky TEXT NOT NULL DEFAULT ''")


def install(a):
    def put(cid, field, text, icon="u-weather", snap=None):
        """Поставить погоду: field — вид для поля {"k", "p", "wind"} или None (ясно). snap — снимок отмены."""
        db = a.get_db()
        wt = db.execute("SELECT world_time FROM campaigns WHERE id = ?", (cid,)).fetchone()["world_time"]
        w = field or {}
        d = {"k": w.get("k") or "", "p": w.get("p") or 0, "wind": bool(w.get("wind")), "text": text, "icon": icon, "until": None if wt is None else wt + DAY}
        db.execute("UPDATE campaigns SET sky = ? WHERE id = ?", (json.dumps(d, ensure_ascii=False), cid))
        a.bump(cid)

    def drop(cid):
        a.get_db().execute("UPDATE campaigns SET sky = '' WHERE id = ?", (cid,))
        a.bump(cid)

    def now(c):
        """Погода кампании сейчас или None. c — строка кампании или её номер."""
        if isinstance(c, int):
            c = a.get_db().execute("SELECT * FROM campaigns WHERE id = ?", (c,)).fetchone()
        try:
            d = json.loads(c["sky"] or "{}") if c is not None and "sky" in c.keys() else {}
        except ValueError:
            d = {}
        if not isinstance(d, dict) or not d.get("text"):
            return None
        wt = c["world_time"]
        if d.get("until") is not None and wt is not None and not d["until"] - 2 * DAY <= wt < d["until"]:
            return None
        return d

    a.sky_put, a.sky_drop, a.sky_now = put, drop, now
    a.app.jinja_env.globals["sky_now"] = now
