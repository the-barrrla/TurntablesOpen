"""Скорости (turntables/speeds.py): ходьба, полёт, плавание, лазание, копание — разбор строк, правила, лист, предметы, «Мой ход»."""
import ast
import glob
import json
import os

from common import *
import seed  # noqa: F401

from turntables import dnd_data as D
from turntables import inventory as I
from turntables import marks as M
from turntables import speeds as S

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def mode(modes, k):
    return next((m for m in modes if m["k"] == k), None)


def now(p, **kw):
    r = S.reckon(p, **kw)
    return {m["k"]: m["left"] for m in r["modes"]}, r


# ---------------------------------------------------------------- строки fx.move: каждая либо скорость, либо известная заметка
def strs(n):
    if isinstance(n, ast.Constant) and isinstance(n.value, str):
        return [n.value]
    if isinstance(n, (ast.List, ast.Tuple)):
        return [s for e in n.elts for s in strs(e)]
    if isinstance(n, ast.IfExp):
        return strs(n.body) + strs(n.orelse)
    return strs(n.left) + strs(n.right) if isinstance(n, ast.BinOp) else []


texts = set()
for path in glob.glob(os.path.join(ROOT, "turntables", "**", "*.py"), recursive=True):
    for n in ast.walk(ast.parse(open(path, encoding="utf-8").read())):
        if isinstance(n, ast.Dict):
            texts |= {s for k, v in zip(n.keys, n.values) if isinstance(k, ast.Constant) and k.value == "move"
                      and not isinstance(v, ast.Constant) for s in strs(v)}
        elif isinstance(n, ast.keyword) and n.arg == "move":
            texts |= set(strs(n.value))
NOTES = ("Не дышит", "Дышит под водой", "Прыжок:", "Планирование", "По стенам и потолкам без рук", "По отвесным стенам", "Задерживает дыхание",
         "Труднопроходим", "Парит до", "От того, кого атаковали вплотную")
odd = [t for t in sorted(texts) if not S.from_text(t) and not t.startswith(NOTES)]
ok(len(texts) > 60 and not odd, f"все строки о передвижении поняты: {len(texts)}" + (f", непонятны {odd}" if odd else ""))
g = S.from_text("Полёт — как ходьба, без среднего и тяжёлого доспеха (Фэйри)")[0]
ok((g["k"], g["ft"], g["armor"], g["src"]) == ("fly", None, "medium", "Фэйри"), "«как ходьба», доспех и источник")
g = S.from_text("В ярости — полёт со скоростью ходьбы (Орёл)")[0]
ok(g["k"] == "fly" and g["need"] == "rage", "полёт тотема — только в ярости")
ok([x["k"] for x in S.from_text("Лазанье и плавание — как ходьба (Бродяга)")] == ["swim", "climb"], "одна строка — две скорости")
ok(S.from_text("Полёт — как ходьба, можете парить (Сила Равновесия)")[0]["hover"], "«можете парить» — парит")
ok(not S.from_text("Дышит под водой до 1 часа (Ведалкен)") and not S.from_text("Парит до 1 фт. над землёй (Вечный полёт)"), "заметки скоростью не считаются")

# знаки меток и предметов
ok(S.split_go("fly:60h swim:2w walk:+10 all:x2 only:fly fly:0 climb:free walk:=30") == "fly:60h swim:2w walk:+10 all:x2 only:fly fly:0 climb:free walk:=30".split(),
   "знаки скоростей разбираются")
ok(not S.split_go("fly:9999 jump:30 <b> fly:-5 walk:x9"), "чужое в знаки не проходит")
st = {"marks": []}
M.add(st, "spell", "Полёт", go="fly:60h  мусор")
ok(st["marks"][0]["go"] == "fly:60h", "метка хранит только верные знаки")

# статблок
ok(S.statblock("0 фт., летая 50 фт. (парит)")[0] == 0 and S.statblock("0 фт., летая 50 фт. (парит)")[1][0]["hover"], "призрак: ходьбы нет, полёт парит")
ok(S.statblock("летая 20 фт.")[0] == 0 and S.statblock("")[0] == 30, "только полёт; пустая строка — 30")

# ---------------------------------------------------------------- правила
fly = S.profile(30, S.from_go("fly:60", "Мантия")[0])
left, r = now(fly, moved=20)
ok(left["walk"] == 10 and left["fly"] == 40, "смена скорости: ходьба 30, полёт 60, прошёл 20 — лететь ещё 40")
left, _ = now(fly, moved=35)
ok(left["walk"] == 0 and left["fly"] == 25, "ходьба кончилась, полёт ещё есть")
ok(mode(r["modes"], "swim")["cost"] == 2 and now(fly)[0]["swim"] == 15, "без скорости плавания — фут за два")
ok(now(fly, dash=1, moved=20)[0] == {"walk": 40, "fly": 100, "swim": 20, "climb": 20}, "Рывок добавляет каждой скорости её саму")
ok(now(fly, haste=True)[0]["fly"] == 120 and now(fly, slow=True)[0]["fly"] == 30 and now(fly, exh=2)[0]["fly"] == 30, "«Ускорение», «Замедление» и истощение — на все скорости")
ok(now(fly, conds={"grappled"})[0]["fly"] == 0 and now(fly, conds={"grappled"})[1]["fall"], "схвачен в полёте: скорость 0, падает")
ok(not now(S.profile(30, S.from_go("fly:60h", "Полёт")[0]), conds={"grappled"})[1]["fall"], "кто парит, не падает")
ok(now(fly, conds={"prone"})[0]["fly"] == 45, "сбит с ног: встать — половина ходьбы")
wings = S.profile(30, S.from_text("Полёт — как ходьба (Фэйри)"))
left, r = now(wings, marks=[{"k": "spell", "t": "Скороход", "spd": "+10"}])
ok(left["walk"] == 40 and left["fly"] == 40, "ускорилась ходьба — ускорился и полёт «как ходьба»")
born = S.profile(35, S.from_text("Полёт 50 фт. (Ааракокра)"), plus=10)
ok(now(born)[0]["fly"] == 60, "прибавка монаха растит врождённый полёт")
ok(now(S.profile(40, S.from_go("fly:60", "Полёт")[0], plus=10))[0]["fly"] == 60, "а полёт от заклинания — нет")
ok(now(S.profile(30, S.from_text("Полёт 50 фт. (Ааракокра)"), [("walk", "+", 10, "Сапоги странника")]))[0] == {"walk": 40, "fly": 50, "swim": 20, "climb": 20},
   "прибавка к скорости ходьбы полёт не растит")
gas = [{"k": "spell", "t": "Газообразная форма", "go": "only:fly fly:10h"}]
left, r = now(fly, marks=gas)
ok(left["walk"] == 0 and left["fly"] == 60 and "Газообразная форма" in mode(r["modes"], "walk")["why"], "«only»: остальные скорости отняты, причина названа")
bound = now(fly, marks=[{"k": "spell", "t": "Узы земли", "go": "fly:0"}])
ok(bound[0]["fly"] == 0 and bound[0]["walk"] == 30, "полёт отнят, ходьба цела")
ok(now(S.profile(30, S.from_text("В ярости — полёт со скоростью ходьбы (Орёл)")))[0]["fly"] == 0, "без ярости полёта нет")
ok(now(S.profile(30, S.from_text("В ярости — полёт со скоростью ходьбы (Орёл)")), rage=True)[0]["fly"] == 30, "в ярости есть")
ok(now(S.profile(40, S.from_text("Лазание: фут за пять (Кентавр)")))[0]["climb"] == 8, "кентавру лезть впятеро дороже")
ok(S.line(S.reckon(S.profile(0, S.from_go("fly:50h", "Призрак")[0]))["modes"]) == "0 фт., летая 50 фт. (парит)", "строка как в статблоке")


# ---------------------------------------------------------------- лист героя
def hero(race, sub=None, cls="fighter", lvl=5, **kw):
    return D.compute(dict({"race": race, "subrace": sub, "class": cls, "level": lvl, "abilities": {a: 12 for a in D.ABILITY_IDS}}, **kw))


def item(name, **d):
    return {"name": name, "kind": d.pop("kind", "magic"), "qty": 1, "data": dict({"equipped": True}, **d)}


for race, sub, want in (("aarakocra", None, {"walk": 25, "fly": 50}), ("owlin", None, {"walk": 30, "fly": 30}), ("triton", None, {"walk": 30, "swim": 30}),
                        ("tabaxi", None, {"walk": 30, "climb": 20}), ("golynn", None, {"walk": 30, "burrow": 15}), ("enkoh", "springtail", {"walk": 35, "climb": 35}),
                        ("fairy", None, {"walk": 30, "fly": 30}), ("genasi", "water", {"walk": 30, "swim": 30}), ("human", None, {"walk": 30})):
    ok(S.as_dict(hero(race, sub)["speeds"]) == want, f"{race}: {S.line(hero(race, sub)['speeds'])}")
c = hero("aasimar", "protector")
ok(mode(c["speeds"], "fly")["off"] and "Сияющая душа" in mode(c["speeds"], "fly")["why"], "крылья на минуту: на листе видны, но не действуют")
ok(not mode(hero("aasimar", "protector", lvl=2)["speeds"], "fly"), "до 3 уровня их нет")
mail = item("Кираса", kind="armor", ac=14, armor_cat="medium")
c = I.apply_speed(hero("fairy"), [mail])
ok(mode(c["speeds"], "fly")["off"] and mode(c["speeds"], "fly")["why"] == "в среднем доспехе", "фэйри в кирасе не летает")
ok(not mode(I.apply_speed(hero("fairy"), [item("Кожаный", kind="armor", ac=11, armor_cat="light")])["speeds"], "fly")["off"], "в лёгком доспехе летает")
boots = item("Крылатые сапоги", mid="winged-boots", attunement=True, attuned=True)
c = I.apply_speed(hero("human"), [boots])
ok(S.as_dict(c["speeds"]) == {"walk": 30, "fly": 30} and mode(c["speeds"], "fly")["src"] == "Крылатые сапоги", "крылатые сапоги дают полёт")
ok(not mode(I.apply_speed(hero("human"), [item("Крылатые сапоги", mid="winged-boots", attunement=True)])["speeds"], "fly"), "без настройки — нет")
ok(not mode(I.apply_speed(hero("human"), [item("Крылатые сапоги", mid="winged-boots", attunement=True, attuned=True, equipped=False)])["speeds"], "fly"), "не надеты — нет")
c = I.apply_speed(hero("fairy"), [item("Сапоги", mid="wayfarers-boots")])
ok(c["speed"] == 40 and S.as_dict(c["speeds"])["fly"] == 40, "сапоги странника: ходьба 40, и полёт «как ходьба» тоже")
catalog = {r["id"] for p in glob.glob(os.path.join(ROOT, "static", "magic_items", "*.json")) for r in (lambda d: d if isinstance(d, list) else d.get("items") or list(d.values()))(json.load(open(p, encoding="utf-8"))) if isinstance(r, dict) and r.get("id")}
ok(not set(S.ITEMS) - catalog, f"все предметы таблицы есть в справочнике{sorted(set(S.ITEMS) - catalog) or ''}")
ok(all(S.split_go(go) == go.split() for go, _n in S.ITEMS.values()), "знаки предметов верны")
c = hero("aarakocra", cls="monk", lvl=6)
ok(S.as_dict(c["speeds"]) == {"walk": 40, "fly": 65}, "аракокра-монах 6 уровня: ходьба 40, полёт 65")
c = I.apply_speed(hero("aarakocra", cls="monk", lvl=6), [mail])
ok(c["speed"] == 25 and mode(c["speeds"], "fly")["ft"] == 50, "в доспехе прибавки монаха нет ни к чему")
c = hero("human", own_nums={"fly": "60", "speed": "35"})
ok(S.as_dict(c["speeds"]) == {"walk": 35, "fly": 60} and c["own"]["fly"]["auto_text"] == "нет", "свои числа: полёт 60 вписан вручную")
c = hero("fairy", own_nums={"fly": "0"})
ok(not mode(c["speeds"], "fly") and c["own"]["fly"]["auto"] == 30, "и ноль — полёта нет")
print("ALL OK")
