"""Набор целителя (turntables/medkit.py): 10 использований, «Действие» и сумка тратят заряд, а не набор.
Хоумрул «Кости хитов — только с набором целителя»: выключен — кости без набора; включён — перед первой
костью один заряд на героя за отдых, из своего или чужого набора; отмена возвращает заряд."""
import json
from common import *  # noqa: F401,F403
import seed
from turntables import medkit as K
from turntables import tracker as T

gm, cid = seed.gm, seed.cid
pl, pl2 = client("pl", create=False), client("pl2", create=False)
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]


def post(url, c=gm, scene=False, **data):
    return c.post(url, data={"csrf_token": c.t, **data}, headers={"X-Requested-With": "fetch"} if scene else {})


def rule(on):
    x("UPDATE campaigns SET combat_rules = ? WHERE id = ?", (json.dumps({"kit_rest": on}), cid))


def put(chid, **kw):
    s = T.normalize({})
    s.update(kw)
    x("INSERT INTO character_state (character_id, data, updated_at) VALUES (?, ?, '') ON CONFLICT(character_id) DO UPDATE SET data=excluded.data",
      (chid, json.dumps(s, ensure_ascii=False)))


def st(chid):
    return T.normalize(json.loads(q("SELECT data FROM character_state WHERE character_id=?", (chid,))[0]["data"]))


def kit(chid, qty=1, name="Набор целителя", **data):
    return x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, data, created_at) VALUES ('pc', ?, ?, 'consumable', ?, ?, '')",
             (chid, name, qty, json.dumps(data)))


def item(iid):
    r = q("SELECT * FROM items WHERE id = ?", (iid,))[0]
    d = json.loads(r["data"])
    return r["qty"], d.get("charges"), d.get("charges_max")


def start():
    """Новый короткий отдых для обоих: оба ранены."""
    x("DELETE FROM rests WHERE campaign_id = ?", (cid,))
    put(torin, hp=5)
    put(elara, hp=3)
    post(f"/campaign/{cid}/rest", kind="short", pc=[str(torin), str(elara)])
    return q("SELECT id FROM rests WHERE campaign_id = ? AND status = 'open'", (cid,))[0]["id"]


def entry(rid, chid):
    return q("SELECT * FROM rest_dice WHERE rest_id = ? AND character_id = ?", (rid, chid))[0]


def die(rid, chid, c, v=3, **data):
    """Кость из сцены «Привал»."""
    return post(f"/rest/{rid}/{chid}", c, True, **{"from": "scene"}, action="spend", value=v, **data).get_json()


def page(c, url):
    return c.get(url).get_data(as_text=True)


def mine(c, chid):
    return next(h for r in c.get("/live").get_json()["rest"] for h in r["heroes"] if h["id"] == chid)


# ---------------------------------------------------------------- счёт зарядов
ok(K.left({}, 2) == 20 and K.left({"charges_max": 10, "charges": 3}, 2) == 13 and K.left({}, 0) == 0, "непочатый набор — 10 зарядов, начатый — по счётчику")
d = {"charges_max": 10, "charges": 1}
ok(K.take(d, 2) == 1 and d["charges"] == 10, "начатый кончился — открыт следующий")
d = {}
ok(K.take(d, 1, 10) == 1 and d["charges"] == 0 and K.left(d, 1) == 0, "последний набор кончился — остаётся пустым")
ok(K.is_kit("Набор целителя", {}) and K.is_kit("Мешочек", {"srd": "healers-kit"}) and not K.is_kit("Набор путешественника", {}), "набор узнаётся по справочнику и по названию")

# ---------------------------------------------------------------- хоумрул выключен: ничего не меняется
post(f"/campaign/{cid}/session/live", action="start", number="1")
ok('name="cb_kit_rest" value="1" >' in page(gm, f"/campaign/{cid}/edit"), "в настройках кампании переключатель есть и выключен")
mine_kit = kit(torin, srd="healers-kit")
rid = start()
r = die(rid, torin, pl)
ok(r["ok"] and item(mine_kit) == (1, None, None) and not entry(rid, torin)["kit"], "выключен: кость потрачена, набор не тронут")
ok(mine(pl2, elara)["kits"] is None and die(rid, elara, pl2)["ok"], "и без набора тоже")
ok("kit-pick" not in page(pl, f"/rest/{rid}/{torin}") and "kit-line" not in page(gm, f"/campaign/{cid}/party"), "в окнах о наборе ни слова")

# ---------------------------------------------------------------- включён: первая кость — заряд
r = post(f"/campaign/{cid}/edit", name="Перекрёсток", number="1", combat_rules_form="1", cb_kit_rest="1")
ok(json.loads(q("SELECT combat_rules FROM campaigns WHERE id=?", (cid,))[0]["combat_rules"]).get("kit_rest") is True, "переключатель сохраняется")
rule(True)
rid = start()
ok(mine(pl, torin)["kits"] == [{"id": torin, "n": "Торин", "left": 10, "own": True}], "сцена знает, у кого набор и сколько зарядов")
ok("kit-pick" in page(pl2, f"/rest/{rid}/{elara}") and "10 зарядов" in page(pl2, f"/rest/{rid}/{elara}"), "окно костей хитов показывает чужой набор")
ok("Торин: 10 зарядов" in page(gm, f"/campaign/{cid}/party"), "Мастер видит наборы отряда")
bad = die(rid, torin, pl, v=99)
ok(not bad["ok"] and item(mine_kit) == (1, None, None), "неверное число на кости — заряд цел")
r = die(rid, torin, pl)
ok(r["ok"] and item(mine_kit) == (1, 9, 10) and st(torin)["hd_used"] == 1, "первая кость: заряд списан, у набора появился счётчик")
r = die(rid, torin, pl)
ok(r["ok"] and item(mine_kit)[1] == 9 and st(torin)["hd_used"] == 2, "вторая кость за тот же отдых заряда не просит")
r = die(rid, elara, pl2, kit=torin)
ok(r["ok"] and item(mine_kit)[1] == 8 and json.loads(entry(rid, elara)["kit"]) == {"n": "Торин", "left": 8}, "другой герой — свой заряд, из чужого набора")
ok("осталось 8" in page(pl2, f"/rest/{rid}/{elara}"), "в окне видно, что заряд потрачен")

# ---------------------------------------------------------------- отмена
post(f"/campaign/{cid}/undo")
ok(st(elara)["hd_used"] == 0 and item(mine_kit)[1] == 8, "отмена кости — кость вернулась, заряд этого отдыха уже потрачен")
post(f"/campaign/{cid}/undo")
ok(item(mine_kit)[1] == 9 and not entry(rid, elara)["kit"] and mine(pl2, elara)["kits"][0]["left"] == 9, "ещё одна отмена вернула и заряд")
for _ in range(3):
    post(f"/campaign/{cid}/undo")
ok(item(mine_kit) == (1, None, None) and st(torin)["hd_used"] == 0, "отмена до начала: набор снова непочатый")

# ---------------------------------------------------------------- окно костей хитов
rid = start()
post(f"/rest/{rid}/{torin}", pl, action="add", kit=torin)
ok(item(mine_kit)[1] == 9 and json.loads(entry(rid, torin)["dice"]) == [{"v": None, "locked": False}], "«+ кубик» списал заряд")
post(f"/rest/{rid}/{torin}", pl, action="lock", value=4)
post(f"/rest/{rid}/{torin}", pl, action="add")
ok(item(mine_kit)[1] == 9 and len(json.loads(entry(rid, torin)["dice"])) == 2, "следующий кубик — без заряда")

# ---------------------------------------------------------------- зарядов нет
x("UPDATE items SET data = ? WHERE id = ?", (json.dumps({"srd": "healers-kit", "charges": 0, "charges_max": 10}), mine_kit))
r = die(rid, elara, pl2)
ok(not r["ok"] and r["kits"] == [] and st(elara)["hd_used"] == 0, "зарядов нет — кости закрыты")
post(f"/rest/{rid}/{elara}", pl2, action="add")
ok(entry(rid, elara)["dice"] == "[]" and "потратить нельзя" in page(pl2, f"/rest/{rid}/{elara}"), "и в окне: кубик не добавить, причина написана")
ok(post(f"/rest/{rid}/{elara}", pl2, True, **{"from": "scene"}, action="done").get_json()["ok"], "закончить отдых без костей можно")
own = kit(elara, qty=2)
rid = start()
ok([k["left"] for k in mine(pl2, elara)["kits"]] == [20], "два непочатых набора — 20 зарядов")
r = die(rid, torin, pl, kit=torin)
ok(not r["ok"] and r["kits"][0]["id"] == elara, "выбран пустой набор — отказ и свежий список")
ok(die(rid, elara, pl2)["ok"] and item(own) == (2, 9, 10), "свой набор — без выбора")
x("UPDATE characters SET status = 'dead' WHERE id = ?", (elara,))
ok(mine(pl, torin)["kits"] == [], "набор погибшего не предлагается")
x("UPDATE characters SET status = 'alive' WHERE id = ?", (elara,))
from turntables import rules_screen as RS       # noqa: E402
notes = lambda on: [n for n in RS.campaign_notes({"combat": {"kit_rest": on}}, "rest") if "набором целителя" in n[0]]      # noqa: E731
ok(len(notes(True)) == 1 and not notes(False), "ширма Мастера пишет о хоумруле в разделе «Отдых»")

# ---------------------------------------------------------------- «Действие»
def use(chid, iid, n=1, c=gm):
    return post(f"/campaign/{cid}/action", c, actor=f"pc:{chid}", kind="other", what="Перевязка", use_item=iid, use_n=n, override="1")


use(elara, own)
ok(item(own) == (2, 8, 10), f"«Действие» тратит заряд, а не набор {item(own)}")
post(f"/campaign/{cid}/undo")
ok(item(own) == (2, 9, 10), "отмена вернула заряд")
use(elara, own, 25)
ok(item(own) == (2, 9, 10), "больше, чем есть, не потратить")
rule(False)
fresh = kit(torin)
ok('data-max="10">10</b>' in page(pl, f"/campaign/{cid}/party") and item(fresh) == (1, None, None), "непочатый набор в сумке — 10 из 10")
ok("Набор целителя (заряды 10/10)" in page(gm, f"/campaign/{cid}/action?actor=pc:{torin}"), "и в списке предметов окна «Действие»")
use(torin, fresh)
ok(item(fresh) == (1, 9, 10), f"без хоумрула «Действие» тоже тратит один заряд из десяти {item(fresh)}")
two = kit(torin, qty=2)
charge = lambda d: pl.post(f"/item/{two}/charge", data={"csrf_token": pl.t, "d": str(d)})      # noqa: E731
charge(-1)
ok(item(two) == (2, 9, 10), "кнопка в сумке: у непочатого набора тратится заряд")
x("UPDATE items SET data = ? WHERE id = ?", (json.dumps({"charges": 1, "charges_max": 10}), two))
charge(-1)
ok(item(two) == (1, 10, 10), "начатый набор кончился — открыт следующий")
post(f"/campaign/{cid}/undo")
ok(item(two) == (2, 1, 10), "отмена вернула и набор, и заряд")
x("UPDATE items SET data = ? WHERE id = ?", (json.dumps({"charges": 3, "charges_max": 10}), two))
post(f"/campaign/{cid}/rest", kind="long", pc=[str(torin)])
post(f"/rest/{q('SELECT MAX(id) AS i FROM rests')[0]['i']}/close")
ok(item(two) == (2, 3, 10) and not q("SELECT 1 FROM item_prompts WHERE item_id = ?", (two,)), "после долгого отдыха набор не пополняется")
print("ALL OK")
