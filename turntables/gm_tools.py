"""Инструменты «За ширмой Мастера» на «Отряде»: четыре вида одной панели, вид выбирается кнопкой «Вид» в самой панели.

  * shelves — «Полки»: четыре раздела, все кнопки на виду (на телефоне раздел раскрывается);
  * menus   — «Меню» (по умолчанию): частое кнопками, остальное в меню «Отряд», «Сцены» и «Мир»;
  * tabs    — «Вкладки»: крупные кнопки одного раздела;
  * own     — «Своя строка»: кнопки, которые Мастер закрепил булавкой, и окно «Все инструменты» с поиском.

Сами инструменты (название, значок, куда ведут, счётчик) — в templates/_gm_tools.html, здесь только порядок и выбор человека.
Новый инструмент: строка в словаре T шаблона и ключ в GROUPS и MENUS (или QUICK) ниже — tests/test_gm_tools.py проверяет,
что он виден во всех видах. Цвет значка у всех один, цветом выделяется только счётчик «ждут вас».

Выбор — users.gm_tools, JSON {view, pins}: он один на всех устройствах человека. Открытый раздел (вкладка или полка на телефоне)
у каждого устройства свой — cookie gmt_part.
"""
import json

from flask import g

VIEWS = (("shelves", "Полки", "Всё на виду, по разделам"), ("menus", "Меню", "Частое под рукой, прочее в меню"),
         ("tabs", "Вкладки", "Один раздел крупными кнопками"), ("own", "Своя строка", "Ваши кнопки, остальные в окне"))
DEFAULT = "menus"
GROUPS = (("Ход игры", ("roll", "msg", "vote", "table", "thing")),
          ("Отряд", ("rest", "ill", "levelup", "boons", "downtime")),
          ("Сцены", ("shop", "auction", "tavern", "contract", "torn")),
          ("Мир", ("factions", "books", "generators", "patron")))
QUICK = ("roll", "msg", "rest", "table")
MENUS = (("Отряд", ("levelup", "ill", "boons", "downtime")),
         ("Сцены", ("shop", "auction", "tavern", "contract", "torn", "vote", "thing")),
         ("Мир", ("factions", "patron", "books", "generators")))
PINS = ("roll", "msg", "rest", "table", "shop", "ill")
KEYS = tuple(k for _, keys in GROUPS for k in keys)
IDS = tuple(v[0] for v in VIEWS)


def upgrade(db):
    """users.gm_tools — выбранный вид и закреплённые кнопки."""
    if "gm_tools" not in {r[1] for r in db.execute("PRAGMA table_info(users)")}:
        db.execute("ALTER TABLE users ADD COLUMN gm_tools TEXT NOT NULL DEFAULT ''")


def parse(raw):
    """Выбор из базы: чужое и устаревшее отбрасывается, порядок закреплённых сохраняется."""
    try:
        got = json.loads(raw or "{}")
    except ValueError:
        got = {}
    got = got if isinstance(got, dict) else {}
    pins = got.get("pins")
    pins = list(dict.fromkeys(k for k in pins if k in KEYS)) if isinstance(pins, list) else list(PINS)
    return {"view": got.get("view") if got.get("view") in IDS else DEFAULT, "pins": pins}


def install(a):
    app = a.app

    def mine():
        """Выбор того, кто смотрит, и открытый раздел этого устройства (−1 — все полки свёрнуты)."""
        out = parse(a.current_user()["gm_tools"])
        part = a.request.cookies.get("gmt_part", "0")
        out["part"] = int(part) if part in ("0", "1", "2", "3") else -1 if part == "-" else 0
        return out

    @app.route("/campaign/<int:cid>/gm-tools", methods=["POST"])
    @a.admin_required
    def gm_tools_set(cid):
        """view — какой вид показать; pin + on — закрепить кнопку в «Своей строке» или убрать её оттуда."""
        a.get_campaign(cid)
        user, form = a.current_user(), a.request.form
        got = parse(user["gm_tools"])
        if "view" in form:
            if form["view"] not in IDS:
                a.abort(400, "Такого вида панели нет.")
            got["view"] = form["view"]
        if "pin" in form:
            if form["pin"] not in KEYS:
                a.abort(400, "Такого инструмента нет.")
            got["pins"] = [k for k in got["pins"] if k != form["pin"]] + ([form["pin"]] if form.get("on") == "1" else [])
        a.get_db().execute("UPDATE users SET gm_tools = ? WHERE id = ?", (json.dumps(got), user["id"]))
        a.get_db().commit()
        g.pop("user", None)
        if a.request.headers.get("X-Requested-With") == "fetch":
            return got
        return a.redirect(a.url_for("party", cid=cid))

    app.jinja_env.globals.update(gm_tools_mine=mine, GMT={"views": VIEWS, "groups": GROUPS, "quick": QUICK, "menus": MENUS, "keys": KEYS})
