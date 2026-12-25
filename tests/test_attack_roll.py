"""Раздел 23: окно броска атаки (1.7), автоматический крит (1.29), преимущество и помеха со списком причин (1.8).

Игрок вписывает к20 — сайт складывает с бонусом и сравнивает с КД; игрок видит только «Попадание» или «Промах»,
Мастер — расчёт (и каждую попытку строкой лога только для себя). Запись действия с броском сама ставит цель, урон и крит."""
import json

from common import *
import seed  # noqa: F401

from turntables import bestiary
from turntables import combat_rules as CR
from turntables import marks as M
from turntables import tracker

# ---------- правила без базы ----------
p = CR.parse_monster_attack("Рукопашная атака оружием: +14 к попаданию, досягаемость 10 фт., одна цель. Попадание: Колющий урон 19 (2к10 + 8) плюс урон огнём 7 (2к6).")
ok(p["bonus"] == 14 and p["melee"] and not p["ranged"] and p["reach"] == 10 and p["dmg"] == "2к10+8" and p["dtype"] == "колющий"
   and p["extra"] == [{"dice": "2к6", "dtype": "огонь"}], "строка атаки существа: бонус, досягаемость, урон и дополнительный урон по видам")
# удар без костей: раньше сайт брал первые кости в строке, а то и вовсе ничего
flat = {k: CR.parse_monster_attack(bestiary.SRD_BY_ID[k]["actions"][0]["l"]) for k in ("raven", "cat", "spider", "homunculus", "flying-snake")}
ok({k: (v["dmg"], v["dtype"], [e["dice"] for e in v["extra"]]) for k, v in flat.items()} == {"raven": ("1", "колющий", []), "cat": ("1", "рубящий", []), "spider": ("1", "колющий", ["1к4"]),
   "homunculus": ("1", "колющий", []), "flying-snake": ("1", "колющий", ["3к4"])}, "ворон, кошка, паук, гомункул, летучая змея: 1 урона, яд — добавкой")
p = CR.parse_monster_attack("Рукопашная или дальнобойная атака оружием: +3 к попаданию, досягаемость 5 фт. или дистанция 20/60 фт., одна цель. "
                            "Попадание: 4 (1к6 + 1) колющего урона плюс 7 (2к6) урона ядом.")
ok(p["both"] and p["extra"][0]["dtype"] == "яд", "рукопашная или дальнобойная; «плюс 7 (2к6) урона ядом» — яд")
p = CR.parse_monster_attack("Рукопашная атака оружием: +4 к попаданию, досягаемость 5 фт., одна цель. Попадание: 4 (1к4 + 2) колющего урона. "
                            "Если цель — существо, она должна преуспеть в спасброске Телосложения Сл 10, иначе заболеет. Пока болезнь не вылечена, "
                            "цель не может восстанавливать хиты кроме как магией, и максимум её хитов уменьшается на 3 (1к6) каждые 24 часа.")
ok(p["dmg"] == "1к4+2" and p["extra"] == [], "болезнь «максимум хитов уменьшается на 3 (1к6)» — не урон укуса")
ok(CR.parse_monster_attack("Рукопашная атака оружием: +5 к попаданию, досягаемость 5 фт., одна цель. Попадание: Колющий урон 5 (1к4 + 3), "
                           "и кровопийца прикрепляется к цели. … цель теряет 5 (1к4 + 3) хитов из-за потери крови.")["extra"] == [],
   "«теряет 5 (1к4 + 3) хитов» — тоже не урон удара")
p = CR.parse_monster_attack("Рукопашная атака оружием: +6 к попаданию, досягаемость 5 фт., одна цель. Попадание: 6 (1к8 + 2) рубящего урона, "
                            "или 7 (1к10 + 2) рубящего урона двумя руками плюс 22 (5к8) урона психической энергией.")
ok(p["dmg"] == "1к8+2" and p["alt"] == [{"dice": "1к10+2", "dtype": "рубящий"}] and p["extra"] == [{"dice": "5к8", "dtype": "психический"}],
   "«или 7 (1к10 + 2) двумя руками» — вместо основного урона, а не вдобавок")
ok(CR.crit_dice("1к8+4") == "2к8+4" and CR.crit_dice("2к6 + 1к8 + 3") == "4к6 + 2к8 + 3", "крит удваивает кости, модификатор — нет")
r = CR.roll_attack(2, 17, "adv", 5, 15)
ok(r["d"] == 17 and r["total"] == 22 and r["hit"] and not r["crit"], "преимущество: берётся больший к20")
ok(CR.roll_attack(2, 17, "dis", 5, 15)["d"] == 2 and not CR.roll_attack(2, 17, "dis", 5, 15)["hit"], "помеха: берётся меньший")
ok(not CR.roll_attack(1, None, "normal", 30, 5)["hit"] and CR.roll_attack(20, None, "normal", -5, 30)["crit"], "натуральная 1 — промах, натуральная 20 — крит")
ok(CR.roll_attack(19, None, "normal", 0, 30, crit_from=19)["crit"] and not CR.roll_attack(18, None, "normal", 0, 30, crit_from=19)["hit"],
   "крит 19–20 у Чемпиона")
ok(CR.roll_attack(8, None, "normal", 5, 12, auto=True)["crit"] and not CR.roll_attack(3, None, "normal", 5, 12, auto=True)["hit"],
   "автоматический крит — только при попадании")
rs = CR.attack_reasons({"poisoned"}, 0, {"prone"}, True, False)
ok({x["id"] for x in rs} == {"a-poisoned", "t-prone"} and CR.mode_of(rs)[0] == "normal" and "и преимущество, и помеха" in CR.mode_of(rs)[1],
   "▲ и ▼ вместе — обычный бросок")
ok(CR.mode_of(rs, {"t-prone"})[0] == "adv", "снятая галочка убирает причину")
rs = CR.attack_reasons(set(), 0, {"prone"}, False, True)
ok(next(x for x in rs if x["id"] == "t-prone")["side"] == "dis" and any(x["id"] == "long" and not x["on"] for x in rs),
   "по лежащей — дальнобойная с помехой; «дальняя дистанция» — галочка без отметки")
ok(CR.auto_crit({"paralyzed"}, True)[0] and not CR.auto_crit({"paralyzed"}, False)[0] and not CR.auto_crit({"unconscious"}, True, ft=10)[0],
   "автокрит: парализован или без сознания, рукопашная в 5 фт.")
st = tracker.normalize({})
M.add(st, "help", "Помощь", src="pc:2", src_name="Элара", vs="en:1", uses=1)
st = tracker.normalize(json.loads(json.dumps(st)))
ok(len(st["marks"]) == 1 and st["marks"][0]["vs"] == "en:1", "метки переживают сохранение состояния")
rs = CR.attack_reasons(set(), 0, set(), True, False, st["marks"], [], "en:1")
ok(any(x["id"].startswith("help-") and x["side"] == "adv" and "Элара" in x["text"] for x in rs), "Помощь союзника — причина преимущества")

# ---------- в бою ----------
gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
sword = x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, 'Длинный меч', 'weapon', 1, 3, ?, 0, ?)",
          (torin, json.dumps({"equipped": True, "srd": "longsword", "damage": "1к8", "dtype": "рубящий", "props": ["versatile"], "versatile": "1к10"},
                             ensure_ascii=False), A.now()))
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin],
                                         "enemies": json.dumps([{"enemy_pick": "Гоблин", "enemy_count": "2", "hp_mode": "std"}])})
g1, g2 = [r["id"] for r in q("SELECT id FROM combatants WHERE kind='enemy' ORDER BY id")]
gac = q("SELECT ac FROM combatants WHERE id=?", (g1,))[0]["ac"]
A_ = f"/campaign/{cid}/attack"


def info(c, target, src=f"src-weapon={sword}"):
    return c.get(f"{A_}/info?actor=pc:{torin}&target={target}&src={src}").get_json()


def roll(c, target, **kw):
    d = {"csrf_token": c.t, "actor": f"pc:{torin}", "target": target, "src": f"src-weapon={sword}"}
    d.update(kw)
    return c.post(f"{A_}/roll", data=d).get_json()


ip, ig = info(pl, f"en:{g1}"), info(gm, f"en:{g1}")
ok(ip["ok"] and ip["bonus"] == ig["bonus"] and "1к8" in ip["dmg"] and "ac" not in ip and ig["ac"] == gac,
   "сведения об атаке: бонус и урон — всем, КД цели — только Мастеру")
ok(pl.get(f"{A_}/info?actor=pc:{torin}&target=en:{g1}&src=src-weapon=99999").status_code == 400, "чужое оружие — нет")
bonus = ip["bonus"]
need = gac - bonus                                   # сколько нужно выбросить на к20, чтобы попасть
j = roll(pl, f"en:{g1}", d1=str(max(2, need)))
ok(j["ok"] and j["hit"] and not j["crit"] and "gm" not in j and j["text"].endswith("попадание"), "игрок видит «попадание» — без КД и расчёта")
gm_log = q("SELECT text, gm_only FROM log_entries WHERE text LIKE '🎯%' ORDER BY id DESC")[0]
ok(gm_log["gm_only"] and f"против КД {gac}" in gm_log["text"], "Мастер видит расчёт строкой лога только для себя")
hp0 = q("SELECT hp FROM combatants WHERE id=?", (g1,))[0]["hp"]
r = pl.post(f"/campaign/{cid}/action", data={"csrf_token": pl.t, "actor": f"pc:{torin}", "type": "attack", "src_sel": f"src-weapon={sword}",
                                            "desc": "Удар: Длинный меч", "econ": "action", "effect": "damage", "amount": "3", "dtype": "рубящий",
                                            "atk_id": str(j["id"])})
ok(r.status_code == 302 and q("SELECT hp FROM combatants WHERE id=?", (g1,))[0]["hp"] == hp0 - 3, "запись действия с броском: цель отмечена сама, урон прошёл")
line = q("SELECT text FROM log_entries WHERE kind='action' ORDER BY id DESC")[0]["text"]
ok("Гоблин 1: попадание — 3" in line and str(gac) not in line.split("→")[1], f"в общем логе — «попадание», без КД: {line}")
ok(pl.post(f"/campaign/{cid}/action", data={"csrf_token": pl.t, "actor": f"pc:{torin}", "type": "attack", "effect": "damage", "amount": "3",
                                           "target": f"en:{g2}", "atk_id": str(j["id"])}).status_code == 302
   and "попадание" not in q("SELECT text FROM log_entries WHERE kind='action' ORDER BY id DESC")[0]["text"], "бросок используется один раз")

j = roll(pl, f"en:{g2}", d1="1")
ok(j["ok"] and not j["hit"] and j["nat1"], "натуральная 1 — промах")
hp2 = q("SELECT hp FROM combatants WHERE id=?", (g2,))[0]["hp"]
pl.post(f"/campaign/{cid}/action", data={"csrf_token": pl.t, "actor": f"pc:{torin}", "type": "attack", "effect": "damage", "amount": "5",
                                        "target": f"en:{g2}", "atk_id": str(j["id"])})
ok(q("SELECT hp FROM combatants WHERE id=?", (g2,))[0]["hp"] == hp2 and "Гоблин 2: промах (натуральная 1)" in q("SELECT text FROM log_entries WHERE kind='action' ORDER BY id DESC")[0]["text"],
   "промах: урон не проходит, в логе «промах»")

j = roll(pl, f"en:{g2}", d1="20")
ok(j["crit"] and "Удвойте кости" in j["dmg"] and "2к8" in j["dmg"], "натуральная 20 — крит и подсказка «удвойте кости»")
ok(roll(pl, f"en:{g2}", d1="25").get("ok") is False and roll(pl, f"en:{g2}", d1="").get("ok") is False, "к20 — от 1 до 20")

# состояния цели: лежит ничком → преимущество; парализован → автокрит
sub = json.loads(q("SELECT state FROM combatants WHERE id=?", (g2,))[0]["state"] or "{}")
sub["conditions"] = [{"key": "prone", "rounds": None}]
x("UPDATE combatants SET state=? WHERE id=?", (json.dumps(sub), g2))
i2 = info(pl, f"en:{g2}")
ok(any(r_["id"] == "t-prone" and r_["side"] == "adv" and r_["on"] for r_ in i2["reasons"]), "цель ничком — ▲ рукопашной с галочкой")
ok(roll(pl, f"en:{g2}", d1="10").get("error", "").startswith("Бросьте два к20"), "при преимуществе нужны два к20")
j = roll(pl, f"en:{g2}", d1="2", d2="19", picked="1", on="t-prone")
ok(j["mode"] == "adv" and j["hit"], "▲ — берётся больший к20")
j = roll(pl, f"en:{g2}", d1="2", picked="1")
ok(j["mode"] == "normal" and not j["hit"], "галочку сняли — обычный бросок")
sub["conditions"] = [{"key": "paralyzed", "rounds": None}]
x("UPDATE combatants SET state=? WHERE id=?", (json.dumps(sub), g2))
i2 = info(pl, f"en:{g2}")
ok(i2["auto"] and "критическим" in i2["auto_why"], "парализованная цель: автокрит с пояснением")
j = roll(pl, f"en:{g2}", d1="15", d2="16", picked="1", on="t-paralyzed")
ok(j["crit"] and j["hit"], "попадание по парализованной в 5 фт. — критическое")
j = roll(pl, f"en:{g2}", d1="15", d2="16", picked="1", on="t-paralyzed", autocrit="0")
ok(j["hit"] and not j["crit"], "автокрит можно снять галочкой (цель дальше 5 фт.)")

# Помощь: метка у атакующего — преимущество и снимается после первой атаки
x("UPDATE character_state SET data=json_set(data, '$.marks', json(?)) WHERE character_id=?",
  (json.dumps([{"id": "hlp1", "k": "help", "t": "Помощь", "src": "pc:2", "src_name": "Элара", "vs": f"en:{g1}", "uses": 1}]), torin))
i1 = info(pl, f"en:{g1}")
ok(any(r_["id"] == "help-hlp1" for r_ in i1["reasons"]), "Помощь от Элары — ▲ по своей цели")
j = roll(pl, f"en:{g1}", d1="3", d2="18", picked="1", on="help-hlp1")
pl.post(f"/campaign/{cid}/action", data={"csrf_token": pl.t, "actor": f"pc:{torin}", "type": "attack", "effect": "damage", "amount": "1", "atk_id": str(j["id"])})
ok(not json.loads(q("SELECT data FROM character_state WHERE character_id=?", (torin,))[0]["data"]).get("marks"), "Помощь — на одну атаку: метка снята")

# чужой герой и форма
ok(client("pl2", create=False).post(f"{A_}/roll", data={"csrf_token": "x", "actor": f"pc:{torin}", "target": f"en:{g1}", "src": "x", "d1": "5"}).status_code in (400, 403),
   "за чужого героя бросать нельзя")
html = pl.get(f"/campaign/{cid}/action?actor=pc:{torin}").get_data(as_text=True)
ok('id="atk-box"' in html and "attack.js" in html and "Гоблин 1" in html, "в «⚡ Действии» есть окно броска атаки")
ok("Укрытие цели" not in html and "Укрытие цели" in gm.get(f"/campaign/{cid}/action?actor=pc:{torin}").get_data(as_text=True), "укрытие правит только Мастер")
print("ALL OK")
