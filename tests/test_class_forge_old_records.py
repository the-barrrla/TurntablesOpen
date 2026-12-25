"""Мастерская классов: запись прежней версии и запись, которую сборка не переварила, не закрывают сайт (F-075).
В записи, сохранённой до того, как у частей механики появились новые поля, этих полей нет. Сборка читала их напрямую и
падала перед каждым запросом: не открывалась ни одна страница, даже вход."""
import html
import json
import re

from common import *
import seed  # noqa: F401
from turntables import class_forge as F, classes_data as CD, dnd_data as D

gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
T = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
book = [c["name"] for c in D.CLASSES]
NEW = ("circle", "low", "step", "cap", "crit_when", "crit_need", "crit_vs")          # этих полей не было в записях до вечера 24.12.2026


def feat(n, lvl, name, *blocks):
    return {"id": f"u{n}", "lvl": lvl, "name": name, "desc": "Текст для игрока.", "blocks": [dict(b, id=f"b{i}") for i, b in enumerate(blocks, 1)]}


def store(v):
    r = gm.post("/ref/forge/new/subclass", data={"csrf_token": gm.t, "data": json.dumps(v, ensure_ascii=False), "status": "ready"})
    ok(r.status_code == 302, f"«{v['name']}» сохраняется")
    row = q("SELECT id FROM own_classes ORDER BY id DESC LIMIT 1")[0]["id"]
    return row, F.PREFIX["subclass"] + str(row)


def rewrite(row, change):
    """Правит запись прямо в базе — так, как её оставила прежняя версия сайта."""
    v = json.loads(q("SELECT data FROM own_classes WHERE id=?", (row,))[0]["data"])
    change(v)
    x("UPDATE own_classes SET data=?, rev=rev+1 WHERE id=?", (json.dumps(v, ensure_ascii=False), row))


def opens(url="/login", c=None):
    """Код ответа страницы. Свои классы собираются перед каждым запросом; в проверках ошибка сервера приходит исключением."""
    try:
        return (c or A.app.test_client()).get(url).status_code
    except Exception as e:          # noqa: BLE001
        return f"{type(e).__name__}: {e}"


def blocks_of(v):
    for ft in v["feats"]:
        for b in ft["blocks"]:
            yield b
            for it in b.get("items") or []:
                yield from it["blocks"]


def hero(sid):
    d = json.loads(q("SELECT data FROM characters WHERE id=?", (T,))[0]["data"])
    d.update({"class": "rogue", "subclass": sid, "level": 5, "feats": [], "choices": {}, "abilities_base": {"str": 10, "dex": 16, "con": 14, "int": 10, "wis": 12, "cha": 10}})
    x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), T))
    return pl.get(f"/character/{T}").get_data(as_text=True)


# ---------------------------------------------------------------- 1. запись прежней версии: новых полей в ней нет
old = dict(F.new_subclass("rogue"), name="Старая запись", desc="Сохранена прежней версией сайта.", dc="dex", feats=[
    feat(1, 3, "Удар тени", {"t": "hit", "when": "weapon", "per": "turn", "dice": "1к6", "dt": "некротический"}),
    feat(2, 3, "Вспышка", {"t": "act", "econ": "action", "effect": "damage", "dice": "2к6", "dt": "огонь", "save": "dex", "dc": "dex", "half": True}),
    feat(3, 3, "Верный глаз", {"t": "atk", "crit": "19"}),
    feat(4, 3, "Стойка", {"t": "pick", "name": "Стойка", "n": 1, "items": [
        {"id": "v1", "name": "Огонь", "desc": "Клинок горит.", "lvl": 1, "blocks": [{"t": "hit", "id": "b1", "when": "weapon", "per": "turn", "dice": "1к4", "dt": "огонь"}]}]})])
row, sid = store(old)
ok(all(k in b for b in blocks_of(json.loads(q("SELECT data FROM own_classes WHERE id=?", (row,))[0]["data"])) if b["t"] in ("hit", "act") for k in NEW[:4]),
   "сегодняшняя форма пишет новые поля в запись")


def strip(v):
    for b in blocks_of(v):
        for k in NEW:
            b.pop(k, None)
        if b["t"] == "pick":
            b["rest"] = False          # и прежняя галочка «можно менять после долгого отдыха»


rewrite(row, strip)
ok(opens() == 200, f"страница входа открывается со старой записью в базе: {opens()}")
ok(opens("/", gm) in (200, 302) and opens("/ref/forge", gm) == 200 and opens(f"/ref/forge/{sid}", gm) == 200, "главная, мастерская и сама запись открываются у Мастера")
ok(sid not in F._state["bad"] and ("rogue", sid) in CD.SUBFEATURES, f"старая запись собралась и в игре: {F._state['bad']}")
with A.app.app_context():
    v = F.row(A.get_db(), sid)["v"]
got = {b["t"]: b for b in blocks_of(v)}
ok(got["act"]["circle"] is False and got["act"]["low"] == 1 and got["act"]["step"] == 1 and got["hit"]["cap"] == 0,
   f"недостающее — как у только что добавленной части: {[(k, got['act'].get(k)) for k in NEW[:4]]}")
ok((got["atk"]["crit"], got["atk"]["crit_when"], got["atk"]["crit_need"], got["atk"]["crit_vs"]) == ("19", "hand", "", []) and got["pick"]["rest"] == "",
   "крит на 19–20 остался, его новые условия — пустые: любыми атаками, без условия, по любой цели")
page = hero(sid)
ok("Удар тени" in page and "Вспышка" in page and "Верный глаз" in page, "лист героя с этим подклассом открывается, умения на месте")

# ---------------------------------------------------------------- 2. свои значения запись не теряет
keep = dict(F.new_subclass("rogue"), name="Новая запись", desc="Сохранена сегодня.", dc="dex", feats=[
    feat(1, 3, "Кара", {"t": "hit", "when": "weapon", "per": "turn", "dice": "2к8", "dt": "излучение", "circle": True, "low": 2, "step": 2, "cap": 5})])
row2, sid2 = store(keep)
with A.app.app_context():
    b = F.row(A.get_db(), sid2)["v"]["feats"][0]["blocks"][0]
ok((b["circle"], b["low"], b["step"], b["cap"]) == (True, 2, 2, 5), f"вписанное Мастером остаётся как было: {[(k, b[k]) for k in NEW[:4]]}")

# ---------------------------------------------------------------- 3. запись, которую сборка не переварила
bad_row, bad = store(dict(F.new_subclass("rogue"), name="Битая запись", desc="Её сборка не переварит.", dc="dex", feats=[
    feat(1, 3, "Трещина", {"t": "hit", "when": "weapon", "per": "turn", "dice": "1к6", "dt": "огонь"})]))
rewrite(bad_row, lambda v: v["feats"][0].pop("lvl"))
A.app.logger.disabled = True          # в журнал сервера сбой пишется, в выводе проверки он лишний
try:
    ok(opens() == 200 and opens("/", gm) in (200, 302), f"страница входа открывается и с записью, которая не собирается: {opens()}")
    home = gm.get("/ref/forge").get_data(as_text=True)
    ok(bad in F._state["bad"] and "Запись не собралась, в игре её нет" in home and "KeyError" in home, f"мастерская открывается и показывает, какая запись не собралась: {F._state['bad']}")
    ok(("rogue", bad) not in CD.SUBFEATURES and ("rogue", sid) in CD.SUBFEATURES and ("rogue", sid2) in CD.SUBFEATURES and sid not in F._state["bad"],
       "негодной записи в игре нет, остальные — на месте")
    ok("Удар тени" in pl.get(f"/character/{T}").get_data(as_text=True), "лист героя с соседним подклассом открывается")
    ok([c["name"] for c in D.CLASSES if not c.get("own")] == book and len(book) >= 12, "книжные классы на месте")

    # -------------------------------------------------------------- 4. сбой вне одной записи: сайт открыт, сборка не повторяется перед каждым запросом
    real, calls = F._publish, []

    def boom(tables):
        calls.append(1)
        raise RuntimeError("сбой публикации")
    F._publish = boom
    x("UPDATE own_classes SET rev=rev+1 WHERE id=?", (row,))
    ok([opens(), opens("/", gm) in (200, 302), opens("/ref/forge", gm)] == [200, True, 200], "сбой всей сборки сайт не закрывает")
    ok(len(calls) == 1, f"те же записи заново не собираются перед каждым запросом: попыток {len(calls)}")
    F._publish = real
    x("UPDATE own_classes SET rev=rev+1 WHERE id=?", (row,))
    ok(opens() == 200 and len(calls) == 1 and ("rogue", sid) in CD.SUBFEATURES and F._state["stuck"] is None, "после правки записей сборка идёт заново и проходит")
finally:
    A.app.logger.disabled = False

# ---------------------------------------------------------------- 5. запись чинится из мастерской: открыть и сохранить заново, либо удалить
r = gm.get(f"/ref/forge/{bad}")
init = json.loads(html.unescape(re.search(r'<script type="application/json" id="forge-init">(.*?)</script>', r.get_data(as_text=True), re.S).group(1)))
ok(r.status_code == 200 and init["v"]["feats"][0]["lvl"] == 1 and init["v"]["feats"][0]["name"] == "Трещина",
   f"негодная запись открывается в мастерской приведённой в порядок: у умения снова есть уровень ({init['v']['feats'][0].get('lvl')})")
with A.app.app_context():
    v = F.row(A.get_db(), bad)["v"]
    fail, fine = F.checked("subclass", v), F.checked("subclass", F.row(A.get_db(), sid)["v"])
ok("не посчитался" in fail and "KeyError" in fail and fine == "", f"пробный расчёт перед сохранением такую запись в игру не пускает, годную — пускает: {fail[:90]!r}, {fine!r}")
ok(opens() == 200 and ("rogue", sid) in CD.SUBFEATURES and bad in F._state["bad"], "после пробного расчёта всё на месте")
r = gm.post(f"/ref/forge/{bad}", data={"csrf_token": gm.t, "data": json.dumps(v, ensure_ascii=False), "status": "ready"})
ok(r.status_code == 302 and bad not in F._state["bad"] and ("rogue", bad) in CD.SUBFEATURES, f"«открыть и сохранить заново» возвращает запись в игру: {F._state['bad']}")
rewrite(bad_row, lambda v: v["feats"][0].pop("lvl"))
A.app.logger.disabled = True
ok(opens() == 200 and bad in F._state["bad"], "снова негодная")
A.app.logger.disabled = False
r = gm.post(f"/ref/forge/{bad}/delete", data={"csrf_token": gm.t})
ok(r.status_code == 302 and not q("SELECT 1 FROM own_classes WHERE id=?", (bad_row,)) and bad not in F._state["bad"], "негодную запись можно удалить, пометка уходит")
print("ALL OK")
