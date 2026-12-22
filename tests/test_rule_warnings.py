"""Раздел 23: предупреждения по правилам (1.18) — не запрещают, «Всё равно записать» уходит Мастеру на решение."""
import json

from common import *
import seed  # noqa: F401

from turntables import rule_warnings as RW

mc = RW.material_cost("бриллиантовая пыль, стоящая как минимум 100 зм, расходуемая заклинанием")
ok(mc[0] == 100 and mc[1] and "брилл" in mc[2], "компонент «Каменной кожи»: 100 зм, расходуется")
ok(RW.material_cost("порошок рубина, стоящий 1 500 зм")[0] == 1500 and not RW.material_cost("порошок рубина, стоящий 1 500 зм")[1], "1 500 зм, не расходуется")
ok(RW.material_cost("капля крови") is None, "без цены — не дорогой компонент")
ok(RW.unproficient_armor([{"name": "Латы", "kind": "armor", "data": {"equipped": True, "armor_cat": "heavy"}}], {"proficiencies": {"owned": {}}}) == "Латы",
   "латы без владения")

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]
d = json.loads(q("SELECT data FROM characters WHERE id=?", (elara,))[0]["data"])
d.update({"level": 7, "spell_ids": ["misty-step", "magic-missile", "fire-bolt", "stoneskin", "counterspell", "shield"],
          "prepared_ids": ["misty-step", "magic-missile", "stoneskin", "counterspell", "shield"]})
x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), elara))
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin, elara], "enemies": "[]"})
W = lambda **kw: [w for w in pl2.post(f"/campaign/{cid}/action/warnings", data=dict(kw, csrf_token=pl2.t, actor=f"pc:{elara}")).get_json()["warnings"]]
act = lambda **kw: pl2.post(f"/campaign/{cid}/action", data=dict(kw, csrf_token=pl2.t, actor=f"pc:{elara}"))

ok(W(type="spell", src_sel="src-spell=magic-missile", econ="action", slot="1") == [], "обычное заклинание — без предупреждений")
act(type="spell", src_sel="src-spell=misty-step", desc="Туманный шаг", econ="bonus", slot="2", effect="none")
w = W(type="spell", src_sel="src-spell=magic-missile", econ="action", slot="1")
ok(len(w) == 1 and w[0]["code"] == "bonus-spell" and "только заговор" in w[0]["text"], "после бонусного заклинания — «действием можно только заговор»")
ok(W(type="spell", src_sel="src-spell=fire-bolt", econ="action") == [], "заговор — можно")
r = act(type="spell", src_sel="src-spell=magic-missile", desc="Волшебная стрела", econ="action", slot="1", effect="none")
ok(r.status_code == 302 and "chain" not in r.headers["Location"] and "/action" in r.headers["Location"]
   and not q("SELECT 1 FROM log_entries WHERE text LIKE '%Волшебная стрела%'"), "без подтверждения — не записано, форма открывается снова")
act(type="spell", src_sel="src-spell=magic-missile", desc="Волшебная стрела", econ="action", slot="1", effect="none", override="1")
ok(q("SELECT 1 FROM log_entries WHERE text LIKE '%Волшебная стрела%' AND gm_only=0"), "«Всё равно записать» — записано")
gml = q("SELECT text FROM log_entries WHERE gm_only=1 AND text LIKE '⚠ Не по правилам%' ORDER BY id DESC")
ok(gml and "только заговор" in gml[0]["text"], "у Мастера — «⚠ Не по правилам — на решение Мастеру»")
ok(q("SELECT 1 FROM rulings WHERE kind='action' AND status='pending' AND items LIKE '%только заговор%'")
   and gm.get("/live").get_json()["rulings"]["n"] >= 1, "вопрос — в очереди Мастера «На решение» (счётчик ⚠, раздел 8)")

# дорогой компонент: есть в инвентаре — спишется; нет — предупреждение
x("UPDATE combatants SET econ='{}'")
w = W(type="spell", src_sel="src-spell=stoneskin", econ="action", slot="4", target=f"pc:{torin}")
ok([x_["code"] for x_ in w] == ["material"] and "100 зм" in w[0]["text"] and "В инвентаре такого нет" in w[0]["text"], "нет бриллиантовой пыли — предупреждение")
x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, 'Бриллиант (100 зм)', 'treasure', 2, 0, '{}', 0, ?)",
  (elara, A.now()))
w = W(type="spell", src_sel="src-spell=stoneskin", econ="action", slot="4", target=f"pc:{torin}")
ok(w[0]["code"] == "material-ok" and w[0]["level"] == "info" and "спишется" in w[0]["text"], "есть «Бриллиант» — подсказка, спишется при записи")
act(type="spell", src_sel="src-spell=stoneskin", desc="Каменная кожа", econ="action", slot="4", effect="none", target=f"pc:{torin}")
ok(q("SELECT qty FROM items WHERE name LIKE 'Бриллиант%'")[0]["qty"] == 1 and "Бриллиант (100 зм) −1" in q("SELECT text FROM log_entries WHERE kind='action' ORDER BY id DESC")[0]["text"],
   "компонент списан при записи")

# компонент-монеты («Подарок болтуна», «Волшебная стрела Джима»): из кошелька героя, со сдачей
ok(RW.pay_coins({"gp": 1, "sp": 15}, 200) == {"pp": 0, "gp": 0, "ep": 0, "sp": 5, "cp": 0}, "2 зм: золотой и 10 серебряных")
ok(RW.pay_coins({"pp": 1}, 150) == {"pp": 0, "gp": 8, "ep": 0, "sp": 5, "cp": 0}, "1 зм 5 см с платиновой — сдача 8 зм 5 см")
ok(RW.pay_coins({"gp": 1, "sp": 5}, 200) is None, "1 зм 5 см — на 2 зм не хватает")
jmm = A.dnd_data.SPELLS_BY_ID["jims-magic-missile"]
ok(RW.coin_material(jmm, 1) == 1 and RW.coin_material(jmm, 3) == 3, "Стрела Джима: 1 зм и ещё 1 зм за круг ячейки выше первого")
ok(RW.coin_material(A.dnd_data.SPELLS_BY_ID["stoneskin"], 4) is None, "бриллиантовая пыль — не монеты")
x("UPDATE combatants SET econ='{}'")
d.update({"spell_ids": d["spell_ids"] + ["gift-of-gab", "jims-magic-missile"],
          "prepared_ids": d["prepared_ids"] + ["gift-of-gab", "jims-magic-missile"]})
x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), elara))
def purse(coins=None):
    cs = json.loads((q("SELECT data FROM character_state WHERE character_id=?", (elara,)) or [{"data": "{}"}])[0]["data"])
    if coins is None:
        return cs.get("coins") or {}
    cs["coins"] = coins
    x("INSERT OR REPLACE INTO character_state (character_id, data, updated_at) VALUES (?, ?, ?)", (elara, json.dumps(cs, ensure_ascii=False), A.now()))
purse({"gp": 1, "sp": 5})
w = W(type="spell", src_sel="src-spell=gift-of-gab", econ="reaction", slot="2")
ok([x_["code"] for x_ in w] == ["material"] and "монеты на 2 зм" in w[0]["text"] and "В кошельке столько нет" in w[0]["text"],
   "«Подарок болтуна» с 1 зм 5 см — предупреждение по кошельку, а не по инвентарю")
purse({"gp": 15})
w = W(type="spell", src_sel="src-spell=jims-magic-missile", econ="action", slot="3")
ok([x_["code"] for x_ in w] == ["material-ok"] and "монеты на 3 зм" in w[0]["text"] and "спишется" in w[0]["text"],
   "Стрела Джима ячейкой 3 — 3 зм, в кошельке хватает")
act(type="spell", src_sel="src-spell=jims-magic-missile", desc="Волшебная стрела Джима", econ="action", slot="3", effect="none")
ok(purse().get("gp") == 12 and "монеты −3 зм" in q("SELECT text FROM log_entries WHERE kind='action' ORDER BY id DESC")[0]["text"],
   "при записи из кошелька списано 3 зм")

# Контрзаклинание против высокого круга
w = W(type="spell", src_sel="src-spell=counterspell", econ="reaction", slot="3", cs_level="5")
ok(any(x_["code"] == "high-level" and "Сл 10 + 5 = 15" in x_["text"] for x_ in w), "«Контрзаклинание» ячейкой 3 против 5 круга — «проверка Сл 15»")
ok(not W(type="spell", src_sel="src-spell=counterspell", econ="reaction", slot="3", cs_level="3"), "тот же круг — без проверки")

# «не складывается»: «Благословение» уже на цели
st = json.loads((q("SELECT data FROM character_state WHERE character_id=?", (torin,)) or [{"data": "{}"}])[0]["data"])
st["marks"] = [{"id": "b1", "k": "die", "t": "Благословение (+к4)", "die": "к4", "conc": {"src": f"pc:{elara}", "spell": "Благословение"}}]
x("INSERT OR REPLACE INTO character_state (character_id, data, updated_at) VALUES (?, ?, ?)", (torin, json.dumps(st, ensure_ascii=False), A.now()))
cs = json.loads(q("SELECT data FROM character_state WHERE character_id=?", (elara,))[0]["data"])
cs["conc"] = {"spell": "Благословение", "rounds": 10}
x("UPDATE character_state SET data=? WHERE character_id=?", (json.dumps(cs, ensure_ascii=False), elara))
d.update({"spell_ids": d["spell_ids"] + ["bless"], "prepared_ids": d["prepared_ids"] + ["bless"], "class": "cleric"})
x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), elara))
w = W(type="spell", src_sel="src-spell=bless", econ="action", slot="1", target=f"pc:{torin}")
ok(any(x_["code"] == "stack" and "не складывается" in x_["text"] for x_ in w), "«Благословение» не складывается")

# доспех без владения
d.update({"class": "wizard"})
x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), elara))
x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, 'Латы', 'armor', 1, 65, ?, 0, ?)",
  (elara, json.dumps({"equipped": True, "armor_cat": "heavy", "ac": 18}), A.now()))
w = W(type="spell", src_sel="src-spell=fire-bolt", econ="action")
ok(any(x_["code"] == "armor" for x_ in w), "в латах без владения — предупреждение")
ok("доспех без владения" in pl2.get(f"/character/{elara}").get_data(as_text=True), "в листе заклинания — серые с причиной")
html = pl2.get(f"/campaign/{cid}/action?actor=pc:{elara}").get_data(as_text=True)
ok('id="rule-warns"' in html and "cs-level-field" in html, "в форме — место для предупреждений и «круг заклинания цели»")
print("ALL OK")
