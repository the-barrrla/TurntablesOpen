"""Скорость на время (turntables/speed_effects.py): заклинания, зелья и вещи из окна «Действие» — метка со скоростью и сроком;
конец концентрации и срока, варианты, круг ячейки, провал спасброска, «выключить», вещь с другими применениями."""
import json
import re

from common import *  # noqa: F401,F403
import seed  # noqa: F401  (Мастер gm, Торин — воин-дварф, Элара — волшебница-эльф)
from turntables import dnd_data as D
from turntables import marks as M
from turntables import speed_effects as SE
from turntables import speeds as S
from turntables import tracker as T

# ---------- данные ----------
for k, e in list(SE.SPELLS.items()) + list(SE.ITEMS.items()):
    for go in [e.get("go")] + [o[2].get("go") for o in e.get("opts") or []]:
        assert not go or S.split_go(go) == go.split(), f"{k}: непонятные знаки «{go}»"
    assert e.get("go") or e.get("spd") or e.get("haste") or any(o[2].get("go") for o in e.get("opts") or []) or k == "tashas-otherworldly-guise", k
ok(all(k in D.SPELLS_BY_ID for k in SE.SPELLS), "все заклинания есть в справочнике")
from turntables import inventory as I  # noqa: E402
ready = {x["id"] for x in json.load(open(os.path.join(os.path.dirname(A.__file__), "static", "equipment.json"), encoding="utf-8"))["gear"]} \
    if "gear" in json.load(open(os.path.join(os.path.dirname(A.__file__), "static", "equipment.json"), encoding="utf-8")) else set()
ok(all(k in I.MAGIC or k in ready or k in json.dumps(json.load(open(os.path.join(os.path.dirname(A.__file__), "static", "equipment.json"), encoding="utf-8")))
       for k in SE.ITEMS), "все вещи есть в справочнике")
ok(SE.HINTS["fly"][1] == "полёт 60 фт. на 10 минут, пока держится концентрация.", f"окно: {SE.HINTS['fly'][1]}")
ok(SE.item_use({"srd": "potion-flying"})["text"] == "Полёт — как ходьба, парите, на час.", SE.item_use({"srd": "potion-flying"})["text"])
ok(SE.HINTS["ray-of-frost"][1] == "при попадании — скорость −10 фт. до начала вашего следующего хода.", SE.HINTS["ray-of-frost"][1])
ok(SE.CHOICES["alter-self"][0] == ["swim", "Приспособиться к воде: плавание — как ходьба"], str(SE.CHOICES["alter-self"][0]))
ok(S.words("all:easy swim:free") == "труднопроходимая местность не замедляет, плавание без доплаты движением", S.words("all:easy swim:free"))

gm, cid = seed.gm, seed.cid
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]
TK, EK = f"pc:{torin}", f"pc:{elara}"
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin, elara],
                                         "enemies": json.dumps([{"enemy_pick": "Гоблин", "enemy_count": "1", "hp_mode": "std"}])})
rows = q("SELECT id, kind FROM combatants ORDER BY id")
gob = next(r["id"] for r in rows if r["kind"] == "enemy")
gm.post(f"/campaign/{cid}/combat/initiative", data=dict({f"ini_{r['id']}": str(20 - i) for i, r in enumerate(rows)}, csrf_token=gm.t))
pst = lambda chid=torin: T.normalize(json.loads((q("SELECT data FROM character_state WHERE character_id=?", (chid,)) or [{"data": "{}"}])[0]["data"]))
mark = lambda sp, chid=torin: next((m for m in pst(chid)["marks"] if m.get("sp") == sp), None)
log = lambda n=6: " | ".join(r["text"] for r in q("SELECT text FROM log_entries WHERE campaign_id=? ORDER BY id DESC LIMIT ?", (cid, n)))


def modes(key=TK):
    mv = gm.get(f"/campaign/{cid}/turn/panel?actor={key}").get_json()["econ"]["move"]
    return {m["k"]: m for m in mv["modes"] if not m["off"]}, mv


def act(kind, src, targets=(), actor=EK, effect="none", **kw):
    r = gm.post(f"/campaign/{cid}/action", data=dict({"csrf_token": gm.t, "actor": actor, "type": kind, "src_sel": f"src-{kind}={src}", "desc": str(src), "econ": "free",
                                                      "effect": effect, "amount": "", "target": list(targets)}, **kw))
    assert r.status_code == 302, f"{src}: {r.status_code}"


def spell(sp, *targets, **kw):
    if D.SPELLS_BY_ID[sp].get("concentration"):
        kw.setdefault("conc", "1")
        kw.setdefault("conc_spell", D.SPELLS_BY_ID[sp]["name"])
    act("spell", sp, targets, **kw)


walk = modes()[0]["walk"]["ft"]
# ---------- заклинания ----------
spell("fly", TK)
ok(mark("fly")["go"] == "fly:60" and modes()[0]["fly"]["ft"] == 60 and "Торин: «Полёт» — ещё 10 мин, полёт 60 фт." in log(), f"«Полёт» на союзника: {log(2)}")
ok(sum(m.get("sp") == "fly" for m in pst()["marks"]) == 1 and not mark("fly", elara), "метка одна и только на цели")
spell("spider-climb", TK)
ok("fly" not in modes()[0] and modes()[0]["climb"]["ft"] == walk and modes()[0]["climb"]["cost"] == 1, "новая концентрация — «Полёт» кончился, «Паук» действует")
spell("longstrider", TK)
ok(modes()[0]["walk"]["ft"] == walk + 10 == modes()[0]["climb"]["ft"], "«Скороход»: +10 и к лазанию «как ходьба»")
spell("gaseous-form", TK)
now = modes()[0]
ok(now["fly"]["ft"] == 20 and now["fly"]["hover"] and now["walk"]["ft"] == 0 and "Газообразная форма" in now["walk"]["why"], "газ: только полёт — 10 и «Скороход»")
ok(M.roll_flags(pst()["marks"], "sv:dex")[0], "и преимущество на спасброски")
spell("freedom-of-movement", TK)
ok(modes()[1]["easy"] and any("Свобода перемещения" in n for n in modes()[1]["notes"]), "«Свобода перемещения»: трудная местность не замедляет")
spell("alter-self", go_opt="swim")
ok(modes(EK)[0]["swim"]["cost"] == 1 and mark("alter-self", elara)["t"] == "Смена обличья: приспособиться к воде", "вариант: плавание")
spell("alter-self", go_opt="look")
ok(modes(EK)[0]["swim"]["cost"] == 2, "сменить внешность — плавания нет")
ok(SE.spec(SE.SPELLS["ashardalons-stride"], "", 2)["go"] == "walk:+30", "«Ашардалонова поступь» 5 круга: +20 и ещё 5 за круг")
spell("draconic-transformation", f"en:{gob}", effect="damage", amount="5")
ok(mark("draconic-transformation", elara) and modes(EK)[0]["fly"]["ft"] == 60, "«Драконоподобное превращение»: урон — врагу, крылья — себе")
with A.app.test_request_context():
    s = A.load_char_state(elara)
    next(m for m in s["marks"] if m.get("sp") == "draconic-transformation")["rounds"] = 4
    A.save_char_state(elara, s)
    A.get_db().commit()
spell("draconic-transformation", f"en:{gob}", effect="damage", amount="1", conc="", slot="")
ok(mark("draconic-transformation", elara)["rounds"] == 4, "повторное дыхание под своей концентрацией срок не продлевает")
gm.post(f"/character/{elara}/track", data=dict(csrf_token=gm.t, op="conc_end"), headers={"X-Requested-With": "fetch"})
spell("zephyr-strike", conc="", conc_spell="")
ok(mark("zephyr-strike", elara)["until"]["when"] == "end" and modes(EK)[0]["walk"]["ft"] >= 60, "«Удар Зефира»: +30 до конца хода")
en = lambda: T.normalize(json.loads(q("SELECT state FROM combatants WHERE id=?", (gob,))[0]["state"] or "{}"))
x("UPDATE combatants SET hp = 50, hp_max = 50 WHERE id = ?", (gob,))
spell("ray-of-frost", f"en:{gob}", effect="damage", amount="3")
ok(any(m.get("spd") == "-10" for m in en()["marks"]) and modes(f"en:{gob}")[0]["walk"]["ft"] == 20, "«Луч холода»: гоблин медленнее на 10 фт.")
spell("ray-of-frost", TK, effect="damage", amount="0")
ok(not mark("ray-of-frost"), "не ранил — не замедлил")
ok(SE.fail_mark("earthbind", EK, "Элара")["go"] == "fly:0" and SE.fail_mark("fly", EK, "Элара") is None, "«Узы земли» — только провалившим спасбросок")
spell("earthbind", f"en:{gob}", gs_on="1", gs_ab="str", gs_dc="30", cond="", effect="none")
gs = q("SELECT id, data FROM group_saves ORDER BY id DESC LIMIT 1") if q("SELECT 1 FROM sqlite_master WHERE name='group_saves'") else []
ok(gs and "fly:0" in gs[0]["data"], "спасбросок группы несёт метку")


with A.app.test_request_context():
    s = A.load_char_state(elara)
    s["conc"] = {"spell": "Замедление", "rounds": 10}
    A.save_char_state(elara, s)
    A.get_db().commit()
x("UPDATE combatants SET state = ? WHERE id = ?", (json.dumps(dict(en(), ac_effects=[{"key": "slow", "value": -2, "rounds": 10, "source": EK}]), ensure_ascii=False), gob))
ok(modes(f"en:{gob}")[0]["walk"]["ft"] == 10, "«Замедление» из эффектов КД: (30 − 10) пополам")
gm.post(f"/character/{elara}/track", data=dict(csrf_token=gm.t, op="conc_end"), headers={"X-Requested-With": "fetch"})
ok(modes(f"en:{gob}")[0]["walk"]["ft"] == 20, "концентрация кончилась — снова 20")


# ---------- вещи ----------
def thing(name, **data):
    return x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, ?, ?, 1, 1, ?, 0, ?)",
             (torin, name, "consumable" if "srd" in data else "magic", json.dumps(data, ensure_ascii=False), A.now()))


def use(iid, spend=False, **kw):
    act("item", iid, actor=TK, **dict({"use_item": iid, "use_n": "1"} if spend else {}, **kw))


potion, wings, boots, crown = thing("Зелье полёта", srd="potion-flying"), thing("Крылья полёта", mid="wings-of-flying", equipped=True), \
    thing("Сапоги скорости", mid="boots-of-speed", equipped=True), thing("Тиара кружащихся комет", mid="crown-of-whirling-comets", charges=6, charges_max=6)
speed_potion, secret = thing("Зелье скорости", srd="potion-speed"), thing("Странный пузырёк", srd="potion-climbing", unid=True)
page = re.sub(r"\\u([0-9a-f]{4})", lambda m_: chr(int(m_[1], 16)), gm.get(f"/campaign/{cid}/action?actor={TK}").get_data(as_text=True))
ok('id="item-go"' in page and "Полёт 60 фт. на час; повторное применение выключает." in page, "окно: что даст вещь")
ok(re.search(r"data-name=\"Странный пузырёк\"[^>]*", page) and "Лазание" not in re.search(r"data-name=\"Странный пузырёк\"[^>]*", page)[0], "неопознанное зелье себя не выдаёт")
gm.post(f"/character/{elara}/track", data=dict(csrf_token=gm.t, op="conc_end"), headers={"X-Requested-With": "fetch"})
base = modes()[0]["walk"]["ft"]
use(potion, True)
ok(modes()[0]["fly"]["ft"] == base and modes()[0]["fly"]["hover"] and mark("item:potion-flying")["mins"] == 60, "зелье выпито: полёт как ходьба, парит, на час")
use(wings)
ok(modes()[0]["fly"]["ft"] == 70, "крылья полёта: 60 и «Скороход»")
use(wings)
ok(not mark("item:wings-of-flying") and "«Крылья полёта» — выключено" in log(), "второй раз — крылья убраны")
use(boots)
ok(modes()[0]["walk"]["ft"] == base * 2, "сапоги скорости: ходьба вдвое быстрее")
use(boots)
use(crown, True)
ok(not mark("item:crown-of-whirling-comets"), "тиара без отметки «полёт» — только потраченный заряд")
use(crown, True, item_go="1")
ok(mark("item:crown-of-whirling-comets")["go"] == "fly:wh", "с отметкой — полёт")
use(speed_potion, True)
ok(modes()[0]["walk"]["ft"] == base * 2 and any(e["key"] == "haste" for e in pst()["ac_effects"]), "зелье скорости — «Ускорение» без концентрации")
use(secret, True)
ok(not mark("item:potion-climbing"), "неопознанное само ничего не включает: решает Мастер")


# ---------- вручную: эликсир, решение Мастера ----------
def hand(key=EK, c=gm, **kw):
    r = c.post(f"/campaign/{cid}/turn/move", data=dict({"csrf_token": c.t, "actor": key}, **kw), headers={"X-Requested-With": "fetch"})
    return r.status_code, r.get_json(silent=True) or {}


code, j = hand(op="give", kind="burrow", ft=10, mins=10)
ok(code == 200 and [m["ft"] for m in j["move"]["modes"] if m["k"] == "burrow"] == [10] and j["move"]["hand"][0]["t"].startswith("Копание 10 фт."), f"копание на 10 минут: {j['move']['hand']}")
ok("Элара: копание 10 фт., на 10 минут." in log(), f"запись в логе: {log(1)}")
before = modes(EK)[0]["walk"]["ft"]
hand(op="give", kind="walk", ft=10, mins=0)
ok(modes(EK)[0]["walk"]["ft"] == before + 10 and mark("hand:walk", elara)["until"]["when"] == "end", "к ходьбе +10 до конца хода")
hand(op="give", kind="burrow", ft=20, mins=60)
ok(sum(m.get("sp") == "hand:burrow" for m in pst(elara)["marks"]) == 1 and modes(EK)[0]["burrow"]["ft"] == 20, "повтор заменяет, а не складывает")
ok(hand(op="give", kind="burrow", ft=999, mins=10)[0] == 400 and hand(op="give", kind="teleport", ft=10, mins=10)[0] == 400, "лишнее не проходит")
ok(hand(op="drop", sp="hand:burrow")[0] == 200 and "burrow" not in modes(EK)[0] and hand(op="drop", sp="longstrider")[0] == 409, "убрать можно только своё")
pl = client("pl", create=False)
ok(hand(key=f"en:{gob}", c=pl, op="give", kind="fly", ft=30, mins=10)[0] in (302, 403), "игрок чужому скорость не даёт")
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "end"})
code, j = hand(op="give", kind="fly", ft=30, mins=60)
ok(code == 200 and not j["move"]["url"] and any(m["k"] == "fly" for m in j["move"]["modes"]), "и вне боя")
print("ALL OK")
