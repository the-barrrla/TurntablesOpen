"""«За ширмой Мастера»: четыре вида одной панели (turntables/gm_tools.py). Вид по умолчанию, выбор и булавки хранятся у человека,
каждый инструмент есть во всех видах, значки одного цвета, чужое не проходит."""
import json
import re
from common import *
import seed
from turntables import gm_tools as G

gm, pl, cid = client("gm", admin=True, create=False), client("pl", create=False), seed.cid
URL, PARTY = f"/campaign/{cid}/gm-tools", f"/campaign/{cid}/party"
SRC = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "templates", "_gm_tools.html"), encoding="utf-8").read()


def post(c=gm, fetch=True, **f):
    return c.post(URL, data={"csrf_token": c.t, **f}, headers={"X-Requested-With": "fetch"} if fetch else {})


def panel():
    """Панель инструментов со страницы «Отряд»: от ряда инструментов до строки заметки."""
    page = gm.get(PARTY).get_data(as_text=True)
    return page, page.split('class="gm-tools"', 1)[1].split('name="text"', 1)[0]


def keys(html):
    return set(re.findall(r'data-gmt="(\w+)"', html))


# порядок и словарь шаблона сходятся: новый инструмент не потеряется ни в одном виде
named = set(re.findall(r"^  '(\w+)': \{'n':", SRC, re.M)) | set(re.findall(r"T\.update\(\{'(\w+)'", SRC))
ok(named == set(G.KEYS), f"инструменты шаблона и разделов расходятся: {named ^ set(G.KEYS)}")
menus = list(G.QUICK) + [k for _, ks in G.MENUS for k in ks]
ok(sorted(menus) == sorted(G.KEYS), f"в «Меню» каждый инструмент ровно один раз: {set(menus) ^ set(G.KEYS)}")
ok(len(set(G.KEYS)) == len(G.KEYS) and set(G.PINS) <= set(G.KEYS), "разделы без повторов, закреплённые из них же")

# по умолчанию «Меню»; игрок панели не видит
page, tools = panel()
ok('data-gmt-look="menus"' in page and tools.count('class="menu gmt-menu"') == 3, "по умолчанию — «Меню»: три меню")
ok(re.search(r'value="menus"[^>]*aria-pressed="true"', page) and page.count('class="gmt-vw"') == 4, "в «Вид» четыре вида, отмечено «Меню»")
theirs = pl.get(PARTY).get_data(as_text=True)
ok('class="gm-tools"' not in theirs and 'id="gmt-view"' not in theirs, "у игрока ни панели, ни «Вида»")

# в каждом виде одни и те же инструменты, и у значков нет своих цветов
full, marks = None, {"shelves": 'class="gmt-shelves"', "menus": 'class="gmt-menus"', "tabs": 'data-gmt-tab="0"', "own": 'id="gmt-dlg"'}
for view in G.IDS:
    r = post(view=view)
    ok(r.status_code == 200 and r.get_json()["view"] == view, f"вид {view} выбран")
    page, tools = panel()
    ok(marks[view] in tools and not any(m in tools for v, m in marks.items() if v != view), f"на странице только вид {view}")
    full = full or keys(tools)
    ok(keys(tools) == full and len(full) >= 18, f"{view}: не хватает {full - keys(tools)}")
    ok("--tone" not in tools, f"{view}: значки одного цвета")
    ok(page.count("data-players-edit") == 1 or page.count("Игроки сами вносят данные") >= 1, f"{view}: переключатель игроков на месте")
ok(json.loads(q("SELECT gm_tools FROM users WHERE username = 'gm'")[0]["gm_tools"])["view"] == "own", "выбор хранится у человека")

# булавки: новая встаёт в конец, повтор не двоит, снятая уходит, остальные кнопки в строке спрятаны
ok(post(pin="torn", on="1").get_json()["pins"] == list(G.PINS) + ["torn"], "закреплённая — последняя")
ok(post(pin="torn", on="1").get_json()["pins"].count("torn") == 1, "дважды не закрепить")
ok("roll" not in post(pin="roll", on="0").get_json()["pins"], "снята")
row = panel()[1].split('class="btn btn-ghost gmt-all"', 1)[0]
shown = re.findall(r'data-gmt="(\w+)"(?![^>]*\shidden)[^>]*>', row)
ok(shown == [k for k in G.PINS if k != "roll"] + ["torn"], f"в строке закреплённые по порядку: {shown}")

# чужие значения, игрок, без скрипта, испорченная запись
ok(post(view="grid").status_code == 400 and post(pin="bomb", on="1").status_code == 400, "чужие значения не проходят")
ok(post(pl, view="tabs").status_code in (302, 403) and not q("SELECT gm_tools FROM users WHERE username = 'pl'")[0]["gm_tools"], "игроку нельзя")
r = post(fetch=False, view="tabs")
ok(r.status_code == 302 and r.location.endswith(PARTY), "без скрипта — обычная форма с возвратом на «Отряд»")
for raw in ("", "{", "[]", "null", '{"view": 5, "pins": "roll"}', '{"view": {}, "pins": [1, null, "old", "roll", "roll"]}'):
    x("UPDATE users SET gm_tools = ? WHERE username = 'gm'", (raw,))
    ok(gm.get(PARTY).status_code == 200 and G.parse(raw)["view"] == "menus", f"запись {raw!r} не ломает страницу")
ok(G.parse('{"pins": [1, "old", "roll", "roll"]}')["pins"] == ["roll"] and G.parse('{"pins": []}')["pins"] == [], "лишнее отброшено, пустая строка остаётся пустой")

# открытый раздел — у устройства; мусор в cookie не ломает
post(view="tabs")
for val, want in (("2", "2"), ("0", "0"), ("9", "0"), ("x", "0"), ("-", "0")):
    gm.set_cookie("gmt_part", val)
    ok(re.search(rf'data-gmt-tab="{want}" aria-pressed="true"', panel()[1]), f"cookie {val!r} → вкладка {want}")
post(view="shelves")
gm.set_cookie("gmt_part", "-")
ok("gmt-shelf open" not in panel()[1], "все полки свёрнуты")

# ночь: «Отдых» выключен во всех видах и объясняет почему — смотрим, что шаблон это умеет
ok("'off': night" in SRC, "во время долгого отдыха «Отдых» выключен")
print("OK gm_tools: четыре вида, выбор у человека, булавки, раздел у устройства")
