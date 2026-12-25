"""Напарники («Котёл Таши», глава 4): правила трёх классов, окно «Сделать напарником», права игрока и утечки, бой, отдых, уровень
через «На решение», отмена, сложность боя (turntables/sidekick_rules.py, sidekicks.py)."""
import json

from common import *
import seed

from turntables import bestiary as B
from turntables import dnd_data as D
from turntables import sidekick_rules as R

BEAST = {m["name"]: m for m in B.SRD}
GOB, WOLF, SCOUT = BEAST["Гоблин"], BEAST["Волк"], BEAST["Разведчик"]


def side(base, cls, lv=1, **kw):
    s = {"cls": cls, "lv": lv, "base": base, "role": "", "save": R.CLASSES[cls]["saves"][0], "skills": []}
    s.update(kw)
    return R.clean(s)


# ------------------------------------------------------------------ правила
ok(R.party_mean([3, 3, 4]) == 3 and R.party_mean([5]) == 5 and R.party_mean([]) == 1, "средний уровень отряда — вниз")
ok(R.fits(GOB) == "" and R.fits(BEAST["Огр"]) and R.fits(BEAST["Волк"]) == "", "опасность не выше 1/2")
ok(R.classes_for(WOLF) == ["warrior"] and set(R.classes_for(GOB)) == {"warrior", "expert", "caster"}, "без языка — только боец")
one, three = R.build(side(GOB, "expert")), R.build(side(GOB, "expert", 3))
die = R.hd_of(GOB)[1]
ok(one["hp"] == GOB["hp"] and one["dice"] == R.hd_of(GOB)[0], "1 уровень: хиты и кости хитов — как в статблоке")
ok(three["dice"] == one["dice"] + 2 and three["hp"] == one["hp"] + 2 * max(1, R.average(die) + three["mods"]["con"]), "со 2 уровня — по кости хитов")
ok([R.prof(i) for i in (1, 4, 5, 8, 9, 12, 13, 16, 17, 20)] == [2, 2, 3, 3, 4, 4, 5, 5, 6, 6], "бонус мастерства по уровню")
five = R.build(side(GOB, "expert", 5))
bow = lambda p, n: next(a["l"] for a in p["sb"]["actions"] if n in a["n"])
name = GOB["actions"][0]["n"]
was, now = (int(R.HIT.search(R.text_of(t)).group(2)) for t in (GOB["actions"][0], {"l": bow(five, name)}))
ok(now == was + 1, f"мастерство +3 в атаке статблока: {was} → {now}")
atk, dfn = R.build(side(GOB, "warrior", 1, role="attacker")), R.build(side(GOB, "warrior", 1, role="defender"))
ok(int(R.HIT.search(bow(atk, name)).group(2)) == was + 2 and int(R.HIT.search(bow(dfn, name)).group(2)) == was, "«Атакующий» — +2 к атаке, «Защитник» — нет")
ok([R.build(side(GOB, "warrior", i))["n_atk"] for i in (5, 6, 14, 15)] == [1, 2, 2, 3], "боец: вторая атака с 6, третья с 15")
ok([R.build(side(GOB, "warrior", i))["crit"] for i in (2, 3)] == [20, 19] and R.build(side(GOB, "warrior", 10))["ac"] == R.build(side(GOB, "warrior", 9))["ac"] + 1, "крит на 19 с 3, КД +1 с 10")
ex = R.build(side(GOB, "expert", 3, skills=["stealth", "perception", "insight", "deception", "medicine"], expert=["perception", "insight"]))
ok(ex["skills"]["insight"] == ex["mods"]["wis"] + 4 and ex["skills"]["medicine"] == ex["mods"]["wis"] + 2, "двойное мастерство эксперта")
mage = R.build(side(GOB, "caster", 5, role="mage", cantrips=["fire-bolt"], spells=["magic-missile"]))
ok(mage["magic"]["dc"] == 8 + 3 + mage["mods"]["int"] and mage["slots"] == [4, 2] and mage["mod"] == mage["mods"]["int"], "заклинатель: Сл, ячейки")
ok(not mage["potent"] and R.build(side(GOB, "caster", 6, role="mage"))["potent"], "«Могущественные заговоры» с 6")
ok({x["k"] for x in R.missing(side(GOB, "caster", 5, role="mage"))} == {"asi", "cantrips", "spells"}, "чего не хватает заклинателю 5 уровня")
bad = R.clean({"cls": "caster", "lv": 3, "role": "healer", "base": GOB, "save": "str", "skills": ["stealth", "medicine"], "cantrips": ["fire-bolt", "guidance"], "spells": ["wish", "cure-wounds"]})
ok(bad["cantrips"] == ["guidance"] and bad["spells"] == ["cure-wounds"] and "stealth" not in bad["skills"] and bad["save"] != "str", "чужое и слишком сильное отбрасывается")
n = 0
for m in B.SRD:
    if not R.fits(m):
        for cls in R.classes_for(m):
            for lv in (1, 7, 20):
                p = R.build(side(m, cls, lv, role=(R.CLASSES[cls]["roles"] or [("",)])[0][0]))
                n += 1
                ok(p["hp"] > 0 and p["ac"] > 4, f"{m['name']} {cls} {lv}")
print(f"собрано напарников из бестиария: {n}")
ok(n > 300, "мало существ")

# ------------------------------------------------------------------ окно
gm, pl, pl2 = seed.gm, client("pl", create=False), client("pl2", create=False)
cid, uid = seed.cid, seed.uid
nid = q("SELECT id FROM npcs WHERE name = 'Гоблин-проводник'")[0]["id"]
torin, elara = (q("SELECT id FROM characters WHERE name = ?", (n_,))[0]["id"] for n_ in ("Торин", "Элара"))
text = lambda c, url: c.get(url).get_data(as_text=True)
post = lambda c, url, **kw: c.post(url, data=dict(kw, csrf_token=c.t))
npc = lambda i=None: q("SELECT * FROM npcs WHERE id = ?", (i or nid,))[0]
data = lambda: json.loads(npc()["data"])
st_of = lambda i=None: json.loads((q("SELECT data FROM npc_state WHERE npc_id = ?", (i or nid,)) or [{"data": "{}"}])[0]["data"])
secret = "Тайна проводника: он шпион"
d0 = dict(data(), gm_notes=secret, personality="Скрытная черта характера")
x("UPDATE npcs SET data = ?, listed = 0, revealed = '[]' WHERE id = ?", (json.dumps(d0, ensure_ascii=False), nid))
ok("Сделать напарником" in text(gm, f"/npc/{nid}"), "кнопка у НПС")
h = text(gm, f"/pal/form?npc={nid}")
ok("Существо из бестиария" in h and "Взять в отряд" not in h, "без статблока окно просит существо")
ok("не выше 1/2" in text(gm, f"/pal/form?npc={nid}&pick=Огр"), "слишком сильное — с причиной")
h = text(gm, f"/pal/form?npc={nid}&pick=Гоблин")
ok("3, средний по отряду" in h and "Взять в отряд" in h and "pl (Торин)" in h and 'value="expert" checked' in h, "окно с числами")
ok(pl.get(f"/pal/form?npc={nid}").status_code in (302, 403) and post(pl, "/pal/make", npc=nid).status_code in (302, 403), "игроку окна нет")
h = text(gm, f"/pal/form?npc=999999") if False else ""
ok("Не говорит ни на одном языке" in text(gm, f"/pal/form?npc={nid}&pick=Волк"), "волку — только боец")
F = {"npc": nid, "pick": "Гоблин", "pick_was": "Гоблин", "ref": GOB["id"] if str(GOB["id"]).startswith("srd:") else "srd:" + str(GOB["id"]), "cls": "expert", "cls_was": "expert", "lv": "3", "lead": uid["pl"], "save": "dex",
     "skills": ["perception", "insight", "survival", "medicine", "deception"], "show": "1"}
few = post(gm, "/pal/make", **dict(F, skills=["insight"])).get_json()
ok(not few["ok"] and "Навыков выбрано 1, нужно 5" in few["error"], "не все навыки — окно говорит")
got = post(gm, "/pal/make", **F).get_json()
ok(got["ok"] and got["url"].endswith(f"/npc/{nid}/pal"), "взят в отряд")
row = npc()
ok(row["companion"] == 1 and row["listed"] == 1 and set(json.loads(row["revealed"])) == {"name", "portrait"} and data()["hp"] == str(three["hp"]), "НПС в отряде, имя и портрет открыты, хиты — напарника")
ok(any("Вы ведёте напарника" in t["text"] for t in q("SELECT text FROM toasts WHERE user_id = ?", (uid["pl"],))), "игроку — уведомление")

# ------------------------------------------------------------------ права и утечки
sheet = text(pl, f"/npc/{nid}/pal")
ok("Эксперт, 3 уровень" in sheet and "ведёте вы" in sheet and "Выживание" in sheet and "Хитрое действие" in sheet, "ведущий видит весь лист")
ok(secret not in sheet and "Скрытная черта" not in sheet and "шпион" not in text(pl, f"/npc/{nid}/pal/print") and "шпион" not in text(pl, f"/npc/{nid}/pal/block"), "тайн Мастера в листе нет")
ok(all(pl2.get(f"/npc/{nid}/pal{t}").status_code == 404 for t in ("", "/print", "/block")), "чужому игроку листа нет")
p1, p2 = text(pl, f"/campaign/{cid}/party"), text(pl2, f"/campaign/{cid}/party")
ok("Напарник, эксперт, 3 уровень · ведёте вы" in p1 and "Полный лист" in p1, "карточка у ведущего")
ok("Напарник · ведёт pl" in p2 and "эксперт, 3 уровень" not in p2 and "Полный лист" not in p2, "остальным — только кто ведёт")
ok("шпион" not in p1 + p2 + text(pl, f"/npc/{nid}") + text(pl2, f"/npc/{nid}"), "заметок Мастера нет нигде")
ok(all(post(pl, f"/npc/{nid}/pal/{t}").status_code in (302, 403) and npc()["sidekick"] for t in ("release", "lead", "revive")), "снять и переназначить может только Мастер")
ok(post(pl2, f"/npc/{nid}/track", op="damage", n="3").status_code in (403, 404) and st_of().get("hp") is None, "чужой игрок хитов не меняет")

# ------------------------------------------------------------------ сессия: ведущий действует сам
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
if not q("SELECT players_act FROM campaigns WHERE id = ?", (cid,))[0]["players_act"]:
    post(gm, f"/campaign/{cid}/players-act")
ok(post(pl, f"/npc/{nid}/track", op="damage", n="3").status_code in (200, 302) and st_of()["hp"] == three["hp"] - 3, "ведущий вносит урон")
ok(post(pl2, f"/npc/{nid}/track", op="damage", n="3").status_code in (403, 404) and st_of()["hp"] == three["hp"] - 3, "и в сессию чужой — нет")
h = text(pl, f"/campaign/{cid}/action?actor=npc:{nid}")
ok(name in h and "Гоблин-проводник" in h, "окно «Действие» за напарника")
ok(pl2.get(f"/campaign/{cid}/action?actor=npc:{nid}").status_code in (302, 403) or f'value="npc:{nid}" selected' not in text(pl2, f"/campaign/{cid}/action?actor=npc:{nid}"), "чужому его ход не дан")

# бой
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin, elara], "npc": [nid],
                                         "enemies": json.dumps([{"enemy_pick": "Огр", "enemy_count": "1", "hp_mode": "std"}])})
C = lambda: {r["kind"] + str(r["ref_id"] or ""): r for r in q("SELECT * FROM combatants")}
cb = C()
ogre = next(r for r in cb.values() if r["kind"] == "enemy")
live = pl.get(f"/live?campaign={cid}")
r = post(pl, f"/campaign/{cid}/combat/initiative", **{f"ini_{cb[f'npc{nid}']['id']}": "18"})
ok(C()[f"npc{nid}"]["initiative"] == 18, "инициативу напарника вписывает ведущий")
post(pl2, f"/campaign/{cid}/combat/initiative", **{f"ini_{cb[f'npc{nid}']['id']}": "3"})
ok(C()[f"npc{nid}"]["initiative"] == 18, "чужой игрок — нет")
post(gm, f"/campaign/{cid}/combat/initiative", **{f"ini_{cb[f'pc{torin}']['id']}": "12", f"ini_{cb[f'pc{elara}']['id']}": "9", f"ini_{ogre['id']}": "5"})
panel = pl.get(f"/campaign/{cid}/turn/panel?actor=npc:{nid}").get_json()
bonus = [i["name"] for i in panel["groups"]["bonus"]]
ok(bonus[:4] == ["Помощь", "Рывок", "Отход", "Засада"] or set(bonus) >= {"Помощь", "Рывок", "Отход", "Засада"}, f"бонусные действия эксперта: {bonus}")
ok(any(i["name"] == name for i in panel["groups"]["action"]) and any("Атака по возможности" in i["name"] for i in panel["groups"]["reaction"]), "атаки и реакция")
ok(pl2.get(f"/campaign/{cid}/turn/panel?actor=npc:{nid}").status_code == 403 or not (pl2.get(f"/campaign/{cid}/turn/panel?actor=npc:{nid}").get_json() or {}).get("groups"), "панели хода у чужого нет")


def act(c, actor, **kw):
    r_ = c.post(f"/campaign/{cid}/action", data=dict({"csrf_token": c.t, "actor": actor}, **kw), follow_redirects=False)
    ok(r_.status_code in (200, 302), f"действие: {r_.status_code}")
    return r_


ohp = lambda: q("SELECT hp FROM combatants WHERE id = ?", (ogre["id"],))[0]["hp"]
hst = lambda ch: json.loads(q("SELECT data FROM character_state WHERE character_id = ?", (ch,))[0]["data"])
econ = lambda k=None: json.loads(C()[k or f"npc{nid}"]["econ"] or "{}")
O = f"en:{ogre['id']}"
act(pl, f"npc:{nid}", type="common", common="help", help_ally=f"pc:{torin}", help_vs=O, econ="bonus", desc="Помощь")
ok([m["k"] for m in hst(torin)["marks"]] == ["help"], "«Помощь» бонусным действием: у Торина преимущество")
ok(econ().get("bonus") and not econ().get("action"), "потрачено бонусное, а не действие")
roll = lambda c, d1, **kw: c.post(f"/campaign/{cid}/attack/roll", data=dict({"csrf_token": c.t, "actor": f"npc:{nid}", "target": O, "src": "src-monster=1", "d1": str(d1)}, **kw)).get_json()
r = roll(pl, 19)
ok(r and r.get("ok") is not False and r.get("hit") is not False and not r.get("crit"), f"бросок атаки: {r}")
ok(roll(pl, 20).get("crit"), "крит на 20")
h0 = ohp()
act(pl, f"npc:{nid}", type="attack", src_sel="src-monster=1", desc=name, econ="action", effect="damage", amount="5", dtype="рубящий", target=O)
ok(ohp() == h0 - 5 and econ().get("action"), "атака снимает хиты, действие потрачено")
ok(pl2.post(f"/campaign/{cid}/action", data={"csrf_token": pl2.t, "actor": f"npc:{nid}", "type": "attack", "desc": "x", "econ": "free", "effect": "damage", "amount": "5", "target": O}).status_code and ohp() == h0 - 5, "чужой за напарника не бьёт")

# упал: без сознания и спасброски от смерти, как у героя
act(gm, O, type="attack", desc="Палица", econ="action", effect="damage", amount=str(three["hp"] - 3), dtype="дробящий", target=f"npc:{nid}")
st = st_of()
ok(st["hp"] == 0 and st["death"] == {"s": 0, "f": 0} and "unconscious" in {c["key"] for c in st["conditions"]}, "0 хитов: без сознания, не погиб")
ok("Без сознания" in text(pl, f"/npc/{nid}/pal"), "на листе видно")
post(pl, f"/npc/{nid}/track", op="death", n="", kind="f", v="1")
tv = text(gm, "/tv")
act(gm, O, type="attack", desc="Палица", econ="free", effect="damage", amount="1", dtype="дробящий", target=f"npc:{nid}")
ok(st_of()["death"]["f"] >= 1, "урон лежачему — провал")
ok(any(r_["ref_id"] == nid for r_ in C().values() if r_["kind"] == "npc"), "из боя не вылетает")
post(pl, f"/npc/{nid}/track", op="heal", n="6")
ok(st_of()["hp"] == 6 and not st_of()["conditions"], "лечение поднимает")
ok(post(pl, f"/campaign/{cid}/turn/end", cb=C()[f"npc{nid}"]["id"]).status_code in (200, 302) and q("SELECT turn FROM combats")[0]["turn"] == 1, "ход напарника кончает ведущий")
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "end"})

# ------------------------------------------------------------------ чья очередь: настройка кампании
rules = lambda **kw: post(gm, f"/campaign/{cid}/edit", **kw)


def set_rule(on=True, turn="own"):
    v = json.loads(q("SELECT party_rules FROM campaigns WHERE id = ?", (cid,))[0]["party_rules"] or "{}")
    x("UPDATE campaigns SET party_rules = ? WHERE id = ?", (json.dumps(dict(v, pals={"on": on, "turn": turn})), cid))


def fight(**kw):
    gm.post(f"/campaign/{cid}/combat", data=dict({"csrf_token": gm.t, "action": "start", "pc": [torin, elara], "npc": [nid], "enemies": json.dumps([{"enemy_pick": "Огр", "enemy_count": "1", "hp_mode": "std"}])}, **kw))
    c_ = C()
    en = next(r_ for r_ in c_.values() if r_["kind"] == "enemy")
    post(gm, f"/campaign/{cid}/combat/initiative", **{f"ini_{c_[f'pc{torin}']['id']}": "15", f"ini_{c_[f'pc{elara}']['id']}": "9", f"ini_{en['id']}": "12"})
    with A.app.test_request_context():
        rows = [r_["name"] for r_ in A.combat_order_rows(A.get_db().execute("SELECT * FROM combatants").fetchall())]
    got_ = C()
    gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "end"})
    return rows, got_


set_rule(turn="after")
order, c_ = fight()
ok(c_[f"npc{nid}"]["initiative"] == 15 and order.index("Гоблин-проводник") == order.index("Торин") + 1, f"сразу после своего игрока: {order}")
set_rule(turn="ask")
ok("Сразу после своего игрока" in text(gm, f"/campaign/{cid}/party"), "«выбирать в начале боя»: выбор в окне")
order, c_ = fight(pals_turn="after")
ok(order.index("Гоблин-проводник") == order.index("Торин") + 1, "выбрано «после игрока»")
ok(fight(pals_turn="own")[1][f"npc{nid}"]["initiative"] is None, "выбрано «своя инициатива»")
set_rule()

# ------------------------------------------------------------------ сложность встречи
e = json.dumps([{"enemy_pick": "Огр", "enemy_count": "1", "hp_mode": "std"}])
url = f"/campaign/{cid}/encounter?enemies={e}&pc={torin},{elara}"
a_, b_ = gm.get(url).get_json(), gm.get(url + f"&npc={nid}").get_json()
ok(a_["thresholds"] != b_["thresholds"], f"напарник считается за персонажа: {a_['thresholds']} → {b_['thresholds']}")

# ------------------------------------------------------------------ отдых
post(pl, f"/npc/{nid}/track", op="damage", n="4")
hp = st_of()["hp"]
post(gm, f"/campaign/{cid}/rest", kind="short", pc=[torin, elara], pals_form="1", pal=[nid])
ok(f"/npc/{nid}/pal/hd" in text(pl, f"/npc/{nid}/pal"), "короткий отдых: кости хитов тратит ведущий")
ok(post(pl2, f"/npc/{nid}/pal/hd", value="3").status_code == 404 and st_of()["hp"] == hp, "чужой — нет")
post(pl, f"/npc/{nid}/pal/hd", value="99")
ok(st_of()["hp"] == hp and st_of()["hd_used"] == 0, "больше грани не бывает")
post(pl, f"/npc/{nid}/pal/hd", value="3")
ok(st_of()["hp"] == min(three["hp"], hp + max(0, 3 + three["mods"]["con"])) and st_of()["hd_used"] == 1, "кость хитов вылечила")
heroes = lambda c: json.dumps(c.get(f"/live?cid={cid}").get_json(), ensure_ascii=False)      # noqa: E731
ok('"pals": [{' in heroes(pl) and '"pals": [{' not in heroes(pl2), "сцена «Привал»: кости напарника — только у ведущего")
r = pl.post(f"/npc/{nid}/pal/hd", data={"csrf_token": pl.t, "value": "1", "from": "scene"}, headers={"X-Requested-With": "fetch"}).get_json()
ok(r["ok"] and r["left"] == three["dice"] - 2 and st_of()["hd_used"] == 2, f"кость потрачена прямо из сцены: {r}")
ok(not pl.post(f"/npc/{nid}/pal/hd", data={"csrf_token": pl.t, "value": "9", "from": "scene"}, headers={"X-Requested-With": "fetch"}).get_json()["ok"], "больше грани — отказ, а не страница")
rid = q("SELECT id FROM rests ORDER BY id DESC")[0]["id"]
post(gm, f"/rest/{rid}/close")
ok(f"/npc/{nid}/pal/hd" not in text(pl, f"/npc/{nid}/pal"), "отдых кончился")
post(gm, f"/campaign/{cid}/rest", kind="long", night="calm", pc=[torin, elara], pals_form="1", pal=[nid])
ok(st_of()["hp"] in (None, three["hp"]) and st_of()["hd_used"] == 0, "долгий отдых: полные хиты, кости вернулись")
logs = lambda c: text(c, f"/campaign/{cid}/party")
post(pl, f"/npc/{nid}/track", op="damage", n="5")
post(gm, f"/campaign/{cid}/rest", kind="long", night="calm", pc=[torin, elara], pals_form="1")
ok(st_of()["hp"] == three["hp"] - 5, "не отметили — не отдыхал")

# ------------------------------------------------------------------ уровень: игрок выбирает, Мастер подтверждает
h = text(pl, f"/npc/{nid}/pal")
ok("Осталось выбрать" in h and "Двойное мастерство" in h, "долг 3 уровня: двойное мастерство")
post(pl, f"/npc/{nid}/pal/up", has_expert="1", expert=["perception"])
ok(not q("SELECT 1 FROM rulings WHERE kind = 'pal'"), "выбрано не всё — не отправляется")
post(pl, f"/npc/{nid}/pal/up", has_expert="1", expert=["perception", "insight"])
r = q("SELECT * FROM rulings WHERE kind = 'pal'")[-1]
ok(r["status"] == "pending" and json.loads(npc()["sidekick"])["expert"] == [] and "Ждёт Мастера" in text(pl, f"/npc/{nid}/pal"), "вопрос у Мастера, лист прежний")
h = text(gm, "/rulings")
ok("Гоблин-проводник" in h and "двойное мастерство: Восприятие, Проницательность" in h, "Мастер видит, что выбрано")
post(pl, f"/npc/{nid}/pal/withdraw")
ok(q("SELECT status FROM rulings WHERE id = ?", (r["id"],))[0]["status"] == "withdrawn" and "Осталось выбрать" in text(pl, f"/npc/{nid}/pal"), "игрок отозвал")
post(pl, f"/npc/{nid}/pal/up", has_expert="1", expert=["perception", "insight"])
r = q("SELECT * FROM rulings WHERE kind = 'pal'")[-1]
ok(post(pl, f"/rulings/{r['id']}/decide", action="accept").status_code in (302, 403) and json.loads(npc()["sidekick"])["expert"] == [], "сам себе не подтверждает")
post(gm, f"/rulings/{r['id']}/decide", action="accept")
ok(json.loads(npc()["sidekick"])["expert"] == ["insight", "perception"] or set(json.loads(npc()["sidekick"])["expert"]) == {"insight", "perception"}, "принято — записано")
for ch in (torin, elara):
    dd = json.loads(q("SELECT data FROM characters WHERE id = ?", (ch,))[0]["data"])
    x("UPDATE characters SET data = ? WHERE id = ?", (json.dumps(dict(dd, level=4), ensure_ascii=False), ch))
h = text(pl, f"/npc/{nid}/pal")
ok("4 уровень" in h and "Кость хитов к" in h and "+1 к характеристике" in h, "отряд вырос — напарнику предлагают 4 уровень")
hp = st_of()["hp"]
post(pl, f"/npc/{nid}/pal/up", hd_4="5", asi_4_1="dex", asi_4_2="dex")
r = q("SELECT * FROM rulings WHERE kind = 'pal'")[-1]
post(gm, f"/rulings/{r['id']}/decide", action="reject")
ok(json.loads(npc()["sidekick"])["lv"] == 3 and "Ждёт Мастера" not in text(pl, f"/npc/{nid}/pal"), "отклонено — уровень прежний, можно выбрать заново")
post(pl, f"/npc/{nid}/pal/up", hd_4="5", asi_4_1="dex", asi_4_2="dex")
post(gm, f"/rulings/{q('SELECT MAX(id) AS i FROM rulings')[0]['i']}/decide", action="accept")
s = json.loads(npc()["sidekick"])
four = R.build(s)
ok(s["lv"] == 4 and s["hd"]["4"] == 5 and four["ab"][1] == GOB["ab"][1] + 2 and st_of()["hp"] == hp + four["hp"] - three["hp"], "4 уровень: кость, Ловкость +2, хиты выросли")
lid = q("SELECT id FROM log_entries WHERE undo IS NOT NULL AND undo != '' ORDER BY id DESC LIMIT 1")[0]["id"]
post(gm, f"/campaign/{cid}/undo", id=lid)
ok(json.loads(npc()["sidekick"])["lv"] == 3 and data()["hp"] == str(three["hp"]), "отмена возвращает уровень")

# ------------------------------------------------------------------ дорога: дело в пути даёт ведущий
with A.app.test_request_context():
    ok(A.pal_of(A.get_db().execute("SELECT * FROM npcs WHERE id = ?", (nid,)).fetchone())["lead"] == uid["pl"], "ведёт pl")

# ------------------------------------------------------------------ выключено; больше не напарник
set_rule(on=False)
ok(pl.get(f"/npc/{nid}/pal").status_code == 404 and "Сделать напарником" not in text(gm, f"/npc/{nid}") and gm.get("/pal/form?npc=%d" % nid).status_code == 404, "выключено в кампании — обычный НПС")
ok("ведёте вы" not in text(pl, f"/campaign/{cid}/party") and post(pl, f"/npc/{nid}/track", op="heal", n="1").status_code in (403, 404), "и прав у игрока нет")
set_rule()
ok("ведёте вы" in text(pl, f"/npc/{nid}/pal"), "включили — всё на месте")
post(gm, f"/npc/{nid}/pal/release")
ok(npc()["sidekick"] == "" and data()["hp"] == "7" and "pal_pp" not in data() and pl.get(f"/npc/{nid}/pal").status_code == 404, "больше не напарник: прежние хиты")

# ------------------------------------------------------------------ заклинатель и боец из бестиария
F2 = dict(F, npc="", name="Искра", campaign=cid, cls="caster", cls_was="caster", role="mage", save="int", skills=["arcana", "history"], lead=uid["pl2"], show="")
got = post(gm, "/pal/make", **{k: v for k, v in F2.items() if v != ""}).get_json()
ok(got["ok"], f"напарник прямо из бестиария: {got}")
mid = q("SELECT id FROM npcs WHERE name = 'Искра'")[0]["id"]
ok(npc(mid)["companion"] == 1 and npc(mid)["listed"] == 0, "новый НПС, столу не открыт")
ok("Искра" not in text(pl, f"/campaign/{cid}/party") and "Искра" in text(pl2, f"/campaign/{cid}/party"), "скрытого видит только ведущий")
h = text(pl2, f"/npc/{mid}/pal")
ok("Заговоры" in h and "0 из 3" in h, "заклинания выбирает игрок")
post(pl2, f"/npc/{mid}/pal/up", has_cantrips="1", cantrips=["fire-bolt", "light", "mage-hand"], has_spells="1", spells=["magic-missile", "shield", "mage-armor"], asi_4_1="int", asi_4_2="int", hd_4="4")
post(gm, f"/rulings/{q('SELECT MAX(id) AS i FROM rulings')[0]['i']}/decide", action="accept")
s = json.loads(npc(mid)["sidekick"])
ok(s["lv"] == 4 and len(s["cantrips"]) == len(s["spells"]) == 3 and not R.missing(s), "заклинания и уровень записаны одним решением")
ok("Волшебная стрела" in text(pl2, f"/npc/{mid}/pal") and "Волшебная стрела" in text(pl2, f"/npc/{mid}/pal/print"), "заклинания на листе и в печати")
h = text(pl2, f"/campaign/{cid}/action?actor=npc:{mid}")
ok("Огненный снаряд" in h and "Волшебная стрела" in h, "заклинания в окне «Действие»")
act(pl2, f"npc:{mid}", type="spell", src_sel="src-spell=shield", slot="1", desc="Щит", econ="action", target=f"npc:{mid}")
used = st_of(mid).get("slots_used") or {}
ok(used.get("1") == 1, f"ячейка напарника потрачена: {used}")
ok(pl.post(f"/campaign/{cid}/action", data={"csrf_token": pl.t, "actor": f"npc:{mid}", "type": "spell", "src_sel": "src-spell=shield", "slot": "1", "desc": "Щит", "econ": "free"}).status_code and st_of(mid)["slots_used"].get("1") == 1, "чужой его ячейки не тратит")
ok(pl.get(f"/npc/{mid}/pal").status_code == 404, "и тут чужому листа нет")
post(gm, f"/npc/{mid}/delete")
ok(not q("SELECT 1 FROM npcs WHERE id = ?", (mid,)), "удаление НПС-напарника")
print("ALL OK")
