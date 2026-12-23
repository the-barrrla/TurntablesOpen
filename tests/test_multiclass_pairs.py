"""Мультикласс: все 78 пар классов. Для каждой пары герой собирается целиком (подклассы, выборы, заклинания), и открываются все его страницы:
лист, редактор, печать, подготовка, карточки, окно действия, отряд, выгрузка в LSS и Foundry, повышение уровня. Плюс: повторное сохранение
ничего не меняет, файл LSS читается обратно с теми же классами."""
import itertools
import json
import re

from common import *  # noqa: F401,F403
import seed
from turntables import class_options as CO, dnd_data as D, lss_import as L, multiclass as M

gm, cid = seed.gm, seed.cid
pl = client("pl", create=False)
hero = q("SELECT c.id FROM characters c JOIN users u ON u.id = c.owner_id WHERE u.username = 'pl' LIMIT 1")[0]["id"]
AB = {"str": 15, "dex": 15, "con": 14, "int": 15, "wis": 15, "cha": 16}
x("UPDATE campaigns SET multiclass = 'free' WHERE id = ?", (cid,))
LEVELS = [(1, 1), (5, 5), (10, 10), (17, 3)]


def make(a, b, la, lb, n):
    """Герой с классами a и b: подклассы по кругу, все выборы сделаны, у каждого класса свои заклинания."""
    subs = {}
    for c_, lv in ((a, la), (b, lb)):
        c = D.CLASSES_BY_ID[c_]
        if lv >= c["subclass_level"]:
            subs[c_] = c["subclasses"][n % len(c["subclasses"])]["id"]
    path = [a] * la + [b] * lb
    by = {}
    for c_, lv in ((a, la), (b, lb)):
        top = D.max_spell_level(c_, subs.get(c_, ""), lv)
        by[c_] = [s["id"] for s in D.SPELLS if M.can_learn(c_, subs.get(c_, ""), s) and s["level"] <= top][n % 5::11][:6] if top else []
    data = {"race": "human", "background": "sage", "abilities_base": AB, "class": a, "level": la + lb, "class_path": path, "subclasses": subs, "choices": {},
            "spells_by": by, "spell_ids": [i for v in by.values() for i in v], "feats": []}
    for _i in range(2):                      # выбор может открыть ещё один
        for k, sl in D.compute(A.clean_character_data(data))["slots"].items():
            items = [i["id"] for i in (CO.OPTIONS.get(k) or {}).get("items", []) if not sl["only"] or i["id"] in sl["only"]]
            if items and sl["n"]:
                data["choices"].setdefault(k, items[:sl["n"]])
    return A.clean_character_data(data)


def put(data):
    x("UPDATE characters SET data = ?, approval = 'approved', updated_at = ? WHERE id = ?", (json.dumps(data), A.now(), hero))
    x("DELETE FROM character_state WHERE character_id = ?", (hero,))


pages = [f"/character/{hero}{t}" for t in ("", "/edit", "/print", "/prepare", "/spell-cards", "/export/lss", "/export/foundry", "/skills")]
pages += [f"/campaign/{cid}/party", f"/campaign/{cid}/action?actor=pc:{hero}"]
calcs = seen = 0
for n, (a, b) in enumerate(itertools.combinations([c["id"] for c in D.CLASSES], 2)):
    a, b = (a, b) if n % 2 else (b, a)
    for la, lb in LEVELS:
        data = make(a, b, la, lb, n)
        calc = D.compute(data)
        assert [(p["cls"]["id"], p["level"]) for p in M.parts(calc)] == [(a, la), (b, lb)] and calc["level"] == la + lb, (a, b, la, lb)
        again = A.clean_character_data(json.loads(json.dumps(data)))
        assert again == data, (a, b, la, lb, [k for k in data if data[k] != again.get(k)])
        assert D.compute(again)["hp"] == calc["hp"]
        calcs += 1
    la, lb = LEVELS[n % 4]
    put(make(a, b, la, lb, n))
    prep = any(p.get("prep") for p in M.parts(D.compute(make(a, b, la, lb, n))))
    title = f"{D.CLASSES_BY_ID[a]['name']} {la} / {D.CLASSES_BY_ID[b]['name']} {lb}"
    for u in pages:
        r = (gm if "/action" in u else pl).get(u)
        assert r.status_code == (404 if u.endswith("/prepare") and not prep else 200), (title, u, r.status_code)      # готовить нечего — страницы нет
        body = r.get_data(as_text=True)
        seen += 1
        if u == pages[0]:
            assert D.CLASSES_BY_ID[a]["name"] in body and D.CLASSES_BY_ID[b]["name"] in body, (title, u)
        if u.endswith("/lss"):
            back = L.build(L.read_file(body)[0], A.clean_character_data)["data"]
            assert {c["id"]: c["level"] for c in M.classes(back)} == {a: la, b: lb}, (title, back.get("class_path"))
        r.close()
    if la + lb < 20:
        lid = x("INSERT INTO levelups (campaign_id, character_id, from_level, created_at) VALUES (?, ?, ?, ?)", (cid, hero, la + lb, A.now()))
        for c_ in (a, b):
            r = pl.get(f"/levelup/{lid}?as={c_}")
            assert r.status_code == 200 and "Какой класс растёт" in r.get_data(as_text=True), (title, "levelup", c_, r.status_code)
            seen += 1
        x("DELETE FROM levelups")
ok(calcs == 78 * 4, f"78 пар на четырёх раскладках: расчёт сходится, повторное сохранение ничего не меняет ({calcs})")
ok(seen > 78 * len(pages), f"страницы открываются у каждой пары, файл LSS возвращает те же классы ({seen} страниц)")
print("ALL OK")
