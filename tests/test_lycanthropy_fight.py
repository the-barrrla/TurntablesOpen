"""Ликантропия в бою: укус оборотня из бестиария, обычная сталь, «Снятие проклятия» и «Исполнение желаний», «Дикий облик», действие принявшего."""
import json

from common import *
import seed
from turntables import moon as MN

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = seed.cid
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
F = {"X-Requested-With": "fetch"}
d = json.loads(q("SELECT data FROM characters WHERE id=?", (torin,))[0]["data"])
d.update({"class": "druid", "subclass": "moon", "level": 5})
x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), torin))
mirra = seed.char("Мирра", q("SELECT id FROM users WHERE username='pl2'")[0]["id"], {"class": "wizard", "race": "human", "level": 18, "abilities_base": {"str": 10, "dex": 12, "con": 14, "int": 18, "wis": 12, "cha": 10},
                                                                                "spell_ids": ["remove-curse", "wish"], "prepared_ids": ["remove-curse", "wish"]})

# ---------- луна: счёт ----------
m = MN.config(json.dumps({"name": "Луна", "cycle": 30, "full": 100, "nights": 3, "warn": 3}))["moons"][0]          # прежняя запись: одна луна без списка
ok([d_ for d_ in range(90, 140) if MN.is_full(m, d_)] == [99, 100, 101, 129, 130, 131], "три ночи каждые 30 дней")
ok(MN.phase(m, 115) == 4 and MN.phase(m, 100) == 0 and MN.phase(dict(m, nights=1), 99) == 7 and MN.phase(dict(m, nights=1), 101) == 1, "новолуние посередине, рядом с полнолунием — не полнолуние")
ok(MN.night(100 * 1440 + 18 * 60) == 100 and MN.night(101 * 1440 + 5 * 60) == 100 and MN.night(101 * 1440 + 7 * 60) is None, "ночь с 18:00 до 6:00")
ok(MN.next_full(m, 101 * 1440 + 19 * 60) == 129 and MN.last_full(m, 102 * 1440 + 12 * 60) == 101, "следующая и прошлая ночь")
ok(all(MN.phase(MN.config(json.dumps({"cycle": c_, "full": 0}))["moons"][0], n) in range(8) for c_ in (4, 7, 29, 400) for n in range(-5, 410)) and not MN.config("")["moons"] and not MN.config("[1]")["moons"], "любой круг, пустая настройка")

x("UPDATE campaigns SET world_time = ? WHERE id = ?", (100 * 1440 + 12 * 60, cid))
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
names = {r_["id"]: r_["name"] for r_ in A.bestiary.SRD} if isinstance(A.bestiary.SRD, list) else {}
wolf, goblin = names["werewolf-wolf"], "Гоблин"
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin, mirra],
                                         "enemies": json.dumps([{"enemy_pick": n, "enemy_count": "1", "hp_mode": "std"} for n in (wolf, goblin)])})
en = {r_["monster"]: r_["id"] for r_ in q("SELECT id, monster FROM combatants WHERE kind='enemy'")}
were, gob = next(v for k, v in en.items() if "werewolf" in k), next(v for k, v in en.items() if "goblin" in k)


def post(c, url, **kw):
    return c.post(url, data=dict(kw, csrf_token=c.t), headers=F)


def hit(actor, target, dtype="колющий"):
    j = post(gm, f"/campaign/{cid}/attack/roll", actor=f"en:{actor}", target=f"pc:{target}", src="src-monster=1", d1="19", picked="1").get_json()
    gm.post(f"/campaign/{cid}/action", data={"csrf_token": gm.t, "actor": f"en:{actor}", "type": "attack", "src_sel": "src-monster=1", "desc": "Удар", "econ": "", "effect": "damage",
                                             "amount": "3", "dtype": dtype, "atk_id": str(j["id"]), "targets": f"pc:{target}", "target": f"pc:{target}"})


hints = lambda k: [json.loads(r_["data"]) for r_ in q("SELECT data FROM gm_hints WHERE kind = ? AND status = 'open'", (k,))]
party = lambda c=gm: c.get(f"/campaign/{cid}/party").get_data(as_text=True)
log = lambda c: c.get(f"/campaign/{cid}/log").get_data(as_text=True)
hp = lambda ch: json.loads(q("SELECT data FROM character_state WHERE character_id=?", (ch,))[0]["data"])["hp"]
aff = lambda: dict((r_ := q("SELECT * FROM afflictions WHERE kind = 'lyc' ORDER BY id DESC")[0]), d=json.loads(r_["data"]))
form = lambda aid, **kw: post(gm, f"/affliction/{aid}/lyc/form", see="all", **kw)

# ---------- укус ----------
hit(gob, torin, "рубящий")
ok(not hints("lyc-bite"), "гоблин проклятием не грозит")
hit(were, torin)
h = hints("lyc-bite")
ok(h and h[0]["ch"] == torin and h[0]["key"] == "wolf" and h[0]["dc"] == 12, f"укус — полоса: {h}")
ok("укус оборотня" in party() and "укус оборотня" not in party(pl) + log(pl), "полосу видит только Мастер")
hit(were, torin)
ok(len(hints("lyc-bite")) == 1, "второй укус — та же полоса")
r = post(gm, f"/campaign/{cid}/afflictions/lyc", lyc="wolf", hero=torin, how="ask", dc="12", src=wolf).get_json()
ok(r["ok"] and not hints("lyc-bite"), "спасбросок попросили — полоса ушла")
post(pl, pl.get("/live").get_json()["rolls"][0]["url"], die1="1")
post(gm, f"/campaign/{cid}/afflictions/save/{r['go'].split(':')[1]}", do="apply")
aid = aff()["id"]
hit(were, torin)
ok(not hints("lyc-bite"), "проклятому второй раз не предлагаем")

# ---------- сталь не берёт, а игрок не знает ----------
s = hints("lyc-steel")
ok(len(s) == 1 and "по книге этот удар не ранит" in party() and "не ранит" not in party(pl), f"полоса о стали: {s}")
was = hp(torin)
ok("Вернуть хитов" in gm.get(f"/campaign/{cid}/afflictions?view=lyc-sign:{aid}|steel").get_data(as_text=True), "форма с возвратом хитов")
ok(post(gm, f"/affliction/{aid}/lyc/signs", sign="steel", back="3").status_code == 200 and hp(torin) == was + 3 and not hints("lyc-steel"), "знак открыт, хиты вернулись")
hit(gob, torin, "рубящий")
ok(hp(torin) == was + 3, "теперь сталь не ранит и по расчёту")

# ---------- «Дикий облик» ----------
pl.post(f"/character/{torin}/shape", data={"csrf_token": pl.t, "ref": "srd:brown-bear", "mode": "wild"})
stt = lambda: json.loads(q("SELECT data FROM character_state WHERE character_id=?", (torin,))[0]["data"])
ok((stt()["form"] or {}).get("name") == "Бурый медведь", "друид стал медведем")
ok("Дикий облик" in gm.get(f"/campaign/{cid}/afflictions?view=lyc-form:{aid}|moon").get_data(as_text=True), "форма предупреждает о «Диком облике»")
ok(form(aid, form="beast", lead="self").status_code == 200 and stt()["form"] is None, "облик ликантропа прерывает «Дикий облик»")
pl.post(f"/character/{torin}/shape", data={"csrf_token": pl.t, "ref": "srd:brown-bear", "mode": "wild"})
ok(stt()["form"] is None, "и вместе они не бывают")
w = post(pl, f"/campaign/{cid}/action/check", actor=f"pc:{torin}", type="spell", src_sel="src-spell=entangle")
with A.app.test_request_context():
    A.g.user = dict(A.get_db().execute("SELECT * FROM users WHERE username = 'gm'").fetchone())
    from werkzeug.datastructures import MultiDict
    ok(any(i["code"] == "beast" for i in A.rule_warnings(cid, f"pc:{torin}", MultiDict({"type": "spell", "src_sel": "src-spell=entangle"}))), "зверь не говорит: заклинание со словами")
form(aid, do="man")

# ---------- принявший меняет облик действием ----------
post(gm, f"/affliction/{aid}/reveal", who=torin, tell_name="1")
post(gm, f"/affliction/{aid}/lyc/pact", stance="accept", lead="self", will="1")
row = q("SELECT id FROM combatants WHERE kind='pc' AND ref_id=?", (torin,))[0]["id"]
x("UPDATE combatants SET econ = '{}' WHERE id = ?", (row,))
items = pl.get(f"/campaign/{cid}/turn/panel?actor=pc:{torin}").get_json()["groups"]["action"]
mine = [i for i in items if i["name"].startswith("Облик: ")]
ok(len(mine) == 2 and mine[0]["post"]["form"] in ("beast", "hybrid"), f"панель хода: облики {mine}")
ok(post(pl, mine[0]["post"]["url"], form="hybrid").get_json()["ok"] and json.loads(q("SELECT econ FROM combatants WHERE id=?", (row,))[0]["econ"]).get("action"), "облик потратил действие")
ok(post(pl, mine[0]["post"]["url"], form="beast").status_code == 400, "второго действия нет")


# ---------- заклинания ----------
def cast(spell, to):
    n = q("SELECT MAX(id) m FROM log_entries")[0]["m"]
    r_ = pl2.post(f"/campaign/{cid}/action", data={"csrf_token": pl2.t, "actor": f"pc:{mirra}", "type": "spell", "desc": spell, "src_sel": f"src-spell={spell}", "src_spell": spell, "econ": "", "slot": "",
                                                   "effect": "none", "target": f"pc:{to}", "targets": f"pc:{to}"})
    ok(r_.status_code in (200, 302), f"{spell}: {r_.status_code}")
    return "\n".join(r_["text"] for r_ in q("SELECT text FROM log_entries WHERE id > ? AND gm_only = 0 ORDER BY id", (n,)))


clean = cast("remove-curse", mirra)
ok("если проклятие было, оно снято" in clean, f"ответ здоровому: {clean}")
cast("remove-curse", torin)
ok(aff()["stage"] == "cured" and aff()["d"]["form"] == "man", "«Снятие проклятия» вернуло и облик")
gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})
ok(aff()["stage"] in ("known", "cured"), "отмена не роняет")
if aff()["stage"] == "known":
    cast("remove-curse", torin)
post(gm, f"/campaign/{cid}/afflictions/lyc", lyc="rat", hero=torin, how="born")
t = cast("remove-curse", torin)
ok(aff()["stage"] == "hidden" and t.replace("Торин", "*").split("\n")[-1] == clean.replace("Мирра", "*").split("\n")[-1], f"врождённое держится, ответ прежний: {t}")
cast("wish", torin)
ok(hints("lyc-wish"), "желание: полоса Мастеру")
ok("желание может снять" in party() and "желание может снять" not in party(pl), "полосу видит только Мастер")
print("ALL OK")
