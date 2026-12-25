"""Шрифты для карт: какие есть и где лежат их файлы. Одним списком пользуются надписи поверх карты (map_labels.py), редактор миров,
редактор городов и поле. Семейства сайта — static/fonts/families.json, у каждого свой файл стилей fam-<id>.css; свои — own_fonts.py."""
import os
import re

from flask import url_for

from . import fonts

FIRST = "alegreya"                             # шрифт новой надписи и запасной, если выбранного больше нет
SITE = [f for f in fonts.FAMILIES if f["file"]]              # системные «Georgia» и «Arial» на разных компьютерах разные: картам не годятся
IDS = {f["id"] for f in SITE}


def bold(fid):
    """Есть ли у семейства сайта настоящий жирный."""
    with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "static", "fonts", f"fam-{fid}.css"), encoding="utf-8") as f:
        return max((int(w) for w in re.findall(r"font-weight:[ \d]*?(\d+);", f.read())), default=400) >= 600


BOLD = {i for i in IDS if bold(i)}


def install(a):
    def one(fid):
        """Описание шрифта для браузера: id, n — название, k — вид, css — чем писать, href — файл стилей, b — есть жирный. Незнакомый — None."""
        f = fonts.BY_ID.get(fid) if isinstance(fid, str) and fid in IDS else None
        return {"id": f["id"], "n": f["name"], "k": f["kind"], "css": f["css"], "href": a.asset(f"fonts/fam-{f['id']}.css"), "b": int(f["id"] in BOLD)} if f else a.font_own(fid)

    def some(ids):
        return [f for f in map(one, sorted(set(ids) | {FIRST})) if f]

    a.map_font, a.map_fonts_for = one, some

    @a.app.route("/fonts/maps")
    @a.admin_required
    def map_fonts_all():
        """Окно выбора шрифта (static/mapfonts-pick.js): весь список по видам."""
        return {"ok": True, "kinds": [["own", "Свои"], *fonts.KINDS], "fonts": [*a.fonts_own(), *(one(f["id"]) for f in SITE)], "all": url_for("static", filename="fonts/all.css")}
