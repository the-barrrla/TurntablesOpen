"""Черта сверх положенного: поставил Мастер — это его решение, в чеке её нет; поставил игрок — вопрос Мастеру."""
import json

from common import *
import seed  # noqa: F401

gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
owner = q("SELECT owner_id FROM characters WHERE id=?", (torin,))[0]["owner_id"]
HEAD = "Черт выбрано больше положенного"
base = json.loads(q("SELECT data FROM characters WHERE id=?", (torin,))[0]["data"])
base.update({"race": "half-orc", "subrace": "", "class": "fighter", "subclass": "", "level": 1, "choices": {}})
allow = lambda: [r["text"] for r in q("SELECT text FROM rule_allowances WHERE character_id=?", (torin,)) if HEAD in r["text"]]  # noqa: E731


def save(c, **kw):
    r = c.post(f"/character/{torin}/edit", data={"csrf_token": c.t, "name": "Торин", "campaign_id": cid, "owner_id": owner,
                                                 "data": json.dumps(dict(base, **kw), ensure_ascii=False)})
    ok(r.status_code == 302, f"лист сохранён ({r.status_code})")
    A._PROBLEM_CACHE.clear()          # чек помнится по времени правки, а здесь все правки в одну секунду


def shown(c):
    """Есть ли нарушение в чеке листа (в списке «Разрешено Мастером» оно остаётся)."""
    page = c.get(f"/character/{torin}").get_data(as_text=True)
    return HEAD in page.replace(page[page.find("Разрешено Мастером"):].split("</ul>")[0], "") if "Разрешено Мастером" in page else HEAD in page



save(gm, feats=["alert"])
ok(not allow() and not shown(gm), "одна бесплатная черта — по правилам, разрешать нечего")
save(gm, feats=["alert", "tough"])
ok(len(allow()) == 1 and "2 из 1" in allow()[0], f"Мастер поставил вторую — разрешено сразу: {allow()}")
ok(not shown(gm) and not shown(pl), "в чеке листа нарушения нет ни у Мастера, ни у игрока")
save(pl, feats=["alert", "tough"], traits="Упрямый")
ok(not shown(pl), "игрок правит другое — разрешённое не всплывает")
save(gm, feats=["alert", "tough", "lucky"], level=4)
ok(len(allow()) == 1 and "3 из 2" in allow()[0] and not shown(gm), "повышение уровня с чертой вместо характеристик — лишняя по-прежнему одна")
more = json.dumps(dict(base, feats=["alert", "tough", "lucky", "mobile"], level=4), ensure_ascii=False)
form = {"csrf_token": pl.t, "name": "Торин", "campaign_id": cid, "owner_id": owner, "data": more}
r = pl.post(f"/character/{torin}/edit", data=form)
ok(r.status_code == 200 and "4 из 2" in r.get_data(as_text=True), "ещё одну лишнюю ставит игрок — сайт спрашивает, отправить ли Мастеру")
save(gm, feats=["alert"], level=4)
ok(not allow() and not shown(gm), "Мастер убрал лишнее — разрешения больше нет")

# ---- черта без выполненного требования («Воодушевляющий лидер» — Харизма 13)
REQ = "не выполнено требование"
base["abilities_base"] = {"str": 15, "dex": 14, "con": 13, "int": 12, "wis": 10, "cha": 8}
allow = lambda: [r["text"] for r in q("SELECT text FROM rule_allowances WHERE character_id=?", (torin,)) if REQ in r["text"]]  # noqa: E731
HEAD = REQ
save(gm, feats=["inspiring_leader"])
ok(len(allow()) == 1 and not shown(gm) and not shown(pl), f"поставил Мастер — разрешено, в чеке нет: {allow()}")
save(gm, feats=["inspiring_leader", "war_caster"], level=4)
ok(len(allow()) == 2 and not shown(gm), "две такие черты — разрешены обе")
save(gm, feats=["alert"])
ok(not allow() and not shown(gm), "Мастер убрал черту — разрешения больше нет")
form["data"] = json.dumps(dict(base, feats=["inspiring_leader"]), ensure_ascii=False)
r = pl.post(f"/character/{torin}/edit", data=form)
ok(r.status_code == 200 and REQ in r.get_data(as_text=True) and not allow(), "поставил игрок — вопрос Мастеру")
print("ALL OK")
